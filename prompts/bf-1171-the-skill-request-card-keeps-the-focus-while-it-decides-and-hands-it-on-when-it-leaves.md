# BF-1171 -- the skill request card keeps the focus while it decides, and hands it on when it leaves

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Revised by:** the HXI orchestrator, 2026-12-30, after round 1 of the contract review (six findings, R1 to R6: the result table's tree predicates, the surviving-panel condition of the hand-over, the Chromium qualification, the screen-reader sentence, the conditions of F453's restatement, and the premise assertions of L-2 and L-3) and after round 2, a review of that repair (two P4 text findings: two restatements that still lacked the hand-over's conditions, and "detached" where React clears the refresh button's ref while the node stays connected); the orchestrator also made TA-1's header cite the file by the name its title gives it; and after the mutation campaign, in which row 10 survived L-3: the case L-5 was added, and no code block changed

**Status:** revision 1c, after the mutation campaign
**Issue:** #2034 (F452). It stays open.
**Depends on:** nothing. BF-1172 and BF-1173 may merge before or after it: no code file is shared.
**Tests:** 8 new runs in 1 new file. No existing test changes and none is retired.
**Tree of every anchor:** `552619125c5a2d51b113a017d73d1fc3c84bd683`, `HEAD:ui` = `29f217f4bc80997c77468ac7a3a8cb166fc94bae`. Line numbers are those of this tree; they move in the built files.

## 0. Scope

The skill request card in the Approvals dialog no longer gives the focus to the page when a decision starts, when it fails, or when the card leaves while its panel stays. UI only.

**Short names:** **SP** `ui/src/components/skill/SkillRequestPanel.tsx`; **AC** `ui/src/components/approvals/ApprovalsCenterPanel.tsx`; **RC** `ui/src/components/capability/CapabilityRequestCard.tsx`; **BT** `ui/src/components/ui/Button.tsx`; **ST** `ui/src/store/useStore.ts`; **TA** `ui/src/__tests__/SkillRequestPanel.focus.bf1171.test.tsx` (new); **ES** `ui/e2e/bf1064-pending-focus.spec.ts` (not changed).

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| SP-1 to SP-10, TA-1 | 8 | 5 fail, 3 pass | 1 to 12 | 619 files, 7,623 passed |

**Exit rule.** The change lands whole or not at all. Without the hand-over, a decision that succeeds would still end with the focus on the page.

## 1. Problem

| Premise | Evidence |
|---|---|
| The reason, Approve and Deny are natively disabled while `busy` holds | SP:161, 179, 192 |
| `busy` begins with the accepted press and ends only when the decision fails. After a success the card leaves instead | SP:103-112, 304-310; AC:152-155; ST:2807-2828 |
| Chromium takes the focus from a focused control that becomes natively disabled | measured on the capability card: `prompts/bf-1064-pending-decision-focus.md`, Build notes (Approve), and BF-1157's Build notes (the reason). On this card: section 12 |
| The dialog handles Escape and Tab on itself, so neither handler runs while the focus is on the page | AC:114-148, 167 |
| When the card leaves with the focus in it, nothing hands the focus on | SP:87-207, 335-337 |

**Reach.** Ordinary: the Captain decides a skill request in the Approvals dialog. From the press on, Escape no longer closes the dialog and Tab is no longer held inside it. After a decision that succeeds this stays so, because the card is gone.

**How long a decision takes.** One POST, then the card leaves; the next read of the queue is not waited for (SP:296-310). The time on the live vessel was not measured.

## 2. Solution

### Rules

1. **While this card's decision runs,** its three controls stay focusable.

   | Control | Form | Why this form |
   |---|---|---|
   | the reason | `readOnly` | the browser keeps it focusable and refuses input |
   | Approve, Deny | `aria-disabled` and `aria-busy`, and a press changes nothing | the attributes of the shared pending button (BT:50). The guard `submitting` (SP:98) already stands before every other step |

2. **After a decision that failed,** the controls work again. The text and the focus are where they were.
3. **When a card leaves while its panel stays, and the focus is inside the card,** the focus goes to "Refresh skill requests". This holds for this card's own decision and for a read that no longer lists the request. If the focus is elsewhere, it stays there. When the whole dialog closes, the panel's refresh-button ref has already been cleared when the card's cleanup runs, so the cleanup moves nothing and the dialog's own return of the focus to its opener (AC:101-112) applies as before.

**What the Captain sees.** The card looks as before. After the press, Escape closes the dialog at once, also while the decision is on its way, and the decision still counts. Tab goes from the reason to Approve, to Deny and on through the dialog. When the card leaves while the dialog stays open and the focus is still inside that card, the focus goes to the refresh button of the skill list, so Escape still closes the dialog.

**A screen reader** gets the reason's native read-only state, and `aria-disabled="true"` and `aria-busy="true"` on the two buttons. What it says depends on the browser and the assistive technology, and was not measured.

### Limits

- Nothing on the card shows that a decision runs. This was so before: the inline colours and the pointer cursor also held while the controls were disabled.
- On the desktop, until BF-1172 changes the key handler, a letter pressed without Ctrl, Alt or Meta while a button holds the focus opens a closed command line behind the dialog (F453).
- The card knows only its own decision. If the dialog is closed and opened again while one runs, the request is offered again (section 9).
- That Chromium keeps the focus is what section 12 measures. jsdom keeps it on a disabled control as well. `user-event` treats such a control as the page (its `getActiveElement.js:8-10`), so L-4 is red on the base by that library's rule, not by a browser's.
- What keeps a focus that is outside the leaving card. With the guard, the cleanup does not move it. Without the guard (row 10), the card takes it, and React 19.2.4 gives it back at the end of the commit if the control that had it is still in the document (traced in jsdom, in L-3). If nothing had the focus, React has no control to give it back to, and only the guard keeps the card from taking it (L-5). This was not measured in a browser.

### Rejected

- **BT in place of the two buttons.** It resets the font to the panel's (BT:31), so the buttons would change their look and width.
- **Handing the focus to the next request.** A second Enter would then decide it.
- **Leaving the hand-over to a row of its own.** The harm of the row would remain after every decision that succeeds.
- **A pending state in the store,** as the capability queue has. Section 9 records why one could be wanted.

## 3. The change

All blocks are in `ui/src/components/skill/SkillRequestPanel.tsx`. They are applied in order. Each SEARCH occurs once at the time it is applied.

**SP-1.** The import:

```
<<<<<<< SEARCH
import { useState, useEffect, useCallback, useRef } from 'react';
=======
import { useState, useEffect, useLayoutEffect, useCallback, useRef } from 'react';
>>>>>>> REPLACE
```

**SP-2.** The card's new property:

```
<<<<<<< SEARCH
function RequestCard({ req, onDecide }: {
  req: SkillRequestView;
  onDecide: (id: string, approve: boolean, reason: string) => Promise<void>;
}) {
=======
function RequestCard({ req, onDecide, refreshButton }: {
  req: SkillRequestView;
  onDecide: (id: string, approve: boolean, reason: string) => Promise<void>;
  refreshButton: React.RefObject<HTMLButtonElement | null>;
}) {
>>>>>>> REPLACE
```

**SP-3.** The hand-over:

```
<<<<<<< SEARCH
  const accent = sourceColor(req.source);
=======
  const accent = sourceColor(req.source);
  const root = useRef<HTMLDivElement | null>(null);

  // BF-1171 (#2034 F452): in the Chromium that was measured (148.0.7778.96, on the capability card), a control that becomes
  // natively disabled gives its focus to the page, where the Approvals dialog hears neither Escape nor Tab. So while a decision
  // runs the reason is read-only, the buttons are only marked, and `submitting` refuses the press. A card that leaves while
  // its panel stays, with the focus inside it, hands the focus to the queue's refresh button.
  useLayoutEffect(() => () => {
    if (root.current?.contains(document.activeElement)) refreshButton.current?.focus();
  }, [refreshButton]);
>>>>>>> REPLACE
```

**SP-4.** The card's element:

```
<<<<<<< SEARCH
    <div
      data-testid="skill-request-card"
=======
    <div
      ref={root}
      data-testid="skill-request-card"
>>>>>>> REPLACE
```

**SP-5.** The reason:

```
<<<<<<< SEARCH
          aria-label="decision reason"
          disabled={busy}
=======
          aria-label="decision reason"
          readOnly={busy}
>>>>>>> REPLACE
```

**SP-6.** Approve:

```
<<<<<<< SEARCH
            disabled={busy}
            onClick={() => decide(true)}
=======
            aria-disabled={busy || undefined} aria-busy={busy || undefined} onClick={() => decide(true)}
>>>>>>> REPLACE
```

**SP-7.** Deny:

```
<<<<<<< SEARCH
            disabled={busy}
            onClick={() => decide(false)}
=======
            aria-disabled={busy || undefined} aria-busy={busy || undefined} onClick={() => decide(false)}
>>>>>>> REPLACE
```

**SP-8.** The panel's reference to its refresh button:

```
<<<<<<< SEARCH
  const mounted = useRef(false);
=======
  const mounted = useRef(false);
  const refreshButton = useRef<HTMLButtonElement | null>(null);
>>>>>>> REPLACE
```

**SP-9.** The refresh button:

```
<<<<<<< SEARCH
        <button type="button" aria-label="Refresh skill requests" title="Refresh skill requests"
=======
        <button ref={refreshButton} type="button" aria-label="Refresh skill requests" title="Refresh skill requests"
>>>>>>> REPLACE
```

**SP-10.** The list:

```
<<<<<<< SEARCH
        <RequestCard key={req.id} req={req} onDecide={onDecide} />
=======
        <RequestCard key={req.id} req={req} onDecide={onDecide} refreshButton={refreshButton} />
>>>>>>> REPLACE
```

## 4. Tests

**TA-1.** New file `ui/src/__tests__/SkillRequestPanel.focus.bf1171.test.tsx`:

```tsx
/** BF-1171 (#2034 F452): the skill request card keeps the focus while it decides, and, when it leaves while its panel stays
 * and the focus is inside it, hands the focus to the queue's refresh button. The Approvals dialog, the panel and the store are
 * real. `fetch` answers the two queues and holds each decision until the case answers it; a request for anything else fails
 * the case. jsdom keeps the focus on a natively disabled control, so only a browser shows the blur itself: section 12 of the
 * contract
 * `prompts/bf-1171-the-skill-request-card-keeps-the-focus-while-it-decides-and-hands-it-on-when-it-leaves.md`. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { ApprovalsCenterPanel } from '../components/approvals/ApprovalsCenterPanel';
import type { SkillRequestView } from '../store/types';
import { useStore } from '../store/useStore';

interface Held { answer: Promise<Response>; settle: (response: Response) => void }
interface Post { id: string; approve: boolean; reason: string }

const FIRST: SkillRequestView = {
  id: 'sk-1', agent_id: 'science-2', skill_id: 'summarization', skill_label: 'Summarization', source: 'self',
  justification: 'condense long reports', status: 'requested', linked_simulation_id: null, created_at: 10,
  decided_at: null, decided_by: '', decision_reason: '', pre_metric: null, post_metric: null,
};
const SECOND: SkillRequestView = { ...FIRST, id: 'sk-2', skill_id: 'translation', skill_label: 'Translation' };

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

function hold(): Held {
  let settle: (response: Response) => void = () => {};
  const answer = new Promise<Response>((resolve) => { settle = resolve; });
  return { answer, settle };
}

/** What the skill queue lists, the answer the next decision waits for, and what was sent. */
let rows: SkillRequestView[] = [];
let held: Held = hold();
let posts: Post[] = [];
let unexpected: string[] = [];

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key === 'GET /api/capability-requests/actionable') return json({ view: 'actionable', requests: [] });
  if (key === 'GET /api/skill-requests?status=pending') return json({ requests: rows });
  const decision = /^POST \/api\/skill-requests\/([^/]+)\/decide$/.exec(key);
  if (decision) {
    posts.push({ id: decision[1], ...(JSON.parse(String(init?.body)) as { approve: boolean; reason: string }) });
    return held.answer;
  }
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

/** Lets the started requests, their answers and the renders after them run. */
async function settle(): Promise<void> {
  await act(async () => {
    for (let turn = 0; turn < 10; turn += 1) await new Promise<void>((resolve) => { setTimeout(resolve, 0); });
  });
}

/** Answers the decision that is held. The next one is held again. */
async function answer(response: Response): Promise<void> {
  const current = held;
  held = hold();
  current.settle(response);
  await settle();
}

/** The dialog, opened from a button that has the focus. */
async function openDialog(): Promise<HTMLElement> {
  render(<><button type="button">Opener</button><ApprovalsCenterPanel /></>);
  const opener = screen.getByRole('button', { name: 'Opener' });
  opener.focus();
  act(() => { useStore.setState({ approvalsCenterOpen: true }); });
  await settle();
  expect(screen.getAllByTestId('skill-request-card'), 'premise: every request is shown').toHaveLength(rows.length);
  return opener;
}

function controls(label: string): { field: HTMLElement; approve: HTMLElement; deny: HTMLElement } {
  const card = screen.getByText(label).closest<HTMLElement>('[data-testid="skill-request-card"]')!;
  return {
    field: within(card).getByRole('textbox', { name: 'decision reason' }),
    approve: within(card).getByRole('button', { name: 'Approve' }),
    deny: within(card).getByRole('button', { name: 'Deny' }),
  };
}

const refreshButton = (): HTMLElement => screen.getByRole('button', { name: 'Refresh skill requests' });

beforeEach(() => {
  rows = [FIRST];
  held = hold();
  posts = [];
  unexpected = [];
  useStore.setState(useStore.getInitialState(), true);
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(async () => {
  cleanup();
  held.settle(json({ detail: 'down' }, 503)); // also after a failed assertion: no decision stays open
  await settle();
  useStore.getState().cancelPendingApprovals();
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
  expect(unexpected).toEqual([]);
});

describe('BF-1171: the skill request card and the focus', () => {
  it.each([
    { name: 'Approve', reason: '', sent: { approve: true, reason: '' } },
    { name: 'Deny', reason: 'not now', sent: { approve: false, reason: 'not now' } },
  ])('D-1 [$name] while the decision runs the controls can be reached, and no key or press changes anything', async ({ name, reason, sent }) => {
    const user = userEvent.setup();
    await openDialog();
    const { field, approve, deny } = controls('Summarization');
    if (reason) await user.type(field, reason);
    (name === 'Approve' ? approve : deny).focus();
    await user.keyboard('{Enter}');
    await settle();
    expect(posts, 'premise: one decision is held').toEqual([{ id: 'sk-1', ...sent }]);

    expect(field).toHaveAttribute('readonly');
    for (const control of [field, approve, deny]) expect(control).not.toBeDisabled();
    for (const button of [approve, deny]) {
      expect(button).toHaveAttribute('aria-disabled', 'true');
      expect(button).toHaveAttribute('aria-busy', 'true');
    }

    field.focus();
    await user.keyboard('x');
    for (const next of [approve, deny]) {
      await user.tab();
      expect(next).toHaveFocus();
      await user.keyboard('{Enter}');
      await user.keyboard('[Space]');
    }
    await user.tab();
    expect(screen.getByRole('button', { name: 'Close Approvals' })).toHaveFocus();
    await settle();
    expect(field).toHaveValue(reason);
    expect(posts).toHaveLength(1);
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('D-2 a failed decision gives the card back with its text and its focus, and a new press sends again', async () => {
    const user = userEvent.setup();
    await openDialog();
    const { field, approve, deny } = controls('Summarization');
    await user.type(field, 'ok');
    fireEvent.click(approve); // starts the decision and leaves the focus in the reason
    await settle();
    expect(posts, 'premise: one decision is held').toEqual([{ id: 'sk-1', approve: true, reason: 'ok' }]);
    await answer(json({ detail: 'down' }, 503));

    expect(screen.getByRole('alert')).toHaveTextContent('decision failed (503)');
    expect(field).toHaveFocus();
    await user.keyboard('!');
    expect(field).toHaveValue('ok!');
    for (const button of [approve, deny]) {
      expect(button).not.toHaveAttribute('aria-disabled');
      expect(button).not.toHaveAttribute('aria-busy');
    }
    approve.focus();
    await user.keyboard('{Enter}');
    await settle();
    expect(posts.slice(1)).toEqual([{ id: 'sk-1', approve: true, reason: 'ok!' }]);
  });

  it('L-1 a decided card hands the focus to the refresh button, and Escape closes the dialog', async () => {
    const user = userEvent.setup();
    const opener = await openDialog();
    controls('Summarization').approve.focus();
    await user.keyboard('{Enter}');
    await settle();
    expect(posts, 'premise: one decision is held').toHaveLength(1);
    rows = [];
    await answer(json({ request: {} }));

    expect(screen.queryByTestId('skill-request-card')).toBeNull();
    expect(refreshButton()).toHaveFocus();
    await user.keyboard('{Escape}');
    await settle();
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(opener).toHaveFocus();
  });

  it('L-2 a card that a read takes away hands the focus to the refresh button too', async () => {
    await openDialog();
    const { field } = controls('Summarization');
    field.focus();
    expect(field, 'premise: the reason has the focus').toHaveFocus();
    rows = [];
    await act(async () => { await useStore.getState().refreshPendingApprovals({ queues: ['skill'] }); });

    expect(screen.queryByTestId('skill-request-card')).toBeNull();
    expect(refreshButton()).toHaveFocus();
    expect(posts).toEqual([]);
  });

  it('L-3 a card that leaves without the focus takes no focus from another card', async () => {
    const user = userEvent.setup();
    rows = [FIRST, SECOND];
    await openDialog();
    fireEvent.click(controls('Summarization').approve);
    await settle();
    expect(posts, 'premise: one decision is held').toHaveLength(1);
    const other = controls('Translation');
    expect(other.approve).not.toHaveAttribute('aria-disabled');
    await user.type(other.field, 'later');
    expect(other.field, 'premise: the reason of the other card has the focus').toHaveFocus();
    rows = [SECOND];
    await answer(json({ request: {} }));

    expect(screen.getAllByTestId('skill-request-card')).toHaveLength(1);
    expect(other.field).toHaveFocus();
    expect(other.field).toHaveValue('later');
  });

  it('L-5 a card that leaves while no control has the focus takes none', async () => {
    rows = [FIRST, SECOND];
    await openDialog();
    fireEvent.click(controls('Summarization').approve);
    await settle();
    expect(posts, 'premise: one decision is held').toHaveLength(1);
    act(() => { screen.getByRole('dialog').blur(); }); // the dialog took the focus when it opened
    expect(document.body, 'premise: nothing has the focus').toHaveFocus();
    expect(refreshButton(), 'premise: nor has the refresh button').not.toHaveFocus();
    rows = [SECOND];
    await answer(json({ request: {} }));

    expect(screen.getAllByTestId('skill-request-card')).toHaveLength(1);
    expect(refreshButton()).not.toHaveFocus();
    expect(document.body).toHaveFocus();
  });

  it('L-4 Escape closes the dialog while the decision runs, and the decision still counts', async () => {
    const user = userEvent.setup();
    const opener = await openDialog();
    controls('Summarization').approve.focus();
    await user.keyboard('{Enter}');
    await settle();
    expect(posts, 'premise: one decision is held').toHaveLength(1);
    await user.keyboard('{Escape}');
    await settle();
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(opener).toHaveFocus();

    // The queue still lists the request: only the recorded decision keeps it out.
    await answer(json({ request: {} }));
    expect(useStore.getState().approvalResources.skill.data?.requests).toEqual([]);
    expect(posts).toHaveLength(1);
  });
});
```

| Case | Shows | On the base |
|---|---|---|
| D-1 ['Approve'], D-1 ['Deny'] | rule 1; Tab goes through the card; no second request and no message, also from Deny without a reason | both fail: the reason is not read-only |
| D-2 | rule 2 | passes: a control |
| L-1 | rule 3 after a decision, then Escape | fails: the refresh button has no focus |
| L-2 | rule 3 after a read | fails: the same |
| L-3 | rule 3's limit: the other card keeps its focus and its text while the first leaves, and is free meanwhile. React's commit gives the focus back to a control that stays in the document, so this case does not test the guard | passes: a control |
| L-5 | rule 3's limit when nothing has the focus: the card that leaves takes none. This tests the guard | passes: a control |
| L-4 | Escape during the decision; the decision is kept | fails: the dialog is still there (see Limits) |

## 5. Enumeration

**Mounts of the card.** `<RequestCard` occurs once (SP:336). `<SkillRequestPanel` in production occurs once, hosted (AC:215). `<ApprovalsCenterPanel` in production occurs once (`App.tsx:164`). The Bridge imports the refresh glyph and the queue status and shows the request in its own approval row (`BridgePanel.tsx:14-15, 551-555`). The standalone form of the panel is mounted by tests only.

**Unit tests that draw this card** (4 files):

| File | State of the card where it reads a control | Now |
|---|---|---|
| `SkillRequestPanel.test`:57-58, 70, 90 | at rest: the buttons are there | unchanged |
| `SkillRequestPanel.test`:72, 92, 275, 290 | a press at rest | unchanged |
| `SkillRequestPanel.test`:292-295 | after a failed decision: the message and the card | unchanged |
| `ApprovalReconciliation.bf723`:225, 470 | a press at rest | unchanged |
| `ApprovalPanels.bf710`, `ApprovalsInBridge` | at rest: the card is there or not | unchanged |

No unit test reads a control of this card while a decision runs, and none asserts the focus after the card has left.

**Other unit files that mount the dialog** (5 of 8): `ApprovalsKeyboard.bf724`, `CapabilityRequestPanel`, `BridgeFaults`, `BridgeShell.ad1202`, `AgentProfilePanel.threadKeyed`. None has a skill request. The eighth, `App.bf710`, reads AC as text (:108-116) and does not read SP.

**Readers of SP as text:** `singleEntry.guard.ad1308.test.ts:9-12`, which takes every production source by a glob. It looks for `openAgentProfile`, `openGroupChatThread` and `openWardRoom`; no block holds one.

**Browser specs** (38 under `ui/e2e`, all at its top level). 23 name the skill queue's route: 22 answer it with an empty queue, and `conversation-viewport`:395 lists it among the requests it denies. No file there holds `skill_label`, which every accepted skill request must have (ST:74), so none can draw the card in any state. CI runs no `ui/e2e` spec. No existing browser spec needs a run for this change.

## 6. Mutation table

12 rows, all in SP. Each `old` is a part of one line. It occurs once in the final file, also without its leading and trailing spaces. "(none)" removes it. A case named without a bracket means every run of that case. A label in brackets is as Vitest 4.1.12 prints it. Killers are by reading: a named case fails with its row applied, and others may fail too. A row that moves the focus during a commit needs a case in which React cannot give it back: the focus was inside the card that leaves (L-1, L-2), or nothing had it (L-5). Row 10 survived L-3 for this reason. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | SP | `readOnly={busy}` | (none) | D-1 |
| 2 | SP | `readOnly={busy}` | `disabled={busy}` | D-1 |
| 3 | SP | `readOnly={busy}` | `readOnly` | D-1 ['Deny'], D-2 |
| 4 | SP | `aria-disabled={busy \|\| undefined} aria-busy={busy \|\| undefined} onClick={() => decide(true)}` | `disabled={busy} onClick={() => decide(true)}` | D-1, L-4 |
| 5 | SP | `aria-disabled={busy \|\| undefined} aria-busy={busy \|\| undefined} onClick={() => decide(false)}` | `disabled={busy} onClick={() => decide(false)}` | D-1 |
| 6 | SP | `aria-busy={busy \|\| undefined} onClick={() => decide(true)}` | `onClick={() => decide(true)}` | D-1 |
| 7 | SP | `aria-disabled={busy \|\| undefined} aria-busy={busy \|\| undefined} onClick={() => decide(false)}` | `aria-busy={busy \|\| undefined} onClick={() => decide(false)}` | D-1 |
| 8 | SP | `if (submitting.current) return;` | (none) | D-1 |
| 9 | SP | `if (root.current?.contains(document.activeElement)) refreshButton.current?.focus();` | (none) | L-1, L-2 |
| 10 | SP | `if (root.current?.contains(document.activeElement)) refreshButton.current?.focus();` | `refreshButton.current?.focus();` | L-5 |
| 11 | SP | `useLayoutEffect(() => () => {` | `useEffect(() => () => {` | L-1, L-2 |
| 12 | SP | `ref={refreshButton}` | (none) | L-1, L-2 |

- In this table `\|` stands for `|`. The checker reads the cells without the backslash.
- Row 8 changes a line that this change does not touch. That guard alone now refuses the press.
- The blur has no row. The base run of section 12 is its evidence.

The campaign runs once, on the reviewed tree. Its baseline is TA (8 runs) and `SkillRequestPanel.test` (26 runs, by counting its tables), and every row runs both. Record the base tree and the sha256 of SP. After row 10 survived, TA got the case L-5 and SP did not change. The baseline (34 passed) and every row run again, on the sha256 of SP that was recorded.

## 7. Milestones

One Builder delegation, about 8 tool calls; stop and report at 20. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free: no gate of either lane runs, and the other lane has not asked for a quiet host.

**Before M1,** the orchestrator:

1. **Re-anchors.** Run `git diff --stat 552619125 origin/main --` over SP, AC, BT, ES, `ui/src/App.tsx`, `ui/e2e/_helpers.ts` and the files of Run B. BF-1172's change in `App.tsx` and BF-1173's in ES are expected and need nothing. Any other hunk goes to the Architect. Repeat the searches of section 5 and of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of each file that the blocks produce.
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b` (tests included, `strict`), the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
4. **Runs the page of section 12 on the base.**
5. **Measures the base counts** and the `not wrapped in act` lines of each file of Run B, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B (7) | `SkillRequestPanel`, `ApprovalPanels.bf710`, `App.bf710`, `ApprovalReconciliation.bf723`, `ApprovalsInBridge`, `ApprovalsKeyboard.bf724`, `singleEntry.guard.ad1308` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** For Run B I counted the lines that match `^\s*(it|test)(\.each)?\(`. An `.each` line counts once, so these are lower bounds, in the order of the table: 15, 7, 10, 15, 30, 19, 4. TA is expected to read 0 act lines. A rise elsewhere goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 on the base; Run A | 8 run, 5 fail, 3 pass (section 4) |
| M2 | SP-1 to SP-10; Runs A and B | A 8; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the page on the candidate | exit 0; section 12's counts; 12 rows killed; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The vessel, the decision request, its body and its answer, and the store.
- The panel's list, its status line, its reads and what its refresh button does.
- The rule that Deny needs a reason, and its message.
- The card's texts, layout, colours and cursor.
- The dialog's own handling of Escape and Tab, and where the focus goes when the dialog closes.
- `CapabilityRequestCard.tsx`, its tests and ES (BF-1173), and `App.tsx` (BF-1172).

## 9. Follow-ups (not here)

By reading. Search for duplicates before filing.

**Closed by this change,** after the merge: F452 on #2034.

**New rows for #2034:**

- **While a skill decision runs, closing and opening the Approvals dialog offers the request again** (P4, ordinary reach, pre-existing). `busy` and `submitting` belong to the mounted card (SP:92-93), and the store learns of a skill decision only when it has succeeded (SP:304-310). A new card can send a second decision until the first is answered. The vessel refuses a request that is already decided with a 400 (`src/probos/routers/skill_requests.py:142-146`). If the first decision fails while the dialog is closed, nothing says so. Before this change the way there was the close button; now Escape does it too. Likely repair: a set of deciding ids in the store, as the capability queue has (ST:2831, 2846-2852).
- **The Approvals dialog gives the focus to the page when the row that opened it is gone** (P4, ordinary reach, pre-existing). It returns the focus to its opener only if that element is still in the document (AC:107-111), and the Bridge's row leaves with its request.

**For the main lane (vessel):** none.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. No control of the card becomes natively disabled in any state.
2. The presses that reach the POST are the same set as on the base: none while this card's decision runs, and no Deny without a reason.
3. While the decision runs, no user input changes the reason, and a refused press shows no message.
4. The hand-over happens exactly when a card leaves while its panel stays and the focus is inside the card. It runs before the browser drops the focus, and not on a new render of the same card.
5. When the whole dialog closes, the hand-over does not take the focus from the dialog's own return to its opener.
6. After a failed decision the text and the focus are kept, and the marks are gone.
7. The enumeration names every mount of the card, every test that draws it and every browser spec that can.
8. Each `old` of section 6 occurs once in SP, and each `new` compiles under `strict`.
9. The comment, the Limits, the pull request's text and the documents say what the code does. They promise a kept focus in Chromium only.

## 11. Tracking

- **Number:** BF-1171, claimed on #2173 (`8217335047`). The Architect found no other use in the commit messages of all refs or in this tree on 2026-12-30. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope. Give the Chromium version and the samples of section 12 on both trees.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. Other changes may insert at the same heading. It stays there once, so the block applies in any order of merge and whether or not the batch before it is there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1171 -- the skill request card keeps the focus while it decides, and hands it on when it leaves (<date>, #2034 F452)
- **The rule while a decision runs.** As on the capability card (BF-1157), nothing is natively disabled: the reason is read-only, and Approve and Deny carry `aria-disabled` and `aria-busy` and refuse the press. In the Chromium that was measured (148.0.7778.96, on the capability card), a focused control that becomes natively disabled gives its focus to the page, where the Approvals dialog hears neither Escape nor Tab.
- **The rule when the card leaves.** While its panel stays and the focus is inside the card, the focus goes to "Refresh skill requests", after a decision and after a read that no longer lists the request. When the whole dialog closes, the panel's refresh-button ref has already been cleared and the dialog's own return of the focus to its opener applies. This is BF-1064's rule for the capability card. The next request is not the target, because a second Enter would decide it.
- **What it does not do.** The card knows only its own decision: if the dialog is closed and opened again while one runs, the request is offered again. On the desktop, until the key handler is changed (F453, BF-1172), a letter pressed without Ctrl, Alt or Meta while a button holds the focus opens a closed command line behind the dialog.
- **Rejected.** The shared button in place of the card's two: it would change their font and width.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1171 (<date>), #2034 -- the skill request card keeps the focus while it decides, and hands it on when it leaves.**`
  - The ledger reads a status word in the first 120 characters of a heading. Neither heading holds one, by reading; the orchestrator runs the word search on both before the commit.
  - It keeps the qualifications of the DECISIONS entry, and it says that only Chromium was measured.
  - Remaining: the two new rows of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: the skill request card keeps the keyboard focus while it decides and when it leaves`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1171: the skill request card keeps the focus while it decides, and hands it on when it leaves (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1171 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In the Approvals dialog, deciding a skill request gave the focus to the page. Escape then did not close the dialog, and Tab was not held inside it, also after the decision had succeeded.
  - Now the reason and both buttons can be reached while the decision runs, but not changed or pressed again. Escape closes the dialog also then, and the decision still counts.
  - When the request leaves the list with the focus on its card and the dialog stays open, the focus goes to "Refresh skill requests".
  - What it does not change: if the dialog is closed and opened again while a decision runs, the request is offered again until the answer is there.
  - The measurement: the Chromium version, and the samples on the base and on the candidate. No other browser was measured.
- `npx tsc -b`, and the whole UI suite on the candidate: **619** files, **7,623** passed, 1 skipped on this tree. If the measured base differs from 618 files and 7,615 passed, add 1 file and 8 passed to it.

**The page.** Lab files outside the repository, in `D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui`. ES is not edited: BF-1173 changes it.

| File | Made from | Changes |
|---|---|---|
| `e2e/bf1171-probe.spec.ts` | ES as it is on `552619125`: its warm-up, isolation, fixtures, `openApprovals`, `sampleFocus`, `sampleHold`, `attributesOf` and teardown | the rows below in place of E1 to E7, and the changes listed below |
| `playwright.bf1171probe.config.ts` | `ui/playwright.bf1064.config.ts` | its own spec, port, Vite configuration and output folder (`chromium-bf1171`); `PROBE_LABEL` and `PROBE_OUT` as in `playwright.bf1160probe.config.ts`; `channel: 'chromium'` when `PROBE_CHANNEL` is `chromium`, else no channel |
| `vite.bf1171probe.config.ts` | `ui/vite.bf1064.config.ts` | its own port |

- **Port 5267,** from `PROBOS_BF1171_PORT` with that default, in both configurations. No lab configuration named it on 2026-12-30. Check before every run that nothing listens on it. If something does, set the variable to a free port that no lab configuration names, and note it.
- **Command,** in the lab's `ui`, through the lane's capped runner, with `PROBE_LABEL` ending in `base` or `cand`: `npx playwright test -c playwright.bf1171probe.config.ts --workers=1 --max-failures=0`. Every run has its own label.
- **The tree.** The lab's `src` and its `e2e/_helpers.ts` equal the tree under test by hash before each run. The record holds the sha256 of SP, AC and the helper. A `cand` label needs `readOnly={busy}` in SP, and a `base` label needs it absent.
- **Changes to the copied spec:**
  - The capability queue answers `{ view: 'actionable', requests: [] }`.
  - The skill queue answers one request with the fields of TA's `FIRST`, the id `request-skill-1` and the agent Ezri. It answers none from the moment a success is released.
  - `POST /api/skill-requests/request-skill-1/decide` is held until the row releases it, with `{ request: {} }` or with a 503. The teardown releases it with the 503. It is the one permitted write.
  - `sampleFocus` gives the element's `aria-label`, else the trimmed text of a button, else the tag name: this card's buttons have no `aria-label`.
- **Type check.** As in section 7 of `prompts/bf-1157-the-request-cards-fields-and-buttons-keep-their-focus.md`, with this spec in the `include`: no message.
- **Records.** Each reading is written to the row's JSON before anything is asserted on it. A bounded wait that ends without its event is recorded and fails the row. A press counts from the moment it was made. A product result that is missing is a failed verdict, not a failed premise, and it does not stop the later readings.
- **Recorded in every row:** the reads of each queue with their times, the decisions that arrived and the ones answered, and the three controls' `disabled`, `readOnly`, `aria-disabled` and `aria-busy` during the hold.

**Premises of every row, asserted first.** The dialog is open and shows one skill card. The named control has the focus directly before the decision starts. Exactly one decision has arrived, and it is still unanswered after the second hold sample. If a premise fails, the row says nothing about the change (line 1 or 2 of the result table).

A **hold sample** is the focus after two animation frames, and again after 250 ms. Every row starts on a fresh page in a new context.

| Row | Do | Expected on the base | Expected on the candidate |
|---|---|---|---|
| P-1 | focus Approve, press Enter. Take the hold samples. Release the success and wait until the card is gone. Sample the focus. Press Escape | both hold samples `BODY`; after the release `BODY`; the dialog is still open | both hold samples `Approve`; after the release `Refresh skill requests`; the dialog is closed |
| P-2 | type `ok` in the reason and keep the focus there. Start the decision with a dispatched click on Approve, which moves no focus. Take the hold samples. **Base:** press Escape, then Tab once. **Candidate:** press `x`, then Tab three times, sampling after each, then Escape. Release the success | both hold samples `BODY`; the dialog is still open after Escape. Where Tab goes is recorded and not judged | both hold samples `decision reason`; the value is still `ok`; Tab goes to `Approve`, `Deny`, `Close Approvals`; Escape closes the dialog and the Bridge's approval row has the focus; after the release that row is gone, and one decision was sent with the reason `ok` |
| P-3 | type `not now` in the reason, focus Deny, press Enter. Take the hold samples. Release the 503 and wait for the alert. Sample the focus. Press Escape | both hold samples `BODY`; the alert says `decision failed (503)`; the focus is `BODY`; the dialog is still open | both hold samples `Deny`; the same alert; the focus is `Deny`; no mark is left on the buttons; the reason is still `not now`; the dialog is closed |

**The result table.** The first line that fits a run decides it. The base rows run before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a page error, a denied request, a label that does not fit the tree, or a premise other than the focus failed | the page is wrong. Repair it and run the row again |
| 2 | the control did not take the focus before the decision | run that row on both trees with `PROBE_CHANNEL=chromium`, if the full Chromium is installed, and judge those runs from line 1. If it fails there too, or the full Chromium is not installed, stop: it goes to the Architect |
| 3 | on the base, any difference from the base column | stop. The premise goes back to the Architect |
| 4 | on the candidate, any difference from the candidate column | stop. The finding goes to the Architect. A second run does not replace it |
| 5 | the row reads as its column says | go on |

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel. When a skill request is pending, open the Approvals dialog from the Bridge, Tab to Approve or, with a reason typed, to Deny, and press Enter. The request leaves the list, and Escape closes the dialog.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 12 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. Every row of the page ends on line 5 of section 12's result table, on both trees.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** BF-1157 gave the capability card the same forms, and BF-1064 its hand-over (RC:87-90; `CapabilityRequestPanel.tsx:47-48`). AD-1202 1b says why a pending control is not natively disabled (BT:53-55). Taken over. Not taken over: the rules for a queue read and for a failed one. On this card neither disables anything.

**External.** Not searched: the change applies patterns that the repository already uses.

**Blind spots that the row does not name**

- After a decision that succeeds the focus is lost for good, not only for the length of the decision.
- Another surface can take the request away while the Captain writes a reason (L-2).
- Escape can now close the dialog during a decision, so the decision must still count (L-4, P-2), and the request can be offered again (section 9).
- Considered, deferred: a visible sign that a decision runs.

## 15. Verified Against Codebase (2026-12-30, tree `552619125`)

| Claim | Line |
|---|---|
| `busy`, `submitting`, the guard before every other step, and the reset after a failure only | SP:92-93, 98, 103-112 |
| the three native `disabled` | SP:161, 179, 192 |
| a success removes the row from the panel's copy and reports it; the dialog records it in the store, which drops the row, and reads again | SP:304-310; AC:152-155; ST:2807-2828 |
| a recorded decision keeps the row out of a later answer that still lists it | ST:2965-2980 |
| the dialog's keys, and what its Tab counts as focusable: a control that is not `:disabled` | AC:56-58, 117-148, 167 |
| the dialog returns the focus to its opener, if that is still in the document | AC:101-112 |
| in a deletion React runs a function component's layout cleanups before it traverses the component's children, and detaches a host node's ref before it traverses that node's children; siblings are traversed in order. So when the whole panel is deleted (the dialog closes), the header's refresh button has lost its ref before a card's cleanup runs, and when only a card is deleted the panel's refs are attached | `ui/node_modules/react-dom/cjs/react-dom-client.development.js:14217-14420` (`recursivelyTraverseDeletionEffects`, `commitDeletionEffectsOnFiber`: cases 5, then 0, 11, 14 and 15), React 19.2.4 (read by the reviewer of round 1 and again by the orchestrator) |
| the capability card's hand-over and its target | RC:87-90; `CapabilityRequestPanel.tsx:35, 48` |
| at the end of a commit's mutation phase, React focuses the element that had the focus before it, if another has it now and the first is still in the document; the layout effects come after | `ui/node_modules/react-dom/cjs/react-dom-client.development.js:17981-18068`, React 19.2.4 (the Architect; and the orchestrator, by a focus trace of L-3 with row 10 applied) |
| the shared button's marks, and its reset of the font | BT:50, 31 |
| a skill request's required fields | ST:71-80 |
| the global key handler ignores a focused input or textarea, and a space on a button | `App.tsx:55-64` |
| `user-event` gives the page for a disabled focused control | `@testing-library/user-event`, `dist/esm/utils/focus/getActiveElement.js:8-10` |
| tests are type-checked with `strict`; `ui/e2e` is not | `ui/tsconfig.json:14, 21` |

**The row's premises.** F452 holds, at the same lines. Its reach is wider than it says (section 14).

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no other mount of the card | `<RequestCard`, `<SkillRequestPanel`, `<ApprovalsCenterPanel` over `ui/src` | production: SP:336, AC:215, `App.tsx:164`; the rest are tests |
| no other user of the panel | `SkillRequestPanel` over `ui/src` | 11 files: 7 production (SP, AC, `BridgePanel`, `BridgeFaults` and `CapabilityRequestPanel` for the glyph, comments in `ClinicalPanel` and ST) and 4 tests |
| 8 unit files mount or name the dialog | `approvals-center-panel`, `<ApprovalsCenterPanel` over `*.test.tsx` of `ui/src` | the 8 files of section 5 |
| no unit test pins a control of this card while it decides | `toBeDisabled`, `toBeEnabled`, `disabled`, `aria-disabled`, `aria-busy`, `readOnly`, `decision reason` over the suites of Run B, `BridgeFaults*`, `BridgeShell*` and `approvalPolling*` | none on this card; the hits are the capability card's, the fault controls' and answers' `state: 'disabled'` |
| only four mounted suites hold a skill request | `skill_label` over `ui/src` | those four, `approvalPolling.bf933` (the store only), SP, ST and `types.ts` |
| no browser spec can draw the card | `skill_label` over `ui/e2e`; `skill-requests` over the same | 0 files; 23 files, classified in section 5 |
| one test reads SP as text | `?raw` over `ui/src` | the glob of `singleEntry.guard.ad1308.test.ts:11`; no single import names SP |
| the two new rows are not filed on #2034 | `skill request`, `SkillRequest`, `skill card`, `opener`, `approvals dialog`, `approval row` over its comments | only F452 names the card; no row names the second offer or the lost opener |
| the new names are free | `BF-1171`, `bf1171` over this tree; `git log --all --grep=BF-1171` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines, the mutation killers, the 26 runs of `SkillRequestPanel.test` and every browser column are by reading.

## Build notes

Built on 2026-12-30 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f185` on the branch `fix/bf-1171-the-skill-request-card-keeps-the-focus-while-it-decides-20261230`, cut from `e3e552d15` (the main lane's pull request #2334, the commit before the merge of the HXI batch 4 as #2335; its `ui` tree is `1ba740c2ceb8b174fe985cf40bd082e1acfab892`, which the batch 4's camera changes then moved to `29f217f4bc80997c77468ac7a3a8cb166fc94bae`), and merged, with the other items of batch 5 (BF-1171, BF-1172 and BF-1173), into the batch branch `fix/bf-1171-bf-1172-bf-1173-the-hxi-batch-5-20261230`, cut from `origin/main` `d17bfdd29b7cd4e2bd30196a2dd7b3228d4e9a19` (the merge of the HXI batch 4 as #2335, merged 2026-12-30 13:34:19Z; its `ui` tree is `29f217f4bc80997c77468ac7a3a8cb166fc94bae`) by three merge commits (`a80f7a3d7` for BF-1171, `6e266d360` for BF-1172 and `630513522` for BF-1173; the batch's `ui` tree is `a7156692f76f727d90be434b75484062dc2e5a63`, which differs from `29f217f4bc80` only by the seven `ui/` paths of the three items). One change for #2034 (F452): **BF-1171**: the skill request card keeps the focus while it decides, and hands it on when it leaves. UI and documents only; no new AD number. The number BF-1171 was claimed on #2173 (`8217335047`, with BF-1172 and BF-1173) and the main lane confirmed it as the HXI lane's (`8217440982`); the orchestrator enumerated the BF numbers again on 2026-12-30 at 15:53Z (`enum_bf_numbers.py --floor 1150`; the record is `bf-enum-b5-1559z.txt` in the lane's files): the highest number in use is BF-1175, and BF-1171 to BF-1173 stand in this batch's own commits and contracts, in no issue title and in no row of the roadmap's Bug Tracker. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1171-the-skill-request-card-keeps-the-focus-while-it-decides-and-hands-it-on-when-it-leaves.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-30 and revised three times: revision 1 (the orchestrator) after contract review round 1 (six findings, R1 to R6: the result table's tree predicates, the surviving-panel condition of the hand-over, the Chromium qualification, the screen-reader sentence, the conditions of F453's restatement, and the premise assertions of L-2 and L-3), revision 1b after round 2, a delta review (two P4 text findings: two restatements that still lacked the hand-over's conditions, and "detached" where React clears the refresh button's ref while the node stays connected; the orchestrator also made TA-1's header cite the file by the name its title gives it), and revision 1c after the mutation campaign (its first run left row 10 alive, see the campaign: the case L-5 was added and no code block changed). It was committed before the code, as `a98dfed29` (revision 1b) and `a51ee2cc4` (revision 1c). The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1171: the skill request card keeps the focus while it decides, and hands it on when it leaves.** In the Approvals dialog the skill request card's reason field and both its buttons were natively disabled while a decision ran. In the measured Chromium a focused control that becomes natively disabled gives its focus to the page, where the dialog hears neither Escape nor Tab; and after a decision that succeeded the card left, and nothing handed the focus on. Now, while this card's decision runs, nothing on the card is natively disabled: the reason is `readOnly`, Approve and Deny carry `aria-disabled` and `aria-busy` (the attributes of the shared pending button), and the card's existing guard `submitting` refuses a press, so the presses that reach the POST are the same set as before. A card that leaves while its panel stays, with the focus inside it, hands the focus to the panel's "Refresh skill requests" button (a layout-effect cleanup in the card reads a `refreshButton` ref that the panel owns and passes down): after a decision that succeeded and after a read that no longer lists the request. When the whole dialog closes, the panel's ref is cleared before the card's cleanup runs, so it moves nothing and the dialog's own return of the focus to its opener applies as before; the next request is not the target, because a second Enter would decide it. Limits, as the contract states them: nothing on the card shows that a decision runs (as before); on the desktop, until BF-1172, a letter pressed without Ctrl, Alt or Meta while a button holds the focus opens a closed command line behind the dialog (F453); the card knows only its own decision, so if the dialog is closed and opened again while one runs, the request is offered again (section 9); in jsdom a disabled control keeps the focus, so L-4 is red on the base by `user-event`'s rule and not a browser's; what keeps a focus that is outside the leaving card is the guard `root.current?.contains(document.activeElement)` (see the campaign); and the page of the contract's section 12 measures only Chromium.
- **The files.** Production (1): `ui/src/components/skill/SkillRequestPanel.tsx` (28 changed lines: +19 and -9). Tests: 1 new file, `ui/src/__tests__/SkillRequestPanel.focus.bf1171.test.tsx` (TA, 253 lines, 8 runs); no existing test changes and none is retired. Two paths in all, 272 insertions and 9 deletions (the commit `a03d49a55`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **Commits.** The contract `a98dfed29` and `a51ee2cc4`; commit 1, the code, `a03d49a55` (the two `ui/` paths).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied SP-1 to SP-10 and TA-1 for revision 1b and, after revision 1c, updated TA by hash (the production blocks are unchanged). The orchestrator compared the hashes itself: `SkillRequestPanel.tsx` `C60AF8C0577EFDADCA74FD380AB5DB1E06A4ECA7CE3A9CCA556DB1EC0623A868` and TA `2522D6352D5AA459CF3C4382AF085596E3082B3ADC20DCEA7CF371093936E554`, and the commit is that tree. The block checker read revision 1c CLEAN (10 production blocks, 1 test block, 1 tracker block, 11 SEARCH/REPLACE pairs, 12 mutation rows).
- **Not changed,** as the contract's section 8 lists: the vessel, the queue and the store; the card's texts, layout and colours, and when each control is shown; the capability card (BF-1157, BF-1173) and the dialog's own handling of Escape and Tab; the shared `Button`; and the files of BF-1172 and BF-1173.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA; **B** = seven neighbouring files (`SkillRequestPanel.test`, `ApprovalPanels.bf710`, `App.bf710`, `ApprovalReconciliation.bf723`, `ApprovalsInBridge`, `ApprovalsKeyboard.bf724` and `singleEntry.guard.ad1308`). **The base** is the tree of `e3e552d15` (a detached scratch tree, with the candidate's TA added as an untracked file; removed afterwards). The clock times of the table are the stamps of the guarded wrappers' ledgers (`tsc-guarded.csv` and `vitest-guarded.csv`), each written when its run ended, and the seconds and the tree's peaks are the ledgers' columns; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (`act-recount-b5.txt`; the runs' own files are in `capped-b5`, all in the lane's files).

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (2026-12-30 13:13:51Z, and again after revision 1c at 13:44:46Z) | exit 0 both times (24.9 s, peak 1,254 MB; 24.5 s, peak 1,524 MB) |
| Green on the candidate, with the final TA (13:45:11Z) | **A 8 passed**, 0 `stderr` headers (10.8 s, peak 424 MB) |
| The red table (the final TA over the base's code, 13:45:36Z) | **A: 8 run, 5 failed and 3 passed**: D-1 twice, L-1, L-2 and L-4 fail; D-2, L-3 and L-5 pass as controls; exit 1 (8.8 s, peak 431 MB), as the contract says |
| B on the candidate (13:15:03Z) | **118 passed** (7 files; 27.9 s, peak 506 MB), 0 `not wrapped in act` lines |
| B on the base (13:17:01Z) | **118 passed** (7 files; 27.5 s, peak 521 MB), each file's passed, failed and skipped counts equal the candidate's, 0 act lines |

### Campaign of record

The mutation campaign is the 12 rows of the contract's section 6 over a baseline of 34 runs (TA 8 and `SkillRequestPanel.test` 26; every row runs both files). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the work tree whose files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change in the panel that the cases its cell names are to kill. **The first run (2026-12-30, 13:18Z to 13:21Z, on the first TA of 7 runs and a baseline of 33) killed 11 of the 12 rows by the cases named: row 10, which removes the guard of the hand-over (`root.current?.contains(document.activeElement)`), survived every case.** A focus trace showed why: the unguarded cleanup does move the focus to "Refresh skill requests" while another card's field has it, and React 19.2.4 then gives it back at the end of the commit's mutation phase, because that field is still in the document (`react-dom-client.development.js:17981-18068`); only when nothing has the focus (the body) can React not give it back, so only a case with the focus on the body can tell the guard from its absence. The Architect (Opus 5.6) drafted that case, L-5 ("a card that leaves while no control has the focus takes none"), which passes on the base and fails with row 10; L-3 stays as a control and also fails with row 3. **The second run (13:46Z to 13:50Z, on the final TA, a baseline of 34): the baseline passed 34 of 34, every one of the 12 rows failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 418 to 442 MB).** The record is `campaign-bf1171-r2.json` in the lane's files (the first run's is `campaign-bf1171.json`); the base tree is `e3e552d15` and the sha256 of the panel is the one above.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE (TA 8 runs and SkillRequestPanel.test 26 runs) | none (baseline) | none | 34 passed (34) | none |
| 1 | `ui/src/components/skill/SkillRequestPanel.tsx` | D-1 | 2 failed, 32 passed (34) | **D-1** |
| 2 | `ui/src/components/skill/SkillRequestPanel.tsx` | D-1 | 2 failed, 32 passed (34) | **D-1** |
| 3 | `ui/src/components/skill/SkillRequestPanel.tsx` | D-1 ['Deny'], D-2 | 3 failed, 31 passed (34) | **D-1**, **D-2**, L-3 |
| 4 | `ui/src/components/skill/SkillRequestPanel.tsx` | D-1, L-4 | 3 failed, 31 passed (34) | **D-1**, **L-4** |
| 5 | `ui/src/components/skill/SkillRequestPanel.tsx` | D-1 | 2 failed, 32 passed (34) | **D-1** |
| 6 | `ui/src/components/skill/SkillRequestPanel.tsx` | D-1 | 2 failed, 32 passed (34) | **D-1** |
| 7 | `ui/src/components/skill/SkillRequestPanel.tsx` | D-1 | 2 failed, 32 passed (34) | **D-1** |
| 8 | `ui/src/components/skill/SkillRequestPanel.tsx` | D-1 | 2 failed, 32 passed (34) | **D-1** |
| 9 | `ui/src/components/skill/SkillRequestPanel.tsx` | L-1, L-2 | 2 failed, 32 passed (34) | **L-1**, **L-2** |
| 10 | `ui/src/components/skill/SkillRequestPanel.tsx` | L-5 | 1 failed, 33 passed (34) | **L-5** |
| 11 | `ui/src/components/skill/SkillRequestPanel.tsx` | L-1, L-2 | 2 failed, 32 passed (34) | **L-1**, **L-2** |
| 12 | `ui/src/components/skill/SkillRequestPanel.tsx` | L-1, L-2 | 2 failed, 32 passed (34) | **L-1**, **L-2** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1171-bf-1172-bf-1173-the-hxi-batch-5-20261230` at `63051352270732cdb5247bd69beee26e85aba071` (its `ui` subtree `a7156692f76f727d90be434b75484062dc2e5a63`; against `origin/main` `d17bfdd29`, whose `ui` subtree is `29f217f4bc80997c77468ac7a3a8cb166fc94bae`, seven `ui/` paths differ). `npx tsc -b` there: exit 0 (19.4 s, peak 1,442 MB; the ledger `tsc-guarded.csv`, 16:34:14Z). The whole suite ran in three shards of one worker each through the orchestrator's runner, each after a read of the main lane's coordination issue: shard 1 at 15:13:59Z (the commit charge read at its start: 55.4%); shard 2 did not start after it, because the main lane had posted a pre-start note for its own gate, which went first, and shards 2 and 3 ran at 16:19:01Z and 16:26:50Z, after that gate's END note (commit charges 58.2% and 58%): **621 files, 7,642 passed and 1 skipped** (shard 1: 207 files and 2,392 passed, 459.8 s, peak 1,391 MB; shard 2: 207 files and 2,773 passed, 460.1 s, peak 1,251 MB; shard 3: 207 files and 2,477 passed and 1 skipped, 407.9 s, peak 1,479 MB). The base is that `ui` subtree `29f217f4bc80`, on which the whole-suite run of the previous batch measured **618 files, 7,615 passed and 1 skipped**; this batch adds 3 files and 27 runs (BF-1171 8 runs in its new file, BF-1172 8 and BF-1173 11; the four new browser tests are Playwright's and are not in this suite), and 618 + 3 and 7,615 + 27 are the measured 621 and 7,642. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page (the probe in Chromium 148.0.7778.96, 2026-12-30; port 5267; the project `w1440`, the full App at 1440 x 900; every request answered by the probe's own stubs, and the decision held or answered by the row; the lab's source made equal to each tree's by file count and SHA-1, and the lab's `e2e/_helpers.ts` the lab's own guarded copy, sha256 `54D890846A44ACD34FA82D40656D9E4153009B3F6563B5FF3F46CA65B9F00E28`, which differs from the tree's `51528F3524EE434DF1CF70911FD55B9308B3C2809F4DBCCA2C90565F77411EA7` by one `try`/`catch` around `Object.keys(localStorage)` in the isolation's init script).** The probe was written by a `general-purpose` agent on `claude-sonnet-5.5` from the contract's section 12 and the browser spec `bf1064-pending-focus.spec.ts`, and nothing was run by it; the orchestrator type-checked it (`npx tsc --noEmit -p tsconfig.bf1171-e2e.json`, a lab file; the first run, 14:15:44Z, showed two messages at `expect(actual, ...)` with a generic `T`, which the writer repaired with `expect<unknown>` and `expect.soft<unknown>`; the second run, 14:20:40Z, exit 0 with no message). The run went through the orchestrator's runner on the base first (a scratch tree at `e3e552d15`, 14:21:11Z to 14:21:34Z by the stamps of the run's files; 3 passed in 21.3 s by Playwright's own line) and then on the candidate (14:25:04Z to 14:25:19Z; 3 passed in 13.7 s): **all three rows passed on both trees, with no failed premise and no failed verdict, and no request was denied or escaped and the page raised no error.**

| Row | On the base | On the candidate |
|---|---|---|
| P-1 (Enter on a focused Approve, the decision held, then the success) | the focus during the hold is `BODY`; Escape does not close the dialog (the dialog was still open 2 s later); after the release the focus is `BODY`, and `BODY` again 250 ms later | the hold samples are `Approve`, `Approve`, with `aria-disabled` and `aria-busy` on Approve and Deny and the reason read-only (none natively disabled); after the release the card is gone and the focus is "Refresh skill requests" (and the same 250 ms later); Escape closes the dialog at once |
| P-2 (`ok` typed in the reason, the decision started by a dispatched click on Approve, which moves no focus) | the hold samples are `BODY`; Escape does not close the dialog; where Tab goes is recorded and not judged (it goes to "Pin Bridge", a button outside the dialog) | the hold samples are "decision reason", "decision reason" and the value is still `ok`; Tab goes Approve, Deny, Close Approvals; Escape closes the dialog and the Bridge's approval row has the focus; one decision was sent, with the reason `ok` |
| P-3 (`not now` typed, Enter on a focused Deny, the decision held, then a 503) | the hold samples are `BODY`; the alert says the decision failed (503) and the focus is `BODY`; Escape does not close the dialog | the hold samples are `Deny`, `Deny`; the same alert; the focus stays on Deny, no mark is left on the buttons and the reason is still `not now`; Escape closes the dialog and the focus is the Bridge's approval row |

Only Chromium was measured. The evidence is in the lane's files (`chromium-bf1171`, the labels `bf1171-r1-base` and `bf1171-r1-cand`).

### Review

- **Contract:** round 1 NOT READY (six findings; repaired), round 2 (a delta review by the same reviewer) NOT READY (two P4 text findings; repaired); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run.
- **Code, round 1** (a read-only `Diff Reviewer` on `gpt-6.1-sol`; nothing was run): **READY, no finding, `Size findings` 0.**
- **The page probe** (lab files outside the repository, not committed) was not given a review of its own: the orchestrator type-checked it as above and read each row's record against the contract's result table; the staged diff of the code review did not include it.
- **Follow-ups** (by reading, to be filed on #2034 after the merge, after a search for duplicates): the two rows of the contract's section 9: while a skill decision runs, closing and opening the Approvals dialog offers the request again (P4, ordinary reach, pre-existing: `busy` and `submitting` belong to the mounted card, and the vessel refuses a request that is already decided with a 400); and the Approvals dialog gives the focus to the page when the row that opened it is gone (P4, ordinary reach, pre-existing: it returns the focus to its opener only if that element is still in the document, and the Bridge's row leaves with its request).
