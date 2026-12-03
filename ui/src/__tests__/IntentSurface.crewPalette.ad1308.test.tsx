// AD-1308 S1 (M3): the crew entries of the omnibox command palette (leading '>'), through the real IntentSurface and
// the real store. paletteCommands.test.ts proves the pure builder; this proves the surface lists the entries AFTER every
// station command (S1-D4), so the indices IntentSurface.commandPalette.test.tsx relies on still hold, and that it
// refreshes the entries when the roster arrives after it mounted (the boot order).
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, fireEvent, cleanup, act } from '@testing-library/react';
import { IntentSurface } from '../components/IntentSurface';
import { buildBridgeStations } from '../components/bridge/stations';
import { buildPaletteCommands } from '../components/bridge/paletteCommands';
import type { Agent } from '../store/types';
import { useStore } from '../store/useStore';

const realOpenPersonnelConsole = useStore.getState().openPersonnelConsole;

function agent(id: string, callsign: string, isCrew = true): Agent {
  return {
    id, agentType: 'scout', callsign, displayName: 'Scout', pool: 'ops', state: 'active',
    confidence: 0.8, trust: 0.7, tier: 'domain', isCrew, position: [0, 0, 0],
  };
}

function seedStore(agents: Agent[]): void {
  useStore.setState({
    chatHistory: [],
    activeDag: [],
    pendingRequests: 0,
    agents: new Map(agents.map((a): [string, Agent] => [a.id, a])),
    // The registry the palette derives its launches from needs these slices.
    wardRoomDmChannels: [],
    missionControlTasks: [],
    wardRoomUnread: {},
    mainViewer: 'canvas',
    activeProfileAgent: null,
    activeProfileThreadId: null,
  });
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
    ok: true,
    json: async () => ({ response: '', mentions: [], per_agent_replies: [] }),
  }));
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  useStore.setState({
    openPersonnelConsole: realOpenPersonnelConsole,
    agents: new Map(),
    activeProfileAgent: null,
    activeProfileThreadId: null,
  });
});

function openShell(): void {
  const pillText = screen.queryByText(/Ask ProbOS/);
  if (pillText) {
    const clickable = pillText.closest('div');
    if (clickable) fireEvent.click(clickable);
  }
}

function getInput(): HTMLInputElement {
  const input = document.querySelector('input[placeholder="Ask ProbOS..."]') as HTMLInputElement | null;
  if (!input) throw new Error('IntentSurface input did not mount');
  return input;
}

/** The rows the palette shows, in order: what the Captain reads (the label) and the group it sits in (the station). */
function paletteRows(): Array<{ label: string; station: string }> {
  return screen.getAllByTestId('command-palette-row').map((row) => {
    const [label, station] = Array.from(row.querySelectorAll('span'), (span) => span.textContent ?? '');
    return { label, station };
  });
}

/** Every station command, from the registry the Bridge renders. */
function stationRows(): Array<{ label: string; station: string }> {
  return buildPaletteCommands(buildBridgeStations({ dmChannelCount: 0, workItemCount: 0, totalUnread: 0 }))
    .map((command) => ({ label: command.label, station: command.station }));
}

describe('AD-1308 IntentSurface crew palette entries', () => {
  it("with crew present, '>personnel' ArrowDown Enter still runs the Personnel launch", () => {
    // One callsign matches the query: a crew entry listed ahead of the stations would take index 1.
    seedStore([agent('alpha', 'Alpha'), agent('hr', 'Personnel')]);
    const openPersonnelConsole = vi.fn();
    useStore.setState({ openPersonnelConsole });
    render(<IntentSurface />);
    openShell();
    const input = getInput();
    fireEvent.change(input, { target: { value: '>personnel' } });
    expect(paletteRows().map((row) => row.station)).toEqual(['Personnel', 'Personnel', 'Personnel', 'Crew']);
    fireEvent.keyDown(input, { key: 'ArrowDown' }); // index 0 -> 1 (the Personnel launch)
    fireEvent.keyDown(input, { key: 'Enter' });
    expect(openPersonnelConsole).toHaveBeenCalledTimes(1);
    expect(useStore.getState().activeProfileAgent).toBeNull();
  });

  it("'>' lists every station command first, then the crew entries", () => {
    // Insertion order is beta, alpha: the entries are sorted by callsign. The drone is not crew.
    seedStore([agent('beta', 'Beta'), agent('alpha', 'Alpha'), agent('drone', 'Drone', false)]);
    render(<IntentSurface />);
    openShell();
    fireEvent.change(getInput(), { target: { value: '>' } });
    expect(paletteRows()).toEqual([
      ...stationRows(),
      { label: 'Alpha', station: 'Crew' },
      { label: 'Beta', station: 'Crew' },
    ]);
  });

  it('with no crew, the palette has exactly the station commands', () => {
    seedStore([agent('drone', 'Drone', false)]);
    render(<IntentSurface />);
    openShell();
    fireEvent.change(getInput(), { target: { value: '>' } });
    expect(paletteRows()).toEqual(stationRows());
  });

  it('crew that arrive after the surface mounted appear in the open palette (the boot order)', () => {
    seedStore([]);
    render(<IntentSurface />);
    openShell();
    fireEvent.change(getInput(), { target: { value: '>' } });
    expect(paletteRows()).toEqual(stationRows());
    act(() => {
      useStore.setState({
        agents: new Map([agent('beta', 'Beta'), agent('alpha', 'Alpha'), agent('drone', 'Drone', false)]
          .map((a): [string, Agent] => [a.id, a])),
      });
    });
    expect(paletteRows()).toEqual([
      ...stationRows(),
      { label: 'Alpha', station: 'Crew' },
      { label: 'Beta', station: 'Crew' },
    ]);
  });
});
