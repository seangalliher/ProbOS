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
