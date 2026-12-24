/** BF-1123 (#2034 F39, F43): the Communications station's two minimum-rank settings and its message search show what the
 * vessel answered. The answers have the shapes of src/probos/routers/system.py:465-488 and
 * src/probos/routers/wardroom.py:218-241. The others do not come from those handlers: `[]` and `ok` are malformed, the
 * plain-text 500 is an unhandled error, and a 401 is a crew-scope refusal. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';

import { BridgeCommunications } from '../BridgeCommunications';
import { useStore } from '../../../store/useStore';

type Answer = (init?: RequestInit) => Response | Promise<Response>;

const SETTINGS_URL = '/api/system/communications/settings';
const ARCHIVE_URL = '/api/wardroom/dms/archive';
/** The vessel's ranks. Neither is the store's default, `ensign`. */
const VESSEL = { dm_min_rank: 'lieutenant', recreation_min_rank: 'senior' };
const FOUND = {
  results: [{ channel: 'dm-captain-engineer', thread: { id: 'thread-1', title: 'Warp core status', body: 'Stable.', created_at: 1 } }],
  count: 1,
};

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });
const serverError = (): Response => new Response('Internal Server Error', { status: 500 });
const noAnswer = (): Promise<Response> => Promise.reject(new TypeError('Failed to fetch'));
const refused = (): Response => json({ detail: 'missing_or_malformed_authorization' }, 401);
/** The route's answer to an accepted change: both settings, the asked one changed. */
const accepted: Answer = init => json({ ...VESSEL, ...JSON.parse(String(init?.body)) });

/** Answers the station's requests and lists what it sent to the settings and the archive. */
function vessel(answers: { read?: Answer; change?: Answer; search?: Answer } = {}) {
  const { read = () => json(VESSEL), change = accepted, search: find = () => json({ results: [], count: 0 }) } = answers;
  const mock = vi.fn<typeof fetch>().mockImplementation(async (input, init) => {
    const path = String(input).split('?')[0];
    if (path === ARCHIVE_URL) return find(init);
    if (path !== SETTINGS_URL) return json([]);
    return init?.method === 'PATCH' ? change(init) : read(init);
  });
  vi.stubGlobal('fetch', mock);
  const requests = () => mock.mock.calls.filter(([input]) => [SETTINGS_URL, ARCHIVE_URL].includes(String(input).split('?')[0]));
  return {
    requests,
    reads: () => requests().filter(([input, init]) => input === SETTINGS_URL && init?.method !== 'PATCH'),
    changes: () => requests().filter(([, init]) => init?.method === 'PATCH').map(([, init]) => JSON.parse(String(init?.body)) as unknown),
    searches: () => requests().map(([input]) => String(input)).filter(input => input !== SETTINGS_URL),
  };
}

/** Requests answered by `answer` once `release` is called. */
function hold(answer: Answer) {
  const waiting: Array<() => void> = [];
  return {
    answer: (init?: RequestInit): Promise<Response> =>
      new Promise<void>(resolve => { waiting.push(resolve); }).then(() => answer(init)),
    release: () => act(async () => { waiting.forEach(resume => { resume(); }); }),
  };
}

const rankSelect = (name: 'DM' | 'play'): HTMLElement => screen.getByRole('combobox', { name: `Minimum rank to ${name}:` });

function choose(name: 'DM' | 'play', rank: string): void {
  fireEvent.change(rankSelect(name), { target: { value: rank } });
}

/** Types `query` in the search box and presses Enter. */
function search(query: string): void {
  const box = screen.getByRole('textbox', { name: 'Message History Search' });
  fireEvent.change(box, { target: { value: query } });
  fireEvent.keyDown(box, { key: 'Enter' });
}

/** Mounts the station and waits until the ranks it shows are the vessel's. */
async function openStation(): Promise<void> {
  render(<BridgeCommunications />);
  await waitFor(() => expect(rankSelect('play')).toHaveValue(VESSEL.recreation_min_rank));
}

afterEach(() => {
  cleanup();
  const initial = useStore.getInitialState();
  useStore.setState({
    communicationsSettings: initial.communicationsSettings,
    communicationsReadNote: initial.communicationsReadNote,
    communicationsRankChanges: initial.communicationsRankChanges,
    wardRoomDmChannels: initial.wardRoomDmChannels,
  });
  window.history.replaceState({}, '', '/');
  vi.unstubAllGlobals();
});

describe('BF-1123 a change of a minimum rank', () => {
  const ROWS: Array<[string, 'DM' | 'play', keyof typeof VESSEL, Answer, string]> = [
    ['DM answered with a 500', 'DM', 'dm_min_rank', serverError, 'The vessel did not confirm "Minimum rank to DM: Commander" (500). The change may still have been made.'],
    ['DM with no answer', 'DM', 'dm_min_rank', noAnswer, '"Minimum rank to DM: Commander" got no answer from the vessel. The change may still have been made.'],
    ['DM refused by the crew-scope check', 'DM', 'dm_min_rank', refused, 'The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.'],
    ['DM answered with another rank', 'DM', 'dm_min_rank', () => json(VESSEL), 'The vessel\'s answer does not confirm "Minimum rank to DM: Commander".'],
    ['DM answered OK with a body that is not settings', 'DM', 'dm_min_rank', () => new Response('ok'), 'The vessel\'s answer does not confirm "Minimum rank to DM: Commander".'],
    ['play answered with a 500', 'play', 'recreation_min_rank', serverError, 'The vessel did not confirm "Minimum rank to play: Commander" (500). The change may still have been made.'],
  ];

  it.each(ROWS)('C-1 %s: the select goes back and the text says why', async (_label, name, setting, answer, text) => {
    const { changes } = vessel({ change: answer });
    await openStation();
    choose(name, 'commander');
    expect(changes()).toEqual([{ [setting]: 'commander' }]);
    expect((await screen.findByTestId(`comms-${setting}-status`)).textContent).toBe(text);
    expect(rankSelect(name)).toHaveValue(VESSEL[setting]);
    expect(rankSelect(name)).not.toHaveAttribute('aria-busy');
    expect(screen.getAllByRole('status')).toHaveLength(1);
  });

  it('C-2 while a change runs the select shows the chosen rank and is busy, and the earlier text is gone; a confirmed change shows no text', async () => {
    const held = hold(accepted);
    let calls = 0;
    const { changes } = vessel({ change: init => {
      calls += 1;
      return calls === 1 ? serverError() : held.answer(init);
    } });
    await openStation();
    choose('DM', 'commander');
    expect(changes()).toHaveLength(1);
    expect(await screen.findByTestId('comms-dm_min_rank-status')).toBeInTheDocument();
    try {
      choose('DM', 'commander');
      expect(changes()).toHaveLength(2);
      expect(rankSelect('DM')).toHaveValue('commander');
      expect(rankSelect('DM')).toHaveAttribute('aria-busy', 'true');
      expect(rankSelect('DM')).not.toHaveAttribute('disabled');
      expect(screen.queryByTestId('comms-dm_min_rank-status')).toBeNull();
    } finally {
      await held.release();
    }
    await waitFor(() => expect(rankSelect('DM')).not.toHaveAttribute('aria-busy'));
    expect(rankSelect('DM')).toHaveValue('commander');
    expect(screen.queryByTestId('comms-dm_min_rank-status')).toBeNull();
  });

  it('C-3 ranks chosen while a change runs wait for its answer, and then only the last is sent', async () => {
    const held = hold(accepted);
    let calls = 0;
    const { changes } = vessel({ change: init => {
      calls += 1;
      return calls === 1 ? held.answer(init) : accepted(init);
    } });
    await openStation();
    try {
      choose('DM', 'commander');
      expect(changes()).toHaveLength(1);
      choose('DM', 'ensign');
      choose('DM', 'senior');
      expect(changes()).toHaveLength(1);
      expect(rankSelect('DM')).toHaveValue('senior');
    } finally {
      await held.release();
    }
    await waitFor(() => expect(rankSelect('DM')).not.toHaveAttribute('aria-busy'));
    expect(changes()).toEqual([{ dm_min_rank: 'commander' }, { dm_min_rank: 'senior' }]);
    expect(rankSelect('DM')).toHaveValue('senior');
  });

  it('C-4 the two settings change independently: an answer from before the other change does not undo it', async () => {
    const held = hold(accepted);
    const { changes } = vessel({ change: init => (String(init?.body).includes('dm_min_rank') ? held.answer(init) : accepted(init)) });
    await openStation();
    try {
      choose('DM', 'commander');
      choose('play', 'ensign');
      expect(changes()).toEqual([{ dm_min_rank: 'commander' }, { recreation_min_rank: 'ensign' }]);
      await waitFor(() => {
        expect(rankSelect('play')).toHaveValue('ensign');
        expect(rankSelect('play')).not.toHaveAttribute('aria-busy');
      });
    } finally {
      await held.release();
    }
    await waitFor(() => {
      expect(rankSelect('DM')).toHaveValue('commander');
      expect(rankSelect('DM')).not.toHaveAttribute('aria-busy');
    });
    expect(rankSelect('play')).toHaveValue('ensign');
  });

  it('C-5 a settings read that is answered after a confirmed change does not undo it, and the other setting is still read', async () => {
    const late = json(VESSEL);
    const held = hold(() => late);
    let calls = 0;
    const { reads, changes } = vessel({ read: init => {
      calls += 1;
      return calls === 1 ? held.answer(init) : json({ ...VESSEL, dm_min_rank: 'commander' });
    } });
    try {
      render(<BridgeCommunications />);
      expect(reads()).toHaveLength(1);
      choose('DM', 'commander');
      expect(changes()).toHaveLength(1);
      await waitFor(() => {
        expect(rankSelect('DM')).toHaveValue('commander');
        expect(rankSelect('DM')).not.toHaveAttribute('aria-busy');
      });
    } finally {
      await held.release();
    }
    await waitFor(() => expect(late.bodyUsed).toBe(true));
    await waitFor(() => expect(rankSelect('play')).toHaveValue('senior'));
    expect(rankSelect('DM')).toHaveValue('commander');
  });

  it('C-6 a station opened again while a change runs shows it running, and then why it failed', async () => {
    const held = hold(serverError);
    const { changes } = vessel({ change: held.answer });
    await openStation();
    try {
      choose('DM', 'commander');
      expect(changes()).toHaveLength(1);
      cleanup();
      await openStation();
      expect(rankSelect('DM')).toHaveValue('commander');
      expect(rankSelect('DM')).toHaveAttribute('aria-busy', 'true');
    } finally {
      await held.release();
    }
    expect((await screen.findByTestId('comms-dm_min_rank-status')).textContent)
      .toBe('The vessel did not confirm "Minimum rank to DM: Commander" (500). The change may still have been made.');
    expect(rankSelect('DM')).toHaveValue('lieutenant');
  });

  it('C-7 the rank being sent, chosen again after another one, is not sent a second time, and its failure shows', async () => {
    const held = hold(serverError);
    const { changes } = vessel({ change: held.answer });
    await openStation();
    try {
      choose('DM', 'commander');
      expect(changes()).toHaveLength(1);
      choose('DM', 'ensign');
      choose('DM', 'commander');
      expect(changes()).toHaveLength(1);
      expect(rankSelect('DM')).toHaveValue('commander');
    } finally {
      await held.release();
    }
    expect((await screen.findByTestId('comms-dm_min_rank-status')).textContent)
      .toBe('The vessel did not confirm "Minimum rank to DM: Commander" (500). The change may still have been made.');
    expect(changes()).toEqual([{ dm_min_rank: 'commander' }]);
    expect(rankSelect('DM')).toHaveValue('lieutenant');
  });
});

describe('BF-1123 the read of the minimum ranks', () => {
  const ROWS: Array<[string, Answer, string]> = [
    ['a 500', serverError, "The vessel answered the read of the minimum ranks with an error (500). The ranks shown here may not be the vessel's."],
    ['no answer', noAnswer, "No answer from the vessel to the read of the minimum ranks. The ranks shown here may not be the vessel's."],
    ['a crew-scope refusal', refused, "The vessel requires its crew-scope token: open the HXI with it. The ranks shown here may not be the vessel's."],
    ['a body that is not settings', () => json([]), "The vessel's answer to the read of the minimum ranks could not be read. The ranks shown here may not be the vessel's."],
  ];

  it.each(ROWS)('L-1 answered with %s: the text says so beside the ranks', async (_label, answer, text) => {
    const { reads } = vessel({ read: answer });
    render(<BridgeCommunications />);
    expect(reads()).toHaveLength(1);
    expect(rankSelect('DM')).toHaveValue('ensign');
    expect((await screen.findByTestId('comms-settings-status')).textContent).toBe(text);
    expect(rankSelect('DM')).toHaveValue('ensign');
  });

  it('L-2 the text goes with the next read that succeeds', async () => {
    let calls = 0;
    const { reads } = vessel({ read: () => {
      calls += 1;
      return calls === 1 ? serverError() : json(VESSEL);
    } });
    render(<BridgeCommunications />);
    expect(reads()).toHaveLength(1);
    expect(await screen.findByTestId('comms-settings-status')).toBeInTheDocument();
    cleanup();
    await openStation();
    expect(reads()).toHaveLength(2);
    expect(screen.queryByTestId('comms-settings-status')).toBeNull();
  });
});

describe("BF-1123 the page's crew-scope token", () => {
  it.each([
    ['opened with ?token=', '/?token=tok-bf1123', { authorization: 'Bearer tok-bf1123' }],
    ['opened without a token', '/', {}],
  ] as const)('K-1 a page %s sends the read, the change and the search as same-origin requests with exactly their headers', async (_page, address, authorization) => {
    window.history.replaceState({}, '', address);
    const { requests } = vessel({ search: () => json(FOUND) });
    await openStation();
    choose('DM', 'commander');
    search('warp core');
    expect(requests()).toHaveLength(3);
    const common = { mode: 'same-origin', redirect: 'error', cache: 'no-store' };
    expect(requests().map(([input, init]) => [input, { ...init, headers: Object.fromEntries(new Headers(init?.headers)) }])).toEqual([
      [SETTINGS_URL, { ...common, headers: authorization }],
      [SETTINGS_URL, {
        ...common, method: 'PATCH', body: JSON.stringify({ dm_min_rank: 'commander' }),
        headers: { 'content-type': 'application/json', ...authorization },
      }],
      [`${ARCHIVE_URL}?q=warp%20core`, { ...common, headers: authorization }],
    ]);
    expect(await screen.findByText('Warp core status')).toBeInTheDocument();
    await waitFor(() => expect(rankSelect('DM')).not.toHaveAttribute('aria-busy'));
  });
});

describe('BF-1123 the message search', () => {
  const ROWS: Array<[string, Answer, string]> = [
    ['a 500', serverError, 'The vessel answered the search for "antimatter" with an error (500).'],
    ['no answer', noAnswer, 'No answer from the vessel to the search for "antimatter".'],
    ['a crew-scope refusal', refused, 'The vessel requires its crew-scope token: open the HXI with it.'],
    ['a body with no list', () => json([]), 'The vessel\'s answer to the search for "antimatter" could not be read.'],
  ];

  it.each(ROWS)('S-1 a search answered with %s shows the text, not the earlier results', async (_label, answer, text) => {
    let calls = 0;
    const { searches } = vessel({ search: () => {
      calls += 1;
      return calls === 1 ? json(FOUND) : answer();
    } });
    await openStation();
    search('warp');
    expect(await screen.findByText('Warp core status')).toBeInTheDocument();
    expect(screen.queryByTestId('comms-search-status')).toBeNull();
    search('antimatter');
    expect(searches()).toHaveLength(2);
    expect((await screen.findByTestId('comms-search-status')).textContent).toBe(text);
    expect(screen.queryByText('Warp core status')).toBeNull();
    expect(screen.getByRole('button', { name: 'Search' })).not.toHaveAttribute('aria-busy');
  });

  it('S-2 a search that finds nothing says so', async () => {
    const { searches } = vessel();
    await openStation();
    search('warp core');
    expect(searches()).toHaveLength(1);
    expect((await screen.findByTestId('comms-search-status')).textContent).toBe('The vessel\'s search found nothing for "warp core".');
  });

  it('S-3 Enter while a search runs sends nothing, and the text names the query that was sent', async () => {
    const held = hold(() => json({ results: [], count: 0 }));
    const { searches } = vessel({ search: held.answer });
    await openStation();
    try {
      search('warp core');
      expect(searches()).toHaveLength(1);
      search('antimatter');
      expect(searches()).toEqual([`${ARCHIVE_URL}?q=warp%20core`]);
      expect(screen.getByRole('button')).toHaveAttribute('aria-busy', 'true');
    } finally {
      await held.release();
    }
    expect((await screen.findByTestId('comms-search-status')).textContent).toBe('The vessel\'s search found nothing for "warp core".');
    expect(screen.getByRole('textbox', { name: 'Message History Search' })).toHaveValue('antimatter');
  });

  it('S-4 a search that starts takes away the earlier results; its own then show', async () => {
    const held = hold(() => json(FOUND));
    let calls = 0;
    const { searches } = vessel({ search: init => {
      calls += 1;
      return calls === 1 ? json(FOUND) : held.answer(init);
    } });
    await openStation();
    search('warp');
    expect(await screen.findByText('Warp core status')).toBeInTheDocument();
    try {
      search('core');
      expect(searches()).toHaveLength(2);
      expect(screen.queryByText('Warp core status')).toBeNull();
    } finally {
      await held.release();
    }
    expect(await screen.findByText('Warp core status')).toBeInTheDocument();
  });

  it('S-5 an unpaired surrogate in a query is sent as U+FFFD, and the text names the query as sent', async () => {
    const typed = 'warp \ud83d\ude80 \ud800'; // a surrogate pair, then an unpaired surrogate
    const { searches } = vessel();
    await openStation();
    search(typed);
    expect(screen.getByRole('textbox', { name: 'Message History Search' })).toHaveValue(typed);
    expect(searches()).toEqual([`${ARCHIVE_URL}?q=warp%20%F0%9F%9A%80%20%EF%BF%BD`]);
    expect((await screen.findByTestId('comms-search-status')).textContent).toBe('The vessel\'s search found nothing for "warp \ud83d\ude80 \ufffd".');
  });
});
