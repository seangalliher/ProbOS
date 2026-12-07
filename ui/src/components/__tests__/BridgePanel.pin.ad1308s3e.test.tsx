/* AD-1308 slice 3e, 6.4: the Pin Bridge control in the Bridge's header (S3e-D10). BridgePanel is rendered open, as
 * BridgePanel.clearance.ad1308s2b.test.tsx does, against the real store and the real jsdom `localStorage`. Every case puts back the
 * fetch stub, the store and the key the pin is saved under (the store reads it when it is created). jsdom shows the control's state
 * and what a click writes; a real pointer, the focus ring and the saved pin across a reload are the browser spec's P1. */
import { cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { BridgePanel } from '../BridgePanel';
import { color } from '../ui/tokens';
import { useStore } from '../../store/useStore';

const PIN_KEY = 'probos.bridge.pinned.v1';

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('no backend')));
  useStore.setState({ pendingApprovals: [], bridgeOpen: true });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  localStorage.removeItem(PIN_KEY);
  useStore.getState().cancelPendingApprovals();
  useStore.setState(useStore.getInitialState(), true);
});

const pinButton = (): HTMLElement => screen.getByRole('button', { name: 'Pin Bridge' });
const closeButton = (): HTMLElement => screen.getByRole('button', { name: 'Close Bridge' });

describe('AD-1308 S3e: the Pin Bridge control (BridgePanel)', () => {
  it('the header has a Pin Bridge button, unpressed by default, before Close Bridge', () => {
    render(<BridgePanel open={true} onClose={() => {}} />);
    const header = screen.getByTestId('bridge-header');
    expect(screen.getAllByRole('button', { name: 'Pin Bridge' })).toHaveLength(1);
    expect(within(header).getByRole('button', { name: 'Pin Bridge' })).toBe(pinButton());
    expect(within(header).getByRole('button', { name: 'Close Bridge' })).toBe(closeButton());
    expect(useStore.getState().bridgePinned).toBe(false);
    expect(pinButton()).toHaveAttribute('aria-pressed', 'false');
    expect(pinButton().compareDocumentPosition(closeButton()) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('clicking it sets bridgePinned and aria-pressed true; clicking again clears both', async () => {
    const user = userEvent.setup();
    render(<BridgePanel open={true} onClose={() => {}} />);
    expect(useStore.getState().bridgePinned).toBe(false);
    expect(pinButton()).toHaveAttribute('aria-pressed', 'false');
    expect(pinButton()).toHaveStyle({ color: '#888' });

    await user.click(pinButton());
    expect(useStore.getState().bridgePinned).toBe(true);
    expect(pinButton()).toHaveAttribute('aria-pressed', 'true');
    expect(pinButton()).toHaveStyle({ color: color.amber });

    await user.click(pinButton());
    expect(useStore.getState().bridgePinned).toBe(false);
    expect(pinButton()).toHaveAttribute('aria-pressed', 'false');
    expect(pinButton()).toHaveStyle({ color: '#888' });
  });

  it('clicking it writes probos.bridge.pinned.v1', async () => {
    const user = userEvent.setup();
    render(<BridgePanel open={true} onClose={() => {}} />);
    expect(localStorage.getItem(PIN_KEY)).toBeNull();

    await user.click(pinButton());
    expect(useStore.getState().bridgePinned).toBe(true);
    expect(localStorage.getItem(PIN_KEY)).toBe('true');

    await user.click(pinButton());
    expect(useStore.getState().bridgePinned).toBe(false);
    expect(localStorage.getItem(PIN_KEY)).toBe('false');
  });

  it('it is a Button primitive of type button', () => {
    render(<BridgePanel open={true} onClose={() => {}} />);
    const pin = pinButton();
    expect(pin.tagName).toBe('BUTTON');
    expect(pin).toHaveAttribute('type', 'button');
    expect(pin).toHaveAttribute('data-hxi-focus');
    expect(pin.style.minWidth).toBe('24px');
    expect(pin.style.minHeight).toBe('24px');
    // The glyph-only control names itself and keeps its tooltip.
    expect(pin).toHaveAttribute('title', 'Keep the Bridge open when the main view changes');
  });

  it('pinning does not move focus and does not close the panel', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<BridgePanel open={true} onClose={onClose} />);
    // Premise: opening focused the heading, and the control is then focused on purpose, so each click below must leave focus on it.
    expect(screen.getByRole('heading', { name: 'Bridge' })).toHaveFocus();
    pinButton().focus();
    expect(pinButton()).toHaveFocus();

    for (const pinned of [true, false]) {
      await user.click(pinButton());
      expect(useStore.getState().bridgePinned, `the click set the pin to ${pinned}`).toBe(pinned);
      expect(pinButton()).toHaveFocus();
      expect(onClose).not.toHaveBeenCalled();
      expect(useStore.getState().bridgeOpen).toBe(true);
      expect(screen.getByTestId('bridge-panel')).not.toHaveAttribute('inert');
    }
    // Control: the same callback is wired, so "not called" above meant something.
    await user.click(closeButton());
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
