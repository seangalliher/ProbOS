# BF-1010 slice 2 -- the Bridge dismisses a fault or marks it repaired, with a reason (#1896)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15
**Status:** ready to build from `origin/main` after BF-1068 merges. **Anchors** were read at `7d78205b9` (`origin/main` `798d32bf7` plus BF-1068, which touches no file named here). **Dependencies:** slice 1, merged in #2109 (`0617f8b4`). **Tests:** 12 new named cases (21 runtime tests) in one new file, one existing live crossing extended (pin P1), and one new browser spec (verification, 2 cases). **Numbers:** BF-1010 is the issue's own number. No new AD or BF.

**License posture.** No new dependency and no copied code. Everything is built on the repo's own `Field`, `Textarea`, `Button`, `crewScopeFetch` and e2e isolation helper.

Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 0. Scope

**In scope.** UI only:
- The expanded fault's two actions with a required reason, posted to `POST /api/faults/{id}/resolution`.
- The route's refusals in plain words.
- The focus move after a fault leaves the list.
- The fault list and detail reads carrying the page's crew-scope token.

**Not in scope.** Changing any of these is a hard stop:
- Every file under `src/` and every `tests/*.py`: the main lane owns the backend.
- `ui/src/utils/crewScopeFetch.ts`, `ui/src/utils/resourceState.ts`, `ui/src/components/ui/*`.
- `ui/e2e/fixtures/ad1207-faults.json`: `tests/test_ad1207_fault_visibility.py:798-802` checks it for exact equality.
- Any token entry field or token storage in the HXI.
- Other Bridge readers that send no token (#1990 UH-F7).
- Focus loss when a *poll* removes a focused row (pre-existing; follow-up F1, §12).

## 1. Problem (anchors at `7d78205b9`)

1. **No UI gives the order.** `BridgeFaults.tsx:54-111` offers refresh, expand and paging only. Grep for `/resolution|resolveFault|fault_resolution` in `ui/` finds nothing (§15).
2. **The reads would be refused once the order is usable.** The router requires `require_crew_scope` (`faults.py:28`). The order itself needs a configured token (`faults.py:167-168`). Once a token is configured, a read without `Authorization` and without `?token` gets 401 (`auth.py:66-69`). Both reads use `requestResource`'s default `fetchImpl = fetch` (`useFaultReports.ts:184-188`, `:228-232`; `resourceState.ts:93`), so they send no token. The 401 becomes `unauthorized` (`resourceState.ts:68`), and `deny()` clears every fault (`useFaultReports.ts:151-159`, `:190`). The Captain would lose the list he is meant to act on.

## 2. Solution

- `useFaultReports` gains `resolve(id, status, reason)`. It posts with `jsonPost` and classifies the answer. A moved fault, or one the route reports as no longer open, starts a re-read; a refusal starts none.
- Both reads pass a `typeof fetch` adapter over `crewScopeFetch`, the pattern of `useConsultedTrace.ts:288`. `crewScopeFetch(input: string, …)` is not assignable to `typeof fetch` under strict TypeScript (`tsconfig.json:14`).
- `BridgeFaults` renders `FaultActions` inside the expanded evidence region, once evidence is loaded: `Field` + `Textarea` for the reason, and two shared `Button`s.
- On a moved or no-longer-open outcome, focus goes to the next row's disclosure, else the previous row's, else `Refresh fault reports` while faults remain on other pages, else the Bridge heading. The heading fallback is the new required prop `fallbackFocus`.

**Rejected:**
- A `ConfirmStrip` before the post: it exists for destructive deletes, and this order deletes nothing (record kept, audited at `faults.py:368`, a recurrence opens a new fault).
- A modal reason dialog: it adds a focus trap and a return path for no gain.
- Removing the row locally before the re-read: it breaks `validFaultList`'s count check (`useFaultReports.ts:104`) and shows a list the server has not confirmed.
- Widening `requestResource`'s `fetchImpl` type: a shared signature change for one caller.
- Hiding the actions when the page has no `?token`: that would copy the server's rule into the client, and the server is the authority.
- A token field: a credential-storage change, which is the Captain's.

## 3. The change (M1)

### 3.1 `ui/src/hooks/useFaultReports.ts`

1. Below the `resourceState` import (`:2-5`), add:
   ```ts
   import { crewScopeFetch, errorCode, jsonPost, readJson } from '../utils/crewScopeFetch';
   ```
2. After `export interface FaultDetailPayload { fault: FaultDetail }` (`:45`), add:
   ```ts
   /** BF-1010 (#1896): the two orders the Captain can give on an open fault (`routers/faults.py:86`). */
   export type FaultResolutionStatus = 'dismissed' | 'repaired';
   /** The route's reason limit (`routers/faults.py:87`). `maxLength` counts UTF-16 units, never fewer than code points, so it never admits more. */
   export const FAULT_REASON_MAX = 500;
   /** One order's result: moved; no longer open (404/409); a 200 whose body is not this order's; or refused (`status` null: no answer). */
   export type FaultResolutionOutcome =
     | { kind: 'resolved'; status: FaultResolutionStatus }
     | { kind: 'not_open' }
     | { kind: 'unconfirmed' }
     | { kind: 'refused'; status: number | null; code: string | null };
   ```
3. In `interface FaultReports` (`:47-57`), after `refresh: () => void;`, add:
   ```ts
     resolve: (id: string, status: FaultResolutionStatus, reason: string) => Promise<FaultResolutionOutcome>;
   ```
4. After `const current = …` (`:72-73`), add:
   ```ts
   // BF-1010: the reads carry the page's crew-scope token, as the order does (`require_crew_scope` guards the whole
   // router, `routers/faults.py:28`). `requestResource` passes only its own string URL (`resourceState.ts:109`).
   const tokenFetch: typeof fetch = (input, init) => crewScopeFetch(String(input), init);

   function validResolution(value: unknown, id: string, status: FaultResolutionStatus): boolean {
     return object(value) && value.id === id && value.status === status
       && typeof value.resolution === 'string'
       && typeof value.resolved_at === 'number' && Number.isFinite(value.resolved_at);
   }
   ```
5. Change the list read's line `data => data.total === 0, controller.signal,` (`:187`) to `data => data.total === 0, controller.signal, tokenFetch,`. Change the detail read's line `() => false, controller.signal,` (`:231`) to `() => false, controller.signal, tokenFetch,`.
6. After `refresh` (`:249-256`), add:
   ```ts
     // BF-1010 (#1896): the Captain's order on one fault. A moved fault, or one the route says is no longer open, leaves
     // the list at the re-read this starts; a refusal changed nothing, so it starts no read.
     const resolve = async (id: string, status: FaultResolutionStatus, reason: string): Promise<FaultResolutionOutcome> => {
       let response: Response;
       try {
         response = await jsonPost(`${LIST}/${encodeURIComponent(id)}/resolution`, { status, reason });
       } catch {
         return { kind: 'refused', status: null, code: null };
       }
       const body = await readJson(response);
       const code = errorCode(body);
       if (response.ok && validResolution(body, id, status)) { refresh(); return { kind: 'resolved', status }; }
       const gone = (response.status === 404 && code === 'fault_not_found') || (response.status === 409 && code === 'fault_not_open');
       if (gone) { refresh(); return { kind: 'not_open' }; }
       if (response.ok) { refresh(); return { kind: 'unconfirmed' }; }
       return { kind: 'refused', status: response.status, code };
     };
   ```
7. In the returned object (`:264`), change `resource, detail, selectedId, paused, detailPaused, refresh,` to `resource, detail, selectedId, paused, detailPaused, refresh, resolve,`.

### 3.2 `ui/src/components/bridge/BridgeFaults.tsx`

1. **Imports.** Add `import { useLayoutEffect, useRef, useState } from 'react';` as the first line. Replace the type import at `:4` with:
   ```ts
   import {
     FAULT_REASON_MAX, type FaultDetail, type FaultReports, type FaultResolutionStatus, type FaultSummary,
   } from '../../hooks/useFaultReports';
   ```
   Below `import { Disclosure } from '../ui/Disclosure';` add `import { Field } from '../ui/Field';`. Below `import { IconButton } from '../ui/IconButton';` add `import { Textarea } from '../ui/Textarea';`.
2. **New code.** After `Detail` (`:28-52`), add:
   ```tsx
   const REASON_DESCRIPTION = 'Required, up to 500 characters. Dismiss it if it was not a fault; mark it repaired if the cause is fixed. '
     + 'Either way it leaves this list, its record and evidence are kept, and a new occurrence opens a new fault.';
   const TOKEN_REQUIRED = 'Closing a fault is a Captain order: set a crew-scope token first (the same token that stops an agent), then open the HXI with it.';
   const REASON_FIELD: React.CSSProperties = {
     width: '100%', background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.1)',
     borderRadius: 4, padding: '4px 8px', color: '#c8cee0', font: 'inherit', resize: 'vertical',
   };

   /** BF-1010: the route's refusal in the Captain's words (codes: `routers/faults.py:142`, `:153`, `:357`; `routers/auth.py:53`, `:68`, `:72`). */
   function refusalText(status: number | null, code: string | null): string {
     if (status === null) return 'Could not reach the vessel. Refresh the list to see whether the order took effect.';
     if (status === 403 && code === 'fault_resolution_requires_crew_scope_token') return TOKEN_REQUIRED;
     if (status === 403 && code === 'crew_scope_token_unavailable') return 'The crew-scope token cannot be read on the vessel, so no fault can be closed.';
     if (status === 401) return "The token in this page's address was refused.";
     if (status === 422) return 'The vessel refused the reason.';
     if (status === 503 && code === 'fault_resolution_not_written') return 'The order was not written, so the fault is still open. Try again.';
     if (status === 503) return 'The fault store is unavailable. Refresh the list before trying again.';
     return `The vessel refused: ${code ?? status}.`;
   }

   // BF-1010 (#1896): the Captain's order on one open fault. The typed reason is the deliberate step: nothing is deleted.
   // In flight both buttons are `pending` (focusable, never natively disabled, AD-1202 1b) and the reason is read-only.
   function FaultActions({ fault, resolve, onClosed }: {
     fault: FaultSummary; resolve: FaultReports['resolve']; onClosed: (id: string, notice: string) => void;
   }): React.ReactNode {
     const [reason, setReason] = useState('');
     const [error, setError] = useState('');
     const [result, setResult] = useState('');
     const [sending, setSending] = useState(false);
     const field = useRef<HTMLTextAreaElement>(null);
     const order = async (status: FaultResolutionStatus): Promise<void> => {
       if (sending) return;
       const text = reason.trim();
       if (!text) {
         setError('Enter a reason.');
         field.current?.focus();
         return;
       }
       setResult('');
       setSending(true);
       const outcome = await resolve(fault.id, status, text);
       if (outcome.kind === 'resolved') {
         onClosed(fault.id, `${outcome.status === 'dismissed' ? 'Fault dismissed' : 'Fault marked repaired'}: ${fault.summary}. Updating the list.`);
       } else if (outcome.kind === 'not_open') {
         onClosed(fault.id, `That fault was already closed: ${fault.summary}. Updating the list.`);
       } else if (outcome.kind === 'unconfirmed') {
         setResult("The vessel's answer was not understood. Updating the list.");
       } else {
         setResult(refusalText(outcome.status, outcome.code));
       }
       setSending(false);
     };
     return <div role="group" aria-label="Close this fault"
       style={{ display: 'flex', flexDirection: 'column', gap: 6, margin: '8px 0 10px' }}>
       <Field label="Reason for closing this fault" description={REASON_DESCRIPTION} error={error || undefined}>
         {control => <Textarea {...control} ref={field} rows={2} maxLength={FAULT_REASON_MAX} aria-required={true}
           readOnly={sending} value={reason} onChange={event => { setReason(event.target.value); setError(''); }}
           style={REASON_FIELD} />}
       </Field>
       <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
         <Button pending={sending} onClick={() => { void order('dismissed'); }} style={BUTTON}>Dismiss: not a fault</Button>
         <Button pending={sending} onClick={() => { void order('repaired'); }} style={BUTTON}>Mark repaired</Button>
       </div>
       <p role="status" aria-label="Fault order result" style={{ margin: 0, overflowWrap: 'anywhere' }}>{result}</p>
     </div>;
   }
   ```
3. **`BridgeFaults` itself:**
   - Signature (`:54`): `export function BridgeFaults({ reports, fallbackFocus }: { reports: FaultReports; fallbackFocus: () => void }): React.ReactNode {`.
   - After `const detailKnown = …` (`:58`), add:
     ```tsx
       const root = useRef<HTMLDivElement>(null);
       const refreshButton = useRef<HTMLButtonElement>(null);
       const total = useRef(0);
       const [notice, setNotice] = useState('');
       useLayoutEffect(() => { total.current = page?.total ?? 0; });
       // BF-1010: the closed fault leaves the list at the re-read the order started. Focus goes to the next fault, else the
       // previous, else Refresh while faults remain on other pages, else the Bridge heading: with none left the Faults
       // section unmounts (`BridgePanel.tsx:532`).
       const closed = (id: string, message: string): void => {
         const rows = [...(root.current?.querySelectorAll<HTMLElement>('article[data-fault-id]') ?? [])];
         const index = rows.findIndex(row => row.dataset.faultId === id);
         const neighbour = index === -1 ? rows[0] : (rows[index + 1] ?? rows[index - 1]);
         const target = neighbour?.querySelector<HTMLButtonElement>('button[aria-expanded]')
           ?? (total.current > 1 ? refreshButton.current : null);
         if (target) target.focus(); else fallbackFocus();
         setNotice(message);
       };
     ```
   - Root div (`:59`): add `ref={root}`. `IconButton` (`:67`): add `ref={refreshButton}`.
   - After the header row's closing `</div>` (`:71`), add `<p role="status" aria-label="Fault order status" style={{ margin: 0, overflowWrap: 'anywhere' }}>{notice}</p>`.
   - After `{evidence && <Detail fault={evidence} />}` (`:96`), add `{evidence && <FaultActions fault={row} resolve={reports.resolve} onClosed={closed} />}`.
   - The `IssueLink` row stays before the region, so Tab from a row still reaches its link first (`fault-visibility.spec.ts:174-176`, `BridgeFaults.test.tsx:90-92`).

### 3.3 `ui/src/components/BridgePanel.tsx`

At `:540`, change `<BridgeFaults reports={faultReports} />` to `<BridgeFaults reports={faultReports} fallbackFocus={() => headingRef.current?.focus()} />`. `headingRef` is `:285`, the `<h2 tabIndex={-1}>` is `:431-435`. Add no new `return (` before the component's return: `App.bf710.test.tsx:78-80` anchors on it.

### 3.4 Every new string (wording table)

| Where | Text |
|---|---|
| group name | `Close this fault` |
| field label | `Reason for closing this fault` |
| field description | `REASON_DESCRIPTION` above |
| empty-reason error | `Enter a reason.` |
| buttons | `Dismiss: not a fault`, `Mark repaired` |
| status names | `Fault order status` (list), `Fault order result` (row) |
| notices | `Fault dismissed: <summary>. Updating the list.`, `Fault marked repaired: <summary>. Updating the list.`, `That fault was already closed: <summary>. Updating the list.` |
| row results | the eight `refusalText` returns; `The vessel's answer was not understood. Updating the list.` |

## 4. Tests (M1)

**New file:** `ui/src/components/bridge/__tests__/BridgeFaults.resolution.bf1010.test.tsx`.
- Copy `BridgeFaults.test.tsx:1-65`'s `resetBridge`, `transport`, `mount` and hooks. The transport's handler also gets `init`; branch on `init?.method === 'POST'`.
- `afterEach` adds `window.history.replaceState({}, '', '/')`.
- Rows: `row(n)` = `{ ...BASE.faults[0], id: \`0000000000a${n}\`, signature: 'a'.repeat(63) + n, summary: \`Behavior failure ${n}\` }`.
- Detail: `{ fault: { ...DETAIL.fault, ...row(n) } }`.
- A list is valid only with `total`/`limit`/`offset` consistent (`useFaultReports.ts:100-106`).
- "Fails without" names the §6 row each case kills.

| Case | Asserts | Fails without |
|---|---|---|
| T1 the list and detail reads send the page token | `replaceState('/?token=page-token-r')`; mount; expand. Every `/api/faults` read's `new Headers(init.headers).get('Authorization')` is `Bearer page-token-r`. A second render with no page token sends no `Authorization` | R1, R2 |
| T2 Dismiss posts the trimmed reason with the bearer token and moves focus to the next fault | 3 rows, page token set; expand row 2; type `  caller input  `; focus Dismiss; `{Enter}`. One POST to `/api/faults/0000000000a2/resolution`, `Content-Type: application/json`, `Authorization: Bearer …`, body exactly `{status:'dismissed',reason:'caller input'}`. Answer 200 `{id,status,resolution:'Captain: caller input',resolved_at:1}`. Focus on row 3's disclosure; "Fault order status" holds `Fault dismissed: Behavior failure 2. Updating the list.`; a list read follows the POST. After it (rows 1 and 3) row 2's article is gone and focus is unchanged | R4, R5, R10 |
| T3 Mark repaired on the only fault focuses the Bridge heading | 1 row; 200. Focus is `getByRole('heading',{name:'Bridge'})`. After the empty re-read, `No activity` shows and focus is unchanged | R7, R15 |
| T4 the only row on a later page focuses Refresh | 51 rows; `Next faults`; close row 51. Focus is `Refresh fault reports`; still focused after the offset correction | R8 |
| T5 closing the last row focuses the previous | 2 rows; close row 2. Focus on row 1 | R6 |
| T6 an empty or whitespace reason sends nothing | `   ` then Dismiss. No POST; textarea focused, `aria-invalid="true"`, `Enter a reason.` shown; typing clears the error | R9 |
| T7 in flight: both buttons pending, focus kept, reason read-only | POST held. Dismiss focused, `aria-busy="true"`, `aria-disabled="true"`, `not.toBeDisabled()`; Mark repaired `aria-busy`; textarea `readOnly`; a second click sends no second POST; release 200 | R11, R12 |
| T8 (`it.each`, 9) a refusal shows the route's reason, keeps focus and changes nothing | 403 `fault_resolution_requires_crew_scope_token` → `TOKEN_REQUIRED`; 403 `crew_scope_token_unavailable`; 403 `fault_resolution_requires_bearer_header` → `The vessel refused: fault_resolution_requires_bearer_header.`; 401 `invalid_token`; 422 with list detail; 503 `fault_resolution_not_written`; 503 `fault_store_unavailable`; fetch rejects → reach text; 500 non-JSON → `The vessel refused: 500.` Each: text in "Fault order result"; focus on the pressed button; no list read after the POST; row still listed | R14 (token row) |
| T9 (`it.each`, 2) 404 `fault_not_found` and 409 `fault_not_open` read as already closed | Notice `That fault was already closed: …`; list re-read; focus moved as T2 | R16 |
| T10 the reason field's contract | Accessible name `Reason for closing this fault`; description contains `up to 500 characters`; `maxLength` 500; `aria-required="true"`; named by `aria-labelledby` | — |
| T11 the actions wait for evidence | Detail read held; row expanded; no `Dismiss: not a fault`; release; it appears | R13 |
| T12 a 200 that is not this order's | Body `id` differs. Result `The vessel's answer was not understood. Updating the list.`; focus stays on Dismiss; list re-read | R3 |

**S1 (pin P1, `BridgeFaults.test.tsx`, the live crossing at `:503`).**
- After `expect(await control({ action: 'snapshot' })).toEqual(fixture.pending);` (`:540`), add: `fireEvent.change` on textbox `Reason for closing this fault` with `caller input`; click `Dismiss: not a fault`; `await screen.findByText(<TOKEN_REQUIRED literal>)`; `expect(await control({ action: 'snapshot' })).toEqual(fixture.pending)`.
- Comment: "BF-1010 slice 2: the order reaches the real route, which refuses it while no crew-scope token is configured; the store is unchanged."
- At `:588`, change `toHaveLength(2)` to `toHaveLength(3)` with the inline reason "two approvals and BF-1010's refused order".
- If the real route answers anything but 403 `fault_resolution_requires_crew_scope_token`, **stop and report**; do not adjust the assertion.

**Existing tests that must pass unedited:**
- `BridgeSystemComms.ad1202.test.tsx:314`: the fields count stays 4 because the row is collapsed there.
- `BridgeEnvironmentFeed.ad1202.test.tsx:538-544`: fields are named by `aria-labelledby`, which `Field` gives.
- `convertedAreas.guard.test.ts:292-302`: allowlist 0.
- `App.bf710.test.tsx`.

## 5. Enumeration (recorded for the reviewer)

- **Consumers of the reads:** `BridgePanel.tsx:267` only. `BridgeFaults` is rendered only at `BridgePanel.tsx:540`. Tests import types only (`BridgeFaults.test.tsx:15`, `BridgeSystemComms.ad1202.test.tsx:7`, `BridgeEnvironmentFeed.ad1202.test.tsx:29`). `ApprovalsInBridge.test.tsx:75` answers by `String(input)`; unchanged.
- **e2e:**
  - These answer `GET /api/faults?limit=50&offset=0` by key: `ad1308s2c`, `ad1202-bridge-stations` (`:95-96`, with detail), `ad1202-bridge-shell`, `ad1308s2b`, `ad1312s3`, `ad1312s1a`, `ad1312s2`, `ad1308s3a`, `ad1308s3c`, `ad1312s4`, `ad1312s1b`, `conversation-viewport`, `bf1064-pending-focus`. They have no page token, so only `mode`/`cache`/`redirect` change, and the key does not.
  - `fault-visibility.spec.ts` blocks non-GET (`:45-49`) and sends no POST.
  - `ad1202-bridge-stations`' `expandAll` (`:211-218`) reveals the new controls. They are named, and `:535` uses `arrayContaining`.
- **`?raw` guards:** `convertedAreas.guard.test.ts:19`, `:56` (BridgeFaults: `<textarea>`/`<button>` would be a violation; `Field`/`Textarea` match `:117`); `:15` and `App.bf710.test.tsx:45` (BridgePanel). `singleEntry.guard.ad1308.test.ts` scans for crew-room openers only.
- **Status-count pins:** grep `getAllByRole\('status'` in the bridge/approvals tests and the ad1202/fault specs → none.

## 6. Mutation table (M3)

**Rules (BF-1064 §6):**
- Count each `old` with `grep -c -F`; each must print 1 in its file.
- The baseline passes first.
- Restore the file after every row.
- A kill counts only when the failing test's name is the row's case.
- Record the base tree and each file's sha256. This is the campaign of record: a Builder whose files match does not repeat it.

**Part:** B1010A = M1's Vitest command 2.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| R1 | hook | `data => data.total === 0, controller.signal, tokenFetch,` | `data => data.total === 0, controller.signal,` | T1 |
| R2 | hook | `() => false, controller.signal, tokenFetch,` | `() => false, controller.signal,` | T1 |
| R3 | hook | `value.id === id && value.status === status` | `value.status === status` | T12 |
| R4 | hook | `{ refresh(); return { kind: 'resolved', status }; }` | `{ return { kind: 'resolved', status }; }` | T2 |
| R5 | faults | `(rows[index + 1] ?? rows[index - 1])` | `(rows[index - 1] ?? rows[index + 1])` | T2 |
| R6 | faults | `(rows[index + 1] ?? rows[index - 1])` | `(rows[index + 1])` | T5 |
| R7 | faults | `(total.current > 1 ? refreshButton.current : null)` | `(refreshButton.current)` | T3 |
| R8 | faults | `(total.current > 1 ? refreshButton.current : null)` | `(null)` | T4 |
| R9 | faults | `if (!text) {` | `if (false) {` | T6 |
| R10 | faults | `const text = reason.trim();` | `const text = reason;` | T2 |
| R11 | faults | `<Button pending={sending} onClick={() => { void order('dismissed'); }}` | `<Button onClick={() => { void order('dismissed'); }}` | T7 |
| R12 | faults | `readOnly={sending} ` | (empty) | T7 |
| R13 | faults | `{evidence && <FaultActions` | `{<FaultActions` | T11 |
| R14 | faults | `if (status === 403 && code === 'fault_resolution_requires_crew_scope_token') return TOKEN_REQUIRED;` | (empty) | T8 (token row) |
| R15 | faults | `if (target) target.focus(); else fallbackFocus();` | `if (target) target.focus();` | T3 |
| R16 | hook | `if (gone) { refresh(); return { kind: 'not_open' }; }` | `if (gone) { return { kind: 'not_open' }; }` | T9 |

R5 and R6 share an `old` and are applied one at a time; likewise R7 and R8. **Expected survivors:** none. Rerun the uniqueness count after any repair round.

## 7. The browser verification (M2): `ui/e2e/bf1010s2-fault-close-focus.spec.ts`

**Configs.** `ui/playwright.bf1010s2.config.ts` and `ui/vite.bf1010s2.config.ts` are copies of the bf1064 pair, changing:
- `PROBOS_BF1010S2_PORT`, default **5227**;
- `testMatch: 'bf1010s2-fault-close-focus.spec.ts'`;
- `outputDir: './test-results/bf1010s2'`;
- one project, `w1440`.

**Setup.** Copy `bf1064-pending-focus.spec.ts`'s `assetPaths` (`:65`), `deferred` (`:262`), `fixtures()` (`:302`), `attachJson`/`reportOnly` (`:351`, `:358`), the hooks (`:371-411`), `launcher`/`bridge` (`:417-418`) and `openApp` (`:421`), with these changes:
- The `GET /api/faults?limit=50&offset=0` fixture returns a module-level `rows` page. It is reset in `beforeEach` and built in code; the JSON fixture is not edited.
- Each `GET /api/faults/<id>` returns that row's detail.
- **Holding is an async fixture in the isolation map, never `page.route`.** `POST /api/faults/<id>/resolution` awaits a deferred the test settles, removes the row from `rows`, then returns the 200 body.
- The copied `afterEach` exempts only `^POST /api/faults/[0-9a-f]{12}/resolution$` from the write check.
- `sampleFocus` returns `aria-label`, else trimmed `textContent`, else `tagName`, after a double `requestAnimationFrame`.

| Case | Rows | Action | Hold samples (≥3 over 250 ms) | After release |
|---|---|---|---|---|
| B1 | 3 | expand row 2, type a reason, focus Dismiss, Enter | `Dismiss: not a fault` | focus `Behavior failure 3`; after 2 articles remain, unchanged |
| B2 | 1 | Mark repaired | `Mark repaired` | focus `Bridge`; after the Faults section is gone, unchanged |

- **Hard:** every sample; the final focus; one resolution POST per case; the POST body.
- **Report-only:** `browser.version()`; focusout events during the hold; the pressed button's `disabled`/`aria-busy` during the hold.
- **The rule.** A focus failure is a build defect: repair it in M2. If the §2 focus order itself cannot hold in Chromium, stop and report. A harness failure (escaped HTTP, a denied read, a timeout before the POST arrived) is fixed and rerun, never counted.

## 8. Milestones (each Builder delegation is bounded at about 150 tool calls)

Run commands from `ui/`. Before a browser run, check port 5227 is free (`netstat -ano | findstr :5227` shows no `LISTENING`).

| M | Files | Commands | Commit body records |
|---|---|---|---|
| M1 | `src/hooks/useFaultReports.ts`, `src/components/bridge/BridgeFaults.tsx`, `src/components/BridgePanel.tsx`, the new test file, `src/components/bridge/__tests__/BridgeFaults.test.tsx` | 1. `npx tsc -b` 2. `npx vitest run src/components/bridge/__tests__ src/components/ui/__tests__/convertedAreas.guard.test.ts src/__tests__/App.bf710.test.tsx src/components/approvals/__tests__/ApprovalsInBridge.test.tsx src/utils/__tests__/crewScopeFetch.test.ts` | cases (12 named, 21 runtime), pin P1 and its reason, S1's real refusal |
| M2 | `e2e/bf1010s2-fault-close-focus.spec.ts`, `playwright.bf1010s2.config.ts`, `vite.bf1010s2.config.ts` | `npx playwright test -c playwright.bf1010s2.config.ts`; `npx playwright test -c playwright.ad1202.config.ts`; `npx playwright test -c playwright.ad1207.config.ts` | Chromium version, each sample, each final focus, focusout count |
| M3 | this prompt's build notes, `PROGRESS.md`, `DECISIONS.md`, the ledger pair | §6 | the campaign of record |

**Leftovers (AD-1359).** Remove only what this change made unused; expected nothing. List each judgement you made where this prompt is silent.

## 9. What does not change

- Everything under `src/`, `tests/`, `config/` and `scripts/`.
- `crewScopeFetch.ts`, `resourceState.ts`, `components/ui/*`, `ad1207-faults.json`.
- Every other Bridge reader.
- `DECISIONS.md` gains only §11's entry.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1010 slice 2 (#1896), UI only. The expanded Bridge fault gets "Dismiss: not a fault" and "Mark repaired" under a required reason, posted to `POST /api/faults/{id}/resolution` with `jsonPost`. The fault list and detail reads carry the page's crew-scope token through a `typeof fetch` adapter. After a moved or no-longer-open outcome, focus moves to the next fault, else the previous, else Refresh, else the Bridge heading. Contract: `prompts/bf-1010-s2-bridge-fault-close.md`.
>
> **Properties.**
> 1. Production lines change only in `useFaultReports.ts`, `BridgeFaults.tsx` and `BridgePanel.tsx` (one prop). No file under `src/` (Python) or `tests/*.py` changes, and neither does `ad1207-faults.json`.
> 2. With no `?token` on the page, the reads' URLs and `signal` are unchanged and they carry no `Authorization`. With one, both reads and the POST carry `Bearer <token>`.
> 3. The POST body is exactly `{status, reason}`: `status` is one of the two literals; `reason` is trimmed, non-empty and at most 500. The URL is `/api/faults/<id>/resolution`.
> 4. No action control is ever natively disabled. `pending` holds only in flight; the reason is `readOnly`, never `disabled`.
> 5. A refusal starts no read and leaves focus on the pressed button. Moved, 404 `fault_not_found` and 409 `fault_not_open` start one re-read and move focus in §2's order.
> 6. Each refusal text is keyed on a code the route or `require_crew_scope` actually returns (cite the line).
> 7. `convertedAreas` stays at an empty allowlist.
> 8. P1 is the only edited existing assertion, with its reason inline.
> 9. The spec holds requests only through the isolation fixture map, exempts only the resolution POST key, and asserts its count.
> 10. Each mutation `old` occurs exactly once.
>
> **Tags.** Severity (Critical/High/Medium/Low), reach (ordinary or injected-only), regression (yes/no), and size where it applies. The Builder's listed judgements are attached for your Assumptions check.
>
> **Consumers.** `BridgePanel` (the Faults section and its heading), the AD-1202 Bridge specs, `fault-visibility.spec.ts`, the live crossing in `BridgeFaults.test.tsx`.
>
> **Live probes.** None.

## 11. Tracking (M3, in this order)

**Verify-first on the base.**
- `grep -c -F "### BF-1068 -- " DECISIONS.md` prints 1, and `PROGRESS.md:3` starts `**BF-1068 (2026-12-14)`.
- If they are absent (BF-1068 not merged), do not wait. Put the new entries at the top as below and report it; the orchestrator's merge before the gate puts them in order (newest merge first, ours above).

1. **This prompt:** append `## Build notes` with the campaign of record, M2's results and any departure, with evidence.
2. **`PROGRESS.md`:** a new top entry above BF-1068: `**BF-1010 slice 2 (2026-12-15), #1896 -- the Bridge dismisses a fault or marks it repaired, with a reason, and the fault reads carry the crew-scope token.**` Bullets:
   - Cause (§1);
   - Change (§2; rebuild `ui/dist`, no restart);
   - Tests (12 named, 21 runtime, P1, browser B1/B2 with the Chromium version);
   - The Captain sees (with no crew-scope token, the order shows how to set one);
   - Recorded, not done (F1; #1990 UH-F7);
   - Contract path.
3. **`DECISIONS.md`:** directly under `## Era V — Civilization (Phases 31-36)`, above BF-1068. ASCII:

   ### BF-1010 slice 2 -- the Bridge closes a fault with a required reason and no confirm step; focus moves to the next fault (2026-12-15, #1896)
   - **The rule.** Once its evidence is loaded, the expanded fault offers "Dismiss: not a fault" and "Mark repaired" under a required reason (1 to 500 characters, trimmed), posted with the page's crew-scope token as a bearer header. The fault list and detail reads carry the same token. After the order lands, or the route says the fault is no longer open, focus moves to the next fault, else the previous, else Refresh fault reports while faults remain on other pages, else the Bridge heading. A refusal leaves focus on the pressed button and shows the route's reason.
   - **Why.** The order deletes nothing: the record and evidence stay, the route audits it, and a recurrence opens a new fault. So the typed reason is the deliberate step, and a confirm would add a focus move that protects nothing. Without the token on the reads, the list the Captain acts from is refused as soon as he configures the token the order requires.
   - **Rejected.** A ConfirmStrip (it exists for destructive deletes); a token field in the HXI (a credential-storage change, the Captain's); removing the row before the re-read (it breaks the list's count check); widening `requestResource`'s `fetchImpl` type (a shared signature for one caller).
4. **`docs/development/roadmap.md`:** no row (BF-1064 §11 item 4).
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` without `--online` (offline, as BF-1064 §11 item 5).
6. **One documents commit:** stage by path; never `git add -A`.
7. **Verify:** `gen_ad_ledger.py --check` exits 0.

## 12. Follow-up F1 (the orchestrator files it after the merge, after a duplicate search)

When a list poll removes a fault row while focus is inside it (its disclosure, link, reason field or buttons), focus drops to `body`. This is pre-existing for the disclosure. A second actor closing the fault, or the startup reclassification, can now hit the reason field too. A fix would apply §2's focus order on any removal of the focused row.

## 13. PR text rules

- **Subject:** no `AD-`/`BF-`, and none of close, fix or resolve. Example: `HXI: the Bridge can dismiss a fault or mark it repaired, with a reason`.
- **Body:**
  - UI only; rebuild `ui/dist`, no restart.
  - B1/B2 results with the Chromium version.
  - Decided by the Architect: no confirm step; the reads carry the token; the focus order.
  - Review rounds and `Size findings: <n>`.
  - The broad gate's label `bf-1010-s2`, kind `full`, and its worker count.
  - F1 to be filed.
  - The live check below.
  - The body ends `Refs #1896.`
- **The live check (the Captain's actions, not decisions):**
  1. A vessel restart for slice 1's start log line and an empty Bridge, after which #1896 closes.
  2. To use the actions: `probos crew-token set`, then open the HXI with `?token=<token>`. Once a token is set, other Bridge readers may show "Access denied" until #1990 UH-F7.
- Before the merge: `scripts/nightly_status.py --check-merge`.

## 14. Acceptance criteria

1. `grep -c -F "tokenFetch," ui/src/hooks/useFaultReports.ts` prints 2. `grep -c -F "<textarea" ui/src/components/bridge/BridgeFaults.tsx` and `grep -c -F "<button"` each print 0.
2. Each §6 `old` prints 1 with `grep -c -F` in its file.
3. `git diff --name-only origin/main...HEAD` lists exactly 13 files: M1's 5, M2's 3, this prompt, `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
4. All M1 and M2 commands exit 0; S1 sees the real 403 refusal.
5. The campaign of record shows 16 of 16 rows killed by their named case.
6. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1010 slice 2 -- " DECISIONS.md` prints 1.
7. The broad gate is green with a receipt: `scripts/run_test_gate.py --label bf-1010-s2 --receipt logs/gates/bf-1010-s2.receipt.json`.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Prior Art and Blind Spots

- **External.**
  - Roselli recommends focus on the prior equivalent control or its container ([link](https://adrianroselli.com/2023/08/where-to-put-focus-when-deleting-a-thing.html)).
  - Arizona's guide gives next item, else previous, else container ([link](https://accessibility.arizona.edu/web-apps/focus-management)).
  - A WebAIM thread says focus should stay in the reading flow ([link](https://webaim.org/discussion/mail_message?id=27980)).
  - **Adopted: next first.** The fault list is a triage queue read top-down, so the next fault is the next decision. The "container" is the Bridge heading, because the Faults section unmounts when empty.
- **Internal.** `LessonRecordings.tsx:125-134` (token wording, adopted), `ConfirmStrip.tsx` (rejected, §2), BF-1064 / AD-1202 1b `pending` (adopted), `BridgeSystem.tsx:126-145` (Field + pending precedent).
- **Reference-project review:** skipped, this is a bug fix (date used 2026-12-15).
- **Blind spots covered:**
  - a second actor (409, T9);
  - a token rotated mid-session (401 on the POST is shown; the next poll's existing `deny()` takes over);
  - `fault_resolution_requires_bearer_header` cannot happen from this UI (`crewScopeFetch.ts:14` always sends the header when a page token exists, and without one `auth.py:66-69` answers first): generic text, T8;
  - UTF-16 `maxLength` is never laxer than the route's code-point limit;
  - a double press (T7).
- **Accepted:**
  - the "Fault order status" announcement is lost when the section unmounts on the last fault (focus lands on the heading, and the section's disappearance is the visible confirmation);
  - F1.

## 16. Verified Against Codebase (2026-12-15, `7d78205b9`; `origin/main` `798d32bf7`)

```
Read src/probos/routers/faults.py (whole)
  28: dependencies=[Depends(require_crew_scope)]   86-96: status Literal, reason 1..500, strip, reason_required
  99-106: FaultResolution   142: fault_store_unavailable   153-154: the two 403 codes   158-170: _captain_order
  261: GET ""   283: GET /{fault_id}   323: POST /{fault_id}/resolution   349: 404   355-358: 503 not_written   362: 409   368: audit
Read src/probos/routers/auth.py:1-100
  52-53: locked -> 403   55-56: no token -> pass   59-69: Bearer, else ?token, else 401 missing_or_malformed_authorization   71-72: 401 invalid_token
grep "def list_open|def get\(" src/probos/fault_report.py  -> 1091-1094 open/diagnosing only; 1102 get
grep "\.resolve\(" src/probos/*fault*.py  -> fault_report.py:611, routers/faults.py:351
Read ui/src/utils/crewScopeFetch.ts  -> 5-7 pageToken; 11-16 crewScopeFetch(input: string, ...); 18-24 jsonPost; 27 readJson; 47 errorCode
Read ui/src/utils/resourceState.ts:60-166  -> 68 401/403 -> unauthorized; 93 fetchImpl = fetch; 109 fetchImpl(url, { signal })
Read ui/src/hooks/useFaultReports.ts  -> 47-57 FaultReports; 60 LIST; 100-106 validFaultList; 151-159 deny; 184-188, 228-232 reads; 190 deny; 194 clearSelection; 249-256 refresh; 264 return
Read ui/src/components/bridge/BridgeFaults.tsx  -> 54 signature; 59 root; 61-66 status; 67-70 IconButton; 77 data-fault-id; 79 Disclosure; 85-88 IssueLink; 89-97 region; 96 Detail
grep "faultsEmpty|headingRef|lifecycle =" ui/src/components/BridgePanel.tsx  -> 269, 285, 337-343, 431-435 (h2 tabIndex -1), 532, 540
grep "pending|aria-disabled" ui/src/components/ui/Button.tsx  -> 47, 50, 53-54, 65-66, 74
Read ui/src/components/ui/{Field,Textarea,ConfirmStrip,Disclosure}.tsx; grep ControlName Input.tsx:3-6; IconButton.tsx:3,8 (rest incl. ref)
Read ui/src/components/ui/__tests__/convertedAreas.guard.test.ts:90-302  -> 113-117 FORM_TAGS / SHARED_CONTROL_IMPORT; 298 ALLOWLIST length 0
grep bridgeSource ui/src/__tests__/App.bf710.test.tsx -> 45, 78-80 (return-tree anchor)
Read ui/src/components/bridge/__tests__/BridgeFaults.test.tsx  -> 42-52 transport; 90-92 Tab to link; 503 live crossing; 540; 587-588 POST count 2
Read BridgeSystemComms.ad1202.test.tsx:250-324 (314 fields 4, row collapsed); BridgeEnvironmentFeed.ad1202.test.tsx:500-544
Read ui/e2e/ad1202-bridge-stations.spec.ts:205-339, 478-543; ui/e2e/fault-visibility.spec.ts:1-80, 150-191
Read ui/e2e/_helpers.ts:1-26, 134-318  -> 139 fixtures map; 226-277 route; 315-317 escapedHttp
grep port ui/*.config.ts  -> 5221, 5223, 5225 taken
Read ui/src/components/profile/lessons/LessonRecordings.tsx:118-147; ui/src/hooks/useConsultedTrace.ts:284-301 (typeof fetch adapter)
Read tests/test_ad1207_fault_visibility.py:740-839  -> 805-819 request(method, path, body), no headers
Read ui/src/components/ui/overlay.ts:40-129  -> no focus-loss recovery
```

### Absence Verified (2026-12-15)

```
CLAIM: nothing in ui/ calls the resolution route
RUN:   Grep "/resolution|resolveFault|fault_resolution" ui/ (node_modules excluded)
FOUND: no matches            HOLDS: yes
CLAIM: the HXI has no token field or token storage
RUN:   Grep "get\('token'\)|localStorage.*token|crew.?scope.?token|crewScopeToken" (-i) ui/src, tests excluded
FOUND: URL readers only (crewScopeFetch.ts:6, useConsultedTrace.ts:79, useWebSocket.ts:11, BridgeNotifications.tsx:38, threadApi.ts:101), plus copy and comments
HOLDS: yes
CLAIM: no caller passes crewScopeFetch as a fetchImpl
RUN:   Grep "fetchImpl|typeof fetch" ui/src, tests excluded
FOUND: meetingVoice, lipSyncCapture, useConsultedTrace, useProfileResource, ClinicalPanel, DesktopConsole, workItemReconciliation, resourceState, SkillRequestPanel; none uses crewScopeFetch
HOLDS: yes
CLAIM: BridgePanel is the only consumer of useFaultReports and the only renderer of BridgeFaults
RUN:   Grep "useFaultReports|BridgeFaults" ui/
FOUND: BridgePanel.tsx:9-10, 267, 540; type imports in 3 tests; the convertedAreas guard
HOLDS: yes
CLAIM: no bridge test or spec counts status regions
RUN:   Grep "getAllByRole\('status'|role=\"status\"\]" bridge/approvals tests, ad1202 and fault specs
FOUND: no matches            HOLDS: yes
```

### Builder verify-first steps (run on the actual base; report any difference before editing)

1. `git log -1 --format=%H origin/main`, then the §11 BF-1068 check.
2. Re-grep each anchor in §3 (`controller.signal,` at `:187` and `:231`, `<BridgeFaults reports={faultReports} />`, `headingRef`) and each §6 `old` after the build.
3. Check port 5227 is free before M2.

## Build notes

**Built 2026-12-15 (UTC) by Builders on `claude-sonnet-5.5`, from `origin/main` `60b7e2c6e` (BF-1068, merged as #2163).** Commits on the branch: this prompt `2846ac2a5`, M1 `8f1ede133`, M2 `f8656fae7` (tree `8a77d541727fd6ccba1789422d60a0f3cbc01e4d`) and the documents commit. The readings the Builders took where this prompt is silent are in the M1 and M2 commit bodies (`git show -s 8f1ede133 f8656fae7`). Leftovers (AD-1359): none; every import M1 added has a use in its file, and the nine lines it removed were replaced in place.

**M1 (§3, §4).** `tsc -b` exit 0; the §8 command 2 Vitest set 17 files, 317 tests passed (baseline 16 files, 296: the 12 named cases are 21 runtime tests). Pin P1: the live crossing in `BridgeFaults.test.tsx` now presses Dismiss against the real route, which refuses with 403 `fault_resolution_requires_crew_scope_token` with the store snapshot unchanged, and the POST count is 3. Criterion 1 holds on `f8656fae7`: `grep -c -F "tokenFetch,"` prints 2 in the hook, and `<textarea` and `<button` print 0 in `BridgeFaults.tsx` (case-sensitive: `<Textarea` and `<Button` are the shared components).

**Departure: the `row(n)` helper (§4).** The prompt's formula builds an id and a signature that fail `validSummary` for n >= 10, and T4 uses 51 rows. The test slices the id to its last 12 characters and the signature to its last 64; for n < 10 the result is identical, so T2's literal URL stands.

**M2, the measurement (§7).** Chromium 148.0.7778.96, project w1440, port 5227. The Builder ran the spec twice in a row (12.3 s each, green), and the orchestrator once on the frozen files (12.7 s, green). A hold sample is `document.activeElement` after a double animation frame.

| Case | Hold samples | Landing and final focus | Resolution POSTs | During the hold: `disabled` / `aria-disabled` / `aria-busy` | focusout |
|---|---|---|---|---|---|
| B1 | 3 over about 390 ms, all `Dismiss: not a fault` | `Behavior failure 3`; 2 articles remain, unchanged | 1, body `{status, reason}` | false / true / true | 1, in the release phase |
| B2 | 3 over about 360 ms, all `Mark repaired` | `Bridge`; the Faults section is gone, unchanged | 1, body `{status, reason}` | false / true / true | 1, in the release phase |

No production repair was needed: the §2 focus order holds in Chromium as written. The Builder's negative controls (spec only, reverted by hash): a blur during B1's hold, and a mismatched answer id in B2, each fail their hard samples. `ad1207`, the other spec that answers the fault list: 4 passed. `ad1202` could not run in this work tree (every test fails at app boot on a denied `/@fs/` read, because `ui/node_modules` is a junction into another work tree). In the Playwright lab (a real `node_modules`, with `src` and `e2e` synced from an export of `f8656fae7`) it ran: `ad1202` 40 passed in 1.3 min, `ad1207` 4 passed, and the new spec passed there too.

**Recorded, not done: F1 and its sibling (§12).** M2's negative control shows that an accepted order whose answer is not this order's (`unconfirmed`, `BridgeFaults.tsx:104`) refreshes the list without moving focus, so the poll that removes the row drops focus to `body`. That is F1's family (a removal of the focused row by anything other than the order the Bridge moved focus for). The orchestrator files both after the merge.

**The campaign of record (§6).** Base: the M2 commit `f8656fae7`, tree `8a77d541727fd6ccba1789422d60a0f3cbc01e4d`; `useFaultReports.ts` sha256 `8a954d424f339cc7945378128663949923cf33bc431b0deacbf0c4abfd44f648`; `BridgeFaults.tsx` sha256 `669151784197e1d660d87cfcfb4f34d49bfec56da852b435473e6f6cecc1d559` (the campaign export's copies of all five M1 files were compared with the worktree's after the run: equal). Run on 2026-12-15 (UTC) in an export of that commit (`ui`, `src` and the whole `tests/`, because the live crossing in `BridgeFaults.test.tsx` starts the repo's Python test bridge and imports `tests.test_ad1207_fault_visibility` and `tests.test_ad1205_fault_paths`; `node_modules` by junction). The harness refuses a row unless its `old` occurs exactly once and the file equals the candidate's blob, and it restores the file and compares it by hash after every row (0 restore failures in 16 row runs). It ran in two passes: R1 to R13 (13:45Z to 13:56Z), then R14 to R16 (13:57Z to 14:00Z), because the first pass stopped printing R14's failing list (the live crossing's title contains `→`, which the Windows console code page cannot encode); the export was restored and verified by hash between them, and the second pass ran with `PYTHONIOENCODING=utf-8`. Baselines: B1010A `Tests  317 passed (317)` in both passes.

| Row | Result | Named case among the failures |
|---|---|---|
| R1 | KILLED | T1: 1 failed, 316 passed |
| R2 | KILLED | T1: 1 failed, 316 passed |
| R3 | KILLED | T12: 1 failed, 316 passed |
| R4 | KILLED | T2 among 5 failed (also T3, T4, T5, T7) |
| R5 | KILLED | T2 among 3 failed (also T9 twice) |
| R6 | KILLED | T5: 1 failed, 316 passed |
| R7 | KILLED | T3: 1 failed, 316 passed |
| R8 | KILLED | T4: 1 failed, 316 passed |
| R9 | KILLED | T6: 1 failed, 316 passed |
| R10 | KILLED | T2 among 2 failed (also T6) |
| R11 | KILLED | T7: 1 failed, 316 passed |
| R12 | KILLED | T7: 1 failed, 316 passed |
| R13 | KILLED | T11: 1 failed, 316 passed |
| R14 | KILLED | T8's `'403 token required'` row among 2 failed (also the live crossing, pin P1) |
| R15 | KILLED | T3: 1 failed, 316 passed |
| R16 | KILLED | T9, both the `'404 fault_not_found'` and the `'409 fault_not_open'` rows: 2 failed, 315 passed |

No row survived. Criterion 5 holds: 16 of 16 rows killed by their named case.
