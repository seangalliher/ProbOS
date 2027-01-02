# BF-1219 -- The group header says when a rename, an add or a remove of a crew member, or its "Meeting ended" line did not go through

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01

**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2027-01-01, in three rounds of the contract review and the round-three brake. Revision 1 (43 hunks) after round 1 (seven findings of ordinary reach, two P2, four P3 and one P4, and two items, one injected-only and one of the fault alone): the clearing effect of GH-3 depends on `[thread, agents]`, because a rename's check also reads the crew list (a new case N-8 and a new mutation row 18; 25 runs, 633 files and 7,941 passed); the fixed-sleep helper `pass()` keeps the merged sibling's pattern, with a true comment; nine runs got their request premise; the sentences on two overlapping writes, on a late line and on the second post got their conditions; what counts as confirmed is stated for each of the five calls (a truthy body without an id counts for the line, recorded as a P4 follow-up row); and a 404 is no proof that nothing was stored. Revision 2 (20 hunks, comments and text only) after round 2 (five findings of the text, four P3 and one P4): the call note's wanted-state exception and the late line; a typed name that another waiting write can replace; the displayed-name fallback; the summary of the malformed answer; and row 18's explanation. Revision 3 (14 hunks, comments and text only) after round 3 (four findings of the text, three P3 and one P4) and the round-three brake, which the Architect decided as a rescope with the design line "holds", without a fourth round: the header that is unmounted and the one that draws nothing because its cached thread is gone (and a remove's note, which can be lost while the store does not hold the chat: a limit that the Architect found while repairing), the table's assumptions and the title that can be reopened, the nonempty callsigns of the name on screen, and the sidebar's other optimistic write. The production logic and the new tests are unchanged since revision 1; the comments of three production blocks (GH-3, GH-4 and GH-5) changed in revisions 2 and 3. After the code review of the built candidate (two findings of ordinary reach, one P3 and one P4, each verified against the code), the Architect made revision 4 (13 hunks): the Remove case of the existing file GroupChatHeader.a11y awaits its press (the new block TA-1, no assertion changed), and one comment of GH-5 and two sentences of the text say what the page shows and not that the typed name is held nowhere else; no production code line, no run of TW and no mutation row changed.

**Status:** revision 4, after round 1 of the code review of the built candidate: final
**Issue:** #2034 (F517 and F518). It stays open.
**Depends on:** BF-1212 (the header's first note), merged. Batch 17 is cut from the merge of batch 16.
**Tests:** 25 new runs in 1 new file. One existing case (two runs) now awaits its press (TA-1). No existing assertion changes.
**Tree of every anchor:** `HEAD:ui` = `94ab162caa42830ff4288a648efa22d431a512b3` (read at `7a197de60f82c0379c8677339084c57bd2aa8887`). Blob of GH: `230b34e762ee212d8274c964c48ad9c6f51db08d`. The orchestrator re-anchors on the tree the batch is built on, and records the sha256 of GH, TW and TA.

## 0. Scope

The header of a chat: its title, its crew strip, its add control and the line that follows an End. UI only.

**Short names:** **GH** `ui/src/components/profile/GroupChatHeader.tsx`; **TW** `ui/src/components/profile/__tests__/GroupChatHeader.otherWrites.bf1219.test.tsx`; **TA** `ui/src/components/profile/__tests__/GroupChatHeader.a11y.test.tsx`. Read only: **TG** `ui/src/components/profile/__tests__/GroupChatHeader.meetingWrites.bf1212.test.tsx`; **TH** `ui/src/components/sidebar/threadApi.ts`; **PC** `ui/src/components/profile/ProfileChatTab.tsx`. GH and TA change, TW is a new file, and TG, TH and PC do not change.

"A change" is a rename, an add or a remove that GH sends. A title that is empty or the stored one is not sent, so it clears no note. "The line" is the "Meeting ended" message in the chat. "The call note" is BF-1212's alert. "The write note" is the new one.

- **BF-1218** changes TH, PC and TG, which this change only reads. It gives `setMeetingActive` a deadline; no case here waits for one. **BF-1220** changes `AgentProfilePanel.tsx`.
- **Batch 16** shares no production or test file with this change. `git show --stat` of `20efc7fa5` and `049c62d08` lists four other files, and BF-1215's are `useSourceBindingsStore.ts` and its test.
- Every change edits the trackers `DECISIONS.md` and `PROGRESS.md`.

| Blocks | New runs | On the base | Mutation rows | Whole suite, this change alone on the read tree |
|---|---|---|---|---|
| GH-1 to GH-8, TW, TA-1 | 25 | 18 fail, 7 pass | 1 to 18 | 633 files, 7,941 passed, 1 skipped (predicted) |

## 1. Problem

- **A change that fails says nothing.** Each handler puts a confirmed answer in the store and does not say when there is none (GH:94-116). For these three writes TH gives `null` for an answer that is not OK, for a request that fails, and for a body that is not JSON or has no string `id` (TH:564-590, 707-746). The rename closes its editor before the request (GH:96), so the page no longer shows the typed name, and opening the editor again starts from the name on screen (GH:90).
- **A line whose post fails is lost.** `appendMessage` gives `null` for an answer that is not OK, for a request that fails and for a body that is not JSON (TH:764-775), and GH drops its result (GH:148-153).

**Reach.** Ordinary, by reading. PC mounts GH for every chat that has a thread (PC:2885). PC is the chat of the crew panel (`AgentProfilePanel.tsx:879`), of Compact (`CompactApp.tsx:277`) and of Mobile (`MobileShell.tsx:268`). Not measured in a browser.

| Control | What opens it |
|---|---|
| Rename | a click, Enter or Space on the title (GH:200-203). Enter or leaving the field sends it, unless it is empty or the stored title (GH:95-100, 177-179). Escape does not (GH:180) |
| Add | the add button, in every chat but the Captain's 1:1 home chat. That one opens the New Chat modal (GH:351-354) |
| Remove | the cross on a crew member's picture, shown on hover, focus or touch (GH:235-255) |
| The line | a confirmed End of a group call |

**What the vessel does, by reading** (`src/probos/routers/threads.py`, `src/probos/threads/__init__.py`)

| Answer | Rename (`:393-411`) | Add, remove (`:638-664`) | The line (`:457-603`) |
|---|---|---|---|
| 503, no thread store (`:38-42`) | nothing stored | nothing stored | nothing stored |
| 404, the thread is gone (`:649-650, 662-663` for an add and a remove) | nothing stored (`:394-395`) | gone before the write: nothing stored (store `:674-676, 1001-1003`). Gone between the commit and the read after it: the write had been stored (store `:685-689, 1012-1016`) | nothing stored (`:542-543`; store `:1535-1537`) |
| 500 before the commit | nothing stored: an open transaction is rolled back (store `:484-486`) | nothing stored: the same (store `:686-688, 1013-1015`) | nothing stored: the same (store `:1583-1585`) |
| 500 after the commit | stored: the thread is read again after it (`:400-410`) | stored: the same (store `:689, 1016`) | stored. Not expected: a failure of the live notice or of the project's time stamp is caught (store `:1398-1406`; `:550-561`) |
| OK, but lost or unreadable | stored | stored | stored |

So "did not confirm" is the most the page can say.

## 2. Solution

GH gets a second note slot with its own alert. A change that comes back unconfirmed puts its text there, unless the header already shows what he asked for. A line that comes back unconfirmed puts its text there in any case. Both need the header to be mounted still and the store to hold the chat (Limits). The call note, its slot and its clearing do not change.

**What counts as confirmed.** For a change, as today: an OK answer whose body has a string `id`. For the call button, as today: that, and the call state he asked for (GH:131). For the line, which GH did not check before: an OK answer whose body is JSON and not `null`, `false`, `0` or an empty string. Its `id` is not checked (TH:768-775; section 9, row 4).

**The texts**

- `The vessel did not confirm the new name "X".`
- `The vessel did not confirm adding Y.`
- `The vessel did not confirm removing Y.`
- `The vessel did not confirm the "Meeting ended" line.`

X is the name as he typed it, without the spaces around it. Y is the callsign, or the id if the page has no callsign for that agent.

**What the header shows.** In each row every request ends, no other write is waiting, he does nothing that the row does not say, the header stays mounted (but for row 12), and the thread and the crew list change only as the row says. The Limits cover the rest.

| Sequence | On the base | After this change |
|---|---|---|
| 1. A rename answered with 503, or a request that fails, while the header does not show that name | the old title | the old title and the note with the typed name; the failure does not open the editor again |
| 2. An add likewise | the picker closes | the picker closes, and the note names the crew member |
| 3. A remove likewise | the member stays | the member stays, and the note names him |
| 4. A change that is confirmed | the new state | the same, no write note |
| 5. A change is pressed while a write note shows | no write note | the note goes at once. If this change fails too, and the header does not show what it asked for, a note with this change's text shows |
| 6. A change fails, but the header already shows what he asked for | nothing | nothing |
| 7. After the note of a change, the header comes to show what he asked for | the new state | the note goes, and does not come back if that state is undone |
| 8. The title is opened and left unchanged, GH sends it, and it fails | nothing | nothing: the header shows that name already |
| 9. An End is confirmed and its line fails | nothing | the line's note. Nothing is posted again |
| 10. After 9 he presses the call button | no write note. If the press fails, the call note shows, unless the store already shows the wanted call state | the line's note goes at the press; the call note as on the base |
| 11. The note of a change shows and he presses the call button | no write note; the call note as in 10 | the write note stays at the press. If the press fails, the call note shows below it, unless the store already shows the wanted call state. If it is a confirmed End whose line fails, the line's note replaces the write note |
| 12. He opens another chat, or another tab of the crew panel | the call note goes with the header | both notes go with the header |

In 7 the state can come from a later read of the thread or the thread list, from the answer to another write or, for a rename, from a change of the crew list or from a rename in the sidebar, which is in the store before its answer (`ThreadSidebar.tsx:744`).

**Decisions**

- **A second slot.** One slot would let a call press take away a typed name.
- **Two alerts, not one line with two sentences.** In one alert, a change of the second sentence could make a screen reader repeat the first.
- **"Already shows it" uses the name on screen** (`chatDisplayName`), not the stored title. A locked title that holds text is shown as it is; a rename locks it. Otherwise the header shows the nonempty callsigns that the page has for the chat's crew; if there are none, the trimmed stored title, and `Chat` if that is empty. So the name on screen and the stored title can differ. That name can also change while the thread stays the same, so the clearing effect runs when the crew list changes too. For an add or a remove, "shows it" reads the thread's list of participants.
- **The line's note goes at the next call press or change.** GH does not read the chat's lines, so it cannot see that the line has come.
- **The line is not posted again.** The vessel can have stored it, and it has no check for a second copy: each post gets a new id (store `:1418-1420`).
- **No advice to try again.** The controls are the title, the strip and the add button, and the line has none. By reading, repeating a change that was stored does no harm if nothing else changed in between: a rename writes the same title, and adding a member who is there, or removing one who is not, changes nothing (store `:678, 1005`).

**Layout,** by reading, not measured in a browser.

- The write note is a child of the wrapping row with a whole line of its own (`flex: 0 0 100%`), like the call note, and stands above it. So no control moves. The chat below moves down by the note and the row's 8 px gap.
- The header has 24 px of side padding. By estimate one line holds about 60 characters in a 360 px window, 65 in a 390 px one and 80 in a 480 px one. The fixed texts fit in one line.
- A name has no length limit, in the page (GH:172-193) or at the vessel (`src/probos/routers/threads.py:74`). The note is at most 42 px high (three lines) and scrolls, as the title does (GH:212-213). A long word breaks (`overflowWrap: 'anywhere'`).
- React draws the name as text, so characters such as `<` are shown and not interpreted.
- The add picker opens over what is below the add button (`zIndex: 50`) and can cover the note while it is open. The end of an add closes it, as today, so it covers that add's note only if he opens it again afterwards.

### Limits

- **One write note at a time.** The next change clears it, also a typed name. A line that fails replaces it, and so does another change that was still waiting and fails, unless the header already shows what that change asked for.
- **Two writes that overlap.** The first can fail after a later one was confirmed. The note of a line then shows in any case, and the note of a change unless the header already shows what that press asked for. It is true of that press. If both fail, the note of the later failure replaces the other's, under the same condition. A line that fails after he has started the next call can show during that call, and also after that call has ended. Its note does not say which End it belongs to.
- **If only the line's answer was lost,** the chat can show the line while the note says that the vessel did not confirm it.
- **An OK answer to the line with a truthy JSON body without a string `id`** (for example `{}`) counts as confirmed (section 9, row 4).
- **A failure that arrives after the header has unmounted** is told nowhere, for example when he has opened another chat (PC:2885) or another tab of the crew panel (`AgentProfilePanel.tsx:872-879`).
- **While the store does not hold the chat,** a header that stays mounted draws nothing (GH:67), so no note shows. The note of a remove can be lost by that, because a chat that is not there has no members to show. Another note can show when the chat comes back.
- **A request that never ends** shows nothing. Only the call button's write gets a deadline (BF-1218).
- No cause is given. TH gives the same `null` for an answer that is not OK, for a request that fails and for a body that is not JSON; for a change, also for a body without a string `id`. A falsy JSON body in the answer to the line comes back as it is, and GH treats it like `null`.
- Whether a screen reader speaks the note was not measured.

### Rejected

- **Opening the editor again with the typed name.** It would take the focus from whatever he does by then.
- **Keeping the picker open after a failure.** The picker would cover the note.
- **The line's note in BF-1212's slot.** Its clearing effect is written for the call's state, and TG pins that slot for a failed line (TG:158-167).
- **A queue of notes.** It is not needed for writes that he makes one at a time.

## 3. The change

Each SEARCH occurs once in GH.

**GH-1.** The type.

```
<<<<<<< SEARCH
import { useStore } from '../../store/useStore';
=======
import { useStore, type AD791aChatThreadView } from '../../store/useStore';
>>>>>>> REPLACE
```

**GH-2.** The note's shape, and the line's note.

```
<<<<<<< SEARCH
interface GroupChatHeaderProps {
  threadId: string;
=======
/** BF-1219 (#2034 F517, F518): what the header says of another write that the vessel did not confirm. */
interface FailedWrite {
  text: string;
  /** Whether the header shows what he asked for when this is checked: after a failure, and when the thread or the crew list changes. */
  shown: () => boolean;
}
/** The header does not read the chat's lines, so it cannot see that this one has come. */
const LOST_LINE: FailedWrite = { text: 'The vessel did not confirm the "Meeting ended" line.', shown: () => false };

interface GroupChatHeaderProps {
  threadId: string;
>>>>>>> REPLACE
```

**GH-3.** The slot and its effect, above the early return.

```
<<<<<<< SEARCH
  useEffect(() => { setUnconfirmed((note) => ((note === 'start') === meetingActive ? null : note)); }, [meetingActive]);
=======
  useEffect(() => { setUnconfirmed((note) => ((note === 'start') === meetingActive ? null : note)); }, [meetingActive]);
  // BF-1219 (#2034 F517, F518): the last rename, add, remove or "Meeting ended" line that the vessel did not confirm. Cleared, not
  // hidden, at the next rename, add or remove that is sent, and when the header comes to show what it asked for. The name on screen
  // follows the crew list too, so this effect does as well. The line's note also goes at the next call press. Its own slot, so that
  // the press itself does not clear a name that he typed; a line, or another write still waiting, can replace it when it fails.
  const [failed, setFailed] = useState<FailedWrite | null>(null);
  useEffect(() => { setFailed((note) => (note?.shown() ? null : note)); }, [thread, agents]);
>>>>>>> REPLACE
```

**GH-4.** The helpers.

```
<<<<<<< SEARCH
  async function commitTitle() {
=======
  // BF-1219: a rename, an add or a remove. One that is not confirmed says so, unless the header already shows what it asked for.
  async function save(write: Promise<AD791aChatThreadView | null>, note: FailedWrite): Promise<void> {
    setFailed(null);
    const updated = await write;
    if (updated) setChatThread(updated);
    else if (!note.shown()) setFailed(note);
  }

  function nameOf(agentId: string): string {
    const callsign = agents.get(agentId)?.callsign;
    return callsign ? callsign : agentId;
  }

  // No members while the store does not hold the chat: a remove then counts as shown, and its note can be lost.
  const membersNow = (): string[] => useStore.getState().chatThreads.get(threadId)?.participants ?? [];

  async function commitTitle() {
>>>>>>> REPLACE
```

**GH-5.** The three handlers.

```
<<<<<<< SEARCH
    const updated = await patchThread(threadId, { title: next, title_locked: true });
    if (updated) setChatThread(updated);
  }

  async function handleAdd(agentId: string) {
    const updated = await addParticipant(threadId, agentId);
    if (updated) setChatThread(updated);
    setPickerOpen(false);
  }

  async function handleRemove(agentId: string) {
    const updated = await removeParticipant(threadId, agentId);
    if (updated) setChatThread(updated);
  }
=======
    await save(patchThread(threadId, { title: next, title_locked: true }), {
      // Include the submitted name because sending closes the editor.
      text: `The vessel did not confirm the new name "${next}".`,
      // The name on screen, not the stored title. A locked title with text is shown as it is. Otherwise the header shows the
      // nonempty callsigns that the page has for the chat's crew; if there are none, the trimmed stored title, then `Chat`.
      shown: () => {
        const { chatThreads, agents: crew } = useStore.getState();
        const now = chatThreads.get(threadId);
        return !!now && chatDisplayName(now, crew) === next;
      },
    });
  }

  async function handleAdd(agentId: string) {
    await save(addParticipant(threadId, agentId), {
      text: `The vessel did not confirm adding ${nameOf(agentId)}.`,
      shown: () => membersNow().includes(agentId),
    });
    setPickerOpen(false);
  }

  async function handleRemove(agentId: string) {
    await save(removeParticipant(threadId, agentId), {
      text: `The vessel did not confirm removing ${nameOf(agentId)}.`,
      shown: () => !membersNow().includes(agentId),
    });
  }
>>>>>>> REPLACE
```

**GH-6.** The comment that is no longer true.

```
<<<<<<< SEARCH
  // "Meeting ended" in the chat of a running meeting. A marker whose own post fails is lost without a word.
=======
  // "Meeting ended" in the chat of a running meeting. BF-1219: a marker whose own post is not confirmed shows a note.
>>>>>>> REPLACE
```

**GH-7.** The call button: a press clears the line's note, and a line that is not confirmed sets it.

```
<<<<<<< SEARCH
    setUnconfirmed(null); // BF-1212: a new press
=======
    setUnconfirmed(null); // BF-1212: a new press
    setFailed((note) => (note === LOST_LINE ? null : note)); // BF-1219: that line belonged to the End before
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    await appendMessage(threadId, {
      author_id: 'system',
      role: 'system',
      body: marker,
      metadata: { meeting_end: true, participant_count: n },
    });
  }
=======
    const posted = await appendMessage(threadId, {
      author_id: 'system',
      role: 'system',
      body: marker,
      metadata: { meeting_end: true, participant_count: n },
    });
    // BF-1219 (#2034 F518): said, and not posted again: the vessel can have stored it, and another post could then double the line.
    if (!posted) setFailed(LOST_LINE);
  }
>>>>>>> REPLACE
```

**GH-8.** The alert.

```
<<<<<<< SEARCH
      {/* BF-1212: last, and on a line of its own, so that no control moves. */}
=======
      {/* BF-1219: on a line of its own under the controls, so that none moves. A name has no length limit: it scrolls after three lines. */}
      {failed !== null && (
        <div
          role="alert" data-testid="group-write-note"
          style={{ flex: '0 0 100%', minWidth: 0, maxHeight: 42, overflowY: 'auto', color: '#e07060', fontSize: 11, lineHeight: '14px', overflowWrap: 'anywhere' }}
        >
          {failed.text}
        </div>
      )}
      {/* BF-1212: last, and on a line of its own, so that no control moves. */}
>>>>>>> REPLACE
```

**Source tests of GH.** One file reads GH as text, `GroupChatHeader.meeting.test.tsx:185-189`. It refuses call-audio names, and none is added. `singleEntry.guard.ad1308.test.ts` reads every source for the profile's initializer names, and none is added.

## 4. Tests

**Why a new file.** The cases need the real TH over real answers. TG has that, but it belongs to the call button and BF-1218 changes it.

**Its one double** is `fetch` (`ad1378Routes`), with a ledger of every request. The clock is real.

**TW.** A new file, `ui/src/components/profile/__tests__/GroupChatHeader.otherWrites.bf1219.test.tsx`:

```tsx
/** BF-1219 (#2034 F517, F518): the chat header says when the vessel did not confirm a rename, an add, a remove or the
 * "Meeting ended" line. The header, the stores and the thread requests are real, and so is the clock. There is one double:
 * `fetch` (`ad1378Routes`), which answers with the bodies of the vessel's `to_dict`, records every request and, in
 * `uninstallRoutes`, fails a case that asked for an unlisted one. An answer that a case holds back is given in its `finally`.
 * `GroupChatHeader.meetingWrites.bf1212.test.tsx` covers the call button's own note. */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import {
  installRoutes, uninstallRoutes, type InstalledRoutes, type RecordedCall, type RouteHandler, type RouteSpec,
} from '../../../__tests__/helpers/ad1378Routes';
import type { Agent } from '../../../store/types';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import { GroupChatHeader } from '../GroupChatHeader';

const T = 'bf1219-room';
const PATCH = `PATCH /api/threads/${T}`;
const ADD = `POST /api/threads/${T}/participants`;
const REMOVE = `DELETE /api/threads/${T}/participants/a1`;
const POST = `POST /api/threads/${T}/messages`;
/** Markup in the name: the note must show it as text. */
const NAME = 'Night <b>watch</b>';
const LINE_NOTE = 'The vessel did not confirm the "Meeting ended" line.';
const END_NOTE = 'The vessel did not confirm the end of the call. Press End call to try again.';
const LIVE = { meeting_active: true, meeting_started_after: 4 };

/** The requests, as `ledger()` gives them. */
const END = [PATCH, { meeting_active: false }];
const START = [PATCH, { meeting_active: true }];
const LINE = [POST, {
  author_id: 'system', role: 'system', body: 'Meeting ended — 2 participants: Vex, Bones.',
  metadata: { meeting_end: true, participant_count: 2 },
}];

type Write = 'rename' | 'add' | 'remove';
type Failure = '503' | 'no answer';
interface Shown { title: string | null; crew: Array<string | null> }
interface WriteCase {
  key: string;
  request: unknown;
  note: string;
  press: () => void;
  /** What the vessel makes of the thread. */
  done: (thread: AD791aChatThreadView) => AD791aChatThreadView;
  after: Shown;
}

const BEFORE: Shown = { title: 'Vex, Bones', crew: ['Participant Vex', 'Participant Bones'] };

function typeName(name: string): void {
  fireEvent.click(screen.getByTestId('group-chat-title'));
  const input = screen.getByTestId('group-chat-title-input');
  fireEvent.change(input, { target: { value: name } });
  fireEvent.keyDown(input, { key: 'Enter' });
}

const WRITES: Record<Write, WriteCase> = {
  rename: {
    key: PATCH,
    request: [PATCH, { title: NAME, title_locked: true }],
    note: `The vessel did not confirm the new name "${NAME}".`,
    press: () => { typeName(`  ${NAME} `); },
    done: (thread) => ({ ...thread, title: NAME, metadata: { ...thread.metadata, title_locked: true } }),
    after: { ...BEFORE, title: NAME },
  },
  add: {
    key: ADD,
    request: [ADD, { agent_id: 'a3' }],
    note: 'The vessel did not confirm adding Rix.',
    press: () => {
      fireEvent.click(screen.getByTestId('add-participant-button'));
      fireEvent.click(screen.getByTestId('add-participant-row')); // the only crew member who is not in the chat
    },
    done: (thread) => ({ ...thread, participants: [...thread.participants, 'a3'] }),
    after: { title: 'Vex, Bones, Rix', crew: [...BEFORE.crew, 'Participant Rix'] },
  },
  remove: {
    key: REMOVE,
    request: [REMOVE, undefined],
    note: 'The vessel did not confirm removing Vex.',
    press: () => {
      fireEvent.mouseEnter(screen.getByRole('group', { name: 'Participant Vex' }));
      fireEvent.click(screen.getByTestId('remove-participant-a1'));
    },
    done: (thread) => ({ ...thread, participants: thread.participants.filter((id) => id !== 'a1') }),
    after: { title: 'Bones', crew: ['Participant Bones'] },
  },
};
const ALL: Write[] = ['rename', 'add', 'remove'];

function mkAgent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
  } as Agent;
}

/** `ChatThread.to_dict` (`src/probos/threads/__init__.py:180-196`). */
function room(metadata: Record<string, unknown> = {}): AD791aChatThreadView {
  return {
    id: T, title: 'New group chat', participants: ['captain', 'a1', 'a2'], project_id: null, task_id: null,
    pinned: false, archived: false, personality_override: null, workspace_root: null,
    created_at: 1798761600, last_active_at: 1798761600, preprompt: null, model: null, metadata,
  };
}

const REFUSED: RouteSpec = { status: 503, body: { detail: 'Chat thread store not available' } };
const FAILURES: Record<Failure, RouteHandler> = {
  '503': REFUSED,
  'no answer': () => Promise.reject(new TypeError('Failed to fetch')),
};

let routes: InstalledRoutes;

function stored(): AD791aChatThreadView {
  const thread = useStore.getState().chatThreads.get(T);
  if (!thread) throw new Error('premise: the store holds the chat');
  return thread;
}

/** The vessel's answer to a PATCH it confirms. An End takes both call keys out. */
function patched(call: RecordedCall): RouteSpec {
  const body = call.body as { title?: string; meeting_active?: boolean };
  if (body.title !== undefined) return { body: WRITES.rename.done(stored()) };
  return { body: { ...stored(), metadata: body.meeting_active ? LIVE : {} } };
}
/** `ChatThreadMessage.to_dict` (`:209-218`). */
const appended = (call: RecordedCall): RouteSpec => ({
  body: { id: 'bf1219-line', thread_id: T, created_at: 1798761601, ...(call.body as Record<string, unknown>) },
});

const ledger = (): unknown[] => routes.calls.map((call) => [`${call.method} ${call.path}`, call.body]);

/** What the title and the strip show. */
function shown(): Shown {
  return {
    title: screen.getByTestId('group-chat-title').textContent,
    crew: within(screen.getByTestId('participant-strip')).getAllByRole('group', { name: /^Participant / })
      .map((member) => member.getAttribute('aria-label')),
  };
}

function open(live = false): void {
  useStore.setState({
    agents: new Map([['a1', mkAgent('a1', 'Vex')], ['a2', mkAgent('a2', 'Bones')], ['a3', mkAgent('a3', 'Rix')]]),
    chatThreads: new Map([[T, room(live ? LIVE : {})]]),
  });
  render(<GroupChatHeader threadId={T} />);
  expect(shown(), 'premise: the chat before the press').toEqual(BEFORE);
  expectNoNotes();
}

/** Ten turns of a zero-delay timer, as in the BF-1212 file: room for the double's answer and for a request that it starts. It proves
 * nothing by itself: each case checks the ledger for its request, and N-1 and L-1 see their note after the same wait. */
async function pass(): Promise<void> {
  await act(async () => {
    for (let turn = 0; turn < 10; turn += 1) await new Promise((resolve) => { setTimeout(resolve, 0); });
  });
}

async function press(write: Write): Promise<void> {
  WRITES[write].press();
  await pass();
}

async function pressCall(): Promise<void> {
  fireEvent.click(screen.getByTestId('meeting-toggle'));
  await pass();
}

/** The next answer of `key` waits until the returned function is called. */
function hold(key: string, answer: RouteSpec): () => Promise<void> {
  let release: () => void = () => {};
  const waiting = new Promise<RouteSpec>((resolve) => { release = () => { resolve(answer); }; });
  routes.route(key, () => waiting);
  return async () => {
    release();
    await pass();
  };
}

/** A later read of the thread reaches the store. */
function storeTakes(thread: AD791aChatThreadView): void {
  act(() => { useStore.getState().setChatThread(thread); });
}

function expectNote(text: string): void {
  const note = screen.getByTestId('group-write-note');
  expect(note.textContent).toBe(text);
  expect(note).toHaveAttribute('role', 'alert');
}

function expectNoNotes(): void {
  expect(screen.queryByTestId('group-write-note'), 'no write note').toBeNull();
  expect(screen.queryByTestId('group-call-note'), 'no call note').toBeNull();
}

function expectButton(live: boolean): void {
  expect(screen.getByTestId('meeting-toggle')).toHaveAttribute('aria-label', live ? 'End call' : 'Start call');
}

beforeEach(() => {
  useStore.setState(useStore.getInitialState(), true);
  routes = installRoutes({
    [PATCH]: patched,
    [ADD]: () => ({ body: WRITES.add.done(stored()) }),
    [REMOVE]: () => ({ body: WRITES.remove.done(stored()) }),
    [POST]: appended,
  });
});

afterEach(() => {
  cleanup();
  useStore.setState(useStore.getInitialState(), true);
  uninstallRoutes(routes);
});

describe('BF-1219: a rename, an add or a remove', () => {
  const FAILED: Array<[Write, Failure]> = ALL.flatMap((write): Array<[Write, Failure]> => [[write, '503'], [write, 'no answer']]);

  it.each(FAILED)('N-1 [%s %s] says what the vessel did not confirm', async (write, failure) => {
    routes.route(WRITES[write].key, FAILURES[failure]);
    open();
    await press(write);
    expect(ledger(), 'premise: one request was sent').toEqual([WRITES[write].request]);

    expectNote(WRITES[write].note);
    expect(screen.getByTestId('group-chat-header').lastElementChild, 'under the controls').toBe(screen.getByTestId('group-write-note'));
    expect(screen.queryByTestId('group-call-note')).toBeNull();
    expect(shown(), 'nothing was changed').toEqual(BEFORE);
    expect(screen.queryByTestId('group-chat-title-input'), 'the editor is closed').toBeNull();
    expect(screen.queryByTestId('add-participant-popover'), 'the picker is closed').toBeNull();
  });

  it.each(ALL)('N-2 [%s] a confirmed change shows no note', async (write) => {
    open();
    await press(write);

    expect(ledger()).toEqual([WRITES[write].request]);
    expect(shown()).toEqual(WRITES[write].after);
    expect(screen.queryByTestId('add-participant-popover')).toBeNull();
    expectNoNotes();
  });

  it.each(ALL)('N-3 [%s] says nothing when the header shows it by the time the answer fails', async (write) => {
    open();
    const give = hold(WRITES[write].key, REFUSED);
    try {
      await press(write);
      expect(ledger(), 'premise: the request is waiting').toEqual([WRITES[write].request]);
      storeTakes(WRITES[write].done(stored()));
      expect(shown(), 'premise: the header shows it').toEqual(WRITES[write].after);
    } finally {
      await give();
    }
    expectNoNotes();
    expect(shown()).toEqual(WRITES[write].after);
    expect(ledger()).toEqual([WRITES[write].request]);
  });

  it.each(ALL)('N-4 [%s] the note goes when the header shows it, and stays away when that is undone', async (write) => {
    routes.route(WRITES[write].key, REFUSED);
    open();
    await press(write);
    expect(ledger(), 'premise: one request was sent').toEqual([WRITES[write].request]);
    expectNote(WRITES[write].note);

    storeTakes(WRITES[write].done(stored()));
    expect(shown(), 'premise: the header shows it').toEqual(WRITES[write].after);
    expectNoNotes();

    storeTakes(room());
    expect(shown(), 'premise: it was undone').toEqual(BEFORE);
    expectNoNotes();
    expect(ledger()).toEqual([WRITES[write].request]);
  });

  it.each(ALL)('N-5 [%s] the note goes at the next try and comes back if that one fails too', async (write) => {
    routes.route(WRITES[write].key, REFUSED);
    open();
    await press(write);
    expect(ledger(), 'premise: one request was sent').toEqual([WRITES[write].request]);
    expectNote(WRITES[write].note);

    const give = hold(WRITES[write].key, REFUSED);
    try {
      await press(write);
      expect(ledger(), 'premise: the second try is waiting').toEqual([WRITES[write].request, WRITES[write].request]);
      expectNoNotes();
    } finally {
      await give();
    }
    expectNote(WRITES[write].note);
  });

  it('N-6 one note at a time: the last failure', async () => {
    routes.route(PATCH, REFUSED);
    routes.route(REMOVE, REFUSED);
    open();
    await press('rename');
    expect(ledger(), 'premise: the rename was sent').toEqual([WRITES.rename.request]);
    expectNote(WRITES.rename.note);

    await press('remove');
    expect(ledger()).toEqual([WRITES.rename.request, WRITES.remove.request]);
    expect(screen.getAllByRole('alert')).toHaveLength(1);
    expectNote(WRITES.remove.note);
  });

  it('N-7 a title that was opened and left as it was says nothing', async () => {
    routes.route(PATCH, REFUSED);
    open();
    typeName('Vex, Bones');
    await pass();

    expect(ledger(), 'premise: the stored title is another one, so a request was sent')
      .toEqual([[PATCH, { title: 'Vex, Bones', title_locked: true }]]);
    expect(shown()).toEqual(BEFORE);
    expectNoNotes();
  });

  it('N-8 the note of a rename goes when the crew list makes the header show that name', async () => {
    routes.route(PATCH, REFUSED);
    open();
    typeName('Vex, Doc');
    await pass();
    expect(ledger(), 'premise: one request was sent').toEqual([[PATCH, { title: 'Vex, Doc', title_locked: true }]]);
    expectNote('The vessel did not confirm the new name "Vex, Doc".');

    const thread = stored();
    act(() => {
      useStore.setState((state) => ({ agents: new Map(state.agents).set('a2', mkAgent('a2', 'Doc')) })); // a later crew list
    });
    expect(stored(), 'premise: the thread is the same object').toBe(thread);
    expect(shown(), 'premise: the header shows it').toEqual({ title: 'Vex, Doc', crew: ['Participant Vex', 'Participant Doc'] });
    expectNoNotes();
  });
});

describe('BF-1219: the "Meeting ended" line', () => {
  it.each(['503', 'no answer'] as const)('L-1 [%s] a line that is not confirmed is said and not posted again', async (failure) => {
    routes.route(POST, FAILURES[failure]);
    open(true);
    await pressCall();
    expect(ledger(), 'one End and one line').toEqual([END, LINE]);
    expectButton(false);

    expectNote(LINE_NOTE);
    expect(screen.queryByTestId('group-call-note'), 'the End itself is confirmed').toBeNull();

    storeTakes({ ...stored(), last_active_at: 1798761700 });
    expectNote(LINE_NOTE);
    expect(ledger()).toEqual([END, LINE]);
  });

  it('L-2 its note goes at the next call press', async () => {
    routes.route(POST, REFUSED);
    open(true);
    await pressCall();
    expect(ledger(), 'premise: one End and one line').toEqual([END, LINE]);
    expectNote(LINE_NOTE);

    const give = hold(PATCH, { body: room(LIVE) });
    try {
      await pressCall();
      expect(ledger(), 'premise: the Start is waiting').toEqual([END, LINE, START]);
      expectNoNotes();
    } finally {
      await give();
    }
    expectButton(true);
    expectNoNotes();
    expect(ledger()).toEqual([END, LINE, START]);
  });

  it('B-1 the two notes stand side by side, and each goes for its own reason', async () => {
    routes.route(PATCH, REFUSED);
    open(true);
    await press('rename');
    expect(ledger(), 'premise: the rename was sent').toEqual([WRITES.rename.request]);
    expectNote(WRITES.rename.note);

    await pressCall();
    expect(ledger(), 'premise: both were sent, and no line').toEqual([WRITES.rename.request, END]);
    expectNote(WRITES.rename.note);
    const callNote = screen.getByTestId('group-call-note');
    expect(callNote.textContent).toBe(END_NOTE);
    expect(callNote.previousElementSibling, 'the call note stays last').toBe(screen.getByTestId('group-write-note'));

    routes.route(PATCH, patched);
    await press('rename');
    expect(shown()).toEqual(WRITES.rename.after);
    expect(screen.queryByTestId('group-write-note')).toBeNull();
    expect(screen.getByTestId('group-call-note').textContent).toBe(END_NOTE);
    expect(ledger()).toEqual([WRITES.rename.request, END, WRITES.rename.request]);
  });
});
```

| Case | On the base: the first failing assertion |
|---|---|
| N-1 (six runs) | `expectNote` after the premise: no `group-write-note` |
| N-4 (three), N-5 (three), N-6, N-8, L-2, B-1 | the first `expectNote`, after the ledger premise, which passes |
| L-1 (two runs) | the first `expectNote`, after the ledger and the button |
| N-2 (three), N-3 (three), N-7 | none: they pass, and guard what stays |

- **Held answers.** N-3, N-5 and L-2 hold one in each run and give it in a `finally`. Nothing stands between the hold and its `try`.
- **The wait.** `pass` is the helper of TG. It gives turns and proves nothing by itself. Each case shows in the ledger that its request was sent. N-3 and N-7 then find no note after a 503; N-1 sees the note of the same answer after the same wait, and mutation row 2 draws it in N-3 and N-7.
- **Timers.** GH and its four requests start none on the read tree. The only ones are the zero-delay ones of `pass`. BF-1218 adds a deadline to the call button's write, which each answer clears. L-2 settles its held answer at once.
- **Focus.** No case asserts it. H-1 of TG covers the picker's focus return.

**TA-1.** The existing Remove case (two runs) awaits its press. Its name, its runs and its assertions stay.

```
<<<<<<< SEARCH
import { render, screen, fireEvent, cleanup } from '@testing-library/react';
=======
import { act, render, screen, fireEvent, cleanup } from '@testing-library/react';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    fireEvent.click(screen.getByRole('button', { name: 'remove Vex' }));
=======
    // BF-1219: this double confirms nothing, so the header sets its note after the press; the awaited act covers it.
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'remove Vex' })); });
>>>>>>> REPLACE
```

- **Why.** The double of `removeParticipant` gives `undefined` and the store still holds the member, so GH now sets its note in a microtask after the press. Without the edit that update falls outside `act`. On the base this press made no update.
- **Why it is enough,** by reading (React 19.2.4, Testing Library 16.3.2). `save` awaits a value that is already there, so it goes on in the first microtask after the press. The async `act` closes its scope in a later one (`react.development.js:839-849`), and React reports an update only while no such scope is open (`react-dom-client.development.js:18754-18763`).
- **No other existing test needs it,** by reading. In `GroupChatHeader.test` each write is confirmed. In `GroupChatHeader.meeting` the line gets `undefined`, but the case is then in `waitFor`, which turns React's report off and lets the waiting microtasks run first (`pure.js:83-101`). In `GroupChatHeader.transcript` the post gives `{}`. In TG each write settles in its own `act`. The cases of `innerLayers.focusReturn.ad1308s3a` and `NewChatModal.presenter.ad1308s3b` only open the picker or the New Chat modal from the header.
- **Tests that draw GH through PC:** `rg -n "group-chat-title|add-participant-button|remove-participant-|meeting-toggle|Rename room|add participant|remove Vex" ui/src --glob "*.test.tsx"` finds, beside the seven files below, one press, `ProfileChatTab.bf1027.test.tsx:708`, a confirmed Start inside `act`. Its three lines in `ProfileChatTab.groupReplyIdentity.test.tsx` are the name of a scenario that writes the store in `act`.

**The test files that import GH** (`rg -n "GroupChatHeader'" ui/src`, the import lines): seven on the base. PC is the only production importer.

| File | Runs | What it says about these writes |
|---|---|---|
| `GroupChatHeader.test` | 9 | a confirmed rename, add and remove, and an empty title. Replaces TH |
| `GroupChatHeader.meeting` | 11 | the call button. Its `appendMessage` gives `undefined`, so its End case now sets the line's note, which it does not check |
| TA | 6 | the title and the strip as controls. Its Remove gets `undefined`, so its two runs now also set the write note, which they do not check (TA-1) |
| `GroupChatHeader.transcript` | 4 | the line, always posted |
| TG | 20 | the call note. E-2 [line refused] now also draws the line's note. Its assertions look at the call note only, so they hold |
| `innerLayers.focusReturn.ad1308s3a` | 15 | the focus return of the picker and the modal |
| `ui/src/components/chats/__tests__/NewChatModal.presenter.ad1308s3b` | 9 | the conversion modal |

**No browser row.** The alert is text on a line of its own in a wrapping row, as the call note is, and its height limit and scroll are the title's own (GH:212-213). jsdom shows when it appears and what it says. Six browser specs name the header's controls: `rg -n "group-chat-title|add-participant-button|remove-participant-|group-chat-header|meeting-toggle|GroupChatHeader" ui/e2e` gives 17 lines in 7 files, one of them a comment in `_helpers.ts`. Only `conversation-viewport.spec.ts:1150-1153` renames in the header, and its stub confirms it (`:818-823`). `add-people.spec.ts` and `group-chat-open.spec.ts` read the header. None makes one of these writes fail, so none needs a run of its own here.

## 5. Enumeration

**The class:** a write of GH whose failure the page does not show. **Search:** `await ` in GH, five lines on the base.

| Write | Verdict |
|---|---|
| `patchThread`, `addParticipant`, `removeParticipant` (GH:103, 108, 114) | repaired here |
| `appendMessage` (GH:148) | repaired here |
| `setMeetingActive` (GH:130) | repaired by BF-1212 |

**The same functions elsewhere,** tests left out: `patchThread` in `ThreadSidebar.tsx:746, 765, 776, 942` (section 9), and `addParticipant` in `ChatsPanel.tsx:389`. `removeParticipant` and `appendMessage` have no other caller.

## 6. Mutation table

18 rows, all in GH. Each `old` occurs once in the final file. Killers are by reading: each named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | GH | `else if (!note.shown()) setFailed(note);` | `else void note;` | N-1 [rename 503], N-1 [add 503], N-1 [remove 503] |
| 2 | GH | `else if (!note.shown()) setFailed(note);` | `else setFailed(note);` | N-3 [rename], N-3 [add], N-3 [remove], N-7 |
| 3 | GH | `setFailed(null);` | (none) | N-5 [rename], N-5 [add], N-5 [remove] |
| 4 | GH | `useEffect(() => { setFailed((note) => (note?.shown() ? null : note)); }, [thread, agents]);` | (none) | N-4 [rename], N-4 [add], N-4 [remove], N-8 |
| 5 | GH | `if (!posted) setFailed(LOST_LINE);` | `void posted;` | L-1 [503], L-1 [no answer], L-2 |
| 6 | GH | `if (!posted) setFailed(LOST_LINE);` | `if (!posted) { setFailed(LOST_LINE); await appendMessage(threadId, { author_id: 'system', role: 'system', body: marker }); }` | L-1 [503], L-1 [no answer] |
| 7 | GH | `setFailed((note) => (note === LOST_LINE ? null : note));` | (none) | L-2 |
| 8 | GH | `setFailed((note) => (note === LOST_LINE ? null : note));` | `setFailed(null);` | B-1 |
| 9 | GH | `shown: () => false` | `shown: () => true` | L-1 [503], L-1 [no answer] |
| 10 | GH | `the new name "${next}"` | `the new name "${currentTitle}"` | N-1 [rename 503], B-1 |
| 11 | GH | `did not confirm adding ${nameOf(agentId)}` | `did not confirm adding ${agentId}` | N-1 [add 503] |
| 12 | GH | `did not confirm removing ${nameOf(agentId)}` | `did not confirm adding ${nameOf(agentId)}` | N-1 [remove 503], N-6 |
| 13 | GH | `chatDisplayName(now, crew) === next` | `now.title === next` | N-7 |
| 14 | GH | `shown: () => membersNow().includes(agentId),` | `shown: () => false,` | N-3 [add], N-4 [add] |
| 15 | GH | `shown: () => !membersNow().includes(agentId),` | `shown: () => false,` | N-3 [remove], N-4 [remove] |
| 16 | GH | `role="alert" data-testid="group-write-note"` | `data-testid="group-write-note"` | N-1 [rename 503], L-1 [503] |
| 17 | GH | `setPickerOpen(false);` | (none) | N-1 [add 503], N-2 [add] |
| 18 | GH | `[thread, agents]` | `[thread]` | N-8 |

- **Row 1** is the base for the three changes and **row 5** for the line. **Row 13** compares the stored title. **Row 18** is the effect that does not react to crew-only changes.
- **Bounded.** No row adds a dependency to an effect or changes a public signature. Row 4 removes an effect, and row 18 takes one dependency from it, so it runs less often. The effect's own write changes neither the thread nor the crew list, so it cannot start itself again. Row 6 adds one request after a failed post, and nothing follows it. So none can loop.
- **Not in the table.** The place of the two hooks above the early return is guarded by H-1 of TG, which Run B runs. The note's style is not asserted, because jsdom has no layout.

The campaign runs once, on the reviewed tree. Its baseline, and every row, is TW (25 runs). Record the base tree and the sha256 of GH and TW.

## 7. Milestones

One Builder delegation, about 12 tool calls; stop and report at 18. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in GH, or in the route helper, since the tree in the header goes to the Architect. BF-1218's hunks in TH and TG are expected.
2. **Applies all blocks** in a scratch tree, records the three sha256 (GH, TW, TA), and runs `npx tsc -b`, M1 and M2. A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of Run B.

| Run | Files |
|---|---|
| A (1) | TW |
| B (8) | the seven test files of section 4, and `ui/src/components/profile/__tests__/ProfileChatTab.bf1027.test.tsx` (23), which draws GH through PC |

Run B is 97 runs on the read tree, predicted, and 100 once BF-1218 is in (TG 23).

Each run is guarded: one worker, the lane's memory cap and time limit. Count the `not wrapped in act` lines of each file in both streams, on the base and on the candidate. TW is expected to read 0. TA, with TA-1 on the candidate and without it on the base, is expected to read the same on both, or lower on the candidate. More than 0 in TW, or a rise in any other file, TA included, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TW on the base; Run A | 25 run, 18 fail and 7 pass, each failure at the assertion of section 4, no hang |
| M2 | GH-1 to GH-8 and TA-1; Runs A and B | A 25 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 18 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The requests, their bodies and what TH returns.
- A change or a line that the vessel confirms.
- The call note, its words, its clearing and its place as the header's last child.
- When the editor and the picker close.
- The New Chat modal of the 1:1 home chat, the sidebar and the vessel.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F517 and F518.

**New rows for #2034.** All are pre-existing and by reading.

1. **(P3, ordinary reach: the vessel refuses the write or the request fails; size: small.)** **Renaming, pinning, archiving or moving a chat in the sidebar shows the change as done when its write failed.**
   - `ThreadSidebar.tsx` writes the change into the store before the request (`:744, 763, 775, 941`) and does nothing on `null` (`:746-747, 765-766, 776, 942-943`). So the failure does not put the old state back, and the wrong one stays until something else replaces it, for example the read of the list when a sidebar mounts (`:592-596`).
   - It is not an amendment of F517. The header stays on the old state, and the sidebar shows a state that was not confirmed, so the repair also has to put the old state back.
   - **Owner:** the HXI lane. Searched in the dump: `handleRenameSubmit`, `handleTogglePin`, `handleArchive`, `handleMoveToProjectPick`, `ctx-rename`, `Optimistic update`: 0 each. `patchThread`: 4 lines (383, 408, 409: an answer that holds only an `id`; 4033: F517). `ThreadSidebar`: 12 lines, none about these four writes.
2. **(P3, ordinary reach: each use of the menu item; size: small.)** **"None (unparent)" does not take a chat out of its project.**
   - The menu sends `project_id: null` (`MoveToProjectMenu.tsx:96-98`; `ThreadSidebar.tsx:942`). The vessel reads `null` as "not sent": `update_thread` writes only values that are not `None` (`src/probos/threads/__init__.py:406-419`). It answers OK with the old project, and the page puts the chat back.
   - **Owner:** the main lane. The vessel has to tell a `null` that was sent from a field that was not. Searched in the dump, without case: `out of its project`, `Unfiled`, `ungrouped`, `MoveToProjectMenu`: 0 each. `Move to project`: 2 lines (470, 471), about deleting a project. A search of the GitHub issues for it found none.
3. **(P4, ordinary reach; size: small.)** **Opening the title of a chat that was never renamed, and leaving it unchanged, can fix its name.**
   - The editor starts with the name on screen (GH:90), in such a chat the nonempty callsigns that the page has for its crew, if there are any. If that name differs from the stored title, as after a member was added, Enter or a click elsewhere sends it as the chat's locked title (GH:99-103). Once the vessel has stored it, the name no longer follows the crew. In the same chat, typing the stored title exactly does nothing (GH:100).
   - **Owner:** the HXI lane. Searched in the dump: `beginEdit`, `currentTitle`: 0 each. `title_locked`: 1 line (383, the row of `patchThread`). `chatDisplayName`: 2 lines (361, 560), about Compact's title bar and a body without a title.
4. **(P4, injected-only: the vessel's own answer always holds the `id`; size: small.)** **The answer to the "Meeting ended" line is not checked for its `id`: an OK answer with a truthy JSON body without a string `id` (for example `{}`) counts as confirmed.**
   - `appendMessage` gives the parsed body without looking for an `id` (`threadApi.ts:769-771`), which the four thread writes do look for (`:586, 720, 742`). The header tests only that the result is truthy, so `{}` shows no note, while `null`, `false`, `0` and an empty string show it. By reading, the vessel answers with the message's own dictionary, and that always holds its `id` (`src/probos/routers/threads.py:603`; `src/probos/threads/__init__.py:209-218`).
   - It is not an amendment of F518, which is about a `null` result and is closed by this change. The repair is one condition in `threadApi.ts` and a case with such a body.
   - **Owner:** the HXI lane. Searched in the dump: `appendMessage`: 3 lines (1332 and 1560: its token header; 4039: F518). `typeof data.id`: 2 lines (383, 408: the answer to a rename that holds only an `id`). `acknowledgement is not checked`: 0.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. For every row of section 2's table, the header does what the row says, on the base and on the candidate.
2. Each of the four writes that comes back unconfirmed (section 2) while the header is mounted and the store holds the chat shows its own text; a change does so only if the header does not already show what it asked for. GH sends no write a second time by itself.
3. A write note goes at the next change. The note of a change also goes when the header comes to show what it asked for, by a change of the thread or of the crew list. A note that was cleared does not come back by itself. The line's note also goes at the next call press. No other write note goes at that press itself, but a line, or a change that was still waiting, can replace it when it fails.
4. The call note behaves as in BF-1212, and TG passes without an edit.
5. Both hooks stand above the early return, and the effect cannot start itself again.
6. The 18 red runs fail on the base at the named assertion, after their request premise. No run makes a request that is not listed, and none leaves a held answer behind.
7. The files compile under `strict`, and each `old` of section 6 occurs once in the final file.
8. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1219, in the lane's range BF-1218 to BF-1223 (claimed on #2173 in `8290360931`). The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt, in ASCII. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1219 -- The group header says when a rename, an add or a remove of a crew member, or its "Meeting ended" line did not go through (<date>, #2034 F517 and F518)
- **The rule.** A rename, an add, a remove or a "Meeting ended" line that comes back unconfirmed shows an alert under the controls, while the chat header is mounted and the page's store holds the chat. It names the new name, the crew member or the line. The note of a rename holds the typed name, because sending it closes the editor.
- **When it says nothing.** For a rename, an add or a remove: if the header already shows what he asked for. For a rename that is the name on screen, not the stored title. A locked title with text is shown as it is. Otherwise the header shows the nonempty callsigns that the page has for the chat's crew; if there are none, the trimmed stored title, then "Chat".
- **When the note goes.** At the next rename, add or remove that is sent; an empty title or the stored one is not sent. The note of a rename, an add or a remove also goes when the header comes to show what it asked for; for a rename, a change of the crew list can do that too. The note of the line also goes at the next press of the call button. Each note is gone once he opens another chat.
- **Two alerts.** The call button keeps its own note. So a call press itself does not clear a name that he typed. A line that fails after an End can replace it, and so can another rename, add or remove that was still waiting and fails.
- **The line is not posted again.** The vessel can have stored it, and another post could then double the line.
- **What it does not cover.** There is one such note at a time: the next rename, add or remove that is sent clears it, and a later failure can replace it. It gives no cause. A request that never ends shows nothing. A failure that arrives after the header has unmounted, as when he has opened another chat, is told nowhere. While the page's store does not hold the chat, the header draws nothing, and the note of a remove can be lost. If only the answer to the line was lost, the chat can show the line beside the note. The sidebar shows its own renames, pins, archives and moves as done when their write failed.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), in ASCII, with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1219 (<date>), #2034 -- The group header says when a rename, an add or a remove of a crew member, or its "Meeting ended" line did not go through.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: the four new rows of section 9, each with its priority, its reach and its owner.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0. Neither heading holds a status word of its parser (`:137-143`).
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: the chat header says when a change did not go through`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1219: the group header says when a rename, an add, a remove or its "Meeting ended" line did not go through (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1219 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In the header of a chat, renaming it or adding or removing a crew member said nothing when the vessel did not confirm it. The same was true of the "Meeting ended" line after a call.
  - Now a line under the controls says what was not confirmed. For a rename, an add or a remove it shows only if the header does not already show what he asked for. For a rename it holds the name he typed.
  - It goes at the next rename, add or remove that is sent, when the header comes to show the name or the crew he asked for, or when he opens another chat. The one about "Meeting ended" also goes at the next press of the call button.
  - What it does not do: it shows one such message at a time, so a later failure can replace it, and it gives no cause. A request that never gets an answer shows nothing, and neither does a failure that arrives after he has opened another chat. "Meeting ended" is not written again, because the vessel can have stored it.
  - Tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite with this change alone on the read tree, predicted: **633** files, **7,941** passed, 1 skipped (the measured base: 632 files, 7,916 passed, 1 skipped). On the batch tree, add 1 file and 25 passed to its own base, which the orchestrator measures again.

**The Captain:** no live check. The case needs a vessel that refuses or loses the write.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 18 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but GH, TW, TA (TA-1 only), this prompt and the trackers of section 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: BF-1212's alert, its colour, its place in the row, its clear-and-not-hide rule and its check of the store. **External.** None searched: this is our own request and its answer.

**Blind spots that the rows do not name**

- The page no longer shows the typed name once the editor closes.
- The stored title and the name on screen can differ, so a title that was only opened can send a rename (N-7).
- The name on screen can change with the crew list while the thread stays the same (N-8; found by the contract review).
- The wanted state can arrive before the failure does (N-3).
- BF-1212's tests expect the call note to be the last child, which fixes the order of the two (B-1).

## 15. Verified Against Codebase (2027-01-01, tree `7a197de60`)

| Claim | Line |
|---|---|
| the early return; the call note's slot and effect | GH:67; 62-63 |
| the handlers; the call handler; the line's post | GH:94-116; 127-154; 148-153 |
| the title, the strip, the add control, the call note | GH:171-220; 223-276; 345-384; 385-393 |
| what gives `null` | TH:564-590, 707-746, 764-775 |
| the picker leaves out members and expects nothing back | `AddParticipantPopover.tsx:19, 41-56, 101, 154` |
| the name on screen | `ui/src/components/chats/chatFilters.ts:95-103` |
| the store replaces the whole thread | `ui/src/store/useStore.ts:2488-2492` |
| a snapshot replaces the crew list, and that write does not touch the threads | `ui/src/store/useStore.ts:3475-3529` |
| the vessel's routes | `src/probos/routers/threads.py:38-42, 372-425, 457-603, 638-664` |
| the vessel's writes | `src/probos/threads/__init__.py:447-486, 658-689, 985-1016, 1408-1427, 1528-1597` |
| the live call state is reset before each test | `ui/src/test/setup.ts:34-41` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| GH is mounted once | `from './GroupChatHeader'` over `ui/src` | PC:84, drawn at PC:2885 |
| the new names are free | `group-write-note`, `FailedWrite`, `LOST_LINE` over `ui`, `prompts` and the trackers; `setFailed`, `membersNow`, `nameOf` in GH | 0 each |
| the SEARCH texts occur once | each anchor line in GH | 8, 26, 63, 94, 103-116, 126, 129, 148, 385 |
| the number is not used | `BF-1219` and `bf1219` over the tree's `.md`, `.ts`, `.tsx` and `.py` files; `git log --all --grep=BF-1219` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V` and `^# ProbOS Progress` | `DECISIONS.md:11`; `PROGRESS.md:1` |

Not run for this prompt: any test, build, type check, block checker or browser.

## Build notes

Built on 2027-01-01 and 2027-01-02 (clock times below are UTC, written with `Z`, and a date goes with the time where it matters), in the work tree `D:\ProbOS-worktrees\speech-hxi-f235` on the branch `fix/bf-1219-the-group-header-says-when-a-rename-an-add-or-a-remove-of-a-crew-member-or-its-meeting-ended-line-did-not-go-through-20270101`, cut from `2dde57967d8ae35a6a30fe2e7f42ecd10d3f14e3` (`2dde57967`: the merge of batch 15's pull request #2371 into `origin/main` at 2027-01-01 18:49:02Z; its `ui` tree is `94ab162caa42830ff4288a648efa22d431a512b3`, the `ui` tree that this contract anchors on: its "Tree of every anchor" line says that it was read at `7a197de60f82c0379c8677339084c57bd2aa8887`, batch 15's gated head, whose `ui` tree is the same), and merged, with the batch's other two slices (BF-1218, BF-1219 and BF-1220 are its three), into the batch branch `fix/bf-1218-bf-1219-bf-1220-the-hxi-batch-17-20270101`, cut from `af9061e51ef53b6971c0b23a80ca1155dac4f9c7` (`origin/main` after batch 16's pull request #2374 merged on 2027-01-02 at 00:08:59Z; that merge changes 13 paths over `a175c1725`, none under `src/`, `tests/`, `scripts/`, `config/`, `.github/` or `desktop/`, and its `ui` tree is `43957eddb26603187062166d69c62d717779951c`, which differs from the slices' base `94ab162caa42` only by the 6 `ui/` paths of batch 16) by three merge commits (`62df721c6711` for BF-1218, `286603f9fb88` for BF-1219 and `9ebe6cf3e029` for BF-1220, in that order, made at 00:47:00Z to 00:47:02Z; the batch's `ui` tree is `5bb4b0948ebbc94b02f51c363ee8e13f5e07a0c2`, which differs from `43957eddb266` only by the 11 `ui/` paths of the three items; no merge conflict arose). The draft pull request #2377 (opened at 00:47:37Z) ran its CI on the head of the three merges, `9ebe6cf3e029`, before the documents. One change for #2034 (F517 and F518): **BF-1219**: The group header says when a rename, an add or a remove of a crew member, or its "Meeting ended" line did not go through. UI and documents only; no new AD number, no vessel change. The numbers BF-1218 to BF-1223 were claimed for the HXI lane on the coordination issue #2173 (comment `8290360931`), BF-1219 among them. The orchestrator enumerated the BF numbers again on 2027-01-02 at 00:48Z, before the documents (`enum_bf_numbers.py <tree> --floor 1200`; the record is `bf-enum-b17-0048z.txt` in the lane's files, and `bf-enum-b17-0048z-commits.txt` and `bf-enum-b17-0048z-notes.txt` list the commits and the notes of #2173 that name the numbers BF-1218 to BF-1223): the git subjects of all refs and the prompt files of every work tree name BF-1218, BF-1219 and BF-1220 only for this batch's own changes (ten commits by their subjects: for BF-1218 the contract commit, the code commit and the merge commit; for BF-1219 the contract commit, one revision of its contract, the code commit and the merge commit; for BF-1220 the contract commit, the code commit and the merge commit; and the three contracts), and the highest number in each of these two sources is BF-1220; no issue title names a number above BF-1158 and no row of the roadmap's Bug Tracker one above BF-927; and five notes of #2173 name these numbers (two of this lane, its claim `8290360931` and its END note `8294282001`, and three of the main lane: its START notes `8291025461` and `8294986937` and its MERGED note `8292615567`, which name them as this lane's), none giving one to another work item (the range BF-1218 to BF-1223 was claimed for the lane in `8290360931`; the highest number named on #2173 is BF-1224, in the main lane's note `8291025461`, which keeps BF-1203, BF-1210, BF-1217 and BF-1224 and higher for itself and names BF-1218 to BF-1223 as this lane's). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's records.

### What was built

Short names, as in the contract's section 0: **GH** `ui/src/components/profile/GroupChatHeader.tsx`, **TW** `ui/src/components/profile/__tests__/GroupChatHeader.otherWrites.bf1219.test.tsx` (a new file) and **TA** `ui/src/components/profile/__tests__/GroupChatHeader.a11y.test.tsx` (the three paths that change), and, read only, **TG** `ui/src/components/profile/__tests__/GroupChatHeader.meetingWrites.bf1212.test.tsx`, **TH** `ui/src/components/sidebar/threadApi.ts` and **PC** `ui/src/components/profile/ProfileChatTab.tsx`; a reference such as GH:77 is a line of that file on the candidate, and "on the base" says where it is a line of the file at `2dde57967` (the contract's own references to GH are to the base).

- **The contract** `prompts/bf-1219-the-group-header-says-when-a-rename-an-add-or-a-remove-of-a-crew-member-or-its-meeting-ended-line-did-not-go-through.md` (980 lines at revision 4, before these notes): drafted by `claude-architect` (Opus 5.6) on 2027-01-01 and revised on 2027-01-01 four times by the Architect (its hunks, applied by the orchestrator), as its provenance line counts them: revisions 1 to 3 in three rounds of the contract review and the round-three brake, and revision 4 after the one round of the code review and before its delta review. The draft (revision 0) went to round 1 after two mechanical edits by the orchestrator (section 0's table of short names became one sentence, and the new test file's block got its id line `**TW.**`; nothing else changed). Revision 1 (43 hunks) followed round 1 (seven findings of ordinary reach, two P2, four P3 and one P4, and two scheduled items, one injected-only and one of the fault alone): the clearing effect of GH-3 depends on `[thread, agents]`, because a rename's check also reads the crew list (P2: a new case N-8 and a new mutation row 18, so that 24 runs became 25, 17 red and 7 green becoming 18 and 7, and 17 rows became 18); the helper `pass()` (ten turns of a zero-delay timer) stays, with a comment that says that it proves nothing by itself (P2: the Architect kept it, because each case shows in the ledger that its request was sent, and N-1 and L-1 see their note after the same wait); nine runs got their request premise before the first assertion on a note (P3: five premises, in N-4, N-5, N-6, L-2 and B-1); the sentence on two overlapping writes got its condition "unless the header already shows what that press asked for" (P3); a second post is said to be one that "could then" double the line, not one that would (P3); row 11 of the table no longer says that the base shows no note at a failed call press, because BF-1212's call note shows there already (P3); and the comment of `shown` says that it is checked after a failure and when the thread or the crew list changes (P4). The two scheduled items: the answer to the line is not checked for its `id` (injected-only: stated in the Limits and recorded as the follow-up row 4), and a 404 is no proof that nothing was stored (the table's 404 cells of an add and a remove are split: gone before the write, nothing stored; gone between the commit and the read after it, stored). Revision 2 (20 hunks, comments and text only) followed round 2 (five findings of the text, four P3 and one P4): the call note's wanted-state exception and the late line (N1); a typed name that another waiting write can replace (N2); the displayed-name fallback (N3); the summary of the malformed answer (N4, injected-only); and row 18's explanation (N5: "does not react to crew-only changes"). Revision 3 (14 hunks, comments and text only) followed round 3 (four findings of the text, three P3 and one P4) and the round-three brake, which the Architect decided as a rescope with the design line "holds", without a fourth round: the header that is unmounted and the one that stays mounted and draws nothing because its cached thread is gone (G2), the table's assumptions and the title that can be reopened (G3), the nonempty callsigns of the name on screen (G4), and the sidebar's other optimistic write (G1); the Architect also found, while repairing G2, that a remove's note can be lost while the store does not hold the chat (G5, P4), and states it as a limit with one comment line in GH-4 and no code change. Revision 4 (13 hunks) followed the code review of the built candidate (two findings of ordinary reach, one P3 and one P4, each verified against the code): the new block TA-1 (two pairs) makes the Remove case of the existing `GroupChatHeader.a11y.test.tsx` await its press in an `act` (no assertion, case name or run changes), one comment of GH-5 now reads "Include the submitted name because sending closes the editor.", two sentences of the text say what the page shows and not that the typed name is held nowhere else, and the lines that state the file list now name TA; no production code line, no run of TW and no mutation row changed. The production logic and the cases of the new runs are as revision 1 left them (TW's `final` hash is the same in the oracles of revisions 1 to 4, and the draft's differed); the comments of three production blocks (GH-3, GH-4 and GH-5) changed in revisions 2 and 3, and one comment of GH-5 in revision 4. The 18 mutation rows are the Architect's: the draft's rows 1 to 3 and 5 to 17 are unchanged in the final table (the orchestrator's two mechanical edits did not touch it), row 4 changed in revision 1 (its `old` now ends `[thread, agents]`, and N-8 is a killer), and row 18 is new in revision 1. The contract was committed before the code, as `42a7f89c74583af8ff258ba6080970593ac316dd` at 2027-01-01 23:18:36Z (revision 3; the prompt only, 956 lines; its `ui` tree is the base's) and, after the code review, revision 4 as `4022a1a739d5bb2eaafa467e4e4bc7d61a60435a` at 23:57:47Z (the prompt only: 38 insertions and 14 deletions; its `ui` tree is the base's too); each holds the prompt alone, because the contract's own SEARCH/REPLACE marker lines make `git diff --check` refuse it, and the code follows in its own commit. The DECISIONS entry is the contract's own (its section 11, with the build's date in the place of `<date>`); the orchestrator pastes it with the build's date. The roadmap gets no row.
- **BF-1219: The group header says when a rename, an add or a remove of a crew member, or its "Meeting ended" line did not go through.** The header of a chat (GH) renames the chat, adds a crew member and removes one through `patchThread`, `addParticipant` and `removeParticipant`, and, after a confirmed End of a group call, posts the "Meeting ended" line with `appendMessage`. On the base each handler put a confirmed answer in the store and did nothing on a `null` (GH:94-116 on the base), and the line's post dropped its result (GH:148-153 on the base). `null` is what the three thread writes give for an answer that is not OK, for a request that fails and for a body that is not JSON or has no string `id` (TH:564-590, 707-746), and what `appendMessage` gives for an answer that is not OK, for a request that fails and for a body that is not JSON (TH:764-775). So the page kept the old name or the old crew strip, or the transcript had no line, and nothing said that the write did not go through; the rename also closes its editor before the request (GH:96 on the base), so the page no longer shows the typed name, and opening the editor again starts from the name on screen (GH:90 on the base). By reading the vessel's routes (the contract's section 1), a 503 (no thread store), a 500 before the commit and a thread that was gone before the write store nothing, while a 500 after the commit and an OK answer that is lost or unreadable leave the write stored, so "did not confirm" is the most that the page can say, and the notes give no cause. Now GH has a second note slot with its own alert, beside BF-1212's call note, which keeps its own slot, effect, words and place as the header's last child: the state `failed` (type `FailedWrite`, GH:27-31; the slot at GH:77 and its effect at GH:78, on `[thread, agents]`) is set by `save` (GH:110-115) for a rename, an add or a remove that comes back unconfirmed, unless the header already shows what he asked for when that is checked, and by the call handler (`LOST_LINE`, GH:33; GH:200) for a "Meeting ended" line whose post is not confirmed, in any case; that line is not posted again, because the vessel can have stored it and has no check for a second copy (each post gets a new id). The alert (GH:432-440: `role="alert"`, `data-testid="group-write-note"`) stands on a line of its own above the call note. Both notes need the header to be mounted and the store to hold the chat (GH:82). The four texts are `The vessel did not confirm the new name "X".` (X as he typed it, without the spaces around it), `The vessel did not confirm adding Y.`, `The vessel did not confirm removing Y.` (Y the callsign, or the id if the page has no callsign for that agent) and `The vessel did not confirm the "Meeting ended" line.`. What counts as confirmed: for a change, as before, an OK answer whose body has a string `id`; for the call button, as before, that and the call state he asked for; for the line, which GH did not check before, an OK answer whose body is JSON and not `null`, `false`, `0` or an empty string (its `id` is not checked: the follow-up row 4 below). "Already shows it" for a rename is the name on screen (`chatDisplayName`), not the stored title: a locked title that holds text is shown as it is (a rename locks it); otherwise the header shows the nonempty callsigns that the page has for the chat's crew, and if there are none, the trimmed stored title, and `Chat` if that is empty. So the name on screen and the stored title can differ, and that name can change while the thread stays the same, which is why the clearing effect depends on the crew list too (N-8). For an add or a remove it is the thread's list of participants (`membersNow()`, GH:123). When the note goes: at the next rename, add or remove that is sent (`setFailed(null)` opens `save`; a title that is empty or the stored one is not sent, so it clears no note); when the header comes to show what it asked for (the effect at GH:78: after a later read of the thread or of the thread list, the answer to another write, or, for a rename, a change of the crew list or a rename in the sidebar, which is in the store before its answer: `ThreadSidebar.tsx:744`), and a note that was cleared does not come back by itself; for the line's note only, also at the next call press (GH:174: the press clears that note and no other one, so that it does not take a typed name away); and with the header, when he opens another chat or another tab of the crew panel. The contract's table of states (its section 2) has 12 sequences (a rename, an add or a remove answered with a 503 or by a request that fails; a confirmed change; a change pressed while a note shows; a change that fails while the header already shows what he asked for; the note going when the header comes to show it; a title opened and left unchanged; a confirmed End whose line fails; the call press after that; the call press while the note of a change shows; another chat or tab), and the code review held all 12 by hand simulation, on the base and on the candidate. The contract's layout, by reading and not measured in a browser: the write note is a child of the wrapping row with a whole line of its own (`flex: 0 0 100%`), like the call note, so that no control moves and the chat below moves down by the note and the row's 8 px gap; a name has no length limit, so the note is at most 42 px high (three lines) and scrolls, a long word breaks (`overflowWrap: 'anywhere'`), and React draws the name as text, so that a name with markup shows it as characters; the add picker opens over what is below the add button (`zIndex: 50`) and can cover the note while it is open. Prior art: BF-1212's alert (its colour, its place in the row, its clear-and-not-hide rule and its check of the store) is adopted; no external source was searched. Reach: ordinary, by reading, not measured in a browser: PC mounts GH for every chat that has a thread (PC:2885), and PC is the chat of the crew panel (`AgentProfilePanel.tsx:879`), of Compact (`CompactApp.tsx:277`) and of Mobile (`MobileShell.tsx:268`); the controls are a rename (a click, Enter or Space on the title; Enter or leaving the field sends it, unless it is empty or the stored title; Escape does not), an add (the add button, in every chat but the Captain's 1:1 home chat, which opens the New Chat modal), a remove (the cross on a crew member's picture, shown on hover, focus or touch) and the line (a confirmed End of a group call). Limits, as the contract states them: one write note at a time (the next change clears it, also a typed name; a line that fails replaces it, and so does another change that was still waiting and fails, unless the header already shows what that change asked for); two writes that overlap (the first can fail after a later one was confirmed: the note of a line then shows in any case, and the note of a change unless the header already shows what that press asked for; a line that fails after he has started the next call can show during that call and also after that call has ended, and its note does not say which End it belongs to); if only the line's answer was lost, the chat can show the line while the note says that the vessel did not confirm it; an OK answer to the line with a truthy JSON body without a string `id` (for example `{}`) counts as confirmed (the follow-up row 4); a failure that arrives after the header has unmounted is told nowhere (another chat: PC:2885; another tab of the crew panel: `AgentProfilePanel.tsx:872-879`); while the store does not hold the chat, a header that stays mounted draws nothing, so no note shows, and the note of a remove can be lost by that, because `membersNow()` then gives `[]` and a remove counts as shown (GH's comment at GH:122 says so; another note can show when the chat comes back); a request that never ends shows nothing (only the call button's write gets a deadline: BF-1218); no cause is given; and whether a screen reader speaks the note was not measured. Decisions and rejections, as the contract states them: a second slot, because one slot would let a call press take away a typed name; two alerts and not one line with two sentences, because a change of the second sentence could make a screen reader repeat the first; no advice to try again, because the controls are the title, the strip and the add button and the line has none (by reading, repeating a change that was stored does no harm if nothing else changed in between); rejected: opening the editor again with the typed name (it would take the focus from whatever he does by then), keeping the picker open after a failure (it would cover the note), the line's note in BF-1212's slot (its clearing effect is written for the call's state, and TG pins that slot for a failed line: TG:158-167) and a queue of notes (not needed for writes that he makes one at a time). The contract's class enumeration (its section 5: a write of GH whose failure the page does not show, the `await ` lines of GH, five on the base) finds `patchThread`, `addParticipant` and `removeParticipant` (GH:103, 108, 114 on the base) and `appendMessage` (GH:148) repaired here and `setMeetingActive` (GH:130) repaired by BF-1212; the same functions elsewhere (tests left out) are `patchThread` in `ThreadSidebar.tsx:746, 765, 776, 942` (the follow-up row 1) and `addParticipant` in `ChatsPanel.tsx:389`, and `removeParticipant` and `appendMessage` have no other caller.
- **The files.** Production (1): GH (396 to 452 lines, +65 and -9: GH-1 to GH-8, eight blocks in nine edits, GH-7 holding two pairs: GH-1 the type import, GH-2 `FailedWrite` and `LOST_LINE`, GH-3 the slot and its effect above the early return, GH-4 the helpers `save`, `nameOf` and `membersNow`, GH-5 the three handlers, GH-6 one comment that was no longer true, GH-7 the call handler (the press clears the line's note, and the line's post result is checked) and GH-8 the alert). Tests: 1 existing file changed, TA (118 to 119 lines, +3 and -2: TA-1, two pairs, adds `act` to the import of `@testing-library/react` and wraps the click of its Remove case in an awaited `act`, with a one-line comment; the case name, its two runs (6 runs in the file) and its assertions do not change), and 1 new file, TW (397 lines, +397: two describes, 11 declarations (six `it.each` tables and five single cases) and 25 runs). TW's one double is `fetch` (through `ad1378Routes`, which answers with the bodies of the vessel's `to_dict`, records every request and, in `uninstallRoutes`, fails a case that asked for an unlisted one); the header, the stores, the thread requests and the clock are real, and an answer that a case holds back is given in its `finally`. The runs: N-1 is a table of six ([rename], [add] and [remove], each with a 503 and with a request that fails: the note names what was not confirmed, stands last under the controls, there is no call note, nothing changed, and the editor and the picker are closed); N-2 to N-5 are tables of three ([rename], [add], [remove]): N-2 a confirmed change shows no note, N-3 says nothing when the header shows it by the time the answer fails, N-4 the note goes when the header shows it and stays away when that is undone, and N-5 the note goes at the next try and comes back if that one fails too; N-6 is one note at a time, the last failure; N-7 a title that was opened and left as it was says nothing; N-8 the note of a rename goes when the crew list makes the header show that name (an update of the crew list only: the thread is the same object); L-1 is a table of two ([503] and [no answer]): the line's note shows, the End is confirmed, and the ledger holds one End and one line, so the line is not posted again; L-2 the line's note goes at the next call press; and B-1 the two notes stand side by side, and each goes for its own reason (the call note stays last, and a confirmed rename takes away only the write note). Every run checks in the ledger that its request was sent (its premise) before its first look for a note after the press. Blind spots that the rows do not name, as the contract's section 14 lists them: the page no longer shows the typed name once the editor closes; the stored title and the name on screen can differ, so that a title that was only opened can send a rename (N-7); the name on screen can change with the crew list while the thread stays the same (N-8, found by the contract review); the wanted state can arrive before the failure does (N-3); BF-1212's tests expect the call note to be the last child, which fixes the order of the two (B-1). Three paths in all, 465 insertions and 11 deletions (the slice commit `ae18a87d87fa555bf024fbfe6f3a733aa9936272` at 2027-01-02 00:23:14Z, tree `72aa6e3c10ade47c4f4d5575ca6b0b447664ee33`, whose `ui` tree is `e1fc25f6a78d95da799a0e454ce266731178d8be`).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief: in a first delegation, at revision 3 (its brief is `builder-apply-brief.md` in the lane's files), it applied TW (M1, one `create`) and then GH-1 to GH-8 (M2, nine `edit` calls) by hash; in a second delegation (`builder-apply4-brief.md`) it applied the three edits of revision 4 (the one comment line of GH-5 and the two pairs of TA-1). The orchestrator compared the hashes of the three files with the oracle's `final` itself (status, digest, line endings and `git diff --cached --check`), staged by path, and the pre-commit check (`precommit_check_b12.py`, RESULT OK: the staged files equal the oracle's `final`) compared them again: GH `345B33BDCBC2505F249DAFFE3E0EBE895BCDD74466F4C76AE543BEA244756CD1` (the base's is `4DCB3C1768E52EB11ACEE371DD187D73C8DA601A9523E1FE07250691B944CAA9`), TA `E2585C0A5D7C65637BA88B4676FDEFEAE3FC160C86E97AA9FD8B6810B1AFE809` (the base's is `0C709B88D3077E48E5B405BB4F6E8819C41B6DA628BEA43DF36946E6D56F0F61`) and TW `6DB4E4D0CB1EBD6C34A40D0B7AAC27C1C2CABC4EBA505D1078F652DBC902862A` (a new file), all with CRLF line endings (`oracle-final2\hashes.json` in the lane's files; its DECISIONS.md is `A0A4FE16D7075D147FBE8260254DA64B824B55B787642EBD99D6579E877DCD8C`, the base's `DA34FED031CFF4D6997DAB3D6C08DDCBE2FD24DFEEE79D19CC149EA02A92DD39`, which the slice commit does not change). The candidate of the first code review held GH `3992F42273E36CAB7FA9CBE938D7A7763C23475083F91A3A25EC108435CB74F0` (revision 3's `final`, in `oracle-final\hashes.json`) and the same TW; revision 4 changed GH by one comment line and added TA. Across the five oracles (the draft and revisions 1 to 4) GH's `final` is different in each, TW's is the same in revisions 1 to 4, and DECISIONS.md's is the same in revisions 3 and 4. The block checker read the committed contract CLEAN against the base's `ui` tree (`94ab162caa42830ff4288a648efa22d431a512b3`, at each commit; it does not read the branch's own tree): at revision 3 (`42a7f89c7`) 8 production blocks, 1 new test file, 1 tracker block, 10 SEARCH/REPLACE pairs and 18 mutation rows, and at revision 4 (`4022a1a73`, and the slice commit's message repeats it) 8 production blocks, 2 test blocks, 1 tracker block, 12 SEARCH/REPLACE pairs and 18 mutation rows. GH's base blob `230b34e762ee212d8274c964c48ad9c6f51db08d` is the one that the contract's header names; the committed blobs are `cd97f13b5492bab195738b3c3aecf0dff71e8889` (GH), `684a74978dabdf22aa4dc07d8e8b6b20d0cfa80f` (TA; its base blob is `319e83d17592a26c25d8b05a6a5ca8f42f29c633`) and `c70c1662b5fcb48d89a9b3b71195483e682861b3` (TW). The index tree at the pre-commit check was `72aa6e3c10ade47c4f4d5575ca6b0b447664ee33` (GH +65 -9, TA +3 -2, TW +397), the tree of the slice commit.
- **Not changed,** as the contract's section 8 lists: the requests, their bodies and what TH returns; a change or a line that the vessel confirms; the call note, its words, its clearing and its place as the header's last child; when the editor and the picker close; the New Chat modal of the 1:1 home chat, the sidebar and the vessel. TG, TH and PC are only read (BF-1218, a sibling slice of the batch, changes TH, PC and TG and gives `setMeetingActive` a deadline, and no case here waits for one; BF-1220 changes `AgentProfilePanel.tsx`), and batch 16 shares no production or test file with this change (the contract's section 0).

### Red table and the focused sets

The type check and the Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time). They ran after the orchestrator's own gate of batch 16 had ended (its END note on the coordination issue #2173, comment `8294282001`, 2027-01-02 00:06:50Z) and before the slice commit, each step preceded by a read of #2173, which showed no new comment since that note, and by a check of the commit charge. Until these runs the red and green counts of the contract's section 4 were predictions by reading. Run definitions: **A** = TW (25 runs); **B** = the eight files of the contract's section 7 (97 runs): the seven test files that import GH, and the one that draws GH through PC: `GroupChatHeader.test.tsx` (9 runs), `GroupChatHeader.meeting.test.tsx` (11), `GroupChatHeader.a11y.test.tsx` (6), `GroupChatHeader.transcript.test.tsx` (4), `GroupChatHeader.meetingWrites.bf1212.test.tsx` (20, TG), `innerLayers.focusReturn.ad1308s3a.test.tsx` (15) and `ProfileChatTab.bf1027.test.tsx` (23), all in `ui/src/components/profile/__tests__/`, and `ui/src/components/chats/__tests__/NewChatModal.presenter.ad1308s3b.test.tsx` (9) (the contract predicted 97 runs on the read tree, and 100 once BF-1218 is in, its three added runs making TG 23). **The base** is `D:\ProbOS-worktrees\speech-hxi-red15` (a clean work tree at `2dde57967`, whose `ui` tree `94ab162caa42` is this branch's base; the candidate's TW, a new file, was copied in for the red table and removed afterwards: `base tree restored: 0 entries left` at 00:08:38Z in the chain's log); the candidate's runs are in the slice tree `D:\ProbOS-worktrees\speech-hxi-f235`, at the contract's revision-4 commit `4022a1a73` with the candidate's three files staged (the slice commit, made after the runs, holds the same three files). The clock times of the runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record) and, for `npx tsc -b`, the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1219` of the lane's files, and the chain's full log is `host-chain-b17-run1.log`: BF-1219's five steps are complete in it, and its BF-1220 part stopped before its first step, because the lane's own MERGED note of batch 16's pull request, `8294341625` (00:10Z), was a new comment after the id that the run was given; the raw logs, which name the runs and their failure messages, are named by the `log=` field of each record, under `C:\Users\seang\AppData\Local\Temp\hxi-capped\`). **The figures below are from runs on the final files:** GH, TA and TW equal the oracle's `final` by sha256 (the orchestrator compared the three with the oracle, the delta review read the same three hashes, the pre-commit check compared the staged files again, and every record of the campaign shows GH restored to its hash). Each run of the figures was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (00:07:46Z) | exit 0 (25.3 s, peak 1,503 MB) |
| The red table (TW over the base's code, 00:08:24Z) | **A: 25 runs, 18 failed and 7 passed**, exit 1 (8.4 s, peak 425 MB), not killed by the cap, with no `stderr \|` header and no `not wrapped in act` line; in the raw log each of the 18 runs fails with the same message, `Unable to find an element by: [data-testid="group-write-note"]` (the look-up of the note that the base never draws; the contract's section 4 places it at the first `expectNote`, after the request premise, and the log gives no line number): N-1's six runs, N-4's three, N-5's three, N-6, N-8, L-1's two, L-2 and B-1; the 7 that pass on the base are N-2's three runs, N-3's three and N-7, which guard what stays |
| Green on the candidate (00:08:44Z) | **A 25 passed**, 0 `stderr \|` headers and 0 `not wrapped in act` lines (9.6 s, peak 418 MB) |
| B on the base (00:09:09Z) | **97 passed** (8 files; 27.1 s, peak 459 MB), 3 `stderr \|` headers and 3 `not wrapped in act` lines, all in `NewChatModal.presenter.ad1308s3b.test.tsx` (its cases 6.8-2, 6.8-3 and 6.8-6: updates to `NewChatModal`) |
| B on the candidate (00:09:49Z) | **97 passed** (8 files; 30.5 s, peak 468 MB), each file's passed, failed and skipped counts equal to the base's (`NewChatModal.presenter.ad1308s3b` 9, `GroupChatHeader.a11y` 6, `GroupChatHeader.meeting` 11, `GroupChatHeader.meetingWrites.bf1212` 20, `GroupChatHeader.test` 9, `GroupChatHeader.transcript` 4, `innerLayers.focusReturn.ad1308s3a` 15 and `ProfileChatTab.bf1027` 23 passed; none failed or skipped), the same 3 headers and the same 3 act lines in the same file, and 0 in `GroupChatHeader.a11y.test.tsx`, so the candidate adds no act line |

Under the contract's rule of section 7, TW reads 0 act lines (on the base's code and on the candidate), TA reads 0 on both sides, and no other file's count rose, so the rule sends nothing to the Architect. The record has no run of the candidate without TA-1, so what TA-1 prevents was not measured: it rests on the first code review's reading of the test and the store (it expected new act lines and did not measure them) and on the Architect's and the delta review's reading of the installed React (below). The existing End case of `GroupChatHeader.meeting` and E-2 [line refused] of TG now also set the line's note, which their assertions do not look at, as the contract says; both files read the same passed counts on both sides (11 and 20). Row 2 of the campaign (below) failed N-3's three runs and N-7, which look for no note after a 503: with the code changed to show the note, it showed within the wait of `pass()`, which is the contract's argument for that wait (its section 4: "mutation row 2 draws it in N-3 and N-7") and is now measured.

### Campaign of record

The mutation campaign is the 18 rows of the contract's section 6 (all in GH) over a baseline of 25 runs (TW; every row runs that one file: `campaign-spec.json` holds 18 rows, 25 base runs, GH as the file that the rows change and TW as the test, which is its default). Every row changes GH, a file that GH-1 to GH-8 change, so no row names a file that no block changes. It runs one process at a time through the guarded wrapper (one worker, a memory cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f235`, at the contract's revision-4 commit `4022a1a73` with the candidate's three files staged, on the reviewed tree: the delta review was READY before it; the files equal the oracle: the runner's dry pass, stamped 00:14:45Z in the chain's log and with nothing run, read the 18 rows, found every `old` once in its file, found every killer id in its row's cell with runs in the cases file (`cases-cand.json`: 11 case ids over the 25 runs) and its title in TW, and passed its hash checks; every record shows GH restored to its hash, and after the campaign the tree held 3 entries, the slice's three staged files), each row a one-line `old` to `new` change of GH (rows 3, 4, 7 and 17 delete their `old` text: their `new` is `(none)`) that the cases its cell names are to kill; the steps were preceded by a read of the coordination issue (no new comment since `8294341625`) and a check of the commit charge. **It ran once, as 19 runs (the baseline and 18 rows), from 00:14:51Z to 00:22:09Z by the chain's log, the wrapper's processes starting from 00:15:01Z (the baseline) to 00:21:55Z (row 18) by the stamps in the names of their logs (the host's local time, converted), each taking 8.2 to 12.0 s with a peak of 415 to 436 MB: the baseline passed 25 of 25, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap.** The record is `campaign-bf1219.json` in the lane's files (the runner's log is `campaign-run.log`, and the campaign chain's is `campaign-chain-b17-run1.log`). The last column names cases, and a case can stand for several failed runs (N-1 is a table of six, N-2 to N-5 tables of three, L-1 a table of two); the contract says that "Killers are by reading: each named case fails with its row applied, and others may fail too", and the record shows which others did. Row 1 takes the setting of a change's note away, which is the base's behaviour for the three changes: it fails 15 runs (N-1's six, N-4's three, N-5's three, N-6, N-8 and B-1, each of which looks for a change's note), and row 5 does the same for the line, the base's behaviour for it: L-1's two runs and L-2, so that the 15 and the 3 are the 18 runs that fail on the base; row 2 shows the note even when the header already shows what was asked for: N-3's three runs and N-7; row 3 takes out the clearing at a sent change: N-5's three runs; row 4 removes the clearing effect: N-4's three runs and N-8; row 6 posts the line again after a failed post: L-1's two runs, and L-2 fails too; row 7 takes out the clearing of the line's note at a call press: L-2; row 8 makes the call press clear any write note: B-1; row 9 makes the line's note count as already shown: L-1's two runs; row 10 names the stored title in a rename's note: 7 runs (N-1's two rename runs, B-1, N-4 [rename], N-5 [rename], N-6 and N-8); row 11 names the id in an add's note: N-1's two add runs, N-4 [add] and N-5 [add]; row 12 says "adding" in a remove's note: N-1's two remove runs, N-4 [remove], N-5 [remove] and N-6; row 13 compares the stored title and not the name on screen: N-7 and N-8; rows 14 and 15 make an add, and a remove, never count as shown: N-3 and N-4 for the add (two runs), and for the remove (two runs); row 16 takes `role="alert"` away: 18 runs, the same 18 that fail on the base, because `expectNote` checks the role; row 17 keeps the picker open after an add: N-1's two add runs, N-2 [add] and N-5 [add]; row 18 takes `agents` out of the effect's dependencies: N-8 only. The contract finds the rows bounded (its section 6): no row adds a dependency to an effect or changes a public signature; row 4 removes an effect and row 18 takes one dependency from it, so that it runs less often; the effect's own write changes neither the thread nor the crew list, so it cannot start itself again; row 6 adds one request after a failed post, and nothing follows it; so none can loop. Not in the table, as the contract says: the place of the two hooks above the early return, which H-1 of TG guards (Run B runs TG: 20 passed), and the note's style, which jsdom cannot assert.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TW 25 runs | none (baseline) | none | 25 passed (25) | none |
| 1 | `ui/src/components/profile/GroupChatHeader.tsx` | N-1 [rename 503], N-1 [add 503], N-1 [remove 503] | 15 failed, 10 passed (25) | B-1, **N-1**, N-4, N-5, N-6, N-8 |
| 2 | `ui/src/components/profile/GroupChatHeader.tsx` | N-3 [rename], N-3 [add], N-3 [remove], N-7 | 4 failed, 21 passed (25) | **N-3**, **N-7** |
| 3 | `ui/src/components/profile/GroupChatHeader.tsx` | N-5 [rename], N-5 [add], N-5 [remove] | 3 failed, 22 passed (25) | **N-5** |
| 4 | `ui/src/components/profile/GroupChatHeader.tsx` | N-4 [rename], N-4 [add], N-4 [remove], N-8 | 4 failed, 21 passed (25) | **N-4**, **N-8** |
| 5 | `ui/src/components/profile/GroupChatHeader.tsx` | L-1 [503], L-1 [no answer], L-2 | 3 failed, 22 passed (25) | **L-1**, **L-2** |
| 6 | `ui/src/components/profile/GroupChatHeader.tsx` | L-1 [503], L-1 [no answer] | 3 failed, 22 passed (25) | **L-1**, L-2 |
| 7 | `ui/src/components/profile/GroupChatHeader.tsx` | L-2 | 1 failed, 24 passed (25) | **L-2** |
| 8 | `ui/src/components/profile/GroupChatHeader.tsx` | B-1 | 1 failed, 24 passed (25) | **B-1** |
| 9 | `ui/src/components/profile/GroupChatHeader.tsx` | L-1 [503], L-1 [no answer] | 2 failed, 23 passed (25) | **L-1** |
| 10 | `ui/src/components/profile/GroupChatHeader.tsx` | N-1 [rename 503], B-1 | 7 failed, 18 passed (25) | **B-1**, **N-1**, N-4, N-5, N-6, N-8 |
| 11 | `ui/src/components/profile/GroupChatHeader.tsx` | N-1 [add 503] | 4 failed, 21 passed (25) | **N-1**, N-4, N-5 |
| 12 | `ui/src/components/profile/GroupChatHeader.tsx` | N-1 [remove 503], N-6 | 5 failed, 20 passed (25) | **N-1**, N-4, N-5, **N-6** |
| 13 | `ui/src/components/profile/GroupChatHeader.tsx` | N-7 | 2 failed, 23 passed (25) | **N-7**, N-8 |
| 14 | `ui/src/components/profile/GroupChatHeader.tsx` | N-3 [add], N-4 [add] | 2 failed, 23 passed (25) | **N-3**, **N-4** |
| 15 | `ui/src/components/profile/GroupChatHeader.tsx` | N-3 [remove], N-4 [remove] | 2 failed, 23 passed (25) | **N-3**, **N-4** |
| 16 | `ui/src/components/profile/GroupChatHeader.tsx` | N-1 [rename 503], L-1 [503] | 18 failed, 7 passed (25) | B-1, **L-1**, L-2, **N-1**, N-4, N-5, N-6, N-8 |
| 17 | `ui/src/components/profile/GroupChatHeader.tsx` | N-1 [add 503], N-2 [add] | 4 failed, 21 passed (25) | **N-1**, **N-2**, N-5 |
| 18 | `ui/src/components/profile/GroupChatHeader.tsx` | N-8 | 1 failed, 24 passed (25) | **N-8** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53225138154`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), on the draft pull request #2377 (opened at 00:47:37Z only for this CI run, so that the whole suite does not occupy the shared host) whose head is the batch branch `fix/bf-1218-bf-1219-bf-1220-the-hxi-batch-17-20270101` at `9ebe6cf3e0294681e1b3262a65ea4e7cc9b40f6b` (its `ui` subtree is `5bb4b0948ebbc94b02f51c363ee8e13f5e07a0c2`; against `origin/main` `af9061e51ef53b6971c0b23a80ca1155dac4f9c7` and its `ui` subtree `43957eddb26603187062166d69c62d717779951c`, eleven `ui/` paths differ, the production and test paths of the three items). The job ran on GitHub's merge ref of that head into `origin/main` (`fcf72a580232853c735bf60f21f559c4f7753a48`, made at 00:47:38Z over `af9061e51`; its tree `317caa9335e50d05dce278b0b40b9593b08e1796` is the head's own). **`npm run test` read 634 test files passed and 7,992 tests passed with 1 skipped (7,993 in all) in 409.69 s (Vitest's `Start at` 00:48:46), and `npm run build` ran its type check and the Vite build to the end (`built in 31.28s`): the job's conclusion is success (00:47:59Z to 00:56:31Z).** The base is the previous batch's measured suite on the same base `ui` subtree (`43957eddb266`, the CI run `53202391008` of pull request #2374 at its head `7c1a3a087`: 632 files, 7,944 passed and 1 skipped); this batch adds 2 files and 48 runs (BF-1218 17 runs in three existing files, BF-1219 25 runs in one new file and BF-1220 6 runs in one new file), and 632 + 2 files and 7,944 + 48 passed are the measured 634 and 7,992. No test failed. The retained record is `ci-ui-tests-b17.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path.

**The page.** The contract has no browser row (its section 4, "No browser row"): the alert is text on a line of its own in a wrapping row, as the call note is, its height limit and scroll are the title's own, and jsdom shows when it appears and what it says. Six browser specs name the header's controls (`rg` over `ui/e2e` gives 17 lines in 7 files, one of them a comment in `_helpers.ts`); only `conversation-viewport.spec.ts:1150-1153` renames in the header, and its stub confirms the rename (`:818-823`); `add-people.spec.ts` and `group-chat-open.spec.ts` read the header; none makes one of these writes fail, so by the contract none needs a run of its own here. The new cases were tested in jsdom only, and the layout (a whole line of its own, at most 42 px high and scrolling) was not measured in a browser. The contract gives the Captain no live check: the case needs a vessel that refuses or loses the write.

### Review

- **Contract:** three rounds and the round-three brake, and no fourth round. Each reviewer was a read-only `Diff Reviewer` on `gpt-6.1-sol` (agent `5e130923-c645-4d01-8364-b7d6298156b3` for all three rounds; briefs of 14,020, 9,082 and 9,620 bytes) and started no test, build, server, browser or script process (each report says so). Round 1 (seven findings of ordinary reach, two P2, four P3 and one P4, and two scheduled items, S1 injected-only and S2 of the fault alone; NOT READY; `Size findings` 0; from about 21:06Z to about 21:32Z on 2027-01-01, 1,536 s; brief `review-contract-r1-brief.md`; on the draft with the orchestrator's two mechanical edits, 49,748 bytes and 916 lines): all adopted as revision 1 (43 hunks; the first bullet above lists them), with the scheduled S1 filed in the contract as the follow-up row 4 at P4, injected-only (the reviewer classed it P2, injected-only; the vessel's own answer always holds the `id`). Round 1 also held, by reading and hand simulation: the twelve sequences of the table (apart from the findings), that the note is drawn as a text child (a search for HTML sinks found 0 matches; React DOM 19.2.4), the vessel's four routes, and the consumers (`GroupChatHeader` over `ui/src` and `ui/e2e`: 87 lines, 22 production, 64 unit-test and 1 browser-helper comment; 7 direct test importers and 1 production importer, PC:2885; 17 lines in 7 files for the header's controls in `ui/e2e`, so 6 specs and a helper); it counted 17 mutation rows in the draft (14 distinct `old` strings, each once, three anchors reused) and a draft of 24 runs (17 red and 7 green). Round 2 (a delta review of revision 1 by the same reviewer; brief `review-contract-r2-brief.md`; report received 22:38Z: five findings of the text, four P3 and one P4, N1 to N5, of which N4 is injected-only; NOT READY; `Size findings` 0): it found the production repair sound by reading, items 1, 3, 5 and 7 of round 1 and S2 resolved, item 2 resolved as clarified and not by removing the helper (it notes that the reasoning is scoped and is not a general readiness guarantee), items 4 and 6 resolved in part (N1 is what remained) and S1 recorded as intended (N4 is its summary); all five adopted as revision 2 (20 hunks, comments and text only). Round 3 (a delta review of revision 2 by the same reviewer; brief `review-contract-r3-brief.md`; report received 23:10Z: four findings of the text, three P3 and one P4, G1 to G4, each of ordinary reach, and no production-code regression verified; NOT READY; `Size findings` 0): N1, N2, N4 and N5 resolved and N3 in part (G4 is what remained); of the six new claims of revision 2 that it checked (a to f), (a), (d) and (f) held, (b) held for an unmounted header only (the wording on a header that leaves the page needed G2), and (c) and (e) were incomplete (G3 and G1); it said that the ordinary findings need the round-three brake decision and not an unapproved fourth review. **The round-three brake** (`claude-architect`, Opus 5.6; request `architect-brake-r3.req.md`, 14,042 bytes; answered at 23:14Z): the design "holds" (across three rounds the only code fault was round 1's missing `agents` dependency, already fixed; G1 to G4 are each a sentence without its condition, and the text caused the repeats: it restated the mechanism in six places, so the hunks reduce it as well as add conditions); the option is a rescope, landing GH, TW and the repaired text with no round four and nothing deferred, in 14 hunks against revision 2 (DECISIONS.md, 4 bullets, and GH comments only: two lines reworded in GH-5 and one added in GH-4; TW byte-identical). It differed from the reviewer on G1 (no list of the paths that replace the sidebar's wrong state, "because a list is what failed twice": the text says "until something else replaces it", with one example) and on G3 (it also closes the class in the table's assumptions: "he does nothing that the row does not say"), repaired four more sentences with a missing condition, and found G5 (P4, narrow ordinary reach) in the reviewer's own G2 repair, as the first bullet says; it said that no re-review is needed, because no executable line, test, mutation `old` text or count changes, and that the code reviewer must get hunks 2, 3, 6, 7, 8, 12 and 13 and G5 as properties to verify (what would change this: a hunk that does not apply, a block check that is not clean, or a code reviewer who shows that G5 is easily reached).
- **Code, round 1:** a fresh read-only `Diff Reviewer` on `gpt-6.1-sol` (agent `b3c22f44-34d6-4741-8658-2483ee685c42`, from about 23:32Z to about 23:44Z on 2027-01-01, 724 s; brief `review-code1-brief.md`, 9,350 bytes), run on the staged diff of the candidate of revision 3 (2 paths, GH and TW, +462 -9; the DECISIONS block was not staged; GH `3992F422...` and TW `6DB4E4D0...` equal the oracle's revision-3 `final`; it started no test, build, type check, server, browser, Node or Python process and changed no file): **NOT READY with two findings of ordinary reach, one P3 and one P4, and `Size findings` 0**. It held by reading and hand simulation: all 12 rows of the contract's table of states on the base and on the candidate; that the four unconfirmed writes show their own text and that GH sends no write a second time (`save` adds no request and the marker branch holds one append and no retry); the clearing of a note and that a cleared note does not come back; BF-1212's call note (its branch, words and place as the last child; TG's 20 runs keep their assertions, but it did not check that TG passes); both hooks above the early return (GH:82) and the bounded effect (a false `shown()` returns the same note, and neither dependency changes); the base failures and the premises of TW (25 runs, 18 red and 7 green; every red run reaches its request premise before its first `expectNote`; the three hold sites, seven parameterized instances, release in a `finally`; `uninstallRoutes` records and rejects unlisted requests); the anchors (18 mutation rows, each `old` once) and that all 21 imports of TW have a use. Its enumerations: `GroupChatHeader` over `ui/src` and `ui/e2e` gives 90 matches in 24 files, with 8 test importers (the contract's seven on the base and TW), 1 production importer and 1 raw-source import; one timer source across GH, TW and the reached request, picker, avatar and focus helpers (TW's awaited zero-delay loop) and no fake-clock call. The points of the round-three brake held: with the cached thread missing, a mounted header draws nothing but keeps the notes of a rename, an add and the line, which can show again when the thread returns, while a remove's note clears because `membersNow()` becomes `[]` and a removal that fails during the absence records none (GH's comment says so); a late setter cannot show a note in an unmounted instance; a failure does not reopen the editor by itself; GH's fallback comment matches `chatDisplayName`; and the sidebar's optimistic writes have no rollback, the mount-time list hydration can replace them, and the text no longer claims permanence. **Finding 1 (P3, ordinary reach, a regression):** the existing `GroupChatHeader.a11y.test.tsx` supplies `removeParticipant: vi.fn()`, which returns `undefined`, and its two `focus` and `touch` runs click Remove and assert at once (a search for `act`, `await` and mocked resolutions over the file returned 0 matches); the candidate's `save` awaits that value and, because the store still holds the member, calls `setFailed(note)`, so a state update now occurs after the synchronous event's `act` scope has ended, where the base made none on this path: new `not wrapped in act` lines were expected in a file that Run B runs, contrary to Run B's unchanged-console requirement (it did not measure them). Its smallest fix: import `act` in that file and wrap the click in `await act(async () => { ... })`, admitting that consumer-test repair narrowly to the contract's scope, without suppressing diagnostics or removing the production note. **Finding 2 (P4, ordinary reach, no runtime regression):** the comment at GH:135 said that the note is "the only place that still holds the typed name", but `titleDraft` is kept in state and closing the editor does not clear it (5 lines for `titleDraft|setTitleDraft`); its fix: "Include the submitted name because sending closes the editor." The contract's property 8 (comments, Limits, text) therefore did not hold completely. It did not check the compile, ran no test, and could not run package-source searches under the candidate's `ui/node_modules`, which were unavailable to it.
- **The repair (revision 4)** was made by the Architect (`claude-architect`, Opus 5.6; request `architect-code1.req.md`, 12,750 bytes; answered at 23:51Z) after the orchestrator verified each finding against the code: 13 hunks, taking the reviewer's repair and comment as written: the block TA-1, the comment of GH-5, and the lines of the text that state the file list and the typed name (the header's Tests line and anchors line, the short names and the table of blocks in section 0, section 1's sentence on the typed name, the TA row of section 4's table, the three hashes and the act-line rule ("TA, with TA-1 on the candidate and without it on the base, is expected to read the same on both, or lower on the candidate") and M2 in section 7, the acceptance line 4 of section 13, which now admits TA (TA-1 only), and section 14's blind spot). It showed by reading why the async `act` is enough (React 19.2.4, Testing Library 16.3.2: `save` awaits a value that is already there, so `setFailed(note)` runs in the first microtask after the press, the async `act` closes its scope in a later one, and React reports an update only while no such scope is open) and that no other existing test has the pattern (`GroupChatHeader.test`: every write confirmed; `GroupChatHeader.meeting`: the End's post gets `undefined`, but the case is in `waitFor`, which turns React's report off and lets the waiting microtasks run first; `GroupChatHeader.transcript`: the post gives `{}`; TG: each write settles in its own `act`; `innerLayers.focusReturn` and `NewChatModal.presenter`: only the picker or the New Chat modal; `ProfileChatTab.bf1027:708`: a confirmed Start inside `act`). It kept section 6, TW, DECISIONS.md and the counts unchanged (DECISIONS.md does not change, which differed from the orchestrator's expectation), and named one risk for the host check: after a store write outside `act` the new effect's `setFailed` can skip React's early exit and add an act line in a test where the base already prints one for that write; it found none in Run B's files, and a rise would go back to it; the host check found no rise (above). The second Builder delegation applied the three edits by hash, the orchestrator committed revision 4 alone (`4022a1a73`, 23:57:47Z), and the block checker read it clean against the base's `ui` tree.
- **Code, round 2 (the delta of revision 4):** the same reviewer (agent `b3c22f44-34d6-4741-8658-2483ee685c42`), by a follow-up message at about 23:58Z (brief `review-code2-brief.md`, 9,543 bytes; the report came back at about 00:06Z, and the orchestrator's copy condenses it): **READY, no new finding, `Size findings` 0**; finding 1 (P3) resolved and finding 2 (P4) resolved; no additional finding to schedule, the accepted Limits and follow-ups unchanged. It held, by reading: that TA's import (TA:8) is used by the awaited wrapper (TA:85) and that the case name, the two `focus` and `touch` runs and the invocation assertion are unchanged; that the wrapper is enough (React opens `actQueue` before it invokes the callback, `react.development.js:806-815`; `save` queues its continuation when it awaits `undefined`, and that continuation records the failure before the async callback's completion closes the outer scope, `:839-849`; a nested synchronous `fireEvent` act does not close the outer queue; React's diagnostic requires `actQueue === null` (`react-dom-client.development.js:18754-18763`), which is false during this update; an awaited `act` flushes queued work before it resolves, `react.development.js:562-580`), so that neither an extra sleep nor a note assertion is needed; that Testing Library's act wrapper preserves and restores the environment flag (`act-compat.js:39-75`); that TA has 0 timer, console-spy or suppression matches, so nothing is silenced; that the other consumers hold (`GroupChatHeader.test`, `.meeting`, `.transcript`, TG, `innerLayers.focusReturn`, `NewChatModal.presenter`, `ProfileChatTab.bf1027:708` and `ProfileChatTab.groupReplyIdentity:507-512`, a scenario name that changes the store in `act`); that GH's delta is exactly one changed comment line (GH:135), which matches `titleDraft.trim()` and `setEditing(false)` at GH:126-127 without claiming that the draft is erased; that all 13 hunks are in the committed prompt (git renders them, with the provenance and status updates, as 8 hunks, +38 -14; 18 mutation rows, each `old` once in GH, 0 anchor matches in TA, TW or DECISIONS.md, and the campaign still targets GH and TW, so TA needs no campaign hash); that nothing else moved (its independent SHA-256 reads equal the oracle: GH `345B33BD...`, TA `E2585C0A...` and TW `6DB4E4D0...`; exactly 3 staged source paths and no unstaged change; the cached diff check is clean; `HEAD:ui` is `94ab162c...`; section 6 and Run B's 97 and 100 are unchanged, and TA adds no run); and the size (the added import is used, and no helper, option, dependency or unused binding was added). Its enumerations: `GroupChatHeader` over `ui/src` and `ui/e2e` 90 matches in 24 files; the header-control and label search over `*.test.tsx` 56 matches in 10 files; TA's 5 case declarations expand to 6 runs and hold 3 act-reference lines. It ran no test, compilation, mutation campaign, suite, browser or live probe and counted no act line, and it left "the remaining broad-suite store-update diagnostic risk" to the orchestrator's measurements, which are the host checks above.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates), as the contract's section 9 words them: **four new rows** and no amendment of an existing row, three with the HXI lane as owner (rows 1, 3 and 4) and one with the main lane (row 2). **(1) P3, ordinary reach (the vessel refuses the write or the request fails; size small): Renaming, pinning, archiving or moving a chat in the sidebar shows the change as done when its write failed.** `ThreadSidebar.tsx` writes the change into the store before the request (`:744, 763, 775, 941`) and does nothing on `null` (`:746-747, 765-766, 776, 942-943`), so the failure does not put the old state back, and the wrong one stays until something else replaces it, for example the read of the list when a sidebar mounts (`:592-596`); it is not an amendment of F517: the header stays on the old state, and the sidebar shows a state that was not confirmed, so the repair also has to put the old state back. **(2) P3, ordinary reach (each use of the menu item; size small; owner the main lane): "None (unparent)" does not take a chat out of its project.** The menu sends `project_id: null` (`MoveToProjectMenu.tsx:96-98`; `ThreadSidebar.tsx:942`); the vessel reads `null` as "not sent", because `update_thread` writes only values that are not `None` (`src/probos/threads/__init__.py:406-419`), so it answers OK with the old project and the page puts the chat back; the vessel has to tell a `null` that was sent from a field that was not. **(3) P4, ordinary reach (size small): Opening the title of a chat that was never renamed, and leaving it unchanged, can fix its name.** The editor starts with the name on screen (GH:90 on the base), in such a chat the nonempty callsigns that the page has for its crew, if there are any; if that name differs from the stored title, as after a member was added, Enter or a click elsewhere sends it as the chat's locked title (GH:99-103 on the base), and once the vessel has stored it the name no longer follows the crew; in the same chat, typing the stored title exactly does nothing (GH:100 on the base). **(4) P4, injected-only (the vessel's own answer always holds the `id`; size small): The answer to the "Meeting ended" line is not checked for its `id`: an OK answer with a truthy JSON body without a string `id` (for example `{}`) counts as confirmed.** `appendMessage` gives the parsed body without looking for an `id` (`threadApi.ts:769-771`), which the four thread writes do look for (`:586, 720, 742`); the header tests only that the result is truthy, so `{}` shows no note while `null`, `false`, `0` and an empty string show it; by reading, the vessel answers with the message's own dictionary, which always holds its `id` (`src/probos/routers/threads.py:603`; `src/probos/threads/__init__.py:209-218`); it is not an amendment of F518, which is about a `null` result and is closed by this change, and the repair is one condition in `threadApi.ts` and a case with such a body. Searched in the dump (the lane's `dump-2034-b17sel.txt`, whose line numbers the contract's own citations (383, 408, 409, 4033, 4039 and the others below) number; a later dump shifts them): for row 1, `handleRenameSubmit`, `handleTogglePin`, `handleArchive`, `handleMoveToProjectPick`, `ctx-rename` and `Optimistic update`: 0 each, `patchThread`: 4 lines (383, 408, 409: an answer that holds only an `id`; 4033: F517), `ThreadSidebar`: 12 lines, none about these four writes; for row 2, without case, `out of its project`, `Unfiled`, `ungrouped` and `MoveToProjectMenu`: 0 each, `Move to project`: 2 lines (470, 471), about deleting a project, and a search of the GitHub issues for it found none; for row 3, `beginEdit` and `currentTitle`: 0 each, `title_locked`: 1 line (383, the row of `patchThread`), `chatDisplayName`: 2 lines (361, 560), about Compact's title bar and a body without a title; for row 4, `appendMessage`: 3 lines (1332 and 1560: its token header; 4039: F518), `typeof data.id`: 2 lines (383, 408: the answer to a rename that holds only an `id`), `acknowledgement is not checked`: 0. Rows F517 and F518 are repaired by this change, and they are ticked on #2034 after the merge. #2034 stays open.
