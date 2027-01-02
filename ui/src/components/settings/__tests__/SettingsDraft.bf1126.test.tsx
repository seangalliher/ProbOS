/** BF-1126 (#2034 F197, F192): an edit made while an APPLY runs stays in the draft, the APPLY shows that it runs, and a page
 * with an unsaved draft refuses beforeunload, so the browser asks. The real band, panel and store. The doubles: an empty
 * CommercialOverlayBadge; fetch, with a queue of answers for the reads and one for the saves and records of both; and held
 * answers, which a case gives by hand. The answers have the shapes of src/probos/routers/config.py.
 * BF-1241 (#2034 F326) adds the S cases: what the strip and the status bar say about a discard while an APPLY runs. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import SettingsPanel from '../SettingsPanel';
import { ShipNav } from '../../shell/ShipNav';
import { useSettingsStore, type ConfigSnapshot, type FieldDescriptorDTO } from '../../../store/useSettingsStore';
import { useStore } from '../../../store/useStore';

vi.mock('../../CommercialOverlayBadge', () => ({ default: () => null }));

type Answer = () => Response | Promise<Response>;

const NOTE = 'What you edited after pressing APPLY is not saved yet. Press APPLY again to save it.';
const RESTART = 'Restart required to take effect.';
const APPLIED = 'Saved and applied. This change needs no restart.';

const textField = (fieldId: string, label: string): FieldDescriptorDTO =>
  ({ field_id: fieldId, label, kind: 'text', enum_values: [], description: '', hot_reload: true });

const SNAPSHOT: ConfigSnapshot = {
  config: { system: { name: 'ProbOS', version: '1' } },
  secret_present: {},
  sections: [{
    section_id: 'system', label: 'System', glyph: '*', domain: 'Core', description: '',
    fields: [textField('system.name', 'Process name'), textField('system.version', 'Version')],
  }],
  domain_counts: { Core: 1 },
  domain_order: ['Core'],
  section_count: 1,
  config_path: '/tmp/system.yaml',
  uptime_seconds: 1,
  csrf_token: 'token',
};

const json = (body: unknown, status = 200): Response =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
const served = (): Response => json(SNAPSHOT);
const applied = (): Response => json({ ok: true, restart_required: false, changed_fields: ['system.name'] });
const restart = (): Response => json({ ok: true, restart_required: true, changed_fields: ['system.name'] });

// The vessel: each GET and each POST of /api/config takes the next answer of its list, or the default when the list is empty.
let readAnswers: Answer[] = [];
let saveAnswers: Answer[] = [];
let reads = 0;
let saves: unknown[] = [];

/** An answer the case gives by hand. */
function hold(response: Response): { answer: Answer; release: () => Promise<void> } {
  let give: (value: Response) => void = () => {};
  const promise = new Promise<Response>(done => { give = done; });
  return { answer: () => promise, release: () => act(async () => { give(response); }) };
}

const initialWidth = window.innerWidth;
function setWidth(width: number): void {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: width });
}

const store = () => useSettingsStore.getState();
const applyButton = (): HTMLElement => screen.getByTestId('settings-topbar-apply');
const statusText = (): string => screen.queryByTestId('settings-status-message')?.textContent ?? '';
const edit = (fieldId: string, value: string): void => {
  fireEvent.change(screen.getByTestId(`field-text-${fieldId}`), { target: { value } });
};
const bandNames = (): Array<string | null> =>
  within(screen.getByRole('navigation', { name: 'Ship navigation' })).getAllByRole('button').map(button => button.textContent);

async function openSettings(): Promise<void> {
  await act(async () => { await store().openSettings(); });
}

async function mountSettings(): Promise<void> {
  render(<><ShipNav /><SettingsPanel /></>);
  await openSettings();
  expect(reads).toBe(1);
}

/** Asks the page to go, as a reload does; true when the page refused, which is when a browser asks the Captain. */
function leave(): boolean {
  const event = new Event('beforeunload', { cancelable: true });
  window.dispatchEvent(event);
  return event.defaultPrevented;
}

function resetStores(): void {
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  useStore.setState(useStore.getInitialState(), true);
}

beforeEach(() => {
  readAnswers = [];
  saveAnswers = [];
  reads = 0;
  saves = [];
  setWidth(1440);
  resetStores();
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    if (String(input) !== '/api/config') return json({}, 404);
    if (init?.method === 'POST') {
      saves.push(JSON.parse(String(init.body)).patch);
      return (saveAnswers.shift() ?? applied)();
    }
    reads += 1;
    return (readAnswers.shift() ?? served)();
  }));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  resetStores();
  setWidth(initialWidth);
});

describe('BF-1126: what an APPLY leaves in the draft', () => {
  it.each([
    {
      moment: 'the save token is read', response: served, out: { reads: 2, saves: 0 },
      route: (answer: Answer): void => {
        useSettingsStore.setState({ csrfFetchedAt: 0 });
        readAnswers.push(answer);
        saveAnswers.push(restart);
      },
      status: 'restart_required', text: RESTART,
    },
    {
      moment: 'the save is out', response: applied, out: { reads: 1, saves: 1 },
      route: (answer: Answer): void => {
        saveAnswers.push(answer);
        readAnswers.push(() => json({ error: 'down' }, 503));
      },
      status: 'success', text: `${APPLIED} Could not reload the values (config GET failed: 503).`,
    },
    {
      moment: 'the new values are read', response: served, out: { reads: 2, saves: 1 },
      route: (answer: Answer): void => { readAnswers.push(answer); },
      status: 'success', text: APPLIED,
    },
  ])('D-1 a field edited while $moment stays, and the next APPLY saves it', async ({ response, out, route, status, text }) => {
    await mountSettings();
    edit('system.name', 'Renamed');
    const held = hold(response());
    route(held.answer);
    try {
      fireEvent.click(applyButton());
      await waitFor(() => expect({ reads, saves: saves.length }).toEqual(out));
      edit('system.version', '2');
    } finally {
      await held.release();
    }
    await waitFor(() => expect(store().applyStatus).toBe(status));
    expect(saves).toEqual([{ system: { name: 'Renamed' } }]);

    expect(store().draft).toEqual({ 'system.version': '2' });
    expect(store().draftCount).toBe(1);
    await waitFor(() => expect(statusText()).toBe(`${text} ${NOTE}`));

    fireEvent.click(applyButton());
    await waitFor(() => expect(store().draftCount).toBe(0));
    expect(saves[1]).toEqual({ system: { version: '2' } });
    expect(store().applyMessage).not.toContain(NOTE);
  });

  it('D-2 a field that was sent and then edited again keeps the newer value', async () => {
    await mountSettings();
    edit('system.name', 'First');
    const held = hold(restart());
    saveAnswers.push(held.answer);
    try {
      fireEvent.click(applyButton());
      await waitFor(() => expect(saves).toEqual([{ system: { name: 'First' } }]));
      edit('system.name', 'Second');
    } finally {
      await held.release();
    }
    await waitFor(() => expect(store().applyStatus).toBe('restart_required'));

    expect(store().draft).toEqual({ 'system.name': 'Second' });
    expect(screen.getByTestId('field-text-system.name')).toHaveValue('Second');
    expect(store().applyMessage).toBe(`${RESTART} ${NOTE}`);
  });

  it('D-3 a field changed and changed back to the value that was sent is saved', async () => {
    await mountSettings();
    edit('system.name', 'First');
    const held = hold(restart());
    saveAnswers.push(held.answer);
    try {
      fireEvent.click(applyButton());
      await waitFor(() => expect(saves).toHaveLength(1));
      edit('system.name', 'Second');
      edit('system.name', 'First');
      expect(store().draft).toEqual({ 'system.name': 'First' });
    } finally {
      await held.release();
    }
    await waitFor(() => expect(store().applyStatus).toBe('restart_required'));

    expect(store().draft).toEqual({});
    expect(store().draftCount).toBe(0);
    expect(store().applyMessage).toBe(RESTART);
  });
});

describe('BF-1126: an APPLY that runs', () => {
  it('P-1 is shown on APPLY and in the status bar, also in a panel closed and opened again, until its outcome', async () => {
    await mountSettings();
    edit('system.name', 'Renamed');
    const held = hold(restart());
    saveAnswers.push(() => json({ error: 'write_failed' }, 500), held.answer);
    fireEvent.click(applyButton());
    await waitFor(() => expect(statusText()).toBe('APPLY failed (500): write_failed'));
    try {
      fireEvent.click(applyButton());
      await waitFor(() => expect(saves).toHaveLength(2));

      expect(applyButton()).toHaveAttribute('aria-busy', 'true');
      expect(statusText()).toBe('APPLY in progress…');
      fireEvent.click(applyButton());
      act(() => { store().closeSettings(); });
      expect(screen.queryByTestId('settings-panel')).toBeNull();
      await openSettings();
      expect(applyButton()).toHaveAttribute('aria-busy', 'true');
      expect(statusText()).toBe('APPLY in progress…');
    } finally {
      await held.release();
    }
    await waitFor(() => expect(applyButton()).not.toHaveAttribute('aria-busy'));
    expect(saves).toHaveLength(2);
    expect(applyButton()).toBeDisabled();
    expect(statusText()).toBe(RESTART);
  });

  it('P-2 keeps APPLY focusable when DISCARD empties the draft meanwhile', async () => {
    await mountSettings();
    edit('system.name', 'Renamed');
    const held = hold(restart());
    saveAnswers.push(held.answer);
    try {
      fireEvent.click(applyButton());
      await waitFor(() => expect(saves).toHaveLength(1));
      fireEvent.click(screen.getByTestId('settings-topbar-discard'));
      expect(store().draftCount).toBe(0);

      expect(applyButton()).not.toBeDisabled();
      expect(applyButton()).toHaveAttribute('aria-busy', 'true');
    } finally {
      await held.release();
    }
    await waitFor(() => expect(applyButton()).toBeDisabled());
  });
});

describe('BF-1241: a discard while an APPLY runs', () => {
  const RUNNING = 'APPLY in progress…';
  const DISCARDED = 'APPLY in progress… Discarding does not stop it.';
  const GOES_ON = ' An APPLY is running; discarding does not stop it.';
  const SENT = [{ system: { name: 'Renamed' } }];

  const press = (testId: string): void => { fireEvent.click(screen.getByTestId(testId)); };
  /** The strip's accessible name, which is its message; empty when no strip is shown. */
  const stripName = (): string => screen.queryByTestId('settings-close-confirm')?.getAttribute('aria-label') ?? '';
  /** Every `fetch` call, for any address. */
  const asked = (): string[] => vi.mocked(fetch).mock.calls.map(([input, init]) => `${init?.method ?? 'GET'} ${String(input)}`);
  const READ = 'GET /api/config';
  const READ_AND_SAVE = [READ, 'POST /api/config'];

  /** Edits the name, presses APPLY, runs `during` while the save is out, and then lets the save end with `response`. */
  async function whileApplyRuns(response: Response, during: () => void | Promise<void>): Promise<void> {
    await mountSettings();
    edit('system.name', 'Renamed');
    const held = hold(response);
    saveAnswers.push(held.answer);
    try {
      press('settings-topbar-apply');
      await waitFor(() => expect(saves).toEqual(SENT));
      expect(asked()).toEqual(READ_AND_SAVE);
      expect(statusText()).toBe(RUNNING);
      await during();
    } finally {
      await held.release();
    }
    await waitFor(() => expect(applyButton()).not.toHaveAttribute('aria-busy'));
    expect(saves).toEqual(SENT);
    expect(asked()).toEqual(READ_AND_SAVE);
  }

  it('S-1 DISCARD says that the APPLY goes on, until the next edit or the outcome', async () => {
    await whileApplyRuns(restart(), () => {
      press('settings-topbar-discard');
      expect(store().draftCount).toBe(0);
      expect(statusText()).toBe(DISCARDED);

      edit('system.name', 'Again');
      expect(store().draft).toEqual({ 'system.name': 'Again' });
      expect(statusText()).toBe(RUNNING);

      press('settings-topbar-discard');
      expect(store().draftCount).toBe(0);
      expect(statusText()).toBe(DISCARDED);
    });
    expect(statusText()).toBe(RESTART);
  });

  it('S-2 the close strip says it before Discard and close, and the status bar when Settings is opened again', async () => {
    await whileApplyRuns(restart(), async () => {
      press('settings-topbar-close');
      expect(stripName()).toBe(`Discard 1 unsaved change?${GOES_ON}`);

      press('settings-close-confirm-confirm');
      expect(screen.queryByTestId('settings-panel')).toBeNull();
      expect(store().draftCount).toBe(0);
      await openSettings();
      expect(stripName()).toBe('');
      expect(statusText()).toBe(DISCARDED);
    });
    expect(statusText()).toBe(RESTART);
  });

  it.each<[string, () => Response]>([
    ['saved', restart],
    ['refused', () => json({ error: 'write_failed' }, 500)],
  ])('S-3 [%s] a strip that is still open when the APPLY ends no longer says it', async (_outcome, response) => {
    await whileApplyRuns(response(), () => {
      edit('system.name', 'Again');
      press('settings-topbar-close');
      expect(stripName()).toBe(`Discard 1 unsaved change?${GOES_ON}`);
    });
    expect(stripName()).toBe('Discard 1 unsaved change?');
  });

  it('S-4 with no APPLY running, the strip only asks and DISCARD leaves no message', async () => {
    await mountSettings();
    edit('system.name', 'Renamed');
    expect(store().applying).toBe(false);
    expect(asked()).toEqual([READ]);

    press('settings-topbar-close');
    expect(stripName()).toBe('Discard 1 unsaved change?');
    press('settings-topbar-discard');
    expect(store().draftCount).toBe(0);
    expect([stripName(), statusText()]).toEqual(['', '']);
    expect(asked()).toEqual([READ]);
  });
});

describe('BF-1126: a page with an unsaved Settings draft', () => {
  it('U-1 refuses to go while the draft holds a field, with Settings shown or closed, and not after DISCARD', async () => {
    await mountSettings();
    expect(leave()).toBe(false);

    edit('system.name', 'Renamed');
    expect(leave()).toBe(true);
    act(() => { store().closeSettings(); });
    expect(screen.queryByTestId('settings-panel')).toBeNull();
    expect(leave()).toBe(true);

    await openSettings();
    fireEvent.click(screen.getByTestId('settings-topbar-discard'));
    expect(store().draftCount).toBe(0);
    expect(leave()).toBe(false);
  });

  it('U-2 refuses to go while an APPLY runs, and not once it saved the draft', async () => {
    await mountSettings();
    edit('system.name', 'Renamed');
    const held = hold(restart());
    saveAnswers.push(held.answer);
    try {
      fireEvent.click(applyButton());
      await waitFor(() => expect(saves).toHaveLength(1));
      expect(leave()).toBe(true);
    } finally {
      await held.release();
    }
    await waitFor(() => expect(store().draftCount).toBe(0));
    await waitFor(() => expect(leave()).toBe(false));
  });

  it('N-1 is named on the band while Settings is closed, also in the Navigate list', async () => {
    await mountSettings();
    edit('system.name', 'Renamed');
    expect(bandNames()).toEqual(['Crew', 'Conversations', 'Work', 'Knowledge', 'Settings']);

    act(() => { store().closeSettings(); });
    expect(bandNames()).toEqual(['Crew', 'Conversations', 'Work', 'Knowledge', 'Settings · unsaved']);

    setWidth(390);
    act(() => { window.dispatchEvent(new Event('resize')); });
    fireEvent.click(screen.getByRole('button', { name: 'Navigate' }));
    expect(bandNames()).toEqual(['Conversations', 'Navigate', 'Crew', 'Work', 'Knowledge', 'Settings · unsaved']);

    act(() => { store().discardDraft(); });
    expect(bandNames()).toEqual(['Conversations', 'Navigate', 'Crew', 'Work', 'Knowledge', 'Settings']);
  });
});
