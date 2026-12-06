/* AD-1308 S2b (S2b-D6), S3c (S3c-D4): what sits over the layout publishes its measured rect here, under its own name and
 * with an edge, so the Bridge and the crew member's quarters can start clear of it. An entry on the `top` edge is cleared
 * from above (content starts below it), one on the `bottom` edge from below (content ends above it). The hearing block in a
 * bottom corner is published too, under the edge `bottom` (F68), as one in a top corner is under `top`.
 * One external store, one entry per producer; a rect with a non-finite field is refused and stored as absence (F69). */
import { useLayoutEffect, useSyncExternalStore } from 'react';

export interface IndicatorRect { top: number; bottom: number; left: number; right: number }

/** Below the cleared line at least this much viewport must remain, or the content overlaps the block as before 2b. */
export const MIN_CLEARED_HEIGHT = 120;

export type InsetProducer = 'band' | 'launcher' | 'hearing' | 'camera';
export const INSET_PRODUCERS: readonly InsetProducer[] = ['band', 'launcher', 'hearing', 'camera'];
export type InsetEdge = 'top' | 'bottom';
export interface InsetEntry { readonly edge: InsetEdge; readonly rect: IndicatorRect }
export type Insets = Readonly<Partial<Record<InsetProducer, InsetEntry>>>;

let current: Insets = {};
const listeners = new Set<() => void>();

const isFiniteRect = (rect: IndicatorRect): boolean =>
  Number.isFinite(rect.top) && Number.isFinite(rect.bottom) && Number.isFinite(rect.left) && Number.isFinite(rect.right);

const sameEntry = (a: InsetEntry, b: InsetEntry): boolean =>
  a.edge === b.edge && a.rect.top === b.rect.top && a.rect.bottom === b.rect.bottom
  && a.rect.left === b.rect.left && a.rect.right === b.rect.right;

/** S3c-D4, S3c-D14 (F69): a non-finite field stores absence. Copies the entry; notifies only when the producer's entry changes. */
export function publishInset(producer: InsetProducer, entry: InsetEntry | null): void {
  const next: InsetEntry | undefined = entry !== null && isFiniteRect(entry.rect)
    ? { edge: entry.edge, rect: { top: entry.rect.top, bottom: entry.rect.bottom, left: entry.rect.left, right: entry.rect.right } }
    : undefined;
  const previous = current[producer];
  if (previous === undefined || next === undefined ? previous === next : sameEntry(previous, next)) return;
  const stored: { -readonly [P in InsetProducer]?: InsetEntry } = { ...current };
  if (next === undefined) delete stored[producer];
  else stored[producer] = next;
  current = stored;
  for (const listener of [...listeners]) listener();
}

/** The same object until an entry changes (useSyncExternalStore needs a stable snapshot). */
export function getInsets(): Insets {
  return current;
}

export function subscribeInsets(listener: () => void): () => void {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

export function useInsets(): Insets {
  return useSyncExternalStore(subscribeInsets, getInsets, getInsets);
}

/** The rects of `producers` (in INSET_PRODUCERS order) whose entry has `edge`. */
export function edgeRects(insets: Insets, edge: InsetEdge, producers: readonly InsetProducer[]): IndicatorRect[] {
  const rects: IndicatorRect[] = [];
  for (const producer of INSET_PRODUCERS) {
    const entry = insets[producer];
    if (entry !== undefined && entry.edge === edge && producers.includes(producer)) rects.push(entry.rect);
  }
  return rects;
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

/** Pure twin: how far above `bottom` content must end to clear `rect` within the span (rect.top - gap); 0 when no overlap,
 *  and 0 when `span.top` is given and less than MIN_CLEARED_HEIGHT would remain between it and the new bottom. */
export function clearanceAbove(
  rect: IndicatorRect | null,
  span: { left: number; right: number; top?: number },
  bottom: number,
  gap?: number,
): number {
  const c = rect && rect.left < span.right && rect.right > span.left
    ? Math.max(0, bottom - (rect.top - (gap ?? 8)))
    : 0;
  return span.top !== undefined && bottom - c - span.top < MIN_CLEARED_HEIGHT ? 0 : c;
}

export function clearanceBelowAll(
  rects: readonly IndicatorRect[],
  span: { left: number; right: number; bottom?: number },
  top: number,
  gap?: number,
): number {
  return rects.reduce((largest, rect) => Math.max(largest, clearanceBelow(rect, span, top, gap)), 0);
}

export function clearanceAboveAll(
  rects: readonly IndicatorRect[],
  span: { left: number; right: number; top?: number },
  bottom: number,
  gap?: number,
): number {
  return rects.reduce((largest, rect) => Math.max(largest, clearanceAbove(rect, span, bottom, gap)), 0);
}

/** The one producer hook. After every render, on window resize and when an observed element resizes, it publishes the union of
 *  the rendered elements' rects under `edge` (no rendered element: null). It publishes null on unmount only. */
export function useInsetProducer(
  producer: InsetProducer,
  edge: InsetEdge,
  elements: () => readonly (Element | null)[],
): void {
  useLayoutEffect(() => {
    const rendered = (): Element[] => elements().filter((element): element is Element => element !== null);
    const measure = (): void => {
      const rects = rendered().map((element) => element.getBoundingClientRect());
      publishInset(producer, rects.length === 0 ? null : {
        edge,
        rect: {
          top: Math.min(...rects.map((r) => r.top)),
          bottom: Math.max(...rects.map((r) => r.bottom)),
          left: Math.min(...rects.map((r) => r.left)),
          right: Math.max(...rects.map((r) => r.right)),
        },
      });
    };
    measure();
    const observer = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(measure) : null;
    if (observer) for (const element of rendered()) observer.observe(element);
    window.addEventListener('resize', measure);
    return () => {
      observer?.disconnect();
      window.removeEventListener('resize', measure);
    };
  });
  // Unmount only: a re-render's cleanup must not publish null, or every subscriber would be notified twice.
  useLayoutEffect(() => () => publishInset(producer, null), []);
}
