/* ProbOS HXI — the crew roster by keyboard (AD-1308 slice 2b, 6.6)
 *
 * The roster's chips, rows and close are real buttons (S2b-D10). The real CrewRosterPanel and the real store, with
 * the manifest, the agents and presence set directly; the one double is `fetchPresence`, which the roster polls
 * while open and which would otherwise fetch. Each case asserts its premise (the roster is open and holds the rows
 * the case needs) before it acts. The store and localStorage are put back after each case.
 */
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import CrewRosterPanel from '../CrewRosterPanel';
import { resetLessonsStoreForTests } from '../../store/useLessonsStore';
import { useStore } from '../../store/useStore';
import type { Agent, CrewManifestEntry } from '../../store/types';

const ALPHA = 'alpha';
const MEDIC = 'medic';

function agent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'scout', callsign, displayName: 'Scout', pool: 'ops', state: 'active',
    confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

function entry(agentId: string, callsign: string, department: string): CrewManifestEntry {
  return { agentId, agentType: callsign.toLowerCase(), callsign, department, post: 'Scout', rank: 'ensign', trustScore: 0.7 };
}

function seed(manifest: CrewManifestEntry[]): void {
  useStore.setState({
    agents: new Map([[ALPHA, agent(ALPHA, 'Alpha')], [MEDIC, agent(MEDIC, 'Medic')]]),
    activeProfileAgent: null,
    activeProfileThreadId: null,
    notificationNavigation: null,
    crewManifestOpen: true,
    crewManifest: manifest,
    presence: { [ALPHA]: 'working' },
    fetchPresence: vi.fn(async () => {}),
  });
}

let storageBefore: Array<[string, string]> = [];

beforeEach(() => {
  storageBefore = Object.keys(localStorage).map((key): [string, string] => [key, localStorage.getItem(key) ?? '']);
  localStorage.clear();
  resetLessonsStoreForTests();
});

afterEach(() => {
  cleanup();
  resetLessonsStoreForTests();
  useStore.setState(useStore.getInitialState(), true);
  localStorage.clear();
  for (const [key, value] of storageBefore) localStorage.setItem(key, value);
});

const TWO_DEPARTMENTS = () => [entry(ALPHA, 'Alpha', 'engineering'), entry(MEDIC, 'Medic', 'medical')];
const chip = (name: string) => screen.getByRole('button', { name });
const row = (callsign: string) => screen.getByRole('button', { name: new RegExp(callsign) });

describe('the crew roster by keyboard', () => {
  it('6.6-1 filter chips are buttons with aria-pressed; ALL is pressed initially', () => {
    seed(TWO_DEPARTMENTS());
    render(<CrewRosterPanel />);
    expect(screen.getByText("SHIP'S COMPLEMENT")).toBeInTheDocument();

    const chips = ['ALL', 'ENGI', 'MEDI'].map(chip);
    for (const control of chips) expect(control.tagName).toBe('BUTTON');
    expect(chips.map((control) => control.getAttribute('aria-pressed'))).toEqual(['true', 'false', 'false']);
  });

  it('6.6-2 Enter on a department chip filters the list and presses that chip', async () => {
    seed(TWO_DEPARTMENTS());
    const user = userEvent.setup();
    render(<CrewRosterPanel />);
    expect(row('Alpha')).toBeInTheDocument();
    expect(row('Medic')).toBeInTheDocument();

    // Tab order: the roster's close, ALL, then the department chips.
    await user.tab();
    await user.tab();
    await user.tab();
    expect(chip('ENGI')).toHaveFocus();
    await user.keyboard('{Enter}');

    expect(chip('ENGI')).toHaveAttribute('aria-pressed', 'true');
    expect(chip('ALL')).toHaveAttribute('aria-pressed', 'false');
    expect(chip('MEDI')).toHaveAttribute('aria-pressed', 'false');
    expect(row('Alpha')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Medic/ })).toBeNull();
  });

  it('6.6-3 crew rows are buttons named by their callsign', () => {
    seed(TWO_DEPARTMENTS());
    render(<CrewRosterPanel />);
    expect(screen.getByText('Alpha')).toBeInTheDocument();

    for (const callsign of ['Alpha', 'Medic']) {
      const control = row(callsign);
      expect(control.tagName).toBe('BUTTON');
      expect(control.children.length).toBeGreaterThan(0);
      expect(control).toHaveTextContent(callsign);
      expect(control).toBeEnabled();
      // A button may not hold another control, nor a block-level div (its content is phrasing only).
      expect(control.querySelectorAll('button, a, input, select, textarea, [tabindex], [role="button"]')).toHaveLength(0);
      expect(control.querySelector('div')).toBeNull();
    }
  });

  it("6.6-4 Enter on a row opens that crew member's room (activeProfileAgent)", async () => {
    seed(TWO_DEPARTMENTS());
    const user = userEvent.setup();
    render(<CrewRosterPanel />);
    expect(useStore.getState().activeProfileAgent).toBeNull();

    row('Medic').focus();
    expect(row('Medic')).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(useStore.getState().activeProfileAgent).toBe(MEDIC);
  });

  it('6.6-5 a manifest entry without agentId renders a disabled row', async () => {
    seed([entry('', 'Nobody', 'engineering'), entry(ALPHA, 'Alpha', 'engineering')]);
    const user = userEvent.setup();
    render(<CrewRosterPanel />);
    expect(useStore.getState().crewManifest?.some((e) => e.agentId === '')).toBe(true);

    const disabled = row('Nobody');
    expect(disabled.tagName).toBe('BUTTON');
    expect(disabled).toBeDisabled();
    expect(disabled.style.cursor).toBe('default');
    expect(row('Alpha')).toBeEnabled();
    expect(row('Alpha').style.cursor).toBe('pointer');

    await user.click(disabled);
    expect(useStore.getState().activeProfileAgent).toBeNull();
    expect(useStore.getState().crewManifestOpen).toBe(true);
  });

  it("6.6-6 the roster's close is a button named Close crew roster and closes it", async () => {
    seed(TWO_DEPARTMENTS());
    const user = userEvent.setup();
    render(<CrewRosterPanel />);
    expect(useStore.getState().crewManifestOpen).toBe(true);

    const close = screen.getByRole('button', { name: 'Close crew roster' });
    expect(close.tagName).toBe('BUTTON');
    close.focus();
    await user.keyboard('{Enter}');
    expect(useStore.getState().crewManifestOpen).toBe(false);
    expect(screen.queryByText("SHIP'S COMPLEMENT")).toBeNull();
  });
});
