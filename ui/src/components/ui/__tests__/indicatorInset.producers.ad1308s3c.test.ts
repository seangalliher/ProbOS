/* AD-1308 S3c M3a (6.3): the inset module keeps one entry per named producer, each with an edge, and stores a rect with a
 * non-finite field as absence (F69, S3c-D14); clearanceAbove is the bottom-edge twin of clearanceBelow. Every case puts back
 * every producer and every listener. */
import { afterEach, describe, expect, it, vi } from 'vitest';

import {
  INSET_PRODUCERS,
  MIN_CLEARED_HEIGHT,
  clearanceAbove,
  clearanceAboveAll,
  clearanceBelowAll,
  edgeRects,
  getInsets,
  publishInset,
  subscribeInsets,
  type IndicatorRect,
} from '../indicatorInset';

const RECT: IndicatorRect = { top: 44, bottom: 96, left: 100, right: 200 };
const unsubscribers: Array<() => void> = [];

function listen(): ReturnType<typeof vi.fn> {
  const listener = vi.fn();
  unsubscribers.push(subscribeInsets(listener));
  return listener;
}

afterEach(() => {
  while (unsubscribers.length > 0) unsubscribers.pop()?.();
  INSET_PRODUCERS.forEach((producer) => publishInset(producer, null));
});

describe('the named producers (S3c-D4)', () => {
  it('6.3-1 producers are independent, and getInsets returns the same object until an entry changes', () => {
    expect(INSET_PRODUCERS).toEqual(['band', 'launcher', 'hearing', 'camera']);
    const empty = getInsets();
    expect(empty).toEqual({});
    publishInset('band', { edge: 'top', rect: RECT });
    const withBand = getInsets();
    expect(withBand).not.toBe(empty);
    expect(withBand).toEqual({ band: { edge: 'top', rect: RECT } });
    expect(getInsets()).toBe(withBand);
    publishInset('band', { edge: 'top', rect: { ...RECT } });
    expect(getInsets()).toBe(withBand);

    publishInset('launcher', { edge: 'top', rect: { top: 12, bottom: 36, left: 1380, right: 1428 } });
    expect(getInsets()).not.toBe(withBand);
    expect(getInsets().band).toBe(withBand.band);
    expect(Object.keys(getInsets())).toEqual(['band', 'launcher']);
    publishInset('band', null);
    expect(Object.keys(getInsets())).toEqual(['launcher']);

    const entry = { edge: 'bottom' as const, rect: { ...RECT } };
    publishInset('hearing', entry);
    entry.rect.top = 999;
    expect(getInsets().hearing).toEqual({ edge: 'bottom', rect: RECT });
  });

  it('6.3-2 an unchanged entry notifies nobody; a changed edge or rect notifies once', () => {
    publishInset('hearing', { edge: 'top', rect: RECT });
    const listener = listen();
    publishInset('hearing', { edge: 'top', rect: RECT });
    publishInset('hearing', { edge: 'top', rect: { ...RECT } });
    publishInset('band', null);
    expect(listener).not.toHaveBeenCalled();

    publishInset('hearing', { edge: 'bottom', rect: RECT });
    expect(listener).toHaveBeenCalledTimes(1);
    for (const field of ['top', 'bottom', 'left', 'right'] as const) {
      publishInset('hearing', { edge: 'bottom', rect: RECT });
      listener.mockClear();
      publishInset('hearing', { edge: 'bottom', rect: { ...RECT, [field]: RECT[field] + 1 } });
      expect(listener, field).toHaveBeenCalledTimes(1);
    }
    listener.mockClear();
    publishInset('hearing', null);
    expect(listener).toHaveBeenCalledTimes(1);
    publishInset('hearing', null);
    expect(listener).toHaveBeenCalledTimes(1);
  });

  it('6.3-3 F69: an entry with NaN or an infinite top, bottom, left or right is stored as absent', () => {
    const listener = listen();
    for (const field of ['top', 'bottom', 'left', 'right'] as const) {
      for (const bad of [Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]) {
        publishInset('band', { edge: 'top', rect: { ...RECT, [field]: bad } });
        expect(getInsets().band, `${field} ${bad}`).toBeUndefined();
        expect('band' in getInsets(), `${field} ${bad}`).toBe(false);
      }
    }
    expect(getInsets()).toEqual({});
    expect(listener).not.toHaveBeenCalled();
  });

  it('6.3-4 F69: a non-finite entry replaces a finite one with absence and notifies once; a second non-finite entry notifies nobody', () => {
    publishInset('launcher', { edge: 'top', rect: RECT });
    const listener = listen();
    publishInset('launcher', { edge: 'top', rect: { ...RECT, top: Number.NaN } });
    expect(getInsets().launcher).toBeUndefined();
    expect(listener).toHaveBeenCalledTimes(1);
    publishInset('launcher', { edge: 'top', rect: { ...RECT, bottom: Number.POSITIVE_INFINITY } });
    expect(getInsets().launcher).toBeUndefined();
    expect(listener).toHaveBeenCalledTimes(1);
  });

  it('6.3-5 edgeRects returns the rects of the named producers with that edge, in INSET_PRODUCERS order', () => {
    const rects = {
      band: { top: 12, bottom: 36, left: 12, right: 700 },
      launcher: { top: 12, bottom: 36, left: 1380, right: 1428 },
      hearing: { top: 900, bottom: 960, left: 8, right: 300 },
      camera: { top: 44, bottom: 70, left: 1200, right: 1432 },
    };
    publishInset('band', { edge: 'top', rect: rects.band });
    publishInset('launcher', { edge: 'top', rect: rects.launcher });
    publishInset('hearing', { edge: 'bottom', rect: rects.hearing });
    publishInset('camera', { edge: 'top', rect: rects.camera });
    const insets = getInsets();

    expect(edgeRects(insets, 'top', ['camera', 'hearing', 'band'])).toEqual([rects.band, rects.camera]);
    expect(edgeRects(insets, 'bottom', ['camera', 'hearing', 'band'])).toEqual([rects.hearing]);
    expect(edgeRects(insets, 'top', INSET_PRODUCERS)).toEqual([rects.band, rects.launcher, rects.camera]);
    expect(edgeRects(insets, 'bottom', ['band', 'launcher'])).toEqual([]);
    expect(edgeRects(insets, 'top', [])).toEqual([]);
    expect(edgeRects({}, 'top', INSET_PRODUCERS)).toEqual([]);
  });
});

describe('clearanceAbove (S3c-D9) and the largest-of helpers', () => {
  const rect: IndicatorRect = { top: 700, bottom: 752, left: 100, right: 200 };

  it('6.3-6 clearanceAbove is 0 without a rect or without overlap, bottom - (rect.top - gap) when overlapping, never negative', () => {
    expect(clearanceAbove(null, { left: 0, right: 1000 }, 900)).toBe(0);
    expect(clearanceAbove(rect, { left: 200, right: 300 }, 900)).toBe(0);
    expect(clearanceAbove(rect, { left: 0, right: 100 }, 900)).toBe(0);
    expect(clearanceAbove(rect, { left: 0, right: 150 }, 900)).toBe(900 - (700 - 8));
    expect(clearanceAbove(rect, { left: 0, right: 150 }, 700)).toBe(8);
    expect(clearanceAbove(rect, { left: 0, right: 150 }, 692)).toBe(0);
    expect(clearanceAbove(rect, { left: 0, right: 150 }, 500)).toBe(0);
    expect(clearanceAbove(rect, { left: 0, right: 150 }, 900, 20)).toBe(900 - (700 - 20));
  });

  it('6.3-7 clearanceAbove is 0 when less than MIN_CLEARED_HEIGHT would remain below span.top', () => {
    const span = { left: 0, right: 150 };
    expect(MIN_CLEARED_HEIGHT).toBe(120);
    expect(clearanceAbove(rect, span, 900)).toBe(208);
    expect(clearanceAbove(rect, { ...span, top: 572 }, 900)).toBe(208);
    expect(clearanceAbove(rect, { ...span, top: 573 }, 900)).toBe(0);
  });

  it('6.3-8 clearanceBelowAll and clearanceAboveAll take the largest clearance; an empty list is 0', () => {
    const span = { left: 0, right: 500 };
    const low: IndicatorRect = { top: 12, bottom: 36, left: 10, right: 100 };
    const high: IndicatorRect = { top: 44, bottom: 96, left: 50, right: 400 };
    const apart: IndicatorRect = { top: 44, bottom: 200, left: 900, right: 990 };
    expect(clearanceBelowAll([], span, 0)).toBe(0);
    expect(clearanceBelowAll([low], span, 0)).toBe(44);
    expect(clearanceBelowAll([low, high, apart], span, 0)).toBe(104);
    expect(clearanceBelowAll([apart, high, low], span, 0)).toBe(104);

    const near: IndicatorRect = { top: 800, bottom: 852, left: 50, right: 400 };
    const far: IndicatorRect = { top: 700, bottom: 752, left: 10, right: 100 };
    expect(clearanceAboveAll([], span, 900)).toBe(0);
    expect(clearanceAboveAll([near], span, 900)).toBe(108);
    expect(clearanceAboveAll([near, far, apart], span, 900)).toBe(208);
    expect(clearanceAboveAll([apart, far, near], span, 900)).toBe(208);

    const below = { left: 0, right: 500, bottom: 200 };
    expect(clearanceBelowAll([high], below, 0)).toBe(0);
    expect(clearanceBelowAll([low], below, 0)).toBe(44);
    expect(clearanceBelowAll([low, high], below, 0)).toBe(44);
    expect(clearanceBelowAll([high, low], below, 0)).toBe(44);

    const above = { left: 0, right: 500, top: 600 };
    expect(clearanceAboveAll([far], above, 900)).toBe(0);
    expect(clearanceAboveAll([near], above, 900)).toBe(108);
    expect(clearanceAboveAll([near, far], above, 900)).toBe(108);
    expect(clearanceAboveAll([far, near], above, 900)).toBe(108);
  });
});
