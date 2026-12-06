/* AD-1308 S2b M2 (6.5): the Bridge's scroll area starts below the hearing block when the block overlaps its span
 * and at least MIN_CLEARED_HEIGHT of viewport remains below it (else it overlaps as before 2b); the header's size
 * changes are re-measured. Every case puts back the store, the window width, the globals and the published rect. */
import { act, cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { BridgePanel } from '../BridgePanel';
import { INSET_PRODUCERS, publishInset, type IndicatorRect } from '../ui/indicatorInset';
import { useStore } from '../../store/useStore';

// S3c-D4 (P5): the single-value API is gone; the hearing producer's top edge is what 2b published.
const publishIndicatorRect = (rect: IndicatorRect | null): void => publishInset('hearing', rect && { edge: 'top', rect });

const DEFAULT_HEADER_BOTTOM = 48;
// The stubbed header rect reads this at call time; a case may change it, beforeEach resets it.
let HEADER_BOTTOM = DEFAULT_HEADER_BOTTOM;
// The jsdom viewport is 1024 wide, so the Bridge spans 644..1024.
const BLOCK = { top: 44, bottom: 96, left: 700, right: 1008 };

let rectSpy: ReturnType<typeof vi.spyOn> | undefined;
let originalWidth: PropertyDescriptor | undefined;

beforeEach(() => {
  HEADER_BOTTOM = DEFAULT_HEADER_BOTTOM;
  originalWidth = Object.getOwnPropertyDescriptor(window, 'innerWidth');
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('no backend')));
  useStore.setState({ pendingApprovals: [], bridgeOpen: true } as never);
  INSET_PRODUCERS.forEach((p) => publishInset(p, null));
  const original = HTMLElement.prototype.getBoundingClientRect;
  rectSpy = vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    return this.getAttribute('data-testid') === 'bridge-header'
      ? { top: 0, bottom: HEADER_BOTTOM, left: 644, right: 1024, x: 644, y: 0, width: 380, height: HEADER_BOTTOM, toJSON: () => ({}) } as DOMRect
      : original.call(this);
  });
});

afterEach(() => {
  cleanup();
  if (originalWidth) Object.defineProperty(window, 'innerWidth', originalWidth);
  rectSpy?.mockRestore();
  rectSpy = undefined;
  INSET_PRODUCERS.forEach((p) => publishInset(p, null));
  vi.unstubAllGlobals();
  useStore.getState().cancelPendingApprovals();
  useStore.setState(useStore.getInitialState(), true);
});

function scrollArea(): HTMLElement {
  return screen.getByTestId('bridge-scroll');
}

describe('the Bridge clears the hearing block (S2b-D7)', () => {
  it('6.5-1 open with a published block overlapping the right edge: the scroll area\'s marginTop is block.bottom + 8 - headerBottom', () => {
    expect(window.innerWidth).toBe(1024);
    render(<BridgePanel open={true} onClose={() => {}} />);
    expect(screen.getByTestId('bridge-header').getBoundingClientRect().bottom).toBe(HEADER_BOTTOM);
    expect(scrollArea().style.marginTop).toBe('0px');
    act(() => publishIndicatorRect(BLOCK));
    expect(scrollArea().style.marginTop).toBe(`${BLOCK.bottom + 8 - HEADER_BOTTOM}px`);
  });

  it('6.5-2 no block: marginTop is 0', () => {
    render(<BridgePanel open={true} onClose={() => {}} />);
    expect(screen.getByTestId('bridge-header').getBoundingClientRect().bottom).toBe(HEADER_BOTTOM);
    expect(scrollArea().style.marginTop).toBe('0px');
    act(() => publishIndicatorRect(BLOCK));
    expect(scrollArea().style.marginTop).not.toBe('0px');
    act(() => publishIndicatorRect(null));
    expect(scrollArea().style.marginTop).toBe('0px');
  });

  it('6.5-3 closed: marginTop is 0', () => {
    const { rerender } = render(<BridgePanel open={true} onClose={() => {}} />);
    act(() => publishIndicatorRect(BLOCK));
    expect(scrollArea().style.marginTop).toBe(`${BLOCK.bottom + 8 - HEADER_BOTTOM}px`);
    rerender(<BridgePanel open={false} onClose={() => {}} />);
    expect(scrollArea().style.marginTop).toBe('0px');
  });

  it('6.5-4 a block that would leave less than MIN_CLEARED_HEIGHT below it leaves marginTop 0', () => {
    const height = window.innerHeight;
    render(<BridgePanel open={true} onClose={() => {}} />);
    expect(screen.getByTestId('bridge-header').getBoundingClientRect().bottom).toBe(HEADER_BOTTOM);
    act(() => publishIndicatorRect({ ...BLOCK, bottom: height - 128 }));
    expect(scrollArea().style.marginTop).toBe(`${height - 128 + 8 - HEADER_BOTTOM}px`);
    act(() => publishIndicatorRect({ ...BLOCK, bottom: height - 128 + 1 }));
    expect(scrollArea().style.marginTop).toBe('0px');
  });

  it('6.5-5 a window resize re-reads the Bridge\'s span', () => {
    expect(window.innerWidth).toBe(1024);
    render(<BridgePanel open={true} onClose={() => {}} />);
    expect(screen.getByTestId('bridge-header').getBoundingClientRect().bottom).toBe(HEADER_BOTTOM);
    act(() => publishIndicatorRect({ top: 44, bottom: 96, left: 8, right: 388 }));
    expect(scrollArea().style.marginTop).toBe('0px');
    act(() => {
      Object.defineProperty(window, 'innerWidth', { configurable: true, value: 600 });
      window.dispatchEvent(new Event('resize'));
    });
    expect(scrollArea().style.marginTop).toBe(`${96 + 8 - HEADER_BOTTOM}px`);
  });

  it('6.5-6 a header resize re-measures its bottom (ResizeObserver)', () => {
    const observers: Array<{ callback: () => void; target: Element | null; disconnects: number }> = [];
    class FakeResizeObserver {
      record = { callback: () => {}, target: null as Element | null, disconnects: 0 };
      constructor(callback: () => void) {
        this.record.callback = callback;
        observers.push(this.record);
      }
      observe(target: Element): void { this.record.target = target; }
      unobserve(): void {}
      disconnect(): void { this.record.disconnects += 1; }
    }
    vi.stubGlobal('ResizeObserver', FakeResizeObserver);
    const { unmount } = render(<BridgePanel open={true} onClose={() => {}} />);
    act(() => publishIndicatorRect(BLOCK));
    expect(scrollArea().style.marginTop).toBe(`${BLOCK.bottom + 8 - 48}px`);
    expect(observers).toHaveLength(1);
    expect(observers[0].target).toBe(screen.getByTestId('bridge-header'));
    HEADER_BOTTOM = 60;
    act(() => observers[0].callback());
    expect(scrollArea().style.marginTop).toBe(`${BLOCK.bottom + 8 - 60}px`);
    expect(observers[0].disconnects).toBe(0);
    unmount();
    expect(observers[0].disconnects).toBe(1);
  });
});
