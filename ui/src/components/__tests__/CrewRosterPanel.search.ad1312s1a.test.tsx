/**
 * AD-1312 S1a (S1a-D6, W7, W8): the crew roster's search. The real CrewRosterPanel and the real store, with the manifest and the
 * work list seeded and `fetch` stubbed, so the roster's own presence read runs and nothing leaves the process. The fixtures are
 * built so that a query can match one field only, and each case asserts its premise before an absence means anything. Every
 * store field a case sets and every global it stubs is put back after each case.
 */
import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import CrewRosterPanel from '../CrewRosterPanel';
import { useStore } from '../../store/useStore';
import type { CrewManifestEntry, WorkItemView } from '../../store/types';
import { idleResource } from '../../utils/resourceState';

const PRESENCE_URL = '/api/crew/presence';
const W7 = 'By name, post, department, rank or current work.';
const W7_WITHOUT_WORK = 'By name, post, department or rank. Current work is not loaded, so it is not searched.';

function member(agentId: string, callsign: string, department: string, post: string, rank: string): CrewManifestEntry {
  return { agentId, agentType: callsign.toLowerCase(), callsign, department, post, rank, trustScore: null };
}

function workItem(id: string, title: string, status: string, assignedTo: string | null): WorkItemView {
  return {
    id, title, status, assigned_to: assignedTo,
    description: '', work_type: 'task', priority: 3, parent_id: null, project_id: null, depends_on: [],
    created_by: 'captain', created_at: 1_700_000_000, updated_at: 1_700_000_000, due_at: null,
    estimated_tokens: 0, actual_tokens: 0, trust_requirement: 0, required_capabilities: [], tags: [], metadata: {},
    steps: [], verification: null, schedule: null, ttl_seconds: null, template_id: null,
  };
}

// No rank holds "officer" and no callsign, post or department holds a work title, so each query below has one way to match.
const CREW: CrewManifestEntry[] = [
  member('agent-forge', 'Forge', 'engineering', 'chief engineer', 'commander'),
  member('agent-sparks', 'Sparks', 'engineering', 'power technician', 'ensign'),
  member('agent-bones', 'Bones', 'medical', 'surgeon', 'lieutenant'),
  member('agent-ezri', 'Ezri', 'science', 'science officer', 'lieutenant'),
  member('agent-worf', 'Worf', 'security', 'tactical officer', 'ensign'),
];
const EVERYONE = ['Forge', 'Sparks', 'Bones', 'Ezri', 'Worf'];

const listed = (): string[] => EVERYONE.filter((callsign) => screen.queryByRole('button', { name: new RegExp(callsign) }) !== null);
const searchbox = (): HTMLElement => screen.getByRole('searchbox', { name: 'Find crew' });
const chip = (name: string): HTMLElement => screen.getByRole('button', { name });
const count = (): string | undefined => {
  const titleBar = screen.getByText("SHIP'S COMPLEMENT").parentElement;
  return within(titleBar as HTMLElement).getByText(/^\d+$/).textContent ?? undefined;
};

/** Seeds the manifest and the work list, opens the roster and waits for its own presence read to be answered. */
async function mountRoster(manifest: CrewManifestEntry[], workItems: WorkItemView[] | null = []): Promise<void> {
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL): Promise<Response> => (
    String(input) === PRESENCE_URL
      ? Promise.resolve(new Response(JSON.stringify({ presence: {} }), { status: 200 }))
      : Promise.reject(new Error(`unexpected request ${String(input)}`))
  )));
  useStore.setState({ crewManifestOpen: true, crewManifest: manifest, workItems });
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

describe('the crew roster search (AD-1312 S1a)', () => {
  it('the search field is named "Find crew", is described by W7, and Tab reaches it after Close, ALL and the chips', async () => {
    const user = userEvent.setup();
    await mountRoster([CREW[0], CREW[2]]);

    const field = searchbox();
    expect(field.tagName).toBe('INPUT');
    expect(field).toHaveAttribute('type', 'search');
    expect(field).toHaveAccessibleDescription(W7);

    // Premise: the roster has its chips, so "after the chips" is an order among controls that are there.
    expect(chip('ENGI')).toHaveAttribute('aria-pressed', 'false');
    expect(chip('MEDI')).toHaveAttribute('aria-pressed', 'false');
    for (const name of ['Close crew roster', 'ALL', 'ENGI', 'MEDI']) {
      await user.tab();
      expect(chip(name)).toHaveFocus();
    }
    await user.tab();
    expect(field).toHaveFocus();
  });

  it('typing a post narrows the rows, and a department chip and the query combine', async () => {
    const user = userEvent.setup();
    await mountRoster(CREW);
    expect(listed()).toEqual(EVERYONE);
    expect(count()).toBe('5');

    // "surgeon" is in one post and in no callsign, department or rank.
    await user.type(searchbox(), 'surgeon');
    expect(listed()).toEqual(['Bones']);
    expect(count()).toBe('1');
    // The chips come from the whole manifest, not from the rows the query leaves.
    expect(chip('ENGI')).toBeInTheDocument();
    expect(chip('SECU')).toBeInTheDocument();

    // "officer" is in two posts, in two departments.
    await user.clear(searchbox());
    await user.type(searchbox(), 'officer');
    expect(listed()).toEqual(['Ezri', 'Worf']);
    expect(count()).toBe('2');

    await user.click(chip('SCIE'));
    expect(chip('SCIE')).toHaveAttribute('aria-pressed', 'true');
    expect(listed()).toEqual(['Ezri']);
    expect(count()).toBe('1');

    await user.click(chip('SCIE'));
    expect(chip('SCIE')).toHaveAttribute('aria-pressed', 'false');
    expect(listed()).toEqual(['Ezri', 'Worf']);

    // The query goes and the chip stays: the chip alone narrows to its department.
    await user.click(chip('ENGI'));
    await user.clear(searchbox());
    expect(listed()).toEqual(['Forge', 'Sparks']);
    expect(count()).toBe('2');
  });

  it('a query with no match shows W8 in a status', async () => {
    const user = userEvent.setup();
    await mountRoster(CREW);
    // Premise: the roster lists the crew, so there is something to narrow, and no W8 is showing.
    expect(listed()).toEqual(EVERYONE);
    expect(screen.queryByText(/No crew match/)).toBeNull();

    await user.type(searchbox(), 'zzz');
    const message = screen.getByText('No crew match “zzz”.');
    expect(message).toHaveAttribute('role', 'status');
    expect(listed()).toEqual([]);
    expect(count()).toBe('0');

    // With a department chip on, a query that matches only another department leaves nothing, and says so.
    await user.clear(searchbox());
    expect(screen.queryByText(/No crew match/)).toBeNull();
    await user.click(chip('ENGI'));
    await user.type(searchbox(), 'surgeon');
    expect(screen.getByText('No crew match “surgeon”.')).toHaveAttribute('role', 'status');
    expect(listed()).toEqual([]);

    // The chip goes: the query finds its row, and the message goes. A blank query is no query.
    await user.click(chip('ALL'));
    expect(listed()).toEqual(['Bones']);
    expect(screen.queryByText(/No crew match/)).toBeNull();
    await user.clear(searchbox());
    await user.type(searchbox(), '   ');
    expect(listed()).toEqual(EVERYONE);
    expect(screen.queryByText(/No crew match/)).toBeNull();
  });

  it('with work items seeded, a work title finds its assignee and the description names current work', async () => {
    const user = userEvent.setup();
    await mountRoster(CREW, []);
    expect(searchbox()).toHaveAccessibleDescription(W7);

    // Premise: with no work in the store, the title finds nobody, so a hit below came from the work.
    await user.type(searchbox(), 'warp coil');
    expect(screen.getByText('No crew match “warp coil”.')).toBeInTheDocument();
    expect(listed()).toEqual([]);

    act(() => {
      useStore.setState({
        workItems: [
          workItem('w1', 'Recalibrate the warp coil', 'open', 'agent-forge'),
          workItem('w2', 'Archive the survey', 'done', 'agent-ezri'),
        ],
      });
    });
    expect(listed()).toEqual(['Forge']);
    expect(screen.queryByText(/No crew match/)).toBeNull();
    expect(searchbox()).toHaveAccessibleDescription(W7);

    // A finished item is not current work. Premise: the item is in the store, assigned to Ezri, and done.
    expect(useStore.getState().workItems?.find((item) => item.id === 'w2')).toMatchObject({ status: 'done', assigned_to: 'agent-ezri' });
    await user.clear(searchbox());
    await user.type(searchbox(), 'archive');
    expect(listed()).toEqual([]);
  });

  it('with workItems null the description says current work is not searched', async () => {
    await mountRoster(CREW, null);
    // Premise: the store holds no work list at all, and a loaded empty list reads differently.
    expect(useStore.getState().workItems).toBeNull();
    expect(searchbox()).toHaveAccessibleDescription(W7_WITHOUT_WORK);

    act(() => { useStore.setState({ workItems: [] }); });
    expect(searchbox()).toHaveAccessibleDescription(W7);

    act(() => { useStore.setState({ workItems: null }); });
    expect(searchbox()).toHaveAccessibleDescription(W7_WITHOUT_WORK);
  });
});
