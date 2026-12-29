# BF-1154 -- the camera's bindings are read before its first upload

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28 -- revision 1, the repair of contract review round 1. A picture that the encoder finishes after a stop is dropped (UC-6, H-10, row 18). The fixture of BF-1153's Compact test answers the new read (TD-1 to TD-3). Row 4 has a text that occurs once without its leading spaces (UC-3), and the old row 18 became 19. Sections 1, 2, 11, 12, 14 and 15 name the conditions under which the vessel adds a call's members, and what a forced frame with a binding means. The texts on the cost of held frames, the repeats of a read, a server's 503, the crew scope and the anchor episode say what the code does. The Captain's check reads the first upload. The new runs went from 21 to 22, the mutation rows from 18 to 19 and the pairs from 16 to 20. Revision 2 (the orchestrator, 2026-12-29), on the one finding of contract review round 2: the line coordinates of TD that BF-1153's final revision moved by two lines (in TD-1 "9, 41 and 63" became "11, 43 and 65", and in section 15 "TD:51, 63" became "TD:53, 65"; the reviewer's own replacements). No block, case, row or count changed.

**Status:** revision 2, after contract review round 2 (one P4); revision 1 followed round 1 (three P2, nine P3)
**Issue:** #2034 (F432). It stays open.
**Depends on:** BF-1153, which changes `PerceptionLivePanel.tsx` and `CameraLiveIndicator.tsx` and creates `CompactApp.camera.bf1153.test.tsx`. This change is built on a tree that holds it.
**Tests:** 22 new runs in 1 new file. The setup of two other test files changes: one is on the base, and BF-1153 creates the other. None is retired.
**Tree of every anchor:** `c4fd2a73d5ce6235bbed2bed684c5efc070d60a9`, `HEAD:ui` = `55125cd55687b7fbce3356ff1a9f2822918bd9c0`, which does not hold BF-1153. Line numbers are those of this tree; they move in the built files. The exception is TD: it is not in this tree, and its line numbers are those of BF-1153's final file.

## 0. Scope

A binding that the Captain saved holds from the first frame of a camera, also when Settings was not opened since the page was loaded. UI only.

**Short names:** **UC** `ui/src/hooks/useCameraStream.ts`; **MS** `ui/src/store/useCameraMultiplexerStore.ts`; **PL** `ui/src/components/settings/sections/PerceptionLivePanel.tsx`; **CI** `ui/src/components/perception/CameraLiveIndicator.tsx`; **TE** `ui/src/hooks/__tests__/useCameraStream.bf933.test.ts`; **TA** `ui/src/hooks/__tests__/cameraBindings.bf1154.test.tsx` (new); **TD** `ui/src/__tests__/CompactApp.camera.bf1153.test.tsx` (BF-1153 creates it); **CO** `src/probos/perception/consumer.py`; **RP** `src/probos/routers/perception.py`.

**Parts.** If a review keeps part B from READY after round three, part A may land without it. Part B does not land without part A.

| | A: the read before the upload | B: the table's sentence |
|---|---|---|
| Blocks | MS-1 to MS-5, UC-1 to UC-6, TE-1 to TE-3, TD-1 to TD-3, TA-1 | PB-1, PB-2, case L-3 of TA-1 |
| Runs | 21, all fail on the base | 1, fails on the base |
| Mutation rows | 1 to 18 | 19 |

| Parts that land | New test files | Runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|---|
| A and B | 1 | 22 | 22 fail | 1 to 19 | 612 files, 7,545 passed |
| A | 1 | 21 | 21 fail | 1 to 18 | 612 files, 7,544 passed |

The suite figures add to 611 files and 7,523 passed, which BF-1153 calculated. The orchestrator measures that base first. If only A lands, the orchestrator asks the Architect for the reduced prompt before a Builder starts.

## 1. Problem

| Premise | Evidence |
|---|---|
| Every upload takes its `agent_ids` from the bindings store, and leaves the field out when it has none | UC:101-117, 176-179 |
| The store starts empty. The only calls of its `refresh` are the opening of the table SOURCE BINDINGS and the button REFRESH DEVICES | MS:31; PL:54, 67-72, 375 |
| So after a page load the frames carry no `agent_ids` until that table is opened | the two rows above |
| Without the field the vessel sets no restriction: every observer is a candidate, and only the source filter still takes a member off | RP:216-219, 237-238; CO:58-66, 878-889 |
| An observer is a member with ambient vision | `src/probos/startup/finalize.py:7027-7032`; `src/probos/routers/agents.py:1069-1084` |
| With the field, the candidates are the observers who are bound. The vessel adds the members of a live call when the frame is not forced, comes from the camera alone, and the calls could be read within 1 s | CO:55, 853-854, 871-877, 1419-1431 |
| The vessel only stores a binding. It does not apply it to a frame that comes without the field | RP:684, 713; the search in section 15 |
| No start of the camera names a device, so each bound member's id goes with the frames of whatever camera is live | PL:152; `ui/src/components/profile/ProfileChatTab.tsx:1566`; `ui/src/components/profile/MeetingView.tsx:318`; UC:112, 240 |
| **A failed read empties the bindings.** After a REFRESH DEVICES that fails, a running stream loses its `agent_ids` | MS:38, 41, 55-57 |
| A failed read also sets `loaded`, so nothing tells "not read" from "no binding" | MS:20, 57 |
| After a failed read the table says "No crew agents configured for camera binding." | PL:392-399 |
| A picture whose encoding ends after a stop is still sent: with the `session_id` "null", or after a new start with the new stream's id. The first check of the epoch comes after the request | UC:80, 162-169, 185-186, 276 |

**Reach.** Ordinary: any camera started in a page load in which SOURCE BINDINGS was not opened, by START in Settings, by a video call or by the camera button of a call.

## 2. Solution

### Rules

**A. The read before the upload**

1. A stream reads the bindings once, at its first capture tick, before it captures. No frame is sent before that read has succeeded. Every stream reads again, so a binding that was changed on another page holds from the next start.
2. While the read is on its way, other ticks do nothing. They already return while an upload runs (UC:132), and the read is under the same guard.
3. A read fails on an error status, a rejected request, a body that is not JSON, a body without a list of bindings, and no answer within 10 s, the limit that an upload has. Then no frame is sent, and a later tick reads again until a read succeeds or the stream stops. Those later tries come at most once per tick. The repeat of rule 8 comes at once, within the same 10 s.
4. After a failed read the camera store's `error` says: `The camera bindings could not be read. No frame is sent until they are.` Settings shows that field already, under the camera (PL:735-742). A read that succeeds takes this text away and no other.
5. A stop during the read ends the stream as before. The answer then starts no upload, sets no error and does not count for a later stream. The request itself runs on until its answer or its limit. A picture that the encoder finishes after a stop is dropped: its upload would carry the session of the stream that runs by then, and rule 1 allows that session no frame before its own read.
6. A second start while the stream waits shares the stream. A start after a stop is a new stream with its own read.
7. A failed read changes no bindings, also when REFRESH DEVICES asked. `loaded` means that the bindings were read at least once in this page load.
8. An answer counts only if the bindings did not change while it was on its way, by a binding that was saved here or by another read. Otherwise the page asks again at once.
9. When the read shows no binding, the frames go without `agent_ids`, as today. The vessel's rule for that case is its design.

**B. The table.** Its sentence for an empty list appears only after a read. Before that it says `The camera bindings have not been read.`

### Why no frames after a failed read

| | No frames until the read succeeds (chosen) | Frames without `agent_ids`, as today |
|---|---|---|
| the Captain bound a camera to one member | his choice holds | the frame can reach every member with ambient vision, and nothing says so |
| a video call | no frame leaves for the member in the call until a read succeeds; a later tick tries again | the member in the call and every other observer are candidates; only the source filter takes a member off |
| cost | the frames, for as long as the read fails. Both routes are the same vessel's and ask for the same scope (RP:134, 663), so a vessel outage or a missing token stops the uploads as well. A failure of the bindings route alone can withhold frames indefinitely | none |

### What stands where

| New or changed | Also drawn there | How they coexist |
|---|---|---|
| the text of rule 4, in Settings' camera error line | the same line shows a refused camera | one text at a time. A refused camera ends the start, so its text does not stand while a stream reads. A server's 503 does not stay in the line: the stop that follows clears its text at once (UC:190-191, 299-302; `ui/src/store/useCameraStore.ts:145`) |
| the table's sentence | nothing else: it stands only when there is no row | it takes the place of the old sentence |
| the label `CAMS:N` in the indicator | the indicator's other badges | no new element. CI shows it when two or more different cameras are bound, and until now that needed the table |
| the rows of the table, when a stream has read the bindings before the table opens | BF-1153's option for a camera that the browser does not list | until the browser's list arrives, a bound camera reads `camera 1a2b3c4d`, then its name |

### Limits

- A binding that is changed on another page or by another program during a stream holds from the next start here, or after REFRESH DEVICES.
- The vessel answers 200 with a part of the list when its enumeration fails (RP:685-689), and with an empty list when it has no profile store or no registry (RP:671-675). The page cannot tell either from a full answer.
- The error text shows only in Settings. During a call the indicator says that the camera is live while no frame goes out. The text of a refused camera shows only there too. A server's 503 leaves no text anywhere, because the stop clears it.
- The binding names candidates. Ambient vision and the source filter still decide. In a live call the vessel adds the call's members to a frame that is not forced and comes from the camera alone, when it can read the calls within 1 s (CO:55, 853-854, 873-877, 1419-1431).
- A chat message can make the vessel describe the latest frame. That description goes to the observers without the binding (CO:1080-1090), as BF-1026 slice 2 decided in its section 2.3.
- A saved binding that had no effect until now takes effect. If none of the bound members has ambient vision, an uploaded frame has no candidate unless a live call adds one. The description of the point above still goes to the observers.
- FORCE DESCRIBE sends `force`. Together with `agent_ids` the vessel takes the frame for an explicit share: its candidates are the bound members only, also in a call, and it is refused with 503 when explicit shares are switched off, which stops the camera (RP:174-181; CO:853, 871-877; UC:187-193). That was so before, once the table had been opened.

### Rejected

| Option | Why not |
|---|---|
| a read when the app mounts | stale in a page that stays open, such as a Compact window, and one more GET for each page load that never starts a camera |
| a read only when the store was never loaded | the same staleness |
| after a failed read, go on with the bindings of an earlier stream | a second rule for one case. The next tick reads again |
| a longer pause after each failed read | the reads cost less than the frames that are held |
| a periodic read | nothing in the row needs it |
| the vessel applies its stored bindings by itself | a vessel change, for the main lane if wanted |
| leave `agent_ids` out of a forced frame | it would reach every observer |

## 3. The change

Apply the blocks byte for byte, in this order. Each SEARCH occurs once in its file when it is applied.

### Part A

**MS-1.** `ui/src/store/useCameraMultiplexerStore.ts`, the state's type:

```
<<<<<<< SEARCH
  /** True once both ``refresh()`` halves resolved at least once. */
  loaded: boolean;
=======
  /** True once the bindings were read in this page load. A failed read does not set it (BF-1154). */
  loaded: boolean;
  /** BF-1154: read the bindings (HTTP). False when they could not be read; what was known then stays. Never rejects. */
  readBindings: (signal?: AbortSignal) => Promise<boolean>;
>>>>>>> REPLACE
```

**MS-2.** The counter:

```
<<<<<<< SEARCH
export const useCameraMultiplexerStore = create<CameraMultiplexerState>((set, get) => ({
=======
/** BF-1154: counts each change of `bindings` by a read or by a saved binding, so a read can tell that its answer is old. */
let _changes = 0;

export const useCameraMultiplexerStore = create<CameraMultiplexerState>((set, get) => ({
>>>>>>> REPLACE
```

**MS-3.** The read:

```
<<<<<<< SEARCH
  refresh: async () => {
    const [bindingsResult, devicesResult] = await Promise.allSettled([
      (async (): Promise<Record<string, string>> => {
        const resp = await fetch('/api/perception/cameras');
        if (!resp.ok) return {};
        const json = await resp.json();
        const raw = json?.bindings;
        if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return {};
        const out: Record<string, string> = {};
        for (const [aid, dev] of Object.entries(raw)) {
          if (typeof dev === 'string') out[aid] = dev;
        }
        return out;
      })(),
=======
  readBindings: async (signal) => {
    const before = _changes;
    const next: Record<string, string> = {};
    try {
      const resp = await fetch('/api/perception/cameras', { signal });
      if (!resp.ok) return false;
      const raw = (await resp.json())?.bindings;
      if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return false;
      for (const [aid, dev] of Object.entries(raw)) {
        if (typeof dev === 'string') next[aid] = dev;
      }
    } catch {
      return false; // no answer, or one that is not JSON
    }
    if (before !== _changes) return get().readBindings(signal);
    _changes += 1; // an older read that is on its way does not replace this one
    set({ bindings: next, loaded: true });
    return true;
  },
  refresh: async () => {
    const [, devicesResult] = await Promise.allSettled([
      get().readBindings(),
>>>>>>> REPLACE
```

**MS-4.** The rest of `refresh`:

```
<<<<<<< SEARCH
    const bindings = bindingsResult.status === 'fulfilled' ? bindingsResult.value : {};
    const devices = devicesResult.status === 'fulfilled' ? devicesResult.value : [];
    set({ bindings, devices, loaded: true });
  },
=======
    const devices = devicesResult.status === 'fulfilled' ? devicesResult.value : [];
    set({ devices });
  },
>>>>>>> REPLACE
```

**MS-5.** A saved binding:

```
<<<<<<< SEARCH
      if (json?.ok) {
=======
      if (json?.ok) {
        _changes += 1; // a read that is on its way may hold the binding from before
>>>>>>> REPLACE
```

**UC-1.** `ui/src/hooks/useCameraStream.ts`, the header:

```
<<<<<<< SEARCH
 *   - 413 from server: log + continue (current frame dropped).
=======
 *   - 413 from server: log + continue (current frame dropped).
 *   - the bindings: each stream reads them before its first upload; no frame goes out until that read
 *     succeeded (BF-1154).
>>>>>>> REPLACE
```

**UC-2.** The state:

```
<<<<<<< SEARCH
let _rateLimited = 0;
=======
let _rateLimited = 0;
// BF-1154: true once this stream has read the bindings. Without them a frame carries no agent_ids, and the vessel then
// takes every observer as a candidate.
let _bindingsRead = false;
const BINDINGS_UNREAD = 'The camera bindings could not be read. No frame is sent until they are.';
>>>>>>> REPLACE
```

**UC-3.** The stop:

```
<<<<<<< SEARCH
  _resumeAtMs = 0;
  _rateLimited = 0;
}
=======
  _resumeAtMs = 0;
  _rateLimited = 0;
  _bindingsRead = false; // the next stream reads for itself (BF-1154)
}
>>>>>>> REPLACE
```

**UC-4.** The read:

```
<<<<<<< SEARCH
/** BF-933: one capture-and-upload at a time. A tick that finds the previous upload still in flight, or the loop
=======
/** BF-1154: reads the bindings for the stream of `epoch`. False when they could not be read, or when a stop came
 *  meanwhile; the answer then says nothing to the stream that runs now. The limit is that of an upload. */
async function _readBindings(epoch: number): Promise<boolean> {
  const controller = new AbortController();
  const deadline = window.setTimeout(() => controller.abort(), FRAME_UPLOAD_TIMEOUT_MS);
  const read = await useCameraMultiplexerStore.getState().readBindings(controller.signal);
  window.clearTimeout(deadline);
  if (epoch !== _epoch) return false;
  _bindingsRead = read;
  const camera = useCameraStore.getState();
  if (!read) camera.setError(BINDINGS_UNREAD);
  else if (camera.error === BINDINGS_UNREAD) camera.setError(null);
  return read;
}

/** BF-933: one capture-and-upload at a time. A tick that finds the previous upload still in flight, or the loop
>>>>>>> REPLACE
```

**UC-5.** The gate:

```
<<<<<<< SEARCH
    await _captureAndUploadFrame();
=======
    if (!_bindingsRead && !(await _readBindings(epoch))) return;
    await _captureAndUploadFrame();
>>>>>>> REPLACE
```

**UC-6.** The picture:

```
<<<<<<< SEARCH
  if (!blob) return;
=======
  // BF-1154: after a stop the picture is dropped. `_sessionId` is then empty, or that of a later stream.
  if (!blob || epoch !== _epoch) return;
>>>>>>> REPLACE
```

What holds around the encoder: while it works, the in-flight guard of its epoch is set (UC:132-134). Without a stop, `_sessionId` is still that of the stream, and the upload goes out as before. A stop has cleared the session, bumped the epoch and released the guard (UC:80-88), and the picture is dropped. The guard of a later stream stays, because the release compares the epoch too (UC:138). A FORCE that was pressed stays armed for the next picture, as after a stop between two ticks (UC:170-173).

**TE-1.** `ui/src/hooks/__tests__/useCameraStream.bf933.test.ts`. Its cases count every `fetch` as an upload, so its streams get their bindings without a request:

```
<<<<<<< SEARCH
import { useCameraStore } from '../../store/useCameraStore';
=======
import { useCameraMultiplexerStore } from '../../store/useCameraMultiplexerStore';
import { useCameraStore } from '../../store/useCameraStore';
>>>>>>> REPLACE
```

**TE-2.**

```
<<<<<<< SEARCH
  useCameraStore.setState({ active: false, sessionId: null, error: null, framesSent: 0, fps: 1 });
=======
  useCameraStore.setState({ active: false, sessionId: null, error: null, framesSent: 0, fps: 1 });
  // BF-1154: a stream reads the bindings before its first upload (cameraBindings.bf1154.test.tsx). Here every fetch is an upload.
  useCameraMultiplexerStore.setState({ readBindings: async () => true });
>>>>>>> REPLACE
```

**TE-3.**

```
<<<<<<< SEARCH
  _testReset();
  vi.useRealTimers();
=======
  _testReset();
  useCameraMultiplexerStore.setState(useCameraMultiplexerStore.getInitialState(), true);
  vi.useRealTimers();
>>>>>>> REPLACE
```

**TD-1.** `ui/src/__tests__/CompactApp.camera.bf1153.test.tsx`, a file that BF-1153 creates. The three SEARCH texts are lines 11, 43 and 65 of its final file. Its cases start the real camera under real timers, so a case that lasts a second would ask for the bindings. The import:

```
<<<<<<< SEARCH
import { useCameraStore } from '../store/useCameraStore';
=======
import { useCameraMultiplexerStore } from '../store/useCameraMultiplexerStore';
import { useCameraStore } from '../store/useCameraStore';
>>>>>>> REPLACE
```

**TD-2.** The reset, which runs before and after each case:

```
<<<<<<< SEARCH
  useCameraStore.setState(useCameraStore.getInitialState(), true);
=======
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  useCameraMultiplexerStore.setState(useCameraMultiplexerStore.getInitialState(), true);
>>>>>>> REPLACE
```

**TD-3.** The route:

```
<<<<<<< SEARCH
  routes = installRoutes({ 'GET /api/hearing/state': { body: fixtures.hearingState } });
=======
  routes = installRoutes({
    'GET /api/hearing/state': { body: fixtures.hearingState },
    // BF-1154: a camera stream asks for the bindings at its first tick, one second after the start.
    'GET /api/perception/cameras': { body: { bindings: {} } },
  });
>>>>>>> REPLACE
```

What holds in this fixture: before the first tick the bindings store is in its initial state. A tick inside a case gets its answer at once, so no request is held. The answer binds nobody and sets `loaded`, which nothing in Compact reads. No frame follows it, because jsdom's video has no size (UC:146). After each case, also a failed one, the teardown stops the camera first, so no tick follows, and then resets the store. An answer that lands after that reset sets the same two values, and the reset before the next case clears them.

### Part B

**PB-1.** `ui/src/components/settings/sections/PerceptionLivePanel.tsx`, the selector:

```
<<<<<<< SEARCH
  const devices = useCameraMultiplexerStore((s) => s.devices);
=======
  const devices = useCameraMultiplexerStore((s) => s.devices);
  const bindingsRead = useCameraMultiplexerStore((s) => s.loaded);
>>>>>>> REPLACE
```

**PB-2.** The sentence:

```
<<<<<<< SEARCH
                No crew agents configured for camera binding.
=======
                {bindingsRead
                  ? 'No crew agents configured for camera binding.'
                  : 'The camera bindings have not been read.'}
>>>>>>> REPLACE
```

**BF-1153's blocks in the same places.** PB-1 and PB-2 are in the function `PerceptionLivePanel()`, which PL-2 to PL-7 of BF-1153 edit too. PL-2 is the block nearest to PB-1. PB-2 stands between PL-4 (the REFRESH DEVICES button) and PL-5 (the start of a row). No SEARCH of this prompt holds a line that they change. Each of the two SEARCH texts stands once in BF-1153's revision 3 of the file (its lines 54 and 411). BF-1153 does not change UC, MS or TE.

## 4. Tests

One new file. The hook, the stores, the panel and the indicator are real. Only the network and the browser's camera are doubled. The file lists its routes, and a case fails when another request was made.

"The base" is the tree before this change, with BF-1153.

| Case | What it asserts | On the base |
|---|---|---|
| H-1 | a fresh page: one read, then the first frame with the bound member's id; the second frame without another read | fails: no read, no ids |
| H-2 | nobody is bound: the frame goes after the read, without the field | fails: no read |
| H-3 | the read is on its way: three ticks and a second start give no frame, no other read and no second camera; after the answer the frame goes with the ids and with the FORCE that was pressed before | fails: frames |
| H-4 (5) | a 500 that holds a list, a rejected request, a body that is not JSON, a body without bindings, a body whose bindings are an array: no frame and the error; the next tick reads again, the frame goes and the error goes | fails: a frame |
| H-5 | no answer within 10 s: the error, no frame, a new read; the first answer is left to the teardown | fails: frames |
| H-6 (2) | a stop during the read, then a good answer or a failure: no frame, no error, not active | fails at the premise: no read was asked for, so none was held |
| H-7 | a stop and a new start; then the old answer arrives: the new stream still reads for itself, and its frame has the new ids | fails at the premise: no read was asked for, so none was held |
| H-8 | the second stream reads again and sends the new ids | fails: no ids |
| H-9 | the second stream's read fails: no frame, although the first stream's bindings are known | fails: frames |
| H-10 | a picture that the encoder finishes after a stop, and one that it finishes after a stop and a new start: neither is sent, and the new stream reads for itself; the last picture is left to the teardown | fails: a frame after the stop |
| S-1 | a REFRESH DEVICES whose read fails keeps the bindings and `loaded`, and still takes the new list of cameras | fails: no bindings |
| S-2 | a binding saved while a read is on its way is not overwritten; the page asks again | fails: overwritten |
| S-3 | an older read that answers late does not replace a newer one; the page asks again | fails: replaced |
| L-1 | START in Settings with the table closed: the first frame has the ids | fails: no ids |
| L-2 | a failed read: the error line and "frames sent: 0"; then the line goes, and "frames sent: 1" | fails: no line |
| L-3 (part B) | the table after a failed read, and after a read of an empty list | fails: the old sentence |
| L-4 | the indicator shows `CAMS:2` after the stream's read, with no table | fails: no label |

22 runs. On the base all 22 fail. H-6 and H-7 fail there at their first assertion: the page asks for no bindings, so the held answer is still `planned`. What they say about a late answer is shown by row 3 of section 6.

**Held answers.** Each is `planned` until the page asks for it, then `held`, then `answered`. The teardown stops the camera and unmounts first. Then it settles every one, also after a failed assertion, with a 500, which changes no bindings. Then it asserts that none is `held`. H-5 leaves its first answer to the teardown. The pictures that the encoder holds are treated alike: the teardown finishes every one and asserts that each is ready. H-10 leaves its last picture to it.

**TA-1.** New file `ui/src/hooks/__tests__/cameraBindings.bf1154.test.tsx`:

```tsx
/** BF-1154 (#2034 F432): a camera stream reads the bindings before its first upload, and sends no frame until it has them. The
 * hook, the stores and the components are real. `fetch` answers the routes below, and a request for anything else fails the
 * case. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import CameraLiveIndicator from '../../components/perception/CameraLiveIndicator';
import PerceptionLivePanel from '../../components/settings/sections/PerceptionLivePanel';
import { useCameraMultiplexerStore } from '../../store/useCameraMultiplexerStore';
import { useCameraStore } from '../../store/useCameraStore';
import { useSettingsStore, type ConfigSnapshot } from '../../store/useSettingsStore';
import { useSourceBindingsStore } from '../../store/useSourceBindingsStore';
import { _testReset, forceNextFrame, startCameraStream, stopCameraStream } from '../useCameraStream';

type Reply = () => Response | Promise<Response>;
type Bindings = Record<string, string>;

const CAMERAS = 'GET /api/perception/cameras';
const SOURCES = 'GET /api/perception/sources';
const ROSTER = 'GET /api/crew/roster';
const BIND = 'POST /api/perception/cameras/binding';
const FRAME = 'POST /api/perception/camera/frame';

const UNREAD = 'The camera bindings could not be read. No frame is sent until they are.';
const BOUND: Bindings = { 'yeo-1': 'cam-a', 'reed-1': '' };
const CHANGED: Bindings = { 'yeo-1': '', 'ezri-1': 'cam-b' };

/** An answer that waits until `settle` is called. */
interface HeldReply {
  state: 'planned' | 'held' | 'answered';
  reply: Reply;
  settle: (response: Response) => void;
}

/** A picture that the encoder was given. `finish` hands it over; without `holding` that happens at once. */
interface Picture {
  ready: boolean;
  finish: () => void;
}

/** The answers to the reads of the bindings, in order. */
let reads: Reply[] = [];
let heldReplies: HeldReply[] = [];
let requests: string[] = [];
let frames: FormData[] = [];
let unexpected: string[] = [];
let devices: MediaDeviceInfo[] = [];
let opened = 0;
let pictures: Picture[] = [];
let holding = false;

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), {
  status, headers: { 'Content-Type': 'application/json' },
});
const good = (bindings: Bindings): Reply => () => json({ bindings });
const failed: Reply = () => json({ detail: 'x' }, 500);

function answer(key: string, init?: RequestInit): Response | Promise<Response> {
  if (key === SOURCES) return json({ bindings: {} });
  if (key === ROSTER) return json({ crew: [] });
  if (key === BIND) return json({ ok: true });
  if (key === FRAME) {
    frames.push(init?.body as FormData);
    return json({ ok: true });
  }
  const reply = key === CAMERAS ? reads.shift() : undefined;
  if (reply) return reply();
  unexpected.push(key);
  throw new TypeError(`no reply planned for ${key}`);
}

/** As the browser does, a request rejects when its signal aborts. */
async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  requests.push(key);
  const aborted = new Promise<never>((_resolve, reject) => {
    init?.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')));
  });
  return Promise.race([answer(key, init), aborted]);
}

function hold(): HeldReply {
  let settle: (response: Response) => void = () => {};
  const response = new Promise<Response>((resolve) => { settle = resolve; });
  const held: HeldReply = {
    state: 'planned',
    reply: async () => {
      held.state = 'held';
      const value = await response;
      held.state = 'answered';
      return value;
    },
    settle,
  };
  heldReplies.push(held);
  return held;
}

function encode(done: BlobCallback): void {
  const picture: Picture = {
    ready: false,
    finish: () => {
      picture.ready = true;
      done(new Blob(['frame'], { type: 'image/jpeg' }));
    },
  };
  pictures.push(picture);
  if (!holding) picture.finish();
}

async function pass(ms = 0): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

const start = async (): Promise<void> => { await act(async () => { await startCameraStream(); }); };
const stop = async (): Promise<void> => { await act(async () => { await stopCameraStream(); }); };
const refresh = async (): Promise<void> => {
  await act(async () => { await useCameraMultiplexerStore.getState().refresh(); });
};

const sent = (): Array<FormDataEntryValue | null> => frames.map((form) => form.get('agent_ids'));
const camera = (deviceId: string): MediaDeviceInfo => (
  { kind: 'videoinput', deviceId, groupId: 'g', label: deviceId, toJSON: () => ({}) }
);

beforeEach(() => {
  vi.useFakeTimers();
  reads = [];
  heldReplies = [];
  requests = [];
  frames = [];
  unexpected = [];
  devices = [camera('cam-a')];
  opened = 0;
  pictures = [];
  holding = false;

  const track = { label: 'cam-a', stop: () => {}, getSettings: () => ({ deviceId: 'cam-a' }) };
  const stream = { getTracks: () => [track], getVideoTracks: () => [track] } as unknown as MediaStream;
  Object.defineProperty(navigator, 'mediaDevices', {
    configurable: true,
    value: {
      getUserMedia: async () => {
        opened += 1;
        return stream;
      },
      enumerateDevices: async () => devices,
    },
  });
  const real = document.createElement.bind(document);
  vi.spyOn(document, 'createElement').mockImplementation(((tag: string, options?: ElementCreationOptions) => {
    if (tag === 'video') return { videoWidth: 640, videoHeight: 480, play: async () => undefined } as unknown as HTMLVideoElement;
    if (tag === 'canvas') {
      return {
        getContext: () => ({ drawImage: () => undefined }),
        toBlob: encode,
      } as unknown as HTMLCanvasElement;
    }
    return real(tag, options);
  }) as typeof document.createElement);
  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible');
  useSettingsStore.setState({
    snapshot: {
      config: { perception: { enabled: true }, cognitive: { llm_base_url_vision: 'x', llm_model_vision: 'y' } },
    } as unknown as ConfigSnapshot,
  });
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(async () => {
  cleanup();
  _testReset();
  // Also after a failed assertion: no held answer or picture stays open. A failure changes no bindings, so nothing is asked again.
  for (const held of heldReplies) held.settle(failed() as Response);
  for (const picture of pictures) picture.finish();
  await pass();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
  Reflect.deleteProperty(navigator, 'mediaDevices');
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  useCameraMultiplexerStore.setState(useCameraMultiplexerStore.getInitialState(), true);
  useSourceBindingsStore.setState(useSourceBindingsStore.getInitialState(), true);
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  expect(unexpected).toEqual([]);
  expect(heldReplies.map((held) => held.state)).not.toContain('held');
  expect(pictures.map((picture) => picture.ready)).not.toContain(false);
});

describe('BF-1154: a stream reads the bindings before its first upload', () => {
  it('H-1 on a fresh page the first frame carries the bound member', async () => {
    reads = [good(BOUND)];
    await start();
    await pass(1000);
    expect(requests).toEqual([CAMERAS, FRAME]);
    expect(sent()).toEqual(['yeo-1']);

    await pass(1000);
    expect(requests).toEqual([CAMERAS, FRAME, FRAME]);
    expect(sent()).toEqual(['yeo-1', 'yeo-1']);
  });

  it('H-2 when nobody is bound, the frame goes without the field', async () => {
    reads = [good({ 'yeo-1': '' })];
    await start();
    await pass(1000);
    expect(requests).toEqual([CAMERAS, FRAME]);
    expect(sent()).toEqual([null]);
  });

  it('H-3 no frame goes while the read is on its way, and a second start shares the stream', async () => {
    const held = hold();
    reads = [held.reply];
    await start();
    forceNextFrame();
    await pass(1000);
    await pass(2000);
    await start();
    expect(requests).toEqual([CAMERAS]);
    expect(opened).toBe(1);

    held.settle(json({ bindings: BOUND }));
    await pass();
    expect(requests).toEqual([CAMERAS, FRAME]);
    expect(sent()).toEqual(['yeo-1']);
    expect(frames[0].get('force')).toBe('1');
  });

  it.each<{ name: string; reply: Reply }>([
    { name: 'a 500 with a list', reply: () => json({ bindings: {} }, 500) },
    { name: 'the network', reply: () => Promise.reject(new TypeError('network')) },
    { name: 'not JSON', reply: () => new Response('<html></html>', { status: 200 }) },
    { name: 'no bindings', reply: () => json({}) },
    { name: 'an array', reply: () => json({ bindings: [] }) },
  ])('H-4 [$name] a failed read sends no frame and says so, and the next tick reads again', async ({ reply }) => {
    reads = [reply, good(BOUND)];
    await start();
    await pass(1000);
    expect(requests).toEqual([CAMERAS]);
    expect(useCameraStore.getState().error).toBe(UNREAD);
    expect(useCameraStore.getState().active).toBe(true);

    await pass(1000);
    expect(requests).toEqual([CAMERAS, CAMERAS, FRAME]);
    expect(sent()).toEqual(['yeo-1']);
    expect(useCameraStore.getState().error).toBeNull();
  });

  it('H-5 a read that never answers is ended after ten seconds, and the page reads again', async () => {
    const first = hold();
    const second = hold();
    reads = [first.reply, second.reply];
    await start();
    await pass(1000);
    await pass(9500);
    expect(requests).toEqual([CAMERAS]);
    expect(useCameraStore.getState().error).toBeNull();

    await pass(1000);
    expect(useCameraStore.getState().error).toBe(UNREAD);
    await pass(1000);
    expect(requests).toEqual([CAMERAS, CAMERAS]);

    second.settle(json({ bindings: BOUND }));
    await pass();
    expect(requests).toEqual([CAMERAS, CAMERAS, FRAME]);
    expect(sent()).toEqual(['yeo-1']);
    expect(useCameraStore.getState().error).toBeNull();
  });

  it.each<{ name: string; reply: Reply }>([
    { name: 'answered', reply: good(BOUND) },
    { name: 'failed', reply: failed },
  ])('H-6 [$name] an answer after a stop sends nothing and says nothing', async ({ reply }) => {
    const held = hold();
    reads = [held.reply];
    await start();
    await pass(1000);
    await stop();
    held.settle(await reply());
    await pass(2000);
    expect(held.state).toBe('answered');
    expect(requests).toEqual([CAMERAS]);
    expect(useCameraStore.getState().error).toBeNull();
    expect(useCameraStore.getState().active).toBe(false);
  });

  it('H-7 the answer of a stopped stream does not count for the next one', async () => {
    const first = hold();
    reads = [first.reply, good(CHANGED)];
    await start();
    await pass(1000);
    await stop();
    await start();
    first.settle(json({ bindings: BOUND }));
    await pass();
    expect(first.state).toBe('answered');
    expect(requests).toEqual([CAMERAS]);

    await pass(1000);
    expect(requests).toEqual([CAMERAS, CAMERAS, FRAME]);
    expect(sent()).toEqual(['ezri-1']);
  });

  it('H-8 each stream reads the bindings again', async () => {
    reads = [good(BOUND), good(CHANGED)];
    await start();
    await pass(1000);
    await stop();
    await start();
    await pass(1000);
    expect(requests).toEqual([CAMERAS, FRAME, CAMERAS, FRAME]);
    expect(sent()).toEqual(['yeo-1', 'ezri-1']);
  });

  it('H-9 a new stream whose read fails sends nothing, also when earlier bindings are known', async () => {
    reads = [good(BOUND), failed];
    await start();
    await pass(1000);
    await stop();
    await start();
    await pass(1000);
    expect(requests).toEqual([CAMERAS, FRAME, CAMERAS]);
    expect(useCameraStore.getState().error).toBe(UNREAD);
  });

  it('H-10 a picture that is ready only after a stop is not sent, also not for the next stream', async () => {
    reads = [good(BOUND), good(CHANGED), good(CHANGED)];
    holding = true;
    await start();
    await pass(1000);
    expect(pictures).toHaveLength(1);
    await stop();
    pictures[0].finish();
    await pass();
    expect(sent()).toEqual([]);

    await start();
    await pass(1000);
    expect(pictures).toHaveLength(2);
    await stop();
    await start();
    pictures[1].finish();
    await pass();
    expect(requests).toEqual([CAMERAS, CAMERAS]);

    await pass(1000);
    expect(requests).toEqual([CAMERAS, CAMERAS, CAMERAS]);
    expect(pictures.map((picture) => picture.ready)).toEqual([true, true, false]);
  });
});

describe('BF-1154: what a read does to the known bindings', () => {
  it('S-1 a refresh that cannot read them keeps them, and takes the new list of cameras', async () => {
    reads = [good(BOUND), failed];
    await refresh();
    devices = [camera('cam-a'), camera('cam-b')];
    await refresh();
    const state = useCameraMultiplexerStore.getState();
    expect(requests).toEqual([CAMERAS, CAMERAS]);
    expect(state.bindings).toEqual(BOUND);
    expect(state.loaded).toBe(true);
    expect(state.devices.map((device) => device.deviceId)).toEqual(['cam-a', 'cam-b']);
  });

  it('S-2 a binding that is saved while a read is on its way stays', async () => {
    const held = hold();
    const after: Bindings = { ...BOUND, 'ezri-1': 'cam-b' };
    reads = [good(BOUND), held.reply, good(after)];
    await refresh();
    void useCameraMultiplexerStore.getState().refresh();
    await pass();
    await act(async () => { await useCameraMultiplexerStore.getState().bindAgent('ezri-1', 'cam-b'); });
    held.settle(json({ bindings: BOUND }));
    await pass();
    expect(held.state).toBe('answered');
    expect(useCameraMultiplexerStore.getState().bindings).toEqual(after);
    expect(requests).toEqual([CAMERAS, CAMERAS, BIND, CAMERAS]);
  });

  it('S-3 an older read that answers late does not replace a newer one', async () => {
    const first = hold();
    reads = [first.reply, good(CHANGED), good(CHANGED)];
    void useCameraMultiplexerStore.getState().refresh();
    await pass();
    await refresh();
    expect(useCameraMultiplexerStore.getState().bindings).toEqual(CHANGED);

    first.settle(json({ bindings: BOUND }));
    await pass();
    expect(first.state).toBe('answered');
    expect(useCameraMultiplexerStore.getState().bindings).toEqual(CHANGED);
    expect(requests).toEqual([CAMERAS, CAMERAS, CAMERAS]);
  });
});

describe('BF-1154: what the Captain sees', () => {
  it('L-1 START with the bindings table closed: the first frame carries the bound member', async () => {
    reads = [good(BOUND)];
    render(<PerceptionLivePanel />);
    fireEvent.click(screen.getByTestId('perception-camera-toggle'));
    await pass();
    await pass(1000);
    expect(screen.queryByTestId('perception-camera-bindings-table')).toBeNull();
    expect(requests).toEqual([CAMERAS, FRAME]);
    expect(sent()).toEqual(['yeo-1']);
  });

  it('L-2 a failed read shows under the camera, and goes with the next good one', async () => {
    reads = [failed, good(BOUND)];
    render(<PerceptionLivePanel />);
    fireEvent.click(screen.getByTestId('perception-camera-toggle'));
    await pass();
    await pass(1000);
    expect(screen.queryByTestId('perception-camera-error')?.textContent).toBe(UNREAD);
    expect(screen.queryByText('frames sent: 0')).not.toBeNull();

    await pass(1000);
    expect(screen.queryByTestId('perception-camera-error')).toBeNull();
    expect(screen.queryByText('frames sent: 1')).not.toBeNull();
  });

  it('L-3 the table says that nobody is configured only after a read', async () => {
    reads = [failed, good({})];
    render(<PerceptionLivePanel />);
    fireEvent.click(screen.getByTestId('perception-camera-bindings-toggle'));
    await pass();
    expect(screen.getByTestId('perception-camera-bindings-empty').textContent).toBe('The camera bindings have not been read.');

    fireEvent.click(screen.getByTestId('perception-camera-bindings-refresh'));
    await pass();
    expect(screen.getByTestId('perception-camera-bindings-empty').textContent).toBe('No crew agents configured for camera binding.');
  });

  it('L-4 the indicator counts the bound cameras once the stream has read them', async () => {
    reads = [good({ 'yeo-1': 'cam-a', 'ezri-1': 'cam-b' })];
    render(<CameraLiveIndicator />);
    await start();
    expect(screen.queryByTestId('perception-cams-label')).toBeNull();
    await pass(1000);
    expect(screen.queryByTestId('perception-cams-label')?.textContent).toBe('CAMS:2');
  });
});
```

`GET /api/crew/roster` is BF-1153's read when the table opens. On a tree without BF-1153 it is not asked for.

## 5. Enumeration

Searches over `ui/src` and `ui/e2e`:

| Changed | Consumers |
|---|---|
| `refresh` | PL:54, called at 69 and 375; `useCameraMultiplexerStore.test.ts`. It still resolves and never rejects |
| `loaded` of this store | no production reader before PB-1. `useCameraMultiplexerStore.test.ts:41` expects it after a good read, and four test files set it |
| `bindings` | read by PL:52, CI:64 and UC:104; written by a read and by `bindAgent`, which `clearAgent` uses |
| `readBindings` | new: UC and `refresh` |
| the first tick of a stream | the starts at PL:152, `ProfileChatTab.tsx:1566` and `MeetingView.tsx:318`. The callers of `stopCameraStream` are unchanged |
| `error` of the camera store | written only in UC (190, 242, 260) and by its `reset`; read only by PL:42 |

- **Unit suites with the real hook.** `useCameraStream.bf933.test.ts` lets ticks run and counts every `fetch`: changed by TE-1 to TE-3. `useCameraStream.test.ts` stops each stream at once under real timers, so no tick runs. BF-1153's `PerceptionLivePanel.bindingNotes` starts a camera and answers `GET /api/perception/cameras` as often as it is asked; its B-6 expects one frame with both ids one second after the start, which holds. BF-1153's `CompactApp.camera` starts a camera under real timers and lists only the hearing route. A case that lasts until the first tick, one second after the start (UC:293-296), would ask for the bindings, and its teardown fails on a request without a route: changed by TD-1 to TD-3. The encoders in the doubles of `useCameraStream.bf933` and `bindingNotes` answer at once, so UC-6 drops nothing there. The other files that name the hook in a mock replace it.
- **Suites that open the table:** `cameraBindings`, `sourceBindings`, `SettingsFields.ad1312s3` and BF-1153's `bindingNotes`. An answer without a list of bindings emptied the store before; now the seeded bindings stay. No assertion there depends on it, by reading.
- **e2e.** No spec names `/api/perception/cameras`, `/api/perception/sources`, `camera/frame` or `startCameraStream`, and none presses a camera button (searches `camera-toggle` and `video call`). The page asks for the bindings only from a running stream or from the table, so no handler of a spec sees a new request.
- **`?raw` guards.** `ProfileChatTab.threadTranscript.test.tsx:605` reads the start of the call's camera, which stays. None reads UC or MS.

## 6. Mutation table

19 rows. Each `old` is one line or a part of one. It occurs once in its file on the final tree, also without its leading and trailing spaces. "(none)" removes it. A case named without a bracket means every run of that case. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | UC | `if (!_bindingsRead && !(await _readBindings(epoch))) return;` | `if (!_bindingsRead) await _readBindings(epoch);` | H-4, H-9, L-2 |
| 2 | UC | `!(await _readBindings(epoch))) return;` | `!(await _readBindings(epoch)) && !useCameraMultiplexerStore.getState().loaded) return;` | H-9 |
| 3 | UC | `if (epoch !== _epoch) return false;` | (none) | H-6 [failed], H-7 |
| 4 | UC | `_bindingsRead = false; // the next stream` | `// the next stream` | H-8, H-9 |
| 5 | UC | `else if (camera.error === BINDINGS_UNREAD) camera.setError(null);` | (none) | H-4, L-2 |
| 6 | UC | `camera.setError(BINDINGS_UNREAD);` | `camera.setError(null);` | H-4, H-5, L-2 |
| 7 | UC | `readBindings(controller.signal)` | `readBindings()` | H-5 |
| 8 | MS | `if (!resp.ok) return false;` | (none) | H-4 [a 500 with a list] |
| 9 | MS | ` \|\| Array.isArray(raw)` | (none) | H-4 [an array] |
| 10 | MS | `if (before !== _changes) return get().readBindings(signal);` | (none) | S-2, S-3 |
| 11 | MS | `_changes += 1; // a read that is on its way` | `// a read that is on its way` | S-2 |
| 12 | MS | `_changes += 1; // an older read that is on its way` | `// an older read that is on its way` | S-3 |
| 13 | MS | `set({ bindings: next, loaded: true });` | `set({ bindings: next });` | S-1 |
| 14 | MS | `return false; // no answer` | `return true; // no answer` | H-4 [the network], H-4 [not JSON], H-5 |
| 15 | MS | `return true;` | `return Object.values(next).some(Boolean);` | H-2 |
| 16 | MS | `get().readBindings(),` | `Promise.resolve(true),` | S-1, S-2 |
| 17 | MS | `set({ devices });` | `set({ devices: [] });` | S-1 |
| 18 | UC | `if (!blob \|\| epoch !== _epoch) return;` | `if (!blob) return;` | H-10 |
| 19 | PL | `{bindingsRead` | `{true` | L-3 |

- In rows 9 and 18 the two characters `\|\|` stand for the operator "or"; the backslashes belong to this table.
- Row 4: the comment in `old` tells the reset from the declaration.
- The clearing of the read's time limit has no row: without it the timer ends a request that is over, which changes nothing.
- The skip of a value that is not a string is the base's and has no row.

The campaign runs once, on the reviewed tree. Its baseline is TA, 22 runs. Record the base tree and the sha256 of UC, MS and PL.

## 7. Milestones

One Builder delegation, about 15 tool calls; stop and report at 40. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free: no gate of either lane runs, and the other lane has not asked for a quiet host.

**Before M1,** the orchestrator:

1. **Re-anchors.** The base is `origin/main` after BF-1153 has merged. Run `git diff --stat c4fd2a73d origin/main --` over UC, MS, TE, RP, CO, `ui/src/components/profile/ProfileChatTab.tsx` and `ui/src/components/profile/MeetingView.tsx`. Empty: go on. For PL and CI the only expected hunks are those of BF-1153, and TD must be the file that BF-1153 creates. Any other hunk goes to the Architect. Repeat the searches of section 5 and of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of each file that the blocks produce.
3. **Runs the page of section 12 on the base.**
4. **Applies all blocks** in a scratch tree and runs `npx tsc -b` (tests included, `strict`), the red table (M1) and the green table (M2). On the green tree it also runs H-5 once without the teardown's `for` line of the held answers, and H-10 once without its `for` line of the pictures: each must fail. In a scratch copy of TD it lets C-1 wait 1.5 s inside `act` after `startCamera()`: the case must pass, and must fail when the route of TD-3 is taken out. A type message or a count that differs goes to the Architect before the Builder starts.
5. **Measures the base counts** and the `not wrapped in act` lines of each file of Run B, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B1 (3) | `useCameraStream.bf933` and `useCameraStream` in `ui/src/hooks/__tests__/`; `ui/src/store/__tests__/useCameraMultiplexerStore` |
| B2 (5) | in `ui/src/components/settings/sections/__tests__/`: `PerceptionLivePanel.cameraBindings`, `PerceptionLivePanel.modeSection`, `PerceptionLivePanel.bindingNotes.bf1153`; `ui/src/__tests__/PerceptionLivePanel.sourceBindings`; `ui/src/components/settings/__tests__/SettingsFields.ad1312s3` |
| B3 (3) | `CameraLiveIndicator` and `CameraLiveIndicator.perAgent` in `ui/src/components/perception/__tests__/`; `ui/src/__tests__/CompactApp.camera.bf1153` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** I counted only the lines that begin an `it` in each file. A table case counts once there, so these are lower bounds:

| Run | On the base | After M2 |
|---|---|---|
| A | new file | 22 |
| B1 | 22, 3, 2 | as measured on the base |
| B2 | 4, 3, 12 (BF-1153's own figure), 4, 10 | as measured on the base |
| B3 | 7, 3, 4 (BF-1153's own figure) | as measured on the base |

Count the act lines by the `stderr | <file>` headers of `--reporter=verbose`. TA is expected to read 0. B1 and B3 must equal their measured base counts. In B2 the files that open the table without waiting for its reads may read at most one line more for each time a case opens it, because the table now reads one more value of the store. Record the counts; a larger rise goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TE-1 to TE-3, TD-1 to TD-3 and TA-1 on the base; Runs A, B1 and B3 | A 22 run, 22 fail; B1 and B3 as on the base, 0 failed |
| M2 | all other blocks; Runs A and B1 to B3 | A 22, B1 to B3 as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the page's rows on the candidate | exit 0; section 12's counts; 19 rows killed; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The vessel: its routes, its rule for a frame without a binding, the source filter, the members of a call.
- The rate of the capture ticks, the picture's size, the handling of 429, 503 and 413, a start, a stop and their epoch.
- What a frame carries once the bindings are read, and FORCE DESCRIBE.
- The screen stream and the share of a screen with one member.
- BF-1153's production blocks, its texts under a bound member, and the assertions of its tests.
- What `bindAgent` and `clearAgent` send.

## 9. Follow-ups (not here)

All by reading. Search for duplicates before filing.

**Closed by this change,** after the merge: F432 on #2034.

**New row for #2034:**

- **The camera's errors show only in Settings** (P3, ordinary reach). A video call whose camera the browser refuses says nothing about it: the text goes to the camera store's `error`, which only PL reads. The text of rule 4 has the same limit. A server's 503 shows nowhere: the page sets its text, and the stop clears it at once (UC:190-191, 299-302; `ui/src/store/useCameraStore.ts:145`). The repair shows that field where the call's camera button and the indicator are, and keeps the text of a refusal after the stop.

**For the main lane (vessel, P3):**

- **`GET /api/perception/cameras` answers 200 with a part of the list** when its enumeration raises (RP:676-689). The page then takes a bound member for unbound. Wanted: an error status, which the page now handles.
- **The preview's FORCE DESCRIBE counts as an explicit share when a camera is bound** (RP:174-181, 269-271). The vessel tells the two apart by `force` together with `agent_ids`, and an ordinary bound frame now carries the ids. The first accepted forced frame of a session attempts an anchor episode with the trigger `captain_explicit_share` (RP:87-127); with explicit shares switched off the frame is refused with 503 and the page stops the camera; and in a call a member who is not bound does not get that frame. Wanted: a separate field for an explicit share.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. For every start of the camera, no `POST /api/perception/camera/frame` with the camera's picture leaves before a read of the bindings has succeeded for that stream. A picture that is ready only after a stop is not sent.
2. After a failed, late or malformed answer the loop stays alive and reads again. No path leaves the in-flight guard set or a promise unobserved.
3. An answer that arrives after a stop changes neither the error, nor the flag, nor the guard of a later stream. It may update the bindings store.
4. `readBindings` never rejects. It asks again at once when the bindings changed while its request was on its way. The repeats end when the requests settle and such changes cease. All repeats of a camera's read share one limit of 10 s; the `refresh()` of Settings passes no signal, so its reads have no such limit.
5. No failed read changes the bindings. A saved binding is not overwritten by an answer that was on its way when it was saved.
6. A list without a binding gives the same upload as on the base.
7. The text of rule 4 replaces no other error and stays only while no read has succeeded.
8. The new setup of `useCameraStream.bf933.test.ts` changes no assertion, and each of its cases still tests the capture loop. The new setup of `CompactApp.camera.bf1153.test.tsx` changes no assertion either.
9. The comments, the Limits and the texts of sections 11 and 12 say what the code does. None says that a frame reaches only the bound members without the qualification for calls and forced descriptions.

## 11. Tracking

- **Number:** BF-1154, claimed on #2173 (`8166464228`). The Architect found no other use in the commit subjects of all refs, `prompts/`, `src/`, `docs/` and `ui/` on 2026-12-28. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1154 -- the camera's bindings are read before its first upload (<date>, #2034 F432)
- **The rule.** Each camera stream reads the bindings before its first upload and sends no frame until a read has succeeded. After a failed read it asks again at a later tick, and Settings says so. Frames without a binding would make every member with ambient vision a candidate, against what the Captain set. The read and the upload go to the same vessel with the same scope, so a vessel outage or a missing token stops both; a failure of the bindings route alone can withhold frames indefinitely. A picture that is ready only after a stop is dropped, because its upload would carry a later stream's session.
- **What an answer may change.** A failed read changes no known binding. An answer that was on its way while the bindings changed is asked for again.
- **What it means for delivery.** A saved binding now holds from the first frame. It still names candidates: ambient vision and the source filter decide. The vessel adds the members of a live call to a frame that is not forced and comes from the camera alone, when it can read the calls. Its own forced describe goes without the binding (BF-1026 slice 2). The preview's FORCE DESCRIBE goes with the binding and so counts as an explicit share: its candidates are the bound members only, and when explicit shares are switched off it is refused with 503, which stops the camera. When the read shows no binding, the vessel's rule for an unbound frame applies, as before.
- **Rejected.** A read when the app mounts, because a page that stays open would keep old bindings, and a periodic read.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers.
  - Heading: `**BF-1154 (<date>), #2034 -- the camera's bindings are read before its first upload.**`
  - The ledger reads a status word in the first 120 characters of a heading (`scripts/gen_ad_ledger.py:137-150`). Neither heading holds one, by reading; the orchestrator runs the word search on both before the commit.
  - Remaining: the three rows of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request, one gate, anchored on #2034. Title: `HXI: a camera reads its bindings before the first frame is sent`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1154: the camera's bindings are read before its first upload (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1154 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - **This changes who receives camera frames.** Until now a saved camera binding had no effect after a page load until SOURCE BINDINGS was opened in Settings, and every member with ambient vision could receive the frames. Now the binding holds from the first frame.
  - Bindings that were saved earlier take effect too. It is worth opening Settings, Perception, SOURCE BINDINGS once to check them. If none of the bound members has ambient vision, an uploaded frame has no candidate unless a live call adds one.
  - In a live call the vessel adds the call's members to a frame that is not forced and comes from the camera alone, when it can read the calls. A chat message can make it describe the latest frame without the binding. Both are as before.
  - FORCE DESCRIBE in the preview carries the binding too, now without SOURCE BINDINGS having been opened. The vessel takes such a frame for an explicit share: its candidates are the bound members only, also in a call. When explicit shares are switched off, it refuses the frame with 503, and the camera stops.
  - When the bindings cannot be read, no camera frame is sent until they are, and Settings says so under the camera. A failed REFRESH DEVICES no longer empties the bindings.
  - The camera indicator can show `CAMS:N` without the table having been opened, when two or more cameras are bound.
  - A picture that is still being encoded when the camera stops is no longer sent.
- `npx tsc -b`, and the whole UI suite on the candidate. The base is BF-1153's merged tree; its calculated figure is 611 files, 7,523 passed, 1 skipped, and it is measured before the build:

  | Parts that land | Files | Passed | Skipped |
  |---|---|---|---|
  | A and B | **612** | **7,545** | 1 |
  | A | 612 | 7,544 | 1 |

  If the measured base differs, add 1 file and 22 (or 21) passed to it.

**The page.** A lab file outside the repository, on the harness of the BF-1153 probe: the app from the Vite dev server, a real mouse, every request listed, an unlisted one denied and reported. It uses that probe's copy of the isolation helper, which lets the browser's fake camera through, and its two Chromium switches and the permission `camera`.

- **GETs to answer, every row:** those of BF-1153's row P-2 with their bodies. `/api/perception/cameras` answers from a list of answers, one for each request. `/api/perception/sources` and `/api/crew/roster` belong to the table, and no row opens it, so they are listed but not expected. The first run on the base names any request that is still missing.
- **POST to answer:** `/api/perception/camera/frame` with `{"ok": true}`. The probe keeps each body as bytes and reads the form field `agent_ids` from it.
- **Premises of every row, asserted before its verdict:** the page was loaded afresh; the table SOURCE BINDINGS was not opened; the live track's label names the fake device (`/fake/i`); the camera store is active; at least one `POST /api/perception/camera/frame` reached its stub before the row ended.

| Row | Do | On the base | On the candidate |
|---|---|---|---|
| P-1 | 1280 x 800, Settings, Perception, press START. The answer binds one of two members | no request for the bindings; the first frame has no `agent_ids` | one request for the bindings before the first frame; the first frame's `agent_ids` is the bound member's id and nothing else |
| P-2 | the same, with a 500 for the first two reads and the binding after that | the first frame has no `agent_ids`; no error line | after the first read the error line is in view and no frame was sent; after the third read the line is gone, and the first frame carries the id |
| P-3 | the same as P-1, with an answer that binds nobody | the first frame has no `agent_ids` | one request for the bindings before the first frame, which has no `agent_ids` |

"In view" means, after scrolling the element into view, that its box lies inside the window and that `document.elementFromPoint` at its centre gives the element or a child of it.

**The result table.** The first line that fits a run decides it. The base rows run before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a premise fails, or an unlisted request was denied | the page is wrong. Repair it and run the row again |
| 2 | a row on the base differs from its column | stop. The premise goes back to the Architect |
| 3 | a row on the candidate differs from its column | stop. The finding goes to the Architect |
| 4 | the row reads as its column says | go on |

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel:

1. In Settings, Perception, SOURCE BINDINGS, bind the camera to one member with ambient vision and clear the others. End every live call. Reload the page and do not open that table. Open the browser's network list, and press START in Settings, Perception. Start no call and send no chat message while the camera runs.
2. In the network list, `GET /api/perception/cameras` comes before the first `POST /api/perception/camera/frame`, and that POST's `agent_ids` is the member's id. Note its `session_id`.
3. After a description has come, open `/api/perception/recent?limit=16` on the vessel's address and look only at the observations with that `session_id`: they are expected to name that member. This is a bounded sample, not a proof that nobody else got a frame. The list is capped and shared by all members' memories (RP:280-321), and a chat message, also the greeting that opens a call, can make the vessel describe the latest frame without the binding (`src/probos/routers/agents.py:3627-3635`; CO:1080-1090).

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 19 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. The page's rows end on "go on" in section 12's result table.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.**
- AD-742c-6 made the bindings store and the `agent_ids` field. Its prompt has the frames computed from "the binding map" and names only REFRESH DEVICES as the caller of `refresh`. Nothing loaded the map for a stream.
- BF-933 gave the loop its epoch and its in-flight guard. The read stands inside both, so it needs no lock of its own.
- BF-1026 slice 2 (#1960) adds the members of a live call to the binding, "whatever a stale device binding says". It does so for a frame that is not forced and comes from the camera alone, when the calls can be read. Such a frame keeps the member in a call as a candidate when a binding starts to work; a forced one does not. It also chose that the vessel's forced describe goes without the binding.
- BF-1151 set the rule that the words for an empty list appear only after a read. Part B follows it.
- BF-1153 recommended this change as the next one and kept the bindings out of its own reads for that reason.

**External.** Not searched: the change is ProbOS's own wiring between a store and a loop.

**Blind spots that the row does not name**

- A failed REFRESH DEVICES emptied the bindings of a running stream. Rule 7 ends that.
- `loaded` was there already and was also set by a failed read.
- Old bindings wake up, a binding to members without ambient vision gives an uploaded frame no candidate outside a live call, and a forced frame becomes an explicit share. All three are in the pull request's text; the third is also a row for the main lane.
- A picture that was being encoded at a stop could go out under the next stream's session. UC-6 ends that.
- With two or more bound cameras the indicator gets a label that the Captain may not have seen.
- Considered, deferred: open the camera that is bound. BF-1153 has a row for it.

## 15. Verified Against Codebase (2026-12-28, tree `c4fd2a73d`)

| Claim | Line |
|---|---|
| `bindings = useCameraMultiplexerStore.getState().bindings ?? {}` | UC:104 |
| `if (_activeDeviceId === null \|\| deviceId === _activeDeviceId)` | UC:112 |
| `if (_uploading \|\| Date.now() < _resumeAtMs) return;` | UC:132 |
| `if (agentIds) { form.append('agent_ids', agentIds); }` | UC:177-179 |
| `const FRAME_UPLOAD_TIMEOUT_MS = 10_000;` | UC:39 |
| each stop goes through `_stopTracks`, which bumps the epoch and releases the guard | UC:69-91, 299-307 |
| `if (!resp.ok) return {};` and `set({ bindings, devices, loaded: true })` | MS:38, 57 |
| the empty sentence depends only on the number of bindings | PL:392-399 |
| the camera's error line | PL:735-742 |
| the frame route and the bindings route both depend on `require_crew_scope`. It passes every caller only when the credential store is not locked and no crew-scope token resolves from the keyring or the config | RP:134, 663; `src/probos/routers/auth.py:52-56`; `src/probos/credential_store.py:501-521` |
| the bindings route does not ask whether perception is enabled | RP:663-689 |
| `bound_agent_ids` goes on only when it is not empty | RP:237-238 |
| an absent or empty value is no restriction | CO:58-66 |
| bound: `admitted = _bound`, with `call_members` for a frame that is not forced and comes from the camera alone, when the calls could be read; unbound: all observers | CO:853-854, 871-879, 1419-1431 |
| the forced describe of the vessel builds its message without the binding | CO:1080-1090 |
| `force` with `agent_ids` is an explicit share, 503 when switched off; the switch is on by default | RP:174-181; `src/probos/config.py:2236` |
| `CAMS:N` shows from two different bound cameras on | CI:64-70, 309-325 |
| `strict`, tests included | `ui/tsconfig.json:14, 21` |
| the route helper records a request without a route, and the teardown fails on it | `ui/src/__tests__/helpers/ad1378Routes.ts:131-135, 168-172` |
| Compact's camera test starts the real camera and lists only the hearing route | TD:53, 65 (BF-1153's final file) |

**The row's premises.** F432 holds as written. "Only the members the Captain bound" needs two additions: the bound members are candidates, and a live call's members are candidates too, under the conditions that section 1 names.

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| nothing else loads the bindings | `useCameraMultiplexerStore`, `refreshBindings`, `perception/cameras` over `ui/src` | MS (the store), PL:52-56, 69, 375, CI:64, UC:104; the rest are tests |
| no start of the camera names a device | `startCameraStream` over `ui/src` | PL:152 (`fps` only), `ProfileChatTab.tsx:1566`, `MeetingView.tsx:318`; the rest are the hook, imports, stops and tests |
| no production code reads this store's `loaded` | `\.loaded\b` over `ui/src` | the settings store, the transcript, the speech models and the work items; for this store only its test |
| no other code writes the camera store's `error` | `useCameraStore` over `ui/src`, without tests | UC:190, 242, 260, and `reset` at 301, 306 |
| no e2e spec sees the new request | `/api/perception/(cameras\|sources)`, `camera/frame`, `startCameraStream`, `camera-toggle`, `video call` over `ui/e2e` | 0 |
| the vessel does not act on a stored binding | `/cameras`, `camera_binding`, `agent_devices` and `bound_agent_ids` over `src/probos` | the two routes that read and store it; `bound_agent_ids` comes only from the upload. BF-1153's search for `camera_device_id` agrees |
| the new names are free | `BF-1154`, `bf1154`, `readBindings`, `_bindingsRead` over `ui/src`, `ui/e2e`, `src`, `prompts`, `docs`, `DECISIONS.md`, `PROGRESS.md` | 0 |
| the anchor of the DECISIONS block occurs once | `grep -c` for the heading | 1 |

Not run for this prompt: any test, build, type check, block checker or page. The counts of Run B, the red and green tables, the background GETs of the page and the mutation killers are by reading.

## Build notes

Built on 2026-12-29 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f173` on the branch `fix/bf-1154-a-saved-camera-binding-holds-from-the-first-frame-20261229`, cut from `be999534d`: the head of BF-1153 as merged by #2304 (merge commit `e22afdef1`: merged 2026-12-29 08:13:05Z by GitHub's record, committed 08:13:04Z; its `ui` tree `2ba22b04ccdc695fe53fb34c51858d3b36f9ba0d` is the tree of `origin/main`) plus the contracts of this batch, BF-1154, BF-1155 and BF-1156. One change for #2034 (F432): **BF-1154**: the camera's bindings are read before its first upload. UI and documents only; no new AD number. The number BF-1154 was claimed on #2173 (`8166464228`). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1154-the-cameras-bindings-are-read-before-its-first-upload.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-28 and revised by him once, after contract review round 1 (12 findings: 3 P2 and 9 P3; `Size findings` 0). Contract review round 2 found one P4 (two line coordinates of TD that BF-1153's final revision had moved); the orchestrator applied the reviewer's own replacements (revision 2, 2026-12-29), with no third round. It was committed before the code, as `10d756d63` (07:51Z). The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1154: the camera's bindings are read before its first upload.** A camera binding that the Captain saved did not hold from the first frame when Settings, Perception, SOURCE BINDINGS had not been opened since the page was loaded: the page's bindings were still empty, so the first frames went without `agent_ids` and every member with ambient vision was a candidate. Now each camera stream reads the bindings (`GET /api/perception/cameras`) before its first upload and sends no frame until a read has succeeded; after a failed read it asks again at a later tick, and Settings says so under the camera ("The camera bindings could not be read. No frame is sent until they are."). The read ends with the upload's time limit; an answer that comes after a stop is dropped by the stream's epoch, and a picture that is ready only after a stop is not sent. The bindings store gets `readBindings`, which never rejects: a failed read changes no binding, an answer that was on its way while a binding was saved does not replace it, and it asks again at once when the bindings changed meanwhile. A failed REFRESH DEVICES no longer empties the bindings. Part B distinguishes unread bindings from an empty bindings list in the table. The preview's FORCE DESCRIBE goes with the binding.
- **The files.** Production (3): `ui/src/hooks/useCameraStream.ts` (25 insertions and 1 deletion), `ui/src/store/useCameraMultiplexerStore.ts` (29 and 16) and `ui/src/components/settings/sections/PerceptionLivePanel.tsx` (4 and 1). Tests: 1 new file, `ui/src/hooks/__tests__/cameraBindings.bf1154.test.tsx` (TA-1, 445 lines, 22 runs), and two existing setups changed so that they answer the new read, `useCameraStream.bf933.test.ts` (4 and 0) and `CompactApp.camera.bf1153.test.tsx` (7 and 1); none retired. Six paths in all, 514 insertions and 19 deletions (the commit `02bba8e4d`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/` or `ui/dist` changes.
- **Commits.** The contract `10d756d63` (07:51Z, on the batch branch with the contracts of BF-1155 and BF-1156, one commit each); commit 1, the code, `02bba8e4dc130e284fe9dc2e907c101824d8040d` (10:29Z; the six `ui/` paths; tree `77fb109022aed4a30d1665d9d7e0ac165122d4f4`, `ui` tree `9ee6ec6eb3a5af50d4cd8350e75a8b2f2c2981b7`), merged into the batch branch as `a39d97f54` (10:32Z). The documents are committed later, on the batch branch.
- **The files equal the Architect's emitted files by sha256.** The Builder was a fresh `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly (08:20Z to 08:36Z, file edits only, no test run in its brief; the Builders of BF-1155 and BF-1156 ran beside it). The orchestrator checked the six files against the block checker's `oracle-r2` (6 of 6 SHA-256 equal; +514 and -19 staged; tree `77fb109022aed4a30d1665d9d7e0ac165122d4f4`), and the commit is that tree.
- **Not changed,** as the contract's section 8 lists: the vessel (its routes, its rule for a frame without a binding, the source filter, the members of a call); the rate of the capture ticks, the picture's size, the handling of 429, 503 and 413, a start, a stop and their epoch; what a frame carries once the bindings are read, and FORCE DESCRIBE; the screen stream; BF-1153's production blocks and the assertions of its tests; what `bindAgent` and `clearAgent` send.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap, a start at a commit charge of 78% or less). Run definitions: **A** = the new file `cameraBindings.bf1154.test.tsx`; **B1** = `useCameraStream.bf933` and `useCameraStream` in `ui/src/hooks/__tests__/` and `useCameraMultiplexerStore` in `ui/src/store/__tests__/`; **B2** = `PerceptionLivePanel.cameraBindings`, `PerceptionLivePanel.modeSection` and `PerceptionLivePanel.bindingNotes.bf1153` in `ui/src/components/settings/sections/__tests__/`, `PerceptionLivePanel.sourceBindings` in `ui/src/__tests__/` and `SettingsFields.ad1312s3` in `ui/src/components/settings/__tests__/`; **B3** = `CameraLiveIndicator` and `CameraLiveIndicator.perAgent` in `ui/src/components/perception/__tests__/` and `CompactApp.camera.bf1153` in `ui/src/__tests__/`. **The base** is the batch tree at `be999534d` (`ui` tree `2ba22b04ccdc`; 09:52Z to 09:53Z): B1 27, B2 33 and B3 14 passed.

| Step | Result |
|---|---|
| The red table (a scratch tree at `be999534d` with the stage-1 blocks, the test file and the two changed setups, over the base's code; 09:59Z) | **A: 22 run, 22 failed**; B1 27 and B3 14 passed, as on the base |
| `npx tsc -b` in the work tree (the staged candidate, 09:44Z) | exit 0 (21.0 s, peak 1,463 MB) |
| Green on the candidate (the work tree, 09:46Z to 09:47Z) | **A 22 passed** (3.5 s, peak 350 MB; no `stderr` header); B1 27, B2 33 and B3 14 passed: each file's passed, failed and skipped counts equal the base's |
| Console lines, both logs read (`tools\compare_runs.py`, base and candidate, the same files) | the `stderr` headers are equal in every file of B1, B2 and B3 (B2: 8 on each side, in `PerceptionLivePanel.sourceBindings` 5, `cameraBindings` 2 and `modeSection` 1); the `not wrapped in act` lines of B2 are 12 on the candidate and 13 on the base (`sourceBindings` 7 and 9, `cameraBindings` 4 and 3): a rise of one line in a file that opens the table, which the contract's section 7 allows; no failed or skipped case in any file |

### Campaign of record

The mutation campaign is the 19 rows of the contract's section 6 over a baseline of 22 runs (the new file). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap, a start at a commit charge of 78% or less) in the work tree whose six files equal `oracle-r2` (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change that the cases its cell names are to kill. Its cases file comes from the verbose log of the orchestrator's own Run A on that tree (22 cases, equal to the cases derived from the source by reading). A dry run, which executed nothing, read the 19 rows, found each `old` text once in its file, found each named case with runs and its title in its test file, and passed the hash checks. **10:02:18Z to 10:05:20Z (3 minutes), 2026-12-29: the baseline passed 22 of 22; every one of the 19 rows failed the cases its cell names and no named case passed; there were 0 restore failures.** The record is `campaign-bf1154.json` in the lane's files; the base tree is `be999534d`.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE | none (baseline) | none | 22 passed (22) | none |
| 1 | `ui/src/hooks/useCameraStream.ts` | H-4, H-9, L-2 | 9 failed, 13 passed (22) | **H-4**, H-5, H-7, **H-9**, **L-2** |
| 2 | `ui/src/hooks/useCameraStream.ts` | H-9 | 2 failed, 20 passed (22) | H-7, **H-9** |
| 3 | `ui/src/hooks/useCameraStream.ts` | H-6 [failed], H-7 | 2 failed, 20 passed (22) | **H-6**, **H-7** |
| 4 | `ui/src/hooks/useCameraStream.ts` | H-8, H-9 | 17 failed, 5 passed (22) | H-2, H-3, H-4, H-5, H-6, H-7, **H-8**, **H-9**, H-10, L-1, L-2, L-4 |
| 5 | `ui/src/hooks/useCameraStream.ts` | H-4, L-2 | 7 failed, 15 passed (22) | **H-4**, H-5, **L-2** |
| 6 | `ui/src/hooks/useCameraStream.ts` | H-4, H-5, L-2 | 8 failed, 14 passed (22) | **H-4**, **H-5**, H-9, **L-2** |
| 7 | `ui/src/hooks/useCameraStream.ts` | H-5 | 1 failed, 21 passed (22) | **H-5** |
| 8 | `ui/src/store/useCameraMultiplexerStore.ts` | H-4 [a 500 with a list] | 1 failed, 21 passed (22) | **H-4** |
| 9 | `ui/src/store/useCameraMultiplexerStore.ts` | H-4 [an array] | 1 failed, 21 passed (22) | **H-4** |
| 10 | `ui/src/store/useCameraMultiplexerStore.ts` | S-2, S-3 | 2 failed, 20 passed (22) | **S-2**, **S-3** |
| 11 | `ui/src/store/useCameraMultiplexerStore.ts` | S-2 | 1 failed, 21 passed (22) | **S-2** |
| 12 | `ui/src/store/useCameraMultiplexerStore.ts` | S-3 | 1 failed, 21 passed (22) | **S-3** |
| 13 | `ui/src/store/useCameraMultiplexerStore.ts` | S-1 | 2 failed, 20 passed (22) | L-3, **S-1** |
| 14 | `ui/src/store/useCameraMultiplexerStore.ts` | H-4 [the network], H-4 [not JSON], H-5 | 3 failed, 19 passed (22) | **H-4**, **H-5** |
| 15 | `ui/src/store/useCameraMultiplexerStore.ts` | H-2 | 1 failed, 21 passed (22) | **H-2** |
| 16 | `ui/src/store/useCameraMultiplexerStore.ts` | S-1, S-2 | 4 failed, 18 passed (22) | L-3, **S-1**, **S-2**, S-3 |
| 17 | `ui/src/store/useCameraMultiplexerStore.ts` | S-1 | 1 failed, 21 passed (22) | **S-1** |
| 18 | `ui/src/hooks/useCameraStream.ts` | H-10 | 1 failed, 21 passed (22) | **H-10** |
| 19 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | L-3 | 1 failed, 21 passed (22) | **L-3** |

The contract's extra runs (section 7, step 4), through the same wrapper on the green tree and restoring each file by hash (10:14Z to 10:15Z): H-5 without the teardown's `for` line of the held answers fails (1 failed, 21 passed of 22: H-5); H-10 without its `for` line of the pictures fails (1 failed of 22: H-10); `CompactApp.camera.bf1153.test.tsx` with a wait of 1.5 s inside `act` after `startCamera()` passes (4 of 4, C-1 included) and, with the route of TD-3 taken out, fails (1 failed of 4: C-1, "unrouted requests: GET /api/perception/cameras").

### Type check, the whole UI suite and the browser

`npx tsc -b`: exit 0 on the candidate (above). **The whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1154-bf-1155-bf-1156-the-hxi-batch-20261229` at `5b20a46f9` (its `ui` subtree `752656cc3526e19e2a997d749846a3fd0e60062a`; the merge of `origin/main` `ada62df18` changed nothing under `ui/`). A later merge of `origin/main` `789285da3` into the batch branch (commit `f6f5f1e83`) changed nothing under `ui/` either. Three shards of one worker each through the orchestrator's runner, 2026-12-29 15:21:42Z to about 15:46:01Z (each shard started at a commit charge of 78% or less, after a read of the main lane's coordination issue): **614 files, 7,579 passed and 1 skipped** (shard 1: 205 files and 2,374 passed, 483 s, peak 1,417 MB; shard 2: 205 files and 2,751 passed, 494 s, peak 549 MB; shard 3: 204 files and 2,454 passed and 1 skipped, 446 s, peak 1,442 MB). The base is the tree of `origin/main` `e22afdef1` (`ui` tree `2ba22b04ccdc`), on which BF-1153's build notes measured **611 files, 7,523 passed and 1 skipped**; the batch adds 3 files and 56 runs (BF-1154 22, BF-1155 15, BF-1156 19), and 611 + 3 and 7,523 + 56 are the measured 614 and 7,579. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The existing browser specs.** The contract's searches over `ui/e2e` (sections 5 and 15: `/api/perception/(cameras|sources)`, `camera/frame`, `startCameraStream`, `camera-toggle` and `video call`) find nothing, so no existing spec sees the new request and none is run for this change alone; the seven specs that BF-1155 and BF-1156 name ran on the batch tree with this change merged (their Build notes give the counts), and the browser probe that follows is this change's own page check.

**The browser probe.** The contract's section 12 names three page rows in the full app at 1280 x 800 (Settings, Perception, START): P-1 the answer binds one of two members, P-2 the first two reads are answered with a 500 and the binding comes after that, P-3 the answer binds nobody. They ran in Chromium 148.0.7778.96 from lab files outside the repository: `bf1154-probe.spec.ts` (a copy of the BF-1153 probe's harness with the stubs of this change; 81,892 bytes, sha256 `755fbd4d...48d8e`), its own Playwright and Vite configuration on port 5254 with one project (`d1280`), and the lab's isolation helper: the app comes from the Vite dev server with a real mouse, every request is listed and an unlisted one is denied and reported, and a label `base` or `cand` that the spec checks against the files of the tree it serves. A fresh `general-purpose` Builder (`claude-sonnet-5.5`) wrote the spec, and a read-only `Diff Reviewer` on `gpt-6.1-sol` reviewed it in two rounds (see Review). The probe ran on 2026-12-29 through the orchestrator's runner (the lab's source made equal to the tree's by file count and SHA-1, a CPU sampler beside it, one worker, every row run): first on the base (the tree of `origin/main` `e22afdef1`, 1,021 files; 12:45:40Z to 12:46:09Z) and then on the candidate (the batch tree, 1,026 files; 12:46:37Z to 12:47:05Z). **3 passed on each side with no failed verdict.** On the base: P-1 asks for no bindings and no frame carries `agent_ids`; P-2 the same, with no error line; P-3 the first frame has no `agent_ids`. On the candidate: P-1 one request for the bindings before the first frame and `ezri` on every frame; P-2 the first two reads are answered with a 500, the line "The camera bindings could not be read. No frame is sent until they are." is drawn and in view after the first read with no frame sent, the third read comes before the first frame, the line is gone after it and the first frame carries `ezri`; P-3 one request before the first frame and no `agent_ids`. The merged candidate also asks `GET /api/build/queue` once (BF-1155; it is stubbed and recorded, not judged). The labels agree with the trees, and in no row was a request denied or escaped or a browser error raised. The machine's CPU load, sampled about every 3 to 4 seconds, read in the samples taken while Chromium ran a mean of 19.2% (max 48) on the base's run and 7.5% (max 13) on the candidate's, with no pytest process beside them. The probe does not exercise a real camera or a real vessel. Both were the first runs of a spec that had never run, and nothing was repaired or run again.

### Review

- **Code, round 1** (a read-only `Diff Reviewer` on `gpt-6.1-sol`, 985 s, by reading, searching and counting; nothing was run): NOT READY with one finding that the reviewer classed P3: an armed FORCE (`_forceNext` in `useCameraStream.ts`) survives `_testReset()`, so after a failed H-3 the next case's first frame carries `force=1`. The orchestrator verified the facts by reading (`_forceNext` is written at `:33`, `:65` and `:196`; `force` is read by H-3 alone; `ui/vitest.config.ts` sets no `isolate` option, so modules are isolated per file) and classed it P4, injected-only, with no effect on any verdict: **recorded as a follow-up, not repaired** (the repair is one line in `_testReset()`, a change of an emitted block). `Size findings` 0. The nine properties of the review brief held by reading.
- **Browser probe** (a lab file outside the repository; a read-only `Diff Reviewer` on `gpt-6.1-sol`, one reviewer at a time, each round a fresh agent). Round 1 (1,147 s): NOT READY, six findings, `Size findings: 1`. One P1: the merged candidate also asks `GET /api/build/queue` (BF-1155), which the probe's stubs did not list, so every candidate row would have been denied; two of ordinary reach at P2: P-2 could accept a visibility sample taken after the second read, and P-1 weakened the base's "no request for the bindings" to "none before the first frame"; one P4 size finding (earlier deleted comparisons had left unreachable `NOT_JUDGED` machinery); and two injected-only P2: a resource error without a status can consume a declared 500 allowance, and repeated `agent_ids` parts of a frame are recorded but not rejected. A second Builder (`claude-sonnet-5.5`) repaired the first four; the two injected-only findings are recorded here and not repaired (the probe is a lab file outside the repository, and neither has product reach). Round 2 (the delta, 534 s): READY, no finding, `Size findings: 0`.
- **Follow-ups** (recorded, to be filed on #2034 after the merge): the three rows of the contract's section 9 and code-review row BQ-1 (`_testReset()` does not clear an armed FORCE).
