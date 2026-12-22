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
