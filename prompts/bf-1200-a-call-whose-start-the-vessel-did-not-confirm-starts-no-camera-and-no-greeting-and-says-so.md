# BF-1200 -- A call whose start the vessel did not confirm starts no camera and no greeting, and says so

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31

**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2027-01-01: after round 1 of the contract review (seven findings, which the Architect held true against the tree: the wrapped note could lie under the open menu, so the call bar now aligns its items to the bottom (the new block PC-6) and the page gains a narrow-chat step; the clearing claim did not match the effect; a Start that never gets an answer leaves the Call button disabled (now a Limit and a follow-up row); the focus limit; the greeting description; the action premises of four cases; the count of the duplicate search) and, by the orchestrator, after round 2 (three P4 text findings, each verified against the code: the focus request and the disabled field, the late failure and the live-thread guard, and the speech predicate; one comment of PC-4 follows the same finding; no round 3, under the lane's rule for text-only repairs). After the code review (round 1, one P4 finding, verified by the orchestrator) one line of the test file moved: L-2 enters its `try` before `open()`, so that its held answer is settled when the setup fails. The mutation rows and the other blocks are as the Architect first wrote them.

**Status:** revision 2, after round 2 of the contract review
**Issue:** #2034 (F471). It stays open.
**Depends on:** BF-1023 and BF-1027 (the greeting and the live-call notice; merged) and BF-1198 (it changed other lines of the same production file). It shares no production or test file with BF-1201 or BF-1202. All three add entries to `DECISIONS.md` and `PROGRESS.md`.
**Tests:** 13 new runs in 1 new file. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `310f8d23f934a87a9d6966cbf8f91349e6b20eb9` (read at `0fc581fe4bbf5b85ddd4b6741401815a0dbe2024`). The orchestrator re-anchors on the tree the batch is built on.

## 0. Scope

The Call button of a 1:1 crew chat: Video call and Audio call. UI only.

**Short names:** **PC** `ui/src/components/profile/ProfileChatTab.tsx`; **CM** `ui/src/components/profile/CallMenu.tsx`; **TH** `ui/src/components/sidebar/threadApi.ts`; **GH** `ui/src/components/profile/GroupChatHeader.tsx`; **TA** `ui/src/components/profile/__tests__/ProfileChatTab.callNotStarted.bf1200.test.tsx` (new).

**X** and **Y** are two crew members. "The write" is the PATCH of the thread's `meeting_active`.

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| PC-1 to PC-6, TA | 13 | 11 fail, 2 pass | 1 to 15 | 630 files, 7,815 passed |

## 1. Problem

`handleStartCall` (PC:1547-1575) gets a thread if the chat has none, writes `meeting_active`, and then goes on whatever the answer was.

1. **The write failed.** `setMeetingActive` returns `null` for an answer that is not OK, for a request that fails, and for a body that is not JSON, is `null` or has no text `id` (TH:574-590, 673-689). A request that never ends returns nothing at all (Limits). After a `null`, the page still starts the camera for a Video call (PC:1568). For a Video call and for an Audio call it still asks the crew member for a greeting (PC:1571), unless the chat has a recent exchange (PC:1504).
   - By reading, the reply goes into the chat unless the Captain has sent a message since, or the reply is empty, begins with `(` or is a system reply (PC:1514-1526).
   - By reading, a reply that is kept is spoken only if this view has not already claimed it for speech and the output policy allows it at that moment (PC:1532-1541). In a live call that means the call audio is on and the role of this tab is neither `elsewhere` nor `claiming`, so a tab with no election (`none` or `unsupported`) may speak (`mayPlayCallAudio`, `ui/src/audio/callSpeaker.ts:45-47`). Otherwise it means the crew member's own voice output is on (PC:1236-1259).
2. **No thread.** When the chat has no thread and none was obtained, the function ends without a word (PC:1554).

The call view, with its camera button, is drawn only while the thread says that the call is live (PC:2884-2890). So after case 1 the camera can run with no call view, and nothing at the Call button says that the call did not start.

**Reach.** Ordinary: the vessel refuses the thread or its state, or the request fails, while the Captain presses Video call or Audio call. By reading, the vessel answers 503 without a thread store (`src/probos/routers/threads.py:38-42`; `src/probos/routers/agents.py:3018-3048`). Not measured in a browser.

## 2. Solution

**Rule.** After the write, the camera and the greeting run only if the answer says that the call is live. Otherwise the page says that the vessel did not confirm the call, beside the Call button.

| After the press | Camera (Video) | Greeting | Note |
|---|---|---|---|
| the answer says live | as today | as today | none |
| the request failed, or the answer is a refusal, is unusable or has no live call | none | none | shows, unless the thread is live by then |
| no thread was obtained | none, as today | none, as today | shows |

- **Text,** for every failure: "The vessel did not confirm the call. Press Call to try again." It names no cause, because TH returns the same `null` for a refusal and for a failed request.
- **Place.** The first child of the call bar, left of the Call button, with `role="alert"` and the test id `call-start-note`. The bar's left side is empty today.
- **The menu stays clear of the note.** The menu opens 6 px below the button (CM:140). Today the bar centres its items, so a note of three or more lines would reach below the button and lie under the open menu. The bar now aligns its items to the bottom, so a taller note grows upwards from the button's lower edge. A note that is lower than the button is centred beside it. Without a note the button is the only item and stays where it is.
- **State.** One slot in PC that names the crew member and the thread. The note shows only in that chat.
- **It clears** at the next press of Video call or Audio call in this view, and when a live call comes on screen: the chat that is shown becomes live, or the view changes to a chat that is live. It does not come back when that call ends. A note that is recorded while a live chat is already on screen is not cleared by that call (Limits).
- **An answer without `meeting_active`** starts the camera and greets today. It now counts as not started. By reading, the vessel always sets the flag for a Start (`src/probos/threads/__init__.py:488-544`), so this case is injected-only.
- **Another tab's notice** can make the thread live before this tab's write fails. The call view is then on screen, or on screen when he comes back to that chat, and has the camera button, so there is no note, no camera and no greeting from this press.

### Limits

- A lost answer may hide a call that the vessel did start. This page does not learn it from the failed press. By reading, pressing Call again is safe: a Start on a running call keeps its start (`src/probos/threads/__init__.py:488-544`).
- There is one slot. A press in another chat replaces or clears the first chat's note. A live call in another chat clears it too, when that call comes on screen.
- **A late failure.** He presses Call, changes to a chat that is already live, and then the first Start fails. If the thread of that Start is not known to be live in this tab by then (PC-4 asks `isCallLiveNow` for it, whichever chat is on screen), the note is recorded for the chat that he left and does not show in the live one. It shows when he goes back, and stays until the next press in this view or until a live call comes on screen. That is right, because that Start was not confirmed. If another tab has made that thread live in the meantime, no note is recorded. By reading; no case covers this order.
- **A request that never ends** shows no note. Neither request of a Start has a deadline (TH:574-590, 648-665), so the Call button stays disabled in this view until the browser gives up or the view is unmounted. This is so today (section 9, row 3).
- A note of more than one line can make the bar taller, and the chat below it shorter, for as long as it shows.
- The note is lost when the chat is unmounted or the page is reloaded.
- If another tab starts and ends the call while this view shows another chat, the note is still there on the way back.
- A camera that already ran before the press is not stopped.
- The button that was pressed leaves with the menu, so the focus it held is dropped, as today. This change adds no focus move. An existing one stays (PC:1965-1970): when the crew member, the thread or `chatsOpen` changes, the chat asks its message field to take the focus if `chatsOpen` is false and nothing, or only the body, holds it. The field can receive it only while it is enabled: it is disabled during a send that is not an open-mic turn (PC:3200), and the end of that send does not ask again. So a Start that has just made the chat's thread can put the focus there, also when its write then fails, unless the field is disabled then. By reading, not measured in a browser.
- Whether a screen reader speaks the note was not measured.
- End call and the group's meeting toggle stay silent when their write fails (section 9).

### Rejected

- **A note that names the cause.** TH would have to return the status to all its callers; the row does not need it.
- **A line under the bar.** It would push the chat down by a whole line for every note.
- **A new place for the menu in CM, or a wrapper around CM.** One word of the bar's style does the same.
- **Starting the camera whenever the thread is live.** The call view has its own camera button.
- **`useMemberState`.** It keeps one text or number for each crew member, and this note also belongs to a thread.
- **Hiding the note only while a call is live.** It would show again when that call ends.

## 3. The change

Every SEARCH text occurs once in PC.

**PC-1.** The comment and the state.

```
<<<<<<< SEARCH
  // flag + stops the camera. Honest-degrade: a null thread aborts quietly.
  const [callBusy, setCallBusy] = useState(false);
=======
  // flag + stops the camera. BF-1200: a Start that brings no live call starts no camera, asks for no greeting and says so.
  const [callBusy, setCallBusy] = useState(false);
  // BF-1200 (#2034 F471): the chat whose last Start the vessel did not confirm. One slot, as one Start runs at a time here.
  const [unconfirmedCall, setUnconfirmedCall] = useState<{ agentId: string; threadId: string | undefined } | null>(null);
>>>>>>> REPLACE
```

**PC-2.** A live call clears the note.

```
<<<<<<< SEARCH
    liveCallThreadRef.current = meetingActive && activeThreadId ? activeThreadId : null;
=======
    liveCallThreadRef.current = meetingActive && activeThreadId ? activeThreadId : null;
    if (meetingActive) setUnconfirmedCall(null); // BF-1200: cleared, not hidden, so that it stays away after the call
>>>>>>> REPLACE
```

**PC-3.** The next press clears it, and a missing thread sets it.

```
<<<<<<< SEARCH
    if (callBusy) return;
    setCallBusy(true);
    try {
      let tid = activeThreadId;
      if (!tid) {
        const thread = await getOrCreateAgentThread(agentId);
        if (!thread) return;
=======
    if (callBusy) return;
    setCallBusy(true);
    setUnconfirmedCall(null); // BF-1200: a new press
    try {
      let tid = activeThreadId;
      if (!tid) {
        const thread = await getOrCreateAgentThread(agentId);
        if (!thread) {
          setUnconfirmedCall({ agentId, threadId: activeThreadId });
          return;
        }
>>>>>>> REPLACE
```

**PC-4.** The early return. The camera line stays word for word.

```
<<<<<<< SEARCH
      if (updated) useStore.getState().setChatThread(updated);
      if (video) void startCameraStream();
=======
      if (updated) useStore.getState().setChatThread(updated);
      if (!updated?.metadata?.meeting_active) {
        // Another tab's notice can have made the call live by now: that thread needs no note.
        if (!isCallLiveNow(tid)) setUnconfirmedCall({ agentId, threadId: tid });
        return; // BF-1200: not confirmed, so no camera and no greeting
      }
      if (video) void startCameraStream();
>>>>>>> REPLACE
```

**PC-5.** The note.

```
<<<<<<< SEARCH
          <CallMenu
            active={meetingActive}
=======
          {unconfirmedCall !== null && unconfirmedCall.agentId === agentId && unconfirmedCall.threadId === activeThreadId && (
            <span
              role="alert" data-testid="call-start-note"
              style={{ flex: 1, alignSelf: 'center', minWidth: 0, marginRight: 8, color: '#e07060', fontSize: 11, lineHeight: '14px', overflowWrap: 'anywhere' }}
            >
              The vessel did not confirm the call. Press Call to try again.
            </span>
          )}
          <CallMenu
            active={meetingActive}
>>>>>>> REPLACE
```

**PC-6.** The button stands at the bottom of the bar.

```
<<<<<<< SEARCH
          display: 'flex', justifyContent: 'flex-end', alignItems: 'center',
=======
          // BF-1200: at the bottom, so that the Call menu opens below a note of several lines and not over it.
          display: 'flex', justifyContent: 'flex-end', alignItems: 'flex-end',
>>>>>>> REPLACE
```

**Source tests of PC.** Seven test files read PC as text. None reads a line that changes. `ProfileChatTab.threadTranscript.test.tsx:596-605` and `ProfileChatTab.ad1062.test.tsx:181-193` need the camera line, `setMeetingActive(tid, true)`, `getOrCreateAgentThread(agentId)` and `void triggerCallGreeting(tid)`: all stay.

## 4. Tests

A new file, because the doubles of the existing call suites answer every request that they do not list.

**TA-1.** New file `ui/src/components/profile/__tests__/ProfileChatTab.callNotStarted.bf1200.test.tsx`, the whole file:

```tsx
/** BF-1200 (#2034 F471): a Start that the vessel does not confirm starts no camera, asks for no greeting and says so beside the Call button.
 * The chat, the call menu, the stores and the thread requests are real. The voice, the camera and the call view are replaced.
 * `uninstallRoutes` fails a case that asked for an unlisted request. */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  installRoutes, uninstallRoutes, type InstalledRoutes, type RecordedCall, type RouteHandler, type RouteSpec,
} from '../../../__tests__/helpers/ad1378Routes';
import { applyCallLiveNotice } from '../../../store/callLiveSync';
import type { Agent } from '../../../store/types';
import { useSettingsStore } from '../../../store/useSettingsStore';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import { ProfileChatTab } from '../ProfileChatTab';

const mocks = vi.hoisted(() => ({ speakResponse: vi.fn(), startCameraStream: vi.fn(), stopCameraStream: vi.fn() }));

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: () => undefined,
  onSpeechEvent: () => () => {},
  speakResponse: mocks.speakResponse,
  stripMarkdownForSpeech: (text: string) => text,
}));
vi.mock('../../../audio/speechInput', () => ({ isSpeechRecognitionSupported: () => false }));
vi.mock('../../../audio/useMeetingVoice', () => ({ useMeetingVoice: () => ({ speakReplies: () => undefined, speakingAgentId: null }) }));
vi.mock('../../../hooks/useCameraStream', () => ({
  startCameraStream: mocks.startCameraStream, stopCameraStream: mocks.stopCameraStream,
}));
vi.mock('../MeetingView', () => ({ MeetingView: () => <div data-testid="meeting-view-stub" /> }));

const X = 'bf1200-x';
const Y = 'bf1200-y';
const T_X = 'bf1200-thread-x';
const T_X2 = 'bf1200-thread-x2';
const NOTE = 'The vessel did not confirm the call. Press Call to try again.';
const GREETING = 'Hello, Captain.';
const PATCH = `PATCH /api/threads/${T_X}`;
const MAKE_X = `POST /api/agent/${X}/thread`;
const CHAT_X = `POST /api/agent/${X}/chat`;

type Kind = 'Video' | 'Audio';
type Failure = '503' | 'null' | 'no answer' | 'no flag';

function mkAgent(id: string): Agent {
  return {
    id, agentType: 'crew', callsign: id, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
  } as Agent;
}

function mkThread(id: string, isLive: boolean): AD791aChatThreadView {
  return {
    id, title: id, participants: ['captain', X], created_at: 1, last_active_at: 1,
    metadata: { ...(id === T_X ? { is_default: true } : {}), ...(isLive ? { meeting_active: true } : {}) },
  };
}

const REFUSED: RouteSpec = { status: 503, body: { detail: 'Chat thread store not available' } };
const FAILING: Record<Failure, RouteHandler> = {
  '503': REFUSED,
  null: { body: null },
  // The request fails at once, as when the vessel cannot be reached. A request that never ends is not covered: it has no deadline.
  'no answer': () => Promise.reject(new TypeError('Failed to fetch')),
  'no flag': { body: mkThread(T_X, false) },
};

/** The threads whose call is live at the vessel. */
let live = new Set<string>();
let routes: InstalledRoutes | undefined;

const confirmed = (): RouteSpec => {
  live.add(T_X);
  return { body: mkThread(T_X, true) };
};
const installed = (): InstalledRoutes => {
  if (routes === undefined) throw new Error('no routes installed');
  return routes;
};
const callsTo = (key: string): RecordedCall[] => installed().callsTo(key);
const spoken = (): string[] => mocks.speakResponse.mock.calls.map((call) => String(call[0]));

function agentRoutes(id: string): Record<string, RouteHandler> {
  return {
    [`GET /api/agent/${id}/chat/history`]: { body: { memories: [] } },
    [`GET /api/agent/${id}/profile`]: { body: { voiceProfile: null } },
  };
}

function threadRoutes(id: string): Record<string, RouteHandler> {
  return {
    [`GET /api/threads/${id}`]: () => ({ body: mkThread(id, live.has(id)) }),
    [`GET /api/threads/${id}/messages`]: { body: { thread_id: id, messages: [] } },
  };
}

function reset(): void {
  localStorage.clear();
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
}

/** X and Y are crew. With `withThread`, X's chat already has its thread. */
function seed(withThread: boolean): void {
  useStore.setState({
    agents: new Map([[X, mkAgent(X)], [Y, mkAgent(Y)]]),
    chatThreads: new Map(withThread ? [[T_X, mkThread(T_X, false)], [T_X2, mkThread(T_X2, false)]] : []),
    threadIdByAgent: new Map(withThread ? [[X, T_X]] : []),
  });
}

async function pass(): Promise<void> {
  await act(async () => {
    for (let turn = 0; turn < 12; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

async function open(): Promise<(agentId: string) => Promise<void>> {
  const view = render(<ProfileChatTab agentId={X} />);
  await pass();
  expectNoNote();
  return async (agentId: string) => {
    view.rerender(<ProfileChatTab agentId={agentId} />);
    await pass();
  };
}

async function press(kind: Kind): Promise<void> {
  fireEvent.click(screen.getByTestId('call-start'));
  fireEvent.click(screen.getByTestId(kind === 'Video' ? 'call-video' : 'call-audio'));
  await pass();
}

/** What another tab of this browser says about X's call. */
function otherTabSays(isLive: boolean): void {
  if (isLive) live.add(T_X);
  else live.delete(T_X);
  act(() => { applyCallLiveNotice({ threadId: T_X, live: isLive }); });
}

/** The note stands first in the bar, before the Call button. */
function expectNote(): void {
  const note = screen.getByTestId('call-start-note');
  expect(note.textContent).toBe(NOTE);
  expect(note).toHaveAttribute('role', 'alert');
  expect(screen.getByTestId('chat-call-bar').firstElementChild).toBe(note);
}

function expectNoNote(): void {
  expect(screen.queryByTestId('call-start-note')).toBeNull();
}

function expectNothingStarted(): void {
  expect(mocks.startCameraStream, 'the camera').not.toHaveBeenCalled();
  expect(callsTo(CHAT_X), 'the greeting request').toHaveLength(0);
  expect(spoken()).toEqual([]);
}

beforeEach(() => {
  live = new Set();
  vi.clearAllMocks();
  vi.useFakeTimers();
  reset();
  routes = installRoutes({
    'GET /api/voice/health': { body: { primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true } },
    'GET /api/config': { body: { config: {}, section_count: 0, sections: [] } },
    ...agentRoutes(X),
    ...agentRoutes(Y),
    ...threadRoutes(T_X),
    ...threadRoutes(T_X2),
    [MAKE_X]: REFUSED,
    [PATCH]: REFUSED,
    [CHAT_X]: { body: { response: GREETING, thread_id: T_X } },
  });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  reset();
  const last = routes;
  routes = undefined;
  uninstallRoutes(last);
});

describe('BF-1200: a Start that the vessel does not confirm', () => {
  it.each([
    ['Video 503', 'Video', '503'],
    ['Audio 503', 'Audio', '503'],
    ['Video null', 'Video', 'null'],
    ['Audio no answer', 'Audio', 'no answer'],
    ['Video no flag', 'Video', 'no flag'],
  ] as const)('R-1 [%s] starts no camera and no greeting, and says so', async (_label, kind, failure) => {
    seed(true);
    installed().route(PATCH, FAILING[failure]);
    await open();
    await press(kind);
    expect(callsTo(PATCH).map((call) => call.body), 'premise: one Start was sent').toEqual([{ meeting_active: true }]);

    expectNothingStarted();
    expectNote();
    expect(screen.queryByTestId('meeting-view-stub')).toBeNull();
    expect(screen.getByTestId('call-start')).toBeEnabled();
  });

  it('T-1 says so when no thread is obtained, and when the new thread does not take the call', async () => {
    seed(false);
    await open();
    await press('Audio');
    expect(callsTo(MAKE_X), 'premise: a thread was asked for').toHaveLength(1);
    expect(callsTo(PATCH), 'premise: no call was written').toHaveLength(0);
    expectNote();

    installed().route(MAKE_X, { body: mkThread(T_X, false) });
    await press('Video');
    expect(callsTo(MAKE_X)).toHaveLength(2);
    expect(callsTo(PATCH)).toHaveLength(1);
    expectNothingStarted();
    expectNote();

    installed().route(PATCH, confirmed);
    await press('Video');
    expect(callsTo(MAKE_X)).toHaveLength(2);
    expectNoNote();
    expect(screen.getByTestId('meeting-view-stub')).toBeInTheDocument();
    expect(mocks.startCameraStream).toHaveBeenCalledTimes(1);
    expect(callsTo(CHAT_X)).toHaveLength(1);
  });

  it('C-1 goes at the next press, and comes back if that one fails too', async () => {
    seed(true);
    await open();
    await press('Audio');
    expect(callsTo(PATCH).map((call) => call.body), 'premise: one Start was sent').toEqual([{ meeting_active: true }]);
    expectNote();

    let answer: () => void = () => {};
    const held = new Promise<RouteSpec>((resolve) => { answer = () => { resolve(REFUSED); }; });
    installed().route(PATCH, () => held);
    try {
      await press('Audio');
      expect(callsTo(PATCH), 'premise: the second Start is waiting').toHaveLength(2);
      expect(screen.getByTestId('call-start')).toBeDisabled();
      expectNoNote();
    } finally {
      answer();
      await pass();
    }
    expectNote();
  });

  it('L-1 goes when another tab makes the call live, and stays away when that call ends', async () => {
    seed(true);
    await open();
    await press('Video');
    expect(callsTo(PATCH).map((call) => call.body), 'premise: one Start was sent').toEqual([{ meeting_active: true }]);
    expectNote();

    otherTabSays(true);
    await pass();
    expect(screen.getByTestId('meeting-view-stub'), 'premise: the call is live here').toBeInTheDocument();
    expectNoNote();

    otherTabSays(false);
    await pass();
    expect(screen.queryByTestId('meeting-view-stub'), 'premise: the call has ended').toBeNull();
    expectNoNote();
  });

  it('L-2 says nothing when the call is live by the time the write fails', async () => {
    seed(true);
    let answer: () => void = () => {};
    const held = new Promise<RouteSpec>((resolve) => { answer = () => { resolve(REFUSED); }; });
    installed().route(PATCH, () => held);
    try {
      await open();
      await press('Video');
      expect(callsTo(PATCH), 'premise: the Start is waiting').toHaveLength(1);
      otherTabSays(true);
    } finally {
      answer();
      await pass();
    }
    expect(screen.getByTestId('meeting-view-stub'), 'premise: the call is live here').toBeInTheDocument();
    expectNothingStarted();
    expectNoNote();
  });

  it('S-1 belongs to the crew member it was pressed for', async () => {
    seed(false);
    const show = await open();
    await press('Audio');
    expect(callsTo(MAKE_X), 'premise: a thread was asked for').toHaveLength(1);
    expectNote();

    await show(Y);
    expect(screen.getByTestId('call-start'), 'premise: Y can be called').toBeEnabled();
    expectNoNote();

    await show(X);
    expectNote();
  });

  it('S-2 belongs to the thread it was pressed in', async () => {
    seed(true);
    await open();
    await press('Audio');
    expect(callsTo(PATCH).map((call) => call.body), 'premise: one Start was sent').toEqual([{ meeting_active: true }]);
    expectNote();

    act(() => { useStore.setState({ activeProfileThreadId: T_X2 }); });
    await pass();
    expect(callsTo(`GET /api/threads/${T_X2}/messages`), 'premise: the other thread is open').not.toHaveLength(0);
    expect(screen.getByTestId('call-start'), 'premise: it can be called').toBeEnabled();
    expectNoNote();

    act(() => { useStore.setState({ activeProfileThreadId: null }); });
    await pass();
    expectNote();
  });

  it.each(['Video', 'Audio'] as const)('K-1 [%s] a confirmed Start runs as before', async (kind) => {
    seed(true);
    installed().route(PATCH, confirmed);
    await open();
    await press(kind);
    expect(callsTo(PATCH).map((call) => call.body), 'premise: one Start was sent').toEqual([{ meeting_active: true }]);

    expect(screen.getByTestId('meeting-view-stub')).toBeInTheDocument();
    expect(mocks.startCameraStream).toHaveBeenCalledTimes(kind === 'Video' ? 1 : 0);
    expect(callsTo(CHAT_X).map((call) => call.body)).toEqual([
      { message: expect.any(String), system_trigger: true, thread_id: T_X },
    ]);
    expect(spoken()).toContain(GREETING);
    expectNoNote();
  });
});
```

**On the base** (by reading): 11 fail and 2 pass.

| Case | Base | First failing assertion |
|---|---|---|
| R-1 [Video 503], [Video null], [Video no flag] | fail | `the camera` |
| R-1 [Audio 503], [Audio no answer] | fail | `the greeting request` |
| T-1, C-1, L-1, S-1, S-2 | fail | the first `expectNote()`: no `call-start-note` |
| L-2 | fail | `the camera` |
| K-1 [Video], [Audio] | pass | |

**Requests.** The table of `beforeEach` lists all of them. The greeting is `POST /api/agent/<id>/chat` with `system_trigger: true`. Speech is the call of `speakResponse`, which is replaced, so no speech request is made.

**Timers** (fake; `cleanup()` runs before the real ones come back)

- The 15 s deadline of `GET /api/threads/<id>` (PC:438, 1005) is cleared when that read is answered (PC:445-447). Every case answers it.
- The transcript's follow-scroll frame (PC:1673) is cancelled by its own cleanup.
- The call's status marks (`callStatus.ts:129`) need a turn of his, and no case sends one.
- The held write of C-1 and L-2 is no timer. It is released in a `finally`.

**Focus.** `fireEvent.click` moves none, and no case asserts one.

**The existing suites that press Start in PC.** Each double answers a Start with a live thread, so they stay on the unchanged path.

| File | Its answer to a Start |
|---|---|
| `ProfileChatTab.callGreeting.bf1023.test.tsx:150-158` | 200, with the flag it was sent |
| `ProfileChatTab.bf1027.test.tsx:166-178` | 200, live; some cases hold it first |
| `ProfileChatTab.audioControl.test.tsx:244-255` | 200, with the flag it was sent |

`AgentProfilePanel.escape.ad1308s2.test.tsx` only opens the menu. `CallMenu.test.tsx` renders CM alone. The two `GroupChatHeader` suites replace TH. In the browser, `ui/e2e/audio-output-control.spec.ts` and `ui/e2e/bf1027-one-call-speaker.spec.ts` press Start, and their stubs confirm it.

## 5. Enumeration

**The class:** an action that goes on as if a call had started or ended, whatever the write answered. Search: `setMeetingActive|startCameraStream|triggerCallGreeting` over `ui/src`, tests left out.

| Where | Verdict |
|---|---|
| PC:1563, 1568, 1571 (`handleStartCall`) | **hazard**, repaired here. It is the only caller of the greeting |
| PC:1580 (`handleEndCall`) | **of the class**: section 9, row 1 |
| GH:128 (the group's toggle) | **of the class**: section 9, row 2. Its Start starts no camera and asks for no greeting |
| `MeetingView.tsx:322` (the call view's camera button) | none: the view is drawn only in a live call |
| `PerceptionLivePanel.tsx:172` (Settings) | none: a camera switch of its own, no call |

## 6. Mutation table

15 rows, all in PC. Each `old` occurs once in the final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | PC | `return; // BF-1200: not confirmed, so no camera and no greeting` | `// no return` | R-1 [Video 503], R-1 [Audio 503], L-2 |
| 2 | PC | `if (!updated?.metadata?.meeting_active) {` | `if (video) void startCameraStream(); if (!updated?.metadata?.meeting_active) {` | R-1 [Video 503], K-1 [Video] |
| 3 | PC | `if (!updated?.metadata?.meeting_active) {` | `void triggerCallGreeting(tid); if (!updated?.metadata?.meeting_active) {` | R-1 [Video 503], R-1 [Audio 503] |
| 4 | PC | `if (!updated?.metadata?.meeting_active) {` | `if (video && !updated?.metadata?.meeting_active) {` | R-1 [Audio 503], R-1 [Audio no answer] |
| 5 | PC | `if (!updated?.metadata?.meeting_active) {` | `if (!updated) {` | R-1 [Video no flag] |
| 6 | PC | `if (!isCallLiveNow(tid)) setUnconfirmedCall({ agentId, threadId: tid });` | `// no note` | R-1 [Video 503], C-1 |
| 7 | PC | `if (!isCallLiveNow(tid)) setUnconfirmedCall({ agentId, threadId: tid });` | `setUnconfirmedCall({ agentId, threadId: tid });` | L-2 |
| 8 | PC | `if (!isCallLiveNow(tid)) setUnconfirmedCall({ agentId, threadId: tid });` | `if (!isCallLiveNow(tid)) setUnconfirmedCall({ agentId, threadId: activeThreadId });` | T-1 |
| 9 | PC | `setUnconfirmedCall({ agentId, threadId: activeThreadId });` | `// no note` | T-1, S-1 |
| 10 | PC | `setUnconfirmedCall(null); // BF-1200: a new press` | `// kept` | C-1 |
| 11 | PC | `if (meetingActive) setUnconfirmedCall(null);` | `` | L-1 |
| 12 | PC | `unconfirmedCall.agentId === agentId` | `true` | S-1 |
| 13 | PC | `unconfirmedCall.threadId === activeThreadId` | `true` | S-2 |
| 14 | PC | `role="alert" data-testid="call-start-note"` | `data-testid="call-start-note"` | R-1 [Video 503] |
| 15 | PC | `if (video) void startCameraStream();` | `if (video !== null) void startCameraStream();` | K-1 [Audio] |

- **Row 11's** `new` is empty; the line's comment stays.
- **Bounded.** No row changes the dependencies of an effect or of a callback, and no row adds a state write to an effect or to a render. Rows 2 and 3 each add one call to one press. So neither file of the campaign can loop.
- The note's style and the bar's alignment (PC-6) are not asserted by any case, and no row covers them. jsdom has no layout, so a case could only repeat the style's text. Section 12's page measures both, and its step 3 fails with a centred button.

The campaign runs once, on the reviewed tree. Its baseline, and every row, is TA (13 runs) and `ProfileChatTab.callGreeting.bf1023.test.tsx`. Record the base tree and the sha256 of PC and TA.

## 7. Milestones

One Builder delegation, about 8 tool calls; stop and report at 14. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler, a browser or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in PC, CM, TH or the route helper since the tree in the header goes to the Architect. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Applies all blocks** in a scratch tree, records the sha256 of PC and TA, and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base:** Run B, the whole suite, and the page of section 12 on the base.

| Run | Files |
|---|---|
| A (1) | TA |
| B (10) | `ProfileChatTab.callGreeting.bf1023`, `ProfileChatTab.bf1027`, `ProfileChatTab.audioControl`, `ProfileChatTab.threadTranscript`, `ProfileChatTab.ad1062`, `ProfileChatTab.ad1075`, `ProfileChatTab.voicewave`, `ProfileChatTab.callStatus.ad1434`, `CallMenu.test`, `AgentProfilePanel.escape.ad1308s2` (all in `ui/src/components/profile/__tests__/`) |

Each run is guarded: one worker, the lane's memory cap and time limit. The whole suite covers the other files that render PC.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file. Run B is counted on the base and on the candidate. TA is expected to read 0. More than 0 there, or a rise in a file of Run B, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA on the base; Run A | 13 run, 11 fail and 2 pass, each fail at the assertion of section 4, no hang |
| M2 | PC-1 to PC-6; Runs A and B | A 13 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the page and the two browser specs | exit 0; section 12's counts; 15 rows killed; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- A confirmed Start: the claim of the call for this tab, the store update, the camera, the greeting and its rules.
- The requests and their bodies, and what TH returns.
- CM, End call, the group's toggle, the call view and its camera button, and Settings.
- The bar's own style except its vertical alignment, the button's place while there is no note, and the vessel.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F471 on #2034.

**New rows for #2034,** after a duplicate search. All three are pre-existing and by reading. If a row on the same control exists, make it an amendment.

1. **End call says nothing when its write fails** (P3, ordinary reach: the vessel refuses the write or the request fails; size: small).
   - PC:1576-1588: the call stays live and the button still reads "End call", but the camera stops and the page says nothing.
   - Search terms: `handleEndCall`, `End call`, `End of a call fails`.
2. **The group's meeting toggle says nothing when its write fails, and "Meeting ended" is posted before the write** (P3, ordinary reach: the same; size: small).
   - GH:114-132: the post (`:121-126`) comes before the write (`:128`), so the chat can say that a running meeting has ended.
   - Search terms: `Meeting ended`, `handleToggleMeeting`, `meeting toggle`.
3. **A Start or an End that never gets an answer keeps the Call button disabled and says nothing** (P3, ordinary reach: a vessel or a connection that hangs; size: small).
   - TH:574-590 and 648-665 set no deadline, and PC:1553, 1563 and 1580 pass no signal. `callBusy` stays true in that view until the browser gives up or the view is unmounted.
   - A deadline needs its own decision: a late answer can still start the call at the vessel.
   - Search terms: `handleStartCall`, `callBusy`, `setMeetingActive`, `getOrCreateAgentThread`, `never answers`, `no deadline`.

**For the main lane (vessel):** nothing.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. After a Start, the camera and the greeting run only if the answer to that Start says that the call is live. This holds for Video call and for Audio call.
2. Every Start that ends without a live call in its thread sets the note, and a Start that finds the call live sets none.
3. The note shows only for the crew member and the thread it was pressed for. It goes at the next press and when a live call comes on screen, and it does not come back when that call ends. The open menu does not cover it, however many lines it has.
4. A confirmed Start does what it did before, in the same order.
5. The cases fail on the base at the assertions of section 4. No case makes a request that is not listed, and none leaves a held answer or a timer behind.
6. The files compile under `strict`, and each `old` of section 6 occurs once in the final file.
7. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1200, claimed on #2173 (`8264780183`). The Architect found no use in the commit messages of all refs or in this tree on 2026-12-31, except `docs/development/open-ads-report.md:32`, which names it as the next free number. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1200 -- A call whose start the vessel did not confirm starts no camera and no greeting, and says so (<date>, #2034 F471)
- **The rule.** In a 1:1 chat, the camera and the crew member's greeting follow a Start only if the vessel's answer says that the call is live. Otherwise the page says "The vessel did not confirm the call. Press Call to try again." beside the Call button. The same note shows when the chat has no thread and none was obtained.
- **Why it names no cause.** The page gets the same answer from its own request code for a refusal and for a failed request. A lost answer can hide a call that did start, so the note says "did not confirm". By reading, pressing Call again is safe: the vessel keeps the start of a running call.
- **Whose note it is.** It belongs to one crew member and one thread. It goes at the next press and when a live call comes on screen, and it does not come back when that call ends. A Start that fails after he has changed to another chat leaves its note in the chat it was pressed in, unless that thread has become live in this tab by then.
- **What it does not cover.** There is one note at a time, and a change of page loses it. A Start that never gets an answer shows no note, and the Call button stays disabled. End call and the group's meeting toggle still say nothing when their write fails.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1200 (<date>), #2034 -- A call whose start the vessel did not confirm starts no camera and no greeting, and says so.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: the three rows of section 9.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: a call that did not start says so`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1200: a call whose start the vessel did not confirm starts no camera and no greeting, and says so (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1200 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - When the vessel did not confirm a call, the page went on as if it had: a Video call started the camera, and either kind of call could ask the crew member for a greeting. When the chat had no thread and none was obtained, nothing happened and nothing was said.
  - Now neither the camera nor the greeting starts, and a note beside the Call button says that the vessel did not confirm the call. It goes at the next press or when a live call comes on screen. In a narrow chat the note can make the call bar taller, and the call menu opens below it.
  - What it does not do: the note gives no cause. A request that never gets an answer shows no note, and the Call button stays disabled, as before. Ending a call, and the group's meeting button, still say nothing when the vessel does not confirm them.
  - No request body changes.
  - The browser measurement: this slot stays empty until the page has run. It then names the Chromium version, the window and the camera's stand-in, and says what each tree showed.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite on the candidate: **630** files, **7,815** passed, 1 skipped with this change alone. If the measured base differs from 629 files and 7,802 passed, add 1 file and 13 passed to it.

**The existing browser specs.** In `ui`, through the lane's capped runner: `npx playwright test e2e/audio-output-control.spec.ts e2e/bf1027-one-call-speaker.spec.ts --workers=1`, on the base and on the candidate. Expected: the same results on both, 0 failed.

**The page.** One row, because jsdom has no layout and the note shares a narrow bar with the button. By reading, the note has two lines in the 390 px window. The hard case is a narrower chat with a note of three or more lines: the desktop quarters can be stored at 280 px, and their 28 px rail comes off that. Step 3 makes it in the same page, by setting the width of the chat's column. So there is no second window, project, script or stub. Lab files outside the repository, in `D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui`, made from the four files of the lane's folder `bf1198-probe`: `e2e/bf1200-probe.spec.ts`, `e2e/_helpers.bf1200.ts`, `playwright.bf1200probe.config.ts` and `vite.bf1200probe.config.ts`. The output folder is `chromium-bf1200` and the only project is m390 (the Mobile shell, 390 x 844).

- **Port 5277,** from `PROBOS_BF1200_PORT` with that default, in both configurations. Check first that no configuration of the lab names it, and before every run that nothing listens on it.
- **Command,** in the lab's `ui`, through the capped runner, with `PROBE_LABEL` ending in `base` or `cand`: `npx playwright test -c playwright.bf1200probe.config.ts --workers=1 --max-failures=0`.
- **The tree.** The lab's `src` equals the tree under test by hash before each run. The identity is PC and CM. A `cand` label needs `call-start-note` in PC, and a `base` label needs it absent.
- **One init script:** the isolation's callback in `e2e/_helpers.bf1200.ts`. The spec calls neither `addInitScript` nor `gotoApp`. Keep the callback's `hxi_seen_intro` addition and leave out the screen picker's stand-in. In its place, as the last statements before `installed = true`, redefine `navigator.mediaDevices.getUserMedia`: it adds 1 to `window.__probeCamera` (0 at the start) and rejects with `new DOMException('Permission denied', 'NotAllowedError')`. The same function is kept as `window.__probeCameraAsk`. No camera is opened, so the configuration needs no fake device and no permission.
- **Stubs,** added to the lane's list. The chat is Yeo's, without a thread.
  - `POST /api/agent/yeo/thread` and `GET /api/threads/dm-yeo` answer the thread `dm-yeo` (participants `captain` and `yeo`, `is_default`, no live call).
  - `GET /api/threads/dm-yeo/messages?limit=200` answers `{ thread_id: 'dm-yeo', messages: [] }`.
  - `PATCH /api/threads/dm-yeo` answers `fixtureStatus(503, { detail: 'Chat thread store not available' })`. The row declares this one failed request.
  - `POST /api/agent/yeo/chat` answers `{ response: 'Hello, Captain.', thread_id: 'dm-yeo' }`.
- **Records.** Each text, box and count is written to the row's JSON before anything is asserted on it.

**P-1** (m390), the steps:

1. In the open chat, record the boxes of the bar (`chat-call-bar`) and of the Call button. Press Call, then Video call. Wait until the PATCH is answered, then 1 s more. Read the page.
2. On the candidate, press Call again and read the boxes of the menu and of the note.
3. On the candidate, leave the menu open and set `style.flex = '0 0 250px'` on the parent element of `chat-call-bar`. Wait until the boxes stop moving. Read the boxes of the bar, the button, the note and the menu. This stands for the narrow quarters; the quarters themselves are not opened.

**Premises, asserted first.** Before the first press: `navigator.mediaDevices.getUserMedia === window.__probeCameraAsk`, its count is 0, and the storage held no key when the document started. After step 1: one thread was asked for, and one PATCH with `{ meeting_active: true }` was answered 503. In step 3, before its verdict: the menu is open, the bar is 250 px wide within 1 px, and the note is more than 12 px taller than the button. With that height a centred button would put the note's lower edge below the menu's upper edge, so the step can fail.

| | Expected on the base | Expected on the candidate |
|---|---|---|
| step 1 | the camera was asked for once, one greeting was requested, and there is no `call-start-note` | the camera was not asked for and no greeting was requested. The note holds the whole text. It lies inside the bar and ends at or left of the Call button's left edge. The button's left edge, width and height are as before, within 1 px. The page does not scroll sideways |
| step 2 | not run | the menu is open, and its box does not overlap the note's |
| step 3 | not run | the note holds the whole text, lies inside the bar and ends at or left of the button's left edge. The menu's box does not overlap the note's |

Recorded without a verdict: the number of lines of the note in steps 1 and 3, the height of the bar at rest and after each step, and in step 3 whether the page scrolls sideways.

**The result table.** The first line that fits a run decides it. The base row runs before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a page error, a denied request, a label that does not fit the tree, or a failed premise | the page is wrong. Repair it and run the row again |
| 2 | on the base, a count or the note differs from its column | stop. The premise goes back to the Architect |
| 3 | on the candidate, a text, a box or a count differs from its column | stop. The finding goes to the Architect. A second run does not replace it |
| 4 | both trees read as their columns say | go on |

**The Captain:** no live check. The case needs a vessel that refuses or loses the write.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 15 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. P-1 ends on line 4 of the result table, and the two browser specs read the same on both trees with 0 failed.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: the words "did not confirm" and a note beside the control that failed (BF-1192), the style of the chat's error line (BF-1198, PC:3833-3840), a notice kept with its owner (BF-1102, PC:1502), and the live-call notice between tabs (BF-1027).

**External.** None searched: this is our own request and its answer.

**Blind spots that the row does not name**

- An Audio call goes on too, with a greeting.
- A chat whose thread could not be obtained says nothing (T-1).
- Another tab can make the call live before the failed answer arrives (L-2).
- The chat view stays mounted in the crew member's panel when the crew member changes, so the note must name its owner (S-1).

## 15. Verified Against Codebase (2026-12-31, tree `0fc581fe4`)

| Claim | Line |
|---|---|
| the chat's thread; the live flag; the claim of a started call; the live check | PC:470-472; 1164-1166; 1215-1220; 1225-1231 |
| the effect on a live or ended call; the greeting; Start; End | PC:1490-1497; 1498-1546; 1547-1575; 1576-1588 |
| when the bar shows; the bar; the call view | PC:1591; 2803-2817; 2884-2890 |
| voice output outside a live call | PC:1256-1258 |
| the write and what returns `null`; the thread request | TH:574-590, 673-689; 648-665 |
| another tab's notice changes the flag of a thread that this tab holds | `ui/src/store/callLiveSync.ts:11-21` |
| the button, its `disabled`, the menu's place | CM:112-134; 119; 135-147 |
| the group's toggle | GH:114-132 |
| the hook that keeps one value for each crew member | `ui/src/components/personnel/useMemberState.ts:7-16` |
| the panel's chat has no key | `ui/src/components/profile/AgentProfilePanel.tsx:879` |
| the routes' refusals and the flag | `src/probos/routers/threads.py:38-42, 382-386`; `src/probos/routers/agents.py:3018-3048`; `src/probos/threads/__init__.py:488-544` |
| the route helper: unlisted requests, function handlers, a JSON `null` | `ui/src/__tests__/helpers/ad1378Routes.ts:131-143, 168-173; 137; 111-113` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no other caller starts a call, or a camera or greeting for one | `setMeetingActive\|startCameraStream\|triggerCallGreeting` over `ui/src`, tests left out (`\|` stands for the bar) | calls: PC:1563, 1568, 1571, 1580; GH:128; `MeetingView.tsx:322`; `PerceptionLivePanel.tsx:172`. The rest are imports, definitions and comments |
| no test reads the changed comment or the busy state | `aborts quietly\|callBusy` over `ui` | PC only |
| the new names are free | `call-start-note\|unconfirmedCall\|did not confirm the call` over `ui` | 0 |
| the number is free | `BF-1200\|bf1200` over `prompts`, `ui/src`, `ui/e2e`, `DECISIONS.md` and `PROGRESS.md`; `git log --all --grep=BF-1200` | 0; 0 |
| no row on #2034 names follow-ups 1 and 2 | `End call\|handleEndCall\|handleToggleMeeting\|Meeting ended\|meeting toggle` in the lane's dump of #2034 | one unrelated mention (F24, resolved); no matching failure row |
| no row on #2034 names follow-up 3 | `handleStartCall\|callBusy\|setMeetingActive\|getOrCreateAgentThread\|never answers\|no deadline` in the same dump | F471 itself, and lines 947, 1813, 2268 and 3243 about other requests; none about a Start or an End without an answer |
| the bar's style line occurs once in PC, and no test of the chat reads an alignment | the SEARCH line of PC-6 in PC; `justifyContent\|alignItems\|flex-end` over `ui/src/components/profile/__tests__` | PC:2805 only; 0 |
| a chat narrower than the 390 px window is reachable | by reading: `ui/src/layout/presentationState.ts:21-26` (a stored width from 280 px), `ui/src/components/profile/AgentProfilePanel.tsx:331` (a drag to 320 px), `ui/src/components/artifacts/ArtifactDrawer.tsx:260` (the 28 px rail) | reachable |
| the anchors of the two trackers occur once | `^## Era V` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines, the mutation killers and the expected layout are by reading. The lab folder could not be listed, so the page's recipe rests on the lane's copies of BF-1198's probe files.

## Build notes

Built on 2027-01-01 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f215` on the branch `fix/bf-1200-a-call-whose-start-the-vessel-did-not-confirm-starts-no-camera-and-no-greeting-and-says-so-20270101`, cut from `a5dc1899af53fa2c72c1d2b256805e20362d123a` (batch 11's gated head when this contract was written; its `ui` tree is `310f8d23f934a87a9d6966cbf8f91349e6b20eb9`, which batch 11's pull request #2363 carried into `origin/main` as the merge commit `e8ec28d6a4c4e70b482e449375176a437113b064` at 02:33:44Z), and merged, with the other items of batch 12 (BF-1200, BF-1201 and BF-1202), into the batch branch `fix/bf-1200-bf-1201-bf-1202-the-hxi-batch-12-20270101`, cut from `dfe04a474c45f8917554187489451e835612c874` (`origin/main` after the main lane's pull request #2365, merged on 2027-01-01 at 04:06:23Z; that pull request changed no `ui/` path, so the `ui` tree of `dfe04a474` is `310f8d23f934a87a9d6966cbf8f91349e6b20eb9`, the same as the slices' own base) by three merge commits (`9d46e19d5` for BF-1200, `7bb7c70a3` for BF-1201 and `2667f42c7` for BF-1202; the batch's `ui` tree is `a97e4fa6bd6ea952453718ef17b0cac5292dd5c3`, which differs from `310f8d23f934` only by the 8 `ui/` paths of the three items; no merge conflict arose). One change for #2034 (F471): **BF-1200**: a call whose start the vessel did not confirm starts no camera and no greeting, and says so. UI and documents only; no new AD number. The number BF-1200 was claimed on #2173 (`8264780183`, 2026-12-31 20:32:43Z, which names the range BF-1197 to BF-1202), and the main lane confirmed the range (`8266209958` at 21:46:50Z: "BF-1197 to BF-1202 are yours (I used none)"). The orchestrator enumerated the BF numbers twice on 2027-01-01 (`enum_bf_numbers.py <tree> --floor 1184` at 02:50Z, record `bf-enum-b13-0251z.txt`, and `--floor 1195` at 04:19Z over the batch tree, after the slice commits, record `bf-enum-b12-0420z.txt`, both in the lane's files): the git subjects of all refs and the prompt files of every work tree name BF-1200 to BF-1202 only through this batch's own commits and contract files (the highest in each is BF-1202); no issue title names a number above BF-1158 and no row of the roadmap's Bug Tracker one above BF-927; and 15 notes of #2173 name these three numbers (listed with `gh api repos/seangalliher/ProbOS/issues/2173/comments --paginate` and a filter for `BF-120[0-2]`: from the range claim `8264780183` of 2026-12-31 20:32:43Z to `8271500896` of 2027-01-01 02:51:07Z), among them the main lane's confirmation `8266209958`; the highest number named in the notes is BF-1210, the main lane's. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's records.

### What was built

- **The contract** `prompts/bf-1200-a-call-whose-start-the-vessel-did-not-confirm-starts-no-camera-and-no-greeting-and-says-so.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-31 and revised twice. Revision 1, by the Architect and the orchestrator on 2027-01-01, after round 1 of the contract review: seven findings, which the Architect held true against the tree (the wrapped note could lie under the open menu, so the call bar now aligns its items to the bottom, the new block PC-6, and the page gained a narrow-chat step; the clearing claim did not match the effect; a Start that never gets an answer leaves the Call button disabled, now a Limit and a follow-up row; the focus limit; the greeting description; the action premises of four cases; and the count of the duplicate search). Revision 2, by the orchestrator, after round 2, a review of the delta: three P4 text findings, each verified against the code (the focus request and the disabled field, the late failure and the live-thread guard, and the speech predicate; one comment of PC-4 follows the same finding); no round 3, under the lane's rule for text-only repairs. The contract was committed before the code, as `02ca9d792960bf807bf7e2884719a8166d11710e` at 01:42:11Z. After the code review (round 1, one P4 finding, verified by the orchestrator) one line of the test file moved (L-2 enters its `try` before `open()`), which is the repair commit `4203ae87747a4696d225752f146512a396d7490f` at 02:15:25Z. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1200: a call whose start the vessel did not confirm starts no camera and no greeting, and says so.** In a 1:1 crew chat, `handleStartCall` (`ui/src/components/profile/ProfileChatTab.tsx`, PC) gets a thread if the chat has none, writes `meeting_active` on it (a PATCH), and then went on whatever the answer was. `setMeetingActive` returns `null` for an answer that is not OK, for a request that fails, and for a body that is not JSON, is `null` or has no text `id`; after such a `null` the page still started the camera for a Video call and still asked the crew member for a greeting, for a Video and for an Audio call (the reply goes into the chat, and by reading it is spoken when the output policy allows it); and when no thread was obtained the function ended without a word. The call view, with its camera button, is drawn only while the thread says that the call is live, so the camera could run with no call view, and nothing at the Call button said that the call did not start. Now, after the write, the camera and the greeting run only if the answer says that the call is live (`updated?.metadata?.meeting_active`); otherwise the page says "The vessel did not confirm the call. Press Call to try again." beside the Call button: a `role="alert"` span with the test id `call-start-note`, the first child of the call bar, left of the button. The text names no cause, because `setMeetingActive` returns the same `null` for a refusal and for a failed request. One slot of PC (`unconfirmedCall`) names the crew member and the thread, so that the note shows only in that chat; it clears at the next press of Video call or Audio call and when a live call comes on screen (the effect that reads `meetingActive` clears it, so that it does not come back when that call ends); an answer without `meeting_active` counts as not started; and no note is recorded when another tab's notice has already made that thread live (`isCallLiveNow`). The call bar now aligns its items to the bottom (`alignItems: 'flex-end'`, the new block PC-6), so that a note of several lines grows upwards from the button's lower edge and the Call menu, which opens 6 px below the button, does not open over it; a note that is lower than the button is centred beside it. The guarded line `if (video) void startCameraStream();` is kept word for word, because a source-scan test pins it. Reach: ordinary (the vessel refuses the thread or its state, or the request fails, while the Captain presses Video call or Audio call; by reading the vessel answers 503 without a thread store); not measured in a browser except by the page row below. Limits, as the contract states them: a lost answer may hide a call that the vessel did start, and pressing Call again is safe (a Start on a running call keeps its start); there is one slot, so a press in another chat replaces or clears the note; a late failure after a change to a chat that is already live records the note for the chat that he left (by reading; no case covers this order); a request that never ends shows no note, and the Call button stays disabled in that view until the browser gives up (as today, a row of its own); a note of more than one line can make the bar taller; the note is lost when the chat is unmounted or the page is reloaded, and is still there on the way back after another tab's call; a camera that already ran before the press is not stopped; the focus that the pressed button held is dropped as today and this change adds no focus move; what a screen reader says was not measured; and End call and the group's meeting toggle stay silent when their write fails (rows of their own).
- **The files.** Production (1): `ProfileChatTab.tsx` (3,875 to 3,896 lines, +24 and -3; PC-1 to PC-6). Tests: 1 new file, `ui/src/components/profile/__tests__/ProfileChatTab.callNotStarted.bf1200.test.tsx` (TA, 336 lines; TA-1): 13 new runs (R-1 in five forms, T-1, C-1, L-1, L-2, S-1, S-2 and K-1 in two forms, the controls); no existing case changes and none is retired. Two paths in all, 360 insertions and 3 deletions (the commit `c5fc737c3` at 04:17:56Z). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied PC-1 to PC-6 and TA-1 by hash, and, after the code review, a second call of the same kind moved the one line of the repair in the test file. The orchestrator compared the hashes itself, on the work tree and again after the commit: PC `59B1C9EFCA6C5047C25A8205AC15AB60C380C130730DE3C0F7832FE9DFFDA18D` (the base's is `6E9DCE1A4D28225730728093D42B1439FADB539B5FAF0B5948D67E97B1A756EA`) and TA `15FB57BB556BF022B59B2995D0145C71798852D9EE9ABC643B3CD6004947603D`. The block checker read the committed contract (revision 2 and its repair) CLEAN.
- **Not changed,** as the contract's section 8 lists: a confirmed Start (the claim of the call for this tab, the store update, the camera, the greeting and its rules); the requests and their bodies, and what `setMeetingActive` returns; `CallMenu.tsx`, End call, the group's toggle, the call view and its camera button, and Settings; and the bar's own style except its vertical alignment, the button's place while there is no note, and the vessel.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA (13 runs) and the greeting file of BF-1023, `ProfileChatTab.callGreeting.bf1023.test.tsx` (TG, 8 runs): 21 runs, which are also the campaign's baseline; **B** = nine files of the contract's section 7 (`ProfileChatTab.bf1027`, `ProfileChatTab.audioControl`, `ProfileChatTab.threadTranscript`, `ProfileChatTab.ad1062`, `ProfileChatTab.ad1075`, `ProfileChatTab.voicewave`, `ProfileChatTab.callStatus.ad1434`, `CallMenu.test` and `AgentProfilePanel.escape.ad1308s2`, all in `ui/src/components/profile/__tests__/`): 230 runs. The contract's Run B names ten files; the tenth, TG, runs in A here. **The base** is the tree of `a5dc1899a` (a clean tree, `D:\ProbOS-worktrees\speech-hxi-base12`, whose `ui` tree `310f8d23f934` equals the contract commit's; the candidate's TA was copied into it for the red table, and removed afterwards). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record) and, for `npx tsc -b`, the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1200` of the lane's files; the raw logs are in `C:\Users\seang\AppData\Local\Temp\hxi-capped\`, copied to `capped-b12` of the lane's files). **The figures below are from runs on the final files:** PC and TA equal the oracle's `final` by sha256 (checked by the campaign before its first row and after its last, at 03:47Z and 03:51Z, and again by the orchestrator before the commit), and nothing touched the work tree between those checks and the runs. Earlier runs of the same steps read the same but were made before that check and are not the figures: a type check at 02:23Z (exit 0), a red table and a Run A with TA alone (13 runs: 11 failed and 2 passed on the base, 13 passed on the candidate, 02:23Z and 02:24Z) and a Run B of ten files (238 runs, the same 2 act lines, both trees, 02:24Z and 02:25Z); they stay in the same folder (`run-tsc.0223z.txt`, `run-redA.ta-only.txt`, `run-candA.ta-only.txt`, `run-baseB.0224z.txt`, `run-candB.0225z.txt` and the first entries of `run-redA.txt` and `run-candA.txt`). Each run of the figures was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (04:00:07Z) | exit 0 (22.1 s, peak 1,405 MB) |
| The red table (A over the base's code, 03:46:39Z) | **A: 21 runs, 11 failed and 10 passed**, exit 1 (11.3 s, peak 428 MB), with no hang and no `not wrapped in act` line; each of the 11 failing runs of TA fails at an assertion of its case: in R-1 [Video 503], R-1 [Video null], R-1 [Video no flag] and L-2 at the camera (`expected "vi.fn()" to not be called at all, but actually been called 1 times`), in R-1 [Audio 503] and R-1 [Audio no answer] at the greeting request (`to have a length of +0 but got 1`), and in T-1, C-1, L-1, S-1 and S-2 at the note (`Unable to find an element by: [data-testid="call-start-note"]`); the 2 runs of TA that pass on the base are the two K-1 controls, and the 8 runs of TG pass |
| Green on the candidate (03:47:03Z) | **A 21 passed** (TA 13, TG 8), 0 `stderr` headers, 0 `not wrapped in act` lines (7.6 s, peak 471 MB) |
| B on the base (04:00:39Z) | **230 passed** (9 files; 30.0 s, peak 544 MB), 20 `stderr |` headers and 2 `not wrapped in act` lines in 1 file (`AgentProfilePanel.escape.ad1308s2.test.tsx`) |
| B on the candidate (04:01:24Z) | **230 passed** (9 files; 28.2 s, peak 502 MB), each file's passed, failed and skipped counts equal to the base's, the same 20 headers and the same 2 act lines in the same file |

### Campaign of record

The mutation campaign is the 15 rows of the contract's section 6 over a baseline of 21 runs (TA and TG; every row runs those two files). It runs one process at a time through the guarded wrapper (one worker, a memory cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f215`, at the contract's repair commit `4203ae877` with the candidate's two files staged; the files equal the oracle, hash-checked first and restored by hash after every row), each row a one-line `old` to `new` change of PC that the cases its cell names are to kill. **It ran once, as 16 runs (the baseline and 15 rows) from 03:47:33Z to 03:51:05Z (the campaign's start and exit stamps in the chain's log): the baseline passed 21 of 21, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 363 to 482 MB, 7.0 to 7.8 s each).** The record is `campaign-bf1200.json` in the lane's files (the runner's log is `campaign-run.log`). Rows 1 to 5 change the guard after the write (its return removed; the camera or the greeting started before it; the guard kept for a Video call only; the guard on a missing answer only, so that an answer without `meeting_active` still starts) and fail R-1 in its forms, L-2 and K-1 [Video]; rows 6 to 9 change the recording of the note (none; recorded also while the thread is live; recorded for the thread on screen; none when no thread was obtained) and fail R-1 [Video 503], C-1, L-2, T-1 and S-1; rows 10 to 13 change its clearing and its scope (a new press; a live call; the crew member; the thread) and fail C-1, L-1, S-1 and S-2; row 14 (the alert role) fails R-1 [Video 503] and row 15 (a camera for an Audio call) fails K-1 [Audio]. No row covers the note's style or the bar's alignment (PC-6): jsdom has no layout, and the page row below measures both.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA and TG 21 runs | none (baseline) | none | 21 passed (21) | none |
| 1 | `ui/src/components/profile/ProfileChatTab.tsx` | R-1 [Video 503], R-1 [Audio 503], L-2 | 7 failed, 14 passed (21) | **L-2**, **R-1**, T-1 |
| 2 | `ui/src/components/profile/ProfileChatTab.tsx` | R-1 [Video 503], K-1 [Video] | 6 failed, 15 passed (21) | **K-1**, L-2, **R-1**, T-1 |
| 3 | `ui/src/components/profile/ProfileChatTab.tsx` | R-1 [Video 503], R-1 [Audio 503] | 7 failed, 14 passed (21) | L-2, **R-1**, T-1 |
| 4 | `ui/src/components/profile/ProfileChatTab.tsx` | R-1 [Audio 503], R-1 [Audio no answer] | 4 failed, 17 passed (21) | C-1, **R-1**, S-2 |
| 5 | `ui/src/components/profile/ProfileChatTab.tsx` | R-1 [Video no flag] | 1 failed, 20 passed (21) | **R-1** |
| 6 | `ui/src/components/profile/ProfileChatTab.tsx` | R-1 [Video 503], C-1 | 9 failed, 12 passed (21) | **C-1**, L-1, **R-1**, S-2, T-1 |
| 7 | `ui/src/components/profile/ProfileChatTab.tsx` | L-2 | 1 failed, 20 passed (21) | **L-2** |
| 8 | `ui/src/components/profile/ProfileChatTab.tsx` | T-1 | 1 failed, 20 passed (21) | **T-1** |
| 9 | `ui/src/components/profile/ProfileChatTab.tsx` | T-1, S-1 | 2 failed, 19 passed (21) | **S-1**, **T-1** |
| 10 | `ui/src/components/profile/ProfileChatTab.tsx` | C-1 | 1 failed, 20 passed (21) | **C-1** |
| 11 | `ui/src/components/profile/ProfileChatTab.tsx` | L-1 | 1 failed, 20 passed (21) | **L-1** |
| 12 | `ui/src/components/profile/ProfileChatTab.tsx` | S-1 | 1 failed, 20 passed (21) | **S-1** |
| 13 | `ui/src/components/profile/ProfileChatTab.tsx` | S-2 | 1 failed, 20 passed (21) | **S-2** |
| 14 | `ui/src/components/profile/ProfileChatTab.tsx` | R-1 [Video 503] | 10 failed, 11 passed (21) | C-1, L-1, **R-1**, S-1, S-2, T-1 |
| 15 | `ui/src/components/profile/ProfileChatTab.tsx` | K-1 [Audio] | 1 failed, 20 passed (21) | **K-1** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53087573680`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), on the draft pull request #2366 (opened at 04:19:23Z only for this CI run, so that the whole suite does not occupy the shared host) whose head is the batch branch `fix/bf-1200-bf-1201-bf-1202-the-hxi-batch-12-20270101` at `2667f42c70b35d7bdecbb087de4d9fcfdfab7014` (its `ui` subtree is `a97e4fa6bd6ea952453718ef17b0cac5292dd5c3`; against `origin/main` `dfe04a474c45f8917554187489451e835612c874` and its `ui` subtree `310f8d23f934a87a9d6966cbf8f91349e6b20eb9`, eight `ui/` paths differ, the eight production and test paths of the three items). The job ran on GitHub's merge ref of that head into `origin/main` (`34347741336547cd45d53f4a696a61a2831e940f`, made at 04:19Z over `dfe04a474`). **`npm run test` read 631 test files passed and 7,837 tests passed with 1 skipped (7,838 in all) in 483.60 s (Vitest's `Start at` 04:20:16), and `npm run build` ran its type check and the Vite build to the end (`built in 39.54s`): the job's conclusion is success (04:19:28Z to 04:29:24Z).** The base is the previous batch's measured suite on the same `ui` subtree (`310f8d23f934`, the CI run of pull request #2363: 629 files, 7,802 passed and 1 skipped); this batch adds 35 runs (BF-1200 13 runs and BF-1201 19 runs, each in a new file, and BF-1202 3 runs in an existing file) and 2 files, and 631 files and 7,802 + 35 passed are the measured 631 and 7,837. No test failed. The retained record is `ci-ui-tests-b12-draft.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path, so the `ui` tree is still this branch's; the final head's CI runs the whole UI suite again on its merge ref.

**The page.** One Chromium row (P-1 of the contract's section 12), run on two trees, and both read as the contract's table says (its result table, line 4). Chromium 148.0.7778.96 (Playwright's own build, launched with `--use-angle=d3d11`), the project m390 (a 390 x 844 window, a coarse pointer, the Mobile shell), one worker, through the lane's guarded probe runner. The vessel was stubbed by the row: the chat is Yeo's and has no thread, the thread is made by a stubbed POST, and the PATCH that starts the call answers 503 `{ detail: 'Chat thread store not available' }`, the row's one deliberate failed request, whose console echo was the one console error of each run. **The camera was a stand-in**: the row replaced `navigator.mediaDevices.getUserMedia` in the isolation's one init script with a function that counts its calls and rejects with `NotAllowedError: Permission denied`, so no camera was opened and no real vessel was used. The four lab files (`e2e/bf1200-probe.spec.ts` sha256 `8E1776DA...`, `e2e/_helpers.bf1200.ts` `8FB769B4...`, `playwright.bf1200probe.config.ts` `77F5BC82...` and `vite.bf1200probe.config.ts` `B161CC7F...`, in the lab outside the repository, `D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui`) were written by a Builder (`general-purpose` on `claude-sonnet-5.5`, with no run in its brief) and ran without a repair; they type-check (`npx tsc --noEmit -p tsconfig.bf1200-e2e.json`, exit 0 in 1.8 s; the same program with one deliberate type error exits 2, which is the control that the check can fail: `bf1200-probe\tsc-negctl.txt`), and the lab's `src` was proved equal to each tree by file count and SHA-1 first. **The base** (the tree `base12`, `ui` tree `310f8d23f934`, 1,042 files, PC `6E9DCE1A...`; label `b12-bf1200-base`; 03:56:50Z to 03:57:05Z; exit 0; peak 1,184 MB): 17 premises and 5 verdicts held. After Call and Video call the page had asked for the thread once and written `{ meeting_active: true }` once (answered 503), the camera stand-in had been called once, one greeting had been requested and no note was on the page (the camera's own error line, from the refusing stand-in, was the only alert); the bar was 334 x 38 px with the button 78 x 25 px, its items centred; one console echo (the declared 503), no other error and one page load. **The candidate** (the tree f215, 1,043 files, PC `59B1C9EF...`; label `b12-bf1200-cand`; 03:59:23Z to 03:59:35Z; exit 0; peak 1,121 MB): 21 premises and 16 verdicts held. Step 1: the camera was not asked for and no greeting was requested; the note (`role="alert"`) held the whole text, "The vessel did not confirm the call. Press Call to try again.", in 2 lines (28 px) inside the bar, ending 8 px left of the Call button; the button's left edge (300.0 px), width and height were as before and the page did not scroll sideways; the bar was 41 px high (38 at rest). Step 2: after Call again the menu was open (its top at 79 px, the note's lower edge at 73 px: no overlap). Step 3: with the chat column set to 250 px (the bar 250 px wide) the note had 3 lines and was 42 px high (17 px taller than the button; the premise's threshold is 12 px), the bar 55 px high, the menu's top at 93 px, 6 px below the note's lower edge (87 px), and the page did not scroll sideways. The same one console echo, no other error, no denied request and one page load. **A by-hand mutant of the page row** (label `b12-bf1200-mutcenter-cand`; 04:04:38Z to 04:04:50Z; exit 1): the candidate's `ProfileChatTab.tsx` with one word changed in the call bar's style (`alignItems: 'flex-end'` to `'center'`, PC-6 undone; sha256 `C95D230D...`; a scratch copy of the tree, deleted afterwards) failed exactly one verdict, step 3's "the menu's box does not overlap the note's" (the menu's top at 84.5 px against the note's lower edge at 87 px: 2.5 px over, 64 px wide), and the other 15 verdicts held, so the row tells the bottom alignment from the centred one (steps 1 and 2, where the note has two lines, do not). **The two existing specs** (`e2e/audio-output-control.spec.ts` under the lab's `nb1027` configuration and `e2e/bf1027-one-call-speaker.spec.ts` under its own, one worker, through the lane's capped runner) read the same on both trees: 1 passed and 4 passed (base 03:54:43Z to 03:56:38Z, candidate 03:57:20Z to 03:59:11Z). **Not measured:** a real vessel, a real camera, any other browser or window, and what a screen reader says. No pytest process was seen in any sample that saw the probe's Chromium (the sampler's files `cpu-b12-bf1200-base.csv` and `cpu-b12-bf1200-cand.csv`). The records are `browser-b12-base.txt`, `browser-b12-cand.txt` and `browser-b12-mutcenter.txt`, `chromium-bf1200/` (each run's JSON, hygiene record and PNGs, labels `b12-bf1200-base`, `b12-bf1200-cand` and `b12-bf1200-mutcenter-cand`) and `browser-chain-b12-0358z.log` in the lane's files; the chain's first two starts (`browser-chain-b12-0354z.log` and `browser-chain-b12-0357z.log`) stopped before any browser step, on two faults of the chain itself (its check of the type-check list read only the wrapper's printed tail, and then the guarded type check refused a milestone name that had already run), and nothing of the page ran in them.

### Review

- **Contract:** round 1 NOT READY (seven findings, all held true by the Architect and adopted as revision 1), round 2 (a delta review by the same reviewer) NOT READY (three P4 text findings, each verified by the orchestrator and repaired as revision 2); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run. No round 3, under the lane's rule for text-only repairs.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 6,479 bytes), run on the staged diff (index tree `7f1003a65c4fae1966a5017b705ac5a9d14d3854` after the repair; no test, build, browser or server was started by it): **NOT READY, one P4, `Size findings` 0.** The finding, verified by the orchestrator: in L-2 of the new test file `await open()` stood before the `try` whose `finally` settles the held answer, and `open()` holds an assertion, so a failing setup would bypass the `finally` and leave a deferred answer that nothing settles (an unconsumed deferred answer, not a hung request: no Start has been pressed on that path). It held the other properties by reading: that both call kinds share the return before the camera and the greeting; that a failed Start records the note and a Start that finds the call live records none; the ownership, the clearing and the layout of the note (rendered geometry not checked); that a confirmed Start keeps its order (claim, store update, camera, greeting, with the busy reset in a `finally`); and that the request bodies and identifier encoding are unchanged. By execution of read-only comparisons it found that expanding PC-1 to PC-6 against HEAD reproduces the staged PC byte for byte, that TA-1 equals the staged test, and that the 15 `old` strings of the mutation table each occur once; and by search 3 direct mounts of the chat (`CompactApp`, `MobileShell` and `AgentProfilePanel`), 7 source-scan consumers of `ProfileChatTab.tsx?raw` whose strings and patterns remain compatible, 2 files that name the note, 1 production caller of the greeting, 18 timer sites in PC and none in TA, and 23 test imports and 33 file-scope declarations with no unused binding.
- **Repair and code, round 2:** the orchestrator repaired the finding with a one-line move in the test file and in the contract's TA-1 block (a separate contract commit, `4203ae877`: one path, 2 insertions and 2 deletions), and sent the delta to the same reviewer (brief `review-code2-brief.md`, 4,208 bytes): **READY with no finding, `Size findings` 0.** It found `open()`, the press, the premises and the notice inside the `try` with the `finally` resolving the answer before awaiting the drain; that `git diff --no-index` between the two oracle test files shows one hunk, and that applying only that replacement to the round 1 oracle gives the round 2 oracle and the work tree exactly; that the index tree equals the one in the brief; that the 15 mutation rows and the red table are unchanged; and that `git diff --cached --check` exits 0.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates): the three rows of the contract's section 9: End call says nothing when its write fails (the call stays live and the button still reads "End call", but the camera stops; P3); the group's meeting toggle says nothing when its write fails, and "Meeting ended" is posted before the write (P3); and a Start or an End that never gets an answer keeps the Call button disabled and says nothing (neither request has a deadline, and a deadline needs its own decision, because a late answer can still start the call at the vessel; P3). Row F471 is repaired by this change. #2034 stays open.
