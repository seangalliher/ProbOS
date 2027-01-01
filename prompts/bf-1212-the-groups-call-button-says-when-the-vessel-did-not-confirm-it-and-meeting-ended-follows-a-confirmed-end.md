# BF-1212 -- The group's call button says when the vessel did not confirm it, and "Meeting ended" follows a confirmed end

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01

**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2027-01-01, in two rounds of the contract review and one round of the code review. Revision 1 (32 hunks) after round 1 (eight findings: two P2, two P3 and four P4, each held true by the orchestrator and against the tree by the Architect): the mutation table had no File column, which the campaign's runner needs; the note that a reply sets was cleared by the effect of the same flag change, so a note now clears only when the flag reaches the state that the press asked for (the new case L-3 and the new row 17; the order of React's updates was settled by reading the installed source in round 2); a sixth test file imports the header (Run B counts 73); "a body that is not a thread" became "not JSON or has no string `id`"; the test file's header names both doubles; two censuses were recounted (15 vessel lines, four browser specs); the layout text names the longest word and the conversion modal; "share no changed production or test file". Revision 2 after round 2 (two P4 text findings, repaired by the orchestrator: the vessel also answers 503 when its store is unavailable, and closing the conversion modal does not bring back a note that was cleared meanwhile), and a third P4 text repair by the orchestrator, found with BF-1213's round 2: an answer that holds only an `id` is stored under the `id` that it carries. Revision 3 (15 hunks, in the new test file TA and in the text: the code of the header does not change) after round 1 of the code review (one P3 finding, about the new test file): 12 of the 19 runs that pass the recording `onCallStarted` did not look at what it recorded, so a confirmed End that told PC of a started call would have passed; each of them now asserts it, and row 18 is new.

**Status:** revision 3, after round 1 of the code review
**Issue:** #2034 (F501, and the test gap F95). It stays open.
**Depends on:** BF-1027 (the notice between tabs) and BF-1200 (the form of the note), both merged.
**Tests:** 20 new runs in 1 new file. One existing case is reversed.
**Tree of every anchor:** `HEAD:ui` = `da53dc918bcaae0d923baa7fe4a3358e42a4188e` (read at `003475975abb94fa543f584d6a7762ee4511a016`). Blobs: GH `d9f822145aba00e2a6ec9c2a86c5b9e51c397562`, TT `571b1c88a65d188274fa4b8728e0a88c8ac03749`. The orchestrator re-anchors on the tree the batch is built on, and records the sha256 of every file.

## 0. Scope

The call button in the header of a group chat. UI only.

**Short names:** **GH** `ui/src/components/profile/GroupChatHeader.tsx`; **PC** `ui/src/components/profile/ProfileChatTab.tsx` (read only); **TH** `ui/src/components/sidebar/threadApi.ts` (read only); **TT** `ui/src/components/profile/__tests__/GroupChatHeader.transcript.test.tsx`; **TA** `ui/src/components/profile/__tests__/GroupChatHeader.meetingWrites.bf1212.test.tsx` (new).

"The write" is the PATCH of the thread's `meeting_active`. "The line" is the "Meeting ended" message in the chat.

**The two sentences.** BF-1213 (End call in the 1:1 chat) holds the same text:

- End: "The vessel did not confirm the end of the call. Press End call to try again."
- Start, in the group: "The vessel did not confirm the call. Press Start call to try again."

The group button shows only an icon. "Start call" and "End call" are its accessible name and its tooltip (GH:267, 269). The 1:1 End button shows the words "End call". The 1:1 Start note keeps BF-1200's "Press Call", because that button reads "Call".

**Other changes**
- BF-1211 (`useStore.ts`, `BillDashboard.tsx`) and BF-1213 (PC) share no changed production or test file with this one. Nor do BF-1207 and BF-1208.
- The trackers `DECISIONS.md` and `PROGRESS.md` are shared: every change edits them.

| Blocks | New runs | On the base | Mutation rows | Whole suite, this change alone on the read tree |
|---|---|---|---|---|
| GH-1 to GH-6, TT-1 to TT-3, TA | 20 | 17 fail, 3 pass; the reversed case of TT fails | 1 to 18 | 632 files, 7,875 passed, 1 skipped (predicted) |

## 1. Problem

`handleToggleMeeting` (GH:114-132) posts "Meeting ended" first and writes afterwards (GH:121-128). `setMeetingActive` gives `null` for an answer that is not OK, for a request that fails, and for a body that is not JSON or has no string `id` (TH:574-590, 673-689). Then GH shows nothing. After a failed End, the chat says that a meeting has ended while it goes on.

**Reach.** Ordinary, by reading:

- PC mounts GH for every chat that has a thread (PC:2868). PC is the chat of the crew panel (`AgentProfilePanel.tsx:879`), of Compact (`CompactApp.tsx:260`) and of Mobile (`MobileShell.tsx:268`).
- The button shows when at least two participants are crew members that the page knows (GH:56-59, 263).
- The vessel answers 503 without a thread store and 404 when the thread has gone (`src/probos/routers/threads.py:38-42, 382-386`). The request can also fail.

Not measured in a browser.

## 2. Solution

Write first. A press is **confirmed** when the answer has a string `id` and its `meeting_active` is what he asked for; a missing flag counts as not live. The line follows a confirmed End. Any other answer shows an alert under the controls, unless the store shows the state that he asked for once that answer is handled.

| The answer | On the base | After this change |
|---|---|---|
| **End:** a thread without the flag | the line, then the write; the store is updated | the store is updated, then the line; no note |
| **End:** a thread whose flag is still true | the line; the store is updated | no line; the store is updated; the End note |
| **End:** `null` | the line; nothing says that it failed | no line; the End note |
| **End:** `null`, and the store shows it ended by then | the line | no line, no note |
| **Start:** a thread with the flag | `onCallStarted`, then the store is updated | the same; no note |
| **Start:** a thread without the flag | the store is updated, nothing else | the same, and the Start note |
| **Start:** `null` | nothing | the Start note |
| **Start:** `null`, and the store shows it live by then | nothing | nothing |
| none yet | End: the line is posted, and the button waits for the write | nothing shows |

Until the answer, the button keeps its name and stays enabled, as today. The name follows the store.

**Decisions**
- **The line follows this press's own answer; the store only silences the note.** The store can show the end through another tab's notice, and that tab posts its own line. It can also show it through a read of the thread that lands first. If the store decided the line, that read would lose a true one.
- **The line names the crew that was in the room at the press,** as today. Its text, role, author and metadata do not change.
- **A line whose own post fails stays silent** (section 9). The meeting has ended by then, and the button shows it.
- **No busy state.** The button would then stay locked while a request hangs (F502).
- **`role="alert"`.** In `ui/src/components`, a write that failed is an alert in the chat's call bar (PC:2824), the work board and the camera settings, and a status in the personnel and communications forms. This follows the chat.
- **The note goes** at the next press, and when the call reaches the state that the press asked for, whoever caused it. It is cleared and not hidden, so it does not come back later. A change away from that state keeps it. Example: another tab's notice shows the call ended, and the answer to this End still says that it runs. That answer puts the flag back and sets the note; a rule that cleared at every change would take the note away at once (L-3).
- **No thread guard.** PC gives GH the thread as its key, so another chat unmounts this header. An answer that arrives later still updates the store and posts the line in its own chat.
- **Reversing AD-923's order is safe.** Nothing in `src/probos` reads the line's metadata. The page shows a new message from its own event, whatever the call's state (`ui/src/store/useStore.ts:3646-3684`). Only messages of role `agent` are spoken (`profileTranscript.ts:305`).

**Layout,** by reading, not measured in a browser. The note is the last child of the header and takes a whole line of the wrapping row (`flex: 0 0 100%`). The lines above it keep their items, so no control moves. The chat below moves down.

- **Width.** The note has the header's width less 24 px (`padding: '6px 12px'`). The longest word of both sentences is `confirm`, seven characters, by estimate at most 50 px at 11 px. No word needs to break at the widths below. In a narrower header, `minWidth: 0` and `overflowWrap: 'anywhere'` let it break.
- **Lines.** By estimate one or two in a 480 px window and two in a 390 px one.

**The add picker** opens from the add button and covers what is below it (GH:346; `AddParticipantPopover.tsx`, `zIndex: 50`). While it is open it can cover the note. The button that the note names opens nothing.

**The conversion modal** (`ui/src/components/chats/NewChatModal.tsx:104-106`: absolute, `inset: 0`, `zIndex: 40`) is a child of the header that takes no place in its row. Its nearest positioned ancestor is the root of the chat tab (PC:2809). While it is open it covers the whole tab, the note included; when it closes, the note is visible again if it has not been cleared meanwhile (the effect clears it when the call reaches the state that the press asked for, also while the modal is open). It opens only from the Captain's 1:1 home chat (GH:357), which ordinarily has one crew member, so no call button here and no note.

### Limits

- **A lost answer** can hide an End that took effect. The note shows, and the line comes with the End that is confirmed. Without a second press there is no line; the base had one. By reading, a second press is safe: an End on an ended call changes nothing, and a Start on a running call keeps its start (`src/probos/threads/__init__.py:523-535`).
- If the page goes between the confirmed End and the post, the line is missing. On the base, a page that went between the post and the write left a false line.
- Two confirmed Ends post two lines, as today: two quick presses, or two tabs.
- A Start that he presses at once after an End can stand before the line.
- The note goes with the header, when he changes the chat or leaves it. A failure that arrives after that is told nowhere.
- A request that never ends shows nothing (section 9).
- If fewer than two crew members are left, the button goes and the note stays until the call reaches the state he asked for or the header goes.
- **An answer that holds only an `id`** counts as a thread without the flag, whatever that `id` is: an End is confirmed and its line is posted, a Start is not confirmed. The header stores that answer as on the base, under the `id` that it carries (`setChatThread`, `ui/src/store/useStore.ts:2486-2490`): when the `id` is the requested thread's, that thread then lacks its other fields; when it is another thread's, that thread is replaced and the requested one stays as it was. By reading, the vessel does not send it for this write: on success it answers with the whole thread and a missing thread gives 404 (`src/probos/routers/threads.py:382-386`; an unavailable store gives 503, `:38-41`, which section 1 covers), so this branch has no `id`-only success fallback: that belongs to the title save (`:411`). Rejecting an incomplete thread is F99's (dump 405-407).
- Whether a screen reader speaks the note was not measured.

### Rejected

- **A note that names the cause.** TH gives the same `null` for each.
- **A note above the controls.** The button would move away under the pointer.
- **A line that is posted first and then corrected.** Two messages for one end.

## 3. The change

Each SEARCH occurs once in GH.

**GH-1.** The import.

```
<<<<<<< SEARCH
import { useRef, useState, type ReactElement } from 'react';
=======
import { useEffect, useRef, useState, type ReactElement } from 'react';
>>>>>>> REPLACE
```

**GH-2.** The two sentences.

```
<<<<<<< SEARCH
interface GroupChatHeaderProps {
  threadId: string;
=======
/** BF-1212 (#2034 F501): what the header says of a press that the vessel did not confirm. Each names the button as it is then. */
const UNCONFIRMED = {
  start: 'The vessel did not confirm the call. Press Start call to try again.',
  end: 'The vessel did not confirm the end of the call. Press End call to try again.',
} as const;

interface GroupChatHeaderProps {
  threadId: string;
>>>>>>> REPLACE
```

**GH-3.** The flag moves above the early return, with the note's state and its effect.

```
<<<<<<< SEARCH
  const [hoveredId, setHoveredId] = useState<string | null>(null);

=======
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  // AD-920: meeting-mode flag (persisted on the shared thread). The toggle
  // flips metadata.meeting_active via the scoped set_meeting_active writer.
  const meetingActive = !!thread?.metadata?.meeting_active;
  // BF-1212 (#2034 F501): the last press that the vessel did not confirm. Cleared, not hidden, at the next press and when the
  // call reaches the state that the press asked for, by any cause, so that it does not come back later. A change away from that
  // state keeps it: an answer that puts the old flag back also sets the note, and this effect runs after both.
  // PC keys this header by its thread, so the note belongs to one chat.
  const [unconfirmed, setUnconfirmed] = useState<keyof typeof UNCONFIRMED | null>(null);
  useEffect(() => { setUnconfirmed((note) => ((note === 'start') === meetingActive ? null : note)); }, [meetingActive]);

>>>>>>> REPLACE
```

**GH-4.** The flag's old place.

```
<<<<<<< SEARCH
  // AD-920: meeting-mode flag (persisted on the shared thread). The toggle
  // flips metadata.meeting_active via the scoped set_meeting_active writer.
  const meetingActive = !!(thread.metadata as Record<string, unknown> | undefined)?.meeting_active;

  // AD-969: the add-control's branch key. ONLY the Captain's 1:1 home DM
=======
  // AD-969: the add-control's branch key. ONLY the Captain's 1:1 home DM
>>>>>>> REPLACE
```

**GH-5.** The handler.

```
<<<<<<< SEARCH
  // AD-923: ending a meeting writes a deterministic end-of-meeting marker into
  // the thread transcript (the thread IS the transcript) BEFORE the flag is
  // cleared. The marker is client-side + deterministic (no LLM, no backend
  // change): role:'system' reuses the existing append endpoint and skips the
  // AD-914 role=="captain" fan-out gate. Honest-degrade: appendMessage -> null
  // never blocks End.
  async function handleToggleMeeting() {
    if (meetingActive) {
      const n = crewParticipants.length;
      const names = crewParticipants.map((p) => p.agent.callsign).join(', ');
      const marker = names
        ? `Meeting ended — ${n} participant${n === 1 ? '' : 's'}: ${names}.`
        : `Meeting ended — ${n} participants.`;
      await appendMessage(threadId, {
        author_id: 'system',
        role: 'system',
        body: marker,
        metadata: { meeting_end: true, participant_count: n },
      });
    }
    const updated = await setMeetingActive(threadId, !meetingActive);
    // BF-1027 (#1961, review round 1): starting the call here is the Captain choosing this tab to play it.
    if (updated && !meetingActive && updated.metadata?.meeting_active) onCallStarted?.(threadId);
    if (updated) setChatThread(updated);
  }
=======
  // AD-923: ending a meeting writes a deterministic end-of-meeting marker into
  // the thread transcript (the thread IS the transcript). The marker is
  // client-side + deterministic (no LLM, no backend change): role:'system'
  // reuses the existing append endpoint and skips the AD-914 role=="captain"
  // fan-out gate.
  // BF-1212 (#2034 F501): the marker follows an End that the vessel confirmed. AD-923 posted it first, so a failed End left
  // "Meeting ended" in the chat of a running meeting. A marker whose own post fails is lost without a word.
  async function handleToggleMeeting() {
    const wanted = !meetingActive;
    setUnconfirmed(null); // BF-1212: a new press
    const updated = await setMeetingActive(threadId, wanted);
    const confirmed = !!updated && Boolean(updated.metadata?.meeting_active) === wanted;
    // BF-1027 (#1961, review round 1): starting the call here is the Captain choosing this tab to play it.
    if (confirmed && wanted) onCallStarted?.(threadId);
    if (updated) setChatThread(updated);
    if (!confirmed) {
      // The store can show what he asked for by now, as after another tab's notice: then there is nothing to try again.
      const live = Boolean(useStore.getState().chatThreads.get(threadId)?.metadata?.meeting_active);
      if (live !== wanted) setUnconfirmed(wanted ? 'start' : 'end');
      return; // no marker without a confirmed End
    }
    if (wanted) return;
    // The crew that was in the room at the press.
    const n = crewParticipants.length;
    const names = crewParticipants.map((p) => p.agent.callsign).join(', ');
    const marker = names
      ? `Meeting ended — ${n} participant${n === 1 ? '' : 's'}: ${names}.`
      : `Meeting ended — ${n} participants.`;
    await appendMessage(threadId, {
      author_id: 'system',
      role: 'system',
      body: marker,
      metadata: { meeting_end: true, participant_count: n },
    });
  }
>>>>>>> REPLACE
```

**GH-6.** The note.

```
<<<<<<< SEARCH
          onClose={() => setConvertOpen(false)}
        />
      )}
=======
          onClose={() => setConvertOpen(false)}
        />
      )}
      {/* BF-1212: last, and on a line of its own, so that no control moves. */}
      {unconfirmed !== null && (
        <div
          role="alert" data-testid="group-call-note"
          style={{ flex: '0 0 100%', minWidth: 0, color: '#e07060', fontSize: 11, lineHeight: '14px', overflowWrap: 'anywhere' }}
        >
          {UNCONFIRMED[unconfirmed]}
        </div>
      )}
>>>>>>> REPLACE
```

**Source tests of GH.** One file reads GH as text, `GroupChatHeader.meeting.test.tsx:185-189`. It refuses call-audio names, and none is added.

## 4. Tests

### The reversed case (TT)

"append fires BEFORE the meeting flag is cleared" (TT:92-111) pinned the defect as AD-923's contract. AD-923's reason was that a failed append must never block the End. That still holds, because the End no longer waits for the append. The case now pins the opposite order.

**TT-1.**

```
<<<<<<< SEARCH
// marker AND clears meeting_active; the append fires BEFORE the clear; Start
// does NOT append; and the HXI no-emoji guard on the composed marker body.
=======
// marker AND clears meeting_active; the append fires AFTER the write (BF-1212
// reversed AD-923's order: a failed End left "Meeting ended" in the chat); Start
// does NOT append; and the HXI no-emoji guard on the composed marker body.
// GroupChatHeader.meetingWrites.bf1212.test.tsx covers the writes that fail.
>>>>>>> REPLACE
```

**TT-2.**

```
<<<<<<< SEARCH
  it('append fires BEFORE the meeting flag is cleared', async () => {
=======
  it('BF-1212: append fires AFTER the write that clears the meeting flag', async () => {
>>>>>>> REPLACE
```

**TT-3.**

```
<<<<<<< SEARCH
    await waitFor(() => expect(setMeetingActive).toHaveBeenCalled());
    expect(vi.mocked(appendMessage).mock.invocationCallOrder[0]).toBeLessThan(
=======
    await waitFor(() => expect(appendMessage).toHaveBeenCalled());
    expect(vi.mocked(appendMessage).mock.invocationCallOrder[0]).toBeGreaterThan(
>>>>>>> REPLACE
```

### The new file (TA)

**Why a new file.** The four `GroupChatHeader*.test.tsx` files replace TH with a module double, each with its own list of functions. The new cases need the real TH over real answers, and a ledger of the requests.

**Its two doubles.** `fetch`, and a recording `onCallStarted`. The second stands for PC's `claimStartedCall` (PC:1215-1220). It leaves out the checks of the mount and of the open thread, and it takes no call. Every case that passes it asserts what it recorded: one call in S-2, none in the others. H-1 does not pass it. On the base an End does not call it either (GH:130), so these assertions hold there too.

```tsx
/** BF-1212 (#2034 F501): the group's call button says what the vessel did not confirm, and "Meeting ended" follows a confirmed End.
 * H-1 is the case of #2034 F95. The header, the stores and the thread requests are real. There are two doubles. `fetch`
 * (`ad1378Routes`) answers with the bodies of the vessel's `to_dict`. A recording `onCallStarted` stands for `claimStartedCall` of
 * `ProfileChatTab`, without its checks of the mount and of the open thread, and takes no call.
 * `uninstallRoutes` fails a case that asked for an unlisted request. */
import { act, cleanup, fireEvent, render, screen, type RenderResult } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import {
  installRoutes, uninstallRoutes, type InstalledRoutes, type RecordedCall, type RouteHandler, type RouteSpec,
} from '../../../__tests__/helpers/ad1378Routes';
import { applyCallLiveNotice } from '../../../store/callLiveSync';
import type { Agent } from '../../../store/types';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import { GroupChatHeader } from '../GroupChatHeader';

const T = 'bf1212-room';
const PATCH = `PATCH /api/threads/${T}`;
const POST = `POST /api/threads/${T}/messages`;
const START_NOTE = 'The vessel did not confirm the call. Press Start call to try again.';
const END_NOTE = 'The vessel did not confirm the end of the call. Press End call to try again.';

/** The requests, as `ledger()` gives them. */
const START = ['PATCH', { meeting_active: true }];
const END = ['PATCH', { meeting_active: false }];
const LINE = ['POST', {
  author_id: 'system', role: 'system', body: 'Meeting ended — 2 participants: Vex, Bones.',
  metadata: { meeting_end: true, participant_count: 2 },
}];

type Failure = '503' | 'null' | 'no answer' | 'unchanged';

function mkAgent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
  } as Agent;
}

/** `ChatThread.to_dict` (`src/probos/threads/__init__.py:180-196`): an End takes both call keys out. */
function room(live: boolean): AD791aChatThreadView {
  return {
    id: T, title: 'New group chat', participants: ['captain', 'a1', 'a2'], project_id: null, task_id: null,
    pinned: false, archived: false, personality_override: null, workspace_root: null,
    created_at: 1798761600, last_active_at: 1798761600, preprompt: null, model: null,
    metadata: live ? { meeting_active: true, meeting_started_after: 4 } : {},
  };
}

const REFUSED: RouteSpec = { status: 503, body: { detail: 'Chat thread store not available' } };
const confirmed = (call: RecordedCall): RouteSpec => ({ body: room((call.body as { meeting_active: boolean }).meeting_active) });
/** `ChatThreadMessage.to_dict` (`:209-218`). */
const appended = (call: RecordedCall): RouteSpec => ({
  body: { id: 'bf1212-line', thread_id: T, created_at: 1798761601, ...(call.body as Record<string, unknown>) },
});
/** A write that changes nothing. By reading, the vessel's own answer always carries the flag it was sent, unless another press falls between. */
function failing(failure: Failure, live: boolean): RouteHandler {
  const answers: Record<Failure, RouteHandler> = {
    '503': REFUSED,
    null: { body: null },
    'no answer': () => Promise.reject(new TypeError('Failed to fetch')),
    unchanged: { body: room(live) },
  };
  return answers[failure];
}

let routes: InstalledRoutes;
/** Each call of `onCallStarted`: the thread, and whether the store showed the call live at that moment. */
let started: Array<[string, boolean]>;

const shownLive = (): boolean => Boolean(useStore.getState().chatThreads.get(T)?.metadata?.meeting_active);
const ledger = (): unknown[] => routes.calls.map((call) => [call.method, call.body]);
const toggle = (): HTMLElement => screen.getByTestId('meeting-toggle');

function seed(rooms: AD791aChatThreadView[]): void {
  useStore.setState({
    agents: new Map([['a1', mkAgent('a1', 'Vex')], ['a2', mkAgent('a2', 'Bones')], ['a3', mkAgent('a3', 'Rix')]]),
    chatThreads: new Map(rooms.map((thread) => [thread.id, thread])),
  });
}

function open(live: boolean): RenderResult {
  seed([room(live)]);
  const view = render(<GroupChatHeader threadId={T} onCallStarted={(id) => { started.push([id, shownLive()]); }} />);
  expectButton(live);
  expectNoNote();
  return view;
}

/** Long enough for an answer and for the request that follows it: E-2 and C-1 see their line after one pass. */
async function pass(): Promise<void> {
  await act(async () => {
    for (let turn = 0; turn < 10; turn += 1) await new Promise((resolve) => { setTimeout(resolve, 0); });
  });
}

async function press(): Promise<void> {
  toggle().focus();
  fireEvent.click(toggle());
  await pass();
}

/** The next write waits until `give`. */
function hold(answer: RouteSpec): { give: () => Promise<void> } {
  let release: () => void = () => {};
  const held = new Promise<RouteSpec>((resolve) => { release = () => { resolve(answer); }; });
  routes.route(PATCH, () => held);
  return { give: async () => { release(); await pass(); } };
}

function otherTabSays(live: boolean): void {
  act(() => { applyCallLiveNotice({ threadId: T, live }); });
  expectButton(live);
}

function expectButton(live: boolean): void {
  expect(toggle(), 'the button').toHaveAttribute('aria-label', live ? 'End call' : 'Start call');
}

/** The note stands last, after every control, and the button still has the focus. */
function expectNote(text: string): void {
  const note = screen.getByTestId('group-call-note');
  expect(note.textContent).toBe(text);
  expect(note).toHaveAttribute('role', 'alert');
  expect(screen.getByTestId('group-chat-header').lastElementChild).toBe(note);
  expect(toggle()).toHaveFocus();
}

function expectNoNote(): void {
  expect(screen.queryByTestId('group-call-note')).toBeNull();
}

beforeEach(() => {
  started = [];
  useStore.setState(useStore.getInitialState(), true);
  routes = installRoutes({ [PATCH]: confirmed, [POST]: appended });
});

afterEach(() => {
  cleanup();
  useStore.setState(useStore.getInitialState(), true);
  uninstallRoutes(routes);
});

describe('BF-1212: the call button of a group', () => {
  it.each(['503', 'null', 'no answer', 'unchanged'] as const)('E-1 [%s] an End that is not confirmed writes no line and says so', async (failure) => {
    routes.route(PATCH, failing(failure, true));
    open(true);
    await press();
    expect(routes.callsTo(PATCH), 'premise: one End was sent').toHaveLength(1);

    expect(ledger(), 'no line in the chat').toEqual([END]);
    expectNote(END_NOTE);
    expectButton(true);
    expect(started).toEqual([]);
  });

  it.each([['kept', appended], ['refused', REFUSED]] as const)('E-2 [line %s] a confirmed End is written first, then the line', async (_label, answer) => {
    routes.route(POST, answer);
    open(true);
    await press();

    expect(ledger()).toEqual([END, LINE]);
    expectButton(false);
    expectNoNote();
    expect(started).toEqual([]);
  });

  it.each(['503', 'null', 'no answer', 'unchanged'] as const)('S-1 [%s] a Start that is not confirmed says so', async (failure) => {
    routes.route(PATCH, failing(failure, false));
    open(false);
    await press();
    expect(ledger(), 'premise: one Start was sent').toEqual([START]);

    expectNote(START_NOTE);
    expectButton(false);
    expect(started).toEqual([]);
  });

  it('S-2 a confirmed Start runs as before', async () => {
    open(false);
    await press();

    expect(ledger()).toEqual([START]);
    expect(started, 'told once, before the store shows the call').toEqual([[T, false]]);
    expectButton(true);
    expectNoNote();
  });

  it('C-1 the note goes at the next press and comes back if that one fails too; the line follows the confirmed End', async () => {
    routes.route(PATCH, REFUSED);
    open(true);
    await press();
    expectNote(END_NOTE);

    const second = hold(REFUSED);
    try {
      await press();
      expect(routes.callsTo(PATCH), 'premise: the second End is waiting').toHaveLength(2);
      expectNoNote();
      expect(toggle()).toBeEnabled();
    } finally {
      await second.give();
    }
    expectNote(END_NOTE);

    routes.route(PATCH, confirmed);
    await press();
    expectNoNote();
    expectButton(false);
    expect(ledger()).toEqual([END, END, END, LINE]);
    expect(started).toEqual([]);
  });

  it.each([['End', true], ['Start', false]] as const)('L-1 [%s] the note goes when another tab does it, and stays away when that is undone', async (_label, live) => {
    routes.route(PATCH, REFUSED);
    open(live);
    await press();
    expectNote(live ? END_NOTE : START_NOTE);

    otherTabSays(!live);
    expectNoNote();

    otherTabSays(live);
    expectNoNote();
    expect(ledger()).toEqual([live ? END : START]);
    expect(started).toEqual([]);
  });

  it.each([['End', true], ['Start', false]] as const)('L-2 [%s] says nothing when another tab has done it by the time the write fails', async (_label, live) => {
    open(live);
    const waiting = hold(REFUSED);
    try {
      await press();
      expect(routes.callsTo(PATCH), 'premise: the write is waiting').toHaveLength(1);
      otherTabSays(!live);
    } finally {
      await waiting.give();
    }
    expect(ledger()).toEqual([live ? END : START]);
    expectNoNote();
    expectButton(!live);
    expect(started).toEqual([]);
  });

  it.each([['End', true], ['Start', false]] as const)('L-3 [%s] says so when the answer still carries the old state, although another tab had done it', async (_label, live) => {
    open(live);
    const waiting = hold({ body: room(live) });
    try {
      await press();
      expect(routes.callsTo(PATCH), 'premise: the write is waiting').toHaveLength(1);
      otherTabSays(!live);
    } finally {
      await waiting.give();
    }
    expect(ledger()).toEqual([live ? END : START]);
    expectNote(live ? END_NOTE : START_NOTE);
    expectButton(live);
    expect(started).toEqual([]);
  });

  it('U-1 an End that is confirmed after the header has gone still writes the line in its own chat', async () => {
    const view = open(true);
    const waiting = hold({ body: room(false) });
    try {
      await press();
      expect(routes.callsTo(PATCH), 'premise: the End is waiting').toHaveLength(1);
      view.unmount();
    } finally {
      await waiting.give();
    }
    expect(ledger()).toEqual([END, LINE]);
    expect(shownLive()).toBe(false);
    expect(started).toEqual([]);
  });

  it('H-1 (F95) the header of a chat that arrives later works, and its picker gives the focus back', () => {
    seed([]);
    render(<GroupChatHeader threadId={T} />);
    expect(screen.queryByTestId('group-chat-header'), 'premise: the store does not hold the chat').toBeNull();

    act(() => { useStore.getState().setChatThread(room(false)); });
    fireEvent.click(screen.getByTestId('add-participant-button'));
    const filter = screen.getByTestId('add-participant-filter');
    expect(filter, 'premise: the picker took the focus').toHaveFocus();

    fireEvent.keyDown(filter, { key: 'Escape' });
    expect(screen.queryByTestId('add-participant-popover')).toBeNull();
    expect(screen.getByTestId('add-participant-button')).toHaveFocus();
    expect(ledger()).toEqual([]);
  });
});
```

| Case | On the base: the first failing assertion |
|---|---|
| E-1 (four runs) | `no line in the chat`: the ledger starts with the line |
| E-2 (two runs), U-1 | the ledger: the line comes before the End |
| S-1 (four runs), C-1, L-1 (two runs), L-3 [Start] | the first `expectNote`: no `group-call-note` |
| L-2 [End], L-3 [End] | the ledger: it starts with the line |
| S-2, L-2 [Start], H-1 | none: they pass, and guard today's behaviour |
| TT, the reversed case | `toBeGreaterThan`: the append came first |

- **Held answers.** C-1, L-2, L-3 and U-1 hold one in each run. Each gives it in a `finally` that also runs when an assertion throws.
- **Timers.** GH and the two requests start none, and neither request has a deadline. The only timers are the zero-delay ones of `pass`.
- **Focus.** jsdom does not move the focus on a click, so `press` sets it. The focus line in `expectNote` guards the re-render only.

**No browser row.** An item that takes a whole line of a wrapping row stands alone on that line by the rule of the layout, so the controls keep their lines. Its longest word has seven characters, and the button that the note names opens no popup. Four browser specs name the header or the button, and their helper names the header in a comment (`rg -n "group-chat-header|meeting-toggle|GroupChatHeader" ui/e2e`: 11 lines in 5 files):

| Spec | What it does with them |
|---|---|
| `audio-output-control.spec.ts:148-150` | presses Start; its stub confirms it (`:57-63`) |
| `meeting-avatars.spec.ts:46-49` | presses Start; the shared stub confirms it (`_helpers.ts:437-448`) |
| `group-chat-open.spec.ts:26-29`, `add-people.spec.ts:37-39` | read the header and press no call button |
| `_helpers.ts:506` | a comment |

None ends a group call, so the note shows in none of them. They need no run of their own here.

## 5. Enumeration

**The class:** a request of GH whose failure the page does not show. **Search:** `await ` in GH.

| Request | Verdict |
|---|---|
| `setMeetingActive` (GH:128) | the defect, repaired here |
| `appendMessage` (GH:121) | its order is repaired here; its own failure stays silent (section 9) |
| `patchThread`, `addParticipant`, `removeParticipant` (GH:91, 96, 102) | silent too: section 9 |

**Other callers.** Outside tests, `setMeetingActive` has two more, both in PC (`:1570`, repaired by BF-1200; `:1592`, BF-1213). `appendMessage` has none.

**Test files that import GH** (`rg -n "GroupChatHeader'" ui/src`, the import lines): six on the base.

- In `ui/src/components/profile/__tests__/`: the four `GroupChatHeader*.test.tsx` and `innerLayers.focusReturn.ad1308s3a.test.tsx`.
- `ui/src/components/chats/__tests__/NewChatModal.presenter.ad1308s3b.test.tsx` (import at `:41`). It mounts GH beside `ChatsPanel` (`:302`), opens the conversion modal and presses no call button.

Of the tests that render GH through PC, a search for `getByTestId('meeting-toggle')` finds one that presses its button: `ProfileChatTab.bf1027.test.tsx:708`, a confirmed Start.

## 6. Mutation table

18 rows, all in GH. Each `old` occurs once in the final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | GH | `const updated = await setMeetingActive(threadId, wanted);` | `if (!wanted) await appendMessage(threadId, { author_id: 'system', role: 'system', body: 'Meeting ended' }); const updated = await setMeetingActive(threadId, wanted);` | E-1 [503], E-2 [line kept] |
| 2 | GH | `if (!confirmed) {` | `if (!updated) {` | E-1 [unchanged], S-1 [unchanged] |
| 3 | GH | `setUnconfirmed(wanted ? 'start' : 'end');` | `setUnconfirmed(wanted ? 'start' : null);` | E-1 [503], C-1 |
| 4 | GH | `setUnconfirmed(wanted ? 'start' : 'end');` | `setUnconfirmed(wanted ? null : 'end');` | S-1 [503], L-1 [Start] |
| 5 | GH | `setUnconfirmed(null); // BF-1212: a new press` | `// kept` | C-1 |
| 6 | GH | `useEffect(() => { setUnconfirmed((note) => ((note === 'start') === meetingActive ? null : note)); }, [meetingActive]);` | `// not cleared` | L-1 [End], L-1 [Start] |
| 7 | GH | `if (live !== wanted) setUnconfirmed(wanted ? 'start' : 'end');` | `setUnconfirmed(wanted ? 'start' : 'end');` | L-2 [End], L-2 [Start] |
| 8 | GH | `return; // no marker without a confirmed End` | `if (live !== wanted) return;` | L-2 [End] |
| 9 | GH | `return; // no marker without a confirmed End` | `// no return` | E-1 [503], L-2 [End] |
| 10 | GH | `if (wanted) return;` | `void 0;` | S-2 |
| 11 | GH | `if (confirmed && wanted) onCallStarted?.(threadId);` | `if (wanted) onCallStarted?.(threadId);` | S-1 [503] |
| 12 | GH | `if (confirmed && wanted) onCallStarted?.(threadId);` | `// not told` | S-2 |
| 13 | GH | `role="alert" data-testid="group-call-note"` | `data-testid="group-call-note"` | E-1 [503], S-1 [503] |
| 14 | GH | `useFocusReturnOnClose(pickerOpen, () => addRef.current);` | `if (thread) useFocusReturnOnClose(pickerOpen, () => addRef.current);` | H-1 |
| 15 | GH | `useFocusReturnOnClose(convertOpen, () => addRef.current);` | `if (thread) useFocusReturnOnClose(convertOpen, () => addRef.current);` | H-1 |
| 16 | GH | `useEffect(() => { setUnconfirmed((note) => ((note === 'start') === meetingActive ? null : note)); }, [meetingActive]);` | `if (thread) useEffect(() => { setUnconfirmed((note) => ((note === 'start') === meetingActive ? null : note)); }, [meetingActive]);` | H-1 |
| 17 | GH | `useEffect(() => { setUnconfirmed((note) => ((note === 'start') === meetingActive ? null : note)); }, [meetingActive]);` | `useEffect(() => { setUnconfirmed(null); }, [meetingActive]);` | L-3 [End], L-3 [Start] |
| 18 | GH | `if (confirmed && wanted) onCallStarted?.(threadId);` | `if (confirmed) onCallStarted?.(threadId);` | E-2 [line kept], E-2 [line refused], C-1, U-1 |

- **Row 8** posts the line when the store already shows the meeting ended, although this End failed.
- **Rows 14 to 16** do what a hook below `if (!thread) return null;` does: the second render has more hooks than the first, and React throws.
- **Row 17** clears the note at every change of the flag, so the answer that puts the flag back loses its own note.
- **Row 18** tells PC of a confirmed End as if a call had started. It calls the recorder once for each confirmed press, and it adds no request and no state write.
- **Bounded.** No row changes the dependencies of an effect, and none adds a state write to an effect or to a render. Row 17 changes what the effect writes: it still runs only at the mount and when the flag changes, and its write does not change the flag. A request starts only at a press. So none can loop.
- The note's style is not asserted, because jsdom has no layout.

The campaign runs once, on the reviewed tree. Its baseline, and every row, is TA and TT (24 runs). Record the base tree and the sha256 of GH, TA and TT.

## 7. Milestones

One Builder delegation, about 7 tool calls; stop and report at 13. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in GH, TT, TH or the route helper since the tree in the header goes to the Architect.
2. **Applies all blocks** in a scratch tree, records the sha256 of GH, TT and TA, and runs `npx tsc -b` and the two tables below. A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of TT (4 expected), of Run B and of the whole suite.
4. **Compares the two sentences** of section 0 with BF-1213's prompt.

| Run | Files |
|---|---|
| A (2) | TA, TT |
| B (6) | in `ui/src/components/profile/__tests__/`: `GroupChatHeader.test` (9), `GroupChatHeader.meeting` (11), `GroupChatHeader.a11y` (6), `innerLayers.focusReturn.ad1308s3a` (15), `ProfileChatTab.bf1027` (23); and `ui/src/components/chats/__tests__/NewChatModal.presenter.ad1308s3b.test.tsx` (9) |

Run B is 73 runs, predicted: the `it` declarations of each file, with each row of an `it.each` as one.

Each run is guarded: one worker, the lane's memory cap and time limit. Count the `not wrapped in act` lines of each file of both runs, on the base and on the candidate. TA is expected to read 0. More than 0 there, or a rise in any other file, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA and TT-1 to TT-3 on the base; Run A | 24 run, 18 fail and 6 pass, each fail at the assertion of section 4, no hang |
| M2 | GH-1 to GH-6; Runs A and B | A 24 passed; B as on the base (73 predicted), 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 18 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The requests, their bodies, and what TH returns.
- The line's text, role, author and metadata.
- A confirmed Start, and the order of `onCallStarted` and the store.
- The title, the participant strip, the chat toggle and the add control.
- The 1:1 call bar, its Start and its End, and the vessel.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F501 and F95 on #2034. F95 is a test gap whose owner is "the next slice that edits `GroupChatHeader.tsx`". H-1 is its case.

**Amendment of F502** (dump: `F502` on 2 lines, the row at 3865 and a mention at 3474). Add the group's half:

- The group's call button (GH:128 on the base) passes no deadline either. It is not disabled, so he can press again, and each press sends its own write. While a request hangs, nothing shows. Two confirmed Ends post two "Meeting ended" lines.
- Search terms to add: `handleToggleMeeting`, `meeting-toggle`.

**New rows for #2034.** Both are pre-existing and by reading. Owner: the HXI lane.

1. **Renaming a chat, or adding or removing a crew member in its header, says nothing when the write fails** (P3, ordinary reach: the vessel refuses the write or the request fails; size: small).
   - GH:82-104: each handler does nothing on `null`. The title goes back to the old one, the picker closes without a new member, and a removed member stays.
   - Searched in the dump without case: `addParticipant`, `removeParticipant`, `add-participant-button`, `Rename room`, `commitTitle`: 0 each. `patchThread`: 3 lines (382, 406, 407), about an answer that lacks the thread's fields.
2. **A "Meeting ended" line whose own post fails is lost without a word** (P4, ordinary reach: the End is confirmed and the next request fails; size: small).
   - The meeting has ended and the button shows it. Only the chat's record lacks the line.
   - Searched in the dump without case: `end-of-meeting`, `meeting_end`, `participant_count`: 0 each. `meeting-end marker`: 1 line (1557), about the token header. `DECISIONS.md:1148` names it as not covered.

**For the main lane (vessel):** nothing.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. For every row of the table in section 2, the header does what the row says, on the base and on the candidate.
2. The line is posted only after an answer to this End that has a string `id` and no live flag.
3. A press that is not confirmed shows its note, unless the answer is `null` and the store shows the state he asked for by then. An answer that carries the old flag shows the note, also when another tab's notice had moved the flag.
4. The note goes at the next press and when the call reaches the state that the press asked for, and does not come back by itself. No order of two presses leaves a note that contradicts the button.
5. A confirmed Start does what it did before, in the same order. No other press calls `onCallStarted`, and every run of TA that passes the recorder asserts what it recorded.
6. The 17 red runs of TA and the reversed case of TT fail on the base at the named assertion. No run makes a request that is not listed, and none leaves a held answer behind.
7. The files compile under `strict`, and each `old` of section 6 occurs once in the final file.
8. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1212, claimed on #2173 (`8278480317`). The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1212 -- The group's call button says when the vessel did not confirm it, and "Meeting ended" follows a confirmed end (<date>, #2034 F501)
- **The rule.** The vessel's answer to a press decides. A press that it does not confirm shows an alert under the header's controls. The "Meeting ended" line is posted only after an End that the vessel confirmed.
- **It reverses AD-923's Decision C.** AD-923 posted the line before the write, so that a failed post could not block the End. A failed End then left "Meeting ended" in the chat of a running meeting. The End still does not wait for the post.
- **When it says nothing.** If the write fails and the page already shows the state he asked for, as after another tab's End, there is no note and this tab posts no line. An answer that still carries the old state does show the note.
- **When the note goes.** At the next press, or when the call reaches the state that the press asked for, whoever caused it.
- **The words.** They name the button as it is then, "Start call" or "End call". The end of a 1:1 call uses the same sentence.
- **What it does not cover.** A line whose own post fails is lost without a word. An End whose answer is lost has no line until an End is confirmed. Two confirmed Ends post two lines. A request that never ends shows nothing. Renaming the chat, and adding or removing crew members in the header, still say nothing when their write fails.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the lane's entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1212 (<date>), #2034 -- The group's call button says when the vessel did not confirm it, and "Meeting ended" follows a confirmed end.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: the two new rows and the amendment of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0. Neither heading holds a status word of its parser (`:137-143`).
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: a group call that did not start or end says so`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1212: the group's call button says when the vessel did not confirm it, and "Meeting ended" follows a confirmed end (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1212 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In a group chat, the call button said nothing when the vessel did not confirm a start or an end. After a failed end, the chat still said "Meeting ended".
  - Now a line under the header's controls says that the vessel did not confirm it and which button to press. It goes at the next press, or when the call reaches the state he asked for.
  - "Meeting ended" is written only after the vessel has confirmed the end.
  - What it does not do: the line gives no cause, and it goes when he changes the chat. A request that never gets an answer shows nothing. If writing "Meeting ended" itself fails, nothing says so.
  - Tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite with this change alone on the read tree, predicted: **632** files, **7,875** passed, 1 skipped (the measured base: 631 files, 7,855 passed). On any other base, add 1 file and 20 passed. The orchestrator measures the base again on the batch tree.

**The Captain:** no live check. The case needs a vessel that refuses or loses the write.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 18 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. The two sentences equal BF-1213's.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: BF-1200's words, colour and clearing rule, and its check of the store before it shows a note. **External.** None searched: this is our own request and its answer.

**Blind spots that the row does not name**

- A test pinned the wrong order (TT:92-111).
- Another tab can end the call before the failed answer arrives (L-2).
- After such a notice, the answer can still carry the old flag, and its own change of the flag must not clear the note (L-3).
- The early return of the header makes the place of a new hook matter (H-1).
- An answer can arrive after he has changed the chat (U-1).

## 15. Verified Against Codebase (2027-01-01, tree `003475975`)

| Claim | Line |
|---|---|
| the hooks, the early return, the crew, the flag | GH:37-47; 51; 56-59; 63 |
| the handler, the row, the button, the add control | GH:106-132; 135-147; 263-284; 323-354 |
| the only mount, its key; `onCallStarted` takes the call for this tab | PC:2868; 1215-1220 |
| BF-1200's note and its clearing | PC:2822-2829; 1497 |
| the write, what gives `null`, the notice to other tabs | TH:574-590; 673-689 |
| the append never rejects | TH:764-775 |
| another tab's notice changes the flag of a thread that this tab holds | `ui/src/store/callLiveSync.ts:11-21` |
| the 1:1 buttons | `CallMenu.tsx:86-108, 112-134` |
| the vessel's flag, its answer, the append | `src/probos/threads/__init__.py:488-544`; `src/probos/routers/threads.py:382-386, 457-603` |
| the event of a new message | `src/probos/runtime.py:1499-1533` |
| AD-923's order | `DECISIONS.md:8916` |
| the metadata's type | `ui/src/store/useStore.ts:512` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| nothing on the vessel reads the line's metadata | `rg -n 'meeting_end\b\|meeting_active' src/probos` (`\|` stands for the bar) | 15 lines, all `meeting_active`: `threads/__init__.py` 6, `routers/threads.py` 5, `routers/crew.py` 2, `cognitive/live_call.py` 2 |
| no other place builds or reads the line | `meeting_end\b\|Meeting ended` over the `.ts`, `.tsx` and `.css` files of `ui` | GH:119, 120, 125; TT:85; `threadApi.appendMessage.test.ts` (fixtures) |
| GH is mounted once | `from './GroupChatHeader'` over `ui/src` | PC:84 |
| the new names are free | `group-call-note`, `did not confirm the end` over `ui` | 0; 0 |
| the number is not used | `BF-1212\|BF-1213\|bf1212` over the tree; `git log --all --grep` for each number | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser.

## Build notes

Built on 2027-01-01 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f227` on the branch `fix/bf-1212-the-groups-call-button-says-when-the-vessel-did-not-confirm-it-and-meeting-ended-follows-a-confirmed-end-20270101`, cut from `1b96902d80ca4973815372260250ed6360a296ae` (`1b96902d8`: batch 14's head when this contract was committed; its `ui` tree is `475844b7cc86e4200344dc5fef8d83300fc7e302`, the tree that batch 14's pull request #2369 carried into `origin/main` as the merge `051e2eae731e6ba8bfc387bdfd3fec5b6f053701`), and merged, with the batch's other two slices (BF-1211, BF-1212 and BF-1213 are its three), into the batch branch `fix/bf-1211-bf-1212-bf-1213-the-hxi-batch-15-20270101`, cut from `051e2eae731e6ba8bfc387bdfd3fec5b6f053701` (`origin/main` after my pull request #2369, batch 14, merged on 2027-01-01 at 14:34:18Z; its `ui` tree is `475844b7cc86e4200344dc5fef8d83300fc7e302`, the same as the slices' base, because the merge commit carries batch 14's head `1b96902d8`) by three merge commits (`76d336369` for BF-1211, `e9d343c9c` for BF-1212 and `79a5e1adf` for BF-1213; the batch's `ui` tree is `94ab162caa42830ff4288a648efa22d431a512b3`, which differs from `475844b7cc86` only by the 9 `ui/` paths of the three items; no merge conflict arose). The branch then took `origin/main` `9face592abba4494143e0fe1adebd77ea6799612` (the main lane's pull request #2370, merged on 2027-01-01 at 16:16:43Z; it changes 27 paths, none under `ui/`: 13 under `src/probos/`, 5 under `tests/`, `scripts/check_store_traces.py`, 2 build contracts, 4 under `docs/`, `PROGRESS.md` and `DECISIONS.md`) by a fourth merge, `0445d0b8341091c542d8a4ffac56e92d355a1b74` (16:22:08Z; tree `6d502515e2346265e21b8600e1c45a62709854d6`), before this batch's documents were added, so that no shared document conflicted; the branch's `ui` tree is still `94ab162caa42830ff4288a648efa22d431a512b3`. One change for #2034 (rows F501 and F95): **BF-1212**: the group's call button says when the vessel did not confirm it, and "Meeting ended" follows a confirmed end. UI and documents only; no new AD number, no vessel change. The number BF-1212 was claimed on #2173 (`8278480317`, 2027-01-01 10:00:41Z, which names the range BF-1211 to BF-1216), and the main lane confirmed the range (`8279204662` at 10:45:02Z). The orchestrator enumerated the BF numbers again on 2027-01-01 at 16:33Z, before the documents (`enum_bf_numbers.py <tree> --floor 1200`; the record is `bf-enum-b15-1633z.txt` in the lane's files, and `bf-enum-b15-1633z-commits.txt` and `bf-enum-b15-1633z-notes.txt` list the commits and the notes of #2173 that name these numbers): the git subjects of all refs and the prompt files of every work tree name BF-1211, BF-1212 and BF-1213 only for this batch's own changes (thirteen commits by their subjects: for BF-1211 the contract commit, three repairs of its contract, the code commit and the merge commit; for BF-1212 the contract commit, one repair, the code commit and the merge commit; for BF-1213 the contract commit, the code commit and the merge commit; and the three contracts; `bf-enum-b15-1633z-commits.txt` searches whole messages and lists a fourteenth, the merge of `origin/main` into this branch, whose body, not its subject, names the three), and the highest number in each of these two sources is BF-1213; no issue title names a number above BF-1158 and no row of the roadmap's Bug Tracker one above BF-927; and nine notes of #2173 name these numbers (six of this lane and three of the main lane: its confirmation `8279204662`, its START note `8283786566` and its MERGED note `8285348840`, which name them as this lane's), none giving one to another work item (the range BF-1211 to BF-1216 was claimed for the lane in `8278480317` and confirmed in `8279204662`; the highest number named on #2173 is BF-1217, in this lane's claim, with BF-1210 and BF-1217 and higher left to the main lane). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's records.

### What was built

- **The contract** `prompts/bf-1212-the-groups-call-button-says-when-the-vessel-did-not-confirm-it-and-meeting-ended-follows-a-confirmed-end.md`: drafted by `claude-architect` (Opus 5.6) on 2027-01-01 and revised by the Architect and the orchestrator on 2027-01-01, in two rounds of the contract review and one round of the code review, as its provenance line counts them (the code review had a second round, of the repair's delta, which found nothing to repair: the Review section gives both). Revision 1 (32 hunks) followed round 1 of the contract review (eight findings, two P2, two P3 and four P4, each held true by the orchestrator and against the tree by the Architect): the mutation table had no File column, which the campaign's runner needs (P2); the note that a reply sets was cleared by the effect of the same flag change, so that a note now clears only when the flag reaches the state that the press asked for (P2: the new case L-3 and the new row 17; the order of React's updates was settled in round 2 by reading the installed source); a sixth test file imports the header, so that Run B counts 73 (P3); "a body that is not a thread" became "not JSON or has no string `id`" (P3); and four P4 text findings (the test file's header names both doubles; two censuses recounted, 15 vessel lines and four browser specs; the layout text names the longest word and the conversion modal; "share no changed production or test file"). Revision 2 followed round 2 (two P4 text findings, repaired by the orchestrator: the vessel also answers 503 when its store is unavailable, and closing the conversion modal does not bring back a note that was cleared meanwhile), together with a third P4 text repair by the orchestrator, found with BF-1213's round 2 and not a round of this review: an answer that holds only an `id` is stored under the `id` that it carries. Revision 3 (15 hunks, in the new test file TA and in the text; the code of the header does not change) followed round 1 of the code review (one P3 finding, about TA, below): each run that passes the recording `onCallStarted` now asserts what it recorded, and row 18 of the mutation table is new. The contract was committed before the code, as `1cb623ef26d37c7616e96c5dee8a0bcfc870b02d` at 13:46:45Z, and revision 3 as `7af51773538f485adc7feaa5ec745ef5794dd2a8` at 14:25:52Z. The DECISIONS entry is the contract's own (its section 11); the orchestrator pastes it with the build's date. The roadmap gets no row.
- **BF-1212: the group's call button says when the vessel did not confirm it, and "Meeting ended" follows a confirmed end.** The call button in the header of a group chat (`ui/src/components/profile/GroupChatHeader.tsx`, GH) ran `handleToggleMeeting` (GH:114-132 on the base): an End posted the line "Meeting ended" first and wrote the thread's `meeting_active` afterwards (GH:121-128), and `setMeetingActive` (`ui/src/components/sidebar/threadApi.ts`, TH, read only) gives `null` for an answer that is not OK, for a request that fails and for a body that is not JSON or has no string `id` (TH:574-590, 673-689), on which GH showed nothing: after a failed End the chat said that a meeting had ended while it went on, and a Start that the vessel did not confirm said nothing either. Now the write comes first. A press is confirmed when the answer has a string `id` and its `meeting_active` is what the press asked for (a missing flag counts as not live). A confirmed Start calls `onCallStarted` and then updates the store, as before; a confirmed End updates the store and is then followed by the line (its text, role, author and metadata are the base's, and it names the crew that was in the room at the press); any other answer sets a note, an alert (`role="alert"`, `data-testid="group-call-note"`) that is the last child of the header and takes a whole line of the wrapping row (`flex: 0 0 100%`), so that no control moves: "The vessel did not confirm the end of the call. Press End call to try again." or "The vessel did not confirm the call. Press Start call to try again." (each names the button as it is then; the End sentence is BF-1213's text for the 1:1 chat). If the answer is `null` and the store shows, once it is handled, the state that the press asked for (as after another tab's notice), there is no note and this tab posts no line; an answer that still carries the old flag shows the note also then. The note is cleared at the next press, and by an effect when the flag reaches the state that the press asked for, whoever caused it (cleared, not hidden, so that it does not come back later; a change away from that state keeps it, so an answer that puts the old flag back keeps its own note). Until the answer the button keeps its name and stays enabled, as before; there is no busy state, which would keep the button locked while a request hangs (F502). The flag and the note's state and effect stand above the header's early return (`if (!thread) return null`), so that every render has the same hooks (H-1 is the case of F95). It reverses AD-923's Decision C: AD-923 posted the line before the write, so that a failed post could not block the End; the End still does not wait for the post. By the contract's reading nothing in `src/probos` reads the line's metadata, the page shows a new message from its own event whatever the call's state, and only messages of role `agent` are spoken, so the new order is safe. No request is added. Reach: ordinary, by reading (`ProfileChatTab.tsx`, PC, mounts the header for every chat that has a thread, and PC is the chat of the crew panel, of Compact and of Mobile; the button shows when at least two participants are crew members that the page knows; the vessel answers 503 without a thread store and 404 when the thread has gone, and the request can also fail); not measured in a browser. Limits, as the contract states them: a lost answer can hide an End that took effect (the note shows, and without a second press there is no line, where the base had one; by reading a second press is safe: an End on an ended call changes nothing, and a Start on a running call keeps its start); if the page goes between the confirmed End and the post, the line is missing (on the base, a page that went between the post and the write left a false line); two confirmed Ends post two lines, as today; a Start that he presses at once after an End can stand before the line; the note goes with the header, when he changes the chat or leaves it, and a failure that arrives after that is told nowhere; a request that never ends shows nothing (F502, below); if fewer than two crew members are left, the button goes and the note stays until the call reaches the state he asked for or the header goes; an answer that holds only an `id` counts as a thread without the flag, whatever that `id` is (an End is confirmed and its line is posted, a Start is not confirmed), and the header stores it as on the base, under the `id` that it carries (when that is the requested thread's, the thread then lacks its other fields; when it is another thread's, that thread is replaced and the requested one stays as it was); by reading the vessel does not send such an answer for this write, and rejecting an incomplete thread is F99's; a line whose own post fails is lost without a word (the meeting has ended by then, and the button shows it); and whether a screen reader speaks the note was not measured. Layout, by reading and not measured in a browser: the note has the header's width less 24 px, its longest word (`confirm`) is seven characters, and by estimate it takes one or two lines in a 480 px window and two in a 390 px one; the add picker can cover it while the picker is open, and the conversion modal (a child of the header that takes no place in its row, opened only from the Captain's 1:1 home chat, which ordinarily has one crew member and so no call button) covers the whole chat tab, the note included.
- **The files.** Production (1): `GroupChatHeader.tsx` (GH, 365 to 396 lines, +56 and -25: GH-1 to GH-6, six edits). Tests: 1 new file, `ui/src/components/profile/__tests__/GroupChatHeader.meetingWrites.bf1212.test.tsx` (TA, 292 lines: 10 declarations and 20 runs, in one describe: E-1 (four runs), E-2 (two), S-1 (four), S-2, C-1, L-1 (two), L-2 (two), L-3 (two), U-1 and H-1; the header, the stores and the thread requests are real, and the two doubles are `fetch`, through the existing route helper `ui/src/__tests__/helpers/ad1378Routes.ts`, and a recording `onCallStarted`), and 1 existing file changed, `ui/src/components/profile/__tests__/GroupChatHeader.transcript.test.tsx` (TT, 147 to 149 lines, +6 and -4: TT-1 to TT-3, the header comment, the name of the one case that pinned AD-923's order (the append before the write), and its wait and its assertion, now `toBeGreaterThan`; 4 cases in the file, none added or retired). Three paths in all, 354 insertions and 29 deletions (the slice commit, `51f41652d8a6fbe1f6a21db1ba57c6491ab09af6`).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief (agent `b1796434`; its brief is `builder-apply-brief.md` in the lane's files): it applied the blocks of revision 2 by hash (TT-1 to TT-3, the new file TA and GH-1 to GH-6), and the orchestrator compared the staged files with that revision's oracle by sha256 before round 1 of the code review and found them equal. After that round the orchestrator placed the repaired TA (the block checker's emitted file of revision 3) in the tree with the lane's tool and compared its hash; the repair changed TA only (+6 -0: the six `expect(started).toEqual([])` lines). The orchestrator compared the hashes of the three files with the oracle's `final` of revision 3 itself, on the work tree and again at the pre-commit check: GH `4DCB3C1768E52EB11ACEE371DD187D73C8DA601A9523E1FE07250691B944CAA9` (the base's is `FEF22385E45EA8195CAFD21346421AAF653BBADC25E65AE13A4B1BC9B86387E6`), TA `06C110F18A0EEB7A98EBB7EE83DBB62420E277692A0433E2291ACA54CEA93392` (new; revision 2's was `320C14BDEB30CF00631E1EF8A934D5461AE2236346667B31D3790A4769A17C10`) and TT `EB10736DE409C4068EB19C7C6B4524B33A8E82ABE8035529F183908591D59B6E` (the base's is `41CB03198AF46B4958235FA5023CDD193CCF8E0AB3469F7C6B732045DAF4E358`); these are the hashes of the CRLF work-tree files, and the base values are those of the files in `D:\ProbOS-worktrees\speech-hxi-red15`. The contract's anchors were read at `003475975abb94fa543f584d6a7762ee4511a016` (batch 13's gated head, whose `ui` tree is `da53dc918bcaae0d923baa7fe4a3358e42a4188e`): the base blobs of GH and TT on this branch equal the two that the contract's header names (`d9f822145aba00e2a6ec9c2a86c5b9e51c397562` and `571b1c88a65d188274fa4b8728e0a88c8ac03749`), and the block checker read the repaired contract CLEAN on this branch's `ui` tree (6 production blocks, 4 test blocks, 1 tracker block, 10 SEARCH/REPLACE pairs, 1 new file, 18 mutation rows). The index tree at the pre-commit check was ced26376e00981d584735ca671850b74674cf906, and `git diff --cached --check` was clean.
- **Not changed,** as the contract's section 8 lists: the requests, their bodies and what TH returns; the line's text, role, author and metadata; a confirmed Start, and the order of `onCallStarted` and the store; the title, the participant strip, the chat toggle and the add control; and the 1:1 call bar, its Start and its End, and the vessel.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue #2173 read before each step). Run definitions: **A** = TA and TT (24 runs: the 20 of the new file and the 4 of the transcript file, one of them reversed); **B** = the six files of the contract's section 7 (in `ui/src/components/profile/__tests__/`: `GroupChatHeader.test.tsx`, `GroupChatHeader.meeting.test.tsx`, `GroupChatHeader.a11y.test.tsx`, `innerLayers.focusReturn.ad1308s3a.test.tsx` and `ProfileChatTab.bf1027.test.tsx`; and `ui/src/components/chats/__tests__/NewChatModal.presenter.ad1308s3b.test.tsx`; 73 runs). **The base** is `D:\ProbOS-worktrees\speech-hxi-red15` (a clean work tree at `1b96902d8`, whose `ui` tree equals this branch's base; the candidate's test files were copied into it for the red table, TT over its tracked file and TA as a new file, and the tree was restored afterwards: it reads clean); the candidate's runs are in the work tree `D:\ProbOS-worktrees\speech-hxi-f227`. The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record) and, for `npx tsc -b`, the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1212` of the lane's files; the raw logs, which name the cases, are in `C:\Users\seang\AppData\Local\Temp\hxi-capped\`). **The figures below are from runs on the repaired candidate** (the contract's revision 3): GH, TA and TT equal the oracle's `final` by sha256, TA being `06C110F18A0EEB7A98EBB7EE83DBB62420E277692A0433E2291ACA54CEA93392`. Each run of the figures was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (14:36:05Z) | exit 0 (23.7 s, peak 1,551 MB) |
| The red table (TA and TT over the base's code, 14:38:03Z) | **A: 24 runs, 18 failed and 6 passed**, exit 1 (8.7 s, peak 434 MB), not killed by the cap, with no `stderr \|` header and no `not wrapped in act` line; TA 17 failed and 3 passed, TT 1 failed and 3 passed. The nine runs of TA that the contract's section 4 names at the ledger (E-1, four runs; E-2, two; L-2 [End]; L-3 [End]; U-1) fail at a ledger assertion, the first recorded request being the POST of the line (E-1 with the message `no line in the chat`); the eight that look for the note (S-1, four runs; C-1; L-1, two; L-3 [Start]) fail at the first `expectNote` with `Unable to find an element by: [data-testid="group-call-note"]`; S-2, L-2 [Start] and H-1, the three controls, pass on the base. In TT the reversed case fails at `toBeGreaterThan` (`expected 3 to be greater than 4`), and its other three cases pass |
| Green on the candidate (14:38:24Z) | **A 24 passed** (TA 20 and TT 4), 0 `not wrapped in act` lines and no `stderr \|` header (9.1 s, peak 435 MB) |
| B on the base (14:40:37Z) | **73 passed** (6 files; 19.6 s, peak 464 MB), 3 `stderr \|` headers and 3 `not wrapped in act` lines, all in `NewChatModal.presenter.ad1308s3b.test.tsx` |
| B on the candidate (14:41:07Z) | **73 passed** (6 files; 19.6 s, peak 450 MB), each file's passed, failed and skipped counts equal to the base's (`GroupChatHeader.test` 9, `GroupChatHeader.meeting` 11, `GroupChatHeader.a11y` 6, `innerLayers.focusReturn` 15, `ProfileChatTab.bf1027` 23 and `NewChatModal.presenter` 9 passed; none failed or skipped), the same 3 headers and the same 3 act lines in the same file |

### Campaign of record

The mutation campaign is the 18 rows of the contract's section 6 (all in `GroupChatHeader.tsx`) over a baseline of 24 runs (TA and TT; every row runs both files), run through the guarded runner one process at a time on the slice's tree (the runner checks the files of its specification against the oracle's `final` when it starts, and the restored file after each row). The slice tree is `D:\ProbOS-worktrees\speech-hxi-f227` at the contract's commit `7af517735` (revision 3) with the candidate's three files staged; the runner's dry pass, with nothing run, read the 18 rows and found every `old` once in its file, every killer id in its cell with runs in the list of cases, and the hashes right; each row is a one-line `old` to `new` change of GH that the cases its cell names are to kill, and each row was preceded by a read of the coordination issue. **It ran once, as 19 runs (the baseline and 18 rows), the wrapper's processes starting from 16:08:19Z (the baseline) to 16:14:24Z (row 18) by the stamps in the names of their logs: the baseline passed 24 of 24, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap.** The record is `campaign-bf1212.json` in the lane's files (the runner's log is `campaign-run.log`). The last column names cases, and a case can stand for several failed runs (E-1 is a table of four, S-1 of four, and E-2, L-1, L-2 and L-3 of two each); "TT's reversed case" is the case of the transcript test that this change reverses (`BF-1212: append fires AFTER the write that clears the meeting flag`). Row 1 is the base's order, the line first and then the write: E-1 and E-2 [line kept] (it fails C-1, L-1, L-2, L-3, U-1 and TT's reversed case too); row 2 decides from the answer (`if (!updated)`): E-1 [unchanged] and S-1 [unchanged]; row 3 sets no note for an End: E-1 [503] and C-1; row 4 sets no note for a Start: S-1 [503] and L-1 [Start]; row 5 keeps the note at the next press: C-1; row 6 never clears a note when the flag moves: L-1; row 7 sets a note even when the store already shows the state that the press asked for: L-2; row 8 lets the press post its line when the call is already in the state asked for: L-2 [End]; row 9 posts the line after an End that was not confirmed: E-1 [503] and L-2 [End]; row 10 lets a Start append the line (`if (wanted) return;` made a no-op): S-2 (and TT's case `Start does NOT append a marker`); row 11 tells `onCallStarted` of a Start that was not confirmed: S-1 [503]; row 12 never tells it: S-2; row 13 drops `role="alert"` from the note: E-1 [503] and S-1 [503]; rows 14 to 16 put a hook after the early return, one each for the picker's focus return, the conversion modal's focus return and the clearing effect: H-1; row 17 is the old unconditional clearing effect: L-3; row 18 tells `onCallStarted` of every confirmed press, an End included: E-2 [line kept], E-2 [line refused], C-1 and U-1.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA and TT 24 runs | none (baseline) | none | 24 passed (24) | none |
| 1 | `ui/src/components/profile/GroupChatHeader.tsx` | E-1 [503], E-2 [line kept] | 12 failed, 12 passed (24) | TT's reversed case, C-1, **E-1**, **E-2**, L-1, L-2, L-3, U-1 |
| 2 | `ui/src/components/profile/GroupChatHeader.tsx` | E-1 [unchanged], S-1 [unchanged] | 4 failed, 20 passed (24) | **E-1**, L-3, **S-1** |
| 3 | `ui/src/components/profile/GroupChatHeader.tsx` | E-1 [503], C-1 | 7 failed, 17 passed (24) | **C-1**, **E-1**, L-1, L-3 |
| 4 | `ui/src/components/profile/GroupChatHeader.tsx` | S-1 [503], L-1 [Start] | 6 failed, 18 passed (24) | **L-1**, L-3, **S-1** |
| 5 | `ui/src/components/profile/GroupChatHeader.tsx` | C-1 | 1 failed, 23 passed (24) | **C-1** |
| 6 | `ui/src/components/profile/GroupChatHeader.tsx` | L-1 [End], L-1 [Start] | 2 failed, 22 passed (24) | **L-1** |
| 7 | `ui/src/components/profile/GroupChatHeader.tsx` | L-2 [End], L-2 [Start] | 2 failed, 22 passed (24) | **L-2** |
| 8 | `ui/src/components/profile/GroupChatHeader.tsx` | L-2 [End] | 1 failed, 23 passed (24) | **L-2** |
| 9 | `ui/src/components/profile/GroupChatHeader.tsx` | E-1 [503], L-2 [End] | 8 failed, 16 passed (24) | C-1, **E-1**, L-1, **L-2**, L-3 |
| 10 | `ui/src/components/profile/GroupChatHeader.tsx` | S-2 | 2 failed, 22 passed (24) | **S-2**, TT's `Start does NOT append a marker` |
| 11 | `ui/src/components/profile/GroupChatHeader.tsx` | S-1 [503] | 7 failed, 17 passed (24) | L-1, L-2, L-3, **S-1** |
| 12 | `ui/src/components/profile/GroupChatHeader.tsx` | S-2 | 1 failed, 23 passed (24) | **S-2** |
| 13 | `ui/src/components/profile/GroupChatHeader.tsx` | E-1 [503], S-1 [503] | 13 failed, 11 passed (24) | C-1, **E-1**, L-1, L-3, **S-1** |
| 14 | `ui/src/components/profile/GroupChatHeader.tsx` | H-1 | 1 failed, 23 passed (24) | **H-1** |
| 15 | `ui/src/components/profile/GroupChatHeader.tsx` | H-1 | 1 failed, 23 passed (24) | **H-1** |
| 16 | `ui/src/components/profile/GroupChatHeader.tsx` | H-1 | 1 failed, 23 passed (24) | **H-1** |
| 17 | `ui/src/components/profile/GroupChatHeader.tsx` | L-3 [End], L-3 [Start] | 2 failed, 22 passed (24) | **L-3** |
| 18 | `ui/src/components/profile/GroupChatHeader.tsx` | E-2 [line kept], E-2 [line refused], C-1, U-1 | 4 failed, 20 passed (24) | **C-1**, **E-2**, **U-1** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53165286798`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), on the draft pull request #2371 (opened at 16:17:04Z only for this CI run, so that the whole suite does not occupy the shared host) whose head is the batch branch `fix/bf-1211-bf-1212-bf-1213-the-hxi-batch-15-20270101` at `0445d0b8341091c542d8a4ffac56e92d355a1b74` (its `ui` subtree is `94ab162caa42830ff4288a648efa22d431a512b3`; against `origin/main` `9face592abba4494143e0fe1adebd77ea6799612` and its `ui` subtree `475844b7cc86e4200344dc5fef8d83300fc7e302`, nine `ui/` paths differ, the production and test paths of the three items). The job ran on GitHub's merge ref of that head into `origin/main` (`8f80007799de777179a216b4927abf1ba2eddc71`, made at 16:22Z over `9face592a`; its tree `6d502515e2346265e21b8600e1c45a62709854d6` is the head's own). **`npm run test` read 632 test files passed and 7,916 tests passed with 1 skipped (7,917 in all) in 412.71 s (Vitest's `Start at` 16:23:24), and `npm run build` ran its type check and the Vite build to the end (`built in 33.19s`): the job's conclusion is success (16:22:35Z to 16:31:15Z).** The base is the previous batch's measured suite on the same base `ui` subtree (`475844b7cc86`, the CI run of pull request #2369 at its final head: 631 files, 7,870 passed and 1 skipped); this batch adds 46 runs (BF-1211 15 runs in an existing file, BF-1212 20 runs in one new file, and BF-1213 11 runs in an existing file) and one file, and 631 + 1 files and 7,870 + 46 passed are the measured 632 and 7,916. No test failed. The retained record is `ci-ui-tests-b15.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path.

**The page.** The contract states "No browser row": an item that takes a whole line of a wrapping row stands alone on that line by the rule of the layout, so the controls keep their lines; its longest word (`confirm`) has seven characters; and the button that the note names opens no popup. The layout is by reading, and the note's style is not asserted, because jsdom has no layout. The new cases were tested in jsdom only. Four browser specs name the header or the button (`ui/e2e/audio-output-control.spec.ts`, `meeting-avatars.spec.ts`, `group-chat-open.spec.ts` and `add-people.spec.ts`; 11 lines in 5 files with the helper `_helpers.ts`): two of them press Start, and the stubs that they use confirm it, and the other two press no call button; none ends a group call, so by the contract the note shows in none of them, and the contract gives them no run of their own. The Captain has no live check: the case needs a vessel that refuses or loses the write.

### Review

- **Contract:** two rounds and no third. Round 1 (eight findings, two P2, two P3 and four P4; NOT READY; size findings 0), each held true and adopted as revision 1 in 32 hunks (the first bullet above lists them). Round 2 (a delta review of revision 1: two P4 text findings; NOT READY on those two; size findings 0; it also read the installed React 19.2.4 and settled the order in which the note's effect and the handler's note update run): both findings verified and repaired by the orchestrator as revision 2, with no round 3, and with the third P4 text repair of the first bullet in the same revision. The reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`; no test, build, type check, browser or server was started by it.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 9,598 bytes), run on the staged diff (index tree `9d7f9c50d79a0b6bae9aa66382149a9db0ede434`: 3 paths, +348 -29; no test, build, browser or server was started by it): **NOT READY with one P3 finding (ordinary reach, not a regression) and `Size findings` 0, no new follow-up.** It held by reading the nine rows of the contract's answer table (on the staged handler and on the base's), the line's post only after an answer with a string `id` and no live flag, the store reconciliation, the note's clearing and the place of the hooks above the early return (three `setUnconfirmed` call sites; PC keys the header by its thread, PC:2868), the confirmed Start (the callback before the store, as on the base), the red and green tables (TA 17 red and 3 green on the base, TT one reversed failure among four), the six held answers with their six `finally` releases, the census of the test files that import the header (six on the base and seven on the candidate; Run B 9 + 11 + 6 + 15 + 23 + 9 = 73), the browser census (11 lines in 5 files; the two group-toggle clicks are confirmed Starts), the 17 mutation anchors of that revision (each once) and the scope (whitespace check clean); it did not run the compilation. **The finding (F1, P3):** the recording `onCallStarted` of TA recorded its calls, but only S-1, S-2 and L-3 looked at what it had recorded, so 12 of the 19 runs that pass it (E-1, E-2, C-1, L-1, L-2 and U-1) would have passed with `if (confirmed) onCallStarted?.(threadId)` in the header in place of `if (confirmed && wanted)`, which tells PC of a started call after a confirmed End. The orchestrator verified it by reading the file, and the Architect verified it again and wrote the repair (revision 3, 15 hunks): one `expect(started).toEqual([])` at the end of each of those six cases, so that every run that passes the recorder asserts what it recorded (one call in S-2, none in the others; H-1 passes none), and the new row 18 (`if (confirmed && wanted) onCallStarted?.(threadId);` to `if (confirmed) onCallStarted?.(threadId);`, killed by E-2 [line kept], E-2 [line refused], C-1 and U-1). The base handler never calls the callback for an End (`!meetingActive` is in its condition), so the new lines hold on the base too: the red and green tables are as before (17 and 3 in TA), and the counts of runs do not change (20 new runs, A 24, B 73); TA grew from 286 to 292 lines, and the code of the header, the reversed case of TT and the DECISIONS block are byte-identical to revision 2.
- **Code, round 2** (the delta of that repair): a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code2-brief.md`, 7,465 bytes), run on the staged candidate (index tree `ced26376e00981d584735ca671850b74674cf906`; no test, build, browser or server was started by it): **READY, `Size findings` 0, nothing to fix and nothing new to schedule; F1 is resolved.** By reading: TA has 10 declarations and 20 runs, 19 of them pass the callback and all 19 assert `started` (H-1 passes none), with no unchecked run; the six added lines (TA lines 155, 166, 212, 227, 243 and 274) stand last in their cases, after the existing assertions; S-2 still expects one call, made before the store shows the call; row 18's `old` occurs once in the staged GH, its cells follow the table's grammar so that the campaign's reader accepts it, each killer records a call with the row applied, and the row adds no request and no state write, so it cannot loop; and the repair changed TA (+6 -0) and the prompt (16 insertions and 8 deletions) only, the staged footprint is 3 paths with +354 -29, no path is unstaged, and `git diff --cached --check` exits 0. No shared contract changed and no behaviour was added.
- **Follow-ups** (pre-existing; by reading; the contract's section 9; to be filed on #2034 after the merge, after a search for duplicates): **an amendment of F502** (not among the rows that this change closes; the contract adds the group's half: the group's call button passes no deadline either; it is not disabled, so he can press again, and each press sends its own write; while a request hangs nothing shows; two confirmed Ends post two "Meeting ended" lines; search terms to add: `handleToggleMeeting` and `meeting-toggle`), and **two new rows**, both pre-existing, by reading, with the HXI lane as owner: (1) renaming a chat, or adding or removing a crew member in its header, says nothing when the write fails (P3, ordinary reach: the vessel refuses the write or the request fails; size small; GH:82-104 on the base: each handler does nothing on `null`, so the title goes back to the old one, the picker closes without a new member and a removed member stays); (2) a "Meeting ended" line whose own post fails is lost without a word (P4, ordinary reach: the End is confirmed and the next request fails; size small; the meeting has ended and the button shows it, only the chat's record lacks the line). Nothing for the main lane (vessel). Rows F501 and F95 are repaired by this change (the contract closes both on #2034 after the merge; F95 is a test gap whose owner was "the next slice that edits `GroupChatHeader.tsx`", and H-1 is its case). #2034 stays open.
