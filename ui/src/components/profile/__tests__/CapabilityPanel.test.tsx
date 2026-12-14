// AD-983c: CapabilityPanel render + toggle tests. The Captain surface for
// per-agent tool/skill enablement (AD-983 Copilot-parity epic, generalizing
// the AD-982 vision toggle). Uses the `deps` injection so no global fetch mock
// is needed. HXI #3 (no emoji) is asserted.
import { describe, it, expect, afterEach, vi } from 'vitest';
import { act, render, screen, cleanup, fireEvent, waitFor, within } from '@testing-library/react';
import { CapabilityPanel, type AgentCapability, type MeshIntent } from '../CapabilityPanel';
import type { WriteAnswer } from '../../crew/accessDraft';

afterEach(cleanup);

// Matches any emoji / pictographic codepoint (HXI #3 guard).
const EMOJI = /\p{Extended_Pictographic}/u;

// AD-1312 S4 (S4-D5): the writer answers a WriteAnswer, and a row changes only with a read that follows the write.
const WROTE: WriteAnswer = { status: 200, detail: null, body: null };
const REFUSED: WriteAnswer = { status: 500, detail: null, body: null };

function held<T>(): { promise: Promise<T>; resolve: (value: T) => void } {
  let resolve: (value: T) => void = () => undefined;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

function makeCaps(): { tools: AgentCapability[]; skills: AgentCapability[]; mesh_intents: MeshIntent[] } {
  return {
    tools: [
      { id: 'file_reader', name: 'File Reader', granted: true, source: 'role_default', origin: 'built_in' },
      { id: 'web_search', name: 'Web Search', granted: false, source: 'restriction', origin: 'mcp' },
    ],
    skills: [
      { id: 'summarize', name: 'Summarize', granted: true, source: 'grant' },
      { id: 'translate', name: 'Translate', granted: false, source: 'dept_default' },
    ],
    mesh_intents: [
      { id: 'run_python', name: 'run_python', description: 'Run a script', requires_consensus: true, tier: 'core', origin: 'built_in', reachable: true },
      { id: 'http_fetch', name: 'http_fetch', description: 'Fetch a URL', requires_consensus: false, tier: 'core', origin: 'built_in', reachable: true },
    ],
  };
}

describe('AD-983c CapabilityPanel', () => {
  it('shows the loading status before the fetch resolves', () => {
    const fetchCapabilities = vi.fn(() => new Promise<never>(() => {})); // never resolves
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities }} />);
    // S4-D15: the read is a ResourceState shown through ResourceStatus; the cap-panel-loading placeholder is gone.
    expect(screen.getByRole('status', { name: 'Capabilities status' }).textContent).toBe('Capabilities: Loading.');
    expect(screen.queryByTestId('capability-panel')).toBeNull();
  });

  it('renders TOOLS and SKILLS sections with counts and rows', async () => {
    const caps = makeCaps();
    const fetchCapabilities = vi.fn(async () => caps);
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities }} />);

    await waitFor(() => expect(screen.getByTestId('capability-panel')).toBeTruthy());
    const panel = screen.getByTestId('capability-panel');
    expect(panel.textContent).toContain('TOOLS (2)');
    expect(panel.textContent).toContain('SKILLS (2)');
    expect(screen.getByTestId('cap-row-tool-file_reader')).toBeTruthy();
    expect(screen.getByTestId('cap-row-skill-translate')).toBeTruthy();
  });

  it('reflects granted state On/Off per row, and each opener is collapsed (no aria-pressed)', async () => {
    const fetchCapabilities = vi.fn(async () => makeCaps());
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities }} />);
    await waitFor(() => screen.getByTestId('capability-panel'));

    // S4-D5: the state is its own element and the opener only opens a draft, so it is a disclosure and not a toggle.
    const granted = screen.getByTestId('cap-state-tool-file_reader');
    const ungranted = screen.getByTestId('cap-state-tool-web_search');
    expect(granted.textContent).toBe('On');
    expect(ungranted.textContent).toBe('Off');
    for (const id of ['cap-toggle-tool-file_reader', 'cap-toggle-tool-web_search']) {
      expect(screen.getByTestId(id).getAttribute('aria-expanded')).toBe('false');
      expect(screen.getByTestId(id).hasAttribute('aria-pressed')).toBe(false);
    }
  });

  it('renders human source labels (grant / restriction / role_default / dept_default)', async () => {
    const fetchCapabilities = vi.fn(async () => makeCaps());
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities }} />);
    await waitFor(() => screen.getByTestId('capability-panel'));
    const panel = screen.getByTestId('capability-panel');
    // S4-D1: the editor says the S1a words. A tool row's role_default is a source the tool route never sends (measurement 10.1).
    expect(screen.getByTestId('cap-source-tool-file_reader').textContent).toBe('Source not reported');
    expect(screen.getByTestId('cap-source-tool-web_search').textContent).toBe('Restricted');
    expect(screen.getByTestId('cap-source-skill-summarize').textContent).toBe('Granted explicitly');
    expect(screen.getByTestId('cap-source-skill-translate').textContent).toBe('From department and rank');
    for (const retired of ['role default', 'dept default']) expect(panel.textContent).not.toContain(retired);
  });

  it('a tool Grant… draft POSTs {kind, id, enabled} on Apply, and the row changes only with the re-read', async () => {
    // S4-D5: no optimistic flip. The editor reads, Apply reads again, writes once, and the re-read (held here) is what changes the rows.
    const afterWrite = makeCaps();
    afterWrite.tools.push({ id: 'web_search', name: 'Web Search', granted: true, source: 'grant', origin: 'mcp', permission: 'read', grant_id: 'g9' });
    const reread = held<ReturnType<typeof makeCaps>>();
    const fetchCapabilities = vi.fn()
      .mockResolvedValueOnce(makeCaps())
      .mockResolvedValueOnce(makeCaps())
      .mockReturnValueOnce(reread.promise);
    const setCapability = vi.fn(async () => WROTE);
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities, setCapability }} />);
    await waitFor(() => screen.getByTestId('capability-panel'));

    expect(screen.getByTestId('cap-state-tool-web_search').textContent).toBe('Off');
    expect(screen.getByTestId('cap-toggle-tool-web_search').textContent).toBe('Grant…');
    fireEvent.click(screen.getByTestId('cap-toggle-tool-web_search'));
    expect(setCapability).not.toHaveBeenCalled();
    fireEvent.click(screen.getByTestId('cap-draft-confirm'));

    await waitFor(() => expect(setCapability).toHaveBeenCalledWith('kirk', 'tool', 'web_search', true));
    expect(screen.getByTestId('cap-state-tool-web_search').textContent).toBe('Off');
    expect(screen.queryByTestId('cap-state-tool-web_search-2')).toBeNull();

    await act(async () => { reread.resolve(afterWrite); });
    await waitFor(() => expect(screen.getByTestId('cap-state-tool-web_search-2').textContent).toBe('On'));
  });

  it('a failed POST leaves the row as the ship reports it: there is no optimistic flip to revert', async () => {
    const fetchCapabilities = vi.fn(async () => makeCaps());
    const setCapability = vi.fn(async () => REFUSED); // server rejects
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities, setCapability }} />);
    await waitFor(() => screen.getByTestId('capability-panel'));

    const state = screen.getByTestId('cap-state-skill-translate');
    expect(state.textContent).toBe('Off');
    fireEvent.click(screen.getByTestId('cap-toggle-skill-translate'));
    fireEvent.click(screen.getByTestId('cap-draft-confirm'));
    // S4-D5: the row never reads On, in flight or after the failure; the strip says what the ship answered.
    expect(state.textContent).toBe('Off');
    await waitFor(() => expect(within(screen.getByTestId('cap-draft')).getByRole('status').textContent)
      .toBe('The ship answered HTTP 500, and a fresh read shows no change.'));
    expect(state.textContent).toBe('Off');
  });

  it('shows the failed-read status when the fetch rejects', async () => {
    const fetchCapabilities = vi.fn(async () => { throw new Error('boom'); });
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities }} />);
    // S4-D15: a failed read is said through ResourceStatus, with a Retry; "Capabilities unavailable." is gone.
    await waitFor(() => expect(screen.getByRole('status', { name: 'Capabilities status' }).textContent)
      .toBe('Capabilities: Request failed. Retry the request.'));
    expect(screen.getByRole('button', { name: 'Retry Capabilities' })).toBeTruthy();
  });

  it('renders empty-state copy when an agent has no tools or skills', async () => {
    const fetchCapabilities = vi.fn(async () => ({ tools: [], skills: [], mesh_intents: [] }));
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities }} />);
    await waitFor(() => screen.getByTestId('capability-panel'));
    const panel = screen.getByTestId('capability-panel');
    expect(panel.textContent).toContain('TOOLS (0)');
    // AD-1006: the empty-tools state explains what tools are (resolves the
    // "0 tools / nothing feels new" confusion), not a bare "No tools.".
    expect(screen.getByTestId('cap-tools-empty').textContent).toContain('callable');
    expect(panel.textContent).toContain('SKILLS (0)');
    expect(panel.textContent).toContain('No skills.');
  });

  it('uses NO emoji (HXI #3 — stroke/SVG/text only)', async () => {
    const fetchCapabilities = vi.fn(async () => makeCaps());
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities }} />);
    await waitFor(() => screen.getByTestId('capability-panel'));
    const panel = screen.getByTestId('capability-panel');
    expect(EMOJI.test(panel.textContent || '')).toBe(false);
    expect(EMOJI.test(panel.innerHTML)).toBe(false);
  });

  it('refetches when the agentId changes', async () => {
    const fetchCapabilities = vi.fn(async () => makeCaps());
    const { rerender } = render(
      <CapabilityPanel agentId="kirk" deps={{ fetchCapabilities }} />,
    );
    await waitFor(() => screen.getByTestId('capability-panel'));
    expect(fetchCapabilities).toHaveBeenCalledWith('kirk');

    rerender(<CapabilityPanel agentId="spock" deps={{ fetchCapabilities }} />);
    await waitFor(() => expect(fetchCapabilities).toHaveBeenCalledWith('spock'));
  });

  // ── AD-1000a/b: provenance + mesh-intent visibility ────────────────────
  it('renders the CAPABILITIES (mesh) section with rows', async () => {
    const fetchCapabilities = vi.fn(async () => makeCaps());
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities }} />);
    await waitFor(() => screen.getByTestId('capability-panel'));
    const panel = screen.getByTestId('capability-panel');
    // AD-1006: neither test intent carries served=true, so both land in CAN REQUEST.
    expect(panel.textContent).toContain('CAPABILITIES — CAN REQUEST (2)');
    expect(panel.textContent).toContain('CAPABILITIES — SERVES (0)');
    expect(screen.getByTestId('mesh-row-run_python')).toBeTruthy();
    expect(screen.getByTestId('mesh-row-http_fetch')).toBeTruthy();
  });

  it('flags a write mesh intent with a consensus badge', async () => {
    const caps = makeCaps();
    caps.mesh_intents[0].served = true;  // keep run_python read-only for this check
    const fetchCapabilities = vi.fn(async () => caps);
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities }} />);
    await waitFor(() => screen.getByTestId('capability-panel'));
    // run_python requires consensus; http_fetch does not.
    expect(screen.getByTestId('mesh-consensus-run_python')).toBeTruthy();
    expect(screen.queryByTestId('mesh-consensus-http_fetch')).toBeNull();
  });

  it('shows the tool origin taxonomy (built-in / MCP)', async () => {
    const fetchCapabilities = vi.fn(async () => makeCaps());
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities }} />);
    await waitFor(() => screen.getByTestId('capability-panel'));
    expect(screen.getByTestId('cap-origin-tool-file_reader').textContent).toBe('built-in');
    expect(screen.getByTestId('cap-origin-tool-web_search').textContent).toBe('MCP');
  });

  it('CAN REQUEST mesh rows are toggleable; SERVES rows are not (AD-1008)', async () => {
    const caps = makeCaps();
    caps.mesh_intents[0].served = true;   // run_python = served -> read-only
    // http_fetch stays CAN REQUEST -> toggleable
    const fetchCapabilities = vi.fn(async () => caps);
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities }} />);
    await waitFor(() => screen.getByTestId('capability-panel'));
    expect(screen.queryByTestId('mesh-toggle-run_python')).toBeNull();   // served
    expect(screen.getByTestId('mesh-toggle-http_fetch')).toBeTruthy();   // can-request
  });

  it('a CAN REQUEST capability Disable… draft POSTs kind=capability on Apply (AD-1008)', async () => {
    // S4-D5: no optimistic disable. The row reads Enabled until the re-read (held here) says otherwise.
    const afterWrite = makeCaps();
    afterWrite.mesh_intents[1] = { ...afterWrite.mesh_intents[1], granted: false, source: 'restriction' };
    const reread = held<ReturnType<typeof makeCaps>>();
    const fetchCapabilities = vi.fn()
      .mockResolvedValueOnce(makeCaps())
      .mockResolvedValueOnce(makeCaps())
      .mockReturnValueOnce(reread.promise);
    const setCapability = vi.fn(async () => WROTE);
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities, setCapability }} />);
    await waitFor(() => screen.getByTestId('capability-panel'));
    const state = screen.getByTestId('mesh-state-http_fetch');
    const opener = screen.getByTestId('mesh-toggle-http_fetch');
    expect(state.textContent).toBe('Enabled');   // granted defaults to true
    expect(opener.textContent).toBe('Disable…');
    fireEvent.click(opener);
    expect(setCapability).not.toHaveBeenCalled();
    fireEvent.click(screen.getByTestId('cap-draft-confirm'));
    await waitFor(() => expect(setCapability).toHaveBeenCalledWith('kirk', 'capability', 'http_fetch', false));
    expect(state.textContent).toBe('Enabled');

    await act(async () => { reread.resolve(afterWrite); });
    await waitFor(() => expect(screen.getByTestId('mesh-state-http_fetch').textContent).toBe('Disabled'));
  });

  it('a failed capability POST leaves the row as the ship reports it (AD-1008)', async () => {
    const fetchCapabilities = vi.fn(async () => makeCaps());
    const setCapability = vi.fn(async () => REFUSED);
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities, setCapability }} />);
    await waitFor(() => screen.getByTestId('capability-panel'));
    const state = screen.getByTestId('mesh-state-http_fetch');
    fireEvent.click(screen.getByTestId('mesh-toggle-http_fetch'));
    fireEvent.click(screen.getByTestId('cap-draft-confirm'));
    // S4-D5: the row reads Enabled in flight and after the failure; there is nothing to revert.
    expect(state.textContent).toBe('Enabled');
    await waitFor(() => expect(within(screen.getByTestId('cap-draft')).getByRole('status').textContent)
      .toBe('The ship answered HTTP 500, and a fresh read shows no change.'));
    expect(state.textContent).toBe('Enabled');
  });

  it('renders empty mesh copy when none are reachable', async () => {
    const fetchCapabilities = vi.fn(async () => ({ ...makeCaps(), mesh_intents: [] }));
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities }} />);
    await waitFor(() => screen.getByTestId('capability-panel'));
    const panel = screen.getByTestId('capability-panel');
    expect(panel.textContent).toContain('CAPABILITIES — CAN REQUEST (0)');
    expect(panel.textContent).toContain('No mesh capabilities.');
  });

  // ── AD-1006: serves vs can-request split ─────────────────────────────
  it('splits served intents from the ship-wide reachable set', async () => {
    const caps = makeCaps();
    // The agent SERVES run_python; http_fetch is ship-wide reachable only.
    caps.mesh_intents[0].served = true;
    const fetchCapabilities = vi.fn(async () => caps);
    render(<CapabilityPanel agentId="counselor" deps={{ fetchCapabilities }} />);
    await waitFor(() => screen.getByTestId('capability-panel'));
    const panel = screen.getByTestId('capability-panel');
    expect(panel.textContent).toContain('CAPABILITIES — SERVES (1)');
    expect(panel.textContent).toContain('CAPABILITIES — CAN REQUEST (1)');
    // Both still render their rows; the split is presentational, not a filter.
    expect(screen.getByTestId('mesh-row-run_python')).toBeTruthy();
    expect(screen.getByTestId('mesh-row-http_fetch')).toBeTruthy();
  });

  it('shows the no-specialty empty state when the agent serves nothing', async () => {
    const fetchCapabilities = vi.fn(async () => makeCaps()); // no served flags
    render(<CapabilityPanel agentId="kirk" deps={{ fetchCapabilities }} />);
    await waitFor(() => screen.getByTestId('capability-panel'));
    expect(screen.getByTestId('cap-serves-empty').textContent).toContain('skills and reasoning');
  });
});
