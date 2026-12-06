/**
 * AD-1378 (#1935) S1-H: HearingStatus, the always-visible hearing state, the Captain's mute button, the
 * listening indicator and the speech line. Every route is mocked through the route helper, which fails the
 * test on a request it has no route for. `startHearingLink` (the audio side) is covered in its own tests.
 */
import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  clone,
  fixtures,
  frame,
  installRoutes,
  installSnapshot,
  SNAPSHOT_ROUTES,
  uninstallRoutes,
  type InstalledRoutes,
  type RouteSpec,
} from '../../../__tests__/helpers/ad1378Routes';
import { startHearingLink } from '../../../audio/hearingLink';
import { useCameraStore } from '../../../store/useCameraStore';
import { applyHearingEvent, resetHearingStoreForTests, useHearingStore } from '../../../store/useHearingStore';
import { useScreenStore } from '../../../store/useScreenStore';
import { useStore } from '../../../store/useStore';
import HearingStatus, { formatLocalTime } from '../HearingStatus';

vi.mock('../../../audio/hearingLink', () => ({ startHearingLink: vi.fn() }));

const ID = 'counselor-0';
const STATE = 'GET /api/hearing/state';
const MUTE = `POST /api/hearing/${ID}/mute`;
const UNMUTE = `POST /api/hearing/${ID}/unmute`;
const DEVICE = 'Analog (3+4) (RME Babyface Pro)';

let routes: InstalledRoutes | undefined;
const stopLink = vi.fn();

function deferred<T>(): { promise: Promise<T>; resolve: (value: T) => void } {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((r) => { resolve = r; });
  return { promise, resolve };
}

function mutedState(changedAt: string | null = '2026-12-01T18:00:05Z', durable = true) {
  const state = clone(fixtures.hearingState);
  Object.assign(state.agents[0], { hearing: 'muted', muted: true, mute_changed_at: changedAt, mute_durable: durable });
  return state;
}

function twoAgentState() {
  const state = clone(fixtures.hearingState);
  state.agents.push({ ...clone(state.agents[0]), agent_id: 'science-1', agent_type: 'science', callsign: 'Kira' });
  return state;
}

function resetStores(): void {
  resetHearingStoreForTests();
  useCameraStore.setState({ active: false, indicatorCorner: 'tr' });
  useScreenStore.setState({ active: false });
  useStore.setState({ connected: false, liveGeneration: null, liveSequence: 0, liveRepairEpoch: 0 });
}

async function renderReady(state: unknown = fixtures.hearingState) {
  routes = installRoutes({ [STATE]: { body: state }, ...SNAPSHOT_ROUTES });
  installSnapshot();
  const view = render(<HearingStatus />);
  await screen.findByTestId('hearing-status');
  return view;
}

const rowText = () => screen.getByTestId(`hearing-state-${ID}`).textContent;
const listening = () => screen.queryByRole('status', { name: /listening/i });

// The vessel's events reach the store through `useStore.handleEvent`, as the live stream delivers them.
let sequence = 0;
function deliver(type: string, data: Record<string, unknown>): void {
  sequence += 1;
  useStore.getState().handleEvent(frame(type, clone(data), sequence));
}

beforeEach(() => {
  resetStores();
  sequence = 0;
  stopLink.mockReset();
  vi.mocked(startHearingLink).mockReset().mockReturnValue(stopLink);
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  uninstallRoutes(routes);
  routes = undefined;
  resetStores();
});

describe('what it shows from GET /api/hearing/state', () => {
  it('renders_on_state_from_get', async () => {
    await renderReady();
    const row = await screen.findByTestId(`hearing-state-${ID}`);
    expect(row).toHaveAttribute('data-muted', 'false');
    expect(rowText()).toContain('Ezri');
    expect(screen.getByTestId(`hearing-state-text-${ID}`)).toHaveTextContent(/^Hearing on$/);
    const button = screen.getByRole('button', { name: 'Mute hearing for Ezri' });
    expect(button).toHaveTextContent(/^Mute$/);
    expect(screen.queryByRole('alert')).toBeNull();
    expect(listening()).toBeNull();
  });

  it('renders_muted_with_time', async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-12-05T12:00:00Z'));
    await renderReady(mutedState());
    const text = await screen.findByTestId(`hearing-state-text-${ID}`);
    const when = new Date('2026-12-01T18:00:05Z');
    const pad = (n: number): string => String(n).padStart(2, '0');
    const expected = `${when.getFullYear()}-${pad(when.getMonth() + 1)}-${pad(when.getDate())} ${pad(when.getHours())}:${pad(when.getMinutes())}`;
    const time = within(text).getByText(expected);
    expect(time.tagName).toBe('TIME');
    expect(time).toHaveAttribute('datetime', '2026-12-01T18:00:05Z');
    expect(text).toHaveTextContent(`Hearing muted since ${expected}`);
    expect(screen.getByTestId(`hearing-state-${ID}`)).toHaveAttribute('data-muted', 'true');
    expect(screen.getByRole('button', { name: 'Unmute hearing for Ezri' })).toHaveTextContent(/^Unmute$/);
  });

  it('renders_the_time_alone_when_it_is_today', async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-12-01T18:30:00Z'));
    await renderReady(mutedState());
    const text = await screen.findByTestId(`hearing-state-text-${ID}`);
    const when = new Date('2026-12-01T18:00:05Z');
    const pad = (n: number): string => String(n).padStart(2, '0');
    const sameDay = new Date('2026-12-01T18:30:00Z').toDateString() === when.toDateString();
    const hhmm = `${pad(when.getHours())}:${pad(when.getMinutes())}`;
    // Only a machine whose local midnight falls between the two instants shows the date.
    expect(text).toHaveTextContent(sameDay ? `Hearing muted since ${hhmm}` : /Hearing muted since \d{4}-\d{2}-\d{2} \d{2}:\d{2}/);
  });

  it('muted_with_no_time_says_only_muted', async () => {
    await renderReady(mutedState(null));
    const text = await screen.findByTestId(`hearing-state-text-${ID}`);
    expect(text).toHaveTextContent(/^Hearing muted$/);
    expect(text.querySelector('time')).toBeNull();
  });

  it('profile_missing_text', async () => {
    await renderReady(fixtures.hearingStateMutedMissing);
    const text = await screen.findByTestId(`hearing-state-text-${ID}`);
    expect(text).toHaveTextContent(/^Hearing muted: no profile$/);
    expect(text.querySelector('time')).toBeNull();
    expect(screen.getByRole('button', { name: 'Unmute hearing for Ezri' })).toBeInTheDocument();
  });

  it('hidden_on_503_hearing_unavailable', async () => {
    routes = installRoutes({ [STATE]: { status: 503, body: fixtures.hearingUnavailable503 } });
    const { container } = render(<HearingStatus />);
    await waitFor(() => expect(useHearingStore.getState().status).toBe('unavailable'));
    expect(screen.queryByRole('region', { name: 'Hearing' })).toBeNull();
    expect(screen.queryByTestId(`hearing-state-${ID}`)).toBeNull();
    expect(container).toBeEmptyDOMElement();
    // An event for an agent that arrives before the next read leaves an entry in the store, and the
    // block stays hidden: it follows the vessel's 503, not what the store happens to hold.
    act(() => { applyHearingEvent('hearing_mute_changed', clone(fixtures.eventHearingMuteChanged)); });
    expect(useHearingStore.getState().agents[ID]).toBeDefined();
    expect(useHearingStore.getState().status).toBe('unavailable');
    expect(screen.queryByTestId(`hearing-state-${ID}`)).toBeNull();
    expect(container).toBeEmptyDOMElement();
    await waitFor(() => expect(useHearingStore.getState().agents).toEqual({}));
  });

  it('hidden_on_404_from_a_vessel_without_hearing', async () => {
    routes = installRoutes({ [STATE]: { status: 404, body: { detail: 'Not Found' } } });
    const { container } = render(<HearingStatus />);
    await waitFor(() => expect(useHearingStore.getState().status).toBe('unavailable'));
    expect(container).toBeEmptyDOMElement();
  });

  it('renders_nothing_before_the_first_answer', async () => {
    const held = deferred<RouteSpec>();
    routes = installRoutes({ [STATE]: () => held.promise });
    const { container } = render(<HearingStatus />);
    await waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(1));
    expect(container).toBeEmptyDOMElement();
    held.resolve({ body: fixtures.hearingState });
    await screen.findByTestId(`hearing-state-${ID}`);
  });

  it('renders_nothing_when_the_vessel_lists_no_agents', async () => {
    routes = installRoutes({ [STATE]: { body: { agents: [], input: null } } });
    const { container } = render(<HearingStatus />);
    await waitFor(() => expect(useHearingStore.getState().status).toBe('ready'));
    expect(container).toBeEmptyDOMElement();
  });

  it('shows_each_agent_with_its_own_row_and_button', async () => {
    const state = twoAgentState();
    Object.assign(state.agents[1], { listening: true, listen_id: 'listen-9' });
    await renderReady(state);
    await screen.findByTestId('hearing-state-science-1');
    expect(screen.getByRole('button', { name: 'Mute hearing for Ezri' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Mute hearing for Kira' })).toBeInTheDocument();
    expect(screen.getByRole('status', { name: /listening: kira/i })).toBeInTheDocument();
    expect(screen.queryByRole('status', { name: /listening: ezri/i })).toBeNull();
  });

  it('reads_the_state_once_on_mount', async () => {
    await renderReady();
    await screen.findByTestId(`hearing-state-${ID}`);
    expect(routes!.callsTo(STATE)).toHaveLength(1);
  });

  it('follows_mute_changed_event', async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-12-05T12:00:00Z'));
    await renderReady();
    await screen.findByTestId(`hearing-state-${ID}`);
    act(() => { deliver('hearing_mute_changed', fixtures.eventHearingMuteChanged); });
    expect(screen.getByTestId(`hearing-state-text-${ID}`)).toHaveTextContent(/^Hearing muted since /);
    expect(screen.getByTestId(`hearing-state-${ID}`)).toHaveAttribute('data-muted', 'true');
    expect(screen.getByRole('button', { name: 'Unmute hearing for Ezri' })).toHaveAttribute('aria-pressed', 'true');
    act(() => {
      deliver('hearing_mute_changed', { ...fixtures.eventHearingMuteChanged, muted: false });
    });
    expect(screen.getByTestId(`hearing-state-text-${ID}`)).toHaveTextContent(/^Hearing on$/);
    expect(screen.getByRole('button', { name: 'Mute hearing for Ezri' })).toHaveAttribute('aria-pressed', 'false');
  });

  it('an_event_for_an_agent_not_shown_yet_is_named_by_its_id_until_the_read_answers', async () => {
    const held = deferred<RouteSpec>();
    routes = installRoutes({ [STATE]: () => held.promise });
    const { container } = render(<HearingStatus />);
    await waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(1));
    held.resolve({ body: { agents: [], input: null } });
    await waitFor(() => expect(useHearingStore.getState().status).toBe('ready'));
    expect(container).toBeEmptyDOMElement();
    routes.route(STATE, { body: mutedState() });
    act(() => { applyHearingEvent('hearing_mute_changed', clone(fixtures.eventHearingMuteChanged)); });
    expect(screen.getByTestId(`hearing-state-${ID}`)).toHaveTextContent(ID);
    expect(screen.getByRole('button', { name: `Unmute hearing for ${ID}` })).toBeInTheDocument();
    await screen.findByRole('button', { name: 'Unmute hearing for Ezri' });
  });

  it('stale_rows_say_not_current_and_the_answer_was_not_understood', async () => {
    routes = installRoutes({
      [STATE]: [{ body: fixtures.hearingState }, { body: { agents: 'none' } }, { body: fixtures.hearingState }],
    });
    render(<HearingStatus />);
    await screen.findByTestId(`hearing-state-${ID}`);
    expect(screen.getByTestId(`hearing-state-text-${ID}`)).not.toHaveTextContent('(not current)');
    await act(async () => { await useHearingStore.getState().load(); });
    expect(screen.getByTestId(`hearing-state-text-${ID}`)).toHaveTextContent(/^Hearing on \(not current\)$/);
    expect(screen.getByTestId('hearing-problem')).toHaveTextContent("The vessel's answer was not understood.");
    await act(async () => { await useHearingStore.getState().load(); });
    expect(screen.getByTestId(`hearing-state-text-${ID}`)).toHaveTextContent(/^Hearing on$/);
    expect(screen.queryByTestId('hearing-problem')).toBeNull();
  });

  it('a_failed_read_with_a_state_shown_says_only_not_current', async () => {
    let reads = 0;
    routes = installRoutes({
      [STATE]: () => {
        reads += 1;
        if (reads === 1) return { body: fixtures.hearingState };
        throw new Error('network down');
      },
    });
    render(<HearingStatus />);
    await screen.findByTestId(`hearing-state-${ID}`);
    await act(async () => { await useHearingStore.getState().load(); });
    expect(screen.getByTestId(`hearing-state-text-${ID}`)).toHaveTextContent(/^Hearing on \(not current\)$/);
    expect(screen.queryByTestId('hearing-problem')).toBeNull();
  });

  it.each([
    ['an answer that is not understood', { body: { agents: 'none' } }, "The vessel's answer was not understood."],
    ['no answer', () => { throw new Error('network down'); }, 'Could not read the hearing state from the vessel.'],
    ['a vessel error', { status: 500, body: {} }, 'Could not read the hearing state from the vessel.'],
  ])('with nothing to show after %s it says so', async (_name, route, text) => {
    routes = installRoutes({ [STATE]: route });
    render(<HearingStatus />);
    expect(await screen.findByTestId('hearing-problem')).toHaveTextContent(text);
    expect(screen.queryByTestId(`hearing-state-${ID}`)).toBeNull();
  });
});

describe('the mute button', () => {
  it('button_posts_mute_route', async () => {
    const user = userEvent.setup();
    const answer = deferred<RouteSpec>();
    await renderReady();
    routes!.route(MUTE, () => answer.promise);
    routes!.route(STATE, { body: mutedState() });
    await user.click(await screen.findByRole('button', { name: 'Mute hearing for Ezri' }));
    await waitFor(() => expect(routes!.callsTo(MUTE)).toHaveLength(1));
    expect(routes!.callsTo(MUTE)[0].url).toBe('/api/hearing/counselor-0/mute');
    expect(routes!.callsTo(MUTE)[0].method).toBe('POST');
    // The shown state is still the server's last word until it answers.
    expect(screen.getByTestId(`hearing-state-${ID}`)).toHaveAttribute('data-muted', 'false');
    expect(screen.getByRole('button', { name: 'Mute hearing for Ezri' })).toBeInTheDocument();
    answer.resolve({ body: fixtures.hearingMute200 });
    expect(await screen.findByRole('button', { name: 'Unmute hearing for Ezri' })).toBeInTheDocument();
    expect(screen.getByTestId(`hearing-state-${ID}`)).toHaveAttribute('data-muted', 'true');
    expect(routes!.callsTo(UNMUTE)).toHaveLength(0);
  });

  it('button_posts_unmute_route', async () => {
    const user = userEvent.setup();
    await renderReady(mutedState());
    routes!.route(UNMUTE, { body: fixtures.hearingUnmute200 });
    // After the unmute the vessel's next answer says on.
    routes!.route(STATE, { body: fixtures.hearingState });
    await user.click(await screen.findByRole('button', { name: 'Unmute hearing for Ezri' }));
    await waitFor(() => expect(routes!.callsTo(UNMUTE)).toHaveLength(1));
    expect(routes!.callsTo(UNMUTE)[0].url).toBe('/api/hearing/counselor-0/unmute');
    expect(routes!.callsTo(UNMUTE)[0].method).toBe('POST');
    expect(await screen.findByRole('button', { name: 'Mute hearing for Ezri' })).toBeInTheDocument();
    expect(routes!.callsTo(MUTE)).toHaveLength(0);
  });

  it('enter_key_posts_mute_route', async () => {
    const user = userEvent.setup();
    await renderReady();
    routes!.route(MUTE, { body: fixtures.hearingMute200 });
    routes!.route(STATE, { body: mutedState() });
    const button = await screen.findByRole('button', { name: 'Mute hearing for Ezri' });
    expect(button.tagName).toBe('BUTTON');
    expect(button).toHaveAttribute('type', 'button');
    button.focus();
    await user.keyboard('{Enter}');
    await waitFor(() => expect(routes!.callsTo(MUTE)).toHaveLength(1));
    await screen.findByRole('button', { name: 'Unmute hearing for Ezri' });
  });

  it('button_never_disabled_while_pending', async () => {
    const user = userEvent.setup();
    const answer = deferred<RouteSpec>();
    await renderReady();
    routes!.route(MUTE, () => answer.promise);
    routes!.route(STATE, { body: mutedState() });
    const button = await screen.findByRole('button', { name: 'Mute hearing for Ezri' });
    expect(button).toHaveAttribute('aria-busy', 'false');
    await user.click(button);
    await waitFor(() => expect(button).toHaveAttribute('aria-busy', 'true'));
    expect(button).not.toBeDisabled();
    expect(screen.getByTestId(`hearing-state-text-${ID}`)).toHaveTextContent('Muting…');
    // Still pressable: a second press posts again.
    await user.click(button);
    await waitFor(() => expect(routes!.callsTo(MUTE)).toHaveLength(2));
    answer.resolve({ body: fixtures.hearingMute200 });
    await waitFor(() => expect(screen.getByRole('button', { name: 'Unmute hearing for Ezri' })).toHaveAttribute('aria-busy', 'false'));
    expect(screen.getByTestId(`hearing-state-text-${ID}`)).not.toHaveTextContent('Muting…');
  });

  it('says_unmuting_while_an_unmute_is_pending', async () => {
    const user = userEvent.setup();
    const answer = deferred<RouteSpec>();
    await renderReady(mutedState());
    routes!.route(UNMUTE, () => answer.promise);
    routes!.route(STATE, { body: fixtures.hearingState });
    const button = await screen.findByRole('button', { name: 'Unmute hearing for Ezri' });
    await user.click(button);
    await waitFor(() => expect(screen.getByTestId(`hearing-state-text-${ID}`)).toHaveTextContent('Unmuting…'));
    expect(button).not.toBeDisabled();
    answer.resolve({ body: fixtures.hearingUnmute200 });
    await screen.findByRole('button', { name: 'Mute hearing for Ezri' });
  });

  it('the_pending_text_follows_the_request_not_the_server_state', async () => {
    const user = userEvent.setup();
    const answer = deferred<RouteSpec>();
    await renderReady();
    routes!.route(MUTE, () => answer.promise);
    routes!.route(STATE, { body: mutedState() });
    const button = await screen.findByRole('button', { name: 'Mute hearing for Ezri' });
    button.focus();
    await user.keyboard('{Enter}');
    await waitFor(() => expect(screen.getByTestId(`hearing-state-text-${ID}`)).toHaveTextContent('Muting…'));
    // Its own event arrives before the POST answer: the state is muted now, the request still a mute.
    act(() => { deliver('hearing_mute_changed', fixtures.eventHearingMuteChanged); });
    const text = screen.getByTestId(`hearing-state-text-${ID}`);
    expect(text).toHaveTextContent(/^Hearing muted since .* Muting…$/);
    expect(text).not.toHaveTextContent('Unmuting…');
    answer.resolve({ body: fixtures.hearingMute200 });
    await waitFor(() => expect(screen.getByTestId(`hearing-state-text-${ID}`)).not.toHaveTextContent('Muting…'));
  });

  it('a_notice_the_new_state_disproves_goes_away_with_it', async () => {
    const user = userEvent.setup();
    await renderReady(mutedState());
    routes!.route(UNMUTE, { status: 503, body: fixtures.hearingUnmute503WriteFailed });
    await user.click(await screen.findByRole('button', { name: 'Unmute hearing for Ezri' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Still muted: the unmute was not saved.');
    // A read after the one the notice came with: the vessel says the unmute took effect after all.
    routes!.route(STATE, { body: fixtures.hearingState });
    await act(async () => { await useHearingStore.getState().load(); });
    expect(screen.getByTestId(`hearing-state-text-${ID}`)).toHaveTextContent(/^Hearing on$/);
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('mute_not_durable_message', async () => {
    const user = userEvent.setup();
    await renderReady();
    routes!.route(MUTE, { status: 503, body: fixtures.hearingMute503NotDurable });
    // The mute was applied in memory only: the vessel's next answer says muted and not durable.
    routes!.route(STATE, { body: mutedState('2026-12-01T18:00:05Z', false) });
    await user.click(await screen.findByRole('button', { name: 'Mute hearing for Ezri' }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent(/^Muted until the next restart: the mute was not saved\.$/);
    await screen.findByRole('button', { name: 'Unmute hearing for Ezri' });
    expect(screen.getByRole('alert')).toHaveTextContent('Muted until the next restart');
  });

  it('mute_store_write_failed_message', async () => {
    const user = userEvent.setup();
    await renderReady(mutedState());
    routes!.route(UNMUTE, { status: 503, body: fixtures.hearingUnmute503WriteFailed });
    await user.click(await screen.findByRole('button', { name: 'Unmute hearing for Ezri' }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent(/^Still muted: the unmute was not saved\.$/);
    expect(screen.getByTestId(`hearing-state-${ID}`)).toHaveAttribute('data-muted', 'true');
    expect(screen.getByRole('button', { name: 'Unmute hearing for Ezri' })).toBeInTheDocument();
  });

  it('profile_not_found_message', async () => {
    const user = userEvent.setup();
    await renderReady(fixtures.hearingStateMutedMissing);
    routes!.route(UNMUTE, { status: 404, body: fixtures.hearingUnmute404Profile });
    await user.click(await screen.findByRole('button', { name: 'Unmute hearing for Ezri' }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent(/^Still muted: there is no profile to save the unmute in\.$/);
    expect(screen.getByTestId(`hearing-state-text-${ID}`)).toHaveTextContent(/^Hearing muted: no profile$/);
  });

  it('the_no_profile_notice_is_gone_once_an_accepted_snapshot_has_a_profile_though_still_muted', async () => {
    const user = userEvent.setup();
    await renderReady(fixtures.hearingStateMutedMissing);
    routes!.route(UNMUTE, { status: 404, body: fixtures.hearingUnmute404Profile });
    await user.click(await screen.findByRole('button', { name: 'Unmute hearing for Ezri' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/there is no profile to save the unmute in/);
    const restored = clone(fixtures.hearingState);
    Object.assign(restored.agents[0], { hearing: 'muted', muted: true, problem: null, mute_durable: true });
    routes!.route(STATE, { body: restored });
    await act(async () => { await useHearingStore.getState().load(); });
    expect(useHearingStore.getState().agents[ID]).toMatchObject({ muted: true, problem: null });
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('a_network_failure_says_the_vessel_could_not_be_reached', async () => {
    const user = userEvent.setup();
    await renderReady();
    routes!.route(MUTE, () => { throw new Error('network down'); });
    routes!.route(STATE, () => { throw new Error('network down'); });
    await user.click(await screen.findByRole('button', { name: 'Mute hearing for Ezri' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(
      /^Could not reach the vessel\. The state shown is the last one it reported\.$/,
    );
    expect(screen.getByTestId(`hearing-state-${ID}`)).toHaveAttribute('data-muted', 'false');
  });

  it('any_other_refusal_names_its_code_or_status', async () => {
    const user = userEvent.setup();
    await renderReady();
    routes!.route(MUTE, { status: 422, body: { detail: 'not_enabled_for_agent' } });
    await user.click(await screen.findByRole('button', { name: 'Mute hearing for Ezri' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/^The vessel refused: not_enabled_for_agent\.$/);
    routes!.route(MUTE, { status: 500, body: {} });
    await user.click(screen.getByRole('button', { name: 'Mute hearing for Ezri' }));
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent(/^The vessel refused: 500\.$/));
  });

  it('a_503_hearing_unavailable_answer_shows_no_notice_and_the_reload_hides_the_block', async () => {
    const user = userEvent.setup();
    const { container } = await renderReady();
    routes!.route(MUTE, { status: 503, body: fixtures.hearingUnavailable503 });
    routes!.route(STATE, { status: 503, body: fixtures.hearingUnavailable503 });
    await user.click(await screen.findByRole('button', { name: 'Mute hearing for Ezri' }));
    await waitFor(() => expect(container).toBeEmptyDOMElement());
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('an_event_or_a_good_answer_clears_the_notice', async () => {
    const user = userEvent.setup();
    await renderReady(mutedState());
    routes!.route(UNMUTE, { status: 503, body: fixtures.hearingUnmute503WriteFailed });
    await user.click(await screen.findByRole('button', { name: 'Unmute hearing for Ezri' }));
    await screen.findByRole('alert');
    act(() => {
      deliver('hearing_mute_changed', { ...fixtures.eventHearingMuteChanged, muted: false });
    });
    expect(screen.queryByRole('alert')).toBeNull();
  });
});

describe('the listening indicator', () => {
  it('listening_indicator_on_and_off_from_event', async () => {
    await renderReady();
    await screen.findByTestId(`hearing-state-${ID}`);
    expect(listening()).toBeNull();
    act(() => { deliver('hearing_listening_changed', fixtures.eventHearingListeningOn); });
    const indicator = screen.getByRole('status', { name: /listening/i });
    expect(indicator).toHaveAttribute('data-testid', `hearing-listening-${ID}`);
    expect(indicator).toHaveTextContent('LISTENING');
    expect(indicator).toHaveTextContent('Ezri');
    expect(indicator).toHaveTextContent(`input: ${DEVICE}`);
    // On/muted is its own row: it still says on while the input is open.
    expect(screen.getByTestId(`hearing-state-text-${ID}`)).toHaveTextContent(/^Hearing on$/);
    act(() => { deliver('hearing_listening_changed', fixtures.eventHearingListeningOff); });
    expect(listening()).toBeNull();
    expect(screen.getByTestId(`hearing-state-${ID}`)).toBeInTheDocument();
  });

  it('a_listening_event_for_an_unseen_agent_invents_no_mute_state', async () => {
    const held = deferred<RouteSpec>();
    routes = installRoutes({ [STATE]: { body: { agents: [], input: null } } });
    render(<HearingStatus />);
    await waitFor(() => expect(useHearingStore.getState().status).toBe('ready'));
    routes.route(STATE, () => held.promise);
    act(() => { applyHearingEvent('hearing_listening_changed', clone(fixtures.eventHearingListeningOn)); });
    await waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
    expect(listening()).not.toBeNull();
    expect(screen.getByTestId(`hearing-state-text-${ID}`)).toHaveTextContent(/^Hearing: state not read yet$/);
    expect(screen.getByTestId(`hearing-state-${ID}`)).toHaveAttribute('data-muted', 'unknown');
    expect(screen.getByTestId(`hearing-state-${ID}`)).not.toHaveTextContent('Hearing on');
    const button = screen.getByRole('button', { name: `Mute hearing for ${ID}` });
    expect(button).toHaveTextContent(/^Mute$/);
    expect(button).not.toHaveAttribute('aria-pressed');
    expect(button).not.toBeDisabled();
    held.resolve({ body: fixtures.hearingStateListening });
    await waitFor(() => expect(screen.getByTestId(`hearing-state-text-${ID}`)).toHaveTextContent(/^Hearing on$/));
    expect(screen.getByTestId(`hearing-state-${ID}`)).toHaveAttribute('data-muted', 'false');
    expect(screen.getByRole('button', { name: 'Mute hearing for Ezri' })).toHaveAttribute('aria-pressed', 'false');
    expect(listening()).not.toBeNull();
  });

  it('listening_indicator_from_get_on_load', async () => {
    await renderReady(fixtures.hearingStateListening);
    const indicator = await screen.findByRole('status', { name: /listening/i });
    expect(indicator).toHaveTextContent('LISTENING');
    expect(indicator).toHaveTextContent(`input: ${DEVICE}`);
  });

  it('the_indicator_is_the_first_block_and_larger_than_the_on_muted_text', async () => {
    await renderReady(fixtures.hearingStateListening);
    const indicator = await screen.findByTestId(`hearing-listening-${ID}`);
    const region = screen.getByRole('region', { name: 'Hearing' });
    expect(region.firstElementChild).toBe(indicator);
    const size = (element: Element): number => parseFloat((element as HTMLElement).style.fontSize);
    const label = within(indicator).getByText('LISTENING');
    expect(size(label)).toBeGreaterThan(size(screen.getByTestId(`hearing-state-${ID}`)));
  });

  it('the_events_input_label_is_the_one_shown', async () => {
    await renderReady();
    await screen.findByTestId(`hearing-state-${ID}`);
    act(() => {
      deliver('hearing_listening_changed', { ...fixtures.eventHearingListeningOn, input_label: 'Line 3+4' });
    });
    expect(screen.getByRole('status', { name: /listening/i })).toHaveTextContent('input: Line 3+4');
  });

  it('a_listening_agent_from_get_shows_the_inputs_label_when_no_event_named_one', async () => {
    const state = clone(fixtures.hearingStateListening);
    state.input = { label: 'Line 3+4', device: DEVICE, channel: 1 };
    await renderReady(state);
    expect(await screen.findByRole('status', { name: /listening/i })).toHaveTextContent('input: Line 3+4');
  });

  it('a_listening_agent_with_no_known_input_says_not_reported', async () => {
    const state = clone(fixtures.hearingStateListening);
    (state as { input: unknown }).input = null;
    await renderReady(state);
    expect(await screen.findByRole('status', { name: /listening/i })).toHaveTextContent('input: not reported');
  });

  it('a_late_false_for_an_older_listen_leaves_the_indicator_up', async () => {
    await renderReady();
    await screen.findByTestId(`hearing-state-${ID}`);
    act(() => {
      deliver('hearing_listening_changed', fixtures.eventHearingListeningOn);
      deliver('hearing_listening_changed', { ...fixtures.eventHearingListeningOn, listen_id: 'listen-2' });
      deliver('hearing_listening_changed', fixtures.eventHearingListeningOff);
    });
    expect(listening()).not.toBeNull();
  });

  it('reconciles_on_reconnect', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState }, ...SNAPSHOT_ROUTES });
    installSnapshot();
    render(<HearingStatus />);
    await screen.findByTestId(`hearing-state-${ID}`);
    act(() => { deliver('hearing_listening_changed', fixtures.eventHearingListeningOn); });
    expect(listening()).not.toBeNull();
    expect(routes.callsTo(STATE)).toHaveLength(1);
    // The stream restarts with a new snapshot; the `listening: false` event was missed meanwhile.
    act(() => { installSnapshot(5); });
    await waitFor(() => expect(listening()).toBeNull());
    expect(routes.callsTo(STATE)).toHaveLength(2);
    expect(useHearingStore.getState().agents[ID].listening).toBe(false);
  });

  it('reads_again_when_the_connection_comes_back', async () => {
    await renderReady();
    await screen.findByTestId(`hearing-state-${ID}`);
    expect(routes!.callsTo(STATE)).toHaveLength(1);
    act(() => { useStore.setState({ connected: true }); });
    await waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
  });

  it('reads_again_when_the_stream_generation_changes', async () => {
    await renderReady();
    await screen.findByTestId(`hearing-state-${ID}`);
    act(() => { useStore.setState({ liveGeneration: 'c'.repeat(32) }); });
    await waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
  });
});

describe('where it sits', () => {
  it('stacks_below_camera_indicator', async () => {
    await renderReady();
    const region = await screen.findByRole('region', { name: 'Hearing' });
    expect(region).toHaveAttribute('data-corner', 'tr');
    // Top-right keeps one step clear of the BRIDGE toggle, so with nothing live the block is at 44.
    expect(region).toHaveStyle({ position: 'fixed', top: '44px', right: '8px', zIndex: '999' });
    act(() => { useCameraStore.setState({ active: true }); });
    // F32 branch (S3c-D11): CAMERA LIVE now starts at 44 in the top corners, so the block steps below it.
    expect(region).toHaveStyle({ top: '80px', right: '8px' });
    act(() => { useScreenStore.setState({ active: true }); });
    expect(region).toHaveStyle({ top: '116px', right: '8px' });
  });

  it('clears_the_bridge_toggle_in_the_top_right_corner', async () => {
    await renderReady();
    const region = await screen.findByRole('region', { name: 'Hearing' });
    expect(region).toHaveAttribute('data-corner', 'tr');
    expect(region).toHaveStyle({ top: '44px', right: '8px' });
    // The AD-325 BRIDGE toggle (IntentSurface.tsx) is fixed at top 12 and about 20 px tall, so its bottom
    // edge is 32; jsdom has no layout, so the numbers are compared as inline styles.
    expect(parseInt(region.style.top, 10)).toBeGreaterThan(12 + 20);
    act(() => { useCameraStore.setState({ indicatorCorner: 'tl' }); });
    expect(region).toHaveAttribute('data-corner', 'tl');
    expect(region).toHaveStyle({ top: '44px', left: '8px' });
  });

  it('the_top_corners_start_below_the_navigation_band', async () => {
    await renderReady();
    const region = await screen.findByRole('region', { name: 'Hearing' });
    // The Crew button sits at the top-left (y=12 to 40 in Chrome); the BRIDGE toggle at the top-right.
    // F32 branch (S3c-D11): CAMERA LIVE now starts at 44 in the top corners, so the block steps below it.
    const tops: Array<[boolean, boolean, string]> = [[false, false, '44px'], [true, false, '80px'], [false, true, '116px'], [true, true, '116px']];
    for (const corner of ['tl', 'tr'] as const) {
      act(() => { useCameraStore.setState({ indicatorCorner: corner }); });
      for (const [camera, screenLive, top] of tops) {
        act(() => { useCameraStore.setState({ active: camera }); useScreenStore.setState({ active: screenLive }); });
        expect(region).toHaveAttribute('data-corner', corner);
        expect(region.style.top).toBe(top);
        expect(region.style.bottom).toBe('');
        expect(region.style[corner === 'tl' ? 'left' : 'right']).toBe('8px');
      }
    }
    const bottoms: Array<[boolean, boolean, string]> = [[false, false, '8px'], [true, false, '44px'], [false, true, '80px'], [true, true, '80px']];
    for (const corner of ['bl', 'br'] as const) {
      act(() => { useCameraStore.setState({ indicatorCorner: corner }); });
      for (const [camera, screenLive, bottom] of bottoms) {
        act(() => { useCameraStore.setState({ active: camera }); useScreenStore.setState({ active: screenLive }); });
        expect(region.style.bottom).toBe(bottom);
        expect(region.style.top).toBe('');
      }
    }
  });

  it('stacks_below_the_screen_indicator_too', async () => {
    await renderReady();
    const region = await screen.findByRole('region', { name: 'Hearing' });
    // CameraLiveIndicator draws SCREEN LIVE 36 px below the corner whether or not the camera is live.
    // F32 branch (S3c-D11): CAMERA LIVE now starts at 44 in the top corners, so the block steps below it.
    act(() => { useScreenStore.setState({ active: true }); });
    expect(region).toHaveStyle({ top: '116px' });
    act(() => { useCameraStore.setState({ active: true }); });
    expect(region).toHaveStyle({ top: '116px' });
    act(() => { useScreenStore.setState({ active: false }); });
    expect(region).toHaveStyle({ top: '80px' });
  });

  // F32 branch (S3c-D11): CAMERA LIVE now starts at 44 in the top corners, so the block steps below it (80 in tl and tr).
  it.each([
    ['tl', { top: '44px', left: '8px' }, { top: '80px', left: '8px' }],
    ['tr', { top: '44px', right: '8px' }, { top: '80px', right: '8px' }],
    ['bl', { bottom: '8px', left: '8px' }, { bottom: '44px', left: '8px' }],
    ['br', { bottom: '8px', right: '8px' }, { bottom: '44px', right: '8px' }],
  ] as const)('follows the camera indicator corner %s', async (corner, plain, stacked) => {
    act(() => { useCameraStore.setState({ indicatorCorner: corner }); });
    await renderReady();
    const region = await screen.findByRole('region', { name: 'Hearing' });
    expect(region).toHaveAttribute('data-corner', corner);
    expect(region).toHaveStyle(plain);
    act(() => { useCameraStore.setState({ active: true }); });
    expect(region).toHaveStyle(stacked);
  });
});

describe('accessibility (the Captain\'s privacy controls)', () => {
  it('a11y_roles_and_live_regions', async () => {
    await renderReady(fixtures.hearingStateListening);
    const region = await screen.findByRole('region', { name: 'Hearing' });
    const text = within(region).getByTestId(`hearing-state-text-${ID}`);
    expect(text).toHaveAttribute('aria-live', 'polite');
    expect(text).toHaveAttribute('aria-atomic', 'true');
    const indicator = within(region).getByRole('status', { name: /listening/i });
    expect(indicator).toHaveAttribute('aria-live', 'polite');
    expect(indicator).toHaveAttribute('aria-atomic', 'true');
    expect(indicator).toHaveTextContent('LISTENING');
    const button = within(region).getByRole('button', { name: 'Mute hearing for Ezri' });
    expect(button.tagName).toBe('BUTTON');
    expect(button).toHaveAttribute('aria-pressed', 'false');
    expect(button).toHaveAttribute('aria-busy', 'false');
    expect(button).not.toBeDisabled();
    expect(button.style.outline).toBe('');
  });

  it.each([
    ['aria-live', 'polite'],
    ['aria-atomic', 'true'],
  ])('on_muted_text_has_%s_%s', async (attribute, value) => {
    await renderReady();
    expect(await screen.findByTestId(`hearing-state-text-${ID}`)).toHaveAttribute(attribute, value);
  });

  it.each([
    ['aria-live', 'polite'],
    ['aria-atomic', 'true'],
  ])('listening_indicator_has_%s_%s', async (attribute, value) => {
    await renderReady(fixtures.hearingStateListening);
    expect(await screen.findByRole('status', { name: /listening/i })).toHaveAttribute(attribute, value);
  });

  it('listening_indicator_is_text_not_colour_alone', async () => {
    await renderReady(fixtures.hearingStateListening);
    const indicator = await screen.findByRole('status', { name: /listening/i });
    // What a screen reader announces.
    expect(indicator.textContent).toBe(`LISTENING Ezri input: ${DEVICE}`);
    expect(indicator).toHaveAttribute('aria-label', `Listening: Ezri, input: ${DEVICE}`);
  });

  it('the_mute_button_is_a_real_pressable_button_that_is_never_disabled', async () => {
    await renderReady();
    const button = await screen.findByRole('button', { name: 'Mute hearing for Ezri' });
    expect(button.tagName).toBe('BUTTON');
    expect(button).toHaveAttribute('aria-pressed', 'false');
    expect(button).toHaveAttribute('aria-busy', 'false');
    expect(button).not.toBeDisabled();
    expect(button).not.toHaveAttribute('disabled');
  });

  it('notices_are_alerts', async () => {
    const user = userEvent.setup();
    await renderReady(mutedState());
    routes!.route(UNMUTE, { status: 503, body: fixtures.hearingUnmute503WriteFailed });
    await user.click(await screen.findByRole('button', { name: 'Unmute hearing for Ezri' }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveAttribute('data-testid', `hearing-notice-${ID}`);
  });

  it('the_muted_button_is_named_for_the_action_and_pressed', async () => {
    await renderReady(mutedState());
    const button = await screen.findByRole('button', { name: 'Unmute hearing for Ezri' });
    expect(button).toHaveAttribute('aria-pressed', 'true');
    expect(screen.queryByRole('button', { name: 'Mute hearing for Ezri' })).toBeNull();
  });
});

describe('the speech line', () => {
  it('speech_line_shown_while_hearing_unavailable', async () => {
    routes = installRoutes({ [STATE]: { status: 503, body: fixtures.hearingUnavailable503 } });
    render(<HearingStatus />);
    await waitFor(() => expect(useHearingStore.getState().status).toBe('unavailable'));
    expect(screen.queryByRole('region', { name: 'Hearing' })).toBeNull();
    act(() => {
      useHearingStore.getState().setSpeech({ label: 'Microphone (Brio)', channelCount: 1, armed: true, refusal: null });
    });
    const region = screen.getByRole('region', { name: 'Hearing' });
    expect(within(region).getByTestId('speech-mic')).toHaveTextContent(/^Speech mic: Microphone \(Brio\)$/);
    expect(screen.queryByTestId(`hearing-state-${ID}`)).toBeNull();
    expect(screen.queryByRole('button')).toBeNull();
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('speech_line_shows_the_armed_device_then_off', async () => {
    await renderReady();
    await screen.findByTestId(`hearing-state-${ID}`);
    act(() => {
      useHearingStore.getState().setSpeech({ label: 'Microphone (Brio)', channelCount: 1, armed: true, refusal: null });
    });
    expect(screen.getByTestId('speech-mic')).toHaveTextContent(/^Speech mic: Microphone \(Brio\)$/);
    expect(screen.queryByRole('alert')).toBeNull();
    act(() => {
      useHearingStore.getState().setSpeech({ label: 'Microphone (Brio)', channelCount: 1, armed: false, refusal: null });
    });
    expect(screen.getByTestId('speech-mic')).toHaveTextContent(/^Speech mic: off$/);
  });

  it('an_unnamed_armed_device_is_called_that', async () => {
    await renderReady();
    await screen.findByTestId(`hearing-state-${ID}`);
    act(() => { useHearingStore.getState().setSpeech({ label: '', channelCount: null, armed: true, refusal: null }); });
    expect(screen.getByTestId('speech-mic')).toHaveTextContent(/^Speech mic: an unnamed device$/);
  });

  it('a_refusal_is_an_alert_with_the_pinned_text', async () => {
    await renderReady();
    await screen.findByTestId(`hearing-state-${ID}`);
    act(() => {
      useHearingStore.getState().setSpeech({
        label: DEVICE, channelCount: 1, armed: false, refusal: { kind: 'hearing_input', label: DEVICE },
      });
    });
    const alert = screen.getByRole('alert');
    expect(alert).toHaveAttribute('data-testid', 'speech-mic');
    expect(alert).toHaveTextContent(
      "Speech capture not armed: the speech path opened Analog (3+4) (RME Babyface Pro), which is the hearing input. Choose your speech microphone in the browser's site settings, then reload.",
    );
  });

  it('a_refusal_is_shown_even_while_hearing_is_unavailable', async () => {
    routes = installRoutes({ [STATE]: { status: 404, body: { detail: 'Not Found' } } });
    render(<HearingStatus />);
    await waitFor(() => expect(useHearingStore.getState().status).toBe('unavailable'));
    act(() => {
      useHearingStore.getState().setSpeech({
        label: 'Interface 1+2', channelCount: 2, armed: false, refusal: { kind: 'multichannel', label: 'Interface 1+2', channelCount: 2 },
      });
    });
    expect(screen.getByRole('alert')).toHaveTextContent(/^Speech capture not armed: the speech path opened Interface 1\+2, a 2-channel device\./);
  });
});

describe('its link to the audio side', () => {
  it('starts_the_link_once_on_mount_and_stops_it_on_unmount', async () => {
    const { unmount } = await renderReady();
    expect(startHearingLink).toHaveBeenCalledTimes(1);
    expect(stopLink).not.toHaveBeenCalled();
    unmount();
    expect(stopLink).toHaveBeenCalledTimes(1);
  });
});

describe('framing', () => {
  it.each([
    ['on', fixtures.hearingState],
    ['muted', mutedState()],
    ['listening', fixtures.hearingStateListening],
    ['no profile', fixtures.hearingStateMutedMissing],
  ])('no label claims a performance or celebrates (%s)', async (_name, state) => {
    await renderReady(state);
    await screen.findByTestId(`hearing-state-${ID}`);
    const text = screen.getByRole('region', { name: 'Hearing' }).textContent ?? '';
    expect(text).not.toMatch(/playing (the )?violin/i);
    expect(text).not.toMatch(/great|well done|congrat|nice/i);
  });
});

describe('formatLocalTime', () => {
  const pad = (n: number): string => String(n).padStart(2, '0');
  const local = (iso: string): { date: string; time: string } => {
    const d = new Date(iso);
    return { date: `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`, time: `${pad(d.getHours())}:${pad(d.getMinutes())}` };
  };

  it('shows the local time alone when it is the same local day', () => {
    const when = '2026-12-01T18:00:05Z';
    const sameDay = new Date(new Date(when).getTime() + 60_000);
    if (sameDay.toDateString() !== new Date(when).toDateString()) return;
    expect(formatLocalTime(when, sameDay)).toBe(local(when).time);
  });

  it('adds the local date when it is not today', () => {
    const when = '2026-12-01T18:00:05Z';
    const { date, time } = local(when);
    expect(formatLocalTime(when, new Date('2026-12-04T12:00:00Z'))).toBe(`${date} ${time}`);
    expect(formatLocalTime(when, new Date('2027-12-01T12:00:00Z'))).toBe(`${date} ${time}`);
  });

  it('is null for text that is not a time', () => {
    expect(formatLocalTime('not a time')).toBeNull();
    expect(formatLocalTime('')).toBeNull();
  });
});
