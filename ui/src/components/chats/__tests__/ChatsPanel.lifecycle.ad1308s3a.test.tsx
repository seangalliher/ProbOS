/**
 * AD-1308 S3a 6.3: Conversations on the one lifecycle (S3a-D1, S3a-D5). The real ChatsPanel and the real store, with the thread
 * API stubbed as ChatsPanel.test.tsx stubs it. The opener, a bystander and the stand-in for the band's Conversations item live
 * OUTSIDE React, so a case can remove the opener while the panel is open. The store and localStorage are put back after each case.
 */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import type { Agent } from '../../../store/types';

vi.mock('../../sidebar/threadApi', () => ({
  listThreads: vi.fn(),
  addParticipant: vi.fn(),
  getThread: vi.fn(),
  repairRoomSummaries: vi.fn(),
  createThread: vi.fn(),
}));

import { listThreads, repairRoomSummaries } from '../../sidebar/threadApi';
import ChatsPanel from '../ChatsPanel';

function mkAgent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active', confidence: 1, trust: 0.5,
    tier: 'domain', isCrew: true, position: [0, 0, 0] as [number, number, number], department: 'science',
  } as Agent;
}

const G1: AD791aChatThreadView = { id: 'g1', title: 'Bridge Sync', participants: ['mccoy', 'scotty'], created_at: 0, last_active_at: 0 };
const outsideReact: HTMLElement[] = [];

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
  vi.mocked(listThreads).mockResolvedValue([G1]);
  vi.mocked(repairRoomSummaries).mockResolvedValue({ kind: 'success', summaries: {} });
  useStore.setState({
    agents: new Map([['mccoy', mkAgent('mccoy', 'Bones')], ['scotty', mkAgent('scotty', 'Scott')]]),
    chatsOpen: false,
  });
});

afterEach(() => {
  cleanup();
  outsideReact.splice(0).forEach((element) => element.remove());
  useStore.setState(useStore.getInitialState(), true);
  vi.clearAllMocks();
  localStorage.clear();
  for (const [key, value] of storageBefore) localStorage.setItem(key, value);
});

/** The panel is closed, an outside control holds focus, and that control opens it: the shape of the band's Conversations item. */
async function openFromOpener(): Promise<{ opener: HTMLButtonElement; panel: HTMLElement }> {
  render(<ChatsPanel />);
  expect(screen.queryByTestId('chats-panel')).toBeNull();
  const opener = addButton('opener');
  opener.focus();
  expect(opener).toHaveFocus();
  act(() => { useStore.getState().openChats(); });
  await screen.findByTestId('chat-row-g1');
  return { opener, panel: screen.getByTestId('chats-panel') };
}

describe('Conversations on the one lifecycle (AD-1308 S3a)', () => {
  it('opening Conversations moves focus to its root', async () => {
    const { panel } = await openFromOpener();
    expect(panel).toHaveAttribute('tabindex', '-1');
    expect(panel).toHaveFocus();
  });

  it('Escape inside closes it; an Escape already prevented does not', async () => {
    const { panel } = await openFromOpener();
    const inside = within(panel).getByRole('button', { name: 'New chat' });

    // An Escape an inner layer took: a native listener on the target runs before React's listener on the root.
    const taken = (event: Event): void => event.preventDefault();
    inside.addEventListener('keydown', taken);
    expect(fireEvent.keyDown(inside, { key: 'Escape' })).toBe(false);
    inside.removeEventListener('keydown', taken);
    expect(useStore.getState().chatsOpen).toBe(true);
    expect(screen.getByTestId('chats-panel')).toBeInTheDocument();

    // An Escape nothing took closes it, and the handler takes it (fireEvent returns false when a handler called preventDefault).
    expect(fireEvent.keyDown(inside, { key: 'Escape' })).toBe(false);
    expect(useStore.getState().chatsOpen).toBe(false);
    expect(screen.queryByTestId('chats-panel')).toBeNull();
  });

  it('Escape on a control outside the panel does not close it', async () => {
    const user = userEvent.setup();
    const { opener, panel } = await openFromOpener();
    // Premise: the lifecycle is engaged (focus went into the panel), then focus moves out.
    expect(panel).toHaveFocus();
    opener.focus();
    expect(opener).toHaveFocus();

    await user.keyboard('{Escape}');
    fireEvent.keyDown(window, { key: 'Escape' });
    fireEvent.keyDown(document.body, { key: 'Escape' });

    expect(useStore.getState().chatsOpen).toBe(true);
    expect(screen.getByTestId('chats-panel')).toBeInTheDocument();
  });

  it('Escape returns focus to the control that opened it', async () => {
    const user = userEvent.setup();
    const { opener, panel } = await openFromOpener();
    expect(panel).toHaveFocus();

    await user.keyboard('{Escape}');

    expect(useStore.getState().chatsOpen).toBe(false);
    expect(screen.queryByTestId('chats-panel')).toBeNull();
    expect(opener).toHaveFocus();
  });

  it('with its opener gone, focus goes to hxi-conversations', async () => {
    const user = userEvent.setup();
    const { opener, panel } = await openFromOpener();
    const launcher = addButton('Conversations');
    launcher.id = 'hxi-conversations';
    opener.remove();
    expect(panel).toHaveFocus();

    await user.keyboard('{Escape}');

    expect(useStore.getState().chatsOpen).toBe(false);
    expect(launcher).toHaveFocus();
  });

  it('6.12-1 the Conversations root draws no browser focus ring (outline none)', async () => {
    const { panel } = await openFromOpener();
    // Premise: the root is the element the lifecycle focused, so the pin sits on the box that would draw the ring.
    expect(panel).toHaveFocus();
    expect(panel.style.outline).toBe('none');
  });
});
