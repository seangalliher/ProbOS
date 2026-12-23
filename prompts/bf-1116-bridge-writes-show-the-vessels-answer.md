# BF-1116 -- Mark read, Accept, Mark all read and both Shutdown controls show the vessel's answer, a refusal or no answer instead of nothing, and a running Mark read or Accept makes both of its card's controls pending (#2034 F37, F39 in part)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22
**Status:** Ready to build after BF-1115 and the HXI batch 2 (BF-1110, BF-1111, BF-1112) merge, in its own branch. The blocks are written against `bfcf902d807504dc5bec9855ca7bc2381ce81996`. If a blob differs at the build base, re-anchor mechanically, and ask the Architect if a design point moves.
**Dependencies:** none.
**Estimated tests:** §4. 32 new test instances (32 red, 0 green) in 3 existing test files. No existing case changes.
**Save as:** `prompts/bf-1116-bridge-writes-show-the-vessels-answer.md`

## 0. Scope

**In scope (UI only):** #2034 F37; F39's Mark read, Accept and Mark all read.

Files:
- production:
  - `ui/src/components/bridge/bridgeWrites.ts` (new)
  - `ui/src/components/bridge/BridgeNotifications.tsx`
  - `ui/src/components/BridgePanel.tsx`
  - `ui/src/components/bridge/BridgeSystem.tsx`
  - `ui/src/components/bridge/FullSystem.tsx`
- tests:
  - `ui/src/components/bridge/__tests__/BridgeNotifications.test.tsx`
  - `ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx`
  - `ui/src/components/bridge/FullSystem.test.tsx`

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `BridgeCards.tsx`, `FullKanban.tsx`, `IntentSurface.tsx`, `BridgeCommunications.tsx`, `ConnectPhoneCard.tsx`, `useStore.ts`, `useSettingsStore.ts`, `utils/crewScopeFetch.ts` (imported only), `store/buildQueueApprove.ts`;
- F39's thread lock, build Reject, task-card Approve/Reject and rank changes, and the other items of #2034 (§9);
- every test file not named in §4;
- shipped contracts under `prompts/`.

## 1. Problem (anchors in `bfcf902d8`)

1. **F37.** Both Shutdown controls drop the vessel's answer:
   - `BridgeSystem.tsx:100-115`: the request at `:107-111`, `catch { /* swallow */ }` at `:112`, the reset at `:113-114`;
   - `FullSystem.tsx:222-232`: `:230` swallows.
   - The route answers 200 `{status: 'shutting_down', reason}` after it schedules the stop (`src/probos/routers/system.py:384-438`; the request model is `api_models.py:245-246`).
   - Success, refusal and no answer all end the same way: the button reads SHUTDOWN.
2. **F39, Mark read** (`BridgeNotifications.tsx:212-216`, button `:348-352`). `POST /api/notifications/{id}/ack` answers 200 `{acknowledged}` (`system.py:544-548`). `acknowledged` is false exactly when the vessel holds no notification with that id (`notifications.py:142-145`). The card awaits the fetch and discards the answer.
3. **F39, Accept** (`:218-223`, button `:358-383`). `POST /api/notifications/{id}/accept` answers 200 (`system.py:558-615`) with one of:
   - `{dispatched: false, reason}`, the reason being `not_found` (`:573-574`), `no_action` (`:577-581`, which acknowledges), `no_bus` (`:583-584`), `denied` (`:594-606`, left unacknowledged by BF-771) or `dispatch_error` (`:607-613`, left unacknowledged);
   - `{dispatched: true, intent, responders}` (`:614-615`, which acknowledges).
   The card discards every one of them.
4. **F39, Mark all read** (`BridgePanel.tsx:373-377`, button `:444-455`). `POST /api/notifications/ack-all` answers 200 `{acknowledged: n}` (`system.py:551-555`). The vessel sends its snapshot only when n > 0 (`notifications.py:151-160`). The panel discards the answer.
5. None of these four routes runs a crew-scope check: each handler takes only `runtime` (and, for shutdown, the request and the task tracker), and `APIRouter(prefix="/api")` (`system.py:33`) sets no dependencies.

## 2. Solution (where another section restates a rule, this section governs)

1. **`sendWrite(input, init)`** (new, `bridgeWrites.ts`) calls `fetch(input, init)` once and never rejects. It returns `{ ok, status, body }`:
   - `status` is `null` exactly when the fetch rejected;
   - `body` is the parsed JSON (`readJson`), or `null` when the body is not JSON or no answer came.
2. **The text for each answer** (each function returns `null` where the table says "no text"):

   | Answer | `markReadNote` | `acceptNote` | `markAllReadNote` | `shutdownNote` |
   |---|---|---|---|---|
   | `status === null` | `Mark read got no answer from the vessel.` | `Accept got no answer from the vessel.` | `Mark all read got no answer from the vessel.` | `The shutdown request got no answer from the vessel.` |
   | `!ok` | `The vessel refused Mark read (<status>).` | `The vessel refused Accept (<status>).` | `The vessel refused Mark all read (<status>).` | `The vessel refused the shutdown request (<status>).` |
   | `ok`, and the field below | `acknowledged === true`: no text; `=== false`: `This notification is no longer on the vessel; nothing was marked read.` | `dispatched === true`: `responders === 0` gives `The action was sent; no agent responded.`, any other value gives no text. `dispatched === false` with a string `reason`: the reason's text (§3 BW), or `The vessel did not dispatch the action (<reason>).` for a reason the map lacks | a number above 0: no text; `0`: `The vessel had no unread notifications to mark.` | `The vessel accepted the shutdown request.` |
   | `ok`, anything else | `The vessel's answer to Mark read could not be read.` | `The vessel's answer to Accept could not be read.` | `The vessel's answer to Mark all read could not be read.` | (none: every `ok` answer has the row above) |

3. **A notification card** holds one write state `{ busy, text }`:
   - A press of Mark read or Accept sets `busy` and clears `text`.
   - While `busy` is not null, both buttons are `pending` (the shared `Button`: focusable, `aria-busy`, activation blocked), so no second write starts.
   - When the answer arrives, `busy` is cleared and `text` is set.
   - The text shows in `role="status"` `data-testid="notification-write-status"` after the Accept button, only while it is not null.
4. **Mark all read:** the same state in `BridgePanel`, with `pending` on its button. The text shows in `data-testid="bridge-ack-all-status"` as a full-width row inside the header (the header gains `flexWrap: 'wrap'`).
5. **Shutdown:**
   - The Bridge's control keeps its existing `pending`. A confirmed press clears its note; the answer sets it (`data-testid="bridge-shutdown-status"`, a full-width row in the group, which gains `flexWrap: 'wrap'`).
   - The System view's control does the same (`data-testid="system-shutdown-status"`, under its row), with no pending state (unchanged, §8).
6. **Every request's URL and `init` are unchanged.**
7. **Visible text:** the 21 strings of item 2 and §3 BW. **Log lines:** none.

**Rejected:**
- A `resp.ok` check alone: Accept and Mark read answer 200 with the failure in the body.
- Marking a card read in the HXI before the vessel's event: it would show a state the vessel may not hold.
- A toast or global notice: the text belongs beside the control the Captain pressed.
- Success lines for Mark read, Accept and Mark all read: the vessel's own events change the list. Shutdown gets one because the vessel ends the connection soon after.
- `crewScopeFetch`: the routes have no crew-scope check (§1 item 5), and three test files pin the `init` (§5).
- An always-present live region: §9.

*Decided by the Architect within the delegated envelope:* UI wording, pending states and a shared helper. No control is weakened.

## 3. The change

### 3.1 `ui/src/components/bridge/bridgeWrites.ts`

**BW (new file `ui/src/components/bridge/bridgeWrites.ts`):**
```ts
/* BF-1116 (#2034 F37, F39): a write on the Bridge or the System view shows the vessel's answer. `sendWrite` returns
 * what came back and never rejects; each `...Note` maps that to the text the control shows, or to `null` when the
 * answer needs no text. Each text names only what the answer carried: no answer, a refusal with its HTTP status, a body
 * that could not be read, or one of the route's own outcomes. */

import { readJson } from '../../utils/crewScopeFetch';

/** One write's answer. `status` is `null` when no answer arrived (the fetch rejected); `body` is the parsed JSON, or `null`. */
export interface WriteAnswer {
  ok: boolean;
  status: number | null;
  body: unknown;
}

/** Sends `init` to `input` once. */
export async function sendWrite(input: string, init: RequestInit): Promise<WriteAnswer> {
  let response: Response;
  try {
    response = await fetch(input, init);
  } catch {
    return { ok: false, status: null, body: null };
  }
  return { ok: response.ok, status: response.status, body: await readJson(response) };
}

function fields(body: unknown): Record<string, unknown> | null {
  return typeof body === 'object' && body !== null ? (body as Record<string, unknown>) : null;
}

/** Mark read: `POST /api/notifications/{id}/ack` answers `{ acknowledged }`, false exactly when the vessel holds no
 *  notification with that id (`routers/system.py:544-548`, `notifications.py:142-149`). */
export function markReadNote(answer: WriteAnswer): string | null {
  if (answer.status === null) return 'Mark read got no answer from the vessel.';
  if (!answer.ok) return `The vessel refused Mark read (${answer.status}).`;
  const acknowledged = fields(answer.body)?.acknowledged;
  if (acknowledged === true) return null;
  if (acknowledged === false) return 'This notification is no longer on the vessel; nothing was marked read.';
  return "The vessel's answer to Mark read could not be read.";
}

/** Accept: `POST /api/notifications/{id}/accept` answers 200 with `dispatched`, and a `reason` when it is false
 *  (`routers/system.py:558-615`). Of these reasons, only `no_action` acknowledges the notification. */
const ACCEPT_REASONS: ReadonlyMap<string, string> = new Map([
  ['not_found', 'This notification is no longer on the vessel; nothing was dispatched.'],
  ['no_action', 'This notification has no action to run; the vessel marked it read.'],
  ['no_bus', "The vessel's intent bus is not running; nothing was dispatched."],
  ['denied', "The vessel's authorization check refused the action; the notification stays unread."],
  ['dispatch_error', 'The action failed to dispatch; the notification stays unread, so Accept can be tried again.'],
]);

export function acceptNote(answer: WriteAnswer): string | null {
  if (answer.status === null) return 'Accept got no answer from the vessel.';
  if (!answer.ok) return `The vessel refused Accept (${answer.status}).`;
  const body = fields(answer.body);
  if (body?.dispatched === true) return body.responders === 0 ? 'The action was sent; no agent responded.' : null;
  if (body?.dispatched === false && typeof body.reason === 'string') {
    return ACCEPT_REASONS.get(body.reason) ?? `The vessel did not dispatch the action (${body.reason}).`;
  }
  return "The vessel's answer to Accept could not be read.";
}

/** Mark all read: `POST /api/notifications/ack-all` answers `{ acknowledged }`, the number it marked
 *  (`routers/system.py:551-555`, `notifications.py:151-160`). */
export function markAllReadNote(answer: WriteAnswer): string | null {
  if (answer.status === null) return 'Mark all read got no answer from the vessel.';
  if (!answer.ok) return `The vessel refused Mark all read (${answer.status}).`;
  const marked = fields(answer.body)?.acknowledged;
  if (typeof marked === 'number' && marked > 0) return null;
  if (marked === 0) return 'The vessel had no unread notifications to mark.';
  return "The vessel's answer to Mark all read could not be read.";
}

/** Shutdown: `POST /api/system/shutdown` answers 200 once it has scheduled the stop (`routers/system.py:384-438`). */
export function shutdownNote(answer: WriteAnswer): string {
  if (answer.status === null) return 'The shutdown request got no answer from the vessel.';
  if (!answer.ok) return `The vessel refused the shutdown request (${answer.status}).`;
  return 'The vessel accepted the shutdown request.';
}
```

### 3.2 `ui/src/components/bridge/BridgeNotifications.tsx`

**BN-E1**
SEARCH:
```tsx
import { hostAgentId } from '../chats/chatFilters';
import { DEPT_COLORS } from './BridgeCards';
import { Button } from '../ui/Button';
```
REPLACE:
```tsx
import { hostAgentId } from '../chats/chatFilters';
import { DEPT_COLORS } from './BridgeCards';
import { Button } from '../ui/Button';
import { acceptNote, markReadNote, sendWrite } from './bridgeWrites';
```

**BN-E2**
SEARCH:
```tsx
  const offerId = PRE_CLEAR_OFFER_RE.exec(notification.action_url ?? '')?.[1] ?? null;
  const [preClear, setPreClear] = useState<PreClearState>({ state: 'idle', text: '' });

  useEffect(() => () => { pending.current?.cancel(); }, [notification.id]);
```
REPLACE:
```tsx
  const offerId = PRE_CLEAR_OFFER_RE.exec(notification.action_url ?? '')?.[1] ?? null;
  const [preClear, setPreClear] = useState<PreClearState>({ state: 'idle', text: '' });
  const [write, setWrite] = useState<{ busy: 'ack' | 'accept' | null; text: string | null }>({ busy: null, text: null });

  useEffect(() => () => { pending.current?.cancel(); }, [notification.id]);
```

**BN-E3**
SEARCH:
```tsx
  async function handleAck() {
    try {
      await fetch(`/api/notifications/${notification.id}/ack`, { method: 'POST' });
    } catch { /* swallow */ }
  }

  async function handleAccept(e: MouseEvent) {
    e.stopPropagation();
    try {
      await fetch(`/api/notifications/${notification.id}/accept`, { method: 'POST' });
    } catch { /* swallow */ }
  }
```
REPLACE:
```tsx
  // BF-1116 (#2034 F39): while a write runs both controls are pending, so a press starts one only when none runs. A
  // write clears the earlier text when it starts and sets the text for the vessel's answer when it ends.
  async function handleAck() {
    setWrite({ busy: 'ack', text: null });
    const text = markReadNote(await sendWrite(`/api/notifications/${notification.id}/ack`, { method: 'POST' }));
    setWrite({ busy: null, text });
  }

  async function handleAccept(e: MouseEvent) {
    e.stopPropagation();
    setWrite({ busy: 'accept', text: null });
    const text = acceptNote(await sendWrite(`/api/notifications/${notification.id}/accept`, { method: 'POST' }));
    setWrite({ busy: null, text });
  }
```

**BN-E4**
SEARCH:
```tsx
      {isUnread && (
        <Button onClick={handleAck} style={CARD_SECONDARY}>
          Mark read
        </Button>
```
REPLACE:
```tsx
      {isUnread && (
        <Button onClick={handleAck} pending={write.busy !== null} style={CARD_SECONDARY}>
          Mark read
        </Button>
```

**BN-E5**
SEARCH:
```tsx
        <Button
          data-testid="notification-accept"
          onClick={handleAccept}
          style={{
```
REPLACE:
```tsx
        <Button
          data-testid="notification-accept"
          onClick={handleAccept}
          pending={write.busy !== null}
          style={{
```

**BN-E6**
SEARCH:
```tsx
          {acceptLabel}
        </Button>
      )}    </div>
  );
}
```
REPLACE:
```tsx
          {acceptLabel}
        </Button>
      )}
      {write.text && (
        <div role="status" data-testid="notification-write-status" style={{ marginTop: 6, fontSize: 11, color: '#bbb', overflowWrap: 'anywhere' }}>
          {write.text}
        </div>
      )}
    </div>
  );
}
```

### 3.3 `ui/src/components/BridgePanel.tsx`

**BP-E1**
SEARCH:
```tsx
import { NotificationCard } from './bridge/BridgeNotifications';
import { BridgeShutdown } from './bridge/BridgeSystem';
import { BridgeFaults } from './bridge/BridgeFaults';
```
REPLACE:
```tsx
import { NotificationCard } from './bridge/BridgeNotifications';
import { BridgeShutdown } from './bridge/BridgeSystem';
import { markAllReadNote, sendWrite } from './bridge/bridgeWrites';
import { BridgeFaults } from './bridge/BridgeFaults';
```

**BP-E2**
SEARCH:
```tsx
  // Notification ack all
  async function handleAckAll() {
    try {
      await fetch('/api/notifications/ack-all', { method: 'POST' });
    } catch { /* swallow */ }
  }
```
REPLACE:
```tsx
  // Notification ack all. BF-1116 (#2034 F39): pending while it runs; it clears the earlier text when it starts and sets
  // the text for the vessel's answer when it ends.
  const [ackAll, setAckAll] = useState<{ busy: boolean; text: string | null }>({ busy: false, text: null });
  async function handleAckAll() {
    setAckAll({ busy: true, text: null });
    const text = markAllReadNote(await sendWrite('/api/notifications/ack-all', { method: 'POST' }));
    setAckAll({ busy: false, text });
  }
```

**BP-E3**
SEARCH:
```tsx
      <div ref={headerRef} data-testid="bridge-header" style={{
        display: 'flex',
        alignItems: 'center',
```
REPLACE:
```tsx
      <div ref={headerRef} data-testid="bridge-header" style={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
```

**BP-E4**
SEARCH:
```tsx
          {allUnread > 0 && (
            <Button
              onClick={handleAckAll}
```
REPLACE:
```tsx
          {allUnread > 0 && (
            <Button
              onClick={handleAckAll}
              pending={ackAll.busy}
```

**BP-E5**
SEARCH:
```tsx
            <Close size={14} />
          </IconButton>
        </div>
      </div>

      {/* Scrollable content */}
```
REPLACE:
```tsx
            <Close size={14} />
          </IconButton>
        </div>
        {ackAll.text && (
          <div role="status" data-testid="bridge-ack-all-status" style={{ flexBasis: '100%', marginTop: 6, fontSize: 10, color: '#bbb', overflowWrap: 'anywhere' }}>
            {ackAll.text}
          </div>
        )}
      </div>

      {/* Scrollable content */}
```

### 3.4 `ui/src/components/bridge/BridgeSystem.tsx`

**BS-E1**
SEARCH:
```tsx
import { Field } from '../ui/Field';
import { IconButton } from '../ui/IconButton';
import { Input } from '../ui/Input';
```
REPLACE:
```tsx
import { Field } from '../ui/Field';
import { IconButton } from '../ui/IconButton';
import { Input } from '../ui/Input';
import { sendWrite, shutdownNote } from './bridgeWrites';
```

**BS-E2**
SEARCH:
```tsx
 * focusable and inert to activation while the request is in flight. The
 * request itself is unchanged. */
function ShutdownControl() {
  const [reason, setReason] = useState('');
  const [confirming, setConfirming] = useState(false);
  const [sending, setSending] = useState(false);

  const handleShutdown = async () => {
    if (!confirming) {
      setConfirming(true);
      return;
    }
    setSending(true);
    try {
      await fetch('/api/system/shutdown', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reason }),
      });
    } catch { /* swallow */ }
    setSending(false);
    setConfirming(false);
  };
```
REPLACE:
```tsx
 * focusable and inert to activation while the request is in flight. The
 * request itself is unchanged. BF-1116 (#2034 F37): a confirmed press clears the
 * earlier note; the text for the vessel's answer (`shutdownNote`) shows under the
 * control. */
function ShutdownControl() {
  const [reason, setReason] = useState('');
  const [confirming, setConfirming] = useState(false);
  const [sending, setSending] = useState(false);
  const [note, setNote] = useState<string | null>(null);

  const handleShutdown = async () => {
    if (!confirming) {
      setConfirming(true);
      return;
    }
    setSending(true);
    setNote(null);
    const text = shutdownNote(await sendWrite('/api/system/shutdown', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reason }),
    }));
    setNote(text);
    setSending(false);
    setConfirming(false);
  };
```

**BS-E3**
SEARCH:
```tsx
  return (
    <div role="group" aria-label="Shutdown" style={{ display: 'flex', gap: 6, alignItems: 'flex-end', marginTop: 6 }}>
      <Field label="Reason (optional)" style={{ flex: 1 }}>
```
REPLACE:
```tsx
  return (
    <div role="group" aria-label="Shutdown" style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'flex-end', marginTop: 6 }}>
      <Field label="Reason (optional)" style={{ flex: 1 }}>
```

**BS-E4**
SEARCH:
```tsx
        {confirming ? 'CONFIRM' : 'SHUTDOWN'}
      </Button>
    </div>
  );
}
```
REPLACE:
```tsx
        {confirming ? 'CONFIRM' : 'SHUTDOWN'}
      </Button>
      {note && (
        <div role="status" data-testid="bridge-shutdown-status" style={{ flexBasis: '100%', fontSize: 10, color: '#bbb', overflowWrap: 'anywhere' }}>
          {note}
        </div>
      )}
    </div>
  );
}
```

### 3.5 `ui/src/components/bridge/FullSystem.tsx`

**FS-E1**
SEARCH:
```tsx
import ConnectPhoneCard from './ConnectPhoneCard';
import { ServiceReadiness } from './BridgeSystem';
import { useServiceStatus } from '../../hooks/useServiceStatus';
```
REPLACE:
```tsx
import ConnectPhoneCard from './ConnectPhoneCard';
import { ServiceReadiness } from './BridgeSystem';
import { sendWrite, shutdownNote } from './bridgeWrites';
import { useServiceStatus } from '../../hooks/useServiceStatus';
```

**FS-E2**
SEARCH:
```tsx
function ShutdownPanel() {
  const [reason, setReason] = useState('');
  const [confirming, setConfirming] = useState(false);

  const handleShutdown = async () => {
    if (!confirming) { setConfirming(true); return; }
    try {
      await fetch('/api/system/shutdown', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reason }),
      });
    } catch { /* swallow */ }
    setConfirming(false);
  };
```
REPLACE:
```tsx
// BF-1116 (#2034 F37): a confirmed press clears the earlier note; the text for the vessel's answer (`shutdownNote`)
// shows under the control.
function ShutdownPanel() {
  const [reason, setReason] = useState('');
  const [confirming, setConfirming] = useState(false);
  const [note, setNote] = useState<string | null>(null);

  const handleShutdown = async () => {
    if (!confirming) { setConfirming(true); return; }
    setNote(null);
    const text = shutdownNote(await sendWrite('/api/system/shutdown', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reason }),
    }));
    setNote(text);
    setConfirming(false);
  };
```

**FS-E3**
SEARCH:
```tsx
          {confirming ? 'CONFIRM SHUTDOWN' : 'SHUTDOWN'}
        </button>
      </div>
    </div>
  );
}
```
REPLACE:
```tsx
          {confirming ? 'CONFIRM SHUTDOWN' : 'SHUTDOWN'}
        </button>
      </div>
      {note && (
        <div role="status" data-testid="system-shutdown-status" style={{ marginTop: 6, maxWidth: 400, fontSize: 11, color: '#bbb', overflowWrap: 'anywhere' }}>
          {note}
        </div>
      )}
    </div>
  );
}
```

## 4. Tests

**Test files (keys).** A block whose id begins with one of these keys is a test block:

| Test file |
|---|
| T1 `ui/src/components/bridge/__tests__/BridgeNotifications.test.tsx` |
| T2 `ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx` |
| T3 `ui/src/components/bridge/FullSystem.test.tsx` |

**Stages.** Stage `tests` is the blocks annotated `(M1)`, and stage `final` is every block. The `tests` list below must name exactly the `(M1)` blocks: the block checker parses it, asserts that it equals the annotated set, and stops on a difference.
- stage `tests` = T1-E1, T2-E1, T3-E1;
- stage `final` = every block (adding BW, BN-E1 to BN-E6, BP-E1 to BP-E5, BS-E1 to BS-E4, FS-E1 to FS-E3).

**Harness notes.**
- Every stub answer has the route's shape (§1). A refusal carries FastAPI's `{"detail": ...}`. "No answer" is a rejected fetch (`TypeError('Failed to fetch')`).
- Each case first asserts its premise: the request it is about was sent (with its exact `init` where the case names one).
- **A negative case** (N-R2, N-A2, B-M2) asserts "no text" only after both of these hold: the answer's `bodyUsed` is true, and the control is no longer `aria-busy`. The write sets `busy` before its fetch and clears it in the same state update that sets the text, so the absence is read after the answer has been applied.
- **Cases that hold a request** (N-P1, B-P1, B-S2, S-F2) create the held answer only after a first answer's text is shown, and release it in a `finally`. On the base the first text never shows, so no request is held.
- T1's `afterEach` unstubs `fetch` (`:81-86`); T2's `afterEach` runs `resetBridge` and `vi.unstubAllGlobals()` (`:82-87`); T3's new `afterEach` restores `global.fetch`.

| Case | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|
| N-R1 (4 rows) | red | premise: one `/ack` POST with `{ method: 'POST' }`. `findByTestId('notification-write-status')` rejects: no such element |
| N-R2 | red | premise: the answer was produced. `sent.bodyUsed` stays false (the base never reads the answer); `waitFor` times out |
| N-A1 (10 rows) | red | premise: one `/accept` POST. `findByTestId('notification-write-status')` rejects |
| N-A2 | red | as N-R2 |
| N-P1 (2 rows) | red | premise: one request. The first `findByTestId('notification-write-status')` rejects; no request is held |
| B-M1 (4 rows) | red | premise: one `/ack-all` request. `findByTestId('bridge-ack-all-status')` rejects |
| B-M2 | red | as N-R2 |
| B-P1 | red | premise: one request. The first `findByTestId('bridge-ack-all-status')` rejects; no request is held |
| B-S1 (3 rows) | red | premise: one shutdown request. `findByTestId('bridge-shutdown-status')` rejects |
| B-S2 | red | premise: one request. The first `findByTestId('bridge-shutdown-status')` rejects; no request is held |
| S-F1 (3 rows) | red | premise: the request with today's `init`. `findByTestId('system-shutdown-status')` rejects |
| S-F2 | red | premise: one request. The first `findByTestId('system-shutdown-status')` rejects; no request is held |

Totals: 32 new instances (T1 18, T2 10, T3 4), 32 red, 0 green; no existing case changes.

**Green guards (existing, unchanged):**
- T1: `renders an Accept button and POSTs to the accept endpoint on click` (`:89-103`) and `marks read through a separate native control without opening or accepting` (`:291-298`), which pin the `init`.
- T2: the four shutdown cases (`:90-175`), one of which pins the `init` (`:156-160`).
- T3: every existing case.
- §7's Run A and Run B.

### 4.1 `ui/src/components/bridge/__tests__/BridgeNotifications.test.tsx`

**T1-E1 (M1)**
SEARCH:
```tsx
      expect(useStore.getState().activeProfileAgent).toBe('original-host');
      expect(useStore.getState().activeProfileThreadId).toBe('original-room');
    } finally {
      cleanup();
      useStore.setState(originalState, true);
    }
  });
});
```
REPLACE:
```tsx
      expect(useStore.getState().activeProfileAgent).toBe('original-host');
      expect(useStore.getState().activeProfileThreadId).toBe('original-room');
    } finally {
      cleanup();
      useStore.setState(originalState, true);
    }
  });
});

// BF-1116 (#2034 F39): Mark read and Accept show the text for the vessel's answer. The answers have the routes' shapes
// (src/probos/routers/system.py:544-548 and :558-615); a refusal carries FastAPI's {"detail": ...}.
describe('BF-1116 Mark read and Accept show the vessel\'s answer', () => {
  type Reply = () => Response | Promise<Response>;
  const answer = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });
  const noAnswer: Reply = () => Promise.reject(new TypeError('Failed to fetch'));
  const acceptable = (): NotificationView => makeNotification({ suggested_action: { label: 'Do it', intent: 'direct_message' } });
  const writeStatus = async (): Promise<string | null> => (await screen.findByTestId('notification-write-status')).textContent;

  const MARK_READ: Array<[string, Reply, string]> = [
    ['acknowledged false', () => answer({ acknowledged: false }), 'This notification is no longer on the vessel; nothing was marked read.'],
    ['a refusal (503)', () => answer({ detail: 'unavailable' }, 503), 'The vessel refused Mark read (503).'],
    ['no answer', noAnswer, 'Mark read got no answer from the vessel.'],
    ['a body that is not JSON', () => new Response('<html>', { status: 200 }), "The vessel's answer to Mark read could not be read."],
  ];

  it.each(MARK_READ)('N-R1 Mark read answered with %s shows its text', async (_label, reply, text) => {
    fetchMock.mockImplementation(reply);
    render(<NotificationCard notification={makeNotification()} />);
    fireEvent.click(screen.getByRole('button', { name: 'Mark read' }));
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/ack', { method: 'POST' });
    expect(await writeStatus()).toBe(text);
  });

  it('N-R2 Mark read answered acknowledged true: the answer is read and no text shows', async () => {
    let sent: Response | undefined;
    fetchMock.mockImplementation(async () => (sent = answer({ acknowledged: true })));
    render(<NotificationCard notification={makeNotification()} />);
    const markRead = screen.getByRole('button', { name: 'Mark read' });
    fireEvent.click(markRead);
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/ack', { method: 'POST' });
    await waitFor(() => {
      expect(sent?.bodyUsed).toBe(true);
      expect(markRead).not.toHaveAttribute('aria-busy');
    });
    expect(screen.queryByTestId('notification-write-status')).toBeNull();
  });

  const ACCEPT: Array<[string, Reply, string]> = [
    ['not_found', () => answer({ dispatched: false, reason: 'not_found' }), 'This notification is no longer on the vessel; nothing was dispatched.'],
    ['no_action', () => answer({ dispatched: false, reason: 'no_action' }), 'This notification has no action to run; the vessel marked it read.'],
    ['no_bus', () => answer({ dispatched: false, reason: 'no_bus' }), "The vessel's intent bus is not running; nothing was dispatched."],
    ['denied', () => answer({ dispatched: false, reason: 'denied' }), "The vessel's authorization check refused the action; the notification stays unread."],
    ['dispatch_error', () => answer({ dispatched: false, reason: 'dispatch_error' }), 'The action failed to dispatch; the notification stays unread, so Accept can be tried again.'],
    ['a reason the HXI does not know', () => answer({ dispatched: false, reason: 'quota' }), 'The vessel did not dispatch the action (quota).'],
    ['a dispatch no agent answered', () => answer({ dispatched: true, intent: 'direct_message', responders: 0 }), 'The action was sent; no agent responded.'],
    ['a refusal (503)', () => answer({ detail: 'unavailable' }, 503), 'The vessel refused Accept (503).'],
    ['no answer', noAnswer, 'Accept got no answer from the vessel.'],
    ['an object without dispatched', () => answer({}), "The vessel's answer to Accept could not be read."],
  ];

  it.each(ACCEPT)('N-A1 Accept answered with %s shows its text', async (_label, reply, text) => {
    fetchMock.mockImplementation(reply);
    render(<NotificationCard notification={acceptable()} />);
    fireEvent.click(screen.getByTestId('notification-accept'));
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/accept', { method: 'POST' });
    expect(await writeStatus()).toBe(text);
  });

  it('N-A2 Accept answered with a dispatch two agents answered: the answer is read and no text shows', async () => {
    let sent: Response | undefined;
    fetchMock.mockImplementation(async () => (sent = answer({ dispatched: true, intent: 'direct_message', responders: 2 })));
    render(<NotificationCard notification={acceptable()} />);
    const accept = screen.getByTestId('notification-accept');
    fireEvent.click(accept);
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/accept', { method: 'POST' });
    await waitFor(() => {
      expect(sent?.bodyUsed).toBe(true);
      expect(accept).not.toHaveAttribute('aria-busy');
    });
    expect(screen.queryByTestId('notification-write-status')).toBeNull();
  });

  const CONTROLS = {
    'Mark read': {
      get: (): HTMLElement => screen.getByRole('button', { name: 'Mark read' }),
      refused: 'The vessel refused Mark read (503).',
      held: { acknowledged: false },
      heldText: 'This notification is no longer on the vessel; nothing was marked read.',
    },
    Accept: {
      get: (): HTMLElement => screen.getByTestId('notification-accept'),
      refused: 'The vessel refused Accept (503).',
      held: { dispatched: false, reason: 'denied' },
      heldText: "The vessel's authorization check refused the action; the notification stays unread.",
    },
  } as const;

  it.each([['Mark read', 'Accept'], ['Accept', 'Mark read']] as const)(
    'N-P1 after a refused %s, a held %s makes both controls pending, clears the text and ignores presses; its answer then shows',
    async (firstName, secondName) => {
      const first = CONTROLS[firstName];
      const second = CONTROLS[secondName];
      let release: ((response: Response) => void) | undefined;
      fetchMock
        .mockImplementationOnce(() => Promise.resolve(answer({ detail: 'unavailable' }, 503)))
        .mockImplementationOnce(() => new Promise<Response>((resolve) => { release = resolve; }));
      render(<NotificationCard notification={acceptable()} />);
      fireEvent.click(first.get());
      expect(fetchMock).toHaveBeenCalledTimes(1);
      expect(await writeStatus()).toBe(first.refused);
      try {
        fireEvent.click(second.get());
        expect(fetchMock).toHaveBeenCalledTimes(2);
        expect(first.get()).toHaveAttribute('aria-busy', 'true');
        expect(second.get()).toHaveAttribute('aria-busy', 'true');
        expect(screen.queryByTestId('notification-write-status')).toBeNull();
        fireEvent.click(first.get());
        fireEvent.click(second.get());
        expect(fetchMock).toHaveBeenCalledTimes(2);
      } finally {
        await act(async () => { release?.(answer(second.held)); });
      }
      expect(await writeStatus()).toBe(second.heldText);
      expect(second.get()).not.toHaveAttribute('aria-busy');
    },
  );
});
```

### 4.2 `ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx`

**T2-E1 (M1)**
SEARCH:
```tsx
      expect(document.getElementById(field.getAttribute('aria-labelledby')!), name).toBeInTheDocument();
      expect(field, name).toHaveAttribute('data-hxi-focus');
      expect(field.style.minHeight, name).toBe('24px');
    }
  });
});
```
REPLACE:
```tsx
      expect(document.getElementById(field.getAttribute('aria-labelledby')!), name).toBeInTheDocument();
      expect(field, name).toHaveAttribute('data-hxi-focus');
      expect(field.style.minHeight, name).toBe('24px');
    }
  });
});

// BF-1116 (#2034 F37, F39): Mark all read and the Bridge's Shutdown show the text for the vessel's answer. The answers
// have the routes' shapes (src/probos/routers/system.py:551-555 and :384-438); a refusal carries FastAPI's {"detail": ...}.
describe('BF-1116 Mark all read and Shutdown show the vessel\'s answer', () => {
  const ACK_ALL = '/api/notifications/ack-all';
  const SHUTDOWN = '/api/system/shutdown';
  const noAnswer = (): Promise<Response> => Promise.reject(new TypeError('Failed to fetch'));
  const UNREAD = {
    id: 'unread-1', agent_id: 'engineering-3', agent_type: 'builder', department: 'engineering',
    notification_type: 'info' as const, title: 'Unread notice', detail: '', action_url: '', created_at: 1, acknowledged: false,
  };

  const ACK_ALL_ROWS: Array<[string, () => Response | Promise<Response>, string]> = [
    ['a count of zero', () => json({ acknowledged: 0 }), 'The vessel had no unread notifications to mark.'],
    ['a refusal (503)', () => json({ detail: 'unavailable' }, 503), 'The vessel refused Mark all read (503).'],
    ['no answer', noAnswer, 'Mark all read got no answer from the vessel.'],
    ['a list, not a count', () => json([]), "The vessel's answer to Mark all read could not be read."],
  ];

  it.each(ACK_ALL_ROWS)('B-M1 Mark all read answered with %s shows its text', async (_label, reply, text) => {
    const user = userEvent.setup();
    useStore.setState({ notifications: [UNREAD] });
    const mock = transport(url => (url.pathname === ACK_ALL ? reply() : undefined));
    mount();
    await user.click(await screen.findByRole('button', { name: 'Mark all read' }));
    expect(requestsTo(mock, ACK_ALL)).toHaveLength(1);
    expect((await screen.findByTestId('bridge-ack-all-status')).textContent).toBe(text);
  });

  it('B-M2 Mark all read answered with a count above zero: the answer is read and no text shows', async () => {
    const user = userEvent.setup();
    let sent: Response | undefined;
    useStore.setState({ notifications: [UNREAD] });
    transport(url => (url.pathname === ACK_ALL ? (sent = json({ acknowledged: 1 })) : undefined));
    mount();
    const markAll = await screen.findByRole('button', { name: 'Mark all read' });
    await user.click(markAll);
    await waitFor(() => {
      expect(sent?.bodyUsed).toBe(true);
      expect(markAll).not.toHaveAttribute('aria-busy');
    });
    expect(screen.queryByTestId('bridge-ack-all-status')).toBeNull();
  });

  it('B-P1 after a refused Mark all read, a held one is pending, clears the text and ignores a press; its answer then shows', async () => {
    const user = userEvent.setup();
    let release: ((response: Response) => void) | undefined;
    let calls = 0;
    useStore.setState({ notifications: [UNREAD] });
    const mock = transport(url => {
      if (url.pathname !== ACK_ALL) return undefined;
      calls += 1;
      return calls === 1 ? json({ detail: 'unavailable' }, 503) : new Promise<Response>(resolve => { release = resolve; });
    });
    mount();
    const markAll = await screen.findByRole('button', { name: 'Mark all read' });
    await user.click(markAll);
    expect(requestsTo(mock, ACK_ALL)).toHaveLength(1);
    expect((await screen.findByTestId('bridge-ack-all-status')).textContent).toBe('The vessel refused Mark all read (503).');
    try {
      await user.click(markAll);
      expect(requestsTo(mock, ACK_ALL)).toHaveLength(2);
      expect(markAll).toHaveAttribute('aria-busy', 'true');
      expect(screen.queryByTestId('bridge-ack-all-status')).toBeNull();
      await user.click(markAll);
      expect(requestsTo(mock, ACK_ALL)).toHaveLength(2);
    } finally {
      await act(async () => { release?.(json({ acknowledged: 0 })); });
    }
    expect((await screen.findByTestId('bridge-ack-all-status')).textContent).toBe('The vessel had no unread notifications to mark.');
  });

  const SHUTDOWN_ROWS: Array<[string, () => Response | Promise<Response>, string]> = [
    ['acceptance', () => json({ status: 'shutting_down', reason: '' }), 'The vessel accepted the shutdown request.'],
    ['a refusal (500)', () => json({ detail: 'Internal Server Error' }, 500), 'The vessel refused the shutdown request (500).'],
    ['no answer', noAnswer, 'The shutdown request got no answer from the vessel.'],
  ];

  it.each(SHUTDOWN_ROWS)("B-S1 the Bridge's Shutdown answered with %s shows its text", async (_label, reply, text) => {
    const user = userEvent.setup();
    const mock = transport(url => (url.pathname === SHUTDOWN ? reply() : undefined));
    mount();
    const shutdown = await screen.findByRole('button', { name: 'SHUTDOWN' });
    await user.click(shutdown);
    await user.click(shutdown);
    await waitFor(() => expect(requestsTo(mock, SHUTDOWN)).toHaveLength(1));
    expect((await screen.findByTestId('bridge-shutdown-status')).textContent).toBe(text);
  });

  it('B-S2 a second shutdown request clears the earlier text while it runs; its answer then shows', async () => {
    const user = userEvent.setup();
    let release: ((response: Response) => void) | undefined;
    let calls = 0;
    const mock = transport(url => {
      if (url.pathname !== SHUTDOWN) return undefined;
      calls += 1;
      return calls === 1 ? json({ detail: 'Internal Server Error' }, 500) : new Promise<Response>(resolve => { release = resolve; });
    });
    mount();
    const shutdown = await screen.findByRole('button', { name: 'SHUTDOWN' });
    await user.click(shutdown);
    await user.click(shutdown);
    await waitFor(() => expect(requestsTo(mock, SHUTDOWN)).toHaveLength(1));
    expect((await screen.findByTestId('bridge-shutdown-status')).textContent).toBe('The vessel refused the shutdown request (500).');
    try {
      await user.click(shutdown);
      await user.click(shutdown);
      await waitFor(() => expect(requestsTo(mock, SHUTDOWN)).toHaveLength(2));
      expect(shutdown).toHaveAttribute('aria-busy', 'true');
      expect(screen.queryByTestId('bridge-shutdown-status')).toBeNull();
    } finally {
      await act(async () => { release?.(json({ status: 'shutting_down', reason: '' })); });
    }
    expect((await screen.findByTestId('bridge-shutdown-status')).textContent).toBe('The vessel accepted the shutdown request.');
  });
});
```

### 4.3 `ui/src/components/bridge/FullSystem.test.tsx`

**T3-E1 (M1)**
SEARCH:
```tsx
    const view = render(<ServiceReadiness status={{ ...status, integrations }} />);
    expect(view.container).toHaveTextContent('Integration observations unavailable.');
    expect(view.container).not.toHaveTextContent('initialization checks');
  });
});
```
REPLACE:
```tsx
    const view = render(<ServiceReadiness status={{ ...status, integrations }} />);
    expect(view.container).toHaveTextContent('Integration observations unavailable.');
    expect(view.container).not.toHaveTextContent('initialization checks');
  });
});

// BF-1116 (#2034 F37): the System view's Shutdown shows the text for the vessel's answer (src/probos/routers/system.py:384-438).
describe("BF-1116 the System view's Shutdown shows the vessel's answer", () => {
  let originalFetch: typeof global.fetch;
  let shutdownReply: () => Response | Promise<Response>;
  let shutdownFetch: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    originalFetch = global.fetch;
    const router = makeRouter();
    shutdownFetch = vi.fn<typeof fetch>().mockImplementation(() => Promise.resolve(shutdownReply()));
    global.fetch = vi.fn((input: RequestInfo | URL, init?: RequestInit) => (
      String(input) === '/api/system/shutdown' ? shutdownFetch(input, init) : router(input)
    )) as typeof fetch;
  });

  afterEach(() => {
    cleanup();
    global.fetch = originalFetch;
  });

  /** Arms the control and confirms it: the second press sends the request. */
  function confirmShutdown(): void {
    const button = screen.getByRole('button', { name: 'SHUTDOWN' });
    fireEvent.click(button);
    fireEvent.click(button);
  }

  const ROWS: Array<[string, () => Response | Promise<Response>, string]> = [
    ['acceptance', () => res({ status: 'shutting_down', reason: '' }), 'The vessel accepted the shutdown request.'],
    ['a refusal (500)', () => res({ detail: 'Internal Server Error' }, false, 500), 'The vessel refused the shutdown request (500).'],
    ['no answer', () => Promise.reject(new TypeError('Failed to fetch')), 'The shutdown request got no answer from the vessel.'],
  ];

  it.each(ROWS)('S-F1 Shutdown answered with %s shows its text', async (_label, reply, text) => {
    shutdownReply = reply;
    render(<FullSystem />);
    confirmShutdown();
    expect(shutdownFetch).toHaveBeenCalledWith('/api/system/shutdown', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reason: '' }),
    });
    expect((await screen.findByTestId('system-shutdown-status')).textContent).toBe(text);
  });

  it('S-F2 a second request clears the earlier text while it runs; its answer then shows', async () => {
    let release: ((response: Response) => void) | undefined;
    shutdownReply = () => res({ detail: 'Internal Server Error' }, false, 500);
    render(<FullSystem />);
    confirmShutdown();
    expect(shutdownFetch).toHaveBeenCalledTimes(1);
    expect((await screen.findByTestId('system-shutdown-status')).textContent).toBe('The vessel refused the shutdown request (500).');
    shutdownReply = () => new Promise<Response>((resolve) => { release = resolve; });
    try {
      confirmShutdown();
      expect(shutdownFetch).toHaveBeenCalledTimes(2);
      expect(screen.queryByTestId('system-shutdown-status')).toBeNull();
    } finally {
      await act(async () => { release?.(res({ status: 'shutting_down', reason: '' })); });
    }
    expect((await screen.findByTestId('system-shutdown-status')).textContent).toBe('The vessel accepted the shutdown request.');
  });
});
```

## 5. Enumeration (for the reviewer)

- **The production callers of the four routes** (Absence A2): `BridgePanel.tsx:375`, `BridgeNotifications.tsx:214` and `:221`, `BridgeSystem.tsx:107`, `FullSystem.tsx:225`. All five change. `threadApi.ts:106` is the GET `/context`, not a write.
- **Tests that pin a request's `init`:** `BridgeNotifications.test.tsx:102` and `:297`; `ApprovalsKeyboard.bf724.test.tsx:233`; `BridgeSystemComms.ad1202.test.tsx:156-160`. Every `init` is unchanged.
- **Readers of the changed files as text** (Absence A3):
  - `?raw`: `App.bf710.test.tsx:45` (BridgePanel); `BridgeNotifications.test.tsx:11` (its emoji check, `:111-115`); `convertedAreas.guard.test.ts:15`, `:17` and `:22` (BridgePanel, BridgeSystem, BridgeNotifications). That guard flags raw `<button>`, `<input>`, `<select>`, `<textarea>`, and any `onClick` on a passive tag; the new status `<div>`s carry no `onClick`.
  - the one glob: `singleEntry.guard.ad1308.test.ts:9-11`.
  - `FullSystem.tsx` has no `?raw` reader.
- **Tests that mount a changed component** (20 files; counted with the Grep pattern `<BridgePanel|<FullSystem|<BridgeShutdown|<NotificationCard|<BridgeSystem\b`): the three T files and the 17 files in §7's Run A and Run B.
- **Tests that query an unnamed status:** in `ui/src/components/bridge/__tests__`, 12 lines in 4 files (`BridgeEnvironmentFeed.ad1202` `:418`, `:429`; `BridgeNotifications.issue1414` `:88`, `:98`; `BridgeNotifications` `:177`, `:201`, `:204`, `:218`, `:232`, `:282`; `BridgeShell.ad1202` `:425`, `:448`). None of these cases presses Mark read or Accept, so the write status, which renders only while it has text, adds no second status there.
- **The header and footer heights** are read through a `ResizeObserver` (`BridgePanel.tsx:300-313`), so the new rows move the clearances as the existing content does.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in its file at stage `final`. In this table, `\|` stands for `|`.
- The baseline passes first, and the file is restored after every row.
- Each row runs only its killer's test file.
- Record the base tree and the sha256 of each mutated file: this is the campaign of record.

**Files:**
- `bw` = `bridgeWrites.ts` (killers in T1, T2, T3);
- `bn` = `BridgeNotifications.tsx` (T1);
- `bp` = `BridgePanel.tsx` (T2);
- `bs` = `BridgeSystem.tsx` (T2);
- `fs` = `FullSystem.tsx` (T3).

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| R1 | bw | `  if (answer.status === null) return 'Mark read got no answer from the vessel.';` | (an empty line) | N-R1 (no answer) |
| R2 | bw | `  if (acknowledged === true) return null;` | (an empty line) | N-R2 |
| R3 | bw | `  if (acknowledged === false) return 'This notification is no longer on the vessel; nothing was marked read.';` | (an empty line) | N-R1 (acknowledged false) |
| R4 | bw | `  if (body?.dispatched === true) return body.responders === 0 ? 'The action was sent; no agent responded.' : null;` | `  if (body?.dispatched === true) return null;` | N-A1 (a dispatch no agent answered) |
| R5 | bw | `  if (body?.dispatched === true) return body.responders === 0 ? 'The action was sent; no agent responded.' : null;` | `  if (body?.dispatched === true) return 'The action was sent; no agent responded.';` | N-A2 |
| R6 | bw | `  ['denied', "The vessel's authorization check refused the action; the notification stays unread."],` | (an empty line) | N-A1 (denied), N-P1 |
| R7 | bw | `` return ACCEPT_REASONS.get(body.reason) ?? `The vessel did not dispatch the action (${body.reason}).`; `` (4 leading spaces) | `    return ACCEPT_REASONS.get(body.reason) ?? null;` | N-A1 (a reason the HXI does not know) |
| R8 | bw | `  if (typeof marked === 'number' && marked > 0) return null;` | `  if (typeof marked === 'number' && marked >= 0) return null;` | B-M1 (a count of zero) |
| R9 | bw | `  if (typeof marked === 'number' && marked > 0) return null;` | (an empty line) | B-M2 |
| R10 | bw | `` if (!answer.ok) return `The vessel refused the shutdown request (${answer.status}).`; `` (2 leading spaces) | (an empty line) | B-S1 (a refusal), S-F1 (a refusal) |
| R11 | bw | `    return { ok: false, status: null, body: null };` | `    return { ok: false, status: 0, body: null };` | the no-answer rows of N-R1, N-A1, B-M1, B-S1, S-F1 |
| R12 | bw | `  return { ok: response.ok, status: response.status, body: await readJson(response) };` | `  return { ok: true, status: response.status, body: await readJson(response) };` | N-R1 (a refusal) |
| R13 | bn | `      {write.text && (` | `      {false && (` | N-R1 |
| R14 | bn | `        <Button onClick={handleAck} pending={write.busy !== null} style={CARD_SECONDARY}>` | `        <Button onClick={handleAck} style={CARD_SECONDARY}>` | N-P1 (both rows) |
| R15 | bn | `          pending={write.busy !== null}` | (an empty line) | N-P1 (both rows) |
| R16 | bn | `    setWrite({ busy: 'accept', text: null });` | `    setWrite((prev) => ({ busy: 'accept', text: prev.text }));` | N-P1 (Mark read, then Accept) |
| R17 | bn | `    setWrite({ busy: 'ack', text: null });` | `    setWrite((prev) => ({ busy: 'ack', text: prev.text }));` | N-P1 (Accept, then Mark read) |
| R18 | bp | `              pending={ackAll.busy}` | (an empty line) | B-P1 |
| R19 | bp | `        {ackAll.text && (` | `        {false && (` | B-M1 |
| R20 | bp | `    setAckAll({ busy: true, text: null });` | `    setAckAll((prev) => ({ busy: true, text: prev.text }));` | B-P1 |
| R21 | bs | `      {note && (` | `      {false && (` | B-S1 |
| R22 | bs | `    setNote(null);` | (an empty line) | B-S2 |
| R23 | fs | `      {note && (` | `      {false && (` | S-F1 |
| R24 | fs | `    setNote(null);` | (an empty line) | S-F2 |

- Totals: 24 rows (12 `bw`, 5 `bn`, 3 `bp`, 2 `bs`, 2 `fs`).
- R4 and R5 share an `old`; each row is run alone.
- **No rows** for: the imports; the two `flexWrap` styles (layout only; §10 item 6); the comments.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB; never `ConsultedEvidence.test.tsx` or `IntentSurface.bf812.test.tsx`)

**Run M1 (3 files):**
- `src/components/bridge/__tests__/BridgeNotifications.test.tsx`
- `src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx`
- `src/components/bridge/FullSystem.test.tsx`

**Run A (12 files):**
- the three Run M1 files
- `src/components/bridge/__tests__/BridgeEnvironmentFeed.ad1202.test.tsx`
- `src/components/bridge/__tests__/BridgeShell.ad1202.test.tsx`
- `src/components/approvals/__tests__/ApprovalsKeyboard.bf724.test.tsx`
- `src/components/ui/__tests__/convertedAreas.guard.test.ts`
- `src/__tests__/App.bf710.test.tsx`
- `src/components/__tests__/BridgePanel.clearance.ad1308s2b.test.tsx`
- `src/components/__tests__/BridgePanel.edges.ad1308s3c.test.tsx`
- `src/components/bridge/__tests__/BridgeNotifications.issue1414.test.tsx`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`

**Run B (11 files):**
- `src/__tests__/CapabilityRequestPanel.test.tsx`
- `src/__tests__/WorkStateReconciliation.issue1375.test.tsx`
- `src/__tests__/layoutCrossing.ad1308s3c.test.tsx`
- `src/components/__tests__/BridgeApprovalAttention.bf716.test.tsx`
- `src/components/__tests__/BridgePanel.pin.ad1308s3e.test.tsx`
- `src/components/__tests__/StationRowsKeyboard.bf725.test.tsx`
- `src/components/approvals/__tests__/ApprovalsInBridge.test.tsx`
- `src/components/bridge/__tests__/BridgeFaults.resolution.bf1010.test.tsx`
- `src/components/bridge/__tests__/BridgeFaults.test.tsx`
- `src/components/bridge/__tests__/BridgeNotifications.preClear.test.tsx`
- `src/components/bridge/__tests__/stations.test.tsx`

No `tsc` while a gate runs.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's stage lists, then §3's | From the saved prompt, on the base: apply stage `tests`, then stage `final`. Each SEARCH must match exactly once on the working-tree (CRLF) form, ignoring leading whitespace. Each §6 `old` must occur once at stage `final`. Type-check the emitted files in a scratch tree (`tsc_oracle.ps1`) before M1. | the base tree; the sha256 of each stage's emitted files |
| M1 | Builder | T1-E1, T2-E1, T3-E1 | Apply them on the base; run Run M1. §4's table must hold: 32 red at the named assertions, and every existing case green. Any departure is a hard stop. | each new case's result and first failing assertion; the three files' sha256 against stage `tests` |
| M2 | Builder | BW, BN-E1 to BN-E6, BP-E1 to BP-E5, BS-E1 to BS-E4, FS-E1 to FS-E3 | Run A, then Run B: all green. `grep -c -F "catch { /* swallow */ }" src/components/bridge/BridgeNotifications.tsx` prints 0; the same grep on `src/components/bridge/BridgeSystem.tsx` prints 1 (the thread-list read, `:182`) and on `src/components/bridge/FullSystem.tsx` prints 2 (the thread read and the thread lock, wave 2). | the counts, the runs' counts and warning lines; the eight files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 (the runner's dry run first) | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - No `git stash`; stage by path.
  - A red case that fails at its premise, rather than at the assertion §4 names, is a harness finding: stop and report it.
- **Reruns:**
  - If a mutated file's sha256 changes after the campaign, rerun that file's rows.
  - If T1, T2 or T3 changes, rerun the rows they kill.
  - If a review round changes a block, emit the oracle again before the Builder applies it.

**M2's swallow counts at the base:**
- `BridgeSystem.tsx`: `:112` (shutdown) and `:182` (the thread-list read); `:198` is the thread lock, written `} catch { /* swallow */ }` on the same line.
- `FullSystem.tsx`: `:97` (thread read), `:113` (thread lock), `:230` (shutdown).

The Builder must print these counts at stage `final`. If a count differs, compare it with this list and report it; do not edit to match.

## 8. What does not change

- Each request's URL and `init`.
- The servers' routes.
- The card's open-context status, its Retry, and Pre-clear with its Undo.
- The Bridge Shutdown's arm, confirm, Escape and blur behaviour, and its existing `pending`.
- The System view's Shutdown has no pending state. A second confirmed press while one runs sends a second request, as on the base; BF-1047 makes it inert on the vessel.
- The thread lock, build Reject, task-card Approve/Reject, rank changes and `ConnectPhoneCard` (§9).
- A success of Mark read, Accept (with responders other than 0) or Mark all read (a count above 0) shows no text; the vessel's events update the list as before.
- A write's text stays until the next write of the same control set, or until the card unmounts.

## 9. Follow-ups

**Settled here:** #2034 F37; F39's Mark read, Accept and Mark all read.

**Ticks with evidence** (the orchestrator, after the merge):
- **F23**, repaired by `150e31804` (2026-12-13, AD-1312 S3 M2): `useSettingsStore.ts:257` and `:269`; `SettingsPanel.tsx:51-54` and `:92-101`.
- **F172**, repaired by `4ddcf39fe` (2026-12-14, AD-1312 S4 M3a): `ShipsLockerPanel.tsx:366-370`.
- **F174's SkillManagement half**, repaired by `95861a9ae` (2026-12-14): `SkillManagement.tsx:127-143`, `:252`, `:345`. The StandingOrders directives read (`StandingOrders.tsx:74-87`) is still open.

**The remaining waves** (the Architect drafts each in turn):
- 2: F39's lock ×2, build Reject ×2, task-card Approve/Reject, and F28;
- 3: F39's rank changes and F43, with the silent failed search and the empty result (`BridgeCommunications.tsx:32-36`, `:121`);
- 4: F197, F192;
- 5: F105 and F84 with their siblings below;
- 6: F171, the rest of F174, and the Personnel write siblings.

**New rows to file** (after a duplicate search):
1. A failed Work-tab create clears and closes the form with no word (`ProfileWorkTab.tsx:108-124`; `useStore.ts:3022-3033` only logs the failure). Wave 5.
2. A failed group creation leaves New Chat open with nothing said (`NewChatModal.tsx:70-71`; `threadApi.ts:530`, `:535-537`). Wave 5.
3. Standing Orders approve/revoke and skill re-level/suspend/reinstate swallow failures (`StandingOrders.tsx:127-145`; `SkillManagement.tsx:196-234`). Wave 6.
4. **For the main lane (server):** the Bridge's task cards are inert. Nothing in `src/probos` sets `requires_action`, nothing emits `EventType.TASK_CREATED` or `TASK_UPDATED` (registered at `event_registry/crew.py:101-102`), and `build_state_snapshot` sends no `tasks` key (`runtime.py:2492-2505`). Proposal: decide whether the attention-task path gets a producer or is retired.

**Considered, deferred:** an always-present live region for the Bridge's write texts (MDN: a region should exist before its content changes). The card's existing status and 12 test lines (§5) assume at most one unnamed status per card.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1116 (#2034 F37, F39 in part), UI only. Contract: `prompts/bf-1116-bridge-writes-show-the-vessels-answer.md`, section 2.
>
> **Verify these properties:**
> 1. `bridgeWrites.ts`:
>    - `sendWrite` calls `fetch` once with the `init` it was given, never rejects, and returns `status: null` exactly when the fetch rejected.
>    - For every answer shape in §2 item 2, each `...Note` returns the text its table row names, or `null` where the row says so. Check each text against the route's code (`system.py:384-438`, `:544-615`; `notifications.py:142-160`): a text names only what the answer carried.
> 2. `BridgeNotifications.tsx`:
>    - While `write.busy` is not null, Mark read and Accept are both `pending`.
>    - Each handler sets `busy` and clears `text` before its request, and sets `busy: null` together with `text` after it.
>    - The status renders only while `text` is not null.
>    - Accept still calls `stopPropagation`.
> 3. `BridgePanel.tsx`: the same state rule for Mark all read; the status sits inside the header (`headerRef`), so its height is measured with the header.
> 4. `BridgeSystem.tsx` and `FullSystem.tsx`: a confirmed press clears the note before the request, and the answer sets it. The Bridge keeps its `pending`, Escape and blur behaviour.
> 5. Each request's URL and `init` are byte-identical to the base (§5's pinning tests stay green).
> 6. **Changes no case can make red:** the two `flexWrap` styles (only layout); the comments state only what the code does.
> 7. Each new case asserts its premise first, its title starts with its case id, every negative assertion follows the event it is about (§4's harness notes), and every held request is released in a `finally`.
> 8. Every test helper has two call sites.
> 9. No production or test file outside §0's list changes; §11's tracking files change too.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; steps 1 to 7 in this order before the merge, step 8 after it)

**Before step 3:** `grep -c -F "### BF-1116 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's results, the run counts and §7's counts, the campaign of record, and any departures.
2. **`PROGRESS.md`:** a new top entry dated with the host's local date. The heading's first 120 characters must not contain the word `open`. The heading:
   `**BF-1116 (<date>), #2034 F37, F39 in part -- Mark read, Accept, Mark all read and both Shutdown controls show the vessel's answer, a refusal or no answer, and a running Mark read or Accept makes both of its card's controls pending.**`
   Bullets:
   - **Cause** (§1);
   - **Change** (§2; the Captain rebuilds `ui/dist`, no restart);
   - **Tests:** §4's counts and the mutation campaign of record;
   - **reach:** an Accept refused by the authorization check or failing to dispatch, a Mark read of a notification the vessel no longer holds, a Mark all read with nothing to mark, any refusal, and any write while the vessel is unreachable now show a text; the Shutdown's acceptance shows a text; validated in jsdom;
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1116 -- a write on the Bridge shows the vessel's answer (`<date>`, #2034 F37, F39)
   - **The rule.** A write on the Bridge or the System view shows a text for each answer that needs one: no answer, a refusal with its HTTP status, a body it could not read, or the route's own outcome (for Accept, each `reason`). It shows no text for an answer whose effect the vessel's events show. A write clears its earlier text when it starts. On a notification card, Mark read and Accept are both pending while either runs.
   - **Why.** Accept and Mark read answer HTTP 200 with the failure in the body, and the HXI discarded every answer: a refused Accept, a failed shutdown and a successful one looked the same.
   - **Rejected.** A `resp.ok` check alone; marking a card read before the vessel's event; a toast; success lines for the notification writes.
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`:** no row (UI plumbing; no row examined).
6. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
7. **One documents commit,** staged by path, before the merge. Verify that `gen_ad_ledger.py --check` exits 0 and that `grep -c -F "### BF-1116 -- " DECISIONS.md` prints 1.
8. **#2034, after the merge (the orchestrator owns GitHub; #2034 stays open).**
   - Tick F37.
   - Amend F39's row: `Mark read, Accept and Mark all read repaired: BF-1116, #<pr> (merged <date>); thread lock, build Reject, task-card Approve/Reject and rank changes remain (waves 2 and 3).`
   - Tick F23 and F172 with §9's evidence. Amend F174 with §9's evidence for its SkillManagement half.
   - File §9's new rows 1 to 3 on #2034 and row 4 for the main lane, each after a duplicate search.
   - Post on #2034: `F37 and F39's Mark read, Accept and Mark all read done by BF-1116 in pull request #<n> (merge commit <sha>, <date>). Contract: prompts/bf-1116-bridge-writes-show-the-vessels-answer.md.`

## 12. PR text rules and the live check

**Title:** `HXI: Mark read, Accept, Mark all read and both Shutdown controls show the vessel's answer, a refusal or no answer instead of nothing, and a running Mark read or Accept makes its card's two controls pending` (205 characters). It contains no `AD-` or `BF-`, and none of close, fix or resolve.

**Body:**
- UI only. The Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- Decided by the Architect (section 2): the texts, the pending states and the shared helper.
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check (below).
- Follow-ups: section 9.
- The last line is `Refs #2034`. No closing line; it closes no issue.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers.

**Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing. Run the same pattern over the title and the body.

**What a person can observe:**
- Live: the Shutdown's acceptance; "no answer" for any of the five writes while the vessel is stopped.
- Not live on demand: the refusals (a vessel answering non-2xx), Accept's reason texts (a notification whose action is refused or fails to dispatch), `acknowledged: false`, and a Mark all read count of 0.

**The live check (the Captain, optional; during a planned restart, because step 1 stops the vessel).**
- **Prerequisites:**
  - `ui/dist` rebuilt and the page reloaded with Ctrl+Shift+R;
  - a planned restart;
  - for step 3, an unread notification card on the Bridge.
- **Actions:**
  1. On the Bridge, press SHUTDOWN, then CONFIRM. **Expected:** "The vessel accepted the shutdown request." under the control; then the vessel stops.
  2. After the vessel has exited, with the page still open, press SHUTDOWN and CONFIRM again. **Expected:** "The shutdown request got no answer from the vessel."
  3. If the Bridge still shows a notification card, press its Mark read. **Expected:** "Mark read got no answer from the vessel."
  4. Start the vessel as usual.
- **Limit:** what the HXI shows after it loses its socket was not read here. If the Bridge or the card is gone after step 1, steps 2 and 3 cannot be done, and nothing is attributed.

**Without the Captain:** a scratch Playwright spec (not in `ui/e2e`) on a dev `ui` server.
1. Stub `/api/system/shutdown` with `page.route` to answer 500 `{"detail":"x"}`, confirm the Bridge's Shutdown, and assert the refusal text.
2. Inject a notification with `page.evaluate(async () => { const m = await import('/src/store/useStore.ts'); m.useStore.setState({ notifications: [/* a NotificationView with suggested_action */] }); })`, stub `/api/notifications/*/accept` to answer `{"dispatched":false,"reason":"denied"}`, press Accept, and assert the denied text.

If the Bridge cannot be opened without a vessel, report it; the jsdom cases of §4 then stand alone.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists the five production files, the three test files, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
3. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1116 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [TanStack Query, Mutations](https://tanstack.com/query/latest/docs/framework/react/guides/mutations): a mutation is idle, pending, error or success, with the cause on `error`. **Absorbed:** each write has a pending state and a settled text. **Adapted:** no text where the vessel's own event shows the success.
- [MDN, ARIA status role](https://developer.mozilla.org/docs/Web/Accessibility/ARIA/Reference/Roles/status_role) (implicit `aria-live="polite"`) and [MDN, live regions](https://developer.mozilla.org/docs/Web/Accessibility/ARIA/Guides/Live_regions) (a region should exist before its content changes). **Absorbed:** `role="status"`. **Deferred:** an always-present region (§9).
- Internal:
  - BF-937 (`store/buildQueueApprove.ts`): Approve shows the vessel's message and never rejects. This helper takes that shape.
  - BF-771 (`system.py:595-599`): the server leaves a refused Accept unacknowledged; the HXI now says so.
  - AD-1202 1b: the shared `Button`'s `pending`.
  - BF-1047: a second shutdown request is inert on the vessel.
- `docs/research/reference-projects.md`: not examined (UI plumbing; date used 2026-12-22).
- Blind spots settled:
  - a 200 that carries a failure (Accept, Mark read);
  - a double press of Accept while it runs (both controls pending);
  - a Mark all read the vessel answers with 0, after which no snapshot comes (its text);
  - the header and footer clearances (measured through `ResizeObserver`);
  - the Retry-open button keyed on the open message's words (`BridgeNotifications.tsx:353`): the write text is separate state, so it never shows that button.

## 15. Verified Against Codebase (2026-12-22 at `bfcf902d807504dc5bec9855ca7bc2381ce81996`; read by path at `D:\ProbOS-worktrees\speech-hxi-f115`; git run by commit id, `cd` and `git -C` denied)

```
git ls-tree bfcf902d8 <files>
  a643779670e76106bc0985762ee09a4e5680ed2c ui/src/components/BridgePanel.tsx
  c7bdf7d85494ca93417f9b80901957b4fc4fab6d ui/src/components/bridge/BridgeNotifications.tsx
  6dc495fe14ab184a88d6457e034c90d57bcd2b7a ui/src/components/bridge/BridgeSystem.tsx
  02bf9dfee8f556405ffcb5f498218b2cb809d4e8 ui/src/components/bridge/FullSystem.tsx
  fb362603bb28f258d0a2064bb25075a693153634 ui/src/components/bridge/FullSystem.test.tsx
  110450de789140b51b5b8a8ff20a43861b2223d5 ui/src/components/bridge/__tests__/BridgeNotifications.test.tsx
  30adc5772b133cab4fd2237721495d6b4a4b8afc ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx
  a059017751a407bac67787aca39ff0a4bdfce5c5 ui/src/utils/crewScopeFetch.ts
git log -1 --format="%h %ad %s" bfcf902d8 -- <each production file>
  BridgeNotifications.tsx 6720bf7b3 2026-12-03 (AD-1202 1b, M3)
  BridgeSystem.tsx 3ffce327e 2026-12-13 (AD-1312 s3 M1)
  FullSystem.tsx 144993a23 2026-09-13 (#1368)
  BridgePanel.tsx 8f1ede133 2026-12-15 (BF-1010 slice 2)
git rev-parse origin/main   1140c4b9fc46cade96e580ce26426e6f3e4065b0
BridgeSystem.tsx 1-252 (whole file); FullSystem.tsx 1-40, 84-301; BridgeNotifications.tsx 1-120, 195-387
BridgePanel.tsx 3-25, 266-313, 345-489, 575-634; BridgeCards.tsx 93-222; FullKanban.tsx 60-115
crewScopeFetch.ts 1-80 (whole file: readJson :36-42); Button.tsx 47, 66-78; buildQueueApprove.ts 1-32
src/probos/routers/system.py 33, 384-438, 491-505, 544-615; notifications.py 138-160; api_models.py 245-246
src/probos/routers/build.py 27, 59-83, 229-268; wardroom.py 21, 317-328; runtime.py 2479-2505
BridgeNotifications.test.tsx 1-121, 284-380; BridgeSystemComms.ad1202.test.tsx 1-180, 318-331
FullSystem.test.tsx 1-408 (whole file); ApprovalsKeyboard.bf724.test.tsx 1-110, 210-244
convertedAreas.guard.test.ts 1-383 (whole file); App.bf710.test.tsx 60-149; singleEntry.guard.ad1308.test.ts 1-40
BridgeEnvironmentFeed.ad1202.test.tsx 330-430
```

### Absence Verified (2026-12-22, frozen tree `speech-hxi-f115`)

```
A1 CLAIM: no server producer of the Bridge's task cards (wave 2, §9 row 4)
   RUN:   Grep "requires_action" in src/probos                    FOUND: no matches
   RUN:   Grep "EventType\.TASK_(CREATED|UPDATED)\b" in src/probos  FOUND: no matches
   RUN:   Read runtime.py 2492-2505 (build_state_snapshot)        FOUND: no "tasks" key
   HOLDS: yes
A2 CLAIM: five production write sites of these routes
   RUN:   Grep "/api/notifications/|/api/system/shutdown|/ack-all|/accept`" in ui/src, excluding __tests__ and *.test.*
   FOUND: BridgePanel.tsx:375; BridgeNotifications.tsx:214, :221; BridgeSystem.tsx:107; FullSystem.tsx:225;
          threadApi.ts:106 (GET /context); types.ts:458 (a comment)
   HOLDS: yes
A3 CLAIM: the text readers of the changed files are the ones in §5
   RUN:   Grep "(BridgeNotifications|BridgeSystem|FullSystem|BridgePanel)(\.tsx)?\?raw|import\.meta\.glob" in ui/src
   FOUND: App.bf710.test.tsx:45; BridgeNotifications.test.tsx:11; convertedAreas.guard.test.ts:15, :17, :22;
          singleEntry.guard.ad1308.test.ts:9
   HOLDS: yes
A4 CLAIM: Settings keeps its draft in memory only (F192 holds)
   RUN:   Grep "Storage|beforeunload" in ui/src/store/useSettingsStore.ts   FOUND: no matches
   RUN:   Grep "beforeunload" in ui/src   FOUND: App.tsx:73-74, CompactApp.tsx:123-124 (camera), transformersStt.ts:892, :957, useCameraStream.ts:6
   HOLDS: yes
A5 CLAIM: F172's old text is gone from production
   RUN:   Grep "Catalog unavailable" in ui/src   FOUND: ShipsLockerPanel.test.tsx:110 (a comment) only
   HOLDS: yes
A6 CLAIM: the new module and its test ids do not exist yet
   RUN:   Grep "notification-write-status|bridge-ack-all-status|bridge-shutdown-status|system-shutdown-status|bridgeWrites|sendWrite" in ui
   FOUND: no matches
   RUN:   Glob ui/src/components/bridge/bridgeWrite*   FOUND: none
   HOLDS: yes
A7 CLAIM: unnamed status queries in ui/src/components/bridge/__tests__ are 12 lines in 4 files
   RUN:   Grep "ByRole\('status'" in components/bridge/__tests__ and components/approvals/__tests__ (read each hit for a name option)
   FOUND: unnamed: BridgeEnvironmentFeed.ad1202 :418, :429; BridgeNotifications.issue1414 :88, :98;
          BridgeNotifications :177, :201, :204, :218, :232, :282; BridgeShell.ad1202 :425, :448
   HOLDS: yes
A8 CLAIM: no wave file changed on origin/main in the last 3 days except crewScopeFetch.ts (already in the frozen tree)
   RUN:   git log origin/main --since="3 days ago" --format="%h %s" -- <the seven wave files> ui/src/utils/crewScopeFetch.ts
   FOUND: 219e28f9f BF-1102, M2 (crewScopeFetch.ts)
   HOLDS: yes
A9 CLAIM: BF-1116 is free
   RUN:   git log --all --format=%s | grep -o -E "BF-(111[3-9]|11[2-9][0-9]|1[2-9][0-9][0-9])"   FOUND: BF-1115 (3 lines)
   RUN:   git log --all --name-only --format= -- "prompts/bf-111*" "prompts/bf-112*"   FOUND: bf-1110, bf-1111, bf-1112, bf-1113, bf-1115
   RUN:   Glob prompts/bf-11[1-9]*.md in speech-hxi-f117   FOUND: bf-1110, bf-1111, bf-1112, bf-1115
   RUN:   git branch --list -a "*bf-11*"   FOUND: up to fix/bf-1115-...; fix/bf-1113-... present
   RUN:   gh search issues --repo seangalliher/ProbOS "BF-1116"   FOUND: no title containing BF-1116
   RUN:   Grep "BF-1[01][0-9][0-9]" in docs/development/roadmap.md   FOUND: no matches
   HOLDS: yes (BF-1113 and BF-1114 belong to the main lane)
A10 CLAIM: the failed Work-tab create is not filed on #2034
   RUN:   Grep "createWorkItem" and (case-insensitive) "Failed to create|work item creat|create a work item|creation fail"
          in issue-2034-all.txt   FOUND: no matches
   HOLDS: yes (search again before filing; the saved file was fetched at 01:57Z)
```
