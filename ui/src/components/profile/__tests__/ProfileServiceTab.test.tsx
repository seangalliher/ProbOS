// AD-1000c + AD-1002: ProfileServiceTab — the per-agent Service Configuration
// tab. Hosts the CapabilityPanel (Tools / Skills / Capabilities) + the read-only
// Instructions + Model sections. The older cases use the deps passthrough: their
// fetchToolAccess, fetchCapabilities and fetchInstructions are injected, and no
// global fetch is mocked. HXI #3 (no emoji) is asserted.
// The BF-1214 describe passes in its own three readers of those names. They record
// each read, and every instructions read is held until the case or its afterEach
// settles it. Its global `fetch` is a stub that none of the readers calls: it records
// and rejects any request that the readers do not cover.
import { describe, it, expect, afterEach, beforeEach, vi } from 'vitest';
import { act, render, screen, cleanup, waitFor } from '@testing-library/react';
import { ProfileServiceTab, type AgentInstructions } from '../ProfileServiceTab';

afterEach(cleanup);

const EMOJI = /\p{Extended_Pictographic}/u;

function caps() {
  return {
    tools: [{ id: 'file_reader', name: 'File Reader', granted: true, source: 'role_default', origin: 'built_in' }],
    skills: [{ id: 'summarize', name: 'Summarize', granted: true, source: 'grant' }],
    mesh_intents: [
      { id: 'run_python', name: 'run_python', description: 'Run a script', requires_consensus: true, tier: 'core', origin: 'built_in', reachable: true },
    ],
  };
}

function instr(): AgentInstructions {
  return {
    agent_type: 'diagnostician',
    department: 'medical',
    instructions: { present: true, char_count: 120, preview: 'You are the diagnostician.' },
    standing_order_tiers: [
      { tier: 'federation', source_file: 'federation.md', present: true, char_count: 800 },
      { tier: 'ship', source_file: 'ship.md', present: true, char_count: 400 },
      { tier: 'department', source_file: 'medical.md', present: true, char_count: 300 },
      { tier: 'agent', source_file: 'diagnostician.md', present: false, char_count: 0 },
    ],
    model: { resolved_tier: 'deep', available_tiers: ['fast', 'standard', 'deep'], note: 'Configured in Settings -> LLM Tiers.' },
  };
}

function deps() {
  return {
    fetchCapabilities: vi.fn(async () => caps()),
    fetchInstructions: vi.fn(async () => instr()),
    // AD-1312 S1a (P4): the tab now reads tool access too; the fetcher keeps this file hermetic.
    fetchToolAccess: vi.fn(async () => ['file_reader']),
  };
}

describe('AD-1000c ProfileServiceTab', () => {
  it('renders the Service Configuration heading + the capability panel', async () => {
    render(<ProfileServiceTab agentId="ezri" deps={deps()} />);
    expect(screen.getByTestId('profile-service-tab').textContent).toContain('SERVICE CONFIGURATION');
    await waitFor(() => expect(screen.getByTestId('capability-panel')).toBeTruthy());
    const panel = screen.getByTestId('capability-panel');
    // AD-1312 S1a (P4): the tab is in inspect mode, whose tools heading says what the list is (W13).
    expect(panel.textContent).toContain('EXPLICIT TOOL GRANTS AND RESTRICTIONS (1)');
    expect(panel.textContent).toContain('SKILLS (1)');
    // AD-1006: the single fixture intent carries no served flag -> CAN REQUEST.
    expect(panel.textContent).toContain('CAPABILITIES — CAN REQUEST (1)');
  });

  it('forwards the agentId to the capability fetch', async () => {
    const d = deps();
    render(<ProfileServiceTab agentId="yeo" deps={d} />);
    await waitFor(() => expect(d.fetchCapabilities).toHaveBeenCalledWith('yeo'));
  });

  it('uses NO emoji (HXI #3)', async () => {
    const { container } = render(<ProfileServiceTab agentId="ezri" deps={deps()} />);
    await waitFor(() => screen.getByTestId('capability-panel'));
    await waitFor(() => screen.getByTestId('instructions-section'));
    expect(EMOJI.test(container.textContent ?? '')).toBe(false);
  });
});

describe('AD-1002 Instructions + Model sections', () => {
  it('renders the four standing-order tiers with char counts', async () => {
    render(<ProfileServiceTab agentId="bones" deps={deps()} />);
    await waitFor(() => screen.getByTestId('instructions-section'));
    const sec = screen.getByTestId('instructions-section');
    expect(sec.textContent).toContain('INSTRUCTIONS');
    expect(screen.getByTestId('instr-tier-federation').textContent).toContain('800 chars');
    expect(screen.getByTestId('instr-tier-ship')).toBeTruthy();
    expect(screen.getByTestId('instr-tier-department').textContent).toContain('medical.md');
    // absent personal tier shows "none"
    expect(screen.getByTestId('instr-tier-agent').textContent).toContain('none');
  });

  it('renders the resolved model tier + available tiers', async () => {
    render(<ProfileServiceTab agentId="bones" deps={deps()} />);
    await waitFor(() => screen.getByTestId('model-resolved'));
    expect(screen.getByTestId('model-resolved').textContent).toContain('deep');
    const sec = screen.getByTestId('instructions-section');
    expect(sec.textContent).toContain('MODEL');
    expect(sec.textContent).toContain('fast · standard · deep');
  });

  it('forwards agentId to the instructions fetch', async () => {
    const d = deps();
    render(<ProfileServiceTab agentId="bones" deps={d} />);
    await waitFor(() => expect(d.fetchInstructions).toHaveBeenCalledWith('bones'));
  });

  it('shows an error state when the instructions fetch fails', async () => {
    const d = { ...deps(), fetchInstructions: vi.fn(async () => { throw new Error('boom'); }) };
    render(<ProfileServiceTab agentId="bones" deps={d} />);
    await waitFor(() => expect(screen.getByTestId('instructions-error')).toBeTruthy());
  });
});

describe('the instructions shown are those of the crew member on screen (BF-1214)', () => {
  const LOADING = 'Loading…';
  const FAILED = 'Instructions unavailable.';
  const TIER: Record<string, string> = { kirk: 'deep', spock: 'fast' };

  /** One crew member's answer: the file of his personal orders and the model tier tell whose it is. */
  const answerOf = (id: string): AgentInstructions => {
    const base = instr();
    return {
      ...base,
      agent_type: id,
      standing_order_tiers: [
        ...base.standing_order_tiers.slice(0, 3),
        { tier: 'agent', source_file: `${id}.md`, present: true, char_count: 7 },
      ],
      model: { ...base.model, resolved_tier: TIER[id] },
    };
  };
  const textOf = (id: string): string => `Personal7 chars${id}.md Tier${TIER[id]}`;

  /** What the section shows: its loading line, its error line, or the personal orders and the model tier. */
  const shown = (): string => {
    const line = screen.queryByTestId('instructions-loading') ?? screen.queryByTestId('instructions-error');
    if (line) return line.textContent ?? '';
    return `${screen.getByTestId('instr-tier-agent').textContent} ${screen.getByTestId('model-resolved').textContent}`;
  };

  let reads: string[];
  let held: Array<{ id: string; resolve: (value: AgentInstructions) => void; reject: (reason: Error) => void }>;
  const readsOf = (id: string): string[] => [`tools ${id}`, `capabilities ${id}`, `instructions ${id}`];

  const answer = (id: string): Promise<void> => act(async () => {
    for (const read of held) if (read.id === id) read.resolve(answerOf(id));
  });
  const fail = (id: string): Promise<void> => act(async () => {
    for (const read of held) if (read.id === id) read.reject(new Error('instructions fetch failed: 404'));
  });

  beforeEach(() => {
    reads = [];
    held = [];
    vi.stubGlobal('fetch', async (input: unknown): Promise<Response> => {
      reads.push(`fetch ${String(input)}`);
      throw new Error('Not expected');
    });
  });
  // Settles every read that a case left open, also when one of its assertions threw.
  afterEach(async () => {
    await act(async () => { for (const read of held) read.resolve(answerOf(read.id)); });
    vi.unstubAllGlobals();
  });

  /** Opens the tab for kirk, with his instructions read still held. Gives what shows a crew member in the same tab. */
  async function open(): Promise<(id: string) => Promise<void>> {
    const readers = {
      fetchToolAccess: async (id: string) => { reads.push(`tools ${id}`); return ['file_reader']; },
      fetchCapabilities: async (id: string) => { reads.push(`capabilities ${id}`); return caps(); },
      fetchInstructions: (id: string) => {
        reads.push(`instructions ${id}`);
        return new Promise<AgentInstructions>((resolve, reject) => { held.push({ id, resolve, reject }); });
      },
    };
    const view = render(<ProfileServiceTab agentId="kirk" deps={readers} />);
    await act(async () => {});
    expect(shown(), "premise: kirk's read runs").toBe(LOADING);
    expect(reads, 'premise: one read of each kind').toEqual(readsOf('kirk'));
    return async (id) => {
      view.rerender(<ProfileServiceTab agentId={id} deps={readers} />);
      await act(async () => {});
    };
  }

  it('I-1 while the new read runs, the section says that it loads, and the tab is the same element', async () => {
    const show = await open();
    await answer('kirk');
    expect(shown(), "premise: kirk's text is on screen").toBe(textOf('kirk'));
    const tab = screen.getByTestId('profile-service-tab');

    await show('spock');
    expect(shown()).toBe(LOADING);
    expect(tab.isConnected, 'the tab was not rebuilt').toBe(true);

    await answer('spock');
    expect(shown()).toBe(textOf('spock'));
    expect(reads).toEqual([...readsOf('kirk'), ...readsOf('spock')]);
  });

  it.each<[string, (id: string) => Promise<void>, boolean]>([
    ['answers last', answer, true],
    ['fails last', fail, true],
    ['answers first', answer, false],
    ['fails first', fail, false],
  ])('I-2 the earlier read %s: it changes nothing', async (_label, settle, last) => {
    const show = await open();
    await show('spock');
    expect(shown(), 'premise: no text yet').toBe(LOADING);
    expect(reads, 'premise: both reads run').toEqual([...readsOf('kirk'), ...readsOf('spock')]);
    if (last) {
      await answer('spock');
      expect(shown(), "premise: spock's text is on screen").toBe(textOf('spock'));
    }

    await settle('kirk');
    expect(shown()).toBe(last ? textOf('spock') : LOADING);

    await answer('spock');
    expect(shown()).toBe(textOf('spock'));
    expect(reads).toEqual([...readsOf('kirk'), ...readsOf('spock')]);
  });

  it('I-3 the error of one crew member does not stay for the next', async () => {
    const show = await open();
    await fail('kirk');
    expect(shown(), "premise: kirk's error is on screen").toBe(FAILED);

    await show('spock');
    expect(shown()).toBe(LOADING);
    await answer('spock');
    expect(shown()).toBe(textOf('spock'));
    expect(reads).toEqual([...readsOf('kirk'), ...readsOf('spock')]);
  });

  it('I-4 the same crew member again reads nothing and keeps the text', async () => {
    const show = await open();
    await answer('kirk');
    expect(shown(), "premise: kirk's text is on screen").toBe(textOf('kirk'));

    await show('kirk');
    expect(shown()).toBe(textOf('kirk'));
    expect(reads).toEqual(readsOf('kirk'));
  });
});
