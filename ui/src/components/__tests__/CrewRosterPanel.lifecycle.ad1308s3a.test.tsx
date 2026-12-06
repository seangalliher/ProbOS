/**
 * AD-1308 S3a 6.4: the crew roster on the one lifecycle (S3a-D1). The real CrewRosterPanel and the real store, with the manifest,
 * agents and presence set directly. Stubbed, and nothing else: `fetchPresence`, which the roster polls while open and which would
 * otherwise fetch, and the commercial overlay badge in the band, which renders nothing. The opener and the stand-ins live OUTSIDE
 * React, so a case can remove the opener while the roster is open; the one case that needs the band renders the real ShipNav. The
 * store, innerWidth and localStorage are put back after each case.
 */
import { act, cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import CrewRosterPanel from '../CrewRosterPanel';
import { ShipNav } from '../shell/ShipNav';
import { resetLessonsStoreForTests } from '../../store/useLessonsStore';
import { useSettingsStore } from '../../store/useSettingsStore';
import { useStore } from '../../store/useStore';
import type { Agent, CrewManifestEntry } from '../../store/types';

vi.mock('../CommercialOverlayBadge', () => ({ default: () => null }));

const ALPHA = 'alpha';
const MEDIC = 'medic';
const initialViewport = window.innerWidth;
const outsideReact: HTMLElement[] = [];

function agent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'scout', callsign, displayName: 'Scout', pool: 'ops', state: 'active',
    confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

function entry(agentId: string, callsign: string, department: string): CrewManifestEntry {
  return { agentId, agentType: callsign.toLowerCase(), callsign, department, post: 'Scout', rank: 'ensign', trustScore: 0.7 };
}

/** The roster is closed; `openRoster` flips the flag the band's Crew item flips. */
function seed(): void {
  useStore.setState({
    agents: new Map([[ALPHA, agent(ALPHA, 'Alpha')], [MEDIC, agent(MEDIC, 'Medic')]]),
    activeProfileAgent: null,
    activeProfileThreadId: null,
    notificationNavigation: null,
    crewManifestOpen: false,
    crewManifest: [entry(ALPHA, 'Alpha', 'engineering'), entry(MEDIC, 'Medic', 'medical')],
    presence: { [ALPHA]: 'working' },
    fetchPresence: vi.fn(async () => {}),
  });
}

const openRoster = (): void => { act(() => { useStore.setState({ crewManifestOpen: true }); }); };
const setWidth = (width: number): void => {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: width });
};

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
  resetLessonsStoreForTests();
});

afterEach(() => {
  cleanup();
  outsideReact.splice(0).forEach((element) => element.remove());
  resetLessonsStoreForTests();
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  setWidth(initialViewport);
  localStorage.clear();
  for (const [key, value] of storageBefore) localStorage.setItem(key, value);
});

describe('the crew roster on the one lifecycle (AD-1308 S3a)', () => {
  it('opening the roster moves focus to its root, and Tab then reaches Close, ALL and the first chip', async () => {
    const user = userEvent.setup();
    seed();
    render(<CrewRosterPanel />);
    expect(screen.queryByTestId('crew-roster-panel')).toBeNull();

    openRoster();

    const root = screen.getByTestId('crew-roster-panel');
    expect(root).toHaveFocus();
    // The root takes focus but is not a Tab stop of its own: the order from it is the roster's own.
    await user.tab();
    expect(screen.getByRole('button', { name: 'Close crew roster' })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole('button', { name: 'ALL' })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole('button', { name: 'ENGI' })).toHaveFocus();
  });

  it('Escape inside closes the roster', async () => {
    const user = userEvent.setup();
    seed();
    render(<CrewRosterPanel />);
    openRoster();
    expect(screen.getByTestId('crew-roster-panel')).toHaveFocus();

    await user.keyboard('{Escape}');
    expect(useStore.getState().crewManifestOpen).toBe(false);
    expect(screen.queryByTestId('crew-roster-panel')).toBeNull();

    // From a control inside it, not only from the root.
    openRoster();
    const all = screen.getByRole('button', { name: 'ALL' });
    all.focus();
    expect(all).toHaveFocus();
    await user.keyboard('{Escape}');
    expect(useStore.getState().crewManifestOpen).toBe(false);
    expect(screen.queryByTestId('crew-roster-panel')).toBeNull();
  });

  it('with its opener gone, focus goes to hxi-nav-crew at 1440 and to hxi-nav-more at 390', async () => {
    const user = userEvent.setup();
    for (const [width, anchor] of [[1440, 'hxi-nav-crew'], [390, 'hxi-nav-more']] as const) {
      setWidth(width);
      seed();
      render(<><ShipNav /><CrewRosterPanel /></>);
      act(() => { window.dispatchEvent(new Event('resize')); });
      const opener = addButton('opener');
      opener.focus();
      openRoster();
      expect(screen.getByTestId('crew-roster-panel')).toHaveFocus();
      opener.remove();

      await user.keyboard('{Escape}');

      expect(useStore.getState().crewManifestOpen).toBe(false);
      const target = document.getElementById(anchor);
      expect(target).not.toBeNull();
      expect(target).toHaveFocus();
      cleanup();
    }
  });

  it('closing while focus is outside the roster does not move focus', () => {
    seed();
    render(<CrewRosterPanel />);
    const opener = addButton('opener');
    opener.focus();
    openRoster();
    // Premise: the lifecycle is engaged (focus went into the roster, and the opener is still there to be returned to).
    expect(screen.getByTestId('crew-roster-panel')).toHaveFocus();
    const elsewhere = addButton('elsewhere');
    elsewhere.focus();
    expect(elsewhere).toHaveFocus();

    act(() => { useStore.getState().closeCrewManifest(); });

    expect(screen.queryByTestId('crew-roster-panel')).toBeNull();
    expect(elsewhere).toHaveFocus();
    expect(opener).not.toHaveFocus();
  });

  it('6.12-2 the Crew root draws no browser focus ring (outline none)', () => {
    seed();
    render(<CrewRosterPanel />);
    openRoster();

    const root = screen.getByTestId('crew-roster-panel');
    // Premise: the root is the element the lifecycle focused, so the pin sits on the box that would draw the ring.
    expect(root).toHaveFocus();
    expect(root.style.outline).toBe('none');
  });
});
