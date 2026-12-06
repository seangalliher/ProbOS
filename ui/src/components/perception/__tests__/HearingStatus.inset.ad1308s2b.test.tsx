/* AD-1308 S2b M2 (6.4): the hearing block publishes its measured rect for the Bridge and the room to clear. */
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
import { useCameraStore } from '../../../store/useCameraStore';
import { resetHearingStoreForTests, useHearingStore } from '../../../store/useHearingStore';
import { useScreenStore } from '../../../store/useScreenStore';
import { useStore } from '../../../store/useStore';
import { INSET_PRODUCERS, getInsets, publishInset, type IndicatorRect } from '../../ui/indicatorInset';
import HearingStatus from '../HearingStatus';

vi.mock('../../../audio/hearingLink', () => ({ startHearingLink: vi.fn() }));

// S3c-D4 (P6): the single-value API is gone. These adapters read and write the hearing producer's top edge, which is what 2b published.
const publishIndicatorRect = (rect: IndicatorRect | null): void => publishInset('hearing', rect && { edge: 'top', rect });
const getIndicatorRect = (): IndicatorRect | null => {
  const entry = getInsets().hearing;
  return entry?.edge === 'top' ? entry.rect : null;
};

const STATE = 'GET /api/hearing/state';
const REGION_RECT = { top: 44, bottom: 96, left: 700, right: 1432 };

let routes: InstalledRoutes | undefined;
let rectSpy: ReturnType<typeof vi.spyOn> | undefined;

function stubRegionRect(): void {
  const original = HTMLElement.prototype.getBoundingClientRect;
  rectSpy = vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    return this.getAttribute('data-testid') === 'hearing-status'
      ? { ...REGION_RECT, x: REGION_RECT.left, y: REGION_RECT.top, width: 732, height: 52, toJSON: () => ({}) } as DOMRect
      : original.call(this);
  });
}

beforeEach(() => {
  resetHearingStoreForTests();
  useCameraStore.setState({ active: false, indicatorCorner: 'tr' });
  useScreenStore.setState({ active: false });
  useStore.setState({ connected: false, liveGeneration: null, liveSequence: 0, liveRepairEpoch: 0 });
  vi.mocked(startHearingLink).mockReset().mockReturnValue(vi.fn());
  INSET_PRODUCERS.forEach((p) => publishInset(p, null));
});

afterEach(() => {
  cleanup();
  rectSpy?.mockRestore();
  rectSpy = undefined;
  resetHearingStoreForTests();
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  useScreenStore.setState(useScreenStore.getInitialState(), true);
  useStore.setState(useStore.getInitialState(), true);
  INSET_PRODUCERS.forEach((p) => publishInset(p, null));
  const installed = routes;
  routes = undefined;
  uninstallRoutes(installed);
});

describe('the hearing block publishes its rect (S2b-D6)', () => {
  it('6.4-1 a rendered block publishes its rect', async () => {
    stubRegionRect();
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState }, ...SNAPSHOT_ROUTES });
    installSnapshot();
    expect(getIndicatorRect()).toBeNull();
    render(<HearingStatus />);
    await screen.findByTestId('hearing-status');
    expect(getIndicatorRect()).toEqual(REGION_RECT);
  });

  it('6.4-2 a block that renders nothing publishes null', async () => {
    publishIndicatorRect(REGION_RECT);
    expect(getIndicatorRect()).toEqual(REGION_RECT);
    routes = installRoutes({ [STATE]: { status: 503, body: fixtures.hearingUnavailable503 } });
    const { container } = render(<HearingStatus />);
    await waitFor(() => expect(useHearingStore.getState().status).toBe('unavailable'));
    expect(container).toBeEmptyDOMElement();
    expect(getIndicatorRect()).toBeNull();
  });

  it('6.4-3 unmount publishes null', async () => {
    stubRegionRect();
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState }, ...SNAPSHOT_ROUTES });
    installSnapshot();
    const { unmount } = render(<HearingStatus />);
    await screen.findByTestId('hearing-status');
    expect(getIndicatorRect()).toEqual(REGION_RECT);
    unmount();
    expect(getIndicatorRect()).toBeNull();
  });

  it('6.4-4 a block in a bottom corner publishes null, and moving it between a top and a bottom corner clears and restores the rect', async () => {
    stubRegionRect();
    useCameraStore.setState({ indicatorCorner: 'bl' });
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState }, ...SNAPSHOT_ROUTES });
    installSnapshot();
    render(<HearingStatus />);
    const region = await screen.findByTestId('hearing-status');
    expect(region).toHaveAttribute('data-corner', 'bl');
    // After S3c (F68) a bottom block publishes under edge `bottom` (6.7-1); this adapter reads the top edge, so null is still right.
    expect(getIndicatorRect()).toBeNull();
    act(() => useCameraStore.setState({ indicatorCorner: 'tr' }));
    expect(region).toHaveAttribute('data-corner', 'tr');
    expect(getIndicatorRect()).toEqual(REGION_RECT);
    act(() => useCameraStore.setState({ indicatorCorner: 'br' }));
    expect(region).toHaveAttribute('data-corner', 'br');
    expect(getIndicatorRect()).toBeNull();
  });
});
