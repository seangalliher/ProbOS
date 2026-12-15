/**
 * AD-1312 S4 (S4-D10, S4-D15), section 6.10: Metrics and the Ship's Locker join the one overlay lifecycle. Each case renders an opener
 * button beside the real panel over the real store (a case opens a panel by setting its store flag, so no route is read for Metrics),
 * and a focus case asserts its premise (the panel took focus from the opener) before the key or press that returns it. The Locker's
 * catalog cases stub `fetch` with real `Response` objects, so the real `fetchCatalog` and its validator run. Both panels read and
 * write the main store and nothing else, so the `afterEach` restores their flags and read resources, unstubs `fetch` and cleans up.
 */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import BehavioralMetricsPanel from '../components/BehavioralMetricsPanel';
import { ShipsLockerPanel, type Catalog, type PackDetail, type PackInfo, type PacksInventory } from '../components/bridge/ShipsLockerPanel';
import { useStore } from '../store/useStore';
import { idleResource } from '../utils/resourceState';

type Patch = Partial<ReturnType<typeof useStore.getState>>;

const OPEN_METRICS: Patch = { behavioralMetricsOpen: true };
const OPEN_LOCKER: Patch = { shipsLockerOpen: true };

const DISABLED: PacksInventory = { enabled: false, packs: [], counts: { total: 0, valid: 0, error: 0 } };
const catalog = (): Catalog => ({
  tools: [{ id: 'file_reader', name: 'File Reader', origin: 'built_in', held_by: ['ezri'] }],
  skills: [], mesh_intents: [], mcp_servers: [],
  counts: { tools: 1, skills: 0, mesh_intents: 0, mcp_servers: 0 },
});

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

function resetStore(): void {
  useStore.setState({
    behavioralMetricsOpen: false, behavioralMetricsLoading: false, behavioralMetricsLatest: null, behavioralMetricsHistory: [],
    behavioralMetricsResource: idleResource(), behavioralMetricsHistoryResource: idleResource(),
    shipsLockerOpen: false,
  });
}

/** The opener holds focus when a panel opens, as the control that opens it does. */
function openFrom(opener: HTMLElement, patch: Patch): void {
  act(() => { opener.focus(); });
  act(() => { useStore.setState(patch); });
}

const metricsPanel = (): HTMLElement => screen.getByTestId('behavioral-metrics-panel');
const lockerPanel = (): HTMLElement => screen.getByTestId('ships-locker-panel');

/** `/api/tools/catalog` answers its scripted replies in order (the last repeats); the count is how many reads were made. */
function stubCatalog(...replies: Array<() => Response>): { reads: () => number } {
  let reads = 0;
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL): Promise<Response> => {
    if (String(input) !== '/api/tools/catalog') return json({ detail: 'not stubbed' }, 404);
    const reply = replies[Math.min(reads, replies.length - 1)];
    reads += 1;
    return reply();
  }));
  return { reads: () => reads };
}

beforeEach(() => {
  resetStore();
});

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.unstubAllGlobals();
  resetStore();
});

describe('Metrics and the Ship\'s Locker lifecycle (AD-1312 S4, 6.10)', () => {
  it('6.10-1 Metrics: Escape on the panel closes it and returns focus to the opener; Escape on window with focus outside leaves it open; its Close button closes it and returns focus', async () => {
    const user = userEvent.setup();
    render(<><button type="button" data-testid="opener">Open metrics</button><BehavioralMetricsPanel /></>);
    const opener = screen.getByTestId('opener');

    openFrom(opener, OPEN_METRICS);
    // Premise: the panel took focus from the opener, so the key below is pressed inside it.
    expect(document.activeElement).toBe(metricsPanel());
    await user.keyboard('{Escape}');
    expect(useStore.getState().behavioralMetricsOpen).toBe(false);
    expect(screen.queryByTestId('behavioral-metrics-panel')).toBeNull();
    expect(opener).toHaveFocus();

    openFrom(opener, OPEN_METRICS);
    act(() => { opener.focus(); });
    // Premise: the panel is open and focus is outside it, so a window-level Escape is the only thing that could close it.
    expect(metricsPanel()).toBeInTheDocument();
    expect(opener).toHaveFocus();
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(useStore.getState().behavioralMetricsOpen).toBe(true);
    expect(metricsPanel()).toBeInTheDocument();

    act(() => { useStore.setState({ behavioralMetricsOpen: false }); });
    openFrom(opener, OPEN_METRICS);
    await user.click(screen.getByRole('button', { name: 'Close behavioral metrics' }));
    expect(useStore.getState().behavioralMetricsOpen).toBe(false);
    expect(screen.queryByTestId('behavioral-metrics-panel')).toBeNull();
    expect(opener).toHaveFocus();

    // A Retry that starts another read removes its own button: focus must stay inside the panel, or Escape no longer closes it.
    let hold = false;
    vi.stubGlobal('fetch', vi.fn((): Promise<Response> => (hold ? new Promise<Response>(() => undefined) : Promise.resolve(json({ detail: 'down' }, 503)))));
    for (const name of ['Retry Behavioral metrics', 'Retry Metric history']) {
      hold = false;
      act(() => { resetStore(); });
      openFrom(opener, OPEN_METRICS);
      await act(async () => { await useStore.getState().refreshBehavioralMetrics(); });
      const retry = await screen.findByRole('button', { name });
      hold = true;
      await user.click(retry);
      // Premise: the read Retry started is pending and its button is gone, so what held focus was removed with it.
      expect(useStore.getState().behavioralMetricsLoading).toBe(true);
      expect(screen.queryByRole('button', { name })).toBeNull();
      expect(metricsPanel().contains(document.activeElement), name).toBe(true);
      await user.keyboard('{Escape}');
      expect(useStore.getState().behavioralMetricsOpen, name).toBe(false);
    }
  });

  it('6.10-2 Metrics: Refresh and Close are buttons named by N2 whose style ends with the 24 px floors, and the header they sit in wraps', () => {
    render(<><button type="button" data-testid="opener">Open metrics</button><BehavioralMetricsPanel /></>);
    openFrom(screen.getByTestId('opener'), OPEN_METRICS);

    const refresh = screen.getByRole('button', { name: 'Refresh behavioral metrics' });
    const close = screen.getByRole('button', { name: 'Close behavioral metrics' });
    expect([refresh.getAttribute('data-testid'), close.getAttribute('data-testid')]).toEqual(['behavioral-metrics-refresh', 'behavioral-metrics-close']);
    for (const button of [refresh, close]) {
      expect(button.tagName).toBe('BUTTON');
      expect(button.style.cssText.endsWith('box-sizing: border-box; min-width: 24px; min-height: 24px;')).toBe(true);
    }
    const header = metricsPanel().firstElementChild as HTMLElement;
    expect(header.contains(refresh) && header.contains(close)).toBe(true);
    expect(header.style.flexWrap).toBe('wrap');
  });

  it('6.10-3 Locker: Escape on the panel closes it with focus returned, it starts under the band, and its Close button closes it with focus returned', async () => {
    const user = userEvent.setup();
    const deps = { fetchCatalog: async () => catalog(), fetchPacks: async () => DISABLED };
    render(<><button type="button" data-testid="opener">Open locker</button><ShipsLockerPanel deps={deps} /></>);
    const opener = screen.getByTestId('opener');

    openFrom(opener, OPEN_LOCKER);
    await screen.findByTestId('locker-tool-file_reader');
    expect(lockerPanel().style.top).toBe('40px');
    // Premise: the panel took focus from the opener, so the key below is pressed inside it.
    expect(document.activeElement).toBe(lockerPanel());
    await user.keyboard('{Escape}');
    expect(useStore.getState().shipsLockerOpen).toBe(false);
    expect(screen.queryByTestId('ships-locker-panel')).toBeNull();
    expect(opener).toHaveFocus();

    openFrom(opener, OPEN_LOCKER);
    await screen.findByTestId('locker-tool-file_reader');
    await user.click(screen.getByRole('button', { name: 'Close Ship\'s Locker' }));
    expect(useStore.getState().shipsLockerOpen).toBe(false);
    expect(screen.queryByTestId('ships-locker-panel')).toBeNull();
    expect(opener).toHaveFocus();

    // A Retry that starts another read removes its own button: focus must stay inside the panel, or Escape no longer closes it.
    cleanup();
    resetStore();
    const pack: PackInfo = { name: 'alpha', version: '1.0', description: 'first pack', ok: true };
    const longPack: PackInfo = { name: 'p'.repeat(64), version: '1.0', description: 'long name', ok: true };
    let packReads = 0;
    let detailReads = 0;
    const retryDeps = {
      fetchCatalog: async () => catalog(),
      fetchPacks: (): Promise<PacksInventory> => {
        packReads += 1;
        if (packReads === 1) return Promise.reject(new Error('down'));
        if (packReads === 2) return new Promise<PacksInventory>(() => undefined);
        return Promise.resolve({ enabled: true, packs: [pack, longPack], counts: { total: 2, valid: 2, error: 0 } });
      },
      fetchPackDetail: (): Promise<PackDetail> => {
        detailReads += 1;
        return detailReads === 2 ? new Promise<PackDetail>(() => undefined) : Promise.reject(new Error('down'));
      },
    };
    render(<ShipsLockerPanel deps={retryDeps} />);
    act(() => { useStore.setState(OPEN_LOCKER); });
    await screen.findByTestId('locker-tool-file_reader');

    const retryPacks = await screen.findByRole('button', { name: 'Retry Capability packs' });
    await user.click(retryPacks);
    // Premise: the pack-list read Retry started is pending and its button is gone.
    expect(packReads).toBe(2);
    expect(screen.queryByRole('button', { name: 'Retry Capability packs' })).toBeNull();
    expect(lockerPanel().contains(document.activeElement)).toBe(true);
    await user.keyboard('{Escape}');
    expect(useStore.getState().shipsLockerOpen).toBe(false);

    act(() => { useStore.setState(OPEN_LOCKER); });
    const expander = await screen.findByTestId('locker-pack-expand-alpha');
    // The expander holds the 160 px name column the parent's button held: `Button` forces min-width to its floor, so the column is a flex basis.
    expect(expander.style.flexBasis).toBe('160px');
    // The longest name a manifest accepts (64 characters) wraps inside that column instead of widening it.
    const longExpander = screen.getByTestId(`locker-pack-expand-${longPack.name}`);
    expect(longExpander.style.overflowWrap).toBe('anywhere');
    expect(longExpander.style.flexBasis).toBe('160px');
    await user.click(expander);
    const retryDetail = await screen.findByRole('button', { name: 'Retry Pack components' });
    await user.click(retryDetail);
    // Premise: the components read Retry started is pending and its button is gone.
    expect(detailReads).toBe(2);
    expect(screen.queryByRole('button', { name: 'Retry Pack components' })).toBeNull();
    expect(lockerPanel().contains(document.activeElement)).toBe(true);
    await user.keyboard('{Escape}');
    expect(useStore.getState().shipsLockerOpen).toBe(false);
  });

  it('6.10-4 Locker: a 503 catalog read says so, and Retry focuses the Locker catalog region and reads again; a holder that is not text is a failed read, never a render error', async () => {
    const user = userEvent.setup();
    const deps = { fetchPacks: async () => DISABLED };
    const ship = stubCatalog(() => json({ detail: 'down' }, 503), () => json(catalog()));
    render(<ShipsLockerPanel deps={deps} />);
    act(() => { useStore.setState(OPEN_LOCKER); });

    expect(await screen.findByText('Locker catalog: Unavailable. Retry the request.')).toBeInTheDocument();
    const region = screen.getByRole('region', { name: 'Locker catalog' });
    const retry = screen.getByRole('button', { name: 'Retry Locker catalog' });
    act(() => { retry.focus(); });
    // Premise: focus is on Retry, not on the region, so the region holding it afterwards is what Retry's press did.
    expect(region).not.toHaveFocus();
    await user.click(retry);
    expect(region).toHaveFocus();
    // The same selector finds the row once a read succeeds, so its absence below is the validator's doing.
    expect(await screen.findByTestId('locker-tool-file_reader')).toBeInTheDocument();
    expect(ship.reads()).toBe(2);
    expect(region).toHaveFocus();

    cleanup();
    resetStore();
    const hostile = { ...catalog(), tools: [{ id: 'file_reader', name: 'File Reader', origin: 'built_in', held_by: [3] }] };
    stubCatalog(() => json(hostile));
    render(<ShipsLockerPanel deps={deps} />);
    act(() => { useStore.setState(OPEN_LOCKER); });

    expect(await screen.findByText('Locker catalog: Request failed. Retry the request.')).toBeInTheDocument();
    expect(screen.queryByTestId('locker-tool-file_reader')).toBeNull();
  });
});
