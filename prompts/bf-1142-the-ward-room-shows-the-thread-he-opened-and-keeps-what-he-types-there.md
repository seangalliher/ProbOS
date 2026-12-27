# BF-1142, BF-1143 and BF-1144 -- the Ward Room shows the thread he opened, and keeps what he types there

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26 -- revision 9, the repair of round 1 of BF-1144's code review (one test finding): L-2 asserts that A is open before it presses Back (TC-1). It added one assertion: no product line, case, count or mutation row changed. Revision 8 repaired round 3 of BF-1143's code review (one text finding): Limits says that a thread's draft is out of sight while the thread is neither open nor in the list. It changed text only: no executable line, case, count or mutation row. Revision 7 repaired round 2 of that review (one text finding): Limits says which threads the list holds and that a thread that left it may not come back, and section 15 has the evidence. It changed text only: no executable line, case, count or mutation row. Revision 6 repaired round 1 of that review (two findings to fix): a reply whose post is no longer among those shown keeps its box and its line above the posts (B-7, B-8, N-7 to N-9), and a chat answer that is not text cannot have his message posted twice (B-6, P-13). The new runs went from 56 to 60 and the mutation rows from 46 to 52. Revision 5 repaired round 2 of BF-1142's code review (one text finding): rule 8 of BF-1143 and its review property 3 say that only the two comment lines of TA-4 change in the `bf812` file, and section 5 says that the `f266` cases it keeps run on a changed fixture. It changed text only: no executable line, case, count or mutation row. Revision 4 repaired round 1 of that review (two findings to fix): a read that starts takes down the line of an earlier failure (A-1, O-13, mutation row 3), and two test comments say what happens after a post now (TA-3, TA-4). The new runs went from 55 to 56; the mutation rows stayed 46. Revision 3 repaired contract review round 3 (one text finding): Limits and section 15 say what the DM Log does to the list, its form and an open thread. It changed text only: no executable line, case, count or mutation row. Revision 2 repaired round 2 (four findings repaired, the injected-only one recorded in section 9), also in text only, one comment in B-6 included. It corrected how long a closed form stays closed (Limits), where the lines of two messages stand (rule 7 of BF-1143), what stops a second send (section 15) and the length of the short title (sections 0 and 12). Revision 1 repaired round 1 (eleven findings repaired, the injected-only one recorded in section 9): a late line goes under the one that is there (B-4, B-6, P-12), the newest read shown is kept for each thread (A-1, O-12), a form opens for each channel that holds words (B-9, T-8), the network double lists its routes, and section 0 says what changes when a part leaves.

**Status:** revision 9, after contract review rounds 1 to 4, rounds 1 and 2 of BF-1142's code review, rounds 1 to 3 of BF-1143's and round 1 of BF-1144's (round 1: two P2, seven P3 including one size finding and one injected-only, three P4; round 2: two P3, three P4 including one injected-only; round 3: one P3; round 4: ready; code review round 1: two P3, two P4, one of each injected-only; code review round 2: one P4; BF-1143's code review round 1: two P2, one of them injected-only; BF-1143's code review round 2: one P4; BF-1143's code review round 3: one P4; BF-1144's code review round 1: one P4)
**Issue:** #2034 (F278, F279, the swallowed Ward Room reply, thread creation from F277). It stays open.
**Depends on:** the batch of BF-1140, AD-1202's safe rich content slice and BF-1141, merged
**Tests:** 60 new runs in 3 new files, 2 ported cases, 4 test files with a changed fixture, none retired
**Tree of every anchor:** `124c66de0273a7ff5d32ce75423a7bcb8e1c9c9b`, `HEAD:ui` = `ef303e0bd8ea`

## 0. Scope

One prompt, three changes, three code commits in this order.

- **BF-1142:** a background read or a late answer never opens a Ward Room thread, and a reply goes only to the thread on screen.
- **BF-1143:** a reply or a new thread the vessel did not take keeps his words and says so. A crew answer that the thread did not take is shown. Each thread has its own draft.
- **BF-1144:** in the wide window he can leave a DM thread, and the DM Log tab shows the log.

**If a part leaves:**

| Dropped | What stays | What changes |
|---|---|---|
| BF-1144 | the other two | leave out C-1, TC-1, mutation rows 38 to 42, V-1, V-2, DC-3, the minimal page, M5, M6, review 3 and commit 3 |
| BF-1143 | BF-1142 and BF-1144 | leave out B-1 to B-9, TB-1 to TB-5, mutation rows 15 to 37 and 44 to 52, V-4, V-5, DC-2, M3, M4, review 2 and commit 2; use DC-3b in place of DC-3; change the texts named below |
| both | BF-1142 | leave out all that the two rows above leave out, and DC-3b too |
| BF-1142 | nothing | BF-1143 calls its re-read and rests on its rule, so the batch goes back to the Architect |

These numbers and texts then replace those of the header and of sections 4, 6, 7, 11, 12 and 13:

| | BF-1144 left | BF-1143 left | both left |
|---|---|---|---|
| New runs | 56 in 2 files | 21 in 2 files | 17 in 1 file |
| Ported cases; files with a changed fixture | 2; 4 | 1 (N4); 1 (`f266`) | 1 (N4); 1 (`f266`) |
| Mutation rows; baseline of the campaign | 47; 70 runs | 20; 35 runs | 15; 31 runs |
| Whole UI suite | 598 files, 7,326 passed | 598 files, 7,291 passed | 597 files, 7,287 passed |
| Last milestone before the host is free | M4 | M6, with Runs A, C and D: A 17, C 4, D 96 | M2 |
| Probe rows | V-3 to V-7 | V-1, V-2, V-3, V-6, V-7 | V-3, V-6, V-7 |
| Acceptance 5 | the probe only | the minimal page and the probe | the probe only |
| DECISIONS entries | DC-1, DC-2 | DC-1, DC-3b | DC-1 |
| Pull request title | as in section 12, 75 characters | `HXI: the Ward Room shows the thread he opened`, 45 characters | the same short title, 45 characters |
| Lines taken out of the pull request's body | the Back button and DM Log | the box that keeps his words, the crew answer, the half-typed reply | all four |
| The Captain's checks taken out | 4 and 5 | 2 and 3 | 2 to 5 |

The PROGRESS entry and its heading then name only the parts that ship.

**If BF-1143 leaves and BF-1144 stays,** the draft does not outlive the thread, so these texts change:
- C-1's comment at the DM Log tab becomes `{/* BF-1144: an open thread would cover the log. */}`.
- L-4's title becomes `L-4 the DM Log tab shows the log over an open thread`. Take out its line that types into the composer and its last three lines, and `typeInto` from the import of TC-1.
- The second sentence of BF-1144's rule 3 goes. The Limits and the pull request's body say "Pressing DM Log or Back loses a half-typed reply."

UI and documents only. Nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/dist` or `ui/e2e/` changes.

**Short names:** **ST** `ui/src/store/useStore.ts`; **WT**, **WP**, **WL**, **WR** = `WardRoomThreadDetail.tsx`, `WardRoomPostItem.tsx`, `WardRoomThreadList.tsx`, `WardRoomPanel.tsx`; **RF** `wardRoomRefusal.ts`; **UL** `UnsentLine.tsx` (new), all in `ui/src/components/wardroom/`; **CF** `ui/src/utils/crewScopeFetch.ts`; **PT** `ui/src/components/profile/ProfileChatTab.tsx`.

## 1. Problem

- **He is pulled back.** `selectWardRoomThread` opens a thread and reads it (ST:2674-2683). An accepted channel reply (WT:129), an ended DM (WT:192), an accepted nested reply (WP:38) and the debounced refresh after a crew post (ST:1152) all call it, so each can reopen a thread he has left.
- **The wrong thread is on screen.** The open id changes at once (ST:2675) and any answer is written later without a check (ST:2680). WT draws the stored thread but posts to the open id (WT:111). When B's read fails, or A's answers last, he reads A and his reply goes to B.
- **His words vanish.** WT clears the box before the post (WT:107), takes a 5xx for success (`wardRoomRefusal.ts:13`) and swallows a rejection (WT:128). WP clears on a 5xx (WP:36). WL never reads the answer and clears the form (WL:21-33).
- **A crew answer vanishes.** After the chat has run, WT never reads the status of the two copies (WT:178-182). A locked thread refuses both with a 400 (`messages.py:186`, `routers/wardroom.py:362`), and he sees nothing. If a copy gets no answer, his message is posted again (WT:186).
- **One draft for every thread.** The text and the staged files are component state (WT:65, WT:67).
- **No way out of a wide DM.** Back needs a narrow window (WR:303) and the tabs hide in a DM (WR:355). The default window is 720 px (ST:1168) and wide starts at 680 (WR:205).
- **DM Log shows the thread.** The tab changes only the view (WR:363, ST:2710), and an open thread is drawn first (WR:406).

## 2. Solution

### BF-1142: rules

1. **Open and re-read are two actions.** `selectWardRoomThread` opens a thread; its one caller in the app is the click on a row (WL:54). `rereadWardRoomThread` reads the open thread again and opens nothing. (O-4 to O-7)
2. **A read counts only while its thread is open,** both when it starts and when its answer comes. (O-1, O-4, O-7)
3. **Two reads of one thread:** an answer older than one that was already shown of that thread is not shown, also when he has read another thread since. Only the newest read says that it failed, and every read that starts, a background one too, takes that line down. (O-8, O-10 to O-13)
4. **The view draws a thread only when it is the open one.** Otherwise it says "Loading the thread…" or "This thread could not be read. Open it again to retry.", with no composer. (O-2, O-3)
5. **A failed re-read leaves the thread that is on screen.** (O-9)
6. **An ended DM clears only its own mark.** (O-6)

**What needs a browser: nothing in BF-1142.** Each order is an order of answers and one 300 ms timer. Nothing reads layout, focus or a browser event queue.

### BF-1143: rules

1. **One outcome.** A 2xx answer means the vessel took it. A 4xx, any other status and no answer do not. The lines are BF-1109's for a 4xx and BF-1137's for the rest. (P-1, N-1, T-1)
2. **The box empties at once,** so a second press sends nothing. (N-2, T-3)
3. **What was not taken comes back** to its own composer when that is empty: words, title and files. Otherwise the line repeats the words and names the files, and what he typed since is left alone. Each new line, whatever it says, goes under one that is already there. (P-1 to P-3, P-6, P-8, P-9, P-11, P-12, T-3)
4. **No answer also gives the words back.** BF-1137 does not do this, because his row stays in the chat. The Ward Room has no such row, so the box is the only place left. The thread is read again, so he can see whether they arrived. (P-1)
5. **Drafts live in the store** (`composerDrafts`): one per thread, one per post's reply box, one per channel's new-thread form. (P-4 to P-6, N-3, N-4, T-4 to T-6)
6. **A box that holds words is open** when he comes back to its thread or its channel, also from a channel that holds words too. A reply whose post is no longer among the posts shown keeps its box and its line above the posts, and still goes to that post. (N-3, N-4, N-6 to N-9, T-6, T-8)
7. **An answered DM is never sent twice.** When a copy is not taken, the line carries his words and the answer. His words do not go back, because she has had them. An answer that is not text is written as `(no response)`, so nothing after an answer can fail and lead to a second post. (P-13) Her copy is posted only after his. He can have two messages of one DM on the way (Limits). Each outcome's line goes beneath whichever line is already there: `lineUnder` (B-4) appends and sorts nothing, so two lines stand in the order in which the outcomes came, which can differ from the order in which he sent. (P-7; P-12, where the first message ends first)
8. **BF-812 stands:** a 4xx or a policy refusal of the chat is never rerouted. The words and files go back. (P-8, and the `bf812` file: its assertions and fixtures do not change; only the two comment lines of TA-4 do, with BF-1142)
9. **The fallback post carries no files.** The line says so, under one that is already there, and the files stay staged. (P-10, P-12)
10. **The line** has `role="status"`, wraps, keeps its line breaks, and scrolls in a box at most 96 px high. (P-1)

### BF-1144: rules

1. **Back shows whenever a thread fills the body,** which is every layout but the three panes. It is a button with a name. (L-1 to L-3)
2. **Focus goes to the panel** when the thread stops filling the body and the focused control went with it, as Back does when he presses it, so Escape still closes the Ward Room. The panel takes it only while it is shown. Focus that is elsewhere is left alone. (L-1)
3. **The DM Log tab closes the open thread and shows the log.** The draft stays with the thread. (L-4)

**Limits**

- Drafts and lines live in the page. A reload loses them, as in the chat.
- Until a reload, the page keeps one record for each composer he used, also when it is empty, and one number for each thread it showed. Nothing removes them.
- Starting a send takes down the line of that composer, also when the line repeats earlier words or carries her answer. The chat does the same.
- There is one "thinking" mark. After he sends in a second DM, the first one's Send button works again while its answer is pending.
- "May not have arrived" is literal. If he sends the words again and the first post did arrive, the thread holds them twice.
- The vessel sends the newest 100 posts of a thread. When a reply's post is no longer among them, its box moves above the posts, and a box he was typing in loses the focus. There the box cannot name the post's author. It goes when it holds no words and no line: when he empties it, and while a send is on its way.
- The vessel lists up to 50 unarchived threads of a channel, pinned ones first, then by most recent activity. While a thread is neither open nor in the list, he cannot open it, and its draft is out of sight. It may never come back to the list: a DM thread is archived about a day after it was made, and an old thread can be removed.
- A share-screen error fades after 5 s and can show in another thread until then.
- A reply box or a new-thread form that he closes with words in it stays closed only while it stays mounted and he does not open it himself; its line is still shown. It opens again when he comes back to its thread or its channel, and when the panel mounts it anew, because B-8 and B-9 read the draft at each mount. A change between the one-column layout and the three panes mounts anew what the new layout shows (WR:370-432). The DM Log shows no list and no thread: going there unmounts them, and an open thread is closed (rule 3 of BF-1144). Going back to Channels mounts the list anew, and a form that holds words opens; a reply box that holds words opens when he opens its thread again. Neither the change of layout nor the tabs change the channel (ST:2684, 2710, 2713-2716).

### Rejected

| Alternative | Why not |
|---|---|
| a flag on `selectWardRoomThread` for "do not open" | one function with two jobs is the defect |
| clearing the stored thread on every open | it also needs the check on late answers, and a click on the open thread would blank it |
| aborting the older read | more code, and an answer that has already arrived still needs the check |
| a new store map for Ward Room drafts | `composerDrafts` already holds text, files and a line |
| a mark for a send in flight, per composer | an emptied box already stops a second press |
| repeating the server's words for every 4xx | BF-1109 decided not to read that body, and C5 pins it |
| a copy of BF-1137's two texts | two places to keep equal |
| moving a reply whose post is no longer shown to the thread's composer | it would go to the thread, or in a DM to the chat, and not to the post |
| only a line for such a reply, without its box | he would have to copy his words, and could not answer the post |
| posting her copy when his was refused | an answer without its question |
| the tabs in a wide DM instead of Back | they do not lead back to that DM's threads |
| closing the thread inside `setWardRoomView` | the store action would gain a side effect that one tab needs |

## 3. The change

Apply the blocks byte for byte, in this order. Each SEARCH occurs once in its file when it is applied.

### BF-1142

**A-1.** `ui/src/store/useStore.ts`, six pairs:

```
<<<<<<< SEARCH
  wardRoomThreadDetail: { thread: WardRoomThread; posts: WardRoomPost[] } | null;
=======
  wardRoomThreadDetail: { thread: WardRoomThread; posts: WardRoomPost[] } | null;
  // BF-1142 (#2034): the newest read of the open thread failed. The thread view uses it while it has no thread to show.
  wardRoomThreadReadFailed: boolean;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  selectWardRoomThread: (threadId: string) => void;
=======
  // BF-1142 (#2034 F278): opens a thread, for a click of the Captain's. Everything else reads the open one again.
  selectWardRoomThread: (threadId: string) => void;
  rereadWardRoomThread: (threadId: string) => Promise<void>;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
function _scheduleWardRoomRefresh(store: any) {
=======
// BF-1142 (#2034): the reads of Ward Room threads, numbered in the order they were asked for, and for each thread the newest
// read that was shown.
let _wardRoomReadsAsked = 0;
const _wardRoomReadsShown = new Map<string, number>();

function _scheduleWardRoomRefresh(store: any) {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    if (flags.activeThread) store.selectWardRoomThread(flags.activeThread);
=======
    if (flags.activeThread) void store.rereadWardRoomThread(flags.activeThread);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  wardRoomActiveThread: null,
  wardRoomThreadDetail: null,
=======
  wardRoomActiveThread: null,
  wardRoomThreadDetail: null,
  wardRoomThreadReadFailed: false,
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  selectWardRoomThread: async (threadId: string) => {
    set({ wardRoomActiveThread: threadId });
    try {
      const resp = await fetch(`/api/wardroom/threads/${threadId}`);
      if (resp.ok) {
        const data = await resp.json();
        set({ wardRoomThreadDetail: { thread: data.thread, posts: data.posts || [] } });
      }
    } catch { /* swallow */ }
  },
=======
  selectWardRoomThread: async (threadId: string) => {
    set({ wardRoomActiveThread: threadId });
    await get().rereadWardRoomThread(threadId);
  },
  // BF-1142 (#2034 F278): reads the open thread again. It opens nothing.
  rereadWardRoomThread: async (threadId: string) => {
    if (get().wardRoomActiveThread !== threadId) return; // he has left it: it is not read
    const read = ++_wardRoomReadsAsked;
    set({ wardRoomThreadReadFailed: false }); // the newest read is now this one, and it has not failed
    let data: { thread?: WardRoomThread; posts?: WardRoomPost[] } | null = null;
    try {
      const resp = await fetch(`/api/wardroom/threads/${threadId}`);
      if (resp.ok) data = await resp.json();
    } catch { /* the thread view says that it could not be read */ }
    if (get().wardRoomActiveThread !== threadId) return; // he left it while it was read
    const thread = data?.thread;
    if (!thread) {
      // An older read can answer after this one, so only the newest says that it failed.
      if (read === _wardRoomReadsAsked) set({ wardRoomThreadReadFailed: true });
      return;
    }
    // Two reads of one thread can answer out of order: an answer older than one he was shown is dropped, also when another
    // thread was on screen since.
    if (read < (_wardRoomReadsShown.get(threadId) ?? 0)) return;
    _wardRoomReadsShown.set(threadId, read);
    set({ wardRoomThreadDetail: { thread, posts: data?.posts ?? [] }, wardRoomThreadReadFailed: false });
  },
>>>>>>> REPLACE
```

**A-2.** `ui/src/components/wardroom/WardRoomThreadDetail.tsx`, five pairs:

```
<<<<<<< SEARCH
  const activeThread = useStore(s => s.wardRoomActiveThread);
=======
  const activeThread = useStore(s => s.wardRoomActiveThread);
  const readFailed = useStore(s => s.wardRoomThreadReadFailed);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  if (!detail || !activeThread) return null;

  const { thread, posts } = detail;
  if (!thread) return null;
=======
  if (!activeThread) return null;
  // BF-1142 (#2034): the stored thread can be the one he left, while this one is read or when its read failed. A composer
  // under it would post his words to a thread he does not see.
  if (!detail || detail.thread?.id !== activeThread) {
    return (
      <div
        role="status"
        data-testid="wardroom-thread-not-shown"
        style={{ padding: 16, color: '#8888a0', fontSize: 12, textAlign: 'center' as const }}
      >
        {readFailed ? 'This thread could not be read. Open it again to retry.' : 'Loading the thread…'}
      </div>
    );
  }

  const { thread, posts } = detail;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
      useStore.getState().selectWardRoomThread(activeThread);
      return;
=======
      void useStore.getState().rereadWardRoomThread(activeThread); // BF-1142 (#2034 F278): read again, not opened again
      return;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    useStore.getState().setWardRoomDmPending({
      threadId: activeThread,
      captainText: text,
      startedAt: Date.now(),
    });
=======
    const pending = {
      threadId: activeThread,
      captainText: text,
      startedAt: Date.now(),
    };
    useStore.getState().setWardRoomDmPending(pending);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
      useStore.getState().setWardRoomDmPending(null);
      useStore.getState().selectWardRoomThread(activeThread);
=======
      // BF-1142: only this send's own mark. He may have sent in another thread since.
      if (useStore.getState().wardRoomDmPending === pending) useStore.getState().setWardRoomDmPending(null);
      void useStore.getState().rereadWardRoomThread(activeThread); // BF-1142: the copies, if he is still here
>>>>>>> REPLACE
```

**A-3.** `ui/src/components/wardroom/WardRoomPostItem.tsx`:

```
<<<<<<< SEARCH
      useStore.getState().selectWardRoomThread(threadId);
=======
      void useStore.getState().rereadWardRoomThread(threadId); // BF-1142 (#2034 F278): read again, not opened again
>>>>>>> REPLACE
```

### BF-1143

**B-1.** `ui/src/utils/crewScopeFetch.ts`:

```
<<<<<<< SEARCH
  if (status === 403 && code === 'crew_scope_token_unavailable') return CREW_SCOPE_TOKEN_UNAVAILABLE;
  return null;
}
=======
  if (status === 403 && code === 'crew_scope_token_unavailable') return CREW_SCOPE_TOKEN_UNAVAILABLE;
  return null;
}

// BF-1137 (#2034): what the line by a composer says about a send that got no reply. BF-1143: the Ward Room says the same.
export const NO_ANSWER = 'No answer from the vessel. Your message may not have arrived.';

/** An answer that is not OK, with the vessel's own words when it gave some. */
export function errorAnswerLine(status: number, body: unknown): string {
  const words = errorMessage(body) ?? errorCode(body);
  return `The vessel answered with an error (status ${status})${words ? `: ${words}` : '. Your message may not have been handled.'}`;
}
>>>>>>> REPLACE
```

**B-2.** `ui/src/components/profile/ProfileChatTab.tsx`, two pairs:

```
<<<<<<< SEARCH
import { crewScopeFetch, crewScopeRefusal, errorCode, errorMessage, jsonPost, readJson } from '../../utils/crewScopeFetch';
=======
import { NO_ANSWER, crewScopeFetch, crewScopeRefusal, errorAnswerLine, jsonPost, readJson } from '../../utils/crewScopeFetch';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
// BF-1137 (#2034): what the line above the composer says about a send that got no reply.
const NO_ANSWER = 'No answer from the vessel. Your message may not have arrived.';
const ANSWER_NOT_HANDLED = 'The vessel answered, but this page failed to handle the reply.';

/** An answer that is not OK, with the vessel's own words when it gave some. */
function errorAnswerLine(status: number, body: unknown): string {
  const words = errorMessage(body) ?? errorCode(body);
  return `The vessel answered with an error (status ${status})${words ? `: ${words}` : '. Your message may not have been handled.'}`;
}
=======
// BF-1137 (#2034): what the line above the composer says when an answer came and this page failed on it. The lines for no
// answer and for an error are in `crewScopeFetch.ts`, shared with the Ward Room.
const ANSWER_NOT_HANDLED = 'The vessel answered, but this page failed to handle the reply.';
>>>>>>> REPLACE
```

**B-3.** `ui/src/store/useStore.ts`:

```
<<<<<<< SEARCH
export interface ComposerDraft {
  text: string;
=======
export interface ComposerDraft {
  /** BF-1143 (#2034): the title of a new Ward Room thread. Only that form uses it. */
  title?: string;
  text: string;
>>>>>>> REPLACE
```

**B-4.** `ui/src/components/wardroom/wardRoomRefusal.ts`, two pairs:

```
<<<<<<< SEARCH
import { crewScopeRefusal, readJson } from '../../utils/crewScopeFetch';
=======
import { useStore } from '../../store/useStore';
import type { ChatAttachment } from '../../store/types';
import { NO_ANSWER, crewScopeRefusal, errorAnswerLine, readJson } from '../../utils/crewScopeFetch';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
/** The notice for a post's answer, or `null` when its status is not a 4xx. Only a 401 or 403 body is read. */
export async function postRefusal(response: Response): Promise<string | null> {
  if (!(response.status >= 400 && response.status < 500)) return null;
  return refusalNotice(response.status, [401, 403].includes(response.status) ? await readJson(response) : null);
}
=======
/** BF-1143 (#2034 F279): what became of a Ward Room write: `null` when the vessel took it (a 2xx answer), else the line that
 *  says it did not, or may not have. Of the 4xx answers only a 401 or 403 body is read. It never rejects. */
export async function postOutcome(send: () => Promise<Response>): Promise<string | null> {
  let response: Response;
  try {
    response = await send();
  } catch {
    return NO_ANSWER;
  }
  const { ok, status } = response;
  if (ok) return null;
  if (status >= 400 && status < 500) {
    return refusalNotice(status, [401, 403].includes(status) ? await readJson(response) : null);
  }
  return errorAnswerLine(status, await readJson(response));
}

/* BF-1143: the Ward Room's `composerDrafts` keys: a thread's composer, the reply box of one post, a channel's new thread. */
export const threadDraft = (threadId: string): string => `wardroom:${threadId}`;
export const replyDraft = (threadId: string, postId: string): string => `wardroom:${threadId}:${postId}`;
export const newThreadDraft = (channelId: string): string => `wardroom-new:${channelId}`;

interface Unsent {
  title?: string;
  text: string;
  attachments?: ChatAttachment[];
}

/** BF-1143: a new line goes under the one that is already there, which can hold words or an answer that are nowhere else. */
export const lineUnder = (current: string | null, line: string): string => (current ? `${current}\n${line}` : line);

/** BF-1143: gives back what the vessel did not take (BF-1138's rule). It goes into its own composer when that has no words;
 *  otherwise the line repeats it, and what he typed since is left alone. A line that is already there stays above it. */
export function handBack(owner: string, { title = '', text, attachments = [] }: Unsent, line: string): void {
  useStore.getState().updateComposerDraft(owner, (draft) => {
    if (draft.text || draft.title) {
      const words = [title, text].filter(Boolean).join('\n');
      const files = attachments.map((file) => file.filename || file.attachment_id.slice(0, 12)).join(', ');
      const repeated = `${line} You said: "${words}"${files ? ` (with ${files})` : ''}`;
      return { ...draft, error: lineUnder(draft.error, repeated) };
    }
    return {
      ...draft,
      title,
      text,
      attachments: [...attachments, ...draft.attachments],
      error: lineUnder(draft.error, line),
    };
  });
}
>>>>>>> REPLACE
```

**B-5.** New file `ui/src/components/wardroom/UnsentLine.tsx`:

```tsx
/** BF-1143 (#2034 F279): the line that says a Ward Room write was not taken. It can repeat his words or carry an answer, so
 *  it wraps, keeps their lines, and scrolls in its own box when it is long. */
export function UnsentLine({ text, testId }: { text: string; testId: string }) {
  return (
    <div
      role="status"
      data-testid={testId}
      style={{
        flex: '1 1 100%',
        minWidth: 0,
        maxHeight: 96,
        overflowY: 'auto',
        whiteSpace: 'pre-wrap',
        overflowWrap: 'anywhere',
        color: '#f0b060',
        fontSize: 11,
      }}
    >
      {text}
    </div>
  );
}
```

**B-6.** `ui/src/components/wardroom/WardRoomThreadDetail.tsx`, eighteen pairs:

```
<<<<<<< SEARCH
import { postRefusal, refusalNotice } from './wardRoomRefusal';
=======
import { UnsentLine } from './UnsentLine';
import { handBack, lineUnder, postOutcome, refusalNotice, threadDraft } from './wardRoomRefusal';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const [replyText, setReplyText] = useState('');
  // AD-730-1: pending file-picker attachments for DM replies.
  const [pendingAttachments, setPendingAttachments] = useState<ChatAttachment[]>([]);
  const [attachError, setAttachError] = useState<string | null>(null);
=======
  // BF-1143 (#2034 F279): what he typed and staged here, and the line about a failed send, are this thread's draft in the
  // store. They stay with the thread when he opens another one or closes this one.
  const owner = threadDraft(activeThread ?? '');
  const draft = useStore(s => s.composerDrafts.get(owner));
  const editDraft = useStore(s => s.updateComposerDraft);
  const replyText = draft?.text ?? '';
  const pendingAttachments = draft?.attachments ?? [];
  // An upload error belongs to the thread the file was picked in.
  const [attachError, setAttachError] = useState<{ threadId: string; text: string } | null>(null);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  // BF-812: an AD-698 refusal is shown here rather than posted, so nothing the
  // policy refused reaches the thread by any route.
  // BF-1109 (#2034 F266): one notice per thread, shown only while that thread is open.
  const [denials, setDenials] = useState<Readonly<Record<string, string>>>({});
  const setDenial = (threadId: string, text: string | null) => setDenials((current) => {
    const next = { ...current };
    if (text === null) delete next[threadId];
    else next[threadId] = text;
    return next;
  });
=======
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const shownDenial = denials[activeThread] ?? null;
=======
  // BF-812: an AD-698 refusal is shown on this line rather than posted, so nothing the policy refused reaches the thread by
  // any route. BF-1109 (#2034 F266): the line shows only while its thread is open.
  const line = draft?.error ?? null;
  const attachErrorHere = attachError?.threadId === activeThread ? attachError.text : null;
  const stageFile = (file: ChatAttachment) => editDraft(owner, current => ({
    ...current, attachments: [...current.attachments, file],
  }));
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    const text = replyText.trim();
    if (!text || isThinking) return;
    setReplyText('');
    setDenial(activeThread, null);
=======
    const text = (useStore.getState().composerDrafts.get(owner)?.text ?? '').trim();
    if (!text || isThinking) return;
    // BF-1143: the composer empties at once, and what the vessel does not take comes back to it (`handBack`).
    editDraft(owner, current => ({ ...current, text: '', error: null }));
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
      try {
        // BF-1109: a refused post is named on its own thread and does not reselect it; its text returns to the
        // composer only while that thread is open and the composer is empty.
        const refused = await postRefusal(await postCaptain());
        if (refused !== null) {
          setDenial(activeThread, refused);
          if (useStore.getState().wardRoomActiveThread === activeThread) setReplyText((current) => current || text);
          return;
        }
      } catch { /* swallow */ }
=======
      // BF-1143: a post that was not taken is named on its own thread, whichever thread he is in by then. A file staged in the
      // DM view stays staged, because a post carries none.
      const failed = await postOutcome(postCaptain);
      if (failed !== null) handBack(owner, { text }, failed);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    // Synchronous DM path with thinking indicator + dual-write.
=======
    // Synchronous DM path with thinking indicator + dual-write. The staged files go with this message.
    const attachments = pendingAttachments;
    editDraft(owner, current => ({ ...current, attachments: [] }));
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
        attachment_ids: pendingAttachments.map(a => a.attachment_id),
=======
        attachment_ids: attachments.map(a => a.attachment_id),
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
        setDenial(activeThread, denialNotice(refusal));
=======
        handBack(owner, { text, attachments }, denialNotice(refusal));
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
          setDenial(activeThread, refusalNotice(res.status, data));
=======
          handBack(owner, { text, attachments }, refusalNotice(res.status, data));
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
      const responseText = data?.response || '(no response)';
      // Dual-write: post Captain message, then agent response. Sequential to
      // preserve created_at ordering.
      await postCaptain();
      await jsonPost(`/api/wardroom/threads/${activeThread}/posts`, {
        author_id: targetAgentId,
        body: responseText,
      });
    } catch {
      // Fallback: ensure the user message lands so the proactive cycle can
      // still respond on the next think tick.
      try { await postCaptain(); } catch { /* swallow */ }
    } finally {
      // AD-730-1: clear picker buffer regardless of outcome so the chip
      // strip resets between sends (matches ProfileChatTab).
      setPendingAttachments([]);
=======
      const responseText = typeof data?.response === 'string' && data.response ? data.response : '(no response)';
      // Dual-write: post Captain message, then agent response. Sequential to
      // preserve created_at ordering.
      // BF-1143: she has answered, so his message is not sent again. `postOutcome` never rejects, so a copy that fails does not
      // reach the catch below. Her answer goes on the line, with his words, when the thread did not take both copies.
      const lost = await postOutcome(postCaptain)
        ?? await postOutcome(() => jsonPost(`/api/wardroom/threads/${activeThread}/posts`, {
          author_id: targetAgentId,
          body: responseText,
        }));
      if (lost !== null) {
        // Another message of this DM can have been answered too, and its answer can be on the line.
        const kept = `Your message was answered, but this thread may not have kept the exchange. You said: "${text}" The answer: "${responseText}"`;
        editDraft(owner, current => ({ ...current, error: lineUnder(current.error, kept) }));
      }
    } catch {
      // Fallback: ensure the user message lands so the proactive cycle can
      // still respond on the next think tick.
      const failed = await postOutcome(postCaptain);
      if (failed !== null) {
        handBack(owner, { text, attachments }, failed);
      } else if (attachments.length > 0) {
        const noFiles = 'Your message was posted to the thread without its files. They are still attached here.';
        editDraft(owner, current => ({
          ...current,
          attachments: [...attachments, ...current.attachments],
          error: lineUnder(current.error, noFiles),
        }));
      }
    } finally {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
      setAttachError(`Too large: ${file.name} (${file.size} bytes)`);
=======
      setAttachError({ threadId: thread.id, text: `Too large: ${file.name} (${file.size} bytes)` });
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
        setAttachError(`Upload failed: ${reason}`);
=======
        setAttachError({ threadId: thread.id, text: `Upload failed: ${reason}` });
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
      setPendingAttachments(prev => [...prev, { ...data, filename: file.name }]);
      setAttachError(null);
    } catch (err) {
      setAttachError(`Upload error: ${(err as Error).message}`);
=======
      stageFile({ ...data, filename: file.name });
      setAttachError(null);
    } catch (err) {
      setAttachError({ threadId: thread.id, text: `Upload error: ${(err as Error).message}` });
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    setPendingAttachments(prev => prev.filter(a => a.attachment_id !== id));
=======
    editDraft(owner, current => ({
      ...current, attachments: current.attachments.filter(a => a.attachment_id !== id),
    }));
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
      setPendingAttachments(prev => [...prev, enriched]);
=======
      stageFile(enriched);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
      {(shownDenial || (resolvableDm && (pendingAttachments.length > 0 || attachError || shareError))) && (
=======
      {(line || (resolvableDm && (pendingAttachments.length > 0 || attachErrorHere || shareError))) && (
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
          {resolvableDm && attachError && (
            <span style={{ color: '#ff8080' }}>{attachError}</span>
          )}
=======
          {resolvableDm && attachErrorHere && (
            <span style={{ color: '#ff8080' }}>{attachErrorHere}</span>
          )}
>>>>>>> REPLACE
```

**B-7.** The same file, four more pairs:

```
<<<<<<< SEARCH
          {shownDenial && (
            <span data-testid="wardroom-dm-policy-denial" style={{ color: '#f0b060' }}>{shownDenial}</span>
          )}
=======
          {line && <UnsentLine text={line} testId="wardroom-dm-policy-denial" />}
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
          onChange={e => setReplyText(e.target.value)}
=======
          onChange={e => { const text = e.target.value; editDraft(owner, current => ({ ...current, text })); }}
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
import { WardRoomPostItem } from './WardRoomPostItem';
=======
import { KeptReplies, WardRoomPostItem } from './WardRoomPostItem';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
        {posts.length === 0 && !isThinking && (
=======
        {/* BF-1143: above the posts, where the older ones were. */}
        <KeptReplies threadId={activeThread} shown={flatPosts ?? flattenPosts(posts)} />
        {posts.length === 0 && !isThinking && (
>>>>>>> REPLACE
```

**B-8.** `ui/src/components/wardroom/WardRoomPostItem.tsx`, eight pairs:

```
<<<<<<< SEARCH
import { useState } from 'react';
=======
import { useEffect, useState } from 'react';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
import { postRefusal } from './wardRoomRefusal';
=======
import { UnsentLine } from './UnsentLine';
import { handBack, postOutcome, replyDraft } from './wardRoomRefusal';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const [text, setText] = useState('');
  // BF-1109 (#2034 F266): a refused reply keeps its text and its input open, and names the refusal below the input.
  const [refusal, setRefusal] = useState<string | null>(null);

  const submit = async () => {
    if (!text.trim()) return;
    setRefusal(null);
    try {
      const res = await jsonPost(`/api/wardroom/threads/${threadId}/posts`, {
        author_id: 'captain',
        body: text.trim(),
        parent_id: parentId,
        author_callsign: 'Captain',
      });
      const refused = await postRefusal(res);
      if (refused !== null) {
        setRefusal(refused);
        return;
      }
      setText('');
      onDone();
      void useStore.getState().rereadWardRoomThread(threadId); // BF-1142 (#2034 F278): read again, not opened again
    } catch { /* swallow */ }
  };
=======
  // BF-1143 (#2034 F279): the box's words are this post's draft in the store, so they outlive a move to another thread.
  const owner = replyDraft(threadId, parentId);
  const text = useStore(s => s.composerDrafts.get(owner)?.text ?? '');
  const editDraft = useStore(s => s.updateComposerDraft);

  // The box empties at once, so a second press sends nothing. What the vessel does not take comes back to it.
  const submit = async () => {
    const body = (useStore.getState().composerDrafts.get(owner)?.text ?? '').trim();
    if (!body) return;
    editDraft(owner, current => ({ ...current, text: '', error: null }));
    const failed = await postOutcome(() => jsonPost(`/api/wardroom/threads/${threadId}/posts`, {
      author_id: 'captain',
      body,
      parent_id: parentId,
      author_callsign: 'Captain',
    }));
    if (failed !== null) handBack(owner, { text: body }, failed);
    else if (!useStore.getState().composerDrafts.get(owner)?.text) onDone();
    void useStore.getState().rereadWardRoomThread(threadId); // BF-1142 (#2034 F278): read again, not opened again
  };
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
          onChange={e => setText(e.target.value)}
=======
          onChange={e => { const next = e.target.value; editDraft(owner, current => ({ ...current, text: next })); }}
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
        }}>Send</button>
      </div>
      {refusal && (
        <div data-testid="wardroom-reply-refusal" style={{ marginTop: 4, color: '#f0b060', fontSize: 11 }}>{refusal}</div>
      )}
=======
        }}>Send</button>
      </div>
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const [replying, setReplying] = useState(false);
=======
  const [replying, setReplying] = useState(false);
  // BF-1143 (#2034 F279): a reply box that comes to hold words or a line opens, also when he comes back to the thread.
  const draft = useStore(s => s.composerDrafts.get(replyDraft(threadId, post.id)));
  const held = Boolean(draft?.text || draft?.error);
  useEffect(() => { if (held) setReplying(true); }, [held]);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
        <ReplyInput threadId={threadId} parentId={post.id} onDone={() => setReplying(false)} />
      )}
=======
        <ReplyInput threadId={threadId} parentId={post.id} onDone={() => setReplying(false)} />
      )}
      {draft?.error && (
        <div style={{ marginTop: 4 }}><UnsentLine text={draft.error} testId="wardroom-reply-refusal" /></div>
      )}
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
export function WardRoomPostItem({ post, threadId, depth = 0, flat = false, allPosts, parentCallsign }: {
=======
/** BF-1143 (#2034 F279): the replies that hold words or a line and whose post is not among those shown. The vessel sends only a
 *  thread's newest posts, so an older one can leave while he answers it. Each keeps its box here and still goes to its post. */
export function KeptReplies({ threadId, shown }: { threadId: string; shown: WardRoomPost[] }) {
  const drafts = useStore(s => s.composerDrafts);
  const prefix = replyDraft(threadId, '');
  const kept = Array.from(drafts)
    .filter(([owner, draft]) => owner.startsWith(prefix) && (draft.text || draft.error))
    .map(([owner, draft]) => ({ postId: owner.slice(prefix.length), error: draft.error }))
    .filter(({ postId }) => !shown.some(post => post.id === postId));
  return (
    <>
      {kept.map(({ postId, error }) => (
        <div key={postId} style={{ padding: '8px 0' }}>
          <div style={{ fontSize: 12, color: '#8888a0' }}>Your reply to an earlier post, which is not shown here</div>
          <ReplyInput threadId={threadId} parentId={postId} onDone={() => { /* an empty draft is not shown */ }} />
          {error && (
            <div style={{ marginTop: 4 }}><UnsentLine text={error} testId="wardroom-reply-refusal" /></div>
          )}
        </div>
      ))}
    </>
  );
}

export function WardRoomPostItem({ post, threadId, depth = 0, flat = false, allPosts, parentCallsign }: {
>>>>>>> REPLACE
```

**B-9.** `ui/src/components/wardroom/WardRoomThreadList.tsx`, five pairs:

```
<<<<<<< SEARCH
import { useState } from 'react';
import { useStore } from '../../store/useStore';
import { timeAgo } from './timeAgo';
=======
import { useEffect, useState } from 'react';
import { useStore } from '../../store/useStore';
import { jsonPost } from '../../utils/crewScopeFetch';
import { UnsentLine } from './UnsentLine';
import { timeAgo } from './timeAgo';
import { handBack, newThreadDraft, postOutcome } from './wardRoomRefusal';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const [composing, setComposing] = useState(false);
  const [title, setTitle] = useState('');
  const [body, setBody] = useState('');

  const submitThread = async () => {
    if (!title.trim() || !activeChannel) return;
    try {
      await fetch(`/api/wardroom/channels/${activeChannel}/threads`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          author_id: 'captain',
          title: title.trim(),
          body: body.trim(),
          author_callsign: 'Captain',
        }),
      });
      setTitle('');
      setBody('');
      setComposing(false);
      useStore.getState().refreshWardRoomThreads();
    } catch { /* swallow */ }
  };
=======
  // BF-1143 (#2034 F277, F279): the form is its channel's draft in the store, so a half-typed thread stays with its channel.
  const owner = newThreadDraft(activeChannel ?? '');
  const draft = useStore(s => s.composerDrafts.get(owner));
  const editDraft = useStore(s => s.updateComposerDraft);
  const [composing, setComposing] = useState(false);
  const held = Boolean(draft?.title || draft?.text || draft?.error);
  // Keyed on the channel too: two channels can both hold words, and Cancel closes the form without emptying it.
  useEffect(() => { if (held) setComposing(true); }, [owner, held]);

  // The form empties at once, so a second press posts nothing. What the vessel does not take comes back to it.
  const submitThread = async () => {
    const form = useStore.getState().composerDrafts.get(owner);
    const title = (form?.title ?? '').trim();
    const body = (form?.text ?? '').trim();
    if (!title || !activeChannel) return;
    editDraft(owner, current => ({ ...current, title: '', text: '', error: null }));
    const failed = await postOutcome(() => jsonPost(`/api/wardroom/channels/${activeChannel}/threads`, {
      author_id: 'captain',
      title,
      body,
      author_callsign: 'Captain',
    }));
    const state = useStore.getState();
    // The form on screen can be another channel's by now, and it stays open while it holds words.
    const shown = state.composerDrafts.get(newThreadDraft(state.wardRoomActiveChannel ?? ''));
    if (failed !== null) handBack(owner, { title, text: body }, failed);
    else if (!shown?.title && !shown?.text) setComposing(false);
    state.refreshWardRoomThreads();
  };
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
        {!composing ? (
=======
        {draft?.error && (
          <div style={{ marginBottom: 6 }}><UnsentLine text={draft.error} testId="wardroom-new-thread-line" /></div>
        )}
        {!composing ? (
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
              value={title}
              onChange={e => setTitle(e.target.value)}
=======
              value={draft?.title ?? ''}
              onChange={e => { const title = e.target.value; editDraft(owner, current => ({ ...current, title })); }}
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
              value={body}
              onChange={e => setBody(e.target.value)}
=======
              value={draft?.text ?? ''}
              onChange={e => { const text = e.target.value; editDraft(owner, current => ({ ...current, text })); }}
>>>>>>> REPLACE
```

### BF-1144

**C-1.** `ui/src/components/wardroom/WardRoomPanel.tsx`, five pairs. The header's text does not change:

```
<<<<<<< SEARCH
import { closedSurfaceProps, useOverlayLifecycle } from '../ui/overlay';
=======
import { closedSurfaceProps, useFocusReturnOnClose, useOverlayLifecycle } from '../ui/overlay';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const isWide = effectiveWidth >= 680;
=======
  const isWide = effectiveWidth >= 680;
  // BF-1144 (#2034): only the three panes show a thread beside its list. In every other layout, a wide DM included, the thread
  // fills the body, and Back is the way out. When the focused control goes with the thread, the panel takes the focus, so Escape
  // still closes the Ward Room; focus that is elsewhere is left alone.
  const threePane = isWide && view === 'channels';
  const threadFills = Boolean(activeThread) && !threePane;
  useFocusReturnOnClose(threadFills, () => rootRef.current);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
          {activeThread && !isWide && (
            <span onClick={closeThread} onMouseDown={e => e.stopPropagation()} style={{
              cursor: 'pointer', color: '#8888a0', fontSize: 14, marginRight: 4,
            }}><ArrowLeft size={14} /></span>
          )}
=======
          {threadFills && (
            <IconButton
              label="Back to the thread list"
              onClick={closeThread}
              onMouseDown={e => e.stopPropagation()}
              style={{
                cursor: 'pointer', color: '#8888a0', display: 'flex', alignItems: 'center', justifyContent: 'center',
              }}
            ><ArrowLeft size={14} /></IconButton>
          )}
>>>>>>> REPLACE
```

The next pair is at the DM Log tab:

```
<<<<<<< SEARCH
          <span style={tabStyle(view === 'dms')} onClick={() => setView('dms')}>
=======
          {/* BF-1144: an open thread would cover the log. Its draft stays with it (BF-1143). */}
          <span style={tabStyle(view === 'dms')} onClick={() => { closeThread(); setView('dms'); }}>
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
      {isWide && view === 'channels' ? (
=======
      {threePane ? (
>>>>>>> REPLACE
```

## 4. Tests

| Case | Runs | What it sees on the tree before its change |
|---|---|---|
| O-1 | 1 | A's words where B is open |
| O-2 | 3 | A and its composer (a 500, no answer); an empty pane (no thread in the answer) |
| O-3 | 1 | A and its composer |
| O-4, O-5, O-6 | 3 | the open thread is A again |
| O-7 | 3 | he opens another, he closes: the thread is A again. **He stays: passes** (a guard) |
| O-8 | 1 | the newer words are gone |
| O-9 | 1 | **passes** (a guard) |
| O-10 to O-13 | 4 | no line |
| P-1 to P-13 | 19 | words, files or an answer gone with no line, or on the wrong thread |
| N-1 to N-9 | 10 | an emptied or closed box, two posts, no line, or no read after a refusal (N-7) |
| T-1 to T-8 | 10 | an emptied or closed form, no token, two posts, or words in the wrong channel |
| L-1, L-2 | 2 | no button named "Back to the thread list" |
| L-3 | 1 | **passes** (a guard) |
| L-4 | 1 | the thread's composer is still there |

New runs: 17 + 39 + 4 = **60**.

Revision 6 added N-7, N-8, N-9 and P-13. On the build of revision 5, N-7 and N-8 find no reply box, P-13 finds three posts, two of them his, and N-9 **passes** (a guard against a second box under a nested post).

**The network double lists its routes** by method, path and id. The default answer to a request that is not listed is a 404; planned or not, it is kept in `unexpected` (`answer` in TA-1), and each of the three files requires that list to be empty after every case. Rejecting it would not be enough: the page's own `catch` turns a rejection into an ordinary "no answer" line.

**The seams:** O-4 to O-7 and O-13 (BF-1142), P-6, P-7, N-6 and T-5 (BF-1143) and L-4 (BF-1144) go through the real panel, its parts and the real store. Only the network is doubled.

### BF-1142 test files

**TA-1.** New file `ui/src/components/wardroom/__tests__/wardRoomNetwork.ts`:

```ts
/** BF-1142 to BF-1144 (#2034): the network double of the Ward Room tests. The panel, its parts and the store are the real
 *  ones. Each route is listed with its usual answer. A case can line up other answers for a request, or hold one and settle it
 *  later. A request that is not listed is kept in `unexpected`, which each file checks after every case: the page's own `catch`
 *  could turn a refusal by this double into an ordinary line. */
import { act, fireEvent, screen, within } from '@testing-library/react';
import { vi } from 'vitest';

import { useStore } from '../../../store/useStore';
import type { WardRoomChannel, WardRoomPost, WardRoomThread } from '../../../store/types';

export const SHIP = 'wr-ship';
export const LAB = 'wr-lab';
export const DM = 'wr-dm';
export const AGENT = 'wr-agent';
export const A = 'wr-a';
export const B = 'wr-b';
export const ANSWER = 'Aye, Captain.';
export const LOG_WORDS = 'A word in private';

export const READ = (threadId: string): string => `GET /api/wardroom/threads/${threadId}`;
export const POST = (threadId: string): string => `POST /api/wardroom/threads/${threadId}/posts`;
export const CHAT = `POST /api/agent/${AGENT}/chat`;
export const NEW_THREAD = (channelId: string): string => `POST /api/wardroom/channels/${channelId}/threads`;

export interface Answer { status: number; body: unknown }
export type Plan = Answer | 'hold' | 'reject';
interface Sent { key: string; body: Record<string, unknown> | null; headers: Headers }
interface Held { key: string; settle: (outcome: Answer | 'reject') => void }

export function threadOf(id: string, over: Partial<WardRoomThread> = {}): WardRoomThread {
  return {
    id, channel_id: SHIP, author_id: AGENT, title: `Thread ${id}`, body: '', created_at: 0, last_activity: 0,
    pinned: false, locked: false, thread_mode: 'discuss', max_responders: 0, reply_count: 1, net_score: 0,
    author_callsign: 'Aria', channel_name: 'ship', target_agent_id: AGENT, ...over,
  };
}

export function postOf(threadId: string, id = `${threadId}-post`, body = `Words of ${threadId}`): WardRoomPost {
  return {
    id, thread_id: threadId, parent_id: null, author_id: AGENT, body, created_at: 0, edited_at: null, deleted: false,
    delete_reason: '', deleted_by: '', net_score: 0, author_callsign: 'Aria',
  };
}

function channelOf(id: string, name: string, type: WardRoomChannel['channel_type']): WardRoomChannel {
  return {
    id, name, channel_type: type, department: '', created_by: 'system', created_at: 0, archived: false, description: '',
  };
}

function dmChannels() {
  return [{
    channel: { id: DM, name: 'dm-captain-aria', description: 'Aria', created_at: 0 },
    latest_thread: threadOf('wr-dm-thread', { body: LOG_WORDS }), thread_count: 1, target_agent_id: AGENT,
  }];
}

function response({ status, body }: Answer): Response {
  return { ok: status >= 200 && status < 300, status, json: () => Promise.resolve(body) } as unknown as Response;
}

const usualRead = (threadId: string) => () => ({ thread: threadOf(threadId), posts: [postOf(threadId)] });
const usualList = () => ({ threads: [threadOf(A), threadOf(B)] });
const unread = () => ({});

/** Every route the cases reach, without its query, and the body of its usual answer. The page does not read an `unread` one. */
const ROUTES: ReadonlyMap<string, () => unknown> = new Map<string, () => unknown>([
  [READ(A), usualRead(A)],
  [READ(B), usualRead(B)],
  [POST(A), unread],
  [POST(B), unread],
  [CHAT, () => ({ response: ANSWER })],
  ['POST /api/chat/attachments/multipart', () => (
    { attachment_id: 'wr-file', url: '', mime: 'image/png', sha256: '', size_bytes: 1 }
  )],
  [NEW_THREAD(SHIP), unread],
  [`GET /api/wardroom/channels/${SHIP}/threads`, usualList],
  [`GET /api/wardroom/channels/${LAB}/threads`, usualList],
  ['GET /api/wardroom/dms', dmChannels],
  ['GET /api/wardroom/notifications', () => ({ unread: {} })],
  ['GET /api/recreation/active', () => ({ game: null })], // the store asks for it after a snapshot
]);

function usualAnswer(key: string): Answer {
  const body = ROUTES.get(key);
  return body ? { status: 200, body: body() } : { status: 404, body: { detail: 'Not Found' } };
}

/** Lets every answer that is ready be handled. It uses no timer. */
export async function flush(): Promise<void> {
  await act(async () => { for (let i = 0; i < 60; i += 1) await Promise.resolve(); });
}

export class WardRoomNetwork {
  private readonly sent: Sent[] = [];
  private readonly held: Held[] = [];
  private readonly plans = new Map<string, Plan[]>();
  /** The requests for a route that `ROUTES` does not list, planned or not. */
  readonly unexpected: string[] = [];

  constructor() {
    vi.stubGlobal('fetch', (input: RequestInfo | URL, init?: RequestInit) => this.answer(String(input), init));
  }

  /** Lines up the next answers of `key` (`METHOD /path`, without its query). Each is used once, in order. */
  plan(key: string, ...plans: Plan[]): void {
    this.plans.set(key, [...(this.plans.get(key) ?? []), ...plans]);
  }

  /** The requests of `key` so far. */
  of(key: string): Sent[] {
    return this.sent.filter((request) => request.key === key);
  }

  /** Settles the oldest held request of `key`, with its usual answer unless told otherwise. */
  async settle(key: string, outcome?: Answer | 'reject'): Promise<void> {
    const index = this.held.findIndex((entry) => entry.key === key);
    if (index < 0) throw new Error(`no held request: ${key}`);
    const [entry] = this.held.splice(index, 1);
    entry.settle(outcome ?? usualAnswer(key));
    await flush();
  }

  private answer(input: string, init?: RequestInit): Promise<Response> {
    const key = `${init?.method ?? 'GET'} ${input.split('?')[0]}`;
    this.sent.push({
      key,
      body: typeof init?.body === 'string' ? JSON.parse(init.body) as Record<string, unknown> : null,
      headers: new Headers(init?.headers),
    });
    if (!ROUTES.has(key)) this.unexpected.push(key);
    const plan = this.plans.get(key)?.shift() ?? usualAnswer(key);
    if (plan === 'reject') return Promise.reject(new TypeError('Failed to fetch'));
    if (plan !== 'hold') return Promise.resolve(response(plan));
    return new Promise<Response>((resolve, reject) => {
      this.held.push({
        key,
        settle: (outcome) => {
          if (outcome === 'reject') reject(new TypeError('Failed to fetch'));
          else resolve(response(outcome));
        },
      });
    });
  }
}

/** The Ward Room, shown, with threads A and B in its list and none of them open. */
export function seedWardRoom(view: 'channels' | 'dm-detail', mode: 'docked' | 'floating' | 'maximized'): void {
  useStore.setState({
    wardRoomOpen: true,
    wardRoomDisplayMode: mode,
    wardRoomWindowRect: { x: 80, y: 80, w: 720, h: 640 },
    wardRoomView: view,
    wardRoomChannels: [channelOf(SHIP, 'ship', 'ship'), channelOf(LAB, 'lab', 'custom'), channelOf(DM, 'dm-captain-aria', 'dm')],
    wardRoomDmChannels: dmChannels(),
    wardRoomThreads: [threadOf(A), threadOf(B)],
    wardRoomActiveChannel: view === 'dm-detail' ? DM : SHIP,
    wardRoomUnread: {},
  });
}

/** Opens a thread: a click on its row in the three panes, else the action that click runs. */
export async function openThread(threadId: string): Promise<void> {
  const rail = screen.queryByTestId('wardroom-pane-threads');
  if (rail) fireEvent.click(within(rail).getByText(`Thread ${threadId}`));
  else act(() => { useStore.getState().selectWardRoomThread(threadId); });
  await flush();
}

/** The thread's composer, and the reply box under a post. */
export const composer = (): HTMLTextAreaElement | null => document.querySelector('textarea[placeholder="Reply..."]');
export const replyBox = (): HTMLInputElement | null => document.querySelector('input[placeholder="Reply..."]');

export function typeInto(field: Element | null, text: string): void {
  if (field === null) throw new Error('the field is not on screen');
  fireEvent.change(field, { target: { value: text } });
}

export function enter(field: Element | null): void {
  if (field === null) throw new Error('the field is not on screen');
  fireEvent.keyDown(field, { key: 'Enter' });
}

/** Types into the thread's composer and presses Enter. */
export async function send(text: string): Promise<void> {
  typeInto(composer(), text);
  enter(composer());
  await flush();
}

export function resetWardRoom(): void {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  window.history.replaceState({}, '', '/');
  useStore.setState(useStore.getInitialState(), true);
}
```

**TA-2.** New file `ui/src/components/wardroom/__tests__/WardRoomThread.onScreen.bf1142.test.tsx`:

```tsx
/** BF-1142 (#2034 F278): only a click opens a Ward Room thread, and the thread on screen is the open one. The real panel, its
 *  parts and the real store; the network is the only double. */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { useStore } from '../../../store/useStore';
import type { WSEvent } from '../../../store/types';
import { WardRoomPanel } from '../WardRoomPanel';
import {
  A, B, CHAT, POST, READ, SHIP, WardRoomNetwork, composer, enter, flush, openThread, postOf, replyBox, resetWardRoom,
  seedWardRoom, send, threadOf, typeInto, type Plan,
} from './wardRoomNetwork';

const LOADING = 'Loading the thread…';
const UNREADABLE = 'This thread could not be read. Open it again to retry.';
const WORDS_A = `Words of ${A}`;
const WORDS_B = `Words of ${B}`;
const GENERATION = 'e'.repeat(32);

let net: WardRoomNetwork;

const activeThread = () => useStore.getState().wardRoomActiveThread;
const notShown = () => screen.queryByTestId('wardroom-thread-not-shown')?.textContent ?? null;

function frame(type: string, data: Record<string, unknown>, sequence: number): WSEvent {
  return { type, data, timestamp: 1, stream: { generation: GENERATION, sequence } };
}

/** A crew member posts in `threadId`: the live event, which reads the Ward Room again 300 ms later. */
function crewPostsIn(threadId: string): void {
  act(() => {
    useStore.getState().handleEvent(frame('state_snapshot', {
      agents: [], connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0,
    }, 0));
    useStore.getState().handleEvent(frame('ward_room_post_created', { thread_id: threadId, channel_id: SHIP }, 1));
  });
}

beforeEach(() => { net = new WardRoomNetwork(); });
afterEach(() => { cleanup(); resetWardRoom(); expect(net.unexpected).toEqual([]); });

describe('BF-1142 the thread on screen is the one he opened', () => {
  it('O-1 an answer that comes after he opened another thread leaves that thread on screen', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    net.plan(READ(A), 'hold');
    await openThread(A);
    await openThread(B);
    expect(screen.queryByText(WORDS_B)).not.toBeNull();

    await net.settle(READ(A));

    expect(activeThread()).toBe(B);
    expect(screen.queryByText(WORDS_B)).not.toBeNull();
    expect(screen.queryByText(WORDS_A)).toBeNull();
  });

  it.each<[string, Plan]>([
    ['an error', { status: 500, body: null }],
    ['no answer', 'reject'],
    ['an answer without a thread', { status: 200, body: { thread: null, posts: [] } }],
  ])('O-2 a thread that cannot be read says so, with no composer and no other thread: %s', async (_label, plan) => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    await openThread(A);
    expect(composer()).not.toBeNull();
    net.plan(READ(B), plan, 'hold');

    await openThread(B);

    expect(notShown()).toBe(UNREADABLE);
    expect(composer()).toBeNull();
    expect(screen.queryByText(WORDS_A)).toBeNull();

    await openThread(B); // he tries again
    expect(notShown()).toBe(LOADING);
    await net.settle(READ(B));
    expect(notShown()).toBeNull();
    expect(screen.queryByText(WORDS_B)).not.toBeNull();
    expect(composer()).not.toBeNull();
  });

  it('O-3 while a thread is read, the view says so and shows neither a composer nor the thread he left', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    await openThread(A);
    net.plan(READ(B), 'hold');

    await openThread(B);

    expect(notShown()).toBe(LOADING);
    expect(composer()).toBeNull();
    expect(screen.queryByText(WORDS_A)).toBeNull();
  });

  it('O-4 a channel reply that is accepted after he moved on does not bring him back', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    await openThread(A);
    net.plan(POST(A), 'hold');
    await send('For A');
    await openThread(B);

    await net.settle(POST(A));

    expect(activeThread()).toBe(B);
    expect(screen.queryByText(WORDS_B)).not.toBeNull();
    expect(net.of(READ(A))).toHaveLength(1);
  });

  it('O-5 a reply to a post that is accepted after he moved on does not bring him back', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    await openThread(A);
    fireEvent.click(screen.getByText('Reply'));
    net.plan(POST(A), 'hold');
    typeInto(replyBox(), 'For A');
    enter(replyBox());
    await flush();
    await openThread(B);

    await net.settle(POST(A));

    expect(activeThread()).toBe(B);
    expect(screen.queryByText(WORDS_B)).not.toBeNull();
    expect(net.of(READ(A))).toHaveLength(1);
  });

  it('O-6 a DM answer that comes after he moved on neither brings him back nor ends the wait of the DM he sent since', async () => {
    seedWardRoom('dm-detail', 'maximized');
    render(<WardRoomPanel />);
    net.plan(CHAT, 'hold', 'hold');
    await openThread(A);
    await send('For A');
    await openThread(B);
    await send('For B');
    expect(net.of(CHAT)).toHaveLength(2);

    await net.settle(CHAT); // the answer to A

    expect(net.of(POST(A))).toHaveLength(2);
    expect(activeThread()).toBe(B);
    expect(screen.queryByText(WORDS_B)).not.toBeNull();
    expect(net.of(READ(A))).toHaveLength(1);
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled();
  });

  it.each<[string, () => Promise<void>, string | null]>([
    ['he opens another thread', () => openThread(B), B],
    ['he closes the thread', async () => { act(() => { useStore.getState().closeWardRoomThread(); }); }, null],
    ['he stays', async () => {}, A],
  ])('O-7 a crew post within 300 ms reads its thread again only while it is open: %s', async (_label, move, expected) => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    await openThread(A);
    net.plan(READ(A), { status: 200, body: { thread: threadOf(A), posts: [postOf(A), postOf(A, 'news', 'Crew news')] } });

    crewPostsIn(A);
    await move();
    act(() => { vi.advanceTimersByTime(300); });
    await flush();

    expect(activeThread()).toBe(expected);
    expect(net.of(READ(A))).toHaveLength(expected === A ? 2 : 1);
    expect(screen.queryAllByText('Crew news')).toHaveLength(expected === A ? 1 : 0);
  });

  it('O-8 an older read of the same thread does not replace a newer one', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    net.plan(READ(A), 'hold', {
      status: 200, body: { thread: threadOf(A), posts: [postOf(A), postOf(A, 'newer', 'Newer words')] },
    });
    await openThread(A);
    await openThread(A);
    expect(screen.queryByText('Newer words')).not.toBeNull();

    await net.settle(READ(A));

    expect(screen.queryByText('Newer words')).not.toBeNull();
  });

  it('O-9 a second read that fails leaves the thread on screen', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    await openThread(A);
    net.plan(READ(A), { status: 500, body: null });

    await openThread(A);

    expect(screen.queryByText(WORDS_A)).not.toBeNull();
    expect(composer()).not.toBeNull();
    expect(notShown()).toBeNull();
  });

  it('O-10 an older read that fails says nothing while a newer one is awaited', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    net.plan(READ(A), 'hold', 'hold');
    await openThread(A);
    await openThread(A);

    await net.settle(READ(A), 'reject');
    expect(notShown()).toBe(LOADING);

    await net.settle(READ(A));
    expect(screen.queryByText(WORDS_A)).not.toBeNull();
  });

  it('O-11 an older read that answers after a newer one failed is shown', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    net.plan(READ(A), 'hold', 'reject');
    await openThread(A);
    await openThread(B); // read and shown after A's first read was asked for
    await openThread(A);
    expect(notShown()).toBe(UNREADABLE);

    await net.settle(READ(A));

    expect(notShown()).toBeNull();
    expect(screen.queryByText(WORDS_A)).not.toBeNull();
  });

  it('O-12 an answer older than one he was shown stays away, also when he has read another thread since', async () => {
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    net.plan(READ(A), 'hold', {
      status: 200, body: { thread: threadOf(A), posts: [postOf(A), postOf(A, 'newer', 'Newer words')] },
    }, 'reject');
    await openThread(A);
    await openThread(A);
    expect(screen.queryByText('Newer words')).not.toBeNull();
    await openThread(B);
    expect(screen.queryByText(WORDS_B)).not.toBeNull();
    await openThread(A);
    expect(notShown()).toBe(UNREADABLE);

    await net.settle(READ(A)); // the first read, without the newer words

    expect(notShown()).toBe(UNREADABLE);
    expect(screen.queryByText(WORDS_A)).toBeNull();
  });

  it('O-13 a thread that could not be read says that it is being read while a crew post has it read again', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    seedWardRoom('channels', 'maximized');
    render(<WardRoomPanel />);
    net.plan(READ(A), 'reject', 'hold');
    await openThread(A);
    expect(notShown()).toBe(UNREADABLE);

    crewPostsIn(A);
    act(() => { vi.advanceTimersByTime(300); });
    await flush();

    expect(net.of(READ(A))).toHaveLength(2); // the second one is held
    expect(notShown()).toBe(LOADING);

    await net.settle(READ(A));
    expect(notShown()).toBeNull();
    expect(screen.queryByText(WORDS_A)).not.toBeNull();
  });
});
```

**TA-3.** `ui/src/components/wardroom/__tests__/WardRoomPosts.crewScope.f266.test.tsx` two pairs (N4 ported: a thread is read again only while it is open, so the case opens it; and a comment that spoke of a reselect):

```
<<<<<<< SEARCH
function openNestedReply(): void {
=======
function openNestedReply(): void {
  seedChannel(THREAD_A); // BF-1142: a thread is read again after a reply (N4) only while it is the open one
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
/** How many times `threadId`'s detail was read (the store's reselect after a post). */
=======
/** How many times `threadId`'s detail was read (after a post, the open thread is read again). */
>>>>>>> REPLACE
```

**TA-4.** `ui/src/components/wardroom/__tests__/WardRoomThreadDetail.bf812.test.tsx` (these two comment lines only; acceptance 3):

```
<<<<<<< SEARCH
    // The send's `finally` reselects the thread, which refetches the detail.
    // Answering with `{}` would blank the panel and unmount the notice strip.
=======
    // The send's `finally` reads the thread again, so it is answered in full.
    // Before BF-1142, `{}` here blanked the panel and unmounted the notice strip.
>>>>>>> REPLACE
```

### BF-1143 test files

**TB-1.** New file `ui/src/components/wardroom/__tests__/WardRoomSends.bf1143.test.tsx`:

```tsx
/** BF-1143 (#2034 F279, F277): a Ward Room write the vessel did not take keeps his words and says so, a crew answer the thread
 *  did not take is shown, and each thread has its own draft. The real panel, its parts and the real store; the network is the
 *  only double. */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import { useStore } from '../../../store/useStore';
import { WardRoomPanel } from '../WardRoomPanel';
import {
  A, AGENT, ANSWER, B, CHAT, NEW_THREAD, POST, READ, SHIP, WardRoomNetwork, composer, enter, flush, openThread, postOf, replyBox,
  resetWardRoom, seedWardRoom, send, threadOf, typeInto, type Answer, type Plan,
} from './wardRoomNetwork';

const TEXT = 'Status of the reactor drill?';
const NO_ANSWER = 'No answer from the vessel. Your message may not have arrived.';
const REFUSED = 'The server refused this request (400). Nothing was sent.';
const UNAVAILABLE = 'The vessel answered with an error (status 503): Ward Room not available';
const NO_FILES = 'Your message was posted to the thread without its files. They are still attached here.';
const LOCKED: Plan = { status: 400, body: { detail: 'Thread is locked' } };
const DOWN: Plan = { status: 503, body: { detail: 'Ward Room not available' } };
const TAKEN: Plan = { status: 200, body: {} };

/** The line about an answered DM whose copies the thread did not take. */
const kept = (said: string, answer: string): string =>
  `Your message was answered, but this thread may not have kept the exchange. You said: "${said}" The answer: "${answer}"`;

const THREAD_LINE = 'wardroom-dm-policy-denial';
const REPLY_LINE = 'wardroom-reply-refusal';
const FORM_LINE = 'wardroom-new-thread-line';

let net: WardRoomNetwork;

const line = (testId: string): string | null => screen.queryByTestId(testId)?.textContent ?? null;
const files = (): number => screen.queryAllByText('drill.png').length;
const authors = (threadId: string): unknown[] => net.of(POST(threadId)).map((post) => post.body?.author_id);

/** Picks files in the DM composer. */
async function stage(...picked: File[]): Promise<void> {
  const picker = document.querySelector<HTMLInputElement>('input[type="file"]');
  if (picker === null) throw new Error('the picker is not on screen');
  Object.defineProperty(picker, 'files', { value: picked, configurable: true });
  fireEvent.change(picker);
  await flush();
}

const drill = (): File => new File(['x'], 'drill.png', { type: 'image/png' });

async function showThreePanes(): Promise<void> {
  seedWardRoom('channels', 'maximized');
  render(<WardRoomPanel />);
  await openThread(A);
}

async function showDm(): Promise<void> {
  seedWardRoom('dm-detail', 'maximized');
  render(<WardRoomPanel />);
  await openThread(A);
}

beforeEach(() => { net = new WardRoomNetwork(); });
afterEach(() => { cleanup(); resetWardRoom(); expect(net.unexpected).toEqual([]); });

describe('BF-1143 a channel reply', () => {
  it.each<[string, Plan, string]>([
    ['an error with the vessel\'s words', DOWN, UNAVAILABLE],
    ['an error without words', { status: 500, body: null }, 'The vessel answered with an error (status 500). Your message may not have been handled.'],
    ['no answer', 'reject', NO_ANSWER],
  ])('P-1 a reply that was not taken comes back, with a line that says why, and the thread is read again: %s', async (_label, plan, said) => {
    await showThreePanes();
    net.plan(POST(A), plan);

    await send(TEXT);

    expect(composer()?.value).toBe(TEXT);
    expect(line(THREAD_LINE)).toBe(said);
    expect(screen.getByTestId(THREAD_LINE)).toHaveAttribute('role', 'status');
    expect(screen.getByTestId(THREAD_LINE).style.maxHeight).toBe('96px');
    expect(net.of(READ(A))).toHaveLength(2);
  });

  it('P-2 what he typed since stays, and the line repeats the words that did not go', async () => {
    await showThreePanes();
    net.plan(POST(A), 'hold');
    await send(TEXT);
    expect(composer()?.value).toBe('');
    typeInto(composer(), 'Next words');

    await net.settle(POST(A), 'reject');

    expect(composer()?.value).toBe('Next words');
    expect(line(THREAD_LINE)).toBe(`${NO_ANSWER} You said: "${TEXT}"`);
  });

  it('P-3 of two sends that both fail, the words of neither are lost', async () => {
    await showThreePanes();
    net.plan(POST(A), 'hold', 'hold');
    await send('First');
    await send('Second');

    await net.settle(POST(A), 'reject');
    await net.settle(POST(A), 'reject');

    expect(composer()?.value).toBe('First');
    expect(line(THREAD_LINE)).toBe(`${NO_ANSWER}\n${NO_ANSWER} You said: "Second"`);
  });
});

describe('BF-1143 each thread has its own draft', () => {
  it('P-4 typed words stay with their thread when he opens another one or closes it', async () => {
    await showThreePanes();
    typeInto(composer(), 'Half a thought');
    await openThread(B);
    expect(composer()?.value).toBe('');
    typeInto(composer(), 'For B');

    act(() => { useStore.getState().closeWardRoomThread(); });
    await openThread(A);
    expect(composer()?.value).toBe('Half a thought');
    await openThread(B);
    expect(composer()?.value).toBe('For B');
  });

  it('P-5 a staged file and an upload error stay with the thread they were picked in', async () => {
    await showDm();
    const big = new File(['x'], 'big.png', { type: 'image/png' });
    Object.defineProperty(big, 'size', { value: 10 * 1024 * 1024 + 1 });
    await stage(drill(), big);
    expect(files()).toBe(1);
    expect(screen.queryByText(/^Too large: big\.png/)).not.toBeNull();

    await openThread(B);
    expect(files()).toBe(0);
    expect(screen.queryByText(/^Too large: big\.png/)).toBeNull();

    await openThread(A);
    expect(files()).toBe(1);
    expect(screen.queryByText(/^Too large: big\.png/)).not.toBeNull();
  });

  it('P-6 a failure that comes after he moved on is told on its own thread', async () => {
    await showThreePanes();
    net.plan(POST(A), 'hold');
    await send(TEXT);
    await openThread(B);
    typeInto(composer(), 'For B');

    await net.settle(POST(A), 'reject');

    expect(useStore.getState().wardRoomActiveThread).toBe(B);
    expect(composer()?.value).toBe('For B');
    expect(line(THREAD_LINE)).toBeNull();

    await openThread(A);
    expect(composer()?.value).toBe(TEXT);
    expect(line(THREAD_LINE)).toBe(NO_ANSWER);
  });
});

describe('BF-1143 a DM', () => {
  it.each<[string, Plan[], string[]]>([
    ['a locked thread', [LOCKED], ['captain']],
    ['no answer to his copy', ['reject'], ['captain']],
    ['no answer to her copy', [TAKEN, 'reject'], ['captain', AGENT]],
  ])('P-7 an answer the thread did not take is shown, and his message is posted once: %s', async (_label, plans, posted) => {
    await showDm();
    net.plan(POST(A), ...plans);

    await send(TEXT);

    expect(net.of(CHAT)).toHaveLength(1);
    expect(authors(A)).toEqual(posted);
    expect(line(THREAD_LINE)).toBe(kept(TEXT, ANSWER));
    expect(composer()?.value).toBe('');
  });

  it.each<[string, Plan, string]>([
    ['a policy refusal', { status: 403, body: { error: 'intent_denied', reason: 'rbac' } }, 'Policy refused this request (rbac). Nothing was sent.'],
    ['another refusal', { status: 400, body: { detail: 'Busy' } }, REFUSED],
  ])('P-8 a refused DM gives his words and files back and is not posted to the thread: %s', async (_label, plan, said) => {
    await showDm();
    await stage(drill());
    net.plan(CHAT, plan);

    await send(TEXT);

    expect(net.of(POST(A))).toHaveLength(0);
    expect(composer()?.value).toBe(TEXT);
    expect(files()).toBe(1);
    expect(line(THREAD_LINE)).toBe(said);
  });

  it('P-9 a refused DM names its words and files on the line when he has typed since', async () => {
    await showDm();
    await stage(drill());
    net.plan(CHAT, 'hold');
    await send(TEXT);
    typeInto(composer(), 'Next words');

    await net.settle(CHAT, { status: 400, body: { detail: 'Busy' } });

    expect(composer()?.value).toBe('Next words');
    expect(line(THREAD_LINE)).toBe(`${REFUSED} You said: "${TEXT}" (with drill.png)`);
    expect(files()).toBe(0);
  });

  it('P-10 a DM that falls back to a post says that its files did not go, and keeps them', async () => {
    await showDm();
    await stage(drill());
    net.plan(CHAT, { status: 500, body: null });

    await send(TEXT);

    expect(authors(A)).toEqual(['captain']);
    expect(composer()?.value).toBe('');
    expect(line(THREAD_LINE)).toBe(NO_FILES);
    expect(files()).toBe(1);
  });

  it('P-11 a DM that neither the chat nor the thread took comes back with its files', async () => {
    await showDm();
    await stage(drill());
    net.plan(CHAT, 'reject');
    net.plan(POST(A), 'reject');

    await send(TEXT);

    expect(authors(A)).toEqual(['captain']);
    expect(composer()?.value).toBe(TEXT);
    expect(files()).toBe(1);
    expect(line(THREAD_LINE)).toBe(NO_ANSWER);
  });

  it.each<[string, Answer, Plan, string]>([
    ['answered too', { status: 200, body: { response: 'Two.' } }, LOCKED, kept('Second', 'Two.')],
    ['posted without its files', { status: 500, body: null }, TAKEN, NO_FILES],
  ])('P-12 an answer on the line stays when a later message of the same DM ends: %s', async (_label, outcome, copy, said) => {
    await showDm();
    net.plan(CHAT, 'hold', { status: 200, body: { response: ANSWER } }, 'hold');
    net.plan(POST(A), LOCKED, copy);
    await send('First');
    await openThread(B);
    await send('For B'); // the one pending mark moves to B, so Send works again in A
    await openThread(A);
    await stage(drill());
    await send('Second');
    expect(net.of(CHAT)).toHaveLength(3);

    await net.settle(CHAT, { status: 200, body: { response: 'One.' } });
    expect(line(THREAD_LINE)).toBe(kept('First', 'One.'));
    await net.settle(CHAT, outcome);

    expect(line(THREAD_LINE)).toBe(`${kept('First', 'One.')}\n${said}`);
  });

  it('P-13 an answer that is not text is written as "(no response)", and his message is posted once, also when her copy is refused', async () => {
    await showDm();
    net.plan(CHAT, { status: 200, body: { response: { toString: 1 } } }); // it cannot be made into text
    net.plan(POST(A), TAKEN, { status: 422, body: null });

    await send(TEXT);

    expect(authors(A)).toEqual(['captain', AGENT]);
    expect(net.of(POST(A))[1].body?.body).toBe('(no response)');
    expect(line(THREAD_LINE)).toBe(kept(TEXT, '(no response)'));
  });
});

describe('BF-1143 a reply to a post', () => {
  async function openReply(): Promise<void> {
    await showThreePanes();
    fireEvent.click(screen.getByText('Reply'));
  }

  it.each<[string, Plan, string]>([
    ['an error', DOWN, UNAVAILABLE],
    ['no answer', 'reject', NO_ANSWER],
  ])('N-1 a reply that was not taken stays in its box, with a line that says why: %s', async (_label, plan, said) => {
    await openReply();
    net.plan(POST(A), plan);

    typeInto(replyBox(), TEXT);
    enter(replyBox());
    await flush();

    expect(replyBox()?.value).toBe(TEXT);
    expect(line(REPLY_LINE)).toBe(said);
  });

  it('N-2 two presses post one reply', async () => {
    await openReply();
    net.plan(POST(A), 'hold');

    typeInto(replyBox(), TEXT);
    enter(replyBox());
    enter(replyBox());
    await flush();

    expect(net.of(POST(A))).toHaveLength(1);
  });

  it('N-3 a reply that fails after he moved on waits in its box', async () => {
    await openReply();
    net.plan(POST(A), 'hold');
    typeInto(replyBox(), TEXT);
    enter(replyBox());
    await flush();
    await openThread(B);

    await net.settle(POST(A), 'reject');
    await openThread(A);

    expect(replyBox()?.value).toBe(TEXT);
    expect(line(REPLY_LINE)).toBe(NO_ANSWER);
  });

  it('N-4 a half-typed reply is there when he comes back to the thread', async () => {
    await openReply();
    typeInto(replyBox(), 'Half a reply');

    await openThread(B);
    expect(replyBox()).toBeNull();
    await openThread(A);

    expect(replyBox()?.value).toBe('Half a reply');
  });

  it('N-5 an accepted reply leaves the box open when he has typed since', async () => {
    await openReply();
    net.plan(POST(A), 'hold');
    typeInto(replyBox(), TEXT);
    enter(replyBox());
    await flush();
    typeInto(replyBox(), 'More');

    await net.settle(POST(A));

    expect(replyBox()?.value).toBe('More');
  });

  it('N-6 a reply that fails after he came back opens its box again', async () => {
    await openReply();
    net.plan(POST(A), 'hold');
    typeInto(replyBox(), TEXT);
    enter(replyBox());
    await flush();
    await openThread(B);
    await openThread(A);
    expect(replyBox()).toBeNull();

    await net.settle(POST(A), 'reject');

    expect(replyBox()?.value).toBe(TEXT);
    expect(line(REPLY_LINE)).toBe(NO_ANSWER);
  });

  /** The thread as the vessel sends it when newer posts have taken the place of the one he answers. */
  const LATER: Plan = { status: 200, body: { thread: threadOf(A), posts: [postOf(A, 'wr-a-later', 'Later words')] } };

  it('N-7 a reply that was not taken keeps its box and its line when its post is no longer shown, and still goes to that post', async () => {
    await openReply();
    net.plan(POST(A), 'reject');
    net.plan(READ(A), LATER, LATER, LATER);
    typeInto(replyBox(), TEXT);
    enter(replyBox());
    await flush();

    expect(screen.queryByText(`Words of ${A}`)).toBeNull();
    expect(replyBox()?.value).toBe(TEXT);
    expect(line(REPLY_LINE)).toBe(NO_ANSWER);

    await openThread(B);
    expect(replyBox()).toBeNull();
    await openThread(A);
    expect(replyBox()?.value).toBe(TEXT);
    expect(line(REPLY_LINE)).toBe(NO_ANSWER);

    enter(replyBox());
    await flush();
    expect(net.of(POST(A)).map((post) => post.body?.parent_id)).toEqual([`${A}-post`, `${A}-post`]);
    expect(replyBox()).toBeNull();
    expect(line(REPLY_LINE)).toBeNull();
  });

  it('N-8 a half-typed reply is there when he comes back and its post is no longer shown', async () => {
    await openReply();
    typeInto(replyBox(), 'Half a reply');
    await openThread(B);
    net.plan(READ(A), LATER);

    await openThread(A);

    expect(screen.queryByText(`Words of ${A}`)).toBeNull();
    expect(replyBox()?.value).toBe('Half a reply');
    expect(line(REPLY_LINE)).toBeNull();
  });

  it('N-9 a reply to a post under another one has one box and one line', async () => {
    const nested: Plan = {
      status: 200, body: { thread: threadOf(A), posts: [{ ...postOf(A, 'wr-a-first', 'First words'), children: [postOf(A)] }] },
    };
    net.plan(READ(A), nested, nested);
    net.plan(POST(A), 'reject');
    await showThreePanes();
    fireEvent.click(screen.getAllByText('Reply')[1]);
    typeInto(replyBox(), TEXT);
    enter(replyBox());
    await flush();

    expect(net.of(POST(A))[0].body?.parent_id).toBe(`${A}-post`);
    expect(document.querySelectorAll('input[placeholder="Reply..."]')).toHaveLength(1);
    expect(screen.getAllByTestId(REPLY_LINE)).toHaveLength(1);
  });
});

describe('BF-1143 a new thread', () => {
  const titleField = (): HTMLInputElement | null => document.querySelector('input[placeholder="Thread title"]');
  const bodyField = (): HTMLTextAreaElement | null => document.querySelector('textarea[placeholder="Body (optional)"]');

  function showList(mode: 'docked' | 'maximized'): void {
    seedWardRoom('channels', mode);
    render(<WardRoomPanel />);
    fireEvent.click(screen.getByText('New Thread...'));
  }

  function fill(): void {
    typeInto(titleField(), 'Drill');
    typeInto(bodyField(), 'At noon');
  }

  async function press(): Promise<void> {
    fireEvent.click(screen.getByRole('button', { name: 'Post' }));
    await flush();
  }

  async function openChannel(name: string): Promise<void> {
    fireEvent.click(within(screen.getByTestId('wardroom-pane-channels')).getByText(name));
    await flush();
  }

  it.each<[string, Plan, string]>([
    ['a refusal', { status: 400, body: { detail: 'Channel is archived' } }, REFUSED],
    ['an error', DOWN, UNAVAILABLE],
    ['no answer', 'reject', NO_ANSWER],
  ])('T-1 a thread that was not taken stays in its form, with a line that says why: %s', async (_label, plan, said) => {
    showList('maximized');
    net.plan(NEW_THREAD(SHIP), plan);
    fill();

    await press();

    expect(titleField()?.value).toBe('Drill');
    expect(bodyField()?.value).toBe('At noon');
    expect(line(FORM_LINE)).toBe(said);
  });

  it('T-2 a thread that was taken carries the page token, closes its form and reads the list again', async () => {
    window.history.replaceState({}, '', '/?token=tok-bf1143');
    showList('maximized');
    fill();

    await press();

    const [posted] = net.of(NEW_THREAD(SHIP));
    expect(posted.body).toEqual({ author_id: 'captain', title: 'Drill', body: 'At noon', author_callsign: 'Captain' });
    expect(posted.headers.get('Authorization')).toBe('Bearer tok-bf1143');
    expect(net.of(`GET /api/wardroom/channels/${SHIP}/threads`)).toHaveLength(1);
    expect(titleField()).toBeNull();
    expect(line(FORM_LINE)).toBeNull();
  });

  it('T-3 two presses post one thread, and a title typed since is kept when it fails', async () => {
    showList('maximized');
    net.plan(NEW_THREAD(SHIP), 'hold');
    fill();
    await press();
    await press();
    expect(net.of(NEW_THREAD(SHIP))).toHaveLength(1);
    typeInto(titleField(), 'Next');

    await net.settle(NEW_THREAD(SHIP), 'reject');

    expect(titleField()?.value).toBe('Next');
    expect(line(FORM_LINE)).toBe(`${NO_ANSWER} You said: "Drill\nAt noon"`);
  });

  it('T-4 a half-typed thread stays with its channel', async () => {
    showList('maximized');
    fill();

    await openChannel('lab');
    expect(titleField()?.value).toBe('');
    await openChannel('ship');

    expect(titleField()?.value).toBe('Drill');
    expect(bodyField()?.value).toBe('At noon');
  });

  it('T-5 a thread that fails after he changed channel comes back to its own channel', async () => {
    showList('maximized');
    net.plan(NEW_THREAD(SHIP), 'hold');
    fill();
    await press();
    await openChannel('lab');

    await net.settle(NEW_THREAD(SHIP), 'reject');
    expect(titleField()?.value).toBe('');
    expect(line(FORM_LINE)).toBeNull();

    await openChannel('ship');
    expect(titleField()?.value).toBe('Drill');
    expect(line(FORM_LINE)).toBe(NO_ANSWER);
  });

  it('T-6 a half-typed thread is there after he read a thread in the narrow layout', async () => {
    showList('docked');
    fill();

    await openThread(A);
    expect(titleField()).toBeNull();
    act(() => { useStore.getState().closeWardRoomThread(); });
    await flush();

    expect(titleField()?.value).toBe('Drill');
    expect(bodyField()?.value).toBe('At noon');
  });

  it('T-7 an accepted thread leaves the form open when he has typed the next one', async () => {
    showList('maximized');
    net.plan(NEW_THREAD(SHIP), 'hold');
    fill();
    await press();
    typeInto(titleField(), 'Next');

    await net.settle(NEW_THREAD(SHIP));

    expect(titleField()?.value).toBe('Next');
  });

  it('T-8 of two channels that both hold a half-typed thread, each opens its form when he comes to it, also after Cancel', async () => {
    showList('maximized');
    fill();
    await openChannel('lab');
    typeInto(titleField(), 'Sweep');
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(titleField()).toBeNull();

    await openChannel('ship');
    expect(titleField()?.value).toBe('Drill');
    await openChannel('lab');
    expect(titleField()?.value).toBe('Sweep');
  });
});
```

**TB-2.** `ui/src/components/wardroom/__tests__/WardRoomPosts.crewScope.f266.test.tsx`, three pairs (C6 pinned the defect; the drafts are now in the store):

```
<<<<<<< SEARCH
    wardRoomThreadDetail: null, wardRoomDmChannels: [], wardRoomDmPending: null,
=======
    wardRoomThreadDetail: null, wardRoomDmChannels: [], wardRoomDmPending: null, composerDrafts: new Map(),
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  it('C6 a 500 keeps today\'s handling: no notice, the text cleared, the thread read again', async () => {
=======
  // BF-1143 (#2034 F279): this case pinned the defect ("no notice, the text cleared"): a 500 took his words with no line.
  it('C6 a 500 keeps the Captain\'s text, gives the vessel\'s words, and the thread is read again', async () => {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    await waitFor(() => expect(detailReads(THREAD_A)).toBe(1));
    expect(screen.queryByTestId(NOTICE)).toBeNull();
    expect(composer().value).toBe('');
  });
=======
    await waitFor(() => expect(detailReads(THREAD_A)).toBe(1));
    expect(screen.queryByTestId(NOTICE)?.textContent).toBe('The vessel answered with an error (status 500): internal_error');
    expect(composer().value).toBe(TEXT);
  });
>>>>>>> REPLACE
```

**TB-3.** `ui/src/__tests__/WardRoomThreadDetail.attach.test.tsx`:

```
<<<<<<< SEARCH
    wardRoomDmPending: null,
=======
    wardRoomDmPending: null,
    composerDrafts: new Map(), // BF-1143: a staged file is in the store, so one case's file would reach the next
>>>>>>> REPLACE
```

**TB-4.** `ui/src/__tests__/WardRoomThreadDetail.shareScreen.test.tsx`:

```
<<<<<<< SEARCH
    wardRoomDmPending: null,
=======
    wardRoomDmPending: null,
    composerDrafts: new Map(), // BF-1143: a staged file is in the store, so one case's file would reach the next
>>>>>>> REPLACE
```

**TB-5.** `ui/src/__tests__/WardRoomThreadList.multiAgent.test.tsx` (its store double has no drafts):

```
<<<<<<< SEARCH
    refreshWardRoomThreads: vi.fn(),
=======
    refreshWardRoomThreads: vi.fn(),
    composerDrafts: new Map(), // BF-1143: the new-thread form is a draft in the store
    updateComposerDraft: vi.fn(),
>>>>>>> REPLACE
```

### BF-1144 test file

**TC-1.** New file `ui/src/components/wardroom/__tests__/WardRoomPanel.leaveThread.bf1144.test.tsx`:

```tsx
/** BF-1144 (#2034): he can leave a Ward Room thread in every layout, and the DM Log tab shows the log. The real panel, its
 *  parts and the real store; the network is the only double. */
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import { useStore } from '../../../store/useStore';
import { WardRoomPanel } from '../WardRoomPanel';
import {
  A, B, LOG_WORDS, WardRoomNetwork, composer, flush, openThread, resetWardRoom, seedWardRoom, typeInto,
} from './wardRoomNetwork';

const back = (): HTMLElement | null => screen.queryByRole('button', { name: 'Back to the thread list' });

let net: WardRoomNetwork;

beforeEach(() => { net = new WardRoomNetwork(); });
afterEach(() => { cleanup(); resetWardRoom(); expect(net.unexpected).toEqual([]); });

describe('BF-1144 the way out of a thread', () => {
  it('L-1 a DM thread in the default floating window has Back, and Escape still works after it', async () => {
    const user = userEvent.setup();
    seedWardRoom('dm-detail', 'floating');
    render(<WardRoomPanel />);
    await openThread(A);
    expect(composer()).not.toBeNull();
    expect(screen.queryByTestId('wardroom-three-pane')).toBeNull();

    await user.click(screen.getByRole('button', { name: 'Back to the thread list' }));

    expect(useStore.getState().wardRoomActiveThread).toBeNull();
    expect(screen.queryByText(`Thread ${B}`)).not.toBeNull();
    expect(back()).toBeNull();
    expect(screen.getByTestId('wardroom-panel')).toHaveFocus();
    await user.keyboard('{Escape}');
    expect(useStore.getState().wardRoomOpen).toBe(false);
  });

  it('L-2 the docked Back is a button with a name, and it closes the thread', async () => {
    seedWardRoom('channels', 'docked');
    render(<WardRoomPanel />);
    await openThread(A);
    expect(useStore.getState().wardRoomActiveThread).toBe(A);

    fireEvent.click(screen.getByRole('button', { name: 'Back to the thread list' }));

    expect(useStore.getState().wardRoomActiveThread).toBeNull();
    expect(screen.queryByText(`Thread ${B}`)).not.toBeNull();
  });

  it('L-3 the three panes show the list beside the thread, so they have no Back', async () => {
    seedWardRoom('channels', 'floating');
    render(<WardRoomPanel />);
    await openThread(A);

    expect(composer()).not.toBeNull();
    expect(screen.queryByTestId('wardroom-three-pane')).not.toBeNull();
    expect(back()).toBeNull();
  });

  it('L-4 the DM Log tab shows the log over an open thread, and the thread keeps its draft', async () => {
    seedWardRoom('channels', 'floating');
    render(<WardRoomPanel />);
    await openThread(A);
    typeInto(composer(), 'Half a thought');

    fireEvent.click(screen.getByText('DM Log'));
    await flush();

    expect(composer()).toBeNull();
    expect(screen.queryByText(LOG_WORDS)).not.toBeNull();

    fireEvent.click(screen.getByText('Channels', { selector: 'span' }));
    await openThread(A);
    expect(composer()?.value).toBe('Half a thought');
  });
});
```

## 5. Enumeration

All searches at `124c66de0` over `ui/src`, by Grep.

**Callers of `selectWardRoomThread`** (`selectWardRoomThread`):

| Place | After |
|---|---|
| WL:10, used at WL:54 (the click) | unchanged, the one opener |
| WT:129, WT:192, WP:38, ST:1152 | `rereadWardRoomThread` |
| `WardRoomThreadList.multiAgent.test.tsx:10, 71, 76` | kept |

**The open thread** (`wardRoomActiveThread|wardRoomThreadDetail`), app code: written by ST:1882-1883, 2653, 2675, 2680 and 2684; read by WT:59-60 and 125, WR:112 and ST:4243. No other app file names either.

**The pending mark** (`wardRoomDmPending|setWardRoomDmPending`): written by WT:134 and 191 through ST:2711; read by WT:64.

**The refresh scheduler** (`_scheduleWardRoomRefresh`): scheduled at ST:4238, 4249, 4256 and 4261. Only ST:4244 marks the open thread.

**Drafts** (`composerDrafts|updateComposerDraft`): app code is ST:825-826, 1961-1972 and 2428-2435, and PT. ST:2428-2435 moves only `agent:` and `thread:` keys. No app code walked all the keys, so new keys disturb nothing. `KeptReplies` (B-8) now does, and takes only the reply keys of the open thread.

**Refusal helpers:** `postRefusal` WT:122, WP:31; `refusalNotice` WT:170 and inside RF. `errorAnswerLine` and `NO_ANSWER` were PT's own (PT:481, 485, 2361, 2415, 2549). `errorCode` and `errorMessage` are used in PT only at 486.

**Layout** (`isWide|effectiveWidth`): WR:201-205, 303, 312, 355 and 370. WR:312 (the header's text) and WR:355 (the tabs) are unchanged.

**Tests**

| Test | Fate | Why |
|---|---|---|
| `f266` C6 | ported (TB-2) | it pinned the defect |
| `f266` N4 | ported (TA-3) | it expected a re-read of a thread that was not open |
| `f266` C1 to C5, K1, C7, D1, D2, N1 to N3 | kept, fixture changed | the lines keep their texts and test ids; C5's unread body stays unread |
| `WardRoomThreadDetail.bf812` (10) | kept; two comment lines change (TA-4), nothing else | BF-812's rule |
| `WardRoomDmSync` (11), its line 104 included | kept | the fallback stays. An answer `{}` now leaves the thread on screen instead of an empty view |
| `WardRoomThreadDetail.attach`, `.shareScreen` | kept, fixture changed | a staged file is in the store now |
| `WardRoomThreadList.multiAgent` | kept, fixture changed | its store double had no drafts |
| `WardRoomPanel.windowmode` 14 and 15 | kept | 14 now shows "Loading the thread…" in the detail pane; it asserts only the rails and no empty state |
| `WardRoomPanel.lifecycle`, "a reply typed … survives" | kept | the text is in the store, and that file resets the store after each case |
| `WardRoomPanel.test.tsx` | kept | store actions with unchanged behaviour |
| `WardRoomReplies.safeText.ad1202`, `safeMarkdown.surfaces.bf1140`, `WardRoomPostItem`, `closedSurfaces.ad1202`, `dockedPanels.ad1308s2b` | kept | their open id equals their thread's id, or no thread is open |
| `ProfileChatTab.openMicSend.bf1135`, `ProfileChatTabVoice` | kept | they pin BF-1137's texts, which move and do not change |

## 6. Mutation table

52 rows; rows 43 to 46 came with revision 1 and rows 47 to 52 with revision 6. Each `old` is one line and occurs once in its file on the final tree, ignoring leading spaces. "(none)" removes the line. Killers are by reading. A named case fails with its row applied, and others may fail too. A case with several runs is named without a label only when all its runs fail. Report a survivor to the Architect and do not weaken a test. A red that comes from a transform error is not a kill. `\|` stands for `|`.

| Row | Part | File | `old` | `new` | Killed by |
|---|---|---|---|---|---|
| 1 | 1142 | ST | `if (get().wardRoomActiveThread !== threadId) return; // he has left it: it is not read` | (none) | O-4, O-5, O-6, O-7 [opens another, closes] |
| 2 | 1142 | ST | `if (get().wardRoomActiveThread !== threadId) return; // he left it while it was read` | (none) | O-1 |
| 3 | 1142 | ST | `set({ wardRoomThreadReadFailed: false }); // the newest read is now this one, and it has not failed` | (none) | O-2, O-13 |
| 4 | 1142 | ST | `if (read === _wardRoomReadsAsked) set({ wardRoomThreadReadFailed: true });` | `set({ wardRoomThreadReadFailed: true });` | O-10 |
| 5 | 1142 | ST | the same line as row 4 | (none) | O-2, O-11, O-12, O-13 |
| 6 | 1142 | ST | `if (read < (_wardRoomReadsShown.get(threadId) ?? 0)) return;` | (none) | O-8, O-12 |
| 7 | 1142 | ST | the same line as row 6 | `if (read < Math.max(0, ..._wardRoomReadsShown.values())) return;` | O-11 |
| 8 | 1142 | ST | `if (flags.activeThread) void store.rereadWardRoomThread(flags.activeThread);` | `if (flags.activeThread) void store.selectWardRoomThread(flags.activeThread);` | O-7 [opens another, closes] |
| 9 | 1142 | ST | the same line as row 8 | (none) | O-7 [stays], O-13 |
| 10 | 1142 | WT | `if (!detail \|\| detail.thread?.id !== activeThread) {` | `if (!detail \|\| !detail.thread) {` | O-2, O-3, O-11, O-12 |
| 11 | 1142 | WT | `if (useStore.getState().wardRoomDmPending === pending) useStore.getState().setWardRoomDmPending(null);` | `useStore.getState().setWardRoomDmPending(null);` | O-6 |
| 12 | 1142 | WT | `void useStore.getState().rereadWardRoomThread(activeThread); // BF-1142 (#2034 F278): read again, not opened again` | `void useStore.getState().selectWardRoomThread(activeThread);` | O-4 |
| 13 | 1142 | WT | `void useStore.getState().rereadWardRoomThread(activeThread); // BF-1142: the copies, if he is still here` | `void useStore.getState().selectWardRoomThread(activeThread);` | O-6 |
| 14 | 1142 | WP | `void useStore.getState().rereadWardRoomThread(threadId); // BF-1142 (#2034 F278): read again, not opened again` | `void useStore.getState().selectWardRoomThread(threadId);` | O-5 |
| 15 | 1143 | RF | `return NO_ANSWER;` | `return null;` | P-1 [no answer], P-2, P-3, P-6, P-7 [his copy, her copy], P-11, N-1 [no answer], N-3, N-6, T-1 [no answer], T-3, T-5 |
| 16 | 1143 | RF | `if (ok) return null;` | `if (ok \|\| status >= 500) return null;` | P-1 [with words, without words], N-1 [an error], T-1 [an error], C6 |
| 17 | 1143 | RF | `if (draft.text \|\| draft.title) {` | `if (draft.title) {` | P-2, P-3, P-9 |
| 18 | 1143 | RF | the same line as row 17 | `if (draft.text) {` | T-3 |
| 19 | 1143 | RF | ``export const lineUnder = (current: string \| null, line: string): string => (current ? `${current}\n${line}` : line);`` | `export const lineUnder = (_current: string \| null, line: string): string => line;` | P-3, P-12 |
| 20 | 1143 | RF | `attachments: [...attachments, ...draft.attachments],` | `attachments: draft.attachments,` | P-8, P-11 |
| 21 | 1143 | RF | `const files = attachments.map((file) => file.filename \|\| file.attachment_id.slice(0, 12)).join(', ');` | `const files = '';` | P-9 |
| 22 | 1143 | UL | `role="status"` | (none) | P-1 |
| 23 | 1143 | UL | `maxHeight: 96,` | (none) | P-1 |
| 24 | 1143 | WT | `const owner = threadDraft(activeThread ?? '');` | `const owner = threadDraft('');` | P-4, P-5, P-6 |
| 25 | 1143 | WT | `editDraft(owner, current => ({ ...current, attachments: [] }));` | (none) | P-8, P-9, P-10, P-11 |
| 26 | 1143 | WT | `if (res.status >= 400 && res.status < 500) {` | `if (res.status === 401 \|\| res.status === 403) {` | P-8 [another refusal], P-9 |
| 27 | 1143 | WT | `if (lost !== null) {` | `if (lost === null) {` | P-7, P-12 |
| 28 | 1143 | WT | `} else if (attachments.length > 0) {` | `} else if (attachments.length > 1) {` | P-10, P-12 [without its files] |
| 29 | 1143 | WT | `const attachErrorHere = attachError?.threadId === activeThread ? attachError.text : null;` | `const attachErrorHere = attachError?.text ?? null;` | P-5 |
| 30 | 1143 | WT | `if (failed !== null) handBack(owner, { text }, failed);` | (none) | P-1, P-2, P-3, P-6, C3, C4, C5, C6 |
| 31 | 1143 | WP | `useEffect(() => { if (held) setReplying(true); }, [held]);` | (none) | N-3, N-4, N-6 |
| 32 | 1143 | WP | `else if (!useStore.getState().composerDrafts.get(owner)?.text) onDone();` | `else onDone();` | N-5 |
| 33 | 1143 | WP | `editDraft(owner, current => ({ ...current, text: '', error: null }));` | (none) | N-2 |
| 34 | 1143 | WL | `useEffect(() => { if (held) setComposing(true); }, [owner, held]);` | (none) | T-6, T-8 |
| 35 | 1143 | WL | `else if (!shown?.title && !shown?.text) setComposing(false);` | `else setComposing(false);` | T-7 |
| 36 | 1143 | WL | the same line as row 35 | (none) | T-2 |
| 37 | 1143 | WL | `editDraft(owner, current => ({ ...current, title: '', text: '', error: null }));` | (none) | T-3 |
| 38 | 1144 | WR | `const threePane = isWide && view === 'channels';` | `const threePane = isWide;` | L-1 |
| 39 | 1144 | WR | `const threadFills = Boolean(activeThread) && !threePane;` | `const threadFills = Boolean(activeThread) && !isWide;` | L-1 |
| 40 | 1144 | WR | the same line as row 39 | `const threadFills = Boolean(activeThread);` | L-3 |
| 41 | 1144 | WR | `useFocusReturnOnClose(threadFills, () => rootRef.current);` | (none) | L-1 |
| 42 | 1144 | WR | `<span style={tabStyle(view === 'dms')} onClick={() => { closeThread(); setView('dms'); }}>` | `<span style={tabStyle(view === 'dms')} onClick={() => setView('dms')}>` | L-4 |
| 43 | 1142 | ST | the same line as row 6 | `if (get().wardRoomThreadDetail?.thread?.id === threadId && read < (_wardRoomReadsShown.get(threadId) ?? 0)) return;` | O-12 |
| 44 | 1143 | WT | `editDraft(owner, current => ({ ...current, error: lineUnder(current.error, kept) }));` | `editDraft(owner, current => ({ ...current, error: kept }));` | P-12 [answered too] |
| 45 | 1143 | WT | `error: lineUnder(current.error, noFiles),` | `error: noFiles,` | P-12 [without its files] |
| 46 | 1143 | WL | the same line as row 34 | `useEffect(() => { if (held) setComposing(true); }, [held]);` | T-8 |
| 47 | 1143 | WT | `<KeptReplies threadId={activeThread} shown={flatPosts ?? flattenPosts(posts)} />` | (none) | N-7, N-8 |
| 48 | 1143 | WT | the same line as row 47 | `<KeptReplies threadId={activeThread} shown={posts} />` | N-9 |
| 49 | 1143 | WP | `.filter(({ postId }) => !shown.some(post => post.id === postId));` | `.filter(() => true);` | N-1, N-3, N-6, N-9 |
| 50 | 1143 | WP | `.filter(([owner, draft]) => owner.startsWith(prefix) && (draft.text \|\| draft.error))` | `.filter(([, draft]) => draft.text \|\| draft.error)` | N-4, N-7 |
| 51 | 1143 | WP | the same line as row 50 | `.filter(([owner, draft]) => owner.startsWith(prefix) && draft.error)` | N-8 |
| 52 | 1143 | WT | `const responseText = typeof data?.response === 'string' && data.response ? data.response : '(no response)';` | `const responseText = data?.response \|\| '(no response)';` | P-13 |

- Row 26 must also leave the `bf812` file green: its refusals are 401 and 403, and the mutant keeps both. No other row names a control that must stay green.
- The three branches of `postOutcome` that name a line are covered by rows 15 and 16 and by C3 to C5; the 401/403 body rule has no row of its own.
- The share error's 5 s timer is unchanged and has no row.

The campaign runs once, on the reviewed tree. Its baseline is TA-2, TB-1, TC-1 and `f266`: 17 + 39 + 4 + 14 = 74 runs. Record the base tree and the sha256 of ST, WT, WP, WL, WR, RF, UL, CF and PT.

## 7. Milestones

Two Builder delegations: M1 with M2, then M3 to M6. About 60 tool calls each are expected; stop and report at 150. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:
1. runs `git diff --stat 124c66de0 origin/main --` over the files of section 3, section 4's ported files and `ui/src/components/ui/overlay.ts`. Empty: build as written. Not empty: the block checker, and the Architect if a hunk is inside a function a block changes;
2. runs the minimal page of section 12;
3. measures the base counts below.

| Run | Files |
|---|---|
| A (1) | `ui/src/components/wardroom/__tests__/WardRoomThread.onScreen.bf1142` |
| B (1) | `ui/src/components/wardroom/__tests__/WardRoomSends.bf1143` |
| C (1) | `ui/src/components/wardroom/__tests__/WardRoomPanel.leaveThread.bf1144` |
| D (12) | in `ui/src/components/wardroom/__tests__/`: `WardRoomPosts.crewScope.f266`, `WardRoomThreadDetail.bf812`, `WardRoomReplies.safeText.ad1202`, `WardRoomPanel.lifecycle.ad1308s3a`, `WardRoomPanel.windowmode`; in `ui/src/__tests__/`: `WardRoomDmSync`, `WardRoomThreadDetail.attach`, `WardRoomThreadDetail.shareScreen`, `WardRoomThreadList.multiAgent`, `WardRoomPanel.test.tsx`, `WardRoomPostItem`, `safeMarkdown.surfaces.bf1140` |
| E (7) | `ui/src/components/ui/__tests__/closedSurfaces.ad1202`, `ui/src/components/__tests__/dockedPanels.ad1308s2b`, `ui/src/__tests__/useStore.test.ts`, `ui/src/__tests__/useStore.chatThreads`, `ui/src/navigation/__tests__/singleEntry.guard.ad1308`, `ui/src/utils/__tests__/crewScopeFetch.test.ts`, `ui/src/utils/__tests__/crewScopeFetch.refusal.f9` |
| F (3) | `ui/src/components/profile/__tests__/ProfileChatTab.openMicSend.bf1135`, `ui/src/components/profile/__tests__/ProfileChatTab.crewScope.f9`, `ui/src/__tests__/ProfileChatTabVoice` |

Each run is guarded: one worker, a 1,024 MB cap and about 290 s. D is the largest by file count and F by tests per file. `ConsultedEvidence.test.tsx`, `IntentSurface.bf812.test.tsx` and `BridgeFaults.test.tsx` are not run focused.

**Base counts**

| Run | Tests on the base | Source |
|---|---|---|
| D | 96: `f266` 14, `bf812` 10, `safeText` 2, `lifecycle` 6, `windowmode` 15, `WardRoomDmSync` 11, `attach` 6, `shareScreen` 6, `multiAgent` 4, `WardRoomPanel.test` 12, `WardRoomPostItem` 7, `surfaces` 3 | counted by reading |
| E | to be measured | |
| F | 80: 55, 15, 10 | the BF-1140 contract, section 7 |

**`not wrapped in act` lines on the base.** The BF-1140 contract measured 0 for `f266`, `bf812`, `WardRoomDmSync`, `attach`, `shareScreen` and `WardRoomPostItem` (its Run C) and 3 for `ProfileChatTabVoice`; its new files read 0. The others are not measured. Measure all three runs on a clean copy of the base with `--reporter=verbose`, and count stderr by its `stderr | <file>` headers. A log without console output proves nothing.

After each milestone a file's count must equal its base count. At risk are `WardRoomDmSync`, `attach`, `shareScreen`, `lifecycle` and `windowmode`: their doubles answer `{}` to a read, which emptied the view on the base and now leaves it mounted, so a late store write can reach it. `multiAgent` is at risk only of a failure, not of an act line. Where a count differs, run that file three times on each tree and report the counts. Silence nothing. The new files are expected to read 0; report what they read.

| Step | Do | Oracle |
|---|---|---|
| Base | the orchestrator: Runs D, E and F | all pass; D 96, F 80; act lines recorded |
| M1 | TA-1 to TA-4; Runs A and D | A: 17 run, 15 fail, and O-7 [stays] and O-9 pass. D: 96 pass, N4 with its new fixture among them |
| M2 | A-1 to A-3; Runs A, D and E | A 17, D 96, E as its base |
| Review 1, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only) on BF-1142; the orchestrator commits it | |
| M3 | TB-1 to TB-5; Runs B and D | B: 39 of 39 fail. D: 1 of 96 fails, C6 at its notice |
| M4 | B-1 to B-9; Runs A, B, D, E and F | A 17, B 39, D 96, E as its base, F 80. The repair of revision 6 on the build of revision 5: TB-1 first (39 run, 3 fail: N-7, N-8 and P-13), then B-6, B-7 and B-8 |
| Review 2, commit 2 | the same for BF-1143 | |
| M5 | TC-1; Run C | 4 run, 3 fail (L-1, L-2 and L-4), and L-3 passes |
| M6 | C-1; Runs A, B, C and D | A 17, B 39, C 4, D 96 |
| Review 3, commit 3 | the same for BF-1144 | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the probe | exit 0; section 12's counts; 52 rows killed; section 12's rows |
| M7 | the documents, after merging `origin/main`; commit 4 | the ledger check exits 0 |

While the host is shared, the Builder runs one guarded Vitest process at a time, and M1 to M6 need nothing else. `npx tsc -b` runs before commit 1 if the host allows it, and before the push in any case.

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit. If `npx tsc -b` rejects a type, report the message: the types were read, not compiled.

**If the batch swells:** at a review brake BF-1144 leaves first. If BF-1143 is not READY after its third round, it leaves with its tests, and the other two go on under section 0's table.

## 8. What does not change

- The vessel, its routes and their gates.
- BF-812: which answers are rerouted to the thread, and which are not.
- The history a DM sends, the order of the two copies, and the text `(no response)`.
- How a post, a thread's first post or an endorsement is drawn. Endorsements still send no token.
- The channel list, the thread list's read and its 30 s cache, the DM list and its 15 s refresh.
- The three-pane layout, its 680 px threshold, the window's modes and sizes, and the text of the panel's header.
- What the 1:1 chat's line says, and when. Two of its texts only move to `crewScopeFetch.ts`.

## 9. Follow-ups (not here)

- A thread list that answers late replaces the list of the channel he moved to, and a late DM list switches the view back to the DM (ST:2662-2666, 2689-2693, 2736-2738; P3).
- A failed read of a channel's threads reads "No threads yet", or shows the previous channel's list (ST:2661-2672, WL:48; P3; F321 is the same class for DMs).
- After a DM, the Channels tab lists the DM's threads and marks no channel (ST:2710, WR:417; P4).
- One pending mark for all DMs (section 2, Limits; P4).
- An answer with no text, or one that is not text, is posted to the thread as `(no response)` in the crew member's name (WT:175; P4).
- A read's answer is not checked against the thread that was asked for, nor its posts for being a list. Another id would leave "Loading the thread…" on screen, and posts that are not a list could break the view. Injected-only: the vessel selects the thread by the id it was asked for and always builds the posts as a list (`routers/wardroom.py:296-314`, `ward_room/threads.py:788-848`). The place to repair it is `rereadWardRoomThread` (A-1), by taking such an answer as a failed read (P3; finding 12 of contract review round 1).
- The tests' network double gives a request that is not listed the answer a case planned for it, a 200 or a hold too, instead of its 404. The case still fails, because the request is kept in `unexpected`. Injected-only: it needs a case that plans an unlisted key, and all 41 `.plan(` calls of section 4 use listed ones (READ, POST, CHAT and NEW_THREAD of the ship's channel). The place to repair it is `answer` in TA-1 (P4; finding 17 of contract review round 2).
- F277's endorsement token, F321, F332, F371, F372 and F373 stay as filed.

All are by reading.

## 10. Review brief

Verify these properties, and class each finding as ordinary reach or injected-only.

**BF-1142**

1. In the app, only the click in WL reaches `selectWardRoomThread`. No other path sets a thread as the open one.
2. A read's answer is written only while its thread is the open one, and not when a newer answer of that thread was already shown, whatever thread was on screen in between.
3. The composer posts to the thread that is drawn above it.
4. A failed read of a thread that is on screen changes nothing he sees.
5. An ended DM clears the pending mark only when the mark is its own.

**BF-1143**

1. For each of the three composers, every outcome but a 2xx leaves his words on screen when their thread or channel is: in their own composer, or on its line. This holds for a reply whose post is no longer among the posts shown, and such a reply has one box, not two.
2. No path posts his message to the thread twice, or sends it to the chat twice, whatever the shape of the chat's answer. The one-press rule does not depend on a render.
3. A 4xx or a policy refusal of the chat leads to no post. The assertions and fixtures of the `bf812` file do not change: against the base only the two comment lines of TA-4 differ, and they came with BF-1142 (acceptance 3).
4. An answer the chat gave is either in the thread's copies or on the line, until he sends again from that composer. No later outcome takes it down.
5. A draft, a staged file, an upload error and a line show only in the thread, post or channel they belong to.
6. PT behaves as before: the same texts, at the same places.

**BF-1144**

1. In each of docked, floating and maximized, in Channels and in a DM, an open thread has a way out.
2. The DM Log tab shows the log whatever was open.
3. When the focused control goes with the thread, as Back does when it is pressed, the focus goes to the shown panel. Focus that is elsewhere is left alone.

For all three: the comments and section 2's Limits say what the code does.

## 11. Tracking

- **Build notes:** append to this prompt.
- **DECISIONS.md:** DC-1 with BF-1142, DC-2 with BF-1143, DC-3 with BF-1144, each with the build's date. Leave out the entry of a part that is dropped. If BF-1143 is dropped and BF-1144 stays, DC-3b takes the place of DC-3.

**DC-1** (M7)

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1142 -- the Ward Room shows the thread he opened (2026-12-26, #2034 F278)
- **The rule.** Only a click opens a Ward Room thread. A reply that was accepted, a DM that ended and a crew post read the open thread again, and only while it is still the open one.
- **What is drawn is what is open.** The view draws a thread only when it is the open one. While it is read, or when it cannot be read, the view says so and has no composer, so a reply cannot go to a thread he does not see.
- **Rejected.** A flag on the action that opens; aborting the older read, which still needs the check.
>>>>>>> REPLACE
```

**DC-2** (M7, after DC-1)

```
<<<<<<< SEARCH
- **Rejected.** A flag on the action that opens; aborting the older read, which still needs the check.
=======
- **Rejected.** A flag on the action that opens; aborting the older read, which still needs the check.

### BF-1143 -- the Ward Room keeps what he types until the vessel takes it (2026-12-26, #2034 F279, F277)
- **The rule.** A composer empties when he sends. What the vessel does not take goes back to that composer if it holds no words; otherwise the line there repeats it.
- **Not as in the chat.** BF-1137 does not put a message back when there was no answer, because his row stays in the chat. The Ward Room has no such row, so the words go back, and the thread is read again so that he can see whether they arrived.
- **An answered DM is never sent twice.** When the thread does not take the copies, the line carries his words and the answer, under any line that is already there.
- **One draft per place.** A thread, the reply box of a post and the new-thread form of a channel each have a draft in the store. A reply whose post is no longer among the posts shown keeps its box above them, because the vessel sends only a thread's newest posts.
- **Rejected.** A second store map; a mark for a send in flight; posting her answer without his question.
>>>>>>> REPLACE
```

**DC-3** (M7, after DC-2)

```
<<<<<<< SEARCH
- **Rejected.** A second store map; a mark for a send in flight; posting her answer without his question.
=======
- **Rejected.** A second store map; a mark for a send in flight; posting her answer without his question.

### BF-1144 -- a thread that fills the Ward Room has a way out (2026-12-26, #2034)
- **The rule.** Back shows in every layout but the three panes, a wide DM included. When the focused control goes with the thread, the focus goes to the panel. The DM Log tab closes the open thread; its draft stays.
>>>>>>> REPLACE
```

**DC-3b** (M7, after DC-1; only if BF-1143 is dropped and BF-1144 stays, in place of DC-3)

```
<<<<<<< SEARCH
- **Rejected.** A flag on the action that opens; aborting the older read, which still needs the check.
=======
- **Rejected.** A flag on the action that opens; aborting the older read, which still needs the check.

### BF-1144 -- a thread that fills the Ward Room has a way out (2026-12-26, #2034)
- **The rule.** Back shows in every layout but the three panes, a wide DM included. When the focused control goes with the thread, the focus goes to the panel. The DM Log tab closes the open thread, and a reply half-typed there is lost.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers.
  - Heading: `**BF-1142, BF-1143 and BF-1144 (<date>), #2034 -- the Ward Room shows the thread he chose and keeps what he types there.**` It must not hold the word `open` in its first 120 characters.
  - Reach: ordinary for all three; a message posted twice needs a connection lost between the two copies.
  - Remaining: the rows of section 9, with two of them named as injected-only: the unchecked answer of a read, and the planned answer of the tests' network double to a request it does not list.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request, one gate, anchored on #2034. Title: `HXI: the Ward Room shows the thread he opened and keeps what he types there`. This full title has 75 characters; the short one of section 0, used whenever BF-1143 leaves, has 45. Neither holds an `AD-` or `BF-` number, a `#` number or a word that closes an issue. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1142: background reads and late answers never move the Ward Room, and a reply goes to the thread on screen (#2034)`
  2. `BF-1143: a Ward Room reply or new thread the vessel did not take keeps his words and says so (#2034)`
  3. `BF-1144: he can leave a DM thread in the wide Ward Room window, and the DM Log tab shows the log (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - A slow answer no longer pulls him back to a thread he left.
  - A thread that cannot be read says so and has no reply box.
  - A reply or new thread that does not go through stays in its box, with a line that says why.
  - A crew answer that the thread did not keep is shown on that line.
  - Each thread keeps its own half-typed reply.
  - A DM thread has a Back button in the wide window, and DM Log shows the log.
- `npx tsc -b`, and the whole UI suite on the candidate. Against the base (596 files, 7,270 passed, 1 skipped, BF-1140's final files): **599 files, 7,330 passed, 1 skipped**, if main adds none.

**The minimal page, before M1.** BF-1144 turns Back into a button that disappears while it has focus. jsdom's focus after a removal is not proof of a browser's. Save this as a lab file, open it in Chromium, click Back with the mouse, press Escape, and read `window.read()`; once as it is and once with `?restore=1`.

```html
<!doctype html>
<div id="root" tabindex="-1"><button id="back">Back</button><p>the list</p></div>
<script>
  const root = document.getElementById('root');
  const restore = new URLSearchParams(location.search).get('restore') === '1';
  let escapes = 0;
  root.addEventListener('keydown', (event) => { if (event.key === 'Escape') escapes += 1; });
  document.getElementById('back').addEventListener('click', (event) => {
    event.currentTarget.remove();
    if (restore && document.activeElement === document.body) root.focus();
  });
  window.read = () => ({ active: document.activeElement.id || document.activeElement.tagName, escapes });
</script>
```

| Result | Meaning |
|---|---|
| without restore `BODY`, 0; with restore `root`, 1 | the rule is needed and works |
| without restore `root`, 1 | the browser does it alone; the rule is harmless and stays |
| with restore, anything but `root`, 1 | BF-1144's rule 2 is wrong. Stop and ask the Architect before M5; BF-1142 and BF-1143 go on |

**Orchestrator, in Chromium, before the pull request.** The lab tree made equal to the candidate and proved by hash. **The probe is reviewed, then run against the base first,** then on the candidate. Reuse the BF-1140 probe: its API stubs, the route on the browser context, the held request, `treeIdentity`, the guarded `localStorage` reads and the hygiene check. The tree identity takes the digests of ST, WT, WP, WL, WR, RF, UL, CF and PT. A failed or aborted request that a row makes on purpose is listed in that row, and any other browser error fails it.

Its fixtures add a second thread, a DM channel with one thread, and stubs for `GET /api/wardroom/dms`, the chat post, the two thread posts and thread creation, each of which can be held, failed or aborted. All rows run at 1280 x 800, in the full app. The mode is set by the panel's own buttons.

| Row | Do | Candidate must show | Base must show |
|---|---|---|---|
| V-1 | floating at its default size, a DM thread open | one button "Back to the thread list", at least 24 x 24 px, and the element at its centre is the button or inside it; a click shows the DM's list; Escape then closes the Ward Room | no such button and no tabs |
| V-2 | floating at its default size, Channels, a thread open, press DM Log | the log's entry, and no reply box | the thread's reply box |
| V-3 | maximized: hold the read of A, open A, open B, wait until B's words are visible, release A | B's words, not A's | A's words |
| V-4 | maximized: hold the post on A, send, open B, type a word, answer 503 | B with its word and no line; back on A, the sent words in the box and the line | the view back on A, the words gone |
| V-5 | docked: with a word in the box, abort a post of 600 letters without a space | the line at most 97 px high, `scrollWidth` at most `clientWidth` + 1, `scrollHeight` above `clientHeight`; the reply box and Send inside the panel and the window | no line |
| V-6 | maximized: open A, then B whose read answers 500; type and press Enter if there is a reply box | the line that it could not be read, no reply box, no post | A's words, and a post to B |
| V-7 (control) | maximized: an ordinary reply that is accepted | an empty box, no line, the thread read again | the same |

In V-5 the word is typed after the send and before the abort, so that the line repeats the 600 letters.

**Premises first,** each checked before the row is judged:
- V-1, V-2: the panel is 720 px wide, and the thread's words are visible.
- V-3, V-4, V-5: the request is held, and the stub reports it, before the next step.
- V-3: B's words are visible before A is released, on the base too. Without that, A's answer can come first and the row shows nothing.
- V-6: A's words are visible before B is opened, and the 500 was delivered.

What an outcome means:
- **A premise fails:** the row says nothing about the product. Investigate the fixture, then run the row again.
- **V-3 or V-6 on the base does not show the defect:** the premise of BF-1142 is wrong in the browser. Stop and bring it to the Architect.
- **V-3, V-4 or V-6 fails on the candidate:** his words can go to the wrong thread. Stop; nothing ships.
- **V-1, Back is covered or too small, or Escape does nothing:** BF-1144 is not ready. The other two can go on.
- **V-5, an overflow or a hidden reply box:** a layout defect. Bring it to the Architect.
- **V-7 fails on the candidate and passes on the base:** a regression. Stop.

**The Captain**

1. Send a DM in the Ward Room and open another thread while she thinks: you stay there, and her answer is in the first thread when you go back.
2. Lock a thread and reply in it: your words stay in the box, with a line that says the server refused.
3. Type half a reply, open another thread, come back: the half reply is there.
4. In the default window, open a DM thread: a Back arrow is at the top left.
5. With a thread open in a wide window, press DM Log: you see the log.

These checks are not measured in a browser. The probe does not exercise a real vessel, a real crew answer or the desktop window.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the tree before its change and on the candidate.
2. All 52 mutation rows are killed. If a part left, section 0's numbers stand here and in 4 and 5.
3. The `bf812` file differs from the base's only in the two comment lines of TA-4 (`git diff --numstat` against the base reads 2 and 2). Every other line is byte-equal, and the file passes.
4. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
5. The minimal page gives one of its first two results, and the probe's seven rows pass with their premises, after a base run that shows the defects.
6. No file changes but those of sections 3, 4 and 11.
7. Every departure from a block is in the Build notes with its reason.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** BF-1137 and BF-1138 set the line, its place in the draft and the rule for words that come back; BF-1143 uses them and differs once, on purpose (section 2, rule 4). BF-1109 set the 4xx texts and "a refused post does not reselect its thread"; BF-1142 makes that true of every post. BF-812 stays. AD-613 coalesces the refresh; the 300 ms stay. AD-837a made the three panes, and Back was hidden by width instead of by layout. `useFocusReturnOnClose` (AD-1308 S3a) already covers focus that fell to the page's body when an inner layer went.

**External**

| Idea | Decision |
|---|---|
| A draft for each channel and each thread, deleted when its message is sent ([Stream chat](https://getstream.io/chat/docs/sdk/react/features/messaging/drafts/)) | adopted, but for the deletion: a sent draft stays as an empty record until the page is reloaded. That page does not say what a failed send does |
| A local outbox with retry and discard ([OpenClaw](https://docs.openclaw.ai/web/control-ui/offline-and-reconnect)) | considered, deferred: the box and the line already keep the words, and he decides whether to send again |
| Dropping the answer of a request that is no longer wanted ([an article on request races in React](https://maxrozen.com/race-conditions-fetching-data-react-with-useeffect)) | adopted, as a check in the store against the open thread |

`docs/research/reference-projects.md` was searched for Ward Room and unsent-message topics and lists none. A review of its overdue rows (judged on 2026-12-26) is considered, deferred.

**Blind spots**

- A post that got no answer may have arrived. The vessel has no key by which a second send could be recognised, so only his reading of the thread prevents a double.
- A failure that comes while he is in another thread shows nothing there. He sees it when he returns.
- How often Ward Room reads fail or come late on the live vessel is not measured.

## 15. Verified Against Codebase (2026-12-26, tree `124c66de0`)

| Claim | Where |
|---|---|
| opening and reading are one action, and the answer is written unchecked | ST:2674-2683 |
| the refresh after a crew post opens the thread | ST:1141-1157, 4241-4251 |
| the calls after a reply, a DM and a nested reply | WT:129, 192; WP:38 |
| the view draws the stored thread and posts to the open id | WT:86-89, 111 |
| the box is cleared first; a 5xx is taken for success; a rejection is swallowed | WT:107, 122, 128; `wardRoomRefusal.ts:12-15` |
| the two copies are not checked, and the catch posts again | WT:178-187 |
| a post to a locked thread answers 400; no Ward Room answers 503 | `src/probos/ward_room/messages.py:186`; `src/probos/routers/wardroom.py:334, 362-363` |
| a thread's read holds its newest 100 posts, and a post whose parent is not among them becomes a root; the route passes no other limit | `src/probos/ward_room/threads.py:788, 819-846`; `src/probos/routers/wardroom.py:300` |
| a reply's parent is stored and not checked, so a reply to a post that is not shown is taken | `src/probos/ward_room/messages.py:178-198, 243-251`; `src/probos/routers/wardroom.py:355-360` |
| a post's body must be a string | `src/probos/api_models.py:233-237` |
| thread creation answers 400 or 503 | `src/probos/routers/wardroom.py:277-293` |
| a channel's list holds up to 50 unarchived threads, pinned first, then by most recent activity; an hourly loop archives a DM thread made more than 24 hours ago; pruning deletes old threads that are not pinned, but by default not the Captain's | ST:2662, 2689; `src/probos/routers/wardroom.py:269-274`; `src/probos/ward_room/threads.py:246-275, 905-928, 955, 970-974, 1047-1050`; `src/probos/startup/communication.py:596-600` |
| a thread's read carries its id | `src/probos/routers/wardroom.py:296-314, 127-139` |
| the form ignores its answer and sends no token | WL:18-36 |
| the draft type, its store and its only move | ST:586-591, 1961-1972, 2428-2435 |
| BF-1137's texts | PT:480-488 |
| Back, the tabs, the title and the order of the body | WR:303-313, 355-367, 370, 406, 426 |
| the default window and the wide threshold | ST:1168; WR:205 |
| the button's name and its 24 px minimum | `ui/src/components/ui/IconButton.tsx:8-14`; `ui/src/components/ui/Button.tsx:66-85` |
| Escape is heard on the panel's root only; the focus rule used here acts only when the layer goes, the focus is on the body, and the target is connected and not inert | `ui/src/components/ui/overlay.ts:127-132, 145-164`; WR:281-285 |
| a frame needs a generation and a rising sequence | ST:3349-3396; `WardRoomPanel.test.tsx:5-26` |
| type checks are strict, and unused names are allowed | `ui/tsconfig.json:14-16` |
| one pending mark for all DMs. `isThinking`, which is read from it, alone sets Send's `disabled` attribute (Grep `disabled=` in WT: 468, the share button, and 516); the handler, which Enter calls too, returns on it and also on an empty text | ST:756, 2711; WT:96, 106, 504, 516 |
| Cancel closes the form and leaves its words | WL:130 |
| the one-column layout and the three panes draw different bodies, so a change between them mounts anew what the new one shows. The DM Log's body holds no list and no thread: going there unmounts them, and going back to Channels mounts the list and its form anew; a thread that C-1 closed is mounted when he opens it again. Neither the mode's setter, the tab's nor the one that closes a thread changes the channel | WR:370-432; ST:2684, 2710, 2713-2716 |
| a snapshot asks for the active game; a crew post asks for the list, the unread counts and the DMs | ST:3526, 3214; ST:1152-1155, 2689, 2703, 2742 |
| the `bf812` file refuses with 401 and 403 | `WardRoomThreadDetail.bf812.test.tsx:122, 142, 154, 225` |

### Absence Verified

- **No other caller of `selectWardRoomThread` in the app.** RUN: Grep `selectWardRoomThread` over `ui/src`. FOUND: ST:988, 1152 and 2674, WL:10, WT:129 and 192, WP:38, and one test file. HOLDS.
- **No test file replaces `crewScopeFetch` or `wardRoomRefusal`.** RUN: Grep `vi\.mock\([^)]*(crewScopeFetch|store/useStore|wardRoomRefusal)` over `ui/src`. FOUND: ten files, all replacing `useStore`; the only one that mounts a changed component is `WardRoomThreadList.multiAgent`. HOLDS.
- **No code removes a draft's record.** RUN: Grep `composerDrafts?\.(delete|clear)|drafts\.(delete|clear)` over `ui/src`. FOUND: none; the writes are ST:1969, 2433 and 2434, all `set`. HOLDS.
- **Nothing brings an archived Ward Room thread back.** RUN: Grep `UPDATE threads|INSERT INTO threads` over `src/probos`. FOUND: `ward_room/messages.py:256` (the reply count and the last activity), `ward_room/threads.py:580` (a new thread), 761 (only the four fields of line 753, `archived` not among them) and 921 (sets `archived = 1`). HOLDS.
- **The name of revision 6 is free.** RUN: `grep -rnE "KeptReplies" ui/src ui/e2e` on the build of revision 5. FOUND: none. HOLDS.
- **The names of revision 1 are free.** RUN: `grep -rnE "_wardRoomReads|lineUnder" ui/src ui/e2e`. FOUND: none. HOLDS.
- **The new names are free.** RUN: Grep `UnsentLine|handBack|postOutcome|rereadWardRoomThread|wardRoomThreadReadFailed|threadDraft|replyDraft|newThreadDraft|wardRoomNetwork` over `ui/src` and `ui/e2e`. FOUND: none. HOLDS.
- **No Ward Room file, store file or fetch helper is read as source text by a test.** RUN: Grep `(ProfileChatTab|useStore|WardRoom\w*|wardRoomRefusal|crewScopeFetch)\.tsx?\?raw` over `ui/src`. FOUND: seven files, all reading `ProfileChatTab.tsx`. HOLDS. That none of them pins the import line or the two moved texts is by a second search of `ui/src/components/profile/__tests__` for `crewScopeFetch'|NO_ANSWER|errorAnswerLine`, which found only `openMicSend.bf1135`, with its own constant.
- **No unmerged work on these files.** RUN: `git log --all --not HEAD --since=2026-12-18` over `components/wardroom`, ST, PT and CF. FOUND: none. HOLDS for local and fetched refs.

## Build notes

Built on 2026-12-26, with the checks running into 2026-12-27 (clock times below are UTC, written with `Z`), from the branch `fix/bf-1142-the-ward-room-shows-the-thread-he-opened-and-keeps-what-he-types-there-20261226` in the work tree `D:\ProbOS-worktrees\speech-hxi-f151`, cut from `origin/main` `9f55e4e0a` (the merge of #2283, the batch of BF-1140, AD-1202's safe rich content slice and BF-1141). Three changes in one contract, for #2034 (rows F278, F279, F277 and the swallowed Ward Room reply): **BF-1142**: the Ward Room shows the thread he chose; **BF-1143**: it keeps what he types until the vessel takes it; **BF-1144**: a thread that fills the Ward Room has a way out. UI and documents only; no new AD number. Counts are the contract's sections 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1142-the-ward-room-shows-the-thread-he-opened-and-keeps-what-he-types-there.md`: drafted by `claude-architect` (Opus 5.6) and revised nine times; the pull request holds revision 9 (137,703 bytes, 2,763 lines). Its review and its revisions are in Review. The three DECISIONS entries (DC-1, DC-2, DC-3) are the contract's own; the orchestrator pastes them.
- **BF-1142: the thread on screen is the thread he chose.** Opening a thread and reading it again are two actions: `selectWardRoomThread` opens a thread (its one caller in the app is the click on a row in the thread list), and `rereadWardRoomThread` reads the open thread again and opens nothing. The callers that used to reopen a thread (an accepted channel reply, an ended DM, an accepted nested reply and the debounced refresh after a crew post) now call the re-read. An answer counts only while its thread is open, both when the read starts and when its answer comes. Two reads of one thread: an answer older than one already shown of that thread is not shown, also when he has read another thread since; only the newest read says that it failed, and a read that starts, a background one too, takes that line down. The view draws a thread only when it is the open one; otherwise it says "Loading the thread..." or "This thread could not be read. Open it again to retry.", with no composer, so a reply goes to the thread drawn above it. A failed re-read leaves the thread that is on screen. An ended DM clears only its own pending mark.
- **BF-1143: his words stay until the vessel takes them.** One outcome for a send: a 2xx answer means the vessel took it; a 4xx, any other status and no answer do not, and the lines are BF-1109's for a 4xx and BF-1137's for the rest. The box empties at once, so a second press sends nothing. What was not taken goes back to its own composer when that is empty (words, title and files); otherwise a line next to the composer repeats the words and names the files, and what he typed since is left alone; a new line goes under one that is already there. No answer also gives the words back. A reply then asks for a re-read of its thread, which happens only while that thread is still the open one; a new thread's form refreshes the thread list of the channel then selected, which is not always the channel where he sent. Drafts live in the store (`composerDrafts`): one per thread, one per post's reply box, one per channel's new-thread form. A box that holds words is open when he comes back to its thread or its channel. `KeptReplies` (in `WardRoomPostItem.tsx`) keeps the box and the line of a reply whose post is no longer among the posts shown, above the posts, and the reply still goes to that post. An answered DM is never sent twice: when a copy is not taken, the line carries his words and the answer, his words do not go back, and an answer that is not text is written as `(no response)`. BF-812 stands: a 4xx or a policy refusal of the chat is not rerouted, and the words and files go back. The fallback post carries no files, and the line says so. The new component `UnsentLine.tsx` is the line: `role="status"`, it wraps, keeps its line breaks and scrolls in a box at most 96 px high. The crew answer that the thread did not take is shown on that line. Two texts of the 1:1 chat move to `crewScopeFetch.ts`, and the chat's line says what it said before.
- **BF-1144: a way out of a DM thread.** Back shows whenever a thread fills the body (every layout but the three panes), as a button with a name. When the thread stops filling the body and the focused control went with it, focus goes to the panel, as Back does when he presses it, so Escape still closes the Ward Room; the panel takes it only while it is shown, and focus that is elsewhere is left alone. The DM Log tab closes the open thread and shows the log; the draft stays with the thread.
- **Limits of the contract's section 2, quoted in short.** Drafts and lines live in the page; a reload loses them. Until a reload the page keeps one record for each composer he used, also when it is empty, and one number for each thread it showed. Starting a send takes down the line of that composer. There is one "thinking" mark: after he sends in a second DM, the first one's Send button works again while its answer is pending. "May not have arrived" is literal: if he sends the words again and the first post did arrive, the thread holds them twice. The vessel sends the newest 100 posts of a thread; when a reply's post is no longer among them, its box moves above the posts, a box he was typing in loses the focus, and it cannot name the post's author. The vessel lists up to 50 unarchived threads of a channel, pinned ones first, then by most recent activity; while a thread is neither open nor in the list, its draft is out of sight and it may not come back to the list. A share-screen error fades after 5 s and can show in another thread until then. A closed reply box or form that holds words stays closed only while it stays mounted and he does not open it himself; it opens again when he comes back to its thread or channel, and when the panel mounts it anew.
- **The files.** Production (9): `ui/src/store/useStore.ts`; in `ui/src/components/wardroom/`: `WardRoomThreadDetail.tsx`, `WardRoomPostItem.tsx` (BF-1143 adds `KeptReplies`), `WardRoomThreadList.tsx`, `WardRoomPanel.tsx`, `wardRoomRefusal.ts` and `UnsentLine.tsx` (new); `ui/src/utils/crewScopeFetch.ts`; `ui/src/components/profile/ProfileChatTab.tsx`. Tests: 3 new files, `WardRoomThread.onScreen.bf1142.test.tsx` (17 runs), `WardRoomSends.bf1143.test.tsx` (39) and `WardRoomPanel.leaveThread.bf1144.test.tsx` (4); a new test double `wardRoomNetwork.ts`; 4 test files with a changed fixture (`WardRoomPosts.crewScope.f266.test.tsx`, `WardRoomThreadDetail.attach.test.tsx`, `WardRoomThreadDetail.shareScreen.test.tsx`, `WardRoomThreadList.multiAgent.test.tsx`); `WardRoomThreadDetail.bf812.test.tsx` changes in its two comment lines only. UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/dist` or `ui/e2e/` changes.
- **Commits** on the branch (the base is `9f55e4e0a`; the tree of HEAD `150761a75` is `363b8cc5058a86f509a819a727036025052f6d41` and its `ui` tree `55eb601feb4f5523ee7518c022099b1bcccee4a6`): the contract at revision 3 `432f4983a` (1 file, +2,583); the contract at revision 5 `71ab8f29b` (+70 -29); commit 1, BF-1142 code, `b532666f6` (7 files, +521 -17); the contract at revisions 6 to 9 `6db2dd63d` (+170 -31); commit 2, BF-1143 code, `816cadd8c` (13 files, +809 -126); commit 3, BF-1144 code, `150761a75` (2 files, +96 -7). The documents commit and the merge of `origin/main` follow them.
- **Tests.** **60 new test runs** in three new files (A 17, B 39, C 4) and **2 ported cases** (`f266` C6, which pinned the defect, became TB-2; `f266` N4, which expected a re-read of a thread that was not open, became TA-3), 4 files with a changed fixture, none retired.
- **The files equal the Architect's emitted files by sha256.** Each Builder (a fresh `general-purpose` on `claude-sonnet-5.5`, explicit; the work split by milestone: M1 and M2 for BF-1142, M3 and M4 for BF-1143, M5 and M6 for BF-1144, then a repair Builder after round 1 of each code review) matched the Architect's emitted file by sha256.
- Not changed, as the contract's section 8 lists: the vessel, its routes and their gates; BF-812's rule for which answers are rerouted; the history a DM sends, the order of its two copies and the text `(no response)`; how a post, a thread's first post or an endorsement is drawn (endorsements still send no token); the channel list, the thread list's read and its 30 s cache, the DM list and its 15 s refresh; the three-pane layout, its 680 px threshold and the window's modes; the text of the panel's header; and what the 1:1 chat's line says, and when.

### Red first and the focused sets

The Vitest runs of the record went through the guarded wrapper (single-worker). Run definitions: **A** = `WardRoomThread.onScreen.bf1142.test.tsx` (17), **B** = `WardRoomSends.bf1143.test.tsx` (39), **C** = `WardRoomPanel.leaveThread.bf1144.test.tsx` (4), **D** = 12 Ward Room and `safeMarkdown.surfaces` files (96 tests), **E** = 7 store, docked-panel and `crewScopeFetch` files (89 tests), **F** = 3 `ProfileChatTab` files (80 tests). A, B and C are new files and have no base count. **The base** (a clean copy of `origin/main`): D 96 passed, E 89, F 80.

| Step | Result |
|---|---|
| M1 and M2 (BF-1142; Run A on the base's code; 801 s) | **16 run, 14 failed**, each at the fact it asserts except O-11 and O-12, which stop at the new line; O-7's "he stays" run and O-9 passed (they are guards). After M2, 16 passed |
| Repair after BF-1142 code review round 1 (371 s) | A 17 (the new case O-13) |
| M3 and M4 (BF-1143), tests on the base's code | **Run B 35 run, 35 failed**; Run D 96 run, **1 failed** (the existing case C6, at its notice, which pinned the defect and became TB-2) |
| After M4 | A 17, B 35, D 96, E 89, F 80 passed; `tsc -b` exit 0 (23.4 s, 1,423 MB) |
| Repair after BF-1143 code review round 1 (182 s; revision 6) | Run B on the new tests alone: **39 run, 3 failed** (N-7, N-8, P-13); N-9 passed (a guard against a second box under a nested post). With the production edits: A 17, B 39, D 96 passed |
| M5 and M6 (BF-1144), TC-1 on the base's code | **4 run, 3 failed** (L-1, L-2 and L-4, each at the fact); L-3 is a guard and passed. With C-1: A 17, B 39, C 4, D 96 passed |
| Repair after BF-1144 code review round 1 (one assertion in L-2; revision 9) | Run C 4 of 4 passed |

**My consolidated check on the frozen tree** (HEAD `150761a75`, the work tree clean; 2026-12-27 02:14Z to 02:16Z, one Vitest at a time beside the other lane's gate): A 17, B 39, C 4, D 96, E 89, F 80 passed. **`not wrapped in act` lines**, by the verbose reporter, per file: the three new files (A, B, C) 0; in D (12 files) 0 in each file (the stderr also holds one "suspended inside an act scope" line, from `WardRoomPanel.lifecycle.ad1308s3a.test.tsx`); in E (7 files) 1, in `dockedPanels.ad1308s2b.test.tsx`, and 0 in each of the other six; in F (3 files) 3, in `ProfileChatTabVoice.test.tsx`, and 0 in each of the other two. On a clean copy of the base the same runs (D 96 passed, E 89, F 80) read the same count in each of the 22 files, and the stderr sizes of the three runs equal the candidate's (751, 541 and 1,526 bytes).

**`tsc -b` on the frozen tree:** exit 0, 22.4 s, peak 1,406 MB (2026-12-27 02:40Z, milestone `bf1142-m6`); it also read exit 0 at M4 (above).

**A minimal page for BF-1144's focus rule** (the contract's section 12, Chromium 148.0.7778.96): without the focus restore, the active element after the click on Back is `BODY` and Escape reaches no handler (0 escapes); with the restore it is the panel root and Escape reaches it (1). On that page the rule of BF-1144 is needed and works.

### Campaign of record

The mutation campaign has **52 rows** (the contract's section 6) and a baseline of the four test files, **74 runs** (17 + 39 + 4 + the 14 cases of the `f266` file). It ran at revision 6, in one run of the baseline and rows 1 to 52, in a copy of the tree detached at commit 1 plus the 18 emitted files, through the guarded wrapper beside the other lane's gate, from 01:41Z to 02:00Z on 2026-12-27 (1,176 s, peak tree 464 MB, no refusal waits): the baseline passed **74 of 74**, each of the 52 rows was killed by every case its cell names, and there were 0 restore failures. After revision 9's one-assertion change to the BF-1144 test file (L-2), the baseline and rows 38 to 42 ran again (02:11Z): the baseline passed 74 of 74, each of the five rows was killed as named, 0 restore failures. The results are in `camp-bf1142-r6.json` and `camp-bf1142-r9-tc1.json`.

| Run | Part | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|---|
| BASE (chunk 1, rows 1 to 52) | none | none (baseline: the four test files of the campaign) | none | 74 passed (74) | none |
| BASE (chunk 2, rows 38, 39, 40, 41, 42 after the later change of the tests) | none | none (baseline: the four test files of the campaign) | none | 74 passed (74) | none |
| 1 | BF-1142 | `ui/src/store/useStore.ts` | O-4, O-5, O-6, O-7 [opens another, closes] | 5 failed, 12 passed (17) | **O-4**, **O-5**, **O-6**, **O-7** |
| 2 | BF-1142 | `ui/src/store/useStore.ts` | O-1 | 1 failed, 16 passed (17) | **O-1** |
| 3 | BF-1142 | `ui/src/store/useStore.ts` | O-2, O-13 | 4 failed, 13 passed (17) | **O-13**, **O-2** |
| 4 | BF-1142 | `ui/src/store/useStore.ts` | O-10 | 1 failed, 16 passed (17) | **O-10** |
| 5 | BF-1142 | `ui/src/store/useStore.ts` | O-2, O-11, O-12, O-13 | 6 failed, 11 passed (17) | **O-11**, **O-12**, **O-13**, **O-2** |
| 6 | BF-1142 | `ui/src/store/useStore.ts` | O-8, O-12 | 2 failed, 15 passed (17) | **O-12**, **O-8** |
| 7 | BF-1142 | `ui/src/store/useStore.ts` | O-11 | 1 failed, 16 passed (17) | **O-11** |
| 8 | BF-1142 | `ui/src/store/useStore.ts` | O-7 [opens another, closes] | 2 failed, 15 passed (17) | **O-7** |
| 9 | BF-1142 | `ui/src/store/useStore.ts` | O-7 [stays], O-13 | 2 failed, 15 passed (17) | **O-13**, **O-7** |
| 10 | BF-1142 | `ui/src/components/wardroom/WardRoomThreadDetail.tsx` | O-2, O-3, O-11, O-12 | 6 failed, 11 passed (17) | **O-11**, **O-12**, **O-2**, **O-3** |
| 11 | BF-1142 | `ui/src/components/wardroom/WardRoomThreadDetail.tsx` | O-6 | 1 failed, 16 passed (17) | **O-6** |
| 12 | BF-1142 | `ui/src/components/wardroom/WardRoomThreadDetail.tsx` | O-4 | 1 failed, 16 passed (17) | **O-4** |
| 13 | BF-1142 | `ui/src/components/wardroom/WardRoomThreadDetail.tsx` | O-6 | 1 failed, 16 passed (17) | **O-6** |
| 14 | BF-1142 | `ui/src/components/wardroom/WardRoomPostItem.tsx` | O-5 | 1 failed, 16 passed (17) | **O-5** |
| 15 | BF-1143 | `ui/src/components/wardroom/wardRoomRefusal.ts` | P-1 [no answer], P-2, P-3, P-6, P-7 [his copy, her copy], P-11, N-1 [no answer], N-3, N-6, T-1 [no answer], T-3, T-5 | 15 failed, 24 passed (39) | **N-1**, **N-3**, **N-6**, N-7, N-9, **P-1**, **P-11**, **P-2**, **P-3**, **P-6**, **P-7**, **T-1**, **T-3**, **T-5** |
| 16 | BF-1143 | `ui/src/components/wardroom/wardRoomRefusal.ts` | P-1 [with words, without words], N-1 [an error], T-1 [an error], C6 | 5 failed, 48 passed (53) | **C6**, **N-1**, **P-1**, **T-1** |
| 17 | BF-1143 | `ui/src/components/wardroom/wardRoomRefusal.ts` | P-2, P-3, P-9 | 3 failed, 36 passed (39) | **P-2**, **P-3**, **P-9** |
| 18 | BF-1143 | `ui/src/components/wardroom/wardRoomRefusal.ts` | T-3 | 1 failed, 38 passed (39) | **T-3** |
| 19 | BF-1143 | `ui/src/components/wardroom/wardRoomRefusal.ts` | P-3, P-12 | 3 failed, 36 passed (39) | **P-12**, **P-3** |
| 20 | BF-1143 | `ui/src/components/wardroom/wardRoomRefusal.ts` | P-8, P-11 | 3 failed, 36 passed (39) | **P-11**, **P-8** |
| 21 | BF-1143 | `ui/src/components/wardroom/wardRoomRefusal.ts` | P-9 | 1 failed, 38 passed (39) | **P-9** |
| 22 | BF-1143 | `ui/src/components/wardroom/UnsentLine.tsx` | P-1 | 3 failed, 36 passed (39) | **P-1** |
| 23 | BF-1143 | `ui/src/components/wardroom/UnsentLine.tsx` | P-1 | 3 failed, 36 passed (39) | **P-1** |
| 24 | BF-1143 | `ui/src/components/wardroom/WardRoomThreadDetail.tsx` | P-4, P-5, P-6 | 3 failed, 36 passed (39) | **P-4**, **P-5**, **P-6** |
| 25 | BF-1143 | `ui/src/components/wardroom/WardRoomThreadDetail.tsx` | P-8, P-9, P-10, P-11 | 5 failed, 34 passed (39) | **P-10**, **P-11**, **P-8**, **P-9** |
| 26 | BF-1143 | `ui/src/components/wardroom/WardRoomThreadDetail.tsx` | P-8 [another refusal], P-9 | 2 failed, 37 passed (39) | **P-8**, **P-9** |
| 27 | BF-1143 | `ui/src/components/wardroom/WardRoomThreadDetail.tsx` | P-7, P-12 | 6 failed, 33 passed (39) | **P-12**, P-13, **P-7** |
| 28 | BF-1143 | `ui/src/components/wardroom/WardRoomThreadDetail.tsx` | P-10, P-12 [without its files] | 2 failed, 37 passed (39) | **P-10**, **P-12** |
| 29 | BF-1143 | `ui/src/components/wardroom/WardRoomThreadDetail.tsx` | P-5 | 1 failed, 38 passed (39) | **P-5** |
| 30 | BF-1143 | `ui/src/components/wardroom/WardRoomThreadDetail.tsx` | P-1, P-2, P-3, P-6, C3, C4, C5, C6 | 12 failed, 41 passed (53) | **C3**, **C4**, **C5**, **C6**, C7, K1, **P-1**, **P-2**, **P-3**, **P-6** |
| 31 | BF-1143 | `ui/src/components/wardroom/WardRoomPostItem.tsx` | N-3, N-4, N-6 | 3 failed, 36 passed (39) | **N-3**, **N-4**, **N-6** |
| 32 | BF-1143 | `ui/src/components/wardroom/WardRoomPostItem.tsx` | N-5 | 1 failed, 38 passed (39) | **N-5** |
| 33 | BF-1143 | `ui/src/components/wardroom/WardRoomPostItem.tsx` | N-2 | 6 failed, 33 passed (39) | N-1, **N-2**, N-3, N-6, N-7 |
| 34 | BF-1143 | `ui/src/components/wardroom/WardRoomThreadList.tsx` | T-6, T-8 | 2 failed, 37 passed (39) | **T-6**, **T-8** |
| 35 | BF-1143 | `ui/src/components/wardroom/WardRoomThreadList.tsx` | T-7 | 1 failed, 38 passed (39) | **T-7** |
| 36 | BF-1143 | `ui/src/components/wardroom/WardRoomThreadList.tsx` | T-2 | 1 failed, 38 passed (39) | **T-2** |
| 37 | BF-1143 | `ui/src/components/wardroom/WardRoomThreadList.tsx` | T-3 | 6 failed, 33 passed (39) | T-1, T-2, **T-3**, T-5 |
| 38 | BF-1144 | `ui/src/components/wardroom/WardRoomPanel.tsx` | L-1 | 2 failed, 2 passed (4) | **L-1**, L-4 |
| 39 | BF-1144 | `ui/src/components/wardroom/WardRoomPanel.tsx` | L-1 | 1 failed, 3 passed (4) | **L-1** |
| 40 | BF-1144 | `ui/src/components/wardroom/WardRoomPanel.tsx` | L-3 | 1 failed, 3 passed (4) | **L-3** |
| 41 | BF-1144 | `ui/src/components/wardroom/WardRoomPanel.tsx` | L-1 | 1 failed, 3 passed (4) | **L-1** |
| 42 | BF-1144 | `ui/src/components/wardroom/WardRoomPanel.tsx` | L-4 | 1 failed, 3 passed (4) | **L-4** |
| 43 | BF-1142 | `ui/src/store/useStore.ts` | O-12 | 1 failed, 16 passed (17) | **O-12** |
| 44 | BF-1143 | `ui/src/components/wardroom/WardRoomThreadDetail.tsx` | P-12 [answered too] | 1 failed, 38 passed (39) | **P-12** |
| 45 | BF-1143 | `ui/src/components/wardroom/WardRoomThreadDetail.tsx` | P-12 [without its files] | 1 failed, 38 passed (39) | **P-12** |
| 46 | BF-1143 | `ui/src/components/wardroom/WardRoomThreadList.tsx` | T-8 | 1 failed, 38 passed (39) | **T-8** |
| 47 | BF-1143 | `ui/src/components/wardroom/WardRoomThreadDetail.tsx` | N-7, N-8 | 2 failed, 37 passed (39) | **N-7**, **N-8** |
| 48 | BF-1143 | `ui/src/components/wardroom/WardRoomThreadDetail.tsx` | N-9 | 1 failed, 38 passed (39) | **N-9** |
| 49 | BF-1143 | `ui/src/components/wardroom/WardRoomPostItem.tsx` | N-1, N-3, N-6, N-9 | 5 failed, 34 passed (39) | **N-1**, **N-3**, **N-6**, **N-9** |
| 50 | BF-1143 | `ui/src/components/wardroom/WardRoomPostItem.tsx` | N-4, N-7 | 2 failed, 37 passed (39) | **N-4**, **N-7** |
| 51 | BF-1143 | `ui/src/components/wardroom/WardRoomPostItem.tsx` | N-8 | 1 failed, 38 passed (39) | **N-8** |
| 52 | BF-1143 | `ui/src/components/wardroom/WardRoomThreadDetail.tsx` | P-13 | 1 failed, 38 passed (39) | **P-13** |

### Type check, the whole UI suite and the browser

`npx tsc -b` (guarded): exit 0 at M4 (23.4 s, peak 1,423 MB) and on the frozen tree (22.4 s, peak 1,406 MB).

The whole UI suite on the frozen candidate (the work tree at commit 3, in three shards of one worker each through the guarded wrapper, 2026-12-27 02:44Z to 03:09Z): **599 files, 7,330 passed, 1 skipped** (shard 1: 200 files and 2,280 tests; shard 2: 200 files and 2,698 tests; shard 3: 199 files, 2,352 passed and 1 skipped), against the base's 596 files, 7,270 passed and 1 skipped: 3 files and 60 tests more, as the contract forecast; the operator's live archive file was untouched by each shard. Shard 3 ran while `origin/main` was merged into the work tree, which changed no file under `ui/`.

**The Chromium probe** (a Playwright spec in the lab tree, not part of the repository; Chromium 148.0.7778.96; one project, 1280 x 800, the full App at `/#desktop`; rows V-1 to V-7 of the contract's section 12, and V-8, the orchestrator's candidate-only row for `KeptReplies`). The lab tree's `ui/src` was made equal to each work tree and proved by file count and SHA-1 of every file (the base: 994 files; the candidate: 999 files). The page's requests are answered inside the browser by routes, and the isolation of the lab helper denies any other request. In the final runs the base rows V-1 to V-7 are judged only on the side the contract's table states for them, and the other values are recorded; V-8 has no column in the table, so on the base only its hygiene is judged and its other values are recorded (the earlier pair of runs, before the repair, also judged eight base values that the table does not state: finding 2 of the probe's review). On the candidate the candidate column is judged. The final runs, 2026-12-27: the candidate at 03:00Z, 8 of 8 tests passed in 39 s (peak tree 2,310 MB); the base at 03:01Z, 8 of 8 passed in 38 s (peak 2,262 MB). The earlier pair of runs (the base at 02:41Z, the candidate at 02:42Z, while the probe's first review round was still reading it) also passed 8 of 8 on each tree. Hygiene on both final runs: 8 rows each with no denied or escaped request, no socket, no browser error, no unexplained console error and no held request left, and 4 console echoes for the 4 requests that rows fail on purpose (V-4, V-5, V-6, V-8). The verdicts of a row are those it judged, and two of them are the row's hygiene verdicts. The probe's review is in Review.

| Row | Candidate | Base | Measured on the candidate | Measured on the base |
|---|---|---|---|---|
| V-1 Back from a wide DM thread | passed (8 of 8 verdicts) | passed (4 of 4 verdicts) | Back buttons 1, tabs shown 0; Back 24 x 24 px; the element at its centre is the button or inside it: True; click -> view dm-detail, DM thread title shown True, its words shown False, reply boxes 0; Escape -> Ward Room open False | Back buttons 0, tabs shown 0 |
| V-2 DM Log over an open thread | passed (4 of 4 verdicts) | passed (3 of 3 verdicts) | after DM Log: view dms, the log's entry shown True, the thread's words shown False, reply boxes 0 | after DM Log: view dms, the log's entry shown False, the thread's words shown True, reply boxes 1 |
| V-3 two reads of two threads | passed (4 of 4 verdicts) | passed (3 of 3 verdicts) | after A is released: A's words shown False, B's words shown True; open thread 11, drawn thread 11 | after A is released: A's words shown True, B's words shown False; open thread 11, drawn thread 10 |
| V-4 a held post and a second thread | passed (9 of 9 verdicts) | passed (4 of 4 verdicts) | after the 503: B's words shown True, A's words shown False, B's box value 'A word for Bravo', lines on B 0; back on A: box value 'Words sent to Alpha while the post is held.', lines 1 (The vessel answered with an error (status 503): vessel_unava...) | after the 503: B's words shown False, A's words shown True, B's box value 'A word for Bravo', lines on B 0; back on A: box value 'A word for Bravo', lines 0 |
| V-5 a long line (docked) | passed (10 of 10 verdicts) | passed (3 of 3 verdicts) | lines 1; line 96 px high, scrollWidth 395 / clientWidth 395, scrollHeight 156 / clientHeight 96 | lines 0 |
| V-6 a thread that cannot be read | passed (7 of 7 verdicts) | passed (4 of 4 verdicts) | after B's 500: A's words shown False, B's words shown False, line ['This thread could not be read. Open it again to retry.'], reply boxes 0; after Enter: typed False, posts to A 0, posts to B 0 | after B's 500: A's words shown True, B's words shown False, line [], reply boxes 1; after Enter: typed True, posts to A 0, posts to B 1 |
| V-7 control: an accepted reply | passed (5 of 5 verdicts) | passed (5 of 5 verdicts) | box value '', lines 0, reads of the thread 1 -> 2 | box value '', lines 0, reads of the thread 1 -> 2 |
| V-8 a reply to an earlier post (candidate only) | passed (17 of 17 verdicts) | passed (2 of 2 verdicts) | P shown False, Q shown True, boxes above the posts 1, lines 1, its value 'My answer to the earlier post.', inside the scroller True and the window True; the second post's parent_id is 12 (P's id ends in 12); after the second post: reply boxes 0, lines 0 | P shown False, Q shown True, boxes above the posts 0, lines 0 (recorded, not judged) |

### Review

The contract's review and the three code reviews used a read-only `Diff Reviewer` on `gpt-6.1-sol`; for the code reviews the model was passed explicitly on each call and the model guard passed each time. Each round of the three code reviews ran in a different agent, so no reviewer reviewed its own earlier round. The reports are saved with the orchestrator's records.

**The contract** (four rounds). Round 1: **NOT READY**, 12 findings: 2 P2, 7 P3 (one tagged size, one injected-only) and 3 P4. Round 2: **NOT READY**, 5 findings: 2 P3 and 3 P4 (one of the five injected-only). Round 3: **NOT READY**, 1 finding (P3, text: the DM Log removes the list's composers, it does not remount them). **The round-three brake** (a fresh read-only consult of the Architect, 2026-12-26 21:24Z to 21:26Z): continue with one fourth round, scoped to that finding (a delta review of four text patches; rescope and split rejected); any later round would need a new decision. Round 4: **READY**. `Size findings`: 1 in round 1 (the unrequested header change that also made L-1 red for the wrong stated reason; repaired in revision 1), 0 in the others.

**The Architect's nine revisions** (`claude-architect`, Opus 5.6; the contract's header is the source):
1. Revision 1 repaired round 1 (eleven findings repaired, the injected-only one recorded): a late line goes under the one that is there, the newest read shown is kept for each thread, a form opens for each channel that holds words, the network double lists its routes, and section 0 says what changes when a part leaves.
2. Revision 2 repaired round 2 (four repaired, the injected-only one recorded), in text only: how long a closed form stays closed, where the lines of two messages stand, what stops a second send, and the length of the short title.
3. Revision 3 repaired round 3 (one finding), in text only: Limits and section 15 say what the DM Log does to the list, its form and an open thread.
4. Revision 4 repaired round 1 of BF-1142's code review: a read that starts takes down the line of an earlier failure (A-1, O-13, mutation row 3), and two test comments say what happens after a post now; 55 to 56 new runs.
5. Revision 5 repaired round 2 of that review, in text only: the `bf812` file's two comment lines change, and the `f266` cases that stay run on a changed fixture.
6. Revision 6 repaired round 1 of BF-1143's code review: a reply whose post is no longer shown keeps its box and line above the posts (B-7, B-8, N-7 to N-9), and a chat answer that is not text cannot have his message posted twice (B-6, P-13); new runs 56 to 60, mutation rows 46 to 52, baseline 70 to 74.
7. Revision 7 repaired round 2 of that review, in text only: Limits says which threads the list holds and that a thread that left it may not come back.
8. Revision 8 repaired round 3 of that review, in text only: Limits says that a thread's draft is out of sight while the thread is neither open nor in the list.
9. Revision 9 repaired round 1 of BF-1144's code review: L-2 asserts that A is open before it presses Back (TC-1), one assertion; no product line, case, count or mutation row changed.

**BF-1142 code review.** Round 1 (905 s): **NOT READY**, four findings. F1 (P3, ordinary reach, a regression): after an initial read of the open thread fails, a later accepted background re-read left "This thread could not be read" on screen instead of "Loading the thread"; fixed (an accepted re-read takes the failure flag down; the Architect's ruling). F3 (P4, ordinary reach, a regression): two stale comments in existing tests (`f266` line 64, `bf812` lines 43 and 44); fixed. F2 (P3) and F4 (P4): injected-only, not regressions, already recorded in the contract's section 9. Round 2 (a delta, 538 s): **NOT READY**, one P4 finding of the repair itself, text only (the contract said the `bf812` file stays unchanged although two of its comment lines change); fixed in revision 5. Round 3 (a text delta, 270 s): **READY**. `Size findings: 0` in every round.

**BF-1143 code review.** Round 1 (1,120 s): **NOT READY**, two P2. F1 (ordinary reach, a regression): a refused or unanswered nested reply lost its box once its post left the newest 100 posts the vessel sends; fixed by `KeptReplies`. F2 (injected-only, a regression): a chat answer that is not text (for example a `response` whose `toString` is not a function) throws inside the `try` of the send, and the `catch` posts his message again; fixed (a `response` that is not a non-empty string is written as `(no response)`). Revision 6; new cases N-7, N-8, N-9 and P-13. Round 2 (a delta): **NOT READY**, one P4 text (the Limits said "the 50 newest threads", but the list holds up to 50 unarchived threads, pinned first, then by most recent activity): revision 7. Round 3 (a text delta): **NOT READY**, one P4 text (an open thread's draft stays in sight even when the list drops the thread): revision 8. **The round-three brake and its decision** (the Architect): continue with one fourth round, scoped to the text finding. A further finding would need a new brake, and he would then recommend rescoping. Round 4 (a text delta): **READY**. `Size findings: 0` in every round.

**BF-1144 code review.** Round 1: **NOT READY**, one P4: L-2 had no premise assertion before its click; fixed with the reviewer's exact line (revision 9, the Architect's decision). Round 2: **READY**. `Size findings: 0` in both.

**The probe's review** (a read-only `Diff Reviewer` on `gpt-6.1-sol`, passed explicitly; round 1 was launched at 02:31Z, before the probe had run, and returned at about 02:46Z, and the probe's first pair of runs, at 02:41Z and 02:42Z, took place while it was reading; round 2 read a delta of ten lines, and the final runs followed it). Round 1 (935 s): **NOT READY**, five findings, `Size findings: 0`. Finding 1 (P2, ordinary reach): the two hygiene checks of the `afterEach` did not enter the row's `verdicts` (a dirty record still failed the test). Finding 2 (P2, ordinary reach): eight base values that the contract's table does not state were judged (V-2 once, V-3 once, V-4 three times, V-6 three times). Finding 3 (P2, injected-only): the allowance for console echoes is a count and is not tied to the request that failed on purpose. Finding 4 (P3, injected-only): an unreadable hygiene record is replaced by an empty one. Finding 5 (P3, injected-only): teardown errors are treated as "the page is gone". Findings 1 and 2 were repaired by ten one-line edits (a Builder, 144 s; both copies of the spec equal the oracle's sha256). Findings 3, 4 and 5 are recorded and not repaired: the probe is a lab tool outside the repository, and the hygiene records of both final runs are clean, with 4 console echoes for the 4 requests that rows fail on purpose. Round 2 (a delta of the ten edits, 411 s): **READY**, no new finding, `Size findings: 0`; it enumerated 35 judgment call sites in rows V-1 to V-7 and found each base value in agreement with the contract's table, the candidate side unchanged, the hygiene checks reaching `verdicts`, and the values that are only recorded still visible.

### Departures

The orchestrator records these rulings and slips:

- **The Architect ruled against the orchestrator's lean twice.** On BF-1142 code review round 1, F3 (two stale comments): the lean was to fix one and record the other; the ruling fixed both, as a comment-only exception to the contract's "unchanged" rule, because the convergence rule fixes each ordinary-reach finding. On BF-1143 round 1, F2 (a chat answer that is not text): the lean was to record it; the ruling fixed it, because it is a regression.
- **Other rulings of the Architect.** Contract review, after round 3: the brake above (continue with one fourth round, scoped to finding 18). BF-1142 round 1, F1: fix (an accepted re-read takes the failure flag down; one place for each read). BF-1143 round 1, F1: show the real reply box and line above the posts (`KeptReplies`); re-homing the reply into the thread's composer and recording a limit were rejected. BF-1143 after round 3: the brake above. BF-1144 round 1: fix with the reviewer's exact line.
- **The round-three brake request said "three rounds"** where two rounds, not three, had found the BF-1143 Limits bullet wrong; the Architect's answer corrected it.
- **A slip against the other lane's pre-start note.** The main lane's note of 01:17Z (2026-12-27) asked for a quiet host until its START post; the orchestrator read it at 01:26Z. A Builder had run five single-worker guarded Vitest runs between 01:22:45Z and 01:24:54Z, before the other lane's window opened at 01:26Z and with no gate running there. It was disclosed on #2173 (comment `8108642489`, 01:27Z). The lesson recorded: read #2173 before every run. The host rules and the orchestrator's notes are on #2173; the orchestrator's Vitest runs went one at a time against the other lane's guard log, and the other lane's END note (#2173, 02:38Z) counts 71 such runs of the orchestrator's lane from 01:36:36Z to 02:16:18Z and says its guard never warned during them.
- **One Builder run was piped through a filter and lost its `RESULT:` line;** the run was repeated.
- **The orchestrator's poll tool missed the main lane's earlier START post;** the orchestrator read #2173 with `gh api` afterwards.
- **The probe's first pair of runs overlapped its first review round.** The contract's section 12 orders the steps: the probe is reviewed, then run on the base, then on the candidate. Round 1 of the probe's review was launched at 02:31Z and returned at about 02:46Z (935 s); the first pair of runs (the base at 02:41Z, the candidate at 02:42Z) ran meanwhile, to find harness faults early. The repair, its delta review (round 2) and the final runs followed in that order.
- **The third shard of the whole UI suite overlapped the merge of `origin/main`.** Shard 3 started at 03:02Z; the orchestrator merged `origin/main` (`9b5fc0689`, the other lane's pull request #2284) into the work tree at 03:07:51Z (the merge commit's time), while the shard ran (it ended at 03:09Z). The merge changed no file under `ui/` (the `ui` tree is `55eb601feb4f5523ee7518c022099b1bcccee4a6` before and after), but it did change files under `src/`, `tests/`, `prompts/` and `docs/` of the same work tree. The shard passed; the pull request's own CI runs the whole UI suite on the merged tree.

### Findings recorded

**To be filed on #2034 after the merge**, numbers assigned then; the orchestrator checks #2034 for duplicates before filing. The sources are the contract's section 9 and the orchestrator's follow-up record. #2034 stays open.

**Injected-only items recorded with their reach:**

- The answer of a read is not checked against the thread that was asked for, nor its posts for being a list (P3; finding 12 of contract review round 1). Another id would leave "Loading the thread..." on screen, and posts that are not a list could break the view. The place to repair it is `rereadWardRoomThread` (A-1), by taking such an answer as a failed read.
- The tests' network double gives a request that is not listed the answer a case planned for it, a 200 or a hold too, instead of its 404 (P4; finding 17 of contract review round 2). The case still fails, because the request is kept in `unexpected`. The place to repair it is `answer` in TA-1.

**The other rows of the contract's section 9, as filed:**

- A thread list that answers late replaces the list of the channel he moved to, and a late DM list switches the view back to the DM (P3).
- A failed read of a channel's threads reads "No threads yet", or shows the previous channel's list (P3; F321 is the same class for DMs).
- After a DM, the Channels tab lists the DM's threads and marks no channel (P4).
- One pending mark for all DMs (P4).
- An answer with no text, or one that is not text, is posted to the thread as `(no response)` in the crew member's name (P4).
- F277's endorsement token, F321, F332, F371, F372 and F373 stay as filed.

**Repaired by this batch** (to be marked repaired where the rows stand): F278 (the thread he opened), F279 (his words), the swallowed Ward Room reply, thread creation from F277, and the DM thread's way out.
