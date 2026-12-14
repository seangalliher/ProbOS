/**
 * AD-1312 S4 (S4-D11), section 6.8: Personnel's box as a pure function of its stored rectangle, its mode and the window. The numbers are
 * the whole contract jsdom can prove (it has no layout): the band's 40 px, the 768 px threshold under which every mode fills the window,
 * the clamps from 768 px, and the 640 px under which the two panes stack. Each case states the premise its comparison rests on.
 */
import { describe, it, expect } from 'vitest';

import { PERSONNEL_FULL_BELOW, PERSONNEL_PANES_STACK_BELOW, personnelRect } from '../personnelRect';
import { PERSONNEL_DEFAULT_RECT, type WardRoomDisplayMode } from '../../../store/useStore';

const MODES: WardRoomDisplayMode[] = ['floating', 'docked', 'maximized'];

describe('personnelRect (AD-1312 S4, 6.8)', () => {
  it('6.8-1 at 390 by 844 every mode fills the window under the band, whatever rectangle is stored', () => {
    const stored = { x: 5000, y: -700, w: 2000, h: 90 };
    for (const mode of MODES) {
      expect(personnelRect(stored, mode, 390, 844)).toEqual({ left: 0, top: 40, width: 390, height: 804, full: true, stacked: true });
    }
    // Premise: the threshold is the line between the two layouts, so the same call at 768 is a placed box and one pixel below it is not.
    expect(PERSONNEL_FULL_BELOW).toBe(768);
    expect(personnelRect(PERSONNEL_DEFAULT_RECT, 'floating', PERSONNEL_FULL_BELOW - 1, 844).full).toBe(true);
    expect(personnelRect(PERSONNEL_DEFAULT_RECT, 'floating', PERSONNEL_FULL_BELOW, 844)).toMatchObject({ left: 0, top: 80, width: 768, full: false });
  });

  it('6.8-2 at 1440 by 900 a stored rectangle is clamped under the band, NaN falls back to the default, docked and maximized keep their edges', () => {
    expect(personnelRect({ x: 2000, y: -50, w: 2000, h: 2000 }, 'floating', 1440, 900))
      .toEqual({ left: 0, top: 40, width: 1440, height: 860, full: false, stacked: false });
    // Premise: a rectangle that fits is not moved, so the clamp above is what moved the first one.
    expect(personnelRect(PERSONNEL_DEFAULT_RECT, 'floating', 1440, 900))
      .toEqual({ left: 120, top: 80, width: 880, height: 660, full: false, stacked: false });
    expect(personnelRect({ x: NaN, y: NaN, w: NaN, h: NaN }, 'floating', 1440, 900))
      .toEqual({ left: PERSONNEL_DEFAULT_RECT.x, top: PERSONNEL_DEFAULT_RECT.y, width: PERSONNEL_DEFAULT_RECT.w, height: PERSONNEL_DEFAULT_RECT.h, full: false, stacked: false });
    expect(personnelRect(PERSONNEL_DEFAULT_RECT, 'docked', 1440, 900))
      .toEqual({ left: 920, top: 40, width: 520, height: 860, full: false, stacked: true });
    expect(personnelRect(PERSONNEL_DEFAULT_RECT, 'maximized', 1440, 900))
      .toEqual({ left: 16, top: 40, width: 1408, height: 844, full: false, stacked: false });
  });

  it('6.8-3 the panes stack when the box is just under PERSONNEL_PANES_STACK_BELOW and not at it', () => {
    const wide = (w: number): ReturnType<typeof personnelRect> => personnelRect({ x: 0, y: 40, w, h: 600 }, 'floating', 1440, 900);
    // Premise: the stored width is the box's width, so the flag compares the box and not the window.
    expect(wide(PERSONNEL_PANES_STACK_BELOW - 1).width).toBe(PERSONNEL_PANES_STACK_BELOW - 1);
    expect(wide(PERSONNEL_PANES_STACK_BELOW - 1).stacked).toBe(true);
    expect(wide(PERSONNEL_PANES_STACK_BELOW).width).toBe(PERSONNEL_PANES_STACK_BELOW);
    expect(wide(PERSONNEL_PANES_STACK_BELOW).stacked).toBe(false);
    // The consequences S4-D11 states: docked (520) stacks, and maximized at the threshold window (736) does not.
    expect(personnelRect(PERSONNEL_DEFAULT_RECT, 'docked', 1440, 900).stacked).toBe(true);
    expect(personnelRect(PERSONNEL_DEFAULT_RECT, 'maximized', 768, 1024)).toMatchObject({ width: 736, stacked: false });
  });
});
