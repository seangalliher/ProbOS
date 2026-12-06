/* AD-1308 S3c M3a (6.5-1 to 6.5-4) and M4a (6.5-5 to 6.5-11): the band and BRIDGE publish their rects (edge top, S3c-D4,
 * S3c-D6), the nav paints at z.menu while its list is shown (S3c-D7), and the shown list opens clear of a top privacy
 * indicator and is bounded to the window (S3c-D10, F71). The real stores and components; jsdom has no layout, so the rects come from a
 * getBoundingClientRect stub scoped to the nav's data-testid, BRIDGE's id and the list's tag, and a published rect is
 * written out. Every case puts back the stub, the stores, the globals, the window width and height and every producer. */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { BridgeLauncher } from '../../bridge/BridgeLauncher';
import { INSET_PRODUCERS, MIN_CLEARED_HEIGHT, getInsets, publishInset, type IndicatorRect } from '../../ui/indicatorInset';
import { z } from '../../ui/tokens';
import { useSettingsStore } from '../../../store/useSettingsStore';
import { useStore } from '../../../store/useStore';
import { ShipNav } from '../ShipNav';

const NAV_RECT: IndicatorRect = { top: 12, bottom: 36, left: 12, right: 640 };
const LIST_RECT: IndicatorRect = { top: 40, bottom: 190, left: 12, right: 192 };
const LAUNCHER_RECT: IndicatorRect = { top: 12, bottom: 36, left: 1380, right: 1428 };
// The measured top-left block of 2b (8,44)-(166,166), and a camera indicator one step tall in the same corner.
const HEARING_TL: IndicatorRect = { top: 44, bottom: 166, left: 8, right: 166 };
const CAMERA_TL: IndicatorRect = { top: 44, bottom: 80, left: 8, right: 130 };
const SHIFT_BASE = NAV_RECT.bottom + 4;

let rectSpy: ReturnType<typeof vi.spyOn> | undefined;
let originalWidth: PropertyDescriptor | undefined;
let originalHeight: PropertyDescriptor | undefined;

function setWidth(width: number): void {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: width });
}

function setHeight(height: number): void {
  Object.defineProperty(window, 'innerHeight', { configurable: true, value: height });
}

function stubRects(): void {
  const original = HTMLElement.prototype.getBoundingClientRect;
  rectSpy = vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
    const rect = this.getAttribute('data-testid') === 'ship-nav' ? NAV_RECT
      : this.id === 'bridge-launcher' ? LAUNCHER_RECT
        : this.tagName === 'UL' ? LIST_RECT
          : undefined;
    return rect
      ? { ...rect, x: rect.left, y: rect.top, width: rect.right - rect.left, height: rect.bottom - rect.top, toJSON: () => ({}) } as DOMRect
      : original.call(this);
  });
}

function mountNavAt(width: number): HTMLElement {
  setWidth(width);
  render(<ShipNav />);
  act(() => { window.dispatchEvent(new Event('resize')); });
  expect(window.innerWidth).toBe(width);
  return screen.getByTestId('ship-nav');
}

function openList(nav: HTMLElement): HTMLElement {
  fireEvent.click(within(nav).getByRole('button', { name: 'Navigate' }));
  const list = nav.querySelector('ul');
  expect(list).not.toBeNull();
  return list as HTMLElement;
}

const listTop = (shift: number): string => `calc(100% + ${4 + shift}px)`;

beforeEach(() => {
  originalWidth = Object.getOwnPropertyDescriptor(window, 'innerWidth');
  originalHeight = Object.getOwnPropertyDescriptor(window, 'innerHeight');
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('no backend')));
  INSET_PRODUCERS.forEach((producer) => publishInset(producer, null));
  stubRects();
});

afterEach(() => {
  cleanup();
  rectSpy?.mockRestore();
  rectSpy = undefined;
  useStore.getState().cancelPendingApprovals();
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  vi.unstubAllGlobals();
  if (originalWidth) Object.defineProperty(window, 'innerWidth', originalWidth);
  else delete (window as unknown as Record<string, unknown>).innerWidth;
  if (originalHeight) Object.defineProperty(window, 'innerHeight', originalHeight);
  else delete (window as unknown as Record<string, unknown>).innerHeight;
  INSET_PRODUCERS.forEach((producer) => publishInset(producer, null));
});

describe('the band and BRIDGE publish, and the nav\'s z (AD-1308 S3c)', () => {
  it('6.5-1 the band publishes the nav\'s rect as band, edge top, and clears it on unmount', () => {
    expect(getInsets().band).toBeUndefined();
    setWidth(1440);
    const view = render(<ShipNav />);
    expect(getInsets().band).toEqual({ edge: 'top', rect: NAV_RECT });
    expect(Object.keys(getInsets())).toEqual(['band']);
    view.unmount();
    expect(getInsets().band).toBeUndefined();
  });

  it('6.5-2 opening the Navigate list does not change the published band rect', () => {
    const nav = mountNavAt(390);
    expect(getInsets().band).toEqual({ edge: 'top', rect: NAV_RECT });
    const before = getInsets();

    fireEvent.click(within(nav).getByRole('button', { name: 'Navigate' }));
    const list = nav.querySelector('ul');
    expect(list).not.toBeNull();
    expect(list?.getBoundingClientRect().bottom).toBe(LIST_RECT.bottom);
    expect(getInsets()).toBe(before);
    expect(getInsets().band).toEqual({ edge: 'top', rect: NAV_RECT });
  });

  it('6.5-3 BRIDGE publishes its rect as launcher, edge top', () => {
    const view = render(<BridgeLauncher open={false} badgeCount={0} onToggle={() => {}} />);
    expect(getInsets().launcher).toEqual({ edge: 'top', rect: LAUNCHER_RECT });
    expect(Object.keys(getInsets())).toEqual(['launcher']);
    view.unmount();
    expect(getInsets().launcher).toBeUndefined();
  });

  it('6.5-4 the nav is at z.launcher while the list is closed and at z.menu while it is shown', () => {
    const nav = mountNavAt(390);
    expect(nav.style.zIndex).toBe(String(z.launcher));
    const toggle = within(nav).getByRole('button', { name: 'Navigate' });

    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    expect(nav.style.zIndex).toBe(String(z.menu));

    fireEvent.keyDown(toggle, { key: 'Escape' });
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(nav.style.zIndex).toBe(String(z.launcher));

    cleanup();
    expect(mountNavAt(1440).style.zIndex).toBe(String(z.launcher));
  });
});

describe('the Navigate list clears a top privacy indicator (AD-1308 S3c-D10, F71)', () => {
  it('6.5-5 below 900 px a top hearing rect over the list\'s span opens the list at calc(100% + 4 + shift px), shift = rect.bottom + 8 - (nav.bottom + 4)', () => {
    const nav = mountNavAt(390);
    act(() => publishInset('hearing', { edge: 'top', rect: HEARING_TL }));
    const shift = HEARING_TL.bottom + 8 - SHIFT_BASE;
    expect(shift).toBe(134);

    const list = openList(nav);
    expect(list.style.top).toBe(listTop(shift));
    expect(list.style.top).toBe('calc(100% + 138px)');
    expect(list.getBoundingClientRect().bottom).toBe(LIST_RECT.bottom);

    // The span is the list's measured width: a rect that starts at x = 200 is clear of a 180 px list and over a 260 px one.
    const beside: IndicatorRect = { top: 44, bottom: 120, left: 200, right: 300 };
    act(() => publishInset('hearing', { edge: 'top', rect: beside }));
    expect(list.style.top).toBe(listTop(0));
    list.getBoundingClientRect = () => ({ ...LIST_RECT, right: 272, x: 12, y: 40, width: 260, height: 150, toJSON: () => ({}) }) as DOMRect;
    act(() => publishInset('hearing', { edge: 'top', rect: { ...beside, bottom: 121 } }));
    expect(list.style.top).toBe(listTop(121 + 8 - SHIFT_BASE));
  });

  it('6.5-6 no rect, a bottom rect, or a top rect clear of the list\'s span leaves calc(100% + 4px)', () => {
    const nav = mountNavAt(390);
    const list = openList(nav);
    expect(list.style.top).toBe(listTop(0));

    // Placed so that clearing it would pass the floor: only its edge keeps the list where it is.
    act(() => publishInset('hearing', { edge: 'bottom', rect: { top: 300, bottom: 420, left: 8, right: 166 } }));
    expect(list.style.top).toBe(listTop(0));
    act(() => publishInset('camera', { edge: 'bottom', rect: { top: 300, bottom: 420, left: 8, right: 166 } }));
    expect(list.style.top).toBe(listTop(0));
    act(() => publishInset('camera', null));

    // The list spans x 12 to 192. A rect that starts at its right edge, or ends at its left edge, is clear of it.
    for (const clear of [{ left: 192, right: 400 }, { left: 0, right: 12 }, { left: 400, right: 600 }]) {
      act(() => publishInset('hearing', { edge: 'top', rect: { top: 44, bottom: 166, ...clear } }));
      expect(list.style.top).toBe(listTop(0));
    }
    // One pixel inside the span on either side it shifts, so the rects above were clear because of where they sit.
    for (const inside of [{ left: 191, right: 400 }, { left: 0, right: 13 }]) {
      act(() => publishInset('hearing', { edge: 'top', rect: { top: 44, bottom: 166, ...inside } }));
      expect(list.style.top).toBe(listTop(134));
    }
  });

  it('6.5-7 a shift that would leave less than MIN_CLEARED_HEIGHT keeps calc(100% + 4px)', () => {
    const nav = mountNavAt(390);
    const height = window.innerHeight;
    const list = openList(nav);
    expect(MIN_CLEARED_HEIGHT).toBe(120);

    // The shifted list starts at rect.bottom + 8, and at least MIN_CLEARED_HEIGHT of viewport must remain below that line.
    const fits: IndicatorRect = { ...HEARING_TL, bottom: height - 8 - MIN_CLEARED_HEIGHT };
    act(() => publishInset('hearing', { edge: 'top', rect: fits }));
    expect(list.style.top).toBe(listTop(fits.bottom + 8 - SHIFT_BASE));
    act(() => publishInset('hearing', { edge: 'top', rect: { ...fits, bottom: fits.bottom + 1 } }));
    expect(list.style.top).toBe(listTop(0));
  });

  it('6.5-8 the open list follows a rect published while it is open, and clears a camera rect like a hearing rect', () => {
    const nav = mountNavAt(390);
    const list = openList(nav);
    expect(list.style.top).toBe(listTop(0));

    act(() => publishInset('hearing', { edge: 'top', rect: HEARING_TL }));
    expect(list.style.top).toBe(listTop(134));
    act(() => publishInset('hearing', null));
    expect(list.style.top).toBe(listTop(0));

    act(() => publishInset('camera', { edge: 'top', rect: CAMERA_TL }));
    expect(list.style.top).toBe(listTop(CAMERA_TL.bottom + 8 - SHIFT_BASE));
    expect(list.style.top).toBe('calc(100% + 52px)');
    act(() => publishInset('hearing', { edge: 'top', rect: HEARING_TL }));
    expect(list.style.top).toBe(listTop(134));

    // Closing the list and opening it again measures it afresh.
    fireEvent.keyDown(within(nav).getByRole('button', { name: 'Navigate' }), { key: 'Escape' });
    expect(nav.querySelector('ul')).toBeNull();
    expect(openList(nav).style.top).toBe(listTop(134));
  });

  it('6.5-9 the band\'s and BRIDGE\'s own rects do not move the list', () => {
    const nav = mountNavAt(390);
    const list = openList(nav);
    // The band's own rect overlaps the list's span and ends 4 px above where the list starts: cleared, it would shift the list.
    expect(getInsets().band).toEqual({ edge: 'top', rect: NAV_RECT });
    expect(NAV_RECT.bottom + 8).toBeGreaterThan(SHIFT_BASE);
    expect(list.style.top).toBe(listTop(0));

    act(() => publishInset('launcher', { edge: 'top', rect: { top: 12, bottom: 60, left: 100, right: 150 } }));
    expect(getInsets().launcher).toBeDefined();
    expect(list.style.top).toBe(listTop(0));

    act(() => publishInset('hearing', { edge: 'top', rect: HEARING_TL }));
    expect(list.style.top).toBe(listTop(134));
  });

  it('6.5-10 the shown list is bounded to the window and scrolls: maxHeight = innerHeight - (nav.bottom + 4 + shift) - 4', () => {
    setHeight(360);
    const nav = mountNavAt(390);
    expect(window.innerHeight).toBe(360);
    const list = openList(nav);
    // No rect: 360 - (36 + 4) - 4.
    expect(list.style.top).toBe(listTop(0));
    expect(list.style.maxHeight).toBe('316px');
    expect(list.style.overflowY).toBe('auto');
    expect(list.style.boxSizing).toBe('border-box');

    // Hearing bottom 200: shift 200 + 8 - 40 = 168, so 360 - (36 + 4 + 168) - 4 = 148 (and 152 of window remain, over the floor).
    act(() => publishInset('hearing', { edge: 'top', rect: { ...HEARING_TL, bottom: 200 } }));
    expect(list.style.top).toBe('calc(100% + 172px)');
    expect(list.style.maxHeight).toBe('148px');
    expect(list.style.overflowY).toBe('auto');
    expect(list.style.boxSizing).toBe('border-box');

    act(() => publishInset('hearing', null));
    expect(list.style.maxHeight).toBe('316px');
    // A closed list carries no bound into its next opening.
    fireEvent.keyDown(within(nav).getByRole('button', { name: 'Navigate' }), { key: 'Escape' });
    expect(nav.querySelector('ul')).toBeNull();
    expect(openList(nav).style.maxHeight).toBe('316px');
  });

  it('6.5-11 a height-only resize while the list is open re-runs the clearance', () => {
    setHeight(260);
    expect(window.innerHeight).toBe(260);
    const nav = mountNavAt(390);
    const list = openList(nav);
    act(() => publishInset('hearing', { edge: 'top', rect: { ...HEARING_TL, bottom: 144 } }));
    // Shift 144 + 8 - 40 = 112 would leave 260 - 152 = 108 < 120: refused, so 260 - 40 - 4 = 216.
    expect(list.style.top).toBe(listTop(0));
    expect(list.style.maxHeight).toBe('216px');

    const width = window.innerWidth;
    setHeight(800);
    expect(window.innerHeight).toBe(800);
    act(() => { window.dispatchEvent(new Event('resize')); });
    expect(window.innerWidth).toBe(width);
    // 800 - 152 = 648 remain: shift 112, and 800 - (36 + 4 + 112) - 4 = 644.
    expect(list.style.top).toBe('calc(100% + 116px)');
    expect(list.style.maxHeight).toBe('644px');
  });
});
