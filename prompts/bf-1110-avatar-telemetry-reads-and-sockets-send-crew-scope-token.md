# BF-1110 -- the avatar-telemetry reads carry the page's crew-scope token as a bearer, and the per-agent and fleet avatar-telemetry sockets carry it as `?token=` (#2034 F265)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22
**Status:** ready to build on `origin/main` `cc8f277e06453d134936004b88abfd95192d2faa` in its own branch (none of the files below is touched by BF-1107, BF-1108 or BF-1109, which are gated and merged as a batch beside it). Blocks are written against `origin/main` `cc8f277e06453d134936004b88abfd95192d2faa`; at `dee571bec` (the HXI batch) none of the six files below differs. If a blob differs at the build base, re-anchor mechanically; ask the Architect if a design point moves.
**Dependencies:** none in code. The main lane's later `Depends(require_crew_scope)` on `GET /api/agent/{agent_id}/avatar-telemetry/divergence-history` depends on this change.
**Estimated tests:** §4. 7 new cases (4 red, 3 green) in 1 new file. No existing assertion is rewritten.
**Save as:** `prompts/bf-1110-avatar-telemetry-reads-and-sockets-send-crew-scope-token.md`

## 0. Scope

**In scope (UI only):** #2034 F265.
- `GET /api/agent/{id}/avatar-telemetry` (already gated) and `GET /api/agent/{id}/avatar-telemetry/divergence-history` (ungated) send the page's token as a bearer.
- The sockets `/api/agent/{id}/avatar-telemetry-stream` and `/api/agent/avatar-telemetry/stream` (both already checked by `verify_ws_token`) carry it as `?token=`.
- The event socket's URL builder uses the same helper. Its behaviour does not change.

Files:
- production: `ui/src/utils/crewScopeFetch.ts`, `ui/src/hooks/useWebSocket.ts`, `ui/src/components/profile/SelfImageTab.tsx`, `ui/src/avatars/useFleetAvatarTelemetry.ts`;
- tests: one new file.

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `CognitiveCanvas.tsx`, `MeetingView.tsx`, `AgentProfilePanel.tsx`, `useStore.ts`, `useConsultedTrace.ts`;
- every test file not named in §4;
- #2034 F264, F266 to F272.

## 1. Problem (anchors in `cc8f277e0`)

1. **The reads send no token.**
   - `SelfImageTab.tsx:100` calls `fetch(`/api/agent/${agentId}/avatar-telemetry`)` with no init. The route declares `require_crew_scope` (`agents.py:1998-2002`), so on a token install it answers 401.
   - `:312` reads `divergence-history` the same way. That route declares no crew scope (`agents.py:2586-2591`), while its siblings do (`:1998-2002`, `:2027-2033`).
2. **The sockets carry no `?token=`.**
   - `SelfImageTab.tsx:137-138` and `useFleetAvatarTelemetry.ts:101-106` build `ws(s)://host/path` with no query.
   - `verify_ws_token` (`auth.py:88-110`) runs before `accept()` (`agents.py:2107-2108` before `:2128`; `:2363-2364` before `:2379`). Without the token it closes, which refuses the handshake: HTTP 403 under the ASGI spec, seen by the page as `onerror` and `onclose`, never `onopen`.
3. **What the Captain sees on a token install.**
   - The self-image tab falls back to its 2 s poll (`:192-201`). Each read is refused, and the amber line reads `telemetry error: Error: HTTP 401` (`:263-267`). The socket retries at most 10 times (`:202-216`).
   - The fleet socket retries 3 times and stops (`useFleetAvatarTelemetry.ts:7`, `:72-73`). Nothing visible changes: its map, `useStore.ts:2022-2045`, has no production reader.
4. **The rule already exists, but in only one place.** `buildEventWebSocketUrl` (`useWebSocket.ts:9-13`, AD-1133) adds `?token=`, URL-encoded, only when the page has a non-empty one, and only for `/ws/events`.

## 2. Solution (where another section restates a rule, this section governs)

1. **One socket-URL rule** in `crewScopeFetch.ts`:
   - `crewScopeSocketUrl(path, location = window.location)` returns `${wss: or ws:}//${host}${path}`, with `?token=${encodeURIComponent(t)}` only when the page's `?token=` is non-empty.
   - `pageToken` gains the same `location` parameter, defaulting to `window.location`, so `crewScopeFetch` is unchanged.
   - `path` has no query: all three callers pass a bare path.
2. **The three sockets use it.**
   - `SelfImageTab`: on every connect and reconnect, because the call sits inside `openWebSocket`.
   - `useFleetAvatarTelemetry`'s `deriveFleetUrl`: an explicit `url` option is still used as given.
   - `buildEventWebSocketUrl`: now one line; `useWebSocket.test.ts:64-73` pins it.
3. **The two reads go through `crewScopeFetch`.**
   - With `?token=t`: `Authorization: Bearer t`. Without it: no Authorization header.
   - `mode: 'same-origin'`, `redirect: 'error'` and `cache: 'no-store'` are added. Same-origin changes nothing for these relative URLs, and neither route redirects. `no-store` makes the polls skip the HTTP cache, and the browser may add `Pragma` and `Cache-Control: no-cache` request headers.
   - The handling of answers is unchanged: a refused telemetry read shows `telemetry error: Error: HTTP <status>`, and a refused history read is swallowed (`:327-330`).
4. **Without a page token,** every socket URL and both reads' URLs are byte-identical to today (A2, F2, A4, `useFleetAvatarTelemetry.test.ts:205-211`, `useWebSocket.test.ts:72`).
5. **No new log line.** `SelfImageTab.tsx:206-208` logs fixed text; the fleet hook logs nothing. The token reaches no `console` line of the app.
6. **Visible text:** none added or changed.

**Rejected:**
- `?token=` on the reads (AD-706a's fallback): more URLs carry the token, and the lane's form is the header.
- A copy of the rule at each site, or keeping `buildEventWebSocketUrl`'s copy: two or three copies of the encode-and-empty rule.
- The token in `Sec-WebSocket-Protocol`, a cookie, or a one-time socket ticket: each needs a server change (F267's territory).
- Crew-scope words for a refused read: `crewScopeRefusal`'s texts end "Nothing was sent.", which is false for a read (§9).

*Decided by the Architect within the delegated envelope:* the UI adds a token where the server already expects one. No server control changes.

## 3. The change

### 3.1 `ui/src/utils/crewScopeFetch.ts`

**CS-E1**
SEARCH:
```ts
/** The page's `?token=`, or `''` when it has none. */
export function pageToken(): string {
  return new URLSearchParams(window.location.search).get('token') ?? '';
}
```
REPLACE:
```ts
/** The page's `?token=`, or `''` when it has none. */
export function pageToken(location: Location = window.location): string {
  return new URLSearchParams(location.search).get('token') ?? '';
}

/** BF-1110 (#2034 F265): the same-origin socket URL for `path` (a path with no query). A browser socket cannot set
 *  `Authorization`, so the page's token, when there is one, rides URL-encoded as `?token=`, which `verify_ws_token`
 *  reads (`src/probos/routers/auth.py:88-110`). With no token the URL has no query. */
export function crewScopeSocketUrl(path: string, location: Location = window.location): string {
  const base = `${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}${path}`;
  const token = pageToken(location);
  return token ? `${base}?token=${encodeURIComponent(token)}` : base;
}
```

### 3.2 `ui/src/hooks/useWebSocket.ts`

**WS-E1**
SEARCH:
```ts
import { useEffect, useRef } from 'react';
import { useStore } from '../store/useStore';
import type { WSEvent } from '../store/types';
```
REPLACE:
```ts
import { useEffect, useRef } from 'react';
import { useStore } from '../store/useStore';
import type { WSEvent } from '../store/types';
import { crewScopeSocketUrl } from '../utils/crewScopeFetch';
```

**WS-E2**
SEARCH:
```ts
export function buildEventWebSocketUrl(location: Location = window.location): string {
  const base = `${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}/ws/events`;
  const token = new URLSearchParams(location.search).get('token');
  return token ? `${base}?token=${encodeURIComponent(token)}` : base;
}
```
REPLACE:
```ts
export function buildEventWebSocketUrl(location: Location = window.location): string {
  return crewScopeSocketUrl('/ws/events', location);
}
```

### 3.3 `ui/src/components/profile/SelfImageTab.tsx`

**SI-E1**
SEARCH:
```tsx
import { useEffect, useState } from 'react';

const AMBER = '#f0b060';
const DIM = '#666680';
```
REPLACE:
```tsx
import { useEffect, useState } from 'react';
import { crewScopeFetch, crewScopeSocketUrl } from '../../utils/crewScopeFetch';

const AMBER = '#f0b060';
const DIM = '#666680';
```

**SI-E2**
SEARCH:
```tsx
    const fetchOnce = () => {
      fetch(`/api/agent/${agentId}/avatar-telemetry`)
        .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
```
REPLACE:
```tsx
    const fetchOnce = () => {
      crewScopeFetch(`/api/agent/${agentId}/avatar-telemetry`)
        .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
```

**SI-E3**
SEARCH:
```tsx
      try {
        const wsProto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${wsProto}//${window.location.host}/api/agent/${agentId}/avatar-telemetry-stream`;
        ws = new WebSocket(wsUrl);
```
REPLACE:
```tsx
      try {
        // BF-1110 (#2034 F265): a socket cannot set Authorization, so the page's token rides as ?token=.
        const wsUrl = crewScopeSocketUrl(`/api/agent/${agentId}/avatar-telemetry-stream`);
        ws = new WebSocket(wsUrl);
```

**SI-E4**
SEARCH:
```tsx
    const fetchOnce = () => {
      fetch(`/api/agent/${agentId}/avatar-telemetry/divergence-history?limit=${HISTORY_LIMIT}`)
        .then((r) => {
```
REPLACE:
```tsx
    const fetchOnce = () => {
      crewScopeFetch(`/api/agent/${agentId}/avatar-telemetry/divergence-history?limit=${HISTORY_LIMIT}`)
        .then((r) => {
```

### 3.4 `ui/src/avatars/useFleetAvatarTelemetry.ts`

**FT-E1**
SEARCH:
```ts
import { useEffect, useLayoutEffect, useRef } from "react";

const RECONNECT_DELAYS_MS = [250, 500, 1000] as const;
```
REPLACE:
```ts
import { useEffect, useLayoutEffect, useRef } from "react";

import { crewScopeSocketUrl } from "../utils/crewScopeFetch";

const RECONNECT_DELAYS_MS = [250, 500, 1000] as const;
```

**FT-E2**
SEARCH:
```ts
function deriveFleetUrl(): string {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  // AD-722b-4 (revised pass-2 2026-05-14): full path resolves under the
  // ``agents`` router prefix ``/api/agent`` (src/probos/routers/agents.py:30).
  return `${proto}//${window.location.host}/api/agent/avatar-telemetry/stream`;
}
```
REPLACE:
```ts
function deriveFleetUrl(): string {
  // AD-722b-4 (revised pass-2 2026-05-14): full path resolves under the
  // ``agents`` router prefix ``/api/agent`` (src/probos/routers/agents.py:30).
  // BF-1110 (#2034 F265): the page's crew-scope token, when there is one, rides as ``?token=``.
  return crewScopeSocketUrl("/api/agent/avatar-telemetry/stream");
}
```

## 4. Tests

**Test files (keys).** A block whose id begins with this key is a test block:

| Test file |
|---|
| TA `ui/src/__tests__/avatarTelemetry.crewScope.f265.test.tsx` |

- **TA** is new and written whole. It uses the real `SelfImageTab`, `useFleetAvatarTelemetry` and `crewScopeFetch`; `fetch` and the `WebSocket` constructor are the only doubles.
- **State after a failed assertion:**
  - No case holds a deferred request: every fetch is answered at once.
  - The `afterEach` runs `cleanup()` (unmounting closes each fake socket and clears the tab's timers), then `vi.unstubAllGlobals()`, then restores the page address to `/`. It also runs after a failure.
- **The token.** The page carries `?token=tok%20f265%26x`, so `pageToken()` reads `tok f265&x`. The socket URL must carry it encoded again, which is what checks `encodeURIComponent`.

| Case | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|
| A1 | red | the per-agent socket URL is `<origin>/api/agent/agent-f265/avatar-telemetry-stream`, expected `…?token=tok%20f265%26x` (premise: one socket) |
| A2 | green | (guard: with `?other=1&token=` the per-agent URL has no query) |
| F1 | red | the fleet socket URL is `<origin>/api/agent/avatar-telemetry/stream`, expected `…?token=tok%20f265%26x` (premise: one socket) |
| F2 | green | (guard: with `?other=1&token=` the fleet URL has no query) |
| A3 | red | the telemetry read's `Authorization` is `null`, expected `Bearer tok f265&x` (premise: at least one telemetry read) |
| A4 | green | (guard: no token: neither read carries Authorization, and the refused read shows `telemetry error: Error: HTTP 401`) |
| A5 | red | the history read's `Authorization` is `null`, expected `Bearer tok f265&x` (premise: at least one history read) |

Totals: 7 new cases (4 red, 3 green).

**TA (new file `ui/src/__tests__/avatarTelemetry.crewScope.f265.test.tsx`):**
```tsx
/** BF-1110 (#2034 F265): the avatar-telemetry reads carry the page's crew-scope token as a bearer, and the per-agent
 *  and fleet avatar-telemetry sockets carry it, URL-encoded, as `?token=`. Real SelfImageTab, useFleetAvatarTelemetry
 *  and crewScopeFetch; fetch and the WebSocket constructor are the only doubles. */
import { cleanup, render, renderHook, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { SelfImageTab } from '../components/profile/SelfImageTab';
import { useFleetAvatarTelemetry } from '../avatars/useFleetAvatarTelemetry';

const AGENT = 'agent-f265';
const TOKEN = 'tok f265&x';
/** `TOKEN` as the page address and the socket URL carry it. */
const ENCODED = 'tok%20f265%26x';
const TELEMETRY = `/api/agent/${AGENT}/avatar-telemetry`;
const HISTORY = `/api/agent/${AGENT}/avatar-telemetry/divergence-history?limit=20`;
const SNAPSHOT = {
  agent_id: AGENT, expression_resting: null,
  current_signals: { trust_delta: 0, load: 0, working_state: 'idle', tier3_alert: false },
  mouth_active: false, applied_modulation: null, dsl_summary: null, last_observed_at: 0, degraded_reasons: [],
};

type Call = { url: string; init: RequestInit | undefined };
/** Every fetch of the current case, in order. */
const calls: Call[] = [];

class FakeSocket {
  static urls: string[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: (() => void) | null = null;
  closed = false;
  constructor(public readonly url: string) {
    FakeSocket.urls.push(url);
  }
  close(): void {
    this.closed = true;
  }
}

function answer(status: number, body: unknown): Response {
  return { ok: status >= 200 && status < 300, status, json: () => Promise.resolve(body) } as unknown as Response;
}

/** The page's socket origin, derived as the code derives it. */
function socketOrigin(): string {
  return `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}`;
}

function readsOf(url: string): Call[] {
  return calls.filter((call) => call.url === url);
}

function authorizationOf(call: Call): string | null {
  return new Headers(call.init?.headers).get('authorization');
}

/** The tab with no WebSocket constructor: it falls back to its telemetry read at once (`SelfImageTab.tsx:218-221`). */
function renderPolling(): void {
  vi.stubGlobal('WebSocket', undefined);
  render(<SelfImageTab agentId={AGENT} isActive={true} />);
}

/** The tab with a socket that never opens. */
function renderSocket(): void {
  vi.stubGlobal('WebSocket', FakeSocket);
  render(<SelfImageTab agentId={AGENT} isActive={true} />);
}

function renderFleet(): void {
  vi.stubGlobal('WebSocket', FakeSocket);
  renderHook(() => useFleetAvatarTelemetry({ onFrame: vi.fn() }));
}

beforeEach(() => {
  calls.length = 0;
  FakeSocket.urls = [];
  // A token install: the telemetry read needs the bearer. The history route declares no crew scope
  // (agents.py:2586-2591); it answers 503 here, so its panel hides.
  vi.stubGlobal('fetch', vi.fn((input: string, init?: RequestInit) => {
    const call = { url: input, init };
    calls.push(call);
    if (input === HISTORY) return Promise.resolve(answer(503, { detail: 'divergence_detection_disabled' }));
    return Promise.resolve(authorizationOf(call) === `Bearer ${TOKEN}`
      ? answer(200, SNAPSHOT)
      : answer(401, { detail: 'missing_or_malformed_authorization' }));
  }));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState({}, '', '/');
});

describe('BF-1110 the avatar-telemetry sockets carry the page token as ?token=', () => {
  it('A1 the per-agent socket carries the page token, URL-encoded', () => {
    window.history.replaceState({}, '', `/?token=${ENCODED}`);
    renderSocket();
    expect(FakeSocket.urls).toHaveLength(1);
    expect(FakeSocket.urls[0]).toBe(`${socketOrigin()}/api/agent/${AGENT}/avatar-telemetry-stream?token=${ENCODED}`);
  });

  it('A2 with an empty page token the per-agent socket URL has no query, as today', () => {
    window.history.replaceState({}, '', '/?other=1&token=');
    renderSocket();
    expect(FakeSocket.urls).toHaveLength(1);
    expect(FakeSocket.urls[0]).toBe(`${socketOrigin()}/api/agent/${AGENT}/avatar-telemetry-stream`);
  });

  it('F1 the fleet socket carries the page token, URL-encoded', () => {
    window.history.replaceState({}, '', `/?token=${ENCODED}`);
    renderFleet();
    expect(FakeSocket.urls).toHaveLength(1);
    expect(FakeSocket.urls[0]).toBe(`${socketOrigin()}/api/agent/avatar-telemetry/stream?token=${ENCODED}`);
  });

  it('F2 with an empty page token the fleet socket URL has no query, as today', () => {
    window.history.replaceState({}, '', '/?other=1&token=');
    renderFleet();
    expect(FakeSocket.urls).toHaveLength(1);
    expect(FakeSocket.urls[0]).toBe(`${socketOrigin()}/api/agent/avatar-telemetry/stream`);
  });
});

describe('BF-1110 the avatar-telemetry reads carry the page token as a bearer', () => {
  it('A3 the telemetry read carries the bearer, same-origin, without redirects or cache, and the tab shows no error', async () => {
    window.history.replaceState({}, '', `/?token=${ENCODED}`);
    renderPolling();
    expect(readsOf(TELEMETRY).length).toBeGreaterThan(0);
    const [read] = readsOf(TELEMETRY);
    expect(authorizationOf(read)).toBe(`Bearer ${TOKEN}`);
    expect(read.init).toMatchObject({ mode: 'same-origin', redirect: 'error', cache: 'no-store' });
    // The history panel mounts only after the first telemetry answer is rendered.
    await waitFor(() => expect(readsOf(HISTORY).length).toBeGreaterThan(0));
    expect(screen.queryByTestId('self-image-error')).toBeNull();
  });

  it('A4 with no page token neither read carries Authorization, and the refused read shows the same line as before', async () => {
    renderPolling();
    expect(readsOf(TELEMETRY).length).toBeGreaterThan(0);
    expect(authorizationOf(readsOf(TELEMETRY)[0])).toBeNull();
    await waitFor(() => expect(readsOf(HISTORY).length).toBeGreaterThan(0));
    expect(authorizationOf(readsOf(HISTORY)[0])).toBeNull();
    expect(screen.getByTestId('self-image-error').textContent).toBe('telemetry error: Error: HTTP 401');
  });

  it('A5 the divergence-history read carries the bearer', async () => {
    window.history.replaceState({}, '', `/?token=${ENCODED}`);
    renderPolling();
    await waitFor(() => expect(readsOf(HISTORY).length).toBeGreaterThan(0));
    expect(authorizationOf(readsOf(HISTORY)[0])).toBe(`Bearer ${TOKEN}`);
  });
});
```

## 5. Enumeration (for the reviewer)

- **UI paths to the four routes** (Absence 1): `SelfImageTab.tsx:100` (read), `:137-139` (per-agent socket), `:312` (history read), `useFleetAvatarTelemetry.ts:101-106` (fleet socket). No UI caller of `/avatar-telemetry/history` (Absence 2).
- **Consumers** (Absence 3): `<SelfImageTab` at `AgentProfilePanel.tsx:891` only. The fleet hook at `CognitiveCanvas.tsx:89` and `MeetingView.tsx:306`. The store map those frames fill has no production reader (Absence 4).
- **Socket constructors** (Absence 5): `useFleetAvatarTelemetry.ts:42`, `SelfImageTab.tsx:139`, `useWebSocket.ts:29`. Server checks: `api.py:421`, `agents.py:2107`, `:2363`.
- **`pageToken` callers** (Absence 6): `crewScopeFetch.ts:13`; `crewScopeFetch.test.ts:34`, `:66`. `useConsultedTrace.ts:78` is a separate local function.
- **Tests that read these URLs or inits** (Absence 7):
  - `useFleetAvatarTelemetry.test.ts:205-211` (the derived URL without a token; stays green);
  - `useWebSocket.test.ts:64-73` (exact; stays green);
  - `SelfImageTab.test.tsx:67-68`, `:84-85` and `SelfImageTab.diffFrame.test.tsx:65` read only fetch's first argument. No test asserts the per-agent socket URL.
- **Mocks** (Absence 8): `SelfImageTab` is mocked in 15 test files and the fleet hook in 5. `useWebSocket` is mocked whole in 9; none of those 9 calls `buildEventWebSocketUrl`. `crewScopeFetch` is never mocked.
- **Readers as text** (Absence 9): no `?raw` import or `readFileSync` of the four production files. `singleEntry.guard.ad1308.test.ts:9-11` globs every production file for `open*` names (`:17-18`), which §3 does not write. Outside `ui/src`, `tests/test_ad1378_s2_routes.py:418`, `:427`, `:1705` name `crewScopeFetch` in docstrings only, and `ui/e2e/ad1308s3e-closing.spec.ts:237` names `useWebSocket.ts` in a comment.
- **E2E** (Absence 10): `_helpers.ts:310`, `conversation-viewport.spec.ts:309` and `meeting-avatars.spec.ts:24` match the fleet socket by `pathname`, so a query does not change them.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in its file at stage `final`.
- The baseline passes first, and the file is restored after every row.
- Each row runs only its killer's test file.
- Record the base tree and the sha256 of each mutated file: this is the campaign of record.

**Files:** `csf` = `crewScopeFetch.ts`; `uws` = `useWebSocket.ts`; `sit` = `SelfImageTab.tsx`; `uft` = `useFleetAvatarTelemetry.ts`. `UW` = `src/hooks/useWebSocket.test.ts` ("AD-1133 useWebSocket copies only a non-empty page token into the existing socket URL").

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| R1 | csf | `  return new URLSearchParams(location.search).get('token') ?? '';` | `  return new URLSearchParams(window.location.search).get('token') ?? '';` | UW |
| R2 | csf | ``  return token ? `${base}?token=${encodeURIComponent(token)}` : base;`` | ``  return token ? `${base}?token=${token}` : base;`` | A1 |
| R3 | csf | ``  return token ? `${base}?token=${encodeURIComponent(token)}` : base;`` | `  return base;` | A1 |
| R4 | csf | ``  const base = `${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}${path}`;`` | ``  const base = `ws://${location.host}${path}`;`` | UW |
| R5 | uws | `  return crewScopeSocketUrl('/ws/events', location);` | `  return crewScopeSocketUrl('/ws/events');` | UW |
| R6 | sit | ``        const wsUrl = crewScopeSocketUrl(`/api/agent/${agentId}/avatar-telemetry-stream`);`` | ``        const wsUrl = `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/api/agent/${agentId}/avatar-telemetry-stream`;`` | A1 |
| R7 | sit | ``      crewScopeFetch(`/api/agent/${agentId}/avatar-telemetry`)`` | ``      fetch(`/api/agent/${agentId}/avatar-telemetry`)`` | A3 |
| R8 | sit | ``      crewScopeFetch(`/api/agent/${agentId}/avatar-telemetry/divergence-history?limit=${HISTORY_LIMIT}`)`` | ``      fetch(`/api/agent/${agentId}/avatar-telemetry/divergence-history?limit=${HISTORY_LIMIT}`)`` | A5 |
| R9 | uft | `  return crewScopeSocketUrl("/api/agent/avatar-telemetry/stream");` | ``  return `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}/api/agent/avatar-telemetry/stream`;`` | F1 |

- Totals: 9 rows (4 `csf`, 1 `uws`, 3 `sit`, 1 `uft`).
- R2 and R3 mutate the same line from stage `final`, so they do not interact.
- The R7 `old` does not occur inside the R8 line: after `avatar-telemetry` the R8 line has `/`, not a backtick.
- **No row for these lines:** the imports, because a missing import fails every case of its file at load. R6 and R9 leave an import unused, which vitest does not type-check.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB; never `ConsultedEvidence.test.tsx` or `IntentSurface.bf812.test.tsx`)

**Run M1 (1 file):** `src/__tests__/avatarTelemetry.crewScope.f265.test.tsx`.

**Run A (8 files):**
- `src/__tests__/avatarTelemetry.crewScope.f265.test.tsx`
- `src/__tests__/SelfImageTab.test.tsx`
- `src/__tests__/SelfImageTab.diffFrame.test.tsx`
- `src/__tests__/SelfImageTab.divergenceHistory.test.tsx`
- `src/__tests__/useFleetAvatarTelemetry.test.ts`
- `src/__tests__/CognitiveCanvas.fleetHook.test.tsx`
- `src/hooks/useWebSocket.test.ts`
- `src/utils/__tests__/crewScopeFetch.test.ts`

**Run B (1 file):** `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`.

The `MeetingView*` tests and the 15 files that mock `SelfImageTab` replace the changed module, so the change cannot reach them; they run in M3's whole suite. No `tsc` while a gate runs.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's, then §3's | From the saved prompt, on the base: write TA (stage `tests`). Then apply CS-E1, WS-E1, WS-E2, SI-E1 to SI-E4, FT-E1, FT-E2 (stage `final`). Each SEARCH must match exactly once on the working-tree (CRLF) form, and each §6 `old` once in stage `final`. Type-check the emitted files in a scratch tree (`tsc_oracle.ps1`) before M1. | the base tree; the sha256 of the five files per stage |
| M1 | Builder | TA | Write it on the base; run Run M1. §4's table must hold: 4 red at the named assertions, 3 green. Any departure is a hard stop. | each case's result and first failing assertion; TA's sha256 against stage `tests` |
| M2 | Builder | CS-E1, WS-E1, WS-E2, SI-E1 to SI-E4, FT-E1, FT-E2 | Runs A and B: all green | each run's counts and warning lines; the four production files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 (the runner's dry run first) | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - No `git stash`; stage by path.
  - A red case that fails at its premise, rather than at the assertion §4 names, is a harness finding for the Architect: stop and report it. The premises: A1 and F1, one socket; A3, at least one telemetry read; A5, at least one history read.
- **Reruns:** if a mutated file's sha256 changes after the campaign, rerun that file's rows. If TA or `useWebSocket.test.ts` changes, rerun the rows they kill. If a review round changes a block, emit the oracle again before the Builder applies it.

## 8. What does not change

- **The routes and the server.** The main lane decides whether `divergence-history` gains `Depends(require_crew_scope)` (§11 step 6). Today it ignores the header.
- **What each consumer does with an answer:**
  - the telemetry line `telemetry error: <error>` (`SelfImageTab.tsx:263-267`);
  - the history panel's silent degrade and its 503 auto-hide (`:314-330`);
  - the poll fallback and the 10-attempt reconnect (`:192-216`);
  - the fleet hook's 3 retries (`useFleetAvatarTelemetry.ts:7`, `:66-79`);
  - an explicit `url` option of the fleet hook, used as given.
- **The event socket's URL**, for every page address (`useWebSocket.test.ts:64-73`).
- **`crewScopeFetch`, `jsonPost` and `crewScopeRefusal`.** `pageToken()` with no argument behaves as before.
- **Visible text:** none.

## 9. Follow-ups

**Settled here:** #2034 F265, the UI half: both reads and both sockets.

**Considered, deferred (the orchestrator files each on #2034 after the merge, after a duplicate search):**
- **The self-image tab polls a refused read without end.** The GET runs every 2 s (`SelfImageTab.tsx:113-119`) and the history every 5 s (`:333-334`) while the tab is open, and the line shows a raw `HTTP 401`. Proposal: stop on a 401 or 403 and name the crew-scope refusal in words that do not say "Nothing was sent.".
- **`useConsultedTrace.ts:78` keeps its own `pageToken`.** Consolidate it with `crewScopeFetch.ts` when that file is next touched.
- **F267's design must cover the three sockets,** which cannot carry an `Authorization` header (a cookie or a one-time ticket would need server work).

**Stated limits (not deferred):**
- The socket URL with its token shows in the developer tools, and a browser may print it on a failed handshake. The page address already carries the token, as does the event socket since AD-1133 (F267).
- A token that holds a `+` in the page address reads as a space (form decoding), as for every other `?token=` reader.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1110 (#2034 F265), UI only. `SelfImageTab.tsx`'s two reads (`/api/agent/{id}/avatar-telemetry` and `…/divergence-history`) go through `crewScopeFetch`. Its per-agent socket and `useFleetAvatarTelemetry.ts`'s fleet socket build their URL with the new `crewScopeSocketUrl` (`crewScopeFetch.ts`), and so does `buildEventWebSocketUrl` (`useWebSocket.ts`). Contract: `prompts/bf-1110-avatar-telemetry-reads-and-sockets-send-crew-scope-token.md`, section 2.
>
> **Verify these properties:**
> 1. Each read carries `Authorization: Bearer <t>` exactly when the page address has a non-empty `?token=<t>`; otherwise no Authorization header. URLs are as today (A3, A4, A5).
> 2. Each socket URL is `ws(s)://host/path?token=<encodeURIComponent(t)>` exactly when the page has a non-empty token, and byte-identical to today otherwise (A1, A2, F1, F2, `useFleetAvatarTelemetry.test.ts:205-211`).
> 3. `buildEventWebSocketUrl` returns the same string as before for every `Location` (`useWebSocket.test.ts:64-73`). `pageToken()` with no argument is unchanged.
> 4. No new log line, and no existing log line, contains a URL or the token.
> 5. Every consumer's handling of answers and closes is unchanged (§8).
> 6. Each new case asserts its premise first, and its title starts with its case id. The `afterEach` unmounts, unstubs and restores `/`.
> 7. The comments added in §3 state only what the code does.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; in this order)

**Before step 3:** `grep -c -F "### BF-1110 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's results, the run counts, the campaign of record, §12's browser run and any departures.
2. **`PROGRESS.md`:** a new top entry dated with the host's local date. The heading's first 120 characters must not contain the word `open`. The heading: `**BF-1110 (<date>), #2034 F265 -- the avatar-telemetry reads carry the page's crew-scope token as a bearer, and the two avatar-telemetry sockets carry it as ?token=.**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; the Captain rebuilds `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - **The Captain sees** (§12);
   - "the UI half of F265; whether `divergence-history` gains `Depends(require_crew_scope)` is the main lane's";
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1110 -- the avatar-telemetry reads and sockets send the page's crew-scope token (`<date>`, #2034 F265)
   - **The rule.** GET /api/agent/{id}/avatar-telemetry and its divergence-history go through crewScopeFetch: Authorization: Bearer <t> when the page address has ?token=<t>, no header otherwise. Every socket URL is built by crewScopeSocketUrl (crewScopeFetch.ts): ws(s)://host/path, plus ?token=<encodeURIComponent(t)> only when the page has a non-empty token. A browser socket cannot set a header, and verify_ws_token reads the query. The per-agent and fleet avatar-telemetry sockets and the event socket share it.
   - **Why.** #2034 F265: on a token install the read was refused (401) and both sockets were refused before accept, so the self-image tab showed only an error line.
   - **Not covered.** divergence-history's crew-scope dependency (main lane); the endless poll of a refused read (deferred); the page's own ?token= (F267).
   - **Rejected.** ?token= on the reads; a copy of the rule per socket; a token subprotocol, cookie or ticket (server work); crew-scope words for a refused read.
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`:** no row. The change is UI plumbing; no row was examined.
6. **#2034, after the merge (the orchestrator owns GitHub; #2034 stays open).**
   - Post: `UI half of F265 done by BF-1110 in pull request #<n> (merge commit <sha>, <date>): the avatar-telemetry reads send the bearer and the per-agent and fleet sockets send ?token=. Contract: prompts/bf-1110-avatar-telemetry-reads-and-sockets-send-crew-scope-token.md.`
   - Post this for the main lane, filled in:

     > HXI lane. BF-1110 is merged (PR #<n>, merge commit <sha>). **What the UI sends:** `GET /api/agent/{id}/avatar-telemetry` and `GET /api/agent/{id}/avatar-telemetry/divergence-history?limit=20` (`SelfImageTab.tsx`) send `Authorization: Bearer <t>` when the HXI page address carries `?token=<t>`, and no Authorization header otherwise. The requests are same-origin, with `redirect: 'error'` and `cache: 'no-store'`, and no `?token=` on the URL. The sockets `/api/agent/{id}/avatar-telemetry-stream` and `/api/agent/avatar-telemetry/stream` (and `/ws/events`, unchanged) carry `?token=<URL-encoded t>` as their only query, and none when the page has none. **What it expects:** sockets: keep refusing *before* `accept()` (`verify_ws_token`). A socket accepted and then closed would reset the self-image tab's reconnect counter on each open (`SelfImageTab.tsx:155`), and the tab would reconnect every second without end. Reads: a non-OK telemetry read shows `telemetry error: Error: HTTP <status>`; a 503 from divergence-history hides its panel; any other non-OK there leaves "loading…" with no error. **Before gating divergence-history:** (1) this merge plus a rebuilt `ui/dist` (an old dist sends no header); (2) accept that a refused history read is silent under the telemetry error line, which already names the 401; (3) check the backend tests that read the route with a token configured; (4) the desktop shell opens the HXI without `?token=`, so name it in your PR. **Order:** this merge first, then the dependency, at any later time. **Without a token configured:** a pass-through, except BF-908's lock (403 while the keyring cannot be read; sockets refused too). **Today** the route ignores the header.
   - File §9's three deferrals as new items, numbered after #2034's highest item id, after a duplicate search.
7. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
8. **One documents commit,** staged by path. Verify that `gen_ad_ledger.py --check` exits 0 and that `grep -c -F "### BF-1110 -- " DECISIONS.md` prints 1.

## 12. PR text rules and the live check

**Title:** `HXI avatar telemetry: the self-image reads and the two avatar-telemetry sockets carry the crew-scope token from the page address` (no `AD-` or `BF-`, and none of close, fix or resolve).

**Body:**
- UI only. The Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- Decided by the Architect: both reads go through `crewScopeFetch`; every socket URL is built by `crewScopeSocketUrl` (section 2).
- The order of work: the UI half of #2034 F265. The main lane decides whether `divergence-history` gains the dependency, after this merges.
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check below.
- Follow-ups: section 9.
- `Refs #2034`, with no closing word. It closes no issue.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers.

**Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing. Run the same pattern over the title and the body.

**What a person can observe:**
- On a vessel with a crew-scope token configured, opened with the token: the self-image tab shows live telemetry instead of `telemetry error: Error: HTTP 401`.
- Opened without the token: as before.
- The canvas and meeting avatars look the same either way: nothing reads the fleet frames yet.
- On a vessel without a token: only the socket URLs and the request headers differ.

**The live check (the Captain's actions, after the merge; optional).**

Prerequisites, all of them:
1. In `D:\ProbOS`, pull `main`, run `cd ui; npm run build`, then hard-refresh the HXI (Ctrl+Shift+R). No vessel restart.
2. Chrome or Edge, with developer tools (F12) open on the Network tab, filtered by `telemetry`.

Steps:
1. Open the HXI with `?token=<the vessel's crew-scope token>` added to its address (if the vessel has none, use `tok-f265`). Open a crew member's profile, then its Self-image tab. Expected:
   - a WebSocket row `avatar-telemetry-stream?token=<what you typed>`;
   - a `divergence-history?limit=20` row about every 5 s whose request headers include `Authorization: Bearer <what you typed>`;
   - telemetry panels with no `telemetry error` line.
2. Close the profile so the main view with the canvas shows. Expected: a WebSocket row `avatar-telemetry/stream?token=<what you typed>`.
3. Open the HXI without `?token=` and repeat steps 1 and 2. Expected: no `?token=` on the socket rows and no `Authorization` on `divergence-history`. On a vessel with a token configured, the tab shows `telemetry error: Error: HTTP 401`, as before.
4. Paste what each step showed on #2034, labelled by step.

| Result | Decision |
|---|---|
| Steps 1 to 3 as expected | the change works as section 2 says; acceptance is section 13 |
| Step 1 or 2: no `?token=` or no header with `?token=` in the address | defect |
| Step 3: a `?token=` or an `Authorization` header | defect |
| Step 1 on a token install: the error line remains | defect, unless the token typed is wrong |
| Any step: no rows | check the vessel first |

**What the Captain cannot see:** the token encoding (A1, F1), and the fleet frames, because nothing renders them.

**Without the Captain:** the orchestrator can run Playwright against the worktree on the vite dev server (`npx vite --host 127.0.0.1 --port <a free port>`, where `window.__store` exists). Use the stubs of BF-1102's section 12 recipe (`prompts/bf-1102-dm-posts-send-crew-scope-token.md`), plus:
- `GET **/api/agent/*/profile` answers a valid profile with `isCrew: true` (`AgentProfilePanel.tsx:194-201`);
- `GET **/api/agent/*/avatar-telemetry/divergence-history*` records the `authorization` header and answers 503;
- `page.routeWebSocket(/avatar-telemetry/, socket => …)` records `socket.url()`. For the per-agent socket with `token=tok-f265` in its query, it sends one snapshot frame (`{type: 'snapshot', …}` with `current_signals.working_state: 'responding'`).

Setup: after dismissing the welcome overlay, call `__store.getState().openAgentProfile(<crew id>)`, then click the `Self-image` tab (`AgentProfilePanel.tsx:42`). Assertions:
1. Opened with `?token=tok-f265`: both socket URLs end `?token=tok-f265`; the history read carries `Bearer tok-f265`; the tab shows the frame's `responding` state.
2. Opened without a token: neither socket URL has a query; the history read has no `authorization`.

A routed socket is answered inside the browser, so it cannot reproduce the vessel's refusal before accept. A4 covers the refused read in jsdom. No layout measurement: no visible text changes.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists the four production files, TA, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
3. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1110 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [ASGI HTTP and WebSocket spec](https://asgi.readthedocs.io/en/latest/specs/www.html), `websocket.close`: a close before accept must answer HTTP 403 and may show in browsers as 1006. **Absorbed:** the page sees `onerror` and `onclose` but never `onopen`, so the per-agent reconnect counter (`SelfImageTab.tsx:155`) never resets and stays bounded at 10. §11 asks the main lane to keep the rejection before accept.
- The browser `WebSocket` constructor takes only a URL and subprotocols, with no header API, hence `?token=` (AD-722b-1, AD-1133). A bearer carried in a subprotocol (Kubernetes' API server accepts one) was **considered and rejected:** it needs a server change.
- [OWASP, information exposure through query strings](https://owasp.org/www-community/vulnerabilities/Information_exposure_through_query_strings_in_url), as cited in BF-1102 §14. **Considered, unchanged in kind:** the sockets cannot use a header, the event socket already does this, and the page address holds the token (F267).
- [uvicorn #1385](https://github-redirect.dependabot.com/encode/uvicorn/issues/1385): WebSocket handshake log lines include the query string. **Checked:** the vessel runs uvicorn at `log_level="warning"` (`__main__.py:1023-1025`), which drops those INFO lines. The installed version's line was not confirmed: Grep under the venv's uvicorn websockets folder found no match.
- [Fetch standard](https://fetch.spec.whatwg.org/#http-network-or-cache-fetch): `no-store` may add `Pragma` and `Cache-Control: no-cache` request headers; no stub matches on them.
- Internal: AD-722b-1 (`verify_ws_token`), AD-706a (the query fallback), AD-722b-6 (the reconnect machine), AD-1133 (`buildEventWebSocketUrl`), BF-1102 (`crewScopeFetch`), BF-1108 (read handling unchanged on a refusal).
- `docs/research/reference-projects.md`: not examined (UI plumbing; date used 2026-12-22).
- Blind spots settled:
  - the third socket and its existing rule, now shared;
  - an empty `?token=` (A2, F2);
  - a token that needs encoding (A1, F1);
  - reconnect loops on a refused socket (bounded: 10 and 3);
  - the fleet map has no reader (nothing visible changes);
  - the history panel mounts only after the first telemetry answer (A3, A4, A5 wait for it);
  - a socket accepted and then closed would loop (§11).

## 15. Verified Against Codebase (2026-12-22 at `cc8f277e06453d134936004b88abfd95192d2faa`; read at `dee571bece9893fa95cd204463e4fbe832648f49`)

```
git rev-parse HEAD   dee571bece9893fa95cd204463e4fbe832648f49
git ls-tree HEAD
  fc15585c786307791c69faef121607b839489251 ui/src/components/profile/SelfImageTab.tsx
  1fc4c9361ed54c6b1b0d2feeb86968d42301211e ui/src/avatars/useFleetAvatarTelemetry.ts
  e1a5550d4f95c19b17756ff3cd37a48cb1e4157c ui/src/utils/crewScopeFetch.ts
  e47178d9721a7ab10279c3f48a6465982b7ab978 ui/src/hooks/useWebSocket.ts
  fb4b8492d492443523dcdcbafe7928f6df338537 ui/src/__tests__/useFleetAvatarTelemetry.test.ts
  b5bbe7120ec97fad6ba4c6d82622111081b2cd76 ui/src/hooks/useWebSocket.test.ts
git diff --stat cc8f277e0 HEAD -- SelfImageTab.tsx ui/src/avatars ui/src/utils ui/src/hooks ui/src/__tests__   (no output)
git diff --stat cc8f277e0 HEAD -- ui/src   14 files: conversationController, speechRecognitionArbiter, ProfileChatTab and 2 tests,
  threadApi and its test, WardRoomPostItem, WardRoomThreadDetail, its test, wardRoomRefusal, WorkspaceFilesRail.test, todosApi and its test
git log origin/main --since=2026-12-19 -- <the six files above>   219e28f9f 2026-12-21 BF-1102, M2
crewScopeFetch.ts (Read, whole): 4-7 pageToken; 11-16 crewScopeFetch; 18-24 jsonPost; 64-70 crewScopeRefusal
useWebSocket.ts 1-60: 3-5 imports; 9-13 buildEventWebSocketUrl; 29 new WebSocket(buildEventWebSocketUrl())
useWebSocket.test.ts 63-73: AD-1133 exact URLs ('wss://ship.example/ws/events?token=a%20b'; 'ws://localhost:5173/ws/events')
SelfImageTab.tsx 1-380: 4 import; 70-73 poll constants; 99-111 fetchOnce; 113-119 poll; 134-139 socket URL; 141-146 5 s timeout;
  148-158 onopen (155 counter reset); 192-196 onerror; 198-217 onclose (202 cap 10; 206-208 console.warn; 211 backoff); 218-221 constructor catch;
  244-249 "Awaiting telemetry"; 263-267 error line; 285 history panel; 311-331 history fetch (314 503; 327-330 swallowed); 333-334 5 s poll
useFleetAvatarTelemetry.ts (Read, whole): 5 import; 7 delays; 34 url ?? deriveFleetUrl(); 42 new WebSocket; 54 retry reset on message;
  62-64 onerror silent; 66-79 onclose (72-73 stop); 101-106 deriveFleetUrl
useFleetAvatarTelemetry.test.ts 1-11 imports; 205-211 the derived URL with no token
SelfImageTab.test.tsx 1-135, 178-207, 328-357: 67-68 and 84-85 read fetch's first argument; no socket-URL assertion
test/setup.ts 41-49: the WebSocket global is deleted
avatarSignals.ts 23-54: deriveAgentSignals reads agents, processing and notifications, not avatarTelemetry
MeetingView.tsx 296-308; AgentProfilePanel.tsx 42 'Self-image', 191-201 profile resource, 890-891 the tab; useStore.ts 876, 2049 openAgentProfile
auth.py 1-110: 31-72 require_crew_scope (62-69 query fallback); 88-110 verify_ws_token (95-109)
agents.py 63 import; 1998-2002; 2027-2033; 2088-2128 (2107-2108 before 2128 accept); 2358-2379 (2363-2364 before 2379); 2586-2599
api.py 421 verify_ws_token; __main__.py 1023-1025 uvicorn.Config(log_level="warning")
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py   CEILING AD-1433, NEXT AD-1434 (unused: this is a BF)
git log --all --format=%s | grep -E "BF-11(09|10)"   3 subjects, all BF-1109
git log --all --format=%s | grep -o -E "BF-11[0-9][0-9]" | grep -c -E "BF-111[0-9]"   0
git log --all --format= --name-only -- "prompts/bf-11*"   bf-1100 to bf-1105, bf-1107, bf-1108, bf-1109
git branch --list -a "*bf-11*"   bf-1100 to bf-1105, bf-1107, bf-1108
gh issue list --state all --search "BF-1110 in:title" -> [] ; "BF-1109 in:title" -> [] ; "BF-1106 in:title" -> #2231
Grep "BF-11(09|1[0-9])\b" PROGRESS.md, DECISIONS.md, docs/development/roadmap.md   no matches
```

### Absence Verified (2026-12-22, `dee571bec`)

All Grep rows used the Grep tool (ripgrep). The glob `!**/__tests__/**` also excludes `ui/src/__tests__/`. A `git grep` rerun needs `':(exclude,glob)ui/src/**/__tests__/**'`.

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | The UI reaches the avatar-telemetry routes only from the four sites of §5 | Grep `avatar-telemetry` in `ui/src`; Grep ``telemetry['"`/-]\|['"`/]telemetry\|divergence\|/avatar`` in `ui/src`, glob `!**/__tests__/**` | First: 10 lines, 9 production lines in 4 files: `useFleetAvatarTelemetry.ts:3` (comment), `:105`; `MeetingView.tsx:4`, `:301` (comments); `SelfImageTab.tsx:100`, `:138`, `:312`; `useStore.ts:659` (comment), `:2026` (a warn text); plus `useFleetAvatarTelemetry.test.ts:210`. Second: those sites, `/api/avatars/*` routes, `/api/system/avatars/`, `avatarSignals` imports and divergence texts, with no other avatar-telemetry builder | yes |
| 2 | No UI caller of `GET /api/agent/{id}/avatar-telemetry/history` | row 1's first Grep | the only `avatar-telemetry/` read is `divergence-history` (`SelfImageTab.tsx:312`) | yes |
| 3 | The tab and the fleet hook have the consumers §5 names | Grep `<SelfImageTab\|useFleetAvatarTelemetry\(` in `ui/src`, glob `!**/__tests__/**` | `useFleetAvatarTelemetry.ts:21` (definition), `CognitiveCanvas.tsx:89`, `AgentProfilePanel.tsx:891`, `MeetingView.tsx:306` | yes |
| 4 | Nothing in production reads the store's `avatarTelemetry` map | Grep `[aA]vatarTelemetry` in `ui/src`, glob `!**/__tests__/**` | the hook and its two callers; `SelfImageTab.tsx` (its own type); `useStore.ts:660`, `:663`, `:870`, `:1809`, `:1810`, `:2022`, `:2031`, `:2045` (type, initial value, writer) | yes |
| 5 | Three socket constructors; three server checks | Grep `new WebSocket\(\|new EventSource\(` in `ui/src`, glob `!**/__tests__/**`; Grep `verify_ws_token\(` in `src` | `useFleetAvatarTelemetry.ts:42`, `SelfImageTab.tsx:139`, `useWebSocket.ts:29`, `test/setup.ts:46` (comment); `api.py:421`, `agents.py:2107`, `:2363`, `auth.py:88` (definition) | yes |
| 6 | `pageToken`'s callers survive the new default parameter | Grep `pageToken\b` in `ui/src` | `crewScopeFetch.ts:5`, `:13`; `crewScopeFetch.test.ts:6`, `:34`, `:66`; `useConsultedTrace.ts:78`, `:277`, `:351`, `:413` (its own function); `CloudPicker.tsx:127-158` (a parameter) | yes |
| 7 | No test asserts the per-agent socket URL; the fleet and event URL tests stay green | Grep `url\|stubGlobal\('WebSocket'\|it\(` in `SelfImageTab.test.tsx`; Grep `WebSocket\|url\|deriveFleetUrl\|location\|token` in `useFleetAvatarTelemetry.test.ts`; Read `useWebSocket.test.ts:55-79` | SelfImageTab: the mock's field (`:13`, `:19-20`) and `mockFetch`'s first argument (`:67-68`); fleet: explicit `url:` options and `:205-211` (no token); event: `:64-73` | yes |
| 8 | Mocks of the changed modules | Grep `vi\.mock\([^)]*(crewScopeFetch\|useWebSocket\|useFleetAvatarTelemetry)` in `ui/src`; Grep `SelfImageTab\|avatar-telemetry\|useFleetAvatarTelemetry` in profile, navigation and shell tests | `useWebSocket` mocked whole in 9 files; the fleet hook in 5 (`CognitiveCanvas.fleetHook`, 4 `MeetingView*`); `SelfImageTab` in 15; `crewScopeFetch` in none | yes |
| 9 | No text reader of the four production files | Grep `\?raw\|import\.meta\.glob\|readFileSync` in `ui/src`; Read `singleEntry.guard.ad1308.test.ts:1-82`; Grep `SelfImageTab\|useFleetAvatarTelemetry\|crewScopeFetch\|useWebSocket\.ts\|hooks/useWebSocket` in `tests/`, `scripts/`, `desktop/`, `config/`, `ui/e2e/`, `ui/scripts/`, `ui/*`; Grep `\.ts['"]\|read_text\|ui/src` in `tests/test_ad1378_s2_routes.py` | no `?raw` or `readFileSync` of the four. The one glob tests `open*` names (`:17-18`). Outside: `test_ad1378_s2_routes.py:418`, `:427`, `:1705` (docstrings; its `read_text` calls read JSON and a Python module) and `ad1308s3e-closing.spec.ts:237` (a comment) | yes |
| 10 | E2E specs match the fleet socket by path, not by full URL | Grep `avatar-telemetry\|routeWebSocket` in `ui/e2e` | `_helpers.ts:310`, `conversation-viewport.spec.ts:309`, `meeting-avatars.spec.ts:24` compare `pathname`; the rest route `/.*/` or `**/ws/events*` | yes |
| 11 | Both avatar sockets are refused before accept | Read `agents.py:2088-2129`, `:2358-2381`; Read `auth.py:88-110` | `:2107-2108` before `:2128`; `:2363-2364` before `:2379`; `auth.py:100-108` close(1008) and return False | yes |
