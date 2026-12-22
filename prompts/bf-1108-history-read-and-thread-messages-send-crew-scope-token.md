# BF-1108 -- the profile chat's history read and the HXI's thread-message posts carry the page's crew-scope token, and a crew-scope refusal of a group send says what to do (#2034 F264, F266 in part)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22
**Status:** ready to build after BF-1107's merge. The blocks are written against HEAD `a3cb2a24d7a51154da4eb4283747937496a15269` (BF-1107's candidate on `origin/main` `52a97a8fc`); the `ProfileChatTab.tsx` lines cited are that tree's (BF-1107 adds 6 lines after `:22`). No SEARCH contains a line BF-1107 changes. If a blob differs at the build base, re-anchor mechanically; ask the Architect if a design point moves.
**Dependencies:** none in code. The main lane's later `Depends(require_crew_scope)` on `GET /api/agent/{agent_id}/chat/history` and on `POST /api/threads/{thread_id}/messages` depends on this change.
**Estimated tests:** §4 (12 new cases: 10 in 1 new file, 2 appended to 1 existing file; one existing assertion rewritten).
**Save as:** `prompts/bf-1108-history-read-and-thread-messages-send-crew-scope-token.md`

## 0. Scope

**In scope (UI only):**
- #2034 F264, the UI half: the history read `GET /api/agent/{agent_id}/chat/history` sends the page's crew-scope token; a read seeds only the agent it was made for;
- #2034 F266, the UI half for `POST /api/threads/{thread_id}/messages`: the group-thread send and `threadApi.appendMessage` send the page's token; a crew-scope refusal of the group send is named in its draft's error line.

Files: `ui/src/components/profile/ProfileChatTab.tsx`, `ui/src/components/sidebar/threadApi.ts`, one new test file, one existing test file.

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `crewScopeFetch.ts`, `WardRoomThreadDetail.tsx`, `WardRoomPostItem.tsx`, `GroupChatHeader.tsx`, `SelfImageTab.tsx`, `useFleetAvatarTelemetry.ts`, `useConsultedTrace.ts`, `todosApi.ts`;
- `ProfileChatTab.crewScope.f9.test.tsx` (#2034 F271 stays with the next change to that file), every test file not named in §4;
- #2034 F265, F267 to F272; #1990 UH-F7.

## 1. Problem (anchors in HEAD `a3cb2a24d`)

1. **The history read sends no token.** `ProfileChatTab.tsx:1667-1673` calls `fetch(\`/api/agent/${agentId}/chat/history\`)` with no init. The route (`agents.py:3966-3989`) returns the agent's recall of its 1:1 conversations with the Captain and declares no crew scope (`:3966-3967`); the main lane will add one after this change.
2. **A history read can seed another agent.** `ProfileChatTab` is not remounted when its `agentId` prop changes (its three mounts pass no `key`: `CompactApp.tsx:253`, `MobileShell.tsx:261`, `AgentProfilePanel.tsx:875`). The effect has no cleanup, and `setSeedMemories` has no other writer (`:743`, `:1671`). So:
   - an answer to agent A's read that arrives after a switch to agent B sets B's seeds;
   - A's seeds stay while B's read is unanswered (and after a read that fails without JSON).
   The first send of a chat with an empty per-agent buffer posts the seeds as its history (`:2007`, `:2299`). So A's recall of its conversations with the Captain can reach B.
3. **The thread-message route's two UI sites send no token.**
   - `ProfileChatTab.tsx:2111-2122`: the group-thread send (`author_id: 'captain'`, `role: 'captain'`);
   - `threadApi.ts:753-768` `appendMessage`: the meeting-end marker (`GroupChatHeader.tsx:121-126`).
   The route declares no crew scope (`threads.py:457-462`).
4. **Once the route can refuse,** the group send shows "Message not sent. Draft retained for retry." (`ProfileChatTab.tsx:2123-2138`), which does not say what to do. `appendMessage` returns `null` and the meeting ends without its marker (AD-923, `GroupChatHeader.tsx:112-113`).

## 2. Solution (where another section restates a rule, this section governs)

1. **The history read goes through `crewScopeFetch`** (`crewScopeFetch.ts:11-16`): with the page's `?token=t` it carries `Authorization: Bearer t`; without it, no header (as today). Its answer handling is unchanged: a refusal's body has no `memories`, so nothing is seeded, and nothing is shown for the read.
2. **A read belongs to one agent.** The effect keeps a `seedReadLive` flag that its cleanup clears. An answer is applied only while the flag is set. The cleanup also empties the seeds. So when `agentId` changes (or the view unmounts), the earlier agent's seeds are dropped and a later answer to its read is ignored. This is React's documented `ignore` pattern.
3. **Both thread-message sites post through `jsonPost`** (`crewScopeFetch.ts:18-24`): POST, `Content-Type: application/json` and the JSON body, the shape each site sends today. Neither passes a `signal`.
4. **The group send's refusal.**
   - Among answers that are not OK, only a 401 or a 403 is read (`[401, 403].includes(res.status)`, then `readJson`). Every other status takes the existing path at the same point.
   - `crewScopeRefusal` (BF-1102) names the three answers of `require_crew_scope`, matched on status and code together.
   - When it returns a text, that text is the draft's `error` in place of "Message not sent. …". Otherwise the existing text stays.
   - The draft is retained and the optimistic row is removed, as today.
5. **What `crewScopeFetch` also changes** for the three requests: `mode: 'same-origin'` (these URLs are relative), `cache: 'no-store'` and `redirect: 'error'`. A redirect now rejects into each site's existing `catch`: the read seeds nothing; the group send adds AD-962's `(communication error)`; `appendMessage` returns `null`.
6. **Visible text.** No element is added. The group send's error line can now hold one of the three crew-scope texts (63 to 81 characters, against 43 or 49 today). It sits in the existing span of the composer strip (`ProfileChatTab.tsx:3099-3101`; the strip `:3068-3075` is `display: flex`, `flexWrap: 'wrap'`, `fontSize: 11`, `padding: '4px 12px'`), and it wraps inside that strip at 1280 and 390 px. §12's run measures it.

**Rejected:**
- BF-1102's `crewScopeNotice` strip for the group send: it would show beside the draft's own error line and repeat it.
- A notice for a refused history read: a read on mount is not an attempt, and "Nothing was sent." would be false.
- Seeds kept per agent in state (`{ agentId, memories }`): more churn than a cleanup, for the same rule.
- Reading the body for every answer that is not OK: it moves the 4xx and 5xx paths by a microtask.
- Folding `useConsultedTrace`'s private token reader (#1990 UH-F7) into this change: another route, and nothing is lost today (its one caller passes `{ signal }` only, `resourceState.ts:109`).
- The avatar-telemetry read and sockets (#2034 F265): the sockets need `?token=` on their URLs and a socket double.

*Decided by the Architect within the delegated envelope:* the UI adds a bearer and names a refusal; no server control changes, and the seed rule sends less than before.

## 3. The change

### 3.1 `ui/src/components/profile/ProfileChatTab.tsx`

**PC-E1** (the import, `:11-13`)

SEARCH:
```tsx
import { denialNotice, policyDenialOf } from '../../chat/policyDenial';
import { crewScopeRefusal, jsonPost } from '../../utils/crewScopeFetch';
import { useMeetingVoice } from '../../audio/useMeetingVoice';
```
REPLACE:
```tsx
import { denialNotice, policyDenialOf } from '../../chat/policyDenial';
import { crewScopeFetch, crewScopeRefusal, jsonPost, readJson } from '../../utils/crewScopeFetch';
import { useMeetingVoice } from '../../audio/useMeetingVoice';
```

**PC-E2** (the history read, `:1667-1673`)

SEARCH:
```tsx
  // AD-430b: Fetch cross-session memories on mount
  useEffect(() => {
    fetch(`/api/agent/${agentId}/chat/history`)
        .then(r => r.json())
        .then(data => setSeedMemories(data.memories || []))
        .catch(() => {});  // Non-critical
  }, [agentId]);
```
REPLACE:
```tsx
  // AD-430b: Fetch cross-session memories on mount
  // BF-1108 (#2034 F264): the read carries the page's crew-scope token. A read belongs to one agent: when the agent
  // changes or the view unmounts, the earlier agent's seeds are dropped and a later answer to its read is ignored.
  useEffect(() => {
    let seedReadLive = true;
    crewScopeFetch(`/api/agent/${agentId}/chat/history`)
        .then(r => r.json())
        .then(data => { if (seedReadLive) setSeedMemories(data.memories || []); })
        .catch(() => {});  // Non-critical
    return () => {
      seedReadLive = false;
      setSeedMemories([]);
    };
  }, [agentId]);
```

**PC-E3** (the group send's request, `:2111-2124`)

SEARCH:
```tsx
          const res = await fetch(`/api/threads/${groupThreadId}/messages`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              author_id: 'captain',
              role: 'captain',
              body: text || '(attachment)',
              attachment_ids: attachmentIds,
              ...(Object.keys(attachmentFilenames).length > 0 ? { attachment_filenames: attachmentFilenames } : {}),
              metadata: { client_message_id: clientMessageId },
            }),
          });
          if (!res.ok) {
            setGroupTyping(null);
```
REPLACE:
```tsx
          // BF-1108 (#2034 F266): the page's crew-scope token.
          const res = await jsonPost(`/api/threads/${groupThreadId}/messages`, {
            author_id: 'captain',
            role: 'captain',
            body: text || '(attachment)',
            attachment_ids: attachmentIds,
            ...(Object.keys(attachmentFilenames).length > 0 ? { attachment_filenames: attachmentFilenames } : {}),
            metadata: { client_message_id: clientMessageId },
          });
          if (!res.ok) {
            // BF-1108: of the answers that are not OK, only a 401 or 403 is read; a crew-scope refusal is the error line below.
            const groupRefusal = [401, 403].includes(res.status) ? crewScopeRefusal(res.status, await readJson(res)) : null;
            setGroupTyping(null);
```

**PC-E4** (the group send's error line, `:2135-2138`)

SEARCH:
```tsx
              error: pendingAttachments.length > 0
                ? 'Message not sent. Attachments retained for retry.' : 'Message not sent. Draft retained for retry.',
            }));
            return;
```
REPLACE:
```tsx
              error: groupRefusal ?? (pendingAttachments.length > 0
                ? 'Message not sent. Attachments retained for retry.' : 'Message not sent. Draft retained for retry.'),
            }));
            return;
```

### 3.2 `ui/src/components/sidebar/threadApi.ts`

**AP-E1** (the import, `:25-26`)

SEARCH:
```ts
import { callLiveChannel } from '../../store/callLiveChannel';
import { callLiveMark, fenceCallLive, recordCallLive } from '../../store/callLiveFence';
```
REPLACE:
```ts
import { callLiveChannel } from '../../store/callLiveChannel';
import { callLiveMark, fenceCallLive, recordCallLive } from '../../store/callLiveFence';
import { jsonPost } from '../../utils/crewScopeFetch';
```

**AP-E2** (`appendMessage`, `:757-763`)

SEARCH:
```ts
  try {
    const res = await fetch(`/api/threads/${encodeURIComponent(threadId)}/messages`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    if (!res.ok) return null;
```
REPLACE:
```ts
  try {
    const res = await jsonPost(`/api/threads/${encodeURIComponent(threadId)}/messages`, body); // BF-1108 (#2034 F266): the page's crew-scope token
    if (!res.ok) return null;
```

## 4. Tests

**Test files (keys).** A block whose id begins with one of these keys is a test block:

| Test file |
|---|
| TP `ui/src/components/profile/__tests__/ProfileChatTab.crewScope.f264.test.tsx` |
| T1 `ui/src/components/sidebar/__tests__/threadApi.appendMessage.test.ts` |

- **TP** (new, written whole): the real ProfileChatTab and `crewScopeFetch`. Doubles: the network, speech output and input, the speech-to-text hub, the voice-activity tap, the conversation controller, the meeting voice, the camera, the meeting view and the workspace rail. These are the module doubles of `ProfileChatTab.bf718.test.tsx:68-106`, with `stopSpeaking` and `stopSpeakingFor` added and the voice-activity tap as in `ProfileChatTab.crewScope.f9.test.tsx`.
- **T1** (existing): T1-E1 rewrites the first case's header assertion so that it reads through `Headers`; it is green on the base and after. T1-E2 appends A1 and A2.
- **Releasing state after a failed assertion:** H4 and H5 each hold one history read and release it in a `finally`; no other case holds a deferred request. Every case that sets `?token=` restores `/` in an `afterEach`, which also runs after a failure. `resetStore` empties both draft maps (`composerDrafts`, which the composer reads, and `chatDrafts`) before and after every case, so no case starts with an earlier case's draft text or error line.

| Case | File | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|---|
| H1 | TP | red | the read's `Authorization` is `null`, expected `Bearer tok-f264` (premise: one history read of the host) |
| H2 | TP | green | (guard: with no token the read carries no header) |
| H3 | TP | green | (guard: an agent's own seeds reach its first send) |
| H4 | TP | red | the peer's first POST history contains the host's recall (premise: one peer read and its answer read; then the host's late answer released and read; one peer POST) |
| H5 | TP | red | the peer's first POST history contains the host's recall (premise: the host's first POST carried it; the peer's read is held) |
| G1 | TP | red | the group POST's `Authorization` is `null`, expected `Bearer tok-f264` (premise: one group POST with `author_id: 'captain'`, `role: 'captain'`) |
| G2 | TP | green | (guard: with no token the group POST carries only `content-type`, and its body fields are those of today) |
| G3 | TP | red | `queryByText(REQUIRED)` is `null`: the line reads "Message not sent. Draft retained for retry." (premise: the failure line shows) |
| G4 | TP | red | `queryByText(UNAVAILABLE)` is `null`: the same line (premise: the failure line shows) |
| G5 | TP | green | (guard: a 500 keeps "Message not sent. Draft retained for retry.", keeps the draft, and its body is not read) |
| A1 | T1 | red | the append's `Authorization` is `null`, expected `Bearer tok-f266` (premise: one call to `/api/threads/t1/messages`) |
| A2 | T1 | green | (guard: with no token the append carries only `content-type`, with the same body) |

Totals: 12 new cases (7 red, 5 green); T1-E1 changes one existing assertion (green on base and after).

**TP (new file `ui/src/components/profile/__tests__/ProfileChatTab.crewScope.f264.test.tsx`):**
```tsx
/** BF-1108 (#2034 F264, F266): the profile chat's history read and its group-thread send carry the page's crew-scope
 *  token; a crew-scope refusal of the group send is named in the draft's error line; a history read seeds only the
 *  agent it was made for. Real ProfileChatTab and crewScopeFetch; doubles at the network, speech, the speech-to-text
 *  hub, the voice-activity tap, the conversation controller, the meeting voice, the camera, the meeting view and the
 *  workspace rail, as in ProfileChatTab.bf718.test.tsx. */
import { act, cleanup, fireEvent, render, screen, waitFor, type RenderResult } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({
  speakResponse: vi.fn(),
  onSpeechEvent: vi.fn(() => () => {}),
  startListening: vi.fn(),
  stopListening: vi.fn(),
  armConversationMode: vi.fn(() => () => {}),
  disarmConversationMode: vi.fn(),
  markAgentReplyComplete: vi.fn(),
  speakMeetingReplies: vi.fn(),
  startCameraStream: vi.fn(async () => undefined),
  stopCameraStream: vi.fn(async () => undefined),
}));

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: mocks.speakResponse,
  stopSpeaking: vi.fn(),
  stopSpeakingFor: vi.fn(),
  stripMarkdownForSpeech: (text: string) => text,
  onSpeechEvent: mocks.onSpeechEvent,
  prewarmTts: vi.fn(),
}));

vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true,
  startListening: mocks.startListening,
  stopListening: mocks.stopListening,
}));

vi.mock('../../../audio/conversationController', () => ({
  armConversationMode: mocks.armConversationMode,
  disarmConversationMode: mocks.disarmConversationMode,
  markAgentReplyComplete: mocks.markAgentReplyComplete,
}));

vi.mock('../../../audio/transformersStt', () => ({
  armTransformersStt: () => () => {},
  disarmTransformersStt: () => {},
  onTransformersTranscript: () => () => {},
  onTransformersTranscribing: () => () => {},
  onTransformersProgress: () => () => {},
}));

vi.mock('../../../audio/voiceActivity', () => ({
  subscribePcm: () => () => {},
}));

vi.mock('../../../audio/useMeetingVoice', () => ({
  useMeetingVoice: () => ({
    speakReplies: mocks.speakMeetingReplies,
    speakingAgentId: null,
  }),
}));

vi.mock('../../../hooks/useCameraStream', () => ({
  startCameraStream: mocks.startCameraStream,
  stopCameraStream: mocks.stopCameraStream,
}));

vi.mock('../MeetingView', () => ({ MeetingView: () => <div data-testid="meeting-view-stub" /> }));

vi.mock('../../workspace/WorkspaceFilesRail', () => ({
  WorkspaceFilesRail: () => <aside data-testid="workspace-files-stub" />,
}));

import { ProfileChatTab } from '../ProfileChatTab';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import type { Agent } from '../../../store/types';

const HOST = 'f264-host';
const PEER = 'f264-peer';
const GROUP = 'f264-group';
const GROUP_URL = `/api/threads/${GROUP}/messages`;
const TOKEN = 'tok-f264';
const TEXT = 'All hands, report.';
const RECALL = 'Earlier: the host recalled the reactor drill.';
const REQUIRED = 'The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.';
const UNAVAILABLE = 'The crew-scope token cannot be read on the vessel. Nothing was sent.';
const NOT_SENT = 'Message not sent. Draft retained for retry.';

type JsonValue = Record<string, unknown>;
type Memory = { role: string; text: string };

/** Each agent's history read in the current case; an agent with none answers `{ memories: [] }` at once. */
let historyFor: Map<string, () => Promise<Response>>;
/** What the group thread's POST answers in the current case. */
let groupAnswer: { status: number; body: JsonValue };
/** The group POST's responses in the current case, in order (G5 reads whether a body was read). */
const groupResponses: Response[] = [];

function answer(status: number, body: JsonValue): Response {
  const serialised = JSON.stringify(body);
  return {
    ok: status >= 200 && status < 300,
    status,
    json: vi.fn(() => Promise.resolve(JSON.parse(serialised))),
    text: () => Promise.resolve(serialised),
  } as unknown as Response;
}

function mkAgent(id: string, callsign: string): Agent {
  return {
    id,
    agentType: 'crew',
    callsign,
    displayName: '',
    pool: 'bridge',
    state: 'active',
    confidence: 1,
    trust: 0.5,
    tier: 'domain',
    isCrew: true,
    position: [0, 0, 0],
    department: 'science',
  } as Agent;
}

function groupThread(): AD791aChatThreadView {
  return {
    id: GROUP,
    title: GROUP,
    participants: ['captain', HOST, PEER],
    created_at: 1,
    last_active_at: 1,
    metadata: {},
  };
}

/** The requests made to `path` with `method`, in order, with their headers read through `Headers`. */
function requests(path: string, method: string): Array<{ init: RequestInit | undefined; headers: Headers }> {
  return vi.mocked(globalThis.fetch).mock.calls
    .filter(([input, init]) => String(input) === path && (init?.method ?? 'GET') === method)
    .map(([, init]) => ({ init, headers: new Headers(init?.headers) }));
}

function historyReads(agentId: string): Array<{ init: RequestInit | undefined; headers: Headers }> {
  return requests(`/api/agent/${agentId}/chat/history`, 'GET');
}

/** The `history` of each chat POST to `agentId`, serialised. */
function sentHistories(agentId: string): string[] {
  return requests(`/api/agent/${agentId}/chat`, 'POST')
    .map(({ init }) => JSON.stringify((JSON.parse(String(init?.body ?? '{}')) as { history?: unknown }).history ?? null));
}

/** Holds `agentId`'s history read until `release` answers it with `memories`. */
function holdHistory(agentId: string): {
  held: () => boolean;
  release: (memories: Memory[]) => void;
  answered: () => Response | null;
} {
  let pending: ((response: Response) => void) | null = null;
  let given: Response | null = null;
  historyFor.set(agentId, () => new Promise<Response>((resolve) => { pending = resolve; }));
  return {
    held: () => pending !== null,
    release: (memories) => {
      const resolve = pending;
      if (resolve === null) return;
      pending = null;
      given = answer(200, { memories });
      resolve(given);
    },
    answered: () => given,
  };
}

/** Answers `agentId`'s history read at once with `memories`; returns that response. */
function answerHistory(agentId: string, memories: Memory[]): Response {
  const response = answer(200, { memories });
  historyFor.set(agentId, () => Promise.resolve(response));
  return response;
}

function resetStore(): void {
  useStore.setState({
    activeProfileAgent: null,
    activeProfileThreadId: null,
    activeThreadId: null,
    agents: new Map(),
    agentConversations: new Map(),
    threadIdByAgent: new Map(),
    chatThreads: new Map(),
    threadMessages: new Map(),
    artifactsByThread: new Map(),
    selectedArtifactId: null,
    meetingChatVisible: true,
    callAudioEnabled: false,
    typingAgent: null,
    voiceEnabled: false,
    chatDrafts: {},
    composerDrafts: new Map(),
  });
}

/** Two crew members with no thread: a 1:1 chat with either is cold. */
function seedAgents(): void {
  localStorage.setItem(`hxi_chat_tts_${HOST}`, '0');
  localStorage.setItem(`hxi_chat_tts_${PEER}`, '0');
  useStore.setState({
    activeProfileAgent: HOST,
    agents: new Map([[HOST, mkAgent(HOST, 'Host')], [PEER, mkAgent(PEER, 'Peer')]]),
  });
}

/** A group thread of the Captain and both crew members. */
function seedGroup(): void {
  seedAgents();
  useStore.setState({
    activeProfileThreadId: GROUP,
    chatThreads: new Map([[GROUP, groupThread()]]),
    threadMessages: new Map([[GROUP, []]]),
  });
}

async function flush(): Promise<void> {
  await act(async () => { for (let i = 0; i < 60; i += 1) await Promise.resolve(); });
}

async function mountCold(agentId: string): Promise<RenderResult> {
  let view!: RenderResult;
  await act(async () => {
    view = render(<ProfileChatTab agentId={agentId} />);
    await Promise.resolve();
  });
  return view;
}

async function switchTo(view: RenderResult, agentId: string): Promise<void> {
  await act(async () => {
    view.rerender(<ProfileChatTab agentId={agentId} />);
    await Promise.resolve();
  });
}

async function mountGroup(): Promise<void> {
  await act(async () => {
    render(<ProfileChatTab agentId={HOST} threadId={GROUP} />);
    await Promise.resolve();
  });
}

function composer(): HTMLInputElement {
  return screen.getByPlaceholderText('Message...') as HTMLInputElement;
}

function sendTyped(text: string): void {
  fireEvent.change(composer(), { target: { value: text } });
  fireEvent.keyDown(composer(), { key: 'Enter' });
}

beforeEach(() => {
  vi.clearAllMocks();
  historyFor = new Map();
  groupAnswer = {
    status: 200,
    body: {
      id: 'srv-captain', thread_id: GROUP, author_id: 'captain', role: 'captain', body: TEXT,
      created_at: 2, metadata: {}, per_agent_replies: [],
    },
  };
  groupResponses.length = 0;
  localStorage.clear();
  resetStore();
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    if (url === '/api/voice/health') {
      return Promise.resolve(answer(200, {
        primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true,
      }));
    }
    const history = /^\/api\/agent\/([^/]+)\/chat\/history$/.exec(url);
    if (history !== null && method === 'GET') {
      const read = historyFor.get(history[1]);
      return read ? read() : Promise.resolve(answer(200, { memories: [] }));
    }
    if (url.endsWith('/profile')) {
      return Promise.resolve(answer(200, { voiceProfile: { voice_name: 'test', pitch: 1, rate: 1, volume: 1 } }));
    }
    if (url === `${GROUP_URL}?limit=200` && method === 'GET') {
      return Promise.resolve(answer(200, { thread_id: GROUP, messages: [] }));
    }
    if (url === `/api/threads/${GROUP}` && method === 'GET') {
      return Promise.resolve(answer(200, groupThread() as unknown as JsonValue));
    }
    if (url === GROUP_URL && method === 'POST') {
      const response = answer(groupAnswer.status, groupAnswer.body);
      groupResponses.push(response);
      return Promise.resolve(response);
    }
    if (/^\/api\/agent\/[^/]+\/chat$/.test(url) && method === 'POST') {
      return Promise.resolve(answer(200, { response: 'Answer.' }));
    }
    return Promise.resolve(answer(200, {}));
  }));
  if (!(Element.prototype as unknown as { scrollIntoView?: unknown }).scrollIntoView) {
    Object.defineProperty(Element.prototype, 'scrollIntoView', {
      configurable: true,
      value: vi.fn(),
    });
  }
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  localStorage.clear();
  resetStore();
  window.history.replaceState({}, '', '/');
});

describe('BF-1108 the history read carries the page\'s crew-scope token and seeds only its own agent', () => {
  it('H1 the history read carries the page token as a bearer', async () => {
    window.history.replaceState({}, '', `/?token=${TOKEN}`);
    seedAgents();
    await mountCold(HOST);

    await waitFor(() => expect(historyReads(HOST)).toHaveLength(1));
    expect(historyReads(HOST)[0].headers.get('Authorization')).toBe(`Bearer ${TOKEN}`);
  });

  it('H2 with no token in the page the history read carries no header', async () => {
    seedAgents();
    await mountCold(HOST);

    await waitFor(() => expect(historyReads(HOST)).toHaveLength(1));
    expect([...historyReads(HOST)[0].headers.keys()]).toEqual([]);
  });

  it('H3 an agent\'s own history seeds its first send', async () => {
    seedAgents();
    const hostAnswer = answerHistory(HOST, [{ role: 'user', text: RECALL }]);
    await mountCold(HOST);
    await waitFor(() => expect(hostAnswer.json).toHaveBeenCalled());
    await flush();

    sendTyped('Host, status?');

    await waitFor(() => expect(sentHistories(HOST)).toHaveLength(1));
    expect(sentHistories(HOST)[0]).toContain(RECALL);
  });

  it('H4 a late answer to the previous agent\'s read does not seed the next agent\'s first send', async () => {
    seedAgents();
    const hostRead = holdHistory(HOST);
    const peerAnswer = answerHistory(PEER, []);
    try {
      const view = await mountCold(HOST);
      await waitFor(() => expect(hostRead.held()).toBe(true));
      await switchTo(view, PEER);
      await waitFor(() => expect(historyReads(PEER)).toHaveLength(1));
      await waitFor(() => expect(peerAnswer.json).toHaveBeenCalled());
      await flush();
      await act(async () => { hostRead.release([{ role: 'user', text: RECALL }]); });
      await flush();
      expect(hostRead.answered()?.json).toHaveBeenCalled();

      sendTyped('Peer, status?');

      await waitFor(() => expect(sentHistories(PEER)).toHaveLength(1));
      expect(sentHistories(PEER)[0]).not.toContain(RECALL);
    } finally {
      hostRead.release([]);
    }
  });

  it('H5 an agent switch drops the previous agent\'s seeds while the next agent\'s read is unanswered', async () => {
    seedAgents();
    const hostAnswer = answerHistory(HOST, [{ role: 'user', text: RECALL }]);
    const peerRead = holdHistory(PEER);
    try {
      const view = await mountCold(HOST);
      await waitFor(() => expect(hostAnswer.json).toHaveBeenCalled());
      await flush();
      sendTyped('Host, status?');
      await waitFor(() => expect(sentHistories(HOST)).toHaveLength(1));
      expect(sentHistories(HOST)[0]).toContain(RECALL);
      await waitFor(() => expect(
        (useStore.getState().agentConversations.get(HOST)?.messages ?? []).some((message) => message.role === 'agent'),
      ).toBe(true));
      await flush();
      await switchTo(view, PEER);
      await waitFor(() => expect(peerRead.held()).toBe(true));

      sendTyped('Peer, status?');

      await waitFor(() => expect(sentHistories(PEER)).toHaveLength(1));
      expect(sentHistories(PEER)[0]).not.toContain(RECALL);
    } finally {
      peerRead.release([]);
    }
  });
});

describe('BF-1108 the group-thread send carries the page\'s crew-scope token; a crew-scope refusal is named in the draft\'s error line', () => {
  it('G1 the group send carries the page token as a bearer', async () => {
    window.history.replaceState({}, '', `/?token=${TOKEN}`);
    seedGroup();
    await mountGroup();

    sendTyped(TEXT);

    await waitFor(() => expect(requests(GROUP_URL, 'POST')).toHaveLength(1));
    const post = requests(GROUP_URL, 'POST')[0];
    expect(JSON.parse(String(post.init?.body))).toMatchObject({ author_id: 'captain', role: 'captain', body: TEXT });
    expect(post.headers.get('Authorization')).toBe(`Bearer ${TOKEN}`);
  });

  it('G2 with no token in the page the group send carries only its Content-Type', async () => {
    seedGroup();
    await mountGroup();

    sendTyped(TEXT);

    await waitFor(() => expect(requests(GROUP_URL, 'POST')).toHaveLength(1));
    const post = requests(GROUP_URL, 'POST')[0];
    expect(JSON.parse(String(post.init?.body))).toMatchObject({
      author_id: 'captain', role: 'captain', body: TEXT, attachment_ids: [],
    });
    expect([...post.headers.keys()]).toEqual(['content-type']);
    expect(post.headers.get('Content-Type')).toBe('application/json');
  });

  it('G3 a crew-scope 401 names what to do in the draft\'s error line and keeps the draft', async () => {
    groupAnswer = { status: 401, body: { detail: 'missing_or_malformed_authorization' } };
    seedGroup();
    await mountGroup();

    sendTyped(TEXT);

    await waitFor(() => expect(screen.queryByText(REQUIRED) ?? screen.queryByText(NOT_SENT)).not.toBeNull());
    expect(requests(GROUP_URL, 'POST')).toHaveLength(1);
    expect(screen.queryByText(REQUIRED)).not.toBeNull();
    expect(screen.queryByText(NOT_SENT)).toBeNull();
    expect(composer().value).toBe(TEXT);
    expect((useStore.getState().threadMessages.get(GROUP) ?? []).filter((message) => message.optimistic)).toEqual([]);
  });

  it('G4 a 403 crew_scope_token_unavailable says the token cannot be read', async () => {
    groupAnswer = { status: 403, body: { detail: 'crew_scope_token_unavailable' } };
    seedGroup();
    await mountGroup();

    sendTyped(TEXT);

    await waitFor(() => expect(screen.queryByText(UNAVAILABLE) ?? screen.queryByText(NOT_SENT)).not.toBeNull());
    expect(screen.queryByText(UNAVAILABLE)).not.toBeNull();
    expect(screen.queryByText(NOT_SENT)).toBeNull();
    expect(composer().value).toBe(TEXT);
  });

  it('G5 a 500 keeps the existing failure line and the draft, and its body is not read', async () => {
    groupAnswer = { status: 500, body: { detail: 'internal_error' } };
    seedGroup();
    await mountGroup();

    sendTyped(TEXT);

    await waitFor(() => expect(screen.queryByText(NOT_SENT)).not.toBeNull());
    expect(groupResponses).toHaveLength(1);
    expect(groupResponses[0].json).not.toHaveBeenCalled();
    expect(composer().value).toBe(TEXT);
  });
});
```

### 4.1 `ui/src/components/sidebar/__tests__/threadApi.appendMessage.test.ts`

**T1-E1** (the first case's header assertion, `:36-42`)

SEARCH:
```ts
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/threads/t1/messages',
      expect.objectContaining({
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
      }),
    );
```
REPLACE:
```ts
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/threads/t1/messages',
      expect.objectContaining({ method: 'POST' }),
    );
    // BF-1108: read through `Headers`, so the assertion holds for a plain object and for a `Headers` instance.
    expect(new Headers((fetchMock.mock.calls[0][1] as RequestInit).headers).get('Content-Type')).toBe('application/json');
```

**T1-E2** (A1 and A2, appended at the end, `:77-80`)

SEARCH:
```ts
    const body = String((fetchMock.mock.calls[0][1] as { body: string }).body);
    expect(body).not.toMatch(/\p{Extended_Pictographic}/u);
  });
});
```
REPLACE:
```ts
    const body = String((fetchMock.mock.calls[0][1] as { body: string }).body);
    expect(body).not.toMatch(/\p{Extended_Pictographic}/u);
  });
});

describe('BF-1108 (#2034 F266) -- appendMessage carries the page\'s crew-scope token', () => {
  afterEach(() => { window.history.replaceState({}, '', '/'); });

  it('A1 the append carries the page token as a bearer', async () => {
    window.history.replaceState({}, '', '/?token=tok-f266');
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: () => Promise.resolve(sampleMessage) });
    vi.stubGlobal('fetch', fetchMock);

    await appendMessage('t1', { author_id: 'system', role: 'system', body: 'x' });

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0][0]).toBe('/api/threads/t1/messages');
    expect(new Headers((fetchMock.mock.calls[0][1] as RequestInit).headers).get('Authorization')).toBe('Bearer tok-f266');
  });

  it('A2 with no token in the page the append carries only its Content-Type', async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: () => Promise.resolve(sampleMessage) });
    vi.stubGlobal('fetch', fetchMock);

    await appendMessage('t1', { author_id: 'system', role: 'system', body: 'x' });

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const init = fetchMock.mock.calls[0][1] as RequestInit;
    expect([...new Headers(init.headers).keys()]).toEqual(['content-type']);
    expect(JSON.parse(String(init.body))).toEqual({ author_id: 'system', role: 'system', body: 'x' });
  });
});
```

## 5. Enumeration (for the reviewer)

- **UI callers of the two routes** (Absence 1): the history read, `ProfileChatTab.tsx:1669` only. `POST /api/threads/{id}/messages`: `ProfileChatTab.tsx:2111` and `threadApi.ts:758`. `appendMessage`'s one production caller is `GroupChatHeader.tsx:121` (Absence 2).
- **`crewScopeFetch`'s production importers after this change:** `conversationController.ts:72`, `ttsPlaybackSignal.ts:4`, `hearingApi.ts:6`, `ProfileChatTab.tsx:12`, `lessonsApi.ts:7`, `WardRoomThreadDetail.tsx:10`, `useFaultReports.ts:6`, plus `threadApi.ts` (AP-E1). No test mocks the module (Absence 3).
- **Writers of `seedMemories`:** the declaration `:743`, the read's answer and its cleanup (PC-E2); its reader is `sendText` (`:2007`) (Absence 7).
- **Readers as text:**
  - `ProfileChatTab.tsx?raw`: `voice.balancedEnd:20`, `ProfileChatTab.a2ui:26`, `.ad1062:10`, `.ad1075:6`, `.audioControl:82` (patterns `:1067-1068`), `.threadTranscript:28` (no emoji `:541`; strings `:549-605`), `.voicewave:12`. None matches a changed line (Absence 10); the text of §3 is ASCII.
  - `threadApi.ts?raw`: `threadTranscript:32` (no emoji) and `callLive.bf1027.test.ts:14`. Its census (`:490-508`) selects exported functions whose answer is a thread view; `appendMessage` answers `Record<string, unknown> | null`, and AP-E1 adds no `export`.
  - `singleEntry.guard.ad1308.test.ts:9-11` globs production files for the `open*` initializer names, which §3 does not write.
- **Tests that read these requests' init:** `threadApi.appendMessage.test.ts:36-42` (rewritten by T1-E1); `ProfileChatTab.audioControl.test.tsx:1047-1048` matches URL and method only; `ProfileChatTab.groupsend.test.tsx:137` routes by URL and method and reads only the body (`:155`) (Absence 4).
- **Mirror test:** `ProfileChatTab.groupsend.test.tsx:42-78` holds its own copy of the old request (§9).

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in its file at stage `final`.
- The baseline passes first, and the file is restored after every row.
- Each row runs only the test file of its killer (TP for `pct`, T1 for `api`).
- Record the base tree and the sha256 of each mutated file; this is the campaign of record.

**Files:** `pct` = `ProfileChatTab.tsx`; `api` = `threadApi.ts`.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| R1 | pct | ``    crewScopeFetch(`/api/agent/${agentId}/chat/history`)`` | ``    fetch(`/api/agent/${agentId}/chat/history`)`` | H1 |
| R2 | pct | `    let seedReadLive = true;` | `    let seedReadLive = false;` | H3 |
| R3 | pct | `      seedReadLive = false;` | (empty) | H4 |
| R4 | pct | `      setSeedMemories([]);` | (empty) | H5 |
| R5 | pct | ``          const res = await jsonPost(`/api/threads/${groupThreadId}/messages`, {`` | ``          const res = await ((url: string, payload: unknown) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }))(`/api/threads/${groupThreadId}/messages`, {`` | G1 |
| R6 | pct | `            const groupRefusal = [401, 403].includes(res.status) ? crewScopeRefusal(res.status, await readJson(res)) : null;` | `            const groupRefusal = [401].includes(res.status) ? crewScopeRefusal(res.status, await readJson(res)) : null;` | G4 |
| R7 | pct | `            const groupRefusal = [401, 403].includes(res.status) ? crewScopeRefusal(res.status, await readJson(res)) : null;` | `            const groupRefusal = res.status >= 400 ? crewScopeRefusal(res.status, await readJson(res)) : null;` | G5 |
| R8 | pct | `              error: groupRefusal ?? (pendingAttachments.length > 0` | `              error: (pendingAttachments.length > 0` | G3 |
| R9 | api | ``    const res = await jsonPost(`/api/threads/${encodeURIComponent(threadId)}/messages`, body); // BF-1108 (#2034 F266): the page's crew-scope token`` | ``    const res = await ((url: string, payload: unknown) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }))(`/api/threads/${encodeURIComponent(threadId)}/messages`, body);`` | A1 |

- Totals: 9 rows (8 pct, 1 api). R6 and R7 each mutate the same line from stage `final`, so they do not interact.
- **No row for the cleanup as a whole:** R3 and R4 remove its two statements one at a time.
- **No row for AP-E1 and PC-E1:** imports; a missing import fails every case of the file at load.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB; never `ConsultedEvidence.test.tsx` or `IntentSurface.bf812.test.tsx`)

**Run M1 (2 files):** TP, `src/components/sidebar/__tests__/threadApi.appendMessage.test.ts`.

**Run A (12 files):**
- `src/components/profile/__tests__/ProfileChatTab.crewScope.f264.test.tsx`
- `src/components/sidebar/__tests__/threadApi.appendMessage.test.ts`
- `src/components/profile/__tests__/ProfileChatTab.groupsend.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.groupReplyIdentity.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.issue1340.groupUnmount.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.crewScope.f9.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.bf718.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.threadTranscript.test.tsx`
- `src/store/__tests__/callLive.bf1027.test.ts`
- `src/components/profile/__tests__/GroupChatHeader.transcript.test.tsx`
- `src/components/profile/__tests__/GroupChatHeader.meeting.test.tsx`

**Run B (12 files):**
- `src/audio/__tests__/voice.balancedEnd.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.a2ui.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.ad1062.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.ad1075.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.voicewave.test.tsx`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`
- `src/__tests__/ProfileChatTab.test.tsx`
- `src/__tests__/ProfileChatTab.bf292.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.callGreeting.bf1023.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.pressLease.bf1107.test.tsx`
- `src/components/sidebar/__tests__/threadApi.meeting.test.ts`

**Run C (8 files):**
- `src/components/sidebar/__tests__/threadApi.listMessages.test.ts`
- `src/components/sidebar/__tests__/threadApi.agentThread.test.ts`
- `src/components/sidebar/__tests__/threadApi.crewSession.test.ts`
- `src/components/sidebar/__tests__/threadApi.participants.test.ts`
- `src/components/sidebar/__tests__/threadApi.presence.ad1308s3d.test.ts`
- `src/components/profile/__tests__/GroupChatHeader.test.tsx`
- `src/components/profile/__tests__/GroupChatHeader.a11y.test.tsx`
- `src/components/profile/__tests__/innerLayers.focusReturn.ad1308s3a.test.tsx`

No `tsc` while a gate runs.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's, then §3's | From the saved prompt, on the base: write TP (its id begins with the key TP of §4's table) and apply T1-E1 and T1-E2 (stage `tests`), then PC-E1 to PC-E4, AP-E1 and AP-E2 (stage `final`). Each SEARCH must match once on the working-tree (CRLF) form; check each §6 `old` once in stage `final`. Type-check the emitted files in a scratch tree (`tsc_oracle.ps1`) before M1. | the base tree; the sha256 of each stage's emitted files |
| M1 | Builder | TP, T1-E1, T1-E2 | Write and apply them on the base; run Run M1. §4's table must hold (7 red at the named assertions, 5 green, T1's four existing cases green); a departure is a hard stop | each case's result and its first failing assertion; the two test files' sha256 against stage `tests` |
| M2 | Builder | PC-E1 to PC-E4, AP-E1, AP-E2 | Runs A, B, C: all green | each run's counts and warning lines; the two production files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 (the runner's dry run first) | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - No `git stash`; stage by path.
  - If H1, H2, H4, H5, G1 to G5 or A1 fails at its premise rather than at the assertion §4 names, stop and report: that is a harness finding for the Architect, not a red case. Premises: one read, the peer's answer read before the host's late answer is released and then that late answer read, the host's POST carrying the recall, the peer's read held, one group POST with the Captain's body, the failure line shown, one append.
- **Re-runs:** if a mutated file's sha256 changes after the campaign, rerun that file's rows; if a named killer changes, rerun the rows it kills. If a review round changes a block, emit the oracle again before the Builder applies it.

## 8. What does not change

- **The routes and the server:** the main lane adds `Depends(require_crew_scope)` after this merges (§11 step 6's text).
- **The history read's answer handling:** a body with no `memories` seeds nothing; a rejection is swallowed (AD-430b "Non-critical"). Nothing is shown for the read.
- **The group send's other paths:** the optimistic row, the draft restore, the typing indicator, the success path, the 422 path (`ProfileChatTab.groupsend.test.tsx:96`) and the `catch`.
- **`appendMessage`'s answer handling:** `null` on any answer that is not OK or on a rejection; the meeting still ends (AD-923).
- **`crewScopeFetch.ts`**, BF-1102's notice and the chat send.
- **Visible text:** one existing line can now hold a longer text (§2 item 6); nothing is added.

## 9. Follow-ups

**Settled here:** #2034 F264 (the UI half); #2034 F266 for `POST /api/threads/{id}/messages` (the UI half). F264 and F266 stay open.

**Next (wave 9, the HXI lane):** `POST /api/wardroom/threads/{id}/posts`:
- `WardRoomThreadDetail.tsx:98` (`postCaptain`, called at `:110`, `:161`, `:173`) and `:162`;
- `WardRoomPostItem.tsx:19` (the nested reply; not named in F266);
- a refused channel reply or nested reply is silent today and clears its text.

**Considered, deferred (the orchestrator files each on #2034 after the merge, after a duplicate search):**
- **Start Work sends no token to a gated route:** `POST /api/threads/{id}/start-work` declares `require_crew_scope` (`threads.py:266-270`), and `todosApi.ts:104-111` posts with `Content-Type` only. The route refuses it whenever `require_crew_scope` refuses a request that carries no token (§11 step 6's answers).
- **`wardroom.py` gates no write route:** besides F266's posts, thread creation (`wardroom.py:277`; UI `WardRoomThreadList.tsx:21-30`, `author_id: 'captain'`) and the endorsements (`:366`, `:380`; UI `WardRoomEndorsement.tsx:19`, `voter_id: 'captain'`) take a Captain identity from the client. The main lane decides; the UI sites would join wave 9.

**Stated limits (not deferred):**
- A history read refused while a later send to the same agent is accepted (the vessel's token, or BF-908's lock, changed between the two requests) leaves that send without its seeds, and nothing is shown.
- A refused meeting-end marker: the meeting ends without it, as for any failure of the append (AD-923); nothing is shown.
- The group send's error line belongs to its thread's draft. A late refusal of an older group send writes into that draft, as any failure does today.
- The mirror test `ProfileChatTab.groupsend.test.tsx:42-78` keeps its copy of the old request.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1108 (#2034 F264, F266 in part), UI only. `ProfileChatTab`'s history read (`GET /api/agent/{id}/chat/history`) goes through `crewScopeFetch`, and a read seeds only the agent it was made for. The group-thread send and `threadApi.appendMessage` (`POST /api/threads/{id}/messages`) post through `jsonPost`. A crew-scope refusal of the group send replaces the text of the draft's existing error line. Contract: `prompts/bf-1108-history-read-and-thread-messages-send-crew-scope-token.md`, section 2.
>
> **Verify these properties:**
> 1. Each of the three requests carries `Authorization: Bearer <t>` exactly when the page address has `?token=<t>`. Otherwise it carries the headers of today (none for the read; `content-type` for the two posts). Method and body are unchanged (H1, H2, G1, G2, A1, A2).
> 2. The read's answer is applied only while the effect that made it is current. The cleanup clears the flag and empties the seeds, so after an agent change neither the earlier agent's seeds nor a late answer to its read reach the next agent's first send (H4, H5), and an agent's own seeds still reach its first send (H3).
> 3. On a group send that is not OK, the body is read only for a 401 or 403 (G5). The error line holds `crewScopeRefusal`'s text when it matches (G3, G4) and the existing text otherwise (G5, `ProfileChatTab.groupsend.test.tsx:96`). The draft and the optimistic-row removal are unchanged (G3, G5).
> 4. `appendMessage` returns `null` on any answer that is not OK, as before (`threadApi.appendMessage.test.ts:61-64`).
> 5. Each new case asserts its premise first and its title starts with its case id. H4 and H5 release their held read in a `finally`. Every case that sets `?token=` restores `/` in an `afterEach`.
> 6. The comments added in §3 state only what the code does.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; in this order)

**Before step 3:** `grep -c -F "### BF-1108 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's results, the run counts, the campaign of record, §12's browser run and any departures.
2. **`PROGRESS.md`:** a new top entry dated with the host's local date. The heading's first 120 characters must not contain the word `open`. The heading: `**BF-1108 (<date>), #2034 F264 and F266 -- the profile chat's history read and the HXI's thread-message posts carry the page's crew-scope token, and a refused group send says what to do.**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; the Captain rebuilds `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - **The Captain sees** (§12);
   - "the UI half of F264, and of F266 for the thread-message route; the Ward Room's posts are the next HXI change; the routes' `Depends(require_crew_scope)` is the main lane's";
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1108 -- the profile chat's history read and the HXI's thread-message posts send the page's crew-scope token (`<date>`, #2034 F264, F266)
   - **The rule.** The history read (GET /api/agent/{id}/chat/history) goes through crewScopeFetch; the group-thread send and threadApi.appendMessage (POST /api/threads/{id}/messages) go through jsonPost. Each carries Authorization: Bearer <t> when the page address has ?token=<t>, and the headers of today otherwise. A history read applies its answer only while the effect that made it is current, and its cleanup empties the seeds. On a group send that is not OK, only a 401 or 403 body is read; a crew-scope refusal (crewScopeRefusal) replaces the text of the draft's error line.
   - **Why.** #2034 F264 and F266: the routes take no crew scope today; the UI must send the token before the main lane gates them. A history answer could also seed another agent's first send, because the view is not remounted across agents.
   - **Not covered.** The routes (main lane); the Ward Room's posts route (the next HXI change); a refused meeting-end marker (AD-923, not shown); a history read refused while a later send is accepted.
   - **Rejected.** BF-1102's notice strip for the group send (it repeats the draft's error line); a notice for a refused read; seeds kept per agent in state; reading the body of every answer that is not OK.
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`:** no row. The change is UI plumbing and no row was examined.
6. **#2034, after the merge (the orchestrator owns GitHub; #2034 stays open).**
   - Post: `UI half of F264, and of F266 for POST /api/threads/{id}/messages, done by BF-1108 in pull request #<n> (merge commit <sha>, <date>). The Ward Room's posts route is the next HXI change. Contract: prompts/bf-1108-history-read-and-thread-messages-send-crew-scope-token.md.`
   - Post this for the main lane, filled in:

     > HXI lane. BF-1108 is merged (PR #<n>, merge commit <sha>). **What the UI sends:** `GET /api/agent/{agent_id}/chat/history` (`ProfileChatTab.tsx`) and `POST /api/threads/{thread_id}/messages` (the group send, `ProfileChatTab.tsx`; the meeting-end marker, `threadApi.ts` `appendMessage`) send `Authorization: Bearer <t>` when the HXI page address carries `?token=<t>`, and no Authorization header otherwise. Requests are same-origin, with `redirect: 'error'` and `cache: 'no-store'`, and no `?token=` goes on the request URL. **What it expects:** `require_crew_scope`'s answers, 401 `{"detail":"missing_or_malformed_authorization"}`, 401 `{"detail":"invalid_token"}`, 403 `{"detail":"crew_scope_token_unavailable"}` (`auth.py:53`, `:68`, `:72`), matched on status and code together. Any other answer keeps its current handling, so put `Depends(require_crew_scope)` ahead of the handler and leave the handler's own 4xx (422 and others) unchanged. **What the UI does on a refusal:** the history read seeds nothing and shows nothing; the group send keeps the draft and names the refusal in its error line; the marker is skipped and the meeting ends (AD-923). **Order:** gate `chat/history` in the same change as, or after, `POST /api/agent/{agent_id}/chat` (F9). Gated before it, a page without the token is refused at the read, with nothing shown, while its 1:1 sends are still answered without their earlier context. `threads/{thread_id}/messages` can be gated any time after this merge. **Do not gate `POST /api/wardroom/threads/{thread_id}/posts` until the next HXI change merges** (its three UI sites send no token yet). Gate it with F9's route or after it: the Ward Room DM posts both thread entries only after an accepted chat answer, and with the posts gated but not the chat, both entries would be dropped with nothing shown. **With no crew-scope token resolved:** a pass-through (`auth.py:54-56`), for example on a host with no secure keyring backend, except under BF-908's lock, checked first (`auth.py:52-53`): 403 while the keyring step is `UNREAD` or `UNAVAILABLE` and `auth.crew_scope_token` is empty (`crew_scope.py:73`, `:344-350`). **Consumers to check:** backend tests that post to these routes with a token configured; the desktop shell opens the HXI without `?token=`, so name it in your PR. **Same class, not in F266:** `wardroom.py` gates no write route; thread creation (`:277`) and the endorsements (`:366`, `:380`) also take a Captain identity from the client.
   - File §9's two deferrals as new items, numbered after #2034's highest item id, after a duplicate search.
7. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
8. **One documents commit,** staged by path. Verify that `gen_ad_ledger.py --check` exits 0 and `grep -c -F "### BF-1108 -- " DECISIONS.md` prints 1.

## 12. PR text rules and the live check

**Title:** `HXI chat: the profile chat's history read and the thread-message posts carry the crew-scope token from the page address` (no `AD-` or `BF-`, and none of close, fix or resolve).

**Body:**
- UI only. The Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- Decided by the Architect:
  - the history read goes through `crewScopeFetch`, and a read seeds only the agent it was made for;
  - the group send and the meeting-end marker post through `jsonPost`;
  - a crew-scope refusal of the group send is named in the draft's existing error line (section 2).
- The order of work: the UI half of #2034 F264, and of F266 for the thread-message route. The main lane gates the routes after this merges; the Ward Room's posts route waits for the next HXI change.
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check below.
- Follow-ups: section 9.
- `Refs #2034`, with no closing word. It closes no issue.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers. **Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing; run the same pattern over the title and the body.

**What a person can observe.** Until the main lane's route change, only the request headers (the routes do not yet check the token). The refusal line shows only after the main lane gates `POST /api/threads/{id}/messages`, when that route refuses the send (§11 step 6's `require_crew_scope` answers). The seed rule (H4, H5) is not visible.

**The live check (the Captain's actions, after the merge; optional).**

Prerequisites, all of them:
1. In `D:\ProbOS`, pull `main`, run `cd ui; npm run build`, then hard-refresh the HXI (Ctrl+Shift+R). No vessel restart.
2. Chrome or Edge, with developer tools (F12) open on the Network tab.
3. A group chat with two or more crew members (open one from Chats, or start one there with two crew members).

Steps:
1. Open the HXI with `?token=<the vessel's crew-scope token>` added to its address (if the vessel has none, use `tok-f264`). Open Ezri's profile chat. Expected: the request named `history` shows the request header `Authorization: Bearer <what you typed>`.
2. In the group chat, send a message. Expected: the request named `messages` (method POST) shows the same header, and the crew answer as usual.
3. Open the HXI without `?token=` and repeat steps 1 and 2. Expected: neither request has an `Authorization` header, and the crew answer as usual.
4. Paste what each step showed on #2034, labelled by step.

| Result | Decision |
|---|---|
| Steps 1 to 3 as expected | the requests carry the header as section 2 says; acceptance is section 13 |
| Step 1 or 2: no `Authorization` header with `?token=` | defect |
| Step 3: an `Authorization` header | defect |
| Any step: no answer | check the vessel first; the routes do not check the token until the main lane's change |

**What the Captain cannot see:** the refusal line (it needs the main lane's change; §11 step 6 lists when that route refuses), the seed rule across an agent switch (H4, H5), and the marker's header (it is sent only when a meeting ends).

**Without the Captain:** the orchestrator can run Playwright against the worktree on the vite dev server (`npx vite --host 127.0.0.1 --port <a free port>`, where `window.__store` exists), with the stubs and socket routes of BF-1102's section 12 recipe (`prompts/bf-1102-dm-posts-send-crew-scope-token.md`), plus:
- `GET **/api/agent/*/chat/history`: 200 `{memories: []}` when `authorization` is `Bearer tok-f264`, otherwise 401 `{detail: 'missing_or_malformed_authorization'}`;
- `POST **/api/threads/*/messages`: 200 `{id, thread_id, author_id: 'captain', role: 'captain', body, created_at, metadata, per_agent_replies: []}` (with `metadata` echoed from the request) when `authorization` is `Bearer tok-f264`, otherwise 401 as above;
- `GET **/api/threads/*/messages*`: `{thread_id, messages: []}`; `GET **/api/threads/*`: the group thread (participants the Captain and two crew).

Setup: seed the store with the two crew agents and the group thread, then call `__store.getState().openGroupChatThread(<host id>, <thread id>)` after dismissing the welcome overlay. Assertions:
1. Opened with `?token=tok-f264`: the history GET and the group POST each carry `authorization: Bearer tok-f264`; no error line shows.
2. Opened without a token: the history GET has no `authorization`; a group send shows "The vessel requires its crew-scope token: open the HXI with it. Nothing was sent." in the composer strip, the composer keeps the text, and "Message not sent." does not show.
3. At 1280 x 720 and 390 x 844 while the line shows: record the error span's bounding box and the number of lines (its height divided by its computed line height), and assert that the strip's `scrollWidth` does not exceed its `clientWidth`.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists `ProfileChatTab.tsx`, `threadApi.ts`, TP, T1, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
3. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1108 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750) §2.3 and §5.3: the URI query form "SHOULD NOT be used unless it is impossible to transport the access token in the Authorization request header field", and bearer tokens should not be passed in page URLs. **Absorbed:** each fetch here sends the header only. **Considered, deferred:** the page's own `?token=` (#2034 F267) and the sockets, which can only use the query (#2034 F265).
- [React, Synchronizing with Effects: Fetching data](https://react.dev/learn/synchronizing-with-effects): an `ignore` flag set by the cleanup, so that "the 'Alice' response is ignored even if it arrives after 'Bob'". **Absorbed** as `seedReadLive`; **adapted:** the cleanup also empties the seeds, because a seed already set for A must not wait for B's answer.
- Internal: AD-430b (the seeds), AD-722b-1 (`require_crew_scope`), BF-908 (the keyring lock), AD-1378 (`crewScopeFetch`), BF-1102 (`crewScopeRefusal`, the order of work), AD-917 and AD-914 (the group send), AD-923 (the marker).
- `docs/research/reference-projects.md`: not examined; this is UI plumbing with no outside project to review.
- Blind spots settled:
  - the cross-agent seed leak (H4, H5);
  - a second UI site of the thread route that F266 does not name (`appendMessage`, A1);
  - a 403 that is not a crew-scope refusal keeps the existing line (`crewScopeRefusal` keys on the code; U2 of BF-1102);
  - a 5xx body is not read (G5).
- Blind spots for the main lane: §11 step 6's order and the BF-908 lock; the Ward Room's posts route waits.

## 15. Verified Against Codebase (2026-12-22 at HEAD `a3cb2a24d7a51154da4eb4283747937496a15269`)

```
git log --oneline -3   (a3cb2a24d BF-1107 M2; 441b43e80 BF-1107 M1; 271f3c934 BF-1107 prompt)
git diff --stat origin/main HEAD -- ui/src   (conversationController.ts, speechRecognitionArbiter.ts, ProfileChatTab.tsx +25, pressLease.bf1107 test)
git ls-tree HEAD
  a86bf78fe5556d1234444136f12516994b270080 ui/src/components/profile/ProfileChatTab.tsx   (origin/main: 0d44effe72a9875e845f627200064b04d9519a19)
  d9befc01345f61f75ac08a5dcbfe0f85aefb4078 ui/src/components/sidebar/threadApi.ts   (same on origin/main)
  d75dd25b1f68468371eaab313ce03b6ca4adae3e ui/src/components/sidebar/__tests__/threadApi.appendMessage.test.ts   (same on origin/main)
  e1a5550d4f95c19b17756ff3cd37a48cb1e4157c ui/src/utils/crewScopeFetch.ts
git log 52a97a8fcd17041576f0e67f6061c8cd8b1da46b --since=2026-12-19 --format="%h %s" -- ui/src/components/profile/ProfileChatTab.tsx ui/src/components/sidebar/threadApi.ts ui/src/components/wardroom ui/src/utils/crewScopeFetch.ts
  (11 commits: 5709ee4e6, c81151f6c, 74b573f8c BF-1102's round 3, 2 and 1 repairs; 219e28f9f BF-1102 M2; 49ef2fecb BF-1102 M1; 43fb3534d BF-1091 C2; cc24fe4a8 BF-1025 2b-4 M2; fc278ab36 BF-1025 2b-2 M2; 4c2ec981d the BF-1090 merge; 61e536137 BF-1025 2b-1 R1; 94756f53e BF-1025 2b-1 M2; 52a97a8fc is the parent of 271f3c934, so all are in this tree)
crewScopeFetch.ts (Read, whole): 5-7 pageToken; 11-16 crewScopeFetch; 18-24 jsonPost; 27-33 readJson; 64-70 crewScopeRefusal
ProfileChatTab.tsx (Read/Grep at HEAD)
  1 useEffect imported; 8-10 voice imports (speakResponse, stripMarkdownForSpeech, flushSpeechQueue, stopSpeaking, stopSpeakingFor);
  11-13 the PC-E1 SEARCH; 18-23 BF-1107's arbiter import; 38-44 conversationController imports; 50 onSpeechEvent;
  51-56 transformersStt imports; 62 subscribePcm
  743 seedMemories state; 1448, 1970 requestAgentId = agentId; 1667-1673 the PC-E2 SEARCH
  1986-1989 setInput(''), BF-1102's attempt; 1998-2007 history and fullHistory; 2299 history: fullHistory
  2034-2035 the progress-thread branch only with event_correlation_enabled; 2069-2075 the group branch (>= 2 crew participants)
  2079-2088 the optimistic row; 2108-2110 the min_length comment; 2111-2124 the PC-E3 SEARCH; 2125-2138 the failure path
    (2135-2138 the PC-E4 SEARCH); 2140-2144 success; 2264-2271 catch '(communication error)'
  456 attachError = composerDraft?.error; 466-468 setAttachError; 3068-3075 the strip (flexWrap, fontSize 11); 3099-3101 the error span
  3253 placeholder="Message..."; 2789 Enter without Shift sends
threadApi.ts (Read/Grep): 24-27 imports; 104-108 the private token reader; 745-768 appendMessage (757-763 the AP-E2 SEARCH)
threadApi.appendMessage.test.ts (Read, whole 81 lines): 6 imports afterEach; 9-12 afterEach; 14-19 sampleMessage; 36-42 the T1-E1 SEARCH; 61-64 null on !ok; 77-80 the T1-E2 SEARCH
GroupChatHeader.tsx (Read): 12 the import; 112-113 honest-degrade; 121-126 the marker append
routers: agents.py 2966-2967 agent_chat (no crew scope), 3966-3989 chat history (none), 1998-2002 and 2027-2033 (crew scope);
  threads.py 266-270 start-work (crew scope), 457-462 append_message (none); wardroom.py 331-332 create_post (none), writes at 255, 277, 317, 331, 366, 380, 394, 459;
  auth.py 31-72 require_crew_scope (52-53, 55-56, 66-69, 71-72), 88-110 verify_ws_token
useStore.ts: 710 threadMessages Map<string, AgentProfileMessage[]>; 742 wardRoomView; 820 composerDrafts ReadonlyMap<string, ComposerDraft>, 1948 its initial new Map(), 1949-1957 updateComposerDraft (ProfileChatTab.tsx 453 reads it for the composer; 2128 the failure path writes it through updateComposerDraft(composerOwner, ...)); 879, 2060 openGroupChatThread; types.ts 476 optimistic?
test precedents (Read): ProfileChatTab.bf718.test.tsx 45-106 mocks, 132-140 response, 245-258 mount, 283-287 sendTyped, 289-307 hooks;
  ProfileChatTab.crewScope.f9.test.tsx 1-12 header and hoisted, 530-538 response double cast through unknown (BF-1102 T2), 597-615 resetStore;
  ProfileChatTab.groupsend.test.tsx 1-180 (42-78 the mirror; 96 the 422 case; 103-106 the thread; 134-145 the network; 165 the line)
WardRoomThreadDetail.tsx (Read): 76, 93-181, 339-381; WardRoomPostItem.tsx (Read, whole); WardRoomThreadList.tsx 18-33; todosApi.ts 100-114
useConsultedTrace.ts 78-94 fetchWithAuth (92 drops init.headers with a token); resourceState.ts 109 fetchImpl(url, { signal })
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py   (2026-12-22): CEILING AD-1433; NEXT AD-1434 (unused: this is a BF)
git log --all --format=%s | grep -o -E "BF-11[0-9][0-9]" | sort -u   (BF-1102, BF-1103, BF-1104, BF-1107)
gh issue list --state all --search "BF-1105 OR BF-1106 OR BF-1108 OR BF-1109 OR BF-1110 in:title"   (#2230 BF-1105, #2231 BF-1106; no BF-1108 to BF-1110)
git log --all --format= --name-only -- "prompts/bf-11*"   (bf-1100 to bf-1105, bf-1107)
git branch --list -a "*bf-11*"   (bf-1100 to bf-1105, bf-1107)
Grep "BF-11(0[5-9]|1[0-9])\b" PROGRESS.md, roadmap.md, DECISIONS.md   (no matches)
```

### Absence Verified (2026-12-22, HEAD `a3cb2a24d`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | The UI reaches the history route and the thread-message POST only from the sites §1 names | Grep `api/threads` and Grep `api/wardroom` in `ui/src`, excluding `__tests__`; Grep ``/messages['"`]\|/posts['"`]\|chat/history\|['"`]/posts\|['"`]/messages\|history['"`]`` in `ui/src`, excluding `__tests__` and `*.test.*` | history: `ProfileChatTab.tsx:1669`. Thread-message POST: `ProfileChatTab.tsx:2111`, `threadApi.ts:758`; `threadApi.ts:807`, `:848` are `GET ...?limit=`; `conversationController.ts:120`, `ProfileChatTab.tsx:2064` are comments. Ward Room posts: `WardRoomThreadDetail.tsx:98`, `:162`, `WardRoomPostItem.tsx:19`. The rest: other paths, labels, `localStorage` keys | yes |
| 2 | `appendMessage` has one production caller | Grep `\bappendMessage\b` in `ui/src` | `GroupChatHeader.tsx:12`, `:121`; `threadApi.ts:753`; the rest are tests and mocks | yes |
| 3 | No test mocks `crewScopeFetch` | Grep `crewScopeFetch` in `ui/src` | seven production importers, `crewScopeFetch.test.ts`, `crewScopeFetch.refusal.f9.test.ts`, a comment in `ProfileChatTab.crewScope.f9.test.tsx:2`; no `vi.mock` | yes |
| 4 | No test asserts the history read's or the group POST's init, and `appendMessage`'s test pins plain headers | Grep `toHaveBeenCalledWith\([^)]*(chat/history\|/messages`\|/messages')\|chat/history'\)\|calledWith.*chat/history` in `ui/src`; Grep `\]\.headers\|\?\.headers\|init\.headers\|\.headers\b.*toEqual\|objectContaining\(\{\s*method: 'POST',\s*headers` in test files; Read `threadApi.appendMessage.test.ts` whole | first Grep: only `endsWith('/chat/history')` stub lines (47 lines in 36 files); second: other routes only (BridgeNotifications, ServiceRecord, ToolCertifications, CapabilityPanel, ProfileHealth, settings, ttsPlaybackSignal, hearingApi, LessonRecordings, BridgeFaults) and BF-1102's crewScope tests; the Read: `:36-42` pins `headers: { 'Content-Type': 'application/json' }` | yes |
| 5 | Apart from this change's TP, no UI test (`ui/src`, `ui/e2e`) answers a thread-message request with 401 or 403 (run at `b694c99aa`) | (a) Grep ``threads/[^'"`]*/messages\|/messages`` in `ui/src` (glob `**/__tests__/**`) and in `ui/e2e`, files; (b) Grep `\b40[13]\b`, and Grep `Unauthori[sz]ed\|Forbidden\|missing_or_malformed\|invalid_token\|crew_scope_token_unavailable`, in the same trees, files; the files in both (a) and (b) | (a) 24 files in `ui/src`, 14 in `ui/e2e`. In both: TP (this change's G3, G4); `ProfileChatTab.crewScope.f9.test.tsx` (BF-1102: its 401 and 403 answer the 1:1 chat route, `:326`, `:341`, `:386`, `:421`, `:455`, `:460`, `:515`; its one `/messages` line, `:158`, is the GET of the thread's list); `ui/e2e/consulted-evidence.spec.ts` (its `/messages` lines `:299`, `:470` are GET reads; its 401 is the `/api/traces/` read, `:624-638`). No other file is in both | yes |
| 6 | No test seeds non-empty memories | Grep `memories: \[\{\|memories: \[ \{\|\[Previous conversation\]` in `ui/src` | no matches | yes |
| 7 | `setSeedMemories` has one writer before §3 | Grep `seedMemories\|setSeedMemories` in `ui/src` | `ProfileChatTab.tsx:743` (state), `:1671` (writer), `:2007` (reader), `:2455` (dependency) | yes |
| 8 | ProfileChatTab is not keyed by agent | Grep `<ProfileChatTab\b` in `ui/src`, excluding tests | `CompactApp.tsx:253`, `MobileShell.tsx:261`, `AgentProfilePanel.tsx:875`; none passes `key` | yes |
| 9 | Crew-scope declarations on these routers | Grep `require_crew_scope\|^@router\.(get\|post\|put\|patch\|delete)` in `threads.py`; Grep -c `require_crew_scope` in `wardroom.py`; Grep -B2 in `agents.py` | threads.py: the import `:30` and `:270` (start-work); wardroom.py: 0; agents.py: `:63` import, `:2002`, `:2033` | yes |
| 10 | No `?raw` reader matches a changed line | Grep `\?raw\|import\.meta\.glob\|readFileSync` in `ui/src`; Grep `history\|/messages\|Message not sent\|seed` in `voice.balancedEnd`, `.a2ui`, `.ad1062`, `.ad1075`, `.voicewave` tests; Grep `profileChatSource` in `.audioControl`; Grep in `callLive.bf1027` and `.threadTranscript` | `ProfileChatTab.tsx?raw`: seven readers; `threadApi.ts?raw`: two; the five-file Grep: no matches; audioControl `:1067-1068`; threadTranscript `:541-605` (no emoji, other strings); callLive `:490-508` (exports answering a thread view) | yes |
| 11 | No e2e spec calls these routes with the request client | Grep `request\.(post\|get)\([^)]*(threads\|wardroom\|chat/history)` in `ui/e2e` | no matches | yes |
| 12 | The desktop shell opens the HXI without a token | Grep -c `token=\|crew_scope\|searchParams\.set\(['"]token` in `desktop/src` | 0 | yes |

## Build notes

Written at M3 on 2026-12-22 from the tree at `df1c24f3c` (the HXI batch branch `fix/bf-1107-1108-1109-hxi-lease-and-crew-scope-token-sites-20261222`, which holds this change, BF-1107's and BF-1109's), the Builders' reports and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (12 new cases: 10 in the new test file TP and 2 appended to `threadApi.appendMessage.test.ts` (T1); 7 of the 16 cases of the two files red on the base; 9 mutation rows); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-22 (wave 8 of the HXI queue), written against main `52a97a8fc` and built on BF-1107's contract and first candidate (`343452fa1`, which this branch starts from: BF-1107 changes four lines of `ProfileChatTab.tsx` near `:3463` and its own test file, none that this change touches). The build took two review rounds: round 1 (the whole candidate) returned `NOT READY` with seven P3 findings, one of them a size finding, and no defect in the production code; round 2 (the delta of the repair) returned `READY` with `Size findings: 0`.

### What was built

- `5364dc099` BF-1108: the build prompt (the profile chat's history read and the HXI's thread-message posts carry the page's crew-scope token, and a crew-scope refusal of a group send says what to do)
- `51d7f0f3f` BF-1108, M1: the tests (red first on the base)
- `b694c99aa` BF-1108, M2: the history read and the thread-message posts carry the page's crew-scope token, a history read seeds only its own agent, and a crew-scope refusal of the group send says what to do (candidate c2, reviewed in round 1)
- `bec3cf29a` BF-1108: the contract after review round 1 (the Architect's 12 pairs on the findings R1 to R7)
- `7bdaf72cc` BF-1108, round 1 repair: the test fixture empties both draft maps, H4 asserts the peer's answer was read, and the single-use helper installNetwork is inlined (R1, R2, R7) (candidate c3, reviewed in round 2)
- `030c12b7f` BF-1108: the contract after the BF-1109 brake's second decision (two text-only pairs: the Oracle row's per-stage file count and the keyring-state sentence of the text for the main lane)
- `12a495ef0` BF-1108: the contract after review round 3 (the round-three brake's decision: rescope; three sentences that stated the refusal conditions too narrowly, text only)

BF-1109's commits sit between these on the branch (its build prompt, tests, code and contract repairs): they touch none of this change's files. The change's own files, `git diff --numstat 343452fa1 7bdaf72cc` limited to them (the production code is unchanged since c2):

```
22	16	ui/src/components/profile/ProfileChatTab.tsx
2	5	ui/src/components/sidebar/threadApi.ts
474	0	ui/src/components/profile/__tests__/ProfileChatTab.crewScope.f264.test.tsx
31	4	ui/src/components/sidebar/__tests__/threadApi.appendMessage.test.ts
```

The two production files are the contract's blocks PC-E1 to PC-E4 (`ProfileChatTab.tsx`: the history read through `crewScopeFetch`, the effect's `seedReadLive` flag and cleanup, the group send through `jsonPost`, the refusal branch) and AP-E1 and AP-E2 (`threadApi.ts`: `appendMessage` through `jsonPost`); TP is the section 4 block written whole and T1 has two edits (T1-E1 rewrites the first case's header assertion, T1-E2 appends A1 and A2).

| File | At the branch's start (`343452fa1`) | At c3 (this change alone) | In the batch head |
|---|---|---|---|
| `ProfileChatTab.tsx` | `588D2425DEB62BBF186CEB8BDACF732B7D22B7E7317EC4116C188ED07B2D28DE` | `DE9F40112255959F3C6AEB370BC369B72AF10F3519400648AE97A84F8C4F09B7` (201,669 bytes) | `D715D694B21253BAE9DB00580D86BFDEA62923B3CC6357DE27951CB76C48A658` (201,921 bytes: with BF-1107's round-1 repair merged) |
| `threadApi.ts` | `2880CB2F68E97F7089234122114FE690786C190CB4191FE4CCB359D94FD55F5B` | `45BB20FEFECE253B3CA08F950820E59A00509CC02569D29CCC7EB7D79125651A` (34,668 bytes) | the same |
| `threadApi.appendMessage.test.ts` | `156E620340259CD2986A971AA4D4524911E61CE9FDF5B5DDDB43B4BA300F52D5` | `142C1310659DDF854BB4360414931D50F751542D29AC4515B12348157403E9C3` (4,548 bytes) | the same |
| `ProfileChatTab.crewScope.f264.test.tsx` (new) | none | `2F054B2AD8EC1E9EE248E0B4D51FDC9B5F77BAAC68A62450B09EF0FD50A09D11` (17,551 bytes; at c2 `9DE65128E16FB9F69A027FF50EE1A821C833779B7E84C10D70A5EAACC7177A48`, 17,459 bytes) | the same |

The four files equal the files the orchestrator's script emitted from the contract's blocks (`check_blocks_bf1108.py`, working-tree line endings, CRLF), at c2 and again after round 1's repair (TP only).

### Red first (M1) and the focused set (M2)

The Builders' guarded runs (`vitest_guarded.ps1`, one worker, a 1,024 MB cap; each row is the run's `Test Files` and `Tests` summary lines, read by the orchestrator from the saved logs in `%TEMP%\hxi-capped`), and the orchestrator's own runs:

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run M1 (the two test files; the Builder, `m1-bf1108-red`) | the base's production files, M1's tests | 2 | 7 failed, 9 passed (16) |
| The same two files with TP at c3 (the orchestrator, `base-bf1108-r1b`) | the base's production files, c3's tests | 2 | 7 failed, 9 passed (16) |
| Run A (12 files; the Builder, `m2-bf1108-runA`) | c2 | 12 | 276 passed |
| Run B (12 files; the Builder, `m2-bf1108-runB`) | c2 | 12 | 101 passed |
| Run C (8 files; the Builder, `m2-bf1108-runC`) | c2 | 8 | 111 passed |
| Run A (12 files; the Builder, `m1r-bf1108-runA`) | c3 | 12 | 276 passed |
| The consolidated focused set of the three changes of the batch (78 files in seven guarded runs of at most 12; the orchestrator, `batchfocus-1` to `batchfocus-7`) | the batch head after merging main and BF-1107 | 78 | 1,125 passed |

The 7 red cases fail at the assertions the contract's section 4 table names (c3's line numbers: H1 at TP 329 `expected null to be 'Bearer tok-f264'`, H4 at 371 and H5 at 398 (the peer's first POST history contains the host's recall: the effect's late answer and the earlier agent's seeds), G1 at 416 (the group POST's `Authorization` is `null`), G3 at 443 and G4 at 457 (`queryByText` of the crew-scope text is `null`: the line reads "Message not sent. Draft retained for retry."), and A1 in T1 at 93 (the append's `Authorization` is `null`)); H2, H3, G2, G5 and A2 are green on the base (they guard behaviour the change keeps: no header without a token, an agent's own seeds, a 500's existing text) with the four existing T1 cases. After round 1's repair H4 still fails on the base at the stale-seed assertion, not at its new premise (the peer's answer was read). The Run A logs of c2 and c3 have the same single `not wrapped in act` line, on H5.

### Campaign of record

The orchestrator's runner `run_rows_bf1108.py` (not in the repository; a row counts as killed only when EVERY case id its cell names fails), one guarded run (one worker) of the test file section 6 names per row, the file restored and hashed after each run, on the candidate's tree (the production files equal the oracle's emission). First on c2 (labels `b1108-`, 12:19:06 to 12:21:02Z on 2026-12-22), then again on c3 (labels `b1108r1-`, 13:50:36 to 13:52:37Z) because round 1's repair changed TP, the killer of eight of the nine rows:

| Row | File mutated | Killer run | Failed cases (identical on c2 and c3) |
|---|---|---|---|
| BASE (TP and T1, unedited code) | none | both files | 0 of 16 |
| R1 | `ProfileChatTab.tsx` | TP | 1 of 10: H1 |
| R2 | `ProfileChatTab.tsx` | TP | 2 of 10: H3, H5 |
| R3 | `ProfileChatTab.tsx` | TP | 1 of 10: H4 |
| R4 | `ProfileChatTab.tsx` | TP | 1 of 10: H5 |
| R5 | `ProfileChatTab.tsx` | TP | 1 of 10: G1 |
| R6 | `ProfileChatTab.tsx` | TP | 1 of 10: G4 |
| R7 | `ProfileChatTab.tsx` | TP | 1 of 10: G5 |
| R8 | `ProfileChatTab.tsx` | TP | 2 of 10: G3, G4 |
| R9 | `threadApi.ts` | T1 | 1 of 6: A1 |

0 restore failures in the 10 runs on c2 and in the 10 on c3; every run ended as expected and every named killer is among the failed cases of its row (R2 also fails H5 and R8 also fails G4: the same line's effect on a second case).

### Type check, the whole UI suite and a real-browser check

- `npx tsc -b` through `tsc_guarded.ps1` (milestone `bf1109-c3-5ba2ebfb4`, the branch head that holds this change at c3 and BF-1109's c3): **exit 0** in 21.7 s (peak 1,435 MB). On the batch head `9a3df884d` (`ui` tree `1468fb820ec667ee58f8ea579022eb18be18b278`, the tree of every later commit: they change contract text only), milestone `batch1-merged-ui1468fb82` at 16:09:52Z 2026-12-22, run while the main lane's gate `bf-1106` was running (the Architect's ruling of 2026-12-18 on #2173: one guarded run per milestone): **exit 0** in 23.6 s (peak 1,366 MB, start charge 74.3%).
- The whole UI suite through `run_suite_bf1089.ps1` (one worker, two shards, no gate running): on the batch head `12a495ef0` (`ui` tree `1468fb820ec667ee58f8ea579022eb18be18b278`): shard 1/2 (label `batch1-s1of2-12a495ef0`, 17:19:27 to 17:29:44Z 2026-12-22) **exit 0**, 286 files and 3,545 tests passed (616.8 s, peak 1,392 MB); shard 2/2 (label `batch1-s2of2-12a495ef0`, 17:29:54 to 17:39:14Z) **exit 0**, 286 files, 3,289 tests passed and 1 skipped (560.8 s, peak 1,471 MB); together 572 files and 6,834 tests passed, 1 skipped; no gate was running (the main lane ran single pytest processes beside them), and the operator's live archive file was unchanged after each shard. The main lane's merge of `origin/main` (`8cb5184f5`: the music host client's bound; no file under `ui/`) came after the shards and changes no `ui/` file, so the batch's `ui` tree is the same at the gate.
- A real-browser check by the orchestrator (record `live-bf1108-chromium.md`, outside the repository): Chromium through Playwright against a vite dev server of the candidate (the batch head's work tree) and one of the base (main `9c2838d18`), one at a time because the work trees share `ui/node_modules` and so vite's dependency cache; every `/api/` request answered inside the browser, nothing reached a vessel. With `?token=tok-f264` the group send and the history read carried `Bearer tok-f264` on the candidate and no header on the base; without a token the candidate showed "The vessel requires its crew-scope token: open the HXI with it. Nothing was sent." above the composer (two lines at 11 px: 366 px wide at 1280 and 336 px wide at 390, no overflow) and kept the text, a wrong token and the keyring text showed their own lines, and the base showed the generic "Message not sent. Draft retained for retry." in all cases; and the seed fence: after the host's late history answer, the peer's first send carried `history: []` on the candidate and the host's recall on the base (the defect). The check does not cover the group send's thrown-request path, a refused meeting-end marker, `appendMessage`'s UI route, Edge or Firefox.

### Review

Each round a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builders), by reading.

- **Round 1** (the whole candidate c2, 23 minutes): `NOT READY`, `Size findings: 1`, seven P3 findings; the design and the production code held (the bearer exactly when the page has a token, the seed rule across agent switches, the group send's refusal, `appendMessage`, the module doubles). R1: the test fixture `resetStore` left the composer drafts behind. R2: H4 did not assert the response-ordering premise it documents. R3: the recorded `git log` command used root-relative paths and could not print its recorded coverage. R4: Absence row 5's census of the history readers was narrower than its claim (`:(glob)ui/src/**/__tests__/**` is needed to reach `ui/src/__tests__/`: 24 files, not 22). R5: "47 files" was 47 matching lines in 36 files. R6: the stated lengths of the visible texts were not the literals' lengths (63 to 81 characters against the draft's 43 and 49). R7 (size): `installNetwork` had one call site. The Architect repaired it with 12 pairs (A1 to A12) on the contract; the test file was edited by a Builder to match the re-emitted oracle (R7 deleted in this round, with the round's other repairs).
- **Round 2** (the delta c2 to c3: the contract's 12 pairs and TP; 19.3 minutes): `READY`, `Size findings: 0`. R1 to R7 resolved; the delta changed no shared contract. Two P4 observations about the verification records, not about the artifacts: the Architect's expected count of `vi.stubGlobal('fetch'` (1) is 3 in the contract (TP's block once, T1's two blocks), and the review brief's "no other store field is left out of `resetStore`" overstated it (five non-draft fields the component reads keep their defaults; no case depends on them).
- **Round 3** (the delta of two text-only pairs, 8.1 minutes; after BF-1109's second brake decision found the same two sentences wrong in the sibling contract: the Oracle row's per-stage file count, and section 11 step 6's keyring-state sentence for the main lane, now the wording BF-1109 carries): `NOT READY`, `Size findings: 0`. Both pairs held; no code or test question. R1 (P3, ordinary reach, not introduced by the repair): sections 9 and 12 (lines 888, 959 and 981) stated the refusal conditions as "a vessel with a crew-scope token configured" and "a token install", which excludes BF-908's lock (a gated route answers 403 `crew_scope_token_unavailable` whatever the page carries and with no token configured). R2 (P4, a record error of the orchestrator's review brief, not of the candidate): the brief said an unfiltered `--stat` of the delta lists one file, but the commit before it changed BF-1109's contract, so it lists two.
- **The round-three brake** (the Architect, a read-only call at effort high; recorded on #2034, comment 7959540877): **rescope, no round four.** The three sentences are narrowed as text only so that each points to section 11 step 6's `require_crew_scope` answers instead of listing conditions, checked by string counts only (the wave-2 precedent); the contract was still 1,078 lines after the repair and the oracle's emitted files are unchanged by construction (the hunks are in sections 9 and 12 only). Totals for BF-1108: review 50.4 minutes over three rounds (23, 19.3, 8.1).

### Departures

None in the production code: its files at c3 equal the oracle's final stage. The contract's text changed after the build: 12 pairs after round 1 (A1 to A12: the Architect's; his expected count of `vi.stubGlobal('fetch'` was 1 and is 3, no sentence of the contract depends on it), two text-only pairs after BF-1109's second brake decision (the Oracle row's "four edited or new files per stage" became "each stage's emitted files"; the keyring-state sentence of the text for the main lane became BF-1109's), and three text-only pairs under BF-1108's own brake (lines 888, 959 and 981). TP changed after round 1 (c3; the Builder's edits A4 to A7 equal the oracle's re-emission). T1 and the two production files did not change after M2. The oracle's six emitted files were re-emitted from the contract after the two later rounds' pairs and are identical (0 of 6 sha256 values differ; all 9 mutation rows hold once).

### Findings recorded

- **To be filed on #2034 after the merge, after a duplicate search** (the contract's section 9 and round 1's follow-up): the group send's thrown-request path (`ProfileChatTab.tsx`, the `catch` after the `jsonPost`) clears the typing indicator and adds "(communication error)" to the agent's buffer but does not restore the draft or remove the optimistic row, unlike the response-refusal branch (older than this change; with `redirect: 'error'` a redirect now rejects into it); the Ward Room's other write routes (thread creation, the endorsements, the lock `PATCH`) take a Captain identity from the client and are ungated, and their UI sites send no token and drop a refusal silently (also recorded in BF-1109's contract). The first deferral of section 9, Start Work's missing token, is repaired by BF-1109 in the same batch and is not filed.
- **Stated limits** (section 9): a history read refused while a later send to the same agent is accepted leaves that send without its seeds, and nothing is shown; a refused meeting-end marker is shown nowhere (the meeting ends without it, AD-923); the group send's error line belongs to its thread's draft, so a late refusal of an older send writes into that draft, as any failure does; the mirror test `ProfileChatTab.groupsend.test.tsx:42-78` keeps its copy of the old request.
