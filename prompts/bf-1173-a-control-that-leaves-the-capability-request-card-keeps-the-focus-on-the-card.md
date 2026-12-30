# BF-1173 -- a control that leaves the capability request card keeps the focus on the card

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Revised by:** the HXI orchestrator, 2026-12-30, after round 1 of the contract review (seven findings and one scheduled-only, all text: the census row for validator-only tests, the count of the specs that hold `false` only, BF-1171's run count in the batch total, the keyboard statements and their conditions, the producers of the waiting state, the lifecycle of a whole-card unmount, the payload that can leave on its own, and the statuses that clear retained rows) and after round 2, a review of that repair (three P4 text findings: the order of the cleanups when a whole card unmounts, which my repair had reversed; a false exclusivity claim about the payload; and one cell of the table that still called the producers "the three ways"), and after round 1 of the code review (two findings: a P3 on ES, whose case E9 asserted the focus after Tab and did not record it, and a P4 on section 5, whose census described two tests that read the waiting state after failed reads as having an enabled Retry fulfilment)

**Status:** revision 1c, after code review round 1
**Issue:** #2034 (F454). It stays open.
**Depends on:** nothing. BF-1171 and BF-1172 may merge before or after it: no code file is shared.
**Tests:** 11 new runs in 1 new file; the browser spec goes from 13 to 17 tests. No existing test changes and none is retired.
**Tree of every anchor:** `f09e0d1d6bc313d194e5d70fecb30a3e4fff215c`, `HEAD:ui` = `29f217f4bc80997c77468ac7a3a8cb166fc94bae`. Line numbers are those of this tree; they move in the built files.

## 0. Scope

When a capability request is approved and waits for its fulfilment, its card stays and some of its controls leave. If one of them had the focus, the focus now stays on the card. UI only.

**Short names:** **RC** `ui/src/components/capability/CapabilityRequestCard.tsx`; **AC** `ui/src/components/approvals/ApprovalsCenterPanel.tsx`; **ST** `ui/src/store/useStore.ts`; **CA** `ui/src/store/capabilityApprovals.ts`; **AW** `ui/src/components/capability/__tests__/ApprovalWave.test.tsx`; **CP** `ui/src/__tests__/CapabilityRequestPanel.test.tsx`; **IC** `ui/src/components/profile/__tests__/InlineCapabilityApproval.test.tsx`; **TA** `ui/src/components/capability/__tests__/CapabilityRequestCard.leaving.bf1173.test.tsx` (new); **ES** `ui/e2e/bf1064-pending-focus.spec.ts`; **FR** `ui/e2e/capability-fulfilment-retry.spec.ts` (not changed).

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| RC-1 to RC-6, TA-1, ES-1, ES-2 | 11 | 9 fail, 2 pass | 1 to 10 | 619 files, 7,626 passed |

## 1. Problem

**What on the card can have the focus, and when it leaves while the card stays.** The card has seven such elements (RC:120, 140, 156, 162, 183, 194, 203).

| Element | Shown while | Who ends that | Today |
|---|---|---|---|
| the reason, Deny | `!can_retry_fulfilment` (RC:156, 203) | a queue observation or an accepted approval receipt, as described below | **the focus goes to the page** |
| the standing choice | the request is pending, of kind `action` or `continue`, and neither a repair nor an agent-work call (RC:159; CA:127-130) | the same, for a `continue` request | **the same** |
| the lifetime | the same, and the choice is made (RC:181) | the same; or the Captain's own press on the choice, and then the focus is on the choice | **the same** |
| Approve | always; it becomes Retry fulfilment (RC:194) | nobody | the same element keeps the focus |
| the payload | it can be shown as text (RC:139) | nobody, but for one narrow case (Limits): the vessel's one change of a stored payload adds a flag to a pending build (`src/probos/capability_request.py:1118-1155`) | stays, but for that case |
| the status region | the request is gone (RC:120) | a read that lists the request again | see Limits |

An ordinary `action` never waits for its fulfilment (CA:279-283), so its card goes as a whole. `known`, the settings read and the standing policy remove none of these. They only mark or disable them (BF-1157).

**The ways to the waiting state,** all with the card in place. The card's request becomes approved and waiting whenever a read of the queue lists it so. The queue is read by the vessel's event (ST:3426-3427; `ui/src/store/approvalPolling.ts:46-54`), by the next poll, by Refresh, and by a decision's own reads: its first read before the POST, and the read after a transport failure, an answer that is not OK, or an answer that does not parse (ST:2855, 2874, 2878, 2886). An accepted receipt of the Captain's own approval that waits is the other producer (CA:393-400). Three examples:

1. Another surface approves. The vessel's event makes this page read the queue at once, else the next poll does.
2. The Captain presses Approve or Deny on a request that was approved elsewhere. The decision's own first read brings the approval, and the card says that the request changed (ST:2855, 2865).
3. The Captain's own approval waits, and the focus was moved to a leaving control while the decision ran (CA:393-400).

**Why nothing catches it.** RC:81-86 acts only when the request is gone. RC:88-90 calls the host's `onRetired` only when the card unmounts. The hosts then focus the refresh button (`CapabilityRequestPanel.tsx:48`) or the region (`ServiceRecord.tsx:297`); the chat's inline card passes none (`InlineCapabilityApproval.tsx:44`).

**Harm.** In the Approvals dialog, Escape and Tab pressed on the page do not reach the dialog, which handles both on itself (AC:114-148, 167).

**Reach.** Ordinary, narrow.

## 2. Solution

### Rules

1. **When the card changes to the waiting state and one of the four leaving controls had the focus,** the line "Approved - awaiting fulfilment" takes the focus. It is the same line for each of the four.
2. **If the focus was anywhere else,** nothing moves. On Approve it stays on the same button, now Retry fulfilment.
3. **It happens once,** in the update that removes the control. Later reads do not take the focus back.
4. **When the request then leaves,** the existing rules apply from the line: the card's status region, or the host's `onRetired`.

**Why the line and not Retry fulfilment.** The Captain was typing a reason or pressing Deny. On the button, the next Space or Enter would send a retry of the approval whenever Retry fulfilment is available. The line has no approval or retry action of its own (a key pressed on it reaches only the page's own handlers: see the Limits), says what happened, and is there exactly when these controls are not. So it also does not matter whether Retry fulfilment is busy or disabled at that moment.

**How the card knows.** A ref on the reason, on the standing fieldset and on Deny returns a cleanup. React runs it before it takes the element out, so the element still has the focus there. The card's `focused` ref (RC:49) is not enough: the blur of a window that stops being the active one clears it, while the element stays the page's active element. That is the likely state when the Captain decides in another window.

**What the Captain sees.** The card looks as before. The line can show the amber keyboard ring. In the Approvals dialog, Escape still closes the dialog.

**A screen reader** finds the focus on an element with `role="status"` and the text "Approved - awaiting fulfilment". What it says was not measured.

### Limits

- In the Approvals dialog, Tab from the line goes to the dialog's first control, "Close Approvals", and Shift+Tab to its last. The dialog's own handler does that from every place that is not a tab stop (AC:143-146). In the other hosts the browser's own order applies.
- A typed reason leaves with its field, as before.
- On the desktop, a printable key pressed without Ctrl, Alt or Meta while the line has the focus opens a command line that is not active (`ui/src/App.tsx:55-64`; `ui/src/components/IntentSurface.tsx:183-190`). That is the same from every place that is not a text field, or for a Space a button. BF-1172 ends it behind a modal dialog only.
- A control that becomes natively disabled for a payload or a policy still drops its focus (BF-1157).
- If the status region of a request that is gone has the focus and a later read lists the request again, the region leaves and the focus goes to the page. That can follow a read that clears the retained rows, such as one answered with 401, 403, 404 or 410 (`ui/src/utils/resourceState.ts:43, 68-69`) or with a structured `unauthorized` availability (`:38-58`), in the chat's inline card.
- The payload can also leave while a pending card stays. A pending build whose complete escaped payload is 32,743 to 32,768 bytes long can pass the limit (CA:45, 32,768 bytes) when the vessel adds its flag, `,"requires_consensus":true` (26 bytes; `src/probos/capability_request.py:1132-1143`); the card then cannot format the payload, catches that and draws no `<pre>` (RC:72-75, 139-145), and a focus on it is lost as before. That is not repaired here.
- The inactive window is shown in jsdom by a blur event that leaves the focus in place. Playwright's pages always count as active, so no browser row shows it.

### Rejected

- **The controls stay, but inert.** The card would show a reason field and Deny for a request that is already approved.
- **The card's root as the target.** A click on any text of the card would then take the focus, and its label does not say what happened.
- **The line as a tab stop.** Every waiting card would get a stop that does nothing.
- **The `focused` ref in the condition.** See above.
- **A documented limit.** The repair is small, and the Captain's own Deny can cause it.

## 3. The change

All blocks are in RC. They are applied in order. Each SEARCH occurs once at the time it is applied.

**RC-1.** The import:

```
<<<<<<< SEARCH
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
=======
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
>>>>>>> REPLACE
```

**RC-2.** The hand-over:

```
<<<<<<< SEARCH
  // BF-1064: pending buttons keep focus inside the card while a decision or read is in flight.
=======
  // BF-1173 (#2034 F454): a request that is approved and waits for its fulfilment keeps its card, but the reason, the standing
  // choice and Deny leave it. React runs a ref's cleanup before it takes the element out, so the cleanup can still see that the
  // focus is there. `focused` cannot tell: the blur of a window that stops being the active one clears it. The line that says
  // what the request waits for then takes the focus. Retry fulfilment does not: while it is available, the next Space or Enter
  // would send a decision.
  const waitingLine = useRef<HTMLDivElement | null>(null);
  const focusLeft = useRef(false);
  const watchFocus = useCallback((control: HTMLElement | null) => () => {
    if (control?.contains(document.activeElement)) focusLeft.current = true;
  }, []);
  useLayoutEffect(() => {
    if (focusLeft.current) waitingLine.current?.focus();
    focusLeft.current = false;
  });
  // BF-1064: pending buttons keep focus inside the card while a decision or read is in flight.
>>>>>>> REPLACE
```

**RC-3.** The line:

```
<<<<<<< SEARCH
      {expected.can_retry_fulfilment && <div role="status" style={{ color: AMBER, marginBottom: 7 }}>Approved - awaiting fulfilment</div>}
=======
      {expected.can_retry_fulfilment && <div ref={waitingLine} role="status" tabIndex={-1} data-hxi-focus=""
        style={{ color: AMBER, marginBottom: 7 }}>Approved - awaiting fulfilment</div>}
>>>>>>> REPLACE
```

**RC-4.** The reason:

```
<<<<<<< SEARCH
      {!expected.can_retry_fulfilment && <input type="text" value={reason} readOnly={decisionRunning} data-hxi-focus=""
=======
      {!expected.can_retry_fulfilment && <input ref={watchFocus} type="text" value={reason} readOnly={decisionRunning} data-hxi-focus=""
>>>>>>> REPLACE
```

**RC-5.** The standing choice and its lifetime:

```
<<<<<<< SEARCH
      {eligible && <fieldset style={{ border: '1px solid #66668055', padding: 8, margin: '4px 0 8px' }}>
=======
      {eligible && <fieldset ref={watchFocus} style={{ border: '1px solid #66668055', padding: 8, margin: '4px 0 8px' }}>
>>>>>>> REPLACE
```

**RC-6.** Deny:

```
<<<<<<< SEARCH
        {!expected.can_retry_fulfilment && <Button type="button" data-hxi-focus="" aria-label={name('Deny')}
=======
        {!expected.can_retry_fulfilment && <Button ref={watchFocus} type="button" data-hxi-focus="" aria-label={name('Deny')}
>>>>>>> REPLACE
```

When the request goes while the card stays (it shows its status region), the ref cleanups of the removed controls run and the new effect finds no line, so it only clears the flag. When the whole card unmounts, the card's own layout cleanup (RC:88-90, unchanged) runs first and the ref cleanups of its children after it; the new effect does not run again.

## 4. Tests

Unlike BF-1157's rows, jsdom shows this defect: an element that is taken out gives its focus to the page there too.

**TA-1.** New file `ui/src/components/capability/__tests__/CapabilityRequestCard.leaving.bf1173.test.tsx`:

```tsx
/** BF-1173 (#2034 F454): when a request is approved and waits for its fulfilment, the reason, the standing choice, its lifetime
 * and Deny leave the card. If one of them had the focus, the card's waiting line takes it. The Approvals dialog, the card and
 * the store are real. `fetch` answers the two queues and holds a decision until the case answers it; a request for anything
 * else fails the case. The browser rows are E8 and E9 of `ui/e2e/bf1064-pending-focus.spec.ts`. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { CapabilityApprovalView } from '../../../store/types';
import { useSettingsStore } from '../../../store/useSettingsStore';
import { useStore } from '../../../store/useStore';
import { ApprovalsCenterPanel } from '../../approvals/ApprovalsCenterPanel';

const ID = '5f0d3a52-6c1e-4b7a-9a40-2d8f6f1b7c11';
const PENDING: CapabilityApprovalView = {
  id: ID, agent_id: 'agent-a', kind: 'continue', target: 'Finish the survey', rationale: 'The step limit was reached', created_at: 10,
  work_item_id: 'work-1', status: 'pending', decided_at: null, decided_by: '', decision_reason: '', can_retry_fulfilment: false,
  payload: { tool_id: 'dm_agentic', action: 'continue', params: {}, scope_key: '', session_id: null, thread_id: 'thread-a' },
};
const APPROVED: CapabilityApprovalView = {
  ...PENDING, status: 'approved', decided_at: 20, decided_by: 'captain', can_retry_fulfilment: true,
};

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

/** What the capability queue lists, how often it was read, and the decisions that were sent. */
let rows: CapabilityApprovalView[] = [];
let reads = 0;
let posts: unknown[] = [];
let unexpected: string[] = [];
/** The answer that a decision waits for. */
let decision: Promise<Response>;
let answer: (response: Response) => void = () => {};

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key === 'GET /api/capability-requests/actionable') {
    reads += 1;
    return json({ view: 'actionable', requests: rows });
  }
  if (key === 'GET /api/skill-requests?status=pending') return json({ requests: [] });
  if (key === `POST /api/capability-requests/${ID}/decide`) {
    posts.push(JSON.parse(String(init?.body)));
    return decision;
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

/** A queue read that is not a decision's, as a poll or an event starts one. */
async function read(listed: CapabilityApprovalView[]): Promise<void> {
  rows = listed;
  await act(async () => { await useStore.getState().refreshPendingApprovals({ queues: ['capability'] }); });
}

const button = (name: string): HTMLElement => screen.getByRole('button', { name });
const reason = (): HTMLElement => screen.getByRole('textbox', { name: 'decision reason' });
const waitingLine = (): HTMLElement => screen.getByText('Approved - awaiting fulfilment');

function focusOn(control: HTMLElement): void {
  act(() => { control.focus(); });
  expect(control, 'premise: the control has the focus').toHaveFocus();
}

/** The dialog, opened from a button that has the focus, over one pending request. */
async function openDialog(): Promise<HTMLElement> {
  render(<><button type="button">Opener</button><ApprovalsCenterPanel /></>);
  const opener = button('Opener');
  focusOn(opener);
  act(() => { useStore.setState({ approvalsCenterOpen: true }); });
  await settle();
  expect(button('Approve'), 'premise: the pending request is shown').toBeEnabled();
  return opener;
}

beforeEach(() => {
  rows = [PENDING];
  reads = 0;
  posts = [];
  unexpected = [];
  decision = new Promise<Response>((resolve) => { answer = resolve; });
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState({ loaded: true, loading: false, snapshot: {
    config: { approval_inbox: {
      standing_rules_enabled: true, standing_rule_max_ttl_hours: 12, standing_rule_default_ttl_hours: 24,
    } },
    secret_present: {}, sections: [], domain_counts: {}, domain_order: [], section_count: 0, config_path: '', uptime_seconds: 0, csrf_token: '',
  } });
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(async () => {
  cleanup();
  answer(json({ detail: 'down' }, 503)); // also after a failed assertion: no decision stays open
  await settle();
  useStore.getState().cancelPendingApprovals();
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  expect(unexpected).toEqual([]);
});

describe('BF-1173: a control that leaves the request card and the focus', () => {
  it.each([
    { name: 'the reason', find: () => screen.queryByRole('textbox', { name: 'decision reason' }) },
    { name: 'the standing choice', find: () => screen.queryByRole('checkbox', { name: 'Grant standing approval' }) },
    { name: 'the lifetime', find: () => screen.queryByRole('spinbutton', { name: 'Standing lifetime in hours' }) },
    { name: 'Deny', find: () => screen.queryByRole('button', { name: 'Deny' }) },
  ])('L-1 [$name] another surface approves: the waiting line takes the focus, and Escape closes the dialog', async ({ find }) => {
    const user = userEvent.setup();
    const opener = await openDialog();
    fireEvent.click(screen.getByRole('checkbox', { name: 'Grant standing approval' })); // shows the lifetime
    focusOn(find()!);
    await read([APPROVED]);

    expect(find(), 'premise: the control has left').toBeNull();
    expect(button('Retry fulfilment'), 'premise: the card has stayed').toBeInTheDocument();
    expect(waitingLine()).toHaveFocus();
    await user.keyboard('{Escape}');
    await settle();
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(opener).toHaveFocus();
    expect(posts).toEqual([]);
  });

  it('L-2 a press of Deny that finds the request approved puts the focus on the line, and further keys send nothing', async () => {
    const user = userEvent.setup();
    await openDialog();
    await user.type(reason(), 'not now');
    focusOn(button('Deny'));
    rows = [APPROVED];
    await user.keyboard('{Enter}');
    await settle();

    expect(screen.getByRole('alert')).toHaveTextContent('Capability request changed');
    expect(waitingLine()).toHaveFocus();
    const before = reads;
    await user.keyboard('{Enter}');
    await user.keyboard('[Space]');
    await settle();
    expect(reads).toBe(before);
    expect(posts).toEqual([]);
  });

  it('L-3 the own approval waits while the focus is in the reason: the line takes the focus', async () => {
    const user = userEvent.setup();
    await openDialog();
    await user.type(reason(), 'ok');
    fireEvent.click(button('Approve')); // starts the decision and leaves the focus in the reason
    await settle();
    expect(posts, 'premise: one decision is held').toEqual([{ approve: true, reason: 'ok' }]);
    expect(reason(), 'premise: the reason has the focus').toHaveFocus();
    rows = [APPROVED];
    answer(json({ request: APPROVED, fulfilled: false }));
    await settle();

    expect(screen.getByText('Approval recorded; awaiting fulfilment.')).toBeInTheDocument();
    expect(waitingLine()).toHaveFocus();
    expect(posts).toHaveLength(1);
  });

  it('L-4 the same holds after the window has stopped being the active one', async () => {
    await openDialog();
    focusOn(reason());
    fireEvent.blur(reason()); // the event alone: the element stays the active element of the page
    expect(reason(), 'premise: the reason is still the active element').toHaveFocus();
    await read([APPROVED]);
    expect(waitingLine()).toHaveFocus();
  });

  it('L-5 when the request then leaves, the refresh button takes the focus from the line', async () => {
    await openDialog();
    focusOn(button('Deny'));
    await read([APPROVED]);
    expect(waitingLine()).toHaveFocus();
    await read([]);
    expect(screen.queryByTestId('capability-request-card')).toBeNull();
    expect(button('Refresh capability requests')).toHaveFocus();
  });

  it('O-1 the line takes the focus once: a later read leaves the focus where the Captain put it', async () => {
    await openDialog();
    focusOn(reason());
    await read([APPROVED]);
    expect(waitingLine()).toHaveFocus();
    focusOn(button('Retry fulfilment'));
    await read([APPROVED]);
    expect(button('Retry fulfilment')).toHaveFocus();
  });

  it.each([{ name: 'Approve' }, { name: 'Refresh capability requests' }])(
    'N-1 [$name] a focus on a control that stays is not moved', async ({ name }) => {
      await openDialog();
      const control = button(name);
      focusOn(control);
      await read([APPROVED]);
      expect(waitingLine(), 'premise: the request waits').toBeInTheDocument();
      expect(control).toHaveFocus();
    },
  );
});
```

| Case | On the base |
|---|---|
| L-1 ['the reason'], ['the standing choice'], ['the lifetime'], ['Deny']; L-2; L-3; L-4; L-5; O-1 | all nine fail: the waiting line has no focus |
| N-1 ['Approve'], ['Refresh capability requests'] | both pass: controls |

**ES-1.** ES, the header:

```
<<<<<<< SEARCH
 * release leaves the held request to the teardown, which answers it.
 *
=======
 * release leaves the held request to the teardown, which answers it.
 *
 * BF-1173 (#2034 F454) adds two cases in the Approvals dialog, with a request that is approved and waits for its fulfilment. E8 samples
 * the focus after another surface's approval has removed the focused control, and then presses Escape. E9 does it after a press of Deny
 * that finds the request approved, and then presses Enter and Tab. The focus samples are soft assertions. No request is held in either.
 * Their decision rule is section 7 of
 * prompts/bf-1173-a-control-that-leaves-the-capability-request-card-keeps-the-focus-on-the-card.md.
 *
>>>>>>> REPLACE
```

**ES-2.** ES, its end:

```
<<<<<<< SEARCH
    await expect(dialog, `E7 ${label}: Escape closed the dialog`).toHaveCount(0);
  });
}
=======
    await expect(dialog, `E7 ${label}: Escape closed the dialog`).toHaveCount(0);
  });
}

// BF-1173: the continue request after it was approved and while it waits for its fulfilment, and the card's line that says so.
const approvedRequest = {
  ...continueRequest, status: 'approved', decided_at: 1_789_437_100, decided_by: 'captain', can_retry_fulfilment: true,
};
const WAITING = 'Approved - awaiting fulfilment';

// What has the focus, by its own text: neither the waiting line nor the dialog has an aria-label.
const focusedText = (page: Page): Promise<string> => page.evaluate(() => (
  document.activeElement === document.body ? 'BODY' : document.activeElement?.textContent?.trim() ?? 'none'
));

// Two samples: after a double requestAnimationFrame, and again after the pause.
async function sampleText(page: Page): Promise<string[]> {
  await sampleFocus(page);
  const first = await focusedText(page);
  await sampleFocus(page, HOLD_DWELL_MS);
  return [first, await focusedText(page)];
}

// The Approvals dialog with the pending continue request, which may carry a standing approval.
async function openContinueRequest(page: Page): Promise<{ dialog: Locator; card: Locator }> {
  queueRows = [continueRequest];
  standingOn = true;
  const dialog = await openApprovals(page);
  return { dialog, card: dialog.getByTestId('capability-request-card') };
}

for (const label of [REASON, STANDING, 'Deny']) {
  test(`E8 Bridge Approvals dialog: another surface approves while ${label} has the focus, the waiting line takes it, and Escape closes the dialog`, async ({ page, browser }, testInfo) => {
    anchor = QUEUE;
    const { dialog, card } = await openContinueRequest(page);
    const control = field(card, label);
    await expect(control, `E8 ${label}: it can be used before the approval`).toBeEnabled();
    await control.focus();
    await expect(control, `E8 ${label}: it holds focus before the approval`).toBeFocused();
    queueRows = [approvedRequest];
    await page.evaluate(async () => {
      await (window as unknown as AppWindow).__store.getState().refreshPendingApprovals({ queues: ['capability'] });
    });
    await expect(card.getByRole('button', { name: 'Retry fulfilment', exact: true }), `E8 ${label}: the card has stayed`).toBeVisible();
    await expect(control, `E8 ${label}: the control has left`).toHaveCount(0);
    const samples = await sampleText(page);
    await publish(testInfo, browser, `E8 ${label}`, { samples });
    expect.soft(samples, `FOCUS E8 ${label}: every sample is the waiting line`).toEqual([WAITING, WAITING]);
    await page.keyboard.press('Escape');
    await expect(dialog, `E8 ${label}: Escape closed the dialog`).toHaveCount(0);
    expect(decideArrivals, `DECIDE E8 ${label}: nothing was sent`).toBe(0);
  });
}

test('E9 Bridge Approvals dialog: a press of Deny finds the request approved, the waiting line takes the focus, Enter sends nothing, and Tab goes to the first control of the dialog', async ({ page, browser }, testInfo) => {
  anchor = QUEUE;
  const { card } = await openContinueRequest(page);
  await field(card, REASON).focus();
  await page.keyboard.type('not now');
  await expect(field(card, REASON), 'E9: a reason is there').toHaveValue('not now');
  const deny = field(card, 'Deny');
  await expect(deny, 'E9: Deny can be used').toBeEnabled();
  await deny.focus();
  await expect(deny, 'E9: Deny holds focus before it is pressed').toBeFocused();
  queueRows = [approvedRequest];
  await page.keyboard.press('Enter');
  await expect(card.getByRole('alert'), 'E9: the card says that the request changed').toContainText('Capability request changed');
  await expect(deny, 'E9: Deny has left').toHaveCount(0);
  const samples = await sampleText(page);
  await publish(testInfo, browser, 'E9', { samples });
  expect.soft(samples, 'FOCUS E9: every sample is the waiting line').toEqual([WAITING, WAITING]);
  await page.keyboard.press('Enter');
  await sampleFocus(page, HOLD_DWELL_MS);
  expect(decideArrivals, 'DECIDE E9: neither press sent a decision').toBe(0);
  await page.keyboard.press('Tab');
  const afterTab = await sampleFocus(page);
  await reportOnly(testInfo, 'E9 focus after Tab', afterTab);
  expect.soft(afterTab, 'FOCUS E9: Tab goes to the first control of the dialog').toBe('Close Approvals');
});
>>>>>>> REPLACE
```

E9 presses no Space: with the focus on the line it would open the command line until BF-1172 is in the tree (Limits).

| Tests of ES | Expected on the base | Expected on the candidate |
|---|---|---|
| E1 to E7 (13) | pass | pass |
| E8, three times | fail: both samples `BODY`; Escape leaves the dialog open | pass |
| E9 | fails: both waiting-line samples `BODY`. The focus after Tab is recorded there too, but its value is not judged | passes |

## 5. Enumeration

**Hosts of the card** (3): `CapabilityRequestPanel.tsx:47` (the Approvals dialog and the standalone panel), `ServiceRecord.tsx:297`, `InlineCapabilityApproval.tsx:44`. None passes or reads anything that changes.

**Unit tests that draw the waiting state:**

| Place | State | Now |
|---|---|---|
| CP:67-68, 537-540, 613-619, 733, 820; `ApprovalsInBridge.test`:175-181 | after the page's own approval, a reload or a good read: the line's text and an enabled Retry fulfilment | unchanged: the presses are `fireEvent`, which moves no focus, and neither file asserts one |
| CP:442-464, 485 | after the page's own approval with both queue reads failing: the line's text (CP:442, 485) and a Retry fulfilment that is `aria-disabled` and refuses the press (CP:446-455); CP:485 asserts no Retry control; then, after a read that succeeds, an enabled one (CP:464) | unchanged, for the reasons of the row above |
| AW:806-831 | the focus on Retry fulfilment while a read or a decision runs, and after the request has left | unchanged: that button does not leave |

AW:454-514 and 641 give an approved row to the payload and body helpers and mount no card: they are not consumers of the line.

**Unit tests that assert where the focus goes when a request leaves:** AW:263-283, 831, 849, 868; IC:212; `ServiceRecord.access.ad1312s4.test`:270, 293, 370. The effect of RC-2 finds no line there. Run B covers them.

No unit test moves a request into the waiting state while a leaving control has the focus.

**Browser specs** (38 `*.spec.ts` in `ui/e2e`, all at its top level; CI runs none). 23 name the route of the capability queue. Three draw the waiting state:

| Spec | State | Now |
|---|---|---|
| FR:140-145, 168 | after the page's own approval, and after a reload: enabled; no reason field, no Deny | unchanged; run once |
| FR:154 | after a failed read: disabled | unchanged |
| `approval-ui`:222, 382-392, 489-491 | at rest or after the own approval: Retry fulfilment is pressed | unchanged: no focus is asserted in this state |
| ES | none before E8 and E9 | ES-1, ES-2 |

## 6. Mutation table

10 rows, all in RC. Each `old` is a part of one line. It occurs once in the final file. "(none)" removes it. A case named without a bracket means every run of it. A label in brackets is as Vitest 4.1.12 prints it. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | RC | `if (focusLeft.current) waitingLine.current?.focus();` | (none) | L-1, L-2, L-3, L-4, L-5, O-1 |
| 2 | RC | `if (focusLeft.current) waitingLine.current?.focus();` | `waitingLine.current?.focus();` | N-1, O-1 |
| 3 | RC | `focusLeft.current = false;` | (none) | O-1 |
| 4 | RC | `if (control?.contains(document.activeElement)) focusLeft.current = true;` | `if (focused.current) focusLeft.current = true;` | L-4, N-1 ['Approve'] |
| 5 | RC | `if (control?.contains(document.activeElement)) focusLeft.current = true;` | `if (control === document.activeElement) focusLeft.current = true;` | L-1 ['the standing choice'], L-1 ['the lifetime'] |
| 6 | RC | `if (control?.contains(document.activeElement)) focusLeft.current = true;` | `focusLeft.current = true;` | N-1 |
| 7 | RC | `<input ref={watchFocus} type="text"` | `<input type="text"` | L-1 ['the reason'], L-3, L-4, O-1 |
| 8 | RC | `<fieldset ref={watchFocus} style=` | `<fieldset style=` | L-1 ['the standing choice'], L-1 ['the lifetime'] |
| 9 | RC | `<Button ref={watchFocus} type="button"` | `<Button type="button"` | L-1 ['Deny'], L-2, L-5 |
| 10 | RC | `ref={waitingLine} role="status" tabIndex={-1}` | `ref={waitingLine} role="status"` | L-1, L-2, L-3, L-4, L-5, O-1 |

`useCallback` has no row. Without it the cleanup would also run on every render, and by reading nothing would change: the line is never shown beside a watched control. It keeps the comment true.

The campaign runs once, on the reviewed tree. Its baseline is TA (11 runs) and `CapabilityRequestCard.fields.bf1157.test.tsx` (11 runs), and every row runs both. Record the base tree and the sha256 of RC.

## 7. Milestones

One Builder delegation, about 7 tool calls; stop and report at 20. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** Run `git diff --stat f09e0d1d6 origin/main --` over RC, AC, CA, ST, ES, FR, `Button.tsx`, the three hosts and the files of Run B. Any hunk goes to the Architect. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of RC, TA and ES as the blocks produce them.
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b`, the red table (M1), the green table (M2) and the type check of ES as section 7 of `prompts/bf-1157-the-request-cards-fields-and-buttons-keep-their-focus.md` describes it: no message that the base's ES does not show. `npx playwright test -c playwright.bf1064.config.ts --list` must name 17 tests. A message or a count that differs goes to the Architect before the Builder starts.
4. **Runs ES on the base:** ES as the blocks leave it, over the base's RC.
5. **Measures the base counts** and the `not wrapped in act` lines of each file of Run B, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B (11) | AW, CP, IC, `CapabilityRequestCard.fields.bf1157`, `CapabilityRequestCard.ad1347`, `CapabilityRequestCard.bf887`, `ApprovalReconciliation.bf723`, `ApprovalsInBridge`, `ApprovalsKeyboard.bf724`, `ApprovalPanels.bf710`, `ServiceRecord.access.ad1312s4` |

Each run is guarded: one worker, the lane's memory cap and time limit. AW starts Python and needed a 1,536 MB cap for BF-1157.

**Counts, to be measured.** For Run B I counted the lines that match `^\s*(it|test)(\.each)?[(<]`. An `.each` line counts once, so these are lower bounds, in the order of the table: 49, 30, 12, 8, 1, 4, 15, 30, 19, 7, 9. TA is expected to read 0 act lines. A rise elsewhere goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 on the base; Run A | 11 run, 9 fail, 2 pass (section 4) |
| M2 | RC-1 to RC-6, ES-1, ES-2; Runs A and B | A 11; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, ES and FR on the candidate | exit 0; section 12's counts; 10 rows killed; the browser table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

**The browser runs.** In the lab `D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui` with its `src`, ES and `e2e/_helpers.ts` equal to the tree under test by hash, through the lane's capped runner:

- ES: `npx playwright test -c playwright.bf1064.config.ts --workers=1 --max-failures=0`. Port 5225 (`PROBOS_BF1064_PORT`) must be free.
- FR, on the candidate: with the lab's own configuration that BF-1157's Build notes name (port 5266, no proxy). Expected: 2 passed.

**The browser table.** The first line that fits a test decides it.

| | Result | Then |
|---|---|---|
| 1 | a read was denied, a page error, or a premise other than the focus failed (the control cannot be used, has not left, the card has not stayed, or E9's alert is missing) | the harness is wrong. Repair it and run again |
| 2 | "it holds focus before" or "Deny holds focus before" fails | run ES on both trees with the full Chromium (`channel: 'chromium'`), if it is installed, and judge that from line 1. If it fails there too, or the full Chromium is not installed, stop: it goes to the Architect |
| 3 | on the base, E8 or E9 passes, one of their waiting-line samples is something other than `BODY`, or one of E1 to E7 fails | stop. The premise goes back to the Architect |
| 4 | on the candidate, any of the 17 fails | stop. The finding goes to the Architect. A second run does not replace it |
| 5 | FR fails on the candidate | run it on the base. The same failure there is not this change: record it and go on. If the base passes, stop: it goes to the Architect |
| 6 | as section 4 says | go on |

## 8. What does not change

- The vessel, the queue, its reads and the store.
- When each control is shown, and the card's texts, layout and colours.
- BF-1157's rules for the fields and the buttons, and BF-1064's pending buttons.
- Where the focus goes when a request or its card leaves.
- The three hosts and the dialog's own handling of Escape and Tab.
- `SkillRequestPanel.tsx` (BF-1171) and `App.tsx` (BF-1172).

## 9. Follow-ups (not here)

By reading. Search for duplicates before filing. **Closed by this change,** after the merge: F454 on #2034.

**New rows for #2034:**

- **In the Approvals dialog, Tab from a place that is not a tab stop starts at the dialog's first control** (P4, ordinary reach, pre-existing). AC:143-146 takes any such place as index -1. It is so from the status region that a decided request leaves (RC:120), and now from the waiting line. Likely repair: start from the place of the active element in the document.
- **A request that leaves while the window is not the active one drops the focus, where its card stays with a status region** (P4, ordinary reach, pre-existing). RC:81-86 asks `focused`, which the window's blur has cleared (RC:116). It concerns the chat's inline card, and a decision's receipt in the other hosts.

**For the main lane (vessel):** none.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. Section 1's table names every element of the card that can have the focus, with the condition under which it leaves.
2. The waiting line takes the focus exactly when a watched control had the focus in the update that removed it and the line is there.
3. In every other update, and on every later one, the card moves no focus that it did not move on the base.
4. When the request or the card leaves, the focus goes where it went on the base, also from the waiting line.
5. No key pressed on the waiting line sends a capability decision or a retry.
6. The presses that reach the store are the same set as on the base.
7. The new ref compiles on the input, the fieldset and `Button` under `strict`, and `Button` passes it on.
8. The enumeration names every test and browser spec that draws the waiting state, in its right state.
9. Each `old` of section 6 occurs once in RC, and each `new` compiles under `strict`.
10. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1173, claimed on #2173 (`8217335047`). The Architect found no other use in the commit messages of all refs or in this tree on 2026-12-30. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope. Give the Chromium version and the samples of E8 and E9 on both trees; E9's sample after Tab is in `report-only-E9-focus-after-Tab.txt`. Copy the output folder of each browser run before the next one starts, which clears it.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies in any order of merge and whether or not the entries of the batch before it or of the main lane are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1173 -- a control that leaves the capability request card keeps the focus on the card (<date>, #2034 F454)
- **The rule.** When a request is approved and waits for its fulfilment, its card stays, and the reason, the standing choice, its lifetime and Deny leave it. If one of them had the focus, the line "Approved - awaiting fulfilment" takes it, once. A focus anywhere else is not moved. It happens after another surface's approval, after a press of Deny that finds the request approved, and after the Captain's own approval if the focus was moved to such a control meanwhile.
- **Why the line.** On Retry fulfilment, the next Space or Enter of a Captain who was typing a reason or denying would send a retry of the approval whenever the button is available.
- **How the card knows.** A ref's cleanup, which React runs before it takes the element out. The card's own note of its focus is cleared by the blur of a window that stops being the active one.
- **What it does not do.** In the Approvals dialog, Tab from the line goes to the dialog's first control. On the desktop, a printable key pressed on the line without Ctrl, Alt or Meta opens a command line that is not active, except behind a modal dialog once BF-1172 is in. A control that becomes natively disabled for a payload or a policy still drops its focus, and so does the payload itself in the one narrow case of a build payload that the vessel's flag pushes over the display limit.
- **Rejected.** Keeping the controls as inert ones (a reason and Deny for a request that is already approved), the card's root as the target, and the line as a tab stop.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1173 (<date>), #2034 -- a control that leaves the capability request card keeps the focus on the card.**`
  - The ledger reads a status word in the first 120 characters of a heading. Neither heading holds one, by reading; the orchestrator runs the word search on both before the commit.
  - It keeps the qualifications of the DECISIONS entry, and it says that only Chromium was measured.
  - Remaining: the two new rows of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: the request card keeps the keyboard focus when an approval removes the control that had it`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1173: a control that leaves the capability request card keeps the focus on the card (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1173 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - When a request was approved and waited for its fulfilment, the reason, the standing choice, its lifetime and Deny left the card. If one of them had the focus, the focus went to the page, and in the Approvals dialog Escape no longer closed the dialog.
  - Now the line "Approved - awaiting fulfilment" takes the focus, so Escape closes the dialog. Enter and Space on the line send no decision and no retry.
  - What it does not change: a typed reason still leaves with its field. In the dialog, Tab from the line goes to "Close Approvals". On the desktop, a printable key pressed on the line without Ctrl, Alt or Meta opens a command line that is not active, except behind a modal dialog once BF-1172 is in.
  - The measurement: the Chromium version, and the samples of E8 and E9 on the base and on the candidate. No other browser was measured.
- `npx tsc -b`, and the whole UI suite on the candidate: **619** files, **7,626** passed, 1 skipped on this tree. If the measured base differs from 618 files and 7,615 passed, add 1 file and 11 passed to it. With BF-1171 (1 file, 8 runs) and BF-1172 (1 file, 8 runs) also in the tree, that is 621 files and 7,642 passed.

**The Captain:** no live check is asked for. It would need a request that is approved on one surface while its card is in use on another, and whose fulfilment waits.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its tables say, on the base and on the candidate.
2. All 10 mutation rows are killed.
3. `npx tsc -b` exits 0, the type check of ES shows no message that the base's ES does not show, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. ES ends on line 6 of section 7's browser table on both trees. FR passes, or fails as on the base.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** BF-1064 hands the focus on when a request or its card leaves; this change adds the case where only a control leaves. BF-1157 named the row in its Limits. BF-1171 refuses the next request as a target because a second Enter would decide it; the same reason rules out Retry fulfilment here.

**External.** Not searched: the change applies a pattern that the repository already uses.

**Blind spots that the row does not name**

- The lifetime leaves too, with its fieldset.
- The Captain's own Deny can cause it (L-2, E9), and so can the own approval (L-3).
- When another window decides, this one is probably not active (L-4).
- The waiting state is often short: the request is fulfilled and leaves, and the focus must go on from the line (L-5).
- Considered, deferred: keeping a typed reason visible after the approval.

## 15. Verified Against Codebase (2026-12-30, tree `f09e0d1d6`)

Read in a tree whose `ui` differs from this one in nine camera and Mobile files only. This prompt names none of the nine.

| Claim | Line |
|---|---|
| `focused`, and what clears it | RC:49, 115-116 |
| the two existing hand-overs | RC:81-86, 88-90 |
| the conditions of the leaving controls; the line | RC:53, 155-156, 159, 181, 203 |
| which requests can carry a standing approval | CA:127-130 |
| which requests can wait: every `grant`, `install`, `build` and `continue`; an `action` only as an agent-work call or a repair | CA:7, 279-299, 318 |
| an approval that waits replaces its row in the queue | CA:393-400 |
| a decision reads the queue first and refuses a request that changed | ST:2855, 2865 |
| the vessel's events start a read | ST:3426-3427; `approvalPolling.ts:46-54` |
| the shared button passes its ref on | `ui/src/components/ui/Button.tsx:66-71` |
| React runs the ref's cleanup of a deleted element, then those of its children, then removes it; the layout effects come later, after React's events are on again | `ui/node_modules/react-dom/cjs/react-dom-client.development.js`:13505-13524, 14289-14334, 18079-18091 (React 19.2.4) |
| the type of a ref callback allows a cleanup | `ui/node_modules/@types/react/index.d.ts`:176-185 |
| jsdom clears the focus of an element that is taken out | jsdom, `living/nodes/Node-impl.js:285-286` |
| the ring shows on `:focus-visible` | `ui/src/components/ui/FocusRingStyle.tsx:5-6` |
| the dialog's keys | AC:56-58, 114-148 |

**The row's premises.** F454 holds, at RC:156, 159 and 203. Its reach is wider than it says (section 14).

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no other element of the card can have the focus | `data-hxi-focus\|tabIndex\|<input\|<Button\|<button\|<a \|<select\|<textarea` in RC (`\|` stands for the bar) | 8 lines, 7 elements: RC:120, 140, 156, 162, 183-184, 194, 203 |
| three hosts | `CapabilityRequestCard`, `onRetired` over `ui/src` and `ui/e2e` | `CapabilityRequestPanel`, `ServiceRecord`, `InlineCapabilityApproval`; else tests and one comment in ES |
| the vessel changes a stored payload in one place | `UPDATE capability_requests`, `SET payload` over `src/probos` | 4 updates in `capability_request.py`: :669, 1044 and 1101 set the status, :1141 the payload |
| no unit test pins the focus on a leaving control in the waiting state | `toHaveFocus`, `activeElement`, `.focus()` over the approval, capability, profile and personnel suites | the lines of section 5; none in that state |
| CP and `ApprovalsInBridge` press without moving the focus | `userEvent`, `user.click`, `user.keyboard`, `user.type` over both | 0 |
| three browser specs draw the waiting state or will | `can_retry_fulfilment`, `Retry fulfilment`, `awaiting fulfilment` over `ui/e2e` | `approval-ui`, FR, ES; three others hold `false` only (`ad1202-bridge-shell`:70, `ad1202-bridge-stations`:58, `ad1312s4-administration`:240); two fixtures, which unit tests import |
| the new names are free | `BF-1173`, `bf1173` over this tree; `git log --all --grep=BF-1173` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only (the `Era VI` headings are in `PROGRESS.md`); line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines, the mutation killers and every browser column are by reading.

## Build notes

Built on 2026-12-30 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f187` on the branch `fix/bf-1173-a-control-that-leaves-the-capability-request-card-keeps-the-focus-on-the-card-20261230`, cut from `d17bfdd29` (the merge of the HXI batch 4 as #2335, merged 2026-12-30 13:34:19Z; its `ui` tree is `29f217f4bc80997c77468ac7a3a8cb166fc94bae`), and merged, with the other items of batch 5 (BF-1171, BF-1172 and BF-1173), into the batch branch `fix/bf-1171-bf-1172-bf-1173-the-hxi-batch-5-20261230`, cut from `origin/main` `d17bfdd29b7cd4e2bd30196a2dd7b3228d4e9a19` (the merge of the HXI batch 4 as #2335, merged 2026-12-30 13:34:19Z; its `ui` tree is `29f217f4bc80997c77468ac7a3a8cb166fc94bae`) by three merge commits (`a80f7a3d7` for BF-1171, `6e266d360` for BF-1172 and `630513522` for BF-1173; the batch's `ui` tree is `a7156692f76f727d90be434b75484062dc2e5a63`, which differs from `29f217f4bc80` only by the seven `ui/` paths of the three items). One change for #2034 (F454): **BF-1173**: a control that leaves the capability request card keeps the focus on the card. UI and documents only; no new AD number. The number BF-1173 was claimed on #2173 (`8217335047`, with BF-1171 and BF-1172) and the main lane confirmed it as the HXI lane's (`8217440982`); the orchestrator enumerated the BF numbers again on 2026-12-30 at 15:53Z (`enum_bf_numbers.py --floor 1150`; the record is `bf-enum-b5-1559z.txt` in the lane's files): the highest number in use is BF-1175, and BF-1171 to BF-1173 stand in this batch's own commits and contracts, in no issue title and in no row of the roadmap's Bug Tracker. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1173-a-control-that-leaves-the-capability-request-card-keeps-the-focus-on-the-card.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-30 and revised three times: revision 1 (the orchestrator) after contract review round 1 (seven findings and one scheduled-only item, all P4 text: the census row for validator-only tests, the count of the specs that hold `false` only, BF-1171's run count in the batch total, the keyboard statements and their conditions, the producers of the waiting state, the lifecycle of a whole-card unmount, the payload that can leave on its own, and the statuses that clear retained rows), revision 1b after round 2, a delta review (three P4 text findings: the order of the cleanups when a whole card unmounts, which the first repair had reversed; a false exclusivity claim about the payload; and one cell of a table that still called the producers "the three ways"), and revision 1c after the first code review (one P3 finding on the browser spec and one P4 text error in the census: see Review). It was committed before the code, as `99eb5182c` (revision 1b) and `613f046a7` (revision 1c). The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1173: a control that leaves the capability request card keeps the focus on the card.** When a capability request is approved and waits for its fulfilment (another surface approved it, a decision's own read found it approved, or the Captain's own approval waits), its card stays, and the reason field, the standing choice with its lifetime and Deny leave it. In the measured Chromium an element that is taken out of the page while it has the focus gives the focus to the page, where the Approvals dialog hears neither Escape nor Tab. Now each of those three elements has a ref callback (`watchFocus`, one `useCallback` shared by the three) whose cleanup, which React runs before it takes the element out, notes that the focus was inside it, and a layout effect of the card (it has no dependency list, so it runs after every render) then gives the focus to the new `waitingLine`, the line "Approved - awaiting fulfilment", now a `tabIndex={-1}` status region, and clears the note; so it happens once, in the update that removes the control. Retry fulfilment is not the target: while it is available, the next Space or Enter would send a retry of the approval. A focus anywhere else is not moved (on Approve it stays on the same button, now Retry fulfilment); the card's own note of its focus is not used, because the blur of a window that stops being the active one clears it; and the card's existing hand-over when the request or the card leaves is untouched. Limits, as the contract states them: in the Approvals dialog Tab from the line goes to the dialog's first control (the dialog's own handler does that from every place that is not a tab stop); on the desktop a printable key pressed without Ctrl, Alt or Meta while the line has the focus opens a command line that is not active, except behind a modal dialog once BF-1172 is in; a control that becomes natively disabled for a payload or a policy still drops its focus (BF-1157), and so does the payload itself in the one narrow case of a build payload that the vessel's flag pushes over the display limit; the jsdom blur that stands for an inactive window is not shown by a browser row; and the page measures only Chromium.
- **The files.** Production (1): `ui/src/components/capability/CapabilityRequestCard.tsx` (25 changed lines: +20 and -5). Tests: 1 new file, `ui/src/components/capability/__tests__/CapabilityRequestCard.leaving.bf1173.test.tsx` (TA, 208 lines, 11 runs), and two edits of the browser spec `ui/e2e/bf1064-pending-focus.spec.ts` (ES, +82 lines: a header comment and the new cases E8, three runs, and E9, which take the spec from 13 to 17 tests); no existing unit test changes and none is retired. Three paths in all, 310 insertions and 5 deletions (the commit `2abb364e3`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **Commits.** The contract `99eb5182c` and `613f046a7`; commit 1, the code, `2abb364e3` (the three `ui/` paths).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied RC-1 to RC-6, TA-1, ES-1 and ES-2 for revision 1b (all three files equal the block checker's `oracle-r1b`) and, after revision 1c, changed the one hunk of ES that revision 1c changed. The orchestrator compared the hashes itself: `CapabilityRequestCard.tsx` `5F8EB162B76333687A554F69198D1B4E481E7CCB1B073244F7D064D597C3F5CA`, TA `6312EADABFB6820EFEC3A32E782826B2CB7145AB6D8079294E24B35D4AD6DEEB`, ES `64DC004B4D484022D8CC62AC53A95E302C0729BD7AAC4C623B99D92F31F7872C` (52,532 bytes; revision 1b's ES was `8B1344196A0CFD17B298F3782CA236679DA39FDA8CDD3588415BB6CC6F88F6CF`), and the commit is that tree. The block checker read revision 1c CLEAN (8 production blocks, which are RC-1 to RC-6 and the two edits of the browser spec, 1 test block, 1 tracker block, 9 SEARCH/REPLACE pairs, 10 mutation rows) with `f186` as its tree.
- **Not changed,** as the contract's section 8 lists: the vessel, the queue, its reads and the store; when each control is shown, and the card's texts, layout and colours; BF-1157's rules for the fields and the buttons, and BF-1064's pending buttons; where the focus goes when a request or its card leaves; the three hosts of the card and the dialog's own handling of Escape and Tab; and the files of BF-1171 and BF-1172.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap, 1,536 MB for the whole of B because `ApprovalWave` starts Python; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA; **B** = eleven neighbouring files (`ApprovalWave`, `CapabilityRequestPanel`, `InlineCapabilityApproval`, `CapabilityRequestCard.fields.bf1157`, `CapabilityRequestCard.ad1347`, `CapabilityRequestCard.bf887`, `ApprovalReconciliation.bf723`, `ApprovalsInBridge`, `ApprovalsKeyboard.bf724`, `ApprovalPanels.bf710` and `ServiceRecord.access.ad1312s4`). **The base** is the tree of `d17bfdd29` (the detached work tree `speech-hxi-scratch5`, with the candidate's TA added there as an untracked file). The clock times of the table are the stamps of the guarded wrappers' ledgers (`tsc-guarded.csv` and `vitest-guarded.csv`), each written when its run ended, and the seconds and the tree's peaks are the ledgers' columns; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (`act-recount-b5.txt`; the runs' own files are in `capped-b5`, all in the lane's files).

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (2026-12-30 14:24:06Z) | exit 0 (20.1 s, peak 1,483 MB) |
| Green on the candidate (14:24:49Z) | **A 11 passed**, 0 `stderr` headers (8.8 s, peak 446 MB) |
| The red table (the candidate's TA over the base's code in the scratch tree, 14:29:02Z) | **A: 11 run, 9 failed and 2 passed**: L-1 four times, L-2, L-3, L-4, L-5 and O-1 fail, and N-1 twice passes as a control; exit 1 (7.5 s, peak 438 MB), as the contract says |
| B on the candidate (14:28:41Z) | **317 passed** (11 files; 50.4 s, peak 1,260 MB), one `not wrapped in act` line, in the existing `CapabilityRequestPanel.test` |
| B on the base (15:04:30Z) | **317 passed** (11 files; 53.8 s, peak 1,307 MB), each file's passed, failed and skipped counts and each file's act lines equal the candidate's (the same one) |

### Campaign of record

The mutation campaign is the 10 rows of the contract's section 6 over a baseline of 22 runs (TA 11 and `CapabilityRequestCard.fields.bf1157` 11; every row runs both files). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the work tree whose files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change in the card that the cases its cell names are to kill. **2026-12-30, 14:29Z to 14:33Z (11 runs): the baseline passed 22 of 22; every one of the 10 rows failed the cases its cell names and no named case passed; there were 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 419 to 447 MB).** The record is `campaign-bf1173.json` in the lane's files; the base tree is `d17bfdd29` and the sha256 of the card as the candidate has it is the one above.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 11 runs and FL 11 runs | none (baseline) | none | 22 passed (22) | none |
| 1 | `ui/src/components/capability/CapabilityRequestCard.tsx` | L-1, L-2, L-3, L-4, L-5, O-1 | 9 failed, 13 passed (22) | **L-1**, **L-2**, **L-3**, **L-4**, **L-5**, **O-1** |
| 2 | `ui/src/components/capability/CapabilityRequestCard.tsx` | N-1, O-1 | 3 failed, 19 passed (22) | **N-1**, **O-1** |
| 3 | `ui/src/components/capability/CapabilityRequestCard.tsx` | O-1 | 1 failed, 21 passed (22) | **O-1** |
| 4 | `ui/src/components/capability/CapabilityRequestCard.tsx` | L-4, N-1 ['Approve'] | 2 failed, 20 passed (22) | **L-4**, **N-1** |
| 5 | `ui/src/components/capability/CapabilityRequestCard.tsx` | L-1 ['the standing choice'], L-1 ['the lifetime'] | 2 failed, 20 passed (22) | **L-1** |
| 6 | `ui/src/components/capability/CapabilityRequestCard.tsx` | N-1 | 2 failed, 20 passed (22) | **N-1** |
| 7 | `ui/src/components/capability/CapabilityRequestCard.tsx` | L-1 ['the reason'], L-3, L-4, O-1 | 4 failed, 18 passed (22) | **L-1**, **L-3**, **L-4**, **O-1** |
| 8 | `ui/src/components/capability/CapabilityRequestCard.tsx` | L-1 ['the standing choice'], L-1 ['the lifetime'] | 2 failed, 20 passed (22) | **L-1** |
| 9 | `ui/src/components/capability/CapabilityRequestCard.tsx` | L-1 ['Deny'], L-2, L-5 | 3 failed, 19 passed (22) | **L-1**, **L-2**, **L-5** |
| 10 | `ui/src/components/capability/CapabilityRequestCard.tsx` | L-1, L-2, L-3, L-4, L-5, O-1 | 9 failed, 13 passed (22) | **L-1**, **L-2**, **L-3**, **L-4**, **L-5**, **O-1** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1171-bf-1172-bf-1173-the-hxi-batch-5-20261230` at `63051352270732cdb5247bd69beee26e85aba071` (its `ui` subtree `a7156692f76f727d90be434b75484062dc2e5a63`; against `origin/main` `d17bfdd29`, whose `ui` subtree is `29f217f4bc80997c77468ac7a3a8cb166fc94bae`, seven `ui/` paths differ). `npx tsc -b` there: exit 0 (19.4 s, peak 1,442 MB; the ledger `tsc-guarded.csv`, 16:34:14Z). The whole suite ran in three shards of one worker each through the orchestrator's runner, each after a read of the main lane's coordination issue: shard 1 at 15:13:59Z (the commit charge read at its start: 55.4%); shard 2 did not start after it, because the main lane had posted a pre-start note for its own gate, which went first, and shards 2 and 3 ran at 16:19:01Z and 16:26:50Z, after that gate's END note (commit charges 58.2% and 58%): **621 files, 7,642 passed and 1 skipped** (shard 1: 207 files and 2,392 passed, 459.8 s, peak 1,391 MB; shard 2: 207 files and 2,773 passed, 460.1 s, peak 1,251 MB; shard 3: 207 files and 2,477 passed and 1 skipped, 407.9 s, peak 1,479 MB). The base is that `ui` subtree `29f217f4bc80`, on which the whole-suite run of the previous batch measured **618 files, 7,615 passed and 1 skipped**; this batch adds 3 files and 27 runs (BF-1171 8 runs in its new file, BF-1172 8 and BF-1173 11; the four new browser tests are Playwright's and are not in this suite), and 618 + 3 and 7,615 + 27 are the measured 621 and 7,642. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The browser spec's type check** (the Playwright lab's `tsconfig.bf1157-e2e.json`, a lab file: it extends `ui/tsconfig.json` with `lib` ES2021, DOM and DOM.Iterable and `types` vite/client and node, and includes only `e2e/bf1064-pending-focus.spec.ts`; `npx tsc --noEmit -p ...`): exit 0 with no message for the base's spec (15:05:59Z) and for the candidate's (15:06:14Z); a positive control (a second file with `export const typeControl: number = 'not a number'` added to the include, at 15:06:33Z) exits 2 with TS2322 and was removed afterwards. `npx playwright test -c playwright.bf1064.config.ts --workers=1 --list` names **17 tests** (E1, E2a, E2b, E3a, E3b, E4, E5 three times, E6 twice, E7 twice, E8 three times and E9).

**The browser runs (Chromium 148.0.7778.96, 2026-12-30; the lab's Playwright through the capped runner, one worker, one spec at a time; the lab's `src` equal to the tree's by file count and SHA-1 and its `e2e` files equal to the tree's, the helper `e2e/_helpers.ts` therefore the tree's `51528F3524EE434DF1CF70911FD55B9308B3C2809F4DBCCA2C90565F77411EA7`; every request answered by the spec's own fixtures).** All runs are on the final spec: they were made after the repair of the code review's first round.

- **`bf1064-pending-focus`, the candidate's spec over the base's code** (15:06:58Z to 15:08:27Z by the stamps of the run's files; Playwright's own line is `13 passed (1.5m)`): **13 passed (E1 to E7) and 4 failed (E8 three times and E9)**, as the contract's table says. The samples (the focus at each of two readings: after two animation frames, and again after the pause): on the base every sample of E8 (for the reason, the standing choice and Deny) and of E9 is `BODY`, Escape leaves the dialog open in E8, and the focus after Tab in E9 is "Refresh skill requests". The contract's browser table: line 6, go on.
- **The candidate** (15:09:02Z to 15:09:46Z; `17 passed (42.7s)`): **17 passed**. Every sample of E8 (three runs) and E9 is "Approved - awaiting fulfilment", Escape closes the dialog in E8, no decision was sent, and the focus after Tab in E9 is "Close Approvals" (it is kept in the file `report-only-E9-focus-after-Tab.txt` of the test's output).
- **`capability-fulfilment-retry` (FR)**, with the lab's own configuration `playwright.bf1157fr.config.ts` (port 5266, no proxy to the vessel), on the candidate (15:10:03Z to 15:10:30Z; `2 passed (26.2s)`): **2 passed** (the pointer and the keyboard run).
- The output folder of each run (`test-results/bf1064`) was copied before the next run cleared it; the lab's own guarded helper (`54D890846A44ACD34FA82D40656D9E4153009B3F6563B5FF3F46CA65B9F00E28`) was restored by hash after the runs. The evidence is in the lane's files (`chromium-bf1173`, folders `es-base` and `es-cand`, and the two run logs). Only Chromium was measured.

### Review

- **Contract:** round 1 NOT READY (seven findings and one scheduled-only item, all P4 text; repaired), round 2 (a delta review by the same reviewer) found three more P4 text findings (repaired); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run.
- **Code, round 1** (a read-only `Diff Reviewer` on `gpt-6.1-sol`; nothing was run) **NOT READY, two findings**: F1 (P3, ordinary reach): E9 asserted the focus after Tab without recording that sample (only its two waiting-line samples were published, and the configuration keeps traces on failure only, so a passing run kept no trace of it); F2 (P4): the contract's census listed CP:442 and CP:485 among the tests that see an enabled Retry fulfilment, but both read the waiting state after both queue reads had failed (Retry fulfilment is `aria-disabled` at CP:446-455, and CP:485 asserts no Retry control). The orchestrator verified each. The repair is revision 1c of the contract: the Architect (Opus 5.6; the consult ran 14:59:09Z to 15:00:04Z) drafted E9's three lines (the sample taken into a binding, recorded with the file's own `reportOnly` helper, then asserted) and the wording of the case table, of row 3 of the browser table and of the Build notes bullet; the orchestrator split the failed-read anchors into their own row of the census. **Code, round 2** (a delta review, the same reviewer): **READY, no finding, `Size findings` 0.**
- **Follow-ups** (by reading, to be filed on #2034 after the merge, after a search for duplicates): the two rows of the contract's section 9: in the Approvals dialog, Tab from a place that is not a tab stop starts at the dialog's first control (P4, ordinary reach, pre-existing; Tab from the status region that a decided request leaves, and now from the waiting line); and a request that leaves while the window is not the active one drops the focus, where its card stays with a status region (P4, ordinary reach, pre-existing; the chat's inline card, and a decision's receipt in the other hosts).
