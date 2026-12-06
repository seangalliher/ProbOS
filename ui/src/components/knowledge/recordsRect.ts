/**
 * AD-1308 S3c (S3c-D13, F74): where Ship's Records sits in a window. At 1440x1000 it is the rect it always had (90, 90, 800, 640);
 * in a narrower or shorter window it keeps a margin of at least 8 px to the right and bottom edges when w >= 16 and h >= 98; below
 * that it shrinks to nothing. Its top never moves, so it never meets the navigation band.
 */

// A dimension that is negative or not a finite number counts as 0.
const finiteOrZero = (value: number): number => (Number.isFinite(value) ? Math.max(0, value) : 0);

export function recordsRect(viewport: { w: number; h: number }): { left: number; top: number; width: number; height: number } {
  const w = finiteOrZero(viewport.w);
  const h = finiteOrZero(viewport.h);
  const width = Math.min(800, Math.max(0, w - 16));
  return {
    left: Math.max(8, Math.min(90, w - width - 8)),
    top: 90,
    width,
    height: Math.min(640, Math.max(0, h - 98)),
  };
}
