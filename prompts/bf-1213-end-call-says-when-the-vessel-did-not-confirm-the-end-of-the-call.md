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
