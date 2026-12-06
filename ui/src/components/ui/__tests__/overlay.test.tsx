/**
 * AD-1202 1a: the open/close lifecycle of a non-modal surface.
 *
 * Where focus ends up is the point, so the focus cases read `document.activeElement`
 * (via `toHaveFocus`) rather than the lifecycle's own bookkeeping. The cases about
 * scrolling, Escape and attributes read what they are about instead: the arguments
 * of `focus()`, the close and propagation calls, the `inert` and `aria-hidden`
 * attributes. Escape is a user-event key everywhere except the one case that sends
 * it to a closed surface, which has nothing focused to type into and dispatches it
 * with `fireEvent`. The openers and bystanders live OUTSIDE React so a case can
 * remove or move them without React later trying to unmount a node that is gone.
 * jsdom does not implement `inert`, so what it cannot show (that a real browser has
 * not already moved focus off a subtree that has just become `inert`) is left to the
 * AD-1202 browser spec.
 */
import { Activity, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { describe, it, expect, vi, afterEach } from 'vitest';
import { act, render, screen, cleanup, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { closedSurfaceProps, useOverlayLifecycle } from '../overlay';

const outsideReact: HTMLElement[] = [];

function mountOutside<T extends HTMLElement>(element: T): T {
  document.body.appendChild(element);
  outsideReact.push(element);
  return element;
}

function addButton(label: string): HTMLButtonElement {
  const button = document.createElement('button');
  button.textContent = label;
  return mountOutside(button);
}

afterEach(() => {
  cleanup();
  outsideReact.splice(0).forEach(element => element.remove());
  vi.restoreAllMocks();
});

interface HostProps {
  open: boolean;
  onClose?: () => void;
  closeOnEscape?: boolean;
  /** Take initial focus on the inner button instead of the container. */
  focusInside?: boolean;
  fallbackFocus?: () => HTMLElement | null;
  onInsideKeyDown?: React.KeyboardEventHandler<HTMLButtonElement>;
  /** A changed value replaces the surface's DOM node while the hook stays. */
  version?: number;
}

function Host({ open, onClose = () => {}, closeOnEscape, focusInside = false, fallbackFocus, onInsideKeyDown, version = 0 }: HostProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const insideRef = useRef<HTMLButtonElement>(null);
  const { onKeyDown } = useOverlayLifecycle({
    open,
    onClose,
    containerRef,
    initialFocusRef: focusInside ? insideRef : undefined,
    fallbackFocus,
    closeOnEscape,
  });
  return (
    <div key={version} data-testid="surface" ref={containerRef} tabIndex={-1} onKeyDown={onKeyDown} {...closedSurfaceProps(open)}>
      <button type="button" ref={insideRef} data-testid="inside" onKeyDown={onInsideKeyDown}>inside</button>
    </div>
  );
}

describe('useOverlayLifecycle', () => {
  it('open moves focus to the initial target without scrolling', () => {
    const focus = vi.spyOn(HTMLElement.prototype, 'focus');
    const { rerender } = render(<Host open={false} focusInside />);
    expect(focus).not.toHaveBeenCalled();

    rerender(<Host open focusInside />);

    expect(focus).toHaveBeenCalledTimes(1);
    expect(focus).toHaveBeenCalledWith({ preventScroll: true });
    expect(screen.getByTestId('inside')).toHaveFocus();
  });

  it('close returns focus to the opener', () => {
    // The surface stays mounted through the close, as the Bridge does. Restoring focus in an effect
    // CLEANUP fails exactly here: React DOM re-focuses the pre-commit element after the mutation phase.
    const opener = addButton('opener');
    opener.focus();
    const { rerender } = render(<Host open={false} />);

    rerender(<Host open />);
    expect(screen.getByTestId('surface')).toHaveFocus();

    rerender(<Host open={false} />);
    expect(opener).toHaveFocus();
  });

  it('close with the opener removed falls back', () => {
    const opener = addButton('opener');
    const fallback = addButton('fallback');
    const fallbackFocus = vi.fn(() => fallback);
    opener.focus();
    const { rerender } = render(<Host open={false} fallbackFocus={fallbackFocus} />);
    rerender(<Host open fallbackFocus={fallbackFocus} />);

    opener.remove();
    rerender(<Host open={false} fallbackFocus={fallbackFocus} />);

    expect(fallbackFocus).toHaveBeenCalledTimes(1);
    expect(fallback).toHaveFocus();
  });

  it('close falls back when the opener sits inside an inert subtree', () => {
    const shelf = mountOutside(document.createElement('div'));
    const opener = document.createElement('button');
    shelf.appendChild(opener);
    const fallback = addButton('fallback');
    const fallbackFocus = () => fallback;
    opener.focus();
    const { rerender } = render(<Host open={false} fallbackFocus={fallbackFocus} />);
    rerender(<Host open fallbackFocus={fallbackFocus} />);

    shelf.setAttribute('inert', '');
    rerender(<Host open={false} fallbackFocus={fallbackFocus} />);

    expect(fallback).toHaveFocus();
    expect(opener).not.toHaveFocus();
  });

  it('close with no opener and no fallback does nothing and does not throw', () => {
    // Premise: nothing is focused, so there is no opener to capture.
    expect(document.activeElement).toBe(document.body);
    const { rerender } = render(<Host open />);
    expect(screen.getByTestId('surface')).toHaveFocus();
    const focus = vi.spyOn(HTMLElement.prototype, 'focus');

    expect(() => rerender(<Host open={false} />)).not.toThrow();

    expect(focus).not.toHaveBeenCalled();
  });

  it('close does not steal focus that moved outside the surface', () => {
    const opener = addButton('opener');
    const elsewhere = addButton('elsewhere');
    opener.focus();
    const { rerender } = render(<Host open={false} />);
    rerender(<Host open />);

    elsewhere.focus();
    rerender(<Host open={false} />);

    expect(elsewhere).toHaveFocus();
    expect(opener).not.toHaveFocus();
  });

  it('a re-render while open does not pull focus back in or re-capture the opener', () => {
    const opener = addButton('opener');
    const elsewhere = addButton('elsewhere');
    opener.focus();
    const { rerender } = render(<Host open={false} />);
    rerender(<Host open />);
    elsewhere.focus();

    rerender(<Host open onClose={() => {}} />);

    expect(elsewhere).toHaveFocus();
  });

  it('Escape closes only while open, and stops propagation', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    const outer = vi.fn();
    const { rerender } = render(<div onKeyDown={outer}><Host open onClose={onClose} /></div>);
    // Premise: the key is dispatched from inside the surface.
    expect(screen.getByTestId('surface')).toHaveFocus();

    await user.keyboard('{Escape}');
    expect(onClose).toHaveBeenCalledTimes(1);
    expect(outer).not.toHaveBeenCalled();

    rerender(<div onKeyDown={outer}><Host open={false} onClose={onClose} /></div>);
    fireEvent.keyDown(screen.getByTestId('surface'), { key: 'Escape' });
    expect(onClose).toHaveBeenCalledTimes(1);
    expect(outer).toHaveBeenCalledTimes(1);
  });

  it('Escape already handled by a child (defaultPrevented) is ignored', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<Host open focusInside onClose={onClose} onInsideKeyDown={event => event.preventDefault()} />);
    // Premise: the key is dispatched from the child that handles it.
    expect(screen.getByTestId('inside')).toHaveFocus();

    await user.keyboard('{Escape}');

    expect(onClose).not.toHaveBeenCalled();
  });

  it('closeOnEscape false ignores Escape', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    const outer = vi.fn();
    render(<div onKeyDown={outer}><Host open closeOnEscape={false} onClose={onClose} /></div>);
    expect(screen.getByTestId('surface')).toHaveFocus();

    await user.keyboard('{Escape}');

    expect(onClose).not.toHaveBeenCalled();
    expect(outer).toHaveBeenCalledTimes(1);
  });

  it('first mount closed does nothing', () => {
    const opener = addButton('opener');
    opener.focus();
    const focus = vi.spyOn(HTMLElement.prototype, 'focus');
    const fallbackFocus = vi.fn(() => null);

    const { unmount } = render(<Host open={false} fallbackFocus={fallbackFocus} />);
    unmount();

    expect(focus).not.toHaveBeenCalled();
    expect(fallbackFocus).not.toHaveBeenCalled();
    expect(opener).toHaveFocus();
  });

  it('first mount open captures the opener and focuses in', () => {
    const opener = addButton('opener');
    opener.focus();

    const { rerender } = render(<Host open />);
    expect(screen.getByTestId('surface')).toHaveFocus();

    rerender(<Host open={false} />);
    expect(opener).toHaveFocus();
  });

  it('unmount while open returns focus', () => {
    const opener = addButton('opener');
    opener.focus();
    const { unmount } = render(<Host open />);
    expect(screen.getByTestId('surface')).toHaveFocus();

    unmount();

    expect(opener).toHaveFocus();
  });

  it("StrictMode's effect replay keeps the opener", () => {
    const opener = addButton('opener');
    opener.focus();

    const { rerender } = render(<Host open />, { reactStrictMode: true });
    expect(screen.getByTestId('surface')).toHaveFocus();

    rerender(<Host open={false} />);
    expect(opener).toHaveFocus();
  });

  it("StrictMode's effect replay does not capture the fallback as the opener", () => {
    // Premise: nothing is focused, so there is no opener. The replay's cleanup focuses the fallback.
    expect(document.activeElement).toBe(document.body);
    const mountTime = addButton('fallback at mount');
    const closeTime = addButton('fallback at close');
    let current = mountTime;
    const fallbackFocus = () => current;

    const { rerender } = render(<Host open fallbackFocus={fallbackFocus} />, { reactStrictMode: true });
    expect(screen.getByTestId('surface')).toHaveFocus();

    current = closeTime;
    rerender(<Host open={false} fallbackFocus={fallbackFocus} />);
    expect(closeTime).toHaveFocus();
  });

  it('a surface replaced during one open session still counts as the surface when it closes', () => {
    const opener = addButton('opener');
    opener.focus();
    const { rerender } = render(<Host open={false} />);
    rerender(<Host open />);
    const original = screen.getByTestId('surface');
    expect(original).toHaveFocus();

    rerender(<Host open version={1} />);
    // Premise: the node really was replaced, and focus is inside the new one.
    const replacement = screen.getByTestId('surface');
    expect(replacement).not.toBe(original);
    replacement.focus();
    expect(replacement).toHaveFocus();

    rerender(<Host open={false} version={1} />);
    expect(opener).toHaveFocus();
  });

  it('a session that ended while its surface was hidden is not restored again when it closes during the hide', async () => {
    // React's Activity runs the effect cleanups when it hides a surface and the effects again when it reveals
    // it. Hiding ends the session (the unmount cleanup restores once). If the surface closes while hidden, the
    // reveal runs the close with that ended session still in hand; it must clear it without restoring again.
    expect(document.activeElement).toBe(document.body);
    const fallback = addButton('fallback');
    const fallbackFocus = vi.fn(() => fallback);
    const view = (mode: 'visible' | 'hidden', open: boolean) => (
      <Activity mode={mode}><Host open={open} fallbackFocus={fallbackFocus} /></Activity>
    );
    const { rerender } = render(view('visible', true));
    expect(screen.getByTestId('surface')).toHaveFocus();

    await act(async () => { rerender(view('hidden', true)); });
    // Premise: hiding ended the session and restored once, to the fallback (there was no opener).
    expect(fallbackFocus).toHaveBeenCalledTimes(1);
    // The user clicks the page background: nothing is focused, which counts as holding focus for a restore.
    // Blur whichever element has it (React can put its pre-commit element back after a cleanup).
    (document.activeElement as HTMLElement).blur();
    expect(document.activeElement).toBe(document.body);
    fallbackFocus.mockClear();

    await act(async () => { rerender(view('hidden', false)); });
    await act(async () => { rerender(view('visible', false)); });

    expect(fallbackFocus).not.toHaveBeenCalled();
    expect(document.activeElement).toBe(document.body);
  });

  it('Escape closes through the owner and returns focus to the control that opened it', async () => {
    const user = userEvent.setup();
    function Owner() {
      const [open, setOpen] = useState(false);
      return (
        <>
          <button type="button" data-testid="launcher" onClick={() => setOpen(value => !value)}>Toggle</button>
          <Host open={open} onClose={() => setOpen(false)} />
        </>
      );
    }
    render(<Owner />);
    const launcher = screen.getByTestId('launcher');

    await user.click(launcher);
    expect(screen.getByTestId('surface')).toHaveFocus();
    expect(screen.getByTestId('surface')).not.toHaveAttribute('inert');

    await user.keyboard('{Escape}');
    expect(launcher).toHaveFocus();
    expect(screen.getByTestId('surface')).toHaveAttribute('inert', '');
  });
});

describe('closedSurfaceProps', () => {
  it('closedSurfaceProps(false) gives inert and aria-hidden true; closedSurfaceProps(true) gives neither attribute', () => {
    expect(closedSurfaceProps(false)).toStrictEqual({ inert: true, 'aria-hidden': true });
    expect(closedSurfaceProps(true)).toStrictEqual({ inert: false, 'aria-hidden': undefined });

    const { rerender } = render(<div data-testid="s" {...closedSurfaceProps(false)} />);
    expect(screen.getByTestId('s')).toHaveAttribute('inert', '');
    expect(screen.getByTestId('s')).toHaveAttribute('aria-hidden', 'true');

    rerender(<div data-testid="s" {...closedSurfaceProps(true)} />);
    expect(screen.getByTestId('s')).not.toHaveAttribute('inert');
    // Omitted, never the string "false".
    expect(screen.getByTestId('s')).not.toHaveAttribute('aria-hidden');
  });
});

/** A surface wired as the places are: the hook's `onKeyDown` and `onFocus` on its root. */
function Surface({ name, open, onClose = () => {}, fallbackFocus, children }: {
  name: string;
  open: boolean;
  onClose?: () => void;
  fallbackFocus?: () => HTMLElement | null;
  children?: React.ReactNode;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const { onKeyDown, onFocus } = useOverlayLifecycle({ open, onClose, containerRef, fallbackFocus });
  return (
    <div data-testid={name} ref={containerRef} tabIndex={-1} onKeyDown={onKeyDown} onFocus={onFocus} {...closedSurfaceProps(open)}>
      {children}
    </div>
  );
}

/** A is open; choosing the list item closes A and opens B, and the item goes in that same commit. The item is rendered by React so that one commit removes it while it holds focus. */
function Handover({ fallbackFocus }: { fallbackFocus: () => HTMLElement | null }) {
  const [stage, setStage] = useState<'a' | 'b' | 'none'>('a');
  return (
    <>
      <Surface name="a" open={stage === 'a'} />
      <Surface name="b" open={stage === 'b'} onClose={() => setStage('none')} fallbackFocus={fallbackFocus} />
      {stage === 'a' && <button type="button" data-testid="list-item" onClick={() => setStage('b')}>item</button>}
    </>
  );
}

describe('useOverlayLifecycle: a closing surface returns focus only if it was the last to hold it', () => {
  it('a surface that did not hold focus when it closed restores nothing, so the surface that opens in that commit captures no opener', async () => {
    const user = userEvent.setup();
    const opener = addButton('opener of A');
    const fallback = addButton('fallback of B');
    opener.focus();
    const openerFocus = vi.spyOn(opener, 'focus');
    render(<Handover fallbackFocus={() => fallback} />);
    expect(screen.getByTestId('a')).toHaveFocus();

    // The click focuses the item (A is no longer the last to hold focus); its commit closes A, opens B and removes the item.
    await user.click(screen.getByTestId('list-item'));
    expect(screen.queryByTestId('list-item')).toBeNull();
    expect(screen.getByTestId('a')).toHaveAttribute('inert', '');
    expect(screen.getByTestId('b')).toHaveFocus();
    expect(openerFocus).not.toHaveBeenCalled();

    await user.keyboard('{Escape}');
    expect(screen.getByTestId('b')).toHaveAttribute('inert', '');
    expect(fallback).toHaveFocus();
    expect(opener).not.toHaveFocus();
  });

  it('focus inside a portal of the surface counts as inside, so a close from body returns focus to the opener', () => {
    const opener = addButton('opener');
    opener.focus();
    const view = (open: boolean) => (
      <Surface name="surface" open={open}>
        {createPortal(<button type="button" data-testid="in-portal">in portal</button>, document.body)}
      </Surface>
    );
    const { rerender } = render(view(false));
    rerender(view(true));
    expect(screen.getByTestId('surface')).toHaveFocus();

    // Premise: the control is in the surface's React tree but not in its DOM subtree, so only the hook's `onFocus` can see it.
    const inPortal = screen.getByTestId('in-portal');
    expect(screen.getByTestId('surface').contains(inPortal)).toBe(false);
    inPortal.focus();
    expect(inPortal).toHaveFocus();
    inPortal.blur();
    expect(document.activeElement).toBe(document.body);

    rerender(view(false));
    expect(opener).toHaveFocus();
  });

  it('the focusin listener that tracks where focus is exists only while the surface is open', () => {
    const add = vi.spyOn(document, 'addEventListener');
    const remove = vi.spyOn(document, 'removeEventListener');
    // The capture-phase `focusin` listeners on `document` that are registered and not yet removed.
    const captures = (spy: { mock: { calls: unknown[][] } }) => spy.mock.calls
      .filter(([type, , capture]) => type === 'focusin' && capture === true).length;
    const registered = () => captures(add) - captures(remove);
    const { rerender, unmount } = render(<Host open={false} />);
    const base = registered();

    rerender(<Host open />);
    // Premise: exactly one listener was registered.
    expect(registered()).toBe(base + 1);

    rerender(<Host open={false} />);
    expect(registered()).toBe(base);

    rerender(<Host open />);
    expect(registered()).toBe(base + 1);

    unmount();
    expect(registered()).toBe(base);
  });
});
