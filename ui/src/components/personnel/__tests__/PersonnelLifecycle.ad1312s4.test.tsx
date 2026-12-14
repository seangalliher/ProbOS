/**
 * AD-1312 S4 (S4-D10, S4-D11), section 6.9: Personnel's lifecycle and box. One tree: a band stand-in, an outside button and the real
 * CrewPersonnelConsole over the real store, with `fetch` stubbed per exact URL with real `Response` objects (an unscripted read answers
 * 404, and any write is recorded so a case can say nothing was sent). Presses and keys go through user-event. A focus case asserts its
 * premise (the element is `document.activeElement`) before the press that can move it. The console reads and writes the main store
 * (`personnel*`), the window size and localStorage, so the `afterEach` restores all three, unstubs `fetch` and cleans up.
 */
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import CrewPersonnelConsole from '../CrewPersonnelConsole';
import { useStore } from '../../../store/useStore';

const MEMBERS = [
  { agent_id: 'agent-data', agent_type: 'science', callsign: 'Data', post: 'Operations Officer', department: 'science', rank: 'commander' },
  { agent_id: 'agent-worf', agent_type: 'security', callsign: 'Worf', post: 'Chief of Security', department: 'security', rank: 'lieutenant' },
];
const CATALOG = [
  { tool_id: 'file_reader', name: 'File Reader', tool_type: 'deterministic_function', description: 'Read files.', domain: 'engineering', department: 'engineering', enabled: true },
];
const caps = (id: string, name: string): object => ({
  tools: [{ id, name, granted: true, source: 'grant', origin: 'built_in', permission: 'read', grant_id: `g-${id}` }],
  skills: [],
  mesh_intents: [],
});

/** Every read the console, its Service Record and Tool Certifications make for the two members. */
function routes(): Record<string, unknown> {
  const table: Record<string, unknown> = {
    '/api/crew/roster': { crew: MEMBERS, count: MEMBERS.length },
    '/api/skills/registry': { skills: [] },
    '/api/tools': { tools: CATALOG, count: CATALOG.length },
    '/api/crew/roles': { roles: [] },
    '/api/skills/coverage': {
      skills: [
        { skill_id: 'active-listening', name: 'Active Listening', category: 'core', holder_count: 1, gap: false,
          holders: [{ agent_id: 'agent-data', callsign: 'Data', proficiency: 3, proficiency_label: 'Competent' }] },
        { skill_id: 'gap-skill', name: 'Gap Skill', category: 'core', holder_count: 0, holders: [], gap: true },
      ],
      crew_count: 2,
      gap_count: 1,
    },
    '/api/agent/agent-data/capabilities': caps('file_reader', 'File Reader'),
    '/api/agent/agent-worf/capabilities': caps('phaser_control', 'Phaser Control'),
  };
  for (const member of MEMBERS) {
    table[`/api/crew/${member.agent_id}/record`] = { agent_id: member.agent_id, callsign: member.callsign, vision_capable: false };
    table[`/api/crew/${member.agent_id}/tools`] = { agent_id: member.agent_id, certifications: [], count: 0 };
    table[`/api/crew/${member.agent_id}/standing-orders`] = { agent_id: member.agent_id, agent_type: member.agent_type, tiers: [] };
    table[`/api/crew/${member.agent_id}/skills`] = { agent_id: member.agent_id, skills: [], count: 0 };
  }
  return table;
}

interface Call { url: string; method: string }

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

/** GET answers its URL's body (404 when unscripted); any other method is recorded and answers 200. */
function ship(): Call[] {
  const calls: Call[] = [];
  const table = routes();
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const call = { url: String(input), method: init?.method ?? 'GET' };
    calls.push(call);
    if (call.method !== 'GET') return json({ ok: true });
    const body = table[call.url];
    return body === undefined ? json({ detail: 'not stubbed' }, 404) : json(body);
  }));
  return calls;
}
const writes = (calls: Call[]): Call[] => calls.filter(call => call.method !== 'GET');

const initialViewport = { w: window.innerWidth, h: window.innerHeight };

function setViewport(w: number, h: number): void {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: w });
  Object.defineProperty(window, 'innerHeight', { configurable: true, value: h });
}

function resizeTo(w: number, h: number): void {
  setViewport(w, h);
  act(() => { window.dispatchEvent(new Event('resize')); });
}

function Harness(): React.JSX.Element {
  return (
    <>
      <button type="button" id="hxi-nav-crew">Crew</button>
      <button type="button" data-testid="outside">Outside</button>
      <CrewPersonnelConsole />
    </>
  );
}

/** The opener holds focus when Personnel opens, as the control that opens it does. */
function openFrom(opener: HTMLElement | null = null): void {
  if (opener !== null) act(() => { opener.focus(); });
  act(() => { useStore.getState().openPersonnelConsole(); });
}

const closeStore = (): void => { act(() => { useStore.getState().closePersonnelConsole(); }); };
const console_ = (): HTMLElement => screen.getByTestId('personnel-console');
const isOpen = (): boolean => useStore.getState().personnelConsoleOpen;
const rowOf = (agentId: string): Promise<HTMLElement> => screen.findByTestId(`personnel-roster-row-${agentId}`);

/** Selects a member and waits for the opener of its tool row, so a draft can be opened from it. */
async function selectWithRows(user: ReturnType<typeof userEvent.setup>, agentId: string, toolId: string): Promise<HTMLElement> {
  await user.click(await rowOf(agentId));
  return screen.findByTestId(`cap-toggle-tool-${toolId}`);
}

/** Over the current `fetch` stub: the first read of `url` answers 503, the second waits for `release`, later reads pass through. */
function failThenHold(url: string): { release: () => void } {
  const real = globalThis.fetch;
  let reads = 0;
  let release: () => void = () => undefined;
  const gate = new Promise<void>(resolve => { release = resolve; });
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    if (String(input) === url) {
      reads += 1;
      if (reads === 1) return json({ detail: 'unavailable' }, 503);
      if (reads === 2) await gate;
    }
    return real(input, init);
  }));
  return { release: () => release() };
}

/** Opens Personnel with the read of `url` failing, presses its Retry while the second read is held, and checks where focus is. */
async function retryKeepsFocus(
  user: ReturnType<typeof userEvent.setup>, url: string, label: string, target: () => HTMLElement, select: string | null,
): Promise<void> {
  const held = failThenHold(url);
  const loading = (): boolean => screen.queryByRole('status', { name: `${label} status` })?.textContent?.includes(`${label}: Loading.`) ?? false;
  openFrom(screen.getByTestId('outside'));
  if (select !== null) await user.click(await rowOf(select));
  const retry = await screen.findByRole('button', { name: `Retry ${label}` });
  act(() => { retry.focus(); });
  // Premise: the failed status and its Retry exist, and the Retry holds focus before the press.
  expect(document.activeElement).toBe(retry);
  await user.click(retry);
  expect(screen.queryByRole('button', { name: `Retry ${label}` })).toBeNull();
  expect(loading()).toBe(true);
  expect(document.activeElement).toBe(target());
  await act(async () => { held.release(); });
  await waitFor(() => expect(loading()).toBe(false));
  expect(document.activeElement).toBe(target());
  await user.keyboard('{Escape}');
  expect(isOpen()).toBe(false);
}

function resetStore(): void {
  const initial = useStore.getInitialState();
  useStore.setState({
    personnelConsoleOpen: initial.personnelConsoleOpen,
    personnelConsoleAgentId: initial.personnelConsoleAgentId,
    personnelDisplayMode: initial.personnelDisplayMode,
    personnelWindowRect: initial.personnelWindowRect,
  });
}

beforeEach(() => {
  localStorage.clear();
  resetStore();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  localStorage.clear();
  resetStore();
  setViewport(initialViewport.w, initialViewport.h);
});

describe('Personnel lifecycle and box (AD-1312 S4, 6.9)', () => {
  it('6.9-1 Escape and the header Close close Personnel and return focus to the opener, or to #hxi-nav-crew when it is gone', async () => {
    const user = userEvent.setup();
    ship();
    render(<Harness />);
    const outside = screen.getByTestId('outside');

    openFrom(outside);
    expect(isOpen()).toBe(true);
    // Premise: the console took focus from the outside button, so the key below is pressed inside it.
    expect(document.activeElement).toBe(console_());
    await user.keyboard('{Escape}');
    expect(isOpen()).toBe(false);
    expect(outside).toHaveFocus();

    // The opener is removed while Personnel is open: the fallback is the band's Crew item, not the outside button.
    const other = render(<button type="button">Opener</button>);
    const opener = other.getByRole('button', { name: 'Opener' });
    openFrom(opener);
    other.unmount();
    expect(opener.isConnected).toBe(false);
    expect(isOpen()).toBe(true);
    expect(document.activeElement).toBe(console_());
    await user.keyboard('{Escape}');
    expect(isOpen()).toBe(false);
    expect(document.getElementById('hxi-nav-crew')).toHaveFocus();
    expect(outside).not.toHaveFocus();

    openFrom(outside);
    expect(isOpen()).toBe(true);
    const closeButton = screen.getByRole('button', { name: 'Close Crew Personnel Console' });
    // Premise: the header control is a button, so the press below is the one a keyboard or a pointer makes.
    expect(closeButton.tagName).toBe('BUTTON');
    await user.click(closeButton);
    expect(isOpen()).toBe(false);
    expect(outside).toHaveFocus();

    // A Retry that unmounts its own button first focuses an element that survives, so Escape still closes Personnel.
    // The console keeps its selection while closed, so a leg that needs a fresh Service Record read selects a member not yet read.
    await retryKeepsFocus(user, '/api/crew/roster', 'Personnel roster', console_, null);
    await retryKeepsFocus(user, '/api/crew/agent-data/record', 'Service record', () => screen.getByTestId('sr-record-status'), 'agent-data');
    await retryKeepsFocus(user, '/api/crew/agent-worf/tools', 'Tool certifications', () => screen.getByTestId('sr-section-qualifications'), 'agent-worf');

    // Skill coverage sits behind the Skills view, which the helper does not press, so the leg presses it inline.
    const coverageHeld = failThenHold('/api/skills/coverage');
    const coverageLoading = (): boolean => screen.queryByRole('status', { name: 'Skill coverage status' })?.textContent?.includes('Skill coverage: Loading.') ?? false;
    openFrom(outside);
    await user.click(screen.getByTestId('personnel-tab-skills'));
    const coverageRetry = await screen.findByRole('button', { name: 'Retry Skill coverage' });
    act(() => { coverageRetry.focus(); });
    // Premise: the failed status and its Retry exist, and the Retry holds focus before the press.
    expect(document.activeElement).toBe(coverageRetry);
    await user.click(coverageRetry);
    expect(screen.queryByRole('button', { name: 'Retry Skill coverage' })).toBeNull();
    expect(coverageLoading()).toBe(true);
    expect(document.activeElement).toBe(screen.getByRole('region', { name: 'Skill coverage' }));
    await act(async () => { coverageHeld.release(); });
    await waitFor(() => expect(coverageLoading()).toBe(false));
    expect(document.activeElement).toBe(screen.getByRole('region', { name: 'Skill coverage' }));
    await user.keyboard('{Escape}');
    expect(isOpen()).toBe(false);
  });

  it('6.9-2 Escape inside an open capability draft removes only the draft; a second Escape closes Personnel', async () => {
    const user = userEvent.setup();
    const calls = ship();
    render(<Harness />);
    openFrom(screen.getByTestId('outside'));
    const opener = await selectWithRows(user, 'agent-data', 'file_reader');

    await user.click(opener);
    expect(screen.getByTestId('cap-draft')).toBeInTheDocument();
    // Premise: the strip took focus on mount, so Escape is pressed inside it.
    expect(screen.getByTestId('cap-draft-cancel')).toHaveFocus();
    await user.keyboard('{Escape}');
    expect(screen.queryByTestId('cap-draft')).toBeNull();
    expect(isOpen()).toBe(true);
    expect(opener).toHaveFocus();

    await user.keyboard('{Escape}');
    expect(isOpen()).toBe(false);
    expect(writes(calls)).toEqual([]);
  });

  it('6.9-3 the header controls, roster rows and view buttons are buttons: Tab reaches them, Enter operates them, and state is in aria-current and aria-pressed', async () => {
    const user = userEvent.setup();
    ship();
    render(<Harness />);
    openFrom(screen.getByTestId('outside'));
    // Premise: focus starts on the console, which is not a tab stop, so each Tab lands on the next control inside it.
    expect(document.activeElement).toBe(console_());
    expect(console_().tabIndex).toBe(-1);
    for (const name of ['Dock Crew Personnel Console', 'Maximize Crew Personnel Console', 'Close Crew Personnel Console']) {
      await user.tab();
      expect(document.activeElement).toBe(screen.getByRole('button', { name }));
    }

    const data = await rowOf('agent-data');
    const worf = await rowOf('agent-worf');
    expect([data.tagName, worf.tagName]).toEqual(['BUTTON', 'BUTTON']);
    // Premise: before Enter nothing is selected, so aria-current below is what Enter caused.
    expect(data).not.toHaveAttribute('aria-current');
    expect(worf).not.toHaveAttribute('aria-current');
    act(() => { data.focus(); });
    await user.keyboard('{Enter}');
    expect(data).toHaveAttribute('aria-current', 'true');
    expect(worf).not.toHaveAttribute('aria-current');
    expect(await screen.findByTestId('service-record')).toBeInTheDocument();

    const pressed = (view: string): string | null => screen.getByTestId(`personnel-tab-${view}`).getAttribute('aria-pressed');
    expect(['roster', 'roles', 'skills', 'tools', 'clinical'].map(pressed)).toEqual(['true', 'false', 'false', 'false', 'false']);
    await user.click(screen.getByTestId('personnel-tab-tools'));
    expect(['roster', 'roles', 'skills', 'tools', 'clinical'].map(pressed)).toEqual(['false', 'false', 'false', 'true', 'false']);

    const dock = screen.getByRole('button', { name: 'Dock Crew Personnel Console' });
    act(() => { dock.focus(); });
    expect(console_().getAttribute('data-mode')).toBe('floating');
    await user.keyboard('{Enter}');
    expect(console_().getAttribute('data-mode')).toBe('docked');
    expect(screen.getByRole('button', { name: 'Undock Crew Personnel Console' })).toHaveFocus();
  });

  it('6.9-4 switching to the Tool Certs view, or selecting another crew member, removes an open draft and sends nothing', async () => {
    const user = userEvent.setup();
    const calls = ship();
    render(<Harness />);
    openFrom(screen.getByTestId('outside'));

    await user.click(await selectWithRows(user, 'agent-data', 'file_reader'));
    expect(screen.getByTestId('cap-draft')).toBeInTheDocument();
    await user.click(await rowOf('agent-worf'));
    const worfOpener = await screen.findByTestId('cap-toggle-tool-phaser_control');
    expect(screen.queryByTestId('cap-draft')).toBeNull();

    await user.click(worfOpener);
    // Premise: the second draft is open, so what the view switch removes is a draft that existed.
    expect(screen.getByTestId('cap-draft')).toBeInTheDocument();
    await user.click(screen.getByTestId('personnel-tab-tools'));
    await screen.findByTestId('tool-agent-select');
    expect(screen.queryByTestId('cap-draft')).toBeNull();
    await user.click(screen.getByTestId('personnel-tab-roster'));
    await screen.findByTestId('cap-toggle-tool-phaser_control');
    expect(screen.queryByTestId('cap-draft')).toBeNull();
    expect(writes(calls)).toEqual([]);
  });

  it('6.9-5 at 390 by 844 the stored rectangle keeps its bytes, the box fills the window under the band, and the roster sits above the record', async () => {
    const stored = { x: 5000, y: 5000, w: 2000, h: 2000 };
    const bytes = JSON.stringify(stored);
    localStorage.setItem('probos.personnel.rect', bytes);
    useStore.setState({ personnelWindowRect: stored });
    setViewport(390, 844);
    ship();
    render(<Harness />);
    openFrom(screen.getByTestId('outside'));
    await rowOf('agent-data');

    const box = console_();
    expect([box.style.position, box.style.left, box.style.top, box.style.width, box.style.height]).toEqual(['fixed', '0px', '40px', '390px', '804px']);
    expect(localStorage.getItem('probos.personnel.rect')).toBe(bytes);
    expect(useStore.getState().personnelWindowRect).toBe(stored);

    const roster = screen.getByTestId('personnel-roster-pane');
    const record = screen.getByTestId('personnel-record-pane');
    expect(roster.parentElement).toBe(record.parentElement);
    expect(roster.parentElement?.style.flexDirection).toBe('column');
    expect(roster.compareDocumentPosition(record) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect([roster.style.width, roster.style.maxHeight, roster.style.flexShrink]).toEqual(['100%', '322px', '0']);
    expect(record.style.padding).toBe('16px');

    // A press on the header and a move of the pointer change neither the store nor the storage, and there is no resize handle.
    fireEvent.mouseDown(screen.getByText("SHIP'S OFFICE").parentElement as HTMLElement, { clientX: 200, clientY: 100 });
    fireEvent.mouseMove(window, { clientX: 300, clientY: 250 });
    fireEvent.mouseUp(window);
    expect(useStore.getState().personnelWindowRect).toBe(stored);
    expect(localStorage.getItem('probos.personnel.rect')).toBe(bytes);
    expect(screen.queryByTestId('personnel-resize-handle')).toBeNull();
  });

  it('6.9-6 closing Personnel through the store ends an open draft in the record and in Tool Certs, and nothing is sent', async () => {
    const user = userEvent.setup();
    const calls = ship();
    render(<Harness />);
    openFrom(screen.getByTestId('outside'));

    await user.click(await selectWithRows(user, 'agent-data', 'file_reader'));
    // Premise: a draft is open in the record before the close.
    expect(screen.getByTestId('cap-draft')).toBeInTheDocument();
    closeStore();
    expect(isOpen()).toBe(false);
    expect(screen.queryByTestId('cap-draft')).toBeNull();
    openFrom();
    expect(isOpen()).toBe(true);
    expect(await screen.findByTestId('cap-toggle-tool-file_reader')).toBeInTheDocument();
    expect(screen.queryByTestId('cap-draft')).toBeNull();

    await user.click(screen.getByTestId('personnel-tab-tools'));
    await screen.findByText('File Reader');
    await screen.findByRole('option', { name: /Data/ });
    await user.selectOptions(screen.getByTestId('tool-agent-select'), 'agent-data');
    await screen.findByTestId('tool-cert-empty');
    await user.selectOptions(screen.getByTestId('tool-grant-tool'), 'file_reader');
    await user.click(screen.getByTestId('tool-grant-submit'));
    // Premise: a certify draft is open in the Tool Certs view before the close.
    expect(screen.getByTestId('tool-cert-draft')).toBeInTheDocument();
    closeStore();
    expect(screen.queryByTestId('tool-cert-draft')).toBeNull();
    openFrom();
    expect(isOpen()).toBe(true);
    expect(screen.getByTestId('tool-grant-submit')).toBeInTheDocument();
    expect(screen.queryByTestId('tool-cert-draft')).toBeNull();
    expect(writes(calls)).toEqual([]);
  });

  it('6.9-7 a resize from 390 to 1440 gives the stored left and top, and a header drag then writes the rectangle', async () => {
    setViewport(390, 844);
    ship();
    render(<Harness />);
    openFrom(screen.getByTestId('outside'));
    await rowOf('agent-data');
    const box = console_();
    // Premise: at 390 the box is the full window, so the stored position below is what the resize brought back.
    expect([box.style.left, box.style.top, box.style.width, box.style.height]).toEqual(['0px', '40px', '390px', '804px']);

    resizeTo(1440, 900);
    expect([box.style.left, box.style.top, box.style.width, box.style.height]).toEqual(['120px', '80px', '880px', '660px']);
    const roster = screen.getByTestId('personnel-roster-pane');
    expect(roster.parentElement?.style.flexDirection).toBe('row');
    expect(roster.style.width).toBe('260px');
    expect(screen.getByTestId('personnel-record-pane').style.padding).toBe('24px');
    expect(screen.getByTestId('personnel-resize-handle')).toBeInTheDocument();

    fireEvent.mouseDown(screen.getByText("SHIP'S OFFICE").parentElement as HTMLElement, { clientX: 200, clientY: 100 });
    fireEvent.mouseMove(window, { clientX: 300, clientY: 250 });
    fireEvent.mouseUp(window);
    expect(useStore.getState().personnelWindowRect).toEqual({ x: 220, y: 230, w: 880, h: 660 });
    expect(box.style.left).toBe('220px');
  });

  it('6.9-8 the crew pickers keep their minimum widths and a linked label, an empty coverage row is a button with no expanded state, and the order textarea is named by its placeholder', async () => {
    const user = userEvent.setup();
    const calls = ship();
    render(<Harness />);
    openFrom(screen.getByTestId('outside'));

    // (a) The Roles picker: a real label above the select, the 240 px floor on the field container.
    await user.click(screen.getByTestId('personnel-tab-roles'));
    const roleSelect = await screen.findByLabelText('Apply to crew member');
    expect(roleSelect).toBe(screen.getByTestId('role-agent-select'));
    expect(roleSelect.hasAttribute('aria-label')).toBe(false);
    const roleLabel = document.getElementById(roleSelect.getAttribute('aria-labelledby') ?? '');
    expect(roleLabel).not.toBeNull();
    expect(roleLabel?.tagName).toBe('LABEL');
    expect(roleLabel?.getAttribute('for')).toBe(roleSelect.id);
    expect(roleSelect.id).not.toBe('');
    expect(roleSelect.parentElement?.style.width).toBe('fit-content');
    expect(roleSelect.parentElement?.style.minWidth).toBe('240px');

    // (b) The Tool Certs picker: the 200 px floor on a wrapper, the select filling it.
    await user.click(screen.getByTestId('personnel-tab-tools'));
    const toolSelect = await screen.findByTestId('tool-agent-select');
    expect(toolSelect.style.width).toBe('100%');
    const toolWrapper = toolSelect.parentElement;
    expect(toolWrapper?.style.minWidth).toBe('200px');
    expect(toolWrapper?.previousElementSibling?.textContent).toBe('TOOL QUALIFICATIONS');

    // (c) Skills: a row with holders expands; a row with none is a button that never claims a state.
    await user.click(screen.getByTestId('personnel-tab-skills'));
    const filled = await screen.findByTestId('coverage-row-active-listening');
    const empty = screen.getByTestId('coverage-row-gap-skill');
    expect(filled.getAttribute('aria-expanded')).toBe('false');
    await user.click(filled);
    expect(filled.getAttribute('aria-expanded')).toBe('true');
    expect(screen.getByTestId('coverage-holders-active-listening')).toBeInTheDocument();
    expect(empty.tagName).toBe('BUTTON');
    expect(empty.hasAttribute('aria-expanded')).toBe(false);
    await user.click(empty);
    expect(empty.hasAttribute('aria-expanded')).toBe(false);
    expect(screen.queryByTestId('coverage-holders-gap-skill')).toBeNull();
    expect(filled.getAttribute('aria-expanded')).toBe('true');

    // (d) The record view: the order textarea is named by its own placeholder, dots included.
    await user.click(screen.getByTestId('personnel-tab-roster'));
    await user.click(await rowOf('agent-data'));
    const order = await screen.findByRole('textbox', { name: "Issue a Captain's order..." });
    expect(order).toBe(screen.getByTestId('so-issue-content'));
    expect(order.getAttribute('placeholder')).toBe("Issue a Captain's order...");
    expect(order).toHaveAccessibleName(order.getAttribute('placeholder') ?? '');

    expect(writes(calls)).toEqual([]);
  });
});
