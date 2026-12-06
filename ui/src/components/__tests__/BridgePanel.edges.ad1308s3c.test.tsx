/* AD-1308 S3c M4a (6.8): the Bridge's column (the scroll area and the SHUTDOWN footer) ends above a bottom-edge rect of the hearing
 * block or a camera indicator that overlaps its span (F68, S3c-D9) - the root's paddingBottom - as the scroll area starts below a
 * top-edge one (marginTop), and leaves the band's and BRIDGE's rects alone (S3c-D8). The floor is the one of 2b, with the footer's
 * height counted by both: with less than MIN_CLEARED_HEIGHT left for the scroll area between the cleared top and the cleared
 * bottom, nothing is cleared. Every case puts back the store, the stub, the globals (the window height too) and every producer. */
import { act, cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { BridgePanel } from '../BridgePanel';
import { INSET_PRODUCERS, MIN_CLEARED_HEIGHT, publishInset, type IndicatorRect } from '../ui/indicatorInset';
import { useStore } from '../../store/useStore';

const HEADER_BOTTOM = 48;
// The jsdom viewport is 1024 wide, so the Bridge spans x 644 to 1024.
const TOP_BLOCK: IndicatorRect = { top: 44, bottom: 96, left: 700, right: 1008 };

let rectSpy: ReturnType<typeof vi.spyOn> | undefined;
let originalHeight: PropertyDescriptor | undefined;
let headerBottom = HEADER_BOTTOM;
// Zero in every case that does not stub it, as in jsdom.
let footerHeight = 0;

function setHeight(height: number): void {
  Object.defineProperty(window, 'innerHeight', { configurable: true, value: height });
}

// A block at the bottom of the window, 60 px tall and 8 px above its edge, over the Bridge's span.
function bottomBlock(): IndicatorRect {
  return { top: window.innerHeight - 68, bottom: window.innerHeight - 8, left: 700, right: 1008 };
}

beforeEach(() => {
  originalHeight = Object.getOwnPropertyDescriptor(window, 'innerHeight');
  headerBottom = HEADER_BOTTOM;
  footerHeight = 0;
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('no backend')));
  useStore.setState({ pendingApprovals: [], bridgeOpen: true } as never);
  INSET_PRODUCERS.forEach((producer) => publishInset(producer, null));
  const original = HTMLElement.prototype.getBoundingClientRect;
  rectSpy = vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    const testId = this.getAttribute('data-testid');
    if (testId === 'bridge-header') {
      return { top: 0, bottom: headerBottom, left: 644, right: 1024, x: 644, y: 0, width: 380, height: headerBottom, toJSON: () => ({}) } as DOMRect;
    }
    if (testId === 'bridge-footer') {
      return { top: 0, bottom: footerHeight, left: 644, right: 1024, x: 644, y: 0, width: 380, height: footerHeight, toJSON: () => ({}) } as DOMRect;
    }
    return original.call(this);
  });
});

afterEach(() => {
  cleanup();
  rectSpy?.mockRestore();
  rectSpy = undefined;
  INSET_PRODUCERS.forEach((producer) => publishInset(producer, null));
  vi.unstubAllGlobals();
  useStore.getState().cancelPendingApprovals();
  useStore.setState(useStore.getInitialState(), true);
  if (originalHeight) Object.defineProperty(window, 'innerHeight', originalHeight);
  else delete (window as unknown as Record<string, unknown>).innerHeight;
});

function mountOpen(): ReturnType<typeof render> {
  expect(window.innerWidth).toBe(1024);
  const view = render(<BridgePanel open={true} onClose={() => {}} />);
  expect(screen.getByTestId('bridge-header').getBoundingClientRect().bottom).toBe(headerBottom);
  expect(screen.getByTestId('bridge-footer').getBoundingClientRect().height).toBe(footerHeight);
  return view;
}

const scrollArea = (): HTMLElement => screen.getByTestId('bridge-scroll');
const panelRoot = (): HTMLElement => screen.getByTestId('bridge-panel');

describe('the Bridge clears a bottom privacy indicator (AD-1308 S3c-D9, F68)', () => {
  it('6.8-1 a bottom rect over the open panel gives the panel root paddingBottom = innerHeight - (rect.top - 8), and the scroll area no marginBottom', () => {
    const { rerender } = mountOpen();
    expect(panelRoot().style.paddingBottom).toBe('0px');
    expect(scrollArea().style.marginBottom).toBe('');

    const block = bottomBlock();
    act(() => publishInset('hearing', { edge: 'bottom', rect: block }));
    expect(panelRoot().style.paddingBottom).toBe(`${window.innerHeight - (block.top - 8)}px`);
    expect(panelRoot().style.paddingBottom).toBe('76px');
    expect(scrollArea().style.marginBottom).toBe('');
    expect(scrollArea().style.marginTop).toBe('0px');

    act(() => publishInset('hearing', null));
    expect(panelRoot().style.paddingBottom).toBe('0px');

    act(() => publishInset('hearing', { edge: 'bottom', rect: block }));
    expect(panelRoot().style.paddingBottom).toBe('76px');
    rerender(<BridgePanel open={false} onClose={() => {}} />);
    expect(panelRoot().style.paddingBottom).toBe('0px');
  });

  it('6.8-2 a bottom rect clear of the panel horizontally gives paddingBottom 0', () => {
    mountOpen();
    const block = bottomBlock();
    act(() => publishInset('hearing', { edge: 'bottom', rect: { ...block, left: 8, right: 388 } }));
    expect(panelRoot().style.paddingBottom).toBe('0px');

    // The panel starts at x 644: a rect that ends there is clear of it, one pixel further is not.
    act(() => publishInset('hearing', { edge: 'bottom', rect: { ...block, left: 8, right: 644 } }));
    expect(panelRoot().style.paddingBottom).toBe('0px');
    act(() => publishInset('hearing', { edge: 'bottom', rect: { ...block, left: 8, right: 645 } }));
    expect(panelRoot().style.paddingBottom).toBe('76px');
  });

  it('6.8-3 paddingBottom is 0 when less than MIN_CLEARED_HEIGHT would remain for the scroll area between the cleared top and the footer', () => {
    mountOpen();
    const height = window.innerHeight;
    expect(MIN_CLEARED_HEIGHT).toBe(120);

    // The scroll area starts at the header's bottom (48), so rect.top - 8 - 48 of it would remain (the footer measures 0 here).
    const lowest = HEADER_BOTTOM + 8 + MIN_CLEARED_HEIGHT;
    act(() => publishInset('hearing', { edge: 'bottom', rect: { ...bottomBlock(), top: lowest } }));
    expect(panelRoot().style.paddingBottom).toBe(`${height - (lowest - 8)}px`);
    act(() => publishInset('hearing', { edge: 'bottom', rect: { ...bottomBlock(), top: lowest - 1 } }));
    expect(panelRoot().style.paddingBottom).toBe('0px');

    // A top rect moves the cleared top down by 56 (96 + 8 - 48), and the line with it.
    act(() => publishInset('camera', { edge: 'top', rect: TOP_BLOCK }));
    expect(scrollArea().style.marginTop).toBe('56px');
    act(() => publishInset('hearing', { edge: 'bottom', rect: { ...bottomBlock(), top: lowest + 56 } }));
    expect(panelRoot().style.paddingBottom).toBe(`${height - (lowest + 56 - 8)}px`);
    act(() => publishInset('hearing', { edge: 'bottom', rect: { ...bottomBlock(), top: lowest + 55 } }));
    expect(panelRoot().style.paddingBottom).toBe('0px');
  });

  it('6.8-4 top and bottom rects together set marginTop on the scroll area and paddingBottom on the root', () => {
    mountOpen();
    const block = bottomBlock();
    act(() => {
      publishInset('hearing', { edge: 'bottom', rect: block });
      publishInset('camera', { edge: 'top', rect: TOP_BLOCK });
    });
    expect(scrollArea().style.marginTop).toBe(`${TOP_BLOCK.bottom + 8 - HEADER_BOTTOM}px`);
    expect(panelRoot().style.paddingBottom).toBe(`${window.innerHeight - (block.top - 8)}px`);

    // The hearing block on top and the camera at the bottom clear the same way.
    act(() => {
      publishInset('hearing', { edge: 'top', rect: TOP_BLOCK });
      publishInset('camera', { edge: 'bottom', rect: block });
    });
    expect(scrollArea().style.marginTop).toBe('56px');
    expect(panelRoot().style.paddingBottom).toBe('76px');
  });

  it('6.8-5 band and launcher rects move neither the margin nor the padding; a camera top rect is cleared like the hearing rect', () => {
    mountOpen();
    // Over the Bridge's span and below its header, so that clearing them would show.
    act(() => {
      publishInset('band', { edge: 'top', rect: { top: 12, bottom: 90, left: 12, right: 1000 } });
      publishInset('launcher', { edge: 'top', rect: { top: 12, bottom: 70, left: 900, right: 1000 } });
    });
    expect(scrollArea().style.marginTop).toBe('0px');
    expect(panelRoot().style.paddingBottom).toBe('0px');

    act(() => publishInset('camera', { edge: 'top', rect: { top: 44, bottom: 80, left: 700, right: 1008 } }));
    expect(scrollArea().style.marginTop).toBe('40px');
    act(() => publishInset('hearing', { edge: 'top', rect: TOP_BLOCK }));
    expect(scrollArea().style.marginTop).toBe('56px');
    expect(panelRoot().style.paddingBottom).toBe('0px');

    act(() => publishInset('camera', { edge: 'bottom', rect: bottomBlock() }));
    expect(panelRoot().style.paddingBottom).toBe('76px');
  });

  it('6.8-6 the bottom floor counts the footer', () => {
    setHeight(800);
    headerBottom = 60;
    footerHeight = 50;
    mountOpen();
    expect(window.innerHeight).toBe(800);
    // Left over for the scroll area: rect.top - 8 - (60 + 50) must reach 120, so the lowest rect.top is 238. Without the
    // footer 237 would pass (237 - 8 - 60 = 169 >= 120).
    const at = (top: number): IndicatorRect => ({ top, bottom: top + 60, left: 700, right: 1008 });
    act(() => publishInset('hearing', { edge: 'bottom', rect: at(237) }));
    expect(panelRoot().style.paddingBottom).toBe('0px');
    act(() => publishInset('hearing', { edge: 'bottom', rect: at(238) }));
    expect(panelRoot().style.paddingBottom).toBe('570px');
    expect(panelRoot().style.paddingBottom).toBe(`${800 - (238 - 8)}px`);
  });

  it('6.8-7 the top floor counts the footer', () => {
    setHeight(800);
    headerBottom = 60;
    footerHeight = 50;
    mountOpen();
    expect(window.innerHeight).toBe(800);
    // Left over for the scroll area: (800 - 50) - (rect.bottom + 8) must reach 120, so the highest rect.bottom is 622.
    // Without the footer 623 would pass (800 - 631 = 169 >= 120).
    const at = (bottom: number): IndicatorRect => ({ top: bottom - 52, bottom, left: 700, right: 1008 });
    act(() => publishInset('hearing', { edge: 'top', rect: at(623) }));
    expect(scrollArea().style.marginTop).toBe('0px');
    act(() => publishInset('hearing', { edge: 'top', rect: at(622) }));
    expect(scrollArea().style.marginTop).toBe('570px');
    expect(scrollArea().style.marginTop).toBe(`${622 + 8 - 60}px`);
  });
});
