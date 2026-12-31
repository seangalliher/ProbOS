# BF-1183 -- a crew member whose camera is taken off stays in the bindings table and can be given another

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Revised by:** the HXI orchestrator, 2026-12-31, after round 1 of the contract review (five P4 wording findings, `Size findings` 0) and round 2, the review of the delta (one P4 wording finding, and one size finding: a clause of the repair's own that was not needed and was false).

**Status:** revision 1b, after round 2 of the contract review
**Issue:** #2034 (F458). It stays open.
**Depends on:** nothing. BF-1181 and BF-1182 may merge before or after it. It shares no production or test file with them.
**Tests:** 6 new runs in 1 new file. No existing test changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `0b45f77209c796feab644a191742c146a2b0678a` (read at `448ae93391e61357b2042bf9ad16958c1d56ae6e`; the merge of batch 6, `8f7ffc922`, has the same `ui` tree). The orchestrator re-anchors on the merged tree.

## 0. Scope

Settings, Perception, SOURCE BINDINGS: taking a member's camera off no longer takes his row away. UI only.

**Short names:** **MS** `ui/src/store/useCameraMultiplexerStore.ts`; **PL** `ui/src/components/settings/sections/PerceptionLivePanel.tsx`; **US** `ui/src/hooks/useCameraStream.ts`; **CI** `ui/src/components/perception/CameraLiveIndicator.tsx`; **RP** `src/probos/routers/perception.py`; **TA** `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.unbind.bf1183.test.tsx` (new). Only MS and TA change under `ui/`.

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| MS-1, MS-2, MS-3, TA-1 | 6 | 4 fail, 2 pass | 1 to 9 | 625 files, 7,685 passed |

## 1. Problem

| Premise | Evidence |
|---|---|
| "(unbound)" in the select calls `bindAgent(agentId, '')`; the clear button calls `clearAgent`, which does the same | PL:463, 474, 487; MS:94-96 |
| A confirmed empty id deletes the member from `bindings` | MS:80-87 |
| The table has a row only for a member in `bindings`, and with none it says "No crew agents configured for camera binding." | PL:419-429 |
| The vessel's complete answer holds an unbound member with an empty id, and the page keeps that entry when it reads | RP:678-684; MS:47-49 |

So the member cannot be given another camera until the bindings are read again. His SOURCES buttons go with the row (PL:526-568).

**Reach.** Ordinary: taking a camera off, then wanting to give another. BF-1162's probe measured the leaving row on its base in Chromium 148.0.7778.96 (its section 12, row P-1: a blank option, which sends the same `device_id: ""`).

## 2. Solution

**Rule.** Every confirmed binding is stored as it was sent. An empty id is stored too, so the page holds an unbound member as the vessel's own answer does.

**What the Captain sees**

| He does | Today | Now |
|---|---|---|
| takes X's camera off, in the select or with the clear button | X's row goes | X's row stays in its place with "(unbound)". The clear button goes, because it shows only while a camera is bound |
| then chooses another camera for X | not possible before the next read | it is sent and shown |
| takes the camera off the only member | "No crew agents configured for camera binding." | the row with "(unbound)" |
| takes it off, and the vessel refuses or does not answer | the row stays with the camera | the same |

**Reads.** A confirmed unbind still raises the change counter, so a successful, well-formed read that was on its way asks again instead of bringing the old camera back (BF-1154's rule); a failed read leaves the known bindings as they are. The next read replaces the bindings as a whole, as today. If the vessel no longer lists X, his row goes then.

**A member who is not in `bindings`.** The two production entry points are in the member's own row (PL:463, 487), and `clearAgent` delegates to `bindAgent` (MS:95). So this needs a read that drops X while his POST is under way. The confirmed answer then puts X back as "(unbound)" until the next read. A confirmed bind does the same today. The vessel confirms only a member who has a profile (RP:707-712).

### Limits

- A camera that this browser does not list has an option only while it is bound (PL:434, 482). Once taken off, it cannot be chosen again here. After a read that is so today.
- When the last camera is taken off, a live camera's frames carry no ids, and the vessel then takes its path for a frame that names no member: every registered observer is a candidate, subject to its own source binding (US:108-122, 200-203; RP:216-219, 237-238; `src/probos/perception/consumer.py:58-66, 845-889`, where an absent or empty list is no restriction). The change does not alter that.

### Rejected

- **Reading the bindings again after an unbind.** One more request, and a failed or partial read (F441) would still lose the row.
- **A list of members in the panel, apart from `bindings`.** The vessel's answer already holds the unbound members with an empty id.

## 3. The change

All three blocks are in `ui/src/store/useCameraMultiplexerStore.ts`. Each SEARCH occurs once.

**MS-1.**

```
<<<<<<< SEARCH
interface CameraMultiplexerState {
  /** Persisted per-agent → device_id bindings, mirrored from backend. */
  bindings: Record<string, string>;
=======
interface CameraMultiplexerState {
  /** Persisted per-agent → device_id bindings, mirrored from backend. A member without a camera has an empty id. */
  bindings: Record<string, string>;
>>>>>>> REPLACE
```

**MS-2.**

```
<<<<<<< SEARCH
  refresh: () => Promise<void>;
  /** Persist a binding; on 200 mirror into local state. */
  bindAgent: (agentId: string, deviceId: string) => Promise<void>;
=======
  refresh: () => Promise<void>;
  /** Persist a binding; once the vessel confirms it, mirror it into local state. An empty id takes the camera off (BF-1183: the member stays). */
  bindAgent: (agentId: string, deviceId: string) => Promise<void>;
>>>>>>> REPLACE
```

**MS-3.**

```
<<<<<<< SEARCH
        _changes += 1; // a read that is on its way may hold the binding from before
        set((state) => {
          const next = { ...state.bindings };
          if (deviceId) next[agentId] = deviceId;
          else delete next[agentId];
          return { bindings: next };
        });
      }
=======
        _changes += 1; // a read that is on its way may hold the binding from before
        set((state) => ({ bindings: { ...state.bindings, [agentId]: deviceId } }));
      }
>>>>>>> REPLACE
```

The file header (MS:1-12) and the comment on `clearAgent` ("clear a binding (POST empty device_id)", MS:28) stay true and do not change.

## 4. Tests

**TA-1.** New file `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.unbind.bf1183.test.tsx`:

```tsx
/** BF-1183 (#2034 F458): a member whose camera is taken off keeps his row in SOURCE BINDINGS and can be given another camera. The
 * panel, the indicator, the stores and the camera hook are real. `fetch` answers the routes below, and a request for anything else
 * fails the case. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import CameraLiveIndicator from '../../../perception/CameraLiveIndicator';
import PerceptionLivePanel from '../PerceptionLivePanel';
import { _testReset, startCameraStream } from '../../../../hooks/useCameraStream';
import { useCameraMultiplexerStore } from '../../../../store/useCameraMultiplexerStore';
import { useCameraStore } from '../../../../store/useCameraStore';
import { useSettingsStore, type ConfigSnapshot } from '../../../../store/useSettingsStore';
import { useSourceBindingsStore } from '../../../../store/useSourceBindingsStore';

const CLEAR = 'perception-camera-binding-clear-yeo-1';

const camera = (deviceId: string, label: string): MediaDeviceInfo => (
  { kind: 'videoinput', deviceId, groupId: 'g', label, toJSON: () => ({}) }
);
const FRONT = camera('front-cam-0001', 'Front Cam');
const SIDE = camera('side-cam-0002', 'Side Cam');

/** What the vessel has stored. A confirmed POST changes it. */
let bindings: Record<string, string> = {};
/** When set, it answers the binding POST in the place of the vessel's confirmation. */
let refusal: (() => Promise<Response>) | null = null;
let reads = 0;
let binds: Array<{ agent_id: string; device_id: string }> = [];
let frames: FormData[] = [];
let unexpected: string[] = [];
/** The answers to the reads of the bindings wait for this. */
let gate: Promise<void> = Promise.resolve();
let release: () => void = () => {};

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), {
  status, headers: { 'Content-Type': 'application/json' },
});

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (key === 'GET /api/perception/cameras') {
    reads += 1;
    const answer = json({ bindings }); // what was stored when the request came
    await gate;
    return answer;
  }
  if (key === 'GET /api/perception/sources') return json({ bindings: {} });
  if (key === 'GET /api/crew/roster') return json({ crew: [] });
  if (key === 'POST /api/perception/cameras/binding') {
    const body = JSON.parse(String(init?.body)) as { agent_id: string; device_id: string };
    binds.push(body);
    if (refusal !== null) return refusal();
    bindings = { ...bindings, [body.agent_id]: body.device_id };
    return json({ ok: true });
  }
  if (key === 'POST /api/perception/camera/frame') {
    frames.push(init?.body as FormData);
    return json({ ok: true });
  }
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

async function pass(ms = 0): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

async function press(testId: string): Promise<void> {
  fireEvent.click(screen.getByTestId(testId));
  await pass();
}

async function openTable(): Promise<void> {
  render(<PerceptionLivePanel />);
  await press('perception-camera-bindings-toggle');
}

const select = (): HTMLSelectElement => screen.getByTestId<HTMLSelectElement>('perception-camera-binding-select-yeo-1');
const chosen = (): string | null | undefined => select().selectedOptions[0]?.textContent;

async function choose(deviceId: string): Promise<void> {
  fireEvent.change(select(), { target: { value: deviceId } });
  await pass();
}

const sent = (): Array<FormDataEntryValue | null> => frames.map((form) => form.get('agent_ids'));
const cams = (): string | null => screen.queryByTestId('perception-cams-label')?.textContent ?? null;

/** A camera that the browser opens at once, with a video and a canvas that deliver a frame. */
function installCamera(): void {
  const track = { label: FRONT.label, stop: () => {}, getSettings: () => ({ deviceId: FRONT.deviceId }) };
  const stream = { getTracks: () => [track], getVideoTracks: () => [track] } as unknown as MediaStream;
  Object.assign(navigator.mediaDevices, { getUserMedia: async () => stream });
  const real = document.createElement.bind(document);
  vi.spyOn(document, 'createElement').mockImplementation(((tag: string, options?: ElementCreationOptions) => {
    if (tag === 'video') return { videoWidth: 640, videoHeight: 480, play: async () => undefined } as unknown as HTMLVideoElement;
    if (tag === 'canvas') {
      return {
        getContext: () => ({ drawImage: () => undefined }),
        toBlob: (done: BlobCallback) => done(new Blob(['frame'], { type: 'image/jpeg' })),
      } as unknown as HTMLCanvasElement;
    }
    return real(tag, options);
  }) as typeof document.createElement);
}

beforeEach(() => {
  bindings = { 'yeo-1': SIDE.deviceId };
  refusal = null;
  reads = 0;
  binds = [];
  frames = [];
  unexpected = [];
  gate = Promise.resolve();
  release = () => {};
  vi.useFakeTimers();
  Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { enumerateDevices: async () => [FRONT, SIDE] } });
  useSettingsStore.setState({
    snapshot: {
      config: { perception: { enabled: true }, cognitive: { llm_base_url_vision: 'x', llm_model_vision: 'y' } },
    } as unknown as ConfigSnapshot,
  });
  vi.stubGlobal('fetch', network);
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

describe('BF-1183: a member whose camera is taken off', () => {
  it.each([
    { by: 'the select', takeOff: () => choose('') },
    { by: 'the clear button', takeOff: () => press(CLEAR) },
  ])('U-1 [$by] the only member keeps his row, and can be given another camera without a read', async ({ takeOff }) => {
    await openTable();
    expect(chosen(), 'premise: a camera is bound').toBe('Side Cam');
    const before = select();

    await takeOff();
    expect(binds).toEqual([{ agent_id: 'yeo-1', device_id: '' }]);
    expect(screen.queryByTestId('perception-camera-bindings-empty')).toBeNull();
    expect(chosen()).toBe('(unbound)');
    expect(screen.queryByTestId(CLEAR)).toBeNull();

    await choose(FRONT.deviceId);
    expect(binds.slice(1)).toEqual([{ agent_id: 'yeo-1', device_id: 'front-cam-0001' }]);
    expect(chosen()).toBe('Front Cam');
    expect(screen.queryByTestId(CLEAR)).not.toBeNull();
    expect(select() === before, 'it is the same element').toBe(true);
    expect(reads).toBe(1);
  });

  it.each<{ name: string; reply: () => Promise<Response> }>([
    { name: 'refused', reply: async () => json({ error: 'persist_failed' }, 500) },
    { name: 'no answer', reply: () => Promise.reject(new TypeError('network')) },
  ])('U-2 [$name] a camera that was not taken off stays', async ({ reply }) => {
    refusal = reply;
    await openTable();
    await choose('');
    expect(binds, 'premise: it was asked').toEqual([{ agent_id: 'yeo-1', device_id: '' }]);
    expect(chosen()).toBe('Side Cam');
    expect(screen.queryByTestId(CLEAR)).not.toBeNull();
  });

  it('U-3 a read from before does not bring the camera back', async () => {
    await openTable();
    gate = new Promise<void>((resolve) => { release = resolve; });
    await press('perception-camera-bindings-refresh');
    expect([reads, chosen()], 'premise: the second read is on its way').toEqual([2, 'Side Cam']);

    await choose('');
    expect(chosen()).toBe('(unbound)');

    release();
    await pass();
    expect(chosen()).toBe('(unbound)');
    expect(reads, 'the overtaken read asks again').toBe(3);
  });

  it('U-4 the frames and the indicator leave him out', async () => {
    bindings = { 'yeo-1': SIDE.deviceId, 'ezri-1': FRONT.deviceId };
    installCamera();
    render(<CameraLiveIndicator />);
    await openTable();
    await act(async () => { await startCameraStream(); });
    await pass(1000);
    expect([sent(), cams()], 'premise: both are bound').toEqual([['yeo-1,ezri-1'], 'CAMS:2']);

    await choose('');
    expect(useCameraMultiplexerStore.getState().bindings, 'premise: he is kept with an empty id')
      .toEqual({ 'yeo-1': '', 'ezri-1': 'front-cam-0001' });
    expect(cams()).toBeNull();
    await pass(1000);
    expect(sent()).toEqual(['yeo-1,ezri-1', 'ezri-1']);
  });
});
```

| Case | On the base |
|---|---|
| U-1 ['the select'], ['the clear button'] | fails: `perception-camera-bindings-empty` is there after the unbind |
| U-2 ['refused'], ['no answer'] | passes. It holds what must stay; rows 5 and 6 show that it can fail |
| U-3 | fails: no select for `yeo-1` after the unbind |
| U-4 | fails at its second premise: `yeo-1` is not in `bindings`. The two readers after it already leave an empty id out |

- **The store** is tested through the panel. U-1 holds the empty id and the bind after it, U-2 the two failures, and U-3 the counter. A second set of cases against the store alone would repeat them.
- **No hang.** Only U-3 holds an answer, and the teardown releases it also after a failed assertion. The overtaken read then asks once more, and `fetch` is still doubled at that point. The camera's interval ends with `_testReset`.

**No browser row.** The select is the same element before and after (U-1); TA sets and asserts no focus, so U-1 establishes the element's identity, and that the select keeps the focus is expected by inspection and not measured in a browser. The unbound row is one that the table already draws today, no request is new, and Chromium's half of the defect is measured (section 1).

## 5. Enumeration

**Every production read of the bindings.** `rg -n -w 'bindings|Bindings' ui/src` without tests gives 51 lines in 8 files. Four of the files read or write these bindings (MS, PL, US, CI), `useSourceBindingsStore.ts` has a map of its own, and the other three only have comments (`cameraBindingNotes.ts`, `WorkBoard.tsx`, `CrewVRM.tsx`). `useCameraMultiplexerStore` stands in the same four and in one comment of `useSourceBindingsStore.ts`.

| Reader | An empty id, today after a read and now after an unbind |
|---|---|
| US:108-124, the ids of a frame | left out (`:118`) |
| US:137-148, the read at a camera start | does not look at the ids |
| CI:83-89, the count of bound cameras | left out (`:86`) |
| PL:419, the empty-table text | the member counts, so the text is not shown |
| PL:429-435, 482-484, the row, the missing-camera option, the notes and the clear button | `bound` is false: "(unbound)", no such option, no note, no button |
| PL:56, 411-418, 476, BF-1162's unnamed cameras | reads `devices`, not the bindings |
| PL:433, `useSourceBindingsStore` | another store, not changed. The row's SOURCES buttons now stay, because the row does |

No reader takes an empty id for a camera.

**Tests that take a camera off.** One: `PerceptionLivePanel.unnamedCameras.bf1162` C-3 (`:189`). It asserts only what was sent, so it stays green. `cameraBindings.bf1154` S-2 (`:375`) saves a camera and stays green. No test expects a member to be gone after an unbind, and none presses the clear button. The 11 test files that name the store are all in Run B. `rg` over `ui/e2e` for `SOURCE BINDINGS`, `camera-binding`, `cameras/binding` and `perception-camera` gives 0, so no browser spec is run for this change.

## 6. Mutation table

9 rows. Each `old` occurs once in its final file. "(none)" removes it. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | MS | `set((state) => ({ bindings: { ...state.bindings, [agentId]: deviceId } }));` | `set((state) => { const next = { ...state.bindings }; if (deviceId) next[agentId] = deviceId; else delete next[agentId]; return { bindings: next }; });` | U-1, U-3, U-4 |
| 2 | MS | `[agentId]: deviceId` | `[agentId]: deviceId !== '' ? deviceId : state.bindings[agentId]` | U-1, U-3, U-4 |
| 3 | MS | `await get().bindAgent(agentId, '');` | `await get().bindAgent(agentId, ''); set((state) => ({ bindings: Object.fromEntries(Object.entries(state.bindings).filter(([id]) => id !== agentId)) }));` | U-1 ['the clear button'] |
| 4 | MS | `_changes += 1; // a read that is on its way may hold the binding from before` | (none) | U-3 |
| 5 | MS | `if (!resp.ok) return;` | `if (!resp.ok) set((state) => ({ bindings: { ...state.bindings, [agentId]: '' } }));` | U-2 ['refused'] |
| 6 | MS | `// the operator's next dropdown change retries the round-trip.` | `set((state) => ({ bindings: { ...state.bindings, [agentId]: '' } }));` | U-2 ['no answer'] |
| 7 | CI | `if (dev) distinct.add(dev);` | `distinct.add(dev);` | U-4 |
| 8 | US | `if (!deviceId) continue;` | (none) | U-4 |
| 9 | PL | `const bound = Boolean(deviceId);` | `const bound = deviceId !== undefined;` | U-1 |

Row 1 is the base's code. Row 3 keeps the member on one of the two paths only. Rows 7 to 9 make a reader take the empty id for a camera, in files that this change does not touch.

The campaign runs once, on the reviewed tree. Its baseline is TA (6 runs), and every row runs TA. Record the base tree and the sha256 of MS, PL, US and CI.

## 7. Milestones

One Builder delegation, about 5 tool calls; stop and report at 15. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in MS, PL, US or CI since the tree in the header goes to the Architect. Repeat the searches of section 5 and of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of MS and TA as the blocks produce them.
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
4. **Measures the base counts** of Run B, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B (12) | `useCameraMultiplexerStore`, `cameraBindings.bf1154`, `useCameraStream.bf933`, `cameraErrors.bf1178`, `PerceptionLivePanel.cameraBindings`, `PerceptionLivePanel.bindingNotes.bf1153`, `PerceptionLivePanel.unnamedCameras.bf1162`, `PerceptionLivePanel.sourceBindings`, `SettingsFields.ad1312s3`, `CompactApp.camera.bf1153`, `MobileShell.camera.bf1161`, `singleEntry.guard.ad1308` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** `rg -c '^\s*(it|test)(\.each)?[(<]'` gives, in the order of Run B: 2, 17, 10, 6, 4, 7, 6, 4, 10, 4, 6, 4. An `.each` line counts once, so these are lower bounds.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. TA is expected to read 0. BF-1162's Build notes recorded 7 for `PerceptionLivePanel.sourceBindings` and 4 for `cameraBindings` on their tree. More than 0 in TA, or a rise in a file of Run B, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 on the base; Run A | 6 run, 4 fail, 2 pass, each as section 4 says |
| M2 | MS-1, MS-2, MS-3; Runs A and B | A 6; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 9 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The vessel, its routes, and what `bindAgent` and `clearAgent` send.
- The texts and the layout of the table, and when the clear button shows.
- BF-1154's rules for a read, and BF-1162's rules for a camera without an id.
- Which frames are sent, when, and with which ids.
- PL, US, CI and `useSourceBindingsStore.ts`; the files of BF-1181 and BF-1182.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F458 on #2034. Its "not measured in a browser" can name BF-1162's row P-1.

**New rows for #2034.** All three are pre-existing and by reading. A search of the issue's comments for `persist_failed`, `cameras/binding`, `clear binding` and the clear button's test id found nothing. Search once more before filing.

1. **A camera binding that was not saved says nothing** (P3, ordinary reach: the vessel is not reachable, or refuses with 401, 404, 500 or 503; size: small). `bindAgent` returns without a word (MS:78, 89-92), and the select goes back to the camera from before.
2. **The clear button gives up the focus when it is pressed** (P4, keyboard reach; size: small). It shows only while a camera is bound (PL:484), so after the confirmed unbind the focused button leaves the page. Before this change the whole row left with it. Cure: give the focus to the member's select.
3. **A live camera that is bound to no member goes to every registered observer whose own source binding admits it** (P3, ordinary reach: the last binding is taken off while a camera is live; size: small). `_computeAgentIds` leaves out every member without an id (US:108-122), so the upload appends no `agent_ids` (US:200-203), the route passes no `bound_agent_ids` (RP:216-219, 237-238) and `parse_bound_agent_ids` reads that as no restriction (`src/probos/perception/consumer.py:58-66`), so every registered observer is a candidate, subject to its own source binding (`:845-889`). F432 recorded the same path after a reload. This row was added at the audit of the documents, which found that this contract had said first that the vessel restricts such frames to no one.

**For the main lane (vessel):** the route and the consumer half of the third row; the page's half is this lane's.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. After every confirmed binding, `bindings` holds the member with the id that was sent, an empty one too. After a refused or lost one, `bindings` is as before.
2. A read that was on its way when the unbind was confirmed does not bring the old camera back.
3. Section 5 names every production reader of these bindings, and none takes an empty id for a camera.
4. No existing test expects a member to be gone after an unbind.
5. Every request that the code makes in TA is listed. Every case ends on the base's code, and no request or interval outlives a case, also after a failed assertion.
6. Each `old` of section 6 occurs once in its final file, and each `new` compiles under `strict`.
7. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1183, claimed on #2173 (`8239401366`). The Architect found no use in the commit messages of all refs or in this tree on 2026-12-30. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1183 -- a crew member whose camera is taken off stays in the bindings table and can be given another (<date>, #2034 F458)
- **The rule.** The page stores every camera binding that the vessel confirms as it was sent. An empty id means "no camera", as in the vessel's own answer, so the member's row stays in SOURCE BINDINGS with "(unbound)".
- **Why the store and not a new read.** A read after each change is one more request, and a failed or partial one would still lose the row.
- **What reads it.** The frame's ids and the indicator's count already left an empty id out, because a read brings such members too.
- **What it does not cover.** When the last camera is taken off, a live camera's frames carry no ids and go to every registered observer (subject to each one's own source binding), as before. A binding that was not saved still says nothing.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1183 (<date>), #2034 -- a crew member whose camera is taken off stays in the bindings table and can be given another.**`
  - Remaining: the rows of section 9.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: a crew member whose camera is taken off keeps the row and can be given another camera`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1183: a member whose camera is taken off stays in the bindings table (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1183 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In Settings, Perception, SOURCE BINDINGS, a crew member's row went away when the camera was taken off, and came back only when the bindings were read again. Now the row stays with "(unbound)", and another camera can be chosen at once.
  - The change does not alter which frames are sent or with which ids. When the last camera is taken off, a live camera's frames carry no ids and go to every registered observer (subject to each one's own source binding), as before.
  - The candidate was tested in jsdom, not in a browser.
- `npx tsc -b`, and the whole UI suite on the candidate: **625** files, **7,685** passed, 1 skipped on this tree. If the measured base differs from 624 files and 7,679 passed, add 1 file and 6 passed to it.

**The Captain,** optional, after rebuilding `ui/dist`; not run against the real vessel. In Settings, Perception, SOURCE BINDINGS, take a member's camera off: the row stays with "(unbound)". Choose the camera again. This changes the saved binding, so leave it as it was before.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 9 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** `useSourceBindingsStore.ts:68-70` stores a confirmed list in the same form, also an empty one; adopted. BF-1154 gave the change counter, which an unbind already raises; kept, and U-3 now holds it for an unbind. BF-1162's section 9 proposed this repair.

**External.** None searched: this is one value in one store of this page.

**Blind spots that the row does not name**

- The row's SOURCES buttons went with it.
- A camera that this browser does not list cannot be chosen again once it is taken off (Limits).
- The focused select left the page with the row. It now stays. The clear button still leaves (section 9).

## 15. Verified Against Codebase (2026-12-30, tree `448ae9339`)

| Claim | Line |
|---|---|
| a confirmed binding, the deletion, the counter, the silent failure | MS:71-93 |
| a successful read that was overtaken asks again, a failed one leaves the bindings as they are; a read replaces the bindings | MS:39-57 |
| the row, its select, its options and its clear button | PL:429-515 |
| the table is read when it opens and with REFRESH DEVICES | PL:71-76, 394 |
| the vessel's answer, and its confirmation or refusal of a binding | RP:671-689, 702-732 |
| a stream reads the bindings at its first tick, then sends at most one frame per eligible tick (not while an upload or a backoff runs, a picture is unavailable or the page is hidden) | US:153-175, 319-322 |
| the count shows from two cameras up | CI:368-384 |
| the panel is mounted once in production | `ui/src/components/settings/SettingsMain.tsx:305` |
| Vitest 4.1.12; `strict`; ES2020; the tests are type-checked | `ui/package.json`; `ui/tsconfig.json:5, 14, 21` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no other caller of the two actions | `bindAgent\|clearAgent` over `ui/src` and `ui/e2e` (`\|` stands for the bar) | calls: PL:463, 487; MS:95; two tests that save a camera |
| no test presses the clear button | `perception-camera-binding` over `ui` without `node_modules` and `dist` | the clear button's id only at PL:486 |
| no browser spec reads the table | the four texts of section 5 over `ui/e2e` | 0 |
| one test takes a camera off | `device_id: ''`, `deviceId: ''` and `, '')` over the tests of `settings`, `perception` and `hooks`, the store's test and `PerceptionLivePanel.sourceBindings` | `PerceptionLivePanel.unnamedCameras.bf1162.test.tsx:189, 192` |
| one test globs the production sources as text | `import.meta.glob` over the tests of `ui/src` | `singleEntry.guard.ad1308.test.ts:9`; no block holds a name it looks for |
| the new names are free | `BF-1183`, `bf1183` over this tree; `git log --all --grep=BF-1183` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V ` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines and the mutation killers are by reading.

## Build notes

Built on 2026-12-31 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f196` on the branch `fix/bf-1183-a-crew-member-whose-camera-is-taken-off-stays-in-the-bindings-table-and-can-be-given-another-20261231`, cut from `448ae9339` (the head of the HXI batch 6, merged as #2351 on 2026-12-31 at 01:52:30Z by the merge commit `8f7ffc92226b`; its `ui` tree is `0b45f77209c796feab644a191742c146a2b0678a`), and merged, with the other items of batch 7 (BF-1181, BF-1182 and BF-1183), into the batch branch `fix/bf-1181-bf-1182-bf-1183-the-hxi-batch-7-20261231`, cut from `origin/main` `47bbe55d43ec197d9cb499667dc6104c9a7ec9a3` (the merge of the main lane's pull request #2352, merged 2026-12-31 03:11:04Z; its `ui` tree is `0b45f77209c796feab644a191742c146a2b0678a`) by three merge commits (`92378f372` for BF-1181, `84bcd3928` for BF-1182 and `498d43338` for BF-1183; the batch's `ui` tree is `e7d4c0628dd3e39023d793d59c0674a09efe54e6`, which differs from `0b45f77209c7` only by the 10 `ui/` paths of the three items). One change for #2034 (F458): **BF-1183**: a crew member whose camera is taken off stays in the bindings table and can be given another. UI and documents only; no new AD number. The number BF-1183 was claimed on #2173 (`8239401366`, with BF-1181 and BF-1182) and the main lane took BF-1184 and higher (`8239971218`); the orchestrator enumerated the BF numbers on 2026-12-31 at 00:31Z (`enum_bf_numbers.py --floor 1170`; the record is `bf-enum-b7-claim.txt` in the lane's files): the highest number in use is BF-1180, which the main lane holds with BF-1175 and BF-1179, and BF-1183 stands in this slice's own commits and contract and in the claim note, in no issue title and in no row of the roadmap's Bug Tracker. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1183-a-crew-member-whose-camera-is-taken-off-stays-in-the-bindings-table-and-can-be-given-another.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-30 and revised twice by the orchestrator: revision 1 after contract review round 1 (five P4 wording findings, `Size findings` 0, all verified and adopted) and revision 1b after round 2, a review of the delta (one P4 wording finding, which was also a size finding: a clause and a search of the orchestrator's own repair that were not needed and were false, since `singleEntry.guard.ad1308.test.ts` globs the production sources as text, the store among them; the clause was deleted and the cited range of `readBindings` corrected to `MS:39-57`). It was committed before the code, as `834b6f1d6` (revision 1b). The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1183: the member stays in the bindings table.** In Settings, Perception, SOURCE BINDINGS, taking a member's camera off, in the select ("(unbound)") or with the clear button (which calls `clearAgent`, which calls `bindAgent(agentId, '')`), ended in `delete next[agentId]` in the camera multiplexer store (`ui/src/store/useCameraMultiplexerStore.ts`, `MS`), and the table draws a row only for a member in `bindings`, so the member's row went until the next successful read of the bindings, he could not be given another camera before then (his SOURCES buttons went with the row), and with one member the table said "No crew agents configured for camera binding." BF-1162's page probe had measured the leaving row on its base in Chromium 148 (its row P-1: a blank option, which sends the same `device_id: ""`). Now, after every answer that confirms a binding (`json?.ok`), the store writes the id it was given, an empty one too (`set((state) => ({ bindings: { ...state.bindings, [agentId]: deviceId } }))`), as the vessel's own complete answer holds an unbound member with an empty id and as `readBindings` keeps such an entry: the row stays in its place with "(unbound)", the clear button goes (it shows only while a camera is bound), and another camera can be chosen at once; after a refused or lost answer the bindings are as before. The change counter is still raised first, so a successful, well-formed read that was on its way asks again instead of bringing the old camera back (BF-1154's rule). Every production reader of an empty id already leaves it out (the stream's ids in `useCameraStream.ts`, the indicator's count in `CameraLiveIndicator.tsx`, and the panel itself), so none changes. Limits, as the contract states them: a camera that this browser does not list has an option only while it is bound, so once taken off it cannot be chosen again here; when the last camera is taken off a live camera's frames carry no ids, and the vessel then takes its path for a frame that names no member, as before: every registered observer is a candidate, subject to its own source binding (`parse_bound_agent_ids` reads an absent or empty list as no restriction, `src/probos/perception/consumer.py:58-66, 845-889`; the contract first said that the vessel restricts such frames to no one, which is false, and its text is corrected in this documents commit; the path is a row of its own); a binding that was not saved still says nothing (a row of its own); and no browser was measured (BF-1162's probe measured the defect).
- **The files.** Production (1): `ui/src/store/useCameraMultiplexerStore.ts` (+3 and -8: two comments and the one statement). Tests: 1 new file, `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.unbind.bf1183.test.tsx` (TA, 210 lines, 6 runs); no existing test changes and none is retired. Two paths in all, 213 insertions and 8 deletions (the commit `88db02f68`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **Commits.** The contract `834b6f1d6`; commit 1, the code, `88db02f68` (the two `ui/` paths; its tree is `fbefb6d53f696d071b2a8a0138350a72da8fa5de`, its `ui` tree `7e8761972ba8af80ee2a9310f80e2c14c5ed3047`).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied TA-1 and then MS-1, MS-2 and MS-3, checked by hash. The orchestrator compared the hashes itself, on the work tree, again after the mutation campaign and on the staged tree: `useCameraMultiplexerStore.ts` `623D99A529AF5C9DC61C9A5EA68880B16A9823B4AEB63D386BEAFBD5473799B4` and TA `540E177427C34D4FC79695C034D5E6C7E011A120639D54D60B2E798FEF582F4B`. The block checker read revision 1b CLEAN (3 production blocks, 1 test block, 1 tracker block, 1 new file, 4 SEARCH/REPLACE pairs, 9 mutation rows); it needed one change for this contract (rows keyed to a file that no block changes, here `CameraLiveIndicator.tsx`, `useCameraStream.ts` and `PerceptionLivePanel.tsx`, are now read from the tree's own text).
- **Not changed,** as the contract's section 8 lists: the vessel, its routes, and what `bindAgent` and `clearAgent` send; the texts and the layout of the table, and when the clear button shows; BF-1154's rules for a read and BF-1162's rules for a camera without an id; which frames are sent, when, and with which ids; `PerceptionLivePanel.tsx`, `useCameraStream.ts`, `CameraLiveIndicator.tsx` and `useSourceBindingsStore.ts`; and the files of BF-1181 and BF-1182.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step, after the main lane's END note of 02:45Z). Run definitions: **A** = TA (6 runs); **B** = twelve neighbouring files, eleven of them test files that name the store and the twelfth, `singleEntry.guard.ad1308`, the guard that reads the production sources as text and does not name it (`useCameraMultiplexerStore.test` 2 runs, `cameraBindings.bf1154` 22, `useCameraStream.bf933` 22, `cameraErrors.bf1178` 10, `PerceptionLivePanel.cameraBindings` 4, `PerceptionLivePanel.bindingNotes.bf1153` 12, `PerceptionLivePanel.unnamedCameras.bf1162` 10, `PerceptionLivePanel.sourceBindings` 4, `SettingsFields.ad1312s3` 10, `CompactApp.camera.bf1153` 4, `MobileShell.camera.bf1161` 7 and `singleEntry.guard.ad1308` 4). **The base** is the tree of `448ae9339` (a clean scratch tree, `D:\ProbOS-worktrees\speech-hxi-scratch7`; the candidate's TA was added to it as an untracked file for the red table and removed afterwards). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record; Vitest's own `Start at` line in each retained log is 5 or 6 seconds later), and for `npx tsc -b` the stamp of the guarded wrapper's ledger (`tsc-guarded.csv`), written when the run ended; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-A-cand.txt`, `run-A-red.txt`, `run-B-base.txt` and `run-B-cand.txt` in `bf1183` of the lane's files). Each run was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (03:10:04Z) | exit 0 (22.6 s, peak 1,463 MB) |
| Green on the candidate (03:10:15Z) | **A 6 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (3.2 s, peak 390 MB) |
| The red table (TA over the base's code, 03:10:37Z) | **A: 6 run, 4 failed and 2 passed**, exit 1 (3.4 s, peak 361 MB), with no hang, each at the assertion the contract names: both U-1 runs `expected <div ...> to be null` (the empty-table element is there after the unbind); U-3 `Unable to find an element by: [data-testid="perception-camera-binding-select-yeo-1"]`; U-4 at its premise (`{ 'ezri-1': 'front-cam-0001' }` where `{ 'yeo-1': '', 'ezri-1': 'front-cam-0001' }` is expected); both U-2 runs pass, as the controls of rows 5 and 6 |
| B on the base (03:11:02Z) | **111 passed** (12 files; 28.2 s, peak 447 MB), 7 `stderr |` headers, 11 `not wrapped in act` lines in two files (`PerceptionLivePanel.sourceBindings.test` 7 and `PerceptionLivePanel.cameraBindings.test` 4: the counts that BF-1162's Build notes recorded) |
| B on the candidate (03:11:48Z) | **111 passed** (12 files; 28.4 s, peak 461 MB), each file's passed, failed and skipped counts equal to the base's, the same 7 headers and the same 11 act lines in the same two files |

### Campaign of record

The mutation campaign is the 9 rows of the contract's section 6 over a baseline of 6 runs (TA alone: every row runs it). Rows 7 to 9 mutate a reader in a file that the change does not touch (`CameraLiveIndicator.tsx`, `useCameraStream.ts` and `PerceptionLivePanel.tsx`), so the runner was given an oracle file in which each of those three files has its base hash twice (from the clean base tree) beside the block checker's own entries; nothing else differs. It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the work tree whose files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change that the cases its cell names are to kill. **It ran once, as 10 runs (the baseline and 9 rows): the baseline passed 6 of 6, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 351 to 390 MB, 3.2 to 3.4 s each; 03:13:13Z to 03:14:34Z).** The record is `campaign-bf1183.json` in the lane's files (the runner's log is `campaign-run.log`; the base tree is `448ae9339`, and the sha256 of `useCameraMultiplexerStore.ts` is the one above). Row 1 is the base's own code, which both U-1 runs, U-3 and U-4 kill; row 3 keeps the member on the select's path only and is killed by the clear-button run of U-1; rows 5 and 6 make a refused or a lost answer remove the camera and are killed by the two U-2 runs; rows 7 and 8 make the indicator and the stream take the empty id for a camera and are killed by U-4; row 9 makes the panel take it for a bound camera and is killed by both U-1 runs.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 6 runs | none (baseline) | none | 6 passed (6) | none |
| 1 | `ui/src/store/useCameraMultiplexerStore.ts` | U-1, U-3, U-4 | 4 failed, 2 passed (6) | **U-1** (both runs), **U-3**, **U-4** |
| 2 | `ui/src/store/useCameraMultiplexerStore.ts` | U-1, U-3, U-4 | 4 failed, 2 passed (6) | **U-1** (both runs), **U-3**, **U-4** |
| 3 | `ui/src/store/useCameraMultiplexerStore.ts` | U-1 ['the clear button'] | 1 failed, 5 passed (6) | **U-1 ['the clear button']** |
| 4 | `ui/src/store/useCameraMultiplexerStore.ts` | U-3 | 1 failed, 5 passed (6) | **U-3** |
| 5 | `ui/src/store/useCameraMultiplexerStore.ts` | U-2 ['refused'] | 1 failed, 5 passed (6) | **U-2 ['refused']** |
| 6 | `ui/src/store/useCameraMultiplexerStore.ts` | U-2 ['no answer'] | 1 failed, 5 passed (6) | **U-2 ['no answer']** |
| 7 | `ui/src/components/perception/CameraLiveIndicator.tsx` | U-4 | 1 failed, 5 passed (6) | **U-4** |
| 8 | `ui/src/hooks/useCameraStream.ts` | U-4 | 1 failed, 5 passed (6) | **U-4** |
| 9 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | U-1 | 2 failed, 4 passed (6) | **U-1** (both runs) |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1181-bf-1182-bf-1183-the-hxi-batch-7-20261231` at `498d4333846242e1acd6e31ed6f91db82e87ba20` (its `ui` subtree `e7d4c0628dd3e39023d793d59c0674a09efe54e6`; against `origin/main` `47bbe55d4`, whose `ui` subtree is `0b45f77209c796feab644a191742c146a2b0678a`, ten `ui/` paths differ). `npx tsc -b` there: exit 0 (22.7 s, peak 1,472 MB; the ledger `tsc-guarded.csv`, 03:25:59Z). The whole suite ran in three shards of one worker each through the orchestrator's runner, after the start note on the coordination issue (`8242964985`) and each after a read of that issue (shards at 03:26:12Z, 03:34:20Z and 03:42:27Z; the commit charges read at their starts: 56.1%, 59.5% and 57.6%): **627 files, 7,697 passed and 1 skipped** (shard 1: 209 files and 2,413 passed, 480.0 s, peak 1,383 MB; shard 2: 209 files and 2,779 passed, 478.0 s, peak 575 MB; shard 3: 209 files and 2,505 passed and 1 skipped, 456.4 s, peak 1,445 MB). The base is that `ui` subtree `0b45f77209c7`, on which the whole-suite run of the previous batch measured **624 files, 7,679 passed and 1 skipped**; this batch adds 3 files and 18 runs (BF-1181 4 runs in its new file, BF-1182 8 and BF-1183 6; the fixtures that BF-1182 changes in two existing files add no run), and 624 + 3 and 7,679 + 18 are the measured 627 and 7,697. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page.** None: the contract gives no browser row. The select is the same element before and after (TA's U-1 asserts its identity and no focus; that the select keeps the focus is expected by inspection and not measured in a browser); the unbound row is one that the table already draws today, no request is new, and Chromium's half of the defect was measured by BF-1162's probe. The change was tested in jsdom only, and not against the real vessel.

### Review

- **Contract:** round 1 NOT READY (five findings, all P4 wording, `Size findings` 0; all adopted as revision 1), round 2 (a delta review by the same reviewer) NOT READY (one P4 wording finding and one size finding, both of the repair's own clause; repaired as revision 1b); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, which ran read-only enumerations and started no Node or test process. No round 3, under the lane's rule for text-only repairs.
- **Code, round 1** (a read-only `Diff Reviewer` on `gpt-6.1-sol`, run on the staged diff; no test, build or browser was started by it): **READY, no finding, `Size findings` 0.** It checked the two files against the contract's seven properties by reading and by enumerations of its own (the production readers of the bindings: the documented eight files, 51 matching lines on the base and 50 on the candidate, the difference being the deleted return line; the 11 existing test files that name the store, none of which expects a member to be gone after an unbind; the nine mutation anchors, each of which occurs once), read the shared `Select` that the row uses, and inspected the retained base and campaign records (the base's four failures at the contract's assertions, and the rows of the campaign). It did not repeat the passing results above (those are the orchestrator's), did not compile the nine mutated replacements, and did not review the pull request's text or these documents. The report is retained verbatim as `review-code1-report.md` in `bf1183` of the lane's files.
- **Follow-ups** (by reading, to be filed on #2034 after the merge, after a search for duplicates): the rows of the contract's section 9: a camera binding that was not saved says nothing (P3, ordinary reach: `bindAgent` returns without a word when the vessel is not reachable or refuses with 401, 404, 500 or 503, and the select goes back to the camera from before); and the clear button gives up the focus when it is pressed (P4, keyboard reach: it shows only while a camera is bound, so after the confirmed unbind the focused button leaves the page; the cure is to give the focus to the member's select). A third row, found at the audit of these documents, which showed the contract's first wording of the vessel's path to be false (to be filed with the others): a live camera that is bound to no member goes to every registered observer whose own source binding admits it (P3, ordinary reach: the last binding taken off while a camera is live; for the main lane, with an HXI half: `_computeAgentIds` leaves out every member without an id, the upload then appends no `agent_ids`, the route passes no `bound_agent_ids`, and `parse_bound_agent_ids` reads that as no restriction: `ui/src/hooks/useCameraStream.ts:108-122, 200-203`, `src/probos/routers/perception.py:216-238`, `src/probos/perception/consumer.py:58-66, 845-889`; F432 recorded the same path after a page reload). F458's wording ("not measured in a browser") can name BF-1162's row P-1. Row F458 is repaired by this change. #2034 stays open.
