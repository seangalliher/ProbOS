/**
 * AD-1312 S1a (S1a-D8): CapabilityPanel in inspect mode shows what the ship reports for a crew member and changes
 * nothing. Its rows carry words, not switches, and a failed read says why through ResourceStatus. Without a mode the
 * panel stays Personnel's switchboard. Reads are injected fetchers, or `fetch` stubbed per case where the case is
 * about a status the real reader classifies.
 */
import { describe, it, expect, afterEach, vi } from 'vitest';
import { act, render, screen, cleanup, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { CapabilityPanel, setCapability, type AgentCapability, type MeshIntent } from '../CapabilityPanel';
import { ResourceReadError } from '../../../utils/resourceState';

interface CapabilitiesFixture {
  tools: AgentCapability[];
  skills: AgentCapability[];
  mesh_intents: MeshIntent[];
}

const mesh = (id: string, over: Partial<MeshIntent> = {}): MeshIntent => ({
  id, name: id, description: `${id} description`, requires_consensus: false, tier: 'core', origin: 'built_in',
  reachable: true, served: false, granted: true, source: 'role_default', ...over,
});

function caps(): CapabilitiesFixture {
  return {
    tools: [
      { id: 'file_reader', name: 'File Reader', granted: true, source: 'grant', origin: 'built_in', permission: 'read' },
      { id: 'web_search', name: 'Web Search', granted: false, source: 'restriction', origin: 'mcp', permission: 'write' },
    ],
    skills: [
      { id: 'summarize', name: 'Summarize', granted: true, source: 'grant' },
      { id: 'triage', name: 'Triage', granted: true, source: 'dept_default' },
      { id: 'translate', name: 'Translate', granted: false, source: 'restriction' },
    ],
    mesh_intents: [
      mesh('counselor_report', { served: true }),
      mesh('http_fetch'),
      mesh('run_python', { requires_consensus: true, granted: false, source: 'restriction' }),
      mesh('page_captain', { source: 'grant' }),
    ],
  };
}

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });
const postCalls = (serve: { mock: { calls: Parameters<typeof fetch>[] } }): Parameters<typeof fetch>[] => (
  serve.mock.calls.filter(([, init]) => init?.method === 'POST')
);
const sourceOf = (testId: string): string => screen.getByTestId(testId).textContent ?? '';
const loaded = async (): Promise<HTMLElement> => screen.findByTestId('capability-panel');

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('CapabilityPanel inspect mode (AD-1312 S1a)', () => {
  it('inspect mode renders no element with aria-pressed and no cap-toggle- or mesh-toggle- test id', async () => {
    const fetchCapabilities = vi.fn(async () => caps());

    // Premise: the selectors below find the controls where they exist, so an absence is not a bad selector.
    // S4-D5: the editor's openers are disclosures and it no longer renders aria-pressed, so the premise counts [aria-expanded].
    const editor = render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities }} />);
    await loaded();
    expect(editor.container.querySelectorAll('[aria-expanded]').length).toBeGreaterThan(0);
    expect(editor.container.querySelectorAll('[data-testid^="cap-toggle-"]').length).toBe(5);
    expect(editor.container.querySelectorAll('[data-testid^="mesh-toggle-"]').length).toBe(3);
    editor.unmount();

    render(<CapabilityPanel agentId="kirk" mode="inspect" deps={{ fetchCapabilities }} />);
    const panel = await loaded();

    // Premise: the inspect panel is loaded and holds every kind of row, so there was something to put a control on.
    expect(panel.getAttribute('data-mode')).toBe('inspect');
    expect(panel.querySelectorAll('[data-testid^="cap-row-tool-"]').length).toBe(2);
    expect(panel.querySelectorAll('[data-testid^="cap-row-skill-"]').length).toBe(3);
    expect(panel.querySelectorAll('[data-testid^="mesh-row-"]').length).toBe(4);

    expect(panel.querySelectorAll('[aria-pressed]').length).toBe(0);
    expect(panel.querySelectorAll('[aria-expanded]').length).toBe(0);
    expect(panel.querySelectorAll('[data-testid^="cap-toggle-"]').length).toBe(0);
    expect(panel.querySelectorAll('[data-testid^="mesh-toggle-"]').length).toBe(0);
    expect(panel.querySelectorAll('button, [role="button"], [role="switch"], input').length).toBe(0);
  });

  it('clicking every element and pressing Enter and Space on every focusable one calls setCapability zero times and fetch with no POST', async () => {
    const user = userEvent.setup();
    const serve = vi.fn<typeof fetch>(async (input) => (String(input).endsWith('/capabilities') ? json(caps()) : json({ ok: true })));
    vi.stubGlobal('fetch', serve);

    const exercise = async (root: HTMLElement): Promise<{ elements: number }> => {
      const elements = [root, ...Array.from(root.querySelectorAll<HTMLElement>('*'))];
      for (const element of elements) {
        fireEvent.click(element);
        fireEvent.keyDown(element, { key: 'Enter' });
        fireEvent.keyDown(element, { key: ' ' });
      }
      const focusable = elements.filter((element) => element.tabIndex >= 0);
      for (const element of focusable) {
        element.focus();
        await user.keyboard('{Enter}');
        await user.keyboard(' ');
      }
      return { elements: elements.length };
    };

    // Premise: the editor reaches setCapability and sends a POST, so a zero below is not a harness artifact. S4-D5: the editor
    // writes only through a draft, so the premise presses the first opener and then Apply.
    const editorSet = vi.fn(setCapability);
    render(<CapabilityPanel agentId="kirk" deps={{ setCapability: editorSet }} />);
    await loaded();
    await user.click(screen.getByTestId('cap-toggle-tool-file_reader'));
    expect(editorSet).not.toHaveBeenCalled();
    await user.click(screen.getByTestId('cap-draft-confirm'));
    await waitFor(() => expect(editorSet.mock.calls.length).toBeGreaterThan(0));
    await waitFor(() => expect(postCalls(serve).length).toBeGreaterThan(0));
    cleanup();
    serve.mockClear();

    const inspectSet = vi.fn(setCapability);
    render(<CapabilityPanel agentId="kirk" mode="inspect" deps={{ setCapability: inspectSet }} />);
    const panel = await loaded();
    // Premise: the panel loaded through the stubbed fetch, so every request counted below is one this panel could have made.
    expect(serve).toHaveBeenCalledTimes(1);
    expect(serve.mock.calls[0][0]).toBe('/api/agent/kirk/capabilities');

    const run = await exercise(panel);
    expect(run.elements).toBeGreaterThan(20);
    expect(inspectSet).not.toHaveBeenCalled();
    expect(serve).toHaveBeenCalledTimes(1);
    expect(postCalls(serve)).toHaveLength(0);
  });

  it("rows carry W14's words: a tool grant with its permission, a restriction, a department skill, a default mesh request", async () => {
    const fixture = caps();
    fixture.tools.push({ id: 'shell', name: 'Shell', granted: true, source: 'grant' });
    fixture.skills.push({ id: 'odd', name: 'Odd', granted: true, source: 'mystery' });
    render(<CapabilityPanel agentId="kirk" mode="inspect" deps={{ fetchCapabilities: vi.fn(async () => fixture) }} />);
    await loaded();

    expect(sourceOf('cap-source-tool-file_reader')).toBe('Granted explicitly · read');
    expect(sourceOf('cap-source-tool-web_search')).toBe('Restricted · write');
    // A grant that names no permission reads as the bare word, with no dangling separator.
    expect(sourceOf('cap-source-tool-shell')).toBe('Granted explicitly');

    expect(sourceOf('cap-source-skill-summarize')).toBe('Granted explicitly');
    expect(sourceOf('cap-source-skill-triage')).toBe('From department and rank');
    expect(screen.getByTestId('cap-row-skill-triage').textContent).not.toContain('Granted explicitly');
    expect(sourceOf('cap-source-skill-translate')).toBe('Restricted');
    expect(sourceOf('cap-source-skill-odd')).toBe('Source not reported');

    expect(sourceOf('mesh-source-http_fetch')).toBe('Default (no explicit decision)');
    expect(sourceOf('mesh-source-page_captain')).toBe('Granted explicitly');
    expect(sourceOf('mesh-source-counselor_report')).toBe('Default (no explicit decision)');

    // The origin label stays as it is today, beside the provenance.
    expect(sourceOf('cap-origin-tool-file_reader')).toBe('built-in');
    expect(sourceOf('cap-origin-tool-web_search')).toBe('MCP');
    // The retired source words never come back.
    const panel = screen.getByTestId('capability-panel');
    for (const retired of ['role default', 'dept default']) expect(panel.textContent).not.toContain(retired);
  });

  it('the explicit tools heading is W13; an empty list reads W13\'s empty text and never "No tools wired"', async () => {
    render(<CapabilityPanel agentId="kirk" mode="inspect" deps={{ fetchCapabilities: vi.fn(async () => caps()) }} />);
    const panel = await loaded();
    expect(panel.textContent).toContain('EXPLICIT TOOL GRANTS AND RESTRICTIONS (2)');
    expect(panel.textContent).not.toContain('TOOLS (');
    expect(screen.queryByTestId('cap-tools-empty')).toBeNull();
    cleanup();

    const none = { ...caps(), tools: [] };
    render(<CapabilityPanel agentId="kirk" mode="inspect" deps={{ fetchCapabilities: vi.fn(async () => none) }} />);
    const empty = await loaded();
    // Premise: the rest of the panel loaded, so the empty text is about the tools and not about a panel that did not load.
    expect(empty.querySelectorAll('[data-testid^="cap-row-skill-"]').length).toBe(3);

    expect(empty.textContent).toContain('EXPLICIT TOOL GRANTS AND RESTRICTIONS (0)');
    expect(screen.getByTestId('cap-tools-empty').textContent).toBe('No explicit tool grants or restrictions were returned.');
    expect(empty.textContent).not.toContain('No tools wired');
    expect(empty.textContent).not.toContain('callable');
  });

  it('a mesh request with granted false reads "Disabled for this crew member"', async () => {
    const fixture = caps();
    // A disabled request whose source is not a restriction: the words follow `granted`, not the source.
    fixture.mesh_intents.push(mesh('odd_disabled', { granted: false, source: 'role_default' }));
    render(<CapabilityPanel agentId="kirk" mode="inspect" deps={{ fetchCapabilities: vi.fn(async () => fixture) }} />);
    await loaded();

    expect(sourceOf('mesh-source-run_python')).toBe('Disabled for this crew member');
    expect(sourceOf('mesh-source-odd_disabled')).toBe('Disabled for this crew member');
    const disabledName = screen.getByTestId('mesh-row-run_python').querySelector('span');
    expect(disabledName?.textContent).toBe('run_python');
    expect(disabledName).toHaveStyle({ textDecoration: 'line-through' });

    // Premise: an enabled request in the same panel reads its own words and keeps its name unstruck.
    expect(sourceOf('mesh-source-http_fetch')).toBe('Default (no explicit decision)');
    expect(screen.getByTestId('mesh-row-http_fetch').querySelector('span')).toHaveStyle({ textDecoration: 'none' });
  });

  it('no served intent reads "Serves no mesh intents of its own." and never "works through its skills"', async () => {
    const fixture = caps();
    fixture.mesh_intents = fixture.mesh_intents.map((mi) => ({ ...mi, served: false }));
    render(<CapabilityPanel agentId="kirk" mode="inspect" deps={{ fetchCapabilities: vi.fn(async () => fixture) }} />);
    const panel = await loaded();

    // Premise: requests are listed, so "serves none" is a reading of the served flag and not an empty mesh list.
    expect(panel.textContent).toContain('CAPABILITIES — CAN REQUEST (4)');
    expect(panel.querySelectorAll('[data-testid^="mesh-row-"]').length).toBe(4);

    expect(panel.textContent).toContain('CAPABILITIES — SERVES (0)');
    expect(screen.getByTestId('cap-serves-empty').textContent).toBe('Serves no mesh intents of its own.');
    expect(panel.textContent).not.toContain('works through its skills');
    expect(panel.textContent).toContain('Ship-wide mesh intents this crew member may request; served by other crew or pools.');
    expect(panel.textContent).not.toContain('Disable to block');
  });

  it("a fetcher rejecting with ResourceReadError('unavailable') shows W18 with a Retry that fetches again; 'unauthorized' shows no Retry", async () => {
    // While the read is pending the panel says so through the same status view, with nothing to retry yet.
    const pending = vi.fn((): Promise<CapabilitiesFixture> => new Promise(() => undefined));
    render(<CapabilityPanel agentId="kirk" mode="inspect" deps={{ fetchCapabilities: pending }} />);
    expect((await screen.findByRole('status', { name: 'Capabilities status' })).textContent).toBe('Capabilities: Loading.');
    expect(pending).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole('button', { name: /Retry/ })).toBeNull();
    cleanup();

    const unavailable = vi.fn(async (): Promise<CapabilitiesFixture> => { throw new ResourceReadError('unavailable'); });
    render(<CapabilityPanel agentId="kirk" mode="inspect" deps={{ fetchCapabilities: unavailable }} />);

    expect((await screen.findByRole('status', { name: 'Capabilities status' })).textContent)
      .toBe('Capabilities: Unavailable. Retry the request.');
    expect(unavailable).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId('capability-panel')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Retry Capabilities' }));
    await waitFor(() => expect(unavailable).toHaveBeenCalledTimes(2));
    // The second rejection lands as the same status, with the same Retry.
    expect(await screen.findByRole('button', { name: 'Retry Capabilities' })).toBeInTheDocument();
    cleanup();

    const denied = vi.fn(async (): Promise<CapabilitiesFixture> => { throw new ResourceReadError('unauthorized'); });
    render(<CapabilityPanel agentId="kirk" mode="inspect" deps={{ fetchCapabilities: denied }} />);
    expect((await screen.findByRole('status', { name: 'Capabilities status' })).textContent)
      .toBe('Capabilities: Access denied. Request appropriate access.');
    // Premise: the rejection was read (the status is its answer), and the case above shows this harness finds a Retry.
    expect(denied).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole('button', { name: /Retry/ })).toBeNull();
    cleanup();

    // The default reader classifies a 503 itself: the status is the one the route's answer earned.
    const serve = vi.fn<typeof fetch>(async () => json({ detail: 'registry down' }, 503));
    vi.stubGlobal('fetch', serve);
    render(<CapabilityPanel agentId="kirk 1" mode="inspect" />);
    expect((await screen.findByRole('status', { name: 'Capabilities status' })).textContent)
      .toBe('Capabilities: Unavailable. Retry the request.');
    expect(serve).toHaveBeenCalledTimes(1);
    expect(serve.mock.calls[0][0]).toBe('/api/agent/kirk%201/capabilities');
    fireEvent.click(screen.getByRole('button', { name: 'Retry Capabilities' }));
    await waitFor(() => expect(serve).toHaveBeenCalledTimes(2));
    expect(serve.mock.calls[1][0]).toBe('/api/agent/kirk%201/capabilities');
    expect(await screen.findByRole('button', { name: 'Retry Capabilities' })).toBeInTheDocument();
  });

  it("without a mode prop the panel renders the editor's states and openers (edit is the default)", async () => {
    const fetchCapabilities = vi.fn(async () => caps());
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities }} />);
    const panel = await loaded();

    // S4-D5: each row's state is its own element, and its opener is a collapsed disclosure, not an aria-pressed toggle.
    expect(panel.getAttribute('data-mode')).toBeNull();
    expect(screen.getByTestId('cap-state-tool-file_reader').textContent).toBe('On');
    expect(screen.getByTestId('cap-state-tool-web_search').textContent).toBe('Off');
    expect(screen.getByTestId('mesh-state-http_fetch').textContent).toBe('Enabled');
    expect(screen.getByTestId('mesh-state-run_python').textContent).toBe('Disabled');
    for (const id of ['cap-toggle-tool-file_reader', 'cap-toggle-tool-web_search', 'mesh-toggle-http_fetch', 'mesh-toggle-run_python']) {
      expect(screen.getByTestId(id).getAttribute('aria-expanded')).toBe('false');
    }
    expect(panel.textContent).toContain('TOOLS (2)');
    expect(panel.textContent).not.toContain('EXPLICIT TOOL GRANTS');
    cleanup();

    // "edit" asks for the same thing the missing prop does.
    render(<CapabilityPanel agentId="kirk" mode="edit" deps={{ fetchCapabilities }} />);
    await loaded();
    expect(screen.getByTestId('cap-state-skill-summarize').textContent).toBe('On');
  });

  it('a response for the previous crew member never lands on the next', async () => {
    const answers = new Map<string, { promise: Promise<CapabilitiesFixture>; resolve: (value: CapabilitiesFixture) => void }>();
    for (const id of ['kirk', 'spock']) {
      let resolve: (value: CapabilitiesFixture) => void = () => undefined;
      const promise = new Promise<CapabilitiesFixture>((done) => { resolve = done; });
      answers.set(id, { promise, resolve });
    }
    const fetchCapabilities = vi.fn((agentId: string) => answers.get(agentId)?.promise ?? new Promise<CapabilitiesFixture>(() => undefined));
    const own = (name: string): CapabilitiesFixture => ({
      ...caps(),
      tools: [{ id: `${name.toLowerCase()}_tool`, name, granted: true, source: 'grant' }],
    });

    const view = render(<CapabilityPanel agentId="kirk" mode="inspect" deps={{ fetchCapabilities }} />);
    // Premise: the read for kirk is in flight, and nothing is shown yet.
    expect(fetchCapabilities).toHaveBeenLastCalledWith('kirk');
    expect(screen.queryByTestId('capability-panel')).toBeNull();

    view.rerender(<CapabilityPanel agentId="spock" mode="inspect" deps={{ fetchCapabilities }} />);
    expect(fetchCapabilities).toHaveBeenLastCalledWith('spock');
    expect(fetchCapabilities).toHaveBeenCalledTimes(2);

    await act(async () => { answers.get('spock')?.resolve(own('SpockOnly')); });
    expect(await screen.findByText('SpockOnly')).toBeInTheDocument();

    // Kirk's answer arrives late, after spock's is on screen.
    await act(async () => { answers.get('kirk')?.resolve(own('KirkOnly')); });
    expect(screen.getByText('SpockOnly')).toBeInTheDocument();
    expect(screen.queryByText('KirkOnly')).toBeNull();
    expect(screen.getByTestId('capability-panel')).toBeInTheDocument();
    expect(screen.queryByRole('status', { name: 'Capabilities status' })).toBeNull();
  });

  it('a mesh row with no granted field reads its source, not "Disabled for this crew member"', async () => {
    const fixture = caps();
    const withoutGranted: MeshIntent = {
      id: 'no_granted', name: 'no_granted', description: 'no_granted description', requires_consensus: false,
      tier: 'core', origin: 'built_in', reachable: true, served: false, source: 'grant',
    };
    fixture.mesh_intents.push(withoutGranted);
    render(<CapabilityPanel agentId="kirk" mode="inspect" deps={{ fetchCapabilities: vi.fn(async () => fixture) }} />);
    await loaded();

    // Premise: the row is on screen and its fixture carries no granted key.
    expect(screen.getByTestId('mesh-row-no_granted')).toBeInTheDocument();
    expect('granted' in withoutGranted).toBe(false);

    expect(sourceOf('mesh-source-no_granted')).toBe('Granted explicitly');
    expect(sourceOf('mesh-source-no_granted')).not.toContain('Disabled');
  });
});
