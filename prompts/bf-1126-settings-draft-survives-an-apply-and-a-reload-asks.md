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

## Build notes

Written at M3 on 2026-12-23 (the host's local date; the clock times below are UTC, and a stamp on 2026-12-24 is that date in UTC) from the branch `fix/bf-1126-settings-draft-survives-an-apply-and-a-reload-asks-20261224` (the code is `c7b463185`, three commits over the base `562de3847`, main after pull request #2249 merged; the branch is not pushed, and `origin/main` was merged into it after the code was written: the last paragraph of What was built), the Builder's report and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (12 new test instances in 3 test files, TP 10 and TA 1 in two new files and T1 1 in an existing one; 11 are red on the base and 1, D-3, is the contract's green guard; 23 mutation rows); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-23 (wave 4 of the HXI queue, one contract for #2034 F197 and F192; Opus 5.6; the consult `w18-w4` ran 02:41 to 02:55Z on 2026-12-24), written against `refs/review/w4-base` (`86ec247c1`; see What was built). The build took one review round, of the built candidate: `READY`, `Size findings: 0`, no finding.

### What was built

- `a7ac193e3` BF-1126: the build prompt (a Settings edit made while an APPLY runs stays in the draft, and a page with an unsaved Settings draft asks before it reloads or closes) (c0; 1,100 lines)
- `86ef26fff` BF-1126: tests for an edit made during an APPLY, the unsaved-draft question and the page teardowns (red on the base; M1)
- `c7b463185` BF-1126: a Settings edit made while an APPLY runs stays in the draft, and a page with an unsaved Settings draft asks before it reloads or closes (M2)

The base `562de3847` is the merge of pull request #2249 (BF-1121 to BF-1123): its first parent is main `01641c2da`, its second is `86ec247c1` (the head the contract's anchors name), and its `ui/` tree, `bb7bf9acde3fe60673f6bfc27789c7cc9e2c67a9`, equals `86ec247c1`'s; the `ui/` tree at `c7b463185` is `29157b12c1c2e47b469ee48cfeb50188f317d204`. The Builder worked, and the orchestrator measured the base runs, in trees at main `01641c2da` (`ui/` tree `a102fef78360a261f3f38961c4b227e0b8bcf539`), before that merge; the commits were then made over `562de3847`. The merge changes 20 files under `ui/` over `01641c2da` (`git diff --shortstat 562de3847^1 562de3847 -- ui`: 1,361 insertions and 230 deletions), none of them among BF-1126's ten (the contract's section 15 records the same, against `refs/review/w4-base`). Read with `git ls-tree` when these notes were drafted: each of the eight existing files has the same blob at `01641c2da` and at `562de3847`, and the thirteen blob ids of the contract's section 15 equal the blobs at `562de3847`, so the contract needed no re-anchoring. The committed contract (blob `5e5e5be91`) equals the saved draft `prompt-draft-bf1126.md` by `git hash-object --path=`, at c0 and at the code commit. The c0 message records BF-1126 as free in every source of the numbering rule (the contract's absence A6 had been left to be run again before the commit), the highest in any other source being the main lane's BF-1125.

The change's own files, `git diff --numstat 562de3847 c7b463185 -- ui` (the tests of M1 are 401 insertions in three files and the production files of M2 are 54 insertions and 29 deletions in seven, `git show --numstat`; 455 insertions and 29 deletions in all):

```
4	3	ui/src/App.tsx
80	0	ui/src/__tests__/App.unload.bf1126.test.tsx
15	0	ui/src/audio/__tests__/transformersStt.test.ts
3	2	ui/src/audio/transformersStt.ts
9	0	ui/src/components/settings/SettingsPanel.tsx
7	3	ui/src/components/settings/SettingsTopBar.tsx
306	0	ui/src/components/settings/__tests__/SettingsDraft.bf1126.test.tsx
3	1	ui/src/components/shell/ShipNav.tsx
1	1	ui/src/hooks/useCameraStream.ts
27	19	ui/src/store/useSettingsStore.ts
```

`useSettingsStore.ts` (blocks SS-E1 to SS-E6) makes `applying` a field of the store (initially `false`) in place of the module variable that BF-999 used as its one-save-at-a-time guard, so the sign that an APPLY runs outlives the panel and is the only guard against a second save. `applyDraft` returns at once when `get().applying` is true or there is no snapshot; otherwise it sets `applying: true`, takes `sent = get().draft` before its first await, builds its one patch from `sent` (the same patch is sent again after a 403) and sets `applying: false` in its `finally`. A new pure function, `afterSave(draft, sent, message)`, returns what a successful save leaves: the draft without each field whose value is `Object.is`-equal to the one in `sent`, `draftCount` as the number of fields that remain, `applyErrors: []`, and the outcome's message, followed by `What you edited after pressing APPLY is not saved yet. Press APPLY again to save it.` when a field remains. The three branches that end in a 200 (the new values could not be read, the new values were read, and the restart-required answer) set their state with `...afterSave(get().draft, sent, <their message>)`; `get().draft` is read when the answer is in, so an edit made during any of the three waits (the token read, the save, the read of the new values) is in it. Every other outcome (a token that cannot be read, a 422, a read-only secret field, a 403 after the resend, another status, an exception) is as before: it keeps the whole draft and adds no sentence.

`SettingsTopBar.tsx` (TB-E1 to TB-E4) reads `applying`. APPLY gets the shared `Button`'s `pending={applying}` (`aria-busy` and `aria-disabled`, the wait cursor and a blocked press, and never the native `disabled`, so it stays focusable; `ui/src/components/ui/Button.tsx`) and `disabled={!dirty && !applying}`, so DISCARD emptying the draft while a save runs does not disable it. The status bar shows `APPLY in progress` followed by an ellipsis (U+2026) while `applying` is true, in place of an earlier attempt's message; its `in sync` or `unsynced` text and its count still follow the draft.

`SettingsPanel.tsx` (SP-E1) derives `dirty = draftCount > 0` and holds an effect on `[dirty]` that, while `dirty`, adds a `beforeunload` listener on `window` whose handler calls `event.preventDefault()` (so the browser asks in its own words) and removes it on cleanup, when the draft empties or the panel unmounts. The effect sits above the closed-panel `return null` (`SettingsPanel.tsx:71`), and `App.tsx` always mounts the panel (`:145`; the contract's section 5), so the page refuses to go while Settings is closed too; with an empty draft the page has no such listener. The handler does not set `returnValue` as well (the contract rejects it: MDN names it for Chrome and Edge before 119).

`ShipNav.tsx` (SN-E1 and SN-E2) reads `settingsUnsaved = !s.open && s.draftCount > 0` from the Settings store and, for the Settings destination only (`destination.id === 'settings'`, `ShipNav.tsx:140`), draws its label followed by a space, a middle dot (U+00B7), a space and `unsaved`, so the band says what is unsaved while Settings is closed and the draft holds a field. Below `SHIP_NAV_WIDE_MIN` (900 px, `ShipNav.tsx:18`) the item is in the Navigate list, and case N-1 reads it there at 390 px.

`App.tsx` (AP-E1) and `transformersStt.ts` (ST-E1 and ST-E2) move the desktop App's camera teardown (`stopCameraStream`, in an effect that removes its listener on cleanup) and the speech module's page teardown (`terminateTransformersStt`, which ends every capture and the worker) from `beforeunload` to `pagehide`, because a page that asks on `beforeunload` may stay. Both handler bodies are unchanged, a comment line in each says why, and the doc comment of `terminateTransformersStt` now says `pagehide`. `useCameraStream.ts` (CM-E1) changes one comment line, which now reads `page unload: stop unconditionally (App on pagehide, CompactApp on beforeunload)`. A search of `ui/src` (`*.ts` and `*.tsx`) at `c7b463185` for the quoted names `beforeunload` and `pagehide` finds, outside the tests, the listeners at `App.tsx:74-75` (`pagehide`), `transformersStt.ts:958` (`pagehide`), `SettingsPanel.tsx:54-55` (`beforeunload`) and `CompactApp.tsx:123-124` (`beforeunload`, not changed: a search of that file for `SettingsPanel` finds nothing, so nothing there refuses the event).

Unchanged, as the contract's section 8 lists (repeated under Findings recorded, Stated limits): the config requests and their token rule, a refused or unanswered save, DISCARD, `CompactApp.tsx` and `MobileShell.tsx`. With an empty draft and no APPLY running the markup is the base's by the contract (section 2 item 8) and the reviewer's reading of the sources; the browser check measures it. No log line, setting or stored value changes.

What each case proves (the contract's section 4 table; every case asserts its premise first and starts a held request inside a `try` whose `finally` releases it). TP, `SettingsDraft.bf1126.test.tsx` (new, 306 lines), mounts the real `ShipNav` and `SettingsPanel` over the real store with `fetch` stubbed: each GET and each POST of `/api/config` takes the next answer from a list, or answers as the vessel does for an applied save; `leave()` dispatches a cancelable `beforeunload` and returns whether the page refused it (jsdom shows no dialog); both stores are put back whole around each case.
- **D-1** (3 instances, one for each moment of an APPLY: the save token is read, the save is out, the new values are read): a field edited at that moment stays in the draft (count 1) after the answer, with the added sentence after the outcome's message (for the second moment the read after the save answers 503, so the outcome ends `Could not reload the values (config GET failed: 503).`); the next APPLY saves it alone, and its message has no sentence.
- **D-2**: a field that was sent and then edited again keeps the newer value, and the message carries the sentence.
- **D-3** (the green guard): a field changed and changed back to the value that was sent is saved: the draft and the count are empty and the message has no sentence. Green on the base, where the whole draft was emptied anyway; rows R2 and R4 kill it.
- **P-1**: while an APPLY runs, also in a panel closed and opened again, APPLY has `aria-busy="true"` and the status bar says `APPLY in progress` and an ellipsis in place of the refused earlier attempt's message; a press meanwhile sends nothing; after the outcome APPLY is no longer busy.
- **P-2**: APPLY stays focusable (not natively disabled) when DISCARD empties the draft meanwhile, and is disabled once the save has ended.
- **U-1**: the page refuses `beforeunload` while the draft holds a field, with Settings shown or closed, and not with no draft or after DISCARD.
- **U-2**: the page refuses while an APPLY runs, and not once the APPLY has saved the draft.
- **N-1**: the band's Settings item reads `Settings` while Settings is shown, `Settings`, a space, a middle dot, a space and `unsaved` while it is closed and the draft holds a field (also in the Navigate list at 390 px), and `Settings` again after DISCARD.

TA, `App.unload.bf1126.test.tsx` (new, 80 lines), mounts the real `App`, `SettingsPanel` and stores with every other panel a stub, so the camera teardown and the question meet as they do in the page. **A-1**: with a Settings draft `beforeunload` is refused (`defaultPrevented`) and `stopCameraStream` is not called; a `pagehide` calls it once; after the App has unmounted a `pagehide` does not call it again. **T-1** (`transformersStt.test.ts`, one block of 15 lines): with a capture armed on a fake worker, a cancelable `beforeunload` leaves it armed and posts no `shutdown`, and a `pagehide` ends it (`_isArmed()` is false) and posts `{ type: 'shutdown' }`. The only edit to an existing test file is T1-E1's new case (15 insertions and no deletion); no other existing test file is in the change.

| File | At the base (`562de3847`: sha256 of the working-tree CRLF file, its bytes; the committed blob's bytes) | At `c7b463185` (the oracle's stage final: sha256 of the working-tree CRLF file, its bytes; the committed blob's id and bytes) |
|---|---|---|
| `useSettingsStore.ts` (SS) | `AB1FB5B4DE54C0DCDA95F72BEF90ED8AE0890FEA83696B4DA9A3AF6B6090E925` (15,628 bytes; blob 15,227) | `8C784F6A851078AC5BF993BDE46725AD1EE16EE5B42CD61DC3FF074C68DC1E8F` (16,315 bytes; blob `a3d301adc`, 15,906) |
| `SettingsTopBar.tsx` (TB) | `AA4DE69102AAA529F4AAD057D72A2F058B6C1626971C1E5B40235362851B7A12` (10,110 bytes; blob 9,798) | `2444FE59337305EC774018BF9172518E8858A914C7D2516FDCBE6952F3D9709A` (10,320 bytes; blob `5369c6af8`, 10,004) |
| `SettingsPanel.tsx` (SP) | `1E8D8F351AFB50239AADB0C5857081702CB4DF8F7D096805F5EAA87F3B38F4CE` (5,086 bytes; blob 4,962) | `823B3AAD0CACE8D0C0AFFEDDFFC33F7593ABA41D2B2C26C9C079F9025516BE35` (5,619 bytes; blob `49422ea29`, 5,486) |
| `ShipNav.tsx` (SN) | `7E588E29085CF45697AF007461B7D56B714B4A25816A62E18C42AF15E5C6E311` (9,697 bytes; blob 9,490) | `537AF0C83EF51BB78E415F56527580870C720671B559AF060C99E9032165E5C0` (9,979 bytes; blob `067e5d286`, 9,770) |
| `App.tsx` (AP) | `5C7EB9ABAB1A9A3FA4AA38CA07E8E847EAB90B179BF8202FD43B2A5DEB9D279C` (8,503 bytes; blob 8,336) | `6860931FCCEE3092F3A697EAF964A8FDD19D637425294F7E2592973BFFD1657B` (8,602 bytes; blob `f21e9ad47`, 8,434) |
| `transformersStt.ts` (ST) | `48724CC0C380031FA32EBAE7EE55B5168155046E1228EFDB05DDC5C9DCD5D176` (41,297 bytes; blob 40,337) | `8DCF55900BC16D66A4E5FAD67D5C9A8E57F1913C20B911A5CF55E931CAFAC4C2` (41,366 bytes; blob `5191af776`, 40,405) |
| `useCameraStream.ts` (CM) | `3DE26209A16F011170FB31B16AD895ED3727CBB82633932CE95C2F5D3A1D52CF` (12,283 bytes; blob 11,976) | `FE869FF3CB8ED37BDD062A39F7CF6C97BAB634C2E1D1634B9ACF555839809376` (12,328 bytes; blob `03b14e850`, 12,021) |
| `transformersStt.test.ts` (T1) | `D19FDA50DF6848E69DF831268DCE1A68D823885461D244DBF58167E3EB43B285` (7,463 bytes; blob 7,256) | `829554097A4DF690DEAFC06F65A5A617F1111DDE81948B9EA5D3D8D456AF1BE7` (8,103 bytes; blob `e5e10772d`, 7,881) |
| `SettingsDraft.bf1126.test.tsx` (TP, new) | none | `943F826771ED94B4F3574EE2E80905ADBA064577158410D0A8747A0A8E27CCBA` (12,426 bytes; blob `a2aea64f9`, 12,120) |
| `App.unload.bf1126.test.tsx` (TA, new) | none | `038F6C1BB1EA3552DDAA5C7867ADBF8D8D8E6BDDD8350F80A6C1A6DE08C389F8` (4,681 bytes; blob `22379e21d`, 4,601) |

The ten files equal the files the orchestrator's script emitted from the contract's blocks (`oracle-bf1126/hashes.json`, `stages.final`; `check_blocks_bf1116.py` over the base files: 17 production blocks (SS-E1 to SS-E6, TB-E1 to TB-E4, SP-E1, SN-E1 and SN-E2, AP-E1, ST-E1 and ST-E2, CM-E1), 1 test-file edit block (T1-E1) and 2 new files (TP and TA), each SEARCH once, and the 23 mutation rows' `old` each once in its emitted file). They equal the oracle's stage final at the commit (`Get-FileHash` over the work tree, clean at `c7b463185`, read when these notes were drafted) and the Builder's table of sha256 and git blob ids (`builder-bf1126-reports.md`, Step 3); the review brief records the orchestrator's own comparison. The three test files hash the same at stage `tests` and at stage `final`, and the Builder checked them against stage `tests` before it applied a production block. The base column is the oracle's `base` map (the eight existing files as the Builder found them at its Step 0); each hash was also read from the same file in the work tree `draft-bf1028` (HEAD `01641c2da`, clean under `ui/`), whose sizes are given. The working-tree files are CRLF and the committed blobs LF (`git ls-files --eol`: `i/lf w/crlf` for each of the ten), so each blob is smaller by the file's line count (`git ls-tree --long` at `562de3847` and at `c7b463185`). The type-check oracle (`tsc_oracle.ps1` through `tsc_guarded.ps1`, milestone `w4-oracle-bf1126`: the stage-final files laid over main `01641c2da` in the scratch tree `speech-hxi-f128`, 10 changed paths, no gate running, a 2,048 MB cap) exited 0 in 29.9 s (peak 1,354 MB); the guard's line reads 03:28:42Z and the process started at 03:28:44Z on 2026-12-24 (`tsc-oracle-bf1126.txt`).

**The merge of `origin/main`**, made after the code and these notes' figures and before the broad gate: `83aebef42c9fddc2b4ce9755d01013e38a36566e` (tree `a8401035ea1ad0cdb95fa3bb48e2741618bc9859`; its `ui/` tree is `29157b12c1c2e47b469ee48cfeb50188f317d204`, the same as `c7b463185`'s; parents `c7b463185` and `8ec495e93f50aa07b116367d7a0330f5e69b4f72`, the merge of pull request #2250). Main moved by the merges of #2248 and #2250 (BF-1124 and BF-1125 of the main lane): 17 files, four under `src/`, six under `tests/`, three under `docs/`, two build prompts, PROGRESS.md and DECISIONS.md, and none under `ui/` (the `ui/` tree of `origin/main`, `bb7bf9acde3fe60673f6bfc27789c7cc9e2c67a9`, equals the base's), so the type check, both shards of the whole UI suite and the browser checks, all run at `c7b463185`, stand for the merged tree. There was no conflict: the branch had not touched PROGRESS.md or DECISIONS.md. The commit message is `commit-bf1126-merge.msg.txt`; `git diff --name-only 562de3847 8ec495e93 -- ui` prints nothing.

### Red first (M1) and the focused set (M2)

The guarded runs (`vitest_guarded.ps1`, one worker, a 1,024 MB cap; each row is the run's `RESULT` line and `Tests` summary read from the saved logs in `%TEMP%\hxi-capped`, for the base runs also from `w4-prep/base-bf1126-summary.md` and `w4-prep/base-m1.txt`, and from the runner's `vitest-guarded.csv`; the time in each row's first cell is the run's UTC end time on 2026-12-24, from that CSV; Run M1 ran with `--reporter=verbose`, Runs A and B with `--reporter=default`). Run M1 is TP, TA and `transformersStt.test.ts`; Run A is those three and nine existing files, 12 in all, and Run B is eight existing files (the contract's section 7 lists them). The base runs are the orchestrator's; the Builder's three ran in the host window the orchestrator opened by a file (its report: the window file printed `True` before each of its runs, with no wait and no refusal).

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run M1 on the base (the orchestrator, `bf1126-m1-base`, 7.3 s, peak 428 MB; TP, TA and T1 at stage `tests` over the base's production files; the guard's line reads `gate running False`) (ended 03:32:05Z) | work tree `speech-hxi-f127` at main `01641c2da`, clean | 3 | 11 failed, 10 passed (21); 0 `not wrapped in act` lines |
| Run M1 (the Builder, `m1-bf1126-red`, 8.0 s, peak 423 MB; the same three files over the base's production files) (ended 03:38:50Z) | scratch tree `speech-hxi-f129` at main `01641c2da` | 3 | 11 failed, 10 passed (21); the same 11 case ids and first failures as the orchestrator's run; a stderr file of the same size (8,004 bytes) and 143 non-blank lines; 0 `not wrapped in act` lines |
| Run A on the base (`bf1126-base-runA`, 30.6 s, peak 469 MB; Run A's 10 existing files) (ended 03:31:00Z) | work tree `speech-hxi-f127` at main `01641c2da`, clean | 10 | 182 passed; stderr empty |
| Run A (the Builder, `m2-bf1126-runA`, 34.0 s, peak 458 MB; the ten files at stage `final`) (ended 03:40:41Z) | scratch tree `speech-hxi-f129`, the ten files over main `01641c2da` | 12 | 194 passed (the base's 182 and the 12); stderr empty |
| Run B on the base (`bf1126-base-runB`, 18.0 s, peak 399 MB; the 8 files) (ended 03:31:30Z) | work tree `speech-hxi-f127` at main `01641c2da`, clean | 8 | 152 passed; stderr 24 lines (8 `Local STT` messages of the speech tests, each with its header and a blank line), none `not wrapped in act` |
| Run B (the Builder, `m2-bf1126-runB`, 16.8 s, peak 399 MB) (ended 03:41:12Z) | scratch tree `speech-hxi-f129`, the ten files over main `01641c2da` | 8 | 152 passed; a stderr file byte-identical to the base Run B's (sha256 `0637ADD91D2A9D768C4956C3F437E9109B6E7F201126930164172ACC8BED1F09`) |

The 11 red cases of Run M1 are exactly D-1 x3, D-2, P-1, P-2, U-1, U-2, N-1, A-1 and T-1; its 10 green cases are D-3 and the nine existing cases of `transformersStt.test.ts`. The first failure of each red case is the assertion the contract's section 4 table names, after the premise the table names for it (the orchestrator's saved base run and the Builder's report, which adds the test-file line, agree; every failure is an assertion, not an exception): D-1 x3 at `expect(store().draft).toEqual({ 'system.version': '2' })` (TP:157; the draft is `{}`, because the base emptied the whole draft); D-2 at the same comparison with `{ 'system.name': 'Second' }` (TP:181; `{}`); P-1 at `toHaveAttribute('aria-busy', 'true')` (TP:220; the attribute is absent); P-2 at `not.toBeDisabled()` (TP:248; APPLY is natively disabled once DISCARD has emptied the draft); U-1 and U-2 at `expect(leave()).toBe(true)` with a draft and while an APPLY runs (TP:263 and TP:282; false); N-1 at the band's names (TP:296; the band reads `Settings` where `Settings`, a middle dot and `unsaved` was expected); A-1 at `expect(asked.defaultPrevented).toBe(true)` (TA:71; false); and T-1 at `expect(_isArmed()).toBe(true)` after the `beforeunload` (T1:116; false: the base's listener has already ended the capture). So no case failed at its premise. After the ten files are in place all 12 new instances are green in Run A (194). The contract's section 7 left the runs' peak memory unmeasured; Run A's is 469 MB on the base and 458 MB with the build, Run B's 399 MB on both, under the 1,024 MB cap.

Runs A and B print what the base prints: Run A's stderr is empty on both, and Run B's stderr file is byte-identical to the base's. The Builder's search of its stderr files for `BF-1126`, `applying`, `afterSave`, `pagehide`, `Unhandled`, `Cannot update a component`, `Warning:` and `act(` found nothing (its report), and a count of `not wrapped in act` over the six saved stderr files, made when these notes were drafted, is 0 in each. The only edit to an existing test file is T1-E1's new case, so no existing case changed.

Run A and Run B ran over main `01641c2da`, before pull request #2249's twenty `ui/` files were in the tree. The campaign's baseline (below) ran four of Run A's files (TP, TA, T1 and the older `useSettingsStore.bf999.test.tsx`) on the integration tree over `562de3847`, and 35 of 35 passed; `npx tsc -b` and the whole UI suite ran on the branch at `c7b463185` before the merge of `origin/main`, which changes no file under `ui/` (below).

### Campaign of record

The orchestrator's runner `run_rows_spec.py` (not in the repository; a row counts as killed only when each case its cell names fails (an id alone needs one failing instance unless the spec gives a count, which it does for D-1 in R3: all 3 instances; the record's `failed_names` lists the instances that failed), the run is complete, its stderr log is found and no framework timeout occurred; the baseline needs exit 0), one guarded run of the killer's test file per row through the watcher beside the main lane's broad gate `bf1125` (`vitest_beside.ps1`; the guard's first line of each of the 24 runs reads `gate running True`), the file restored and hashed after each run, on the integration tree `speech-hxi-f127` at `c7b463185` (04:08:59 to 04:14:43Z on 2026-12-24: the first time is the watcher's first sample, `beside-b1126-base.csv`, and the second the time the record was saved; record `campaign-bf1126.json`, console `campaign-bf1126.run.log`, spec `bf1126-rows-spec.json`, oracle `hashes.campaign.json`, which is `hashes.json` plus the older `useSettingsStore.bf999.test.tsx` that row R8 needs). 24 runs: the BASE (four test files: TP 10, TA 1, T1 10 and bf999 14) passed 35 of 35, and each of the 23 rows of section 6 was killed by every case its cell names; 0 restore failures, no run was stopped or refused (`killed_by_limit` is `no` and `refusal_waits` 0 in all 24 records, every `exit` is 0 or 1, and a search of the 24 `beside-b1126-*` records for `WARNING`, `TRIPPED`, `REFUSED` and `killed=yes` found nothing), no run reported an unhandled error or timed out, and every run ended as expected; the highest peak was 445 MB (R12).

Rows R5, R6 and R7 name the one instance of D-1 they describe (the save is out, the new values are read, the save token is read), and in each only that instance of D-1 failed. R8's killer is a case of the older `useSettingsStore.bf999.test.tsx` (1 of its 14 failed: `a second press while a save is in flight sends nothing, and closing the dialog meanwhile leaves it closed`), R21 and R22 run `App.unload.bf1126.test.tsx` (1 of 1) and R23 runs `transformersStt.test.ts` (1 of its 10: T-1); the other 19 rows run TP. Other cases fail beside the named ones where the mutant takes away something they read too: R2 (no field is removed after a save) fails D-1 x3, D-3, P-1 and U-2 (6 of TP's 10); R4 (the sentence on every message) D-1 x3, D-3 and P-1 (5); R9 (`applying` never set) and R12 (APPLY not pending) P-1 and P-2; R10 (`applying` never cleared, so the first APPLY never ends) D-1 x3, P-1 and P-2 (5); and R15, R16 and R17 (the listener's guard, handler and removal) U-1 and U-2.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE | none (baseline: SettingsDraft.bf1126, App.unload.bf1126, transformersStt and useSettingsStore.bf999 test files) | none | 35 passed (35) | none |
| R1 | `useSettingsStore.ts` | D-2 | 1 failed, 9 passed (10) | **D-2** |
| R2 | `useSettingsStore.ts` | D-3 | 6 failed, 4 passed (10) | D-1, **D-3**, P-1, U-2 |
| R3 | `useSettingsStore.ts` | D-1, D-2 | 4 failed, 6 passed (10) | **D-1**, **D-2** |
| R4 | `useSettingsStore.ts` | D-3 | 5 failed, 5 passed (10) | D-1, **D-3**, P-1 |
| R5 | `useSettingsStore.ts` | D-1 (the save is out) | 1 failed, 9 passed (10) | **D-1** |
| R6 | `useSettingsStore.ts` | D-1 (the new values are read) | 1 failed, 9 passed (10) | **D-1** |
| R7 | `useSettingsStore.ts` | D-1 (the save token is read), D-2 | 2 failed, 8 passed (10) | **D-1**, **D-2** |
| R8 | `useSettingsStore.ts` | bf999: `a second press while a save is in flight sends nothing` | 1 failed, 13 passed (14) | **`a second press while a save is in flight sends nothing`** |
| R9 | `useSettingsStore.ts` | P-1 | 2 failed, 8 passed (10) | **P-1**, P-2 |
| R10 | `useSettingsStore.ts` | P-1 | 5 failed, 5 passed (10) | D-1, **P-1**, P-2 |
| R11 | `SettingsTopBar.tsx` | P-2 | 1 failed, 9 passed (10) | **P-2** |
| R12 | `SettingsTopBar.tsx` | P-1 | 2 failed, 8 passed (10) | **P-1**, P-2 |
| R13 | `SettingsTopBar.tsx` | P-1 | 1 failed, 9 passed (10) | **P-1** |
| R14 | `SettingsPanel.tsx` | U-1 | 1 failed, 9 passed (10) | **U-1** |
| R15 | `SettingsPanel.tsx` | U-1 | 2 failed, 8 passed (10) | **U-1**, U-2 |
| R16 | `SettingsPanel.tsx` | U-1 | 2 failed, 8 passed (10) | **U-1**, U-2 |
| R17 | `SettingsPanel.tsx` | U-1 | 2 failed, 8 passed (10) | **U-1**, U-2 |
| R18 | `ShipNav.tsx` | N-1 | 1 failed, 9 passed (10) | **N-1** |
| R19 | `ShipNav.tsx` | N-1 | 1 failed, 9 passed (10) | **N-1** |
| R20 | `ShipNav.tsx` | N-1 | 1 failed, 9 passed (10) | **N-1** |
| R21 | `App.tsx` | A-1 | 1 failed, 0 passed (1) | **A-1** |
| R22 | `App.tsx` | A-1 | 1 failed, 0 passed (1) | **A-1** |
| R23 | `transformersStt.ts` | T-1 | 1 failed, 9 passed (10) | **T-1** |

### Type check, the whole UI suite and the browser

- `npx tsc -b` and the whole UI suite, both run on the branch at `c7b463185` before the merge of `origin/main` (the last paragraph of What was built describes the merge: it changes no file under `ui/`, so both stand for the merged tree): `npx tsc -b` through `tsc_guarded.ps1` (milestone `w4-c7b463185`) on the work tree `speech-hxi-f127`: exit 0 in 25.1 s, peak 1,384 MB, from 05:31:43Z on 2026-12-24 (beside the main lane's broad gate `bf1028`, under the Architect's ruling of 2026-12-18 on #2173; the charge read 75.9% at the start; `tsc-w4-c7b463185.console.txt`). The whole UI suite: both shards passed, one worker each, through the orchestrator's runner (`run_suite_bf1089.ps1`, which also compares the live archive file before and after) on the work tree `speech-hxi-f127` at `c7b463185` (before the merge of `origin/main`; its `ui/` tree is `29157b12c1c2e47b469ee48cfeb50188f317d204`): shard 1 of 2 (label `w4-suite-s1`, 04:45:23 to 04:57:05Z on 2026-12-24) 289 files and 3,639 tests passed in 693.82 s by Vitest's clock (702.3 s by the runner), peak 1,398 MB; shard 2 of 2 (label `w4-suite-s2`, 04:57:20 to 05:07:27Z) 289 files, 3,404 tests passed and 1 skipped in 604.09 s (606.3 s by the runner), peak 1,483 MB; together they are all 578 test files under `ui/src` (the 576 of the base and this change's two new files), and the live archive file was unchanged after each (`LIVE UNCHANGED: True`). No gate of either lane ran during either shard (the main lane's gate `bf1125` had ended at 04:41:30Z and its next gate had not started). The merge of `origin/main` (the last paragraph of What was built) changes no file under `ui/` (`git diff --name-only 562de3847 8ec495e93 -- ui` prints nothing, with `8ec495e93` the head of `origin/main` that was merged), and the merged tree's `ui/` tree equals `c7b463185`'s, so the figures stand for the merged tree. CI's `ui-tests` job (`.github/workflows/ci.yml:232`) runs `npm run test` (`vitest run`) and then `npm run build` (`tsc -b && vite build`) in `ui/` on the pull request. The emitted files over main `01641c2da` type-checked at exit 0 (What was built).
- **A real browser.** The orchestrator's Chromium check of the contract's section 12, "Without the Captain" (the probe `live-bf1126-probe2.tpl.js`; Chromium through Playwright against Vite dev servers on the base and on the candidate, every request answered inside the browser), measured the idle markup of the band and of the Settings panel at 390 px and 1440 px, the dialog that a reload raises with a draft held (dismissed and accepted, with Settings shown and closed), the camera across a dismissed dialog, an edit made while a held `POST` runs, the longest message's width, the band with the marker at 900, 1000 and 1440 px (the contract's figures for its width, about 71 px for the marker and about 774 px for the widest band against a 780 px limit at 900 px, are an estimate from the styles and not a measurement) and the two Playwright specs `ui/e2e/ad1312s3-settings.spec.ts` and `ui/e2e/ad1308s2b-band.spec.ts` (steps 1 to 8). **How it ran.** The harness is BF-1116's and BF-1123's: a Vite dev server (`npx vite --host 127.0.0.1 --port 5196 --strictPort --force`, one at a time) and every request answered inside the browser (a request to another origin aborted, the sockets stubbed, `GET` and `POST /api/config` answered from a stub that keeps the config, which is the real fixture `ui/e2e/fixtures/ad1312s3-config-snapshot.json` of 14 sections), driven by Chromium 148.0.7778.96 from the Playwright 1.60.0 install of the lab tree, headless, launched by `tools\run_probe_pw.mjs` with `--use-fake-device-for-media-stream --use-fake-ui-for-media-stream` (the flags of the contract's step 4: the camera is the fake device), reduced motion, real keyboard input, a `page.on('dialog')` handler on each page and each reload started from the page (`setTimeout(() => location.reload(), 0)`). The base is the work tree `speech-hxi-f121` (clean at `86ec247c1`, whose `ui/` tree `bb7bf9acde3fe60673f6bfc27789c7cc9e2c67a9` equals the base `562de3847`'s) and the candidate is `speech-hxi-f127` at `c7b463185`; the base ran from 05:25:31 to 05:26:59Z and the candidate from 05:28:53 to 05:30:25Z on 2026-12-24, beside the main lane's broad gate `bf1028` (3 workers), through a watcher that stops the tree at the first new warning or stop line of that gate's guard log (peak of the tree 3,082 MB and 2,868 MB; no guard warning). Two earlier tries were stopped by the watcher at its own limits of 2,200 MB and 3,000 MB (05:14:15Z and 05:19:46Z; #2173 comments `8021735203` and `8021778827`), which were my wrong estimates of the tree's size. The probe is `live-bf1126-probe2.tpl.js` (filled by `tools\fill_probe.py`); the result files are `live-bf1126-base.result.json` and `live-bf1126-cand.result.json`, their side-by-side print is `live-bf1126.compare.txt` and the screenshots are in `chromium-w4`. No step raised an error or a page error on either tree.

**Idle (step 1).** The `outerHTML` of the band (3,738 characters at 1440 px and 2,184 at 390 px) and of the Settings panel (26,171 and 26,122), generated ids replaced, is equal on the base and the candidate (SHA-1 `53c6184f354490eb42d704f17850178e9f08d395`, `7223698b97e76fe796001110ada40e6c2ee3aebb`, `a4edd92edbd85c94f8d02b5c3fd058315beb33a2` and `c451f15a68176b3602ad730988ce9cb0ddb4be91`), and so are the boxes of APPLY (71.8 x 24), DISCARD (67.5 x 24) and the Process name field (320 x 24), with one settings read on each.

**Stay and leave (steps 2 and 3).** With no draft a reload raises no dialog on either tree. With a draft held and Settings shown, the base raises no dialog and the page reloads; the candidate raises one dialog of type `beforeunload`, and when it is dismissed the page does not navigate, the Process name field keeps `ProbOSX` and APPLY is enabled. With Settings closed (the Crew item pressed) the band's item reads `Settings` on the base and, on the candidate, the word `Settings`, a middle dot (U+00B7) and the word `unsaved`; a reload raises no dialog on the base and one on the candidate, which stays when it is dismissed, and reopening Settings shows `ProbOSX` with APPLY enabled. Accepting the dialog reloads the page, and with DISCARD pressed first neither tree raises a dialog.

**The camera (step 4), with the fake device.** The camera started live (`CAMERA LIVE` showing, the stream's track `live`). On the base a `beforeunload` ended it (the track gone, `CAMERA LIVE` gone) with the page asking nothing: the premise. A recorder registered after the app's own handlers wrote the camera's state at the reload: on the base `{"tracks":[],"active":false}` at `beforeunload`; on the candidate `{"tracks":["live"],"active":true}`, with the dialog dismissed the camera was still live and `CAMERA LIVE` still showed after the question, and with it accepted the state at `pagehide` was `{"tracks":[],"active":false}`. Synthetic events gave the same: the candidate refused the event (`defaultPrevented` true) and kept the camera, and a `pagehide` ended it.

**An edit during an APPLY (step 5).** With the `POST` held for 2.5 s and the log level changed to DEBUG meanwhile, the base showed nothing (no `aria-busy`, no `aria-disabled`, the pointer cursor, an empty status bar) and emptied the whole draft when the answer came (DEBUG not pressed, APPLY disabled). The candidate showed `aria-busy="true"` and `aria-disabled="true"` on APPLY with the wait cursor, kept the focus on it (the native `disabled` was absent) and said `APPLY in progress` followed by an ellipsis (U+2026) in the status bar; after the answer DEBUG was still pressed, APPLY was enabled and the message read `Saved and applied. This change needs no restart. What you edited after pressing APPLY is not saved yet. Press APPLY again to save it.`; pressing APPLY again sent `{"system":{"log_level":"DEBUG"}}` and the draft emptied.

**The longest message (step 6).** After a save that asked for a restart, a held save with an edit made meanwhile and a failed read of the new values (503), the status bar reads `Saved and applied. An earlier save asked for a restart. Could not reload the values (config GET failed: 503). What you edited after pressing APPLY is not saved yet. Press APPLY again to save it.` on the candidate (the base shows the same text without the added note). At 1440 px the element is 1,057 px wide with no overflow (`scrollWidth` equals `clientWidth`; the base's is 594 px), and at 390 px it is 239 px wide and 50 px high (the base's 30 px high) with no overflow; the document and the panel do not scroll sideways at either width, on either tree.

**The band with the marker (step 7).** At 900, 1000 and 1440 px, on the canvas and on the Work stage with one build (so that CANVAS, KANBAN, SYSTEM, WORK and BILLS show; the probe sets the build in the store), the band stays on one line (24 px high) and no button of the band overlaps another or the BRIDGE launcher. The Settings item is 139.9 px wide with the marker against 74.4 px without it, so the marker is 65.5 px, against the contract's estimate of about 71 px. At 900 px the widest band (the Work stage with the marker) is 731.0 px wide (665.5 px on the base) against its 780 px limit and ends at 743.1 px, with the BRIDGE launcher at 834.3 px; the contract's estimate for it was about 774 px.

**The two Playwright specs (step 8)** were run in the Playwright lab tree (`D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui`, a real install of Playwright 1.60.0, whose `ui/src` (968 files) and `ui/e2e` (51 files) `tools\sync_lab_s4.ps1` made identical by SHA-1 to the candidate's at 05:20:47Z, `lab-sync-w4.log`), each with its own dev server: `ui/e2e/ad1312s3-settings.spec.ts` **15 passed** (3 projects of 5 tests, 49.1 s, from 05:32:55Z, peak 2,346 MB) and `ui/e2e/ad1308s2b-band.spec.ts` **24 passed** (4 projects of 6 tests, 1.2 minutes, from 05:34:00Z, peak 1,996 MB). They were not run in the work tree, whose `ui/node_modules` is a junction (#2034 F325). A routed stub cannot show a real vessel's answer, and the contract's optional live check, which is the Captain's, was not run.

- **Reach.** The validation is in jsdom (the focused runs) and, for the browser check above, in Chromium with every request answered inside the browser (stubs); live reach was not measured, and the contract's optional live check, which is the Captain's (a reload with a draft against the running vessel, with Settings shown and with it closed, then DISCARD and a reload; section 12), was not run.

### Review

A fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builder, `claude-sonnet-5.5`, and from the Architect, `claude-opus-5-6`), by reading and searches. **No review round of the contract was run: the first review is the candidate review.**

- **The checks of the draft before any build** (the orchestrator, by command; they are not a review): the thirteen blob ids of the contract's section 15 equal the base's (read again at `562de3847`: What was built); each of the 20 blocks applies once and each of the 23 mutation rows' `old` occurs once (`check_blocks_bf1116.py`); the emitted files type-check over main `01641c2da` (exit 0); and the base runs (Red first).
- **The design** (the Architect, one read-only consult, call `w18-w4`: the request was saved at 02:41:28Z and the answer last written at 02:55:15Z on 2026-12-24; the answer's header lists `claude-haiku-5-5` and `claude-opus-5-6` and an exit code of 4, because two of its reads were denied, and the answer stands): one contract. F197 and F192 both held at `refs/review/w4-base`, and no change since their filing had touched the lines. For F197 it clears only the fields whose value is still the one that was sent and says what is left over. For F192 its earlier ruling of the draft wave stands (a `beforeunload` prompt, no stored draft), with one addition the code forces: `App.tsx` and `transformersStt.ts` already end the camera and the speech captures on `beforeunload`, so a prompt the Captain answers by staying would have caused a new silent loss, and both teardowns move to `pagehide`. The rejected alternatives are in the contract's section 2.
- **The built candidate** (one round, the whole candidate at `c7b463185`: the contract and `git diff 562de3847 HEAD -- ui`; the brief `review-bf1126-candidate-brief.md` of 7,228 bytes, saved at 03:49:41Z, and the report `review-bf1126-candidate-report.md`, saved at 04:00:32Z; 551 s by the report): `READY`, `Size findings: 0`, no finding (its report: "Must fix before commit: none. File and schedule: none."). The brief gave the contract's section 10 as twelve properties with the seams named and said what the orchestrator had measured; the report holds all twelve, by reading and searches, with these anchors: the sent snapshot taken before any await and compared with `Object.is` (`useSettingsStore.ts:300-363`); `afterSave` used by the three successful-save writes (`:104-114`, `:347`, `:354`, `:361`) and by neither the refused-save nor the exception branches (`:364-388`); every reader and writer of `applying`, with no reader of the removed module variable left; the button and the status bar reading the store (`SettingsTopBar.tsx:25,108-109,184-185`); the listener's effect depending on `dirty`, cleaning up after itself and running before the closed-panel return (`SettingsPanel.tsx:48-71`); both teardown handler bodies preserved and registered on `pagehide`, with `CompactApp` mounting no `SettingsPanel`; the idle markup equal to the base's by source equivalence ("not rendered"); the focus rule kept, with a pending APPLY focusable; the new cases starting held requests inside `try` and `finally` with premises first, and D-3 the documented green guard, not regression evidence (its note that D-3 does not fail on the base is the contract's own); every whole-state reset or builder of the Settings store deriving from `getInitialState` except the initializer, which supplies `applying: false` (21 test files, none needing the new field), and two test files that restore a captured whole state, which carries the new field along (`Artifact.ad1074c.test.tsx:362,378` and `IntentSurface.audioRender.test.tsx:56,122`; neither needs a repair); and four source-text consumers (`convertedAreas.guard.test.ts`, `singleEntry.guard.ad1308.test.ts`, `App.bf710.test.tsx` and `ShipNav.ad1308s2b.test.tsx`) compatible; and the diff being the ten allowed UI files and the build prompt. It ran no test, build, server, browser or probe; it did not verify rendered geometry, native dialog, focus and media behaviour, runtime performance, or the orchestrator's hashes, compiler result and recorded runs.

### Departures

None from the contract. The ten files equal the oracle's stage final, and the Builder (a fresh `claude-sonnet-5.5` agent, one delegation: its report's header gives 2,325 s elapsed, and its guarded runs are stamped 03:38:41Z to 03:40:53Z by their `rootStart`; it counts four runs where `vitest-guarded.csv` and `%TEMP%\hxi-capped` hold three, M1, A and B) applied the 17 production blocks, created TP and TA, applied T1-E1 and returned no finding against the contract or the tree, no departure and no comment of its own (the `BF-1126` strings in the ten files, 3, 0, 1, 1, 1, 1, 0, 1, 4 and 1 in the order of its table, come from the contract's blocks). Its reported execution details: TP and TA were created with a single line ending after the last line (as the brief says); Run M1 used `--reporter=verbose` and Runs A and B `--reporter=default` (as the brief says); Run A's file list is Run M1's three and then the contract's nine, in order (as the brief says); it read only the Testing Standards section of `engineering-principles.md`, lines 36 to 61 (the brief's starting point); and the `edit` calls for one file were batched in one response, in the contract's order (its own practice). No command of its failed with `Access is denied`, and it ran nothing that starts Python. One wording of the contract is not followed on purpose: section 12's example of the pull request's title ends `reloads or closes`, and the rule beside it forbids the words close, fix and resolve in a title; the pull request's title says `reloads or leaves`.

### Findings recorded

- **Nothing from the review is left to file:** the candidate review returned no finding.
- **The contract's section 9 rows, to file on #2034 after a duplicate search:** 1. While an APPLY runs, DISCARD and "Discard and close" empty the draft but do not stop the save, and the strip says `Discard 1 unsaved change?` about a change that is being saved (that strip's text is pinned by `SettingsLifecycle.ad1312s3.test.tsx:271`). For a later HXI wave. 2. After a restart-required save the form shows the running value again, because `GET /api/config` returns the running config and the save does not change it; nothing in the form shows the value that waits for the restart. It needs a vessel answer: for the main lane, then the HXI. 3. The Settings store sends its five config requests without the page's crew-scope token, and all three routes carry `Depends(require_crew_scope)` (`src/probos/routers/config.py:231`, `:251` and `:260`): the contract's `useSettingsStore.ts:150`, `:177`, `:308` and `:392` are the base's anchors, and at `c7b463185` the requests are at `:165` (`_fetchSnapshot`, which serves two of the five: the token read at `:310` and the read of the new values at `:337`), `:192`, `:325` and `:400`. The class of F266 (F312, filed from the wave-3 branch, records the snapshot read alone: `readConfig`; this row names all five requests). For a later HXI wave.
- **Settled here, to tick on #2034:** F197 and F192.
- **The number.** BF-1126 was claimed on #2173 at 03:00Z on 2026-12-24 (comment `8018393133`; the text is saved as `_note-claim-bf1126.posted.md`). At that time the highest number the lane saw in any other source was the main lane's BF-1125 (#2246), and the next free BF number after BF-1126 was BF-1127 (the main lane holds BF-1124 and BF-1125). Run again at about 06:08Z on 2026-12-24, after the merge of `origin/main` (`tools\enum_bf.ps1` over the work tree): BF-1126 appears in this lane's own commits, build prompt and branch, in no issue title and in no other lane's source; the highest number in any source is BF-1127 (an issue title, the main lane's), so the next free number is BF-1128.
- **Stated limits** (the contract's sections 2, 8, 12 and 14): the config requests keep their URLs, headers and bodies, the token rule of BF-999, the one resend after a 403 and the absence of any time limit, so an APPLY that is never answered keeps its sign and a reload is the way out (the browser asks first while the draft holds a field); a refused save, or one with no answer, keeps the whole draft and shows its own message; DISCARD empties the draft at once, also while an APPLY runs, and does not stop that APPLY (row 1); Settings still closes when another place opens and keeps its draft (S3-D9); the draft is still in memory only, so a Captain who chooses to leave loses it, and the question's words are the browser's own; a browser may not ask where the page had no user interaction, and `beforeunload` is not reliable on mobile platforms (MDN, as the contract's section 8 cites it); `CompactApp.tsx` and `MobileShell.tsx` are unchanged (`CompactApp.tsx` mounts no `SettingsPanel` and keeps its camera stop on `beforeunload`); an edit made while an APPLY runs cannot be shown on demand on a live vessel, because no control holds the vessel's answer (section 12); and a time limit for the config requests and the same question for other typed text that a reload loses were considered and deferred (section 14).
