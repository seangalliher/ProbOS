/**
 * AD-1312 S1a (S1a-D8, S1a-D9, S1a-D10): the Service tab is inspection only. It mounts the capability panel in
 * inspect mode, lists the tools the service record resolves, says when it cannot read them without hiding the rest,
 * and hands over to Personnel. Reads are injected fetchers, or `fetch` stubbed per case where the case is about the
 * record route's answer.
 */
import { describe, it, expect, afterEach, vi } from 'vitest';
import { act, render, screen, cleanup, fireEvent, waitFor, within } from '@testing-library/react';

import { ProfileServiceTab, type AgentInstructions } from '../ProfileServiceTab';
import { useStore } from '../../../store/useStore';
import { ResourceReadError } from '../../../utils/resourceState';

const W9 = "What this crew member can use and request, as the ship's records report it. "
  + 'Nothing here changes access; use Personnel for that.';
const W10 = 'Tools at read access or higher, as the service record resolves them from rank, department and explicit grants. '
  + 'The permission level and the deciding rule are not reported here.';

const realOpenPersonnelConsole = useStore.getState().openPersonnelConsole;

function caps() {
  return {
    tools: [{ id: 'file_reader', name: 'File Reader', granted: true, source: 'grant', origin: 'built_in', permission: 'read' }],
    skills: [{ id: 'summarize', name: 'Summarize', granted: true, source: 'dept_default' }],
    mesh_intents: [
      { id: 'run_python', name: 'run_python', description: 'Run a script', requires_consensus: true, tier: 'core', origin: 'built_in', reachable: true },
    ],
  };
}

function instr(): AgentInstructions {
  return {
    agent_type: 'diagnostician',
    department: 'medical',
    instructions: { present: true, char_count: 120, preview: 'You are the diagnostician.' },
    standing_order_tiers: [{ tier: 'federation', source_file: 'federation.md', present: true, char_count: 800 }],
    model: { resolved_tier: 'deep', available_tiers: ['fast', 'deep'], note: 'Configured in Settings -> LLM Tiers.' },
  };
}

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });
const baseDeps = () => ({
  fetchCapabilities: vi.fn(async () => caps()),
  fetchInstructions: vi.fn(async () => instr()),
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  useStore.setState({
    openPersonnelConsole: realOpenPersonnelConsole,
    personnelConsoleOpen: false,
    personnelConsoleAgentId: null,
  });
});

describe('ProfileServiceTab inspection (AD-1312 S1a)', () => {
  it('the tab mounts the panel in inspect mode (data-mode "inspect", no aria-pressed), and its paragraph is W9', async () => {
    render(<ProfileServiceTab agentId="ezri" deps={{ ...baseDeps(), fetchToolAccess: vi.fn(async () => ['file_reader']) }} />);
    const panel = await screen.findByTestId('capability-panel');
    const tab = screen.getByTestId('profile-service-tab');

    expect(panel.getAttribute('data-mode')).toBe('inspect');
    // Premise: the panel is loaded and has rows, so "no aria-pressed" is not about an empty panel.
    expect(panel.querySelectorAll('[data-testid^="cap-row-"]').length).toBe(2);
    expect(tab.querySelectorAll('[aria-pressed]').length).toBe(0);
    expect(tab.querySelectorAll('[data-testid^="cap-toggle-"], [data-testid^="mesh-toggle-"]').length).toBe(0);

    expect(tab.textContent).toContain('SERVICE CONFIGURATION');
    expect(screen.getByText(W9)).toBeInTheDocument();
    // The glossary this paragraph replaces made claims about switches that are no longer here.
    for (const retired of ['enabled per agent', 'Copilot sense', 'callable functions']) {
      expect(tab.textContent).not.toContain(retired);
    }
  });

  it("Tool access lists the record's tools with the W10 limit sentence", async () => {
    const serve = vi.fn<typeof fetch>(async () => json({ agent_id: 'ezri', tools: ['web_search', 'file_reader'] }));
    vi.stubGlobal('fetch', serve);
    render(<ProfileServiceTab agentId="ezri" deps={baseDeps()} />);

    const section = await screen.findByTestId('tool-access');
    // Premise: the section is the answer of the record route for this agent, read once.
    expect(serve).toHaveBeenCalledTimes(1);
    expect(serve.mock.calls[0][0]).toBe('/api/crew/ezri/record');

    expect(section.textContent).toContain('TOOL ACCESS (2)');
    expect(within(section).getByText(W10)).toBeInTheDocument();
    // The ids come as the record resolves them, sorted: the record sent web_search first.
    expect(within(section).getAllByTestId(/^tool-access-/).map((row) => row.textContent)).toEqual(['file_reader', 'web_search']);
    expect(section.textContent).not.toContain('Tool access not reported.');
  });

  it('a record without tools reads "Tool access not reported."', async () => {
    const serve = vi.fn<typeof fetch>(async () => json({ agent_id: 'ezri' }));
    vi.stubGlobal('fetch', serve);
    render(<ProfileServiceTab agentId="ezri" deps={baseDeps()} />);

    const section = await screen.findByTestId('tool-access');
    expect(serve).toHaveBeenCalledTimes(1);
    expect(section.textContent).toBe('Tool access not reported.');
    expect(screen.queryByText(/TOOL ACCESS \(/)).toBeNull();
    cleanup();

    // Premise: an empty list is a reading of its own ("none resolved"), so "not reported" is not "no tools".
    const emptyServe = vi.fn<typeof fetch>(async () => json({ agent_id: 'ezri', tools: [] }));
    vi.stubGlobal('fetch', emptyServe);
    render(<ProfileServiceTab agentId="ezri" deps={baseDeps()} />);
    const resolvedNone = await screen.findByTestId('tool-access');
    expect(emptyServe).toHaveBeenCalledTimes(1);
    expect(resolvedNone.textContent).toContain('TOOL ACCESS (0)');
    expect(within(resolvedNone).getByText(W10)).toBeInTheDocument();
    expect(screen.getByTestId('tool-access-empty').textContent).toBe('No tools at read access or higher were resolved.');
    expect(resolvedNone.textContent).not.toContain('Tool access not reported.');
  });

  it("fetchToolAccess rejecting with ResourceReadError('unavailable') shows W12, and the explicit list still renders", async () => {
    // While the read is pending the section says so, and the sections below it do not wait for it.
    const pending = vi.fn((): Promise<string[] | null> => new Promise(() => undefined));
    render(<ProfileServiceTab agentId="ezri" deps={{ ...baseDeps(), fetchToolAccess: pending }} />);
    expect((await screen.findByRole('status', { name: 'Tool access status' })).textContent).toBe('Tool access: Loading.');
    expect(await screen.findByTestId('capability-panel')).toBeInTheDocument();
    expect(pending).toHaveBeenCalledTimes(1);
    cleanup();

    const unavailable = vi.fn(async (): Promise<string[] | null> => { throw new ResourceReadError('unavailable'); });
    render(<ProfileServiceTab agentId="ezri" deps={{ ...baseDeps(), fetchToolAccess: unavailable }} />);

    expect((await screen.findByRole('status', { name: 'Tool access status' })).textContent)
      .toBe('Tool access: Unavailable. Retry the request.');
    expect(unavailable).toHaveBeenCalledTimes(1);
    // The failure is about the tool access only: the capabilities and the instructions are read and shown.
    const panel = await screen.findByTestId('capability-panel');
    expect(panel.textContent).toContain('EXPLICIT TOOL GRANTS AND RESTRICTIONS (1)');
    expect(screen.getByTestId('cap-row-tool-file_reader')).toBeInTheDocument();
    expect(await screen.findByTestId('instructions-section')).toBeInTheDocument();
    expect(screen.queryByTestId('tool-access')).toBeNull();

    fireEvent.click(screen.getByRole('button', { name: 'Retry Tool access' }));
    await waitFor(() => expect(unavailable).toHaveBeenCalledTimes(2));
    expect(await screen.findByRole('button', { name: 'Retry Tool access' })).toBeInTheDocument();
    cleanup();

    // The default reader classifies the record route's 503 itself: the status is the one that answer earned.
    const serve = vi.fn<typeof fetch>(async () => json({ detail: 'access control unavailable' }, 503));
    vi.stubGlobal('fetch', serve);
    render(<ProfileServiceTab agentId="ezri" deps={baseDeps()} />);
    expect((await screen.findByRole('status', { name: 'Tool access status' })).textContent)
      .toBe('Tool access: Unavailable. Retry the request.');
    expect(serve).toHaveBeenCalledTimes(1);
    expect(serve.mock.calls[0][0]).toBe('/api/crew/ezri/record');
    expect((await screen.findByTestId('capability-panel')).textContent).toContain('EXPLICIT TOOL GRANTS AND RESTRICTIONS (1)');
  });

  it('Manage access in Personnel calls openPersonnelConsole("ezri") once', async () => {
    render(<ProfileServiceTab agentId="ezri" deps={{ ...baseDeps(), fetchToolAccess: vi.fn(async () => ['file_reader']) }} />);
    await screen.findByTestId('capability-panel');

    // Installed after the render: the click reads the opener when it is clicked, not when the tab was drawn.
    const open = vi.fn();
    useStore.setState({ openPersonnelConsole: open });
    const button = screen.getByRole('button', { name: 'Manage access in Personnel' });
    expect(open).not.toHaveBeenCalled();
    fireEvent.click(button);
    expect(open).toHaveBeenCalledTimes(1);
    expect(open).toHaveBeenCalledWith('ezri');

    // The store's own opener turns that call into the preselect Personnel consumes.
    useStore.setState({ openPersonnelConsole: realOpenPersonnelConsole });
    expect(useStore.getState().personnelConsoleOpen).toBe(false);
    fireEvent.click(button);
    expect(useStore.getState().personnelConsoleOpen).toBe(true);
    expect(useStore.getState().personnelConsoleAgentId).toBe('ezri');
  });

  it('a tool access response for the previous crew member never lands on the next', async () => {
    const answers = new Map<string, { promise: Promise<string[] | null>; resolve: (value: string[] | null) => void }>();
    for (const id of ['kirk', 'spock']) {
      let resolve: (value: string[] | null) => void = () => undefined;
      const promise = new Promise<string[] | null>((done) => { resolve = done; });
      answers.set(id, { promise, resolve });
    }
    const fetchToolAccess = vi.fn((agentId: string) => answers.get(agentId)?.promise ?? new Promise<string[] | null>(() => undefined));
    const deps = { ...baseDeps(), fetchToolAccess };

    const view = render(<ProfileServiceTab agentId="kirk" deps={deps} />);
    // Premise: the read for kirk is in flight and the line says so.
    expect(fetchToolAccess).toHaveBeenLastCalledWith('kirk');
    expect(screen.getByText('Tool access: Loading.')).toBeInTheDocument();

    view.rerender(<ProfileServiceTab agentId="spock" deps={deps} />);
    expect(fetchToolAccess).toHaveBeenLastCalledWith('spock');
    expect(fetchToolAccess).toHaveBeenCalledTimes(2);

    await act(async () => { answers.get('spock')?.resolve(['spock_tool']); });
    expect(await screen.findByTestId('tool-access-spock_tool')).toBeInTheDocument();

    // Kirk's answer arrives late, after spock's is on screen.
    await act(async () => { answers.get('kirk')?.resolve(['kirk_tool']); });
    expect(screen.getByTestId('tool-access-spock_tool')).toBeInTheDocument();
    expect(screen.queryByTestId('tool-access-kirk_tool')).toBeNull();
    expect(screen.queryByText('Tool access: Loading.')).toBeNull();
  });
});
