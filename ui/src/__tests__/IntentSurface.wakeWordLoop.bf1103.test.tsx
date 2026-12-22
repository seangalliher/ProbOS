// BF-1103 (#2034 F260): the main chat's wake-word loop starts and stops on the toggle only. The store's replacements of
// its agents Map hand the running loop the agents' wake phrases and restart nothing.
// The real store and its event handler; the wake-word module mocked, recording the calls IntentSurface makes.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, cleanup, act } from '@testing-library/react';

import { useStore } from '../store/useStore';
import type { WSEvent } from '../store/types';

const loop = vi.hoisted(() => ({
  calls: [] as string[],
  triggers: [] as Array<ReadonlyArray<{ callsign: string; phrase: string }>>,
}));

vi.mock('../audio/wakeWord', () => ({
  startWakeWordLoop: () => {
    loop.calls.push('start');
    return Promise.resolve();
  },
  stopWakeWordLoop: () => {
    loop.calls.push('stop');
  },
  setWakeWordAgentTriggers: (triggers: ReadonlyArray<{ callsign: string; phrase: string }>) => {
    loop.calls.push('set');
    loop.triggers.push(triggers);
  },
  getWakeWordState: () => 'off',
  onWakeWordState: () => () => {},
  getMicPermissionState: () => 'pending',
  onMicPermissionState: () => () => {},
  _cancelCurrentCapture: () => {},
}));

import { IntentSurface } from '../components/IntentSurface';

const GENERATION = 'b'.repeat(32);
let nextSequence = 0;

/** A live frame in the shape the store's handler accepts (useStore.test.ts:12-19). */
function frame(type: string, data: Record<string, unknown>): WSEvent {
  return { type, data, timestamp: Date.now() / 1000, stream: { generation: GENERATION, sequence: nextSequence++ } };
}

function makeAgent(wakePhrase: string) {
  return {
    id: 'e1',
    agentType: 'ezri',
    callsign: 'ezri',
    displayName: 'ezri role',
    pool: 'ezri',
    state: 'active' as const,
    confidence: 0.8,
    trust: 0.7,
    tier: 'domain' as const,
    isCrew: true,
    position: [0, 0, 0] as [number, number, number],
    voice_profile: { wake_phrase: wakePhrase },
  };
}

function count(name: string): number {
  return loop.calls.filter((call) => call === name).length;
}

describe('BF-1103 the main chat\'s wake-word loop and the store\'s agents Map', () => {
  beforeEach(() => {
    loop.calls.length = 0;
    loop.triggers.length = 0;
    nextSequence = 0;
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 404, json: async () => ({}) })));
    // The live authority every later frame is checked against (useStore.ts:3335-3367).
    useStore.getState().handleEvent(frame('state_snapshot', {
      agents: [], connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0,
    }));
    useStore.setState({
      chatHistory: [],
      activeDag: [],
      pendingRequests: 0,
      wakeWordEnabled: true,
      agents: new Map([['e1', makeAgent('Hello Ezri') as any]]),
    });
  });
  afterEach(() => {
    cleanup();
    useStore.setState({ wakeWordEnabled: false, agents: new Map() });
    vi.unstubAllGlobals();
  });

  it('IS-R1: agent_state, trust_update and node_start replace the agents Map and leave the running loop alone (#2034 F260)', async () => {
    render(<IntentSurface />);
    await act(async () => {});
    expect(count('start')).toBe(1);
    const events = [
      frame('agent_state', { agent_id: 'e1', pool: 'ezri', state: 'active', confidence: 0.9, trust: 0.75 }),
      frame('trust_update', { agent_id: 'e1', new_score: 0.8, success: true }),
      frame('node_start', { agent_id: 'e1', intent: 'status_report', node_id: 'n1' }),
    ];
    for (const event of events) {
      const before = useStore.getState().agents;
      act(() => { useStore.getState().handleEvent(event); });
      // Premise: the store replaced its agents Map (useStore.ts:3647, :3685, :3744).
      expect(useStore.getState().agents).not.toBe(before);
    }
    // On the base: each replacement stopped and started the loop.
    expect(count('start')).toBe(1);
    expect(count('stop')).toBe(0);
  });

  it('IS-K1: turning the toggle on starts the loop once and then hands it the agents\' wake phrases (#2034 F260)', async () => {
    useStore.setState({ wakeWordEnabled: false });
    render(<IntentSurface />);
    await act(async () => {});
    // Premise: with the toggle off, the surface starts and stops nothing.
    expect(count('start')).toBe(0);
    expect(count('stop')).toBe(0);
    act(() => { useStore.setState({ wakeWordEnabled: true }); });
    await act(async () => {});
    // On the base: the list rides on the start's options and the setter is never called.
    expect(loop.calls.slice(0, 2)).toEqual(['start', 'set']);
    expect(count('start')).toBe(1);
    expect(loop.triggers[loop.triggers.length - 1]).toEqual([{ callsign: 'ezri', phrase: 'Hello Ezri' }]);
  });

  it('IS-K2: a changed wake phrase reaches the running loop without a restart (#2034 F260)', async () => {
    render(<IntentSurface />);
    await act(async () => {});
    // Premise: the loop runs.
    expect(count('start')).toBe(1);
    const before = useStore.getState().agents;
    act(() => {
      useStore.setState((s) => {
        const agents = new Map(s.agents);
        agents.set('e1', { ...agents.get('e1')!, voice_profile: { wake_phrase: 'Ezri listen' } });
        return { agents };
      });
    });
    // Premise: the store replaced its agents Map, and the new Map carries the new phrase.
    expect(useStore.getState().agents).not.toBe(before);
    expect(useStore.getState().agents.get('e1')?.voice_profile?.wake_phrase).toBe('Ezri listen');
    // On the base: the loop restarts with the new options and no setter call is recorded.
    expect(loop.triggers[loop.triggers.length - 1]).toEqual([{ callsign: 'ezri', phrase: 'Ezri listen' }]);
    expect(count('start')).toBe(1);
    expect(count('stop')).toBe(0);
  });

  it('IS-G1: turning the toggle off stops the loop once, and a later replacement of the Map hands it nothing', async () => {
    render(<IntentSurface />);
    await act(async () => {});
    // Premise: the loop runs.
    expect(count('start')).toBe(1);
    const sets = count('set');
    act(() => { useStore.setState({ wakeWordEnabled: false }); });
    expect(count('stop')).toBe(1);
    expect(count('set')).toBe(sets); // turning the toggle off hands the loop nothing
    const before = useStore.getState().agents;
    act(() => { useStore.getState().handleEvent(frame('trust_update', { agent_id: 'e1', new_score: 0.6, success: false })); });
    // Premise: the frame replaced the agents Map (useStore.ts:3685).
    expect(useStore.getState().agents).not.toBe(before);
    expect(count('set')).toBe(sets);
    expect(count('start')).toBe(1);
  });
});
