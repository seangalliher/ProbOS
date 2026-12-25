/**
 * AD-1378 (#1935) S2-H: the Lessons tab, through the real AgentProfilePanel (the tab's visibility rule and its
 * one load effect live there), the real stores and the route helper, which fails the test on a request it has
 * no route for. Every hearing state comes from the hearing store (a GET, an event); the tab never unmutes.
 */
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  clone,
  fixtures,
  frame,
  GENERATION,
  installRoutes,
  SNAPSHOT_ROUTES,
  uninstallRoutes,
  type InstalledRoutes,
  type RouteHandler,
  type RouteSpec,
} from '../../../__tests__/helpers/ad1378Routes';
import { lessonFixtures as lf } from '../../../__tests__/helpers/ad1378LessonFixtures';
import { resetHearingStoreForTests, useHearingStore } from '../../../store/useHearingStore';
import { resetLessonsStoreForTests, useLessonsStore } from '../../../store/useLessonsStore';
import { useStore } from '../../../store/useStore';
import { AgentProfilePanel } from '../AgentProfilePanel';
import { ProfileLessonsTab } from '../ProfileLessonsTab';
import { localDate } from '../lessons/lessonFormat';
import { isLessonSnapshot } from '../lessons/lessonsApi';

vi.mock('../ProfileChatTab', () => ({ ProfileChatTab: () => <div data-testid="profile-chat-tab" /> }));
vi.mock('../../artifacts/ArtifactDrawer', () => ({ ArtifactDrawer: () => null }));
vi.mock('../CrewAvatarPopout', () => ({ CrewAvatarPopout: () => null }));
vi.mock('../ProfileWorkTab', () => ({ ProfileWorkTab: () => null }));
vi.mock('../ProfileInfoTab', () => ({ ProfileInfoTab: () => <div data-testid="profile-info-tab" /> }));
vi.mock('../ProfileServiceTab', () => ({ ProfileServiceTab: () => null }));
vi.mock('../ProfileHealthTab', () => ({ ProfileHealthTab: () => null }));
vi.mock('../ProfileMemoryTab', () => ({ ProfileMemoryTab: () => null }));
vi.mock('../SelfImageTab', () => ({ SelfImageTab: () => null }));

const ID = 'counselor-0';
const OTHER = 'science-1';
const THREAD = 'thread-ezri-1';
const STATUS = 'GET /api/lessons/status';
const LIST = 'GET /api/lessons';
const RECORDINGS = 'GET /api/lessons/recordings';
const PROGRESS = 'GET /api/lessons/progress';
const START = `POST /api/lessons/${ID}/start`;
const HEARING = 'GET /api/hearing/state';
const PHRASE = 'Ode to Joy, bars 1-4';
const MUTED_TEXT = 'Hearing is muted for Ezri. Unmute it to start a lesson.';
const PAUSED_TEXT = 'Paused: hearing is muted. Nothing is listened to or recorded until you unmute.';

let routes: InstalledRoutes | undefined;
let sequence = 0;

function crew(id: string, callsign: string) {
  return {
    id, agentType: 'counselor', callsign, displayName: callsign, pool: 'medical', state: 'idle', tier: 'domain',
    capabilities: [], confidence: 0.7, trust: 0.7, isCrew: true, position: [0, 0, 0],
  } as any;
}

// A state_snapshot replaces the agent map, so the snapshot carries the crew the panel shows.
let snapshotCrew: Array<[string, string]> = [[ID, 'Ezri']];

function installSnapshot(sequence = 0): void {
  const agents = snapshotCrew.map(([id, callsign]) => ({
    id, agent_type: 'counselor', callsign, display_name: callsign, pool: 'medical', state: 'idle',
    confidence: 0.7, trust: 0.7, tier: 'domain', isCrew: true,
  }));
  useStore.getState().handleEvent(frame('state_snapshot', {
    agents, connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0,
  }, sequence));
}

function resetStores(): void {
  snapshotCrew = [[ID, 'Ezri']];
  resetLessonsStoreForTests();
  resetHearingStoreForTests();
  localStorage.clear();
  useStore.setState({
    connected: true,
    liveGeneration: GENERATION,
    liveSequence: 0,
    liveRepairEpoch: 0,
    activeProfileAgent: ID,
    activeProfileThreadId: null,
    profilePanelPos: { x: 100, y: 100 },
    agents: new Map([[ID, crew(ID, 'Ezri')]]),
    threadIdByAgent: new Map([[ID, THREAD]]),
    chatThreads: new Map(),
  });
}

function statusWith(lesson: Record<string, unknown> | null, hearing: 'on' | 'muted' = 'on') {
  const status = clone(lf.lessonsStatusOpen) as any;
  status.lesson = lesson === null ? null : { ...status.lesson, ...lesson };
  status.agents[0].hearing = hearing;
  return status;
}

function hearingWith(muted: boolean) {
  const state = clone(fixtures.hearingState) as any;
  Object.assign(state.agents[0], { muted, hearing: muted ? 'muted' : 'on', mute_changed_at: muted ? '2026-12-01T18:00:05Z' : null });
  return state;
}

function progressRoute(call: { url: string }): RouteSpec {
  const params = new URL(call.url, 'http://localhost').searchParams;
  if (params.get('timeline') === 'all') return { body: lf.lessonsProgressAll };
  return { body: { ...clone(lf.lessonsProgressCurrent), phrase_key: params.get('phrase_key') } };
}

function baseRoutes(overrides: Record<string, RouteHandler> = {}): Record<string, RouteHandler> {
  return {
    'GET /api/config/avatars-enabled': { body: { enabled: false } },
    [`GET /api/agent/${ID}/profile`]: { status: 404, body: { detail: 'not found' } },
    [STATUS]: { body: lf.lessonsStatus },
    [LIST]: { body: lf.lessonsList },
    [RECORDINGS]: { body: lf.lessonsRecordings },
    [PROGRESS]: progressRoute,
    [HEARING]: { body: fixtures.hearingState },
    ...SNAPSHOT_ROUTES,
    ...overrides,
  };
}

interface Options {
  routes?: Record<string, RouteHandler>;
  /** Not loaded when null: the hearing store has nobody. */
  hearing?: unknown | null;
}

async function openTab(options: Options = {}) {
  const table = baseRoutes({ ...options.routes });
  if (options.hearing !== undefined && options.hearing !== null) table[HEARING] = { body: options.hearing };
  routes = installRoutes(table);
  installSnapshot();
  sequence = 0;
  if (options.hearing !== null) await useHearingStore.getState().load();
  const user = userEvent.setup();
  render(<AgentProfilePanel />);
  await user.click(await screen.findByRole('button', { name: 'Lessons' }));
  await screen.findByTestId('lessons-tab');
  return user;
}

/** The vessel's events reach the stores through `useStore.handleEvent`, as the live stream delivers them. */
function deliver(type: string, data: Record<string, unknown>): void {
  sequence += 1;
  act(() => { useStore.getState().handleEvent(frame(type, clone(data), sequence)); });
}

const startButton = () => screen.getByRole('button', { name: 'Start lesson' });
const phrase = () => screen.getByLabelText('Phrase') as HTMLInputElement;
const postsTo = (key: string) => routes!.callsTo(key);
const UNMUTE = `POST /api/hearing/${ID}/unmute`;
const UNMUTE_NAME = 'Unmute hearing for Ezri';
// A vessel whose hearing state cannot be read: the hearing store never has her.
const NO_HEARING: Record<string, RouteHandler> = { [HEARING]: { status: 404, body: { detail: 'Not Found' } } };

function heldRoute(): { route: () => Promise<RouteSpec>; answer: (spec: RouteSpec) => void } {
  let answer!: (spec: RouteSpec) => void;
  const held = new Promise<RouteSpec>((resolve) => { answer = resolve; });
  return { route: () => held, answer };
}

/** The tab alone, over a lessons store the test fills: `listed` says whether the status lists her. */
async function renderBare(lesson: Record<string, unknown> | null, listed: boolean) {
  routes = installRoutes(baseRoutes());
  installSnapshot();
  useLessonsStore.setState({
    status: 'ready', enabled: true, agents: listed ? clone(lf.lessonsStatus.agents) as any : [], timelineId: 'tl-current-0001', lesson: lesson as any,
  });
  const user = userEvent.setup();
  render(<ProfileLessonsTab agentId={ID} threadId={THREAD} callsign="Ezri" />);
  await screen.findByTestId('recording-rec-0003-a');
  return user;
}

const closedPaused = () => ({ ...clone(lf.lessonsStatusOpen.lesson), status: 'closed', state: 'closed', paused: 'hearing_muted' });

async function typeAndStart(user: ReturnType<typeof userEvent.setup>, label: string) {
  await user.clear(phrase());
  if (label !== '') await user.type(phrase(), label);
  await user.click(startButton());
}

beforeEach(() => {
  resetStores();
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  uninstallRoutes(routes);
  routes = undefined;
  resetStores();
});

describe('whether the tab is there', () => {
  it('tab_visible_only_when_status_lists_agent', async () => {
    const other = clone(lf.lessonsStatus) as any;
    other.agents[0] = { ...other.agents[0], agent_id: OTHER, callsign: 'Kira', slot_id: OTHER };
    routes = installRoutes(baseRoutes({ [STATUS]: { body: other } }));
    installSnapshot();
    render(<AgentProfilePanel />);
    await screen.findByRole('button', { name: 'Chat' });
    await waitFor(() => expect(useLessonsStore.getState().status).toBe('ready'));
    expect(screen.queryByRole('button', { name: 'Lessons' })).toBeNull();
    // The vessel lists her now (a reconnect reads it again): the tab appears.
    routes.route(STATUS, { body: lf.lessonsStatus });
    act(() => { installSnapshot(5); });
    expect(await screen.findByRole('button', { name: 'Lessons' })).toBeInTheDocument();
  });

  it('tab_hidden_on_group_surface', async () => {
    useStore.setState({
      agents: new Map([[ID, crew(ID, 'Ezri')], [OTHER, crew(OTHER, 'Kira')]]),
      chatThreads: new Map([['g1', { id: 'g1', title: '', participants: ['captain', ID, OTHER], metadata: {}, created_at: 0, last_active_at: 0 } as any]]),
      activeProfileThreadId: 'g1',
    });
    snapshotCrew = [[ID, 'Ezri'], [OTHER, 'Kira']];
    routes = installRoutes(baseRoutes());
    installSnapshot();
    render(<AgentProfilePanel />);
    await screen.findByTestId('profile-chat-tab');
    await waitFor(() => expect(useLessonsStore.getState().agents.map((agent) => agent.agent_id)).toEqual([ID]));
    // She is listed, but a room is not her profile: Chat only.
    expect(screen.queryByRole('button', { name: 'Lessons' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Work' })).toBeNull();
  });

  it('tab_hidden_when_disabled', async () => {
    routes = installRoutes(baseRoutes({ [STATUS]: { body: { ...clone(lf.lessonsStatus), enabled: false } } }));
    installSnapshot();
    render(<AgentProfilePanel />);
    await screen.findByRole('button', { name: 'Chat' });
    await waitFor(() => expect(useLessonsStore.getState().status).toBe('ready'));
    expect(useLessonsStore.getState().agents).toHaveLength(1);
    expect(screen.queryByRole('button', { name: 'Lessons' })).toBeNull();
  });

  it('the_tab_is_hidden_when_the_vessel_has_no_lessons', async () => {
    routes = installRoutes(baseRoutes({ [STATUS]: { status: 404, body: { detail: 'Not Found' } } }));
    installSnapshot();
    render(<AgentProfilePanel />);
    await screen.findByRole('button', { name: 'Chat' });
    await waitFor(() => expect(useLessonsStore.getState().status).toBe('unavailable'));
    expect(screen.queryByRole('button', { name: 'Lessons' })).toBeNull();
  });

  it('tab_hidden_for_an_agent_the_profile_says_is_not_crew', async () => {
    const profile = {
      id: ID, agentType: 'counselor', callsign: 'Ezri', isCrew: false, department: 'medical', displayName: 'Ezri',
      rank: 'ensign', agencyLevel: 'reactive', state: 'active', tier: 'domain', pool: 'medical', trust: 0.7, confidence: 0.7,
      trustHistory: [], personality: {}, specialization: [], hebbianConnections: [], memoryCount: 0, uptime: 0, proactiveCooldown: null,
    };
    routes = installRoutes(baseRoutes({ [`GET /api/agent/${ID}/profile`]: { body: profile } }));
    installSnapshot();
    render(<AgentProfilePanel />);
    await screen.findByTestId('profile-info-tab');
    expect(screen.queryByRole('button', { name: 'Lessons' })).toBeNull();
  });

  it('the_status_is_read_on_open_and_again_on_a_repair', async () => {
    await openTab();
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
    act(() => { installSnapshot(5); });
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
  });
});

describe('Start', () => {
  it('start_disabled_while_muted_with_text_and_button', async () => {
    await openTab({ hearing: hearingWith(true), routes: { [STATUS]: { body: statusWith(null, 'muted') } } });
    expect(startButton()).toBeDisabled();
    expect(screen.getByText(MUTED_TEXT)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Unmute hearing for Ezri' })).toBeInTheDocument();
    expect(startButton()).toHaveAccessibleDescription(MUTED_TEXT);
    // The tab never unmutes on its own.
    expect(routes!.calls.filter((call) => call.path.startsWith('/api/hearing/') && call.method === 'POST')).toEqual([]);
    fireEvent.click(startButton());
    expect(postsTo(START)).toHaveLength(0);
  });

  it('start_enabled_on_unmute_event', async () => {
    await openTab({ hearing: hearingWith(true), routes: { [STATUS]: { body: statusWith(null, 'muted') } } });
    expect(startButton()).toBeDisabled();
    // The status's own entry still says muted: the hearing store follows the event, and wins.
    deliver('hearing_mute_changed', { ...fixtures.eventHearingMuteChanged, muted: false });
    await waitFor(() => expect(startButton()).toBeEnabled());
    expect(screen.queryByText(MUTED_TEXT)).toBeNull();
    expect(screen.queryByRole('button', { name: /Unmute hearing/ })).toBeNull();
    expect(startButton()).not.toHaveAttribute('aria-describedby');
  });

  it('muting_disables_start_again_from_the_event_alone', async () => {
    await openTab({ hearing: hearingWith(false) });
    expect(startButton()).toBeEnabled();
    deliver('hearing_mute_changed', fixtures.eventHearingMuteChanged);
    await waitFor(() => expect(startButton()).toBeDisabled());
    expect(screen.getByText(MUTED_TEXT)).toBeInTheDocument();
  });

  it('start_body_exact', async () => {
    const user = await openTab({ routes: { [START]: { body: lf.lessonsStart200 } } });
    await typeAndStart(user, `  ${PHRASE}  `);
    await waitFor(() => expect(postsTo(START)).toHaveLength(1));
    const call = postsTo(START)[0];
    expect(call.body).toEqual({ thread_id: THREAD, phrase_label: PHRASE, retention_check: true });
    expect(Object.keys(call.body as object).sort()).toEqual(['phrase_label', 'retention_check', 'thread_id']);
    expect(call.headers['content-type']).toBe('application/json');
    // The answer is the open lesson: the live panel replaces the form.
    expect(await screen.findByTestId('lesson-live')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Start lesson' })).toBeNull();
  });

  it('start_sends_the_retention_checkbox_as_it_is_set', async () => {
    const user = await openTab({ routes: { [START]: { body: lf.lessonsStart200 } } });
    const box = screen.getByLabelText('Check retention first') as HTMLInputElement;
    expect(box.checked).toBe(true);
    await user.click(box);
    await typeAndStart(user, 'Scale in D');
    await waitFor(() => expect(postsTo(START)).toHaveLength(1));
    expect(postsTo(START)[0].body).toEqual({ thread_id: THREAD, phrase_label: 'Scale in D', retention_check: false });
  });

  it('label_length_checked', async () => {
    const user = await openTab({ routes: { [START]: { body: lf.lessonsStart200 } } });
    await typeAndStart(user, '');
    expect(await screen.findByRole('alert')).toHaveTextContent(/^A phrase label is 1 to 60 characters\.$/);
    await typeAndStart(user, '   ');
    expect(screen.getByRole('alert')).toHaveTextContent(/^A phrase label is 1 to 60 characters\.$/);
    // Past the field's own limit (a paste cannot get there; a script can).
    fireEvent.change(phrase(), { target: { value: 'x'.repeat(61) } });
    await user.click(startButton());
    expect(screen.getByRole('alert')).toHaveTextContent(/^A phrase label is 1 to 60 characters\.$/);
    expect(postsTo(START)).toHaveLength(0);
    expect(phrase()).toHaveAttribute('maxLength', '60');
    // Sixty characters is fine.
    fireEvent.change(phrase(), { target: { value: 'y'.repeat(60) } });
    await user.click(startButton());
    await waitFor(() => expect(postsTo(START)).toHaveLength(1));
    expect((postsTo(START)[0].body as any).phrase_label).toBe('y'.repeat(60));
  });

  it('recent_labels_from_current_crew_only', async () => {
    await openTab();
    await waitFor(() => expect(document.querySelectorAll('#lesson-recent-labels option').length).toBeGreaterThan(0));
    const options = (): string[] => Array.from(document.querySelectorAll('#lesson-recent-labels option')).map((option) => option.getAttribute('value') ?? '');
    // Newest first, distinct, and only this crew's: the earlier crew's and the unattributed labels are not offered.
    expect(options()).toEqual([PHRASE, 'Scale in D']);
    expect(phrase()).toHaveAttribute('list', 'lesson-recent-labels');
  });

  it('recent_labels_are_at_most_eight', async () => {
    const list = clone(lf.lessonsList) as any;
    list.lessons = Array.from({ length: 10 }, (_, n) => ({
      ...list.lessons[0], lesson_id: `lesson-x${n}`, phrase_key: `key-${n}`, phrase_label: `Label ${n}`,
      started_at: `2026-12-${String(10 + n).padStart(2, '0')}T18:00:00Z`,
    }));
    await openTab({ routes: { [LIST]: { body: list } } });
    await waitFor(() => expect(document.querySelectorAll('#lesson-recent-labels option').length).toBeGreaterThan(0));
    const labels = Array.from(document.querySelectorAll('#lesson-recent-labels option')).map((option) => option.getAttribute('value'));
    expect(labels).toEqual(['Label 9', 'Label 8', 'Label 7', 'Label 6', 'Label 5', 'Label 4', 'Label 3', 'Label 2']);
  });

  it('no_thread_disables_start', async () => {
    useStore.setState({ threadIdByAgent: new Map() });
    await openTab();
    expect(startButton()).toBeDisabled();
    const text = 'Open a chat with Ezri first: the lesson runs in that conversation.';
    expect(screen.getByText(text)).toBeInTheDocument();
    expect(startButton()).toHaveAccessibleDescription(text);
    fireEvent.click(startButton());
    expect(postsTo(START)).toHaveLength(0);
  });

  it('a_lesson_open_with_another_crew_member_disables_start', async () => {
    const status = statusWith({ agent_id: OTHER });
    status.agents.push({ agent_id: OTHER, callsign: 'Kira', slot_id: OTHER, hearing: 'on' });
    await openTab({ routes: { [STATUS]: { body: status } } });
    expect(startButton()).toBeDisabled();
    expect(screen.getByText('A lesson is open with Kira.')).toBeInTheDocument();
    expect(startButton()).toHaveAccessibleDescription('A lesson is open with Kira.');
    expect(screen.queryByTestId('lesson-live')).toBeNull();
  });

  it('start_409_hearing_muted_verbatim', async () => {
    // The vessel says muted while the hearing store still says on (a race the server settles).
    const user = await openTab({ routes: { [START]: { status: 409, body: lf.lessonsStart409Muted } } });
    await typeAndStart(user, PHRASE);
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toBe(lf.lessonsStart409Muted.detail.message);
    expect(screen.getByRole('button', { name: 'Start lesson' })).toBeEnabled();
  });

  it('start_409_hearing_muted_without_a_message_shows_the_code', async () => {
    const user = await openTab({ routes: { [START]: { status: 409, body: { detail: { code: 'hearing_muted' } } } } });
    await typeAndStart(user, PHRASE);
    expect(await screen.findByRole('alert')).toHaveTextContent(/^hearing_muted$/);
  });

  it.each([
    ['409 lesson_in_progress', 409, { detail: 'lesson_in_progress' }, 'A lesson is already open.'],
    ['422 thread_not_with_agent', 422, { detail: 'thread_not_with_agent' }, 'That conversation is not with Ezri.'],
    ['422 not_enabled_for_agent', 422, { detail: 'not_enabled_for_agent' }, 'Lessons are not enabled for Ezri.'],
    ['422 bad_label', 422, { detail: 'bad_label' }, 'The vessel refused the label.'],
    ['503 lessons_unavailable', 503, { detail: 'lessons_unavailable' }, 'Lessons are not available on this vessel.'],
    ['404 agent_not_found', 404, { detail: 'agent_not_found' }, 'The vessel refused: agent_not_found.'],
  ])('start_refusal_text: %s', async (_name, status, body, text) => {
    const user = await openTab({ routes: { [START]: { status, body } } });
    await typeAndStart(user, PHRASE);
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toBe(text);
    expect(alert).toBe(screen.getByRole('alert'));
  });

  it('a_lesson_already_open_makes_the_tab_read_the_vessel_again', async () => {
    const user = await openTab({ routes: { [START]: { status: 409, body: { detail: 'lesson_in_progress' } } } });
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
    await typeAndStart(user, PHRASE);
    await screen.findByRole('alert');
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
  });

  it('a_vessel_that_cannot_be_reached_and_an_answer_that_is_not_understood_are_said', async () => {
    const user = await openTab({ routes: { [START]: { body: { not: 'a snapshot' } } } });
    await typeAndStart(user, PHRASE);
    expect(await screen.findByRole('alert')).toHaveTextContent(/^The vessel's answer was not understood\.$/);
    const original = globalThis.fetch;
    vi.stubGlobal('fetch', vi.fn((input: any, init: any) => (String(input).includes('/start')
      ? Promise.reject(new TypeError('Failed to fetch')) : original(input, init))));
    await user.click(startButton());
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent(/^Could not reach the vessel\.$/));
  });

  it('F22-S1 a start answer about another crew member is not understood and is not applied', async () => {
    const answer = { ...clone(lf.lessonsStart200Amber), agent_id: OTHER };
    expect(isLessonSnapshot(answer), 'premise: a well-formed snapshot').toBe(true);
    const user = await openTab({ routes: { [START]: { body: answer } } });
    await typeAndStart(user, PHRASE);
    expect((await screen.findByRole('alert')).textContent).toBe("The vessel's answer was not understood.");
    expect(postsTo(START)).toHaveLength(1);
    expect(useLessonsStore.getState().lesson).toBeNull();
    expect(screen.queryByTestId('start-check')).toBeNull();
    expect(screen.queryByText(/^A lesson is open with/)).toBeNull();
    expect(startButton()).toBeEnabled();
  });

  it.each([
    ['a 200 that is not a snapshot', { ok: true }],
    ['a snapshot for another crew member', { ...clone(lf.lessonsStart200), agent_id: OTHER }],
  ])('F25-S1 after a start answer that is not understood the tab reads the status again and shows her lesson: %s', async (_name, body) => {
    const user = await openTab({ routes: { [START]: { body } } });
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
    const held = heldRoute();
    routes!.route(STATUS, held.route);
    try {
      await typeAndStart(user, PHRASE);
      await waitFor(() => expect(postsTo(START)).toHaveLength(1));
      await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
      expect((await screen.findByRole('alert')).textContent).toBe("The vessel's answer was not understood.");
      expect(screen.queryByTestId('lesson-live'), 'premise: the second read has not answered').toBeNull();
    } finally {
      held.answer({ body: lf.lessonsStatusOpen });
    }
    expect(await screen.findByTestId('lesson-state')).toHaveTextContent(/^awaiting_model$/);
    expect(screen.queryByRole('button', { name: 'Start lesson' })).toBeNull();
  });

  it('F25-S2 when the second read reports no lesson the alert stays and Start can be pressed again', async () => {
    const user = await openTab({ routes: { [START]: { body: { ok: true } } } });
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
    const before = useLessonsStore.getState().agents;
    await typeAndStart(user, PHRASE);
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
    await waitFor(() => expect(useLessonsStore.getState().agents, 'the second answer is applied').not.toBe(before));
    expect(screen.getByRole('alert').textContent).toBe("The vessel's answer was not understood.");
    expect(startButton()).toBeEnabled();
  });

  it('F25-S3 a start that could not reach the vessel does not read the status again', async () => {
    // Her own start route fails as a refused connection does, after the call is recorded; the status route still answers.
    const user = await openTab({ routes: { [START]: () => { throw new TypeError('Failed to fetch'); } } });
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
    await typeAndStart(user, PHRASE);
    expect((await screen.findByRole('alert')).textContent).toBe('Could not reach the vessel.');
    expect(postsTo(START)).toHaveLength(1);
    expect(routes!.callsTo(STATUS)).toHaveLength(1);
  });

  it('start_is_disabled_while_the_post_is_in_flight', async () => {
    let answer!: (spec: RouteSpec) => void;
    const held = new Promise<RouteSpec>((resolve) => { answer = resolve; });
    const user = await openTab({ routes: { [START]: () => held } });
    await typeAndStart(user, PHRASE);
    await waitFor(() => expect(startButton()).toBeDisabled());
    expect(startButton()).toHaveAttribute('aria-busy', 'true');
    await user.click(startButton());
    expect(postsTo(START)).toHaveLength(1);
    answer({ body: lf.lessonsStart200 });
    expect(await screen.findByTestId('lesson-live')).toBeInTheDocument();
  });

  it('start_check_green_and_amber', async () => {
    let user = await openTab({ routes: { [START]: { body: lf.lessonsStart200 } } });
    await typeAndStart(user, PHRASE);
    const green = await screen.findByTestId('start-check');
    expect(green).toHaveTextContent(/^Start check: no findings\.$/);
    expect(green).toHaveAttribute('data-ok', 'true');
    expect(green).toHaveStyle('border-color: #50b080');
    cleanup();
    uninstallRoutes(routes);
    resetStores();
    user = await openTab({ routes: { [START]: { body: lf.lessonsStart200Amber } } });
    await typeAndStart(user, PHRASE);
    const amber = await screen.findByTestId('start-check');
    expect(amber).toHaveAttribute('data-ok', 'false');
    expect(amber).toHaveStyle('border-color: #c87830');
    expect(within(amber).getByText('Recording rec-0003-c is missing and has no removal record.')).toBeInTheDocument();
    expect(amber).not.toHaveTextContent('no findings');
  });
  it('the_start_check_is_cleared_when_the_lesson_closes', async () => {
    const user = await openTab({ routes: { [START]: { body: lf.lessonsStart200Amber } } });
    await typeAndStart(user, PHRASE);
    expect(await screen.findByTestId('start-check')).toBeInTheDocument();
    deliver('lesson_changed', { ...lf.eventLessonChanged, status: 'closed', state: 'closed', ended_by: 'captain' });
    await waitFor(() => expect(screen.queryByTestId('start-check')).toBeNull());
    // Another lesson opens by the stream, with no start check of its own.
    routes!.route(STATUS, { body: statusWith({ lesson_id: 'lesson-0005', state: 'awaiting_attempt' }) });
    deliver('lesson_changed', { ...lf.eventLessonChanged, lesson_id: 'lesson-0005' });
    await waitFor(() => expect(useLessonsStore.getState().lesson?.lesson_id).toBe('lesson-0005'));
    await waitFor(() => expect(screen.getByTestId('lesson-state')).toHaveTextContent(/^awaiting_attempt$/));
    expect(screen.queryByTestId('start-check')).toBeNull();
  });

  it('a_start_check_belongs_to_its_own_lesson_and_never_shows_on_another', async () => {
    const user = await openTab({ routes: { [START]: { body: lf.lessonsStart200Amber } } });
    await typeAndStart(user, PHRASE);
    expect(await screen.findByTestId('start-check')).toBeInTheDocument();
    // The status read an event brings for the same lesson changes nothing for its check.
    routes!.route(STATUS, { body: statusWith({ state: 'awaiting_phrase' }) });
    deliver('lesson_changed', { ...lf.eventLessonChanged, state: 'awaiting_phrase' });
    await waitFor(() => expect(screen.getByTestId('lesson-state')).toHaveTextContent(/^awaiting_phrase$/));
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
    expect(screen.getByTestId('start-check')).toBeInTheDocument();
    // Another lesson opens while this one never closed here: the old check shows nowhere on it.
    routes!.route(STATUS, { body: statusWith({ lesson_id: 'lesson-0005', state: 'awaiting_attempt' }) });
    deliver('lesson_changed', { ...lf.eventLessonChanged, lesson_id: 'lesson-0005' });
    await waitFor(() => expect(useLessonsStore.getState().lesson?.lesson_id).toBe('lesson-0005'));
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(3));
    await waitFor(() => expect(screen.getByTestId('lesson-state')).toHaveTextContent(/^awaiting_attempt$/));
    expect(screen.queryByTestId('start-check')).toBeNull();
    expect(screen.queryByText(/rec-0003-c/)).toBeNull();
  });
});

describe('the muted rule, one link at a time (finding 1)', () => {
  const entry = (muteKnown: boolean) => ({ ...clone(fixtures.hearingState.agents[0]), muted: false, hearing: 'on', muteKnown }) as any;

  it('an_entry_whose_mute_state_nothing_reported_is_not_trusted', async () => {
    await openTab({ hearing: null, routes: { ...NO_HEARING, [STATUS]: { body: statusWith(null, 'muted') } } });
    act(() => { useHearingStore.setState({ status: 'ready', agents: { [ID]: entry(false) } }); });
    expect(startButton()).toBeDisabled();
    expect(screen.getByText(MUTED_TEXT)).toBeInTheDocument();
    // The same entry, once something reported the state, is trusted: it says on.
    act(() => { useHearingStore.setState({ agents: { [ID]: entry(true) } }); });
    expect(startButton()).toBeEnabled();
  });

  it.each([
    ['says on, the status says muted', false, 'muted', false],
    ['says muted, the status says on', true, 'on', true],
  ] as const)('a_known_entry_wins_over_a_contrary_status: it %s', async (_name, entryMuted, statusSays, disabled) => {
    await openTab({ hearing: hearingWith(entryMuted), routes: { [STATUS]: { body: statusWith(null, statusSays) } } });
    if (disabled) expect(startButton()).toBeDisabled();
    else expect(startButton()).toBeEnabled();
  });

  it('a_status_entry_that_says_on_beats_an_open_lessons_paused', async () => {
    await openTab({ hearing: null, routes: { ...NO_HEARING, [STATUS]: { body: statusWith({ paused: 'hearing_muted' }, 'on') } } });
    await screen.findByTestId('lesson-live');
    expect(screen.queryByTestId('lesson-paused-banner')).toBeNull();
  });

  it('paused_counts_only_without_a_status_entry_and_only_while_the_lesson_is_open', async () => {
    await renderBare({ ...clone(lf.lessonsStatusOpen.lesson), paused: 'hearing_muted' }, false);
    expect(await screen.findByTestId('lesson-paused-banner')).toBeInTheDocument();
  });

  it('a_closed_lessons_paused_never_counts_whatever_the_status_says', async () => {
    await openTab({ hearing: null, routes: { ...NO_HEARING, [STATUS]: { body: statusWith({ status: 'closed', state: 'closed', paused: 'hearing_muted' }, 'on') } } });
    await screen.findByTestId('lesson-live');
    expect(startButton()).toBeEnabled();
    expect(screen.queryByText(MUTED_TEXT)).toBeNull();
    cleanup();
    uninstallRoutes(routes);
    resetStores();
    // No status entry either: a closed lesson's `paused` is still nothing.
    await renderBare(closedPaused(), false);
    expect(startButton()).toBeEnabled();
    expect(screen.queryByText(MUTED_TEXT)).toBeNull();
  });
});

describe('the Captain\'s control when the hearing store has nobody (finding 2)', () => {
  it('start_row_unmutes_through_the_store_and_the_status_is_read_again', async () => {
    const held = heldRoute();
    const user = await openTab({ hearing: null, routes: { ...NO_HEARING, [STATUS]: { body: statusWith(null, 'muted') }, [UNMUTE]: held.route } });
    expect(startButton()).toBeDisabled();
    const button = screen.getByRole('button', { name: UNMUTE_NAME });
    expect(button).toHaveAttribute('aria-pressed', 'true');
    expect(button).toHaveTextContent(/^Unmute$/);
    expect(button).toBeEnabled();
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
    await user.click(button);
    await waitFor(() => expect(postsTo(UNMUTE)).toHaveLength(1));
    // Nothing changes before the server answers: the label stays, the POST is in flight, the form stays shut.
    await waitFor(() => expect(button).toHaveAttribute('aria-busy', 'true'));
    expect(screen.getByRole('button', { name: UNMUTE_NAME })).toHaveTextContent(/^Unmute$/);
    expect(button).toBeEnabled();
    expect(startButton()).toBeDisabled();
    expect(routes!.callsTo(STATUS)).toHaveLength(1);
    routes!.route(STATUS, { body: statusWith(null, 'on') });
    held.answer({ body: fixtures.hearingUnmute200 });
    // The status is read again after the action settles, and the form follows the server.
    await waitFor(() => expect(startButton()).toBeEnabled());
    expect(routes!.callsTo(STATUS)).toHaveLength(2);
    expect(screen.queryByText(MUTED_TEXT)).toBeNull();
    expect(screen.queryByRole('button', { name: UNMUTE_NAME })).toBeNull();
  });

  it('the_paused_banner_has_the_control_too', async () => {
    const user = await openTab({
      hearing: null,
      routes: { ...NO_HEARING, [STATUS]: { body: statusWith({ paused: 'hearing_muted' }, 'muted') }, [UNMUTE]: { body: fixtures.hearingUnmute200 } },
    });
    const banner = await screen.findByTestId('lesson-paused-banner');
    routes!.route(STATUS, { body: statusWith({ paused: null }, 'on') });
    await user.click(within(banner).getByRole('button', { name: UNMUTE_NAME }));
    await waitFor(() => expect(postsTo(UNMUTE)).toHaveLength(1));
    await waitFor(() => expect(screen.queryByTestId('lesson-paused-banner')).toBeNull());
  });

  it('a_refused_unmute_is_said_beside_the_control_and_the_tab_stays_muted', async () => {
    // The hearing state reads fine and does not list her: no hearing row exists to say it.
    const user = await openTab({
      hearing: { ...clone(fixtures.hearingState), agents: [] },
      routes: { [STATUS]: { body: statusWith(null, 'muted') }, [UNMUTE]: { status: 503, body: fixtures.hearingUnmute503WriteFailed } },
    });
    expect(useHearingStore.getState().agents[ID]).toBeUndefined();
    await user.click(screen.getByRole('button', { name: UNMUTE_NAME }));
    const alert = await within(screen.getByTestId('lesson-start')).findByRole('alert');
    expect(alert).toHaveTextContent(/^Still muted: the unmute was not saved\.$/);
    expect(startButton()).toBeDisabled();
    expect(screen.getByRole('button', { name: UNMUTE_NAME })).toBeEnabled();
    // The status was read again all the same.
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
  });

  it('a_refusal_is_not_repeated_where_the_hearing_block_shows_it', async () => {
    const user = await openTab({
      hearing: hearingWith(true),
      routes: { [STATUS]: { body: statusWith(null, 'muted') }, [UNMUTE]: { status: 503, body: fixtures.hearingUnmute503WriteFailed } },
    });
    await user.click(screen.getByRole('button', { name: UNMUTE_NAME }));
    await waitFor(() => expect(useHearingStore.getState().notice[ID]).toBe('Still muted: the unmute was not saved.'));
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
    expect(within(screen.getByTestId('lesson-start')).queryByRole('alert')).toBeNull();
  });
});

describe('the open lesson', () => {
  it('heading_says_synthesizer_voice', async () => {
    await openTab({ routes: { [STATUS]: { body: lf.lessonsStatusOpen } } });
    const heading = await screen.findByRole('heading', { name: /playing a synthesizer voice/ });
    expect(heading).toHaveTextContent(`Ezri, playing a synthesizer voice: lesson ${localDate('2026-12-04T18:00:00Z')}, ${PHRASE}`);
    expect(document.body.textContent ?? '').not.toMatch(/playing (the )?violin/i);
  });

  it.each([
    ['retention_check', 'Retention check: Ezri plays the phrase from memory first. You can skip it.'],
    ['awaiting_phrase', 'Your turn: play the phrase while Ezri listens.'],
    ['awaiting_attempt', 'Ezri plays the phrase back.'],
    ['awaiting_model', 'Your turn: play the correction while Ezri listens.'],
    ['awaiting_retry', 'Ezri plays the phrase again, with your correction.'],
    ['closed', 'The lesson has ended.'],
  ])('live_panel_next_text_per_state: %s', async (state, text) => {
    const lesson = { state, status: state === 'closed' ? 'closed' : 'open', round: 2 };
    await openTab({ routes: { [STATUS]: { body: statusWith(lesson) } } });
    expect(await screen.findByTestId('lesson-next')).toHaveTextContent(new RegExp(`^${text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}$`));
    expect(screen.getByTestId('lesson-state')).toHaveTextContent(new RegExp(`^${state}$`));
    expect(screen.getByTestId('lesson-round')).toHaveTextContent(/^2$/);
  });

  it('an_unknown_state_shows_the_raw_name_and_no_next', async () => {
    await openTab({ routes: { [STATUS]: { body: statusWith({ state: 'awaiting_something_new' }) } } });
    expect(await screen.findByTestId('lesson-state')).toHaveTextContent(/^awaiting_something_new$/);
    expect(screen.queryByTestId('lesson-next')).toBeNull();
  });

  it.each(['constructor', 'toString', '__proto__', 'hasOwnProperty'])('F10-L1 a state named like an inherited property (%s) shows the raw name and no next', async (state) => {
    // F10-L1: a plain object answers this name through its prototype.
    expect(({} as Record<string, unknown>)[state]).not.toBeUndefined();
    await openTab({ routes: { [STATUS]: { body: statusWith({ state }) } } });
    expect(await screen.findByTestId('lesson-state')).toHaveTextContent(new RegExp(`^${state}$`));
    expect(screen.queryByTestId('lesson-next')).toBeNull();
  });

  it('last_measured_is_printed_as_given', async () => {
    await openTab({ routes: { [STATUS]: { body: lf.lessonsStatusOpen } } });
    expect(await screen.findByTestId('lesson-last-measured')).toHaveTextContent(/^Round 1, attempt: note errors 3, median onset error 42 ms$/);
    cleanup();
    uninstallRoutes(routes);
    resetStores();
    await openTab({ routes: { [STATUS]: { body: statusWith({ last_measured: null }) } } });
    expect(await screen.findByTestId('lesson-last-measured')).toHaveTextContent(/^Nothing measured yet\.$/);
    cleanup();
    uninstallRoutes(routes);
    resetStores();
    const odd = statusWith({ last_measured: { round: 2, beat: 'retry', stats: { note_errors: 0, median_abs_onset_ms: null } } });
    await openTab({ routes: { [STATUS]: { body: odd } } });
    expect(await screen.findByTestId('lesson-last-measured')).toHaveTextContent(/^Round 2, retry: note errors 0, median onset error —$/);
  });

  it('paused_banner_from_snapshot', async () => {
    // The status does not list her (the tab alone, over a store the test fills) and the hearing store has
    // nobody: the open lesson's own `paused` is all there is.
    await renderBare({ ...clone(lf.lessonsStatusOpen.lesson), paused: 'hearing_muted' }, false);
    const banner = await screen.findByTestId('lesson-paused-banner');
    expect(banner).toHaveTextContent(PAUSED_TEXT);
    expect(banner).toHaveAttribute('role', 'status');
    expect(banner).toHaveAttribute('aria-live', 'polite');
  });

  it('paused_banner_from_hearing_mute_changed', async () => {
    await openTab({ hearing: hearingWith(false), routes: { [STATUS]: { body: lf.lessonsStatusOpen } } });
    await screen.findByTestId('lesson-live');
    expect(screen.queryByTestId('lesson-paused-banner')).toBeNull();
    // The snapshot's `paused` is still null: the hearing store's event is what pauses it.
    deliver('hearing_mute_changed', fixtures.eventHearingMuteChanged);
    const banner = await screen.findByTestId('lesson-paused-banner');
    expect(banner).toHaveTextContent(PAUSED_TEXT);
    expect(within(banner).getByRole('button', { name: 'Unmute hearing for Ezri' })).toBeInTheDocument();
    expect(useLessonsStore.getState().lesson?.paused).toBeNull();
  });

  it('paused_banner_clears_on_unmute_event', async () => {
    await openTab({ hearing: hearingWith(true), routes: { [STATUS]: { body: statusWith({ paused: 'hearing_muted' }, 'muted') } } });
    expect(await screen.findByTestId('lesson-paused-banner')).toBeInTheDocument();
    deliver('hearing_mute_changed', { ...fixtures.eventHearingMuteChanged, muted: false });
    await waitFor(() => expect(screen.queryByTestId('lesson-paused-banner')).toBeNull());
  });

  it('no_banner_for_a_lesson_that_has_closed_or_when_there_is_none', async () => {
    await openTab({ hearing: hearingWith(true), routes: { [STATUS]: { body: statusWith({ status: 'closed', state: 'closed' }, 'muted') } } });
    await screen.findByTestId('lesson-live');
    expect(screen.queryByTestId('lesson-paused-banner')).toBeNull();
    // Nothing is open, so the Start form says it instead.
    expect(screen.getByText(MUTED_TEXT)).toBeInTheDocument();
  });

  it('listening_and_recording_from_event', async () => {
    await openTab({ hearing: hearingWith(false), routes: { [STATUS]: { body: lf.lessonsStatusOpen } } });
    await screen.findByTestId('lesson-live');
    expect(screen.queryByText('Listening and recording')).toBeNull();
    deliver('hearing_listening_changed', fixtures.eventHearingListeningOn);
    const note = await screen.findByText('Listening and recording');
    expect(note).toHaveAttribute('role', 'status');
    expect(note).toHaveAttribute('aria-live', 'polite');
    deliver('hearing_listening_changed', fixtures.eventHearingListeningOff);
    await waitFor(() => expect(screen.queryByText('Listening and recording')).toBeNull());
  });

  it('a_closed_lesson_does_not_say_it_is_listening', async () => {
    await openTab({ hearing: hearingWith(false), routes: { [STATUS]: { body: statusWith({ status: 'closed', state: 'closed' }) } } });
    await screen.findByTestId('lesson-live');
    deliver('hearing_listening_changed', fixtures.eventHearingListeningOn);
    await waitFor(() => expect(useHearingStore.getState().agents[ID].listening).toBe(true));
    expect(screen.queryByTestId('lesson-listening')).toBeNull();
  });

  it('a_lesson_that_records_no_audio_does_not_say_it_is_recording', async () => {
    await openTab({ hearing: hearingWith(false), routes: { [STATUS]: { body: statusWith({ records_audio: false }) } } });
    await screen.findByTestId('lesson-live');
    deliver('hearing_listening_changed', fixtures.eventHearingListeningOn);
    expect(await screen.findByTestId('lesson-listening')).toHaveTextContent(/^Listening\. This lesson does not record audio\.$/);
    expect(screen.queryByText('Listening and recording')).toBeNull();
  });

  it('buttons_usable_while_paused', async () => {
    const snapshot = { ...clone(lf.lessonsStatusOpen.lesson), state: 'awaiting_phrase', round: 2, paused: 'hearing_muted' };
    const user = await openTab({
      hearing: hearingWith(true),
      routes: {
        [STATUS]: { body: statusWith({ paused: 'hearing_muted' }, 'muted') },
        [`POST /api/lessons/lesson-0004/next-round`]: { body: snapshot },
        [`POST /api/lessons/lesson-0004/end`]: { body: { ...snapshot, status: 'closed', state: 'closed', ended_by: 'captain' } },
      },
    });
    await screen.findByTestId('lesson-paused-banner');
    const next = screen.getByRole('button', { name: 'Next round' });
    const end = screen.getByRole('button', { name: 'End lesson' });
    expect(next).toBeEnabled();
    expect(end).toBeEnabled();
    expect(screen.queryByRole('button', { name: 'Skip retention check' })).toBeNull();
    await user.click(next);
    // The 200 snapshot is applied at once.
    await waitFor(() => expect(screen.getByTestId('lesson-state')).toHaveTextContent(/^awaiting_phrase$/));
    expect(screen.getByTestId('lesson-round')).toHaveTextContent(/^2$/);
    expect(routes!.callsTo('POST /api/lessons/lesson-0004/next-round')).toHaveLength(1);
    expect(routes!.callsTo('POST /api/lessons/lesson-0004/next-round')[0].body).toBeUndefined();
    await user.click(screen.getByRole('button', { name: 'End lesson' }));
    await waitFor(() => expect(screen.getByTestId('lesson-next')).toHaveTextContent('The lesson has ended.'));
    // A closed lesson has no buttons to press and no banner; the Start form is back.
    expect(screen.queryByRole('button', { name: 'Next round' })).toBeNull();
    expect(screen.queryByTestId('lesson-paused-banner')).toBeNull();
    expect(screen.getByRole('button', { name: 'Start lesson' })).toBeInTheDocument();
  });

  it('skip_retention_is_offered_only_in_the_retention_check', async () => {
    const answer = { ...clone(lf.lessonsStatusOpen.lesson), state: 'awaiting_phrase', round: 1 };
    const user = await openTab({
      routes: {
        [STATUS]: { body: statusWith({ state: 'retention_check', round: 0, last_measured: null }) },
        'POST /api/lessons/lesson-0004/skip-retention': { body: answer },
      },
    });
    await user.click(await screen.findByRole('button', { name: 'Skip retention check' }));
    await waitFor(() => expect(screen.getByTestId('lesson-state')).toHaveTextContent(/^awaiting_phrase$/));
    expect(screen.queryByRole('button', { name: 'Skip retention check' })).toBeNull();
    expect(routes!.callsTo('POST /api/lessons/lesson-0004/skip-retention')).toHaveLength(1);
  });

  it.each([
    ['404 lesson_not_found', 404, { detail: 'lesson_not_found' }, 'That lesson is no longer open.'],
    ['409 not_allowed_now', 409, { detail: 'not_allowed_now' }, 'Not possible at this step.'],
    ['503 lessons_unavailable', 503, { detail: 'lessons_unavailable' }, 'Lessons are not available on this vessel.'],
    ['an unlisted refusal', 500, { detail: 'boom' }, 'The vessel refused: boom.'],
  ])('action_refusal_text: %s', async (_name, status, body, text) => {
    const user = await openTab({
      routes: { [STATUS]: { body: lf.lessonsStatusOpen }, 'POST /api/lessons/lesson-0004/next-round': { status, body } },
    });
    await user.click(await screen.findByRole('button', { name: 'Next round' }));
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toBe(text);
    expect(screen.getByTestId('lesson-state')).toHaveTextContent(/^awaiting_model$/);
  });

  it('F20-L1 an action answer about another lesson is not understood and the shown lesson stays as it was', async () => {
    // F20-L1: the answer is a well-formed snapshot of lesson-0099; the Captain acted on lesson-0004.
    const answer = { ...clone(lf.lessonsStatusOpen.lesson), lesson_id: 'lesson-0099', state: 'awaiting_phrase', round: 2 };
    expect(isLessonSnapshot(answer)).toBe(true);
    const user = await openTab({
      routes: { [STATUS]: { body: lf.lessonsStatusOpen }, 'POST /api/lessons/lesson-0004/next-round': { body: answer } },
    });
    expect(await screen.findByTestId('lesson-state')).toHaveTextContent(/^awaiting_model$/);
    await user.click(screen.getByRole('button', { name: 'Next round' }));
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toBe("The vessel's answer was not understood.");
    expect(routes!.callsTo('POST /api/lessons/lesson-0004/next-round')).toHaveLength(1);
    expect(screen.getByTestId('lesson-state')).toHaveTextContent(/^awaiting_model$/);
    expect(screen.getByTestId('lesson-round')).toHaveTextContent(/^1$/);
  });

  it.each([
    ['a 200 that is not a snapshot', { ok: true }],
    ['a snapshot of another lesson', { ...clone(lf.lessonsStatusOpen.lesson), lesson_id: 'lesson-0099', state: 'awaiting_retry', round: 3 }],
  ])('F23-L1 after an action answer that is not understood the tab reads the status again and shows its lesson: %s', async (_name, body) => {
    // F23-L1: the second status read reports lesson-0004 one round on.
    const user = await openTab({
      routes: {
        [STATUS]: [{ body: lf.lessonsStatusOpen }, { body: statusWith({ state: 'awaiting_phrase', round: 2 }) }],
        'POST /api/lessons/lesson-0004/next-round': { body },
      },
    });
    expect(await screen.findByTestId('lesson-state')).toHaveTextContent(/^awaiting_model$/);
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
    await user.click(screen.getByRole('button', { name: 'Next round' }));
    expect((await screen.findByRole('alert')).textContent).toBe("The vessel's answer was not understood.");
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
    await waitFor(() => expect(screen.getByTestId('lesson-state')).toHaveTextContent(/^awaiting_phrase$/));
    expect(screen.getByTestId('lesson-round')).toHaveTextContent(/^2$/);
  });

  it('F23-L2 an action that could not reach the vessel does not read the status again', async () => {
    // F23-L2: the action's POST fails as a refused connection does; the status route still answers.
    const user = await openTab({ routes: { [STATUS]: { body: lf.lessonsStatusOpen } } });
    expect(await screen.findByTestId('lesson-state')).toHaveTextContent(/^awaiting_model$/);
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
    const original = globalThis.fetch;
    vi.stubGlobal('fetch', vi.fn((input: any, init: any) => (String(input).includes('/next-round')
      ? Promise.reject(new TypeError('Failed to fetch')) : original(input, init))));
    await user.click(screen.getByRole('button', { name: 'Next round' }));
    expect((await screen.findByRole('alert')).textContent).toBe('Could not reach the vessel.');
    expect(routes!.callsTo(STATUS)).toHaveLength(1);
  });

  it('a_lesson_that_is_no_longer_open_makes_the_tab_read_the_vessel_again', async () => {
    const user = await openTab({
      routes: { [STATUS]: { body: lf.lessonsStatusOpen }, 'POST /api/lessons/lesson-0004/end': { status: 409, body: { detail: 'not_allowed_now' } } },
    });
    await screen.findByRole('button', { name: 'End lesson' });
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
    await user.click(screen.getByRole('button', { name: 'End lesson' }));
    await screen.findByRole('alert');
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
  });

  it('a_closed_lesson_is_shown_as_closed_beside_the_start_form', async () => {
    await openTab({ routes: { [STATUS]: { body: statusWith({ status: 'closed', state: 'closed', ended_by: 'captain' }) } } });
    expect(await screen.findByTestId('lesson-next')).toHaveTextContent('The lesson has ended.');
    expect(screen.getByRole('button', { name: 'Start lesson' })).toBeEnabled();
    expect(screen.queryByRole('button', { name: 'End lesson' })).toBeNull();
  });

  it('reconciles_on_reconnect', async () => {
    const at = (state: string) => ({ body: statusWith({ state }) });
    // The mount read, the read an event makes, and the read a repair makes: the vessel moved on in between.
    await openTab({ routes: { [STATUS]: [at('awaiting_model'), at('awaiting_attempt'), at('awaiting_retry')] } });
    await waitFor(() => expect(screen.getByTestId('lesson-state')).toHaveTextContent(/^awaiting_model$/));
    deliver('lesson_changed', lf.eventLessonChanged);
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
    await waitFor(() => expect(screen.getByTestId('lesson-state')).toHaveTextContent(/^awaiting_attempt$/));
    // The stream restarts with a new snapshot; the next `lesson_changed` was missed meanwhile.
    act(() => { installSnapshot(9); });
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(3));
    await waitFor(() => expect(screen.getByTestId('lesson-state')).toHaveTextContent(/^awaiting_retry$/));
  });
});

describe('the records under the lesson', () => {
  it('lists_the_recordings_and_progress_the_vessel_holds', async () => {
    await openTab();
    expect(await screen.findByTestId('recording-rec-0003-a')).toBeInTheDocument();
    // This crew's recordings only here; the earlier crews' are with their progress.
    expect(screen.getByTestId('lesson-recordings-recordings')).toContainElement(screen.getByTestId('recording-rec-0002-a'));
    expect(screen.getByTestId('lesson-recordings-recordings')).not.toContainElement(screen.getByTestId('recording-rec-0000e-a'));
    expect(await screen.findByTestId(`progress-current-${'ode-to-joy-bars-1-4'}`)).toBeInTheDocument();
    expect(screen.getByTestId('progress-current-scale-in-d')).toBeInTheDocument();
    const earlier = await screen.findByTestId('earlier-crews');
    expect(within(earlier).getByRole('heading', { name: "Earlier crews' lessons (records, not her memories)" })).toBeInTheDocument();
    expect(within(earlier).getByRole('heading', { name: 'Odo of an earlier crew' })).toBeInTheDocument();
    expect(within(earlier).getByRole('heading', { name: 'not attributed' })).toBeInTheDocument();
    // One 'all' read per phrase of the earlier crews, one 'current' read per phrase of this crew.
    const timelines = routes!.callsTo(PROGRESS).map((call) => new URL(call.url, 'http://localhost').searchParams.get('timeline')).sort();
    expect(timelines).toEqual(['all', 'current', 'current']);
  });

  it('the_tab_reads_again_when_a_removal_event_arrives', async () => {
    await openTab();
    await screen.findByTestId('recording-rec-0003-a');
    const before = routes!.callsTo(RECORDINGS).length;
    deliver('lesson_recordings_removed', lf.eventLessonRecordingsRemoved);
    await waitFor(() => expect(routes!.callsTo(RECORDINGS).length).toBeGreaterThan(before));
  });

  it('the_tab_reads_again_when_the_lesson_opens_and_closes', async () => {
    const user = await openTab({ routes: { [START]: { body: lf.lessonsStart200 }, 'POST /api/lessons/lesson-0004/end': { body: { ...clone(lf.lessonsStart200), status: 'closed', state: 'closed' } } } });
    await screen.findByTestId('recording-rec-0003-a');
    const first = routes!.callsTo(RECORDINGS).length;
    await typeAndStart(user, PHRASE);
    await screen.findByTestId('lesson-live');
    await waitFor(() => expect(routes!.callsTo(RECORDINGS).length).toBeGreaterThan(first));
    const second = routes!.callsTo(RECORDINGS).length;
    await user.click(screen.getByRole('button', { name: 'End lesson' }));
    await waitFor(() => expect(routes!.callsTo(RECORDINGS).length).toBeGreaterThan(second));
  });

  it('a_failed_read_keeps_what_was_shown_and_says_so', async () => {
    await openTab();
    await screen.findByTestId('recording-rec-0003-a');
    routes!.route(RECORDINGS, { status: 500, body: { detail: 'boom' } });
    act(() => { installSnapshot(7); });
    expect(await screen.findByTestId('lessons-problem')).toHaveTextContent('What is shown is the last it reported.');
    expect(screen.getByTestId('recording-rec-0003-a')).toBeInTheDocument();
  });

  it('a_status_the_hxi_cannot_read_is_not_understood', async () => {
    await openTab();
    routes!.route(STATUS, { body: { enabled: 'yes' } });
    act(() => { installSnapshot(7); });
    const note = await screen.findByTestId('lessons-problem');
    expect(note).toHaveTextContent(/^The vessel's answer was not understood\.$/);
    expect(note).toHaveAttribute('role', 'status');
    // What the vessel reported before stays: the tab is still there.
    expect(screen.getByRole('button', { name: 'Start lesson' })).toBeInTheDocument();
  });
});

describe('an older reply never rewinds a newer state (finding 6)', () => {
  const NEXT = 'POST /api/lessons/lesson-0004/next-round';
  const shownState = () => screen.getByTestId('lesson-state');
  const reply = (state: string, round: number) => ({ body: { ...clone(lf.lessonsStatusOpen.lesson), state, round } });
  const settleRead = () => act(async () => { await useLessonsStore.getState().load(); });

  it('an_action_reply_older_than_an_event_and_a_completed_read_changes_nothing', async () => {
    const held = heldRoute();
    const user = await openTab({ routes: { [STATUS]: { body: lf.lessonsStatusOpen }, [NEXT]: held.route } });
    await screen.findByTestId('lesson-live');
    await user.click(screen.getByRole('button', { name: 'Next round' }));
    await waitFor(() => expect(postsTo(NEXT)).toHaveLength(1));
    // The vessel moves on: an event, then the read that reconciles it.
    routes!.route(STATUS, { body: statusWith({ state: 'awaiting_retry', round: 3 }) });
    deliver('lesson_changed', { ...lf.eventLessonChanged, state: 'awaiting_retry', round: 3 });
    await settleRead();
    expect(shownState()).toHaveTextContent(/^awaiting_retry$/);
    const before = routes!.callsTo(STATUS).length;
    // The POST was issued before all of that: its answer describes an older vessel.
    held.answer(reply('awaiting_phrase', 2));
    await waitFor(() => expect(routes!.callsTo(STATUS).length).toBeGreaterThan(before));
    expect(shownState()).toHaveTextContent(/^awaiting_retry$/);
    expect(screen.getByTestId('lesson-round')).toHaveTextContent(/^3$/);
  });

  it('a_reply_with_no_event_in_between_is_applied_and_a_read_begun_before_it_cannot_overwrite_it', async () => {
    const held = heldRoute();
    const readA = heldRoute();
    const readB = heldRoute();
    let calls = 0;
    const user = await openTab({
      routes: {
        [NEXT]: held.route,
        [STATUS]: () => {
          calls += 1;
          if (calls === 1) return { body: lf.lessonsStatusOpen };
          if (calls === 2) return readA.route();
          if (calls === 3) return readB.route();
          return { body: statusWith({ state: 'awaiting_phrase', round: 2 }) };
        },
      },
    });
    await screen.findByTestId('lesson-live');
    await user.click(screen.getByRole('button', { name: 'Next round' }));
    await waitFor(() => expect(postsTo(NEXT)).toHaveLength(1));
    // A read begins after the POST was issued and before its answer arrives.
    act(() => { installSnapshot(5); });
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
    held.answer(reply('awaiting_phrase', 2));
    await waitFor(() => expect(shownState()).toHaveTextContent(/^awaiting_phrase$/));
    // That read answers with the vessel as it was before: it is refused and the status is read once more.
    readA.answer({ body: statusWith({ state: 'awaiting_model', round: 1 }) });
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(3));
    expect(shownState()).toHaveTextContent(/^awaiting_phrase$/);
    readB.answer({ body: statusWith({ state: 'awaiting_phrase', round: 2 }) });
    await waitFor(() => expect(useLessonsStore.getState().stale).toBe(false));
    expect(shownState()).toHaveTextContent(/^awaiting_phrase$/);
  });

  it('a_start_reply_older_than_an_event_and_a_completed_read_changes_nothing', async () => {
    const held = heldRoute();
    const user = await openTab({ routes: { [START]: held.route } });
    await typeAndStart(user, PHRASE);
    await waitFor(() => expect(postsTo(START)).toHaveLength(1));
    routes!.route(STATUS, { body: statusWith({ state: 'awaiting_retry' }) });
    deliver('lesson_changed', { ...lf.eventLessonChanged, state: 'awaiting_retry' });
    await settleRead();
    expect(shownState()).toHaveTextContent(/^awaiting_retry$/);
    const before = routes!.callsTo(STATUS).length;
    held.answer({ body: lf.lessonsStart200 });
    await waitFor(() => expect(routes!.callsTo(STATUS).length).toBeGreaterThan(before));
    expect(shownState()).toHaveTextContent(/^awaiting_retry$/);
  });
});

describe('another timeline\'s series never stay in this crew\'s table (finding 8)', () => {
  const TL2 = 'tl-current-0002';
  const ODE = 'progress-current-ode-to-joy-bars-1-4';
  const timelineOf = (call: { url: string }) => new URL(call.url, 'http://localhost').searchParams.get('timeline');
  const newTimeline = () => {
    routes!.route(STATUS, { body: { ...clone(lf.lessonsStatus), timeline_id: TL2 } });
    return act(async () => { await useLessonsStore.getState().load(); });
  };
  /** `timeline=all` as the vessel answers it once the old timeline has ended: that series is an earlier crew's. */
  const allAfterTheNewTimeline = () => {
    const all = clone(lf.lessonsProgressAll) as any;
    all.series[0].crew = 'earlier';
    return all;
  };

  it('a_failed_progress_read_after_a_new_timeline_keeps_nothing_of_the_old_one', async () => {
    await openTab();
    const table = await screen.findByTestId(ODE);
    expect(within(table).getByTestId('progress-row-lesson-0003')).toBeInTheDocument();
    routes!.route(PROGRESS, (call) => (timelineOf(call) === 'all' ? { body: allAfterTheNewTimeline() } : { status: 500, body: { detail: 'boom' } }));
    await newTimeline();
    await waitFor(() => expect(screen.getByTestId('lessons-problem')).toBeInTheDocument());
    expect(screen.queryByTestId(ODE)).toBeNull();
    expect(screen.queryByTestId('progress-current-scale-in-d')).toBeNull();
    // The vessel says that series is an earlier crew's now: it is listed there, and only there.
    const rows = screen.getAllByTestId('progress-row-lesson-0003');
    expect(rows).toHaveLength(1);
    expect(screen.getByTestId('earlier-crews')).toContainElement(rows[0]);
  });

  it('the_old_table_goes_when_the_timeline_changes_not_when_a_read_returns', async () => {
    const unattributed = (call: { url: string }): RouteSpec => {
      const spec = progressRoute(call) as { body: any };
      return timelineOf(call) === 'all' ? spec : { body: { ...spec.body, timeline_id: null } };
    };
    await openTab({ routes: { [PROGRESS]: unattributed } });
    await screen.findByTestId(ODE);
    const held = heldRoute();
    const before = routes!.callsTo(PROGRESS).filter((call) => timelineOf(call) === 'current').length;
    routes!.route(PROGRESS, (call) => (timelineOf(call) === 'all' ? progressRoute(call) : held.route()));
    await newTimeline();
    await waitFor(() => expect(routes!.callsTo(PROGRESS).filter((call) => timelineOf(call) === 'current').length).toBeGreaterThan(before));
    expect(screen.queryByTestId(ODE)).toBeNull();
    // The new timeline's read fails: nothing of the old one comes back as this one's.
    held.answer({ status: 500, body: { detail: 'boom' } });
    expect(await screen.findByTestId('lessons-problem')).toBeInTheDocument();
    expect(screen.queryByTestId(ODE)).toBeNull();
  });

  it('a_series_of_another_timeline_is_not_shown_in_the_current_table', async () => {
    await openTab();
    await screen.findByTestId(ODE);
    // The vessel still answers the old timeline's series for `current`; the new read's other part marks that it landed.
    routes!.route(PROGRESS, (call) => {
      if (timelineOf(call) !== 'all') return progressRoute(call);
      const all = clone(lf.lessonsProgressAll) as any;
      all.series[1].timeline_id = 'tl-earlier-9999';
      return { body: all };
    });
    await newTimeline();
    await screen.findByTestId('earlier-earlier:tl-earlier-9999');
    expect(screen.queryByTestId(ODE)).toBeNull();
    expect(screen.queryByTestId('progress-row-lesson-0001')).toBeNull();
  });

  it('a_failed_read_within_one_timeline_keeps_what_was_shown', async () => {
    await openTab();
    await screen.findByTestId(ODE);
    routes!.route(PROGRESS, { status: 500, body: { detail: 'boom' } });
    act(() => { installSnapshot(7); });
    expect(await screen.findByTestId('lessons-problem')).toHaveTextContent('What is shown is the last it reported.');
    expect(screen.getByTestId(ODE)).toBeInTheDocument();
    expect(within(screen.getByTestId(ODE)).getByTestId('progress-row-lesson-0003')).toBeInTheDocument();
  });
});

describe('the timeline an open lesson names drops what was read under another (UH2-r2a, finding 4)', () => {
  const NEW = 'tl-new-crew';
  const ODE = 'progress-current-ode-to-joy-bars-1-4';
  const OLD_ROW = 'progress-row-lesson-0003';
  const openLesson = { [STATUS]: { body: lf.lessonsStatusOpen } };
  const oldRow = () => {
    const table = screen.queryByTestId(ODE);
    return table === null ? null : within(table).queryByTestId(OLD_ROW);
  };
  const newCrewEvent = (extra: Record<string, unknown> = {}) => ({ ...lf.eventLessonChanged, lesson_id: 'lesson-new-crew', timeline_id: NEW, ...extra });
  const shown = async () => {
    await openTab({ routes: openLesson });
    await screen.findByTestId(ODE);
    expect(oldRow()).toBeInTheDocument();
    expect(useLessonsStore.getState().timelineId).toBe('tl-current-0001');
  };

  it('an_open_lesson_event_of_another_timeline_drops_the_old_table_though_the_status_read_fails', async () => {
    await shown();
    routes!.route(STATUS, { status: 500, body: { detail: 'temporary' } });
    deliver('lesson_changed', newCrewEvent());
    await waitFor(() => expect(screen.getByTestId('lessons-problem')).toBeInTheDocument());
    expect(useLessonsStore.getState().stale).toBe(true);
    expect(oldRow()).toBeNull();
    expect(screen.queryByTestId(ODE)).toBeNull();
  });

  it('an_accepted_snapshot_of_an_open_lesson_of_another_timeline_drops_the_old_table', async () => {
    await shown();
    act(() => {
      const store = useLessonsStore.getState();
      store.applySnapshot({ ...clone(lf.lessonsStart200), timeline_id: NEW } as any, store.stampAction());
    });
    await waitFor(() => expect(oldRow()).toBeNull());
    expect(screen.queryByTestId(ODE)).toBeNull();
  });

  it('a_closed_lesson_of_another_timeline_leaves_the_table_as_it_was', async () => {
    await shown();
    routes!.route(STATUS, { status: 500, body: { detail: 'temporary' } });
    deliver('lesson_changed', newCrewEvent({ status: 'closed', state: 'closed', ended_by: 'captain' }));
    await waitFor(() => expect(screen.getByTestId('lessons-problem')).toBeInTheDocument());
    expect(useLessonsStore.getState().timelineId).toBe('tl-current-0001');
    expect(oldRow()).toBeInTheDocument();
  });

  it('a_later_read_that_names_the_old_timeline_brings_the_old_table_back', async () => {
    await shown();
    // The status read the event causes is newer than the event, and the vessel still says the old timeline.
    deliver('lesson_changed', newCrewEvent());
    await waitFor(() => expect(routes!.callsTo(STATUS).length).toBeGreaterThanOrEqual(2));
    await waitFor(() => expect(useLessonsStore.getState().timelineId).toBe('tl-current-0001'));
    await waitFor(() => expect(oldRow()).toBeInTheDocument());
  });

  it('the_same_timeline_neither_clears_the_table_nor_reads_the_records_again', async () => {
    await shown();
    const table = screen.getByTestId(ODE);
    const before = routes!.callsTo(PROGRESS).length;
    const listed = routes!.callsTo(LIST).length;
    deliver('lesson_changed', { ...lf.eventLessonChanged, round: 2 });
    await waitFor(() => expect(routes!.callsTo(STATUS).length).toBeGreaterThanOrEqual(2));
    await act(async () => { await useLessonsStore.getState().load(); });
    expect(screen.getByTestId(ODE)).toBe(table);
    expect(oldRow()).toBeInTheDocument();
    expect(routes!.callsTo(PROGRESS)).toHaveLength(before);
    expect(routes!.callsTo(LIST)).toHaveLength(listed);
  });
});

describe('the Captain\'s privacy controls (section 8)', () => {
  it('a11y_form_alerts_and_live_regions', async () => {
    const user = await openTab({ hearing: hearingWith(false), routes: { [START]: { status: 422, body: { detail: 'bad_label' } } } });
    expect(screen.getByLabelText('Phrase')).toBeInstanceOf(HTMLInputElement);
    const retention = screen.getByLabelText('Check retention first') as HTMLInputElement;
    expect(retention.type).toBe('checkbox');
    expect(retention.checked).toBe(true);
    await typeAndStart(user, PHRASE);
    expect(await screen.findByRole('alert')).toHaveTextContent('The vessel refused the label.');
  });

  it('never_says_the_violin_is_being_played_by_her', async () => {
    await openTab({ hearing: hearingWith(true), routes: { [STATUS]: { body: statusWith({ paused: 'hearing_muted' }, 'muted') } } });
    await screen.findByTestId('recording-rec-0003-b');
    const text = [document.body.textContent, ...Array.from(document.querySelectorAll('[aria-label]')).map((el) => el.getAttribute('aria-label'))].join('\n');
    expect(text).not.toMatch(/playing (the )?violin/i);
    expect(text).toMatch(/playing a synthesizer voice/);
  });
});
