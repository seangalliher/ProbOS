/* AD-1308 S3c M3a (6.6-1 to 6.6-7): the room starts below every published top rect it overlaps horizontally (the band, BRIDGE,
 * a top indicator) and is that much shorter; with no rect it is the #1369 clamp, as in 2b. Pure arithmetic: the rects are
 * written out, as the band, BRIDGE and the hearing block would measure them in a 1440 px window. The bottom side is M4's. */
import { describe, expect, it } from 'vitest';

import { MIN_CLEARED_HEIGHT, type IndicatorRect } from '../../ui/indicatorInset';
import { placeRoom } from '../roomPlacement';

// The pre-2b clamp, as roomPlacement.ad1308s2b.test.ts writes it out on purpose.
function legacyClamp(size: { w: number; h: number }, pos: { x: number; y: number }, viewport: { w: number; h: number }) {
  const width = Math.min(size.w, viewport.w);
  const height = Math.min(size.h, viewport.h);
  const left = Math.max(0, Math.min(viewport.w - width, Number.isFinite(pos.x) ? pos.x : 0));
  const top = Math.max(0, Math.min(viewport.h - height, Number.isFinite(pos.y) ? pos.y : 0));
  return { left, top, width, height };
}

const VIEWPORT = { w: 1440, h: 1000 };
const BAND: IndicatorRect = { top: 12, bottom: 36, left: 12, right: 640 };
const BRIDGE: IndicatorRect = { top: 12, bottom: 36, left: 1380, right: 1428 };
const HEARING: IndicatorRect = { top: 44, bottom: 96, left: 1000, right: 1432 };

describe('placeRoom clears what is above it (S3c-D5, S3c-D6)', () => {
  it('6.6-1 a room overlapping the band starts at band.bottom + 8 and is that much shorter; the size argument is not mutated', () => {
    const size = Object.freeze({ w: 2400, h: 1600 });
    const pos = Object.freeze({ x: 100, y: 100 });
    const above = Object.freeze([Object.freeze({ ...BAND })]);
    expect(placeRoom({ size, pos, viewport: VIEWPORT, above })).toEqual({ left: 0, top: 44, width: 1440, height: 956 });
    expect(size).toEqual({ w: 2400, h: 1600 });
    expect(pos).toEqual({ x: 100, y: 100 });
    expect(above).toEqual([BAND]);
  });

  it('6.6-2 a room clear of the band horizontally keeps top 0', () => {
    const size = { w: 420, h: 1000 };
    expect(placeRoom({ size, pos: { x: 800, y: 0 }, viewport: VIEWPORT, above: [BAND] }))
      .toEqual({ left: 800, top: 0, width: 420, height: 1000 });
    expect(placeRoom({ size, pos: { x: BAND.right, y: 0 }, viewport: VIEWPORT, above: [BAND] }))
      .toEqual({ left: BAND.right, top: 0, width: 420, height: 1000 });
    expect(placeRoom({ size, pos: { x: BAND.right - 1, y: 0 }, viewport: VIEWPORT, above: [BAND] }).top).toBe(44);
  });

  it('6.6-3 a room already below the band is unchanged', () => {
    const size = { w: 420, h: 580 };
    for (const y of [60, 100, 420]) {
      const pos = { x: 100, y };
      expect(placeRoom({ size, pos, viewport: VIEWPORT, above: [BAND] })).toEqual(legacyClamp(size, pos, VIEWPORT));
    }
    expect(placeRoom({ size, pos: { x: 100, y: 44 }, viewport: VIEWPORT, above: [BAND] })).toEqual({ left: 100, top: 44, width: 420, height: 580 });
  });

  it('6.6-4 a narrow full-height room at the right starts below BRIDGE\'s rect', () => {
    const size = { w: 380, h: 2000 };
    const pos = { x: 5000, y: 0 };
    expect(placeRoom({ size, pos, viewport: VIEWPORT, above: [BAND] })).toEqual({ left: 1060, top: 0, width: 380, height: 1000 });
    expect(placeRoom({ size, pos, viewport: VIEWPORT, above: [BRIDGE] })).toEqual({ left: 1060, top: 44, width: 380, height: 956 });
    expect(placeRoom({ size, pos, viewport: VIEWPORT, above: [BAND, BRIDGE] })).toEqual({ left: 1060, top: 44, width: 380, height: 956 });
  });

  it('6.6-5 with several above rects the largest clearance wins', () => {
    const size = { w: 2400, h: 1600 };
    const pos = { x: 0, y: 0 };
    for (const above of [[BAND, BRIDGE, HEARING], [HEARING, BAND, BRIDGE], [BAND, HEARING, BRIDGE]]) {
      expect(placeRoom({ size, pos, viewport: VIEWPORT, above })).toEqual({ left: 0, top: 104, width: 1440, height: 896 });
    }
  });

  it('6.6-6 the band is not cleared when less than MIN_CLEARED_HEIGHT would remain', () => {
    const size = { w: 2400, h: 1600 };
    const pos = { x: 0, y: 0 };
    expect(MIN_CLEARED_HEIGHT).toBe(120);
    expect(placeRoom({ size, pos, viewport: { w: 1440, h: 164 }, above: [BAND] })).toEqual({ left: 0, top: 44, width: 1440, height: 120 });
    expect(placeRoom({ size, pos, viewport: { w: 1440, h: 163 }, above: [BAND] })).toEqual({ left: 0, top: 0, width: 1440, height: 163 });
  });

  it('6.6-7 with no rects the result equals 2b\'s clamp (three rows from 6.3-6 of 2b)', () => {
    const viewport = { w: 900, h: 1000 };
    const rows = [
      { size: { w: 420, h: 580 }, pos: { x: 100, y: 100 }, want: { left: 100, top: 100, width: 420, height: 580 } },
      { size: { w: 1600, h: 1200 }, pos: { x: 100, y: 100 }, want: { left: 0, top: 0, width: 900, height: 1000 } },
      { size: { w: 820, h: 760 }, pos: { x: 5000, y: 5000 }, want: { left: 80, top: 240, width: 820, height: 760 } },
    ];
    for (const { size, pos, want } of rows) {
      expect(legacyClamp(size, pos, viewport)).toEqual(want);
      expect(placeRoom({ size, pos, viewport })).toEqual(want);
      expect(placeRoom({ size, pos, viewport, above: [] })).toEqual(want);
    }
  });
});
