/**
 * AD-1308 S1 (M2): the crew room's open/close focus lifecycle, through the real AgentProfilePanel and the real
 * useOverlayLifecycle (AD-1202 1a). The chat tab is a stub that wires composerInputRef, so the prop contract is
 * exercised; the real composer is the crossing test's (navigationPaths.ad1308.test.tsx).
 */
import type { RefObject } from 'react';
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import type { DestinationRef } from '../../../navigation/destinations';
import { navigate } from '../../../navigation/navigate';
import { resetLessonsStoreForTests } from '../../../store/useLessonsStore';
import type { Agent } from '../../../store/types';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import { z } from '../../ui/tokens';
import { AgentProfilePanel } from '../AgentProfilePanel';

vi.mock('../ProfileChatTab', () => ({
  ProfileChatTab: ({ composerInputRef }: { composerInputRef?: RefObject<HTMLInputElement | null> }) => (
    <input ref={composerInputRef} placeholder="Message..." />
  ),
}));
vi.mock('../../artifacts/ArtifactDrawer', () => ({ ArtifactDrawer: () => null }));
vi.mock('../CrewAvatarPopout', () => ({ CrewAvatarPopout: () => null }));
vi.mock('../ProfileWorkTab', () => ({ ProfileWorkTab: () => null }));
vi.mock('../ProfileInfoTab', () => ({ ProfileInfoTab: () => null }));
vi.mock('../ProfileServiceTab', () => ({ ProfileServiceTab: () => null }));
vi.mock('../ProfileHealthTab', () => ({ ProfileHealthTab: () => null }));
vi.mock('../ProfileMemoryTab', () => ({ ProfileMemoryTab: () => null }));
vi.mock('../SelfImageTab', () => ({ SelfImageTab: () => null }));

const ALPHA = 'alpha';
const BETA = 'beta';
const DRONE = 'drone-9';

function agent(id: string, callsign: string, isCrew = true): Agent {
  return {
    id, agentType: 'scout', callsign, displayName: 'Scout', pool: 'ops', state: 'active',
    confidence: 0.8, trust: 0.7, tier: 'domain', isCrew, position: [0, 0, 0],
  };
}

function droneProfile() {
  return {
    id: DRONE, agentType: 'scout', callsign: 'Drone', displayName: 'Scout', rank: 'ensign', agencyLevel: 'reactive',
    department: 'ops', state: 'active', tier: 'domain', pool: 'ops', isCrew: false, trust: 0.7, confidence: 0.8,
    trustHistory: [], personality: {}, specialization: [], hebbianConnections: [],
    memoryCount: 0, uptime: 0, proactiveCooldown: null,
  };
}

function groupThread(): AD791aChatThreadView {
  return { id: 'g1', title: '', participants: ['captain', ALPHA, BETA], created_at: 0, last_active_at: 0, metadata: {} };
}

function seedStore(): void {
  localStorage.clear();
  resetLessonsStoreForTests();
  useStore.setState({
    activeProfileAgent: null,
    activeProfileThreadId: null,
    notificationNavigation: null,
    profilePanelPos: { x: 100, y: 100 },
    pinnedAgent: null,
    agentConversations: new Map(),
    agents: new Map([
      [ALPHA, agent(ALPHA, 'Alpha')], [BETA, agent(BETA, 'Beta')], [DRONE, agent(DRONE, 'Drone', false)],
    ]),
    threadIdByAgent: new Map(),
    chatThreads: new Map(),
  });
}

function stubFetch(): void {
  vi.stubGlobal('fetch', vi.fn(async (url: string | URL | Request) => {
    const path = String(url);
    if (path === '/api/config/avatars-enabled') return new Response(JSON.stringify({ enabled: false }));
    if (path === `/api/agent/${DRONE}/profile`) return new Response(JSON.stringify(droneProfile()));
    return new Response('{}', { status: 404 });
  }));
}

function Page({ opener = true }: { opener?: boolean }) {
  return (
    <>
      {opener && <button>Opener</button>}
      <button>Elsewhere</button>
      <AgentProfilePanel />
    </>
  );
}

const opener = () => screen.getByRole('button', { name: 'Opener' });
const elsewhere = () => screen.getByRole('button', { name: 'Elsewhere' });
const composer = () => screen.getByPlaceholderText('Message...');
const closeProfile = () => screen.getByRole('button', { name: 'Close profile' });

function openRoom(ref: DestinationRef = { kind: 'crew', agentId: ALPHA }): void {
  act(() => { navigate(ref); });
}

beforeEach(() => {
  seedStore();
  stubFetch();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  resetLessonsStoreForTests();
});

describe('the crew room focus lifecycle (AD-1308 S1)', () => {
  it('opened by navigate from a focused opener, focus moves to the composer; Close profile returns it to the opener', async () => {
    const user = userEvent.setup();
    render(<Page />);
    opener().focus();
    expect(opener()).toHaveFocus();
    openRoom();
    expect(composer()).toHaveFocus();
    closeProfile().focus();
    await user.keyboard('{Enter}');
    expect(screen.queryByRole('region')).toBeNull();
    expect(opener()).toHaveFocus();
  });

  it('a non-crew agent (no chat tab) gets focus on the room heading, an h2 with tabindex -1', async () => {
    const user = userEvent.setup();
    render(<Page />);
    // The room reads as crew until its profile lands (BF-017), so it first opens on Chat. The profile then removes Chat for
    // this agent; the tab the Captain leaves it on is what the next open shows (S1-D1).
    openRoom({ kind: 'crew', agentId: DRONE });
    await waitFor(() => expect(screen.queryByPlaceholderText('Message...')).toBeNull());
    await user.click(screen.getByRole('button', { name: 'Profile' }));
    act(() => { useStore.getState().closeAgentProfile(); });
    opener().focus();
    openRoom({ kind: 'crew', agentId: DRONE });
    expect(screen.queryByPlaceholderText('Message...')).toBeNull();
    const heading = screen.getByRole('heading', { level: 2, name: 'Drone' });
    expect(heading).toHaveFocus();
    expect(heading).toHaveAttribute('tabindex', '-1');
  });

  it('the room is a region named by its heading (the callsign)', () => {
    render(<Page />);
    openRoom();
    const heading = screen.getByRole('heading', { level: 2, name: 'Alpha' });
    // The "(Scout)" suffix sits outside the heading, so the region's name is the callsign alone.
    expect(screen.getByRole('region', { name: 'Alpha' })).toHaveAttribute('aria-labelledby', heading.id);
  });

  it("a group room's heading is the group title and keeps data-testid group-surface-title; focus goes to the composer", () => {
    useStore.setState({ chatThreads: new Map([['g1', groupThread()]]) });
    render(<Page />);
    opener().focus();
    openRoom({ kind: 'room', hostId: ALPHA, threadId: 'g1' });
    const title = screen.getByTestId('group-surface-title');
    expect(title.tagName).toBe('H2');
    expect(title).toHaveTextContent('Alpha, Beta');
    expect(title).toHaveAttribute('tabindex', '-1');
    expect(screen.getByRole('region', { name: 'Alpha, Beta' })).toBeInTheDocument();
    expect(composer()).toHaveFocus();
  });

  it('closing while focus is on an element outside the room leaves focus there', () => {
    render(<Page />);
    opener().focus();
    openRoom();
    expect(composer()).toHaveFocus();
    elsewhere().focus();
    act(() => { useStore.getState().closeAgentProfile(); });
    expect(screen.queryByRole('region')).toBeNull();
    expect(elsewhere()).toHaveFocus();
  });

  it('closing after the opener was removed from the document leaves focus on body and does not throw', () => {
    const { rerender } = render(<Page />);
    const removed = opener();
    removed.focus();
    openRoom();
    expect(composer()).toHaveFocus();
    rerender(<Page opener={false} />);
    expect(removed.isConnected).toBe(false);
    expect(() => {
      act(() => { useStore.getState().closeAgentProfile(); });
    }).not.toThrow();
    expect(screen.queryByRole('region')).toBeNull();
    expect(document.body).toHaveFocus();
  });

  it('Escape inside the room closes it and returns focus to the opener', async () => {
    // AD-1308 S2a (S2-D6): F18 settled; Escape closes the room unless an inner layer took it.
    const user = userEvent.setup();
    render(<Page />);
    opener().focus();
    openRoom();
    expect(composer()).toHaveFocus();
    await user.keyboard('{Escape}');
    expect(useStore.getState().activeProfileAgent).toBeNull();
    expect(screen.queryByRole('region')).toBeNull();
    expect(opener()).toHaveFocus();
  });

  it('minimize returns focus to the opener', async () => {
    const user = userEvent.setup();
    render(<Page />);
    opener().focus();
    openRoom();
    expect(composer()).toHaveFocus();
    screen.getByRole('button', { name: 'Minimize profile' }).focus();
    await user.keyboard('{Enter}');
    expect(useStore.getState().activeProfileAgent).toBeNull();
    expect(opener()).toHaveFocus();
  });

  it('switching to another agent while open keeps the first opener: closing returns there', async () => {
    const user = userEvent.setup();
    render(<Page />);
    opener().focus();
    openRoom();
    expect(composer()).toHaveFocus();
    // Focus is on another outside control when the room switches, so a lifecycle that took a new opener would take this one.
    elsewhere().focus();
    openRoom({ kind: 'crew', agentId: BETA });
    expect(screen.getByRole('heading', { level: 2, name: 'Beta' })).toBeInTheDocument();
    closeProfile().focus();
    await user.keyboard('{Enter}');
    expect(opener()).toHaveFocus();
  });

  it("the root's z-index equals z.room (27)", () => {
    render(<Page />);
    openRoom();
    const room = screen.getByRole('region', { name: 'Alpha' });
    expect(room.style.zIndex).toBe(String(z.room));
    expect(room.style.zIndex).toBe('27');
  });
});
