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
   - The fleet socket retries 3 times and stops (`useFleetAvatarTelemetry.ts:7`, `:72-73`). Nothing visible changes: its map, `useStore.ts:2022-2045`, has no production reader outside its own updater, which reads the prior map to merge a frame (`:2030-2045`).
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
   - The handling of answers is unchanged: a refused telemetry read shows `telemetry error: Error: HTTP <status>`, a 503 from the history read hides its panel (`:314-317`), and any other refused history read is swallowed and changes no panel state (`:327-330`).
4. **Without a non-empty page token,** every socket URL and both reads' URLs are byte-identical to today (A2, F2, A4, `useFleetAvatarTelemetry.test.ts:205-211`, `useWebSocket.test.ts:72`).
5. **No new log line.** The one console call in the four files is `SelfImageTab.tsx:206-208`, with fixed text (§15 row 14); none passes a URL or the token. What the browser itself prints is §9's stated limit.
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

FT-E2's REPLACE also corrects the router-prefix citation of the comment it keeps, from `agents.py:30` to `agents.py:69` (`router = APIRouter(prefix="/api/agent", tags=["agents"])`). Its SEARCH quotes the base as it is.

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
  // ``agents`` router prefix ``/api/agent`` (src/probos/routers/agents.py:69).
  // BF-1110 (#2034 F265): the page's crew-scope token, when there is one, rides as ``?token=``.
  return crewScopeSocketUrl("/api/agent/avatar-telemetry/stream");
}
```

## 4. Tests

**Test files (keys).** A block whose id begins with this key is a test block:

| Test file |
|---|
| TA `ui/src/__tests__/avatarTelemetry.crewScope.f265.test.tsx` |

- **TA** is new and written whole. It uses the real `SelfImageTab`, `useFleetAvatarTelemetry` and `crewScopeFetch`; `fetch` and `WebSocket` are the only replaced globals (the fleet cases' `onFrame` is a `vi.fn()`).
- **State after a failed assertion:**
  - No case holds a deferred request: every fetch is answered at once.
  - The `afterEach` runs `cleanup()` (unmounting calls each fake socket's no-op `close()` and clears the tab's and the hook's timers), then `vi.unstubAllGlobals()`, then restores the page address to `/`. It also runs after a failure.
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
 *  and crewScopeFetch; fetch and WebSocket are the only replaced globals. */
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
  constructor(public readonly url: string) {
    FakeSocket.urls.push(url);
  }
  /** The tab and the fleet hook call it when they unmount. */
  close(): void {}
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

/** The tab with no WebSocket constructor: it falls back to its telemetry read at once (`SelfImageTab.tsx:219-222`). */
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
- **Consumers** (Absence 3): `<SelfImageTab` at `AgentProfilePanel.tsx:891` only. The fleet hook at `CognitiveCanvas.tsx:89` and `MeetingView.tsx:306`. The store map those frames fill has no production reader outside its own updater (Absence 4).
- **Socket constructors** (Absence 5): `useFleetAvatarTelemetry.ts:42`, `SelfImageTab.tsx:139`, `useWebSocket.ts:29`. Server checks: `api.py:421`, `agents.py:2107`, `:2363`.
- **`pageToken` callers** (Absence 6): `crewScopeFetch.ts:13`; `crewScopeFetch.test.ts:34`, `:66`. `useConsultedTrace.ts:78` is a separate local function.
- **Tests that read these URLs or inits** (Absence 7):
  - `useFleetAvatarTelemetry.test.ts:205-211` (the derived URL without a token; stays green);
  - `useWebSocket.test.ts:64-73` (exact; stays green);
  - `SelfImageTab.test.tsx:67-68`, `:84-85` and `SelfImageTab.diffFrame.test.tsx:65` read only fetch's first argument. No test at the base names the per-agent socket path, and the two real-tab fakes that store a socket's `url` (`SelfImageTab.test.tsx:20`, `SelfImageTab.diffFrame.test.tsx:21`) never read it back (Absence 7).
- **Mocks** (Absence 8): `SelfImageTab` is replaced whole (`() => null`) in 15 test files: 3 in `ui/src/__tests__/`, 9 in `ui/src/components/profile/__tests__/`, 3 in `ui/src/navigation/__tests__/`. The fleet hook is mocked in 5: the four `MeetingView*` files replace it, and `CognitiveCanvas.fleetHook.test.tsx:7-13` wraps the real hook (Run A). `useWebSocket` is replaced whole (`{ useWebSocket: () => {} }`) in 9; `buildEventWebSocketUrl` is called only by `useWebSocket.ts` and `useWebSocket.test.ts`. `crewScopeFetch` is never mocked.
- **Readers as text** (Absence 9): no per-file `?raw` import or `readFileSync` of the four production files. One glob reads as text the non-test TypeScript sources it matches, these four files included: `singleEntry.guard.ad1308.test.ts:9-12` (`import.meta.glob(..., { query: '?raw', import: 'default', eager: true })`; pattern and exclusions at `:10`). Production code outside that pattern exists (for example `ui/src/audio/pcmCaptureWorklet.js`), and §3 touches none of it. Its predicates (`:17-18`) match a member read or a bare call of `openAgentProfile`, `openGroupChatThread` or `openWardRoom`, and nothing §3 adds matches them (Run B). Outside `ui/src`, `tests/test_ad1378_s2_routes.py:418` and `:427` name `crewScopeFetch.ts` in docstrings and `:1705` names `crewScopeFetch` in an inline comment, and `ui/e2e/ad1308s3e-closing.spec.ts:237` names `useWebSocket.ts` in a comment; none of those lines reads a file.
- **E2E** (Absence 10): three predicates name the fleet socket path. `_helpers.ts:309-311` counts a socket as expected-denied only when it has the page's origin, no query (`!url.search`) and the path `/api/agent/avatar-telemetry/stream`; every other socket it denies goes to `deniedSockets`. `conversation-viewport.spec.ts:307-310` requires every denied socket to have the page's origin and that path, and does not read the query. `meeting-avatars.spec.ts:24` compares the path only. Their premise: these specs open the page without `?token=`, so the fleet URL has no query, as before. Opened with a token, the fleet URL would carry `?token=` and `_helpers.ts:309` would put it in `deniedSockets`; no spec does that today. The one spec that opens the page with `?token=` is `consulted-evidence.spec.ts:643`: its socket route (`:198-204`) closes every socket other than `/ws/events`, by path, and records it in `blocked`, which no assertion reads. The other socket routes match `/.*/`, `'**/*'` (`ad1192-owned-steps.spec.ts:59`) or `'**/ws/events*'`.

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
- **No row for the imports.** Import wiring is checked by `tsc` (the oracle's `tsc_oracle.ps1`, then M3's `npx tsc -b`), so this table leaves it out. An omitted named import does not fail its file at load: the name is looked up only when the code that uses it runs, so the cases need not fail. R6 and R9 leave an import unused, which vitest does not type-check.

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

The four `MeetingView*` tests replace the fleet hook, and the 15 files that mock `SelfImageTab` replace the tab (§15 row 8), so neither changed call site runs in them. A file among them that loads `crewScopeFetch.ts` or `useWebSocket.ts` through another import gets their existing exports unchanged (`crewScopeFetch.test.ts`, `useWebSocket.test.ts`, Run A). They run in M3's whole suite. No `tsc` while a gate runs.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's, then §3's | From the saved prompt, on the base: write TA (stage `tests`). Then apply CS-E1, WS-E1, WS-E2, SI-E1 to SI-E4, FT-E1, FT-E2 (stage `final`). Each SEARCH must match exactly once on the working-tree (CRLF) form, and each §6 `old` once in stage `final`. Type-check the emitted files in a scratch tree (`tsc_oracle.ps1`) before M1. | the base tree; the sha256 of each stage's emitted files |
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
- **The event socket's URL**, for every page address: the old and new bodies compute the same string (§3.2 WS-E2), pinned by `useWebSocket.test.ts:64-73`.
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
- A token that holds a `+` in the page address reads as a space (form decoding), as for the page's other `?token=` readers (§15 row 13: each reads the address with `URLSearchParams`).

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1110 (#2034 F265), UI only. `SelfImageTab.tsx`'s two reads (`/api/agent/{id}/avatar-telemetry` and `…/divergence-history`) go through `crewScopeFetch`. Its per-agent socket and `useFleetAvatarTelemetry.ts`'s fleet socket build their URL with the new `crewScopeSocketUrl` (`crewScopeFetch.ts`), and so does `buildEventWebSocketUrl` (`useWebSocket.ts`). Contract: `prompts/bf-1110-avatar-telemetry-reads-and-sockets-send-crew-scope-token.md`, section 2.
>
> **Verify these properties:**
> 1. Each read carries `Authorization: Bearer <t>` exactly when the page address has a non-empty `?token=<t>`; otherwise no Authorization header. URLs are as today (A3, A4, A5).
> 2. Each of the three built-in socket URLs is `ws(s)://host/path?token=<encodeURIComponent(t)>` exactly when the page has a non-empty token, and byte-identical to today otherwise (A1, A2, F1, F2, `useFleetAvatarTelemetry.test.ts:205-211`).
> 3. `buildEventWebSocketUrl` returns the same string as before for every `Location` (`useWebSocket.test.ts:64-73`). `pageToken()` with no argument is unchanged.
> 4. No log line is added, and no console call in the four production files receives a URL or the token (§15 row 14).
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
   - **The rule.** GET /api/agent/{id}/avatar-telemetry and its divergence-history go through crewScopeFetch: Authorization: Bearer <t> when the page address has ?token=<t>, no header otherwise. The three built-in socket URLs (the per-agent and fleet avatar-telemetry streams and /ws/events) are built by crewScopeSocketUrl (crewScopeFetch.ts): ws(s)://host/path, plus ?token=<encodeURIComponent(t)> only when the page has a non-empty token. An explicit url option of the fleet hook is used as given. A browser socket cannot set a header, and verify_ws_token reads the query.
   - **Why.** #2034 F265: on a token install the read was refused (401) and both sockets were refused before accept, so the self-image tab showed telemetry error: Error: HTTP 401 in place of telemetry, even with the token in the page address.
   - **Not covered.** divergence-history's crew-scope dependency (main lane); the endless poll of a refused read (deferred); the page's own ?token= (F267).
   - **Rejected.** ?token= on the reads; a copy of the rule per socket; a token subprotocol, cookie or ticket (server work); crew-scope words for a refused read.
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`:** no row. The change is UI plumbing; no row was examined.
6. **#2034, after the merge (the orchestrator owns GitHub; #2034 stays open).**
   - Post: `UI half of F265 done by BF-1110 in pull request #<n> (merge commit <sha>, <date>): the avatar-telemetry reads send the bearer and the per-agent and fleet sockets send ?token=. Contract: prompts/bf-1110-avatar-telemetry-reads-and-sockets-send-crew-scope-token.md.`
   - Post this for the main lane, filled in:

     > HXI lane. BF-1110 is merged (PR #<n>, merge commit <sha>). **What the UI sends:** `GET /api/agent/{id}/avatar-telemetry` and `GET /api/agent/{id}/avatar-telemetry/divergence-history?limit=20` (`SelfImageTab.tsx`) send `Authorization: Bearer <t>` when the HXI page address carries `?token=<t>`, and no Authorization header otherwise. The requests are same-origin, with `redirect: 'error'` and `cache: 'no-store'`, and no `?token=` on the URL. The sockets `/api/agent/{id}/avatar-telemetry-stream` and `/api/agent/avatar-telemetry/stream` (and `/ws/events`, unchanged) carry `?token=<URL-encoded t>` as their only query, and none when the page has none. **What it expects:** sockets: keep refusing *before* `accept()` (`verify_ws_token`). A socket accepted and then closed would reset the self-image tab's reconnect counter on each open (`SelfImageTab.tsx:156` in the merged tree), and the tab would reconnect every second without end, as it does today after the route's own accept-then-close (`max_connections_exceeded`, `agents.py:2128`, `:2147-2152`). Reads: a non-OK telemetry read shows `telemetry error: Error: HTTP <status>`. A 503 from divergence-history hides its panel. Any other non-OK answer, or a failed request, there changes no panel state and shows no error of its own: a panel with data keeps it, a hidden panel stays hidden, and a panel with none keeps "loading…" (`SelfImageTab.tsx:315-331` in the merged tree). The telemetry error line reports only the telemetry read and the socket's error frames (`:110`, `:167`), so a refused history read need not come with one. **Before gating divergence-history:** (1) this merge plus a rebuilt `ui/dist` (an old dist sends no header); (2) accept that a refused history read is silent, by the rule above; with a missing or wrong token the telemetry socket and read are refused too, by the same token check, so the tab's line then names that refusal (`telemetry error: Error: HTTP 401`); (3) check the backend tests that read the route with a token configured; (4) the desktop shell opens the HXI without `?token=` (the contract's §15 row 12), so name it in your PR. **Order:** this merge first, then the dependency, at any later time. **With no crew-scope token resolved:** a pass-through (`auth.py:54-56`), for example on a host with no secure keyring backend, except under BF-908's lock, checked first (`auth.py:52-53`): 403 while the keyring step is `UNREAD` or `UNAVAILABLE` and `auth.crew_scope_token` is empty (`crew_scope.py:73`, `:344-350`); the sockets checked by `verify_ws_token` are refused then too (`auth.py:96-108`). **Today** the route ignores the header.
   - File §9's three deferrals as new items, numbered after #2034's highest item id, after a duplicate search.
7. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
8. **One documents commit,** staged by path. Verify that `gen_ad_ledger.py --check` exits 0 and that `grep -c -F "### BF-1110 -- " DECISIONS.md` prints 1.

## 12. PR text rules and the live check

**Title:** `HXI avatar telemetry: the self-image reads and the two avatar-telemetry sockets carry the crew-scope token from the page address` (no `AD-` or `BF-`, and none of close, fix or resolve).

**Body:**
- UI only. The Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- Decided by the Architect: both reads go through `crewScopeFetch`; the three built-in socket URLs are built by `crewScopeSocketUrl`, and an explicit fleet `url` option is used as given (section 2).
- The order of work: the UI half of #2034 F265. The main lane decides whether `divergence-history` gains the dependency, after this merges.
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check below.
- Follow-ups: section 9.
- `Refs #2034`, with no closing word. It closes no issue.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers.

**Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing. Run the same pattern over the title and the body.

**What a person can observe** (line numbers in this section are the merged tree's):
- On a vessel with a crew-scope token configured and the prerequisites below met, opened with the token: the self-image tab shows live telemetry instead of `telemetry error: Error: HTTP 401`.
- Opened without the token: as before.
- The canvas and meeting avatars look the same either way: nothing renders the fleet frames yet.
- On a vessel with no crew-scope token resolved (the token is the keyring's when it holds one, else `auth.crew_scope_token`: `crew_scope.py:338-342`) and outside BF-908's lock (the keyring step `UNREAD` or `UNAVAILABLE` with an empty `auth.crew_scope_token`: `crew_scope.py:73`, `:344-350`), the routes check no token (`auth.py:54-56`, `:97-98`). Opened with a token, the three built-in socket URLs carry it and the two reads carry the header; opened without, the URLs and headers are as before. Either way the two reads use section 2.3's request policy (`mode: 'same-origin'`, `redirect: 'error'`, `cache: 'no-store'`).

**The live check (the Captain's actions, after the merge; optional).**

Prerequisites:
1. In `D:\ProbOS`, pull `main`, run `cd ui; npm run build`, then hard-refresh the HXI (Ctrl+Shift+R). No vessel restart.
2. Chrome or Edge, with developer tools (F12) open on the Network tab, filtered by `telemetry`, before the HXI page loads: the tools list only the requests made while they are open, and the page starts the fleet socket at load.
3. Avatars and avatar telemetry are enabled in the configuration the vessel loads: `avatars.enabled` and `avatar_telemetry.enabled` (the shipped `config/system.yaml` sets both to `true`, `:1564-1565`, `:1615-1616`). With either off, a read whose token is accepted answers 503 (`agents.py:588-597`, `:2011-2016`), and the sockets are closed before accept (`:2113-2120`, `:2369-2374`). `avatar_telemetry.fleet_stream_enabled` (`true` in the shipped file, `:1650`; `true` when absent, `src/probos/config.py:2105`) gates the fleet socket alone: when it is off, that socket is closed before accept (`agents.py:2375-2377`), its row can still show the URL the page built, `?token=` included, and no step needs it to open. `avatar_telemetry.divergence_detection` (`true` in the shipped file, `:1625`; `false` when absent, `src/probos/config.py:2037`) gates, of the four routes this check reads, only the history read: when it is off, the history read still runs every 5 s, answers 503 (`agents.py:2607-2608`) and the panel hides.
4. The crew member exists on the vessel. For a missing agent the read answers 404 (`agents.py:2018-2020`) and the socket is closed before accept (`:2122-2125`).
5. The desktop HXI (no `#compact` in the address, not a tablet: `main.tsx:32-50`) with the canvas as its main view, which is the view at load (`useStore.ts:1790`). The canvas opens the fleet socket (`App.tsx:128`, `CognitiveCanvas.tsx:89`).

Steps:
1. Open the HXI with `?token=<the vessel's crew-scope token>` added to its address (the keyring's, else `auth.crew_scope_token`, `auth.py:47-48`; if the vessel has none, use `tok-f265`). Expected at load: a WebSocket row `avatar-telemetry/stream?token=<what you typed>`.
2. Open a crew member's profile, then its Self-image tab. Expected:
   - a WebSocket row `avatar-telemetry-stream?token=<what you typed>`;
   - a `divergence-history?limit=20` row when the tab first shows its panels and about every 5 s after, whose request headers include `Authorization: Bearer <what you typed>`;
   - telemetry panels with no `telemetry error` line.
3. Open the HXI without `?token=` and repeat steps 1 and 2. Expected: no `?token=` on the socket rows and no `Authorization` on `divergence-history`. On a vessel with a token configured, the tab shows `telemetry error: Error: HTTP 401`, as before.
4. Paste what each step showed on #2034, labelled by step.

| Result | Decision |
|---|---|
| Steps 1 to 3 as expected | the change works as section 2 says; acceptance is section 13 |
| Step 1 or 2, opened with `?token=`: a socket row without `?token=`, or a `divergence-history` row without the header | defect |
| Step 3: a `?token=` on a socket row, or an `Authorization` header on `divergence-history` | defect |
| Step 2, opened with the vessel's token: `telemetry error: Error: HTTP 401` | defect, unless the typed token is not the vessel's (a wrong token is refused with 401 too, `auth.py:71-72`) |
| Step 2: `telemetry error: Error: HTTP 503` | avatars or avatar telemetry is off (prerequisite 3): not this change |
| Step 2: `telemetry error: Error: HTTP 404` | the agent is missing (prerequisite 4): not this change |
| Step 2: `telemetry error: Error: HTTP 403` | BF-908's lock, checked first (`auth.py:52-53`): the keyring step is `UNREAD` or `UNAVAILABLE` and `auth.crew_scope_token` is empty (`crew_scope.py:73`, `:344-350`), and the sockets are refused then too (`auth.py:96-108`): not this change |
| Step 2: `telemetry error:` then a reason word, such as `max_connections_exceeded` or `telemetry_runtime_unavailable` | the socket's own error frame after accept (`agents.py:2138-2152`; `SelfImageTab.tsx:166-169`): not this change |
| Step 1 or 2: a socket row whose URL carries `?token=<what you typed>`, but whose handshake fails or which closes soon after opening | the page built the URL section 2 specifies; the vessel refused or closed the socket for a reason of its own, for example a typed token that is not the vessel's (`auth.py:99-108`), BF-908's lock, prerequisite 3 (for the fleet socket also `avatar_telemetry.fleet_stream_enabled`, `agents.py:2375-2377`), prerequisite 4, or a close after accept (`agents.py:2138-2152`, `:2383-2388`, `:2405-2408`): not this change. Step 2's error line, if any, is classified by the rows above |
| Step 1: no fleet row | check prerequisites 2 and 5 |
| Any step: no rows at all | check prerequisite 2, then the vessel |
| Anything else | not classified here: paste it on #2034 (step 4), and the orchestrator triages it |

**What the Captain cannot see:** the token encoding (A1, F1), and the fleet frames, because nothing renders them.

**Without the Captain:** the orchestrator runs Playwright against the worktree on the vite dev server (`npx vite --host 127.0.0.1 --port <a free port>`, where `window.__store` exists). There are two runs, each in a new browser context with the routes below: run T opens `/?token=tok-f265`, run N opens `/`.

Routes, registered in this order (Playwright tries the last registered matching HTTP route first):
1. The base of BF-1102's section 12 (`prompts/bf-1102-dm-posts-send-crew-scope-token.md`). `page.route('**/api/**')` answers each request: a `GET` it does not name gets 404 and is logged, and any other method fails the run. `page.routeWebSocket('**/ws/events**', () => {})` answers the event socket. Leave out BF-1102's `**/avatar-telemetry**` socket route: route 4 replaces it.
2. `GET **/api/agent/*/avatar-telemetry`: records the `authorization` header and answers 200 with `FRAME` without `type`. It answers the tab's fallback read, which the tab starts when its socket has not opened within 5 s, errors before opening, closes at any time, or cannot be constructed (`SelfImageTab.tsx:142-147`, `:193-197`, `:199-202`, `:219-222`); in this setup the routed socket opens, and no assertion depends on the read.
3. `GET **/api/agent/*/avatar-telemetry/divergence-history*`: pushes the request's `authorization` header, or `null`, onto `history`, and answers 503 `{detail: 'divergence_detection_disabled'}`.
4. `page.routeWebSocket(/avatar-telemetry/, socket => { sockets.push(socket.url()); if (new URL(socket.url()).pathname.endsWith('/avatar-telemetry-stream')) socket.send(JSON.stringify(FRAME)); })`. The route does not connect to the server, so Playwright opens the page's socket itself. The handler sends the frame, as `ui/e2e/meeting-avatars.spec.ts:30` and `ui/e2e/_helpers.ts:300` do, and only to the per-agent socket; the fleet socket gets none.

`FRAME` = `{type: 'snapshot', agent_id: 'ezri', expression_resting: null, current_signals: {trust_delta: 0, load: 0, working_state: 'responding', tier3_alert: false}, mouth_active: false, applied_modulation: null, dsl_summary: null, last_observed_at: 0, degraded_reasons: []}`. The tab drops `type` (`SelfImageTab.tsx:181-184`) and keeps the rest as its `AvatarTelemetry` (`:32-41`). It reads `degraded_reasons.length` (`:282`) and the four `current_signals` fields (`:449-469`); a null `dsl_summary` or `applied_modulation` renders a placeholder (`:270-276`, `:475-481`).

Setup, in each run:
- `page.goto(<address>)`; wait for `window.__store`; dismiss the "Welcome to ProbOS" overlay.
- Seed the crew agent `ezri` into `agents`, with the fields of `Agent` (`store/types.ts:75-86`), as BF-1102's recorded runs do. The panel renders nothing for an agent the map lacks (`AgentProfilePanel.tsx:191`, `:419`).
- Call `__store.getState().openAgentProfile('ezri')`.
- Check that the tab button `page.getByRole('button', { name: 'Self-image', exact: true })` is visible, then click it (`AgentProfilePanel.tsx:42`, `:824-829`).

The profile read may get the catch-all's 404. Until a profile loads, the panel treats the agent as crew (`:425`), so it lists the tab (`:458-463`) and mounts `SelfImageTab` (`:890-891`).

Assertions, in order. Each waits at most 10 s for its premise:
1. The fleet socket: wait until `sockets` holds a URL whose path is `/api/agent/avatar-telemetry/stream` (the canvas opens it at load). Run T: each such URL ends `/api/agent/avatar-telemetry/stream?token=tok-f265`. Run N: each has an empty `search`.
2. The frame: wait until `page.getByTestId('signal-working-state')` has the text `working_state: responding` (`:452-454`), which shows the per-agent socket opened and its frame rendered. Then `sockets` holds at least one URL whose path ends `/avatar-telemetry-stream`. Run T: each such URL ends `/api/agent/ezri/avatar-telemetry-stream?token=tok-f265`. Run N: each has an empty `search`.
3. The history read: wait until `history` has an entry. The panel mounts with the rendered frame and reads at once (`:286`, `:334`), then every 5 s (`:335`). Run T: every entry is `Bearer tok-f265`. Run N: every entry is `null`.
4. `page.getByTestId('self-image-error')` is absent in both runs.

A routed socket is answered inside the browser, so it cannot reproduce the vessel's refusal before accept. A4 covers the refused read in jsdom, and the Captain's check covers the vessel. No layout measurement: no visible text changes.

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
  - the fleet map has no reader outside its own updater (nothing visible changes);
  - the history panel mounts only once the tab has a snapshot or an error (the base's `SelfImageTab.tsx:244-250`; A3, A4, A5 wait for it);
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
agents.py (read at 4448f7aa6, blob 0dff949ee, as at cc8f277e0) 588-597 _avatars_feature_check; 2011-2020 and 2601-2612 the reads' 503 and 404 answers; 2113-2125 and 2369-2377 closes before accept (2375-2377 fleet_stream_enabled); 2138-2152, 2383-2388, 2405-2408 error frames and closes after accept
auth.py 52-53 lock (403); 54-56 pass-through; 66-69, 71-72 the 401s; 96-108 socket check and close; crew_scope.py 64-68 sources, 73 _LOCKED_SOURCES, 338-342 token, 344-350 locked
config.py 2010 AvatarTelemetryConfig, 2037 divergence_detection False, 2105 fleet_stream_enabled True; config/system.yaml 1650 fleet_stream_enabled: true
SelfImageTab.tsx (merged tree) 142-147, 193-197, 199-202, 219-222: the four startPollFallback() callers
Glob ui/src/**/*.{js,jsx,mjs,cjs}: ui/src/audio/pcmCaptureWorklet.js (production; voiceActivity.ts:744-746 loads it)
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py   CEILING AD-1433, NEXT AD-1434 (unused: this is a BF)
git log --all --format=%s | grep -E "BF-11(09|10)"   3 subjects, all BF-1109
git log --all --format=%s | grep -o -E "BF-11[0-9][0-9]" | grep -c -E "BF-111[0-9]"   0
git log --all --format= --name-only -- "prompts/bf-11*"   bf-1100 to bf-1105, bf-1107, bf-1108, bf-1109
git branch --list -a "*bf-11*"   bf-1100 to bf-1105, bf-1107, bf-1108
gh issue list --state all --search "BF-1110 in:title" -> [] ; "BF-1109 in:title" -> [] ; "BF-1106 in:title" -> #2231
Grep "BF-11(09|1[0-9])\b" PROGRESS.md, DECISIONS.md, docs/development/roadmap.md   no matches
```

### Absence Verified (2026-12-22, `dee571bec`)

A row's `Grep` ran the Grep tool (ripgrep) at `dee571bec`; its `git grep` reads the build base `cc8f277e0`. In the table, `\|` stands for `|`. The glob `!**/__tests__/**` also excludes `ui/src/__tests__/`. A `git grep` rerun needs `':(exclude,glob)ui/src/**/__tests__/**'`.

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | The UI reaches the avatar-telemetry routes only from the four sites of §5 | Grep `avatar-telemetry` in `ui/src`; Grep ``telemetry['"`/-]\|['"`/]telemetry\|divergence\|/avatar`` in `ui/src`, glob `!**/__tests__/**` | First: 10 lines, 9 production lines in 4 files: `useFleetAvatarTelemetry.ts:3` (comment), `:105`; `MeetingView.tsx:4`, `:301` (comments); `SelfImageTab.tsx:100`, `:138`, `:312`; `useStore.ts:659` (comment), `:2026` (a warn text); plus `useFleetAvatarTelemetry.test.ts:210`. Second: those sites, `/api/avatars/*` routes, `/api/system/avatars/`, `avatarSignals` imports and divergence texts, with no other avatar-telemetry builder | yes |
| 2 | No UI caller of `GET /api/agent/{id}/avatar-telemetry/history` | row 1's first Grep | the only `avatar-telemetry/` read is `divergence-history` (`SelfImageTab.tsx:312`) | yes |
| 3 | The tab and the fleet hook have the consumers §5 names | Grep `<SelfImageTab\|useFleetAvatarTelemetry\(` in `ui/src`, glob `!**/__tests__/**` | `useFleetAvatarTelemetry.ts:21` (definition), `CognitiveCanvas.tsx:89`, `AgentProfilePanel.tsx:891`, `MeetingView.tsx:306` | yes |
| 4 | Nothing in production reads the store's `avatarTelemetry` map outside its own updater | Grep `[aA]vatarTelemetry` in `ui/src`, glob `!**/__tests__/**` | the hook and its two callers; `SelfImageTab.tsx` (its own type); `useStore.ts:660`, `:663`, `:870`, `:1809`, `:1810`, `:2022`, `:2031`, `:2045` (type, initial value, and the updater, which reads the prior map at `:2031`) | yes |
| 5 | Three socket constructors; three server checks | Grep `new WebSocket\(\|new EventSource\(` in `ui/src`, glob `!**/__tests__/**`; Grep `verify_ws_token\(` in `src` | `useFleetAvatarTelemetry.ts:42`, `SelfImageTab.tsx:139`, `useWebSocket.ts:29`, `test/setup.ts:46` (comment); `api.py:421`, `agents.py:2107`, `:2363`, `auth.py:88` (definition) | yes |
| 6 | `pageToken`'s callers survive the new default parameter | Grep `pageToken\b` in `ui/src` | `crewScopeFetch.ts:5`, `:13`; `crewScopeFetch.test.ts:6`, `:34`, `:66`; `useConsultedTrace.ts:78`, `:277`, `:351`, `:413` (its own function); `CloudPicker.tsx:127-158` (a parameter) | yes |
| 7 | No test at the base names the per-agent socket path or reads back a real-tab fake's `url`; the fleet and event URL tests stay green | `git grep -n -F "avatar-telemetry-stream" cc8f277e0 -- ui/src`; `git grep -n -F ".url" cc8f277e0 -- "ui/src/__tests__/SelfImageTab*.test.tsx"`; Grep `url\|stubGlobal\('WebSocket'\|it\(` in `SelfImageTab.test.tsx`; Grep `WebSocket\|url\|deriveFleetUrl\|location\|token` in `useFleetAvatarTelemetry.test.ts`; Read `useWebSocket.test.ts:55-79` | `avatar-telemetry-stream`: `ui/src/avatars/useFleetAvatarTelemetry.ts:3` (a comment) and `ui/src/components/profile/SelfImageTab.tsx:138`, no test line; `.url`: `SelfImageTab.diffFrame.test.tsx:21` and `SelfImageTab.test.tsx:20`, each fake's `this.url = url`, read by no other line; SelfImageTab: `mockFetch`'s first argument (`:67-68`); fleet: explicit `url:` options and `:205-211` (no token); event: `:64-73` | yes |
| 8 | Mocks of the changed modules | Grep `vi\.mock\([^)]*(crewScopeFetch\|useWebSocket\|useFleetAvatarTelemetry)` in `ui/src`; `git grep -n -E "vi\.mock.*SelfImageTab" cc8f277e0 -- ui/src` | First, 14 lines in 14 files: `useWebSocket` replaced whole (`{ useWebSocket: () => {} }`) in 9, which are 8 in `ui/src/__tests__/` and `ui/src/navigation/__tests__/conversationShell.roomLinks.ad1308s3d.test.tsx:28`; the fleet hook in 5, where `ui/src/__tests__/CognitiveCanvas.fleetHook.test.tsx:7` wraps the real hook (`importOriginal`) and the four `ui/src/components/profile/__tests__/MeetingView*.test.tsx` replace it; `crewScopeFetch` in none. Second, 15 lines in 15 files, each ending `({ SelfImageTab: () => null }));`: 3 in `ui/src/__tests__/` (`AgentProfilePanel.test.tsx`, `AgentTelemetry.issue1370.test.tsx`, `roomLink.crossing.ad1308s3d.test.tsx`), 9 in `ui/src/components/profile/__tests__/`, 3 in `ui/src/navigation/__tests__/` | yes |
| 9 | No per-file text reader of the four production files; the one glob reader's predicates match nothing §3 adds | Grep `\?raw\|import\.meta\.glob\|readFileSync` in `ui/src`; Read `singleEntry.guard.ad1308.test.ts:1-82`; Grep `SelfImageTab\|useFleetAvatarTelemetry\|crewScopeFetch\|useWebSocket\.ts\|hooks/useWebSocket` in `tests/`, `scripts/`, `desktop/`, `config/`, `ui/e2e/`, `ui/scripts/`, `ui/*`; Grep `\.ts['"]\|read_text\|ui/src` in `tests/test_ad1378_s2_routes.py` | No per-file `?raw` import or `readFileSync` of the four: `git grep -n -E "(crewScopeFetch\|useWebSocket\|SelfImageTab\|useFleetAvatarTelemetry)[.a-z]*[?]raw" cc8f277e0 -- ui/src` prints nothing, and `readFileSync(` reads `MobileMesh.tsx` and `meshProjection.ts` only. The one glob, `singleEntry.guard.ad1308.test.ts:9-12`, reads the non-test TypeScript sources its pattern matches (`:10`), these four files included (`ui/src/audio/pcmCaptureWorklet.js`, production code, is outside it); its predicates (`:17-18`) match `open*` member reads and calls, which §3 does not write. Outside: `test_ad1378_s2_routes.py:418`, `:427` (docstrings) and `:1705` (an inline comment), whose `read_text` calls read JSON and a Python module; `ad1308s3e-closing.spec.ts:237` (a comment) | yes |
| 10 | The e2e fleet-socket predicates and their no-token premise | Grep `avatar-telemetry\|routeWebSocket` in `ui/e2e`; `git grep -n -F "token=" cc8f277e0 -- ui/e2e`; `git grep -n -w "blocked" cc8f277e0 -- ui/e2e/consulted-evidence.spec.ts` | First, 36 lines. Path predicates: `_helpers.ts:309-311` (expected-denied needs the page's origin, no query (`!url.search`) and the fleet path, else `deniedSockets`), `conversation-viewport.spec.ts:307-310` (the page's origin and the fleet path; the query is not read) and `meeting-avatars.spec.ts:24` (the path only). Routes: `/.*/` in 28 lines, `'**/*'` at `ad1192-owned-steps.spec.ts:59` and `'**/ws/events*'` in 4. Second: `consulted-evidence.spec.ts:643` only. Third: `:92`, `:147`, `:186`, `:201`, `:277`; that spec's socket route (`:198-204`) closes every socket but `/ws/events` and records it in `blocked`, which no assertion reads | yes |
| 11 | Both avatar sockets are refused before accept | Read `agents.py:2088-2129`, `:2358-2381`; Read `auth.py:88-110` | `:2107-2108` before `:2128`; `:2363-2364` before `:2379`; `auth.py:100-108` close(1008) and return False | yes |
| 12 | The desktop shell builds no `token` parameter | `git grep -n token cc8f277e0 -- desktop/src` | `desktop/src/main/deepLink.ts:75` and `:122`, comments on other tokens (a path-traversal token, a `probos://` link token) | yes |
| 13 | The page address's `.get('token')` readers all use `URLSearchParams` | `git grep -n -F ".get('token')" cc8f277e0 -- ui/src` | `ui/src/components/bridge/BridgeNotifications.tsx:38`, `ui/src/components/sidebar/threadApi.ts:104`, `ui/src/hooks/useConsultedTrace.ts:79`, `ui/src/hooks/useWebSocket.ts:11` (the event socket's own reader, which this change replaces with the helper) and `ui/src/utils/crewScopeFetch.ts:6`; each reads the address with `new URLSearchParams(...)` | yes |
| 14 | No console call in the four production files receives a URL or the token | `git grep -n -F "console." cc8f277e0 -- ui/src/utils/crewScopeFetch.ts ui/src/hooks/useWebSocket.ts ui/src/components/profile/SelfImageTab.tsx ui/src/avatars/useFleetAvatarTelemetry.ts`; §3's blocks | `SelfImageTab.tsx:206` only, with fixed text (`:206-208`); no §3 block contains `console` | yes |

## Build notes

Written at M3 on 2026-12-22 from the tree at `52649d51d` (the HXI batch-2 branch `fix/bf-1110-avatar-telemetry-reads-and-sockets-send-crew-scope-token-20261222`, which holds this change and BF-1111), the Builder's report and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (7 new cases in one new test file TA: A1 to A5, F1 and F2; 4 of the 7 red on the base; 9 mutation rows); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-22 (wave 10 of the HXI queue), written against main `cc8f277e0`. The build took three review rounds: round 1 (the whole candidate) returned `NOT READY` with ten findings (one P2, seven P3, one P4 and one P4 size finding) and none in the production code's behaviour; round 2 (the delta of the repair) returned `NOT READY` with three findings in the contract's text; and round 3 (the delta of round 2's repair) returned `READY` with `Size findings: 0`.

### What was built

- `734cfdd5e` BF-1110: the build prompt (the avatar-telemetry reads carry the page's crew-scope token as a bearer, and the per-agent and fleet avatar-telemetry sockets carry it as ?token=)
- `6a5a73471` BF-1110, M1: the tests (red first on the base)
- `e8cb284ae` BF-1110, M2: the avatar-telemetry reads and sockets carry the page's crew-scope token (#2034 F265) (candidate c2, reviewed in round 1)
- `e38a087e9` BF-1110: the contract after review round 1 (the Architect's 44 pairs on the findings R1 to R10)
- `4448f7aa6` BF-1110, round 1 repair: the test file's fake socket drops its never-read closed field, and the replaced block's comment cites the router prefix's declaration (R9 and R10) (candidate c3, reviewed in round 2)
- `d72668f05` BF-1110: the contract after review round 2 (the Architect's 12 pairs on the findings R1 to R3, his pair C1, and the keyring-state sentences) (candidate c4, reviewed in round 3)
- `5eec09de8` Merge origin/main (`1140c4b9f`: the HXI batch 1, BF-1104, BF-1106) into the HXI batch-2 branch (clean: no file changed on both sides; BF-1110's five files have the same sha256 at the batch head `52649d51d` as at c4). BF-1111's commits on the same branch are in its own notes.

The change's own files, `git diff --numstat 734cfdd5e d72668f05` limited to `ui/` (the production code is unchanged since c2 except one comment line):

```
152	0	ui/src/__tests__/avatarTelemetry.crewScope.f265.test.tsx
5	3	ui/src/avatars/useFleetAvatarTelemetry.ts
5	4	ui/src/components/profile/SelfImageTab.tsx
2	3	ui/src/hooks/useWebSocket.ts
11	2	ui/src/utils/crewScopeFetch.ts
```

The four production files are the contract's blocks CS-E1 (`crewScopeFetch.ts`: the new `crewScopeSocketUrl(path, location)` and a `location` parameter on `pageToken`), WS-E1 and WS-E2 (`useWebSocket.ts`: `buildEventWebSocketUrl` becomes one call of the helper), SI-E1 to SI-E4 (`SelfImageTab.tsx`: the two reads through `crewScopeFetch` and the per-agent socket URL through the helper, plus the import) and FT-E1 and FT-E2 (`useFleetAvatarTelemetry.ts`: `deriveFleetUrl` through the helper); TA is the section 4 block written whole.

| File | At the base (`cc8f277e0`) | At c4 (the oracle's final stage) |
|---|---|---|
| `crewScopeFetch.ts` | `DF9F12F71072DCACB80EA783D839768384CCED10C45681CF9195F41DA8C4D3C5` | `7173B18E44F64184FC08F6EB36AB926A20BF03EDCF9DAFA2B5A4DD7695F541EA` (4,120 bytes) |
| `useWebSocket.ts` | `BDAA206BDDBF5CE1E4AFC9941F7877E1058AFA0021FB055A111D3F66D00AB2C0` | `371D9C2AAE327C213CA1B1F5008C3556F4A44C1CB2D172816FEF1785B9A66CA2` (2,587 bytes) |
| `SelfImageTab.tsx` | `51D7C231DF80D6710F6C744A8AA3FDA9FDB6A0D2EC267DACAA00C06D99BEB566` | `0C5671FBD9BECCEC344B2974180834A77AE526058ADC29894BAA66E28F127F20` (19,662 bytes) |
| `useFleetAvatarTelemetry.ts` | `25180902C15E0791BB064FE34146247B20E3E0484882CB35E58927A3704DA4B8` | `5EFCFE9A9C8D2A3B9809CB2EAD7997E6173B7050677F6C2151C8894FCC100085` (3,431 bytes; at c2 `B280B3F85F030D7C70F02E29DC8B419DF6522C6430E8AF882B80BA71B108FF99`, one comment line different) |
| `avatarTelemetry.crewScope.f265.test.tsx` (new) | none | `3FAA1C0DFBBA4D8315700BBDB5325A39A3C86C0FFA64758B136C64B8F5AA2640` (6,814 bytes; at c2 `CC81BC10449C93A3E67AB04312D43C69C1110B272B90EDCF646FC40CA6D7790A`, 6,805 bytes) |

The five files equal the files the orchestrator's script emitted from the contract's blocks (`check_blocks_bf1110.py`, working-tree line endings, CRLF), at c2, after round 1's repair (TA and the comment) and again after round 2's contract-only repair (the six emitted files' sha256 values identical, 9 mutation rows hold once).

### Red first (M1) and the focused set (M2)

The guarded runs (`vitest_guarded.ps1`, one worker, a 1,024 MB cap; each row is the run's `Test Files` and `Tests` summary lines, read by the orchestrator from the saved logs in `%TEMP%\hxi-capped`):

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run M1 (TA alone; the Builder, `m1-bf1110-red`) | the base's production files, M1's tests | 1 | 4 failed, 3 passed (7) |
| The same file with TA at c3 (the orchestrator, `r1-base-bf1110`) | the base's production files, c3's tests | 1 | 4 failed, 3 passed (7) |
| Run A (8 files; the Builder, `m2-bf1110-runA`) | c2 | 8 | 67 passed |
| Run B (the single-entry guard; the Builder, `m2-bf1110-runB`) | c2 | 1 | 4 passed |
| Run A (8 files; the Builder, `r1-bf1110-runA`) | c3 | 8 | 67 passed |
| Run B (the orchestrator, `r1-bf1110-runB-orch`) | c3 | 1 | 4 passed |

The 4 red cases fail at the assertions the contract's section 4 table names, each an `AssertionError` after its premise passed (c3's line numbers: A1 at TA 99 and F1 at 113 (the socket URL has no query), A3 at 130 and A5 at 150 (`expected null to be 'Bearer tok f265&x'`); at c2: 101, 115, 132 and 152); A2, F2 and A4 are green on the base (they guard behaviour the change keeps: no query and no header without a token). The Run A logs have an empty `.err.txt` (no `not wrapped in act` line); the `[live-drop]` console lines of `useWebSocket.test.ts` come from an emitter that exists at the base (`useStore.ts:3307`).

### Campaign of record

The orchestrator's runner `run_rows_bf1110.py` (not in the repository; a row counts as killed only when EVERY case id its cell names fails), one guarded run (one worker) of the test file section 6 names per row, the file restored and hashed after each run, on the candidate's tree. First on c2 (labels `b1110-`, 13:59:39 to 14:01:03Z on 2026-12-22), then again on c3 (labels `r1b1110-`, 16:11:49 to 16:13:13Z) because round 1's repair changed TA and the fleet hook's comment:

| Row | File mutated | Killer run | Failed cases (identical on c2 and c3) |
|---|---|---|---|
| BASE (TA and `useWebSocket.test.ts`, unedited code) | none | both files | 0 of 17 |
| R1 | `crewScopeFetch.ts` | `useWebSocket.test.ts` | 1 of 10 |
| R2 | `crewScopeFetch.ts` | TA | 2 of 7: A1, F1 |
| R3 | `crewScopeFetch.ts` | TA | 2 of 7: A1, F1 |
| R4 | `crewScopeFetch.ts` | `useWebSocket.test.ts` | 1 of 10 |
| R5 | `useWebSocket.ts` | `useWebSocket.test.ts` | 1 of 10 |
| R6 | `SelfImageTab.tsx` | TA | 1 of 7: A1 |
| R7 | `SelfImageTab.tsx` | TA | 1 of 7: A3 |
| R8 | `SelfImageTab.tsx` | TA | 1 of 7: A5 |
| R9 | `useFleetAvatarTelemetry.ts` | TA | 1 of 7: F1 |

0 restore failures in the 10 runs on c2 and in the 10 on c3; every run ended as expected and every named killer is among the failed cases of its row (R2 and R3 also fail F1: the same line's effect on a second case).

### Type check, the whole UI suite and a real-browser check

- `npx tsc -b` through `tsc_guarded.ps1`: on c2 (milestone `bf1110-m2-e8cb284ae`) **exit 0** in 19.9 s (peak 1,362 MB); on c3 (milestone `bf1110-r1-c3-4448f7aa6`) **exit 0** in 21.7 s (peak 1,443 MB). On the batch head `52649d51d` (milestone `bf1111-m2-52649d51d`): **exit 0** in 21.2 s (peak 1,376 MB).
- The whole UI suite through `run_suite_bf1089.ps1` (one worker, two shards, no gate running): the batch's whole suite (this change and BF-1111) on `52649d51d`: 573 files, 6,846 tests passed and 1 skipped (`agentVRM.test.tsx:165`, a `test.skip` this batch does not touch). Shard 1: 287 files and 3,547 tests in 619.89 s; shard 2: 286 files and 3,299 tests, 1 skipped, in 521.28 s; both runner exit 0, no gate running, live archive unchanged (BF-1111's Build notes carry each shard's labels and peaks).
- A real-browser check by the orchestrator (record `live-bf1110-chromium.md`, outside the repository): Chromium through the Playwright MCP server against vite dev servers, one at a time, on 2026-12-22 (18:11 to 18:13Z): the candidate at `d72668f05` (this contract's last commit; its five files have the same sha256 at the batch head) against the base (`734cfdd5e`, the candidate's `ui` tree less the five BF-1110 files). Nothing reached a vessel: every `/api/` request and every WebSocket was answered inside the browser, with the routes of section 12. With the token in the address (run T, `/?token=tok-f265`) the candidate holds A1 (the fleet socket opens with `?token=tok-f265`), A2 (the frame renders, then the per-agent socket opens with `?token=tok-f265`) and A3 (the history read carries `Bearer tok-f265`); the base fails all three (no token on either socket, no header on the read). Without the token (run N, `/`) the candidate and the base are identical (no `?token=`, no header), and A4 (no `self-image-error` line) holds in all four runs; no page error and no failed request occurred. Not covered in the browser: the vessel's refusal before accept and its token checks (the Captain's live-check steps after the merge), layout (no visible text changes), and the fallback read's header (a routed socket that opens makes no fallback read; the contract's test cases cover it in jsdom).

### Review

Each round a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builder), by reading.

- **Round 1** (the whole candidate c2, 30.5 minutes): `NOT READY`, `Size findings: 1`, ten findings; the production code's behaviour held (the bearer on both reads, the three socket URLs through one helper, `buildEventWebSocketUrl`'s unchanged output, no log line with a URL or the token, every consumer's handling of answers and closes). R1 (P2): the routed browser check's no-token page never mounted the history panel (a routed socket that opens and sends no frame leaves the tab on its loading view), so its assertion waited for a request its setup never produced. R2: the manual check's prerequisites missed the 503 answers of a disabled avatars or telemetry feature, a missing agent and the history panel's own setting. R3: the text for the main lane promised a history state the code does not guarantee. R4: the e2e helper at `ui/e2e/_helpers.ts:309` also requires `!url.search`. R5: Absence row 9 denied the glob reader of the guard. R6: two censuses counted lines as files (15 against 12). R7: the omitted-import rationale was false (an omitted import fails when the code that uses it runs). R8: "every socket URL" is not built by the helper (an explicit fleet `url` bypasses it) and the request policy is observable. R9 (P4): a stale `agents.py:30` (the prefix is declared at `:69`). R10 (P4, size): the fake socket's `closed` field, read by nothing (deleted in this round). The Architect repaired it with 44 pairs (A1 to A44; three adjusted by the orchestrator after running his recorded commands at the base: A20, A43 and A44); the test file and one comment were edited by the Builder to match the re-emitted oracle.
- **Round 2** (the delta c2 to c3: the contract's 44 pairs, TA and one comment; 16.2 minutes): `NOT READY`, `Size findings: 0`. R1 to R10 resolved except R2 in part; the delta changed no shared contract; the recipe's routes and premises, the red table, the 15 recorded commands and the oracle hashes held. Three findings in the contract's text, all with ordinary reach: R1 (P3) the manual check's prerequisites ("all of them") and decision table omitted `avatar_telemetry.fleet_stream_enabled`, which closes the fleet socket before accept when it is off; R2 (P4, introduced by round 1's repair) "the fallback read runs only if the socket does not open" (the tab starts it from four places, one of them every close); R3 (P4) "one glob reads every production file" (the guard's glob matches the non-test `.ts` and `.tsx` sources; `ui/src/audio/pcmCaptureWorklet.js` is production code outside it). The Architect repaired it with 12 pairs: the three findings, his pair C1 (the Oracle row's "five files per stage" became "each stage's emitted files", the same phrase repaired in BF-1108 and BF-1109), the keyring-state sentences (the wording BF-1108 and BF-1109 carry) and section 15's new citations; he also extended BF-1109's text-only rescope to its two glob-claim lines.
- **Round 3** (the delta c3 to c4: the contract only; 10.2 minutes): `READY`, `Size findings: 0`. R1 to R3 resolved; every refusal path of the four handlers is classified by a row or the catch-all (the reviewer enumerated 10 socket closes, 3 error frames and the auth checks); no shared contract changed. Totals: review 56.9 minutes over three rounds, Architect 25.6 (17.5 and 8.1).

### Departures

None in the production code's behaviour: its files at c4 equal the oracle's final stage. The contract's text changed after the build: 44 pairs after round 1 and 12 after round 2 (702 lines became 728 and then 735). TA changed after round 1 (c3: R10, plus its header comment, a doc comment on `close()` and one citation; the Builder's edits equal the oracle's re-emission) and `useFleetAvatarTelemetry.ts` by one comment line (R9). The other three production files did not change after M2.

### Findings recorded

- **To be filed on #2034 after the merge, after a duplicate search** (the contract's section 9): the self-image tab polls a refused read without end (the telemetry read every 2 s and the history read every 5 s while the tab is open, and the line shows a raw `HTTP 401`; proposal: stop on a 401 or 403 and name the crew-scope refusal in words that do not say "Nothing was sent."); `useConsultedTrace.ts:78` keeps its own `pageToken` (consolidate with `crewScopeFetch.ts` when that file is next touched); F267's design must cover the three sockets, which cannot carry an `Authorization` header.
- **Stated limits** (section 9): the socket URL with its token shows in the developer tools, and a browser may print it on a failed handshake (the page address already carries the token, as does the event socket since AD-1133); a token that holds a `+` in the page address reads as a space (form decoding), as for the page's other `?token=` readers.
