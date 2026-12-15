/**
 * AD-1312 S1b (M2): the Ship's Locker shows holders by callsign, says its holder lists are explicit grants only, and
 * shows a pack list or a pack's components that cannot be read as a failure with Retry, never as "disabled" and never
 * as "Loading" for ever. `fetch` is stubbed per case with `vi.stubGlobal` where a real reader is under test. A case that
 * asserts an absence first shows, on a read that succeeded, that the text it looks for would have been there.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { act, render, screen, cleanup, fireEvent, waitFor, within } from '@testing-library/react';

import { ShipsLockerPanel, fetchPackDetail, fetchPacks, type Catalog, type PackDetail, type PacksInventory } from '../ShipsLockerPanel';
import { useStore } from '../../../store/useStore';
import type { Agent } from '../../../store/types';
import { ResourceReadError } from '../../../utils/resourceState';

const W23 = 'Held by lists explicit grants only, as the ship could read them; access from rank and department is not listed.';
const SUBTITLE = 'Ship-wide capabilities catalog — what the ship can do, and who holds what.';
const PACKS_UNAVAILABLE = 'Capability packs: Unavailable. Retry the request.';
const PACKS_FAILED = 'Capability packs: Request failed. Retry the request.';
const COMPONENTS_FAILED = 'Pack components: Request failed. Retry the request.';
const LOADING_COMPONENTS = 'Loading components…';

function agent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'counselor', callsign, displayName: 'Counselor', pool: 'counselor', state: 'active',
    confidence: 0.8, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

function seededAgents(): Map<string, Agent> {
  return new Map([['ezri', agent('ezri', 'Ezri')], ['kira', agent('kira', 'Kira')], ['nameless', agent('nameless', '')]]);
}

// `held_by` holds agent ids (tools.py:64-91,108,126): explicit grants only.
function catalog(): Catalog {
  return {
    tools: [
      { id: 'file_reader', name: 'File Reader', origin: 'built_in', held_by: ['ezri', 'kira'] },
      { id: 'db_query', name: 'DB Query', origin: 'mcp', held_by: [] },
      { id: 'stranger', name: 'Stranger', origin: 'built_in', held_by: ['ghost', 'nameless'] },
    ],
    skills: [
      { id: 'triage', name: 'Triage', department: 'medical', held_by: ['kira', 'ezri'] },
      { id: 'rare', name: 'Rare', department: 'medical', held_by: [] },
    ],
    mesh_intents: [],
    mcp_servers: [],
    counts: { tools: 3, skills: 2, mesh_intents: 0, mcp_servers: 0 },
  };
}

const DISABLED: PacksInventory = { enabled: false, packs: [], counts: { total: 0, valid: 0, error: 0 } };

function inventory(...names: string[]): PacksInventory {
  return {
    enabled: true,
    counts: { total: names.length, valid: names.length, error: 0 },
    packs: names.map((name) => ({ name, version: '1.0.0', description: `${name} pack`, ok: true, has_hooks: false, has_mcp: false })),
  };
}

function detailOf(name: string, skill: string): PackDetail {
  return { name, skills: [{ name: skill, rel: `skills/${skill}` }], agents: [], has_hooks: false, has_mcp: false, counts: { skills: 1, agents: 0 } };
}

// What the routes send: describe_scan's rows plus the route's own members (scanner.py:107-137; packs.py:57-61), and
// describe_pack_contents plus the pack's path (scanner.py:257-263; packs.py:88).
const PRODUCER_PACKS = {
  enabled: true,
  packs_dir: 'D:/data/packs',
  packs: [
    {
      name: 'dev-tools', version: '1.0.0', description: 'dev utilities', path: 'D:/data/packs/dev-tools',
      skill_paths: ['skills'], agent_paths: ['agents'], has_hooks: true, has_mcp: false, ok: true,
    },
    { name: 'broken', path: 'D:/data/packs/broken', error: 'manifest invalid', ok: false },
  ],
  counts: { total: 2, valid: 1, error: 1 },
};
const PRODUCER_DETAIL = {
  name: 'dev-tools',
  skills: [{ name: 'lint', rel: 'skills/lint' }],
  agents: [{ name: 'reviewer', rel: 'agents/reviewer.md' }],
  has_hooks: true,
  has_mcp: false,
  counts: { skills: 1, agents: 1 },
  path: 'D:/data/packs/dev-tools',
};

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

function stubFetch(answer: () => Response | Promise<Response>) {
  const fetchMock = vi.fn<typeof fetch>(async () => answer());
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function deferred<T>() {
  let resolve: (value: T) => void = () => undefined;
  let reject: (reason: unknown) => void = () => undefined;
  const promise = new Promise<T>((onResolve, onReject) => { resolve = onResolve; reject = onReject; });
  return { promise, resolve, reject };
}

async function failureOf(read: Promise<unknown>): Promise<ResourceReadError> {
  try {
    await read;
  } catch (error) {
    expect(error).toBeInstanceOf(ResourceReadError);
    return error as ResourceReadError;
  }
  throw new Error('the read resolved');
}

// The holders of a catalog row are its last element.
const holdersOf = (testId: string): string | null => screen.getByTestId(testId).lastElementChild?.textContent ?? null;
const panelText = (): string => screen.getByTestId('ships-locker-panel').textContent ?? '';

beforeEach(() => {
  useStore.setState({ shipsLockerOpen: true, agents: seededAgents() });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  useStore.setState({ shipsLockerOpen: false, agents: new Map() });
});

describe('Ship\'s Locker truth (AD-1312 S1b)', () => {
  it('tool and skill holders read as callsigns ("Ezri, Kira"), an unknown id and an empty callsign as the id', async () => {
    render(<ShipsLockerPanel deps={{ fetchCatalog: async () => catalog(), fetchPacks: async () => DISABLED }} />);
    await screen.findByTestId('locker-tool-file_reader');

    expect(holdersOf('locker-tool-file_reader')).toBe('Ezri, Kira');
    expect(holdersOf('locker-skill-triage')).toBe('Kira, Ezri');
    // An id the store does not know, and an agent whose callsign is empty, read as their ids: the ids are on the page
    // when there is no callsign, so their absence above is the callsign taking their place.
    expect(holdersOf('locker-tool-stranger')).toBe('ghost, nameless');
    expect(screen.getByTestId('locker-tool-file_reader').textContent).not.toContain('ezri');
    expect(screen.getByTestId('locker-skill-triage').textContent).not.toContain('kira');
  });

  it('an empty holder list reads "None (explicit grants only)" and never "no explicit grants"', async () => {
    render(<ShipsLockerPanel deps={{ fetchCatalog: async () => catalog(), fetchPacks: async () => DISABLED }} />);
    await screen.findByTestId('locker-tool-db_query');

    expect(holdersOf('locker-tool-db_query')).toBe('None (explicit grants only)');
    expect(holdersOf('locker-skill-rare')).toBe('None (explicit grants only)');
    expect(panelText()).not.toContain('no explicit grants');
    // A row with holders does not read as none.
    expect(holdersOf('locker-tool-file_reader')).not.toContain('None');
  });

  it('the header carries W23', async () => {
    // The catalog and the packs are still pending: the note belongs to the header, not to the rows.
    render(<ShipsLockerPanel deps={{
      fetchCatalog: () => new Promise<never>(() => undefined), fetchPacks: () => new Promise<never>(() => undefined),
    }} />);

    const note = screen.getByTestId('locker-held-by-note');
    expect(note.textContent).toBe(W23);
    const subtitle = screen.getByText(SUBTITLE);
    expect(note.parentElement).toBe(subtitle.parentElement);
    expect(subtitle.compareDocumentPosition(note) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    // AD-1312 S4 (P7, S4-D15): the pending catalog shows ResourceStatus's loading line; ships-locker-loading is removed (4.10).
    expect(screen.getByText('Locker catalog: Loading.')).toBeInTheDocument();
  });

  it('five holders read as three callsigns and "+2"', async () => {
    useStore.setState({ agents: new Map([...seededAgents(), ['spock', agent('spock', 'Spock')]]) });
    const crowded: Catalog = {
      ...catalog(),
      tools: [
        { id: 'crowded', name: 'Crowded', origin: 'built_in', held_by: ['ezri', 'kira', 'spock', 'ghost-1', 'ghost-2'] },
        { id: 'trio', name: 'Trio', origin: 'built_in', held_by: ['ezri', 'kira', 'spock'] },
      ],
      counts: { tools: 2, skills: 2, mesh_intents: 0, mcp_servers: 0 },
    };
    render(<ShipsLockerPanel deps={{ fetchCatalog: async () => crowded, fetchPacks: async () => DISABLED }} />);
    await screen.findByTestId('locker-tool-crowded');

    expect(holdersOf('locker-tool-crowded')).toBe('Ezri, Kira, Spock +2');
    // Three holders are not abbreviated.
    expect(holdersOf('locker-tool-trio')).toBe('Ezri, Kira, Spock');
  });

  it('a fetchPacks rejecting with ResourceReadError(\'unavailable\') shows "Capability packs: Unavailable. Retry the request.", no disabled note and a header "INSTALLED PACKS" with no count; Retry with enabled false then shows the disabled note and "INSTALLED PACKS (0)"', async () => {
    const second = deferred<PacksInventory>();
    const fetchPacksMock = vi.fn<() => Promise<PacksInventory>>()
      .mockRejectedValueOnce(new ResourceReadError('unavailable'))
      .mockImplementationOnce(() => second.promise);
    render(<ShipsLockerPanel deps={{ fetchCatalog: async () => catalog(), fetchPacks: fetchPacksMock }} />);

    // The catalog still renders, and the packs say they could not be read.
    await screen.findByTestId('locker-tool-file_reader');
    expect(await screen.findByText(PACKS_UNAVAILABLE)).toBeInTheDocument();
    expect(screen.getAllByRole('status', { name: 'Capability packs status' })).toHaveLength(1);
    expect(screen.queryByTestId('locker-packs-disabled')).toBeNull();
    expect(screen.queryByTestId('locker-packs-loading')).toBeNull();
    expect(panelText()).toContain('INSTALLED PACKS');
    expect(panelText()).not.toMatch(/INSTALLED PACKS \(/);
    expect(fetchPacksMock).toHaveBeenCalledTimes(1);

    // While the second read is pending, nothing of the failed one stays.
    fireEvent.click(screen.getByRole('button', { name: 'Retry Capability packs' }));
    expect(screen.getByTestId('locker-packs-loading')).toBeInTheDocument();
    expect(screen.queryByText(PACKS_UNAVAILABLE)).toBeNull();
    expect(screen.queryByRole('button', { name: 'Retry Capability packs' })).toBeNull();
    expect(panelText()).not.toMatch(/INSTALLED PACKS \(/);

    await act(async () => { second.resolve(DISABLED); });
    // The disabled note and the count are what a read that succeeded with enabled false shows: the premise of the
    // absences above.
    expect(await screen.findByTestId('locker-packs-disabled')).toBeInTheDocument();
    expect(panelText()).toContain('INSTALLED PACKS (0)');
    expect(fetchPacksMock).toHaveBeenCalledTimes(2);
    expect(screen.queryByText(PACKS_UNAVAILABLE)).toBeNull();
    expect(screen.queryByRole('status', { name: 'Capability packs status' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Retry Capability packs' })).toBeNull();
    // Retry read the packs only.
    expect(screen.getByTestId('locker-tool-file_reader')).toBeInTheDocument();
  });

  it(`fetchPacks with fetch stubbed: a 500 rejects 'failed', a 200 with enabled false resolves, and the call carries a signal`, async () => {
    const fetchMock = stubFetch(() => json(DISABLED));
    await expect(fetchPacks()).resolves.toEqual(DISABLED);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith('/api/packs', expect.objectContaining({ signal: expect.any(AbortSignal) }));
    // An enabled inventory as the route builds it, with the members the panel does not read, is a body like any other;
    // a pack that did not parse has no version, description or component flags.
    stubFetch(() => json(PRODUCER_PACKS));
    await expect(fetchPacks()).resolves.toEqual(PRODUCER_PACKS);

    stubFetch(() => json({ detail: 'boom' }, 500));
    expect((await failureOf(fetchPacks())).status).toBe('failed');
    stubFetch(() => json({ detail: 'Packs unavailable' }, 503));
    expect((await failureOf(fetchPacks())).status).toBe('unavailable');
  });

  it(`fetchPacks rejects 'failed' for packs [null]; the panel shows the failure and does not throw, and fetchPackDetail rejects 'failed' for a component that is null and for one whose rel is not a string`, async () => {
    // Premise: the same body without the malformed member is read and shown.
    stubFetch(() => json(PRODUCER_PACKS));
    render(<ShipsLockerPanel deps={{ fetchCatalog: async () => catalog() }} />);
    await screen.findByTestId('locker-pack-dev-tools');
    expect(panelText()).toContain('INSTALLED PACKS (2)');
    cleanup();

    const malformed: Array<[string, unknown]> = [
      ['packs [null]', { ...PRODUCER_PACKS, packs: [null] }],
      ['a pack whose ok is not a boolean', { ...PRODUCER_PACKS, packs: [{ name: 'x', ok: 'yes' }] }],
      ['a pack whose name is not a string', { ...PRODUCER_PACKS, packs: [{ name: 7, ok: true }] }],
      ['counts as text', { ...PRODUCER_PACKS, counts: { total: '2', valid: 1, error: 1 } }],
      ['enabled as text', { ...PRODUCER_PACKS, enabled: 'yes' }],
    ];
    for (const [member, body] of malformed) {
      stubFetch(() => json(body));
      expect((await failureOf(fetchPacks())).status, member).toBe('failed');

      // The panel reads through the same reader: a render that threw would have taken the panel with it.
      render(<ShipsLockerPanel deps={{ fetchCatalog: async () => catalog() }} />);
      expect(await screen.findByText(PACKS_FAILED), member).toBeInTheDocument();
      expect(screen.getByTestId('locker-tool-file_reader'), member).toBeInTheDocument();
      expect(screen.queryByTestId('locker-packs-disabled'), member).toBeNull();
      expect(panelText(), member).not.toMatch(/INSTALLED PACKS \(/);
      expect(screen.getByRole('button', { name: 'Retry Capability packs' }), member).toBeInTheDocument();
      cleanup();
    }

    // The detail reader answers 200 with a malformed member: a good body resolves first, so the probe can see an answer.
    stubFetch(() => json(PRODUCER_DETAIL));
    await expect(fetchPackDetail('dev-tools')).resolves.toEqual(PRODUCER_DETAIL);
    const malformedDetail: Array<[string, unknown]> = [
      ['skills [null]', { ...PRODUCER_DETAIL, skills: [null] }],
      ['an agent whose rel is not a string', { ...PRODUCER_DETAIL, agents: [{ name: 'a', rel: 7 }] }],
    ];
    for (const [member, body] of malformedDetail) {
      const fetchMock = stubFetch(() => json(body));
      expect((await failureOf(fetchPackDetail('dev-tools'))).status, member).toBe('failed');
      expect(fetchMock, member).toHaveBeenCalledTimes(1);
    }
  });

  it('a pack-detail read that fails shows "Pack components: Request failed. Retry the request." instead of "Loading components…", and Retry Pack components loads them, and so is a 200 body that names another pack', async () => {
    // The real detail reader, with fetch stubbed: the first read is held until the case lets it answer.
    const first = deferred<Response>();
    let reads = 0;
    const fetchMock = stubFetch(() => (++reads === 1 ? first.promise : json(PRODUCER_DETAIL)));
    render(<ShipsLockerPanel deps={{ fetchCatalog: async () => catalog(), fetchPacks: async () => inventory('dev-tools') }} />);
    fireEvent.click(await screen.findByTestId('locker-pack-expand-dev-tools'));

    // While the read is pending the row says so, and nothing says it failed.
    const detail = screen.getByTestId('locker-pack-detail-dev-tools');
    expect(detail.textContent).toContain(LOADING_COMPONENTS);
    expect(detail.textContent).not.toContain('Pack components:');
    expect(fetchMock).toHaveBeenCalledWith('/api/packs/dev-tools', expect.objectContaining({ signal: expect.any(AbortSignal) }));

    // The route answers 404 when the pack is disabled, missing or invalid (packs.py:77,84,87).
    await act(async () => { first.resolve(json({ detail: 'pack not found: dev-tools' }, 404)); });
    expect(await within(detail).findByText(COMPONENTS_FAILED)).toBeInTheDocument();
    expect(detail.textContent).not.toContain(LOADING_COMPONENTS);
    expect(detail.textContent).not.toContain('No declared components');

    fireEvent.click(within(detail).getByRole('button', { name: 'Retry Pack components' }));
    await waitFor(() => expect(detail.textContent).toContain('skills: lint'));

    expect(detail.textContent).toContain('agents: reviewer');
    expect(detail.textContent).not.toContain('Pack components:');
    expect(within(detail).queryByRole('button', { name: 'Retry Pack components' })).toBeNull();
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock).toHaveBeenLastCalledWith('/api/packs/dev-tools', expect.objectContaining({ signal: expect.any(AbortSignal) }));
    cleanup();

    // A 200 body that names another pack is no answer for the expanded one (the producer reads the manifest twice).
    let answers = 0;
    const foreign = stubFetch(() => json(++answers === 1 ? { ...PRODUCER_DETAIL, name: 'other-pack', skills: [{ name: 'foreign-skill', rel: 'skills/foreign-skill' }] } : PRODUCER_DETAIL));
    render(<ShipsLockerPanel deps={{ fetchCatalog: async () => catalog(), fetchPacks: async () => inventory('dev-tools') }} />);
    fireEvent.click(await screen.findByTestId('locker-pack-expand-dev-tools'));
    const named = screen.getByTestId('locker-pack-detail-dev-tools');
    expect(await within(named).findByText(COMPONENTS_FAILED)).toBeInTheDocument();
    expect(foreign).toHaveBeenCalledTimes(1);
    expect(named.textContent).not.toContain('foreign-skill');
    expect(panelText()).not.toContain('foreign-skill');
    expect(named.textContent).not.toContain(LOADING_COMPONENTS);

    fireEvent.click(within(named).getByRole('button', { name: 'Retry Pack components' }));
    await waitFor(() => expect(named.textContent).toContain('skills: lint'));
    expect(foreign).toHaveBeenCalledTimes(2);
    expect(named.textContent).not.toContain('Pack components:');
    expect(panelText()).not.toContain('foreign-skill');
  });

  it('a pack-detail answer for a pack that is no longer expanded never shows under the expanded one', async () => {
    interface Read { name: string; answer: () => void; fail: (reason: unknown) => void }
    const reads: Read[] = [];
    const fetchPackDetail = vi.fn((name: string) => {
      const read = deferred<PackDetail>();
      reads.push({ name, answer: () => read.resolve(detailOf(name, `${name}-skill`)), fail: read.reject });
      return read.promise;
    });
    render(<ShipsLockerPanel deps={{
      fetchCatalog: async () => catalog(), fetchPacks: async () => inventory('alpha-pack', 'beta-pack'), fetchPackDetail,
    }} />);
    const toggle = async (name: string) => { fireEvent.click(await screen.findByTestId(`locker-pack-expand-${name}`)); };
    const detailText = (name: string): string | null => screen.queryByTestId(`locker-pack-detail-${name}`)?.textContent ?? null;
    const answer = async (read: Read) => { await act(async () => { read.answer(); }); };

    // Another pack is expanded before the first one answers.
    await toggle('alpha-pack');
    await toggle('beta-pack');
    expect(reads.map((read) => read.name)).toEqual(['alpha-pack', 'beta-pack']);
    expect(detailText('alpha-pack')).toBeNull();
    expect(detailText('beta-pack')).toContain(LOADING_COMPONENTS);

    await answer(reads[0]);
    expect(detailText('beta-pack')).toContain(LOADING_COMPONENTS);
    expect(panelText()).not.toContain('alpha-pack-skill');
    // Beta's own answer is what shows under beta: the text of an answer that belongs does show.
    await answer(reads[1]);
    expect(detailText('beta-pack')).toContain('skills: beta-pack-skill');
    expect(panelText()).not.toContain('alpha-pack-skill');

    // The late answer arrives after the expanded pack's own answer is on screen: it replaces nothing.
    await toggle('beta-pack');
    await toggle('alpha-pack');
    await toggle('beta-pack');
    expect(reads.map((read) => read.name).slice(2)).toEqual(['alpha-pack', 'beta-pack']);
    await answer(reads[3]);
    expect(detailText('beta-pack')).toContain('skills: beta-pack-skill');
    await answer(reads[2]);
    expect(detailText('beta-pack')).toContain('skills: beta-pack-skill');
    expect(detailText('beta-pack')).not.toContain(LOADING_COMPONENTS);
    expect(panelText()).not.toContain('alpha-pack-skill');

    // A collapsed pack shows nothing when its answer arrives, and a later expansion of it does not start from that answer.
    await toggle('beta-pack');
    await toggle('alpha-pack');
    await toggle('alpha-pack');
    expect(detailText('alpha-pack')).toBeNull();
    await answer(reads[4]);
    expect(screen.queryByTestId('locker-pack-detail-alpha-pack')).toBeNull();
    expect(panelText()).not.toContain('alpha-pack-skill');
    await toggle('alpha-pack');
    expect(reads).toHaveLength(6);
    expect(detailText('alpha-pack')).toContain(LOADING_COMPONENTS);
    expect(detailText('alpha-pack')).not.toContain('alpha-pack-skill');
    await answer(reads[5]);
    expect(detailText('alpha-pack')).toContain('skills: alpha-pack-skill');

    // The same pack, expanded again: a failure from the read it superseded does not replace the answer of the current one.
    await toggle('alpha-pack');
    await toggle('alpha-pack');
    await toggle('alpha-pack');
    await toggle('alpha-pack');
    expect(reads).toHaveLength(8);
    await answer(reads[7]);
    expect(detailText('alpha-pack')).toContain('skills: alpha-pack-skill');
    await act(async () => { reads[6].fail(new ResourceReadError('failed')); });
    expect(detailText('alpha-pack')).toContain('skills: alpha-pack-skill');
    expect(detailText('alpha-pack')).not.toContain('Pack components:');
    expect(screen.queryByRole('button', { name: 'Retry Pack components' })).toBeNull();
  });

  it('a packs answer for a read the panel closed never lands on the read after it reopens, whether it resolves or is rejected', async () => {
    const outcomes: Array<[string, (first: ReturnType<typeof deferred<PacksInventory>>) => void]> = [
      ['resolved', (first) => first.resolve(inventory('stale-pack'))],
      ['rejected', (first) => first.reject(new ResourceReadError('failed'))],
    ];
    for (const [outcome, settleFirst] of outcomes) {
      const reads: Array<ReturnType<typeof deferred<PacksInventory>>> = [];
      const fetchPacksMock = vi.fn<() => Promise<PacksInventory>>(() => {
        const read = deferred<PacksInventory>();
        reads.push(read);
        return read.promise;
      });
      render(<ShipsLockerPanel deps={{ fetchCatalog: async () => catalog(), fetchPacks: fetchPacksMock }} />);
      await screen.findByTestId('locker-tool-file_reader');
      // Premise: the first read is in flight and the panel says so.
      expect(reads, outcome).toHaveLength(1);
      expect(screen.getByTestId('locker-packs-loading'), outcome).toBeInTheDocument();

      act(() => { useStore.setState({ shipsLockerOpen: false }); });
      expect(screen.queryByTestId('ships-locker-panel'), outcome).toBeNull();
      act(() => { useStore.setState({ shipsLockerOpen: true }); });
      await screen.findByTestId('locker-tool-file_reader');
      await waitFor(() => expect(reads, outcome).toHaveLength(2));
      expect(screen.getByTestId('locker-packs-loading'), outcome).toBeInTheDocument();

      await act(async () => { settleFirst(reads[0]); });
      // The first read was closed: its answer is neither a list nor a failure for the read now pending.
      expect(screen.getByTestId('locker-packs-loading'), outcome).toBeInTheDocument();
      expect(screen.queryByTestId('locker-pack-stale-pack'), outcome).toBeNull();
      expect(screen.queryByText(PACKS_FAILED), outcome).toBeNull();
      expect(screen.queryByRole('button', { name: 'Retry Capability packs' }), outcome).toBeNull();

      await act(async () => { reads[1].resolve(inventory('fresh-pack')); });
      expect(await screen.findByTestId('locker-pack-fresh-pack'), outcome).toBeInTheDocument();
      expect(screen.queryByTestId('locker-packs-loading'), outcome).toBeNull();
      expect(screen.queryByTestId('locker-pack-stale-pack'), outcome).toBeNull();
      expect(fetchPacksMock, outcome).toHaveBeenCalledTimes(2);
      cleanup();
    }
  });
});
