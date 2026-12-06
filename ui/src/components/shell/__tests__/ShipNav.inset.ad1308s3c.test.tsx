/* AD-1308 S3c M3a (6.5-1 to 6.5-4): the band and BRIDGE publish their rects (edge top, S3c-D4, S3c-D6), and the nav paints at
 * z.menu while its list is shown (S3c-D7). The real stores and components; jsdom has no layout, so the rects come from a
 * getBoundingClientRect stub scoped to the nav's data-testid, BRIDGE's id and the list's tag. The list's shift is M4's (6.5-5
 * to 6.5-9). Every case puts back the stub, the stores, the globals, the window width and every producer. */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { BridgeLauncher } from '../../bridge/BridgeLauncher';
import { INSET_PRODUCERS, getInsets, publishInset, type IndicatorRect } from '../../ui/indicatorInset';
import { z } from '../../ui/tokens';
import { useSettingsStore } from '../../../store/useSettingsStore';
import { useStore } from '../../../store/useStore';
import { ShipNav } from '../ShipNav';

const NAV_RECT: IndicatorRect = { top: 12, bottom: 36, left: 12, right: 640 };
const LIST_RECT: IndicatorRect = { top: 40, bottom: 190, left: 12, right: 192 };
const LAUNCHER_RECT: IndicatorRect = { top: 12, bottom: 36, left: 1380, right: 1428 };

let rectSpy: ReturnType<typeof vi.spyOn> | undefined;
let originalWidth: PropertyDescriptor | undefined;

function setWidth(width: number): void {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: width });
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

beforeEach(() => {
  originalWidth = Object.getOwnPropertyDescriptor(window, 'innerWidth');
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
