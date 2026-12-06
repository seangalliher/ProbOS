/* AD-1308 S2b M2 (6.3): the pure placement of the room and the clearance arithmetic. */
import { describe, expect, it } from 'vitest';

import { clearanceBelow, MIN_CLEARED_HEIGHT, type IndicatorRect } from '../../ui/indicatorInset';
import { placeRoom } from '../roomPlacement';

// The pre-2b clamp, as AgentProfilePanel.tsx computed it before placeRoom (written out on purpose).
function legacyClamp(size: { w: number; h: number }, pos: { x: number; y: number }, viewport: { w: number; h: number }) {
  const width = Math.min(size.w, viewport.w);
  const height = Math.min(size.h, viewport.h);
  const left = Math.max(0, Math.min(viewport.w - width, Number.isFinite(pos.x) ? pos.x : 0));
  const top = Math.max(0, Math.min(viewport.h - height, Number.isFinite(pos.y) ? pos.y : 0));
  return { left, top, width, height };
}

const BLOCK_RIGHT_390: IndicatorRect = { top: 44, bottom: 96, left: 10, right: 382 };

describe('clearanceBelow', () => {
  it('6.3-1 clearanceBelow is 0 without a rect or without horizontal overlap', () => {
    const rect: IndicatorRect = { top: 44, bottom: 96, left: 100, right: 200 };
    expect(clearanceBelow(rect, { left: 100, right: 200 }, 0)).toBeGreaterThan(0);
    expect(clearanceBelow(null, { left: 0, right: 1000 }, 0)).toBe(0);
    expect(clearanceBelow(rect, { left: 200, right: 300 }, 0)).toBe(0);
    expect(clearanceBelow(rect, { left: 0, right: 100 }, 0)).toBe(0);
  });

  it('6.3-2 clearanceBelow is rect.bottom + 8 - top when overlapping, never negative', () => {
    const rect: IndicatorRect = { top: 44, bottom: 96, left: 100, right: 200 };
    const span = { left: 0, right: 150 };
    expect(clearanceBelow(rect, span, 0)).toBe(104);
    expect(clearanceBelow(rect, span, 60)).toBe(44);
    expect(clearanceBelow(rect, span, 500)).toBe(0);
    expect(clearanceBelow(rect, span, 60, 20)).toBe(56);
  });

  it('6.3-9 clearanceBelow is 0 when less than MIN_CLEARED_HEIGHT would remain above span.bottom', () => {
    const rect: IndicatorRect = { top: 44, bottom: 96, left: 100, right: 200 };
    const span = { left: 0, right: 150 };
    expect(MIN_CLEARED_HEIGHT).toBe(120);
    expect(clearanceBelow(rect, span, 0)).toBe(104);
    expect(clearanceBelow(rect, { ...span, bottom: 224 }, 0)).toBe(104);
    expect(clearanceBelow(rect, { ...span, bottom: 223 }, 0)).toBe(0);
  });
});

describe('placeRoom', () => {
  // S3c 4.5 (P7): the input names the side the rect is cleared from, so `indicator: X` is now `above: [X]` and
  // `indicator: null` is `above: []`. Values and expectations are unchanged.
  it('6.3-3 placeRoom at 390 with the block at 44..96 on the right puts the room\'s top at 104 when pos.y is 0', () => {
    const viewport = { w: 390, h: 844 };
    const size = { w: 420, h: 580 };
    const pos = { x: 0, y: 0 };
    expect(legacyClamp(size, pos, viewport).top).toBe(0);
    expect(placeRoom({ size, pos, viewport, above: [BLOCK_RIGHT_390] })).toEqual({ left: 0, top: 104, width: 390, height: 580 });
  });

  it('6.3-4 placeRoom keeps pos.y when it is already below the block', () => {
    const viewport = { w: 390, h: 844 };
    const size = { w: 420, h: 580 };
    const pos = { x: 0, y: 200 };
    expect(legacyClamp(size, pos, viewport).top).toBe(200);
    expect(placeRoom({ size, pos, viewport, above: [BLOCK_RIGHT_390] })).toEqual({ left: 0, top: 200, width: 390, height: 580 });
  });

  it('6.3-5 placeRoom shrinks the height so the room ends at the viewport bottom', () => {
    const viewport = { w: 390, h: 600 };
    const size = { w: 420, h: 580 };
    expect(legacyClamp(size, { x: 0, y: 0 }, viewport).height).toBe(580);
    const placed = placeRoom({ size, pos: { x: 0, y: 0 }, viewport, above: [BLOCK_RIGHT_390] });
    expect(placed.top).toBe(104);
    expect(placed.height).toBe(496);
    expect(placed.top + placed.height).toBe(viewport.h);
  });

  it('6.3-6 placeRoom with no indicator equals the pre-2b clamp', () => {
    const viewport = { w: 900, h: 1000 };
    const cases = [
      { size: { w: 420, h: 580 }, pos: { x: 100, y: 100 }, want: { left: 100, top: 100, width: 420, height: 580 } },
      { size: { w: 1600, h: 1200 }, pos: { x: 100, y: 100 }, want: { left: 0, top: 0, width: 900, height: 1000 } },
      { size: { w: 820, h: 760 }, pos: { x: 5000, y: 5000 }, want: { left: 80, top: 240, width: 820, height: 760 } },
      { size: { w: 320, h: 360 }, pos: { x: 0, y: 0 }, want: { left: 0, top: 0, width: 320, height: 360 } },
    ];
    for (const { size, pos, want } of cases) {
      const legacy = legacyClamp(size, pos, viewport);
      expect(legacy).toEqual(want);
      expect(placeRoom({ size, pos, viewport, above: [] })).toEqual(legacy);
    }
  });

  it('6.3-7 a block on the right does not move a room at the left at 1440', () => {
    const viewport = { w: 1440, h: 900 };
    const size = { w: 420, h: 580 };
    const pos = { x: 100, y: 100 };
    const block: IndicatorRect = { top: 44, bottom: 96, left: 1000, right: 1432 };
    expect(block.left).toBeGreaterThanOrEqual(pos.x + size.w);
    expect(placeRoom({ size, pos, viewport, above: [block] })).toEqual(legacyClamp(size, pos, viewport));
  });

  it('6.3-8 width and left are unchanged by the block', () => {
    const viewport = { w: 390, h: 844 };
    const size = { w: 420, h: 580 };
    const without = placeRoom({ size, pos: { x: 30, y: 0 }, viewport, above: [] });
    const withBlock = placeRoom({ size, pos: { x: 30, y: 0 }, viewport, above: [BLOCK_RIGHT_390] });
    expect(withBlock.top).not.toBe(without.top);
    expect(withBlock.width).toBe(without.width);
    expect(withBlock.left).toBe(without.left);
  });

  it('6.3-10 placeRoom keeps the pre-2b clamp when the block reaches too close to the viewport bottom', () => {
    const viewport = { w: 1440, h: 1000 };
    const size = { w: 420, h: 580 };
    const pos = { x: 1000, y: 100 };
    const legacy = legacyClamp(size, pos, viewport);
    expect(legacy).toEqual({ left: 1000, top: 100, width: 420, height: 580 });
    const block = (bottom: number): IndicatorRect => ({ top: 44, bottom, left: 1052, right: 1432 });
    expect(block(0).left).toBeLessThan(legacy.left + legacy.width);
    expect(placeRoom({ size, pos, viewport, above: [block(992)] })).toEqual(legacy);
    expect(placeRoom({ size, pos, viewport, above: [block(872)] })).toEqual({ left: 1000, top: 880, width: 420, height: 120 });
    expect(placeRoom({ size, pos, viewport, above: [block(873)] })).toEqual(legacy);
  });
});
