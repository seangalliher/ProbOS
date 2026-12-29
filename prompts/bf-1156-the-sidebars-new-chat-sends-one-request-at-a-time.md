# BF-1156 -- the sidebar's New chat button sends one request at a time and says when it has no new chat to show

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28 -- revision 1, the repair of contract review round 1. Every row of section 12's page starts on a fresh page. N-2 and N-3 assert that the status row is a child of the sidebar, right after Crew's block. The pull request's text and the DECISIONS block say what holds only for a mounted sidebar and what the rail does not list. The list race is an amendment of F112 and not a new row. The length of the longest sentence, the shared trackers, the `?raw` guard and the focus of a pending button are stated as they are. No production block, case, run or mutation row changed. Revision 2, after the delta review (two P4: one text defect, one size finding): the amendment of F112 in section 9 names the conditions under which a mounted sidebar's list removes the new chat, and TA-1's helper `before()`, left with one caller, is inlined there. No production block, case title, run or mutation row changed.

**Status:** revision 2, after the delta review of revision 1 (two P4: one text defect, one size finding), both repaired: the F112 amendment of section 9 and one helper of TA-1. Revision 1 repaired all eight findings of contract review round 1 (three P3, five P4)
**Issue:** #2034 (F303). It stays open.
**Depends on:** nothing. BF-1153, BF-1154 and BF-1155 may merge before it; no source or test block touches a source or test file that they edit. `DECISIONS.md`, `PROGRESS.md` and the two ledger documents are shared with them: they are merged and the ledger is regenerated (M3).
**Tests:** 19 new runs in 1 new file. No existing test changes and none is retired.
**Tree of every anchor:** `c4fd2a73d5ce6235bbed2bed684c5efc070d60a9`, `HEAD:ui` = `55125cd55687b7fbce3356ff1a9f2822918bd9c0`. Line numbers are those of this tree; they move in the built files.

## 0. Scope

The New chat button of the thread sidebar (Compact and Mobile) sends one request at a time. When a press gives no chat, the sidebar says so and says why. UI only.

**Short names:** **TS** `ui/src/components/sidebar/ThreadSidebar.tsx`; **CN** `ui/src/components/sidebar/createThreadNote.ts` (new); **NC** `ui/src/components/chats/NewChatModal.tsx`; **TA** `ui/src/__tests__/ThreadSidebar.newChat.bf1156.test.tsx` (new); **TM** `ui/src/components/chats/__tests__/NewChatModal.start.f105.test.tsx`; **API** `ui/src/components/sidebar/threadApi.ts`; **BT** `ui/src/components/ui/Button.tsx`; **CA** `ui/src/CompactApp.tsx`; **MB** `ui/src/MobileShell.tsx`; **ST** `ui/src/store/useStore.ts`; **RT** `src/probos/routers/threads.py`.

| Part | Blocks | Runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|---|
| one part | CN-1, TS-1 to TS-10, NC-1 to NC-3, TA-1 | 19 | 18 fail, 1 passes | 1 to 17 | 609 files, 7,517 passed |

**Exit rule.** The change lands whole or not at all. A guard without the text leaves the silence; a text without the guard leaves the second request.

The suite figure adds to 608 files and 7,498 passed on this tree. On a base that holds BF-1153, BF-1154 and BF-1155 (613 files and 7,560 by their own figures) it is 614 files and 7,579. The orchestrator measures the base first.

## 1. Problem

| Premise | Evidence |
|---|---|
| Each press sends its own `POST /api/threads`. Nothing marks a running creation | TS:683-696, 974, 1067 |
| A failed creation returns without a word | TS:690 |
| The page already knows why: refused with its status, no answer, or an answer it could not read | API:525-548 |
| The sidebar has two New chat buttons, one for each layout: the 56 px rail and the 240 px header | TS:968-985, 1061-1086 |
| A shell narrower than 600 px starts on the rail, and its 240 px sidebar is a drawer over the conversation | TS:512-551, 1038 |
| The tray window is 480 px wide, so there the rail is the first layout | `desktop/src/main/index.ts:81` |
| Compact and Mobile mount the sidebar, and one page mounts one of them | CA:234; MB:247; `ui/src/main.tsx:34-40` |
| The request creates a one-to-one chat with Yeo, not a group | TS:686-689 |
| **On Mobile an answer that comes after the Captain went to the mesh takes him back to the chat** | the mesh unmounts the sidebar (MB:244-279); TS:691-695 runs on; `onThreadSelected` calls `setView('chat')` (MB:166-169, 249-252) |
| **An answer that comes after the Captain picked another thread replaces that thread** | TS:691-695 |

**Reach.** Ordinary: any press of New chat that fails, is pressed twice, or is answered after the Captain moved on.

**The silent branch at TS:685.** `handleNewChat` also returns when the store holds no agent with the callsign `Yeo`. A press cannot reach it. The button is disabled in that state, both read the same `agents` map, and the store's change is drawn before the next press. Production code writes `agents` in five places (section 15). Only the snapshot gives an agent its callsign, so only a new snapshot can take Yeo away, and it disables the button again. The branch stays, as the type needs it. N-9 shows the disabled button.

## 2. Solution

### Rules

1. **One at a time.** While a creation runs, New chat is `pending`: it reads `aria-busy`, is dimmed, has the title "Creating the new chat…" and sends nothing on a press. Being pending does not take its focus. The native `disabled` for a store without Yeo still applies, also during a creation, and a focused button then drops its focus. Both layouts show the same state, so collapsing the sidebar or closing the drawer does not free the button.
2. **A failure is said in words.** The sentence stands in the header layout and in the drawer, in a row under the header and above the search:

   | `failure` | Sentence |
   |---|---|
   | `refused` | `The vessel refused to create the chat (<status>).` |
   | `no_answer` | `Creating the chat got no answer from the vessel. The chat may still have been created.` |
   | `unreadable` | `The vessel's answer about the new chat could not be read. The chat may have been created.` |

3. **On the rail** the row under the buttons reads "No new chat opened. Why?". It is a button. It expands the sidebar, where rule 2's sentence stands, and its title holds that sentence for a mouse.
4. Both rows are the same `role="status"` element. It is empty and has no height when there is nothing to say.
5. **The text goes** with the next press of New chat and with a pick of a thread in this sidebar.
6. **A late answer.** If the Captain picked a thread in this sidebar since the press, or the sidebar was unmounted, the new chat joins the list and changes nothing else: no selection, no thread for Yeo, no change of view. A failure still shows its text while the sidebar is mounted.
7. In every other case a success does what it does today: the chat is selected, it becomes Yeo's thread, the drawer closes and the shell is told once.

### Why the rail has a short line

The rail's content is 43 px wide: 56 px, less 12 px of padding and a 1 px border, with `box-sizing: border-box` on everything (`ui/index.html:16`). At 10 px a monospace character takes up to 6 px, so about 7 fit on a line. The longest sentence has 89 characters. At 7 on a line it would take 17 lines, with two of its words broken. The short line needs four, and each word fits.

### What stands where

| Fact | Owner |
|---|---|
| the outcome of the request | API `createThread`, unchanged |
| the sentences, for a group and for a chat | CN |
| that a creation runs, the text, and whether the answer still opens the chat | TS, in the component that draws both layouts |
| what a pending button does | BT |

### Limits

- The state belongs to one mounted sidebar. On Mobile, CHAT to MESH and back mounts a new one. Its New chat is free while the first creation still runs, and a failure of the first one is not shown. BF-1119's modal does the same after a Cancel.
- A request that the vessel never answers keeps that sidebar's New chat busy until the browser gives up or the page is reloaded. The threads and Crew still work. On the base a second press was possible.
- If a snapshot takes Yeo out of the store while a creation runs, New chat is natively disabled as well, as at idle (`disabled={!yeoLoaded}` on both buttons), and a focused button drops its focus.
- On the rail, that the chat may exist is said one press away, or in the button's title.
- "Refused" stands for every answer that is not 2xx, as in the modal.
- A late chat that joins the list does not show on the rail, which lists only pinned threads (TS:1000).
- A conversation that is presented through Crew or a crew link while a creation runs is still replaced by the new chat, as today (section 9).
- At idle the rail's New chat becomes 28 x 28 px. Its height today comes from the font and was not measured. The header's New chat grows from about 22 to 24 px, the height that Crew beside it already has. Section 12 measures both.

### Rejected

- **A ref for the guard.** The press sets the state, and React draws it before the browser delivers the next press. The modal has no ref either.
- **Native `disabled` while a creation runs.** A focused button that becomes disabled drops its focus.
- **"Creating…" as the header button's label.** It would push the title THREADS into an ellipsis in a 240 px header.
- **The whole sentence in the rail.** See above.
- **A box over the conversation beside the rail.** It would cover the chat and need its own way to be dismissed.
- **Expanding the sidebar on a failure.** It would cover the composer of a narrow shell while the Captain types, and change his saved preference on a wide one.
- **A strip in the shells.** Two more files and a new prop, one of them in BF-1153's hands.
- **The modal's words as they are.** The sidebar creates no group.
- **The words in API.** Tests replace that module whole, and the failure case of `NewChatModal.hydrate.test.tsx` would then find no such function.
- **The words exported from NC.** The sidebar would import a modal that itself imports from the sidebar's folder.
- **A time limit on the request.** It changes `createThread`, which the modal shares.

## 3. The change

Blocks are applied in order. Each SEARCH occurs once at the time it is applied.

**CN-1.** New file `ui/src/components/sidebar/createThreadNote.ts`:

```ts
/* BF-1119, BF-1156 (#2034): the Captain's words for a creation that gave no thread. Only a refusal says the vessel turned
 * it down; after the other two the thread may exist. The New Chat modal creates a group, the sidebar's New chat a chat
 * with Yeo. */
import type { CreateThreadFailure } from './threadApi';

export function createThreadNote({ failure, status }: CreateThreadFailure, what: 'group' | 'chat'): string {
  if (failure === 'refused') return `The vessel refused to create the ${what} (${status}).`;
  if (failure === 'no_answer') return `Creating the ${what} got no answer from the vessel. The ${what} may still have been created.`;
  return `The vessel's answer about the new ${what} could not be read. The ${what} may have been created.`;
}
```

**TS-1.** `ui/src/components/sidebar/ThreadSidebar.tsx`, the import:

```
<<<<<<< SEARCH
  searchThreads,
} from './threadApi';
=======
  searchThreads,
} from './threadApi';
import { createThreadNote } from './createThreadNote';
>>>>>>> REPLACE
```

**TS-2.** The state:

```
<<<<<<< SEARCH
  const [searchQuery, setSearchQuery] = useState<string>('');
=======
  // BF-1156: a creation from New chat is running; why the last one gave no chat ('' when there is nothing to say); and
  // whether the running one opens its chat when the answer comes. A pick of a thread here ends that, and so does an unmount.
  const [creatingChat, setCreatingChat] = useState(false);
  const [newChatNote, setNewChatNote] = useState('');
  const openWhenCreated = useRef(false);
  useEffect(() => () => { openWhenCreated.current = false; }, []);
  const [searchQuery, setSearchQuery] = useState<string>('');
>>>>>>> REPLACE
```

**TS-3.** A pick of a thread:

```
<<<<<<< SEARCH
    (id: string) => {
      setActiveThread(id);
      setNarrowOpen(false);
=======
    (id: string) => {
      openWhenCreated.current = false; // a chat that is still being created only joins the list
      setNewChatNote(''); // the Captain moved on
      setActiveThread(id);
      setNarrowOpen(false);
>>>>>>> REPLACE
```

**TS-4.** The start of a creation:

```
<<<<<<< SEARCH
    const yeo = findYeoFromStore();
    if (!yeo) return;
    const thread = await createThread({
=======
    const yeo = findYeoFromStore();
    if (!yeo) return; // New chat is disabled while the store holds no Yeo
    setNewChatNote(''); // a new try
    setCreatingChat(true);
    openWhenCreated.current = true;
    const thread = await createThread({
>>>>>>> REPLACE
```

**TS-5.** The answer:

```
<<<<<<< SEARCH
    if ('failure' in thread) return;
    setChatThread(thread);
    setActiveThread(thread.id);
=======
    setCreatingChat(false);
    if ('failure' in thread) {
      setNewChatNote(createThreadNote(thread, 'chat'));
      return;
    }
    setChatThread(thread);
    // BF-1156: the Captain picked a thread meanwhile, or this sidebar is gone. The chat is in the list; it does not take
    // the screen.
    if (!openWhenCreated.current) return;
    setActiveThread(thread.id);
>>>>>>> REPLACE
```

**TS-6.** What both buttons show:

```
<<<<<<< SEARCH
  const ctxThread = contextMenu ? chatThreads.get(contextMenu.threadId) : undefined;
=======
  // BF-1156: both layouts' New chat buttons.
  const newChatReady = yeoLoaded && !creatingChat;
  const newChatTitle = creatingChat ? 'Creating the new chat…' : yeoLoaded ? 'New chat' : 'Loading agents…';

  const ctxThread = contextMenu ? chatThreads.get(contextMenu.threadId) : undefined;
>>>>>>> REPLACE
```

**TS-7.** The rail's button:

```
<<<<<<< SEARCH
          <button
            type="button"
            data-testid="sidebar-new-chat"
            aria-label="New chat"
            disabled={!yeoLoaded}
            title={yeoLoaded ? 'New chat' : 'Loading agents…'}
            onClick={() => void handleNewChat()}
            style={{
              background: 'transparent',
              border: `1px solid ${BORDER}`,
              padding: 6,
              borderRadius: 4,
              cursor: yeoLoaded ? 'pointer' : 'not-allowed',
              opacity: yeoLoaded ? 1 : 0.4,
            }}
          >
            <GlyphPlus color={AMBER} />
          </button>
=======
          <IconButton
            data-testid="sidebar-new-chat"
            pending={creatingChat} label="New chat"
            disabled={!yeoLoaded}
            title={newChatTitle}
            onClick={() => void handleNewChat()}
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              border: `1px solid ${BORDER}`,
              padding: 6,
              borderRadius: 4,
              cursor: yeoLoaded ? 'pointer' : 'not-allowed',
              opacity: newChatReady ? 1 : 0.4,
            }}
          >
            <GlyphPlus color={AMBER} />
          </IconButton>
>>>>>>> REPLACE
```

**TS-8.** The rail's line:

```
<<<<<<< SEARCH
        <div style={{ flex: '1 1 auto', overflowY: 'auto', padding: 4 }}>
=======
        {/* BF-1156: 43 px cannot hold the reason, so this line opens the sidebar, where the reason stands. */}
        <div role="status" data-testid="sidebar-new-chat-status" style={{ flex: '0 0 auto' }}>
          {newChatNote && (
            <Button
              data-testid="sidebar-new-chat-why"
              onClick={toggleCollapsed} title={newChatNote}
              style={{ width: '100%', padding: 6, color: AMBER, fontSize: 10, lineHeight: 1.3, textAlign: 'center' }}
            >
              No new chat opened. Why?
            </Button>
          )}
        </div>
        <div style={{ flex: '1 1 auto', overflowY: 'auto', padding: 4 }}>
>>>>>>> REPLACE
```

**TS-9.** The header's button:

```
<<<<<<< SEARCH
        <button
          type="button"
          data-testid="sidebar-new-chat"
          aria-label="New chat"
          disabled={!yeoLoaded}
          title={yeoLoaded ? 'New chat' : 'Loading agents…'}
          onClick={() => void handleNewChat()}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 4,
            background: 'transparent',
            border: `1px solid ${BORDER}`,
            color: AMBER,
            fontFamily: 'inherit',
            fontSize: 10,
            letterSpacing: 1.2,
            padding: '3px 8px',
            borderRadius: 3,
            cursor: yeoLoaded ? 'pointer' : 'not-allowed',
            opacity: yeoLoaded ? 1 : 0.4,
          }}
        >
          <GlyphPlus color={AMBER} />
          <span>NEW</span>
        </button>
=======
        <Button
          data-testid="sidebar-new-chat"
          pending={creatingChat} aria-label="New chat"
          disabled={!yeoLoaded}
          title={newChatTitle}
          onClick={() => void handleNewChat()}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 4,
            border: `1px solid ${BORDER}`,
            color: AMBER,
            fontSize: 10,
            letterSpacing: 1.2,
            padding: '3px 8px',
            borderRadius: 3,
            cursor: yeoLoaded ? 'pointer' : 'not-allowed',
            opacity: newChatReady ? 1 : 0.4,
          }}
        >
          <GlyphPlus color={AMBER} />
          <span>NEW</span>
        </Button>
>>>>>>> REPLACE
```

**TS-10.** The header layout's line:

```
<<<<<<< SEARCH
      {/* Search */}
=======
      {/* BF-1156: why the last New chat gave no chat. Without height when there is nothing to say. */}
      <div role="status" data-testid="sidebar-new-chat-status" style={{ flex: '0 0 auto', padding: newChatNote ? '6px 10px' : 0, fontSize: 11, color: AMBER, overflowWrap: 'anywhere' }}>
        {newChatNote}
      </div>

      {/* Search */}
>>>>>>> REPLACE
```

**NC-1.** `ui/src/components/chats/NewChatModal.tsx`, the import:

```
<<<<<<< SEARCH
import { createThread, type CreateThreadFailure } from '../sidebar/threadApi';
=======
import { createThread } from '../sidebar/threadApi';
import { createThreadNote } from '../sidebar/createThreadNote';
>>>>>>> REPLACE
```

**NC-2.** The modal's own function goes:

```
<<<<<<< SEARCH
/** BF-1119: the Captain's words for a creation that gave no thread. Only a refusal says the vessel turned it down. */
function createGroupNote({ failure, status }: CreateThreadFailure): string {
  if (failure === 'refused') return `The vessel refused to create the group (${status}).`;
  if (failure === 'no_answer') return 'Creating the group got no answer from the vessel. The group may still have been created.';
  return "The vessel's answer about the new group could not be read. The group may have been created.";
}

export function NewChatModal({ onClose, seedParticipantId }: { onClose: () => void; seedParticipantId?: string }): ReactElement {
=======
export function NewChatModal({ onClose, seedParticipantId }: { onClose: () => void; seedParticipantId?: string }): ReactElement {
>>>>>>> REPLACE
```

**NC-3.** Its one call:

```
<<<<<<< SEARCH
      setNote(createGroupNote(thread));
=======
      setNote(createThreadNote(thread, 'group'));
>>>>>>> REPLACE
```

The modal's three texts stay the same to the character. TM pins them.

## 4. Tests

One new file. The sidebar, API, CN and the store are real, and so is the mobile shell in N-8. The shell's chat, socket and settings are replaced, as in `MobileShell.conversation.ad1308s3b.test.tsx`. `fetch` answers the planned creations and the two lists that a sidebar reads when it mounts. Any other request fails the case.

| Case | What it asserts | On the base |
|---|---|---|
| N-1 (3) rail, header, drawer | a held creation: one request with Yeo; the button is busy, enabled and dimmed; a second press sends nothing; the answer opens the chat once and frees the button; the drawer closes | fails: not busy |
| N-2 (4) header | a refusal, no answer, not JSON, no id: the sentence, its role, its place as a child of the sidebar, right after Crew's block and before the search; nothing is selected; the button is free | fails: no status element |
| N-3 (4) rail | the same four: the short line, in a child of the sidebar right after Crew's block, with the sentence as its title; a press on it expands the sidebar, shows the sentence, puts the focus on the toggle and sends nothing | fails: no status element |
| N-4 (2) rail, header | the next press clears the text while its request is held; the answer is left to the teardown | fails: no status element |
| N-5 | a pick during the creation, then a refusal: the sentence shows; the next pick clears it | fails: no status element |
| N-6 (2) header, drawer | the sidebar is collapsed during the creation: the rail's button is busy and sends nothing; the failure shows on the rail and, expanded, in words | fails: not busy |
| N-7 | a pick during the creation, then a good answer: the pick stays selected, the new chat is in the list, Yeo gets no thread, the button is free | fails: the new chat is opened too |
| N-8 | on Mobile the answer comes while the mesh shows: the mesh stays, nothing is selected; back in the chat the list has the new chat | fails: the chat is back or the thread is selected |
| N-9 | Yeo leaves the store: the button is disabled and a press sends nothing | passes |

19 runs. N-1 to N-8 are 18 runs and fail on the base. N-9 passes there and guards section 1's last paragraph.

**Held answers.** Each is `planned` until the page asks for it, then `held`, then `answered`. The teardown unmounts first. Then it settles every one with a refusal, also after a failed assertion, and asserts that none is `held`. N-4 leaves its second answer to the teardown.

**TA-1.** New file `ui/src/__tests__/ThreadSidebar.newChat.bf1156.test.tsx`:

```tsx
/** BF-1156 (#2034 F303): the sidebar's New chat sends one request at a time and says when it gave no chat. The sidebar, its
 * requests and the store are real, and so is the mobile shell of N-8, but for its chat, its socket and its settings. `fetch`
 * answers the planned creations and the lists that a sidebar reads when it mounts; any other request fails the case. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';

vi.mock('../hooks/useWebSocket', () => ({ useWebSocket: () => {} }));
vi.mock('../store/useSettingsStore', () => ({
  useSettingsStore: Object.assign(
    (sel: (state: unknown) => unknown) => sel({ snapshot: null, loadSnapshot: async () => {} }),
    { getState: () => ({ snapshot: null, loadSnapshot: async () => {} }) },
  ),
}));
vi.mock('../components/profile/ProfileChatTab', () => ({ ProfileChatTab: () => null }));

import MobileShell from '../MobileShell';
import { ThreadSidebar } from '../components/sidebar/ThreadSidebar';
import type { Agent } from '../store/types';
import { useStore, type AD791aChatThreadView } from '../store/useStore';

type Layout = 'rail' | 'header' | 'drawer';
type Reply = () => Response | Promise<Response>;

/** An answer that waits until `settle` is called. */
interface HeldReply {
  state: 'planned' | 'held' | 'answered';
  reply: Reply;
  settle: (response: Response) => void;
}

const LISTS: Record<string, unknown> = {
  'GET /api/threads?include_archived=false&limit=100': { threads: [] },
  'GET /api/projects?include_archived=false&limit=100': { projects: [] },
};
const WHY = 'No new chat opened. Why?';
const REFUSED = 'The vessel refused to create the chat (503).';
const UNREADABLE = "The vessel's answer about the new chat could not be read. The chat may have been created.";
const YEO: Agent = {
  id: 'yeo', agentType: 'crew', callsign: 'Yeo', displayName: '', pool: 'bridge', state: 'active',
  confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0],
};

const thread = (id: string, title: string): AD791aChatThreadView => ({
  id, title, participants: ['yeo'], created_at: 1, last_active_at: 1, pinned: false, archived: false,
});
const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), {
  status, headers: { 'Content-Type': 'application/json' },
});
const refusal = (): Response => json({ detail: 'Chat thread store not available' }, 503);

const FAILURES: Array<{ name: string; reply: Reply; text: string }> = [
  { name: 'a refusal', reply: refusal, text: REFUSED },
  {
    name: 'no answer', reply: () => Promise.reject(new TypeError('Failed to fetch')),
    text: 'Creating the chat got no answer from the vessel. The chat may still have been created.',
  },
  { name: 'not JSON', reply: () => new Response('<html></html>', { status: 200 }), text: UNREADABLE },
  { name: 'no id', reply: () => json({}), text: UNREADABLE },
];

/** The answers to the creations, in order. */
let replies: Reply[] = [];
let heldReplies: HeldReply[] = [];
/** What the creations asked for. */
let created: unknown[] = [];
/** The threads the shell was told to show. */
let opened: string[] = [];
let unexpected: string[] = [];

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key in LISTS) return json(LISTS[key]);
  if (key === 'POST /api/threads') {
    created.push(JSON.parse(String(init?.body)));
    const reply = replies.shift();
    if (reply) return reply();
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

const sidebar = (): HTMLElement => screen.getByTestId('thread-sidebar');
const newChat = (): HTMLElement => screen.getByTestId('sidebar-new-chat');
const press = (): void => { fireEvent.click(newChat()); };
const status = (): HTMLElement => screen.getByTestId('sidebar-new-chat-status');
const toggle = (name: 'Expand sidebar' | 'Collapse sidebar'): HTMLElement => screen.getByRole('button', { name });
/** The status row stands in the sidebar itself, right after the block that holds Crew, and not inside that block. */
const underCrew = (): void => {
  expect(status().parentElement).toBe(sidebar());
  expect(status().previousElementSibling).toBe(screen.getByTestId('sidebar-crew').parentElement);
};
const says = (text: string): Promise<void> => waitFor(() => expect(status().textContent).toBe(text));
const free = (): Promise<void> => waitFor(() => expect(newChat()).not.toHaveAttribute('aria-busy'));
const inTheStore = (id: string): Promise<void> => (
  waitFor(() => expect(useStore.getState().chatThreads.has(id)).toBe(true))
);

/** The sidebar alone, in one of its layouts. A parent under 600 px makes the wide one a drawer. */
function mount(layout: Layout): void {
  if (layout === 'drawer') vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(390);
  render(
    <ThreadSidebar
      initialCollapsed={layout === 'rail'}
      onThreadSelected={(id) => { opened.push(id); }}
      onCrew={() => {}}
      activeThreadId={null}
    />,
  );
  if (layout === 'drawer') fireEvent.click(toggle('Expand sidebar'));
  expect(sidebar()).toHaveAttribute('data-collapsed', String(layout === 'rail'));
  if (layout !== 'rail') expect(sidebar()).toHaveAttribute('data-overlay', String(layout === 'drawer'));
}

beforeEach(() => {
  replies = [];
  heldReplies = [];
  created = [];
  opened = [];
  unexpected = [];
  localStorage.clear();
  useStore.setState(useStore.getInitialState(), true);
  useStore.setState({ agents: new Map([['yeo', YEO]]) });
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(async () => {
  cleanup();
  // Also after a failed assertion: no held answer stays open.
  for (const held of heldReplies) held.settle(refusal());
  await new Promise<void>((resolve) => { setTimeout(resolve, 0); });
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
  localStorage.clear();
  expect(unexpected).toEqual([]);
  expect(heldReplies.map((held) => held.state)).not.toContain('held');
});

describe('BF-1156: one creation at a time', () => {
  it.each<Layout>(['rail', 'header', 'drawer'])('N-1 [%s] a second press sends nothing, and the answer opens the chat once', async (layout) => {
    const held = hold();
    replies = [held.reply];
    mount(layout);
    expect(newChat()).toBeEnabled();

    press();
    expect(created).toEqual([{ title: 'Yeo', participants: ['yeo'] }]);
    expect(newChat()).toHaveAttribute('aria-busy', 'true');
    expect(newChat()).toBeEnabled();
    expect(newChat()).toHaveAttribute('title', 'Creating the new chat…');
    expect(newChat().style.opacity).toBe('0.4');
    expect(status().textContent).toBe('');

    press();
    expect(created).toHaveLength(1);
    expect(held.state).toBe('held');

    held.settle(json(thread('new-1', 'Yeo')));
    await inTheStore('new-1');
    await free();
    expect(opened).toEqual(['new-1']);
    expect(useStore.getState().activeThreadId).toBe('new-1');
    expect(useStore.getState().threadIdByAgent.get('yeo')).toBe('new-1');
    expect(newChat()).toHaveAttribute('title', 'New chat');
    expect(newChat().style.opacity).toBe('1');
    expect(status().textContent).toBe('');
    expect(sidebar()).toHaveAttribute('data-collapsed', String(layout !== 'header'));
    expect(created).toHaveLength(1);
  });

  it.each<Layout>(['header', 'drawer'])('N-6 [%s] a sidebar that is collapsed meanwhile stays busy and shows the failure', async (layout) => {
    const held = hold();
    replies = [held.reply];
    mount(layout);
    press();
    fireEvent.click(toggle('Collapse sidebar'));
    expect(sidebar()).toHaveAttribute('data-collapsed', 'true');
    expect(newChat()).toHaveAttribute('aria-busy', 'true');
    press();
    expect(created).toHaveLength(1);

    held.settle(refusal());
    await says(WHY);
    expect(newChat()).not.toHaveAttribute('aria-busy');
    fireEvent.click(screen.getByTestId('sidebar-new-chat-why'));
    expect(sidebar()).toHaveAttribute('data-collapsed', 'false');
    expect(status().textContent).toBe(REFUSED);
  });

  it('N-9 New chat is disabled when Yeo leaves the store', () => {
    mount('header');
    expect(newChat()).toBeEnabled();
    act(() => useStore.setState({ agents: new Map() }));
    expect(newChat()).toBeDisabled();
    press();
    expect(created).toEqual([]);
  });
});

describe('BF-1156: a creation that gives no chat', () => {
  it.each(FAILURES)('N-2 [$name] the header layout says why', async ({ reply, text }) => {
    replies = [reply];
    mount('header');
    press();
    expect(created).toHaveLength(1);

    await says(text);
    expect(status()).toHaveAttribute('role', 'status');
    underCrew();
    expect(status().compareDocumentPosition(screen.getByTestId('sidebar-search-input')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(newChat()).not.toHaveAttribute('aria-busy');
    expect(newChat()).toBeEnabled();
    expect(opened).toEqual([]);
    expect(useStore.getState().activeThreadId).toBeNull();
    expect(useStore.getState().chatThreads.size).toBe(0);
  });

  it.each(FAILURES)('N-3 [$name] the rail says so, and its line leads to the reason', async ({ reply, text }) => {
    replies = [reply];
    mount('rail');
    press();
    await says(WHY);
    expect(status()).toHaveAttribute('role', 'status');
    underCrew();
    const why = screen.getByTestId('sidebar-new-chat-why');
    expect(why).toHaveAttribute('title', text);
    expect(opened).toEqual([]);

    fireEvent.click(why);
    expect(sidebar()).toHaveAttribute('data-collapsed', 'false');
    expect(status().textContent).toBe(text);
    expect(toggle('Collapse sidebar')).toHaveFocus();
    expect(created).toHaveLength(1);
  });

  it.each([
    { layout: 'rail', text: WHY },
    { layout: 'header', text: REFUSED },
  ] as const)('N-4 [$layout] the next press clears the text', async ({ layout, text }) => {
    const second = hold();
    replies = [refusal, second.reply];
    mount(layout);
    press();
    await says(text);

    press();
    expect(created).toHaveLength(2);
    expect(second.state).toBe('held');
    expect(status().textContent).toBe('');
  });

  it('N-5 a failure after a pick is still said, and the next pick clears it', async () => {
    const held = hold();
    replies = [held.reply];
    useStore.setState({ chatThreads: new Map([['old-1', thread('old-1', 'Old chat')]]) });
    mount('header');
    press();
    fireEvent.click(screen.getByTestId('thread-row-old-1'));
    held.settle(refusal());
    await says(REFUSED);

    fireEvent.click(screen.getByTestId('thread-row-old-1'));
    expect(status().textContent).toBe('');
    expect(opened).toEqual(['old-1', 'old-1']);
  });
});

describe('BF-1156: an answer that comes after the Captain moved on', () => {
  it('N-7 a thread picked meanwhile stays, and the new chat is in the list', async () => {
    const held = hold();
    replies = [held.reply];
    useStore.setState({ chatThreads: new Map([['old-1', thread('old-1', 'Old chat')]]) });
    mount('header');
    press();
    fireEvent.click(screen.getByTestId('thread-row-old-1'));
    expect(opened).toEqual(['old-1']);

    held.settle(json(thread('new-1', 'Yeo')));
    await inTheStore('new-1');
    expect(opened).toEqual(['old-1']);
    expect(useStore.getState().activeThreadId).toBe('old-1');
    expect(useStore.getState().threadIdByAgent.size).toBe(0);
    await free();
    expect(screen.getByTestId('thread-row-new-1')).toBeInTheDocument();
    expect(status().textContent).toBe('');
  });

  it('N-8 on a phone the mesh stays, and the new chat is in the list', async () => {
    const held = hold();
    replies = [held.reply];
    render(<MobileShell />);
    press();
    expect(held.state).toBe('held');
    fireEvent.click(screen.getByTestId('mobile-toggle-mesh'));
    expect(screen.queryByTestId('thread-sidebar')).toBeNull();

    held.settle(json(thread('new-1', 'Yeo')));
    await inTheStore('new-1');
    expect(screen.getByTestId('mobile-mesh')).toBeInTheDocument();
    expect(useStore.getState().activeThreadId).toBeNull();
    expect(useStore.getState().threadIdByAgent.size).toBe(0);

    fireEvent.click(screen.getByTestId('mobile-toggle-chat'));
    expect(screen.getByTestId('thread-row-new-1')).toBeInTheDocument();
    expect(screen.getByTestId('mobile-conversation')).toHaveAttribute('data-thread-id', '');
    expect(newChat()).not.toHaveAttribute('aria-busy');
  });
});
```

## 5. Enumeration

**Production callers of `createThread`:** NC:84 and TS:686. **Readers of `createGroupNote`:** NC:87 only; no test names it.
**Mounts of `ThreadSidebar` in production:** CA:234 and MB:247. Neither passes or reads anything that this change touches.
**`?raw` guards:** no test pins a line of TS. The glob of `singleEntry.guard.ad1308.test.ts` reads every production source, TS included, for three names that this change does not use. `ProfileChatTab.threadTranscript.test.tsx:541` scans NC and API for emoji. Neither names a line that changes.
**`role="status"` queries:** no unit suite and no e2e spec that shows a sidebar asks for one bare `status` role. The queries in `CompactApp.hearing` (by name; it replaces the sidebar) and `liveToolProgress.shells` (inside its own band) are not affected.

**Unit suites that mount the sidebar:**

| Suites | What they do with New chat | Edit |
|---|---|---|
| `ThreadSidebar.newChat` | presses it once with a good answer; reads `disabled` without Yeo | none |
| `ThreadSidebar.collapse`, `.crew.ad1308s3b`, `.render` | find it by its test id | none |
| `ThreadSidebar.activeRow`, `.contextMenu`, `.delete-project-modal`, `.hydrate`, `.move-thread-to-project`, `.new-project`, `.projects-section`, `.search`; `callLive.bf1027` | do not touch it | none |
| `CompactApp.shell.ad1308s3b`, `CompactApp.sidebar-integration`, `MobileShell.conversation.ad1308s3b`, `MobileShell.test`, `shellJourney.ad1308s3b`, `liveToolProgress.shells`, `conversationShell.roomLinks.ad1308s3d` | mount a shell and do not press it; creations there go through the modal | none |

**E2e census** (`sidebar-new-chat` and `/api/threads` over `ui/e2e`; no handler for `/api/chat` answers a creation). CI does not run Playwright.

| Spec | What it does | Edit |
|---|---|---|
| `conversation-viewport.spec.ts:1158` | presses the button once in Compact. Its handler answers the exact body `{title: 'Yeo', participants: ['yeo']}` once with a thread (`:806-814`), and the case then expects the thread selected and the composer focused | none |
| `ad1308s3b-shells.spec.ts:398-431` | reads the box of New chat: it has a size and does not overlap Crew, and Crew lies inside the sidebar | none |
| the other specs that name `/api/threads` | do not press this button | none |

## 6. Mutation table

17 rows. Each `old` is one line or a part of one. It occurs once in its file on the final tree, also without its leading and trailing spaces. "(none)" removes it. A case named without a bracket means every run of that case. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | TS | `setCreatingChat(true);` | (none) | N-1, N-6 |
| 2 | TS | `setCreatingChat(false);` | (none) | N-1, N-2, N-7 |
| 3 | TS | `pending={creatingChat} label="New chat"` | `label="New chat"` | N-1 [rail], N-6 |
| 4 | TS | `pending={creatingChat} aria-label="New chat"` | `aria-label="New chat"` | N-1 [header], N-1 [drawer] |
| 5 | TS | `setNewChatNote(''); // a new try` | (none) | N-4 |
| 6 | TS | `setNewChatNote(''); // the Captain moved on` | (none) | N-5 |
| 7 | TS | `openWhenCreated.current = false; // a chat that is still being created only joins the list` | (none) | N-7 |
| 8 | TS | `useEffect(() => () => { openWhenCreated.current = false; }, []);` | (none) | N-8 |
| 9 | TS | `if (!openWhenCreated.current) return;` | (none) | N-7, N-8 |
| 10 | TS | `setNewChatNote(createThreadNote(thread, 'chat'));` | `setNewChatNote(createThreadNote(thread, 'group'));` | N-2, N-3 |
| 11 | CN | `if (failure === 'refused') return` | `if (failure === 'unreadable') return` | N-2 [a refusal], N-3 [a refusal] |
| 12 | CN | `if (failure === 'no_answer') return` | `if (failure === 'unreadable') return` | N-2 [no answer], N-3 [no answer] |
| 13 | NC | `setNote(createThreadNote(thread, 'group'));` | `setNote(createThreadNote(thread, 'chat'));` | TM G-N1, G-P2 |
| 14 | TS | `onClick={toggleCollapsed} title={newChatNote}` | `onClick={toggleCollapsed} title=""` | N-3 |
| 15 | TS | `onClick={toggleCollapsed} title={newChatNote}` | `title={newChatNote}` | N-3, N-6 |
| 16 | TS | `const newChatTitle = creatingChat ? 'Creating the new chat…' : yeoLoaded ? 'New chat' : 'Loading agents…';` | `const newChatTitle = yeoLoaded ? 'New chat' : 'Loading agents…';` | N-1 |
| 17 | TS | `const newChatReady = yeoLoaded && !creatingChat;` | `const newChatReady = yeoLoaded;` | N-1 |

- The last character of "Creating the new chat…" is U+2026.
- `openWhenCreated.current = true;` has no row. Without it no press opens a chat, which N-1 and `ThreadSidebar.newChat` show.
- The place of the two status rows has no row; N-2 and N-3 assert it. Their size belongs to the page of section 12.

The campaign runs once, on the reviewed tree. Its baseline is TA and TM, 25 runs: 19 and 6. Row 13 runs TM; every other row runs TA. Record the base tree and the sha256 of TS, CN and NC.

## 7. Milestones

One Builder delegation, about 15 tool calls; stop and report at 40. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free: no gate of either lane runs, and the other lane has not asked for a quiet host.

**Before M1,** the orchestrator:

1. **Re-anchors.** Run `git diff --stat c4fd2a73d origin/main --` over every file of the short names. Empty: go on. Any hunk goes to the Architect. Repeat the searches of section 5 and of Absence Verified, also over the test files that the three prompts before this one add; a new hit goes to the Architect.
2. **Records** the sha256 of each file that the blocks produce.
3. **Runs the page of section 12 on the base,** and the two e2e specs of section 5 on the base, each with its own configuration. A spec that fails there counts as not run, and its result says so.
4. **Applies all blocks** in a scratch tree and runs `npx tsc -b` (tests included, `strict`), the red table (M1) and the green table (M2). On the green tree it also runs N-4 once without the teardown's `for` line: it must fail. A type message or a count that differs goes to the Architect before the Builder starts.
5. **Measures the base counts** and the `not wrapped in act` lines of each file of Runs B1 to B3, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B1 (12) | in `ui/src/__tests__/`: `ThreadSidebar` `.activeRow`, `.collapse`, `.contextMenu`, `.crew.ad1308s3b`, `.delete-project-modal`, `.hydrate`, `.move-thread-to-project`, `.new-project`, `.newChat`, `.projects-section`, `.render`, `.search` |
| B2 (7) | `NewChatModal.start.f105`, `NewChatModal.test`, `NewChatModal.hydrate`, `NewChatModal.presenter.ad1308s3b`, `callLive.bf1027`, `ProfileChatTab.threadTranscript`, `singleEntry.guard.ad1308` |
| B3 (9) | `CompactApp.shell.ad1308s3b`, `CompactApp.sidebar-integration`, `MobileShell.conversation.ad1308s3b`, `MobileShell.test`, `shellJourney.ad1308s3b`, `liveToolProgress.shells`, `conversationShell.roomLinks.ad1308s3d`, `bf703LiveRefreshShells`, `approvalPolling` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** I counted only the lines that begin a case in each file. A table case counts once there, so these are lower bounds, in the order of the table above:

| Run | On the base | After M2 |
|---|---|---|
| A | new file | 19 |
| B1 | 2, 4, 9, 4, 3, 2, 2, 3, 2, 3, 2, 2 | as measured on the base |
| B2 | 3 (6 runs), 9, 2, 9, 17, 54, 4 | as measured on the base |
| B3 | 12, 3, 19, 27, 2, 9, 8, 6, 10 | as measured on the base |

Count the act lines by the `stderr | <file>` headers of `--reporter=verbose`. TA is expected to read 0. `ThreadSidebar.newChat` may read more than on the base, because the sidebar now sets state when the answer comes; its waits are Testing Library's, so I expect no change. A rise goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 on the base; Run A | 19 run, 18 fail, N-9 passes |
| M2 | CN-1, TS-1 to TS-10, NC-1 to NC-3; Runs A, B1, B2 and B3 | A 19; B1 to B3 as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the two e2e specs, the page's rows on the candidate | exit 0; section 12's counts; 17 rows killed; each spec as on the base; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The vessel, its route and the request: its URL, its body and that it has no time limit.
- `createThread` and its answer type.
- The New Chat modal: its three texts, its pending state, its Cancel.
- The shells and what they pass to the sidebar.
- The sidebar's widths, list, search, projects, context menu and Crew control.
- What a success does when the Captain has not moved on.
- The source and test files that BF-1153, BF-1154 and BF-1155 edit. The trackers and the ledger documents are shared (M3).

## 9. Follow-ups (not here)

All by reading. Search for duplicates before filing.

**Closed by this change,** after the merge: F303 on #2034.

**New rows for #2034:**

- **A new chat replaces a conversation that was chosen through Crew or a crew link while the creation ran** (P4, ordinary reach, pre-existing). The sidebar does not learn of those choices; TS:695 calls the shell, which cancels the presentation and selects the new chat (CA:236-239, MB:249-252). The shells' `presenter.current()` already answers whether something newer was presented.
- **The New chat button says "Loading agents…" for as long as the crew holds no Yeo** (P4), also after the roster loaded (TS:973, 1066).

**An amendment of F112 on #2034, evidence only, no new row** (comment `7453611392`; its addendum, comment `7781531160`). F112 holds that `hydrateChatThreads` writes the whole map, and the addendum that a thread stored after the list request left is dropped. The sidebar's New chat is one more writer of that kind. When a sidebar mounts, it asks for the threads and the projects and waits for both answers (TS:584-587). If that sidebar was unmounted meanwhile (TS:588), or if the list of threads is empty (TS:589), the map of threads stays as it is. Otherwise the list replaces the whole map (ST:2618-2622). So a list that was asked for before the creation, is not empty and does not hold the new chat takes the stored chat out of the map once both answers are there, if that sidebar is still mounted. With this change that includes a late chat of rule 6, which is stored without being selected.

**For the main lane (vessel):** none new. That `POST /api/threads` has no crew scope is BF-1119's section 9, row 2.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. While a creation runs in a mounted sidebar, neither New chat button sends another request, in either layout and across a change of layout.
2. Every way that `createThread` ends frees the button. No path leaves it busy but a request that never ends.
3. The text is set only by a failure and cleared by the next press and by a pick. It is true for each answer that shows it.
4. A success opens the chat exactly as on the base unless a thread was picked in this sidebar since the press or the sidebar unmounted. Then it only adds the chat to the store's list.
5. The rail's line is a button with a name, a title and at least 24 px. It expands the sidebar, and the focus goes to the toggle.
6. The empty status rows take no height and add no gap in either layout.
7. The modal's three texts are the same to the character, and no import cycle was added.
8. Each `old` of section 6 occurs once in its file, and each `new` compiles under `strict`.
9. The Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1156, claimed on #2173 (`8174547952`). The Architect found no other use in the commit subjects of all refs, in the tree or in issue titles on 2026-12-28. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1156 -- the sidebar's New chat sends one request at a time and says when it has no new chat to show (<date>, #2034 F303)
- **The rule.** While a creation runs in a mounted sidebar, its New chat button is busy and sends nothing, in the rail and in the header alike. On Mobile, the mesh and back mounts a new sidebar: its New chat is free while the first creation still runs, and a failure of the first is not shown. In the sidebar that made the press, while it is mounted, a creation that gives no chat is said in words: a refusal with its HTTP status, no answer, or an answer that could not be read. Only a refusal says the vessel turned it down; the other two say the chat may exist.
- **The rail.** It has 43 px for text, so it says "No new chat opened. Why?", and that line expands the sidebar to the reason.
- **A late answer.** If the Captain picked a thread in the sidebar meanwhile, or the sidebar is gone (Mobile's mesh), the new chat is stored without being selected and does not take the screen. The rail lists only pinned threads, so the sidebar must be expanded to see it. A conversation presented through Crew or a crew link meanwhile is still replaced, as before.
- **Words.** The New Chat modal and the sidebar share one function for the sentences; the modal says "group", the sidebar "chat".
- **Rejected.** The whole sentence in the rail, a box over the conversation, a sidebar that expands by itself, native `disabled` while busy, and a time limit on the request.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers.
  - Heading: `**BF-1156 (<date>), #2034 -- the sidebar's New chat sends one request at a time and says when it has no new chat to show.**`
  - The ledger reads a status word in the first 120 characters of a heading (`scripts/gen_ad_ledger.py:137-150`). Neither heading holds one, by reading; the orchestrator runs the word search on both before the commit.
  - Remaining: the new rows of section 9, and F112 as amended there.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request, one gate, anchored on #2034. Title: `HXI: the sidebar's New chat button sends one request at a time and says why when no new chat opens`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1156: the sidebar's New chat sends one request at a time and says when it has no new chat (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1156 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - A second press of New chat in the same sidebar while the first one runs no longer makes a second chat. On a phone, going to the mesh and back gives a new sidebar: its New chat is free while the first creation still runs, and a failure of the first is not shown.
  - When New chat gives no chat, the sidebar that made the press says why, as long as it is on the page. The narrow rail says "No new chat opened. Why?", and a press on it shows the reason.
  - A new chat no longer replaces a thread that was picked in the sidebar meanwhile, and on a phone it no longer leaves the mesh. It is stored without being selected. The narrow rail lists only pinned threads, so expand the sidebar to see it.
  - If the vessel never answers, New chat in that sidebar stays busy until the browser gives up or the page is reloaded.
- `npx tsc -b`, and the whole UI suite on the candidate:

  | Base | Files | Passed | Skipped |
  |---|---|---|---|
  | this tree | **609** | **7,517** | 1 |
  | with BF-1153, BF-1154 and BF-1155 (calculated) | 614 | 7,579 | 1 |

  If the measured base differs, add 1 file and 19 passed to it.

**The page.** A lab file outside the repository, on the harness of the BF-1153 probe: the app from the Vite dev server, a real pointer, every request listed, an unlisted one denied and reported, and a stubbed event socket that sends the snapshot with Yeo.

- **Requests to answer, every row:** `POST /api/threads` from a list of answers, one for each request; `GET /api/threads?include_archived=false&limit=100` and `GET /api/projects?include_archived=false&limit=100`, both empty; `/api/recreation/active`; `/api/config`; `/api/config/avatars-enabled`; `/api/hearing/state`; `POST /api/agent/yeo/thread` and `/api/agent/yeo/chat/history`; for the new chat its thread, its messages and its artifacts. When BF-1155 is on the base, also `/api/build/queue`. The first run on the base names any request that is still missing.
- **Every row starts on a fresh page:** a new browser context, the planned answers set again, and the row's own count of `POST /api/threads` at 0. A note of an earlier row, an open drawer or a stored collapse preference (TS:79, 87) would break the next row's premises.
- **Premises of every row, asserted before its first press, and in P-4, which presses nothing, before the boxes are read:** the snapshot was sent; New chat is enabled; `data-collapsed` is what the row names; the row's count of creations is 0.

| Row | Do | On the base | On the candidate |
|---|---|---|---|
| P-1 | Compact, 480 x 760, the rail. The creation is held for 2 s; click New chat twice | two requests; not busy | one request; `aria-busy` and opacity 0.4 until the answer; then the new chat is shown |
| P-2 | Compact, 480 x 760, the rail; the creation gets a 503 | nothing shows | "No new chat opened. Why?" in view inside the rail, four lines, no word broken, `scrollWidth` not above `clientWidth`, at least 24 px high. A click on it opens the drawer with "The vessel refused to create the chat (503)." in view |
| P-3 | Compact, 1280 x 800, the header; the creation is aborted | nothing shows | the no-answer sentence in view under the header row, inside 240 px, not overlapping the header row or the search |
| P-4 | two fresh pages, nothing pressed: Compact, 480 x 760, the rail; and Compact, 1280 x 800, the header | record the boxes of New chat, Crew and their block | the rail's New chat is 28 x 28 and as wide as on the base; the header block, Crew and THREADS are as on the base; the status element is empty and 0 high in both |
| P-5 | Mobile, 390 x 844, a coarse pointer, the rail. The creation is held; tap New chat, tap MESH, then the answer comes | the chat returns with the new thread | the mesh stays. A tap on CHAT, then expand: the list has the new chat |

"In view" means that its box lies inside the window and that `document.elementFromPoint` at its centre gives the element or a child of it. The number of lines is the number of distinct tops of a range's client rectangles over the text. In P-5 the second read of the list answers with the new chat.

**The result table.** The first line that fits a run decides it. The base rows run before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a premise fails, or an unlisted request was denied | the page is wrong. Repair it and run the row again |
| 2 | a row on the base differs from its column | stop. The premise goes back to the Architect |
| 3 | a row on the candidate differs from its column | stop. The finding goes to the Architect |
| 4 | the row reads as its column says | go on |

**The Captain,** optional, after rebuilding `ui/dist` and during a planned restart; not measured against the real vessel: with the tray window loaded, stop the vessel and press New chat in the rail. "No new chat opened. Why?" appears, and a press on it shows that the vessel gave no answer. If New chat is greyed out after the stop, the check says nothing.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 17 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. Each of the two e2e specs that passed on the base passes on the candidate.
5. The page's rows end on "go on" in section 12's result table.
6. No file changes but those of sections 3, 4 and 11.
7. The ledger check exits 0.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.**
- BF-1119 repaired the same two defects in the New Chat modal and found this row (its section 9, row 1). This change takes its three outcomes, its pending button and its rule that a creation outlives a Cancel without opening.
- AD-1202 1b: why a pending button is not natively disabled.
- AD-1308 S3b: the shells' own selection, and that a pick in the sidebar wins over a presentation in flight.
- HXI principle 5, progressive disclosure: the rail says that, the wide layout says why.

**External.** Not searched: the change is ProbOS's own sidebar.

**Blind spots that the row does not name**

- The rail is not the unusual layout. The tray window and a phone start on it.
- The sidebar's New chat creates a chat with Yeo, so the modal's word "group" would be untrue.
- A late answer took the phone out of the mesh and replaced a thread picked meanwhile. Rule 6 covers both.
- An empty status element inside the rail's button block would have added its 6 px gap. It stands outside the block.
- Considered, deferred: a creation that survives a remount of the sidebar, and a time limit for the request.

## 15. Verified Against Codebase (2026-12-28, tree `c4fd2a73d`)

| Claim | Line |
|---|---|
| the narrow test, the drawer's state and the toggle's focus | TS:510-551 |
| a pick closes the drawer and tells the shell | TS:674-681 |
| a creation: no guard, a silent failure, then four writes and the shell | TS:683-696 |
| `yeoLoaded` is computed from the same `agents` | TS:487-493, 503, 930-935 |
| the rail: 56 px, no position, `overflow: hidden`; its block has `padding: 6` and `gap: 6`; it lists pinned threads only | TS:942-1013 |
| the header row, the search row and the list below it | TS:1048-1124 |
| `createThread` catches a rejected request and an unreadable body, so it answers and does not reject | API:530-548; `ui/src/utils/crewScopeFetch.ts:36-42` |
| `pending`: `aria-disabled`, `aria-busy`, a cancelled click, the wait cursor, no native `disabled`; at least 24 px | BT:50-84 |
| `IconButton` names itself by `label` | `ui/src/components/ui/IconButton.tsx:3-14` |
| the modal's texts, its pending state and its late answer | NC:35-39, 82-101, 201-207 |
| Compact's sidebar is always mounted; Mobile's only in the chat view | CA:233-243; MB:244-279 |
| the route answers 503 without a store, else the thread | RT:38-42, 250-263 |
| the five writers of `agents` | ST:1794 (empty), 3482 (snapshot), 3717 (`agent_state`), 3731 (`trust_update`), 3789 (`node_start`) |
| only the snapshot sets a callsign; a new agent of `agent_state` gets an empty one | ST:3443, 3703 |
| a lost socket keeps `agents` | `ui/src/hooks/useWebSocket.ts:48-63` |
| React 19, zustand 5, Vitest 4.1.12; `strict`, tests included; unused names are not an error | `ui/package.json:27-46`; `ui/tsconfig.json:14-21` |

**The row's premises.** F303 holds, with two details corrected: what a second press makes is a second chat with Yeo and not a group, and the lines are `:683-696` on this tree.

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no other production caller of `createThread` | `\bcreateThread\b` over `ui/src` and `ui/e2e` | calls at NC:84 and TS:686; otherwise its definition, comments and tests |
| no other reader of the modal's function | `createGroupNote` over `ui` | NC:35, 87 |
| no other mount of the sidebar | `<ThreadSidebar` over `ui/src` without tests | CA:234, MB:247 |
| no `?raw` test names TS | `?raw`, `import.meta.glob`, `readFileSync` over `ui/src` | none names it |
| one existing unit suite presses the button | `sidebar-new-chat` over `ui/src` tests | `ThreadSidebar.newChat:52`; the others only find it |
| two e2e specs name the button | `sidebar-new-chat` over `ui/e2e` | `ad1308s3b-shells:398`, `conversation-viewport:1158` |
| the new names are free | `BF-1156`, `bf1156`, `createThreadNote`, `sidebar-new-chat-status`, `sidebar-new-chat-why` over `ui/src`, `ui/e2e`, `src`, `prompts` and the trackers | 0 |
| the anchor of the DECISIONS block occurs once | the heading in `DECISIONS.md` | line 11 only |

Not run for this prompt: any test, build, type check, block checker, e2e spec or page. The counts of Runs B1 to B3, the red and green tables, the act lines, the widths in pixels, the requests of the page and the mutation killers are by reading.

## Build notes

Built on 2026-12-29 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f172` on the branch `fix/bf-1156-the-sidebars-new-chat-sends-one-request-at-a-time-20261229`, cut from `be999534d`: the head of BF-1153 as merged by #2304 (merge commit `e22afdef1`: merged 2026-12-29 08:13:05Z by GitHub's record, committed 08:13:04Z; its `ui` tree `2ba22b04ccdc695fe53fb34c51858d3b36f9ba0d` is the tree of `origin/main`) plus the contracts of this batch, BF-1154, BF-1155 and BF-1156. One change for #2034 (F303): **BF-1156**: the sidebar's New chat sends one request at a time and says when it has no new chat to show. UI and documents only; no new AD number. The number BF-1156 was claimed on #2173 (`8174547952`). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1156-the-sidebars-new-chat-sends-one-request-at-a-time.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-28 and revised by him twice: revision 1 after contract review round 1 (8 findings: 3 P3 and 5 P4; `Size findings` 0) and revision 2 after round 2 (2 P4, one of them a size finding: a helper of TA-1 left with one caller); round 3 read READY with no finding and `Size findings` 0. It was committed before the code, as `be999534d` (07:51Z). The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1156: the sidebar's New chat sends one request at a time and says when it has no new chat to show.** Each press of New chat in the thread sidebar (Compact and Mobile; two buttons, one for the 56 px rail and one for the 240 px header) sent its own `POST /api/threads`, a failed creation returned without a word, and an answer that came after the Captain picked another thread replaced that thread (on Mobile it also took the Captain back from the mesh to the chat). While a creation runs, New chat is now pending in both layouts of the sidebar that made the press (`aria-busy`, dimmed, a title, no second request; pending itself preserves focusability, and the existing no-Yeo native-disable condition still applies). A failure is said in words, with its reason (the vessel refused, with its status; no answer; an answer that could not be read), in a status row under the header of that sidebar, while it remains mounted; on the rail a short line, "No new chat opened. Why?", leads to the sentence. The text goes with the next press and with a pick of a thread in this sidebar. On Mobile, CHAT to MESH and back mounts a new sidebar: its New chat is free while the first creation runs, and a failure of the first is not shown. A late answer (after a pick in this sidebar, or after the sidebar was unmounted) adds the new chat to the list and changes nothing else: no selection, no thread for Yeo, no change of view. The sentences live in the new `createThreadNote.ts`, which the New Chat modal shares (it says "group", the sidebar "chat").
- **The files.** Production (3): `ui/src/components/sidebar/ThreadSidebar.tsx` (55 insertions and 17 deletions), `ui/src/components/chats/NewChatModal.tsx` (3 and 9) and the new `ui/src/components/sidebar/createThreadNote.ts` (10 lines). Tests: 1 new file, `ui/src/__tests__/ThreadSidebar.newChat.bf1156.test.tsx` (TA-1, 325 lines, 19 runs); no existing test file changes and none is retired. Four paths in all, 393 insertions and 26 deletions (the commit `96a3cbfe2`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/` or `ui/dist` changes.
- **Commits.** The contract `be999534d` (07:51Z, on the batch branch); commit 1, the code, `96a3cbfe29e3c0b2e465900b91301c2b316839f0` (10:29Z; the four `ui/` paths; tree `0563d1720a86f5f3fbb686fa98ba93021cdfce27`, `ui` tree `4f0cdfc5c53b690d8f20d49081808ce1eafeadf1`), merged into the batch branch as `519733702` (10:32Z). The documents are committed later, on the batch branch.
- **The files equal the Architect's emitted files by sha256.** The Builder was a fresh `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly (08:20Z to 08:36Z, file edits only, no test run in its brief; the Builders of BF-1154 and BF-1155 ran beside it). The orchestrator checked the four files against the block checker's `oracle-r2` (4 of 4 SHA-256 equal; +393 and -26 staged; tree `0563d1720a86f5f3fbb686fa98ba93021cdfce27`), and the commit is that tree.
- **Not changed,** as the contract's section 8 lists: the vessel, its route and the request (its URL, its body and that it has no time limit); `createThread` and its answer type; the New Chat modal's three texts, its pending state and its Cancel; the shells and what they pass to the sidebar; the sidebar's widths, list, search, projects, context menu and Crew control; what a success does when the Captain has not moved on; the source and test files that BF-1153, BF-1154 and BF-1155 edit.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap, a start at a commit charge of 78% or less). Run definitions: **A** = the new file `ThreadSidebar.newChat.bf1156.test.tsx`; **B1** = the 12 `ThreadSidebar` files of `ui/src/__tests__/` (`.activeRow`, `.collapse`, `.contextMenu`, `.crew.ad1308s3b`, `.delete-project-modal`, `.hydrate`, `.move-thread-to-project`, `.new-project`, `.newChat`, `.projects-section`, `.render`, `.search`); **B2** = `NewChatModal.start.f105`, `NewChatModal.test`, `NewChatModal.hydrate`, `NewChatModal.presenter.ad1308s3b`, `callLive.bf1027`, `ProfileChatTab.threadTranscript` and `singleEntry.guard.ad1308`; **B3** = `CompactApp.shell.ad1308s3b`, `CompactApp.sidebar-integration`, `MobileShell.conversation.ad1308s3b`, `MobileShell.test`, `shellJourney.ad1308s3b`, `liveToolProgress.shells`, `conversationShell.roomLinks.ad1308s3d`, `bf703LiveRefreshShells` and `approvalPolling`. **The base** is the batch tree at `be999534d` (`ui` tree `2ba22b04ccdc`; 09:50Z to 09:52Z): B1 39, B2 148 and B3 110 passed.

| Step | Result |
|---|---|
| The red table (a scratch tree at `be999534d` with the stage-1 blocks and the new test file, over the base's code; 09:57Z) | **A: 19 run, 18 failed, 1 passed** (N-9, the contract's control, the disabled button; N-1 to N-8 fail) |
| `npx tsc -b` in the work tree (the staged candidate, 09:43Z) | exit 0 (20.7 s, peak 1,448 MB) |
| Green on the candidate (the work tree, 09:44Z to 09:46Z) | **A 19 passed** (5.5 s, peak 426 MB; no `stderr` header), B1 39, B2 148 and B3 110 passed: each file's passed, failed and skipped counts equal the base's |
| Console lines, both logs read (`tools\compare_runs.py`, base and candidate, the same files) | the `stderr` headers are equal in every file of B1, B2 and B3 (13 on each side); the `not wrapped in act` lines are equal too; no failed or skipped case in any file |

### Campaign of record

The mutation campaign is the 17 rows of the contract's section 6 over a baseline of 25 runs (the new file, 19, and `NewChatModal.start.f105.test.tsx`, 6, which row 13's killers live in). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap, a start at a commit charge of 78% or less) in the work tree whose four files equal `oracle-r2` (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change that the cases its cell names are to kill. Its cases file is the verbose logs of the orchestrator's own Run A and of B2 on that tree (the entries of the two files equal the cases derived from the source by reading). A dry run, which executed nothing, read the 17 rows, found each `old` text once in its file, found each named case with runs and its title in its test file, and passed the hash checks. **10:09:47Z to 10:13:51Z (4 minutes), 2026-12-29: the baseline passed 25 of 25; every one of the 17 rows failed the cases its cell names and no named case passed; there were 0 restore failures.** The record is `campaign-bf1156.json` in the lane's files; the base tree is `be999534d`.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE | none (baseline) | none | 25 passed (25) | none |
| 1 | `ui/src/components/sidebar/ThreadSidebar.tsx` | N-1, N-6 | 5 failed, 14 passed (19) | **N-1**, **N-6** |
| 2 | `ui/src/components/sidebar/ThreadSidebar.tsx` | N-1, N-2, N-7 | 12 failed, 7 passed (19) | **N-1**, **N-2**, N-4, N-6, **N-7** |
| 3 | `ui/src/components/sidebar/ThreadSidebar.tsx` | N-1 [rail], N-6 | 3 failed, 16 passed (19) | **N-1**, **N-6** |
| 4 | `ui/src/components/sidebar/ThreadSidebar.tsx` | N-1 [header], N-1 [drawer] | 2 failed, 17 passed (19) | **N-1** |
| 5 | `ui/src/components/sidebar/ThreadSidebar.tsx` | N-4 | 2 failed, 17 passed (19) | **N-4** |
| 6 | `ui/src/components/sidebar/ThreadSidebar.tsx` | N-5 | 1 failed, 18 passed (19) | **N-5** |
| 7 | `ui/src/components/sidebar/ThreadSidebar.tsx` | N-7 | 1 failed, 18 passed (19) | **N-7** |
| 8 | `ui/src/components/sidebar/ThreadSidebar.tsx` | N-8 | 1 failed, 18 passed (19) | **N-8** |
| 9 | `ui/src/components/sidebar/ThreadSidebar.tsx` | N-7, N-8 | 2 failed, 17 passed (19) | **N-7**, **N-8** |
| 10 | `ui/src/components/sidebar/ThreadSidebar.tsx` | N-2, N-3 | 12 failed, 7 passed (19) | **N-2**, **N-3**, N-4, N-5, N-6 |
| 11 | `ui/src/components/sidebar/createThreadNote.ts` | N-2 [a refusal], N-3 [a refusal] | 10 failed, 9 passed (19) | **N-2**, **N-3**, N-4, N-5, N-6 |
| 12 | `ui/src/components/sidebar/createThreadNote.ts` | N-2 [no answer], N-3 [no answer] | 6 failed, 13 passed (19) | **N-2**, **N-3** |
| 13 | `ui/src/components/chats/NewChatModal.tsx` | TM G-N1, G-P2 | 5 failed, 1 passed (6) | **G-N1**, **G-P2** |
| 14 | `ui/src/components/sidebar/ThreadSidebar.tsx` | N-3 | 4 failed, 15 passed (19) | **N-3** |
| 15 | `ui/src/components/sidebar/ThreadSidebar.tsx` | N-3, N-6 | 6 failed, 13 passed (19) | **N-3**, **N-6** |
| 16 | `ui/src/components/sidebar/ThreadSidebar.tsx` | N-1 | 3 failed, 16 passed (19) | **N-1** |
| 17 | `ui/src/components/sidebar/ThreadSidebar.tsx` | N-1 | 3 failed, 16 passed (19) | **N-1** |

The contract's extra run (section 7, step 4), through the same wrapper on the green tree and restoring the file by hash (10:15Z): N-4 without the teardown's `for` line fails (2 failed, 17 passed of 19: N-4 ['header'] and N-4 ['rail']).

### Type check, the whole UI suite and the browser

`npx tsc -b`: exit 0 on the candidate (above). **The whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1154-bf-1155-bf-1156-the-hxi-batch-20261229` at `5b20a46f9` (its `ui` subtree `752656cc3526e19e2a997d749846a3fd0e60062a`; the merge of `origin/main` `ada62df18` changed nothing under `ui/`). A later merge of `origin/main` `789285da3` into the batch branch (commit `f6f5f1e83`) changed nothing under `ui/` either. Three shards of one worker each through the orchestrator's runner, 2026-12-29 15:21:42Z to about 15:46:01Z (each shard started at a commit charge of 78% or less, after a read of the main lane's coordination issue): **614 files, 7,579 passed and 1 skipped** (shard 1: 205 files and 2,374 passed, 483 s, peak 1,417 MB; shard 2: 205 files and 2,751 passed, 494 s, peak 549 MB; shard 3: 204 files and 2,454 passed and 1 skipped, 446 s, peak 1,442 MB). The base is the tree of `origin/main` `e22afdef1` (`ui` tree `2ba22b04ccdc`), on which BF-1153's build notes measured **611 files, 7,523 passed and 1 skipped**; the batch adds 3 files and 56 runs (BF-1154 22, BF-1155 15, BF-1156 19), and 611 + 3 and 7,523 + 56 are the measured 614 and 7,579. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The two existing browser specs** of the contract's section 5: `conversation-viewport.spec.ts` (configuration `issue1369`; its case at line 1158 presses New chat once in Compact and expects the thread selected and the composer focused) and `ad1308s3b-shells.spec.ts` (lines 398 to 431 read the box of New chat). They ran with the five other specs that BF-1155 names, on the base and on the candidate, in Chromium from the Playwright lab (the lab's `src` equal to the tree's by file count and SHA-1; one worker, one spec at a time through the capped runner), 2026-12-29: the base 12:32:16Z to 12:44:55Z, the candidate 12:47:32Z to 13:00:07Z. **`ad1308s3b-shells`: 19 passed and 11 skipped on the base and 19 passed and 11 skipped on the candidate** (its case at line 387, "Crew: one crew member opens their conversation, two open a room", which holds the box reads, passed in all six projects on both sides). **`conversation-viewport`: 70 passed and 1 failed on the base, and 70 passed and 1 failed on the candidate, test by test the same** (125 tests listed across the seven specs, 0 differences). The one failing test is the first, "baseline: fresh desktop Alpha conversation preserves usable chat and Send": it fails on the base and fails the same way on the candidate for a reason that predates this batch (its pin of the denied requests, at line 387, lacks `GET /api/hearing/state` and `GET /api/lessons/status`); by the contract's rule it counts as not run. The other 70 tests passed on both sides, among them the 17 Compact tests (the Compact touch DM and group task boundary matrices and the Compact live artifact).

**The browser probe.** The contract's section 12 names five rows: P-1 (480 x 760, the rail: the creation is held for 2 s and a real pointer presses New chat twice), P-2 (the rail: the creation gets a 503), P-3 (1280 x 800, the header: the creation is aborted), P-4 (two fresh pages, nothing pressed: the rail at 480 x 760 and the header at 1280 x 800) and P-5 (the Mobile shell at 390 x 844 with a coarse pointer: the creation is held, a tap on New chat, a tap on MESH, then the answer comes). They ran as six tests in three projects (`c480`, `c1280`, `m390`) in Chromium 148.0.7778.96 from lab files outside the repository: `bf1156-probe.spec.ts` (a copy of the BF-1153 probe's harness with the stubs of this change; 111,472 bytes, sha256 `dc8d85b0800b9f4c...`), its own Playwright and Vite configuration on port 5256, and the lab's isolation helper: the app comes from the Vite dev server with a real mouse (and a real touch screen in P-5), every request is listed and an unlisted one is denied and reported, and a label `base` or `cand` that the spec checks against the files of the tree it serves (the candidate reads the base run's boxes for P-4 from the base label's files). A fresh `general-purpose` Builder (`claude-sonnet-5.5`) wrote the spec, a second one repaired it in four turns, and a read-only `Diff Reviewer` on `gpt-6.1-sol` reviewed it in three rounds (see Review). The probe ran on 2026-12-29 through the orchestrator's runner (the lab's source made equal to the tree's by file count and SHA-1, a CPU sampler beside it, one worker, every row run): first on the base (the tree of `origin/main` `e22afdef1`, 1,021 files; 13:06:17Z to 13:06:45Z, a tree peak of 1,433 MB) and then on the candidate (the batch tree, 1,026 files; 13:06:58Z to 13:07:23Z, a peak of 1,365 MB). **6 passed on each side with no failed verdict.** On the base: P-1 two requests for the two presses and the button is not busy (no `aria-busy`, opacity 1); P-2 no line "No new chat opened. Why?" and nothing shows; P-3 nothing shows; P-4 the rail's New chat is 28 x 31, the header's New chat 22 high and Crew 24, the header block at (0, 39) 239 x 42, Crew at (184.2, 47.5) 44.8 x 24 and THREADS at (38, 53.5) 78.1 x 12; P-5 the chat returns with the new thread (the chat view is shown, the conversation is the new thread, which is stored, picked and Yeo's thread). On the candidate: P-1 one request for the two presses, `aria-busy` "true", opacity 0.4 and the title "Creating the new chat..." while the answer is held, then neither, and the new chat is shown in the sidebar and stored; P-2 "No new chat opened. Why?" is on the page, in view and inside the rail, with four lines, no broken word, no horizontal overflow and at least 24 px high, its title holds the refusal, and a press on it opens the drawer, which shows "The vessel refused to create the chat (503)." in view; P-3 "Creating the chat got no answer from the vessel. The chat may still have been created." is in view under the header row, inside the 240 px and overlapping neither the header row nor the search; P-4 the status element is empty and 0 high in both layouts, the rail's New chat is 28 x 28 and as wide as on the base (28), and the header block, Crew and THREADS have exactly the base run's four numbers each (the header's New chat is 24 high against 22: recorded, not judged); P-5 the mesh stays after the answer (the mesh view is shown, the chat view and the sidebar are not, and no conversation is chosen), the sidebar's list is read again and its second answer holds the new chat, and after a tap on CHAT and the expand toggle the drawer's list has a row for the new chat while the conversation is Yeo's and not the new chat. The labels agree with the trees (`hasCreateThreadNote` false and true). In no row was a request denied or escaped and no browser error was raised; the 503 and the aborted creation echoes in the console are matched to the requests that the rows declared. The machine's CPU load, sampled about every 3 to 4 seconds, read in the samples taken while Chromium ran a mean of 3.0% (max 8) on the base's run and 5.8% (max 9) on the candidate's, with no pytest process beside them. Four findings of the probe's first review round are injected-only and are recorded here, not repaired: P-4's reference is any base JSON with a string status, an abort declaration's console matcher checks the path and a status but not the abort code, a timed held answer has no release at an early stop, and P-2 counts rectangle tops within 1 px as one line. The probe does not exercise the desktop window or a real vessel. Both were the first runs of a spec that had never run, and nothing was repaired or run again.

### Review

- **Code, round 1** (a read-only `Diff Reviewer` on `gpt-6.1-sol`, 910 s; nothing was run): **READY, no finding, `Size findings` 0**; the properties of the review brief held by reading.
- **Browser probe** (a lab file outside the repository; a read-only `Diff Reviewer` on `gpt-6.1-sol`, one reviewer at a time, each round a fresh agent). Round 1 (1,344 s): NOT READY, eight findings, `Size findings: 1`. Two of ordinary reach: P2, P-4 could report a changed geometry as unchanged (a half-pixel tolerance and rounding before comparisons that the contract states as equalities), and P3, some failed premises precede their evidence record (boot, the first premises and P-5's mesh premises asserted before writing); one P3 (the Builder's report said that the candidate has no reader of `GET /api/build/queue`, which is false: `buildQueueRead.ts` and the reads of `useStore.ts`; corrected in the report, no code change); one P4 size finding (a declaration of the store's `setActiveThread`, left behind by the copy); and four injected-only (see the browser paragraph). A second Builder (`claude-sonnet-5.5`) repaired the first, second and fourth. Round 2 (the delta, 592 s): NOT READY, three findings of ordinary reach at P3 and one injected-only P3, all in the shape of the repair itself: the converted waits were stricter than the original web-first assertions (a late first match counted as a failure), the pre-waits doubled the budgets of the original assertions (boot's shell waited 45 s and then 45 s again), and the records did not hold what the failing premise saw; and a throwing read bypassed its record. They were repaired by one helper that keeps each original assertion unchanged inside it, reads the page in guarded form after the wait, writes the record and throws the assertion's failure again (six sites), and one comment. Round 3 (the delta, 639 s): READY, no finding, `Size findings: 0`. The four injected-only findings of round 1 are recorded in the browser paragraph and not repaired (the probe is a lab file outside the repository, and none has product reach).
- **Follow-ups** (recorded, to be filed on #2034 after the merge): the two new rows of the contract's section 9 (a new chat replaces a conversation that was chosen through Crew or a crew link while the creation ran; the New chat button says "Loading agents..." for as long as the crew holds no Yeo) and the amendment of F112 (evidence only).
