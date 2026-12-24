# BF-1126 -- A Settings edit made while an APPLY runs stays in the draft, and a page with an unsaved Settings draft asks before it reloads or closes (#2034 F197, F192)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-23
**Status:** Ready for review. Written against `refs/review/w4-base` `86ec247c13ea340430b04e7a70116b4c0b93faf5`. If a blob differs from §15 at the build base, re-anchor mechanically, and ask the Architect if a design point moves.
**Dependencies:** none in code. No file of this change is in the pull request of BF-1121, BF-1122 and BF-1123.
**Estimated tests:** §4. 12 new test instances (11 red, 1 green guard) in 2 new test files and 1 existing one.
**Save as:** `prompts/bf-1126-settings-draft-survives-an-apply-and-a-reload-asks.md`

## 0. Scope

**In scope (UI only):** what a successful APPLY clears, the sign that an APPLY runs, the question before a page with an unsaved Settings draft goes, the marker on the band, and the two page teardowns that question would otherwise trigger.

Files:
- production:
  - `ui/src/store/useSettingsStore.ts`
  - `ui/src/components/settings/SettingsTopBar.tsx`
  - `ui/src/components/settings/SettingsPanel.tsx`
  - `ui/src/components/shell/ShipNav.tsx`
  - `ui/src/App.tsx`
  - `ui/src/audio/transformersStt.ts`
  - `ui/src/hooks/useCameraStream.ts` (one comment line)
- tests:
  - `ui/src/components/settings/__tests__/SettingsDraft.bf1126.test.tsx` (new)
  - `ui/src/__tests__/App.unload.bf1126.test.tsx` (new)
  - `ui/src/audio/__tests__/transformersStt.test.ts`

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `CompactApp.tsx`, `MobileShell.tsx`, `navigation/`, and the shared controls in `components/ui/`;
- the config requests' URLs, headers and bodies, and the token rule of BF-999;
- every other test file, and shipped contracts under `prompts/`.

## 1. Problem (anchors in `86ec247c1`)

1. **F197.** `applyDraft` builds its patch from the draft (`useSettingsStore.ts:284-287`). It can then wait for a token read (`:293`), a POST that is sent again after a 403 (`:308`) and a read of the new values (`:320`). A 200 then empties the whole draft (`:332`, `:342`, `:352`). A field edited during any of those waits goes back to its old value with no word, and the status bar says "in sync".
2. **Nothing shows that an APPLY runs.** The button looks ready, and a second press returns at `:280` and says nothing. The message of an earlier attempt stays on screen.
3. **F192.** The draft lives in memory only. A reload or a closed tab loses it without a question.
4. **A draft outlives the panel** (S3-D9): when another place opens, Settings closes and keeps the draft. Nothing outside the panel shows that.
5. **A question before leaving meets two teardowns.** `App.tsx:73` stops the camera on `beforeunload`, and `transformersStt.ts:957` ends every speech capture on it. Both run even when the Captain then chooses to stay.

## 2. Solution (where another section restates a rule, this section governs)

1. **What a save clears.** A 200 removes from the draft each field whose value is still the one that was sent. Every other field stays, and the count is the number that stays.
2. **The text.** When a field stays, the outcome's message is followed by `What you edited after pressing APPLY is not saved yet. Press APPLY again to save it.` The status bar's count and the enabled APPLY and DISCARD follow from the draft.
3. **While an APPLY runs,** from the press to its outcome:
   - APPLY is the shared Button's `pending`: focusable, `aria-busy`, and a press does nothing. It is not natively disabled, even if DISCARD empties the draft meanwhile.
   - The status bar's message is `APPLY in progress…`, in place of an earlier attempt's message.
   - The fields stay editable.
4. **Where it lives.** `applying` is a field of the settings store and is the only guard against a second save; the module variable goes. It outlives the panel.
5. **The question.** While the draft holds a field, whether Settings is shown or closed, the page refuses `beforeunload`, and the browser asks in its own words. With an empty draft the page has no such listener.
6. **The marker.** While Settings is closed and the draft holds a field, the band's Settings item reads `Settings · unsaved`. Below 900 px that item is inside the Navigate list.
7. **Teardowns.** In the desktop App the camera stops, and the speech module ends its captures and worker, on `pagehide` instead of `beforeunload`. A page that stays keeps them.
8. **At idle (an empty draft, no APPLY running)** the rendered markup is the base's. §12 measures it.

**Rejected:**
- Blocking the fields while an APPLY runs: the requests have no time limit, so the form could stay locked.
- Keeping every field and comparing the draft with the values read back: a restart-required save does not change the running values, so every field would stay unsaved.
- A count in the text: another edit would make it wrong.
- Saving the draft in `sessionStorage`: it would meet a newer snapshot after the reload.
- Opening Settings when the browser asks: it closes the place the Captain chose to stay in (`navigation/host.ts`), and closing Knowledge clears its selected document (`useStore.ts:2212-2218`).
- Setting `returnValue` as well: MDN names it for Chrome and Edge before 119.
- Moving `CompactApp.tsx`'s camera teardown: that shell mounts no `SettingsPanel`, so nothing there refuses the event.

*Decided by the Architect within the delegated envelope:* UI wording, a pending state and store state. No control is weakened.

## 3. The change

### 3.1 `ui/src/store/useSettingsStore.ts`

**SS-E1**
SEARCH:
```ts
  /** AD-1312 S3 (S3-D10): the section an openSettings call asked for, until it is applied. */
  pendingSectionId: string | null;
```
REPLACE:
```ts
  /** AD-1312 S3 (S3-D10): the section an openSettings call asked for, until it is applied. */
  pendingSectionId: string | null;
  /** BF-1126: true while an APPLY runs. One save at a time (BF-999): a press meanwhile sends nothing. */
  applying: boolean;
```

**SS-E2**
SEARCH:
```ts
// BF-999: one save at a time; a press while a save is in flight sends nothing.
let applying = false;
```
REPLACE:
```ts
const UNSAVED_NOTE = 'What you edited after pressing APPLY is not saved yet. Press APPLY again to save it.';

/** BF-1126 (#2034 F197): what a successful save leaves. A field stays in the draft when its value is not the one that was sent. */
function afterSave(
  draft: SettingsState['draft'], sent: SettingsState['draft'], message: string,
): Pick<SettingsState, 'draft' | 'draftCount' | 'applyErrors' | 'applyMessage'> {
  const left = Object.fromEntries(Object.entries(draft).filter(([id, value]) => !Object.is(value, sent[id])));
  const draftCount = Object.keys(left).length;
  return {
    draft: left,
    draftCount,
    applyErrors: [],
    applyMessage: draftCount === 0 ? message : `${message} ${UNSAVED_NOTE}`,
  };
}
```

**SS-E3**
SEARCH:
```ts
  configRead: idleResource<ConfigSnapshot>(CONFIG_IDENTITY),
  pendingSectionId: null,
```
REPLACE:
```ts
  configRead: idleResource<ConfigSnapshot>(CONFIG_IDENTITY),
  pendingSectionId: null,
  applying: false,
```

**SS-E4**
SEARCH:
```ts
    if (applying || !get().snapshot) return;
    applying = true;
    try {
      // Reshape the flat dot-keyed draft into a nested patch dict.
      const patch: Record<string, any> = {};
      for (const [path, value] of Object.entries(get().draft)) {
```
REPLACE:
```ts
    if (get().applying || !get().snapshot) return;
    set({ applying: true });
    try {
      // Reshape the flat dot-keyed draft into a nested patch dict. BF-1126: an edit made from here on is not in it.
      const sent = get().draft;
      const patch: Record<string, any> = {};
      for (const [path, value] of Object.entries(sent)) {
```

**SS-E5**
SEARCH:
```ts
            set({
              applyStatus: status,
              applyMessage: `${applied} Could not reload the values (${fresh}).`,
              applyErrors: [],
              draft: {},
              draftCount: 0,
            });
          } else {
            set({
              snapshot: fresh,
              csrfFetchedAt: Date.now(),
              applyStatus: status,
              applyMessage: applied,
              applyErrors: [],
              draft: {},
              draftCount: 0,
            });
          }
        } else if (resp.status === 200) {
          set({
            restartPending: true,
            applyStatus: 'restart_required',
            applyMessage: 'Restart required to take effect.',
            applyErrors: [],
            draft: {},
            draftCount: 0,
          });
```
REPLACE:
```ts
            set({
              applyStatus: status,
              ...afterSave(get().draft, sent, `${applied} Could not reload the values (${fresh}).`),
            });
          } else {
            set({
              snapshot: fresh,
              csrfFetchedAt: Date.now(),
              applyStatus: status,
              ...afterSave(get().draft, sent, applied),
            });
          }
        } else if (resp.status === 200) {
          set({
            restartPending: true,
            applyStatus: 'restart_required',
            ...afterSave(get().draft, sent, 'Restart required to take effect.'),
          });
```

**SS-E6**
SEARCH:
```ts
    } finally {
      applying = false;
    }
```
REPLACE:
```ts
    } finally {
      set({ applying: false });
    }
```

### 3.2 `ui/src/components/settings/SettingsTopBar.tsx`

**TB-E1**
SEARCH:
```tsx
  const applyDraft = useSettingsStore(s => s.applyDraft);
```
REPLACE:
```tsx
  const applyDraft = useSettingsStore(s => s.applyDraft);
  const applying = useSettingsStore(s => s.applying);
```

**TB-E2**
SEARCH:
```tsx
        onClick={() => { void apply(); }}
        disabled={!dirty}
```
REPLACE:
```tsx
        onClick={() => { void apply(); }}
        disabled={!dirty && !applying}
        pending={applying}
```

**TB-E3**
SEARCH:
```tsx
  const applyMessage = useSettingsStore(s => s.applyMessage);
```
REPLACE:
```tsx
  const applyMessage = useSettingsStore(s => s.applyMessage);
  const applying = useSettingsStore(s => s.applying);
  const message = applying ? 'APPLY in progress…' : applyMessage;
```

**TB-E4**
SEARCH:
```tsx
      {applyMessage && (
        <span data-testid="settings-status-message" style={{ color: STROKE_ENGINEERING }}>
          {applyMessage}
        </span>
      )}
```
REPLACE:
```tsx
      {message && (
        <span data-testid="settings-status-message" style={{ color: STROKE_ENGINEERING }}>
          {message}
        </span>
      )}
```

### 3.3 `ui/src/components/settings/SettingsPanel.tsx`

**SP-E1**
SEARCH:
```tsx
  useEffect(() => { if (!open) setConfirming(false); }, [open]);
```
REPLACE:
```tsx
  useEffect(() => { if (!open) setConfirming(false); }, [open]);
  // BF-1126 (#2034 F192): the draft is in memory only, so a reload or a closed tab loses it. While it holds a field, shown or
  // closed, the browser asks first. The page may stay: what must end only when it goes listens to pagehide.
  const dirty = draftCount > 0;
  useEffect(() => {
    if (!dirty) return;
    const ask = (event: BeforeUnloadEvent): void => { event.preventDefault(); };
    window.addEventListener('beforeunload', ask);
    return () => window.removeEventListener('beforeunload', ask);
  }, [dirty]);
```

### 3.4 `ui/src/components/shell/ShipNav.tsx`

**SN-E1**
SEARCH:
```tsx
  const settingsOpen = useSettingsStore((s) => s.open);
```
REPLACE:
```tsx
  const settingsOpen = useSettingsStore((s) => s.open);
  // BF-1126 (#2034 F192): a closed Settings keeps its draft, and a reload then asks. This says what is unsaved.
  const settingsUnsaved = useSettingsStore((s) => !s.open && s.draftCount > 0);
```

**SN-E2**
SEARCH:
```tsx
        {destination.label}
      </Button>
```
REPLACE:
```tsx
        {settingsUnsaved && destination.id === 'settings' ? `${destination.label} · unsaved` : destination.label}
      </Button>
```

### 3.5 `ui/src/App.tsx`

**AP-E1**
SEARCH:
```tsx
  /* AD-733: release the camera stream on page unload — never leave the
   * MediaStream alive across navigation. */
  useEffect(() => {
    const onUnload = () => { void stopCameraStream(); };
    window.addEventListener('beforeunload', onUnload);
    return () => window.removeEventListener('beforeunload', onUnload);
  }, []);
```
REPLACE:
```tsx
  /* AD-733: release the camera stream on page unload — never leave the
   * MediaStream alive across navigation. BF-1126: on pagehide, because a page
   * that asks on beforeunload (an unsaved Settings draft) may stay. */
  useEffect(() => {
    const onUnload = () => { void stopCameraStream(); };
    window.addEventListener('pagehide', onUnload);
    return () => window.removeEventListener('pagehide', onUnload);
  }, []);
```

### 3.6 `ui/src/audio/transformersStt.ts`

**ST-E1**
SEARCH:
```ts
 * Wired to beforeunload; a newly armed replacement is independent.
```
REPLACE:
```ts
 * Wired to pagehide; a newly armed replacement is independent.
```

**ST-E2**
SEARCH:
```ts
// doesn't keep its WebGPU/wasm allocations alive past the page lifetime.
// Guarded for SSR / non-browser test environments without a real window.
if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
  window.addEventListener('beforeunload', () => {
```
REPLACE:
```ts
// doesn't keep its WebGPU/wasm allocations alive past the page lifetime.
// BF-1126: on pagehide, because a page that asks on beforeunload may stay.
// Guarded for SSR / non-browser test environments without a real window.
if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
  window.addEventListener('pagehide', () => {
```

### 3.7 `ui/src/hooks/useCameraStream.ts`

**CM-E1**
SEARCH:
```ts
 *   - beforeunload: stop unconditionally.
```
REPLACE:
```ts
 *   - page unload: stop unconditionally (App on pagehide, CompactApp on beforeunload).
```

## 4. Tests

**Test files (keys).** A block whose id begins with one of these keys is a test block:

| Test file |
|---|
| T1 `ui/src/audio/__tests__/transformersStt.test.ts` |
| TA `ui/src/__tests__/App.unload.bf1126.test.tsx` (new) |
| TP `ui/src/components/settings/__tests__/SettingsDraft.bf1126.test.tsx` (new) |

**Stages.** Stage `tests` is the blocks annotated `(M1)`, and stage `final` is every block.
- stage `tests` = TP, TA, T1-E1;
- stage `final` = every block (adding SS-E1 to SS-E6, TB-E1 to TB-E4, SP-E1, SN-E1, SN-E2, AP-E1, ST-E1, ST-E2, CM-E1).

**Harness notes.**
- TP mounts the real `ShipNav` and `SettingsPanel` over the real store. Its `fetch` takes the next answer from a list for each GET and each POST, and otherwise answers as the vessel does for an applied save.
- A held request is started inside the `try`, and the `finally` releases it.
- `leave()` dispatches a cancelable `beforeunload` and returns whether the page refused it. jsdom shows no dialog.
- TA mounts the real `App`, `SettingsPanel` and store. Every other panel is a stub, so the camera teardown and the question meet as they do in the page.
- `afterEach` puts both stores back whole.

| Case | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|
| D-1 (3 windows) | red | premise: the request of that window is out, and the save carried the first field only. `draft` equals `{}` |
| D-2 | red | premise: one save, with `First`. `draft` equals `{}` |
| D-3 | green guard | a field changed and changed back to the value sent leaves nothing |
| P-1 | red | premise: a refused save's message shows, and the second save is out. APPLY has no `aria-busy` |
| P-2 | red | premise: one save is out, and DISCARD emptied the draft. APPLY is natively disabled |
| U-1 | red | premise: with no draft the page does not refuse. With a draft `leave()` is false |
| U-2 | red | premise: one save is out. `leave()` is false |
| N-1 | red | premise: with Settings shown the item reads `Settings`. With Settings closed it still does |
| A-1 | red | premise: the camera was not stopped. `leave()` is false |
| T-1 | red | premise: a capture is armed. After `beforeunload` it is not |

Totals: 12 new instances, 11 red, 1 green.

**Green guards (existing, unchanged):**
- `useSettingsStore.bf999.test.tsx`: the token rule; a second press sends nothing.
- `useSettingsStore.bf1000.test.tsx`: the restart branches; DISCARD during the reload.
- `settingsStore.ad1312s3.test.ts`.
- `SettingsLifecycle.ad1312s3.test.tsx`: focus after APPLY, the close strip.
- `ShipNav.ad1308s2b.test.tsx`: the band's names without a draft.

### 4.1 `ui/src/components/settings/__tests__/SettingsDraft.bf1126.test.tsx`

**TP (new file `ui/src/components/settings/__tests__/SettingsDraft.bf1126.test.tsx`):** (M1)
```tsx
/** BF-1126 (#2034 F197, F192): an edit made while an APPLY runs stays in the draft, the APPLY shows that it runs, and a page
 * with an unsaved draft refuses beforeunload, so the browser asks. The real band, panel and store, with fetch stubbed. The
 * answers have the shapes of src/probos/routers/config.py. */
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
```

### 4.2 `ui/src/__tests__/App.unload.bf1126.test.tsx`

**TA (new file `ui/src/__tests__/App.unload.bf1126.test.tsx`):** (M1)
```tsx
/** BF-1126 (#2034 F192): in the desktop App, a page that refuses to go because of a Settings draft keeps the camera, and a page
 * that goes stops it. The real App, SettingsPanel and stores; every other panel is a stub. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { act, cleanup, render } from '@testing-library/react';

import App from '../App';
import { stopCameraStream } from '../hooks/useCameraStream';
import { useSettingsStore } from '../store/useSettingsStore';
import { useStore } from '../store/useStore';

vi.mock('../hooks/useWebSocket', () => ({ useWebSocket: () => {} }));
vi.mock('../hooks/useCameraStream', () => ({ startCameraStream: vi.fn(), stopCameraStream: vi.fn(async () => undefined) }));
vi.mock('../audio/voiceActivity', () => ({ startVoiceActivity: vi.fn(), stopVoiceActivity: vi.fn() }));
vi.mock('../audio/speechMicGuard', () => ({ speechMicGuard: {} }));
vi.mock('../components/CognitiveCanvas', () => ({ CognitiveCanvas: () => null }));
vi.mock('../components/bridge/FullKanban', () => ({ FullKanban: () => null }));
vi.mock('../components/bridge/FullSystem', () => ({ FullSystem: () => null }));
vi.mock('../components/work/WorkBoard', () => ({ default: () => null }));
vi.mock('../components/BillDashboard', () => ({ default: () => null }));
vi.mock('../components/GlassLayer', () => ({ GlassLayer: () => null }));
vi.mock('../components/IntentSurface', () => ({ IntentSurface: () => null }));
vi.mock('../components/DecisionSurface', () => ({ DecisionSurface: () => null }));
vi.mock('../components/AgentTooltip', () => ({ AgentTooltip: () => null }));
vi.mock('../components/MicPermissionHint', () => ({ MicPermissionHint: () => null }));
vi.mock('../components/profile', () => ({ AgentProfilePanel: () => null }));
vi.mock('../components/wardroom', () => ({ WardRoomPanel: () => null }));
vi.mock('../components/WelcomeOverlay', () => ({ WelcomeOverlay: () => null }));
vi.mock('../components/GamePanel', () => ({ GamePanel: () => null }));
vi.mock('../components/CrewRosterPanel', () => ({ default: () => null }));
vi.mock('../components/personnel/CrewPersonnelConsole', () => ({ default: () => null }));
vi.mock('../components/chats/ChatsPanel', () => ({ default: () => null }));
vi.mock('../components/BehavioralMetricsPanel', () => ({ default: () => null }));
vi.mock('../components/SpatialExplorerPanel', () => ({ default: () => null }));
vi.mock('../components/KnowledgeBrowserPanel', () => ({ default: () => null }));
vi.mock('../components/bridge/ShipsLockerPanel', () => ({ ShipsLockerPanel: () => null }));
vi.mock('../components/mcp/McpServersPanel', () => ({ McpServersPanel: () => null }));
vi.mock('../components/mcp/McpAppsPanel', () => ({ McpAppsPanel: () => null }));
vi.mock('../components/workstation/WorkstationPanel', () => ({ WorkstationPanel: () => null }));
vi.mock('../components/workstation/BrowserWorkstationPanel', () => ({ BrowserWorkstationPanel: () => null }));
vi.mock('../components/workspace/WorkspacePanel', () => ({ WorkspacePanel: () => null }));
vi.mock('../components/approvals/ApprovalsCenterPanel', () => ({ ApprovalsCenterPanel: () => null }));
vi.mock('../components/perception/CameraLiveIndicator', () => ({ default: () => null }));
vi.mock('../components/perception/HearingStatus', () => ({ default: () => null }));
vi.mock('../components/perception/CameraPreviewPanel', () => ({ default: () => null }));

function resetStores(): void {
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  useStore.setState(useStore.getInitialState(), true);
}

beforeEach(() => {
  resetStores();
  vi.mocked(stopCameraStream).mockClear();
  vi.stubGlobal('fetch', vi.fn(async () => new Response('{}', { status: 503 })));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  resetStores();
});

it('A-1 with a Settings draft the page refuses to go and the camera stays; when the page goes the camera stops', async () => {
  await act(async () => { render(<App />); });
  act(() => { useSettingsStore.getState().setDraftField('system.name', 'Renamed'); });
  expect(useSettingsStore.getState().open).toBe(false);
  expect(stopCameraStream).not.toHaveBeenCalled();

  const asked = new Event('beforeunload', { cancelable: true });
  window.dispatchEvent(asked);
  expect(asked.defaultPrevented).toBe(true);
  expect(stopCameraStream).not.toHaveBeenCalled();

  window.dispatchEvent(new Event('pagehide'));
  expect(stopCameraStream).toHaveBeenCalledTimes(1);

  cleanup();
  window.dispatchEvent(new Event('pagehide'));
  expect(stopCameraStream).toHaveBeenCalledTimes(1);
});
```

### 4.3 `ui/src/audio/__tests__/transformersStt.test.ts`

**T1-E1 (M1)**
SEARCH:
```ts
  it('re-arm after terminate creates a fresh worker', () => {
```
REPLACE:
```ts
  it('T-1 a page asked to go keeps the capture and the worker, and pagehide ends both (BF-1126)', () => {
    const fake = makeFakeWorker();
    _setTransformersWorkerOverride(() => fake as unknown as Worker);
    armTransformersStt();
    expect(_isArmed()).toBe(true);

    window.dispatchEvent(new Event('beforeunload', { cancelable: true }));
    expect(_isArmed()).toBe(true);
    expect(fake.postMessage).not.toHaveBeenCalledWith({ type: 'shutdown' });

    window.dispatchEvent(new Event('pagehide'));
    expect(_isArmed()).toBe(false);
    expect(fake.postMessage).toHaveBeenCalledWith({ type: 'shutdown' });
  });

  it('re-arm after terminate creates a fresh worker', () => {
```

## 5. Enumeration (for the reviewer)

- **Callers of `applyDraft` and `discardDraft`:** `SettingsTopBar.tsx` and `SettingsPanel.tsx` (Absence A1).
- **Writers of the draft:** `setDraftField` from `SettingsMain.tsx:339`, `discardDraft` and `applyDraft` (A1).
- **Mount of `SettingsPanel`:** `App.tsx:144`, always mounted. It returns null while Settings is closed, after its hooks have run.
- **Listeners of `beforeunload` in `ui/src`** (A2): `App.tsx`, `CompactApp.tsx`, `transformersStt.ts`. `CompactApp` does not mount `SettingsPanel`.
- **Test files that call `applyDraft` or press APPLY** (A4): `useSettingsStore.bf999`, `useSettingsStore.bf1000`, `settingsStore.ad1312s3`, `SettingsLifecycle.ad1312s3`, `SettingsPanel`. The first four put the whole store back between cases, and the fifth awaits its one call, so none needs a reset for `applying`.
- **Text readers:**
  - `convertedAreas.guard.test.ts` reads `SettingsTopBar.tsx` and `SettingsPanel.tsx`.
  - `App.bf710.test.tsx` and `ShipNav.ad1308s2b.test.tsx` read `App.tsx`.
  - `singleEntry.guard.ad1308.test.ts` reads every source.
  - No Python test names these files (A5).
- **Names of the band's items:** the existing tests and specs that read them hold no draft.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:** each `old` is one line and occurs once in its file at stage `final`. In this table, `\|` stands for `|`. The baseline passes first, and the file is restored after every row. Each row runs its killer's file. Record the base tree and each mutated file's sha256: this is the campaign of record.

**Files:** `ss` = `useSettingsStore.ts`; `tb` = `SettingsTopBar.tsx`; `sp` = `SettingsPanel.tsx`; `sn` = `ShipNav.tsx`; `ap` = `App.tsx`; `st` = `transformersStt.ts`.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| R1 | ss | `  const left = Object.fromEntries(Object.entries(draft).filter(([id, value]) => !Object.is(value, sent[id])));` | `  const left = Object.fromEntries(Object.entries(draft).filter(([id]) => !(id in sent)));` | D-2 |
| R2 | ss | as R1 | `  const left = Object.fromEntries(Object.entries(draft));` | D-3 |
| R3 | ss | `` applyMessage: draftCount === 0 ? message : `${message} ${UNSAVED_NOTE}`, `` (4 leading spaces) | `    applyMessage: message,` | D-1, D-2 |
| R4 | ss | as R3 | `` applyMessage: `${message} ${UNSAVED_NOTE}`, `` (4 leading spaces) | D-3 |
| R5 | ss | `` ...afterSave(get().draft, sent, `${applied} Could not reload the values (${fresh}).`), `` (14 leading spaces) | `` ...afterSave(sent, sent, `${applied} Could not reload the values (${fresh}).`), `` | D-1 (the save is out) |
| R6 | ss | `              ...afterSave(get().draft, sent, applied),` | `              ...afterSave(sent, sent, applied),` | D-1 (the new values are read) |
| R7 | ss | `            ...afterSave(get().draft, sent, 'Restart required to take effect.'),` | `            ...afterSave(sent, sent, 'Restart required to take effect.'),` | D-1 (the save token is read), D-2 |
| R8 | ss | `    if (get().applying \|\| !get().snapshot) return;` | `    if (!get().snapshot) return;` | bf999: `a second press while a save is in flight sends nothing` |
| R9 | ss | `    set({ applying: true });` | (an empty line) | P-1 |
| R10 | ss | `      set({ applying: false });` | (an empty line) | P-1 |
| R11 | tb | `        disabled={!dirty && !applying}` | `        disabled={!dirty}` | P-2 |
| R12 | tb | `        pending={applying}` | (an empty line) | P-1 |
| R13 | tb | `  const message = applying ? 'APPLY in progress…' : applyMessage;` | `  const message = applyMessage;` | P-1 |
| R14 | sp | `  const dirty = draftCount > 0;` | `  const dirty = open && draftCount > 0;` | U-1 |
| R15 | sp | `    if (!dirty) return;` | (an empty line) | U-1 |
| R16 | sp | `    const ask = (event: BeforeUnloadEvent): void => { event.preventDefault(); };` | `    const ask = (_event: BeforeUnloadEvent): void => {};` | U-1 |
| R17 | sp | `    return () => window.removeEventListener('beforeunload', ask);` | (an empty line) | U-1 |
| R18 | sn | `  const settingsUnsaved = useSettingsStore((s) => !s.open && s.draftCount > 0);` | `  const settingsUnsaved = useSettingsStore((s) => s.draftCount > 0);` | N-1 |
| R19 | sn | `` {settingsUnsaved && destination.id === 'settings' ? `${destination.label} · unsaved` : destination.label} `` (8 leading spaces) | `` {settingsUnsaved ? `${destination.label} · unsaved` : destination.label} `` | N-1 |
| R20 | sn | as R19 | `        {destination.label}` | N-1 |
| R21 | ap | `    window.addEventListener('pagehide', onUnload);` | `    window.addEventListener('beforeunload', onUnload);` | A-1 |
| R22 | ap | `    return () => window.removeEventListener('pagehide', onUnload);` | (an empty line) | A-1 |
| R23 | st | `  window.addEventListener('pagehide', () => {` | `  window.addEventListener('beforeunload', () => {` | T-1 |

**No rows** for imports, comments and styles.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB; never `ConsultedEvidence.test.tsx`, `IntentSurface.bf812.test.tsx` or `BridgeFaults.test.tsx`)

**Run M1 (3 files):** TP, TA and `src/audio/__tests__/transformersStt.test.ts`.

**Run A (12 files):** Run M1's three, and
- `src/store/__tests__/useSettingsStore.bf999.test.tsx`
- `src/store/__tests__/useSettingsStore.bf1000.test.tsx`
- `src/store/__tests__/settingsStore.ad1312s3.test.ts`
- `src/components/settings/__tests__/SettingsLifecycle.ad1312s3.test.tsx`
- `src/components/settings/__tests__/SettingsPanel.test.tsx`
- `src/components/settings/__tests__/SettingsLabels.ad1202.test.tsx`
- `src/components/shell/__tests__/ShipNav.ad1308s2b.test.tsx`
- `src/components/ui/__tests__/convertedAreas.guard.test.ts`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`

**Run B (8 files):**
- `src/__tests__/App.bf710.test.tsx`
- `src/__tests__/transformersStt.bf301.test.tsx`
- `src/__tests__/transformersStt.bf1011.test.tsx`
- `src/__tests__/transformersStt.bf1029.test.tsx`
- `src/audio/__tests__/transformersStt.preload.bf1029s2.test.ts`
- `src/components/settings/__tests__/SettingsFields.ad1312s3.test.tsx`
- `src/components/shell/__tests__/ShipNav.inset.ad1308s3c.test.tsx`
- `src/components/shell/__tests__/navAnchors.ad1308s3a.test.tsx`

The peak memory of the runs is not measured. If one hits the cap, split it in two and report it.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's stage lists, then §3's | Apply stage `tests`, then stage `final`. Each SEARCH matches exactly once, ignoring leading whitespace. Each §6 `old` occurs once at stage `final`. Type-check the emitted files of stage `final` in a scratch tree. | the base tree; each stage's sha256 |
| M1 | Builder | TP, TA, T1-E1 | Run M1 on the base. §4's table must hold: 11 red at the named assertions, D-3 green, and the existing cases of `transformersStt.test.ts` green. Any departure is a hard stop. | each case's result and first failing assertion |
| M2 | Builder | SS-E1 to SS-E6, TB-E1 to TB-E4, SP-E1, SN-E1, SN-E2, AP-E1, ST-E1, ST-E2, CM-E1 | Runs A and B: all green. | the runs' counts; the ten files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11; §12 | the whole-suite count; the tracking |

- Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
- No `git stash`; stage by path. No `tsc` while a gate runs.
- If a mutated file or a test file changes after the campaign, rerun the rows it affects.

## 8. What does not change

- The config requests: their URLs, headers and bodies, the token rule, the one resend after a 403, and that they have no time limit. If an APPLY is never answered, the sign stays and a reload is the way out; the browser asks first while the draft holds a field.
- A refused save, or one with no answer, keeps the whole draft and shows its own message.
- DISCARD empties the draft at once, also while an APPLY runs, and does not stop that APPLY (§9 row 1).
- S3-D9: Settings closes when another place opens and keeps its draft.
- The draft is still in memory only: a Captain who chooses to leave loses it.
- `CompactApp.tsx` and `MobileShell.tsx`.
- A browser may not ask where the page had no user interaction, and `beforeunload` is not reliable on mobile platforms (MDN).

## 9. Follow-ups

**Settled here:** F197 and F192.

**New rows to file on #2034** (after a duplicate search):
1. While an APPLY runs, DISCARD and "Discard and close" empty the draft but do not stop the save, and the strip says "Discard 1 unsaved change?" about a change that is being saved. For a later HXI wave.
2. After a restart-required save the form shows the running value again, because `GET /api/config` returns the running config and the save does not change it. Nothing in the form shows the value that waits for the restart. It needs a vessel answer: for the main lane, then the HXI.
3. The Settings store sends its five config requests (`useSettingsStore.ts:150`, `:177`, `:308`, `:392`; `:150` serves two of them) without the page's crew-scope token, and all three routes have `Depends(require_crew_scope)`. The class of F266. For a later HXI wave.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1126 (#2034 F197, F192), UI only. Contract: `prompts/bf-1126-settings-draft-survives-an-apply-and-a-reload-asks.md`, section 2.
>
> **Verify these properties:**
> 1. After a 200, a field leaves the draft only when its value is the one the patch carried. This holds for an edit made during the token read, the save (also its resend) and the read of the new values.
> 2. `draftCount` equals the number of fields in `draft` after every write.
> 3. The added sentence is true whenever it shows: each field left was edited after APPLY was pressed.
> 4. `applying` is set only by `applyDraft`. No path leaves it true after the outcome, and a second press sends nothing.
> 5. `APPLY in progress…` is true on every path that shows it, also in a panel closed and opened again.
> 6. The page refuses `beforeunload` exactly while the draft holds a field, with Settings shown or closed, and the listener is removed when the draft empties or the panel unmounts.
> 7. After the event is refused, the camera, the speech captures and the worker are as before. On `pagehide` they end as they did.
> 8. No other `beforeunload` listener reachable in the desktop App changes state.
> 9. With an empty draft and no APPLY running, the rendered markup is the base's.
> 10. Focus after APPLY and DISCARD follows S3-D14: it is not left on a disabled button.
> 11. Each new case asserts its premise first, and every held request is released in a `finally`.
> 12. No file outside §0's list changes, apart from §11's tracking files.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`)

**Before step 3:** `grep -c -F "### BF-1126 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` (M1's results, the run counts, the campaign of record, §12's checks, any departures).
2. **`PROGRESS.md`:** a new top entry with the host's local date. Heading: `**BF-1126 (<date>), #2034 F197 and F192 -- a Settings edit made during an APPLY stays, and an unsaved draft makes a reload ask.**` Bullets: cause (§1), change (§2; the Captain rebuilds `ui/dist`, no restart), tests, reach (validated in jsdom and Chromium with stubs; live reach not measured), the contract path. The word `open` must not be in the heading's first 120 characters.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1126 -- a save clears only what it sent, and a teardown waits until the page goes (`<date>`, #2034 F197, F192)
   - **The rule.** A successful APPLY removes a field from the Settings draft only when its value is still the one that was sent; the status bar says when something is left. While the draft holds a field the page refuses `beforeunload`, so the browser asks. In the desktop App the camera and the speech module end on `pagehide`, because a page that asks may stay.
   - **Why.** An edit made while a save ran was lost with no word, and so was the draft on a reload. A question on `beforeunload` alone would have ended the camera and the hearing of a Captain who stayed.
   - **Rejected.** A draft saved in sessionStorage, which would meet a newer snapshot; blocking the fields while a save runs, which has no time limit.
4. **`docs/development/roadmap.md`** and **`docs/research/reference-projects.md`:** no row.
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`; then `--check` exits 0.
6. **#2034, after the merge:** tick F197 and F192; file §9's rows after a duplicate search; comment with the pull request and the merge commit.

## 12. PR text rules and the live check

**Title:** `HXI: a Settings edit made while an APPLY runs stays in the draft, and a page with an unsaved Settings draft asks before it reloads or closes`

**Body:** UI only; the Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart. The review rounds and `Size findings: <n>`; the gate label, kind and worker count; the live check; the follow-ups. The last line is `Refs #2034`. No closing line. The title carries no `AD-` or `BF-` and none of close, fix or resolve.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers.

**Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing. Run the same pattern over the title and the body.

**The live check (the Captain, optional).**
- **Prerequisites:** `ui/dist` rebuilt from this merge and the page reloaded with Ctrl+Shift+R (so the page runs this change); the vessel running (so Settings loads); a desktop browser window at least 900 px wide (so the band shows its Settings item).
- **Actions:**
  1. Open Settings, type a letter into the System section's Process name, and do not press APPLY. Press F5. **Expected:** the browser asks in its own words. Choose to stay. The letter is still there.
  2. Press Crew on the band. **Expected:** Settings closes and its item reads `Settings · unsaved`. Press F5: the browser asks again. Choose to stay.
  3. Press `Settings · unsaved`, then DISCARD, then F5. **Expected:** the page reloads without a question. Nothing was saved.
- **Not visible on demand:** an edit made while an APPLY runs, because no control holds the vessel's answer.

**Without the Captain (the orchestrator, Chromium, outside any gate window; the result goes in the Build notes).** Use BF-1116's harness: a dev `ui` server and every request answered inside the browser, with `ui/e2e/fixtures/ad1312s3-config-snapshot.json` for `/api/config`. Type with the real keyboard, because a browser asks only after a user interaction. Attach a `page.on('dialog')` handler before each reload, and start the reload from the page (`setTimeout(() => location.reload(), 0)`), so a refused one does not hold the driver.
1. **Idle, base against candidate, at 390 px and 1440 px:** the `outerHTML` of the band and of the Settings panel is equal after generated ids are normalized.
2. **Stay:** with a draft, reload. One dialog of type `beforeunload`. Dismiss it: the page did not navigate, and the field keeps its text. Repeat with Settings closed.
3. **Leave:** accept the dialog: the page reloads. With DISCARD pressed first, no dialog.
4. **The camera:** launch with `--use-fake-device-for-media-stream --use-fake-ui-for-media-stream` and start the camera. After a dismissed dialog CAMERA LIVE still shows and the stream's track is `live`. On the base with the same reload the camera stops: the premise.
5. **An edit during an APPLY:** hold the `POST`, edit a second field, then answer. The second field keeps its text, the message carries the added sentence, and APPLY is enabled. While it is held, APPLY keeps focus and shows the wait cursor.
6. **The message's width:** with the longest message (`Saved and applied. An earlier save asked for a restart. Could not reload the values (config GET failed: 503).` and the added sentence) at 390 px and 1440 px, the panel does not scroll sideways, or no more than the base does with that message alone.
7. **The band with the marker** at 900, 1000 and 1440 px, on the canvas and on the Work stage with a build in progress (so KANBAN shows): the band, its tabs and the BRIDGE toggle do not overlap and the band stays on one line. From the styles I estimate the marker at about 71 px and the widest band at about 774 px against its 780 px limit at 900 px. That is an estimate, not a measurement.
8. Run `ui/e2e/ad1312s3-settings.spec.ts` and `ui/e2e/ad1308s2b-band.spec.ts` on the candidate.
A departure goes to the Architect before the merge.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge.
2. The campaign of record shows every §6 row killed by its named case.
3. `git diff --name-only origin/main...HEAD` lists §0's files, this prompt and §11's tracking files.
4. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1126 -- " DECISIONS.md` prints 1.
5. The broad gate is green with a receipt, and the §12 scan prints nothing.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- **Internal:** BF-999 (one save at a time), BF-1000 (the outcome's words), AD-1312 S3 (the draft outlives the panel), BF-1122 (a pending state held outside a control that can unmount). **Absorbed.**
- **External:** [MDN on `beforeunload`](https://developer.mozilla.org/en-US/docs/Web/API/Window/beforeunload_event): listen only while there are unsaved changes; `preventDefault()` raises the dialog; its text belongs to the browser; the page needs a user interaction first. [web.dev on the back/forward cache](https://web.dev/articles/bfcache): `pagehide` fires in every case where `unload` does. **Absorbed.** `docs/research/reference-projects.md` was not examined: none of its projects bears on a browser's leave prompt.
- **Blind spots settled:** the teardowns that ran before the Captain answered; a question that names no cause while Settings is closed; a field edited back to the value sent; an earlier attempt's message shown during a new one; a panel closed while an APPLY runs.
- **Considered, deferred:** a time limit for the config requests; the same question for other typed text that a reload loses.

## 15. Verified Against Codebase (2026-12-23 at `refs/review/w4-base` = `86ec247c13ea340430b04e7a70116b4c0b93faf5`)

```
git ls-tree -r refs/review/w4-base <files>
  d40339ca9bfa6d15e21cb60ad3a88933e4f7caa0 ui/src/store/useSettingsStore.ts
  2fea60a7b8f69d7bb954c2edc19e2f64703a69ae ui/src/components/settings/SettingsTopBar.tsx
  f3d358b91e42279df982f3ad67a505b1e2ad296c ui/src/components/settings/SettingsPanel.tsx
  9bea63a992ad54f247eb85a26f77eb2378a2467b ui/src/components/settings/SettingsMain.tsx
  614f5f5f98e4d4d8e8481c79f23055a060fdfd72 ui/src/components/shell/ShipNav.tsx
  404d17fa66323f2f9ffe9fe2e202f68c53f84f82 ui/src/App.tsx
  9b6562c574205d0b0ece63b9ed1adda25580d633 ui/src/CompactApp.tsx
  47c8266600e89f806829a925987ad042102a0234 ui/src/audio/transformersStt.ts
  c16266a3b7dc868baee66db01ce5e2da1c4ce2d9 ui/src/hooks/useCameraStream.ts
  580243d04e9afc966b8cef378e44a3389b821c86 ui/src/components/ui/Button.tsx
  af92da4f74357faee49b00645c3bdaf2084d0d3a ui/src/navigation/host.ts
  fa42073210b2d9f776f3cacf564661243c5e8a67 src/probos/routers/config.py
  ef666c9bafff551ae81599e545397fad15619c77 ui/src/audio/__tests__/transformersStt.test.ts
Read whole: useSettingsStore.ts, SettingsTopBar.tsx, SettingsPanel.tsx, SettingsMain.tsx, ShipNav.tsx, ViewSwitcher.tsx, Button.tsx,
  ConfirmStrip.tsx, BridgeLauncher.tsx, App.tsx, main.tsx, useCameraStream.ts, host.ts, shipDestinations.ts, navAnchors.ts, routers/config.py,
  useSettingsStore.bf999.test.tsx, useSettingsStore.bf1000.test.tsx, SettingsLifecycle.ad1312s3.test.tsx, ShipNav.ad1308s2b.test.tsx,
  singleEntry.guard.ad1308.test.ts
Read by range: CompactApp.tsx 100-149; transformersStt.ts 780-960; transformersStt.test.ts 1-190
useSettingsStore.ts: 84-85 the module flag   279-281 the guard   284-287 the patch   293, 308, 320 the awaits   332, 342, 352 draft: {}
routers/config.py: Depends(require_crew_scope) on GET "", GET "/yaml" and POST ""; _consume_csrf before the body is read
Newest change: useSettingsStore.ts 150e31804 (2026-12-13); transformersStt.ts 4e0a3da03 (BF-1112, 2026-12-22, not these lines)
git diff --name-only origin/main refs/review/w4-base -- ui   20 files, none of section 0's
```

### Absence Verified (2026-12-23)

A1 to A5 used the Grep tool in a worktree at commit `d120cd4263ed393a33e3b90845ad87a316c73ec9`. `git diff --stat HEAD refs/review/w4-base -- ui` prints 33 files, and none is a file of §0. `git rev-parse` gives the same objects at both commits for `useSettingsStore.ts`, `components/settings`, `components/shell`, `App.tsx`, `audio`, `hooks`, `navigation` and `src/probos/routers/config.py`.

```
A1 CLAIM: the draft has no writer outside setDraftField, discardDraft and applyDraft
   RUN:   Grep "setDraftField|discardDraft|applyDraft|draft: " in ui/src, files {settings,store,navigation,shell,layout}/*.{ts,tsx};
          Grep "draftCount|SettingsPanel|..." in ui/src outside __tests__
   FOUND: SettingsMain.tsx:229, :339; SettingsPanel.tsx:34, :68; SettingsTopBar.tsx:23-33; the store. draftCount outside the store:
          SettingsPanel.tsx and SettingsTopBar.tsx
   HOLDS: yes
A2 CLAIM: nothing in the desktop App but App.tsx:73 and transformersStt.ts:957 listens to beforeunload, and nothing to pagehide
   RUN:   Grep "onbeforeunload|beforeunload|pagehide|'unload'|visibilitychange" over ui/src, ui/e2e, ui/index.html, desktop, tests, src/probos
   FOUND: beforeunload: App.tsx:73-74, CompactApp.tsx:123-124, transformersStt.ts:892 (a comment) and :957, useCameraStream.ts:6 (a comment).
          pagehide and unload: none
   HOLDS: yes
A3 CLAIM: no source of the HXI reloads the page itself while SettingsPanel is mounted
   RUN:   Grep "location\.reload|location\.(href|assign|replace)" in ui/src outside __tests__
   FOUND: CompactApp.tsx:51, :53 and MobileShell.tsx:36, :38
   HOLDS: yes
A4 CLAIM: no existing test leaves an APPLY running into the next case
   RUN:   Grep "applyDraft\(\)|settings-topbar-apply" in ui/{src,e2e} test and spec files
   FOUND: calls or presses in settingsStore.ad1312s3, useSettingsStore.bf999, useSettingsStore.bf1000, SettingsLifecycle.ad1312s3 and
          SettingsPanel; each awaits the call, waits for its outcome, or releases it. SettingsLabels.ad1202 and ad1312s3-settings.spec.ts
          name the button and do not press it
   HOLDS: yes
A5 CLAIM: no Python test reads a file of section 0
   RUN:   Grep "App\.tsx|transformersStt|useCameraStream|ShipNav|SettingsPanel|SettingsTopBar|useSettingsStore|ui.{1,6}src" in tests/*.py
   FOUND: reads of types.ts, BridgeNotifications.tsx, ProfileLessonsTab.tsx, fixtures and audio/modulation_manifest.json, voiceModulation.ts;
          the rest are strings and files a test writes
   HOLDS: yes
A6 CLAIM: BF-1126 is free
   RUN:   git log --all subjects; prompts/bf-11* added on any ref; prompts/bf-11[2-9]*.md in every worktree; git branch --list -a "*bf-11*";
          gh issue list --state all --search "BF-1126 in:title"; roadmap.md
   FOUND: nothing above BF-1125
   HOLDS: on 2026-12-23. PENDING: run again before the commit
```
