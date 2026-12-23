/**
 * AD-1378 (#1935) S1-H: the hearing store. Every GET and POST goes through the route helper, which
 * fails the test on a request it has no route for.
 */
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
} from '../../__tests__/helpers/ad1378Routes';
import {
  applyHearingEvent,
  HEARING_READ_TIMEOUT_MS,
  resetHearingStoreForTests,
  useHearingStore,
} from '../useHearingStore';
import { useStore } from '../useStore';

const ID = 'counselor-0';
const STATE = 'GET /api/hearing/state';
const MUTE = `POST /api/hearing/${ID}/mute`;
const UNMUTE = `POST /api/hearing/${ID}/unmute`;

let routes: InstalledRoutes | undefined;

const store = () => useHearingStore.getState();
const agent = () => store().agents[ID];

/** UH-F24 (#1990): every answer a case holds back, so the file's afterEach can release one an assertion failure left
 *  held. A release rejects the answer; one already resolved stays resolved. */
const heldAnswers: Array<(reason: Error) => void> = [];

function deferred<T>(): { promise: Promise<T>; resolve: (value: T) => void } {
  let resolve!: (value: T) => void;
  let reject!: (reason: Error) => void;
  const promise = new Promise<T>((r, j) => { resolve = r; reject = j; });
  promise.catch(() => undefined); // an answer no request took is released without an unhandled rejection
  heldAnswers.push(reject);
  return { promise, resolve };
}

function releaseHeldAnswers(): void {
  for (const release of heldAnswers.splice(0)) release(new Error('UH-F24: released by the cleanup'));
}

function mutedState(changedAt: string | null = '2026-12-01T18:00:05Z', durable = true) {
  const state = clone(fixtures.hearingState);
  Object.assign(state.agents[0], { hearing: 'muted', muted: true, mute_changed_at: changedAt, mute_durable: durable });
  return state;
}

const NOT_DURABLE = 'Muted until the next restart: the mute was not saved.';
const UNMUTE_NOT_SAVED = 'Still muted: the unmute was not saved.';
const UNMUTE_NO_PROFILE = 'Still muted: there is no profile to save the unmute in.';
const UNREACHABLE = 'Could not reach the vessel. The state shown is the last one it reported.';

async function settle(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

beforeEach(() => {
  resetHearingStoreForTests();
});

afterEach(() => {
  try {
    uninstallRoutes(routes);
  } finally {
    routes = undefined;
    vi.useRealTimers();
    useStore.setState({ liveGeneration: null, liveSequence: 0, liveRepairEpoch: 0 });
    resetHearingStoreForTests();
    // After the reset, so the store's epoch fences whatever a released answer ends.
    releaseHeldAnswers();
  }
});

describe('useHearingStore reads', () => {
  it('load_ready_from_get', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState } });
    await store().load();
    expect(store().status).toBe('ready');
    expect(store().stale).toBe(false);
    expect(agent()).toEqual({ ...fixtures.hearingState.agents[0], muteKnown: true });
    expect(store().input).toEqual(fixtures.hearingState.input);
    expect(store().inputProblem).toBeNull();
    expect(routes.callsTo(STATE)).toHaveLength(1);
  });

  it('load_reads_the_missing_profile_state', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingStateMutedMissing } });
    await store().load();
    expect(store().status).toBe('ready');
    expect(agent().problem).toBe('profile_missing');
    expect(agent().muted).toBe(true);
    expect(store().input).toBeNull();
    expect(store().inputProblem).toBe('profile not found');
  });

  it('load_404_is_unavailable', async () => {
    routes = installRoutes({ [STATE]: { status: 404, body: { detail: 'Not Found' } } });
    await store().load();
    expect(store().status).toBe('unavailable');
    expect(store().agents).toEqual({});
  });

  it('load_503_hearing_unavailable_is_unavailable', async () => {
    routes = installRoutes({ [STATE]: [{ body: fixtures.hearingState }, { status: 503, body: fixtures.hearingUnavailable503 }] });
    await store().load();
    expect(store().status).toBe('ready');
    await store().load();
    expect(store().status).toBe('unavailable');
    expect(store().agents).toEqual({});
    expect(store().input).toBeNull();
  });

  it('a_503_with_another_code_is_an_error', async () => {
    routes = installRoutes({ [STATE]: { status: 503, body: { detail: 'starting' } } });
    await store().load();
    expect(store().status).toBe('error');
    expect(store().stale).toBe(true);
    expect(store().notUnderstood).toBe(false);
  });

  it('load_network_error_keeps_last_state_stale', async () => {
    let calls = 0;
    routes = installRoutes({
      [STATE]: () => {
        calls += 1;
        if (calls === 1) return { body: fixtures.hearingState };
        throw new Error('network down');
      },
    });
    await store().load();
    const before = agent();
    await store().load();
    expect(store().status).toBe('ready');
    expect(store().stale).toBe(true);
    expect(agent()).toEqual(before);
    await store().load();
    expect(store().stale).toBe(true);
  });

  it('a_failed_first_read_is_an_error_with_nothing_shown', async () => {
    routes = installRoutes({ [STATE]: () => { throw new Error('network down'); } });
    await store().load();
    expect(store().status).toBe('error');
    expect(store().stale).toBe(true);
    expect(store().agents).toEqual({});
    expect(store().notUnderstood).toBe(false);
  });

  it('a_failed_read_does_not_turn_unavailable_into_an_error', async () => {
    let calls = 0;
    routes = installRoutes({
      [STATE]: () => {
        calls += 1;
        if (calls === 1) return { status: 503, body: fixtures.hearingUnavailable503 };
        throw new Error('network down');
      },
    });
    await store().load();
    await store().load();
    expect(store().status).toBe('unavailable');
  });

  it('a_good_read_after_a_failure_clears_stale', async () => {
    let calls = 0;
    routes = installRoutes({
      [STATE]: () => {
        calls += 1;
        if (calls === 1) return { body: fixtures.hearingState };
        if (calls === 2) throw new Error('network down');
        return { body: fixtures.hearingState };
      },
    });
    await store().load();
    await store().load();
    expect(store().stale).toBe(true);
    await store().load();
    expect(store().stale).toBe(false);
    expect(store().notUnderstood).toBe(false);
  });

  it('invalid_body_is_not_understood', async () => {
    routes = installRoutes({
      [STATE]: [
        { body: { agents: [{ agent_id: ID }], input: null } },
        { body: fixtures.hearingState },
        { text: '<html>not json</html>' },
      ],
    });
    await store().load();
    expect(store().status).toBe('error');
    expect(store().stale).toBe(true);
    expect(store().notUnderstood).toBe(true);
    expect(store().agents).toEqual({});
    await store().load();
    expect(store().status).toBe('ready');
    expect(store().notUnderstood).toBe(false);
    await store().load();
    expect(store().status).toBe('ready');
    expect(store().stale).toBe(true);
    expect(store().notUnderstood).toBe(true);
    expect(agent().callsign).toBe('Ezri');
  });

  it('load_shares_the_read_in_flight_and_runs_once_more_after', async () => {
    const first = deferred<RouteSpec>();
    let calls = 0;
    routes = installRoutes({
      [STATE]: () => {
        calls += 1;
        return calls === 1 ? first.promise : { body: fixtures.hearingState };
      },
    });
    const one = store().load();
    const two = store().load();
    const three = store().load();
    await settle();
    expect(routes.callsTo(STATE)).toHaveLength(1);
    first.resolve({ body: fixtures.hearingState });
    await Promise.all([one, two, three]);
    expect(routes.callsTo(STATE)).toHaveLength(2);
  });

  it('a_hung_read_counts_as_an_error_after_the_timeout', async () => {
    vi.useFakeTimers();
    routes = installRoutes({ [STATE]: () => deferred<RouteSpec>().promise });
    const loading = store().load();
    await vi.advanceTimersByTimeAsync(HEARING_READ_TIMEOUT_MS - 1);
    expect(store().status).toBe('unknown');
    await vi.advanceTimersByTimeAsync(1);
    await loading;
    expect(store().status).toBe('error');
    expect(store().stale).toBe(true);
  });

  it('an_aborted_signal_ends_the_read_as_an_error', async () => {
    routes = installRoutes({ [STATE]: () => deferred<RouteSpec>().promise });
    const controller = new AbortController();
    const loading = store().load(controller.signal);
    await settle();
    controller.abort();
    await loading;
    expect(store().status).toBe('error');
  });

  it('F24-S1 releaseHeldAnswers ends a read the reset left held, and the read it ends changes nothing', async () => {
    // F24-S1: a read is held when the case would end; the reset alone does not end it (its epoch only fences state).
    const held = deferred<RouteSpec>();
    deferred<RouteSpec>(); // taken by no request: its release must not be an unhandled rejection
    routes = installRoutes({ [STATE]: () => held.promise });
    let settled = false;
    const loading = store().load().then(() => { settled = true; });
    try {
      expect(routes.callsTo(STATE)).toHaveLength(1);
      resetHearingStoreForTests();
      await settle();
      expect(settled).toBe(false);
      releaseHeldAnswers();
      await vi.waitFor(() => expect(settled).toBe(true));
      expect(store().status).toBe('unknown');
      expect(routes.callsTo(STATE)).toHaveLength(1);
    } finally {
      // The case ends its own read whatever failed (on the base, the missing helper). An answer released above is
      // already rejected, and resolving it changes nothing.
      held.resolve({ body: fixtures.hearingState });
      await loading;
    }
  });
});

describe('useHearingStore events', () => {
  beforeEach(async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState }, ...SNAPSHOT_ROUTES });
    await store().load();
  });

  it('mute_changed_event_updates_state', () => {
    useHearingStore.setState({ notice: { [ID]: 'Still muted: the unmute was not saved.' } });
    applyHearingEvent('hearing_mute_changed', clone(fixtures.eventHearingMuteChanged));
    expect(agent().muted).toBe(true);
    expect(agent().hearing).toBe('muted');
    expect(agent().mute_changed_at).toBe('2026-12-01T18:00:05Z');
    expect(agent().mute_durable).toBe(true);
    expect(store().notice[ID]).toBeNull();
    applyHearingEvent('hearing_mute_changed', { ...clone(fixtures.eventHearingMuteChanged), muted: false, durable: false });
    expect(agent().muted).toBe(false);
    expect(agent().hearing).toBe('on');
    expect(agent().mute_durable).toBe(false);
    expect(routes!.callsTo(STATE)).toHaveLength(1);
  });

  it('listening_event_sets_and_clears_the_listen', () => {
    applyHearingEvent('hearing_listening_changed', clone(fixtures.eventHearingListeningOn));
    expect(agent().listening).toBe(true);
    expect(agent().listen_id).toBe('listen-1');
    expect(agent().listen_started_at).toBe('2026-12-01T18:00:00Z');
    expect(agent().listen_input_label).toBe('Analog (3+4) (RME Babyface Pro)');
    applyHearingEvent('hearing_listening_changed', clone(fixtures.eventHearingListeningOff));
    expect(agent().listening).toBe(false);
    expect(agent().listen_id).toBeNull();
    expect(agent().listen_started_at).toBeNull();
    expect(agent().listen_input_label).toBeNull();
  });

  it('listening_false_for_older_listen_is_ignored', () => {
    applyHearingEvent('hearing_listening_changed', clone(fixtures.eventHearingListeningOn));
    applyHearingEvent('hearing_listening_changed', { ...clone(fixtures.eventHearingListeningOn), listen_id: 'listen-2' });
    expect(agent().listen_id).toBe('listen-2');
    applyHearingEvent('hearing_listening_changed', clone(fixtures.eventHearingListeningOff));
    expect(agent().listening).toBe(true);
    expect(agent().listen_id).toBe('listen-2');
    applyHearingEvent('hearing_listening_changed', { ...clone(fixtures.eventHearingListeningOff), listen_id: 'listen-2' });
    expect(agent().listening).toBe(false);
  });

  it('listening_false_with_no_stored_listen_is_harmless', () => {
    applyHearingEvent('hearing_listening_changed', clone(fixtures.eventHearingListeningOff));
    expect(agent().listening).toBe(false);
    expect(agent().listen_id).toBeNull();
  });

  it('event_for_unknown_agent_loads', async () => {
    resetHearingStoreForTests();
    routes!.route(STATE, { body: mutedState() });
    applyHearingEvent('hearing_mute_changed', clone(fixtures.eventHearingMuteChanged));
    expect(agent().callsign).toBe('');
    expect(agent().muted).toBe(true);
    await vi.waitFor(() => expect(store().status).toBe('ready'));
    expect(agent().callsign).toBe('Ezri');
    expect(routes!.callsTo(STATE)).toHaveLength(2);
  });

  it('a_listening_event_for_an_unseen_agent_invents_no_mute_state', async () => {
    resetHearingStoreForTests();
    const get = deferred<RouteSpec>();
    routes!.route(STATE, () => get.promise);
    applyHearingEvent('hearing_listening_changed', clone(fixtures.eventHearingListeningOn));
    expect(agent().listening).toBe(true);
    expect(agent().muteKnown).toBe(false);
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
    expect(agent().muteKnown).toBe(false);
    get.resolve({ body: fixtures.hearingStateListening });
    await vi.waitFor(() => expect(agent().muteKnown).toBe(true));
    expect(agent().callsign).toBe('Ezri');
    expect(agent().listening).toBe(true);
  });

  it('a_listening_event_keeps_what_is_known_of_the_mute_state', () => {
    applyHearingEvent('hearing_listening_changed', clone(fixtures.eventHearingListeningOn));
    expect(agent().muteKnown).toBe(true);
  });

  it('a_mute_event_for_an_unseen_agent_makes_the_mute_state_known', () => {
    resetHearingStoreForTests();
    applyHearingEvent('hearing_mute_changed', clone(fixtures.eventHearingMuteChanged));
    expect(agent().muteKnown).toBe(true);
  });

  it('a_listening_event_for_an_unknown_agent_also_loads', async () => {
    resetHearingStoreForTests();
    routes!.route(STATE, { body: fixtures.hearingStateListening });
    applyHearingEvent('hearing_listening_changed', clone(fixtures.eventHearingListeningOn));
    expect(agent().listening).toBe(true);
    await vi.waitFor(() => expect(agent().callsign).toBe('Ezri'));
    expect(agent().listening).toBe(true);
  });

  it.each([
    ['hearing_mute_changed', { agent_id: ID, muted: 'yes', changed_at: '2026-12-01T18:00:05Z', durable: true }],
    ['hearing_mute_changed', { agent_id: ID }],
    ['hearing_listening_changed', { agent_id: ID, listen_id: 'listen-1', listening: true }],
    ['hearing_listening_changed', {}],
  ])('invalid_event_triggers_load (%s %j)', async (type, data) => {
    const before = agent();
    applyHearingEvent(type, data);
    expect(agent()).toEqual(before);
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
  });

  it('useStore_handleEvent_delegates_hearing_events', () => {
    installSnapshot();
    useStore.getState().handleEvent(frame('hearing_mute_changed', clone(fixtures.eventHearingMuteChanged), 1));
    expect(agent().muted).toBe(true);
    useStore.getState().handleEvent(frame('hearing_listening_changed', clone(fixtures.eventHearingListeningOn), 2));
    expect(agent().listening).toBe(true);
    expect(agent().listen_id).toBe('listen-1');
  });
});

describe('useHearingStore reads against events (issue #1375 fence)', () => {
  it('load_overtaken_by_event_keeps_event_state_and_rereads', async () => {
    const stale = deferred<RouteSpec>();
    const reread = deferred<RouteSpec>();
    let calls = 0;
    routes = installRoutes({
      [STATE]: () => {
        calls += 1;
        if (calls === 1) return { body: fixtures.hearingState };
        return calls === 2 ? stale.promise : reread.promise;
      },
    });
    await store().load();
    const loading = store().load();
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
    // The event overtakes the read that is already on its way.
    applyHearingEvent('hearing_mute_changed', clone(fixtures.eventHearingMuteChanged));
    stale.resolve({ body: fixtures.hearingState });
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(3));
    expect(agent().muted).toBe(true);
    expect(agent().mute_changed_at).toBe('2026-12-01T18:00:05Z');
    reread.resolve({ body: mutedState('2026-12-01T18:00:09Z') });
    await loading;
    expect(routes.callsTo(STATE)).toHaveLength(3);
    expect(agent().muted).toBe(true);
    expect(agent().mute_changed_at).toBe('2026-12-01T18:00:09Z');
  });

  it('the_reread_runs_once_even_when_it_is_overtaken_too', async () => {
    const stale = deferred<RouteSpec>();
    const reread = deferred<RouteSpec>();
    let calls = 0;
    routes = installRoutes({
      [STATE]: () => {
        calls += 1;
        if (calls === 1) return { body: fixtures.hearingState };
        return calls === 2 ? stale.promise : reread.promise;
      },
    });
    await store().load();
    const loading = store().load();
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
    applyHearingEvent('hearing_mute_changed', clone(fixtures.eventHearingMuteChanged));
    stale.resolve({ body: fixtures.hearingState });
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(3));
    applyHearingEvent('hearing_mute_changed', { ...clone(fixtures.eventHearingMuteChanged), muted: false, changed_at: '2026-12-01T18:00:07Z' });
    reread.resolve({ body: mutedState() });
    await loading;
    expect(routes.callsTo(STATE)).toHaveLength(3);
    expect(agent().muted).toBe(false);
    expect(agent().mute_changed_at).toBe('2026-12-01T18:00:07Z');
  });

  it('a_read_issued_after_the_event_replaces_the_event_state', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState } });
    await store().load();
    applyHearingEvent('hearing_mute_changed', clone(fixtures.eventHearingMuteChanged));
    expect(agent().muted).toBe(true);
    await store().load();
    expect(agent().muted).toBe(false);
  });

  it('an_unavailable_read_overtaken_by_a_listening_event_keeps_it_and_rereads', async () => {
    const stale = deferred<RouteSpec>();
    const reread = deferred<RouteSpec>();
    let calls = 0;
    routes = installRoutes({
      [STATE]: () => {
        calls += 1;
        if (calls === 1) return { body: fixtures.hearingState };
        return calls === 2 ? stale.promise : reread.promise;
      },
    });
    await store().load();
    const loading = store().load();
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
    applyHearingEvent('hearing_listening_changed', clone(fixtures.eventHearingListeningOn));
    stale.resolve({ status: 503, body: fixtures.hearingUnavailable503 });
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(3));
    expect(store().status).toBe('ready');
    expect(agent().listening).toBe(true);
    expect(agent().listen_id).toBe('listen-1');
    reread.resolve({ status: 503, body: fixtures.hearingUnavailable503 });
    await loading;
    expect(routes.callsTo(STATE)).toHaveLength(3);
    expect(store().status).toBe('unavailable');
    expect(store().agents).toEqual({});
  });

  it('an_unavailable_read_no_event_overtook_still_clears_the_agents_and_notices', async () => {
    routes = installRoutes({ [STATE]: [{ body: fixtures.hearingState }, { status: 404, body: { detail: 'Not Found' } }] });
    await store().load();
    useHearingStore.setState({ notice: { [ID]: UNREACHABLE } });
    await store().load();
    expect(routes.callsTo(STATE)).toHaveLength(2);
    expect(store().status).toBe('unavailable');
    expect(store().agents).toEqual({});
    expect(store().notice).toEqual({});
  });

  it('an_agent_the_vessel_stops_listing_is_dropped_by_a_later_read', async () => {
    routes = installRoutes({ [STATE]: [{ body: fixtures.hearingState }, { body: { agents: [], input: null } }] });
    await store().load();
    expect(agent()).toBeDefined();
    await store().load();
    expect(store().status).toBe('ready');
    expect(store().agents).toEqual({});
  });

  it('F3-S1 an_event_for_an_agent_the_read_does_not_list_survives_that_read', async () => {
    // F3-S1: the read lists counselor-0 only; the event names science-1 after that read was issued.
    expect(fixtures.hearingState.agents.map((entry) => entry.agent_id)).toEqual([ID]);
    const held = deferred<RouteSpec>();
    const reread = deferred<RouteSpec>();
    let calls = 0;
    routes = installRoutes({ [STATE]: () => { calls += 1; return calls === 1 ? held.promise : reread.promise; } });
    const loading = store().load();
    await vi.waitFor(() => expect(calls).toBe(1));
    applyHearingEvent('hearing_mute_changed', { ...clone(fixtures.eventHearingMuteChanged), agent_id: 'science-1' });
    held.resolve({ body: fixtures.hearingState });
    await vi.waitFor(() => expect(calls).toBe(2));
    expect(store().agents['science-1']?.muted).toBe(true);
    expect(agent().callsign).toBe('Ezri');
    reread.resolve({ body: fixtures.hearingState });
    await loading;
    expect(store().agents['science-1']).toBeUndefined();
    expect(agent().callsign).toBe('Ezri');
  });
});

describe('useHearingStore mute actions', () => {
  beforeEach(async () => {
    routes = installRoutes({
      [STATE]: { body: fixtures.hearingState },
      [MUTE]: { body: fixtures.hearingMute200 },
      [UNMUTE]: { body: fixtures.hearingUnmute200 },
    });
    await store().load();
  });

  it('mute_state_changes_only_on_server_answer', async () => {
    const answer = deferred<RouteSpec>();
    routes!.route(MUTE, () => answer.promise);
    routes!.route(STATE, { body: mutedState() });
    const pending = store().mute(ID);
    await vi.waitFor(() => expect(routes!.callsTo(MUTE)).toHaveLength(1));
    expect(agent().muted).toBe(false);
    expect(agent().hearing).toBe('on');
    expect(store().pending[ID]).toBe(true);
    answer.resolve({ body: fixtures.hearingMute200 });
    await pending;
    expect(agent().muted).toBe(true);
    expect(agent().hearing).toBe('muted');
    expect(store().pending[ID]).toBe(false);
  });

  it('mute_200_applies_answer_then_reloads', async () => {
    const reload = deferred<RouteSpec>();
    routes!.route(STATE, () => reload.promise);
    const done = store().mute(ID);
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
    expect(routes!.calls.map((call) => call.method)).toEqual(['GET', 'POST', 'GET']);
    expect(agent().muted).toBe(true);
    expect(agent().mute_changed_at).toBe('2026-12-01T18:00:05Z');
    expect(agent().mute_durable).toBe(true);
    reload.resolve({ body: mutedState('2026-12-01T18:00:09Z') });
    await done;
    expect(agent().mute_changed_at).toBe('2026-12-01T18:00:09Z');
    expect(routes!.calls[1].body).toBeUndefined();
  });

  it('unmute_posts_the_unmute_route_and_applies_the_answer', async () => {
    useHearingStore.setState({ agents: { [ID]: { ...agent(), muted: true, hearing: 'muted' } } });
    await store().unmute(ID);
    expect(routes!.callsTo(UNMUTE)).toHaveLength(1);
    expect(routes!.callsTo(MUTE)).toHaveLength(0);
    expect(agent().muted).toBe(false);
    expect(agent().hearing).toBe('on');
  });

  it('the_agent_id_is_encoded_in_the_route', async () => {
    routes!.route('POST /api/hearing/crew%2Fone%20x/mute', { body: { ...fixtures.hearingMute200, agent_id: 'crew/one x' } });
    await store().mute('crew/one x');
    expect(routes!.callsTo('POST /api/hearing/crew%2Fone%20x/mute')).toHaveLength(1);
  });

  it('a_mute_answer_is_not_overwritten_by_an_older_read', async () => {
    const olderRead = deferred<RouteSpec>();
    const reread = deferred<RouteSpec>();
    let reads = 1;
    routes!.route(STATE, () => {
      reads += 1;
      return reads === 2 ? olderRead.promise : reread.promise;
    });
    const reading = store().load();
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
    const muting = store().mute(ID);
    await vi.waitFor(() => expect(agent().muted).toBe(true));
    // The read that began before the answer arrives with the state from before it.
    olderRead.resolve({ body: fixtures.hearingState });
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(3));
    expect(agent().muted).toBe(true);
    reread.resolve({ body: mutedState() });
    await Promise.all([reading, muting]);
    expect(agent().muted).toBe(true);
  });

  it('a_read_begun_while_the_post_was_in_flight_does_not_overwrite_its_answer', async () => {
    const answer = deferred<RouteSpec>();
    const olderRead = deferred<RouteSpec>();
    const reread = deferred<RouteSpec>();
    let reads = 1;
    routes!.route(MUTE, () => answer.promise);
    routes!.route(STATE, () => {
      reads += 1;
      return reads === 2 ? olderRead.promise : reread.promise;
    });
    const muting = store().mute(ID);
    await vi.waitFor(() => expect(routes!.callsTo(MUTE)).toHaveLength(1));
    const reading = store().load();
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
    answer.resolve({ body: fixtures.hearingMute200 });
    await vi.waitFor(() => expect(agent().muted).toBe(true));
    // The read began after the POST was issued and ends after its answer, with the state from before it.
    olderRead.resolve({ body: fixtures.hearingState });
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(3));
    expect(agent().muted).toBe(true);
    reread.resolve({ body: mutedState() });
    await Promise.all([reading, muting]);
    expect(agent().muted).toBe(true);
  });

  it.each([
    ['mute', MUTE, 503, fixtures.hearingMute503NotDurable, NOT_DURABLE, mutedState('2026-12-01T18:00:05Z', false)],
    ['unmute', UNMUTE, 503, fixtures.hearingUnmute503WriteFailed, UNMUTE_NOT_SAVED, mutedState()],
    ['unmute', UNMUTE, 404, fixtures.hearingUnmute404Profile, UNMUTE_NO_PROFILE, fixtures.hearingStateMutedMissing],
    ['mute', MUTE, 404, fixtures.hearingUnmute404Profile, 'The vessel refused: profile_not_found.', fixtures.hearingState],
    ['mute', MUTE, 503, fixtures.hearingUnmute503WriteFailed, 'The vessel refused: mute_store_write_failed.', fixtures.hearingState],
    ['unmute', UNMUTE, 503, fixtures.hearingMute503NotDurable, 'The vessel refused: mute_not_durable.', fixtures.hearingState],
    ['mute', MUTE, 422, { detail: 'not_enabled_for_agent' }, 'The vessel refused: not_enabled_for_agent.', fixtures.hearingState],
    ['unmute', UNMUTE, 500, { oops: true }, 'The vessel refused: 500.', fixtures.hearingState],
  ])('%s refusal %s %i gives its notice and reloads', async (action, key, status, body, text, reloaded) => {
    routes!.route(key, { status, body });
    routes!.route(STATE, { body: reloaded });
    await (action === 'mute' ? store().mute(ID) : store().unmute(ID));
    expect(store().notice[ID]).toBe(text);
    expect(routes!.callsTo(STATE)).toHaveLength(2);
    expect(store().pending[ID]).toBe(false);
  });

  it('a_refused_mute_leaves_the_shown_state_to_the_reload', async () => {
    routes!.route(MUTE, { status: 503, body: fixtures.hearingMute503NotDurable });
    routes!.route(STATE, { body: mutedState('2026-12-01T18:00:05Z', false) });
    await store().mute(ID);
    expect(agent().muted).toBe(true);
    expect(store().notice[ID]).toBe(NOT_DURABLE);
  });

  it('a_503_hearing_unavailable_post_shows_no_notice_and_the_reload_hides_the_block', async () => {
    routes!.route(MUTE, { status: 503, body: fixtures.hearingUnavailable503 });
    routes!.route(STATE, { status: 503, body: fixtures.hearingUnavailable503 });
    await store().mute(ID);
    expect(store().notice[ID] ?? null).toBeNull();
    expect(store().status).toBe('unavailable');
    expect(store().agents).toEqual({});
  });

  it('a_network_failure_gives_the_unreachable_notice_and_keeps_the_state', async () => {
    routes!.route(MUTE, () => { throw new Error('network down'); });
    routes!.route(STATE, () => { throw new Error('network down'); });
    await store().mute(ID);
    expect(store().notice[ID]).toBe(UNREACHABLE);
    expect(agent().muted).toBe(false);
  });

  it('a_200_that_is_not_a_mute_answer_is_not_understood_and_reloads', async () => {
    routes!.route(MUTE, { body: { ok: true } });
    await store().mute(ID);
    expect(store().notice[ID]).toBe("The vessel's answer was not understood.");
    expect(agent().muted).toBe(false);
    expect(routes!.callsTo(STATE)).toHaveLength(2);
  });

  it('F2-S1 an answer about another agent changes no one, shows the not-understood notice and reloads', async () => {
    // F2-S1: counselor-0 is shown unmuted; the answer says muted, about science-1.
    expect(agent().muted).toBe(false);
    expect(fixtures.hearingMute200.muted).toBe(true);
    const reload = deferred<RouteSpec>();
    routes!.route(MUTE, { body: { ...fixtures.hearingMute200, agent_id: 'science-1' } });
    routes!.route(STATE, () => reload.promise);
    const done = store().mute(ID);
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
    expect(agent().muted).toBe(false);
    expect(agent().hearing).toBe('on');
    expect(store().agents['science-1']).toBeUndefined();
    expect(store().notice[ID]).toBe("The vessel's answer was not understood.");
    expect(store().pending[ID]).toBe(false);
    reload.resolve({ body: fixtures.hearingState });
    await done;
  });

  it('a_good_answer_clears_the_previous_notice', async () => {
    routes!.route(UNMUTE, { status: 503, body: fixtures.hearingUnmute503WriteFailed });
    routes!.route(STATE, { body: mutedState() });
    await store().unmute(ID);
    expect(store().notice[ID]).toBe(UNMUTE_NOT_SAVED);
    routes!.route(UNMUTE, { body: fixtures.hearingUnmute200 });
    await store().unmute(ID);
    expect(store().notice[ID]).toBeNull();
  });

  it('a_mute_answer_older_than_a_newer_unmute_event_is_not_applied', async () => {
    const answer = deferred<RouteSpec>();
    const reload = deferred<RouteSpec>();
    routes!.route(MUTE, () => answer.promise);
    routes!.route(STATE, () => reload.promise);
    const muting = store().mute(ID);
    await vi.waitFor(() => expect(routes!.callsTo(MUTE)).toHaveLength(1));
    applyHearingEvent('hearing_mute_changed', {
      ...clone(fixtures.eventHearingMuteChanged), muted: false, changed_at: '2026-12-01T18:00:06Z',
    });
    // The answer (muted, 18:00:05Z) left the vessel before the unmute that the event reported.
    answer.resolve({ body: fixtures.hearingMute200 });
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
    expect(agent().muted).toBe(false);
    expect(agent().hearing).toBe('on');
    expect(agent().mute_changed_at).toBe('2026-12-01T18:00:06Z');
    expect(store().pending[ID]).toBe(false);
    reload.resolve({ body: clone(fixtures.hearingState) });
    await muting;
    expect(agent().muted).toBe(false);
  });

  it.each(['event_first', 'answer_first'])('a_mute_answer_and_its_equal_event_end_in_one_state (%s)', async (order) => {
    const answer = deferred<RouteSpec>();
    const reload = deferred<RouteSpec>();
    routes!.route(MUTE, () => answer.promise);
    routes!.route(STATE, () => reload.promise);
    const muting = store().mute(ID);
    await vi.waitFor(() => expect(routes!.callsTo(MUTE)).toHaveLength(1));
    const event = () => applyHearingEvent('hearing_mute_changed', clone(fixtures.eventHearingMuteChanged));
    if (order === 'event_first') event();
    answer.resolve({ body: fixtures.hearingMute200 });
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
    if (order === 'answer_first') event();
    expect(agent().muted).toBe(true);
    expect(agent().hearing).toBe('muted');
    expect(agent().mute_changed_at).toBe('2026-12-01T18:00:05Z');
    expect(agent().mute_durable).toBe(true);
    reload.resolve({ body: mutedState() });
    await muting;
    expect(agent().muted).toBe(true);
  });

  it('a_mute_answer_makes_the_mute_state_known', async () => {
    useHearingStore.setState({ agents: { [ID]: { ...agent(), muteKnown: false } } });
    const reload = deferred<RouteSpec>();
    routes!.route(STATE, () => reload.promise);
    const muting = store().mute(ID);
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
    expect(agent().muted).toBe(true);
    expect(agent().muteKnown).toBe(true);
    reload.resolve({ body: mutedState() });
    await muting;
  });

  it('a_null_changed_at_in_an_answer_is_authoritative', async () => {
    useHearingStore.setState({ agents: { [ID]: { ...agent(), muted: true, hearing: 'muted', mute_changed_at: '2026-12-01T18:00:05Z' } } });
    const reload = deferred<RouteSpec>();
    routes!.route(UNMUTE, { body: { ...clone(fixtures.hearingUnmute200), changed_at: null } });
    routes!.route(STATE, () => reload.promise);
    const unmuting = store().unmute(ID);
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
    expect(agent().muted).toBe(false);
    expect(agent().mute_changed_at).toBeNull();
    reload.resolve({ body: fixtures.hearingState });
    await unmuting;
  });

  it('the_pending_text_follows_the_request_not_the_server_state', async () => {
    const answer = deferred<RouteSpec>();
    routes!.route(MUTE, () => answer.promise);
    routes!.route(STATE, { body: mutedState() });
    const muting = store().mute(ID);
    await vi.waitFor(() => expect(routes!.callsTo(MUTE)).toHaveLength(1));
    expect(store().pendingAction[ID]).toBe('mute');
    // Its own event arrives before the POST answer: the request in flight is still a mute.
    applyHearingEvent('hearing_mute_changed', clone(fixtures.eventHearingMuteChanged));
    expect(agent().muted).toBe(true);
    expect(store().pendingAction[ID]).toBe('mute');
    answer.resolve({ body: fixtures.hearingMute200 });
    await muting;
    expect(store().pending[ID]).toBe(false);
    expect(store().pendingAction[ID]).toBeUndefined();
  });

  it('with_two_posts_in_flight_the_latest_direction_shows_until_the_last_settles', async () => {
    const first = deferred<RouteSpec>();
    const second = deferred<RouteSpec>();
    routes!.route(MUTE, () => first.promise);
    routes!.route(UNMUTE, () => second.promise);
    const one = store().mute(ID);
    await vi.waitFor(() => expect(routes!.callsTo(MUTE)).toHaveLength(1));
    const two = store().unmute(ID);
    await vi.waitFor(() => expect(routes!.callsTo(UNMUTE)).toHaveLength(1));
    expect(store().pendingAction[ID]).toBe('unmute');
    second.resolve({ body: fixtures.hearingUnmute200 });
    await two;
    expect(store().pending[ID]).toBe(true);
    expect(store().pendingAction[ID]).toBe('mute');
    first.resolve({ body: fixtures.hearingMute200 });
    await one;
    expect(store().pending[ID]).toBe(false);
    expect(store().pendingAction[ID]).toBeUndefined();
  });

  it.each([
    ['the_unmute_was_not_saved', UNMUTE_NOT_SAVED, { muted: false }, true],
    ['the_unmute_was_not_saved_and_still_muted', UNMUTE_NOT_SAVED, { muted: true }, false],
    ['no_profile_for_the_unmute', UNMUTE_NO_PROFILE, { muted: false, problem: 'profile_missing' }, true],
    ['no_profile_for_the_unmute_and_still_muted_without_a_profile', UNMUTE_NO_PROFILE, { muted: true, problem: 'profile_missing' }, false],
    ['no_profile_for_the_unmute_and_the_profile_is_back', UNMUTE_NO_PROFILE, { muted: true, problem: null }, true],
    ['the_mute_was_not_durable_but_the_agent_is_unmuted', NOT_DURABLE, { muted: false, mute_durable: false }, true],
    ['the_mute_is_now_durable', NOT_DURABLE, { muted: true, mute_durable: true }, true],
    ['the_mute_is_still_not_durable', NOT_DURABLE, { muted: true, mute_durable: false }, false],
    ['the_vessel_was_not_reached_and_a_read_answered', UNREACHABLE, { muted: false }, true],
    ['the_vessel_was_not_reached_and_a_read_answered_muted', UNREACHABLE, { muted: true }, true],
    ['a_refusal_is_no_claim_about_the_state', 'The vessel refused: 500.', { muted: false }, false],
    ['a_refusal_is_no_claim_about_the_muted_state', 'The vessel refused: 500.', { muted: true }, false],
  ])('a_notice_the_new_state_disproves_is_cleared (%s)', async (_name, text, entry, cleared) => {
    const state = clone(fixtures.hearingState);
    Object.assign(state.agents[0], entry);
    routes!.route(STATE, { body: state });
    useHearingStore.setState({ notice: { [ID]: text } });
    await store().load();
    expect(store().notice[ID] ?? null).toBe(cleared ? null : text);
  });

  it('F16-S1 a read that is still muted with another problem than a missing profile clears the no-profile notice', async () => {
    // F16-S1: the read says muted, with a problem string the store does not name.
    const state = clone(fixtures.hearingState);
    Object.assign(state.agents[0], { muted: true, problem: 'device_unplugged' });
    routes!.route(STATE, { body: state });
    useHearingStore.setState({ notice: { [ID]: UNMUTE_NO_PROFILE } });
    await store().load();
    expect(agent().muted).toBe(true);
    expect(agent().problem).toBe('device_unplugged');
    expect(store().notice[ID] ?? null).toBeNull();
  });

  it('a_read_that_failed_or_was_overtaken_disproves_no_notice', async () => {
    useHearingStore.setState({ notice: { [ID]: UNMUTE_NOT_SAVED } });
    routes!.route(STATE, () => { throw new Error('network down'); });
    await store().load();
    expect(store().notice[ID]).toBe(UNMUTE_NOT_SAVED);
    const stale = deferred<RouteSpec>();
    const reread = deferred<RouteSpec>();
    let calls = 0;
    routes!.route(STATE, () => { calls += 1; return calls === 1 ? stale.promise : reread.promise; });
    const loading = store().load();
    await vi.waitFor(() => expect(calls).toBe(1));
    applyHearingEvent('hearing_listening_changed', clone(fixtures.eventHearingListeningOn));
    stale.resolve({ body: fixtures.hearingState });
    await vi.waitFor(() => expect(calls).toBe(2));
    // The read the event overtook said unmuted, but it was not applied, so it disproves nothing.
    expect(store().notice[ID]).toBe(UNMUTE_NOT_SAVED);
    reread.resolve({ body: mutedState() });
    await loading;
    expect(store().notice[ID]).toBe(UNMUTE_NOT_SAVED);
  });

  it('concurrent_posts_keep_pending_until_the_last_answer', async () => {
    const first = deferred<RouteSpec>();
    const second = deferred<RouteSpec>();
    let calls = 0;
    routes!.route(MUTE, () => { calls += 1; return calls === 1 ? first.promise : second.promise; });
    const one = store().mute(ID);
    const two = store().mute(ID);
    await vi.waitFor(() => expect(routes!.callsTo(MUTE)).toHaveLength(2));
    expect(store().pending[ID]).toBe(true);
    first.resolve({ body: fixtures.hearingMute200 });
    await one;
    expect(store().pending[ID]).toBe(true);
    second.resolve({ body: fixtures.hearingMute200 });
    await two;
    expect(store().pending[ID]).toBe(false);
  });
});

describe('useHearingStore speech', () => {
  it('setSpeech_stores_and_clears_the_speech_state', () => {
    expect(store().speech).toBeNull();
    store().setSpeech({ label: 'Mic', channelCount: 1, armed: true, refusal: null });
    expect(store().speech).toEqual({ label: 'Mic', channelCount: 1, armed: true, refusal: null });
    store().setSpeech(null);
    expect(store().speech).toBeNull();
  });
});
