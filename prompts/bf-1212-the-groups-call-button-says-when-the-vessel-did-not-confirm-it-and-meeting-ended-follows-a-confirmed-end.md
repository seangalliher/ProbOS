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
  - Heading: `**BF-1212 (<date>), #2034 -- the group's call button says when the vessel did not confirm it, and "Meeting ended" follows a confirmed end.**`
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
