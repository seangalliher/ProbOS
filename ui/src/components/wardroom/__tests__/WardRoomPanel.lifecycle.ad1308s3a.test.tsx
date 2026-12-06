/**
 * AD-1308 S3a 6.5: the Ward Room on the one lifecycle (S3a-D1, S3a-D4). The real WardRoomPanel and the real store, docked, with one
 * channel and one open thread, so the panel renders its thread detail and its reply box. The panel is always mounted: opening and
 * closing flip `wardRoomOpen`, and a closed root is inert. The opener and the stand-in for the band's Conversations item live
 * OUTSIDE React. jsdom does not implement `inert`, so the cases read the attribute and where focus is, not what a browser does
 * with it. The store and localStorage are put back after each case.
 */
import { act, cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { useStore } from '../../../store/useStore';
import type { WardRoomChannel, WardRoomThread } from '../../../store/types';
import { WardRoomPanel } from '../WardRoomPanel';

const CHANNEL: WardRoomChannel = {
  id: 'ch1', name: 'All Hands', channel_type: 'ship', department: '', created_by: 'system',
  created_at: 1000, archived: false, description: '',
};

const THREAD: WardRoomThread = {
  id: 't1', channel_id: 'ch1', author_id: 'alpha', title: 'Status', body: '', created_at: 1000, last_activity: 1000,
  pinned: false, locked: false, thread_mode: 'discuss', max_responders: 0, reply_count: 0, net_score: 0,
  author_callsign: 'Alpha', channel_name: 'All Hands',
};

const outsideReact: HTMLElement[] = [];

/** Docked, one channel, one open thread; closed until a case opens it. */
function seed(): void {
  useStore.setState({
    wardRoomOpen: false,
    wardRoomDisplayMode: 'docked',
    wardRoomView: 'channels',
    wardRoomChannels: [CHANNEL],
    wardRoomDmChannels: [],
    wardRoomThreads: [],
    wardRoomActiveChannel: CHANNEL.id,
    wardRoomActiveThread: THREAD.id,
    wardRoomThreadDetail: { thread: THREAD, posts: [] },
    wardRoomUnread: {},
  });
}

const setOpen = (open: boolean): void => { act(() => { useStore.setState({ wardRoomOpen: open }); }); };

function addButton(label: string): HTMLButtonElement {
  const button = document.createElement('button');
  button.textContent = label;
  document.body.appendChild(button);
  outsideReact.push(button);
  return button;
}

function snapshotStorage(): Array<[string, string]> {
  const entries: Array<[string, string]> = [];
  for (let i = 0; i < localStorage.length; i += 1) {
    const key = localStorage.key(i);
    if (key !== null) entries.push([key, localStorage.getItem(key) ?? '']);
  }
  return entries;
}

let storageBefore: Array<[string, string]> = [];

beforeEach(() => {
  storageBefore = snapshotStorage();
  localStorage.clear();
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(new Response('{}', { status: 200 }))));
  seed();
});

afterEach(() => {
  cleanup();
  outsideReact.splice(0).forEach((element) => element.remove());
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
  localStorage.clear();
  for (const [key, value] of storageBefore) localStorage.setItem(key, value);
});

describe('the Ward Room on the one lifecycle (AD-1308 S3a)', () => {
  it('Close is a button named Close Ward Room with a 24 px minimum', async () => {
    const user = userEvent.setup();
    useStore.setState({ wardRoomOpen: true });
    render(<WardRoomPanel />);

    const close = screen.getByRole('button', { name: 'Close Ward Room' });
    expect(close.tagName).toBe('BUTTON');
    expect(close.style.minWidth).toBe('24px');
    expect(close.style.minHeight).toBe('24px');

    // It is reachable and operable from the keyboard: the control had no keyboard path before.
    close.focus();
    expect(close).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(useStore.getState().wardRoomOpen).toBe(false);
  });

  it('opening moves focus to the root; the closed root is inert and is not focused', () => {
    const opener = addButton('opener');
    opener.focus();
    render(<WardRoomPanel />);
    const root = screen.getByTestId('wardroom-panel');

    // Closed: inert, hidden, not focused, and the lifecycle took nothing from the control that holds focus.
    expect(root).toHaveAttribute('inert');
    expect(root).toHaveAttribute('aria-hidden', 'true');
    expect(root).not.toHaveFocus();
    expect(opener).toHaveFocus();

    setOpen(true);
    expect(root).not.toHaveAttribute('inert');
    expect(root).toHaveAttribute('tabindex', '-1');
    expect(root).toHaveFocus();

    // Closed again: inert, and focus is back on the control it came from rather than on the root.
    setOpen(false);
    expect(root).toHaveAttribute('inert');
    expect(root).not.toHaveFocus();
    expect(opener).toHaveFocus();
  });

  it('Escape inside closes it and returns focus to the opener', async () => {
    const user = userEvent.setup();
    render(<WardRoomPanel />);
    const root = screen.getByTestId('wardroom-panel');
    const opener = addButton('opener');
    opener.focus();
    setOpen(true);
    expect(root).toHaveFocus();

    await user.keyboard('{Escape}');

    expect(useStore.getState().wardRoomOpen).toBe(false);
    expect(root).toHaveAttribute('inert');
    expect(opener).toHaveFocus();
  });

  it('a reply typed in the open thread survives a close and a reopen', async () => {
    const user = userEvent.setup();
    render(<WardRoomPanel />);
    setOpen(true);
    const reply = screen.getByPlaceholderText('Reply...');
    await user.type(reply, 'draft for the crew');
    expect(reply).toHaveValue('draft for the crew');
    expect(reply).toHaveFocus();

    // Escape from the reply box closes the room; the panel stays mounted, so its box and its text stay too.
    await user.keyboard('{Escape}');
    expect(useStore.getState().wardRoomOpen).toBe(false);
    expect(screen.getByTestId('wardroom-panel')).toHaveAttribute('inert');
    expect(screen.getByPlaceholderText('Reply...')).toBe(reply);
    expect(reply).toHaveValue('draft for the crew');

    setOpen(true);
    expect(screen.getByTestId('wardroom-panel')).not.toHaveAttribute('inert');
    expect(screen.getByPlaceholderText('Reply...')).toBe(reply);
    expect(reply).toHaveValue('draft for the crew');
  });

  it('with its opener gone, focus goes to hxi-conversations', async () => {
    const user = userEvent.setup();
    render(<WardRoomPanel />);
    const root = screen.getByTestId('wardroom-panel');
    const opener = addButton('opener');
    opener.focus();
    setOpen(true);
    const launcher = addButton('Conversations');
    launcher.id = 'hxi-conversations';
    opener.remove();
    expect(root).toHaveFocus();

    await user.keyboard('{Escape}');

    expect(useStore.getState().wardRoomOpen).toBe(false);
    expect(launcher).toHaveFocus();
  });

  it('6.12-3 the Ward Room root draws no browser focus ring in docked, floating and maximized mode (outline none)', () => {
    for (const mode of ['docked', 'floating', 'maximized'] as const) {
      seed();
      useStore.setState({ wardRoomDisplayMode: mode });
      render(<WardRoomPanel />);
      const root = screen.getByTestId('wardroom-panel');
      expect(root).toHaveAttribute('data-mode', mode);

      setOpen(true);

      // Premise: the root is the element the lifecycle focused, so the pin sits on the box that would draw the ring.
      expect(root).toHaveFocus();
      expect(root.style.outline, `${mode} root`).toBe('none');
      cleanup();
    }
  });
});
