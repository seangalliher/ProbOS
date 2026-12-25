/** AD-1010 vitest — Role Picker (Ship's Office role-template surface).
 * Browse roles (GET /api/crew/roles), pick a crew member, and apply a role's
 * skill+tool template (POST /api/crew/{id}/apply-role), with fetch answering as
 * src/probos/routers/crew.py does (BF-1132). Upholds the HXI no-emoji guard. */
import { describe, it, expect, afterEach, vi } from 'vitest';
import { render, screen, cleanup, fireEvent, waitFor } from '@testing-library/react';
import RolePicker from './RolePicker';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const EMOJI = /\p{Extended_Pictographic}/u;

function roles() {
  return [
    {
      role_id: 'post.counselor', agent_type: 'counselor', callsign: 'Ezri',
      title: "Ship's Counselor", department: 'counseling',
      skills: [{ id: 'active-listening', min_proficiency: 5 }],
      tools: ['read_file'],
      capabilities: ['counselor_wellness_report'],
    },
    {
      role_id: 'post.yeoman', agent_type: 'yeoman', callsign: 'Yeo',
      title: 'Yeoman', department: 'operations',
      skills: [], tools: [], capabilities: [],
    },
  ];
}

function roster() {
  return [
    { agent_id: 'ezri-1', callsign: 'Ezri', post: "Ship's Counselor", department: 'counseling' },
    { agent_id: 'yeo-1', callsign: 'Yeo', post: 'Yeoman', department: 'operations' },
  ];
}

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

const APPLIED = (): Response => json({
  agent_id: 'yeo-1', applied_role: 'post.counselor', agent_type: 'counselor',
  skills_acquired: ['active-listening'], tools_granted: ['read_file'],
});

/** The vessel: the two reads, and `answer` for an apply. Returns the applies it was sent. */
function vessel(roleList: object[] = roles(), answer: () => Response = APPLIED): { url: string; body: unknown }[] {
  const applies: { url: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const url = String(input);
    if (init?.method === 'POST') {
      applies.push({ url, body: JSON.parse(String(init.body)) });
      return answer();
    }
    if (url === '/api/crew/roles') return json({ roles: roleList });
    if (url === '/api/crew/roster') return json({ crew: roster(), count: roster().length });
    return json({ detail: 'not stubbed' }, 404);
  }));
  return applies;
}

describe('RolePicker (AD-1010)', () => {
  it('renders every role with its loadout summary', async () => {
    vessel();
    render(<RolePicker />);
    await waitFor(() => expect(screen.getByTestId('role-post.counselor')).toBeTruthy());
    const card = screen.getByTestId('role-post.counselor');
    expect(card.textContent).toContain("Ship's Counselor");
    expect(card.textContent).toContain('COUNSELING');
    expect(card.textContent).toContain('1 skills · 1 tools · 1 caps');
    expect(screen.getByTestId('role-post.yeoman')).toBeTruthy();
  });

  it('expands a role to show skills, tools, and served capabilities', async () => {
    vessel();
    render(<RolePicker />);
    await waitFor(() => screen.getByTestId('role-post.counselor'));
    fireEvent.click(screen.getByTestId('role-expand-post.counselor'));
    const detail = screen.getByTestId('role-detail-post.counselor');
    expect(detail.textContent).toContain('active-listening');
    expect(detail.textContent).toContain('read_file');
    expect(detail.textContent).toContain('counselor_wellness_report');
  });

  it('requires a crew member before applying', async () => {
    const applies = vessel();
    render(<RolePicker />);
    await waitFor(() => screen.getByTestId('role-post.counselor'));
    fireEvent.click(screen.getByTestId('role-apply-post.counselor'));
    expect(screen.getByTestId('role-error').textContent).toContain('Select a crew member');
    expect(applies).toEqual([]);
  });

  it('applies a role to the selected agent and shows the result', async () => {
    const applies = vessel();
    render(<RolePicker />);
    await waitFor(() => screen.getByTestId('role-post.counselor'));
    await screen.findByRole('option', { name: 'Yeo — Yeoman' });
    fireEvent.change(screen.getByTestId('role-agent-select'), { target: { value: 'yeo-1' } });
    fireEvent.click(screen.getByTestId('role-apply-post.counselor'));
    await waitFor(() => expect(applies).toEqual([{ url: '/api/crew/yeo-1/apply-role', body: { role_id: 'post.counselor' } }]));
    await waitFor(() =>
      expect(screen.getByTestId('role-result-post.counselor').textContent).toContain('1 skills, 1 tools'),
    );
  });

  it('surfaces an apply failure inline', async () => {
    const applies = vessel(roles(), () => json({ detail: 'Role not found: post.yeoman' }, 404));
    render(<RolePicker />);
    await waitFor(() => screen.getByTestId('role-post.yeoman'));
    await screen.findByRole('option', { name: 'Yeo — Yeoman' });
    fireEvent.change(screen.getByTestId('role-agent-select'), { target: { value: 'yeo-1' } });
    fireEvent.click(screen.getByTestId('role-apply-post.yeoman'));
    await waitFor(() => expect(applies).toEqual([{ url: '/api/crew/yeo-1/apply-role', body: { role_id: 'post.yeoman' } }]));
    await waitFor(() => expect(screen.getByTestId('role-note-post.yeoman').textContent)
      .toBe('The vessel did not confirm Apply (404: Role not found: post.yeoman).'));
  });

  it('renders empty-state copy when no roles are available', async () => {
    vessel([]);
    render(<RolePicker />);
    await waitFor(() => expect(screen.getByTestId('role-empty')).toBeTruthy());
  });

  it('uses NO emoji (HXI #3)', async () => {
    vessel();
    const { container } = render(<RolePicker />);
    await waitFor(() => screen.getByTestId('role-post.counselor'));
    expect(EMOJI.test(container.textContent || '')).toBe(false);
    expect(EMOJI.test(container.innerHTML)).toBe(false);
  });
});
