/* AD-1308 S3c M4a (6.7): the hearing block publishes its measured rect in every corner (S3c-D9, F68): edge top in tl and tr,
 * edge bottom in bl and br, and nothing when it renders nothing or unmounts. The real component and stores; jsdom has no layout,
 * so the rect comes from a getBoundingClientRect stub scoped to the block's data-testid, one rect for each corner. Every case
 * puts back the stub, the stores, the globals and every producer. */
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  fixtures,
  installRoutes,
  installSnapshot,
  SNAPSHOT_ROUTES,
  uninstallRoutes,
  type InstalledRoutes,
} from '../../../__tests__/helpers/ad1378Routes';
import { startHearingLink } from '../../../audio/hearingLink';
import { useCameraStore, type IndicatorCorner } from '../../../store/useCameraStore';
import { resetHearingStoreForTests, useHearingStore } from '../../../store/useHearingStore';
import { useScreenStore } from '../../../store/useScreenStore';
import { useStore } from '../../../store/useStore';
import { INSET_PRODUCERS, getInsets, publishInset, type IndicatorRect } from '../../ui/indicatorInset';
import HearingStatus from '../HearingStatus';

vi.mock('../../../audio/hearingLink', () => ({ startHearingLink: vi.fn() }));

const STATE = 'GET /api/hearing/state';
const RECTS: Record<IndicatorCorner, IndicatorRect> = {
  tl: { top: 44, bottom: 96, left: 8, right: 166 },
  tr: { top: 44, bottom: 96, left: 700, right: 1432 },
  bl: { top: 880, bottom: 992, left: 8, right: 166 },
  br: { top: 880, bottom: 992, left: 700, right: 1432 },
};

let routes: InstalledRoutes | undefined;
let rectSpy: ReturnType<typeof vi.spyOn> | undefined;

function stubRegionRects(): void {
  const original = HTMLElement.prototype.getBoundingClientRect;
  rectSpy = vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    const corner = this.getAttribute('data-testid') === 'hearing-status' ? this.getAttribute('data-corner') as IndicatorCorner | null : null;
    const rect = corner === null ? undefined : RECTS[corner];
    return rect
      ? { ...rect, x: rect.left, y: rect.top, width: rect.right - rect.left, height: rect.bottom - rect.top, toJSON: () => ({}) } as DOMRect
      : original.call(this);
  });
}

function serveHearing(): InstalledRoutes {
  const installed = installRoutes({ [STATE]: { body: fixtures.hearingState }, ...SNAPSHOT_ROUTES });
  routes = installed;
  installSnapshot();
  return installed;
}

beforeEach(() => {
  resetHearingStoreForTests();
  useCameraStore.setState({ active: false, indicatorCorner: 'tr' });
  useScreenStore.setState({ active: false });
  useStore.setState({ connected: false, liveGeneration: null, liveSequence: 0, liveRepairEpoch: 0 });
  vi.mocked(startHearingLink).mockReset().mockReturnValue(vi.fn());
  INSET_PRODUCERS.forEach((producer) => publishInset(producer, null));
  stubRegionRects();
});

afterEach(() => {
  cleanup();
  rectSpy?.mockRestore();
  rectSpy = undefined;
  resetHearingStoreForTests();
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  useScreenStore.setState(useScreenStore.getInitialState(), true);
  useStore.setState(useStore.getInitialState(), true);
  INSET_PRODUCERS.forEach((producer) => publishInset(producer, null));
  const installed = routes;
  routes = undefined;
  uninstallRoutes(installed);
});

describe('the hearing block publishes in every corner (S3c-D9, F68)', () => {
  it('6.7-1 a block in bl publishes its rect as hearing, edge bottom', async () => {
    useCameraStore.setState({ indicatorCorner: 'bl' });
    serveHearing();
    expect(getInsets().hearing).toBeUndefined();
    render(<HearingStatus />);
    const region = await screen.findByTestId('hearing-status');
    expect(region).toHaveAttribute('data-corner', 'bl');
    expect(getInsets().hearing).toEqual({ edge: 'bottom', rect: RECTS.bl });
    expect(Object.keys(getInsets())).toEqual(['hearing']);
  });

  it('6.7-2 moving the block bl, tr, br switches the edge bottom, top, bottom', async () => {
    useCameraStore.setState({ indicatorCorner: 'bl' });
    serveHearing();
    render(<HearingStatus />);
    const region = await screen.findByTestId('hearing-status');
    expect(getInsets().hearing).toEqual({ edge: 'bottom', rect: RECTS.bl });

    for (const [corner, edge] of [['tr', 'top'], ['br', 'bottom'], ['tl', 'top']] as const) {
      act(() => useCameraStore.setState({ indicatorCorner: corner }));
      expect(region).toHaveAttribute('data-corner', corner);
      expect(getInsets().hearing).toEqual({ edge, rect: RECTS[corner] });
    }
  });

  it('6.7-3 unmount publishes null in a bottom corner', async () => {
    serveHearing();
    for (const corner of ['bl', 'br'] as const) {
      useCameraStore.setState({ indicatorCorner: corner });
      const { unmount } = render(<HearingStatus />);
      await screen.findByTestId('hearing-status');
      expect(getInsets().hearing).toEqual({ edge: 'bottom', rect: RECTS[corner] });
      unmount();
      expect(getInsets().hearing).toBeUndefined();
    }
  });

  it('6.7-4 a bottom-corner block that renders nothing publishes null', async () => {
    useCameraStore.setState({ indicatorCorner: 'br' });
    const installed = serveHearing();
    const { container } = render(<HearingStatus />);
    await screen.findByTestId('hearing-status');
    expect(getInsets().hearing).toEqual({ edge: 'bottom', rect: RECTS.br });

    // The vessel then reports that hearing is unavailable: the block goes, and what it published goes with it.
    installed.route(STATE, { status: 503, body: fixtures.hearingUnavailable503 });
    await act(async () => { await useHearingStore.getState().load(); });
    await waitFor(() => expect(useHearingStore.getState().status).toBe('unavailable'));
    expect(container).toBeEmptyDOMElement();
    expect(getInsets().hearing).toBeUndefined();
  });
});
