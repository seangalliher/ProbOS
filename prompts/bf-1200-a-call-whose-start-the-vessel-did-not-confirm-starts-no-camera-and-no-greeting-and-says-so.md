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
