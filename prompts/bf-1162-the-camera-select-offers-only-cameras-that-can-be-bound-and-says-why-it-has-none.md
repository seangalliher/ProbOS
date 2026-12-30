# BF-1162 -- the camera select offers only cameras that can be bound, and says why it has none

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-29

**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-29

**Revised by:** the orchestrator, 2026-12-30 (revision 1b, after contract review round 2: one P4 text finding, R2-1, the condition of the line restated in four places; no block, test or mutation row changes)

**Status:** revision 1b, after contract review round 2
**Issue:** #2034 (F437). It stays open.
**Depends on:** BF-1153 and BF-1154, both in this tree. BF-1157, BF-1160, BF-1161 and BF-1163 may merge before or after it.
**Tests:** 10 new runs in 1 new file. One existing case changes one number. None is retired.
**Tree of every anchor:** `09dbb6e33a17bd66fcf8370050309f379abf4d60`, `HEAD:ui` = `752656cc3526e19e2a997d749846a3fd0e60062a`. Line numbers are those of this tree; they move in the built files.

## 0. Scope

Settings, Perception, SOURCE BINDINGS: the select of each member no longer has a blank entry for a camera that the browser lists without an id. While the last list holds only such cameras and no camera is live, one line says why there is none to choose and what to do. UI only.

**Short names:** **PL** `ui/src/components/settings/sections/PerceptionLivePanel.tsx`; **BN** `ui/src/components/settings/sections/cameraBindingNotes.ts`; **MS** `ui/src/store/useCameraMultiplexerStore.ts` (not changed); **TA** `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.unnamedCameras.bf1162.test.tsx` (new); **TB** `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.bindingNotes.bf1153.test.tsx`; **HP** `ui/e2e/_helpers.ts`.

| Part | Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|---|
| one part | PL-2 to PL-5, TA-1, TB-1 | 10 | 6 fail, 4 pass; one run of TB fails | 1 to 11 | 615 files, 7,589 passed |

**Exit rule.** The change lands whole or not at all. Without the line, a select with only "(unbound)" does not say why.

## 1. Problem

| Premise | Evidence |
|---|---|
| The select has "(unbound)" with the value `''`, one option for each camera of the browser's list, and one for a bound camera that is not in it | PL:462-469 |
| The list is what `enumerateDevices()` gives, filtered to cameras. Nothing removes an entry without an id | MS:61-66 |
| A browser can hold back what it knows of its cameras until this page may see it. It then lists an entry without a name and an id | section 14; BN:34-35 |
| Such an entry reads as nothing and has the value `''`. Two or more of them share one key | PL:464-465 |
| Choosing one sends `device_id: ''`, which the vessel takes as "clear" | PL:451; `src/probos/routers/perception.py:699, 713` |
| After that answer the member's row leaves the table until the next successful read of the bindings | MS:85; PL:417 |
| Nothing reads the list again when a camera is opened. Only opening the table and REFRESH DEVICES do | PL:69-74, 390 |

**Reach.** Ordinary: the table opened while the browser still holds the ids back, for example before this page has used a camera. A bound member can lose his camera by a choice that looks empty.

**What the page knows.** Whether the last list has cameras and whether any of them has an id, and from `active` in the camera store whether a camera is live on this page. It does not know the permission, and it does not conclude it from the list.

## 2. Solution

### Rules

1. The select offers only cameras that have an id. An entry with an id and no name stays, shown by the first eight characters of its id as before: it can be bound.
2. `''` means "(unbound)" and nothing else.
3. While the last list has cameras and none has an id, and no camera is live, one line under REFRESH DEVICES says: "This browser has not named its cameras yet. START above asks to use one and then sends frames." With a live camera that button says STOP, so the line is not there.
4. While a camera is live on this page and the list has no ids, the list is read again, once for each time that both become true together. If the browser now gives the ids, the select has the cameras without another press.
5. A bound camera keeps its option, also while the list has no ids.

**What the Captain sees.** While the last list has cameras and none has an id: "(unbound)", his bound camera if there is one, and, with no camera live, the line. After START and his permission the line goes, and when the second read has brought the ids, the cameras stand there by label, or by the first eight characters of the id for a camera without a label (rule 1).

### Limits

- Without a live camera the line stands while the last list has cameras and none has an id; a new list ends it when the list has an id or has no camera. If he allows the camera in another tab or in the browser's settings, REFRESH DEVICES reads the list again. A browser can still give no ids then, until this page itself has opened a camera (Firefox, by its source); START does that.
- START sends frames, as it always did. The line says so. If the browser wants a capture first, this section has no way to the names without starting the camera. If it gives them already, opening the table or REFRESH DEVICES is enough.
- With an empty list there is no line, as before. The page cannot tell "no camera" from "the list could not be read" (MS:63, 68).
- The line does not depend on the members: it also stands when the table has none.
- STOP does not read the list again. The names stay as they were read.
- While a camera is live and the list has no ids, there is no line, and the select has only "(unbound)" and the bound camera. That is expected only until the second read ends (section 14). If a browser gives no ids even then, nothing says so, and REFRESH DEVICES asks again.
- Only Chromium is measured (section 12).

### Rejected

- **A button that opens the camera only for its names.** It opens the camera outside `useCameraStream.ts`, which the indicator and REVOKE follow. START already asks.
- **A disabled option as the hint.** It would repeat the sentence in every select, where a long text is cut.
- **Filtering in the store.** The panel could then not tell "no names yet" from "no camera".
- **A value of its own for "no camera".** The vessel's contract is that `''` clears.
- **`navigator.permissions` or a `devicechange` listener.** A permission does not say that the list has ids. The list and `active` tell what the select needs.

## 3. The change

Blocks are applied in order. Each SEARCH occurs once in its file at the time it is applied.

Revision 1 removed BN-1 and PL-1. The other blocks keep their names, and BN does not change.

**PL-2.** `ui/src/components/settings/sections/PerceptionLivePanel.tsx`, the state of the list:

```
<<<<<<< SEARCH
  const devices = useCameraMultiplexerStore((s) => s.devices);
=======
  const devices = useCameraMultiplexerStore((s) => s.devices);
  // BF-1162: the last list has cameras, and none of them has an id.
  const unnamed = devices.length > 0 && devices.every((d) => d.deviceId === '');
>>>>>>> REPLACE
```

**PL-3.** The second read:

```
<<<<<<< SEARCH
  }, [bindingsExpanded, refreshBindings, refreshSourceBindings]);
=======
  }, [bindingsExpanded, refreshBindings, refreshSourceBindings]);
  // BF-1162 (#2034 F437): with a camera live the browser may give the ids that the last list lacks, so it is read again.
  useEffect(() => { if (cameraActive && unnamed) void refreshBindings(); }, [cameraActive, unnamed, refreshBindings]);
>>>>>>> REPLACE
```

**PL-4.** The line:

```
<<<<<<< SEARCH
              REFRESH DEVICES
            </button>
=======
              REFRESH DEVICES
            </button>
            {unnamed && !cameraActive && (
              <div
                data-testid="perception-cameras-unnamed"
                style={{ fontSize: 9, color: STROKE_ENGINEERING, lineHeight: 1.4, marginBottom: 6 }}
              >
                This browser has not named its cameras yet. START above asks to use one and then sends frames.
              </div>
            )}
>>>>>>> REPLACE
```

**PL-5.** The options:

```
<<<<<<< SEARCH
                    {devices.map((d) => (
=======
                    {/* BF-1162: an entry without an id cannot be bound. Its value would be that of "(unbound)". */}
                    {devices.filter((d) => d.deviceId !== '').map((d) => (
>>>>>>> REPLACE
```

## 4. Tests

**TB-1.** `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.bindingNotes.bf1153.test.tsx`. This number pinned the blank entry:

```
<<<<<<< SEARCH
    { name: 'a list without ids', list: [camera('', '')], text: 'camera side-cam', options: 2 },
=======
    // BF-1162: 1, not 2. The entry without an id is no longer offered.
    { name: 'a list without ids', list: [camera('', '')], text: 'camera side-cam', options: 1 },
>>>>>>> REPLACE
```

**TA-1.** New file `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.unnamedCameras.bf1162.test.tsx`:

```tsx
/** BF-1162 (#2034 F437): the camera select offers only cameras with an id. While the last list has cameras and none has an id, and
 * no camera is live, one line says why there is none to choose. The panel, the stores and the camera hook are real. The
 * browser's list is a double: it gives ids once the camera is allowed. `fetch` answers the routes below, and a request for
 * anything else fails the case. No case waits for the first frame. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import PerceptionLivePanel from '../PerceptionLivePanel';
import { _testReset } from '../../../../hooks/useCameraStream';
import { useCameraMultiplexerStore } from '../../../../store/useCameraMultiplexerStore';
import { useCameraStore } from '../../../../store/useCameraStore';
import { useSettingsStore, type ConfigSnapshot } from '../../../../store/useSettingsStore';
import { useSourceBindingsStore } from '../../../../store/useSourceBindingsStore';

const LINE = 'This browser has not named its cameras yet. START above asks to use one and then sends frames.';

const camera = (deviceId: string, label: string): MediaDeviceInfo => (
  { kind: 'videoinput', deviceId, groupId: 'g', label, toJSON: () => ({}) }
);
const BLANK = camera('', '');
const FRONT = camera('front-cam-0001', 'Front Cam');
const SIDE = camera('side-cam-0002', 'Side Cam');

const UNBOUND: string[] = ['', '(unbound)'];
const NAMED: string[][] = [['front-cam-0001', 'Front Cam'], ['side-cam-0002', 'Side Cam']];

let bindings: Record<string, string> = {};
/** What the browser lists before it allows the camera. After that it lists FRONT and SIDE. */
let before: MediaDeviceInfo[] = [];
let allowed = false;
let refused = false;
let listReads = 0;
let binds: Array<{ agent_id: string; device_id: string }> = [];
let unexpected: string[] = [];
/** The answers to the reads of the bindings wait for this. */
let gate: Promise<void> = Promise.resolve();
let release: () => void = () => {};

const json = (body: unknown): Response => new Response(JSON.stringify(body), {
  status: 200, headers: { 'Content-Type': 'application/json' },
});

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key === 'GET /api/perception/cameras') {
    await gate;
    return json({ bindings });
  }
  if (key === 'GET /api/perception/sources') return json({ bindings: {} });
  if (key === 'GET /api/crew/roster') return json({ crew: [] });
  if (key === 'POST /api/perception/cameras/binding') {
    const body = JSON.parse(String(init?.body)) as { agent_id: string; device_id: string };
    binds.push(body);
    bindings = { ...bindings, [body.agent_id]: body.device_id };
    return json({ ok: true });
  }
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

/** Two passes: an effect that runs when the first one ends starts a read, and the second one waits for it. */
async function pass(): Promise<void> {
  for (let round = 0; round < 2; round += 1) {
    await act(async () => {
      for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
    });
  }
}

async function press(testId: string): Promise<void> {
  fireEvent.click(screen.getByTestId(testId));
  await pass();
}

async function openTable(): Promise<void> {
  render(<PerceptionLivePanel />);
  await press('perception-camera-bindings-toggle');
}

async function choose(id: string, value: string): Promise<void> {
  fireEvent.change(select(id), { target: { value } });
  await pass();
}

const select = (id: string): HTMLSelectElement => screen.getByTestId<HTMLSelectElement>(`perception-camera-binding-select-${id}`);
const options = (id: string): Array<Array<string | null>> => (
  Array.from(select(id).options).map((option) => [option.value, option.textContent])
);
const lines = (): Array<string | null> => screen.queryAllByTestId('perception-cameras-unnamed').map((line) => line.textContent);

beforeEach(() => {
  vi.useFakeTimers();
  bindings = { 'yeo-1': SIDE.deviceId, 'reed-1': '' };
  before = [BLANK];
  allowed = false;
  refused = false;
  listReads = 0;
  binds = [];
  unexpected = [];
  gate = Promise.resolve();
  release = () => {};

  const track = { label: FRONT.label, stop: () => {}, getSettings: () => ({ deviceId: FRONT.deviceId }) };
  const stream = { getTracks: () => [track], getVideoTracks: () => [track] } as unknown as MediaStream;
  Object.defineProperty(navigator, 'mediaDevices', {
    configurable: true,
    value: {
      enumerateDevices: async () => {
        listReads += 1;
        return allowed ? [FRONT, SIDE] : before;
      },
      getUserMedia: async () => {
        if (refused) throw new DOMException('refused', 'NotAllowedError');
        allowed = true;
        return stream;
      },
    },
  });
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined);
  useSettingsStore.setState({
    snapshot: {
      config: { perception: { enabled: true }, cognitive: { llm_base_url_vision: 'x', llm_model_vision: 'y' } },
    } as unknown as ConfigSnapshot,
  });
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(async () => {
  cleanup();
  release(); // also after a failed assertion: no read stays open
  await pass();
  _testReset();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
  Reflect.deleteProperty(navigator, 'mediaDevices');
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  useCameraMultiplexerStore.setState(useCameraMultiplexerStore.getInitialState(), true);
  useSourceBindingsStore.setState(useSourceBindingsStore.getInitialState(), true);
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  expect(unexpected).toEqual([]);
});

describe('BF-1162: the camera select before and after the browser allows the camera', () => {
  it.each([
    { name: 'one entry', list: [BLANK] },
    { name: 'one for each camera', list: [BLANK, BLANK] },
  ])('C-1 [$name] no blank option, and one line says why', async ({ list }) => {
    before = list;
    const errors = vi.spyOn(console, 'error');
    await openTable();

    expect(options('reed-1')).toEqual([UNBOUND]);
    expect(options('yeo-1')).toEqual([UNBOUND, ['side-cam-0002', 'camera side-cam']]);
    expect(select('yeo-1').value).toBe('side-cam-0002');
    expect(lines()).toEqual([LINE]);
    expect(screen.getByTestId('perception-cameras-unnamed').previousElementSibling)
      .toBe(screen.getByTestId('perception-camera-bindings-refresh'));
    expect(listReads, 'without a live camera the list is read once').toBe(1);
    expect(errors.mock.calls.filter(([message]) => String(message).includes('same key'))).toEqual([]);
  });

  it.each([
    { name: 'names are given', list: [FRONT, SIDE], cameras: NAMED },
    { name: 'ids without names', list: [camera('front-cam-0001', '')], cameras: [['front-cam-0001', 'front-ca']] },
    { name: 'one entry without an id', list: [BLANK, FRONT], cameras: [['front-cam-0001', 'Front Cam']] },
    { name: 'no camera', list: [], cameras: [] },
  ])('C-2 [$name] the cameras with an id are offered, and there is no line', async ({ list, cameras }) => {
    before = list;
    await openTable();
    expect(options('reed-1')).toEqual([UNBOUND, ...cameras]);
    expect(lines()).toEqual([]);
  });

  it('C-3 START names the cameras in the open table, and a choice sends its id', async () => {
    await openTable();
    gate = new Promise<void>((resolve) => { release = resolve; });
    await press('perception-camera-toggle');
    expect(useCameraStore.getState().active, 'premise: the camera is live').toBe(true);
    expect(lines(), 'the button says STOP now, so no line names START').toEqual([]);

    release();
    await pass();
    expect(options('reed-1')).toEqual([UNBOUND, ...NAMED]);
    expect(options('yeo-1')).toEqual([UNBOUND, ...NAMED]);
    expect(lines()).toEqual([]);
    expect(listReads).toBe(2);

    await choose('reed-1', FRONT.deviceId);
    await choose('yeo-1', '');
    expect(binds).toEqual([
      { agent_id: 'reed-1', device_id: 'front-cam-0001' },
      { agent_id: 'yeo-1', device_id: '' },
    ]);
  });

  it('C-4 START with the names already known reads nothing again', async () => {
    before = [FRONT, SIDE];
    await openTable();
    await press('perception-camera-toggle');
    expect(useCameraStore.getState().active, 'premise: the camera is live').toBe(true);
    expect(options('reed-1')).toEqual([UNBOUND, ...NAMED]);
    expect(listReads).toBe(1);
  });

  it('C-5 a refused camera leaves the line, and REFRESH DEVICES takes the names once they are there', async () => {
    refused = true;
    await openTable();
    await press('perception-camera-toggle');
    expect(screen.getByTestId('perception-camera-error')).toHaveTextContent('getUserMedia failed');
    expect(options('reed-1')).toEqual([UNBOUND]);
    expect(lines()).toEqual([LINE]);
    expect(listReads).toBe(1);

    allowed = true;
    await press('perception-camera-bindings-refresh');
    expect(options('reed-1')).toEqual([UNBOUND, ...NAMED]);
    expect(lines()).toEqual([]);
  });

  it('C-6 a list from before the permission that arrives after the start is read again', async () => {
    gate = new Promise<void>((resolve) => { release = resolve; });
    await openTable();
    await press('perception-camera-toggle');
    expect(useCameraStore.getState().active, 'premise: the camera is live').toBe(true);
    expect([listReads, lines()], 'premise: the first list has not arrived').toEqual([1, []]);

    release();
    await pass();
    expect(listReads).toBe(2);
    expect(options('reed-1')).toEqual([UNBOUND, ...NAMED]);
    expect(lines()).toEqual([]);
  });
});
```

| Case | Shows | On the base |
|---|---|---|
| C-1 ['one entry'], C-1 ['one for each camera'] | rules 1, 3 and 5; one read | both fail: blank options |
| C-2 ['names are given'], C-2 ['ids without names'], C-2 ['no camera'] | what stays | pass |
| C-2 ['one entry without an id'] | one entry without an id does not bring the line | fails: a blank option |
| C-3 | rules 2, 3 (no line beside STOP) and 4, and what the store sends | fails: the options stay blank after START |
| C-4 | no read without need | passes |
| C-5 | the line outlives a refusal; the manual way | fails: a blank option |
| C-6 | rule 4 when the old list arrives late | fails: there is no second read (`listReads` is 1, expected 2) |
| TB, B-5 ['a list without ids'] | the changed number | fails with TB-1 applied |

The list in TA is a double. What a real browser lists before and after a start is a fact of that browser: section 12 measures it in Chromium and in no other.

## 5. Enumeration

Searches over all of `ui/src` (614 test files) and `ui/e2e` (38 specs). CI runs no `ui/e2e` specs.

**Readers of the list of cameras** (`useCameraMultiplexerStore`: 13 files under `ui/src`, 4 of them production readers of the store):

| Reader | What it reads | Effect |
|---|---|---|
| PL:54 | `devices` | this change |
| `missingCameraOption` (BN:36) | the unfiltered list from PL:422 | none: it still sees every entry |
| `useCameraStream.ts:111, 140` | the bindings and their read | none |
| `CameraLiveIndicator.tsx:74` | the bindings | none |

**Tests that import and mount PL (8 files):**

| File | State of the list | Now |
|---|---|---|
| TB, B-5 | listed, not listed, without ids, empty | the run without ids: 2 becomes 1. The others unchanged |
| TB, the other cases | two named cameras; in B-6 and B-7 a camera is live | unchanged: the list has ids, so nothing is read again |
| `PerceptionLivePanel.cameraBindings`:105-116 | one named camera | unchanged |
| `SettingsFields.ad1312s3`:351-373 | one named camera | unchanged |
| `cameraBindings.bf1154` (L-1 to L-3) | L-1 and L-2: table closed, no list read. L-3: one named camera | unchanged |
| `PerceptionLivePanel.sourceBindings` | empty | unchanged |
| `PerceptionLivePanel.modeSection`, `PerceptionParentChild`, `CameraLiveIndicator.perAgent` | table closed | unchanged |

`useCameraMultiplexerStore.test`:39-40 reads `devices` of the store, which does not change. Other tests mount `SettingsMain` or `SettingsPanel`. No test file outside the eight names a control of the table, so the table stays closed there and no list is read.

**Readers of the source as text:** one. `ui/src/navigation/__tests__/singleEntry.guard.ad1308.test.ts:9-12` takes every production `.ts` and `.tsx` file through `import.meta.glob` with `?raw`, PL and BN included. It looks for `openAgentProfile`, `openGroupChatThread` and `openWardRoom` (:17-18). No block holds one of them, so the guard does not change. It is in Run B.

**E2e specs:** none opens SOURCE BINDINGS and none names a control of that table. `ad1312s3-settings` walks every section, Perception included, with the table closed; its output there is that of the base. Six files stub `enumerateDevices` (HP and five specs), HP with an empty list.

## 6. Mutation table

11 rows. Each `old` is a part of one line. It occurs once in its file on the final tree, also without its leading and trailing spaces. "(none)" removes it. A case named without a bracket means every run of that case. A label in brackets is as Vitest 4.1.12 prints it. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | PL | `devices.filter((d) => d.deviceId !== '').map(` | `devices.map(` | C-1, C-2 ['one entry without an id'], B-5 ['a list without ids'] |
| 2 | PL | `devices.filter((d) => d.deviceId !== '')` | `devices.filter((d) => d.label !== '')` | C-2 ['ids without names'] |
| 3 | PL | `{unnamed && !cameraActive && (` | `{devices.length > 0 && !cameraActive && (` | C-2 ['names are given'] |
| 4 | PL | `if (cameraActive && unnamed) void refreshBindings();` | (none) | C-3, C-6 |
| 5 | PL | `if (cameraActive && unnamed)` | `if (cameraActive)` | C-4 |
| 6 | PL | `if (cameraActive && unnamed)` | `if (unnamed)` | C-1, C-5 |
| 7 | PL | `[cameraActive, unnamed, refreshBindings]` | `[cameraActive, refreshBindings]` | C-6 |
| 8 | PL | `[cameraActive, unnamed, refreshBindings]` | `[unnamed, refreshBindings]` | C-3 |
| 9 | PL | `devices.length > 0 && devices.every(` | `devices.every(` | C-2 ['no camera'] |
| 10 | PL | `&& devices.every(` | `&& devices.some(` | C-2 ['one entry without an id'] |
| 11 | PL | `{unnamed && !cameraActive && (` | `{unnamed && (` | C-3 |

The campaign runs once, on the reviewed tree. Its baseline is TA and TB (10 and 12 runs), and every row runs both. Record the base tree and the sha256 of PL.

## 7. Milestones

One Builder delegation, about 10 tool calls; stop and report at 25. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free: no gate of either lane runs, and the other lane has not asked for a quiet host.

**Before M1,** the orchestrator:

1. **Re-anchors.** Run `git diff --stat 09dbb6e33 origin/main --` over PL, BN, MS, TB and HP. Empty: go on. Any hunk goes to the Architect. Repeat the searches of section 5 and of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of each file that the blocks produce.
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b` (tests included, `strict`), the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
4. **Runs the page of section 12 on the base.**
5. **Measures the base counts** and the `not wrapped in act` lines of each file of Run B, and the whole suite's base.

| Run | Files |
|---|---|
| A (2) | TA, TB |
| B (10) | `PerceptionLivePanel.cameraBindings`, `PerceptionLivePanel.modeSection`, `PerceptionLivePanel.sourceBindings`, `PerceptionParentChild`, `SettingsFields.ad1312s3`, `CameraLiveIndicator.perAgent`, `cameraBindings.bf1154`, `useCameraMultiplexerStore`, `CompactApp.camera.bf1153`, `singleEntry.guard.ad1308` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** For Run B I counted the lines that match `^\s*(it|test)(\.each)?\(`. An `.each` line counts once, so these are lower bounds, in the order of the table: 4, 3, 4, 6, 10, 3, 15, 2, 4, 4. TA is expected to read 0 act lines. A rise elsewhere goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 and TB-1 on the base; Run A | TA: 10 run, 6 fail, 4 pass (section 4). TB: 12 run, 1 fails, B-5 ['a list without ids'] |
| M2 | PL-2 to PL-5; Runs A and B | TA 10, TB 12; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the page on the candidate | exit 0; section 12's counts; 11 rows killed; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The vessel, where a binding is stored, and what `bindAgent` sends for a given value.
- The store: its list stays as the browser gave it.
- BF-1154's read of the bindings and its failure line; BF-1153's lines under a member and its option for a bound camera that is not listed.
- Which frames are sent, when, and whom they reach. The second read opens no camera.
- START, STOP, REFRESH DEVICES and the clear button.
- The files of BF-1157, BF-1160, BF-1161 and BF-1163.

## 9. Follow-ups (not here)

By reading. Search for duplicates before filing.

**Closed by this change,** after the merge: F437 on #2034.

**New row for #2034:**

- **A member whose camera is taken off leaves the table until the next successful read of the bindings** (P3, ordinary reach, pre-existing). "(unbound)" and the clear button both end in `delete next[agentId]` (MS:85), and the table shows a row only for a member in `bindings` (PL:417). A complete answer of the vessel holds such a member with an empty id (`perception.py:684`; a partial answer is F441, already filed). So he cannot be given another camera until such a read. Today it comes from REFRESH DEVICES (PL:390), from closing and opening the table (PL:69-74), or from the first tick of a camera start (`useCameraStream.ts:97, 158`); this change adds the second read after a start. If he was the only one, the table says "No crew agents configured for camera binding." Likely repair: keep the member with `''`. The three readers take it: the stream leaves an empty id out of its upload (`useCameraStream.ts:118`), the indicator leaves it out of its count (`CameraLiveIndicator.tsx:77`), and PL draws the member as unbound (PL:418-435).

**For the main lane (vessel):** none.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. No option of the select has the value `''` except "(unbound)", for every list that a browser can give, and the options made from the list have distinct keys as long as the ids are distinct.
2. A camera with an id is offered whether or not it has a name.
3. The line stands exactly while the table is open, the last list that was read has entries and none has an id, and no camera is live. The control that it names is then on the page under that name.
4. The second read happens only with a live camera and a list without ids. It cannot repeat by itself when the browser goes on giving no ids.
5. The second read does not lose a binding that is saved meanwhile (BF-1154's rule in `readBindings`).
6. `missingCameraOption` still gets the unfiltered list.
7. The enumeration names every reader of `devices`, every test that pins the options, and every test that reads the source as text.
8. Each `old` of section 6 occurs once in its file, and each `new` compiles under `strict`.
9. The line, the comments, the Limits, the pull request's text and the documents say what the code does. They describe the list and not the permission, and they claim a measurement for Chromium only.

## 11. Tracking

- **Number:** BF-1162, claimed on #2173 (`8192157250`). The Architect found no other use in the commit subjects of all refs or in this tree on 2026-12-29. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree. Give the Chromium version, its flags, and what the browser listed before and after the permission.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. BF-1157, BF-1160, BF-1161 and BF-1163 may insert at the same heading, which stays there once, so the block applies in either order:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1162 -- the camera select offers only cameras that can be bound, and says why it has none (<date>, #2034 F437)
- **The rule.** A browser can list a camera without a name and an id until the page may see them. Such an entry is no choice: it looked empty, and choosing it cleared the member's binding. The select offers only cameras with an id, so an empty value means "(unbound)" and nothing else. A bound camera keeps its option.
- **The line.** While the last list has entries and none has an id, and no camera is live, the table says that the browser has not named its cameras yet, and that START asks to use one and then sends frames. With a live camera the button says STOP, so there is no line.
- **The second read.** With a camera live on the page and a list without ids, the list is read again, so START fills the open table when the browser then gives the ids. If the camera is allowed elsewhere, REFRESH DEVICES reads the list again, but a browser can still want a capture on this page first. Only Chromium was measured.
- **Rejected.** A button that opens the camera only to read its names: it would open the camera outside the one hook that the indicator and REVOKE follow.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1162 (<date>), #2034 -- the camera select offers only cameras that can be bound, and says why it has none.**`
  - The ledger reads a status word in the first 120 characters of a heading (`scripts/gen_ad_ledger.py:137-150`). Neither heading holds one, by reading; the orchestrator runs the word search on both before the commit.
  - It keeps the qualifications of the DECISIONS entry: START also sends frames, there is no line while a camera is live, a permission given elsewhere needs REFRESH DEVICES and in some browsers START, and only Chromium was measured.
  - Remaining: the new row of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request, one gate, anchored on #2034. Title: `HXI: the camera select has no blank entries, and a line says why no camera is offered yet`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1162: the camera select offers only cameras that can be bound, and says why it has none (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1162 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In Settings, Perception, SOURCE BINDINGS: while the browser listed cameras without ids, the select had entries that looked empty, and choosing one cleared the member's camera. Now they are gone. While the last list has cameras and none has an id, and no camera is live, one line says why there is nothing to choose.
  - After START and the permission, the list is read again, and the open table shows the cameras, by label or by the first eight characters of the id, if the browser then gives their ids. START also sends frames, as before, and the line says so. If the camera is allowed in another tab or in the browser's settings, REFRESH DEVICES is needed, and some browsers still want START.
  - The change does not alter where a binding is stored, which frames are sent or whom they reach.
  - The measurement: the Chromium version, and what it listed and the select showed on the base and on the candidate. No other browser was measured. If P-2 counts as not measured, that the step from a list without ids to one with ids was not measured in a browser.
- `npx tsc -b`, and the whole UI suite on the candidate: **615** files, **7,589** passed, 1 skipped on this tree. If the measured base differs from 614 files and 7,579 passed, add 1 file and 10 passed to it.

**The page.** Lab files outside the repository, in the lab's `ui` directory. Every request is listed, and an unlisted one is denied and reported.

| File | Made from | Changes |
|---|---|---|
| `e2e/bf1162-probe.spec.ts` | `e2e/bf1153-probe.spec.ts`: its harness and the steps of its P-2 to Settings, Perception, SOURCE BINDINGS | only the rows below. The queue's answer, its count and the snapshots' times as in `e2e/bf1160-probe.spec.ts` (`answerQueue`, `onEventSocket`). The tree identity is the sha256 of PL, MS and the helper's copy. A `cand` label needs `perception-cameras-unnamed` in PL, and a `base` label needs it absent |
| `e2e/_helpers.bf1162.ts` | HP | the three camera changes below |
| `playwright.bf1162probe.config.ts` | `playwright.bf1153probe.config.ts` | its own spec, port, output folder (`chromium-bf1162`) and Vite configuration; the project `d1280` only (the full App at 1280 x 800); no `--use-fake-ui-for-media-stream`; no `permissions` entry; `channel: 'chromium'` when `PROBE_CHANNEL` is `chromium`, else no channel |
| `vite.bf1162probe.config.ts` | `vite.bf1153probe.config.ts` | its own port |

- **Port 5263,** from `PROBOS_BF1162_PORT` with that default, in both configurations. Check before every run that nothing listens on it. If something does, set the variable to a port that is free and that no lab configuration names, and note it.
- **Command,** in the lab's `ui`, through the lane's capped runner, with `PROBE_LABEL` ending in `base` or `cand`: `npx playwright test -c playwright.bf1162probe.config.ts --workers=1 --max-failures=0`. Every run has its own label.

- **Flags.** Chromium runs with `--use-fake-device-for-media-stream` and **without** `--use-fake-ui-for-media-stream`. With that flag Chromium answers its own check with "allowed" before anyone was asked (`media_devices_permission_checker.cc`), and the state of this row never exists. The context starts with no permission. With the fake device alone, the browser is expected to list the fake camera without a name and an id.
- **The isolation helper** is a new lab copy of this tree's HP with BF-1153's three camera changes and no other: the browser's own `enumerateDevices`, a `getUserMedia` without audio that hands over only the fake camera, and the browser's own `play` for a `MediaStream`. The lab's `_helpers.bf1160.ts` has these three. BF-1153's own copy does not serve, because it also holds an older lab edit of `initialStorage`. Compare the copy with HP before the first run.
- **Requests to answer:** those of BF-1153's probe, and two more: `GET /api/build/queue`, which BF-1155 added after each state snapshot, with `{ status: 'ok', items: [], active_count: 0 }`, and `POST /api/perception/cameras/binding` with `{"ok": true}`, its body recorded. `GET /api/perception/cameras`, already in that list, always answers the bindings `{"yeo": "cam-not-listed", "ezri": ""}`, and `GET /api/crew/roster` answers `{ crew: [] }`. Every answer is registered before the page loads.
- **Counted and recorded in every row:** the reads of the queue with their time after the newest snapshot, the reads of the bindings, and the binding posts.
- **Premises of every row, asserted before its verdict:** at least one `GET /api/build/queue` was answered after the state snapshot was sent; at least one `GET /api/perception/cameras` was answered after the table was opened; Yeo's and Ezri's rows are drawn, and that probe's settle time (1 s) has passed.
- **Every row starts on a fresh page,** in a new browser context. "The browser's list" is what `enumerateDevices()` gives in the page, cameras only.
- **In view** means that the box lies inside the window after scrolling to it, and that `document.elementFromPoint` at its centre gives the element or a child of it.

| Row | Do | Expected on the base | Expected on the candidate |
|---|---|---|---|
| P-1 | open the table without any permission. Record the browser's list. On the base only, choose Yeo's second option (`selectOption({ index: 1 })`) | the browser's list has at least one entry, and none has a name or an id. Ezri's select has "(unbound)" and one option without text for each entry. The choice sends `device_id: ""`, and Yeo's row goes | the same list. Ezri's select has "(unbound)" only, Yeo's has his bound camera too and shows it. The line is in view, with no part cut |
| P-2 | open the table without any permission, then `grantPermissions(['camera'])` for the page's origin, then press START and wait until the camera store is active. On the candidate, choose the fake camera for Ezri | the browser's list now has the camera's name and id. Ezri's select still has the option without text | within 5 s Ezri's select has the camera by its name, and the line is gone. The choice sends the id that the browser lists |

**The result table.** The first line that fits a run decides it. The base rows run before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a page error, an unlisted request, or the fake-UI flag or a permission was set at the start | the page is wrong. Repair it and run the row again |
| 2 | P-1, either side: the browser's list is empty, or an entry has a name or an id | stop. The premise goes back to the Architect |
| 3 | P-2 on the **base** only: no camera becomes live, or one is live and the browser's own list still has no id | this Chromium does not show the step. Run the base's P-2 once more with `PROBE_CHANNEL=chromium`, if the full Chromium is installed, and judge that run against the whole base column. If it reads as its column says, the candidate's P-2 runs in the full Chromium too, and lines 5 and 6 judge it. If it shows the same limitation, or the full Chromium is not installed, P-2 counts as not measured: the candidate's P-2 is not run, note it, go on, and C-3 is the evidence. Anything else is line 4 |
| 4 | another difference on the base | stop. The premise goes back to the Architect |
| 5 | any other difference on the candidate, also a camera that does not become live or a list without an id in P-2, because the base has shown the step in the same Chromium | stop. The finding goes to the Architect. A second run does not replace it |
| 6 | the row reads as its column says | go on |

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel. Open a private window of a Chromium browser, where this page has not used the camera, and go to Settings, Perception, SOURCE BINDINGS: no select has an empty entry, and the line is expected there. Press START and allow the camera: the line goes, and the names are expected. Press STOP to end the frames. Another browser may give the names at another moment.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 11 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. The page's rows end on line 6 of section 12's result table, or line 3 has found on the base that P-2 counts as not measured.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** BF-1022 solved the same for the microphone: `listSpeechMics` drops entries without an id and reports whether names are given (`ui/src/audio/speechMicDevice.ts:113-129`), and the Bridge's picker lists again when the microphone's state changes (`BridgeEnvironment.tsx:66-78`). This change follows it. One difference is on purpose: a camera with an id and no name stays, because the select already showed it by its id.

**External.**
- [Media Capture and Streams](https://www.w3.org/TR/mediacapture-streams/) (excerpts of the editors' source): a page that may not see the camera information gets at most one camera, with an empty `deviceId`, `label` and `groupId`. A page with a live camera track may see it, so a live camera with a list without ids is expected only until the second read ends. The code holds for one blank entry and for several.
- Chromium's own test expects empty names and ids without access, and both after an accepted `getUserMedia` ([source](https://chromium.googlesource.com/chromium/src/+/cff8ad5/chrome/browser/media/webrtc/webrtc_mediadevices_interactive_uitest.cc)).
- Firefox ([`MediaDevices.cpp`](https://raw.githubusercontent.com/mozilla-firefox/firefox/main/dom/media/MediaDevices.cpp)): outside its legacy mode the ids come after a successful camera capture on this page, and a permission given elsewhere is not looked at. WebKit ([`MediaDevices.cpp`](https://raw.githubusercontent.com/WebKit/WebKit/main/Source/WebCore/Modules/mediastream/MediaDevices.cpp)) keeps a flag for a restricted camera list, which a camera capture clears; its filter was not read. Neither browser is measured here. Taken into the Limits.
- [`media_devices_permission_checker.cc`](https://raw.githubusercontent.com/chromium/chromium/main/content/browser/media/media_devices_permission_checker.cc): the fake-UI flag replaces the check's answer. Taken into section 12.

**Blind spots that the row does not name**

- The blank entry also harms an unbound member: his row leaves the table.
- After the permission nothing read the list again, so the blank entries stayed beside a live camera.
- A list that was read before the permission can arrive after the start (C-6).
- Considered, deferred: a line for an empty list, which needs the store to say whether the list was read.

## 15. Verified Against Codebase (2026-12-29, tree `09dbb6e33`)

| Claim | Line |
|---|---|
| the select, its value, its change handler and its options | PL:447-470 |
| the two reads of the list: the table's opening, REFRESH DEVICES | PL:69-74, 390 |
| `cameraActive` is the store's `active` | PL:42 |
| the hooks stand before the early return | PL:69-87 |
| the list, its filter, and what an unreadable one gives | MS:58-70 |
| a saved binding; `''` deletes the member | MS:71-93 |
| a read that a saved binding overtook asks again | MS:40, 53 |
| the option for a bound camera that is not listed | BN:34-40; PL:422, 469 |
| a complete answer of the vessel holds every crew member who has a perception profile, unbound as `''`. If the enumeration raises, the answer is partial (F441, already filed) | `src/probos/routers/perception.py:678-689` |
| `''` clears | `perception.py:699, 713` |
| a refused camera sets the error and not `active` | `ui/src/hooks/useCameraStream.ts:281-288` |
| `active` comes after the stream and `play` | `useCameraStream.ts:277-315` |
| the first read of the bindings by a stream begins when its first tick runs. The ticks are scheduled at an interval of one second (every caller starts at 1 frame per second) | `useCameraStream.ts:153-158, 261, 317-320` |
| HP stubs the list and refuses the camera and `play` | HP:185-190, 216-218 |
| PL is mounted once | `ui/src/components/settings/SettingsMain.tsx:305` |

**The row's premises.** F437 holds. Its lines moved: the options are PL:463-467, the handler PL:451, the filter MS:65, `bindAgent` MS:71-93, the comment BN:34-35.

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no other reader of the camera list | `enumerateDevices` over `ui/src` | 16 files, 3 of them production: MS:64, `speechMicDevice.ts:119, 136` (microphones), `wakeWord.ts:251` (a probe) |
| the panel is the one reader of `devices` in production | `useCameraMultiplexerStore` over `ui/src` | 13 files; production: MS, PL, `useCameraStream.ts`, `CameraLiveIndicator.tsx`, and a comment in `useSourceBindingsStore.ts` |
| the page keeps no state of the permission | `navigator.permissions`, `permissions.query` over `ui/src` without tests | 0 |
| nothing lists cameras again when devices change | `devicechange` over the same | listeners in `voiceActivity.ts:420` and `BridgeEnvironment.tsx:73`, both for microphones |
| no other opening of a camera | `getUserMedia` calls over the same | `useCameraStream.ts:277`; `voiceActivity.ts:684, 688` ask for audio only |
| three controls start it, and all set the same `active` | `startCameraStream(` over the same | PL:167, `MeetingView.tsx:318`, `ProfileChatTab.tsx:1566` |
| no e2e spec reads the table | `SOURCE BINDINGS`, `REFRESH DEVICES`, `camera-binding`, `(unbound)` over `ui/e2e` | 0 |
| e2e files that stub the list | `enumerateDevices` over `ui/e2e` | 6 files: HP and five specs |
| one test reads PL and BN as text, and no other | `import.meta.glob`, `?raw`, `readFileSync(`, `readdirSync(` over `ui/src` | one glob, `singleEntry.guard.ad1308.test.ts:9-12`, over all production sources; the single `?raw` imports and the three `readFileSync` calls name other files |
| the guard's names are not in the blocks | `openAgentProfile`, `openGroupChatThread`, `openWardRoom` over the files that the blocks produce in `ui/src` | 0 |
| the new names are free | `perception-cameras-unnamed` over `ui/src`; `BF-1162`, `bf1162` over the repository | 0; one digest in `uv.lock` |
| the anchor of the DECISIONS block occurs once | `^## Era V` in `DECISIONS.md` | line 11 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines, the mutation killers and every browser column are by reading. The W3C, Chromium, Firefox and WebKit sources were read as excerpts through a fetch tool, not whole.

## Build notes

Built on 2026-12-30 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f183` on the branch `fix/bf-1162-the-camera-select-offers-only-cameras-that-can-be-bound-and-says-why-it-has-none-20261230`, cut from `09dbb6e33` (an older `origin/main`; its `ui` tree is `752656cc3526e19e2a997d749846a3fd0e60062a`), and merged, with the other items of batch 4 (BF-1160, BF-1161 and BF-1162), into the batch branch `fix/bf-1160-bf-1161-bf-1162-the-hxi-batch-4-20261230`, cut from `origin/main` `0b51c7e0a80dd0193ef31045835723c0bdd71800` (the merge of the HXI batch of BF-1157 and BF-1163 as #2331, merged 2026-12-30 07:43:16Z; its `ui` tree is `1ba740c2ceb8b174fe985cf40bd082e1acfab892`) and merged with `origin/main` `0114847cc1c1752390435c602157f176a5025612` (the main lane's pull request #2332, 20 paths and none under `ui/`: the batch's `ui` tree differs from `1ba740c2ceb8` only by the nine `ui/` paths of BF-1160, BF-1161 and BF-1162). One change for #2034 (F437): **BF-1162**: the camera select offers only cameras that can be bound, and says why it has none. UI and documents only; no new AD number. The number BF-1162 was claimed on #2173 (`8192157250`, with BF-1160 and BF-1161). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1162-the-camera-select-offers-only-cameras-that-can-be-bound-and-says-why-it-has-none.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-29 (the drafting consult ran 2026-12-30 00:22Z to 00:29Z) and revised twice: revision 1 (the Architect; consult 05:34Z to 05:39Z, 64 patches) after contract review round 1 (12 findings: 2 P3 and 10 P4, one of them a size finding, repaired in the revision; `Size findings` 1) and revision 1b (the orchestrator) after round 2, a delta review (one P4 text finding: the condition of the line was restated wrongly in four places; `Size findings` 0). It was committed before the code, as `0fab2ceae`. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1162: the camera select offers only cameras that can be bound, and says why it has none.** A browser can hold back what it knows of its cameras until the page may see it: it then lists an entry without a name and without an id. In Settings, Perception, SOURCE BINDINGS, such an entry read as nothing in the select of each member, had the value `''` (which the vessel takes as "clear") and shared its key with the others, so choosing one sent `device_id: ''` and took a bound member's camera away, and the member's row then left the table until the next successful read of the bindings. Now the select offers only cameras that have an id (an entry with an id and no name stays, shown by the first eight characters of its id, as before), and `''` means "(unbound)" and nothing else; a bound camera keeps its option also while the list has no ids. While the last list has cameras and none has an id, and no camera is live, one line under REFRESH DEVICES says: "This browser has not named its cameras yet. START above asks to use one and then sends frames." While a camera is live on this page and the list has no ids, the list is read again, once for each time that both become true together, so the select has the cameras without another press when the browser now gives the ids. The read opens no camera. Limits, as the contract states them: the page of its section 12 measures only Chromium; a browser can still give no ids until this page itself has opened a camera (START does that, and sends frames, which the line says), and a permission given in another tab or in the browser's settings is read by REFRESH DEVICES, though some browsers still want a capture on this page first; with an empty list there is no line, as before (the page cannot tell "no camera" from "the list could not be read"); the line does not depend on the members; STOP does not read the list again; and while a camera is live and the list has no ids there is no line, which is expected only until the second read ends.
- **The files.** Production (1): `ui/src/components/settings/sections/PerceptionLivePanel.tsx` (15 changed lines). Tests: 1 new file, `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.unnamedCameras.bf1162.test.tsx` (TA, 233 lines, 10 runs), and one number in one existing case of `PerceptionLivePanel.bindingNotes.bf1153.test.tsx` (TB, 3 changed lines). None is retired. Three paths in all, 249 insertions and 2 deletions (the commit `17865b254`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **Commits.** The contract `0fab2ceae`; commit 1, the code, `17865b254fdb9593dcf0fccfcf07dd0e2b95ab2c` (tree `3ab50636a743be0a58d7d5e92926be03bc768ebe`; its `ui` subtree `ef6af5d5c16ed0da2e29c690970d65d9ae34f7b8`; the three `ui/` paths). The documents are committed later, on the batch branch.
- **The files equal the Architect's emitted files by sha256.** The Builder was a fresh `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly (207 s, 24 tool calls, no test run in its brief). The orchestrator checked the three files against the block checker's `oracle-r1b` by SHA-256 (3 of 3 equal: `PerceptionLivePanel.tsx` `7D701B90...`, TB `16944E0B...`, TA `6CA19F7C...`), and the commit is that tree.
- **Not changed,** as the contract's section 8 lists: the vessel, where a binding is stored, and what `bindAgent` sends for a given value; the camera store (its list stays as the browser gave it); BF-1154's read of the bindings and its failure line, and BF-1153's lines under a member and its option for a bound camera that is not listed; which frames are sent, when, and whom they reach (the second read opens no camera); START, STOP, REFRESH DEVICES and the clear button; and the files of the other items of the batch.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, beside the main lane's single-process pytest chain, the coordination issue read before each step; the commit charge read 68.0% before the type check and 71.1% before the red table). Run definitions: **A** = TA and TB; **B** = ten neighbouring files (`PerceptionLivePanel.cameraBindings`, `PerceptionLivePanel.modeSection`, `PerceptionLivePanel.sourceBindings`, `PerceptionParentChild`, `SettingsFields.ad1312s3`, `CameraLiveIndicator.perAgent`, `cameraBindings.bf1154`, `useCameraMultiplexerStore`, `CompactApp.camera.bf1153` and `singleEntry.guard.ad1308`). **The base** is the tree of `09dbb6e33` (the detached work tree `speech-hxi-f170`; the same `ui` tree as `c517d984d`): B 62 passed (10 files; 25.7 s, peak 503 MB, 12 act lines: `PerceptionLivePanel.sourceBindings` 7, `cameraBindings` 4 and `modeSection` 1; corrected on 2026-12-30: the first count read only the stdout log and said 0).

| Step | Result |
|---|---|
| The red table (the candidate's TA and TB over the base's code in a scratch tree at `c517d984d`, removed afterwards; the guarded run at 2026-12-30 08:36:28Z) | **A: 22 run, 7 failed and 15 passed**: six of TA's ten runs (C-1 twice, C-2, C-3, C-5 and C-6) and the one run of TB that the contract names (B-5 `a list without ids`), exit 1 (5.1 s, peak 400 MB), as the contract says |
| `npx tsc -b` in the work tree (2026-12-30 08:34:00Z) | exit 0 (25.3 s, peak 1,420 MB) |
| Green on the candidate (08:34:38Z to about 08:35:20Z) | **A 22 passed** (TB 12, TA 10; 6.2 s, peak 370 MB, 0 `stderr` headers); **B 62 passed** (24.5 s, peak 466 MB), each file's passed, failed and skipped counts equal the base's, with the same 12 `not wrapped in act` lines as on the base (corrected on 2026-12-30: the first count read only the stdout log and said 0) |

### Campaign of record

The mutation campaign is the 11 rows of the contract's section 6 over a baseline of 22 runs (TA 10 and TB 12; every row runs both files). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the work tree whose three files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change that the cases its cell names are to kill. **2026-12-30, 09:12:05Z to 09:14:42Z (12 runs): the baseline passed 22 of 22; every one of the 11 rows failed the cases its cell names and no named case passed; there were 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 360 to 400 MB).** The record is `campaign-bf1162.json` in the lane's files; the base tree is `09dbb6e33` and the sha256 of `PerceptionLivePanel.tsx` is `7D701B90FFE7AFF9F031045F52BED1052D4457A002FAB533DF49BDE41DAD1F6A`.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE (baseline) | none (baseline) | none | 22 passed (22) | none |
| 1 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | C-1, C-2 ['one entry without an id'], B-5 ['a list without ids'] | 5 failed, 17 passed (22) | **B-5**, **C-1**, **C-2**, C-5 |
| 2 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | C-2 ['ids without names'] | 1 failed, 21 passed (22) | **C-2** |
| 3 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | C-2 ['names are given'] | 4 failed, 18 passed (22) | **C-2**, C-5 |
| 4 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | C-3, C-6 | 2 failed, 20 passed (22) | **C-3**, **C-6** |
| 5 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | C-4 | 3 failed, 19 passed (22) | C-3, **C-4**, C-6 |
| 6 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | C-1, C-5 | 4 failed, 18 passed (22) | **C-1**, C-3, **C-5** |
| 7 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | C-6 | 1 failed, 21 passed (22) | **C-6** |
| 8 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | C-3 | 1 failed, 21 passed (22) | **C-3** |
| 9 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | C-2 ['no camera'] | 2 failed, 20 passed (22) | **C-2**, C-6 |
| 10 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | C-2 ['one entry without an id'] | 1 failed, 21 passed (22) | **C-2** |
| 11 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | C-3 | 1 failed, 21 passed (22) | **C-3** |

### Type check, the whole UI suite and the page

**The whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1160-bf-1161-bf-1162-the-hxi-batch-4-20261230` at `552619125` (its `ui` subtree `29f217f4bc80997c77468ac7a3a8cb166fc94bae`; against `origin/main` `0b51c7e0a`, whose `ui` subtree is `1ba740c2ceb8b174fe985cf40bd082e1acfab892`, nine `ui/` paths differ). Three shards of one worker each through the orchestrator's runner, 2026-12-30 09:38:08Z to about 10:15:36Z (each shard started after a read of the main lane's coordination issue, at the commit charge that the runner read at its start: 75%, 81.8%, 59.2%; the nightly gate's test-map capture ran beside the first two shards and until 10:15:13Z beside the third, as the record `suite-b4-nightly-end.txt` reads): **618 files, 7,615 passed and 1 skipped** (shard 1: 206 files and 2,363 passed, 539 s, peak 1,375 MB; shard 2: 206 files and 2,785 passed, 527 s, peak 1,244 MB; shard 3: 206 files and 2,467 passed and 1 skipped, 414 s, peak 1,428 MB). The base is that `ui` subtree `1ba740c2ceb8`, on which the whole-suite run of the previous batch measured **615 files, 7,591 passed and 1 skipped**; this batch adds 3 files and 24 runs (BF-1160 7 runs in its new file, BF-1161 7 runs in its new file, BF-1162 10 runs in its new file; one number in an existing case of BF-1162 changes and adds no run), and 615 + 3 and 7,591 + 24 are the measured 618 and 7,615. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page (the probe in Chromium 148.0.7778.96, 2026-12-30; port 5263; the project `d1280`, the full App at 1280 x 800; a fake video device, without `--use-fake-ui-for-media-stream` and with no permission at the start, as the contract requires; the lab's source made equal to each tree's by file count and SHA-1).** Run 1 went through the orchestrator's runner in Playwright's default headless Chromium, first on the base (08:40:41Z to 08:41:01Z, a tree peak of 2,407 MB) and then on the candidate (08:41:12Z to 08:41:29Z, a peak of 2,304 MB): **P-1 passed on both sides** (on the base the browser's list has an entry without a name or an id, Ezri's select has "(unbound)" and an option without text, and the choice on Yeo's second option sends `device_id: ""` and takes Yeo's row away; on the candidate the same list, Ezri's select has "(unbound)" only, Yeo's has his bound camera too, and the line is in view with no part cut). **P-2 failed on both sides at a premise** that is the same on both: after the press on START the camera store was not active (`getUserMedia failed: NotSupportedError: Not supported`): this headless build does not open the fake camera without the fake-UI flag. That is line 3 of the contract's result table. Run 2 ran P-2 alone with `PROBE_CHANNEL=chromium` (Playwright's full Chromium build, the same version): the base (08:43:07Z to 08:43:30Z, a peak of 2,148 MB) **passed** (after the grant and START the browser's list has the camera's name and id, the page took a new list once after the camera went live, Ezri's select still has the option without text, and the choice sends the id that the browser lists), and the candidate (08:43:46Z to 08:44:01Z, a peak of 2,080 MB) **passed** (within 5 s Ezri's select has the camera by its name, the line is gone, the page took a new list once after the camera went live, the choice sends the id that the browser lists, and the page raised no duplicate-key warning for the empty key). In no row was a request denied or escaped, and no page error was raised. **The contract's result table: line 3 for the base's P-2 in the default build, then line 6 on every row that ran in the full Chromium: go on.** Only Chromium was measured. The evidence is in the lane's files (`chromium-bf1162`, the labels `bf1162-run1-base`, `bf1162-run1-cand`, `bf1162-run2-base` and `bf1162-run2-cand`).

### Review

- **Contract:** round 1 NOT READY (12 findings; `Size findings` 1, repaired), round 2 (a delta) NOT READY (one P4 text finding; `Size findings` 0); each round a fresh read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run.
- **Code, round 1** (a read-only `Diff Reviewer` on `gpt-6.1-sol`, 573 s; nothing was run): **READY, no finding, `Size findings` 0**.
- **The page probe** (lab files outside the repository, not committed; the page runs without `--use-fake-ui-for-media-stream`): three review rounds by a read-only `Diff Reviewer` on `gpt-6.1-sol`. Round 1 NOT READY (6 findings: 3 P2, 2 P3 of which one was a size finding, and 1 P4 injected-only; `Size findings` 1; all six repaired: stopped rows had lost their table and choice evidence, an expired wait could still produce a passing row, the page imports were not resolvable by TypeScript, the duplicate-key console error was exempted on the base without its conditions, "under REFRESH DEVICES" had been strengthened into DOM adjacency, and START's record claimed a press before one occurred); round 2 (a delta) NOT READY (3 findings, `Size findings` 0, repaired: the product waits of the choices had been made hard premises and are soft verdicts now, while START's activation wait stays hard; the failure snapshot missed a failure inside the opening of the table; and the exemption of the empty-key warning, a pattern that also matched a whitespace-only key, is now exact equality with the complete native message); round 3 (a delta) READY with no finding and `Size findings` 0.
- **Follow-ups** (recorded, to be filed on #2034 after the merge): the one row of the contract's section 9: a member whose camera is taken off leaves the table until the next successful read of the bindings (P3, ordinary reach, pre-existing; the repair would keep the member with `''`, which the stream, the indicator and the panel already take).
