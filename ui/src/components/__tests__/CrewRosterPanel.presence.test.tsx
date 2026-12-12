/**
 * AD-930: CrewRosterPanel presence dots.
 *
 * Mirrors the CrewRoster.bridge real-store seeding (useStore.setState) — each
 * crew row renders a PresenceDot driven by the ambient `presence` slice. The
 * roster polls `fetchPresence` while open; we replace it with a spy so the real
 * /api/crew/presence fetch never fires and the poll can be asserted. Includes
 * the HXI no-emoji guard.
 */
import { describe, it, expect, afterEach, beforeEach, vi } from 'vitest';
import { render, screen, cleanup } from '@testing-library/react';

import CrewRosterPanel from '../CrewRosterPanel';
import { useStore } from '../../store/useStore';
import type { CrewManifestEntry } from '../../store/types';

const EMOJI_RE = /\p{Extended_Pictographic}/u;

function entry(agentId: string, callsign: string): CrewManifestEntry {
  return {
    agentId,
    agentType: callsign.toLowerCase(),
    callsign,
    department: 'engineering',
    post: 'engineer',
    rank: 'commander',
    trustScore: 0.7,
  };
}

beforeEach(() => {
  try {
    window.localStorage.clear();
  } catch {
    /* ignore */
  }
});

afterEach(() => {
  cleanup();
  useStore.setState({ crewManifestOpen: false, crewManifest: null, presence: {} });
});

describe('CrewRosterPanel presence (AD-930)', () => {
  it('renders a presence dot per row from the presence slice and polls while open', () => {
    const spy = vi.fn(async () => {});
    useStore.setState({
      crewManifestOpen: true,
      crewManifest: [entry('forge-1', 'Forge')],
      presence: { 'forge-1': 'working' },
      fetchPresence: spy,
    });

    render(<CrewRosterPanel />);

    const dots = screen.getAllByTestId('presence-dot');
    expect(dots.some((d) => d.getAttribute('data-presence') === 'working')).toBe(true);
    // The open effect fires the initial poll.
    expect(spy).toHaveBeenCalled();
  });

  // AD-1312 S1a (S1a-D7, P1): was "renders offline for an agent absent from the presence map". Absence is a failed read, a boot
  // without a registry or an entry with no registered agent (crew.py:183-185, 211-230), never evidence that the agent is offline.
  it('renders availability unknown for an agent absent from the presence map', () => {
    useStore.setState({
      crewManifestOpen: true,
      crewManifest: [entry('ghost-1', 'Ghost')],
      presence: {},
      fetchPresence: vi.fn(async () => {}),
    });

    render(<CrewRosterPanel />);

    // Premise: the roster lists the agent, and the presence map holds nothing for it.
    expect(screen.getByText('Ghost')).toBeInTheDocument();
    expect(useStore.getState().presence).not.toHaveProperty('ghost-1');
    const dots = screen.getAllByTestId('presence-dot');
    expect(dots.some((d) => d.getAttribute('data-presence') === 'unknown')).toBe(true);
    expect(screen.getByRole('img', { name: 'Availability unknown' })).toBe(dots[0]);
    expect(screen.queryByRole('img', { name: 'Offline' })).toBeNull();
  });

  it('renders no emoji (HXI Design Principle #3)', () => {
    useStore.setState({
      crewManifestOpen: true,
      crewManifest: [entry('forge-1', 'Forge')],
      presence: { 'forge-1': 'in_meeting' },
      fetchPresence: vi.fn(async () => {}),
    });

    const { container } = render(<CrewRosterPanel />);
    expect(container.textContent || '').not.toMatch(EMOJI_RE);
  });
});
