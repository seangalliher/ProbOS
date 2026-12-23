# BF-1111 -- a policy refusal of a profile-chat send is shown above the composer in every chat, and no `system` row of the per-agent buffer is posted back to the vessel as history (#2034 F268, F271)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22
**Status:** ready to build after the HXI batch 1 (BF-1107, BF-1108, BF-1109) merges. Blocks are written against `4066936b35809c9e74b246dabe9007cbfe4209bc`, where the three files below have these blobs: `ProfileChatTab.tsx` `c6774cebd`, `ProfileChatTab.crewScope.f9.test.tsx` `71396cb73`, `ProfileChatTab.bf718.test.tsx` `c3de80b7e`. If a blob differs at the build base, re-anchor mechanically, and ask the Architect if a design point moves. It rides in one batch with BF-1110 (one gate, one pull request); the two share no file.
**Dependencies:** BF-1102's notice (`crewScopeNotice`) and its attempt fence, both in the base.
**Estimated tests:** §4. 5 new cases (5 red) in one existing file; 1 existing case rewritten (red on the base after the rewrite).
**Save as:** `prompts/bf-1111-policy-refusal-notice-and-history-without-system-rows.md`

## 0. Scope

**In scope (UI only):** #2034 F268 and F271.
- A policy refusal of a turn that `sendText` posts (typed, or spoken in a call) is shown in BF-1102's notice above the composer, with or without an active thread, and is no longer written to the per-agent buffer.
- The two posted histories built from the per-agent buffer (`sendText` and the 1:1 open-mic arm) leave out `system` rows.
- F271: `threadRows` gains a second call site.

Files:
- production: `ui/src/components/profile/ProfileChatTab.tsx`;
- tests: `ui/src/components/profile/__tests__/ProfileChatTab.crewScope.f9.test.tsx` and `ui/src/components/profile/__tests__/ProfileChatTab.bf718.test.tsx`.

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `conversationController.ts`, `useStore.ts`, `profileTranscript.ts`, `chat/policyDenial.ts`, `utils/crewScopeFetch.ts`, `IntentSurface.tsx`;
- the meeting arm's `historyProvider` (`ProfileChatTab.tsx:2512-2519`);
- every test file not named in §4;
- #2034 F269, F270.

## 1. Problem (anchors in `4066936b`)

1. **A policy refusal is written where a chat with a thread does not show it.**
   - `ProfileChatTab.tsx:2395-2400` writes `denialNotice(refusal)` as a `system` row of the per-agent buffer.
   - With an active thread, the transcript is the thread's messages (`profileTranscript.ts:100-106`).
   - The vessel's refusal is a 403 `{error: 'intent_denied', intent, reason}` (`api.py:224-240`), with no thread id and no thread row.
   - So in a warm 1:1 chat, the Captain's message stays unanswered and nothing says why.
2. **`system` rows go back to the vessel as the agent's turns.**
   - The send's `history` (`:2006-2011`) and the 1:1 open-mic arm's `historyProvider` (`:2596-2602`) map every non-`user` row to `role: 'agent'`.
   - The vessel puts the last 10 rows of the request's `history` into the turn (`agents.py:3657`, `req.history[-10:]`), and the agent's prompt prints each as `  {role}: {text}` (`cognitive_agent.py:11354-11360`).
   - The buffer's `system` rows have two writers: the refusal (`:2398`) and AD-809's `/personality` answer (`:2388`).
3. **On the handler's success path, the `/personality` answer is already shown.**
   - The vessel appends the command and a `role="system"` reply to the thread (`agents.py:3099-3115`) and returns `thread_id` (`:3125-3128`).
   - Each committed row is pushed (`threads/__init__.py:1405-1414`, `:1583`; `runtime.py:1483-1517`).
   - The open thread reloads (`useStore.ts:3600-3625`; `ProfileChatTab.tsx:1693-1700`).
   - The view is pointed at the answered thread before `:2386` (`:2337`, `:2376`).
   - Its buffer row (`:2388`) is not what shows it; that row is only posted back.
   - **Not on its failure path.** The handler and both appends share one `try` (`agents.py:3093-3115`). When any of them raises, the `except` branch sets the reply `Personality command failed; please try again.` (`:3116-3124`), and the route returns it with `thread_id` and `system: true` (`:3125-3132`), with no reply appended. The UI's `system: true` branch writes it only to the buffer (`:2386-2390`), which a chat with an active thread does not show (`profileTranscript.ts:100-106`), so that reply is hidden. No structured field tells it apart: `applied` is `None` for a list, a clear and an unknown name too (`personality_command.py:49`, `:59`, `:70`), and `thread_id`, `system`, `dag` and `results` are the same on every path (`agents.py:3125-3132`). Only the reply's text (`:3122`) differs from the handler's replies (`personality_command.py:44-48`, `:56-58`, `:66-69`, `:76-79`), and a UI rule keyed on that text would break silently when the vessel rewords it (Absence 13). The fix is the vessel's: append the failure reply, as `/mode` does on every path (`mode_command.py:134-142`). It is outside this UI wave: §9 FU6.
4. **F271.** `threadRows` (`ProfileChatTab.crewScope.f9.test.tsx:231-234`) has one call site (`:335`).

## 2. Solution (where another section restates a rule, this section governs)

1. **A policy refusal is the vessel's answer, as a crew-scope refusal is.**
   - In `sendText`: `const sendRefusal = crewScopeRefusal(res.status, data) ?? (policyDenial ? denialNotice(policyDenial) : null);` with `policyDenial = policyDenialOf(data)`.
   - The existing branch then applies: the attempt fence (`:2315`), `setCrewScopeNotice({ agentId: requestAgentId, text })`, `return`.
   - The BF-812 buffer branch (`:2391-2401`) is removed.
   - The notice keeps BF-1102's rules: its place above the composer, its key on the agent, its test id `bf1102-crew-scope-notice`, and its clearing at the next send or open-mic turn (`:1995`, `:2607`).
   - The check moves above the thread handling (`:2319-2382`). That handling reads `data.thread_id`, which the vessel's 403 body does not carry (`api.py:232-239`).
   - **In a chat without a thread, the text moves from a transcript row to the notice;** in a chat with a thread, it now shows at all.
2. **The posted history leaves out `system` rows.**
   - `historyTurns(messages)` returns the rows that are not `system`, then the last 20 of them.
   - `sendText`'s `history` and the 1:1 arm's `historyProvider` are built from it, with their mappings unchanged.
   - With no `system` row in the buffer, both histories are as before.
3. **`/personality` is unchanged.** On the handler's success path its answer shows from the thread (§1.3), and its buffer row stays: hidden while the view shows a thread, and no longer posted. Its failure reply stays hidden in a chat with an active thread, as on the base (§1.3; FU6, the vessel's).
4. **F271.** P1 calls `threadRows()`, which gives it a second call site.
5. **Visible text.**
   - The refusal's text is unchanged: `denialNotice` (`chat/policyDenial.ts:46-48`), `Policy refused this request (rbac). Nothing was sent.` for the reason `rbac`, which is 53 characters.
   - It is shown in the slot of `:3069-3073` (11 px, padding `6px 12px`, a block that wraps at spaces), which already carries BF-1102's 81-character text.
   - §12's browser run measures it at 1280 and 390 px.
   - **Stated limit:** the reason comes from the vessel (`api.py:238`), and the slot sets no `overflowWrap`, so a single reason token wider than the slot is not wrapped.
6. **No new log line.**

**Rejected:**
- A local `system` row in the thread transcript: a load keeps only rows that carry the thread's id (`useStore.ts:2511-2513`), so the next load drops it.
- A second notice slot: a second state and a second fence for the same "the vessel refused this turn".
- Keeping the refusal as a buffer row in a chat without a thread: two places for one send's two refusal kinds, a `system` row to filter, and a rule for "warm at answer time".
- Sending `system` rows as `role: 'system'` (BF-813's IntentSurface form): the agent's prompt would print the HXI's own sentence ("Nothing was sent.") as context.
- A notice for `/personality`: on success the thread already shows the vessel's row, so it would show twice; a notice for its failure alone would have to match the reply's text, the response's only failure marker, which breaks silently when the vessel rewords it (§1.3).
- Changing the meeting arm's `historyProvider`: its result goes to `submitTranscript` (`conversationController.ts:652`), which takes only `text` (`ProfileChatTab.tsx:2533-2536`), so it is never posted.

*Decided by the Architect within the delegated envelope:* an existing text moves to an existing slot, and the HXI stops posting its own notes as turns. No security or governance control changes.

## 3. The change

### 3.1 `ui/src/components/profile/ProfileChatTab.tsx`

**PC-E1**
SEARCH:
```tsx
    signal.removeEventListener('abort', cancel);
  }
}

export function ProfileChatTab({ agentId, threadId, onArtifactOpen, composerRef, composerInputRef }: Props) {
```
REPLACE:
```tsx
    signal.removeEventListener('abort', cancel);
  }
}

/** BF-1111 (#2034 F268): the per-agent buffer rows a turn posts as its `history`: the last 20 rows that are not
 *  `system`. A `system` row is a note, not a turn (AD-809's `/personality` answer is one). */
function historyTurns(messages: readonly AgentProfileMessage[] | undefined): AgentProfileMessage[] {
  return (messages ?? []).filter((message) => message.role !== 'system').slice(-20);
}

export function ProfileChatTab({ agentId, threadId, onArtifactOpen, composerRef, composerInputRef }: Props) {
```

**PC-E2**
SEARCH:
```tsx
  // BF-1102 (#2034 F9): a refusal by the chat route's crew-scope check, kept with the agent of the refused turn and
  // shown above the composer, as the Ward Room's refusal strip is, so it shows with or without an active thread.
```
REPLACE:
```tsx
  // BF-1102 (#2034 F9): a refusal by the chat route's crew-scope check, kept with the agent of the refused turn and
  // shown above the composer, as the Ward Room's refusal strip is, so it shows with or without an active thread.
  // BF-1111 (#2034 F268): so is a policy refusal (BF-812) of a turn sendText posts.
```

**PC-E3**
SEARCH:
```tsx
    const conv = useStore.getState().agentConversations.get(requestAgentId);
    const history = (conv?.messages || [])
        .slice(-20)  // Last 20 messages (10 exchanges)
        .map(m => ({
```
REPLACE:
```tsx
    const conv = useStore.getState().agentConversations.get(requestAgentId);
    const history = historyTurns(conv?.messages) // BF-1111 (#2034 F268): the turns only
        .map(m => ({
```

**PC-E4**
SEARCH:
```tsx
      // BF-1102 (#2034 F9): a refusal by the route's crew-scope check is the vessel's answer, not the agent's: the
      // notice above the composer, never the agent-authored '(no response)' below.
      const sendRefusal = crewScopeRefusal(res.status, data);
```
REPLACE:
```tsx
      // BF-1102 (#2034 F9): a refusal by the route's crew-scope check is the vessel's answer, not the agent's: the
      // notice above the composer, never the agent-authored '(no response)' below. BF-1111 (#2034 F268): so is a
      // policy refusal (BF-812), in a chat with or without an active thread.
      const policyDenial = policyDenialOf(data);
      const sendRefusal = crewScopeRefusal(res.status, data) ?? (policyDenial ? denialNotice(policyDenial) : null);
```

**PC-E5**
SEARCH:
```tsx
      // BF-812: an AD-698 refusal has no `response`, so it fell through to the
      // agent-authored '(no response)' below -- telling the Captain the agent
      // had nothing to say. A refusal is not an outage; render it as system
      // policy state and never mirror it into the transcript as an agent turn.
      const refusal = policyDenialOf(data);
      if (refusal) {
        useStore.getState().addAgentMessage(
          requestAgentId, 'system', denialNotice(refusal),
        );
        return;
      }
      const reply = data.response || '(no response)';
```
REPLACE:
```tsx
      const reply = data.response || '(no response)';
```

**PC-E6**
SEARCH:
```tsx
      historyProvider: () => {
        const conv = useStore.getState().agentConversations.get(armAgentId);
        const msgs = conv?.messages ?? [];
        return msgs.slice(-20).map((m) => ({
```
REPLACE:
```tsx
      historyProvider: () => {
        const conv = useStore.getState().agentConversations.get(armAgentId);
        return historyTurns(conv?.messages).map((m) => ({ // BF-1111 (#2034 F268): the turns only
```
(The meeting arm's provider at `:2512-2515` is indented two spaces deeper, so this SEARCH occurs once; the oracle checks it.)

**PC-E7**
SEARCH:
```tsx
      {/* BF-1102 (#2034 F9): the route's crew-scope check refused the last turn from this view; shown while this view shows that turn's agent. */}
```
REPLACE:
```tsx
      {/* A refusal of the last turn from this view, by the route's crew-scope check (BF-1102, #2034 F9) or, for a turn sendText posts, by policy (BF-1111, #2034 F268); shown while this view shows that turn's agent. */}
```

## 4. Tests

**Test files (keys).** A block whose id begins with one of these keys is a test block:

| Test file |
|---|
| T1 `ui/src/components/profile/__tests__/ProfileChatTab.crewScope.f9.test.tsx` |
| T2 `ui/src/components/profile/__tests__/ProfileChatTab.bf718.test.tsx` |

- **T1** keeps BF-1102's harness: the real ProfileChatTab, conversation controller, speech arbiter and crewScopeFetch, with doubles only at the edges. It gains two constants, one helper with two call sites (`mountWarm`: P1 and H3) and one `describe` block, and its `resetStore` also clears `composerDrafts` (T1-E4).
- **T2** rewrites one case. That case pinned the refusal as a buffer row in a warm thread, which is the defect.
- **State after a failed assertion:** no new case holds a deferred request (every answer is immediate). T1's existing `afterEach` (`:299-308`) unmounts, resets the controller and the arbiter, unstubs, clears storage, resets the store and restores `/`. With T1-E4 the store reset also clears `composerDrafts`, the composer's draft map, which an open-mic transcript writes through `setInput` (`ProfileChatTab.tsx:453-460`, `:2604-2605`; H2's `captainSays('hello')`). Before T1-E4 it cleared only the legacy `chatDrafts`, and no global setup resets the map (Absence 12). **Stated limit:** the `scrollIntoView` shim of T1's `beforeEach` (`:290-295`, BF-1102's) is not removed. It is installed only when jsdom lacks the method, with the same `vi.fn()` value each time, and `vitest.config.ts` does not turn off per-file isolation (it has no `isolate` key), so the shim cannot reach another test file. Restoring it would change a BF-1102 line for no observable effect.

| Case | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|
| P1 | red | the notice is absent (`notice()` is `null`), expected `POLICY` (premise: one POST, with `thread_id` `dm`) |
| P2 | red | the notice is absent, expected `POLICY` (premise: no thread mapped; one POST without `thread_id`) |
| H1 | red | the POST's `history` holds turns 1 to 19 and `{role: 'agent', text: PERSONALITY}`, expected turns 0 to 19 (premise: one POST, message `next`) |
| H2 | red | the open-mic POST's `history` roles are `['user', 'agent', 'agent']`, expected `['user', 'agent']` (premise: one POST, message `hello`) |
| H3 | red | the second POST's `history` is `[{user, '/personality formal'}, {agent, PERSONALITY}]`, expected the first row only (premise: the buffer holds the `system` row after the answer, and no notice shows) |
| T2 case | red | the notice is absent (`getByTestId` throws inside `waitFor`) |

Totals: 5 new cases (5 red); 1 rewritten case (red on the base). The saved base run (6 red, 39 green) predates T1-E4; T1-E4 changes the shared setup and cleanup (`resetStore`, which T1's `beforeEach` and `afterEach` run) but adds no case or assertion, and M1 measures the table again with it.

**Green guards** (unchanged, in Runs A and B):
- T1's V-S1 to V-F2: the slot's key on the agent, its clearing at the next attempt, and the fence `:2315` that now also serves the policy refusal.
- `ProfileChatTab.bf1088.test.tsx:386`: a history keeps agent rows.
- `ProfileChatTab.crewScope.f264.test.tsx`: posted histories with no `system` row.
- T2's other cases.

### 4.1 `ui/src/components/profile/__tests__/ProfileChatTab.crewScope.f9.test.tsx`

**T1-E1**
SEARCH:
```tsx
const REFUSED = "The token in this page's address was refused. Nothing was sent.";

type JsonValue = Record<string, unknown>;
```
REPLACE:
```tsx
const REFUSED = "The token in this page's address was refused. Nothing was sent.";
/** BF-1111: `denialNotice` for the reason `rbac` (`chat/policyDenial.ts`), and an AD-809 `/personality` answer. */
const POLICY = 'Policy refused this request (rbac). Nothing was sent.';
const PERSONALITY = 'Personality set to `formal` for this thread.';

type JsonValue = Record<string, unknown>;
```

**T1-E2**
SEARCH:
```tsx
function sendTyped(text: string): void {
  const input = screen.getByPlaceholderText('Message...');
  fireEvent.change(input, { target: { value: text } });
  fireEvent.keyDown(input, { key: 'Enter' });
}
```
REPLACE:
```tsx
function sendTyped(text: string): void {
  const input = screen.getByPlaceholderText('Message...');
  fireEvent.change(input, { target: { value: text } });
  fireEvent.keyDown(input, { key: 'Enter' });
}

/** BF-1111: mounts the 1:1 chat on the warm thread `dm` with no open mic (P1, H3). */
async function mountWarm(): Promise<void> {
  seed(mkThread('dm', ['captain', AGENT_ID], false));
  localStorage.removeItem(MIC_KEY);
  await act(async () => {
    render(<ProfileChatTab agentId={AGENT_ID} threadId="dm" />);
    await flush();
  });
  expect(useStore.getState().threadIdByAgent.get(AGENT_ID)).toBe('dm');
  expect(notice()).toBeNull();
}
```

**T1-E3**
SEARCH:
```tsx
      expect(getConversationState()).toBe('listening');
      expect(notice()).toBeNull();
    } finally {
      for (const release of held.splice(0)) release();
    }
  });
});
```
REPLACE:
```tsx
      expect(getConversationState()).toBe('listening');
      expect(notice()).toBeNull();
    } finally {
      for (const release of held.splice(0)) release();
    }
  });
});

describe('BF-1111 a policy refusal is shown above the composer, and no system row is posted back as a turn', () => {
  // P1: a typed send in the warm thread `dm`, refused by policy (the vessel's 403, api.py's intent_denied body)
  it('P1 a policy refusal in a warm thread is shown above the composer and adds no system or agent row', async () => {
    chatAnswer = { status: 403, body: { error: 'intent_denied', reason: 'rbac' } };
    await mountWarm();

    sendTyped('typed');
    await act(async () => { await flush(); });

    expect(chatPosts().map((post) => post.body.thread_id)).toEqual(['dm']);
    await waitFor(() => expect(notice()?.textContent).toBe(POLICY));
    expect(conversation()).toEqual([{ role: 'user', text: 'typed' }]);
    expect(threadRows().some((message) => message.role !== 'user')).toBe(false);
  });

  // P2: a typed send in a 1:1 chat with no thread (a cold chat), refused by policy; the 403 body names no thread
  it('P2 a policy refusal in a cold chat is shown above the composer, not in the transcript, until the next send', async () => {
    chatAnswer = { status: 403, body: { error: 'intent_denied', reason: 'rbac' } };
    seedCold(false);
    render(<ProfileChatTab agentId={AGENT_ID} />);
    await act(async () => { await flush(); });
    expect(useStore.getState().threadIdByAgent.has(AGENT_ID)).toBe(false);

    sendTyped('typed');
    await act(async () => { await flush(); });

    expect(chatPosts().map((post) => 'thread_id' in post.body)).toEqual([false]);
    await waitFor(() => expect(notice()?.textContent).toBe(POLICY));
    expect(screen.getAllByText(POLICY)).toHaveLength(1);
    expect(conversation()).toEqual([{ role: 'user', text: 'typed' }]);

    chatAnswer = { status: 200, body: { response: 'Answer.' } };
    sendTyped('again');
    await act(async () => { await flush(); });

    expect(chatPosts()).toHaveLength(2);
    expect(notice()).toBeNull();
  });

  // H1: a cold chat whose buffer holds 20 turns, then a system row (AD-809's /personality answer is one)
  it('H1 a typed send posts as history the last 20 turns of the buffer and no system row', async () => {
    seedCold(false);
    const turns: Array<{ role: 'user' | 'agent'; text: string }> = Array.from({ length: 20 }, (_, index) => ({
      role: index % 2 === 0 ? 'user' : 'agent',
      text: `turn ${index}`,
    }));
    for (const turn of turns) useStore.getState().addAgentMessage(AGENT_ID, turn.role, turn.text);
    useStore.getState().addAgentMessage(AGENT_ID, 'system', PERSONALITY);
    render(<ProfileChatTab agentId={AGENT_ID} />);
    await act(async () => { await flush(); });

    sendTyped('next');
    await act(async () => { await flush(); });

    const posts = chatPosts();
    expect(posts.map((post) => post.body.message)).toEqual(['next']);
    expect(posts[0].body.history).toEqual(turns);
  });

  // H2: the 1:1 open mic outside a call, in the warm thread `dm`; the conversation controller posts the arm's history.
  // The rows' text key is not asserted (§9 FU5).
  it('H2 an open-mic turn posts as history the buffer turns and no system row', async () => {
    await openMic(false);
    await act(async () => {
      useStore.getState().addAgentMessage(AGENT_ID, 'user', 'before');
      useStore.getState().addAgentMessage(AGENT_ID, 'system', PERSONALITY);
      useStore.getState().addAgentMessage(AGENT_ID, 'agent', 'reply');
      await flush();
    });

    await captainSays('hello');

    const posts = chatPosts();
    expect(posts.map((post) => post.body.message)).toEqual(['hello']);
    const history = posts[0].body.history as Array<Record<string, string>>;
    expect(history.map((row) => row.role)).toEqual(['user', 'agent']);
    expect(JSON.stringify(history)).not.toContain(PERSONALITY);
  });

  // H3: AD-809's /personality answer in the warm thread `dm`, then the Captain's next message
  it('H3 the next send after a /personality answer does not post that answer as the agent\'s turn', async () => {
    chatAnswer = { status: 200, body: { system: true, response: PERSONALITY, thread_id: 'dm', applied: 'formal' } };
    await mountWarm();

    sendTyped('/personality formal');
    await act(async () => { await flush(); });
    expect(conversation()).toEqual([
      { role: 'user', text: '/personality formal' },
      { role: 'system', text: PERSONALITY },
    ]);
    expect(notice()).toBeNull();

    chatAnswer = { status: 200, body: { response: 'Answer.' } };
    sendTyped('next');
    await act(async () => { await flush(); });

    const posts = chatPosts();
    expect(posts.map((post) => post.body.message)).toEqual(['/personality formal', 'next']);
    expect(posts[1].body.history).toEqual([{ role: 'user', text: '/personality formal' }]);
  });
});
```

**T1-E4**
SEARCH:
```tsx
    voiceEnabled: false,
    chatDrafts: {},
  });
}
```
REPLACE:
```tsx
    voiceEnabled: false,
    chatDrafts: {},
    composerDrafts: new Map(), // BF-1111: the composer's draft, which an open-mic transcript writes (H2)
  });
}
```
(T1's `resetStore`, run by `beforeEach` and `afterEach`; the same reset as `ProfileChatTab.crewScope.f264.test.tsx:201`. The SEARCH occurs once: `voiceEnabled: false,` also appears in `seed`, which is not followed by `chatDrafts`.)

### 4.2 `ui/src/components/profile/__tests__/ProfileChatTab.bf718.test.tsx`

**T2-E1**
SEARCH:
```tsx
    const msgs = useStore.getState().agentConversations.get(AGENT_ID)?.messages ?? [];
    const last = msgs[msgs.length - 1];

    expect(last.role).toBe('system');
    expect(last.text).toContain('rbac');
```
REPLACE:
```tsx
    const msgs = useStore.getState().agentConversations.get(AGENT_ID)?.messages ?? [];

    // BF-1111 (#2034 F268): this case pinned the refusal as a per-agent buffer row, which a chat with an active thread
    // does not show (its transcript is the thread's). The refusal is shown above the composer, as a crew-scope one is.
    await waitFor(() => {
      expect(screen.getByTestId('bf1102-crew-scope-notice').textContent)
        .toBe('Policy refused this request (rbac). Nothing was sent.');
    });
    expect(msgs.some((m) => m.role === 'system')).toBe(false);
```

## 5. Enumeration (for the reviewer)

- **Writers of `system` rows into the per-agent buffer** (Absence 1): `ProfileChatTab.tsx:2388` (`/personality`, kept) and `:2398` (refusal, removed). After the change, `:2388` is the only one.
- **Readers of the buffer** (Absence 2):
  - Posted: `:2005` (sendText `history`, changed) and `:2597` (the 1:1 arm, changed).
  - Never posted: `:2513` (the meeting arm; `conversationController.ts:652` with `ProfileChatTab.tsx:2533-2536`).
  - Displayed: `:448` (a chat without a thread; `profileTranscript.ts:100-106`; `ChatMessageRow.tsx:49`).
  - Counted: `CompactApp.tsx:112`. The `minimized` flag: `canvas/agents.tsx:267`.
- **Tests on the two notes and the history** (Absence 3, 4):
  - `bf718:440-460` (rewritten, T2-E1).
  - `ad1062:149` and `src/__tests__/ProfileChatTab.personality.test.tsx` emulate the send and never mount the component.
  - `bf1088:386`, `crewScope.f264.test.tsx:150-155` and `conversationController.test.ts:963` (its own provider).
- **Readers as text** (Absence 5): `ProfileChatTab.tsx?raw` in 7 files, and the glob `singleEntry.guard.ad1308.test.ts:9-12`. None asserts a line §3 changes; the guard's predicates match `open*` names only.
- **Mocks:** T1 and T2 mock audio, camera, `MeetingView` and `WorkspaceFilesRail` only. Fourteen other files mock `ProfileChatTab` (Absence 11). Two of them call through to the real component in one case each, and neither case sends a chat turn: `CompactApp.sidebar-integration.test.tsx:36-43` (`chatMode.real`, set at `:100`) and `CompactApp.shell.ad1308s3b.test.tsx:45-56` (`hoisted.realChat`, set at `:284`; the case asserts no POST at `:304`). So no behaviour §3 changes is reached there. The other twelve render a stub.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in its file at stage `final`.
- The baseline passes first, and the file is restored after every row.
- Each row runs only its killer's file.
- Record the base tree and the file's sha256: this is the campaign of record.

**Files:** `pct` = `ProfileChatTab.tsx`. `T1` and `T2` as in §4.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| R1 | pct | `  return (messages ?? []).filter((message) => message.role !== 'system').slice(-20);` | `  return (messages ?? []).slice(-20);` | H1 (T1) |
| R2 | pct | `  return (messages ?? []).filter((message) => message.role !== 'system').slice(-20);` | `  return (messages ?? []).slice(-20).filter((message) => message.role !== 'system');` | H1 (T1) |
| R3 | pct | `    const history = historyTurns(conv?.messages) // BF-1111 (#2034 F268): the turns only` | `    const history = (conv?.messages \|\| []).slice(-20)` | H1 (T1) |
| R4 | pct | `        return historyTurns(conv?.messages).map((m) => ({ // BF-1111 (#2034 F268): the turns only` | `        return (conv?.messages ?? []).slice(-20).map((m) => ({` | H2 (T1) |
| R5 | pct | `      const sendRefusal = crewScopeRefusal(res.status, data) ?? (policyDenial ? denialNotice(policyDenial) : null);` | `      const sendRefusal = crewScopeRefusal(res.status, data);` | P1 (T1) |

- Totals: 5 rows, all in `pct`.
- R1 and R2 mutate the same line from stage `final`, so they do not interact.
- In R3, `\|\|` stands for `||`.
- **No row for the removed BF-812 branch:** it is gone, and R5's mutant shows what a policy refusal does without the new operand (it falls to `'(no response)'`, which P1 and P2 catch).
- **No row for comments or for the attempt fence:** the fence at `:2315` is unchanged, and T1's V-F1 and V-F2 kill its deletion.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB; never `ConsultedEvidence.test.tsx` or `IntentSurface.bf812.test.tsx`)

**Run M1 (2 files):** `src/components/profile/__tests__/ProfileChatTab.crewScope.f9.test.tsx`, `src/components/profile/__tests__/ProfileChatTab.bf718.test.tsx`.

**Run A (6 files):**
- `src/components/profile/__tests__/ProfileChatTab.crewScope.f9.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.bf718.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.crewScope.f264.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.threadTranscript.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx`

**Run B (8 files):**
- `src/components/profile/__tests__/ProfileChatTab.voicewave.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.a2ui.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.ad1062.test.tsx`
- `src/components/profile/__tests__/ProfileChatTab.ad1075.test.tsx`
- `src/audio/__tests__/voice.balancedEnd.test.tsx`
- `src/__tests__/ProfileChatTab.bf290.test.tsx`
- `src/__tests__/ProfileChatTab.conversationWiring.test.tsx`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's, then §3's | From the saved prompt, on the base: apply T1-E1 to T1-E4 and T2-E1 (stage `tests`), then PC-E1 to PC-E7 (stage `final`). Each SEARCH must match exactly once on the working-tree (CRLF) form, and each §6 `old` once in stage `final`. Type-check the emitted files in a scratch tree (`tsc_oracle.ps1`) before M1. | the base tree; the sha256 of each stage's emitted files |
| M1 | Builder | T1-E1 to T1-E4, T2-E1 | Apply them on the base; run Run M1. §4's table must hold: P1, P2, H1, H2, H3 and the T2 case red at the named assertions, every other case of both files green. Any departure is a hard stop. | each case's result and first failing assertion; both files' sha256 against stage `tests` |
| M2 | Builder | PC-E1 to PC-E7 | Runs A and B: all green | each run's counts and warning lines; `ProfileChatTab.tsx`'s sha256 against stage `final` |
| Campaign | orchestrator | none | §6 (the runner's dry run first) | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - No `git stash`; stage by path.
  - A red case that fails at its premise, rather than at the assertion §4 names, is a harness finding for the Architect: stop and report it.
- **Reruns:** if the production file's sha256 changes after the campaign, rerun every row. If T1 changes, rerun R1 to R5. If a review round changes a block, emit the oracle again before the Builder applies it.

## 8. What does not change

- **The routes and the vessel.** The 403 body, the `/personality` handler and its thread rows (and its failure branch, which appends no reply: FU6), and the agent's prompt.
- **The `/personality` answer's display** (the thread's row on success; nothing in a chat with an active thread on failure, as on the base) and its buffer row (`:2388`).
- **The notice slot:** its test id, its place, its style, its key on the agent, the fence `:2315`, and its clearing (`:1995`, `:2607`).
- **The crew-scope refusal texts and handling** (`crewScopeFetch.ts:58-70`).
- **The meeting arm's `historyProvider`** (`:2512-2519`), and the group send's refusal text (BF-1108).
- **The 1:1 open mic's handling of a policy refusal or a `/personality` answer** (§9, FU1 and FU2).
- **Every posted history whose buffer holds no `system` row** (§2.2).
- **IntentSurface** (BF-812, BF-813).

## 9. Follow-ups

**Settled here:** #2034 F268's UI part (the refusal is shown; no `system` row is posted as history; the `/personality` answer already shows on the handler's success path) and F271 (`threadRows` has two call sites: V-S2 and P1). F268's residual, the `/personality` failure reply, is FU6.

**Considered, deferred** (the orchestrator files each on #2034 after the merge, after a duplicate search; FU1, FU2, FU5 and F269 belong to one later controller wave, with F270; FU3 and FU6 are addressed to the main lane):
- **FU1: the 1:1 open mic drops a policy refusal without a word.** `conversationController.ts:669-680` reads a 401 or 403 body only for `crewScopeRefusal`, so an `intent_denied` 403 returns to listening with no notice.
- **FU2: the 1:1 open mic treats a `/personality` answer as the agent's reply.** `conversationController.ts:684` reads `json.response` with no `system` check, then `onAgentReply` (`ProfileChatTab.tsx:2620-2625`) writes an `agent` row and the reply may be spoken.
- **FU3: a policy-refused Captain message stays a `user` row of the buffer** (`ProfileChatTab.tsx:2282`), so the next send's `history` carries it to the agent. Whether a refused text may reach the agent by that path is for the main lane to examine. If the vessel's policy hooks do not see `history`, closing it is a Captain decision then.
- **FU4: the meeting arm's `historyProvider` is computed and discarded** (§5). It is a size finding.
- **FU5: the 1:1 open mic's history rows carry `content`** (`ProfileChatTab.tsx:2600-2602`, `conversationController.ts:106`), **while the agent's prompt reads `text`** (`cognitive_agent.py:11359`). The UI posts up to 20 rows, and the vessel keeps the last 10 (`agents.py:3657`). By reading, on this dispatch path each row it keeps reaches the prompt with empty text.
- **FU6 (main lane, a vessel change): a failed `/personality` command's reply is not appended to the thread** (`agents.py:3116-3132`; the inline `/personality` of `chat.py:566-585` has the same shape), so a chat with an active thread shows nothing (§1.3). `/mode` appends its failure reply (`mode_command.py:134-142`). Once the vessel appends it, the thread's push and load show it, with no HXI change. F268's box is ticked when FU6 is filed (§11 step 6).
- **F269 (post on #2034 as reading results; not re-filed).**
  - The open-mic post carries no `thread_id` (`conversationController.ts:667`), so the vessel answers in the agent's default thread (`agents.py:3066-3068`).
  - A view of that thread gets the reply by the vessel's push, which needs the Captain's optional live check.
  - A view of another thread of the agent gets neither the turn nor the reply.
- **A reason token wider than the notice slot is not wrapped** (§2.5).

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1111 (#2034 F268, F271), UI only. In `ProfileChatTab.tsx`, a policy refusal of a turn that `sendText` posts is shown in BF-1102's notice above the composer (`crewScopeNotice`, test id `bf1102-crew-scope-notice`), with or without an active thread, and is no longer written to the per-agent buffer. The send's `history` and the 1:1 open-mic arm's `historyProvider` are built by `historyTurns`, which leaves out `system` rows and keeps the last 20 of the rest. Contract: `prompts/bf-1111-policy-refusal-notice-and-history-without-system-rows.md`, section 2.
>
> **Verify these properties:**
> 1. A body for which `policyDenialOf` is non-null sets the notice to `denialNotice(...)` through the existing fence (`:2315`) and returns: no buffer row, no thread row, no speech, no `'(no response)'` (P1, P2, the T2 case).
> 2. A crew-scope refusal is handled exactly as before (T1 V-S1 to V-F2).
> 3. `historyTurns` drops exactly the `system` rows, then takes the last 20 (H1). Both posting sites use it (H1, H2, H3). With no `system` row, both histories are as before.
> 4. The `/personality` path is unchanged (H3's premise); its failure reply, which the vessel does not append to the thread, stays out of scope (contract §1.3, FU6).
> 5. The meeting arm's provider, the group send and every other path are unchanged (section 8).
> 6. Each new case asserts its premise first, and its title starts with its case id. `mountWarm` and `threadRows` each have two call sites.
> 7. The comments added in section 3 state only what the code does.
>
> **Consumers:** section 5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`)

**Batch order.** BF-1110 and BF-1111 share one gate, one ledger run and one documents commit. This order supersedes BF-1110 §11's standalone steps 7 and 8 for this batch; BF-1110's frozen text is not edited.
1. BF-1110 §11 steps 1 to 5, then this section's steps 1 to 5 (BF-1111's `PROGRESS.md` and `DECISIONS.md` entries go above BF-1110's).
2. This section's step 7, once for the batch.
3. This section's step 8, once for the batch.
4. After the merge: BF-1110 §11 step 6, then this section's step 6.

The numbers below are this section's steps. They are carried out in the batch order, not in numeric order.

**Before step 3:** `grep -c -F "### BF-1111 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's results, the run counts, the campaign of record, §12's browser run and any departures.
2. **`PROGRESS.md`:** a new top entry, above BF-1110's, dated with the host's local date. The heading's first 120 characters must not contain the word `open`. The heading: `**BF-1111 (<date>), #2034 F268 and F271 -- a policy refusal of a profile-chat send is shown above the composer, and no system row of the per-agent buffer is posted back as history.**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; the Captain rebuilds `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - **The Captain sees** (§12);
   - "F269 reading results posted; FU1 to FU6 filed (FU3 and FU6 for the main lane)";
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above BF-1110's entry, in ASCII:

   ### BF-1111 -- a policy refusal in the profile chat is a notice, and HXI notes are not posted as turns (`<date>`, #2034 F268)
   - **The rule.** A policy refusal (`intent_denied`) of a turn sendText posts is shown in the notice above the composer that BF-1102 made for crew-scope refusals, with or without an active thread; it is not a per-agent buffer row. The history a profile-chat turn posts (sendText, the 1:1 open-mic arm) leaves out `system` rows and keeps the last 20 of the rest.
   - **Why.** #2034 F268: in a chat with an active thread the transcript is the thread's, so a buffer-only refusal was not shown; and every non-user buffer row was posted as role agent; the vessel keeps the last 10 posted rows and prints each in the agent's prompt with its posted role, so a system row among them was printed as an agent turn.
   - **Not covered.** The 1:1 open mic's policy refusal, its /personality answer and its history text key (FU1, FU2, FU5); a refused Captain message in the next history (FU3); a failed /personality command's reply, which the vessel does not append to the thread, so a chat with an active thread shows nothing (FU6, main lane).
   - **Rejected.** A local thread row (dropped on the next load); a second notice slot; system rows sent as role system; a notice for /personality (on success the thread already shows the vessel's row, and only the reply's text, not a structured field, marks a failure).
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`:** no row (UI plumbing; no listed project was examined).
6. **#2034, after the merge (the orchestrator owns GitHub; #2034 stays open).**
   - Post: `F268 done by BF-1111 in pull request #<n> (merge commit <sha>, <date>): a policy refusal of a typed or call-spoken profile-chat send is shown above the composer with or without an active thread, and the posted history leaves out system rows. The /personality half of F268 holds only on the handler's failure path. On success the vessel appends the command and its reply to the thread (routers/agents.py, AD-809), and the thread shows it. When the handler or an append raises, the route returns "Personality command failed; please try again." with system: true and appends no reply, so a chat with an active thread shows nothing. That residual is a vessel change, filed for the main lane as <FU6's item id>. F271 settled: threadRows has two call sites. Contract: prompts/bf-1111-policy-refusal-notice-and-history-without-system-rows.md.`
   - Post §9's F269 reading results under F269.
   - File FU1 to FU6 as new items, numbered after #2034's highest item id, after a duplicate search; FU3 and FU6 are addressed to the main lane. File FU6 before the F268 post, which names its id; then tick F268's box.
7. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`, once for the batch, in place of BF-1110's step 7.
8. **One documents commit for the batch,** in place of BF-1110's step 8, staged by path: both prompts' Build notes, both `PROGRESS.md` and `DECISIONS.md` entries, and the ledger pair. Verify that `gen_ad_ledger.py --check` exits 0, and that `grep -c -F "### BF-1110 -- " DECISIONS.md` and `grep -c -F "### BF-1111 -- " DECISIONS.md` each print 1.

## 12. PR text rules and the live check

**One pull request for BF-1110 and BF-1111.** Title: `HXI: the avatar-telemetry reads and sockets carry the crew-scope token, and a policy refusal in a profile chat is shown above the composer`. It has no `AD-` or `BF-`, and none of close, fix or resolve.

**Body (this change's part):**
- UI only. The Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- Decided by the Architect: the policy refusal uses BF-1102's notice in every chat, and HXI notes are not posted as turns (section 2).
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check below.
- Follow-ups: section 9.
- The body ends with `Refs #2034`, with no closing word. It closes no issue.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers.

**Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing. Run the same pattern over the title and the body.

**What a person can observe** (line numbers are the merged tree's):
- A policy refusal of a typed message, in any 1:1 chat: the amber line `Policy refused this request (<reason>). Nothing was sent.` above the composer, until the next message. Before this change, a chat with an active thread showed nothing, and a chat without one showed the same text as a transcript row.
- `/personality list` in a 1:1 chat: the vessel's answer in the transcript, as before.
- The next message's request payload `history` no longer carries that answer as an `agent` row.

**The live check (the Captain's actions, after the merge; optional).**

Prerequisites:
1. In `D:\ProbOS`, pull `main`, run `cd ui; npm run build`, then hard-refresh the HXI (Ctrl+Shift+R). No vessel restart.
2. Chrome or Edge, with developer tools (F12) open on the Network tab, filtered by `chat`.
3. A 1:1 chat with a crew member that already has messages (a chat with an active thread).

Steps:
1. Type `/personality list` and send it. Expected: the transcript shows `Available personalities: …` as a centred note; no amber line. `/personality list` changes no setting (`personality_command.py:41-51`).
2. Type `hello` and send it. In the Network tab, open the `POST /api/agent/<id>/chat` row, then its Payload. Expected: `history` has no entry whose text begins `Available personalities:`. Before this change it had one, with `"role": "agent"`.
3. Paste what each step showed on #2034, labelled by step.

| Result | Decision |
|---|---|
| Steps 1 and 2 as expected | a typed send's posted history leaves out the `/personality` answer (§2.2, `sendText` only). This check does not reach the policy-refusal notice or the open-mic history: the notice rests on P1, P2, the T2 case and the routed runs W and C, the open-mic history on H2. Acceptance is section 13 |
| Step 2: an entry with `Available personalities:` in `history` | defect |
| Step 1: an amber line | defect |
| Step 1: no note in the transcript | read the response in the Network tab. If its `response` is `Personality command failed; please try again.`, it is FU6 (the vessel appends no failure reply); otherwise the vessel's push or the thread load did not land. Neither is this change: paste it on #2034 with that response |
| Anything else | not classified here: paste it on #2034, and the orchestrator triages it |

**What the Captain cannot see:** a policy refusal, unless the vessel's policy refuses one of his messages. The cases P1, P2 and the run below cover it.

**Without the Captain:** the orchestrator runs Playwright against the worktree on the vite dev server (`npx vite --host 127.0.0.1 --port <a free port>`, where `window.__store` exists).
- Viewports 1280×800 and 390×844, each in a new browser context without `hasTouch`. A pad needs a coarse pointer and the mobile breakpoint (`usePadDevice.ts:43-44`), so the desktop entry is kept.
- Routes:
  - the base of BF-1102's section 12 (`page.route('**/api/**')` answers each request, and the event and avatar sockets are answered by `routeWebSocket`);
  - `GET **/api/threads/*/messages*`: `{thread_id: <id>, messages: [<the sentinel>]}`, where `<id>` is the thread id of the request's path, URL-decoded, and the sentinel is `{id: 'bf1111-load', thread_id: <id>, author_id: 'system', role: 'system', body: 'BF-1111 transcript loaded.', created_at: 1767225600, metadata: {}}`. Exactly these keys, on the envelope and on the message: `repairThreadMessages` (`threadApi.ts:816-820`) refuses any other envelope key set, another id or more than 200 messages, and `isThreadMessageDTO` (`:786-798`) refuses any other message key set, an empty or over-128-character `id` or `author_id`, a `thread_id` other than the requested one, a `role` whose `String(value.role)` is none of `captain`, `agent` or `system` (`:794`), a `body` that is not a string, a `created_at` that is not a finite number at least 0, and a `metadata` that is not a record. `listMessages` (`:843-852`) reads `messages`;
  - `POST **/api/agent/ezri/chat`: one stub per run, below. Record every request body.

Runs (after `page.goto('/')`, waiting for `window.__store` and dismissing "Welcome to ProbOS"; seed `ezri` into `agents` as BF-1102's recorded runs do):
- **W (warm):** seed `chatThreads` with a default 1:1 thread `t-ezri` (participants the Captain and `ezri`, `metadata.is_default: true`) and `threadIdByAgent` `ezri → t-ezri`. Call `openAgentProfile('ezri')`. The chat answers 403 `{error: 'intent_denied', intent: 'x', reason: 'rbac'}`. Type `hello` and press Enter.
  - Before typing (W and P): wait, up to 10 s, until `window.__store.getState().threadMessages.get('t-ezri')` holds a message whose `id` is `bf1111-load`; then assert that `window.__store.getState().liveDrops` holds no record whose `gate` is `stale_transcript` and whose `threadId` is `t-ezri`, whatever its `detail` (the record: `useStore.ts:3303`). The sentinel reaches the store only through an applied load (Absence 15): the view awaits `repairThreadMessages`, records a `stale_transcript` drop and returns when the fetch fails (`fetch_failed`) or when it discards a successful response (`superseded_request`, `owner_agent_changed`, `owner_thread_changed`, `generation_changed`, `trigger_message_absent`), and only then calls `setThreadMessages` (`ProfileChatTab.tsx:1058-1097`). A timeout or such a record fails the run.
  - Assert: `getByTestId('bf1102-crew-scope-notice')` has the text `Policy refused this request (rbac). Nothing was sent.`
  - Assert: its box lies inside the viewport's width, its `scrollWidth <= clientWidth`, and its bottom is at or above the top of the composer, `getByPlaceholder('Message...')` (an `<input>`; the component has no `<textarea>`: Absence 14).
  - Record its height, its computed `line-height` and its vertical padding (`6px` each side, `:3070`), and its line count as the number of distinct `top` values among the `getClientRects()` of a `Range` over its text node. Its height includes the padding, so height divided by line height is not a line count.
- **C (cold):** as W without the thread seeding. W's notice assertions, plus `getByText(<that text>)` matches exactly one element. C has no load step: with no thread mapped, the view's `activeThreadId` (`ProfileChatTab.tsx:449-451`, from `resolveProfileThreadId`, `profileThreadResolution.ts:12-18`) is `undefined`, so it starts no transcript load (`:1031-1032` tests it for falsiness) and shows the per-agent buffer (`profileTranscript.ts:105`); there is no applied load to wait for.
- **P (history):** as W. The first chat answer is 200 `{system: true, response: 'Available personalities: a, b.', thread_id: 't-ezri'}`, every later one 200 `{response: 'stub reply'}`. Send `/personality list`, then `next`. Assert: the second request's `history` has no entry whose `text` is `Available personalities: a, b.`

A routed stub cannot show whether the vessel's policy hooks answer a real message with this 403, the vessel's push of the `/personality` row, or what the agent's prompt receives.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists, for this change: `ProfileChatTab.tsx`, the two test files and this prompt; for the batch also BF-1110's files, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
3. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1111 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [AI SDK, `convertToModelMessages`](https://ai-sdk.dev/docs/reference/ai-sdk-ui/convert-to-model-messages): UI-only data parts are dropped by default when chat UI messages become model messages. **Absorbed:** an HXI note is not a turn, so it is left out of `history`.
- [TanStack AI, `uiMessageToModelMessages`](https://tanstack.com/ai/latest/docs/reference/functions/uiMessageToModelMessages.md): the same separation of UI messages from model messages. **Absorbed** in the same way.
- Internal: BF-813 (IntentSurface keeps a server-composed notice as `role: 'system'`; **considered, rejected** here, §2), BF-812, BF-1102 (the notice and its fence), AD-809, AD-430b.
- `docs/research/reference-projects.md`: not examined (UI plumbing; date used 2026-12-22).
- Blind spots settled:
  - the `/personality` premise: the vessel appends the answer on the handler's success path only, and its failure reply is not appended (§1.3, FU6; found in review round 1);
  - the meeting arm's provider is never posted;
  - the order of filter and slice (H1, R2);
  - a cold refusal moves from a row to the notice (P2);
  - the open-mic history text key (FU5);
  - a refused message riding in the next history (FU3).

## 15. Verified Against Codebase (2026-12-22 at `4066936b35809c9e74b246dabe9007cbfe4209bc`, read in `D:\ProbOS-worktrees\speech-hxi-f114`)

```
git ls-tree 4066936b ui/src/components/profile/{ProfileChatTab.tsx,__tests__/ProfileChatTab.bf718.test.tsx,__tests__/ProfileChatTab.crewScope.f9.test.tsx}
  c6774cebd  c3de80b7e  71396cb73
git log origin/main..4066936b -- <the two test files>    (no output)
ProfileChatTab.tsx: 11 import denialNotice, policyDenialOf; 65 AgentProfileMessage; 441-447 before the component;
  448 conversation; 449-451 activeThreadId; 477-481 notice state, attempt ref; 1693-1711 live refresh; 1995-1996 clear,
  attempt; 2004-2014 history (2009 role mapping); 2282-2290 the Captain's rows; 2309 POST; 2311-2317 crew-scope branch;
  2319-2382 thread handling (2337, 2376 setThreadForAgent); 2386-2390 /personality; 2391-2401 BF-812 branch;
  2402-2415 reply, thread mirror; 2512-2519 meeting provider; 2533-2536 submitTranscript(text); 2596-2603 1:1 provider;
  2604-2614 onTranscript, onRefused; 2620-2625 onAgentReply; 3068-3073 the notice
profileTranscript.ts 27 id, 30 role mapping; 96-106 selectTranscriptMessages; 174-181 loadThreadMessages (no production caller: Absence 15); ChatMessageRow.tsx 49 isSystem
useStore.ts 2344-2387 addAgentMessage (2352 receipt role agent); 2507-2537 setThreadMessages (2511-2513);
  2540-2545 appendThreadMessage; 3569-3626 chat_thread_message_appended
conversationController.ts 106 historyProvider type; 646 history; 650-652 submitTranscript(trimmed, history);
  667 post {message, history}; 669-681 non-OK; 684 replyText; 694 onAgentReply
chat/policyDenial.ts 30-38 policyDenialOf; 46-48 denialNotice; utils/crewScopeFetch.ts 58-60 texts; 64-70 crewScopeRefusal
f9 test: 93-95 texts; 191-207 seed; 209-215 flush, captainSays; 217-229 chatPosts, conversation; 231-234 threadRows;
  237-239 notice; 243-250 seedCold; 252-256 sendTyped; 258-274 openMic; 299-308 afterEach; 335 threadRows; 505-544 V-F2
bf718 test: 132-140 response (200); 202-243 seed (233 thread mapped); 245-258 mount; 283-287 sendTyped; 440-460 the case
main.tsx 32-52 entry; usePadDevice.ts 43-44 isPadDevice
api.py 224-240 403 {error, intent, reason}; agents.py 3066-3068 default thread; 3088-3132 /personality (3106-3115 system
  row; 3125-3128 thread_id); 3656-3657 session_history; api_models.py 183 history list[dict[str, str]]
threads/__init__.py 1381-1414, 1583; runtime.py 1483-1517, 1547-1549; cognitive_agent.py 11354-11360
personality_command.py 41-51 list; 53-57 clear
agents.py 3093-3115 try (3099, 3106 the two appends); 3116-3124 except: failure reply, nothing appended; 3125-3132 the one return;
  3657 req.history[-10:]
personality_command.py 41-51 list, 53-61 clear, 63-72 unknown name (applied None at 49, 59, 70); 74-81 set (applied arg at 80); the replies 44-48, 56-58, 66-69, 76-79; the failure text agents.py 3122, chat.py 572
mode_command.py 134-142 /mode's failure reply appended (_append_transcript at 142); chat.py 549-585 inline /personality, same shape
ProfileChatTab.tsx 453-460 composerDrafts read, setInput; 1031-1032 no active thread, no load; 1058-1097 repairThreadMessages, the drops (1065-1069 fetch_failed, 1071-1092 the stale reasons), 1093-1097 setThreadMessages; 2132 the group send's setThreadMessages; 3070 padding 6px 12px;
  3122, 3253 the only <input> elements, 3259 placeholder="Message..."; no <textarea> (Absence 14)
threadApi.ts 786-798 isThreadMessageDTO (exact keys; id and author_id 1-128 characters; the requested thread_id; role; body; created_at; metadata); 800-835 repairThreadMessages (816-820 exact keys and thread id, at most 200 messages); 843-852 listMessages
useStore.ts 705 liveDrops; 3302-3314 recordLiveDrop (3303 the record: gate, eventType, threadId, detail); 2540-2545 appendThreadMessage; 2546-2557 reconcileThreadMessage; 820, 1948, 1952-1957 composerDrafts
f9 test 171-189 resetStore (187 chatDrafts only); 290-295 the scrollIntoView shim; vitest.config.ts 9 setupFiles, no isolate key
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py   CEILING AD-1433, NEXT AD-1434 (unused: this is a BF)
git log --all --format=%s | grep -E "BF-11(0[6-9]|1[0-9])"   BF-1107 to BF-1110 only
gh issue list --state all --search "BF-1110 in:title" / "BF-1111" / "BF-1112"   [] each
git log --all --format= --name-only -- "prompts/bf-11*"   highest bf-1110; git branch --list -a "*bf-11*"   highest bf-1110
Grep "BF-11(0[6-9]|1[0-9])\b" PROGRESS.md, DECISIONS.md, roadmap.md   highest BF-1109
```

### Absence Verified (2026-12-22, `4066936b`)

The Grep tool (ripgrep) ran at `D:\ProbOS-worktrees\speech-hxi-f114`. In the table, `\|` stands for `|`.

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | Production writes `system` rows into the per-agent buffer only at `ProfileChatTab.tsx:2388` and `:2398` | Grep `addAgentMessage\(` in `ui/src`; Grep `agentConversations` in `ui/src`, glob `!**/__tests__/**` | production `addAgentMessage` calls: `ProfileChatTab.tsx:1467`, `:2146`, `:2163`, `:2195`, `:2274`, `:2282`, `:2388`, `:2397`, `:2403`, `:2457`, `:2625`; only `:2388` and `:2397-2398` pass `'system'`. Setters: `useStore.ts:2342`, `:2386`, `:2393` | yes |
| 2 | The buffer's readers are those of §5 | the second Grep of row 1 | `CompactApp.tsx:112`; `canvas/agents.tsx:196`, `:267`; `ProfileChatTab.tsx:448`, `:2005`, `:2513`, `:2597`; `profileTranscript.ts:98` (a comment); `useStore.ts` type, initial value and setters | yes |
| 3 | On the base, the only test that mounts the real ProfileChatTab and reaches either note is bf718's; every other match is a helper, another surface, or a test that emulates the send | Grep `Policy refused\|intent_denied\|system: true\|Personality set\|denialNotice\|policyDenialOf` in `ui/src`, no glob, output count | 11 files, 40 lines: `components/IntentSurface.tsx` (3), `__tests__/IntentSurface.bf812.test.tsx` (1), `components/wardroom/WardRoomThreadDetail.tsx` (3) and its `bf812` test (3): other surfaces; `chat/policyDenial.ts` (6), `chat/__tests__/policyDenial.test.ts` (13), `utils/__tests__/crewScopeFetch.refusal.f9.test.ts` (1): helpers and their tests; `ProfileChatTab.tsx` (5): production; `ProfileChatTab.bf718.test.tsx` (1): mounted, rewritten (T2-E1); `ProfileChatTab.ad1062.test.tsx` (1, greeter mirror) and `src/__tests__/ProfileChatTab.personality.test.tsx` (3, its own `sendChatTurn`): emulate the send. Mounted call-throughs: Absence 11 | yes |
| 4 | Tests that read a posted history | Grep `body\.history\|history\)\.to\|historyProvider\|\.history as` in `ui/src`, no glob; Grep `history` in `ProfileChatTab.crewScope.f264.test.tsx` | `ProfileChatTab.bf1088.test.tsx:386`; `conversationController.test.ts:963` (its own provider); `IntentSurface.refusalNotAgentTurn.test.tsx:136`, `:139` (IntentSurface's post, not this file's); `useStore.test.ts:195`, `:203`, `:700`, `:717` (`chatHistory`, not a post); production `conversationController.ts:106`, `:646`, `ProfileChatTab.tsx:2512`, `:2596`. Second Grep: `f264:152` (each chat POST's `history`, serialised); the rest are its history read (`/chat/history`) and `window.history` | yes |
| 5 | No text reader asserts a line §3 changes | Grep `import\.meta\.glob\|\?raw` in `ui`, glob `!{node_modules,dist}/**`; Grep `'system'\|slice\(-20\)\|historyProvider\|role === 'user'\|crewScopeNotice\|bf1102\|denialNotice\|policyDenialOf\|data\?\.system\|fullHistory\|agentConversations\|selectTranscriptMessages\|personality` in the 8 reader files | `ProfileChatTab.tsx?raw` in voice.balancedEnd, a2ui, ad1062, ad1075, audioControl, threadTranscript, voicewave; glob `singleEntry.guard.ad1308.test.ts:9-12`. Second Grep: `ad1062:49` (its own mirror), audioControl's `agentConversations` reads (state, not source), threadTranscript's `selectTranscriptMessages` calls and `:101-102` (a DTO); no source assertion | yes |
| 6 | The meeting arm's history is not posted | Grep `historyProvider\|submitTranscript` in `conversationController.ts`; Read `ProfileChatTab.tsx:2529-2536` | `:646` history, `:650-652` passed to `submitTranscript`; the view's `submitTranscript` is `async (text: string)` and calls `send(text)` | yes |
| 7 | `threadRows` had one call site | Grep `threadRows` in the f9 test | `:231` (definition), `:335` | yes |
| 8 | Every `system: true` answer of the vessel names its thread | Grep `"system": True` in `src/probos` | `mode_command.py:147-148`, `agents.py:3127-3128`, `chat.py:580-581`, each with `thread_id` | yes |
| 9 | The agent's prompt prints posted history as `role: text` | Grep `session_history` in `src/probos` | `agents.py:3657` (the source), `cognitive_agent.py:11354-11360` (the renderer); `deferred_turns.py:342-344` copies it; `thread_fanout.py` builds its own; `chat.py:272`, `federation/bridge.py:2019` set `[]` | yes |
| 10 | The open mic's policy refusal is not shown (FU1) | Read `conversationController.ts:666-699` | a 401 or 403 calls `onRefused` only when `crewScopeRefusal` is non-null; otherwise `listening` | yes |
| 11 | Of the files that mock `ProfileChatTab`, two can render the real one, and neither sends a chat turn | Grep `vi\.mock\([^)]*ProfileChatTab\|vi\.doMock\([^)]*ProfileChatTab` in `ui/src`; Grep `chatMode\.real\s*=\|Message\.\.\.\|/chat` in `CompactApp.sidebar-integration.test.tsx`; Grep `realChat\s*=\|hoisted\.realChat\|sendTyped\|Message\.\.\.` and the two literals `/chat'` and `/chat` + backtick in `CompactApp.shell.ad1308s3b.test.tsx`; Read `MobileShell.conversation.ad1308s3b.test.tsx:32-43` | 14 files. Call-through: `CompactApp.sidebar-integration.test.tsx:36-43` (`chatMode.real`: false at `:50`, true at `:100`; no `Message...` and no `/chat` in the file) and `CompactApp.shell.ad1308s3b.test.tsx:45-56` (`hoisted.realChat`: false at `:203`, true at `:284` in case 6.9-3, which finds the composer at `:291` and asserts `net.posts()` is `[]` at `:304`). `MobileShell.conversation.ad1308s3b.test.tsx:32` imports no original (a stub). The other 11 return a stub | yes |
| 12 | Nothing but T1-E4 resets `composerDrafts` for T1 | Grep `composerDrafts` in `ui/src`, no glob; Grep `composerDrafts\|chatDrafts\|setState\|scrollIntoView` in `ui/src/test`; Grep `^import\|renderHelpers\|INITIAL_STATE` in the f9 test; Grep `isolate\|pool\|setupFiles` in `ui`, glob `{vite,vitest}.config.*` | production `useStore.ts:820`, `:1948`, `:1952-1957`, `ProfileChatTab.tsx:453`; the f9 test: none; nine other test files set or read it themselves; `ui/src/test`: only `renderHelpers.tsx:23`, `:27`, which the f9 test does not import (imports `:5-84`); config: `vitest.config.ts:9` `setupFiles` only | yes |
| 13 | No structured field of the route's `/personality` response tells a failure from a list, a clear or an unknown name: only its `response` text does; nothing appends the failure reply | Grep `applied` in `personality_command.py`; Read `personality_command.py:40-81`; Read `agents.py:3060-3139`; Grep `"system": True\|failed; please try again` in `src/probos`; Grep `system_reply\|failed; please try again` in `src/probos`; Read `chat.py:545-586`, `mode_command.py:100-151` | `applied: None` at `:49` (list), `:59` (clear), `:70` (unknown), `applied: arg` only at `:80`; `agents.py:3121-3124` sets `applied: None`, and the one return `:3125-3132` carries `response`, `thread_id`, `system`, `applied`, `dag`, `results` on every path, with `thread_id` the request's thread and `system`, `dag`, `results` constant; the failure text is set only at `agents.py:3122` and `chat.py:572` (`mode_command.py:46` is `/mode`'s own), and the handler's four replies (`personality_command.py:44-48`, `:56-58`, `:66-69`, `:76-79`) differ from it; both appends are inside the `try` (`:3099`, `:3106`); `chat.py:549-585` has the same shape; `/mode` appends on every path, failure included (`mode_command.py:134-142`) | yes |
| 14 | The composer is an `<input>` with the placeholder `Message...`, and `ProfileChatTab.tsx` has no `<textarea>` | Grep `<input\|<textarea\|placeholder="Message\.\.\."` in `ui/src/components/profile/ProfileChatTab.tsx` | `<input` at `:3122` and `:3253`; `placeholder="Message..."` at `:3259`, inside the `<input>` opened at `:3253`; no `<textarea>` | yes |
| 15 | Only the view's applied load writes into the store a message that `GET /api/threads/{id}/messages` served, so §12's sentinel appears only after `setThreadMessages` at `ProfileChatTab.tsx:1093` | Grep `setThreadMessages\(\|listMessages\(\|repairThreadMessages\(` in `ui/src`, glob `!**/__tests__/**`; Grep `loadThreadMessages` in `ui/src`; Grep `threadMessages[,:]\|threadMessages\b.*new Map\|appendThreadMessage\(` in `ui/src`, glob `!**/__tests__/**`; Grep `reconcileThreadMessage\(` in `ui/src`, glob `!**/__tests__/**`; Grep `bf1111-load` in `ui`, glob `!{node_modules,dist}/**`; Read `useStore.ts:2538-2557` | `repairThreadMessages(` is called only at `ProfileChatTab.tsx:1058` (defined `threadApi.ts:800`), and its messages are written only at `:1093`; `listMessages(` is called only at `profileTranscript.ts:179`, inside `loadThreadMessages` (`:174`), whose other matches are tests (`InlineCapabilityApproval.test.tsx`, `ProfileChatTab.threadTranscript.test.tsx`) and comments (`profileTranscript.ts:7`, `speechLedgerStore.ts:7`, `test/setup.ts:11`); the other writers take rows the HXI builds or a group POST returns: `setThreadMessages(` at `ProfileChatTab.tsx:2132` (the group send) and `useStore.ts:2555` (inside `reconcileThreadMessage`, called only by the group send at `ProfileChatTab.tsx:2086`, `:2150`, `:2167`, `:2190`, `:2194`), and `appendThreadMessage(` at `ProfileChatTab.tsx:1468`, `:2284`, `:2408` (it sets the map at `useStore.ts:2544`); `threadMessages` is otherwise typed (`useStore.ts:710`) and initialised (`:1843`); `bf1111-load`: no match | yes |

## Build notes

Written at M3 on 2026-12-22 from the tree at `52649d51d` (the HXI batch-2 branch `fix/bf-1110-avatar-telemetry-reads-and-sockets-send-crew-scope-token-20261222`, which holds this change and BF-1110), the Builder's report and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (5 new cases in T1: P1, P2, H1, H2 and H3, and one rewritten case in T2, all 6 red on the base; 5 mutation rows); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-22 (wave 11 of the HXI queue), written against the batch-1 tree `4066936b3`, which is also the tree of `origin/main` `1140c4b9f`. The build took four review rounds and one round-three brake: round 1 (the whole candidate) returned `NOT READY` with nine findings (two P2 and seven P3) and none in the production code; round 2 (the delta of the repair) returned `NOT READY` with five findings (three P3, two P4) in the contract's text; round 3 (the delta of round 2's repair) returned `NOT READY` with two P4 prose findings that round 2's repair had introduced; the round-three brake (a fresh read-only Architect call, design check `Design: holds`) decided **continue**, round 4 on the two lines; and round 4 returned `READY` with `Size findings: 0`.

### What was built

- `460dbe28c` BF-1111: the build prompt (a policy refusal of a profile-chat send is shown above the composer in every chat, and no system row of the per-agent buffer is posted back to the vessel as history)
- `5218c9c8a` BF-1111: the contract after review round 1 (the Architect's 37 pairs on the findings R1 to R9; one new test block, T1-E4)
- `64706e8b8` BF-1111: the contract after review round 2 (the Architect's 16 pairs on the findings R1 to R5)
- `65d868ab6` BF-1111: the contract after review round 3 and the round-three brake (the Architect's two pairs on the findings R1 and R2) (the candidate of round 4, `READY`)
- `5eec09de8` Merge origin/main (`1140c4b9f`: the HXI batch 1, BF-1104, BF-1106) into the HXI batch-2 branch (clean: no file changed on both sides; the blocks' emitted files have the same sha256 on this tree as on the batch-1 tree)
- `5de1b8782` BF-1111, M1: the tests (six red on the base)
- `52649d51d` BF-1111, M2: a policy refusal of a profile-chat send is shown above the composer and no system row is posted back as history (#2034 F268, F271)

The change's own files, `git diff --numstat 5eec09de8 52649d51d` limited to `ui/`:

```
14	18	ui/src/components/profile/ProfileChatTab.tsx
7	3	ui/src/components/profile/__tests__/ProfileChatTab.bf718.test.tsx
118	0	ui/src/components/profile/__tests__/ProfileChatTab.crewScope.f9.test.tsx
```

The production file is the contract's blocks PC-E1 to PC-E7: the helper `historyTurns` (PC-E1: the rows that are not `system`, then the last 20 of them), `sendText`'s posted `history` and the 1:1 open-mic arm's `historyProvider` built through it (PC-E3, PC-E6), `sendRefusal` taking a policy refusal as well as a crew-scope refusal, so it goes through the existing attempt fence into the notice above the composer (PC-E4), the removal of the BF-812 buffer branch (PC-E5) and two comments (PC-E2, PC-E7). T1 gains two constants, the helper `mountWarm` (two call sites: P1 and H3) and one `describe` block of five cases, and its `resetStore` also clears `composerDrafts` (T1-E1 to T1-E4); T2 rewrites one case (T2-E1).

| File | At the batch-1 tree (`4066936b3`) | At `52649d51d` (the oracle's stage) |
|---|---|---|
| `ProfileChatTab.tsx` | `D715D694B21253BAE9DB00580D86BFDEA62923B3CC6357DE27951CB76C48A658` (201,921 bytes) | `39AF911E7F99ED464FC4ADE4AA9A85D98E3172E48B3A28A67D2C81E046B40E72` (202,162 bytes) |
| `ProfileChatTab.crewScope.f9.test.tsx` (T1) | `69764D6D99DA446AA5B7DE503D9C264B6E8E0F6EE2C40407B03106DB72A98886` (22,537 bytes) | `08D0970B873B315AC27A260FDC66599A37DCD6328CC40CB7FA1219E2DB9DAB2A` (28,210 bytes) |
| `ProfileChatTab.bf718.test.tsx` (T2) | `1D73031511E1360C43FAACC76ED38712482E6600AFE2BE76F6F6007637F1006A` (36,453 bytes) | `D4AE1DF292D82EFF857293982D18DBB893352D72706C7E9F2DBAC8EDC619EDE6` (36,820 bytes) |

The three files equal the files the orchestrator's script emitted from the contract's blocks (`check_blocks_bf1110.py`: 12 blocks, 7 production and 5 test, each SEARCH once; working-tree line endings, CRLF). The emitted hashes changed only with round 1's repair, which added T1-E4 (T1: `F00596B1…` to `08D0970B…`), and are identical at rounds 1, 2 and 3 and on this tree (`oracle-bf1111-r1` to `-r3` and `-f115`).

### Red first (M1) and the focused set (M2)

The guarded runs (`vitest_guarded.ps1`, one worker, a 1,024 MB cap; each row is the run's summary line, read by the orchestrator from the saved logs in `%TEMP%\hxi-capped`):

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run M1 (T1 and T2; the Builder, `m1-bf1111-red`) | the production file at the base, M1's tests | 2 | 6 failed, 39 passed (45) |
| The same two files with T1-E4 (the orchestrator, `bf1111-base-r2b`, on the base) | the batch-1 tree, the oracle's tests | 2 | 6 failed, 39 passed (45) |
| Run A (6 files; the Builder, `m2-bf1111-runA`) | `52649d51d` | 6 | 197 passed |
| Run B (8 files; the Builder, `m2-bf1111-runB`) | `52649d51d` | 8 | 70 passed |

The 6 red cases fail after their premises pass, at the assertions the contract's section 4 table names (locations from Run M1's `.err.txt`: T1 573, 590, 619, 638 and 661, T2 455): P1 and P2 `expected undefined to be 'Policy refused this request (rbac). N…'` (no notice), H1 `expected [ …(20) ] to deeply equal [ …(20) ]` (the posted `history`), H2 `expected [ 'user', 'agent', 'agent' ] to deeply equal [ 'user', 'agent' ]`, H3 `expected [ { role: 'user', …(1) }, …(1) ] to deeply equal [ { role: 'user', …(1) } ]`, and the T2 case `Unable to find an element by: [data-testid="bf1102-crew-scope-notice"]`. The other 39 cases of the two files are green on the base.

**Warnings** (the runs' stderr, taken with `--reporter=verbose`, which prints console output; the default reporter hides it): Run A has one `not wrapped in act` line, in `ProfileChatTab.crewScope.f264.test.tsx`, and BF-1108's own runs of that file print the same one line (`m2-bf1108-runA`, `m1r-bf1108-runA`). Run B has 9 such lines (`ProfileChatTab.bf290.test.tsx` 5, `ProfileChatTab.conversationWiring.test.tsx` 4) and two `Multiple instances of Three.js` lines. The orchestrator ran the same 8 files with the same reporter on the batch's base (`origin/main` `1140c4b9f`, label `bf1111-baseRunBv`) and again on this tree (`bf1111-candRunBv`): both print the identical 5,203 bytes of stderr, the same 9 and 2 lines, so Run B's warnings are not caused by this change.

### Campaign of record

The orchestrator's runner `run_rows_bf1111.py` (not in the repository; a row counts as killed only when EVERY case id its cell names fails), one guarded run (one worker) of T1 per row, the file restored and hashed after each run, on the candidate's tree `52649d51d` (labels `b1111-`, runs started 22:08:51 to 22:10:00Z on 2026-12-22; each run 5.0 to 7.2 s at a peak of 425 to 437 MB, the BASE run 9.3 s at 388 MB):

| Row | File mutated | Killer run | Failed cases |
|---|---|---|---|
| BASE (T1 and T2, unedited code) | none | both files | 0 of 45 |
| R1 (`historyTurns` without its filter) | `ProfileChatTab.tsx` | T1 | 3 of 15: H1, H2, H3 |
| R2 (`historyTurns` slices before it filters) | `ProfileChatTab.tsx` | T1 | 1 of 15: H1 |
| R3 (`sendText`'s history without the helper) | `ProfileChatTab.tsx` | T1 | 2 of 15: H1, H3 |
| R4 (the open-mic provider without the helper) | `ProfileChatTab.tsx` | T1 | 1 of 15: H2 |
| R5 (`sendRefusal` without the policy operand) | `ProfileChatTab.tsx` | T1 | 2 of 15: P1, P2 |

0 restore failures in the 6 runs; every run ended as expected and every named killer is among the failed cases of its row.

### Type check, the whole UI suite and a real-browser check

- `npx tsc -b` through `tsc_guarded.ps1`: on the batch head `52649d51d` (milestone `bf1111-m2-52649d51d`) **exit 0** in 21.2 s (peak 1,376 MB). The oracle's emitted files were type-checked over the batch-1 tree before M1 (`tsc_oracle.ps1`: the contract's first emit, 24.9 s, and the emit after round 2's repair, 22.3 s, **exit 0** each; the emitted hashes are identical from round 1's repair on, so the second covers every later round).
- The whole UI suite through `run_suite_bf1089.ps1` (one worker, two shards) on the batch head `52649d51d`: `npx vitest run --maxWorkers=1 --cache=false --shard=1/2` and `--shard=2/2` (labels `bf1111-b2-c52649d51-s1` and `-s2`, 22:10:31 to 22:29:40Z). The runner refuses to start while a gate process runs, and none did; the other lane posted nothing on #2173 from 20:37Z to 22:36Z. Shard 1: `Test Files 287 passed (287)`, `Tests 3547 passed (3547)`, 619.89 s, peak tree 1,375 MB, runner exit 0. Shard 2: `Test Files 286 passed (286)`, `Tests 3299 passed | 1 skipped (3300)`, 521.28 s, peak tree 1,488 MB, runner exit 0. Together 573 files, 6,846 tests passed and 1 skipped (`agentVRM.test.tsx:165`, a `test.skip` this batch does not touch). The runner's check that the live archive file (`archive.db`, 61,440 bytes, modified 2026-12-19 09:41:45Z) is unchanged read `LIVE UNCHANGED: True` after each shard.
- A real-browser check by the orchestrator (record `live-bf1111-chromium.md`, outside the repository): Chromium through Playwright against two vite dev servers, one at a time, the candidate (`52649d51d`) against the base (`origin/main` `1140c4b9f`); every request answered inside the browser, the contract's section 12 recipe at 1280 x 800 and 390 x 844. W (a warm thread, a 403 `intent_denied`): the candidate shows the notice above the composer with the exact text, one element and one line (box 390 x 25 at 1280, 360 x 25 at 390, inside the viewport, no overflow, above the composer); the base shows none and keeps the text as a `system` row of the buffer, which the thread's transcript does not display. C (no thread mapped): the candidate shows the notice once; the base shows the same text as a transcript row. P (`/personality list`, then `next`): the base posts the answer back as `{role: 'agent'}` in the second request's `history`; the candidate's history holds the user row only. The premise of W and P (the sentinel of the transcript stub in the store, no `stale_transcript` drop) held in every run, and no page error occurred.

### Review

Each round a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builder), by reading.

- **Round 1** (the whole candidate, 20.5 minutes): `NOT READY`, `Size findings: 0`, nine findings; the production code the blocks give held (properties 2, 3 and 5). R1 (P2): the recipe compared the notice with a "composer textarea"; the composer is an `<input placeholder="Message...">`. R2 (P2): the contract dismissed the whole `/personality` half of F268, while the handler's failure reply is returned but not appended to the thread, so a chat with an active thread shows nothing then (the Architect's repair: qualify the premise to the handler's success path and record the failure path as FU6, a vessel change for the main lane, with F268's tick waiting for FU6's filing). R3 (P3): the recipe's transcript stub `{messages: []}` is refused by `repairThreadMessages`. R4 (P3): T1's `resetStore` did not clear `composerDrafts`, which H2's open-mic text writes (block T1-E4). R5 (P3): the consumer census used a filename glob and a blanket mock exclusion. R6 (P3): FU5 overstated how many posted rows reach the prompt (the vessel keeps the last 10). R7 (P3): `height / line height` included the notice's padding. R8 (P3): the tracking order conflicted with one ledger run and one documents commit for the batch. R9 (P3): the Captain's success classification claimed more than his check shows. The Architect repaired it with 37 pairs (7.8 minutes).
- **Round 2** (the delta, 18.1 minutes): `NOT READY`, `Size findings: 0`, five findings in the contract's text: R1 (P3) the recipe's load assertion did not prove the transcript load was applied (the repair: a sentinel message the run waits for in the store, then the absence of a `stale_transcript` drop); R2 (P3) "no field tells a failure" overclaimed (the handler's reply text alone differs); R3 (P3) "as its own turns" labelled all ten posted rows; R4 (P4) "T1-E4 changes no case's setup" was false; R5 (P4) the `<input>` claim had no recorded command (Absence row 14). The Architect repaired it with 16 pairs (5.7 minutes).
- **Round 3** (the delta, 10.5 minutes): `NOT READY`, `Size findings: 0`, two P4 findings, both regressions of round 2's repair: the cold run's `activeThreadId` "is null" (the resolver returns `undefined`) and the sentinel validator's role test (it coerces with `String()`). **The round-three brake** (a fresh read-only Architect call, 0.9 minutes): `Design: holds` (every finding since round 1 was in the contract's prose or recipe; the blocks were unchanged apart from T1-E4); decision **continue**, round 4 on the two lines (rescope is never for a regression of a repair, and an unreviewed added claim is how both got in); recorded on #2034.
- **Round 4** (the two-line delta, 6.2 minutes): `READY`, `Size findings: 0`; both findings resolved; the old texts appear nowhere else. Totals: review 55.3 minutes over four rounds, Architect 32.0 (17.6 for the draft, 7.8, 5.7 and 0.9).

### Departures

None in the production code: its file at `52649d51d` equals the oracle's stage final. The Builder's edit tool reported PC-E6's SEARCH as ambiguous (its matcher ignores leading indentation; the block occurs once byte for byte, at the 1:1 open-mic arm's provider, which differs from the meeting arm's by two spaces); the Builder applied it with one unchanged anchor line in both old and new text, and the stage-final hash matches. The contract's text changed after the draft: 37 pairs after round 1, 16 after round 2 and 2 after round 3 (704 lines at the draft, 745 after round 1's repair, 747 after round 2's and after round 3's); the only block change was T1-E4 (round 1).

### Findings recorded

- **To be filed on #2034 after the merge, after a duplicate search** (section 9): FU6 first (a vessel change for the main lane: a failed `/personality` command's reply is not appended to the thread), then the F268 post that names it and F268's tick; FU1 (the 1:1 open mic drops a policy refusal without a word), FU2 (the open mic treats a `/personality` answer as the agent's reply), FU3 (a policy-refused Captain message stays a `user` row and rides in the next send's `history`: for the main lane), FU4 (the meeting arm's `historyProvider` is computed and discarded: a size finding), FU5 (the open mic's history rows carry `content` while the prompt reads `text`, and the vessel keeps only the last 10 rows), F269's reading results under F269, and a reason token wider than the notice slot is not wrapped.
- **Stated limits** (sections 4 and 9): T1's `scrollIntoView` shim is never removed (installed only when jsdom lacks the method; `vitest.config.ts` has no `isolate` key, so the shim cannot reach another test file); the real vessel's policy refusal cannot be produced on demand (section 12), so the browser run answers the chat with a stubbed 403; it cannot show whether the vessel's policy hooks answer a real message so, the vessel's push of the `/personality` row, or what the agent's prompt receives.
