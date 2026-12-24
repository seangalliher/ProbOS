# BF-1122 -- Approve and Reject of a build in review show the vessel's answer on the Kanban card, in the Build Queue panel and on the task card, one write at a time, and send the page's crew-scope token (#2034 F39 in part)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-23
**Status:** Ready for review. Builds on BF-1121's stage `final`, in the same branch. If a blob differs from §15 at the build base, re-anchor mechanically, and ask the Architect if a design point moves.
**Dependencies:** BF-1121 (`unconfirmedNote`). No file is shared with BF-1119 or BF-1120; `useStore.ts` does not change.
**Estimated tests:** §4. 34 new test instances (34 red, 0 green) in 1 new and 1 existing test file. Two existing cases of that existing file change an assertion and are red on the base. One existing case in a third file is loosened and stays green.
**Save as:** `prompts/bf-1122-build-approve-and-reject-show-the-answer.md`

## 0. Scope

**In scope (UI only):** Approve and Reject of a build in review, on three surfaces.

Files:
- production:
  - `ui/src/store/buildQueueApprove.ts`
  - `ui/src/components/bridge/BuildReviewButtons.tsx` (new)
  - `ui/src/components/bridge/FullKanban.tsx`
  - `ui/src/components/bridge/BridgeCards.tsx`
  - `ui/src/components/IntentSurface.tsx`
- tests:
  - `ui/src/components/bridge/__tests__/BuildReview.bf1122.test.tsx` (new)
  - `ui/src/__tests__/BuildQueueApprove.bf937.test.tsx`
  - `ui/src/components/bridge/__tests__/BridgeEnvironmentFeed.ad1202.test.tsx`

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `useStore.ts`, `bridgeWrites.ts` and `utils/crewScopeFetch.ts` (the last two are imported only);
- in `IntentSurface.tsx`, anything but the import and the Build Queue panel's two buttons;
- whether the task cards get a producer (#2034 F300, the main lane's);
- every test file not named above, and shipped contracts under `prompts/`.

## 1. Problem (anchors in `7d7d546a6`)

1. **Reject drops every answer.** `FullKanban.tsx:86-99` and `IntentSurface.tsx:2124-2132` await the `POST` and do not read the answer; a rejected fetch is swallowed. The task card does the same for Approve and Reject (`BridgeCards.tsx:100-108`).
2. **Reject answers 200 for a build it did not reject:** `{status: 'error', message}` when the dispatcher is not running or the build is not in review (`src/probos/routers/build.py:264-270`). A check of the HTTP status alone would miss it.
3. **An error answer to Reject does not say whether the build was rejected.** The dispatcher removes the worktree and marks the build failed (`build_dispatcher.py:428-433`), and the route then emits the queue's snapshot (`build.py:268`). A failure there is a 500 after the rejection.
4. **Approve shows the vessel's message** (BF-937), but an error answer reads `no answer from the vessel`, which is not true of a 500 or a 401 (`buildQueueApprove.ts:20-31`).
5. **A second press while a Reject runs** sends a second request, from the same control, from the Kanban after the Captain left it and returned, or from the panel's row. If the first request has already changed the build's status, the second is answered `not in reviewing status` although the first worked. If it has not, both pass the check and both run the worktree's removal, because the status changes only after it (`build_dispatcher.py:425-430`). The one that deletes the worktree's entry second then raises a `KeyError` (`worktree_manager.py:126`), which the route does not catch. That second outcome was read, not run.
6. **Neither route has a crew-scope check, and no site sends the page's token.** The HXI sites send it first; the main lane gates the routes after.
7. **The task card is not reachable today:** nothing on the vessel produces a task with `requires_action` (#2034 F300).

## 2. Solution (where another section restates a rule, this section governs)

1. **Approve and Reject show one text for each answer:**

   | Answer | Approve | Reject |
   |---|---|---|
   | OK, with a `message` | the message | the message |
   | OK, with no message | BF-937's line, unchanged | `The vessel's answer to Reject could not be read.` |
   | none | `Approve got no answer from the vessel. Nothing was merged.` | `Reject got no answer from the vessel. The build may still have been rejected.` |
   | a refusal by the crew-scope check | the words of `crewScopeRefusal` | the same |
   | another error with a reason | `The vessel did not confirm Approve (<status>: <reason>).` | the same with `Reject` |
   | another error with no reason | `The vessel did not confirm Approve (<status>). Nothing was merged.` | `The vessel did not confirm Reject (<status>). The build may still have been rejected.` |

2. **One write at a time for a build, on one page.** `useRunningBuilds`, a small store in `BuildReviewButtons.tsx`, holds the builds with a request running, by build id. While one runs, each Approve and Reject of that build on the page is pending, including one mounted later, and a press sends nothing. The entry is cleared when the request ends.
   - It is module-wide on purpose. The Kanban's task takes its id from the queue's item (`useStore.ts:1109-1110`), and each enqueued build draws a new id (`build_queue.py:77`). It holds no text, so the surfaces share only the pending state.
   - A press clears the earlier text of the card it was pressed on. Controls of another build are not affected.
3. **Where the text shows:** under the Kanban card (BF-937's line), under the task card's two controls, and for the Build Queue panel in the chat, as `Build "<title>": <text>`. The title says which build was answered when several are in review. BF-937 put Approve's text in the chat without it.
4. **Both requests** go through `sendWrite`, so they carry the page's crew-scope token when the page address has one. Their URL, method, body and `Content-Type` are the base's.
5. **At idle (no text, nothing running)** the rendered markup of the three surfaces is the base's. §12 measures it.
6. **When the control goes away** before the answer:
   - **the panel:** the text still goes to the chat;
   - **the Kanban card and the task card:** the text is not shown. A Kanban card that changed column because the vessel rejected the build shows the build's error, `rejected by Captain`. A control mounted while the request runs is pending until it ends, and then shows no text.

**Rejected:**
- An `ok` check alone: §1 item 2.
- No text after a Reject that worked: the vessel's event moves the card, but a page whose socket is down would then say nothing.
- The shared `Button` on the Kanban card and in the panel: its 24 px minimum makes both taller at idle.
- A pending state held by each mounted control: `App.tsx:128` unmounts the Kanban when the Captain leaves it, so a return, or the panel's row, would send a second request while the first runs (§1 item 5).
- Leaving the task card out: it would drop answers again on the day it gets a producer.
- The panel's text without the build's title: with two builds in review, `Build rejected` does not say which. The build's id is not added: the panel's row shows the title and the AD number (`IntentSurface.tsx:2068-2073`), not the id. Two builds with the same title read alike in the chat.

*Decided by the Architect within the delegated envelope:* UI wording, pending states and a shared control. No control is weakened.

## 3. The change

### 3.1 `ui/src/store/buildQueueApprove.ts`

**BQ-E1**
SEARCH:
```ts
 * vessel's answer, in the vessel's words: not merged, and where the candidate branch is kept. */

export const QUEUE_APPROVE_URL = '/api/build/queue/approve';
```
REPLACE:
```ts
 * vessel's answer, in the vessel's words: not merged, and where the candidate branch is kept.
 * BF-1122 (#2034 F39): Reject shows the vessel's answer too, an error answer to either is no longer called "no answer",
 * and both requests carry the page's crew-scope token (`sendWrite`). */

import { sendWrite, unconfirmedNote } from '../components/bridge/bridgeWrites';

export const QUEUE_APPROVE_URL = '/api/build/queue/approve';
const QUEUE_REJECT_URL = '/api/build/queue/reject';
```

**BQ-E2**
SEARCH:
```ts
/** The line to show for the vessel's answer body: its `message`, or the fixed no-answer line when it sent none. */
export function queueApproveMessage(body: unknown): string {
  if (typeof body === 'object' && body !== null) {
    const message = (body as { message?: unknown }).message;
    if (typeof message === 'string' && message.trim() !== '') return message;
  }
  return QUEUE_APPROVE_NO_ANSWER;
}
```
REPLACE:
```ts
/** The answer body's `message`, or `null` when it has none. */
function vesselMessage(body: unknown): string | null {
  if (typeof body === 'object' && body !== null) {
    const message = (body as { message?: unknown }).message;
    if (typeof message === 'string' && message.trim() !== '') return message;
  }
  return null;
}

/** The line to show for the vessel's answer body: its `message`, or the fixed no-answer line when it sent none. */
export function queueApproveMessage(body: unknown): string {
  return vesselMessage(body) ?? QUEUE_APPROVE_NO_ANSWER;
}

const postBuildId = (url: string, buildId: string) => sendWrite(url, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ build_id: buildId }),
});
```

**BQ-E3**
SEARCH:
```ts
export async function approveQueuedBuild(buildId: string): Promise<string> {
  try {
    const response = await fetch(QUEUE_APPROVE_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ build_id: buildId }),
    });
    return queueApproveMessage(await response.json());
  } catch {
    return QUEUE_APPROVE_NO_ANSWER;
  }
}
```
REPLACE:
```ts
export async function approveQueuedBuild(buildId: string): Promise<string> {
  const answer = await postBuildId(QUEUE_APPROVE_URL, buildId);
  if (!answer.ok) return unconfirmedNote(answer, 'Approve', 'Nothing was merged.');
  return queueApproveMessage(answer.body);
}

/** Ask the vessel to reject the build in review `buildId`; resolves to the line to show the Captain, and never rejects.
 *  The route answers 200 with a `message` whether or not it rejected the build (`routers/build.py:258-270`). It emits the
 *  queue's snapshot after the rejection, so an error can follow a build that was rejected. */
export async function rejectQueuedBuild(buildId: string): Promise<string> {
  const answer = await postBuildId(QUEUE_REJECT_URL, buildId);
  if (!answer.ok) return unconfirmedNote(answer, 'Reject', 'The build may still have been rejected.');
  return vesselMessage(answer.body) ?? "The vessel's answer to Reject could not be read.";
}
```

### 3.2 `ui/src/components/bridge/BuildReviewButtons.tsx`

**BR (new file `ui/src/components/bridge/BuildReviewButtons.tsx`):**
```tsx
/* BF-1122 (#2034 F39): Approve and Reject of a build in review. `useBuildReview` sends one write at a time for a build and
 * reports the text for its answer; `BuildReviewButtons` is the pair of controls the Kanban card and the Build Queue panel
 * share. The task card uses the hook with its own controls. */

import type { CSSProperties, ReactElement } from 'react';
import { create } from 'zustand';
import { approveQueuedBuild, rejectQueuedBuild } from '../../store/buildQueueApprove';

/** The builds with an Approve or a Reject running, by build id. It is kept outside the controls: a control of the same
 *  build elsewhere on the page, or one mounted later, is pending too until the request ends. */
const useRunningBuilds = create<Record<string, boolean>>(() => ({}));

/** `start` sends `write` for `buildId` unless one is running for that build. `report` gets `null` when it starts, then the
 *  text. */
export function useBuildReview(buildId: string, report: (text: string | null) => void): {
  busy: boolean;
  start: (write: (buildId: string) => Promise<string>) => Promise<void>;
} {
  const busy = useRunningBuilds((builds) => builds[buildId] === true);
  const start = async (write: (buildId: string) => Promise<string>): Promise<void> => {
    if (useRunningBuilds.getState()[buildId]) return;
    useRunningBuilds.setState({ [buildId]: true });
    report(null);
    const text = await write(buildId);
    useRunningBuilds.setState({ [buildId]: false });
    report(text);
  };
  return { busy, start };
}

function buttonStyle(rgb: string, color: string, busy: boolean): CSSProperties {
  return {
    padding: '2px 8px',
    borderRadius: 4,
    border: `1px solid rgba(${rgb}, 0.3)`,
    background: `rgba(${rgb}, 0.15)`,
    color,
    fontSize: 10,
    fontWeight: 600,
    cursor: busy ? 'wait' : 'pointer',
  };
}

const PENDING = { 'aria-busy': true, 'aria-disabled': true } as const;

export function BuildReviewButtons({ buildId, report }: {
  buildId: string;
  report: (text: string | null) => void;
}): ReactElement {
  const { busy, start } = useBuildReview(buildId, report);
  const pending = busy ? PENDING : undefined;
  return (
    <>
      <button {...pending} style={buttonStyle('80, 200, 120', '#50c878', busy)} onClick={() => start(approveQueuedBuild)}>
        Approve
      </button>
      <button {...pending} style={buttonStyle('255, 85, 85', '#ff5555', busy)} onClick={() => start(rejectQueuedBuild)}>
        Reject
      </button>
    </>
  );
}
```

### 3.3 `ui/src/components/bridge/FullKanban.tsx`

**FK-E1**
SEARCH:
```tsx
import { approveQueuedBuild } from '../../store/buildQueueApprove';
```
REPLACE:
```tsx
import { BuildReviewButtons } from './BuildReviewButtons';
```

**FK-E2**
SEARCH:
```tsx
  // BF-937 (#1678): what the vessel answered to the last Approve click on this card.
  const [note, setNote] = useState('');
```
REPLACE:
```tsx
  // BF-937 (#1678), BF-1122 (#2034 F39): the text for the answer to this card's last Approve or Reject.
  const [note, setNote] = useState<string | null>(null);
```

**FK-E3**
SEARCH:
```tsx
        <div style={{ marginTop: 6, display: 'flex', gap: 6, marginLeft: 12 }}>
          <button
            style={{
              padding: '2px 8px', borderRadius: 4,
              border: '1px solid rgba(80, 200, 120, 0.3)',
              background: 'rgba(80, 200, 120, 0.15)',
              color: '#50c878', fontSize: 10, fontWeight: 600, cursor: 'pointer',
            }}
            onClick={async () => {
              setNote(await approveQueuedBuild(task.id));
            }}
          >
            Approve
          </button>
          <button
            style={{
              padding: '2px 8px', borderRadius: 4,
              border: '1px solid rgba(255, 85, 85, 0.3)',
              background: 'rgba(255, 85, 85, 0.15)',
              color: '#ff5555', fontSize: 10, fontWeight: 600, cursor: 'pointer',
            }}
            onClick={async () => {
              try {
                await fetch('/api/build/queue/reject', {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({ build_id: task.id }),
                });
              } catch { /* ignore */ }
            }}
          >
            Reject
          </button>
        </div>
```
REPLACE:
```tsx
        <div style={{ marginTop: 6, display: 'flex', gap: 6, marginLeft: 12 }}>
          <BuildReviewButtons buildId={task.id} report={setNote} />
        </div>
```

### 3.4 `ui/src/components/bridge/BridgeCards.tsx`

**BC-E1**
SEARCH:
```tsx
import { Disclosure } from '../ui/Disclosure';
```
REPLACE:
```tsx
import { Disclosure } from '../ui/Disclosure';
import { approveQueuedBuild, rejectQueuedBuild } from '../../store/buildQueueApprove';
import { useBuildReview } from './BuildReviewButtons';
```

**BC-E2**
SEARCH:
```tsx
  async function handleAction(action: 'approve' | 'reject') {
    try {
      await fetch(`/api/build/queue/${action}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ build_id: task.id }),
      });
    } catch { /* swallow */ }
  }
```
REPLACE:
```tsx
  // BF-1122 (#2034 F39): the text for the answer to this card's last Approve or Reject.
  const [note, setNote] = useState<string | null>(null);
  const { busy, start } = useBuildReview(task.id, setNote);
```

**BC-E3**
SEARCH:
```tsx
                onClick={() => handleAction('approve')}
```
REPLACE:
```tsx
                pending={busy} onClick={() => start(approveQueuedBuild)}
```

**BC-E4**
SEARCH:
```tsx
                onClick={() => handleAction('reject')}
```
REPLACE:
```tsx
                pending={busy} onClick={() => start(rejectQueuedBuild)}
```

**BC-E5**
SEARCH:
```tsx
              >
                Reject
              </Button>
            </div>
          )}
```
REPLACE:
```tsx
              >
                Reject
              </Button>
            </div>
          )}
          {note && (
            <div role="status" style={{ marginTop: 6, fontSize: 10, color: '#bbb', overflowWrap: 'anywhere' }}>
              {note}
            </div>
          )}
```

### 3.5 `ui/src/components/IntentSurface.tsx`

**IS-E1**
SEARCH:
```tsx
import { approveQueuedBuild } from '../store/buildQueueApprove';
```
REPLACE:
```tsx
import { BuildReviewButtons } from './bridge/BuildReviewButtons';
```

**IS-E2**
SEARCH:
```tsx
                        <div style={{ display: 'flex', gap: 4 }}>
                          <button
                            style={{
                              padding: '2px 8px',
                              borderRadius: 4,
                              border: '1px solid rgba(80, 200, 120, 0.3)',
                              background: 'rgba(80, 200, 120, 0.15)',
                              color: '#50c878',
                              fontSize: 10,
                              fontWeight: 600,
                              cursor: 'pointer',
                            }}
                            onClick={async () => {
                              addChatMessage('system', await approveQueuedBuild(item.id));
                            }}
                          >
                            Approve
                          </button>
                          <button
                            style={{
                              padding: '2px 8px',
                              borderRadius: 4,
                              border: '1px solid rgba(255, 85, 85, 0.3)',
                              background: 'rgba(255, 85, 85, 0.15)',
                              color: '#ff5555',
                              fontSize: 10,
                              fontWeight: 600,
                              cursor: 'pointer',
                            }}
                            onClick={async () => {
                              try {
                                await fetch('/api/build/queue/reject', {
                                  method: 'POST',
                                  headers: { 'Content-Type': 'application/json' },
                                  body: JSON.stringify({ build_id: item.id }),
                                });
                              } catch { /* ignore */ }
                            }}
                          >
                            Reject
                          </button>
                        </div>
```
REPLACE:
```tsx
                        <div style={{ display: 'flex', gap: 4 }}>
                          <BuildReviewButtons
                            buildId={item.id}
                            report={(text) => { if (text) addChatMessage('system', `Build "${item.title}": ${text}`); }}
                          />
                        </div>
```

## 4. Tests

**Test files (keys).** A block whose id begins with one of these keys is a test block:

| Test file |
|---|
| T1 `ui/src/__tests__/BuildQueueApprove.bf937.test.tsx` |
| T2 `ui/src/components/bridge/__tests__/BridgeEnvironmentFeed.ad1202.test.tsx` |
| TP `ui/src/components/bridge/__tests__/BuildReview.bf1122.test.tsx` (new) |

**Stages.** The base is BF-1121's stage `final`. Stage `tests` is the blocks annotated `(M1)`, and stage `final` is every block.
- stage `tests` = TP, T1-E1, T1-E2, T1-E3, T2-E1, T2-E2, T2-E3;
- stage `final` = every block (adding BQ-E1 to BQ-E3, BR, FK-E1 to FK-E3, BC-E1 to BC-E5, IS-E1, IS-E2).

**Harness notes.**
- **TP** mounts `FullKanban` and `TaskCard`, not `IntentSurface`. T1 already mounts `IntentSurface`, so the panel's cases are there.
- An answer of the routes is 200 with `status` and `message`. A crew-scope refusal is `{"detail": "<code>"}`. An unhandled error is a plain-text 500.
- Q-P1, Q-S1, I-P1 and I-R2 hold requests. The presses that start them are inside the `try`, and the `finally` releases every request held.
- **Isolation:** `useRunningBuilds` outlives a mount, and most cases of a file press the same build. So a case that presses a control waits for the answer before it ends: for its text, for a settled control, or through T1's `flush`.
- On both of TP's surfaces the text is the only element with `role="status"`.

| Case | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|
| Q-A1 (8 rows, 2 surfaces: 16) | red | premise: one request to the action's path. Kanban, the two Approve rows: the text's `toBe` fails (the base shows `Approve request failed: no answer from the vessel. Nothing was merged.`). Every other row: `findByRole('status')` rejects |
| Q-A2 (the task card's Approve) | red | premise: one request. `findByRole('status')` rejects |
| Q-T1 (2 actions, 2 pages, 2 surfaces: 8) | red | premise: one request. The comparison of the `init` fails: the base's has no `mode`, `redirect` or `cache`, and no `authorization` on the page with `?token=` |
| Q-P1 (2 surfaces) | red | premise: one request, answered 500. `findByRole('status')` rejects |
| Q-S1 (2 surfaces) | red | premise: one request from the Kanban card. After that card went away, a press of each control of the surface mounted next: `toHaveBeenCalledTimes(1)` fails, because the base has then sent 3 |
| I-R1 (3 rows) | red | premise: one request to the reject route. `findByText` for the line with the build's title rejects |
| I-R2 | red | premise: two requests, one for each build. `findByText` for the second build's line rejects |
| I-P1 | red | premise: one request after the first press. After the second, `toHaveLength(1)` fails: the base sends 2 |
| T1's `adds the answer the vessel gave to the chat` (changed) | red | `findByText` for the line with the build's title rejects: the base's line has no title |
| T1's `never rejects` (changed) | red | the base answers a 500 with `Approve request failed: no answer from the vessel. Nothing was merged.` |

Totals: 34 new instances (TP 29, T1 5), 34 red, 0 green; and 2 changed cases, red.

**Changed existing cases:**
- T1's `never rejects: a network failure and an unreadable body read as no answer`: its second half gave an error answer and expected "no answer", which is §1 item 4. It now expects the status, and its title becomes `never rejects: a network failure reads as no answer, and an error answer with an unreadable body names its status`.
- T1's `adds the answer the vessel gave to the chat`: it now expects the build's title before the vessel's message.
- T2's task-card case: the two routes answer in their own shape, its `init` is compared by method and body, and each press waits for the control to settle. Green before and after. Q-T1 compares the whole `init`.

**Green guards (existing, unchanged):** T1's other cases, which hold BF-937's message, its no-message line and both requests; T2's other cases, which hold the task card's look and its shared controls; `convertedAreas.guard.test.ts` (no raw control in `BridgeCards.tsx`).

### 4.1 `ui/src/components/bridge/__tests__/BuildReview.bf1122.test.tsx`

**TP (new file `ui/src/components/bridge/__tests__/BuildReview.bf1122.test.tsx`):**
```tsx
/** BF-1122 (#2034 F39): Approve and Reject of a build in review show the vessel's answer on the Kanban card and on the
 * Bridge's task card. The answers with a `message` have the shape of src/probos/routers/build.py:231-270. The others do not
 * come from those handlers: `{}` is malformed, the plain-text 500 is an unhandled error, and a `detail` is a crew-scope
 * refusal. The Build Queue panel's cases are in src/__tests__/BuildQueueApprove.bf937.test.tsx, which mounts
 * IntentSurface. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';

import { TaskCard } from '../BridgeCards';
import { FullKanban } from '../FullKanban';
import { useStore } from '../../../store/useStore';
import type { AgentTaskView, MissionControlTask } from '../../../store/types';
import unavailable from '../../../../e2e/fixtures/bf937-queue-approve-unavailable.json';

type Action = 'Approve' | 'Reject';
type Answer = () => Response | Promise<Response>;

const BUILD = 'build-1122';
const KANBAN_TASK: MissionControlTask = {
  id: BUILD, type: 'build', title: 'Candidate build', department: 'engineering', status: 'review', agent_type: 'builder',
  agent_id: '', started_at: 0, completed_at: 0, priority: 5, ad_number: 0, error: '', metadata: {},
};
const TASK: AgentTaskView = {
  ...KANBAN_TASK, type: 'build', steps: [], requires_action: true, action_type: 'approve_build', step_current: 0, step_total: 0,
};

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });
const serverError = (): Response => new Response('Internal Server Error', { status: 500 });

/** Every request these two surfaces send gets `answer`'s response. */
function vesselAnswers(answer: Answer) {
  const mock = vi.fn<typeof fetch>().mockImplementation(async () => answer());
  vi.stubGlobal('fetch', mock);
  return mock;
}

const control = (name: Action): HTMLElement => screen.getByRole('button', { name });

function showTaskCard(): void {
  render(<TaskCard task={TASK} />);
  fireEvent.click(screen.getByRole('button', { name: /Candidate build/ }));
}

function showKanban(): void {
  useStore.setState({ missionControlTasks: [KANBAN_TASK] });
  render(<FullKanban />);
}

const SURFACES: Array<[string, () => void]> = [
  ['Kanban card', showKanban],
  ['task card', showTaskCard],
];

afterEach(() => {
  cleanup();
  useStore.setState({ missionControlTasks: null });
  window.history.replaceState({}, '', '/');
  vi.unstubAllGlobals();
});

const ROWS: Array<[string, Action, Answer, string]> = [
  ['a Reject that worked', 'Reject', () => json({ status: 'ok', message: 'Build rejected' }), 'Build rejected'],
  ['a Reject of a build that is not in review', 'Reject', () => json({ status: 'error', message: `Build ${BUILD} not in reviewing status` }), `Build ${BUILD} not in reviewing status`],
  ['a Reject answered with no message', 'Reject', () => json({}), "The vessel's answer to Reject could not be read."],
  ['a Reject answered with a 500', 'Reject', serverError, 'The vessel did not confirm Reject (500). The build may still have been rejected.'],
  ['a Reject with no answer', 'Reject', () => Promise.reject(new TypeError('Failed to fetch')), 'Reject got no answer from the vessel. The build may still have been rejected.'],
  ['a Reject refused by the crew-scope check', 'Reject', () => json({ detail: 'invalid_token' }, 401), "The token in this page's address was refused. Nothing was sent."],
  ['an Approve answered with a 500', 'Approve', serverError, 'The vessel did not confirm Approve (500). Nothing was merged.'],
  ['an Approve refused by the crew-scope check', 'Approve', () => json({ detail: 'invalid_token' }, 401), "The token in this page's address was refused. Nothing was sent."],
];

describe.each(SURFACES)('BF-1122 the %s', (_surface, show) => {
  it.each(ROWS)('Q-A1 shows the text for %s', async (_label, action, answer, text) => {
    const mock = vesselAnswers(answer);
    show();
    fireEvent.click(control(action));
    expect(mock.mock.calls.map(([input]) => String(input))).toEqual([`/api/build/queue/${action.toLowerCase()}`]);
    expect((await screen.findByRole('status')).textContent).toBe(text);
  });

  it('Q-P1 while a Reject runs both controls are pending and ignore a press, and the earlier text is gone; the answer then shows', async () => {
    const releases: Array<(response: Response) => void> = [];
    let calls = 0;
    const mock = vesselAnswers(() => {
      calls += 1;
      return calls === 1 ? serverError() : new Promise<Response>((resolve) => { releases.push(resolve); });
    });
    show();
    const reject = control('Reject');
    fireEvent.click(reject);
    expect(mock).toHaveBeenCalledTimes(1);
    expect((await screen.findByRole('status')).textContent).toBe('The vessel did not confirm Reject (500). The build may still have been rejected.');
    reject.focus();
    try {
      fireEvent.click(reject);
      expect(mock).toHaveBeenCalledTimes(2);
      for (const button of [control('Approve'), reject]) {
        expect(button).toHaveAttribute('aria-busy', 'true');
        expect(button).toHaveAttribute('aria-disabled', 'true');
        expect(button).not.toHaveAttribute('disabled');
      }
      expect(reject).toHaveFocus();
      expect(screen.queryByRole('status')).toBeNull();
      fireEvent.click(reject);
      fireEvent.click(control('Approve'));
      expect(mock).toHaveBeenCalledTimes(2);
    } finally {
      await act(async () => { releases.forEach((release) => { release(json({ status: 'ok', message: 'Build rejected' })); }); });
    }
    expect((await screen.findByRole('status')).textContent).toBe('Build rejected');
    expect(reject).not.toHaveAttribute('aria-busy');
  });

  describe.each(['Approve', 'Reject'] as const)('%s and the page\'s crew-scope token', (action) => {
    it.each([
      ['opened with ?token=', '/?token=tok-bf1122', { authorization: 'Bearer tok-bf1122' }],
      ['opened without a token', '/', {}],
    ] as const)('Q-T1 a page %s sends one same-origin POST with exactly its headers', async (_page, address, authorization) => {
      window.history.replaceState({}, '', address);
      const mock = vesselAnswers(() => json({ status: 'error', message: 'Build dispatcher not running' }));
      show();
      fireEvent.click(control(action));
      expect(mock).toHaveBeenCalledTimes(1);
      const init = mock.mock.calls[0][1];
      expect({ ...init, headers: Object.fromEntries(new Headers(init?.headers)) }).toEqual({
        method: 'POST', body: JSON.stringify({ build_id: BUILD }), mode: 'same-origin', redirect: 'error', cache: 'no-store',
        headers: { 'content-type': 'application/json', ...authorization },
      });
      expect(await screen.findByRole('status')).toBeInTheDocument();
    });
  });
});

describe('BF-1122 one write at a time for a build', () => {
  it.each(SURFACES)('Q-S1 the Kanban card goes away while its Reject runs: the %s mounted next is pending and sends nothing', async (_surface, show) => {
    const releases: Array<(response: Response) => void> = [];
    const mock = vesselAnswers(() => new Promise<Response>((resolve) => { releases.push(resolve); }));
    showKanban();
    try {
      fireEvent.click(control('Reject'));
      expect(mock).toHaveBeenCalledTimes(1);
      cleanup();
      show();
      fireEvent.click(control('Reject'));
      fireEvent.click(control('Approve'));
      expect(mock).toHaveBeenCalledTimes(1);
      expect(control('Reject')).toHaveAttribute('aria-busy', 'true');
      expect(control('Approve')).toHaveAttribute('aria-busy', 'true');
    } finally {
      await act(async () => { releases.forEach((release) => { release(json({ status: 'ok', message: 'Build rejected' })); }); });
    }
    await waitFor(() => expect(control('Reject')).not.toHaveAttribute('aria-busy'));
  });
});

describe('BF-1122 the task card\'s Approve', () => {
  it('Q-A2 shows the vessel\'s message, as the Kanban card does (BF-937)', async () => {
    const mock = vesselAnswers(() => json(unavailable));
    showTaskCard();
    fireEvent.click(control('Approve'));
    expect(mock).toHaveBeenCalledTimes(1);
    expect((await screen.findByRole('status')).textContent).toBe(unavailable.message);
  });
});
```

### 4.2 `ui/src/__tests__/BuildQueueApprove.bf937.test.tsx`

**T1-E1 (M1)**
SEARCH:
```tsx
  built('never rejects: a network failure and an unreadable body read as no answer', async () => {
    const { approveQueuedBuild } = await import(/* @vite-ignore */ HELPER);
    noAnswer();
    await expect(approveQueuedBuild('x')).resolves.toMatch(/no answer from the vessel/);
    globalThis.fetch = vi.fn().mockResolvedValue({ ok: false, json: () => Promise.reject(new SyntaxError('not json')) }) as unknown as typeof fetch;
    await expect(approveQueuedBuild('x')).resolves.toMatch(/no answer from the vessel/);
```
REPLACE:
```tsx
  built('never rejects: a network failure reads as no answer, and an error answer with an unreadable body names its status', async () => {
    const { approveQueuedBuild } = await import(/* @vite-ignore */ HELPER);
    noAnswer();
    await expect(approveQueuedBuild('x')).resolves.toMatch(/no answer from the vessel/);
    // BF-1122 (#2034 F39): an error answer is an answer, so the line names its status.
    globalThis.fetch = vi.fn().mockResolvedValue({ ok: false, status: 500, json: () => Promise.reject(new SyntaxError('not json')) }) as unknown as typeof fetch;
    await expect(approveQueuedBuild('x')).resolves.toBe('The vessel did not confirm Approve (500). Nothing was merged.');
```

**T1-E2 (M1)**
SEARCH:
```tsx
const GENERATION = 'b'.repeat(32);
```
REPLACE:
```tsx
// BF-1122 (#2034 F39): the panel's Reject adds the build's title and the text for the vessel's answer to the chat, as its
// Approve does.
describe("BF-1122: the Build Queue panel's Reject", () => {
  const REJECT = '/api/build/queue/reject';
  const rejected = (): Response => new Response(JSON.stringify({ status: 'ok', message: 'Build rejected' }));

  beforeEach(() => {
    useStore.setState({
      chatHistory: [], activeDag: [], pendingRequests: 0, agents: new Map(), buildQueue: [queueItem('reviewing')],
    });
  });
  afterEach(() => {
    useStore.setState({ buildQueue: null, chatHistory: [] });
  });

  /** Opens the panel and returns its first two Reject controls. The reject route gets `answer`'s response; everything else
   *  answers `{}`. */
  async function openPanel(answer: () => Response | Promise<Response>) {
    const mock = vi.fn<typeof fetch>().mockImplementation(async (input) => (
      String(input) === REJECT ? answer() : new Response('{}')
    ));
    globalThis.fetch = mock;
    render(<IntentSurface />);
    openShell();
    const [reject, second] = await screen.findAllByText('Reject');
    return { reject, second, rejects: () => mock.mock.calls.filter(([input]) => String(input) === REJECT) };
  }

  const ROWS: Array<[string, () => Response | Promise<Response>, string]> = [
    ['a Reject that worked', rejected, 'Build rejected'],
    ['a Reject of a build that is not in review', () => new Response(JSON.stringify({ status: 'error', message: 'Build x not in reviewing status' })), 'Build x not in reviewing status'],
    ['a Reject with no answer', () => Promise.reject(new TypeError('Failed to fetch')), 'Reject got no answer from the vessel. The build may still have been rejected.'],
  ];

  it.each(ROWS)("I-R1 adds the build's title and the text for %s to the chat", async (_label, answer, text) => {
    const { reject, rejects } = await openPanel(answer);
    fireEvent.click(reject);
    expect(rejects()).toHaveLength(1);
    expect(await screen.findByText(`Build "Candidate build": ${text}`)).toBeInTheDocument();
  });

  it('I-R2 with two builds in review each answer names its build, whichever is answered first', async () => {
    useStore.setState({ buildQueue: [queueItem('reviewing'), { ...queueItem('reviewing'), id: 'build-2', title: 'Second build' }] });
    const releases: Array<(response: Response) => void> = [];
    const { reject, second, rejects } = await openPanel(() => new Promise<Response>((resolve) => { releases.push(resolve); }));
    try {
      fireEvent.click(reject);
      fireEvent.click(second);
      expect(rejects()).toHaveLength(2);
      await act(async () => { releases[1](rejected()); });
      expect(await screen.findByText('Build "Second build": Build rejected')).toBeInTheDocument();
      expect(screen.queryByText('Build "Candidate build": Build rejected')).toBeNull();
    } finally {
      await act(async () => { releases.forEach((release) => { release(rejected()); }); });
    }
    expect(await screen.findByText('Build "Candidate build": Build rejected')).toBeInTheDocument();
  });

  it('I-P1 a second press while a Reject runs sends nothing', async () => {
    const releases: Array<(response: Response) => void> = [];
    const { reject, rejects } = await openPanel(() => new Promise<Response>((resolve) => { releases.push(resolve); }));
    try {
      fireEvent.click(reject);
      expect(rejects()).toHaveLength(1);
      fireEvent.click(reject);
      expect(rejects()).toHaveLength(1);
      expect(reject).toHaveAttribute('aria-busy', 'true');
    } finally {
      await act(async () => { releases.forEach((release) => { release(rejected()); }); });
    }
    expect(await screen.findByText('Build "Candidate build": Build rejected')).toBeInTheDocument();
  });
});

const GENERATION = 'b'.repeat(32);
```

**T1-E3 (M1)**
SEARCH:
```tsx
    expect(await screen.findByText(unavailable.message)).toBeInTheDocument();
```
REPLACE:
```tsx
    // BF-1122 (#2034 F39): the chat line names the build.
    expect(await screen.findByText(`Build "Candidate build": ${unavailable.message}`)).toBeInTheDocument();
```

### 4.3 `ui/src/components/bridge/__tests__/BridgeEnvironmentFeed.ad1202.test.tsx`

**T2-E1 (M1)**
SEARCH:
```tsx
    useStore.setState({ agentTasks: [makeTask()] });
    const mock = transport();
```
REPLACE:
```tsx
    useStore.setState({ agentTasks: [makeTask()] });
    const mock = transport(url => (url.pathname.startsWith('/api/build/queue/')
      ? json({ status: 'error', message: 'Build dispatcher not running' }) : undefined));
```

**T2-E2 (M1)**
SEARCH:
```tsx
      expect(init, action).toEqual({
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ build_id: 'build-7' }),
      });
```
REPLACE:
```tsx
      expect(init, action).toEqual(expect.objectContaining({ method: 'POST', body: JSON.stringify({ build_id: 'build-7' }) }));
```

**T2-E3 (M1)**
SEARCH:
```tsx
      expect(document.getElementById(header.getAttribute('aria-controls')!), action).toBe(body);
```
REPLACE:
```tsx
      expect(document.getElementById(header.getAttribute('aria-controls')!), action).toBe(body);
      // BF-1122: both controls are pending while either write runs, so the next press waits for this one's answer.
      await waitFor(() => expect(control, action).not.toHaveAttribute('aria-busy'));
```

## 5. Enumeration (for the reviewer)

- **Callers of the two routes** (Absence A1): the sites of §1 items 1 and 4. After this change all go through `buildQueueApprove.ts`.
- **Importers of `buildQueueApprove.ts`:** `FullKanban.tsx:5` and `IntentSurface.tsx:41` on the base; `BuildReviewButtons.tsx` and `BridgeCards.tsx` after. T1 imports it by path inside its cases.
- **Importers of `BridgeCards.tsx`:** `BridgePanel.tsx` (the card); `GlassLayer.tsx`, `GlassDAGNodes.tsx`, `GlassTaskCard.tsx`, `BridgeKanban.tsx` and `BridgeNotifications.tsx` (constants and helpers).
- **Imports from a component module in the store folder** already exist (`useHearingStore.ts:22`, `useLessonsStore.ts:20`). `bridgeWrites.ts` imports only `utils/crewScopeFetch.ts`, so there is no cycle.
- **Text readers:** `convertedAreas.guard.test.ts:21` (`BridgeCards.tsx?raw`) and `singleEntry.guard.ad1308.test.ts:9` (a glob). Both are in Run A.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:** as in BF-1121 §6.

**Files:** `bq` = `buildQueueApprove.ts`; `br` = `BuildReviewButtons.tsx`; `fk` = `FullKanban.tsx`; `bc` = `BridgeCards.tsx`; `is` = `IntentSurface.tsx`. The I-cases are in T1, the Q-cases in TP.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| R1 | bq | `const QUEUE_REJECT_URL = '/api/build/queue/reject';` | `const QUEUE_REJECT_URL = '/api/build/queue/approve';` | Q-A1 (Reject) |
| R2 | bq | `  if (!answer.ok) return unconfirmedNote(answer, 'Approve', 'Nothing was merged.');` | (an empty line) | Q-A1 (Approve, 500) |
| R3 | bq | `  if (!answer.ok) return unconfirmedNote(answer, 'Reject', 'The build may still have been rejected.');` | (an empty line) | Q-A1 (Reject, 500) |
| R4 | bq | `  return vesselMessage(answer.body) ?? "The vessel's answer to Reject could not be read.";` | `  return "The vessel's answer to Reject could not be read.";` | Q-A1 (a Reject that worked) |
| R5 | bq | `  return vesselMessage(answer.body) ?? "The vessel's answer to Reject could not be read.";` | `  return vesselMessage(answer.body) ?? '';` | Q-A1 (no message) |
| R6 | br | `    if (useRunningBuilds.getState()[buildId]) return;` | (an empty line) | Q-P1 (Kanban card), Q-S1 (Kanban card) |
| R7 | br | `    report(null);` | (an empty line) | Q-P1 |
| R8 | br | `    useRunningBuilds.setState({ [buildId]: false });` | (an empty line) | Q-P1 |
| R9 | br | `  const pending = busy ? PENDING : undefined;` | `  const pending = undefined;` | Q-P1 (Kanban card) |
| R10 | fk | `          <BuildReviewButtons buildId={task.id} report={setNote} />` | `          <BuildReviewButtons buildId={task.id} report={() => undefined} />` | Q-A1 (Kanban card) |
| R11 | bc | `                pending={busy} onClick={() => start(approveQueuedBuild)}` | `                onClick={() => start(approveQueuedBuild)}` | Q-P1 (task card) |
| R12 | bc | `                pending={busy} onClick={() => start(rejectQueuedBuild)}` | `                onClick={() => start(rejectQueuedBuild)}` | Q-P1 (task card) |
| R13 | bc | `          {note && (` | `          {false && (` | Q-A1 (task card) |
| R14 | is | `` report={(text) => { if (text) addChatMessage('system', `Build "${item.title}": ${text}`); }} `` (28 leading spaces) | `                            report={() => undefined}` | I-R1 |
| R15 | is | `` report={(text) => { if (text) addChatMessage('system', `Build "${item.title}": ${text}`); }} `` (28 leading spaces) | `                            report={(text) => { if (text) addChatMessage('system', text); }}` | I-R1, I-R2 |

**No rows** for imports, comments and styles. R14 and R15 run T1, which mounts `IntentSurface`: run it alone.

## 7. Milestones (rules as in BF-1121 §7)

**Run M1a (2 files):** TP, T2. **Run M1b (1 file, alone):** T1.

**Run A (10 files):**
- `src/components/bridge/__tests__/BuildReview.bf1122.test.tsx`
- `src/components/bridge/__tests__/BridgeEnvironmentFeed.ad1202.test.tsx`
- `src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx`
- `src/components/bridge/__tests__/BridgeShell.ad1202.test.tsx`
- `src/components/ui/__tests__/convertedAreas.guard.test.ts`
- `src/__tests__/GlassLayer.test.tsx`
- `src/__tests__/GlassAdaptive.test.tsx`
- `src/__tests__/GlassDAGNodes.test.tsx`
- `src/__tests__/App.bf710.test.tsx`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`

**Run B (1 file, alone):** T1.

T1 mounts `IntentSurface` and its peak memory is not measured. It is not on the lane's cap-culprit list. If it hits the cap, the Builder stops and reports it, and the orchestrator decides how to run it. Every other file that mounts `IntentSurface` runs in M3's whole UI suite.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's stage lists, then §3's | On a tree that holds BF-1121's stage `final`: apply stage `tests`, then stage `final`. Each SEARCH matches exactly once, ignoring leading whitespace. Each §6 `old` occurs once at stage `final`. Type-check the emitted files in a scratch tree. | the base tree; each stage's sha256 |
| M1 | Builder | TP, T1-E1 to T1-E3, T2-E1 to T2-E3 | Runs M1a and M1b. §4's table must hold: 34 new and 2 changed red at the named assertions, every other case green. Any departure is a hard stop. | each case's result and first failing assertion |
| M2 | Builder | BQ-E1 to BQ-E3, BR, FK-E1 to FK-E3, BC-E1 to BC-E5, IS-E1, IS-E2 | Runs A and B: all green. | the runs' counts; the eight files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 | the campaign of record |
| M3 | orchestrator, after merging `origin/main`, with BF-1121's | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11; §12 | the whole-suite count; the tracking |

- Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
- No `git stash`; stage by path. No `tsc` while a gate runs.
- If a mutated file or a test file changes after the campaign, rerun the rows it affects.

## 8. What does not change

- Both requests' URL, method, body and `Content-Type`, and the routes.
- The vessel's message for Approve, and BF-937's line for an OK answer with no message. In the panel's chat both now follow the build's title. The route sends a message in each of its returns (`routers/build.py:246`, `:249`, `:255`).
- Where the controls show: a Kanban card under REVIEW, a panel row whose status is `reviewing`, a task card with `requires_action`.
- The size and look of every control at idle.
- The task card is still not reachable (F300).
- The pending state is one page's. A second tab or device can still send a second request while the first runs; §1 item 5 says what it can be answered.
- A request is not cancelled and has no time limit here. While it does not end, its build's controls stay pending; a page reload clears that state.

## 9. Follow-ups

**Settled here:** F39's build Reject on two surfaces and the task card's Approve and Reject. After this change F39 has the rank changes left (wave 3).

**New rows to file on #2034** (after a duplicate search):
1. A page reload forgets the build queue. The HXI fills it only from `build_queue_update` and `build_queue_item` events, no UI code reads `GET /api/build/queue`, and the vessel's state snapshot carries no queue. A build in review then shows nowhere until the next queue event.
2. Three other writes of the main chat do not read their answer: self-mod approve (`IntentSurface.tsx:949`), design approve (`:1001`) and build resolve (`:1633`). Each route answers 200 with `status: 'error'` and a text (`chat.py:1450-1451`, `design.py:49`, `build.py:145-146`), and the Captain sees nothing.
3. **For the main lane:** no route of `src/probos/routers/build.py` declares `Depends(require_crew_scope)`. After this change the HXI sends the token for `/api/build/queue/approve` and `/api/build/queue/reject`, so those two can be gated. The HXI's calls to `/api/build/approve` and `/api/build/resolve` still send none. Same class and order as F301.
4. **For the main lane:** two Rejects of one build that overlap on the vessel both pass the status check (`build_dispatcher.py:425-427`) and both run `WorktreeManager.remove`, because the status changes only after it (`:428-430`). The second `del self._worktrees[build_id]` (`worktree_manager.py:126`) then raises a `KeyError` that the route does not catch (`routers/build.py:266`). Read, not run. Two pages can still send both.
5. An HTTP-OK answer to Approve with no readable message still reads `Approve request failed: no answer from the vessel. Nothing was merged.` although an answer arrived (`buildQueueApprove.ts`, `queueApproveMessage`; pinned by the case `returns the vessel message, or a fixed line when it sent none` in `BuildQueueApprove.bf937.test.tsx`). Each return of the route's handler carries a message today.

**Amend F300:** the task card's Approve and Reject now show their answers, so only the producer question is left.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1122 (#2034 F39 in part), UI only, on BF-1121. Contract: `prompts/bf-1122-build-approve-and-reject-show-the-answer.md`, section 2.
>
> **Verify these properties:**
> 1. Every answer to Approve and to Reject gives one text on each surface, and each text is true for every answer that shows it. An OK answer with `status: 'error'` shows the vessel's message.
> 2. `approveQueuedBuild` and `rejectQueuedBuild` never reject.
> 3. On one page a build has at most one Approve or Reject running, whichever of its controls sends it, including a control mounted while it runs. The controls settle when the request ends, and another build's controls are not affected.
> 4. Both requests are the base's URL, method, body and `Content-Type`, sent through `sendWrite`.
> 5. In the Build Queue panel each text goes to the chat with the title of the build it answers, also when it arrives after the row is gone.
> 6. With no text and nothing running, the rendered markup is the base's on the three surfaces.
> 7. In `IntentSurface.tsx` only the import and the panel's two buttons change. `useStore.ts` does not change.
> 8. Of the two changed assertions in `BuildQueueApprove.bf937.test.tsx`, the helper's pinned the defect of §1 item 4, and the chat's pinned a line that does not name its build.
> 9. Each new case asserts its premise first, and every held request is released in a `finally`.
> 10. No file outside §0's list changes, apart from §11's tracking files and BF-1121's.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; one documents commit with BF-1121's)

**Before step 3:** `grep -c -F "### BF-1122 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` (M1's results, the run counts, the campaign of record, §12's checks, any departures).
2. **`PROGRESS.md`:** a new top entry with the host's local date. Heading: `**BF-1122 (<date>), #2034 F39 in part -- Approve and Reject of a build in review show the vessel's answer.**` Bullets: cause (§1), change (§2; the Captain rebuilds `ui/dist`, no restart), tests, reach (validated in jsdom and Chromium with stubs; the task card has no producer, F300; live reach not measured), the contract path. The word `open` must not be in the heading's first 120 characters.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1122 -- a build's Approve and Reject show the vessel's answer (`<date>`, #2034 F39)
   - **The rule.** An HTTP-OK answer to Approve or Reject of a build in review shows the vessel's message when it carries one (without one, Approve keeps its fixed line and Reject says that the answer could not be read). A crew-scope refusal shows the crew-scope words; another HTTP error names its status. While one of the two runs for a build, that build's Approve and Reject are pending on the whole page. The Build Queue panel puts the text in the chat with the build's title; a card shows it under its controls while it is mounted.
   - **Why.** Reject dropped every answer, and its route answers 200 when it did not reject. A second press while the first ran could be answered as an error although the first had worked.
   - **Rejected.** A check of the HTTP status alone; no text after a Reject that worked; a pending state held by each mounted control.
4. **The ledger pair, `roadmap.md` and `reference-projects.md`:** as in BF-1121 §11 steps 4 and 5.
5. **#2034, after the merge:** amend F39 and F300 (§9); file §9's rows after a duplicate search; comment with the pull request and the merge commit; tell the main lane that the two queue routes can be gated.

## 12. PR text rules and the live check

**Title (alone):** `HXI: Approve and Reject of a build in review show the vessel's answer on the Kanban card, in the Build Queue panel and on the task card, one write at a time`
**Title (one pull request with BF-1121):** the shared title in that contract's section 12.

**Body, commit messages and scan:** as in BF-1121's section 12.

**The live check:** none on demand. The controls show only for a build in review, and the Captain has no control in the HXI that puts one there. If a build reaches review: press Reject on its Kanban card. **Expected:** the card moves to DONE and shows "rejected by Captain". Reject discards the build's worktree and branch, so use it only on a build you do not want.

**Without the Captain (the orchestrator, Chromium, outside any gate window; the result goes in the Build notes).** Use the harness of BF-1121's section 12.
- **Kanban:** `window.__store.setState({ mainViewer: 'kanban', missionControlTasks: [<a task in review>] })`.
- **Panel:** set `buildQueue: [<an item with status 'reviewing'>]` and open the main chat.
- **Task card:** set `bridgeOpen: true` and `agentTasks: [<a task with requires_action true and status 'review'>]`, then expand the card.
1. **Idle, base against candidate, at 390 px and 1280 px:** the two controls' `outerHTML` and boxes are equal on each surface.
2. Stub `/api/build/queue/reject` to answer 500 as plain text. Press Reject on each surface and assert the text. On the two cards it wraps under the controls.
3. Stub it to answer `{"status":"ok","message":"Build rejected"}` after 2 s. Press Reject twice. Assert one request, and `aria-busy` on both controls before the answer. On the Kanban, repeat it with one press, then set `mainViewer` to `system` and back to `kanban` before the answer: both controls are pending, a press sends nothing, and they settle after the answer.
A departure goes to the Architect before the merge.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge.
2. The campaign of record shows every §6 row killed by its named case.
3. `git diff --name-only origin/main...HEAD` lists §0's files, this prompt, §11's tracking files, and BF-1121's.
4. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1122 -- " DECISIONS.md` prints 1.
5. The broad gate is green with a receipt, and BF-1121 §12's scan prints nothing.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- Internal: BF-937 (the vessel's words for Approve), BF-1116 (both controls of a card pending while either runs), BF-1118 (the token), BF-1121 (`unconfirmedNote`). **Absorbed.**
- External: no search. This is ProbOS-specific plumbing over helpers that exist. `docs/research/reference-projects.md` was not examined for the same reason.
- Blind spots settled: a 200 that is not a rejection; an error after the rejection; the false error of a second press; an answer that arrives after the row is gone.
- Considered, deferred: a guard on the vessel against two overlapping Rejects of one build (§9).

## 15. Verified Against Codebase (2026-12-23 at `7d7d546a6162224d3206eee0e34bcca8cb970cc7`)

```
git ls-tree -r refs/review/w17-main <files>
  769b2fbf0a440b48addefb51ab16abe8ad0f2d7a ui/src/store/buildQueueApprove.ts
  b36784cd117cb826caf2eceead05d26a1d6ce940 ui/src/components/bridge/FullKanban.tsx
  6dd6ec9c51bf5fd54e8b894ef49e4d961dbe302d ui/src/components/bridge/BridgeCards.tsx
  95f94040aa574e26d9abb040df015be7b1f2f398 ui/src/components/IntentSurface.tsx
  aeda8e459cfe25f84e07d83a568cfcdf477e1438 ui/src/__tests__/BuildQueueApprove.bf937.test.tsx
  944ad48b36857cdb912b22a1c045343e95694d8a ui/src/components/bridge/__tests__/BridgeEnvironmentFeed.ad1202.test.tsx
Read whole: buildQueueApprove.ts, FullKanban.tsx, BridgeCards.tsx, both test files, bridgeWrites.ts, Button.tsx
Read by range: IntentSurface.tsx 36-45, 925-1029, 2000-2189; useStore.ts 1095-1140, 3425-3499, 3900-3999; types.ts 241-296
src/probos/routers/build.py 1-371; src/probos/build_dispatcher.py 270-436; src/probos/build_queue.py 20-149
src/probos/worktree_manager.py 107-128; src/probos/runtime.py 2236-2254; src/probos/routers/chat.py 1443-1458
Newest change: FullKanban.tsx, buildQueueApprove.ts a3803ad9a; BridgeCards.tsx 6720bf7b3; IntentSurface.tsx 7dde26a81
```

### Absence Verified (2026-12-23)

The orchestrator ran the `git grep` commands of A1 to A5 at `refs/review/w17-main` = `7d7d546a6162224d3206eee0e34bcca8cb970cc7`. A6 is about live numbering, not about that tree.

```
A1 CLAIM: four production files name the two queue routes
   RUN:   git grep -n -F /api/build/queue refs/review/w17-main -- ui
   FOUND: outside tests, IntentSurface.tsx:2126, BridgeCards.tsx:102, FullKanban.tsx:91, buildQueueApprove.ts:5
   HOLDS: yes
A2 CLAIM: no route of build.py has a crew-scope check
   RUN:   git grep -n -F require_crew_scope refs/review/w17-main -- src/probos/routers/build.py
          src/probos/routers/wardroom.py src/probos/routers/design.py src/probos/routers/chat.py   (one command)
   FOUND: 0 hits
   HOLDS: yes
A3 CLAIM: nothing on the vessel produces a task with requires_action
   RUN:   git grep -n -E "requires_action|action_type" refs/review/w17-main -- src
   FOUND: action_type in conn.py, initiative.py and tools/browser/actions.py; requires_action: 0 hits
   RUN:   git grep -n -E "EventType\.(BUILD_QUEUE_ITEM|BUILD_QUEUE_UPDATE|TASK_CREATED|TASK_UPDATED)" refs/review/w17-main -- src
   FOUND: routers/build.py:334 (BUILD_QUEUE_UPDATE) and runtime.py:2241 (BUILD_QUEUE_ITEM) only
   HOLDS: yes
A4 CLAIM: no UI code reads GET /api/build/queue, and the state snapshot carries no build queue
   RUN:   A1's command; git grep -n -F build_queue refs/review/w17-main -- src/probos/runtime.py
          src/probos/ws_event_stream.py src/probos/api.py   (one command)
   FOUND: A1's hits outside tests are writes; runtime.py:98, :588, :1455, :2238, :3414 (the import, the attribute and its
          uses); ws_event_stream.py and api.py: 0 hits
   HOLDS: yes
A5 CLAIM: no Playwright spec presses a build's Approve or Reject
   RUN:   git grep -n -E "/api/build|build-queue|missionControlTasks|buildQueue" refs/review/w17-main -- ui/e2e
   FOUND: 0 hits
   RUN:   the Grep tool, "build_queue|agentTasks|requires_action|task_created|task_updated" in ui/e2e at commit
          d120cd4263ed393a33e3b90845ad87a316c73ec9 (git diff --stat from it to refs/review/w17-main over ui/e2e prints nothing)
   FOUND: ad1202-bridge-stations.spec.ts only (:185, :295, :475-478): the one spec that shows a build's controls, on the task card
   RUN:   git show refs/review/w17-main:ui/e2e/ad1202-bridge-stations.spec.ts, its clicks, key presses and focus calls
   FOUND: in the two tests that place a task (:293 and :471) it clicks the launcher, disclosures and the card's header (:199,
          :206, :215, :311) and presses no key
   HOLDS: yes
A6 CLAIM: BF-1122 is free
   RUN:   the commands of BF-1121's A5
   FOUND: nothing above BF-1120 but BF-1121, allocated here
   HOLDS: on 2026-12-23. PENDING: run again before the commit
```

## Build notes

Written at M3 on 2026-12-23 (the host's local date; the clock times below are UTC) from the branch `fix/bf-1121-bf-1123-hxi-thread-lock-build-queue-and-communications-writes-20261223` (BF-1122's code is `3568cfc14`, on top of BF-1121's code `a6b42fc54`, which these notes do not cover; the merge of `origin/main` is the last item of What was built), the Builder's report and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (34 new test instances, TP 29 in 1 new test file and T1 5 in 1 existing one, all 34 red on the base; two existing cases of T1 change an assertion and are red on the base; one existing case of T2 is loosened and stays green; 15 mutation rows); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-23 (wave 2 of the HXI queue, second of two, built on BF-1121's stage final; Opus 5.6), written against `7d7d546a6`; the branch also carries wave 3's contract, BF-1123, whose notes are in its own prompt. The build took three review rounds of the contract: round 1 returned `NOT READY` with seven findings (one P2, three P3, three P4; `Size findings: 0`), round 2 `NOT READY` with one finding (P4, a regression of the first repair), and round 3 `READY` with `Size findings: 0` and nothing to repair.

### What was built

- `4c715020d` BF-1122: the build prompt for Approve and Reject of a build in review (they show the vessel's answer on the Kanban card, in the Build Queue panel and on the task card, one write at a time, and send the page's crew-scope token) (c0)
- `1c13e8b69` BF-1122: the build prompt after review round 1 (the pending guard of Approve and Reject is held by build id outside the controls, the panel names the build it answers, and the claims and the tracking text say what the code does) (c1, the candidate of round 2)
- `54730da7c` BF-1122: the build prompt after review round 2 (the filing row cites the case that pins the inherited behaviour by its title) (c2, the candidate of round 3)
- `3568cfc14` BF-1122: Approve and Reject of a build in review show the vessel's answer on the Kanban card, in the Build Queue panel and on the task card, one write at a time for a build (M1 and M2 together)
- `852a0af26` Merge `origin/main` (`aa6cc8a6f`, the merge of pull request #2245) into the branch (after BF-1123's contract commits and before its code)
- `790efff5d` BF-1122: the build prompt's DECISIONS rule says that an HTTP-OK answer shows the vessel's message when it carries one (the audit of these notes found the rule overstated; one line of the contract's section 11 item 3; no code, test or other section changes)
- `1fce65f34` Merge `origin/main` (`01641c2da`, the merge of pull request #2247, the main lane's) into the branch, after BF-1123's code; it changes no file under `ui/` (the branch's `ui/` tree is `435763c135d47183bf6f67e8adc164937b46e85f` before and after it) and touches none of the paths of these changes

The change's own files, `git diff --numstat a6b42fc54 3568cfc14 -- ui` (BF-1121's code is the commit below it; 364 insertions and 111 deletions in all):

```
80	4	ui/src/__tests__/BuildQueueApprove.bf937.test.tsx
5	41	ui/src/components/IntentSurface.tsx
12	11	ui/src/components/bridge/BridgeCards.tsx
62	0	ui/src/components/bridge/BuildReviewButtons.tsx
4	35	ui/src/components/bridge/FullKanban.tsx
5	6	ui/src/components/bridge/__tests__/BridgeEnvironmentFeed.ad1202.test.tsx
164	0	ui/src/components/bridge/__tests__/BuildReview.bf1122.test.tsx
32	14	ui/src/store/buildQueueApprove.ts
```

`buildQueueApprove.ts` sends both requests through `sendWrite` (the page's crew-scope token when the page address has one; the URL, method, body and `Content-Type` are the base's) and gives one text for every answer, for Approve and Reject alike: the vessel's `message` for an OK answer (also a 200 with `status: 'error'` and a message); the words of `crewScopeRefusal` for a crew-scope refusal; and for another error BF-1121's `unconfirmedNote`, `<Action> got no answer from the vessel. ...` for none and `The vessel did not confirm <Action> (<status>: <reason>).` or `(<status>). ...` otherwise, with `Nothing was merged.` for Approve and `The build may still have been rejected.` for Reject (the route emits the queue's snapshot after the rejection, `build.py:268`, so an error can follow a build that was rejected, and no text says "refused" except in the crew-scope words). An OK Approve with no message keeps BF-937's line; an OK Reject with no message reads `The vessel's answer to Reject could not be read.`. `approveQueuedBuild` and the new `rejectQueuedBuild` never reject. The new `BuildReviewButtons.tsx` holds `useRunningBuilds`, a page-wide `zustand` store of the builds with a request running, by build id (module-wide on purpose: the Kanban's task takes its id from the queue's item, and each enqueued build draws a new id), the hook `useBuildReview` that starts a write, and `BuildReviewButtons`, the pair of controls the Kanban card and the panel's row share. While a request runs for a build, each Approve and Reject of that build on the page is pending (`aria-busy` and `aria-disabled`, not `disabled`; the task card's shared `Button` through `pending`), including a control mounted later, a press sends nothing, and another build's controls are not affected; the entry is cleared when the request ends. `FullKanban.tsx` and `BridgeCards.tsx` show the text in an element with `role="status"` under their controls; `IntentSurface.tsx` (the import and the panel's two buttons only) adds `Build "<title>": <text>` to the chat for both controls, also when the answer arrives after the row is gone. `useStore.ts`, the routes and the markup at idle are unchanged; no log line, setting or stored value changes.

| File | At the base (`7d7d546a6`, the working-tree CRLF form) | At `3568cfc14` (the oracle's stage final) |
|---|---|---|
| `buildQueueApprove.ts` | `E1A59DB0B13342712C80319B0D3FF96E6BDA6E09988D27BFCFA6D65FC25643C9` (1,581 bytes) | `927C58219A162B8FB14D6C0CED0C42B2D83BE330B79A8DCF2CAD83F6ACD68E16` (2,836 bytes) |
| `BuildReviewButtons.tsx` (BR, new) | none | `953A785A4A9552158B7C1C72F985906057F4556A823759FBE8F35F49B597D166` (2,559 bytes) |
| `FullKanban.tsx` | `FA381E3FAF0CA7923B89903361521020BD27628618530CEFA12347BB8D9E2246` (7,468 bytes) | `B001C835C26D45AF3085BC66ADBF5566DE1BFAC42085274E53C23CD343DAEF2F` (6,373 bytes) |
| `BridgeCards.tsx` | `B08F50B1B5A018BEAD56B1669F352B0E2346DA868CA8F79C3AC01F7A69BE3913` (8,310 bytes) | `19F89170387D49BA25761569B988186E6E991EACF412A84CB870A22BCE1FC6B1` (8,579 bytes) |
| `IntentSurface.tsx` | `B033D2114388197E6A8A7039441F28EDBE26EFE5FB6B705B4C3B263C7757A048` (133,449 bytes) | `102572C5EB1AD9FAEE71B6EFB8EBAD7516E072391B7CC6438B287DBD44EB08D9` (131,728 bytes) |
| `BuildReview.bf1122.test.tsx` (TP, new) | none | `8A23E0A520A16790C600FC71097F0EE583A5FB5E4CC6E5298FE4186C102F6D82` (8,485 bytes) |
| `BuildQueueApprove.bf937.test.tsx` (T1) | `88B8B890B4CA6A9E9542DF0FA60A880E0B4490F2B198C80450981C807DD26642` (9,102 bytes) | `8A8094B5DFD78CE8AFCA5E020B29BAFEC9F08C961AB2B3AD43F03EF74CB93548` (13,230 bytes) |
| `BridgeEnvironmentFeed.ad1202.test.tsx` (T2) | `4763FA03B8C79F4997397774E47FD5A76DFA885A987833439A611B165994E1E0` (26,705 bytes) | `F84FD7628E934D3359CA88AAAC40926218CA4C43B8809EF0F40E0E0A66A5EACB` (26,990 bytes) |

The eight files equal the files the orchestrator's script emitted from the contract's blocks over BF-1121's stage final (`check_blocks_bf1116.py` over `7d7d546a6`: 13 production blocks (BQ-E1 to BQ-E3, FK-E1 to FK-E3, BC-E1 to BC-E5, IS-E1 and IS-E2), 6 test-file edit blocks (T1-E1 to T1-E3 and T2-E1 to T2-E3) and 2 new files (BR and TP), each SEARCH once, working-tree line endings, CRLF; the 15 mutation rows' `old` each once in its emitted file). The orchestrator compared the sha256 of the eight files at the staged diff (all equal, as its candidate-review brief records), and they equal the oracle's stage final at the commit (read with `Get-FileHash` over the work tree when these notes were drafted). BF-1121's change does not touch the six existing files, so the base column is the oracle's `base` map (the files of `7d7d546a6` as `git show` gives them, with the working-tree CRLF line endings); each hash was also read from the same file in the wave-5 merge head's work tree (`71f550a2b`, `speech-hxi-f119`), and the sizes are that tree's. The type-check oracle (`tsc_oracle.ps1` through `tsc_guarded.ps1`, milestone `w2-bf1122-oracle-r3`, BF-1121's stage final and BF-1122's laid over `7d7d546a6`) exited 0 in 21.5 s (peak 1,343 MB) at 21:02Z. Its first run (milestone `w2-bf1122-oracle-r1`, over BF-1121's first emission, 20:56Z) exited 1 with the same two TS7024 errors, both in BF-1121's `ConnectPhoneCard.test.tsx`; none was in BF-1122's files.

### Red first (M1) and the focused set (M2)

The guarded runs (`vitest_guarded.ps1` or the base-measurement wrapper `measure_base_runs.ps1` over it, one worker, a 1,024 MB cap, `--reporter=verbose`; each row is the run's `RESULT` line and `Tests` summary read from the saved logs in `%TEMP%\hxi-capped` and the runner's `vitest-guarded.csv`; the time in each row's first cell is the run's UTC end time, from that CSV). The Builder's four runs (21:49Z to 21:54Z) ran beside the broad gate of the wave-5 pair (label `hxi-bf1119-1120`, started 21:38:59Z, finished 22:27:15Z by its receipt) through `vitest_beside.ps1`, under the Architect's `vitest-beside` ruling of 2026-12-23:

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run M1a on the base (the orchestrator, `m1a-bf1122-base`, 30.1 s, peak 449 MB; TP and T2 over BF-1121's stage final) (ended 20:59:34Z) | scratch tree | 2 | 29 failed, 9 passed (38); 4 `not wrapped in act` lines |
| Run M1b on the base (`m1b-bf1122-base`, 11.0 s, peak 486 MB; T1 alone) (ended 20:59:52Z) | scratch tree | 1 | 7 failed, 9 passed (16); 20 `not wrapped in act` lines |
| Run M1a (the Builder, `m1a-bf1122-red`, 32.1 s, peak 432 MB; stage `tests` over the base's production files) (ended 21:49:35Z) | the branch at `a6b42fc54` | 2 | 29 failed, 9 passed (38); the same counts as the orchestrator's run; 4 `not wrapped in act` lines |
| Run M1b (the Builder, `m1b-bf1122-red`, 12.3 s, peak 466 MB; T1 alone) (ended 21:50:43Z) | the branch at `a6b42fc54` | 1 | 7 failed, 9 passed (16); 20 `not wrapped in act` lines |
| Run A on the base (`runA-bf1122-base`, 45.2 s, peak 542 MB; Run A's 9 existing files over BF-1121's stage final) (ended 21:00:45Z) | scratch tree | 9 | 173 passed; 2 `not wrapped in act` lines |
| Run B on the base (`runB-bf1122-base`, 5.3 s, peak 466 MB; T1 alone) (ended 21:00:58Z) | scratch tree | 1 | 11 passed; 10 `not wrapped in act` lines |
| Run A (the Builder, `m2-bf1122-runA`, 52.2 s, peak 542 MB) (ended 21:53:16Z) | `3568cfc14`'s files | 10 | 202 passed (the base's 173 and the 29); 2 `not wrapped in act` lines |
| Run B (the Builder, `m2-bf1122-runB`, 6.7 s, peak 441 MB; T1 alone) (ended 21:53:49Z) | `3568cfc14`'s files | 1 | 16 passed (the base's 11 and the 5); 20 `not wrapped in act` lines |

The 29 red cases of Run M1a are exactly TP's 29 instances (Q-A1 x16, Q-A2, Q-P1 x2, Q-S1 x2, Q-T1 x8) and its 9 green cases are T2's, among them the task-card case the contract loosens (green before and after); the 7 red cases of Run M1b are the 5 new instances (I-R1 x3, I-R2 and I-P1) and the 2 changed cases (`adds the answer the vessel gave to the chat` and `never rejects: ...`), and its 9 other cases are green. The first failure of each is the assertion the contract's section 4 table names (by message in the saved summary of the orchestrator's runs): 17 x `findByRole('status')` finds nothing (Q-A1's 14 rows that show nothing on the base, Q-A2 and Q-P1 x2); 8 x the comparison of the `init` (Q-T1: the base's has no `mode`, `redirect` or `cache`, and no `authorization` on the page with `?token=`); 2 x `expected "vi.fn()" to be called 1 times, but got 3 times` (Q-S1: the base has then sent 3); on the Kanban card's two Approve rows of Q-A1 the text's `toBe` (the base shows `Approve request failed: no answer from the vessel. Nothing was merged.`); and in Run M1b `findByText` for the line with the build's title rejects (I-R1 x3, I-R2 and `adds`), `toHaveLength(1)` fails for I-P1 (the base sends 2), and the changed `never rejects` case gets the base's `no answer from the vessel` line for a 500. The Builder read the first failing assertion of every red case from its log, and none failed at its premise (as the candidate review's brief records). After the eight files are in place all 34 new and 2 changed cases are green (Run A's 202 and Run B's 16). The contract's section 7 left T1's peak memory unmeasured (it mounts `IntentSurface`): 466 MB on the base and 441 MB with the build, under the cap.

One difference the build produced: Run B prints 20 `not wrapped in act` lines against the base's 10, because each of the 5 new panel cases adds two `IntentSurface` lines, of the kind the base's three panel cases already print (Run M1b on the base prints the same 20); Run A prints the base's 2. No line is new in kind, and the eight files equal the contract's blocks, so no wait or `act` was added beyond them.

### Campaign of record

The orchestrator's runner `run_rows_spec.py` (not in the repository; a row counts as killed only when each case its cell names fails (an id alone needs one failing instance unless the spec gives a count; the record's `failed_names` lists the instances that failed), the run is complete, its stderr log is found and no framework timeout occurred; the baseline needs exit 0), one guarded run of the killer's test file per row, the file restored and hashed after each run, on a copy of the candidate's tree in a scratch tree, beside the broad gate of the wave-5 pair through `vitest_beside.ps1` (21:57:27 to 22:01:59Z on 2026-12-23: one run at a time, each watched from outside and stopped at the gate guard's first new `WARNING` or `TRIPPED` line, and the record holds no watcher stop; record `campaign-bf1122.json`, spec `bf1122-rows-spec.json`). 16 runs: the BASE (TP and T1) passed 45 of 45, and each of the 15 rows of section 6 was killed by every case its cell names; 0 restore failures, and every run ended as expected. A row whose killer is a case id alone names every instance of it (Q-P1 has 2, I-R1 3); the runner needs one failing instance unless the spec gives a count, and the record's `failed_names` shows that every instance failed in each such row; a row whose cell gives a parenthetical (a surface or an answer) names that instance. R8 removes the line that clears the pending entry: 28 of TP's 29 cases fail, because the build stays pending for the rest of the file.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE | none (baseline: the test files of the change) | none | 45 passed (45) | none |
| R1 | `buildQueueApprove.ts` | Q-A1 (Reject) | 12 failed, 17 passed (29) | **Q-A1** |
| R2 | `buildQueueApprove.ts` | Q-A1 (Approve, 500) | 4 failed, 25 passed (29) | **Q-A1** |
| R3 | `buildQueueApprove.ts` | Q-A1 (Reject, 500) | 8 failed, 21 passed (29) | **Q-A1**, Q-P1 |
| R4 | `buildQueueApprove.ts` | Q-A1 (a Reject that worked) | 6 failed, 23 passed (29) | **Q-A1**, Q-P1 |
| R5 | `buildQueueApprove.ts` | Q-A1 (no message) | 2 failed, 27 passed (29) | **Q-A1** |
| R6 | `BuildReviewButtons.tsx` | Q-P1 (Kanban card), Q-S1 (Kanban card) | 2 failed, 27 passed (29) | **Q-P1**, **Q-S1** |
| R7 | `BuildReviewButtons.tsx` | Q-P1 | 2 failed, 27 passed (29) | **Q-P1** |
| R8 | `BuildReviewButtons.tsx` | Q-P1 | 28 failed, 1 passed (29) | Q-A1, Q-A2, **Q-P1**, Q-S1, Q-T1 |
| R9 | `BuildReviewButtons.tsx` | Q-P1 (Kanban card) | 2 failed, 27 passed (29) | **Q-P1**, Q-S1 |
| R10 | `FullKanban.tsx` | Q-A1 (Kanban card) | 13 failed, 16 passed (29) | **Q-A1**, Q-P1, Q-T1 |
| R11 | `BridgeCards.tsx` | Q-P1 (task card) | 2 failed, 27 passed (29) | **Q-P1**, Q-S1 |
| R12 | `BridgeCards.tsx` | Q-P1 (task card) | 2 failed, 27 passed (29) | **Q-P1**, Q-S1 |
| R13 | `BridgeCards.tsx` | Q-A1 (task card) | 14 failed, 15 passed (29) | **Q-A1**, Q-A2, Q-P1, Q-T1 |
| R14 | `IntentSurface.tsx` | I-R1 | 7 failed, 9 passed (16) | I-P1, **I-R1**, I-R2, adds, says |
| R15 | `IntentSurface.tsx` | I-R1, I-R2 | 6 failed, 10 passed (16) | I-P1, **I-R1**, **I-R2**, adds |

### Type check, the whole UI suite and the browser

- `npx tsc -b` and the whole UI suite on the merged tree (the tree at `78ddc6839`, after the first merge of `origin/main`; it holds BF-1121, BF-1122 and BF-1123; the later merge of the main lane's pull request is checked to change no file under `ui/`, so these figures stand for the tree the broad gate runs on, apart from the repair named below): `npx tsc -b` through `tsc_guarded.ps1` (milestone `w23-merged-78ddc6839`, 01:19:51Z on 2026-12-24) exited 0 in 23.1 s (peak 1,355 MB) on that tree, whose `ui/` tree is `435763c135d47183bf6f67e8adc164937b46e85f`. The whole UI suite: shard 1 of 2 passed on it (`run_suite_bf1089.ps1`, one worker, label `w2-suite-s1`, 23:58:31Z to 00:09:39Z on 2026-12-23 and 24: 288 files and 3,629 tests passed in 668.5 s, peak 1,425 MB, the live archive unchanged); shard 2 of 2 passed on it too (`run_suite_bf1089.ps1` through `suite_beside.ps1`, run beside the main lane's gate `bf1124` under their note of 01:59Z on #2173; one worker, label `w2-suite-s2`, 02:05:49Z to 02:16:15Z on 2026-12-24: 288 files passed, 3,402 tests passed and 1 skipped in 622.6 s, peak 1,471 MB, the live archive unchanged), and the two shards' 576 files are all the test files under `ui/src`. After the integrated review (BF-1123's notes, Review) the branch's last commit adds two lines to each of two test fixtures and no production file, so its `ui/` tree is `bb7bf9acde3fe60673f6bfc27789c7cc9e2c67a9`, not the one above; on that tree `npx tsc -b` (milestone `w23-fixture-repair-staged`, 02:17:48Z) exited 0 in 22.1 s (peak 1,458 MB), and the two repaired files with BF-1123's own test file passed (3 files, 77 tests, 30.3 s, `vitest_beside.ps1`, 02:16:50Z). CI's `ui-tests` job runs the whole suite on the pull request. The emitted files over the base type-checked at exit 0 (What was built).
- **A real browser** (Chromium through Playwright against Vite dev servers, every request answered inside the browser; the base is the wave-5 merge head `71f550a2b` (the tree `f119`) on port 5196, the candidate a scratch tree at commit `c75df3391` (`ui/` tree `a3c7eb0fe`) that holds BF-1121, BF-1122 and BF-1123 over that head, served on the same port after the base server was stopped, and whose sixteen BF-1121 and BF-1122 files equal the oracle's stage final by sha256 (read when these notes were drafted); 2026-12-23, after the wave-5 gate had finished (its receipt: 22:27:15Z); the result files record 22:36Z for the base and 22:41Z for the candidate: `live-bf1122-base.result.json` and `live-bf1122-cand.result.json`), with one build in review on each surface: the Kanban card (`missionControlTasks` with a task in `review`), the panel's row (`buildQueue` with an item `reviewing`, the main chat open) and the task card (`agentTasks` with `requires_action` true, the Bridge open and the card expanded). **Idle** (the contract's section 12, step 1): the controls' container `outerHTML` (length and SHA-1) and the two controls' boxes are equal on the base and the candidate on every surface at 1280 px and at 390 px: the Kanban card 534 characters (`9e48f82732aebecf9415dde8ccbf35d184688ca3`; Approve 58.6 x 17 and Reject 48 x 17), the panel's row 498 (`8a96be031a43a73afd3d3f6d38fbb6abf7aabd02`; the same sizes) and the task card 1,153 (`a6433777a62b968ed75e85dcb21d9917d20ea6ab`; each control 167 x 24). **Text** (step 2): with a Reject answered 500 as plain text, the base sends one request and shows nothing on any surface; the candidate shows `The vessel did not confirm Reject (500). The build may still have been rejected.` in a status element under the Kanban card's controls (247 x 20) and under the task card's (340 x 24), each fitting (`scrollWidth` equal to `clientWidth`), and as the chat line `Build "Candidate build": The vessel did not confirm Reject (500). The build may still have been rejected.` in the panel. **Held** (step 3): a Reject held for 2 s, then Reject and Approve pressed (both forced): on each surface the base sends three requests and neither control is busy; the candidate sends one, both controls have `aria-busy="true"` and the Reject control is not `disabled` (the probe reads `disabled` on Reject only; that Approve is not `disabled` is established by the code and the component tests in jsdom, not by the Chromium check), and the Reject control has settled after the answer. **Leave and return** (step 3, the Kanban): with a Reject held, the main viewer is set to `system` and back to `kanban`, and Reject and Approve are pressed: the base has then sent three requests; the candidate has sent one, both controls are pending, and they settle after the answer. No page error was raised in any run. The panel's `rejectBox` in the text run is not the box of the row's idle control (it is the first element named Reject on the page after the chat line was added, and which element that is was not read): the check for that surface is the chat line's text. A routed stub cannot show a real vessel's answer; what the HXI shows after it loses its socket was not read here, and no build was in review on a live vessel (the contract's live check is none on demand).

### Review

Each round a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builder), by reading, and a candidate review of the built diff.

- **Round 1** (the whole contract, 34 minutes): `NOT READY`, seven findings, `Size findings: 0`. R1 (P2): the pending guard was held by the mounted control, and the Kanban is mounted only while the main viewer is the Kanban, so a card that unmounts took its busy state with it and the Captain could press again for a build whose first write still ran; the dispatcher checks the status and then awaits the worktree's removal before changing it, so two overlapping Rejects both pass the check, and the contract's claim that a second answer says "not in reviewing status" was only sometimes true. R2 (P3): the panel handed only the text to the chat, so with several builds in review the answers could not be told apart. R3 (P3): the two new exports had no return annotation. R4 (P4): the DECISIONS rule said every error answer names its status, which a crew-scope refusal and an HTTP-OK error do not. R5 (P4): the absence evidence rested on mutable work trees. R6 (P4): two stale test descriptions. R7 (P3, injected-only, inherited): an HTTP-OK answer with no readable message is still "no answer" in Approve (BF-937's pin): a filing row only. The Architect (one read-only consult on `claude-opus-5-6` for both wave-2 contracts, 10 minutes; design suspect for R1, which it repaired by moving the pending state into a page-wide store keyed by build id, its option (a), the rest of the design standing) upheld all seven and repaired the contract with 49 old-to-new pairs, `1c13e8b69`.
- **Round 2** (the delta of the first repair): `NOT READY`, `Size findings: 0`, one finding. R2-1 (P4, a regression of the first repair, ordinary contract-reader reach): the new filing row 5 of section 9 cited `BuildQueueApprove.bf937.test.tsx:250-258`, the lines of the first commit's emission; in the repaired emission that case is at 269 to 277 and the lines cited hold queue-announcement cases. The orchestrator listed every test-file line citation in both contracts: this was the only stale one. Every other property held (the store and its merge semantics, every pressing case's wait for its answer, the Q-S1 and Q-P1 traces, the panel's chat text, the 25 hunks of the repair mapped to the Architect's pairs, the counts). The Architect (one consult, 32 s of model time per its `duration_ms`) cited the case by its title, because the line numbers of an emitted file move whenever a block above them changes, `54730da7c`.
- **Round 3** (the delta of that one-line repair): `READY`, `Size findings: 0`, nothing to repair. The title occurs once in the emitted test file (line 269) and once in the base, and its assertion (lines 275-276) expects exactly the base's line; the only other test-line citations (`convertedAreas.guard.test.ts:21` and `singleEntry.guard.ad1308.test.ts:9`) are right at the base in files the contract does not edit; the delta is one insertion and one deletion. Its one note concerned the brief, not the contract: its count of the emitted files (12 including `hashes.json`).
- **The built candidate** (the staged diff, about 10 minutes): `READY`, `Size findings: 0`, two P3 findings, neither blocking (Findings recorded). It found the eight path-limited diffs equal to sections 3 and 4, the staged paths exactly the eight (364 insertions, 111 deletions), no comment of the Builder's own and no unused addition (name-and-use searches); URLs, `POST`, `{build_id}` and `Content-Type` kept through `sendWrite` (the queue ids are 12 hex characters, `build_queue.py:77`); a build's pending entry shared by all its controls, merged by `zustand` so that other builds' entries are kept, and subscribed to by a control mounted later; the panel's closure capturing the title and the chat action, so the line goes to the chat also when the row is gone (`IntentSurface.tsx:2096-2099`); the seams compatible (`BridgeCards.tsx`'s other exports unchanged; no import cycle, the dependency tracing ending at `crewScopeFetch.ts`); and every new case asserting its premise first and releasing held requests in `finally`. It did not execute any test, build or browser, nor verify the counts or the hashes.

### Departures

None from the contract. The eight files equal the oracle's stage final, and the Builder (a fresh `claude-sonnet-5.5` agent, in one delegation of about 20 minutes) applied the blocks and returned no finding against the contract or the tree, no departure and no comment of its own.

### Findings recorded

- **To file on #2034 after a duplicate search, from the candidate review (P3, in this change, injected-only):** `BuildReviewButtons.tsx:21-26` sets the shared pending entry before `report(null)` and the awaited write and clears it only afterwards, not in a `finally`, so a writer or a reporter that threw would leave the build pending until a page reload; both helpers never reject (`bridgeWrites.ts:21-28`, `crewScopeFetch.ts:36-42`) and the reporters are state setters, so there is no ordinary trigger. The smallest repair is to clear in a `finally`, including around the first `report` call.
- **The candidate review's other P3** is inherited, retained by the contract's section 2 and already row 5 below.
- **The contract's section 9 rows, to file on #2034 after a duplicate search:** 1. a page reload forgets the build queue: the HXI fills it only from `build_queue_update` and `build_queue_item` events, no UI code reads `GET /api/build/queue`, and the vessel's state snapshot carries no queue, so a build in review shows nowhere until the next queue event. 2. Three other writes of the main chat do not read their answer: self-mod approve (`IntentSurface.tsx:949`), design approve (`:1001`) and build resolve (`:1633`); each route answers 200 with `status: 'error'` and a text (`chat.py:1450-1451`, `design.py:49`, `build.py:145-146`), and the Captain sees nothing. 3. For the main lane: no route of `src/probos/routers/build.py` declares `Depends(require_crew_scope)`; the HXI now sends the token for `/api/build/queue/approve` and `/api/build/queue/reject`, so those two can be gated, and its calls to `/api/build/approve` and `/api/build/resolve` still send none (the same class and order as F301). 4. For the main lane: two Rejects of one build that overlap on the vessel both pass the status check (`build_dispatcher.py:425-427`) and both run `WorktreeManager.remove`, because the status changes only after it (`:428-430`); the second `del self._worktrees[build_id]` (`worktree_manager.py:126`) then raises a `KeyError` that the route does not catch (`routers/build.py:266`); read, not run, and two pages can still send both. 5. An HTTP-OK answer to Approve with no readable message still reads `Approve request failed: no answer from the vessel. Nothing was merged.` although an answer arrived (`queueApproveMessage`; pinned by the case `returns the vessel message, or a fixed line when it sent none` in `BuildQueueApprove.bf937.test.tsx`); each return of the route's handler carries a message today.
- **Amend F300 on #2034:** the task card's Approve and Reject now show their answers, so only the producer question is left (the contract's section 1 item 7: nothing on the vessel produces a task with `requires_action`). After this change F39 has the rank changes left, which are BF-1123's, on the same branch.
- **Stated limits** (the contract's sections 2 and 8): a Kanban card or a task card that goes away before the answer shows no text (a Kanban card that changed column because the vessel rejected the build shows the build's error, `rejected by Captain`), and a control mounted while the request runs is pending until it ends and then shows no text, while the panel's text still goes to the chat; two builds with the same title read alike in the chat, because the build's id is not added (the panel's row shows the title and the AD number); the pending state is one page's, so a second tab or device can still send a second request while the first runs; a request is not cancelled and has no time limit here, so while it does not end its build's controls stay pending and a page reload clears that state; and the task card is still not reachable (F300).
