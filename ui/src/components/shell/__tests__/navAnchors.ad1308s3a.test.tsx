/**
 * AD-1308 S3a 6.2: the band's anchors. The real stores and the real band are used; the stores go back to their initial state
 * after each case and the viewport width is restored. `mountAt` sets the width, renders the band and dispatches a resize as a
 * browser does. The chain cases of `navFocusTarget` build their targets by hand OUTSIDE React, so a case can remove one
 * without React later unmounting a node that is gone.
 */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { SHIP_DESTINATIONS } from '../../../navigation/shipDestinations';
import { useSettingsStore } from '../../../store/useSettingsStore';
import { useStore } from '../../../store/useStore';
import { ShipNav } from '../ShipNav';
import { NAV_MORE_ID, navFocusTarget, navItemId } from '../navAnchors';

vi.mock('../../CommercialOverlayBadge', () => ({ default: () => null }));

const initialViewport = window.innerWidth;
const FOLDED = ['hxi-nav-crew', 'hxi-nav-work', 'hxi-nav-knowledge', 'hxi-nav-settings'];
const outsideReact: HTMLElement[] = [];

const setWidth = (width: number): void => {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: width });
};

function mountAt(width: number): HTMLElement {
  setWidth(width);
  render(<ShipNav />);
  act(() => { window.dispatchEvent(new Event('resize')); });
  const nav = screen.getByRole('navigation', { name: 'Ship navigation' });
  expect(window.innerWidth).toBe(width);
  return nav;
}

function mountOutside<T extends HTMLElement>(element: T): T {
  document.body.appendChild(element);
  outsideReact.push(element);
  return element;
}

afterEach(() => {
  cleanup();
  outsideReact.splice(0).forEach((element) => element.remove());
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  setWidth(initialViewport);
});

describe('the band names its anchors (AD-1308 S3a)', () => {
  it('at 900 px and above every band item carries its id, and Conversations keeps hxi-conversations', () => {
    for (const width of [900, 1440]) {
      const nav = mountAt(width);
      const buttons = within(nav).getAllByRole('button');
      expect(buttons.map((button) => button.id))
        .toEqual(['hxi-nav-crew', 'hxi-conversations', 'hxi-nav-work', 'hxi-nav-knowledge', 'hxi-nav-settings']);
      for (const destination of SHIP_DESTINATIONS) {
        expect(document.getElementById(navItemId(destination.id)))
          .toBe(within(nav).getByRole('button', { name: destination.label }));
      }
      const conversations = within(nav).getByRole('button', { name: 'Conversations' });
      expect(conversations).toHaveAttribute('id', 'hxi-conversations');
      expect(conversations).toHaveAttribute('data-testid', 'crew-collab-pill');
      expect(conversations).toHaveAttribute('title', 'Conversations: 1:1 and group conversations with the crew');
      expect(document.getElementById(NAV_MORE_ID)).toBeNull();
      cleanup();
    }
  });

  it('below 900 px Navigate carries hxi-nav-more and the folded items exist only while the list is open', () => {
    for (const width of [899, 390]) {
      const nav = mountAt(width);
      const toggle = within(nav).getByRole('button', { name: 'Navigate' });
      expect(toggle).toHaveAttribute('id', 'hxi-nav-more');
      expect(toggle).toHaveAttribute('aria-expanded', 'false');
      expect(document.getElementById('hxi-conversations')).toBe(within(nav).getByRole('button', { name: 'Conversations' }));
      for (const id of FOLDED) expect(document.getElementById(id)).toBeNull();

      fireEvent.click(toggle);
      const list = screen.getByRole('list');
      expect(toggle).toHaveAttribute('aria-expanded', 'true');
      expect(toggle).toHaveAttribute('id', 'hxi-nav-more');
      for (const id of FOLDED) {
        const item = document.getElementById(id);
        expect(item?.tagName).toBe('BUTTON');
        expect(list.contains(item)).toBe(true);
      }

      fireEvent.click(toggle);
      expect(toggle).toHaveAttribute('aria-expanded', 'false');
      for (const id of FOLDED) expect(document.getElementById(id)).toBeNull();
      cleanup();
    }
  });

  it('navFocusTarget prefers the item, then Navigate, then Conversations, then null', () => {
    // The chain for every destination, over targets built by hand. For Conversations the item is Conversations itself.
    for (const destination of SHIP_DESTINATIONS) {
      const shelf = mountOutside(document.createElement('div'));
      const add = (id: string): HTMLButtonElement => {
        const button = document.createElement('button');
        button.id = id;
        shelf.appendChild(button);
        return button;
      };
      const chain: HTMLElement[] = [add(navItemId(destination.id)), add(NAV_MORE_ID)];
      if (destination.id !== 'conversations') chain.push(add('hxi-conversations'));
      for (const expected of chain) {
        expect(navFocusTarget(destination.id)).toBe(expected);
        expected.remove();
      }
      expect(navFocusTarget(destination.id)).toBeNull();
      shelf.remove();
    }

    // The live band at 390: the folded items are not in the document while the list is closed, so Navigate stands for them.
    const nav = mountAt(390);
    const toggle = within(nav).getByRole('button', { name: 'Navigate' });
    const folded = SHIP_DESTINATIONS.filter((destination) => destination.id !== 'conversations');
    for (const destination of folded) expect(navFocusTarget(destination.id)).toBe(toggle);
    expect(navFocusTarget('conversations')).toBe(within(nav).getByRole('button', { name: 'Conversations' }));
    fireEvent.click(toggle);
    const list = screen.getByRole('list');
    for (const destination of folded) {
      expect(navFocusTarget(destination.id)).toBe(within(list).getByRole('button', { name: destination.label }));
    }

    // The lookup reads the document it is given.
    const other = document.implementation.createHTMLDocument('other');
    other.body.innerHTML = '<button id="hxi-nav-more"></button><button id="hxi-conversations"></button>';
    expect(navFocusTarget('crew', other)).toBe(other.getElementById('hxi-nav-more'));
    expect(navFocusTarget('crew', other)).not.toBe(navFocusTarget('crew'));
  });

  it('navFocusTarget(null) is Conversations', () => {
    for (const width of [1440, 390]) {
      const nav = mountAt(width);
      const conversations = within(nav).getByRole('button', { name: 'Conversations' });
      expect(navFocusTarget(null)).toBe(conversations);
      expect(navFocusTarget(null)).toHaveAttribute('id', 'hxi-conversations');
      // At 390 Navigate is in the document and is still not the answer.
      if (width === 390) expect(navFocusTarget(null)).not.toBe(within(nav).getByRole('button', { name: 'Navigate' }));
      cleanup();
    }
  });
});
