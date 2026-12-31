/** BF-1132 (#2034 F329, F330, X8): the other Personnel writes carry the page's crew-scope token, and the Role picker, the Skill
 * Library and Tool Certifications say when a read failed. The real components with fetch stubbed; the answers have the shapes of
 * src/probos/routers/crew.py, skills.py, tools.py and agents.py. An Apply or a Retire is held for the page's lifetime, by its row,
 * so each case uses its own ids. */
import { Profiler } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import { refusalMessage } from '../../crew/accessDraft';
import { CapabilityPanel } from '../../profile/CapabilityPanel';
import { ProfileHealthTab } from '../../profile/ProfileHealthTab';
import type { Agent, AgentProfileData } from '../../../store/types';
import RolePicker from '../RolePicker';
import ServiceRecord from '../ServiceRecord';
import SkillLibrary from '../SkillLibrary';
import ToolCertifications from '../ToolCertifications';

type Answer = () => Response | Promise<Response>;
interface Call { at: string; token: string | null; contentType: string | null; body: unknown }

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

/** The vessel: `METHOD url` takes the next answer of its list (the last one repeats). An unscripted request answers 404. */
function vessel(script: Record<string, Answer[]>): Call[] {
  const calls: Call[] = [];
  const served = new Map<string, number>();
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const at = `${init?.method ?? 'GET'} ${String(input)}`;
    const headers = new Headers(init?.headers);
    calls.push({
      at, token: headers.get('Authorization'), contentType: headers.get('Content-Type'),
      body: init?.body ? JSON.parse(String(init.body)) : null,
    });
    const list = script[at];
    if (list === undefined) return json({ detail: 'not stubbed' }, 404);
    const n = served.get(at) ?? 0;
    served.set(at, n + 1);
    return list[Math.min(n, list.length - 1)]();
  }));
  return calls;
}

const sent = (calls: Call[], at: string): Call[] => calls.filter((call) => call.at === at);

/** An answer the case gives by hand. Giving it again does nothing, so a case with two of them gives both in one outer `finally`. */
function hold(response: Response): { answer: Answer; release: () => Promise<void> } {
  let give: (value: Response) => void = () => {};
  const promise = new Promise<Response>((done) => { give = done; });
  return { answer: () => promise, release: () => act(async () => { give(response); }) };
}

/** Time for an answer to land, before an assertion that it changed nothing. */
const settle = (): Promise<void> => act(async () => { await new Promise((done) => { setTimeout(done, 50); }); });

const click = async (testId: string): Promise<void> => { fireEvent.click(await screen.findByTestId(testId)); };
const fill = (testId: string, value: string): void => { fireEvent.change(screen.getByTestId(testId), { target: { value } }); };
/** Selects crew member `id` once the roster lists it. */
async function choose(testId: string, id: string): Promise<void> {
  await screen.findByRole('option', { name: `Crew ${id}` });
  fill(testId, id);
}

const role = (id: string): object => ({
  role_id: id, agent_type: 'yeoman', callsign: '', title: `Role ${id}`, department: 'operations',
  skills: [{ id: 'duty', min_proficiency: 3 }], tools: ['read_file'], capabilities: [],
});
const roles = (...ids: string[]): Response => json({ roles: ids.map(role) });
const applied = (agent: string, id: string): Response => json({
  agent_id: agent, applied_role: id, agent_type: 'yeoman', skills_acquired: ['duty'], tools_granted: ['read_file', 'grep'],
});
const crew = (...ids: string[]): Response => json({
  crew: ids.map((id) => ({ agent_id: id, agent_type: 'yeoman', callsign: `Crew ${id}`, post: null, department: null })), count: ids.length,
});
const definition = (id: string): object => ({
  skill_id: id, name: `Skill ${id}`, category: 'role', description: '', domain: '*', prerequisites: [], decay_rate_days: 14, origin: 'designed',
});
const definitions = (...ids: string[]): Response => json({ definitions: ids.map(definition), count: ids.length });
const catalog = (): Response => json({
  tools: [{
    tool_id: 'file_reader', name: 'File Reader', tool_type: 'deterministic_function', description: 'Read files.', domain: '*',
    department: 'science', enabled: true,
  }],
  count: 1,
});
const certs = (...grants: string[]): Response => json({
  agent_id: 'c1',
  certifications: grants.map((id) => ({
    grant_id: id, tool_id: 'file_reader', permission: 'read', is_restriction: false, reason: 'Duty', issued_by: 'captain',
  })),
  count: grants.length,
});

const ROLES = 'GET /api/crew/roles';
const ROSTER = 'GET /api/crew/roster';
const TOOLS = 'GET /api/tools';
const C1_TOOLS = 'GET /api/crew/c1/tools';
const LIST = 'GET /api/skills/definitions';
const ACQUIRED = 'GET /api/skills/definitions?category=acquired';
const CREATE = 'POST /api/skills/definitions';
const SHOP: Record<string, Answer[]> = { [TOOLS]: [catalog], [ROSTER]: [() => crew('c1', 'c2')] };

const AGENT: Agent = {
  id: 'c1', agentType: 'CognitiveAgent', callsign: 'Ezri', displayName: 'Counselor', pool: 'crew', state: 'active',
  confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
};
const PROFILE: AgentProfileData = {
  id: 'c1', agentType: 'CognitiveAgent', callsign: 'Ezri', displayName: 'Counselor', rank: 'lieutenant', agencyLevel: 'autonomous',
  department: 'medical', personality: {}, specialization: ['counseling'], trust: 0.62, trustHistory: [0.5], confidence: 0.8,
  state: 'active', tier: 'domain', pool: 'crew', hebbianConnections: [], memoryCount: 0, uptime: 0, proactiveCooldown: 300, isCrew: true,
};

const REFUSED = "The token in this page's address was refused. Nothing was sent.";

interface Site { control: string; at: string; body: object | null; reads: Record<string, Answer[]>; view: React.JSX.Element; press: () => Promise<void> }

const SITES: Site[] = [
  {
    control: 'Apply', at: 'POST /api/crew/c1/apply-role', body: { role_id: 'w1' }, view: <RolePicker />,
    reads: { [ROLES]: [() => roles('w1')], [ROSTER]: [() => crew('c1')] },
    press: async () => { await choose('role-agent-select', 'c1'); await click('role-apply-w1'); },
  },
  {
    control: 'Create', at: CREATE, view: <SkillLibrary />, reads: { [LIST]: [() => definitions()] },
    body: { skill_id: 'w1-new', name: 'New skill', category: 'role', description: '', domain: '*', prerequisites: [], decay_rate_days: 14 },
    press: async () => {
      await click('skill-new');
      fill('skill-form-id', 'w1-new');
      fill('skill-form-name', 'New skill');
      await click('skill-form-submit');
    },
  },
  {
    control: 'Save', at: 'PUT /api/skills/definitions/w1-save', view: <SkillLibrary />, reads: { [LIST]: [() => definitions('w1-save')] },
    body: {
      skill_id: 'w1-save', name: 'Skill w1-save', category: 'role', description: '', domain: '*', prerequisites: [], decay_rate_days: 14,
      origin: 'designed',
    },
    press: async () => { await click('skill-edit-w1-save'); await click('skill-form-submit'); },
  },
  {
    control: 'Retire', at: 'DELETE /api/skills/definitions/w1-retire', body: null, view: <SkillLibrary />,
    reads: { [LIST]: [() => definitions('w1-retire')] },
    press: async () => { await click('skill-delete-w1-retire'); await click('skill-delete-confirm-w1-retire'); },
  },
  {
    control: 'Certify', at: 'POST /api/crew/c1/tools', view: <ToolCertifications />, reads: { ...SHOP, [C1_TOOLS]: [() => certs()] },
    body: { tool_id: 'file_reader', permission: 'read', reason: '', is_restriction: false },
    press: async () => {
      await choose('tool-agent-select', 'c1');
      await screen.findByTestId('tool-cert-empty');
      await screen.findByRole('option', { name: 'File Reader' });
      fill('tool-grant-tool', 'file_reader');
      await click('tool-grant-submit');
      await click('tool-cert-draft-confirm');
    },
  },
  {
    control: 'Revoke', at: 'DELETE /api/crew/c1/tools/g1', body: null, view: <ToolCertifications />,
    reads: { ...SHOP, [C1_TOOLS]: [() => certs('g1')] },
    press: async () => {
      await choose('tool-agent-select', 'c1');
      await click('tool-revoke-g1');
      await click('tool-cert-draft-confirm');
    },
  },
  {
    control: 'Grant vision', at: 'POST /api/agent/c1/vision-capability/set', view: <ServiceRecord agentId="c1" summary={null} />,
    body: { enabled: true, reason: 'Captain granted ambient vision' },
    reads: { 'GET /api/crew/c1/record': [() => json({ agent_id: 'c1', callsign: 'Crew c1', vision_capable: false })] },
    press: async () => { await click('sr-vision-toggle'); await click('sr-vision-draft-confirm'); },
  },
  {
    control: 'Capability', at: 'POST /api/agent/c1/capabilities/set', view: <CapabilityPanel agentId="c1" />,
    body: { kind: 'skill', id: 'summarize', enabled: false, reason: 'Captain disabled capability' },
    reads: {
      'GET /api/agent/c1/capabilities': [() => json({
        tools: [], skills: [{ id: 'summarize', name: 'Summarize', granted: true, source: 'grant' }], mesh_intents: [],
      })],
    },
    press: async () => { await click('cap-toggle-skill-summarize'); await click('cap-draft-confirm'); },
  },
  {
    control: 'Think interval', at: 'PUT /api/agent/c1/proactive-cooldown', body: { cooldown: 330 },
    view: <ProfileHealthTab profileData={PROFILE} agent={AGENT} />,
    reads: { 'GET /api/agent/c1/profile': [() => json(PROFILE)] },
    press: async () => {
      fireEvent.change(screen.getByRole('slider', { name: 'Proactive think interval' }), { target: { value: '330' } });
      await click('cooldown-draft-confirm');
    },
  },
];

interface ReadCase {
  read: string; label: string; at: string; view: React.JSX.Element; others: Record<string, Answer[]>; open: () => Promise<void>;
  bad: object; good: Answer; none: string | null; panel: () => HTMLElement; shown: () => Promise<HTMLElement>;
}
const nothing = async (): Promise<void> => {};
const region = (): HTMLElement => screen.getByRole('region', { name: 'Tool qualifications' });

const READS: ReadCase[] = [
  {
    read: 'definitions', label: 'Skill definitions', at: LIST, view: <SkillLibrary />, others: {}, open: nothing,
    bad: { definitions: [{ ...definition('r1'), category: 'constructor' }] }, good: () => definitions('r1'), none: 'No skill definitions.',
    panel: () => screen.getByTestId('skill-library'), shown: () => screen.findByText('Skill r1'),
  },
  {
    read: 'roles', label: 'Roles', at: ROLES, view: <RolePicker />, others: { [ROSTER]: [() => crew('c1')] }, open: nothing,
    bad: { roles: [{ role_id: 'r1' }] }, good: () => roles('r1'), none: 'No roles available.',
    panel: () => screen.getByTestId('role-picker'), shown: () => screen.findByTestId('role-r1'),
  },
  {
    read: 'roles-roster', label: 'Crew roster', at: ROSTER, view: <RolePicker />, others: { [ROLES]: [() => roles('r1')] }, open: nothing,
    bad: { crew: [{ callsign: 'x' }] }, good: () => crew('c1'), none: null,
    panel: () => screen.getByTestId('role-picker'), shown: () => screen.findByRole('option', { name: 'Crew c1' }),
  },
  {
    read: 'catalog', label: 'Tool catalog', at: TOOLS, view: <ToolCertifications />, others: { [ROSTER]: [() => crew('c1')] }, open: nothing,
    bad: { tools: [{ name: 'x' }] }, good: catalog, none: null,
    panel: region, shown: () => screen.findByRole('option', { name: 'File Reader' }),
  },
  {
    read: 'certs-roster', label: 'Crew roster', at: ROSTER, view: <ToolCertifications />, others: { [TOOLS]: [catalog] }, open: nothing,
    bad: { crew: [{ callsign: 'x' }] }, good: () => crew('c1'), none: null,
    panel: region, shown: () => screen.findByRole('option', { name: 'Crew c1' }),
  },
  {
    read: 'certifications', label: 'Tool certifications', at: C1_TOOLS, view: <ToolCertifications />, others: SHOP,
    open: () => choose('tool-agent-select', 'c1'),
    bad: { certifications: [{ grant_id: 'g1', tool_id: 'file_reader', permission: 'read', is_restriction: false, reason: {} }] },
    good: () => certs('g1'), none: 'No tool certifications.',
    panel: region, shown: () => screen.findByTestId('tool-cert-g1'),
  },
];

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState(null, '', '/');
});

describe('The other Personnel writes (BF-1132)', () => {
  it.each(SITES)("W-1 $control: the write carries the page's token; a refused token shows its words and reads nothing again", async (site) => {
    const calls = vessel({ ...site.reads, [site.at]: [() => json({ detail: 'invalid_token' }, 401)] });
    window.history.replaceState(null, '', '/?token=tok-1');
    render(site.view);
    await site.press();
    await waitFor(() => expect(sent(calls, site.at)).toHaveLength(1));
    expect(sent(calls, site.at)).toEqual([{
      at: site.at, token: 'Bearer tok-1', contentType: site.body === null ? null : 'application/json', body: site.body,
    }]);

    expect(await screen.findByText(REFUSED)).toBeInTheDocument();
    await settle();
    expect(calls[calls.length - 1].at).toBe(site.at);
  });

  it('W-2 Apply: each answer that does not confirm shows its words under its own role, and a confirmed one shows what was applied', async () => {
    const may = 'The role may still have been applied.';
    const steps: Array<[string, Answer, string]> = [
      ['w2-gone', () => json({ detail: 'Role not found: w2-gone' }, 404), 'The vessel did not confirm Apply (404: Role not found: w2-gone).'],
      ['w2-down', () => json({ detail: 'acm_unavailable' }, 503), 'The vessel did not confirm Apply (503: acm_unavailable).'],
      ['w2-error', () => new Response('Internal Server Error', { status: 500 }), `The vessel did not confirm Apply (500). ${may}`],
      ['w2-none', () => { throw new TypeError('Failed to fetch'); }, `Apply got no answer from the vessel. ${may}`],
      ['w2-silent', () => json({}), "The vessel's answer does not say that the role was applied."],
    ];
    const at = 'POST /api/crew/w2/apply-role';
    const calls = vessel({
      [ROLES]: [() => roles(...steps.map(([id]) => id), 'w2-good')],
      [ROSTER]: [() => crew('w2')],
      [at]: [...steps.map(([, answer]) => answer), () => applied('w2', 'w2-good')],
    });
    render(<RolePicker />);
    await choose('role-agent-select', 'w2');
    for (const [id, , words] of steps) {
      await click(`role-apply-${id}`);
      expect(sent(calls, at).map((call) => call.body).pop(), id).toEqual({ role_id: id });
      expect((await screen.findByTestId(`role-note-${id}`)).textContent, id).toBe(words);
    }

    await click('role-apply-w2-good');
    expect(sent(calls, at)).toHaveLength(6);
    expect((await screen.findByTestId('role-result-w2-good')).textContent).toBe('Applied — 1 skills, 2 tools granted.');
    expect(screen.queryByTestId('role-note-w2-good')).toBeNull();
    expect(screen.getByTestId('role-note-w2-gone').textContent).toBe(steps[0][2]);
  });

  it('W-3 Apply: pending and focusable while it runs, one request for a press, and a late answer shows nothing under another crew member', async () => {
    const at = 'POST /api/crew/w3-a/apply-role';
    const refused = hold(json({ detail: 'acm_unavailable' }, 503));
    const good = hold(applied('w3-a', 'w3'));
    const calls = vessel({ [ROLES]: [() => roles('w3')], [ROSTER]: [() => crew('w3-a', 'w3-b')], [at]: [refused.answer, good.answer] });
    render(<RolePicker />);
    await choose('role-agent-select', 'w3-a');
    const button = await screen.findByTestId('role-apply-w3');
    try {
      fireEvent.click(button);
      expect(sent(calls, at)).toHaveLength(1);
      expect(button).toHaveAttribute('aria-busy', 'true');
      expect(button).toBeEnabled();
      fireEvent.click(button);
      expect(sent(calls, at)).toHaveLength(1);
      await choose('role-agent-select', 'w3-b');
      expect(button).not.toHaveAttribute('aria-busy');
      await refused.release();
      await settle();
      expect(screen.queryByTestId('role-note-w3')).toBeNull();
      expect(screen.queryByTestId('role-error')).toBeNull();

      await choose('role-agent-select', 'w3-a');
      expect((await screen.findByTestId('role-note-w3')).textContent).toBe('The vessel did not confirm Apply (503: acm_unavailable).');
      fireEvent.click(button);
      expect(sent(calls, at)).toHaveLength(2);
      await choose('role-agent-select', 'w3-b');
      await good.release();
      await settle();
      expect(screen.queryByTestId('role-result-w3')).toBeNull();
      expect(screen.queryByTestId('role-note-w3')).toBeNull();
    } finally {
      await refused.release();
      await good.release();
    }
  });

  it('W-4 Retire: pending while it runs, its words stay on its own row, another armed Retire stays armed, and only an OK answer reads the list again', async () => {
    const at = 'DELETE /api/skills/definitions/w4-a';
    const other = 'DELETE /api/skills/definitions/w4-b';
    const inUse = "Skill 'w4-a' is in use by 3 agent(s) and cannot be deleted";
    const held = hold(json({ detail: inUse }, 400));
    const calls = vessel({
      [LIST]: [() => definitions('w4-a', 'w4-b'), () => definitions('w4-a')],
      [at]: [held.answer, () => json({})],
      [other]: [() => json({ deleted: true, skill_id: 'w4-b' })],
    });
    render(<SkillLibrary />);
    await click('skill-delete-w4-a');
    try {
      await click('skill-delete-confirm-w4-a');
      expect(sent(calls, at)).toHaveLength(1);
      const confirm = screen.getByTestId('skill-delete-confirm-w4-a');
      expect(confirm).toHaveAttribute('aria-busy', 'true');
      fireEvent.click(confirm);
      expect(sent(calls, at)).toHaveLength(1);
      await click('skill-delete-w4-b');
      expect(screen.getByTestId('skill-delete-confirm-w4-b')).toBeInTheDocument();
    } finally {
      await held.release();
    }
    const words = `The vessel did not confirm Retire (400: ${inUse}).`;
    const note = await within(screen.getByTestId('skill-row-w4-a')).findByTestId('skill-row-error-w4-a');
    expect(note.textContent).toBe(words);
    await settle();
    expect(sent(calls, LIST)).toHaveLength(1);
    expect(screen.getByTestId('skill-delete-w4-a')).not.toHaveAttribute('aria-busy');
    expect(screen.getByTestId('skill-delete-confirm-w4-b')).toBeInTheDocument();

    await click('skill-delete-confirm-w4-b');
    expect(sent(calls, other)).toHaveLength(1);
    await waitFor(() => expect(screen.queryByTestId('skill-row-w4-b')).toBeNull());
    expect(sent(calls, LIST)).toHaveLength(2);
    expect(screen.getByTestId('skill-row-error-w4-a').textContent).toBe(words);

    await click('skill-delete-w4-a');
    await click('skill-delete-confirm-w4-a');
    expect(sent(calls, at)).toHaveLength(2);
    await waitFor(() => expect(screen.getByTestId('skill-row-error-w4-a').textContent)
      .toBe("The vessel's answer does not say that the skill was retired."));
    await settle();
    expect(sent(calls, LIST)).toHaveLength(3);
  });

  it.each([
    { control: 'Create', at: CREATE, status: 400, reason: "Skill 'w5-new' already exists", done: 'created' },
    { control: 'Save', at: 'PUT /api/skills/definitions/w5-old', status: 404, reason: 'Skill not found: w5-old', done: 'saved' },
  ])('W-5 $control: the form keeps what was typed and says what was not confirmed; a confirmed one closes it and reads the list again', async ({
    control, at, status, reason, done,
  }) => {
    const may = `The skill may still have been ${done}.`;
    const calls = vessel({
      [LIST]: [() => definitions('w5-old')],
      [at]: [
        () => json({ detail: reason }, status), () => new Response('Internal Server Error', { status: 500 }),
        () => { throw new TypeError('Failed to fetch'); }, () => json(definition('w5-old')),
      ],
    });
    render(<SkillLibrary />);
    await screen.findByTestId('skill-row-w5-old');
    if (control === 'Create') {
      await click('skill-new');
      fill('skill-form-id', 'w5-new');
    } else {
      await click('skill-edit-w5-old');
    }
    fill('skill-form-name', 'Typed name');
    const words = [
      `The vessel did not confirm ${control} (${status}: ${reason}).`,
      `The vessel did not confirm ${control} (500). ${may}`,
      `${control} got no answer from the vessel. ${may}`,
    ];
    for (const [n, text] of words.entries()) {
      await click('skill-form-submit');
      expect(sent(calls, at)).toHaveLength(n + 1);
      await waitFor(() => expect(screen.getByTestId('skill-form-error').textContent).toBe(text));
      expect(screen.getByTestId('skill-form-name')).toHaveValue('Typed name');
      expect(sent(calls, LIST)).toHaveLength(1);
    }

    await click('skill-form-submit');
    expect(sent(calls, at)).toHaveLength(4);
    await waitFor(() => expect(screen.queryByTestId('skill-form')).toBeNull());
    await settle();
    expect(sent(calls, LIST)).toHaveLength(2);
  });

  it('W-6 a draft refused by the crew-scope check says so; any other 401 or 403 is left to the fresh read', () => {
    const of = (status: number, detail: string): string | null => refusalMessage({ status, detail, body: { detail } });
    expect(of(401, 'missing_or_malformed_authorization'))
      .toBe('The vessel requires its crew-scope token: open the HXI with it. Nothing was sent.');
    expect(of(401, 'invalid_token')).toBe(REFUSED);
    expect(of(403, 'crew_scope_token_unavailable')).toBe('The crew-scope token cannot be read on the vessel. Nothing was sent.');
    expect(of(401, 'other')).toBeNull();
    expect(of(403, 'other')).toBeNull();
    expect(of(503, 'Registry offline')).toBe('Unavailable: Registry offline. Nothing changed; Apply can be tried again.');
  });
});

describe('The other Personnel reads (BF-1132)', () => {
  it.each(READS)('R-1 $read: Loading, then the failure with Retry, never an empty list; Retry keeps focus in the panel, and the data shows', async (item) => {
    const down = hold(json({ detail: 'down' }, 503));
    const unreadable = hold(json(item.bad));
    const calls = vessel({ ...item.others, [item.at]: [down.answer, unreadable.answer, item.good] });
    const status = (): string | null => screen.queryByRole('status', { name: `${item.label} status` })?.textContent ?? null;
    const notEmpty = (): void => { if (item.none !== null) expect(screen.queryByText(item.none)).toBeNull(); };
    try {
      render(item.view);
      await item.open();
      await waitFor(() => expect(sent(calls, item.at)).toHaveLength(1));
      expect(status()).toBe(`${item.label}: Loading.`);
      notEmpty();
      await down.release();
      await waitFor(() => expect(status()).toBe(`${item.label}: Unavailable. Retry the request.`));
      notEmpty();

      fireEvent.click(screen.getByRole('button', { name: `Retry ${item.label}` }));
      expect(sent(calls, item.at)).toHaveLength(2);
      expect(item.panel()).toHaveFocus();
      expect(status()).toBe(`${item.label}: Loading.`);
      notEmpty();
      await unreadable.release();
      await waitFor(() => expect(status()).toBe(`${item.label}: Request failed. Retry the request.`));
      notEmpty();

      fireEvent.click(screen.getByRole('button', { name: `Retry ${item.label}` }));
      expect(await item.shown()).toBeInTheDocument();
      expect(status()).toBeNull();
    } finally {
      await down.release();
      await unreadable.release();
    }
  });

  it('R-2 a Create confirmed after the category changed reads the shown category again, and its rows never show under another category', async () => {
    const held = hold(json(definition('r2-new')));
    const calls = vessel({ [LIST]: [() => definitions('r2-all')], [ACQUIRED]: [() => definitions('r2-acq')], [CREATE]: [held.answer] });
    const wrong: boolean[] = [];
    const look = (): void => {
      const shown = (screen.getByTestId('skill-filter-category') as HTMLSelectElement).value;
      wrong.push(shown === 'acquired' && screen.queryByTestId('skill-row-r2-all') !== null);
    };
    render(<Profiler id="skill-library" onRender={look}><SkillLibrary /></Profiler>);
    await screen.findByTestId('skill-row-r2-all');
    await click('skill-new');
    fill('skill-form-id', 'r2-new');
    fill('skill-form-name', 'New skill');
    try {
      await click('skill-form-submit');
      expect(sent(calls, CREATE)).toHaveLength(1);
      fill('skill-filter-category', 'acquired');
      expect(await screen.findByTestId('skill-row-r2-acq')).toBeInTheDocument();
    } finally {
      await held.release();
    }
    await waitFor(() => expect(sent(calls, ACQUIRED)).toHaveLength(2));
    await settle();
    expect(sent(calls, LIST)).toHaveLength(1);
    expect(screen.getByTestId('skill-row-r2-acq')).toBeInTheDocument();
    expect(wrong.length).toBeGreaterThan(0);
    expect(wrong).not.toContain(true);
  });

  it("R-3 a late answer for the category shown before changes nothing", async () => {
    const held = hold(definitions('r3-all'));
    const calls = vessel({ [LIST]: [held.answer], [ACQUIRED]: [() => definitions('r3-acq')] });
    try {
      render(<SkillLibrary />);
      expect(sent(calls, LIST)).toHaveLength(1);
      fill('skill-filter-category', 'acquired');
      expect(await screen.findByTestId('skill-row-r3-acq')).toBeInTheDocument();
    } finally {
      await held.release();
    }
    await settle();
    expect(screen.getByTestId('skill-row-r3-acq')).toBeInTheDocument();
    expect(screen.queryByTestId('skill-row-r3-all')).toBeNull();
  });

  it('R-4 a certify press after a failed certifications read says so, drafts nothing and sends nothing', async () => {
    const calls = vessel({ ...SHOP, [C1_TOOLS]: [() => json({ detail: 'Tool permission store unavailable' }, 503)] });
    render(<ToolCertifications />);
    await choose('tool-agent-select', 'c1');
    await waitFor(() => expect(sent(calls, C1_TOOLS)).toHaveLength(1));
    await settle();
    await screen.findByRole('option', { name: 'File Reader' });
    fill('tool-grant-tool', 'file_reader');
    await click('tool-grant-submit');
    expect(screen.getByTestId('tool-grant-error').textContent).toBe('Tool qualifications could not be read, so nothing was drafted.');
    expect(screen.queryByTestId('tool-cert-draft')).toBeNull();
    expect(calls.filter((call) => !call.at.startsWith('GET '))).toEqual([]);
  });

  it('R-5 a failure of an older certifications read that lands after a newer answer changes nothing', async () => {
    const late = hold(json({ detail: 'down' }, 503));
    const calls = vessel({ ...SHOP, [C1_TOOLS]: [late.answer, () => certs('r5')], 'GET /api/crew/c2/tools': [() => certs()] });
    render(<ToolCertifications />);
    try {
      await choose('tool-agent-select', 'c1');
      await waitFor(() => expect(sent(calls, C1_TOOLS)).toHaveLength(1));
      await choose('tool-agent-select', 'c2');
      await screen.findByTestId('tool-cert-empty');
      await choose('tool-agent-select', 'c1');
      expect(await screen.findByTestId('tool-cert-r5')).toBeInTheDocument();
      expect(sent(calls, C1_TOOLS)).toHaveLength(2);
    } finally {
      await late.release();
    }
    await settle();
    expect(screen.getByTestId('tool-cert-r5')).toBeInTheDocument();
    expect(screen.queryByRole('status', { name: 'Tool certifications status' })).toBeNull();
  });

  it('R-6 selecting a crew member again clears the empty list shown before: no sentence and no draft after the read fails, nor during Retry', async () => {
    const again = hold(certs('r6'));
    const calls = vessel({ ...SHOP, [C1_TOOLS]: [() => certs(), () => json({ detail: 'down' }, 503), again.answer] });
    const status = (): string | null => screen.queryByRole('status', { name: 'Tool certifications status' })?.textContent ?? null;
    render(<ToolCertifications />);
    await choose('tool-agent-select', 'c1');
    await waitFor(() => expect(sent(calls, C1_TOOLS)).toHaveLength(1));
    await screen.findByTestId('tool-cert-empty');
    await screen.findByRole('option', { name: 'File Reader' });
    fill('tool-grant-tool', 'file_reader');
    fill('tool-agent-select', '');
    expect(screen.queryByTestId('tool-cert-empty')).toBeNull();
    await choose('tool-agent-select', 'c1');
    await waitFor(() => expect(sent(calls, C1_TOOLS)).toHaveLength(2));
    await settle();
    expect(screen.queryByTestId('tool-cert-empty')).toBeNull();
    expect(status()).toBe('Tool certifications: Unavailable. Retry the request.');
    await click('tool-grant-submit');
    expect(screen.getByTestId('tool-grant-error').textContent).toBe('Tool qualifications could not be read, so nothing was drafted.');

    try {
      fireEvent.click(screen.getByRole('button', { name: 'Retry Tool certifications' }));
      expect(sent(calls, C1_TOOLS)).toHaveLength(3);
      expect(status()).toBe('Tool certifications: Loading.');
      expect(screen.queryByTestId('tool-cert-empty')).toBeNull();
      await click('tool-grant-submit');
      expect(screen.getByTestId('tool-grant-error').textContent).toBe('Tool qualifications were still loading. Try again.');
      expect(screen.queryByTestId('tool-cert-draft')).toBeNull();
    } finally {
      await again.release();
    }
    expect(await screen.findByTestId('tool-cert-r6')).toBeInTheDocument();
    expect(status()).toBeNull();
  });

  it('G-1 a list the vessel sent empty says "No …" with no status, and no panel takes a tabindex', async () => {
    vessel({ ...SHOP, [LIST]: [() => definitions()], [ROLES]: [() => roles()], [C1_TOOLS]: [() => certs()] });
    render(<SkillLibrary />);
    expect(await screen.findByText('No skill definitions.')).toBeInTheDocument();
    expect(screen.queryByRole('status')).toBeNull();
    expect(screen.getByTestId('skill-library')).not.toHaveAttribute('tabindex');
    cleanup();

    render(<RolePicker />);
    expect(await screen.findByText('No roles available.')).toBeInTheDocument();
    await screen.findByRole('option', { name: 'Crew c1' });
    expect(screen.queryByRole('status')).toBeNull();
    expect(screen.getByTestId('role-picker')).not.toHaveAttribute('tabindex');
    cleanup();

    render(<ToolCertifications />);
    await choose('tool-agent-select', 'c1');
    expect(await screen.findByText('No tool certifications.')).toBeInTheDocument();
    await screen.findByRole('option', { name: 'File Reader' });
    expect(screen.queryByRole('status')).toBeNull();
  });
});
