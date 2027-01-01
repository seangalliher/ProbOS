# BF-1213 -- End call says when the vessel did not confirm the end of the call

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01

**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2027-01-01, in three rounds of the contract review. Revision 1 (43 hunks) after round 1 (six findings: one P2 and five P3): an End in another chat discarded an unconfirmed Start that BF-1200 kept, so the End now has its own slot (`unconfirmedEnd`, the new case E-8 and the rows that follow); the census of the test files that import the component was written out with its commands and a verdict for each consumer; and the texts about the camera, about hiding and clearing the note, and about "not a thread", and two line counts (6 lines and 9 occurrences; 4 dump lines of the call menu), were corrected. Revision 2 (16 hunks, text only: the code and the test are unchanged) after round 2 (two P3 findings): a note shows only on the 1:1 bar and is hidden and kept when a second crew member joins, because a change of the roster clears neither slot, and the id-only limit speaks of the requested thread's id. Round 3, by a fresh reviewer, found no blocker and no size finding.

**Status:** revision 2, after round 3 of the contract review: final
**Issue:** #2034 (F500). It stays open.
**Depends on:** BF-1200 (the note, its slot and its test file) and BF-1027 (the notice between tabs), both merged.
**Tests:** 11 new runs in 1 existing file. No existing case changes its assertions, and none is retired.
**Tree of every anchor:** `HEAD:ui` = `da53dc918bcaae0d923baa7fe4a3358e42a4188e` (read at `003475975abb94fa543f584d6a7762ee4511a016`). Blobs: PC `4238adc73618d9c80063f5087e5bbf6e4def42af`, TA `1f938b5719f3260726fbeecfeda6791b44c1f2dd`. The orchestrator re-anchors on the tree the batch is built on, and records the sha256 of both files.

## 0. Scope

The End call button of a 1:1 crew chat. UI only.

**Short names:** **PC** `ui/src/components/profile/ProfileChatTab.tsx`; **TA** `ui/src/components/profile/__tests__/ProfileChatTab.callNotStarted.bf1200.test.tsx`; read only: **CM** `ui/src/components/profile/CallMenu.tsx`, **TH** `ui/src/components/sidebar/threadApi.ts`.

"The write" is the PATCH of the thread's `meeting_active`. "Live here" means that this tab's store shows the call live.

**The sentence.** BF-1212 (the group's call button) holds the same text for the end of a group call:

- "The vessel did not confirm the end of the call. Press End call to try again."

The button's words, its accessible name and its tooltip are all "End call" (CM:86-108). BF-1212's other sentence, "The vessel did not confirm the call. Press Start call to try again.", is for the group's Start. The 1:1 Start keeps BF-1200's "Press Call", because that button reads "Call".

**Where this differs from BF-1212**
- **The store alone decides the note.** BF-1212 also reads the answer, because its "Meeting ended" line follows it. Here no line is posted.
- **The note names its thread.** PC stays mounted when he changes the chat. The group's header does not.
- **The button is disabled while the write runs,** as today.

**Other changes**
- BF-1211 (`useStore.ts`, `BillDashboard.tsx`) and BF-1212 (`GroupChatHeader.tsx`) share no production or test file with this one. Nor do BF-1207 and BF-1208.
- F275 is in PC too. Its lines are 3508-3509, about 680 lines below the last block here.
- Every change edits the trackers `DECISIONS.md` and `PROGRESS.md`.

| Blocks | New runs | On the base | Mutation rows | Whole suite, this change alone on the read tree |
|---|---|---|---|---|
| PC-1 to PC-6, TA-1 to TA-6 | 11 | 8 fail, 3 pass | 1 to 16 | 631 files, 7,866 passed, 1 skipped (predicted) |

## 1. Problem

`handleEndCall` (PC:1588-1600) writes, updates the store only if the answer is usable, and then stops the camera whatever the answer was. `setMeetingActive` gives `null` for an answer that is not OK, for a request that fails, and for a body that is not JSON or has no string `id` (TH:574-590, 673-689). Then the call stays live, the button still reads "End call", the camera is off, and the page says nothing.

**Reach.** Ordinary, by reading:

- PC is the chat of the crew panel (`AgentProfilePanel.tsx:879`), of Compact (`CompactApp.tsx:260`) and of Mobile (`MobileShell.tsx:268`). None passes a prop that changes this path.
- The bar shows for a crew member whose chat has fewer than two crew participants (PC:1603). It shows End call while the call is live here.
- The vessel answers 503 without a thread store and 404 when the thread has gone (`src/probos/routers/threads.py:38-42, 382-386`). The request can also fail.

Not measured in a browser.

## 2. Solution

After the answer, ask the store whether that call is still live here. If it is, record the End note. It has its own slot and shows in the place of BF-1200's note. BF-1200's slot for a failed Start stays as it is.

Here and below, a note "shows" only on the chat's own 1:1 call bar (PC:1603). While the chat has no such bar, a recorded note is kept and not drawn.

| The answer to an End | End note on the base | End note after this change |
|---|---|---|
| the requested thread, without the flag | none | none |
| the requested thread, its flag still true | none | shows |
| `null`, and the call is still live here | none | shows |
| `null`, and another tab's notice has ended the call here by then | none | none is recorded |
| `null`, the call is still live here, and he shows another chat by then | none | recorded; it shows when he comes back, if the call is live here then |
| none yet | none | none |

The rest is the same on the base and after the change:

| | What happens |
|---|---|
| the store | updated by any OK answer whose body has a string `id`, under that `id` |
| the camera | stopped after any answer |
| the greeting flag | cleared after any answer |
| the button | disabled from the press until the answer |

**When a note goes**

| Event | A Start's note (all as today) | The End's note |
|---|---|---|
| a press of Video call or Audio call in this view | goes | stays |
| a press of End call in this view | stays | goes |
| its own call becomes live on screen | goes | not applicable |
| its own call is over, on screen or when he comes back to it | not applicable | goes |
| a live call in another chat comes on screen | goes | stays, hidden |
| he shows another chat that is not live | hidden | hidden |
| its write fails after he has gone to another chat | hidden | hidden |
| a second crew member joins its chat, before or after its write fails | hidden | hidden |
| the view is unmounted | goes | goes |

- **Goes** means cleared: only another press that fails brings a note again.
- **Hidden** means kept for its own chat: it shows when that chat is on screen with its 1:1 call bar again, unless one of the events above has cleared it.

**Decisions**
- **The End has its own slot.** BF-1200 keeps the note of a Start that failed while a live chat was on screen, for the chat that he left. An End of that live chat must not take it away (E-8). The End's slot holds the thread's id alone, because an End always has a thread and the call is the thread's.
- **One element draws both.** No chat has both notes: a Start needs a chat that is not live here and an End needs one that is, and the change between the two clears the other note.
- **The camera still stops when the write fails.** He asked to end, so it fails towards off.
- **The note does not mention the camera.** The sentence is shared with the group, an Audio call may have no camera running, and the call view's own button reads "Camera on" or "Camera off" (`MeetingView.tsx:320-341`).
- **The greeting flag stays as it is.** Only a Start asks for a greeting (PC:1583), and a Start on a chat that is not live here clears the flag itself (PC:1569). So clearing it after a failed End changes nothing that he sees. `ProfileChatTab.ad1062.test.tsx:193` pins the line.
- **An answer that still shows the call live counts as unconfirmed.** By reading, that needs another press between the vessel's write and its read of the thread (`src/probos/threads/__init__.py:537-544`).

**Layout,** by reading. The note uses the same element, style and place as BF-1200's: first in the bar, left of the button.
- While the call is live the bar's button opens no menu, so nothing from it can cover the note.
- The note takes only the width that the button leaves, so the button keeps its width and its words stay on one line.
- By estimate the sentence has two lines in a 480 px window and two or three in a 390 px one.
- Its longest word, "confirm", is about 40 px wide by estimate. The note has about 200 px at 390.
- With three lines the bar grows by about 17 px. The button stands at the bottom of the bar, so it moves down by that much.

### Limits

- **The camera is off while the call goes on.** He can turn it on again in the call view.
- **A lost answer** can hide an End that took effect. By reading, pressing End call again is safe: an End on an ended call changes nothing (`src/probos/threads/__init__.py:533-535`).
- A thread that the vessel no longer has answers 404 to every try. So the note comes back each time, for as long as this tab still holds the call as live when the answer arrives.
- There is one slot for the End. An End pressed in another live chat clears or replaces the End's note of this one.
- An answer that holds only the requested thread's `id` counts as that thread without the flag: the call is over here and there is no note. An answer that holds only another thread's `id` is stored under that `id`: the requested thread stays live here and the End note shows. The store keeps either answer, as on the base. By reading, the vessel sends neither for this write (`src/probos/routers/threads.py:382-386`). Rejecting an incomplete thread is F99's (dump 405-407), so PC gets no guard for it.
- If another tab ends the call and starts it again while he shows another chat, the old note is still there when he comes back.
- If a second crew member joins the chat, before or after the answer to the End, the bar goes. A recorded note is then hidden and kept, and it can show again if the chat is 1:1 again while the call is still live here. It is cleared when the call is over, as in the table above. No guard discards it, because it is still true for the call that the chat holds. By reading, not measured in a browser; no case of section 4 covers it.
- A failure that arrives after the view is unmounted is told nowhere. The camera still stops.
- A request that never ends shows nothing (section 9).
- The button is natively disabled while the write runs. By reading, and as BF-1064 measured for other controls, the focus it held then drops to the page, as today (section 9).
- Whether a screen reader speaks the note was not measured.

### Rejected

- **Keeping the camera on until the end is confirmed.** It would keep sending after he asked to end.
- **One slot with a kind for both.** One request runs at a time, but the notes outlive their requests: an End in one chat would clear the kept note of a Start that failed in another, which the base shows.
- **Deciding from the answer.** It would need a second check for the call that another tab has already ended.
- **Hiding the End's note while the chat is not live.** It would come back with the next call.

## 3. The change

Each SEARCH occurs once in PC.

**PC-1.** The End's slot, and the note of the chat on screen.

```
<<<<<<< SEARCH
  // BF-1200 (#2034 F471): the chat whose last Start the vessel did not confirm. One slot, as one Start runs at a time here.
  const [unconfirmedCall, setUnconfirmedCall] = useState<{ agentId: string; threadId: string | undefined } | null>(null);
=======
  // BF-1200 (#2034 F471): the chat whose last Start the vessel did not confirm. One slot, as one Start runs at a time here.
  const [unconfirmedCall, setUnconfirmedCall] = useState<{ agentId: string; threadId: string | undefined } | null>(null);
  // BF-1213 (#2034 F500): the thread whose last End the vessel did not confirm. Its own slot, so that an End in one chat
  // leaves the note of a Start that failed in another.
  const [unconfirmedEnd, setUnconfirmedEnd] = useState<string | null>(null);
  // The note of the chat on screen.
  const callNote = unconfirmedEnd === activeThreadId
    ? 'end'
    : unconfirmedCall !== null && unconfirmedCall.agentId === agentId && unconfirmedCall.threadId === activeThreadId
      ? 'start'
      : null;
>>>>>>> REPLACE
```

**PC-2.** What clears the End's note, beside BF-1200's line, which stays.

```
<<<<<<< SEARCH
    if (meetingActive) setUnconfirmedCall(null); // BF-1200: cleared, not hidden, so that it stays away after the call
=======
    if (meetingActive) setUnconfirmedCall(null); // BF-1200: cleared, not hidden, so that it stays away after the call
    // BF-1213: an End's note goes when its own call is over, also if that happened while another chat was on screen.
    setUnconfirmedEnd((threadId) => (!meetingActive && threadId === activeThreadId ? null : threadId));
>>>>>>> REPLACE
```

**PC-3.** The press of End clears the End's note only.

```
<<<<<<< SEARCH
    if (callBusy || !activeThreadId) return;
    setCallBusy(true);
=======
    if (callBusy || !activeThreadId) return;
    setCallBusy(true);
    setUnconfirmedEnd(null); // BF-1213: a new press
>>>>>>> REPLACE
```

**PC-4.** The answer to an End.

```
<<<<<<< SEARCH
      const updated = await setMeetingActive(activeThreadId, false);
      if (updated) useStore.getState().setChatThread(updated);
      void stopCameraStream();
=======
      const updated = await setMeetingActive(activeThreadId, false);
      if (updated) useStore.getState().setChatThread(updated);
      // BF-1213 (#2034 F500): a call that this tab still holds as live has no confirmed end. Another tab's notice can have
      // ended it by now: then there is nothing to say.
      if (isCallLiveNow(activeThreadId)) setUnconfirmedEnd(activeThreadId);
      void stopCameraStream(); // BF-1213: whatever the answer was, as he asked to end
>>>>>>> REPLACE
```

**PC-5.** What the End's function depends on.

```
<<<<<<< SEARCH
  }, [activeThreadId, callBusy]);
=======
  }, [activeThreadId, callBusy, isCallLiveNow]);
>>>>>>> REPLACE
```

**PC-6.** The note. Its style line does not change.

```
<<<<<<< SEARCH
          {unconfirmedCall !== null && unconfirmedCall.agentId === agentId && unconfirmedCall.threadId === activeThreadId && (
            <span
              role="alert" data-testid="call-start-note"
              style={{ flex: 1, alignSelf: 'center', minWidth: 0, marginRight: 8, color: '#e07060', fontSize: 11, lineHeight: '14px', overflowWrap: 'anywhere' }}
            >
              The vessel did not confirm the call. Press Call to try again.
            </span>
=======
          {callNote !== null && (
            <span
              role="alert" data-testid={`call-${callNote}-note`}
              style={{ flex: 1, alignSelf: 'center', minWidth: 0, marginRight: 8, color: '#e07060', fontSize: 11, lineHeight: '14px', overflowWrap: 'anywhere' }}
            >
              {callNote === 'end'
                ? 'The vessel did not confirm the end of the call. Press End call to try again.'
                : 'The vessel did not confirm the call. Press Call to try again.'}
            </span>
>>>>>>> REPLACE
```

**The slots after the change.** `rg -n "unconfirmedCall|UnconfirmedCall"` over `ui/src` finds 6 lines on the base, with 9 occurrences, all in PC.

| | The Start's, `unconfirmedCall` | The End's, `unconfirmedEnd` |
|---|---|---|
| writers | PC:1559 and 1577, unchanged | the answer to an End (PC-4) |
| clearers | the press of a Start (PC:1553) and the effect (PC:1497), unchanged | the press of an End (PC-3) and the effect (PC-2) |
| reader | `callNote` (PC-1), with the condition of PC:2822 | `callNote` (PC-1) |

The effect keeps its dependencies, `[meetingActive, activeThreadId]`. Recording a note does not run it again, and a change of the roster alone does not run it.

**Source tests of PC.** Seven test files read PC as text. Two of them name lines near this change, and both still hold: `ProfileChatTab.ad1062.test.tsx:192-193` (the greeting and its flag) and `ProfileChatTab.threadTranscript.test.tsx:596-605` (the bar, the Start and its camera line).

## 4. Tests

The cases go into BF-1200's file. The chat, the menu, the stores and the thread requests are real there, and its route table fails a case that asks for an unlisted request. A new file would repeat about 130 lines of that set-up.

**TA-1.** The header.

```
<<<<<<< SEARCH
/** BF-1200 (#2034 F471): a Start that the vessel does not confirm starts no camera, asks for no greeting and says so beside the Call button.
 * The chat, the call menu, the stores and the thread requests are real. The voice, the camera and the call view are replaced.
 * `uninstallRoutes` fails a case that asked for an unlisted request. */
=======
/** BF-1200 (#2034 F471): a Start that the vessel does not confirm starts no camera, asks for no greeting and says so beside the Call button.
 * BF-1213 (#2034 F500): an End that the vessel does not confirm says so beside the End call button, and still stops the camera.
 * The chat, the call menu, the stores and the thread requests are real. Replaced: the voice, the speech input, the meeting
 * voice, the camera, the call view and `fetch` (`ad1378Routes`).
 * `uninstallRoutes` fails a case that asked for an unlisted request. */
>>>>>>> REPLACE
```

**TA-2.** The sentences.

```
<<<<<<< SEARCH
const NOTE = 'The vessel did not confirm the call. Press Call to try again.';
=======
const NOTES = {
  start: 'The vessel did not confirm the call. Press Call to try again.',
  end: 'The vessel did not confirm the end of the call. Press End call to try again.',
} as const;
>>>>>>> REPLACE
```

**TA-3.** The thread in the vessel's shape.

```
<<<<<<< SEARCH
function mkThread(id: string, isLive: boolean): AD791aChatThreadView {
  return {
    id, title: id, participants: ['captain', X], created_at: 1, last_active_at: 1,
    metadata: { ...(id === T_X ? { is_default: true } : {}), ...(isLive ? { meeting_active: true } : {}) },
  };
}
=======
/** `ChatThread.to_dict` (`src/probos/threads/__init__.py:180-196`): a Start sets both call keys, an End takes both out. */
function mkThread(id: string, isLive: boolean): AD791aChatThreadView {
  return {
    id, title: id, participants: ['captain', X], project_id: null, task_id: null, pinned: false, archived: false,
    personality_override: null, workspace_root: null, created_at: 1, last_active_at: 1, preprompt: null, model: null,
    metadata: {
      ...(id === T_X ? { is_default: true } : {}),
      ...(isLive ? { meeting_active: true, meeting_started_after: 0 } : {}),
    },
  };
}
>>>>>>> REPLACE
```

**TA-4.** The note's check, for both kinds.

```
<<<<<<< SEARCH
function expectNote(): void {
  const note = screen.getByTestId('call-start-note');
  expect(note.textContent).toBe(NOTE);
=======
function expectNote(kind: keyof typeof NOTES = 'start'): void {
  const note = screen.getByTestId(`call-${kind}-note`);
  expect(note.textContent).toBe(NOTES[kind]);
>>>>>>> REPLACE
```

**TA-5.** No note of either kind.

```
<<<<<<< SEARCH
  expect(screen.queryByTestId('call-start-note')).toBeNull();
=======
  expect(screen.queryByTestId(/^call-(start|end)-note$/)).toBeNull();
>>>>>>> REPLACE
```

**TA-6.** The new cases, at the end of the file.

```
<<<<<<< SEARCH
    expect(spoken()).toContain(GREETING);
    expectNoNote();
  });
});
=======
    expect(spoken()).toContain(GREETING);
    expectNoNote();
  });
});

const START = { meeting_active: true };
const END = { meeting_active: false };
const PATCH_X2 = `PATCH /api/threads/${T_X2}`;
/** What each Start or End of `T_X` sent, in order. */
const writes = (): unknown[] => callsTo(PATCH).map((call) => call.body);

const UNCONFIRMED_ENDS: ReadonlyArray<[string, RouteHandler]> = [
  ['503', FAILING['503']],
  ['null', FAILING.null],
  ['no answer', FAILING['no answer']],
  // By reading, the vessel answers this only when another press falls between its write and its read of the thread.
  ['still live', { body: mkThread(T_X, true) }],
];
const ended = (): RouteSpec => {
  live.delete(T_X);
  return { body: mkThread(T_X, false) };
};

function expectCall(isLive: boolean): void {
  expect(screen.queryAllByTestId('meeting-view-stub'), 'the call view').toHaveLength(isLive ? 1 : 0);
  expect(screen.getByTestId(isLive ? 'call-end' : 'call-start'), 'the call button').toBeEnabled();
}

/** X's chat, with its call live here and at the vessel. */
async function openLive(): Promise<void> {
  seed(true);
  otherTabSays(true);
  await open();
  expectCall(true);
}

async function pressEnd(): Promise<void> {
  fireEvent.click(screen.getByTestId('call-end'));
  await pass();
}

/** X's other thread, or with `null` the one of the call. */
async function showThread(threadId: string | null): Promise<void> {
  act(() => { useStore.setState({ activeProfileThreadId: threadId }); });
  await pass();
}

/** The next write to `key` waits; the returned function refuses it. */
function hold(key = PATCH): () => Promise<void> {
  let answer: () => void = () => {};
  const held = new Promise<RouteSpec>((resolve) => { answer = () => { resolve(REFUSED); }; });
  installed().route(key, () => held);
  return async () => {
    answer();
    await pass();
  };
}

describe('BF-1213: an End that the vessel does not confirm', () => {
  it.each(UNCONFIRMED_ENDS)('E-1 [%s] says so, and the camera still stops', async (_label, handler) => {
    await openLive();
    installed().route(PATCH, handler);
    await pressEnd();
    expect(writes(), 'premise: one End was sent').toEqual([END]);

    expect(mocks.stopCameraStream, 'the camera stops').toHaveBeenCalledTimes(1);
    expectNote('end');
    expectCall(true);
    expectNothingStarted();
  });

  it('E-2 a confirmed End says nothing', async () => {
    await openLive();
    installed().route(PATCH, ended);
    await pressEnd();
    expect(writes()).toEqual([END]);

    expect(mocks.stopCameraStream).toHaveBeenCalled();
    expectCall(false);
    expectNoNote();
  });

  it('E-3 goes at the next press and comes back if that one fails too; a Start that fails later has its own note', async () => {
    await openLive();
    await pressEnd();
    expect(writes(), 'premise: one End was sent').toEqual([END]);
    expectNote('end');

    const refuse = hold();
    try {
      await pressEnd();
      expect(writes(), 'premise: the second End is waiting').toEqual([END, END]);
      expect(screen.getByTestId('call-end')).toBeDisabled();
      expectNoNote();
    } finally {
      await refuse();
    }
    expectNote('end');

    installed().route(PATCH, ended);
    await pressEnd();
    expectCall(false);
    expectNoNote();

    installed().route(PATCH, REFUSED);
    await press('Audio');
    expect(writes()).toEqual([END, END, END, START]);
    expectNote('start');
  });

  it('E-4 goes when another tab ends the call, and stays away when the call starts again', async () => {
    await openLive();
    await pressEnd();
    expect(writes(), 'premise: one End was sent').toEqual([END]);
    expectNote('end');

    otherTabSays(false);
    await pass();
    expectCall(false);
    expectNoNote();

    otherTabSays(true);
    await pass();
    expectCall(true);
    expectNoNote();
  });

  it('E-5 says nothing when another tab has ended the call by the time the write fails', async () => {
    await openLive();
    const refuse = hold();
    try {
      await pressEnd();
      expect(writes(), 'premise: the End is waiting').toEqual([END]);
      otherTabSays(false);
    } finally {
      await refuse();
    }
    expectCall(false);
    expectNoNote();
  });

  it('E-6 belongs to the chat it was pressed in, also when the write fails after he has left it, and a Start that fails elsewhere leaves it', async () => {
    await openLive();
    const refuse = hold();
    try {
      await pressEnd();
      expect(writes(), 'premise: the End is waiting').toEqual([END]);
      await showThread(T_X2);
      expect(callsTo(`GET /api/threads/${T_X2}/messages`), 'premise: the other thread is open').not.toHaveLength(0);
    } finally {
      await refuse();
    }
    expectCall(false);
    expectNoNote();
    expect(mocks.stopCameraStream, 'the camera stops').toHaveBeenCalledTimes(1);

    await showThread(null);
    expectCall(true);
    expectNote('end');

    await showThread(T_X2);
    expectCall(false);
    expectNoNote();
    installed().route(PATCH_X2, REFUSED);
    await press('Audio');
    expect(callsTo(PATCH_X2), 'premise: a Start was sent there').toHaveLength(1);
    expectNote('start');
    await showThread(null);
    expectCall(true);
    expectNote('end');
  });

  it('E-7 goes for good when the call ends while another thread is on screen', async () => {
    await openLive();
    await pressEnd();
    expect(writes(), 'premise: one End was sent').toEqual([END]);
    expectNote('end');

    await showThread(T_X2);
    otherTabSays(false);
    await showThread(null);
    expectCall(false);
    expectNoNote();

    otherTabSays(true);
    await pass();
    expectCall(true);
    expectNoNote();
  });

  it('E-8 a confirmed End leaves the note of a Start that failed late in another chat', async () => {
    await openLive();
    await showThread(T_X2);
    expectCall(false);
    const refuse = hold(PATCH_X2);
    try {
      await press('Audio');
      expect(callsTo(PATCH_X2).map((call) => call.body), 'premise: the Start is waiting').toEqual([START]);
      await showThread(null);
    } finally {
      await refuse();
    }
    expectCall(true);
    expectNoNote();

    installed().route(PATCH, ended);
    await pressEnd();
    expect(writes(), 'premise: one End was sent').toEqual([END]);
    expectCall(false);
    expectNoNote();

    await showThread(T_X2);
    expectCall(false);
    expectNote('start');
  });
});
>>>>>>> REPLACE
```

**On the base** (by reading), with TA-1 to TA-6 applied: 24 run, 8 fail and 16 pass.

| Case | First failing assertion |
|---|---|
| E-1 (four runs), E-3, E-4, E-6, E-7 | the first `expectNote('end')`: no `call-end-note` |
| E-2, E-5, E-8, and BF-1200's 13 runs | none: they pass. E-8 pins what the base does with the Start's note |

- **Requests.** The table of `beforeEach` lists all of them but one: the PATCH of the other thread, which E-6 and E-8 add for themselves. In any other case it would fail the run.
- **Held answers.** E-3, E-5, E-6 and E-8 hold one each. Nothing that can throw stands between `hold()` and its `try`, and the `finally` settles the answer.
- **Timers** are fake. The 15 s deadline of a thread read (PC:438) is cleared by its answer, and every read here is answered. The End's own request has no deadline.
- **Focus.** `fireEvent.click` moves none, and no case asserts one.

**The other tests that press End call.** `rg -n "getByTestId\('call-end'\)" ui` finds 7 lines besides the new ones. Five of them press it through PC, three in unit suites and two in browser specs. Each gets a confirmed answer, so no End note is recorded.

| File | Its answer |
|---|---|
| `ProfileChatTab.audioControl.test.tsx:603, 642` | 200, with the flag it was sent (`:244-255`) |
| `ProfileChatTab.callGreeting.bf1023.test.tsx:236` | 200, with the flag it was sent (`:150-158`) |
| `CallMenu.test.tsx:52` | none: it renders CM alone |
| `ui/e2e/audio-output-control.spec.ts:141` (`:132` only reads the button) | 200, with the flag it was sent (`:57-63`) |
| `ui/e2e/bf1027-one-call-speaker.spec.ts:578` | 200, with the flag it was sent (`:205-211`) |

**Consumers.** The verdicts are by reading, not measured green. Each command takes `-g '*.test.ts' -g '*.test.tsx'`.

- `rg -l 'import.*ProfileChatTab' ui/src`: **51** files. 43 import the component, 2 pass it through with `importOriginal`, and 7 read its source; `ProfileChatTab.audioControl` is in two of these groups.
- `rg -l "^import .*(AgentProfilePanel|CompactApp|MobileShell)'" ui/src`: **36** files that import a host of PC. 15 replace PC, 2 are the pass-through ones, 2 import PC too (`liveToolProgress.shells`, `ProfileChatTab.bf918`), and **17** mount PC through `AgentProfilePanel` alone.
- **49** files are named `ProfileChatTab*.test.tsx`. Six of them do not load PC: `ad976`, `bf294b`, `metadata`, `personality`, `threadId`, `threadId-prop`.

| Group | Files | Verdict |
|---|---|---|
| mount PC and press End call | 3: TA, `ProfileChatTab.audioControl`, `ProfileChatTab.callGreeting.bf1023` | TA: this section. The other two: confirmed Ends, the table above |
| import PC and press no End call | the other 40 (`rg -l '^import \{ ProfileChatTab \} from' ui/src` lists all 43) | nothing that is drawn changes |
| pass PC through | 2: `CompactApp.shell.ad1308s3b`, `CompactApp.sidebar-integration` | the same |
| mount PC through the crew panel | 17: `AgentProfilePanel.` `test`, `avatarFocus`, `avatarPlacement`, `designAvatar`, `groupSurface`, `uploadVRM`, `visionToggle`, `chrome`, both `copyLink`, `escape`, `escapeTabs`, `roomLink`; `roomLink.crossing`; `navigationPaths`, `hostPaths`, `destinations.admission` | the same |
| read PC as text | 7: `ProfileChatTab.` `a2ui`, `ad1062`, `ad1075`, `audioControl`, `threadTranscript`, `voicewave`; `voice.balancedEnd` | the lines that they name stay (section 3) |
| replace PC | 15 (`rg -l "vi.mock\('.*/ProfileChatTab'" ui/src` finds 17, with the 2 pass-through ones) | they do not run PC |

- **Why nothing that is drawn changes without an End.** Only the answer to an End writes the End's slot, so elsewhere it stays `null`. The updater of PC-2 then returns the `null` that it was given, and `callNote` is BF-1200's condition.
- Two tests render the whole `App` with the real crew panel (`App.keys.bf1172`, `Artifact.ad1074c`). Neither names a profile, so by reading the panel stays closed.
- Run B has the files about calls, and the whole suite runs the rest. The act lines of Run B check for a side effect of the updater.

**No browser row.** BF-1200's page measured this element, this style and this place in Chromium, with notes of two and three lines and the menu open. Its risk was the menu that opens below the note. End call opens none. The two browser specs above need no run of their own here.

## 5. Enumeration

**The class:** a Start or an End whose failure the page does not show. **Search:** `setMeetingActive\(` over `ui/src`, tests left out.

| Where | Verdict |
|---|---|
| PC:1570 (the 1:1 Start) | repaired by BF-1200; not changed here |
| PC:1592 (the 1:1 End) | the defect, repaired here |
| `GroupChatHeader.tsx:128` (the group's button) | BF-1212 |
| TH:673 | the definition |

## 6. Mutation table

16 rows, all in PC. Each `old` occurs once in the final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | PC | `if (isCallLiveNow(activeThreadId)) setUnconfirmedEnd(activeThreadId);` | `// no note` | E-1 [503], E-3 |
| 2 | PC | `if (isCallLiveNow(activeThreadId)) setUnconfirmedEnd(activeThreadId);` | `if (!updated) setUnconfirmedEnd(activeThreadId);` | E-1 [still live], E-5 |
| 3 | PC | `if (isCallLiveNow(activeThreadId)) setUnconfirmedEnd(activeThreadId);` | `setUnconfirmedEnd(activeThreadId);` | E-5 |
| 4 | PC | `setUnconfirmedEnd(null); // BF-1213: a new press` | `// kept` | E-3 |
| 5 | PC | `setUnconfirmedEnd(null); // BF-1213: a new press` | `setUnconfirmedEnd(null); setUnconfirmedCall(null);` | E-8 |
| 6 | PC | `setUnconfirmedCall(null); // BF-1200: a new press` | `setUnconfirmedCall(null); setUnconfirmedEnd(null);` | E-6 |
| 7 | PC | `setUnconfirmedEnd((threadId) => (!meetingActive && threadId === activeThreadId ? null : threadId));` | `if (meetingActive) setUnconfirmedEnd(null);` | E-4, E-6 |
| 8 | PC | `setUnconfirmedEnd((threadId) => (!meetingActive && threadId === activeThreadId ? null : threadId));` | `setUnconfirmedEnd((threadId) => (!meetingActive ? null : threadId));` | E-6 |
| 9 | PC | `setUnconfirmedEnd((threadId) => (!meetingActive && threadId === activeThreadId ? null : threadId));` | `// not cleared` | E-4, E-7 |
| 10 | PC | `setUnconfirmedEnd((threadId) => (!meetingActive && threadId === activeThreadId ? null : threadId));` | `if (ended !== null) setUnconfirmedEnd((threadId) => (threadId === ended ? null : threadId));` | E-7 |
| 11 | PC | `void stopCameraStream(); // BF-1213: whatever the answer was, as he asked to end` | `if (updated) void stopCameraStream();` | E-1 [503], E-6 |
| 12 | PC | `role="alert" data-testid=` | `data-testid=` | R-1 [Video 503], E-1 [503] |
| 13 | PC | `{callNote === 'end'` | `{callNote === 'start'` | R-1 [Video 503], E-1 [503] |
| 14 | PC | `const callNote = unconfirmedEnd === activeThreadId` | `const callNote = unconfirmedEnd !== null` | E-6 |
| 15 | PC | `unconfirmedCall !== null && unconfirmedCall.agentId === agentId` | `unconfirmedCall !== null` | S-1 |
| 16 | PC | `unconfirmedCall.agentId === agentId && unconfirmedCall.threadId === activeThreadId` | `unconfirmedCall.agentId === agentId` | S-2, E-8 |

- **Row 5** lets the End take the Start's note, and row 6 the reverse.
- **Row 7** is BF-1200's rule for the Start: it loses the End's note when he comes back to the live chat.
- **Row 10** clears only when the call ends on screen.
- **Bounded.** No row changes the dependencies of an effect. Rows 7 to 10 change what the effect writes to the End's slot, and the effect does not depend on that slot. Rows 5 and 6 write only at a press. So none can loop.
- The order of the two notes in `callNote` has no row, because no chat has both (section 2). The greeting flag has none, because clearing it after an End has no visible effect.

The campaign runs once, on the reviewed tree. Its baseline, and every row, is TA (24 runs). Record the base tree and the sha256 of PC and TA.

## 7. Milestones

One Builder delegation, about 7 tool calls; stop and report at 13. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in PC, TA, CM, TH or the route helper since the tree in the header goes to the Architect.
2. **Applies all blocks** in a scratch tree, records the sha256 of PC and TA, and runs `npx tsc -b` and the two tables below. A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of TA (13 expected), of Run B and of the whole suite.
4. **Compares the sentence** of section 0 with BF-1212's prompt.

| Run | Files |
|---|---|
| A (1) | TA |
| B (10) | `ProfileChatTab.callGreeting.bf1023`, `ProfileChatTab.bf1027`, `ProfileChatTab.audioControl`, `ProfileChatTab.threadTranscript`, `ProfileChatTab.ad1062`, `ProfileChatTab.ad1075`, `ProfileChatTab.voicewave`, `ProfileChatTab.callStatus.ad1434`, `CallMenu.test`, `AgentProfilePanel.escape.ad1308s2` (all in `ui/src/components/profile/__tests__/`) |

Run B read 238 runs on BF-1200's tree, by that contract's Build notes. Each run is guarded: one worker, the lane's memory cap and time limit. Count the `not wrapped in act` lines of each file of both runs, on the base and on the candidate. TA is expected to read 0. More than 0 there, or a rise in any other file, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 to TA-6 on the base; Run A | 24 run, 8 fail and 16 pass, each fail at the assertion of section 4, no hang |
| M2 | PC-1 to PC-6; Runs A and B | A 24 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 16 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The request and its body, and what TH returns.
- A confirmed End, the camera's stop and the greeting flag.
- The Start: its camera, its greeting, and its note's words, place and clearing.
- CM, the call view, the group's button and the vessel.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F500 on #2034.

**Amendment of F502** (dump: `F502` on 2 lines, the row at 3865 and mentions at 3474; its terms `callBusy` on 2 lines, `setMeetingActive` on 4, `no deadline` on 3). The row stays as it is for the 1:1 Start and End. Add:

- The End's handler does not stop the camera before the answer. So while an End hangs, a running camera goes on unless something else stops it: a camera control, or another tab's End that reaches this tab while the call is on screen (PC:1492-1500). After an End that was not confirmed, the camera is already off at the next try.
- The repair of F502 can reuse the End's slot and its note.

**Amendment of F334** (dump: the row at 2023, its last amendment at 3819), evidence only:

- Call and End call are natively disabled while their write runs (CM:93, 119). By reading, the focus that End call held drops to the page. After a failed End he has to find the button again. Not measured.
- Searched in the dump: `CallMenu` on 4 lines (67, 191, 322, 331; none is a row about its focus while it is busy), `call-end` on 0.

**New rows:** none. **For the main lane (vessel):** nothing.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. For every row of the tables in section 2, the page does what the row says, on the base and on the candidate.
2. An End records its note exactly when that call is still live in this tab's store after the answer. The note is drawn only while that chat is on screen with its 1:1 call bar.
3. An End never shows the Start's sentence, and a Start never shows the End's.
4. An End's note goes at the next press of End call and when its own call is over. Otherwise it is kept while that call is live, also through a change of chat and back, and through a change of the roster that hides the bar. A Start's note is kept and goes exactly as on the base, also when an End runs in another chat.
5. The camera stops after every answer to an End, and a Start's camera and greeting are as before.
6. The 8 runs fail on the base at the named assertion. No run makes a request that is not listed, and none leaves a held answer behind.
7. The files compile under `strict`, and each `old` of section 6 occurs once in the final file.
8. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1213, claimed on #2173 (`8278480317`). The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1213 -- End call says when the vessel did not confirm the end of the call (<date>, #2034 F500)
- **The rule.** If a 1:1 call is still live in this tab after the answer to an End, the page says "The vessel did not confirm the end of the call. Press End call to try again." on the chat's own 1:1 call bar, beside the button, where the note of a failed Start stands (BF-1200). The end of a group call uses the same sentence.
- **Its own slot.** The End's note and the Start's are kept apart, so an End in one chat leaves the note of a Start that failed late in another.
- **The camera still stops.** He asked to end, so the camera goes off after any answer. The note does not mention it; the call view's own button shows it.
- **When the note goes.** At the next press of End call, or when that call is over, on screen or by the time he comes back to it. A live call in another chat does not clear it, as it does for a Start's note. If another tab has already ended the call when the failed answer arrives, there is no note.
- **What it does not cover.** There is one End note at a time: an End pressed in another chat clears or replaces it. It is lost when the chat is unmounted. If a second crew member joins the chat, before or after the answer, the note is hidden with the 1:1 call bar and kept: it can show again if the chat is 1:1 again while the call is still live in this tab. An End that never gets an answer shows no note, and the button stays disabled. The End does not stop the camera before the answer, so a running camera goes on unless something else stops it: a camera control, or another tab's End that reaches this tab while the call is on screen.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the lane's entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1213 (<date>), #2034 -- End call says when the vessel did not confirm the end of the call.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: the two amendments of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0. Neither heading holds a status word of its parser (`:137-143`).
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: a call that did not end says so`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1213: End call says when the vessel did not confirm the end of the call (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1213 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In a 1:1 chat, when the vessel did not confirm the end of a call, the call went on, the camera went off and the page said nothing.
  - Now a note beside the End call button of the 1:1 chat says so. It goes at the next press of End call or when the call is over.
  - The camera still goes off, because he asked to end. He can turn it on again in the call view.
  - What it does not do: the note gives no cause. A request that never gets an answer shows no note, and the button stays disabled, as before. If a second crew member joins the chat, the note is hidden with that button; it can show again if the chat is 1:1 again while the call is still live in this tab.
  - Tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this line stays empty until it is measured.
- The whole UI suite with this change alone on the read tree, predicted: **631** files, **7,866** passed, 1 skipped (the measured base: 631 files, 7,855 passed). On any other base, add 11 passed and no file. The orchestrator measures the base again on the batch tree.

**The Captain:** no live check. The case needs a vessel that refuses or loses the write.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 16 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. The End sentence equals BF-1212's.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: BF-1200's note, its place and its rule of clearing when the call is settled; BF-1212's sentence. **External.** None searched: this is our own request and its answer.

**Blind spots that the row does not name**

- An End in one chat could take the note of a Start that failed late in another (E-8).
- The rule that clears a Start's note would lose an End's note when he leaves the chat and comes back (E-6).
- The call can end while another chat is on screen (E-7).
- Another tab can end the call before the failed answer arrives (E-5).
- A second crew member can join the chat before the answer or after it (Limits).

## 15. Verified Against Codebase (2027-01-01, tree `003475975`)

| Claim | Line |
|---|---|
| the chat's thread; the live flag; the live check | PC:470-472; 1164-1166; 1225-1231 |
| the slot; the effect; the greeting; Start; End | PC:1476-1478; 1492-1500; 1501-1549; 1550-1587; 1588-1600 |
| the crew participants; when the bar shows; the bar and the note; the call view | PC:1425-1427; 1603; 2815-2838; 2905-2911 |
| the group header adds and removes a crew member | `ui/src/components/profile/GroupChatHeader.tsx:96-103` |
| the End button, its `disabled`; the Call button, its `disabled`, its menu | CM:86-108, 93; 111-134, 119; 135-147 |
| the write, what gives `null`, the notice to other tabs; any string `id` is accepted | TH:574-590; 673-689; 585-586 |
| another tab's notice changes the flag of a thread that this tab holds | `ui/src/store/callLiveSync.ts:11-21` |
| the store keeps an answer under the `id` that the answer carries | `ui/src/store/useStore.ts:2486-2490` |
| stopping the camera | `ui/src/hooks/useCameraStream.ts:335-338` |
| the fence of the live flag is reset before each test | `ui/src/test/setup.ts:32, 41` |
| the vessel's flag and its answer | `src/probos/threads/__init__.py:180-196, 488-544`; `src/probos/routers/threads.py:382-386` |
| the last lines that F275 names | PC:3508-3509 |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no test outside TA reads the note | `call-start-note` over the `.ts` and `.tsx` files of `ui` | PC:2824; TA:142, 149 |
| the new names are free | `call-end-note`; `did not confirm the end`, over the same files | 0; 0 |
| only a Start asks for a greeting | `triggerCallGreeting` over `ui/src/components/profile`, tests left out | PC:1482 (a comment), 1501, 1583, 1587 |
| the number is not used | `BF-1213` and `bf1213` over the tree; `git log --all --grep=BF-1213` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser.

## Build notes

Built on 2027-01-01 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f228` on the branch `fix/bf-1213-end-call-says-when-the-vessel-did-not-confirm-the-end-of-the-call-20270101`, cut from `1b96902d80ca4973815372260250ed6360a296ae` (`1b96902d8`: batch 14's head when this contract was committed; its `ui` tree is `475844b7cc86e4200344dc5fef8d83300fc7e302`, the tree that batch 14's pull request #2369 carried into `origin/main` as the merge `051e2eae731e6ba8bfc387bdfd3fec5b6f053701`), and merged, with the batch's other two slices (BF-1211, BF-1212 and BF-1213 are its three), into the batch branch `fix/bf-1211-bf-1212-bf-1213-the-hxi-batch-15-20270101`, cut from `051e2eae731e6ba8bfc387bdfd3fec5b6f053701` (`origin/main` after my pull request #2369, batch 14, merged on 2027-01-01 at 14:34:18Z; its `ui` tree is `475844b7cc86e4200344dc5fef8d83300fc7e302`, the same as the slices' base, because the merge commit carries batch 14's head `1b96902d8`) by three merge commits (`76d336369` for BF-1211, `e9d343c9c` for BF-1212 and `79a5e1adf` for BF-1213; the batch's `ui` tree is `94ab162caa42830ff4288a648efa22d431a512b3`, which differs from `475844b7cc86` only by the 9 `ui/` paths of the three items; no merge conflict arose). The branch then took `origin/main` `9face592abba4494143e0fe1adebd77ea6799612` (the main lane's pull request #2370, merged on 2027-01-01 at 16:16:43Z; it changes 27 paths, none under `ui/`: 13 under `src/probos/`, 5 under `tests/`, `scripts/check_store_traces.py`, 2 build contracts, 4 under `docs/`, `PROGRESS.md` and `DECISIONS.md`) by a fourth merge, `0445d0b8341091c542d8a4ffac56e92d355a1b74` (16:22:08Z; tree `6d502515e2346265e21b8600e1c45a62709854d6`), before this batch's documents were added, so that no shared document conflicted; the branch's `ui` tree is still `94ab162caa42830ff4288a648efa22d431a512b3`. One change for #2034 (F500): **BF-1213**: End call says when the vessel did not confirm the end of the call. UI and documents only; no new AD number, no vessel change. The number BF-1213 was claimed on #2173 (`8278480317`, 2027-01-01 10:00:41Z, which names the range BF-1211 to BF-1216), and the main lane confirmed the range (`8279204662` at 10:45:02Z). The orchestrator enumerated the BF numbers again on 2027-01-01 at 16:33Z, before the documents (`enum_bf_numbers.py <tree> --floor 1200`; the record is `bf-enum-b15-1633z.txt` in the lane's files, and `bf-enum-b15-1633z-commits.txt` and `bf-enum-b15-1633z-notes.txt` list the commits and the notes of #2173 that name these numbers): the git subjects of all refs and the prompt files of every work tree name BF-1211, BF-1212 and BF-1213 only for this batch's own changes (thirteen commits by their subjects: for BF-1211 the contract commit, three repairs of its contract, the code commit and the merge commit; for BF-1212 the contract commit, one repair, the code commit and the merge commit; for BF-1213 the contract commit, the code commit and the merge commit; and the three contracts; `bf-enum-b15-1633z-commits.txt` searches whole messages and lists a fourteenth, the merge of `origin/main` into this branch, whose body, not its subject, names the three), and the highest number in each of these two sources is BF-1213; no issue title names a number above BF-1158 and no row of the roadmap's Bug Tracker one above BF-927; and nine notes of #2173 name these numbers (six of this lane and three of the main lane: its confirmation `8279204662`, its START note `8283786566` and its MERGED note `8285348840`, which name them as this lane's), none giving one to another work item (the range BF-1211 to BF-1216 was claimed for the lane in `8278480317` and confirmed in `8279204662`; the highest number named on #2173 is BF-1217, in this lane's claim, with BF-1210 and BF-1217 and higher left to the main lane). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's records.

### What was built

- **The contract** `prompts/bf-1213-end-call-says-when-the-vessel-did-not-confirm-the-end-of-the-call.md`: drafted by `claude-architect` (Opus 5.6) on 2027-01-01 and revised by the Architect and the orchestrator on 2027-01-01, in three rounds of the contract review. Revision 1 (43 hunks) followed round 1 (six findings, one P2 and five P3): an End in another chat discarded an unconfirmed Start that BF-1200 kept, so the End now has its own slot (`unconfirmedEnd`, the new case E-8 and the rows that follow: the new runs went from 10 to 11 and the mutation rows from 15 to 16); the census of the test files that import the component was written out with its commands and a verdict for each consumer; and the texts about the camera, about hiding and clearing the note, and about "not a thread", and two line counts (6 lines and 9 occurrences; 4 dump lines of the call menu), were corrected. Revision 2 (16 hunks, text only: the code and the test are unchanged) followed round 2 (two P3 findings): a note shows only on the chat's own 1:1 bar and is hidden and kept when a second crew member joins, because a change of the roster clears neither slot, and the limit on an answer that holds only an `id` speaks of the requested thread's `id`. Round 3, by a fresh reviewer, found no blocker and no size finding (its only finding concerned another slice's text), so revision 2 is the final contract. The contract was committed before the code, as `5565b0d589d9e408a23086938a8ec67c9ad3d611` at 13:46:47Z. The DECISIONS entry is the contract's own (its section 11); the orchestrator pastes it with the build's date. The roadmap gets no row.
- **BF-1213: End call says when the vessel did not confirm the end of the call.** The End call button of a 1:1 crew chat (`ui/src/components/profile/ProfileChatTab.tsx`, PC) wrote the thread's `meeting_active` in `handleEndCall` (PC:1588-1600 on the base), updated the store only if the answer was usable, and then stopped the camera whatever the answer was; `setMeetingActive` gives `null` for an answer that is not OK, for a request that fails, and for a body that is not JSON or has no string `id` (TH, `ui/src/components/sidebar/threadApi.ts`:574-590, 673-689). Then the call stayed live, the button still read "End call", the camera was off, and the page said nothing. Now, after the answer, the handler asks the store whether that call is still live in this tab (`isCallLiveNow`): if it is, it records the thread's id in a slot of its own, `unconfirmedEnd`, and `callNote` (the note of the chat on screen: the End's when `unconfirmedEnd` is the open thread, else BF-1200's Start note under its own condition, else none) feeds the one element that BF-1200 made, which draws "The vessel did not confirm the end of the call. Press End call to try again." under the test id `call-end-note`; the Start's sentence and its test id `call-start-note` are unchanged, and the End sentence is the one that BF-1212 holds for the end of a group call. The note shows only on the chat's own 1:1 call bar (`showCallMenu`, PC:1603 on the base); while the chat has no such bar, a recorded note is kept and not drawn. A press of End call clears the End's note only (a press of Video call or Audio call clears the Start's, as before), and one line in the effect that already clears the Start's note clears the End's when its own call is over, on screen or by the time he comes back to it (the effect's dependencies stay `[meetingActive, activeThreadId]`); a live call in another chat does not clear it, as it does for a Start's note, and when another tab's notice has already ended the call by the time the answer arrives, no note is recorded. The camera still stops after any answer, and the greeting flag is still cleared, as before; `isCallLiveNow` joins the End handler's dependencies. The note uses BF-1200's element, style and place (first in the bar, left of the button); by estimate it has two lines in a 480 px window and two or three in a 390 px one. Reach: ordinary (PC is the chat of the crew panel, of Compact and of Mobile, and none passes a prop that changes this path; the vessel answers 503 without a thread store and 404 when the thread has gone, and the request can also fail); by reading, not measured in a browser. Limits, as the contract states them: the camera is off while the call goes on (he can turn it on again in the call view); a lost answer can hide an End that took effect (by reading, pressing End call again is safe: an End on an ended call changes nothing); a thread that the vessel no longer has answers 404 to every try, so the note comes back each time for as long as this tab still holds the call as live when the answer arrives; there is one slot for the End, so an End pressed in another live chat clears or replaces the End's note of this one; an answer that holds only the requested thread's `id` counts as that thread without the flag (the call is over here and there is no note), and one that holds only another thread's `id` is stored under that `id`, so the requested thread stays live and the note shows (the store keeps either answer, as on the base; by reading the vessel sends neither for this write; rejecting an incomplete thread is F99's, so PC gets no guard); if another tab ends the call and starts it again while he shows another chat, the old note is still there when he comes back; if a second crew member joins the chat, before or after the answer, the bar goes and a recorded note is hidden and kept, it can show again if the chat is 1:1 again while the call is still live here, it is cleared when the call is over, and no case of the contract's section 4 covers this; a failure that arrives after the view is unmounted is told nowhere (the camera still stops); a request that never ends shows nothing, and the focus that the natively disabled button held drops to the page, as today (both are amendments in the follow-ups below); and whether a screen reader speaks the note was not measured.
- **The files.** Production (1): `ProfileChatTab.tsx` (PC, 3,896 to 3,913 lines, +22 and -5: PC-1 to PC-6, six edits). Tests: 1 existing file changed, `ui/src/components/profile/__tests__/ProfileChatTab.callNotStarted.bf1200.test.tsx` (TA, 336 to 558 lines, +230 and -8: TA-1 to TA-5 change the header comment, the sentences (the constant `NOTE` becomes the table `NOTES`), the thread fixture `mkThread` (now in the shape of the vessel's `ChatThread.to_dict`, with both call keys of a Start), `expectNote` (which takes a kind, `'start'` by default) and `expectNoNote` (no note of either kind), and TA-6 adds at the end of the file a describe of 11 runs, E-1 to E-8, of which E-1 is a table of four, with its helpers): 24 runs in the file, from 13; no existing case changes its assertions and none is retired. Two paths in all, 252 insertions and 13 deletions (the slice commit `799c52b807835c13a18834e44200766d69110fc8`).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied PC-1 to PC-6 and TA-1 to TA-6 by hash. The orchestrator compared the hashes itself (status, digest, line endings and `git diff --cached --check`) and staged by path, and the code review compared the staged files again (2 of 2 equal): PC `674BFC5A91FC863A55823F74296AE6D6611D5600AC7D52AFB12DA8229D495AEA` (the base's is `59B1C9EFCA6C5047C25A8205AC15AB60C380C130730DE3C0F7832FE9DFFDA18D`) and TA `941AD9B5EF6A13FF8294AB3A998C8CA6E0F12A50CFFEA6D0C3A40D5EE1490B70` (the base's is `15FB57BB556BF022B59B2995D0145C71798852D9EE9ABC643B3CD6004947603D`), both with CRLF line endings. The block checker read the committed contract CLEAN on this branch's tree (6 production blocks, 6 test blocks, 1 tracker block, 13 SEARCH/REPLACE pairs, 16 mutation rows), and PC and TA are the same blobs (`4238adc73618d9c80063f5087e5bbf6e4def42af` and `1f938b5719f3260726fbeecfeda6791b44c1f2dd`) on this branch's base and at the tree of the contract's anchors (its `ui` tree is `da53dc918bcaae0d923baa7fe4a3358e42a4188e`, read at `003475975abb94fa543f584d6a7762ee4511a016`); of the 12 files of `ui` that changed between the two trees, none is PC, TA, `CallMenu.tsx`, `threadApi.ts` or the test helper `ad1378Routes`. The index tree at the pre-commit check was fd543f4906bd9b400a038d4aa66f351128daaaf6, and `git diff --cached --check` was clean.
- **Not changed,** as the contract's section 8 lists: the request and its body, and what TH returns; a confirmed End, the camera's stop and the greeting flag; the Start (its camera, its greeting, and its note's words, place and clearing); `CallMenu.tsx`, the call view, the group's button and the vessel.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue #2173 read before each step). Run definitions: **A** = TA, `ProfileChatTab.callNotStarted.bf1200.test.tsx` (24 runs: the 13 that the file held and the 11 of E-1 to E-8); **B** = the ten files of the contract's section 7, all in `ui/src/components/profile/__tests__/` (`ProfileChatTab.callGreeting.bf1023`, `ProfileChatTab.bf1027`, `ProfileChatTab.audioControl`, `ProfileChatTab.threadTranscript`, `ProfileChatTab.ad1062`, `ProfileChatTab.ad1075`, `ProfileChatTab.voicewave`, `ProfileChatTab.callStatus.ad1434`, `CallMenu.test` and `AgentProfilePanel.escape.ad1308s2`). **The base** is the tree of `1b96902d8` (a clean tree, `D:\ProbOS-worktrees\speech-hxi-red15`, whose `ui` tree `475844b7cc86` is this branch's base; the candidate's TA was copied over its tracked file for the red table, and restored by `git checkout` afterwards). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record) and, for `npx tsc -b`, the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1213` of the lane's files; the raw logs are named by the `log=` field of each record, under `C:\Users\seang\AppData\Local\Temp\hxi-capped\`). **The figures below are from runs on the final files:** PC and TA equal the oracle's `final` by sha256 (the orchestrator compared both with the oracle, the code review compared the staged files again, and every row of the campaign restored the file to its hash). Each run of the figures was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (14:35:19Z) | exit 0 (29.1 s, peak 1,560 MB) |
| The red table (TA over the base's code, 14:37:19Z) | **A: 24 runs, 8 failed and 16 passed**, exit 1 (7.0 s, peak 419 MB), with no hang, no `stderr \|` header and no `not wrapped in act` line; the 8 that fail are E-1 (its four runs), E-3, E-4, E-6 and E-7, each at its first `expectNote('end')` (TA:409, 429, 457, 501 and 519) with `Unable to find an element by: [data-testid="call-end-note"]`, as the contract's section 4 says; the 16 that pass on the base are the 13 runs that the file held and the three controls E-2, E-5 and E-8 (E-8 pins what the base does with the Start's note) |
| Green on the candidate (14:37:40Z) | **A 24 passed**, 0 `stderr \|` headers and 0 `not wrapped in act` lines (6.1 s, peak 436 MB) |
| B on the base (14:41:45Z) | **238 passed** (10 files; 32.6 s, peak 480 MB), 20 `stderr \|` headers and 2 `not wrapped in act` lines, both in `AgentProfilePanel.escape.ad1308s2.test.tsx` |
| B on the candidate (14:42:25Z) | **238 passed** (10 files; 32.4 s, peak 510 MB), each file's passed, failed and skipped counts equal to the base's (`AgentProfilePanel.escape.ad1308s2` 14, `CallMenu` 8, `ProfileChatTab.ad1062` 12, `ad1075` 7, `audioControl` 46, `bf1027` 23, `callGreeting.bf1023` 8, `callStatus.ad1434` 17, `threadTranscript` 92 and `voicewave` 11 passed; none failed or skipped), the same 20 headers and the same 2 act lines in the same file, so the candidate adds no act line (the contract reads these counts for a side effect of the new updater in the effect) |

### Campaign of record

The mutation campaign is the 16 rows of the contract's section 6 over a baseline of 24 runs (TA; every row runs that one file: `campaign-spec.json` holds 16 rows, 24 base runs, PC as the file that the rows change and TA as the test, which is its default). It runs one process at a time through the guarded wrapper (one worker, a memory cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f228`, at the contract's commit `5565b0d58` with the candidate's two files staged; the files equal the oracle: the runner's dry pass, with nothing run, read the 16 rows, found every `old` once in its file and passed its hash checks, and every record shows the file restored to its hash), each row a one-line `old` to `new` change of PC that the cases its cell names are to kill, each row preceded by a read of the coordination issue. **It ran once, as 17 runs (the baseline and 16 rows), the wrapper's processes starting from 14:44:14Z (the baseline) to 14:49:09Z (row 16) by the stamps in the names of their logs: the baseline passed 24 of 24, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap.** The record is `campaign-bf1213.json` in the lane's files (the runner's log is `campaign-run.log`). The last column names cases, and a case can stand for several failed runs (E-1 is a table of four and R-1 one of five). Row 1 never records the note, which is what the base does for the End: it fails E-1's four runs, E-3, E-4, E-6 and E-7, the eight of the red table; row 2 decides from the answer (`if (!updated)`): E-1 [still live] and E-5; row 3 drops the live check: E-5; row 4 keeps the End's note at a new press: E-3; row 5 lets the press of End clear the Start's note as well: E-8; row 6 lets the press of a Start clear the End's note: E-6; row 7 is BF-1200's rule for the Start (`if (meetingActive)`), which loses the End's note when he comes back to the live chat: E-4 and E-6 (it also fails E-7); row 8 clears the note when any call is over, not only its own thread's: E-6; row 9 never clears it: E-4 and E-7; row 10 clears it only when the call ends on screen: E-7; row 11 stops the camera only on a usable answer: E-1 (three of its runs) and E-6; rows 12 and 13 (the alert role dropped; the two sentences swapped) each fail 19 of the 24 runs, the runs that expect a note (the 5 that pass expect none), with E-1 and R-1 named; rows 14 to 16 tie the notes to their owners: row 14 shows the End's note on any chat: E-6; row 15 shows the Start's note for any crew member: S-1; row 16 shows it for any thread of that crew member: E-8 and S-2.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 24 runs | none (baseline) | none | 24 passed (24) | none |
| 1 | `ui/src/components/profile/ProfileChatTab.tsx` | E-1 [503], E-3 | 8 failed, 16 passed (24) | **E-1**, **E-3**, E-4, E-6, E-7 |
| 2 | `ui/src/components/profile/ProfileChatTab.tsx` | E-1 [still live], E-5 | 2 failed, 22 passed (24) | **E-1**, **E-5** |
| 3 | `ui/src/components/profile/ProfileChatTab.tsx` | E-5 | 1 failed, 23 passed (24) | **E-5** |
| 4 | `ui/src/components/profile/ProfileChatTab.tsx` | E-3 | 1 failed, 23 passed (24) | **E-3** |
| 5 | `ui/src/components/profile/ProfileChatTab.tsx` | E-8 | 1 failed, 23 passed (24) | **E-8** |
| 6 | `ui/src/components/profile/ProfileChatTab.tsx` | E-6 | 1 failed, 23 passed (24) | **E-6** |
| 7 | `ui/src/components/profile/ProfileChatTab.tsx` | E-4, E-6 | 3 failed, 21 passed (24) | **E-4**, **E-6**, E-7 |
| 8 | `ui/src/components/profile/ProfileChatTab.tsx` | E-6 | 1 failed, 23 passed (24) | **E-6** |
| 9 | `ui/src/components/profile/ProfileChatTab.tsx` | E-4, E-7 | 2 failed, 22 passed (24) | **E-4**, **E-7** |
| 10 | `ui/src/components/profile/ProfileChatTab.tsx` | E-7 | 1 failed, 23 passed (24) | **E-7** |
| 11 | `ui/src/components/profile/ProfileChatTab.tsx` | E-1 [503], E-6 | 4 failed, 20 passed (24) | **E-1**, **E-6** |
| 12 | `ui/src/components/profile/ProfileChatTab.tsx` | R-1 [Video 503], E-1 [503] | 19 failed, 5 passed (24) | C-1, **E-1**, E-3, E-4, E-6, E-7, E-8, L-1, **R-1**, S-1, S-2, T-1 |
| 13 | `ui/src/components/profile/ProfileChatTab.tsx` | R-1 [Video 503], E-1 [503] | 19 failed, 5 passed (24) | C-1, **E-1**, E-3, E-4, E-6, E-7, E-8, L-1, **R-1**, S-1, S-2, T-1 |
| 14 | `ui/src/components/profile/ProfileChatTab.tsx` | E-6 | 1 failed, 23 passed (24) | **E-6** |
| 15 | `ui/src/components/profile/ProfileChatTab.tsx` | S-1 | 1 failed, 23 passed (24) | **S-1** |
| 16 | `ui/src/components/profile/ProfileChatTab.tsx` | S-2, E-8 | 2 failed, 22 passed (24) | **E-8**, **S-2** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53165286798`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), on the draft pull request #2371 (opened at 16:17:04Z only for this CI run, so that the whole suite does not occupy the shared host) whose head is the batch branch `fix/bf-1211-bf-1212-bf-1213-the-hxi-batch-15-20270101` at `0445d0b8341091c542d8a4ffac56e92d355a1b74` (its `ui` subtree is `94ab162caa42830ff4288a648efa22d431a512b3`; against `origin/main` `9face592abba4494143e0fe1adebd77ea6799612` and its `ui` subtree `475844b7cc86e4200344dc5fef8d83300fc7e302`, nine `ui/` paths differ, the production and test paths of the three items). The job ran on GitHub's merge ref of that head into `origin/main` (`8f80007799de777179a216b4927abf1ba2eddc71`, made at 16:22Z over `9face592a`; its tree `6d502515e2346265e21b8600e1c45a62709854d6` is the head's own). **`npm run test` read 632 test files passed and 7,916 tests passed with 1 skipped (7,917 in all) in 412.71 s (Vitest's `Start at` 16:23:24), and `npm run build` ran its type check and the Vite build to the end (`built in 33.19s`): the job's conclusion is success (16:22:35Z to 16:31:15Z).** The base is the previous batch's measured suite on the same base `ui` subtree (`475844b7cc86`, the CI run of pull request #2369 at its final head: 631 files, 7,870 passed and 1 skipped); this batch adds 46 runs (BF-1211 15 runs in an existing file, BF-1212 20 runs in one new file, and BF-1213 11 runs in an existing file) and one file, and 631 + 1 files and 7,870 + 46 passed are the measured 632 and 7,916. No test failed. The retained record is `ci-ui-tests-b15.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path.

**The page.** The contract has no browser row (its section 4, "No browser row"): BF-1200's page measured this element, this style and this place in Chromium, with notes of two and three lines and the menu open, and its risk was the menu that opens below the note; End call opens none (while the call is live the bar's button opens no menu), so nothing from it can cover the note. The two browser specs that press End call (`ui/e2e/audio-output-control.spec.ts` and `ui/e2e/bf1027-one-call-speaker.spec.ts`) each get a 200 with the flag it was sent, so no End note is recorded there, and by the contract they need no run of their own. The new cases were tested in jsdom only; the contract's figures for the layout (two lines in a 480 px window, two or three in a 390 px one, and about 17 px more in the bar at three lines) are estimates, and it asks for no live check, because the case needs a vessel that refuses or loses the write.

### Review

- **Contract:** round 1 (six findings, one P2 and five P3; NOT READY; all six adopted as revision 1, in 43 hunks), round 2 (a delta review by the reviewer of round 1: two P3 text findings; NOT READY; adopted as revision 2, in 16 hunks that change no code and no test) and round 3 (a fresh reviewer: READY, no blocker and no size finding; its only finding concerned another slice's text); each reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run; the drafting by `claude-architect`, the revisions by the Architect and the orchestrator.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 8,721 bytes), run on the staged diff (index tree `fd543f4906bd9b400a038d4aa66f351128daaaf6`, which is the tree of the slice commit: nothing was repaired after it; no test, build, browser or server was started by the reviewer): **READY with no finding, `Size findings` 0**, and nothing to file, ordinary or injected-only. It verified, by reading and by read-only commands, the scope (exactly the 2 expected paths, +252 -13, `git diff --cached --check` clean, nothing unstaged), the hashes (candidate and base, 2 of 2 equal to `hashes.json`, and the index equal to the work tree), the 19 rows of the contract's tables in its section 2 (6 answer rows, 4 unchanged-behaviour rows and 9 note-event rows), the 16 `old` strings of the mutation table (once each in the staged PC), TA's counts (13 runs on the base, 6 + 5 + 2; 11 added, 7 + 4; 24 after; the new cases open with a premise), the four held answers (each released by `finally { await refuse(); }`), the thread fixture against the vessel's `to_dict` (14 keys of 14 equal), that PC gains no network call (0 sites) and no reference to the old `NOTE` constant remains (0), and, for the End handler, that `activeThreadId` and `isCallLiveNow` are declared before it and it reads the store at the time of the answer, that the effect's new line cannot loop (its update returns its input unless it clears, and the dependencies are unchanged), that `unconfirmedEnd === activeThreadId` is false for a chat without a thread (`null` against `undefined`), that E-8 keeps the late Start note and the Start still draws `call-start-note`, and that the End's slot has exactly three setter calls (the answer, the next press of End call, and the clearing by its own call). The consumer census was re-run and equals the contract's (51 files hold the import, 43 of them import the component, 7 read it as text and 2 pass it through; 36 import a host; 17 mock it, 15 of them as a replacement; 49 files are named `ProfileChatTab*.test.tsx`). The note's test ids are built with a template (`call-${callNote}-note`), so a literal search finds 0 lines and the wider `call-.*note` search finds 4 sites (PC's producer and 3 in TA), and no browser spec reads either note; of the 7 existing lines that name the End button, the presses through PC (in `audioControl`, `callGreeting.bf1023` and the two browser specs) get confirmed answers with the flag they were sent, and `CallMenu.test` renders the menu alone. The production enumeration of `setMeetingActive(` finds 4 sites (its definition, the 1:1 Start, the 1:1 End and the group's button), as the contract's section 5 says. Its reading predicted the eight failures on the base (E-1's four runs, E-3, E-4, E-6 and E-7, each at its first `expectNote('end')`) and the three green controls, which the red table above measured; it ran neither the type check nor any test.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates), as the contract's section 9 words them: **no new row**, and **two amendments** of existing rows. **An amendment of F502** (a request that never ends; the row stays as it is for the 1:1 Start and End): the End's handler does not stop the camera before the answer, so while an End hangs, a running camera goes on unless something else stops it: a camera control, or another tab's End that reaches this tab while the call is on screen (PC:1492-1500); after an End that was not confirmed, the camera is already off at the next try; and the repair of F502 can reuse the End's slot and its note. **An amendment of F334, evidence only** (the focus that a control drops when it becomes natively disabled): Call and End call are natively disabled while their write runs (CM:93, 119); by reading, the focus that End call held drops to the page, so that after a failed End he has to find the button again; not measured; searched in the dump: `CallMenu` on 4 lines (67, 191, 322, 331; none is a row about its focus while it is busy) and `call-end` on 0. Nothing for the main lane (vessel). Row F500 is repaired by this change, and it is ticked on #2034 after the merge. #2034 stays open.
