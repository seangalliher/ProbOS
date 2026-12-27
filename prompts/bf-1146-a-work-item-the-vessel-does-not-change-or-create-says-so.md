# BF-1146 and BF-1147 -- a work item the vessel does not change or create says so

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26 -- revision 1, the repair of contract review round 1 (fourteen findings). The batch took new numbers, because the other lane holds BF-1145. Mutation row 9 keeps the types. The text says that a line in the Work tab lives in the item's card, when the vessel refuses Retry and Reassign, and that a drop reads the ownership first. The browser checks look at the release point before they judge a missing drop. Section 0 says all that changes when a part leaves. Section 14 says why BF-1120's adapter stays. Three seeds of TA-2 changed (S-1, D-4, D-8). No production line, case, count or number of mutation rows changed.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-26 -- revision 2, the repair of contract review round 2 (five findings). The browser checks judge a missing drop only after the target column accepted a `dragover` of the last movement. The text about F307 says what holds when BF-1146 leaves. One sentence about the Active list is gone, and two records are corrected. No block, case, count or mutation row changed.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 -- revision 3, the repair of contract review round 3 (four findings). Section 12 says what to do when a drag row gets no drop, and judges a missing drop in V-2 only on the candidate. The text names the buttons that take the Work tab's line down. No block, case, count or mutation row changed.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 -- revision 4, the repair of contract review round 4 (two findings). One result table in section 12 replaces the outcome lists of the minimal page and of the probe. The text about the Work tab's line speaks of the item's own buttons, not of those of the managed steps. No block, case, count or mutation row changed.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 -- revision 5, the repair of code review round 1 of BF-1146 (one finding). A failure in the Work tab opens the list that holds the item's card if he collapsed it. The fourth pair of A-3 changed. T-6 (2 runs) and the mutation rows 43 to 46 are new, row 15 follows the changed line, and the counts follow.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 -- revision 6, the repair of code review round 1 of BF-1147 (two findings). Rule 4, a new Limit and a comment in B-2 say that only a press that sends a create takes the note down. The cases of TB-1 check that the request went out before they look at what came of it. Row 22 follows the changed comment. No behaviour, case or count changed.

**Status:** revision 6, after code review round 1 of BF-1147 (two P3: one repaired in TB-1, one settled as a Limit; one injected-only P3 that section 9 already records). Revision 5 came after code review round 1 of BF-1146 (one P2, repaired; one injected-only P3 that section 9 already records). Revision 4 came after contract review round 4 (one P3, one P4). Revision 3 came after contract review round 3 (two P3, two P4). Revision 2 came after contract review round 2 (one P2, one P3, three P4). Revision 1 came after contract review round 1 (one P1, four P2, four P3, two injected-only P3, three P4)
**Issue:** #2034 (F308 with the Work Board's drag, F306). It stays open.
**Depends on:** the batch of BF-1142, BF-1143 and BF-1144, merged. No code of this prompt uses that batch's helpers.
**Tests:** 33 new runs in 2 new files, 1 new test double, 2 existing test files with a changed mock, none retired
**Tree of every anchor:** `4874f1fc9ea92393d42dda093b369d27f6ebad44`, `HEAD:ui` = `55eb601feb4f5523ee7518c022099b1bcccee4a6`

## 0. Scope

One prompt, two changes, two code commits in this order.

- **BF-1146 (part a):** a move, cancellation, retry or reassignment that the vessel does not confirm is said on the screen where he asked for it.
- **BF-1147 (part b):** the Work Board's two create forms stay as they are, with what he typed, until the vessel confirms the create. They lock while a create runs.

**If a part leaves:**

| | BF-1147 left | BF-1146 left |
|---|---|---|
| Blocks that stay | A-1 to A-4 | B-1b in place of B-1, then B-2 to B-5 |
| Test blocks that stay | TA-1, TA-2, TA-3 | TA-1, TB-1, TB-2. In TA-1 the log that is silenced begins `Failed to create a work item` |
| Before M1 | as written | steps 1 and 3, before M3; no minimal page |
| Milestones | M1, M2, review 1, commit 1; no M3, M4, review 2 or commit 2 | M3, M4, review 2, commit 2; no M1, M2, review 1 or commit 1 |
| M3 | none | TA-1, TB-1 and TB-2; Runs B and C. B: 12 run, 10 fail, and Q-2 and M-3 pass. C 69 |
| Last milestone before the host is free | M2, with Runs A, C and D: A 21, C 69, D 214 | M4, with B-1b and B-2 to B-5; Runs B, C and D: B 12, C 69, D 214 |
| Campaign | rows 1 to 18 and 43 to 46; baseline file TA-2; hashes of ST, WF, WB and PW | rows 19 to 42; baseline file TB-1; hash of WB |
| Probe rows | V-1 to V-4, V-6, V-7 | V-5 |
| Lines of the pull request's body | all but the one about a create on the Work Board | the one about `ui/dist` and the one about a create on the Work Board |
| The Captain's checks | both | none |
| DECISIONS | DC-1 | DC-2b in place of DC-1 and DC-2 |
| Heading in PROGRESS.md | `**BF-1146 (<date>), #2034 -- the screens say when the vessel does not confirm a change of a work item.**` | `**BF-1147 (<date>), #2034 -- the Work Board's create forms keep his words until the vessel confirms.**` |
| Section 9 | BF-1147 goes back to #2034. Every row stays, but the one about two calls of a create handler then holds only for the Work tab's forms | BF-1146 goes back to #2034. Every row stays, but the one about TA-1 loses D-2 and D-4, and F307's row says what holds in this case. The two rows for the main lane are still handed over |

| | both ship | BF-1147 left | BF-1146 left |
|---|---|---|---|
| New runs | 33 in 2 files | 21 in 1 file | 12 in 1 file |
| Mutation rows; baseline | 46; 33 runs | 22; 21 runs | 24; 12 runs |
| Whole UI suite | 601 files, 7,363 passed | 600 files, 7,351 passed | 600 files, 7,342 passed |
| Pull request title | section 12 | `HXI: a work item the vessel does not change says so` | `HXI: the Work Board's create forms keep what he typed` |

UI and documents only. Nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/dist` or `ui/e2e/` changes.

**Short names:** **ST** `ui/src/store/useStore.ts`; **WF** `ui/src/store/workTabForms.ts`; **WB** `ui/src/components/work/WorkBoard.tsx`; **PW** `ui/src/components/profile/ProfileWorkTab.tsx`; **PY** `src/probos/workforce.py`; **RT** `src/probos/routers/workforce.py`.

## 1. Problem

- **A refused change is silent.** `moveWorkItem` and `assignWorkItem` log a refusal and return nothing (ST:3041-3066). The Work tab's Cancel, Retry and Reassign (PW:256-272) and the board's drop (WB:440) therefore cannot tell.
- **These refusals are ordinary:**
  - A quick-created item is a `card` by default (WB:264). A card has no transition to Ready, In Progress or Review (PY:176-182).
  - A `task` cannot go from open to done (PY:191-201).
  - Retry sends `open` for a failed item (PW:259-261). No built-in type has a transition out of `failed` (PY:169-302), and a terminal status is refused first where the type lists it (PY:329-330).
  - The vessel refuses to assign an item that has an assignee (PY:11419). The tab offers Reassign only for items that it last read as assigned to its agent (PW:104). So the press can work only when the vessel has taken that assignment away meanwhile.
- **Reassign closes its picker** whatever the answer was (PW:269-270).
- **The create forms drop his words.** Both ignore the outcome that BF-1120 made the store return, then clear and close (WB:478-488, WB:499-502).
- **They can send twice.** Neither form has a guard while a create runs (WB:476-489, WB:497-503).

## 2. Solution

### BF-1146: rules

1. **One outcome.** `moveWorkItem` and `assignWorkItem` return BF-1120's outcome: `{ ok: true }` for a 2xx, otherwise the status (`null` for no answer) and the vessel's reason if it gave one. The item is read again only after a 2xx, as before. (S-1)
2. **The line says "did not confirm", and repeats the vessel's reason.** The vessel's 404 covers "not found" and "invalid transition" in one text (RT:360), so the page does not say which. Without a reason, or without an answer, the line adds that the change may still have been made. (D-1, T-1, T-5)

   | Answer | Text |
   |---|---|
   | an error with a reason | `The vessel did not confirm <change> (<status>: <reason>).` |
   | an error with no reason | `The vessel did not confirm <change> (<status>). It may still have been made.` |
   | no answer | `No answer from the vessel for <change>. It may still have been made.` |

   `<change>` is `the move of "<title>" to <COLUMN>` on the board, with the title cut after 30 characters. In the Work tab it is `the cancellation`, `the retry` or `the reassignment to <name>`.
3. **On the board the lines stand between the toolbar and the columns.** A new drop takes them down, except a drop that sends nothing (rule 4). An answer that comes after that adds its line under the ones already there. A Dismiss button removes them all. (D-1 to D-5)
4. **A drop on the status the card already has sends nothing** and leaves the lines alone. Any other drop first reads who owns the item, as before, and asks for the change only when that read says that the item is unmanaged. "Already has" is judged when he drops, not when he starts to drag. A draft dropped on Backlog still becomes `open`. (D-6 to D-8)
5. **In the Work tab the line stands in the item's own card,** under its buttons and, when the picker is open, under the picker. Pressing one of the item's own buttons (Reassign, Cancel, Retry) or a name in their picker takes it down. The line goes with the card when the item leaves the Active and the Blocked / Failed list (Limits). When a failure comes and he has collapsed the list that holds the card, that list opens. The other list stays as he left it. (T-1, T-2, T-4 to T-6)
6. **Reassign keeps its picker** until the vessel confirms. (T-2, T-3)

**What he sees until the vessel changes,** for an unmanaged item:

- Retry of a failed item of a built-in work type, as those types are defined, shows its line on each press. A type from the configuration can allow a retry (PY:2826-2831), and the vessel does not check a type that it does not know (PY:327-328).
- Reassign shows its line as long as the vessel still holds an assignment for the item.

The buttons stay. This prompt does not make them work (section 9).

**The order of events in a drag:**

| Order | What must hold | Shown by |
|---|---|---|
| A's refusal comes after he dropped B | A's line appears; B's move is not touched | D-2, through the real store |
| A and B are both refused, B first | two lines, B's above A's | D-3 |
| he drops while a line is shown | the line goes; the new answer decides | D-4 |
| he drops a card where it is | no request, no change of the lines | D-6; V-3 |
| the card moves to another column while he drags it | the drop is judged by its status now | D-8 for the code; that a browser still delivers the drop needs the minimal page and V-4 |
| a line appears while he drags another card, and the columns shift down | the drag goes on and the drop arrives | a browser only: the minimal page and V-2 |

### BF-1147: rules

1. **A form empties and closes only when the vessel confirms.** Otherwise it keeps every field and shows BF-1120's create note (WF:85-90) directly under the form. (Q-1, Q-2, M-1, M-3)
2. **While a create runs the form is locked:** the fields cannot be edited, the button reads `Adding…` or `Creating…`, and another press or Enter sends nothing. Back does not leave the template. (Q-3, M-2)
3. **He can close a form while its create runs.** If the create then fails, the note is shown where the form was, and the form holds his words when he opens it. (Q-4, M-2)
4. **The note goes** when a press of Add, Create or Enter sends the next create, when he closes the form with its ✕ or its toolbar button, and when he leaves the template with Back. (Q-1, Q-4, Q-5, M-1, M-2, M-4)

**Limits**

- The lines, the notes and the board's forms live in the screen. Leaving the board or the Work tab loses them. A failure that arrives after that is only in the console.
- A change that the vessel took is not announced. The card moves when it is read again.
- A card in the Work tab shows one line: that of the last change of the item that was not confirmed. If he presses two buttons quickly and both fail, he sees the later answer.
- The line in the Work tab is part of the item's card. It stays, also when the item changes meanwhile, until he presses one of the buttons or names of rule 5, the card goes or the tab goes. The controls of the managed steps can stand in the same card and have a Reassign of their own. They do not take the line down.
- The card goes when the item is completed, cancelled or given to someone else: the Completed list draws its rows without the line (PW:433-445), and the tab does not list the other two (PW:104-107). A refused change changes nothing on the item. So the card goes only after a change that was stored, his own whose answer was lost or another writer's, and that change is then the news. If the item comes back to these lists while the tab is there, so does the line.
- A failure opens the list that holds the card at that moment, and nothing when the item is in neither list. If he collapses that list again, or the item moves later to a list that is collapsed, the line shows when he opens the list.
- A card in the Active list has no Reassign, Cancel or Retry of its own (PW:419).
- If he drops one card twice, the first drop's late refusal is shown although the second drop succeeded. The line names the column it speaks of.
- "Already has" is what the page last read. If that is out of date, a drop there sends nothing.
- A managed item that he drops where it is no longer opens its details.
- The board's WIP warning still shows for a drop on a full column, also when nothing is sent.
- If he empties the title after a create that was not confirmed, a press of Add sends nothing and leaves the note. The note speaks of the last create, which may still have been made. The Work tab's task form does the same (PW:120-121).

### Rejected

| Alternative | Why not |
|---|---|
| hiding or disabling Retry or Reassign | the vessel's rules decide, and a custom work type may allow a retry (PY:2828-2831) |
| asking the vessel for the valid targets first | one more read per drag, and the answer can be out of date at the drop |
| moving the card at once and back on a refusal | the reconciler is the sole writer of these records |
| "refused" in the line | an error can come after the change was stored: the snapshot refresh runs after the commit (PY:10854) |
| a line that fades, as the WIP warning does | he may be dragging another card when it appears |
| one map of lines per card on the board | the lines stand away from the cards, and one new drop clears them |
| keeping the names `sendWorkItemCreate` and `WorkItemCreateOutcome` | they would describe a move, and the log line would say "create" |
| the board's forms in the store, as BF-1120 did for the Work tab | the row asks for a refusal that keeps the words; leaving the board loses them today as well (section 9) |
| a line outside the card, for an item whose card has gone | a refused change does not move the card (Limits), and the tab would need a second place for lines |
| opening both lists of the Work tab on a failure | the Active list stands above the other. Its cards could push the line out of the window |
| opening only the Blocked / Failed list, where the buttons are | a blocked item can go on to In Progress during the wait (PY:199), and its card is then in the Active list |
| `sendWrite` and `unconfirmedNote` of the Bridge (`ui/src/components/bridge/bridgeWrites.ts:21, 87`) for the changes, as two store modules use them | the four requests would have two senders, or BF-1120's creates would change too, which is F307's work (section 14) |

**Reuse after the merge.** The waiting batch adds `postOutcome`, `handBack`, `UnsentLine` and drafts in `composerDrafts`. None should replace code here. `postOutcome`'s texts speak of a message that may not have arrived. `UnsentLine` holds words that lost their box, while these forms keep theirs. `composerDrafts` holds text, a title and files, not priorities and templates. If the board's forms should later outlive the board, BF-1120's store entry is the nearer pattern.

## 3. The change

Apply the blocks byte for byte, in this order. Each SEARCH occurs once in its file when it is applied.

### BF-1146

**A-1.** `ui/src/store/workTabForms.ts`, four pairs:

```
<<<<<<< SEARCH
 * agent's id when that agent's room replaces this one. */
=======
 * agent's id when that agent's room replaces this one. BF-1146: a change of a work item is sent and worded here too. */
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
interface WorkItemCreateFailure {
=======
interface WorkItemFailure {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
export type WorkItemCreateOutcome = { ok: true } | WorkItemCreateFailure;

/** Logs why a create failed. A console that throws must not leave the form locked. */
function logCreateFailure(url: string, cause: unknown): void {
  try {
    console.error(`Failed to create a work item (POST ${url}):`, cause);
  } catch { /* the caller still returns its outcome */ }
}

/** POSTs one create request. A request or a log that throws gives an outcome, not a rejection. */
export async function sendWorkItemCreate(url: string, body: unknown): Promise<WorkItemCreateOutcome> {
=======
export type WorkItemOutcome = { ok: true } | WorkItemFailure;

/** Logs why a request failed. A console that throws must not leave the form locked. */
function logFailure(url: string, cause: unknown): void {
  try {
    console.error(`Work item request failed (POST ${url}):`, cause);
  } catch { /* the caller still returns its outcome */ }
}

/** POSTs one create or change. A request or a log that throws gives an outcome, not a rejection. */
export async function postWorkItem(url: string, body: unknown): Promise<WorkItemOutcome> {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    const failure: WorkItemCreateFailure = { ok: false, status: response.status, detail: errorCode(await readJson(response)) };
    logCreateFailure(url, failure);
    return failure;
  } catch (e) {
    logCreateFailure(url, e);
    return { ok: false, status: null, detail: null };
  }
}

/** The Captain's words for a create that failed. They do not say "refused": the store can fail after it committed the item. */
export function workItemCreateNote(what: 'task' | 'work item', outcome: WorkItemCreateFailure): string {
=======
    const failure: WorkItemFailure = { ok: false, status: response.status, detail: errorCode(await readJson(response)) };
    logFailure(url, failure);
    return failure;
  } catch (e) {
    logFailure(url, e);
    return { ok: false, status: null, detail: null };
  }
}

/** BF-1146 (#2034 F308): the Captain's words for a change that the vessel did not confirm. `change` names it, as in "the retry".
 *  They do not say "refused": the store can fail after it committed the change. */
export function workItemChangeNote(change: string, outcome: WorkItemFailure): string {
  if (outcome.status === null) return `No answer from the vessel for ${change}. It may still have been made.`;
  const detail = outcome.detail ? `: ${outcome.detail}` : '';
  const uncertain = outcome.detail ? '' : ' It may still have been made.';
  return `The vessel did not confirm ${change} (${outcome.status}${detail}).${uncertain}`;
}

/** The Captain's words for a create that failed. They do not say "refused": the store can fail after it committed the item. */
export function workItemCreateNote(what: 'task' | 'work item', outcome: WorkItemFailure): string {
>>>>>>> REPLACE
```

**A-2.** `ui/src/store/useStore.ts`, seven pairs:

```
<<<<<<< SEARCH
import { EMPTY_WORK_TAB_FORMS, sendWorkItemCreate, type WorkItemCreateOutcome, type WorkTabForms } from './workTabForms';
=======
import { EMPTY_WORK_TAB_FORMS, postWorkItem, type WorkItemOutcome, type WorkTabForms } from './workTabForms';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  moveWorkItem: (itemId: string, newStatus: string) => Promise<void>;
  assignWorkItem: (itemId: string, resourceId: string) => Promise<void>;
  createWorkItem: (item: { title: string; priority?: number; work_type?: string; assigned_to?: string; description?: string; metadata?: Record<string, unknown>; value_band?: string; stakes?: string }) => Promise<WorkItemCreateOutcome>;
=======
  moveWorkItem: (itemId: string, newStatus: string) => Promise<WorkItemOutcome>;
  assignWorkItem: (itemId: string, resourceId: string) => Promise<WorkItemOutcome>;
  createWorkItem: (item: { title: string; priority?: number; work_type?: string; assigned_to?: string; description?: string; metadata?: Record<string, unknown>; value_band?: string; stakes?: string }) => Promise<WorkItemOutcome>;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  createFromTemplate: (templateId: string, variables?: Record<string, string>, overrides?: Record<string, any>) => Promise<WorkItemCreateOutcome>;
=======
  createFromTemplate: (templateId: string, variables?: Record<string, string>, overrides?: Record<string, any>) => Promise<WorkItemOutcome>;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  moveWorkItem: async (itemId: string, newStatus: string) => {
    try {
      const resp = await fetch(`/api/work-items/${itemId}/transition`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status: newStatus }),
      });
      if (!resp.ok) throw new Error(await resp.text());
      workItemReconciler.invalidate(itemId);
    } catch (e) {
      console.error('Failed to move work item:', e);
    }
  },
  assignWorkItem: async (itemId: string, resourceId: string) => {
    try {
      const resp = await fetch(`/api/work-items/${itemId}/assign`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ resource_id: resourceId }),
      });
      if (!resp.ok) throw new Error(await resp.text());
      workItemReconciler.invalidate(itemId);
    } catch (e) {
      console.error('Failed to assign work item:', e);
    }
  },
=======
  moveWorkItem: (itemId, newStatus) => changeWorkItem(itemId, 'transition', { status: newStatus }),
  assignWorkItem: (itemId, resourceId) => changeWorkItem(itemId, 'assign', { resource_id: resourceId }),
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  createWorkItem: (item) => sendWorkItemCreate('/api/work-items', item),
=======
  createWorkItem: (item) => postWorkItem('/api/work-items', item),
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  createFromTemplate: (templateId, variables, overrides) => sendWorkItemCreate(
=======
  createFromTemplate: (templateId, variables, overrides) => postWorkItem(
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
function invalidateWorkItemFrame(data: Record<string, unknown>): void {
=======
/** BF-1146 (#2034 F308): one change of a work item. The item is read again only when the vessel has taken the change. */
async function changeWorkItem(itemId: string, action: 'transition' | 'assign', body: unknown): Promise<WorkItemOutcome> {
  const outcome = await postWorkItem(`/api/work-items/${itemId}/${action}`, body);
  if (outcome.ok) workItemReconciler.invalidate(itemId);
  return outcome;
}

function invalidateWorkItemFrame(data: Record<string, unknown>): void {
>>>>>>> REPLACE
```

**A-3.** `ui/src/components/profile/ProfileWorkTab.tsx`, eight pairs:

```
<<<<<<< SEARCH
  EMPTY_TASK_FORM, EMPTY_TEMPLATE_FORM, EMPTY_WORK_TAB_FORMS, withoutUntouchedForms, workItemCreateNote, type WorkTabForms,
=======
  EMPTY_TASK_FORM, EMPTY_TEMPLATE_FORM, EMPTY_WORK_TAB_FORMS, withoutUntouchedForms, workItemChangeNote, workItemCreateNote,
  type WorkItemOutcome, type WorkTabForms,
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const [ownershipError, setOwnershipError] = useState('');
=======
  const [ownershipError, setOwnershipError] = useState('');
  // BF-1146 (#2034 F308): for each item, the line about its last change that the vessel did not confirm.
  const [changeNotes, setChangeNotes] = useState<Record<string, string | null>>({});
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    setOwnershipError('');
    try {
=======
    setOwnershipError('');
    setChangeNotes(notes => ({ ...notes, [item.id]: null }));
    try {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const cardStyle = {
=======
  // BF-1146: the two lists that draw cards, as they are now. An answer comes later than its press, and the item can have
  // moved to the other list meanwhile.
  const drawnLists = useRef({ active: activeItems, blocked: blockedItems });
  drawnLists.current = { active: activeItems, blocked: blockedItems };

  // BF-1146: sends one change of a work item. When the vessel does not confirm it, the item's card says so.
  const sendChange = (
    item: WorkItemView, change: string, send: () => Promise<WorkItemOutcome>, onConfirmed?: () => void,
  ): void => {
    void routeMutation(item, async () => {
      const outcome = await send();
      if (outcome.ok) onConfirmed?.();
      else {
        setChangeNotes(notes => ({ ...notes, [item.id]: workItemChangeNote(change, outcome) }));
        // The line is in the card, so the list that holds the card is opened if he collapsed it.
        const { active, blocked } = drawnLists.current;
        const isItem = (w: WorkItemView): boolean => w.id === item.id;
        setSectionsOpen(open => ({
          ...open,
          active: open.active || active.some(isItem),
          blocked: open.blocked || blocked.some(isItem),
        }));
      }
    });
  };

  const cardStyle = {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
              void routeMutation(item, () => moveWorkItem(item.id, 'cancelled'));
=======
              sendChange(item, 'the cancellation', () => moveWorkItem(item.id, 'cancelled'));
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
              void routeMutation(item, () => moveWorkItem(item.id, 'open'));
=======
              sendChange(item, 'the retry', () => moveWorkItem(item.id, 'open'));
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
                void routeMutation(item, async () => {
                  await assignWorkItem(item.id, a.resource_id);
                  setReassignItem(null);
                });
=======
                sendChange(
                  item, `the reassignment to ${a.callsign || a.agent_type}`,
                  () => assignWorkItem(item.id, a.resource_id),
                  () => setReassignItem(null),
                );
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
        {managedItem?.id === item.id && managedView && (
=======
        {/* BF-1146: under the buttons and, when it is open, the picker. */}
        {changeNotes[item.id] && (
          <div role="alert" data-testid={`work-change-note-${item.id}`} style={{ ...createNoteStyle, margin: '4px 0 0' }}>
            {changeNotes[item.id]}
          </div>
        )}
        {managedItem?.id === item.id && managedView && (
>>>>>>> REPLACE
```

**A-4.** `ui/src/components/work/WorkBoard.tsx`, eight pairs:

```
<<<<<<< SEARCH
import { summarizeWorkItems, workItemOrigin } from '../../store/workItemSummary';
=======
import { summarizeWorkItems, workItemOrigin } from '../../store/workItemSummary';
import { workItemChangeNote } from '../../store/workTabForms';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
function relTime(ts: number): string {
=======
const shortTitle = (title: string): string => (title.length > 30 ? title.slice(0, 30) + '\u2026' : title);

function relTime(ts: number): string {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const [wipWarning, setWipWarning] = useState<string | null>(null);
=======
  const [wipWarning, setWipWarning] = useState<string | null>(null);
  // BF-1146 (#2034 F308): the moves that the vessel did not confirm, in the order their answers came. A new drop clears them.
  const [moveNotes, setMoveNotes] = useState<string[]>([]);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    if (!item) return;
    try {
=======
    if (!item) return;
    // BF-1146: the card has this status already, so the drop asks for no change.
    if (item.status === col.targetStatus) return;
    setMoveNotes([]);
    try {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
      await moveWorkItem(itemId, col.targetStatus);
=======
      const outcome = await moveWorkItem(itemId, col.targetStatus);
      if (outcome.ok) return;
      const note = workItemChangeNote(`the move of "${shortTitle(item.title)}" to ${col.label}`, outcome);
      setMoveNotes(notes => [...notes, note]);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
          <Warning size={10} /> {wipWarning}
        </div>
      )}
=======
          <Warning size={10} /> {wipWarning}
        </div>
      )}

      {/* BF-1146 (#2034 F308): moves that the vessel did not confirm, between the toolbar and the columns. */}
      {moveNotes.length > 0 && (
        <div style={{ padding: '4px 16px', fontSize: 10, color: '#f08b8b', display: 'flex', gap: 8, alignItems: 'flex-start', flexShrink: 0 }}>
          <div role="alert" data-testid="work-board-move-notes" style={{ flex: 1, minWidth: 0, overflowWrap: 'anywhere' }}>
            {moveNotes.map((note, i) => <div key={i}>{note}</div>)}
          </div>
          <button type="button" aria-label="Dismiss" onClick={() => setMoveNotes([])} style={toolbarBtn}>
            <Close size={10} />
          </button>
        </div>
      )}
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
                      {item.title.length > 30 ? item.title.slice(0, 30) + '\u2026' : item.title}
=======
                      {shortTitle(item.title)}
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  }, [moveWorkItem, colItems, allItems]);

  const handleDragEnd = useCallback(() => {
=======
  }, [moveWorkItem, colItems, allItems]);

  // A card that moved to another column during the drag was drawn anew, so its `dragend` may not reach the board; the drop clears.
  const handleDragEnd = useCallback(() => {
>>>>>>> REPLACE
```

### BF-1147

**B-1.** `ui/src/components/work/WorkBoard.tsx`:

```
<<<<<<< SEARCH
import { workItemChangeNote } from '../../store/workTabForms';
=======
import { workItemChangeNote, workItemCreateNote } from '../../store/workTabForms';
>>>>>>> REPLACE
```

**B-1b,** `ui/src/components/work/WorkBoard.tsx`, only if BF-1146 left, in place of B-1:

```
<<<<<<< SEARCH
import { summarizeWorkItems, workItemOrigin } from '../../store/workItemSummary';
=======
import { summarizeWorkItems, workItemOrigin } from '../../store/workItemSummary';
import { workItemCreateNote } from '../../store/workTabForms';
>>>>>>> REPLACE
```

**B-2.** `ui/src/components/work/WorkBoard.tsx`, the state and the handlers, three pairs:

```
<<<<<<< SEARCH
  const [templateVars, setTemplateVars] = useState<Record<string, string>>({});
=======
  const [templateVars, setTemplateVars] = useState<Record<string, string>>({});
  // BF-1147 (#2034 F306): for each create form, whether its create is running and why its last one was not confirmed.
  const [quickSending, setQuickSending] = useState(false);
  const [quickNote, setQuickNote] = useState<string | null>(null);
  const [templateSending, setTemplateSending] = useState(false);
  const [templateNote, setTemplateNote] = useState<string | null>(null);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    if (!quickTitle.trim()) return;
    await createWorkItem({
      title: quickTitle.trim(), priority: quickPriority, work_type: quickWorkType,
      ...(quickValueBand ? { value_band: quickValueBand } : {}),
      ...(quickStakes ? { stakes: quickStakes } : {}),
    });
    setQuickTitle('');
    setQuickPriority(3);
    setQuickWorkType('card');
    setQuickValueBand('');
    setQuickStakes('');
    setShowQuickCreate(false);
  }, [quickTitle, quickPriority, quickWorkType, quickValueBand, quickStakes, createWorkItem]);
=======
    if (!quickTitle.trim() || quickSending) return;
    setQuickSending(true);
    setQuickNote(null); // a press that sends takes the last line down
    const outcome = await createWorkItem({
      title: quickTitle.trim(), priority: quickPriority, work_type: quickWorkType,
      ...(quickValueBand ? { value_band: quickValueBand } : {}),
      ...(quickStakes ? { stakes: quickStakes } : {}),
    });
    setQuickSending(false);
    if (!outcome.ok) {
      setQuickNote(workItemCreateNote('work item', outcome));
      return;
    }
    setQuickTitle('');
    setQuickPriority(3);
    setQuickWorkType('card');
    setQuickValueBand('');
    setQuickStakes('');
    setShowQuickCreate(false);
  }, [quickTitle, quickPriority, quickWorkType, quickValueBand, quickStakes, quickSending, createWorkItem]);
  const closeQuickCreate = () => { setShowQuickCreate(false); setQuickNote(null); };
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    if (!selectedTemplate) return;
    await createFromTemplate(selectedTemplate.template_id, templateVars);
    setSelectedTemplate(null);
    setTemplateVars({});
    setShowTemplatePicker(false);
  }, [selectedTemplate, templateVars, createFromTemplate]);
=======
    if (!selectedTemplate || templateSending) return;
    setTemplateSending(true);
    setTemplateNote(null); // the next press takes the last line down
    const outcome = await createFromTemplate(selectedTemplate.template_id, templateVars);
    setTemplateSending(false);
    if (!outcome.ok) {
      setTemplateNote(workItemCreateNote('work item', outcome));
      return;
    }
    setSelectedTemplate(null);
    setTemplateVars({});
    setShowTemplatePicker(false);
  }, [selectedTemplate, templateVars, templateSending, createFromTemplate]);
  const closeTemplatePicker = () => { setShowTemplatePicker(false); setTemplateNote(null); };
  const leaveTemplate = () => {
    if (templateSending) return;
    setSelectedTemplate(null);
    setTemplateNote(null); // its line goes with it
  };
>>>>>>> REPLACE
```

**B-3.** `ui/src/components/work/WorkBoard.tsx`, the two toolbar buttons:

```
<<<<<<< SEARCH
        <button onClick={() => setShowQuickCreate(!showQuickCreate)} style={{ ...toolbarBtn, color: '#50b0a0', borderColor: 'rgba(80,176,160,0.3)' }}>
=======
        <button onClick={() => (showQuickCreate ? closeQuickCreate() : setShowQuickCreate(true))} style={{ ...toolbarBtn, color: '#50b0a0', borderColor: 'rgba(80,176,160,0.3)' }}>
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
        <button onClick={() => setShowTemplatePicker(!showTemplatePicker)} style={{ ...toolbarBtn, color: '#9070c0', borderColor: 'rgba(144,112,192,0.3)' }}>
=======
        <button onClick={() => (showTemplatePicker ? closeTemplatePicker() : setShowTemplatePicker(true))} style={{ ...toolbarBtn, color: '#9070c0', borderColor: 'rgba(144,112,192,0.3)' }}>
>>>>>>> REPLACE
```

**B-4.** `ui/src/components/work/WorkBoard.tsx`, the quick form, six pairs:

```
<<<<<<< SEARCH
          <input value={quickTitle} onChange={e => setQuickTitle(e.target.value)}
=======
          <input value={quickTitle} readOnly={quickSending} onChange={e => setQuickTitle(e.target.value)}
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
          <select value={quickWorkType} onChange={e => setQuickWorkType(e.target.value)}
=======
          <select value={quickWorkType} disabled={quickSending} onChange={e => setQuickWorkType(e.target.value)}
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
          <select value={quickPriority} onChange={e => setQuickPriority(Number(e.target.value))}
=======
          <select value={quickPriority} disabled={quickSending} onChange={e => setQuickPriority(Number(e.target.value))}
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
          <select aria-label="Value band" value={quickValueBand} onChange={e => setQuickValueBand(e.target.value)}
=======
          <select aria-label="Value band" value={quickValueBand} disabled={quickSending} onChange={e => setQuickValueBand(e.target.value)}
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
          <select aria-label="Stakes" value={quickStakes} onChange={e => setQuickStakes(e.target.value)}
=======
          <select aria-label="Stakes" value={quickStakes} disabled={quickSending} onChange={e => setQuickStakes(e.target.value)}
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
          <button onClick={handleQuickCreate} style={{ ...toolbarBtn, color: '#50b0a0' }}>Add</button>
          <button onClick={() => setShowQuickCreate(false)} style={toolbarBtn}>&#10005;</button>
        </div>
      )}
=======
          <button onClick={handleQuickCreate}
            aria-disabled={quickSending || undefined} aria-busy={quickSending || undefined}
            style={{ ...toolbarBtn, color: '#50b0a0' }}>{quickSending ? 'Adding…' : 'Add'}</button>
          <button onClick={closeQuickCreate} style={toolbarBtn}>&#10005;</button>
        </div>
      )}
      {/* BF-1147 (#2034 F306): under the form's place, also while the form is closed. */}
      {quickNote && (
        <div role="alert" data-testid="work-board-quick-note" style={createNote}>{quickNote}</div>
      )}
>>>>>>> REPLACE
```

**B-5.** `ui/src/components/work/WorkBoard.tsx`, the template form and the notes' style, three pairs:

```
<<<<<<< SEARCH
                  onKeyDown={e => e.key === 'Enter' && handleTemplateCreate()}
=======
                  readOnly={templateSending}
                  onKeyDown={e => e.key === 'Enter' && handleTemplateCreate()}
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
              <button onClick={handleTemplateCreate} style={{ ...toolbarBtn, color: '#9070c0' }}>Create</button>
              <button onClick={() => setSelectedTemplate(null)} style={toolbarBtn}>Back</button>
              <button onClick={() => setShowTemplatePicker(false)} style={toolbarBtn}>&#10005;</button>
            </div>
          )}
        </div>
      )}
=======
              <button onClick={handleTemplateCreate}
                aria-disabled={templateSending || undefined} aria-busy={templateSending || undefined}
                style={{ ...toolbarBtn, color: '#9070c0' }}>{templateSending ? 'Creating…' : 'Create'}</button>
              <button onClick={leaveTemplate} style={toolbarBtn}>Back</button>
              <button onClick={closeTemplatePicker} style={toolbarBtn}>&#10005;</button>
            </div>
          )}
        </div>
      )}
      {templateNote && (
        <div role="alert" data-testid="work-board-template-note" style={createNote}>{templateNote}</div>
      )}
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
const blockedToggle: React.CSSProperties = {
=======
const createNote: React.CSSProperties = {
  padding: '4px 16px', fontSize: 10, color: '#f08b8b', overflowWrap: 'anywhere', flexShrink: 0,
};

const blockedToggle: React.CSSProperties = {
>>>>>>> REPLACE
```

## 4. Tests

The cases mount the real screen on the real store, the real reconciler and the real ownership read. Only `fetch` is replaced. The red results were measured on 2026-12-27 with the files of revision 0: 17 of 19 and 10 of 12 fail, as the table says. Revision 1 changes three seeds of TA-2 (S-1, D-4, D-8) and some comments, and no assertion. Revisions 2 to 4 change no block. Revision 5 adds T-6 (2 runs) to TA-2. By reading, both runs fail on that tree, so 19 of 21 fail. Revision 6 changes TB-1: each case checks right after the first press that the request went out, before it looks at what came of it. The tree before BF-1147 sends the same requests, so by reading the same 10 of 12 fail.

| Case | What it asserts | On the tree before its change |
|---|---|---|
| S-1 (2: move, assign) | the outcome of a refusal, an error, no answer and a 2xx; one read-back, after the 2xx | fails: the action returns nothing |
| D-1 (3) | the line's text for each answer, its place between toolbar and columns; the card stays | fails: no line |
| D-2 | A is refused after B was dropped and moved | fails: no line |
| D-3 | both refused: two lines in the order of the answers, the long title cut | fails: no line |
| D-4 | a new drop takes the line down; a confirmed move adds none | fails: no line |
| D-5 | Dismiss | fails: no line |
| D-6 | a drop on the card's own status asks nothing and keeps the line | fails: the ownership read is sent |
| D-7 (guard) | a draft dropped on Backlog becomes `open` | passes |
| D-8 | the card moved to Done during the drag: a drop on Done asks nothing, another column does | fails: the ownership read is sent |
| T-1 (3) | Cancel and Retry: the line in the card, under the buttons | fails: no line |
| T-2 | Reassign: the picker stays, the line under it | fails: no line |
| T-3 (guard) | a confirmed Reassign closes the picker | passes |
| T-4 | two cards: each keeps its own line, whatever the order | fails: no line |
| T-5 | the next press takes the line down; its own failure brings a new one | fails: no line |
| T-6 (2) | both lists collapsed during the wait: the failure opens the list that holds the card now, with the line, and not the other | fails: the list stays closed and there is no line |
| Q-1 (3) | a quick create not confirmed keeps all five fields; the note's text and place; ✕ takes the note down | fails: no note |
| Q-2 (guard) | a confirmed one empties and closes | passes |
| Q-3 | locked; a second press and Enter send nothing | fails: not locked |
| Q-4 | closed while it runs, then not confirmed: the note, and the words when it is opened | fails: no note |
| Q-5 | the next Add takes the note down | fails: no note |
| M-1 (2) | the same for a template; Back and ✕ take the note down | fails: no note |
| M-2 | locked; Back does nothing; closed while it runs | fails: not locked |
| M-3 (guard) | a confirmed one empties and closes | passes |
| M-4 | the next Create takes the note down | fails: no note |

### BF-1146 test files

**TA-1.** New file `ui/src/__tests__/helpers/workItemNetwork.ts`:

```ts
/* BF-1146 and BF-1147 (#2034): the vessel's work-item routes, for cases that mount a screen on the real store, the real
 * reconciler and the real ownership read. It knows these requests:
 *   POST /api/work-items, /api/work-items/{id}/transition, /api/work-items/{id}/assign, /api/work-items/from-template/{id}
 *        the answers a case planned, in the order of the requests. An answer is not bound to the change it answers, so a
 *        case plans a confirmation only for a change that the vessel can take
 *   GET  /api/work-items?..., /api/work-items/{id}, /api/work-items/{id}/owned-steps
 *        from `items`; every item is unmanaged
 *   GET  /api/agent/{id}/workspace
 *        code execution is off
 * Any other request, and a POST for which nothing is planned, gets a 404 and is kept in `unexpected`. */
import { act } from '@testing-library/react';
import { vi } from 'vitest';
import type { WorkItemView } from '../../store/types';
import { useStore, workItemReconciler } from '../../store/useStore';

export type PlannedAnswer = () => Response | Promise<Response>;

export interface WorkItemNetwork {
  readonly items: Map<string, WorkItemView>;
  readonly posts: Array<[url: string, body: unknown]>;
  readonly reads: string[];
  readonly unexpected: string[];
  /** Answers for the next POSTs, one each. */
  plan(...answers: PlannedAnswer[]): void;
  /** The next POST stays unanswered until the returned function is called. */
  hold(): (response: Response) => void;
  /** The vessel takes the change: the item is patched and served. */
  take(id: string, patch: Partial<WorkItemView>): () => Response;
}

const POST_ROUTE = /^\/api\/work-items(\/from-template\/[^/]+|\/[^/]+\/(transition|assign))?$/;
const OWNED_ROUTE = /^\/api\/work-items\/([^/?]+)\/owned-steps$/;
const ITEM_ROUTE = /^\/api\/work-items\/([^/?]+)$/;
const LIST_ROUTE = /^\/api\/work-items\?/;
const WORKSPACE_ROUTE = /^\/api\/agent\/[^/]+\/workspace$/;

export function workItem(id: string, title: string, overrides: Partial<WorkItemView> = {}): WorkItemView {
  return {
    id, title, description: '', work_type: 'task', status: 'open', priority: 3, parent_id: null, project_id: null,
    depends_on: [], assigned_to: null, created_by: 'captain', created_at: 1, updated_at: 1, due_at: null,
    estimated_tokens: 0, actual_tokens: 0, trust_requirement: 0, required_capabilities: [], tags: [], metadata: {},
    steps: [], verification: null, schedule: null, ttl_seconds: null, template_id: null, ...overrides,
  };
}

export const refusal = (status: number, detail: string) => (): Response => Response.json({ detail }, { status });
export const serverError = (): Response => new Response('Internal Server Error', { status: 500 });
export const noAnswer = (): never => { throw new TypeError('Failed to fetch'); };

/** `first` stands before `second` in the page. */
export const isBefore = (first: Element, second: Element): boolean =>
  Boolean(first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING);

/** Waits until the reconciler has no read left. */
export async function settled(): Promise<void> {
  await act(async () => { await workItemReconciler.whenIdle(); });
}

export function installWorkItemNetwork(seed: readonly WorkItemView[]): WorkItemNetwork {
  const items = new Map(seed.map(item => [item.id, item]));
  const planned: PlannedAnswer[] = [];
  const posts: Array<[string, unknown]> = [];
  const reads: string[] = [];
  const unexpected: string[] = [];

  const missing = (request: string): Response => {
    unexpected.push(request);
    return Response.json({ detail: 'not planned' }, { status: 404 });
  };

  const answerPost = (url: string, body: unknown): Response | Promise<Response> => {
    if (!POST_ROUTE.test(url)) return missing(`POST ${url}`);
    posts.push([url, body]);
    const answer = planned.shift();
    return answer ? answer() : missing(`POST ${url}`);
  };

  const answerGet = (url: string): Response => {
    reads.push(url);
    if (WORKSPACE_ROUTE.test(url)) return Response.json({ enabled: false });
    if (LIST_ROUTE.test(url)) {
      const query = new URLSearchParams(url.slice(url.indexOf('?')));
      const rows = [...items.values()].filter(item => (
        (query.get('status') === null || item.status === query.get('status'))
        && (query.get('assigned_to') === null || item.assigned_to === query.get('assigned_to'))
      ));
      return Response.json({ work_items: rows, count: rows.length });
    }
    const owned = OWNED_ROUTE.exec(url)?.[1];
    if (owned !== undefined && items.has(owned)) {
      return Response.json({
        version: 1, mode: 'unmanaged', parent_id: owned, requested_item_id: owned, reference: null, rows: [],
        previous_cursor: null, next_cursor: null, recovery: [], finalization: 'none',
      });
    }
    const item = items.get(ITEM_ROUTE.exec(url)?.[1] ?? '');
    return item ? Response.json({ work_item: item }) : missing(`GET ${url}`);
  };

  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => (
    init?.method === 'POST'
      ? answerPost(String(input), JSON.parse(String(init.body)))
      : answerGet(String(input))
  )));
  // The store logs each request that failed. Only that log is taken away; any other error is printed.
  const print = console.error;
  vi.spyOn(console, 'error').mockImplementation((...args: unknown[]) => {
    if (!String(args[0]).startsWith('Work item request failed')) print(...args);
  });
  useStore.setState({
    workItems: [...items.values()], workBookings: [], bookableResources: [], workTemplates: [], scheduledTasks: [],
    agents: new Map(), workItemReadStates: new Map(),
  });

  return {
    items, posts, reads, unexpected,
    plan: (...answers) => { planned.push(...answers); },
    hold: () => {
      let release!: (response: Response) => void;
      const answer = new Promise<Response>((resolve) => { release = resolve; });
      planned.push(() => answer);
      return response => release(response);
    },
    take: (id, patch) => () => {
      const next = { ...items.get(id)!, ...patch };
      items.set(id, next);
      return Response.json({ work_item: next });
    },
  };
}
```

**TA-2.** New file `ui/src/__tests__/workItemChanges.bf1146.test.tsx`:

```tsx
/** BF-1146 (#2034 F308): a change of a work item that the vessel does not confirm is said on the screen it was asked from. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import { ProfileWorkTab } from '../components/profile/ProfileWorkTab';
import WorkBoard from '../components/work/WorkBoard';
import type { BookableResourceView, WorkItemView } from '../store/types';
import { useStore } from '../store/useStore';
import {
  installWorkItemNetwork, isBefore, noAnswer, refusal, serverError, settled, workItem,
  type PlannedAnswer, type WorkItemNetwork,
} from './helpers/workItemNetwork';

const REASON = 'Work item not found or invalid transition';

let net: WorkItemNetwork;

afterEach(async () => {
  await settled();
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  useStore.setState(useStore.getInitialState(), true);
  expect(net.unexpected).toEqual([]);
});

describe('BF-1146 the store says how a change went', () => {
  it.each([
    ['moveWorkItem', '/api/work-items/alpha/transition', { status: 'done' }, 'done'],
    ['assignWorkItem', '/api/work-items/alpha/assign', { resource_id: 'laforge' }, 'laforge'],
  ] as const)('S-1 %s returns its outcome, and reads the item back only when it was taken', async (action, url, body, argument) => {
    net = installWorkItemNetwork([workItem('alpha', 'Alpha', { work_type: 'card' })]); // an open card can go to done
    net.plan(refusal(404, REASON), serverError, noAnswer, net.take('alpha', {}));
    const change = () => useStore.getState()[action]('alpha', argument);

    await expect(change()).resolves.toEqual({ ok: false, status: 404, detail: REASON });
    await expect(change()).resolves.toEqual({ ok: false, status: 500, detail: null });
    await expect(change()).resolves.toEqual({ ok: false, status: null, detail: null });
    await expect(change()).resolves.toEqual({ ok: true });

    expect(net.posts).toEqual(Array.from({ length: 4 }, () => [url, body]));
    await settled();
    expect(net.reads).toEqual(['/api/work-items/alpha']);
  });
});

describe('BF-1146 a card dropped on the Work Board', () => {
  const NOTES = 'work-board-move-notes';

  async function mountBoard(...items: WorkItemView[]): Promise<void> {
    net = installWorkItemNetwork(items);
    render(<WorkBoard />);
    await settled();
  }

  const column = (label: string): HTMLElement => screen.getByText(label).parentElement!.parentElement!;

  function expectIn(label: string, title: string): void {
    expect(within(column(label)).getByText(title)).toBeInTheDocument();
  }

  /** Picks a card up; the returned function drops it on a column. */
  function startDrag(title: string): (label: string) => void {
    const card = screen.getByText(title).closest('[draggable="true"]') as HTMLElement;
    const data = new Map<string, string>();
    const dataTransfer = {
      setData: (type: string, value: string) => { data.set(type, value); },
      getData: (type: string) => data.get(type) ?? '',
    };
    fireEvent.dragStart(card, { dataTransfer });
    return (label) => {
      fireEvent.drop(column(label), { dataTransfer });
      if (card.isConnected) fireEvent.dragEnd(card, { dataTransfer });
    };
  }

  const dragTo = (title: string, label: string): void => startDrag(title)(label);
  const lines = (): Array<string | null> => Array.from(screen.getByTestId(NOTES).children, line => line.textContent);
  const unmoved = (title: string, label: string): string =>
    `The vessel did not confirm the move of "${title}" to ${label} (404: ${REASON}).`;

  it.each([
    ['an error with a reason', refusal(404, REASON), unmoved('Alpha', 'REVIEW')],
    ['an error with no reason', serverError,
      'The vessel did not confirm the move of "Alpha" to REVIEW (500). It may still have been made.'],
    ['no answer', noAnswer, 'No answer from the vessel for the move of "Alpha" to REVIEW. It may still have been made.'],
  ] as Array<[string, PlannedAnswer, string]>)('D-1 a move that is not confirmed says so: %s', async (_name, answer, text) => {
    await mountBoard(workItem('alpha', 'Alpha'));
    net.plan(answer);
    dragTo('Alpha', 'REVIEW');

    const alert = await screen.findByRole('alert');
    expect(screen.getByTestId(NOTES)).toBe(alert);
    expect(lines()).toEqual([text]);
    expect(isBefore(screen.getByText('CREW WORK BOARD'), alert)).toBe(true);
    expect(isBefore(alert, screen.getByText('BACKLOG'))).toBe(true);
    expect(net.posts).toEqual([['/api/work-items/alpha/transition', { status: 'review' }]]);
    expectIn('BACKLOG', 'Alpha');
  });

  it('D-2 a refusal that comes after he dropped another card is shown, and the other move stands', async () => {
    await mountBoard(workItem('alpha', 'Alpha'), workItem('bravo', 'Bravo', { status: 'in_progress' }));
    const answerAlpha = net.hold();
    net.plan(net.take('bravo', { status: 'done' }));
    dragTo('Alpha', 'REVIEW');
    await waitFor(() => expect(net.posts).toHaveLength(1));
    dragTo('Bravo', 'DONE');
    await waitFor(() => expectIn('DONE', 'Bravo'));
    expect(screen.queryByTestId(NOTES)).toBeNull();

    answerAlpha(refusal(404, REASON)());
    await screen.findByTestId(NOTES);
    expect(lines()).toEqual([unmoved('Alpha', 'REVIEW')]);
    expectIn('BACKLOG', 'Alpha');
    expectIn('DONE', 'Bravo');
  });

  it('D-3 two refused moves have a line each, in the order of their answers', async () => {
    const bravo = 'Bravo: inspect every plasma relay on deck 12';
    await mountBoard(workItem('alpha', 'Alpha'), workItem('bravo', bravo));
    const answerAlpha = net.hold();
    const answerBravo = net.hold();
    dragTo('Alpha', 'REVIEW');
    await waitFor(() => expect(net.posts).toHaveLength(1));
    dragTo(bravo, 'READY');
    await waitFor(() => expect(net.posts).toHaveLength(2));

    answerBravo(refusal(404, REASON)());
    await screen.findByTestId(NOTES);
    answerAlpha(refusal(404, REASON)());
    await waitFor(() => expect(lines()).toHaveLength(2));
    expect(lines()).toEqual([unmoved('Bravo: inspect every plasma re\u2026', 'READY'), unmoved('Alpha', 'REVIEW')]);
  });

  it('D-4 the next drop takes the line down, and a confirmed move adds none', async () => {
    await mountBoard(workItem('alpha', 'Alpha', { work_type: 'card' })); // an open card can go to done, an open task cannot
    net.plan(refusal(404, REASON));
    dragTo('Alpha', 'REVIEW');
    await screen.findByTestId(NOTES);

    const answer = net.hold();
    dragTo('Alpha', 'DONE');
    expect(screen.queryByTestId(NOTES)).toBeNull();
    await waitFor(() => expect(net.posts).toHaveLength(2));
    answer(net.take('alpha', { status: 'done' })());
    await waitFor(() => expectIn('DONE', 'Alpha'));
    expect(screen.queryByTestId(NOTES)).toBeNull();
  });

  it('D-5 Dismiss removes the line', async () => {
    await mountBoard(workItem('alpha', 'Alpha'));
    net.plan(refusal(404, REASON));
    dragTo('Alpha', 'REVIEW');
    await screen.findByTestId(NOTES);
    fireEvent.click(screen.getByRole('button', { name: 'Dismiss' }));
    expect(screen.queryByTestId(NOTES)).toBeNull();
  });

  it('D-6 a drop on the status the card has asks nothing and leaves the line alone', async () => {
    await mountBoard(workItem('alpha', 'Alpha'));
    const before = net.reads.length;
    dragTo('Alpha', 'BACKLOG');
    expect(net.reads).toHaveLength(before);
    expect(net.posts).toEqual([]);

    net.plan(refusal(404, REASON));
    dragTo('Alpha', 'REVIEW');
    await screen.findByTestId(NOTES);
    const asked = net.reads.length;
    dragTo('Alpha', 'BACKLOG');
    expect(net.reads).toHaveLength(asked);
    expect(net.posts).toHaveLength(1);
    expect(lines()).toEqual([unmoved('Alpha', 'REVIEW')]);
  });

  it('D-7 a draft dropped on Backlog becomes open', async () => {
    await mountBoard(workItem('alpha', 'Alpha', { status: 'draft', work_type: 'card' }));
    net.plan(net.take('alpha', { status: 'open' }));
    dragTo('Alpha', 'BACKLOG');
    await waitFor(() => expect(useStore.getState().workItems?.[0].status).toBe('open'));
    expect(net.posts).toEqual([['/api/work-items/alpha/transition', { status: 'open' }]]);
  });

  it('D-8 a card that moved while he dragged it is judged by the status it has now', async () => {
    const alpha = workItem('alpha', 'Alpha', { work_type: 'card' });
    await mountBoard(alpha);
    const drop = startDrag('Alpha');
    act(() => {
      const done = { ...alpha, status: 'done', updated_at: 2 };
      net.items.set('alpha', done);
      useStore.getState().applyWorkItemRecords([done]);
    });
    expectIn('DONE', 'Alpha');
    const before = net.reads.length;
    drop('DONE');
    expect(net.reads).toHaveLength(before);
    expect(net.posts).toEqual([]);

    net.plan(refusal(404, REASON));
    dragTo('Alpha', 'IN PROGRESS');
    await screen.findByTestId(NOTES);
    expect(lines()).toEqual([unmoved('Alpha', 'IN PROGRESS')]);
    expectIn('DONE', 'Alpha');
  });
});

describe("BF-1146 the Work tab's Cancel, Retry and Reassign", () => {
  const WORF: BookableResourceView = {
    resource_id: 'worf', resource_type: 'crew', agent_type: 'SecurityAgent', callsign: 'Worf', capacity: 1, calendar_id: null,
    department: 'Security', characteristics: [], display_on_board: true, active: true,
  };
  const LAFORGE: BookableResourceView = { ...WORF, resource_id: 'laforge', agent_type: 'EngineeringAgent', callsign: 'LaForge' };
  const failed = (id: string, title: string): WorkItemView => workItem(id, title, { status: 'failed', assigned_to: 'worf' });

  async function mountTab(...items: WorkItemView[]): Promise<void> {
    net = installWorkItemNetwork(items);
    useStore.setState({ bookableResources: [WORF, LAFORGE] });
    render(<ProfileWorkTab agentId="worf" />);
    await settled();
  }

  // Title, its group, the header row, the card.
  const cardOf = (title: string): HTMLElement => screen.getByText(title).parentElement!.parentElement!.parentElement!;
  const button = (title: string, name: string): HTMLElement => within(cardOf(title)).getByRole('button', { name });
  const press = (title: string, name: string): void => { fireEvent.click(button(title, name)); };
  const lineOf = (title: string): string | null => within(cardOf(title)).queryByRole('alert')?.textContent ?? null;

  it.each([
    ['Cancel', 'an error with a reason', refusal(404, REASON), 'cancelled',
      `The vessel did not confirm the cancellation (404: ${REASON}).`],
    ['Retry', 'an error with a reason', refusal(404, REASON), 'open', `The vessel did not confirm the retry (404: ${REASON}).`],
    ['Cancel', 'no answer', noAnswer, 'cancelled',
      'No answer from the vessel for the cancellation. It may still have been made.'],
  ] as Array<[string, string, PlannedAnswer, string, string]>)('T-1 %s that is not confirmed says so in the card: %s', async (name, _answer, answer, status, text) => {
    await mountTab(failed('alpha', 'Alpha'));
    net.plan(answer);
    press('Alpha', name);

    const line = await within(cardOf('Alpha')).findByRole('alert');
    expect(line.textContent).toBe(text);
    expect(isBefore(button('Alpha', 'Retry'), line)).toBe(true);
    expect(net.posts).toEqual([['/api/work-items/alpha/transition', { status }]]);
  });

  it('T-2 a reassignment that is not confirmed keeps the picker and says so under it', async () => {
    await mountTab(failed('alpha', 'Alpha'));
    press('Alpha', 'Reassign');
    fireEvent.click(await within(cardOf('Alpha')).findByRole('button', { name: 'LaForge' }));
    // Nothing was planned before the press, so the plan follows the ownership read that comes first.
    net.plan(refusal(400, 'Assignment failed (ineligible or no capacity)'));

    const line = await within(cardOf('Alpha')).findByRole('alert');
    expect(line.textContent)
      .toBe('The vessel did not confirm the reassignment to LaForge (400: Assignment failed (ineligible or no capacity)).');
    expect(isBefore(button('Alpha', 'LaForge'), line)).toBe(true);
    expect(net.posts).toEqual([['/api/work-items/alpha/assign', { resource_id: 'laforge' }]]);
  });

  it('T-3 a confirmed reassignment closes the picker', async () => {
    await mountTab(failed('alpha', 'Alpha'));
    press('Alpha', 'Reassign');
    const pick = await within(cardOf('Alpha')).findByRole('button', { name: 'LaForge' });
    // The vessel can take it only when it no longer holds the assignment that the page last read.
    net.plan(() => Response.json({ booking: {} }));
    fireEvent.click(pick);
    await waitFor(() => expect(within(cardOf('Alpha')).queryByRole('button', { name: 'LaForge' })).toBeNull());
    expect(net.posts).toHaveLength(1);
    expect(lineOf('Alpha')).toBeNull();
  });

  it('T-4 each card keeps its own line, whatever the order of the answers', async () => {
    await mountTab(failed('alpha', 'Alpha'), failed('bravo', 'Bravo'));
    const answerAlpha = net.hold();
    press('Alpha', 'Cancel');
    await waitFor(() => expect(net.posts).toHaveLength(1));
    net.plan(refusal(404, REASON));
    press('Bravo', 'Retry');
    await within(cardOf('Bravo')).findByRole('alert');
    expect(lineOf('Alpha')).toBeNull();

    answerAlpha(refusal(404, REASON)());
    await within(cardOf('Alpha')).findByRole('alert');
    expect(lineOf('Alpha')).toBe(`The vessel did not confirm the cancellation (404: ${REASON}).`);
    expect(lineOf('Bravo')).toBe(`The vessel did not confirm the retry (404: ${REASON}).`);

    net.hold();
    press('Bravo', 'Retry');
    await waitFor(() => expect(net.posts).toHaveLength(3));
    expect(lineOf('Bravo')).toBeNull();
    expect(lineOf('Alpha')).toBe(`The vessel did not confirm the cancellation (404: ${REASON}).`);
  });

  it('T-5 the next press takes the line down, and its own failure brings a new one', async () => {
    await mountTab(failed('alpha', 'Alpha'));
    net.plan(refusal(404, REASON));
    press('Alpha', 'Retry');
    await within(cardOf('Alpha')).findByRole('alert');

    const answer = net.hold();
    press('Alpha', 'Retry');
    await waitFor(() => expect(net.posts).toHaveLength(2));
    expect(lineOf('Alpha')).toBeNull();
    answer(serverError());
    await within(cardOf('Alpha')).findByRole('alert');
    expect(lineOf('Alpha')).toBe('The vessel did not confirm the retry (500). It may still have been made.');
  });

  it.each([
    ['is still in Blocked / Failed', null, 'Bravo', 'Charlie'],
    ['went on to Active meanwhile', 'in_progress', 'Charlie', 'Bravo'],
  ] as Array<[string, string | null, string, string]>)('T-6 a failure opens the collapsed list that holds the card, and no other: the item %s', async (_name, movedTo, beside, hidden) => {
    const alpha = workItem('alpha', 'Alpha', { status: 'blocked', assigned_to: 'worf' });
    await mountTab(alpha, failed('bravo', 'Bravo'), workItem('charlie', 'Charlie', { assigned_to: 'worf' }));
    const answer = net.hold();
    press('Alpha', 'Cancel');
    await waitFor(() => expect(net.posts).toHaveLength(1));
    fireEvent.click(screen.getByText(/^Active Work/));
    fireEvent.click(screen.getByText(/^Blocked \/ Failed/));
    if (movedTo !== null) {
      act(() => {
        const moved = { ...alpha, status: movedTo, updated_at: 2 };
        net.items.set('alpha', moved);
        useStore.getState().applyWorkItemRecords([moved]);
      });
    }
    for (const title of ['Alpha', 'Bravo', 'Charlie']) expect(screen.queryByText(title)).toBeNull();

    answer(serverError());
    await screen.findByText('Alpha');
    expect(lineOf('Alpha')).toBe('The vessel did not confirm the cancellation (500). It may still have been made.');
    expect(screen.getByText(beside)).toBeInTheDocument();
    expect(screen.queryByText(hidden)).toBeNull();
  });
});
```

**TA-3.** `ui/src/__tests__/ad1192OwnedWorkSurfaces.test.tsx`. The mocks are never called there; only the type check sees the change.

```
<<<<<<< SEARCH
const moveWorkItem = vi.fn(async () => {});
const assignWorkItem = vi.fn(async () => {});
=======
const moveWorkItem = vi.fn(async () => ({ ok: true as const }));
const assignWorkItem = vi.fn(async () => ({ ok: true as const }));
>>>>>>> REPLACE
```

### BF-1147 test files

**TB-1.** New file `ui/src/__tests__/WorkBoard.createForms.bf1147.test.tsx`:

```tsx
/** BF-1147 (#2034 F306): the Work Board's create forms keep what he typed until the vessel confirms the create. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';

import WorkBoard from '../components/work/WorkBoard';
import type { WorkItemTemplateView } from '../store/types';
import { useStore } from '../store/useStore';
import {
  installWorkItemNetwork, isBefore, noAnswer, refusal, serverError, settled, type PlannedAnswer, type WorkItemNetwork,
} from './helpers/workItemNetwork';

const WEEKLY: WorkItemTemplateView = {
  template_id: 'tpl-weekly', name: 'Weekly report', description: '', work_type: 'task', title_pattern: 'Weekly report',
  category: 'ops', estimated_tokens: 0, default_priority: 3, tags: [], default_steps: [], variables: ['topic'], ttl_seconds: null,
};
const CLOSE = '\u2715';
const NO_ANSWER = 'Creating the work item got no answer from the vessel. The work item may still have been created. What you typed is kept.';
const created = (): Response => Response.json({ work_item: {} });
const press = (text: string): void => { fireEvent.click(screen.getByText(text)); };
const type = (field: HTMLElement, value: string): void => { fireEvent.change(field, { target: { value } }); };

let net: WorkItemNetwork;

beforeEach(async () => {
  net = installWorkItemNetwork([]);
  useStore.setState({ workTemplates: [WEEKLY] });
  render(<WorkBoard />);
  await settled();
});

afterEach(async () => {
  await settled();
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  useStore.setState(useStore.getInitialState(), true);
  expect(net.unexpected).toEqual([]);
});

describe('BF-1147 Quick Create', () => {
  const NOTE = 'work-board-quick-note';
  const UNAVAILABLE = refusal(503, 'Workforce engine not enabled');
  const UNAVAILABLE_TEXT = 'The vessel did not confirm that the work item was created (503: Workforce engine not enabled). What you typed is kept.';
  const BODY = { title: 'Seal the breach', priority: 1, work_type: 'task', value_band: 'critical', stakes: 'severe' };
  const title = () => screen.getByPlaceholderText('Card title...');

  function typeCard(): void {
    press('+ Quick Create');
    type(title(), 'Seal the breach');
    type(screen.getByDisplayValue('card'), 'task');
    type(screen.getByDisplayValue('P3'), '1');
    type(screen.getByLabelText('Value band'), 'critical');
    type(screen.getByLabelText('Stakes'), 'severe');
  }

  function expectTyped(): void {
    expect(title()).toHaveValue('Seal the breach');
    expect(screen.getByDisplayValue('task')).toBeInTheDocument();
    expect(screen.getByDisplayValue('P1')).toBeInTheDocument();
    expect(screen.getByLabelText('Value band')).toHaveValue('critical');
    expect(screen.getByLabelText('Stakes')).toHaveValue('severe');
  }

  /** The premise: the press sent this one request. The network records it before the press returns. */
  function expectSent(): void {
    expect(net.posts).toEqual([['/api/work-items', BODY]]);
  }

  function expectClosed(): void {
    expect(screen.queryByPlaceholderText('Card title...')).toBeNull();
  }

  it.each([
    ['an error with a reason', UNAVAILABLE, UNAVAILABLE_TEXT],
    ['an error with no reason', serverError,
      'The vessel did not confirm that the work item was created (500). The work item may still have been created. What you typed is kept.'],
    ['no answer', noAnswer, NO_ANSWER],
  ] as Array<[string, PlannedAnswer, string]>)('Q-1 a create that is not confirmed keeps the form and says why: %s', async (_name, answer, text) => {
    net.plan(answer);
    typeCard();
    press('Add');
    expectSent();

    const note = await screen.findByTestId(NOTE);
    expect(note.textContent).toBe(text);
    expect(note).toHaveAttribute('role', 'alert');
    expect(isBefore(title(), note)).toBe(true);
    expect(isBefore(note, screen.getByText('BACKLOG'))).toBe(true);
    expectTyped();
    expect(screen.getByText('Add')).not.toHaveAttribute('aria-busy');

    press(CLOSE);
    expectClosed();
    expect(screen.queryByTestId(NOTE)).toBeNull();
    press('+ Quick Create');
    expectTyped();
  });

  it('Q-2 a confirmed create empties and closes the form', async () => {
    net.plan(created);
    typeCard();
    press('Add');
    expectSent();
    await waitFor(expectClosed);
    expect(screen.queryByTestId(NOTE)).toBeNull();
    press('+ Quick Create');
    expect(title()).toHaveValue('');
    expect(screen.getByDisplayValue('card')).toBeInTheDocument();
    expect(screen.getByDisplayValue('P3')).toBeInTheDocument();
    expect(screen.getByLabelText('Value band')).toHaveValue('');
    expect(screen.getByLabelText('Stakes')).toHaveValue('');
  });

  it('Q-3 while a create runs the form is locked, and a second press or Enter sends nothing', async () => {
    const answer = net.hold();
    typeCard();
    const add = screen.getByText('Add');
    fireEvent.click(add);
    expect(net.posts).toHaveLength(1);
    expect(add).toHaveAttribute('aria-busy', 'true');
    expect(add).toHaveAttribute('aria-disabled', 'true');
    expect(add.textContent).toBe('Adding\u2026');
    expect(title()).toHaveAttribute('readonly');
    expect(screen.getByDisplayValue('task')).toBeDisabled();
    expect(screen.getByDisplayValue('P1')).toBeDisabled();
    expect(screen.getByLabelText('Value band')).toBeDisabled();
    expect(screen.getByLabelText('Stakes')).toBeDisabled();

    fireEvent.click(add);
    fireEvent.keyDown(title(), { key: 'Enter' });
    expect(net.posts).toHaveLength(1);
    answer(created());
    await waitFor(expectClosed);
  });

  it('Q-4 a create that fails after he closed the form says so, and the form still holds his words', async () => {
    const answer = net.hold();
    typeCard();
    press('Add');
    expectSent();
    press(CLOSE);
    expectClosed();
    answer(UNAVAILABLE());

    expect((await screen.findByTestId(NOTE)).textContent).toBe(UNAVAILABLE_TEXT);
    expectClosed();
    press('+ Quick Create');
    expectTyped();
    expect(screen.getByTestId(NOTE)).toBeInTheDocument();
    press('+ Quick Create');
    expectClosed();
    expect(screen.queryByTestId(NOTE)).toBeNull();
  });

  it('Q-5 the next Add takes the note down', async () => {
    net.plan(UNAVAILABLE);
    typeCard();
    press('Add');
    expectSent();
    await screen.findByTestId(NOTE);
    const answer = net.hold();
    press('Add');
    expect(net.posts).toHaveLength(2);
    expect(screen.queryByTestId(NOTE)).toBeNull();
    answer(created());
    await waitFor(expectClosed);
  });
});

describe('BF-1147 From Template', () => {
  const NOTE = 'work-board-template-note';
  const GONE = refusal(404, "Template 'tpl-weekly' not found");
  const GONE_TEXT = "The vessel did not confirm that the work item was created (404: Template 'tpl-weekly' not found). What you typed is kept.";
  const topic = () => screen.getByPlaceholderText('topic');

  function typeTopic(): void {
    press('From Template');
    press('Weekly report');
    type(topic(), 'Q3');
  }

  /** The premise: the press sent this one request. The network records it before the press returns. */
  function expectSent(): void {
    expect(net.posts).toEqual([['/api/work-items/from-template/tpl-weekly', { variables: { topic: 'Q3' }, overrides: {} }]]);
  }

  function expectLeft(): void {
    expect(screen.queryByPlaceholderText('topic')).toBeNull();
  }

  it.each([
    ['an error with a reason, then Back', GONE, GONE_TEXT, 'Back'],
    ['no answer, then the close button', noAnswer, NO_ANSWER, CLOSE],
  ] as Array<[string, PlannedAnswer, string, string]>)('M-1 a create that is not confirmed keeps the form and says why: %s', async (_name, answer, text, leave) => {
    net.plan(answer);
    typeTopic();
    press('Create');
    expectSent();

    const note = await screen.findByTestId(NOTE);
    expect(note.textContent).toBe(text);
    expect(note).toHaveAttribute('role', 'alert');
    expect(isBefore(topic(), note)).toBe(true);
    expect(isBefore(note, screen.getByText('BACKLOG'))).toBe(true);
    expect(topic()).toHaveValue('Q3');
    expect(screen.getByText('Create')).not.toHaveAttribute('aria-busy');

    press(leave);
    expectLeft();
    expect(screen.queryByTestId(NOTE)).toBeNull();
  });

  it('M-2 while a create runs the form is locked; closed, it still says that the create failed', async () => {
    const answer = net.hold();
    typeTopic();
    const create = screen.getByText('Create');
    fireEvent.click(create);
    expect(net.posts).toHaveLength(1);
    expect(create).toHaveAttribute('aria-busy', 'true');
    expect(create).toHaveAttribute('aria-disabled', 'true');
    expect(create.textContent).toBe('Creating\u2026');
    expect(topic()).toHaveAttribute('readonly');
    fireEvent.click(create);
    fireEvent.keyDown(topic(), { key: 'Enter' });
    expect(net.posts).toHaveLength(1);
    press('Back');
    expect(topic()).toHaveValue('Q3');

    press(CLOSE);
    expectLeft();
    answer(GONE());
    expect((await screen.findByTestId(NOTE)).textContent).toBe(GONE_TEXT);
    press('From Template');
    expect(topic()).toHaveValue('Q3');
    expect(screen.getByTestId(NOTE)).toBeInTheDocument();
    press('From Template');
    expectLeft();
    expect(screen.queryByTestId(NOTE)).toBeNull();
  });

  it('M-3 a confirmed create empties and closes the form', async () => {
    net.plan(created);
    typeTopic();
    press('Create');
    expectSent();
    await waitFor(expectLeft);
    expect(screen.queryByTestId(NOTE)).toBeNull();
    press('From Template');
    press('Weekly report');
    expect(topic()).toHaveValue('');
  });

  it('M-4 the next Create takes the note down', async () => {
    net.plan(GONE);
    typeTopic();
    press('Create');
    expectSent();
    await screen.findByTestId(NOTE);
    const answer = net.hold();
    press('Create');
    expect(net.posts).toHaveLength(2);
    expect(screen.queryByTestId(NOTE)).toBeNull();
    answer(created());
    await waitFor(expectLeft);
  });
});
```

**TB-2.** `ui/src/__tests__/WorkBoard.ad1321.test.tsx`. Its create mock returned nothing, and the form now reads the outcome.

```
<<<<<<< SEARCH
  state.createWorkItem.mockReset();
=======
  state.createWorkItem.mockReset().mockResolvedValue({ ok: true });
>>>>>>> REPLACE
```

## 5. Enumeration

All searches at the anchor tree, by Grep, over `ui` without `node_modules` and `dist`.

| Signature or name | Places | After |
|---|---|---|
| `moveWorkItem` | ST:1081, 3041; PW:54, 257, 260; WB:244, 440, 449 | outcome returned and read |
| `assignWorkItem` | ST:1082, 3054; PW:55, 269; WB:247 (read from the store and not used) | outcome returned; PW reads it; WB:247 unchanged |
| `createWorkItem` | ST:1083, 3087; PW:56, 122, 132; WB:245, 478, 489 | type renamed; WB reads it; PW unchanged |
| `createFromTemplate` | ST:1089, 3109; PW:58, 137, 139; WB:248, 499, 503 | the same |
| `sendWorkItemCreate`, `WorkItemCreateOutcome`, `WorkItemCreateFailure` | WF:51-85; ST:49, 1083, 1089, 3087, 3109 | renamed; no test names them |
| `workItemCreateNote` | WF:85; PW:11, 131, 138 | also WB (B-1) |
| `/transition` and `/assign` in the UI | ST:3043, 3056; `WorkBoard.test.ts:160, 170` | the same requests |

**Tests that touch these actions**

| Test | Fate | Why |
|---|---|---|
| `workItemReconciliation.test.ts:1433-1447` | kept | a 2xx reads back, a refusal does not and is logged |
| `WorkBoard.test.ts:156-184, 236-247`; `ProfileWorkTab.test.ts:75-85, 107-120` | kept | they check the requests |
| `ProfileWorkTab.create.test.tsx` (W-C1 to W-T2) | kept | the Work tab's forms do not change |
| `ad1192OwnedWorkSurfaces` | kept, mock changed (TA-3) | a type only |
| `WorkBoard.ad1321` | kept, mock changed (TB-2) | the form reads the outcome |
| `WorkBoard.bf332`, `WorkBoard.bf604` | kept | their mocks are never called |
| `singleEntry.guard.ad1308` (Run D) | kept | it reads ST, WF, WB and PW as source text through `import.meta.glob` (`:9-12`). It looks for `openAgentProfile`, `openGroupChatThread` and `openWardRoom` (`:17-18`), and no block writes one of these names |

## 6. Mutation table

46 rows. Rows 43 to 46 came with revision 5 and belong to BF-1146. Each `old` is one line, or a part of one, and occurs once in its file on the final tree. "(none)" removes the line or the part. Killers are by reading. A named case fails with its row applied, and others may fail too. A case with several runs is named without a label only when all its runs fail. Report a survivor to the Architect and do not weaken a test. A red that comes from a transform error is not a kill. Each row was read against `strict` (`ui/tsconfig.json:14`) and keeps the types. If one does not, that is a fault of the row: report it. `\|` stands for `|`.

| Row | Part | File | `old` | `new` | Killed by |
|---|---|---|---|---|---|
| 1 | 1146 | ST | `if (outcome.ok) workItemReconciler.invalidate(itemId);` | (none) | S-1, D-2, D-4, D-7 |
| 2 | 1146 | ST | the same line as row 1 | `workItemReconciler.invalidate(itemId);` | S-1 |
| 3 | 1146 | WF | ``if (outcome.status === null) return `No answer from the vessel for ${change}. It may still have been made.`;`` | (none) | D-1 [no answer], T-1 [Cancel, no answer] |
| 4 | 1146 | WF | `const uncertain = outcome.detail ? '' : ' It may still have been made.';` | `const uncertain = '';` | D-1 [no reason], T-5 |
| 5 | 1146 | WB | `if (item.status === col.targetStatus) return;` | (none) | D-6, D-8 |
| 6 | 1146 | WB | the same line as row 5 | `if (col.statuses.includes(item.status)) return;` | D-7 |
| 7 | 1146 | WB | `setMoveNotes([]);` | (none) | D-4 |
| 8 | 1146 | WB | `setMoveNotes(notes => [...notes, note]);` | `setMoveNotes([note]);` | D-3 |
| 9 | 1146 | WB | `if (outcome.ok) return;` | `if (outcome.ok) { setMoveNotes(notes => [...notes, 'confirmed']); return; }` | D-2, D-4 |
| 10 | 1146 | WB | `const shortTitle = (title: string): string => (title.length > 30 ? title.slice(0, 30) + '\u2026' : title);` | `const shortTitle = (title: string): string => title;` | D-3 |
| 11 | 1146 | WB | `role="alert" data-testid="work-board-move-notes"` | `data-testid="work-board-move-notes"` | D-1 |
| 12 | 1146 | WB | `onClick={() => setMoveNotes([])}` | `onClick={() => {}}` | D-5 |
| 13 | 1146 | PW | `setChangeNotes(notes => ({ ...notes, [item.id]: null }));` | (none) | T-4, T-5 |
| 14 | 1146 | PW | the same line as row 13 | `setChangeNotes({});` | T-4 |
| 15 | 1146 | PW | `setChangeNotes(notes => ({ ...notes, [item.id]: workItemChangeNote(change, outcome) }));` | `setChangeNotes({ [item.id]: workItemChangeNote(change, outcome) });` | T-4 |
| 16 | 1146 | PW | `if (outcome.ok) onConfirmed?.();` | `if (outcome.ok) void 0;` | T-3 |
| 17 | 1146 | PW | `() => assignWorkItem(item.id, a.resource_id),` | `() => { setReassignItem(null); return assignWorkItem(item.id, a.resource_id); },` | T-2 |
| 18 | 1146 | PW | `{changeNotes[item.id] && (` | `{changeNotes[myItems[0].id] && (` | T-4 |
| 19 | 1147 | WB | `if (!quickTitle.trim() \|\| quickSending) return;` | `if (!quickTitle.trim()) return;` | Q-3 |
| 20 | 1147 | WB | `setQuickSending(true);` | (none) | Q-3 |
| 21 | 1147 | WB | `setQuickSending(false);` | (none) | Q-1, Q-5 |
| 22 | 1147 | WB | `setQuickNote(null); // a press that sends takes the last line down` | (none) | Q-5 |
| 23 | 1147 | WB | `setQuickNote(workItemCreateNote('work item', outcome));` | (none) | Q-1, Q-4, Q-5 |
| 24 | 1147 | WB | `const closeQuickCreate = () => { setShowQuickCreate(false); setQuickNote(null); };` | `const closeQuickCreate = () => { setShowQuickCreate(false); };` | Q-1, Q-4 |
| 25 | 1147 | WB | `readOnly={quickSending}` | (none) | Q-3 |
| 26 | 1147 | WB | `<select value={quickWorkType} disabled={quickSending}` | `<select value={quickWorkType}` | Q-3 |
| 27 | 1147 | WB | `<select value={quickPriority} disabled={quickSending}` | `<select value={quickPriority}` | Q-3 |
| 28 | 1147 | WB | `value={quickValueBand} disabled={quickSending}` | `value={quickValueBand}` | Q-3 |
| 29 | 1147 | WB | `value={quickStakes} disabled={quickSending}` | `value={quickStakes}` | Q-3 |
| 30 | 1147 | WB | `if (!selectedTemplate \|\| templateSending) return;` | `if (!selectedTemplate) return;` | M-2 |
| 31 | 1147 | WB | `setTemplateSending(true);` | (none) | M-2 |
| 32 | 1147 | WB | `setTemplateSending(false);` | (none) | M-1, M-4 |
| 33 | 1147 | WB | `setTemplateNote(null); // the next press takes the last line down` | (none) | M-4 |
| 34 | 1147 | WB | `setTemplateNote(workItemCreateNote('work item', outcome));` | (none) | M-1, M-2, M-4 |
| 35 | 1147 | WB | `const closeTemplatePicker = () => { setShowTemplatePicker(false); setTemplateNote(null); };` | `const closeTemplatePicker = () => { setShowTemplatePicker(false); };` | M-1 [no answer], M-2 |
| 36 | 1147 | WB | `if (templateSending) return;` | (none) | M-2 |
| 37 | 1147 | WB | `setTemplateNote(null); // its line goes with it` | (none) | M-1 [an error] |
| 38 | 1147 | WB | `readOnly={templateSending}` | (none) | M-2 |
| 39 | 1147 | WB | `onClick={() => (showQuickCreate ? closeQuickCreate() : setShowQuickCreate(true))}` | `onClick={() => setShowQuickCreate(!showQuickCreate)}` | Q-4 |
| 40 | 1147 | WB | `onClick={() => (showTemplatePicker ? closeTemplatePicker() : setShowTemplatePicker(true))}` | `onClick={() => setShowTemplatePicker(!showTemplatePicker)}` | M-2 |
| 41 | 1147 | WB | `onClick={closeQuickCreate}` | `onClick={() => setShowQuickCreate(false)}` | Q-1 |
| 42 | 1147 | WB | `onClick={closeTemplatePicker}` | `onClick={() => setShowTemplatePicker(false)}` | M-1 [no answer] |
| 43 | 1146 | PW | `active: open.active \|\| active.some(isItem),` | (none) | T-6 [went on to Active] |
| 44 | 1146 | PW | `blocked: open.blocked \|\| blocked.some(isItem),` | (none) | T-6 [still in Blocked / Failed] |
| 45 | 1146 | PW | `const isItem = (w: WorkItemView): boolean => w.id === item.id;` | `const isItem = (w: WorkItemView): boolean => true;` | T-6 |
| 46 | 1146 | PW | `drawnLists.current = { active: activeItems, blocked: blockedItems };` | (none) | T-6 [went on to Active] |

The campaign runs once, on the reviewed tree. Its baseline is TA-2 and TB-1: 21 + 12 = 33 runs. If a part left, section 0 names the rows, the baseline file and the hashes. Record the base tree and the sha256 of ST, WF, WB and PW. The comment of the last pair of A-4 and the styles have no row.

## 7. Milestones

Two Builder delegations: M1 with M2, then M3 with M4. About 35 tool calls each are expected; stop and report at 90. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** The build's base is `origin/main` after the waiting batch merged. Run `git diff --stat 4874f1fc9 origin/main --` over ST, WF, WB, PW, the test files of section 4 and Runs C and D, `ui/src/utils/crewScopeFetch.ts`, `ui/src/store/workItemReconciliation.ts`, PY and RT.
   - Empty: build as written.
   - Not empty: run the block checker, and ask the Architect if a hunk is inside a function that a block changes, or if PY or RT changed what sections 1 and 9 say.
   - In ST the waiting batch's edits (:587 to :994, :1147 to :1163, :1895 and :2688 to :2711) are already in the anchor tree. The nearest of them to a block of this prompt is :994, against :1081. That batch changes neither WF, WB nor PW.
2. Runs the minimal page of section 12, but only while the host is free: no gate of either lane runs, and the other lane has not asked for a quiet host. If there is no such window, M1 does not wait for it. The page then runs at "Host free", before the pull request. Section 12's result table says what follows from each run.
3. Has the base counts below. It measures them again only if step 1 is not empty.

| Run | Files |
|---|---|
| A (1) | `ui/src/__tests__/workItemChanges.bf1146` |
| B (1) | `ui/src/__tests__/WorkBoard.createForms.bf1147` |
| C (7) | in `ui/src/__tests__/`: `WorkBoard.test.ts`, `WorkBoard.bf332`, `WorkBoard.bf604`, `WorkBoard.ad1321`, `ad1192OwnedWorkSurfaces`, `ProfileWorkTab.test.ts`; `ui/src/components/profile/ProfileWorkTab.create` |
| D (5) | `ui/src/__tests__/WorkStateReconciliation.issue1375`, `ui/src/store/__tests__/workItemReconciliation`; in `ui/src/components/profile/__tests__/`: `innerLayers.focusReturn.ad1308s3a`, `AgentProfilePanel.escapeTabs.ad1308s2`; `ui/src/navigation/__tests__/singleEntry.guard.ad1308` |

Each run is guarded: one worker, a 1,024 MB cap and about 290 s.

**Base counts**

| Run | Tests on the base | `not wrapped in act` lines |
|---|---|---|
| C | 69: `WorkBoard.test` 20, `bf332` 5, `bf604` 3, `ad1321` 8, `ad1192` 5, `ProfileWorkTab.test` 11, `create` 17 | 8, all in `ProfileWorkTab.create`; 0 in the other six |
| D | 214: `WorkStateReconciliation.issue1375` 32, `workItemReconciliation` 156, `innerLayers` 15, `escapeTabs` 7, `singleEntry` 4 | 6: 4 in `WorkStateReconciliation.issue1375`, 2 in `escapeTabs`; 0 in the other three |

Both were measured on 2026-12-27 at `4874f1fc9`, with one worker and `--reporter=verbose`. Count the **`not wrapped in act` lines** by the `stderr | <file>` headers. A log without console output proves nothing. After each milestone a file's count must equal its base count. Where it differs, run that file three times on each tree and report the counts. Silence nothing. TA-1 takes away only the store's own log of a failed request, so an act line of the new files is printed. They are expected to read 0; report what they read.

| Step | Do | Oracle |
|---|---|---|
| Base | the orchestrator: Runs C and D | done: C 69, D 214; act lines 8 and 6 |
| M1 | TA-1 to TA-3; Runs A and C | A: 21 run, 19 fail, and D-7 and T-3 pass. C 69 |
| M2 | A-1 to A-4; Runs A, C and D | A 21, C 69, D 214 |
| Repair, only where M1 and M2 were built from revision 4 | T-6, then Run A; the fourth pair of A-3 as it is now, then Runs A, C and D | before the pair A: 21 run, 2 fail, both T-6. After it A 21, C 69, D 214 |
| Review 1, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only) on BF-1146; the orchestrator commits it | |
| M3 | TB-1 and TB-2; Runs B and C | B: 12 run, 10 fail, and Q-2 and M-3 pass. C 69 |
| M4 | B-1 to B-5; Runs A, B, C and D | A 21, B 12, C 69, D 214 |
| Repair, only where M3 and M4 were built from revision 5 | the comment in B-2 and TB-1 as they are now; Runs B and C | B 12, C 69 |
| Review 2, commit 2 | the same for BF-1147 | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the minimal page if it has not run with section 12's last movement and premises, the probe | exit 0; section 12's counts; 46 rows killed; each run of the page and the probe ends on "go on" in section 12's result table |
| M5 | the documents, after merging `origin/main`; commit 3 | the ledger check exits 0 |

While the host is shared, the Builder runs one guarded Vitest process at a time. `npx tsc -b` runs before commit 1 if the host allows it, and before the push in any case.

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit. If `npx tsc -b` rejects a type, report the message: the files of revision 0 compiled on 2026-12-27 (exit 0), and revisions 1 to 4 change no type. Revision 5 adds a ref and a callback in PW and a case in TA-2, which were read against `strict` and not compiled. Revision 6 adds two helper functions in TB-1, read in the same way.

**If the batch swells:** a part that is not READY after its third round leaves with its tests, and the other goes on under section 0's table. At a review brake BF-1147 leaves first.

## 8. What does not change

- The vessel, its routes and its transitions. No button is hidden or disabled.
- The Work tab's two create forms and their texts (BF-1120).
- The ownership read before each change, its error lines and the managed controls.
- The requests: their addresses, bodies and headers.
- When an item is read again, and who writes work-item records (issue #1375).
- The WIP warning, its text and its 3 seconds. The columns, filters, swim lanes and details.
- The template list and its own ✕.

## 9. Follow-ups (not here)

**To file with the main lane:**

- **Retry of a failed work item is refused for the built-in work types as they are defined:** no transition leaves `failed` (PY:169-302), and a terminal status is refused first where the type lists it (PY:329-330). For these types the button is dead. A type from the configuration can allow a retry (PY:2826-2831). P2.
- **Reassign in the Work tab cannot replace an assignment that is still set on the vessel:** the vessel assigns only an item without an assignee (PY:11419), and the tab shows only items that it last read as assigned to its agent (PW:104). It can succeed only after another writer took the assignment away (`unassign_work_item`, PY:11600, called for example at `src/probos/agents/quartermaster.py:410`). On a failed item of a built-in type Cancel is refused too. P2.

**For #2034:**

- The board's create forms and lines do not outlive the board. A create that fails after he left is only in the console (P3).
- A confirmed Reassign closes the picker of another card that he opened meanwhile (PW:270; P4).
- A crew member's name in the picker is not checked for being the item's own (PW:266 leaves out only the agent of this tab; P4).
- WB reads `assignWorkItem` from the store and does not use it (WB:247; P4).
- Two calls of a create handler from one render could both send, because the guard reads a state value (`quickSending`, `templateSending`). Reach: injected-only. A real click or key press cannot do it, because React applies the updates of one such event before the next. Q-3 and M-2 use separate events and prove no more than that. The Work tab's forms have the same guard (PW:120, 135). Repair: a ref for each form, set before the request, in both handlers (P3).
- TA-1 gives a POST the next planned answer whatever the request asks for, and D-2 and D-4 do not check the whole request. A wrong target could so receive the planned confirmation. Reach: injected-only. Repair: `plan` takes the address and the body that it expects (P3).
- `dragend` does not reach the board when the dragged card is removed and drawn again in another column (measured on the minimal page, 2026-12-27). The drop still arrives and clears the drag's state. After a release outside every column `dragId` stays set until the next drag. WB sets it and does not read it (WB:251), so nothing shows (P4).
- F307's HXI half is the natural next change here: these requests go out by a plain `fetch` that carries no crew-scope token. When BF-1146 ships, both creates and both changes meet in `postWorkItem`, so one change covers all four. When BF-1146 leaves, there is no `postWorkItem`, and F307's half must cover `sendWorkItemCreate` (WF:67) and the inline senders of `moveWorkItem` and `assignWorkItem` (ST:3041-3066). It also owes the crew-scope words for a refusal (F307's own row has its severity).

All but the measured one are by reading.

## 10. Review brief

Verify these properties, and class each finding as ordinary reach or injected-only.

**BF-1146**

1. Each outcome that is not a 2xx leads to a line on the screen that asked: on the board while it is mounted, in the Work tab if the item is in the Active or the Blocked / Failed list when the answer comes, also when he had collapsed that list. The failure opens no other list.
2. No line says which of "not found" and "invalid transition" happened, that the vessel refused, or that a change was made or not made when the vessel gave no reason.
3. A late answer never removes or changes the line of another card's change.
4. A drop on the card's current status sends nothing at all. Any other drop asks the vessel for a change exactly when the ownership read says that the item is unmanaged.
5. The item is read again after a 2xx and after nothing else.
6. The rename in WF changes no text that the Work tab shows.

**BF-1147**

1. While the board is mounted, no outcome but a 2xx clears a field, closes a form or drops a typed variable.
2. One press sends one request. While it runs, a further press or Enter on that form sends nothing. Section 9 records the one order that this does not cover.
3. A note belongs to the last create of its form. A press that sends nothing leaves it (section 2, Limits).

For both: the comments and section 2's Limits say what the code does.

## 11. Tracking

- **Numbers:** BF-1146 and BF-1147, claimed on #2173 (`8113081696`). If a number is needed again, search every source of section 15's entry, in every ref and in every registered work tree. A search of one tree, or of GitHub alone, misses the other lane's local numbers.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows.
- **DECISIONS.md:** DC-1 with BF-1146, DC-2 with BF-1147, each with the build's date in place of `2026-12-27`.

**DC-1** (M5)

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1146 -- a work-item change that the vessel does not confirm says so (2026-12-27, #2034 F308)
- **The rule.** A move, cancellation, retry or reassignment returns its outcome, and the screen that asked for it shows a line with the vessel's own reason. On the Work Board the line stands above the columns; in the Work tab it stands in the item's card and goes with it.
- **"Did not confirm", not "refused".** The vessel's 404 covers a missing item and a transition that is not allowed, and an error can come after the change was stored.
- **The buttons stay.** The vessel's rules decide what is allowed, so the page hides nothing and shows the answer.
- **A drop that asks for no change sends nothing.** Putting a card back where it lies is how he gives a drag up.
- **Rejected.** Moving the card first and back on a refusal; asking for the valid targets before each drop; a line that fades.
>>>>>>> REPLACE
```

**DC-2** (M5, after DC-1)

```
<<<<<<< SEARCH
- **Rejected.** Moving the card first and back on a refusal; asking for the valid targets before each drop; a line that fades.
=======
- **Rejected.** Moving the card first and back on a refusal; asking for the valid targets before each drop; a line that fades.

### BF-1147 -- the Work Board's create forms keep what he typed until the vessel confirms (2026-12-27, #2034 F306)
- **The rule.** A form empties and closes only on a confirmed create. While it runs the form is locked, so one press sends one request.
- **In the board, not in the store.** BF-1120 keeps the Work tab's forms per agent because that tab changes agents. The board is one place, and leaving it loses a half-typed form, as before.
>>>>>>> REPLACE
```

**DC-2b** (M5, only if BF-1146 left, in place of DC-1 and DC-2)

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1147 -- the Work Board's create forms keep what he typed until the vessel confirms (2026-12-27, #2034 F306)
- **The rule.** A form empties and closes only on a confirmed create. While it runs the form is locked, so one press sends one request.
- **In the board, not in the store.** BF-1120 keeps the Work tab's forms per agent because that tab changes agents. The board is one place, and leaving it loses a half-typed form, as before.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers.
  - Heading: `**BF-1146 and BF-1147 (<date>), #2034 -- the screens say when the vessel does not confirm a work item, and a form keeps his words.**` It must not hold the word `open` in its first 120 characters.
  - Reach: ordinary for both.
  - Remaining: the rows of section 9, the two for the main lane first.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request, one gate, anchored on #2034. Title: `HXI: a work item the vessel does not change or create says so, and the form keeps what he typed` (95 characters). It holds no `AD-` or `BF-` number, no `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1146: a work-item change that the vessel does not confirm says so on the Work Board and in the Work tab (#2034)`
  2. `BF-1147: the Work Board's create forms keep what he typed until the vessel confirms (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - A card dropped on a column that the vessel does not accept shows a line above the columns, with the vessel's reason.
  - A work item's own Cancel, Retry and Reassign in the Work tab show the same kind of line in the item's card. The next press of one of these three buttons, or of a name in their picker, takes it down, and it goes with the card.
  - The vessel still refuses a retry of a failed item of a built-in work type, and it refuses a reassignment while an assignment is set on the item. The page now says so.
  - A create on the Work Board that does not go through keeps the form and its words. Additional presses while its request is running are ignored.
- If a part left, section 0 says which of these lines go.
- `npx tsc -b`, and the whole UI suite on the candidate: **601 files, 7,363 passed, 1 skipped**, if main adds none. The base is 599 files, 7,330 passed, 1 skipped, measured on the waiting batch's candidate. Measure the base again if the re-anchoring shows a change under `ui/`. Run the suite in three shards of one worker each through the guarded wrapper and add them up.

**The minimal page,** before M1 or at "Host free" (section 7, step 2 before M1). Two orders need a browser: a line that appears during a drag shifts the columns, and a card that moves during its drag is removed and drawn elsewhere. Save this as a lab file and open it in Chromium. Do these steps first as it is, then with `?move=1`:

1. Press the mouse on Alpha and move in steps into the right column.
2. Hold still for 500 ms. The line appears meanwhile.
3. Read the box of the column `to` as it lies now, and move to its middle in 5 steps.
4. Call `window.clearOver()`, which sets `lastOver` back to `null`.
5. **The last movement:** move 5 px to the right, twice (two moves of the mouse, 10 px in all). Then wait 100 ms.
6. Read `window.read()` and `window.at(x, y)` for the place of the pointer.
7. Release there, wait 100 ms, and read `window.read()` again.

```html
<!doctype html>
<style>
  body { margin: 0; font: 12px sans-serif; }
  #board { display: flex; height: 400px; }
  .col { flex: 1; border: 1px solid #888; }
</style>
<div id="line"></div>
<div id="board">
  <div class="col" id="from"><div id="card" draggable="true">Alpha</div></div>
  <div class="col" id="to"></div>
</div>
<script>
  const move = new URLSearchParams(location.search).get('move') === '1';
  const log = { dropped: null, column: null, dragend: 0, lineShown: false, sourceGone: false, lastOver: null };
  const card = document.getElementById('card');
  document.addEventListener('dragend', () => { log.dragend += 1; });
  card.addEventListener('dragstart', (event) => {
    event.dataTransfer.setData('text/plain', 'alpha');
    setTimeout(() => {
      document.getElementById('line').innerHTML = '<p>A line that arrives during the drag.</p>';
      log.lineShown = true;
      if (!move) return;
      card.remove();
      const drawnAgain = document.createElement('div');
      drawnAgain.textContent = 'Alpha';
      document.getElementById('to').append(drawnAgain);
      log.sourceGone = true;
    }, 200);
  });
  for (const col of document.querySelectorAll('.col')) {
    col.addEventListener('dragover', (event) => {
      event.preventDefault();
      if (log.lineShown) log.lastOver = col.id;
    });
    col.addEventListener('drop', (event) => {
      event.preventDefault();
      log.dropped = event.dataTransfer.getData('text/plain');
      log.column = col.id;
    });
  }
  window.clearOver = () => { log.lastOver = null; };
  window.read = () => ({ ...log });
  window.at = (x, y) => document.elementFromPoint(x, y)?.closest('.col')?.id ?? null;
</script>
```

Premises, read in step 6: `lineShown` is true, with `?move=1` also `sourceGone`; `at` is `to`; and `lastOver` is `to`. After step 4, `lastOver` can only come from the last movement, and the page writes it in the handler that accepts the drag (`preventDefault`). The place alone does not show that the column accepted it: on a new target Chromium sends `dragenter` first, and `dragover` only at the next update (section 14). The drop is the outcome, not a premise.

`dragend` is read in step 6 too. If it is 1 there, the drag has already ended and no `dragover` can follow. That is a result of its own and not a failed premise.

Measured on 2026-12-27 with the page of revision 0 (Chromium 148.0.7778.96): in both runs `dropped` was `alpha` and `column` was `to`, and after the release `dragend` was 1 as it is and 0 with `?move=1`. A drop on `to` shows that the release point lay on `to` and that the column accepted the drag, so this result stands. The page runs once more with the last movement and the premises above, and the result table below judges that run. A `dragend` after the release is recorded and not judged.

**Orchestrator, in Chromium, before the pull request.** The lab tree is made equal to the candidate and proved by hash. **The probe is reviewed, then run against the base first,** then on the candidate. Reuse the waiting batch's probe: its API stubs, the route on the browser context, the held request, the tree identity and the hygiene check. The tree identity takes the digests of ST, WF, WB and PW. A failed or aborted request that a row makes on purpose is listed in that row, and any other browser error fails it.

Its fixtures: a task Alpha (`open`), a task Bravo (`in_progress`), a failed task assigned to one crew member, a second crew member, and stubs for the nine status lists, the item by id, `owned-steps`, `transition`, `assign`, `POST /api/work-items` and the templates. Each POST can be held, failed or aborted. All rows run at 1280 x 800, in the full app, with a real mouse drag.

| Row | Do | Candidate must show | Base must show |
|---|---|---|---|
| V-1 | drag Alpha to REVIEW; answer 404 | one line above the columns, inside the window, naming Alpha and REVIEW; Alpha in BACKLOG | no line |
| V-2 | hold Alpha's answer; pick Bravo up and hold it over DONE; answer 404; wait for the line; make the last movement (below); release | Alpha's line before the release; one POST for Bravo to `done`; the line is gone, because the drop took it down | one POST for Bravo to `done` |
| V-3 | drag Alpha and drop it on BACKLOG | no `owned-steps` read and no POST | an `owned-steps` read and a POST |
| V-4 | pick Alpha up; through the store set it to `done`; drop on DONE | Alpha in DONE; no `owned-steps` read and no POST | recorded, not judged |
| V-5 | quick create: type a title, press Enter with the answer held, press Enter again; answer 503 | one POST; the title read-only while it runs; then the note under the form, the title kept and still focused | two POSTs; the form is gone |
| V-6 | the crew member's Work tab, press Retry; answer 404 | the line in the card, under the buttons, `scrollWidth` at most `clientWidth` + 1 | no line |
| V-7 (control) | drag Bravo to DONE; answer 200 and serve it as `done` | Bravo in DONE, no line | the same |

In V-2 the base has no line to wait for, so it waits 500 ms after the answer instead, and then makes the same last movement.

**Premises first,** each checked before the row is judged:

- Every drag row: the card's column before the drag, and that `dragstart` was seen.
- Every drag row, the last movement, just before the release: move to the middle of the visible part of the target column as it lies now, clear the record of `dragover`, move 5 px to the right twice, and wait 100 ms. Then two things must hold. `document.elementFromPoint` of the pointer lies in the target column. The last `dragover` recorded since the clearing was on that column, with `defaultPrevented` true. A bubbling listener on `document` records it, so that it runs after the board's own handler (WB:411-414). Without both, a missing drop says nothing about the product.
- Every drag row: `drop`, and a `dragend` before the release, are recorded. They are outcomes and not premises.
- V-2: the stub reports Alpha's POST as held before Bravo is picked up, and the 404 was delivered before the release. The whole last movement, with its place and its accepted `dragover`, comes after the line appeared, on the base after the 500 ms.
- V-3: the same fixture sends an `owned-steps` read for a drop on another column.
- V-4: Alpha is drawn in DONE before the release.
- V-5: the first POST is held and reported before the second Enter.
- V-6: the failed task is shown in the tab.

**The result table,** for the minimal page and the probe. The runs come in this order: the page as it is, the page with `?move=1`, the probe's rows on the base, the same rows on the candidate. Section 0 says which of them there are if a part left. The first line that fits a run decides it, and the next run starts only after "go on".

- **Stop:** bring the result to the Architect. There is no later run, no M1 and no pull request before the answer. A result that fits no line is a stop too.
- **Again:** the run is inconclusive and says nothing about the product. Investigate, then do it once more. If the second run is inconclusive too, for whatever reason, stop.

| # | Run | Result | What follows |
|---|---|---|---|
| 1 | any run with a drag | a `dragend` before the release (on the page: `dragend` is 1 in step 6) | the drag ended early. Stop |
| 2 | any run | a premise is not met | again |
| 3 | the page, either run | `dropped` is `alpha` and `column` is `to` | this order reaches the drop handler. Go on |
| 4 | the page with `?move=1` | no drop | he cannot drop a card that moved under him. Go on; D-8 stays as a case of the code, and section 2's table is corrected |
| 5 | the page, either run | anything else, so also no drop as it is | the drop is lost after a line appeared above the columns. Stop |
| 6 | any row of the probe | a browser error that the row does not list | the row fails. Stop |
| 7 | V-4 on the base | anything else | recorded, not judged. Go on |
| 8 | V-4 on the candidate, if `?move=1` ended on line 4 | no `drop` | recorded, not judged; it is no evidence for the rule about a drop. Go on |
| 9 | V-2 on the candidate | no `drop` | the candidate loses a drop that the base got. Stop; BF-1146 does not ship with this result |
| 10 | V-1 to V-4 and V-7, on either tree | no `drop` | again |
| 11 | any row, on either tree | what the row says for that tree | the row passes. Go on |
| 12 | any row on the base | anything else | section 1 is wrong in the browser, or the fixture is wrong. Stop |
| 13 | any row on the candidate | anything else | the row fails. Stop; with V-5 BF-1147 does not ship, with any other row BF-1146 does not |

**The Captain,** optional, after rebuilding `ui/dist`. These checks are not measured in a browser against the real vessel or in the desktop app. The probe above is evidence from Chromium with a stubbed API only.

1. On the Work Board, quick-create a card and drag it to Review: it stays in Backlog, and a line above the columns gives the vessel's reason.
2. In the Work tab of a crew member with a failed task, press Retry: the task's card says that the vessel did not confirm it.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the tree before its change and on the candidate.
2. All 46 mutation rows are killed. If a part left, section 0's numbers stand here.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. Every run of the minimal page and of the probe, in the order of section 12's result table, ends on a line that says "go on". So a missing drop with `?move=1`, or in V-4 on the candidate, is accepted only after the page as it is delivered its drop. If `?move=1` got no drop, section 2's table is corrected.
5. No file changes but those of sections 3, 4 and 11.
6. The two rows for the main lane are handed over before the pull request merges.
7. Every departure from a block is in the Build notes with its reason.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** BF-1120 made the creates return an outcome and chose "did not confirm"; this prompt extends both to the changes. It named the board's forms and the Work tab's three buttons as rows of its own. Issue #1375 made the reconciler the sole writer of work-item records, so a card moves only when it has been read again. BF-606 made a transition to the same status succeed on the vessel; rule 4 spares that request.

**The Bridge's `sendWrite` and `unconfirmedNote`: considered, not used here.** `ui/src/components/bridge/bridgeWrites.ts:21` sends a write with the page's crew-scope token, and `:87` words an answer that does not confirm it. Two store modules import both (`ui/src/store/buildQueueApprove.ts:7`, `ui/src/store/communicationsSettings.ts:4`), so the store may use them. This prompt extends BF-1120's adapter in WF instead:

- **One sender for the four requests.** The creates go through that adapter already. With `sendWrite` for the two changes alone, the store would send the four in two ways. With `sendWrite` for all four, the two creates change too. That is the HXI half of F307, which also owes the crew-scope words and their cases. BF-1120's cases pin the address, the body, the outcome and the log (`ProfileWorkTab.create`, W-C1 to W-C3) and no header, so they would pass and would not show the change.
- **The console keeps the cause.** The adapter logs what a request threw. `sendWrite` drops it (`:25-27`).
- **The text.** `unconfirmedNote` needs the answer's body, which the outcome does not carry. With no answer it starts the sentence with the name, which reads well for "Approve" and not for "the move of ...".

What this costs: `workItemChangeNote` repeats two sentence forms of `unconfirmedNote`, and BF-1120's sender stays beside the Bridge's. When BF-1146 ships, the four requests meet in `postWorkItem`, so F307's half is one change there. When BF-1146 leaves, F307's half must cover `sendWorkItemCreate` and the inline senders of `moveWorkItem` and `assignWorkItem` (WF:67, ST:3041-3066). F307's change should also decide whether the text moves to `unconfirmedNote` (section 9).

**External**

| Idea | Decision |
|---|---|
| Name the item and the target in the message of a refused drop, as [Jira's board](https://support.atlassian.com/jira/kb/unable-to-drag-and-drop-issues-between-the-columns-on-the-board/) does | adopted, with the vessel's own reason added |
| The card shown in the new column although the transition did not happen, as [one report on Jira](https://community.atlassian.com/forums/Jira-questions/Why-does-the-Board-allow-me-to-drag-issues-to-any-column-despite/qaq-p/1871096) describes | avoided: the card moves only after a read |
| Not relying on `dragend` when the dragged element is removed ([react-dnd](https://www.github.com/react-dnd/react-dnd/issues/789)) | already so: the drop clears the drag's state. Measured on the minimal page: the drop arrives and `dragend` does not |
| Two moves over the target when a page relies on `dragover` ([Playwright](https://playwright.dev/docs/input#dragging-manually)). Blink sends `dragenter` to a new target and `dragover` only at the next call ([`EventHandler::UpdateDragAndDrop`](https://github.com/chromium/chromium/blob/main/third_party/blink/renderer/core/input/event_handler.cc)) | adopted: the last movement and its premise (section 12). Blink was read on `main` on 2026-12-26, not at version 148 |

`docs/research/reference-projects.md` was searched for drag, kanban and form topics and names none. A review of its overdue rows (judged on 2026-12-26) is considered, deferred.

**Blind spots**

- A custom work type can allow what the built-in ones refuse. The page then shows no line, with no change here.
- He learns that a column is not allowed only after the drop. Marking the allowed columns during the drag is considered, deferred.
- How often a change gets no answer on the live vessel is not measured.

## 15. Verified Against Codebase (2026-12-26, tree `4874f1fc9`)

Checked again for revision 1 at `5ed5f35a2` (the waiting batch merged with `origin/main` `d4dca6bc8`): `HEAD:ui` is the same tree, and `git diff --stat 4874f1fc9 HEAD` over PY and RT is empty. Revisions 2 to 4 were written at the same commit. Revision 5 was written at `4d55aae5e` with BF-1146 staged; `git diff --stat 4874f1fc9 HEAD` over PW and PY is empty. Revision 6 was written at `b19c22dfe` with BF-1147 staged. The lines in its two new rows are those of the anchor tree.

| Claim | Where |
|---|---|
| a change logs a failure and returns nothing; a 2xx reads the item back | ST:3041-3066 |
| the creates return an outcome; its type, request and note | ST:3087, 3109-3111; WF:50-90 |
| before this prompt the two creates share one sender, and the two changes each call `fetch` | WF:67-69; ST:3087, 3109; ST:3043, 3056 |
| a column of the board accepts a drag in its `dragover` handler | WB:411-414, 526 |
| Cancel, Retry, Reassign and the closing of the picker | PW:249-278, 171-192 |
| the item's own Reassign, Cancel and Retry and the names in their picker go through `routeMutation`; the controls of the managed steps, a Reassign among them, send their own commands and get only `onRefresh` and `onNavigate`, and none of these goes through it | PW:251-275, 279-288, 156-169; `ui/src/components/workspace/TodosList.tsx:119, 155-186, 296-302, 349` |
| the tab shows only items assigned to its agent | PW:98, 104 |
| the drop, the ownership read before it, and the item looked up at the drop | WB:416-449 |
| the drag's state is cleared by the drop and by `dragend` | WB:418-421, 451-454, 578 |
| the order toolbar, WIP warning, state line, filters, quick form, template form, columns | WB:579-601, 603-608, 610-620, 623-666, 668-697, 699-744, 746 |
| both board forms clear and close whatever the outcome | WB:476-503 |
| the Work tab's task form takes its note down only after its check for an empty title | PW:120-121 |
| a press on Add or Create calls `fetch` before anything is awaited, so the request is recorded when the press returns | WB:476-478, 497-499; ST:3087, 3109; WF:67-69 |
| a new item is a `card` by default | WB:264, 485 |
| the 404 covers two cases; assign answers 400 | RT:359-360, 387-388 |
| a crew session answers 409 to both | PY:10804-10805, 11413-11414; RT:39-41 |
| a transition to the same status returns the item | PY:10823-10835 |
| the snapshot is refreshed after the commit | PY:10854, 10935-10941 |
| an item that has an assignee, or is in a terminal status, is not assigned | PY:11418-11424, 116 |
| the built-in transitions and terminal statuses | PY:169-302, 325-337 |
| a configured work type brings its own transitions; a type that the vessel does not know is not checked | PY:2826-2831, 327-328; `src/probos/startup/communication.py:442-447` |
| another writer can take an assignment away, and the item is then `open` | PY:11600-11628; `src/probos/agents/quartermaster.py:410`; `src/probos/agent_work_runner.py:621, 658, 667` |
| the Active and the Blocked / Failed list use `renderCard`; the Completed list has its own markup; a cancelled item is in no list | PW:104-107, 418-446 |
| the Active and the Blocked / Failed list draw their cards only while they are open, and a click on the header opens or closes a list | PW:77, 117, 201-203, 417-427 |
| a blocked item can go on to In Progress in each built-in type that has a blocked status | PY:199, 227, 247, 268, 292 |
| a ref that takes the newest value while the component draws is in use already | `ui/src/components/capability/CapabilityRequestCard.tsx:50-51` |
| a drop on a managed item, or a failed ownership read, sends no transition | WB:432-448 |
| the Bridge's two helpers, and the store modules that use them | `ui/src/components/bridge/bridgeWrites.ts:21-29, 87-95`; `ui/src/store/buildQueueApprove.ts:7`; `ui/src/store/communicationsSettings.ts:4` |
| an error's reason is its text or its code | `ui/src/utils/crewScopeFetch.ts:36-59` |
| the board leaves the page when he changes the view | `ui/src/App.tsx:129` |
| the live-read fence is reset before each test, so each mount reads the lists again | `ui/src/test/setup.ts:32-39`; `workItemReconciliation.ts:296-303, 401-415` |
| type checks are strict and take in the tests | `ui/tsconfig.json:14, 21` |

### Absence Verified

- **No other consumer of the four actions.** RUN: Grep `moveWorkItem|assignWorkItem|createWorkItem|createFromTemplate` over `ui/src`. FOUND: ST, PW, WB and the test files of section 5. HOLDS.
- **No test names the renamed exports or the old log texts.** RUN: Grep `Failed to create a work item|Failed to move work item|Failed to assign work item|sendWorkItemCreate|WorkItemCreateOutcome|WorkItemCreateFailure` over the repository's `ts`, `tsx`, `mjs`, `md` and `py` files. FOUND: WF, ST and two contracts under `prompts/`. HOLDS.
- **No built-in transition leaves `failed`.** RUN: a reading of PY:169-302, every `WorkTypeTransition` of the six built-in types. FOUND: none with `failed` as its first status. HOLDS for the built-in types only.
- **One test reads ST, WF, WB and PW as source text, and no assertion of it depends on a line that a block changes.** RUN, by name: Grep `(WorkBoard|ProfileWorkTab|workTabForms|useStore)\.tsx?(\?raw|['"])` over `ui`. FOUND: only `useStore`: two e2e specs that import it, `vite.approval-ui.config.ts`, and the list of `singleEntry.guard.ad1308`. RUN, by glob and by file system: Grep `import\.meta\.glob|readFileSync|readFile\(|readdirSync|\?raw` over `ui/src`. FOUND: one `import.meta.glob`, in `singleEntry.guard.ad1308.test.ts:9-12`, which reads each production source under `/src`, these four included; `readFileSync` in two tests, of the mesh files only; `?raw` imports of named files, none of them these four. The guard looks for three opener names that no block writes, and it is in Run D. The e2e specs' `readdirSync` over `src` lists file names and reads no source. HOLDS.
- **The new names are free.** RUN: Grep `workItemNetwork|workItemChangeNote|postWorkItem|WorkItemOutcome|shortTitle|moveNotes|sendChange|changeNotes|drawnLists|quickSending|quickNote|WorkItemFailure` over the `ts` and `tsx` files of `ui`. FOUND: none. HOLDS. `workItem` is a local helper in two other test files, which do not import TA-1.
- **BF-1146 and BF-1147 were free when they were claimed** (by the orchestrator, 2026-12-27 05:41Z, claim `8113081696` on #2173). RUN, five sources, with the highest number of each:
  1. `git log --all --reflog`, subjects and bodies: BF-1145 (commit `7cbc60de8`, local and never pushed).
  2. `prompts/bf-*.md` in all 761 registered work trees: BF-1145, in eight trees of the other lane (`bf-1145-only-one-full-dream-runs-at-a-time.md`, #1820).
  3. The titles of all 1,716 GitHub issues, in all states: BF-1136.
  4. `docs/development/roadmap.md`: roadmap-wide BF references: 927 (in the AD-753 row, `roadmap.md:730`); current Bug Tracker rows: 683 (`:1144`).
  5. The notes of #2173 since 2026-12-25: BF-1145, in the HXI lane's own invitation `8101338065`.

  HOLDS. The first search for this prompt read `git log --all` subjects and one tree's `prompts/`, and it missed BF-1145. The rule: every source, in every ref and in every registered work tree. The ledger lags: at `5ed5f35a2` it still names BF-1145 as the next free number.
- **No unmerged work on these files.** RUN: `git log --all --not HEAD --since=2026-12-18` over `ui/src/components/work`, PW, WF, ST and PY. FOUND: none. HOLDS for local and fetched refs.
