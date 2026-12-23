# BF-1118 -- Mark read, Accept, Mark all read and both Shutdown controls send the page's crew-scope token, and a refusal by the vessel's crew-scope check shows the crew-scope words (#2034, the HXI step of BF-1116 section 9 row 5)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-23
**Status:** Ready to build on BF-1116's stage `final`, in the same branch. If a file differs from §15's hashes at the build base, re-anchor mechanically, and ask the Architect if a design point moves.
**Dependencies:** BF-1116 (`bridgeWrites.ts` and its cases). The main lane's `Depends(require_crew_scope)` on the four routes depends on this change.
**Estimated tests:** §4. 25 new test instances (25 red, 0 green) in 3 existing test files. 10 existing assertions in 4 test files are loosened; their cases stay green before and after.
**Save as:** `prompts/bf-1118-bridge-writes-send-crew-scope-token.md`

## 0. Scope

**In scope (UI only):** the requests of `sendWrite` and the texts of its four note functions.

Files:
- production: `ui/src/components/bridge/bridgeWrites.ts`
- tests:
  - `ui/src/components/bridge/__tests__/BridgeNotifications.test.tsx`
  - `ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx`
  - `ui/src/components/bridge/FullSystem.test.tsx`
  - `ui/src/components/approvals/__tests__/ApprovalsKeyboard.bf724.test.tsx`

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `utils/crewScopeFetch.ts` (imported only), `BridgeNotifications.tsx`, `BridgePanel.tsx`, `BridgeSystem.tsx`, `FullSystem.tsx`;
- the thread lock's `PATCH` (`BridgeSystem.tsx`, `FullSystem.tsx`) and the other waves of BF-1116 §9;
- every test file not named above;
- shipped contracts under `prompts/`, BF-1116's included.

## 1. Problem (anchors in BF-1116's stage `final`)

1. **The five Bridge writes send no crew-scope token.** `sendWrite` calls `fetch(input, init)` (`bridgeWrites.ts:20`). All five sites send through it: `BridgeNotifications.tsx:222` and `:227` (through `NotificationWrites.run`, `bridgeWrites.ts:115`), `BridgePanel.tsx:382`, `BridgeSystem.tsx:111`, `FullSystem.tsx:229`.
2. **Their routes are ungated, and gating them first would break the HXI.** `POST /api/system/shutdown` (`src/probos/routers/system.py:384`), `POST /api/notifications/{id}/ack` (`:544`), `POST /api/notifications/ack-all` (`:551`) and `POST /api/notifications/{id}/accept` (`:558`) declare no `Depends(require_crew_scope)` (Absence A2). On an install with a token, a gated route would answer all five sites with 401.
3. **A refusal by that check would read as a bare status.** The notes would show, for example, "The vessel refused the shutdown request (401).", which does not tell the Captain what to do.

**Order of work** (the main lane's Architect, #2034 comment 7920790948, for the same class): the HXI sites send the bearer first; the routes are gated after.

## 2. Solution (where another section restates a rule, this section governs)

1. **`sendWrite(input, init)` sends through `crewScopeFetch`** (`utils/crewScopeFetch.ts:20-25`). Its signature and its callers do not change.
   - When the page address has a non-empty `?token=<t>`, the request carries `Authorization: Bearer <t>`. Otherwise it carries no `Authorization` header.
   - Method, URL, body and `Content-Type` are as in BF-1116. The request also has `mode: 'same-origin'`, `redirect: 'error'` and `cache: 'no-store'`.
   - `status` is `null` exactly when `crewScopeFetch` threw or rejected.
2. **The text for a refusal.** For an answer that is not OK, each of `markReadNote`, `acceptNote`, `markAllReadNote` and `shutdownNote` returns `crewScopeRefusal(status, body)` when that is not `null`, and otherwise BF-1116's text for a refusal:

   | Answer | Text, for each of the five controls |
   |---|---|
   | 401 `{"detail":"missing_or_malformed_authorization"}` | `The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.` |
   | 401 `{"detail":"invalid_token"}` | `The token in this page's address was refused. Nothing was sent.` |
   | 403 `{"detail":"crew_scope_token_unavailable"}` | `The crew-scope token cannot be read on the vessel. Nothing was sent.` |
   | any other answer that is not OK | BF-1116's `The vessel refused <the write> (<status>).` |

   "Nothing was sent." has the meaning it has in BF-1102: `require_crew_scope` answers before the route's handler runs, so nothing was marked, dispatched or stopped.
3. **Everything else is BF-1116's:** the other rows of its table, the pending states, where each text shows and when it clears.
4. **Visible text:** no new string; three existing strings of `crewScopeFetch.ts` can now show in BF-1116's status elements. The longest is 81 characters (BF-1116's longest is 76). No element or style changes, so nothing changes while no text shows. **Log lines:** none.

**Rejected** (what each would add, and why it is not needed):
- Sending the token from each of the five sites, or a wrapper per site: five copies of one rule, when the five sites already share `sendWrite`.
- A new parameter or a `refusal` field on `sendWrite`'s answer: the notes already receive the status and the body.
- Mapping the refusal inside `sendWrite`: it would return text beside data. BF-1116 keeps the mapping in the notes.
- An ending per control ("nothing was marked read"): new strings for the fact the shared words already state.
- `?token=` on the request URL: `require_crew_scope` accepts it (`auth.py:61-65`), but a header keeps the token out of the request's URL.
- Exact `init` pins repeated in the ten existing assertions: one exact case per site holds the rule (§4).

*Decided by the Architect within the delegated envelope:* the HXI adds a token to its own requests and names a refusal. No server control changes.

## 3. The change

### 3.1 `ui/src/components/bridge/bridgeWrites.ts`

**BW-E1**
SEARCH:
```ts
 * answer needs no text. Each text names only what the answer carried: no answer, a refusal with its HTTP status, a body
 * that could not be read, or one of the route's own outcomes. `NotificationWrites` holds the notification cards' writes by
 * notification id, so a write outlives the card that started it. */

import { readJson } from '../../utils/crewScopeFetch';

/** One write's answer. `status` is `null` when no answer arrived (the fetch rejected); `body` is the parsed JSON, or `null`. */
```
REPLACE:
```ts
 * answer needs no text. Each text names only what the answer carried: no answer, a refusal by the vessel's crew-scope
 * check (`crewScopeRefusal`), any other refusal with its HTTP status, a body that could not be read, or one of the
 * route's own outcomes. `NotificationWrites` holds the notification cards' writes by notification id, so a write
 * outlives the card that started it. */

import { crewScopeFetch, crewScopeRefusal, readJson } from '../../utils/crewScopeFetch';

/** One write's answer. `status` is `null` when no answer arrived (`crewScopeFetch` threw or rejected); `body` is the
 *  parsed JSON, or `null`. */
```

**BW-E2**
SEARCH:
```ts
/** Sends `init` to `input` once. */
export async function sendWrite(input: string, init: RequestInit): Promise<WriteAnswer> {
  let response: Response;
  try {
    response = await fetch(input, init);
```
REPLACE:
```ts
/** Sends `init` to `input` once, through `crewScopeFetch`: a same-origin request that carries the page's crew-scope
 *  token as its bearer when the page address has one (BF-1118, #2034). */
export async function sendWrite(input: string, init: RequestInit): Promise<WriteAnswer> {
  let response: Response;
  try {
    response = await crewScopeFetch(input, init);
```

**BW-E3**
SEARCH:
```ts
  if (answer.status === null) return 'Mark read got no answer from the vessel.';
  if (!answer.ok) return `The vessel refused Mark read (${answer.status}).`;
  const acknowledged = fields(answer.body)?.acknowledged;
```
REPLACE:
```ts
  if (answer.status === null) return 'Mark read got no answer from the vessel.';
  if (!answer.ok) return crewScopeRefusal(answer.status, answer.body) ?? `The vessel refused Mark read (${answer.status}).`;
  const acknowledged = fields(answer.body)?.acknowledged;
```

**BW-E4**
SEARCH:
```ts
  if (answer.status === null) return 'Accept got no answer from the vessel.';
  if (!answer.ok) return `The vessel refused Accept (${answer.status}).`;
  const body = fields(answer.body);
```
REPLACE:
```ts
  if (answer.status === null) return 'Accept got no answer from the vessel.';
  if (!answer.ok) return crewScopeRefusal(answer.status, answer.body) ?? `The vessel refused Accept (${answer.status}).`;
  const body = fields(answer.body);
```

**BW-E5**
SEARCH:
```ts
  if (answer.status === null) return 'Mark all read got no answer from the vessel.';
  if (!answer.ok) return `The vessel refused Mark all read (${answer.status}).`;
  const marked = fields(answer.body)?.acknowledged;
```
REPLACE:
```ts
  if (answer.status === null) return 'Mark all read got no answer from the vessel.';
  if (!answer.ok) return crewScopeRefusal(answer.status, answer.body) ?? `The vessel refused Mark all read (${answer.status}).`;
  const marked = fields(answer.body)?.acknowledged;
```

**BW-E6**
SEARCH:
```ts
  if (answer.status === null) return 'The shutdown request got no answer from the vessel.';
  if (!answer.ok) return `The vessel refused the shutdown request (${answer.status}).`;
  return 'The vessel accepted the shutdown request.';
```
REPLACE:
```ts
  if (answer.status === null) return 'The shutdown request got no answer from the vessel.';
  if (!answer.ok) return crewScopeRefusal(answer.status, answer.body) ?? `The vessel refused the shutdown request (${answer.status}).`;
  return 'The vessel accepted the shutdown request.';
```

## 4. Tests

**Test files (keys).** A block whose id begins with one of these keys is a test block:

| Test file |
|---|
| T1 `ui/src/components/bridge/__tests__/BridgeNotifications.test.tsx` |
| T2 `ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx` |
| T3 `ui/src/components/bridge/FullSystem.test.tsx` |
| T4 `ui/src/components/approvals/__tests__/ApprovalsKeyboard.bf724.test.tsx` |

**Stages.** The base is BF-1116's stage `final`. Stage `tests` is the blocks annotated `(M1)`, and stage `final` is every block. The `tests` list below must name exactly the `(M1)` blocks.
- stage `tests` = T1-E1, T1-E2, T1-E3, T1-E4, T1-E5, T1-E6, T1-E7, T1-E8, T2-E1, T2-E2, T3-E1, T3-E2, T4-E1;
- stage `final` = every block (adding BW-E1 to BW-E6).

**Harness notes.**
- A stub answer has the shape of the route's real one: a refusal is `{"detail": "<code>"}` with `require_crew_scope`'s status; the other answers are the routes' own.
- **The request cases** (N-T1, B-T1, S-T1) compare the whole `init`, with its headers read into a plain object, so an extra header, `Authorization` included, fails the case. Each ends by waiting for the text of its answer, so its write has settled before the case ends.
- **The refusal cases** (N-C1, B-C1, S-C1) first assert that one request went to the named path.
- A case that sets `?token=` relies on the `afterEach` of its own `describe`, which restores `/`.
- The new cases sit inside BF-1116's `describe` of each file and use its constants and helpers.
- **The ten loosened assertions** name the path and the method, and T2-E1 and T3-E1 also the body. The exact `init` of each site is now the request case's.

| Case | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|
| N-T1 (Mark read, Accept; 2 pages each: 4) | red | premise: one request, to the control's path. The comparison of the `init` fails: the base's has no `mode`, `redirect` or `cache`, and on the page opened with `?token=` no `authorization` header |
| N-C1 (Mark read, Accept; 3 answers each: 6) | red | premise: one request, to the control's path. The text's `toBe` fails: the base shows `The vessel refused Mark read (401).`, or the same with `Accept` or `(403)` |
| B-T1 (Mark all read, Shutdown; 2 pages each: 4) | red | as N-T1 |
| B-C1 (Mark all read, Shutdown; 3 answers each: 6) | red | premise: one request to the control's path. The text's `toBe` fails: the base shows `The vessel refused Mark all read (<status>).` or `The vessel refused the shutdown request (<status>).` |
| S-T1 (2 pages) | red | as N-T1 |
| S-C1 (3 answers) | red | premise: one shutdown request. The text's `toBe` fails: the base shows `The vessel refused the shutdown request (<status>).` |

Totals: 25 new instances (T1 10, T2 10, T3 5), 25 red, 0 green. On the page opened without a token, the absence of `Authorization` already holds on the base; those rows are red for the request policy.

**Green guards:**
- every existing case of T1 to T4, before and after, with the ten loosened assertions;
- BF-1116's refusal rows with status 503 or 500 (N-R1, N-A1, N-P1, B-M1, B-P1, B-S1, B-S2, S-F1, S-F2), which pin each note's fallback text by exact equality;
- `crewScopeFetch.refusal.f9.test.ts` U1 and U2 (the status and the code are matched together) and `crewScopeFetch.test.ts` (the merge of headers and the token), both unchanged.

### 4.1 `ui/src/components/bridge/__tests__/BridgeNotifications.test.tsx`

**T1-E1 (M1)**
SEARCH:
```tsx
    // stopPropagation -> only the accept endpoint is hit, not the card's /ack.
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/accept', { method: 'POST' });
```
REPLACE:
```tsx
    // stopPropagation -> only the accept endpoint is hit, not the card's /ack.
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/accept', expect.objectContaining({ method: 'POST' }));
```

**T1-E2 (M1)**
SEARCH:
```tsx
    fireEvent.click(screen.getByRole('button', { name: 'Mark read' }));

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/ack', { method: 'POST' });
```
REPLACE:
```tsx
    fireEvent.click(screen.getByRole('button', { name: 'Mark read' }));

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/ack', expect.objectContaining({ method: 'POST' }));
```

**T1-E3 (M1)**
SEARCH:
```tsx
    fireEvent.click(screen.getByRole('button', { name: 'Mark read' }));
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/ack', { method: 'POST' });
    expect(await writeStatus()).toBe(text);
```
REPLACE:
```tsx
    fireEvent.click(screen.getByRole('button', { name: 'Mark read' }));
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/ack', expect.objectContaining({ method: 'POST' }));
    expect(await writeStatus()).toBe(text);
```

**T1-E4 (M1)**
SEARCH:
```tsx
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/ack', { method: 'POST' });
    expect(sent).toBeDefined();
    await waitFor(() => {
```
REPLACE:
```tsx
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/ack', expect.objectContaining({ method: 'POST' }));
    expect(sent).toBeDefined();
    await waitFor(() => {
```

**T1-E5 (M1)**
SEARCH:
```tsx
    render(<NotificationCard notification={acceptable()} />);
    fireEvent.click(screen.getByTestId('notification-accept'));
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/accept', { method: 'POST' });
```
REPLACE:
```tsx
    render(<NotificationCard notification={acceptable()} />);
    fireEvent.click(screen.getByTestId('notification-accept'));
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/accept', expect.objectContaining({ method: 'POST' }));
```

**T1-E6 (M1)**
SEARCH:
```tsx
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/accept', { method: 'POST' });
    expect(sent).toBeDefined();
    await waitFor(() => {
```
REPLACE:
```tsx
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/accept', expect.objectContaining({ method: 'POST' }));
    expect(sent).toBeDefined();
    await waitFor(() => {
```

**T1-E7 (M1)**
SEARCH:
```tsx
    expect(screen.queryByRole('button', { name: 'Mark read' })).toBeNull();
    fireEvent.click(screen.getByTestId('notification-accept'));
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/accept', { method: 'POST' });
```
REPLACE:
```tsx
    expect(screen.queryByRole('button', { name: 'Mark read' })).toBeNull();
    fireEvent.click(screen.getByTestId('notification-accept'));
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/accept', expect.objectContaining({ method: 'POST' }));
```

**T1-E8 (M1)**
SEARCH:
```tsx
      expect(await writeStatus()).toBe(second.heldText);
      expect(second.get()).not.toHaveAttribute('aria-busy');
    },
  );
});
```
REPLACE:
```tsx
      expect(await writeStatus()).toBe(second.heldText);
      expect(second.get()).not.toHaveAttribute('aria-busy');
    },
  );

  // BF-1118 (#2034): both writes send the page's `?token=` as their bearer, and each answer of `require_crew_scope`
  // (src/probos/routers/auth.py:53, :68, :72) shows the crew-scope words.
  describe.each([['Mark read', 'ack'], ['Accept', 'accept']] as const)("BF-1118 %s and the page's crew-scope token", (name, route) => {
    const control = CONTROLS[name];
    const path = `/api/notifications/n1/${route}`;

    afterEach(() => { window.history.replaceState({}, '', '/'); });

    it.each([
      ['opened with ?token=', '/?token=tok-bf1118', { authorization: 'Bearer tok-bf1118' }],
      ['opened without a token', '/', {}],
    ] as const)('N-T1 a page %s sends one same-origin POST with exactly its headers', async (_page, address, headers) => {
      window.history.replaceState({}, '', address);
      fetchMock.mockImplementation(async () => answer(control.held));
      render(<NotificationCard notification={acceptable()} />);
      fireEvent.click(control.get());
      expect(fetchMock).toHaveBeenCalledTimes(1);
      expect(fetchMock.mock.calls[0][0]).toBe(path);
      const init = fetchMock.mock.calls[0][1] as RequestInit;
      expect({ ...init, headers: Object.fromEntries(new Headers(init.headers)) }).toEqual({
        method: 'POST', mode: 'same-origin', redirect: 'error', cache: 'no-store', headers,
      });
      expect(await writeStatus()).toBe(control.heldText);
    });

    it.each([
      [401, 'missing_or_malformed_authorization', 'The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.'],
      [401, 'invalid_token', "The token in this page's address was refused. Nothing was sent."],
      [403, 'crew_scope_token_unavailable', 'The crew-scope token cannot be read on the vessel. Nothing was sent.'],
    ] as const)('N-C1 a %i %s answer shows the crew-scope words', async (status, detail, text) => {
      fetchMock.mockImplementation(async () => answer({ detail }, status));
      render(<NotificationCard notification={acceptable()} />);
      fireEvent.click(control.get());
      expect(fetchMock).toHaveBeenCalledTimes(1);
      expect(fetchMock.mock.calls[0][0]).toBe(path);
      expect(await writeStatus()).toBe(text);
    });
  });
});
```

### 4.2 `ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx`

**T2-E1 (M1)**
SEARCH:
```tsx
    expect(String(url)).toBe('/api/system/shutdown');
    expect(init).toEqual({
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reason: 'Scheduled maintenance' }),
    });
```
REPLACE:
```tsx
    expect(String(url)).toBe('/api/system/shutdown');
    expect(init).toEqual(expect.objectContaining({
      method: 'POST',
      body: JSON.stringify({ reason: 'Scheduled maintenance' }),
    }));
```

**T2-E2 (M1)**
SEARCH:
```tsx
    // No card shows the write now, so the case waits for its answer to be read.
    await waitFor(() => expect(sent.bodyUsed).toBe(true));
    act(() => { useStore.setState({ notifications: [ACTION] }); });
    expect(screen.getByTestId('notification-accept')).not.toHaveAttribute('aria-busy');
    expect(screen.queryByTestId('notification-write-status')).toBeNull();
  });
});
```
REPLACE:
```tsx
    // No card shows the write now, so the case waits for its answer to be read.
    await waitFor(() => expect(sent.bodyUsed).toBe(true));
    act(() => { useStore.setState({ notifications: [ACTION] }); });
    expect(screen.getByTestId('notification-accept')).not.toHaveAttribute('aria-busy');
    expect(screen.queryByTestId('notification-write-status')).toBeNull();
  });

  // BF-1118 (#2034): both writes send the page's `?token=` as their bearer, and each answer of `require_crew_scope`
  // (src/probos/routers/auth.py:53, :68, :72) shows the crew-scope words.
  describe.each([
    ['Mark all read', {
      path: ACK_ALL,
      statusId: 'bridge-ack-all-status',
      init: { method: 'POST' },
      ownHeaders: {},
      reply: { acknowledged: 0 },
      press: async (user: User): Promise<void> => {
        await user.click(await screen.findByRole('button', { name: 'Mark all read' }));
      },
    }],
    ['Shutdown', {
      path: SHUTDOWN,
      statusId: 'bridge-shutdown-status',
      init: { method: 'POST', body: JSON.stringify({ reason: '' }) },
      ownHeaders: { 'content-type': 'application/json' },
      reply: { status: 'shutting_down', reason: '' },
      press: async (user: User): Promise<void> => {
        const shutdown = await screen.findByRole('button', { name: 'SHUTDOWN' });
        await user.click(shutdown);
        await user.click(shutdown);
      },
    }],
  ] as const)("BF-1118 the Bridge's %s and the page's crew-scope token", (_name, write) => {
    beforeEach(() => { useStore.setState({ notifications: [UNREAD] }); });
    afterEach(() => { window.history.replaceState({}, '', '/'); });

    it.each([
      ['opened with ?token=', '/?token=tok-bf1118', { authorization: 'Bearer tok-bf1118' }],
      ['opened without a token', '/', {}],
    ] as const)('B-T1 a page %s sends one same-origin POST with exactly its headers', async (_page, address, authorization) => {
      window.history.replaceState({}, '', address);
      const user = userEvent.setup();
      const mock = transport(url => (url.pathname === write.path ? json(write.reply) : undefined));
      mount();
      await write.press(user);
      await waitFor(() => expect(requestsTo(mock, write.path)).toHaveLength(1));
      const [input, init] = requestsTo(mock, write.path)[0];
      expect(String(input)).toBe(write.path);
      expect({ ...init, headers: Object.fromEntries(new Headers(init?.headers)) }).toEqual({
        ...write.init, mode: 'same-origin', redirect: 'error', cache: 'no-store',
        headers: { ...write.ownHeaders, ...authorization },
      });
      expect(await screen.findByTestId(write.statusId)).toBeInTheDocument();
    });

    it.each([
      [401, 'missing_or_malformed_authorization', 'The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.'],
      [401, 'invalid_token', "The token in this page's address was refused. Nothing was sent."],
      [403, 'crew_scope_token_unavailable', 'The crew-scope token cannot be read on the vessel. Nothing was sent.'],
    ] as const)('B-C1 a %i %s answer shows the crew-scope words', async (status, detail, text) => {
      const user = userEvent.setup();
      const mock = transport(url => (url.pathname === write.path ? json({ detail }, status) : undefined));
      mount();
      await write.press(user);
      await waitFor(() => expect(requestsTo(mock, write.path)).toHaveLength(1));
      expect((await screen.findByTestId(write.statusId)).textContent).toBe(text);
    });
  });
});
```

### 4.3 `ui/src/components/bridge/FullSystem.test.tsx`

**T3-E1 (M1)**
SEARCH:
```tsx
    expect(shutdownFetch).toHaveBeenCalledWith('/api/system/shutdown', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reason: '' }),
    });
```
REPLACE:
```tsx
    expect(shutdownFetch).toHaveBeenCalledWith('/api/system/shutdown', expect.objectContaining({
      method: 'POST',
      body: JSON.stringify({ reason: '' }),
    }));
```

**T3-E2 (M1)**
SEARCH:
```tsx
      await act(async () => { release?.(res({ status: 'shutting_down', reason: '' })); });
    }
    expect((await screen.findByTestId('system-shutdown-status')).textContent).toBe('The vessel accepted the shutdown request.');
  });
});
```
REPLACE:
```tsx
      await act(async () => { release?.(res({ status: 'shutting_down', reason: '' })); });
    }
    expect((await screen.findByTestId('system-shutdown-status')).textContent).toBe('The vessel accepted the shutdown request.');
  });

  // BF-1118 (#2034): the write sends the page's `?token=` as its bearer, and each answer of `require_crew_scope`
  // (src/probos/routers/auth.py:53, :68, :72) shows the crew-scope words.
  describe("BF-1118 the System view's Shutdown and the page's crew-scope token", () => {
    afterEach(() => { window.history.replaceState({}, '', '/'); });

    it.each([
      ['opened with ?token=', '/?token=tok-bf1118', { authorization: 'Bearer tok-bf1118' }],
      ['opened without a token', '/', {}],
    ] as const)('S-T1 a page %s sends one same-origin POST with exactly its headers', async (_page, address, authorization) => {
      window.history.replaceState({}, '', address);
      shutdownReply = () => res({ status: 'shutting_down', reason: '' });
      render(<FullSystem />);
      confirmShutdown();
      expect(shutdownFetch).toHaveBeenCalledTimes(1);
      const [input, init] = shutdownFetch.mock.calls[0];
      expect(String(input)).toBe('/api/system/shutdown');
      expect({ ...init, headers: Object.fromEntries(new Headers(init?.headers)) }).toEqual({
        method: 'POST', body: JSON.stringify({ reason: '' }), mode: 'same-origin', redirect: 'error', cache: 'no-store',
        headers: { 'content-type': 'application/json', ...authorization },
      });
      expect(await screen.findByTestId('system-shutdown-status')).toBeInTheDocument();
    });

    it.each([
      [401, 'missing_or_malformed_authorization', 'The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.'],
      [401, 'invalid_token', "The token in this page's address was refused. Nothing was sent."],
      [403, 'crew_scope_token_unavailable', 'The crew-scope token cannot be read on the vessel. Nothing was sent.'],
    ] as const)('S-C1 a %i %s answer shows the crew-scope words', async (status, detail, text) => {
      shutdownReply = () => res({ detail }, false, status);
      render(<FullSystem />);
      confirmShutdown();
      expect(shutdownFetch).toHaveBeenCalledTimes(1);
      expect((await screen.findByTestId('system-shutdown-status')).textContent).toBe(text);
    });
  });
});
```

### 4.4 `ui/src/components/approvals/__tests__/ApprovalsKeyboard.bf724.test.tsx`

**T4-E1 (M1)**
SEARCH:
```tsx
        ([, options]) => options?.method === 'POST',
      )).toEqual([['/api/notifications/ack-all', { method: 'POST' }]]);
      expect(onClose).not.toHaveBeenCalled();
```
REPLACE:
```tsx
        ([, options]) => options?.method === 'POST',
      )).toEqual([['/api/notifications/ack-all', expect.objectContaining({ method: 'POST' })]]);
      expect(onClose).not.toHaveBeenCalled();
```

## 5. Enumeration (for the reviewer)

- **Production callers of the four routes** (Absence A1): the five sites of §1 item 1, all through `sendWrite`.
- **Assertions that pin an `init` for these routes:** T1 `:102`, `:297`, `:402`, `:412`, `:438`, `:448`, `:465`; T2 `:156-160`; T3 `:446-450`; T4 `:233` (line numbers of BF-1116's stage `final`; T4's are the base's). All ten change.
- **Playwright stubs of the routes:** `ui/e2e/crew-session-live-refresh.spec.ts:198-214` and `ui/e2e/ad1202-bridge-stations.spec.ts:83`. They match on method and path. The second also records `content-type` (`:119`), which this change keeps.
- **Mocks of `crewScopeFetch.ts`:** none (Absence A3).
- **Text readers of `bridgeWrites.ts`:** `singleEntry.guard.ad1308.test.ts:9-11` (a glob over the UI's sources; in Run A).
- **The desktop shell** opens the HXI from a runtime URL that is an origin only (`desktop/src/main/runtimeConfig.ts:44-46`), so its page has no `?token=` (Absence A5).

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in `bridgeWrites.ts` at stage `final`.
- The baseline passes first, and the file is restored after every row.
- Each row runs only the test files of its killers.
- Record the base tree and the sha256 of the mutated file: this is the campaign of record.

**File:** `bw` = `ui/src/components/bridge/bridgeWrites.ts`.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| R1 | bw | `    response = await crewScopeFetch(input, init);` | `    response = await fetch(input, init);` | N-T1, B-T1, S-T1 |
| R2 | bw | `` if (!answer.ok) return crewScopeRefusal(answer.status, answer.body) ?? `The vessel refused Mark read (${answer.status}).`; `` (2 leading spaces) | `` if (!answer.ok) return `The vessel refused Mark read (${answer.status}).`; `` (2 leading spaces) | N-C1 (Mark read) |
| R3 | bw | `` if (!answer.ok) return crewScopeRefusal(answer.status, answer.body) ?? `The vessel refused Accept (${answer.status}).`; `` (2 leading spaces) | `` if (!answer.ok) return `The vessel refused Accept (${answer.status}).`; `` (2 leading spaces) | N-C1 (Accept) |
| R4 | bw | `` if (!answer.ok) return crewScopeRefusal(answer.status, answer.body) ?? `The vessel refused Mark all read (${answer.status}).`; `` (2 leading spaces) | `` if (!answer.ok) return `The vessel refused Mark all read (${answer.status}).`; `` (2 leading spaces) | B-C1 (Mark all read) |
| R5 | bw | `` if (!answer.ok) return crewScopeRefusal(answer.status, answer.body) ?? `The vessel refused the shutdown request (${answer.status}).`; `` (2 leading spaces) | `` if (!answer.ok) return `The vessel refused the shutdown request (${answer.status}).`; `` (2 leading spaces) | B-C1 (Shutdown), S-C1 |

- Totals: 5 rows.
- **No rows** for the import and the comments, or for each note's fallback text: BF-1116's 503 and 500 rows pin each by exact equality (§4, green guards).

**BF-1116's rows, once more.** This change edits `bridgeWrites.ts`, T1, T2 and T3, so BF-1116 §7's rerun rule applies. Run its 28 rows in the same campaign at this change's stage `final`. In its R10, use R5's `old` with an empty line as `new`; every other row's `old` is unchanged. Record both sets here.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB; never `ConsultedEvidence.test.tsx` or `IntentSurface.bf812.test.tsx`)

**Run M1 (4 files):** T1, T2, T3, T4.

**Run A (12 files):** BF-1116's Run A, which includes T1 to T4:
- `src/components/bridge/__tests__/BridgeNotifications.test.tsx`
- `src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx`
- `src/components/bridge/FullSystem.test.tsx`
- `src/components/bridge/__tests__/BridgeEnvironmentFeed.ad1202.test.tsx`
- `src/components/bridge/__tests__/BridgeShell.ad1202.test.tsx`
- `src/components/approvals/__tests__/ApprovalsKeyboard.bf724.test.tsx`
- `src/components/ui/__tests__/convertedAreas.guard.test.ts`
- `src/__tests__/App.bf710.test.tsx`
- `src/components/__tests__/BridgePanel.clearance.ad1308s2b.test.tsx`
- `src/components/__tests__/BridgePanel.edges.ad1308s3c.test.tsx`
- `src/components/bridge/__tests__/BridgeNotifications.issue1414.test.tsx`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`

M3's whole UI suite runs every other file. No `tsc` while a gate runs.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's stage lists, then §3's | From the saved prompt, on a tree that holds BF-1116's stage `final`: apply stage `tests`, then stage `final`. Each SEARCH must match exactly once on the working-tree (CRLF) form, ignoring leading whitespace. Each §6 `old` must occur once at stage `final`. Type-check the emitted files in a scratch tree before M1. | the base tree; the sha256 of each stage's emitted files |
| M1 | Builder | T1-E1 to T1-E8, T2-E1, T2-E2, T3-E1, T3-E2, T4-E1 | Apply them; run Run M1. §4's table must hold: 25 red at the named assertions, and every existing case green. Any departure is a hard stop. | each new case's result and first failing assertion; the four files' sha256 against stage `tests` |
| M2 | Builder | BW-E1 to BW-E6 | Run A: all green. `grep -c -F "await fetch(" src/components/bridge/bridgeWrites.ts` prints 0 and `grep -c -F "await crewScopeFetch(" src/components/bridge/bridgeWrites.ts` prints 1. | the counts; the run's counts and warning lines; the five files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 (the runner's dry run first) | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11; §12's browser run | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - No `git stash`; stage by path.
  - A red case that fails at its premise, rather than at the assertion §4 names, is a harness finding: stop and report it.
- **Reruns:** if `bridgeWrites.ts` or a test file changes after the campaign, rerun the rows it affects. If a review round changes a block, emit the oracle again before the Builder applies it. A repair that changes only prose and leaves every emitted sha256 unchanged runs nothing.

## 8. What does not change

- Each request's URL, method, body and `Content-Type`; the five call sites.
- The servers' routes. Until the main lane gates them, they ignore the header.
- BF-1116's texts for no answer, for the routes' own outcomes and for any other refusal; its pending states and its layout.
- `crewScopeFetch.ts`.
- The Ward Room thread lock on the Bridge and the System view, which still sends no token (wave 2).

## 9. Follow-ups

**Settled here:** the HXI step of BF-1116 §9 row 5.

**For the main lane:** the server step of that row (§11 step 7 gives the note).

**Stated limits (not deferred):**
- A redirect makes the request reject (`redirect: 'error'`), so the control shows its no-answer text. None of the four handlers redirects (Absence A4); a proxy in front of the vessel could.
- A token the browser cannot put in a header makes `crewScopeFetch` throw before the request, and the control shows its no-answer text.
- The page's own `?token=` in the address is #2034 F267.
- **Where the crew-scope words can show.** A page's notifications come only from its event socket (Absence A7). A vessel with a crew-scope token refuses that socket when the page carries no token, or one that is not exactly the vessel's; under BF-908's lock it refuses every page's socket (`auth.py:95-108`). A page whose socket has been refused since the page was opened has no notification card and no Mark all read, so only the two Shutdown controls can show the words there. Mark read, Accept and Mark all read can show them on a page that has its cards. Two examples: a page that stayed open across a restart that set or changed the token (a closed socket leaves the cards: `useWebSocket.ts:48-52`, `useStore.ts:2008-2016`); and a page whose token the socket accepts and `require_crew_scope` refuses, when the configured token has a space at either end (`require_crew_scope` strips the page's token before it compares, `auth.py:60`, `:65`, `:71`; the socket check does not, `auth.py:99-100`).

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1118 (#2034), UI only. The five writes of the Bridge and the System view (Mark read, Accept, Mark all read, both Shutdown controls) send through `crewScopeFetch`, and a refusal by `require_crew_scope` shows the crew-scope words. Contract: `prompts/bf-1118-bridge-writes-send-crew-scope-token.md`, section 2.
>
> **Verify these properties:**
> 1. `sendWrite` makes one request, through `crewScopeFetch`, never rejects, and returns `status: null` exactly when `crewScopeFetch` threw or rejected.
> 2. Each request carries `Authorization: Bearer <t>` exactly when the page address has a non-empty `?token=<t>`. URL, method, body and `Content-Type` are BF-1116's (N-T1, B-T1, S-T1).
> 3. For an answer that is not OK, each of the four notes returns `crewScopeRefusal`'s text when it is not `null`, and otherwise BF-1116's text with the status. For no answer and for an OK answer, each note returns what it returned under BF-1116. Check the three answers against `src/probos/routers/auth.py:52-72`.
> 4. Each shown text is true for the answer that shows it: the check is a dependency, so it answers before the route's handler.
> 5. No call site, component, style or server file changes.
> 6. The ten loosened assertions are green before and after, and each of the five sites has one case that compares its whole `init`.
> 7. Each new case asserts its premise first and its title starts with its case id. Every `describe` whose cases set `?token=` has an `afterEach` that restores `/`.
> 8. The comments added in §3 state only what the code does.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; steps 1 to 6 in this order before the merge, step 7 after it)

**Before step 3:** `grep -c -F "### BF-1118 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's results, the run counts and §7's counts, the campaign of record, §12's browser run and any departures.
2. **`PROGRESS.md`:** a new top entry dated with the host's local date. The heading's first 120 characters must not contain the word `open`. The heading:
   `**BF-1118 (<date>), #2034 -- Mark read, Accept, Mark all read and both Shutdown controls send the page's crew-scope token, and a refusal by the crew-scope check shows the crew-scope words.**`
   Bullets:
   - **Cause** (§1);
   - **Change** (§2; the Captain rebuilds `ui/dist`, no restart);
   - **Tests:** §4's counts and the mutation campaign of record;
   - **reach:** the request header, on a page opened with `?token=`; the refusal texts once the main lane gates the routes, on a vessel whose crew-scope check refuses the request (the contract's section 9 says which controls can show them); validated in jsdom and in Chromium with stubs;
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1118 -- the Bridge's writes send the page's crew-scope token (`<date>`, #2034)
   - **The rule.** sendWrite (bridgeWrites.ts) sends through crewScopeFetch: Authorization: Bearer <t> when the page address has ?token=<t>, and no Authorization header otherwise. Mark read, Accept, Mark all read and both Shutdown controls send through it. For a non-OK HTTP answer, each control's note shows crewScopeRefusal's text when the answer is one of require_crew_scope's three, and otherwise names the refusal with its HTTP status. What a control shows for no answer or for an OK answer is BF-1116's, unchanged.
   - **Why.** The four routes behind these controls (system/shutdown, notifications ack, ack-all and accept) declare no crew scope. The HXI must send the token before the main lane gates them, or all five controls would be refused on a vessel with a token.
   - **Not covered.** The routes (main lane); the Ward Room thread lock on the Bridge and the System view (no token sent).
   - **Rejected.** The token sent from each site; a wrapper per site; a refusal text per control; ?token= on the request URL.
4. **`docs/development/roadmap.md`** and **`docs/research/reference-projects.md`:** no row.
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
6. **One documents commit,** staged by path, before the merge. Verify that `gen_ad_ledger.py --check` exits 0 and that `grep -c -F "### BF-1118 -- " DECISIONS.md` prints 1.
7. **#2034, after the merge (the orchestrator owns GitHub; #2034 stays open).**
   - BF-1116 §9 row 5, on #2034: if it is not filed yet, file it with step (1) recorded as done by this change; if it is, amend it: `HXI step done: BF-1118, #<pr> (merged <date>); the four routes' Depends(require_crew_scope) remains (main lane).`
   - Post this for the main lane, filled in:

     > HXI lane. BF-1118 is merged (PR #<n>, merge commit <sha>). **What the UI sends:** `POST /api/system/shutdown` (the Bridge's and the System view's Shutdown), `POST /api/notifications/{id}/ack`, `POST /api/notifications/ack-all` and `POST /api/notifications/{id}/accept` send `Authorization: Bearer <t>` when the HXI page address carries `?token=<t>`, and no Authorization header otherwise. The requests are same-origin, with `redirect: 'error'` and `cache: 'no-store'`, and no `?token=` on the request URL. **What it expects:** `require_crew_scope`'s answers, 401 `{"detail":"missing_or_malformed_authorization"}`, 401 `{"detail":"invalid_token"}` and 403 `{"detail":"crew_scope_token_unavailable"}` (`auth.py:53`, `:68`, `:72`), matched on status and code together. Each control then shows the crew-scope words. Any other answer that is not OK shows "The vessel refused <the write> (<status>).". **Order:** each of the four routes can gain `Depends(require_crew_scope)` now, alone or together, each with a refusal test. The Captain needs a `ui/dist` rebuilt from this merge before he restarts a vessel that has a token on that change; an older `ui/dist` sends no header. **Consumers to check:** the backend tests that post to these routes (`tests/test_ad1053_actionable_notifications.py`, `tests/test_api_system.py`, `tests/test_bf1047_shutdown_freeze.py`). The desktop shell opens the HXI without `?token=` (`desktop/src/main/runtimeConfig.ts:44-46`), so a vessel with a token also refuses its event socket (`auth.py:95-108`), the page's only source of notifications. A desktop page opened on that vessel has no notification card and no Mark all read; its two Shutdown controls will be refused and will show the crew-scope words. Name it in your PR. To see the words live on Mark read, Accept or Mark all read, use a page opened without `?token=` that has its cards and stays open across the restart that sets the token. **With no crew-scope token resolved:** a pass-through (`auth.py:54-56`), except under BF-908's lock, which is checked first (`auth.py:52-53`) and answers 403.

## 12. PR text rules and the live check

**Title,** if this change has its own pull request: `HXI Bridge: Mark read, Accept, Mark all read and both Shutdown controls carry the crew-scope token from the page address and say why the vessel's token check refused them` (170 characters).

**Title,** if it shares BF-1116's pull request: `HXI: the Bridge's Mark read, Accept, Mark all read and both Shutdown controls show the vessel's answer, refusal or silence and carry the page's crew-scope token; a running card write makes its card's two controls pending` (220 characters).

Neither contains `AD-` or `BF-`, or any of close, fix and resolve.

**Body:**
- UI only. The Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- Decided by the Architect (section 2): the shared helper sends through `crewScopeFetch`; the crew-scope words are the existing ones.
- The order of work: the HXI step. The main lane gates the four routes after this merges.
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check (below).
- Follow-ups: section 9.
- The last line is `Refs #2034`. No closing line; it closes no issue.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers.

**Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing. Run the same pattern over the title and the body.

**What a person can observe:**
- After a rebuild of `ui/dist`: the `Authorization` header of a write from a page opened with `?token=`, in the browser's developer tools. While the four routes stay ungated, each control does what it did under BF-1116.
- Not observable while the routes are ungated: the crew-scope words on these controls. They need the main lane's change, a vessel restarted on it, and a crew-scope check that refuses; section 9 says which controls can show them then. The main lane's pull request carries that check.

**The live check (the Captain, optional).** It uses Mark read only, because a Shutdown stops the vessel.
- **Prerequisites:**
  - `ui/dist` rebuilt from this merge and the page reloaded with Ctrl+Shift+R;
  - Chrome or Edge with the developer tools (F12) open on the Network tab, filtered by `ack`;
  - two unread notification cards on the Bridge;
  - for step 2, a vessel that shows those cards on a page opened without `?token=`. A vessel with a crew-scope token does not: it refuses that page's event socket (`auth.py:95-108`), the page's only source of notifications. On such a vessel do step 1 alone, with its token; N-T1 and run N below cover the page without a token;
  - the running vessel started from a commit in which `POST /api/notifications/{id}/ack` is not gated.
- **Actions:**
  1. Open the HXI with `?token=<the vessel's crew-scope token>` added to its address (if the vessel has none, use `tok-bf1118`). On the Bridge, press Mark read on one card. **Expected:** the `ack` request has the request header `Authorization: Bearer <what you typed>`, and the card is marked read.
  2. Skip this step on a vessel with a crew-scope token. Open the HXI without `?token=` and press Mark read on the other card. **Expected:** the `ack` request has no `Authorization` header, and the card is marked read.

| Result | Decision |
|---|---|
| As expected | the header is sent as section 2 says |
| Step 1: no `Authorization` header | defect, unless the page was not rebuilt |
| Step 2: an `Authorization` header | defect |
| "The vessel requires its crew-scope token: open the HXI with it. Nothing was sent." or another crew-scope text | the vessel already gates the route: the last prerequisite does not hold |
| Anything else | paste it on #2034; the orchestrator triages it |

**Without the Captain (the orchestrator, Chromium, outside any gate window; the result goes in the Build notes).** Use the harness of BF-1116's layout check (every request answered inside the browser, the Bridge opened with `window.__store.setState({ notifications, bridgeOpen: true })`) on a vite dev server of the candidate, with these changes:
- The page opens at an address the run chooses.
- The stub of the four routes records each request's `authorization` header, then answers: in the locked run, 403 `{"detail":"crew_scope_token_unavailable"}`; otherwise the route's own shape when the header is `Bearer tok-bf1118`, 401 `{"detail":"invalid_token"}` when it is another bearer, and 401 `{"detail":"missing_or_malformed_authorization"}` when there is none.

| Run | Address | Expected `authorization` on the four routes | Expected text at each control |
|---|---|---|---|
| T | `/?token=tok-bf1118` | `Bearer tok-bf1118` | no crew-scope text |
| N | `/` | none | the `missing_or_malformed_authorization` text of §2 |
| W | `/?token=stale` | `Bearer stale` | the `invalid_token` text |
| L (locked) | `/?token=tok-bf1118` | `Bearer tok-bf1118` | the `crew_scope_token_unavailable` text |

- In each run press Mark read, Accept (a card with a `suggested_action`), Mark all read, and the Bridge's Shutdown twice. Then set `{ bridgeOpen: false, mainViewer: 'system' }` and press the System view's Shutdown twice.
- In run N, at viewport widths 390 px and 1280 px, record for each text its bounding box and that its `scrollWidth` does not exceed its `clientWidth`. With the Mark all read text shown, the heading, Mark all read, Pin and Close stay on one line, as in BF-1116's layout check.
- On BF-1116's stage `final`, run N alone shows no header and the texts that end in `(401).`: the reading before the change.

A departure goes to the Architect before the merge.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. Between BF-1116's last commit and this change's head, `git diff --name-only` lists `bridgeWrites.ts`, the four test files, this prompt, `PROGRESS.md`, `DECISIONS.md`, the ledger pair, and whatever merges of `origin/main` brought.
3. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows each of §6's 5 rows and BF-1116's 28 killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1118 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- **Internal:** BF-1102 (`crewScopeRefusal` and its words), BF-1108, BF-1109 and BF-1110 (the same step for other routes), AD-1378 (`crewScopeFetch`), BF-1116 (`sendWrite`). This change applies their pattern unchanged.
- **External:** no new search. It is plumbing over an existing helper; BF-1109 §14 and BF-1110 §14 hold the references for the bearer header and for `cache: 'no-store'`. `docs/research/reference-projects.md` was not examined.
- **Blind spots settled:**
  - a 401 or 403 with another code keeps the control's own text (`crewScopeFetch.refusal.f9.test.ts` U2);
  - an exact comparison of the `init` reads the headers into a plain object, so an extra header fails the case;
  - the desktop shell's page has no token, and a vessel that has one sends a page without it no notifications (§9, §11 step 7);
  - a redirect and a token the browser cannot send (§9).

## 15. Verified Against Codebase (2026-12-23; base: BF-1116's stage `final` over `origin/main` `d120cd4263ed393a33e3b90845ad87a316c73ec9`)

```
sha256, BF-1116's oracle (oracle-bf1116-r2/hashes.json, stage final)
  07250B812066218E47ECB1BFDD4BB38219B7F7E9A3FCDB55B037D4328969AB4B  bridgeWrites.ts
  724BFEB8176A79FB41E8E3A002058C68DAF1CA9091232A5935605D1FBF2BE168  BridgeNotifications.test.tsx (T1)
  F1A094FC69EC29F530CB6FA5BB6D50752BC85B6DF16B07451899A4693BFF0870  BridgeSystemComms.ad1202.test.tsx (T2)
  50D0DBB7B37651CE23081CA89DD62076756F3EC2690059D6702632BFDFED9694  FullSystem.test.tsx (T3)
git ls-tree fix/bf-1116-... (af932a280, equal at 6aedfc6c8)
  5b094ccd3f55d3d6fa77e5f985c135788eb44330  ApprovalsKeyboard.bf724.test.tsx (T4)
  a059017751a407bac67787aca39ff0a4bdfce5c5  ui/src/utils/crewScopeFetch.ts
  e294f44d5a7dc0138251e43908cd02c4951049f0  src/probos/routers/auth.py
  dc04dbd659163d342ff291b95702fb98b0ed2371  src/probos/routers/system.py
git diff --stat 6aedfc6c8 origin/main -- ui   8 files, all speech, hearing or lesson files; none of this change's
bridgeWrites.ts 1-136 (whole file): import :7, sendWrite :17-25 (fetch :20), the refusal lines :35, :54, :67, :77, run :112-117
BridgeNotifications.tsx :222, :227; BridgePanel.tsx :382, :446, :504-508; BridgeSystem.tsx :98-172 (sendWrite :111)
FullSystem.tsx :221-281 (sendWrite :229)
crewScopeFetch.ts 1-79 (whole file): pageToken :5, crewScopeFetch :20-25, crewScopeRefusal :73-79
auth.py 31-72: the lock :52-53, no token :54-56, missing :66-69, invalid :71-72
system.py 384-615: shutdown :384, ack :544, ack-all :551, accept :558
T1 1-513, T2 1-524, T3 1-471 (whole files); T4 1-250
crewScopeFetch.test.ts 1-97 and crewScopeFetch.refusal.f9.test.ts 1-29 (whole files)
ui/tsconfig.json: lib ES2020, DOM, DOM.Iterable (Object.fromEntries over Headers)
ui/e2e/crew-session-live-refresh.spec.ts 194-221; ad1202-bridge-stations.spec.ts :83, :119
wc -c of the longest crew-scope text: 81
```

### Absence Verified (2026-12-23)

```
A1 CLAIM: no caller of the four routes outside the five sites
   RUN:   Grep "/api/notifications/|/api/system/shutdown|/ack-all|/accept`" in ui/src, excluding __tests__ and *.test.*
          (speech-hxi-f118 before BF-1116's build)
   FOUND: BridgePanel.tsx:375; BridgeNotifications.tsx:214, :221; BridgeSystem.tsx:107; FullSystem.tsx:225;
          threadApi.ts:106 (GET /context); store/types.ts:458 (a comment)
   RUN:   Grep "system/shutdown|/notifications/|token=" in desktop   FOUND: no matches
   RUN:   Grep "system/shutdown|notifications/|/ack-all|Redirect" in scripts, ui/public, src/probos/api.py and
          src/probos/routers/system.py
   FOUND: system.py only (the routes and their log lines)
   RUN:   Grep "api/system/shutdown|api/notifications|ack-all" in the repository, excluding prompts, docs, node_modules
          and dist; its hits in ui/e2e:
   FOUND: ad1202-bridge-stations.spec.ts:82-83; crew-session-live-refresh.spec.ts:198-212, :441, :481-482 (stubs and counts)
   HOLDS: yes
A2 CLAIM: the four routes declare no crew-scope dependency
   RUN:   Grep "require_crew_scope" in src/probos/routers/system.py   FOUND: :25 (the import), :500 (GET /context)
   HOLDS: yes
A3 CLAIM: no test or spec mocks crewScopeFetch.ts
   RUN:   Grep "crewScopeFetch['\"]" in ui/src and ui/e2e (*.ts, *.tsx)
   FOUND: 16 import lines and one describe title (crewScopeFetch.test.ts:23); no vi.mock line
   HOLDS: yes
A4 CLAIM: none of the four handlers redirects
   RUN:   Grep "system/shutdown|notifications/|/ack-all|Redirect" in src/probos/routers/system.py (A1's third run)
   FOUND: no line with Redirect
   HOLDS: yes
A5 CLAIM: the desktop shell adds no ?token= to the HXI's address
   RUN:   Grep "token=" in desktop   FOUND: no matches
   RUN:   Grep "loadURL|loadFile|search|token" in desktop/src (first 20 lines)
   FOUND: loadURL calls in index.ts; runtimeConfig.ts:44-46 rejects a runtime URL with a search or a hash
   HOLDS: yes
A6 CLAIM: BF-1118 is free
   RUN:   git log --all --format=%s | grep -c -E "BF-(111[89]|11[2-9][0-9]|1[2-9][0-9][0-9])"   FOUND: 0
   RUN:   git log --all --name-only --format= -- "prompts/bf-111*" "prompts/bf-112*" "prompts/bf-113*"   FOUND: up to bf-1116
   RUN:   Glob prompts/bf-11{17,18,19,2}*.md in every worktree under D:\ProbOS-worktrees and in D:\ProbOS
   FOUND: draft-main/prompts/bf-1117-federation-ingress-masks-peer-results.md only
   RUN:   gh issue list --state all --limit 4000 --json number,title, titles filtered for BF-109x and BF-11xx
   FOUND: BF-1117, BF-1106, BF-1105, BF-1096, BF-1094, BF-1093, BF-1092
   RUN:   gh issue view 2034 (body and comments), filtered for BF-1117 and above   FOUND: nothing
   RUN:   Grep "BF-1[1-9][0-9][0-9]" in docs/development/roadmap.md   FOUND: no matches
   RUN:   git branch --list -a "*bf-11*"   FOUND: up to fix/bf-1116-...
   HOLDS: yes (BF-1117 is the main lane's, #2238)
A7 CLAIM: a page's only source of notifications is its event socket
   RUN:   Grep "\bnotifications\b" in ui/src, excluding *.test.ts and *.test.tsx, over the tree
          65da6672e1da54a76082bd246d769b4cd8c331d4 (git rev-parse refs/review/bf1118-c1:ui/src)
   FOUND: three writes of the store's list: useStore.ts:1799 (null), :3480 (state_snapshot) and :4213 (notification,
          notification_ack, notification_snapshot), the last two inside handleEvent; no GET of /api/notifications
   RUN:   Grep "handleEvent\b" in the same tree, with the same exclusion
   FOUND: one production call, useWebSocket.ts:42; one test helper, ad1378Routes.ts:180
   READ:  useWebSocket.ts:10-11, :28 (the socket's address carries the page's token), :48-52 (a close keeps the list);
          api.py:420-423 and auth.py:88-108 (the socket is refused before it is served)
   HOLDS: yes
```

## Build notes

Written at M3 on 2026-12-23 (the host's local date; the clock times below are UTC) from the tree at `0d7eaeb0f` (the branch `fix/bf-1116-bridge-writes-show-the-vessels-answer-20261222`, on top of BF-1116's code `06f7f049b`; BF-1118's code is `25cacd519`; the last merge brought `origin/main` `4feda6493`, the merge of the main lane's pull request #2241, with nothing under `ui/`), the Builder's report and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (25 new test instances, all red on the base, in 3 existing test files: 10 in T1, 10 in T2 and 5 in T3; ten existing assertions in 4 test files loosened, their cases green before and after; 5 mutation rows, and BF-1116's 28 rerun); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-23 (wave 1b of the HXI queue; Opus 5.6), written against BF-1116's stage `final` over `d120cd426`. The build took three review rounds of the contract: round 1 returned `NOT READY` with two findings (P3, P4), round 2 `NOT READY` with two (P3, P4), both regressions of the round-1 repair and both prose, and round 3 `READY` with `Size findings: 0` and nothing to repair.

### What was built

- `14a3f78e1` BF-1118: the build prompt (the five Bridge writes send the page's crew-scope token, and a refusal by the crew-scope check shows the crew-scope words) (c0)
- `c52fe3007` BF-1118: the build prompt after review round 1 (where the crew-scope words can show, and the DECISIONS rule limited to non-OK answers) (c1)
- `a05c24a45` BF-1118: the build prompt after review round 2 (the condition for notification cards is the event socket's own check, and the evidence rows name a frozen tree) (c2, the candidate of round 3)
- `25cacd519` BF-1118: the five Bridge writes send the page's crew-scope token, and a refusal by the crew-scope check shows the crew-scope words (M1 and M2 together)
- `0d7eaeb0f` Merge `origin/main` (`4feda6493`) into the branch (clean; `ui/` is `25cacd519`'s)

The change's own files, `git diff --numstat 06f7f049b 25cacd519 -- ui`:

```
1	1	ui/src/components/approvals/__tests__/ApprovalsKeyboard.bf724.test.tsx
38	3	ui/src/components/bridge/FullSystem.test.tsx
46	7	ui/src/components/bridge/__tests__/BridgeNotifications.test.tsx
64	3	ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx
14	11	ui/src/components/bridge/bridgeWrites.ts
```

The code change is one file. `bridgeWrites.ts`: `sendWrite` calls `crewScopeFetch` (`utils/crewScopeFetch.ts`, imported only) instead of `fetch`: `Authorization: Bearer <t>` when the page address has a non-empty `?token=<t>`, none otherwise, and the request is `mode: 'same-origin'`, `redirect: 'error'`, `cache: 'no-store'`; the whole call, including a synchronous throw while the headers are built, sits inside the `catch` that gives `status: null`. Each of the four note functions, for an answer that is not OK, returns `crewScopeRefusal(status, body)` when that is not `null` (401 `missing_or_malformed_authorization`, 401 `invalid_token`, 403 `crew_scope_token_unavailable`, matched on status and code together) and otherwise BF-1116's text with the status. No call site, component, style or server file changes, and no new string. The four test files take the 25 new instances and loosen ten `init` pins to `expect.objectContaining(...)` on the path, the method and (T2, T3) the body; each of the five sites has one case that compares its whole `init`.

| File | At the base (BF-1116's `06f7f049b`, the working-tree CRLF form) | At `25cacd519` (the oracle's stage final) |
|---|---|---|
| `bridgeWrites.ts` | `07250B812066218E47ECB1BFDD4BB38219B7F7E9A3FCDB55B037D4328969AB4B` (6,928 bytes) | `4859EAD75960B63ECC7AD58A8A7F336688CE2C43BA57DCCA6DECCD312867052E` (7,417 bytes) |
| `BridgeNotifications.test.tsx` (T1) | `724BFEB8176A79FB41E8E3A002058C68DAF1CA9091232A5935605D1FBF2BE168` (28,180 bytes) | `2C8CDFDD1C76A371EDE6BDC5B1466EA389DD7E699724EAFEA7B9466F1FE7744F` (30,608 bytes) |
| `BridgeSystemComms.ad1202.test.tsx` (T2) | `F1A094FC69EC29F530CB6FA5BB6D50752BC85B6DF16B07451899A4693BFF0870` (26,593 bytes) | `04DCCB8210A1E748B11913649213652C1DECC99F337F8F27989ACDA851067610` (29,757 bytes) |
| `FullSystem.test.tsx` (T3) | `50D0DBB7B37651CE23081CA89DD62076756F3EC2690059D6702632BFDFED9694` (23,049 bytes) | `BA125C28BC2B04D9E72E44E29989F7D163EA99BC150FA73057D57E9186A5E820` (25,165 bytes) |
| `ApprovalsKeyboard.bf724.test.tsx` (T4) | `9E6A30B59867E29157C7E541B4518EEBD9DB8DAAA6A372EDB7449B48095AF822` | `DDEFEB5F296D214BC02E15247DB6EFD3D68DC2E811EF0A78C25D5025212473F7` (23,419 bytes) |

The five files equal the files the orchestrator's script emitted from the contract's blocks (`check_blocks_bf1116.py` patched for this contract: 6 production blocks, 13 test blocks and 0 new files, each SEARCH once, working-tree line endings, CRLF); the orchestrator compared the sha256 of every file after the Builder applied the blocks (all five equal, and again at the staged diff and at the commit). The type-check oracle (`tsc_oracle.ps1`, BF-1116's and this change's emitted files over `d120cd426`) exited 0 in 22 s before the build.

### Red first (M1) and the focused set (M2)

The guarded runs (`vitest_guarded.ps1`, one worker, a 1,024 MB cap, `--reporter=verbose`; each row is the run's summary line, read by the orchestrator from the saved logs in `%TEMP%\hxi-capped`):

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run M1 on the base (the orchestrator, `base-bf1118-m1`; BF-1116's final over `d120cd426` plus stage `tests`) | scratch tree | 4 | 25 failed, 151 passed (176) |
| Run M1 (the Builder, `m1-bf1118-red`; the production file at BF-1116's, M1's tests) | the branch at M1 | 4 | 25 failed, 151 passed (176) |
| Run A (the Builder, `m2-bf1118-runA`) | `25cacd519` | 12 | 290 passed (BF-1116's 265 + 25); 216 `not wrapped in act` lines, the same as BF-1116's |

The 25 red cases are exactly the 25 new instances (N-T1 x4, N-C1 x6 in T1; B-T1 x4, B-C1 x6 in T2; S-T1 x2, S-C1 x3 in T3); each passes its premise (one request, to the control's path) and fails at the assertion the contract's section 4 table names: the request cases at the `init` comparison (the base's has no `mode`, `redirect` or `cache`, and no `authorization` on a page opened with `?token=`), the refusal cases at the status text (the base shows `The vessel refused Mark read (401).`, or the same with another control or `(403)`). The other 151 cases of the four files are green on the base. In `bridgeWrites.ts` `await fetch(` occurs 0 times and `await crewScopeFetch(` once.

### Campaign of record

The orchestrator's runner `run_rows_spec.py` (not in the repository; a row counts as killed only when EVERY case id its cell names fails, the run is complete, its stderr log is found and no framework timeout occurred; the baseline needs exit 0), one guarded run of the killer's test file(s) per row, the file restored and hashed after each run, on a scratch tree holding the candidate's five files over BF-1116's code (11:29 to 11:41Z on 2026-12-23). **BF-1118's five rows** (6 runs; record `bf1118-campaign.json`): the BASE (T1, T2, T3) passed 157 of 157; R1 (`crewScopeFetch` back to `fetch`) failed 10 of 157 (N-T1 x4, B-T1 x4, S-T1 x2); R2 (Mark read's refusal line) 3 of 57, the three N-C1 instances of Mark read; R3 (Accept's) 3 of 57, the three of Accept; R4 (Mark all read's) 3 of 31; R5 (the shutdown note's) 6 of 100 (B-C1 x3 and S-C1 x3). **BF-1116's 28 rows rerun at this final** (29 runs; record `bf1116-at-1118-campaign.json`; its R10's `old` aimed at the changed line, as the contract's section 6 says; the contract's file with that one row swapped is the runner's input): the BASE passed 157 of 157 and every row was killed by every case its cell names: R1 1 of 57, R2 1 of 57, R3 4 of 57, R4 1 of 57, R5 1 of 57, R6 5 of 57, R7 1 of 57, R8 4 of 31, R9 1 of 31, R10 10 of 100, R11 5 of 157, R12 10 of 57, R13 28 of 57, R14 2 of 57, R15 2 of 57, R16 2 of 57, R17 1 of 31, R18 10 of 31, R19 1 of 31, R20 9 of 31, R21 1 of 31, R22 9 of 69, R23 1 of 69, R24 to R27 2 of 31 each (R27: B-R1 and B-R3) and R28 1 of 31 (B-R3). 0 restore failures in the 35 runs, and every run ended as expected.

### Type check, the whole UI suite and the browser

- `npx tsc -b` and the whole UI suite on the merged tree (`0d7eaeb0f`; its `ui/` tree is `25cacd519`'s): `npx tsc -b` through `tsc_guarded.ps1` (milestone `bf1116-1118-0d7eaeb0f`, 12:09Z): **exit 0** in 29.9 s (peak 1,390 MB). The whole UI suite through `run_suite_bf1089.ps1` (one worker, two shards, no gate running): **573 files, 6,923 tests passed and 1 skipped** (BF-1115's 6,861 plus BF-1116's 37 new cases and this change's 25; BF-1115's run had one skip too). Shard 1 (`hxi-b1116-1118-s1`, 11:43:34 to 11:55:32Z on 2026-12-23): 287 files and 3,594 tests in 716 s, peak tree 1,362 MB, runner exit 0; shard 2 (`hxi-b1116-1118-s2`, 11:55:35 to 12:05:51Z): 286 files and 3,329 tests, 1 skipped, in 614 s, peak 1,474 MB, runner exit 0. The live archive (`archive.db`, 61,440 bytes, modified 2026-12-19 09:41:45Z) was unchanged after each shard (`LIVE UNCHANGED: True`). The merge of `origin/main` (`4feda6493`) changed nothing under `ui/`, so the run stands for the branch's head; CI's `ui-tests` job runs the suite again on the pull request.
- **A real browser** (Chromium through Playwright against vite dev servers, every request answered inside the browser by the Authorization header it carries, base against candidate; 2026-12-23 11:24 to 11:30Z; records `live-bf1118-base.result.json` and `live-bf1118-candidate.result.json`): the contract's runs T (`/?token=tok-bf1118`), N (`/`), W (`/?token=stale`) and L (`/?token=tok-bf1118` with the vessel locked: 403 `crew_scope_token_unavailable`), each pressing Mark read, Accept, Mark all read, the Bridge's Shutdown (SHUTDOWN, then CONFIRM) and the System view's Shutdown. On the candidate every one of the 20 cells carries the header the contract names (`Bearer tok-bf1118`, none, `Bearer stale`, `Bearer tok-bf1118`), shows the text it names (in T BF-1116's, here the shutdown acceptance and no text for the other three; in N `The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.`; in W `The token in this page's address was refused. Nothing was sent.`; in L `The crew-scope token cannot be read on the vessel. Nothing was sent.`), has no `token=` in any request URL, and raised no page error. On BF-1116's final the same run N sends no header and shows `The vessel refused ... (401).` at every control. Run N at 390 and 1280 px: the crew-scope texts (81 characters) wrap to two lines (24 px for Mark all read and Shutdown, 26 px for Mark read; the Bridge's header 65 px with BF-1116's text, 77 px with this one), each fits its element (`scrollWidth` not above `clientWidth`) and the heading, Mark all read, Pin and Close stay on one line. A routed stub cannot show a gated route of a real vessel: the four routes are ungated today, and the refusal texts need the main lane's change.

### Review

Each round a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builder), by reading, and a candidate review of the built diff.

- **Round 1** (the whole candidate, 26 minutes): `NOT READY`, two findings. R1 (P3): a page opened without `?token=` on a vessel with a crew-scope token gets no notifications, because the vessel refuses its event socket (`auth.py:95-108`), so the live check's step 2 and the note for the desktop shell were false. R2 (P4): the DECISIONS sentence was not limited to non-OK answers. The Architect repaired it with 10 pairs.
- **Round 2** (the delta): `NOT READY`, two findings, both regressions of the repair and both prose: R1 (P3) the HTTP check strips the presented token and the socket check does not, so a configured token with a space at either end is matched by the socket while every request is refused (401 `invalid_token`): a general implication between the two checks was false; R2 (P4) an Absence row named a mutable work tree. The Architect repaired it with 5 pairs: the contract now states the socket's own condition and two examples of a page that has its cards while its writes are refused, and the Absence row names a frozen tree.
- **Round 3** (the delta of the five hunks): `READY`, `Size findings: 0`, nothing to repair; it confirmed that nothing else in the contract changed (one file, 6 insertions and 6 deletions between the candidates).
- **The built candidate** (the staged diff, about 10 minutes): `READY`, `Size findings: 0`, no finding; it traced the five sites through `crewScopeFetch`, the three answers against `auth.py:52-72`, the Playwright stubs and the BF-1116 seam, and read each of the 25 new cases as red with its production block reverted.

### Departures

None. The five files equal the oracle's stage final, and the Builder (a fresh `claude-sonnet-5.5` agent, in one delegation of about 6 minutes, with the host window open and no refused run) applied every block once and returned no finding against the contract or the tree.

### Findings recorded

- **Stated limits** (the contract's sections 9 and 12): a redirect makes the request reject (`redirect: 'error'`), so a control would show its no-answer text (none of the four handlers redirects); a token the browser cannot put in a header makes `crewScopeFetch` throw before the request, and the control shows its no-answer text; the page's own `?token=` in the address is #2034 F267; where the crew-scope words can show: a page's notifications come only from its event socket, which a vessel with a token refuses for a page with no token or a wrong one, so on such a page only the two Shutdown controls can show them.
- **For the main lane** (the server step of the contract's section 9 row 5 of BF-1116): the four routes can gain `Depends(require_crew_scope)` now; the note in section 11 step 7 is posted on #2173 after the merge.
