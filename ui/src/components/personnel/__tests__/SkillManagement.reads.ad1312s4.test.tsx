/**
 * AD-1312 S4 (S4-D15), section 6.7: the Skill records view's two reads. `fetch` is stubbed per exact URL with real `Response` objects, so
 * a status, a body and a malformed member are what the ship would send. A failed read is a status with Retry, never an empty list, and a
 * malformed member is a failed read, never a render error. The view reads no store, so cleanup and unstubbing `fetch` restore everything.
 */
import { describe, it, expect, afterEach, vi } from 'vitest';
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import SkillManagement from '../SkillManagement';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
});

type Reply = () => Response;
interface Call { url: string; method: string }

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

const RECORD = { skill_id: 'basic', name: 'Basic Skill', category: 'acquired', proficiency: 3, proficiency_label: 'apply', suspended: false };
const skillsBody = (...skills: object[]): object => ({ agent_id: 'a1', skills, count: skills.length });
const CATALOG = { skills: [{ skill_id: 'advanced', name: 'Advanced Skill', category: 'acquired' }] };

const SKILLS_URL = '/api/crew/a1/skills';
const REGISTRY_URL = '/api/skills/registry';

/** The ship: each exact URL answers its scripted replies in order (the last one repeats). An unscripted read answers 404. */
function ship(skills: Reply[], registry: Reply[] = [() => json(CATALOG)]): Call[] {
  const calls: Call[] = [];
  const served = new Map<string, number>();
  const scripts: Record<string, Reply[]> = { [SKILLS_URL]: skills, [REGISTRY_URL]: registry };
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    calls.push({ url, method: init?.method ?? 'GET' });
    const script = scripts[url];
    if (script === undefined) return json({ detail: 'not stubbed' }, 404);
    const at = served.get(url) ?? 0;
    served.set(url, at + 1);
    return script[Math.min(at, script.length - 1)]();
  }));
  return calls;
}

const reads = (calls: Call[], url: string): number => calls.filter((call) => call.method === 'GET' && call.url === url).length;

describe('Skill records reads (AD-1312 S4, 6.7)', () => {
  it('6.7-1 a 503 skills read says Unavailable and not "No developmental skills."; Retry reads again and the rows render; an empty list says "No developmental skills."; a record with proficiency "x" or 1e999 is a failed read', async () => {
    const user = userEvent.setup();
    const calls = ship([() => json({ detail: 'down' }, 503), () => json(skillsBody(RECORD))]);
    render(<SkillManagement agentId="a1" />);

    expect(await screen.findByText('Skill records: Unavailable. Retry the request.')).toBeInTheDocument();
    expect(screen.queryByText('No developmental skills.')).toBeNull();
    expect(screen.queryByTestId('skill-row-basic')).toBeNull();
    expect(reads(calls, SKILLS_URL)).toBe(1);

    await user.click(screen.getByRole('button', { name: 'Retry Skill records' }));
    // Focus went to the region before the status unmounted, and stayed there.
    expect(document.activeElement).toBe(screen.getByRole('region', { name: 'Skill records' }));
    expect(await screen.findByTestId('skill-row-basic')).toBeInTheDocument();
    expect(reads(calls, SKILLS_URL)).toBe(2);
    expect(screen.queryByText('Skill records: Unavailable. Retry the request.')).toBeNull();
    cleanup();

    // An empty list is a known answer: it says so.
    ship([() => json(skillsBody())]);
    render(<SkillManagement agentId="a1" />);
    expect(await screen.findByText('No developmental skills.')).toBeInTheDocument();
    cleanup();

    // A record whose proficiency is not a finite number is a failed read, never a row. Premise: the same record with 3 rendered above.
    ship([() => json(skillsBody({ ...RECORD, proficiency: 'x' }))]);
    render(<SkillManagement agentId="a1" />);
    expect(await screen.findByText('Skill records: Request failed. Retry the request.')).toBeInTheDocument();
    expect(screen.queryByTestId('skill-row-basic')).toBeNull();
    expect(screen.queryByText('No developmental skills.')).toBeNull();
    cleanup();

    // 1e999 is not valid to send as a number from JSON.stringify, but it parses to Infinity: it is refused too.
    ship([() => new Response('{"skills":[{"skill_id":"basic","proficiency":1e999}]}', { status: 200 })]);
    render(<SkillManagement agentId="a1" />);
    expect(await screen.findByText('Skill records: Request failed. Retry the request.')).toBeInTheDocument();
    expect(screen.queryByTestId('skill-row-basic')).toBeNull();
    cleanup();

    // A write of a1 that completes after the view moved to a2 reads nothing for a1 and leaves a2's rows displayed.
    const late: Call[] = [];
    let release: () => void = () => {};
    const held = new Promise<void>((resolve) => { release = resolve; });
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? 'GET';
      late.push({ url, method });
      if (method === 'POST') {
        await held;
        return json({ ok: true });
      }
      if (url === REGISTRY_URL) return json(CATALOG);
      const id = url.split('/')[3];
      return json({ agent_id: id, skills: [{ ...RECORD, skill_id: `${id}-skill` }], count: 1 });
    }));
    const view = render(<SkillManagement agentId="a1" />);
    await screen.findByTestId('skill-row-a1-skill');
    await waitFor(() => expect(screen.getByRole('option', { name: 'Advanced Skill' })).toBeInTheDocument());
    await user.selectOptions(screen.getByTestId('skill-acquire-pick'), 'advanced');
    await user.click(screen.getByTestId('skill-acquire-submit'));
    await waitFor(() => expect(late.some((call) => call.method === 'POST')).toBe(true));

    view.rerender(<SkillManagement agentId="a2" />);
    // Premise: a2's reads have settled and its rows are displayed, a1's are not.
    expect(await screen.findByTestId('skill-row-a2-skill')).toBeInTheDocument();
    expect(screen.queryByTestId('skill-row-a1-skill')).toBeNull();
    const before = reads(late, SKILLS_URL);

    release();
    await act(async () => { await new Promise((resolve) => { setTimeout(resolve, 50); }); });
    expect(screen.getByTestId('skill-row-a2-skill')).toBeInTheDocument();
    expect(screen.queryByText('Skill records: Loading.')).toBeNull();
    expect(reads(late, SKILLS_URL)).toBe(before);
  });

  it('6.7-2 a failed registry read says Skill catalog: Request failed, and the pick is a combobox named "Skill to acquire"; a registry entry whose skill_id is a number is the same failed read, never a render error', async () => {
    // Premise: a valid registry entry renders as an option and no Skill catalog status shows.
    ship([() => json(skillsBody(RECORD))]);
    render(<SkillManagement agentId="a1" />);
    await screen.findByTestId('skill-row-basic');
    const pick = screen.getByRole('combobox', { name: 'Skill to acquire' });
    await waitFor(() => expect(screen.getByRole('option', { name: 'Advanced Skill' })).toBeInTheDocument());
    expect(pick.getAttribute('data-testid')).toBe('skill-acquire-pick');
    expect(screen.queryByText(/Skill catalog:/)).toBeNull();
    cleanup();

    ship([() => json(skillsBody(RECORD))], [() => json({ detail: 'boom' }, 500)]);
    render(<SkillManagement agentId="a1" />);
    expect(await screen.findByText('Skill catalog: Request failed. Retry the request.')).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: 'Skill to acquire' })).toBeInTheDocument();
    expect(screen.queryByRole('option', { name: 'Advanced Skill' })).toBeNull();
    // The records read answered: its rows are shown, and only the catalog says it failed.
    expect(screen.getByTestId('skill-row-basic')).toBeInTheDocument();
    cleanup();

    ship([() => json(skillsBody(RECORD))], [() => json({ skills: [{ skill_id: 7, name: 'Seven' }] })]);
    render(<SkillManagement agentId="a1" />);
    expect(await screen.findByText('Skill catalog: Request failed. Retry the request.')).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: 'Skill to acquire' })).toBeInTheDocument();
    expect(screen.queryByRole('option', { name: 'Seven' })).toBeNull();
    expect(screen.getByTestId('skill-row-basic')).toBeInTheDocument();
  });
});
