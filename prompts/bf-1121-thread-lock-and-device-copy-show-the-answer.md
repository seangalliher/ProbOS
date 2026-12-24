# BF-1121 -- A Ward Room thread's lock changes only when the vessel's answer says so, on the Bridge and on the System view, and the device card says when the browser did not copy its address (#2034 F28, F39 in part)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-23
**Status:** Ready for review. Written against `origin/main` `7d7d546a6162224d3206eee0e34bcca8cb970cc7`. If a blob differs from §15 at the build base, re-anchor mechanically, and ask the Architect if a design point moves.
**Dependencies:** none. BF-1122 depends on this change. No file is shared with BF-1119 or BF-1120.
**Estimated tests:** §4. 23 new test instances (23 red, 0 green) in 3 existing test files. Two existing cases change their setup or an assertion and stay green before and after.
**Save as:** `prompts/bf-1121-thread-lock-and-device-copy-show-the-answer.md`

## 0. Scope

**In scope (UI only):** the thread lock's two sites, and the Connect a Device card's Copy.

Files:
- production:
  - `ui/src/components/bridge/bridgeWrites.ts`
  - `ui/src/components/bridge/useThreadLocks.ts` (new)
  - `ui/src/components/bridge/BridgeSystem.tsx`
  - `ui/src/components/bridge/FullSystem.tsx`
  - `ui/src/components/bridge/ConnectPhoneCard.tsx`
- tests:
  - `ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx`
  - `ui/src/components/bridge/FullSystem.test.tsx`
  - `ui/src/components/bridge/__tests__/ConnectPhoneCard.test.tsx`

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `useStore.ts`, `utils/crewScopeFetch.ts` and `components/ui/clipboard.ts` (the last two are imported only);
- the build queue's Approve and Reject (BF-1122), the rank changes (wave 3), the thread lists' reads (§9);
- every test file not named above, and shipped contracts under `prompts/`.

## 1. Problem (anchors in `7d7d546a6`)

1. **The lock flips whatever came back.** `BridgeSystem.tsx:197-209` and `FullSystem.tsx:104-116` await the `PATCH`, do not read the answer, and set `locked: !currently`. After a 404, a 500 or a 401 the icon shows a lock the vessel may not hold. A rejected fetch is swallowed.
2. **The route** (`src/probos/routers/wardroom.py:317-328`) answers the thread, with its `locked`. Its own errors carry a string `detail`: 503 `Ward Room not available`, 404 `Thread not found`.
3. **An error answer does not say whether the lock changed.** The store commits the `UPDATE` (`src/probos/ward_room/threads.py:761-762`), then reads the row back and emits an event (`:764-785`). A failure there is a 500 after the change.
4. **The route has no crew-scope check, and its two sites send no token** (#2034 F277). The HXI sites send the token first; the main lane gates the route after.
5. **F28.** `ConnectPhoneCard.tsx:70` awaits `navigator.clipboard?.writeText(url)`. On a page with no clipboard, such as an `http` address on the LAN, that is `await undefined`: it succeeds, and the check mark shows. A refused write is swallowed (`:73-75`). `copyText` (`ui/clipboard.ts:10`) already answers whether the browser confirmed the copy.

## 2. Solution (where another section restates a rule, this section governs)

1. **A row's lock changes only when the answer is OK and its `locked` is what was asked.** Every other answer leaves the row as it was and shows a text under it.
2. **The texts.** `<Name>` is `Lock` or `Unlock`; `<state>` is `locked` or `unlocked`:

   | Answer | Text |
   |---|---|
   | none | `<Name> got no answer from the vessel. The thread may still have been <state>.` |
   | a refusal by the crew-scope check | the words of `crewScopeRefusal` |
   | another error with a reason | `The vessel did not confirm <Name> (<status>: <reason>).` |
   | another error with no reason | `The vessel did not confirm <Name> (<status>). The thread may still have been <state>.` |
   | OK, and `locked` is not what was asked | `The vessel's answer does not say that the thread was <state>.` |

3. **Each surface holds its locks' writes by thread id** in a `NotificationWrites` of its own (`useThreadLocks`). While a thread's write runs, its control is pending and a press sends nothing. A press clears that row's earlier text. Other rows are not affected.
4. **The request** goes through `sendWrite`, so it carries the page's crew-scope token when the page address has one. Its URL, method, body and `Content-Type` are the base's.
5. **Copy** goes through `copyText`, and a rejected `copyText` counts as not confirmed. The card shows what came of the latest press, and the result of an earlier one is ignored. A confirmed copy shows the check mark for 1.5 s, or until the next press. Otherwise the card shows `The browser did not copy the address. Select it and copy it by hand.` until the next press. The check mark's timer ends with the next press or when the card goes away.
6. **At idle (no text, nothing running)** the rendered markup is the base's. §12 measures it.
7. **When the surface goes away** (Communications collapses, or the System view is left), its pending states and texts go. The next visit reads the thread list again. A write is not cancelled.

**Rejected:**
- An `ok` check that then flips to `!currently`: the answer carries the vessel's own value.
- A flip on the press, reverted on failure: it shows a state the vessel may not hold.
- "Refused" in the error texts: §1 item 3.
- A module-wide store: two hosts, or two tests, with the same thread id would share entries (BF-1116 §2).
- The shared `Button` in the System view: its 24 px minimum makes every row taller at idle. The plain button gets `aria-busy` and `aria-disabled`, and `useThreadLocks` drops the press.
- A success text for the lock: the icon and the control's name change.

*Decided by the Architect within the delegated envelope:* UI wording, pending states and a shared hook. No control is weakened.

## 3. The change

### 3.1 `ui/src/components/bridge/bridgeWrites.ts`

**BW-E1**
SEARCH:
```ts
 * route's own outcomes. `NotificationWrites` holds the notification cards' writes by notification id, so a write
 * outlives the card that started it. */

import { crewScopeFetch, crewScopeRefusal, readJson } from '../../utils/crewScopeFetch';
```
REPLACE:
```ts
 * route's own outcomes. `NotificationWrites` holds the notification cards' writes by notification id, so a write
 * outlives the card that started it. BF-1121 (#2034 F39): for a route that can fail after its effect, an HTTP error that
 * is not a crew-scope refusal reads "did not confirm" (`unconfirmedNote`), not "refused". */

import { crewScopeFetch, crewScopeRefusal, errorCode, readJson } from '../../utils/crewScopeFetch';
```

**BW-E2**
SEARCH:
```ts
/** One notification's write: `busy` while its request runs, then the text for the vessel's answer (`null`: none). */
interface NotificationWrite {
```
REPLACE:
```ts
/** The text for an answer that is missing or not OK, for a route that can fail after its effect. `uncertain` is the
 *  sentence about that effect; it is left out when the answer names a reason. */
export function unconfirmedNote(answer: WriteAnswer, name: string, uncertain: string): string {
  if (answer.status === null) return `${name} got no answer from the vessel. ${uncertain}`;
  const refusal = crewScopeRefusal(answer.status, answer.body);
  if (refusal) return refusal;
  const reason = errorCode(answer.body);
  return reason
    ? `The vessel did not confirm ${name} (${answer.status}: ${reason}).`
    : `The vessel did not confirm ${name} (${answer.status}). ${uncertain}`;
}

/** Lock and Unlock: `PATCH /api/wardroom/threads/{id}` answers the thread (`routers/wardroom.py:317-328`). It commits the
 *  change before it reads the thread back (`ward_room/threads.py:761-785`). `null`: the answer says the thread is as asked. */
export function threadLockNote(answer: WriteAnswer, locked: boolean): string | null {
  const name = locked ? 'Lock' : 'Unlock';
  const state = locked ? 'locked' : 'unlocked';
  if (!answer.ok) return unconfirmedNote(answer, name, `The thread may still have been ${state}.`);
  return fields(answer.body)?.locked === locked ? null : `The vessel's answer does not say that the thread was ${state}.`;
}

/** One notification's write: `busy` while its request runs, then the text for the vessel's answer (`null`: none). */
interface NotificationWrite {
```

**BW-E3**
SEARCH:
```ts
 *  pending state and its text across that move. A card mounted without one holds its own. Read with
 *  `useSyncExternalStore`. */
```
REPLACE:
```ts
 *  pending state and its text across that move. A card mounted without one holds its own. `useThreadLocks` holds one for
 *  its rows, by thread id (BF-1121). Read with `useSyncExternalStore`. */
```

### 3.2 `ui/src/components/bridge/useThreadLocks.ts`

**UL (new file `ui/src/components/bridge/useThreadLocks.ts`):**
```ts
/* BF-1121 (#2034 F39): the Ward Room thread lock of the Bridge and of the System view. Each surface holds its own writes,
 * by thread id. A row changes only when the vessel's answer says that its thread is as asked (`threadLockNote`). */

import { useState, useSyncExternalStore } from 'react';
import { NotificationWrites, threadLockNote } from './bridgeWrites';

/** `lockOf(id)` is a thread's write: `busy` while it runs, then the text to show under its row. `toggleLock` sends one
 *  request per thread at a time, and calls `onLocked` with the state the vessel's answer confirmed. */
export function useThreadLocks(onLocked: (threadId: string, locked: boolean) => void): {
  lockOf: (threadId: string) => { busy: boolean; text: string | null };
  toggleLock: (threadId: string, currently: boolean) => Promise<void>;
} {
  const [locks] = useState(() => new NotificationWrites());
  useSyncExternalStore(locks.subscribe, locks.snapshot);

  const toggleLock = async (threadId: string, currently: boolean): Promise<void> => {
    if (locks.get(threadId).busy) return;
    await locks.run(threadId, `/api/wardroom/threads/${threadId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ locked: !currently }),
    }, (answer) => {
      const note = threadLockNote(answer, !currently);
      if (note === null) onLocked(threadId, !currently);
      return note;
    });
  };

  return { lockOf: (threadId: string) => locks.get(threadId), toggleLock };
}
```

### 3.3 `ui/src/components/bridge/BridgeSystem.tsx`

**BS-E1**
SEARCH:
```tsx
import { sendWrite, shutdownNote } from './bridgeWrites';
```
REPLACE:
```tsx
import { sendWrite, shutdownNote } from './bridgeWrites';
import { useThreadLocks } from './useThreadLocks';
```

**BS-E2**
SEARCH:
```tsx
  const toggleLock = async (threadId: string, currently: boolean) => {
    try {
      await fetch(`/api/wardroom/threads/${threadId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ locked: !currently }),
      });
      setThreads(prev => prev.map(t =>
        t.id === threadId ? { ...t, locked: !currently } : t
      ));
    } catch { /* swallow */ }
  };
```
REPLACE:
```tsx
  // BF-1121 (#2034 F39): the row changes when the vessel's answer says so; any other answer shows under the row.
  const { lockOf, toggleLock } = useThreadLocks((threadId, locked) => {
    setThreads(prev => prev.map(t => (t.id === threadId ? { ...t, locked } : t)));
  });
```

**BS-E3**
SEARCH:
```tsx
        <div key={t.id} style={{
          display: 'flex', alignItems: 'center', gap: 6,
          padding: '3px 0', borderBottom: '1px solid rgba(255,255,255,0.04)',
        }}>
```
REPLACE:
```tsx
        <div key={t.id} style={{
          display: 'flex', flexWrap: lockOf(t.id).text ? 'wrap' : undefined, alignItems: 'center', gap: 6,
          padding: '3px 0', borderBottom: '1px solid rgba(255,255,255,0.04)',
        }}>
```

**BS-E4**
SEARCH:
```tsx
            label={`${t.locked ? 'Unlock' : 'Lock'} thread ${t.title}`}
            onClick={() => toggleLock(t.id, t.locked)}
```
REPLACE:
```tsx
            label={`${t.locked ? 'Unlock' : 'Lock'} thread ${t.title}`}
            pending={lockOf(t.id).busy}
            onClick={() => toggleLock(t.id, t.locked)}
```

**BS-E5**
SEARCH:
```tsx
            {t.locked ? <Lock size={11} /> : <Unlock size={11} />}
          </IconButton>
```
REPLACE:
```tsx
            {t.locked ? <Lock size={11} /> : <Unlock size={11} />}
          </IconButton>
          {lockOf(t.id).text && (
            <div role="status" data-testid="bridge-lock-status" style={{ flexBasis: '100%', fontSize: 10, color: '#bbb', overflowWrap: 'anywhere' }}>
              {lockOf(t.id).text}
            </div>
          )}
```

### 3.4 `ui/src/components/bridge/FullSystem.tsx`

**FS-E1**
SEARCH:
```tsx
import { sendWrite, shutdownNote } from './bridgeWrites';
```
REPLACE:
```tsx
import { sendWrite, shutdownNote } from './bridgeWrites';
import { useThreadLocks } from './useThreadLocks';
```

**FS-E2**
SEARCH:
```tsx
  const toggleLock = async (threadId: string, currently: boolean) => {
    try {
      await fetch(`/api/wardroom/threads/${threadId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ locked: !currently }),
      });
      setThreads(prev => prev.map(t =>
        t.id === threadId ? { ...t, locked: !currently } : t
      ));
    } catch { /* swallow */ }
  };
```
REPLACE:
```tsx
  // BF-1121 (#2034 F39): the row changes when the vessel's answer says so; any other answer shows under the row.
  const { lockOf, toggleLock } = useThreadLocks((threadId, locked) => {
    setThreads(prev => prev.map(t => (t.id === threadId ? { ...t, locked } : t)));
  });
```

**FS-E3**
SEARCH:
```tsx
                onClick={() => toggleLock(t.id, t.locked)}
                title={t.locked ? 'Unlock thread' : 'Lock thread'}
```
REPLACE:
```tsx
                onClick={() => toggleLock(t.id, t.locked)}
                aria-busy={lockOf(t.id).busy || undefined}
                aria-disabled={lockOf(t.id).busy || undefined}
                title={t.locked ? 'Unlock thread' : 'Lock thread'}
```

**FS-E4**
SEARCH:
```tsx
                  color: t.locked ? '#f0b060' : '#444',
                  cursor: 'pointer', fontSize: 10, padding: 0,
```
REPLACE:
```tsx
                  color: t.locked ? '#f0b060' : '#444',
                  cursor: lockOf(t.id).busy ? 'wait' : 'pointer', fontSize: 10, padding: 0,
```

**FS-E5**
SEARCH:
```tsx
                {t.locked ? <Unlock size={10} /> : <Lock size={10} />}
              </button>
            </div>
```
REPLACE:
```tsx
                {t.locked ? <Unlock size={10} /> : <Lock size={10} />}
              </button>
            </div>
            {lockOf(t.id).text && (
              <div key={`${t.id}-lock-status`} role="status" data-testid="system-lock-status" style={{
                gridColumn: '1 / -1', padding: '4px 6px 6px', color: '#bbb', overflowWrap: 'anywhere',
              }}>
                {lockOf(t.id).text}
              </div>
            )}
```

### 3.5 `ui/src/components/bridge/ConnectPhoneCard.tsx`

**CP-E1**
SEARCH:
```tsx
 * HXI #3: inline stroke-SVG glyphs only (no emoji), amber/blue palette. The
 * clipboard write is guarded (honest-degrade on an insecure context / old
 * browser — no throw).
 */
```
REPLACE:
```tsx
 * HXI #3: inline stroke-SVG glyphs only (no emoji), amber/blue palette. The
 * copy goes through `copyText`: the check mark shows only when the browser
 * confirmed it, and otherwise the card says so (BF-1121, #2034 F28).
 */
```

**CP-E2**
SEARCH:
```tsx
import { useState } from 'react';
import type { ReactElement } from 'react';
import { QRCodeSVG } from 'qrcode.react';
import { Check } from '../icons/Glyphs';
```
REPLACE:
```tsx
import { useEffect, useRef, useState } from 'react';
import type { ReactElement } from 'react';
import { QRCodeSVG } from 'qrcode.react';
import { Check } from '../icons/Glyphs';
import { copyText } from '../ui/clipboard';
```

**CP-E3**
SEARCH:
```tsx
  const [copied, setCopied] = useState(false);
```
REPLACE:
```tsx
  // BF-1121: what came of the latest press. The check mark goes after 1.5 s; the text stays until the next press.
  const [copy, setCopy] = useState<'copied' | 'not copied' | null>(null);
  const presses = useRef(0);
  useEffect(() => {
    if (copy !== 'copied') return undefined;
    const timer = window.setTimeout(() => setCopy(null), 1500);
    return () => window.clearTimeout(timer);
  }, [copy]);
```

**CP-E4**
SEARCH:
```tsx
    try {
      await navigator.clipboard?.writeText(url);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard unavailable (insecure context / old browser) — log-and-degrade, no throw */
    }
```
REPLACE:
```tsx
    presses.current += 1;
    const press = presses.current;
    setCopy(null);
    // `copyText` logs a refused write. If that log throws, `copyText` rejects, and the copy is not confirmed either.
    const confirmed = await copyText(url).catch(() => false);
    if (press === presses.current) setCopy(confirmed ? 'copied' : 'not copied');
```

**CP-E5**
SEARCH:
```tsx
          {copied ? <Check size={14} style={{ color: ACTIVE_AMBER }} /> : <CopyGlyph />}
        </button>
      </div>
```
REPLACE:
```tsx
          {copy === 'copied' ? <Check size={14} style={{ color: ACTIVE_AMBER }} /> : <CopyGlyph />}
        </button>
      </div>
      {copy === 'not copied' && (
        <div role="status" data-testid="connect-phone-copy-status" style={{ color: '#bbb', fontSize: 11, marginTop: 6, padding: '0 2px', overflowWrap: 'anywhere' }}>
          The browser did not copy the address. Select it and copy it by hand.
        </div>
      )}
```

## 4. Tests

**Test files (keys).** A block whose id begins with one of these keys is a test block:

| Test file |
|---|
| T1 `ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx` |
| T2 `ui/src/components/bridge/FullSystem.test.tsx` |
| T3 `ui/src/components/bridge/__tests__/ConnectPhoneCard.test.tsx` |

**Stages.** Stage `tests` is the blocks annotated `(M1)`, and stage `final` is every block.
- stage `tests` = T1-E1, T1-E2, T1-E3, T2-E1, T3-E1, T3-E2, T3-E3, T3-E4, T3-E5;
- stage `final` = every block (adding BW-E1 to BW-E3, UL, BS-E1 to BS-E5, FS-E1 to FS-E5, CP-E1 to CP-E5).

**Harness notes.**
- An OK answer to the lock is the thread, as the route sends it. An error has the routes' `{"detail": ...}`, or the plain text of an unhandled 500.
- L-B2 and L-S2 hold a request, and C-4 holds two clipboard writes. The press that starts each is inside the `try`, and the `finally` releases it.
- L-B1 and L-S1 assert that one request went to the lock's path before they read the text.
- The copy glyph is two `<rect>` elements and the check mark is one `<path>`. The C-cases compare the list of shapes the button draws, so an empty button matches neither.
- C-5 and C-6 use fake timers, which their `afterEach` puts back.
- jsdom has no `isSecureContext`; T3's `browser` helper sets it, and the `afterEach` puts it back.

| Case | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|
| L-B1 (7 rows) | red | premise: one request. `findByTestId('bridge-lock-status')` rejects |
| L-B2 | red | premise: one request, answered 500. `findByTestId('bridge-lock-status')` rejects |
| L-B3 (2 pages) | red | premise: one request to the path. The comparison of the `init` fails: the base's has no `mode`, `redirect` or `cache`, and no `authorization` on the page with `?token=` |
| L-S1 (2 rows) | red | premise: one request. `findByTestId('system-lock-status')` rejects |
| L-S2 | red | as L-B2, with `system-lock-status` |
| L-S3 (2 pages) | red | as L-B3 |
| C-1 (3 rows) | red | premise: the copy glyph shows, and after the press one write was attempted (none in the first row, which has no clipboard). `findByTestId('connect-phone-copy-status')` rejects. The base shows the check mark for the first row and nothing for the other two |
| C-2 | red | as C-1's first row |
| C-3 | red | premise: one write, and the check mark shows after it. `findByTestId('connect-phone-copy-status')` rejects |
| C-4 | red | premise: two writes. `findByTestId('connect-phone-copy-status')` rejects |
| C-5 | red | premise: the check mark shows after the first copy, and two writes after the second. 1,499 ms after the second copy the button draws the copy glyph: the base's first timer removed the check mark |
| C-6 | red | premise: the check mark shows and one timer is pending. After the unmount `toBe(0)` fails: the base leaves its timer |

Totals: 23 new instances (T1 10, T2 5, T3 8), 23 red, 0 green. An OK answer that is not a thread has a row in L-B1 only: both surfaces take that text from `threadLockNote`, and L-S1 covers how the System view shows a text.

**Changed existing cases, green before and after:** T1's icon-button case (its lock now gets a thread for an answer, and its `init` is compared by method and body; L-B3 compares the whole `init`), and T3's `copy button writes the URL to the clipboard` (it now runs in a secure context).

**Green guards (existing, unchanged):** T1's scan of the M2 controls; T2's service and Shutdown cases; T3's other cases; `convertedAreas.guard.test.ts` (no raw control in `BridgeSystem.tsx`); `AgentProfilePanel.copyLink.ad1308s2.test.tsx` 6.6-1 (`copyText` itself).

### 4.1 `ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx`

**T1-E1 (M1)**
SEARCH:
```tsx
  it('Refresh service status and the thread lock are icon buttons with centred glyphs', async () => {
    const user = userEvent.setup();
    const mock = transport();
```
REPLACE:
```tsx
  it('Refresh service status and the thread lock are icon buttons with centred glyphs', async () => {
    const user = userEvent.setup();
    const mock = transport(url => (url.pathname === `/api/wardroom/threads/${THREAD.id}` ? json({ ...THREAD, locked: true }) : undefined));
```

**T1-E2 (M1)**
SEARCH:
```tsx
    expect(init).toEqual({
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ locked: true }),
    });
```
REPLACE:
```tsx
    expect(init).toEqual(expect.objectContaining({ method: 'PATCH', body: JSON.stringify({ locked: true }) }));
```

**T1-E3 (M1)**
SEARCH:
```tsx
// BF-1116 (#2034 F37, F39): Mark all read, the Bridge's Shutdown and a card's Accept across its move between sections show
```
REPLACE:
```tsx
// BF-1121 (#2034 F39): a thread's row changes only when the vessel's answer says that the thread is as asked; any other
// answer, or none, shows under the row. An OK answer is the thread (src/probos/routers/wardroom.py:317-328).
describe("BF-1121 the Bridge's thread lock shows the vessel's answer", () => {
  const LOCK = `/api/wardroom/threads/${THREAD.id}`;

  afterEach(() => { window.history.replaceState({}, '', '/'); });

  /** Opens Communications with the thread listed as `locked`; `reply` answers the lock's request. */
  async function openThread(user: User, locked: boolean, reply: Reply) {
    const mock = transport((url, init) => {
      if (url.pathname === '/api/wardroom/activity') return json({ threads: [{ ...THREAD, locked }] });
      return url.pathname === LOCK ? reply(url, init) : undefined;
    });
    mount();
    await openStation(user, /^Communications \(/);
    const control = await screen.findByRole('button', { name: `${locked ? 'Unlock' : 'Lock'} thread ${THREAD.title}` });
    return { mock, control };
  }

  const ROWS: Array<[string, boolean, () => Response | Promise<Response>, string]> = [
    ['Lock answered with a reason (404)', false, () => json({ detail: 'Thread not found' }, 404), 'The vessel did not confirm Lock (404: Thread not found).'],
    ['Lock answered with no reason (500)', false, () => new Response('Internal Server Error', { status: 500 }), 'The vessel did not confirm Lock (500). The thread may still have been locked.'],
    ['Lock with no answer', false, () => Promise.reject(new TypeError('Failed to fetch')), 'Lock got no answer from the vessel. The thread may still have been locked.'],
    ['Lock refused by the crew-scope check (401)', false, () => json({ detail: 'missing_or_malformed_authorization' }, 401), 'The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.'],
    ['Lock answered with a thread that is not locked', false, () => json({ ...THREAD, locked: false }), "The vessel's answer does not say that the thread was locked."],
    ['Unlock answered OK with a body that is not a thread', true, () => new Response('ok'), "The vessel's answer does not say that the thread was unlocked."],
    ['Unlock with no answer', true, () => Promise.reject(new TypeError('Failed to fetch')), 'Unlock got no answer from the vessel. The thread may still have been unlocked.'],
  ];

  it.each(ROWS)('L-B1 %s: the row stays as it was and shows the text', async (_label, locked, reply, text) => {
    const user = userEvent.setup();
    const { mock, control } = await openThread(user, locked, reply);
    await user.click(control);
    expect(requestsTo(mock, LOCK)).toHaveLength(1);
    expect((await screen.findByTestId('bridge-lock-status')).textContent).toBe(text);
    expect(control).toHaveAccessibleName(`${locked ? 'Unlock' : 'Lock'} thread ${THREAD.title}`);
    expect(control).not.toHaveAttribute('aria-busy');
  });

  it('L-B2 while a Lock runs its control is pending, keeps focus and ignores a press, and the earlier text is gone; the row changes with the answer', async () => {
    const user = userEvent.setup();
    const held = hold(LOCK, { ...THREAD, locked: true });
    let calls = 0;
    const { mock, control } = await openThread(user, false, url => {
      calls += 1;
      return calls === 1 ? new Response('Internal Server Error', { status: 500 }) : held.taken(url);
    });
    await user.click(control);
    expect(requestsTo(mock, LOCK)).toHaveLength(1);
    expect((await screen.findByTestId('bridge-lock-status')).textContent).toBe('The vessel did not confirm Lock (500). The thread may still have been locked.');
    try {
      await user.click(control);
      expect(requestsTo(mock, LOCK)).toHaveLength(2);
      expect(control).toHaveAttribute('aria-busy', 'true');
      expect(control).not.toHaveAttribute('disabled');
      expect(control).toHaveFocus();
      expect(control).toHaveAccessibleName(`Lock thread ${THREAD.title}`);
      expect(screen.queryByTestId('bridge-lock-status')).toBeNull();
      await user.click(control);
      expect(requestsTo(mock, LOCK)).toHaveLength(2);
    } finally {
      await act(async () => { held.release(); });
    }
    await waitFor(() => {
      expect(control).toHaveAccessibleName(`Unlock thread ${THREAD.title}`);
      expect(control).not.toHaveAttribute('aria-busy');
    });
    expect(screen.queryByTestId('bridge-lock-status')).toBeNull();
  });

  it.each([
    ['opened with ?token=', '/?token=tok-bf1121', { authorization: 'Bearer tok-bf1121' }],
    ['opened without a token', '/', {}],
  ] as const)('L-B3 a page %s sends one same-origin PATCH with exactly its headers', async (_page, address, authorization) => {
    window.history.replaceState({}, '', address);
    const user = userEvent.setup();
    const { mock, control } = await openThread(user, false, () => json({ ...THREAD, locked: true }));
    await user.click(control);
    expect(requestsTo(mock, LOCK)).toHaveLength(1);
    const [input, init] = requestsTo(mock, LOCK)[0];
    expect(String(input)).toBe(LOCK);
    expect({ ...init, headers: Object.fromEntries(new Headers(init?.headers)) }).toEqual({
      method: 'PATCH', body: JSON.stringify({ locked: true }), mode: 'same-origin', redirect: 'error', cache: 'no-store',
      headers: { 'content-type': 'application/json', ...authorization },
    });
    await waitFor(() => expect(control).toHaveAccessibleName(`Unlock thread ${THREAD.title}`));
  });
});

// BF-1116 (#2034 F37, F39): Mark all read, the Bridge's Shutdown and a card's Accept across its move between sections show
```

### 4.2 `ui/src/components/bridge/FullSystem.test.tsx`

**T2-E1 (M1)**
SEARCH:
```tsx
// BF-1116 (#2034 F37): the System view's Shutdown shows the text for the vessel's answer (src/probos/routers/system.py:384-438).
```
REPLACE:
```tsx
// BF-1121 (#2034 F39): a thread's row changes only when the vessel's answer says that the thread is as asked; any other
// answer, or none, shows under the row. An OK answer is the thread (src/probos/routers/wardroom.py:317-328).
describe("BF-1121 the System view's thread lock shows the vessel's answer", () => {
  const LOCK = '/api/wardroom/threads/thread-1';
  const thread = (locked: boolean) => ({
    id: 'thread-1', title: 'Hull integrity review', author_id: 'laforge', author_callsign: 'LaForge', locked, pinned: false,
    reply_count: 3, channel_name: 'engineering', thread_mode: 'discuss', created_at: 0,
  });
  let originalFetch: typeof global.fetch;

  beforeEach(() => { originalFetch = global.fetch; });
  afterEach(() => {
    cleanup();
    global.fetch = originalFetch;
    window.history.replaceState({}, '', '/');
  });

  /** Mounts the System view with the thread listed as `locked`; `reply` answers the lock's request. */
  async function openThread(locked: boolean, reply: () => Response | Promise<Response>) {
    const router = makeRouter();
    const lockFetch = vi.fn<typeof fetch>().mockImplementation(async () => reply());
    global.fetch = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === LOCK) return lockFetch(input, init);
      if (url.includes('/api/wardroom/activity')) return Promise.resolve(res({ threads: [thread(locked)] }));
      return router(input);
    }) as typeof fetch;
    render(<FullSystem />);
    const control = await screen.findByRole('button', { name: locked ? 'Unlock thread' : 'Lock thread' });
    return { lockFetch, control };
  }

  const ROWS: Array<[string, boolean, () => Response | Promise<Response>, string]> = [
    ['Lock answered with no reason (500)', false, () => new Response('Internal Server Error', { status: 500 }), 'The vessel did not confirm Lock (500). The thread may still have been locked.'],
    ['Unlock with no answer', true, () => Promise.reject(new TypeError('Failed to fetch')), 'Unlock got no answer from the vessel. The thread may still have been unlocked.'],
  ];

  it.each(ROWS)('L-S1 %s: the row stays as it was and shows the text', async (_label, locked, reply, text) => {
    const { lockFetch, control } = await openThread(locked, reply);
    fireEvent.click(control);
    expect(lockFetch).toHaveBeenCalledTimes(1);
    expect((await screen.findByTestId('system-lock-status')).textContent).toBe(text);
    expect(control).toHaveAttribute('title', locked ? 'Unlock thread' : 'Lock thread');
  });

  it('L-S2 while a Lock runs its control is busy and ignores a press, and the earlier text is gone; the row changes with the answer', async () => {
    const releases: Array<(response: Response) => void> = [];
    let calls = 0;
    const { lockFetch, control } = await openThread(false, () => {
      calls += 1;
      return calls === 1
        ? new Response('Internal Server Error', { status: 500 })
        : new Promise<Response>((resolve) => { releases.push(resolve); });
    });
    fireEvent.click(control);
    expect(lockFetch).toHaveBeenCalledTimes(1);
    expect((await screen.findByTestId('system-lock-status')).textContent).toBe('The vessel did not confirm Lock (500). The thread may still have been locked.');
    try {
      fireEvent.click(control);
      expect(lockFetch).toHaveBeenCalledTimes(2);
      expect(control).toHaveAttribute('aria-busy', 'true');
      expect(control).toHaveAttribute('aria-disabled', 'true');
      expect(control).not.toHaveAttribute('disabled');
      expect(control).toHaveAttribute('title', 'Lock thread');
      expect(screen.queryByTestId('system-lock-status')).toBeNull();
      fireEvent.click(control);
      expect(lockFetch).toHaveBeenCalledTimes(2);
    } finally {
      await act(async () => { releases.forEach((release) => { release(res(thread(true))); }); });
    }
    await waitFor(() => {
      expect(control).toHaveAttribute('title', 'Unlock thread');
      expect(control).not.toHaveAttribute('aria-busy');
    });
    expect(screen.queryByTestId('system-lock-status')).toBeNull();
  });

  it.each([
    ['opened with ?token=', '/?token=tok-bf1121', { authorization: 'Bearer tok-bf1121' }],
    ['opened without a token', '/', {}],
  ] as const)('L-S3 a page %s sends one same-origin PATCH with exactly its headers', async (_page, address, authorization) => {
    window.history.replaceState({}, '', address);
    const { lockFetch, control } = await openThread(false, () => res(thread(true)));
    fireEvent.click(control);
    expect(lockFetch).toHaveBeenCalledTimes(1);
    const init = lockFetch.mock.calls[0][1];
    expect({ ...init, headers: Object.fromEntries(new Headers(init?.headers)) }).toEqual({
      method: 'PATCH', body: JSON.stringify({ locked: true }), mode: 'same-origin', redirect: 'error', cache: 'no-store',
      headers: { 'content-type': 'application/json', ...authorization },
    });
    await waitFor(() => expect(control).toHaveAttribute('title', 'Unlock thread'));
  });
});

// BF-1116 (#2034 F37): the System view's Shutdown shows the text for the vessel's answer (src/probos/routers/system.py:384-438).
```

### 4.3 `ui/src/components/bridge/__tests__/ConnectPhoneCard.test.tsx`

**T3-E1 (M1)**
SEARCH:
```tsx
 * directly; nothing else is mocked beyond `window.location.port` (to make the
 * client-side URL deterministic) and `navigator.clipboard` (cases 4 & 5).
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, fireEvent, cleanup } from '@testing-library/react';
```
REPLACE:
```tsx
 * directly. `window.location.port` is stubbed to make the client-side URL
 * deterministic. The copy cases replace `navigator.clipboard`, and through
 * `browser` also `window.isSecureContext`. BF-1121's cases replace
 * `console.warn`, and two of them use fake timers.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, fireEvent, cleanup, waitFor, act } from '@testing-library/react';
```

**T3-E2 (M1)**
SEARCH:
```tsx
const ORIGINAL_CLIPBOARD = navigator.clipboard;
```
REPLACE:
```tsx
const ORIGINAL_CLIPBOARD = navigator.clipboard;
const ORIGINAL_SECURE = Object.getOwnPropertyDescriptor(window, 'isSecureContext');

/** The browser's side of a copy: whether the page is a secure context, and its clipboard. */
function browser(secure: boolean, clipboard: unknown): void {
  Object.defineProperty(window, 'isSecureContext', { value: secure, configurable: true, writable: true });
  Object.defineProperty(navigator, 'clipboard', { value: clipboard, configurable: true, writable: true });
}
```

**T3-E3 (M1)**
SEARCH:
```tsx
    value: ORIGINAL_CLIPBOARD,
    configurable: true,
    writable: true,
  });
```
REPLACE:
```tsx
    value: ORIGINAL_CLIPBOARD,
    configurable: true,
    writable: true,
  });
  if (ORIGINAL_SECURE) Object.defineProperty(window, 'isSecureContext', ORIGINAL_SECURE);
  else delete (window as unknown as Record<string, unknown>).isSecureContext;
```

**T3-E4 (M1)**
SEARCH:
```tsx
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText },
      configurable: true,
      writable: true,
    });
```
REPLACE:
```tsx
    const writeText = vi.fn().mockResolvedValue(undefined);
    browser(true, { writeText });
```

**T3-E5 (M1)**
SEARCH:
```tsx
describe('ConnectPhoneCard QR (AD-708f-1)', () => {
```
REPLACE:
```tsx
// BF-1121 (#2034 F28): the check mark shows only when the browser confirmed the copy; otherwise the card says so.
describe('BF-1121 the copy says what the browser did', () => {
  const NOT_COPIED = 'The browser did not copy the address. Select it and copy it by hand.';
  const copyButton = () => screen.getByTestId('connect-phone-copy');
  /** The shapes the copy button draws: the check mark is one path, the copy glyph two rects. */
  const drawn = () => Array.from(copyButton().querySelectorAll('svg > *'), (shape) => shape.tagName);
  const CHECK = ['path'];
  const COPY = ['rect', 'rect'];

  /** A secure page whose clipboard confirms every write. */
  function browserConfirms() {
    const writeText = vi.fn().mockResolvedValue(undefined);
    browser(true, { writeText });
    return writeText;
  }

  beforeEach(() => {
    vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    seed({ config: { discovery: { enabled: true, hostname: 'probos' } } });
  });

  const ROWS: Array<[string, boolean, () => void]> = [
    ['a page with no clipboard (an http address on the LAN)', false, () => undefined],
    ['a write the browser refuses', true, () => undefined],
    ['a write the browser refuses while the console throws', true, () => { throw new Error('no console'); }],
  ];

  it.each(ROWS)('C-1 %s: the card says so and shows no check mark', async (_label, secure, warn) => {
    vi.spyOn(console, 'warn').mockImplementation(warn);
    const writeText = vi.fn().mockRejectedValue(new DOMException('denied', 'NotAllowedError'));
    browser(secure, secure ? { writeText } : undefined);
    render(<ConnectPhoneCard />);
    expect(drawn()).toEqual(COPY);
    fireEvent.click(copyButton());
    expect(writeText).toHaveBeenCalledTimes(secure ? 1 : 0);
    expect((await screen.findByTestId('connect-phone-copy-status')).textContent?.trim()).toBe(NOT_COPIED);
    expect(drawn()).toEqual(COPY);
  });

  it('C-2 a copy that works after one that did not removes the text and shows the check mark', async () => {
    browser(false, undefined);
    render(<ConnectPhoneCard />);
    fireEvent.click(copyButton());
    expect(await screen.findByTestId('connect-phone-copy-status')).toBeInTheDocument();
    const writeText = browserConfirms();
    fireEvent.click(copyButton());
    expect(writeText).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(drawn()).toEqual(CHECK));
    expect(screen.queryByTestId('connect-phone-copy-status')).toBeNull();
  });

  it('C-3 a copy that fails right after one that worked removes the check mark', async () => {
    const writeText = browserConfirms();
    render(<ConnectPhoneCard />);
    fireEvent.click(copyButton());
    expect(writeText).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(drawn()).toEqual(CHECK));
    browser(false, undefined);
    fireEvent.click(copyButton());
    expect(await screen.findByTestId('connect-phone-copy-status')).toBeInTheDocument();
    expect(drawn()).toEqual(COPY);
  });

  it('C-4 an earlier copy that ends after a later one changes nothing', async () => {
    const writes: Array<{ resolve: () => void; reject: (reason: unknown) => void }> = [];
    const writeText = vi.fn(() => new Promise<void>((resolve, reject) => { writes.push({ resolve, reject }); }));
    browser(true, { writeText });
    render(<ConnectPhoneCard />);
    try {
      fireEvent.click(copyButton());
      fireEvent.click(copyButton());
      expect(writeText).toHaveBeenCalledTimes(2);
      writes[1].reject(new DOMException('denied', 'NotAllowedError'));
      expect(await screen.findByTestId('connect-phone-copy-status')).toBeInTheDocument();
      await act(async () => {
        writes[0].resolve();
        await new Promise((resolve) => { setTimeout(resolve, 0); });
      });
      expect(screen.getByTestId('connect-phone-copy-status')).toBeInTheDocument();
      expect(drawn()).toEqual(COPY);
    } finally {
      writes.forEach((write) => { write.resolve(); });
    }
  });

  describe("the check mark's 1.5 s", () => {
    beforeEach(() => { vi.useFakeTimers(); });
    afterEach(() => { vi.useRealTimers(); });

    const elapse = (ms: number) => act(async () => { await vi.advanceTimersByTimeAsync(ms); });

    it('C-5 each copy that works shows its check mark for 1.5 s', async () => {
      const writeText = browserConfirms();
      render(<ConnectPhoneCard />);
      fireEvent.click(copyButton());
      await elapse(0);
      expect(drawn()).toEqual(CHECK);
      await elapse(1000);
      fireEvent.click(copyButton());
      await elapse(0);
      expect(writeText).toHaveBeenCalledTimes(2);
      await elapse(1499);
      expect(drawn()).toEqual(CHECK);
      await elapse(1);
      expect(drawn()).toEqual(COPY);
    });

    it('C-6 a card that goes away while its check mark shows leaves no timer', async () => {
      browserConfirms();
      const { unmount } = render(<ConnectPhoneCard />);
      fireEvent.click(copyButton());
      await elapse(0);
      expect(drawn()).toEqual(CHECK);
      expect(vi.getTimerCount()).toBe(1);
      unmount();
      expect(vi.getTimerCount()).toBe(0);
    });
  });
});

describe('ConnectPhoneCard QR (AD-708f-1)', () => {
```

## 5. Enumeration (for the reviewer)

- **Callers of the lock's `PATCH`** (Absence A1): the two sites of §1 item 1.
- **Mounts:** `BridgeThreads` in `stations.tsx:108`; `FullSystem` in `App.tsx:128`; `ConnectPhoneCard` in `FullSystem.tsx`.
- **Tests that press a lock:** T1's icon-button case. `BridgeEnvironmentFeed.ad1202.test.tsx:504` and `ui/e2e/ad1202-bridge-stations.spec.ts:536` name it and do not press it.
- **Vitest files that open Communications on the real Bridge, and so mount the thread list:** T1, `BridgeEnvironmentFeed.ad1202.test.tsx:497`, `BridgeShell.ad1202.test.tsx:147`, `stations.test.tsx:203`, and `StationRowsKeyboard.bf725.test.tsx:65-76`, which opens it by keyboard. All are in Run A.
- **Text readers:** `convertedAreas.guard.test.ts:17` (`BridgeSystem.tsx?raw`) and `singleEntry.guard.ad1308.test.ts:9` (a glob). Both are in Run A.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:** each `old` is one line and occurs once in its file at stage `final`. In this table, `\|` stands for `|`. The baseline passes first, and the file is restored after every row. Each row runs only its killers' test files. Record the base tree and each mutated file's sha256: this is the campaign of record.

**Files:** `bw` = `bridgeWrites.ts`; `ul` = `useThreadLocks.ts`; `bs` = `BridgeSystem.tsx`; `fs` = `FullSystem.tsx`; `cp` = `ConnectPhoneCard.tsx`.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| R1 | bw | `` if (answer.status === null) return `${name} got no answer from the vessel. ${uncertain}`; `` (2 leading spaces) | (an empty line) | L-B1 (no answer) |
| R2 | bw | `  if (refusal) return refusal;` | (an empty line) | L-B1 (401) |
| R3 | bw | `  const reason = errorCode(answer.body);` | `  const reason = null;` | L-B1 (404) |
| R4 | bw | `` if (!answer.ok) return unconfirmedNote(answer, name, `The thread may still have been ${state}.`); `` (2 leading spaces) | (an empty line) | L-B1 (500) |
| R5 | bw | `` return fields(answer.body)?.locked === locked ? null : `The vessel's answer does not say that the thread was ${state}.`; `` (2 leading spaces) | `  return null;` | L-B1 (not locked) |
| R6 | ul | `  useSyncExternalStore(locks.subscribe, locks.snapshot);` | (an empty line) | L-B1 |
| R7 | ul | `    if (locks.get(threadId).busy) return;` | (an empty line) | L-S2 |
| R8 | ul | `      if (note === null) onLocked(threadId, !currently);` | `      onLocked(threadId, !currently);` | L-B1, L-S1 |
| R9 | ul | `      if (note === null) onLocked(threadId, !currently);` | (an empty line) | L-B2, L-S2 |
| R10 | bs | `            pending={lockOf(t.id).busy}` | (an empty line) | L-B2 |
| R11 | bs | `          {lockOf(t.id).text && (` | `          {false && (` | L-B1 |
| R12 | fs | `                aria-busy={lockOf(t.id).busy \|\| undefined}` | (an empty line) | L-S2 |
| R13 | fs | `                aria-disabled={lockOf(t.id).busy \|\| undefined}` | (an empty line) | L-S2 |
| R14 | fs | `            {lockOf(t.id).text && (` | `            {false && (` | L-S1 |
| R15 | cp | `    const confirmed = await copyText(url).catch(() => false);` | `    const confirmed = (await copyText(url).catch(() => false)) \|\| true;` | C-1 |
| R16 | cp | `    const confirmed = await copyText(url).catch(() => false);` | `    const confirmed = await copyText(url);` | C-1 (the console throws) |
| R17 | cp | `    setCopy(null);` | (an empty line) | C-5 |
| R18 | cp | `    if (press === presses.current) setCopy(confirmed ? 'copied' : 'not copied');` | `    setCopy(confirmed ? 'copied' : 'not copied');` | C-4 |
| R19 | cp | `    return () => window.clearTimeout(timer);` | (an empty line) | C-5, C-6 |
| R20 | cp | `      {copy === 'not copied' && (` | `      {false && (` | C-1 |
| R21 | bw | `` return fields(answer.body)?.locked === locked ? null : `The vessel's answer does not say that the thread was ${state}.`; `` (2 leading spaces) | `` return Boolean(fields(answer.body)?.locked) === locked ? null : `The vessel's answer does not say that the thread was ${state}.`; `` (2 leading spaces) | L-B1 (not a thread) |

**No rows** for imports, comments and styles. **BF-1116's and BF-1118's rows are not rerun:** no line they mutate changes. T1 and T2 gain cases, and T1's icon-button case changes: its fixture now answers the lock with a thread, and one assertion about the lock is loosened.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB; never `ConsultedEvidence.test.tsx`, `IntentSurface.bf812.test.tsx` or `BridgeFaults.test.tsx`)

**Run M1 (3 files):** T1, T2, T3.

**Run A (11 files):**
- `src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx`
- `src/components/bridge/FullSystem.test.tsx`
- `src/components/bridge/__tests__/ConnectPhoneCard.test.tsx`
- `src/components/bridge/__tests__/BridgeNotifications.test.tsx`
- `src/components/bridge/__tests__/BridgeEnvironmentFeed.ad1202.test.tsx`
- `src/components/bridge/__tests__/BridgeShell.ad1202.test.tsx`
- `src/components/bridge/__tests__/stations.test.tsx`
- `src/components/__tests__/StationRowsKeyboard.bf725.test.tsx`
- `src/components/ui/__tests__/convertedAreas.guard.test.ts`
- `src/components/profile/__tests__/AgentProfilePanel.copyLink.ad1308s2.test.tsx`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`

The peak memory of Run A is not measured. If it hits the cap, split it in two and report it.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's stage lists, then §3's | Apply stage `tests`, then stage `final`. Each SEARCH matches exactly once, ignoring leading whitespace. Each §6 `old` occurs once at stage `final`. Type-check the emitted files in a scratch tree. | the base tree; each stage's sha256 |
| M1 | Builder | T1-E1 to T1-E3, T2-E1, T3-E1 to T3-E5 | Run M1 on the base. §4's table must hold: 23 red at the named assertions, every existing case green. Any departure is a hard stop. | each case's result and first failing assertion |
| M2 | Builder | BW-E1 to BW-E3, UL, BS-E1 to BS-E5, FS-E1 to FS-E5, CP-E1 to CP-E5 | Run A: all green. | the run's counts; the eight files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 | the campaign of record |
| M3 | orchestrator, after merging `origin/main`, with BF-1122's | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11; §12 | the whole-suite count; the tracking |

- Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
- No `git stash`; stage by path. No `tsc` while a gate runs.
- If a mutated file or a test file changes after the campaign, rerun the rows it affects. BF-1122 does not change a function these rows mutate.

## 8. What does not change

- The lock's URL, method, body and `Content-Type`, and the route.
- The two lists' reads: each surface still reads its threads once, when it mounts. A visit shows what its one read returned; a read that fails shows an empty list (§9).
- The System view's lock keeps its size and its `title` as its name.
- The Bridge's and the System view's Shutdown.
- The Connect a Device card renders only when `discovery.enabled` is true.
- The two surfaces do not share a pending state. If both show a thread, each can send its own request.

## 9. Follow-ups

**Settled here:** F28; F39's thread lock on both surfaces; the lock's HXI step of F277.

**Amend:**
- F27: `ConnectPhoneCard.tsx` now uses `copyText`. `ArtifactViewer.tsx:117` and `CodeWorkstation.tsx:208` remain; the second says nothing whether the copy worked or not.
- F277: the lock's site sends the token. The thread creation and the two endorsements do not.

**New rows to file on #2034** (after a duplicate search):
1. Both thread lists show a failed read as an empty list: the answer's status is not checked and the failure is swallowed (`BridgeSystem.tsx`, `FullSystem.tsx`, `fetchThreads` in each). The Bridge then says "No threads".
2. The settings snapshot is read with no token: `useSettingsStore.ts:177` calls `fetch('/api/config')`, and `GET /api/config` requires crew scope (`src/probos/routers/config.py:231`). When the page's first read is refused, the snapshot stays absent and `ConnectPhoneCard.tsx:54-61` renders nothing.

**For the main lane:** `PATCH /api/wardroom/threads/{thread_id}` can take `Depends(require_crew_scope)` once a `ui/dist` built from this change is in use.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1121 (#2034 F28, F39 in part), UI only. Contract: `prompts/bf-1121-thread-lock-and-device-copy-show-the-answer.md`, section 2.
>
> **Verify these properties:**
> 1. On both surfaces a row's `locked` changes only through `onLocked`, and `onLocked` is called only when the answer is OK and its `locked` is what was asked.
> 2. Each text is true for every answer that shows it. No text says "refused" for this route except the crew-scope words.
> 3. A thread has at most one request running per surface, and another thread's row is not affected by it.
> 4. The request is the base's URL, method, body and `Content-Type`, sent through `sendWrite`.
> 5. The check mark shows only after `copyText` answered true for the latest press. An earlier press's result changes nothing, and no timer outlives the card. The card's text is true for a missing clipboard, for a refused write and for a rejected `copyText`.
> 6. With no text and nothing running, the rendered markup is the base's on the three surfaces.
> 7. Each new case asserts its premise first, and every held request is released in a `finally`.
> 8. No file outside §0's list changes, apart from §11's tracking files and BF-1122's.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`)

**Before step 3:** `grep -c -F "### BF-1121 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` (M1's results, the run counts, the campaign of record, §12's checks, any departures).
2. **`PROGRESS.md`:** a new top entry with the host's local date. Heading: `**BF-1121 (<date>), #2034 F28 and F39 in part -- a thread's lock changes only when the vessel says so, and the device card says when nothing was copied.**` Bullets: cause (§1), change (§2; the Captain rebuilds `ui/dist`, no restart), tests, reach (validated in jsdom and Chromium with stubs; live reach not measured), the contract path. The word `open` must not be in the heading's first 120 characters.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1121 -- a thread's lock is the vessel's answer (`<date>`, #2034 F39, F28)
   - **The rule.** On the Bridge and on the System view, a thread's row changes only when the vessel's answer says that the thread is as asked. Any other answer, or none, leaves the row and shows a text under it while the surface is mounted. An HTTP error that is not a crew-scope refusal reads "did not confirm", not "refused", because this route can fail after its effect. The device card shows its check mark only when the browser confirmed the latest copy.
   - **Why.** Both locks flipped whatever came back, so an error showed a lock the vessel might not hold. On an http address the device card reported a copy that did not happen.
   - **Rejected.** A flip on the press that is reverted on failure; an ok check that then flips locally.
4. **`docs/development/roadmap.md`** and **`docs/research/reference-projects.md`:** no row.
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`; then `--check` exits 0.
6. **One documents commit** for both changes, staged by path, before the merge.
7. **#2034, after the merge:** tick F28; amend F27, F39 and F277 (§9); file §9's rows after a duplicate search; comment with the pull request and the merge commit; tell the main lane that the lock's route can be gated.

## 12. PR text rules and the live check

**Title (alone):** `HXI: a thread's lock changes only when the vessel's answer says so, on the Bridge and the System view, and the device card says when the browser did not copy its address`
**Title (one pull request with BF-1122):** `HXI: the thread lock, a build's Approve and Reject and the device card's Copy show what the vessel or the browser answered, and the vessel writes carry the page's crew-scope token`

**Body:** UI only; the Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart. The review rounds and `Size findings: <n>`; the gate label, kind and worker count; the live check; the follow-ups. The last line is `Refs #2034`. No closing line. The title carries no `AD-` or `BF-` and none of close, fix or resolve.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers.

**Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing. Run the same pattern over the title and the body.

**The live check (the Captain, optional).**
- **Prerequisites:** `ui/dist` rebuilt; the page reloaded with Ctrl+Shift+R; the vessel running; at least one unlocked thread in the Bridge's thread list.
- **Actions:**
  1. On the Bridge, expand Communications and press an unlocked thread's lock. **Expected:** the icon changes to a closed lock. Press it again: it changes back.
  2. Only if the vessel is bound to the LAN: open the HXI from another device at `http://<the vessel's LAN address>:<port>` and open the System view. If that page does not show the Connect a Device card, skip this action: the card needs a settings snapshot with `discovery.enabled` true, and a refused first read leaves the snapshot absent (§9). If it shows the card, press the card's copy button. **Expected:** "The browser did not copy the address. Select it and copy it by hand."
  3. Optional, during a planned restart: stop the vessel with the page open and press an unlocked thread's lock. **Expected:** "Lock got no answer from the vessel. The thread may still have been locked." and the icon unchanged. What the HXI shows after it loses its socket was not read here. If the row is gone, nothing is attributed.
- **Not visible on demand:** an error answer, and the pending state.

**Without the Captain (the orchestrator, Chromium, outside any gate window; the result goes in the Build notes).** Use BF-1116's harness: a dev `ui` server, every request answered inside the browser, `window.__store.setState` to open the Bridge or set `mainViewer: 'system'`. Stub `/api/wardroom/activity` with one thread.
1. **Idle, base against candidate, at 390 px and 1280 px:** the thread row's `outerHTML` and box are equal on the Bridge and on the System view, and so is the Connect a Device card's with `discovery.enabled` true in the settings store.
2. **With a text (candidate only):** stub the lock to answer 500. The text is one block under its row, the title and the lock stay on one line, and the panel does not scroll sideways.
3. Set `navigator.clipboard` to `undefined` before load and press Copy. The text shows below the address.
A departure goes to the Architect before the merge.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge.
2. The campaign of record shows every §6 row killed by its named case.
3. `git diff --name-only origin/main...HEAD` lists §0's files, this prompt, §11's tracking files, and BF-1122's.
4. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1121 -- " DECISIONS.md` prints 1.
5. The broad gate is green with a receipt, and the §12 scan prints nothing.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- Internal: BF-1116 (`sendWrite`, `NotificationWrites`, the texts beside the control), BF-1118 (the token), BF-1120 ("did not confirm" for a route that can fail after its effect), AD-1308 slice 2a (`copyText`). **Absorbed.**
- External: no search. This is ProbOS-specific plumbing over helpers that exist. `docs/research/reference-projects.md` was not examined for the same reason.
- Blind spots settled: an OK answer that does not confirm the change; an error after the commit; a second press while the first runs; a check mark left from an earlier copy.
- Considered, deferred: refreshing the two lists on `ward_room_thread_updated`.

## 15. Verified Against Codebase (2026-12-23 at `7d7d546a6162224d3206eee0e34bcca8cb970cc7`)

```
git ls-tree -r refs/review/w17-main <files>
  5fd5108d76a77838927a0f3a20d0d512af688e65 ui/src/components/bridge/bridgeWrites.ts
  e0eada40a468e5c65ed397027c61e96fc07e6411 ui/src/components/bridge/BridgeSystem.tsx
  fc29059f57175d8ce5f62fb265772bfd4070ba2e ui/src/components/bridge/FullSystem.tsx
  061caeb387db0e9dacabf154bbaeffcc31f115ce ui/src/components/bridge/ConnectPhoneCard.tsx
  4039b52f52d912602b2d95d839f2cd1b45ad2e3e ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx
  e3b0f5933e124cacf311df3e4937f87f75eb69d0 ui/src/components/bridge/FullSystem.test.tsx
  51a1ba59e3d2c6657b8ae4b9e34489692f1a5e5b ui/src/components/bridge/__tests__/ConnectPhoneCard.test.tsx
  a059017751a407bac67787aca39ff0a4bdfce5c5 ui/src/utils/crewScopeFetch.ts
  4436d373bdf7d0a99c74bea3154521a29fdf38fb ui/src/components/ui/clipboard.ts
  580243d04e9afc966b8cef378e44a3389b821c86 ui/src/components/ui/Button.tsx
Read whole at that ref: the ten files above, IconButton.tsx, BridgePanel.tsx
Read by range: src/probos/routers/wardroom.py 1-345; src/probos/ward_room/threads.py 735-845; src/probos/api_models.py 225-230
Newest change: BridgeSystem.tsx, FullSystem.tsx 06f7f049b; ConnectPhoneCard.tsx 21a651afc; clipboard.ts e430a2c08
Glyphs.tsx:180-184   Check is one <path>; ConnectPhoneCard.tsx's CopyGlyph is two <rect>
```

### Absence Verified (2026-12-23)

The orchestrator ran A1 to A4 at `refs/review/w17-main` = `7d7d546a6162224d3206eee0e34bcca8cb970cc7`. A5 is about live numbering, not about that tree.

```
A1 CLAIM: the lock's PATCH has two production callers
   RUN:   git grep -n -E "wardroom/threads/" refs/review/w17-main -- ui/src
          git grep -n -F "method: 'PATCH'" refs/review/w17-main -- ui/src
   FOUND: outside tests, a PATCH of a Ward Room thread at BridgeSystem.tsx:199-200 and FullSystem.tsx:106-107 only. The other
          thread URLs are WardRoomEndorsement.tsx:13, WardRoomPostItem.tsx:24, WardRoomThreadDetail.tsx:111 and :179 (an
          endorsement and posts) and useStore.ts:2647 (a GET). The other PATCHes go to other routes: SkillManagement.tsx:200
          and :226, projectApi.ts:70, threadApi.ts:570, todosApi.ts:93, useStore.ts:2932
   HOLDS: yes
A2 CLAIM: the lock's route has no crew-scope check
   RUN:   git grep -n -F require_crew_scope refs/review/w17-main -- src/probos/routers/build.py
          src/probos/routers/wardroom.py src/probos/routers/design.py src/probos/routers/chat.py   (one command)
   FOUND: 0 hits
   HOLDS: yes
A3 CLAIM: no Playwright spec presses a lock or the device card's Copy
   RUN:   git grep -n -E "Lock thread|Unlock thread|connect-phone|toggleLock" refs/review/w17-main -- ui/src ui/e2e tests
          scripts desktop/src   (one command)
   FOUND: 26 hits. In ui/e2e only ad1202-bridge-stations.spec.ts:536 (a list of names). The rest are BridgeSystem.tsx,
          FullSystem.tsx, ConnectPhoneCard.tsx, T1, T3 and BridgeEnvironmentFeed.ad1202.test.tsx:504
   HOLDS: yes
A4 CLAIM: the clipboard is written in four production files
   RUN:   git grep -n -E "navigator\.clipboard|isSecureContext" refs/review/w17-main -- ui/src
   FOUND: outside tests, ArtifactViewer.tsx:117, ConnectPhoneCard.tsx:70, clipboard.ts:11 and :13, CodeWorkstation.tsx:208
          (and :205, a comment)
   HOLDS: yes
A5 CLAIM: BF-1121 is free
   RUN:   git log --all subjects; prompts/bf-11[12]*.md on every ref and in two worktrees; git branch --list -a "*bf-11*";
          gh issue list and gh search issues; the saved text of #2034; roadmap.md
   FOUND: nothing above BF-1120
   HOLDS: on 2026-12-23. PENDING: run again before the commit
```

## Build notes

Written at M3 on 2026-12-23 (the host's local date; the clock times below are UTC) from the branch `fix/bf-1121-bf-1123-hxi-thread-lock-build-queue-and-communications-writes-20261223` (BF-1121's code is `a6b42fc54`; BF-1122's code, `3568cfc14`, is on top of it and these notes do not cover it; the merge of `origin/main` is the last item of What was built), the Builder's report and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (23 new test instances in 3 existing test files, T1 10, T2 5 and T3 8, all 23 red on the base; two existing cases change their setup or an assertion and stay green, T1's icon-button case and T3's copy-button case; 21 mutation rows); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-23 (wave 2 of the HXI queue, first of two; Opus 5.6), written against `7d7d546a6`, the merge of pull request #2242 with BF-1116 and BF-1118; the branch also carries wave 3's contract, BF-1123, whose notes are in its own prompt. The build took three review rounds of the contract and one repair after the type check: round 1 returned `NOT READY` with eleven findings (six P3, five P4; `Size findings: 0`), round 2 `NOT READY` with one finding (P4), and round 3 `NOT READY` with one finding (P4) that was recorded and not repaired; the type check of the emitted files then found two errors in one test table, and the contract's last commit repaired them.

### What was built

- `45ecc51d5` BF-1121: the build prompt for the Ward Room thread lock and the Connect a Device card's Copy (the lock changes only when the vessel's answer says so, and the card says when the browser did not copy its address) (c0)
- `83e6a50f9` BF-1121: the build prompt after review round 1 (the copy card's latest press owns its result and its timer, a rejected copy is not a copy, the clipboard cases establish their premises, and the live check and the tracking text say what the code does) (c1, the candidate of round 2)
- `3154c0c16` BF-1121: the build prompt after review round 2 (the live check's Copy action is conditioned on the card being visible on the other device's page) (c2, the candidate of round 3)
- `7f3a89933` BF-1121: the build prompt after the type check of its emitted files (case C-1's rows get a declared row type) (c3, the build's base)
- `a6b42fc54` BF-1121: a Ward Room thread's lock changes only when the vessel's answer says so, on the Bridge and on the System view, and the device card says when the browser did not copy its address (M1 and M2 together)
- `852a0af26` Merge `origin/main` (`aa6cc8a6f`, the merge of pull request #2245) into the branch (after BF-1123's contract commits and before its code)
- `1fce65f34` Merge `origin/main` (`01641c2da`, the merge of pull request #2247, the main lane's) into the branch, after BF-1123's code and the one-line commit `790efff5d` of BF-1122's contract; it changes no file under `ui/` (the branch's `ui/` tree is `435763c135d47183bf6f67e8adc164937b46e85f` before and after it) and touches none of the paths of these changes

The branch also holds BF-1122's three contract commits (`4c715020d`, `1c13e8b69`, `54730da7c`) and its code `3568cfc14`, and BF-1123's four contract commits (`9648865d6`, `4a913a192`, `ccaee6604`, `c5b8a7d69`) and its code `78ddc6839`; these notes cover none of those BF-1122 and BF-1123 commits. The change's own files, `git diff --numstat 7f3a89933 a6b42fc54 -- ui` (the contract's last commit is the build's base; 427 insertions and 56 deletions in all):

```
12	13	ui/src/components/bridge/BridgeSystem.tsx
24	12	ui/src/components/bridge/ConnectPhoneCard.tsx
94	0	ui/src/components/bridge/FullSystem.test.tsx
15	13	ui/src/components/bridge/FullSystem.tsx
91	6	ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx
135	8	ui/src/components/bridge/__tests__/ConnectPhoneCard.test.tsx
26	4	ui/src/components/bridge/bridgeWrites.ts
30	0	ui/src/components/bridge/useThreadLocks.ts
```

`bridgeWrites.ts` gains `unconfirmedNote(answer, name, uncertain)`, the text for an answer that is missing or not OK from a route that can fail after its effect, and `threadLockNote(answer, locked)`, which answers `null` only when the answer is OK and its `locked` is what was asked. A new hook, `useThreadLocks` (`useThreadLocks.ts`), holds each surface's lock writes by thread id in a `NotificationWrites` of its own, sends `PATCH /api/wardroom/threads/{id}` through `sendWrite` (so it carries the page's crew-scope token when the page address has one; the URL, method, body and `Content-Type` are the base's), sends one request per thread at a time, and calls the surface's `onLocked` only when `threadLockNote` answers `null`. `BridgeSystem.tsx` (the Bridge's Communications station) and `FullSystem.tsx` (the System view) call it in place of their own `toggleLock`, which awaited the `PATCH`, read nothing of the answer and flipped the row. Any answer that is not a confirmation leaves the row as it was and shows one text under it (`bridge-lock-status` or `system-lock-status`, `role="status"`; the Bridge's row wraps only while a text shows): `<Name> got no answer from the vessel. The thread may still have been <state>.`; the words of `crewScopeRefusal` for a crew-scope refusal; `The vessel did not confirm <Name> (<status>: <reason>).`; `The vessel did not confirm <Name> (<status>). The thread may still have been <state>.`; and `The vessel's answer does not say that the thread was <state>.` for an OK answer whose `locked` is not what was asked, where `<Name>` is `Lock` or `Unlock` and `<state>` is `locked` or `unlocked`. The texts never say "refused" except in the crew-scope words, because the vessel commits the change before it reads the thread back (`src/probos/ward_room/threads.py:761-785`), so an error can follow a lock that took effect. While a thread's write runs its control is pending (the Bridge's shared `IconButton` through `pending`; the System view's plain button through `aria-busy`, `aria-disabled` and the `wait` cursor, which keep its size) and a press sends nothing; a press clears that row's earlier text, another thread's row is not affected, and the two surfaces do not share a pending state. `ConnectPhoneCard.tsx` goes through `copyText` (`components/ui/clipboard.ts`, imported only): the card keeps what came of its latest press (`'copied'`, `'not copied'` or nothing) and ignores the result of an earlier one; a copy the browser confirmed shows the check mark for 1.5 s, or until the next press, with the timer owned by an effect that the next press and an unmount clear; otherwise the card shows `The browser did not copy the address. Select it and copy it by hand.` (`connect-phone-copy-status`) until the next press; and a rejected `copyText` counts as not confirmed. At idle (no text, nothing running) the markup of the three surfaces is the base's. The two lists' reads (each surface reads its threads once, when it mounts), both Shutdown controls and the route are unchanged; no log line, setting or stored value changes.

| File | At the base (`7d7d546a6`, the working-tree CRLF form) | At `a6b42fc54` (the oracle's stage final) |
|---|---|---|
| `bridgeWrites.ts` | `4859EAD75960B63ECC7AD58A8A7F336688CE2C43BA57DCCA6DECCD312867052E` (7,417 bytes) | `6748977A3479A3E574B4E4DDB539E043B0D0164BE6D0DDAD9B64CED73A9321F0` (9,037 bytes) |
| `useThreadLocks.ts` (UL, new) | none | `AEF08AA61AD387FE54AF46F9939327A56DEEC015125688FF6614ED32F209BFF8` (1,546 bytes) |
| `BridgeSystem.tsx` | `C17805A71C342681A8EBC3399A9A9EC747481E734F1442ED9B15823A4F802A5A` (10,130 bytes) | `54943CFA901958BFFADC0FB59C881F2B816EA4D2E7E3612153212F7AA2FF3E87` (10,366 bytes) |
| `FullSystem.tsx` | `EA0F2CDDF36B976BBAF3468C281CF978825779F6B8F5373DBFCE90E64F65B617` (11,119 bytes) | `B11547421723EA7ED24DFE428E77AD7C73CDB3974B0C033C7C5377135B25F284` (11,501 bytes) |
| `ConnectPhoneCard.tsx` | `26DD2AFBA910F5E2F0F08088A3EC9F0D12696AE866FE7D9CA29C5EBA7BC583F5` (6,369 bytes) | `30FAF9EDBDEEE68733AA1B7E2E12795E82B1E428A75B66D1B794D2E5F55FCF8C` (7,249 bytes) |
| `BridgeSystemComms.ad1202.test.tsx` (T1) | `04DCCB8210A1E748B11913649213652C1DECC99F337F8F27989ACDA851067610` (29,757 bytes) | `6E38429DC9145AC0A143FCB7AE8FD65BED55DD34D1A07B769B3A6AF462B8697B` (35,374 bytes) |
| `FullSystem.test.tsx` (T2) | `BA125C28BC2B04D9E72E44E29989F7D163EA99BC150FA73057D57E9186A5E820` (25,165 bytes) | `C5E2AF16DFB64616C6C74A3942670877723A3068EA7A85C13439B9AF35E876D5` (30,297 bytes) |
| `ConnectPhoneCard.test.tsx` (T3) | `A9F89AC21334A5FEB0FD5D8182EF87C8F86D5E75FD46D5EA3189232848D2389B` (4,275 bytes) | `B51C20BAB33C722853EE2431EF64DE658B25E87762193C5335CB74A767AC395B` (10,196 bytes) |

The eight files equal the files the orchestrator's script emitted from the contract's blocks (`check_blocks_bf1116.py` over `7d7d546a6`: 18 production blocks (BW-E1 to BW-E3, BS-E1 to BS-E5, FS-E1 to FS-E5 and CP-E1 to CP-E5), 9 test-file edit blocks (T1-E1 to T1-E3, T2-E1 and T3-E1 to T3-E5) and 1 new file (UL), each SEARCH once, working-tree line endings, CRLF; the 21 mutation rows' `old` each once in its emitted file). The orchestrator compared the sha256 of the eight files at the staged diff (all equal, as its candidate-review brief records), and they equal the oracle's stage final at the commit (read with `Get-FileHash` over the work tree when these notes were drafted); BF-1122's commit leaves them untouched. The base column is the oracle's `base` map (the files of `7d7d546a6` as `git show` gives them, with the working-tree CRLF line endings); each hash was also read from the same file in the wave-5 merge head's work tree (`71f550a2b`, `speech-hxi-f119`), and the sizes are that tree's. The type-check oracle (`tsc_oracle.ps1` through `tsc_guarded.ps1`, milestone `w2-bf1121-oracle-r3`, the emitted files over `7d7d546a6`) exited 0 in 22.0 s (peak 1,438 MB) at 21:01Z. Its first run, on the first repair's emission (milestone `w2-bf1121-oracle-r1`, 20:56Z), exited 1 with two TS7024 errors, `ConnectPhoneCard.test.tsx(126,70)` and `(127,43)`, the arrows `() => undefined` of the first two rows of case C-1's `it.each` table, whose return type is circular to infer; the Architect (one read-only consult on `claude-opus-5-6`, 1 minute) gave the cause from TypeScript's own source, and the contract's c3 gave the rows a declared row type (`const ROWS: Array<[string, boolean, () => void]>`, the shape of L-B1's and L-S1's tables), which changed only T3-E5's text.

### Red first (M1) and the focused set (M2)

The guarded runs (`vitest_guarded.ps1` or the base-measurement wrapper `measure_base_runs.ps1` over it, one worker, a 1,024 MB cap, `--reporter=verbose`; each row is the run's `RESULT` line and `Tests` summary read from the saved logs in `%TEMP%\hxi-capped` and the runner's `vitest-guarded.csv`; the time in each row's first cell is the run's UTC end time, from that CSV):

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run M1 on the base (the orchestrator, `m1-bf1121-base`, 41.3 s, peak 482 MB; T1, T2 and T3 of the first repair's emission over `7d7d546a6`) (ended 20:57:52Z) | scratch tree | 3 | 23 failed, 107 passed (130); 5 `not wrapped in act` lines |
| Run M1 (the Builder, `m1-bf1121-red`, 41.0 s, peak 487 MB; the three test files of the final emission over the base's production files) (ended 21:07:05Z) | the branch at `7f3a89933` | 3 | 23 failed, 107 passed (130); the same 23 case ids and first-failure messages as the orchestrator's run; 5 `not wrapped in act` lines |
| Run A on the base (`runA-bf1121-base`, 54.9 s, peak 516 MB) (ended 20:58:56Z) | scratch tree | 11 | 281 passed; 24 `not wrapped in act` lines |
| Run A (the Builder, `m2-bf1121-runA`, 76.4 s, peak 548 MB) (ended 21:12:21Z) | `a6b42fc54`'s files | 11 | 304 passed (the base's 281 and the 23); 24 `not wrapped in act` lines |

The orchestrator's base run used the first repair's emission of the three test files (the oracle's `r1`), because it ran before the type check; the final emission differs from it only in `ConnectPhoneCard.test.tsx` (sha256 `876E5BF6C1F638582C07BCFE31AD5ACC9D84F7C16C35C9E2FE3EA25421D6968E` against `B51C20BA...`), whose C-1 table gained a declared row type, so the red table does not change; the Builder's run is on the final files. The 23 red cases are exactly the 23 new instances (L-B1 x7, L-B2, L-B3 x2, L-S1 x2, L-S2, L-S3 x2, C-1 x3 and C-2 to C-6); the other 107 cases of the three files are green on the base, among them the two existing cases the contract changes. The first failure of each red case is the assertion the contract's section 4 table names, by message in the saved summary: 8 x `findByTestId('bridge-lock-status')` finds no element (L-B1 x7 and L-B2, after one request); 3 x the same for `system-lock-status` (L-S1 x2 and L-S2); 4 x the comparison of the `init` (L-B3 x2 and L-S3 x2: the base's has no `mode`, `redirect` or `cache`, and no `authorization` on the page with `?token=`); 6 x `findByTestId('connect-phone-copy-status')` finds no element (C-1 x3, C-2, C-3 and C-4; before it the base shows the check mark for C-1's first row, the page with no clipboard, and nothing for the other two); C-5 at the list of drawn shapes (`['rect', 'rect']` where `['path']` was expected: the base's first timer has removed the check mark before 1,499 ms); and C-6 at `toBe(0)` after the unmount (`expected 1 to be +0`: the base leaves its timer). So no case failed at its premise. After the eight files are in place all 23 are green in Run A. The contract's section 7 left Run A's peak memory unmeasured; it is 516 MB on the base and 548 MB with the build, under the 1,024 MB cap.

One difference the build produced: Run A prints the base's 24 `not wrapped in act` lines and one line new in kind, React's `Each child in a list should have a unique "key" prop` warning, once, for a child of `ThreadTable`, in case L-S1 `Lock answered with no reason (500)`. The cause is base code that this change does not touch: the bare `<>` that `threads.map` returns at `FullSystem.tsx:154` (`:161` in the base) has no key. The base's `FullSystem.test.tsx` answers the activity route with an empty list (`:45`), and the base's Run A printed no such warning (0 lines), so no base case rendered a thread row; the new cases do, and Run M1 on the base prints the warning once too, in the orchestrator's run and in the Builder's, over the unmodified `FullSystem.tsx`. The contract names the lines it edits, so there is no repair here; the candidate review judged it a P4, inherited, not a regression, and it goes to #2034 as a row (Findings recorded).

### Campaign of record

The orchestrator's runner `run_rows_spec.py` (not in the repository; a row counts as killed only when each case its cell names fails (an id alone needs one failing instance unless the spec gives a count; the record's `failed_names` lists the instances that failed), the run is complete, its stderr log is found and no framework timeout occurred; the baseline needs exit 0), one guarded run of the killer's test file or files per row, the file restored and hashed after each run, on a copy of the candidate's tree in a scratch tree (21:17:22 to 21:25:11Z on 2026-12-23, a quiet window; the first time is the baseline's log stamp and the second the time the record was saved; record `campaign-bf1121.json`, spec `bf1121-rows-spec.json`). 22 runs: the BASE (T1, T2 and T3) passed 130 of 130, and each of the 21 rows of section 6 was killed by every case its cell names; 0 restore failures, and every run ended as expected. A row whose killer is a case id alone names every instance of it; the runner needs one failing instance unless the spec gives a count, and the record's `failed_names` shows that every instance failed in each such row (L-B1 has 7 instances, L-S1 2 and C-1 3); a row whose cell gives a parenthetical names the instance it describes. R16's run also reported an unhandled error, which the runner records and does not count against the row.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE | none (baseline: the three test files of the change) | none | 130 passed (130) | none |
| R1 | `bridgeWrites.ts` | L-B1 (no answer) | 2 failed, 39 passed (41) | **L-B1** |
| R2 | `bridgeWrites.ts` | L-B1 (401) | 1 failed, 40 passed (41) | **L-B1** |
| R3 | `bridgeWrites.ts` | L-B1 (404) | 1 failed, 40 passed (41) | **L-B1** |
| R4 | `bridgeWrites.ts` | L-B1 (500) | 6 failed, 35 passed (41) | **L-B1**, L-B2 |
| R5 | `bridgeWrites.ts` | L-B1 (not locked) | 2 failed, 39 passed (41) | **L-B1** |
| R6 | `useThreadLocks.ts` | L-B1 | 8 failed, 33 passed (41) | **L-B1**, L-B2 |
| R7 | `useThreadLocks.ts` | L-S2 | 1 failed, 73 passed (74) | **L-S2** |
| R8 | `useThreadLocks.ts` | L-B1, L-S1 | 11 failed, 104 passed (115) | **L-B1**, L-B2, **L-S1**, L-S2 |
| R9 | `useThreadLocks.ts` | L-B2, L-S2 | 7 failed, 108 passed (115) | **L-B2**, L-B3, **L-S2**, L-S3, Refresh |
| R10 | `BridgeSystem.tsx` | L-B2 | 1 failed, 40 passed (41) | **L-B2** |
| R11 | `BridgeSystem.tsx` | L-B1 | 8 failed, 33 passed (41) | **L-B1**, L-B2 |
| R12 | `FullSystem.tsx` | L-S2 | 1 failed, 73 passed (74) | **L-S2** |
| R13 | `FullSystem.tsx` | L-S2 | 1 failed, 73 passed (74) | **L-S2** |
| R14 | `FullSystem.tsx` | L-S1 | 3 failed, 71 passed (74) | **L-S1**, L-S2 |
| R15 | `ConnectPhoneCard.tsx` | C-1 | 6 failed, 9 passed (15) | **C-1**, C-2, C-3, C-4 |
| R16 | `ConnectPhoneCard.tsx` | C-1 (the console throws) | 1 failed, 14 passed (15) | **C-1** |
| R17 | `ConnectPhoneCard.tsx` | C-5 | 1 failed, 14 passed (15) | **C-5** |
| R18 | `ConnectPhoneCard.tsx` | C-4 | 1 failed, 14 passed (15) | **C-4** |
| R19 | `ConnectPhoneCard.tsx` | C-5, C-6 | 2 failed, 13 passed (15) | **C-5**, **C-6** |
| R20 | `ConnectPhoneCard.tsx` | C-1 | 6 failed, 9 passed (15) | **C-1**, C-2, C-3, C-4 |
| R21 | `bridgeWrites.ts` | L-B1 (not a thread) | 1 failed, 40 passed (41) | **L-B1** |

### Type check, the whole UI suite and the browser

- `npx tsc -b` and the whole UI suite on the merged tree (the tree at `78ddc6839`, after the first merge of `origin/main`; it holds BF-1121, BF-1122 and BF-1123; the later merge of the main lane's pull request is checked to change no file under `ui/`, so these figures stand for the tree the broad gate runs on, apart from the repair named below): `npx tsc -b` through `tsc_guarded.ps1` (milestone `w23-merged-78ddc6839`, 01:19:51Z on 2026-12-24) exited 0 in 23.1 s (peak 1,355 MB) on that tree, whose `ui/` tree is `435763c135d47183bf6f67e8adc164937b46e85f`. The whole UI suite: shard 1 of 2 passed on it (`run_suite_bf1089.ps1`, one worker, label `w2-suite-s1`, 23:58:31Z to 00:09:39Z on 2026-12-23 and 24: 288 files and 3,629 tests passed in 668.5 s, peak 1,425 MB, the live archive unchanged); shard 2 of 2 passed on it too (`run_suite_bf1089.ps1` through `suite_beside.ps1`, run beside the main lane's gate `bf1124` under their note of 01:59Z on #2173; one worker, label `w2-suite-s2`, 02:05:49Z to 02:16:15Z on 2026-12-24: 288 files passed, 3,402 tests passed and 1 skipped in 622.6 s, peak 1,471 MB, the live archive unchanged), and the two shards' 576 files are all the test files under `ui/src`. After the integrated review (BF-1123's notes, Review) the branch's last commit adds two lines to each of two test fixtures and no production file, so its `ui/` tree is `bb7bf9acde3fe60673f6bfc27789c7cc9e2c67a9`, not the one above; on that tree `npx tsc -b` (milestone `w23-fixture-repair-staged`, 02:17:48Z) exited 0 in 22.1 s (peak 1,458 MB), and the two repaired files with BF-1123's own test file passed (3 files, 77 tests, 30.3 s, `vitest_beside.ps1`, 02:16:50Z). CI's `ui-tests` job runs the whole suite on the pull request. The emitted files over the base type-checked at exit 0 after c3 (What was built).
- **A real browser** (Chromium through Playwright against Vite dev servers, every request answered inside the browser; the base is the wave-5 merge head `71f550a2b` (the tree `f119`) on port 5196, the candidate a scratch tree at commit `c75df3391` (`ui/` tree `a3c7eb0fe`) that holds BF-1121, BF-1122 and BF-1123 over that head, served on the same port after the base server was stopped, and whose sixteen BF-1121 and BF-1122 files equal the oracle's stage final by sha256 (read when these notes were drafted); 2026-12-23, after the wave-5 gate had finished (its receipt: 22:27:15Z); the result files record 22:36Z for the base and 22:40Z for the candidate: `live-bf1121-base.result.json` and `live-bf1121-cand.result.json`), with one unlocked thread, `Hull integrity review`, in the stubbed activity list. **Idle** (the contract's section 12, step 1): the thread row's `outerHTML` on the Bridge (1,379 characters, SHA-1 `14428eff4b78c629e4780ae27aba29ca64c6da48`), the System view's thread table (2,831, `5c54e5fde5c1672c5faf9e2bac5e97c02719da7a`) and the Connect a Device card with `discovery.enabled` true in the settings store (4,366, `78e01cee29592fe7a25f2f70f3f1048f6db5ad31`) are equal on the base and the candidate at 1280 px and at 390 px, and so are the boxes (the Bridge's lock 24 x 24 at (1233, 377) at 1280 px and at (343, 377) at 390 px; the System view's lock 10 x 11.4; the copy button 26 x 26); an earlier candidate run on port 5195 showed the card 17 characters shorter, because its QR code draws path data that depends on the address, which holds the port. **Text** (step 2, candidate only): with the lock answered 500 as plain text, both surfaces show `The vessel did not confirm Lock (500). The thread may still have been locked.` at 1280 px and at 390 px, the row keeps its lock (the Bridge's box is 24 x 24 at the same place before and after), the Bridge's title and lock stay on one line, each text fits its element (`scrollWidth` equal to `clientWidth`) and the document does not scroll sideways; the base shows no text on either surface. **Held** (the pending check): a lock held for 2 s and pressed twice (the second press forced): the base sends two requests on each surface and its control is not busy; the candidate sends one, the control has `aria-busy="true"` and is not `disabled`, and the row changes with the answer. **Copy** (step 3): with `navigator.clipboard` set to `undefined` before load and Copy pressed, the base shows the check mark 300 ms after the press; the candidate shows `The browser did not copy the address. Select it and copy it by hand.` below the address and still draws the copy glyph. No page error was raised in any run. A routed stub cannot show a real vessel's answer; what the HXI shows after it loses its socket was not read here, and the optional live check's action on another device at a real LAN address was not run.

### Review

Each round a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builder), by reading, and a candidate review of the built diff.

- **Round 1** (the whole contract, 33 minutes): `NOT READY`, eleven findings, `Size findings: 0`. R1 (P3): the card's copy had no press ownership: an earlier failed copy that finishes after a later successful one set the not-copied text while the check mark showed, each success started its own 1.5 s timer so an earlier timer shortened a later check, and no timer was cleared on unmount. R2 (P3, injected-only): `copyText` calls `console.warn` unguarded in its catch, so a logger that throws makes `copyText` reject, and the card, which awaited it with no catch, showed no text and left an unhandled rejection. R3 (P3): the clipboard cases did not establish their premises (the check mark's test was only zero rects, so an empty button satisfied the positive assertions, and the refused-write row never asserted that a write was attempted). R4 (P3): no case exercised an OK answer without `locked`. R5 (P3): the census and Run A omitted `StationRowsKeyboard.bf725.test.tsx`, which mounts the real `BridgePanel` and opens Communications. R6 (P3): the live check did not ensure an unlocked thread, and its Copy step needs a client settings snapshot that the token-less read in `useSettingsStore.ts` cannot load from the crew-scope-gated `GET /api/config`. R7 to R11 (P4): the all-outcomes wording of "did not confirm" in a comment and in the DECISIONS rule, a promise that a lock changed elsewhere shows on the next visit, evidence tied to a mutable HEAD, two stale test descriptions, and a missing return annotation on the exported hook. The Architect (one read-only consult on `claude-opus-5-6` for both wave-2 contracts, 10 minutes; design held) upheld all eleven and repaired the contract with 40 old-to-new pairs, `83e6a50f9`.
- **Round 2** (the delta of the first repair): `NOT READY`, `Size findings: 0`, one finding. R2-1 (P4, a real production error path): the live check's second action required that the vessel has no crew-scope token configured, which does not establish that the page has the settings snapshot the Connect a Device card needs (`require_crew_scope` refuses with 403 when the check is locked, before its no-token pass-through, and `GET /api/config` is gated). Every other property held, and the 24 hunks of the first repair mapped to the Architect's pairs. The Architect (one consult, 32 s of model time per its `duration_ms`) gave one pair: the second action now requires only that the vessel is bound to the LAN, and says to skip it when the other device's page does not show the card, `3154c0c16`.
- **Round 3** (the delta of that one-line repair): `NOT READY`, `Size findings: 0`, R2-1 resolved, and one finding. R3-1 (P4, inherited, reachable in a supported, non-default browser configuration): the Copy step requires an `http` LAN address and a visible card but not a page that is really a non-secure context, and a browser that trusts that origin copies, so the card shows the check mark and not the expected text. It was recorded and not repaired: it concerns the Captain's optional live check, not the code (Findings recorded). Its other note, R3-2, corrected the brief's count of the emitted files (12 including `hashes.json`).
- **After the type check:** the emitted files failed `npx tsc -b` with the two errors above, and the contract's c3 repaired them (two old-to-new pairs; no SEARCH text, count, mutation row or run list changed). The Builder built from c3.
- **The built candidate** (the staged diff, about 12 minutes): `READY`, `Size findings: 0`, one P4 (Findings recorded: the unkeyed fragment). It found the eight path-limited diffs equal to sections 3 and 4, the staged paths exactly the eight (427 insertions, 56 deletions), no comment of the Builder's own and no added name left unused (name-and-use searches), `onLocked` called only for a null note (`threadLockNote` requires `answer.ok` and strict equality of the body's `locked` to the requested boolean, `bridgeWrites.ts:99-103`), the texts true for every answer that shows them (the uncertainty wording fits the commit-before-read sequence in `src/probos/ward_room/threads.py:761-785`), the busy check before `run`, which installs the busy entry synchronously (`bridgeWrites.ts:137-141`), the lock's URL, method, body and `Content-Type` kept, `ConnectPhoneCard.tsx:58-82` checking the press generation, catching a rejected `copyText` and owning the timer through effect cleanup, every new case asserting its premise first and releasing held requests in `finally`, the seams compatible (`convertedAreas.guard.test.ts`, the `singleEntry.guard.ad1308.test.ts` glob, the real-Bridge tests, `AgentProfilePanel.tsx:430`), and only contract-named attributes in the idle diff. It did not execute any test, build or browser, nor verify the counts, the mutation results or the type check.

### Departures

None from the contract. The eight files equal the oracle's stage final, and the Builder (a fresh `claude-sonnet-5.5` agent, in one delegation of about 10 minutes) applied the blocks and returned no finding against the contract or the tree; its one finding of the build is the React key warning above, in base code.

### Findings recorded

- **To file on #2034 after a duplicate search, from the candidate review: the System view's thread rows have an unkeyed fragment** (P4, inherited, reachable): `FullSystem.tsx:153-154` returns a bare `<>` from `threads.map` (`:160-161` in the base); keys on the fragment's children do not key the fragment, so a non-empty thread list prints React's key warning. The smallest repair, in a separately authorized change because the contract forbids edits outside its blocks, is `<Fragment key={t.id}>` with the `Fragment` import. The contract should have recorded the warning as a follow-up.
- **To file on #2034 after a duplicate search, round 3's note (R3-1, P4, recorded and not repaired):** the optional live check's Copy step (the contract's section 12, action 2) does not require that the other device's page is a non-secure context; a browser that treats its LAN `http` address as secure copies, and the card then shows the check mark and not the expected text. The smallest repair is to name a non-secure page context as a prerequisite of that step.
- **The contract's section 9.** Settled here: F28; F39's thread lock on both surfaces; the lock's HXI step of F277. To amend on #2034: F27 (`ConnectPhoneCard.tsx` now uses `copyText`; `ArtifactViewer.tsx:117` and `CodeWorkstation.tsx:208` remain, and the second says nothing whether the copy worked or not) and F277 (the lock's site sends the token; the thread creation and the two endorsements do not). Rows to file after a duplicate search: 1. both thread lists show a failed read as an empty list: the answer's status is not checked and the failure is swallowed (`fetchThreads` in `BridgeSystem.tsx` and in `FullSystem.tsx`), and the Bridge then says "No threads"; 2. the settings snapshot is read with no token: `useSettingsStore.ts:177` calls `fetch('/api/config')`, `GET /api/config` requires crew scope (`src/probos/routers/config.py:231`), and when the page's first read is refused the snapshot stays absent and `ConnectPhoneCard.tsx:69` (`if (!enabled) return null;` at `a6b42fc54`) renders nothing; the contract's `:54-61` is the base's anchor, `7d7d546a6`, where the guard is at `:61`. For the main lane, after an HXI step: `PATCH /api/wardroom/threads/{thread_id}` can take `Depends(require_crew_scope)` once a `ui/dist` built from this change is in use.
- **Stated limits** (the contract's sections 2 and 8): when a surface goes away (Communications collapses, or the System view is left) its pending states and texts go, the next visit reads the thread list again and promises no state, and a write is not cancelled; each surface reads its threads once, when it mounts, and a read that fails shows an empty list; the two surfaces do not share a pending state, so if both show a thread each can send its own request; the System view's lock keeps its size and its `title` as its name; and the Connect a Device card renders only when `discovery.enabled` is true.
