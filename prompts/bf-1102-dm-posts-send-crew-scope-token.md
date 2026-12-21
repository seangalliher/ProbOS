# BF-1102: the HXI's direct-message posts carry the page's crew-scope token, and a crew-scope refusal is shown, not dropped

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-21
**Status:** ready to build after BF-1099's merge. The blocks are written against the blobs in §15, at tree `c395a4fc4924c8383df0d54e4f52fb56f0cb45f8` (BF-1099 merged with `origin/main` `feba719de`). If a blob differs at the build base, re-anchor mechanically; ask the Architect if a design point moves.
**Dependencies:** none in code. The main lane's later route change (`Depends(require_crew_scope)` on `POST /api/agent/{agent_id}/chat`) depends on this one.
**Estimated tests:** §4.
**Save as:** `prompts/bf-1102-dm-posts-send-crew-scope-token.md`

## 0. Scope

**In scope (UI only):** #2034 F9, the UI half, in the order of work the main lane's comment `7920790948` on #2034 set:
- the four UI sites that post to `POST /api/agent/{agent_id}/chat` send the page's crew-scope token;
- a refusal by the route's crew-scope check is shown at the chat send, the open-mic voice turn and the Ward Room.

Files: `ui/src/utils/crewScopeFetch.ts`, `ui/src/audio/conversationController.ts`, `ui/src/components/profile/ProfileChatTab.tsx`, `ui/src/components/wardroom/WardRoomThreadDetail.tsx`; two new test files; two test files that gain an appended `describe`.

**Not in scope.** Changing any of these is a hard stop:
- Anything under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/` or `ui/dist`. The route change is the main lane's.
- `GET /api/agent/{id}/chat/history` and its UI site (`ProfileChatTab.tsx:1659`).
- `SelfImageTab.tsx`, `IntentSurface.tsx`, `wakeWord.ts`, `BridgeFaults.tsx`, `LessonRecordings.tsx`.
- The Ward Room's `postCaptain` and the agent post (`WardRoomThreadDetail.tsx:97-105`, `:163-170`).

## 1. Problem (anchors in tree `c395a4fc4`)

- `POST /api/agent/{agent_id}/chat` declares no crew-scope dependency (`agents.py:2966-2967`). The main lane will add `Depends(require_crew_scope)` after this change merges.
- **No UI site sends the token.** All four post with only `'Content-Type': 'application/json'`:
  - `conversationController.ts:660-664`: the open-mic voice turn;
  - `ProfileChatTab.tsx:1443-1447`: the call greeting, `system_trigger: true`;
  - `ProfileChatTab.tsx:2291-2295`: the chat send, also used by the call's voice turns through `submitTranscript` (`:2511`);
  - `WardRoomThreadDetail.tsx:126-135`: the Ward Room DM.
- **Once the route can refuse,** the dependency answers 401 `missing_or_malformed_authorization` or `invalid_token`, or 403 `crew_scope_token_unavailable` (`routers/auth.py:52-53`, `:66-69`, `:71-72`):
  - the chat send never checks `res.ok`. The refusal falls through to `'(no response)'`, added as an **agent** message and copied into this view's thread transcript (`ProfileChatTab.tsx:2380-2393`);
  - the open-mic voice turn returns to listening with no message (`conversationController.ts:666-669`);
  - the Ward Room says "The server refused this request (401). Nothing was sent." (`WardRoomThreadDetail.tsx:153-155`), which does not say what to do.

## 2. Solution (where another section restates a rule, this section governs)

1. **All four sites post through `jsonPost`** (`crewScopeFetch.ts:18-24`). It sends POST, `Content-Type: application/json` and the JSON body, exactly the shape of every site (none passes a `signal`). With the page's `?token=t`, it adds `Authorization: Bearer t`; without it, no Authorization header. `crewScopeFetch` also sets `mode: 'same-origin'`, `redirect: 'error'` and `cache: 'no-store'`. For these relative URLs that means a redirect now rejects into each site's existing catch.
2. **`crewScopeRefusal(status, body)`** in `crewScopeFetch.ts` returns the Captain's words for one of the dependency's three answers and `null` for any other answer. It matches the status and the code together; a 403 also carries AD-698's `intent_denied` (`chat/policyDenial.ts`), which keeps its own handling. The texts:
   - 401 `missing_or_malformed_authorization`: "The vessel requires its crew-scope token: open the HXI with it. Nothing was sent."
   - 401 `invalid_token`: "The token in this page's address was refused. Nothing was sent."
   - 403 `crew_scope_token_unavailable`: "The crew-scope token cannot be read on the vessel. Nothing was sent."
3. **The chat send** checks `crewScopeRefusal` right after reading the body. A refusal sets ProfileChatTab's `crewScopeNotice` state (the text and the agent of the refused turn) and returns. The notice is a `role="status"` strip above the composer, beside BF-1088's and BF-1025's strips (`ProfileChatTab.tsx:3019-3036`), as the Ward Room keeps its refusal strip in component state (`WardRoomThreadDetail.tsx:75`, `:115`, `:380`). So it shows with an active thread, where the displayed transcript is the thread's (`profileTranscript.ts:100-106`), and without one. Nothing is added as the agent's message, nothing is copied into the transcript and nothing enters the per-agent buffer, whose rows go into the next turn's history (`ProfileChatTab.tsx:1987-1991`). The strip shows while the view shows the refused turn's agent, and is cleared when the next send or open-mic turn starts. The notice is one slot, for the latest attempt: each send that passes `sendText`'s guards (P-E6) and each transcript the 1:1 arm's `onTranscript` receives (P-E4) takes the next number from the counter `crewScopeAttemptRef`, and a refusal is written only while its attempt still holds the latest number. So a late answer of another agent, or of the same agent's other path (typed or open mic), can neither replace a newer turn's notice nor bring one back after a newer turn cleared it; that older refusal is not shown (V-F1, V-F2). Between two open-mic turns of one arm the fence follows the arm's latest transcript (§9, stated limits).
4. **The open-mic voice turn.**
   - Among non-OK answers, the controller reads the body only on a 401 or 403, so every other non-OK answer behaves as before.
   - On a crew-scope refusal it calls a new optional `ArmOptions.onRefused(notice)` in a `try` whose `catch` logs a `console.warn` (as `conversationController.ts:485` does for the arm's pause getter), then returns to listening.
   - ProfileChatTab's 1:1 arm passes `onRefused`, which sets `crewScopeNotice` while the arm's latest transcript is the latest attempt (item 3). The arm's `onTranscript` clears it when the next open-mic turn starts; `sendText` clears it when the next send starts.
5. **The Ward Room's 4xx strip** shows `crewScopeRefusal`'s text when it matches; otherwise it keeps BF-812's text.
6. **The call greeting** only changes to `jsonPost`. A refused greeting opens the call quietly, as any failed greeting does today.

**Rejected:**
- A shared `postAgentChat(agentId, body)`: one more module for a one-line call.
- `crewScopeFetch` with each site's own options: repeats `jsonPost`'s three lines four times.
- A page-level "no token" banner: the HXI cannot tell whether the vessel requires a token until a route refuses.
- Reading the body for every non-OK answer in the controller: it moves the 404, 409 and 5xx paths by a microtask.
- Matching on the status alone: a 403 also carries `intent_denied`.
- Moving BridgeFaults' and Lessons' texts onto the helper.
- Adding `?token=` to the request URL.
- The notice as a row in the per-agent buffer (`addAgentMessage`, as BF-812's denial): the displayed transcript shows that buffer only with no active thread (`profileTranscript.ts:100-106`), and the row would go into the next turn's history as the agent's (`ProfileChatTab.tsx:1987-1991`).
- The notice as a client-only row in the thread's messages: the next transcript load drops a row that was there when it started (`useStore.ts:2510-2514`).
- Notices kept per agent (a map from agent to notice): alone it does not stop an older answer of the same agent (a late typed refusal after a newer open-mic turn); with a counter per agent it would, but it keeps a refusal that a newer turn of another agent superseded, against item 3's one slot, and every clear writes a new map, a state update even when nothing is shown.
- Fencing on `greetTokenRef`: it already guards the greeting's yield (`ProfileChatTab.tsx:1452`) and a send's reply speech (`:2080`, `:2208`); an open-mic turn that bumped it would change both.

## 3. The change

Apply each block byte for byte. Each SEARCH occurs once in its file, counted on the LF form; the oracle matches it on the working-tree (CRLF) form.

### 3.1 `ui/src/utils/crewScopeFetch.ts`

**U-E1** (`:52-54`)
```
<<<<<<< SEARCH
export function errorMessage(body: unknown): string | null {
  return detailField(body, 'message');
}
=======
export function errorMessage(body: unknown): string | null {
  return detailField(body, 'message');
}

/* BF-1102 (#2034 F9): the Captain's words for each answer of `require_crew_scope` (`src/probos/routers/auth.py:53`,
 * `:68`, `:72`). It is a dependency, so it answers before the route's handler runs: nothing was sent. */
const CREW_SCOPE_TOKEN_REQUIRED = 'The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.';
const CREW_SCOPE_TOKEN_REFUSED = "The token in this page's address was refused. Nothing was sent.";
const CREW_SCOPE_TOKEN_UNAVAILABLE = 'The crew-scope token cannot be read on the vessel. Nothing was sent.';

/** The text for a refusal by the route's crew-scope check, or `null` for any other answer. Keyed on the status and
 *  the code together: a 403 also carries an intent refusal (`chat/policyDenial.ts`), which keeps its caller's text. */
export function crewScopeRefusal(status: number, body: unknown): string | null {
  const code = errorCode(body);
  if (status === 401 && code === 'missing_or_malformed_authorization') return CREW_SCOPE_TOKEN_REQUIRED;
  if (status === 401 && code === 'invalid_token') return CREW_SCOPE_TOKEN_REFUSED;
  if (status === 403 && code === 'crew_scope_token_unavailable') return CREW_SCOPE_TOKEN_UNAVAILABLE;
  return null;
}
>>>>>>> REPLACE
```

### 3.2 `ui/src/audio/conversationController.ts`

**C-E1** (`:68`)
```
<<<<<<< SEARCH
import { CONVERSATION_PAUSE_DEFAULT_MS } from './conversationTuning';
=======
import { CONVERSATION_PAUSE_DEFAULT_MS } from './conversationTuning';
import { crewScopeRefusal, jsonPost, readJson } from '../utils/crewScopeFetch';
>>>>>>> REPLACE
```

**C-E2** (`:108-109`)
```
<<<<<<< SEARCH
  /** Fires when the controller posts a chat reply (HXI hook). */
  onAgentReply?: (text: string) => void;
=======
  /** Fires when the controller posts a chat reply (HXI hook). */
  onAgentReply?: (text: string) => void;
  /** BF-1102 (#2034 F9): fires with the Captain's words when the route's crew-scope check refuses the built-in chat
   *  POST (`crewScopeRefusal`). The controller then returns to listening, as for any other non-OK answer. */
  onRefused?: (notice: string) => void;
>>>>>>> REPLACE
```

**C-E3** (`:660-669`)
```
<<<<<<< SEARCH
    const resp = await fetch(`/api/agent/${owner.agentId}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: trimmed, history }),
    });
    if (!_owns(owner)) return;
    if (!resp.ok) {
      _setState(owner, 'listening');
      return;
    }
=======
    const resp = await jsonPost(`/api/agent/${owner.agentId}/chat`, { message: trimmed, history }); // BF-1102: the page's crew-scope token
    if (!_owns(owner)) return;
    if (!resp.ok) {
      // BF-1102 (#2034 F9): only a 401 or 403 is read; every other non-OK answer returns to listening as before.
      if (resp.status === 401 || resp.status === 403) {
        const refusal = crewScopeRefusal(resp.status, await readJson(resp));
        if (!_owns(owner)) return;
        if (refusal !== null) {
          try { owner.opts.onRefused?.(refusal); } catch (err) { console.warn('[voice] BF-1102: the crew-scope refusal notice of a conversation arm failed; the refusal is not shown.', err); }
          if (!_owns(owner)) return;
        }
      }
      _setState(owner, 'listening');
      return;
    }
>>>>>>> REPLACE
```

### 3.3 `ui/src/components/profile/ProfileChatTab.tsx`

**P-E1** (`:11`)
```
<<<<<<< SEARCH
import { denialNotice, policyDenialOf } from '../../chat/policyDenial';
=======
import { denialNotice, policyDenialOf } from '../../chat/policyDenial';
import { crewScopeRefusal, jsonPost } from '../../utils/crewScopeFetch';
>>>>>>> REPLACE
```

**P-E2** (`:1442-1447`, the call greeting)
```
<<<<<<< SEARCH
    try {
      const res = await fetch(`/api/agent/${requestAgentId}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: CALL_OPEN_TRIGGER, system_trigger: true, thread_id: tid }),
      });
=======
    try {
      // BF-1102 (#2034 F9): the page's crew-scope token. A refused greeting opens the call quietly, as any failed
      // greeting does (the checks below).
      const res = await jsonPost(`/api/agent/${requestAgentId}/chat`, { message: CALL_OPEN_TRIGGER, system_trigger: true, thread_id: tid });
>>>>>>> REPLACE
```

**P-E3** (`:2290-2296`, the chat send)
```
<<<<<<< SEARCH
      if (knownThreadId) requestBody.thread_id = knownThreadId;
      const res = await fetch(`/api/agent/${requestAgentId}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(requestBody),
      });
      const data = await res.json();
=======
      if (knownThreadId) requestBody.thread_id = knownThreadId;
      const res = await jsonPost(`/api/agent/${requestAgentId}/chat`, requestBody); // BF-1102: the page's crew-scope token
      const data = await res.json();
      // BF-1102 (#2034 F9): a refusal by the route's crew-scope check is the vessel's answer, not the agent's: the
      // notice above the composer, never the agent-authored '(no response)' below.
      const sendRefusal = crewScopeRefusal(res.status, data);
      if (sendRefusal !== null) {
        if (crewScopeAttemptRef.current !== crewScopeAttempt) return; // BF-1102: a newer send or open-mic turn owns the notice
        setCrewScopeNotice({ agentId: requestAgentId, text: sendRefusal });
        return;
      }
>>>>>>> REPLACE
```

**P-E4** (`:2581-2584`, the 1:1 open-mic arm)
```
<<<<<<< SEARCH
      onTranscript: (text: string) => {
        setInput(text);
      },
      // BF-290: wire agent-reply path. Without this the controller posts the
=======
      onTranscript: (text: string) => {
        setInput(text);
        armNoticeAttempt = ++crewScopeAttemptRef.current; // BF-1102: this open-mic turn is now the latest attempt
        setCrewScopeNotice(null); // BF-1102: a new open-mic turn; a refusal of it shows its own notice
      },
      // BF-1102 (#2034 F9): a voice turn the route's crew-scope check refused is shown above the composer, not dropped,
      // unless a newer attempt has started since this arm's latest transcript (the notice is one slot).
      onRefused: (notice: string) => {
        if (crewScopeAttemptRef.current !== armNoticeAttempt) return; // BF-1102: a newer attempt owns the notice
        setCrewScopeNotice({ agentId: armAgentId, text: notice });
      },
      // BF-290: wire agent-reply path. Without this the controller posts the
>>>>>>> REPLACE
```

**P-E5** (`:467-469`, the notice's state and its attempt counter)
```
<<<<<<< SEARCH
  const [sending, setSending] = useState(false);
  const [listening, setListening] = useState(false);
  const [heldUtterance, setHeldUtterance] = useState<string | null>(null); // BF-1088 (#2183): call speech held until the reply ends
=======
  const [sending, setSending] = useState(false);
  const [listening, setListening] = useState(false);
  const [heldUtterance, setHeldUtterance] = useState<string | null>(null); // BF-1088 (#2183): call speech held until the reply ends
  // BF-1102 (#2034 F9): a refusal by the chat route's crew-scope check, kept with the agent of the refused turn and
  // shown above the composer, as the Ward Room's refusal strip is, so it shows with or without an active thread.
  const [crewScopeNotice, setCrewScopeNotice] = useState<{ agentId: string; text: string } | null>(null);
  // BF-1102: the number of the latest attempt from this view (a send, or a transcript of the 1:1 arm). A refusal is
  // written only while its attempt is still the latest.
  const crewScopeAttemptRef = useRef(0);
>>>>>>> REPLACE
```

**P-E6** (`:1975-1977`, a new send clears the notice and takes the next attempt)
```
<<<<<<< SEARCH
    let unheldView: AD791aChatThreadView | null = null;
    setInput('');
    setSending(true);
=======
    let unheldView: AD791aChatThreadView | null = null;
    setInput('');
    setSending(true);
    setCrewScopeNotice(null); // BF-1102: a new attempt; a refusal of it shows its own notice
    const crewScopeAttempt = ++crewScopeAttemptRef.current; // BF-1102: this send is now the latest attempt
>>>>>>> REPLACE
```

**P-E7** (`:3032-3036`, the strip)
```
<<<<<<< SEARCH
      {openMicReleased && (
        <div data-testid="bf1025-open-mic-released" role="status" style={{ padding: '6px 12px', color: '#bbb', fontSize: 11 }}>
          Open mic off. Press the mic to turn it back on.
        </div>
      )}
=======
      {openMicReleased && (
        <div data-testid="bf1025-open-mic-released" role="status" style={{ padding: '6px 12px', color: '#bbb', fontSize: 11 }}>
          Open mic off. Press the mic to turn it back on.
        </div>
      )}
      {/* BF-1102 (#2034 F9): the route's crew-scope check refused the last turn from this view; shown while this view shows that turn's agent. */}
      {crewScopeNotice !== null && crewScopeNotice.agentId === agentId && (
        <div data-testid="bf1102-crew-scope-notice" role="status" style={{ padding: '6px 12px', color: '#f0b060', fontSize: 11 }}>
          {crewScopeNotice.text}
        </div>
      )}
>>>>>>> REPLACE
```

**P-E8** (`:2563-2565`, the 1:1 arm's latest attempt)
```
<<<<<<< SEARCH
    let replyTurn = 0;
    let ending = false; // BF-1025 S2a: set when this view ends the arm
    endPressCapture(); // BF-1025 S2a: the open mic is the only capture, so this view's press capture ends (chat)
=======
    let replyTurn = 0;
    let armNoticeAttempt = 0; // BF-1102: the attempt number of this arm's latest transcript
    let ending = false; // BF-1025 S2a: set when this view ends the arm
    endPressCapture(); // BF-1025 S2a: the open mic is the only capture, so this view's press capture ends (chat)
>>>>>>> REPLACE
```

### 3.4 `ui/src/components/wardroom/WardRoomThreadDetail.tsx`

**W-E1** (`:9`)
```
<<<<<<< SEARCH
import { denialNotice, policyDenialOf } from '../../chat/policyDenial';
=======
import { denialNotice, policyDenialOf } from '../../chat/policyDenial';
import { crewScopeRefusal, jsonPost } from '../../utils/crewScopeFetch';
>>>>>>> REPLACE
```

**W-E2** (`:126-135`)
```
<<<<<<< SEARCH
      const res = await fetch(`/api/agent/${targetAgentId}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: text,
          history,
          // AD-730-1: surface picker-selected attachments to the backend.
          attachment_ids: pendingAttachments.map(a => a.attachment_id),
        }),
      });
=======
      // BF-1102 (#2034 F9): the page's crew-scope token.
      const res = await jsonPost(`/api/agent/${targetAgentId}/chat`, {
        message: text,
        history,
        // AD-730-1: surface picker-selected attachments to the backend.
        attachment_ids: pendingAttachments.map(a => a.attachment_id),
      });
>>>>>>> REPLACE
```

**W-E3** (`:153-156`)
```
<<<<<<< SEARCH
        if (res.status >= 400 && res.status < 500) {
          setDenial(`The server refused this request (${res.status}). Nothing was sent.`);
          return;
        }
=======
        if (res.status >= 400 && res.status < 500) {
          // BF-1102 (#2034 F9): a crew-scope refusal says what to do; any other 4xx keeps BF-812's text.
          setDenial(crewScopeRefusal(res.status, data) ?? `The server refused this request (${res.status}). Nothing was sent.`);
          return;
        }
>>>>>>> REPLACE
```

## 4. Tests

- **TU** = `ui/src/utils/__tests__/crewScopeFetch.refusal.f9.test.ts` (new).
- **TV** = `ui/src/components/profile/__tests__/ProfileChatTab.crewScope.f9.test.tsx` (new). It uses the real ProfileChatTab, conversation controller, speech arbiter and `crewScopeFetch`, with the edge doubles of `ProfileChatTab.bf1088.test.tsx:33-85`.
- **TG** = a `describe` appended to `ProfileChatTab.callGreeting.bf1023.test.tsx`, reusing its harness (`:132-238`).
- **TW** = a `describe` appended to `WardRoomThreadDetail.bf812.test.tsx`, reusing its harness (`:28-118`).

**Sixteen cases:** thirteen red on the base, three green guards. V-F1 and V-F2 each hold one chat answer and release it in a `finally`; no other case holds a deferred request. Each case that sets `?token=` restores `/` in an `afterEach`, which also runs after a failure.

| Case | File | Base | The first assertion that fails on the base |
|---|---|---|---|
| U1 | TU | red | `typeof crewScopeRefusal` is `'undefined'`, not `'function'` (if the runner refuses the import instead, record its message: also red) |
| U2 | TU | red | the same |
| V-S1 | TV | red | `Authorization` is `null`, not `Bearer tok-f9` |
| V-S2 | TV | red | the `waitFor` on `notice()` times out: no `bf1102-crew-scope-notice` element (the base adds an agent `'(no response)'` to the thread) |
| V-S3 | TV | red | the same `waitFor` times out (the base adds an agent `'(no response)'` to the per-agent buffer) |
| V-O1 | TV | red | `Authorization` is `null`, not `Bearer tok-f9` |
| V-O2 | TV | red | the `waitFor` on `notice()` times out: no `bf1102-crew-scope-notice` element |
| V-O3 | TV | green | (guard: a 404 adds no notice, its body is not read, and the mic listens again) |
| V-O4 | TV | red | the `waitFor` on `notice()` times out: no `bf1102-crew-scope-notice` element |
| V-N0 | TV | green | (guard: no token, no Authorization header) |
| V-F1 | TV | red | the `waitFor` on `notice()` after f9-other's turn times out (on c3: after f9-host's held answer is released, `notice()?.textContent` is `undefined`, not REQUIRED) |
| V-F2 | TV | red | `Authorization` is `null`, not `Bearer tok-f9` (on c3: after the held answer is released, `notice()` holds UNAVAILABLE, not `null`) |
| G-B1 | TG | red | `Authorization` is `null`, not `Bearer tok-f9` |
| W-B1 | TW | red | `Authorization` is `null`, not `Bearer tok-f9` |
| W-N0 | TW | green | (guard: no token, no Authorization header) |
| W-R1 | TW | red | the strip holds "The server refused this request (401). Nothing was sent.", not the crew-scope text |

**Premises asserted by the cases:**
- TV's `openMic` asserts `listening`, one transcript listener, whether the agent has a thread (`dm` when warm, none when cold) and no notice before any turn; V-S3 asserts no thread and no notice before its send.
- V-S2 asserts the chat send posted `thread_id: 'dm'` (a warm thread); V-S3 asserts its post has no `thread_id` (a cold chat).
- V-S1 and V-O1 assert which sender produced the POST: the chat send's body has `attachment_ids`; the controller's does not.
- G-B1 asserts the greeting was posted before it reads the header.
- V-F1 asserts, before the release, that f9-host's post is held and f9-other's open mic listens with one transcript listener and shows its own refusal; after the release, that the held answer was read and the composer is enabled (the send finished).
- V-F2 asserts that the spoken turn's post carries the token and is held with the controller in `submitted`, and that the typed send was posted and finished before the release; after the release, that the held answer was read and the mic listens again.

**TU (new file `ui/src/utils/__tests__/crewScopeFetch.refusal.f9.test.ts`):**
```ts
/**
 * BF-1102 (#2034 F9): the Captain's words for a refusal by `require_crew_scope` (`src/probos/routers/auth.py:53`, `:68`, `:72`).
 */
import { describe, expect, it } from 'vitest';

import { crewScopeRefusal } from '../crewScopeFetch';

describe('BF-1102 crewScopeRefusal', () => {
  it('U1 names each crew-scope refusal in the Captain\'s words', () => {
    expect(typeof crewScopeRefusal).toBe('function');
    expect(crewScopeRefusal(401, { detail: 'missing_or_malformed_authorization' }))
      .toBe('The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.');
    expect(crewScopeRefusal(401, { detail: 'invalid_token' }))
      .toBe("The token in this page's address was refused. Nothing was sent.");
    expect(crewScopeRefusal(403, { detail: 'crew_scope_token_unavailable' }))
      .toBe('The crew-scope token cannot be read on the vessel. Nothing was sent.');
  });

  it('U2 is null for any other answer, including a matching code under another status', () => {
    expect(typeof crewScopeRefusal).toBe('function');
    expect(crewScopeRefusal(403, { error: 'intent_denied', reason: 'rbac' })).toBeNull();
    expect(crewScopeRefusal(403, { detail: 'Forbidden' })).toBeNull();
    expect(crewScopeRefusal(401, { detail: 'something_else' })).toBeNull();
    expect(crewScopeRefusal(403, { detail: 'invalid_token' })).toBeNull();
    expect(crewScopeRefusal(500, { detail: 'crew_scope_token_unavailable' })).toBeNull();
    expect(crewScopeRefusal(401, null)).toBeNull();
    expect(crewScopeRefusal(200, { response: 'ok' })).toBeNull();
  });
});
```

**TV (new file `ui/src/components/profile/__tests__/ProfileChatTab.crewScope.f9.test.tsx`):**
```tsx
/** BF-1102 (#2034 F9): the HXI's direct-message posts carry the page's crew-scope token, and a refusal by the route's
 *  crew-scope check is shown above the composer. Real ProfileChatTab, conversation controller, speech arbiter and crewScopeFetch;
 *  doubles only at the edges (the network, the speech-to-text and voice-activity taps, speech output), as in
 *  ProfileChatTab.bf1088.test.tsx. */
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const hardware = vi.hoisted(() => ({
  transcripts: new Set<(text: string) => void>(),
  pcm: new Set<{ onSpeechStart?: () => void }>(),
}));

const mocks = vi.hoisted(() => ({
  speakResponse: vi.fn(),
  onSpeechEvent: vi.fn(() => () => {}),
  startListening: vi.fn(),
  stopListening: vi.fn(),
  speakMeetingReplies: vi.fn(),
  startCameraStream: vi.fn(async () => undefined),
  stopCameraStream: vi.fn(async () => undefined),
}));

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: mocks.speakResponse,
  stopSpeaking: vi.fn(),
  stripMarkdownForSpeech: (text: string) => text,
  onSpeechEvent: mocks.onSpeechEvent,
  prewarmTts: vi.fn(),
}));

vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true,
  startListening: mocks.startListening,
  stopListening: mocks.stopListening,
}));

vi.mock('../../../audio/transformersStt', () => ({
  armTransformersStt: () => () => {},
  disarmTransformersStt: () => {},
  onTransformersTranscript: (fn: (text: string) => void) => {
    hardware.transcripts.add(fn);
    return () => { hardware.transcripts.delete(fn); };
  },
  onTransformersTranscribing: () => () => {},
  onTransformersProgress: () => () => {},
}));

vi.mock('../../../audio/voiceActivity', () => ({
  subscribePcm: (handler: { onSpeechStart?: () => void }) => {
    hardware.pcm.add(handler);
    return () => { hardware.pcm.delete(handler); };
  },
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

vi.mock('../MeetingView', () => ({
  MeetingView: () => <div data-testid="meeting-view-stub" />,
}));

vi.mock('../../workspace/WorkspaceFilesRail', () => ({
  WorkspaceFilesRail: () => <aside data-testid="workspace-files-stub" />,
}));

import { ProfileChatTab } from '../ProfileChatTab';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import type { Agent } from '../../../store/types';
import {
  getConversationState,
  _resetConversationControllerForTests,
} from '../../../audio/conversationController';
import { _resetForTests as resetMicArbiter } from '../../../audio/speechRecognitionArbiter';

const AGENT_ID = 'f9-host';
const OTHER_ID = 'f9-other';
const OTHER_CHAT_URL = `/api/agent/${OTHER_ID}/chat`;
const CHAT_URL = `/api/agent/${AGENT_ID}/chat`;
const TTS_KEY = `hxi_chat_tts_${AGENT_ID}`;
const MIC_KEY = `hxi_chat_mic_mode_${AGENT_ID}`;
const TOKEN = 'tok-f9';
const REQUIRED = 'The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.';
const UNAVAILABLE = 'The crew-scope token cannot be read on the vessel. Nothing was sent.';
const REFUSED = "The token in this page's address was refused. Nothing was sent.";

type JsonValue = Record<string, unknown>;

/** What the agent's chat route answers in the current case. */
let chatAnswer: { status: number; body: JsonValue };
/** The responses the chat route gave in the current case (V-O3 reads whether a body was read). */
const chatResponses: Response[] = [];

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

function mkThread(id: string, participants: string[], meetingActive: boolean): AD791aChatThreadView {
  return {
    id,
    title: id,
    participants,
    created_at: 1,
    last_active_at: 1,
    metadata: {
      ...(participants.length === 2 ? { is_default: true } : {}),
      ...(meetingActive ? { meeting_active: true } : {}),
    },
  };
}

function installNetwork(): void {
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    if (url === '/api/voice/health') {
      return Promise.resolve(answer(200, {
        primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true,
      }));
    }
    if (url.endsWith('/chat/history')) return Promise.resolve(answer(200, { memories: [] }));
    if (url.endsWith('/profile')) {
      return Promise.resolve(answer(200, { voiceProfile: { voice_name: 'test', pitch: 1, rate: 1, volume: 1 } }));
    }
    if (/\/api\/threads\/[^/?]+\/messages\?limit=200$/.test(url) && method === 'GET') {
      const threadId = decodeURIComponent(url.match(/\/api\/threads\/([^/?]+)/)?.[1] ?? '');
      return Promise.resolve(answer(200, { thread_id: threadId, messages: [] }));
    }
    if (url === CHAT_URL && method === 'POST') {
      const response = answer(chatAnswer.status, chatAnswer.body);
      chatResponses.push(response);
      return Promise.resolve(response);
    }
    return Promise.resolve(answer(200, {}));
  }));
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
    callAudioEnabled: true,
    typingAgent: null,
    voiceEnabled: false,
    chatDrafts: {},
  });
}

function seed(thread: AD791aChatThreadView): void {
  localStorage.setItem(TTS_KEY, '0');
  localStorage.setItem(MIC_KEY, 'conversation');
  useStore.setState({
    activeProfileAgent: AGENT_ID,
    activeProfileThreadId: null,
    agents: new Map([[AGENT_ID, mkAgent(AGENT_ID, 'Host')]]),
    agentConversations: new Map(),
    threadIdByAgent: new Map([[AGENT_ID, thread.id]]),
    chatThreads: new Map([[thread.id, thread]]),
    threadMessages: new Map([[thread.id, []]]),
    callAudioEnabled: true,
    meetingChatVisible: true,
    typingAgent: null,
    voiceEnabled: false,
  });
}

async function flush(): Promise<void> {
  for (let i = 0; i < 60; i += 1) await Promise.resolve();
}

async function captainSays(text: string): Promise<void> {
  await act(async () => { for (const cb of [...hardware.transcripts]) cb(text); await flush(); });
}

function chatPosts(): Array<{ body: JsonValue; headers: Headers }> {
  return vi.mocked(global.fetch).mock.calls
    .filter(([input, init]) => String(input) === CHAT_URL && init?.method === 'POST')
    .map(([, init]) => ({
      body: JSON.parse(String(init?.body ?? '{}')) as JsonValue,
      headers: new Headers(init?.headers),
    }));
}

function conversation(): Array<{ role: string; text: string }> {
  return (useStore.getState().agentConversations.get(AGENT_ID)?.messages ?? [])
    .map((message) => ({ role: message.role, text: message.text }));
}

function threadRows(): Array<{ role: string; text: string }> {
  return (useStore.getState().threadMessages.get('dm') ?? [])
    .map((message) => ({ role: message.role, text: message.text }));
}

/** The crew-scope notice above the composer, or `null`. */
function notice(): HTMLElement | null {
  return screen.queryByTestId('bf1102-crew-scope-notice');
}

/** A 1:1 chat with no thread (a cold chat): the displayed transcript is the per-agent buffer
 *  (`selectTranscriptMessages`). `withOpenMic` stores the conversation mic mode. */
function seedCold(withOpenMic: boolean): void {
  localStorage.setItem(TTS_KEY, '0');
  if (withOpenMic) localStorage.setItem(MIC_KEY, 'conversation');
  useStore.setState({
    activeProfileAgent: AGENT_ID,
    agents: new Map([[AGENT_ID, mkAgent(AGENT_ID, 'Host')], [OTHER_ID, mkAgent(OTHER_ID, 'Other')]]),
  });
}

function sendTyped(text: string): void {
  const input = screen.getByPlaceholderText('Message...');
  fireEvent.change(input, { target: { value: text } });
  fireEvent.keyDown(input, { key: 'Enter' });
}

/** Mounts the 1:1 chat with the open mic armed: in a live call (`meetingActive`) the chat send posts each turn;
 *  outside a call the conversation controller does. `warm` mounts it on the thread `dm`; otherwise with no thread. */
async function openMic(meetingActive: boolean, warm = true): Promise<void> {
  const thread = mkThread('dm', ['captain', AGENT_ID], meetingActive);
  if (warm) seed(thread);
  else seedCold(true);
  await act(async () => {
    render(warm ? <ProfileChatTab agentId={AGENT_ID} threadId={thread.id} /> : <ProfileChatTab agentId={AGENT_ID} />);
    await Promise.resolve();
  });
  await waitFor(() => expect(getConversationState()).toBe('listening'));
  await act(async () => { await flush(); });
  expect(getConversationState()).toBe('listening');
  expect(hardware.transcripts.size).toBe(1);
  expect(useStore.getState().threadIdByAgent.has(AGENT_ID)).toBe(warm);
  expect(notice()).toBeNull();
}

beforeEach(() => {
  for (const mock of Object.values(mocks)) mock.mockReset();
  mocks.onSpeechEvent.mockReturnValue(() => {});
  mocks.startCameraStream.mockResolvedValue(undefined);
  mocks.stopCameraStream.mockResolvedValue(undefined);
  hardware.transcripts.clear();
  hardware.pcm.clear();
  resetMicArbiter();
  _resetConversationControllerForTests();
  chatAnswer = { status: 200, body: { response: 'Answer.' } };
  chatResponses.length = 0;
  localStorage.clear();
  resetStore();
  installNetwork();
  if (!(Element.prototype as unknown as { scrollIntoView?: unknown }).scrollIntoView) {
    Object.defineProperty(Element.prototype, 'scrollIntoView', {
      configurable: true,
      value: vi.fn(),
    });
  }
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  cleanup();
  _resetConversationControllerForTests();
  resetMicArbiter();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  localStorage.clear();
  resetStore();
  window.history.replaceState({}, '', '/');
});

describe('BF-1102 the DM posts carry the page\'s crew-scope token; a crew-scope refusal is shown above the composer', () => {
  // V-S1: a live 1:1 call; the Captain's spoken turn is posted by the chat send (ProfileChatTab.tsx:2291)
  it('V-S1 a call turn posts with the page token as a bearer', async () => {
    window.history.replaceState({}, '', `/?token=${TOKEN}`);
    await openMic(true);

    await captainSays('one');

    const posts = chatPosts();
    expect(posts.map((post) => post.body.message)).toEqual(['one']);
    expect('attachment_ids' in posts[0].body).toBe(true);
    expect(posts[0].headers.get('Authorization')).toBe(`Bearer ${TOKEN}`);
  });

  // V-S2: the same turn with no token in the page, refused by the route's crew-scope check, in the warm thread `dm`
  it('V-S2 a refused call turn in a warm thread is shown above the composer and adds no agent or system row', async () => {
    chatAnswer = { status: 401, body: { detail: 'missing_or_malformed_authorization' } };
    await openMic(true);

    await captainSays('one');

    const posts = chatPosts();
    expect(posts).toHaveLength(1);
    expect(posts[0].body.thread_id).toBe('dm');
    await waitFor(() => expect(notice()?.textContent).toBe(REQUIRED));
    expect(threadRows().some((message) => message.role !== 'user')).toBe(false);
    expect(conversation().some((message) => message.role !== 'user')).toBe(false);
  });

  // V-S3: a typed send in a 1:1 chat with no thread (a cold chat), refused by the route's crew-scope check
  it('V-S3 a refused typed send in a cold chat is shown above the composer, for its agent, until the next send', async () => {
    chatAnswer = { status: 401, body: { detail: 'missing_or_malformed_authorization' } };
    seedCold(false);
    const view = render(<ProfileChatTab agentId={AGENT_ID} />);
    await act(async () => { await flush(); });
    expect(useStore.getState().threadIdByAgent.has(AGENT_ID)).toBe(false);
    expect(notice()).toBeNull();

    sendTyped('typed');
    await act(async () => { await flush(); });

    const posts = chatPosts();
    expect(posts.map((post) => post.body.message)).toEqual(['typed']);
    expect('thread_id' in posts[0].body).toBe(false);
    await waitFor(() => expect(notice()?.textContent).toBe(REQUIRED));
    expect(conversation()).toEqual([{ role: 'user', text: 'typed' }]);

    await act(async () => { view.rerender(<ProfileChatTab agentId={OTHER_ID} />); await flush(); });
    expect(notice()).toBeNull();
    await act(async () => { view.rerender(<ProfileChatTab agentId={AGENT_ID} />); await flush(); });
    expect(notice()?.textContent).toBe(REQUIRED);

    chatAnswer = { status: 200, body: { response: 'Answer.' } };
    sendTyped('again');
    await act(async () => { await flush(); });

    expect(chatPosts()).toHaveLength(2);
    expect(notice()).toBeNull();
  });

  // V-O1: the 1:1 open mic outside a call; the turn is posted by the conversation controller (conversationController.ts:660)
  it('V-O1 an open-mic turn posts with the page token as a bearer', async () => {
    window.history.replaceState({}, '', `/?token=${TOKEN}`);
    chatAnswer = { status: 200, body: { response: 'Open-mic answer.' } };
    await openMic(false);

    await captainSays('hello');

    const posts = chatPosts();
    expect(posts.map((post) => post.body.message)).toEqual(['hello']);
    expect('attachment_ids' in posts[0].body).toBe(false);
    expect(posts[0].headers.get('Authorization')).toBe(`Bearer ${TOKEN}`);
  });

  // V-O2: the open-mic turn refused because the vessel cannot read its token, in the warm thread `dm`
  it('V-O2 a refused open-mic turn in a warm thread is shown above the composer, the mic listens again and the next turn clears it', async () => {
    chatAnswer = { status: 403, body: { detail: 'crew_scope_token_unavailable' } };
    await openMic(false);

    await captainSays('hello');

    expect(chatPosts()).toHaveLength(1);
    await waitFor(() => expect(notice()?.textContent).toBe(UNAVAILABLE));
    expect(getConversationState()).toBe('listening');
    expect(conversation().some((message) => message.role === 'system')).toBe(false);

    chatAnswer = { status: 200, body: { response: 'Open-mic answer.' } };
    await captainSays('again');

    expect(chatPosts()).toHaveLength(2);
    expect(notice()).toBeNull();
  });

  // V-O3 (guard): any other non-OK answer returns to listening, and its body is not read
  it('V-O3 an open-mic turn answered 404 adds no notice, leaves its body unread and the mic listens again', async () => {
    chatAnswer = { status: 404, body: { detail: `Agent ${AGENT_ID} not found` } };
    await openMic(false);

    await captainSays('hello');
    await act(async () => { await flush(); });

    expect(chatPosts()).toHaveLength(1);
    expect(chatResponses).toHaveLength(1);
    expect(getConversationState()).toBe('listening');
    expect(notice()).toBeNull();
    expect(chatResponses[0].json).not.toHaveBeenCalled();
  });

  // V-O4: the open mic in a 1:1 chat with no thread (a cold chat); the page's token is refused
  it('V-O4 a refused open-mic turn in a cold chat is shown above the composer and the mic listens again', async () => {
    window.history.replaceState({}, '', '/?token=stale');
    chatAnswer = { status: 401, body: { detail: 'invalid_token' } };
    await openMic(false, false);

    await captainSays('hello');

    expect(chatPosts()).toHaveLength(1);
    await waitFor(() => expect(notice()?.textContent).toBe(REFUSED));
    expect(getConversationState()).toBe('listening');
    expect(conversation().some((message) => message.role === 'system')).toBe(false);
  });

  // V-N0 (guard): no token in the page
  it('V-N0 with no token in the page the open-mic post has no Authorization header', async () => {
    chatAnswer = { status: 200, body: { response: 'Open-mic answer.' } };
    await openMic(false);

    await captainSays('hello');

    const posts = chatPosts();
    expect(posts).toHaveLength(1);
    expect(posts[0].headers.has('Authorization')).toBe(false);
    expect(posts[0].headers.get('Content-Type')).toBe('application/json');
  });

  // V-F1: the Captain's typed message to f9-host is unanswered when he switches to f9-other and speaks; the route
  // refuses both (the same page, so the same answer), f9-other's first. The older refusal must not take the one slot.
  it('V-F1 an older typed refusal of one agent does not erase the newer open-mic refusal of the agent shown', async () => {
    localStorage.setItem(`hxi_chat_mic_mode_${OTHER_ID}`, 'conversation');
    localStorage.setItem(`hxi_chat_tts_${OTHER_ID}`, '0');
    seedCold(false);
    const route = vi.mocked(global.fetch).getMockImplementation();
    const held: Array<() => void> = [];
    vi.mocked(global.fetch).mockImplementation((input, init) => {
      if (String(input) === CHAT_URL && init?.method === 'POST') {
        const late = answer(401, { detail: 'missing_or_malformed_authorization' });
        chatResponses.push(late);
        return new Promise<Response>((resolve) => { held.push(() => resolve(late)); });
      }
      if (String(input) === OTHER_CHAT_URL && init?.method === 'POST') {
        const refused = answer(401, { detail: 'missing_or_malformed_authorization' });
        chatResponses.push(refused);
        return Promise.resolve(refused);
      }
      return route!(input, init);
    });
    try {
      const view = render(<ProfileChatTab agentId={AGENT_ID} />);
      await act(async () => { await flush(); });
      expect(useStore.getState().threadIdByAgent.has(AGENT_ID)).toBe(false);
      expect(notice()).toBeNull();

      sendTyped('to host');
      await act(async () => { await flush(); });
      expect(chatPosts().map((post) => post.body.message)).toEqual(['to host']);
      expect(held).toHaveLength(1);

      await act(async () => { view.rerender(<ProfileChatTab agentId={OTHER_ID} />); await flush(); });
      await waitFor(() => expect(getConversationState()).toBe('listening'));
      await act(async () => { await flush(); });
      expect(getConversationState()).toBe('listening');
      expect(hardware.transcripts.size).toBe(1);
      expect(notice()).toBeNull();

      await captainSays('to other');
      expect(chatResponses).toHaveLength(2);
      await waitFor(() => expect(notice()?.textContent).toBe(REQUIRED));

      await act(async () => { for (const release of held.splice(0)) release(); await flush(); });
      await act(async () => { await flush(); });
      expect(chatResponses[0].json).toHaveBeenCalled();
      expect(screen.getByPlaceholderText('Message...')).toHaveProperty('disabled', false);
      expect(notice()?.textContent).toBe(REQUIRED);

      await act(async () => { view.rerender(<ProfileChatTab agentId={AGENT_ID} />); await flush(); });
      expect(notice()).toBeNull();
      expect(conversation()).toEqual([{ role: 'user', text: 'to host' }]);
    } finally {
      for (const release of held.splice(0)) release();
    }
  });

  // V-F2: the page's token cannot be read on the vessel yet (BF-908's lock); the Captain's spoken turn to f9-host is
  // unanswered when he types to the same agent; the typed send is answered (the lock has cleared), then the spoken
  // turn's older 403 arrives. It must not bring a notice back over the newer, answered turn.
  it('V-F2 an older open-mic refusal that arrives after a newer typed send of the same agent is not shown', async () => {
    window.history.replaceState({}, '', `/?token=${TOKEN}`);
    await openMic(false, false);
    const route = vi.mocked(global.fetch).getMockImplementation();
    const held: Array<() => void> = [];
    let chatCalls = 0;
    vi.mocked(global.fetch).mockImplementation((input, init) => {
      if (String(input) === CHAT_URL && init?.method === 'POST') {
        chatCalls += 1;
        if (chatCalls === 1) {
          const late = answer(403, { detail: 'crew_scope_token_unavailable' });
          chatResponses.push(late);
          return new Promise<Response>((resolve) => { held.push(() => resolve(late)); });
        }
      }
      return route!(input, init);
    });
    try {
      await captainSays('spoken');
      const spoken = chatPosts();
      expect(spoken.map((post) => post.body.message)).toEqual(['spoken']);
      expect(spoken[0].headers.get('Authorization')).toBe(`Bearer ${TOKEN}`);
      expect(held).toHaveLength(1);
      expect(getConversationState()).toBe('submitted');

      sendTyped('typed');
      await act(async () => { await flush(); });
      expect(chatPosts().map((post) => post.body.message)).toEqual(['spoken', 'typed']);
      expect(screen.getByPlaceholderText('Message...')).toHaveProperty('disabled', false);
      expect(notice()).toBeNull();

      await act(async () => { for (const release of held.splice(0)) release(); await flush(); });
      await act(async () => { await flush(); });
      expect(chatResponses[0].json).toHaveBeenCalled();
      expect(getConversationState()).toBe('listening');
      expect(notice()).toBeNull();
    } finally {
      for (const release of held.splice(0)) release();
    }
  });
});
```

**TG (append to `ui/src/components/profile/__tests__/ProfileChatTab.callGreeting.bf1023.test.tsx`, `:376-385`):**
```
<<<<<<< SEARCH
      .toEqual([['agent', NOW_S - 3600], ['user', NOW_S - 90]]);
    expect(greetingPosts()).toBe(0);

    await startCall();

    expect(greetingPosts()).toBe(0);
  });
});
=======
      .toEqual([['agent', NOW_S - 3600], ['user', NOW_S - 90]]);
    expect(greetingPosts()).toBe(0);

    await startCall();

    expect(greetingPosts()).toBe(0);
  });
});

describe('BF-1102 (#2034 F9) -- the call greeting carries the page\'s crew-scope token', () => {
  afterEach(() => { window.history.replaceState({}, '', '/'); });

  // G-B1: the page was opened with ?token=
  it('G-B1 the greeting post carries the page token as a bearer', async () => {
    window.history.replaceState({}, '', '/?token=tok-f9');
    seed();
    await mount();
    expect(greetingPosts()).toBe(0);

    await startCall();

    expect(greetingPosts()).toBe(1);
    const calls = (globalThis.fetch as unknown as { mock: { calls: Array<[unknown, RequestInit?]> } }).mock.calls;
    const greeting = calls.find(([url, init]) => String(url) === `/api/agent/${AGENT_ID}/chat` && init?.method === 'POST');
    expect(new Headers(greeting?.[1]?.headers).get('Authorization')).toBe('Bearer tok-f9');
  });
});
>>>>>>> REPLACE
```

**TW (append to `ui/src/components/wardroom/__tests__/WardRoomThreadDetail.bf812.test.tsx`, `:184-188`):**
```
<<<<<<< SEARCH
    // Captain post + agent post, exactly as before.
    expect(wardRoomPosts().length).toBe(2);
    expect(screen.queryByTestId('wardroom-dm-policy-denial')).toBeNull();
  });
});
=======
    // Captain post + agent post, exactly as before.
    expect(wardRoomPosts().length).toBe(2);
    expect(screen.queryByTestId('wardroom-dm-policy-denial')).toBeNull();
  });
});

describe('BF-1102 (#2034 F9) -- the DM post carries the page\'s crew-scope token; a crew-scope refusal says what to do', () => {
  afterEach(() => { window.history.replaceState({}, '', '/'); });

  function chatInit(): RequestInit | undefined {
    return vi.mocked(globalThis.fetch).mock.calls
      .find(([input, init]) => String(input) === `/api/agent/${AGENT}/chat` && init?.method === 'POST')?.[1];
  }

  // W-B1: the page was opened with ?token=
  it('W-B1 the DM post carries the page token as a bearer', async () => {
    window.history.replaceState({}, '', '/?token=tok-f9');
    render(<WardRoomThreadDetail />);

    await sendMessage();
    await sendSettles();

    expect(chatInit()).toBeDefined();
    expect(new Headers(chatInit()?.headers).get('Authorization')).toBe('Bearer tok-f9');
  });

  // W-N0 (guard): no token in the page
  it('W-N0 with no token in the page the DM post has no Authorization header', async () => {
    render(<WardRoomThreadDetail />);

    await sendMessage();
    await sendSettles();

    expect(chatInit()).toBeDefined();
    const headers = new Headers(chatInit()?.headers);
    expect(headers.has('Authorization')).toBe(false);
    expect(headers.get('Content-Type')).toBe('application/json');
  });

  // W-R1: the route's crew-scope check refuses a page with no token
  it('W-R1 a crew-scope refusal says what to do and posts nothing to the thread', async () => {
    chatReply = { status: 401, body: { detail: 'missing_or_malformed_authorization' } };
    render(<WardRoomThreadDetail />);

    await sendMessage();
    await sendSettles();

    expect(calls.some((c) => c.url === `/api/agent/${AGENT}/chat`)).toBe(true);
    expect(wardRoomPosts()).toHaveLength(0);
    expect(screen.getByTestId('wardroom-dm-policy-denial').textContent)
      .toContain('The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.');
  });
});
>>>>>>> REPLACE
```

**Green guards (existing files, unchanged):** the files of Run A and Run B (§7) other than TU, TV, TG and TW. The ones that pin the four sites' existing behaviour:
- `conversationController.test.ts:343-362` (URL and body), `:420-432` (non-OK without a status returns to listening);
- `WardRoomThreadDetail.bf812.test.tsx:121-187` (BF-812's refusal, the 4xx text with "403", the 5xx fallback);
- `ProfileChatTab.bf718.test.tsx:440-459` (BF-812's denial in the chat);
- `ProfileChatTab.ad1062.test.tsx:180-183` (`system_trigger: true` in source).

## 5. Enumeration (for the reviewer)

- **The route's UI callers:** `conversationController.ts:660`, `ProfileChatTab.tsx:1443`, `:2291`, `WardRoomThreadDetail.tsx:126` (Absence row 1).
- **`crewScopeFetch`'s production importers after this change:**
  - `hooks/useFaultReports.ts:6`, `audio/ttsPlaybackSignal.ts:4`, `components/perception/hearingApi.ts:6`, `components/profile/lessons/lessonsApi.ts:7`;
  - plus `conversationController.ts`, `ProfileChatTab.tsx` and `WardRoomThreadDetail.tsx`.
  - No test mocks the module (Absence row 3).
- **`ArmOptions` producers:** `ProfileChatTab.tsx:2484` (the meeting arm, which passes `submitTranscript`, so the built-in POST never runs) and `:2566` (the 1:1 arm, which gains `onRefused`).
- **`crewScopeAttemptRef`:** written by `sendText` (P-E6) and the 1:1 arm's `onTranscript` (P-E4); read by the send's refusal (P-E3) and the arm's `onRefused` (P-E4). A call turn goes through `sendText`, so it takes its attempt there.
- **Readers as text** (`Grep "import\.meta\.glob|\?raw['\"]|readFileSync" ui/src`):
  - `ProfileChatTab.tsx?raw` is read by `voice.balancedEnd:20`, `a2ui:26`, `ad1062:10`, `ad1075:6`, `audioControl:82`, `voicewave:12` and `threadTranscript:28`.
  - `singleEntry.guard.ad1308.test.ts:9-11` globs every production source for `openAgentProfile|openGroupChatThread|openWardRoom`, which §3 does not write.
- **Mirror tests** that hold their own copy of the old request: `ProfileChatTab.groupsend:72`, `a2ui:57`, `ad1062:38`, `ProfileChatTab.personality:21`, `ProfileChatTab.threadId:31`, `threadId-prop:39`, `useStore.threadTitle:15`, `MeetingMic.routing:48`. They are unchanged (§9, stated limits).

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in its file at stage `final`.
- The baseline passes first, and the file is restored after every row.
- Each row runs only the file of its named case.
- Record the base tree and the sha256 of each mutated file; this is the campaign of record.

**H (the header dropped):** `new` is `old` with `jsonPost(` replaced by `((url: string, body: unknown) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }))(`.

**Files:** `ctrl` = `conversationController.ts`; `pct` = `ProfileChatTab.tsx`; `wr` = `WardRoomThreadDetail.tsx`; `util` = `crewScopeFetch.ts`.

| Row | File | `new` | Killed by |
|---|---|---|---|
| R1 | ctrl | H | V-O1 (TV) |
| R2 | ctrl | below | V-O2 (TV) |
| R3 | ctrl | (empty) | V-O2 (TV) |
| R4 | pct | H | V-S1 (TV) |
| R5 | pct | below | V-S2 (TV) |
| R6 | pct | H | G-B1 (TG) |
| R7 | pct | (empty) | V-O2 (TV) |
| R8 | wr | H | W-B1 (TW) |
| R9 | wr | below | W-R1 (TW) |
| R10 | util | (empty) | U1 (TU) |
| R11 | util | below | U2 (TU) |
| R12 | util | below | U2 (TU) |
| R13 | pct | (empty) | V-S2 (TV) |
| R14 | pct | (empty) | V-O2 (TV) |
| R15 | pct | (empty) | V-S3 (TV) |
| R16 | pct | below | V-S3 (TV) |
| R17 | ctrl | below | V-O3 (TV) |
| R18 | pct | (empty) | V-F1 (TV) |
| R19 | pct | (empty) | V-F2 (TV) |
| R20 | pct | below | V-F1 (TV) |
| R21 | pct | below | V-F2 (TV) |

```
R1  old: "    const resp = await jsonPost(`/api/agent/${owner.agentId}/chat`, { message: trimmed, history }); // BF-1102: the page's crew-scope token"
R2  old: "      if (resp.status === 401 || resp.status === 403) {"
    new: "      if (resp.status === 401) {"
R3  old: "          try { owner.opts.onRefused?.(refusal); } catch (err) { console.warn('[voice] BF-1102: the crew-scope refusal notice of a conversation arm failed; the refusal is not shown.', err); }"
R4  old: "      const res = await jsonPost(`/api/agent/${requestAgentId}/chat`, requestBody); // BF-1102: the page's crew-scope token"
R5  old: "      if (sendRefusal !== null) {"
    new: "      if (sendRefusal === '') {"
R6  old: "      const res = await jsonPost(`/api/agent/${requestAgentId}/chat`, { message: CALL_OPEN_TRIGGER, system_trigger: true, thread_id: tid });"
R7  old: "        setCrewScopeNotice({ agentId: armAgentId, text: notice });"
R8  old: "      const res = await jsonPost(`/api/agent/${targetAgentId}/chat`, {"
R9  old: "          setDenial(crewScopeRefusal(res.status, data) ?? `The server refused this request (${res.status}). Nothing was sent.`);"
    new: "          setDenial(`The server refused this request (${res.status}). Nothing was sent.`);"
R10 old: "  if (status === 401 && code === 'missing_or_malformed_authorization') return CREW_SCOPE_TOKEN_REQUIRED;"
R11 old: "  if (status === 401 && code === 'invalid_token') return CREW_SCOPE_TOKEN_REFUSED;"
    new: "  if (code === 'invalid_token') return CREW_SCOPE_TOKEN_REFUSED;"
R12 old: "  if (status === 403 && code === 'crew_scope_token_unavailable') return CREW_SCOPE_TOKEN_UNAVAILABLE;"
    new: "  if (code === 'crew_scope_token_unavailable') return CREW_SCOPE_TOKEN_UNAVAILABLE;"
R13 old: "        setCrewScopeNotice({ agentId: requestAgentId, text: sendRefusal });"
R14 old: "        setCrewScopeNotice(null); // BF-1102: a new open-mic turn; a refusal of it shows its own notice"
R15 old: "    setCrewScopeNotice(null); // BF-1102: a new attempt; a refusal of it shows its own notice"
R16 old: "      {crewScopeNotice !== null && crewScopeNotice.agentId === agentId && ("
    new: "      {crewScopeNotice !== null && ("
R17 old: "      if (resp.status === 401 || resp.status === 403) {"
    new: "      if (resp.status >= 400) {"
R18 old: "        if (crewScopeAttemptRef.current !== crewScopeAttempt) return; // BF-1102: a newer send or open-mic turn owns the notice"
R19 old: "        if (crewScopeAttemptRef.current !== armNoticeAttempt) return; // BF-1102: a newer attempt owns the notice"
R20 old: "        armNoticeAttempt = ++crewScopeAttemptRef.current; // BF-1102: this open-mic turn is now the latest attempt"
    new: "        armNoticeAttempt = crewScopeAttemptRef.current;"
R21 old: "    const crewScopeAttempt = ++crewScopeAttemptRef.current; // BF-1102: this send is now the latest attempt"
    new: "    const crewScopeAttempt = crewScopeAttemptRef.current;"
```
- Totals: 21 rows (4 ctrl, 12 pct, 2 wr, 3 util). The quotes in the block delimit each line and are not part of it.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB)

**Run M1 (4 files):** TU, TV, `src/components/profile/__tests__/ProfileChatTab.callGreeting.bf1023.test.tsx`, `src/components/wardroom/__tests__/WardRoomThreadDetail.bf812.test.tsx`.

**Run A (12 files):**
- `src/utils/__tests__/crewScopeFetch.refusal.f9.test.ts`
- `src/utils/__tests__/crewScopeFetch.test.ts`
- `src/components/profile/__tests__/ProfileChatTab.crewScope.f9.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.callGreeting.bf1023.test.tsx`
- `src/components/wardroom/__tests__/WardRoomThreadDetail.bf812.test.tsx`
- `src/audio/__tests__/conversationController.test.ts`
- `src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.bf718.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.ad1062.test.tsx`
- `src/__tests__/WardRoomThreadDetail.attach.test.tsx`
- `src/__tests__/WardRoomDmSync.test.tsx`
- `src/__tests__/voiceE2E.smoke.test.tsx`

**Run B (12 files):**
- `src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.bf1027.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.voicewave.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.threadTranscript.test.tsx`
- `src/__tests__/ProfileChatTab.test.tsx`
- `src/__tests__/ProfileChatTab.bf292.test.tsx`
- `src/__tests__/liveToolProgress.shells.test.tsx`
- `src/audio/__tests__/conversationController.group.test.ts`
- `src/audio/__tests__/voice.balancedEnd.test.tsx`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`

No `tsc` while a gate runs.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's, then §3's | From the saved prompt, on the base: write TU and TV and apply TG and TW (stage `tests`), then apply §3's blocks (stage `final`), each SEARCH matched once on the working-tree (CRLF) form; check each §6 `old` once in stage `final` | the base tree; the eight files' sha256 per stage |
| M1 | Builder | TU, TV, TG, TW | Write and apply them on the base; run Run M1. §4's table must hold; a departure from it is a hard stop | each case's result and its first failing assertion; the four files' sha256 against stage `tests` |
| M2 | Builder | U-E1, C-E1 to C-E3, P-E1 to P-E8, W-E1 to W-E3 | Run A, then Run B: all green | each run's counts and warning lines; the four production files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 (the runner's dry run first) | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - No `git stash`; stage by path.
  - If V-S1, V-S2, V-O1, V-O2, V-O3, V-O4, V-N0 or V-F2 fails at its `openMic` premise (not `listening`, no transcript listener, or the thread state), V-S3 at its no-thread premise, or V-F1 or V-F2 at a premise asserted before or right after the held answer is released, stop and report. That is a harness finding for the Architect, not a red case.
- **Re-runs:** if a mutated file's sha256 changes after the campaign, rerun that file's rows. If a review round changes a block, emit the oracle again before the Builder applies it.

## 8. What does not change

- **The route and the server:** the main lane adds `Depends(require_crew_scope)` after this merges.
- The comment at `ProfileChatTab.tsx:2050-2053` (AD-917's solo path) is unchanged.
- **The Ward Room's fallback** (transport failure or 5xx).
- **`crewScopeFetch`'s existing functions** and their callers.
- **`GET /chat/history`** (`ProfileChatTab.tsx:1659`) and `SelfImageTab.tsx:100`.

## 9. Follow-ups

**Settled here:** #2034 F9, the UI half. The route change is the main lane's; F9 stays open.

**Considered, deferred (the orchestrator records each on #2034 as a new item after a duplicate search; §11 step 6; the PR lists them):**
- **`GET /api/agent/{id}/chat/history`** (`agents.py:3966-3989`) has no crew scope and returns the agent's recall of the Captain's 1:1s. This is confidentiality, not F9's forgery. Its UI site sends no bearer (`ProfileChatTab.tsx:1659`).
- **`SelfImageTab.tsx:100`** reads `GET /avatar-telemetry`, which has `require_crew_scope` (`agents.py:1998-2002`), with no bearer.
- **Two write routes that take a client-supplied Captain author and have no crew scope:** `POST /api/threads/{id}/messages` (`threads.py:457`; `ProfileChatTab.tsx:2099-2108`) and `POST /api/wardroom/threads/{id}/posts` (`wardroom.py:331`; `WardRoomThreadDetail.tsx:97-104`). They belong to the main lane, beside F9.
- **The page's `?token=` convention** (AD-722b-1, AD-706a, AD-1378) keeps the token in the page address. OWASP advises against tokens in URLs (history, logs, `Referer`). This wave puts it only in a same-origin header; the address itself is unchanged.

**Stated limits (not deferred):**
- The eight mirror tests (§5) keep copies of the old request.
- Two open-mic turns of one arm can overlap: the controller posts every non-empty transcript the 1:1 arm hears, even while its last post is unanswered (`conversationController.ts:603-660`; the only state check is `inactive`, `:607`). `onRefused` carries no turn identity, so within one arm the fence follows the latest transcript, and an older turn's refusal that arrives after a newer turn of that arm started is shown. Both turns carry the page's one token, so they get the same answer unless the vessel's token state changes between them (BF-908's lock clears); then the older turn's true refusal shows until the next turn. Closing it needs a turn identity on `ArmOptions.onRefused`.
- The desktop shell opens the HXI without `?token=` (Absence row 6). The consequence of that falls on the main lane's route change and is named in §11 step 6's text.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1102 (#2034 F9, the UI half), UI only. The four UI sites that post to `POST /api/agent/{agent_id}/chat` send the page's crew-scope token through `jsonPost`. A refusal by `require_crew_scope` is shown above the composer in the chat and for the open-mic voice turn (a new `ArmOptions.onRefused`), with or without an active thread, and the Ward Room's strip names it. Contract: `prompts/bf-1102-dm-posts-send-crew-scope-token.md`, section 2.
>
> **Verify these properties:**
> 1. Each of `conversationController.ts`'s built-in POST, ProfileChatTab's greeting and send, and the Ward Room DM sends `Authorization: Bearer <t>` exactly when the page address has `?token=<t>`, and no Authorization header otherwise. The method, `Content-Type` and body are unchanged (V-S1, V-O1, G-B1, W-B1, V-N0, W-N0).
> 2. `crewScopeRefusal` returns its text only for 401 `missing_or_malformed_authorization`, 401 `invalid_token` and 403 `crew_scope_token_unavailable`, and `null` for every other status or code, including `intent_denied` (U1, U2).
> 3. A crew-scope refusal of the chat send shows the `bf1102-crew-scope-notice` strip above the composer, in a warm thread (V-S2) and in a chat with no thread (V-S3), and adds no agent, system or transcript row. The strip hides while another agent is shown and is cleared when the next send or open-mic turn starts (V-S3, V-O2). A refusal is written only while its attempt (a send past `sendText`'s guards, or a transcript of the 1:1 arm) is still the latest from this view, so a late answer of another agent, or of the same agent's other path, neither replaces a newer turn's notice nor brings one back (V-F1, V-F2); within one arm the fence follows the latest transcript (§9). BF-812's intent refusal is handled as before (`ProfileChatTab.bf718.test.tsx:440-459`).
> 4. Among non-OK answers, the controller reads the body only on a 401 or 403 (a 404's body is not read: V-O3). It calls `onRefused` only for a crew-scope refusal, logs a failed `onRefused` with `console.warn` (by reading), checks ownership after each await and after the callback, and returns to listening on every non-OK answer (V-O2, V-O4, `conversationController.test.ts:420-432`).
> 5. The Ward Room shows the crew-scope text for those three refusals and BF-812's text for any other 4xx. It posts nothing to the thread on any 4xx, and still falls back on a 5xx (W-R1, `WardRoomThreadDetail.bf812.test.tsx:121-187`).
> 6. Each new case asserts its premise first, its title starts with its case id, and every case that sets `?token=` restores `/` in an `afterEach`.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; in this order)

**Before step 3:** `grep -c -F "### BF-1102 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's results, the run counts, the campaign of record and any departures.
2. **`PROGRESS.md`:** a new top entry dated with the host's local date. The heading's first 120 characters must not contain the word `open`. The heading: `**BF-1102 (<date>), #2034 F9 -- the HXI's direct-message posts carry the page's crew-scope token, and a crew-scope refusal is shown, not dropped.**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; the Captain rebuilds `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - **The Captain sees** (§12);
   - "the UI half of F9; the route's `Depends(require_crew_scope)` is the main lane's next step";
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1102 -- the HXI's direct-message posts send the page's crew-scope token, and a crew-scope refusal is shown (`<date>`, #2034 F9)
   - **The rule.** Every UI post to `POST /api/agent/{agent_id}/chat` goes through `jsonPost` (crewScopeFetch), so it carries `Authorization: Bearer <t>` when the page address has `?token=<t>` and no Authorization header otherwise. A refusal by `require_crew_scope` (401 `missing_or_malformed_authorization` or `invalid_token`, 403 `crew_scope_token_unavailable`), matched on status and code together, is shown in the Captain's words: a strip above the composer in the chat and for the open-mic voice turn (component state, so it shows with or without an active thread; one slot, written only for the latest send or open-mic turn), the Ward Room's refusal strip. A refused call greeting stays quiet.
   - **Why.** #2034 F9 (moved from #2200): the route labels a message "captain" for any caller that reaches it; the UI must send the token before the main lane gates the route, or the HXI's own DMs fail, silently or as a false "(no response)".
   - **Not covered.** The route change (main lane); `GET /chat/history`; `SelfImageTab`'s telemetry read; the two Captain-labelled write routes without crew scope (recorded on #2034).
   - **Rejected.** A shared postAgentChat helper; a page-level "no token" banner; reading the body for every non-OK answer in the controller; matching on the status alone; the notice as a row in the per-agent buffer (hidden in a warm thread, and sent as the agent's history) or in the thread's messages (dropped by the next transcript load); notices kept per agent (an older answer of the same agent still lands).
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`:** no row. The change is UI plumbing and no row was examined.
6. **#2034, after the merge (the orchestrator owns GitHub; #2034 stays open).**
   - Post a comment on #2034 that says: `UI half done by BF-1102 in pull request #<n> (merge commit <sha>, <date>). The route change is the main lane's. Contract: prompts/bf-1102-dm-posts-send-crew-scope-token.md.`
   - Post this comment for the main lane, filled in:

     > HXI lane. The UI half of F9 is merged (BF-1102, PR #<n>, merge commit <sha>). **What the UI sends:** all four `POST /api/agent/{agent_id}/chat` sites (`conversationController.ts`, `ProfileChatTab.tsx` greeting and send, `WardRoomThreadDetail.tsx`) send `Authorization: Bearer <t>` when the HXI page address carries `?token=<t>`, and no Authorization header otherwise; same-origin, `redirect: 'error'`, `cache: 'no-store'`; no `?token=` on the request URL. **What it expects:** `require_crew_scope`'s answers: 401 `{"detail":"missing_or_malformed_authorization"}`, 401 `{"detail":"invalid_token"}`, 403 `{"detail":"crew_scope_token_unavailable"}` (`auth.py:53`, `:68`, `:72`). The UI matches status and code; any other 401/403 body gets the generic handling. So gate with `Depends(require_crew_scope)` unchanged, ahead of the handler body. **Without a token:** pass-through as today, except BF-908's lock: a vessel with no configured token whose keyring is unreadable or not yet read will answer this route 403 after your change (`credential_store.py:515-521`); the UI then says "The crew-scope token cannot be read on the vessel. Nothing was sent." **Consumers to check in your change:** `ui/e2e/ad1192-owned-steps.spec.ts:294` and `:427` post to the route with Playwright's request client and no bearer (the spec sets a token through `/__ad1192__/auth` at `:1259-1261`); backend tests that post to the route with a token configured; the desktop shell opens the HXI without `?token=` (nothing in `desktop/src`), so on a token install its DMs will be refused (shown, not silent): name it in your PR. **Same reach, not in F9:** `POST /api/threads/{id}/messages` (`threads.py:457`, role `captain` from the body) and `POST /api/wardroom/threads/{id}/posts` (`wardroom.py:331`, `author_id: 'captain'`). Keep `belief_revision.captain_counts_as_source` false until those are gated too.
   - File §9's four deferrals as new items, numbered after #2034's highest item id, after a duplicate search, under its filing policy.
7. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
8. **One documents commit,** staged by path. Verify that `gen_ad_ledger.py --check` exits 0 and `grep -c -F "### BF-1102 -- " DECISIONS.md` prints 1.

## 12. PR text rules and the live check

**Title:** `HXI chat: direct messages carry the crew-scope token from the page address, and a crew-scope refusal is shown` (no `AD-` or `BF-`, and none of close, fix or resolve).

**Body:**
- UI only. The Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- Decided by the Architect:
  - all four sites post through `jsonPost`;
  - a crew-scope refusal is shown above the composer in the chat and for the open-mic voice turn, with or without an active thread, and is named in the Ward Room's strip;
  - the notice is one slot for the latest send or open-mic turn: a late answer to an older turn, of another agent or of the other path (typed or spoken), does not replace or bring back a newer turn's notice;
  - the call greeting stays quiet on a refusal.
- The order of work: this is the UI half of #2034 F9. The main lane adds `Depends(require_crew_scope)` to the route after this merges.
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check below.
- Follow-ups: §9's deferrals, as recorded on #2034.
- `Refs #2034`, with no closing word. It closes no issue.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers. **Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing; run the same pattern over the title and the body.

**What a person can observe.** Until the main lane's route change, the request header in the browser's developer tools (the live check below): the route does not yet declare `require_crew_scope` (`agents.py:2966-2967`). The whole chain (a refusal shown, a DM with the token answered) shows only on a vessel with a crew-scope token configured, after the route change.

**The live check (the Captain's actions, after the merge and before the main lane's route change; optional).**

Prerequisites:
1. In `D:\ProbOS`, pull `main`, run `cd ui; npm run build`, then hard-refresh the HXI (Ctrl+Shift+R). No vessel restart.
2. Chrome or Edge, with developer tools (F12) open on the Network tab.

Steps:
1. Open the HXI with `?token=<the vessel's crew-scope token>` added to its address. If the vessel has none, use `tok-f9`. Send Ezri a typed message in her chat. Expected: the request named `chat` shows the request header `Authorization: Bearer <what you typed>`. Ezri answers as usual.
2. Open the HXI without `?token=`. Send her another message. Expected: the `chat` request has no `Authorization` header, and she answers as usual.
3. Paste what each step showed on #2034, labelled by step.

| Result | Decision |
|---|---|
| Steps 1 and 2 as expected | the typed send carries the header as §2 item 1 says; acceptance is §13 |
| Step 1: no `Authorization` header | defect |
| Step 2: an `Authorization` header | defect |
| Either step: no answer | check the vessel first; the route does not check the token until the main lane's change |

**Without the Captain:** the orchestrator can run Playwright against a worktree on the vite dev server (`npx vite --host 127.0.0.1 --port <a free port>`), whose store is `window.__store` in a dev build only (`useStore.ts:4346-4349`). The run seeds the store through it (the agents, Ezri among them; for the Ward Room, its DM detail and the DM channel) and calls `openAgentProfile`, as the recorded runs did, after dismissing the "Welcome to ProbOS" overlay. Its proxy forwards `/api` requests and `/ws` sockets to `127.0.0.1:18900` (`ui/vite.config.ts:8-14`), so the run answers every request and every socket the page opens inside the browser:
- `page.route('**/api/**')` answers each request. One the list below does not name is logged by method and URL; a `GET` gets 404 unless a step's view needs a fixture (never `{}` where the page reads a list: `GET /api/wardroom/dms` is read as one, `useStore.ts:2710-2716`, and `{}` there crashed the page at load, `WardRoomPanel.tsx:194`), and any other method fails the run. `page.routeWebSocket('**/ws/events**', () => {})` and `page.routeWebSocket('**/avatar-telemetry**', () => {})` answer the page's sockets without connecting to the server: the event socket (`useWebSocket.ts:10`, `:29`) and the fleet avatar stream, opened at start and in the call (`useFleetAvatarTelemetry.ts:42`, `:105`; `CognitiveCanvas.tsx:89`, `MeetingView.tsx:306`).
- `POST **/api/agent/*/chat`: 200 `{response: 'stub reply'}` when `authorization` is `Bearer tok-f9`, otherwise 401 `{detail: 'missing_or_malformed_authorization'}`.
- `POST **/api/agent/*/thread` (the call start, `threadApi.ts:637-654`): a default 1:1 thread for Ezri (participants the Captain and Ezri, `metadata.is_default: true`); `GET **/api/threads/*/messages*`: `{messages: []}`; `GET **/api/threads/*` (the thread read, where a 404 reads as a missing thread, `threadApi.ts:614-624`): that same default thread; `POST **/api/wardroom/threads/*/posts`: 200 `{}`; `POST **/api/audio/tts-playback` (sent when the page speaks a reply, `ttsPlaybackSignal.ts:3-7`): 200 `{}`; `PATCH **/api/threads/*` (the call's state change; `threadApi.ts:563-579` keeps an answer only when it has a string `id`, `:575`): 200 with that same default thread (its `id` and participants) and `metadata` `{is_default: true, meeting_active: <the request body's meeting_active>}`, as `ProfileChatTab.callGreeting.bf1023.test.tsx:150-157` answers.
- Opened with `?token=tok-f9`, before any message: call-start → Audio. First the call is live: the `PATCH` request's body has `meeting_active: true` and the call view's `meeting-presence` element shows (`MeetingView.tsx:382`; the view renders only while the thread's `metadata.meeting_active` is set, `ProfileChatTab.tsx:1120-1122`, `:2932`). Then the request with `system_trigger: true` carries the header. The greeting goes first because a Captain or agent message in the last 30 minutes suppresses it (`ProfileChatTab.tsx:1440`, `callGreetingRecency.ts:7`). Then a typed message: Ezri's chat shows "stub reply". The Ward Room DM's request carries the header.
- Opened without a token: a typed message in Ezri's chat before any call (no thread: the cold case), then call-start → Audio, which installs the thread (`ProfileChatTab.tsx:1495`); the call is live by the same check; then another typed message (the warm case). Each time the `bf1102-crew-scope-notice` strip shows the crew-scope text and no "(no response)" appears. The Ward Room's strip shows the same text.
- The open-mic voice turn needs the local speech model and a microphone; TV's V-O cases cover it.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists the 4 production files, the 2 new and 2 changed test files of §4, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
3. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1102 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [OWASP, Information exposure through query strings in URL](https://owasp.org/www-community/vulnerabilities/Information_exposure_through_query_strings_in_url) and the [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): tokens in a URL leak through history, logs and `Referer`. **Considered, deferred** (§9): the HXI's `?token=` page convention predates this change, and this wave sends the token only in a same-origin header.
- `docs/research/reference-projects.md`: not examined. This is ProbOS plumbing with no outside analogue to review.
- Internal: AD-722b-1 (`require_crew_scope`), AD-706a (the query fallback), BF-908 (the keyring lock), AD-1378 (`crewScopeFetch`), BF-812 (refusals are not rerouted; `policyDenial`), BF-1010 (refusal texts in the Captain's words, `BridgeFaults.tsx:62-77`).
- Blind spots settled:
  - a 403 that is an intent refusal (U2, and keying on the code);
  - the chat send's false "(no response)" (V-S2);
  - the open-mic turn's silent return (V-O2);
  - a notice the displayed transcript would not show in a warm thread (V-S2, V-O2; cold: V-S3, V-O4);
  - a notice row sent back as the agent's history (V-S2, V-S3, V-O2, V-O4: no system row in the per-agent buffer);
  - a 404's body read before listening again (V-O3, R17);
  - a late answer that replaces or brings back a newer turn's notice, across agents and across the typed and spoken paths (V-F1, V-F2, R18 to R21); the overlap of two open-mic turns of one arm is §9's stated limit.
- Blind spots for the main lane: §11 step 6's text (the BF-908 lock on a vessel with no configured token, the e2e posts, the desktop shell).

## 15. Verified Against Codebase (2026-12-21 at tree `c395a4fc4924c8383df0d54e4f52fb56f0cb45f8`)

```
git log -3 --format="%H %s"   (c395a4fc4 BF-1099 M3; 67096300c; 6f02716a0 merge of origin/main)
git log HEAD..origin/main --oneline -- ui/   (nothing)
git diff --stat feba719de HEAD -- ui/src/audio/conversationController.ts ui/src/components/profile/ProfileChatTab.tsx ui/src/components/wardroom/WardRoomThreadDetail.tsx ui/src/utils ui/src/chat   (nothing)
git ls-tree HEAD <files>
  1ec8bab0ed2a3a04af3d1e8d40bd9304ca51e044 ui/src/audio/conversationController.ts
  e6a19c10e96582ea9a7131e09c2f6d2bd50dca23 ui/src/components/profile/ProfileChatTab.tsx
  fb314584c463b74ece6d8e6a23d10bd20401c48b ui/src/components/wardroom/WardRoomThreadDetail.tsx
  dcffbd96c40d6cbcd7a7299d70ed06abd0f24a30 ui/src/utils/crewScopeFetch.ts
  0bd8c66eeb0f974439ab1223bafb268a3ff40382 ui/src/chat/policyDenial.ts
  43b1cb68bce8360d1411338162e0861ac9ddaae5 ui/src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx
  e68075506ede9082d00b4ece60ce98aeaa8c07d6 ui/src/components/wardroom/__tests__/WardRoomThreadDetail.bf812.test.tsx
  c7b320b10a22953b6f423a840feeb6e67a2dc541 ui/src/utils/__tests__/crewScopeFetch.test.ts
crewScopeFetch.ts (Read, whole): 5-7 pageToken; 11-16 crewScopeFetch; 18-24 jsonPost; 27-33 readJson; 47-50 errorCode; 52-54 errorMessage
conversationController.ts (Read): 49-68 imports (68); 98-109 ArmOptions (108-109); 643-658 submitTranscript; 659-692 the built-in POST (660-664, 666-669, 687-692)
ProfileChatTab.tsx (Read): 11 policyDenial import; 1434-1456 triggerCallGreeting (1442-1448, 1453-1456); 1510 the call; 1657-1663 chat/history; 2050-2053; 2096-2127 group send (2099-2110); 2274-2296 send (2290-2296); 2361-2393 (2373-2378 BF-812, 2380 '(no response)'); 2434-2438 catch; 2453-2484 arm decision; 2511 submitTranscript; 2538-2565; 2566-2594 armOpts (2581-2584, 2594); 2732
  Grep "CALL_OPEN_TRIGGER|const data = await res\.json\(\);|\(no response\)"   (357, 1446; 1448, 2129, 2296; 2370, 2380)
  Grep "addAgentMessage\(armAgentId"   (2594 only)
  Grep "^      onTranscript: \(text: string\) => \{"   (2581 only)
  git show c395a4fc4:ui/src/components/profile/ProfileChatTab.tsx | grep -n -F   (2026-12-21, round-1 repair): 467 `const [sending`, 469 `const [heldUtterance`, 1440 `hasRecentExchange`, 1495 `setThreadForAgent(agentId`, 1975 `let unheldView` (one hit), 1987-1991 the history map, 3033 `bf1025-open-mic-released` (one hit); `crewScopeNotice` (no hit)
  ProfileChatTab.tsx at 219e28f9f (Read): 1008-1009 the displayed transcript; 2263-2271 the Captain's row in the thread; 3025-3042 the status strips
profileTranscript.ts (Read): 100-106 selectTranscriptMessages
useStore.ts (Read): 2507-2539 setThreadMessages (2510-2514 keeps rows not in the baseline); 2540-2545 appendThreadMessage
WardRoomThreadDetail.tsx at c395a4fc4 (grep): 75 denial state, 115 cleared at send, 380 the strip
conversationController.ts at c395a4fc4 (grep): 485 BF-1025's warn for a failed pause getter
conversationController.ts at c395a4fc4 (grep, round-2 repair): 603 `_onTranscript`; 607 its only state check (`inactive`); 635 `onTranscript` called before the post at 660; at c3 (Read) 343-368 `_setState` has no transition table
ProfileChatTab.tsx at c395a4fc4 (grep, round-2 repair): 1 `useRef` imported; 1421, 1441, 1452, 1980-1981, 2080, 2208 `greetTokenRef`; 2563 `let replyTurn = 0;` (one hit), 2564-2565; 2744 the arm effect's dependencies (no `sendText`, no `sending`); 3223 `disabled={sending}`; 1120-1122 `meetingActive` from `metadata.meeting_active`; 1502-1510 the call start (1506 installs only a non-null answer, 1510 greets regardless); 2932 `MeetingView` only while the call is live
MeetingView.tsx (Grep/Read): 338 `if (!thread) return null`; 382 `meeting-presence`
threadApi.ts (ui/src/components/sidebar, Read): 563-579 requestThreadPatch (575 keeps an answer only with a string `id`); 662-678 setMeetingActive
ProfileChatTab.callGreeting.bf1023.test.tsx (Read): 150-157 the PATCH answer
ProfileChatTab.pressStop.bf1025s2a.test.tsx (Read): 1434-1440 `getMockImplementation` and a held answer (the type-checked form V-F1 and V-F2 follow)
ProfileChatTab.bf1088.test.tsx (Grep): 301-305 the held-utterance strip asserted in a call; ProfileChatTab.bf718.test.tsx (Read): 283-287 sendTyped
threadApi.ts (Read): 637-654 getOrCreateAgentThread; callGreetingRecency.ts (Grep): 7 thirty minutes; ui/vite.config.ts (Read): 8-14 the proxy; ui/package.json: @playwright/test ^1.60.0
§12 recipe (Read/Grep): useStore.ts 2710-2716 the DM list (`data || []`), 4346-4349 `window.__store` in dev only; WardRoomPanel.tsx 194 `dmChannels.find`; useWebSocket.ts 10, 29 `/ws/events`; useFleetAvatarTelemetry.ts 42, 105 `/api/agent/avatar-telemetry/stream`; CognitiveCanvas.tsx 89 and MeetingView.tsx 306 its users; threadApi.ts 614-624 readThreadPresence (404 = missing); ttsPlaybackSignal.ts 3-7 the playback POST; vite 6.4.6 forwards a socket only for a `ws: true` or `ws:` target, so `/api` sockets are not proxied
WardRoomThreadDetail.tsx (Read): 9 import; 92-182 submitReply (97-105, 126-135, 142-158, 153-156, 163-170, 171-175)
policyDenial.ts (Read, whole): 30-38, 46-48
routers/auth.py (Read, whole): 31-72 require_crew_scope (52-53, 58-69, 71-72)
credential_store.py (Grep): 501-512 crew_scope_token; 515-521 crew_scope_locked
routers/agents.py (Read/Grep): 63 import; 69 router; 1998-2002, 2027-2033 the two crew-scope GETs; 2966-2967 agent_chat; 3019-3030 its 404/400/409; 3966-3989 chat/history
routers/threads.py (Grep/Read): 35 router; 266-270 start-work (crew scope); 457-462 append_message (none)
routers/wardroom.py (Grep): 21 router; 331-332 create_post (none)
routers (Grep "require_crew_scope" --count): 25 files, 147 occurrences; memory_graph.py none
BridgeFaults.tsx (Read): 60-78; LessonRecordings.tsx (Read): 131-141; SelfImageTab.tsx (Read): 99-109
conversationController.test.ts (Read): 13-130 mocks, helpers; 306-314 hooks; 343-362; 420-432
ProfileChatTab.bf1088.test.tsx (Read): 1-389 (33-85 mocks; 128-134; 171-215; 217-260; 271-298; 320-373)
ProfileChatTab.callGreeting.bf1023.test.tsx (Read): 1-385 (132-167 network; 169-202 seed, mount; 209-215; 227-233 startCall; 240-255 hooks; 369-385 tail)
WardRoomThreadDetail.bf812.test.tsx (Read, whole): 28-55, 68-118, 120-188
crewScopeFetch.test.ts (Read): 1-33 (replaceState token, afterEach reset)
ProfileChatTab.bf718.test.tsx (Read): 437-459
ProfileChatTab.ad1062.test.tsx (Grep): 17-41 mirror, 180-223 source scans (182)
ProfileChatTab.voicewave.test.tsx (Grep): 22; ProfileChatTab.threadTranscript.test.tsx (Read): 539-545
singleEntry.guard.ad1308.test.ts (Read): 1-25
ui/e2e/ad1192-owned-steps.spec.ts (Grep/Read): 294, 427 request.post to the route; 1255-1261 the token fixture; 1283-1290
navigation/roomUrl.ts (Grep): 131 replaceState keeps location.search
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py   (2026-12-21): CEILING AD-1433; NEXT AD-1434 (unused: this is a BF)
git log --all --format=%s | grep -oE "BF-1(099|1[0-9][0-9])"   (BF-1099 only, 7 lines)
gh issue list --state all --search "BF-1100 OR BF-1101 OR BF-1102 OR BF-1103 OR BF-1104 OR BF-1105 in:title"   (no BF-1100 to BF-1105 title)
prompts/bf-1{09,10,11}[0-9]*.md (Glob): up to bf-1099; PROGRESS.md (Grep "BF-1(09[5-9]|1[0-9][0-9])\b"): up to BF-1099; roadmap.md (Grep "BF-10[5-9][0-9]"): nothing
git log origin/main --since="3 days ago" --name-only -- ui/src/audio ui/src/components/profile ui/src/components/wardroom ui/src/utils ui/src/chat   (BF-1098, BF-1097, BF-1095, BF-1091, BF-1025 2b-1/2b-2/2b-4, BF-1023, BF-1029 S3 commits; all in this tree)
```

### Absence Verified (2026-12-21, tree `c395a4fc4`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | The UI reaches the route from four production sites only | `Grep "/chat['\"\`?]\|'/api/agent'\|\"/api/agent\|api/agent['\"]\|\+ ?['\"]/chat" ui --glob "!**/node_modules/**"` and `Grep "api/agent/" ui/src --glob "!**/__tests__/**"` | production: `conversationController.ts:660`, `ProfileChatTab.tsx:1443`, `:2291`, `WardRoomThreadDetail.tsx:126`; `IntentSurface.tsx:463`, `:921` are `/api/chat`; `ProfileChatTab.tsx:1659` is the GET; the rest are comments, tests, e2e and other `/api/agent/` paths | yes |
| 2 | No test reads the chat POST's headers, mode, redirect or cache | `Grep "\??\.(headers\|mode\|redirect\|cache)\|toHaveBeenCalledWith\([^)]*chat[^)]*\{\s*method" ui/src --glob "*.test.{ts,tsx}"` | `conversationController.test.ts:221`, `:284` (`objectContaining({method})`); the other hits are requests to other routes, a response's headers (`ConsultedEvidence.test.tsx:174`), and unrelated `.mode`, `.model` and `...cached` names | yes |
| 3 | No test mocks `crewScopeFetch` | `Grep crewScopeFetch ui --glob "!**/node_modules/**"` | `crewScopeFetch.ts`, four production importers, `crewScopeFetch.test.ts`; no `vi.mock` | yes |
| 4 | No `/api/agent/{id}` write route has `require_crew_scope` | `Grep "require_crew_scope\|@router\.(post\|put\|delete\|patch)" src/probos/routers/agents.py -A1`; `Grep 'APIRouter\(prefix="/api/agent' src/probos/routers` | `require_crew_scope` at `:2002`, `:2033` (GETs at `:1998`, `:2027`); the prefix's other router `memory_graph.py` has no crew scope | yes |
| 6 | The desktop shell opens the HXI without a token | `Grep "token=\|crew_scope\|searchParams\.set\(['\"]token" desktop/src` | nothing | yes |
| 7 | No ProfileChatTab arm passes `onRefused` today, and no file defines `crewScopeRefusal` or `sendRefusal` | `Grep "addAgentMessage\(armAgentId\|onRefused\|sendRefusal\|crewScopeRefusal\|jsonPost" ui/src` | `onRefused` only in `navigation/__tests__/destinations.*` (an unrelated deep-link callback); `addAgentMessage(armAgentId` at `ProfileChatTab.tsx:2594`; `jsonPost` in `crewScopeFetch.ts`, `useFaultReports.ts`, `ttsPlaybackSignal.ts`, `lessonsApi.ts` and `crewScopeFetch.test.ts` | yes |
| 8 | No file defined `crewScopeAttemptRef`, `armNoticeAttempt` or `OTHER_CHAT_URL` before the round-2 repair | `Grep "crewScopeAttempt\|armNoticeAttempt\|OTHER_CHAT_URL" ui/src` at c3 `9bc1185c3` | nothing | yes |
| 9 | ProfileChatTab does not gate a typed send on the open mic, and only the mic press re-arms through `openMicEpoch` | `git show c395a4fc4:ui/src/components/profile/ProfileChatTab.tsx \| grep -n -B12 "^} from '../../audio/conversationController';"`; `Grep "setOpenMicEpoch\|getConversationState\(\)\|isConversationArmed" ProfileChatTab.tsx` (c3) | the import is `armConversationMode`, `disarmConversationMode`, `markAgentReplyComplete` and two types (base `:31-37`); `setOpenMicEpoch` only at `:3358` (c3, the mic press); no state getter | yes |
| 10 | ProfileChatTab adds a transcript listener only during a press (V-F1's one-listener premise) | `Grep "onTransformersTranscript\|onWhisperTranscript" ui/src --glob "!**/__tests__/**"` | `conversationController.ts:58`, `:509`; `transformersStt.ts:927`; `useMeetingMic.ts`; `IntentSurface.tsx:13`; `ProfileChatTab.tsx:47` (import) and `:3434` (c3, inside a press handler) | yes |
