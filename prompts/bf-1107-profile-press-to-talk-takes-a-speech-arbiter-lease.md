# BF-1107 -- a profile's press-to-talk on the local speech engine holds a speech-arbiter lease, so the main chat's hands-free capture and the wake word yield to it (#2034 F254, F246a)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22
**Status:** ready to build after BF-1104's merge. The blocks are written against the blobs at HEAD `7be0dc35c3208571ee10a421224b5592505dc8e4` (BF-1104's candidate merged with `origin/main` `52a97a8fc`). None of the three production files is one BF-1104 changes; if a blob differs at the build base, re-anchor mechanically; ask the Architect if a design point moves.
**Dependencies:** none beyond BF-1104's merge (the wake-word loop's park, BF-1099, and the main chat's yield, BF-1095, are on `main`).
**Estimated tests:** §4 (10 new cases in 1 new file; no existing test file changes).
**Save as:** `prompts/bf-1107-profile-press-to-talk-takes-a-speech-arbiter-lease.md`

## 0. Scope

**In scope (UI only):**
- a profile's press-to-talk capture on the local speech engine (`startLocalCapture`) holds a speech-arbiter lease at a new priority, `PRIORITY_LOCAL_PRESS_TO_TALK = 90`, while it runs;
- a browser press-to-talk (priority 100) preempts that lease, and the local capture then ends visibly;
- two comments of `conversationController.ts`: the header sentence about the mic press (made inexact by this change) and F246(a).

Files: `ui/src/audio/speechRecognitionArbiter.ts`, `ui/src/components/profile/ProfileChatTab.tsx`, `ui/src/audio/conversationController.ts` (comments only), one new test file.

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `speechInput.ts`, `wakeWord.ts`, `IntentSurface.tsx`, `WakeWordIndicator.tsx`, `transformersStt.ts`, every existing test file;
- #2034 F245, F257, F243, F268 to F271.

## 1. Problem (anchors in HEAD `7be0dc35c`)

1. **The local press takes no lease.** `startLocalCapture` (`ProfileChatTab.tsx:3417-3466`) subscribes to its scope's transcripts and arms it with `retain(armWhisperStt(scope))` (`:3457`). Nothing in it calls the arbiter, and `ProfileChatTab.tsx` imports nothing from `speechRecognitionArbiter.ts` (Absence 1). The browser branch, `startBrowserCapture` (`:3392-3416`), takes a lease through `startListening` (`speechInput.ts:128-148`: holder `press_to_talk`, priority `PRIORITY_PRESS_TO_TALK` by default).
2. **What yields to a holder.**
   - The main chat's hands-free capture arms its own scope (`IntentSurface.tsx:347-348`) only while no holder above `PRIORITY_WAKE_WORD` has the microphone (`:44-49`, `:131-145`, `:343`). It drops a delivery or a pending submit once such a holder is granted (`:352`, `:357`) and shows "Hands-free listening paused: ... has the microphone." (`:1048-1071`).
   - The wake-word loop parks on the same rule and re-arms after the release (`wakeWord.ts:421-448`).
   - Neither sees the local press.
3. **The trace (offline speech-to-text and wake-word mode on, a profile's 1:1 chat in press-to-talk mode).**
   - The press arms the profile's scope; the main chat's scope stays armed, and so does the loop's browser recognizer.
   - One utterance is transcribed in both scopes (each armed capture gets its own job: `transformersStt.ts:841-874`, `:927-929`). The profile sends it to the crew member, and the main chat submits it to `/api/chat` 50 ms later, so the Ship's Computer answers it too.
   - The loop's browser recognizer also hears it: in the fallback mode the browser may send it to its vendor, and an utterance that starts with "Computer" becomes a command.

## 2. Solution (where another section restates a rule, this section governs)

1. **A lease for the local press.**
   - `startLocalCapture` acquires `{ holder: 'press_to_talk', priority: PRIORITY_LOCAL_PRESS_TO_TALK }` after its two transcript subscriptions and before `armWhisperStt(scope)`, and registers the lease's release through `retain`. So each way the capture ends releases it: the transcript, a second press, a thread or agent change or an unmount (`cancelCapture`, `:601-610`, `:617-621`), a speech-worker error (`:681-690`), and a failed start (the `catch`, `:3458-3465`).
   - The lease builds no browser recognizer.
2. **A queued grant.** If a holder of equal or higher priority has the microphone, `acquire` queues the request and returns `null` (`speechRecognitionArbiter.ts:96-105`); the capture runs anyway, as today. When the grant arrives (`_promoteNext`, `:200-220`), it is kept if the capture is still running and released at once if it has ended.
3. **Preemption.**
   - `PRIORITY_LOCAL_PRESS_TO_TALK` is 90: above `PRIORITY_CONVERSATION` (75), so the grant preempts a conversation's lease, as a browser press already does; below `PRIORITY_PRESS_TO_TALK` (100), so a browser press-to-talk preempts the local press instead of queueing behind it.
   - On preemption the local capture is released. Its mic button returns to "Voice input" when the capture is still current, and one `console.info` line names the holder that took the microphone. The report is best effort: a console whose `info` throws does not stop the browser press-to-talk's grant.
   - A preempted conversation shows its existing cue (`ProfileChatTab.tsx:2535`, `:2746`, `:3051`).
4. **What does not move.** With no other holder, the capture's arms, transcripts and sends are those of today. The holder name `press_to_talk` keeps the existing labels: "press-to-talk" (`WakeWordIndicator.tsx:44-46`).

**Rejected:**
- Priority 100 for the local press: a browser press-to-talk made while it holds would queue and show "listening" while no recognizer runs.
- A priority below 75: a conversation's open mic and the press would both hear and send the same utterance.
- Tie preemption in the arbiter: it breaks BF-318's same-priority rule (`:26`) for every holder.
- Containing every holder's `onPreempted` inside the arbiter for the sake of this report: it changes the arbiter's rules for every holder (§8). The report this change adds is contained where it is made.
- A second "busy" signal beside the arbiter for the main chat and the loop: two sources of microphone ownership.
- Pausing the local capture on preemption and resuming it after: new state, and the Captain's newer press is the one he meant.

*Decided by the Architect within the delegated envelope:* no control is weakened; the main chat and the wake word hear less than before; F254's open question (whether the press preempts a conversation's open mic) is answered yes, as the browser press already does.

## 3. The change

### 3.1 `ui/src/audio/speechRecognitionArbiter.ts`

**AR-E1** (the header's list of holders)

SEARCH:
```ts
 *     (``wakeWord.ts:_startContinuousRecognition``)
 *   - ConversationController (AD-747, consumer of this arbiter).
 *
```
REPLACE:
```ts
 *     (``wakeWord.ts:_startContinuousRecognition``)
 *   - ConversationController (AD-747, consumer of this arbiter).
 *
 * BF-1107 (#2034 F254): one holder builds no recognizer. A profile's
 * press-to-talk on the local speech engine (``ProfileChatTab.tsx``
 * ``startLocalCapture``) holds a lease at PRIORITY_LOCAL_PRESS_TO_TALK, so
 * the holders that yield to a holder above the wake word see it.
 *
```

**AR-E2** (the header's priority list)

SEARCH:
```ts
 *
 * Same-priority rule: the second request queues; no tie-break preemption.
 */
```
REPLACE:
```ts
 *   - PRIORITY_LOCAL_PRESS_TO_TALK = 90 (BF-1107: a profile's press-to-talk on
 *     the local speech engine; between press-to-talk and conversation)
 *
 * Same-priority rule: the second request queues; no tie-break preemption.
 */
```

**AR-E3** (the constant)

SEARCH:
```ts
export const PRIORITY_PRESS_TO_TALK = 100;
export const PRIORITY_CONVERSATION = 75;
```
REPLACE:
```ts
export const PRIORITY_PRESS_TO_TALK = 100;
/** BF-1107 (#2034 F254): a profile's press-to-talk on the local speech engine. It builds no browser recognizer: its
 *  lease is how the holders below it see the capture (the main chat's hands-free capture and the wake-word loop yield
 *  to a holder above PRIORITY_WAKE_WORD), and its grant preempts a conversation's lease. It is below
 *  PRIORITY_PRESS_TO_TALK, so a browser press-to-talk preempts it rather than queueing behind it. */
export const PRIORITY_LOCAL_PRESS_TO_TALK = 90;
export const PRIORITY_CONVERSATION = 75;
```

### 3.2 `ui/src/components/profile/ProfileChatTab.tsx`

**PC-E1** (the import)

SEARCH:
```ts
import { startListening, isSpeechRecognitionSupported, type ListeningHandle } from '../../audio/speechInput';
import { ArtifactCard, type ArtifactOpenCallback } from '../artifacts/ArtifactCard';
```
REPLACE:
```ts
import { startListening, isSpeechRecognitionSupported, type ListeningHandle } from '../../audio/speechInput';
import {
  acquire as acquireMicLease,
  release as releaseMicLease,
  PRIORITY_LOCAL_PRESS_TO_TALK,
  type Lease as MicLease,
} from '../../audio/speechRecognitionArbiter'; // BF-1107 (#2034 F254)
import { ArtifactCard, type ArtifactOpenCallback } from '../artifacts/ArtifactCard';
```

**PC-E2** (the lease in `startLocalCapture`)

SEARCH:
```ts
                    }, scope));
                    if (!released && current()) retain(armWhisperStt(scope));
                  } catch {
```
REPLACE:
```ts
                    }, scope));
                    if (!released && current()) { // BF-1107 (#2034 F254): the capture's lease, before it arms
                      // The lease builds no recognizer. The main chat's hands-free capture and the wake-word loop yield to
                      // it, its grant preempts a conversation's lease, and a browser press-to-talk preempts it.
                      let lease: MicLease | null = null;
                      acquireMicLease({
                        holder: 'press_to_talk',
                        priority: PRIORITY_LOCAL_PRESS_TO_TALK,
                        onAcquired: (granted) => {
                          if (released) releaseMicLease(granted); // BF-1107: a grant that comes after the capture ended
                          else lease = granted;
                        },
                        onPreempted: (by) => {
                          release(); // BF-1107: the capture ends; a browser press-to-talk has the microphone
                          if (current()) { setListening(false); setProcessing(false); } // BF-1107: the mic button shows it ended
                          try { // BF-1107: best effort; a throwing console must not stop the browser press-to-talk's grant
                            console.info(`BF-1107: profile press-to-talk for agent ${agentId} ended: ${by} took the microphone`);
                          } catch { /* BF-1107: the capture has ended and the button is reset; only the report is lost */ }
                        },
                      });
                      retain(() => { if (lease !== null) releaseMicLease(lease); });
                    }
                    if (!released && current()) retain(armWhisperStt(scope));
                  } catch {
```

Notes for the reviewer:
- `retain` runs the cleanup at once when the capture was released or stopped being current while `acquire` ran (`:3432-3435`).
- On preemption, `release()` runs that cleanup with the invalidated lease. `release` of a stale lease returns at once (`speechRecognitionArbiter.ts:111-112`): `_preemptActive` cleared the active lease before it called `onPreempted` (`:191-196`).
- The preemption report is best effort, as BF-1095's report of a failing holder observer is (`_reportHolderListenerFailure`). `acquire` calls `_preemptActive` before `_grantSync` (`speechRecognitionArbiter.ts:86-106`), so without the `try` a console whose `info` throws would make `acquire` exit before the browser press-to-talk is granted and its recognizer starts. The cleanup and the visual reset run before the report (L8).

### 3.3 `ui/src/audio/conversationController.ts` (comments only)

**CC-E1** (the header sentence about the mic press)

SEARCH:
```ts
 * caller may re-arm on the next active-agent signal. ProfileChatTab's mic
 * press takes no lease: while an arm listens it opens no capture of its
 * own, and restarts the arm's through ``OpenMicCapture`` (BF-1025 S2a).
```
REPLACE:
```ts
 * caller may re-arm on the next active-agent signal. While an arm listens,
 * ProfileChatTab's mic press opens no capture of its own: it keeps or
 * restarts the arm's through ``OpenMicCapture`` (BF-1025 S2a), unless that
 * restart fails (``_restartCapture``). A press that opens a capture takes a
 * press-to-talk lease, on the browser or the local engine, and its grant
 * preempts a lease this controller holds (BF-1107).
```

**CC-E2** (#2034 F246(a))

SEARCH:
```ts
// BF-1029 S3 (#1964): the status store, not the speech module, so the 28 factory mocks of that module stay as they are.
```
REPLACE:
```ts
// BF-1029 S3 (#1964): the status store, not the speech module, so no factory mock of that module needs a new name.
```

*F246(a)'s "the contract's blocks and the files change together":* BF-1029 slice 3's contract is a merged record and is not edited; this contract's CC-E2 records the new text.

## 4. Tests

**Test files (keys).** A block whose id begins with one of these keys is a test block:

| Test file |
|---|
| TP `ui/src/components/profile/__tests__/ProfileChatTab.pressLease.bf1107.test.tsx` |

- **TP** (new, written whole):
  - Real ProfileChatTab, conversation controller, arbiter, `speechInput` and wake-word loop, and IntentSurface in L1.
  - Doubles: the network, a fake recognizer class, the speech-to-text hub of `ProfileChatTab.pressStop.bf1025s2a.test.tsx` (without worker states, with a switch that makes a scoped arm throw), the voice-activity tap, the meeting view and the workspace rail.
  - L1 replaces the loop's start and stop and the intent sound with no-ops, as `IntentSurface.audioRender.test.tsx:77-79` does.
- **Releasing state after a failed assertion:** L3 disposes its arm in a `finally`; L4 and L7 cancel their browser press-to-talk in a `finally`, and L8 stops its own in one. `afterEach` resets the loop, the live recognition, the controller, the leases, the spies, the stubs and the stores, and restores or removes the `scrollIntoView` property that `beforeEach` defines.

| Case | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|
| L1 | red | `currentHolder()` is `null`, expected `{ holder: 'press_to_talk', priority: PRIORITY_LOCAL_PRESS_TO_TALK }` (premise: the profile's scope armed, the main chat's armed, no holder) |
| L2 | red | the state is `fallback-armed`, expected `fallback-parked` (premise: the loop armed on one recognizer under `wake_word`; the profile's scope armed) |
| L3 | red | `{ state: 'listening', holder: conversation, legacy: true }` (premise: the conversation listened and held its lease; the profile's scope armed) |
| L4 | red | `{ profile: true, label: 'Stop listening' }`, expected `{ profile: false, label: 'Voice input' }` (premise: the browser press-to-talk holds 100 and its recognizer started) |
| L5 [second press] | green | (guard: no lease after the stop press) |
| L5 [unmount] | green | (guard: no lease after the unmount) |
| L6 | green | (guard: a failed start holds no lease and warns as today) |
| L7 [still capturing] | red | `currentHolder()` is `null` after the browser press-to-talk ends, expected the local lease |
| L7 [ended first] | green | (guard: a grant after the capture ended is released) |
| L8 | red | `reported` is 0, expected 1; `thrown` is `null`, the holder is `BROWSER_PRESS` and `started` is 1, as expected. With no lease, nothing is preempted and no report runs (premise: the profile's scope armed, its button "Stop listening") |

Totals: 10 new cases (6 red, 4 green). On the base `PRIORITY_LOCAL_PRESS_TO_TALK` is not exported, so the import reads `undefined` at run time. Where a red case's expected value holds `LOCAL_PRESS` (L1, L3, L7 [still capturing]), it shows `priority: undefined` there. Each red case still fails at the row's assertion, because the received value is `null` or the other value named.

**L8 guards round 1's R1 repair.** On c2's production files (`a3cb2a24d`) it is red with `{ thrown: Error('console refused'), holder: null, started: 0, reported: 1 }`: the report's throw makes `acquire` exit before the browser press-to-talk is granted. The other nine cases are green there.

**TP (new file `ui/src/components/profile/__tests__/ProfileChatTab.pressLease.bf1107.test.tsx`):**
```tsx
/** BF-1107 (#2034 F254): a profile's press-to-talk on the local speech engine holds a speech-arbiter lease while its
 *  capture runs. The main chat's hands-free capture and the wake-word loop yield to it, its grant preempts a
 *  conversation's lease, and a browser press-to-talk preempts it and ends it.
 *
 *  Real ProfileChatTab, IntentSurface (L1), conversation controller, speech arbiter, speechInput and wake-word loop.
 *  Doubles at the edges: the network, the browser's recognizer (a fake class), the speech-to-text hub (one job per
 *  armed capture, delivered to the listeners of that capture's scope, as in ProfileChatTab.pressStop.bf1025s2a.test.tsx,
 *  without its worker states), the voice-activity tap, the meeting view and the workspace rail. L1 also replaces the
 *  wake-word loop's start and stop and the intent sound with no-ops, as IntentSurface.audioRender.test.tsx does.
 */
import { act, cleanup, fireEvent, render, screen, type RenderResult } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

type CaptureScope = symbol | undefined;

/** The speech-to-text hub. `undefined` is the legacy scope (a conversation's open mic); a symbol is a scoped capture's:
 *  the main chat's is described 'main chat wake-word STT', a profile press capture's has no description. */
const stt = vi.hoisted(() => {
  const captures = new Map<CaptureScope, string[]>();
  const registrations = new Set<{ scope: CaptureScope; listener: (text: string) => void }>();
  const flags = { throwOnScopedArm: false };
  return {
    captures,
    flags,
    arm(scope?: symbol): () => void {
      if (scope !== undefined && flags.throwOnScopedArm) throw new Error('scoped arm refused');
      if (!captures.has(scope)) captures.set(scope, []);
      const jobs = captures.get(scope);
      return () => { if (captures.get(scope) === jobs) captures.delete(scope); };
    },
    disarm(): void {
      captures.delete(undefined);
    },
    listen(listener: (text: string) => void, scope?: symbol): () => void {
      const registration = { scope, listener };
      registrations.add(registration);
      return () => { registrations.delete(registration); };
    },
    heard(text: string): void {
      for (const jobs of captures.values()) jobs.push(text);
    },
    transcribe(): void {
      for (const [scope, jobs] of [...captures]) {
        for (const text of jobs.splice(0)) {
          for (const registration of [...registrations]) {
            if (registration.scope === scope && registrations.has(registration)) registration.listener(text);
          }
        }
      }
    },
    reset(): void {
      captures.clear();
      registrations.clear();
      flags.throwOnScopedArm = false;
    },
  };
});

vi.mock('../../../audio/transformersStt', () => ({
  armTransformersStt: (scope?: symbol) => stt.arm(scope),
  disarmTransformersStt: () => stt.disarm(),
  onTransformersTranscript: (listener: (text: string) => void, scope?: symbol) => stt.listen(listener, scope),
  onTransformersTranscribing: () => () => {},
  onTransformersProgress: () => () => {},
}));

vi.mock('../../../audio/voiceActivity', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../audio/voiceActivity')>()),
  subscribePcm: () => () => {},
}));

vi.mock('../MeetingView', () => ({
  MeetingView: () => <div data-testid="meeting-view-stub" />,
}));

vi.mock('../../workspace/WorkspaceFilesRail', () => ({
  WorkspaceFilesRail: () => <aside data-testid="workspace-files-stub" />,
}));

import { ProfileChatTab } from '../ProfileChatTab';
import { IntentSurface } from '../../IntentSurface';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import { useSettingsStore, type ConfigSnapshot } from '../../../store/useSettingsStore';
import type { Agent } from '../../../store/types';
import * as wakeWord from '../../../audio/wakeWord';
import { soundEngine } from '../../../audio/soundEngine';
import { startListening, stopListening, type ListeningHandle } from '../../../audio/speechInput';
import {
  armConversationMode,
  getConversationState,
  _resetConversationControllerForTests,
} from '../../../audio/conversationController';
import {
  currentHolder,
  PRIORITY_CONVERSATION,
  PRIORITY_LOCAL_PRESS_TO_TALK,
  PRIORITY_PRESS_TO_TALK,
  PRIORITY_WAKE_WORD,
  _resetForTests as resetMicArbiter,
} from '../../../audio/speechRecognitionArbiter';

const AGENT_ID = 'audio-host';
const PEER_ID = 'audio-peer';
const DM = 'dm';
const MAIN_CHAT_SCOPE = 'main chat wake-word STT';
const PAUSED_LINE = 'Hands-free listening paused: press-to-talk has the microphone.';
const LOCAL_PRESS = { holder: 'press_to_talk', priority: PRIORITY_LOCAL_PRESS_TO_TALK };
const BROWSER_PRESS = { holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK };
const WAKE = { holder: 'wake_word', priority: PRIORITY_WAKE_WORD };
const CONVERSATION = { holder: 'conversation', priority: PRIORITY_CONVERSATION };
const OFFLINE_STT_SNAPSHOT = {
  config: { cognitive: { offline_stt_enabled: true } }, secret_present: {},
  sections: [], domain_counts: {}, domain_order: [], section_count: 0,
  config_path: '', uptime_seconds: 0, csrf_token: '',
} as unknown as ConfigSnapshot;

interface FakeRecognizer {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((event: unknown) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  onspeechend: (() => void) | null;
  start: ReturnType<typeof vi.fn>;
  abort: ReturnType<typeof vi.fn>;
  stop: ReturnType<typeof vi.fn>;
}

const recognizers: FakeRecognizer[] = [];

let snapshotBefore: ConfigSnapshot | null;
let scrollIntoViewBefore: PropertyDescriptor | undefined;

function response(body: Record<string, unknown>): Response {
  return { ok: true, status: 200, json: () => Promise.resolve(body) } as Response;
}

function mkAgent(id: string, callsign: string): Agent {
  return {
    id,
    agentType: 'crew',
    callsign,
    displayName: '',
    pool: 'bridge',
    state: 'active',
    confidence: 1,
    trust: 0.5,
    tier: 'domain',
    isCrew: true,
    position: [0, 0, 0],
    department: 'science',
  } as Agent;
}

function resetStore(): void {
  useStore.setState({
    activeProfileAgent: null,
    activeProfileThreadId: null,
    activeThreadId: null,
    agents: new Map(),
    agentConversations: new Map(),
    threadIdByAgent: new Map(),
    chatThreads: new Map(),
    threadMessages: new Map(),
    artifactsByThread: new Map(),
    selectedArtifactId: null,
    meetingChatVisible: true,
    callAudioEnabled: true,
    typingAgent: null,
    voiceEnabled: false,
    wakeWordEnabled: false,
    chatDrafts: {},
  });
}

/** The lead's 1:1 chat in press-to-talk mode, speech output off; `wakeWord` turns wake-word mode on. */
function seed(opts: { wakeWord?: boolean } = {}): void {
  localStorage.setItem(`hxi_chat_tts_${AGENT_ID}`, '0');
  useStore.setState({
    activeProfileAgent: AGENT_ID,
    activeProfileThreadId: null,
    agents: new Map([
      [AGENT_ID, mkAgent(AGENT_ID, 'Host')],
      [PEER_ID, mkAgent(PEER_ID, 'Peer')],
    ]),
    agentConversations: new Map(),
    threadIdByAgent: new Map([[AGENT_ID, DM]]),
    chatThreads: new Map<string, AD791aChatThreadView>([[DM, {
      id: DM, title: DM, participants: ['captain', AGENT_ID], created_at: 1, last_active_at: 1, metadata: { is_default: true },
    }]]),
    threadMessages: new Map([[DM, []]]),
    callAudioEnabled: true,
    meetingChatVisible: true,
    typingAgent: null,
    voiceEnabled: false,
    wakeWordEnabled: opts.wakeWord === true,
  });
}

async function flush(): Promise<void> {
  for (let i = 0; i < 60; i += 1) await Promise.resolve();
}

async function settle(): Promise<void> {
  await act(async () => { await flush(); });
}

/** The profile's chat, with the main chat beside it when `withMainChat`; startup settled. */
async function renderView(withMainChat: boolean): Promise<RenderResult> {
  let view!: RenderResult;
  await act(async () => {
    view = render(withMainChat
      ? <><IntentSurface /><ProfileChatTab agentId={AGENT_ID} threadId={DM} /></>
      : <ProfileChatTab agentId={AGENT_ID} threadId={DM} />);
    await flush();
  });
  await settle();
  return view;
}

function micButton(): HTMLButtonElement {
  return screen.getByTestId('mic-indicator').closest('button') as HTMLButtonElement;
}

function pressMic(): void {
  fireEvent.click(micButton());
}

async function transcribe(): Promise<void> {
  await act(async () => { stt.transcribe(); await flush(); });
}

function postsTo(url: string): Array<Record<string, unknown>> {
  return vi.mocked(global.fetch).mock.calls
    .filter(([input, init]) => String(input) === url && init?.method === 'POST')
    .map(([, init]) => JSON.parse(String(init?.body ?? '{}')) as Record<string, unknown>);
}

const profileArmed = (): boolean =>
  [...stt.captures.keys()].some((scope) => typeof scope === 'symbol' && scope.description === undefined);
const mainArmed = (): boolean =>
  [...stt.captures.keys()].some((scope) => typeof scope === 'symbol' && scope.description === MAIN_CHAT_SCOPE);
const legacyArmed = (): boolean => stt.captures.has(undefined);
const pausedLine = (): string | null => screen.queryByTestId('stt-main-chat-yielded')?.textContent ?? null;
const micLabel = (): string | null => micButton().getAttribute('aria-label');

beforeEach(() => {
  stt.reset();
  recognizers.length = 0;
  wakeWord._resetForTests();
  stopListening();
  resetMicArbiter();
  _resetConversationControllerForTests();
  localStorage.clear();
  resetStore();
  snapshotBefore = useSettingsStore.getState().snapshot;
  // Every POST is answered at once. The voice health answer makes the profile's press capture a local one.
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    if (url === '/api/voice/health') {
      return Promise.resolve(response({
        primary_stt: 'transformers', engine: 'transformers', backend_available: true, healthy: true,
      }));
    }
    if (url.endsWith('/chat/history')) return Promise.resolve(response({ memories: [] }));
    if (/\/api\/threads\/[^/?]+\/messages\?limit=200$/.test(url) && method === 'GET') {
      const threadId = decodeURIComponent(url.match(/\/api\/threads\/([^/?]+)/)?.[1] ?? '');
      return Promise.resolve(response({ thread_id: threadId, messages: [] }));
    }
    if (url === `/api/agent/${AGENT_ID}/chat` && method === 'POST') return Promise.resolve(response({ response: 'Answer.' }));
    if (url === '/api/chat' && method === 'POST') return Promise.resolve(response({ response: 'Acknowledged.' }));
    return Promise.resolve(response({}));
  }));
  // A regular function, so `new` works (wakeWord.park.bf1099.test.ts:45-63).
  vi.stubGlobal('SpeechRecognition', vi.fn(function () {
    const recognizer: FakeRecognizer = {
      continuous: false,
      interimResults: false,
      lang: '',
      onresult: null,
      onerror: null,
      onend: null,
      onspeechend: null,
      start: vi.fn(),
      abort: vi.fn(),
      stop: vi.fn(),
    };
    recognizers.push(recognizer);
    return recognizer;
  }));
  scrollIntoViewBefore = Object.getOwnPropertyDescriptor(Element.prototype, 'scrollIntoView');
  Object.defineProperty(Element.prototype, 'scrollIntoView', { configurable: true, value: vi.fn() });
  vi.useFakeTimers();
});

afterEach(() => {
  // Runs after a failed assertion too: the views, the loop, the live recognition, the arm and every lease go here.
  cleanup();
  if (scrollIntoViewBefore) Object.defineProperty(Element.prototype, 'scrollIntoView', scrollIntoViewBefore);
  else Reflect.deleteProperty(Element.prototype, 'scrollIntoView');
  wakeWord._resetForTests();
  stopListening();
  _resetConversationControllerForTests();
  resetMicArbiter();
  vi.restoreAllMocks();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  localStorage.clear();
  resetStore();
  useSettingsStore.setState({ snapshot: snapshotBefore });
});

describe('BF-1107 a profile press-to-talk on the local engine holds a speech-arbiter lease', () => {
  it('L1 while a profile press-to-talk listens the main chat pauses its hands-free capture, and only the profile hears', async () => {
    useSettingsStore.setState({ snapshot: OFFLINE_STT_SNAPSHOT });
    vi.spyOn(wakeWord, 'startWakeWordLoop').mockResolvedValue(undefined);
    vi.spyOn(wakeWord, 'stopWakeWordLoop').mockImplementation(() => {});
    vi.spyOn(soundEngine, 'playIntentRouting').mockImplementation(() => {});
    seed({ wakeWord: true });
    await renderView(true);
    // Premise: the main chat's hands-free capture is armed, no holder has the microphone, no pause line.
    expect({ main: mainArmed(), profile: profileArmed(), holder: currentHolder(), paused: pausedLine() })
      .toEqual({ main: true, profile: false, holder: null, paused: null });

    pressMic();
    await settle();
    // Premise: the press armed the profile's local capture.
    expect(profileArmed()).toBe(true);
    // On the base: no holder.
    expect(currentHolder()).toEqual(LOCAL_PRESS);
    expect({ main: mainArmed(), paused: pausedLine() }).toEqual({ main: false, paused: PAUSED_LINE });

    stt.heard('Status report.');
    await transcribe();
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(postsTo(`/api/agent/${AGENT_ID}/chat`)
      .filter((body) => body.system_trigger !== true)
      .map((body) => body.message)).toEqual(['Status report.']);
    expect(postsTo('/api/chat')).toEqual([]);
    // The capture ended: no holder, the main chat listens again, the line is gone.
    expect({ main: mainArmed(), holder: currentHolder(), paused: pausedLine() })
      .toEqual({ main: true, holder: null, paused: null });
  });

  it('L2 a profile press-to-talk parks the wake-word loop, and the loop listens again after the capture', async () => {
    seed();
    await renderView(false);
    await wakeWord.startWakeWordLoop(() => undefined);
    // Premise: the loop listens through one recognizer and holds the wake-word lease.
    expect({ state: wakeWord.getWakeWordState(), recognizers: recognizers.length, holder: currentHolder() })
      .toEqual({ state: 'fallback-armed', recognizers: 1, holder: WAKE });

    pressMic();
    await settle();
    expect(profileArmed()).toBe(true);
    // On the base: still fallback-armed.
    expect(wakeWord.getWakeWordState()).toBe('fallback-parked');
    expect(wakeWord._getStateDetail()).toMatchObject({ heldBy: 'press_to_talk' });
    expect(recognizers[0].abort).toHaveBeenCalledTimes(1);

    stt.heard('Status report.');
    await transcribe();
    // After the capture: the loop re-armed on a new recognizer and holds the wake-word lease again.
    expect({
      state: wakeWord.getWakeWordState(),
      recognizers: recognizers.length,
      started: recognizers[1]?.start.mock.calls.length ?? 0,
      holder: currentHolder(),
    }).toEqual({ state: 'fallback-armed', recognizers: 2, started: 1, holder: WAKE });
  });

  it('L3 a profile press-to-talk preempts a conversation that holds the microphone', async () => {
    seed();
    await renderView(false);
    let dispose: () => void = () => undefined;
    act(() => { dispose = armConversationMode({ agentId: PEER_ID }); });
    try {
      // Premise: the conversation listens on the legacy capture and holds its lease.
      expect({ state: getConversationState(), holder: currentHolder(), legacy: legacyArmed() })
        .toEqual({ state: 'listening', holder: CONVERSATION, legacy: true });

      pressMic();
      await settle();
      expect(profileArmed()).toBe(true);
      // On the base: the conversation still listens and holds its lease.
      expect({ state: getConversationState(), holder: currentHolder(), legacy: legacyArmed() })
        .toEqual({ state: 'inactive', holder: LOCAL_PRESS, legacy: false });
    } finally {
      dispose();
    }
  });

  it('L4 a browser press-to-talk ends a profile press-to-talk that holds the microphone, visibly', async () => {
    seed();
    await renderView(false);
    pressMic();
    await settle();
    // Premise: the local capture is armed and its button shows it.
    expect({ profile: profileArmed(), label: micLabel() }).toEqual({ profile: true, label: 'Stop listening' });
    const info = vi.spyOn(console, 'info').mockImplementation(() => undefined);
    const handles: ListeningHandle[] = [];
    try {
      // The main chat's microphone button (IntentSurface.tsx) calls this with press-to-talk priority.
      act(() => { handles.push(startListening(() => undefined)); });
      // Premise: the browser press-to-talk holds the microphone and its recognizer started.
      expect(currentHolder()).toEqual(BROWSER_PRESS);
      expect(recognizers).toHaveLength(1);
      expect(recognizers[0].start).toHaveBeenCalledTimes(1);
      await settle();
      // On the base: the local capture is still armed and its button still says Stop listening.
      expect({ profile: profileArmed(), label: micLabel() }).toEqual({ profile: false, label: 'Voice input' });
      expect(info.mock.calls.some((args) => String(args[0])
        === `BF-1107: profile press-to-talk for agent ${AGENT_ID} ended: press_to_talk took the microphone`)).toBe(true);
    } finally {
      for (const handle of handles) handle.cancel();
    }
  });

  it.each(['second press', 'unmount'] as const)('L5 a profile press-to-talk releases its lease on a %s', async (how) => {
    seed();
    const view = await renderView(false);
    pressMic();
    await settle();
    // Premise: the capture is armed. On the base no lease is ever held: this case is a guard.
    expect(profileArmed()).toBe(true);
    if (how === 'second press') pressMic();
    else view.unmount();
    await settle();
    expect({ profile: profileArmed(), holder: currentHolder() }).toEqual({ profile: false, holder: null });
  });

  it('L6 a profile press-to-talk whose capture cannot start holds no lease and says so', async () => {
    seed();
    await renderView(false);
    stt.flags.throwOnScopedArm = true;
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    pressMic();
    await settle();
    expect(warn).toHaveBeenCalledWith(
      'Profile local speech capture could not start; capture stopped and press-to-talk remains available.',
    );
    expect({ profile: profileArmed(), holder: currentHolder(), label: micLabel() })
      .toEqual({ profile: false, holder: null, label: 'Voice input' });
  });

  it.each(['still capturing', 'ended first'] as const)(
    'L7 a profile press-to-talk made while a browser press-to-talk holds the microphone queues its lease [%s]',
    async (order) => {
      seed();
      await renderView(false);
      const handles: ListeningHandle[] = [];
      try {
        act(() => { handles.push(startListening(() => undefined)); });
        // Premise: the browser press-to-talk holds the microphone.
        expect(currentHolder()).toEqual(BROWSER_PRESS);
        pressMic();
        await settle();
        // The capture starts at once; its lease waits behind the browser press-to-talk.
        expect({ profile: profileArmed(), holder: currentHolder() }).toEqual({ profile: true, holder: BROWSER_PRESS });
        if (order === 'ended first') {
          pressMic();
          await settle();
          expect(profileArmed()).toBe(false);
        }
        act(() => { handles[0].cancel(); });
        await settle();
        // On the base ('still capturing'): no holder.
        expect(currentHolder()).toEqual(order === 'still capturing' ? LOCAL_PRESS : null);
        if (order === 'still capturing') {
          stt.heard('Status report.');
          await transcribe();
          expect(currentHolder()).toBeNull();
        }
      } finally {
        for (const handle of handles) handle.cancel();
      }
    },
  );

  it('L8 a console whose info throws during the preemption report does not stop the browser press-to-talk', async () => {
    seed();
    await renderView(false);
    pressMic();
    await settle();
    // Premise: the local capture is armed and its button shows it.
    expect({ profile: profileArmed(), label: micLabel() }).toEqual({ profile: true, label: 'Stop listening' });
    // Only the preemption report throws, so no other line this case reaches can fail because of it.
    const info = vi.spyOn(console, 'info').mockImplementation((...args: unknown[]) => {
      if (String(args[0]).startsWith('BF-1107: ')) throw new Error('console refused');
    });
    let thrown: unknown = null;
    try {
      // The main chat's microphone button (IntentSurface.tsx) calls this with press-to-talk priority.
      act(() => {
        try { startListening(() => undefined); } catch (err) { thrown = err; }
      });
      // On the base: no lease, so nothing is preempted and no report runs (reported 0).
      expect({
        thrown,
        holder: currentHolder(),
        started: recognizers[0]?.start.mock.calls.length ?? 0,
        reported: info.mock.calls.filter((args) => String(args[0]).startsWith('BF-1107: ')).length,
      }).toEqual({ thrown: null, holder: BROWSER_PRESS, started: 1, reported: 1 });
    } finally {
      stopListening();
    }
  });
});
```

**Existing tests (census; none changes).** Each is expected green on the candidate. A failure is a hard stop that goes to the Architect with the failing assertion.
- `ProfileChatTab.pressStop.bf1025s2a.test.tsx`. Its local presses happen in one of three ways:
  - with no holder (P3, P8, P9, P12, P14, G6);
  - while a press-to-talk lease at 100 is held and an arm is queued: in P16 the local lease queues and the case's `scopedArms: 1` still holds;
  - from a view whose arm effects run `endPressCapture()` before `armConversationMode` (`ProfileChatTab.tsx:2492`, `:2576`).
- `ProfileChatTabVoice.test.tsx`: `/api/voice/health` answers `{}` (`:95`), so `localSttHealthy` is false (`ProfileChatTab.tsx:250-254`) and the press uses the browser branch.
- The files that factory-mock `transformersStt` and count arms (§7's runs): the lease is taken and released around the same arms. No test file mocks the arbiter (Absence 3).

## 5. Enumeration (for the reviewer)

- **Arbiter acquirers (HEAD):** `conversationController.ts:421` and `speechInput.ts:130`. After §3, also `ProfileChatTab.tsx` (PC-E2).
- **Importers of the arbiter (HEAD):** `conversationController.ts:54`, `speechInput.ts:13`, `wakeWord.ts:30` and `IntentSurface.tsx:20`. After §3, also `ProfileChatTab.tsx` (PC-E1).
- **Production readers of the holder:**
  - `wakeWord.ts:28-29`, `:227-228`, `:421-448`;
  - `IntentSurface.tsx:17-18`, `:44-49`, `:131-145`, `:352`, `:357`;
  - holder-name labels at `WakeWordIndicator.tsx:44-46` and `:102`.
- **Readers as text:**
  - `ProfileChatTab.tsx?raw` is read at `voice.balancedEnd.test.tsx:20`, `ProfileChatTab.a2ui:26`, `.ad1062:10`, `.ad1075:6`, `.audioControl:82`, `.threadTranscript:28` and `.voicewave:12`. Their patterns are quoted in §15; none matches a changed line. The two no-emoji guards, `threadTranscript:541` and `voicewave:81`, apply, and §3's text is ASCII.
  - `singleEntry.guard.ad1308.test.ts:9-11` globs every production `.ts` and `.tsx` file under `ui/src` with `?raw`, the three changed files included. It flags only the `open*` initializer names (`:17-18`), and no changed line names one.
  - No file under `ui` imports `speechRecognitionArbiter.ts` or `conversationController.ts` directly with `?raw` (Absence 11). No script names any of the three. In `tests/`, `test_ad747_conversation_config.py:67`, `:70` name the controller in a scan of the backend's Python files, and `test_ad811c_group_a2ui.py:14` names ProfileChatTab in a docstring. Neither reads or imports a changed file (Absence 7).
- **Export names:** `speechRecognitionArbiter.ts` gains `PRIORITY_LOCAL_PRESS_TO_TALK`. `ProfileChatTab.tsx` and `conversationController.ts` keep theirs.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in its file at stage `final`.
- The baseline passes first, and the file is restored after every row.
- Each row runs only TP.
- Record the base tree and the sha256 of each mutated file; this is the campaign of record.

**Files:** `arb` = `speechRecognitionArbiter.ts`; `pct` = `ProfileChatTab.tsx`.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| A1 | arb | `export const PRIORITY_LOCAL_PRESS_TO_TALK = 90;` | `export const PRIORITY_LOCAL_PRESS_TO_TALK = 100;` | L4 |
| A2 | arb | `export const PRIORITY_LOCAL_PRESS_TO_TALK = 90;` | `export const PRIORITY_LOCAL_PRESS_TO_TALK = 74;` | L3 |
| P1 | pct | `                    if (!released && current()) { // BF-1107 (#2034 F254): the capture's lease, before it arms` | `                    if (false) {` | L1, L2, L3 |
| P2 | pct | `                        holder: 'press_to_talk',` | `                        holder: 'local_press_to_talk',` | L1 |
| P3 | pct | `                          if (released) releaseMicLease(granted); // BF-1107: a grant that comes after the capture ended` | `                          if (false) releaseMicLease(granted);` | L7 [ended first] |
| P4 | pct | `                          else lease = granted;` | `                          else lease = null;` | L5 [second press] |
| P5 | pct | `                          release(); // BF-1107: the capture ends; a browser press-to-talk has the microphone` | (empty) | L4 |
| P6 | pct | `                          if (current()) { setListening(false); setProcessing(false); } // BF-1107: the mic button shows it ended` | (empty) | L4 |
| P7 | pct | ``                            console.info(`BF-1107: profile press-to-talk for agent ${agentId} ended: ${by} took the microphone`);`` | (empty) | L4 |
| P8 | pct | `                      retain(() => { if (lease !== null) releaseMicLease(lease); });` | (empty) | L5 [second press], L1 |
| P9 | pct | `                          } catch { /* BF-1107: the capture has ended and the button is reset; only the report is lost */ }` | `                          } catch (err) { throw err; }` | L8 |

- Totals: 11 rows (2 arb, 9 pct). A1 and A2 each mutate the same line from stage `final`, so they do not interact.
- **No row holds `setProcessing(false)` apart from `setListening(false)`.** P6 removes both, and no case holds a processing visual at the moment of the preemption: the hub's transcribing subscription is a no-op. The processing half is held by reading only.
- **No row for `if (current())` alone.** When `onPreempted` runs, the arbiter has already invalidated the lease (`_preemptActive` clears it first), but the capture's cleanup has not run and `released` is false. `current()` is false then only between a render that changes the transcript owner and the effect cleanup that cancels the capture (`:617-621`); no case reaches that window.
- **No row for CC-E1 and CC-E2:** comments.
- **P7 and P9 (round 1, R1).** P7's line sits inside the report's `try`, and deleting it leaves an empty `try` (L4: no report). P9 makes the report's `catch` rethrow (L8: the throw makes `acquire` exit before the grant).

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB; never `ConsultedEvidence.test.tsx` or `IntentSurface.bf812.test.tsx`)

**Run M1 (2 files):** TP, `src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx`.

**Run A (12 files):**
- `src/components/profile/__tests__/ProfileChatTab.pressLease.bf1107.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx`
- `src/__tests__/ProfileChatTabVoice.test.tsx`
- `src/__tests__/ProfileChatTab.ad826.test.tsx`
- `src/__tests__/ProfileChatTab.bf301.test.tsx`
- `src/__tests__/ProfileChatTab.bf294.test.tsx`
- `src/__tests__/ProfileChatTab.bf300.test.tsx`
- `src/__tests__/ProfileChatTab.bf290.test.tsx`
- `src/__tests__/ProfileChatTab.bf292.test.tsx`
- `src/__tests__/ProfileChatTab.bf293.test.tsx`
- `src/__tests__/ProfileChatTab.conversationWiring.test.tsx`
- `src/__tests__/voiceE2E.smoke.test.tsx`

**Run B (12 files):**
- `src/__tests__/voiceE2E.preload.bf1029s2.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.preload.bf1029s2.test.tsx`
- `src/__tests__/ProfileChatTab.bf1029.test.tsx`
- `src/__tests__/ProfileChatTab.bf1022.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.crewScope.f9.test.tsx`
- `src/audio/__tests__/speechRecognitionArbiter.test.ts`
- `src/__tests__/IntentSurface.audioRender.test.tsx`
- `src/__tests__/wakeWord.park.bf1099.test.ts`
- `src/__tests__/WakeWordIndicator.park.bf1099.test.tsx`
- `src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts`

**Run C (12 files):**
- `src/components/profile/__tests__/ProfileChatTab.bf767.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.ad1291.e2e.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.bf1027.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.bf718.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.bf764.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.callGreeting.bf1023.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.groupReplyIdentity.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.issue1340.groupUnmount.test.tsx`
- `src/__tests__/AgentProfilePanel.avatarPlacement.test.tsx`
- `src/audio/__tests__/conversationController.test.ts`
- `src/__tests__/speechInput.test.ts`

**Run D (10 files):**
- `src/components/profile/__tests__/AgentProfilePanel.escape.ad1308s2.test.tsx`
- `src/__tests__/conversationSttRecovery.bf1029s3.test.ts`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`
- `src/audio/__tests__/voice.balancedEnd.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.threadTranscript.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.voicewave.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.a2ui.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.ad1062.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.ad1075.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.groupsend.test.tsx`

No `tsc` while a gate runs.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's, then §3's | From the saved prompt, on the base: write TP (the new file; its id begins with the key TP of §4's table), then AR-E1 to AR-E3, PC-E1, PC-E2, CC-E1, CC-E2 (stage `final`). Each SEARCH must match once on the working-tree (CRLF) form; check each §6 `old` once in stage `final`. | the base tree; the sha256 of the three edited files at `base` and at stage `final`, and of TP |
| M1 | Builder | TP | Write it on the base; run Run M1. §4's table must hold (6 red at the named assertions, 4 green; pressStop all green); a departure is a hard stop. | each case's result and its first failing assertion; TP's sha256 against the oracle |
| M2 | Builder | AR-E1 to AR-E3, PC-E1, PC-E2, CC-E1, CC-E2 | Runs A, B, C, D: all green | each run's counts and warning lines; the three production files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 (the runner's dry run first) | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - No `git stash`; stage by path.
- **Re-runs:**
  - If a mutated file's sha256 changes after the campaign, rerun that file's rows; if a named killer's case changes, rerun the rows it kills.
  - If a review round changes a block, emit the oracle again before the Builder applies it.

**Review round 1 repair (R1 to R11; the orchestrator emits the oracle again from this contract first).**
- **M1r (Builder):** TP as §4 now writes it, run as Run M1 on c2's production files (`a3cb2a24d`): L8 is red with `{ thrown: Error('console refused'), holder: null, started: 0, reported: 1 }`, and the other nine TP cases and pressStop are green. **The orchestrator** runs Run M1 on the base's production files in a scratch work tree, because the Builder may not write git state: §4's table holds (6 red at the named assertions, 4 green; pressStop all green). A departure is a hard stop.
- **M2r (Builder):** PC-E2 as repaired; Runs A to D, all green. Run A holds one case more than at c2 (L8). Records as for M1 and M2.
- **Campaign:** all 11 rows again. `ProfileChatTab.tsx`'s sha256 changed, and so did TP's shared `beforeEach` and `afterEach`.

## 8. What does not change

- **`speechInput.ts`, `wakeWord.ts`, `IntentSurface.tsx`, `WakeWordIndicator.tsx`, `transformersStt.ts`:** unchanged.
- **The arbiter's rules** (grant, preempt, queue, release, notify) and the priorities 100, 75 and 50: unchanged; one constant is added between them.
- **The browser press-to-talk path, the conversation's arm and lease, the main chat's yield (BF-1095) and the loop's park and re-arm (BF-1099):** their mechanics are unchanged. One outcome changes, as §2 governs: they now meet a holder that a profile's local press creates.
- **The local capture's arms, transcripts, sends, empty-transcript counters and failure messages:** unchanged.
- **Visible text:** no text is added or lengthened. The pause line and the parked label exist since BF-1095 and BF-1099, and a profile's conversation already showed them while a profile room was open.

## 9. Follow-ups

**Settled here:** #2034 F254, F246 (part (a); part (b) was repaired by BF-1090).

**Considered, deferred:**
- **The AD-760 one-shot local fallback shows the mic idle while its capture runs** (`ProfileChatTab.tsx:3514-3515`: `startLocalCapture(false); setListening(false);`). Older than this change. With it, the main chat's pause line names press-to-talk during that capture. Filed on #2034 after the merge.
- **On-device browser recognition** (`processLocally`): BF-1104 §9.

**Stated limits (not deferred):**
- A local press made while a browser press-to-talk holds the microphone queues its lease, and both listen until the browser press ends: priority 90 does not displace priority 100. Changing that order is outside this repair.
- Two local presses in two profile rooms: the second queues its lease behind the first, and both capture, as today.
- A preempted local capture drops what it heard but has not transcribed yet, as a stop press does (`:3345-3350`).

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1107 (#2034 F254, F246a), UI only. A profile's press-to-talk on the local speech engine (`ProfileChatTab.tsx` `startLocalCapture`) holds a speech-arbiter lease at the new `PRIORITY_LOCAL_PRESS_TO_TALK` (90) while its capture runs. The main chat's hands-free capture and the wake-word loop yield to it, its grant preempts a conversation's lease, and a browser press-to-talk (100) preempts it and ends it visibly. Two comments of `conversationController.ts` change. Contract: `prompts/bf-1107-profile-press-to-talk-takes-a-speech-arbiter-lease.md`, section 2.
>
> **Verify these properties:**
> 1. The lease is taken before `armWhisperStt(scope)` and its release is registered through `retain`, so each way the capture ends releases it: the transcript, a second press, `cancelCapture` (thread, agent, unmount), a worker error and the `catch` (L1, L2, L5, L6).
> 2. A queued grant is kept while the capture runs and released at once after it ended (L7).
> 3. 90 lies strictly between `PRIORITY_CONVERSATION` and `PRIORITY_PRESS_TO_TALK`: the local grant preempts a conversation's lease (L3), and a browser press-to-talk preempts the local lease instead of queueing (L4).
> 4. On preemption the capture is released, the button reads "Voice input" when the capture is current, and one `console.info` line names the holder (L4). The stale lease's release is a no-op (`speechRecognitionArbiter.ts:111-112`, `:191-196`). The report is best effort: a console whose `info` throws stops neither the cleanup nor the browser press-to-talk's grant and recognizer (L8).
> 5. With no other holder, the local capture's arms, transcripts and sends are unchanged; the census files of section 7 stay green.
> 6. Each new case asserts its premise first and its title starts with its case id. Every browser press-to-talk and arm a case creates is released in a `finally` or by `afterEach`, and `afterEach` restores or removes the `scrollIntoView` property that `beforeEach` defines.
> 7. The two comments of `conversationController.ts` state only what the code does.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; in this order)

**Before step 3:** `grep -c -F "### BF-1107 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's results, the run counts, the campaign of record, §12's browser run and any departures.
2. **`PROGRESS.md`:** a new top entry dated with the host's local date. The heading's first 120 characters must not contain the word `open`. The heading: `**BF-1107 (<date>), #2034 -- a profile's press-to-talk on the local speech engine pauses the main chat's hands-free listening and the wake word while it listens.**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; the Captain rebuilds `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - **The Captain sees** (§12);
   - "F254 and F246 of #2034 repaired";
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1107 -- a profile's local press-to-talk holds a speech-arbiter lease between press-to-talk and conversation (`<date>`, #2034 F254)
   - **The rule.** A profile's press-to-talk on the local speech engine holds a lease at PRIORITY_LOCAL_PRESS_TO_TALK (90) while its capture runs, released by each way the capture ends; a queued grant that comes after the capture ended is released at once. The holders that yield to a holder above the wake word (the main chat's hands-free capture, the wake-word loop) yield to it; its grant preempts a conversation's lease; a browser press-to-talk preempts it, and the local capture then ends visibly.
   - **Why.** #2034 F254: the local press took no lease, so the main chat's hands-free capture transcribed and submitted the same utterance and the wake-word loop's browser recognizer heard it.
   - **Not covered.** A local press made while a browser press-to-talk holds the microphone (its lease queues; both listen until the browser press ends); the AD-760 one-shot fallback's idle button.
   - **Rejected.** Priority 100 (a browser press-to-talk would queue behind it); a priority below conversation (a call's open mic and the press would both send); tie preemption in the arbiter; a second busy signal beside the arbiter; pausing and resuming the local capture.
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`:** no row. The Speech and voice rows (interval 180 days, lines 83-92) were last reviewed between 2026-11-29 and 2026-12-19; none is overdue on 2026-12-22, and none was examined.
6. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
7. **One documents commit,** staged by path. Verify that `gen_ad_ledger.py --check` exits 0 and `grep -c -F "### BF-1107 -- " DECISIONS.md` prints 1.
8. **#2034, after the merge (the orchestrator owns GitHub; #2034 stays open).**
   - In comment `7911160719`, change F254's `- [ ]` to `- [x]` in place, and add under it: `  - Done: repaired by BF-1107 in pull request #<n> (merge commit <sha>, <date>). Contract: prompts/bf-1107-profile-press-to-talk-takes-a-speech-arbiter-lease.md.`
   - In comment `7852763734`, do the same for F246, and add: `  - Part (a) repaired by BF-1107 in pull request #<n> (merge commit <sha>, <date>); part (b) by BF-1090.`
   - Then file §9's first deferred item as a new item.

## 12. PR text rules and the live check

**Title:** `HXI voice: a profile's press-to-talk on the local speech engine pauses the main chat's hands-free listening and the wake word while it listens` (no `AD-` or `BF-`, and none of close, fix or resolve).

**Body:**
- UI only. The Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- Decided by the Architect: the local press's lease and its priority between press-to-talk and conversation; it preempts a conversation's open mic, as the browser press already does (section 2).
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check below.
- Follow-ups: section 9.
- `Refs #2034`, with no closing word. It closes no issue.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers. **Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing; run the same pattern over the title and the body.

**The live check (the Captain's actions, after the merge).**

Prerequisites, all of them:
1. In `D:\ProbOS`, pull `main`, run `cd ui; npm run build`, then hard-refresh the HXI (Ctrl+Shift+R). No vessel restart.
2. Chrome or Edge, with the HXI's microphone permission granted.
3. Offline speech-to-text on in the vessel's configuration (`cognitive.offline_stt_enabled: true`); without it the main chat has no hands-free capture.
4. A crew member's 1:1 chat whose mic button's tooltip reads `Voice input (transformers · <model>)`, the local engine, with the model loaded (not `loading`). With `Voice input (browser)` the press already took a lease before this change, and the steps say nothing about it.
5. That chat's mic mode is press-to-talk (right-click the mic: press-to-talk is checked; it is the default).
6. Wake-word listening on (Bridge, Environment, the toggle titled 'Enable wake-word listening ("Computer…")'), then the Bridge closed.
7. No voice conversation or call open in any view.

Steps:
1. With the 1:1 chat open, look at the top centre of the window and at the wake-word indicator (bottom right). Expected: no "paused" line at the top; the indicator amber with its browser-recognition label.
2. Click the crew member's mic and say "Status report."
   - Expected while it listens: at the top centre "Hands-free listening paused: press-to-talk has the microphone."; the indicator dim with "Wake word paused: press-to-talk has the microphone."
   - Expected after: the crew member receives "Status report." once; the main chat ("Ask ProbOS...") sends nothing and the Ship's Computer does not answer; the top line goes away and the indicator turns amber again.
3. Open the main chat's input (click the "Ask ProbOS..." pill). Click the crew member's mic, then, without speaking, click the main chat's microphone button. Expected: the crew member's mic returns to idle, and the main chat's mic listens.
4. Paste what each step showed on #2034, labelled by step.

| Result | Decision |
|---|---|
| Steps 1 to 3 as expected | BF-1107 holds |
| Step 1: a paused line, or no indicator | check prerequisites 6 and 7; until step 1 holds, the steps say nothing about this change |
| Step 2: no paused line while the crew member's mic listens, or the Ship's Computer answers "Status report." | defect (check prerequisites 3 and 4 first) |
| Step 3: the crew member's mic still listens after the main chat's mic is clicked | defect |

**What the Captain cannot see:** the queued-lease order (L7), the release of a late grant, and the conversation preemption across views (L3). The unit cases hold them.

**Without the Captain:** the orchestrator can run this in Playwright against the worktree on the dev server `npx vite`, where `window.__store` exists, in the form of its BF-1104 run.
- **Setup:**
  - Chromium with `--use-fake-ui-for-media-stream --use-fake-device-for-media-stream`, microphone granted.
  - A fake `window.SpeechRecognition` (an init script that records instances on `window.__recognizers`).
  - Route `/api/voice/health` to `{ primary_stt: 'transformers', engine: 'transformers', backend_available: true, healthy: true }`.
  - Keep the speech worker's model requests pending with `context.route` (never fulfilled), so the local capture stays armed. If the worker's requests are not intercepted and its status reaches `error`, the capture ends by BF-1029's rule and the run says nothing about this change.
- **Steps and assertions:**
  1. `__store.getState().setWakeWordEnabled(true)`; wait for `[data-testid="wake-word-indicator"][data-state="fallback-armed"]`.
  2. Open a crew member's 1:1 chat and click its mic (`[data-testid="mic-indicator"]`'s button).
     - Premise: the button's `aria-label` is `Stop listening`, and `(await import('/src/audio/transformersSttStatus.ts')).getTransformersSttStatus().state` is `loading`.
     - Assert: `(await import('/src/audio/speechRecognitionArbiter.ts')).currentHolder()` equals `{ holder: 'press_to_talk', priority: 90 }`; the indicator's `data-state` is `fallback-parked`; its parked label reads `Wake word paused: press-to-talk has the microphone.`
     - On the base: the holder is `{ holder: 'wake_word', priority: 50 }` and the state stays `fallback-armed`.
  3. Click the mic again. Assert: within 1 s the holder is `{ holder: 'wake_word', priority: 50 }` and the state is `fallback-armed`.
  4. Click the mic, then call `(await import('/src/audio/speechInput.ts')).startListening(() => {})` in one awaited `page.evaluate`. Assert: the holder is `{ holder: 'press_to_talk', priority: 100 }` and the profile mic's `aria-label` is `Voice input`.
  5. If the vessel's configuration has offline speech-to-text on, also assert in step 2 that `[data-testid="stt-main-chat-yielded"]` reads `Hands-free listening paused: press-to-talk has the microphone.`; record whether it was on.
  6. Record the boxes of the indicator and, when shown, of the pause line at 1280 x 720 and 390 x 844 while parked.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists `speechRecognitionArbiter.ts`, `ProfileChatTab.tsx`, `conversationController.ts`, TP, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
3. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1107 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [Android, Manage audio focus](https://developer.android.com/media/optimize/audio-focus) and [Android Developers Blog, respecting audio focus](https://android-developers.googleblog.com/2013/08/respecting-audio-focus.html). A short use (capture or playback under about 45 s) requests transient focus and abandons it with the same request object when it ends; a holder that loses focus transiently pauses and resumes when it is regained; a permanent loss means clean up.
  - **Absorbed:** the local press is a transient holder that releases the lease it was granted; the main chat and the wake loop already pause and resume (BF-1095, BF-1099); a local press preempted by a newer browser press cleans up.
  - **Adapted:** Android gives focus to the newest request; the arbiter keeps BF-318's priority order with ties queued, and the new priority puts the browser press above the local one.
- Internal: BF-318 (the arbiter), BF-1095 (the main chat's yield), BF-1099 (the loop's park), BF-1090 (capture scopes), BF-1025 S2a (the press lifecycle).
- `docs/research/reference-projects.md`, judged on 2026-12-22: the Speech and voice rows (lines 83-92) are not overdue, and none was examined. Overdue and not relevant here: line 50's row, AgentSkills.io (line 69) and MCP Apps (line 70), which are considered and deferred.
- Blind spots settled:
  - the wake loop also heard the press (L2);
  - a queued grant after the capture ended (L7);
  - a call's open mic and the press both sending (L3, the priority);
  - a browser press that would queue behind a local one (L4, the priority);
  - a failed start (L6);
  - a console that throws while the preemption is reported, inside the browser press-to-talk's `acquire` (L8).

## 15. Verified Against Codebase (2026-12-22 at HEAD `7be0dc35c3208571ee10a421224b5592505dc8e4`)

```
speechRecognitionArbiter.ts
  :9-11    the header's holder list, ending "ConversationController (AD-747, consumer of this arbiter)."
  :25-27   " *" / " * Same-priority rule: the second request queues; no tie-break preemption." / " */"
  :29-31   PRIORITY_PRESS_TO_TALK = 100; PRIORITY_CONVERSATION = 75; PRIORITY_WAKE_WORD = 50
  :86-106  acquire: no holder -> _grantSync; higher -> _preemptActive + _grantSync; else queued, returns null
  :108-129 release: stale -> return (:111-112); onReleased; queue snapshot; _promoteNext (:127); _notifyHolderChange (:128)
  :132-135 currentHolder; :142-145 onHolderChange
  :158-171 _grantSync: onAcquired (:168) then _notifyHolderChange (:169)
  :191-196 _preemptActive: _activeLease = null before preempted.onPreempted
  :200-220 _promoteNext: onAcquired(next.pendingLease) (:219)
speechInput.ts
  :85-103  startListening: previous.stopAndFlush(), then acquire
  :128-148 acquire: holder 'press_to_talk', priority PRIORITY_PRESS_TO_TALK by default; onPreempted cancels, calls onEnd
  :150-166 cancel releases the lease
wakeWord.ts (BF-1104's lines)
  :363-372 park at the start under a holder above the wake word
  :411-416 priority PRIORITY_WAKE_WORD, holder 'wake_word'
  :421-424 _holderAboveWakeWord; :435-448 _onHolderChange (park; re-arm on a microtask); :452-458 _park
  :190 export async function startWakeWordLoop; :753 _getStateDetail; :758 _resetForTests
IntentSurface.tsx
  :17-20 the arbiter imports; :44-49 micHolderAboveWakeWord; :76 export function IntentSurface()
  :131-145 the holder state and its subscription; :262-307 the loop effect; :340-368 the hands-free capture
  :347 Symbol('main chat wake-word STT'); :352, :357 the drops; :1048-1071 the pause line (:1069 its text)
  :2547 the main chat's startListening (press-to-talk priority)
WakeWordIndicator.tsx :44-46 micHolderLabel ('press_to_talk' -> 'press-to-talk'); :102 the parked label
ProfileChatTab.tsx
  :17-18 the speechInput import and the next line; :45-50 the transformersStt import
  :233-240 transformersTitle ("Voice input (transformers · <model>)"); :250-254 localSttHealthy
  :596-616 cancelBrowserListening, cancelCapture, endPressCapture; :617-621 cancelCapture on agent/thread change and unmount
  :681-690 a worker error cancels the capture
  :2463-2472 the arm effect disarms in press-to-talk mode; :2492, :2576 endPressCapture before an arm
  :2535, :2746 the released cue on 'inactive'; :2763 the arm effect's dependencies; :3051 the cue
  :3340-3372 the press handler's stop, wait and conversation branches; :3392-3416 startBrowserCapture
  :3417-3466 startLocalCapture (:3432-3435 retain; :3456-3458 the SEARCH of PC-E2)
  :3467-3518 the engine choice (:3514-3515 the AD-760 one-shot fallback); :3539-3542 the aria-label
conversationController.ts
  :38-42 the header sentence (CC-E1); :60 the F246(a) comment (CC-E2)
  :389-473 armConversationMode (:421-454 the lease and onPreempted; :455-469 a queued arm)
  :501-513 _wireSubscriptionsAndListen (:504 armWhisperStt()); :569-584 _restartCapture; :949 _resetConversationControllerForTests
transformersStt.ts :841-874 armTransformersStt per scope; :927-929 onTransformersTranscript per scope
Test precedents
  ProfileChatTab.pressStop.bf1025s2a.test.tsx :45-108 the hub; :190-202 the mocks; :274-283, :329-361, :407-418 the helpers;
    :556-990 P1 to P16 (P16 :949-990)
  ProfileChatTabVoice.test.tsx :76-96 (/api/voice/health answers {}); :141-158 two views, browser path
  wakeWord.park.bf1099.test.ts :45-63 the fake recognizer; :92-118 startListening as the main chat's press
  IntentSurface.audioRender.test.tsx :77-79 the loop and sound spies; :88-93 the settings snapshot
  ProfileChatTab.groupReplyIdentity.test.tsx :97-98, :154-157 the scrollIntoView descriptor saved, defined, then restored or removed
?raw patterns read (ProfileChatTab.tsx): voice.balancedEnd :396-409 (PTT_TTS_WATCHDOG_MS, ttsWatchdogRef);
  a2ui :77-251 (parse/A2UI strings); ad1062 :181-220 (greeting strings); ad1075 :10-40 (scroll and resize strings);
  audioControl :1067-1068 (not speechSynthesis.cancel|_activeAudio.pause|callMicEnabled; not toggleOutputAudio..stopSpeaking);
  threadTranscript :541-605 (no emoji; transcript strings); voicewave :21-81 (conversation strings; no emoji)
```

### Absence Verified (2026-12-22, HEAD `7be0dc35c`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | `ProfileChatTab.tsx` imports nothing from the arbiter | Grep `speechRecognitionArbiter'` in `ui/src`, non-test | `conversationController.ts:54`, `speechInput.ts:13`, `wakeWord.ts:30`, `IntentSurface.tsx:20` | yes |
| 2 | the arbiter has two production acquirers and no API that removes a queued request | Grep `_arbiterAcquire\(\|\bacquire\(\{` in `ui/src`, non-test; read `speechRecognitionArbiter.ts` whole (220 lines) | `conversationController.ts:421`, `speechInput.ts:130`; the exports are `acquire`, `release`, `currentHolder`, `onHolderChange`, `_resetForTests` and the constants | yes |
| 3 | no test mocks the arbiter | Grep `vi\.mock\([^)]*speechRecognitionArbiter` in `ui/src` | no matches | yes |
| 4 | holder-name readers | Grep `press_to_talk\|holder ===\|\.holder\b` in `ui/src`, non-test | `speechInput.ts:74`, `:131`; arbiter `:34`, `:93`, `:101`, `:134`, `:161`, `:213`; `wakeWord.ts:423`; `IntentSurface.tsx:48`; `WakeWordIndicator.tsx:45`, `:46` | yes |
| 5 | holder-state readers | Grep `currentHolder\|onHolderChange` in `ui/src`, non-test | arbiter `:132`, `:138`, `:142`, `:167`; `wakeWord.ts:28`, `:29`, `:227`, `:228`, `:366`, `:415`, `:435`; `IntentSurface.tsx:17`, `:18` | yes |
| 6 | no test asserts the local press takes no lease | Grep `speechRecognitionArbiter` in `ui/src/components/profile/__tests__`; Grep `currentHolder` in `ProfileChatTabVoice.test.tsx` | profile tests: `bf1088:95`, `bf918:63`, `crewScope.f9:84` (reset only), `pressStop:250` (acquire and release at 100, P7, P13, P16); Voice: `:40`, `:138`, `:154`, `:157`, browser path | yes |
| 7 | no script or Python test reads or imports the three changed files; three Python test lines name them | Grep `speechRecognitionArbiter\|ProfileChatTab\|conversationController` in `scripts` and in `tests`, at c2 `a3cb2a24d` (the same as `git grep -n -E 'speechRecognitionArbiter\|ProfileChatTab\|conversationController' a3cb2a24d -- scripts tests`) | `scripts`: no matches. `tests`: `test_ad747_conversation_config.py:67`, `:70` (the string `conversationController`, which `:69-76` forbids in `src/probos/**/*.py`, a scan of the backend), `test_ad811c_group_a2ui.py:14` (a docstring) | yes |
| 8 | `mic-indicator` is rendered only by ProfileChatTab's MicIndicator | Grep `mic-indicator\|MicIndicator` in `ui/src/components`, non-test | `MicIndicator.tsx:16`, `:22`, `:24`, `:25`, `:47`, `:62`, `:75`, `:97`, `:115`; `ProfileChatTab.tsx:55`, `:476`, `:486`, `:772`, `:840`, `:2765`, `:3547`, `:3583` | yes |
| 9 | the stubbed components have one importer | Grep imports of `MeetingView` and `WorkspaceFilesRail` in `ui/src`, non-test | `ProfileChatTab.tsx:81`, `:102` | yes |
| 10 | TP's hub covers every production import of `transformersStt` | Grep importers of `transformersStt` in `ui/src`, non-test | `conversationController.ts:59` (arm, disarm, transcript), `transformersWorker.ts:31` (types only), `useMeetingMic.ts:21-23` (arm, disarm, transcript), `IntentSurface.tsx:15` (arm, transcript, transcribing), `ProfileChatTab.tsx:50` (arm, transcript, transcribing, progress) | yes |
| 11 | no file under `ui` imports `speechRecognitionArbiter.ts` or `conversationController.ts` directly with `?raw`; one glob reads all three changed production files as text | at c2 `a3cb2a24d`: Grep `(speechRecognitionArbiter\|conversationController)(\.ts)?\?raw` in `ui`, excluding `node_modules`; Grep `import\.meta\.glob` in `ui`, excluding `node_modules` | no matches; `singleEntry.guard.ad1308.test.ts:9` (patterns `:10`: every `.ts` and `.tsx` under `ui/src` outside the test folders and test files; `query: '?raw'` `:11`), which flags only `.openAgentProfile`, `.openGroupChatThread`, `.openWardRoom` and their bare calls (`:17-18`) | yes |

## Build notes

Written at M3 on 2026-12-22 from the tree at `df1c24f3c` (the HXI batch branch `fix/bf-1107-1108-1109-hxi-lease-and-crew-scope-token-sites-20261222`, which holds this change, BF-1108's and BF-1109's), the Builders' reports and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (10 new cases in 1 new file, `ProfileChatTab.pressLease.bf1107.test.tsx` (TP), at the repaired candidate; 6 of the 59 cases of TP and the existing press-to-talk stop file red on the base; 11 mutation rows); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-22 (wave 7 of the HXI queue), written against `7be0dc35c` (BF-1104's candidate merged with main `52a97a8fc`); none of its three production files is one BF-1104 changes, and this change is built on main `52a97a8fc`. The build took two review rounds: round 1 (the whole candidate) returned `NOT READY` with eleven findings (six P3 and five size findings) and none in the design, and round 2 (the delta of the repair) returned `READY` with `Size findings: 0`.

### What was built

- `271f3c934` BF-1107: the build prompt (a profile's press-to-talk on the local speech engine holds a speech-arbiter lease, so the main chat's hands-free capture and the wake word yield to it)
- `441b43e80` BF-1107, M1: the tests (red first on the base)
- `a3cb2a24d` BF-1107, M2: a profile's press-to-talk on the local speech engine holds a speech-arbiter lease (#2034 F254, F246(a)) (candidate c2, reviewed in round 1)
- `343452fa1` BF-1107: the contract after review round 1 (the Architect's 35 pairs on the findings R1 to R11)
- `0fdd8d3f3` BF-1107, round 1 repair: the preemption report cannot escape the arbiter's call, and the test file's single-use helpers are inlined (R1, R2, R7 to R11) (candidate c3, reviewed in round 2)
- `96fc53138` Merge BF-1107's reviewed candidate (c3, 0fdd8d3f3) into the HXI batch branch

The branch of BF-1108 and BF-1109 starts from `343452fa1`; this change's round-1 code repair (`0fdd8d3f3`) reached the batch by a merge commit. The change's own files, `git diff --numstat 52a97a8fc 0fdd8d3f3 -- ui`:

```
7	4	ui/src/audio/conversationController.ts
12	0	ui/src/audio/speechRecognitionArbiter.ts
27	0	ui/src/components/profile/ProfileChatTab.tsx
510	0	ui/src/components/profile/__tests__/ProfileChatTab.pressLease.bf1107.test.tsx
```

The three production files are the contract's blocks (the arbiter: the new priority constant `PRIORITY_LOCAL_PRESS_TO_TALK = 90`; `ProfileChatTab.tsx`: the lease taken in `startLocalCapture` before `armWhisperStt(scope)`, released through `retain`, and the best-effort preemption report; `conversationController.ts`: two comments); TP is the section 4 block written whole.

| File | Base (main `52a97a8fc`) | At c3 |
|---|---|---|
| `speechRecognitionArbiter.ts` | `EA825F33DB0B23AA458198207C0541E80DA58F2ABAB684DD7A71E6CF0CD6C3E2` | `4821E3B3AA172EE4C308039D107BA90DC4B3B586A47185FFDA38960767BCF2FB` (10,459 bytes) |
| `ProfileChatTab.tsx` | `48F5A597AEF481A1AD80F27E1B48F5557CA1FFF8F0355F41FE7CD9C22D521FC6` | `EE3002A7B9BCCC4C8A7F97AA8262813CDFF063829E199FA4731109E2B409F26C` (201,327 bytes) |
| `conversationController.ts` | `5622BD3FB498AB2B88C203673F8BEBD0162F7F98181054B9D3D7CB5C4D98F2FC` | `46FF96DF2727BC0057B93F9725ED228BDA484DBE65B4F4F16D2153301B7F04BD` (43,628 bytes) |
| `ProfileChatTab.pressLease.bf1107.test.tsx` (new) | none | `48625732B8E2FB6A5B31F52B47EE5192F4A3C396A94808DAD9F94A397286C4D8` (21,872 bytes) |

The four files equal the files the orchestrator's script emitted from the contract's blocks (working-tree line endings, CRLF), at c2 and again after round 1's repair. In the batch head `ProfileChatTab.tsx` is `D715D694B21253BAE9DB00580D86BFDEA62923B3CC6357DE27951CB76C48A658` (201,921 bytes: with BF-1108's changes merged in; the two changes touch different lines).

### Red first (M1) and the focused set (M2)

The Builders' guarded runs (`vitest_guarded.ps1`, one worker, a 1,024 MB cap; read by the orchestrator from the saved logs in `%TEMP%\hxi-capped`), and the orchestrator's own runs:

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run M1r (TP and the press-to-talk stop file; the Builder of the repair, `m1r-bf1107`) | c2's production files, c3's tests | 2 | 1 failed (L8), 58 passed (59) |
| The same two files after the code repair (the Builder, `m2r-bf1107-m1`) | c3 | 2 | 59 passed |
| Run A (12 files; the Builder) | c3 | 12 | 147 passed (146 at c2) |
| Run B (12 files; the Builder) | c3 | 12 | 126 passed |
| Run C (12 files; the Builder) | c3 | 12 | 250 passed |
| Run D (10 files; the Builder) | c3 | 10 | 177 passed |
| The base's red table (the orchestrator, `bf1107-base-r1-red`: TP copied into a base-state scratch tree) | main `52a97a8fc`'s production files, c3's tests | 2 | 6 failed (L1, L2, L3, L4, L7 [still capturing], L8), 53 passed (59) |
| The consolidated focused set of the three changes of the batch (78 files in seven guarded runs of at most 12; the orchestrator, `batchfocus-1` to `batchfocus-7`) | the batch head after merging main and this change's c3 | 78 | 1,125 passed |

The act-warning counts of the repair's runs equal c2's (84, 22, 0 and 2 in Runs A to D). L8, the one case round 1 added, is red on c2's production file at its assertion after its premise passed (expected `{ thrown: null, holder: { holder: 'press_to_talk', priority: 100 }, started: 1, reported: 1 }`, received `{ thrown: Error('console refused'), holder: null, started: 0, reported: 1 }`): a console whose `info` throws made the arbiter's `acquire` exit before the browser press-to-talk was granted.

### Campaign of record

The orchestrator's runner `run_rows_bf1107.py` (not in the repository; a row counts as killed only when EVERY case id its cell names fails), one guarded run (one worker) of TP per row, the file restored and hashed after each run, on the candidate's tree. First on c2 (`bf1107-rows`, 03:53 local on 2026-12-22: 9 cases of TP), then again on c3 (`bf1107-r1-rows`, 12:25:23 to 12:27:55Z: 10 cases), because round 1's repair changed the production file and TP. On c3 BASE passes 10 of 10 and every row is killed by the cases it names (0 restore failures, every file restored to its hash):

| Row | File mutated | Failed cases on c3 |
|---|---|---|
| A1 | `speechRecognitionArbiter.ts` | 2 of 10: L4, L8 |
| A2 | `speechRecognitionArbiter.ts` | 1 of 10: L3 |
| P1 | `ProfileChatTab.tsx` | 6 of 10: L1, L2, L3, L4, L7 [still capturing], L8 |
| P2 | `ProfileChatTab.tsx` | 4 of 10: L1, L2, L3, L7 [still capturing] |
| P3 | `ProfileChatTab.tsx` | 1 of 10: L7 [ended first] |
| P4 | `ProfileChatTab.tsx` | 6 of 10: L1, L2, L5 [second press], L5 [unmount], L6, L7 [still capturing] |
| P5 | `ProfileChatTab.tsx` | 1 of 10: L4 |
| P6 | `ProfileChatTab.tsx` | 1 of 10: L4 |
| P7 | `ProfileChatTab.tsx` | 2 of 10: L4, L8 |
| P8 | `ProfileChatTab.tsx` | 6 of 10: L1, L2, L5 [second press], L5 [unmount], L6, L7 [still capturing] |
| P9 | `ProfileChatTab.tsx` | 1 of 10: L8 |

### Type check, the whole UI suite and a real-browser check

- `npx tsc -b` through `tsc_guarded.ps1`: **exit 0** on c3 (20.4 s, peak 1,350 MB), and on the batch's branch head `5ba2ebfb4` (21.7 s, peak 1,435 MB: milestone `bf1109-c3-5ba2ebfb4`, which holds this change at c2's production code). On the batch head `9a3df884d` (`ui` tree `1468fb820ec667ee58f8ea579022eb18be18b278`, the tree of every later commit: they change contract text only), milestone `batch1-merged-ui1468fb82` at 16:09:52Z 2026-12-22, run while the main lane's gate `bf-1106` was running (the Architect's ruling of 2026-12-18 on #2173: one guarded run per milestone): **exit 0** in 23.6 s (peak 1,366 MB, start charge 74.3%).
- The whole UI suite through `run_suite_bf1089.ps1` (one worker, two shards, no gate running): on c2, shard 1 alone, in a scratch work tree: 284 files, 3,518 passed (632.1 s, peak 1,381 MB, 10:54:47 to 11:05:21Z; the operator's archive file unchanged); the second shard was not run on c2. On the batch head: on the batch head `12a495ef0` (`ui` tree `1468fb820ec667ee58f8ea579022eb18be18b278`): shard 1/2 (label `batch1-s1of2-12a495ef0`, 17:19:27 to 17:29:44Z 2026-12-22) **exit 0**, 286 files and 3,545 tests passed (616.8 s, peak 1,392 MB); shard 2/2 (label `batch1-s2of2-12a495ef0`, 17:29:54 to 17:39:14Z) **exit 0**, 286 files, 3,289 tests passed and 1 skipped (560.8 s, peak 1,471 MB); together 572 files and 6,834 tests passed, 1 skipped; no gate was running (the main lane ran single pytest processes beside them), and the operator's live archive file was unchanged after each shard. The main lane's merge of `origin/main` (`8cb5184f5`: the music host client's bound; no file under `ui/`) came after the shards and changes no `ui/` file, so the batch's `ui` tree is the same at the gate.
- A real-browser check by the orchestrator at c3 and at the base (record `live-bf1107-chromium.md`, outside the repository): Chromium through Playwright against two vite dev servers (the candidate's work tree and the base's), every request answered inside the browser (the speech worker's model request held forever, so the capture stays armed), a fake offline speech-to-text setting. On the candidate a local press took `{press_to_talk, 90}`, parked the wake word with the label "Wake word paused: press-to-talk has the microphone.", a browser press-to-talk preempted it (the holder became `{press_to_talk, 100}`, the profile mic returned to "Voice input" and the `BF-1107:` info line was logged), and with offline speech-to-text on the main chat's strip showed "Hands-free listening paused: press-to-talk has the microphone."; the base took no lease in any of these (the holder stayed `{wake_word, 50}`, both captures live, no strip). Layout note, not a defect of this change: BF-1095's pause strip wraps to three lines at 390 px and overlaps the top-left launcher; with this change the local-engine press reaches it for the first time.

### Review

Each round a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builders), by reading.

- **Round 1** (the whole candidate c2): `NOT READY`, `Size findings: 5`, eleven findings and none in the design (the lease's release on every way the capture ends, the queued grant, the priorities, the arbiter's rules, the consumers). R1: the preemption handler's `console.info` was not contained, so a console that throws made the arbiter's `acquire` exit before the browser press-to-talk was granted. R2: the test file's `scrollIntoView` prototype stub was never restored. R3: the contract denied raw readers that its own glob (`import.meta.glob(..., { query: '?raw' })` in the single-entry guard) includes. R4: Absence row 7 searched less than it claimed. R5: the mutation rationale called an invalidated lease active. R6: the stated limit did not say that 90 against 100 is not a tie. R7 to R11 (size): five single-caller test helpers. The Architect repaired it: 35 pairs on the contract, the report moved into a `try` whose `catch` swallows only the report (PC-E2), the new case L8, the `scrollIntoView` descriptor saved and restored, and the five helpers inlined (R7 to R11 deleted in this round, with the round's other repairs).
- **Round 2** (the delta c2 to c3: the contract's 35 pairs, `ProfileChatTab.tsx`'s four lines and TP): `READY`, `Size findings: 0`. R1 to R11 resolved; the delta changed no shared contract (the arbiter's API and rules are untouched, and so are the other holders' handlers). One P3 finding recorded as a follow-up (injected-only, not a regression): `release()`'s own cleanup `catch` calls `console.warn` uncontained, so a cleanup that throws and a console whose `warn` throws interrupt the browser press-to-talk's grant (see below).

### Departures

None in the design. The contract's text changed after the build: 35 pairs after round 1 (A1 to A35: the Architect's; two were adjusted by the orchestrator before they were applied, as the commit message of the contract repair names: A27, because the base's red table is run by the orchestrator in a scratch tree (the Builder may not write git state), and A35, because Absence row 11 follows row 10). `ProfileChatTab.tsx` and TP changed after round 1 (c3; the Builder's edits equal the oracle's re-emission). The conversation controller's two comments and the arbiter did not change after M2.

### Findings recorded

- **To be filed on #2034 after the merge, after a duplicate search:** round 2's P3 (injected-only, older than this change): `startLocalCapture`'s `release()` runs each cleanup in a `try` whose `catch` calls `console.warn` uncontained; `onPreempted` calls `release()` first, and the arbiter calls `onPreempted` inside `_preemptActive` before `_grantSync`, so a cleanup that throws AND a console whose `warn` throws interrupt the browser press-to-talk's grant; the AD-760 one-shot local fallback shows the mic idle while its capture runs (`ProfileChatTab.tsx` `startLocalCapture(false); setListening(false);`: older than this change; with it the main chat's pause line names press-to-talk during that capture); BF-1095's pause strip at 390 px (the layout note above).
- **Stated limits** (section 9): a local press made while a browser press-to-talk holds the microphone queues its lease and both listen until the browser press ends (90 does not displace 100); two local presses in two profile rooms both capture; a preempted local capture drops what it heard but has not transcribed yet, as a stop press does.
