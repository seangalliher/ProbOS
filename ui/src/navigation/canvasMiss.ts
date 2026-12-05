/* ProbOS HXI — the empty-canvas click (AD-1308 slice 2c)
 *
 * PURE and dependency-injected, like host.ts: fiber (@react-three/fiber 9.5.0)
 * reports a click that hits no handler-bearing object through
 * Canvas.onPointerMissed. This decides whether that miss closes the crew room,
 * and closes it with the room's own Close action (closeAgentProfile), as ✕ and
 * Escape do.
 */
import { roomMeetingActive } from './host';

type StoreHook = typeof import('../store/useStore').useStore;

export type CanvasMissOutcome = 'closed' | 'not_primary_click' | 'no_room' | 'meeting' | 'not_a_click';

/** fiber's own click threshold (2 px, measured between pointerdown and the click), applied here to the whole path, not the net distance. */
export const CANVAS_CLICK_SLOP_PX = 2;

export interface PointerSample { pointerId?: number; clientX: number; clientY: number; button?: number; isPrimary?: boolean }

export interface CanvasGesture {
  /**
   * With no pointer down, starts a gesture; for a DIFFERENT pointer id while another is down, makes it multi-pointer.
   * For an id that is already down it replaces that gesture and starts afresh: a press whose release never arrives
   * (the window lost focus mid-press, or the pointer left the page) leaves a stale `down`, and it must not make
   * the next real click read as multi-touch.
   */
  down(e: PointerSample): void;
  move(e: PointerSample): void;
  up(e: PointerSample): void;
  /** The document delivers every pointer's cancel, so one that never went down on the canvas must not undo a click. */
  cancel(e: PointerSample): void;
  /** True only after a gesture of one pointer, started with button 0, that never left CANVAS_CLICK_SLOP_PX of its start and was not cancelled. */
  wasClick(): boolean;
}

/** Order: a primary click, then an open room, then no live call, then a pointer that stayed put. */
export function closeRoomOnCanvasMiss(
  event: Pick<MouseEvent, 'type' | 'button'>,
  deps: { store: StoreHook; gesture: CanvasGesture },
): CanvasMissOutcome {
  if (event.type !== 'click' || event.button !== 0) return 'not_primary_click';
  const state = deps.store.getState();
  if (state.activeProfileAgent === null) return 'no_room';
  if (roomMeetingActive(state)) return 'meeting';
  if (!deps.gesture.wasClick()) return 'not_a_click';
  state.closeAgentProfile();
  return 'closed';
}

/** A missing pointerId counts as one id, so a MouseEvent-typed sample works. */
const idOf = (e: PointerSample): number => e.pointerId ?? -1;

export function createCanvasGesture(): CanvasGesture {
  const down = new Set<number>();
  let started = false;
  let originX = 0;
  let originY = 0;
  let maxDistance = 0;
  let multi = false;
  let cancelled = false;
  let primary = false;

  return {
    down(e) {
      const id = idOf(e);
      if (down.size > 0 && !down.has(id)) {
        down.add(id);
        multi = true;
        return;
      }
      down.clear();
      down.add(id);
      started = true;
      originX = e.clientX;
      originY = e.clientY;
      maxDistance = 0;
      multi = false;
      cancelled = false;
      primary = (e.button ?? 0) === 0 && e.isPrimary !== false;
    },
    move(e) {
      if (!down.has(idOf(e))) return;
      maxDistance = Math.max(maxDistance, Math.hypot(e.clientX - originX, e.clientY - originY));
    },
    up(e) {
      down.delete(idOf(e));
    },
    cancel(e) {
      if (!down.delete(idOf(e))) return;
      cancelled = true;
    },
    wasClick: () => started && primary && !multi && !cancelled && maxDistance <= CANVAS_CLICK_SLOP_PX,
  };
}
