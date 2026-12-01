/**
 * AD-1378 (#1935) S2-H: useLessonsStore, the lesson status and its two events. Every route is mocked through
 * the route helper, which fails the test on a request it has no route for.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  clone,
  frame,
  installRoutes,
  installSnapshot,
  SNAPSHOT_ROUTES,
  uninstallRoutes,
  type InstalledRoutes,
  type RouteSpec,
} from '../../__tests__/helpers/ad1378Routes';
import { lessonFixtures as lf } from '../../__tests__/helpers/ad1378LessonFixtures';
import { applyLessonEvent, LESSON_READ_TIMEOUT_MS, resetLessonsStoreForTests, useLessonsStore } from '../useLessonsStore';
import { useStore } from '../useStore';
import type { LessonSnapshot } from '../../components/profile/lessons/lessonsApi';

const STATUS = 'GET /api/lessons/status';
let routes: InstalledRoutes | undefined;

const store = () => useLessonsStore.getState();

function deferred<T>(): { promise: Promise<T>; resolve: (value: T) => void } {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((r) => { resolve = r; });
  return { promise, resolve };
}

function closedStatus() {
  const status = clone(lf.lessonsStatusOpen);
  Object.assign(status.lesson, { status: 'closed', state: 'closed', ended_by: 'captain' });
  return status;
}

beforeEach(() => {
  resetLessonsStoreForTests();
});

afterEach(() => {
  uninstallRoutes(routes);
  routes = undefined;
  vi.useRealTimers();
  resetLessonsStoreForTests();
});

describe('what a read of GET /api/lessons/status gives', () => {
  it('load_ready_from_get', async () => {
    routes = installRoutes({ [STATUS]: { body: lf.lessonsStatusOpen } });
    await store().load();
    expect(store().status).toBe('ready');
    expect(store().enabled).toBe(true);
    expect(store().agents.map((agent) => agent.agent_id)).toEqual(['counselor-0']);
    expect(store().timelineId).toBe('tl-current-0001');
    expect(store().lesson?.lesson_id).toBe('lesson-0004');
    expect(store().stale).toBe(false);
  });

  it('status_404_is_unavailable', async () => {
    routes = installRoutes({ [STATUS]: { status: 404, body: { detail: 'Not Found' } } });
    await store().load();
    expect(store().status).toBe('unavailable');
    expect(store().enabled).toBe(false);
    expect(store().agents).toEqual([]);
    expect(store().lesson).toBeNull();
  });

  it('a_503_lessons_unavailable_is_unavailable_and_clears_what_was_shown', async () => {
    routes = installRoutes({ [STATUS]: [{ body: lf.lessonsStatusOpen }, { status: 503, body: { detail: 'lessons_unavailable' } }] });
    await store().load();
    expect(store().enabled).toBe(true);
    await store().load();
    expect(store().status).toBe('unavailable');
    expect(store().enabled).toBe(false);
    expect(store().agents).toEqual([]);
    expect(store().lesson).toBeNull();
  });

  it('a_503_with_another_code_is_an_error_that_keeps_the_last_state', async () => {
    routes = installRoutes({ [STATUS]: [{ body: lf.lessonsStatus }, { status: 503, body: { detail: 'something_else' } }] });
    await store().load();
    await store().load();
    expect(store().status).toBe('ready');
    expect(store().stale).toBe(true);
    expect(store().enabled).toBe(true);
  });

  it('invalid_body_is_not_understood', async () => {
    routes = installRoutes({ [STATUS]: [{ body: lf.lessonsStatus }, { body: { enabled: 'yes', agents: [] } }] });
    await store().load();
    await store().load();
    expect(store().status).toBe('ready');
    expect(store().stale).toBe(true);
    expect(store().notUnderstood).toBe(true);
    expect(store().enabled).toBe(true);
  });

  it('a_first_read_that_fails_is_an_error', async () => {
    routes = installRoutes({ [STATUS]: { status: 500, body: { detail: 'boom' } } });
    await store().load();
    expect(store().status).toBe('error');
    expect(store().stale).toBe(true);
    expect(store().notUnderstood).toBe(false);
  });

  it('load_network_error_keeps_last_state_stale', async () => {
    routes = installRoutes({ [STATUS]: { body: lf.lessonsStatusOpen } });
    await store().load();
    vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new TypeError('Failed to fetch'))));
    await store().load();
    expect(store().status).toBe('ready');
    expect(store().stale).toBe(true);
    expect(store().lesson?.lesson_id).toBe('lesson-0004');
  });

  it('a_hung_read_counts_as_an_error_after_the_timeout', async () => {
    vi.useFakeTimers();
    routes = installRoutes({ [STATUS]: () => new Promise<RouteSpec>(() => {}) });
    const loading = store().load();
    await vi.advanceTimersByTimeAsync(LESSON_READ_TIMEOUT_MS);
    await loading;
    expect(store().status).toBe('error');
    expect(store().stale).toBe(true);
  });

  it('a_lesson_that_closed_stays_shown_as_closed_until_another_opens', async () => {
    routes = installRoutes({ [STATUS]: [{ body: closedStatus() }, { body: lf.lessonsStatus }, { body: lf.lessonsStatusOpen }] });
    await store().load();
    expect(store().lesson?.status).toBe('closed');
    await store().load();
    expect(store().lesson?.status).toBe('closed');
    expect(store().lesson?.lesson_id).toBe('lesson-0004');
    await store().load();
    expect(store().lesson?.status).toBe('open');
  });
});

describe('the two lesson events', () => {
  it('lesson_changed_applies_then_reloads', async () => {
    routes = installRoutes({ [STATUS]: [{ body: lf.lessonsStatus }, { body: lf.lessonsStatusOpen }] });
    await store().load();
    expect(store().lesson).toBeNull();
    applyLessonEvent('lesson_changed', clone(lf.eventLessonChanged));
    // At once, from the payload: the fields the event has.
    expect(store().lesson).toMatchObject({ lesson_id: 'lesson-0004', state: 'awaiting_attempt', round: 1, status: 'open' });
    expect(store().lesson?.phrase_label).toBeUndefined();
    // Then the read brings the fields it lacks.
    await vi.waitFor(() => expect(store().lesson?.phrase_label).toBe('Ode to Joy, bars 1-4'));
    expect(store().lesson?.last_measured?.stats.note_errors).toBe(3);
    expect(routes.callsTo(STATUS)).toHaveLength(2);
  });

  it('lesson_changed_keeps_the_fields_it_lacks_for_the_same_lesson', async () => {
    routes = installRoutes({ [STATUS]: { body: lf.lessonsStatusOpen } });
    await store().load();
    applyLessonEvent('lesson_changed', { ...clone(lf.eventLessonChanged), state: 'awaiting_retry', round: 2 });
    expect(store().lesson).toMatchObject({ state: 'awaiting_retry', round: 2, phrase_label: 'Ode to Joy, bars 1-4' });
    expect(store().lesson?.last_measured?.beat).toBe('attempt');
    await vi.waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
  });

  it('new_lesson_id_replaces_snapshot', async () => {
    routes = installRoutes({ [STATUS]: { body: lf.lessonsStatusOpen } });
    await store().load();
    expect(store().lesson?.phrase_label).toBe('Ode to Joy, bars 1-4');
    applyLessonEvent('lesson_changed', { ...clone(lf.eventLessonChanged), lesson_id: 'lesson-0005', phrase_key: 'scale-in-d' });
    expect(store().lesson?.lesson_id).toBe('lesson-0005');
    expect(store().lesson?.phrase_key).toBe('scale-in-d');
    expect(store().lesson?.phrase_label).toBeUndefined();
    expect(store().lesson?.last_measured).toBeUndefined();
    await vi.waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
  });

  it('a_closed_event_keeps_the_lesson_shown_as_closed', async () => {
    routes = installRoutes({ [STATUS]: [{ body: lf.lessonsStatusOpen }, { body: lf.lessonsStatus }] });
    await store().load();
    applyLessonEvent('lesson_changed', { ...clone(lf.eventLessonChanged), status: 'closed', state: 'closed', ended_by: 'captain' });
    await vi.waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
    await vi.waitFor(() => expect(store().stale).toBe(false));
    // The reload answers "no open lesson", and the lesson that just closed is still shown, as closed.
    expect(store().lesson).toMatchObject({ lesson_id: 'lesson-0004', status: 'closed', ended_by: 'captain' });
  });

  it('recordings_removed_bumps_epoch', () => {
    routes = installRoutes({});
    expect(store().recordingsEpoch).toBe(0);
    applyLessonEvent('lesson_recordings_removed', clone(lf.eventLessonRecordingsRemoved));
    expect(store().recordingsEpoch).toBe(1);
    applyLessonEvent('lesson_recordings_removed', clone(lf.eventLessonRecordingsRemoved));
    expect(store().recordingsEpoch).toBe(2);
  });

  it('an_invalid_lesson_changed_is_ignored_and_triggers_one_load', async () => {
    routes = installRoutes({ [STATUS]: { body: lf.lessonsStatusOpen } });
    await store().load();
    const before = store().lesson;
    applyLessonEvent('lesson_changed', { lesson_id: 'lesson-0004', state: 7 });
    expect(store().lesson).toBe(before);
    await vi.waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
  });

  it('an_invalid_recordings_removed_is_ignored_and_triggers_one_load', async () => {
    routes = installRoutes({ [STATUS]: { body: lf.lessonsStatus } });
    applyLessonEvent('lesson_recordings_removed', { recording_ids: 'rec-1' });
    expect(store().recordingsEpoch).toBe(0);
    await vi.waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
    await vi.waitFor(() => expect(store().status).toBe('ready'));
  });

  it('load_overtaken_by_event_is_discarded', async () => {
    const stale = deferred<RouteSpec>();
    const reread = deferred<RouteSpec>();
    let calls = 0;
    routes = installRoutes({ [STATUS]: () => { calls += 1; return calls === 1 ? stale.promise : reread.promise; } });
    const loading = store().load();
    await vi.waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
    // An event overtakes the read that is on its way.
    applyLessonEvent('lesson_changed', clone(lf.eventLessonChanged));
    expect(store().lesson?.state).toBe('awaiting_attempt');
    // The older read answers "no lesson": the whole of it is discarded, not only its lesson (UH2-r1a, finding 3).
    stale.resolve({ body: lf.lessonsStatus });
    await vi.waitFor(() => expect(routes!.callsTo(STATUS).length).toBeGreaterThanOrEqual(2));
    expect(store().lesson?.state).toBe('awaiting_attempt');
    expect(store().enabled).toBe(false);
    expect(store().agents).toEqual([]);
    expect(store().status).toBe('unknown');
    // The read that runs again is newer than the event, and is applied.
    reread.resolve({ body: lf.lessonsStatusOpen });
    await loading;
    expect(store().lesson?.state).toBe('awaiting_model');
    expect(store().lesson?.phrase_label).toBe('Ode to Joy, bars 1-4');
    expect(store().enabled).toBe(true);
  });

  describe('a late answer changes nothing of what an event made (finding 3)', () => {
    const OTHER_AGENT = [{ agent_id: 'science-1', callsign: 'Kira', slot_id: 'science-1', hearing: 'on' }];
    const late: Array<[string, RouteSpec]> = [
      ['404', { status: 404, body: { detail: 'Not Found' } }],
      ['503 lessons_unavailable', { status: 503, body: { detail: 'lessons_unavailable' } }],
      ['an overtaken 200 with another agent list and timeline', { body: { ...clone(lf.lessonsStatus), agents: OTHER_AGENT, timeline_id: 'tl-other', enabled: false } }],
    ];

    it.each(late)('%s', async (_name, answer) => {
      const stale = deferred<RouteSpec>();
      const reread = deferred<RouteSpec>();
      let calls = 0;
      routes = installRoutes({ [STATUS]: () => { calls += 1; return calls === 1 ? stale.promise : reread.promise; } });
      useLessonsStore.setState({
        status: 'ready', enabled: true, agents: clone(lf.lessonsStatus.agents) as any, timelineId: 'tl-current-0001',
      });
      const loading = store().load();
      await vi.waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
      applyLessonEvent('lesson_changed', clone(lf.eventLessonChanged));
      stale.resolve(answer);
      await vi.waitFor(() => expect(routes!.callsTo(STATUS).length).toBeGreaterThanOrEqual(2));
      expect(store().status).toBe('ready');
      expect(store().stale).toBe(false);
      expect(store().enabled).toBe(true);
      expect(store().agents.map((agent) => agent.agent_id)).toEqual(['counselor-0']);
      expect(store().timelineId).toBe('tl-current-0001');
      expect(store().lesson?.state).toBe('awaiting_attempt');
      // The read that runs again is newer than the event: it reconciles.
      reread.resolve({ body: lf.lessonsStatusOpen });
      await loading;
      expect(store().lesson?.state).toBe('awaiting_model');
      expect(store().status).toBe('ready');
    });
  });

  it('an_answer_older_than_an_event_is_refused_and_the_status_is_read_again', async () => {
    routes = installRoutes({ [STATUS]: { body: lf.lessonsStatusOpen } });
    const issuedAt = store().stampAction();
    applyLessonEvent('lesson_changed', { ...clone(lf.eventLessonChanged), state: 'awaiting_retry' });
    await store().load();
    expect(store().lesson?.state).toBe('awaiting_model');
    const calls = routes.callsTo(STATUS).length;
    store().applySnapshot({ ...clone(lf.lessonsStart200), state: 'awaiting_phrase' } as unknown as LessonSnapshot, issuedAt);
    expect(store().lesson?.state).toBe('awaiting_model');
    await vi.waitFor(() => expect(routes!.callsTo(STATUS).length).toBeGreaterThan(calls));
  });

  it('applySnapshot_takes_the_answer_and_fences_a_read_on_its_way', async () => {
    const older = deferred<RouteSpec>();
    routes = installRoutes({ [STATUS]: () => older.promise });
    const loading = store().load();
    await vi.waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
    store().applySnapshot(clone(lf.lessonsStart200) as unknown as LessonSnapshot, store().stampAction());
    expect(store().lesson?.state).toBe('retention_check');
    // What the read that runs again answers; the older read, begun before the answer, says "no lesson".
    routes.route(STATUS, { body: lf.lessonsStatusOpen });
    older.resolve({ body: lf.lessonsStatus });
    await loading;
    expect(routes.callsTo(STATUS).length).toBeGreaterThanOrEqual(2);
    // The older read never replaced the answer: what is shown comes from the newer read.
    expect(store().lesson?.state).toBe('awaiting_model');
    expect(store().lesson?.phrase_label).toBe('Ode to Joy, bars 1-4');
  });

  describe('the timeline an open lesson names is the timeline the cache is read under (UH2-r2a, finding 4)', () => {
    const NEW = 'tl-new-crew';
    const OLD = 'tl-current-0001';
    const closedEvent = () => ({ ...clone(lf.eventLessonChanged), status: 'closed', state: 'closed', ended_by: 'captain' });
    const seed = async () => {
      routes = installRoutes({ [STATUS]: { body: lf.lessonsStatusOpen } });
      await store().load();
      expect(store().timelineId).toBe(OLD);
    };

    it('an_open_lesson_event_of_another_timeline_sets_it_even_when_the_read_fails', async () => {
      await seed();
      routes!.route(STATUS, { status: 500, body: { detail: 'temporary' } });
      applyLessonEvent('lesson_changed', { ...clone(lf.eventLessonChanged), lesson_id: 'lesson-new-crew', timeline_id: NEW });
      expect(store().timelineId).toBe(NEW);
      await vi.waitFor(() => expect(store().stale).toBe(true));
      expect(store().timelineId).toBe(NEW);
    });

    it('an_accepted_snapshot_of_an_open_lesson_of_another_timeline_sets_it', async () => {
      await seed();
      store().applySnapshot({ ...clone(lf.lessonsStart200), timeline_id: NEW } as unknown as LessonSnapshot, store().stampAction());
      expect(store().timelineId).toBe(NEW);
    });

    it('a_refused_snapshot_does_not_set_it', async () => {
      await seed();
      const issuedAt = store().stampAction();
      applyLessonEvent('lesson_changed', clone(lf.eventLessonChanged));
      store().applySnapshot({ ...clone(lf.lessonsStart200), timeline_id: NEW } as unknown as LessonSnapshot, issuedAt);
      expect(store().timelineId).toBe(OLD);
    });

    it('a_closed_lesson_of_another_timeline_never_changes_it', async () => {
      await seed();
      routes!.route(STATUS, { status: 500, body: { detail: 'temporary' } });
      applyLessonEvent('lesson_changed', { ...closedEvent(), timeline_id: NEW });
      store().applySnapshot({ ...clone(lf.lessonsStart200), status: 'closed', state: 'closed', timeline_id: NEW } as unknown as LessonSnapshot, store().stampAction());
      expect(store().lesson?.timeline_id).toBe(NEW);
      await vi.waitFor(() => expect(store().stale).toBe(true));
      expect(store().timelineId).toBe(OLD);
    });

    it('an_open_lesson_of_no_known_timeline_changes_nothing', async () => {
      await seed();
      applyLessonEvent('lesson_changed', { ...clone(lf.eventLessonChanged), timeline_id: null });
      expect(store().timelineId).toBe(OLD);
    });

    it('the_same_timeline_leaves_it_alone', async () => {
      await seed();
      const seen: Array<string | null> = [];
      const unsubscribe = useLessonsStore.subscribe((state, previous) => {
        if (state.timelineId !== previous.timelineId) seen.push(state.timelineId);
      });
      applyLessonEvent('lesson_changed', clone(lf.eventLessonChanged));
      store().applySnapshot(clone(lf.lessonsStart200) as unknown as LessonSnapshot, store().stampAction());
      unsubscribe();
      expect(seen).toEqual([]);
      expect(store().timelineId).toBe(OLD);
    });

    it('a_read_issued_before_the_event_does_not_overwrite_what_the_event_set_and_the_newer_read_wins', async () => {
      const older = deferred<RouteSpec>();
      const reread = deferred<RouteSpec>();
      let calls = 0;
      routes = installRoutes({ [STATUS]: () => { calls += 1; return calls === 1 ? older.promise : reread.promise; } });
      const loading = store().load();
      await vi.waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
      applyLessonEvent('lesson_changed', { ...clone(lf.eventLessonChanged), timeline_id: NEW });
      older.resolve({ body: lf.lessonsStatusOpen });
      await vi.waitFor(() => expect(routes!.callsTo(STATUS).length).toBeGreaterThanOrEqual(2));
      expect(store().timelineId).toBe(NEW);
      // The read issued after the event is the authority for the vessel's timeline, and it names the old one.
      reread.resolve({ body: lf.lessonsStatusOpen });
      await loading;
      expect(store().timelineId).toBe(OLD);
    });

    it('an_event_after_a_completed_read_wins_until_a_newer_read_says_otherwise', async () => {
      await seed();
      const reread = deferred<RouteSpec>();
      routes!.route(STATUS, () => reread.promise);
      applyLessonEvent('lesson_changed', { ...clone(lf.eventLessonChanged), timeline_id: NEW });
      expect(store().timelineId).toBe(NEW);
      await vi.waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
      expect(store().timelineId).toBe(NEW);
      reread.resolve({ body: { ...clone(lf.lessonsStatusOpen), timeline_id: 'tl-newer-0003' } });
      await vi.waitFor(() => expect(store().timelineId).toBe('tl-newer-0003'));
    });
  });

  it('useStore_delegates_lesson_events', async () => {
    routes = installRoutes({ [STATUS]: { body: lf.lessonsStatusOpen }, ...SNAPSHOT_ROUTES });
    installSnapshot();
    useStore.getState().handleEvent(frame('lesson_changed', clone(lf.eventLessonChanged), 1));
    expect(store().lesson?.lesson_id).toBe('lesson-0004');
    expect(store().lesson?.state).toBe('awaiting_attempt');
    useStore.getState().handleEvent(frame('lesson_recordings_removed', clone(lf.eventLessonRecordingsRemoved), 2));
    expect(store().recordingsEpoch).toBe(1);
    await vi.waitFor(() => expect(routes!.callsTo(STATUS).length).toBeGreaterThanOrEqual(1));
    await vi.waitFor(() => expect(store().status).toBe('ready'));
  });
});
