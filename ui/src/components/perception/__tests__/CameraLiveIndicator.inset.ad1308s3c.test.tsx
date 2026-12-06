/* AD-1308 S3c M4b (6.9, the F32 branch, S3c-D11): CAMERA LIVE and SCREEN LIVE start one step below the navigation band in the top
 * corners (44 and 80) and are unchanged in the bottom ones (bottom 8 and 44); they publish their union as `camera`, on the edge of
 * the corner they sit in; and the hearing block steps one further down in a top corner. The real components and stores; jsdom has
 * no layout, so the rects come from a getBoundingClientRect stub scoped to the indicators' data-testid, one rect for each corner.
 * Every case puts back the stub, the stores, localStorage (the corner button writes it) and every producer. */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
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
import { resetHearingStoreForTests } from '../../../store/useHearingStore';
import { useScreenStore } from '../../../store/useScreenStore';
import { useStore } from '../../../store/useStore';
import { INSET_PRODUCERS, getInsets, publishInset, type IndicatorRect } from '../../ui/indicatorInset';
import CameraLiveIndicator from '../CameraLiveIndicator';
import HearingStatus from '../HearingStatus';

vi.mock('../../../audio/hearingLink', () => ({ startHearingLink: vi.fn() }));

const STATE = 'GET /api/hearing/state';
const CORNERS: readonly IndicatorCorner[] = ['tl', 'tr', 'bl', 'br'];
const isTop = (corner: IndicatorCorner): boolean => corner === 'tl' || corner === 'tr';

// Where a browser lays the two indicators out at 1440x1000: each 28 px tall, SCREEN LIVE one 36 px step further from the edge.
const CAMERA: Record<IndicatorCorner, IndicatorRect> = {
  tl: { top: 44, bottom: 72, left: 8, right: 330 },
  tr: { top: 44, bottom: 72, left: 1110, right: 1432 },
  bl: { top: 964, bottom: 992, left: 8, right: 330 },
  br: { top: 964, bottom: 992, left: 1110, right: 1432 },
};
const SCREEN: Record<IndicatorCorner, IndicatorRect> = {
  tl: { top: 80, bottom: 108, left: 8, right: 250 },
  tr: { top: 80, bottom: 108, left: 1190, right: 1432 },
  bl: { top: 928, bottom: 956, left: 8, right: 250 },
  br: { top: 928, bottom: 956, left: 1190, right: 1432 },
};
// The least top and left and the greatest bottom and right of the two.
const UNION: Record<IndicatorCorner, IndicatorRect> = {
  tl: { top: 44, bottom: 108, left: 8, right: 330 },
  tr: { top: 44, bottom: 108, left: 1110, right: 1432 },
  bl: { top: 928, bottom: 992, left: 8, right: 330 },
  br: { top: 928, bottom: 992, left: 1110, right: 1432 },
};

let routes: InstalledRoutes | undefined;
let rectSpy: ReturnType<typeof vi.spyOn> | undefined;
let storageBefore: Array<[string, string]>;

/** Every entry, enumerated with `length` and `key(i)` (F70). */
function snapshotStorage(): Array<[string, string]> {
  const found: Array<[string, string]> = [];
  for (let index = 0; index < localStorage.length; index += 1) {
    const key = localStorage.key(index);
    if (key !== null) found.push([key, localStorage.getItem(key) ?? '']);
  }
  return found;
}

// The corner comes from the store: SCREEN LIVE carries no data-corner, and a corner change re-measures after its render commits.
function stubIndicatorRects(): void {
  const original = HTMLElement.prototype.getBoundingClientRect;
  rectSpy = vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    const corner = useCameraStore.getState().indicatorCorner;
    const id = this.getAttribute('data-testid');
    const rect = id === 'camera-live-indicator' ? CAMERA[corner] : id === 'screen-live-indicator' ? SCREEN[corner] : undefined;
    return rect
      ? { ...rect, x: rect.left, y: rect.top, width: rect.right - rect.left, height: rect.bottom - rect.top, toJSON: () => ({}) } as DOMRect
      : original.call(this);
  });
}

beforeEach(() => {
  storageBefore = snapshotStorage();
  resetHearingStoreForTests();
  useCameraStore.setState({ active: false, indicatorCorner: 'tr' });
  useScreenStore.setState({ active: false });
  useStore.setState({ connected: false, liveGeneration: null, liveSequence: 0, liveRepairEpoch: 0 });
  vi.mocked(startHearingLink).mockReset().mockReturnValue(vi.fn());
  INSET_PRODUCERS.forEach((producer) => publishInset(producer, null));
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
  localStorage.clear();
  for (const [key, value] of storageBefore) localStorage.setItem(key, value);
});

describe('the camera and screen indicators clear the band (S3c-D11, F32)', () => {
  it('6.9-1 in tl and tr CAMERA LIVE starts at 44 and SCREEN LIVE at 80', () => {
    act(() => { useCameraStore.setState({ active: true }); useScreenStore.setState({ active: true }); });
    render(<CameraLiveIndicator />);
    for (const [corner, side] of [['tl', 'left'], ['tr', 'right']] as const) {
      act(() => { useCameraStore.setState({ indicatorCorner: corner }); });
      const camera = screen.getByTestId('camera-live-indicator');
      const screenLive = screen.getByTestId('screen-live-indicator');
      expect(camera).toHaveAttribute('data-corner', corner);
      expect(camera).toHaveStyle({ position: 'fixed', top: '44px', zIndex: '999' });
      expect(camera.style[side]).toBe('8px');
      expect(camera.style.bottom).toBe('');
      expect(screenLive).toHaveStyle({ position: 'fixed', top: '80px', zIndex: '999' });
      expect(screenLive.style[side]).toBe('8px');
      expect(screenLive.style.bottom).toBe('');
    }
    // SCREEN LIVE sits at 80 whether or not the camera is live.
    act(() => { useCameraStore.setState({ active: false }); });
    expect(screen.queryByTestId('camera-live-indicator')).toBeNull();
    expect(screen.getByTestId('screen-live-indicator')).toHaveStyle({ top: '80px' });
  });

  it('6.9-2 in bl and br they stay at bottom 8 and 44', () => {
    act(() => { useCameraStore.setState({ active: true }); useScreenStore.setState({ active: true }); });
    render(<CameraLiveIndicator />);
    for (const [corner, side] of [['bl', 'left'], ['br', 'right']] as const) {
      act(() => { useCameraStore.setState({ indicatorCorner: corner }); });
      const camera = screen.getByTestId('camera-live-indicator');
      const screenLive = screen.getByTestId('screen-live-indicator');
      expect(camera).toHaveAttribute('data-corner', corner);
      expect(camera).toHaveStyle({ position: 'fixed', bottom: '8px', zIndex: '999' });
      expect(camera.style[side]).toBe('8px');
      expect(camera.style.top).toBe('');
      expect(screenLive).toHaveStyle({ position: 'fixed', bottom: '44px', zIndex: '999' });
      expect(screenLive.style[side]).toBe('8px');
      expect(screenLive.style.top).toBe('');
    }
  });
});

describe('the indicators publish what they cover (S3c-D11, F32)', () => {
  it('6.9-3 the indicators publish their union as camera with the corner\'s edge; cycling the corner switches the edge', () => {
    stubIndicatorRects();
    act(() => { useCameraStore.setState({ active: true, indicatorCorner: 'tr' }); useScreenStore.setState({ active: true }); });
    expect(getInsets().camera).toBeUndefined();

    render(<CameraLiveIndicator />);
    expect(getInsets().camera).toEqual({ edge: 'top', rect: UNION.tr });

    // The corner button cycles tr, bl, br, tl, tr.
    for (const corner of ['bl', 'br', 'tl', 'tr'] as const) {
      fireEvent.click(screen.getByTestId('camera-live-move'));
      expect(screen.getByTestId('camera-live-indicator')).toHaveAttribute('data-corner', corner);
      expect(getInsets().camera).toEqual({ edge: isTop(corner) ? 'top' : 'bottom', rect: UNION[corner] });
    }
    expect(Object.keys(getInsets())).toEqual(['camera']);

    // The union covers what is rendered: with one indicator live it is that indicator's rect.
    act(() => { useScreenStore.setState({ active: false }); });
    expect(getInsets().camera).toEqual({ edge: 'top', rect: CAMERA.tr });
    act(() => { useCameraStore.setState({ active: false }); useScreenStore.setState({ active: true }); });
    expect(getInsets().camera).toEqual({ edge: 'top', rect: SCREEN.tr });
  });

  it('6.9-4 with neither live it publishes null; unmount publishes null', () => {
    stubIndicatorRects();
    const { container, unmount } = render(<CameraLiveIndicator />);
    expect(container).toBeEmptyDOMElement();
    expect(getInsets().camera).toBeUndefined();

    // Going live and back runs the hook on a render that returns nothing and on one that does not.
    act(() => { useCameraStore.setState({ active: true }); });
    expect(getInsets().camera).toEqual({ edge: 'top', rect: CAMERA.tr });
    act(() => { useCameraStore.setState({ active: false }); });
    expect(container).toBeEmptyDOMElement();
    expect(getInsets().camera).toBeUndefined();

    act(() => { useScreenStore.setState({ active: true }); });
    expect(getInsets().camera).toEqual({ edge: 'top', rect: SCREEN.tr });
    unmount();
    expect(getInsets().camera).toBeUndefined();
  });
});

describe('the hearing block steps below the indicators (S3c-D11, F32)', () => {
  // [camera live, screen live, the block's top in tl and tr, the block's bottom in bl and br]
  const STACK: ReadonlyArray<readonly [boolean, boolean, string, string]> = [
    [false, false, '44px', '8px'],
    [true, false, '80px', '44px'],
    [false, true, '116px', '80px'],
    [true, true, '116px', '80px'],
  ];

  it('6.9-5 rendered together, the hearing block in a top corner sits at 44, 80 with the camera, 116 with the screen; bottom corners unchanged', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState }, ...SNAPSHOT_ROUTES });
    installSnapshot();
    render(<><CameraLiveIndicator /><HearingStatus /></>);
    const region = await screen.findByTestId('hearing-status');

    for (const corner of CORNERS) {
      const axis = isTop(corner) ? 'top' : 'bottom';
      act(() => { useCameraStore.setState({ indicatorCorner: corner }); });
      for (const [camera, screenLive, top, bottom] of STACK) {
        act(() => { useCameraStore.setState({ active: camera }); useScreenStore.setState({ active: screenLive }); });
        expect(region).toHaveAttribute('data-corner', corner);
        expect(region.style[axis]).toBe(isTop(corner) ? top : bottom);
        expect(region.style[isTop(corner) ? 'bottom' : 'top']).toBe('');

        // One step beyond the farthest live indicator of the same corner, or at the first step when none is live.
        const starts = ['camera-live-indicator', 'screen-live-indicator']
          .map((id) => screen.queryByTestId(id))
          .filter((element): element is HTMLElement => element !== null)
          .map((element) => parseInt(element.style[axis], 10));
        expect(parseInt(region.style[axis], 10)).toBe(starts.length === 0 ? (isTop(corner) ? 44 : 8) : Math.max(...starts) + 36);
      }
    }
  });
});
