# BF-1109 -- the Ward Room's thread posts and Start Work carry the page's crew-scope token, and a refused channel or nested reply keeps its text and names the refusal on its own thread (#2034 F266 in part)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22
**Status:** ready to build on BF-1108's candidate (the two are gated and merged as one batch). Blocks are written against `origin/main` `52a97a8fcd17041576f0e67f6061c8cd8b1da46b`; neither BF-1107 nor BF-1108 changes any file here. If a blob differs at the build base, re-anchor mechanically; ask the Architect if a design point moves.
**Dependencies:** none in code. The main lane's later `Depends(require_crew_scope)` on `POST /api/wardroom/threads/{thread_id}/posts` depends on this change, and on F9's chat route.
**Estimated tests:** §4. 17 new cases: 14 in 1 new file, 3 appended to 1 existing file. Two existing assertions are rewritten.
**Save as:** `prompts/bf-1109-ward-room-posts-and-start-work-send-crew-scope-token.md`

## 0. Scope

**In scope (UI only):**
- #2034 F266, the UI half for `POST /api/wardroom/threads/{thread_id}/posts`. The channel reply, the DM's two copies and the fallback copy, and the nested reply send the page's token. A refused channel or nested reply keeps its text and names the refusal on its own thread.
- `POST /api/threads/{thread_id}/start-work` (already gated, `threads.py:266-270`) sends the page's token, and a crew-scope refusal says what to do.

Files:
- production: `ui/src/components/wardroom/WardRoomThreadDetail.tsx`, `ui/src/components/wardroom/WardRoomPostItem.tsx`, `ui/src/components/workspace/todosApi.ts`, and the new `ui/src/components/wardroom/wardRoomRefusal.ts`;
- tests: one new test file and two existing ones.

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `crewScopeFetch.ts`, `ProfileChatTab.tsx`, `threadApi.ts`, `WardRoomThreadList.tsx`, `WardRoomEndorsement.tsx`, `BridgeSystem.tsx`, `FullSystem.tsx`, `WorkspaceFilesRail.tsx`;
- every test file not named in §4;
- #2034 F264, F265, F267 to F272.

## 1. Problem (anchors in `52a97a8fc`)

1. **The posts route's UI sites send no token.** `WardRoomThreadDetail.tsx:98-106` (`postCaptain`, called at `:110`, `:161`, `:173`), `:162-169` (the agent's copy) and `WardRoomPostItem.tsx:19-28` post with `Content-Type` only. The route takes `author_id` from the request and declares no crew scope (`wardroom.py:331-332`).
2. **A refusal is a silent drop.**
   - The channel reply clears the text (`:96`), ignores the answer (`:110`) and re-reads the thread.
   - The nested reply clears its text and closes on any answer (`WardRoomPostItem.tsx:29-31`).
3. **Start Work is refused on a token install today.** The route declares `require_crew_scope` (`threads.py:270`), but `todosApi.ts:104-111` sends no token. The dialog then shows the raw code (`WorkspaceFilesRail.tsx:87-88`).
4. **The strip's notice is one unkeyed slot** (`WardRoomThreadDetail.tsx:76`). The component stays mounted across thread changes in the three-pane layout (`WardRoomPanel.tsx:386-388`). So a notice written after an `await` can appear on another thread or replace that thread's own notice.

## 2. Solution (where another section restates a rule, this section governs)

1. **Every post site and Start Work goes through `jsonPost`** (`crewScopeFetch.ts:18-24`). With the page's `?token=t` the request carries `Authorization: Bearer t`. Without it there is no Authorization header; method, URL, body and `Content-Type` are as today. `jsonPost` also sets `mode: 'same-origin'`, `redirect: 'error'` and `cache: 'no-store'`. Under the Fetch standard the browser may add `Pragma` and `Cache-Control: no-cache` headers for `no-store`.
2. **`wardRoomRefusal.ts`** (new):
   - `refusalNotice(status, body)` returns `crewScopeRefusal`'s text when the status and code match, otherwise BF-812's "The server refused this request (<status>). Nothing was sent.".
   - `postRefusal(response)` returns `null` unless the status is 4xx. It reads the body only for a 401 or 403.
   - The DM's existing 4xx branch (`:151-155`) uses `refusalNotice`.
   - Every 4xx of the posts route comes before the post is stored: request validation (422), the crew-scope dependency (401, 403), and the `ValueError` checks and content-firewall scan, which run before the INSERT (`messages.py:173-198`).
3. **One notice per thread.** `WardRoomThreadDetail` keeps a map from thread id to notice text and shows only the open thread's entry. Each send from the composer clears the entry of the thread it is sent from. Each refusal the strip names sets the entry of the thread it was sent from: a channel reply's 4xx, and the DM's policy notice and chat 4xx. A nested reply's refusal shows on its own line (item 5); a refused DM copy sets nothing (§9). BF-812's policy notice and BF-1102's crew-scope notice use the same map.
4. **The channel reply's refusal** (also a DM with no resolvable target, which takes the same path):
   - A 4xx sets the thread's notice and returns without re-reading the thread.
   - The sent text (trimmed) goes back into the composer only if the store's open thread is still the one it was sent from and the composer is empty.
   - A 5xx and a network failure keep today's handling.
   - The strip above the composer (`:339-382`) now also shows outside a DM when the open thread has a notice. Its attachment chips and its upload and share errors still show only in a DM with a resolvable target, as on the base.
5. **The nested reply's refusal.** A 4xx keeps the input open with its text and shows the notice on a line under the input row. Any other resolved answer closes it, as today; a network failure is swallowed, as today.
6. **Start Work.** A non-OK answer's body is read as today. `crewScopeRefusal`'s text, when it matches, becomes the error message; otherwise the string `detail` or the status fallback is used, as today. `WorkspaceFilesRail` passes the message through unchanged (`:87-88`).
7. **Visible text.**
   - The strip: an existing element, now also shown outside a DM. It has `padding: '4px 12px'`, `display: flex`, `flexWrap: 'wrap'` and `fontSize: 11`; its span wraps inside it.
   - The nested line: new. A block under the input row with `marginTop: 4` and `fontSize: 11`, inside the post item (left margin 16 px per depth, at most 32, plus 12 px padding past depth 0).
   - Texts are 56 to 81 characters. Both wrap their text (the strip's row has `flexWrap: 'wrap'`; the nested line is a block); §12's run measures their lines and overflow at 1280 and 390 px.

**Rejected:**
- Clearing the notice when the thread changes (an effect): a late answer would still land on the thread now open.
- One notice slot keyed by thread id: a refusal on another thread would replace the open thread's notice (BF-1102 round 2, R2-1).
- A notice for a refused DM copy. For the two copies after an accepted chat answer, "Nothing was sent" would be false: the chat request was sent and answered. The fallback copy stays unchecked, as today, so the DM path's outcomes stay as §8 lists. A stated limit (§9).
- Sending the token from thread creation, votes and the lock toggle now: their routes' gating is undecided, and without visible refusals those sites would drop silently once gated.
- Re-reading the thread after a refusal: nothing changed, and the re-read pulls the view back to the thread it was sent from.

*Decided by the Architect within the delegated envelope:* the UI adds a token and shows refusals. No server control changes.

## 3. The change

### 3.1 `ui/src/components/wardroom/WardRoomThreadDetail.tsx`

**WD-E1** (the imports, `:9-10`)

SEARCH:
```tsx
import { denialNotice, policyDenialOf } from '../../chat/policyDenial';
import { crewScopeRefusal, jsonPost } from '../../utils/crewScopeFetch';
```
REPLACE:
```tsx
import { denialNotice, policyDenialOf } from '../../chat/policyDenial';
import { jsonPost } from '../../utils/crewScopeFetch';
import { postRefusal, refusalNotice } from './wardRoomRefusal';
```

**WD-E2** (the notice state, `:74-76`)

SEARCH:
```tsx
  // BF-812: an AD-698 refusal is shown here rather than posted, so nothing the
  // policy refused reaches the thread by any route.
  const [denial, setDenial] = useState<string | null>(null);
```
REPLACE:
```tsx
  // BF-812: an AD-698 refusal is shown here rather than posted, so nothing the
  // policy refused reaches the thread by any route.
  // BF-1109 (#2034 F266): one notice per thread, shown only while that thread is open.
  const [denials, setDenials] = useState<Readonly<Record<string, string>>>({});
  const setDenial = (threadId: string, text: string | null) => setDenials((current) => {
    const next = { ...current };
    if (text === null) delete next[threadId];
    else next[threadId] = text;
    return next;
  });
```

**WD-E3** (the open thread's notice and the strip's DM rule, `:88-90`)

SEARCH:
```tsx
  const isThinking = dmPending?.threadId === activeThread;

  // AD-574b: Synchronous DM reply via /api/agent/{id}/chat with dual-write to
```
REPLACE:
```tsx
  const isThinking = dmPending?.threadId === activeThread;
  const shownDenial = denials[activeThread] ?? null;
  // BF-1109: the strip's attachment chips and its upload and share errors show only in a DM with a resolvable target.
  const resolvableDm = Boolean(isDm && targetAgentId);

  // AD-574b: Synchronous DM reply via /api/agent/{id}/chat with dual-write to
```

**WD-E4** (the send, the Captain's post and the channel path, `:93-117`)

SEARCH:
```tsx
  const submitReply = async () => {
    const text = replyText.trim();
    if (!text || isThinking) return;
    setReplyText('');

    const postCaptain = () => fetch(`/api/wardroom/threads/${activeThread}/posts`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        author_id: 'captain',
        body: text,
        author_callsign: 'Captain',
      }),
    });

    if (!isDm || !targetAgentId) {
      // Existing async path — proactive cycle responds.
      try { await postCaptain(); } catch { /* swallow */ }
      useStore.getState().selectWardRoomThread(activeThread);
      return;
    }

    // Synchronous DM path with thinking indicator + dual-write.
    setDenial(null);
    useStore.getState().setWardRoomDmPending({
```
REPLACE:
```tsx
  const submitReply = async () => {
    const text = replyText.trim();
    if (!text || isThinking) return;
    setReplyText('');
    setDenial(activeThread, null);

    // BF-1109 (#2034 F266): the page's crew-scope token.
    const postCaptain = () => jsonPost(`/api/wardroom/threads/${activeThread}/posts`, {
      author_id: 'captain',
      body: text,
      author_callsign: 'Captain',
    });

    if (!isDm || !targetAgentId) {
      // Existing async path — proactive cycle responds.
      try {
        // BF-1109: a refused post is named on its own thread and does not reselect it; its text returns to the
        // composer only while that thread is open and the composer is empty.
        const refused = await postRefusal(await postCaptain());
        if (refused !== null) {
          setDenial(activeThread, refused);
          if (useStore.getState().wardRoomActiveThread === activeThread) setReplyText((current) => current || text);
          return;
        }
      } catch { /* swallow */ }
      useStore.getState().selectWardRoomThread(activeThread);
      return;
    }

    // Synchronous DM path with thinking indicator + dual-write.
    useStore.getState().setWardRoomDmPending({
```

**WD-E5** (the policy notice, `:141-145`)

SEARCH:
```tsx
      const refusal = policyDenialOf(data);
      if (refusal) {
        setDenial(denialNotice(refusal));
        return;
      }
```
REPLACE:
```tsx
      const refusal = policyDenialOf(data);
      if (refusal) {
        setDenial(activeThread, denialNotice(refusal));
        return;
      }
```

**WD-E6** (the DM's 4xx notice, `:151-155`)

SEARCH:
```tsx
        if (res.status >= 400 && res.status < 500) {
          // BF-1102 (#2034 F9): a crew-scope refusal says what to do; any other 4xx keeps BF-812's text.
          setDenial(crewScopeRefusal(res.status, data) ?? `The server refused this request (${res.status}). Nothing was sent.`);
          return;
        }
```
REPLACE:
```tsx
        if (res.status >= 400 && res.status < 500) {
          // BF-1102 (#2034 F9): a crew-scope refusal says what to do; any other 4xx keeps BF-812's text.
          setDenial(activeThread, refusalNotice(res.status, data));
          return;
        }
```

**WD-E7** (the agent's copy, `:161-169`)

SEARCH:
```tsx
      await postCaptain();
      await fetch(`/api/wardroom/threads/${activeThread}/posts`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          author_id: targetAgentId,
          body: responseText,
        }),
      });
```
REPLACE:
```tsx
      await postCaptain();
      await jsonPost(`/api/wardroom/threads/${activeThread}/posts`, {
        author_id: targetAgentId,
        body: responseText,
      });
```

**WD-E8** (the strip's condition and its chips, `:336-349`)

SEARCH:
```tsx
      {/* AD-730-1: attachment chip strip (DM-only). Renders above the
          textarea when the picker has staged at least one file or after a
          failed upload so the operator sees the error. */}
      {isDm && targetAgentId && (pendingAttachments.length > 0 || attachError || shareError || denial) && (
        <div
          data-testid="wardroom-dm-attachment-chips"
          style={{
            padding: '4px 12px',
            borderTop: '1px solid rgba(255,255,255,0.04)',
            display: 'flex', flexWrap: 'wrap', gap: 4,
            fontSize: 11,
          }}
        >
          {pendingAttachments.map(a => (
```
REPLACE:
```tsx
      {/* AD-730-1: attachment chip strip (DM-only). Renders above the
          textarea when the picker has staged at least one file or after a
          failed upload so the operator sees the error.
          BF-1109 (#2034 F266): it also holds the open thread's notice, outside a DM too; its chips and errors stay DM-only. */}
      {(shownDenial || (resolvableDm && (pendingAttachments.length > 0 || attachError || shareError))) && (
        <div
          data-testid="wardroom-dm-attachment-chips"
          style={{
            padding: '4px 12px',
            borderTop: '1px solid rgba(255,255,255,0.04)',
            display: 'flex', flexWrap: 'wrap', gap: 4,
            fontSize: 11,
          }}
        >
          {resolvableDm && pendingAttachments.map(a => (
```

**WD-E9** (the strip's errors and notice, `:372-380`)

SEARCH:
```tsx
          {attachError && (
            <span style={{ color: '#ff8080' }}>{attachError}</span>
          )}
          {shareError && (
            <span data-testid="wardroom-dm-share-error" style={{ color: '#ff8080' }}>{shareError}</span>
          )}
          {denial && (
            <span data-testid="wardroom-dm-policy-denial" style={{ color: '#f0b060' }}>{denial}</span>
          )}
```
REPLACE:
```tsx
          {resolvableDm && attachError && (
            <span style={{ color: '#ff8080' }}>{attachError}</span>
          )}
          {resolvableDm && shareError && (
            <span data-testid="wardroom-dm-share-error" style={{ color: '#ff8080' }}>{shareError}</span>
          )}
          {shownDenial && (
            <span data-testid="wardroom-dm-policy-denial" style={{ color: '#f0b060' }}>{shownDenial}</span>
          )}
```

### 3.2 `ui/src/components/wardroom/wardRoomRefusal.ts` (new)

**WR (new file `ui/src/components/wardroom/wardRoomRefusal.ts`):**
```ts
/* BF-1109 (#2034 F266): the Captain's words for a Ward Room write the server refused. BF-812's rule: a 4xx is the
 * server refusing the request. A refusal by the route's crew-scope check (BF-1102) says what to do; any other 4xx
 * keeps BF-812's text. */
import { crewScopeRefusal, readJson } from '../../utils/crewScopeFetch';

/** The notice for a 4xx answer, from its status and its parsed body (`null` when the body was not read). */
export function refusalNotice(status: number, body: unknown): string {
  return crewScopeRefusal(status, body) ?? `The server refused this request (${status}). Nothing was sent.`;
}

/** The notice for a post's answer, or `null` when its status is not a 4xx. Only a 401 or 403 body is read. */
export async function postRefusal(response: Response): Promise<string | null> {
  if (!(response.status >= 400 && response.status < 500)) return null;
  return refusalNotice(response.status, [401, 403].includes(response.status) ? await readJson(response) : null);
}
```

### 3.3 `ui/src/components/wardroom/WardRoomPostItem.tsx`

**WP-E1** (the imports, `:2-4`)

SEARCH:
```tsx
import { useStore } from '../../store/useStore';
import type { WardRoomPost } from '../../store/types';
import { EndorsementButtons } from './WardRoomEndorsement';
```
REPLACE:
```tsx
import { useStore } from '../../store/useStore';
import type { WardRoomPost } from '../../store/types';
import { jsonPost } from '../../utils/crewScopeFetch';
import { EndorsementButtons } from './WardRoomEndorsement';
import { postRefusal } from './wardRoomRefusal';
```

**WP-E2** (the nested reply, `:14-54`)

SEARCH:
```tsx
  const [text, setText] = useState('');

  const submit = async () => {
    if (!text.trim()) return;
    try {
      await fetch(`/api/wardroom/threads/${threadId}/posts`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          author_id: 'captain',
          body: text.trim(),
          parent_id: parentId,
          author_callsign: 'Captain',
        }),
      });
      setText('');
      onDone();
      useStore.getState().selectWardRoomThread(threadId);
    } catch { /* swallow */ }
  };

  return (
    <div style={{ marginTop: 6, display: 'flex', gap: 6 }}>
      <input
        value={text}
        onChange={e => setText(e.target.value)}
        onKeyDown={e => { if (e.key === 'Enter') submit(); }}
        placeholder="Reply..."
        style={{
          flex: 1, background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.08)',
          borderRadius: 4, padding: '4px 8px', color: '#e0dcd4', fontSize: 12,
          fontFamily: "'Inter', sans-serif", outline: 'none',
        }}
      />
      <button onClick={submit} style={{
        background: 'rgba(240,176,96,0.15)', border: '1px solid rgba(240,176,96,0.3)',
        borderRadius: 4, color: '#f0b060', fontSize: 11, cursor: 'pointer', padding: '4px 10px',
        fontFamily: "'JetBrains Mono', monospace",
      }}>Send</button>
    </div>
  );
```
REPLACE:
```tsx
  const [text, setText] = useState('');
  // BF-1109 (#2034 F266): a refused reply keeps its text and its input open, and names the refusal below the input.
  const [refusal, setRefusal] = useState<string | null>(null);

  const submit = async () => {
    if (!text.trim()) return;
    setRefusal(null);
    try {
      const res = await jsonPost(`/api/wardroom/threads/${threadId}/posts`, {
        author_id: 'captain',
        body: text.trim(),
        parent_id: parentId,
        author_callsign: 'Captain',
      });
      const refused = await postRefusal(res);
      if (refused !== null) {
        setRefusal(refused);
        return;
      }
      setText('');
      onDone();
      useStore.getState().selectWardRoomThread(threadId);
    } catch { /* swallow */ }
  };

  return (
    <div style={{ marginTop: 6 }}>
      <div style={{ display: 'flex', gap: 6 }}>
        <input
          value={text}
          onChange={e => setText(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter') submit(); }}
          placeholder="Reply..."
          style={{
            flex: 1, background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.08)',
            borderRadius: 4, padding: '4px 8px', color: '#e0dcd4', fontSize: 12,
            fontFamily: "'Inter', sans-serif", outline: 'none',
          }}
        />
        <button onClick={submit} style={{
          background: 'rgba(240,176,96,0.15)', border: '1px solid rgba(240,176,96,0.3)',
          borderRadius: 4, color: '#f0b060', fontSize: 11, cursor: 'pointer', padding: '4px 10px',
          fontFamily: "'JetBrains Mono', monospace",
        }}>Send</button>
      </div>
      {refusal && (
        <div data-testid="wardroom-reply-refusal" style={{ marginTop: 4, color: '#f0b060', fontSize: 11 }}>{refusal}</div>
      )}
    </div>
  );
```

### 3.4 `ui/src/components/workspace/todosApi.ts`

**SW-E1** (the imports, `:9-10`)

SEARCH:
```ts
import type { StartWorkRequest, StartWorkResult } from '../../store/types';
import { isCrewSessionDetailProjection } from '../sidebar/threadApi';
```
REPLACE:
```ts
import type { StartWorkRequest, StartWorkResult } from '../../store/types';
import { isCrewSessionDetailProjection } from '../sidebar/threadApi';
import { crewScopeRefusal, jsonPost } from '../../utils/crewScopeFetch';
```

**SW-E2** (the request and its refusal, `:104-118`)

SEARCH:
```ts
  const response = await fetch(
    `/api/threads/${encodeURIComponent(threadId)}/start-work`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    },
  );
  if (!response.ok) {
    let detail = `Start Work failed (${response.status})`;
    try {
      const payload = await response.json();
      if (typeof payload?.detail === 'string' && payload.detail.trim()) {
        detail = payload.detail.slice(0, 256);
      }
```
REPLACE:
```ts
  // BF-1109 (#2034): the route declares require_crew_scope (threads.py), so the request carries the page's token.
  const response = await jsonPost(`/api/threads/${encodeURIComponent(threadId)}/start-work`, body);
  if (!response.ok) {
    let detail = `Start Work failed (${response.status})`;
    try {
      const payload = await response.json();
      // BF-1109: a refusal by the route's crew-scope check says what to do.
      const refusal = crewScopeRefusal(response.status, payload);
      if (refusal !== null) {
        detail = refusal;
      } else if (typeof payload?.detail === 'string' && payload.detail.trim()) {
        detail = payload.detail.slice(0, 256);
      }
```

## 4. Tests

**Test files (keys).** A block whose id begins with one of these keys is a test block:

| Test file |
|---|
| TW `ui/src/components/wardroom/__tests__/WardRoomPosts.crewScope.f266.test.tsx` |
| T1 `ui/src/components/workspace/__tests__/todosApi.test.ts` |
| T2 `ui/src/components/workspace/__tests__/WorkspaceFilesRail.test.tsx` |

- **TW** (new, written whole): the real `WardRoomThreadDetail`, `WardRoomPostItem`, `crewScopeFetch` and store; the network is the only double.
- **T1** (existing): T1-E1 extends the import; T1-E2 appends S1 to S3.
- **T2** (existing): T2-E1 and T2-E2 rewrite two exact-init assertions so they read headers through `Headers`. Both are green on the base and after.
- **State after a failed assertion:** K1 holds one post and answers it in a `finally`; no other case holds a request. Every case that sets `?token=` relies on an `afterEach` that restores `/`, which also runs after a failure.

| Case | File | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|---|
| C1 | TW | red | the post's `Authorization` is `null`, expected `Bearer tok-f266` (premise: one post with `author_id: 'captain'` and the text) |
| C2 | TW | green | (guard: no token: only `content-type`, and today's body) |
| C3 | TW | red | the notice's text is `undefined`, expected the "requires its crew-scope token" text (premise: one post) |
| C4 | TW | red | the notice's text is `undefined`, expected the "cannot be read" text (premise: one post) |
| C5 | TW | red | the notice's text is `undefined`, expected "The server refused this request (400). Nothing was sent." (premise: one answer given) |
| C6 | TW | green | (guard: a 500 shows no notice, clears the text and re-reads the thread once) |
| K1 | TW | red | thread B's notice is `undefined` after B's 401 (premise: A's post is held; B's composer was empty after the switch; one post to B) |
| C7 | TW | red | the notice's text is `undefined`, expected "The server refused this request (400). Nothing was sent." (premise: in the DM the strip shows the staged `drill.png` chip and the "Too large" error; after the switch to the channel view the attach button is gone; one post, with today's body). On c2, before round 1's repair, it fails later: `drill.png` still shows beside the notice |
| D1 | TW | red | the two DM copies' `Authorization` headers are `[null, null]` (premise: two posts, `captain` then the agent) |
| D2 | TW | green | (guard: no token: both copies carry only `content-type`, with today's bodies) |
| N1 | TW | red | the nested post's `Authorization` is `null` (premise: one post with `parent_id`) |
| N2 | TW | green | (guard: no token: only `content-type`, and today's body) |
| N3 | TW | red | the line's text is `undefined`: the input closed (premise: one post) |
| N4 | TW | green | (guard: an accepted reply closes the input and re-reads the thread) |
| S1 | T1 | red | the request's `Authorization` is `null` (premise: one call to `/api/threads/t1/start-work`; the 409's text is kept) |
| S2 | T1 | green | (guard: no token: only `content-type`, the same body, and the 409's detail kept) |
| S3 | T1 | red | the message is `missing_or_malformed_authorization`, expected the crew-scope text (premise: one call) |

Totals: 17 new cases (11 red, 6 green), plus T2-E1 and T2-E2 (green on the base and after). C7 guards round 1's repair (R1): it is red on the base, where no notice shows outside a DM, and red on c2 at its chip assertion.

**TW (new file `ui/src/components/wardroom/__tests__/WardRoomPosts.crewScope.f266.test.tsx`):**
```tsx
/** BF-1109 (#2034 F266): the Ward Room's posts carry the page's crew-scope token, and a refused channel reply or
 *  nested reply keeps the Captain's text and names the refusal on the thread it was raised on. Real
 *  WardRoomThreadDetail, WardRoomPostItem, crewScopeFetch and store; the network is the only double. */
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { WardRoomThreadDetail } from '../WardRoomThreadDetail';
import { WardRoomPostItem } from '../WardRoomPostItem';
import { useStore } from '../../../store/useStore';
import type { WardRoomPost, WardRoomThread } from '../../../store/types';

const THREAD_A = 'f266-a';
const THREAD_B = 'f266-b';
const AGENT = 'f266-agent';
const TOKEN = 'tok-f266';
const TEXT = 'Status of the reactor drill?';
const TEXT_B = 'And the shuttle bay?';
const REQUIRED = 'The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.';
const UNAVAILABLE = 'The crew-scope token cannot be read on the vessel. Nothing was sent.';
const REFUSED_400 = 'The server refused this request (400). Nothing was sent.';
const NOTICE = 'wardroom-dm-policy-denial';
const REPLY_NOTICE = 'wardroom-reply-refusal';

type JsonValue = Record<string, unknown>;

/** What a post answers in the current case, unless its thread is `heldThread`. */
let postAnswer: { status: number; body: JsonValue };
/** Posts to this thread are held until `releasePost` answers them. */
let heldThread: string | null;
let pendingPost: ((response: Response) => void) | null;
/** The answers given to posts in the current case, in order. */
const postResponses: Response[] = [];

const POST: WardRoomPost = {
  id: 'f266-post', thread_id: THREAD_A, parent_id: null, author_id: AGENT, body: 'Drill complete.', created_at: 0,
  edited_at: null, deleted: false, delete_reason: '', deleted_by: '', net_score: 0, author_callsign: 'Aria',
};

function answer(status: number, body: JsonValue): Response {
  const serialised = JSON.stringify(body);
  return {
    ok: status >= 200 && status < 300,
    status,
    json: vi.fn(() => Promise.resolve(JSON.parse(serialised))),
    text: () => Promise.resolve(serialised),
  } as unknown as Response;
}

function threadOf(id: string): WardRoomThread {
  return {
    id, channel_id: 'f266-channel', author_id: 'captain', title: id, body: '', created_at: 0, last_activity: 0,
    pinned: false, locked: false, thread_mode: 'discuss', max_responders: 0, reply_count: 0, net_score: 0,
    author_callsign: 'Captain', channel_name: 'general', target_agent_id: AGENT,
  };
}

/** The posts made to `threadId`, in order, with their headers read through `Headers`. */
function posts(threadId: string): Array<{ body: JsonValue; headers: Headers }> {
  return vi.mocked(globalThis.fetch).mock.calls
    .filter(([input, init]) => String(input) === `/api/wardroom/threads/${threadId}/posts` && init?.method === 'POST')
    .map(([, init]) => ({ body: JSON.parse(String(init?.body)) as JsonValue, headers: new Headers(init?.headers) }));
}

/** How many times `threadId`'s detail was read (the store's reselect after a post). */
function detailReads(threadId: string): number {
  return vi.mocked(globalThis.fetch).mock.calls
    .filter(([input, init]) => String(input) === `/api/wardroom/threads/${threadId}` && (init?.method ?? 'GET') === 'GET')
    .length;
}

function releasePost(response: Response): void {
  const resolve = pendingPost;
  pendingPost = null;
  resolve?.(response);
}

function seedChannel(threadId: string): void {
  useStore.setState({
    wardRoomView: 'channels',
    wardRoomActiveChannel: 'f266-channel',
    wardRoomActiveThread: threadId,
    wardRoomThreadDetail: { thread: threadOf(threadId), posts: [] },
    wardRoomDmChannels: [],
    wardRoomDmPending: null,
  });
}

function seedDm(): void {
  useStore.setState({
    wardRoomView: 'dm-detail',
    wardRoomActiveChannel: 'f266-dm',
    wardRoomActiveThread: THREAD_A,
    wardRoomThreadDetail: { thread: threadOf(THREAD_A), posts: [] },
    wardRoomDmChannels: [{
      channel: { id: 'f266-dm', name: 'dm-captain-f266', description: '', created_at: 0 },
      latest_thread: null, thread_count: 1, target_agent_id: AGENT,
    }],
    wardRoomDmPending: null,
  });
}

function composer(): HTMLInputElement | HTMLTextAreaElement {
  return screen.getByPlaceholderText('Reply...') as HTMLInputElement | HTMLTextAreaElement;
}

function typeAndEnter(text: string): void {
  fireEvent.change(composer(), { target: { value: text } });
  fireEvent.keyDown(composer(), { key: 'Enter' });
}

function openNestedReply(): void {
  render(<WardRoomPostItem post={POST} threadId={THREAD_A} depth={0} />);
  fireEvent.click(screen.getByText('Reply'));
}

async function flush(): Promise<void> {
  await act(async () => { for (let i = 0; i < 40; i += 1) await Promise.resolve(); });
}

beforeEach(() => {
  postAnswer = { status: 200, body: { id: 'srv-post' } };
  heldThread = null;
  pendingPost = null;
  postResponses.length = 0;
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    const post = /^\/api\/wardroom\/threads\/([^/]+)\/posts$/.exec(url);
    if (post !== null && method === 'POST') {
      if (post[1] === heldThread) return new Promise<Response>((resolve) => { pendingPost = resolve; });
      const response = answer(postAnswer.status, postAnswer.body);
      postResponses.push(response);
      return Promise.resolve(response);
    }
    const detail = /^\/api\/wardroom\/threads\/([^/]+)$/.exec(url);
    if (detail !== null && method === 'GET') {
      return Promise.resolve(answer(200, { thread: threadOf(detail[1]), posts: [] }));
    }
    if (url === `/api/agent/${AGENT}/chat` && method === 'POST') {
      return Promise.resolve(answer(200, { response: 'Acknowledged.' }));
    }
    if (url === '/api/chat/attachments/multipart' && method === 'POST') {
      return Promise.resolve(answer(200, { attachment_id: 'f266-att', mime: 'image/png' }));
    }
    return Promise.resolve(answer(200, {}));
  }));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
  window.history.replaceState({}, '', '/');
  useStore.setState({
    wardRoomView: 'channels', wardRoomActiveChannel: null, wardRoomActiveThread: null,
    wardRoomThreadDetail: null, wardRoomDmChannels: [], wardRoomDmPending: null,
  });
});

describe('BF-1109 the channel reply carries the page\'s crew-scope token; a refusal keeps the text and is named on its thread', () => {
  it('C1 the channel reply carries the page token as a bearer', async () => {
    window.history.replaceState({}, '', `/?token=${TOKEN}`);
    seedChannel(THREAD_A);
    render(<WardRoomThreadDetail />);

    typeAndEnter(TEXT);

    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    expect(posts(THREAD_A)[0].body).toMatchObject({ author_id: 'captain', body: TEXT });
    expect(posts(THREAD_A)[0].headers.get('Authorization')).toBe(`Bearer ${TOKEN}`);
  });

  it('C2 with no token in the page the channel reply carries only its Content-Type and today\'s body', async () => {
    seedChannel(THREAD_A);
    render(<WardRoomThreadDetail />);

    typeAndEnter(TEXT);

    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    expect(posts(THREAD_A)[0].body).toEqual({ author_id: 'captain', body: TEXT, author_callsign: 'Captain' });
    expect([...posts(THREAD_A)[0].headers.keys()]).toEqual(['content-type']);
  });

  it('C3 a crew-scope 401 names what to do above the composer, keeps the text, and an accepted retry clears it', async () => {
    postAnswer = { status: 401, body: { detail: 'missing_or_malformed_authorization' } };
    seedChannel(THREAD_A);
    render(<WardRoomThreadDetail />);

    typeAndEnter(TEXT);
    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    await flush();

    expect(screen.queryByTestId(NOTICE)?.textContent).toBe(REQUIRED);
    expect(composer().value).toBe(TEXT);

    postAnswer = { status: 200, body: { id: 'srv-post' } };
    typeAndEnter(TEXT);
    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(2));
    await flush();

    expect(screen.queryByTestId(NOTICE)).toBeNull();
    expect(composer().value).toBe('');
  });

  it('C4 a 403 crew_scope_token_unavailable says the token cannot be read and keeps the text', async () => {
    postAnswer = { status: 403, body: { detail: 'crew_scope_token_unavailable' } };
    seedChannel(THREAD_A);
    render(<WardRoomThreadDetail />);

    typeAndEnter(TEXT);
    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    await flush();

    expect(screen.queryByTestId(NOTICE)?.textContent).toBe(UNAVAILABLE);
    expect(composer().value).toBe(TEXT);
  });

  it('C5 another 4xx keeps BF-812\'s text and the Captain\'s text, and its body is not read', async () => {
    postAnswer = { status: 400, body: { detail: 'Thread is locked' } };
    seedChannel(THREAD_A);
    render(<WardRoomThreadDetail />);

    typeAndEnter(TEXT);
    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    await flush();

    expect(postResponses).toHaveLength(1);
    expect(screen.queryByTestId(NOTICE)?.textContent).toBe(REFUSED_400);
    expect(composer().value).toBe(TEXT);
    expect(postResponses[0].json).not.toHaveBeenCalled();
  });

  it('C6 a 500 keeps today\'s handling: no notice, the text cleared, the thread read again', async () => {
    postAnswer = { status: 500, body: { detail: 'internal_error' } };
    seedChannel(THREAD_A);
    render(<WardRoomThreadDetail />);

    typeAndEnter(TEXT);

    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    await waitFor(() => expect(detailReads(THREAD_A)).toBe(1));
    expect(screen.queryByTestId(NOTICE)).toBeNull();
    expect(composer().value).toBe('');
  });

  it('K1 each thread keeps its own notice; a late refusal neither moves the view nor fills another thread\'s composer', async () => {
    heldThread = THREAD_A;
    postAnswer = { status: 401, body: { detail: 'missing_or_malformed_authorization' } };
    seedChannel(THREAD_A);
    render(<WardRoomThreadDetail />);
    try {
      typeAndEnter(TEXT);
      await waitFor(() => expect(pendingPost).not.toBeNull());
      await act(async () => { seedChannel(THREAD_B); });
      expect(composer().value).toBe('');

      typeAndEnter(TEXT_B);
      await waitFor(() => expect(posts(THREAD_B)).toHaveLength(1));
      await flush();
      expect(screen.queryByTestId(NOTICE)?.textContent).toBe(REQUIRED);
      expect(composer().value).toBe(TEXT_B);
      fireEvent.change(composer(), { target: { value: '' } });

      await act(async () => {
        releasePost(answer(403, { detail: 'crew_scope_token_unavailable' }));
      });
      await flush();

      expect(useStore.getState().wardRoomActiveThread).toBe(THREAD_B);
      expect(detailReads(THREAD_A)).toBe(0);
      expect(screen.queryByTestId(NOTICE)?.textContent).toBe(REQUIRED);
      expect(composer().value).toBe('');

      await act(async () => { seedChannel(THREAD_A); });

      expect(screen.queryByTestId(NOTICE)?.textContent).toBe(UNAVAILABLE);
    } finally {
      releasePost(answer(200, {}));
    }
  });

  it('C7 a notice outside a DM shows none of the DM\'s staged attachments or its upload error', async () => {
    postAnswer = { status: 400, body: { detail: 'Thread is locked' } };
    seedDm();
    render(<WardRoomThreadDetail />);
    const picker = document.querySelector('input[type="file"]') as HTMLInputElement;
    expect(picker).not.toBeNull();
    const oversized = new File(['x'], 'big.png', { type: 'image/png' });
    Object.defineProperty(oversized, 'size', { value: 10 * 1024 * 1024 + 1 });
    Object.defineProperty(picker, 'files', {
      value: [new File(['x'], 'drill.png', { type: 'image/png' }), oversized], configurable: true,
    });
    fireEvent.change(picker);
    await waitFor(() => expect(screen.queryByText(/^Too large: big\.png/)).not.toBeNull());
    expect(screen.queryByText('drill.png')).not.toBeNull();

    await act(async () => { useStore.getState().setWardRoomView('channels'); });
    expect(screen.queryByTestId('wardroom-dm-attach-button')).toBeNull();

    typeAndEnter(TEXT);
    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    await flush();

    expect(posts(THREAD_A)[0].body).toEqual({ author_id: 'captain', body: TEXT, author_callsign: 'Captain' });
    expect(screen.queryByTestId(NOTICE)?.textContent).toBe(REFUSED_400);
    expect(screen.queryByText('drill.png')).toBeNull();
    expect(screen.queryByText(/^Too large: big\.png/)).toBeNull();
  });
});

describe('BF-1109 the DM\'s two thread copies carry the page\'s crew-scope token', () => {
  it('D1 both copies of the DM dual-write carry the page token as a bearer', async () => {
    window.history.replaceState({}, '', `/?token=${TOKEN}`);
    seedDm();
    render(<WardRoomThreadDetail />);

    typeAndEnter(TEXT);

    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(2));
    expect(posts(THREAD_A).map((post) => post.body.author_id)).toEqual(['captain', AGENT]);
    expect(posts(THREAD_A).map((post) => post.headers.get('Authorization'))).toEqual([`Bearer ${TOKEN}`, `Bearer ${TOKEN}`]);
  });

  it('D2 with no token in the page both copies carry only their Content-Type and today\'s bodies', async () => {
    seedDm();
    render(<WardRoomThreadDetail />);

    typeAndEnter(TEXT);

    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(2));
    expect(posts(THREAD_A).map((post) => post.body)).toEqual([
      { author_id: 'captain', body: TEXT, author_callsign: 'Captain' },
      { author_id: AGENT, body: 'Acknowledged.' },
    ]);
    expect(posts(THREAD_A).map((post) => [...post.headers.keys()])).toEqual([['content-type'], ['content-type']]);
  });
});

describe('BF-1109 the nested reply carries the page\'s crew-scope token; a refusal keeps it open with its text', () => {
  it('N1 the nested reply carries the page token as a bearer', async () => {
    window.history.replaceState({}, '', `/?token=${TOKEN}`);
    openNestedReply();

    typeAndEnter(TEXT);

    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    expect(posts(THREAD_A)[0].body).toMatchObject({ author_id: 'captain', body: TEXT, parent_id: POST.id });
    expect(posts(THREAD_A)[0].headers.get('Authorization')).toBe(`Bearer ${TOKEN}`);
  });

  it('N2 with no token in the page the nested reply carries only its Content-Type and today\'s body', async () => {
    openNestedReply();

    typeAndEnter(TEXT);

    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    expect(posts(THREAD_A)[0].body).toEqual({
      author_id: 'captain', body: TEXT, parent_id: POST.id, author_callsign: 'Captain',
    });
    expect([...posts(THREAD_A)[0].headers.keys()]).toEqual(['content-type']);
  });

  it('N3 a crew-scope 401 keeps the nested reply open with its text and names what to do below it', async () => {
    postAnswer = { status: 401, body: { detail: 'missing_or_malformed_authorization' } };
    openNestedReply();

    typeAndEnter(TEXT);
    await waitFor(() => expect(posts(THREAD_A)).toHaveLength(1));
    await flush();

    expect(screen.queryByTestId(REPLY_NOTICE)?.textContent).toBe(REQUIRED);
    expect(composer().value).toBe(TEXT);
  });

  it('N4 an accepted nested reply closes its input and reads the thread again, as today', async () => {
    openNestedReply();

    typeAndEnter(TEXT);

    await waitFor(() => expect(detailReads(THREAD_A)).toBe(1));
    expect(screen.queryByPlaceholderText('Reply...')).toBeNull();
    expect(screen.queryByTestId(REPLY_NOTICE)).toBeNull();
  });
});
```

### 4.1 `ui/src/components/workspace/__tests__/todosApi.test.ts`

**T1-E1** (the import, `:3`)

SEARCH:
```ts
import { fetchTaskSteps } from '../todosApi';
```
REPLACE:
```ts
import { fetchTaskSteps, startRoomWork, type StartWorkRequest } from '../todosApi';
```

**T1-E2** (S1 to S3, appended at the end, `:58-60`)

SEARCH:
```ts
    await expect(fetchTaskSteps('parent-1')).rejects.toThrow('response_too_large');
  });
});
```
REPLACE:
```ts
    await expect(fetchTaskSteps('parent-1')).rejects.toThrow('response_too_large');
  });
});

describe('BF-1109 (#2034) -- Start Work carries the page\'s crew-scope token; a crew-scope refusal says what to do', () => {
  const REQUEST: StartWorkRequest = {
    goal: 'Prepare the report', success_criteria: ['Done'], expected_deliverable: 'A report', retry_blocked: false,
  };

  afterEach(() => { window.history.replaceState({}, '', '/'); });

  function notOk(status: number, detail: string): Response {
    return { ok: false, status, json: async () => ({ detail }) } as Response;
  }

  it('S1 the Start Work request carries the page token as a bearer', async () => {
    window.history.replaceState({}, '', '/?token=tok-f266');
    const fetchMock = vi.fn().mockResolvedValue(notOk(409, 'crew_session_retry_not_authorized'));
    vi.stubGlobal('fetch', fetchMock);

    const message = await startRoomWork('t1', REQUEST).then(() => 'resolved', (error: Error) => error.message);

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0][0]).toBe('/api/threads/t1/start-work');
    expect(message).toBe('crew_session_retry_not_authorized');
    expect(new Headers((fetchMock.mock.calls[0][1] as RequestInit).headers).get('Authorization')).toBe('Bearer tok-f266');
  });

  it('S2 with no token in the page the request carries only its Content-Type and today\'s body, and another detail is kept', async () => {
    const fetchMock = vi.fn().mockResolvedValue(notOk(409, 'crew_session_retry_not_authorized'));
    vi.stubGlobal('fetch', fetchMock);

    const message = await startRoomWork('t1', REQUEST).then(() => 'resolved', (error: Error) => error.message);

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(message).toBe('crew_session_retry_not_authorized');
    const init = fetchMock.mock.calls[0][1] as RequestInit;
    expect(init.method).toBe('POST');
    expect([...new Headers(init.headers).keys()]).toEqual(['content-type']);
    expect(JSON.parse(String(init.body))).toEqual(REQUEST);
  });

  it('S3 a crew-scope 401 says what to do', async () => {
    const fetchMock = vi.fn().mockResolvedValue(notOk(401, 'missing_or_malformed_authorization'));
    vi.stubGlobal('fetch', fetchMock);

    const message = await startRoomWork('t1', REQUEST).then(() => 'resolved', (error: Error) => error.message);

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(message).toBe('The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.');
  });
});
```

### 4.2 `ui/src/components/workspace/__tests__/WorkspaceFilesRail.test.tsx`

**T2-E1** (the retry submit's request, `:738-750`)

SEARCH:
```tsx
    expect(fetch).toHaveBeenCalledWith(
      '/api/threads/room%2F1/start-work',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          goal: 'Prepare the readiness report',
          success_criteria: ['Report is complete', 'Evidence is attached'],
          expected_deliverable: 'A verified readiness report',
          retry_blocked: true,
        }),
      },
    );
```
REPLACE:
```tsx
    expect(fetch).toHaveBeenCalledWith(
      '/api/threads/room%2F1/start-work',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({
          goal: 'Prepare the readiness report',
          success_criteria: ['Report is complete', 'Evidence is attached'],
          expected_deliverable: 'A verified readiness report',
          retry_blocked: true,
        }),
      }),
    );
    // BF-1109: read through `Headers`, so the assertion holds for a plain object and for a `Headers` instance.
    expect(new Headers(vi.mocked(fetch).mock.calls[0][1]?.headers).get('Content-Type')).toBe('application/json');
```

**T2-E2** (the owned retry's request, `:1079-1088`)

SEARCH:
```tsx
      expect(fetch).toHaveBeenCalledWith('/api/threads/t1/start-work', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          goal: retryCommand.projection.goal,
          success_criteria: retryCommand.projection.success_criteria,
          expected_deliverable: retryCommand.projection.expected_deliverable,
          retry_blocked: true,
        }),
      });
```
REPLACE:
```tsx
      expect(fetch).toHaveBeenCalledWith('/api/threads/t1/start-work', expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({
          goal: retryCommand.projection.goal,
          success_criteria: retryCommand.projection.success_criteria,
          expected_deliverable: retryCommand.projection.expected_deliverable,
          retry_blocked: true,
        }),
      }));
      // BF-1109: read through `Headers`, so the assertion holds for a plain object and for a `Headers` instance.
      expect(new Headers(vi.mocked(fetch).mock.calls[0][1]?.headers).get('Content-Type')).toBe('application/json');
```

## 5. Enumeration (for the reviewer)

- **UI callers of the posts route** (Absence 1): `WardRoomThreadDetail.tsx:98` (`postCaptain`, called at `:110`, `:161`, `:173`), `:162`, and `WardRoomPostItem.tsx:19`.
- **Start Work's one production caller** (Absence 2): `todosApi.ts:105`, reached through `startRoomWork` from `WorkspaceFilesRail.tsx:697`.
- **Writers of the strip's notice before §3** (Absence 8): `WardRoomThreadDetail.tsx:116`, `:143`, `:153`; read at `:339` and `:378-379`. After §3: `setDenial` in WD-E4 (twice), WD-E5 and WD-E6; read through `shownDenial` in WD-E8 and WD-E9. The strip's chips and its upload and share errors read `resolvableDm` (WD-E3), in WD-E8 and WD-E9.
- **Tests that check these requests' init** (Absence 3): `WorkspaceFilesRail.test.tsx:738-750` and `:1079-1088` (rewritten by T2-E1 and T2-E2). `:859` uses `objectContaining({ method })`. The Ward Room tests read only URLs, bodies (`WardRoomDmSync.test.tsx:199-200`) or the chat request's headers (`WardRoomThreadDetail.bf812.test.tsx:207`, `:218-220`).
- **Readers as text** (Absence 4): no `?raw` import of the four production files. `singleEntry.guard.ad1308.test.ts:9-11` globs production files for `openAgentProfile`, `openGroupChatThread` and `openWardRoom` (`:17-18`), which §3 does not write.
- **Rendered by** (Absence 9): `WardRoomPanel.lifecycle.ad1308s3a`, `WardRoomPanel.windowmode`, `closedSurfaces.ad1202` and `dockedPanels.ad1308s2b` render the panel; they are in Run A.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in its file at stage `final`.
- The baseline passes first, and the file is restored after every row.
- Each row runs only its killer's test file: TW for `wtd`, `wrr` and `wpi`, except R10 (`WardRoomThreadDetail.bf812.test.tsx`); T1 for `tda`.
- Record the base tree and the sha256 of each mutated file: this is the campaign of record.

**Files:** `wtd` = `WardRoomThreadDetail.tsx`; `wrr` = `wardRoomRefusal.ts`; `wpi` = `WardRoomPostItem.tsx`; `tda` = `todosApi.ts`.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| R1 | wtd | `    const next = { ...current };` | `    const next: Record<string, string> = {};` | K1 |
| R2 | wtd | `  const shownDenial = denials[activeThread] ?? null;` | `  const shownDenial = Object.values(denials)[0] ?? null;` | K1 |
| R3 | wtd | `    setDenial(activeThread, null);` | (empty) | C3 |
| R4 | wtd | ``    const postCaptain = () => jsonPost(`/api/wardroom/threads/${activeThread}/posts`, {`` | ``    const postCaptain = () => ((url: string, payload: unknown) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }))(`/api/wardroom/threads/${activeThread}/posts`, {`` | C1 |
| R5 | wtd | `        if (refused !== null) {` | `        if (refused === 'never') {` | C3 |
| R6 | wtd | `          if (useStore.getState().wardRoomActiveThread === activeThread) setReplyText((current) => current \|\| text);` | `          setReplyText((current) => current \|\| text);` | K1 |
| R7 | wtd | `          if (useStore.getState().wardRoomActiveThread === activeThread) setReplyText((current) => current \|\| text);` | `          if (useStore.getState().wardRoomActiveThread === activeThread) setReplyText((current) => current);` | C3 |
| R8 | wtd | ``      await jsonPost(`/api/wardroom/threads/${activeThread}/posts`, {`` | ``      await ((url: string, payload: unknown) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }))(`/api/wardroom/threads/${activeThread}/posts`, {`` | D1 |
| R9 | wtd | `      {(shownDenial \|\| (resolvableDm && (pendingAttachments.length > 0 \|\| attachError \|\| shareError))) && (` | `      {resolvableDm && (pendingAttachments.length > 0 \|\| attachError \|\| shareError \|\| shownDenial) && (` | C3 |
| R10 | wtd | `          setDenial(activeThread, refusalNotice(res.status, data));` | ``          setDenial(activeThread, `The server refused this request (${res.status}). Nothing was sent.`);`` | W-R1 (`WardRoomThreadDetail.bf812.test.tsx`) |
| R11 | wrr | `  if (!(response.status >= 400 && response.status < 500)) return null;` | `  if (!(response.status >= 400)) return null;` | C6 |
| R12 | wrr | `  return refusalNotice(response.status, [401, 403].includes(response.status) ? await readJson(response) : null);` | `  return refusalNotice(response.status, [401].includes(response.status) ? await readJson(response) : null);` | C4 |
| R13 | wrr | `  return refusalNotice(response.status, [401, 403].includes(response.status) ? await readJson(response) : null);` | `  return refusalNotice(response.status, await readJson(response));` | C5 |
| R14 | wrr | ``  return crewScopeRefusal(status, body) ?? `The server refused this request (${status}). Nothing was sent.`;`` | ``  return `The server refused this request (${status}). Nothing was sent.`;`` | C3 |
| R15 | wpi | ``      const res = await jsonPost(`/api/wardroom/threads/${threadId}/posts`, {`` | ``      const res = await ((url: string, payload: unknown) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }))(`/api/wardroom/threads/${threadId}/posts`, {`` | N1 |
| R16 | wpi | `      if (refused !== null) {` | `      if (refused === 'never') {` | N3 |
| R17 | wpi | `      {refusal && (` | `      {false && (` | N3 |
| R18 | tda | ``  const response = await jsonPost(`/api/threads/${encodeURIComponent(threadId)}/start-work`, body);`` | ``  const response = await ((url: string, payload: unknown) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }))(`/api/threads/${encodeURIComponent(threadId)}/start-work`, body);`` | S1 |
| R19 | tda | `      const refusal = crewScopeRefusal(response.status, payload);` | `      const refusal = null;` | S3 |
| R20 | wtd | `          {resolvableDm && pendingAttachments.map(a => (` | `          {pendingAttachments.map(a => (` | C7 |
| R21 | wtd | `          {resolvableDm && attachError && (` | `          {attachError && (` | C7 |

The `\|` in table cells stands for one `|` in the file.

- Totals: 21 rows (12 `wtd`, 4 `wrr`, 3 `wpi`, 2 `tda`).
- R6 and R7, and R12 and R13, each mutate the same line from stage `final`, so they do not interact.
- **No row for these lines:**
  - The imports: a missing import fails every case of the file at load.
  - The `return;` that skips the reselect on a refusal: it is not unique in its file. K1's `wardRoomActiveThread` and `detailReads(THREAD_A)` assertions guard it.
  - `setRefusal(null)` in the nested reply: its effect shows only while a retry is in flight.
  - The `shareError` guard (`{resolvableDm && shareError && (`): no case stages a share, which needs the screen-capture hook mocked (`WardRoomThreadDetail.shareScreen.test.tsx`). It reads the same `resolvableDm` as R20 and R21.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB; never `ConsultedEvidence.test.tsx` or `IntentSurface.bf812.test.tsx`)

**Run M1 (3 files):** TW, `src/components/workspace/__tests__/todosApi.test.ts`, `src/components/workspace/__tests__/WorkspaceFilesRail.test.tsx`.

**Run A (10 files):**
- `src/components/wardroom/__tests__/WardRoomPosts.crewScope.f266.test.tsx`
- `src/components/wardroom/__tests__/WardRoomThreadDetail.bf812.test.tsx`
- `src/__tests__/WardRoomDmSync.test.tsx`
- `src/__tests__/WardRoomThreadDetail.attach.test.tsx`
- `src/__tests__/WardRoomThreadDetail.shareScreen.test.tsx`
- `src/__tests__/WardRoomPostItem.test.tsx`
- `src/components/wardroom/__tests__/WardRoomPanel.lifecycle.ad1308s3a.test.tsx`
- `src/components/wardroom/__tests__/WardRoomPanel.windowmode.test.tsx`
- `src/components/ui/__tests__/closedSurfaces.ad1202.test.tsx`
- `src/components/__tests__/dockedPanels.ad1308s2b.test.tsx`

**Run B (8 files):**
- `src/components/workspace/__tests__/todosApi.test.ts`
- `src/components/workspace/__tests__/WorkspaceFilesRail.test.tsx`
- `src/components/workspace/__tests__/WorkspaceFilesRail.bf723.test.tsx`
- `src/components/workspace/__tests__/TodosList.test.tsx`
- `src/__tests__/WorkStateReconciliation.issue1375.test.tsx`
- `src/__tests__/ad1192OwnedWorkSurfaces.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.crewSession.test.tsx`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`

No `tsc` while a gate runs.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's, then §3's | From the saved prompt, on the base: write TW and apply T1-E1, T1-E2, T2-E1 and T2-E2 (stage `tests`). Then apply WD-E1 to WD-E9, write WR, apply WP-E1, WP-E2, SW-E1 and SW-E2 (stage `final`). Each SEARCH must match exactly once on the working-tree (CRLF) form, and each §6 `old` once in stage `final`. Type-check the emitted files in a scratch tree (`tsc_oracle.ps1`) before M1. | the base tree; the sha256 of each stage's emitted files |
| M1 | Builder | TW, T1-E1, T1-E2, T2-E1, T2-E2 | Write and apply them on the base; run Run M1. §4's table must hold: 11 red at the named assertions, 6 green, and every existing case of T1 and T2 green. Any departure is a hard stop. | each case's result and first failing assertion; the three test files' sha256 against stage `tests` |
| M2 | Builder | WD-E1 to WD-E9, WR, WP-E1, WP-E2, SW-E1, SW-E2 | Runs A and B: all green | each run's counts and warning lines; the four production files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 (the runner's dry run first) | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - No `git stash`; stage by path.
  - A red case of §4 that fails at its premise, rather than at the assertion §4 names, is a harness finding for the Architect: stop and report it. The premises:
    - C1, C3, C4, N1, N3: one post.
    - C5: one answer given.
    - K1: A's post held, B's composer empty after the switch, one post to B.
    - D1: two posts, `captain` then the agent.
    - C7: the DM strip shows the staged chip and the upload error; the attach button is gone after the switch; one post with today's body.
    - S1, S3: one call.
- **Reruns:** if a mutated file's sha256 changes after the campaign, rerun that file's rows. If a named killer changes, rerun the rows it kills. If a review round changes a block, emit the oracle again before the Builder applies it.
- **A repair round's runs:** a round that changes an emitted file (its sha256 differs from the Oracle row's record) runs Run A, plus each Run B file that imports or reads a file the round changes. A round that leaves every emitted file's sha256 unchanged (prose only) runs nothing, and the Build notes say so. `singleEntry.guard.ad1308.test.ts` reads, through its glob (`:9-11`), the non-test TypeScript sources under `ui/src/` that its pattern matches (`:10`), these four production files included; it runs whenever the round changes a production file. The Build notes list the files run and, for each Run B file not run, why it reaches no changed file.

## 8. What does not change

- **The routes and the server.** The main lane adds `Depends(require_crew_scope)` to the posts route after this merges (§11 step 6).
- **The DM path's outcomes:** BF-812's policy and 4xx notices and their texts, the 5xx fallback, the thinking indicator and the dual-write order. Only the notice's storage (§2 item 3) and the posts' token change.
- **A channel reply's 5xx or network failure:** text cleared, nothing shown, thread re-read.
- **A nested reply's non-4xx answers:** text cleared and the input closed. Its network failure: swallowed, text kept.
- **Start Work's other answers:** the string `detail`, the status fallback, and `WorkspaceFilesRail`'s guidance map (`:56-90`).
- **Thread creation, votes, the lock toggle, every Ward Room read, `crewScopeFetch.ts`.**
- **Visible text:** the strip now also shows outside a DM when the open thread has a notice, with the notice alone; one line is added under the nested-reply input (§2 item 7).

## 9. Follow-ups

**Settled here:**
- #2034 F266, the UI half for `POST /api/wardroom/threads/{id}/posts`. With BF-1108, F266's UI half is complete. F266 stays open for the main lane's routes.
- The Start Work refusal on token installs.

**Considered, deferred (the orchestrator files each on #2034 after the merge, after a duplicate search):**
- **The Ward Room's other Captain writes send no token, and their routes are ungated.**
  - Thread creation (`WardRoomThreadList.tsx:21-30`, `wardroom.py:277`) clears its form on any answer.
  - Votes (`WardRoomEndorsement.tsx:16-20`, `:366`, `:380`) ignore a non-OK answer.
  - The lock toggle `PATCH /api/wardroom/threads/{id}` (`BridgeSystem.tsx:190`, `FullSystem.tsx:105`, `wardroom.py:317`) flips its local state regardless of the answer.
  - If the main lane gates any of them, the HXI lane sends the token and shows the refusal there in one change.
- **A post's answer reselects its thread** (`useStore.ts:2644-2645` sets `wardRoomActiveThread`). An answer that lands after the Captain moved on pulls the view back: the channel reply's success or 5xx, the nested reply's answer other than a 4xx, the DM's `finally` (`WardRoomThreadDetail.tsx:179`).
- **The Ward Room composer's draft is one per component, not per thread:** in the three-pane layout, typed text follows a thread switch.

**Stated limits (not deferred):**
- A refused DM copy shows nothing: no copy's answer is checked: neither the two copies after an accepted chat answer (`WardRoomThreadDetail.tsx:161-169`) nor the fallback copy (`:170-174`), posted when the `chat` request ends in a 5xx or gets no answer, or when either of the two copies gets no answer. The posts route can still refuse them: its handler's own 400 (for example a locked thread or a restricted author, `messages.py:183-196`); a crew-scope answer that differs from the chat's, when the runtime's config changes between the two requests (`crew_scope_token` reads the runtime's current config on each request, `credential_store.py:501-512`; the keyring is read once, at startup, `runtime.py:2931`); or, for the fallback copy, the posts route's own crew-scope check. The gating order (§11) removes one case: both copies refused while the chat route is not gated.
- A channel reply refused after the Captain left its thread: the notice is kept in the thread view's state, so it shows when he returns only if that view stayed mounted (it unmounts while no thread is open, `WardRoomPanel.tsx:387-388`, `:406-407`, and remounts when the panel switches between its three-pane and single-pane layouts, `:370`); the text is not restored.
- Two channel replies in flight on one thread: each refusal sets that thread's notice when it arrives, so the notice shows the last refusal to arrive. Different submissions can produce identical notices; no submission identity is retained.
- A 5xx or network failure of a channel reply clears the text with nothing shown, as today.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1109 (#2034 F266 in part), UI only. The Ward Room's posts to `POST /api/wardroom/threads/{id}/posts` (`WardRoomThreadDetail.tsx`: the channel reply and the DM's two copies and fallback; `WardRoomPostItem.tsx`: the nested reply) and Start Work's `POST /api/threads/{id}/start-work` (`todosApi.ts`) go through `jsonPost`. A 4xx of a channel or nested reply keeps the text and names the refusal; the strip's notice is kept per thread. Contract: `prompts/bf-1109-ward-room-posts-and-start-work-send-crew-scope-token.md`, section 2.
>
> **Verify these properties:**
> 1. Each request carries `Authorization: Bearer <t>` exactly when the page address has `?token=<t>`. Otherwise it carries no `Authorization` header, and the only header the page sets is `content-type`. Method, URL and body are as today (C1, C2, D1, D2, N1, N2, S1, S2).
> 2. `postRefusal` returns `null` for any status outside 400 to 499 and reads the body only for a 401 or 403 (C5, C6). `refusalNotice` gives `crewScopeRefusal`'s text when it matches, otherwise BF-812's text (C3, C4, C5, W-R1).
> 3. The strip shows only the open thread's notice. A notice is set and cleared only for the thread it was sent from, and a notice for one thread never replaces another's (K1). The DM's existing notices keep their texts (`WardRoomThreadDetail.bf812.test.tsx`). Outside a resolvable DM the strip shows the notice alone: no attachment chip, upload error or share error (C7).
> 4. After a channel reply's 4xx, the thread is not re-read, and the text returns only when its thread is still open and the composer is empty (C3, K1). A 5xx keeps today's handling (C6).
> 5. A nested reply's 4xx keeps the input open with its text and shows the line (N3); an accepted reply closes it as today (N4).
> 6. Start Work's crew-scope refusal becomes the error message; any other detail is kept (S2, S3, `WorkspaceFilesRail.test.tsx:796-897`).
> 7. Each new case asserts its premise first, and its title starts with its case id. K1 answers its held post in a `finally`. Every case that sets `?token=` relies on an `afterEach` that restores `/`.
> 8. The comments added in §3 state only what the code does.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; in this order)

**Before step 3:** `grep -c -F "### BF-1109 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's results, the run counts, the campaign of record, §12's browser run and any departures.
2. **`PROGRESS.md`:** a new top entry dated with the host's local date. The heading's first 120 characters must not contain the word `open`. The heading: `**BF-1109 (<date>), #2034 F266 -- the Ward Room's thread posts and Start Work carry the page's crew-scope token, and a refused channel or nested reply keeps its text and names the refusal on its thread.**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; the Captain rebuilds `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - **The Captain sees** (§12);
   - "the UI half of F266 for the Ward Room's posts route, completing F266's UI half with BF-1108; the route's `Depends(require_crew_scope)` is the main lane's";
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1109 -- the Ward Room's thread posts and Start Work send the page's crew-scope token (`<date>`, #2034 F266)
   - **The rule.** Every post to POST /api/wardroom/threads/{id}/posts (the channel reply, the DM's two copies and fallback, the nested reply) and Start Work's POST /api/threads/{id}/start-work go through jsonPost. Each carries Authorization: Bearer <t> when the page address has ?token=<t>, and no Authorization header otherwise. wardRoomRefusal.ts names a 4xx: crewScopeRefusal's text when it matches, otherwise BF-812's. postRefusal reads only a 401 or 403 body. The thread view keeps one notice per thread and shows the open thread's. Outside a resolvable DM the strip shows that notice alone; its attachment chips and upload and share errors stay DM-only. A refused channel reply does not reselect its thread, and its text returns only while that thread is open and the composer is empty. A refused nested reply stays open with its text.
   - **Why.** #2034 F266: the posts route takes a client-supplied Captain author and no crew scope; the UI must send the token before the main lane gates it. Start Work's route is already gated, and the UI sent no token.
   - **Not covered.** The route (main lane; with or after F9's chat route); thread creation, votes and the lock toggle (ungated, no token sent); a refused DM copy (shown nowhere; stated limit); a 5xx or network failure of a channel reply (as before).
   - **Rejected.** Clearing one notice slot when the thread changes; a single notice slot keyed by thread id; a notice for a refused DM copy; sending the token from the ungated sites before their refusals are shown.
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`:** no row. The change is UI plumbing; no row was examined.
6. **#2034, after the merge (the orchestrator owns GitHub; #2034 stays open).**
   - Post: `UI half of F266 for POST /api/wardroom/threads/{id}/posts, and Start Work's token, done by BF-1109 in pull request #<n> (merge commit <sha>, <date>). With BF-1108, F266's UI half is complete. Contract: prompts/bf-1109-ward-room-posts-and-start-work-send-crew-scope-token.md.`
   - Post this for the main lane, filled in:

     > HXI lane. BF-1109 is merged (PR #<n>, merge commit <sha>). **What the UI sends:** `POST /api/wardroom/threads/{thread_id}/posts` (the channel reply, the DM's Captain and agent copies and its fallback copy, `WardRoomThreadDetail.tsx`; the nested reply, `WardRoomPostItem.tsx`) and `POST /api/threads/{thread_id}/start-work` (`todosApi.ts`) send `Authorization: Bearer <t>` when the HXI page address carries `?token=<t>`, and no Authorization header otherwise. Requests are same-origin, with `redirect: 'error'` and `cache: 'no-store'`, and no `?token=` on the request URL. **What it expects:** `require_crew_scope`'s answers, 401 `{"detail":"missing_or_malformed_authorization"}`, 401 `{"detail":"invalid_token"}` and 403 `{"detail":"crew_scope_token_unavailable"}` (`auth.py:53`, `:68`, `:72`), matched on status and code together. Keep the handler's own 400 and 422; the channel and nested replies show any other 4xx as "The server refused this request (<status>). Nothing was sent.". **What the UI does on a refusal:** the channel and nested replies keep the text and name the refusal on their own thread (the contract's section 2, items 4 and 5); the DM names a refusal of its chat request (BF-1102) and shows nothing for a refused thread copy; Start Work shows the crew-scope words in its dialog. **Order:** gate the posts route together with `POST /api/agent/{agent_id}/chat` (F9), or after it. Gated before it, on a vessel whose crew-scope token is set and readable, a page without the token can have its Ward Room DM answered by the agent while its thread copies are refused, with nothing shown. Start Work needs nothing from you; its route is already gated. **With no crew-scope token resolved:** a pass-through (`auth.py:54-56`), for example on a host with no secure keyring backend, except under BF-908's lock, checked first (`auth.py:52-53`): 403 while the keyring step is `UNREAD` or `UNAVAILABLE` and `auth.crew_scope_token` is empty (`crew_scope.py:73`, `:344-350`). **Ask the HXI lane before gating:** thread creation (`wardroom.py:277`), votes (`:366`, `:380`) and the lock `PATCH` (`:317`) send no token, and their UI sites drop a refusal silently. `belief_revision.captain_counts_as_source` stays false until the posts route is gated. **Consumers to check:** backend tests that post to these routes with a token configured. The desktop shell opens the HXI without `?token=`, so name it in your PR.
   - File §9's three deferrals as new items, numbered after #2034's highest item id, after a duplicate search.
7. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
8. **One documents commit,** staged by path. Verify that `gen_ad_ledger.py --check` exits 0 and that `grep -c -F "### BF-1109 -- " DECISIONS.md` prints 1.

## 12. PR text rules and the live check

**Title:** `HXI Ward Room: the thread posts and Start Work carry the crew-scope token from the page address, and a refused post keeps its text and says why` (no `AD-` or `BF-`, and none of close, fix or resolve).

**Body:**
- UI only. The Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- Decided by the Architect: the Ward Room's posts and Start Work go through `jsonPost`; a refused channel or nested reply keeps its text and names the refusal; the strip keeps one notice per thread (section 2).
- The order of work: the UI half of #2034 F266 for the Ward Room's posts route. The main lane gates it after this merges, with or after F9's chat route.
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check below.
- Follow-ups: section 9.
- `Refs #2034`, with no closing word. It closes no issue.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers.

**Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing. Run the same pattern over the title and the body.

**What a person can observe:**
- Today, before the main lane gates the posts route: the channel reply, the nested reply and the DM's copies carry the header when the page has `?token=`. A refusal the posts route already makes, such as a locked thread (`messages.py:183-184`, a 400 at `wardroom.py:362-363`), now shows "The server refused this request (400). Nothing was sent." on a channel reply (above the composer) or a nested reply (under its input), and the text is kept: the nested input keeps it, and the channel reply's text returns while its thread is still open and its composer empty (section 2 item 4). Before this change both dropped it silently. A refused DM copy still shows nothing (section 9).
- Start Work's route is already gated. On a vessel whose crew-scope token is set and readable, opened without the token, the dialog's error now reads "The vessel requires its crew-scope token: open the HXI with it. Nothing was sent." instead of `missing_or_malformed_authorization`. With the token, its crew-scope check no longer refuses it. The route's other answers are unchanged, for example its 503 "CrewSession ingress is not available" when the orchestrator or its services are off (`threads.py:279-290`).
- The Ward Room's crew-scope notices show where a gated route refuses on its crew-scope check: the channel and nested replies once the posts route is gated, the DM once `POST /api/agent/{agent_id}/chat` is gated (BF-1102). On a vessel whose crew-scope token is set and readable (its keyring's entry or `auth.crew_scope_token`), that is a page opened without the token or with a wrong one. Under BF-908's lock (`auth.py:52-53`: the keyring step is `UNREAD`, not read yet, or `UNAVAILABLE`, not readable, and `auth.crew_scope_token` is empty; `crew_scope.py:64-73`, `:344-350`), every gated route refuses whatever the page carries, and the notice reads "The crew-scope token cannot be read on the vessel. Nothing was sent.". Step 4's windows (below the steps) give each case.

**The live check (the Captain's actions, after the merge; optional).** Steps 1 to 3, 5 and 6 expect the same whichever routes are gated. Step 4's expectations depend on which routes are gated and on the vessel's token: Step 4's windows, below the steps.

Prerequisites, all of them:
1. In `D:\ProbOS`, pull `main`, run `cd ui; npm run build`, then hard-refresh the HXI (Ctrl+Shift+R). No vessel restart: this change is UI only, and a UI build leaves the running backend as it is (Step 4's windows).
2. Chrome or Edge, with developer tools (F12) open on the Network tab.
3. A Ward Room channel with at least one thread that has a post, and a Ward Room DM thread with a crew member.

Steps:
1. Open the HXI with `?token=<the vessel's crew-scope token>` added to its address (if the vessel has none, use `tok-f266`). In the Ward Room, open a channel thread and send a reply. Expected: the request named `posts` (method POST) shows the request header `Authorization: Bearer <what you typed>`, and the reply appears.
2. Click Reply under a post and send a nested reply. Expected: the same header on its `posts` request.
3. In a DM thread, send a message. Expected: the `chat` request carries the header, and so does every `posts` request after it.
4. Open the HXI without `?token=` and repeat steps 1 to 3. Expected: no request has an `Authorization` header, and each surface does what its cell of Step 4's windows gives for the vessel's routes and token.
5. A refusal the route makes today. On the Bridge, open the Communications station. Its THREADS list has a lock button beside each recently active thread (its label reads `Lock thread <title>`). Lock the channel thread from step 1. Then, with the page opened as in step 1, send a channel reply and a nested reply in it. Expected: each `posts` request answers 400; "The server refused this request (400). Nothing was sent." shows above the composer and under the nested input; each keeps its text; no post appears. Unlock the thread with the same button.
6. Only on a vessel whose crew-scope token is set and readable, and only if you mean to start that work: in a room, submit Start Work with the page opened with `?token=`. Expected: the `start-work` request carries the header and is not refused by the crew-scope check (no crew-scope text shows). Any other error of the route shows in the dialog as before and is not this change: for example its 503 "CrewSession ingress is not available" when the orchestrator or its services are off (`threads.py:279-290`), or an admission code such as the 409 `crew_session_terminal_not_reopenable` for a session in a terminal state (`threads.py:302-326`). Opened without the token: the dialog shows "The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.".
7. Paste what each step showed on #2034, labelled by step.

**Step 4's windows.** A route is gated when its handler declares `require_crew_scope`: the posts route's `wardroom_create_post` in `src/probos/routers/wardroom.py`, the chat route's `agent_chat` in `src/probos/routers/agents.py`. The running vessel serves the handlers it loaded when it started (`create_app`, `src/probos/__main__.py:967`, served by uvicorn at `:1023-1026`), so read both at the commit the vessel was started from, not in the tree prerequisite 1 pulled; neither is gated on `origin/main` at `9c2838d18`. Each cell is the normal path (the agent answers each chat request that passes its crew-scope check) for a vessel whose crew-scope token is set and readable, the page opened without `?token=`:

| Window | Channel reply and nested reply | DM message |
|---|---|---|
| Neither route gated | posted as usual | the agent answers; both copies posted as usual |
| The chat route gated, the posts route not | posted as usual | "The vessel requires its crew-scope token: open the HXI with it. Nothing was sent." above the composer; no copy posted; the composer cleared, as BF-1102 left it |
| Both gated | the same text, above the composer (channel reply) or under its input (nested reply); each keeps its text | as in the row above |
| The posts route gated, the chat route not (not supported: §11 step 6 asks the main lane not to) | as in the row above | the chat request is answered; both copies refused; nothing shown (section 9) |

- With a wrong `?token=` instead, each cell that shows a text shows "The token in this page's address was refused. Nothing was sent." instead.
- On a vessel where no crew-scope token resolves and BF-908's lock (next bullet) does not hold, for example a host with no secure keyring backend (`crew_scope.py:139-140`) and `auth.crew_scope_token` empty, every cell is "posted as usual" or "the agent answers; both copies posted as usual" (`auth.py:54-56`).
- Under BF-908's lock (`auth.py:52-53`: the keyring step is `UNREAD` or `UNAVAILABLE` and `auth.crew_scope_token` is empty; `crew_scope.py:73`, `:344-350`), a gated route answers 403 whatever the page carries: each cell that shows a text shows "The crew-scope token cannot be read on the vessel. Nothing was sent.", and so does Start Work's dialog; an ungated route answers as usual.

| Result | Decision |
|---|---|
| Steps 1 to 6 as expected | the requests carry the header and the refusals show as section 2 says; acceptance is section 13 |
| Step 1, 2, 3 or 6: no `Authorization` header with `?token=` | defect |
| Step 4: an `Authorization` header | defect |
| Step 4: a cell of Step 4's windows that shows a text shows none, or its channel or nested reply's text is cleared | defect |
| Step 4: a post appears in a cell that shows a text | the routes or the token are not as read for Step 4's windows: check them; not this change |
| Step 5: no notice, or a text cleared | defect |
| Step 6 without the token: the raw code shows | defect |
| Any step: "The crew-scope token cannot be read on the vessel. Nothing was sent." | the vessel's keyring (BF-908's lock, `auth.py:52-53`), not this change |
| Any step: no answer | check the vessel first |

**What the Captain cannot see:** a crew-scope notice from a route not yet gated (Step 4's windows give which surface can show one in which window); at any time, the per-thread rule (K1) and a refused DM copy (shown nowhere: a stated limit).

**Without the Captain:** the orchestrator can run Playwright against the worktree on the vite dev server (`npx vite --host 127.0.0.1 --port <a free port>`, where `window.__store` exists). Use the stubs and socket routes of BF-1102's section 12 recipe (`prompts/bf-1102-dm-posts-send-crew-scope-token.md`), plus:
- `POST **/api/wardroom/threads/*/posts`: 200 `{id: 'srv-post'}` when `authorization` is `Bearer tok-f266`, otherwise 401 `{detail: 'missing_or_malformed_authorization'}`;
- `GET **/api/wardroom/threads/*`: `{thread: <a full WardRoomThread with that id>, posts: [<one post>]}`; `GET **/api/wardroom/channels`: one channel; `GET **/api/wardroom/channels/*/threads*`: `{threads: [<the thread>]}`.

Setup: after dismissing the welcome overlay, run `__store.setState({ wardRoomView: 'channels', wardRoomActiveChannel: <id> })`, then `await __store.getState().selectWardRoomThread(<thread id>)`, with the Ward Room panel open. Assertions:
1. Opened with `?token=tok-f266`: the channel reply and the nested reply each carry `authorization: Bearer tok-f266`; no notice shows.
2. Opened without a token: a channel reply shows "The vessel requires its crew-scope token: open the HXI with it. Nothing was sent." in the strip above the composer, and the composer keeps the text. A nested reply shows the same text under its input, and the input keeps its text.
3. At 1280 x 720 and at 390 x 844 (record it if the panel does not open in that layout), while each text shows, record:
   - the strip's span and the nested line's bounding boxes;
   - each one's number of lines (its height divided by its computed line height);
   - that the strip's and the post item's `scrollWidth` do not exceed their `clientWidth`.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists only the files of the batch's contracts: this contract's (the four production files, TW, T1, T2 and this prompt); BF-1108's (the files its contract names, and its prompt); BF-1107's while BF-1107 is on this branch and not yet on `origin/main`; and the tracking files the batch's M3 writes (`PROGRESS.md`, `DECISIONS.md` and the ledger pair). No other file is listed.
3. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1109 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750) §2.1 and §2.3. **Absorbed:** each request sends the header form only. The page's own `?token=` stays #2034 F267.
- [Fetch standard, HTTP-network-or-cache fetch](https://fetch.spec.whatwg.org/#http-network-or-cache-fetch), [MDN Request.cache](https://developer.mozilla.org/docs/Web/API/Request/cache), [WPT cache-mode](https://asuth.searchfox.org/firefox-main/source/testing/web-platform/tests/fetch/http-cache/cache-mode.any.js). `cache: 'no-store'` may add `Pragma` and `Cache-Control: no-cache` request headers, and browsers differ. **Absorbed** into §2: the requests are not byte-identical to today on the wire, and no stub or fixture matches on those headers.
- [React, Preserving and Resetting State](https://react.dev/learn/preserving-and-resetting-state): a component kept mounted across items keeps its state. **Adapted:** the notice is stored per thread, because the view is not keyed and late answers exist.
- Internal: BF-812 (the 4xx rule and its text), BF-1102 (`crewScopeRefusal`, `jsonPost`, round 2's R2-1 single-slot finding), BF-1108 (reading only 401 and 403 bodies), AD-574b (the DM dual-write), AD-1083 (Start Work).
- `docs/research/reference-projects.md`: not examined; this is UI plumbing.
- Blind spots settled:
  - the nested reply, which F266 does not name (N1 to N4);
  - the DM's agent copy (D1);
  - the strip stays mounted across threads, and a late answer arrives (K1);
  - the DM's staged attachments and upload errors survive a switch to the channel view, because the panel stays mounted (C7; round 1 R1);
  - the reselect that pulls the view back (K1; §9);
  - another 4xx such as "Thread is locked" (C5);
  - a 5xx keeps today's handling (C6).

## 15. Verified Against Codebase (2026-12-22 at `52a97a8fcd17041576f0e67f6061c8cd8b1da46b`)

```
git log --oneline -3   (52a97a8fc Merge #2229 BF-1103; ebce6048a BF-1103 M3; 785860767 merge)
git ls-tree HEAD
  850a8fb95517ee07291bf2a368895d9b162f541a ui/src/components/wardroom/WardRoomThreadDetail.tsx
  333929bcf4a9223688eba5dbd72ba0c8a1794c30 ui/src/components/wardroom/WardRoomPostItem.tsx
  f37d624657a368840e239af1201855284e889cd6 ui/src/components/workspace/todosApi.ts
  9bac63ce1d31f6169a19837f6bc6cd19846c8267 ui/src/components/workspace/__tests__/todosApi.test.ts
  3b6a4b66794b2f10888d0513bc6d941e0d6b4583 ui/src/components/workspace/__tests__/WorkspaceFilesRail.test.tsx
  e1a5550d4f95c19b17756ff3cd37a48cb1e4157c ui/src/utils/crewScopeFetch.ts
git log origin/main --since="3 days ago" -- ui/src/components/wardroom todosApi.ts todosApi.test.ts WorkspaceFilesRail.test.tsx crewScopeFetch.ts
  219e28f9f BF-1102 M2; 49ef2fecb BF-1102 M1
git diff --stat HEAD <bf-1107 branch> -- ui/src ; git diff --stat HEAD <bf-1108 branch> -- ui/src
  conversationController.ts, speechRecognitionArbiter.ts, ProfileChatTab.tsx, pressLease.bf1107 test (no file of this change)
git diff --stat HEAD <bf-1104 branch> -- ui/src   (wakeWord.ts, WakeWordIndicator.tsx and their tests)
crewScopeFetch.ts (Read, whole): 5-7 pageToken; 11-16 crewScopeFetch; 18-24 jsonPost; 27-33 readJson; 47-50 errorCode; 64-70 crewScopeRefusal
WardRoomThreadDetail.tsx (Read, whole): 9-10 imports; 64 replyText; 74-76 denial; 78 early return; 88 isThinking; 93-117 submitReply to the DM pending;
  98-106 postCaptain; 108-113 channel path; 116 setDenial(null); 140-145 policy notice; 146-157 4xx (153); 161-169 dual-write; 170-174 fallback;
  175-180 finally (179 reselect); 336-339 strip comment and condition; 341 chips testid; 349 chips map; 372-377 upload and share errors; 378-380 notice span; 487-499 textarea "Reply..."
WardRoomPostItem.tsx (Read, whole): 1-5 imports; 9-55 ReplyInput (14 text; 16-33 submit; 35-54 return); 101 "Reply"; 104 ReplyInput
WardRoomPanel.tsx 370-407: the three-pane detail at 386-388 and 406-407 is not keyed
useStore.ts 2644-2653 selectWardRoomThread sets wardRoomActiveThread then reads the detail; 740 wardRoomThreadDetail; 742 wardRoomView; 749 wardRoomDmChannels
types.ts 591-611 WardRoomThread; 613-627 WardRoomPost; 974-980 StartWorkRequest
todosApi.ts (Read, whole): 9-10 imports; 12 type re-export; 100-123 startRoomWork (104-111 request; 112-122 failure)
WorkspaceFilesRail.tsx 42 import; 56-90 startWorkErrorMessage (87-88 default); 697 startRoomWork; 715 setStartError
WorkspaceFilesRail.test.tsx 33-36 todosApi partial mock; 153 stubGlobal fetch; 738-750 and 1079-1088 exact init; 796-897 detail cases
todosApi.test.ts (Read, whole 60 lines): 1 imports; 3 the T1-E1 SEARCH; 13-16 afterEach; 58-60 the T1-E2 SEARCH
WardRoomThreadDetail.bf812.test.tsx (Read, whole): 36-53 stub; 190-236 BF-1102 W-B1, W-N0, W-R1
WardRoomDmSync.test.tsx (Read, whole): Response doubles with status; 84-102 and 218-233 the post-only path
routers: wardroom.py 255, 277, 317, 331-363, 366, 380, 394, 459 (no require_crew_scope); threads.py 30, 266-270;
  agents.py 2966-2967 (agent_chat, no crew scope); auth.py 31, 52-53, 55-56, 68, 72
ward_room/messages.py 163-198: create_post's ValueErrors at 174, 182, 184, 196, before the INSERT (comment 198)
round 1 repair (2026-12-22, read at c2 dee571bec; none of these files is in the batch):
  stations.tsx 101-104 Communications' Expand calls setWardRoomView('channels'); 105-108 its THREADS list renders BridgeThreads
  useStore.ts 2680 setWardRoomView sets wardRoomView only; App.tsx 137 and WardRoomPanel.tsx 406-407 keep the detail mounted
  BridgeSystem.tsx 166 ThreadManagement (245-246 BridgeThreads); 172 activity limit=10; 188-196 toggleLock; 217-219 "Lock thread <title>"
  wardroom.py 362-363 ValueError -> HTTPException(400); threads.py 279-290 503 "CrewSession ingress is not available"
  auth.py 52-53 BF-908 lock (403), 54-56 pass-through without a configured token
  WardRoomThreadDetail.tsx (c2) 195-216 uploadAttachment: 196-197 "Too large", 211 the chip; no `locked` read in ui/src/components/wardroom (Grep: 0)
round 2 repair (2026-12-22, read at c3 5ba2ebfb4; origin/main 9c2838d18):
  auth.py 52-53 the BF-908 lock, checked first; 54-56 pass-through; 66-69 401 missing_or_malformed_authorization; 71-72 401 invalid_token
  credential_store.py 501-512 crew_scope_token reads the runtime's current config; 515-521 crew_scope_locked; security/crew_scope.py 338-350 token and locked (no config token, keyring unread or unreadable); runtime.py 2931 the one keyring load
  git show origin/main: agents.py 2966-2967 agent_chat without require_crew_scope; wardroom.py require_crew_scope: 0 matches
  WardRoomThreadDetail.tsx (c3) 107-108 composer and the thread's notice cleared on each send; 117-131 channel path; 145 chat; 158-161 policy notice; 168-171 chat 4xx returns before the copies; 178-182 the two copies; 186 fallback
  WardRoomPostItem.tsx (c3) 20-38 nested submit: text cleared only after a non-4xx answer; wardRoomRefusal.ts 7-15
  WardRoomPanel.tsx 370 the three-pane branch; 387-388 and 406-407 the detail rendered only while a thread is open
  threads.py 302-326 open_or_resume's codes to 404, 503, 409, 422; crew_session.py 3664-3665 crew_session_terminal_not_reopenable; WorkspaceFilesRail.tsx 56-90 startWorkErrorMessage, 713-715 the catch
  Run B's seven other files: Grep of their import and mock lines for main, App, components/wardroom or a wardroom module: 0; WardRoomThreadDetail.tsx reaches production only through WardRoomPanel.tsx:4, wardroom/index.ts:1, App.tsx:20
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py   CEILING AD-1433, NEXT AD-1434 (unused: this is a BF)
git log --all --format=%s | grep -o -E "BF-11[0-9][0-9]"   BF-1102, BF-1103, BF-1104, BF-1107, BF-1108
git log --all --format= --name-only -- "prompts/bf-11*"   bf-1100 to bf-1105, bf-1107, bf-1108
git branch --list -a "*bf-11*"   bf-1100 to bf-1105, bf-1107, bf-1108
gh issue list --state all --search "\"BF-1109\" in:title" -> [] ; "\"BF-1110\" in:title" -> [] ; "\"BF-1106\" in:title" -> #2231
Grep "BF-11(0[89]|1[0-9])\b" PROGRESS.md, DECISIONS.md, docs/development/roadmap.md   no matches
```

### Absence Verified (2026-12-22, `52a97a8fc`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | The UI posts to the posts route only from the sites §5 names | Grep `api/wardroom\|wardroom/` in `ui/src`, glob `!**/__tests__/**`; Grep ``['"`]/api/['"`]\s*\+\|`/api/\$\{\|/api/\$\{\|apiBase\|API_BASE`` in `ui/src` (same glob); Grep -i ``['"`]wardroom\|/wardroom['"`$]\|WARDROOM_\|wardroomUrl\|wardroomBase`` in `ui/src` (same glob) | Posts: `WardRoomThreadDetail.tsx:98`, `:162`, `WardRoomPostItem.tsx:19`. Other writes: `WardRoomThreadList.tsx:21`, `WardRoomEndorsement.tsx:13-14`, `BridgeSystem.tsx:190`, `FullSystem.tsx:105`. Reads: `useStore.ts:2604`, `:2632`, `:2647`, `:2659`, `:2673`, `:2712`, `BridgeCommunications.tsx:31`, `BridgeSystem.tsx:172`, `FullSystem.tsx:84`. `FullSystem.test.tsx:45` is a test outside `__tests__`. Second Grep: no matches. Third: test ids, navigation names, storage keys | yes |
| 2 | Start Work has one production caller | Grep `start-work` in `ui` (glob `!dist/**`); Grep -l `start-work\|startRoomWork` in `ui/src` | `todosApi.ts:105`. Files: todosApi, WorkspaceFilesRail.tsx (`:42`, `:697`), ApprovalsCenterPanel.tsx (comment `:53`), and three test files; e2e `conversation-viewport.spec.ts:841`, `:1228` | yes |
| 3 | Only two tests check these requests' exact init | Grep `/posts\|headers\|toHaveBeenCalledWith\|calls\[` in `ui/src` glob `**/{WardRoom*,*wardroom*,*WardRoom*}.test.tsx`; Grep `headers\|toHaveBeenCalledWith\(.*start-work` in `ProfileChatTab.crewSession.test.tsx`; Read `WorkspaceFilesRail.test.tsx:725-950`, `:1040-1099`; Read `holdRequest` in `WorkStateReconciliation.issue1375.test.tsx:1059-1073` | Ward Room: URLs or bodies only (`WardRoomDmSync.test.tsx:62`, `:100`, `:119`, `:199`, `:230`), and BF-1102's chat headers (`bf812:207`, `:218-220`); `WardRoomThreadList.multiAgent.test.tsx:76` and `wardroomDestination.consumers.ad1308s3d.test.tsx:88` check store calls, not a request. crewSession `:113` (an artifact answer). WorkspaceFilesRail `:738-750`, `:1079-1088` exact; `:859` objectContaining. WorkStateReconciliation routes by URL only | yes |
| 4 | No explicit `?raw` import or `readFileSync` names the four production files; the one glob, which reads the non-test TypeScript sources its pattern matches (the four production files included), matches nothing §3 writes (re-run at c2 `dee571bec`) | Grep `\?raw\|import\.meta\.glob\|readFileSync` in `ui/src`; Read `singleEntry.guard.ad1308.test.ts:1-30`; Grep `openAgentProfile\|openGroupChatThread\|openWardRoom` in the four production files at stage `final`; Grep `WardRoomThreadDetail\|WardRoomPostItem\|todosApi\|wardRoomRefusal` in `tests`, `scripts`, `src`, `desktop`, `.github`, and in `ui` outside `src`, `dist` and `node_modules` | Explicit `?raw` and `readFileSync` name other files only (the nearest, `WorkspaceFilesRail.test.tsx:48`, reads `WorkspaceFilesRail.tsx`). `singleEntry.guard.ad1308.test.ts:9-11` is the only `import.meta.glob`. It reads every production `.ts`/`.tsx` under `src/` (exclusions at `:10`), the four files included. It blanks comments (`:21-25`) and flags only member reads and bare calls of the three `open*` initializers (`:17-18`, `:27-30`). The four files name none of them (0 matches). Elsewhere: comments only (`tests/test_ad1271_scaffolding_is_not_work.py:27`, `src/probos/routers/wardroom.py:336`, `:338`) and a type import (`ui/e2e/conversation-viewport.spec.ts:10`, `TodoStep`); no reader | yes |
| 5 | The posts route declares no crew scope | Grep `^@router\.\|HTTPException\|status_code=\|require_crew_scope\|JSONResponse\(` in `wardroom.py`; Grep -B4 `require_crew_scope` in `threads.py` | wardroom.py: routes and `HTTPException` lines only, no `require_crew_scope`. threads.py: `:30` import, `:270` start-work | yes |
| 6 | No e2e spec checks these requests' headers | Grep ``wardroom/threads\|wardroom/posts\|wardroom/channels/[^'"`]*threads\|start-work`\|/posts` `` in `ui/e2e`; Read `conversation-viewport.spec.ts:836-855`; Grep `Reply\.\.\.\|wardroom-dm-policy-denial\|wardroom-dm-attachment-chips` in `ui/e2e` | GET thread-list stubs in nine specs; the Start Work fixture matches `postDataJSON()` only (`:842`); third Grep: no matches | yes |
| 7 | No test at the base clicks a post item's Reply button, so none submits a nested reply (re-run at c2 `dee571bec`) | Grep -l ``<WardRoomThreadDetail\|<WardRoomPostItem\|<WardRoomPanel\|from ['"][./]*wardroom['"]\|WardRoomPanel['"]`` in `ui/src`, glob `**/*.test.*`; Grep -i ``ByText\(\s*['"/]\^?reply\|name:\s*['"/]\^?reply\|['"]reply['"]`` in `ui`, glob `{src/**/*.test.*,e2e/**}` | Renderers: nine files at the base (`WardRoomThreadDetail.bf812`, `WardRoomPanel.lifecycle.ad1308s3a`, `WardRoomPanel.windowmode`, `closedSurfaces.ad1202`, `dockedPanels.ad1308s2b`, `WardRoomThreadDetail.shareScreen`, `WardRoomDmSync`, `WardRoomPostItem`, `WardRoomThreadDetail.attach`), plus TW. "Reply" matches: TW `:135` (this change's), `WardRoomPostItem.test.tsx:63`, `:99`, `:107` (the flat view's "replying to" label), and data strings in `liveToolProgress.shells:163`, `conversationController:926`, `:998`, `ProfileChatTab.metadata:99`, `ProfileChatTab.threadTranscript:181-182`, `threadMessages:19`, `:46`, `:48`, `:158`, `:163`; none in `ui/e2e` | yes |
| 8 | The strip's notice has the writers and readers §5 names | Grep `setDenial\|denial\b\|setReplyText` in `WardRoomThreadDetail.tsx` | `:64`, `:76`, `:96`, `:116`, `:143`, `:153`, `:339`, `:378-379`, `:489` | yes |
| 9 | Tests that render the panel | Grep -l (wardroom index or `WardRoomPanel` import) in `ui/src` glob `**/*.test.*` | 4 files, all in Run A | yes |
| 10 | Thread detail views are not keyed by thread | Grep `<WardRoomThreadDetail\|<WardRoomPostItem\|<ReplyInput` in `ui/src` | `WardRoomPanel.tsx:388`, `:407` (no `key`); `WardRoomThreadDetail.tsx:328`, `:331` (`key={post.id}`); `WardRoomPostItem.tsx:104` (`ReplyInput`), `:107-108` (the recursive child, `key={child.id}`) | yes |

## Build notes

Written at M3 on 2026-12-22 from the tree at `df1c24f3c` (the HXI batch branch `fix/bf-1107-1108-1109-hxi-lease-and-crew-scope-token-sites-20261222`, which holds this change, BF-1107's and BF-1108's), the Builders' reports and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (17 new cases: 14 in the new test file TW and 3 in `todosApi.test.ts` (T1), plus two rewritten exact-init assertions in `WorkspaceFilesRail.test.tsx` (T2); 11 of the 100 cases of the three files red on the base; 21 mutation rows: 12 in `WardRoomThreadDetail.tsx`, 4 in `wardRoomRefusal.ts`, 3 in `WardRoomPostItem.tsx` and 2 in `todosApi.ts`); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-22 (wave 9 of the HXI queue), written against main `52a97a8fc` and built on BF-1108's candidate (the branch's order: BF-1107's contract and first code, BF-1108, then this change; this change's files are disjoint from theirs: BF-1107 and BF-1108 both change `ProfileChatTab.tsx` and this change does not touch it). The build took four review rounds under two decisions of the Captain's round-three brake: round 1 (the whole candidate) returned `NOT READY` with one P2 finding in a production file and six P3 and one size finding; round 2 (the delta of the repair) returned `NOT READY` with five P3 findings in the contract's text and one P4 correction of a record; round 3 (the delta of round 2's repair) returned `NOT READY` with six findings in the contract's live-check text; and round 4 (the delta of round 3's repair, under the brake's first decision: continue, one more round, text only) resolved all six and returned `NOT READY` with one P4 finding, a file count in the Oracle row, which the brake's second decision (rescope) repaired as text only, with no round five. After round 1 no review found anything in the production code or the tests.

### What was built

- `2fd723646` BF-1109: the build prompt (the Ward Room's thread posts and Start Work carry the page's crew-scope token, and a refused channel or nested reply keeps its text and names the refusal on its own thread)
- `e908d2a34` BF-1109, M1: the tests (red first on the base)
- `dee571bec` BF-1109, M2: the Ward Room's posts and Start Work carry the page's crew-scope token, and a refused channel or nested reply keeps its text and names the refusal on its own thread (#2034 F266 in part) (candidate c2, reviewed in round 1)
- `3d321af31` BF-1109: the contract after review round 1 (the Architect's 32 pairs on the findings R1 to R8)
- `5ba2ebfb4` BF-1109, c3: a DM's staged attachments and its upload and share errors show only in a DM with a resolvable target (review round 1, R1 and R8) (candidate c3, reviewed in round 2)
- `7c588e20f` BF-1109: the contract after review round 2 (the Architect's 20 pairs on the findings R1 to R6: the live check's windows, the decision table, Start Work's promise, one false sentence of section 9)
- `9a3df884d` BF-1109: the contract after review round 3 (the Architect's 15 pairs on the findings R1 to R6 and three preventive narrowings, under the round-three decision: continue, one more round, text only)
- `3da0bc059` BF-1109: the contract after review round 4 (the brake's second decision: rescope; one phrase, the Oracle row's per-stage file count, text only)
- `c4831cf1b` BF-1109: the contract after BF-1110's round 2 (item C of the Architect's answer: two narrowings of the guard's coverage claim, text only)

BF-1108's and BF-1107's commits sit between these on the branch: they touch none of this change's files. The change's own files, `git diff --numstat 52a97a8fc 7c588e20f` limited to them (the production code is unchanged since c3):

```
37	26	ui/src/components/wardroom/WardRoomPostItem.tsx
42	28	ui/src/components/wardroom/WardRoomThreadDetail.tsx
15	0	ui/src/components/wardroom/wardRoomRefusal.ts
8	9	ui/src/components/workspace/todosApi.ts
384	0	ui/src/components/wardroom/__tests__/WardRoomPosts.crewScope.f266.test.tsx
50	1	ui/src/components/workspace/__tests__/todosApi.test.ts
8	6	ui/src/components/workspace/__tests__/WorkspaceFilesRail.test.tsx
```

The production files are the contract's 13 blocks (`WardRoomThreadDetail.tsx`: WD-E1 to WD-E9, the channel reply, the DM's two copies and the fallback copy through `jsonPost`, the per-thread notice map and its strip, and round 1's `resolvableDm`; `WardRoomPostItem.tsx`: WP-E1 and WP-E2, the nested reply; the new `wardRoomRefusal.ts`: `refusalNotice` and `postRefusal`; `todosApi.ts`: SW-E1 and SW-E2, Start Work through `jsonPost` with the crew-scope words in the error), the four edit blocks of two existing test files (T1-E1, T1-E2, T2-E1, T2-E2) and the new test file TW written whole.

| File | Base (main `52a97a8fc`) | At c3 (unchanged since) |
|---|---|---|
| `WardRoomThreadDetail.tsx` | `86EF9FD180A26B126888F4A4A038F718C2D0F155DA590680B3F78E391FFEED8A` | `09BC35C31048295431D17FFBAB400CEF1958BB7B56AA7BA7783A72D6C4CF6452` (23,371 bytes; at c2 `58D04F47...2A1C`, 23,121 bytes) |
| `WardRoomPostItem.tsx` | `24D3587ACFE43CD877DD3F51016798D806B5108CEB9C6DEF88E380BCE5914223` | `6EA1373D8B6A11089CC2E59F33B284F692D01A312677B3C01E0B2A1652B95CCC` (4,843 bytes) |
| `wardRoomRefusal.ts` (new) | none | `EA70C08A8F148979E3C5052FF0DF1CEF1CB9010250C042C4B6FDD9DD528374CD` (1,015 bytes) |
| `todosApi.ts` | `099CFD690E44F9F8044470C8DADF1B9AC658AEE69585418651A2786F8BA7AD1C` | `A719509015D0FC4B946EB7D4337ED32EF95E09F8774E91F221961596DBBB7870` (5,491 bytes) |
| `todosApi.test.ts` | `1BDC37B9B1E6694BA59FC9981841FDCC900ADFF806695C70B8BDA7FB22C27242` | `7812364BCF47A2EB5F3FCC212A7CB6EE50DF1BC10C309FA7C0796575D475EDD4` (5,016 bytes) |
| `WorkspaceFilesRail.test.tsx` | `767E60CA920FEBF527E847DFF5BAEA7EA24BCB10BD8C130B5D38FD0B7F250B36` | `D62872E49A5281EF7D658E6C13122437DDE117CA90734FC5394E332892E4E79D` (56,728 bytes) |
| `WardRoomPosts.crewScope.f266.test.tsx` (new) | none | `F1BA115478121488327717BDD8232C2517CE4607392EA93581E5B61B6F043BB8` (16,176 bytes; at c2 `C1D70FE9...2092`, 14,612 bytes) |

The seven files equal the files the orchestrator's script emitted from the contract's blocks (`check_blocks_bf1109.py`, working-tree line endings, CRLF), at c2, after round 1's repair, and again after the contract-only repairs of rounds 2, 3 and 4 (the same 3 sha256 values of stage `tests` and 7 of stage `final`: the oracle's `hashes.json` is identical).

### Red first (M1) and the focused set (M2)

The Builders' guarded runs (`vitest_guarded.ps1`, one worker, a 1,024 MB cap; read by the orchestrator from the saved logs in `%TEMP%\hxi-capped`), and the orchestrator's own runs:

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run M1 (TW, T1 and T2; the Builder) | the base's production files, M1's tests | 3 | 10 of the 16 new cases red (C1, C3, C4, C5, K1, D1, N1, N3, S1, S3), 6 green, all 83 existing green |
| The base's red table with the repaired tests (the orchestrator, `base-bf1109-r1`) | main `52a97a8fc`'s production files, c3's tests | 3 | 11 failed, 89 passed (100) |
| Run A (10 files; the Builder, `m2-bf1109-runA`) | c2 | 10 | 82 passed |
| Run B (8 files; the Builder, `m2-bf1109-runB`) | c2 | 8 | 166 passed |
| TW alone (the Builder, `m1r-bf1109-tw`) | c2's production files, c3's TW | 1 | 1 failed (C7), 13 passed (14) |
| Run A plus `singleEntry.guard.ad1308.test.ts` (11 files; the Builder, `m2r-bf1109-runA`) | c3 | 11 | 87 passed |
| The consolidated focused set of the three changes of the batch (78 files in seven guarded runs of at most 12; the orchestrator, `batchfocus-1` to `batchfocus-7`) | the batch head after merging main and BF-1107's repair | 78 | 1,125 passed |

The base's 11 red cases fail at the assertions the contract's section 4 table names (TW's line numbers at c3: C1 at 170, C3 at 193, C4 at 214, C5 at 228, K1 at 260, C7 at 305, D1 at 321, N1 at 348 and N3 at 371; T1's S1 at 83 and S3 at 107): C7 fails on the base at the notice (no strip exists outside a DM) and on c2's production file at the staged chip (TW 306, `drill.png` still shown), which is how round 1's P2 was proved; the 6 new cases green on the base (C2, C6, D2, N2, N4, S2) are compatibility guards. The `.err.txt` of the repair's Run A has the same sha256 as c2's (one `not wrapped in act` line on `dockedPanels.ad1308s2b` and the lifecycle test's "suspended inside an act scope": no line names this change).

**Which Run B files the repair round ran.** Round 1's repair (c3) ran Run A plus `singleEntry.guard.ad1308.test.ts`: 11 files, 87 cases, all green (the guard's four cases at `m2r-bf1109-runA-20261222-064659.out.txt:78-81`). The guard reads, through its glob (`:9-11`), the non-test TypeScript sources under `ui/src/` that its pattern matches (`:10`), the four production files of this change included, so it covers the changed `WardRoomThreadDetail.tsx`; it is a Run B file, and the Architect's first statement that Run B was not needed because no file it covers changes was wrong about it. The other seven Run B files were not run: none reaches either changed file (`WardRoomThreadDetail.tsx` reaches production only through `WardRoomPanel.tsx:4`, `wardroom/index.ts:1` and `App.tsx:20`; none of the seven imports or mocks `main`, `App`, `components/wardroom` or a Ward Room module). Round 2's repair changed the contract only and ran nothing.

### Campaign of record

The orchestrator's runner `run_rows_bf1109.py` (not in the repository; a row counts as killed only when EVERY case id its cell names fails), one guarded run (one worker) of the test file section 6 names per row (TW for the Ward Room rows, T1 for `todosApi.ts`, and `WardRoomThreadDetail.bf812.test.tsx` for R10), the file restored and hashed after each run. First on c2 (19 rows, baseline 109 of 109 over TW, T1, T2 and the BF-812 file), then, because round 1's repair changed `WardRoomThreadDetail.tsx` and TW, again on c3 with the two new rows (R20 and R21; 13:54:04 to 13:57:12Z):

| Row | File mutated | Killer run | Failed cases on c3 |
|---|---|---|---|
| BASE (TW, T1, T2 and the BF-812 file, unedited code) | none | all four | 0 of 110 |
| R1 | `WardRoomThreadDetail.tsx` | TW | 1 of 14: K1 |
| R2 | `WardRoomThreadDetail.tsx` | TW | 1 of 14: K1 |
| R3 | `WardRoomThreadDetail.tsx` | TW | 1 of 14: C3 |
| R4 | `WardRoomThreadDetail.tsx` | TW | 2 of 14: C1, D1 |
| R5 | `WardRoomThreadDetail.tsx` | TW | 5 of 14: C3, C4, C5, C7, K1 |
| R6 | `WardRoomThreadDetail.tsx` | TW | 1 of 14: K1 |
| R7 | `WardRoomThreadDetail.tsx` | TW | 4 of 14: C3, C4, C5, K1 |
| R8 | `WardRoomThreadDetail.tsx` | TW | 1 of 14: D1 |
| R9 | `WardRoomThreadDetail.tsx` | TW | 5 of 14: C3, C4, C5, C7, K1 |
| R10 | `WardRoomThreadDetail.tsx` | the BF-812 file | 1 of 10: W-R1 |
| R11 | `wardRoomRefusal.ts` | TW | 1 of 14: C6 |
| R12 | `wardRoomRefusal.ts` | TW | 2 of 14: C4, K1 |
| R13 | `wardRoomRefusal.ts` | TW | 1 of 14: C5 |
| R14 | `wardRoomRefusal.ts` | TW | 4 of 14: C3, C4, K1, N3 |
| R15 | `WardRoomPostItem.tsx` | TW | 1 of 14: N1 |
| R16 | `WardRoomPostItem.tsx` | TW | 1 of 14: N3 |
| R17 | `WardRoomPostItem.tsx` | TW | 1 of 14: N3 |
| R18 | `todosApi.ts` | T1 | 1 of 7: S1 |
| R19 | `todosApi.ts` | T1 | 1 of 7: S3 |
| R20 | `WardRoomThreadDetail.tsx` | TW | 1 of 14: C7 |
| R21 | `WardRoomThreadDetail.tsx` | TW | 1 of 14: C7 |

0 restore failures on c2 and in the 22 runs on c3; every run ended as expected and every named killer is among the failed cases of its row (several rows also fail others, which follow from the code: R5, R7, R9, R12 and R14 break the refusal text or its routing that K1, C4 and C5 read). Round 2's contract-only repair changes no file: the campaign stands.

### Type check, the whole UI suite and a real-browser check

- `npx tsc -b` through `tsc_guarded.ps1` (milestone `bf1109-c3-5ba2ebfb4`, the branch head at c3): **exit 0** in 21.7 s (peak 1,435 MB). On the batch head `9a3df884d` (`ui` tree `1468fb820ec667ee58f8ea579022eb18be18b278`, the tree of every later commit: they change contract text only), milestone `batch1-merged-ui1468fb82` at 16:09:52Z 2026-12-22, run while the main lane's gate `bf-1106` was running (the Architect's ruling of 2026-12-18 on #2173: one guarded run per milestone): **exit 0** in 23.6 s (peak 1,366 MB, start charge 74.3%).
- The whole UI suite through `run_suite_bf1089.ps1` (one worker, two shards, no gate running): on the batch head `12a495ef0` (`ui` tree `1468fb820ec667ee58f8ea579022eb18be18b278`): shard 1/2 (label `batch1-s1of2-12a495ef0`, 17:19:27 to 17:29:44Z 2026-12-22) **exit 0**, 286 files and 3,545 tests passed (616.8 s, peak 1,392 MB); shard 2/2 (label `batch1-s2of2-12a495ef0`, 17:29:54 to 17:39:14Z) **exit 0**, 286 files, 3,289 tests passed and 1 skipped (560.8 s, peak 1,471 MB); together 572 files and 6,834 tests passed, 1 skipped; no gate was running (the main lane ran single pytest processes beside them), and the operator's live archive file was unchanged after each shard. The main lane's merge of `origin/main` (`8cb5184f5`: the music host client's bound; no file under `ui/`) came after the shards and changes no `ui/` file, so the batch's `ui` tree is the same at the gate.
- A real-browser check by the orchestrator at c3 and at the base (record `live-bf1109-chromium.md`, outside the repository): Chromium through Playwright against a vite dev server of the candidate and one of the base (main `9c2838d18`), one at a time (the work trees share `ui/node_modules` and so vite's dependency cache), every `/api/` request answered inside the browser, nothing reached a vessel. With `?token=tok-f266` the channel reply and the nested reply each carried `Bearer tok-f266`; without a token the stub's 401 gave the strip's text above the composer (2 lines at 11 px, 395 px wide in a 419 px parent, no overflow at 1280 or 390 px) and the nested line's text under its input, each keeping its text; a wrong token and the keyring text showed their own notices; a stubbed 400 "Thread is locked" showed "The server refused this request (400). Nothing was sent." (one line) on both and kept both texts. On the base the same pages sent no header, showed no notice and cleared both texts: the Captain's words were lost without a word. The check did not cover the DM's chat-first path, Start Work, or round 1's repair (a staged DM chip leaving with the view): that needs a resolvable DM and a real upload, which case C7 reproduces in jsdom and its rows R20 and R21 kill.

### Review

Each round a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builders), by reading.

- **Round 1** (the whole candidate c2, 27 minutes): `NOT READY`, `Size findings: 1`, eight findings, the design otherwise holding (the bearer at all seven sites, the refusal helper, the per-thread notice map, the channel and nested refusals, Start Work, the 19 rows, the readers and mocks, the gating order). **R1 (P2, production):** the notice strip opens outside a DM (this change added the open thread's notice to it) but its three DM-only children, the staged attachment chips, `attachError` and `shareError`, rendered unconditionally; Bridge Communications' Expand sets the Ward Room's view to `channels` while the panel stays mounted, so a DM's staged chip or error could show under a channel's refused reply. R2: the live check's text had false premises (a locked thread already gives a 400 notice today; the steps against the gating window; Start Work answers 503). R3: a refused DM copy needs no token change. R4: "the notice says which answer it was by its text" was false. R5: section 13's file enumeration could not hold for the batch. R6: Absence row 4 denied the glob text reader it enumerates. R7: Absence row 7 searched less than it claimed. R8 (size): `installNetwork` had one caller. The Architect repaired it: 32 pairs on the contract, `resolvableDm` in the production file and the new case C7 (red on the base and on c2, green after), and the helper inlined (R8 deleted in this round, with the round's other repairs).
- **Round 2** (the delta c2 to c3: the contract's 32 pairs, `WardRoomThreadDetail.tsx` and TW; 19.7 minutes): `NOT READY`, `Size findings: 0`. R1 and R8 of round 1 resolved and the production repair and C7 held (`resolvableDm` equals the base's DM condition; the notice span is gated only by `shownDenial`; the fixture and the mutation rows R9, R20 and R21 hold); the delta changed no shared contract. Five P3 findings, all in the contract's text with ordinary reach, two introduced by the repair: R1 a decision-table row called an accepted post a defect on a vessel with no crew-scope token; R2 the live check treated the chat route's gate and the posts route's gate as one window (the DM refuses on the chat gate alone: it posts to the chat route first and returns before either copy); R3 the "only" visibility statement left out BF-908's lock, which answers before the no-token pass-through; R4 step 6 promised that Start Work starts when its services are on (its admission codes can still answer 404, 409 or 422); R5 "two refusals with one status read the same" is false (a 401 has two texts); and R6 (P4), a record correction (the guard is a Run B file: see above). The Architect repaired it with 20 pairs, a windows table derived from the code and seven more sentences of the same classes found on re-reading; no block changed.
- **Round 3** (the delta of round 2's repair: the contract's 20 pairs; 21.6 minutes): `NOT READY`, `Size findings: 0`. Round 2's R1, R2, R4, R5 and R6 resolved, R3 in part; no finding in the production file or the test file (the oracle's hashes were round 1's); no shared contract changed. Six findings in the contract's live-check text, all with ordinary reach: R1 (P3, introduced by round 2's repair) the windows table said to read the route handlers "on the vessel's `main`" while the first prerequisite pulls `main` and rebuilds the UI without a restart, but the running backend serves the handlers it loaded when it started; R2 (P3, half introduced) the keyring states: a host with no secure keyring backend passes through when no token is configured, and BF-908's lock is `UNREAD` or `UNAVAILABLE` with an empty configured token, which the text omitted or called "cannot be read"; R3 (P3, introduced) "two when the agent answers" is not an invariant (a network failure of either copy makes the catch post the Captain's copy again) and the table's outcomes assumed an answering agent; R4 (P3, introduced) "any other answer of the route shows in the dialog" (a success closes it); R5 (P3, older) section 2 gave the accepted-chat rationale for every refused DM copy, the fallback copy included; R6 (P4, introduced) section 7's repair-round rule required Run A for a prose-only repair.
- **The round-three brake, first decision** (the Architect, a read-only call at effort high; recorded on #2034, comment 7958015687): **continue**, one more round, text only, scope R1 to R6 and three preventive narrowings from his re-read, the contract only; reason: four of the six were regressions of round 2's repair (a rescope cannot carry them) and a split would land the code beside known false sentences in the check the Captain follows. His 15 pairs were applied (commit `9a3df884d`; the oracle's hashes unchanged, all 21 rows hold once; the contract is still 1,431 lines). No code or test file was run for a repair that changes only prose and leaves every emitted file's sha256 unchanged (section 7's rule, as repaired).
- **Round 4** (the delta of those 15 pairs; 12.9 minutes): `NOT READY`, `Size findings: 0`. All six findings of round 3 resolved; nothing in the code or the tests; sections 3, 4 and 6 and the DECISIONS block unchanged. One finding: R1 (P4, ordinary reach, not introduced by any repair; it is in the first draft) the milestone table's Oracle row said the record is "the sha256 of the seven edited or new files per stage", while the oracle's `hashes.json` holds 3 files in stage `tests` and 7 in stage `final`.
- **The round-three brake, second decision** (comment 7958802115 on #2034): **rescope, no round five.** The row is repaired as text only ("the sha256 of each stage's emitted files", commit `3da0bc059`), checked by string counts only (the wave-2 precedent). The same phrase was repaired in BF-1108 and BF-1110. After BF-1110's round 2 found that "one glob reads every production file" is false (the guard's glob matches the non-test `.ts` and `.tsx` sources under `ui/src/`; `ui/src/audio/pcmCaptureWorklet.js` is production code outside it), the Architect extended the rescope to the two places this contract says so (section 7's run rule and an Absence row), as text only and with the rule unchanged (commit `c4831cf1b`). Totals for BF-1109: review 81.5 minutes over four rounds (27, 20, 21.6, 12.9), Architect about 26, build and repair about 36.

### Departures

None in the design. The contract's text changed after the build: 32 pairs after round 1, 20 after round 2 (the Architect's; his expected line count after the second set was 1,432 and is 1,431, because one pair adds nine lines, not ten), 15 after round 3 (the first brake decision), one after round 4 (the second) and two glob narrowings (item C of BF-1110's round 2 answer); every later set left the contract at 1,431 lines and every emitted file's sha256 unchanged (the oracle script re-emitted all of them after each set: 0 changed, 21 rows hold once). `WardRoomThreadDetail.tsx` (7 lines inserted, 5 deleted) and TW changed after round 1 (c3: the Builder's edits equal the oracle's re-emission). The Architect's first statement that no Run B file needed a run was corrected in the Build notes (above). The other four production files and T1 and T2 did not change after M2.

### Findings recorded

- **To be filed on #2034 after the merge, after a duplicate search** (the contract's section 9): the Ward Room's other writes take a Captain identity from the client and are ungated, and their UI sites send no token and drop a refusal silently: thread creation (`wardroom.py:277`; `WardRoomThreadList.tsx`), the endorsements (`:366`, `:380`; `WardRoomEndorsement.tsx`) and the lock `PATCH` (`wardroom.py:317`; `BridgeSystem.tsx`, `FullSystem.tsx`); a post's answer reselects its thread (`useStore.ts`), so an answer that lands after the Captain moved on pulls the view back, and the Ward Room composer's draft is one per component, so in the three-pane layout typed text follows a thread switch. The first deferral of BF-1108's section 9, Start Work's missing token, is repaired by this change.
- **Stated limits** (section 9): a refused DM copy is shown nowhere (neither copy's answer is checked, nor the fallback copy's); the strip's notice is kept in the thread view's state, so it shows when the Captain returns only if that view stayed mounted; two channel replies in flight on one thread show the last refusal to arrive, with no tie to a submission; the Ward Room's crew-scope notices show on the channel and nested replies once the posts route is gated and in the DM once the chat route is gated.
