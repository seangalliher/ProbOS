# BF-1218 -- A Start or an End of a call that gets no answer counts as not confirmed after 15 seconds, and its button works again

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01

**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01. Revision 1, after round 1 of the contract review (twelve findings). An End stops the camera at the press (PC-3, N-6). The note of a Start from a chat without a thread names the thread that a message gave the chat while the thread request still waited, unless that thread's call is live by then (PC-2, N-7). F502 stays open for the group's two lines. Conditions were added to the texts, and the tests check more of their premises. Revision 2 (21 hunks), after round 2 of the contract review (seven findings and one size finding): row 13 deletes the stop, N-6's greeting answers its own thread, the camera, note and guidance texts name their conditions, and one follow-up row is added for the two older test cases. Revision 3 (13 hunks, text only), after round 3 (one finding of ordinary reach: the promise of a visible note and an enabled button was broader than the render gate of the note) and the round-three brake, which the Architect decided as a rescope with the design line "holds", without a fourth round: the texts now say that the note is recorded and name where it is drawn (the 1:1 call bar while its crew member is known as crew and the chat has fewer than two known crew participants; the group's header while it stays mounted and the store holds the chat), and the group's first Start needs the chat to have stayed on screen. The producer files and all the tests are as in revision 2; only DECISIONS.md and the contract's text changed.

**Status:** revision 3, after the round-three brake of the contract review (rescope: a repair of the text, no round four): final
**Issue:** #2034 (F502). Both stay open (section 9).
**Depends on:** BF-1200, BF-1212 and BF-1213 (the notes) and BF-1027 (the notice between tabs), all merged. Batch 17 is cut from the merge of batch 16.
**Tests:** 17 new runs in 3 existing files. One existing case changes one assertion, and one fixture of TA changes. None is retired.
**Tree of every anchor:** `HEAD:ui` = `94ab162caa42830ff4288a648efa22d431a512b3` (read at `7a197de60f82c0379c8677339084c57bd2aa8887`). Blobs: TH `4aad24eef9d61438623a2fad51866c2002b1ea93`, PC `90cb15f49ffdf0e414858446ff3c2ef7ed3ead77`, M `d78e692c56a2e07b2755d5b1ebba39b89560e12c`, TA `43096fda4129e38f97b67bac7298e754f38f0099`, TG `d58c766580a4f6c34b13502d160ea1e9138af6ef`, TT `ff65a0587fafe5304ddcf6f7201ee96e80ccbd80`. The orchestrator re-anchors on the tree the batch is built on, and records the sha256 of all six.

## 0. Scope

The call button of a 1:1 crew chat and of a group chat, when the vessel does not answer. UI only.

**Short names:** **TH** `ui/src/components/sidebar/threadApi.ts`; **PC** `ui/src/components/profile/ProfileChatTab.tsx`; **M** `ui/src/components/sidebar/__tests__/threadApi.meeting.test.ts`; **TA** `ui/src/components/profile/__tests__/ProfileChatTab.callNotStarted.bf1200.test.tsx`; **TG** `ui/src/components/profile/__tests__/GroupChatHeader.meetingWrites.bf1212.test.tsx`; **TT** `ui/src/components/profile/__tests__/ProfileChatTab.threadTranscript.test.tsx`. Read only: **GH** `ui/src/components/profile/GroupChatHeader.tsx`; **RS** `ui/src/utils/resourceState.ts`. TH, PC, M, TA, TG and TT change; GH and RS do not.

"The write" is the PATCH of a thread's `meeting_active`. "Live here" means that this tab's store shows the call live. "The deadline" is `RESOURCE_TIMEOUT_MS`, 15 s (RS:14).

- **BF-1219** changes GH, which this change only reads, and its tests must not depend on this deadline. The group's cases here go into TG, BF-1212's file. **BF-1220** changes `AgentProfilePanel.tsx`.
- **Batch 16** shares no production or test file with this change: `git show --stat` of `20efc7fa5` and `049c62d08` lists four other files, and BF-1215's are `useSourceBindingsStore.ts` and its test.
- Every change edits the trackers `DECISIONS.md` and `PROGRESS.md`.

| Blocks | New runs | On the base | Mutation rows | Whole suite, this change alone on the read tree |
|---|---|---|---|---|
| TH-1 to TH-3, PC-1 to PC-3, M-1, M-2, TA-1 to TA-6, TG-1 to TG-4, TT-1 | 17 | 16 fail, 1 passes | 1 to 14 | 632 files, 7,933 passed, 1 skipped (predicted) |

## 1. Problem

A Start or an End waits for the vessel without a limit.

- `setMeetingActive` awaits a plain `fetch` with no signal (TH:574-590, 673-689). A Start from a chat without a thread first awaits `getOrCreateAgentThread`, also without a signal (PC:1568; TH:648-665).
- **In a 1:1 chat** `callBusy` is cleared only after the answer (PC:1596, 1613). Until then the button is disabled (`CallMenu.tsx:93, 119`) and nothing is said. PC stays mounted when he changes the chat, so the button of every other 1:1 chat in that view is disabled too. During an End a running camera goes on, because it is stopped after the answer (PC:1609). That stop is for the page's one camera (`ui/src/hooks/useCameraStream.ts:77-100, 335-338`). If he has left the view and started another call with Video by then, a late answer stops that call's camera.
- **In a group** the button stays enabled and nothing is said (GH:127-140).

It ends with the answer, when the browser gives up or, for the 1:1 button, when the view is unmounted.

**Reach.** Ordinary, by reading: a vessel or a connection that hangs. PC is the chat of the crew panel (`AgentProfilePanel.tsx:879`), of Compact (`CompactApp.tsx:277`) and of Mobile (`MobileShell.tsx:268`). PC draws GH (PC:2885). Not measured in a browser.

**What the vessel does, by reading.** The PATCH handler calls `set_meeting_active` and answers the thread, 404 or 503 (`src/probos/routers/threads.py:38-42, 378-386`). It awaits nothing on the way, and the flag is committed before the answer is built (`src/probos/threads/__init__.py:507-544`). So a request that the handler has started is carried out whether or not the page still listens. It stores the flag if there is a thread store, the thread exists and the transaction commits; otherwise it stores nothing. A Start on a running call changes nothing, and neither does an End on an ended one (`:523-535`). A locked database does not hang for 15 s in one step: a connection waits for a lock for SQLite's default in Python, 5 s (`:287-291` sets no other), and then fails.

## 2. Solution

After 15 s without a whole answer, `setMeetingActive` gives `null`, ends the request and ignores what comes later. Its three callers already treat `null` as "not confirmed". So, if the view that he pressed in (PC, or for a group the header of that chat) is still mounted, `callBusy` of a 1:1 press is cleared, and the note of BF-1200, BF-1212 or BF-1213 is recorded unless the store shows by then what he asked for. The thread request of a Start gets the same deadline of its own through `requestProgressThread`, which is already in PC.

**Where a note and its button are drawn does not change.** The 1:1 note and the 1:1 button are in PC's call bar. PC draws it while the chat's own crew member is known as crew and the chat has fewer than two known crew participants (PC:1618, 2830-2855). If a 1:1 chat gets a second one meanwhile, the bar goes with its note and its button, and the group header shows its own button without that note (GH:285). A group's note is in its header, while that header stays mounted and the store holds the chat (GH:67, 386-393).

Two things follow in PC. An End stops the camera at the press and no longer after the answer. And a Start whose thread request fails or expires records its note for the thread that the chat has at that moment, if it has one, and records none if that thread's call is live here.

**What the page shows.** In rows 1 to 8 and in row 10 the chat of the press stays on screen, a 1:1 chat keeps its call bar, and a group keeps its header and at least two known crew participants. In rows 1 to 7 nothing but the named presses changes the flag meanwhile. In rows 1 to 3 the chat has its thread; for a chat without one, see row 10 and the Limits. What the rows say of the camera is what the press, the answer and the deadline do: he can also turn it on and off himself.

| Sequence | On the base | After this change |
|---|---|---|
| 1. A 1:1 Start never gets an answer | the button stays disabled, no note | after 15 s the Start note, the button enabled; no camera, no greeting |
| 2. A 1:1 Start is confirmed after the deadline | the call starts then, with its greeting rule and, for Video, the camera | as 1. The answer is dropped: the call is not made live here or in the other tabs |
| 3. A 1:1 Start hangs and he wants to press again | he cannot in that view | after the deadline he can. If the second Start is confirmed, the call runs and the note goes. A late answer to the first changes nothing |
| 4. A 1:1 End never gets an answer | the button stays disabled, a running camera goes on, no note | the camera stops at the press; after 15 s the End note, the button enabled; the call is still live here |
| 5. A 1:1 End is confirmed after the deadline | the call ends then | as 4. If the next End is confirmed, the call ends here |
| 6. A group Start or End never gets an answer | no note; the button is enabled | after 15 s BF-1212's note, unless the store shows by then what that press asked for |
| 7. A group End hangs, a second End is confirmed before the first one's deadline, and the first is confirmed after it | "Meeting ended" is posted twice | posted once, and no note |
| 8. Another tab's notice arrives during the wait | the page shows it at once; the 1:1 button changes its name and stays disabled until the answer | the same until the deadline. Then there is no note if the store shows what he asked for, and a note otherwise |
| 9. A 1:1 End hangs, he leaves the view and starts a Video call in another chat, which stays on screen | that call's camera stops if the End is answered after all | that End leaves the camera of the later call alone |
| 10. A Start asks for a thread that never comes, and while it waits a message that he sends gives the chat its thread | the button stays disabled, no note | at the deadline of the thread request the Start note in that thread, or no note if its call is live here by then |

In 8, a dropped answer is neither recorded in the fence (`ui/src/store/callLiveFence.ts`) nor sent to the other tabs (`callLiveChannel.ts`). So it cannot replace what the notice said.

**Decisions**

- **A deadline is right.** The row's worry is a Start that the vessel stores after the page gave up. That state already exists whenever an answer is lost, and the notes say "did not confirm", which stays true.
- **The late answer is dropped, not applied.** Once the button works he can Start and then End. A late confirmation of the first Start would then mark an ended call live here and in the other tabs (TH:681-687).
- **15 s** is the deadline of the page's other reads. What would change it: evidence that these writes ordinarily take longer.
- **Inside `setMeetingActive`,** because all three callers need it and it is where the answer is recorded and published. A deadline in each caller would come after that.
- **Raced and aborted.** The race bounds the wait also if the body never comes. The abort ends the request.
- **An End stops the camera at the press.** BF-1213 stops it whatever the answer is, because he asked to end, so the answer has no part in it. The stop is for the page's one camera. After a wait it could stop the camera of a later call in another chat, and with the deadline a hung End could do so as well. What BF-1213 decided for a refused End stays: his press turns the camera off although the call goes on. What he does with the camera after the press is his choice, and the deadline does not undo it. A call on screen whose end this view sees also stops the camera through PC's effect (PC:1501-1511), as before.
- **The note names the thread that the chat has when the thread request fails or expires.** At the press it had none, and the Send button works while a Start waits (PC:3854). A message that he sends in that time can set the chat's thread (PC:2450, 2489), and a note for "no thread" would then not show. If that thread's call is live here by then, there is nothing to try again. A thread that comes after the note is not covered (Limits).

**Timers and requests.** One timer for each write, and one for the thread request of a Start from a chat without a thread. Each is cleared when its answer comes. No new request.

### Limits

- **A Start from a chat without a thread** makes two requests, each with its own deadline, so it can wait up to 30 s.
- **The vessel can still store a press that the page gave up on.** The page can learn it from a later thread read, from a later press that is confirmed or from another tab's notice. Examples of a read: he opens the chat from the Chats list (`ChatsPanel.tsx:375-383`), the sidebar mounts (`ThreadSidebar.tsx:592`), or he follows a link to the chat (`ui/src/navigation/destinations.ts:271-279`). A call that becomes live by a read or a notice starts no camera and asks for no greeting.
- **While the vessel holds such a Start,** a message of his that the chat route passes on to the crew member as a direct-message turn gets the guidance for a live call, if the route has read the thread as live (`src/probos/routers/agents.py:3125-3166, 3846`; `src/probos/cognitive/live_call.py:74-97`). A `/personality` command, or `/mode` where it is switched on, is answered before that and gets none (`agents.py:3173-3217, 3225-3243`). An End clears the flag when it commits, and a later Start can set it again. While the page shows the chat as not live, its button offers only Call. So to end such a call here, the page first has to show it as live: by a Call that is confirmed, or by such a read or notice.
- **A Start note that was recorded while the chat had no thread** no longer shows once the chat gets one, for example by a message that is answered after the note, as before. Only a thread that is there when the note is recorded is named in it.
- **If the vessel handles a hung Start after a later End,** it holds the call as live and the page shows it ended, until the page learns it by such a read, press or notice.
- **An End turns the camera off at the press,** also if it is then not confirmed and the call goes on. He can turn it on again in the call view (`MeetingView.tsx:320-322`), during the wait or after it. It then stays on when the wait ends, unless the call on screen has ended, and until something else turns it off, such as that button or another End. On the base the answer to the waiting End, when it came, stopped it.
- **Group: each press sends its own write,** as before, and two Ends that are both confirmed within their deadlines post two lines (section 9). If a first Start hangs while a later Start and then an End are confirmed before the first one's deadline, a Start note shows at that deadline, provided that the chat has stayed on screen since that press and its call is not live here at that moment (GH:135-138). If he left the chat and came back, its header is a new one and has no note. If the call is live again by then, for example from another tab, there is no note. The note is true of the first press. On the base a first Start that failed after them did the same under the same conditions.
- A browser can run timers late in a tab that is in the background.
- The renames and other writes of TH have no deadline, as before.

### Rejected

- **Stopping the camera at the deadline, if it is still this call's.** `useCameraStream.ts` has no owner to ask, and a check of the chat on screen misses a camera that something else started.
- **Not stopping the camera at a deadline.** A hung End would keep sending after he asked to end.
- **A Start note for the crew member alone,** without a thread. It would show in his other threads too.
- **Applying a late answer if no newer press was made.** It needs a counter for each thread, and it could start the camera after the page had said that the call was not confirmed.
- **No deadline but a way out** (a Cancel). It is a new control for what a second press does.
- **Moving `requestProgressThread` into a shared module for all.** It would move a function that three other reads use. `setMeetingActive` has no outer signal to follow, so it needs only the timer and the race.
- **Disabling the group's button while it waits.** It is not in the row (section 9).

## 3. The change

Each SEARCH occurs once in its file.

**TH-1.** The deadline's constant. RS imports nothing, so there is no cycle.

```
<<<<<<< SEARCH
import { jsonPost, readJson } from '../../utils/crewScopeFetch';
=======
import { jsonPost, readJson } from '../../utils/crewScopeFetch';
import { RESOURCE_TIMEOUT_MS } from '../../utils/resourceState';
>>>>>>> REPLACE
```

**TH-2.** The PATCH takes a signal. `patchThread` passes none, so its request stays as it is.

```
<<<<<<< SEARCH
async function requestThreadPatch(
  threadId: string,
  body: PatchThreadBody,
): Promise<AD791aChatThreadView | null> {
  try {
    const res = await fetch(`/api/threads/${encodeURIComponent(threadId)}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
=======
async function requestThreadPatch(
  threadId: string,
  body: PatchThreadBody,
  signal?: AbortSignal,
): Promise<AD791aChatThreadView | null> {
  try {
    const res = await fetch(`/api/threads/${encodeURIComponent(threadId)}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      ...(signal === undefined ? {} : { signal }),
    });
>>>>>>> REPLACE
```

**TH-3.** The deadline. `requestThreadPatch` never rejects, so the timer is cleared on every path.

```
<<<<<<< SEARCH
  const updated = await requestThreadPatch(threadId, { meeting_active: active });
=======
  // BF-1218 (#2034 F502): a press without a whole answer by the deadline was not confirmed. The request is ended, and an
  // answer that still comes is dropped, because he may have pressed again by then. The vessel can have stored the press.
  const controller = new AbortController();
  let timer: ReturnType<typeof setTimeout> | undefined;
  const expired = new Promise<null>((resolve) => {
    timer = setTimeout(() => { resolve(null); controller.abort(); }, RESOURCE_TIMEOUT_MS);
  });
  const updated = await Promise.race([
    requestThreadPatch(threadId, { meeting_active: active }, controller.signal), expired,
  ]);
  clearTimeout(timer);
>>>>>>> REPLACE
```

**PC-1.** The thread of a Start from a chat that has none.

```
<<<<<<< SEARCH
        const thread = await getOrCreateAgentThread(agentId);
=======
        // BF-1218 (#2034 F502): with a deadline of its own, as the write below has in `setMeetingActive`.
        const thread = await requestProgressThread(
          (signal) => getOrCreateAgentThread(agentId, signal), new AbortController().signal, RESOURCE_TIMEOUT_MS,
        );
>>>>>>> REPLACE
```

A thread that comes late is not adopted. The next Start gets the same one from the vessel, as long as it is still the oldest one with this crew member alone that is not archived and is in no project (`src/probos/threads/__init__.py:1262-1275`).

**PC-2.** The note of a Start whose thread request failed.

```
<<<<<<< SEARCH
          setUnconfirmedCall({ agentId, threadId: activeThreadId });
=======
          // BF-1218: a message that he sent meanwhile can have given the chat its thread. The note is then that thread's, and a
          // call that is live there by now needs none.
          const known = useStore.getState().threadIdByAgent.get(agentId);
          if (!isCallLiveNow(known)) setUnconfirmedCall({ agentId, threadId: known });
>>>>>>> REPLACE
```

**PC-3.** An End stops the camera at the press.

```
<<<<<<< SEARCH
    setUnconfirmedEnd(null); // BF-1213: a new press
    try {
      const updated = await setMeetingActive(activeThreadId, false);
      if (updated) useStore.getState().setChatThread(updated);
      // BF-1213 (#2034 F500): a call that this tab still holds as live has no confirmed end. Another tab's notice can have
      // ended it by now: then there is nothing to say.
      if (isCallLiveNow(activeThreadId)) setUnconfirmedEnd(activeThreadId);
      void stopCameraStream(); // BF-1213: whatever the answer was, as he asked to end
=======
    setUnconfirmedEnd(null); // BF-1213: a new press
    // BF-1218 (#2034 F502): the camera stops whatever the answer will be (BF-1213), and before the wait: it is the page's one
    // camera, so a stop after the wait could be that of a later call in another chat.
    void stopCameraStream(); // BF-1218: as he asked to end
    try {
      const updated = await setMeetingActive(activeThreadId, false);
      if (updated) useStore.getState().setChatThread(updated);
      // BF-1213 (#2034 F500): a call that this tab still holds as live has no confirmed end. Another tab's notice can have
      // ended it by now: then there is nothing to say.
      if (isCallLiveNow(activeThreadId)) setUnconfirmedEnd(activeThreadId);
>>>>>>> REPLACE
```

## 4. Tests

**M-1.** The header's last lines and the imports.

```
<<<<<<< SEARCH
// no-emoji guard on the serialized request body.
import { describe, it, expect, vi, afterEach } from 'vitest';
import { setMeetingActive } from '../threadApi';
=======
// no-emoji guard on the serialized request body.
// BF-1218 (#2034 F502): the deadline of a Start or an End, in a describe of its own. Its doubles: a `fetch` that
// answers one PATCH and holds that answer back, the fake clock, and a recorder in the place of `publish`, which
// tells the other tabs.
import { describe, it, expect, vi, afterEach, beforeEach } from 'vitest';
import { callLiveChannel } from '../../../store/callLiveChannel';
import { callLiveMark } from '../../../store/callLiveFence';
import { RESOURCE_TIMEOUT_MS } from '../../../utils/resourceState';
import { setMeetingActive } from '../threadApi';
>>>>>>> REPLACE
```

**M-2.** The deadline itself, at the end of the file.

```
<<<<<<< SEARCH
    const body = String((fetchMock.mock.calls[0][1] as { body: string }).body);
    expect(body).not.toMatch(/\p{Extended_Pictographic}/u);
  });
});
=======
    const body = String((fetchMock.mock.calls[0][1] as { body: string }).body);
    expect(body).not.toMatch(/\p{Extended_Pictographic}/u);
  });
});

/** BF-1218 (#2034 F502). Three doubles: `fetch`, which refuses every request but the PATCH of `t1`, records them all and
 *  holds its one answer until `give`; the clock; and `publish`, which
 *  records the notices to the other tabs. The fence's record is real: `callLiveMark()` counts what was recorded. */
describe('BF-1218: a Start or an End that gets no answer', () => {
  type Mode = 'as a real fetch' | 'ignores the abort' | 'late body';
  let notices: unknown[] = [];

  function holdPatch(mode: Mode): { sent: Array<[string, RequestInit]>; aborted: () => boolean; give: () => void } {
    const sent: Array<[string, RequestInit]> = [];
    let give = (): void => {};
    const body = new Promise<unknown>((resolve) => { give = () => { resolve(sampleThread); }; });
    vi.stubGlobal('fetch', (url: string, init: RequestInit = {}) => {
      sent.push([url, init]); // a refused one too: the code under test may swallow the refusal, so each case checks the list
      if (init.method !== 'PATCH' || url !== '/api/threads/t1') return Promise.reject(new Error(`a surprise request: ${url}`));
      const answer = { ok: true, json: () => body };
      if (mode === 'late body') return Promise.resolve(answer);
      const answered = body.then(() => answer);
      if (mode === 'ignores the abort') return answered;
      const ended = new Promise<never>((_resolve, reject) => {
        init.signal?.addEventListener('abort', () => { reject(new DOMException('The operation was aborted.', 'AbortError')); });
      });
      return Promise.race([answered, ended]);
    });
    return { sent, aborted: () => sent[0]?.[1].signal?.aborted ?? false, give: () => { give(); } };
  }

  /** What the press came to: empty while it waits. */
  function press(active: boolean): unknown[] {
    const outcomes: unknown[] = [];
    void setMeetingActive('t1', active).then((outcome) => { outcomes.push(outcome); });
    return outcomes;
  }

  const wait = (ms: number) => vi.advanceTimersByTimeAsync(ms);
  const requests = (sent: Array<[string, RequestInit]>) => sent.map(([url, init]) => [init.method, url, init.body]);
  const patch = (active: boolean) => ['PATCH', '/api/threads/t1', JSON.stringify({ meeting_active: active })];

  beforeEach(() => {
    vi.useFakeTimers();
    notices = [];
    vi.spyOn(callLiveChannel(), 'publish').mockImplementation((notice) => { notices.push(notice); });
  });

  afterEach(() => { vi.useRealTimers(); });

  it.each([['Start', true], ['End', false]] as const)('D-1 [%s] answers null at the deadline and ends the request', async (_label, active) => {
    const held = holdPatch('as a real fetch');
    const outcomes = press(active);
    try {
      await wait(RESOURCE_TIMEOUT_MS - 1);
      expect(requests(held.sent), 'premise: one request').toEqual([patch(active)]);
      expect(outcomes, 'still waiting').toEqual([]);
      expect(held.aborted()).toBe(false);

      await wait(1);
      expect(outcomes).toEqual([null]);
      expect(held.aborted(), 'the request was ended').toBe(true);
    } finally {
      held.give();
      await wait(0);
    }
    expect(outcomes).toEqual([null]);
    expect(requests(held.sent)).toEqual([patch(active)]);
    expect(notices).toEqual([]);
    expect(callLiveMark()).toBe(0);
  });

  it.each(['ignores the abort', 'late body'] as const)('D-2 [%s] drops what comes after the deadline', async (mode) => {
    const held = holdPatch(mode);
    const outcomes = press(true);
    try {
      await wait(0);
      expect(requests(held.sent), 'premise: one request').toEqual([patch(true)]);
      expect(outcomes, 'premise: it waits').toEqual([]);

      await wait(RESOURCE_TIMEOUT_MS);
      expect(outcomes).toEqual([null]);
    } finally {
      held.give();
      await wait(0);
    }
    expect(outcomes).toEqual([null]);
    expect(requests(held.sent)).toEqual([patch(true)]);
    expect(notices, 'no other tab was told').toEqual([]);
    expect(callLiveMark(), 'nothing was recorded').toBe(0);
  });

  it('D-3 an answer just before the deadline counts, and the deadline goes with it', async () => {
    const held = holdPatch('as a real fetch');
    const outcomes = press(true);
    try {
      await wait(RESOURCE_TIMEOUT_MS - 1);
      expect(requests(held.sent), 'premise: one request').toEqual([patch(true)]);
      expect(outcomes, 'premise: it waits').toEqual([]);
    } finally {
      held.give();
      await wait(0);
    }
    expect(outcomes).toEqual([sampleThread]);
    expect(notices).toEqual([{ threadId: 't1', live: true }]);
    expect(callLiveMark()).toBe(1);
    expect(vi.getTimerCount(), 'no timer is left').toBe(0);
    await wait(RESOURCE_TIMEOUT_MS);
    expect(held.aborted()).toBe(false);
    expect(requests(held.sent)).toEqual([patch(true)]);
  });
});
>>>>>>> REPLACE
```

**TA-1.** The header.

```
<<<<<<< SEARCH
 * The chat, the call menu, the stores and the thread requests are real. Replaced: the voice, the speech input, the meeting
 * voice, the camera, the call view and `fetch` (`ad1378Routes`).
=======
 * BF-1218 (#2034 F502): a Start or an End that gets no answer by the deadline counts as not confirmed. An End stops the camera at the press.
 * The chat, the call menu, the stores and the thread requests are real. Replaced: the voice, the speech input, the meeting
 * voice, the camera, the call view, the clock and `fetch` (`ad1378Routes`; `hold` keeps one of its answers back).
>>>>>>> REPLACE
```

**TA-2.** The constant.

```
<<<<<<< SEARCH
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
=======
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import { RESOURCE_TIMEOUT_MS } from '../../../utils/resourceState';
>>>>>>> REPLACE
```

**TA-3.** A comment that is no longer true.

```
<<<<<<< SEARCH
  // The request fails at once, as when the vessel cannot be reached. A request that never ends is not covered: it has no deadline.
=======
  // The request fails at once, as when the vessel cannot be reached. A request that gets no answer: N-1 to N-7.
>>>>>>> REPLACE
```

**TA-4.** A held request can also be answered with something else than a refusal. The existing calls are unchanged.

```
<<<<<<< SEARCH
/** The next write to `key` waits; the returned function refuses it. */
function hold(key = PATCH): () => Promise<void> {
  let answer: () => void = () => {};
  const held = new Promise<RouteSpec>((resolve) => { answer = () => { resolve(REFUSED); }; });
=======
/** The next request to `key` waits; the returned function answers it, by default with a refusal. This `fetch` rejects a
 *  request at its abort, as a real one does. An answer that ignores the abort is in `threadApi.meeting.test.ts`. */
function hold(key = PATCH, spec: () => RouteSpec = () => REFUSED): () => Promise<void> {
  let answer: () => void = () => {};
  const held = new Promise<RouteSpec>((resolve) => { answer = () => { resolve(spec()); }; });
>>>>>>> REPLACE
```

**TA-5.** The new cases, at the end of the file.

```
<<<<<<< SEARCH
    await showThread(T_X2);
    expectCall(false);
    expectNote('start');
  });
});
=======
    await showThread(T_X2);
    expectCall(false);
    expectNote('start');
  });
});

/** Lets `ms` pass, and then what that set off. */
async function wait(ms: number): Promise<void> {
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
  await pass();
}

/** He types a message and sends it. */
async function send(text: string): Promise<void> {
  const input = screen.getByPlaceholderText('Message...');
  fireEvent.change(input, { target: { value: text } });
  fireEvent.keyDown(input, { key: 'Enter' });
  await pass();
}

/** The press still waits: its button is disabled and the page says nothing. */
function expectWaiting(button: 'call-start' | 'call-end'): void {
  expect(screen.getByTestId(button), 'the button waits').toBeDisabled();
  expectNoNote();
}

describe('BF-1218: a Start or an End that gets no answer', () => {
  it('N-1 a Start says so at the deadline; he can start and end a call then, and a late answer to the first changes nothing', async () => {
    seed(true);
    await open();
    const late = hold(PATCH, confirmed);
    try {
      await press('Video');
      expect(writes(), 'premise: the Start is waiting').toEqual([START]);
      expectWaiting('call-start');
      await wait(RESOURCE_TIMEOUT_MS - 1);
      expectWaiting('call-start');

      await wait(1);
      expectNote('start');
      expectCall(false);
      expectNothingStarted();

      installed().route(PATCH, confirmed);
      await press('Video');
      expectCall(true);
      expectNoNote();
      installed().route(PATCH, ended);
      await pressEnd();
      expectCall(false);
    } finally {
      await late();
    }
    expect(writes()).toEqual([START, START, END]);
    expectCall(false);
    expectNoNote();
    expect(mocks.startCameraStream, 'the camera of the second Start').toHaveBeenCalledTimes(1);
    expect(callsTo(CHAT_X), 'the greeting of the second Start').toHaveLength(1);
  });

  it('N-2 an End stops the camera at the press and says so at the deadline; the next End ends the call', async () => {
    await openLive();
    const late = hold(PATCH, ended);
    try {
      await pressEnd();
      expect(writes(), 'premise: the End is waiting').toEqual([END]);
      expectWaiting('call-end');
      expect(mocks.stopCameraStream, 'the camera stops at the press').toHaveBeenCalledTimes(1);
      await wait(RESOURCE_TIMEOUT_MS - 1);
      expectWaiting('call-end');

      await wait(1);
      expectNote('end');
      expectCall(true);
      expect(mocks.stopCameraStream, 'and not again at the deadline').toHaveBeenCalledTimes(1);
    } finally {
      await late();
    }
    expectNote('end');
    expectCall(true);

    installed().route(PATCH, ended);
    await pressEnd();
    expect(writes()).toEqual([END, END]);
    expectCall(false);
    expectNoNote();
  });

  it.each([['Start', false], ['End', true]] as const)('N-3 [%s] says nothing at the deadline when another tab has done it by then', async (_label, isLive) => {
    if (isLive) {
      await openLive();
    } else {
      seed(true);
      await open();
    }
    const late = hold();
    try {
      await (isLive ? pressEnd() : press('Video'));
      expect(writes(), 'premise: the write is waiting').toEqual([isLive ? END : START]);
      expectWaiting(isLive ? 'call-end' : 'call-start');
      otherTabSays(!isLive);
      await pass();
      expectWaiting(isLive ? 'call-start' : 'call-end');

      await wait(RESOURCE_TIMEOUT_MS);
      expectCall(!isLive);
      expectNoNote();
      expectNothingStarted();
    } finally {
      await late();
    }
    expect(writes()).toEqual([isLive ? END : START]);
  });

  it('N-4 a Start from a chat without a thread says so when the thread does not come, and a late thread is not adopted', async () => {
    seed(false);
    await open();
    const late = hold(MAKE_X, () => ({ body: mkThread(T_X, false) }));
    try {
      await press('Audio');
      expect(callsTo(MAKE_X), 'premise: a thread was asked for').toHaveLength(1);
      expectWaiting('call-start');
      await wait(RESOURCE_TIMEOUT_MS - 1);
      expectWaiting('call-start');

      await wait(1);
      expectNote('start');
      expectCall(false);
    } finally {
      await late();
    }
    expect(useStore.getState().threadIdByAgent.has(X), 'no thread was adopted').toBe(false);
    expect(writes(), 'no call was written').toEqual([]);
    expect(callsTo(MAKE_X)).toHaveLength(1);
    expectNote('start');
    expectNothingStarted();
  });

  it('N-5 the two requests of a Start from a chat without a thread each have the whole deadline', async () => {
    seed(false);
    await open();
    const thread = hold(MAKE_X, () => ({ body: mkThread(T_X, false) }));
    const call = hold(PATCH);
    try {
      await press('Audio');
      expect(callsTo(MAKE_X), 'premise: a thread was asked for').toHaveLength(1);
      expectWaiting('call-start');
      await wait(RESOURCE_TIMEOUT_MS - 1);
      expectWaiting('call-start');
      await thread();
      expect(writes(), 'premise: the Start is waiting').toEqual([START]);
      expectWaiting('call-start');
      await wait(RESOURCE_TIMEOUT_MS - 1);
      expectWaiting('call-start');

      await wait(1);
      expectNote('start');
      expectCall(false);
      expectNothingStarted();
    } finally {
      await thread();
      await call();
    }
    expect(callsTo(MAKE_X)).toHaveLength(1);
    expect(writes()).toEqual([START]);
  });

  it('N-6 an End that gets no answer leaves the camera of a later call in another chat alone', async () => {
    await openLive();
    const late = hold(PATCH, ended);
    try {
      await pressEnd();
      expect(writes(), 'premise: the End is waiting').toEqual([END]);
      expectWaiting('call-end');

      cleanup(); // he leaves the Chat tab, comes back to another chat and starts a call there
      useStore.setState({ activeProfileThreadId: T_X2 });
      installed().route(PATCH_X2, () => {
        live.add(T_X2);
        return { body: mkThread(T_X2, true) };
      });
      installed().route(CHAT_X, { body: { response: GREETING, thread_id: T_X2, title: T_X2 } });
      await open();
      expectCall(false);
      await press('Video');
      expectCall(true);
      expect(mocks.startCameraStream, 'premise: the later call has its camera').toHaveBeenCalledTimes(1);
      mocks.stopCameraStream.mockClear();

      await wait(RESOURCE_TIMEOUT_MS);
      expect(mocks.stopCameraStream, 'at the deadline of the End').not.toHaveBeenCalled();
      expectCall(true);
      expectNoNote();
    } finally {
      await late();
    }
    expect(mocks.stopCameraStream, 'after its late answer').not.toHaveBeenCalled();
    expect(writes()).toEqual([END]);
    expect(callsTo(PATCH_X2).map((call) => call.body)).toEqual([START]);
  });

  it.each([['not live', false], ['live by then', true]] as const)('N-7 [%s] a Start that waits for its thread keeps its note when a message gives the chat the thread', async (_label, isLive) => {
    seed(false);
    installed().route(CHAT_X, { body: { response: GREETING, thread_id: T_X, title: 'X' } });
    await open();
    const late = hold(MAKE_X, () => ({ body: mkThread(T_X, isLive) }));
    try {
      await press('Audio');
      expect(callsTo(MAKE_X), 'premise: a thread was asked for').toHaveLength(1);
      expectWaiting('call-start');

      await send('Hello.');
      expect(callsTo(CHAT_X), 'premise: the message was sent').toHaveLength(1);
      expect(useStore.getState().threadIdByAgent.get(X), 'premise: the chat has its thread now').toBe(T_X);
      expectWaiting('call-start');
      if (isLive) {
        otherTabSays(true);
        await pass();
        expectWaiting('call-end');
      }

      await wait(RESOURCE_TIMEOUT_MS);
      expectCall(isLive);
      if (isLive) expectNoNote();
      else expectNote('start');
    } finally {
      await late();
    }
    expectCall(isLive);
    expect(callsTo(MAKE_X)).toHaveLength(1);
    expect(callsTo(CHAT_X), 'no greeting was asked for').toHaveLength(1);
    expect(writes(), 'no call was written').toEqual([]);
    expect(mocks.startCameraStream).not.toHaveBeenCalled();
  });
});
>>>>>>> REPLACE
```

**TA-6.** The voice health as the vessel sends it for the browser engine (src/probos/routers/voice.py, lines 79 to 93). It changes no existing assertion: with `browser` the page asks for no local speech model either way (PC:260-264).

```
<<<<<<< SEARCH
    'GET /api/voice/health': { body: { primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true } },
=======
    'GET /api/voice/health': { body: { primary_stt: 'browser', engine: 'browser', backend_available: false, healthy: true, model: null } },
>>>>>>> REPLACE
```

**TG-1.** The header.

```
<<<<<<< SEARCH
 * `ProfileChatTab`, without its checks of the mount and of the open thread, and takes no call.
=======
 * `ProfileChatTab`, without its checks of the mount and of the open thread, and takes no call.
 * BF-1218 (#2034 F502) has its own describe, with a third double: the clock.
>>>>>>> REPLACE
```

**TG-2.**

```
<<<<<<< SEARCH
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
=======
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
>>>>>>> REPLACE
```

**TG-3.**

```
<<<<<<< SEARCH
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
=======
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import { RESOURCE_TIMEOUT_MS } from '../../../utils/resourceState';
>>>>>>> REPLACE
```

**TG-4.** The new cases, at the end of the file. `pass`, `press` and `hold` of this file wait for the real clock, so these cases do not use them.

```
<<<<<<< SEARCH
    expect(screen.getByTestId('add-participant-button')).toHaveFocus();
    expect(ledger()).toEqual([]);
  });
});
=======
    expect(screen.getByTestId('add-participant-button')).toHaveFocus();
    expect(ledger()).toEqual([]);
  });
});

describe('BF-1218: a press of the group call button that gets no answer', () => {
  async function wait(ms: number): Promise<void> {
    await act(async () => {
      await vi.advanceTimersByTimeAsync(ms);
      for (let turn = 0; turn < 12; turn += 1) await vi.advanceTimersByTimeAsync(0);
    });
  }

  async function click(): Promise<void> {
    toggle().focus();
    fireEvent.click(toggle());
    await wait(0);
  }

  /** The next write waits; the returned function confirms it. */
  function holdConfirmed(live: boolean): () => Promise<void> {
    let answer: () => void = () => {};
    const held = new Promise<RouteSpec>((resolve) => { answer = () => { resolve({ body: room(live) }); }; });
    routes.route(PATCH, () => held);
    return async () => {
      answer();
      await wait(0);
    };
  }

  beforeEach(() => { vi.useFakeTimers(); });
  afterEach(() => { vi.useRealTimers(); });

  it.each([['End', true], ['Start', false]] as const)('W-1 [%s] says so at the deadline, and a late answer changes nothing', async (_label, live) => {
    open(live);
    const late = holdConfirmed(!live);
    try {
      await click();
      expect(ledger(), 'premise: the write is waiting').toEqual([live ? END : START]);
      await wait(RESOURCE_TIMEOUT_MS - 1);
      expectNoNote();

      await wait(1);
      expectNote(live ? END_NOTE : START_NOTE);
      expectButton(live);
    } finally {
      await late();
    }
    expect(ledger(), 'no line in the chat').toEqual([live ? END : START]);
    expectNote(live ? END_NOTE : START_NOTE);
    expectButton(live);
    expect(started).toEqual([]);
  });

  it('W-2 an End that is answered after its deadline posts no second line', async () => {
    open(true);
    const late = holdConfirmed(false);
    try {
      await click();
      expect(ledger(), 'premise: the first End is waiting').toEqual([END]);
      routes.route(PATCH, confirmed);
      await click();
      expect(ledger(), 'premise: the second End is confirmed').toEqual([END, END, LINE]);

      await wait(RESOURCE_TIMEOUT_MS);
      expectNoNote();
    } finally {
      await late();
    }
    expect(ledger()).toEqual([END, END, LINE]);
    expectNoNote();
    expectButton(false);
    expect(started).toEqual([]);
  });
});
>>>>>>> REPLACE
```

**TT-1.** The source pin. What it protects is unchanged: a Start gets the crew member's own 1:1 thread first.

```
<<<<<<< SEARCH
    expect(profileChatSource).toMatch(/getOrCreateAgentThread\(agentId\)/);
=======
    // BF-1218 (#2034 F502): the request now runs inside `requestProgressThread`, which hands it a signal and a deadline.
    expect(profileChatSource).toMatch(/getOrCreateAgentThread\(agentId, signal\)/);
>>>>>>> REPLACE
```

**On the base** (by reading), with every test block applied:

| File | Runs | Fail | First failing assertion |
|---|---|---|---|
| M | 9 | 4: D-1 (two), D-2 (two) | `expect(outcomes).toEqual([null])` after the deadline |
| TA | 33 | 9: N-1, N-2, N-4, N-5, N-6; N-3 (two); N-7 (two) | `expectNote(...)` after the deadline; for N-2 the camera at the press; for N-3 and N-7 the button in `expectCall` is still disabled; for N-6 the camera after the late answer |
| TG | 23 | 3: W-1 (two); W-2 | `expectNote(...)` after the deadline; for W-2 the last `ledger()`, which holds a second line |
| TT | 92 | 1: the changed case | the changed line |

D-3 passes on the base and guards what stays.

- **Requests.** TA and TG fail a case that asks for an unlisted request. M lists its requests in each case.
- **Held answers.** Every new case settles its own in a `finally`. Between each hold and its `try` stands only the call that starts the press in M, which cannot throw.
- **Two existing cases do not,** and stay as they are here; section 9 files them. `callLive.bf1027.test.ts:215-232` and `ProfileChatTab.bf1027.test.tsx:672-697` assert before they release their PATCH. If such an assertion fails, the new timer runs on for up to 15 s in a run that is already red. It then only gives `null`, which records nothing in the fence and sends nothing to the other tabs. On the base that wait never ends.
- **Timers,** by reading. TA mounts PC for 15 to 30 s of the fake clock. Nothing in it polls: the voice health and the settings are read once, and the microphone is in push-to-talk by default (PC:157-160). The deadline of PC's thread read (PC:1005) is cleared by its answer.
- **Focus.** TG's `expectNote` checks it, and `click` sets it first. TA asserts none.

**Who uses these functions.** `setMeetingActive|handleStartCall|handleEndCall|callBusy` over `ui/src` and `ui/e2e` finds 65 lines in 14 files, none in `ui/e2e`.

| File | Lines | What it says about the wait or the notes |
|---|---|---|
| PC, GH, TH, `callLiveChannel.ts`, `callLiveFence.ts` | 16, 2, 2, 1, 1 | production; the last two are comments |
| M | 7 | the request, the answer, `null` on a refusal. Its exact check uses `objectContaining`, so the signal does not break it |
| `callLive.bf1027.test.ts` | 13 | the notice, the fence, and a source census that still holds: `setMeetingActive` keeps its signature and its `recordCallLive(` |
| `GroupChatHeader.meeting`, `.transcript`, `.a11y`; `innerLayers.focusReturn.ad1308s3a` | 8, 9, 1, 1 | replace `setMeetingActive`, so they do not run the deadline |
| `ProfileChatTab.ad1062`, TT, `MobileShell.conversation.ad1308s3b` | 2, 1, 1 | a comment and a title; the pin (TT-1); a comment |

TA and TG reach the function through the buttons and check the notes. TA also checks the disabled button (TA:252, 435). `ProfileChatTab.bf1027`, `ProfileChatTab.callGreeting.bf1023` and `ProfileChatTab.audioControl` press the buttons too. By reading, none of their cases leaves a PATCH of the flag without an answer for 15 s when it passes: two cases of the first hold one and release it within the case. W1 to W4 of `ProfileChatTab.audioControl` (`:1266-1338`) do advance a fake clock past 15 s, up to five minutes, with no such PATCH waiting.

The camera: TA's E-1, E-2 and E-6 count its stops after the answer, and the one stop at the press gives the same counts. `ProfileChatTab.bf1027.test.tsx:731-737` counts the stop of PC's effect, which does not change.

**No browser row.** The deadline is a timer and a race that the page already uses for its reads (RS:87-118; PC:426-449), and jsdom shows both. No layout or focus changes, and the notes were placed by BF-1200 and BF-1212. Three browser specs press these buttons: `ui/e2e/audio-output-control.spec.ts:130-149`, `ui/e2e/bf1027-one-call-speaker.spec.ts:560-578` and `ui/e2e/meeting-avatars.spec.ts:49`. Each gets a 200 at once, so by reading they stay green. This change does not ask for a run of them.

## 5. Enumeration

**The class:** a call control that waits for an answer without a limit. **Search:** `setMeetingActive\(` and `getOrCreateAgentThread\(` over `ui/src`, tests left out.

| Where | Verdict |
|---|---|
| PC:1568 (the thread of a Start) | repaired (PC-1) |
| PC:1581, 1604 (the 1:1 Start and End); GH:130 (the group) | repaired (TH-3) |
| PC:2148 (the thread of a send) | has a deadline, 1.5 s |
| `ui/src/navigation/conversationShell.ts:56` (opening a chat) | not a call control |
| TH:648, 673 | the definitions |

## 6. Mutation table

14 rows. Each `old` occurs once in the final file. Killers are by reading: each named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | TH | `}, RESOURCE_TIMEOUT_MS);` | `}, 2_147_483_647);` | D-1 [Start], N-1, N-2, W-1 [End], W-2 |
| 2 | TH | `resolve(null); controller.abort();` | `resolve(null);` | D-1 [Start], D-1 [End] |
| 3 | TH | `controller.signal), expired,` | `controller.signal), expired.then(() => new Promise<null>(() => {})),` | D-2 [ignores the abort], D-2 [late body] |
| 4 | TH | `controller.signal), expired,` | `controller.signal).then((late) => { if (late) recordCallLive(threadId, active); return late; }), expired,` | D-2 [ignores the abort], D-2 [late body] |
| 5 | TH | `controller.signal), expired,` | `controller.signal).then((late) => { if (late) callLiveChannel().publish({ threadId, live: active }); return late; }), expired,` | D-2 [ignores the abort], D-2 [late body] |
| 6 | TH | `}, RESOURCE_TIMEOUT_MS);` | `}, RESOURCE_TIMEOUT_MS / 2);` | D-1 [Start], D-3, N-1 |
| 7 | TH | `clearTimeout(timer);` | `void timer;` | D-3 |
| 8 | TH | `{ meeting_active: active }, controller.signal)` | `{ meeting_active: active })` | D-1 [Start], D-1 [End] |
| 9 | PC | `(signal) => getOrCreateAgentThread(agentId, signal), new AbortController().signal, RESOURCE_TIMEOUT_MS,` | `() => getOrCreateAgentThread(agentId), new AbortController().signal, 2_147_483_647,` | N-4 |
| 10 | PC | `new AbortController().signal, RESOURCE_TIMEOUT_MS,` | `new AbortController().signal, 1500,` | N-4, N-5 |
| 11 | PC | `setUnconfirmedCall({ agentId, threadId: known });` | `setUnconfirmedCall({ agentId, threadId: activeThreadId });` | N-7 [not live] |
| 12 | PC | `if (!isCallLiveNow(known)) setUnconfirmedCall(` | `setUnconfirmedCall(` | N-7 [live by then] |
| 13 | PC | `void stopCameraStream(); // BF-1218: as he asked to end` | (none) | N-2, E-1 [503] |
| 14 | PC | `const updated = await setMeetingActive(activeThreadId, false);` | `const updated = await setMeetingActive(activeThreadId, false); void stopCameraStream();` | N-2, N-6 |

- **Row 1** is the base for the write, and **row 9** for the thread request. **Row 3** aborts without racing. **Rows 4 and 5** let a late answer be recorded or published. **Row 10** uses the deadline of a send. **Row 11** is the base's note. **Row 14** stops the camera after the wait as well.
- **Bounded.** Every row changes one request's wait, what follows its answer, or the camera's stop at a press. No row changes an effect, a dependency or a public signature, so none can loop. Rows 1, 3 and 9 can leave a promise pending, and no case awaits it.

The campaign runs once, on the reviewed tree. Its baseline is M, TA and TG (65 runs), and every row runs the three. Record the base tree and the sha256 of TH, PC, M, TA and TG.

## 7. Milestones

One Builder delegation, about 18 tool calls; stop and report at 28. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in TH, PC, GH, RS, a test file of section 0 or the route helper since the tree in the header goes to the Architect.
2. **Applies all blocks** in a scratch tree, records the six sha256, and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of Run A (M 4, TA 24, TG 20 and TT 92 expected) and of Run B.

| Run | Files |
|---|---|
| A (4) | M, TA, TG, TT |
| B (14) | `ui/src/store/__tests__/callLive.bf1027`; `ui/src/components/sidebar/__tests__/threadApi.agentThread`; `ui/src/__tests__/ThreadSidebar.contextMenu`, `ThreadSidebar.move-thread-to-project`; and in `ui/src/components/profile/__tests__/`: `ProfileChatTab.bf1027`, `ProfileChatTab.callGreeting.bf1023`, `ProfileChatTab.audioControl`, `ProfileChatTab.ad1062`, `GroupChatHeader.test`, `GroupChatHeader.meeting`, `GroupChatHeader.transcript`, `GroupChatHeader.a11y`, `LiveToolProgress`, `innerLayers.focusReturn.ad1308s3a` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Act lines.** Count `not wrapped in act` in both streams of each run, for each file, on the base and on the candidate. The new cases are expected to add none. A rise in any file goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | the test blocks on the base; Run A | 157 run, 17 fail and 140 pass, each failure at the assertion of section 4, no hang |
| M2 | TH-1 to TH-3 and PC-1 to PC-3; Runs A and B | A 157 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 14 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- A Start or an End that is answered within the deadline, and its note, greeting and "Meeting ended" line. A Start's camera too. Two exceptions: an End still stops the camera whatever the answer is, but now at the press and not after the answer; and if the thread request of a Start is refused after a message gave the chat its thread, the note is that thread's (PC-2).
- The notes' words, places and clearing.
- The body of the request, and what TH returns for an answer.
- `patchThread` and its callers: renaming, pinning, archiving and moving a chat still send no signal.
- `getOrCreateAgentThread` itself, its use in a send and in navigation.
- GH, the call menu, the call view, `useCameraStream.ts` and the vessel.

## 9. Follow-ups (not here)

**No row is closed, and one new row is filed** (after the amendment). F502 on #2034 stays open and is not ticked. After the merge it gets an amendment:

- **Repaired here:** the deadline of the 1:1 Start (both requests), of the 1:1 End and of the group's call button, and the camera that goes on while a 1:1 End waits (dump lines 3872 and 4045-4046). A press that the vessel stores late is a limit.
- **Still open:** the last sentence of its group half (dump line 4045): two confirmed Ends post two "Meeting ended" lines. P4, ordinary reach (a double press of the group's End), pre-existing, by reading, size small. The button is not disabled while a write runs and the handler has no guard (GH:127-130, 285-292). Each End that is confirmed within its deadline posts its line (GH:141-153). One that is confirmed later posts none since this change.
  - **A likely repair:** ignore a press while one waits. It has to say so, because the button would look enabled.
  - **Owner:** the HXI lane. It overlaps F518 (a line whose own post fails is lost) in the handler only.

**The new row** (P4, injected-only; pre-existing in its cause; by reading; size: no): **two test cases do not release the PATCH they hold when an assertion fails first.**

- **Where:** `ui/src/store/__tests__/callLive.bf1027.test.ts:217-226` and `ui/src/components/profile/__tests__/ProfileChatTab.bf1027.test.tsx:674-697`.
- **Effect:** the write stays unsettled after the case. On the base it waits for good. Since this change its timer ends the wait after up to 15 s with `null`.
- **Reach:** a failing assertion in one of the two cases. No green run and no product path reaches it.
- **Likely repair,** when either file is next edited: release the held request in a `finally`, before the resets of `afterEach`.
- **In the same row,** the size finding of round 2 of the contract review (P4, test code only): TA's helper `send` has one caller, N-7. Inline it when TA is next edited.
- **Owner:** the HXI lane. Search terms: `callLive.bf1027`, `ProfileChatTab.bf1027`, `holdFetch`, `holdPatch`, `releasePatch`, `held request`.

**Searched in the dump** (lines that hold the term):

| Term | Lines | About |
|---|---|---|
| `never answers` | 4 (1816, 2273, 3250, 3876) | New chat in a sidebar; a worklet load; a screen share; F502 itself |
| `no deadline` | 5 | F502 and its amendment; the screen share (3250); the board's template read (3979) |
| `callBusy` | 3 | F502 (2), F334 |
| `getOrCreateAgentThread` | 2 (950, 3876) | a thread dropped from the store; F502 |
| `setMeetingActive` | 5 | the rows of the batches before; F502 |
| `Meeting ended` | 6 (3477, 3866, 3869, 3870, 4039, 4045) | F501, F518 and F502's amendment; the two lines are in F501's Done line (3870) and in F502's amendment (4045), which already owns them |
| `callLive.bf1027` | 0 | |
| `ProfileChatTab.bf1027` | 1 (955) | F236: how many thread reads one case expects |
| `holdFetch`, `holdPatch`, `releasePatch` | 0 | |
| `held request` | 5 (1709, 1733, 1735, 1739, 2045) | F293, ticked: the same fault in three test files of the Bridge |

**F334** (the focus that a disabled button drops) stays as it is. **For the main lane (vessel):** nothing.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. For every row of section 2's table, under the conditions stated above it, the page does what the row says, on the base and on the candidate. No text promises a visible note or an enabled button where PC draws no call bar or the group header is not drawn.
2. A Start or an End without a whole answer after 15 s gives `null`, whether the transport honours the abort or not. Nothing that comes later is recorded in the fence, sent to the other tabs or written to the store.
3. An answer within the deadline has the same effects as on the base, with two exceptions: an End stops the camera at its press and not after the answer, and the note of a Start whose thread request is refused follows property 10. It leaves no timer.
4. A Start from a chat without a thread has a deadline for each of its two requests. A late thread is not adopted.
5. `patchThread` sends the same request as on the base.
6. The 16 new runs of section 4's table and TT's changed case fail on the base at the named assertion, and D-3 passes there. No run makes a request that is not listed, and none of the new ones leaves a held answer behind.
7. The files compile under `strict`, and each `old` of section 6 occurs once in the final file.
8. The comments, the Limits, the pull request's text and the documents say what the code does.
9. No answer to an End and no deadline of one stops a camera that was started after its press, except through PC's effect when this view sees its own call end.
10. A Start whose thread request fails records its note for the thread that the chat has by then, and records none if that call is live here.

## 11. Tracking

- **Number:** BF-1218, the first of the lane's range BF-1218 to BF-1223 (claimed on #2173 in `8290360931`). The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt, in ASCII. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1218 -- A Start or an End of a call that gets no answer counts as not confirmed after 15 seconds (<date>, #2034 F502)
- **The rule.** If the vessel has not fully answered the request of a Start or an End after 15 s, the page ends the request and treats the press as not confirmed. This holds for the 1:1 chat and for a group. That press then no longer disables the button of a 1:1 chat. If the view that he pressed in (for a group, the header of that chat) is still mounted, the existing note is recorded, unless the page shows by then what he asked for.
- **Where the note is drawn did not change.** The note and the button of a 1:1 chat are in its call bar, which is there while its own crew member is known as crew and the chat has fewer than two known crew participants. The note of a group is in its header, while that header stays mounted and the page's store holds the chat.
- **A late answer is dropped.** By then he can have pressed again, and an old Start that is confirmed late would mark an ended call live in this tab and in the others. So it is not recorded, not sent to the other tabs and not written to the store.
- **Two requests, two deadlines.** A Start from a chat without a thread first asks for the thread. Each request has its own 15 s, so that Start can wait up to 30 s. If the request for the thread fails or runs out of time, and a message gave the chat its thread while that request still waited, the note of the Start is recorded for that thread, unless the thread's call is already live here. If the chat gets its thread only after the note, the note no longer shows, as before.
- **End call in a 1:1 chat stops the camera at the press.** Before, it stopped it after the answer, whatever the answer was. The page has one camera, so a stop after the wait could hit a later call in another chat.
- **What it does not cover.** The vessel can still store a press that the page gave up on, and the two can then disagree until the page learns it from a later thread read, a confirmed press or a notice from another tab. An End turns the camera off at the press, also if it is then not confirmed and the call goes on. He can turn it on again, and it then stays on when the wait ends, unless the call on screen has ended. In a group each press still sends its own write: two confirmed Ends still post two "Meeting ended" lines, for which F502 stays open. A first Start of a group that hangs can bring its note after a later call was started and ended. Two older test cases do not release the request they hold when an assertion fails first: a new follow-up row (P4, injected-only).
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), in ASCII, with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1218 (<date>), #2034 -- A Start or an End of a call that gets no answer counts as not confirmed after 15 seconds.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: F502 stays open on #2034 for one part (P4, ordinary reach, pre-existing, size small: two confirmed Ends of a group call post two "Meeting ended" lines). One new row (P4, injected-only, pre-existing in its cause, size no: two older test cases do not release the request they hold when an assertion fails first; the same row holds a test helper with one caller).
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0. Neither heading holds a status word of its parser (`:139-142`).
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: a call button that gets no answer works again after 15 seconds`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1218: a Start or an End of a call that gets no answer counts as not confirmed after 15 seconds (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1218 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - When the vessel did not answer a start or an end of a call, the call button of a 1:1 chat stayed disabled and the page said nothing. In a group the page said nothing.
  - Now the page ends such a request after 15 seconds, and that press no longer disables the call button of a 1:1 chat. If the chat has stayed on screen, the page then says that the vessel did not confirm the press, unless the call is already as he wanted it. In a 1:1 chat that text is beside the call button, and both are there only while the chat has fewer than two known crew participants. In a group it is in the chat's header. An answer that comes later is ignored.
  - A start from a chat that has no thread yet makes two requests with 15 seconds each, so it can take up to 30 seconds. If the first one fails or runs out of time, and a message gave the chat its thread while it still waited, the text is recorded for that thread, unless its call is already live on the page.
  - End call in a 1:1 chat now turns the camera off at the press, before the vessel answers, and no longer after the answer. This is so also if the end is then not confirmed and the call goes on. He can turn the camera on again, and it then stays on when the wait ends, unless the call on screen has ended.
  - What it does not do: the vessel can still have stored the press. The page can then learn it from a later read, a later press that is confirmed or another tab. Two presses of a group's End call that are both confirmed still post two "Meeting ended" lines.
  - Tested in jsdom, not in a browser.
- The review summary in the pull request states `Size findings: <n>` and names each. The contract review has brought 1 so far, filed (a test helper with one caller, in the new row of section 9).
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite with this change alone on the read tree, predicted: **632** files, **7,933** passed, 1 skipped (the measured base: 632 files, 7,916 passed, 1 skipped). On the batch tree, add 17 passed and no file to its own base, which the orchestrator measures again.

**The Captain:** no live check. The case needs a vessel that hangs.

## 13. Acceptance criteria

1. Every case of section 4 behaves as it says, on the base and on the candidate.
2. All 14 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: #1368's deadline and its race with an abort (RS:87-118), and PC's own `requestProgressThread`. **External.** None searched: this is our own request and its answer.

**Blind spots that the row does not name**

- The hung press disables the button of every 1:1 chat in that view, not only of the chat it was pressed in.
- A late confirmation of a Start would mark an ended call live in the other tabs as well (D-2).
- The body can hang after the status has come (D-2 [late body]).
- A hung group End that is confirmed late posts a second line (W-2).
- Another tab can do what he asked while he waits (N-3).
- An End that is settled late stops the camera of a later call in another chat (N-6). The contract review found it.
- A message can give the chat its thread while a Start waits for one (N-7). The contract review found it.
- A 1:1 chat can get a second known crew participant while a press waits. Its call bar then goes, with the note and the button, as before (section 2). The contract review found it.

## 15. Verified Against Codebase (2027-01-01, tree `7a197de60`)

| Claim | Line |
|---|---|
| the write; what it records and publishes | TH:574-590; 673-689 |
| the thread request and its optional signal | TH:648-665 |
| the busy state, Start and End | PC:1476; 1561-1598; 1599-1615 |
| the race with an abort, and its three uses | PC:426-449; 1004, 2147, 2477 |
| the notes of the 1:1 chat | PC:1478-1487, 1588, 1608 |
| where the 1:1 note and button are drawn | PC:1425-1427, 1618, 2830-2855 |
| where the group's button and note are drawn | GH:67, 285, 386-393 |
| the group's handler and its button | GH:127-154; 285-306 |
| the group header is drawn by the chat | PC:2885 |
| the vessel's handler and its write | `src/probos/routers/threads.py:372-386`; `src/probos/threads/__init__.py:488-544` |
| the source census of TH | `ui/src/store/__tests__/callLive.bf1027.test.ts:490-508` |
| the fence and the channel are reset before each test | `ui/src/test/setup.ts:40-41` |
| a held request of the route helper rejects at its abort | `ui/src/__tests__/helpers/ad1378Routes.ts:145-153` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no other production caller writes the flag | `setMeetingActive\(` over `ui/src`, tests left out | PC:1581, 1604; GH:130; TH:673 |
| TH has no timer or controller today | `clearTimeout\|setTimeout\|AbortController\|resourceState` in TH | 0 |
| no test replaces RS | `vi\.mock` of `resourceState` over `ui/src` | 0 |
| the SEARCH of PC-1 occurs once | `await getOrCreateAgentThread\(agentId\)` in PC | 1568 only |
| the SEARCH of PC-2 occurs once | `setUnconfirmedCall\(\{ agentId, threadId: activeThreadId \}\)` in PC | 1570 only |
| the SEARCH of PC-3 occurs once | `setUnconfirmedEnd\(null\)` in PC | 1602 only |
| PC stops the camera in two places | `void stopCameraStream\(\)` in PC | 1510 (the effect), 1609 (the End) |
| the camera has no owner to ask | `^export ` in `ui/src/hooks/useCameraStream.ts` | `getCameraStream`, `forceNextFrame`, `startCameraStream`, `stopCameraStream`, `_testReset` |
| a message sets the chat's thread | `setThreadForAgent\(requestAgentId, (data.thread_id\|unheld)\)` in PC | 2450, 2489 |
| the number is not used | `BF-1218` and `bf1218` over the tree; `git log --all --grep=BF-1218` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V` and `^# ProbOS Progress` | `DECISIONS.md:11`; `PROGRESS.md:1` |

(`\|` stands for the bar.)

Not run for this prompt: any test, build, type check, block checker or browser.

## Build notes

Built on 2027-01-01 (the lane's local date; clock times below are UTC, written with `Z`: a time from 00:00Z to 08:00Z is of 2027-01-02 and any other time is of 2027-01-01), in the work tree `D:\ProbOS-worktrees\speech-hxi-f237` on the branch `fix/bf-1218-a-start-or-an-end-of-a-call-that-gets-no-answer-counts-as-not-confirmed-after-15-seconds-and-its-button-works-again-20270101`, cut from `2dde57967d8ae35a6a30fe2e7f42ecd10d3f14e3` (`2dde57967`: the merge of batch 15's pull request #2371 into `origin/main` at 18:49:02Z; its `ui` tree is `94ab162caa42830ff4288a648efa22d431a512b3`, the `ui` tree that this contract anchors on: its "Tree of every anchor" line says that it was read at `7a197de60f82c0379c8677339084c57bd2aa8887`, batch 15's gated head, whose `ui` tree is the same), and merged, with the batch's other two slices (BF-1218, BF-1219 and BF-1220 are its three), into the batch branch `fix/bf-1218-bf-1219-bf-1220-the-hxi-batch-17-20270101`, cut from `af9061e51ef53b6971c0b23a80ca1155dac4f9c7` (`origin/main` after batch 16's pull request #2374 merged on 2027-01-02 at 00:08:59Z; that merge changes 13 paths over `a175c1725`, none under `src/`, `tests/`, `scripts/`, `config/`, `.github/` or `desktop/`, and its `ui` tree is `43957eddb26603187062166d69c62d717779951c`, which differs from the slices' base `94ab162caa42` only by the 6 `ui/` paths of batch 16) by three merge commits (`62df721c6711` for BF-1218, `286603f9fb88` for BF-1219 and `9ebe6cf3e029` for BF-1220, in that order, made at 00:47:00Z to 00:47:02Z; the batch's `ui` tree is `5bb4b0948ebbc94b02f51c363ee8e13f5e07a0c2`, which differs from `43957eddb266` only by the 11 `ui/` paths of the three items; no merge conflict arose). The draft pull request #2377 (opened at 00:47:37Z) ran its CI on the head of the three merges, `9ebe6cf3e029`, before the documents. One change for #2034 (F502): **BF-1218**: A Start or an End of a call that gets no answer counts as not confirmed after 15 seconds, and its button works again. UI and documents only; no new AD number, no vessel change. The numbers BF-1218 to BF-1223 were claimed on #2173 (`8290360931`), BF-1218 among them. The orchestrator enumerated the BF numbers again on 2027-01-02 at 00:48Z, before the documents (`enum_bf_numbers.py <tree> --floor 1200`; the record is `bf-enum-b17-0048z.txt` in the lane's files, and `bf-enum-b17-0048z-commits.txt` and `bf-enum-b17-0048z-notes.txt` list the commits and the notes of #2173 that name the numbers BF-1218 to BF-1223): the git subjects of all refs and the prompt files of every work tree name BF-1218, BF-1219 and BF-1220 only for this batch's own changes (ten commits by their subjects: for BF-1218 the contract commit, the code commit and the merge commit; for BF-1219 the contract commit, one revision of its contract, the code commit and the merge commit; for BF-1220 the contract commit, the code commit and the merge commit; and the three contracts), and the highest number in each of these two sources is BF-1220; no issue title names a number above BF-1158 and no row of the roadmap's Bug Tracker one above BF-927; and five notes of #2173 name these numbers (two of this lane, its claim `8290360931` and its END note `8294282001`, and three of the main lane: its START notes `8291025461` and `8294986937` and its MERGED note `8292615567`, which name them as this lane's), none giving one to another work item (the range BF-1218 to BF-1223 was claimed for the lane in `8290360931`; the highest number named on #2173 is BF-1224, in the main lane's note `8291025461`, which keeps BF-1203, BF-1210, BF-1217 and BF-1224 and higher for itself and names BF-1218 to BF-1223 as this lane's). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's records.

### What was built

- **The contract** `prompts/bf-1218-a-start-or-an-end-of-a-call-that-gets-no-answer-counts-as-not-confirmed-after-15-seconds-and-its-button-works-again.md` (1,073 lines): drafted by `claude-architect` (Opus 5.6) and revised by it three times, as its provenance line counts them, in three rounds of the contract review and the Architect's round-three brake. Revision 1 (55 hunks) followed round 1 (twelve findings: three P2, six P3 and three P4, eleven of ordinary reach and one injected-only; no size finding): an End stops the camera at the press (PC-3, with the case N-6 and the mutation rows 13 and 14: a timed-out End would otherwise stop the camera of a later call in another chat, the first P2); the note of a Start whose thread request fails names the thread that a message gave the chat meanwhile, unless that thread's call is live here (PC-2, with the case N-7 and the rows 11 and 12: the second P2); F502 stays open with an amendment and no new row (the draft closed it with a filed part still unfixed: the third P2); the `fetch` double of M refuses and records any request but the PATCH, and its cases end with the exact ledger; TA-6 changes one fixture (the voice health as the vessel sends it for the browser engine); the texts name their conditions; and the injected-only item (two older test cases leave the new deadline pending when an assertion fails first) became a Limit, and in revision 2 a follow-up row. The draft (revision 0) had 4 production blocks, 12 test blocks, 14 new runs and 10 mutation rows; revision 1 made them 6, 13, 17 and 14, and the later revisions changed none of these counts. Revision 2 (21 hunks) followed round 2 (seven findings: one P2, four P3 and two P4, and one size finding): the P2 was revision 1's own, in the mutation table (row 13's `new` cell was the backticked `(none)`, which the campaign runner would insert as an expression and not as a deletion: the cell is now the bare `(none)`); the greeting fixture of N-6 answers its own thread (one line of TA); the camera, note and guidance texts name their conditions; the two older test cases became one follow-up row with no block (the orchestrator's decision, which the Architect confirmed); the size finding is filed in that row; and one finding (N7, about the Architect's own words "the only safe split", which are not in the contract) needed no hunk. Revision 3 (13 hunks, text only) followed round 3 (one P3 finding of ordinary reach, of the text: the promise that the note shows and the button is enabled "if the view that he pressed in is still open" was broader than the render gate of the note) and the Architect's brake (recorded on #2034, comment `8294369727`): the design "holds" (PC, TH, M, TG and TT were byte-identical between rounds 2 and 3, and no finding after round 1 asks for a change of the production code), and the decision was a rescope with no fourth round: the texts now say that the note is recorded and name where it is drawn, and the group's first Start needs the chat to have stayed on screen; of the files that the blocks emit, only DECISIONS.md changed. The block checker read the committed contract CLEAN on the base's `ui` tree (it reads that tree at every commit, not the slice branch's own): 19 code blocks (6 production and 13 test), 1 tracker block, 20 SEARCH/REPLACE pairs, 0 new files and 14 mutation rows; the six base blobs that the contract's header names (TH `4aad24eef9d61438623a2fad51866c2002b1ea93`, PC `90cb15f49ffdf0e414858446ff3c2ef7ed3ead77`, M `d78e692c56a2e07b2755d5b1ebba39b89560e12c`, TA `43096fda4129e38f97b67bac7298e754f38f0099`, TG `d58c766580a4f6c34b13502d160ea1e9138af6ef` and TT `ff65a0587fafe5304ddcf6f7201ee96e80ccbd80`) are the blobs of `2dde57967`. The contract was committed once, in its final form (revision 3), before the code, as `6a1efc84c936e435eb38918c7ecc1e40886a804a` at 00:13:13Z (it adds the prompt only; its `ui` tree is the base's). The DECISIONS entry is the contract's own (its section 11, with the build's date in the place of `<date>`); the orchestrator pastes it with the build's date. The roadmap gets no row. For this change alone on the read tree the contract predicts 632 files and 7,933 passed with 1 skipped (predicted, not measured: its measured base was 632 files, 7,916 passed and 1 skipped, and this change adds 17 runs).
- **BF-1218: A Start or an End of a call that gets no answer counts as not confirmed after 15 seconds, and its button works again.** On the base, `setMeetingActive` (`ui/src/components/sidebar/threadApi.ts`, TH) awaited a plain `fetch` with no signal (`requestThreadPatch`, TH:574-590, called from TH:673-689), and a Start from a chat without a thread first awaited `getOrCreateAgentThread`, also with no signal (`ui/src/components/profile/ProfileChatTab.tsx`, PC:1568; TH:648-665). In a 1:1 chat PC cleared `callBusy` only after the answer (PC:1596, 1613), so until then the call button stayed disabled (`CallMenu.tsx:93, 119`) and nothing was said; PC stays mounted when he changes the chat, so the button of every other 1:1 chat in that view was disabled too. During an End a running camera went on, because it was stopped after the answer (PC:1609), and that stop is for the page's one camera (`ui/src/hooks/useCameraStream.ts:77-100, 335-338`): if he had left the view and started another call with Video by then, a late answer stopped that call's camera. In a group the button stayed enabled and nothing was said (`GroupChatHeader.tsx`, GH:127-140). Now `setMeetingActive` races the request against a timer of `RESOURCE_TIMEOUT_MS` (15 s, `ui/src/utils/resourceState.ts`:14, the deadline of the page's other reads). After 15 s without a whole answer it gives `null`, ends the request (it resolves `null` first and then aborts the request's signal; the race bounds the wait also if the body never comes) and ignores what comes later: a late answer is not recorded in the fence (`ui/src/store/callLiveFence.ts`), not sent to the other tabs (`callLiveChannel.ts`) and not written to the store, and the timer is cleared on every path (TH-3, TH:680-690 on the candidate; TH-2 gives `requestThreadPatch` an optional signal, which `patchThread` does not pass, so its request is as it was). The late answer is dropped and not applied, because by then he can have pressed again, and an old Start that is confirmed late would mark an ended call live here and in the other tabs. Its three callers already read `null` as "not confirmed" (PC's 1:1 Start and End, and the group's handler, GH:130): so if the view that he pressed in (PC, or for a group the header of that chat) is still mounted, `callBusy` of a 1:1 press is cleared and the existing note of BF-1200, BF-1212 or BF-1213 is recorded, unless the store shows by then what he asked for. The thread request of a Start gets a deadline of its own through `requestProgressThread`, which PC already had (PC-1, PC:1568-1571 on the candidate): a Start from a chat without a thread makes two requests with 15 s each, so it can wait up to 30 s, and a thread that comes late is not adopted. Two more things follow in PC. An End stops the camera at the press (PC-3, PC:1609-1611) and no longer after the answer, so a late answer cannot stop the camera of a later call in another chat (a call on screen whose end this view sees still stops it through PC's effect, PC:1510, as before). And a Start whose thread request fails or expires records its note for the thread that the chat has at that moment, if it has one (a message that he sends while the Start waits can give the chat its thread), and records none if that thread's call is live here (PC-2, PC:1573-1576). Where a note and its button are drawn does not change: the 1:1 note and button are in PC's call bar, which PC draws while the chat's own crew member is known as crew and the chat has fewer than two known crew participants (PC:1618 and 2830-2855 on the base; PC:1626 on the candidate), so if a 1:1 chat gets a second one meanwhile, the bar goes with its note and its button and the group header shows its own button without that note (GH:285); a group's note is in its header, while that header stays mounted and the store holds the chat (GH:67, 386-393). The contract's table of sequences (its section 2) has 10 rows, and the code review held all 10 by reading: a 1:1 Start or End that never gets an answer (after 15 s the note and the enabled button; an End's camera is already stopped); one that is confirmed after the deadline (the answer is dropped); a second press after the deadline; a group's Start or End that never gets an answer (BF-1212's note, unless the store shows what the press asked for); a group End that hangs while a second End is confirmed before its deadline and the first after it (one "Meeting ended" line and no note, where the base posted two); another tab's notice during the wait; a hung End followed by a Video call in another chat (that call's camera is left alone); and a Start that waits for a thread that never comes while a message gives the chat its thread. Limits, as the contract states them: a Start from a chat without a thread can wait up to 30 s; the vessel can still store a press that the page gave up on (by reading, its handler awaits nothing and commits the flag before it builds its answer, `src/probos/routers/threads.py:38-42, 378-386` and `src/probos/threads/__init__.py:507-544`), and the page can learn it from a later thread read, a later press that is confirmed or another tab's notice, where a call that becomes live by a read or a notice starts no camera and asks for no greeting; while the vessel holds such a Start, a message of his that the chat route passes on to the crew member as a direct-message turn gets the guidance for a live call, if the route has read the thread as live, and a `/personality` command, or `/mode` where it is switched on, is answered before that and gets none (`src/probos/routers/agents.py:3125-3166, 3846, 3173-3217, 3225-3243`; `src/probos/cognitive/live_call.py:74-97`); while the page shows the chat as not live its button offers only Call, so to end such a call the page first has to show it as live; a Start note that was recorded while the chat had no thread no longer shows once the chat gets one, as before; if the vessel handles a hung Start after a later End, it holds the call as live and the page shows it ended until the page learns it; an End turns the camera off at the press also if it is then not confirmed and the call goes on (what BF-1213 decided for a refused End stays), he can turn it on again in the call view (`MeetingView.tsx:320-322`), and it then stays on when the wait ends unless the call on screen has ended; in a group each press still sends its own write, and two Ends that are both confirmed within their deadlines post two lines (the follow-up below); if a first Start of a group hangs while a later Start and then an End are confirmed before its deadline, a Start note shows at that deadline only if the chat has stayed on screen since that press and its call is not live here at that moment (GH:135-138), as on the base for a first Start that failed after them; a browser can run timers late in a background tab; and the renames and other writes of TH have no deadline, as before. Rejected, as the contract says: stopping the camera at the deadline if it is still this call's (`useCameraStream.ts` has no owner to ask); not stopping it at a deadline (a hung End would keep sending after he asked to end); a Start note for the crew member alone, without a thread (it would show in his other threads too); applying a late answer if no newer press was made (it needs a counter for each thread, and it could start the camera after the page had said that the call was not confirmed); no deadline but a way out, a Cancel (a new control for what a second press does); moving `requestProgressThread` into a shared module (it would move a function that three other reads use; `setMeetingActive` has no outer signal to follow, so it needs only the timer and the race); and disabling the group's button while it waits (it is not in the row). Reach: ordinary, by reading, not measured in a browser: a vessel or a connection that hangs; PC is the chat of the crew panel (`AgentProfilePanel.tsx:879`), of Compact (`CompactApp.tsx:277`) and of Mobile (`MobileShell.tsx:268`), and PC draws GH (PC:2885). The contract's class enumeration (its section 5: a call control that waits for an answer without a limit; searched: `setMeetingActive\(` and `getOrCreateAgentThread\(` over `ui/src`, tests left out) gives PC:1568 (the thread of a Start) repaired by PC-1; PC:1581 and 1604 (the 1:1 Start and End) and GH:130 (the group) repaired by TH-3; PC:2148 (the thread of a send), which has a deadline of 1.5 s already; `ui/src/navigation/conversationShell.ts:56` (opening a chat), which is not a call control; and TH:648 and 673, the definitions (base lines).
- **The files.** Production (2): `ui/src/components/sidebar/threadApi.ts` (TH, 862 to 875 lines, +14 and -1: TH-1 the import of `RESOURCE_TIMEOUT_MS` at TH:29, TH-2 the optional `signal` of `requestThreadPatch` at TH:578 and 585, TH-3 the deadline in `setMeetingActive`) and `ui/src/components/profile/ProfileChatTab.tsx` (PC, 3,913 to 3,921 lines, +11 and -3: PC-1, PC-2 and PC-3 above). Tests: 4 existing files change. M, `ui/src/components/sidebar/__tests__/threadApi.meeting.test.ts` (67 to 181 lines, +115 and -1): M-1 changes the header, which now names the doubles, and the imports; M-2 adds a describe of 5 runs, D-1 (a table of two: Start and End) and D-2 (a table of two: a `fetch` that ignores the abort, and one whose body comes late) and D-3, with a `fetch` that refuses every request but the PATCH of `t1`, records them all and holds its one answer until it is released, the fake clock, and a recorder in the place of `publish` (the fence's record is real: `callLiveMark()` counts what was recorded). TA, `ui/src/components/profile/__tests__/ProfileChatTab.callNotStarted.bf1200.test.tsx` (558 to 791 lines, +239 and -6): TA-1 the header, TA-2 the import of the constant, TA-3 a comment that was no longer true, TA-4 `hold` takes an optional answer (its default is the refusal, so the existing calls are unchanged), TA-5 three helpers and a describe of 9 runs, N-1 to N-7 (N-3 and N-7 are tables of two), and TA-6 the fixture of the voice health. TG, `ui/src/components/profile/__tests__/GroupChatHeader.meetingWrites.bf1212.test.tsx` (292 to 365 lines, +74 and -1): TG-1 the header, TG-2 and TG-3 the imports, and TG-4 a describe of 3 runs, W-1 (a table of two: End and Start) and W-2, with the fake clock. TT, `ui/src/components/profile/__tests__/ProfileChatTab.threadTranscript.test.tsx` (607 to 608 lines, +2 and -1): TT-1, the source pin of the case "starts a call by ensuring the canonical 1:1 thread (no message first)" now requires `getOrCreateAgentThread(agentId, signal)`, with a one-line comment. So 17 new runs in three of the files (M 5, TA 9, TG 3), one existing case of TT whose assertion changes, and one fixture of TA that changes; no case is retired. Six paths in all, 455 insertions and 13 deletions (the slice commit `a305955ee37c864160c2197f329f1aa6d2f5010c` at 00:42:46Z, tree `1bd407728d5e3e3857681099c3f016aa7f7e3e52`, whose `ui` tree is `1bcfa2663c4af8a5854728d89e09a01c794472d1`); no file is added.
- **The files equal the oracle's emitted files by sha256.** The Builder was `build-bf1218` (agent `6e1a8762-5b31-4eed-914e-9436e0eae3d4`), a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief (`builder-apply-brief.md`; its own report is `builder-report.txt`, both in `bf1218` of the lane's files): in one delegation it applied the 13 test blocks (M1) and then the 6 production blocks (M2) by hash, with 38 tool calls, 19 of them `edit` calls (its brief set about 30 and a stop at 44, where the contract's section 7 says about 18 and a stop at 28, and it followed the brief, as it notes), and it reported no finding, no departure and no comment of its own: the 13 lines that hold "BF-1218" in the six files are the contract's (PC 4, M 3, TA 2, TG 2, TH 1 and TT 1). The orchestrator compared the sha256 of all six files with the oracle's `final` itself (status, digest, line endings and `git diff --cached --check`), staged by path, and the pre-commit check (`precommit_check_b12.py`, 00:42:38Z, RESULT OK: the staged files equal the oracle's `final`) compared them again: its index tree is `1bd407728d5e3e3857681099c3f016aa7f7e3e52`, the tree of the slice commit. All six have CRLF line endings (`oracle-final\hashes.json`, in `bf1218` of the lane's files), and the oracle also holds DECISIONS.md, which is not in the slice. The hashes, base then final: TH `0241EF7CE85B7E6B1BFF455F05B061032E10DD3B5A7F8593544CED410CF53CB8` then `A3FD18E0A17F6E930FD26F2A85B5AA6DDB5EEADA061B18EEB0EB3DBA471409D5` (blob `2c59863e79cc2fa7a893772c6d93a94de65c757b`); PC `674BFC5A91FC863A55823F74296AE6D6611D5600AC7D52AFB12DA8229D495AEA` then `F057CA756B3AAEEB2018F5127A20035510A3C0F0204198C717D58B553EB880E0` (blob `2c095122f3a7f22554e37474d797b6cc1c04d4cb`); M `AF95310E8DF597CB72F79B24289598D5EED6C3979BC5BC54E8783A4E009B2363` then `01B7AFA84E830685B94895622AB340E0DC694AF54D3413D02F980EE81E18D091` (blob `3de7bcac76ee83b03f876fe4cf1967488af459b7`); TA `941AD9B5EF6A13FF8294AB3A998C8CA6E0F12A50CFFEA6D0C3A40D5EE1490B70` then `7C3470CAA4FCAE8D0037E5025E90117A378D6AFB3C2FFEBD09E79B31451D8059` (blob `cd0a2849497128fbcff90361c68c1f8de4ca1ce9`); TG `06C110F18A0EEB7A98EBB7EE83DBB62420E277692A0433E2291ACA54CEA93392` then `D8969B6D01B037262660AC35FD7D8C0C9997A354D9914D07A7ED3BD0C9605E08` (blob `f700c1ffa3b860c45292ae116e1b94a5bca610b8`); TT `37E4284DEF4215B1A082443744F1DBB9AB15A5776773A4621D41D36E2823C673` then `F2D4B3A64669FA371330F0BA8056852E46B015751909C4E75CEAD9E39085B7A1` (blob `d3342e56206839c29fc693590a7f5019dcdf1334`). The oracle's `final` of TH, TG and TT is the same in the draft and in every revision; that of PC and M changed in revision 1, and that of TA in revisions 1 and 2; revision 3 changed DECISIONS.md only.
- **Not changed,** as the contract's section 8 lists: a Start or an End that is answered within the deadline, with its note, greeting and "Meeting ended" line, and a Start's camera (two exceptions: an End still stops the camera whatever the answer is, but now at the press and not after the answer, and if the thread request of a Start is refused after a message gave the chat its thread, the note is that thread's); the notes' words, places and clearing; the body of the request, and what TH returns for an answer; `patchThread` and its callers (renaming, pinning, archiving and moving a chat still send no signal); `getOrCreateAgentThread` itself, and its use in a send and in navigation; and GH, the call menu, the call view, `useCameraStream.ts` and the vessel. The timers and requests: one timer for each write, and one for the thread request of a Start from a chat without a thread, each cleared when its answer comes; no new request.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time), each step preceded by a read of the coordination issue #2173 (no new comment since `8294341625`) and a check of the commit charge (62.2% to 68.7% before the steps). They ran from 00:27Z to 00:31Z, after the code review had started and before the slice commit (the chain's log, `host-chain-b17-run3.log`: `[00:27:18Z]` to `[00:31:12Z]`, BF-1218's five steps). Run definitions: **A** = the four test files of the contract's section 7 (157 runs: the 140 that the files held, M 4, TA 24, TG 20 and TT 92, and the 17 new ones): M `threadApi.meeting.test.ts` (9 runs), TA `ProfileChatTab.callNotStarted.bf1200.test.tsx` (33), TG `GroupChatHeader.meetingWrites.bf1212.test.tsx` (23) and TT `ProfileChatTab.threadTranscript.test.tsx` (92); **B** = the 14 neighbouring files of the contract's section 7 (193 runs), which the runner ran as two guarded calls, B-1 (12 files, 161 runs: `ui/src/__tests__/ThreadSidebar.contextMenu.test.tsx` 9, `ThreadSidebar.move-thread-to-project.test.tsx` 2, and in `ui/src/components/profile/__tests__/`, `GroupChatHeader.a11y` 6, `GroupChatHeader.meeting` 11, `GroupChatHeader.test` 9, `GroupChatHeader.transcript` 4, `ProfileChatTab.ad1062` 12, `ProfileChatTab.audioControl` 46, `ProfileChatTab.bf1027` 23 and `ProfileChatTab.callGreeting.bf1023` 8; `ui/src/components/sidebar/__tests__/threadApi.agentThread.test.ts` 5; `ui/src/store/__tests__/callLive.bf1027.test.ts` 26, which holds the source census of TH) and B-2 (2 files, 32 runs: `innerLayers.focusReturn.ad1308s3a` 15 and `LiveToolProgress` 17, in the same folder). **The base** is the tree of `2dde57967` (a clean tree, `D:\ProbOS-worktrees\speech-hxi-red15`, whose `ui` tree `94ab162caa42` is this branch's base; the candidate's four test files were copied over its tracked files for the red table, and the tree was restored afterwards: `base tree restored: 0 entries left` at 00:28:44Z in the chain's log); the candidate's runs are in the work tree `D:\ProbOS-worktrees\speech-hxi-f237`, on the contract's commit `6a1efc84c` with the candidate's six files staged (the slice commit, made after the runs, holds that tree: the index tree that the code review read and the pre-commit check compared is `1bd407728d5e3e3857681099c3f016aa7f7e3e52`). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record) and, for `npx tsc -b`, the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1218` of the lane's files; the raw logs, which name the cases and the failing assertions, are named by the `log=` field of each record, under `C:\Users\seang\AppData\Local\Temp\hxi-capped\`). **The figures below are from runs on the final files:** the six files equal the oracle's `final` by sha256 (the orchestrator compared all six with the oracle, and the code review and the pre-commit check compared the staged files again). Each run of the figures was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (00:27:31Z) | exit 0 (33.7 s, peak 1,414 MB) |
| The red table (the candidate's four test files over the base's code, 00:28:19Z) | **A: 157 runs in 4 files, 17 failed and 140 passed**, exit 1 (16.0 s, peak 461 MB), not killed by the cap, with 0 `stderr \|` headers and 0 `not wrapped in act` lines; by file, M 5 passed and 4 failed, TA 24 and 9, TG 20 and 3, TT 91 and 1. The 17 that fail, each at an assertion of the contract's section 4: in M, D-1 [Start] and D-1 [End] at M:130 and D-2 [ignores the abort] and D-2 [late body] at M:151 (`expect(outcomes).toEqual([null])`: the outcomes are still empty after the deadline); in TA, N-1 at TA:596, N-4 at TA:683 and N-5 at TA:713 (`expectNote('start')` after the deadline), N-2 at TA:624 (`expect(mocks.stopCameraStream, 'the camera stops at the press').toHaveBeenCalledTimes(1)`: it was called 0 times), N-3 [Start] and N-3 [End] at TA:662 and N-7 [not live] and N-7 [live by then] at TA:779 (the call button is still disabled where `expectCall` expects it enabled) and N-6 at TA:753 (the camera stop was called once after the late answer, where none is expected); in TG, W-1 [End] and W-1 [Start] at TG:334 (`expectNote(...)` after the deadline) and W-2 at TG:360 (the last `ledger()` holds a second line); and in TT the changed case "AD-1058 call-control wiring > starts a call by ensuring the canonical 1:1 thread (no message first)" at TT:603 (the base's code has no `getOrCreateAgentThread(agentId, signal)`). The 140 that pass are 139 of the 140 runs that the files held and the control D-3, which guards what stays |
| Green on the candidate (00:28:50Z) | **A 157 passed** (4 files: M 9, TA 33, TG 23 and TT 92), 0 `stderr \|` headers and 0 `not wrapped in act` lines (14.7 s, peak 480 MB) |
| B on the base (B-1 at 00:29:21Z, B-2 at 00:29:55Z) | **193 passed** (14 files): B-1 161 passed (12 files; 27.4 s, peak 495 MB) with 0 headers, B-2 32 passed (2 files; 9.4 s, peak 448 MB) with 17 `stderr \|` headers, all from `LiveToolProgress.test.tsx` (each is followed by the line "The build queue could not be read; the page keeps what it shows."), and 0 `not wrapped in act` lines in every file of both parts |
| B on the candidate (B-1 at 00:30:20Z, B-2 at 00:30:54Z) | **193 passed** (14 files): B-1 161 passed (12 files; 26.8 s, peak 492 MB) and B-2 32 passed (2 files; 9.5 s, peak 451 MB), each file's passed, failed and skipped counts equal to the base's (none failed or skipped), the same 17 headers in the same file (4,121 characters of stderr on each side) and 0 act lines, so the candidate adds no act line: the contract's reading that the new cases add none holds, with 0 act lines in every file of every run, A and B, on the base and on the candidate |

### Campaign of record

The mutation campaign is the 14 rows of the contract's section 6 over a baseline of 65 runs: M, TA and TG with 9, 33 and 23 runs (the counts of the candidate's Run A above; `campaign-spec.json` in `bf1218` of the lane's files says the same: 14 rows, 65 base runs, TH and PC as the files that the rows change, M, TA and TG as the tests, every row running all three). Each row applies one change of one line, `old` to `new`, to the committed slice tree (the reviewed tree, `1bd407728d5e3e3857681099c3f016aa7f7e3e52`, the tree that the code review read) and runs the three files; each `old` occurs once in its final file. Rows 1 to 8 change TH: row 1 gives the write's deadline the constant 2,147,483,647 ms, which is the base for the write (no deadline in practice); row 2 removes the abort; row 3 aborts without racing; rows 4 and 5 let a late answer be recorded in the fence or sent to the other tabs; row 6 halves the deadline; row 7 drops `clearTimeout(timer)`; row 8 drops the signal from the PATCH. Rows 9 to 14 change PC: row 9 is the base for the thread request (no signal, and 2,147,483,647 ms); row 10 gives it the 1,500 ms of a send; row 11 is the base's note, for the thread that the chat had at the press; row 12 drops the "live by then" check before the note; row 13 deletes the camera stop at the press (the table's only deletion: its cell is the bare `(none)`), and row 14 stops the camera after the wait as well. The killers that the contract names are by reading: each named case fails with its row applied, and others may fail too; a red from a transform error is not a kill; a survivor is reported to the Architect and no test is weakened. Row 13's second killer, E-1 [503], is a case of BF-1213 that the file already held. No row changes an effect, a dependency or a public signature, so none can loop; rows 1, 3 and 9 can leave a promise pending, and no case awaits it. The campaign ran once, on the reviewed tree. The runner checks the sha256 of TH, PC, M, TA and TG against the oracle's `final` when it starts, but its record (`campaign-bf1218.json`) holds the outcomes of the runs and not the tree or the hashes: they are kept in `campaign-provenance.txt` in `bf1218` of the lane's files (the slice tree and its HEAD, tree and `ui` tree, the base tree of the red table, and the five hashes, read after the campaign from the slice tree, which was clean). The slice commit does not include the campaign (its message says so).

**It ran once, as 15 runs (the baseline and the 14 rows), on 2027-01-02, after the other lane's END note of its gate (comment `8296076494` on #2173, 01:47:02Z); its cases, dry-pass and campaign steps were each preceded by a read of #2173 (no new comment since that note) and a check of the commit charge (65.0%, 65.2% and 63.0%), and the runner reads #2173 again before every row (the chain's log does not print those reads), while the table step is not gated.** The campaign chain's log is `campaign-chain-b17-run3.log` in the lane's files; its first attempt (01:47:21Z to 01:47:33Z, `campaign-chain-b17-run2-attempt1-stopped.log`) stopped at the runner's dry pass before any run, because the specification did not tell the runner which test file holds the case ids D-1 to D-3, W-1 and W-2 (the `existing` map of `campaign-spec.json` was added; nothing had run). The steps of the second attempt were the cases (01:48:27Z, read from the log of the candidate's Run A), the dry pass (01:48:32Z: the 14 rows read, every `old` found once in its file, every killer id with runs in the cases file and its title in its test file, the hash checks passed, nothing run), the campaign (01:48:39Z to 01:54:33Z by the chain's log, the wrapper's processes starting from 01:48:48Z (the baseline) to 01:54:19Z (row 14) by the stamps in the names of their logs, the host's local time converted) and the table. **The baseline passed 65 of 65 (16.7 s, peak 414 MB), and every row failed the cases its cell names, each in 12.6 to 13.6 s with a peak of 433 to 482 MB: no named case passed (the runner's "named not failed" is empty for every row), with 0 restore failures (the runner checks the files of its specification and its three test files against the oracle's `final` when it starts, and the restored file after each row: the 14 records of the mutated rows show the file restored to its hash, and the baseline mutates nothing; the campaign's tree and the five hashes, which the record does not hold, are in `campaign-provenance.txt` in `bf1218` of the lane's files), no run that was not as expected, no run killed by the cap and none timed out.** The record is `campaign-bf1218.json` in the lane's files (the runner's log is `campaign-run.log`). The last column names cases, and a case can stand for several failed runs (D-1 and D-2 are tables of two, W-1 is a table of two, N-3 and N-7 are tables of two); a row also fails cases that its cell does not name, which the table shows: row 1 (no deadline in practice for the write) fails 12 runs, the named D-1, N-1, N-2, W-1 and W-2 and also D-2, N-3 and N-5; rows 4 and 5 fail D-3 as well as D-2; row 6 (half the deadline) fails 8 runs; row 9 fails N-7 as well as N-4; row 13 (it deletes the camera stop at the press) fails E-6 as well as the named E-1 and N-2; and row 14 (it stops the camera after the wait as well) fails E-1 and E-6 as well as the named N-2 and N-6.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE (M, TA and TG, 65 runs) | none (baseline: the three test files of the campaign) | none | 65 passed (65) | none |
| 1 | `ui/src/components/sidebar/threadApi.ts` | D-1 [Start], N-1, N-2, W-1 [End], W-2 | 12 failed, 53 passed (65) | **D-1**, D-2, **N-1**, **N-2**, N-3, N-5, **W-1**, **W-2** |
| 2 | `ui/src/components/sidebar/threadApi.ts` | D-1 [Start], D-1 [End] | 2 failed, 63 passed (65) | **D-1** |
| 3 | `ui/src/components/sidebar/threadApi.ts` | D-2 [ignores the abort], D-2 [late body] | 2 failed, 63 passed (65) | **D-2** |
| 4 | `ui/src/components/sidebar/threadApi.ts` | D-2 [ignores the abort], D-2 [late body] | 3 failed, 62 passed (65) | **D-2**, D-3 |
| 5 | `ui/src/components/sidebar/threadApi.ts` | D-2 [ignores the abort], D-2 [late body] | 3 failed, 62 passed (65) | **D-2**, D-3 |
| 6 | `ui/src/components/sidebar/threadApi.ts` | D-1 [Start], D-3, N-1 | 8 failed, 57 passed (65) | **D-1**, **D-3**, **N-1**, N-2, N-5, W-1 |
| 7 | `ui/src/components/sidebar/threadApi.ts` | D-3 | 1 failed, 64 passed (65) | **D-3** |
| 8 | `ui/src/components/sidebar/threadApi.ts` | D-1 [Start], D-1 [End] | 2 failed, 63 passed (65) | **D-1** |
| 9 | `ui/src/components/profile/ProfileChatTab.tsx` | N-4 | 3 failed, 62 passed (65) | **N-4**, N-7 |
| 10 | `ui/src/components/profile/ProfileChatTab.tsx` | N-4, N-5 | 2 failed, 63 passed (65) | **N-4**, **N-5** |
| 11 | `ui/src/components/profile/ProfileChatTab.tsx` | N-7 [not live] | 1 failed, 64 passed (65) | **N-7** |
| 12 | `ui/src/components/profile/ProfileChatTab.tsx` | N-7 [live by then] | 1 failed, 64 passed (65) | **N-7** |
| 13 | `ui/src/components/profile/ProfileChatTab.tsx` | N-2, E-1 [503] | 6 failed, 59 passed (65) | **E-1**, E-6, **N-2** |
| 14 | `ui/src/components/profile/ProfileChatTab.tsx` | N-2, N-6 | 7 failed, 58 passed (65) | E-1, E-6, **N-2**, **N-6** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53225138154`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), on the draft pull request #2377 (opened at 00:47:37Z only for this CI run, so that the whole suite does not occupy the shared host) whose head is the batch branch `fix/bf-1218-bf-1219-bf-1220-the-hxi-batch-17-20270101` at `9ebe6cf3e0294681e1b3262a65ea4e7cc9b40f6b` (its `ui` subtree is `5bb4b0948ebbc94b02f51c363ee8e13f5e07a0c2`; against `origin/main` `af9061e51ef53b6971c0b23a80ca1155dac4f9c7` and its `ui` subtree `43957eddb26603187062166d69c62d717779951c`, eleven `ui/` paths differ, the production and test paths of the three items). The job ran on GitHub's merge ref of that head into `origin/main` (`fcf72a580232853c735bf60f21f559c4f7753a48`, made at 00:47:38Z over `af9061e51`; its tree `317caa9335e50d05dce278b0b40b9593b08e1796` is the head's own). **`npm run test` read 634 test files passed and 7,992 tests passed with 1 skipped (7,993 in all) in 409.69 s (Vitest's `Start at` 00:48:46), and `npm run build` ran its type check and the Vite build to the end (`built in 31.28s`): the job's conclusion is success (00:47:59Z to 00:56:31Z).** The base is the previous batch's measured suite on the same base `ui` subtree (`43957eddb266`, the CI run `53202391008` of pull request #2374 at its head `7c1a3a087`: 632 files, 7,944 passed and 1 skipped); this batch adds 2 files and 48 runs (BF-1218 17 runs in three existing files, BF-1219 25 runs in one new file and BF-1220 6 runs in one new file), and 632 + 2 files and 7,944 + 48 passed are the measured 634 and 7,992. No test failed. The retained record is `ci-ui-tests-b17.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path.

**The page.** The contract has no browser row (its section 4, "No browser row"): the deadline is a timer and a race that the page already uses for its reads (`resourceState.ts`:87-118; PC:426-449), and jsdom shows both; no layout or focus changes, and the notes were placed by BF-1200 and BF-1212. Three browser specs press these buttons (`ui/e2e/audio-output-control.spec.ts:130-149`, `ui/e2e/bf1027-one-call-speaker.spec.ts:560-578` and `ui/e2e/meeting-avatars.spec.ts:49`): each gets a 200 at once, so by reading they stay green, and the contract does not ask for a run of them. The new cases were tested in jsdom only. The contract gives the Captain no live check: the case needs a vessel that hangs.

### Review

- **Contract:** three rounds and the round-three brake, with no fourth round. Round 1 (twelve findings, three P2, six P3 and three P4, eleven of ordinary reach and one injected-only; NOT READY; `Size findings` 0): all adopted as revision 1, in 55 hunks (the first bullet above lists what they changed); round 1 also held, by reading, the mechanism (expiry resolves `null` before the abort, the race settles once, a `null` skips the record and the publication, the timers clear after the result, and `patchThread` stays signal-free), the callers' census (the contract's pattern `setMeetingActive|handleStartCall|handleEndCall|callBusy` over `ui/src` and `ui/e2e`: 65 lines in 14 files, none in `ui/e2e`), that each `old` of the 10 rows of the draft's mutation table occurs once (7 distinct anchors), the arithmetic (7,916 + 14 = 7,930), the tracker text and the pull request's text, and 6 of 6 base blobs, 7 of 7 oracle hashes and 17 SEARCH blocks. Round 2 (a delta review of revision 1 by the same reviewer: seven findings, one P2, four P3 and two P4, and one size finding, S1; NOT READY; `Size findings` 1): it found round-1 findings 1, 2 (for the ordered Send), 3, 5, 6, 9, 10, 11 and 12 resolved, findings 7 and 8 resolved in part only, and finding 4 recorded and not resolved (the remainders are N2, N3, N4 and N5); all seven were verified by the orchestrator by reading and repaired as revision 2, in 21 hunks, except that N2 and S1 became the follow-up row and N7 needed no hunk. Round 3 (a delta review of revision 2 by the same reviewer: one P3 finding of ordinary reach, R3-1; NOT READY; `Size findings` 1, the same S1): it found N1 and N3 to N6 resolved, N2 recorded as directed and N7 needing no hunk, and the new claims about the group's first-Start note, the camera restarted during the wait, and PC-2 after a refused thread request to hold under their conditions. The lane's rule sends an ordinary-reach finding of round three to the Architect's brake: `Design: holds`, a rescope in 13 hunks of text (revision 3) with no fourth round, which may land without another contract review (P3, text only, no regression, and no code or test follows from it). Each reviewer was a read-only `Diff Reviewer` on `gpt-6.1-sol` (agent `cfb32b07-6eb4-4e98-a2fd-3dba12f99f54` for all three rounds; briefs of 12,702, 10,420 and 9,681 bytes; round 1 started about 20:59Z and reported about 22:27Z, 5,363 s and 217 tool calls in all, round 2 reported at 23:26Z after about 45 minutes, and round 3 was sent at about 23:36Z and reported at about 23:57Z) and started no test, type check, build, campaign, server or browser; the drafting and the three revisions were by `claude-architect`, at the orchestrator's requests, and the reports are `review-contract-reports.txt`, `review-contract-r2-report.txt` and `review-contract-r3-report.txt` in `bf1218` of the lane's files.
- **Code, round 1:** a fresh read-only `Diff Reviewer` on `gpt-6.1-sol` (agent `ce9a64fb-6726-475a-9e98-531572edfe0d`, started about 00:22Z and answered before 00:38Z; brief `review-code1-brief.md`, 10,994 bytes; report `review-code1-report.txt`, whose last section is the orchestrator's disposition of 00:40Z), run on the staged diff (index tree `1bd407728d5e3e3857681099c3f016aa7f7e3e52`, which is the tree of the slice commit: nothing was repaired after it; six paths, +455 -13, on HEAD `6a1efc84c`, the contract's commit; it started no test, build, type check, mutation campaign, Run B or act-line measurement, whole-suite run, gate, browser, live consumer, listener or wire or render probe): **READY with no new finding; `Size findings` 1**. The size finding is S1 (P4, test code only): TA's helper `send` (TA:569-575) has one caller, N-7 (TA:768); it is the size finding of round 2 of the contract review, already filed in the contract's section 9 inside the new row, and it is counted once (the contract's section 12: the pull request's review summary states `Size findings: <n>` and names each): by the lane's size rule a size finding of round 2 or later goes to the follow-up, so it is filed and not deleted. The reviewer held, by reading and by executed read-only searches and counts, the ten properties of its brief: (1) the 10 rows of the table of sequences (rows 1 to 3 follow PC's Start continuation, rows 4 and 5 its End continuation, rows 6 and 7 GH's confirmation and marker branches, row 8 the checks of the current store, row 9 the absence of a camera stop after the wait, row 10 PC's lookup of the current thread); (2) that an unanswered Start or End gives `null` after 15 s whether or not the transport honours the abort, because the race covers the whole `requestThreadPatch`, `json()` included, and a late result has no continuation that records or publishes it (TH:683-690; the record and the notice come only after the winning result, TH:694-700); (3) that an answer within the deadline has the effects it had, and the timer is cleared before the publication, apart from the camera's timing and the failed-thread note, which are PC-3 and PC-2; (4) the deadline of the thread request (PC:426-449 races the whole thread load and clears its timer and listener in `finally`; PC:1569-1571 gives it 15 s; a late thread cannot reach the adoption statements); (5) that `patchThread` sends the request it sent (TH:565-585: the conditional spread adds no field when the signal is undefined); (6) the new runs (each new held answer is released in `finally`, the request premises come before the discriminating assertions, D-3 is a green control, and the named base failures discriminate); (7) that `strict` is on and unused checks are off, with all 14 mutation-row anchors occurring once (11 distinct literal anchors), the compile itself not checked; (8) that the comments, the repaired sentences, the proposed DECISIONS and pull request text and the Limits agree with the handlers and the render gates (the vessel commits before it builds its answer, so the abort promises no rollback); (9) that PC's only camera-stop sites are the press (PC:1611) and the existing effect for this view's own call end (PC:1510), and that `stopCameraStream` stops the tracks and advances the cancellation epoch before its promise returns (`useCameraStream.ts:77-100, 335-338`); (10) that PC-2 reads the current mapping and that thread's live state before it records (PC:1575-1576), and that the note matches both agent and thread when it is drawn (PC:1483-1487). The sentences that revision 3 repaired were named as properties in its brief, and it held them: a 1:1 chat with one known crew member that gains a second while an End waits loses its call bar (`showCallMenu` is false, PC:1626), the group's End button appears (GH:285-292), and at the expiry PC records its End note and clears `callBusy`, but the bar stays absent and GH gets no PC note; rows 1 to 8 and 10 of the table keep the call bar or the header and the crew-participant conditions; the group's first-Start note checks the current live state when the Start settles, and a chat that he left and re-entered has a new keyed header with fresh note state. By its counts, M is 5 + 2 + 2 = 9 runs, TA 18 + 5 + 2 + 4 + 2 + 2 = 33, TG 5 + 4 + 2 + 4 + 2 + 2 + 2 + 2 = 23 and TT 48 + 2 + 11 + 12 + 2 + 13 + 4 = 92, 157 in all, with 17 failing and 140 passing on the base as the host's counts above show; the 17 new runs hold 18 answers (N-5 holds two) and release them in `finally`; the route helper of TA and TG records and rejects unlisted requests and honours the abort (`ui/src/__tests__/helpers/ad1378Routes.ts:122-153, 168-173`); the timer search over the six changed files and four other files found 21 scheduler call sites (PC 18, TH 1, RS 1 and TG's existing real-clock helper 1), which the new cases of TG avoid; all 93 imported bindings of the four test files have a use outside their imports (M 10, TA 24, TG 24, TT 35); and, by reading only (it ran no campaign), the named killer of each of the 14 mutation rows fits its mutation. Its required search `setMeetingActive` over `ui/src` and `ui/e2e` gave 51 lines in 12 files, none in `ui/e2e`; the production calls are PC's Start and End (PC:1587 and 1613 on the candidate) and GH:130; PC is mounted by `AgentProfilePanel.tsx:879`, `CompactApp.tsx:277` and `MobileShell.tsx:268`; its search for imports in `resourceState.ts` returned 0 (so TH-1 makes no cycle), and so did its multi-line search for a mock of `resourceState`. Its identity checks found exactly six staged paths, +455 -13, no unstaged diff, a clean cached whitespace check and six matching final sha256 values, and the candidate and the named base with the same `ui` tree at HEAD. An optional read-only source census returned exit 1 without diagnostics on two unchanged attempts, so the source guard at `callLive.bf1027.test.ts:490-508` was read and not run by it; Run B above ran it (26 runs of that file, on both sides).
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates; not filed yet), as the contract's section 9 words them: **no row is closed, F502 gets an amendment, and one new row is filed**, each with the HXI lane as owner. **(1) Amendment of F502** (P3 as filed; it stays open and is not ticked; its text is line 3872 of the lane's dump of #2034, `dump-2034-b17sel.txt`, 4,059 lines, the body and every comment, and its amendment's two halves are lines 4045 (the group's call button) and 4046 (the 1:1 End)): repaired here are the deadline of the 1:1 Start (both requests), of the 1:1 End and of the group's call button, and the camera that goes on while a 1:1 End waits; a press that the vessel stores late is a limit. **Still open: the last sentence of its group half (line 4045): two confirmed Ends of a group post two "Meeting ended" lines** (P4, ordinary reach: a double press of the group's End; size small): the button is not disabled while a write runs and the handler has no guard (GH:127-130, 285-292); each End that is confirmed within its deadline posts its line (GH:141-153), and one that is confirmed later posts none since this change; a likely repair is to ignore a press while one waits, and it has to say so, because the button would look enabled; it overlaps F518 (a line whose own post fails is lost) in the handler only. **(2) A new row** (P4, injected-only reach; pre-existing in its cause; size: no): **two test cases do not release the PATCH they hold when an assertion fails first**, in `ui/src/store/__tests__/callLive.bf1027.test.ts:217-226` and `ui/src/components/profile/__tests__/ProfileChatTab.bf1027.test.tsx:674-697`: the write stays unsettled after the case; on the base it waits for good, and since this change its timer ends the wait after up to 15 s with `null`, which records nothing and sends nothing; a failing assertion in one of the two cases reaches it, and no green run and no product path does; a likely repair, when either file is next edited, is to release the held request in a `finally`, before the resets of `afterEach`. The same row holds the size finding S1 (P4, test code only): TA's helper `send` has one caller, N-7; inline it when TA is next edited. Searched in the dump (lines that hold the term, counted again over the same file): `never answers` 4 lines (1816, 2273, 3250, 3876: a New chat in a sidebar, a worklet load, a screen share, and F502 itself); `no deadline` 5 (3250, 3872, 3876, 3979, 4045: F502 and its amendment, the screen share and the board's template read); `callBusy` 3 (3872, 3876 and 4049: F502 and F334); `getOrCreateAgentThread` 2 (950, a thread dropped from the store, and 3876, F502); `setMeetingActive` 5 (3473, 3858, 3860, 3876, 4044: the rows of the batches before, and F502); `Meeting ended` 6 (3477, 3866, 3869, 3870, 4039, 4045: F501, F518 and F502's amendment, which already owns the two lines); `callLive.bf1027` 0; `ProfileChatTab.bf1027` 1 (955, F236: how many thread reads one case expects); `holdFetch`, `holdPatch` and `releasePatch` 0; `held request` 5 (1709, 1733, 1735, 1739, 2045: F293, ticked, the same fault in three test files of the Bridge). F334 (the focus that a disabled button drops) stays as it is. Nothing for the main lane (the vessel). Row F502 is not ticked. #2034 stays open.
