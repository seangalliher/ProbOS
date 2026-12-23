# BF-1122 -- Approve and Reject of a build in review show the vessel's answer on the Kanban card, in the Build Queue panel and on the task card, one write at a time, and send the page's crew-scope token (#2034 F39 in part)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-23
**Status:** Ready for review. Builds on BF-1121's stage `final`, in the same branch. If a blob differs from §15 at the build base, re-anchor mechanically, and ask the Architect if a design point moves.
**Dependencies:** BF-1121 (`unconfirmedNote`). No file is shared with BF-1119 or BF-1120; `useStore.ts` does not change.
**Estimated tests:** §4. 31 new test instances (31 red, 0 green) in 1 new and 1 existing test file. One existing assertion changes and is red on the base. One existing case in a third file is loosened and stays green.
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
5. **A second press while a Reject runs** sends a second request. The build is then no longer in review, so the second answer says so although the first one worked.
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

2. **One write at a time for a pair of controls.** While an Approve or a Reject runs, both are pending and a press sends nothing. A press clears the card's earlier text.
3. **Where the text shows:** under the Kanban card (BF-937's line), under the task card's two controls, and for the Build Queue panel in the chat, as Approve's answer already does.
4. **Both requests** go through `sendWrite`, so they carry the page's crew-scope token when the page address has one. Their URL, method, body and `Content-Type` are the base's.
5. **At idle (no text, nothing running)** the rendered markup of the three surfaces is the base's. §12 measures it.
6. **When the control goes away** before the answer:
   - **the panel:** the text still goes to the chat;
   - **the Kanban card and the task card:** the text is not shown. A Kanban card that changed column because the vessel rejected the build shows the build's error, `rejected by Captain`.

**Rejected:**
- An `ok` check alone: §1 item 2.
- No text after a Reject that worked: the vessel's event moves the card, but a page whose socket is down would then say nothing.
- The shared `Button` on the Kanban card and in the panel: its 24 px minimum makes both taller at idle.
- A pending state shared by the surfaces: it needs a store entry per build for a case where the Captain presses the same build's Reject in two places at once.
- Leaving the task card out: it would drop answers again on the day it gets a producer.
- The panel's text prefixed with the build's title: Approve's is not, and `useStore.ts` already names the build when it reaches review.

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
/* BF-1122 (#2034 F39): Approve and Reject of a build in review. `useBuildReview` sends one write at a time and reports the
 * text for its answer; `BuildReviewButtons` is the pair of controls the Kanban card and the Build Queue panel share. The
 * task card uses the hook with its own controls. */

import { useState, type CSSProperties } from 'react';
import { approveQueuedBuild, rejectQueuedBuild } from '../../store/buildQueueApprove';

/** `start` sends `write` for `buildId` unless one is running. `report` gets `null` when it starts, then the text. */
export function useBuildReview(buildId: string, report: (text: string | null) => void) {
  const [busy, setBusy] = useState(false);
  const start = async (write: (buildId: string) => Promise<string>): Promise<void> => {
    if (busy) return;
    setBusy(true);
    report(null);
    const text = await write(buildId);
    setBusy(false);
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

export function BuildReviewButtons({ buildId, report }: { buildId: string; report: (text: string | null) => void }) {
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
                          <BuildReviewButtons buildId={item.id} report={(text) => { if (text) addChatMessage('system', text); }} />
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
- stage `tests` = TP, T1-E1, T1-E2, T2-E1, T2-E2, T2-E3;
- stage `final` = every block (adding BQ-E1 to BQ-E3, BR, FK-E1 to FK-E3, BC-E1 to BC-E5, IS-E1, IS-E2).

**Harness notes.**
- **TP** mounts `FullKanban` and `TaskCard`, not `IntentSurface`. T1 already mounts `IntentSurface`, so the panel's cases are there.
- An answer of the routes is 200 with `status` and `message`. A crew-scope refusal is `{"detail": "<code>"}`. An unhandled error is a plain-text 500.
- Q-P1 and I-P1 hold a request. The press that starts it is inside the `try`, and the `finally` releases every request held.
- On both of TP's surfaces the text is the only element with `role="status"`.

| Case | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|
| Q-A1 (8 rows, 2 surfaces: 16) | red | premise: one request to the action's path. Kanban, the two Approve rows: the text's `toBe` fails (the base shows `Approve request failed: no answer from the vessel. Nothing was merged.`). Every other row: `findByRole('status')` rejects |
| Q-A2 (the task card's Approve) | red | premise: one request. `findByRole('status')` rejects |
| Q-T1 (2 actions, 2 pages, 2 surfaces: 8) | red | premise: one request. The comparison of the `init` fails: the base's has no `mode`, `redirect` or `cache`, and no `authorization` on the page with `?token=` |
| Q-P1 (2 surfaces) | red | premise: one request, answered 500. `findByRole('status')` rejects |
| I-R1 (3 rows) | red | premise: one request to the reject route. `findByText(<text>)` rejects |
| I-P1 | red | premise: one request after the first press. After the second, `toHaveLength(1)` fails: the base sends 2 |
| T1's `never rejects` (changed) | red | the base answers a 500 with `Approve request failed: no answer from the vessel. Nothing was merged.` |

Totals: 31 new instances (TP 27, T1 4), 31 red, 0 green; and 1 changed case, red.

**Changed existing cases:**
- T1's `never rejects: a network failure and an unreadable body read as no answer`: its second half gave an error answer and expected "no answer", which is §1 item 4. It now expects the status.
- T2's task-card case: the two routes answer in their own shape, its `init` is compared by method and body, and each press waits for the control to settle. Green before and after. Q-T1 compares the whole `init`.

**Green guards (existing, unchanged):** T1's other cases, which hold BF-937's message, its no-message line and both requests; T2's other cases, which hold the task card's look and its shared controls; `convertedAreas.guard.test.ts` (no raw control in `BridgeCards.tsx`).

### 4.1 `ui/src/components/bridge/__tests__/BuildReview.bf1122.test.tsx`

**TP (new file `ui/src/components/bridge/__tests__/BuildReview.bf1122.test.tsx`):**
```tsx
/** BF-1122 (#2034 F39): Approve and Reject of a build in review show the vessel's answer on the Kanban card and on the
 * Bridge's task card. The answers have the shape of src/probos/routers/build.py:231-270. The Build Queue panel's cases are
 * in src/__tests__/BuildQueueApprove.bf937.test.tsx, which mounts IntentSurface. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';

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

const SURFACES: Array<[string, () => void]> = [
  ['Kanban card', () => {
    useStore.setState({ missionControlTasks: [KANBAN_TASK] });
    render(<FullKanban />);
  }],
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
    globalThis.fetch = vi.fn().mockResolvedValue({ ok: false, json: () => Promise.reject(new SyntaxError('not json')) }) as unknown as typeof fetch;
    await expect(approveQueuedBuild('x')).resolves.toMatch(/no answer from the vessel/);
```
REPLACE:
```tsx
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
// BF-1122 (#2034 F39): the panel's Reject adds the text for the vessel's answer to the chat, as its Approve does.
describe("BF-1122: the Build Queue panel's Reject", () => {
  const REJECT = '/api/build/queue/reject';

  beforeEach(() => {
    useStore.setState({
      chatHistory: [], activeDag: [], pendingRequests: 0, agents: new Map(), buildQueue: [queueItem('reviewing')],
    });
  });
  afterEach(() => {
    useStore.setState({ buildQueue: null, chatHistory: [] });
  });

  /** Opens the panel. The reject route gets `answer`'s response; everything else answers `{}`. */
  async function openPanel(answer: () => Response | Promise<Response>) {
    const mock = vi.fn<typeof fetch>().mockImplementation(async (input) => (
      String(input) === REJECT ? answer() : new Response('{}')
    ));
    globalThis.fetch = mock;
    render(<IntentSurface />);
    openShell();
    const reject = await screen.findByText('Reject');
    return { reject, rejects: () => mock.mock.calls.filter(([input]) => String(input) === REJECT) };
  }

  const ROWS: Array<[string, () => Response | Promise<Response>, string]> = [
    ['a Reject that worked', () => new Response(JSON.stringify({ status: 'ok', message: 'Build rejected' })), 'Build rejected'],
    ['a Reject of a build that is not in review', () => new Response(JSON.stringify({ status: 'error', message: 'Build x not in reviewing status' })), 'Build x not in reviewing status'],
    ['a Reject with no answer', () => Promise.reject(new TypeError('Failed to fetch')), 'Reject got no answer from the vessel. The build may still have been rejected.'],
  ];

  it.each(ROWS)('I-R1 adds the text for %s to the chat', async (_label, answer, text) => {
    const { reject, rejects } = await openPanel(answer);
    fireEvent.click(reject);
    expect(rejects()).toHaveLength(1);
    expect(await screen.findByText(text)).toBeInTheDocument();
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
      await act(async () => {
        releases.forEach((release) => { release(new Response(JSON.stringify({ status: 'ok', message: 'Build rejected' }))); });
      });
    }
    expect(await screen.findByText('Build rejected')).toBeInTheDocument();
  });
});

const GENERATION = 'b'.repeat(32);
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
| R6 | br | `    if (busy) return;` | (an empty line) | Q-P1 (Kanban card) |
| R7 | br | `    report(null);` | (an empty line) | Q-P1 |
| R8 | br | `    setBusy(false);` | (an empty line) | Q-P1 |
| R9 | br | `  const pending = busy ? PENDING : undefined;` | `  const pending = undefined;` | Q-P1 (Kanban card) |
| R10 | fk | `          <BuildReviewButtons buildId={task.id} report={setNote} />` | `          <BuildReviewButtons buildId={task.id} report={() => undefined} />` | Q-A1 (Kanban card) |
| R11 | bc | `                pending={busy} onClick={() => start(approveQueuedBuild)}` | `                onClick={() => start(approveQueuedBuild)}` | Q-P1 (task card) |
| R12 | bc | `                pending={busy} onClick={() => start(rejectQueuedBuild)}` | `                onClick={() => start(rejectQueuedBuild)}` | Q-P1 (task card) |
| R13 | bc | `          {note && (` | `          {false && (` | Q-A1 (task card) |
| R14 | is | `                          <BuildReviewButtons buildId={item.id} report={(text) => { if (text) addChatMessage('system', text); }} />` | `                          <BuildReviewButtons buildId={item.id} report={() => undefined} />` | I-R1 |

**No rows** for imports, comments and styles. R14 runs T1, which mounts `IntentSurface`: run it alone.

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
| M1 | Builder | TP, T1-E1, T1-E2, T2-E1 to T2-E3 | Runs M1a and M1b. §4's table must hold: 31 new and 1 changed red at the named assertions, every other case green. Any departure is a hard stop. | each case's result and first failing assertion |
| M2 | Builder | BQ-E1 to BQ-E3, BR, FK-E1 to FK-E3, BC-E1 to BC-E5, IS-E1, IS-E2 | Runs A and B: all green. | the runs' counts; the eight files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 | the campaign of record |
| M3 | orchestrator, after merging `origin/main`, with BF-1121's | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11; §12 | the whole-suite count; the tracking |

- Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
- No `git stash`; stage by path. No `tsc` while a gate runs.
- If a mutated file or a test file changes after the campaign, rerun the rows it affects.

## 8. What does not change

- Both requests' URL, method, body and `Content-Type`, and the routes.
- Approve's message, and BF-937's line for an OK answer with no message. The route always sends one.
- Where the controls show: a Kanban card under REVIEW, a panel row whose status is `reviewing`, a task card with `requires_action`.
- The size and look of every control at idle.
- The task card is still not reachable (F300).
- The surfaces do not share a pending state. If two show the same build, the second Reject is answered `not in reviewing status`.

## 9. Follow-ups

**Settled here:** F39's build Reject on two surfaces and the task card's Approve and Reject. After this change F39 has the rank changes left (wave 3).

**New rows to file on #2034** (after a duplicate search):
1. A page reload forgets the build queue. The HXI fills it only from `build_queue_update` and `build_queue_item` events, no UI code reads `GET /api/build/queue`, and the vessel's state snapshot carries no queue. A build in review then shows nowhere until the next queue event.
2. Three other writes of the main chat do not read their answer: self-mod approve (`IntentSurface.tsx:949`), design approve (`:1001`) and build resolve (`:1633`). Each route answers 200 with `status: 'error'` and a text (`chat.py:1450-1451`, `design.py:49`, `build.py:145-146`), and the Captain sees nothing.
3. **For the main lane:** no route of `src/probos/routers/build.py` declares `Depends(require_crew_scope)`. After this change the HXI sends the token for `/api/build/queue/approve` and `/api/build/queue/reject`, so those two can be gated. The HXI's calls to `/api/build/approve` and `/api/build/resolve` still send none. Same class and order as F301.

**Amend F300:** the task card's Approve and Reject now show their answers, so only the producer question is left.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1122 (#2034 F39 in part), UI only, on BF-1121. Contract: `prompts/bf-1122-build-approve-and-reject-show-the-answer.md`, section 2.
>
> **Verify these properties:**
> 1. Every answer to Approve and to Reject gives one text on each surface, and each text is true for every answer that shows it. An OK answer with `status: 'error'` shows the vessel's message.
> 2. `approveQueuedBuild` and `rejectQueuedBuild` never reject.
> 3. A pair of controls has at most one request running, from either control, and both settle after the answer.
> 4. Both requests are the base's URL, method, body and `Content-Type`, sent through `sendWrite`.
> 5. In the Build Queue panel an answer that arrives after its row is gone still goes to the chat.
> 6. With no text and nothing running, the rendered markup is the base's on the three surfaces.
> 7. In `IntentSurface.tsx` only the import and the panel's two buttons change. `useStore.ts` does not change.
> 8. The changed assertion in `BuildQueueApprove.bf937.test.tsx` pinned the defect of §1 item 4.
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
   - **The rule.** Approve and Reject of a build in review show the vessel's message on every surface. An error answer names its status and is not called "no answer". While one of the two runs, both are pending. The Build Queue panel puts the text in the chat; the cards show it under their controls.
   - **Why.** Reject dropped every answer, and its route answers 200 when it did not reject. A second press while the first ran was answered as an error although the first had worked.
   - **Rejected.** A check of the HTTP status alone; no text after a Reject that worked.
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
3. Stub it to answer `{"status":"ok","message":"Build rejected"}` after 2 s. Press Reject twice. Assert one request, and `aria-busy` on both controls before the answer.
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
- Considered, deferred: a pending state shared by the surfaces that show the same build.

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

### Absence Verified (2026-12-23; the trees and the tool are those of BF-1121 §15)

```
A1 CLAIM: four production files name the two queue routes
   RUN:   Grep "build/queue|wardroom/threads/" in ui (not node_modules)
   FOUND: IntentSurface.tsx:2126, BridgeCards.tsx:102, FullKanban.tsx:91, buildQueueApprove.ts:5; the rest are tests
          (BuildQueueApprove.bf937, BridgeEnvironmentFeed.ad1202) or Ward Room routes
   HOLDS: yes
A2 CLAIM: no route of build.py has a crew-scope check
   RUN:   Grep "require_crew_scope" in src/probos/routers/{build,wardroom,design,chat}.py
   FOUND: no matches
   HOLDS: yes
A3 CLAIM: nothing on the vessel produces a task with requires_action
   RUN:   Grep "requires_action|action_type" in src
   FOUND: action_type in conn.py, initiative.py and tools/browser/actions.py; requires_action nowhere
   RUN:   Grep "EventType\.(BUILD_QUEUE_ITEM|BUILD_QUEUE_UPDATE|TASK_CREATED|TASK_UPDATED)" in src
   FOUND: build.py:334 and runtime.py:2241 (the two queue events) only
   HOLDS: yes
A4 CLAIM: no UI code reads GET /api/build/queue, and the state snapshot carries no build queue
   RUN:   A1's Grep; Grep "build_queue" in src/probos/{runtime,ws_event_stream,api}.py
   FOUND: A1's hits are writes; runtime.py:98, :588, :1455, :2238, :3414 (imports and the attribute)
   HOLDS: yes
A5 CLAIM: no Playwright spec presses a build's Approve or Reject
   RUN:   A1's Grep covers ui/e2e: no spec names either route.
          Grep "Approve|Reject|build-queue|/api/build|missionControlTasks|buildQueue" in ui/e2e/*.ts, first 40 lines printed
   FOUND: ad1202-bridge-stations.spec.ts:271-289 and :539 (names in lists); the other printed lines are capability approvals.
          The output was cut at 40 lines, so later files were not read.
   HOLDS: for the routes, yes; for a press by name, only as far as printed (the orchestrator runs it without the limit)
A6 CLAIM: BF-1122 is free
   RUN:   the commands of BF-1121's A5
   FOUND: nothing above BF-1120 but BF-1121, allocated here
   HOLDS: yes (run again before the commit)
```
