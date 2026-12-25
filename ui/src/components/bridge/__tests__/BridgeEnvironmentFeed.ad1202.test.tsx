import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

vi.mock('../../../audio/soundEngine', () => ({
  soundEngine: {
    initialized: true,
    init: vi.fn(),
    setMuted: vi.fn(),
    setVolume: vi.fn(),
    volume: 0.5,
  },
}));
vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  getAvailableVoices: vi.fn(() => []),
  setPreferredVoiceName: vi.fn(),
  getCurrentVoiceName: vi.fn(() => 'Default'),
  speakResponse: vi.fn(),
}));

import { BridgePanel } from '../../BridgePanel';
import { BridgeEnvironment } from '../BridgeEnvironment';
import { soundEngine } from '../../../audio/soundEngine';
import { getAvailableVoices, getCurrentVoiceName, setPreferredVoiceName, speakResponse } from '../../../audio/voice';
import { useStore } from '../../../store/useStore';
import type { AgentTaskView, NotificationView } from '../../../store/types';
import type { FaultList } from '../../../hooks/useFaultReports';
import fixture from '../../../../e2e/fixtures/ad1207-faults.json';

const NOW_S = Math.floor(Date.now() / 1000);
/** The notification context route takes 64 hex characters; the pre-clear offer 32. */
const NOTIFICATION_ID = 'a'.repeat(64);
const OFFER = 'b'.repeat(32);
const RECORD = '0f8f5a3e-8a41-4a8e-9b0e-3d7c2f1e9a10';
const EXPIRES = 2_000_000_000;
const CONTEXT = `/api/notifications/${NOTIFICATION_ID}/context`;
const PRE_CLEAR = '/api/decision-pre-clearances';
const NOTIFICATION_NAME = 'Open room context: Crew session failed';

const FAULTS = fixture.pending.list as FaultList;
const THREAD = {
  id: 'thread-1', title: 'Hull integrity review', author_callsign: 'LaForge',
  locked: false, reply_count: 3, channel_name: 'engineering',
};
const SETTINGS = { dm_min_rank: 'ensign', recreation_min_rank: 'lieutenant' };
const SERVICES = { services: [{ name: 'Ward Room', status: 'online' }] };

const NATURAL = 'Microsoft Aria Online (Natural) - English (United States)';
const ONLINE = 'Microsoft Guy Online - English (United States)';
const LOCAL = 'Google US English';
const SPANISH = 'Microsoft Sabina - Spanish (Mexico)';
const voice = (name: string): SpeechSynthesisVoice => ({
  name, lang: 'en-US', default: false, localService: false, voiceURI: name,
});

const SWITCHES = [
  { name: 'Ambient sound', off: 'Enable ambient sounds', on: 'Mute ambient sounds' },
  { name: 'Voice output', off: 'Enable voice output', on: 'Disable voice' },
  { name: 'Wake-word', off: 'Enable wake-word listening ("Computer\u2026")', on: 'Disable wake-word listening' },
  { name: 'Visual legend', off: 'Toggle visual legend', on: 'Toggle visual legend' },
] as const;

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

type User = ReturnType<typeof userEvent.setup>;
type Reply = (url: URL, init?: RequestInit) => Response | Promise<Response> | undefined;

function makeTask(overrides: Partial<AgentTaskView> = {}): AgentTaskView {
  return {
    id: 'build-7', agent_id: 'builder-1', agent_type: 'builder', department: 'engineering',
    type: 'build', title: 'Rebuild the sensor array', status: 'working',
    steps: [
      { label: 'Compile the firmware', status: 'done', started_at: NOW_S - 60, duration_ms: 1200 },
      { label: 'Flash the array', status: 'in_progress', started_at: NOW_S - 30, duration_ms: 0 },
    ],
    requires_action: true, action_type: 'approve_build',
    started_at: NOW_S - 90, completed_at: 0, error: '', priority: 5, ad_number: 0,
    metadata: {}, step_current: 1, step_total: 2,
    ...overrides,
  };
}

function makeNotification(overrides: Partial<NotificationView> = {}): NotificationView {
  return {
    id: NOTIFICATION_ID, agent_id: 'engineering_officer_0', agent_type: 'engineering_officer',
    department: 'engineering', notification_type: 'action_required', title: 'Crew session failed',
    detail: 'The session stopped after three passes.', action_url: `approval-pre-clear:${OFFER}`,
    created_at: NOW_S, acknowledged: false,
    suggested_action: { label: 'Retry session', intent: 'retry_start_work', params: {} },
    ...overrides,
  };
}

function resetAudio(): void {
  for (const mock of [soundEngine.setVolume, setPreferredVoiceName, speakResponse, getAvailableVoices, getCurrentVoiceName]) {
    vi.mocked(mock).mockReset();
  }
  vi.mocked(getAvailableVoices).mockReturnValue([]);
  vi.mocked(getCurrentVoiceName).mockReturnValue('Default');
}

function resetBridge(): void {
  useStore.getState().cancelPendingApprovals();
  const initial = useStore.getInitialState();
  useStore.setState({
    approvalResources: initial.approvalResources, approvalPoll: initial.approvalPoll,
    approvalControllers: { capability: null, skill: null },
    approvalIssuedSeq: { capability: 0, skill: 0 }, approvalAppliedSeq: { capability: 0, skill: 0 },
    approvalRequestSeq: 0, capabilityDecisionRevision: 0, capabilityApprovalEpoch: 0, liveRepairEpoch: 0,
    decidedApprovals: new Set<string>(), pendingApprovals: [], approvalsCenterOpen: false,
    agentTasks: [], notifications: [], notificationNavigation: null,
    missionControlTasks: [], wardRoomDmChannels: [], wardRoomUnread: {},
    communicationsSettings: initial.communicationsSettings,
    communicationsReadNote: initial.communicationsReadNote,
    communicationsRankChanges: initial.communicationsRankChanges,
    soundEnabled: false, voiceEnabled: false, wakeWordEnabled: false, showLegend: false,
  });
}

/** The Bridge's reads, answered. `taken` may answer a request itself (a promise holds it). */
function transport(taken: Reply = () => undefined) {
  const mock = vi.fn<typeof fetch>().mockImplementation(async (input, init) => {
    const url = new URL(String(input), 'http://test');
    const reply = taken(url, init);
    if (reply) return reply;
    if (url.pathname === '/api/faults') return json(FAULTS);
    if (url.pathname.startsWith('/api/capability-requests')) return json({ view: 'actionable', requests: [] });
    if (url.pathname.startsWith('/api/skill-requests')) return json({ requests: [] });
    if (url.pathname === '/api/wardroom/activity') return json({ threads: [THREAD] });
    if (url.pathname === '/api/system/communications/settings') return json(SETTINGS);
    if (url.pathname === '/api/system/services') return json(SERVICES);
    return json([]);
  });
  vi.stubGlobal('fetch', mock);
  return mock;
}

/** Requests `matches` takes stay in flight; `answer` replies to the oldest of them. */
function holding(matches: (url: URL) => boolean) {
  const waiting: Array<(response: Response) => void> = [];
  const taken: Reply = url => (matches(url)
    ? new Promise<Response>(resolve => { waiting.push(resolve); })
    : undefined);
  return { taken, answer: (response: Response) => waiting.shift()!(response) };
}

const requestsTo = (mock: ReturnType<typeof transport>, pathname: string) =>
  mock.mock.calls.filter(([input]) => new URL(String(input), 'http://test').pathname === pathname);

const mount = () => render(<BridgePanel open onClose={() => {}} />);

/** Opens a section through its disclosure unless it already is open (the unread Notifications section starts open). */
async function ensureOpen(user: User, name: RegExp): Promise<void> {
  const disclosure = await screen.findByRole('button', { name });
  if (disclosure.getAttribute('aria-expanded') === 'false') await user.click(disclosure);
  expect(disclosure).toHaveAttribute('aria-expanded', 'true');
}

const optionLabels = (select: HTMLElement) => within(select).getAllByRole('option').map(option => option.textContent);

/** A pending control is busy and not activatable, yet never natively disabled, so it keeps focus. */
function expectPending(control: HTMLElement): void {
  expect(control).toHaveAttribute('aria-busy', 'true');
  expect(control).toHaveAttribute('aria-disabled', 'true');
  expect(control).not.toHaveAttribute('disabled');
  expect(control).toHaveFocus();
}

beforeEach(() => {
  localStorage.clear();
  resetAudio();
  resetBridge();
});
afterEach(() => {
  cleanup();
  resetBridge();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('AD-1202 1b the Environment station, the task cards and the notification controls', () => {
  // AD-1435: the group's fifth switch, "Show speech mic status", is not in the store; its own file covers it.
  it('four store switches in a group named Environment, named by their row labels; aria-checked mirrors the store; Space flips it; off-state titles unchanged', async () => {
    const user = userEvent.setup();
    render(<BridgeEnvironment />);

    const group = screen.getByRole('group', { name: 'Environment' });
    expect(within(group).getAllByRole('switch')).toHaveLength(5);
    const toggles = SWITCHES.map(row => within(group).getByRole('switch', { name: row.name }));
    SWITCHES.forEach((row, i) => {
      expect(toggles[i], row.name).toHaveAttribute('aria-checked', 'false');
      expect(toggles[i], row.name).toHaveAttribute('title', row.off);
      expect(toggles[i], row.name).not.toHaveAttribute('aria-pressed');
      expect(toggles[i], row.name).not.toHaveAttribute('aria-label');
    });

    act(() => { useStore.setState({ soundEnabled: true, voiceEnabled: true, wakeWordEnabled: true, showLegend: true }); });
    SWITCHES.forEach((row, i) => {
      expect(toggles[i], row.name).toHaveAttribute('aria-checked', 'true');
      expect(toggles[i], row.name).toHaveAttribute('title', row.on);
    });
    act(() => { useStore.setState({ soundEnabled: false, voiceEnabled: false, wakeWordEnabled: false, showLegend: false }); });
    SWITCHES.forEach((row, i) => {
      expect(toggles[i], row.name).toHaveAttribute('aria-checked', 'false');
      expect(toggles[i], row.name).toHaveAttribute('title', row.off);
    });

    const flags = () => {
      const { soundEnabled, voiceEnabled, wakeWordEnabled, showLegend } = useStore.getState();
      return [soundEnabled, voiceEnabled, wakeWordEnabled, showLegend];
    };
    for (const [i, row] of SWITCHES.entries()) {
      toggles[i].focus();
      await user.keyboard(' ');
      expect(flags()[i], row.name).toBe(true);
      expect(flags().filter(Boolean), row.name).toHaveLength(1);
      expect(toggles[i], row.name).toHaveAttribute('aria-checked', 'true');
      await user.keyboard(' ');
      expect(flags()[i], row.name).toBe(false);
      expect(toggles[i], row.name).toHaveAttribute('aria-checked', 'false');
    }
  });

  it('the volume is a visible range named Ambient volume with aria-valuetext; a change calls soundEngine.setVolume; no contextmenu handler remains', () => {
    render(<BridgeEnvironment />);

    const range = screen.getByRole('slider', { name: 'Ambient volume' });
    const label = screen.getByText('Ambient volume');
    expect(label.tagName).toBe('LABEL');
    expect(label).toHaveAttribute('for', range.id);
    expect(label).toBeVisible();
    expect(range).toBeVisible();
    expect(range).toHaveAttribute('type', 'range');
    expect(range).toHaveAttribute('aria-valuetext', '50%');
    expect(screen.getByText('50%')).toBeInTheDocument();

    fireEvent.change(range, { target: { value: '0.25' } });
    expect(soundEngine.setVolume).toHaveBeenCalledTimes(1);
    expect(soundEngine.setVolume).toHaveBeenCalledWith(0.25);
    expect(range).toHaveAttribute('aria-valuetext', '25%');
    expect(screen.getByText('25%')).toBeInTheDocument();

    for (const name of ['Ambient sound', 'Voice output']) {
      expect(fireEvent.contextMenu(screen.getByRole('switch', { name })), name).toBe(true);
    }
    expect(screen.queryByText('Choose voice')).toBeNull();
  });

  it('the voice picker is a select named Voice with its description; choosing a voice stores it and speaks only when voice output is on; no voices gives a disabled select', async () => {
    const user = userEvent.setup();
    vi.mocked(getAvailableVoices).mockReturnValue([voice(NATURAL), voice(ONLINE), voice(LOCAL)]);
    vi.mocked(getCurrentVoiceName).mockReturnValue(LOCAL);
    render(<BridgeEnvironment />);

    const select = screen.getByRole('combobox', { name: 'Voice' });
    const label = screen.getByText('Voice', { selector: 'label' });
    expect(label).toHaveAttribute('for', select.id);
    expect(label).toBeVisible();
    expect(select).toHaveAccessibleDescription('Used for browser speech.');
    expect(select).toBeEnabled();
    expect(select).toHaveValue(LOCAL);
    expect(optionLabels(select)).toEqual([
      'Microsoft Aria Online (Natural) (natural)', 'Microsoft Guy Online (online)', 'Google US English',
    ]);

    await user.selectOptions(select, ONLINE);
    expect(setPreferredVoiceName).toHaveBeenLastCalledWith(ONLINE);
    expect(select).toHaveValue(ONLINE);
    expect(speakResponse).not.toHaveBeenCalled();

    await user.click(screen.getByRole('switch', { name: 'Voice output' }));
    await user.selectOptions(select, NATURAL);
    expect(setPreferredVoiceName).toHaveBeenLastCalledWith(NATURAL);
    expect(select).toHaveValue(NATURAL);
    expect(speakResponse).toHaveBeenCalledTimes(1);
    expect(speakResponse).toHaveBeenCalledWith('Voice selected');

    // A saved voice the list does not offer is still shown as the current choice.
    cleanup();
    vi.mocked(getCurrentVoiceName).mockReturnValue(SPANISH);
    render(<BridgeEnvironment />);
    const saved = screen.getByRole('combobox', { name: 'Voice' });
    expect(saved).toHaveValue(SPANISH);
    expect(optionLabels(saved)).toEqual([
      SPANISH, 'Microsoft Aria Online (Natural) (natural)', 'Microsoft Guy Online (online)', 'Google US English',
    ]);

    cleanup();
    vi.mocked(getAvailableVoices).mockReturnValue([]);
    vi.mocked(getCurrentVoiceName).mockReturnValue('Default');
    render(<BridgeEnvironment />);
    const none = screen.getByRole('combobox', { name: 'Voice' });
    expect(none).toBeDisabled();
    expect(none).toHaveValue('');
    expect(optionLabels(none)).toEqual(['No browser voices']);
    expect(none).toHaveAccessibleDescription('Used for browser speech.');
  });

  it('the voice list follows voiceschanged and the listener leaves on unmount', () => {
    const synth = new EventTarget();
    const added = vi.spyOn(synth, 'addEventListener');
    const removed = vi.spyOn(synth, 'removeEventListener');
    vi.stubGlobal('speechSynthesis', synth);
    const { unmount } = render(<BridgeEnvironment />);

    const select = screen.getByRole('combobox', { name: 'Voice' });
    expect(select).toBeDisabled();
    expect(added.mock.calls.map(([type]) => type)).toEqual(['voiceschanged']);

    vi.mocked(getAvailableVoices).mockReturnValue([voice(NATURAL), voice(LOCAL)]);
    vi.mocked(getCurrentVoiceName).mockReturnValue(NATURAL);
    act(() => { synth.dispatchEvent(new Event('voiceschanged')); });
    expect(select).toBeEnabled();
    expect(select).toHaveValue(NATURAL);
    expect(optionLabels(select)).toEqual(['Microsoft Aria Online (Natural) (natural)', 'Google US English']);

    vi.mocked(getCurrentVoiceName).mockReturnValue(LOCAL);
    act(() => { synth.dispatchEvent(new Event('voiceschanged')); });
    expect(select).toHaveValue(LOCAL);

    unmount();
    expect(removed).toHaveBeenCalledTimes(1);
    expect(removed).toHaveBeenCalledWith('voiceschanged', added.mock.calls[0][1]);
    const reads = vi.mocked(getAvailableVoices).mock.calls.length;
    synth.dispatchEvent(new Event('voiceschanged'));
    expect(getAvailableVoices).toHaveBeenCalledTimes(reads);
  });

  it("task card: the header is a disclosure (Enter expands; aria-controls names the rendered body); Approve and Reject post today's request and leave the card expanded", async () => {
    const user = userEvent.setup();
    useStore.setState({ agentTasks: [makeTask()] });
    const mock = transport(url => (url.pathname.startsWith('/api/build/queue/')
      ? json({ status: 'error', message: 'Build dispatcher not running' }) : undefined));
    mount();

    const header = await screen.findByRole('button', { name: /Rebuild the sensor array/ });
    expect(header).toHaveAttribute('aria-expanded', 'false');
    expect(header).not.toHaveAttribute('aria-controls');
    expect(screen.queryByText('Compile the firmware')).toBeNull();

    // The card is no longer one big button: its collapsed progress line does nothing.
    await user.click(screen.getByText(/^step 1\/2/));
    expect(header).toHaveAttribute('aria-expanded', 'false');

    header.focus();
    await user.keyboard('{Enter}');
    expect(header).toHaveAttribute('aria-expanded', 'true');
    const body = document.getElementById(header.getAttribute('aria-controls')!);
    expect(body).not.toBeNull();
    expect(body).toContainElement(screen.getByText('Compile the firmware'));
    const approve = screen.getByRole('button', { name: 'Approve' });
    const reject = screen.getByRole('button', { name: 'Reject' });
    expect(body).toContainElement(approve);
    expect(body).toContainElement(reject);
    expect(header).not.toContainElement(approve);

    for (const [control, action] of [[approve, 'approve'], [reject, 'reject']] as const) {
      await user.click(control);
      const [url, init] = requestsTo(mock, `/api/build/queue/${action}`)[0];
      expect(String(url), action).toBe(`/api/build/queue/${action}`);
      expect(init, action).toEqual(expect.objectContaining({ method: 'POST', body: JSON.stringify({ build_id: 'build-7' }) }));
      expect(header, action).toHaveAttribute('aria-expanded', 'true');
      expect(document.getElementById(header.getAttribute('aria-controls')!), action).toBe(body);
      // BF-1122: both controls are pending while either write runs, so the next press waits for this one's answer.
      await waitFor(() => expect(control, action).not.toHaveAttribute('aria-busy'));
    }
    expect(requestsTo(mock, '/api/build/queue/approve')).toHaveLength(1);
    expect(requestsTo(mock, '/api/build/queue/reject')).toHaveLength(1);
  });

  it('styles the 1b migration sets on purpose', async () => {
    const user = userEvent.setup();
    useStore.setState({ agentTasks: [makeTask()], notifications: [makeNotification()] });
    transport(url => {
      if (url.pathname === CONTEXT) return json({}, 503);
      if (url.pathname === PRE_CLEAR) return json({ pre_clearance: { id: RECORD, expires_at: EXPIRES } }, 201);
      return undefined;
    });
    mount();

    const header = await screen.findByRole('button', { name: /Rebuild the sensor array/ });
    await user.click(header);
    await user.click(await screen.findByRole('button', { name: NOTIFICATION_NAME }));
    const retry = await screen.findByRole('button', { name: 'Retry opening context' });
    await user.click(screen.getByTestId('notification-pre-clear'));
    const undo = await screen.findByTestId('notification-pre-clear-undo');
    const markRead = screen.getByRole('button', { name: 'Mark read' });

    // Approve and Reject fill the row (flex: 1) and the shared reset aligns text to the start edge, so each centres itself.
    for (const name of ['Approve', 'Reject']) {
      expect(screen.getByRole('button', { name }), name).toHaveStyle({ textAlign: 'center', fontSize: '10px' });
    }
    // Mark read, Retry and Undo had no size and no padding: they take their siblings' (Pre-clear, Accept).
    for (const [name, control] of [['Mark read', markRead], ['Retry opening context', retry], ['Undo pre-clearance', undo]] as const) {
      expect(control, name).toHaveStyle({ fontSize: '10px', padding: '3px 8px' });
    }
    expect(header, 'task header').toHaveStyle({ width: '100%' });
    // Unchanged from before the migration, read from the pre-change source.
    expect(screen.getByRole('button', { name: 'SHUTDOWN' }), 'shutdown')
      .toHaveStyle({ fontSize: '9px', padding: '4px 10px', letterSpacing: '1px' });
  });

  it('Open room context keeps focus while pending: aria-busy and aria-disabled, no disabled; a second activation sends no second read', async () => {
    const user = userEvent.setup();
    useStore.setState({ notifications: [makeNotification()] });
    const context = holding(url => url.pathname === CONTEXT);
    const mock = transport(context.taken);
    mount();

    const open = await screen.findByRole('button', { name: NOTIFICATION_NAME });
    expect(open).not.toHaveAttribute('aria-busy');
    expect(open).not.toHaveAttribute('aria-disabled');

    await user.click(open);
    await waitFor(() => expect(requestsTo(mock, CONTEXT)).toHaveLength(1));
    expectPending(open);
    const card = open.parentElement!;
    expect(within(card).getByRole('status')).toHaveTextContent('Opening room context...');

    await user.click(open);
    await user.keyboard('{Enter}');
    await user.keyboard(' ');
    expect(requestsTo(mock, CONTEXT)).toHaveLength(1);

    await act(async () => { context.answer(json({}, 503)); });
    await waitFor(() => expect(open).not.toHaveAttribute('aria-busy'));
    expect(open).not.toHaveAttribute('aria-disabled');
    expect(open).toHaveFocus();
    expect(within(card).getByRole('status')).toHaveTextContent('Context unavailable. Retry to check again.');
  });

  it('Pre-clear and Undo are pending while busy and enabled after', async () => {
    const user = userEvent.setup();
    useStore.setState({ notifications: [makeNotification()] });
    const writes = holding(url => url.pathname.startsWith(PRE_CLEAR));
    const mock = transport(writes.taken);
    mount();

    const preClear = await screen.findByTestId('notification-pre-clear');
    expect(preClear).toBeEnabled();
    expect(preClear).not.toHaveAttribute('aria-busy');

    await user.click(preClear);
    await waitFor(() => expect(requestsTo(mock, PRE_CLEAR)).toHaveLength(1));
    expectPending(preClear);
    await user.click(preClear);
    await user.keyboard('{Enter}');
    await user.keyboard(' ');
    expect(requestsTo(mock, PRE_CLEAR)).toHaveLength(1);

    await act(async () => { writes.answer(json({}, 503)); });
    await waitFor(() => expect(preClear).not.toHaveAttribute('aria-busy'));
    expect(preClear).toBeEnabled();
    expect(preClear).not.toHaveAttribute('aria-disabled');
    expect(preClear).toHaveFocus();

    await user.click(preClear);
    await waitFor(() => expect(requestsTo(mock, PRE_CLEAR)).toHaveLength(2));
    await act(async () => { writes.answer(json({ pre_clearance: { id: RECORD, expires_at: EXPIRES } }, 201)); });
    const undo = await screen.findByTestId('notification-pre-clear-undo');
    expect(undo).toBeEnabled();
    expect(undo).not.toHaveAttribute('aria-busy');

    const undoPath = `${PRE_CLEAR}/${RECORD}`;
    await user.click(undo);
    await waitFor(() => expect(requestsTo(mock, undoPath)).toHaveLength(1));
    expectPending(undo);
    await user.click(undo);
    expect(requestsTo(mock, undoPath)).toHaveLength(1);

    await act(async () => { writes.answer(json({}, 500)); });
    await waitFor(() => expect(undo).not.toHaveAttribute('aria-busy'));
    expect(undo).toBeEnabled();
    expect(undo).not.toHaveAttribute('aria-disabled');
    expect(undo).toHaveFocus();
  });

  it('every control in the fully expanded Bridge is a shared primitive or a named native field', async () => {
    const user = userEvent.setup();
    useStore.setState({
      agentTasks: [
        makeTask(),
        makeTask({ id: 'build-8', title: 'Scan the nebula', requires_action: false }),
        makeTask({ id: 'build-9', title: 'Recalibrate the deflector', status: 'done', requires_action: false, completed_at: NOW_S - 30 }),
      ],
      notifications: [
        makeNotification(),
        makeNotification({
          id: 'c'.repeat(64), notification_type: 'info', title: 'Shift change logged', action_url: '', suggested_action: null,
        }),
      ],
    });
    transport();
    mount();

    for (const name of [
      /^Communications \(/, /^Personnel \(/, /^Science \(/, /^Operations \(/, /^Engineering \(/, /^Command \(/,
      /^Attention \(/, /^Active \(/, /^Notifications \(/, /^Recent \(/,
    ]) {
      await ensureOpen(user, name);
    }
    await user.click(screen.getByRole('button', { name: /Rebuild the sensor array/ }));
    await screen.findByRole('button', { name: 'Approve' });
    await screen.findByRole('button', { name: `Lock thread ${THREAD.title}` });

    const panel = screen.getByTestId('bridge-panel');
    const buttons = [...panel.querySelectorAll('button')];
    const fields = [...panel.querySelectorAll<HTMLElement>('input, select, textarea')];

    // The scan reached the controls it claims to cover.
    const named: Array<[string, string | RegExp]> = [
      ['switch', 'Ambient sound'], ['switch', 'Voice output'], ['switch', 'Wake-word'], ['switch', 'Visual legend'],
      ['button', /Rebuild the sensor array/], ['button', /Recalibrate the deflector/],
      ['button', 'Approve'], ['button', 'Reject'], ['button', 'Mark read'], ['button', 'SHUTDOWN'],
      ['button', NOTIFICATION_NAME], ['button', 'Open room context: Shift change logged'],
    ];
    for (const [role, name] of named) {
      for (const control of screen.getAllByRole(role, { name })) expect(buttons, String(name)).toContain(control);
    }
    for (const testId of ['notification-pre-clear', 'notification-accept']) {
      expect(buttons, testId).toContain(screen.getByTestId(testId));
    }
    const fieldNames: Array<[string, string]> = [
      ['slider', 'Ambient volume'], ['combobox', 'Voice'], ['textbox', 'Reason (optional)'],
      ['combobox', 'Minimum rank to DM:'], ['combobox', 'Minimum rank to play:'], ['textbox', 'Message History Search'],
    ];
    for (const [role, name] of fieldNames) {
      for (const control of screen.getAllByRole(role, { name })) expect(fields, name).toContain(control);
    }

    for (const button of buttons) {
      const name = button.getAttribute('aria-label') ?? button.textContent ?? '';
      expect(button, name).toHaveAttribute('type', 'button');
      expect(button, name).toHaveAttribute('data-hxi-focus');
      expect(button.style.minWidth, name).toBe('24px');
      expect(button.style.minHeight, name).toBe('24px');
    }
    for (const field of fields) {
      const name = field.getAttribute('placeholder') ?? field.tagName;
      // Named by a rendered label, never by its placeholder.
      expect(document.getElementById(field.getAttribute('aria-labelledby') ?? ''), name).toHaveTextContent(/\S/);
      expect(field, name).toHaveAccessibleName();
      expect(field, name).toHaveAttribute('data-hxi-focus');
      expect(field.style.minHeight, name).toBe('24px');
    }
  }, 20_000);
});
