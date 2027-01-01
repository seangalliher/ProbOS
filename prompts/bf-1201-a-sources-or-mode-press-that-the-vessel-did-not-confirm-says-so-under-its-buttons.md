# BF-1201 -- A SOURCES or MODE press that the vessel did not confirm says so under its buttons

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31

**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01: after round 1 of the contract review (six findings, which the Architect held true against the tree: the guarantee that the same press sends the same list again, the Captain's recovery check, a sentence that an error changed nothing, the 503 of every MODE press, the premises of a follow-up row, and the camera's null-body case in the census); statements and two code comments (SS-2 and MM-2); no change of behaviour, case or mutation row. Round 2, of the delta, was READY with no finding.

**Status:** revision 1, after round 2 of the contract review
**Issue:** #2034 (F489). It stays open.
**Depends on:** BF-1192 (the model, and lines of the same panel; merged). It shares no production or test file with BF-1200 or BF-1202. All three add entries to `DECISIONS.md` and `PROGRESS.md`.
**Tests:** 19 new runs in 1 new file. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `310f8d23f934a87a9d6966cbf8f91349e6b20eb9` (read at `0fc581fe4bbf5b85ddd4b6741401815a0dbe2024`). The orchestrator re-anchors on the tree the batch is built on.

## 0. Scope

Settings, Perception: the MODE buttons, and the SOURCES buttons of each member in SOURCE BINDINGS. UI only.

**Short names:** **SS** `ui/src/store/useSourceBindingsStore.ts`; **MM** `ui/src/store/usePerceptionModeStore.ts`; **PL** `ui/src/components/settings/sections/PerceptionLivePanel.tsx`; **MS** `ui/src/store/useCameraMultiplexerStore.ts` (read only); **RP** `src/probos/routers/perception.py`; **TA** `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.unconfirmedWrites.bf1201.test.tsx` (new).

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| SS-1 to SS-3, MM-1 to MM-3, PL-1 to PL-5, TA | 19 | 18 fail, 1 passes | 1 to 25 | 630 files, 7,821 passed |

## 1. Problem

- **SOURCES.** `setSources` ends without a word when the answer has an error status (SS:65), when its body has no `ok` or no list (SS:67), and when the request fails or the body is not JSON (SS:66, 72-74).
- **MODE.** `setMode` does the same for an error status (MM:105), for a body without `mode` (MM:107), and for a failed request or a body that is not JSON (MM:111-113).

The buttons keep their old state, so the press looks as if it was not taken.

**What the vessel's answers mean** (by reading)

| Answer | SOURCES | MODE |
|---|---|---|
| 200 | bound (RP:820-824) | set (RP:400-401) |
| 400 | an unknown source (RP:787-791). The page sends none | an unknown mode (RP:396-399). The page sends none |
| 401, 403 | the crew-scope check, before the handler (`src/probos/routers/auth.py:52-72`) | the same |
| 404 | the member has no profile (RP:799-804) | not sent |
| 503 | no profile store (RP:795-798) | no mode controller (RP:387-392). Startup sets none when perception is off (`src/probos/startup/finalize.py:7216-7219, 7335-7339`) |
| 500, `persist_failed` | the store could not write it. The running vessel holds the change all the same (RP:805-815), and the next read answers with it (RP:763) | not sent |
| no answer | not known | not known |

**Reach.** Ordinary: the vessel is not reachable or answers with an error when he presses. A request that reaches the MODE handler after the crew-scope check gets 503 when startup left no controller, as on a vessel that started with perception off. Not measured in a browser.

## 2. Solution

**Rule.** Each store keeps the newest change: SS one for each member, MM one. When the vessel does not confirm that change, the entry gets a note, and PL shows it under the buttons.

| What came back | Under the SOURCES buttons of that member | Under the MODE buttons |
|---|---|---|
| any answer that does not confirm | `The vessel did not confirm the change of sources (500). If the buttons do not show your choice, press again.` | `The vessel did not confirm the change of mode (503).` |
| no answer | `The change of sources got no answer from the vessel. If the buttons do not show your choice, press again.` | `The change of mode got no answer from the vessel.` |

The number is the answer's status. The buttons keep their last state and work at once.

- **"Did not confirm"** is BF-1192's wording, and for its reason: after a 500 the running vessel holds the change, and after no answer nobody knows.
- **The advice for SOURCES is not BF-1192's.** "Check it with REFRESH DEVICES" would be wrong, because that button does not read the sources (PL:395). The list is computed from the member's bindings (SS:77-80), which his buttons also show (PL:434). So pressing the same button again sends the same list while that member's bindings have not changed, either through a read or through a confirmed write. After such a change the advice is still true: a button that does not show his choice asks for that choice when it is pressed. The "If" is needed: opening the table again reads the sources (PL:72-77), and an earlier press can be confirmed late (S-5). The buttons can then show his choice, and another press would take it back.
- **MODE has no advice.** Nothing in production reads the mode (F435), so there is nothing to check. A request that reaches the MODE handler after the crew-scope check gets 503 when startup left no controller (perception off), and another press does not change that.
- **The order** is BF-1192's. A new change puts its entry in the place of the old one, and the old note goes at once. A failure sets its note only while its entry is still there. A confirmed change touches no note.
- **Place.** The sources note is the next element after the row of buttons, in the member's row. BF-1192's camera note stays above them, under the select. The mode note is the next element after the MODE buttons, above the transitions.
- **`role="alert"`, no test id,** as BF-1192's line. The tests find it by its role inside the row or the section.

### Limits

- **A note stays** until the next change of the same kind (for SOURCES: of that member) or a reload of the page. A read does not clear it.
- **After a 500** the buttons can show his choice once the table is opened again, although it was not written. It can be gone after a restart.
- **A request without an end says nothing,** and nothing marks a change that is under way, as before.
- **Two changes under way:** a failed earlier one says nothing, and the buttons show the one that was confirmed last, as before. Two quick presses of different SOURCES buttons can also lose the first one, as before (section 9).
- **The sources note shows only in the open table,** while the member is in it.
- **A mode note does not say that perception is off.** The line at the top of the panel says what the settings hold.
- What a screen reader says was not measured.

### Rejected

- **A read of the sources at REFRESH DEVICES,** to keep BF-1192's words. It adds a request, and the sources' read has no guard like BF-1154's: a press that is confirmed while the read runs could be overwritten by the older answer.
- **A note that a read clears.** After a 500 it would go although the choice was not written.
- **One helper for the three stores.** It would change MS, which this row does not touch.
- **Notes in the panel's own state.** They are lost when Settings is left.
- **A text for each status,** or the vessel's own codes, as in BF-1192.

## 3. The change

Each SEARCH occurs once in its file.

### `ui/src/store/useSourceBindingsStore.ts`

**SS-1.**

```
<<<<<<< SEARCH
interface SourceBindingsState {
=======
/** BF-1201: one change of a member's sources. `note` is set when the vessel did not confirm it. */
interface SourcesChange { note: string | null }

interface SourceBindingsState {
  /** BF-1201 (#2034 F489): each member's newest change in this page load. A new one takes its place at once, and its note with it. */
  lastChange: Record<string, SourcesChange>;
>>>>>>> REPLACE
```

**SS-2.**

```
<<<<<<< SEARCH
export const useSourceBindingsStore = create<SourceBindingsState>((set, get) => ({
  bindings: {},
=======
/** BF-1201: "did not confirm", because the vessel may hold a change that it answered with an error, or did not answer. The same press
 * sends the same list again while that member's bindings have not changed, either through a read or through a confirmed write. */
const RETRY = 'If the buttons do not show your choice, press again.';
const unconfirmed = (status: number): string => `The vessel did not confirm the change of sources (${status}). ${RETRY}`;
const UNANSWERED = `The change of sources got no answer from the vessel. ${RETRY}`;

export const useSourceBindingsStore = create<SourceBindingsState>((set, get) => ({
  bindings: {},
  lastChange: {},
>>>>>>> REPLACE
```

**SS-3.**

```
<<<<<<< SEARCH
  setSources: async (agentId, sources) => {
    try {
      const resp = await fetch('/api/perception/sources/binding', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ agent_id: agentId, sources }),
      });
      if (!resp.ok) return;
      const json = await resp.json().catch(() => ({}));
      if (json?.ok && Array.isArray(json.sources)) {
        set((state) => ({
          bindings: { ...state.bindings, [agentId]: json.sources as string[] },
        }));
      }
    } catch {
      // Tier-2 — local state unchanged; operator retry will repost.
    }
  },
=======
  setSources: async (agentId, sources) => {
    const change: SourcesChange = { note: null };
    const put = (next: SourcesChange): void => set((state) => ({ lastChange: { ...state.lastChange, [agentId]: next } }));
    put(change);
    let note = UNANSWERED;
    try {
      const resp = await fetch('/api/perception/sources/binding', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ agent_id: agentId, sources }),
      });
      note = unconfirmed(resp.status);
      const json = resp.ok ? await resp.json() : null;
      if (json?.ok && Array.isArray(json.sources)) {
        set((state) => ({
          bindings: { ...state.bindings, [agentId]: json.sources as string[] },
        }));
        return; // confirmed: this change has no note
      }
    } catch {
      // Tier-2: no answer, or one that is not JSON. `note` says which, and the binding stays.
    }
    if (get().lastChange[agentId] === change) put({ note }); // a newer change speaks for itself
  },
>>>>>>> REPLACE
```

### `ui/src/store/usePerceptionModeStore.ts`

**MM-1.**

```
<<<<<<< SEARCH
interface PerceptionModeState {
=======
/** BF-1201: one change of the mode by its buttons. `note` is set when the vessel did not confirm it. */
interface ModeChange { note: string | null }

interface PerceptionModeState {
  /** BF-1201 (#2034 F489): the newest change in this page load. A new one takes its place at once, and its note with it. */
  lastChange: ModeChange | null;
>>>>>>> REPLACE
```

**MM-2.**

```
<<<<<<< SEARCH
export const usePerceptionModeStore = create<PerceptionModeState>((set) => ({
  mode: null,
=======
/** BF-1201: no advice to press again. A request that reaches the MODE handler after the crew-scope check gets 503 when startup left no
 * controller (perception off). */
const unconfirmed = (status: number): string => `The vessel did not confirm the change of mode (${status}).`;
const UNANSWERED = 'The change of mode got no answer from the vessel.';

export const usePerceptionModeStore = create<PerceptionModeState>((set, get) => ({
  lastChange: null,
  mode: null,
>>>>>>> REPLACE
```

**MM-3.**

```
<<<<<<< SEARCH
  setMode: async (mode: PerceptionMode) => {
    try {
      const resp = await fetch('/api/perception/mode', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode }),
      });
      if (resp.ok) {
        const json = await resp.json();
        if (json.mode) {
          set({ mode: json.mode as PerceptionMode });
        }
      }
    } catch {
      // Tier-2: silent fail; operator can retry.
    }
  },
=======
  setMode: async (mode: PerceptionMode) => {
    const change: ModeChange = { note: null };
    set({ lastChange: change });
    let note = UNANSWERED;
    try {
      const resp = await fetch('/api/perception/mode', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode }),
      });
      note = unconfirmed(resp.status);
      const json = resp.ok ? await resp.json() : null;
      if (json?.mode) {
        set({ mode: json.mode as PerceptionMode });
        return; // confirmed: this change has no note
      }
    } catch {
      // Tier-2: no answer, or one that is not JSON. `note` says which, and the mode stays.
    }
    if (get().lastChange === change) set({ lastChange: { note } }); // a newer change speaks for itself
  },
>>>>>>> REPLACE
```

### `ui/src/components/settings/sections/PerceptionLivePanel.tsx`

**PL-1.**

```
<<<<<<< SEARCH
  const setPerceptionMode = usePerceptionModeStore((s) => s.setMode);
=======
  const setPerceptionMode = usePerceptionModeStore((s) => s.setMode);
  const modeNote = usePerceptionModeStore((s) => s.lastChange?.note); // BF-1201
>>>>>>> REPLACE
```

**PL-2.**

```
<<<<<<< SEARCH
  const toggleSourceForAgent = useSourceBindingsStore((s) => s.toggleSource);
=======
  const toggleSourceForAgent = useSourceBindingsStore((s) => s.toggleSource);
  const sourceChanges = useSourceBindingsStore((s) => s.lastChange); // BF-1201
>>>>>>> REPLACE
```

**PL-3.**

```
<<<<<<< SEARCH
              const failure = lastChange[agentId]?.note;
=======
              const failure = lastChange[agentId]?.note;
              const sourcesNote = sourceChanges[agentId]?.note;
>>>>>>> REPLACE
```

**PL-4.**

```
<<<<<<< SEARCH
              {candidate.toUpperCase()}
            </button>
          ))}
        </div>
=======
              {candidate.toUpperCase()}
            </button>
          ))}
        </div>
        {modeNote && <div role="alert" style={{ fontSize: 9, color: '#e07060', lineHeight: 1.4, marginBottom: 6 }}>{modeNote}</div>}
>>>>>>> REPLACE
```

**PL-5.**

```
<<<<<<< SEARCH
                          {src.toUpperCase()}
                        </button>
                      );
                    })}
                  </div>
=======
                          {src.toUpperCase()}
                        </button>
                      );
                    })}
                  </div>
                  {sourcesNote && <div role="alert" style={{ color: '#e07060', lineHeight: 1.4 }}>{sourcesNote}</div>}
>>>>>>> REPLACE
```

## 4. Tests

A new file. The double of `PerceptionLivePanel.unbind.bf1183.test.tsx` answers the sources' read with one constant and has neither POST. `ad1378Routes` lists the requests, fails a case on any other, and can change an answer inside a case.

**TA-1.** New file `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.unconfirmedWrites.bf1201.test.tsx`, the whole file:

```tsx
/** BF-1201 (#2034 F489): a SOURCES press or a MODE press that the vessel did not confirm says so under its buttons. The panel and the
 * stores are real. `uninstallRoutes` fails a case that asked for an unlisted request. */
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
```

| Case | On the base: the first failing assertion |
|---|---|
| S-1, all five; M-1, all four | the note: none |
| S-2, M-2 | the premise that the first press left a note |
| S-3, M-3 | the last assertion. The parts before it hold on the base too; rows 8 and 21 of section 6 show that they can fail |
| S-4, S-6 | the first note |
| S-5, M-4 | the note of the newer press |
| S-7 | the second note |
| K-1 | none: it passes |

- **Timers of the code under test.** `setSources`, `setMode` and the panel's own code start none. The roster read sets a 15 s deadline (`ui/src/utils/resourceState.ts:14, 102-105`) and clears it when the read ends (`:115`). Every case that opens the table answers that read at once. The file runs on fake timers. No case starts the camera. A held answer is no timer, and the teardown releases it.
- **Shapes that this vessel does not send** (by reading): "not ok", "no list" and "no mode". They guard the branches.
- **Focus.** `fireEvent.click` moves none, and no case asserts one.

**The consumers.** Two existing test files press one of these buttons. Both get a confirmation, so they stay green and no note shows: `PerceptionLivePanel.sourceBindings.test.tsx:81-115` and `PerceptionLivePanel.modeSection.test.tsx:99-115`. Both replace `fetch` by a mock that gives one answer to every request. The cases N-1 to N-6 of `PerceptionLivePanel.unbind.bf1183.test.tsx` read every alert of a member's row, but none of them presses a SOURCES button.

**No browser row.** Each note is a line of text in the normal flow, after its buttons, in a page that scrolls (`SettingsMain.tsx:258`). So it cannot cover another element, and the pressed buttons stay where they are. What stands below moves down by the height of the note. TA pins both places. By reading, the pressed button stays mounted and enabled, so its focus is expected to stay. No layout or focus was measured.

## 5. Enumeration

**The class:** a write that the page makes and whose failure is silent. Two searches over `ui/src`, tests left out: `api/perception`, and the POST, PUT, PATCH and DELETE requests of `ui/src/store` with what follows their failure.

| Write | A failure |
|---|---|
| `setSources` (SS:60), `setMode` (MM:100) | silent: **this change** |
| `bindAgent` (MS:89) | says so (BF-1192) |
| `/camera/frame`, one shared picture (`ui/src/hooks/useScreenShare.ts:103`) | both callers show "Screen share cancelled or failed." (`ProfileChatTab.tsx:2771`, `WardRoomThreadDetail.tsx:273`) |
| `/camera/frame`, the live camera and screen (`useCameraStream.ts:211`, `useScreenStream.ts:144`) | a 503 stops the stream and is shown, except a camera 503 whose JSON body is `null`: the camera stops and no text is set (`useCameraStream.ts:213-220, 235-237`; the camera half of F472, injected-only, already on #2034). Other failures drop the frame, and a later one follows. Not a press |
| `/voice-activity` (`ui/src/audio/voiceActivity.ts:316`) | silent by design: sent by the page, not by a press |
| `/engage` after a wake phrase (`ui/src/components/IntentSurface.tsx:276`) | a lost request is logged; an error status is not: section 9, row 3 |
| `activateBill` (`ui/src/store/useStore.ts:3322-3336`) | silent: section 9, row 2 |
| the other writes of `ui/src/store` | they return or show an outcome |

## 6. Mutation table

25 rows. Each `old` occurs once in its final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | SS | `let note = UNANSWERED;` | `let note = '';` | S-1 [no answer], S-4 |
| 2 | SS | `note = unconfirmed(resp.status);` | `void unconfirmed(resp.status);` | S-1 [refused] |
| 3 | SS | `const json = resp.ok ? await resp.json() : null;` | `if (!resp.ok) return; const json = await resp.json();` | S-1 [refused] |
| 4 | SS | `if (json?.ok && Array.isArray(json.sources)) {` | `if (Array.isArray(json?.sources)) {` | S-1 [not ok] |
| 5 | SS | `if (json?.ok && Array.isArray(json.sources)) {` | `if (json?.ok) {` | S-1 [no list] |
| 6 | SS | `const json = resp.ok ? await resp.json() : null;` | `const json = resp.ok ? await resp.json().catch(() => ({ ok: true, sources })) : null;` | S-1 [not JSON] |
| 7 | SS | `put(change);` | `put(Object.assign(change, { note: get().lastChange[agentId]?.note ?? null }));` | S-2 |
| 8 | SS | `if (get().lastChange[agentId] === change) put({ note });` | `put({ note });` | S-3 |
| 9 | SS | `{ ...state.lastChange, [agentId]: next }` | `{ [agentId]: next }` | S-4 |
| 10 | SS | `return; // confirmed: this change has no note` | `put(change); return;` | S-5 |
| 11 | SS | `set({ bindings: out, loaded: true });` | `set({ bindings: out, loaded: true, lastChange: {} });` | S-6 |
| 12 | SS | `put({ note });` | `put({ note }); set((state) => ({ bindings: { ...state.bindings, [agentId]: sources } }));` | S-1 [refused] |
| 13 | PL | `const sourcesNote = sourceChanges[agentId]?.note;` | `const sourcesNote = Object.values(sourceChanges).find((c) => c.note)?.note;` | S-4 |
| 14 | PL | `{sourcesNote && <div role="alert"` | `{sourcesNote && <div role="note"` | S-1 [refused] |
| 15 | MM | `let note = UNANSWERED;` | `let note = '';` | M-1 [no answer] |
| 16 | MM | `note = unconfirmed(resp.status);` | `void unconfirmed(resp.status);` | M-1 [refused] |
| 17 | MM | `const json = resp.ok ? await resp.json() : null;` | `if (!resp.ok) return; const json = await resp.json();` | M-1 [refused] |
| 18 | MM | `if (json?.mode) {` | `if (resp.ok) {` | M-1 [no mode] |
| 19 | MM | `const json = resp.ok ? await resp.json() : null;` | `const json = resp.ok ? await resp.json().catch(() => ({ mode })) : null;` | M-1 [not JSON] |
| 20 | MM | `set({ lastChange: change });` | `set({ lastChange: Object.assign(change, { note: get().lastChange?.note ?? null }) });` | M-2 |
| 21 | MM | `if (get().lastChange === change) set({ lastChange: { note } });` | `set({ lastChange: { note } });` | M-3 |
| 22 | MM | `return; // confirmed: this change has no note` | `set({ lastChange: change }); return;` | M-4 |
| 23 | MM | `set({ lastChange: { note } });` | `set({ lastChange: { note }, mode });` | M-1 [refused] |
| 24 | PL | `{modeNote && <div role="alert"` | `{modeNote && <div role="note"` | M-1 [refused] |
| 25 | PL | `{modeNote && <div` | `{modeNote === '' && <div` | M-1 [refused] |

- **Rows 7 and 20** keep the old note while the next change runs. **Rows 12 and 23** show a choice that was not confirmed.
- **Bounded.** No row changes the dependencies of an effect or the identity of an action, and no row writes to a store from an effect or a render. Each adds at most one store write to one press or to one read. No effect of PL depends on `lastChange`. So no case can loop.

The campaign runs once, on the reviewed tree. Its baseline is TA (19 runs), and every row runs TA alone. Record the base tree and the sha256 of SS, MM, PL and TA.

## 7. Milestones

One Builder delegation, about 12 tool calls; stop and report at 20. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in SS, MM, PL or the route helper since the tree in the header goes to the Architect. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Applies all blocks** in a scratch tree, records the four sha256 values, and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of Run B and of the whole suite.

| Run | Files |
|---|---|
| A (1) | TA |
| B (16) | `PerceptionLivePanel.sourceBindings`, `PerceptionLivePanel.modeSection`, `PerceptionLivePanel.cameraBindings`, `PerceptionLivePanel.unbind.bf1183`, `PerceptionLivePanel.bindingNotes.bf1153`, `PerceptionLivePanel.unnamedCameras.bf1162`, `cameraBindings.bf1154`, `PerceptionParentChild`, `SettingsFields.ad1312s3`, `CameraLiveIndicator.modeBadge`, `CameraLiveIndicator.perAgent`, `CameraLiveIndicator.speech`, `voiceActivity.test`, `voiceActivity.inflight`, `voiceActivity.fanout`, `singleEntry.guard.ad1308` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file. Run B is counted on the base and on the candidate. TA is expected to read 0. BF-1192's Build notes recorded 7 for `PerceptionLivePanel.sourceBindings`, 4 for `PerceptionLivePanel.cameraBindings` and 1 for `PerceptionLivePanel.modeSection`. No rise is expected: the new store write at a press comes inside `fireEvent`, and a confirmed press writes once after it, as before. More than 0 in TA, or a rise in a file of Run B, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA on the base; Run A | 19 run, 18 fail and 1 passes, each fail at the assertion of section 4, no hang |
| M2 | SS-1 to SS-3, MM-1 to MM-3, PL-1 to PL-5; Runs A and B | A 19 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 25 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The vessel, its routes, and the two requests: address, method, header and body.
- What a confirmed press does, how `toggleSource` computes its list, and both stores' reads. An earlier press that is confirmed late still changes the buttons (S-5, M-4): to change that is not a goal here.
- REFRESH DEVICES, the camera select and its note (BF-1192), and the lines about ambient vision.
- The mode's badge, its transitions and the per-member modes, which nothing loads (F435).

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F489 on #2034.

**New rows for #2034,** after a duplicate search. All are pre-existing and by reading.

1. **A SOURCES press can undo another choice without a word** (P3, ordinary reach; size: small). `toggleSource` computes its list from the last confirmed one, or from both sources when it has none (SS:76-82).
   - Two quick presses of different buttons of one member, the second before the first write is confirmed: the second sends a list without the first's change.
   - When no source list is known for that member (no read has succeeded yet, or the last answer had no list for him): both buttons show as pressed, and a press replaces the stored choice by one computed from that default. A read that fails with an error status or an exception keeps a list that is already known (SS:36-39, 53-56).
   - It is a row of its own: F491 is about answers that cross, this one about the list that a press computes.
   - Search terms: `toggleSource`, `last confirmed`, `SOURCES`.
2. **Activating a bill says nothing when its write fails** (P3, ordinary reach: the vessel refuses it or does not answer; size: small). `activateBill` returns `null` (`useStore.ts:3322-3336`), and its only caller then does nothing (`BillDashboard.tsx:192-195`). Search terms: `activateBill`, `bills/activate`, `BillDashboard`.
3. **A refused wake-word engagement leaves no trace** (P4, ordinary reach: the vessel has no controller for the member; size: no). `IntentSurface.tsx:276-287` logs only a request that fails, not an error status. The chat message goes out all the same. Search terms: `perception/engage`, `AD-733c-3`.

**Amendments of rows on #2034**

- **F490 (main lane, vessel):** the sources have the same defect. The route sets `bound_sources` on the held profile and answers 500 without putting the old list back (RP:805-815).
- **F491:** `setSources` and `setMode` also store each confirmed answer in the order of the answers (S-5 and M-4 show it). The sources' read has no guard either: an answer that left before a confirmed press can replace it (SS:33-57).

**Already rows, unchanged:** F435 (nothing reads the mode), F492 (no crew-scope token on these requests).

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. Every SOURCES press and every MODE press that ends without a confirmation leaves a note under its buttons, if no newer change of the same kind (for SOURCES: of that member) was started. A confirmed press leaves none of its own.
2. A late failure of an earlier press shows nothing. A late confirmation of an earlier press leaves the newer note.
3. A member's note is neither shown for nor cleared by another member's press, a camera change, a MODE press or a read.
4. An unconfirmed press changes no button, and the same SOURCES press sends the same list while that member's bindings have not changed, either through a read or through a confirmed write.
5. The requests are the same as on the base.
6. The texts are true for each answer in section 1's table, also after the table was opened again.
7. The cases fail on the base at the assertions of section 4. No case makes a request that is not listed, and none leaves a held answer or a timer behind.
8. The files compile under `strict`, and each `old` of section 6 occurs once in its final file.
9. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1201, claimed on #2173 (`8264780183`, confirmed in `8266209958`). The Architect found no use in the commit messages of all refs or in this tree on 2026-12-31. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1201 -- A SOURCES or MODE press that the vessel did not confirm says so under its buttons (<date>, #2034 F489)
- **The rule.** In Settings, Perception, the page keeps each member's newest change of sources and the newest change of the mode. When the vessel does not confirm that change, an alert under the buttons says so, with the status, or that no answer came. The buttons keep their last state.
- **The words.** "Did not confirm", as for the camera: after a 500 the running vessel holds the sources although they were not written. The sources note adds "If the buttons do not show your choice, press again": the same press sends the same list while that member's bindings have not changed, either through a read or through a confirmed write, and after such a change the buttons can already show the choice. The mode note gives no advice: a vessel that started with perception off refuses every press.
- **The order.** A new change takes the old note away when it starts. A late failure of an earlier change says nothing, and a late confirmation of an earlier change leaves the newer note. Members do not share notes.
- **What it does not cover.** A note stays until the next change of the same kind (for the sources: of that member) or a reload of the page; a read does not clear it. After a 500 the buttons can show a choice that is gone after a restart. A request that never ends says nothing, and nothing marks a change that is under way. With two changes under way, the buttons show the one that was confirmed last, and two quick presses of different SOURCES buttons can lose the first. The sources note shows only in the open table, while the member is in it. The mode note does not say that perception is off.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1201 (<date>), #2034 -- A SOURCES or MODE press that the vessel did not confirm says so under its buttons.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: the rows and amendments of section 9.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: a sources or mode press that the vessel did not confirm says so`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1201: a SOURCES or MODE press that the vessel did not confirm says so (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1201 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In Settings, Perception, a press of a SOURCES or MODE button that did not reach the vessel, or that it answered with an error, left the buttons as they were and said nothing.
  - Now a line under the buttons says that the vessel did not confirm the change, with the status, or that no answer came. Each crew member has his own line for the sources. A line goes at the next press of the same kind.
  - What it does not do: a line stays until that next press or a reload of the page. After an error with status 500 the running vessel can hold the new sources although they were not written, so a restart may bring the old ones. A request that never ends says nothing. Two quick presses of different SOURCES buttons can still lose the first. On a vessel that started with perception off, every MODE press gets the line, and the line does not give that reason.
  - No request changes.
  - The change was tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite on the candidate: **630** files, **7,821** passed, 1 skipped with this change alone. If the measured base differs from 629 files and 7,802 passed, add 1 file and 19 passed to it.

**The Captain,** optional, after rebuilding `ui/dist`; not run against the real vessel. Open Settings, Perception and SOURCE BINDINGS. In the browser's developer tools, set the network to Offline. Press a SOURCES button and a MODE button: the buttons stay, and each group has its line for no answer. Nothing is written. Set the network back to normal and reload the page: the lines are gone. Pressing again instead stores the sources, or changes the mode, if the vessel accepts it. A refusal by a missing mode controller, a missing profile store or the crew-scope check can remain after the network is back, and the press then leaves a line again, with the status.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 25 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: BF-1192's entry that only its own write may finish, its wording and its alert. Its contract found this row. Not adopted: its advice (section 2).

**External.** None searched: these are two texts on one page of our own.

**Blind spots that the row does not name**

- REFRESH DEVICES does not read the sources.
- Opening the table again can show a choice that was not confirmed (S-6).
- A vessel with perception off refuses every MODE press.
- Two notes can stand in one member's row (S-7).

## 15. Verified Against Codebase (2026-12-31, tree `0fc581fe4`)

| Claim | Line |
|---|---|
| the sources' read, write and toggle | SS:33-57, 58-75, 76-82 |
| the mode's read and write | MM:63-97, 98-114 |
| the model | MS:15-22, 40-44, 83-105 |
| the MODE buttons and the transitions | PL:223-252, 253-270 |
| the reads at opening; REFRESH DEVICES | PL:72-77; 393-395 |
| a member's row, the camera note, the SOURCES buttons | PL:439-450, 519, 530-571 |
| the routes | RP:381-401, 742-768, 771-824 |
| the store hands out the profile it holds, keeps an update in memory and then writes; a failed write raises | `src/probos/crew_profile.py:644-646, 666-670, 684-698` |
| a manual change of mode is not held back by the cooldown | `src/probos/perception/mode_controller.py:191-198` |
| the route helper: unlisted requests, function handlers, a text body, a changed route | `ui/src/__tests__/helpers/ad1378Routes.ts:131-135, 137, 111, 160-163` |
| `strict`; ES2020; the tests are type-checked | `ui/tsconfig.json:3, 14, 21` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| nothing else calls the two writes | `setSources\|toggleSource\|setMode` over `ui/src` (`\|` stands for the bar) | `setSources`: SS:81. `toggleSource`: PL:66, used at PL:553. The mode store's `setMode`: PL:47, used at PL:228. The other `setMode` hits are local states of other components |
| nothing in production reads the mode or calls its `refresh` | `usePerceptionModeStore` over `ui/src`, tests left out | `CameraLiveIndicator.tsx:80-82`, `voiceActivity.ts:306`, PL:45-48: none is `refresh` |
| no test replaces the two stores or the panel by a module mock | `vi.mock` with one of the three names over `ui/src` | 0 |
| only two existing test files press these buttons | `perception-source-pill\|perception-mode-button` over the tests of `ui/src` | `PerceptionLivePanel.sourceBindings`, `PerceptionLivePanel.modeSection` |
| no browser spec uses them | `SOURCE BINDINGS\|perception-mode\|perception-source\|PerceptionLive` over `ui/e2e` | 0 |
| the new names and texts are free | `SourcesChange\|ModeChange\|sourceChanges\|sourcesNote\|modeNote\|change of sources\|change of mode` over `ui/src` | 0 |
| the number is free | `BF-1201\|bf1201` over `prompts`, `docs`, `src`, `ui/src`, `ui/e2e` and the two trackers; `git log --all --grep=BF-1201` | 0; 0 |
| no row on #2034 names the three new follow-ups | `toggleSource`, `activateBill`, `bills`, `perception/engage`, `AD-733c-3` in the lane's dump of #2034 | 0 |
| the anchors of the two trackers occur once | `^## Era V` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines and the mutation killers are by reading.
