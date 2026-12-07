/**
 * AD-1312 S1a (S1a-D10, S1a-D11): Personnel opens at a named crew member and says when it cannot read its roster.
 * `openPersonnelConsole(agentId)` leaves a one-shot preselect that the console consumes once a roster read of this
 * opening is in; a failed read is a failure, not an empty crew, and Retry reads again. The roster route is a stubbed
 * `fetch`; the store is the real one.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { act, render, screen, cleanup, fireEvent, waitFor } from '@testing-library/react';

import { useStore } from '../../../store/useStore';
import CrewPersonnelConsole from '../CrewPersonnelConsole';

const DEFAULT_RECT = { x: 120, y: 80, w: 880, h: 660 };
const ROSTER_URL = '/api/crew/roster';
const MISSING_NOTE = 'The crew member you came from is not in the Personnel roster.';
const NO_SELECTION = 'Select a crew member to view their service record.';

const ROSTER = {
  crew: [
    {
      agent_id: 'agent-data', agent_type: 'ScienceAgent', callsign: 'Data', post: 'Operations Officer',
      department: 'science', rank: 'commander', assigned: true, billet_state: 'billeted',
    },
    {
      agent_id: 'agent-worf', agent_type: 'SecurityAgent', callsign: 'Worf', post: 'Chief of Security',
      department: 'security', rank: 'lieutenant', assigned: true, billet_state: 'billeted',
    },
  ],
  count: 2,
};

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });
// The roster route answers `answer()`; every other route the service record reads answers an empty object.
const serveRoster = (answer: () => Response | Promise<Response>) => vi.fn<typeof fetch>(
  async (input) => (String(input) === ROSTER_URL ? answer() : json({})),
);
const rosterReads = (serve: { mock: { calls: Parameters<typeof fetch>[] } }): number => (
  serve.mock.calls.filter(([url]) => String(url) === ROSTER_URL).length
);
const recordPane = (): HTMLElement => screen.getByTestId('personnel-record-pane');
const selectedRecord = (): Element | null => recordPane().querySelector('[data-testid="service-record"]');

beforeEach(() => {
  localStorage.clear();
  useStore.setState({
    personnelConsoleOpen: false,
    personnelConsoleAgentId: null,
    personnelDisplayMode: 'floating',
    personnelWindowRect: { ...DEFAULT_RECT },
  });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  localStorage.clear();
  useStore.setState({
    personnelConsoleOpen: false,
    personnelConsoleAgentId: null,
    personnelDisplayMode: 'floating',
    personnelWindowRect: { ...DEFAULT_RECT },
  });
});

describe('Personnel preselect and roster read (AD-1312 S1a)', () => {
  it('openPersonnelConsole("agent-worf") opens the console, and once the roster arrives Worf\'s record pane shows and the preselect is cleared', async () => {
    let release: () => void = () => undefined;
    const gate = new Promise<void>((resolve) => { release = resolve; });
    const serve = serveRoster(async () => { await gate; return json(ROSTER); });
    vi.stubGlobal('fetch', serve);
    render(<CrewPersonnelConsole />);
    // Premise: a closed console reads nothing and holds no preselect.
    expect(serve).not.toHaveBeenCalled();
    expect(useStore.getState().personnelConsoleAgentId).toBeNull();

    act(() => { useStore.getState().openPersonnelConsole('agent-worf'); });
    expect(useStore.getState().personnelConsoleOpen).toBe(true);
    expect(useStore.getState().personnelConsoleAgentId).toBe('agent-worf');
    // The roster is not in yet: the console says so, nothing is selected, and the preselect waits.
    expect(await screen.findByText('Personnel roster: Loading.')).toBeInTheDocument();
    expect(rosterReads(serve)).toBe(1);
    expect(selectedRecord()).toBeNull();
    expect(useStore.getState().personnelConsoleAgentId).toBe('agent-worf');

    release();
    await waitFor(() => expect(selectedRecord()).not.toBeNull());
    expect(recordPane().textContent).toContain('Chief of Security');
    expect(recordPane().textContent).not.toContain('Operations Officer');
    expect(useStore.getState().personnelConsoleAgentId).toBeNull();
    expect(screen.queryByText(MISSING_NOTE)).toBeNull();
    expect(rosterReads(serve)).toBe(1);
  });

  it("a preselect missing from the roster selects nothing, shows W20's note and is cleared", async () => {
    const serve = serveRoster(() => json(ROSTER));
    vi.stubGlobal('fetch', serve);
    render(<CrewPersonnelConsole />);

    act(() => { useStore.getState().openPersonnelConsole('agent-spock'); });
    const note = await screen.findByText(MISSING_NOTE);
    expect(note.getAttribute('role')).toBe('status');
    // Premise: the roster itself is in and lists other crew, so the miss is about the id and not about an unread roster.
    expect(screen.getByTestId('personnel-roster-row-agent-worf')).toBeInTheDocument();
    expect(rosterReads(serve)).toBe(1);
    expect(selectedRecord()).toBeNull();
    expect(recordPane().textContent).toContain(NO_SELECTION);
    expect(useStore.getState().personnelConsoleAgentId).toBeNull();

    // The note goes when the user selects an entry.
    fireEvent.click(screen.getByTestId('personnel-roster-row-agent-worf'));
    expect(screen.queryByText(MISSING_NOTE)).toBeNull();
    expect(selectedRecord()).not.toBeNull();

    // A second miss shows it again, and closing the console takes it away.
    act(() => { useStore.getState().openPersonnelConsole('agent-spock'); });
    expect(screen.getByText(MISSING_NOTE)).toBeInTheDocument();
    expect(useStore.getState().personnelConsoleAgentId).toBeNull();
    act(() => { useStore.getState().closePersonnelConsole(); });
    expect(screen.queryByText(MISSING_NOTE)).toBeNull();
    expect(rosterReads(serve)).toBe(1);
  });

  it('openPersonnelConsole() with no argument selects nothing and leaves the preselect null', async () => {
    const serve = serveRoster(() => json(ROSTER));
    vi.stubGlobal('fetch', serve);
    // A stale preselect, left by an opening that never consumed it.
    useStore.setState({ personnelConsoleAgentId: 'agent-worf' });
    render(<CrewPersonnelConsole />);

    act(() => { useStore.getState().openPersonnelConsole(); });
    expect(useStore.getState().personnelConsoleOpen).toBe(true);
    expect(useStore.getState().personnelConsoleAgentId).toBeNull();

    // Premise: the roster arrived and lists the stale id, so a selection here would have been possible.
    expect(await screen.findByTestId('personnel-roster-row-agent-worf')).toBeInTheDocument();
    expect(selectedRecord()).toBeNull();
    expect(recordPane().textContent).toContain(NO_SELECTION);
    expect(screen.queryByText(MISSING_NOTE)).toBeNull();
    expect(useStore.getState().personnelConsoleAgentId).toBeNull();

    // An empty string and a value that is not a string (an event handed to the opener) read as no argument too.
    // Each opening starts from a stale preselect set while the console was closed, then waits for its roster read.
    const opener = useStore.getState().openPersonnelConsole as (value?: unknown) => void;
    const reopenWith = async (argument: unknown): Promise<void> => {
      act(() => { useStore.getState().closePersonnelConsole(); });
      act(() => { useStore.setState({ personnelConsoleAgentId: 'agent-worf' }); });
      const reads = rosterReads(serve);
      act(() => { opener(argument); });
      expect(useStore.getState().personnelConsoleOpen).toBe(true);
      expect(useStore.getState().personnelConsoleAgentId).toBeNull();
      await waitFor(() => expect(rosterReads(serve)).toBe(reads + 1));
      await waitFor(() => expect(screen.queryByRole('status', { name: 'Personnel roster status' })).toBeNull());
      expect(selectedRecord()).toBeNull();
      expect(screen.queryByText(MISSING_NOTE)).toBeNull();
    };
    await reopenWith('');
    await reopenWith({ type: 'click' });
  });

  it('a 503 roster read shows "Personnel roster: Unavailable. Retry the request.", and Retry reads again', async () => {
    let answer: () => Response = () => json({ detail: 'ontology unavailable' }, 503);
    const serve = serveRoster(() => answer());
    vi.stubGlobal('fetch', serve);
    useStore.setState({ personnelConsoleOpen: true });
    render(<CrewPersonnelConsole />);

    expect(await screen.findByText('Personnel roster: Unavailable. Retry the request.')).toBeInTheDocument();
    expect(rosterReads(serve)).toBe(1);
    // A failed read is not an empty crew, and lists nobody.
    expect(screen.queryByText('No crew aboard.')).toBeNull();
    expect(screen.queryByTestId('personnel-roster-row-agent-data')).toBeNull();

    answer = () => json(ROSTER);
    fireEvent.click(screen.getByRole('button', { name: 'Retry Personnel roster' }));
    expect(await screen.findByTestId('personnel-roster-row-agent-data')).toBeInTheDocument();
    expect(screen.getByTestId('personnel-roster-row-agent-worf')).toBeInTheDocument();
    expect(rosterReads(serve)).toBe(2);
    expect(screen.queryByText('Personnel roster: Unavailable. Retry the request.')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Retry Personnel roster' })).toBeNull();
  });

  it('a preselect set while the console is open with its roster selects that agent without a second roster read', async () => {
    const serve = serveRoster(() => json(ROSTER));
    vi.stubGlobal('fetch', serve);
    useStore.setState({ personnelConsoleOpen: true });
    render(<CrewPersonnelConsole />);

    expect(await screen.findByTestId('personnel-roster-row-agent-worf')).toBeInTheDocument();
    // Premise: the roster is in and was read once, and nothing is selected yet.
    expect(rosterReads(serve)).toBe(1);
    expect(selectedRecord()).toBeNull();
    expect(useStore.getState().personnelConsoleAgentId).toBeNull();

    act(() => { useStore.getState().openPersonnelConsole('agent-worf'); });
    // At once: no waiting for a read, because there is none.
    expect(selectedRecord()).not.toBeNull();
    expect(recordPane().textContent).toContain('Chief of Security');
    expect(useStore.getState().personnelConsoleAgentId).toBeNull();
    expect(rosterReads(serve)).toBe(1);
  });

  it("a preselect missing from the roster, handed over while Personnel shows another tab, switches to the roster and shows W20's note", async () => {
    const serve = serveRoster(() => json(ROSTER));
    vi.stubGlobal('fetch', serve);
    useStore.setState({ personnelConsoleOpen: true });
    render(<CrewPersonnelConsole />);
    expect(await screen.findByTestId('personnel-roster-row-agent-worf')).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('personnel-tab-skills'));
    // Premise: the roster is in and was read once, Personnel shows the Skill Library, and the roster pane is gone.
    expect(rosterReads(serve)).toBe(1);
    expect(screen.getByTestId('personnel-skills-pane')).toBeInTheDocument();
    expect(screen.queryByTestId('personnel-roster-pane')).toBeNull();

    act(() => { useStore.getState().openPersonnelConsole('agent-nobody'); });
    expect(await screen.findByText(MISSING_NOTE)).toBeInTheDocument();
    expect(screen.getByTestId('personnel-roster-pane')).toBeInTheDocument();
    expect(screen.queryByTestId('personnel-skills-pane')).toBeNull();
    expect(selectedRecord()).toBeNull();
    expect(recordPane().textContent).toContain(NO_SELECTION);
    expect(useStore.getState().personnelConsoleAgentId).toBeNull();
    expect(rosterReads(serve)).toBe(1);
  });

  it('a failed roster read, handed over while Personnel shows another tab, shows the failure with Retry on the roster, and Retry then selects the crew member', async () => {
    let answer: () => Response = () => json({ detail: 'ontology unavailable' }, 503);
    const serve = serveRoster(() => answer());
    vi.stubGlobal('fetch', serve);
    useStore.setState({ personnelConsoleOpen: true });
    render(<CrewPersonnelConsole />);
    expect(await screen.findByText('Personnel roster: Unavailable. Retry the request.')).toBeInTheDocument();

    fireEvent.click(screen.getByTestId('personnel-tab-skills'));
    // Premise: the failed read was made once, and the roster pane with its failure line is not on screen.
    expect(rosterReads(serve)).toBe(1);
    expect(screen.getByTestId('personnel-skills-pane')).toBeInTheDocument();
    expect(screen.queryByTestId('personnel-roster-pane')).toBeNull();

    act(() => { useStore.getState().openPersonnelConsole('agent-worf'); });
    expect(screen.getByTestId('personnel-roster-pane')).toBeInTheDocument();
    expect(screen.getByText('Personnel roster: Unavailable. Retry the request.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Retry Personnel roster' })).toBeInTheDocument();
    expect(useStore.getState().personnelConsoleAgentId).toBe('agent-worf');
    expect(selectedRecord()).toBeNull();

    answer = () => json(ROSTER);
    fireEvent.click(screen.getByRole('button', { name: 'Retry Personnel roster' }));
    await waitFor(() => expect(selectedRecord()).not.toBeNull());
    expect(recordPane().textContent).toContain('Chief of Security');
    expect(useStore.getState().personnelConsoleAgentId).toBeNull();
    expect(rosterReads(serve)).toBe(2);
  });

  it("a re-open checks a preselect against the new roster, not the previous opening's", async () => {
    let current: typeof ROSTER = ROSTER;
    const serve = serveRoster(() => json(current));
    vi.stubGlobal('fetch', serve);
    useStore.setState({ personnelConsoleOpen: true });
    render(<CrewPersonnelConsole />);
    // Premise: the first opening's roster lists Worf.
    expect(await screen.findByTestId('personnel-roster-row-agent-worf')).toBeInTheDocument();
    expect(rosterReads(serve)).toBe(1);

    act(() => { useStore.getState().closePersonnelConsole(); });
    current = { crew: [ROSTER.crew[0]], count: 1 };
    act(() => { useStore.getState().openPersonnelConsole('agent-worf'); });

    // Premise: the console re-read, and the new roster's rows are the ones it shows.
    await waitFor(() => expect(rosterReads(serve)).toBe(2));
    await waitFor(() => expect(screen.queryByTestId('personnel-roster-row-agent-worf')).toBeNull());
    expect(screen.getByTestId('personnel-roster-row-agent-data')).toBeInTheDocument();

    expect(await screen.findByText(MISSING_NOTE)).toBeInTheDocument();
    expect(selectedRecord()).toBeNull();
    expect(recordPane().textContent).toContain(NO_SELECTION);
    expect(useStore.getState().personnelConsoleAgentId).toBeNull();
  });

  it('closing the console aborts the roster read in flight', async () => {
    let signal: AbortSignal | null | undefined;
    const serve = vi.fn<typeof fetch>((_input, init) => {
      signal = init?.signal;
      return new Promise<Response>(() => undefined);
    });
    vi.stubGlobal('fetch', serve);
    useStore.setState({ personnelConsoleOpen: true });
    render(<CrewPersonnelConsole />);

    // Premise: one read, for the roster, is in flight with a signal that is not aborted.
    expect(await screen.findByText('Personnel roster: Loading.')).toBeInTheDocument();
    expect(serve).toHaveBeenCalledTimes(1);
    expect(String(serve.mock.calls[0][0])).toBe(ROSTER_URL);
    expect(signal).toBeTruthy();
    expect(signal?.aborted).toBe(false);

    act(() => { useStore.getState().closePersonnelConsole(); });
    expect(signal?.aborted).toBe(true);
  });

  it('a 200 without a crew array is a failed read, not an empty crew', async () => {
    for (const body of [{}, { crew: 'x' }]) {
      const serve = serveRoster(() => json(body));
      vi.stubGlobal('fetch', serve);
      useStore.setState({ personnelConsoleOpen: true });
      const view = render(<CrewPersonnelConsole />);

      expect(await screen.findByText('Personnel roster: Request failed. Retry the request.')).toBeInTheDocument();
      // Premise: the roster was read, and the answer is the status line, not an empty crew.
      expect(rosterReads(serve)).toBe(1);
      expect(screen.queryByText('No crew aboard.')).toBeNull();
      expect(screen.queryByText('Personnel roster: Unavailable. Retry the request.')).toBeNull();
      view.unmount();
      useStore.setState({ personnelConsoleOpen: false });
      vi.unstubAllGlobals();
    }
  });

  it('a console opened without a preselect stays on the tab the user chose when the roster arrives', async () => {
    let release: () => void = () => undefined;
    const gate = new Promise<void>((resolve) => { release = resolve; });
    const serve = serveRoster(async () => { await gate; return json(ROSTER); });
    vi.stubGlobal('fetch', serve);
    useStore.setState({ personnelConsoleOpen: true });
    render(<CrewPersonnelConsole />);

    // Premise: the roster read was made once and is pending.
    expect(await screen.findByText('Personnel roster: Loading.')).toBeInTheDocument();
    expect(rosterReads(serve)).toBe(1);

    fireEvent.click(screen.getByTestId('personnel-tab-skills'));
    // Premise: the user is on the Skill Library and nothing was handed over.
    expect(screen.getByTestId('personnel-skills-pane')).toBeInTheDocument();
    expect(screen.queryByTestId('personnel-roster-pane')).toBeNull();
    expect(useStore.getState().personnelConsoleAgentId).toBeNull();

    await act(async () => { release(); await gate; });
    expect(screen.getByTestId('personnel-skills-pane')).toBeInTheDocument();
    expect(screen.queryByTestId('personnel-roster-pane')).toBeNull();

    // Positive control: the answer landed while the user was on the Skill Library tab.
    fireEvent.click(screen.getByTestId('personnel-tab-roster'));
    expect(await screen.findByTestId('personnel-roster-row-agent-worf')).toBeInTheDocument();
    expect(rosterReads(serve)).toBe(1);
  });
});
