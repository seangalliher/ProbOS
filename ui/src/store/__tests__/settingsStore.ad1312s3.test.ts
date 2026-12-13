/* AD-1312 slice 3, 6.2 (M2): the settings store's config read, openSettings(sectionId?) and the host's draft rule.
 * The store is the real one, driven through a stubbed fetch that answers with real Response objects. Case 13 installs the
 * host on the real stores, as hostPaths.ad1308s2.test.tsx does. This file is .ts, so the two panels are rendered through
 * createElement.
 */
import { createElement } from 'react';
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import SettingsMain from '../../components/settings/SettingsMain';
import SettingsPanel from '../../components/settings/SettingsPanel';
import { installShellHost } from '../../navigation/host';
import { isConfigSnapshot, useSettingsStore, type SettingsState } from '../useSettingsStore';
import { useStore } from '../useStore';

interface FieldBody {
  field_id: string;
  label: string;
  kind: string;
  enum_values?: unknown[];
  description: string;
  hot_reload?: boolean;
}

interface SectionBody {
  section_id: string;
  label: string;
  glyph: string;
  domain: string;
  description: string;
  fields: FieldBody[];
}

interface Body {
  config: Record<string, Record<string, string>>;
  secret_present: Record<string, boolean>;
  sections: SectionBody[];
  domain_counts: Record<string, number>;
  domain_order: string[];
  section_count: number;
  config_path: string;
  uptime_seconds: number;
  csrf_token: string;
}

/** A deliberately invalid value crosses here, so a row can assign it to a typed field. */
const invalid = (value: unknown): never => value as never;

const s = () => useSettingsStore.getState();

function textField(id: string, label: string): FieldBody {
  return { field_id: id, label, kind: 'text', enum_values: [], description: '', hot_reload: false };
}

function section(id: string, label: string, field: FieldBody): SectionBody {
  return { section_id: id, label, glyph: '*', domain: 'Core', description: '', fields: [field] };
}

/** A valid body: three sections, each with one text field. */
function snapshot(): Body {
  return {
    config: { system: { name: 'ProbOS' }, memory: { max_episodes: 'many' }, execution: { workspace_root: '/work' } },
    secret_present: {},
    sections: [
      section('system', 'System', textField('system.name', 'Process name')),
      section('memory', 'Memory', textField('memory.max_episodes', 'Max episodes')),
      section('execution', 'Code Execution', textField('execution.workspace_root', 'Working folders root')),
    ],
    domain_counts: { Core: 3 },
    domain_order: ['Core'],
    section_count: 3,
    config_path: '/tmp/system.yaml',
    uptime_seconds: 1,
    csrf_token: 'token-1',
  };
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status });
}

function deferred<T>(): { promise: Promise<T>; resolve: (value: T) => void } {
  let resolve: (value: T) => void = () => {};
  const promise = new Promise<T>(done => { resolve = done; });
  return { promise, resolve };
}

/** `call` counts the fetches from 1. */
function stubFetch(answer: (url: string, init: RequestInit | undefined, call: number) => Response | Promise<Response>) {
  let calls = 0;
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => answer(String(input), init, ++calls));
}

const stops: Array<() => void> = [];

function resetStores(): void {
  for (const stop of stops.splice(0)) stop();
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  useStore.setState({ crewManifestOpen: false });
}

beforeEach(() => {
  vi.restoreAllMocks();
  resetStores();
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
  resetStores();
});

/** Each row changes one thing of snapshot(): the section it touches is memory, and the field is that section's only one. */
const MALFORMED: ReadonlyArray<{ id: string; what: string; mutate: (body: Body) => void }> = [
  { id: 'a', what: 'config is null', mutate: body => { body.config = invalid(null); } },
  { id: 'b', what: 'section_count is "3"', mutate: body => { body.section_count = invalid('3'); } },
  { id: 'c', what: 'config_path is {}', mutate: body => { body.config_path = invalid({}); } },
  { id: 'd', what: 'domain_order is {}', mutate: body => { body.domain_order = invalid({}); } },
  { id: 'e', what: 'sections is {}', mutate: body => { body.sections = invalid({}); } },
  { id: 'f', what: 'a section is null', mutate: body => { body.sections[1] = invalid(null); } },
  { id: 'g', what: "a section's section_id is 1", mutate: body => { body.sections[1].section_id = invalid(1); } },
  { id: 'h', what: "a section's label is null", mutate: body => { body.sections[1].label = invalid(null); } },
  { id: 'i', what: "a section's domain is 2", mutate: body => { body.sections[1].domain = invalid(2); } },
  { id: 'j', what: "a section's description is {}", mutate: body => { body.sections[1].description = invalid({}); } },
  { id: 'k', what: "a section's fields is {}", mutate: body => { body.sections[1].fields = invalid({}); } },
  { id: 'l', what: 'a field is null', mutate: body => { body.sections[1].fields[0] = invalid(null); } },
  { id: 'm', what: "a field's field_id is 1", mutate: body => { body.sections[1].fields[0].field_id = invalid(1); } },
  { id: 'n', what: "a field's label is {}", mutate: body => { body.sections[1].fields[0].label = invalid({}); } },
  { id: 'o', what: "a field's kind is 3", mutate: body => { body.sections[1].fields[0].kind = invalid(3); } },
  {
    id: 'p',
    what: 'an enum field\'s enum_values is ["INFO", 5]',
    mutate: body => {
      body.sections[1].fields[0].kind = 'enum';
      body.sections[1].fields[0].enum_values = ['INFO', 5];
    },
  },
  { id: 'q', what: "a field's description is {}", mutate: body => { body.sections[1].fields[0].description = invalid({}); } },
];

describe('AD-1312 S3 M2: the settings store config read, openSettings(sectionId) and the host draft rule (6.2)', () => {
  it('6.2-1 openSettings("execution") before load sends one GET and selects Code Execution when it lands', async () => {
    const fetchMock = stubFetch(() => jsonResponse(snapshot()));
    useSettingsStore.setState({ search: 'xyz' });
    // Premise: there is a search to clear and a selection to move.
    expect(s().search).toBe('xyz');
    expect(s().selectedSectionId).toBe('system');
    await s().openSettings('execution');
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(s().selectedSectionId).toBe('execution');
    expect(s().search).toBe('');
    expect(s().pendingSectionId).toBeNull();
    expect(s().loaded).toBe(true);
  });

  it('6.2-2 an unknown id never throws', async () => {
    const fetchMock = stubFetch(() => jsonResponse(snapshot()));
    await expect(s().openSettings('nope')).resolves.toBeUndefined();
    expect(s().loaded).toBe(true);
    expect(s().selectedSectionId).toBe('system');
    expect(s().pendingSectionId).toBeNull();
    s().selectSection('memory');
    await expect(s().openSettings('nope')).resolves.toBeUndefined();
    expect(s().selectedSectionId).toBe('memory');
    expect(s().pendingSectionId).toBeNull();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('6.2-3 opening keeps the draft', async () => {
    stubFetch(() => jsonResponse(snapshot()));
    await s().loadSnapshot();
    s().setDraftField('system.name', 'X');
    const draft = s().draft;
    // Premise: there is an edit to lose.
    expect(s().draftCount).toBe(1);
    await s().openSettings('memory');
    expect(s().selectedSectionId).toBe('memory');
    expect(s().draft).toBe(draft);
    expect(s().draftCount).toBe(1);
    s().closeSettings();
    expect(s().open).toBe(false);
    expect(s().draft).toBe(draft);
    expect(s().draftCount).toBe(1);
    s().selectSection('system');
    await s().openSettings();
    expect(s().open).toBe(true);
    expect(s().selectedSectionId).toBe('system');
    expect(s().draft).toBe(draft);
    expect(s().draftCount).toBe(1);
  });

  it('6.2-4 while a read runs the last requested section wins and a call without an id keeps it', async () => {
    const held = deferred<Response>();
    const fetchMock = stubFetch(() => held.promise);
    const calls = [s().openSettings('memory'), s().openSettings('execution'), s().openSettings()];
    // Premise: the read is still running, and the call without an id left the last request in place.
    expect(s().loading).toBe(true);
    expect(s().pendingSectionId).toBe('execution');
    held.resolve(jsonResponse(snapshot()));
    await Promise.all(calls);
    expect(s().selectedSectionId).toBe('execution');
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('6.2-5 the boot load and a deep link share one GET', async () => {
    const fetchMock = stubFetch(() => jsonResponse(snapshot()));
    await Promise.all([s().loadSnapshot(), s().openSettings('execution')]);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0]).toEqual(['/api/config']);
    expect(s().selectedSectionId).toBe('execution');
  });

  it('6.2-6 a failed read is a status, never a loading flag left on', async () => {
    const failedRead = async (answer: () => Response): Promise<SettingsState> => {
      vi.restoreAllMocks();
      useSettingsStore.setState(useSettingsStore.getInitialState(), true);
      stubFetch(answer);
      await s().loadSnapshot();
      return s();
    };
    const refused = await failedRead(() => jsonResponse({ error: 'unavailable' }, 503));
    expect(refused).toMatchObject({ loading: false, loaded: false, snapshot: null, applyMessage: 'config GET failed: 503' });
    expect(refused.configRead).toMatchObject({ status: 'unavailable', retryable: true });
    const thrown = await failedRead(() => { throw new TypeError('network down'); });
    expect(thrown).toMatchObject({ loading: false, loaded: false, snapshot: null, applyMessage: 'config GET error: TypeError: network down' });
    expect(thrown.configRead.status).toBe('unavailable');
    const denied = await failedRead(() => jsonResponse({ error: 'forbidden' }, 401));
    expect(denied).toMatchObject({ loading: false, loaded: false, snapshot: null });
    expect(denied.configRead).toMatchObject({ status: 'unauthorized', retryable: false });
  });

  it('6.2-7 retryConfigRead after a failure reads again and recovers', async () => {
    const fetchMock = stubFetch((_url, _init, call) => (call === 1 ? jsonResponse({ error: 'unavailable' }, 503) : jsonResponse(snapshot())));
    await s().loadSnapshot();
    expect(s().configRead.status).toBe('unavailable');
    await s().retryConfigRead();
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(s().configRead.status).toBe('ready');
    expect(s().loaded).toBe(true);
    expect(s().snapshot).toEqual(snapshot());
    // Once loaded, a retry sends nothing.
    await s().retryConfigRead();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it.each(MALFORMED)(
    '6.2-8$id a snapshot that fails a check of section 4.2 is a failed read with no snapshot, and rendering the panel does not throw: $what',
    async ({ mutate }) => {
      // Premise: the unchanged body passes, so the one change is what the read refuses.
      expect(isConfigSnapshot(snapshot())).toBe(true);
      const body = snapshot();
      mutate(body);
      stubFetch(() => jsonResponse(body));
      await s().loadSnapshot();
      // A validator that threw would be caught as a network error and read "unavailable".
      expect(s().configRead.status).toBe('failed');
      expect(s().snapshot).toBeNull();
      expect(s().applyMessage).toBe('config GET failed: malformed snapshot');
      useSettingsStore.setState({ open: true });
      expect(() => render(createElement(SettingsPanel))).not.toThrow();
    },
  );

  it('6.2-9 a field whose kind is "str" is accepted', async () => {
    const body = snapshot();
    body.config.perception = { vision_supervisor_strategy: 'ahash' };
    body.sections[0].fields.push({
      field_id: 'perception.vision_supervisor_strategy',
      label: 'Supervisor strategy',
      kind: 'str',
      description: "AD-742d: 'ahash' (default), 'motion', 'scene_change', 'never', 'always'. Restart required to swap.",
    });
    stubFetch(() => jsonResponse(body));
    await s().loadSnapshot();
    expect(s().configRead.status).toBe('ready');
    // The field sits in the selected section, and the text branch renders it.
    expect(s().selectedSectionId).toBe('system');
    render(createElement(SettingsMain));
    expect(screen.getByRole('textbox', { name: 'Supervisor strategy' })).toHaveValue('ahash');
  });

  it('6.2-10 a 422 keeps only well-formed errors', async () => {
    const kept = { loc: ['memory', 'max_episodes'], msg: 'Must be at least 1', type: 'x' };
    const refusals = [
      { ok: false, errors: [kept, { msg: 'no loc' }, { loc: 'memory', msg: 'x' }, { loc: ['a'], msg: 5 }, null] },
      { ok: false },
    ];
    stubFetch((_url, init) => (init?.method === 'POST' ? jsonResponse(refusals.shift(), 422) : jsonResponse(snapshot())));
    await s().loadSnapshot();
    s().setDraftField('memory.max_episodes', '0');
    s().selectSection('memory');
    await s().applyDraft();
    expect(s().applyStatus).toBe('rejected');
    expect(s().applyErrors).toEqual([kept]);
    useSettingsStore.setState({ open: true });
    render(createElement(SettingsPanel));
    expect(screen.getByText('Must be at least 1')).toBeInTheDocument();
    cleanup();
    // The refused save kept the draft; a body with no errors gives an empty list.
    await s().applyDraft();
    expect(refusals).toHaveLength(0);
    expect(s().applyStatus).toBe('rejected');
    expect(s().applyErrors).toEqual([]);
  });

  it('6.2-11 an answer for a read that is no longer the latest never lands', async () => {
    vi.useFakeTimers({ toFake: ['Date'] });
    const first = deferred<Response>();
    const second = deferred<Response>();
    const fetchMock = stubFetch((_url, _init, call) => (call === 1 ? first.promise : second.promise));
    const readA = s().loadSnapshot();
    expect(s().loading).toBe(true);
    useSettingsStore.setState({ loading: false, loaded: false, snapshot: null });
    const readB = s().loadSnapshot();
    // Premise: the reset let a second read start.
    expect(fetchMock).toHaveBeenCalledTimes(2);
    vi.setSystemTime(1000);
    second.resolve(jsonResponse({ ...snapshot(), config_path: '/b.yaml' }));
    await readB;
    expect(s().snapshot?.config_path).toBe('/b.yaml');
    vi.setSystemTime(2000);
    first.resolve(jsonResponse({ ...snapshot(), config_path: '/a.yaml' }));
    await readA;
    expect(s().snapshot?.config_path).toBe('/b.yaml');
    expect(s().configRead.observedAt).toBe(1000);
    expect(s()).toMatchObject({ loading: false, loaded: true });
  });

  it("6.2-12 the save path's reads use the same validator", async () => {
    const fetchMock = stubFetch((_url, _init, call) => jsonResponse(call === 1 ? snapshot() : { ...snapshot(), sections: {} }));
    await s().loadSnapshot();
    s().setDraftField('system.name', 'X');
    useSettingsStore.setState({ csrfFetchedAt: 0 });
    const before = s().snapshot;
    await s().applyDraft();
    expect(s().applyMessage).toBe(
      'Could not get a save token (config GET failed: malformed snapshot); nothing was saved. Press APPLY to try again.',
    );
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(0);
    expect(s().snapshot).toBe(before);
  });

  it('6.2-13 opening another place closes a drafted Settings and keeps its draft', async () => {
    stubFetch(() => jsonResponse(snapshot()));
    await s().loadSnapshot();
    s().setDraftField('system.name', 'X');
    s().setDraftField('memory.max_episodes', '2');
    const draft = s().draft;
    stops.push(installShellHost({ store: useStore, settings: useSettingsStore, viewportWidth: () => window.innerWidth }));
    useSettingsStore.setState({ open: true });
    // Premise: Settings opened alone stays open with its two edits.
    expect(s()).toMatchObject({ open: true, draftCount: 2 });
    useStore.setState({ crewManifestOpen: true });
    expect(s().open).toBe(false);
    expect(s().draft).toBe(draft);
    expect(s().draftCount).toBe(2);
    await s().openSettings();
    expect(s().open).toBe(true);
    expect(s().draft).toBe(draft);
    expect(s().draftCount).toBe(2);
  });

  it('6.2-14 closing Settings closes the YAML view and keeps the draft', async () => {
    stubFetch(() => jsonResponse(snapshot()));
    await s().openSettings();
    s().setDraftField('system.name', 'X');
    const draft = s().draft;
    useSettingsStore.setState({ yamlOpen: true });
    // Premise: both layers are open before the close.
    expect(s().open).toBe(true);
    expect(s().yamlOpen).toBe(true);
    s().closeSettings();
    expect(s().open).toBe(false);
    expect(s().yamlOpen).toBe(false);
    expect(s().draft).toBe(draft);
    expect(s().draftCount).toBe(1);
  });

  it('6.2-15 a snapshot that omits its optional fields is accepted', async () => {
    const body = snapshot();
    // Premise: the unchanged body passes, so the deleted members are the one change the read must still accept.
    expect(isConfigSnapshot(body)).toBe(true);
    const top: Partial<Body> = body;
    delete top.config_path;
    delete top.domain_order;
    for (const sectionBody of body.sections) {
      const bareSection: Partial<SectionBody> = sectionBody;
      delete bareSection.description;
      for (const fieldBody of sectionBody.fields) {
        const bareField: Partial<FieldBody> = fieldBody;
        delete bareField.description;
      }
    }
    // Premise: none of the four optional members is left anywhere in the body the read will get.
    expect(JSON.stringify(body)).not.toMatch(/config_path|domain_order|description/);
    stubFetch(() => jsonResponse(body));
    await s().loadSnapshot();
    expect(s().configRead.status).toBe('ready');
    expect(s().loaded).toBe(true);
  });

  it('6.2-16 a 422 whose body is null is a rejection with an empty error list and the validation text', async () => {
    const stale = { loc: ['memory', 'max_episodes'], msg: 'Must be at least 1', type: 'x' };
    const fetchMock = stubFetch((_url, init) => (init?.method === 'POST' ? jsonResponse(null, 422) : jsonResponse(snapshot())));
    await s().loadSnapshot();
    s().setDraftField('memory.max_episodes', '0');
    useSettingsStore.setState({ applyErrors: [stale] });
    // Premise: an earlier refusal left an error, so an empty list is the answer's doing.
    expect(s().applyErrors).toEqual([stale]);
    await s().applyDraft();
    // Premise: the save reached the router once and was answered.
    expect(fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(1);
    expect(s().applyStatus).toBe('rejected');
    expect(s().applyErrors).toEqual([]);
    expect(s().applyMessage).toBe('Validation failed — see field errors below.');
  });

  it('6.2-17 a recovered read clears the message of the failed one', async () => {
    stubFetch((_url, _init, call) => (call === 1 ? jsonResponse({ error: 'unavailable' }, 503) : jsonResponse(snapshot())));
    await s().loadSnapshot();
    // Premise: the failed read left its text.
    expect(s().applyMessage).toBe('config GET failed: 503');
    await s().retryConfigRead();
    expect(s().configRead.status).toBe('ready');
    expect(s().applyMessage).toBe('');
  });

  it('6.2-18 opening a known section after load clears the search', async () => {
    stubFetch(() => jsonResponse(snapshot()));
    await s().loadSnapshot();
    useSettingsStore.setState({ search: 'xyz' });
    // Premise: the snapshot is here, a search is set and another section is selected.
    expect(s().loaded).toBe(true);
    expect(s().search).toBe('xyz');
    expect(s().selectedSectionId).toBe('system');
    await s().openSettings('memory');
    expect(s().selectedSectionId).toBe('memory');
    expect(s().search).toBe('');
  });
});
