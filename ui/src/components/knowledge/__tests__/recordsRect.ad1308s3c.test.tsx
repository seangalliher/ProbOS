/**
 * AD-1308 S3c 6.10: Ship's Records fits the window (F74, S3c-D13); the cases are 6.10-1 to 6.10-6, in order. The pure rect gives the
 * numbers of the contract and the real KnowledgeBrowserPanel wears them on its root. The panel is rendered closed and then opened
 * through the store, as the 3a lifecycle test does, so a hook placed below its early return would change the hook order and fail.
 * The graph view (react-force-graph-3d) is mocked as Ad562KnowledgeBrowserPanel.test.tsx mocks it. jsdom has no layout: the rect is
 * read from the root's inline style, and the browser spec (L3) measures the real window. innerWidth, innerHeight, the store and
 * the spies are put back after each case.
 */
import { act, cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../RecordsGraphView', () => ({
  default: () => <div data-testid="mock-records-graph-view" />,
}));

import KnowledgeBrowserPanel from '../../KnowledgeBrowserPanel';
import { useStore } from '../../../store/useStore';
import { recordsRect } from '../recordsRect';

type Rect = ReturnType<typeof recordsRect>;

let originalState: ReturnType<typeof useStore.getState>;
let originalWidth: PropertyDescriptor | undefined;
let originalHeight: PropertyDescriptor | undefined;

function setViewport(w: number, h: number): void {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: w });
  Object.defineProperty(window, 'innerHeight', { configurable: true, value: h });
  // Premise: the stub took, so every number below comes from this viewport and not from jsdom's default.
  expect(window.innerWidth).toBe(w);
  expect(window.innerHeight).toBe(h);
}

function restoreViewport(name: 'innerWidth' | 'innerHeight', original: PropertyDescriptor | undefined): void {
  if (original) Object.defineProperty(window, name, original);
}

const openRecords = (): void => { act(() => { useStore.setState({ knowledgeBrowserOpen: true }); }); };

function rootRect(): Rect {
  const { style } = screen.getByTestId('knowledge-browser-panel');
  return {
    left: Number.parseFloat(style.left),
    top: Number.parseFloat(style.top),
    width: Number.parseFloat(style.width),
    height: Number.parseFloat(style.height),
  };
}

function mountRecordsAt(w: number, h: number): Rect {
  setViewport(w, h);
  render(<KnowledgeBrowserPanel />);
  expect(screen.queryByTestId('knowledge-browser-panel')).toBeNull();
  openRecords();
  return rootRect();
}

beforeEach(() => {
  originalState = useStore.getState();
  originalWidth = Object.getOwnPropertyDescriptor(window, 'innerWidth');
  originalHeight = Object.getOwnPropertyDescriptor(window, 'innerHeight');
  useStore.setState({ knowledgeBrowserOpen: false });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  useStore.setState(originalState, true);
  restoreViewport('innerWidth', originalWidth);
  restoreViewport('innerHeight', originalHeight);
});

describe("Ship's Records fits the window (AD-1308 S3c)", () => {
  it("at 1440x1000 Ship's Records keeps 90, 90, 800, 640", () => {
    expect(recordsRect({ w: 1440, h: 1000 })).toEqual({ left: 90, top: 90, width: 800, height: 640 });
    expect(mountRecordsAt(1440, 1000)).toEqual({ left: 90, top: 90, width: 800, height: 640 });
  });

  it('at 390x844 it is 8, 90, 374, 640 and its right edge is inside the window', () => {
    expect(recordsRect({ w: 390, h: 844 })).toEqual({ left: 8, top: 90, width: 374, height: 640 });

    const rect = mountRecordsAt(390, 844);

    expect(rect).toEqual({ left: 8, top: 90, width: 374, height: 640 });
    expect(rect.left).toBeGreaterThanOrEqual(0);
    expect(rect.left + rect.width).toBeLessThanOrEqual(390);

    // jsdom has no layout, so this checks the style; the browser spec L3 measures Close itself.
    const header = screen.getByTestId('knowledge-browser-panel').firstElementChild as HTMLElement;
    expect(header.contains(screen.getByTestId('knowledge-tab-list'))).toBe(true);
    expect(header.contains(screen.getByTestId('knowledge-close'))).toBe(true);
    expect(header.style.flexWrap).toBe('wrap');
  });

  it('at 768x1024 it is 8, 90, 752, 640', () => {
    expect(recordsRect({ w: 768, h: 1024 })).toEqual({ left: 8, top: 90, width: 752, height: 640 });

    const rect = mountRecordsAt(768, 1024);

    expect(rect).toEqual({ left: 8, top: 90, width: 752, height: 640 });
    expect(rect.left + rect.width).toBeLessThanOrEqual(768);
  });

  it('at 390x500 the height is 402', () => {
    expect(recordsRect({ w: 390, h: 500 }).height).toBe(402);

    const rect = mountRecordsAt(390, 500);

    expect(rect).toEqual({ left: 8, top: 90, width: 374, height: 402 });
    expect(rect.top + rect.height).toBeLessThanOrEqual(500);
  });

  it('a zero, negative or non-finite viewport gives finite non-negative values', () => {
    // Premise: a normal viewport is not degenerate, so the zeros below come from the guard and not from a constant.
    expect(recordsRect({ w: 390, h: 844 }).width).toBeGreaterThan(0);

    const none: Rect = { left: 8, top: 90, width: 0, height: 0 };
    const viewports: Array<[{ w: number; h: number }, Rect]> = [
      [{ w: 0, h: 0 }, none],
      [{ w: -50, h: -50 }, none],
      [{ w: Number.NaN, h: Number.NaN }, none],
      [{ w: Number.POSITIVE_INFINITY, h: Number.NEGATIVE_INFINITY }, none],
      // A bad dimension counts as 0 on its own; the other one keeps its value.
      [{ w: Number.NaN, h: 844 }, { left: 8, top: 90, width: 0, height: 640 }],
      [{ w: -1, h: 500 }, { left: 8, top: 90, width: 0, height: 402 }],
      [{ w: 390, h: Number.NaN }, { left: 8, top: 90, width: 374, height: 0 }],
      [{ w: 390, h: Number.POSITIVE_INFINITY }, { left: 8, top: 90, width: 374, height: 0 }],
    ];
    for (const [viewport, expected] of viewports) {
      const label = `viewport ${viewport.w}x${viewport.h}`;
      const rect = recordsRect(viewport);
      expect(rect, label).toEqual(expected);
      for (const value of Object.values(rect)) {
        expect(Number.isFinite(value), label).toBe(true);
        expect(value, label).toBeGreaterThanOrEqual(0);
      }
    }

    // The consumer: a window that reports no size gives the panel numbers, not NaN.
    expect(mountRecordsAt(Number.NaN, Number.NaN)).toEqual(none);
  });

  it('the panel follows a window resize and removes its listener on unmount', () => {
    const addListener = vi.spyOn(window, 'addEventListener');
    const removeListener = vi.spyOn(window, 'removeEventListener');
    const resizeTo = (w: number, h: number): void => {
      act(() => {
        setViewport(w, h);
        window.dispatchEvent(new Event('resize'));
      });
    };
    setViewport(1440, 1000);
    const { unmount } = render(<KnowledgeBrowserPanel />);

    // A resize while it is closed is not lost: the rect is right the moment it opens.
    resizeTo(390, 844);
    openRecords();
    expect(rootRect()).toEqual({ left: 8, top: 90, width: 374, height: 640 });

    // While it is open, in both dimensions and in both directions.
    resizeTo(768, 500);
    expect(rootRect()).toEqual({ left: 8, top: 90, width: 752, height: 402 });
    resizeTo(1440, 1000);
    expect(rootRect()).toEqual({ left: 90, top: 90, width: 800, height: 640 });

    const resizeHandlers = addListener.mock.calls.filter(([type]) => type === 'resize').map(([, handler]) => handler);
    // Premise: the panel registered a resize listener, so what is checked below is its own.
    expect(resizeHandlers.length).toBeGreaterThan(0);

    unmount();

    for (const handler of resizeHandlers) expect(removeListener).toHaveBeenCalledWith('resize', handler);
  });
});
