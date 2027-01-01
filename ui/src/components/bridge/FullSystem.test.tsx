/** AD-841a vitest — FullSystem host mount of the AD-841 DesktopConsole.
 *
 * The thin mount surfaces the read-only Desktop Console inside the System
 * Management view, beside ServicesGrid. FullSystem renders <DesktopConsole/>
 * with NO fetchImpl, so the console uses the global `fetch` — these tests stub
 * `global.fetch` with a deterministic URL router (desktop OFF payload + empty
 * host shapes) and restore it in afterEach. Also verifies the existing System
 * view (heading + ServicesGrid header) is unaffected, and that the System view
 * stays reachable via the engineering-system station launch.
 *
 * BF-1216 (its own describe): what the line above the integrations says. Its
 * doubles are `fetch` and the fake clock. A request that it does not list fails
 * the case.
 */
import { describe, it, expect, afterEach, beforeEach, vi } from 'vitest';
import { render, screen, cleanup, waitFor, act, fireEvent, within } from '@testing-library/react';
import { FullSystem } from './FullSystem';
import { BridgeSystem, ServiceReadiness } from './BridgeSystem';
import { RESOURCE_TIMEOUT_MS, idleResource } from '../../utils/resourceState';
import type { ServiceStatusResult } from '../../hooks/useServiceStatus';
import { buildBridgeStations } from './stations';
import { useStore } from '../../store/useStore';

// The GET /api/desktop/status OFF payload (mirrors DesktopStatusView). The calm
// "Off" readout still wraps in the desktop-console panelShell, so the mount is
// observable via the desktop-console testid.
const DESKTOP_OFF = {
  enabled: false,
  active: false,
  tray: { active: false, autostart: false },
  hotkey: { active: false, binding: '' },
  notifications: { active: false, timeout_sec: 0 },
  quiet_hours: { start: '', end: '' },
  autostart_enabled: false,
  lock: { name: '', present: false },
};

function res(body: unknown, ok = true, status = 200) {
  return { ok, status, json: async () => body } as Response;
}

// Deterministic URL router for the host fetches: desktop status → OFF, the
// ServicesGrid + ThreadTable host fetches → empty, everything else → {}.
function makeRouter() {
  return vi.fn((input: RequestInfo | URL) => {
    const url = typeof input === 'string' ? input : input.toString();
    if (url.includes('/api/desktop/status')) return Promise.resolve(res(DESKTOP_OFF));
    if (url.includes('/api/system/services')) return Promise.resolve(res({ services: [] }));
    if (url.includes('/api/wardroom/activity')) return Promise.resolve(res({ threads: [] }));
    return Promise.resolve(res({}));
  });
}

describe('FullSystem (AD-841a desktop console mount)', () => {
  let originalFetch: typeof global.fetch;

  beforeEach(() => {
    originalFetch = global.fetch;
    global.fetch = makeRouter() as unknown as typeof fetch;
  });

  afterEach(() => {
    cleanup();
    global.fetch = originalFetch;
    useStore.setState({ mainViewer: 'canvas' });
  });

  it('mounts_desktop_console_in_system_view', async () => {
    render(<FullSystem />);
    await waitFor(() =>
      expect(screen.getByTestId('desktop-console')).toBeInTheDocument(),
    );
  });

  it('host_view_unaffected', async () => {
    render(<FullSystem />);
    await waitFor(() =>
      expect(screen.getByTestId('desktop-console')).toBeInTheDocument(),
    );
    // The System Management heading and the ServicesGrid header both survive.
    expect(screen.getByText('System Management')).toBeInTheDocument();
    expect(screen.getByText('SERVICES')).toBeInTheDocument();
  });

  it('reachable_via_engineering_system_launch', () => {
    const stations = buildBridgeStations({
      dmChannelCount: 0,
      workItemCount: 0,
      totalUnread: 0,
    });
    const engineering = stations.find((s) => s.id === 'engineering');
    expect(engineering).toBeDefined();
    const action = engineering!.actions.find((a) => a.id === 'engineering-system');
    expect(action).toBeDefined();

    action!.onInvoke();
    expect(useStore.getState().mainViewer).toBe('system');
  });
});

function servicePayload(nats: 'ready' | 'unavailable' = 'ready') {
  return {
    services: ['Ward Room', 'Episodic Memory', 'Trust Network', 'Knowledge Store', 'Cognitive Journal',
      'Codebase Index', 'Skill Framework', 'Skill Service', 'ACM', 'Hebbian Router', 'Intent Bus', 'LLM Proxy']
      .map(name => ({ name, status: 'online' })),
    integrations: ['records', 'knowledge_browser', 'skill_requests', 'ontology_graph', 'spatial_layout', 'nats'].map(id => ({
      id, state: id === 'nats' ? nats : 'initialized',
      scope: id === 'nats' ? 'connection' : 'initialization',
      code: id === 'nats' ? (nats === 'ready' ? 'nats.connected' : 'nats.disconnected') : `${id}.initialized`,
      message: id === 'nats' ? (nats === 'ready' ? 'Connected. JetStream operations have not been checked.' : 'Connection unavailable. Retry the request.')
        : 'Initialized. Read operations have not been checked.',
      retryable: id === 'nats' && nats === 'unavailable',
    })),
    startup_warnings: ['Historical warning remains unchanged'],
  };
}

describe.each([['BridgeSystem', BridgeSystem], ['FullSystem', FullSystem]] as const)('%s service readiness (#1368)', (_name, View) => {
  let originalFetch: typeof global.fetch;
  let serviceFetch: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    vi.useFakeTimers();
    originalFetch = global.fetch;
    serviceFetch = vi.fn<typeof fetch>().mockImplementation(() => Promise.resolve(res(servicePayload())));
    const otherFetch = makeRouter();
    global.fetch = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input).includes('/api/system/services')) return serviceFetch(input, init);
      return otherFetch(input);
    }) as typeof fetch;
  });

  afterEach(() => {
    cleanup();
    vi.clearAllTimers();
    vi.useRealTimers();
    global.fetch = originalFetch;
  });

  async function advance(milliseconds = 0): Promise<void> {
    await act(async () => { await vi.advanceTimersByTimeAsync(milliseconds); });
  }

  function region(): HTMLElement {
    return screen.getByRole('region', { name: 'System services' });
  }

  it('labels initialized population and scoped observations, preserving healthy cadence', async () => {
    render(<View />);
    expect(within(region()).getByRole('status')).toHaveTextContent('Loading.');
    await advance();
    expect(serviceFetch).toHaveBeenCalledTimes(1);
    expect(region()).toHaveTextContent('12/12 initialized components (legacy population)');
    expect(region()).toHaveTextContent('5 initialization checks, 1 current connection check');
    expect(within(region()).getAllByRole('listitem')).toHaveLength(6);
    expect(region()).not.toHaveTextContent(/services operational|12\/12 online|all ready/i);
    expect(within(region()).getByRole('listitem', { name: 'NATS connection' })).toHaveTextContent('JetStream operations have not been checked');
    await advance(9999);
    expect(serviceFetch).toHaveBeenCalledTimes(1);
    await advance(1);
    expect(serviceFetch).toHaveBeenCalledTimes(2);
  });

  it.each([null, {}, { services: null }, { services: [{}] }, { services: [{ name: '', status: 'online' }] }])('rejects malformed successful payload %j', async body => {
    serviceFetch.mockResolvedValue(res(body));
    render(<View />);
    await advance();
    expect(within(region()).getByRole('status')).toHaveTextContent('Request failed.');
    expect(region()).not.toHaveTextContent('No components reported.');
  });

  it.each([undefined, [], [{ id: 'nats', state: 'ready' }], servicePayload().integrations.map(entry => ({ ...entry, scope: 'invalid' }))])('keeps absent or malformed metadata unknown (%j)', async integrations => {
    serviceFetch.mockResolvedValue(res({ services: servicePayload().services, integrations }));
    render(<View />);
    await advance();
    expect(region()).toHaveTextContent('12/12 initialized components');
    expect(within(region()).getByRole('status')).toHaveTextContent('Integration readiness unknown.');
    expect(region()).toHaveTextContent('Integration observations unavailable.');
    expect(region()).not.toHaveTextContent('5 initialization checks, 1 current connection check');
    for (const row of within(region()).getAllByRole('listitem')) expect(row).toHaveTextContent('Readiness unknown.');
  });

  it('accepts zero legacy population without claiming healthy integrations', async () => {
    serviceFetch.mockResolvedValue(res({ services: [] }));
    render(<View />);
    await advance();
    expect(region()).toHaveTextContent('0/0 initialized components');
    expect(region()).toHaveTextContent('No components reported.');
    expect(region()).toHaveTextContent('Integration readiness unknown.');
  });

  it.each([500, 503])('classifies HTTP %i without exposing diagnostics', async code => {
    serviceFetch.mockResolvedValue(res({ error: 'secret internal diagnostic' }, false, code));
    render(<View />);
    await advance();
    expect(within(region()).getByRole('status')).toHaveTextContent(code === 503 ? 'Unavailable.' : 'Request failed.');
    expect(region()).not.toHaveTextContent('secret internal diagnostic');
  });

  it.each(['disabled', 'unauthorized', 'unavailable', 'failed'])(
    'keeps successful status reads current when an integration is %s', async state => {
      const payload = servicePayload();
      serviceFetch.mockResolvedValue(res({
        ...payload,
        integrations: payload.integrations.map(entry => entry.id === 'knowledge_browser'
          ? { ...entry, state, retryable: state === 'unavailable' || state === 'failed' } : entry),
      }));
      render(<View />);
      await advance();
      expect(serviceFetch).toHaveBeenCalledTimes(1);
      expect(region()).not.toHaveTextContent('Automatic refresh paused.');
      await advance(40_000);
      expect(serviceFetch).toHaveBeenCalledTimes(5);
      expect(region()).not.toHaveTextContent('Automatic refresh paused.');
    },
  );

  it('classifies invalid JSON as failed', async () => {
    serviceFetch.mockResolvedValue(new Response('secret invalid JSON', { status: 200 }));
    render(<View />);
    await advance();
    expect(within(region()).getByRole('status')).toHaveTextContent('Request failed.');
    expect(region()).not.toHaveTextContent('secret');
  });

  it('keeps the healthy cadence after a delayed successful degraded observation', async () => {
    let resolveRead: ((response: Response) => void) | undefined;
    serviceFetch.mockImplementationOnce(() => new Promise<Response>(resolve => { resolveRead = resolve; }));
    try {
      render(<View />);
      await advance(4_000);
      expect(serviceFetch).toHaveBeenCalledTimes(1);
    } finally {
      await act(async () => { resolveRead?.(res(servicePayload('unavailable'))); });
    }
    expect(region()).toHaveTextContent('Integration checks degraded.');
    await advance(9_999);
    expect(serviceFetch).toHaveBeenCalledTimes(1);
    await advance(1);
    expect(serviceFetch).toHaveBeenCalledTimes(2);
    expect(region()).not.toHaveTextContent('Automatic refresh paused.');
  });

  it('retains a stale snapshot during failure and refresh, then recovers manually', async () => {
    render(<View />);
    await advance();
    serviceFetch.mockResolvedValue(res({ error: 'Unavailable' }, false, 503));
    await advance(10_000);
    expect(region()).toHaveTextContent('Stale snapshot.');
    expect(region()).toHaveTextContent('Last known: 12/12 initialized components');
    let resolveRefresh: ((response: Response) => void) | undefined;
    serviceFetch.mockImplementation(() => new Promise<Response>(resolve => { resolveRefresh = resolve; }));
    try {
      fireEvent.click(within(region()).getByRole('button', { name: 'Refresh service status' }));
      expect(resolveRefresh).toBeTypeOf('function');
      expect(region()).toHaveTextContent('Stale snapshot. Refreshing.');
      expect(within(region()).getByRole('button', { name: 'Refresh service status' })).toBeDisabled();
    } finally {
      await act(async () => { resolveRefresh?.(res(servicePayload())); });
    }
    await advance();
    expect(region()).not.toHaveTextContent('Stale snapshot.');
    expect(region()).not.toHaveTextContent('Refreshing.');
  });

  it.each([401, 403])('removes cached content and stops on HTTP %i', async code => {
    render(<View />);
    await advance();
    serviceFetch.mockResolvedValue(res({ detail: 'secret' }, false, code));
    await advance(10_000);
    expect(region()).toHaveTextContent('Access denied. Request appropriate access.');
    expect(region()).not.toHaveTextContent('12/12');
    expect(region()).not.toHaveTextContent('Ward Room');
    await advance(120_000);
    expect(serviceFetch).toHaveBeenCalledTimes(2);
    serviceFetch.mockResolvedValue(res(servicePayload()));
    fireEvent.click(within(region()).getByRole('button', { name: 'Refresh service status' }));
    await advance();
    expect(region()).toHaveTextContent('12/12 initialized components');
  });

  it('stops immediately for authoritative disabled metadata, unlike legacy 503', async () => {
    serviceFetch.mockResolvedValue(res({ error: 'not available', availability: {
      state: 'disabled', code: 'records.disabled', message: 'secret', retryable: false,
    } }, false, 503));
    render(<View />);
    await advance();
    expect(region()).toHaveTextContent('Disabled. Review configuration with the operator.');
    expect(region()).not.toHaveTextContent('secret');
    await advance(120_000);
    expect(serviceFetch).toHaveBeenCalledTimes(1);
  });

  it('retries at 10 and 30 seconds only, survives rerenders, and resets on manual success', async () => {
    serviceFetch.mockResolvedValue(res({ error: 'Unavailable' }, false, 503));
    const view = render(<View />);
    await advance();
    expect(serviceFetch).toHaveBeenCalledTimes(1);
    await advance(9999);
    expect(serviceFetch).toHaveBeenCalledTimes(1);
    view.rerender(<View />);
    await advance(1);
    expect(serviceFetch).toHaveBeenCalledTimes(2);
    await advance(19_999);
    expect(serviceFetch).toHaveBeenCalledTimes(2);
    await advance(1);
    expect(serviceFetch).toHaveBeenCalledTimes(3);
    expect(region()).toHaveTextContent('Automatic refresh paused.');
    view.rerender(<View />);
    await advance(120_000);
    expect(serviceFetch).toHaveBeenCalledTimes(3);
    serviceFetch.mockResolvedValue(res(servicePayload()));
    fireEvent.click(within(region()).getByRole('button', { name: 'Refresh service status' }));
    await advance();
    expect(serviceFetch).toHaveBeenCalledTimes(4);
    await advance(10_000);
    expect(serviceFetch).toHaveBeenCalledTimes(5);
    serviceFetch.mockResolvedValue(res({}, false, 503));
    await advance(10_000);
    await advance(30_000);
    expect(serviceFetch).toHaveBeenCalledTimes(8);
    await advance(60_000);
    expect(serviceFetch).toHaveBeenCalledTimes(8);
  });

  it('bounds hung reads, prevents overlap, and ignores late completion', async () => {
    let resolveOld: ((response: Response) => void) | undefined;
    let oldSignal: AbortSignal | undefined;
    serviceFetch.mockImplementationOnce((_input, init) => {
      oldSignal = init?.signal ?? undefined;
      return new Promise<Response>(resolve => { resolveOld = resolve; });
    });
    try {
      render(<View />);
      await advance(10_000);
      expect(serviceFetch).toHaveBeenCalledTimes(1);
      fireEvent.click(within(region()).getByRole('button', { name: 'Refresh service status' }));
      expect(serviceFetch).toHaveBeenCalledTimes(1);
      await advance(RESOURCE_TIMEOUT_MS - 10_000);
      expect(oldSignal?.aborted).toBe(true);
      expect(region()).toHaveTextContent('Unavailable.');
      await advance(10_000);
      expect(serviceFetch).toHaveBeenCalledTimes(2);
      expect(region()).toHaveTextContent('12/12 initialized components');
    } finally {
      await act(async () => { resolveOld?.(res({ services: [] })); });
    }
    expect(region()).toHaveTextContent('12/12 initialized components');
  });

  it('aborts on unmount, ignores late publication, and reloads on reentry', async () => {
    let resolveOld: ((response: Response) => void) | undefined;
    let oldSignal: AbortSignal | undefined;
    serviceFetch.mockImplementationOnce((_input, init) => {
      oldSignal = init?.signal ?? undefined;
      return new Promise<Response>(resolve => { resolveOld = resolve; });
    });
    try {
      const first = render(<View />);
      expect(serviceFetch).toHaveBeenCalledTimes(1);
      first.unmount();
      expect(oldSignal?.aborted).toBe(true);
    } finally {
      await act(async () => { resolveOld?.(res({ services: [] })); });
    }
    await advance(120_000);
    expect(serviceFetch).toHaveBeenCalledTimes(1);
    render(<View />);
    await advance();
    expect(serviceFetch).toHaveBeenCalledTimes(2);
    expect(region()).toHaveTextContent('12/12 initialized components');
  });

  it('uses current NATS connection with unchanged other rows and historical warnings', async () => {
    const ready = servicePayload();
    const unavailable = servicePayload('unavailable');
    expect(unavailable.services).toEqual(ready.services);
    expect(unavailable.startup_warnings).toEqual(ready.startup_warnings);
    expect(unavailable.integrations.slice(0, 5)).toEqual(ready.integrations.slice(0, 5));
    serviceFetch.mockResolvedValueOnce(res(ready)).mockResolvedValueOnce(res(unavailable)).mockResolvedValue(res(ready));
    render(<View />);
    await advance();
    const row = (): HTMLElement => within(region()).getByRole('listitem', { name: 'NATS connection' });
    expect(row()).toHaveTextContent('Connected.');
    const otherRows = within(region()).getAllByRole('listitem').slice(0, 5).map(entry => entry.textContent);
    await advance(10_000);
    expect(serviceFetch).toHaveBeenCalledTimes(2);
    expect(row()).toHaveTextContent('Unavailable.');
    expect(region()).toHaveTextContent('Integration checks degraded.');
    expect(within(region()).getAllByRole('listitem').slice(0, 5).map(entry => entry.textContent)).toEqual(otherRows);
    await advance(10_000);
    expect(serviceFetch).toHaveBeenCalledTimes(3);
    expect(row()).toHaveTextContent('Connected.');
    expect(region()).not.toHaveTextContent('Integration checks degraded.');
  });
});

/* BF-1216 (#2034 F509): an integration that is off in configuration does not make the line say "degraded". The rows have the shape
 * that `integration_availability` builds (src/probos/routers/readiness.py:67-108). That function never answers `unauthorized` or
 * `failed`, and never `disabled` for the ontology graph: [failed], [refused] and [six off] guard what the page does with them. */
describe('the integration summary (BF-1216)', () => {
  type State = 'initialized' | 'ready' | 'disabled' | 'unauthorized' | 'unavailable' | 'failed';
  const IDS = ['records', 'knowledge_browser', 'skill_requests', 'ontology_graph', 'spatial_layout', 'nats'];
  const SERVICES = 'GET /api/system/services';
  const STATUS = 'GET /api/desktop/status';
  const ACTIVITY = 'GET /api/wardroom/activity?limit=25&sort=recent';
  const AVAILABLE = 'Scoped integration observations available.';
  const DEGRADED = 'Integration checks degraded.';
  const DRAWN: Record<State, string> = {
    initialized: 'Initialized. Read operations have not been checked.',
    ready: 'Connected. JetStream operations have not been checked.',
    disabled: 'Disabled. Review configuration with the operator.',
    unauthorized: 'Access denied. Request appropriate access.',
    unavailable: 'Unavailable. Retry the request.',
    failed: 'Request failed. Retry the request.',
  };

  function observation(id: string, state: State) {
    const feature = id === 'spatial_layout' ? 'spatial_explorer' : id;
    const disconnected = id === 'nats' && state === 'unavailable';
    return {
      state,
      code: disconnected ? 'nats.disconnected' : state === 'ready' ? 'nats.connected' : `${feature}.${state}`,
      message: disconnected ? 'Connection unavailable. Retry the request.' : DRAWN[state],
      retryable: state === 'unavailable',
      id,
      scope: id === 'nats' ? 'connection' : 'initialization',
    };
  }

  let integrations: ReturnType<typeof observation>[] = [];
  let asked: string[] = [];
  let unexpected: string[] = [];

  const network = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const key = `${init?.method ?? 'GET'} ${String(input)}`;
    asked.push(key);
    if (key === SERVICES) return res({ services: servicePayload().services, integrations });
    if (key === STATUS) return res(DESKTOP_OFF);
    if (key === ACTIVITY) return res({ threads: [] });
    unexpected.push(key);
    return res({ detail: 'Not Found' }, false, 404);
  };

  beforeEach(() => {
    asked = [];
    unexpected = [];
    vi.useFakeTimers();
    vi.stubGlobal('fetch', network);
  });

  afterEach(() => {
    cleanup();
    vi.clearAllTimers();
    vi.useRealTimers();
    vi.unstubAllGlobals();
    expect(unexpected).toEqual([]);
  });

  /** Mounts the view over the six states, in the order of IDS, and checks the requests and the rows before a case reads the line. */
  async function open(View: typeof BridgeSystem, states: State[], requests: string[]): Promise<HTMLElement> {
    integrations = IDS.map((id, index) => observation(id, states[index]));
    render(<View />);
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect([...asked].sort(), 'premise: the requests that the view made').toEqual(requests);
    const region = screen.getByRole('region', { name: 'System services' });
    expect(
      within(region).getAllByRole('listitem').map(item => item.textContent?.split('): ')[1]),
      'premise: what each row says',
    ).toEqual(states.map(state => DRAWN[state]));
    return region;
  }

  const line = (region: HTMLElement): string | undefined => within(region).getByRole('status').textContent?.trim();

  it.each<[string, typeof BridgeSystem, string[]]>([
    ['BridgeSystem', BridgeSystem, [SERVICES]],
    ['FullSystem', FullSystem, [STATUS, SERVICES, ACTIVITY]],
  ])('V-1 [%s] with the shipped settings, three integrations off and the others good, the line does not say degraded', async (_name, View, requests) => {
    const region = await open(View, ['initialized', 'disabled', 'disabled', 'initialized', 'disabled', 'ready'], requests);
    expect(line(region)).toBe(AVAILABLE);
    expect(region).toHaveTextContent('Integration observations: 5 initialization checks, 1 current connection check.');
  });

  it.each<[string, State[], string]>([
    ['nothing off', ['initialized', 'initialized', 'initialized', 'initialized', 'initialized', 'ready'], AVAILABLE],
    ['five off', ['disabled', 'disabled', 'disabled', 'initialized', 'disabled', 'disabled'], AVAILABLE],
    ['six off', ['disabled', 'disabled', 'disabled', 'disabled', 'disabled', 'disabled'], AVAILABLE],
    ['nats down', ['initialized', 'disabled', 'disabled', 'initialized', 'disabled', 'unavailable'], DEGRADED],
    ['no service', ['initialized', 'unavailable', 'disabled', 'initialized', 'disabled', 'ready'], DEGRADED],
    ['failed', ['failed', 'disabled', 'disabled', 'initialized', 'disabled', 'ready'], DEGRADED],
    ['refused', ['unauthorized', 'disabled', 'disabled', 'initialized', 'disabled', 'ready'], DEGRADED],
  ])('V-2 [%s] the line follows the states', async (_label, states, expected) => {
    expect(line(await open(BridgeSystem, states, [SERVICES]))).toBe(expected);
  });
});

describe('ServiceReadiness scope population', () => {
  afterEach(() => cleanup());

  const status: ServiceStatusResult = {
    resource: idleResource('/api/system/services'), services: [], summary: 'Scoped observations.',
    population: '0/0 initialized components', paused: false, refresh: () => {},
    integrations: [
      { id: 'records', label: 'Records access', state: 'initialized', scope: 'initialization', message: 'Initialized.' },
      { id: 'knowledge_browser', label: 'Knowledge Browser', state: 'disabled', scope: 'initialization', message: 'Disabled.' },
      { id: 'nats', label: 'NATS', state: 'unavailable', scope: 'connection', message: 'Unavailable.' },
    ],
  };

  it('derives scope counts from supplied validated rows, including unavailable observations', () => {
    const view = render(<ServiceReadiness status={status} />);
    expect(view.container).toHaveTextContent('2 initialization checks, 1 current connection check.');
    expect(view.container).not.toHaveTextContent('5 initialization checks');
    view.rerender(<ServiceReadiness status={{ ...status, integrations: status.integrations.slice(0, 2) }} />);
    expect(view.container).toHaveTextContent('2 initialization checks, 0 current connection checks.');
  });

  it.each([{ integrations: [] }, { integrations: [{ ...status.integrations[0], state: 'unknown' as const }] }])('keeps empty or unknown scopes unknown (%j)', ({ integrations }) => {
    const view = render(<ServiceReadiness status={{ ...status, integrations }} />);
    expect(view.container).toHaveTextContent('Integration observations unavailable.');
    expect(view.container).not.toHaveTextContent('initialization checks');
  });
});

// BF-1121 (#2034 F39): a thread's row changes only when the vessel's answer says that the thread is as asked; any other
// answer, or none, shows under the row. An OK answer is the thread (src/probos/routers/wardroom.py:317-328).
describe("BF-1121 the System view's thread lock shows the vessel's answer", () => {
  const LOCK = '/api/wardroom/threads/thread-1';
  const thread = (locked: boolean) => ({
    id: 'thread-1', title: 'Hull integrity review', author_id: 'laforge', author_callsign: 'LaForge', locked, pinned: false,
    reply_count: 3, channel_name: 'engineering', thread_mode: 'discuss', created_at: 0,
  });
  let originalFetch: typeof global.fetch;

  beforeEach(() => { originalFetch = global.fetch; });
  afterEach(() => {
    cleanup();
    global.fetch = originalFetch;
    window.history.replaceState({}, '', '/');
  });

  /** Mounts the System view with the thread listed as `locked`; `reply` answers the lock's request. */
  async function openThread(locked: boolean, reply: () => Response | Promise<Response>) {
    const router = makeRouter();
    const lockFetch = vi.fn<typeof fetch>().mockImplementation(async () => reply());
    global.fetch = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === LOCK) return lockFetch(input, init);
      if (url.includes('/api/wardroom/activity')) return Promise.resolve(res({ threads: [thread(locked)] }));
      return router(input);
    }) as typeof fetch;
    render(<FullSystem />);
    const control = await screen.findByRole('button', { name: locked ? 'Unlock thread' : 'Lock thread' });
    return { lockFetch, control };
  }

  const ROWS: Array<[string, boolean, () => Response | Promise<Response>, string]> = [
    ['Lock answered with no reason (500)', false, () => new Response('Internal Server Error', { status: 500 }), 'The vessel did not confirm Lock (500). The thread may still have been locked.'],
    ['Unlock with no answer', true, () => Promise.reject(new TypeError('Failed to fetch')), 'Unlock got no answer from the vessel. The thread may still have been unlocked.'],
  ];

  it.each(ROWS)('L-S1 %s: the row stays as it was and shows the text', async (_label, locked, reply, text) => {
    const { lockFetch, control } = await openThread(locked, reply);
    fireEvent.click(control);
    expect(lockFetch).toHaveBeenCalledTimes(1);
    expect((await screen.findByTestId('system-lock-status')).textContent).toBe(text);
    expect(control).toHaveAttribute('title', locked ? 'Unlock thread' : 'Lock thread');
  });

  it('L-S2 while a Lock runs its control is busy and ignores a press, and the earlier text is gone; the row changes with the answer', async () => {
    const releases: Array<(response: Response) => void> = [];
    let calls = 0;
    const { lockFetch, control } = await openThread(false, () => {
      calls += 1;
      return calls === 1
        ? new Response('Internal Server Error', { status: 500 })
        : new Promise<Response>((resolve) => { releases.push(resolve); });
    });
    fireEvent.click(control);
    expect(lockFetch).toHaveBeenCalledTimes(1);
    expect((await screen.findByTestId('system-lock-status')).textContent).toBe('The vessel did not confirm Lock (500). The thread may still have been locked.');
    try {
      fireEvent.click(control);
      expect(lockFetch).toHaveBeenCalledTimes(2);
      expect(control).toHaveAttribute('aria-busy', 'true');
      expect(control).toHaveAttribute('aria-disabled', 'true');
      expect(control).not.toHaveAttribute('disabled');
      expect(control).toHaveAttribute('title', 'Lock thread');
      expect(screen.queryByTestId('system-lock-status')).toBeNull();
      fireEvent.click(control);
      expect(lockFetch).toHaveBeenCalledTimes(2);
    } finally {
      await act(async () => { releases.forEach((release) => { release(res(thread(true))); }); });
    }
    await waitFor(() => {
      expect(control).toHaveAttribute('title', 'Unlock thread');
      expect(control).not.toHaveAttribute('aria-busy');
    });
    expect(screen.queryByTestId('system-lock-status')).toBeNull();
  });

  it.each([
    ['opened with ?token=', '/?token=tok-bf1121', { authorization: 'Bearer tok-bf1121' }],
    ['opened without a token', '/', {}],
  ] as const)('L-S3 a page %s sends one same-origin PATCH with exactly its headers', async (_page, address, authorization) => {
    window.history.replaceState({}, '', address);
    const { lockFetch, control } = await openThread(false, () => res(thread(true)));
    fireEvent.click(control);
    expect(lockFetch).toHaveBeenCalledTimes(1);
    const init = lockFetch.mock.calls[0][1];
    expect({ ...init, headers: Object.fromEntries(new Headers(init?.headers)) }).toEqual({
      method: 'PATCH', body: JSON.stringify({ locked: true }), mode: 'same-origin', redirect: 'error', cache: 'no-store',
      headers: { 'content-type': 'application/json', ...authorization },
    });
    await waitFor(() => expect(control).toHaveAttribute('title', 'Unlock thread'));
  });
});

// BF-1116 (#2034 F37): the System view's Shutdown shows the text for the vessel's answer (src/probos/routers/system.py:384-438).
describe("BF-1116 the System view's Shutdown shows the vessel's answer", () => {
  let originalFetch: typeof global.fetch;
  let shutdownReply: () => Response | Promise<Response>;
  let shutdownFetch: ReturnType<typeof vi.fn<typeof fetch>>;

  beforeEach(() => {
    originalFetch = global.fetch;
    const router = makeRouter();
    shutdownFetch = vi.fn<typeof fetch>().mockImplementation(() => Promise.resolve(shutdownReply()));
    global.fetch = vi.fn((input: RequestInfo | URL, init?: RequestInit) => (
      String(input) === '/api/system/shutdown' ? shutdownFetch(input, init) : router(input)
    )) as typeof fetch;
  });

  afterEach(() => {
    cleanup();
    global.fetch = originalFetch;
  });

  /** Arms the control and confirms it: the second press sends the request. */
  function confirmShutdown(): void {
    const button = screen.getByRole('button', { name: 'SHUTDOWN' });
    fireEvent.click(button);
    fireEvent.click(button);
  }

  const ROWS: Array<[string, () => Response | Promise<Response>, string]> = [
    ['acceptance', () => res({ status: 'shutting_down', reason: '' }), 'The vessel accepted the shutdown request.'],
    ['a refusal (500)', () => res({ detail: 'Internal Server Error' }, false, 500), 'The vessel refused the shutdown request (500).'],
    ['no answer', () => Promise.reject(new TypeError('Failed to fetch')), 'The shutdown request got no answer from the vessel.'],
  ];

  it.each(ROWS)('S-F1 Shutdown answered with %s shows its text', async (_label, reply, text) => {
    shutdownReply = reply;
    render(<FullSystem />);
    confirmShutdown();
    expect(shutdownFetch).toHaveBeenCalledWith('/api/system/shutdown', expect.objectContaining({
      method: 'POST',
      body: JSON.stringify({ reason: '' }),
    }));
    expect((await screen.findByTestId('system-shutdown-status')).textContent).toBe(text);
  });

  it('S-F2 a second request clears the earlier text while it runs; its answer then shows', async () => {
    let release: ((response: Response) => void) | undefined;
    shutdownReply = () => res({ detail: 'Internal Server Error' }, false, 500);
    render(<FullSystem />);
    confirmShutdown();
    expect(shutdownFetch).toHaveBeenCalledTimes(1);
    expect((await screen.findByTestId('system-shutdown-status')).textContent).toBe('The vessel refused the shutdown request (500).');
    shutdownReply = () => new Promise<Response>((resolve) => { release = resolve; });
    try {
      confirmShutdown();
      expect(shutdownFetch).toHaveBeenCalledTimes(2);
      expect(screen.queryByTestId('system-shutdown-status')).toBeNull();
    } finally {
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
