/** BF-1201 (#2034 F489): a SOURCES press or a MODE press that the vessel did not confirm says so under its buttons. BF-1215 (F503): a
 * SOURCES press keeps the changes that have no answer yet. BF-1222 (F503): a member whose list is not known has no SOURCES buttons.
 * The panel and the stores are real; the settings snapshot is seeded.
 * The doubles: `installRoutes` stands in for `fetch`, with fixed answers, the sources in `stored`, and `bind` and `setMode` for the
 * two writes; `hold` keeps an answer back until the case or the teardown lets it go; the clock is vitest's fake one.
 * `uninstallRoutes` fails a case that asked for an unlisted request. */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  installRoutes, uninstallRoutes, type InstalledRoutes, type RouteHandler, type RouteSpec,
} from '../../../../__tests__/helpers/ad1378Routes';
import { useCameraMultiplexerStore } from '../../../../store/useCameraMultiplexerStore';
import { usePerceptionModeStore } from '../../../../store/usePerceptionModeStore';
import { useSettingsStore, type ConfigSnapshot } from '../../../../store/useSettingsStore';
import { ALL_SOURCES, useSourceBindingsStore } from '../../../../store/useSourceBindingsStore';
import PerceptionLivePanel from '../PerceptionLivePanel';

const READ_CAMERAS = 'GET /api/perception/cameras';
const READ_SOURCES = 'GET /api/perception/sources';
const SOURCES = 'POST /api/perception/sources/binding';
const MODE = 'POST /api/perception/mode';
const TABLE = 'perception-camera-bindings-toggle';
const CAMERA_OFF = { agent_id: 'yeo-1', sources: ['screen'] };

const sourcesText = (status: number): string => (
  `The vessel did not confirm the change of sources (${status}). If the buttons do not show your choice, press again.`
);
const SOURCES_SILENT = 'The change of sources got no answer from the vessel. If the buttons do not show your choice, press again.';
const modeText = (status: number): string => `The vessel did not confirm the change of mode (${status}).`;
const MODE_SILENT = 'The change of mode got no answer from the vessel.';

const NO_STORE: RouteSpec = { status: 503, body: { error: 'profile_store_unavailable' } };
const NO_CONTROLLER: RouteSpec = { status: 503, body: { error: 'perception_mode_controller_unavailable' } };
const lost = (): Promise<RouteSpec> => Promise.reject(new TypeError('Failed to fetch'));

/** The sources that the vessel holds. A confirmed press changes them. */
let stored: Record<string, string[]> = {};
/** Lets every held answer go. The teardown calls them all. */
let releases: Array<() => void> = [];
let routes: InstalledRoutes | undefined;

const installed = (): InstalledRoutes => {
  if (routes === undefined) throw new Error('no routes installed');
  return routes;
};
const bodies = (key: string): unknown[] => installed().callsTo(key).map((call) => call.body);

const bind: RouteHandler = (call) => {
  const { agent_id, sources } = call.body as { agent_id: string; sources: string[] };
  stored = { ...stored, [agent_id]: sources };
  return { body: { ok: true, agent_id, sources } };
};
const setMode: RouteHandler = (call) => ({ body: { ok: true, mode: (call.body as { mode: string }).mode, changed: true } });

async function pass(): Promise<void> {
  await act(async () => {
    for (let turn = 0; turn < 12; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

/** An answer that waits until `give`. */
function hold(answer: RouteSpec): { route: RouteHandler; give: () => Promise<void> } {
  let release: () => void = () => {};
  const waiting = new Promise<RouteSpec>((resolve) => { release = () => { resolve(answer); }; });
  releases.push(release);
  return { route: () => waiting, give: async () => { release(); await pass(); } };
}

async function press(testId: string): Promise<void> {
  fireEvent.click(screen.getByTestId(testId));
  await pass();
}
const pressSource = (source: 'camera' | 'screen', id = 'yeo-1'): Promise<void> => press(`perception-source-pill-${id}-${source}`);
const pressMode = (mode: 'dormant' | 'ambient' | 'engaged'): Promise<void> => press(`perception-mode-button-${mode}`);

async function openTable(): Promise<void> {
  render(<PerceptionLivePanel />);
  await press(TABLE);
  expect([on(), sourceNotes()], 'premise: both sources, and no note').toEqual([['camera', 'screen'], []]);
}

/** The panel with the mode AMBIENT, which the vessel confirmed. */
async function openMode(): Promise<void> {
  render(<PerceptionLivePanel />);
  await pressMode('ambient');
  expect([modeOn(), modeNotes()], 'premise: a confirmed mode, and no note').toEqual([['ambient'], []]);
}

const pressed = (testId: string): boolean => screen.getByTestId(testId).getAttribute('aria-pressed') === 'true';
const on = (id = 'yeo-1'): string[] => ALL_SOURCES.filter((source) => pressed(`perception-source-pill-${id}-${source}`));
const modeOn = (): string[] => ['dormant', 'ambient', 'engaged'].filter((mode) => pressed(`perception-mode-button-${mode}`));
const alerts = (testId: string): HTMLElement[] => within(screen.getByTestId(testId)).queryAllByRole('alert');
const sourceNotes = (id = 'yeo-1'): Array<string | null> => (
  alerts(`perception-camera-binding-row-${id}`).map((line) => line.textContent)
);
const modeNotes = (): Array<string | null> => alerts('perception-mode-section').map((line) => line.textContent);

function resetStores(): void {
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  useCameraMultiplexerStore.setState(useCameraMultiplexerStore.getInitialState(), true);
  useSourceBindingsStore.setState(useSourceBindingsStore.getInitialState(), true);
  usePerceptionModeStore.setState(usePerceptionModeStore.getInitialState(), true);
}

beforeEach(() => {
  stored = { 'yeo-1': ['camera', 'screen'], 'ezri-1': ['camera', 'screen'] };
  releases = [];
  vi.useFakeTimers();
  resetStores();
  useSettingsStore.setState({
    snapshot: {
      config: { perception: { enabled: true }, cognitive: { llm_base_url_vision: 'x', llm_model_vision: 'y' } },
    } as unknown as ConfigSnapshot,
  });
  routes = installRoutes({
    [READ_CAMERAS]: { body: { bindings: { 'yeo-1': '', 'ezri-1': '' } } },
    [READ_SOURCES]: () => ({ body: { bindings: stored } }),
    'GET /api/crew/roster': { body: { crew: [] } },
    [SOURCES]: bind,
    [MODE]: setMode,
  });
});

afterEach(async () => {
  cleanup();
  for (const release of releases) release(); // also after a failed assertion: no answer stays held
  await pass();
  vi.useRealTimers();
  resetStores();
  const last = routes;
  routes = undefined;
  uninstallRoutes(last);
});

describe('BF-1201: a SOURCES press that the vessel did not confirm', () => {
  it.each<[string, RouteHandler, string]>([
    ['refused', NO_STORE, sourcesText(503)],
    ['not ok', { body: CAMERA_OFF }, sourcesText(200)],
    ['no list', { body: { ok: true } }, sourcesText(200)],
    ['not JSON', { text: '<html>' }, sourcesText(200)],
    ['no answer', lost, SOURCES_SILENT],
  ])('S-1 [%s] says so under the buttons, and they stay as they were', async (_name, answer, text) => {
    installed().route(SOURCES, answer);
    await openTable();
    await pressSource('camera');
    expect(bodies(SOURCES), 'premise: it was asked').toEqual([CAMERA_OFF]);

    expect(sourceNotes()).toEqual([text]);
    expect(on()).toEqual(['camera', 'screen']);
    expect(screen.getByTestId('perception-source-bindings-row-yeo-1').nextElementSibling)
      .toBe(alerts('perception-camera-binding-row-yeo-1')[0]);
  });

  it('S-2 the same press sends the same list and takes the note away at once, and a confirmed one leaves none', async () => {
    installed().route(SOURCES, NO_STORE);
    await openTable();
    await pressSource('camera');
    expect(sourceNotes(), 'premise: the first press left a note').toEqual([sourcesText(503)]);

    const second = hold({ body: { ok: true, ...CAMERA_OFF } });
    installed().route(SOURCES, second.route);
    await pressSource('camera');
    expect(bodies(SOURCES)).toEqual([CAMERA_OFF, CAMERA_OFF]);
    expect([on(), sourceNotes()]).toEqual([['camera', 'screen'], []]);

    await second.give();
    expect([on(), sourceNotes()]).toEqual([['screen'], []]);
  });

  it('S-3 an earlier press that fails late says nothing over a confirmed one', async () => {
    await openTable();
    const first = hold(NO_STORE);
    installed().route(SOURCES, first.route);
    await pressSource('camera');
    installed().route(SOURCES, bind);
    await pressSource('camera');
    expect([bodies(SOURCES).length, on()], 'premise: only the second press was answered').toEqual([2, ['screen']]);

    await first.give();
    expect([on(), sourceNotes()]).toEqual([['screen'], []]);

    installed().route(SOURCES, NO_STORE);
    await pressSource('camera');
    expect(sourceNotes(), 'the newest press still speaks').toEqual([sourcesText(503)]);
  });

  it('S-4 each member has his own note', async () => {
    await openTable();
    installed().route(SOURCES, NO_STORE);
    await pressSource('camera');
    expect([sourceNotes(), sourceNotes('ezri-1')]).toEqual([[sourcesText(503)], []]);

    installed().route(SOURCES, bind);
    await pressSource('camera', 'ezri-1');
    expect(on('ezri-1'), 'premise: her press was confirmed').toEqual(['screen']);
    expect([sourceNotes(), sourceNotes('ezri-1')]).toEqual([[sourcesText(503)], []]);

    installed().route(SOURCES, lost);
    await pressSource('camera', 'ezri-1');
    expect([sourceNotes(), sourceNotes('ezri-1')]).toEqual([[sourcesText(503)], [SOURCES_SILENT]]);
  });

  it('S-5 an earlier press that is confirmed late leaves the note of the newer one', async () => {
    await openTable();
    const first = hold({ body: { ok: true, ...CAMERA_OFF } });
    installed().route(SOURCES, first.route);
    await pressSource('camera');
    installed().route(SOURCES, NO_STORE);
    await pressSource('camera');
    expect([on(), sourceNotes()]).toEqual([['camera', 'screen'], [sourcesText(503)]]);

    await first.give();
    expect([on(), sourceNotes()]).toEqual([['screen'], [sourcesText(503)]]);
  });

  it('S-6 a read that shows his choice leaves the note', async () => {
    await openTable();
    installed().route(SOURCES, { status: 500, body: { error: 'persist_failed' } });
    await pressSource('camera');
    expect(sourceNotes()).toEqual([sourcesText(500)]);

    stored = { ...stored, 'yeo-1': ['screen'] }; // after this 500 the running vessel holds the change (routers/perception.py:805-815)
    await press(TABLE);
    await press(TABLE);
    expect([installed().callsTo(READ_SOURCES).length, on()], 'premise: the sources were read again').toEqual([2, ['screen']]);
    expect(sourceNotes()).toEqual([sourcesText(500)]);
  });

  it('S-7 the camera note stands above the buttons and keeps its own life', async () => {
    const cameraText = 'The vessel did not confirm the camera change (500). Check it with REFRESH DEVICES.';
    installed().route(READ_CAMERAS, { body: { bindings: { 'yeo-1': 'side-cam-0002' } } });
    installed().route('POST /api/perception/cameras/binding', { status: 500, body: { error: 'persist_failed' } });
    installed().route(SOURCES, NO_STORE);
    await openTable();
    await press('perception-camera-binding-clear-yeo-1');
    expect(sourceNotes(), 'premise: the camera note').toEqual([cameraText]);

    await pressSource('camera');
    expect(sourceNotes()).toEqual([cameraText, sourcesText(503)]);

    installed().route(SOURCES, bind);
    await pressSource('camera');
    expect(sourceNotes()).toEqual([cameraText]);
  });
});

describe('BF-1201: a MODE press that the vessel did not confirm', () => {
  it.each<[string, RouteHandler, string]>([
    ['refused', NO_CONTROLLER, modeText(503)],
    ['no mode', { body: { ok: true } }, modeText(200)],
    ['not JSON', { text: '<html>' }, modeText(200)],
    ['no answer', lost, MODE_SILENT],
  ])('M-1 [%s] says so under the buttons, and they stay as they were', async (_name, answer, text) => {
    await openMode();
    installed().route(MODE, answer);
    await pressMode('engaged');
    expect(bodies(MODE), 'premise: it was asked').toEqual([{ mode: 'ambient' }, { mode: 'engaged' }]);

    expect(modeNotes()).toEqual([text]);
    expect(modeOn()).toEqual(['ambient']);
    expect(screen.getByTestId('perception-mode-button-ambient').parentElement?.nextElementSibling)
      .toBe(alerts('perception-mode-section')[0]);
  });

  it('M-2 the next press takes the note away at once, and a confirmed one leaves none', async () => {
    await openMode();
    installed().route(MODE, NO_CONTROLLER);
    await pressMode('engaged');
    expect(modeNotes(), 'premise: the first press left a note').toEqual([modeText(503)]);

    const second = hold({ body: { ok: true, mode: 'engaged', changed: true } });
    installed().route(MODE, second.route);
    await pressMode('engaged');
    expect([bodies(MODE).length, modeOn()], 'premise: the second press is under way').toEqual([3, ['ambient']]);
    expect(modeNotes()).toEqual([]);

    await second.give();
    expect([modeOn(), modeNotes()]).toEqual([['engaged'], []]);
  });

  it('M-3 an earlier press that fails late says nothing over a confirmed one', async () => {
    await openMode();
    const first = hold(NO_CONTROLLER);
    installed().route(MODE, first.route);
    await pressMode('engaged');
    installed().route(MODE, setMode);
    await pressMode('dormant');
    expect([bodies(MODE).length, modeOn()], 'premise: only the newer press was answered').toEqual([3, ['dormant']]);

    await first.give();
    expect([modeOn(), modeNotes()]).toEqual([['dormant'], []]);

    installed().route(MODE, NO_CONTROLLER);
    await pressMode('engaged');
    expect(modeNotes(), 'the newest press still speaks').toEqual([modeText(503)]);
  });

  it('M-4 an earlier press that is confirmed late leaves the note of the newer one', async () => {
    await openMode();
    const first = hold({ body: { ok: true, mode: 'engaged', changed: true } });
    installed().route(MODE, first.route);
    await pressMode('engaged');
    installed().route(MODE, NO_CONTROLLER);
    await pressMode('dormant');
    expect([modeOn(), modeNotes()]).toEqual([['ambient'], [modeText(503)]]);

    await first.give();
    expect([modeOn(), modeNotes()]).toEqual([['engaged'], [modeText(503)]]);
  });
});

describe('BF-1215: a SOURCES press keeps the changes that have no answer yet', () => {
  const BOTH = ['camera', 'screen'];
  const sent = (): string[][] => bodies(SOURCES).map((body) => (body as { sources: string[] }).sources);
  const confirmed = (sources: string[]): RouteSpec => ({ body: { ok: true, agent_id: 'yeo-1', sources } });
  const inOrder = (sources: string[]): string[] => ALL_SOURCES.filter((source) => sources.includes(source));

  /** Presses one of yeo's buttons and holds the answer. Gives what lets the answer go; the teardown does it too. */
  async function pressHeld(source: 'camera' | 'screen', answer: RouteSpec): Promise<() => Promise<void>> {
    const [count, before] = [sent().length, on()];
    const held = hold(answer);
    installed().route(SOURCES, held.route);
    await pressSource(source);
    expect([sent().length, on()], 'premise: one more list was sent, and no button moved').toEqual([count + 1, before]);
    return held.give;
  }

  // BF-1222: a fifth form, [no list known], expected a press without a list to send one computed from both sources. There is no such
  // press now (L-1 and L-2).
  it.each<[string, string[], string[], string[]]>([
    ['off and off', BOTH, ['screen'], []],
    ['on and on', [], ['camera'], ['camera', 'screen']],
    ['on and off', ['screen'], ['screen', 'camera'], ['camera']],
    ['off and on', ['camera'], [], ['screen']],
  ])('P-1 [%s] the second of two quick presses holds the first', async (_name, start, one, two) => {
    stored = { ...stored, 'yeo-1': start };
    render(<PerceptionLivePanel />);
    await press(TABLE);
    expect(useSourceBindingsStore.getState().bindings['yeo-1'], 'premise: his list, as read').toEqual(start);
    expect([on(), sourceNotes()], 'premise: what the buttons show').toEqual([start, []]);

    const first = await pressHeld('camera', confirmed(one));
    const second = await pressHeld('screen', confirmed(two));
    expect(sent()).toEqual([one, two]);

    await first();
    expect(on()).toEqual(inOrder(one));
    await second();
    expect([on(), sourceNotes()]).toEqual([inOrder(two), []]);
  });

  it('P-2 the same button again asks for the same, until the button shows it', async () => {
    await openTable();
    const first = await pressHeld('camera', confirmed(['screen']));
    const second = await pressHeld('camera', confirmed(['screen']));
    expect(sent()).toEqual([['screen'], ['screen']]);

    await first();
    await second();
    expect(on(), 'premise: the button shows the choice').toEqual(['screen']);
    installed().route(SOURCES, bind);
    await pressSource('camera');
    expect([sent()[2], on()]).toEqual([['screen', 'camera'], BOTH]);
  });

  it('P-3 with two presses under way, the next one starts from the newer', async () => {
    await openTable();
    const first = await pressHeld('camera', confirmed(['screen']));
    const second = await pressHeld('screen', confirmed([]));
    const third = await pressHeld('camera', confirmed([]));
    expect(sent()).toEqual([['screen'], [], []]);

    await first();
    await second();
    await third();
    expect([on(), sourceNotes()]).toEqual([[], []]);
  });

  it('P-4 a refused first press leaves the second one as the start', async () => {
    await openTable();
    const first = await pressHeld('camera', NO_STORE);
    const second = await pressHeld('screen', confirmed([]));
    expect(sent()).toEqual([['screen'], []]);

    await first();
    expect([on(), sourceNotes()], 'the newer press speaks for itself').toEqual([BOTH, []]);
    const third = await pressHeld('camera', confirmed([]));
    expect(sent()[2]).toEqual([]);

    await second();
    await third();
    expect([on(), sourceNotes()]).toEqual([[], []]);
  });

  it('P-5 a refused second press is not carried along', async () => {
    await openTable();
    const first = await pressHeld('camera', confirmed(['screen']));
    const second = await pressHeld('screen', NO_STORE);
    expect(sent()).toEqual([['screen'], []]);

    await second();
    expect([on(), sourceNotes()], 'premise: refused, and it says so').toEqual([BOTH, [sourcesText(503)]]);
    const third = await pressHeld('camera', confirmed(['screen']));
    expect(sent()[2]).toEqual(['screen']);
    const fourth = await pressHeld('screen', confirmed([]));
    expect(sent()[3]).toEqual([]);

    await first();
    await third();
    await fourth();
    expect([on(), sourceNotes()]).toEqual([[], []]);
  });

  it('P-6 a confirmed press takes the earlier waiting lists with it, and the buttons show the answer that came last', async () => {
    await openTable();
    const first = await pressHeld('camera', confirmed(['screen']));
    const second = await pressHeld('screen', confirmed([]));
    expect(sent()).toEqual([['screen'], []]);

    await second();
    expect(on(), 'premise: only the newer press was answered').toEqual([]);
    const third = await pressHeld('camera', confirmed(['camera']));
    expect(sent()[2], 'the screen stays off').toEqual(['camera']);

    // The page cannot tell which of the two writes the vessel stored last. This case sets the order of the answers only.
    await first();
    expect(on()).toEqual(['screen']);
    const fourth = await pressHeld('screen', confirmed(['camera']));
    expect(sent()[3], 'the third press still counts').toEqual(['camera']);

    await third();
    await fourth();
    expect([on(), sourceNotes()]).toEqual([['camera'], []]);
  });

  it('P-7 each member has his own changes', async () => {
    await openTable();
    const first = await pressHeld('camera', confirmed(['screen']));
    installed().route(SOURCES, bind);
    await pressSource('screen', 'ezri-1');
    expect([on(), on('ezri-1')], 'premise: only her press was answered').toEqual([BOTH, ['camera']]);
    const second = await pressHeld('screen', confirmed([]));
    expect(bodies(SOURCES)).toEqual([
      CAMERA_OFF, { agent_id: 'ezri-1', sources: ['camera'] }, { agent_id: 'yeo-1', sources: [] },
    ]);

    await first();
    await second();
    expect([on(), on('ezri-1')]).toEqual([[], ['camera']]);
  });

  it('P-8 a read of the old list between two presses takes nothing away', async () => {
    await openTable();
    const first = await pressHeld('camera', confirmed(['screen']));
    await press(TABLE);
    await press(TABLE);
    expect([installed().callsTo(READ_SOURCES).length, on()], 'premise: read again, and nothing stored yet').toEqual([2, BOTH]);

    const second = await pressHeld('screen', confirmed([]));
    expect(sent()).toEqual([['screen'], []]);
    await first();
    await second();
    expect(on()).toEqual([]);
  });
});

describe('BF-1222: a member whose list of sources is not known', () => {
  const ROSTER = 'GET /api/crew/roster';
  const REFRESH = 'perception-camera-bindings-refresh';
  /** The whole text of a SOURCES row: without a list, and with the two buttons. */
  const UNKNOWN = 'SOURCES:not known. Press REFRESH DEVICES.';
  const BUTTONS = 'SOURCES:CAMERASCREEN';
  const FAILED: RouteSpec = { status: 500, body: { detail: 'x' } };
  const WITHOUT_HIM: RouteSpec = { body: { bindings: { 'ezri-1': ['camera'] } } };

  const row = (id = 'yeo-1'): string | null => screen.getByTestId(`perception-source-bindings-row-${id}`).textContent;
  const known = (): string[] | undefined => useSourceBindingsStore.getState().bindings['yeo-1'];
  /** A read of the sources has ended, with lists or without. */
  const ended = (): boolean => useSourceBindingsStore.getState().loaded;
  /** How often each was asked for: the cameras, the sources, the roster and a write of sources. */
  const asked = (): number[] => [READ_CAMERAS, READ_SOURCES, ROSTER, SOURCES].map((key) => installed().callsTo(key).length);

  async function openRows(): Promise<void> {
    render(<PerceptionLivePanel />);
    await press(TABLE);
  }

  it.each<[string, () => RouteHandler, boolean]>([
    ['no answer yet', () => hold({ body: { bindings: stored } }).route, false],
    ['refused', () => FAILED, true],
    ['not JSON', () => ({ text: '<html>' }), true],
    ['no answer', () => lost, true],
    ['left out', () => WITHOUT_HIM, true],
  ])('L-1 [%s] his row says so and has no button', async (_name, answer, done) => {
    installed().route(READ_SOURCES, answer());
    await openRows();
    expect([asked(), ended(), known()], 'premise: one read, which waits or has ended, and no list').toEqual([[1, 1, 1, 0], done, undefined]);

    expect([row(), sourceNotes()]).toEqual([UNKNOWN, []]);
  });

  it('L-2 without a list the store sends nothing', async () => {
    expect(useSourceBindingsStore.getState().bindings, 'premise: no list').toEqual({});
    await act(async () => { await useSourceBindingsStore.getState().toggleSource('yeo-1', 'camera'); });
    expect(asked()).toEqual([0, 0, 0, 0]);
  });

  it('L-3 the other members keep their buttons', async () => {
    installed().route(READ_SOURCES, WITHOUT_HIM);
    await openRows();
    expect(asked(), 'premise: one read').toEqual([1, 1, 1, 0]);
    expect([row(), row('ezri-1'), on('ezri-1')]).toEqual([UNKNOWN, BUTTONS, ['camera']]);

    await pressSource('screen', 'ezri-1');
    expect(bodies(SOURCES)).toEqual([{ agent_id: 'ezri-1', sources: ['camera', 'screen'] }]);
    expect([asked(), row(), row('ezri-1'), on('ezri-1')]).toEqual([[1, 1, 1, 1], UNKNOWN, BUTTONS, ['camera', 'screen']]);
  });

  it('L-4 the buttons come with the list, and a press starts from it', async () => {
    stored = { ...stored, 'yeo-1': ['camera'] };
    const first = hold({ body: { bindings: stored } });
    installed().route(READ_SOURCES, first.route);
    await openRows();
    expect([asked(), row()], 'premise: the read has no answer yet').toEqual([[1, 1, 1, 0], UNKNOWN]);

    await first.give();
    expect([row(), on()]).toEqual([BUTTONS, ['camera']]);
    await pressSource('camera');
    expect([asked(), bodies(SOURCES)]).toEqual([[1, 1, 1, 1], [{ agent_id: 'yeo-1', sources: [] }]]);
    expect([row(), on()]).toEqual([BUTTONS, []]);
  });

  it('L-5 an empty list is a list', async () => {
    stored = { ...stored, 'yeo-1': [] };
    await openRows();
    expect([asked(), known()], 'premise: an empty list was read').toEqual([[1, 1, 1, 0], []]);
    expect([row(), on()]).toEqual([BUTTONS, []]);

    await pressSource('screen');
    expect([asked(), bodies(SOURCES)]).toEqual([[1, 1, 1, 1], [{ agent_id: 'yeo-1', sources: ['screen'] }]]);
    expect(on()).toEqual(['screen']);
  });

  it('L-6 REFRESH DEVICES reads the sources again', async () => {
    stored = { ...stored, 'yeo-1': ['camera'] };
    installed().route(READ_SOURCES, FAILED);
    await openRows();
    expect([asked(), row()], 'premise: the first read failed').toEqual([[1, 1, 1, 0], UNKNOWN]);

    installed().route(READ_SOURCES, { body: { bindings: stored } });
    await press(REFRESH);
    expect(asked()).toEqual([2, 2, 2, 0]);
    expect([row(), on()]).toEqual([BUTTONS, ['camera']]);
  });

  it.each<[string, RouteHandler, string]>([
    ['refused', FAILED, BUTTONS],
    ['no answer', lost, BUTTONS],
    ['left out', WITHOUT_HIM, UNKNOWN],
  ])('L-7 [%s] what a later read does to a known list', async (_name, answer, text) => {
    await openTable();
    installed().route(READ_SOURCES, answer);
    useSourceBindingsStore.setState({ loaded: false }); // the next read sets it when it ends
    await press(REFRESH);
    expect([asked(), ended()], 'premise: the sources were read again, and that read ended').toEqual([[2, 2, 2, 0], true]);
    expect([row(), sourceNotes()]).toEqual([text, []]);
  });

  it.each<[string, RouteSpec, string, string[] | undefined, string[]]>([
    ['confirmed', { body: { ok: true, ...CAMERA_OFF } }, BUTTONS, ['screen'], []],
    ['refused', NO_STORE, UNKNOWN, undefined, [sourcesText(503)]],
  ])('L-10 [%s] a press that waits while a read leaves him out', async (_name, answer, text, list, notes) => {
    await openTable();
    const write = hold(answer);
    installed().route(SOURCES, write.route);
    await pressSource('camera');
    installed().route(READ_SOURCES, WITHOUT_HIM);
    await press(REFRESH);
    expect([asked(), bodies(SOURCES)], 'premise: one write waits, and the sources were read again').toEqual([[2, 2, 2, 1], [CAMERA_OFF]]);
    expect([row(), sourceNotes()]).toEqual([UNKNOWN, []]);

    await write.give();
    expect([asked(), row(), known(), sourceNotes()]).toEqual([[2, 2, 2, 1], text, list, notes]);
  });
});

describe('BF-1201: the control', () => {
  it('K-1 confirmed presses change the buttons and leave no note', async () => {
    await openTable();
    await pressSource('camera');
    await pressMode('engaged');
    expect([bodies(SOURCES), bodies(MODE)]).toEqual([[CAMERA_OFF], [{ mode: 'engaged' }]]);
    expect([on(), sourceNotes()]).toEqual([['screen'], []]);
    expect([modeOn(), modeNotes()]).toEqual([['engaged'], []]);
  });
});
