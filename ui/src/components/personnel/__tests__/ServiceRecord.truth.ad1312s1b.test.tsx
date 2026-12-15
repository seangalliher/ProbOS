/**
 * AD-1312 S1b (M1): the Service Record says once when it cannot be read, says "Not reported" for a field the ship did
 * not send, and claims no qualification test. `fetch` is stubbed per case with `vi.stubGlobal`, keyed by the exact
 * path the page reads. A case that asserts an absence first shows, on a record that was read, that the text it looks
 * for would have been there.
 */
import { describe, it, expect, afterEach, vi } from 'vitest';
import { act, render, screen, cleanup, fireEvent, waitFor, within } from '@testing-library/react';

import ServiceRecord from '../ServiceRecord';

type Route = () => Response | Promise<Response>;

const UNAVAILABLE = 'Service record: Unavailable. Retry the request.';
const FAILED = 'Service record: Request failed. Retry the request.';
const W13 = 'SKILLS below lists the cognitive skills enabled for this crew member by department and rank defaults or '
  + 'explicit grants (On), and the skills explicitly restricted for this crew member (Off).';
const S1A_NOTE = 'Tools at read access or higher, as the service record resolves them from rank, department and '
  + 'explicit grants. The permission level and the deciding rule are not reported here.';
// Everything the page shows only for a record that was read.
// BF-1068 (#2159): the cognitive heading names the record's own list, "ON RECORD" (it was the rank-and-department visibility heading).
const RECORD_ONLY = [
  'Developmental skills', 'COGNITIVE SKILLS ON RECORD FOR THIS CREW MEMBER', 'BILLET QUALIFICATION STANDING',
  'STANDING DUTIES', 'ACTIVE ASSIGNMENTS', 'Episodes', 'TOOL ACCESS (2)',
];

const SUMMARY = {
  agent_id: 'ezri', agent_type: 'counselor', callsign: 'Ezri', post: 'Counselor', department: 'medical', rank: 'lieutenant',
};

const RECORD = {
  agent_id: 'ezri',
  callsign: 'Ezri',
  display_name: 'Ezri Dax',
  department: 'medical',
  rank: 'lieutenant',
  lifecycle_state: 'active',
  personality: { openness: 0.8, conscientiousness: 0.7, extraversion: 0.6, agreeableness: 0.9, neuroticism: 0.2 },
  // The ACM sends trust as a number (format_trust), so every case here is also a read of a real-shaped record.
  trust: 0.7523,
  agency_level: 'suggestive',
  skill_count: 3,
  avg_proficiency: 0.5,
  episode_count: 12,
  cognitive_skills: [{ name: 'Triage', description: 'Sort cases by need', skill_id: 'cs-triage' }],
  cognitive_skill_count: 1,
  tools: ['web_search', 'file_reader'],
  tool_count: 2,
  duties: [{ duty_id: 'd-1', description: 'Morning rounds', cron: '0 6 * * *' }],
  duty_count: 1,
  active_assignments: [{ id: 'w-1', title: 'Review case file', status: 'open' }],
  billet: { billet_id: 'ops-officer', title: 'Operations Officer', qualified: true, missing_qualifications: [] as string[] },
  vision_capable: false,
};

const TOOLS = {
  agent_id: 'ezri',
  certifications: [{ grant_id: 'g-1', tool_id: 'file_reader', permission: 'read', is_restriction: false }],
  count: 1,
};
const ORDERS = { agent_id: 'ezri', agent_type: 'counselor', tiers: [] };
const CAPS = {
  tools: [{ id: 'file_reader', name: 'File Reader', granted: true, source: 'grant', origin: 'built_in', permission: 'read' }],
  skills: [{ id: 'summarize', name: 'Summarize', granted: true, source: 'dept_default' }],
  mesh_intents: [],
};

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

function serve(routes: Record<string, Route>) {
  const fetchMock = vi.fn<typeof fetch>(async (input) => {
    const route = routes[String(input)];
    return route ? route() : json({ detail: 'not stubbed' }, 404);
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function crewRoutes(id: string, record: Route, extra: Record<string, Route> = {}): Record<string, Route> {
  return {
    [`/api/crew/${id}/record`]: record,
    [`/api/crew/${id}/tools`]: () => json(TOOLS),
    [`/api/crew/${id}/standing-orders`]: () => json(ORDERS),
    [`/api/agent/${id}/capabilities`]: () => json(CAPS),
    ...extra,
  };
}

const callsTo = (fetchMock: ReturnType<typeof serve>, path: string) => (
  fetchMock.mock.calls.filter(([input]) => String(input) === path)
);
const without = (record: Record<string, unknown>, ...keys: string[]) => (
  Object.fromEntries(Object.entries(record).filter(([key]) => !keys.includes(key)))
);
function held() {
  let answer: (response: Response) => void = () => undefined;
  const response = new Promise<Response>((resolve) => { answer = resolve; });
  return { response, answer };
}
const text = (): string => screen.getByTestId('service-record').textContent ?? '';
// The value of a label row: the element after the label.
const valueOf = (label: string): string | null => screen.getByText(label).nextElementSibling?.textContent ?? null;

async function showRecord(body: unknown, agentId = 'ezri'): Promise<void> {
  serve(crewRoutes(agentId, () => json(body)));
  render(<ServiceRecord agentId={agentId} summary={{ ...SUMMARY, agent_id: agentId }} />);
  await screen.findByText('Developmental skills');
}

// The premise of every absence below: on a record that was read, each of RECORD_ONLY is on the page.
async function recordRowsShowForAReadRecord(): Promise<void> {
  await showRecord(RECORD);
  for (const marker of RECORD_ONLY) expect(text(), marker).toContain(marker);
  cleanup();
}
function expectNoRecordRows(context = ''): void {
  for (const marker of RECORD_ONLY) expect(text(), `${context} ${marker}`).not.toContain(marker);
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('Service Record truth (AD-1312 S1b)', () => {
  it(`a 503 record read shows one "Service record: Unavailable. Retry the request." and no Developmental skills, cognitive heading, billet standing, assignments, Episodes or TOOL ACCESS; the summary's callsign and post still show`, async () => {
    // Premise: on a record that was read, every one of these texts is on the page.
    await recordRowsShowForAReadRecord();

    serve(crewRoutes('ezri', () => json({ detail: 'Agent capital service not available' }, 503)));
    render(<ServiceRecord agentId="ezri" summary={SUMMARY} />);
    await screen.findByText(UNAVAILABLE);

    expect(screen.getAllByRole('status', { name: 'Service record status' })).toHaveLength(1);
    expect(screen.getAllByText(UNAVAILABLE)).toHaveLength(1);
    expectNoRecordRows();
    // None of the lines the page used to print for a record it never read.
    // BF-1068 (#2159): the empty skills line now starts "None on record"; the old prefix would test nothing.
    for (const falseFact of ['No billet', 'No standing duties', 'No open assignments', 'No active assignments', 'None on record', 'Not reported']) {
      expect(text(), falseFact).not.toContain(falseFact);
    }
    expect(screen.getByRole('button', { name: 'Retry Service record' })).toBeInTheDocument();

    // The identity block is the roster summary's, and the sections with their own reads still show them.
    expect(screen.getByText('Ezri')).toBeInTheDocument();
    expect(screen.getAllByText(/Counselor/).length).toBeGreaterThan(0);
    expect(await screen.findByTestId('sr-tool-cert-file_reader')).toBeInTheDocument();
    expect(screen.getByTestId('sr-section-orders')).toBeInTheDocument();
    expect(await screen.findByTestId('capability-panel')).toBeInTheDocument();
  });

  it('a thrown record read shows "Service record: Unavailable. Retry the request."; a 404 shows "Service record: Request failed. Retry the request."', async () => {
    await recordRowsShowForAReadRecord();

    serve(crewRoutes('ezri', () => { throw new TypeError('network down'); }));
    render(<ServiceRecord agentId="ezri" summary={SUMMARY} />);
    expect(await screen.findByText(UNAVAILABLE)).toBeInTheDocument();
    expect(screen.queryByText(FAILED)).toBeNull();
    expectNoRecordRows('thrown');
    cleanup();

    // The route answers 404 for a crew member it does not know (crew.py:258-261).
    serve(crewRoutes('ezri', () => json({ detail: 'Agent not found: ezri' }, 404)));
    render(<ServiceRecord agentId="ezri" summary={SUMMARY} />);
    expect(await screen.findByText(FAILED)).toBeInTheDocument();
    expect(screen.queryByText(UNAVAILABLE)).toBeNull();
    expectNoRecordRows('404');
  });

  it('Retry Service record reads the record again, and a 200 then renders the sections and removes the status', async () => {
    let reads = 0;
    const fetchMock = serve(crewRoutes('ezri', () => (++reads === 1 ? json({ detail: 'down' }, 503) : json(RECORD))));
    render(<ServiceRecord agentId="ezri" summary={SUMMARY} />);
    await screen.findByText(UNAVAILABLE);
    expect(callsTo(fetchMock, '/api/crew/ezri/record')).toHaveLength(1);

    fireEvent.click(screen.getByRole('button', { name: 'Retry Service record' }));
    expect(await screen.findByText('Developmental skills')).toBeInTheDocument();

    expect(callsTo(fetchMock, '/api/crew/ezri/record')).toHaveLength(2);
    expect(valueOf('Developmental skills')).toBe('3');
    expect(valueOf('Episodes')).toBe('12');
    // S4 (P5, S4-D7): the row is "Trust score (reported)", and the ship's number reads as a percentage.
    expect(valueOf('Trust score (reported)')).toBe('75%');
    expect(screen.queryByRole('status', { name: 'Service record status' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Retry Service record' })).toBeNull();
  });

  it('a record with a malformed member (cognitive_skills [null]; active_assignments [{ id: "w", title: 7 }]; billet.missing_qualifications [null]; tools [3]) is a failed read each time, never a render error', async () => {
    // Premise: the same record without the malformed member is read and shown.
    await recordRowsShowForAReadRecord();

    const malformed: Array<[string, Record<string, unknown>]> = [
      ['cognitive_skills [null]', { ...RECORD, cognitive_skills: [null] }],
      ['active_assignments [{ id: "w", title: 7 }]', { ...RECORD, active_assignments: [{ id: 'w', title: 7 }] }],
      ['billet.missing_qualifications [null]', { ...RECORD, billet: { ...RECORD.billet, qualified: false, missing_qualifications: [null] } }],
      ['tools [3]', { ...RECORD, tools: [3] }],
    ];
    for (const [member, body] of malformed) {
      serve(crewRoutes('ezri', () => json(body)));
      render(<ServiceRecord agentId="ezri" summary={SUMMARY} />);
      expect(await screen.findByText(FAILED), member).toBeInTheDocument();
      // A render that threw would have taken the whole page with it.
      expectNoRecordRows(member);
      expect(screen.getByRole('button', { name: 'Retry Service record' }), member).toBeInTheDocument();
      cleanup();
    }
  });

  it('without skill_count and episode_count the two rows read "Not reported" and no "0"; with skill_count 0 the row reads "0"', async () => {
    await showRecord(without(RECORD, 'skill_count', 'episode_count'));
    expect(valueOf('Developmental skills')).toBe('Not reported');
    expect(valueOf('Episodes')).toBe('Not reported');
    expect(screen.getAllByText('Not reported')).toHaveLength(2);
    expect(screen.queryByText('0')).toBeNull();
    cleanup();

    // Premise: a reported 0 is a reading of its own, and shows as "0".
    await showRecord({ ...RECORD, skill_count: 0, episode_count: 0 });
    expect(valueOf('Developmental skills')).toBe('0');
    expect(valueOf('Episodes')).toBe('0');
    expect(screen.queryByText('Not reported')).toBeNull();
  });

  it('without cognitive_skills the cognitive block reads "Not reported."; with [] it reads "None on record for this crew member."', async () => {
    // BF-1068 (#2159): both strings name the record's own list, which can differ from what the runtime serves (F-S4-3).
    await showRecord(without(RECORD, 'cognitive_skills', 'cognitive_skill_count'));
    expect(screen.getByText('Not reported.')).toBeInTheDocument();
    expect(screen.queryByText('None on record for this crew member.')).toBeNull();
    // No count: the ship did not say how many, and "(0)" would say none.
    expect(screen.getByTestId('sr-cognitive-skills-header').textContent).toBe('COGNITIVE SKILLS ON RECORD FOR THIS CREW MEMBER');
    cleanup();

    await showRecord({ ...RECORD, cognitive_skills: [], cognitive_skill_count: 0 });
    expect(screen.getByText('None on record for this crew member.')).toBeInTheDocument();
    expect(screen.queryByText('Not reported.')).toBeNull();
    expect(screen.getByTestId('sr-cognitive-skills-header').textContent).toBe('COGNITIVE SKILLS ON RECORD FOR THIS CREW MEMBER (0)');
  });

  it('without duties the block reads "Standing duties not reported."; with [] it reads "No standing duties."', async () => {
    await showRecord(without(RECORD, 'duties', 'duty_count'));
    expect(screen.getByText('Standing duties not reported.')).toBeInTheDocument();
    expect(screen.queryByText('No standing duties.')).toBeNull();
    cleanup();

    await showRecord({ ...RECORD, duties: [], duty_count: 0 });
    expect(screen.getByText('No standing duties.')).toBeInTheDocument();
    expect(screen.queryByText('Standing duties not reported.')).toBeNull();
  });

  it('active_assignments [] reads "No open assignments reported." and never "No active assignments."', async () => {
    // Premise: with an assignment on the record, it is listed and the empty line is not.
    await showRecord(RECORD);
    expect(screen.getByText('Review case file')).toBeInTheDocument();
    expect(screen.queryByText('No open assignments reported.')).toBeNull();
    cleanup();

    await showRecord({ ...RECORD, active_assignments: [] });
    expect(screen.getByText('No open assignments reported.')).toBeInTheDocument();
    expect(text()).not.toContain('No active assignments');
  });

  it('a record without billet reads "No billet reported."', async () => {
    await showRecord(without(RECORD, 'billet'));
    expect(screen.getByText('No billet reported.')).toBeInTheDocument();
    expect(text()).not.toContain('No billet assigned');
    expect(text()).not.toContain('Qualification standing not reported.');
    expect(screen.queryByTestId('sr-billet-qualified')).toBeNull();
    expect(screen.queryByTestId('sr-billet-missing')).toBeNull();
  });

  it('qualified true reads both W8 sentences and never "Fully qualified"', async () => {
    await showRecord(RECORD);
    const standing = screen.getByTestId('sr-billet-qualified');
    expect(within(standing).getByText('No failed qualification on record for Operations Officer.')).toBeInTheDocument();
    expect(within(standing).getByText('Requirements never tested are not reported here.')).toBeInTheDocument();
    expect(text()).not.toMatch(/fully qualified/i);
    expect(text()).not.toMatch(/qualified for/i);
    cleanup();

    // Without a title the line names the billet by its id.
    await showRecord({ ...RECORD, billet: { ...RECORD.billet, title: null } });
    expect(within(screen.getByTestId('sr-billet-qualified')).getByText('No failed qualification on record for ops-officer.')).toBeInTheDocument();
  });

  it('qualified false reads "Failed qualifications on record for Operations Officer:" with each name; a billet without qualified reads "Qualification standing not reported."', async () => {
    await showRecord({
      ...RECORD,
      billet: { ...RECORD.billet, qualified: false, missing_qualifications: ['warp-core-cert', 'phaser-range'] },
    });
    const failed = screen.getByTestId('sr-billet-missing');
    expect(within(failed).getByText('Failed qualifications on record for Operations Officer:')).toBeInTheDocument();
    expect(within(failed).getByText('· warp-core-cert')).toBeInTheDocument();
    expect(within(failed).getByText('· phaser-range')).toBeInTheDocument();
    expect(text()).not.toContain('Missing qualifications');
    expect(screen.queryByTestId('sr-billet-qualified')).toBeNull();
    expect(text()).not.toContain('Qualification standing not reported.');
    cleanup();

    await showRecord({ ...RECORD, billet: { billet_id: 'ops-officer', title: 'Operations Officer' } });
    expect(screen.getByText('Qualification standing not reported.')).toBeInTheDocument();
    expect(screen.queryByTestId('sr-billet-qualified')).toBeNull();
    expect(screen.queryByTestId('sr-billet-missing')).toBeNull();
  });

  it('the populations are named: the W3 heading with its count, and W13 above the Capabilities panel', async () => {
    serve(crewRoutes('ezri', () => json(RECORD), {
      '/api/agent/ezri/capabilities': () => json({
        ...CAPS,
        skills: [
          ...CAPS.skills,
          { id: 'sedate', name: 'Sedate', granted: false, source: 'restriction' },
        ],
      }),
    }));
    render(<ServiceRecord agentId="ezri" summary={SUMMARY} />);
    await screen.findByText('Developmental skills');
    // BF-1068 (#2159): the cognitive heading names the record's list, not an enabled set (F-S4-3).
    expect(screen.getByTestId('sr-cognitive-skills-header').textContent)
      .toBe('COGNITIVE SKILLS ON RECORD FOR THIS CREW MEMBER (1)');
    // The developmental count keeps its label: it names the skill framework's population.
    expect(valueOf('Developmental skills')).toBe('3');

    const panel = await screen.findByTestId('capability-panel');
    const note = screen.getByText(W13);
    expect(note.parentElement).toBe(screen.getByTestId('sr-section-capabilities'));
    // The note sits directly above the editor region that holds the panel whose SKILLS list it describes.
    // S4 (4.4, S4-D5): the editor's region wraps the panel.
    const region = screen.getByRole('region', { name: 'Capabilities editor' });
    expect(region).toContainElement(panel);
    expect(note.nextElementSibling).toBe(region);

    // The list the note describes holds the restricted skill as an Off row, after the note.
    const restricted = await screen.findByTestId('cap-row-skill-sedate');
    // S4 (4.4): the row's state is its own span; the opener names the change.
    expect(within(restricted).getByTestId('cap-state-skill-sedate').textContent).toBe('Off');
    expect(within(restricted).getByTestId('cap-toggle-skill-sedate').textContent).toBe('Grant…');
    expect(note.compareDocumentPosition(restricted) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    // S4 (4.4): the row's state is its own span; the opener names the change.
    const summarize = await screen.findByTestId('cap-row-skill-summarize');
    expect(within(summarize).getByTestId('cap-state-skill-summarize').textContent).toBe('On');
    expect(within(summarize).getByTestId('cap-toggle-skill-summarize').textContent).toBe('Restrict…');
  });

  it('tools ["web_search", "file_reader"] list as file_reader then web_search under "TOOL ACCESS (2)" with the S1a note; a record without tools reads "Tool access not reported."', async () => {
    await showRecord(RECORD);
    const access = screen.getByTestId('tool-access');
    expect(access.textContent).toContain('TOOL ACCESS (2)');
    expect(within(access).getByText(S1A_NOTE)).toBeInTheDocument();
    // The record sent web_search first; the ids come sorted.
    expect(within(access).getAllByTestId(/^tool-access-/).map((row) => row.textContent)).toEqual(['file_reader', 'web_search']);
    cleanup();

    await showRecord(without(RECORD, 'tools', 'tool_count'));
    expect(screen.getByTestId('tool-access').textContent).toBe('Tool access not reported.');
    expect(text()).not.toContain('TOOL ACCESS (');
    cleanup();

    // Premise: an empty list is a reading of its own, so "not reported" is not "none resolved".
    await showRecord({ ...RECORD, tools: [], tool_count: 0 });
    expect(screen.getByTestId('tool-access').textContent).toContain('TOOL ACCESS (0)');
    expect(screen.getByTestId('tool-access-empty').textContent).toBe('No tools at read access or higher were resolved.');
    expect(text()).not.toContain('Tool access not reported.');
  });

  it('a failed /tools read shows "Tool certifications: Request failed. Retry the request." and no "No tool certifications"; an empty list reads "No tool certifications were returned."; a 200 with a malformed member (is_restriction "no") is a failed read with no certification row', async () => {
    let reads = 0;
    const fetchMock = serve(crewRoutes('ezri', () => json(RECORD), {
      '/api/crew/ezri/tools': () => (++reads === 1 ? json({ detail: 'permission store failed' }, 500) : json({ agent_id: 'ezri', certifications: [], count: 0 })),
    }));
    render(<ServiceRecord agentId="ezri" summary={SUMMARY} />);

    expect(await screen.findByText('Tool certifications: Request failed. Retry the request.')).toBeInTheDocument();
    expect(text()).not.toContain('No tool certifications');
    expect(screen.queryByTestId('sr-tool-cert-file_reader')).toBeNull();
    // The failure is about the certifications only: the record is read and shown.
    expect(await screen.findByText('Developmental skills')).toBeInTheDocument();
    expect(screen.queryByText(UNAVAILABLE)).toBeNull();

    fireEvent.click(screen.getByRole('button', { name: 'Retry Tool certifications' }));
    expect(await screen.findByText('No tool certifications were returned.')).toBeInTheDocument();
    expect(callsTo(fetchMock, '/api/crew/ezri/tools')).toHaveLength(2);
    expect(screen.queryByText('Tool certifications: Request failed. Retry the request.')).toBeNull();
    expect(text()).not.toContain('No tool certifications.');
    cleanup();

    // A 200 whose certification member is malformed (is_restriction a string) is a failed read, never a row.
    serve(crewRoutes('ezri', () => json(RECORD), {
      '/api/crew/ezri/tools': () => json({
        agent_id: 'ezri',
        certifications: [{ grant_id: 'g-2', tool_id: 'file_reader', permission: 'read', is_restriction: 'no' }],
        count: 1,
      }),
    }));
    render(<ServiceRecord agentId="ezri" summary={SUMMARY} />);
    expect(await screen.findByText('Tool certifications: Request failed. Retry the request.')).toBeInTheDocument();
    expect(screen.queryByTestId('sr-tool-cert-file_reader')).toBeNull();
    expect(text()).not.toContain('No tool certifications');
  });

  it(`a late answer for the previous crew member never lands on the next: with agent A's record pending, rerender with agent B; B's record renders, A's answer then resolves and changes nothing, and A's request signal is aborted`, async () => {
    let answerKirk: (response: Response) => void = () => undefined;
    const kirkAnswer = new Promise<Response>((resolve) => { answerKirk = resolve; });
    const fetchMock = serve({
      ...crewRoutes('kirk', () => kirkAnswer),
      ...crewRoutes('spock', () => json({ ...RECORD, agent_id: 'spock', callsign: 'Spock', skill_count: 9 })),
    });
    const kirk = { ...SUMMARY, agent_id: 'kirk', callsign: 'Kirk' };
    const spock = { ...SUMMARY, agent_id: 'spock', callsign: 'Spock' };

    const view = render(<ServiceRecord agentId="kirk" summary={kirk} />);
    // Premise: Kirk's read is in flight and says so.
    await screen.findByText('Service record: Loading.');
    const kirkRead = callsTo(fetchMock, '/api/crew/kirk/record');
    expect(kirkRead).toHaveLength(1);
    const kirkSignal = kirkRead[0][1]?.signal as AbortSignal;
    expect(kirkSignal.aborted).toBe(false);

    view.rerender(<ServiceRecord agentId="spock" summary={spock} />);
    expect(kirkSignal.aborted).toBe(true);
    expect(await screen.findByText('Developmental skills')).toBeInTheDocument();
    expect(valueOf('Developmental skills')).toBe('9');

    // Kirk's answer arrives after Spock's record is on screen.
    await act(async () => { answerKirk(json({ ...RECORD, agent_id: 'kirk', callsign: 'Kirk', skill_count: 1 })); });

    expect(valueOf('Developmental skills')).toBe('9');
    expect(screen.getByText('Spock')).toBeInTheDocument();
    expect(screen.queryByText('Kirk')).toBeNull();
    expect(screen.queryByRole('status', { name: 'Service record status' })).toBeNull();
  });

  it(`the vision toggle is hidden while a crew member's record loads, never showing the previous member's value, after a failed record read it seeds from the summary, on a return to a member while another's read is pending, and on Retry`, async () => {
    let answerSpock: (response: Response) => void = () => undefined;
    const spockAnswer = new Promise<Response>((resolve) => { answerSpock = resolve; });
    const fetchMock = serve({
      ...crewRoutes('kirk', () => json({ ...RECORD, agent_id: 'kirk', vision_capable: true })),
      ...crewRoutes('spock', () => spockAnswer),
      ...crewRoutes('uhura', () => json({ detail: 'down' }, 503)),
      ...crewRoutes('worf', () => json({ detail: 'down' }, 503)),
    });
    const member = (id: string, extra: Record<string, unknown> = {}) => ({ ...SUMMARY, agent_id: id, callsign: id, ...extra });

    const view = render(<ServiceRecord agentId="kirk" summary={member('kirk')} />);
    // S4 (P5, S4-D5): the value is read from sr-vision-state; the sr-vision-toggle checks below stay (the opener and the state render together).
    expect((await screen.findByTestId('sr-vision-state')).textContent).toBe('Granted');

    view.rerender(<ServiceRecord agentId="spock" summary={member('spock')} />);
    // Spock's record is pending: no toggle, and certainly not Kirk's "Granted".
    expect(screen.queryByTestId('sr-vision-toggle')).toBeNull();
    await waitFor(() => expect(callsTo(fetchMock, '/api/crew/spock/record')).toHaveLength(1));
    expect(screen.queryByTestId('sr-vision-toggle')).toBeNull();
    await act(async () => { answerSpock(json({ ...RECORD, agent_id: 'spock', vision_capable: false })); });
    expect((await screen.findByTestId('sr-vision-state')).textContent).toBe('Off');

    // A failed record read seeds the toggle from the roster summary.
    view.rerender(<ServiceRecord agentId="uhura" summary={member('uhura', { vision_capable: true })} />);
    expect(screen.queryByTestId('sr-vision-toggle')).toBeNull();
    await screen.findByText(UNAVAILABLE);
    expect((await screen.findByTestId('sr-vision-state')).textContent).toBe('Granted');

    // With no summary value either, there is nothing to seed and no toggle.
    view.rerender(<ServiceRecord agentId="worf" summary={member('worf')} />);
    await screen.findByText(UNAVAILABLE);
    expect(callsTo(fetchMock, '/api/crew/worf/record')).toHaveLength(1);
    expect(screen.queryByTestId('sr-vision-toggle')).toBeNull();

    // A return to a member while another's read is pending, and a second read of the member just left: the seed from
    // the earlier read is not shown while the new read is pending, and the settled read replaces it.
    let kirkReads = 0;
    let answerKirk: (response: Response) => void = () => undefined;
    const kirkSecond = new Promise<Response>((resolve) => { answerKirk = resolve; });
    let answerSpockLate: (response: Response) => void = () => undefined;
    const spockLate = new Promise<Response>((resolve) => { answerSpockLate = resolve; });
    let uhuraReads = 0;
    let answerUhura: (response: Response) => void = () => undefined;
    const uhuraSecond = new Promise<Response>((resolve) => { answerUhura = resolve; });
    const again = serve({
      ...crewRoutes('kirk', () => (++kirkReads === 1 ? json({ ...RECORD, agent_id: 'kirk', vision_capable: true }) : kirkSecond)),
      ...crewRoutes('spock', () => spockLate),
      ...crewRoutes('uhura', () => (++uhuraReads === 1 ? json({ detail: 'down' }, 503) : uhuraSecond)),
    });

    view.rerender(<ServiceRecord agentId="kirk" summary={member('kirk')} />);
    expect((await screen.findByTestId('sr-vision-state')).textContent).toBe('Granted');
    view.rerender(<ServiceRecord agentId="spock" summary={member('spock')} />);
    await waitFor(() => expect(callsTo(again, '/api/crew/spock/record')).toHaveLength(1));
    view.rerender(<ServiceRecord agentId="kirk" summary={member('kirk')} />);
    await waitFor(() => expect(callsTo(again, '/api/crew/kirk/record')).toHaveLength(2));
    // Kirk's second read is pending: the seed from his first read ("Granted") is not shown.
    expect(screen.queryByTestId('sr-vision-toggle')).toBeNull();
    await act(async () => { answerKirk(json({ ...RECORD, agent_id: 'kirk', vision_capable: false })); });
    await waitFor(() => expect(screen.getByTestId('sr-vision-state').textContent).toBe('Off'));
    // Spock's late answer, for a read that was abandoned, changes nothing.
    await act(async () => { answerSpockLate(json({ ...RECORD, agent_id: 'spock', vision_capable: true })); });
    expect(screen.getByTestId('sr-vision-state').textContent).toBe('Off');

    // Retry: after a failed read the toggle shows the summary's value; while the second read pends it is absent.
    view.rerender(<ServiceRecord agentId="uhura" summary={member('uhura', { vision_capable: true })} />);
    await screen.findByText(UNAVAILABLE);
    expect((await screen.findByTestId('sr-vision-state')).textContent).toBe('Granted');
    fireEvent.click(screen.getByRole('button', { name: 'Retry Service record' }));
    await waitFor(() => expect(callsTo(again, '/api/crew/uhura/record')).toHaveLength(2));
    expect(screen.queryByTestId('sr-vision-toggle')).toBeNull();
    await act(async () => { answerUhura(json({ ...RECORD, agent_id: 'uhura', vision_capable: false })); });
    await waitFor(() => expect(screen.getByTestId('sr-vision-state').textContent).toBe('Off'));
  });

  it(`late certification and standing-orders answers for the previous crew member never land on the next: with agent A's two reads pending, rerender with agent B; B's rows and tiers render, A's answers then resolve and change nothing, and A's two request signals are aborted`, async () => {
    const kirkTools = held();
    const kirkOrders = held();
    const fetchMock = serve({
      ...crewRoutes('kirk', () => json({ ...RECORD, agent_id: 'kirk', callsign: 'Kirk' }), {
        '/api/crew/kirk/tools': () => kirkTools.response,
        '/api/crew/kirk/standing-orders': () => kirkOrders.response,
      }),
      ...crewRoutes('spock', () => json({ ...RECORD, agent_id: 'spock', callsign: 'Spock' }), {
        '/api/crew/spock/tools': () => json({
          agent_id: 'spock',
          certifications: [{ grant_id: 'g-spock', tool_id: 'web_search', permission: 'read', is_restriction: false }],
          count: 1,
        }),
        '/api/crew/spock/standing-orders': () => json({
          agent_id: 'spock', agent_type: 'counselor', tiers: [{ tier: 'ship', present: true, text: 'Spock ship order' }],
        }),
      }),
    });

    const view = render(<ServiceRecord agentId="kirk" summary={{ ...SUMMARY, agent_id: 'kirk', callsign: 'Kirk' }} />);
    // Premise: both of Kirk's reads are in flight, and the certifications say so.
    await screen.findByText('Tool certifications: Loading.');
    await waitFor(() => expect(callsTo(fetchMock, '/api/crew/kirk/standing-orders')).toHaveLength(1));
    const signalOf = (path: string) => callsTo(fetchMock, path)[0][1]?.signal as AbortSignal;
    expect(callsTo(fetchMock, '/api/crew/kirk/tools')).toHaveLength(1);
    expect(signalOf('/api/crew/kirk/tools').aborted).toBe(false);
    expect(signalOf('/api/crew/kirk/standing-orders').aborted).toBe(false);

    view.rerender(<ServiceRecord agentId="spock" summary={{ ...SUMMARY, agent_id: 'spock', callsign: 'Spock' }} />);
    expect(signalOf('/api/crew/kirk/tools').aborted).toBe(true);
    expect(signalOf('/api/crew/kirk/standing-orders').aborted).toBe(true);
    // Premise: Spock's own answers are on screen before Kirk's arrive.
    expect(await screen.findByTestId('sr-tool-cert-web_search')).toBeInTheDocument();
    expect(await screen.findByText('Spock ship order')).toBeInTheDocument();

    await act(async () => {
      kirkTools.answer(json({
        agent_id: 'kirk',
        certifications: [{ grant_id: 'g-kirk', tool_id: 'file_reader', permission: 'read', is_restriction: false }],
        count: 1,
      }));
      kirkOrders.answer(json({
        agent_id: 'kirk', agent_type: 'counselor', tiers: [{ tier: 'federation', present: true, text: 'Kirk federation order' }],
      }));
    });

    expect(screen.getByTestId('sr-tool-cert-web_search')).toBeInTheDocument();
    expect(screen.queryByTestId('sr-tool-cert-file_reader')).toBeNull();
    expect(text()).not.toContain('Tool certifications:');
    expect(screen.getByText('Spock ship order')).toBeInTheDocument();
    expect(screen.queryByTestId('sr-order-tier-federation')).toBeNull();
    expect(text()).not.toContain('Kirk federation order');
  });

  it(`a failed vision write for the previous crew member settles after the next member's record is shown and leaves the next member's toggle and value as they are`, async () => {
    const kirkWrite = held();
    const fetchMock = serve({
      ...crewRoutes('kirk', () => json({ ...RECORD, agent_id: 'kirk', vision_capable: false }), {
        '/api/agent/kirk/vision-capability/set': () => kirkWrite.response,
      }),
      ...crewRoutes('spock', () => json({ ...RECORD, agent_id: 'spock', vision_capable: true })),
    });
    const member = (id: string) => ({ ...SUMMARY, agent_id: id, callsign: id });

    const view = render(<ServiceRecord agentId="kirk" summary={member('kirk')} />);
    expect((await screen.findByTestId('sr-vision-state')).textContent).toBe('Off');
    // S4 (P5, S4-D5): the press opens the draft; Apply sends the write, which is held here.
    fireEvent.click(screen.getByTestId('sr-vision-toggle'));
    fireEvent.click(await screen.findByTestId('sr-vision-draft-confirm'));
    // Premise: Kirk's write is in flight, and nothing shows optimistically: his state still reports Off.
    await waitFor(() => expect(callsTo(fetchMock, '/api/agent/kirk/vision-capability/set')).toHaveLength(1));
    expect(screen.getByTestId('sr-vision-state').textContent).toBe('Off');

    view.rerender(<ServiceRecord agentId="spock" summary={member('spock')} />);
    await waitFor(() => expect(callsTo(fetchMock, '/api/crew/spock/record')).toHaveLength(1));
    // Premise: Spock's record has settled and his state shows his value, which differs from Kirk's.
    await waitFor(() => expect(screen.getByTestId('sr-vision-state').textContent).toBe('Granted'));

    await act(async () => { kirkWrite.answer(json({ detail: 'write failed' }, 500)); });

    // The titles of the old toggle are gone (S4-D5), so Spock's state is read from its own span alone.
    expect(screen.getByTestId('sr-vision-state').textContent).toBe('Granted');
  });

  it('a record whose callsign, department, rank, lifecycle_state, agency_level, trust, billet title or duty cron is an object, or whose assignment status is an object, is a failed read, never a render error', async () => {
    const VALID = 'PROBE-VALID';
    const withAssignmentStatus = (status: unknown) => ({
      ...RECORD, active_assignments: [{ id: 'w-2', title: 'Audit the log', status }],
    });
    // display_name is the one text field of the record the page never prints, so it has no sub-scenario.
    const scenarios: Array<[string, (value: unknown) => Record<string, unknown>]> = [
      ['callsign', (value) => ({ ...RECORD, callsign: value })],
      ['department', (value) => ({ ...RECORD, department: value })],
      ['rank', (value) => ({ ...RECORD, rank: value })],
      ['lifecycle_state', (value) => ({ ...RECORD, lifecycle_state: value })],
      ['agency_level', (value) => ({ ...RECORD, agency_level: value })],
      ['trust', (value) => ({ ...RECORD, trust: value })],
      ['billet.title', (value) => ({ ...RECORD, billet: { ...RECORD.billet, title: value } })],
      ['duties[0].cron', (value) => ({ ...RECORD, duties: [{ ...RECORD.duties[0], cron: value }] })],
      ['active_assignments[0].status', withAssignmentStatus],
    ];
    for (const [field, build] of scenarios) {
      // Premise: the same record with a text value in this field is read and prints that value.
      await showRecord(build(VALID));
      expect(text(), `${field} valid`).toContain(VALID);
      cleanup();

      serve(crewRoutes('ezri', () => json(build({}))));
      render(<ServiceRecord agentId="ezri" summary={SUMMARY} />);
      expect(await screen.findByText(FAILED), field).toBeInTheDocument();
      // A render that threw would have taken the whole page with it.
      expectNoRecordRows(field);
      expect(screen.getByRole('button', { name: 'Retry Service record' }), field).toBeInTheDocument();
      cleanup();
    }
  });
});
