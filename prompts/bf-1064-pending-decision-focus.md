# BF-1064 -- a decision in flight keeps the request card's decision buttons focusable (#2153)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-14
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-14, in a follow-up call on the draft: the runtime-test count (9), the ledger pair and the DECISIONS entry (§11, §13), the §3.1 import line, the §9 property 2 and the §15 anchors; the orchestrator applied the hunks.
**Status:** ready to build after AD-1312 slice 4 merges. **Base:** `main` with slice 4 merged; anchors read at `6754a958b` (slice 4's branch). **Dependencies:** AD-1312 S4 (the Service Record's request section and `ServiceRecord.access.ad1312s4.test.tsx` exist only from it). **Tests:** 6 new named cases (9 runtime tests: W1 2, W2 1, W3 1, W4 1, C1 2, S1 2), 1 pin changed, 1 new browser spec (measurement). **Numbers:** BF-1064 is allocated by #2153's title. No AD.

**License posture.** No new dependency and no copied code. Everything is built on the repo's own `Button` (AD-1202 1b) and its own e2e isolation helper.

Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 0. Scope

**In scope.** The capability request card's Approve, Retry fulfilment and Deny buttons:
- While a decision or a queue read is in flight, they become the shared pending pattern: focusable, `aria-disabled`, `aria-busy`, activation blocked.
- Every reason that holds at rest keeps the native `disabled`.
- One browser spec measures the defect first (M1).

UI only. There is no Python, route, API or store change.

**Not in scope.**
- **F1 (filed after the merge, §12):** the card's reason input, standing checkbox and lifetime field. They keep `disabled={waiting}` / `disabled={standingDisabled}`. No test may pin their current behaviour: no assertion that the reason textbox is disabled during a read.
- The store (`useStore.ts`), `Button.tsx`, the three hosts.
- `approval-ui.spec.ts`, which AD-1212 owns: it is run, never edited.

## 1. Problem (anchors at `6754a958b`)

`ui/src/components/capability/CapabilityRequestCard.tsx`:
- `waiting = busy || sharedBusy || !known` (`:61`) natively disables Approve and Retry (`:179`) and Deny (`:187`).
- `known` is false whenever the queue resource is `refreshing` (`:51`). `loadingResource` sets `status: 'loading'` and `refreshing: true` once data exists (`ui/src/utils/resourceState.ts:34-36`).
- Every queue read does this:
  - the decision's own read (`useStore.ts:2768` marks the id deciding, `:2771` reads);
  - the read after a failed POST (`:2793-2795`);
  - every automatic poll (`approvalPolling.ts:29`).
- `decide()` sets `busy` before it awaits (`:87-88`).

The card reports its retirement from a layout-effect cleanup, and only if focus is still inside it (`:77-79`). The success path instead uses the event-maintained flag `focused` (`:48`, `:72-76`, `:104-105`).

A focused button that becomes natively disabled can lose focus to `body`: the HTML focus-fixup rule. `Button.tsx:53-54` states this as the reason for AD-1202 1b. If the request then leaves the queue outright, `onRetired` never runs and keyboard focus stays on `body`. That happens after a 404 that reconciles to absent, or a poll after another actor settled the request.

The hosts:

| Host | Anchor | `onRetired` focuses |
|---|---|---|
| Bridge | `CapabilityRequestPanel.tsx:47-48` | `Refresh capability requests` |
| Service Record | `ServiceRecord.tsx:284` | the `Pending capability requests` region (`:277`) |
| Chat | `InlineCapabilityApproval.tsx:40-44` | none; the card stays mounted with `request` undefined |

jsdom keeps focus on a disabled element. So only a browser shows the drop (M1).

## 2. Solution

A decision or a read in flight makes both buttons `pending` on the shared `Button`. A reason that holds at rest makes them natively disabled.

The set of states in which a press reaches `decide()` is unchanged:
- Old refusal: `waiting || approveBlocked`.
- New refusal: `inFlight || approveBlocked || unavailable`.
- These are the same set, because `refreshing` implies `!known` by `:51`'s definition. So `inFlight || unavailable` equals `busy || sharedBusy || !known`, which is `waiting`.

The pending `Button` swaps `onClick` for `blockActivation` (`Button.tsx:57-59`, `:74`). Behind it, `decide()`'s guard (`:82`) and the store's guards (`useStore.ts:2762-2763`) still refuse.

**Widened from the issue.** The issue made only `busy`/`sharedBusy` pending. That leaves the defect in place, because `known` flips false during the decision's own reads. So `resource.refreshing` is pending too.

**Rejected:**
- Moving focus to the host before disabling: the card has no host target in chat, and it duplicates `onRetired`.
- Making `onRetired` fire on any unmount: it would steal focus from another surface (`ApprovalWave.test.tsx:263-273` pins that).
- Changing the store: not needed.

## 3. The change (M2)

**3.1 Import.** Add one line after `CapabilityRequestCard.tsx:9` (`import { HxiApprovalFocus } from '../approvals/HxiApprovalFocus';`, which stays as it is):

```ts
import { Button } from '../ui/Button';
```

**3.2 Reasons** (replaces `:58-61`):

SEARCH
```ts
  const standingDisabled = !known || busy || sharedBusy || policy.issue !== null || !inspection.ok;
  const ttlValid = /^\d+$/.test(ttl) && Number.isSafeInteger(Number(ttl))
    && policy.maxHours !== null && Number(ttl) >= 1 && Number(ttl) <= policy.maxHours;
  const waiting = busy || sharedBusy || !known;
```
REPLACE
```ts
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
```

**3.3 `onRetired`** (`:77-79`): the logic is unchanged. Add one comment line above it:

```ts
  // BF-1064: pending buttons keep focus inside the card while a decision or read is in flight.
  useLayoutEffect(() => () => {
    if (root.current?.contains(document.activeElement)) retired.current?.();
  }, []);
```

**3.4 Approve** (`:178-181`; its closing tag at `:185` becomes `</Button>`):

SEARCH
```tsx
        <button type="button" data-hxi-focus="" aria-label={name(expected.can_retry_fulfilment ? 'Retry fulfilment' : 'Approve')}
          disabled={waiting || (ordinary && !inspection.ok) || (eligible && selected && (standingDisabled || !ttlValid))}
          onClick={() => { void decide(expected.can_retry_fulfilment ? 'retry' : 'approve'); }}
```
REPLACE
```tsx
        <Button type="button" data-hxi-focus="" aria-label={name(expected.can_retry_fulfilment ? 'Retry fulfilment' : 'Approve')}
          pending={inFlight && !approveBlocked}
          disabled={approveBlocked || unavailable}
          onClick={() => { void decide(expected.can_retry_fulfilment ? 'retry' : 'approve'); }}
```

**3.5 Deny** (`:186-187`; its closing tag at `:192` becomes `</Button>`):

SEARCH
```tsx
        {!expected.can_retry_fulfilment && <button type="button" data-hxi-focus="" aria-label={name('Deny')}
          disabled={waiting} onClick={() => { void decide('deny'); }}
```
REPLACE
```tsx
        {!expected.can_retry_fulfilment && <Button type="button" data-hxi-focus="" aria-label={name('Deny')}
          pending={inFlight} disabled={unavailable} onClick={() => { void decide('deny'); }}
```

Every other prop and the `style` objects stay byte for byte. `pending` and `disabled` are never both true on one button: `unavailable` implies `!inFlight`.

**Visual.** `BARE_BUTTON` adds `lineHeight: inherit`, left alignment and the 24 px floors (`Button.tsx:23-42`, `:79-81`). The caller's `alignItems: 'center'` lands after the reset. M1 and M2 report Approve's box at rest; a difference of more than 1 px is reported to the Architect.

**Effects:**
- The Bridge and the Service Record now reach `onRetired` after a 404 or a dropping poll.
- In chat, `focused` survives the pending window.
- A second card on another surface shows pending, not native disabled (P1).

## 4. Tests (M2)

**P1, the one pin change: `ui/src/__tests__/CapabilityRequestPanel.test.tsx:774`.**

Replace the `toBeDisabled()` line with:

```ts
    // BF-1064 (#2153): another instance's decision in flight is pending (focusable, aria-disabled, aria-busy), not native disabled.
    const blocked = screen.getByRole('button', { name: 'Approve' });
    expect(blocked).not.toBeDisabled();
    expect(blocked).toHaveAttribute('aria-disabled', 'true');
    expect(blocked).toHaveAttribute('aria-busy', 'true');
```

- `:775-776` (the press sends no second POST) stays. It proves activation is still blocked.
- After `:780` add: `expect(screen.getByRole('button', { name: 'Approve' })).not.toHaveAttribute('aria-disabled');`

jest-dom's `toBeEnabled`/`toBeDisabled` ignore `aria-disabled`, so the new cases assert the attributes directly through one local helper per file:

```ts
function pendingMarks(button: HTMLElement): void {
  expect(button).not.toBeDisabled();
  expect(button).toHaveAttribute('aria-disabled', 'true');
  expect(button).toHaveAttribute('aria-busy', 'true');
}
```

A held answer is `const post = held()`, where `held()` returns `{ promise, release }` over one `new Promise<Response>`. It is released inside `await act(async () => { post.release(...); })`.

**4.1 `ApprovalWave.test.tsx`: a new `describe('BF-1064 pending decision buttons stay focusable (#2153)')` appended after `:790`.** It uses the file's `row`, `load`, `json`, `queue`, `ID`, and its top-level `beforeEach`/`afterEach`.

- **W1** (`it.each`, two rows):
  - Rows:
    - `{ label: 'Approve', request: row() }`
    - `{ label: 'Retry fulfilment', request: row({ kind: 'continue', status: 'approved', can_retry_fulfilment: true, payload: { tool_id: 'dm_agentic', action: 'continue', params: {}, scope_key: '', session_id: null, thread_id: 'thread-a' } }) }`
    - The second row is valid by `capabilityApprovals.ts:7`, `:279-280`, `:317-318`.
  - The transport answers POST with `post.promise`, and GET with `queue(absent ? [] : [request])`.
  - Steps:
    1. `render(<CapabilityRequestPanel hosted />)`, focus the button, `user.keyboard('{Enter}')`.
    2. `waitFor` 1 POST. The button `toHaveFocus()` and passes `pendingMarks`. In the Approve row, Deny passes `pendingMarks` too.
    3. `user.keyboard('{Enter}')` and `user.click(button)`. Still exactly 1 POST.
    4. Set `absent = true` and release `json({ detail: 'gone' }, 404)`.
  - Expected: the card is gone, and `Refresh capability requests` `toHaveFocus()`.
- **W2:**
  - Steps:
    1. Type `declined` into `decision reason`, click Deny, POST held.
    2. Deny has focus. Deny and Approve pass `pendingMarks`.
    3. Release `json({ request: { ...row(), status: 'denied', decided_at: 20, decided_by: 'captain' }, fulfilled: false })`.
  - Expected: `Request ${ID} status` `toHaveFocus()` and the feedback reads `Denial recorded.`
- **W3:**
  - Steps:
    1. `load()`, render, focus Approve.
    2. Stub fetch with a held GET.
    3. `act(() => { refreshed = useStore.getState().refreshPendingApprovals({ queues: ['capability'] }); })`.
    4. Premise: `approvalResources.capability.refreshing` is `true`.
    5. Approve has focus. Approve and Deny pass `pendingMarks`.
    6. Release `queue([])` and await `refreshed` in `act`.
  - Expected: the card is gone, and Refresh has focus.
- **W4:**
  - Fixture: the uninspectable request of `:174-176`. The transport answers POST held, and GET `down ? json({}, 503) : queue([request])`. `console.warn` is spied silent.
  - Steps:
    1. Type a reason, click Deny, POST held.
    2. Approve `toBeDisabled()` and `not.toHaveAttribute('aria-busy')`. Deny passes `pendingMarks` and has focus.
    3. Set `down = true` and release `json({}, 503)`.
    4. `waitFor` the alert `decision failed (503)`.
  - Expected: Approve and Deny are both `toBeDisabled()`, and each has neither `aria-busy` nor `aria-disabled`.

**4.2 C1 in `ui/src/components/profile/__tests__/InlineCapabilityApproval.test.tsx`: a new `describe` at the end.** It adds `import userEvent from '@testing-library/user-event';`.

- **C1** (`it.each`, two legs):
  - Legs:
    - **404:** `json({ detail: 'gone' }, 404)`, then GET `[]`. Text `No longer actionable.`
    - **success:** `json({ request: { ...request(), status: 'fulfilled', decided_at: 20, decided_by: 'captain' }, fulfilled: true })`. Text `fulfilment confirmed`.
  - Steps:
    1. `ready()`, then stub a transport: POST held; GET `absent ? [] : [request()]`.
    2. `renderMessage()`. Focus `Approve for request ${ID}`, press Enter, `waitFor` 1 POST.
    3. Approve and `Deny for request ${ID}` pass `pendingMarks`.
    4. Set `absent = true` and release.
  - Expected: `Request ${ID} status` `toHaveFocus()` and contains the leg's text.

**4.3 S1 in `ServiceRecord.access.ad1312s4.test.tsx`: the last case of `describe('Service Record access (AD-1312 S4, 6.5)')`, before its closing `});` (`:328`).**

- **S1** (`it.each`, two legs):
  - The `write` of `ship()` returns the held promise.
  - Legs:
    - **404:** target `getByRole('region', { name: 'Pending capability requests' })`.
    - **success:** answer `{ request: { ...requestRow('r-kirk', 'kirk'), status: 'fulfilled', decided_at: 20, decided_by: 'captain' }, fulfilled: true }`; target `getByLabelText('Request r-kirk status')`.
  - Steps:
    1. Seed as 6.5-6 leg 1 (`:241-250`): the queue answers `decided ? [] : [requestRow('r-kirk', 'kirk')]`.
    2. `mountKirk()`. Focus Approve in `sr-section-requests`, press Enter.
    3. `waitFor` `callsTo(calls, '/api/capability-requests/r-kirk/decide', 'POST')` to have length 1.
    4. `document.activeElement` is Approve. Approve and Deny pass `pendingMarks`.
    5. Set `decided = true` and release.
  - Expected: `waitFor` `document.activeElement` to be the leg's target.

**Must pass unchanged:**
- all of `ApprovalWave.test.tsx` (its 13 state assertions `:102,103,120,147,148,181,182,183,224,225,227,239,260` are at-rest or rest reasons);
- `CapabilityRequestPanel.test.tsx:445` and `:455`;
- `InlineCapabilityApproval.test.tsx:154`;
- 6.5-6;
- `ApprovalsInBridge.test.tsx`, `ApprovalPanels.bf710.test.tsx`, `App.bf710.test.tsx`, `CapabilityRequestCard.bf887.test.tsx`, `CapabilityRequestCard.ad1347.test.tsx`;
- the browser specs `approval-ui` (including `:610-614`) and `ad1312s4-administration`. Playwright's state assertions retry, and no at-rest line is in flight.

## 5. The measurement (M1): `ui/e2e/bf1064-pending-focus.spec.ts`

**Configs.** `ui/playwright.bf1064.config.ts` and `ui/vite.bf1064.config.ts` are copies of `playwright.ad1312s4.config.ts` / `vite.ad1312s4.config.ts` with these changes:
- `PROBOS_BF1064_PORT`, default **5225**;
- `testMatch: 'bf1064-pending-focus.spec.ts'`;
- `outputDir: './test-results/bf1064'`;
- one project, `w1440`.

**Setup.** The spec copies `ad1312s4-administration.spec.ts`'s setup (`assetPaths`, `fixtures()`, `attachJson`, `reportOnly`, `openApp`, the hooks), with these changes:
- **Holding is an async fixture in the isolation map, never `page.route`.** A `page.route` answer bypasses the helper's `allowedRequests` and lands in `escapedHttp` (`_helpers.ts:226-277`, `:315-317`).
- The `GET /api/capability-requests/actionable` fixture returns a module-level `queueRows` (reset in `beforeEach`). It can also await a promise, for E4.
- `POST /api/capability-requests/request-ezri-1/decide` awaits a promise the test resolves, then returns either the decision body or `fixtureStatus(404, { detail: 'gone' })` (`_helpers.ts:120`).
- The copied `afterEach` exempts only keys matching `^POST /api/capability-requests/[^/]+/decide$` from the no-write check. Each test asserts its own decide count.

**Sampling.** After the POST (or GET) reaches the fixture, run a double `requestAnimationFrame` in the page, then read `document.activeElement` (`aria-label`, else `tagName`).

**Hard assertions:**
- every hold sample is the pressed button;
- every release lands on its target;
- the decide count.

These are the post-fix expectations.

**Report-only** (`reportOnly`/`attachJson`):
- `browser.version()`;
- focusout events on the card during the hold;
- the pressed button's `disabled`/`aria-disabled`/`aria-busy` during the hold;
- Approve's `boundingBox()` at rest.

| Case | Surface | Hold | Release → target |
|---|---|---|---|
| E1 | Bridge Approvals dialog, opened by keyboard as `approval-ui.spec.ts:588-592` (`BridgeLauncher.tsx:54`, `BridgePanel.tsx:206`) | decide POST | 404, `queueRows=[]` → `Refresh capability requests` |
| E2 | Service Record (`openPersonnelConsole(EZRI.id)`, as S4 spec `:652`) | decide POST | (a) 404 + `[]` → `Pending capability requests` region; (b) success → `Request request-ezri-1 status` |
| E3 | Chat inline card (a continue request plus a notice message in an active DM thread) | decide POST | (a) 404 + `[]` → `Request <id> status`; (b) success → same |
| E4 | Service Record, poll path | GET started by `__store.getState().refreshPendingApprovals({ queues: ['capability'] })` | `[]` → region. Report-only leg: focus the reason textbox during a held GET and record where focus is (F1's evidence) |

**E3 budget.** If the chat surface is not reachable in this harness within about 30 tool calls, record "E3 not reached" and go on. The chat then rests on C1 plus `approval-ui.spec.ts:610-614`.

**The decision rule.** Run on the unfixed tree.
- A failure counts as evidence only if a focus assertion fails.
- A harness failure is fixed and rerun, never counted. Harness failures are: a denied read, a browser error, escaped HTTP, or a timeout before the held request arrived.
- **Confirmed:** at least one focus assertion fails. The PR says "measured in Chromium <version>".
- **Not reproduced:** every case passes. M2 is built anyway, already decided. The PR says "not reproduced in Chromium <version>; aligned to AD-1202 1b". The orchestrator notes P3 on #2153. Browser rows R4/E2a and R6/E4 are then recorded as surviving in Chromium (equivalent in this browser, by M1's evidence).
- **Mixed** counts as confirmed.

## 6. Mutation table (M3; one file, `CapabilityRequestCard.tsx`)

**Rules (lane form, AD-1312 S4 §14).**
- Before the run, each `old` is counted with `grep -c -F "<old>" ui/src/components/capability/CapabilityRequestCard.tsx`. It must print 1.
- The baseline passes first.
- The file is compared with its original after every row.
- A kill is confirmed by the failing test's name, which must be the row's case.
- The campaign records the base tree and the file's sha256. A Builder whose file matches does not repeat it.

**Parts:**
- **B1064A** (Vitest): M2's Vitest command (§7).
- **B1064E** (browser): `npx playwright test -c playwright.bf1064.config.ts`.

| Row | `old` | `new` | Killed by |
|---|---|---|---|
| R1 | `sharedBusy \|\| resource.refreshing` | `resource.refreshing` | P1 (`:774`, `aria-disabled`) |
| R2 | ` \|\| resource.refreshing;` | `;` | W3 |
| R3 | `pending={inFlight && !approveBlocked}` | `pending={false}` | W1 (`aria-busy`) |
| R4 | `disabled={approveBlocked \|\| unavailable}` | `disabled={approveBlocked \|\| unavailable \|\| inFlight}` | W1 (`not.toBeDisabled`); B1064E: E2a |
| R5 | `pending={inFlight} disabled={unavailable}` | `disabled={unavailable \|\| inFlight}` | W2 (Deny `aria-busy`) |
| R6 | ` && !inFlight;` | `;` | W3; B1064E: E4 |
| R7 | `pending={inFlight && !approveBlocked}` | `pending={inFlight}` | W4 (no `aria-busy` on a blocked Approve) |

**Equivalent, not a row:** dropping `busy || ` from `inFlight`.
- The deciding id is set in the same synchronous call (`useStore.ts:2768`), before the first await (`:2771`).
- The only window in which `busy` holds without the id is an early guard rejection (`:2761-2767`), which settles at once. No test or user can observe it.

**Expected survivors:** none, apart from the "not reproduced" browser rows in §5.

## 7. Milestones (each Builder delegation is bounded at about 150 tool calls)

Commands run from `ui/`. Before any browser run:
- Check the port is free: `Get-NetTCPConnection -LocalPort 5225 -State Listen -ErrorAction SilentlyContinue` prints nothing, or `netstat -ano | findstr :5225` prints no `LISTENING` row. The config also uses `strictPort` and `reuseExistingServer: false`.
- If the browser runs in a separate lab tree, sync its `ui/src` and `ui/e2e` from the candidate first. Record the file counts and the sha256 match before running.

| M | Files | Commands | Commit body records |
|---|---|---|---|
| M1 | `e2e/bf1064-pending-focus.spec.ts`, `playwright.bf1064.config.ts`, `vite.bf1064.config.ts` (no production change) | `npx tsc -b`; port check; `npx playwright test -c playwright.bf1064.config.ts` | the Chromium version, pass/fail per case and leg, each hold sample, the focusout count, the attributes during the hold, Approve's box, the decision (confirmed / not reproduced / mixed), and "E3 not reached" if so |
| M2 | `components/capability/CapabilityRequestCard.tsx`, `components/capability/__tests__/ApprovalWave.test.tsx`, `__tests__/CapabilityRequestPanel.test.tsx`, `components/profile/__tests__/InlineCapabilityApproval.test.tsx`, `components/personnel/__tests__/ServiceRecord.access.ad1312s4.test.tsx` | see the list below | the cases (6 named, 9 runtime), the P1 reason, M1's spec now green, Approve's box against M1's |
| M3 | this prompt's build notes, `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (one documents commit, §11) | §6, parts B1064A then B1064E | the campaign of record: base tree, file sha256, a kill per row with the test name, the survivors with their class |

M2's commands, in order:
1. `npx tsc -b`
2. `npx vitest run src/components/capability/__tests__ src/__tests__/CapabilityRequestPanel.test.tsx src/components/profile/__tests__/InlineCapabilityApproval.test.tsx src/components/personnel/__tests__/ServiceRecord.access.ad1312s4.test.tsx src/components/approvals/__tests__/ApprovalsInBridge.test.tsx src/__tests__/ApprovalPanels.bf710.test.tsx src/__tests__/App.bf710.test.tsx`
3. `npx playwright test -c playwright.bf1064.config.ts`
4. `npx playwright test -c playwright.approval-ui.config.ts`
5. `npx playwright test -c playwright.ad1312s4.config.ts`

**Leftovers (AD-1359).** Remove only what this change made unused. Expected: nothing; `waiting` and `standingDisabled` keep their field consumers (`:145`, `:151`, `:168`). Name any pre-existing dead code in the report. List each reading taken where this prompt is silent.

## 8. What does not change

- `useStore.ts`, `Button.tsx`, `resourceState.ts`, the three hosts.
- The reason input, checkbox and lifetime field (F1).
- `approval-ui.spec.ts`.
- Every file under `src/` (Python), `config/` and `scripts/`.
- `DECISIONS.md` gains only the BF-1064 entry of §11; no other entry is edited.

## 9. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1064 (#2153), UI only. `CapabilityRequestCard`'s Approve/Retry and Deny become the shared `Button`. A decision or a queue read in flight makes them `pending` (focusable, `aria-disabled`, `aria-busy`, activation blocked). Reasons that hold at rest stay native `disabled`. There is a new measurement spec with its two configs. Contract: `prompts/bf-1064-pending-decision-focus.md`.
>
> **Properties.**
> 1. The set of states in which a press reaches `decide()` is identical before and after: `inFlight || approveBlocked || unavailable` equals `waiting || approveBlocked`, because `refreshing` implies `!known` (`:51`).
> 2. No production line changes outside `CapabilityRequestCard.tsx`, and no file under `src/` (Python), `config/` or `scripts/` changes. The documents commit changes only `PROGRESS.md`, `DECISIONS.md` (one new BF-1064 entry), this prompt and the regenerated ledger pair.
> 3. No button renders native `disabled` while `inFlight` holds, unless `approveBlocked` holds; `pending` and `disabled` are never both true.
> 4. The `onRetired` logic (`:77-79`) and the `focused` handlers (`:72-76`, `:104-105`) are unchanged.
> 5. P1 is the only changed pin, and its reason is inline.
> 6. No test asserts that the reason textbox, checkbox or lifetime field is disabled during a read: that would pin F1.
> 7. The spec holds requests only through the isolation fixture map, exempts only the decide POST key from the write check, and asserts the decide count.
> 8. Each mutation row's `old` occurs exactly once in the fixed file, and each kill names the row's case.
>
> **Tags.** For each finding give: severity (Critical/High/Medium/Low), reach (ordinary or injected-only), regression (yes/no), and **size** where it applies. The Builder's listed readings are attached for your Assumptions check.
>
> **Consumers.** `CapabilityRequestPanel` (Bridge), `ServiceRecord`'s `PendingCapabilityRequests`, `InlineCapabilityApproval` (chat), the approval store's guards, the specs `approval-ui` and `ad1312s4-administration`.
>
> **Live probes.** None.

## 10. PR text rules

- **Subject:** no `AD-`/`BF-`, and none of the words close, fix or resolve. Example: `HXI: decision buttons stay focusable while a decision is in flight`.
- **Body:**
  - UI only; rebuild `ui/dist`, no restart.
  - The measurement, verbatim in one of §5's two forms, with the Chromium version and "E3 not reached" if so.
  - Decided by the Architect: a read in flight is also pending, widened from the issue. Overruling it costs rows R2/R6, case W3 and E4.
  - Review rounds and `Size findings: <n>`.
  - The broad gate's label `bf-1064`, kind `full` (Selected gate is not in effect) and its worker count (default 12).
  - F1 to be filed after the merge.
  - It ends with `Closes #2153.` and `Refs #1366.`
- This is a bounded fix of one issue, so it closes #2153 and nothing else.
- Before the merge: `scripts/nightly_status.py --check-merge`.

## 11. Tracking (M3, in this order)

1. **This prompt:** append `## Build notes`, holding the M1 result, any departure with evidence, and the campaign of record.
2. **`PROGRESS.md`:** a new top entry `**BF-1064 (2026-12-14), #2153 -- the capability request card's decision buttons stay focusable while a decision or read is in flight.**`, with bullets:
   - Cause (`:61`, `:77-79`);
   - Measurement (M1's line);
   - Change;
   - Tests (6 named cases, 9 runtime tests, pin P1);
   - Contract path.
3. **`DECISIONS.md`:** a new entry directly under `## Era V — Civilization (Phases 31-36)` (`DECISIONS.md:11`), above the AD-1312 slice 4 entry. Newest first, in the form of BF-1063's (`:41-45`). Exact text, ASCII:

   ### BF-1064 -- a decision or read in flight makes the request card's buttons pending, not disabled (2026-12-14, #2153)

   - **The rule.** While a decision or a queue read is in flight (`busy || sharedBusy || resource.refreshing`), the capability request card's Approve, Retry fulfilment and Deny use the shared `Button`'s `pending` (focusable, `aria-disabled`, `aria-busy`, activation blocked). A reason that holds at rest (an uninspectable payload, an invalid standing choice, a failed or stale read) keeps the native `disabled`. The set of states in which a press reaches `decide()` is unchanged.
   - **Why.** A focused button that becomes natively disabled can drop focus to `body`, and the card reports its retirement only while focus is inside it. So a request removed after a held decision or a poll left keyboard focus on `body`. The issue's narrower rule (only `busy` and `sharedBusy`) would have kept the defect: the decision's own queue read sets `refreshing`, which the card counts as unknown.
   - **Rejected.** Moving focus to the host before disabling (chat has no host target, and it duplicates `onRetired`); firing `onRetired` on any unmount (it would steal focus from another surface); a store change (not needed).
4. **`docs/development/roadmap.md`:** no row. Its Bug Tracker table lists only open bugs filed but deliberately not fixed (`roadmap.md:1139-1144`); fixed bugs are tracked as issues.
5. **The ledger pair.** Once `PROGRESS.md` and `DECISIONS.md` are final, run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` without `--online`. It runs offline: it refreshes the pinned git layer from local `git log` and `git rev-parse` and re-renders from the two files. It calls `gh` only with `--online` (`gen_ad_ledger.py:26-28`, `:292-303`, `:355-357`). It rewrites `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md`.
6. **One documents commit:** the build notes, `PROGRESS.md`, `DECISIONS.md` and the ledger pair. Stage by path; never `git add -A`.
7. **Verify:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check` exits 0 on the committed tree. It runs no subprocess and opens no socket (`:52-54`, `:784`). `tests/test_ad1184_ad_ledger.py` runs the same check in the broad gate.

## 12. Follow-up F1 (the orchestrator files it after the merge, after a duplicate search)

While a read is in flight, the card's reason input (`:145`), standing checkbox (`:151`) and lifetime field (`:168`) are natively disabled. A failed read also natively disables a focused Approve or Deny without the card retiring. Evidence: M1's E4 report-only leg.

## 13. Acceptance criteria

1. `grep -c -F "<Button" ui/src/components/capability/CapabilityRequestCard.tsx` prints 2; `grep -c -F "<button"` prints 0.
2. `grep -c -F "import { Button } from '../ui/Button';"` prints 1; `grep -c -F "disabled={waiting}"` prints 1 (`:145`); `grep -c -F "disabled={standingDisabled}"` prints 2.
3. Each of §6's seven `old` strings prints 1 with `grep -c -F`.
4. `git diff --name-only origin/main...HEAD` lists exactly 13 files: the 8 of M1 and M2 (§7), plus `prompts/bf-1064-pending-decision-focus.md`, `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md`.
5. All of M2's commands exit 0, `npx tsc -b` included.
6. The campaign of record shows every row killed by its named case, apart from the two §5 "not reproduced" browser rows when they apply.
7. `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check` exits 0 at the final HEAD, and `grep -c -F "### BF-1064 -- " DECISIONS.md` prints 1.
8. The broad gate is green with a receipt: `scripts/run_test_gate.py --label bf-1064 --receipt logs/gates/bf-1064.receipt.json`.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- **This is a bug fix.** The reference-project review is skipped, and so is the overdue-project check (date used: 2026-12-14).
- **External sources (from the plan session; not fetched again in this call):**
  - Chromium blurs a focused button that becomes disabled ([Mozilla 1650092](https://bugzilla.mozilla.org/show_bug.cgi?id=1650092)). The blur lands after a rendering update ([WPT note](https://chromium.googlesource.com/external/w3c/web-platform-tests/+/8fadb381209a215280dc3ad96d0f135b6005f176/inert/dynamic-inert-on-focused-element.html)).
  - Firefox adopted the fix-up rule in 110 ([Mozilla 1810077](https://bugzil.la/1810077)).
  - Adopted through AD-1202 1b's existing `pending`.
- **Blind spots covered:**
  - a read in flight (the widening);
  - a second card instance (P1);
  - a blocked Approve during a Deny (W4, R7);
  - the chat surface, which never unmounts (C1).
- **Considered, deferred:** the card's fields (F1).

## 15. Verified Against Codebase (2026-12-14, `6754a958b1b82a333b0040b519bb248ac85e4d24`)

```
Read CapabilityRequestCard.tsx (196 lines)
  :27 sharedBusy  :43 busy  :48 focused  :51 known (…&& !resource.refreshing)  :58 standingDisabled  :59-60 ttlValid
  :61 waiting  :72-76 status focus  :77-79 onRetired cleanup  :82 deciding guard  :87-88 deciding/setBusy
  :104-105 focus/blur capture  :145 input disabled={waiting}  :151,:168 disabled={standingDisabled}
  :178-185 Approve <button>  :186-192 Deny <button>
Read ui/src/components/ui/Button.tsx: :46-47 pending  :50 PENDING_ATTRIBUTES  :53-54 focus rule  :57-59 blockActivation  :74 onClick swap  :79-81 floors
Read ui/src/utils/resourceState.ts: :34-36 loadingResource (status 'loading', refreshing: data !== null)  :45 failedResource refreshing false
rg "decideCapabilityRequest|capabilityDecidingIds|loadingResource" useStore.ts
  2762 deciding guard  2763 ready guard  2768 set deciding  2771 refresh  2793-2795 404 re-read  2859 loadingResource
rg refreshPendingApprovals approvalPolling.ts -> :29
rg CapabilityRequestCard ui/src -> CapabilityRequestPanel.tsx:47-48, ServiceRecord.tsx:284, InlineCapabilityApproval.tsx:44 (+ tests)
ServiceRecord.tsx:277 region "Pending capability requests"; InlineCapabilityApproval.tsx:40-44
Tests: ApprovalWave.test.tsx:174-176 uninspectable fixture, :263-283 focus cases, file ends :790
  CapabilityRequestPanel.test.tsx:758-781 (774 toBeDisabled, 780 toBeEnabled), :445 failed-read toBeDisabled
  InlineCapabilityApproval.test.tsx:154; ServiceRecord.access.ad1312s4.test.tsx:238-284 (6.5-6), describe closes :328
e2e: _helpers.ts:120 fixtureStatus, :139 fixtures may return Promise, :226-277 context.route, :315-317 escapedHttp
  ad1312s4-administration.spec.ts:237-241 ezriRequest 'request-ezri-1', :296-344 fixtures(), :380-396 afterEach, :652 openPersonnelConsole
  approval-ui.spec.ts:588-592 dialog by keyboard, :610-614 chat success path
rg "52(2[0-9])" ui/*.config.ts -> 5221 (s3), 5223 (s4) only
capabilityApprovals.ts:7 FULFILMENT_KINDS has 'continue'; :279-280 canFulfil; :317-318 can_retry rule
roadmap.md:1139-1144 Bug Tracker table = open, not-fixed only
git show --stat 896393d53 (BF-1063 merge): DECISIONS.md, PROGRESS.md, ad-ledger-snapshot.json, open-ads-report.md, the prompt, one test
DECISIONS.md:11 "## Era V" (newest first; :13 AD-1312 slice 4); :41-45 the BF-1063 entry (rule, why, rejected)
scripts/gen_ad_ledger.py:26-28 usage; :292-303 local git only; :355-357 gh only with --online; :52-54,:784 --check runs no subprocess and opens no socket; :30 tests/test_ad1184_ad_ledger.py runs --check
```

### Absence Verified (2026-12-14)

| Claim | Run | Found | Holds |
|---|---|---|---|
| No other test pins a disabled state that the change flips | Grep `(Approve\|Deny\|Retry fulfilment).*\)\)\.(not\.)?(toBeDisabled\|toBeEnabled\|toHaveAttribute\('(aria-disabled\|disabled))` in `ui/src` | `toBeDisabled` only at `CapabilityRequestPanel.test.tsx:445,774`, `ApprovalWave.test.tsx:181,224`, `InlineCapabilityApproval.test.tsx:154`; the rest are `toBeEnabled` (blind to `aria-disabled`) | yes: all but `:774` are settled native reasons |
| No `?raw` or source scan names the card | Grep `CapabilityRequestCard(\.tsx)?\?raw\|capability/CapabilityRequestCard\|CapabilityRequestCard\.tsx` in `ui/` | `vite.approval-ui.config.ts:14` (an origin list, not a scan), two imports | yes |
| Port 5225 unused | Grep `522[4-6]` in `ui/` (excluding node_modules, dist, test-results) | only `src/__tests__/fixtures/bf1011_progress_stream_whisper_small.json` (data) | yes |
| CI runs no Playwright spec | Grep `playwright` in `.github/workflows` | `ci.yml:64` (a pip comment) | yes: M1's red commit stays local until M2 |

### Builder verify-first steps (run on the actual base; report any difference before editing)

1. `git log -1 --format=%H` and confirm slice 4 is merged: `git ls-files ui/src/components/personnel/__tests__/ServiceRecord.access.ad1312s4.test.tsx` prints the path.
2. Re-run each grep or read above. If a line moved, re-derive the anchor and record it in the build notes.
3. Confirm the 7 `old` strings are absent before M2 (`grep -c -F` prints 0) and that `<button type="button" data-hxi-focus=""` occurs twice.
4. Confirm `Button.tsx:66` still destructures `pending`, and that `PENDING_ATTRIBUTES` still holds both marks.

## Build notes

**Built 2026-12-15 (UTC) by Builders on `claude-sonnet-5.5`, from `origin/main` `20005080a` (AD-1312 slice 4, merged as #2158).** Commits on the branch: this prompt `992c7de62`, M1 `f3486a8b8`, M2 `8ce8dbf62` (tree `10dbfa503f4435f106b625bcbcaad37b4a53c6a4`) and the documents commit. M2 is §3 and §4 as written; the readings the Builders took where this prompt is silent are in the M1 and M2 commit bodies (`git show -s f3486a8b8 8ce8dbf62`). Leftovers (AD-1359): none; `waiting` and `standingDisabled` keep their consumers (the reason input and the checkbox and lifetime field), and `inFlight`, `standingBlocked`, `approveBlocked` and `unavailable` are each used.

**M1, the measurement (§5): the decision is CONFIRMED.** Chromium 148.0.7778.96, the unfixed tree `992c7de62`, project w1440, port 5225: 6 failed and 1 passed in 34.5 s and again in 32.9 s (the Builder) and in 38.4 s (the orchestrator, on the frozen files). Only focus assertions fail and there is no harness failure. A hold sample is `document.activeElement` after a double animation frame and again 250 ms later.

| Case | Hold samples | Release lands on | Target | Focus asserts |
|---|---|---|---|---|
| E1 Bridge Approvals dialog, 404 | BODY, BODY | BODY | Refresh capability requests | hold FAIL, release FAIL |
| E2a Service Record, 404 | BODY, BODY | BODY | Pending capability requests | hold FAIL, release FAIL |
| E2b Service Record, success | BODY, BODY | the request status | the request status | hold FAIL, release pass |
| E3a chat card, 404 | BODY, BODY | the request status | the request status | hold FAIL, release pass |
| E3b chat card, success | BODY, BODY | the request status | the request status | hold FAIL, release pass |
| E4 Service Record, poll | BODY, BODY | BODY | Pending capability requests | hold FAIL, release FAIL |

Report-only, the same in every case: the pressed button is natively `disabled` during the hold (`aria-disabled` and `aria-busy` null); the card sees one focusout, at the press (`relatedTarget` null); Approve's box at rest is 76.34 x 26 on all three surfaces. E3 was reached. E4's report-only leg (F1's evidence): focus goes from the reason textbox to BODY during a held read, and the textbox is disabled. The chat card's status landings pass on the unfixed tree only because its `focused` flag is not cleared by that blur.

**M2, the change and its tests (§3, §4).** `tsc -b` exit 0; the M2 Vitest set (§7 command 2) 9 files, 280 passed (271 before); M1's spec 7 passed on the fixed card (every hold sample is the pressed button, every release lands on its target, Approve's box at rest is 76.34375 x 26, 0 px different from M1's); `ad1312s4` 9 passed. With the card put back to the old logic 11 tests fail (W1 x2, W2, W3, W4, C1 x2, S1 x2, P1 x2) and 269 pass.

**Departure: §13 criterion 5 and `approval-ui` (§7 M2 command 4).** The command exits non-zero on this host. 13 of 17 pass and the same 4 fail with the card at the candidate, with the card at its previous blob, and on four bases in temporary work trees: `origin/main` `20005080a`, `c47b0f518`, `896393d53` and `e85f6a4b0` (AD-1312 slice 4's base). The four are the standing-approval tests of `ui/e2e/approval-ui.spec.ts` (`:188`, `:271` twice, for the null and the invalid receipt, and `:293`), each failing at `expect(evidence.action.active_approvals).toHaveLength(1)` (`:199`, `:282`, `:310`) with 0 received; the UI says "Approval recorded; standing authority was not confirmed. Future runs may ask again." The test that covers this change (`:585`, with `:588-592` and `:610-614`) passes on the candidate and on every base.

The Architect ruled on 2026-12-15 (read-only bridge call, session `73a5e79b-d6b7-4f64-817d-33ee92036f23`): BF-1064 proceeds, and criterion 5 is read as "no change against the base for `approval-ui`". The wording of criterion 5 in §13 is not changed; this note is the annotation. The bisect is also recorded in the pull request.

Cause, read in the code and not observed in a log (the fixture runs at warning level and the withholding is an INFO line): AD-1321 (`0debd77b7`, 2026-10-09, #1476) made a standing rule fail closed unless the request's work item has a confirmed value band and stakes (`_work_item_value_confirmed` in `src/probos/routers/capability_requests.py`, `value_context_standing_eligible` in `src/probos/workforce.py`). The fixture's `_work_item` (`tests/fixtures/approval_ui_bridge.py:396-401`, last changed 2026-10-08) creates its work items without either (`create_work_item` sets neither, and the `WorkItem` fields default to `None`, `workforce.py:981-982`), so each standing grant the spec asks for is withheld by design and the one-time approval stands. The decision itself is recorded (the response is a success). The three "AD-1169" lines in the run's stderr are the fixture's own scenario faults (`logger.warning` at `fault_report.py:902-906`, filed at `approval_ui_bridge.py:420`), not the cause, and neither AD-1154 warning for a failed issue (no store, a failed write) appears. No gate or CI runs the spec: nothing in `scripts/*.py` or `tests/` names it, and `.github/workflows/ci.yml:64` mentions Playwright only in a pip comment. It is filed after the merge as an item of the one follow-up, with F1 (§12). `approval-ui.spec.ts` and the fixture are not edited here (§0).

**The campaign of record (§6).** Base: the M2 commit `8ce8dbf62`, tree `10dbfa503f4435f106b625bcbcaad37b4a53c6a4`; `CapabilityRequestCard.tsx` sha256 `a8017cc5afb63797c2a48db28729a0214aba31b05b17ff7018bf344bd4ac4285`. Run on 2026-12-15 (UTC) in an export of that commit (`ui`, `src`, `tests/__init__.py` and `tests/fixtures`, because ApprovalWave's Python-boundary cases read them; `node_modules` by junction). The harness refuses a row unless its `old` occurs exactly once and the file equals the candidate's blob, and it restores the file and compares it by hash after every row (0 restore failures in 11 row runs). Baselines: B1064A `Tests  280 passed (280)`, B1064E exit 0 (7 passed in the same export's log).

| Row | Part | Result | Named case among the failures |
|---|---|---|---|
| R1 | A | KILLED | P1, both instances (hosted false and true): 2 failed, 278 passed |
| R2 | A | KILLED | W3: 1 failed, 279 passed |
| R3 | A | KILLED | W1 x2 among 10 failed (also C1 x2, S1 x2, W2, W3, P1 x2) |
| R4 | A | KILLED | W1 x2 among 10 failed (the same ten) |
| R5 | A | KILLED | W2 among 8 failed (also C1 x2, S1 x2, W1 Approve, W3, W4) |
| R6 | A | KILLED | W3: 1 failed, 279 passed |
| R7 | A | KILLED | W4: 1 failed, 279 passed |
| R4e | B | KILLED | E2a among 6 of 7 failed (E1, E2a, E2b, E3a, E3b, E4) |
| R6e | B | KILLED | E4 among 6 of 7 failed (the same six) |

No row survived, and no §5 browser row was "not reproduced", because M1 confirmed. The equivalent non-row of §6 (dropping `busy ||` from `inFlight`) was run as two extra rows to check the argument instead of assuming it: EQ1 (Vitest) SURVIVED with `Tests  280 passed (280)`, and EQ1e (Chromium) SURVIVED with exit 0; both restored by hash. Criterion 6 holds.
