import { useCallback, useLayoutEffect, useRef } from 'react';

export interface OverlayLifecycleOptions {
  open: boolean;
  onClose: () => void;
  containerRef: React.RefObject<HTMLElement | null>;
  /** Where focus goes when the surface opens. Default: the container. */
  initialFocusRef?: React.RefObject<HTMLElement | null>;
  /** Where focus goes on close when the opener is gone. Read live DOM state: it runs at close time. */
  fallbackFocus?: () => HTMLElement | null;
  /** Default true. */
  closeOnEscape?: boolean;
}

export interface OverlayLifecycle {
  /** Attach to the container. */
  onKeyDown: (event: React.KeyboardEvent<HTMLElement>) => void;
  /** Attach to the container beside `onKeyDown`: it hears focus inside a portal of the surface, which a `document` listener cannot place inside it. */
  onFocus: (event: React.FocusEvent<HTMLElement>) => void;
}

/** What one open session captured: where focus came from, and the surface it moved into. */
interface OverlaySession {
  opener: HTMLElement | null;
  container: HTMLElement | null;
  /** The unmount cleanup has run. If StrictMode replays the effects on a surface that stays, the open effect resumes this session instead of capturing a new opener. */
  ended: boolean;
  /** The surface was the last to hold focus: set when it takes focus on open, then by every focus move while it is open. */
  focusInside: boolean;
}

/** Focus returns only if it is still inside the surface (or on `body`, if this surface was the last to hold focus): a user who has already moved into another surface keeps it. */
function restoreFocus(session: OverlaySession, fallbackFocus: (() => HTMLElement | null) | undefined): void {
  const { opener, container, focusInside } = session;
  const current = document.activeElement;
  const holdsFocus = (container?.contains(current) ?? false)
    || ((current === null || current === document.body) && focusInside);
  if (!holdsFocus) return;
  const target = opener !== null && opener.isConnected && opener.closest('[inert]') === null
    ? opener
    : (fallbackFocus?.() ?? null);
  target?.focus();
}

/* AD-1202 1a: the one open/close lifecycle for a non-modal surface that stays
 * mounted (the Bridge) or mounts on open. No focus trap: the page behind stays
 * reachable.
 *
 * Opening and closing both run in a layout-effect BODY, never in a cleanup.
 * When a component updates, React runs its layout-effect cleanups in the
 * mutation phase and then re-focuses the element that was focused before the
 * commit if it is still in the document (react-dom 19.2.4, flushMutationEffects),
 * so focus moved from a cleanup is taken straight back on a surface that stays
 * mounted: the close tests fail if the restore moves into one. An effect body
 * runs after that restoration. jsdom has no `inert`, so whether a browser has
 * already blurred a subtree that just became `inert` by then is not shown
 * here; the AD-1202 browser spec is where it is proven.
 *
 * Unmounting while open is the one case that restores from a cleanup: the
 * focused element is removed in that commit, and React puts back only an
 * element that is still in the document. That cleanup also runs when
 * StrictMode replays effects on a surface that stays: it keeps the session,
 * marked ended, and the replayed open effect resumes it, so the replay does
 * not capture the element the cleanup just focused as an opener. */
export function useOverlayLifecycle({
  open, onClose, containerRef, initialFocusRef, fallbackFocus, closeOnEscape = true,
}: OverlayLifecycleOptions): OverlayLifecycle {
  const session = useRef<OverlaySession | null>(null);
  const latestFallback = useRef(fallbackFocus);

  // Every commit: a close reads the current fallback, and an open session follows its surface if React replaces the node.
  useLayoutEffect(() => {
    latestFallback.current = fallbackFocus;
    const node = containerRef.current;
    if (node !== null && session.current !== null) session.current.container = node;
  });

  const endSession = useCallback((unmounting: boolean): void => {
    const ending = session.current;
    if (ending === null) return;
    if (!ending.ended) restoreFocus(ending, latestFallback.current);
    if (unmounting) ending.ended = true;
    else session.current = null;
  }, []);

  // Keyed on `open` alone: re-running on any other change would capture a new opener mid-session.
  useLayoutEffect(() => {
    if (!open) {
      endSession(false);
      return;
    }
    const container = containerRef.current;
    const resumed = session.current;
    let opened: OverlaySession;
    if (resumed !== null && resumed.ended && resumed.container === container) {
      resumed.ended = false;
      opened = resumed;
    } else {
      const active = document.activeElement;
      const opener = active instanceof HTMLElement && active !== document.body && !container?.contains(active)
        ? active
        : null;
      opened = { opener, container, ended: false, focusInside: false };
      session.current = opened;
    }
    // The panel is `position: fixed` and mid-slide: scrolling to it would jump the page.
    (initialFocusRef ?? containerRef).current?.focus({ preventScroll: true });
    opened.focusInside = container?.contains(document.activeElement) ?? false;
  }, [open]);

  // While open, a focus move outside the surface ends its claim on focus. `onFocus` runs after this listener (React handles
  // `focusin` at its root, in the bubble phase), so focus inside a portal of the surface ends with the claim kept.
  useLayoutEffect(() => {
    if (!open) return;
    const onFocusIn = (event: FocusEvent): void => {
      const live = session.current;
      if (live === null || live.ended) return;
      live.focusInside = event.target instanceof Node && (live.container?.contains(event.target) ?? false);
    };
    document.addEventListener('focusin', onFocusIn, true);
    return () => document.removeEventListener('focusin', onFocusIn, true);
  }, [open]);

  // Unmount while open: the same rule as closing.
  useLayoutEffect(() => () => endSession(true), [endSession]);

  const onKeyDown = useCallback((event: React.KeyboardEvent<HTMLElement>): void => {
    if (!open || !closeOnEscape || event.key !== 'Escape' || event.defaultPrevented) return;
    event.preventDefault();
    event.stopPropagation();
    onClose();
  }, [open, closeOnEscape, onClose]);

  const onFocus = useCallback((): void => {
    const live = session.current;
    if (live !== null && !live.ended) live.focusInside = true;
  }, []);

  return { onKeyDown, onFocus };
}

/** AD-1308 S3a (F64): focus return for an inner layer whose host stays mounted. When `open` goes from true to false and
 *  focus is on `body` (the focused control unmounted with the layer), focus `fallback()`, read at that moment, if it is
 *  connected and not inside `[inert]`. It never moves focus on open, on unmount, or when focus is elsewhere. */
export function useFocusReturnOnClose(open: boolean, fallback: () => HTMLElement | null): void {
  const wasOpen = useRef(open);
  const latestFallback = useRef(fallback);

  useLayoutEffect(() => {
    latestFallback.current = fallback;
  });

  // An effect body, never a cleanup: the body runs after every removal in the commit, so a layer's focused control is gone
  // and focus already reads as fallen to `body`; a cleanup runs in the mutation phase, before a later sibling's layer goes.
  useLayoutEffect(() => {
    const closed = wasOpen.current && !open;
    wasOpen.current = open;
    if (!closed) return;
    const active = document.activeElement;
    if (active !== null && active !== document.body) return;
    const target = latestFallback.current();
    if (target !== null && target.isConnected && target.closest('[inert]') === null) target.focus();
  }, [open]);
}

/* Spread on a surface root. A closed surface is `inert` (out of the Tab order
 * and the pointer) and `aria-hidden`. React 19 renders boolean `inert` as
 * `inert=""` and omits it when false; `''` and `'true'` are React 18 idioms
 * (`''` is falsy in React 19), so they are never passed. `aria-hidden` is
 * omitted when open rather than set to "false". */
export function closedSurfaceProps(open: boolean): { inert: boolean; 'aria-hidden': true | undefined } {
  return { inert: !open, 'aria-hidden': open ? undefined : true };
}
