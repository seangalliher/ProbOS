// AD-946: pure-helper tests for the command-palette flattening + matching.
// Imports the REAL buildBridgeStations (no mocks) so the command list stays
// pinned to the single source of truth (BF-287 — no over-mock at the boundary).
import { describe, it, expect, afterEach, vi } from 'vitest';
import { buildBridgeStations } from '../stations';
import { buildPaletteCommands, buildCrewPaletteCommands, matchPaletteCommands } from '../paletteCommands';
import { useStore } from '../../../store/useStore';
import type { Agent } from '../../../store/types';

afterEach(() => {
  vi.restoreAllMocks();
});

const STATIONS = () => buildBridgeStations({ dmChannelCount: 4, workItemCount: 7, totalUnread: 3 });

describe('AD-946 buildPaletteCommands — flatten the station registry', () => {
  it('returns the 16 Captain-facing launches with the expected labels', () => {
    const cmds = buildPaletteCommands(STATIONS());
    expect(cmds.length).toBe(16);
    expect(cmds.map((c) => c.label)).toEqual([
      'Ward Room', 'Chats', 'Crew', 'Personnel', 'Metrics',
      'Notebooks', 'Records', 'Explorer', 'Work Board', 'System', "Ship's Locker", 'MCP Servers', 'MCP Apps', 'Workstation', 'Browser', 'Settings',
    ]);
  });

  it('Communications contributes its ACTIONS (Ward Room + Chats), never a communications:expand', () => {
    const cmds = buildPaletteCommands(STATIONS());
    const comms = cmds.filter((c) => c.station === 'Communications');
    expect(comms.map((c) => c.label)).toEqual(['Ward Room', 'Chats']);
    // The onExpand is skipped because the station has actions → no duplicate Ward Room.
    expect(cmds.some((c) => c.id === 'communications:expand')).toBe(false);
    expect(cmds.filter((c) => c.label === 'Ward Room').length).toBe(1);
  });

  it('body-only stations surface their onExpand launch with the onExpandLabel', () => {
    const cmds = buildPaletteCommands(STATIONS());
    const ops = cmds.filter((c) => c.id === 'operations:expand');
    expect(ops.length).toBe(1);
    expect(ops[0].label).toBe('Work Board');
    expect(ops[0].station).toBe('Operations');

    // AD-1001b: Engineering is now action-bearing (System mirror + Ship's
    // Locker), so it surfaces ACTIONS, not an engineering:expand fallback
    // (same treatment as Communications). System is preserved via the mirror
    // action; the Ship's Locker is the new launch. AD-1018 adds MCP Servers;
    // AD-1021 adds Workstation; AD-1024 adds MCP Apps; AD-1052 adds Browser.
    expect(cmds.some((c) => c.id === 'engineering:expand')).toBe(false);
    const eng = cmds.filter((c) => c.station === 'Engineering');
    expect(eng.map((c) => c.label)).toEqual(['System', "Ship's Locker", 'MCP Servers', 'MCP Apps', 'Workstation', 'Browser']);
    expect(eng.find((c) => c.label === 'System')).toBeTruthy();
  });

  it('excludes config panels (forward marker AD-946a)', () => {
    const cmds = buildPaletteCommands(STATIONS());
    // The engineering Environment config + the comms-admin config must NOT appear.
    expect(cmds.some((c) => c.label === 'Environment')).toBe(false);
    expect(cmds.some((c) => c.label === 'Communications')).toBe(false);
  });

  it("the Work Board launch's .run() fires the same store action the Bridge fires", () => {
    const setState = vi.spyOn(useStore, 'setState');
    const cmds = buildPaletteCommands(STATIONS());
    const workBoard = cmds.find((c) => c.label === 'Work Board')!;
    workBoard.run();
    expect(setState).toHaveBeenCalledWith({ mainViewer: 'work' });
  });
});

describe('AD-946 matchPaletteCommands — case-insensitive token-AND substring', () => {
  const cmds = buildPaletteCommands(STATIONS());

  it('single-term matches resolve the right launch', () => {
    expect(matchPaletteCommands('work', cmds).map((c) => c.label)).toEqual(['Work Board', 'Workstation']);
    expect(matchPaletteCommands('ward', cmds).map((c) => c.label)).toEqual(['Ward Room']);
    expect(matchPaletteCommands('settings', cmds).map((c) => c.label)).toEqual(['Settings']);
    expect(matchPaletteCommands('chats', cmds).map((c) => c.label)).toEqual(['Chats']);
  });

  it('multi-term matches AND across the `${station} ${label}` haystack', () => {
    expect(matchPaletteCommands('science records', cmds).map((c) => c.label)).toEqual(['Records']);
  });

  it('AD-946b: empty / whitespace-only query lists ALL commands (a bare ">" shows everything)', () => {
    expect(matchPaletteCommands('', cmds)).toEqual(cmds);
    expect(matchPaletteCommands('   ', cmds)).toEqual(cmds);
    // a fresh array, never the caller's own reference
    expect(matchPaletteCommands('', cmds)).not.toBe(cmds);
  });

  it('a non-matching query returns []', () => {
    expect(matchPaletteCommands('xyzzy', cmds)).toEqual([]);
  });

  it('matching is case-insensitive', () => {
    expect(matchPaletteCommands('WARD', cmds).map((c) => c.label)).toEqual(['Ward Room']);
  });
});

function mkAgent(p: { id: string; callsign: string; isCrew?: boolean }): Agent {
  return {
    id: p.id,
    agentType: 'crew',
    callsign: p.callsign,
    displayName: '',
    pool: 'bridge',
    state: 'active',
    confidence: 1,
    trust: 0.5,
    tier: 'domain',
    isCrew: p.isCrew ?? true,
    position: [0, 0, 0],
  };
}

describe('AD-1308 buildCrewPaletteCommands — the crew as palette entries', () => {
  it('lists only crew agents that have a callsign', () => {
    const cmds = buildCrewPaletteCommands([
      mkAgent({ id: 'a1', callsign: 'Atlas' }),
      mkAgent({ id: 'u1', callsign: 'Utility', isCrew: false }),
      mkAgent({ id: 'n1', callsign: '' }),
    ], vi.fn());
    expect(cmds.map((c) => c.id)).toEqual(['crew-room:a1']);
  });

  it('entries are sorted by callsign and deduplicated by callsign, the first in (callsign, id) order kept', () => {
    const agents = new Map(
      [
        mkAgent({ id: 'z9', callsign: 'Cora' }),
        mkAgent({ id: 'b2', callsign: 'Atlas' }),
        mkAgent({ id: 'a0', callsign: 'Bones' }),
        mkAgent({ id: 'a1', callsign: 'Atlas' }),
      ].map((a): [string, Agent] => [a.id, a]),
    );
    const cmds = buildCrewPaletteCommands(agents.values(), vi.fn());
    expect(cmds.map((c) => c.label)).toEqual(['Atlas', 'Bones', 'Cora']);
    expect(cmds.map((c) => c.id)).toEqual(['crew-room:a1', 'crew-room:a0', 'crew-room:z9']);
  });

  it('entry shape: id crew-room:<agentId>, station Crew, label the callsign', () => {
    const [cmd] = buildCrewPaletteCommands([mkAgent({ id: 'a1', callsign: 'Atlas' })], vi.fn());
    expect(cmd).toMatchObject({ id: 'crew-room:a1', station: 'Crew', label: 'Atlas' });
    expect(typeof cmd.run).toBe('function');
  });

  it("run opens the crew destination with the agent's id", () => {
    const open = vi.fn();
    const [cmd] = buildCrewPaletteCommands([mkAgent({ id: 'a1', callsign: 'Atlas' })], open);
    expect(open).not.toHaveBeenCalled();
    cmd.run();
    expect(open).toHaveBeenCalledTimes(1);
    expect(open).toHaveBeenCalledWith({ kind: 'crew', agentId: 'a1' });
  });

  it('no agents gives an empty list', () => {
    expect(buildCrewPaletteCommands([], vi.fn())).toEqual([]);
    expect(buildCrewPaletteCommands(new Map<string, Agent>().values(), vi.fn())).toEqual([]);
  });

  it("matchPaletteCommands finds a crew entry by 'crew <callsign>' and by the callsign alone", () => {
    const all = [
      ...buildPaletteCommands(STATIONS()),
      ...buildCrewPaletteCommands([mkAgent({ id: 'a1', callsign: 'Atlas' })], vi.fn()),
    ];
    expect(matchPaletteCommands('crew atlas', all).map((c) => c.id)).toEqual(['crew-room:a1']);
    expect(matchPaletteCommands('atlas', all).map((c) => c.id)).toEqual(['crew-room:a1']);
  });
});
