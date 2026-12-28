# BF-1149 -- the Work tab offers only the moves a work item's type allows

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-27 -- revision 1, the repair of contract review round 1. An older answer no longer replaces a list taken from a newer read, and an empty list in a snapshot is taken as a list (ST-1, M-6, M-7). M-1, M-2 and M-10 show their premises. Two mutants compile by reading. Restatements were qualified. The run counts are the same, and the mutation rows went from 26 to 29. Revision 2, the repair of contract review round 2. The texts that its findings 1 to 5 name are corrected, and M-7 also asserts the list in the store. The run counts and the mutation rows are the same.

**Status:** revision 2, after contract review round 2 (six P3, no size finding)
**Issue:** #2034 (F394, F395; F399 is repaired with them, F397 and F398 become moot). It stays open.
**Depends on:** the batch of BF-1146 and BF-1147, merged. BF-1148 shares no source or test file with this change and may merge before or after it. Both change `DECISIONS.md` and `PROGRESS.md` and regenerate `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`. The orchestrator merges `origin/main` into each branch before its gate, keeps both entries and regenerates the ledger.
**Tests:** 30 new runs in 1 new file, 1 new fixture file, 10 existing test files changed, 7 runs retired with their reasons (section 4)
**Tree of every anchor:** `9ad98d9eb54397b85a44de993900e0c9cf1b9bcf`, `HEAD:ui` = `28823d0ec75bf028728c99068febb0b48360a9b7`

## 0. Scope

One change, one code commit. UI and documents only. Nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/` or `ui/dist` changes. One browser spec under `ui/e2e/` changes by two lines. The vessel has to send nothing new.

**Short names:** **MV** `ui/src/store/workItemMoves.ts` (new); **ST** `ui/src/store/useStore.ts`; **PW** `ui/src/components/profile/ProfileWorkTab.tsx`; **WB** `ui/src/components/work/WorkBoard.tsx`; **PY** `src/probos/workforce.py`; **RT** `src/probos/routers/workforce.py`.

"Card" means a card of the Work tab's Blocked / Failed list. Only that list shows buttons (PW:456, 464). "Button" means a card's Cancel, Retry or Reassign. Managed controls that are open under a card (PW:316) do not depend on them, and this change does not close them.

The parts ship together. Without the store's part the list of types would be lost with each snapshot.

## 1. Problem

- **Retry is dead for every built-in type.** The card asks for `failed` to `open` (PW:289-291). No built-in type has a transition out of `failed` (PY:169-302), and a terminal status is refused first (PY:329-330).
- **Cancel is dead on a failed card of a built-in type,** for the same reason (PW:286-288).
- **Reassign cannot work.** The vessel refuses an item that has an assignee (PY:11418-11424), and the tab lists only items that it last read as assigned to its agent (PW:107). By reading, the picker is also empty with this vessel: only the snapshot handler writes `bookableResources` (ST:3521), and the event stream's snapshot sends `resources: []` (RT:122-126).
- **The page could know, and does not look.** `GET /api/work-types` returns each type's transitions and terminal statuses (RT:132-138; PY:150-166). `fetchWorkTypes` reads it (ST:3065-3074) and has no caller.
- **A list that was read would not last.** The same snapshot holds no `work_types`, and the handler then writes `null` (ST:3522). A connection that the vessel admits has a snapshot as its first queued event (`src/probos/ws_event_stream.py:723-731`). One that it turns away is closed without one (:692-721), and a shutdown can close an admitted one before its snapshot is sent (:734-767, 788-798).

The main lane's Architect decided on 2026-12-27 that a failed item is final, that an assigned item is not moved to another agent, and that the vessel does not change (#2034, comment `8130193941`).

**Reach:** ordinary, on each card of the list.

## 2. Solution

### Rules

1. **A move is offered only if the vessel's rule allows it.** Cancel needs a transition to `cancelled`; Retry needs a failed item and a transition to `open`. A status that the type lists as terminal allows nothing. A type that is not in the list keeps both buttons on a failed card and Cancel on a blocked one, because the vessel permits every move of a type it does not know (PY:326-328).
2. **The generic Reassign and its picker leave.** For a blocked item whose type allows Cancel, the way is Cancel, then a new task in the other agent's Work tab. A blocked type without a transition to `cancelled` has no way here. Managed steps keep their own Reassign (`ui/src/components/workspace/TodosList.tsx:119`).
3. **Where no move is left, the card says so,** in the place of the buttons and only from a list that was read.
4. **"Not read yet" is `null`; "unknown type" is a list without the id.** An answer that holds no list is a failed read and changes nothing.
5. **When the types are read:** when the tab shows its first card of this list, and again when the event connection changes while it shows one. The vessel fills its registry when it is constructed (PY:2821-2833), so the types can change only with a restart, and a restart drops the connection.
6. **A snapshot without types leaves the list as it is.** A snapshot that carries a list replaces it, also with an empty one. With an empty list every type is unknown.
7. **The newest list stays.** The reads are numbered in the order they are asked for. An answer is dropped if the list of a newer read was taken. If the newer read failed, the older answer is taken. The order matters only across a restart, because one process returns one list (rule 5). A snapshot's list has no number: a read that is on its way when it comes can replace it.

**What a card shows once the types are read**

| Type | failed is terminal | failed to `open` | failed to `cancelled` | blocked to `cancelled` | Failed card | Blocked card |
|---|---|---|---|---|---|---|
| `card` | no | no | no | no | F | N |
| `task` | yes | no | no | yes | F | Cancel |
| `work_order` | yes | no | no | yes | F | Cancel |
| `duty` | yes | no | no | yes | F | Cancel |
| `incident` | yes | no | no | yes | F | Cancel |
| `crew_session` | yes | no | no | no | F | N |
| configured, allows both | no | yes | yes | as configured | Cancel and Retry | as configured |
| configured, allows both but lists `failed` as terminal | yes | yes | yes | as configured | F | as configured |
| configured, leaves `failed` for another status only | no | no | no | as configured | N | as configured |
| not in the list | | | | | Cancel and Retry | Cancel |

F is `A failed item is final. To try again, create a new task.` N is `Its work type allows no action here.` No transition of `card` leads to `failed` or `blocked`; its row says what the rule gives.

**What a card shows when the types are not known**

| State | Failed card | Blocked card |
|---|---|---|
| never read, or the first read is running | no button, no line | Cancel |
| the first read failed | the same | the same |
| a list is held and a later read runs or fails | by the held list | by the held list |

**The order of events**

| Order | What must hold | Shown by |
|---|---|---|
| the card is drawn, then the types arrive | the blocked card has Cancel at once; the line comes with the list | M-3 |
| the first read fails, then the connection changes | the types are read again and the card follows | M-4 |
| the types were read, then a snapshot without types arrives | the buttons stay | M-5 |
| a snapshot with a list of types arrives, also an empty one | the card follows it | M-6 |
| the connection changes while a list is held | the buttons stay until the new list is there | M-7 |
| two reads overlap | an older answer is taken if the newer read failed, and dropped if the newer one was taken | M-7 |
| an active item fails while the tab is shown | the types are read then | M-9 |
| he presses Cancel on an unmanaged item, the item fails, then the vessel refuses the move | the buttons go, the line comes, and BF-1146's note stands under it | M-10 |

### Limits

- While the types are not known, a failed card says nothing. After a failed read that lasts until the connection changes, the tab is opened again, or the list goes from empty to holding a card again.
- While the types are not known, a blocked `crew_session` or `card` item shows Cancel, which its type does not allow.
- A list held from before is used until a later read gives one. If the vessel restarted with another configuration meanwhile, a card can be wrong until then.
- **What a press gives when the vessel does not allow the move.** Each press first reads who owns the item's steps (PW:174-196). For an unmanaged item the move is sent, the vessel does not confirm it, and BF-1146's note says so. For a managed item nothing is sent, and its controls open. When that read fails, nothing is sent, and the tab's ownership line says so.
- **Managed items lose a way in.** A press of any of the three buttons opened the managed steps of a managed item (PW:174-188). A card without a button cannot open them anew; controls that are already open stay. The Work Board's details still show them (WB:349-357, 852). Section 9 has the row.
- F does not know whether the item is managed. It is about this item; what the owner of managed steps does next is not said.

### Rejected

| Alternative | Why not |
|---|---|
| hiding Cancel until the types are read | a failed read would take a working control away |
| disabled buttons with a reason | two dead buttons where one line says it |
| asking `/api/work-types/{id}/transitions` for each card | one request per card for what one list holds |
| reading the types at each mount of the tab | the list is needed only when a card shows buttons |
| clearing the list with each snapshot and reading it again | the buttons would go and come back with each snapshot |
| keeping `assignWorkItem` for later | after this change nothing calls it |
| a retry that creates a linked new item | the main lane names it as what a Captain's request would change |

## 3. The change

Apply the blocks byte for byte, in this order. Each SEARCH occurs once in its file when it is applied.

**MV-1.** New file `ui/src/store/workItemMoves.ts`:

```ts
/* BF-1149 (#2034 F394): which moves the Work tab offers for a blocked or a failed work item. It follows the vessel's own
 * rule, `WorkTypeRegistry.validate_transition` (`src/probos/workforce.py`): a terminal status allows nothing, a type that
 * the vessel does not know allows everything, and any other move needs a transition. The vessel still decides each request. */
import type { WorkItemView, WorkTypeDefinitionView } from './types';

export interface WorkItemMoves {
  cancel: boolean;
  retry: boolean;
  /** What the card says when the list of types leaves no move. */
  note: string | null;
}

const FAILED_IS_FINAL = 'A failed item is final. To try again, create a new task.';
const NO_ACTION = 'Its work type allows no action here.';

/** `types` is `null` until the vessel's list was read. A blocked item then keeps Cancel, and a failed one offers nothing. */
export function workItemMoves(
  types: readonly WorkTypeDefinitionView[] | null, item: Pick<WorkItemView, 'work_type' | 'status'>,
): WorkItemMoves {
  const failed = item.status === 'failed';
  if (types === null) return { cancel: !failed, retry: false, note: null };
  const type = types.find(candidate => candidate.type_id === item.work_type);
  if (!type) return { cancel: true, retry: failed, note: null };
  const next: string[] = type.terminal_statuses.includes(item.status) ? [] : type.valid_transitions
    .filter(move => move.from_status === item.status)
    .map(move => move.to_status);
  const cancel = next.includes('cancelled');
  const retry = failed && next.includes('open');
  if (cancel || retry) return { cancel, retry, note: null };
  return { cancel, retry, note: failed && next.length === 0 ? FAILED_IS_FINAL : NO_ACTION };
}
```

**ST-1.** `ui/src/store/useStore.ts`, six pairs:

```
<<<<<<< SEARCH
const _wardRoomReadsShown = new Map<string, number>();
=======
const _wardRoomReadsShown = new Map<string, number>();

// BF-1149 (#2034): the reads of the work types, numbered in the order they were asked for, and the newest one whose list was
// taken.
let _workTypeReadsAsked = 0;
let _workTypeReadTaken = 0;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  moveWorkItem: (itemId: string, newStatus: string) => Promise<WorkItemOutcome>;
  assignWorkItem: (itemId: string, resourceId: string) => Promise<WorkItemOutcome>;
=======
  moveWorkItem: (itemId: string, newStatus: string) => Promise<WorkItemOutcome>;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  moveWorkItem: (itemId, newStatus) => changeWorkItem(itemId, 'transition', { status: newStatus }),
  assignWorkItem: (itemId, resourceId) => changeWorkItem(itemId, 'assign', { resource_id: resourceId }),
=======
  moveWorkItem: (itemId, newStatus) => changeWorkItem(itemId, newStatus),
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  fetchWorkTypes: async () => {
    try {
      const resp = await fetch('/api/work-types');
      if (!resp.ok) return;
      const data = await resp.json();
      set({ workTypeDefinitions: data.work_types || [] });
=======
  fetchWorkTypes: async () => {
    const read = ++_workTypeReadsAsked;
    try {
      const resp = await fetch('/api/work-types');
      if (!resp.ok) return;
      const data = await resp.json();
      // BF-1149: an answer without a list is a failed read, not a vessel that knows no type. Two reads can answer out of
      // order: an answer older than the one last taken is dropped.
      if (!Array.isArray(data.work_types) || read < _workTypeReadTaken) return;
      _workTypeReadTaken = read;
      set({ workTypeDefinitions: data.work_types });
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
            workTypeDefinitions: wf.work_types?.length ? wf.work_types : null,
=======
            // BF-1149: the event stream's snapshot carries no work types, so the list that was read stays. A snapshot that
            // carries a list, also an empty one, replaces it.
            ...(Array.isArray(wf.work_types) ? { workTypeDefinitions: wf.work_types } : {}),
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
async function changeWorkItem(itemId: string, action: 'transition' | 'assign', body: unknown): Promise<WorkItemOutcome> {
  const outcome = await postWorkItem(`/api/work-items/${itemId}/${action}`, body);
=======
async function changeWorkItem(itemId: string, status: string): Promise<WorkItemOutcome> {
  const outcome = await postWorkItem(`/api/work-items/${itemId}/transition`, { status });
>>>>>>> REPLACE
```

**WB-1.** `ui/src/components/work/WorkBoard.tsx`, the unused read (F399):

```
<<<<<<< SEARCH
  const assignWorkItem = useStore(s => s.assignWorkItem);
  const createFromTemplate = useStore(s => s.createFromTemplate);
=======
  const createFromTemplate = useStore(s => s.createFromTemplate);
>>>>>>> REPLACE
```

**PW-1.** `ui/src/components/profile/ProfileWorkTab.tsx`, nine pairs:

```
<<<<<<< SEARCH
} from '../../store/workItemReconciliation';
=======
} from '../../store/workItemReconciliation';
import { workItemMoves } from '../../store/workItemMoves';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const assignWorkItem = useStore(s => s.assignWorkItem);
=======
  const workTypes = useStore(s => s.workTypeDefinitions);
  const fetchWorkTypes = useStore(s => s.fetchWorkTypes);
  const connected = useStore(s => s.connected);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const [reassignItem, setReassignItem] = useState<string | null>(null);
  const [managedItem, setManagedItem] = useState<WorkItemView | null>(null);
=======
  const [managedItem, setManagedItem] = useState<WorkItemView | null>(null);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  useEffect(() => {
    if (!workTemplates) fetchWorkTemplates();
  }, []);
=======
  useEffect(() => {
    if (!workTemplates) fetchWorkTemplates();
  }, []);

  // BF-1149 (#2034 F394): a blocked or failed card offers what its work type allows. The types are read when the list gets its
  // first card, and again when the event connection changes: the vessel can have restarted with another configuration.
  const hasBlocked = blockedItems.length > 0;
  useEffect(() => {
    if (hasBlocked) void fetchWorkTypes();
  }, [hasBlocked, connected, fetchWorkTypes]);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const availableAgents = (bookableResources ?? []).filter(r => r.active && r.display_on_board);

  const refreshManaged = useCallback(async (
=======
  const refreshManaged = useCallback(async (
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
      setManagedView(ownership);
      setReassignItem(null);
=======
      setManagedView(ownership);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const sendChange = (
    item: WorkItemView, change: string, send: () => Promise<WorkItemOutcome>, onConfirmed?: () => void,
  ): void => {
    void routeMutation(item, async () => {
      const outcome = await send();
      if (outcome.ok) onConfirmed?.();
      else {
=======
  const sendChange = (item: WorkItemView, change: string, send: () => Promise<WorkItemOutcome>): void => {
    void routeMutation(item, async () => {
      const outcome = await send();
      if (!outcome.ok) {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    const stepsComplete = countCompletedWorkItemSteps(item.steps);
=======
    const stepsComplete = countCompletedWorkItemSteps(item.steps);
    const moves = showActions ? workItemMoves(workTypes, item) : null;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
        {showActions && (
          <div style={{ marginTop: 5, display: 'flex', gap: 4 }}>
            <button onClick={() => {
              void routeMutation(item, async () => {
                setReassignItem(reassignItem === item.id ? null : item.id);
              });
            }} style={actionBtnStyle}>Reassign</button>
            <button onClick={() => {
              sendChange(item, 'the cancellation', () => moveWorkItem(item.id, 'cancelled'));
            }} style={actionBtnStyle}>Cancel</button>
            {item.status === 'failed' && <button onClick={() => {
              sendChange(item, 'the retry', () => moveWorkItem(item.id, 'open'));
            }} style={actionBtnStyle}>Retry</button>}
          </div>
        )}
        {reassignItem === item.id && (
          <div style={{ marginTop: 4, display: 'flex', flexWrap: 'wrap', gap: 3 }}>
            {availableAgents.filter(a => a.resource_id !== agentUuid).map(a => (
              <button key={a.resource_id} onClick={() => {
                sendChange(
                  item, `the reassignment to ${a.callsign || a.agent_type}`,
                  () => assignWorkItem(item.id, a.resource_id),
                  () => setReassignItem(null),
                );
              }}
                style={{ ...actionBtnStyle, fontSize: 9 }}>
                {a.callsign || a.agent_type}
              </button>
            ))}
          </div>
        )}
        {/* BF-1146: under the buttons and, when it is open, the picker. */}
=======
        {moves && (moves.cancel || moves.retry) && (
          <div style={{ marginTop: 5, display: 'flex', gap: 4 }}>
            {moves.cancel && <button onClick={() => {
              sendChange(item, 'the cancellation', () => moveWorkItem(item.id, 'cancelled'));
            }} style={actionBtnStyle}>Cancel</button>}
            {moves.retry && <button onClick={() => {
              sendChange(item, 'the retry', () => moveWorkItem(item.id, 'open'));
            }} style={actionBtnStyle}>Retry</button>}
          </div>
        )}
        {moves?.note && (
          <div data-testid={`work-no-action-${item.id}`} style={{ marginTop: 5, fontSize: 10, color: '#8888a0' }}>
            {moves.note}
          </div>
        )}
        {/* BF-1146: under the buttons, or under the line in their place. */}
>>>>>>> REPLACE
```

`BookableResourceView` in PW's type import was unused before this change. It stays; name it in the report.

## 4. Tests

The cases mount the real tab on the real store, the real reconciler and the real ownership read. Only `fetch` is replaced, and M-4 and M-7 write the store's `connected` directly. The double lists its routes, and each case ends by asserting that no other request was made. The results on the base are by reading.

| Case | What it asserts | On the tree before this change |
|---|---|---|
| M-1 (12) | each built-in type, failed and blocked: exactly these buttons and this line | fails: Reassign is there |
| M-2 (7) | configured types, and a type the vessel does not list | fails: Reassign is there |
| M-3 | the types are not answered yet: no line, Cancel on blocked cards only; then the list decides | fails: Reassign is there |
| M-4 (3) | an error, no answer, and an answer without a list: as in M-3; a change of the connection reads again | fails: Reassign is there |
| M-5 | a snapshot as the vessel sends it leaves the buttons, and nothing is read again | fails: Reassign is there |
| M-6 | a snapshot with types replaces the list, also with an empty one | fails: Reassign is there |
| M-7 | the connection changes and reads overlap: the held list serves until a newer one is answered, and an older answer does not replace it | fails: `expect(typeReads()).toBe(2)` receives 0 |
| M-8 (2, guard) | Retry and Cancel send their transition, and the card leaves the list | passes |
| M-9 | a tab without a blocked or failed card reads no types and shows no button; the item fails, and the card says so | fails: after the item has failed, `expect(typeReads()).toBe(1)` receives 0 |
| M-10 | the item fails while its Cancel is on the way: the line, then BF-1146's note under it | fails: Reassign is there |

**Existing tests that name Reassign, Retry, Cancel of a card, or the assign action.** Searched with `assignWorkItem|moveWorkItem` and `Reassign|reassign|Retry` over `ui/src` and `ui/e2e`:

| Test | Fate | Why |
|---|---|---|
| `workItemChanges.bf1146` S-1, its assign run | retired (1) | the action is gone; the move's run stays |
| the same file, T-2 and T-3 | retired (2) | both are about the picker |
| the same file, T-1, T-4, T-5, T-6 | changed | their failed items take a configured type that allows both moves; no assertion changes |
| `workItemReconciliation`, the read-back after a change | 2 runs retired, 2 stay | the assign runs go, the move's runs stay |
| `WorkBoard.test`, `assignWorkItem calls correct endpoint` | retired (1) | the action is gone |
| `ProfileWorkTab.test`, `bookableResources provides agent list for reassign` | retired (1) | it filters its own list and calls no production code; the picker it describes is gone |
| `WorkBoard.ad1321`, `bf332`, `bf604` | changed | one unused mock line each |
| `ad1192OwnedWorkSurfaces`, `Profile blocks generic Cancel…` | changed | its task was failed and has no Cancel now; it becomes blocked. The assertions stay |
| `ui/e2e/ad1192-owned-steps.spec.ts`, `mountProfileWorkItem` | changed | it opened the managed steps by Reassign; its child is blocked (:708), so Cancel opens them |
| every other hit | unchanged | other screens' Retry, or a `moveWorkItem` of the board |

**TA-1.** New file `ui/src/__tests__/helpers/workTypes.ts`:

```ts
/* BF-1149 (#2034 F394): the vessel's work types for cases that need them. The six built-in ones are copied from
 * `BUILTIN_WORK_TYPES` (`src/probos/workforce.py:169-302`): the id, the terminal statuses and the transitions. The other
 * fields are placeholders, `requires_assignment` too, because the Work tab does not read them. */
import type { WorkTypeDefinitionView } from '../../store/types';

/** `terminal` and `moves` are separated by blanks; a move is `from>to`. */
export function workType(type_id: string, terminal: string, moves: string): WorkTypeDefinitionView {
  return {
    type_id, display_name: type_id, description: '', initial_status: 'open', terminal_statuses: terminal.split(' '),
    valid_transitions: moves.split(' ').map((move) => {
      const [from_status, to_status] = move.split('>');
      return { from_status, to_status, requires_assignment: false };
    }),
    supports_children: false, verification_required: false, default_priority: 3,
  };
}

export const BUILTIN_TYPES: readonly WorkTypeDefinitionView[] = [
  workType('card', 'done cancelled', 'draft>open draft>done draft>cancelled open>done open>cancelled'),
  workType('task', 'done failed cancelled', 'open>in_progress open>cancelled open>blocked in_progress>done '
    + 'in_progress>failed in_progress>cancelled in_progress>blocked blocked>in_progress blocked>cancelled'),
  workType('work_order', 'done failed cancelled', 'draft>open draft>cancelled open>scheduled open>cancelled open>blocked '
    + 'scheduled>in_progress scheduled>cancelled scheduled>blocked in_progress>review in_progress>failed '
    + 'in_progress>cancelled in_progress>blocked review>done review>in_progress review>failed blocked>in_progress '
    + 'blocked>cancelled'),
  workType('duty', 'done failed', 'scheduled>in_progress scheduled>blocked in_progress>done in_progress>failed '
    + 'in_progress>blocked blocked>in_progress blocked>cancelled'),
  workType('incident', 'done failed', 'open>in_progress open>blocked in_progress>review in_progress>failed '
    + 'in_progress>blocked review>done review>in_progress review>failed blocked>in_progress blocked>cancelled'),
  workType('crew_session', 'done failed', 'draft>open open>in_progress open>blocked open>failed in_progress>review '
    + 'in_progress>blocked in_progress>failed review>done review>blocked review>failed blocked>open blocked>in_progress '
    + 'blocked>review blocked>failed'),
];

/** A type from the configuration that allows both moves out of `failed`. */
export const FIELD_REPAIR = workType('field_repair', 'done cancelled',
  'open>in_progress in_progress>failed in_progress>blocked blocked>cancelled failed>open failed>cancelled');

/** The vessel's answer to `GET /api/work-types`. */
export const typesAnswer = (types: readonly WorkTypeDefinitionView[]) => (): Response => Response.json({ work_types: types });
```

**TA-2.** `ui/src/__tests__/helpers/workItemNetwork.ts`, eleven pairs:

```
<<<<<<< SEARCH
 *   POST /api/work-items, /api/work-items/{id}/transition, /api/work-items/{id}/assign, /api/work-items/from-template/{id}
=======
 *   POST /api/work-items, /api/work-items/{id}/transition, /api/work-items/from-template/{id}
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
 *        from `items`; every item is unmanaged
=======
 *        from `items`; every item is unmanaged
 *   GET  /api/work-types
 *        the answers a case planned, one each; after them the built-in types and `field_repair` (BF-1149)
 *   GET  /api/recreation/active
 *        no game; a state snapshot asks for it
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
import { useStore, workItemReconciler } from '../../store/useStore';
=======
import { useStore, workItemReconciler } from '../../store/useStore';
import { BUILTIN_TYPES, FIELD_REPAIR, typesAnswer } from './workTypes';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  plan(...answers: PlannedAnswer[]): void;
=======
  plan(...answers: PlannedAnswer[]): void;
  /** Answers for the next reads of the work types, one each. */
  planTypes(...answers: PlannedAnswer[]): void;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
const POST_ROUTE = /^\/api\/work-items(\/from-template\/[^/]+|\/[^/]+\/(transition|assign))?$/;
=======
const POST_ROUTE = /^\/api\/work-items(\/from-template\/[^/]+|\/[^/]+\/transition)?$/;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
export function installWorkItemNetwork(seed: readonly WorkItemView[]): WorkItemNetwork {
=======
/** Waits until a list of work types is in the store, for at most 20 turns. It does not fail by itself, so that a case fails
 *  on what the card shows. */
export async function typesSettled(): Promise<void> {
  await act(async () => {
    for (let turn = 0; turn < 20 && useStore.getState().workTypeDefinitions === null; turn += 1) {
      await new Promise(resolve => setTimeout(resolve, 0));
    }
  });
}

export function installWorkItemNetwork(seed: readonly WorkItemView[]): WorkItemNetwork {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const planned: PlannedAnswer[] = [];
=======
  const planned: PlannedAnswer[] = [];
  const plannedTypes: PlannedAnswer[] = [];
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const answerGet = (url: string): Response => {
=======
  const answerGet = (url: string): Response | Promise<Response> => {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    if (WORKSPACE_ROUTE.test(url)) return Response.json({ enabled: false });
=======
    if (WORKSPACE_ROUTE.test(url)) return Response.json({ enabled: false });
    if (url === '/api/work-types') return (plannedTypes.shift() ?? typesAnswer([...BUILTIN_TYPES, FIELD_REPAIR]))();
    if (url === '/api/recreation/active') return Response.json({ game: null });
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  // The store logs each request that failed. Only that log is taken away; any other error is printed.
  const print = console.error;
  vi.spyOn(console, 'error').mockImplementation((...args: unknown[]) => {
    if (!String(args[0]).startsWith('Work item request failed')) print(...args);
  });
=======
  // The store logs each request that failed. Only those logs are taken away; any other error is printed.
  const print = console.error;
  vi.spyOn(console, 'error').mockImplementation((...args: unknown[]) => {
    if (!/^(Work item request failed|Failed to fetch work types)/.test(String(args[0]))) print(...args);
  });
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    plan: (...answers) => { planned.push(...answers); },
=======
    plan: (...answers) => { planned.push(...answers); },
    planTypes: (...answers) => { plannedTypes.push(...answers); },
>>>>>>> REPLACE
```

**TA-3.** New file `ui/src/__tests__/workTabMoves.bf1149.test.tsx`:

```tsx
/** BF-1149 (#2034 F394, F395): a blocked or failed card of the Work tab offers the moves that its work type allows. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import { ProfileWorkTab } from '../components/profile/ProfileWorkTab';
import type { WorkItemView, WorkTypeDefinitionView } from '../store/types';
import { useStore } from '../store/useStore';
import {
  installWorkItemNetwork, isBefore, noAnswer, refusal, settled, typesSettled, workItem,
  type PlannedAnswer, type WorkItemNetwork,
} from './helpers/workItemNetwork';
import { BUILTIN_TYPES, FIELD_REPAIR, typesAnswer, workType } from './helpers/workTypes';

const FINAL = 'A failed item is final. To try again, create a new task.';
const NO_ACTION = 'Its work type allows no action here.';
const GENERATION = 'a'.repeat(32);

let net: WorkItemNetwork;

afterEach(async () => {
  await settled();
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  useStore.setState(useStore.getInitialState(), true);
  expect(net.unexpected).toEqual([]);
});

const mine = (id: string, title: string, overrides: Partial<WorkItemView>): WorkItemView =>
  workItem(id, title, { assigned_to: 'worf', ...overrides });

async function mount(items: WorkItemView[], ...types: PlannedAnswer[]): Promise<void> {
  net = installWorkItemNetwork(items);
  net.planTypes(...types);
  render(<ProfileWorkTab agentId="worf" />);
  await settled();
  await typesSettled();
}

// Title, its group, the header row, the card.
const cardOf = (title: string): HTMLElement => screen.getByText(title).parentElement!.parentElement!.parentElement!;

/** What a card offers and what it says in place of the buttons. */
const face = (title: string): { buttons: Array<string | null>; line: string | null } => ({
  buttons: within(cardOf(title)).queryAllByRole('button').map(button => button.textContent),
  line: within(cardOf(title)).queryByTestId(/^work-no-action-/)?.textContent ?? null,
});

const typeReads = (): number => net.reads.filter(url => url === '/api/work-types').length;
/** Whether the list in the store holds the type; `undefined` while no list was read. */
const listed = (type_id: string): boolean | undefined =>
  useStore.getState().workTypeDefinitions?.some(type => type.type_id === type_id);
// These two write the store's state of the connection. No socket is driven.
const reconnect = (): void => { act(() => { useStore.setState({ connected: true }); }); };
const disconnect = (): void => { act(() => { useStore.setState({ connected: false }); }); };

/** The item changes on the vessel, and the page hears of it. */
function becomes(item: WorkItemView, status: string): void {
  const next = { ...item, status, updated_at: 2 };
  net.items.set(item.id, next);
  act(() => { useStore.getState().applyWorkItemRecords([next]); });
}

/** A read of the types that stays unanswered until `release`. */
function heldTypes(): { answer: PlannedAnswer; release: (types: readonly WorkTypeDefinitionView[]) => Promise<void> } {
  let resolve!: (response: Response) => void;
  const pending = new Promise<Response>((done) => { resolve = done; });
  return {
    answer: () => pending,
    release: async (types) => {
      await act(async () => {
        resolve(typesAnswer(types)());
        // The store reads the answer within these turns.
        for (let turn = 0; turn < 5; turn += 1) await new Promise(next => setTimeout(next, 0));
      });
    },
  };
}

function snapshot(workforce: Record<string, unknown>): void {
  act(() => {
    useStore.getState().handleEvent({
      type: 'state_snapshot', timestamp: 1, stream: { generation: GENERATION, sequence: 0 },
      data: {
        agents: [], connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0, workforce,
      },
    });
  });
}

describe('BF-1149 what a card offers', () => {
  it.each([
    ['card', 'failed', [], FINAL],
    ['card', 'blocked', [], NO_ACTION],
    ['task', 'failed', [], FINAL],
    ['task', 'blocked', ['Cancel'], null],
    ['work_order', 'failed', [], FINAL],
    ['work_order', 'blocked', ['Cancel'], null],
    ['duty', 'failed', [], FINAL],
    ['duty', 'blocked', ['Cancel'], null],
    ['incident', 'failed', [], FINAL],
    ['incident', 'blocked', ['Cancel'], null],
    ['crew_session', 'failed', [], FINAL],
    ['crew_session', 'blocked', [], NO_ACTION],
  ] as Array<[string, string, string[], string | null]>)('M-1 built-in: %s, %s', async (work_type, status, buttons, line) => {
    await mount([mine('alpha', 'Alpha', { work_type, status })]);
    expect(face('Alpha')).toEqual({ buttons, line });
    expect(listed(work_type)).toBe(true); // premise: the card follows the list, not the want of one
  });

  it.each([
    ['field_repair', 'failed', ['Cancel', 'Retry'], null],
    ['reopen_only', 'failed', ['Retry'], null],
    ['cancel_only', 'failed', ['Cancel'], null],
    ['sealed', 'failed', [], FINAL],
    ['rerouted', 'failed', [], NO_ACTION],
    ['not_in_the_list', 'failed', ['Cancel', 'Retry'], null],
    ['not_in_the_list', 'blocked', ['Cancel'], null],
  ] as Array<[string, string, string[], string | null]>)('M-2 configured or unknown: %s, %s', async (work_type, status, buttons, line) => {
    await mount([mine('alpha', 'Alpha', { work_type, status })], typesAnswer([
      ...BUILTIN_TYPES, FIELD_REPAIR,
      workType('reopen_only', 'done', 'failed>open'),
      workType('cancel_only', 'done', 'failed>cancelled'),
      workType('sealed', 'done failed', 'failed>open failed>cancelled'), // the vessel refuses a terminal status first
      workType('rerouted', 'done', 'failed>review'),
    ]));
    expect(face('Alpha')).toEqual({ buttons, line });
    expect(listed(work_type)).toBe(work_type !== 'not_in_the_list'); // premise: a list was read
  });
});

describe('BF-1149 when the types are known', () => {
  it('M-3 until the types are answered a blocked card has Cancel and a failed one nothing; then the list decides', async () => {
    const types = heldTypes();
    await mount([
      mine('alpha', 'Alpha', { status: 'failed' }),
      mine('bravo', 'Bravo', { status: 'blocked' }),
      mine('charlie', 'Charlie', { status: 'blocked', work_type: 'crew_session' }),
    ], types.answer);
    expect(face('Alpha')).toEqual({ buttons: [], line: null });
    expect(face('Bravo')).toEqual({ buttons: ['Cancel'], line: null });
    expect(face('Charlie')).toEqual({ buttons: ['Cancel'], line: null });

    await types.release(BUILTIN_TYPES);
    await waitFor(() => expect(face('Alpha')).toEqual({ buttons: [], line: FINAL }));
    expect(face('Bravo')).toEqual({ buttons: ['Cancel'], line: null });
    expect(face('Charlie')).toEqual({ buttons: [], line: NO_ACTION });
  });

  it.each([
    ['an error', refusal(503, 'Workforce engine not enabled')],
    ['no answer', noAnswer],
    ['an answer without a list', () => Response.json({ detail: 'no list here' })],
  ] as Array<[string, PlannedAnswer]>)('M-4 a failed read takes nothing away, and a change of the connection reads again: %s', async (_name, answer) => {
    await mount([mine('alpha', 'Alpha', { status: 'failed' }), mine('bravo', 'Bravo', { status: 'blocked' })], answer);
    expect(face('Alpha')).toEqual({ buttons: [], line: null });
    expect(face('Bravo')).toEqual({ buttons: ['Cancel'], line: null });
    expect(typeReads()).toBe(1);

    reconnect();
    await typesSettled();
    expect(typeReads()).toBe(2);
    expect(face('Alpha')).toEqual({ buttons: [], line: FINAL });
    expect(face('Bravo')).toEqual({ buttons: ['Cancel'], line: null });
  });

  it('M-5 a snapshot as the vessel sends it leaves the types that were read', async () => {
    await mount([mine('alpha', 'Alpha', { status: 'failed', work_type: 'field_repair' })]);
    expect(face('Alpha')).toEqual({ buttons: ['Cancel', 'Retry'], line: null });
    snapshot({ work_items: [], bookings: [], resources: [] });
    await settled();
    expect(useStore.getState().liveGeneration).toBe(GENERATION); // premise: the snapshot was taken
    expect(face('Alpha')).toEqual({ buttons: ['Cancel', 'Retry'], line: null });
    expect(typeReads()).toBe(1);
  });

  it('M-6 a snapshot that carries a list of types replaces them, also with an empty one', async () => {
    await mount([mine('alpha', 'Alpha', { status: 'failed', work_type: 'field_repair' })]);
    expect(face('Alpha')).toEqual({ buttons: ['Cancel', 'Retry'], line: null });
    snapshot({
      work_items: [], bookings: [], resources: [],
      work_types: [workType('field_repair', 'done failed', 'blocked>cancelled')],
    });
    await settled();
    expect(face('Alpha')).toEqual({ buttons: [], line: FINAL });

    snapshot({ work_items: [], bookings: [], resources: [], work_types: [] });
    await settled();
    expect(face('Alpha')).toEqual({ buttons: ['Cancel', 'Retry'], line: null }); // no type is known now
  });

  it('M-7 after a change of the connection the old list serves until a newer one is answered, also when reads overlap', async () => {
    const [first, third, fourth] = [heldTypes(), heldTypes(), heldTypes()];
    await mount(
      [mine('alpha', 'Alpha', { status: 'failed', work_type: 'field_repair' })],
      first.answer, noAnswer, third.answer, fourth.answer,
    );
    reconnect();
    expect(typeReads()).toBe(2);
    await first.release([FIELD_REPAIR]); // the second read got no answer, so this older one is taken
    expect(face('Alpha')).toEqual({ buttons: ['Cancel', 'Retry'], line: null });
    expect(useStore.getState().workTypeDefinitions).toEqual([FIELD_REPAIR]);

    disconnect();
    reconnect();
    expect(typeReads()).toBe(4);
    expect(face('Alpha')).toEqual({ buttons: ['Cancel', 'Retry'], line: null });
    const newer = [workType('field_repair', 'done failed', 'blocked>cancelled')];
    await fourth.release(newer);
    expect(face('Alpha')).toEqual({ buttons: [], line: FINAL });
    expect(useStore.getState().workTypeDefinitions).toEqual(newer);
    await third.release([FIELD_REPAIR]); // older than the list that was taken
    expect(face('Alpha')).toEqual({ buttons: [], line: FINAL });
    expect(useStore.getState().workTypeDefinitions).toEqual(newer);
  });
});

describe('BF-1149 while he works', () => {
  it.each([
    ['Retry', { status: 'failed', work_type: 'field_repair' }, 'open'],
    ['Cancel', { status: 'blocked' }, 'cancelled'],
  ] as Array<[string, Partial<WorkItemView>, string]>)('M-8 %s is sent and, once taken, the card leaves the list', async (name, state, status) => {
    await mount([mine('alpha', 'Alpha', state)]);
    net.plan(net.take('alpha', { status }));
    fireEvent.click(within(cardOf('Alpha')).getByRole('button', { name }));
    await waitFor(() => expect(screen.queryByText(/^Blocked \/ Failed/)).toBeNull());
    expect(net.posts).toEqual([['/api/work-items/alpha/transition', { status }]]);
  });

  it('M-9 without a blocked or failed card nothing is read; when the item fails, its card says that this is final', async () => {
    const alpha = mine('alpha', 'Alpha', { status: 'in_progress' });
    await mount([alpha]);
    expect(typeReads()).toBe(0);
    expect(face('Alpha')).toEqual({ buttons: [], line: null });

    becomes(alpha, 'failed');
    await typesSettled();
    expect(typeReads()).toBe(1);
    expect(face('Alpha')).toEqual({ buttons: [], line: FINAL });
  });

  it('M-10 the item fails while its Cancel is on the way: the line stands, and the note of the refusal under it', async () => {
    const alpha = mine('alpha', 'Alpha', { status: 'blocked' });
    await mount([alpha]);
    const answer = net.hold();
    fireEvent.click(within(cardOf('Alpha')).getByRole('button', { name: 'Cancel' }));
    await waitFor(() => expect(net.posts).toEqual([['/api/work-items/alpha/transition', { status: 'cancelled' }]]));
    becomes(alpha, 'failed');
    expect(face('Alpha')).toEqual({ buttons: [], line: FINAL });

    answer(refusal(404, 'Work item not found or invalid transition')());
    const note = await within(cardOf('Alpha')).findByRole('alert');
    expect(note.textContent)
      .toBe('The vessel did not confirm the cancellation (404: Work item not found or invalid transition).');
    expect(face('Alpha')).toEqual({ buttons: [], line: FINAL });
    expect(isBefore(screen.getByText(FINAL), note)).toBe(true);
  });
});
```

**TA-4.** `ui/src/__tests__/workItemChanges.bf1146.test.tsx`, eight pairs:

```
<<<<<<< SEARCH
import type { BookableResourceView, WorkItemView } from '../store/types';
=======
import type { WorkItemView } from '../store/types';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  installWorkItemNetwork, isBefore, noAnswer, refusal, serverError, settled, workItem,
=======
  installWorkItemNetwork, isBefore, noAnswer, refusal, serverError, settled, typesSettled, workItem,
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  it.each([
    ['moveWorkItem', '/api/work-items/alpha/transition', { status: 'done' }, 'done'],
    ['assignWorkItem', '/api/work-items/alpha/assign', { resource_id: 'laforge' }, 'laforge'],
  ] as const)('S-1 %s returns its outcome, and reads the item back only when it was taken', async (action, url, body, argument) => {
=======
  it('S-1 moveWorkItem returns its outcome, and reads the item back only when it was taken', async () => {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    const change = () => useStore.getState()[action]('alpha', argument);
=======
    const change = () => useStore.getState().moveWorkItem('alpha', 'done');
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    expect(net.posts).toEqual(Array.from({ length: 4 }, () => [url, body]));
=======
    expect(net.posts).toEqual(Array.from({ length: 4 }, () => ['/api/work-items/alpha/transition', { status: 'done' }]));
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
describe("BF-1146 the Work tab's Cancel, Retry and Reassign", () => {
  const WORF: BookableResourceView = {
    resource_id: 'worf', resource_type: 'crew', agent_type: 'SecurityAgent', callsign: 'Worf', capacity: 1, calendar_id: null,
    department: 'Security', characteristics: [], display_on_board: true, active: true,
  };
  const LAFORGE: BookableResourceView = { ...WORF, resource_id: 'laforge', agent_type: 'EngineeringAgent', callsign: 'LaForge' };
  const failed = (id: string, title: string): WorkItemView => workItem(id, title, { status: 'failed', assigned_to: 'worf' });
=======
describe("BF-1146 the Work tab's Cancel and Retry", () => {
  // BF-1149: a configured type that allows both moves out of `failed`. No built-in type does.
  const failed = (id: string, title: string): WorkItemView =>
    workItem(id, title, { status: 'failed', work_type: 'field_repair', assigned_to: 'worf' });
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    useStore.setState({ bookableResources: [WORF, LAFORGE] });
    render(<ProfileWorkTab agentId="worf" />);
    await settled();
=======
    render(<ProfileWorkTab agentId="worf" />);
    await settled();
    await typesSettled();
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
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
=======
  it('T-4 each card keeps its own line, whatever the order of the answers', async () => {
>>>>>>> REPLACE
```

**TA-5.** `ui/src/store/__tests__/workItemReconciliation.test.ts`, two pairs:

```
<<<<<<< SEARCH
  it.each(['moveWorkItem', 'assignWorkItem'] as const)('a successful %s reads the item back', async (action) => {
    const urls = answer((url) => (url.endsWith('/x') ? reply(503, {}) : reply(200, {})));
    await useStore.getState()[action]('x', 'in_progress');
=======
  it('a successful moveWorkItem reads the item back', async () => {
    const urls = answer((url) => (url.endsWith('/x') ? reply(503, {}) : reply(200, {})));
    await useStore.getState().moveWorkItem('x', 'in_progress');
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  it.each(['moveWorkItem', 'assignWorkItem'] as const)('a refused %s reads nothing back', async (action) => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => {});
    const urls = answer(() => reply(409, { detail: 'refused' }));
    await useStore.getState()[action]('x', 'in_progress');
=======
  it('a refused moveWorkItem reads nothing back', async () => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => {});
    const urls = answer(() => reply(409, { detail: 'refused' }));
    await useStore.getState().moveWorkItem('x', 'in_progress');
>>>>>>> REPLACE
```

**TA-6.** `ui/src/__tests__/WorkBoard.test.ts`:

```
<<<<<<< SEARCH
  it('assignWorkItem calls correct endpoint', async () => {
    const mockFetch = vi.fn().mockResolvedValue({ ok: true });
    global.fetch = mockFetch as any;
    await useStore.getState().assignWorkItem('w1', 'res-1');
    expect(mockFetch).toHaveBeenCalledWith('/api/work-items/w1/assign', expect.objectContaining({
      method: 'POST',
      body: JSON.stringify({ resource_id: 'res-1' }),
    }));
  });

  it('createWorkItem calls correct endpoint', async () => {
=======
  it('createWorkItem calls correct endpoint', async () => {
>>>>>>> REPLACE
```

**TA-7.** `ui/src/__tests__/WorkBoard.ad1321.test.tsx`:

```
<<<<<<< SEARCH
    assignWorkItem: vi.fn(),
    createFromTemplate: vi.fn(),
=======
    createFromTemplate: vi.fn(),
>>>>>>> REPLACE
```

**TA-8.** `ui/src/__tests__/WorkBoard.bf332.test.tsx`:

```
<<<<<<< SEARCH
    assignWorkItem: vi.fn(),
    createFromTemplate: vi.fn(),
=======
    createFromTemplate: vi.fn(),
>>>>>>> REPLACE
```

**TA-9.** `ui/src/__tests__/WorkBoard.bf604.test.tsx`:

```
<<<<<<< SEARCH
    assignWorkItem: vi.fn(),
    createFromTemplate: vi.fn(),
=======
    createFromTemplate: vi.fn(),
>>>>>>> REPLACE
```

**TA-10.** `ui/src/__tests__/ad1192OwnedWorkSurfaces.test.tsx`, four pairs:

```
<<<<<<< SEARCH
const moveWorkItem = vi.fn(async () => ({ ok: true as const }));
const assignWorkItem = vi.fn(async () => ({ ok: true as const }));
=======
const moveWorkItem = vi.fn(async () => ({ ok: true as const }));
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    assignWorkItem,
    liveArtifactRefresh: null,
=======
    liveArtifactRefresh: null,
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  moveWorkItem.mockClear();
  assignWorkItem.mockClear();
=======
  moveWorkItem.mockClear();
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    vi.mocked(fetchOwnedSteps).mockResolvedValueOnce(managedView());
=======
    useStore.setState({ workItems: [item({ status: 'blocked' })] }); // BF-1149: a failed task has no Cancel
    vi.mocked(fetchOwnedSteps).mockResolvedValueOnce(managedView());
>>>>>>> REPLACE
```

**TA-11.** `ui/src/__tests__/ProfileWorkTab.test.ts`, two pairs:

```
<<<<<<< SEARCH
import type { WorkItemView, BookableResourceView, BookingView, Agent } from '../store/types';
=======
import type { WorkItemView, BookingView, Agent } from '../store/types';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    expect(mine).toHaveLength(0);
  });

  it('bookableResources provides agent list for reassign', () => {
    const resources: BookableResourceView[] = [
      { resource_id: 'res-1', resource_type: 'crew', agent_type: 'SecurityAgent', callsign: 'Worf', capacity: 1, calendar_id: null, department: 'Security', characteristics: [], display_on_board: true, active: true },
      { resource_id: 'res-2', resource_type: 'crew', agent_type: 'EngineeringAgent', callsign: 'LaForge', capacity: 1, calendar_id: null, department: 'Engineering', characteristics: [], display_on_board: true, active: true },
    ];
    useStore.setState({ bookableResources: resources });
    const available = useStore.getState().bookableResources!.filter(r => r.active && r.display_on_board);
    expect(available).toHaveLength(2);
  });
});
=======
    expect(mine).toHaveLength(0);
  });
});
>>>>>>> REPLACE
```

**TA-12.** `ui/e2e/ad1192-owned-steps.spec.ts`:

```
<<<<<<< SEARCH
  await expect(page.getByRole('button', { name: 'Reassign', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Reassign', exact: true }).click();
=======
  await expect(page.getByRole('button', { name: 'Cancel', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Cancel', exact: true }).click();
>>>>>>> REPLACE
```

## 5. Enumeration

All searches at the anchor tree, over `ui/src` and `ui/e2e`.

| Name | Places | After |
|---|---|---|
| `assignWorkItem` | ST:1082, 3042; PW:56, 300; WB:250; ten test files or lines named in section 4 | none |
| `changeWorkItem` | ST:3041, 3042, 4353 | one caller; takes the status |
| `workTypeDefinitions` | ST:646, 1818, 3070, 3522; `WorkBoard.test.ts:249-255` sets and reads it itself | read by PW; two writers |
| `fetchWorkTypes` | ST:1087, 3065 | called by PW |
| `sendChange`, `routeMutation` | PW:174, 204, 282, 287, 290, 298 | the two buttons |
| `availableAgents`, `reassignItem` | PW:81, 157, 188, 283, 294, 296, 301 | gone |
| `connected` | ST:658, written at ST:2043 | PW is one more reader |
| `installWorkItemNetwork` | `workItemChanges.bf1146`, `WorkBoard.createForms.bf1147` | and the new file. The board reads no types |

**Files that mount the real tab and are not changed.** Searched with `<(AgentProfilePanel|ProfileWorkTab)\b` and `ProfileWorkTab['"]` over `ui/src`, then for a press of Work with `'Work'|/\^Work\$/`: every other file that mounts the panel mocks the tab or never presses Work. `ProfileWorkTab.create`, `innerLayers.focusReturn.ad1308s3a` and `AgentProfilePanel.escapeTabs.ad1308s2` seed no work item, so they send no new request. `ui/src/__tests__/AgentProfilePanel.avatarPlacement.test.tsx` mounts the real panel and presses Work (:145-146). It seeds no work item and answers the tab's reads with `{}` (:101-104), so it sends none either; the whole UI suite runs it. `WorkStateReconciliation.issue1375` mounts it with a failed and a blocked item (:708-732); its double answers the new read with a 404 (:560), which changes no state.

**Browser specs.** Those that name the tab's reads among the requests they allow (`ad1308s3a`, `ad1308s3c`, `ad1312s3`, `ad1312s4`, `bf1064`) serve empty work-item pages. `meeting-avatars` opens the tab too (:565), and the tab's API reads there fall through to an abort (:20, 487-492). So none of them sees the new read.

## 6. Mutation table

29 rows. Each `old` is a part of one line and occurs once in its file on the final tree. "(none)" removes it. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test. `\|` stands for `|`.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | MV | `cancel: !failed, retry: false` | `cancel: false, retry: false` | M-3, M-4 |
| 2 | MV | the same as row 1 | `cancel: true, retry: false` | M-3, M-4 |
| 3 | MV | the same as row 1 | `cancel: !failed, retry: failed` | M-3, M-4 |
| 4 | MV | `cancel: true, retry: failed` | `cancel: false, retry: failed` | M-2 [not_in_the_list] |
| 5 | MV | the same as row 4 | `cancel: true, retry: false` | M-2 [not_in_the_list, failed] |
| 6 | MV | the same as row 4 | `cancel: true, retry: true` | M-2 [not_in_the_list, blocked] |
| 7 | MV | `type.terminal_statuses.includes(item.status) ? []` | `false ? []` | M-2 [sealed] |
| 8 | MV | `.filter(move => move.from_status === item.status)` | (none) | M-1 [card] |
| 9 | MV | `const cancel = next.includes('cancelled');` | `const cancel = next.length > 0;` | M-1 [crew_session, blocked], M-2 [reopen_only] |
| 10 | MV | `const retry = failed && next.includes('open');` | `const retry = next.includes('open');` | M-1 [crew_session, blocked] |
| 11 | MV | `failed && next.length === 0 ?` | `failed ?` | M-2 [rerouted] |
| 12 | MV | the same as row 11 | `next.length === 0 ?` | M-1 [card, blocked] |
| 13 | ST | `...(Array.isArray(wf.work_types) ? { workTypeDefinitions: wf.work_types } : {}),` | `workTypeDefinitions: Array.isArray(wf.work_types) ? wf.work_types : null,` | M-5 |
| 14 | ST | the same as row 13 | (none) | M-6 |
| 15 | ST | `if (!Array.isArray(data.work_types) \|\| read < _workTypeReadTaken) return;` | `if (read < _workTypeReadTaken) return; data.work_types = data.work_types \|\| [];` | M-4 [an answer without a list] |
| 16 | ST | `if (outcome.ok) workItemReconciler.invalidate(itemId);` | `workItemReconciler.invalidate(itemId);` | S-1 |
| 17 | PW | `if (hasBlocked) void fetchWorkTypes();` | `void fetchWorkTypes();` | M-9 |
| 18 | PW | `}, [hasBlocked, connected, fetchWorkTypes]);` | `}, [connected, fetchWorkTypes]);` | M-9 |
| 19 | PW | the same as row 18 | `}, [hasBlocked, fetchWorkTypes]);` | M-4, M-7 |
| 20 | PW | `const moves = showActions ? workItemMoves(workTypes, item) : null;` | `const moves = workItemMoves(workTypes, item);` | M-9 |
| 21 | PW | `(moves.cancel \|\| moves.retry)` | `moves.cancel` | M-2 [reopen_only] |
| 22 | PW | `{moves.cancel && <button` | `{true && <button` | M-2 [reopen_only] |
| 23 | PW | `{moves.retry && <button` | `{true && <button` | M-1 [task, blocked] |
| 24 | PW | `moveWorkItem(item.id, 'open')` | `moveWorkItem(item.id, 'in_progress')` | M-8 [Retry], T-1 |
| 25 | PW | `{moves.note}` | `{null}` | M-1 |
| 26 | PW | `if (!outcome.ok) {` | `if (!outcome.ok && outcome.status === 200) {` | M-10, T-1 |
| 27 | ST | `Array.isArray(wf.work_types) ?` | `wf.work_types?.length ?` | M-6 |
| 28 | ST | `\|\| read < _workTypeReadTaken` | (none) | M-7 |
| 29 | ST | `read < _workTypeReadTaken` | `read < _workTypeReadsAsked` | M-7 |

The campaign runs once, on the reviewed tree. Its baseline is TA-3 and the file of TA-4: 30 + 18 = 48 runs. Record the base tree and the sha256 of MV, ST, PW and WB.

## 7. Milestones

One Builder delegation, about 35 tool calls; stop and report at 90. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** The base is `origin/main`, `9ad98d9eb` or later. Run `git diff --stat 9ad98d9eb origin/main --` over ST, PW, WB, PY, RT, `src/probos/ws_event_stream.py`, `ui/src/store/workTabForms.ts`, `ui/src/store/types.ts` and the files of section 4 and of Runs B and C.
   - On a base later than `9ad98d9eb`, also when the diff is empty: repeat the searches of section 5 and of section 15's Absence Verified, and read again the lines that section 2's rules and Limits and section 15's tables name. A new hit, or a line that no longer says it, goes to the Architect.
   - Empty, and all of that holds: build as written.
   - Not empty: run the block checker. Ask the Architect if a hunk lies in a function that a block changes, or if PY, RT or `ws_event_stream.py` changed what sections 1, 2 or 15 say.
2. **Compares TA-1 with the registry.** Print each built-in type's terminal statuses and `from>to` pairs from the tree under build, with `PYTHONPATH=src`:

   `d:/ProbOS/.venv/Scripts/python.exe -c "from probos.workforce import BUILTIN_WORK_TYPES as B; [print(k, sorted(v.terminal_statuses), ' '.join(t.from_status+'>'+t.to_status for t in v.valid_transitions)) for k, v in B.items()]"`

   Six types; the sets must be equal to those of `BUILTIN_TYPES`. A difference goes to the Architect.
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b` (tests included, `strict`), the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
4. **Measures the base counts** and the `not wrapped in act` lines of each file of Runs A, B and C.

| Run | Files |
|---|---|
| A (2) | `ui/src/__tests__/workTabMoves.bf1149`, `ui/src/__tests__/workItemChanges.bf1146` |
| B (8) | in `ui/src/__tests__/`: `WorkBoard.test.ts`, `WorkBoard.bf332`, `WorkBoard.bf604`, `WorkBoard.ad1321`, `WorkBoard.createForms.bf1147`, `ad1192OwnedWorkSurfaces`, `ProfileWorkTab.test.ts`; and `ui/src/components/profile/ProfileWorkTab.create` |
| C (5) | `ui/src/__tests__/WorkStateReconciliation.issue1375`, `ui/src/store/__tests__/workItemReconciliation`; in `ui/src/components/profile/__tests__/`: `innerLayers.focusReturn.ad1308s3a`, `AgentProfilePanel.escapeTabs.ad1308s2`; `ui/src/navigation/__tests__/singleEntry.guard.ad1308` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** The base column is what BF-1146's records say for its final tree. It was not measured for this prompt.

| Run | Base | After M2 | Act lines on the base, by the same records |
|---|---|---|---|
| A | `bf1146` 21; the other is new | 30 and 18 | 0 |
| B | 81: `WorkBoard.test` 20, `bf332` 5, `bf604` 3, `ad1321` 8, `createForms` 12, `ad1192` 5, `ProfileWorkTab.test` 11, `create` 17 | 79: `WorkBoard.test` 19, `ProfileWorkTab.test` 10, the others unchanged | 8, all in `create` |
| C | 214: `issue1375` 32, `workItemReconciliation` 156, `innerLayers` 15, `escapeTabs` 7, `singleEntry` 4 | 212: `workItemReconciliation` 154, the others unchanged | 6: 4 in `issue1375`, 2 in `escapeTabs` |

Count the act lines by the `stderr | <file>` headers of `--reporter=verbose`. Each file's count must equal its measured base count, and the new file is expected to read 0. Where it differs, run that file three times on each tree and report the counts. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 to TA-4 on the base; Run A | `workTabMoves.bf1149`: 30 run, 28 fail, both runs of M-8 pass. `workItemChanges.bf1146`: 18 passed |
| M2 | MV-1, ST-1, WB-1, PW-1, TA-5 to TA-12; Runs A, B and C | A 30 and 18, B 79, C 212, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, and the changed browser spec | exit 0; section 12's counts; 29 rows killed; the spec passes |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

The browser spec: `npx playwright test --config playwright.ad1192.config.ts -g "Profile mounted child"` in `ui/`. It starts its own backend. Run it on the base first. If it fails there too, or cannot run on this host, say so in the Build notes; it then counts as not run.

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The vessel, its routes and its transitions. It still decides each request.
- BF-1146's notes, their words, and when a list that he collapsed is opened.
- The ownership read before each press, its error lines and the managed controls it opens.
- The tab's two create forms, its other lists, and which items they hold.
- The Work Board. Its failed, blocked and cancelled items are buttons that open the details, not cards that can be dragged (WB:849-866). A drop that the vessel does not confirm still shows BF-1146's line.
- How the snapshot treats bookings, resources and templates.

## 9. Follow-ups (not here)

All by reading. Search for duplicates before filing.

**Closed by this change on #2034,** after the merge:

- F394 and F395: repaired as decided.
- F397 and F398: **moot, not repaired.** The picker they describe is gone.
- F399: repaired (WB-1).

**New rows for #2034:**

- **The event stream's snapshot blanks what it does not carry** (P3, ordinary reach). It has no templates and sends empty bookings and resources (RT:122-126), and the handler turns each into `null` (ST:3520-3523). So a snapshot clears the templates that were read, and a Work tab or a board that is already open starts no new read, because both read them only when they mount (PW:144-146, WB:290-292). A read that is on its way at that moment can still fill them (ST:3080). `bookableResources` and `workBookings` stay empty with this vessel, so the board's department and agent filters have no entries and a card shows no tokens. This change keeps only the work types.
- **A managed item without a move cannot open its managed controls anew in the Work tab** (P4, ordinary reach). Controls that are already open stay. See Limits. A button of its own would be clearer than a Cancel that opens them.
- **The board does not show which columns the vessel allows for a card** (P4, ordinary reach). A drop is refused after the fact. The list that this change reads could answer it before.
- **The page does not check the entries of the list of types** (P3, injected-only). An array is taken as it comes, and a `null` entry makes the tab throw while it draws a card (MV's `find`). The vessel builds each entry itself (PY:150-166; RT:138), and the page takes the templates the same way (ST:3080).

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. For each built-in type, section 2's table agrees with PY:169-302 cell by cell, and the card shows what the table says.
2. With a list in the store, a button is shown only if `validate_transition` would allow its move for the item's type and status as the page last read them.
3. With `null` in the store, a failed card shows neither a button nor a line, and a blocked one shows Cancel.
4. A failed read, an answer without a list, and a snapshot without types never change the list in the store. An older answer never replaces the list of a newer read.
5. After a change of the connection the types are read again if the tab shows a blocked or failed card.
6. No path in `ui/src` sends `POST /api/work-items/{id}/assign`.
7. Each retired test is about something that is gone, and no kept assertion got weaker.
8. The comments, the card's two lines and section 2's Limits say what the code does.

## 11. Tracking

- **Number:** BF-1149, claimed on #2173 (`8131141317`). The Architect searched the commit subjects of all refs and the text files of this tree on 2026-12-27 and found no other use. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree.
- **DECISIONS.md** (M3), with the build's date:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1149 -- the Work tab offers only the moves a work item's type allows (2026-12-27, #2034 F394 and F395)
- **The rule.** On a blocked or failed card of the Work tab, Cancel and Retry follow the item's work type as the vessel applies it. A status that the type lists as terminal allows neither. Otherwise Cancel needs a transition to `cancelled`, and Retry needs a failed item and a transition to `open`. A type that is not in the vessel's list keeps Cancel, and Retry on a failed card. Where the list leaves neither, the card says so. This replaces BF-1146's "the buttons stay" for the Work tab; the vessel still decides each move that is sent.
- **A failed item of a built-in type is final, and the tab does not move an assigned item to another agent.** Decided on the same day, with no change in the vessel. Trying again, or giving the work to someone else, means a new task. A configured type can allow a move out of `failed`. The generic Reassign left the tab; managed steps keep their own.
- **Until the types are read,** a blocked card keeps Cancel, and a failed one shows neither a button nor a claim. A failed read does not change a list that is held.
- **A snapshot without work types does not clear them.** The event stream's snapshot carries none, so the list that was read stays. It is read again when the connection changes while the tab shows a blocked or failed card, and an older answer does not replace a list taken from a newer read.
- **Rejected.** Disabled buttons, one request per card, and a Retry that needs a new transition in the vessel.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers.
  - Heading: `**BF-1149 (<date>), #2034 -- the Work tab offers only the moves a work item's type allows.**`
  - The ledger reads a status word in the first 120 characters of either heading (`scripts/gen_ad_ledger.py:137-150`), so neither may hold one. RUN on both headings, with the date filled in: `grep -i -c -w -E "RETIRED|ABANDONED|WITHDRAWN|SUPERSEDED|DEFERRED|POSTPONED|CLOSED|SHIPPED|STAGED|LANDED|OPEN"`. FOUND: 0.
  - Remaining: the four new rows of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request, one gate, anchored on #2034. Title: `HXI: the Work tab offers only the moves a work item's type allows`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1149: the Work tab offers only the moves a work item's type allows (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1149 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - Once the page has read the work types, a blocked or failed card of the Work tab shows Cancel and Retry only where the item's work type allows them. A work type that the vessel does not know keeps Cancel, and Retry on a failed card.
  - A failed item of a built-in type then has neither and says: "A failed item is final. To try again, create a new task."
  - The generic Reassign is gone, because the vessel does not assign an item that has an assignee. For a blocked item whose type allows Cancel and that has no managed steps: Cancel, then create a new task in the other crew member's Work tab. Managed steps keep their own Reassign.
  - Until the page has read the work types, a blocked card keeps Cancel and a failed card shows nothing in that place.
  - A card with neither Cancel nor Retry cannot open the managed steps of its item. The Work Board can. Managed controls that are already open stay.
- `npx tsc -b`, and the whole UI suite on the candidate. The base is 601 files, 7,363 passed, 1 skipped, on `9ad98d9eb`. This change adds 1 file and 30 runs and retires 7: **602 files, 7,386 passed, 1 skipped.** With BF-1148 merged (3 files and 34 runs by its revision 4): **605 files, 7,420 passed, 1 skipped.** If the merged main's `ui/` tree is neither `28823d0ec75b` nor that tree with BF-1148 alone, measure the base again first: three shards of one worker each through the guarded wrapper, added up.

**No browser probe of its own.** The late snapshot, the failed read and the change of the connection are states of the store, and M-3 to M-7 set them on the real store. M-5 and M-6 send a snapshot through its event handler. M-3, M-4 and M-7 answer the read, and M-4 and M-7 write `connected` directly. No case drives a socket, so the order of a real close, open and snapshot is not shown. The new line is one text element in the place of the buttons. The changed browser spec covers a press on a real blocked child.

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel:

1. Open the Work tab of a crew member with a failed item of a built-in type. Once the page has read the work types, the card says that a failed item is final, and has neither Cancel nor Retry. While the page holds no list of types, also after a failed read, that place is blank. If a later read fails, the card still follows the list that is held.
2. Open one with a blocked item whose type allows Cancel, such as the built-in `task`. Once the page has read the work types, the card has Cancel, and neither Retry nor the generic Reassign.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 29 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. TA-1 equals the vessel's registry, as step 2 of section 7 compares them.
5. No file changes but those of sections 3, 4 and 11.
6. Every departure from a block is in the Build notes with its reason.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** AD-498 made the work types and their transitions and sent them to the page in the store's own snapshot (PY:12103-12109); the event stream's bounded snapshot leaves them out. BF-1146 made refusals visible and kept every button. BF-1120 keeps the create forms that the new line points to. AD-1192 made each press ask for ownership first, which is why the buttons were also the way to managed steps.

**External.** Not searched: this is ProbOS's own rule applied to two buttons.

**Blind spots**

- How often a configured work type is used is not known. `config/system.yaml:1891` has none, so on that configuration Retry appears for no type in the list.
- A type's rule can allow a move that does not go through. For managed steps the press sends nothing and opens their controls. For an unmanaged item whose move is sent and not confirmed, the note says so.

## 15. Verified Against Codebase (2026-12-27, tree `9ad98d9eb`)

**The premises of the main lane's decision**

| Premise | Where | Holds |
|---|---|---|
| a terminal status is refused first; an unknown type is permitted | PY:325-337 | yes |
| no built-in type has a transition out of `failed` | PY:169-302 | yes |
| the notice that work has ended is sent once for each item, recipient and kind | PY:11276-11287 | yes |
| the status tool counts `failed` as a status after which no work occurs | `src/probos/tools/work_item_status_tool.py:37-40` | yes |
| a pushed item whose booking started is not run again | PY:11394-11397 | yes |
| an item with an assignee or a terminal status is not assigned; an assignment writes `scheduled` | PY:11418-11424, 11326-11334 | yes |
| `GET /api/work-types` returns transitions and terminal statuses | RT:132-138; PY:150-166 | yes |
| for a blocked item the way is Cancel | PY:200, 228, 248, 269 | for `task`, `work_order`, `duty` and `incident`. `crew_session` has no such transition (PY:280-295) and is refused as a type (PY:10804-10805). So a blocked card can also be left without a move |

**Not in the decision**

| Claim | Where |
|---|---|
| the event stream's snapshot has no `work_types` and sends empty resources | RT:106-126; `src/probos/ws_event_stream.py:290-298, 698` |
| the handler then clears the list | ST:3517-3524 |
| the store's `connected` follows the event socket | `ui/src/hooks/useWebSocket.ts:31-35, 48-51`; ST:2040-2049 |
| the registry is filled when the store is constructed | PY:2821-2833 |
| a list read returns `crew_session` items too | PY:7804-7842 has no such filter |
| the tab lists items last read as assigned to its agent, so a transition that needs an assignee is not left out by the rule | PW:107; PY:9130-9139 |
| the vessel's 404 covers a missing item and a transition that is not allowed | RT:359-360 |
| type checks are strict on the tests too; unused names are allowed | `ui/tsconfig.json:14-16, 21` |

### Absence Verified

- **`fetchWorkTypes` has no caller.** RUN: Grep `workTypeDefinitions|fetchWorkTypes|WorkTypeDefinitionView|work_types` over `ui/src`. FOUND: ST:22, 646, 1087, 1818, 3065, 3070, 3522; `types.ts:1040`; `WorkBoard.test.ts:249-255`. HOLDS.
- **Nothing else writes `bookableResources`.** RUN: Grep `bookableResources|workTemplates` over `ui/src`. FOUND: in production code one writer, ST:3521, and readers in PW and WB. HOLDS.
- **No other registration of a work type in the vessel.** RUN: grep `work_type_registry\.register` over `src`, `tests`, `scripts` and `ui/e2e`. FOUND: PY:2831 and one test. HOLDS.
- **No production user of `assignWorkItem` but the tab.** RUN: Grep `assignWorkItem|moveWorkItem` over `ui`. FOUND: PW:56, 300; WB:250 reads it without use; ST. HOLDS.
- **The new names are free.** RUN: grep `BF-1149|BF-1150|workItemMoves|workTabMoves` and Grep `_workTypeRead` over the `md`, `ts`, `tsx` and `py` files of the tree. FOUND: none. HOLDS.
- **Only `assignWorkItem` sends the assign route.** RUN: Grep `/assign\b` over `ui/src`. FOUND: tests and the test helper only; the store builds the path from its `action` (ST:3042, 4353). HOLDS.
- **No source or test file is shared with BF-1148.** RUN: grep `^\*\*[A-Z]{2}-[0-9]+\.\*\*` over its prompt, revision 4, for the files of its blocks. FOUND: `speechPlaying.ts`, `voice.ts`, `conversationController.ts`, `ProfileChatTab.tsx`, six test files of the audio and chat code, and `ui/src/test/setup.ts`. None is a file of sections 3 and 4. HOLDS. Shared, by its section 11: `DECISIONS.md`, `PROGRESS.md` and the ledger pair.

## Build notes

Built on 2026-12-28 (clock times below are UTC, written with `Z`), from the branch `fix/bf-1149-the-work-tab-offers-only-the-moves-a-work-items-type-allows-20261228` in the work tree `D:\ProbOS-worktrees\speech-hxi-f159`, cut from `origin/main` `7505c63cd` (the merge of #2295, 2026-12-28 13:26:59Z; its `ui` tree is `3351c9b2f7406150465176fe3c70406a7df7af71`). One change for #2034 (F394 and F395): **BF-1149**: the Work tab offers only the moves a work item's type allows. UI and documents only; no new AD number. The number BF-1149 was claimed on #2173 (`8131141317`). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record. The change is one of three that go to the same gate as a batch (BF-1149, BF-1150 and BF-1151, all slices of #2034): each keeps its own contract, Builder run, code review, mutation campaign and commits; the batch's merge of `origin/main` and its whole-suite run are described in the paragraph on the suite.

### What was built

- **The contract** `prompts/bf-1149-the-work-tab-offers-only-the-moves-a-work-items-type-allows.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-27 and revised twice (revision 1 after contract review round 1, revision 2 after round 2); the pull request holds revision 2, committed first as `f1625f57f736d133dafef0742fab3fc1ea906c3a` (2026-12-28 13:33Z; 1,365 lines before these notes were appended). Its review is in Review. The DECISIONS entry is the contract's own, with the build's date in its heading and one phrase changed (see Departures); the orchestrator pastes it. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1149: the Work tab offers only the moves a work item's type allows.** On a blocked or failed card Cancel, Retry and Reassign were offered whatever the work type and could be dead (no built-in type has a transition out of `failed`; the vessel refuses to assign an item that has an assignee). Now a new module, `ui/src/store/workItemMoves.ts` (MV), says what a card offers from the list of work types. **The rule:** a status that the type lists as terminal allows neither move; otherwise Cancel needs a transition to `cancelled`, and Retry needs a failed item and a transition to `open`; a type that is not in the vessel's list keeps Cancel, and Retry on a failed card; where the list leaves neither move, the card says "A failed item is final. To try again, create a new task." (a failed item of a built-in type) or "Its work type allows no action here.". The generic Reassign left the tab; managed steps keep their own. **The store** (`useStore.ts`, ST) reads the work types when the tab shows a blocked or failed card and again when the event connection changes, numbers the reads so that an older answer never replaces the list of a newer read, takes no list from an error, no answer or an answer without a list, and keeps the list that was read when a snapshot carries no types (a snapshot that carries a list, also an empty one, replaces it); `assignWorkItem` is removed and `moveWorkItem` posts the transition. Until the types are read, a blocked card keeps Cancel, and a failed one shows neither a button nor a claim. `ProfileWorkTab.tsx` (PW) shows the buttons and the line; `WorkBoard.tsx` (WB) drops one unused read (F399).
- **The files.** Production (4): `ui/src/store/workItemMoves.ts` (new, 31 lines), `ui/src/store/useStore.ts` (17 insertions and 7 deletions), `ui/src/components/profile/ProfileWorkTab.tsx` (56 lines changed) and `ui/src/components/work/WorkBoard.tsx` (1 deletion). Tests: the new file `ui/src/__tests__/workTabMoves.bf1149.test.tsx` (258 lines, 30 runs) and the new fixture file `ui/src/__tests__/helpers/workTypes.ts` (40 lines); nine existing files under `ui/src` changed (`helpers/workItemNetwork.ts` 31 lines, `workItemChanges.bf1146.test.tsx` 52, `ProfileWorkTab.test.ts` 12, `WorkBoard.test.ts` 10 deletions, `WorkBoard.ad1321`, `WorkBoard.bf332` and `WorkBoard.bf604` one deleted mock line each, `ad1192OwnedWorkSurfaces.test.tsx` 4, `store/__tests__/workItemReconciliation.test.ts` 8) and one browser spec (`ui/e2e/ad1192-owned-steps.spec.ts`, 4 lines). Sixteen paths in all, 412 insertions and 122 deletions. UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/` or `ui/dist` changes.
- **Commits** on the branch: the contract `f1625f57f` (13:33Z); commit 1, the code, `b6528612166bc7a48148a6519dbe60a3597f8b55` (14:58Z; the sixteen paths; tree `e9037eda48291b76f9760d2ea3e086e40c64109f`, `ui` tree `525c3158c515f74a3ebc2292bfd83747a08a7ac2`). The documents are committed later, on the batch's branch.
- **Tests.** **30 new test runs** in one new file, with one new fixture file; **7 runs retired**, each because the picker or the assign action is gone: the assign run (S-1) and two picker runs (T-2, T-3) of `workItemChanges.bf1146`, two runs of `workItemReconciliation` (the read-back after an assign), `assignWorkItem calls correct endpoint` in `WorkBoard.test` and `bookableResources provides agent list for reassign` in `ProfileWorkTab.test`. The mutation campaign has 29 rows over a baseline of 48 runs.
- **The files equal the Architect's emitted files by sha256.** The Builder was a fresh `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, once, for M1 and M2 (14:26Z to 14:38Z); its brief ran Vitest through the guarded wrapper only while a go-file said so. It reported no departure and no finding; the orchestrator's own SHA-256 check found all sixteen files equal to the Architect's (16 of 16), and code review round 1 read the staged tree.
- Not changed, as the contract's section 8 lists: the vessel and its routes; `moveWorkItem`'s request except for the removed action; the Work Board's own moves; the managed controls that are open under a card.

### Red first and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap). Run definitions: **A** = `workItemChanges.bf1146.test.tsx` and the new `workTabMoves.bf1149.test.tsx`; **B** = 8 files: `ui/src/__tests__/` `WorkBoard.test`, `WorkBoard.bf332`, `WorkBoard.bf604`, `WorkBoard.ad1321`, `WorkBoard.createForms.bf1147`, `ad1192OwnedWorkSurfaces`, `ProfileWorkTab.test`, and `ui/src/components/profile/ProfileWorkTab.create.test.tsx`; **C** = 5 files: `ui/src/__tests__/WorkStateReconciliation.issue1375`, `ui/src/store/__tests__/workItemReconciliation`, `ui/src/components/profile/__tests__/innerLayers.focusReturn.ad1308s3a`, `ui/src/components/profile/__tests__/AgentProfilePanel.escapeTabs.ad1308s2`, `ui/src/navigation/__tests__/singleEntry.guard.ad1308`. **The base** (tree `3351c9b2f740`, `origin/main` `7505c63cd`, measured 14:19Z to 14:21Z on the branch's work tree before any Builder): Run A's existing file 21 passed; B 81 passed (`WorkBoard.test` 20, `bf332` 5, `bf604` 3, `ad1321` 8, `createForms.bf1147` 12, `ad1192OwnedWorkSurfaces` 5, `ProfileWorkTab.test` 11, `ProfileWorkTab.create` 17), with 8 `not wrapped in act` lines, all in `ProfileWorkTab.create`; C 214 passed (`issue1375` 32, `workItemReconciliation` 156, `innerLayers.focusReturn` 15, `escapeTabs` 7, `singleEntry` 4), with 6 such lines (4 in `issue1375`, 2 in `escapeTabs`).

| Step | Result |
|---|---|
| M1 on the base's code (a scratch tree at `7505c63cd` with the oracle's test-side files laid over it, 14:22Z to 14:23Z) | **48 run, 28 failed, 20 passed**: the new file 30 run, 28 failed, 2 passed (both M-8 runs, the guards); `workItemChanges.bf1146` 18 passed; every failure is at the fact the case asserts |
| `npx tsc -b` on that scratch tree with the whole oracle laid over it (14:22Z) | exit 0 |
| Green on the same scratch tree (14:23Z to 14:25Z) | A 48, B 79, C 212 passed; act lines 0, 8 and 6, as on the base |
| The Builder's checks (14:29Z to 14:35Z, M1 on the base's code and then M2) | M1 as above; A 48, B 79, C 212 passed |
| My check on the staged candidate (14:39Z to 14:41Z; the sixteen files equal the oracle) | `npx tsc -b` exit 0 (milestone `bf1149-candidate-1`); **A 48** (the new file 30, `workItemChanges.bf1146` 18), **B 79** (`ProfileWorkTab.test` 10 and `WorkBoard.test` 19: one retired run each), **C 212** (`workItemReconciliation` 154: two retired runs); act lines 8 in `ProfileWorkTab.create`, 4 in `issue1375`, 2 in `escapeTabs`, as on the base |

### Campaign of record

The mutation campaign is the 29 rows of the contract's section 6 over a baseline of 48 runs (the new file 30 and `workItemChanges.bf1146` 18). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) on the branch's work tree at commit 1 (tree `e9037eda4829`), with its `ui/` files hash-checked against the oracle; each row is a one-line `old` to `new` change that the cases its cell names are to kill. Its cases file comes from the verbose log of the orchestrator's own Run A. A dry run, which executed nothing, read the 29 rows, found each `old` text once in its file, found each named case with runs and its title in its test file, and passed the hash checks. **16:10:57Z to 16:18:02Z (7 minutes 5 seconds), 2026-12-28: the baseline passed 48 of 48; no row survived (each failed at least one case); 27 rows failed every run of the cases their cell names; rows 24 and 25 failed the cases they name, but not every run of the ids that their cells name without a label: row 24 (`moveWorkItem(item.id, 'open')` becomes `'in_progress'`, killers `M-8 [Retry], T-1`) failed M-8 [Retry] and 1 of the 3 runs of T-1, and row 25 (`{moves.note}` becomes `{null}`, killer `M-1`) failed 8 of the 12 runs of M-1 (the other four are blocked items of types that have Cancel, so no note is drawn). The contract's section 6 says "a named case fails with its row applied, and others may fail too", and the cells name the ids, not each run; no test was changed. There were 0 restore failures.**

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE (chunk 1, rows 1 to 29) | none (baseline: the two test files of the campaign) | none | 48 passed (48) | none |
| 1 | `ui/src/store/workItemMoves.ts` | M-3, M-4 | 4 failed, 26 passed (30) | **M-3**, **M-4** |
| 2 | `ui/src/store/workItemMoves.ts` | M-3, M-4 | 4 failed, 26 passed (30) | **M-3**, **M-4** |
| 3 | `ui/src/store/workItemMoves.ts` | M-3, M-4 | 4 failed, 26 passed (30) | **M-3**, **M-4** |
| 4 | `ui/src/store/workItemMoves.ts` | M-2 [not_in_the_list] | 3 failed, 27 passed (30) | **M-2**, M-6 |
| 5 | `ui/src/store/workItemMoves.ts` | M-2 [not_in_the_list, failed] | 2 failed, 28 passed (30) | **M-2**, M-6 |
| 6 | `ui/src/store/workItemMoves.ts` | M-2 [not_in_the_list, blocked] | 1 failed, 29 passed (30) | **M-2** |
| 7 | `ui/src/store/workItemMoves.ts` | M-2 [sealed] | 1 failed, 29 passed (30) | **M-2** |
| 8 | `ui/src/store/workItemMoves.ts` | M-1 [card] | 2 failed, 28 passed (30) | **M-1** |
| 9 | `ui/src/store/workItemMoves.ts` | M-1 [crew_session, blocked], M-2 [reopen_only] | 4 failed, 26 passed (30) | **M-1**, **M-2**, M-3 |
| 10 | `ui/src/store/workItemMoves.ts` | M-1 [crew_session, blocked] | 2 failed, 28 passed (30) | **M-1**, M-3 |
| 11 | `ui/src/store/workItemMoves.ts` | M-2 [rerouted] | 1 failed, 29 passed (30) | **M-2** |
| 12 | `ui/src/store/workItemMoves.ts` | M-1 [card, blocked] | 1 failed, 29 passed (30) | **M-1** |
| 13 | `ui/src/store/useStore.ts` | M-5 | 1 failed, 29 passed (30) | **M-5** |
| 14 | `ui/src/store/useStore.ts` | M-6 | 1 failed, 29 passed (30) | **M-6** |
| 15 | `ui/src/store/useStore.ts` | M-4 [an answer without a list] | 1 failed, 29 passed (30) | **M-4** |
| 16 | `ui/src/store/useStore.ts` | S-1 | 1 failed, 17 passed (18) | **S-1** |
| 17 | `ui/src/components/profile/ProfileWorkTab.tsx` | M-9 | 1 failed, 29 passed (30) | **M-9** |
| 18 | `ui/src/components/profile/ProfileWorkTab.tsx` | M-9 | 1 failed, 29 passed (30) | **M-9** |
| 19 | `ui/src/components/profile/ProfileWorkTab.tsx` | M-4, M-7 | 4 failed, 26 passed (30) | **M-4**, **M-7** |
| 20 | `ui/src/components/profile/ProfileWorkTab.tsx` | M-9 | 1 failed, 29 passed (30) | **M-9** |
| 21 | `ui/src/components/profile/ProfileWorkTab.tsx` | M-2 [reopen_only] | 1 failed, 29 passed (30) | **M-2** |
| 22 | `ui/src/components/profile/ProfileWorkTab.tsx` | M-2 [reopen_only] | 1 failed, 29 passed (30) | **M-2** |
| 23 | `ui/src/components/profile/ProfileWorkTab.tsx` | M-1 [task, blocked] | 10 failed, 20 passed (30) | **M-1**, M-2, M-3, M-4 |
| 24 | `ui/src/components/profile/ProfileWorkTab.tsx` | M-8 [Retry], T-1 | 2 failed, 46 passed (48); the named runs that fail: T-1 (1 of 3 failed) | **M-8**, **T-1** |
| 25 | `ui/src/components/profile/ProfileWorkTab.tsx` | M-1 | 18 failed, 12 passed (30); the named runs that fail: M-1 (8 of 12 failed) | **M-1**, M-10, M-2, M-3, M-4, M-6, M-7, M-9 |
| 26 | `ui/src/components/profile/ProfileWorkTab.tsx` | M-10, T-1 | 8 failed, 40 passed (48) | **M-10**, **T-1**, T-4, T-5, T-6 |
| 27 | `ui/src/store/useStore.ts` | M-6 | 1 failed, 29 passed (30) | **M-6** |
| 28 | `ui/src/store/useStore.ts` | M-7 | 1 failed, 29 passed (30) | **M-7** |
| 29 | `ui/src/store/useStore.ts` | M-7 | 1 failed, 29 passed (30) | **M-7** |

### Type check, the whole UI suite and the browser

`npx tsc -b` (through the guarded wrapper): on the staged candidate exit 0 (milestone `bf1149-candidate-1`, 14:39Z); on the batch's tree, see the suite paragraph.

**The whole UI suite, on the batch's tree.** The three changes of the batch (BF-1149, BF-1150 and BF-1151) were merged onto `origin/main` `e231cd3c10492f86e1f047bb4ab5d1c525614e24` in the work tree `D:\ProbOS-worktrees\speech-hxi-f166` (merge commits `847cb503f`, `9bc1a0361` and `44b4aa3c4a94db8052c5a4bd486aedd2d8e2f2bd`; one conflict, in `ui/src/store/useStore.ts`, resolved by keeping both neighbouring blocks of module-level declarations; head tree `ff656274b89070c4d8f9203c941a079a0c347bb7`, `ui` tree `55125cd55687b7fbce3356ff1a9f2822918bd9c0`; the thirty files that no two of the changes share equal the Architect's emitted files by SHA-256). `npx tsc -b` there: exit 0 (23.6 s, peak 1,454 MB, 17:04Z). Six shards of one worker each through the orchestrator's runner, 2026-12-28 17:04Z to 17:29Z: **608 files, 7,498 passed and 1 skipped** (shard 1: 102 files and 1,197 tests; shard 2: 102 and 1,166; shard 3: 101 and 1,525; shard 4: 101 and 1,199; shard 5: 101 and 1,255; shard 6: 101 files, 1,156 passed and 1 skipped). The base is the `ui` tree `3351c9b2f740` of `origin/main` before the batch, on which the build notes of BF-1148 measured **604 files, 7,400 passed and 1 skipped**; the batch adds 4 files (1, 1 and 2) and 98 tests (BF-1149 23, that is 30 new runs less 7 retired; BF-1150 28; BF-1151 47), and 604 + 4 and 7,400 + 98 are the measured 608 and 7,498. This change's share: 1 test file and 23 tests (30 new runs and 7 retired). One test failed in the first run of shard 2: `MeetingView.framing.ad1364s1a.test.tsx`, F3 ("before the crown is measured the view fits a member of ordinary height": `expected -Infinity to be greater than 0.03`). No file of the batch has Meeting in its name or path; the file passed 7 of 7 when it was run alone, twice on the batch's tree and once on the base's (`origin/main`'s `ui` tree), and the whole of shard 2 passed (102 files, 1,166 tests, 17:31Z to 17:35Z) when it was run again, so it is counted as an intermittent failure of that file and not as a result of the batch.

**The browser spec.** The contract's section 7 names `npx playwright test --config playwright.ad1192.config.ts -g "Profile mounted child"` in `ui/`, to be run on the base first, and says that a spec that fails on the base or cannot run counts as not run. It was run through `tools\playwright_beside.ps1` (its own Python fixture backend, Vite and Chromium) on a clean work tree at `7505c63cd` (16:29:41Z) and on the branch's work tree (16:30:15Z). **Both runs failed at the same line, 116 of `e2e/ad1192-owned-steps.spec.ts` (`mountProfileWorkItem`), in 20 seconds: `locator.click: strict mode violation: getByRole('button', { name: 'Work', exact: true }) resolved to 2 elements` (the ship navigation's `hxi-nav-work` button and the Worker panel's Work tab); the line is not one that this change touches (it changed the two lines after it, 117 and 118, from Reassign to Cancel), so the spec is red on the base and counts as not run.** The records are `pw-bf1149-e2e-base.out.txt` and `pw-bf1149-e2e-cand.out.txt` with the orchestrator's records. The finding is recorded below.

### Review

The contract's review and the code review used a read-only `Diff Reviewer` on `gpt-6.1-sol` (passed explicitly for each agent); each round used a fresh agent. Their reports were saved as files with the orchestrator's records.

**The contract** (three rounds). The Architect's draft took 10 minutes 19 seconds (21:43:50Z to 21:54:09Z on 2026-12-27, by the guard's sampler) and rests on the main lane's Architect's ruling of 2026-12-27 (a read-only consult, 20:43Z to 20:48Z; #2034 comment `8130193941`, 20:52Z) that a failed item is final and that an assigned item is not moved to another agent. Round 1: **NOT READY**, 14 findings (R-1 to R-14: three P2 and eleven P3; twelve to repair in the contract and two, R-13 and R-14, injected-only, to record or schedule), `Size findings: 0`; the three P2 were two mutants that removed a narrowing their unchanged bodies need, a superseded type read that could overwrite a newer catalogue, and an explicitly empty snapshot catalogue that was ignored. Revision 1 (the Architect's consult, read only) repaired them as text and as design (an older answer no longer replaces a list taken from a newer read; an empty list in a snapshot is taken as a list); the mutation rows went from 26 to 29. Round 2 (a delta): **NOT READY**, six P3 (five in the contract's text, one in its tests), `Size findings: 0`. Revision 2. Round 3 (a delta): **READY**, `Size findings: 0`.

**The code** (one round). Code review round 1 (801 s, over the staged candidate of sixteen files: 412 insertions and 122 deletions): **READY**, `Size findings: 0`; it found no defect that this change caused, and said that it did not recheck the oracle hashes or run anything (the orchestrator's check of the sixteen files is in What was built). It named two leftovers that the base already had and that this change did not make unused: the import `BookableResourceView` in `ProfileWorkTab.tsx` and the import `Agent` in `ProfileWorkTab.test.ts`; both are left, as the standing order says (dead code the change did not create is named, not deleted).

### Departures

None from the contract's blocks, except one phrase of the DECISIONS entry. The Builder reported none. For the record: the two campaign rows that fail only part of the ids they name (above), and the browser spec that counts as not run (above). The phrase: the contract's DC-1 says "Decided on the same day", under its own date (2026-12-27, the day of the ruling); the entry is pasted with the build's date (2026-12-28) in its heading, so that sentence would name the wrong day, and it reads "Decided by the Architect on 2026-12-27" (the date of #2034 comment `8130193941`). The rest of the entry is DC-1 as written.

### Findings recorded

To be filed on #2034 after the merge, one checklist item each (the contract's section 9 and the build): the event stream's snapshot blanks the templates, bookings and resources that it does not carry, so a Work tab or board that is already open starts no new read of them (P3, ordinary reach); a managed item without a move cannot open its managed controls anew in the Work tab (P4, ordinary reach); the board does not show which columns the vessel allows for a card (P4, ordinary reach); the page does not check the entries of the list of work types (P3, injected-only); and, from the build, **the browser spec `ui/e2e/ad1192-owned-steps.spec.ts` fails on the base at `mountProfileWorkItem` because `getByRole('button', { name: 'Work', exact: true })` matches two buttons (a test that cannot run: P3, no product reach; scope the locator to the Worker panel or to the ship navigation)**, and the two unused imports named in Review (P4, no reach). F394 and F395 are closed by this change; F397 and F398 are moot (the picker is gone); F399 is repaired.
