# BF-1023 UI half -- a call reopened within 30 minutes of the thread's last exchange opens without a greeting (#1956)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-18
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-19 -- review round 1 repair: A1 (R1-1, a recent Captain message alone decides: U7 swapped, G7, R11, R12) and A2 (R1-2, File B's fixed clock). Sections touched: Status, 4, 6, 7, 10, 11, 12, 13, 14, 15. No production line changes.
**Status:** built on the slice 3 + slice 2a batch candidate `939da5226`; review round 1 repaired by A1 and A2 (M1b). It ships after that batch merges, with its own gate and pull request (section 12).
**Dependencies:** slice 2a of #1959 (`prompts/bf-1025-s2a-press-stops-speech.md`), which shares `ProfileChatTab.tsx`. None of its regions is touched here (section 15).
**Estimated tests:** section 4.
**Save as:** `prompts/bf-1023-ui-call-greeting-recency.md`

## 0. Scope

**In scope (UI only):** whether a call Start in a 1:1 sends the AD-1062 greeting trigger.

**Not in scope.** Changing any of these is a hard stop:
- Every file under `src/`, `tests/`, `config/`, `scripts/` and `desktop/`, and any built `ui/dist` in `D:\ProbOS`.
- The server-side yield. That is #1956's other half and belongs to the main lane.
- `CALL_OPEN_TRIGGER`'s text.
- The yield token `greetTokenRef`.
- The BF-1027 reset at Start.
- The BF-718 claim.
- #1957 (new call or resume).
- Every region marked `BF-1025 S2a`.

## 1. Problem (anchors in HEAD `1081b2616`)

1. `handleEndCall` deletes the once-per-call flag (`ProfileChatTab.tsx:1445-1446`). `handleStartCall` resets it for a call that is not live (`:1424`) and then always calls `triggerCallGreeting` (`:1433`). That function posts `CALL_OPEN_TRIGGER` (`:1366-1370`) without looking at the thread.
2. So ending a call and reopening it minutes later greets "as if the conversation hadn't happened". On thread `e879c64b`, 2026-11-29, the last reply was at 14:09:11 and the call was reopened. At 14:11:27 a second "How's your Sunday afternoon going?" arrived; the Captain had answered that question 7 minutes earlier.
3. Because the trigger is posted anyway, the server persists its reply even when the client drops it (`:336-339`, `:1375`). That race is the server half's to fix.

## 2. Solution: the call-greeting decision (stated here only; every other mention refers to this section)

When a call Start reaches `triggerCallGreeting` for a thread whose flag is not set:

1. It sets the once-per-call flag. The decision is made once per call, whatever it is.
2. It reads the transcript this view holds for that thread, `useStore.getState().threadMessages.get(tid)`, and the browser clock, `Date.now()`.
3. **No greeting** if the latest timestamp among the `user` and `agent` messages is less than `CALL_GREETING_RECENT_MS` (30 minutes) from the clock, in either direction. Timestamps are UNIX seconds. `system` rows and timestamps that are not finite or not positive are skipped. Nothing is posted and nothing is spoken.
4. **Otherwise it greets exactly as today.** That includes a thread with no transcript in the store, or one with no qualifying message.

The flag is still cleared by End and by the BF-1027 reset at Start, so the next call decides again.

**Rejected:**
- A "welcome back" trigger: an LLM turn on every reopen, plus the persisted-greeting race.
- The thread's `last_active_at`: it moves on participant changes (`threads/__init__.py:670`, `:732`, `:997`) and cannot tell a system row from an exchange.
- A user setting: a constant is enough.
- Reading `agentConversations`: it is not per thread.

## 3. The change

### 3.1 New file `ui/src/components/profile/callGreetingRecency.ts` (full content)

```ts
// BF-1023 (#1956): whether a call opened now continues a recent conversation, in which case ProfileChatTab
// sends no AD-1062 call-open greeting. Kept out of ProfileChatTab (the profileTranscript.ts precedent) so it is
// tested without mounting the component.
import type { AgentProfileMessage } from '../../store/types';

/** A call opened less than this long from the thread's latest Captain or agent message opens without a greeting. */
export const CALL_GREETING_RECENT_MS = 30 * 60 * 1000;

/** True when the latest Captain or agent message in ``messages`` lies less than ``CALL_GREETING_RECENT_MS``
 *  from ``nowMs``, before or after it (a browser clock behind the server's). Timestamps are UNIX seconds
 *  (``profileTranscript.ts``). System rows, and timestamps that are not finite or not positive, are skipped.
 *  With no such message, or no transcript, it is false and the call greets. */
export function hasRecentExchange(
  messages: readonly AgentProfileMessage[] | undefined,
  nowMs: number,
): boolean {
  if (!messages) return false;
  let latestSec = 0;
  for (const message of messages) {
    if (message.role !== 'user' && message.role !== 'agent') continue;
    if (Number.isFinite(message.timestamp) && message.timestamp > latestSec) latestSec = message.timestamp;
  }
  return latestSec > 0 && Math.abs(nowMs - latestSec * 1000) < CALL_GREETING_RECENT_MS;
}
```

### 3.2 `ui/src/components/profile/ProfileChatTab.tsx`

**E1.** The import. Anchored on HEAD `:76-79`.

SEARCH
```
// AD-1058: Teams-style call control + the get-or-create-1:1-thread helper that
// lets a call start from a fresh chat (no message first), and the shared camera.
import { CallMenu } from './CallMenu';
import { Button } from '../ui/Button';
```
REPLACE
```
// AD-1058: Teams-style call control + the get-or-create-1:1-thread helper that
// lets a call start from a fresh chat (no message first), and the shared camera.
import { CallMenu } from './CallMenu';
// BF-1023 (#1956): a call reopened soon after the thread's last exchange opens without a greeting.
import { hasRecentExchange } from './callGreetingRecency';
import { Button } from '../ui/Button';
```

**E2.** The flag's comment. Anchored on HEAD `:1340-1342`. It contains an em dash; copy it from the file, not from this text.

SEARCH
```
  // AD-1062: proactive call-open greeting. ``greetedThreadsRef`` makes it once-per-call — the thread id is
  // recorded on greet and cleared on End and, since BF-1027 review round 2, at a Start pressed while this view's
  // copy of the thread is not live, so reopening a call greets again but a mid-call re-render does not.
```
REPLACE
```
  // AD-1062: proactive call-open greeting. ``greetedThreadsRef`` makes it once-per-call — the thread id is
  // recorded when the call's greeting is decided and cleared on End and, since BF-1027 review round 2, at a Start
  // pressed while this view's copy of the thread is not live, so a new call decides again but a mid-call re-render
  // does not. Whether a new call greets: BF-1023, in ``triggerCallGreeting``.
```

**E3.** The decision. Anchored on HEAD `:1360-1364`.

SEARCH
```
  const triggerCallGreeting = useCallback(async (tid: string) => {
    if (!tid || greetedThreadsRef.current.has(tid)) return;
    const requestAgentId = agentId;
    greetedThreadsRef.current.add(tid);
    const token = greetTokenRef.current;
```
REPLACE
```
  const triggerCallGreeting = useCallback(async (tid: string) => {
    if (!tid || greetedThreadsRef.current.has(tid)) return;
    const requestAgentId = agentId;
    greetedThreadsRef.current.add(tid);
    // BF-1023 (#1956): a call opened soon after this thread's last Captain or agent message continues it, so it
    // opens without a greeting (callGreetingRecency.ts). Read at the Start, from the transcript this view holds.
    if (hasRecentExchange(useStore.getState().threadMessages.get(tid), Date.now())) return;
    const token = greetTokenRef.current;
```

**E4.** The End comment. Anchored on HEAD `:1443-1446`. The `?raw` pin `greetedThreadsRef\.current\.delete\(activeThreadId\)` (`ad1062:191`) is kept.

SEARCH
```
      if (updated) useStore.getState().setChatThread(updated);
      void stopCameraStream();
      // AD-1062: clear the once-per-call flag so reopening the call greets again.
      greetedThreadsRef.current.delete(activeThreadId);
```
REPLACE
```
      if (updated) useStore.getState().setChatThread(updated);
      void stopCameraStream();
      // AD-1062: clear the once-per-call flag, so the next call decides its greeting again (BF-1023).
      greetedThreadsRef.current.delete(activeThreadId);
```

### 3.3 Test-file edits

**File C, `ProfileChatTab.bf1027.test.tsx`.** Its two cases at `:717` and `:744` start a second call right after a greeting. Under section 2, the second Start must come after the threshold to stay a call that is owed a greeting. They keep their purpose (the reset at Start) by moving the clock forward.

**T1** (`:83-86`):

SEARCH
```
const THREAD_ID = 'bf1027-thread';
const OTHER_THREAD_ID = 'bf1027-other-thread';
const TTS_KEY = `hxi_chat_tts_${AGENT_ID}`;
const MIC_KEY = `hxi_chat_mic_mode_${AGENT_ID}`;
```
REPLACE
```
const THREAD_ID = 'bf1027-thread';
const OTHER_THREAD_ID = 'bf1027-other-thread';
const TTS_KEY = `hxi_chat_tts_${AGENT_ID}`;
const MIC_KEY = `hxi_chat_mic_mode_${AGENT_ID}`;
/** BF-1023 (#1956): past the 30-minute greeting recency threshold of `callGreetingRecency.ts`. */
const PAST_GREETING_RECENCY_MS = 30 * 60 * 1000 + 1_000;
```

**T2** (`:335-339`). In vitest 4.1.12, `restoreAllMocks` restores only `vi.spyOn` spies, and this file has none today (absence table):

SEARCH
```
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});
```
REPLACE
```
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});
```

**T3** (`:733-736`):

SEARCH
```
    });
    expect(mocks.stopCameraStream).toHaveBeenCalledTimes(1);

    await act(async () => { fireEvent.click(screen.getByTestId('call-start')); });
```
REPLACE
```
    });
    expect(mocks.stopCameraStream).toHaveBeenCalledTimes(1);

    // BF-1023 (#1956): the second Start comes after the greeting recency threshold, so the new call greets.
    const realNow = Date.now.bind(Date);
    vi.spyOn(Date, 'now').mockImplementation(() => realNow() + PAST_GREETING_RECENCY_MS);
    await act(async () => { fireEvent.click(screen.getByTestId('call-start')); });
```

**T4** (`:778-780`):

SEARCH
```
    });
    await waitFor(() => { expect(screen.queryByTestId('call-start')).not.toBeNull(); });
    await act(async () => { fireEvent.click(screen.getByTestId('call-start')); });
```
REPLACE
```
    });
    await waitFor(() => { expect(screen.queryByTestId('call-start')).not.toBeNull(); });
    // BF-1023 (#1956): the second Start comes after the greeting recency threshold, so the new call greets.
    const realNow = Date.now.bind(Date);
    vi.spyOn(Date, 'now').mockImplementation(() => realNow() + PAST_GREETING_RECENCY_MS);
    await act(async () => { fireEvent.click(screen.getByTestId('call-start')); });
```

**File D, `ProfileChatTab.ad1062.test.tsx`: T5** (`:4-6`). Its mirror models the once and yield guards only.

SEARCH
```
// a faithful mirror of triggerCallGreeting + its once/yield guards. Source-level
// assertions (?raw) then pin the production wiring so the mirror can't silently
// drift from the real component.
```
REPLACE
```
// a faithful mirror of triggerCallGreeting + its once/yield guards. Source-level
// assertions (?raw) then pin the production wiring so the mirror can't silently
// drift from the real component. BF-1023 (#1956): whether a new call greets at all
// (callGreetingRecency.ts) is not mirrored; ProfileChatTab.callGreeting.bf1023.test.tsx
// proves it on the mounted component.
```

## 4. Tests (counts stated here and in section 6 only)

Test comments name the case id and its premise only. Each case first asserts the premise in its table.

**File A (new): `ui/src/components/profile/__tests__/callGreetingRecency.bf1023.test.ts`, 9 cases.**
- Pure function, so there is no clock to control: `nowMs` is passed in.
- `NOW_MS = Date.parse('2026-11-29T14:11:16-07:00')` (whole seconds) and `NOW_S = NOW_MS / 1000`.
- Helper `msg(role, sec)` returns `{ id: <counter>, role, text: 'x', timestamp: sec }`.
- On the base the module does not exist, so the file fails to load and every case is red. Section 6 proves each case's teeth.

| Case | Premise, then assertion |
|---|---|
| U1 | `CALL_GREETING_RECENT_MS` is `1_800_000`. The issue's thread: `user` at `14:08:56-07:00`, `agent` at `14:09:11-07:00`, now `NOW_MS`. Result `true`. |
| U2 | `user` at `NOW_S - 3600`, `agent` at `NOW_S - 1801`. Result `false`. |
| U3 | `agent` at `NOW_S - 1800` gives `false`. `agent` at `(NOW_MS - 1_799_999) / 1000` gives `true`. |
| U4 | `undefined` gives `false`. `[]` gives `false` at `NOW_MS` and at `nowMs = 60_000`. |
| U5 | The roles are `user` and `system`: `user` at `NOW_S - 7200`, `system` at `NOW_S - 60`. Result `false`. |
| U6 | The only message is `agent` (the previous greeting) at `NOW_S - 300`. Result `true`. |
| U7 | The array's last message is older than its first, and the recent one is the Captain's: `user` at `NOW_S - 60`, then `agent` at `NOW_S - 10800`. Result `true`. |
| U8 | `agent` at `NOW_S + 120` gives `true`. `agent` at `NOW_S + 1860` gives `false`. |
| U9 | `agent` at `NOW_S - 60`, `agent` at `Infinity`, `agent` at `NaN` gives `true`. `agent` at `NaN`, `0`, `-5` gives `false`. |

**File B (new): `ui/src/components/profile/__tests__/ProfileChatTab.callGreeting.bf1023.test.tsx`, 7 cases.** Real component, real store, fixed clock.

Harness:
- Copy `ProfileChatTab.bf1027.test.tsx:5-114` (hoisted mocks, the `vi.mock` list unchanged, `response`), `mkAgent`, `mkThread`, `seed` (`:201-220`), `mount` (`:222-235`, which waits for the transcript to load) and `settle` (`:296-298`). Do not copy the BF-1027 `describe` setup (locks, BroadcastChannel); `audioControl` starts calls without them.
- Use ids `bf1023-host` and `bf1023-thread`.
- `serverMsg(id, body, createdAtSec, role = 'agent')`. Its `author_id` is `'captain'` for `captain`, `'system'` for `system` and the agent's id otherwise; `metadata: {}`.
- **PATCH honours the body**, as `audioControl:246-257` does: `meeting_active: body.meeting_active === true`.
- The chat POST answers `{ response: GREETING, thread_id }` with `GREETING = 'Hello again, Captain.'`. When `persistChatReply` is set, it first pushes `serverMsg(..., GREETING, Date.now() / 1000)`.
- `greetingPosts()` counts `/api/agent/<id>/chat` POSTs whose body has `system_trigger === true`.
- `startCall()`: click `call-start`, then `call-audio`, then `waitFor` `meeting_active === true`, then `settle`. `endCall()`: click `call-end`, then `waitFor` `meeting_active === false`.
- When the store shows the call live, `triggerCallGreeting` has already run up to its `fetch`, so "no post" is settled at that point.
- `afterEach`: `cleanup`, `vi.unstubAllGlobals`, `vi.restoreAllMocks`.

**Clock.** File B fixes the clock.
- Constants `NOW_MS = Date.parse('2026-11-29T14:11:16-07:00')` (File A's) and `NOW_S = NOW_MS / 1000`, and a file variable `clockMs`.
- The `beforeEach`, after `installNetwork()`, sets `clockMs = NOW_MS` and installs `vi.spyOn(Date, 'now').mockImplementation(() => clockMs)`. The `afterEach`'s `vi.restoreAllMocks` removes it. No case installs another spy.
- Every timestamp is written relative to `NOW_S`. G5 moves the clock with `clockMs += 1_801_000`.
- So each age in the margin table holds for the whole case, whatever the system clock does.
- A fixed clock cannot hang a case or change its flow (section 15, "Verified for the repair").

Margins (threshold 1800 s; a message is inside when its absolute age is below it):

| Case | Deciding message: age at the decision | Distance from 1800 s |
|---|---|---|
| U1, G1 | agent, 125 s | 1675 s inside |
| U2, G2 | agent, 1801 s | 1 s outside |
| U3 | agent, 1800 s / 1799.999 s | 0 (at the limit, outside) / 0.001 s inside |
| U4, G3 | none | greets |
| U5, G6 | user, 7200 s (the system row skipped) | 5400 s outside |
| U6, G4 | agent, 300 s | 1500 s inside |
| U7 | user, 60 s (agent only: 10800 s) | 1740 s inside (9000 s outside) |
| U8 | agent, -120 s / -1860 s | 1680 s inside / 60 s outside |
| U9 | agent, 60 s | 1740 s inside |
| G5 | 1st Start user 3600 s; 2nd greeting 0 s; 3rd (clock +1801 s) greeting 1801 s | 1800 s outside; 1800 s inside; 1 s outside |
| G7 | user, 90 s (agent only: 3600 s) | 1710 s inside (1800 s outside) |

| Case | Premise, then assertion | Base |
|---|---|---|
| G1 | The issue's reopen. Server rows: `captain` at `NOW_S - 245`, `agent` at `NOW_S - 125`. Premise: after the mount, the store holds both, the largest timestamp is the agent's, and `greetingPosts()` is 0. `startCall()`. Result: `greetingPosts()` is 0 and `speakResponse` is not called with `GREETING`. | red: 1 post |
| G2 | `captain` at `NOW_S - 3600`, `agent` at `NOW_S - 1801`. `startCall()`. Result: 1 post, `GREETING` is in `threadMessages`, and `GREETING` is among the texts passed to `speakResponse`. | green (guard) |
| G3 | Empty thread. Premise: the store holds `[]` for the thread. `startCall()`. Result: 1 post. | green (guard) |
| G4 | The only row is the previous greeting: `agent` at `NOW_S - 300`. `startCall()`. Result: 0 posts. | red: 1 post |
| G5 | `captain` at `NOW_S - 3600`, `persistChatReply = true`. `startCall()` gives 1 post; premise: `GREETING` is in the store with timestamp `NOW_S`. `endCall()`, `startCall()`: still 1 post. `clockMs += 1_801_000`, then `endCall()`, `startCall()`: 2 posts. | red: 2 posts at the first reopen |
| G6 | `captain` at `NOW_S - 7200`, `system` row at `NOW_S - 60`. Premise: the store holds a `system`-role message. `startCall()`. Result: 1 post. | green (guard) |
| G7 | The Captain spoke and the agent has not answered: `agent` at `NOW_S - 3600`, then `captain` at `NOW_S - 90`. Premise: the store holds `[['agent', NOW_S - 3600], ['user', NOW_S - 90]]` as role and timestamp, and `greetingPosts()` is 0. `startCall()`. Result: 0 posts. | red: 1 post |

**File C**: 2 cases edited (T3, T4), none added. **File D**: comment only.

**Totals:** 16 new cases (9 + 7) and 2 edited.

## 5. Enumeration (for the reviewer)

The test files were read at HEAD `1081b2616`. Neither the S2a repair nor S3 touches them: `git diff --stat origin/main...HEAD` over bf1027, ad1062 and `profileTranscript.ts` prints nothing.

- **Tests that start calls.** `rg -c "call-audio|call-video|onAudioCall|onVideoCall" ui/src` prints:
  - `CallMenu.tsx:7`, `ProfileChatTab.tsx:2`, `CallMenu.test.tsx:13`, `GroupChatHeader.meeting.test.tsx:3`, `ProfileChatTab.audioControl.test.tsx:4`, `ProfileChatTab.bf1027.test.tsx:7`, `ProfileChatTab.voicewave.test.tsx:2`.
  - `rg -c ProfileChatTab` over `CallMenu.test.tsx` and `GroupChatHeader.meeting.test.tsx` prints nothing.
  - voicewave's hit (`:64`) is a test title.
  - `audioControl`: `startAudioCall` (`:368-383`) is called at `:560`, `:570`, `:586`, `:603` and `:642`, once per case. Each case's thread is seeded `[]` (`:321`) and its transcript GET answers `[]` (`:242-245`).
  - `rg -n "call-audio" ProfileChatTab.bf1027.test.tsx` prints `:488`, `:647`, `:678`, `:725`, `:737`, `:758`, `:781`. The pairs `:725/:737` and `:758/:781` are the second Starts of section 3.3.
- **Factory mocks that File B copies.** `rg -n "^vi\.mock\(" ProfileChatTab.bf1027.test.tsx` prints `:31` voice, `:40` speechInput, `:45` conversationController, `:50` transformersStt, `:57` useMeetingVoice, `:63` useCameraStream, `:67` MeetingView, `:68` WorkspaceFilesRail. ProfileChatTab reads its one new name from a new module, which nothing mocks (absence table).
- **`?raw` scanners.** `rg -n "greetedThreadsRef|triggerCallGreeting|greetTokenRef|from './CallMenu'|requestAgentId = agentId" ui/src --glob "*.test.*"` prints only `ad1062` lines: the mirror (`:4`, `:19`, `:31`, `:61`, `:72-167`) and the pins `:179`, `:185`, `:186`, `:190`, `:191`, `:195`. Every pinned text survives E1 to E4.
- **Negative scanners.** `rg -n "[sS]ource\)\.not\.(toMatch|toContain)"` over the ProfileChatTab test files prints `a2ui:104`, `audioControl:1067`, `:1068`, `metadata:157`, `voicewave:27`, `:34`, `threadTranscript:565`, `:583`. None matches `hasRecentExchange`, `Date.now()` or `threadMessages.get(tid)`.

## 6. Mutation table (M2)

**Rules:** as in the S2a contract's section 6.
- Each `old` is one line, and `grep -c -F` prints 1 for it in its file.
- The baseline passes first.
- Restore the file after every row.
- A kill counts only when it comes from the named case.
- Record the base tree and each file's sha256. This is the campaign of record.

**Run:** `npx vitest run src/components/profile/__tests__/callGreetingRecency.bf1023.test.ts src/components/profile/__tests__/ProfileChatTab.callGreeting.bf1023.test.tsx --maxWorkers=1`

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| R1 | rec | `    if (message.role !== 'user' && message.role !== 'agent') continue;` | (empty) | U5 |
| R2 | rec | `    if (Number.isFinite(message.timestamp) && message.timestamp > latestSec) latestSec = message.timestamp;` | `    if (message.timestamp > latestSec) latestSec = message.timestamp;` | U9 |
| R3 | rec | R2's `old` | `    latestSec = message.timestamp;` | U7 |
| R4 | rec | `  return latestSec > 0 && Math.abs(nowMs - latestSec * 1000) < CALL_GREETING_RECENT_MS;` | the same with `<=` | U3 |
| R5 | rec | R4's `old` | `  return latestSec > 0 && nowMs - latestSec * 1000 < CALL_GREETING_RECENT_MS;` | U8 |
| R6 | rec | R4's `old` | `  return Math.abs(nowMs - latestSec * 1000) < CALL_GREETING_RECENT_MS;` | U4 |
| R7 | rec | `export const CALL_GREETING_RECENT_MS = 30 * 60 * 1000;` | `export const CALL_GREETING_RECENT_MS = 60 * 60 * 1000;` | U2 |
| R8 | rec | `  if (!messages) return false;` | (empty) | U4 |
| R9 | chat | `    if (hasRecentExchange(useStore.getState().threadMessages.get(tid), Date.now())) return;` | (empty) | G1 |
| R10 | chat | R9's `old` | `    if (hasRecentExchange(useStore.getState().agentConversations.get(agentId)?.messages, Date.now())) return;` | G1 |
| R11 | rec | R1's `old` | `    if (message.role !== 'agent') continue;` | U7 |
| R12 | rec | R1's `old` | `    if (message.role !== 'user') continue;` | U6 |

- `rec` = `ui/src/components/profile/callGreetingRecency.ts`; `chat` = `ui/src/components/profile/ProfileChatTab.tsx`.
- Totals: 12 rows (10 rec, 2 chat).

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded, one worker, never while a gate runs)

| M | Files | Commands | Commit body records |
|---|---|---|---|
| M1 | Files A to D, then the new module and E1 to E4 | 1. On the S2a head (record its sha): bf1027 must pass unedited; if it does not, hard stop. 2. Write Files A and B, apply T1 to T5, run A to D. Expected: all of A red (module absent); G1, G4, G5 red and G2, G3, G6 green; T3's and T4's cases green. Any other result is a hard stop. 3. Add the module, apply E1 to E4. 4. Run T3's and T4's cases once without their clock lines and record each result; a green there is reported, not a stop. Restore them. 5. `npx tsc -b`. 6. `npx vitest run src/components/profile/__tests__/callGreetingRecency.bf1023.test.ts src/components/profile/__tests__/ProfileChatTab.callGreeting.bf1023.test.tsx src/components/profile/__tests__/ProfileChatTab.bf1027.test.tsx src/components/profile/__tests__/ProfileChatTab.ad1062.test.tsx src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx src/components/profile/__tests__/ProfileChatTab.threadTranscript.test.tsx src/components/profile/__tests__/ProfileChatTab.voicewave.test.tsx src/components/profile/__tests__/ProfileChatTab.a2ui.test.tsx src/components/profile/__tests__/ProfileChatTab.ad1075.test.tsx --maxWorkers=1` | each case's red or green; the sha256 of both production files |
| M1b (A1, A2) | File A (U7), File B (clock, G5, G7) | 1. Record HEAD's sha and the sha256 of `callGreetingRecency.ts` and `ProfileChatTab.tsx`; they must be `45057703...7FA9E` and `2642B668...FCB68` (the merged candidate's, `refs/review/bf1023-c1`), or hard stop. 2. Edit Files A and B per section 4. 3. Run section 6's Run command: every case green. 4. Apply R11 to `callGreetingRecency.ts` and run the same command: exactly U7 and G7 red, every other case green; any other result is a hard stop. 5. `git checkout -- src/components/profile/callGreetingRecency.ts`; its sha256 must equal step 1's. 6. `npx tsc -b`. | the sha256s; step 3's and step 4's per-case results |
| M2 | none | section 6, every row, on the M1b tree (Files A and B changed, so the earlier campaign is not of record) | the campaign of record |
| M3 | Build notes, `PROGRESS.md`, `DECISIONS.md`, ledger pair | section 11 | the tracking |

**Readings for the Builder:**
- If a File B case fails for a reason other than the greeting (for example the mount), copy `audioControl`'s harness piece instead and record it as a departure.
- List every judgement you made where this prompt is silent.
- No `git stash`. Stage by path; never `git add -A`.
- The whole UI suite is the orchestrator's, run once on this change's final candidate (section 12).

## 8. What does not change

- `CALL_OPEN_TRIGGER`, `system_trigger`, the yield token and `sendText`'s bump.
- Honest degrade, the BF-718 claim and `isOutputAudioEnabledNow`.
- `handleStartCall` and `handleEndCall` (comments only).
- The server-side yield (main lane, #1956), #1957, BF-1027's tab handling, and every `BF-1025 S2a` region.

## 9. Follow-ups and inheritance

- **Server half (main lane):** when the greeting's reply is ready and a Captain message has arrived after the trigger, discard the greeting. It now matters only for calls that greet.
- **Considered, deferred:**
  - A cold 1:1 (no thread in the store) greets because the view holds no transcript.
  - A server-side recency guard: not needed, because no trigger is sent.
  - A user setting for the threshold.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1023 UI half (#1956), UI only. A call Start sends no AD-1062 greeting trigger when the transcript this view holds for the thread has a Captain or agent message less than 30 minutes from the browser clock, either way. Otherwise it greets as before. Contract: `prompts/bf-1023-ui-call-greeting-recency.md`, section 2. It sits on the merged slice 3 + slice 2a tree, whose regions it does not touch.
>
> **Verify these properties:**
> 1. The decision follows section 2 exactly: `system` rows and non-finite or non-positive times are skipped; the latest time is the largest, not the last in the array; exactly 30 minutes greets; with no transcript or no qualifying message it greets (U1 to U9, G1 to G7).
> 2. The decision is made once per call: after the flag is set and before the yield token is read. The End delete and the BF-1027 reset are unchanged, so a later call past the threshold greets (G5, the two edited bf1027 cases).
> 3. Nothing else in `triggerCallGreeting` changes behaviour.
> 4. `agentConversations` is not read.
> 5. The new module is imported only by `ProfileChatTab` and mocked nowhere. `ProfileChatTab` reads no new name from a mocked module.
> 6. The bf1027 edits keep each case's premise (the second Start is a new call), and the clock spy is restored after each case.
> 7. No file outside `ui/src` changes.
> 8. A recent Captain message alone stops the greeting, without a recent agent message (U7, G7).
> 9. File B's clock is fixed: one `Date.now` spy per case, installed in `beforeEach` and returning `clockMs`; only G5 changes `clockMs`; each case's ages match section 4's margin table.
>
> **Consumers.** `handleStartCall` (the only caller); the call-starting cases of `audioControl` and `bf1027`; the `ad1062` mirror and pins.
>
> **Live probes.** None.

## 11. Tracking (M3, after M1b and M2, in this order)

**Verify-first:** `grep -c -F "### BF-1023 UI half -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with the S2a head's sha, M1's red and green results, M1b's results (A1, A2), the campaign of record on the M1b tree and any departures.
2. **`PROGRESS.md`:** a new top entry, dated with the host's local date: `**BF-1023 UI half (<date>), #1956 -- a call reopened within 30 minutes of the conversation opens without a fresh greeting.**` Bullets:
   - Cause (section 1);
   - Change (section 2; rebuild `ui/dist`, no restart);
   - Tests: "section 4's counts; the mutation campaign of record";
   - What the Captain sees (section 12);
   - "Remaining on #1956: the server-side yield (main lane); #1956 stays open";
   - Contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry. ASCII:

   ### BF-1023 UI half -- a call reopened within 30 minutes of the thread's last exchange opens without a greeting (<date>, #1956)
   - **The rule.** At a call Start the client reads the transcript it holds for the 1:1 thread. If its latest Captain or agent message (the previous greeting counts; system rows do not) is less than 30 minutes from the browser clock, before or after it, the call opens silently and no greeting trigger is sent. Otherwise, including when the client holds no transcript or no message with a usable time, the AD-1062 greeting is sent as before. The decision is made once per call.
   - **Why.** Ending and reopening a call minutes later re-greeted the Captain as if the conversation had not happened (thread e879c64b, 2026-11-29: a second "how's your Sunday" 7 minutes after he answered it).
   - **Not covered.** The server-side yield (a greeting generated after the Captain spoke is still persisted; main lane, #1956); the greeting's wording; new call versus resume (#1957); a view that never loaded the thread greets.
   - **Rejected.** A "welcome back" trigger (an LLM turn on every reopen, and the persisted-greeting race stays open); the thread's last_active_at (moves on participant changes); a user setting (a constant is enough).
4. **`docs/development/roadmap.md`:** no row.
5. **Ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
6. **One documents commit**, staged by path.
7. **Verify:** `gen_ad_ledger.py --check` exits 0.

## 12. PR text rules and the live check

- **Its own PR, after the slice 3 + slice 2a batch PR merges.**
  1. Merge `origin/main` into this branch. The batch's commits are already on it, so the PR's diff is this change alone.
  2. On that final candidate, run the whole UI suite once (guarded, one worker) and `npx tsc -b`.
  3. Run the broad gate (section 13, item 6).
  It may batch with another item of this lane that is READY at that moment (up to three in all); it does not wait for one.
- Subject: no `AD-` or `BF-`, and none of close, fix or resolve. Add one line to the body: `A call reopened within 30 minutes of the conversation opens without a fresh greeting.`
- **Body:** decided by the Architect (silent reopen, 30 minutes, greet when evidence is missing). `Refs #1956`, with no closing word. **It closes no issue:** #1956 keeps its server half, and #1959 keeps slices 2b and 2c.
- **Commit messages** end their prose with `Refs #1956`, before the trailers.
- **Pre-push scan:** the S2a contract's section 12 scan prints nothing.
- **The live check (the Captain's actions):**
  1. Rebuild `ui/dist` and hard-refresh.
  2. In a 1:1 with Ezri whose last message is more than 30 minutes old, start a call. She greets once.
  3. Exchange one turn, end the call and reopen it within a few minutes. She does not greet. Speak: she answers what he said, with no "how's your day".
  4. Start a call, let her greet, end it without speaking, and reopen within 30 minutes. There is no second greeting.
- Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each section 6 `old` prints 1 with `grep -c -F` in its file. Each SEARCH block of section 3 occurs once on the S2a head.
2. On the final candidate (after section 12's merge of `origin/main`), `git diff --name-only origin/main...HEAD` lists exactly: `callGreetingRecency.ts`, `ProfileChatTab.tsx`, Files A to D, this prompt, `PROGRESS.md`, `DECISIONS.md` and the files `gen_ad_ledger.py` rewrites.
3. All M1 and M1b commands exit 0, the section 4 cases pass, and on the final candidate the whole UI suite and `npx tsc -b` exit 0.
4. The campaign of record shows every row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1023 UI half -- " DECISIONS.md` prints 1.
6. This change's broad gate (section 12) is green with a receipt on its final candidate; label `bf-1023-ui`, or the batch's label when section 12's batching applies.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**External** (one search; this is UI plumbing; `reference-projects.md` has no overdue speech row as of 2026-12-18):
- LiveKit keeps the agent session through a reconnect within a room-departure timeout (300 s suggested for web), so no new greeting plays ([blog](https://livekit.com/blog/keep-your-agent-in-the-room-on-reconnect), [Zylos](https://zylos.ai/research/2026-07-19-realtime-voice-agent-session-resumption-continuity)). **Adapted:** the idea of a continuity window. **Rejected:** the 300 s value, which is for network drops; a deliberate End and reopen is a longer gap.
- Re-greeting after a resume is a reported problem elsewhere ([Gemini Live thread](https://discuss.ai.google.dev/t/live-api-what-exactly-does-session-resumption-restore-for-native-audio-models/179713)).

**Internal:** AD-1062 (the greeting), BF-718 (claim), BF-1027 (reset at Start), BF-928 (#1666).

**Blind spots settled:**
1. Mixed clocks: compare in both directions (U8).
2. Unsorted appends: use the largest timestamp (U7).
3. System rows (U5, G6).
4. The lone previous greeting (U6, G4).
5. A reopen right after the first call's own greeting (G5).
6. Evidence missing: greet (U4, G3).
7. The per-agent buffer is not per thread (R10).
8. A Captain message the agent has not answered (U7, G7; R11, R12).
9. A system clock step during a case: File B's clock is fixed (section 4).

## 15. Verified Against Codebase (2026-12-18, HEAD `1081b2616`; working tree mid-repair, whose hunks `:357`, `:554`, `:1708`, `:2354-2425` touch no anchor here)

- `ProfileChatTab.tsx`:
  - `:62-68` profileTranscript import; `:76-79` CallMenu and Button imports.
  - `:336-343` `CALL_OPEN_TRIGGER` ("only the agent's reply is persisted"); `:944` `threadMsgs`; `:1018-1022` `setThreadMessages` from the repair fetch.
  - `:1340-1347` the refs and their comment; `:1360-1364` the head of `triggerCallGreeting`; `:1375` token check; `:1385` `timestamp: Date.now() / 1000`; `:1391` BF-718.
  - `:1409-1437` `handleStartCall` (`:1415`, `:1424`, `:1425`, `:1433`); `:1438-1450` `handleEndCall` (`:1445-1446`).
  - `:1588-1592` load on open; `:1880` token bump.
- `profileTranscript.ts`: `:18-39` (`:30` role map, `:32` timestamp); `:96-106`; `:108-110` UNIX seconds.
- `threadApi.ts`: `:775-783`; `:789-801` (roles captain, agent and system; finite `created_at` ≥ 0).
- `useStore.ts`: `:2507-2537`, `:2540-2545`.
- `types.ts`: `:472-486`.
- `src/probos/threads/__init__.py`: `:273`, `:278`, `:1411` (time.time); `:488-533`.
- `src/probos/routers/threads.py`: `:382-386`.
- Tests:
  - `ad1062`: `:1-6`, `:177-196`.
  - `bf1027`: `:31-70`, `:83-86`, `:134-139`, `:164-176` (its PATCH always answers live), `:222-235`, `:319-339`, `:373-377`, `:717-739`, `:744-783`.
  - `audioControl`: `:242-257`, `:321`, `:368-383`, `:554-668`.
- `ui/package.json:46`: `"vitest": "4.1.12"`.

### Absence Verified (2026-12-18)

| Claim | Run | Found | Holds |
|---|---|---|---|
| `triggerCallGreeting` has one caller | `git show HEAD:…/ProfileChatTab.tsx \| grep -n triggerCallGreeting` | `:1360` definition, `:1433` call, `:1437` deps | yes |
| No test mocks `profileTranscript` or a callGreeting module | rg `vi\.mock\([^)]*(profileTranscript\|callGreeting)` in `ui/src` | 0 | yes |
| No file of the new module's name exists | Glob `ui/src/components/profile/*reet*` | none | yes |
| bf1027 has no `vi.spyOn` (so T2 restores nothing else) | rg `spyOn\|restoreAllMocks` in bf1027 | 0 | yes |
| ProfileChatTab and the call modules compute no elapsed time from `Date.now` | `git show HEAD:…ProfileChatTab.tsx \| grep -n -E "Date\.now\(\) -\|- Date\.now\(\)\|performance\.now"`; rg `Date\.now\|performance\.now` in callSpeaker, useCallSpeaker, callLive*, fakeLockManager, fakeBroadcastChannel, threadApi | 0; 0 | yes |
| Starting or ending a call writes no thread message | `set_meeting_active` body `:505-533` | metadata UPDATE only | yes |
| Neither the S2a nor the S3 contract touches the greeting region | rg `greet\|CallMenu\|handleStartCall\|handleEndCall\|AD-1058` in both contracts | 0 | yes |
| S3/S2a changed none of Files C, D or `profileTranscript.ts` | `git diff --stat origin/main...HEAD -- <the three>` | empty | yes |
| BF-1023 is not used in any tracker | rg `BF-1023` in PROGRESS, DECISIONS, roadmap, prompts; `git log --all -i --grep=BF-1023` | 0; 0 | yes |

### Verified for the repair (2026-12-19, HEAD `9b513241c`)

- File A `:80-87` U7 (agent -60 s, user -10800 s before A1). File B `:254`, `:274`, `:309`, `:324`, `:352` are the `nowSec` reads; `:343-344` is G5's spy; `:236-249` are `beforeEach`/`afterEach`; `:157` is the persisted greeting at `Date.now() / 1000`.
- `callGreetingRecency.ts:20`: R1's `old` (one hit with `grep -c -F`).
- `node_modules/@testing-library/dom/dist/wait-for.js:40` `setTimeout(handleTimeout, timeout)`, `:91` `setInterval(checkRealTimersCallback, interval)`; no `Date.now` in that file.
- `@vitest/runner/dist/chunk-artifact.js:2261-2265`: `withTimeout` takes `setTimeout` from `getSafeTimers()`.
- `ui/src/test/setup.ts`: no `Date`, `useFakeTimers` or `restoreAllMocks` (rg: 0).

| Claim | Run | Found | Holds |
|---|---|---|---|
| The component reads `Date.now` for the decision, ids and timestamps only | rg `Date\.now` `ProfileChatTab.tsx` | `:1376` decision; `:1395`, `:1984`, `:2059`, `:2185`, `:2305` ids (random suffix); `:1398`, `:1993`, `:2060`, `:2188`, `:2240`, `:2245`, `:2246`, `:2308` timestamps | yes |
| The speech owner and the call-live modules read no clock | rg `Date\.now` in `callSpeaker.ts`, `useCallSpeaker.ts`, `callLiveChannel.ts`, `callLiveFence.ts`, `callLiveSync.ts`, `threadApi.ts` | 0 | yes |
| No elapsed-time read in the ui/src non-test code is on File B's path | rg `Date\.now\(\)\s*[-+<>]\|[-+<>]\s*Date\.now\(\)\|performance\.now` in `ui/src` excluding `__tests__` | hits in camera, screen, canvas, settings save, approvals, ward room, workstation, MCP, work board; `LiveToolProgress.tsx:26` arms only for started tool calls, and File B seeds none | yes |
