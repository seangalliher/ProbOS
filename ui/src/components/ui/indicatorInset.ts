/* AD-1308 S2b (S2b-D6): the hearing block publishes its measured rect here, so the Bridge and the crew
 * member's quarters can start below it. A one-value external store; a `null` rect means no block is shown,
 * or it sits in a bottom corner (a bottom block is not cleared from the top, so nothing is published for it). */
import { useSyncExternalStore } from 'react';

export interface IndicatorRect { top: number; bottom: number; left: number; right: number }

/** Below the cleared line at least this much viewport must remain, or the content overlaps the block as before 2b. */
export const MIN_CLEARED_HEIGHT = 120;

let current: IndicatorRect | null = null;
const listeners = new Set<() => void>();

/** Notifies only on a changed value; an unchanged finite rect keeps the stored object (useSyncExternalStore needs it). */
export function publishIndicatorRect(rect: IndicatorRect | null): void {
  if (rect === null || current === null) {
    if (rect === current) return;
  } else if (
    rect.top === current.top && rect.bottom === current.bottom
    && rect.left === current.left && rect.right === current.right
  ) {
    return;
  }
  current = rect === null ? null : { top: rect.top, bottom: rect.bottom, left: rect.left, right: rect.right };
  for (const listener of [...listeners]) listener();
}

export function getIndicatorRect(): IndicatorRect | null {
  return current;
}

export function subscribeIndicatorRect(listener: () => void): () => void {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

export function useIndicatorRect(): IndicatorRect | null {
  return useSyncExternalStore(subscribeIndicatorRect, getIndicatorRect, getIndicatorRect);
}

/** Pure: how far below `top` content must start to clear `rect` within the horizontal span; 0 when no overlap. */
export function clearanceBelow(
  rect: IndicatorRect | null,
  span: { left: number; right: number; bottom?: number },
  top: number,
  gap?: number,
): number {
  const c = rect && rect.left < span.right && rect.right > span.left
    ? Math.max(0, rect.bottom + (gap ?? 8) - top)
    : 0;
  return span.bottom !== undefined && span.bottom - (top + c) < MIN_CLEARED_HEIGHT ? 0 : c;
}
