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
