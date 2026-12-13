/**
 * AD-1312 S3 (S3-D7, S3-D8, S3-D11, S3-D14, S3-D15), section 6.5: the panel's rect, lifecycle, confirm strip, YAML layer and
 * read status. One tree: a band stand-in and the real SettingsPanel over the real stores, with fetch stubbed per case and
 * answering with real Response objects. The rendered components write the settings store only (the top bar reads the camera
 * store and the panel reads the main store's bridgeOpen, which a case seeds), so those two stores, innerWidth and fetch are
 * put back after each case. A focus case asserts its premise (the element was document.activeElement) before the press that
 * can remove it, and a held request is always released, so the store's one-save-at-a-time flag never leaks into the next case.
 */
import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import SettingsPanel from '../SettingsPanel';
import { useSettingsStore } from '../../../store/useSettingsStore';
import type { ConfigSnapshot, FieldDescriptorDTO } from '../../../store/useSettingsStore';
import { useStore } from '../../../store/useStore';

function field(fieldId: string, label: string, kind: FieldDescriptorDTO['kind'], enumValues: string[] = []): FieldDescriptorDTO {
  return { field_id: fieldId, label, kind, enum_values: enumValues, description: '', hot_reload: false };
}

const SNAPSHOT: ConfigSnapshot = {
  config: { system: { name: 'ProbOS', log_level: 'INFO' }, memory: { max_episodes: 100 } },
  secret_present: {},
  sections: [
    {
      section_id: 'system', label: 'System', glyph: '◇', domain: 'Core', description: 'System section.',
      fields: [field('system.name', 'Process name', 'text'), field('system.log_level', 'Log level', 'enum', ['INFO', 'DEBUG'])],
    },
    {
      section_id: 'memory', label: 'Memory', glyph: '◇', domain: 'Core', description: 'Memory section.',
      fields: [field('memory.max_episodes', 'Max episodes', 'int')],
    },
  ],
  domain_counts: { Core: 2 },
  domain_order: ['Core'],
  section_count: 2,
  config_path: '/tmp/system.yaml',
  uptime_seconds: 1,
  csrf_token: 'fake-token-abc',
};

const YAML_TEXT = 'system:\n  name: ProbOS\n';
// jsdom's computed style has no border shorthand, so toHaveStyle cannot read it: the inline value is compared as jsdom serializes it.
const AMBER_BORDER = '1px solid rgb(240, 176, 96)';

const jsonResponse = (body: unknown, status = 200): Response =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

interface Held { promise: Promise<Response>; release: (response: Response) => void }
const holds: Held[] = [];

/** A request the case answers by hand; afterEach releases any it left pending. */
function hold(): Held {
  let release: (response: Response) => void = () => {};
  const promise = new Promise<Response>(done => { release = done; });
  const held = { promise, release };
  holds.push(held);
  return held;
}

interface Routes {
  read?: () => Response | Promise<Response>;
  save?: () => Response | Promise<Response>;
}

/** GET /api/config answers the snapshot, POST /api/config a plain 200, and every call builds a new Response. */
function stubFetch(routes: Routes = {}): void {
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const url = String(input);
    if (url === '/api/config/yaml') return new Response(YAML_TEXT, { status: 200 });
    if (url !== '/api/config') return jsonResponse({}, 404);
    if (init?.method === 'POST') return routes.save ? routes.save() : jsonResponse({ restart_required: false });
    return routes.read ? routes.read() : jsonResponse(SNAPSHOT);
  }));
}

function Harness(): React.JSX.Element {
  return (
    <>
      <button type="button" id="hxi-nav-settings">Settings</button>
      <button type="button" id="hxi-nav-crew">Crew</button>
      <SettingsPanel />
    </>
  );
}

const initialWidth = window.innerWidth;

function setWidth(width: number): void {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: width });
}

function resizeTo(width: number): void {
  setWidth(width);
  act(() => { window.dispatchEvent(new Event('resize')); });
}

function byId(id: string): HTMLElement {
  const element = document.getElementById(id);
  if (element === null) throw new Error(`no element with id ${id}`);
  return element;
}

/** Renders the band stand-ins and the panel; returns the Settings item. */
function mountBand(width = 1440): HTMLElement {
  setWidth(width);
  render(<Harness />);
  act(() => { window.dispatchEvent(new Event('resize')); });
  return byId('hxi-nav-settings');
}

/** The opener holds focus when Settings opens, as the band item does when it is pressed. */
async function openFrom(opener: HTMLElement): Promise<void> {
  act(() => { opener.focus(); });
  await act(async () => { await useSettingsStore.getState().openSettings(); });
}

function setDrafts(...entries: Array<[string, string | number]>): void {
  act(() => { for (const [fieldId, value] of entries) useSettingsStore.getState().setDraftField(fieldId, value); });
}

function freshToken(): void {
  act(() => { useSettingsStore.setState({ csrfFetchedAt: Date.now() }); });
}

/** One macrotask, so every continuation of an answer that has just landed has run. */
const settle = (): Promise<void> => act(async () => { await new Promise<void>(resolve => setTimeout(resolve, 0)); });

const panel = (): HTMLElement => screen.getByTestId('settings-panel');
const region = (): HTMLElement => screen.getByRole('region', { name: 'Settings resource' });
const closeButton = (): HTMLElement => screen.getByRole('button', { name: 'Close settings' });
const keepEditing = (): HTMLElement => screen.getByRole('button', { name: 'Keep editing' });
const strip = (): HTMLElement => screen.getByTestId('settings-close-confirm');
const stripGone = (): void => { expect(screen.queryByTestId('settings-close-confirm')).toBeNull(); };

function resetStores(): void {
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  useStore.setState(useStore.getInitialState(), true);
}

beforeEach(() => {
  resetStores();
  stubFetch();
});

afterEach(async () => {
  cleanup();
  for (const held of holds.splice(0)) held.release(jsonResponse({}, 500));
  await new Promise<void>(resolve => setTimeout(resolve, 0));
  vi.unstubAllGlobals();
  resetStores();
  setWidth(initialWidth);
});

describe('Settings: rect, lifecycle, confirm strip, YAML layer and read status (AD-1312 S3, 6.5)', () => {
  it('the rect clears the band and the side-by-side Bridge', async () => {
    await openFrom(mountBand(1440));
    const root = panel();

    expect(root.style.position).toBe('fixed');
    expect([root.style.top, root.style.left, root.style.right, root.style.bottom, root.style.zIndex])
      .toEqual(['40px', '0px', '0px', '0px', '30']);

    act(() => { useStore.setState({ bridgeOpen: true }); });
    expect(root.style.right).toBe('380px');
    resizeTo(790);
    expect(root.style.right).toBe('0px');

    // 1280 less the Bridge's 380 is 900 wide: one column. Without the Bridge, 1280 is wide.
    resizeTo(1280);
    expect(root.style.right).toBe('380px');
    expect(screen.getByTestId('field-text-system.name').style.width).toBe('100%');
    act(() => { useStore.setState({ bridgeOpen: false }); });
    expect(root.style.right).toBe('0px');
    expect(screen.getByTestId('field-text-system.name').style.width).toBe('320px');
  });

  it('opening moves focus into the panel', async () => {
    const band = mountBand();
    act(() => { band.focus(); });
    // Premise: focus starts on the band item, so a move into the panel is the lifecycle's.
    expect(document.activeElement).toBe(band);

    await act(async () => { await useSettingsStore.getState().openSettings(); });

    expect(document.activeElement).toBe(panel());
    expect(panel().tabIndex).toBe(-1);
  });

  it('with no draft, Close and Escape close and focus returns', async () => {
    const user = userEvent.setup();
    const band = mountBand();
    const crew = byId('hxi-nav-crew');

    await openFrom(band);
    expect(document.activeElement).toBe(panel());
    await user.keyboard('{Escape}');
    expect(screen.queryByTestId('settings-panel')).toBeNull();
    expect(band).toHaveFocus();

    await openFrom(band);
    expect(closeButton()).toHaveAttribute('data-testid', 'settings-topbar-close');
    act(() => { closeButton().focus(); });
    // Premise: the pressed control holds focus, so its panel unmounting under it is what would drop it.
    expect(closeButton()).toHaveFocus();
    await user.click(closeButton());
    expect(screen.queryByTestId('settings-panel')).toBeNull();
    expect(band).toHaveFocus();

    // A third time, from a button that is then removed: the fallback is the band's Settings item, not another item.
    const other = render(<button type="button">Opener</button>);
    const opener = other.getByRole('button', { name: 'Opener' });
    await openFrom(opener);
    other.unmount();
    expect(opener.isConnected).toBe(false);
    expect(document.activeElement).toBe(panel());
    await user.keyboard('{Escape}');
    expect(screen.queryByTestId('settings-panel')).toBeNull();
    expect(band).toHaveFocus();
    expect(crew).not.toHaveFocus();
  });

  it('the read status', async () => {
    const answer = hold();
    stubFetch({ read: () => answer.promise });
    const band = mountBand();
    act(() => { band.focus(); });
    act(() => { void useSettingsStore.getState().openSettings(); });

    // The first read is held: nothing is loaded and the region says so.
    expect(useSettingsStore.getState().snapshot).toBeNull();
    expect(within(region()).getByRole('status', { name: 'Settings status' })).toHaveTextContent(/^Settings: Loading\.$/);

    await act(async () => { answer.release(jsonResponse({ error: 'down' }, 503)); });

    const status = await within(region()).findByRole('status', { name: 'Settings status' });
    await waitFor(() => expect(status).toHaveTextContent(/^Settings: Unavailable\. Retry the request\.$/));
    expect(within(region()).getByRole('button', { name: 'Retry Settings' })).toBeInTheDocument();
    expect(useSettingsStore.getState().snapshot).toBeNull();
    expect(panel()).not.toHaveTextContent(/Loading/);
  });

  it('with a draft, Close shows the strip and focuses Keep editing', async () => {
    const user = userEvent.setup();
    await openFrom(mountBand());
    setDrafts(['system.name', 'Renamed'], ['memory.max_episodes', 5]);

    await user.click(closeButton());

    const shown = strip();
    expect(screen.getByRole('group', { name: 'Discard 2 unsaved changes?' })).toBe(shown);
    expect(keepEditing()).toHaveFocus();
    expect(useSettingsStore.getState().open).toBe(true);
    expect(useSettingsStore.getState().draftCount).toBe(2);

    // The repeated request (4.9 row 3): the same strip stays, and focus stays on the pressed control.
    await user.tab({ shift: true });
    expect(closeButton()).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(screen.getAllByTestId('settings-close-confirm')).toHaveLength(1);
    expect(strip()).toBe(shown);
    expect(closeButton()).toHaveFocus();

    // One draft: the singular.
    await user.click(keepEditing());
    stripGone();
    act(() => { useSettingsStore.getState().discardDraft(); });
    setDrafts(['system.name', 'Once']);
    await user.click(closeButton());
    expect(screen.getByRole('group', { name: 'Discard 1 unsaved change?' })).toBe(strip());
  });

  it('Keep editing hides the strip and puts focus on Close', async () => {
    const user = userEvent.setup();
    await openFrom(mountBand());
    setDrafts(['system.name', 'Renamed']);
    await user.click(closeButton());
    // Premise: the pressed control holds focus, so the strip unmounting under it is what would drop it.
    expect(keepEditing()).toHaveFocus();

    await user.keyboard('{Enter}');

    stripGone();
    expect(closeButton()).toHaveFocus();
    expect(document.activeElement).not.toBe(document.body);
    expect(useSettingsStore.getState().draftCount).toBe(1);
    expect(useSettingsStore.getState().open).toBe(true);
  });

  it('Discard and close discards, closes and returns focus', async () => {
    const user = userEvent.setup();
    const band = mountBand();
    await openFrom(band);
    setDrafts(['system.name', 'Renamed'], ['memory.max_episodes', 5]);
    await user.click(closeButton());
    await user.tab();
    // Premise: the pressed control holds focus before the panel goes.
    expect(screen.getByRole('button', { name: 'Discard and close' })).toHaveFocus();

    await user.keyboard('{Enter}');

    expect(useSettingsStore.getState().draftCount).toBe(0);
    expect(screen.queryByTestId('settings-panel')).toBeNull();
    expect(band).toHaveFocus();
  });

  it('Escape asks and Escape answers', async () => {
    const user = userEvent.setup();
    await openFrom(mountBand());
    setDrafts(['system.name', 'Renamed'], ['memory.max_episodes', 5]);
    const input = screen.getByTestId('field-text-system.name');
    await user.click(input);
    expect(input).toHaveFocus();

    await user.keyboard('{Escape}');

    expect(strip()).toBeInTheDocument();
    expect(useSettingsStore.getState().open).toBe(true);
    expect(panel()).toBeInTheDocument();
    // Premise: Keep editing holds focus, so the next Escape is heard inside the strip.
    expect(keepEditing()).toHaveFocus();

    await user.keyboard('{Escape}');

    stripGone();
    expect(closeButton()).toHaveFocus();
    expect(useSettingsStore.getState().open).toBe(true);
    expect(panel()).toBeInTheDocument();
  });

  it('the YAML view is an inner layer', async () => {
    const user = userEvent.setup();
    await openFrom(mountBand());
    setDrafts(['system.name', 'Renamed'], ['memory.max_episodes', 5]);
    const viewYaml = screen.getByTestId('settings-topbar-view-yaml');
    const openEditor = screen.getByTestId('settings-open-yaml');
    const yamlText = (): HTMLElement => screen.getByTestId('settings-yaml-pre');

    await user.click(viewYaml);
    expect(screen.getByRole('button', { name: 'Close YAML' })).toHaveFocus();
    await waitFor(() => expect(yamlText()).toHaveTextContent(/name: ProbOS/));

    await user.keyboard('{Escape}');
    expect(screen.queryByTestId('settings-yaml-modal')).toBeNull();
    expect(panel()).toBeInTheDocument();
    stripGone();
    expect(viewYaml).toHaveFocus();

    await user.click(openEditor);
    expect(screen.getByRole('button', { name: 'Close YAML' })).toHaveFocus();
    await waitFor(() => expect(yamlText()).toHaveTextContent(/name: ProbOS/));
    await user.keyboard('{Escape}');
    expect(screen.queryByTestId('settings-yaml-modal')).toBeNull();
    expect(panel()).toBeInTheDocument();
    stripGone();
    expect(openEditor).toHaveFocus();

    await user.click(viewYaml);
    expect(screen.getByRole('button', { name: 'Close YAML' })).toHaveFocus();
    await waitFor(() => expect(yamlText()).toHaveTextContent(/name: ProbOS/));
    await user.keyboard('{Enter}');
    expect(screen.queryByTestId('settings-yaml-modal')).toBeNull();
    expect(viewYaml).toHaveFocus();
  });

  it('Retry keeps focus on the Settings region', async () => {
    const user = userEvent.setup();
    const retried = hold();
    let reads = 0;
    stubFetch({ read: () => { reads += 1; return reads === 1 ? jsonResponse({ error: 'down' }, 503) : retried.promise; } });
    await openFrom(mountBand());
    const retry = await within(region()).findByRole('button', { name: 'Retry Settings' });
    act(() => { retry.focus(); });
    // Premise: the pressed control holds focus, so its unmounting under the held read is what would drop it.
    expect(retry).toHaveFocus();

    await user.keyboard('{Enter}');

    expect(reads).toBe(2);
    expect(within(region()).queryByRole('button', { name: 'Retry Settings' })).toBeNull();
    expect(within(region()).getByRole('status', { name: 'Settings status' })).toHaveTextContent(/^Settings: Loading\.$/);
    expect(region()).toHaveFocus();

    await act(async () => { retried.release(jsonResponse(SNAPSHOT)); });
    const sidebar = await screen.findByTestId('settings-sidebar');
    expect(region()).toContainElement(sidebar);
    expect(region()).toHaveFocus();
  });

  it('the top bar wraps, and the strip never outlives its reason', async () => {
    const user = userEvent.setup();
    const band = mountBand();
    await openFrom(band);
    const nameInput = screen.getByTestId('field-text-system.name');
    const discard = screen.getByTestId('settings-topbar-discard');
    const apply = screen.getByTestId('settings-topbar-apply');

    const bar = screen.getByTestId('settings-topbar-view-yaml').parentElement;
    expect(bar).toContainElement(closeButton());
    expect(bar?.style.flexWrap).toBe('wrap');
    for (const button of [screen.getByTestId('settings-topbar-view-yaml'), discard, apply]) {
      expect(button.tagName).toBe('BUTTON');
      expect(button.style.minHeight).toBe('24px');
    }
    expect(discard).toBeDisabled();
    expect(apply).toBeDisabled();

    // A host close with the strip shown: the reopened panel shows no strip and keeps the draft.
    expect(nameInput.style.border).not.toBe(AMBER_BORDER);
    setDrafts(['system.name', 'Renamed'], ['memory.max_episodes', 5]);
    await user.click(closeButton());
    expect(strip()).toBeInTheDocument();
    act(() => { useSettingsStore.getState().closeSettings(); });
    expect(screen.queryByTestId('settings-panel')).toBeNull();
    await openFrom(band);
    stripGone();
    expect(useSettingsStore.getState().draftCount).toBe(2);
    expect(screen.getByText('unsynced (2 drafts)')).toBeInTheDocument();
    expect(screen.getByTestId('field-text-system.name').style.border).toBe(AMBER_BORDER);

    // DISCARD in the top bar, with the strip shown, removes the strip.
    await user.click(closeButton());
    expect(strip()).toBeInTheDocument();
    await user.click(screen.getByTestId('settings-topbar-discard'));
    stripGone();
    expect(useSettingsStore.getState().draftCount).toBe(0);

    // A stale request never fires later. Premise: the strip was shown above, so `confirming` was true before DISCARD,
    // and DISCARD's handler left focus on the region.
    expect(region()).toHaveFocus();
    setDrafts(['system.name', 'Edited after discard']);
    expect(useSettingsStore.getState().draftCount).toBe(1);
    stripGone();
    expect(region()).toHaveFocus();

    // The same after a saved APPLY with the strip shown.
    stubFetch({ save: () => jsonResponse({ restart_required: false }) });
    freshToken();
    await user.click(closeButton());
    expect(strip()).toBeInTheDocument();                       // premise: confirming is true
    const applyNow = screen.getByTestId('settings-topbar-apply');  // the host close and reopen above remounted the panel
    act(() => { applyNow.focus(); });
    expect(applyNow).toHaveFocus();                            // premise
    await user.keyboard('{Enter}');
    await waitFor(() => expect(useSettingsStore.getState().draftCount).toBe(0));
    expect(useSettingsStore.getState().applyStatus).toBe('success');  // premise: the save cleared the draft
    await waitFor(() => expect(region()).toHaveFocus());
    stripGone();
    setDrafts(['system.name', 'Edited after apply']);
    expect(useSettingsStore.getState().draftCount).toBe(1);
    stripGone();
    expect(region()).toHaveFocus();
  });

  it('DISCARD and a saved APPLY leave focus on the Settings region', async () => {
    const user = userEvent.setup();
    await openFrom(mountBand());
    const discard = screen.getByTestId('settings-topbar-discard');
    const apply = screen.getByTestId('settings-topbar-apply');

    setDrafts(['system.name', 'Renamed']);
    act(() => { discard.focus(); });
    // Premise: DISCARD holds focus when its press empties the draft and disables it.
    expect(discard).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(useSettingsStore.getState().draftCount).toBe(0);
    expect(discard).toBeDisabled();
    expect(region()).toHaveFocus();

    stubFetch({ save: () => jsonResponse({ restart_required: false }) });
    setDrafts(['system.name', 'Renamed again']);
    freshToken();
    act(() => { apply.focus(); });
    expect(apply).toHaveFocus();
    await user.keyboard('{Enter}');
    await waitFor(() => expect(useSettingsStore.getState().draftCount).toBe(0));
    await waitFor(() => expect(region()).toHaveFocus());
    expect(useSettingsStore.getState().applyStatus).toBe('success');
  });

  it('APPLY moves focus only when the save cleared the draft and focus had not moved to another control', async () => {
    const user = userEvent.setup();
    await openFrom(mountBand());
    const apply = screen.getByTestId('settings-topbar-apply');
    const press = async (): Promise<void> => {
      act(() => { apply.focus(); });
      // Premise: APPLY holds focus when it is pressed.
      expect(apply).toHaveFocus();
      await user.keyboard('{Enter}');
    };

    // (a) A refused save keeps the draft, and focus stays on APPLY.
    stubFetch({ save: () => jsonResponse({ errors: [{ loc: ['system', 'name'], msg: 'bad value', type: 'value_error' }] }, 422) });
    setDrafts(['system.name', 'Renamed']);
    freshToken();
    await press();
    await waitFor(() => expect(useSettingsStore.getState().applyStatus).toBe('rejected'));
    await settle();
    expect(useSettingsStore.getState().draftCount).toBe(1);
    expect(apply).toHaveFocus();

    // (b) Focus the user moved to another control while the save was out stays there.
    const answerB = hold();
    stubFetch({ save: () => answerB.promise });
    freshToken();
    await press();
    const search = screen.getByTestId('settings-search');
    await user.click(search);
    expect(search).toHaveFocus();
    await act(async () => { answerB.release(jsonResponse({ restart_required: true })); });
    await waitFor(() => expect(useSettingsStore.getState().draftCount).toBe(0));
    await settle();
    expect(search).toHaveFocus();

    // (c) Fallen focus, the browser's case: jsdom keeps a focused button as activeElement until it is blurred.
    const answerC = hold();
    stubFetch({ save: () => answerC.promise });
    setDrafts(['system.name', 'Renamed once more']);
    freshToken();
    await press();
    if (document.activeElement instanceof HTMLElement) document.activeElement.blur();
    expect(document.activeElement).toBe(document.body);
    await act(async () => { answerC.release(jsonResponse({ restart_required: true })); });
    await waitFor(() => expect(useSettingsStore.getState().draftCount).toBe(0));
    await waitFor(() => expect(region()).toHaveFocus());
  });

  it('a close while the YAML view is open leaves no YAML view on reopen', async () => {
    const user = userEvent.setup();
    const band = mountBand();
    await openFrom(band);

    await user.click(screen.getByTestId('settings-topbar-view-yaml'));
    // Premise: the YAML view is open and holds focus when Settings is closed under it.
    expect(screen.getByRole('button', { name: 'Close YAML' })).toHaveFocus();
    await waitFor(() => expect(screen.getByTestId('settings-yaml-pre')).toHaveTextContent(/name: ProbOS/));

    act(() => { useSettingsStore.getState().closeSettings(); });
    expect(screen.queryByTestId('settings-panel')).toBeNull();
    await openFrom(band);

    expect(screen.queryByTestId('settings-yaml-modal')).toBeNull();
    expect(useSettingsStore.getState().yamlOpen).toBe(false);
    expect(document.activeElement).toBe(panel());
    await user.keyboard('{Escape}');
    expect(screen.queryByTestId('settings-panel')).toBeNull();
  });

  it('the stacked panel is a column with a focus region and a height-capped section list', async () => {
    const initialHeight = window.innerHeight;
    Object.defineProperty(window, 'innerHeight', { configurable: true, value: 844 });
    try {
      await openFrom(mountBand(390));
      const sidebar = screen.getByTestId('settings-sidebar');
      // Premise: the sidebar is inside the region and the window is 390 by 844, so the panel loaded and read that window.
      expect(region()).toContainElement(sidebar);
      expect([window.innerWidth, window.innerHeight]).toEqual([390, 844]);

      expect(region()).toHaveAttribute('data-hxi-focus');
      expect(region().style.flexDirection).toBe('column');
      // The contract's formula for an 844 px high window: Math.max(160, Math.round(0.4 * (844 - 40))) is 322.
      expect(sidebar.style.maxHeight).toBe('322px');
    } finally {
      Object.defineProperty(window, 'innerHeight', { configurable: true, value: initialHeight });
    }
  });

  it('the top bar keeps a 6px row gap and its three buttons never wrap their labels', async () => {
    await openFrom(mountBand());
    const viewYaml = screen.getByTestId('settings-topbar-view-yaml');
    const bar = viewYaml.parentElement;
    // Premise: the parent holds the Close button, so it is the top bar.
    expect(bar).toContainElement(closeButton());

    expect(bar?.style.rowGap).toBe('6px');
    for (const button of [viewYaml, screen.getByTestId('settings-topbar-discard'), screen.getByTestId('settings-topbar-apply')]) {
      expect(button.style.whiteSpace).toBe('nowrap');
    }
  });

  it('a key other than Escape leaves the YAML view open', async () => {
    const user = userEvent.setup();
    await openFrom(mountBand());

    await user.click(screen.getByTestId('settings-topbar-view-yaml'));
    const modal = screen.getByTestId('settings-yaml-modal');
    const closeYaml = screen.getByRole('button', { name: 'Close YAML' });
    // Premise: the YAML view is open and Close YAML holds focus, so the view hears the key below.
    expect(modal).toBeInTheDocument();
    expect(closeYaml).toHaveFocus();
    await waitFor(() => expect(screen.getByTestId('settings-yaml-pre')).toHaveTextContent(/name: ProbOS/));

    await user.keyboard('a');

    expect(screen.getByTestId('settings-yaml-modal')).toBe(modal);
    expect(useSettingsStore.getState().yamlOpen).toBe(true);
    expect(closeYaml).toHaveFocus();
  });

  it('a window that reports no finite width reads as the narrowest layout', async () => {
    await openFrom(mountBand(Number.NaN));
    // Premise: the panel reads a width of NaN and Settings is open, so the layout below comes from the guard.
    expect(window.innerWidth).toBeNaN();
    expect(region()).toBeInTheDocument();

    // A width of 0 is narrower than every threshold (SETTINGS_STACK_BELOW), so the section list stacks above the fields.
    expect(region().style.flexDirection).toBe('column');
  });
});
