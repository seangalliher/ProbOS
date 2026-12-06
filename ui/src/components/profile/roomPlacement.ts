/* AD-1308 S2b (S2b-D8), S3c: where a crew member's quarters sit. With nothing published this is the #1369 clamp, unchanged. A
 * published rect that overlaps the room horizontally and sits above it (the band, BRIDGE or a top indicator) moves the room to
 * start below it and shrinks its height to fit; one that sits below it (a bottom indicator, F68) shortens the room so that it
 * ends above that rect. Either is skipped when less than MIN_CLEARED_HEIGHT would remain (the clamp is then unchanged). */
import { clearanceAboveAll, clearanceBelowAll, type IndicatorRect } from '../ui/indicatorInset';

export interface RoomPlacement { left: number; top: number; width: number; height: number }

export function placeRoom(input: {
  size: { w: number; h: number }; pos: { x: number; y: number };
  viewport: { w: number; h: number };
  above?: readonly IndicatorRect[];   // the room starts below each of these it overlaps horizontally
  below?: readonly IndicatorRect[];   // the room ends above each of these it overlaps horizontally
}): RoomPlacement {
  const { size, pos, viewport, above, below } = input;
  const width = Math.min(size.w, viewport.w);
  const baseHeight = Math.min(size.h, viewport.h);
  const left = Math.max(0, Math.min(viewport.w - width, Number.isFinite(pos.x) ? pos.x : 0));
  const baseTop = Math.max(0, Math.min(viewport.h - baseHeight, Number.isFinite(pos.y) ? pos.y : 0));
  const span = { left, right: left + width };
  const minTop = clearanceBelowAll(above ?? [], { ...span, bottom: viewport.h }, 0);
  const top = Math.max(baseTop, minTop);
  const fitted = Math.max(0, Math.min(baseHeight, viewport.h - top));
  const height = Math.max(0, fitted - clearanceAboveAll(below ?? [], { ...span, top }, top + fitted));
  return { left, top, width, height };
}
