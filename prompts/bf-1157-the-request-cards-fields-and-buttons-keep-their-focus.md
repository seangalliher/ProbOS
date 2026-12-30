# BF-1157 -- the request card's fields and buttons keep their focus through a queue read, a decision and a failed read

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-29 -- revision 1, the repair of contract review round 1. Revision 2 (the orchestrator, 2026-12-29), on the two P4 findings of contract review round 2: the reviewer's wording for section 15's row on what a press captures and for section 5's sentence on `BridgeFaults.test.tsx` (CI's UI test job covers it; the Python broad gate does not run Vitest). No block, case, row or count changed.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-29 -- revision 3, the repair of code review round 1 (one P3, two P4). FR-1 is new: it corrects an assertion of `capability-fulfilment-retry` that has been false since AD-1212. ES-1 describes E5 to E7 as they are. The labels of section 6 are as Vitest prints them. The enumeration of section 5 was run again and extended.
**Revised by:** the orchestrator, 2026-12-29, after the second code review (the delta, one P4): section 4's sentence after FR-1, its browser table and the first acceptance criterion now describe the retry spec's results as expected and defer them to section 7's table. No block, case, row or count changed.

**Status:** revision 3, after code review round 1. Revision 2 followed contract review round 2 (two P4, both text); revision 1 followed round 1 (seven P3, three P4, one injected-only). Revision 1 changed: the order of the state rules, the wording on Escape, Tab, the command line and what a press takes, the tests AW-2, CP-1, IC-1, Q-3 and E6, a type check of ES, the table of section 5, and F227. Since then no block of RC, no unit test, no mutation and no suite count changed; revision 3 changes the comment in ES-1 and adds FR-1.
**Issue:** #2034 (F225, and F227 for the spec's cleanup). It stays open.
**Depends on:** nothing. BF-1153 to BF-1156 may merge before or after it. One file is shared with BF-1155: `ui/e2e/bf1064-pending-focus.spec.ts` (its block ED-1, one route line). No SEARCH here holds that line and ED-1 holds none of these, so both orders apply. `DECISIONS.md`, `PROGRESS.md` and the two ledger documents are shared with all four: they are merged and the ledger is regenerated (M3).
**Tests:** 11 new runs in 1 new file; 3 existing unit tests change; the browser spec goes from 7 to 13 tests; one stale assertion of a second browser spec is corrected.
**Tree of every anchor:** `c4fd2a73d5ce6235bbed2bed684c5efc070d60a9`, `HEAD:ui` = `55125cd55687b7fbce3356ff1a9f2822918bd9c0`. Line numbers are those of this tree; they move in the built files.

## 0. Scope

The capability request card stops taking the focus away from its own controls when a queue read starts, when a decision runs and when a read fails. UI only.

**Short names:** **RC** `ui/src/components/capability/CapabilityRequestCard.tsx`; **BT** `ui/src/components/ui/Button.tsx`; **ST** `ui/src/store/useStore.ts`; **AC** `ui/src/components/approvals/ApprovalsCenterPanel.tsx`; **AW** `ui/src/components/capability/__tests__/ApprovalWave.test.tsx`; **CP** `ui/src/__tests__/CapabilityRequestPanel.test.tsx`; **IC** `ui/src/components/profile/__tests__/InlineCapabilityApproval.test.tsx`; **TA** `ui/src/components/capability/__tests__/CapabilityRequestCard.fields.bf1157.test.tsx` (new); **ES** `ui/e2e/bf1064-pending-focus.spec.ts`; **FR** `ui/e2e/capability-fulfilment-retry.spec.ts`.

| Part | What | Blocks |
|---|---|---|
| fields | the reason, the standing checkbox and the lifetime | RC-1, RC-3 to RC-5 |
| failed read | Approve, Retry fulfilment and Deny | RC-2, RC-6, RC-7 |
| tests | unit and browser | AW-1, AW-2, CP-1, IC-1, TA-1, ES-1 to ES-11, FR-1 |

| Runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|
| 11 new, 4 changed | 14 fail, 1 passes | 1 to 17 | 609 files, 7,509 passed |

**Exit rule.** The change lands whole or not at all. RC-1 removes constants that both parts replace, and the row asks for one change.

The suite figure adds to 608 files and 7,498 passed on this tree. On a base that holds BF-1153 to BF-1156 (614 files and 7,579 by their own figures) it is 615 files and 7,590. The orchestrator measures the base first.

## 1. Problem

| Premise | Evidence |
|---|---|
| The reason is a text input, natively disabled whenever `waiting` holds | RC:67, 154 |
| The standing choice is a checkbox and the lifetime is a `type="number"` input, both natively disabled by `standingDisabled` | RC:64, 160, 176-177 |
| Both constants hold during every queue read, because `known` is false while the queue is `refreshing` | RC:52; `ui/src/utils/resourceState.ts:34-37` |
| While a surface holds the polling, a read starts by itself about 10 s after the last good one started | `resourceState.ts:22-28`; `ui/src/store/approvalPolling.ts:14-32` |
| Chromium takes the focus from a focused control that becomes natively disabled | `prompts/bf-1064-pending-decision-focus.md`, Build notes: reason textbox to BODY, Chromium 148.0.7778.96 |
| **On the desktop, with the focus on the page and the command line closed, the next printable key pressed without Ctrl, Alt or Meta opens the command line, which takes the focus** | `ui/src/App.tsx:55-64`; `ui/src/components/IntentSurface.tsx:183-190` |
| After a failed read, Approve, Retry fulfilment and Deny become natively disabled, so a focused one loses its focus | RC:69, 189, 197 |
| **In the Approvals dialog, Escape then no longer reaches the dialog's close handler, and Tab is no longer held inside the dialog**, because the dialog handles both keys on itself | AC:114-148, 167 |

**Reach.** Ordinary. For the fields: a Captain who types a reason for longer than the time to the next read. For the buttons: a decision or a poll while the vessel is down or restarting.

**What a decision sends.** The accepted press takes its values into one intent (RC:93-95). Approve takes the reason and, only when the standing choice is made, the lifetime as a number. Deny takes the reason only. Retry fulfilment takes nothing from the fields. The store copies the intent (ST:2829) and builds the request's body from the copy (ST:2855), with the reason trimmed and, for a retry, empty (`ui/src/store/capabilityApprovals.ts:152-173`). An edit after the press cannot change what is sent. A press during a read sends nothing, because the buttons are pending (RC:188, 197).

## 2. Solution

### Rules

For each control the first rule that applies decides. Rule 4 (native) always comes first. Then comes a decision on this request (rule 1), whatever the queue's state. Then comes the queue (rules 2 and 3).

1. **During a decision on this request**, here or on another surface, the fields hold their values and the buttons are busy, also when a queue read fails meanwhile:

   | Field | Form | Why this form |
   |---|---|---|
   | the reason (text) | `readOnly` | the browser keeps it focusable and refuses input |
   | the standing choice (checkbox) | `aria-disabled` and `aria-busy`, and a press changes nothing | HTML has no read-only checkbox; these are the marks of the shared pending button (BT:50) |
   | the lifetime (number) | `readOnly` | as the reason; its arrow keys are refused too |

   The deciding card goes on showing the values from which the accepted press took its own (section 1). On another surface's card the fields show what was typed there.
2. **During a queue read, and after a failed one, when no decision on this request runs**, the fields work as at rest. Nothing sends them until a press is accepted, and the buttons refuse the press until a read succeeds.
3. **After a failed read, when no decision on this request runs**, Approve, Retry fulfilment and Deny keep their focus. They are `aria-disabled`, not busy, and a press does nothing: no request and no message. The card already says "Request state is unknown or stale; refresh before deciding."
4. **What still disables natively,** in every state:
   - the checkbox and the lifetime: a payload that cannot be inspected, or an unusable standing policy;
   - Approve: an ordinary action's payload that cannot be inspected, or an invalid standing choice, which is one made while the checkbox is disabled for those reasons or with an invalid lifetime. With no choice made, an unusable policy leaves Approve as it is (AW:229-239).

   A control that is natively disabled carries no second mark.
5. After a decision that failed, the fields keep their values and can be changed again.

The presses that reach the store are the same as before: Approve and Deny refuse while a decision or a read runs and while the queue is unknown.

**Keys and a screen reader.**

- During a decision, Tab reaches each field that the card shows and that rule 4 does not disable. The reason is not shown for an approved request that waits for its fulfilment, the checkbox only for a request that can carry a standing approval, and the lifetime only with the choice made. Space on the checkbox, typing in the reason and the arrow keys in the lifetime change nothing.
- A screen reader is told "read only" for two fields and "unavailable, busy" for the checkbox.
- After a failed read, when no decision on the request runs, Tab also reaches the buttons that rule 4 does not disable. They are announced as unavailable.

### What stands where

| Fact | Owner |
|---|---|
| that a decision on this request runs | `capabilityDecidingIds` (ST:2841-2886) and the card's `busy` |
| that the queue is known | the queue's resource, read as `known` (RC:52) |
| what a pending button does | BT |
| which form each control takes | RC |

### Limits

- A control that leaves the card still drops its focus to the page: Deny, the reason and the checkbox, when another surface approves the request and it waits for its fulfilment (section 9).
- A control that becomes natively disabled for a reason of rule 4 still drops its focus, for example when a read brings a payload that cannot be inspected.
- While a decision runs, the checkbox looks as at rest. Today the browser greys it out.
- That Chromium keeps the focus is what the browser runs of sections 4 and 7 measure. jsdom keeps it on a disabled control as well, so no unit case shows the defect itself.

### Rejected

- **Holding the fields during a read too** (the row's shape). It keeps the focus but swallows what the Captain types, for up to the read's 15 s limit, and guards nothing.
- **`readOnly` on the checkbox.** HTML ignores it there.
- **Moving the focus after a failed read,** to the card or to Refresh. It needs a new focus target in three hosts, and it interrupts a press that the next good read would allow.
- **A new state in BT for "unavailable".** One card needs it, and `aria-disabled` already passes through.
- **A message for a press after a failed read.** The card already says what to do.

## 3. The change

Blocks are applied in order. Each SEARCH occurs once at the time it is applied.

**RC-1.** `ui/src/components/capability/CapabilityRequestCard.tsx`, the reasons:

```
<<<<<<< SEARCH
  // BF-1064 (#2153): a decision or a read in flight keeps the decision buttons focusable and marks them busy (AD-1202 1b,
  // `Button`'s `pending`), so focus is still inside the card if it retires (`onRetired`, below). A reason that holds at
  // rest (an uninspectable payload, an invalid standing choice, a failed or stale read) disables them natively.
  const inFlight = busy || sharedBusy || resource.refreshing;
  const standingBlocked = policy.issue !== null || !inspection.ok;
  const standingDisabled = !known || busy || sharedBusy || standingBlocked;
  const ttlValid = /^\d+$/.test(ttl) && Number.isSafeInteger(Number(ttl))
    && policy.maxHours !== null && Number(ttl) >= 1 && Number(ttl) <= policy.maxHours;
  const waiting = busy || sharedBusy || !known;
  const approveBlocked = (ordinary && !inspection.ok) || (eligible && selected && (standingBlocked || !ttlValid));
  const unavailable = !known && !inFlight;
=======
  // BF-1064 (#2153): a decision or a read in flight keeps the decision buttons focusable and marks them busy (AD-1202 1b,
  // `Button`'s `pending`), so focus is still inside the card if it retires (`onRetired`, below). BF-1157 (#2034 F225): a
  // failed or stale read keeps them focusable too, marked disabled, and `decide` refuses the press. An uninspectable
  // payload and an invalid standing choice disable Approve natively.
  // The fields hold still only while a decision on this request runs. A queue read sends nothing from them, so the
  // Captain can go on typing through a poll and after a failed read.
  const decisionRunning = busy || sharedBusy;
  const inFlight = decisionRunning || resource.refreshing;
  const standingBlocked = policy.issue !== null || !inspection.ok;
  const standingHeld = decisionRunning && !standingBlocked; // a checkbox has no read-only state of its own
  const ttlValid = /^\d+$/.test(ttl) && Number.isSafeInteger(Number(ttl))
    && policy.maxHours !== null && Number(ttl) >= 1 && Number(ttl) <= policy.maxHours;
  const approveBlocked = (ordinary && !inspection.ok) || (eligible && selected && (standingBlocked || !ttlValid));
>>>>>>> REPLACE
```

**RC-2.** The press:

```
<<<<<<< SEARCH
    if (!expected || deciding.current) return;
=======
    if (!expected || deciding.current || !known) return;
>>>>>>> REPLACE
```

**RC-3.** The reason:

```
<<<<<<< SEARCH
      {!expected.can_retry_fulfilment && <input type="text" value={reason} disabled={waiting} data-hxi-focus=""
=======
      {!expected.can_retry_fulfilment && <input type="text" value={reason} readOnly={decisionRunning} data-hxi-focus=""
>>>>>>> REPLACE
```

**RC-4.** The standing choice:

```
<<<<<<< SEARCH
          <input type="checkbox" checked={selected} disabled={standingDisabled} data-hxi-focus=""
            aria-label={name('Grant standing approval')}
            onChange={event => { setSelected(event.target.checked); setDirty(true); }} />
=======
          <input type="checkbox" checked={selected} disabled={standingBlocked} data-hxi-focus=""
            aria-disabled={standingHeld || undefined} aria-busy={standingHeld || undefined}
            aria-label={name('Grant standing approval')}
            onChange={event => {
              if (standingHeld) return;
              setSelected(event.target.checked);
              setDirty(true);
            }} />
>>>>>>> REPLACE
```

**RC-5.** The lifetime:

```
<<<<<<< SEARCH
              disabled={standingDisabled} data-hxi-focus="" aria-label={name('Standing lifetime in hours')}
=======
              disabled={standingBlocked} readOnly={decisionRunning} data-hxi-focus="" aria-label={name('Standing lifetime in hours')}
>>>>>>> REPLACE
```

**RC-6.** Approve and Retry fulfilment:

```
<<<<<<< SEARCH
          disabled={approveBlocked || unavailable}
=======
          disabled={approveBlocked} aria-disabled={(!known && !approveBlocked) || undefined}
>>>>>>> REPLACE
```

**RC-7.** Deny:

```
<<<<<<< SEARCH
          pending={inFlight} disabled={unavailable} onClick={() => { void decide('deny'); }}
=======
          pending={inFlight} aria-disabled={!known || undefined} onClick={() => { void decide('deny'); }}
>>>>>>> REPLACE
```

While a read runs, `!known` also holds. BT writes its pending marks after the caller's attributes (BT:69-70), so the button then reads `aria-disabled` and `aria-busy`, as today.

**AW-1.** `ui/src/components/capability/__tests__/ApprovalWave.test.tsx`, W4's title:

```
<<<<<<< SEARCH
  it('W4 a blocked Approve stays natively disabled and unmarked while Deny alone is busy, and both settle disabled and unmarked when the read after a failed decision fails', async () => {
=======
  it('W4 a blocked Approve stays natively disabled and unmarked while Deny alone is busy, and when the read after a failed decision fails Deny keeps its focus and is marked disabled', async () => {
>>>>>>> REPLACE
```

**AW-2.** W4's end:

```
<<<<<<< SEARCH
    for (const name of ['Approve', 'Deny']) {
      const settled = screen.getByRole('button', { name });
      expect(settled).toBeDisabled();
      expect(settled).not.toHaveAttribute('aria-busy');
      expect(settled).not.toHaveAttribute('aria-disabled');
    }
=======
    const approve = screen.getByRole('button', { name: 'Approve' });
    expect(approve).toBeDisabled();
    expect(approve).not.toHaveAttribute('aria-busy');
    expect(approve).not.toHaveAttribute('aria-disabled');
    // BF-1157 (#2034 F225): a failed read used to disable Deny natively, which takes its focus in a browser.
    const deny = screen.getByRole('button', { name: 'Deny' });
    expect(deny).not.toBeDisabled();
    expect(deny).not.toHaveAttribute('aria-busy');
    expect(deny).toHaveAttribute('aria-disabled', 'true');
    expect(deny).toHaveFocus();
    // The card refuses the press: no call goes out, and the earlier error stays as it is.
    const calls = transport.mock.calls.length;
    const shown = screen.getByRole('alert').textContent;
    await user.keyboard('{Enter}');
    await act(async () => { fireEvent.click(deny); });
    expect(transport.mock.calls).toHaveLength(calls);
    expect(screen.getByRole('alert').textContent).toBe(shown);
>>>>>>> REPLACE
```

**CP-1.** `ui/src/__tests__/CapabilityRequestPanel.test.tsx`:

```
<<<<<<< SEARCH
    expect(screen.getByRole('button', { name: 'Retry fulfilment' })).toBeDisabled();
=======
    // BF-1157 (#2034 F225): it is marked disabled and refuses the press, but keeps its focus.
    const unknown = screen.getByRole('button', { name: 'Retry fulfilment' });
    expect(unknown).not.toBeDisabled();
    expect(unknown).toHaveAttribute('aria-disabled', 'true');
    expect(unknown).not.toHaveAttribute('aria-busy');
    const calls = transport.mock.calls.length;
    fireEvent.click(unknown);
    await tick();
    expect(transport.mock.calls).toHaveLength(calls);
    expect(within(screen.getByTestId('capability-request-card')).queryByRole('alert')).toBeNull();
>>>>>>> REPLACE
```

The count of one POST below that line (CP:449-450) would not show the refusal alone. A press that reached the store would be refused there before any request (ST:2836), and the card would show that error. So the block also asserts that no message appears.

**IC-1.** `ui/src/components/profile/__tests__/InlineCapabilityApproval.test.tsx`:

```
<<<<<<< SEARCH
    expect(screen.getByRole('button', { name: `Approve for request ${ID}` })).toBeDisabled();
=======
    // BF-1157 (#2034 F225): marked disabled, not natively disabled, so that it keeps its focus.
    const unknown = screen.getByRole('button', { name: `Approve for request ${ID}` });
    expect(unknown).not.toBeDisabled();
    expect(unknown).toHaveAttribute('aria-disabled', 'true');
    // The card refuses the press: no call goes out and no message appears.
    const transport = vi.mocked(fetch);
    const calls = transport.mock.calls.length;
    unknown.focus();
    await userEvent.setup().keyboard('{Enter}');
    await act(async () => { fireEvent.click(unknown); });
    expect(transport.mock.calls).toHaveLength(calls);
    expect(screen.queryByRole('alert')).toBeNull();
>>>>>>> REPLACE
```

**ES-1.** `ui/e2e/bf1064-pending-focus.spec.ts`, the header:

```
<<<<<<< SEARCH
 * Each case focuses Approve and presses Enter, holds the request open at the fixture (the decide POST; for E4 the queue GET), samples
 * `document.activeElement` after a double requestAnimationFrame (and again after a pause), releases the request, and samples where focus
 * lands. E1 is the Bridge Approvals dialog (a 404 that empties the queue), E2 the Service Record (a 404 and a success), E3 the chat
 * inline card (a 404 and a success), E4 the Service Record under a queue read with no decision (plus a report-only leg: where focus is
 * when a read holds a focused reason textbox). The hard assertions are the post-fix expectations (every hold sample is the pressed
 * button, every release lands on its target, the decide count), made with `expect.soft` so a failing focus assertion does not stop the
 * walk before its release. Run on the unfixed tree, a failing focus assertion is the measurement; the decision rule is section 5 of
 * prompts/bf-1064-pending-decision-focus.md. Report-only (an annotation and a file beside the test's output): the Chromium version,
=======
 * E1 to E4 focus Approve, start a request (Enter sends the decide POST; in E4 the page starts a queue GET), hold it open at the fixture,
 * sample `document.activeElement` after a double requestAnimationFrame (and again after a pause), release the request, and sample where
 * focus lands. E1 is the Bridge Approvals dialog (a 404 that empties the queue), E2 the Service Record (a 404 and a success), E3 the chat
 * inline card (a 404 and a success), E4 the Service Record under a queue read with no decision. Their assertions on the held focus, the
 * landing and the decide count are the post-fix expectations (every hold sample is Approve, every release lands on its target), made with
 * `expect.soft` so a failing one does not stop the walk before its release.
 *
 * BF-1157 (#2034 F225) adds three cases. E5 (the Service Record) samples a focused field while a queue GET is held and after that read
 * fails. E6 (the Service Record) samples a focused field while a decide POST is held, then goes over the fields with Shift+Tab. E7 (the
 * Approvals dialog) samples Approve and Deny after a failed read. Those samples are soft assertions. E6's Shift+Tab steps and its focus
 * after the 404 are hard, and so is what a field takes or keeps and what a press or Escape does. A hard failure in E5 or E6 before the
 * release leaves the held request to the teardown, which answers it.
 *
 * Run on the unfixed tree, a failing focus assertion is the measurement; the decision rule is section 5 of
 * prompts/bf-1064-pending-decision-focus.md for E1 to E4 and section 7 of
 * prompts/bf-1157-the-request-cards-fields-and-buttons-keep-their-focus.md for E5 to E7. E5 to E7 report the Chromium version, their
 * samples and the control's attributes. Report-only in E1 to E4 (an annotation and a file beside the test's output): the Chromium version,
>>>>>>> REPLACE
```

**ES-2.** A request that may carry a standing approval:

```
<<<<<<< SEARCH
// The request behind the notice: the chat card shows only a continue request whose payload names this thread (matchesMessage).
=======
// BF-1157: the same request as an action, which can carry a standing approval, and the policy that allows one.
const standingRequest = {
  ...ezriRequest, kind: 'action', target: 'browser.click',
  payload: {
    tool_id: 'browser', action: 'click', params: { selector: '#send' }, scope_key: 'example.test', session_id: null, thread_id: 'thread-a',
  },
};
const standingPolicy = { standing_rules_enabled: true, standing_rule_max_ttl_hours: 12, standing_rule_default_ttl_hours: 24 };

// The request behind the notice: the chat card shows only a continue request whose payload names this thread (matchesMessage).
>>>>>>> REPLACE
```

**ES-3.** What a test can set:

```
<<<<<<< SEARCH
let decideArrivals: number;
let heldReads: number;
=======
let decideArrivals: number;
let heldReads: number;
// BF-1157: the held queue GET (the teardown answers it too), whether a queue GET is answered with a 503, and whether the policy is on.
let heldGate: Deferred<void> | null;
let readsFail: boolean;
let standingOn: boolean;
>>>>>>> REPLACE
```

**ES-4.** The queue's answer:

```
<<<<<<< SEARCH
  return { view: 'actionable', requests: queueRows };
=======
  return readsFail ? fixtureStatus(503, { detail: 'down' }) : { view: 'actionable', requests: queueRows };
>>>>>>> REPLACE
```

**ES-5.** The configuration's answer:

```
<<<<<<< SEARCH
    ['GET /api/config', answer(configSnapshot)],
=======
    ['GET /api/config', () => (standingOn
      ? { ...configSnapshot, config: { ...configSnapshot.config, approval_inbox: standingPolicy } } : configSnapshot)],
>>>>>>> REPLACE
```

**ES-6.** The reset:

```
<<<<<<< SEARCH
  heldReads = 0;
=======
  heldReads = 0;
  heldGate = null;
  readsFail = false;
  standingOn = false;
>>>>>>> REPLACE
```

**ES-7.** The teardown:

```
<<<<<<< SEARCH
  queueGate?.resolve();
=======
  heldGate?.resolve();
>>>>>>> REPLACE
```

The fixture clears `queueGate` when it takes a held read (ES:279-283), so today's line does not answer a read that is already held.

**ES-8.** The held read:

```
<<<<<<< SEARCH
  const gate = deferred<void>();
  queueGate = gate;
=======
  const gate = deferred<void>();
  queueGate = gate;
  heldGate = gate;
>>>>>>> REPLACE
```

**ES-9.** The dialog's opening, shared by E1 and E7:

```
<<<<<<< SEARCH
// Ezri's service record with her pending request listed in its section.
=======
// The Approvals dialog, opened from the Bridge by keyboard.
async function openApprovals(page: Page): Promise<Locator> {
  await openApp(page);
  await launcher(page).focus();
  await expect(launcher(page)).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(bridge(page), 'the Bridge is open').not.toHaveAttribute('inert');
  const row = bridge(page).getByTestId('bridge-approval-row');
  await expect(row, 'the Bridge lists the pending request').toHaveCount(1);
  await row.focus();
  await expect(row).toBeFocused();
  await page.keyboard.press('Enter');
  const dialog = page.getByTestId('approvals-center-panel');
  await expect(dialog, 'the Approvals dialog is open and holds focus').toBeFocused();
  return dialog;
}

// Ezri's service record with her pending request listed in its section.
>>>>>>> REPLACE
```

**ES-10.** E1 uses it:

```
<<<<<<< SEARCH
  anchor = DECIDE_EZRI;
  await openApp(page);
  await launcher(page).focus();
  await expect(launcher(page)).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(bridge(page), 'the Bridge is open').not.toHaveAttribute('inert');
  const row = bridge(page).getByTestId('bridge-approval-row');
  await expect(row, 'the Bridge lists the pending request').toHaveCount(1);
  await row.focus();
  await expect(row).toBeFocused();
  await page.keyboard.press('Enter');
  const dialog = page.getByTestId('approvals-center-panel');
  await expect(dialog, 'the Approvals dialog is open and holds focus').toBeFocused();
  await walk(page, browser, testInfo, {
=======
  anchor = DECIDE_EZRI;
  const dialog = await openApprovals(page);
  await walk(page, browser, testInfo, {
>>>>>>> REPLACE
```

**ES-11.** The report-only leg becomes E5, E6 and E7:

```
<<<<<<< SEARCH
test('E4 report-only: where focus is when a queue read is held with the reason textbox focused, and when the held textbox is focused during the read', async ({ page, browser }, testInfo) => {
  anchor = RECORD;
  const { region } = await openServiceRecord(page);
  const reason = region.getByRole('textbox', { name: 'decision reason' });
  await expect(reason, 'E4 report-only: the reason textbox is enabled before the read starts').toBeEnabled();
  await reason.focus();
  await expect(reason, 'E4 report-only: the reason textbox holds focus before the read starts').toBeFocused();
  await recordFocusOut(page);
  const gate = await holdQueueRead(page, 'E4 report-only');
  await setPhase(page, 'hold');
  const { hold, attributes } = await sampleHold(page, reason);
  await reason.evaluate(element => { (element as HTMLElement).focus(); });
  const afterFocusAttempt = await sampleFocus(page);
  await setPhase(page, 'release');
  gate.resolve();
  await expect(reason, 'E4 report-only: the read is answered and the reason textbox is enabled again').toBeEnabled();
  const afterRelease = await sampleFocus(page);
  const focusout = await readFocusOut(page);
  const focusin = await readFocusIn(page);
  const focusCalls = await readFocusCalls(page);
  expect.soft(decideArrivals, 'DECIDE E4 report-only: a read sends no decide POST').toBe(0);
  expect.soft(decideDeliveries(), 'DECIDE E4 report-only: no decide POST was answered').toBe(0);
  await reportOnly(testInfo, 'focus with the reason textbox focused before a held read', JSON.stringify(hold));
  await reportOnly(testInfo, 'focus after a focus attempt on the reason textbox during the read', afterFocusAttempt);
  await publish(testInfo, browser, 'E4 report-only', { hold, attributes, afterFocusAttempt, afterRelease, focusout, focusin, focusCalls });
});
=======
// BF-1157: the card's three fields, by their accessible names.
const REASON = 'decision reason';
const STANDING = 'Grant standing approval';
const LIFETIME = 'Standing lifetime in hours';
const field = (region: Locator, label: string): Locator => region.locator(`[aria-label="${label}"]`);

// The service record with a request that may carry a standing approval, its standing choice made and its lifetime shown.
async function openStandingRequest(page: Page): Promise<{ region: Locator; approve: Locator }> {
  queueRows = [standingRequest];
  standingOn = true;
  const opened = await openServiceRecord(page);
  const standing = field(opened.region, STANDING);
  await expect(standing, 'the policy allows a standing approval').toBeEnabled();
  await standing.focus();
  await page.keyboard.press('Space');
  await expect(standing).toBeChecked();
  await expect(field(opened.region, LIFETIME)).toHaveValue('12');
  return opened;
}

for (const leg of [
  { name: 'reason', label: REASON, keys: ['o', 'k'], took: (region: Locator) => expect(field(region, REASON)).toHaveValue('ok') },
  { name: 'standing choice', label: STANDING, keys: ['Space'], took: (region: Locator) => expect(field(region, STANDING)).not.toBeChecked() },
  { name: 'lifetime', label: LIFETIME, keys: ['ArrowDown'], took: (region: Locator) => expect(field(region, LIFETIME)).toHaveValue('11') },
]) {
  test(`E5 Service Record: the ${leg.name} keeps focus and takes input while a queue read is held, and keeps focus when the read fails`, async ({ page, browser }, testInfo) => {
    anchor = RECORD;
    const { region } = await openStandingRequest(page);
    const target = field(region, leg.label);
    await target.focus();
    await expect(target, `E5 ${leg.name}: it holds focus before the read starts`).toBeFocused();
    const gate = await holdQueueRead(page, `E5 ${leg.name}`);
    const { hold, attributes } = await sampleHold(page, target);
    await publish(testInfo, browser, `E5 ${leg.name}`, { hold, attributes });
    expect.soft(hold, `FOCUS E5 ${leg.name} hold: every sample is the field`).toEqual(hold.map(() => leg.label));
    for (const key of leg.keys) await page.keyboard.press(key);
    await leg.took(region);
    readsFail = true;
    gate.resolve();
    await expect(region.getByRole('status', { name: 'Pending capability requests status' }), `E5 ${leg.name}: the read failed`)
      .toContainText('Unavailable.');
    expect.soft(await sampleFocus(page, HOLD_DWELL_MS), `FOCUS E5 ${leg.name}: the failed read leaves the focus`).toBe(leg.label);
    expect(decideArrivals, `DECIDE E5 ${leg.name}: a read sends no decide POST`).toBe(0);
  });
}

for (const leg of [{ name: 'reason', label: REASON }, { name: 'lifetime', label: LIFETIME }]) {
  test(`E6 Service Record: the ${leg.name} keeps focus when a decision starts, Shift+Tab reaches the three fields while the decide POST is held, their values hold still, and they can be changed after a 404`, async ({ page, browser }, testInfo) => {
    anchor = DECIDE_EZRI;
    const { region, approve } = await openStandingRequest(page);
    await field(region, REASON).focus();
    await page.keyboard.type('checked');
    const target = field(region, leg.label);
    await target.focus();
    await expect(target, `E6 ${leg.name}: it holds focus before the decision starts`).toBeFocused();
    // A dispatched click starts the decision without moving the focus to Approve.
    await approve.dispatchEvent('click');
    await expect.poll(() => decideArrivals, { message: `E6 ${leg.name}: the decide POST reached the fixture` }).toBe(1);
    const { hold, attributes } = await sampleHold(page, target);
    await publish(testInfo, browser, `E6 ${leg.name}`, { hold, attributes });
    expect.soft(hold, `FOCUS E6 ${leg.name} hold: every sample is the field`).toEqual(hold.map(() => leg.label));
    await approve.focus();
    for (const step of [
      { label: LIFETIME, keys: ['9', 'ArrowDown'] }, { label: STANDING, keys: ['Space'] }, { label: REASON, keys: ['x'] },
    ]) {
      await page.keyboard.press('Shift+Tab');
      expect(await sampleFocus(page), `FOCUS E6 ${leg.name}: Shift+Tab reaches the field`).toBe(step.label);
      for (const key of step.keys) await page.keyboard.press(key);
    }
    await expect(field(region, LIFETIME)).toHaveValue('12');
    await expect(field(region, STANDING)).toBeChecked();
    await expect(field(region, REASON)).toHaveValue('checked');
    decideGate.resolve('gone');
    await expect(region.getByRole('alert'), `E6 ${leg.name}: the decision failed`).toContainText('no longer actionable');
    expect(await sampleFocus(page, HOLD_DWELL_MS), `FOCUS E6 ${leg.name}: the failed decision leaves the focus`).toBe(REASON);
    await page.keyboard.press('End');
    await page.keyboard.press('!');
    await expect(field(region, REASON)).toHaveValue('checked!');
    expect(isolation.deliveries.filter(delivery => DECIDE_REQUEST.test(delivery.key)).map(delivery => delivery.body))
      .toEqual([{ approve: true, reason: 'checked', grant_standing: true, standing_ttl_hours: 12 }]);
  });
}

for (const label of ['Approve', 'Deny']) {
  test(`E7 Bridge Approvals dialog: ${label} keeps focus when a queue read fails, a press sends nothing, and Escape still closes the dialog`, async ({ page, browser }, testInfo) => {
    anchor = QUEUE;
    const dialog = await openApprovals(page);
    const button = dialog.getByRole('button', { name: label, exact: true });
    await button.focus();
    await expect(button, `E7 ${label}: it holds focus before the read starts`).toBeFocused();
    const gate = await holdQueueRead(page, `E7 ${label}`);
    readsFail = true;
    gate.resolve();
    await expect(dialog.getByRole('status', { name: 'Capability requests status' }), `E7 ${label}: the read failed`).toContainText('Unavailable.');
    const { hold, attributes } = await sampleHold(page, button);
    await publish(testInfo, browser, `E7 ${label}`, { hold, attributes });
    expect.soft(hold, `FOCUS E7 ${label}: every sample is the button`).toEqual(hold.map(() => label));
    await page.keyboard.press('Enter');
    await expect(dialog.getByTestId('capability-request-card').getByRole('alert')).toHaveCount(0);
    expect(decideArrivals, `DECIDE E7 ${label}: the press sent nothing`).toBe(0);
    await page.keyboard.press('Escape');
    await expect(dialog, `E7 ${label}: Escape closed the dialog`).toHaveCount(0);
  });
}
>>>>>>> REPLACE
```

**FR-1.** `ui/e2e/capability-fulfilment-retry.spec.ts`, the button after a failed read:

```
<<<<<<< SEARCH
      await expect(dialog.getByRole('status', { name: 'Capability requests status' })).toContainText('current count unknown');
      await expect(retry).toBeEnabled();
=======
      await expect(dialog.getByRole('status', { name: 'Capability requests status' })).toContainText('current count unknown');
      // BF-1157 (#2034 F225): after a failed read the queue is unknown and the card refuses the press. This line expected an enabled
      // button, which has been false since the shared card (AD-1212). Playwright counts `aria-disabled` as disabled.
      await expect(retry).toBeDisabled();
>>>>>>> REPLACE
```

The spec's two other `toBeEnabled` lines (:141, 166) stay. FR-1 is expected to hold on the base and on the candidate, so it does not show the change; CP-1 and E7 do.

## 4. Tests

One new unit file, three changed unit tests, one extended browser spec and one corrected assertion in another (FR-1). In TA the card, its panel and the store are real. `fetch` answers the queue and the decision; any other request fails the case.

| Case | What it asserts | On the base |
|---|---|---|
| Q-1 | a held queue read: the reason is not disabled or read-only, keeps its focus and takes typing, and keeps it after the read; both buttons are busy | fails: disabled |
| Q-2 | a held queue read: Space makes the standing choice, the lifetime takes a new value, nothing is sent; after the read a press sends those values | fails: disabled |
| Q-3 | a failed read: the three fields keep their values and can be changed; after a good read a press sends them | fails: disabled |
| D-1 (3) the reason, the standing choice, the lifetime | a held decision that sent all three values: the field can be focused, is marked, and an attempt changes nothing; after a 503 the values are kept, the marks are gone and the same attempt works | fails: disabled |
| D-2 | a second card of the same request, while the first decides: its reason and its checkbox are held | fails: disabled |
| B-1 (2) Approve, Deny | a failed read: the button is not natively disabled, is marked, is not busy and keeps its focus; Enter and a click send nothing, read nothing and show no message; after a good read Enter sends one decision | fails: disabled |
| B-2 | the read that a decision makes first fails: nothing is sent, the card says so, Approve keeps its focus and is marked, and the reason can be changed | fails: disabled |
| R-1 | the policy is switched off with a choice made: checkbox and lifetime are natively disabled without a second mark, at rest and during a held denial | passes |
| W4 (changed) | after a failed read Deny keeps its focus and is marked; Enter and a click on it make no call and leave the earlier error as it is; a blocked Approve stays natively disabled and unmarked | fails: Deny disabled |
| CP-1 (2 runs, changed) | after a failed read Retry fulfilment is marked, not natively disabled, and a click makes no call and shows no message | fails: disabled |
| IC-1 (changed) | after a failed read the chat card's Approve is marked, not natively disabled, and Enter and a click make no call and show no message | fails: disabled |

The new file has 11 runs: 10 fail on the base, and R-1 passes there. The three changed tests have 4 runs, and all fail there.

**What only the browser shows.** jsdom keeps the focus on a disabled control. The blur, a focused field that becomes read-only, Shift+Tab over a disabled field, a refused arrow key in a read-only number and an Escape that no longer reaches the dialog belong to E5, E6 and E7.

| Browser test | On the base | On the candidate |
|---|---|---|
| E1, E2a, E2b, E3a, E3b, E4 | pass | pass |
| E5 (3): reason, standing choice, lifetime | fail: the samples are BODY | pass |
| E6 (2): reason, lifetime | fail: the samples are BODY, because the field is disabled when the decision starts, and the first Shift+Tab does not reach the lifetime | pass |
| E7 (2): Approve, Deny | fail: the samples are BODY | pass |
| `capability-fulfilment-retry` (2) | without FR-1 both fail at :152; with FR-1 expected to pass (section 7 decides) | with FR-1 expected to pass (section 7 decides) |

**Held answers.** Each is `planned` until the page asks for it, then `held`, then `answered`. The teardown unmounts, settles every one with a refusal, also after a failed assertion, and waits until none is `held` and no decision runs. R-1 leaves its answer to the teardown. In the browser spec the teardown answers the held decision and the held read (ES-7).

**TA-1.** New file `ui/src/components/capability/__tests__/CapabilityRequestCard.fields.bf1157.test.tsx`:

```tsx
/** BF-1157 (#2034 F225): the request card's fields hold still only while a decision on the request runs, and a failed read
 * leaves its buttons focusable. The card, its panel and the store are real; `fetch` answers the queue and the decision, and
 * any other request fails the case. jsdom keeps focus on a disabled control, so the blur itself is shown only by
 * `ui/e2e/bf1064-pending-focus.spec.ts` (E5 to E7). */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { CapabilityApprovalView } from '../../../store/types';
import { useSettingsStore } from '../../../store/useSettingsStore';
import { useStore } from '../../../store/useStore';
import CapabilityRequestPanel from '../CapabilityRequestPanel';

type User = ReturnType<typeof userEvent.setup>;
type Reply = () => Response | Promise<Response>;

/** An answer that waits until `settle` is called. */
interface HeldReply {
  state: 'planned' | 'held' | 'answered';
  reply: Reply;
  settle: (response: Response) => void;
}

const ID = '9ab01eb5-4a9b-4df6-986d-b479191355d8';
const ROW: CapabilityApprovalView = {
  id: ID, agent_id: 'agent-a', kind: 'action', target: 'browser.click', rationale: 'Review this exact action', created_at: 10,
  work_item_id: null, status: 'pending', decided_at: null, decided_by: '', decision_reason: '', can_retry_fulfilment: false,
  payload: {
    tool_id: 'browser', action: 'click', params: { selector: '#send' }, scope_key: 'example.test', session_id: null, thread_id: 'thread-a',
  },
};
const SENT = { reason: 'seen', standing: true, lifetime: '6' };
const SENT_BODY = { approve: true, reason: 'seen', grant_standing: true, standing_ttl_hours: 6 };

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });
const queue = (): Response => json({ view: 'actionable', requests: [ROW] });
const refusal = (): Response => json({ detail: 'down' }, 503);
const decided = (status: 'approved' | 'denied') => (): Response => json({
  request: { ...ROW, status, decided_at: 20, decided_by: 'captain' }, fulfilled: false,
});

/** What the next queue reads and decisions are answered with. */
let read: Reply = queue;
let decide: Reply = decided('approved');
let reads = 0;
let posted: unknown[] = [];
let heldReplies: HeldReply[] = [];
let unexpected: string[] = [];

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key === 'GET /api/capability-requests/actionable') {
    reads += 1;
    return read();
  }
  if (key === `POST /api/capability-requests/${ID}/decide`) {
    posted.push(JSON.parse(String(init?.body)));
    return decide();
  }
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

function hold(): HeldReply {
  let settle: (response: Response) => void = () => {};
  const response = new Promise<Response>((resolve) => { settle = resolve; });
  const held: HeldReply = {
    state: 'planned',
    reply: async () => {
      held.state = 'held';
      const value = await response;
      held.state = 'answered';
      return value;
    },
    settle,
  };
  heldReplies.push(held);
  return held;
}

function policy(enabled: boolean): void {
  useSettingsStore.setState({ loaded: true, loading: false, snapshot: {
    config: { approval_inbox: {
      standing_rules_enabled: enabled, standing_rule_max_ttl_hours: 12, standing_rule_default_ttl_hours: 24,
    } },
    secret_present: {}, sections: [], domain_counts: {}, domain_order: [], section_count: 0, config_path: '', uptime_seconds: 0, csrf_token: '',
  } });
}

const refresh = (): Promise<void> => useStore.getState().refreshPendingApprovals({ queues: ['capability'] });
const reason = (): HTMLInputElement => screen.getByRole<HTMLInputElement>('textbox', { name: 'decision reason' });
const standing = (): HTMLInputElement => screen.getByRole<HTMLInputElement>('checkbox', { name: 'Grant standing approval' });
const lifetime = (): HTMLInputElement => screen.getByRole<HTMLInputElement>('spinbutton', { name: 'Standing lifetime in hours' });
const button = (name: string): HTMLElement => screen.getByRole('button', { name });
const values = (): { reason: string; standing: boolean; lifetime: string | null } => ({
  reason: reason().value, standing: standing().checked,
  lifetime: screen.queryByRole<HTMLInputElement>('spinbutton')?.value ?? null,
});

/** The panel, once or on two surfaces, over a queue that was read and holds the request. */
async function mount(surfaces = 1): Promise<void> {
  await refresh();
  render(<>{Array.from({ length: surfaces }, (_, index) => <CapabilityRequestPanel key={index} hosted />)}</>);
  expect(screen.getAllByTestId('capability-request-card')).toHaveLength(surfaces);
}

function grant(hours: string): void {
  fireEvent.click(standing());
  fireEvent.change(lifetime(), { target: { value: hours } });
}

/** Starts a queue read that is not a decision's, as a poll does. */
function startRead(): Promise<void> {
  let done: Promise<void> = Promise.resolve();
  act(() => { done = refresh(); });
  expect(useStore.getState().approvalResources.capability.refreshing).toBe(true);
  expect(useStore.getState().capabilityDecidingIds.size).toBe(0);
  return done;
}

async function failRead(): Promise<void> {
  read = refusal;
  await act(async () => { await refresh(); });
  expect(useStore.getState().approvalResources.capability.status).toBe('unavailable');
  expect(screen.getByText(/Request state is unknown or stale/)).toBeTruthy();
}

async function goodRead(): Promise<void> {
  read = queue;
  await act(async () => { await refresh(); });
  expect(useStore.getState().approvalResources.capability.status).toBe('ready');
}

/** Focusable and marked disabled, but not busy: a failed read. */
function refused(control: HTMLElement): void {
  expect(control).not.toBeDisabled();
  expect(control).toHaveAttribute('aria-disabled', 'true');
  expect(control).not.toHaveAttribute('aria-busy');
}

beforeEach(() => {
  read = queue;
  decide = decided('approved');
  reads = 0;
  posted = [];
  heldReplies = [];
  unexpected = [];
  useStore.setState(useStore.getInitialState(), true);
  policy(true);
  vi.stubGlobal('fetch', vi.fn(network));
  // The store warns once for each failed queue read, which three cases plan. Every other warning stays visible.
  const warn = console.warn.bind(console);
  vi.spyOn(console, 'warn').mockImplementation((...data: unknown[]) => {
    if (data[0] !== 'Approval capability queue read failed; retaining last-known rows and bounding retries') warn(...data);
  });
});

afterEach(async () => {
  cleanup();
  // Also after a failed assertion: no held answer stays open.
  for (const held of heldReplies) held.settle(refusal());
  try {
    await vi.waitFor(() => {
      expect(heldReplies.map((held) => held.state)).not.toContain('held');
      expect(useStore.getState().capabilityDecidingIds.size).toBe(0);
    });
  } finally {
    useStore.getState().cancelPendingApprovals();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    useStore.setState(useStore.getInitialState(), true);
    useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  }
  expect(unexpected).toEqual([]);
});

describe('BF-1157: a queue read leaves the fields to the Captain', () => {
  it('Q-1 the reason takes typing while a queue read runs', async () => {
    const user = userEvent.setup();
    await mount();
    await user.type(reason(), 'seen');
    const held = hold();
    read = held.reply;
    const done = startRead();
    expect(held.state).toBe('held');

    expect(reason()).not.toBeDisabled();
    expect(reason()).not.toHaveAttribute('readonly');
    expect(reason()).toHaveFocus();
    for (const name of ['Approve', 'Deny']) expect(button(name)).toHaveAttribute('aria-busy', 'true');
    await user.keyboard(' twice');
    expect(reason()).toHaveValue('seen twice');

    await act(async () => { held.settle(queue()); await done; });
    expect(reason()).toHaveValue('seen twice');
    expect(reason()).toHaveFocus();
  });

  it('Q-2 the standing choice and its lifetime can be changed while a queue read runs, and a later press sends them', async () => {
    const user = userEvent.setup();
    await mount();
    const held = hold();
    read = held.reply;
    const done = startRead();

    expect(standing()).not.toBeDisabled();
    expect(standing()).not.toHaveAttribute('aria-disabled');
    standing().focus();
    await user.keyboard(' ');
    expect(standing()).toBeChecked();
    expect(standing()).toHaveFocus();
    expect(lifetime()).not.toBeDisabled();
    expect(lifetime()).not.toHaveAttribute('readonly');
    await user.clear(lifetime());
    await user.type(lifetime(), '3');
    expect(lifetime()).toHaveValue(3);
    expect(posted).toEqual([]);

    read = queue;
    await act(async () => { held.settle(queue()); await done; });
    await user.click(button('Approve'));
    await waitFor(() => expect(posted).toEqual([{ approve: true, reason: '', grant_standing: true, standing_ttl_hours: 3 }]));
    await waitFor(() => expect(screen.queryByTestId('capability-request-card')).toBeNull());
  });

  it('Q-3 the three fields can be changed after a failed read, and a press after a good one sends them', async () => {
    const user = userEvent.setup();
    await mount();
    grant('6');
    await user.type(reason(), 'seen');
    await failRead();

    expect(values()).toEqual(SENT);
    for (const control of [reason(), standing(), lifetime()]) {
      expect(control).not.toBeDisabled();
      expect(control).not.toHaveAttribute('readonly');
      expect(control).not.toHaveAttribute('aria-disabled');
    }
    expect(reason()).toHaveFocus();
    await user.keyboard(' twice');
    await user.click(standing());
    expect(values()).toEqual({ reason: 'seen twice', standing: false, lifetime: null });
    await user.click(standing());
    expect(values()).toEqual({ reason: 'seen twice', standing: true, lifetime: '6' });
    await user.clear(lifetime());
    await user.type(lifetime(), '3');
    expect(values()).toEqual({ reason: 'seen twice', standing: true, lifetime: '3' });

    await goodRead();
    await user.click(button('Approve'));
    await waitFor(() => expect(posted).toEqual([
      { approve: true, reason: 'seen twice', grant_standing: true, standing_ttl_hours: 3 },
    ]));
    await waitFor(() => expect(screen.queryByTestId('capability-request-card')).toBeNull());
  });
});

describe('BF-1157: a decision holds the fields', () => {
  it.each<{ name: string; field: () => HTMLInputElement; marks: string[]; change: (user: User) => Promise<void>; changed: object }>([
    {
      name: 'the reason', field: reason, marks: ['readonly'],
      change: (user) => user.type(reason(), '!'), changed: { ...SENT, reason: 'seen!' },
    },
    {
      name: 'the standing choice', field: standing, marks: ['aria-disabled', 'aria-busy'],
      change: (user) => user.click(standing()), changed: { ...SENT, standing: false, lifetime: null },
    },
    {
      name: 'the lifetime', field: lifetime, marks: ['readonly'],
      change: (user) => user.type(lifetime(), '{Backspace}9'), changed: { ...SENT, lifetime: '9' },
    },
  ])('D-1 [$name] can be focused but not changed until the decision ends', async ({ field, marks, change, changed }) => {
    const user = userEvent.setup();
    const held = hold();
    decide = held.reply;
    await mount();
    grant('6');
    await user.type(reason(), 'seen');
    button('Approve').focus();
    await user.keyboard('{Enter}');
    await waitFor(() => expect(held.state).toBe('held'));
    expect(posted).toEqual([SENT_BODY]);

    expect(field()).not.toBeDisabled();
    for (const mark of marks) expect(field()).toHaveAttribute(mark);
    await change(user);
    expect(field()).toHaveFocus();
    expect(values()).toEqual(SENT);

    await act(async () => { held.settle(refusal()); });
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('decision failed (503)'));
    expect(values()).toEqual(SENT);
    expect(field()).toHaveFocus();
    for (const mark of marks) expect(field()).not.toHaveAttribute(mark);
    await change(user);
    expect(values()).toEqual(changed);
    expect(posted).toHaveLength(1);
  });

  it('D-2 a second surface holds its fields while the first one decides', async () => {
    const user = userEvent.setup();
    const held = hold();
    decide = held.reply;
    await mount(2);
    const [first, second] = screen.getAllByTestId('capability-request-card').map((card) => within(card));
    await user.click(first.getByRole('button', { name: 'Approve' }));
    await waitFor(() => expect(held.state).toBe('held'));

    const otherReason = second.getByRole('textbox', { name: 'decision reason' });
    const otherChoice = second.getByRole('checkbox', { name: 'Grant standing approval' });
    expect(otherReason).not.toBeDisabled();
    expect(otherReason).toHaveAttribute('readonly');
    await user.type(otherReason, 'x');
    expect(otherReason).toHaveValue('');
    expect(otherChoice).not.toBeDisabled();
    expect(otherChoice).toHaveAttribute('aria-disabled', 'true');
    await user.click(otherChoice);
    expect(otherChoice).not.toBeChecked();

    await act(async () => { held.settle(decided('approved')()); });
    await waitFor(() => expect(screen.queryByTestId('capability-request-card')).toBeNull());
    expect(posted).toHaveLength(1);
  });

  it('R-1 a policy that is off still disables the choice and its lifetime natively, also during a decision', async () => {
    const user = userEvent.setup();
    const held = hold();
    decide = held.reply;
    await mount();
    grant('6');
    await user.type(reason(), 'seen');
    act(() => policy(false));
    const natively = (): void => {
      for (const control of [standing(), lifetime()]) {
        expect(control).toBeDisabled();
        expect(control).not.toHaveAttribute('aria-disabled');
        expect(control).not.toHaveAttribute('aria-busy');
      }
    };
    natively();
    await user.click(button('Deny'));
    await waitFor(() => expect(held.state).toBe('held')); // the teardown answers it
    natively();
    expect(posted).toEqual([{ approve: false, reason: 'seen' }]);
  });
});

describe('BF-1157: a failed read leaves the buttons focusable', () => {
  it.each([
    { name: 'Approve', status: 'approved', body: { approve: true, reason: 'seen' } },
    { name: 'Deny', status: 'denied', body: { approve: false, reason: 'seen' } },
  ] as const)('B-1 [$name] keeps its focus and refuses the press until a read succeeds', async ({ name, status, body }) => {
    const user = userEvent.setup();
    decide = decided(status);
    await mount();
    await user.type(reason(), 'seen');
    button(name).focus();
    await failRead();

    refused(button(name));
    expect(button(name)).toHaveFocus();
    const before = reads;
    await user.keyboard('{Enter}');
    await user.click(button(name));
    expect(screen.queryByRole('alert')).toBeNull();
    expect(reads).toBe(before);
    expect(posted).toEqual([]);

    await goodRead();
    expect(button(name)).not.toHaveAttribute('aria-disabled');
    expect(button(name)).toHaveFocus();
    await user.keyboard('{Enter}');
    await waitFor(() => expect(posted).toEqual([body]));
    await waitFor(() => expect(screen.queryByTestId('capability-request-card')).toBeNull());
  });

  it('B-2 the read that a decision makes first fails: nothing is sent and Approve keeps its focus', async () => {
    const user = userEvent.setup();
    await mount();
    await user.type(reason(), 'seen');
    button('Approve').focus();
    read = refusal;
    await user.keyboard('{Enter}');
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('not confirmed by a fresh read'));

    expect(posted).toEqual([]);
    refused(button('Approve'));
    expect(button('Approve')).toHaveFocus();
    await user.type(reason(), '!');
    expect(reason()).toHaveValue('seen!');
  });
});
```

## 5. Enumeration

**Readers of `waiting`:** RC:154. **Of `standingDisabled`:** RC:160, 177. **Of `unavailable`:** RC:189, 197. All three constants go. `known` keeps its readers at RC:120 and 152 and gains three (RC-2, RC-6, RC-7).
**Hosts of the card:** `CapabilityRequestPanel.tsx:47` (the Approvals dialog and the standalone panel), `ServiceRecord.tsx:297`, `InlineCapabilityApproval.tsx:44`. None passes or reads anything that changes.
**Other components with the same fields:** none. The skill request card has its own reason field with the same accessible name and its own defect (section 9).
**`?raw` guards:** no test names RC. `singleEntry.guard.ad1308.test.ts` reads every production source by a glob, for names that this change does not use.

**Every unit assertion on a control of this card's state** (`toBeDisabled`, `toBeEnabled`, `disabled`, `aria-*`, `readOnly` over the suites below):

| Place | What it pins | A failed queue read or a decision in its state | Now |
|---|---|---|---|
| AW:182, 237 | the checkbox at rest: uninspectable payload, unusable policy | none | unchanged |
| AW:148 | the checkbox at rest, enabled | none | unchanged |
| AW:181, 224 | Approve blocked natively at rest | none | unchanged |
| AW:885-886 | Approve blocked natively, not busy | a decision runs | unchanged |
| AW:102-103, 120, 147, 260, IC:85 | Approve, and at 103 Deny, enabled at rest | none | unchanged |
| AW:183, 225 | Deny enabled beside a blocked Approve | none | unchanged |
| AW:227, 239 | Approve enabled: the choice cleared; an unusable policy with no choice made | none (at 239 one leg fails the settings read, not the queue read) | unchanged |
| CP:68, 531, 604, 724, 811, `ApprovalsInBridge:181` | Retry fulfilment enabled | none: the decision or the read before it has ended well | unchanged |
| CP:455 | Retry fulfilment enabled | the failed read has been followed by a good one | unchanged |
| CP:687, 696, 784-785 | Approve enabled, and at 785 unmarked | the decision has failed, and the read after it was good | unchanged |
| AW:793-795, IC:167-169, CP:776-778, `ServiceRecord.access.ad1312s4:126-128` | pending buttons | a decision or a read runs | unchanged |
| AW:279, 822, 843, 863, 888, `ApprovalsKeyboard.bf724:277`, `ServiceRecord.access.ad1312s4:288, 364` | the focus on Approve or Deny | at rest, or a decision or a read runs | unchanged |
| AW:892-897 | both buttons after a failed read | a failed read, after a failed decision | AW-1, AW-2 |
| CP:445 | Retry fulfilment after a failed read | a failed read | CP-1 |
| IC:155 | the chat's Approve after a failed read | a failed read | IC-1 |

`toBeEnabled` reads the native attribute only (`@testing-library/jest-dom`, `isElementDisabled`), and this change adds no native `disabled`. So none of the enabled lines can turn red with it.

**One more consumer:** `ui/src/components/bridge/__tests__/BridgeFaults.test.tsx` mounts the real Approvals dialog (:527) and presses the real Approve (:556), with a Python backend behind it. It is not in Runs A, B1 or B2. The whole UI suite in the Host free row and CI's UI test job cover it. Its own disabled lines (:309, 313) are the fault list's pager, and those of `BridgeFaults.resolution.bf1010` are the fault dialog's own controls.

No unit test pins the reason or the lifetime as disabled or read-only, and none pins the checkbox during a read or a decision.

**E2e census:**

| Spec | What it does with the card | Edit |
|---|---|---|
| `bf1064-pending-focus` | E1 to E4, and the report-only leg on the reason | ES-1 to ES-11 |
| `approval-ui.spec.ts:235` | expects Approve disabled after a failed read. Playwright 1.60 counts `aria-disabled` as disabled (`playwright-core/lib/coreBundle.js`, `getAriaDisabled`) | none |
| `approval-ui.spec.ts:243` | Approve enabled after a good read followed the failed one | none |
| `approval-ui.spec.ts:372, 378, 380, 382, 479, 484-485, 487, 489, 541, 574-576` | the checkbox, Approve, Retry fulfilment and Deny at rest, enabled or natively disabled | none |
| `approval-ui.spec.ts:604-606` | Tab goes from Approve to Deny at rest | none |
| `approval-ui.spec.ts:194-195, 276-277, 301-302` | makes the choice and fills the lifetime at rest | none |
| `capability-fulfilment-retry.spec.ts:141, 145, 166` | Retry fulfilment enabled at rest, after the approval and after the reload; no reason field for an approved request | none |
| `capability-fulfilment-retry.spec.ts:152` | expects Retry fulfilment enabled after a failed read: false on the base and on the candidate | FR-1 |
| `ad1312s4-administration`, `ad1202-bridge-shell`, `ad1202-bridge-stations` | their queue holds a request; none reads a control of the card (the Approve of `ad1202-bridge-stations:271` is a task's) | none |
| the other specs that answer the queue's route | answer an empty queue | none |

CI does not run Playwright.

## 6. Mutation table

17 rows, all in RC. Each `old` is a part of one line. It occurs once in the final file, also without its leading and trailing spaces. "(none)" removes it. A case named without a bracket means every run of that case. A label in brackets is as Vitest 4.1.12 prints it: a `$name` string stands in single quotes. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | RC | `const decisionRunning = busy \|\| sharedBusy;` | `const decisionRunning = busy;` | D-2 |
| 2 | RC | `if (!expected \|\| deciding.current \|\| !known) return;` | `if (!expected \|\| deciding.current) return;` | B-1 |
| 3 | RC | `value={reason} readOnly={decisionRunning}` | `value={reason}` | D-1 ['the reason'], D-2 |
| 4 | RC | `value={reason} readOnly={decisionRunning}` | `value={reason} readOnly={decisionRunning \|\| !known}` | Q-1, Q-3 |
| 5 | RC | `if (standingHeld) return;` | (none) | D-1 ['the standing choice'], D-2 |
| 6 | RC | `aria-disabled={standingHeld \|\| undefined} aria-busy={standingHeld \|\| undefined}` | (none) | D-1 ['the standing choice'], D-2 |
| 7 | RC | `const standingHeld = decisionRunning && !standingBlocked;` | `const standingHeld = decisionRunning;` | R-1 |
| 8 | RC | `checked={selected} disabled={standingBlocked}` | `checked={selected} disabled={standingBlocked \|\| !known}` | Q-2, Q-3 |
| 9 | RC | `checked={selected} disabled={standingBlocked}` | `checked={selected}` | R-1 |
| 10 | RC | `disabled={standingBlocked} readOnly={decisionRunning}` | `disabled={standingBlocked}` | D-1 ['the lifetime'] |
| 11 | RC | `disabled={standingBlocked} readOnly={decisionRunning}` | `readOnly={decisionRunning}` | R-1 |
| 12 | RC | `disabled={standingBlocked} readOnly={decisionRunning}` | `disabled={standingBlocked \|\| !known} readOnly={decisionRunning}` | Q-2, Q-3 |
| 13 | RC | `disabled={approveBlocked} aria-disabled={(!known && !approveBlocked) \|\| undefined}` | `disabled={approveBlocked \|\| !known}` | B-1 ['Approve'], B-2 |
| 14 | RC | `disabled={approveBlocked} aria-disabled={(!known && !approveBlocked) \|\| undefined}` | `disabled={approveBlocked}` | B-1 ['Approve'], B-2, CP-1, IC-1 |
| 15 | RC | `aria-disabled={(!known && !approveBlocked) \|\| undefined}` | `aria-disabled={!known \|\| undefined}` | W4 |
| 16 | RC | `pending={inFlight} aria-disabled={!known \|\| undefined}` | `pending={inFlight} disabled={!known}` | B-1 ['Deny'], W4 |
| 17 | RC | `pending={inFlight} aria-disabled={!known \|\| undefined}` | `pending={inFlight}` | B-1 ['Deny'], W4 |

- In this table `\|` stands for `|`. The checker reads the cells without the backslash.
- Dropping `busy ||` from `decisionRunning` has no row. The store marks the request in the same call, before its first wait (ST:2841-2844), and BF-1064's campaign found that change equivalent.
- The blur has no row. The base run of E5, E6 and E7 is its evidence.

The campaign runs once, on the reviewed tree. Its baseline is TA, AW, CP and IC. Every row runs all four. Record the base tree and the sha256 of RC.

## 7. Milestones

One Builder delegation, about 15 tool calls; stop and report at 40. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free: no gate of either lane runs, and the other lane has not asked for a quiet host.

**Before M1,** the orchestrator:

1. **Re-anchors.** Run `git diff --stat c4fd2a73d origin/main --` over every file of the short names. Empty, or only BF-1155's one route line in ES and its blocks in ST: go on. Any other hunk goes to the Architect. Repeat the searches of section 5 and of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of each file that the blocks produce.
3. **Runs the browser spec on the base:** ES as the blocks leave it, over the base's RC, in a scratch tree. In `ui/`: `npx playwright test -c playwright.bf1064.config.ts --workers=1`. Port 5225 must be free. Expected: 6 passed, 7 failed (section 4). It also runs `approval-ui`, `capability-fulfilment-retry` and `ad1312s4-administration` on the base, each with its own configuration. `capability-fulfilment-retry` uses the default `playwright.config.ts`. Port 5173 must be free: that configuration reuses a server that already runs there, which could serve another tree. This spec runs twice on the base, without FR-1 and with it. BF-1064's Build notes record four `approval-ui` tests that fail on every base.
4. **Applies all blocks** in a scratch tree and runs `npx tsc -b`, the red table (M1) and the green table (M2). `npx playwright test -c playwright.bf1064.config.ts --list` must name 13 tests. It also runs the type check of ES and the cleanup check, both below. On the green tree it also runs R-1 once without the teardown's `for` line: it must fail. A type message or a count that differs goes to the Architect before the Builder starts.
5. **Measures the base counts** and the `not wrapped in act` lines of each file of Runs B1 and B2, and the whole suite's base.

**The type check of ES.** `npx tsc -b` does not check ES, because `ui/tsconfig.json:21` includes only `src`, and Playwright's list does not type-check it. In the scratch tree, write `ui/tsconfig.bf1157-e2e.json`. It is a scratch file and is never staged:

```json
{
  "extends": "./tsconfig.json",
  "compilerOptions": { "lib": ["ES2021", "DOM", "DOM.Iterable"], "types": ["vite/client", "node"] },
  "include": ["e2e/bf1064-pending-focus.spec.ts"]
}
```

It keeps `strict`, and it takes in what ES imports. ES calls `replaceAll` and imports `node:` modules, which is why `lib` and `types` differ. In `ui/`, run `npx tsc --noEmit -p tsconfig.bf1157-e2e.json` once with the base's ES and once with the candidate's. The candidate must show no type message that the base's ES does not show, compared by file, code and text, not by line. A new message, or a command that cannot run at all, goes to the Architect.

**The cleanup check (F227).** In the scratch tree, for this check only, make E4 throw right after its `holdQueueRead` line, and make `queueAnswer` print a line right after `await gate.promise;`. Run `npx playwright test -c playwright.bf1064.config.ts --workers=1 -g "E4 Service Record poll"`. The test fails by the throw, and the line must be printed. Then put ES-7's line back to `queueGate?.resolve();` and run it again: the line must not be printed. Undo all three edits.

| Run | Files |
|---|---|
| A (1) | TA |
| B1 (3) | AW, CP, IC |
| B2 (8) | `CapabilityRequestCard.ad1347`, `CapabilityRequestCard.bf887`, `ApprovalReconciliation.bf723`, `ApprovalsInBridge`, `ApprovalsKeyboard.bf724`, `ApprovalPanels.bf710`, `App.bf710`, `ServiceRecord.access.ad1312s4` |

The names of B2 are unique file stems under `ui/src`. Each run is guarded: one worker, the lane's memory cap and time limit. AW starts Python for its boundary cases, so it needs the repository's interpreter.

**Counts, to be measured.** I counted only the lines that begin a case in each file. A table case counts once there, so these are lower bounds, in the order of the table above:

| Run | On the base | After M2 |
|---|---|---|
| A | new file | 11 |
| B1 | 49, 30, 12 | as measured on the base |
| B2 | 1, 4, 15, 30, 19, 7, 10, 9 | as measured on the base |

Count the act lines by the `stderr | <file>` headers of `--reporter=verbose`. TA is expected to read 0. A rise in B1 or B2 goes to the Architect. TA silences the store's own warning for a failed read, which three of its cases plan; silence nothing else.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1, AW-1, AW-2, CP-1, IC-1 on the base; Runs A and B1 | A: 11 run, 10 fail, R-1 passes. B1: W4, CP's retained-rows test (2 runs) and IC's failed-read test fail; the rest pass |
| M2 | RC-1 to RC-7, ES-1 to ES-11, FR-1; Runs A, B1 and B2 | A 11; B1 and B2 as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the type check of ES, the whole UI suite, the campaign, the four browser specs on the candidate | exit 0; no type message that the base's ES does not show; section 12's counts; 17 rows killed; `bf1064-pending-focus` 13 passed; `approval-ui` and `ad1312s4-administration` as on the base; `capability-fulfilment-retry` by its own table below |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

**The browser result.** The first line that fits decides it.

| | Result | Then |
|---|---|---|
| 1 | a read was denied, a page error, or a timeout before a held request arrived | the harness is wrong. Repair it and run again |
| 2 | on the base, a run of E5, E6 or E7 passes, or one of E1 to E4 fails | stop. The premise goes back to the Architect |
| 3 | on the candidate, any of the 13 fails | stop. The finding goes to the Architect |
| 4 | as section 4 says | go on |

**`capability-fulfilment-retry`** (2 tests, pointer and keyboard). First rule out the server and the port. Then the first line that fits decides. The lines after :152 have not been reached since AD-1212, so what they give is not known.

| | Base without FR-1 | With FR-1 | Then |
|---|---|---|---|
| 1 | a test passes, or fails at another line than :152 | any | stop. FR-1's premise goes back to the Architect |
| 2 | both fail at :152 | 2 passed on the base and on the candidate | go on |
| 3 | both fail at :152 | the same tests fail at the same line on both trees, after FR-1's assertion | an older defect of the spec. Record it as a row on #2034, do not edit the spec further, and go on |
| 4 | both fail at :152 | anything else | stop. The finding goes to the Architect |

## 8. What does not change

- The vessel, the queue read, its schedule and its time limit.
- The decision requests, their bodies and their answers, and the store.
- BT, and what a pending button does.
- BF-1064's rule for a decision or a read in flight, and its focus targets when a request leaves.
- When Approve is natively disabled for a payload or a standing choice.
- The card's texts and layout.
- The three hosts, and the source and test files of BF-1153 to BF-1156 but ES.

## 9. Follow-ups (not here)

All by reading. Search for duplicates before filing.

**Closed by this change,** after the merge: F225 on #2034. F227 there (comment `7724918069`: the spec's cleanup cannot release a queue read that is already held) is addressed by ES-7 and ES-8. It closes only if section 7's cleanup check shows that the cleanup works. It is already filed; do not file it again.

**New rows for #2034:**

- **The skill request card drops the focus while it decides** (P3, ordinary reach, pre-existing). Its reason field and both its buttons are natively disabled by `busy` (`ui/src/components/skill/SkillRequestPanel.tsx:161, 179, 192`). In the Approvals dialog, Escape then no longer reaches the dialog's close handler, and Tab is no longer held inside the dialog.
- **On the desktop, a printable key pressed without Ctrl, Alt or Meta while the focus is on the page opens a closed command line, also behind an open dialog** (P3, ordinary reach, pre-existing). `App.tsx:55-64` does not ask whether a dialog is open.
- **A control that leaves the request card while it has the focus drops it to the page** (P4). When another surface approves a request that then waits for its fulfilment, the reason, the checkbox and Deny are removed (RC:154, 157, 196) and the card stays, so `onRetired` is not called.

**For the main lane (vessel):** none.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. The presses that reach `decideCapabilityRequest` are the same set as on the base: none while a decision or a read runs, none while the queue is not known, none while Approve is blocked.
2. No field becomes natively disabled because of a queue read, a failed read or a decision.
3. While a decision on the request runs, on this card or on another, no user input changes the three values. The body holds the values that the accepted press took for its action, after the store's normalisation (section 1).
4. The values and the focus are kept after a failed decision, a failed read and a good read, as long as the control is still in the card and rule 4 does not disable it.
5. A control that is natively disabled carries neither `aria-disabled` nor `aria-busy`. A button that is pending carries both.
6. `waiting`, `standingDisabled` and `unavailable` have no reader left, and nothing else became unused.
7. Each changed unit test says why inline, and none is weaker than before: each presses the control after the failed read and asserts that no call goes out and that the card's feedback is unchanged. FR-1 also says why inline. It changes one assertion and presses nothing.
8. ES answers every held request in its teardown, denies no read on the candidate, and shows in E5, E6 and E7 the defect on the base.
9. Each `old` of section 6 occurs once in RC, and each `new` compiles under `strict`.
10. The Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1157, claimed on #2173 (`8176864232`). The Architect found no other use in the commit subjects of all refs, in the tree or in an issue's title on 2026-12-28. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree. Give the Chromium version, the samples of E5, E6 and E7 on the base, and both results of the cleanup check.
- **F227:** tick it on #2034 only with the cleanup check's two results. If the check does not show that the cleanup works, leave F227 open and leave its sentences out of DECISIONS, PROGRESS and the pull request's text.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1157 -- the request card's fields hold still only while a decision runs, and a failed read leaves its buttons focusable (<date>, #2034 F225)
- **The rule for the fields.** While a decision on the request runs, on this surface or on another and whatever the queue's state, the reason and the lifetime are read-only and the standing checkbox carries the shared pending marks and ignores a press. When none runs, a queue read and a failed one leave the fields to the Captain: nothing sends them until a press is accepted, and that press takes its own copy of what its action sends.
- **The rule for a failed read.** This changes BF-1064 for one of its three at-rest reasons. After a failed or stale read, when no decision on the request runs, Approve, Retry fulfilment and Deny are `aria-disabled` and refuse the press, instead of natively disabled.
- **What comes first.** The native reasons, in every state. An ordinary action's uninspectable payload and an invalid standing choice still disable Approve natively. An uninspectable payload and an unusable policy still disable the checkbox and the lifetime natively. With no standing choice made, an unusable policy leaves Approve as it is.
- **Why.** A focused control that becomes natively disabled drops its focus to the page. On the desktop the next printable key pressed without Ctrl, Alt or Meta then opens a closed command line. In the Approvals dialog Escape no longer reaches the close handler, and Tab is no longer held inside the dialog. A poll does that to a Captain who is typing a reason.
- **What still drops the focus.** A control that leaves the card, and one that becomes natively disabled for a payload or a policy.
- **Rejected.** Holding the fields during a read (it would swallow what is typed and guards nothing), moving the focus after a failed read, and a new state in the shared button.
- **Also repaired.** The cleanup of `ui/e2e/bf1064-pending-focus.spec.ts` answers a queue read that is already held (#2034 F227).
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers.
  - Heading: `**BF-1157 (<date>), #2034 -- the request card's fields and buttons keep their focus through a queue read, a decision and a failed read.**`
  - The ledger reads a status word in the first 120 characters of a heading (`scripts/gen_ad_ledger.py:137-150`). Neither heading holds one, by reading; the orchestrator runs the word search on both before the commit.
  - Its text keeps the qualifications of the DECISIONS entry: which reason comes first, what Escape and Tab lose, when the command line opens, and what a press takes. Change also names F227, under the condition above.
  - Remaining: the three new rows of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request, one gate, anchored on #2034. Title: `HXI: the request card keeps the keyboard focus while the queue is read, while a decision runs and after a read that failed`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1157: the request card's fields and buttons keep their focus through a read, a decision and a failed read (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1157 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - A queue read no longer interrupts the typing of a reason, the standing choice or its lifetime. Before, the focus dropped to the page, and on the desktop the next printable key pressed without Ctrl, Alt or Meta opened a closed command line.
  - While a decision on the request runs, on any surface, the fields that the card shows can be reached but not changed. The payload or the standing policy can still disable the standing choice and its lifetime.
  - After a failed read, when no decision on the request runs, Approve, Retry fulfilment and Deny keep the focus and refuse the press until a read succeeds. Approve is still disabled for an ordinary action's payload that cannot be inspected and for an invalid standing choice. In the Approvals dialog, a button that keeps the focus lets Escape close the dialog and keeps Tab inside it.
  - What still drops the focus: a control that leaves the card, and one that is disabled because of the payload or the standing policy.
  - The cleanup of the browser spec now answers a queue read that is already held (F227).
  - One assertion of `capability-fulfilment-retry.spec.ts` expected Retry fulfilment to be enabled after a failed read. That has been false since the shared request card, and the line now expects it disabled.
  - The measurement: the Chromium version, and what E5, E6 and E7 sampled on the base and on the candidate.
- `npx tsc -b`, and the whole UI suite on the candidate:

  | Base | Files | Passed | Skipped |
  |---|---|---|---|
  | this tree | **609** | **7,509** | 1 |
  | with BF-1153 to BF-1156 (calculated) | 615 | 7,590 | 1 |

  If the measured base differs, add 1 file and 11 passed to it.

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel:

1. With a request that waits for a decision, so that its card shows the reason, open the Approvals dialog and type a reason slowly for more than 10 s. The text goes on, and no command line opens behind the dialog.
2. During a planned restart: with the dialog open, no decision running and the focus on an Approve that is available, wait until the queue reads "Unavailable." Escape still closes the dialog.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its tables say, on the base and on the candidate, in the unit suites and in Chromium, except `capability-fulfilment-retry`, which criterion 4 and section 7's table decide.
2. All 17 mutation rows are killed.
3. `npx tsc -b` exits 0, section 7's type check of ES shows no message that the base's ES does not show, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. `approval-ui` and `ad1312s4-administration` show no change against the base. `capability-fulfilment-retry` ends in line 2 or 3 of its table in section 7.
5. `waiting`, `standingDisabled` and `unavailable` no longer occur in RC as names.
6. No file changes but those of sections 3, 4 and 11.
7. The ledger check exits 0.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.**
- BF-1064 made the buttons pending, measured the blur and left the fields on purpose (its sections 0 and 12). Its rule for a decision or a read in flight is kept.
- AD-1202 1b: why a pending control is not natively disabled.
- BF-1010: a decision's reason is read-only while the order is sent (`ui/src/components/bridge/BridgeFaults.tsx:87-88, 116`). BF-1147 does the same in the Work board's forms (`ui/src/components/work/WorkBoard.tsx:720, 789`).

**External.** Not searched: the change applies patterns that the repository already uses. BF-1064's section 14 holds the browser sources for the blur.

**Blind spots that the row does not name**

- Where the typing goes: on the desktop, with the focus on the page, a printable key pressed without Ctrl, Alt or Meta opens a closed command line, which takes the focus.
- When a failed read drops the focus in the Approvals dialog, Escape also no longer reaches the dialog's close handler, and Tab is no longer held inside the dialog.
- Keeping the fields focusable but frozen during a read would keep the focus and still lose the text.
- The decision's own first read can fail. The Captain's own press on Approve then loses the focus (B-2).
- ES's teardown did not answer a read that is already held when a test stops (F227 on #2034).
- `tsc -b` does not check the e2e specs, and Playwright's list does not either. Section 7 type-checks ES by itself.
- Considered, deferred: the skill request card, type-to-focus behind a dialog, and a control that leaves the card (section 9).

## 15. Verified Against Codebase (2026-12-28, tree `c4fd2a73d`)

| Claim | Line |
|---|---|
| `known`, `inFlight`, `standingDisabled`, `waiting`, `unavailable` | RC:52, 62, 64, 67, 69 |
| the accepted press snapshots the values used by its action (section 1) | RC:90-95 |
| the retirement is reported only with the focus inside the card | RC:86-88 |
| the reason leaves the card when the request waits for its fulfilment | RC:154 |
| the stale line | RC:152 |
| the store refuses an unknown queue with an error, before it marks the request | ST:2832-2841 |
| the request stays marked from before the first read until the end | ST:2841, 2844, 2880-2886 |
| the body is built from the copy of the intent | ST:2829, 2855 |
| a failed read keeps the rows and marks them stale; 401, 403, 404 and 410 drop them | `resourceState.ts:39-48, 68-69`; ST:2954 |
| the decision checks the current settings policy at entry and again before it builds the POST body | ST:2823-2827, 2855 |
| the pending marks come after the caller's attributes; a caller's `disabled` stays native | BT:66-74 |
| the dialog handles Escape and Tab on itself; only it sets `approvalsCenterOpen` to false | AC:87, 114-148 |
| type-to-focus ignores a key while an input or a textarea has the focus, a Space on a button, and a key with Ctrl, Alt or Meta; a command line that is not active then opens, and a timer set to 50 ms focuses it | `App.tsx:55-64`; `IntentSurface.tsx:183-190` |
| the standing policy's limits; the lifetime starts at the smaller of the two | `ui/src/store/capabilityApprovals.ts:132-145`; RC:76-78 |
| the settings are read once; a loaded snapshot is not read again by the card | `ui/src/store/useSettingsStore.ts:267-270` |
| E5's status text for a 503 | `resourceState.ts:74, 78, 161`; `ServiceRecord.tsx:292-295`; `CapabilityRequestPanel.tsx:41-46` |
| the isolation helper records page errors only, and delivers a fixture's status | `ui/e2e/_helpers.ts:235-242, 324` |
| `user-event` 14.6.1 does not edit a read-only field, and its `clear` throws on one | `utils/edit/isEditable.js:5`; `utility/clear.js:16-18` |
| `strict`, tests included; ES is not included; unused names are not an error | `ui/tsconfig.json:14-21` |
| FR:152 was true when it was written and has been false since the shared card | `4b7dfb3b1`, `CapabilityRequestPanel.tsx:143, 161, 174` (`busy \|\| sharedBusy`); `10e74e037`, RC:48, 56, 168 (`waiting` includes `!known`) |
| Vitest prints a `$name` value through `objDisplay` | `@vitest/runner` 4.1.12, `dist/chunk-artifact.js:2189-2198` |

**The row's premises.** F225 holds on this tree at RC:154, 160 and 177. Its statement that at-rest reasons keep native `disabled` holds for the base; this change keeps it for two of the three reasons.

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no other reader of the removed constants | `waiting\|standingDisabled` over `ui/src/components/capability`; `unavailable` in RC | RC:64, 67, 69, 154, 160, 177, 189, 197; one text match at RC:153 |
| no other production mount of the card | `CapabilityRequestCard` over `ui` | three hosts; the tests; an origin list in `ui/vite.approval-ui.config.ts:14` |
| no unit test pins a field as disabled in flight | `toBeDisabled`, `toBeEnabled`, `disabled`, `aria-disabled`, `aria-busy`, `readOnly` over the approval, capability and personnel suites | the rows of section 5 |
| no other place names the three fields | `decision reason\|Grant standing approval\|Standing lifetime in hours` over the repository | RC, AW, CP, `CapabilityRequestCard.ad1347`, `approval-ui`, ES, `capability-fulfilment-retry`, the skill card, prompts and one Python docstring |
| no production code but the dialog's own `close` closes it | `approvalsCenterOpen` over `ui/src` without tests | AC:61, 87; `BridgePanel.tsx:539, 554` (both `true`); ST:739, 1898; a comment in `App.tsx` |
| the new names are free | `BF-1157`, `bf1157`, `decisionRunning`, `standingHeld` over `ui/src`; the first two also over `ui/e2e`, `src/probos`, `prompts` and the trackers | 0 |
| the anchor of the DECISIONS block occurs once | the heading in `DECISIONS.md` | line 11 only |

Not run for this prompt: any test, build, type check, block checker or browser. The counts of Runs B1 and B2, the red and green tables, the act lines, the browser columns of section 4 and the mutation killers are by reading.

## Build notes

Built on 2026-12-29 and 2026-12-30 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f177` on the branch `fix/bf-1157-the-request-cards-fields-and-buttons-keep-their-focus-20261229`, cut from `5b20a46f9` (an older `origin/main`), and merged with BF-1163 into the batch branch `fix/bf-1157-bf-1163-the-hxi-batch-3-20261230` on `origin/main` `5b10cd0a26bf289d68df5bd47e90a23cb0b39359` (the main lane's merges since touch nothing under `ui/`: the batch's `ui` tree differs from `752656cc3526e19e2a997d749846a3fd0e60062a` only by the paths of BF-1157 and BF-1163). One change for #2034 (F225, and F227 for the browser spec's cleanup): **BF-1157**: the request card's fields and buttons keep their focus through a queue read, a decision and a failed read. UI and documents only; no new AD number. The number BF-1157 was claimed on #2173 (`8176864232`). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1157-the-request-cards-fields-and-buttons-keep-their-focus.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-28 and revised four times: revision 1 (the Architect) after contract review round 1 (10 findings: 7 P3 and 3 P4, and one scheduled item; `Size findings` 0), revision 2 (the orchestrator) after round 2, a delta review (2 P4 text findings; `Size findings` 0), revision 3 (the Architect) after code review round 1 (1 P3 and 2 P4; FR-1 is new), and revision 3b (the orchestrator) after code review round 2, a delta review (1 P4 text finding about the retry spec's expected results; `Size findings` 0). It was committed before the code, as `bdc38328f`, `361a91c70` and `f919f707c`. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1157: the request card's fields and buttons keep their focus through a queue read, a decision and a failed read.** A queue read (a surface that holds the polling starts one about every 10 s) made the reason, the standing checkbox and the lifetime natively disabled, so a Captain who was typing a reason lost the focus to the page, and on the desktop the next printable key pressed without Ctrl, Alt or Meta then opened a closed command line. After a failed read Approve, Retry fulfilment and Deny became natively disabled too; in the Approvals dialog Escape then no longer reached the close handler and Tab was no longer held inside the dialog. Now, while a decision on the request runs (here or on another surface), the reason and the lifetime are read-only and the standing checkbox carries the shared pending marks and ignores a press; when no decision runs, a queue read and a failed one leave the fields to the Captain, and the press that is accepted takes its own copy of what its action sends. After a failed or stale read, when no decision runs, Approve, Retry fulfilment and Deny are `aria-disabled` and refuse the press instead of natively disabled (this changes BF-1064 for one of its three at-rest reasons). The native reasons come first in every state: an ordinary action's payload that cannot be inspected and an invalid standing choice still disable Approve natively; an uninspectable payload and an unusable policy still disable the checkbox and the lifetime natively. What still drops the focus: a control that leaves the card, and one that becomes natively disabled for a payload or a policy. The cleanup of `ui/e2e/bf1064-pending-focus.spec.ts` now answers a queue read that is already held (F227).
- **The files.** Production (1): `ui/src/components/capability/CapabilityRequestCard.tsx` (33 changed lines). Tests: 1 new file, `ui/src/components/capability/__tests__/CapabilityRequestCard.fields.bf1157.test.tsx` (TA, 392 lines, 11 runs); 4 existing unit runs change in three existing files (`ApprovalWave.test.tsx`, `CapabilityRequestPanel.test.tsx` and `InlineCapabilityApproval.test.tsx`; each now presses the control after the failed read and asserts that no call goes out and that the card's feedback is unchanged); the browser spec `ui/e2e/bf1064-pending-focus.spec.ts` (209 changed lines; it lists 13 tests); and one stale assertion of `ui/e2e/capability-fulfilment-retry.spec.ts` (FR-1, 4 lines: it expected Retry fulfilment to be enabled after a failed read, which has been false since the shared request card). None is retired. Seven paths in all, 615 insertions and 72 deletions (the commit `62d65e5a5`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **Commits.** The contract `bdc38328f`, `361a91c70` and `f919f707c`; commit 1, the code, `62d65e5a5f958fbf01028ef73358e16db5f7815e` (tree `4fdab7cee2813ed6976af3e406d52c023636f5fd`; the seven `ui/` paths), merged into the batch branch as `cc3091d3e`. The documents are committed later, on the batch branch.
- **The files equal the Architect's emitted files by sha256.** The Builder was a fresh `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly (file edits only, no test run in its brief). The orchestrator checked the production file and the test files against the block checker's `oracle-r3b` by SHA-256 (all equal), and the commit is that tree.
- **Not changed,** as the contract's section 8 lists: the vessel, the queue read, its schedule and its time limit; the decision requests, their bodies and answers, and the store; the shared pending button and what it does; BF-1064's rule for a decision or a read in flight and its focus targets when a request leaves; when Approve is natively disabled for a payload or a standing choice; the card's texts and layout; the three hosts.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap, a start at a commit charge of 75% or less; the cap was raised to 1,536 MB for this slice because `ApprovalWave.test.tsx` starts a Python process for its boundary cases). Run definitions: **A** = the new file TA; **B1** = `ApprovalWave.test.tsx` (AW), `CapabilityRequestPanel.test.tsx` (CP) and `InlineCapabilityApproval.test.tsx` (IC); **B2** = `CapabilityRequestCard.ad1347`, `CapabilityRequestCard.bf887`, `ApprovalReconciliation.bf723`, `ApprovalsInBridge`, `ApprovalsKeyboard.bf724`, `ApprovalPanels.bf710`, `App.bf710` and `ServiceRecord.access.ad1312s4`. **The base** is the tree of `c517d984d` (the same `ui` tree as the batch's base): B1 213 passed (AW 111, CP 55, IC 47) and B2 103 passed.

| Step | Result |
|---|---|
| The red table (the candidate's test files over the base's code in a scratch tree; 2026-12-30 00:45:35Z to 00:49:45Z. The first runs of B1 (00:46:12Z) and of AW (00:46:58Z and 00:48:43Z) were stopped by the 1,024 MB memory cap before they finished (1,252 MB and 1,269 MB) and are not results; AW was run again in the kept scratch tree, warm, 00:49:31Z to 00:49:45Z, and that is its result) | **A: 11 run, 10 failed, 1 passed** (R-1, the contract's control); **AW: 111 run, 1 failed (W4), 110 passed**; **CP: 55 run, 2 failed, 53 passed** (the retained-rows case, 2 runs); **IC: 47 run, 1 failed, 46 passed**; 14 of the 15 new and changed runs fail on the base, as the contract says |
| `npx tsc -b` in the work tree (2026-12-29 22:56Z) | exit 0 (21.9 s, peak 1,452 MB) |
| Green on the candidate (22:56Z to 22:58Z) | **A 11 passed** (no `stderr` header), **B1 213 passed, B2 103 passed**: each file's passed, failed and skipped counts equal the base's, with the same `not wrapped in act` lines as on the base: one, in `CapabilityRequestPanel.test` of B1, and none in B2 (corrected on 2026-12-30: the first count read only the stdout log and said 0) |

### Campaign of record

The mutation campaign is the 17 rows of the contract's section 6 over a baseline of 224 runs (TA 11, AW 111, CP 55 and IC 47; every row runs all four files). It runs one process at a time through the guarded wrapper (one worker, a 1,536 MB cap, a start at a commit charge of 75% or less) in the work tree whose files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change that the cases its cell names are to kill; the two aliased cases (CP-1 and IC-1) are matched by their exact titles. Each row's record shows the cases that its cell names failing, none of them passing, and the file restored by hash (`restored_hash_equal` is true in all 18 records). **2026-12-30, 00:57Z to 01:09Z (four chunks): the baseline passed 224 of 224; every one of the 17 rows failed the cases its cell names and no named case passed; there were 0 restore failures, no unhandled error, no time-out and no run killed by the cap (the highest peak was 1,332 MB).** The record is `campaign-bf1157.json` in the lane's files; the base tree is `c517d984d`.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE | none (baseline) | none | 224 passed (224) | none |
| 1 | `ui/src/components/capability/CapabilityRequestCard.tsx` | D-2 | 3 failed, 221 passed (224) | **D-2**, prevents another POST across remount whi |
| 2 | `ui/src/components/capability/CapabilityRequestCard.tsx` | B-1 | 6 failed, 218 passed (224) | **B-1**, CP-1, IC-1, W4 |
| 3 | `ui/src/components/capability/CapabilityRequestCard.tsx` | D-1 ['the reason'], D-2 | 2 failed, 222 passed (224) | **D-1**, **D-2** |
| 4 | `ui/src/components/capability/CapabilityRequestCard.tsx` | Q-1, Q-3 | 3 failed, 221 passed (224) | B-2, **Q-1**, **Q-3** |
| 5 | `ui/src/components/capability/CapabilityRequestCard.tsx` | D-1 ['the standing choice'], D-2 | 2 failed, 222 passed (224) | **D-1**, **D-2** |
| 6 | `ui/src/components/capability/CapabilityRequestCard.tsx` | D-1 ['the standing choice'], D-2 | 2 failed, 222 passed (224) | **D-1**, **D-2** |
| 7 | `ui/src/components/capability/CapabilityRequestCard.tsx` | R-1 | 1 failed, 223 passed (224) | **R-1** |
| 8 | `ui/src/components/capability/CapabilityRequestCard.tsx` | Q-2, Q-3 | 2 failed, 222 passed (224) | **Q-2**, **Q-3** |
| 9 | `ui/src/components/capability/CapabilityRequestCard.tsx` | R-1 | 5 failed, 219 passed (224) | **R-1**, disables unsafe approval without disabli, keeps ordinary approval separate from di, keeps ordinary approval separate from fa, keeps ordinary approval separate from un |
| 10 | `ui/src/components/capability/CapabilityRequestCard.tsx` | D-1 ['the lifetime'] | 1 failed, 223 passed (224) | **D-1** |
| 11 | `ui/src/components/capability/CapabilityRequestCard.tsx` | R-1 | 1 failed, 223 passed (224) | **R-1** |
| 12 | `ui/src/components/capability/CapabilityRequestCard.tsx` | Q-2, Q-3 | 2 failed, 222 passed (224) | **Q-2**, **Q-3** |
| 13 | `ui/src/components/capability/CapabilityRequestCard.tsx` | B-1 ['Approve'], B-2 | 6 failed, 218 passed (224) | **B-1**, **B-2**, CP-1, IC-1, W3 |
| 14 | `ui/src/components/capability/CapabilityRequestCard.tsx` | B-1 ['Approve'], B-2, CP-1, IC-1 | 5 failed, 219 passed (224) | **B-1**, **B-2**, **CP-1**, **IC-1** |
| 15 | `ui/src/components/capability/CapabilityRequestCard.tsx` | W4 | 1 failed, 223 passed (224) | **W4** |
| 16 | `ui/src/components/capability/CapabilityRequestCard.tsx` | B-1 ['Deny'], W4 | 3 failed, 221 passed (224) | **B-1**, W3, **W4** |
| 17 | `ui/src/components/capability/CapabilityRequestCard.tsx` | B-1 ['Deny'], W4 | 2 failed, 222 passed (224) | **B-1**, **W4** |

### Type check, the whole UI suite and the browser

`npx tsc -b`: exit 0 on the candidate (above). **The type check of the browser spec** (`npx tsc --noEmit -p tsconfig.bf1157-e2e.json`, a scratch file that is never committed: it extends `ui/tsconfig.json` with `lib` ES2021, DOM and DOM.Iterable and `types` vite/client and node, and includes only `e2e/bf1064-pending-focus.spec.ts`): exit 0 with no message for the candidate's spec and for the base's; the list of files names the spec, `e2e/_helpers.ts`, Playwright's types and Node's; a positive control (a file with `const typeControl: number = 'not a number'` added to the include) exits 2 with TS2322 and was removed. **The whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1157-bf-1163-the-hxi-batch-3-20261230` at `cc3091d3e` (its `ui` subtree `1ba740c2ceb8b174fe985cf40bd082e1acfab892`; against `origin/main` `5b10cd0a2`, whose `ui` subtree is `752656cc3526e19e2a997d749846a3fd0e60062a`, ten `ui/` paths differ). A later merge of `origin/main` `0e6fa99ca` into the batch branch (commit `6a3f85a39`) changed nothing under `ui/`. Three shards of one worker each through the orchestrator's runner, 2026-12-30 05:53:35Z to about 06:16:45Z (each shard started at a commit charge of 75% or less, after a read of the main lane's coordination issue): **615 files, 7,591 passed and 1 skipped** (shard 1: 205 files and 2,356 passed, 473 s, peak 1,416 MB; shard 2: 205 files and 2,775 passed, 465 s, peak 1,243 MB; shard 3: 205 files and 2,460 passed and 1 skipped, 436 s, peak 1,445 MB). The base is that `ui` subtree `752656cc3526`, on which the whole-suite run of the previous batch measured **614 files, 7,579 passed and 1 skipped**; this batch adds 1 file and 12 runs (BF-1157 11 runs in its new file, BF-1163 one run in `MobileShell.test.tsx`), and 614 + 1 and 7,579 + 12 are the measured 615 and 7,591. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The browser specs, in Chromium 148.0.7778.96** (the lab's Playwright through the capped runner, one worker, one spec at a time; the lab's `src` equal to the tree's by file count and SHA-1; `approval-ui` runs in the work trees because its Python bridge imports the tree's own `probos` source; every request is answered in the browser or by the spec's own fixtures). 2026-12-30: the base runs of `capability-fulfilment-retry` without FR-1 (01:13:34Z to 01:14:04Z) and of `ad1312s4-administration` (01:14:17Z to 01:14:46Z), after a lab synchronization at 01:11:59Z; all the other runs 04:36Z to 04:46Z.

- **`bf1064-pending-focus`: the candidate's spec over the base's code: 6 passed (E1, E2a, E2b, E3a, E3b, E4) and 7 failed (E5 x3, E6 x2, E7 x2), as the contract's section 4 says; the candidate: 13 passed.** The samples of E5, E6 and E7 (the focus at each sample, and the control's attributes: E5 samples while a queue read is held, E6 while a decision's POST is held, E7 after a queue read that failed): **on the base** every sample is `BODY` and the control is natively `disabled` (E5 reason, standing choice and lifetime; E6 reason and lifetime; E7 Approve and Deny); **on the candidate** every sample is the control itself (`decision reason`, `Grant standing approval`, `Standing lifetime in hours`; for E7 `Approve` and `Deny`), `disabled` false, and for E7 `aria-disabled` true.
- **`approval-ui`:** the base (13 passed and 4 failed: lines 188, 271 twice and 293, the four that BF-1064's Build notes record as failing on every base) and the candidate (the same 13 passed and the same four failed). Each tree used its own Python bridge; the candidate's Python is from an older `origin/main` and differs from the base tree's by five changed lines of `sub_task.py` (another lane's change), and the results on the two trees are the same.
- **`ad1312s4-administration`:** 9 passed on the base and 9 passed on the candidate.
- **`capability-fulfilment-retry`** (a lab-only configuration on port 5266 without the proxy to the live vessel that the repository's default configuration has): on the base **without FR-1 both tests fail at line 152** (`toBeEnabled` expected, `disabled` received); **with FR-1 2 passed on the base and 2 passed on the candidate.** Row 2 of the contract's table: go on.
- **The cleanup check (F227)**, in the lab's copy of the spec only: E4 made to throw right after its `holdQueueRead` line and `queueAnswer` made to print a marker after `await gate.promise;`. **With the candidate's teardown (`heldGate?.resolve()`) E4 fails by the throw and the marker is printed once; with ES-7's old line (`queueGate?.resolve()`) E4 fails by the throw and the marker is printed 0 times.** The lab's copy was restored and equals the tree's by SHA-256. The cleanup works, so F227 closes.

### Review

- **Contract:** round 1 NOT READY (10 findings and one scheduled item; `Size findings` 0), round 2 (a delta) NOT READY (2 P4; `Size findings` 0); each round a fresh read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run.
- **Code:** round 1 NOT READY (1 P3 and 2 P4, all verified by the orchestrator and repaired in revision 3; `Size findings` 0), round 2 (a delta) NOT READY (1 P4 text finding, repaired by the orchestrator in revision 3b without another round; `Size findings` 0).
- **Follow-ups** (recorded, to be filed on #2034 after the merge): the three new rows of the contract's section 9 (the skill request card drops the focus while it decides; a printable key pressed without Ctrl, Alt or Meta while the focus is on the page opens a closed command line also behind an open dialog; a control that leaves the request card while it has the focus drops it to the page).
