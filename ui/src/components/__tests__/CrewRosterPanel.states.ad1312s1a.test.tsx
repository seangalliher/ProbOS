/**
 * AD-1312 S1a (S1a-D4, S1a-D5, S1a-D7): the crew roster says what it could not read. The real CrewRosterPanel and the real
 * store, with `fetch` stubbed per case (no network): the manifest and presence reads run through the store's own actions. Each
 * case asserts its premise (the request was made, a pending read is still pending, the fixture holds the entry it excludes)
 * before an absence means anything. Every store field a case sets and every global it stubs is put back after each case, and a
 * manifest read a case left in flight is aborted.
 */
import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import CrewRosterPanel from '../CrewRosterPanel';
import { useStore } from '../../store/useStore';
import type { CrewManifestEntry } from '../../store/types';
import { idleResource } from '../../utils/resourceState';

const MANIFEST_URL = '/api/ontology/crew-manifest';
const PRESENCE_URL = '/api/crew/presence';
const W3 = 'No crew listed. Crew without a billet are listed in Personnel.';
const UNAVAILABLE = 'Crew list: Unavailable. Retry the request.';

type Handler = () => Promise<Response>;

const jsonResponse = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });
const reply = (body: unknown, status = 200): Promise<Response> => Promise.resolve(jsonResponse(body, status));

function deferred(): { promise: Promise<Response>; resolve: (response: Response) => void } {
  let resolve!: (response: Response) => void;
  const promise = new Promise<Response>((r) => { resolve = r; });
  return { promise, resolve };
}

/** One prepared answer per request, in order. A request with no answer left rejects, which the roster reads as unavailable. */
function stubFetch(routes: { manifest?: Handler[]; presence?: Handler[] }) {
  const queues: Record<string, Handler[]> = {
    [MANIFEST_URL]: [...(routes.manifest ?? [])],
    [PRESENCE_URL]: [...(routes.presence ?? [])],
  };
  const fetchMock = vi.fn((input: RequestInfo | URL, _init?: RequestInit): Promise<Response> => {
    const next = queues[String(input)]?.shift();
    return next ? next() : Promise.reject(new Error(`no response prepared for ${String(input)}`));
  });
  vi.stubGlobal('fetch', fetchMock);
  return { requests: (url: string) => fetchMock.mock.calls.filter(([input]) => String(input) === url) };
}

/** A manifest entry as the route sends it: no trust_score unless the case gives one. */
const wire = (agentId: string, callsign: string, fields: Record<string, unknown> = {}): Record<string, unknown> => ({
  agent_id: agentId, agent_type: callsign.toLowerCase(), callsign, department: 'engineering', post: 'engineer', rank: 'ensign', ...fields,
});

const member = (agentId: string, callsign: string): CrewManifestEntry => ({
  agentId, agentType: callsign.toLowerCase(), callsign, department: 'engineering', post: 'engineer', rank: 'ensign', trustScore: null,
});

// The store types its opener as returning nothing; at run time it returns the read, which a case awaits.
const openManifest = (): Promise<void> => Promise.resolve(useStore.getState().openCrewManifest());

const row = (callsign: string): HTMLElement => screen.getByRole('button', { name: new RegExp(callsign) });
const statusText = (label: string): string | null => screen.getByRole('status', { name: `${label} status` }).textContent;
const availabilityRegion = (): HTMLElement | null => screen.queryByRole('status', { name: 'Availability status' });
const dotStates = (): Array<string | null> => screen.getAllByTestId('presence-dot').map((dot) => dot.getAttribute('data-presence'));

/** Opens the roster and waits for its own presence read, so what a case does next involves the one read it is about. */
async function mountRoster(manifest: CrewManifestEntry[] | null = null): Promise<void> {
  useStore.setState({ crewManifestOpen: true, crewManifest: manifest });
  render(<CrewRosterPanel />);
  await waitFor(() => expect(useStore.getState().presenceResource.status).toBe('ready'));
}

afterEach(() => {
  cleanup();
  useStore.getState().closeCrewManifest();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  useStore.setState({
    crewManifest: null,
    crewManifestOpen: false,
    crewManifestResource: idleResource(),
    presence: {},
    presenceResource: idleResource(),
    workItems: null,
  });
});

describe('the crew roster when a read does not answer (AD-1312 S1a)', () => {
  it('a 503 manifest read shows "Crew list: Unavailable. Retry the request." and never "Loading..."; Retry reads again and a 200 then lists the crew', async () => {
    const first = deferred();
    const { requests } = stubFetch({
      manifest: [() => first.promise, () => reply({ manifest: [wire('alpha', 'Alpha'), wire('medic', 'Medic', { department: 'medical' })] })],
      presence: [() => reply({ presence: {} })],
    });
    const user = userEvent.setup();
    await mountRoster();

    // Nothing has been read: the list area is empty, not "Loading...".
    expect(useStore.getState().crewManifest).toBeNull();
    expect(screen.queryByText(/Loading\.\.\./)).toBeNull();
    expect(screen.queryByRole('status', { name: 'Crew list status' })).toBeNull();

    let read!: Promise<void>;
    act(() => { read = openManifest(); });
    // Premise: the read was made and is still waiting, and the roster says so: this harness can show a status.
    expect(requests(MANIFEST_URL)).toHaveLength(1);
    expect(statusText('Crew list')).toBe('Crew list: Loading.');
    expect(screen.queryByText(/Loading\.\.\./)).toBeNull();

    await act(async () => {
      first.resolve(jsonResponse({ detail: 'ontology unavailable' }, 503));
      await read;
    });
    expect(statusText('Crew list')).toBe(UNAVAILABLE);
    expect(screen.queryByText(/Loading\.\.\./)).toBeNull();
    expect(useStore.getState().crewManifest).toBeNull();

    await user.click(screen.getByRole('button', { name: 'Retry Crew list' }));
    await screen.findByRole('button', { name: /Alpha/ });
    expect(requests(MANIFEST_URL)).toHaveLength(2);
    expect(row('Medic')).toBeInTheDocument();
    expect(screen.queryByRole('status', { name: 'Crew list status' })).toBeNull();
    expect(screen.queryByText(/Loading\.\.\./)).toBeNull();
  });

  it('a thrown manifest read shows the same unavailable status', async () => {
    const late = deferred();
    const log: string[] = [];
    const { requests } = stubFetch({
      manifest: [
        () => Promise.reject(new TypeError('Failed to fetch')),
        () => reply({ manifest: [wire('alpha', 'Alpha')] }),
        () => late.promise.then((response) => { log.push('delivered'); return response; }),
      ],
      presence: [() => reply({ presence: {} })],
    });
    await mountRoster();

    await act(async () => { await openManifest(); });
    // Premise: the request was made and threw; nothing was listed.
    expect(requests(MANIFEST_URL)).toHaveLength(1);
    expect(statusText('Crew list')).toBe(UNAVAILABLE);
    expect(useStore.getState().crewManifest).toBeNull();
    expect(screen.getByRole('button', { name: 'Retry Crew list' })).toBeEnabled();

    // Closing the roster aborts a read in flight, and a 200 that arrives after the close writes nothing.
    await act(async () => { await openManifest(); });
    const listed = useStore.getState().crewManifest;
    const settled = useStore.getState().crewManifestResource;
    expect(listed?.map((entry) => entry.callsign)).toEqual(['Alpha']);
    expect(settled.status).toBe('ready');

    let read!: Promise<void>;
    act(() => { read = openManifest(); });
    // Premise: a third read was made and is alive.
    expect(requests(MANIFEST_URL)).toHaveLength(3);
    expect(requests(MANIFEST_URL)[2][1]?.signal?.aborted).toBe(false);

    act(() => { useStore.getState().closeCrewManifest(); });
    log.push('closed');
    expect(requests(MANIFEST_URL)[2][1]?.signal?.aborted).toBe(true);

    late.resolve(jsonResponse({ manifest: [wire('zulu', 'Zulu')] }));
    await act(async () => { await read; });
    // Premise: the response reached the read after the close.
    await waitFor(() => expect(log).toEqual(['closed', 'delivered']));
    expect(useStore.getState().crewManifest).toBe(listed);
    expect(useStore.getState().crewManifestResource.status).not.toBe('ready');
    expect(useStore.getState().crewManifestResource.data).toBe(settled.data);
  });

  it('an empty manifest shows W3', async () => {
    const { requests } = stubFetch({
      manifest: [() => reply({ manifest: [] })],
      presence: [() => reply({ presence: {} })],
    });
    const user = userEvent.setup();
    await mountRoster();

    await act(async () => { await openManifest(); });
    // Premise: the read succeeded with nothing in it, so this is an empty list and not a failure.
    expect(requests(MANIFEST_URL)).toHaveLength(1);
    expect(useStore.getState().crewManifestResource.status).toBe('empty');
    expect(useStore.getState().crewManifest).toEqual([]);
    expect(statusText('Crew list')).toBe(W3);
    expect(screen.queryByRole('button', { name: /Retry/ })).toBeNull();

    // A query has nothing to narrow in an empty list: the list keeps saying why it is empty.
    await user.type(screen.getByRole('searchbox', { name: 'Find crew' }), 'zzz');
    expect(screen.getByRole('searchbox', { name: 'Find crew' })).toHaveValue('zzz');
    expect(screen.queryByText(/No crew match/)).toBeNull();
    expect(statusText('Crew list')).toBe(W3);
  });

  it('an entry without trust_score maps to trustScore null, and no row holds an element whose width style is a percentage', async () => {
    const { requests } = stubFetch({
      manifest: [() => reply({
        manifest: [
          wire('alpha', 'Alpha'),
          wire('bravo', 'Bravo', { trust_score: 0.9 }),
          wire('charlie', 'Charlie', { trust_score: 0 }),
        ],
      })],
      presence: [() => reply({ presence: {} })],
    });
    await mountRoster();

    await act(async () => { await openManifest(); });
    expect(requests(MANIFEST_URL)).toHaveLength(1);
    expect(useStore.getState().crewManifest?.map((entry) => [entry.callsign, entry.trustScore])).toEqual([
      ['Alpha', null], ['Bravo', 0.9], ['Charlie', 0],
    ]);

    // Premise: this harness keeps a percentage width on an element's style, so the absence below could be seen.
    const probe = document.createElement('span');
    probe.style.width = '50%';
    expect(probe.style.width).toBe('50%');

    for (const callsign of ['Alpha', 'Bravo', 'Charlie']) {
      const widths = Array.from(row(callsign).querySelectorAll<HTMLElement>('*')).map((element) => element.style.width).filter(Boolean);
      // The row's dots carry pixel widths, so a row with a width to read is not an empty one.
      expect(widths.length).toBeGreaterThan(0);
      expect(widths.filter((width) => width.endsWith('%'))).toEqual([]);
    }
  });

  it('an entry with agent_id "" reads "Not filled" and has no presence dot; an entry with rank "" has no crew-row-rank badge', async () => {
    stubFetch({
      manifest: [() => reply({
        manifest: [
          wire('alpha', 'Alpha', { post: 'chief engineer', rank: 'ensign' }),
          wire('', 'Beta', { post: 'science officer', rank: 'commander' }),
          wire('gamma', 'Gamma', { post: 'helmsman', rank: '' }),
        ],
      })],
      presence: [() => reply({ presence: { alpha: 'online', gamma: 'online' } })],
    });
    await mountRoster();

    await act(async () => { await openManifest(); });
    // Premise: three rows are listed, and the rank badge and the dot are observable on a row that has them.
    expect(useStore.getState().crewManifest).toHaveLength(3);
    expect(within(row('Alpha')).getByTestId('crew-row-rank')).toHaveTextContent('ENS');
    expect(within(row('Beta')).getByTestId('crew-row-rank')).toHaveTextContent('CMDR');
    expect(within(row('Alpha')).getByTestId('presence-dot')).toBeInTheDocument();

    const notFilled = within(row('Beta')).getByText('Not filled');
    expect(notFilled.tagName).toBe('SPAN');
    expect(within(row('Beta')).getByText('science officer').nextElementSibling).toBe(notFilled);
    expect(within(row('Beta')).queryByTestId('presence-dot')).toBeNull();
    expect(within(row('Alpha')).queryByText('Not filled')).toBeNull();

    // An empty rank is not defaulted to a rank, and draws no badge; the row still has its dot.
    expect(useStore.getState().crewManifest?.find((entry) => entry.callsign === 'Gamma')?.rank).toBe('');
    expect(within(row('Gamma')).queryByTestId('crew-row-rank')).toBeNull();
    expect(within(row('Gamma')).getByTestId('presence-dot')).toBeInTheDocument();
  });

  it("with presence {} a listed agent's dot is unknown; with presence offline it is offline", async () => {
    const { requests } = stubFetch({
      presence: [
        () => reply({ presence: {} }),
        () => reply({ presence: { alpha: 'offline', bravo: 'sleeping', charlie: 'working' } }),
      ],
    });
    await mountRoster([member('alpha', 'Alpha'), member('bravo', 'Bravo'), member('charlie', 'Charlie')]);

    // An empty map is a successful reading of no agents: it is ready, it shows no status, and every dot says unknown.
    expect(requests(PRESENCE_URL)).toHaveLength(1);
    expect(useStore.getState().presenceResource.status).toBe('ready');
    expect(useStore.getState().presence).toEqual({});
    expect(availabilityRegion()).toBeNull();
    expect(dotStates()).toEqual(['unknown', 'unknown', 'unknown']);
    expect(screen.getAllByRole('img', { name: 'Availability unknown' })).toHaveLength(3);
    expect(screen.queryByRole('img', { name: 'Offline' })).toBeNull();

    // A reading of offline is offline. A value that is none of the four wire states is no reading, so that agent stays unknown.
    await act(async () => { await useStore.getState().fetchPresence(); });
    expect(requests(PRESENCE_URL)).toHaveLength(2);
    expect(useStore.getState().presence).toEqual({ alpha: 'offline', charlie: 'working' });
    expect(dotStates()).toEqual(['offline', 'unknown', 'working']);
    expect(screen.getAllByRole('img', { name: 'Offline' })).toHaveLength(1);
    expect(screen.getAllByRole('img', { name: 'Availability unknown' })).toHaveLength(1);
    expect(screen.getAllByRole('img', { name: 'Recently active' })).toHaveLength(1);
  });

  it('a presence read that fails after a successful one keeps the dots and shows the Availability status with "Stale"', async () => {
    const second = deferred();
    const { requests } = stubFetch({
      presence: [
        () => reply({ presence: { alpha: 'working', bravo: 'online' } }),
        () => second.promise,
        () => reply({ presence: { alpha: 'online', bravo: 'online' } }),
      ],
    });
    const user = userEvent.setup();
    await mountRoster([member('alpha', 'Alpha'), member('bravo', 'Bravo')]);
    expect(dotStates()).toEqual(['working', 'online']);
    expect(availabilityRegion()).toBeNull();

    // A refresh over a held reading shows no status and keeps the dots.
    let read!: Promise<void>;
    act(() => { read = useStore.getState().fetchPresence(); });
    // Premise: the second request was made and has not been answered.
    expect(requests(PRESENCE_URL)).toHaveLength(2);
    expect(useStore.getState().presenceResource).toMatchObject({ status: 'ready', refreshing: true });
    expect(availabilityRegion()).toBeNull();
    expect(dotStates()).toEqual(['working', 'online']);

    // The read fails: the dots stay, and the status says they are the last successful reading.
    await act(async () => {
      second.resolve(jsonResponse({ detail: 'presence unavailable' }, 503));
      await read;
    });
    const region = screen.getByRole('status', { name: 'Availability status' });
    const time = region.querySelector('time');
    expect(time?.getAttribute('datetime')).toBe(new Date(useStore.getState().presenceResource.observedAt ?? NaN).toISOString());
    expect(region.textContent).toBe(`Availability: Unavailable. Retry the request. Stale: showing last successful result.${time?.textContent}`);
    expect(dotStates()).toEqual(['working', 'online']);
    expect(useStore.getState().presence).toEqual({ alpha: 'working', bravo: 'online' });

    // Retry reads again, and a good read takes the status away and moves the dots.
    await user.click(screen.getByRole('button', { name: 'Retry Availability' }));
    await waitFor(() => expect(availabilityRegion()).toBeNull());
    expect(requests(PRESENCE_URL)).toHaveLength(3);
    expect(dotStates()).toEqual(['online', 'online']);
  });

  it('a presence answer slower than the poll lands: with a 12 s answer, the 10 s tick sends no second request and aborts nothing, the dots then show the answer, and the 20 s tick reads again', async () => {
    vi.useFakeTimers();
    const slow = (): Promise<Response> => new Promise((resolve) => {
      setTimeout(() => resolve(jsonResponse({ presence: { alpha: 'online' } })), 12000);
    });
    const { requests } = stubFetch({ presence: [slow, () => reply({ presence: { alpha: 'online' } })] });
    useStore.setState({ crewManifestOpen: true, crewManifest: [member('alpha', 'Alpha')] });
    render(<CrewRosterPanel />);

    // Premise: the first request was made at mount and is unanswered, so the tick at 10 s has a read to skip.
    expect(requests(PRESENCE_URL)).toHaveLength(1);
    expect(useStore.getState().presenceResource.status).toBe('loading');
    expect(dotStates()).toEqual(['unknown']);

    await act(async () => { await vi.advanceTimersByTimeAsync(10000); });
    expect(useStore.getState().presenceResource.status).toBe('loading');
    expect(dotStates()).toEqual(['unknown']);
    expect(requests(PRESENCE_URL)).toHaveLength(1);
    expect(requests(PRESENCE_URL)[0][1]?.signal?.aborted).toBe(false);

    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(requests(PRESENCE_URL)).toHaveLength(1);
    expect(requests(PRESENCE_URL)[0][1]?.signal?.aborted).toBe(false);

    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(useStore.getState().presenceResource.status).toBe('ready');
    expect(dotStates()).toEqual(['online']);

    await act(async () => { await vi.advanceTimersByTimeAsync(8000); });
    expect(requests(PRESENCE_URL)).toHaveLength(2);
  });

  it('a manifest entry whose post is a number is a failed read: the previous rows stay, "Crew list: Request failed. Retry the request." shows with "Stale", and typing a query does not throw; an entry with callsign null still lists', async () => {
    const answered: number[] = [];
    const { requests } = stubFetch({
      manifest: [
        () => reply({ manifest: [wire('quartermaster', 'Quartermaster'), wire('q1', 'Ignored', { agent_type: 'supply', callsign: null, post: 'supply officer' })] }),
        () => { answered.push(200); return reply({ manifest: [wire('alpha', 'Alpha', { post: 42 })] }); },
      ],
      presence: [() => reply({ presence: {} })],
    });
    const user = userEvent.setup();
    await mountRoster();

    await act(async () => { await openManifest(); });
    // Premise: the first read listed both entries, the one without a callsign by its post.
    expect(requests(MANIFEST_URL)).toHaveLength(1);
    expect(row('Quartermaster')).toBeInTheDocument();
    expect(row('supply officer')).toBeInTheDocument();
    const listed = useStore.getState().crewManifest;
    expect(listed?.map((entry) => entry.callsign)).toEqual(['Quartermaster', '']);

    await act(async () => { await openManifest(); });
    // Premise: the second request was made and answered 200, so the failure is the validator's, not a 503.
    expect(requests(MANIFEST_URL)).toHaveLength(2);
    expect(answered).toEqual([200]);
    expect(useStore.getState().crewManifestResource).toMatchObject({ status: 'failed', stale: true });
    expect(useStore.getState().crewManifest).toBe(listed);
    expect(row('Quartermaster')).toBeInTheDocument();
    expect(row('supply officer')).toBeInTheDocument();
    const region = screen.getByRole('status', { name: 'Crew list status' });
    const time = region.querySelector('time');
    expect(region.textContent).toBe(`Crew list: Request failed. Retry the request. Stale: showing last successful result.${time?.textContent}`);

    await user.type(screen.getByRole('searchbox', { name: 'Find crew' }), 'zzz');
    expect(screen.getByText('No crew match “zzz”.')).toBeInTheDocument();
  });
});
