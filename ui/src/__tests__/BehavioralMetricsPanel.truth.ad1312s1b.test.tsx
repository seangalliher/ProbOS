/**
 * AD-1312 S1b (M3): Behavioral Metrics tells an engine that is not running from one that has computed nothing, names its
 * composite with the measures and threads it rests on, says "Not measured" for a snapshot that analysed no thread, and shows a
 * read that failed as a status with Retry, never as raw exception text. The real store and the real panel; `fetch` is stubbed
 * per case with `vi.stubGlobal`. An absence is asserted beside the presence of what stands in its place, so the scan is shown
 * to read the area where the removed text was.
 */
import { describe, it, expect, beforeEach, afterEach, vi, type Mock } from 'vitest';
import { act, render, screen, cleanup, fireEvent } from '@testing-library/react';

import BehavioralMetricsPanel from '../components/BehavioralMetricsPanel';
import { useStore } from '../store/useStore';
import { idleResource } from '../utils/resourceState';

const LATEST = '/api/behavioral-metrics';
const HISTORY = '/api/behavioral-metrics/history?limit=20';

const W17 = 'The behavioral metrics engine is not running.';
const W18 = 'No behavioral metrics computed yet. They are computed during dream cycles from Ward Room threads.';
const W19_TITLE = 'Mean of the measures in this snapshot. Convergence correctness counts only when a convergence was verified.';
const METRICS_FAILED = 'Behavioral metrics: Request failed. Retry the request.';
const METRICS_UNAVAILABLE = 'Behavioral metrics: Unavailable. Retry the request.';
const HISTORY_FAILED = 'Metric history: Request failed. Retry the request.';

const TILE_KEYS = [
  'frame_diversity_score', 'synthesis_rate', 'cross_dept_trigger_rate', 'convergence_correctness_rate', 'anchor_grounded_rate',
] as const;

// What the latest route sends: {"status": "ok", **snapshot.to_dict()} (system.py:714). `to_dict` is `asdict` of
// BehavioralSnapshot, so every member is present, with `null` only for an unverified convergence rate
// (behavioral_metrics.py:38-76).
function snapshot(overrides: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    timestamp: 1_700_000_000.25,
    frame_diversity_score: 0.7,
    frame_diversity_threads: 4,
    department_representation: { engineering: 2, science: 3 },
    synthesis_rate: 0.5,
    synthesis_threads: 3,
    total_novel_elements: 9,
    cross_dept_trigger_rate: 0.3,
    trigger_pairs: [],
    trigger_events: 1,
    convergence_events: 2,
    verified_correct: 1,
    verified_incorrect: 0,
    unverified: 1,
    convergence_correctness_rate: 0.8,
    anchor_grounded_rate: 0.6,
    anchor_independence_score: 0.7,
    anchor_analyzed_threads: 3,
    threads_analyzed: 5,
    behavioral_quality_score: 0.65,
    ...overrides,
  };
}

// A dream cycle with no qualifying thread appends the dataclass defaults (behavioral_metrics.py:206-210; defaults :41-72).
const UNMEASURED = snapshot({
  timestamp: 1_700_000_100.5,
  frame_diversity_score: 0.0,
  frame_diversity_threads: 0,
  department_representation: {},
  synthesis_rate: 0.0,
  synthesis_threads: 0,
  total_novel_elements: 0,
  cross_dept_trigger_rate: 0.0,
  trigger_events: 0,
  convergence_events: 0,
  verified_correct: 0,
  verified_incorrect: 0,
  unverified: 0,
  convergence_correctness_rate: null,
  anchor_grounded_rate: 0.0,
  anchor_independence_score: 0.0,
  anchor_analyzed_threads: 0,
  threads_analyzed: 0,
  behavioral_quality_score: 0.0,
});

const latestBody = (overrides: Record<string, unknown> = {}) => ({ status: 'ok', ...snapshot(overrides) });
const historyBody = (...snapshots: unknown[]) => ({ status: 'ok', count: snapshots.length, snapshots });
// The answers of a route whose engine is not wired (system.py:710,725) and of one that has computed nothing (:713).
const NOT_AVAILABLE = { status: 'not_available', message: 'Behavioral metrics engine not wired' };
const NO_DATA = { status: 'no_data', message: 'No behavioral metrics computed yet' };
const HISTORY_NOT_AVAILABLE = { status: 'not_available', snapshots: [] };

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

interface Routes {
  latest: () => Response | Promise<Response>;
  history: () => Response | Promise<Response>;
}

let routes: Routes;
let fetchMock: Mock<typeof fetch>;

const OK_ROUTES: Routes = { latest: () => json(latestBody()), history: () => json(historyBody()) };

function deferred<T>() {
  let resolve: (value: T) => void = () => undefined;
  const promise = new Promise<T>((onResolve) => { resolve = onResolve; });
  return { promise, resolve };
}

function resetMetrics(): void {
  useStore.setState({
    behavioralMetricsOpen: false,
    behavioralMetricsLoading: false,
    behavioralMetricsLatest: null,
    behavioralMetricsHistory: [],
    behavioralMetricsResource: idleResource(),
    behavioralMetricsHistoryResource: idleResource(),
  });
}

// Unmounting first keeps the store writes below from reaching a mounted panel outside `act`; closing aborts a read still in
// flight and releases the store's one controller, so no case leaves one for the next.
function reset(): void {
  cleanup();
  useStore.getState().closeBehavioralMetrics();
  resetMetrics();
  fetchMock.mockClear();
}

async function mount(next: Routes): Promise<void> {
  routes = next;
  render(<BehavioralMetricsPanel />);
  await act(async () => { await useStore.getState().openBehavioralMetrics(); });
}

async function refresh(): Promise<void> {
  await act(async () => { await useStore.getState().refreshBehavioralMetrics(); });
}

// A control that starts a refresh: the click, then the wait for that refresh to settle (loading is set before the first await).
async function click(element: HTMLElement): Promise<void> {
  await act(async () => {
    fireEvent.click(element);
    await vi.waitFor(() => { expect(useStore.getState().behavioralMetricsLoading).toBe(false); });
  });
}

const panelText = (): string => screen.getByTestId('behavioral-metrics-panel').textContent ?? '';
const statusText = (label: string): string => screen.getByRole('status', { name: `${label} status` }).textContent ?? '';
const score = (key: string): string => screen.getByTestId(`behavioral-score-${key}`).textContent ?? '';
const signalOf = (call: number): AbortSignal | null | undefined => fetchMock.mock.calls[call]?.[1]?.signal;

beforeEach(() => {
  fetchMock = vi.fn<typeof fetch>(async (input) => (String(input) === HISTORY ? routes.history() : routes.latest()));
  vi.stubGlobal('fetch', fetchMock);
  resetMetrics();
});

afterEach(() => {
  reset();
  vi.unstubAllGlobals();
});

describe('Behavioral Metrics truth (AD-1312 S1b)', () => {
  it(`not_available reads W17 with data-reason "not_available", and the panel text holds no "dream cycle (Step 13)"`, async () => {
    await mount({ latest: () => json(NOT_AVAILABLE), history: () => json(HISTORY_NOT_AVAILABLE) });
    const empty = screen.getByTestId('behavioral-metrics-empty');
    expect(empty.getAttribute('data-reason')).toBe('not_available');
    expect(empty.textContent).toBe(W17);
    expect(panelText()).toContain(W17);
    expect(panelText()).not.toContain('dream cycle (Step 13)');
    // An engine that is not running is an answer, not a failed read: no status line, no Retry, no tiles.
    expect(screen.queryByRole('status')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Retry Behavioral metrics' })).toBeNull();
    expect(screen.queryByTestId('behavioral-metrics-tiles')).toBeNull();
  });

  it(`no_data reads W18 with data-reason "no_data"`, async () => {
    await mount({ latest: () => json(NO_DATA), history: () => json(historyBody()) });
    const empty = screen.getByTestId('behavioral-metrics-empty');
    expect(empty.getAttribute('data-reason')).toBe('no_data');
    expect(empty.textContent).toBe(W18);
    expect(panelText()).not.toContain(W17);
    expect(screen.queryByRole('status')).toBeNull();
    expect(screen.queryByTestId('behavioral-metrics-tiles')).toBeNull();
  });

  it(`the composite reads "COMPOSITE", "65%" and "(5 measures, 5 threads)"; with convergence null "(4 measures, 5 threads)"; never "QUALITY"`, async () => {
    await mount({
      latest: () => json(latestBody({ behavioral_quality_score: 0.65, convergence_correctness_rate: 0.8, threads_analyzed: 5 })),
      history: () => json(historyBody()),
    });
    let composite = screen.getByTestId('behavioral-metrics-composite');
    expect(composite.textContent).toContain('COMPOSITE');
    expect(composite.textContent).toContain('65%');
    expect(composite.textContent).toContain('(5 measures, 5 threads)');
    expect(composite.getAttribute('title')).toBe(W19_TITLE);
    expect(panelText()).not.toContain('QUALITY');

    routes.latest = () => json(latestBody({ behavioral_quality_score: 0.65, convergence_correctness_rate: null, threads_analyzed: 5 }));
    await refresh();
    composite = screen.getByTestId('behavioral-metrics-composite');
    expect(composite.textContent).toContain('65%');
    expect(composite.textContent).toContain('(4 measures, 5 threads)');
    expect(composite.textContent).not.toContain('5 measures');
    expect(panelText()).not.toContain('QUALITY');
  });

  it(`threads_analyzed 0: the composite reads "Not measured (0 threads)", every tile score reads "Not measured", and no "0%" or "0.00" appears`, async () => {
    const zeros = {
      frame_diversity_score: 0, synthesis_rate: 0, cross_dept_trigger_rate: 0, convergence_correctness_rate: 0,
      anchor_grounded_rate: 0, behavioral_quality_score: 0,
    };
    // The same zeros on a snapshot that analysed five threads are measurements: the text the scan looks for is there.
    await mount({ latest: () => json(latestBody({ ...zeros, threads_analyzed: 5 })), history: () => json(historyBody()) });
    expect(panelText()).toContain('0%');
    expect(panelText()).toContain('0.00');
    expect(score('frame_diversity_score')).toBe('0.00');

    routes.latest = () => json({ status: 'ok', ...UNMEASURED });
    await refresh();
    expect(screen.getByTestId('behavioral-metrics-composite').textContent).toContain('Not measured (0 threads)');
    for (const key of TILE_KEYS) expect(score(key)).toBe('Not measured');
    expect(panelText()).not.toContain('0%');
    expect(panelText()).not.toContain('0.00');
  });

  it('history with two measured snapshots and one with threads_analyzed 0 draws a polyline of two points', async () => {
    const measured = (value: number) => snapshot({
      frame_diversity_score: value, synthesis_rate: value, cross_dept_trigger_rate: value,
      convergence_correctness_rate: value, anchor_grounded_rate: value,
    });
    await mount({
      latest: () => json(latestBody()),
      history: () => json(historyBody(measured(0.2), UNMEASURED, measured(0.8))),
    });
    // The store keeps all three validated snapshots; the panel leaves the one that analysed no thread off the trend.
    expect(useStore.getState().behavioralMetricsHistory).toHaveLength(3);
    for (const key of TILE_KEYS) {
      const points = screen.getByTestId(`behavioral-sparkline-${key}`).querySelector('polyline')?.getAttribute('points') ?? '';
      expect(points.trim().split(/\s+/), key).toHaveLength(2);
    }
  });

  it('the panel text holds no "AD-" and no "Step 13"', async () => {
    const states: Array<{ name: string; routes: Routes; shown: string }> = [
      { name: 'measured', routes: { latest: () => json(latestBody()), history: () => json(historyBody(snapshot())) }, shown: 'Frame Diversity' },
      { name: 'not_available', routes: { latest: () => json(NOT_AVAILABLE), history: () => json(HISTORY_NOT_AVAILABLE) }, shown: W17 },
      { name: 'no_data', routes: { latest: () => json(NO_DATA), history: () => json(historyBody()) }, shown: W18 },
      { name: 'failed', routes: { latest: () => json({ detail: 'broken' }, 500), history: () => json(historyBody()) }, shown: METRICS_FAILED },
    ];
    for (const state of states) {
      reset();
      await mount(state.routes);
      expect(panelText(), state.name).toContain(state.shown);
      expect(panelText(), state.name).not.toMatch(/AD-/);
      expect(panelText(), state.name).not.toContain('Step 13');
    }
  });

  it(`a 500 latest read with a JSON body, and a 200 complete snapshot with no status, each show "Behavioral metrics: Request failed. Retry the request." and no tiles`, async () => {
    // A good snapshot answered 200 shows tiles, so the four refusals below are the answer's doing, not the fixture's.
    await mount(OK_ROUTES);
    expect(screen.getByTestId('behavioral-metrics-tiles')).toBeTruthy();
    expect(score('frame_diversity_score')).toBe('0.70');

    // The same snapshot answered 500 is refused for its status, the same complete snapshot answered 200 with no `status` for its missing status (the route always sends 'ok', system.py:714), and a 200 whose body is no snapshot for its body: each is a failed read with the status and Retry.
    for (const answer of [() => json(latestBody(), 500), () => json(snapshot()), () => json({ detail: 'Not Found' }), () => json({ status: 'ok' })]) {
      reset();
      await mount({ latest: answer, history: () => json(historyBody()) });
      expect(statusText('Behavioral metrics')).toContain(METRICS_FAILED);
      expect(screen.getByRole('button', { name: 'Retry Behavioral metrics' })).toBeTruthy();
      expect(screen.queryByTestId('behavioral-metrics-tiles')).toBeNull();
      expect(screen.queryByTestId('behavioral-metrics-composite')).toBeNull();
      expect(screen.queryByTestId('behavioral-metrics-empty')).toBeNull();
      expect(useStore.getState().behavioralMetricsLatest).toBeNull();
    }
  });

  it(`a thrown read shows "Behavioral metrics: Unavailable. Retry the request." and no exception text; Retry Behavioral metrics reads both routes again`, async () => {
    const thrown = new Error('socket hang up ECONNRESET 10.0.0.7');
    await mount({ latest: () => { throw thrown; }, history: () => { throw thrown; } });
    expect(statusText('Behavioral metrics')).toContain(METRICS_UNAVAILABLE);
    expect(panelText()).not.toContain('ECONNRESET');
    expect(panelText()).not.toContain('socket hang up');
    expect(screen.queryByTestId('behavioral-metrics-tiles')).toBeNull();
    expect(fetchMock.mock.calls.map((call) => String(call[0]))).toEqual([LATEST, HISTORY]);

    routes = OK_ROUTES;
    await click(screen.getByRole('button', { name: 'Retry Behavioral metrics' }));
    expect(fetchMock.mock.calls.slice(2).map((call) => String(call[0])).sort()).toEqual([HISTORY, LATEST].sort());
    expect(screen.queryByRole('status')).toBeNull();
    expect(score('frame_diversity_score')).toBe('0.70');
  });

  it(`a history whose snapshots hold null is a failed history read: "Metric history: Request failed. Retry the request." shows, the tiles render from latest, and nothing throws`, async () => {
    const withoutRate: Record<string, unknown> = snapshot();
    delete withoutRate.synthesis_rate;
    // A null member would throw in the panel's trend filter; the validator refuses it and the three other malformed members alike.
    for (const member of [null, 'a string', snapshot({ threads_analyzed: '5' }), withoutRate]) {
      reset();
      await mount({ latest: () => json(latestBody()), history: () => json({ status: 'ok', count: 2, snapshots: [snapshot(), member] }) });
      expect(statusText('Metric history')).toContain(HISTORY_FAILED);
      expect(screen.getByRole('button', { name: 'Retry Metric history' })).toBeTruthy();
      expect(screen.queryByRole('status', { name: 'Behavioral metrics status' })).toBeNull();
      expect(score('frame_diversity_score')).toBe('0.70');
      expect(useStore.getState().behavioralMetricsHistory).toEqual([]);
    }
    // The same two-member history with a valid second member is read: the failure above is the member's.
    reset();
    await mount({ latest: () => json(latestBody()), history: () => json(historyBody(snapshot(), snapshot())) });
    expect(screen.queryByRole('status')).toBeNull();
    expect(useStore.getState().behavioralMetricsHistory).toHaveLength(2);
  });

  it(`a refresh that fails after a successful one keeps the tiles and shows "Stale: showing last successful result."`, async () => {
    // Measured history, so a failed refresh that dropped it would be seen in the store and on the trend lines.
    const measured = (timestamp: number, value: number) => snapshot({
      timestamp, frame_diversity_score: value, synthesis_rate: value, cross_dept_trigger_rate: value,
      convergence_correctness_rate: value, anchor_grounded_rate: value,
    });
    const seeded = [measured(1, 0.2), measured(2, 0.5), measured(3, 0.8)];
    await mount({ latest: () => json(latestBody()), history: () => json(historyBody(...seeded)) });
    expect(score('frame_diversity_score')).toBe('0.70');
    expect(useStore.getState().behavioralMetricsHistory).toHaveLength(3);
    expect(useStore.getState().behavioralMetricsHistory.every((entry) => entry.threads_analyzed > 0)).toBe(true);
    for (const key of TILE_KEYS) {
      const points = screen.getByTestId(`behavioral-sparkline-${key}`).querySelector('polyline')?.getAttribute('points') ?? '';
      expect(points.trim().split(/\s+/), key).toHaveLength(3);
    }
    const before = useStore.getState().behavioralMetricsLatest;
    const historyBefore = useStore.getState().behavioralMetricsHistory;

    routes = { latest: () => json({ detail: 'down' }, 500), history: () => json({ detail: 'down' }, 500) };
    await click(screen.getByTestId('behavioral-metrics-refresh'));
    expect(statusText('Behavioral metrics')).toContain(METRICS_FAILED);
    expect(statusText('Behavioral metrics')).toContain('Stale: showing last successful result.');
    expect(score('frame_diversity_score')).toBe('0.70');
    expect(screen.getByTestId('behavioral-metrics-composite').textContent).toContain('65%');
    expect(useStore.getState().behavioralMetricsLatest).toBe(before);
    expect(useStore.getState().behavioralMetricsHistory).toBe(historyBefore);
    expect(useStore.getState().behavioralMetricsHistory).toHaveLength(3);
    for (const key of TILE_KEYS) {
      const points = screen.getByTestId(`behavioral-sparkline-${key}`).querySelector('polyline')?.getAttribute('points') ?? '';
      expect(points.trim().split(/\s+/), key).toHaveLength(3);
    }
  });

  it(`a second refresh supersedes the first: the first's late answer never lands, its signal is aborted, and latest is the second's snapshot`, async () => {
    const lateLatest = deferred<Response>();
    const lateHistory = deferred<Response>();
    let latestCalls = 0;
    let historyCalls = 0;
    routes = {
      latest: () => (++latestCalls === 1 ? lateLatest.promise : json(latestBody({ frame_diversity_score: 0.77 }))),
      history: () => (++historyCalls === 1 ? lateHistory.promise : json(historyBody())),
    };
    render(<BehavioralMetricsPanel />);
    let first: Promise<void> = Promise.resolve();
    await act(async () => { first = useStore.getState().openBehavioralMetrics(); });
    expect(fetchMock.mock.calls.map((call) => String(call[0]))).toEqual([LATEST, HISTORY]);
    expect(useStore.getState().behavioralMetricsLoading).toBe(true);
    expect(signalOf(0)?.aborted).toBe(false);
    expect(signalOf(1)?.aborted).toBe(false);

    await refresh();
    expect(fetchMock.mock.calls.map((call) => String(call[0]))).toEqual([LATEST, HISTORY, LATEST, HISTORY]);
    expect(signalOf(0)?.aborted).toBe(true);
    expect(signalOf(1)?.aborted).toBe(true);
    expect(signalOf(2)?.aborted).toBe(false);
    expect(useStore.getState().behavioralMetricsLatest?.frame_diversity_score).toBe(0.77);
    expect(useStore.getState().behavioralMetricsLoading).toBe(false);
    expect(score('frame_diversity_score')).toBe('0.77');

    // The first refresh's answers arrive after the second has settled: they change no field.
    await act(async () => {
      lateLatest.resolve(json(latestBody({ frame_diversity_score: 0.11 })));
      lateHistory.resolve(json(historyBody(snapshot(), snapshot(), snapshot())));
      await first;
    });
    expect(useStore.getState().behavioralMetricsLatest?.frame_diversity_score).toBe(0.77);
    expect(useStore.getState().behavioralMetricsHistory).toEqual([]);
    expect(useStore.getState().behavioralMetricsLoading).toBe(false);
    expect(useStore.getState().behavioralMetricsResource.status).toBe('ready');
    expect(score('frame_diversity_score')).toBe('0.77');
  });

  it('closing the panel aborts an in-flight read and leaves loading false; reopening reads again', async () => {
    const heldLatest = deferred<Response>();
    const heldHistory = deferred<Response>();
    let held = true;
    routes = {
      latest: () => (held ? heldLatest.promise : json(latestBody())),
      history: () => (held ? heldHistory.promise : json(historyBody())),
    };
    render(<BehavioralMetricsPanel />);
    let opening: Promise<void> = Promise.resolve();
    await act(async () => { opening = useStore.getState().openBehavioralMetrics(); });
    expect(useStore.getState().behavioralMetricsLoading).toBe(true);
    expect(signalOf(0)?.aborted).toBe(false);
    expect(signalOf(1)?.aborted).toBe(false);

    await act(async () => { fireEvent.click(screen.getByTestId('behavioral-metrics-close')); });
    expect(useStore.getState().behavioralMetricsOpen).toBe(false);
    expect(useStore.getState().behavioralMetricsLoading).toBe(false);
    expect(signalOf(0)?.aborted).toBe(true);
    expect(signalOf(1)?.aborted).toBe(true);

    // The aborted read's answers arrive after the close: nothing is written.
    await act(async () => {
      heldLatest.resolve(json(latestBody({ frame_diversity_score: 0.11 })));
      heldHistory.resolve(json(historyBody(snapshot())));
      await opening;
    });
    expect(useStore.getState().behavioralMetricsLatest).toBeNull();
    expect(useStore.getState().behavioralMetricsHistory).toEqual([]);
    expect(useStore.getState().behavioralMetricsLoading).toBe(false);

    held = false;
    await act(async () => { await useStore.getState().openBehavioralMetrics(); });
    expect(fetchMock).toHaveBeenCalledTimes(4);
    expect(useStore.getState().behavioralMetricsOpen).toBe(true);
    expect(useStore.getState().behavioralMetricsLoading).toBe(false);
    expect(score('frame_diversity_score')).toBe('0.70');
  });

  it('a refresh answered no_data, and one answered not_available, each clear the snapshot and its tiles and show their own reason', async () => {
    await mount(OK_ROUTES);
    for (const empty of [{ body: NO_DATA, reason: 'no_data', text: W18 }, { body: NOT_AVAILABLE, reason: 'not_available', text: W17 }]) {
      // The tiles are on screen before each refresh: their absence after it is the answer's doing.
      routes = OK_ROUTES;
      await refresh();
      expect(screen.getByTestId('behavioral-metrics-tiles')).toBeTruthy();
      expect(useStore.getState().behavioralMetricsLatest).not.toBeNull();

      routes = { latest: () => json(empty.body), history: () => json(historyBody()) };
      await refresh();
      expect(useStore.getState().behavioralMetricsLatest).toBeNull();
      expect(screen.queryByTestId('behavioral-metrics-tiles')).toBeNull();
      expect(screen.queryByTestId('behavioral-metrics-composite')).toBeNull();
      const reason = screen.getByTestId('behavioral-metrics-empty');
      expect(reason.getAttribute('data-reason')).toBe(empty.reason);
      expect(reason.textContent).toBe(empty.text);
    }
  });

  it('a refresh whose history answer is empty replaces the stored history with none, and the trend lines fall back to the baseline', async () => {
    const measured = (timestamp: number, value: number) => snapshot({
      timestamp, frame_diversity_score: value, synthesis_rate: value, cross_dept_trigger_rate: value,
      convergence_correctness_rate: value, anchor_grounded_rate: value,
    });
    await mount({ latest: () => json(latestBody()), history: () => json(historyBody(measured(1, 0.2), measured(2, 0.5), measured(3, 0.8))) });
    expect(useStore.getState().behavioralMetricsHistory).toHaveLength(3);
    for (const key of TILE_KEYS) {
      const points = screen.getByTestId(`behavioral-sparkline-${key}`).querySelector('polyline')?.getAttribute('points') ?? '';
      expect(points.trim().split(/\s+/), key).toHaveLength(3);
    }

    routes = { latest: () => json(latestBody()), history: () => json(historyBody()) };
    await refresh();
    expect(useStore.getState().behavioralMetricsHistoryResource.status).toBe('empty');
    expect(useStore.getState().behavioralMetricsHistory).toEqual([]);
    expect(score('frame_diversity_score')).toBe('0.70');
    for (const key of TILE_KEYS) {
      const sparkline = screen.getByTestId(`behavioral-sparkline-${key}`);
      expect(sparkline.querySelector('path'), key).not.toBeNull();
      expect(sparkline.querySelector('polyline'), key).toBeNull();
    }
  });

  it('a history member with a bad timestamp, a negative thread count, a bad department value or a non-finite rate is a failed history read', async () => {
    // `JSON.stringify` turns Infinity into null, so a stringified fixture cannot hold one;
    // this helper's `json()` resolves the body as it is, which keeps the Infinity the validator must refuse.
    const raw = (body: unknown): Response => ({ ok: true, status: 200, json: async () => body }) as unknown as Response;
    const members: Array<{ name: string; member: Record<string, unknown> }> = [
      { name: 'null timestamp', member: snapshot({ timestamp: null }) },
      { name: 'string timestamp', member: snapshot({ timestamp: '1700000000' }) },
      { name: 'negative threads_analyzed', member: snapshot({ threads_analyzed: -1 }) },
      { name: 'string department value', member: snapshot({ department_representation: { engineering: 'two' } }) },
      { name: 'null department value', member: snapshot({ department_representation: { engineering: null } }) },
      { name: 'Infinity rate', member: snapshot({ frame_diversity_score: Infinity }) },
    ];
    // The same two-member history with a valid second member, delivered the same way, is read.
    reset();
    await mount({ latest: () => json(latestBody()), history: () => raw(historyBody(snapshot(), snapshot())) });
    expect(screen.queryByRole('status')).toBeNull();
    expect(useStore.getState().behavioralMetricsHistory).toHaveLength(2);
    for (const { name, member } of members) {
      reset();
      const body = { status: 'ok', count: 2, snapshots: [snapshot(), member] };
      await mount({ latest: () => json(latestBody()), history: () => raw(body) });
      expect(statusText('Metric history'), name).toContain(HISTORY_FAILED);
      expect(screen.getByRole('button', { name: 'Retry Metric history' }), name).toBeTruthy();
      expect(screen.queryByRole('status', { name: 'Behavioral metrics status' }), name).toBeNull();
      expect(score('frame_diversity_score'), name).toBe('0.70');
      expect(useStore.getState().behavioralMetricsHistory, name).toEqual([]);
    }
  });

  it('a refused history read shows its own Metric history status for unavailable, unauthorized and disabled while the tiles render from latest', async () => {
    const disabled = { availability: { state: 'disabled', code: 'x', message: 'm', retryable: false } };
    const refusals = [
      { name: '503', answer: () => json({ detail: 'busy' }, 503), text: 'Metric history: Unavailable. Retry the request.' },
      { name: '403', answer: () => json({ detail: 'no' }, 403), text: 'Metric history: Access denied. Request appropriate access.' },
      { name: 'disabled', answer: () => json(disabled), text: 'Metric history: Disabled. Review configuration with the operator.' },
    ];
    for (const refusal of refusals) {
      reset();
      await mount({ latest: () => json(latestBody()), history: refusal.answer });
      expect(statusText('Metric history'), refusal.name).toContain(refusal.text);
      expect(screen.queryByRole('status', { name: 'Behavioral metrics status' }), refusal.name).toBeNull();
      expect(score('frame_diversity_score'), refusal.name).toBe('0.70');
      expect(useStore.getState().behavioralMetricsHistory, refusal.name).toEqual([]);
    }
  });
});
