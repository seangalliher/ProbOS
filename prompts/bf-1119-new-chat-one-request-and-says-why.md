# BF-1119 -- New Chat sends one create request at a time and says why a group was not opened (#2034 F105 and its sibling)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-23
**Status:** Ready to build on `origin/main` `d120cd426`. If a blob differs from §15 at the build base, re-anchor mechanically, and ask the Architect if a design point moves.
**Dependencies:** none. It shares no file with BF-1116, BF-1118, BF-1120 or wave 3.
**Estimated tests:** §4. 6 new test instances (6 red, 0 green) in 1 new test file. One existing case changes its stubbed failure value.
**Save as:** `prompts/bf-1119-new-chat-one-request-and-says-why.md`

## 0. Scope

**In scope (UI only):** #2034 F105, and the failed group creation that says nothing.

Files:
- production:
  - `ui/src/components/chats/NewChatModal.tsx`
  - `ui/src/components/sidebar/threadApi.ts`
  - `ui/src/components/sidebar/ThreadSidebar.tsx` (one line, for the type)
- tests:
  - `ui/src/components/chats/__tests__/NewChatModal.start.f105.test.tsx` (new)
  - `ui/src/components/chats/__tests__/NewChatModal.hydrate.test.tsx`

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `useStore.ts`, `ui/Button.tsx`, `utils/crewScopeFetch.ts` (imported only), `AddParticipantPopover.tsx`;
- what the sidebar's own New chat button shows (§9 row 1);
- every test file not named above, and shipped contracts under `prompts/`.

## 1. Problem (anchors in `d120cd426`)

1. **A second press makes a second group.** `NewChatModal.tsx:186-187`: `onClick={() => void onStart()}`, `disabled={selected.length < 1}`. Nothing marks a running creation, so each press sends its own `POST /api/threads`.
2. **A failed creation says nothing.** `createThread` (`threadApi.ts:522-539`) returns `null` for a non-2xx answer, no answer, a body that is not JSON and a body with no string `id`. The modal then runs `if (!thread) return;` (`:71`) and stays open.
3. **The route** answers 200 with the thread (`src/probos/routers/threads.py:250-263`), or 503 `{"detail": "Chat thread store not available"}` (`:38-42`).

## 2. Solution (where another section restates a rule, this section governs)

1. **`createThread` returns the thread, or a `CreateThreadFailure`** `{ failure, status }`:

   | The answer | `failure` | `status` |
   |---|---|---|
   | the fetch rejected | `no_answer` | `null` |
   | not 2xx | `refused` | the HTTP status |
   | 2xx, with a body that is not JSON or has no string `id` | `unreadable` | the HTTP status |

2. **New Chat shows a text for each failure,** in `role="status"` `data-testid="new-chat-status"`:

   | `failure` | Text |
   |---|---|
   | `refused` | `The vessel refused to create the group (<status>).` |
   | `no_answer` | `Creating the group got no answer from the vessel. The group may still have been created.` |
   | `unreadable` | `The vessel's answer about the new group could not be read. The group may have been created.` |

3. **While a creation runs:**
   - Start is `pending` (the shared `Button`: focusable, `aria-busy`, activation blocked) and reads `Creating…`;
   - the chips and the picker are `inert`, because the request already carries the participants;
   - Cancel and Escape still close the modal, as before.
4. **After a failure,** if the modal is still mounted when it arrives, the modal stays open with its selection and shows the text, and Start can be pressed again. A press of Start for a group clears the text.
5. A 1:1 (one crew member selected) sends no create request and is unchanged.

**Rejected:**
- A pending guard alone: a failure would still say nothing.
- Native `disabled` while pending: a focused button that becomes disabled drops focus to `body`.
- A second argument on `createThread` that receives the reason: existing cases pin its exact arguments.
- Leaving the picker usable while pending: a crew member added then would not be in the group.

*Decided by the Architect within the delegated envelope:* UI wording and a pending state. No control is weakened.

## 3. The change

### 3.1 `ui/src/components/sidebar/threadApi.ts`

**TA-E1**
SEARCH:
```ts
 * principles stack.
```
REPLACE:
```ts
 * principles stack. ``createThread`` answers a ``CreateThreadFailure``
 * instead, so that its caller can say what went wrong (BF-1119).
```

**TA-E2**
SEARCH:
```ts
import { jsonPost } from '../../utils/crewScopeFetch';
```
REPLACE:
```ts
import { jsonPost, readJson } from '../../utils/crewScopeFetch';
```

**TA-E3**
SEARCH:
```ts
export async function createThread(body: CreateThreadBody): Promise<AD791aChatThreadView | null> {
  const mark = callLiveMark();
  try {
    const res = await fetch('/api/threads', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    if (!res.ok) return null;
    // POST /api/threads returns thread.to_dict() DIRECTLY (verified
    // at routers/threads.py:117) — not wrapped under {thread: ...}.
    const data = (await res.json()) as AD791aChatThreadView;
    return data && typeof data.id === 'string' ? fenceCallLive(data, mark) : null;
  } catch {
    return null;
  }
}
```
REPLACE:
```ts
/** BF-1119 (#2034): why `createThread` has no thread to give. `status` is the answer's HTTP status, or `null` when no
 *  answer came. */
export interface CreateThreadFailure {
  failure: 'refused' | 'no_answer' | 'unreadable';
  status: number | null;
}

export async function createThread(body: CreateThreadBody): Promise<AD791aChatThreadView | CreateThreadFailure> {
  const mark = callLiveMark();
  let res: Response;
  try {
    res = await fetch('/api/threads', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  } catch {
    return { failure: 'no_answer', status: null };
  }
  if (!res.ok) return { failure: 'refused', status: res.status };
  // POST /api/threads returns thread.to_dict() directly, not wrapped under {thread: ...}.
  const data = (await readJson(res)) as AD791aChatThreadView | null;
  return data && typeof data.id === 'string'
    ? fenceCallLive(data, mark)
    : { failure: 'unreadable', status: res.status };
}
```

### 3.2 `ui/src/components/sidebar/ThreadSidebar.tsx`

**TS-E1**
SEARCH:
```tsx
      participants: [yeo.id],
    });
    if (!thread) return;
```
REPLACE:
```tsx
      participants: [yeo.id],
    });
    if ('failure' in thread) return;
```

### 3.3 `ui/src/components/chats/NewChatModal.tsx`

**NC-E1**
SEARCH:
```tsx
 *                 (createdThreads.ts), in both paths.
```
REPLACE:
```tsx
 *                 (createdThreads.ts), in both paths. BF-1119: one creation at a time; if the
 *                 modal is still mounted when one fails, it keeps its selection and says why.
```

**NC-E2**
SEARCH:
```tsx
import { Close } from '../icons/Glyphs';
import { createThread } from '../sidebar/threadApi';
```
REPLACE:
```tsx
import { Close } from '../icons/Glyphs';
import { createThread, type CreateThreadFailure } from '../sidebar/threadApi';
import { Button } from '../ui/Button';
```

**NC-E3**
SEARCH:
```tsx
export function NewChatModal({ onClose, seedParticipantId }: { onClose: () => void; seedParticipantId?: string }): ReactElement {
```
REPLACE:
```tsx
/** BF-1119: the Captain's words for a creation that gave no thread. Only a refusal says the vessel turned it down. */
function createGroupNote({ failure, status }: CreateThreadFailure): string {
  if (failure === 'refused') return `The vessel refused to create the group (${status}).`;
  if (failure === 'no_answer') return 'Creating the group got no answer from the vessel. The group may still have been created.';
  return "The vessel's answer about the new group could not be read. The group may have been created.";
}

export function NewChatModal({ onClose, seedParticipantId }: { onClose: () => void; seedParticipantId?: string }): ReactElement {
```

**NC-E4**
SEARCH:
```tsx
  const [selected, setSelected] = useState<string[]>(seedParticipantId ? [seedParticipantId] : []);
```
REPLACE:
```tsx
  const [selected, setSelected] = useState<string[]>(seedParticipantId ? [seedParticipantId] : []);
  // BF-1119: a group creation is running, and why the last one gave no group ('' when there is nothing to say).
  const [creating, setCreating] = useState(false);
  const [note, setNote] = useState('');
```

**NC-E5**
SEARCH:
```tsx
    const thread = await createThread({ title, participants: selected });
    if (!thread) return; // Tier-2 honest-degrade: keep the modal open, no throw
```
REPLACE:
```tsx
    setNote('');
    setCreating(true);
    const thread = await createThread({ title, participants: selected });
    setCreating(false);
    if ('failure' in thread) {
      setNote(createGroupNote(thread));
      return;
    }
```

**NC-E6**
SEARCH:
```tsx
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 10, flexShrink: 0, maxHeight: '30%', overflowY: 'auto' }}>
```
REPLACE:
```tsx
        <div inert={creating} style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 10, flexShrink: 0, maxHeight: '30%', overflowY: 'auto' }}>
```

**NC-E7**
SEARCH:
```tsx
      <div style={{ position: 'relative', flex: 1, minHeight: 240 }}>
```
REPLACE:
```tsx
      <div inert={creating} style={{ position: 'relative', flex: 1, minHeight: 240 }}>
```

**NC-E8**
SEARCH:
```tsx
        <div style={{ flex: 1 }} />
        <button
          data-testid="new-chat-start"
          onClick={() => void onStart()}
          disabled={selected.length < 1}
          style={{
            cursor: selected.length < 1 ? 'default' : 'pointer',
```
REPLACE:
```tsx
        <div role="status" data-testid="new-chat-status" style={{ flex: 1, minWidth: 0, fontSize: 11, color: COLOR_ACTIVE, overflowWrap: 'anywhere' }}>
          {note}
        </div>
        <Button
          data-testid="new-chat-start"
          onClick={() => void onStart()}
          disabled={selected.length < 1}
          pending={creating}
          style={{
            flexShrink: 0,
            lineHeight: 'normal',
            cursor: selected.length < 1 ? 'default' : 'pointer',
```

**NC-E9**
SEARCH:
```tsx
            opacity: selected.length < 1 ? 0.5 : 1,
          }}
        >
          Start chat
        </button>
```
REPLACE:
```tsx
            opacity: selected.length < 1 ? 0.5 : 1,
          }}
        >
          {creating ? 'Creating…' : 'Start chat'}
        </Button>
```

## 4. Tests

**Test files (keys).** A block whose id begins with one of these keys is a test block:

| Test file |
|---|
| TP `ui/src/components/chats/__tests__/NewChatModal.start.f105.test.tsx` (new) |
| T1 `ui/src/components/chats/__tests__/NewChatModal.hydrate.test.tsx` |

**Stages.** Stage `tests` is the blocks annotated `(M1)`, and stage `final` is every block.
- stage `tests` = TP;
- stage `final` = every block (adding T1-E1, TA-E1 to TA-E3, TS-E1, NC-E1 to NC-E9).

T1-E1 is not in stage `tests`: its stubbed failure is the new return value, which the base would take for a thread.

**Harness notes.**
- TP uses the real modal and `threadApi` with a stubbed `fetch` and a recording presenter. Its cases go from the HTTP answer to the text, to the request to present the room, or to both. They do not show a room opening.
- "No answer" is a rejected fetch (`TypeError('Failed to fetch')`). The refusal has the route's shape (§1 item 3).
- G-P1 and G-P2 hold a request. The press that starts it is inside the `try`, and the `finally` releases it.

| Case | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|
| G-N1 (4 rows) | red | premise: one create request. `getByTestId('new-chat-status')` finds no element, so `waitFor` times out |
| G-P1 | red | premise: one create request, with the picker usable before it. `expect(start).toHaveAttribute('aria-busy', 'true')` fails. The `finally` releases the held request |
| G-P2 | red | premise: one create request. The first `waitFor` on `new-chat-status` times out; no request is held |

Totals: 6 new instances, 6 red, 0 green.

**One existing case changes:** `does not hydrate when createThread honest-degrades to null` (T1) stubs the new failure value instead of `null`. What it asserts is unchanged.

**Green guards (existing, unchanged):**
- `NewChatModal.test.tsx` and `NewChatModal.presenter.ad1308s3b.test.tsx`: Start's native `disabled` with nothing selected, the exact `createThread` arguments, and a Cancel during a creation;
- `callLive.bf1027.test.ts`: its census reads `threadApi.ts` as text and requires `createThread` to take a mark and fence its answer;
- `ThreadSidebar.newChat.test.tsx`;
- `ProfileChatTab.threadTranscript.test.tsx:541`: no emoji in `NewChatModal.tsx` or `threadApi.ts`.

### 4.1 `ui/src/components/chats/__tests__/NewChatModal.start.f105.test.tsx`

**TP (new file `ui/src/components/chats/__tests__/NewChatModal.start.f105.test.tsx`):** (M1)
```tsx
/* BF-1119 (#2034 F105): Start sends one create request at a time, and a creation that hands back no thread says why.
 * The modal, threadApi and store are real; `fetch` is stubbed and the destination presenter is a recorder, so a success
 * ends at the request to present the room. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';

import type { DestinationPresenter } from '../../../navigation/destinations';
import { DestinationPresenterContext } from '../../../navigation/presenterContext';
import type { Agent } from '../../../store/types';
import { useStore } from '../../../store/useStore';
import { NewChatModal } from '../NewChatModal';

const THREAD = { id: 'new-1', title: 'Bones, Scott', participants: ['mccoy', 'scotty'], created_at: 0, last_active_at: 0 };
const REFUSED = 'The vessel refused to create the group (503).';

const create = vi.fn<() => Promise<Response>>();
const present = vi.fn<DestinationPresenter>(() => 'opened');
const onClose = vi.fn();

function mkAgent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

const refusal = () => Response.json({ detail: 'Chat thread store not available' }, { status: 503 });
const statusText = () => screen.getByTestId('new-chat-status').textContent;

/** The modal with both crew members picked; returns its Start button. */
function pickTwo(): HTMLElement {
  render(
    <DestinationPresenterContext.Provider value={present}>
      <NewChatModal onClose={onClose} />
    </DestinationPresenterContext.Provider>,
  );
  fireEvent.click(screen.getAllByTestId('add-participant-row')[0]); // Bones (mccoy)
  fireEvent.click(screen.getAllByTestId('add-participant-row')[0]); // Scott (scotty)
  return screen.getByTestId('new-chat-start');
}

/** The next create request stays unanswered until the returned function is called. */
function holdNextCreate(): (answer: Response) => void {
  let release!: (answer: Response) => void;
  create.mockReturnValueOnce(new Promise<Response>((resolve) => { release = resolve; }));
  return release;
}

beforeEach(() => {
  create.mockReset();
  present.mockClear();
  onClose.mockClear();
  vi.stubGlobal('fetch', vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => (
    String(url) === '/api/threads' && init?.method === 'POST' ? create() : Response.json({})
  )));
  useStore.setState({
    agents: new Map([['mccoy', mkAgent('mccoy', 'Bones')], ['scotty', mkAgent('scotty', 'Scott')]]),
    chatThreads: new Map(),
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
});

describe('New Chat group creation (BF-1119, #2034 F105)', () => {
  it.each([
    ['a refusal', refusal, REFUSED],
    ['no answer', () => { throw new TypeError('Failed to fetch'); },
      'Creating the group got no answer from the vessel. The group may still have been created.'],
    ['a body that is not JSON', () => new Response('<html></html>', { status: 200 }),
      "The vessel's answer about the new group could not be read. The group may have been created."],
    ['a body with no thread id', () => Response.json({}),
      "The vessel's answer about the new group could not be read. The group may have been created."],
  ] as Array<[string, () => Response, string]>)('G-N1 a failed creation says why and keeps the selection: %s', async (_name, answer, text) => {
    create.mockImplementation(async () => answer());
    const start = pickTwo();

    fireEvent.click(start);
    expect(create).toHaveBeenCalledTimes(1);

    await waitFor(() => expect(statusText()).toBe(text));
    expect(screen.getByTestId('new-chat-selected-mccoy')).toBeInTheDocument();
    expect(screen.getByTestId('new-chat-selected-scotty')).toBeInTheDocument();
    expect(start).toBeEnabled();
    expect(start).not.toHaveAttribute('aria-busy');
    expect(present).not.toHaveBeenCalled();
    expect(onClose).not.toHaveBeenCalled();
  });

  it('G-P1 while a creation runs, a second press sends nothing and the selection cannot change; the answer requests one room presentation', async () => {
    const release = holdNextCreate();
    const start = pickTwo();
    const picker = screen.getByTestId('add-participant-popover');
    const chip = screen.getByTestId('new-chat-selected-mccoy');
    expect(picker.closest('[inert]')).toBeNull();
    expect(chip.closest('[inert]')).toBeNull();
    try {
      fireEvent.click(start);
      expect(create).toHaveBeenCalledTimes(1);
      expect(start).toHaveAttribute('aria-busy', 'true');
      expect(start.textContent).toBe('Creating…');
      expect(picker.closest('[inert]')).not.toBeNull();
      expect(chip.closest('[inert]')).not.toBeNull();

      fireEvent.click(start);
      expect(create).toHaveBeenCalledTimes(1);
    } finally {
      release(Response.json(THREAD));
    }
    await waitFor(() => expect(present).toHaveBeenCalledTimes(1));
    expect(present).toHaveBeenCalledWith({ kind: 'room', hostId: 'mccoy', threadId: 'new-1' });
    expect(onClose).toHaveBeenCalledTimes(1);
    expect(create).toHaveBeenCalledTimes(1);
  });

  it('G-P2 pressing Start again after a failure clears the text and sends one new request', async () => {
    create.mockImplementationOnce(async () => refusal());
    const start = pickTwo();
    fireEvent.click(start);
    expect(create).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(statusText()).toBe(REFUSED));

    const release = holdNextCreate();
    try {
      fireEvent.click(start);
      expect(create).toHaveBeenCalledTimes(2);
      expect(statusText()).toBe('');
    } finally {
      release(Response.json(THREAD));
    }
    await waitFor(() => expect(present).toHaveBeenCalledTimes(1));
  });
});
```

### 4.2 `ui/src/components/chats/__tests__/NewChatModal.hydrate.test.tsx`

**T1-E1 (M2)**
SEARCH:
```tsx
  it('does not hydrate when createThread honest-degrades to null', async () => {
    vi.mocked(createThread).mockResolvedValue(null);
```
REPLACE:
```tsx
  it('does not hydrate when createThread answers a failure', async () => {
    vi.mocked(createThread).mockResolvedValue({ failure: 'no_answer', status: null });
```

## 5. Enumeration (for the reviewer)

- **Production callers of `createThread`** (Absence A1): `NewChatModal.tsx:70` and `ThreadSidebar.tsx:686`. Both change.
- **Mounts of `NewChatModal`:** `ChatsPanel.tsx:840`, `CompactApp.tsx:283`, `MobileShell.tsx:272`, `EmptyChatAddPeople.tsx:69`, `GroupChatHeader.tsx:358`. None passes or reads anything this change touches.
- **Readers of the changed files as text** (Absence A2): `ProfileChatTab.threadTranscript.test.tsx:31-32` and `callLive.bf1027.test.ts:14`, and the glob in `singleEntry.guard.ad1308.test.ts:9`. All three stay green.
- **Playwright specs that press Start:** `ad1308s3b-shells.spec.ts:455` and `:469`, `add-people.spec.ts:30`, `conversation-viewport.spec.ts:1136`, `:1374` and `:1693`. They find it by test id, which is unchanged.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:** each `old` is one line and occurs once in its file at stage `final`. The baseline passes first, and the file is restored after every row. Each row runs TP only. Record the base tree and each mutated file's sha256: this is the campaign of record.

**Files:** `nc` = `NewChatModal.tsx`; `ta` = `threadApi.ts`.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| R1 | nc | `` if (failure === 'refused') return `The vessel refused to create the group (${status}).`; `` (2 leading spaces) | (an empty line) | G-N1 (a refusal) |
| R2 | nc | `  if (failure === 'no_answer') return 'Creating the group got no answer from the vessel. The group may still have been created.';` | (an empty line) | G-N1 (no answer) |
| R3 | nc | `    setNote('');` | (an empty line) | G-P2 |
| R4 | nc | `    setCreating(true);` | (an empty line) | G-P1 |
| R5 | nc | `    setCreating(false);` | (an empty line) | G-N1 |
| R6 | nc | `    if ('failure' in thread) {` | `    if (false) {` | G-N1 |
| R7 | nc | `          pending={creating}` | (an empty line) | G-P1 |
| R8 | nc | `      <div inert={creating} style={{ position: 'relative', flex: 1, minHeight: 240 }}>` | `      <div style={{ position: 'relative', flex: 1, minHeight: 240 }}>` | G-P1 |
| R9 | nc | `        <div inert={creating} style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 10, flexShrink: 0, maxHeight: '30%', overflowY: 'auto' }}>` | `        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 10, flexShrink: 0, maxHeight: '30%', overflowY: 'auto' }}>` | G-P1 |
| R10 | nc | `          {creating ? 'Creating…' : 'Start chat'}` | `          {'Start chat'}` | G-P1 |
| R11 | ta | `    return { failure: 'no_answer', status: null };` | `    return { failure: 'unreadable', status: null };` | G-N1 (no answer) |
| R12 | ta | `  if (!res.ok) return { failure: 'refused', status: res.status };` | (an empty line) | G-N1 (a refusal) |
| R13 | ta | `    : { failure: 'unreadable', status: res.status };` | `    : data ?? { failure: 'unreadable', status: res.status };` | G-N1 (a body with no thread id) |

**No rows** for: imports and comments; `flexShrink`, `lineHeight` and the status element's style (layout, which §12's check reads); TS-E1 (it keeps the sidebar's existing silent return, and no case covers that return).

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB; never `ConsultedEvidence.test.tsx`, `IntentSurface.bf812.test.tsx` or `BridgeFaults.test.tsx`)

**Run A (8 files):**
- `src/components/chats/__tests__/NewChatModal.start.f105.test.tsx`
- `src/components/chats/__tests__/NewChatModal.test.tsx`
- `src/components/chats/__tests__/NewChatModal.hydrate.test.tsx`
- `src/components/chats/__tests__/NewChatModal.presenter.ad1308s3b.test.tsx`
- `src/store/__tests__/callLive.bf1027.test.ts`
- `src/__tests__/ThreadSidebar.newChat.test.tsx`
- `src/components/profile/__tests__/EmptyChatAddPeople.test.tsx`
- `src/components/profile/__tests__/GroupChatHeader.test.tsx`

**Run B (7 files):**
- `src/__tests__/CompactApp.shell.ad1308s3b.test.tsx`
- `src/__tests__/MobileShell.conversation.ad1308s3b.test.tsx`
- `src/components/chats/__tests__/ChatsPanel.test.tsx`
- `src/navigation/__tests__/navigationPaths.ad1308.test.tsx`
- `src/components/profile/__tests__/AgentProfilePanel.escape.ad1308s2.test.tsx`
- `src/components/profile/__tests__/innerLayers.focusReturn.ad1308s3a.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.threadTranscript.test.tsx`

The peak memory of these runs is not measured. If a run hits the cap, split it in two and report it.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's stage lists, then §3's | Apply stage `tests`, then stage `final`. Each SEARCH matches exactly once, ignoring leading whitespace. Each §6 `old` occurs once at stage `final`. Type-check the emitted files in a scratch tree. | the base tree; each stage's sha256 |
| M1 | Builder | TP | Run TP on the base. §4's table must hold: 6 red at the named assertions. Any departure is a hard stop. | each case's result and first failing assertion |
| M2 | Builder | TA-E1 to TA-E3, TS-E1, NC-E1 to NC-E9, T1-E1 | Run A, then Run B: all green. | the runs' counts; the five files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
- No `git stash`; stage by path. No `tsc` while a gate runs.
- If a mutated file or TP changes after the campaign, rerun the rows it affects.

## 8. What does not change

- The request's URL and `init`, and the server's route.
- The 1:1 path (one crew member selected).
- A Cancel during a creation: the creation goes on, and its room is added to Conversations without opening. If that creation fails, nothing is shown, because the modal is gone. A New Chat opened after the Cancel has its own pending state, so its Start can send a request while the cancelled creation still runs.
- New Chat opened from Add people in a crew room with no thread: it stays mounted when the profile agent changes to another crew member with no thread, as on the base. `NewChatModal`'s `live` flag turns false only when the modal itself unmounts, so a creation that succeeds after that change still presents its group (§9 row 3).
- The sidebar's New chat button: its behaviour is the base's (§9 row 1).
- A request the vessel never answers keeps Start pending until the browser gives up. Cancel still works.
- **At idle** (no creation, no failure) Start is now the shared `Button`, and the empty spacer beside it is an empty status element with the same `flex`. §12's layout check measures both.

## 9. Follow-ups

**Settled here:** #2034 F105 and its sibling.

**New rows to file on #2034** (after a duplicate search):
1. The sidebar's New chat button (Compact and Mobile) has the same two defects: no in-flight guard, and a failed creation returns silently (`ThreadSidebar.tsx:683-690`). The collapsed sidebar is 56 px wide, so where a text goes is a design choice.
2. **For the main lane, after an HXI step:** `POST /api/threads` (`threads.py:250`) declares no `Depends(require_crew_scope)`. Same class and order of work as F277: the HXI sends the token first, then the route is gated.
3. **Pre-existing; found by reading, not run.** New Chat opened from Add people in a crew room with no thread survives a change of the profile agent to another crew member with no thread, and a group creation that succeeds after the change presents the earlier room's group over the newly selected one. `AgentProfilePanel.tsx:875` mounts `ProfileChatTab` and `ProfileChatTab.tsx:2938` mounts `EmptyChatAddPeople`, both without a key; `EmptyChatAddPeople.tsx:27` holds the open flag and `:68-70` renders the modal from it. Smallest repair: `key={agentId}` on `EmptyChatAddPeople`, with a displacement case between two rooms with no thread. The existing displacement case (`innerLayers.focusReturn.ad1308s3a.test.tsx:509-535`) uses two rooms that have threads, whose header is keyed (`ProfileChatTab.tsx:2923`).

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1119 (#2034 F105), UI only. Contract: `prompts/bf-1119-new-chat-one-request-and-says-why.md`, section 2.
>
> **Verify these properties:**
> 1. `createThread` never rejects, takes its live mark before the request, fences the thread it returns, and returns the `failure` and `status` of §2 item 1 for each answer.
> 2. Both callers handle a failure before they use the thread.
> 3. For a group, a press of Start clears the text and marks the creation running before the request. Every answer ends the running state. A failure that arrives while the modal is mounted sets its text and changes nothing else.
> 4. While a creation runs, Start sends nothing on another press, and the chips and picker are `inert`. Cancel and Escape still work.
> 5. Each text is true for every answer that shows it.
> 6. The 1:1 path and a Cancel during a creation behave as on the base.
> 7. Each new case asserts its premise first, and every held request is released in a `finally`.
> 8. No file outside §0's list changes, apart from §11's tracking files.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`)

**Before step 3:** `grep -c -F "### BF-1119 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` (M1's results, the run counts, the campaign of record, §12's layout check, any departures).
2. **`PROGRESS.md`:** a new top entry with the host's local date. Heading: `**BF-1119 (<date>), #2034 F105 -- New Chat sends one create request at a time and says why it has no new thread to show.**` Bullets: cause (§1), change (§2; the Captain rebuilds `ui/dist`, no restart), tests, reach (validated in jsdom; live reach not measured), the contract path. The word `open` must not be in the heading's first 120 characters.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1119 -- New Chat sends one create request at a time and says why it has no new thread to show (`<date>`, #2034 F105)
   - **The rule.** While a group creation runs in a mounted New Chat, that modal's Start sends nothing more and its selection is locked. If the modal is still mounted when a failure arrives, it keeps its selection and shows which failure it was: a refusal with its HTTP status, no answer, or an answer that could not be read. Only a refusal says the vessel turned it down; the other two say the group may exist.
   - **Why.** Start had no in-flight guard, so a second press made a second group, and every failure was one silent `null`.
   - **Rejected.** A guard alone; native `disabled` while pending; a picker left usable while the request runs.
4. **`docs/development/roadmap.md`** and **`docs/research/reference-projects.md`:** no row.
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`; then `--check` exits 0.
6. **One documents commit,** staged by path, before the merge.
7. **#2034, after the merge:** tick F105, file §9's rows after a duplicate search, and comment with the pull request and the merge commit.

## 12. PR text rules and the live check

**Title (alone):** `HXI: New Chat sends one create request at a time and shows the vessel's refusal or missing answer instead of nothing`
**Title (one pull request with BF-1120):** `HXI: New Chat sends one create request at a time and shows why it failed, and the Work tab's create forms keep what was typed, per crew member, when the Captain leaves the tab or a create fails`

**Body:** UI only; the Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart. The review rounds and `Size findings: <n>`; the gate label, kind and worker count; the live check; the follow-ups. The last line is `Refs #2034`. No closing line. None of close, fix or resolve in the title.

**Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing. Run the same pattern over the title and the body.

**The live check (the Captain, optional; during a planned restart).**
- **Prerequisites:** `ui/dist` rebuilt; the page reloaded with Ctrl+Shift+R while the vessel runs; at least two crew members.
- **Actions:**
  1. Open Conversations, press New chat, and pick two crew members.
  2. Stop the vessel, leaving the page open.
  3. Press Start chat. **Expected:** "Creating the group got no answer from the vessel. The group may still have been created." and both crew members still picked.
- **Limit:** what the HXI shows after it loses its socket was not read here. If the picker is gone after step 2, nothing is attributed.
- **Not visible on demand:** a refusal, an unreadable answer, and "Creating…" (a healthy vessel answers too fast).

**Without the Captain:** a scratch Playwright spec (not in `ui/e2e`) on a dev `ui` server. Put two crew agents in the store through `import('/src/store/useStore.ts')`, and set `chatsOpen` to true.
1. Stub `POST /api/threads` to answer after 2 s. Press Start twice. Assert one request, and "Creating…" before the answer.
2. Stub it to answer 503. Assert the refusal text and both chips.

**Layout check (the orchestrator, Chromium, outside any gate window), at 390 px and 1280 px:** with two crew members picked and nothing running, Start's bounding box on the candidate equals the base's. With a failure text, Start keeps its size and the text wraps beside it. A departure goes to the Architect before the merge.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge.
2. The campaign of record shows every §6 row killed by its named case.
3. `git diff --name-only origin/main...HEAD` lists §0's files, this prompt and §11's tracking files (and BF-1120's, if they share the branch).
4. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1119 -- " DECISIONS.md` prints 1.
5. The broad gate is green with a receipt, and the §12 scan prints nothing.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- Internal: BF-1116 (a write shows no answer, a refusal with its status, or an unreadable body; `pending` on the shared `Button`). This change takes the same three outcomes. AD-1202 1b: why a pending button is not natively disabled. AD-1308 S3b: a Cancel during a creation.
- External: none searched (UI plumbing). `docs/research/reference-projects.md` not examined.
- Blind spots settled: a crew member added while the request runs (the picker is locked); a creation that may have succeeded without an answer (the text says so before the Captain presses Start again).

## 15. Verified Against Codebase (2026-12-23 at `d120cd426`; `ui/` and `src/` read at `refs/review/bf1118-c1`, whose diff against `d120cd426` for those paths is empty)

```
git ls-tree refs/review/bf1118-c1 <files>
  2c74208c352943cecb60bea9ef2d7e851c35273e ui/src/components/chats/NewChatModal.tsx
  1746a1113755370f80913cb6ca368c3ff508d1b5 ui/src/components/chats/__tests__/NewChatModal.hydrate.test.tsx
  d9ffd61949260b8c9c5fc92a1cb8d3411f8a294f ui/src/components/sidebar/ThreadSidebar.tsx
  25baa128235f62da9e0ffff5d04c1eb2c028082c ui/src/components/sidebar/threadApi.ts
  580243d04e9afc966b8cef378e44a3389b821c86 ui/src/components/ui/Button.tsx
  a059017751a407bac67787aca39ff0a4bdfce5c5 ui/src/utils/crewScopeFetch.ts
git diff --stat d120cd426 refs/review/bf1118-c1 -- ui src     (nothing printed)
git log -1 --format="%h %ad" --date=short refs/review/bf1118-c1 -- ui/src/components/chats/NewChatModal.tsx
  f2930e614 2026-12-05
NewChatModal.tsx, AddParticipantPopover.tsx, Button.tsx, crewScopeFetch.ts: whole files
threadApi.ts 1-60, 495-554; ThreadSidebar.tsx 15-64, 672-711, 920-1134
callLive.bf1027.test.ts 405-528 (the census regex accepts `AD791aChatThreadView | CreateThreadFailure`)
src/probos/routers/threads.py 38-42, 250-263
EmptyChatAddPeople.tsx: whole file; AgentProfilePanel.tsx 780-894; ProfileChatTab.tsx 453-469, 2885-2940; App.tsx 135
innerLayers.focusReturn.ad1308s3a.test.tsx 500-539; navigation/destinations.ts 56-80
grep -c -F " * principles stack." ui/src/components/sidebar/threadApi.ts                1
grep -c -F "if (!thread) return;" ui/src/components/sidebar/ThreadSidebar.tsx           1
```

### Absence Verified (2026-12-23)

```
A1 CLAIM: createThread has two production callers
   RUN:   Grep "NewChatModal|\bcreateThread\b" in ui/src, ui/e2e, tests, desktop, scripts (ts, tsx, py, js, mjs)
   FOUND: calls in NewChatModal.tsx:70 and ThreadSidebar.tsx:686; definition threadApi.ts:522; the desktop hits
          (chatWithAgent.ts:30, :60 and its test) are another client's own method; the rest are tests and comments
   HOLDS: yes
A2 CLAIM: the text readers of the changed files are the ones in section 5
   RUN:   Grep "import\.meta\.glob|(NewChatModal|ProfileWorkTab|useStore|threadApi|AddParticipantPopover)(\.tsx?)?\?raw" in ui
          (not node_modules, dist)
   FOUND: ProfileChatTab.threadTranscript.test.tsx:31, :32; singleEntry.guard.ad1308.test.ts:9; callLive.bf1027.test.ts:14
   RUN:   Grep "ThreadSidebar\.tsx\?raw" (with the mount patterns) in ui      FOUND: no such reader
   RUN:   Grep "ProfileWorkTab|ThreadSidebar|NewChatModal|threadApi|useStore\.ts" in tests, ui/e2e, desktop, scripts, config
   FOUND: useStore.ts only (tests/test_bf997_...:242, tests/test_wave_close_precheck.py:57, and Playwright specs)
   HOLDS: yes
A3 CLAIM: the new names do not exist yet
   RUN:   Grep "workTabForms|updateWorkTabForms|new-chat-status|work-task-note|work-template-note|CreateThreadFailure" in ui/src
   FOUND: no matches
   HOLDS: yes
A4 CLAIM: BF-1119 is free
   RUN:   git log --all --format=%s | grep -o -E "BF-(1119|11[2-9][0-9]|1[2-9][0-9][0-9])"          FOUND: nothing
   RUN:   git log --all --name-only --format= -- "prompts/bf-111*" "prompts/bf-112*" "prompts/bf-113*"  FOUND: up to bf-1118
   RUN:   Glob prompts/bf-11[1-9]*.md in speech-hxi-f117 and speech-hxi-f118                         FOUND: up to bf-1118
   RUN:   gh issue list --state all --limit 400 (titles with BF-11[1-9]x)                           FOUND: BF-1117
   RUN:   gh search issues "BF-1119"                                                                FOUND: no title with it
   RUN:   git branch --list -a "*bf-11*"                                                            FOUND: up to bf-1116
   RUN:   Grep "BF-11[0-9][0-9]" in docs/development/roadmap.md                                     FOUND: no matches
   HOLDS: yes (run again before the commit)
```
