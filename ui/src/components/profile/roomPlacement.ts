/* AD-1308 S2b (S2b-D8): where a crew member's quarters sit. With no hearing block this is the #1369 clamp,
 * unchanged; with a block that overlaps the room horizontally the room starts below it and its height shrinks to
 * fit, unless less than MIN_CLEARED_HEIGHT of viewport would remain below the block (then the clamp is unchanged). */
import { clearanceBelow, type IndicatorRect } from '../ui/indicatorInset';

export interface RoomPlacement { left: number; top: number; width: number; height: number }

export function placeRoom(input: {
  size: { w: number; h: number }; pos: { x: number; y: number };
  viewport: { w: number; h: number }; indicator: IndicatorRect | null;
}): RoomPlacement {
  const { size, pos, viewport, indicator } = input;
  const width = Math.min(size.w, viewport.w);
  const baseHeight = Math.min(size.h, viewport.h);
  const left = Math.max(0, Math.min(viewport.w - width, Number.isFinite(pos.x) ? pos.x : 0));
  const baseTop = Math.max(0, Math.min(viewport.h - baseHeight, Number.isFinite(pos.y) ? pos.y : 0));
  const minTop = clearanceBelow(indicator, { left, right: left + width, bottom: viewport.h }, 0);
  const top = Math.max(baseTop, minTop);
  const height = Math.max(0, Math.min(baseHeight, viewport.h - top));
  return { left, top, width, height };
}
