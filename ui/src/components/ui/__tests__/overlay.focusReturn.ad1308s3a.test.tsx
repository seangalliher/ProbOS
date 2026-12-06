/**
 * AD-1308 S3a 6.1: `useFocusReturnOnClose`, the focus return of an inner layer whose host stays mounted (F64).
 *
 * Where focus ends up is the point, so the cases read `document.activeElement` (via `toHaveFocus`). The fallback targets and
 * bystanders live OUTSIDE React so a case can keep them connected through an unmount. Case 1 renders the layer two ways: under
 * the component that calls the hook (the shape of every real site), and under a later sibling, where the layer's focused
 * control is removed after React has visited the hook's component in the mutation phase. Only the second shape tells an
 * effect body (after every removal of the commit) from an effect cleanup (before a later sibling's removal). jsdom does not
 * implement `inert`: the inert case sets the attribute and reads that the hook never calls `focus()` on a target inside it.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';

import { useFocusReturnOnClose } from '../overlay';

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
  outsideReact.splice(0).forEach((element) => element.remove());
  vi.restoreAllMocks();
});

type Fallback = () => HTMLElement | null;
interface LayerHostProps { open: boolean; fallback: Fallback }

/** The layer: a field that holds focus while the layer is open. */
function Layer({ open }: { open: boolean }): React.JSX.Element | null {
  return open ? <input data-testid="field" aria-label="field" /> : null;
}

/** The hook's component with the layer as its own child, and a control the host keeps. */
function Inside({ open, fallback }: LayerHostProps): React.JSX.Element {
  useFocusReturnOnClose(open, fallback);
  return (
    <>
      <button type="button" data-testid="stays">stays</button>
      <Layer open={open} />
    </>
  );
}

function Hook({ open, fallback }: LayerHostProps): null {
  useFocusReturnOnClose(open, fallback);
  return null;
}

/** The hook's component comes first and a later sibling renders the layer, so the layer's field is removed after the hook's component is visited. */
function Later({ open, fallback }: LayerHostProps): React.JSX.Element {
  return (
    <>
      <Hook open={open} fallback={fallback} />
      <Layer open={open} />
    </>
  );
}

describe('useFocusReturnOnClose (AD-1308 S3a)', () => {
  it('closing a layer with focus on body focuses the fallback', () => {
    for (const Arrangement of [Inside, Later]) {
      expect(document.activeElement).toBe(document.body);
      const first = addButton('first');
      const second = addButton('second');
      let target: HTMLElement | null = first;
      const firstRenderFallback: Fallback = () => first;
      const liveFallback: Fallback = vi.fn(() => target);

      // The fallback of a later render is the one a close uses, and it is read at the close: the opener is replaced meanwhile.
      const { rerender, unmount } = render(<Arrangement open fallback={firstRenderFallback} />);
      rerender(<Arrangement open fallback={liveFallback} />);
      screen.getByTestId('field').focus();
      target = second;
      first.remove();
      // Premise: focus is inside the layer, and neither candidate holds any of it before the close.
      expect(screen.getByTestId('field')).toHaveFocus();
      expect(second).not.toHaveFocus();
      expect(liveFallback).not.toHaveBeenCalled();

      rerender(<Arrangement open={false} fallback={liveFallback} />);

      expect(screen.queryByTestId('field')).toBeNull();
      expect(second).toHaveFocus();
      expect(liveFallback).toHaveBeenCalledTimes(1);
      unmount();
      outsideReact.splice(0).forEach((element) => element.remove());
    }
  });

  it('focus that is not on body is left where it is', () => {
    const opener = addButton('opener');
    const elsewhere = addButton('elsewhere');
    const fallback: Fallback = () => opener;
    const { rerender } = render(<Inside open fallback={fallback} />);

    // Focus is on a control outside the host when the layer closes.
    elsewhere.focus();
    expect(elsewhere).toHaveFocus();
    rerender(<Inside open={false} fallback={fallback} />);
    expect(screen.queryByTestId('field')).toBeNull();
    expect(elsewhere).toHaveFocus();
    expect(opener).not.toHaveFocus();

    // Focus is on a control the host keeps.
    rerender(<Inside open fallback={fallback} />);
    screen.getByTestId('stays').focus();
    expect(screen.getByTestId('stays')).toHaveFocus();
    rerender(<Inside open={false} fallback={fallback} />);
    expect(screen.getByTestId('stays')).toHaveFocus();
    expect(opener).not.toHaveFocus();
  });

  it('unmounting while open moves nothing', () => {
    const opener = addButton('opener');
    const fallback: Fallback = () => opener;

    // Nothing holds focus when the host unmounts: a cleanup that returned focus would take it here.
    const bare = render(<Inside open fallback={fallback} />);
    expect(document.activeElement).toBe(document.body);
    bare.unmount();
    expect(document.activeElement).toBe(document.body);
    expect(opener).not.toHaveFocus();

    // The layer's field holds focus when the host unmounts: the owner of the host decides where it goes, not this hook.
    const held = render(<Inside open fallback={fallback} />);
    screen.getByTestId('field').focus();
    expect(screen.getByTestId('field')).toHaveFocus();
    held.unmount();
    expect(document.activeElement).toBe(document.body);
    expect(opener).not.toHaveFocus();
  });

  it('opening moves nothing, and a disconnected or inert fallback is not focused', () => {
    const opener = addButton('opener');
    const fallback: Fallback = () => opener;

    // Opening: focus stays where it was, on body here, and the fallback is not focused.
    const opening = render(<Inside open={false} fallback={fallback} />);
    expect(document.activeElement).toBe(document.body);
    opening.rerender(<Inside open fallback={fallback} />);
    expect(document.activeElement).toBe(document.body);
    expect(opener).not.toHaveFocus();
    opening.unmount();

    // Closing onto a fallback that is no longer in the document, or sits inside an inert subtree: nothing is focused.
    const detached = document.createElement('button');
    const shelf = mountOutside(document.createElement('div'));
    const inertTarget = document.createElement('button');
    shelf.appendChild(inertTarget);
    shelf.setAttribute('inert', '');
    expect(detached.isConnected).toBe(false);
    expect(inertTarget.isConnected).toBe(true);
    expect(inertTarget.closest('[inert]')).toBe(shelf);
    for (const target of [detached, inertTarget]) {
      const focus = vi.spyOn(target, 'focus');
      const closing = render(<Inside open fallback={() => target} />);
      screen.getByTestId('field').focus();
      expect(screen.getByTestId('field')).toHaveFocus();
      closing.rerender(<Inside open={false} fallback={() => target} />);
      expect(screen.queryByTestId('field')).toBeNull();
      expect(focus).not.toHaveBeenCalled();
      expect(document.activeElement).toBe(document.body);
      closing.unmount();
    }
  });
});
