/**
 * AD-1312 S1b (M2): Skill Coverage shows a read that failed as a failure, never as zero skills; accepts only a body whose
 * every member the rows read is well formed; and says what an empty result and a gap cannot tell. `fetch` is stubbed per
 * case with `vi.stubGlobal` where the real reader is under test. A case that asserts an absence first shows, on a result
 * that was read, that the text it looks for would have been there.
 */
import { describe, it, expect, afterEach, vi } from 'vitest';
import { act, render, screen, cleanup, fireEvent } from '@testing-library/react';

import SkillCoverage, { fetchCoverageApi } from '../SkillCoverage';
import { ResourceReadError } from '../../../utils/resourceState';

const UNAVAILABLE = 'Skill coverage: Unavailable. Retry the request.';
const FAILED = 'Skill coverage: Request failed. Retry the request.';
const LOADING = 'Skill coverage: Loading.';
const W15 = 'No skills returned. Coverage is empty when the skill registry or skill service is not available.';
const W16 = 'Crew whose skill profile could not be read count as crew but not as holders, so a skill they hold can show as a gap.';

// The body the route sends (skills.py:107-123): `callsign` is "" for a crew member the callsign registry does not know.
function coverage() {
  return {
    crew_count: 2,
    gap_count: 1,
    skills: [
      {
        skill_id: 'active-listening', name: 'Active Listening', category: 'role', holder_count: 2, gap: false,
        holders: [
          { agent_id: 'ezri-1', callsign: 'Ezri', proficiency: 4, proficiency_label: 'enable' },
          { agent_id: 'yeo-1', callsign: '', proficiency: 2, proficiency_label: 'assist' },
        ],
      },
      { skill_id: 'warp-theory', name: 'Warp Theory', category: 'pcc', holder_count: 0, gap: true, holders: [] },
    ],
  };
}
type Coverage = ReturnType<typeof coverage>;

// What the route answers with 200 when its services are absent (skills.py:62-63).
const EMPTY: Coverage = { skills: [], crew_count: 0, gap_count: 0 };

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

// The premise of every absence below: on a result that was read, the summary is on the page; on an empty one, the
// text that starts "No skills" is.
async function aReadResultShowsWhatTheAbsencesLookFor(): Promise<void> {
  const full = render(<SkillCoverage deps={{ fetchCoverage: async () => coverage() }} />);
  expect((await screen.findByTestId('skill-coverage-summary')).textContent).toBe('2 skills · 2 crew · 1 gaps');
  full.unmount();
  const empty = render(<SkillCoverage deps={{ fetchCoverage: async () => EMPTY }} />);
  expect((await screen.findByTestId('skill-coverage-empty')).textContent).toContain('No skills');
  empty.unmount();
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('Skill Coverage states (AD-1312 S1b)', () => {
  it(`a fetcher rejecting with ResourceReadError('unavailable') shows "Skill coverage: Unavailable. Retry the request." and no summary or "No skills"; Retry calls it again and a result renders`, async () => {
    await aReadResultShowsWhatTheAbsencesLookFor();

    const second = deferred<Coverage>();
    const fetchCoverage = vi.fn<() => Promise<Coverage>>()
      .mockRejectedValueOnce(new ResourceReadError('unavailable'))
      .mockImplementationOnce(() => second.promise);
    const view = render(<SkillCoverage deps={{ fetchCoverage }} />);

    expect(await screen.findByText(UNAVAILABLE)).toBeInTheDocument();
    expect(screen.getAllByRole('status', { name: 'Skill coverage status' })).toHaveLength(1);
    expect(screen.queryByTestId('skill-coverage')).toBeNull();
    expect(screen.queryByTestId('skill-coverage-summary')).toBeNull();
    expect(view.container.textContent).not.toContain('No skills');
    expect(view.container.textContent).not.toContain('0 skills');
    expect(fetchCoverage).toHaveBeenCalledTimes(1);

    // While the second read is pending, nothing of the failed one stays.
    fireEvent.click(screen.getByRole('button', { name: 'Retry Skill coverage' }));
    expect(screen.getByText(LOADING)).toBeInTheDocument();
    expect(screen.queryByText(UNAVAILABLE)).toBeNull();
    expect(screen.queryByRole('button', { name: 'Retry Skill coverage' })).toBeNull();

    await act(async () => { second.resolve(coverage()); });
    expect((await screen.findByTestId('skill-coverage-summary')).textContent).toBe('2 skills · 2 crew · 1 gaps');

    expect(fetchCoverage).toHaveBeenCalledTimes(2);
    expect(screen.queryByText(UNAVAILABLE)).toBeNull();
    expect(screen.queryByRole('status', { name: 'Skill coverage status' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Retry Skill coverage' })).toBeNull();
  });

  it('a fetcher rejecting with a plain Error shows "Skill coverage: Request failed. Retry the request."; while pending it shows "Skill coverage: Loading."', async () => {
    await aReadResultShowsWhatTheAbsencesLookFor();

    // Pending: the status says so, with no summary and nothing to retry.
    const first = deferred<Coverage>();
    const fetchCoverage = vi.fn<(signal?: AbortSignal) => Promise<Coverage>>(() => first.promise);
    const view = render(<SkillCoverage deps={{ fetchCoverage }} />);
    expect(screen.getByText(LOADING)).toBeInTheDocument();
    expect(screen.queryByTestId('skill-coverage-summary')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Retry Skill coverage' })).toBeNull();
    const firstSignal = fetchCoverage.mock.calls[0][0] as AbortSignal;
    expect(firstSignal.aborted).toBe(false);

    // A plain Error is a failed read, and its text is not copy.
    await act(async () => { first.reject(new Error('socket hang up')); });
    expect(await screen.findByText(FAILED)).toBeInTheDocument();
    expect(screen.queryByText(LOADING)).toBeNull();
    expect(screen.queryByText(UNAVAILABLE)).toBeNull();
    expect(view.container.textContent).not.toContain('socket hang up');
    expect(screen.getByRole('button', { name: 'Retry Skill coverage' })).toBeInTheDocument();
    view.unmount();

    // A read that another read supersedes (here, another fetcher) never lands: its signal is aborted and its late answer
    // changes nothing.
    const late = deferred<Coverage>();
    const slow = vi.fn<(signal?: AbortSignal) => Promise<Coverage>>(() => late.promise);
    const quick = vi.fn<(signal?: AbortSignal) => Promise<Coverage>>(async () => ({ ...coverage(), skills: [coverage().skills[1]], gap_count: 1 }));
    const next = render(<SkillCoverage deps={{ fetchCoverage: slow }} />);
    const slowSignal = slow.mock.calls[0][0] as AbortSignal;
    expect(slowSignal.aborted).toBe(false);

    next.rerender(<SkillCoverage deps={{ fetchCoverage: quick }} />);
    expect(slowSignal.aborted).toBe(true);
    expect((await screen.findByTestId('skill-coverage-summary')).textContent).toBe('1 skills · 2 crew · 1 gaps');

    await act(async () => { late.resolve(coverage()); });
    expect(screen.getByTestId('skill-coverage-summary').textContent).toBe('1 skills · 2 crew · 1 gaps');
    expect(screen.queryByTestId('coverage-active-listening')).toBeNull();

    // Unmounting aborts the read that is in flight.
    const pending = vi.fn<(signal?: AbortSignal) => Promise<Coverage>>(() => new Promise<Coverage>(() => undefined));
    next.unmount();
    const last = render(<SkillCoverage deps={{ fetchCoverage: pending }} />);
    const pendingSignal = pending.mock.calls[0][0] as AbortSignal;
    last.unmount();
    expect(pendingSignal.aborted).toBe(true);
  });

  it(`fetchCoverageApi with fetch stubbed: 200 resolves the payload, 500 rejects 'failed', 503 rejects 'unavailable', and the call carries a signal`, async () => {
    const body = coverage();
    const fetchMock = stubFetch(() => json(body));
    await expect(fetchCoverageApi()).resolves.toEqual(body);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith('/api/skills/coverage', expect.objectContaining({ signal: expect.any(AbortSignal) }));
    // The route's empty answer (services absent) is a body like any other.
    stubFetch(() => json(EMPTY));
    await expect(fetchCoverageApi()).resolves.toEqual(EMPTY);

    stubFetch(() => json({ detail: 'boom' }, 500));
    expect((await failureOf(fetchCoverageApi())).status).toBe('failed');
    stubFetch(() => json({ detail: 'Skill service unavailable' }, 503));
    expect((await failureOf(fetchCoverageApi())).status).toBe('unavailable');

    // The signal of the caller is the read's own: an aborted one never reads and never resolves.
    const aborted = new AbortController();
    aborted.abort();
    const never = stubFetch(() => json(body));
    expect((await failureOf(fetchCoverageApi(aborted.signal))).status).toBe('failed');
    expect(never).not.toHaveBeenCalled();
  });

  it(`fetchCoverageApi rejects 'failed' for skills [null] and for a holder whose agent_id is not a string; the panel shows the failure and does not throw`, async () => {
    // Premise: the same body without the malformed member is read and shown.
    stubFetch(() => json(coverage()));
    await expect(fetchCoverageApi()).resolves.toEqual(coverage());
    await aReadResultShowsWhatTheAbsencesLookFor();

    const holder = { agent_id: 'ezri-1', callsign: 'Ezri', proficiency: 4, proficiency_label: 'enable' };
    const row = coverage().skills[0];
    const malformed: Array<[string, unknown]> = [
      ['skills [null]', { ...coverage(), skills: [null] }],
      ['a holder whose agent_id is not a string', { ...coverage(), skills: [{ ...row, holders: [{ ...holder, agent_id: 7 }] }] }],
      ['a skill whose holders is not an array', { ...coverage(), skills: [{ ...row, holders: null }] }],
      ['a holder without a callsign string', { ...coverage(), skills: [{ ...row, holders: [{ ...holder, callsign: null }] }] }],
      ['crew_count as text', { ...coverage(), crew_count: '2' }],
    ];
    for (const [member, body] of malformed) {
      stubFetch(() => json(body));
      expect((await failureOf(fetchCoverageApi())).status, member).toBe('failed');

      // The panel reads through the same reader: a render that threw would have taken the panel with it.
      const view = render(<SkillCoverage />);
      expect(await screen.findByText(FAILED), member).toBeInTheDocument();
      expect(screen.queryByTestId('skill-coverage'), member).toBeNull();
      expect(view.container.textContent, member).not.toContain('skills ·');
      expect(screen.getByRole('button', { name: 'Retry Skill coverage' }), member).toBeInTheDocument();
      view.unmount();
    }
  });

  it('an empty result shows W15 and no summary line', async () => {
    await aReadResultShowsWhatTheAbsencesLookFor();

    // The route answers 200 with these zeros when its services are absent, so the real reader is used.
    stubFetch(() => json(EMPTY));
    const view = render(<SkillCoverage />);

    expect((await screen.findByTestId('skill-coverage-empty')).textContent).toBe(W15);
    expect(screen.queryByTestId('skill-coverage-summary')).toBeNull();
    expect(screen.queryByTestId('skill-coverage-limit')).toBeNull();
    expect(view.container.textContent).not.toContain('0 crew');
    expect(view.container.textContent).not.toContain('No skills in the registry');
  });

  it('a non-empty result shows the summary and W16', async () => {
    render(<SkillCoverage deps={{ fetchCoverage: async () => coverage() }} />);

    const summary = await screen.findByTestId('skill-coverage-summary');
    expect(summary.textContent).toBe('2 skills · 2 crew · 1 gaps');
    const limit = screen.getByTestId('skill-coverage-limit');
    expect(limit.textContent).toBe(W16);
    // W16 is the note under the summary, before the rows.
    expect(summary.compareDocumentPosition(limit) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(limit.compareDocumentPosition(screen.getByTestId('coverage-active-listening')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByTestId('coverage-warp-theory').textContent).toContain('GAP');
    expect(screen.queryByTestId('skill-coverage-empty')).toBeNull();
  });
});
