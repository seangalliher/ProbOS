/**
 * AD-1378 (#1935) HXI honest framing (the Captain's rule): nothing the hearing block or the Lessons tab shows
 * says anyone is "playing the violin". The vessel's labels are shown verbatim ("The Captain's violin" is a
 * recording of the Captain's own; the crew member is "playing a synthesizer voice"), and the UI composes no
 * performance claim of its own. Every fixture is rendered, and text, accessible names and titles are scanned.
 */
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { clone, fixtures, installRoutes, uninstallRoutes, type InstalledRoutes } from './helpers/ad1378Routes';
import { lessonFixtures as lf } from './helpers/ad1378LessonFixtures';
import HearingStatus from '../components/perception/HearingStatus';
import type { HearingAgentView } from '../components/perception/hearingApi';
import { ProfileLessonsTab } from '../components/profile/ProfileLessonsTab';
import { resetHearingStoreForTests, useHearingStore } from '../store/useHearingStore';
import { resetLessonsStoreForTests, useLessonsStore } from '../store/useLessonsStore';

vi.mock('../audio/hearingLink', () => ({ startHearingLink: vi.fn(() => () => {}) }));

const VIOLIN = /playing (the )?violin/i;
const ID = 'counselor-0';
let routes: InstalledRoutes | undefined;

/** Everything a reader or a screen reader would meet: text, accessible names, titles, alternative text. */
function everythingShown(): string {
  const attributes = Array.from(document.querySelectorAll('[aria-label], [title], [alt]'))
    .flatMap((element) => [element.getAttribute('aria-label'), element.getAttribute('title'), element.getAttribute('alt')]);
  return [document.body.textContent, ...attributes].filter((part): part is string => !!part).join('\n');
}

beforeEach(() => {
  resetHearingStoreForTests();
  resetLessonsStoreForTests();
});

afterEach(() => {
  cleanup();
  uninstallRoutes(routes);
  routes = undefined;
});

describe('no label says anyone is playing the violin', () => {
  it('no_fixture_says_it', () => {
    for (const [name, body] of Object.entries({ ...fixtures, ...lf })) {
      expect(JSON.stringify(body), name).not.toMatch(VIOLIN);
    }
  });

  it.each([
    ['hearingState', fixtures.hearingState],
    ['hearingStateMutedMissing', fixtures.hearingStateMutedMissing],
    ['hearingStateListening', fixtures.hearingStateListening],
    ['hearingStateLabelDiffers', fixtures.hearingStateLabelDiffers],
  ])('the hearing block shows %s without it', async (_name, state) => {
    routes = installRoutes({ 'GET /api/hearing/state': { body: state } });
    render(<HearingStatus />);
    await screen.findByTestId(`hearing-state-${ID}`);
    expect(everythingShown()).not.toMatch(VIOLIN);
  });

  const lessonScenarios: Array<[string, { lesson: unknown; muted: boolean; listening: boolean }]> = [
    ['no lesson', { lesson: null, muted: false, listening: false }],
    ['no lesson, muted', { lesson: null, muted: true, listening: false }],
    ...['retention_check', 'awaiting_phrase', 'awaiting_attempt', 'awaiting_model', 'awaiting_retry', 'closed'].map((state): [string, { lesson: unknown; muted: boolean; listening: boolean }] => [
      `a lesson in ${state}`, { lesson: { ...clone(lf.lessonsStatusOpen.lesson), state, status: state === 'closed' ? 'closed' : 'open' }, muted: false, listening: true },
    ]),
    ['a paused lesson', { lesson: { ...clone(lf.lessonsStatusOpen.lesson), paused: 'hearing_muted' }, muted: true, listening: false }],
  ];

  it.each(lessonScenarios)('the Lessons tab with %s shows it nowhere', async (_name, scenario) => {
    routes = installRoutes({
      'GET /api/lessons': { body: lf.lessonsList },
      'GET /api/lessons/recordings': { body: lf.lessonsRecordings },
      'GET /api/lessons/progress': (call) => ({
        body: new URL(call.url, 'http://localhost').searchParams.get('timeline') === 'all' ? lf.lessonsProgressAll : lf.lessonsProgressCurrent,
      }),
    });
    const state = clone(fixtures.hearingState);
    Object.assign(state.agents[0], { muted: scenario.muted, hearing: scenario.muted ? 'muted' : 'on', listening: scenario.listening, listen_id: scenario.listening ? 'listen-1' : null });
    useHearingStore.setState({ status: 'ready', agents: { [ID]: { ...(state.agents[0] as unknown as HearingAgentView), muteKnown: true } } });
    useLessonsStore.setState({
      status: 'ready', enabled: true, agents: clone(lf.lessonsStatus.agents) as any, timelineId: 'tl-current-0001', lesson: scenario.lesson as any,
    });
    render(<ProfileLessonsTab agentId={ID} threadId="thread-ezri-1" callsign="Ezri" />);
    await screen.findByTestId('recording-rec-0003-b');
    await screen.findByTestId('earlier-crews');
    const text = everythingShown();
    expect(text).not.toMatch(VIOLIN);
    // The check is not vacuous: the recordings, with their own labels, are what was scanned.
    expect(text).toMatch(/Ezri, playing a synthesizer voice/);
    expect(text).toMatch(/The Captain's violin/);
    if (scenario.lesson !== null) expect(text).toMatch(/, playing a synthesizer voice: lesson /);
  });

  it('the start answers and the start check show it nowhere', async () => {
    routes = installRoutes({
      'GET /api/lessons': { body: lf.lessonsList },
      'GET /api/lessons/recordings': { body: lf.lessonsRecordings },
      'GET /api/lessons/progress': { body: lf.lessonsProgressCurrent },
      'POST /api/lessons/counselor-0/start': { body: lf.lessonsStart200Amber },
    });
    useLessonsStore.setState({ status: 'ready', enabled: true, agents: clone(lf.lessonsStatus.agents) as any, lesson: null });
    render(<ProfileLessonsTab agentId={ID} threadId="thread-ezri-1" callsign="Ezri" />);
    // Started as the tab does: the amber answer opens the lesson and brings its start check.
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText('Phrase'), 'Ode to Joy, bars 1-4');
    await user.click(screen.getByRole('button', { name: 'Start lesson' }));
    const check = await screen.findByTestId('start-check');
    // The check is not vacuous: it is on screen with its finding when the scan runs.
    expect(check).toHaveAttribute('data-ok', 'false');
    expect(check).toHaveTextContent('Recording rec-0003-c is missing and has no removal record.');
    expect(screen.getByTestId('lesson-live')).toBeInTheDocument();
    expect(everythingShown()).not.toMatch(VIOLIN);
  });
});
