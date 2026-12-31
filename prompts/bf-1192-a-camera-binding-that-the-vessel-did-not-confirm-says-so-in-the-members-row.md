# BF-1192 -- a camera binding that the vessel did not confirm says so in the member's row

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31

**Revised by:** the HXI orchestrator, 2026-12-31, before the contract review: the `new` cell of mutation row 1 is the bar-free text that the Architect named in the bullet under the table (a table cell cannot hold a bar), and that bullet now says so; after round 1 of the contract review (four P4 text findings, none in the blocks: the count of the consumer census, a sentence about timers that forgot the existing case U-4, the evidence status of a claim about the focus, and what "shares no file" covers) the orchestrator repaired those four sentences; after round 2 (one P4 text finding: the evidence of absence in section 15 still counted four files for the census that section 4 now counts as five, because the table of section 4 has four rows and five files) the orchestrator repaired that count; after the code review of the built candidate (one P4 text finding: the sentence about timers in section 4 forgot the panel's roster read, which sets a 15 s deadline that the read clears) the orchestrator repaired that sentence. The blocks, the tests and the other rows are as the Architect wrote them.

**Status:** draft, before the contract review
**Issue:** #2034 (F478). It stays open.
**Depends on:** BF-1183 (the store's rule and the test file; merged). BF-1190 and BF-1191 may merge before or after it. It shares no production or test file with them (all three also add entries to `DECISIONS.md` and `PROGRESS.md` when their documents are written).
**Tests:** 9 new runs in 1 existing file. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `10c045679675a34894b19ac6559e9741ec91dc69` (read at `5fa024acae6bbabbbb28048057e362db60621e2b`). The orchestrator re-anchors on the merged tree.

## 0. Scope

Settings, Perception, SOURCE BINDINGS: a change of a member's camera that the vessel does not confirm leaves a line in his row. UI only.

**Short names:** **MS** `ui/src/store/useCameraMultiplexerStore.ts`; **PL** `ui/src/components/settings/sections/PerceptionLivePanel.tsx`; **RP** `src/probos/routers/perception.py`; **CP** `src/probos/crew_profile.py`; **TA** `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.unbind.bf1183.test.tsx`.

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| MS-1 to MS-3, PL-1 to PL-3, TA-1 to TA-3 | 9 | 9 fail | 1 to 14 | 628 files, 7,738 passed |

## 1. Problem

`bindAgent` ends without a word when the answer has an error status (MS:78), when its body is not `ok` (MS:80) and when the request fails (MS:84-87). The select shows the stored binding (PL:462), so it goes back to the camera from before. The clear button takes the same path (PL:487, MS:89-91).

**What each answer of the vessel means**

| Answer | Meaning | Is the binding changed? |
|---|---|---|
| 200, `ok: true` | bound (RP:728-732), the route's only 200 | yes |
| 401, 403 | the crew-scope check, before the handler (`src/probos/routers/auth.py:52-72`) | no |
| 404 | the member has no profile (RP:707-712) | no |
| 422 | the body has the wrong shape (RP:658-660). The page always sends two strings | no |
| 503 | there is no profile store (RP:702-706) | no |
| 500, `persist_failed` | the store could not write it (RP:714-723) | in the running vessel yes, on disk no: the route changes the profile that the store holds before it writes (RP:713, CP:644-646, 684-698), and the next read answers with it (RP:684) |
| no answer | the request or its answer was lost | not known |

**Reach.** Ordinary: the vessel is not reachable, or it answers 404, 500 or 503, while he chooses a camera or presses the clear button. A 401 needs a vessel that began to ask for a token after the page had loaded, because the reads that fill the panel carry no token either (MS:43; F312). Not measured in a browser.

## 2. Solution

**Rule.** The store keeps each member's newest change of camera. When the vessel does not confirm that change, the entry gets a note, and the member's row shows it under the select.

**What the Captain sees**

| What came back | The line in the row |
|---|---|
| any answer that does not confirm the change | `The vessel did not confirm the camera change (500). Check it with REFRESH DEVICES.` The number is the answer's status |
| no answer | `The camera change got no answer from the vessel. Check it with REFRESH DEVICES.` |

The select shows the stored camera, as today, and works at once.

**How**

- **"Did not confirm", not "refused" or "not saved".** After a 500 the running vessel holds the change, and after no answer nobody knows. The Bridge uses the same words for a route that can fail after its effect (`ui/src/components/bridge/bridgeWrites.ts:85-95`), with the status in brackets.
- **The vessel's own reason is not shown.** The route sends codes (`persist_failed`, `unknown_agent`), not words for the Captain.
- **The key is the member's agent id.** A change for another member neither shows nor clears this member's note.
- **The order.** Every change puts its own entry in the place of the one before, so the old note goes when the new change starts. A failure sets its note only while its entry is still there. So a late failure of an earlier change says nothing.
- **A confirmed change touches no note.** Its own was cleared at its start. An earlier change that is confirmed late leaves the note of the newer one.
- **`role="alert"`,** as other refused controls of the page have (`HearingMuteButton.tsx:70`, `SkillRequestPanel.tsx:182`). The line leaves at the start of a change and comes back with the next failure, so the same text is a new alert.
- **Not the camera's error.** `useCameraStore.error` is one text for the camera's stream and shows at the call and in the indicator. This note is about one member and has its place in his row.

### Limits

- **The note stays** until the next change for that member or a reload of the page. A read does not clear it, REFRESH DEVICES included: after a 500 a read shows the new camera although it was not written.
- **After a 500, REFRESH DEVICES shows what the running vessel holds.** That camera can be gone after a restart (section 9).
- **A request without an end says nothing.** `bindAgent` has no time limit. While a change is under way, nothing marks it, as before.
- **Two changes under way for one member:** the select shows the one that was confirmed last, as before (section 9).
- **The note shows only in the open table,** and only while the member is in it.
- **What a screen reader says was not measured.**

### Rejected

- **A note in the panel's own state.** It is lost when Settings is left, and it needs the same test of the order.
- **`NotificationWrites` or `sendWrite`** (`bridgeWrites.ts`). They send through `crewScopeFetch` and would change this request. Its reads would still carry no token.
- **The page's crew-scope texts** (`crewScopeRefusal`). "Open the HXI with it" does not help a request that carries no token.
- **A native `disabled` while a change runs.** Chromium takes the focus from a focused control that becomes disabled (measured by BF-1064), and `Select` has no pending form (`ui/src/components/ui/Select.tsx`).
- **A text for each status.** He can do the same thing after each.

## 3. The change

Each SEARCH occurs once in its file.

### `ui/src/store/useCameraMultiplexerStore.ts`

**MS-1.**

```
<<<<<<< SEARCH
interface CameraMultiplexerState {
  /** Persisted per-agent → device_id bindings, mirrored from backend. A member without a camera has an empty id. */
  bindings: Record<string, string>;
=======
/** BF-1192: one change of a member's camera. `note` is set when the vessel did not confirm it. */
interface CameraChange { note: string | null }

interface CameraMultiplexerState {
  /** Persisted per-agent → device_id bindings, mirrored from backend. A member without a camera has an empty id. */
  bindings: Record<string, string>;
  /** BF-1192 (#2034 F478): each member's newest change in this page load. A new one takes its place at once, and its note with it. */
  lastChange: Record<string, CameraChange>;
>>>>>>> REPLACE
```

**MS-2.**

```
<<<<<<< SEARCH
let _changes = 0;

export const useCameraMultiplexerStore = create<CameraMultiplexerState>((set, get) => ({
  bindings: {},
=======
let _changes = 0;

/** BF-1192: "did not confirm", because the vessel may hold a change that it answered with an error, or did not answer. */
const unconfirmed = (status: number): string => (
  `The vessel did not confirm the camera change (${status}). Check it with REFRESH DEVICES.`
);
const UNANSWERED = 'The camera change got no answer from the vessel. Check it with REFRESH DEVICES.';

export const useCameraMultiplexerStore = create<CameraMultiplexerState>((set, get) => ({
  bindings: {},
  lastChange: {},
>>>>>>> REPLACE
```

**MS-3.**

```
<<<<<<< SEARCH
  bindAgent: async (agentId, deviceId) => {
    try {
      const resp = await fetch('/api/perception/cameras/binding', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ agent_id: agentId, device_id: deviceId }),
      });
      if (!resp.ok) return;
      const json = await resp.json().catch(() => ({}));
      if (json?.ok) {
        _changes += 1; // a read that is on its way may hold the binding from before
        set((state) => ({ bindings: { ...state.bindings, [agentId]: deviceId } }));
      }
    } catch {
      // Tier-2: transient network failure — local state unchanged so
      // the operator's next dropdown change retries the round-trip.
    }
  },
=======
  bindAgent: async (agentId, deviceId) => {
    const change: CameraChange = { note: null };
    const put = (next: CameraChange): void => set((state) => ({ lastChange: { ...state.lastChange, [agentId]: next } }));
    put(change);
    let note = UNANSWERED;
    try {
      const resp = await fetch('/api/perception/cameras/binding', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ agent_id: agentId, device_id: deviceId }),
      });
      note = unconfirmed(resp.status);
      const json = resp.ok ? await resp.json() : null;
      if (json?.ok) {
        _changes += 1; // a read that is on its way may hold the binding from before
        set((state) => ({ bindings: { ...state.bindings, [agentId]: deviceId } }));
        return;
      }
    } catch {
      // Tier-2: no answer, or one that is not JSON. `note` says which, and the binding stays.
    }
    if (get().lastChange[agentId] === change) put({ note }); // a newer change speaks for itself
  },
>>>>>>> REPLACE
```

### `ui/src/components/settings/sections/PerceptionLivePanel.tsx`

**PL-1.**

```
<<<<<<< SEARCH
  const clearAgent = useCameraMultiplexerStore((s) => s.clearAgent);
=======
  const clearAgent = useCameraMultiplexerStore((s) => s.clearAgent);
  const lastChange = useCameraMultiplexerStore((s) => s.lastChange); // BF-1192
>>>>>>> REPLACE
```

**PL-2.**

```
<<<<<<< SEARCH
              const notes = bound ? bindingNotes(agentId, deviceId, vision, live) : [];
=======
              const notes = bound ? bindingNotes(agentId, deviceId, vision, live) : [];
              const failure = lastChange[agentId]?.note;
>>>>>>> REPLACE
```

**PL-3.**

```
<<<<<<< SEARCH
                  </div>
                  {notes.map((note) => (
                    <div
=======
                  </div>
                  {failure && <div role="alert" style={{ color: '#e07060', lineHeight: 1.4 }}>{failure}</div>}
                  {notes.map((note) => (
                    <div
>>>>>>> REPLACE
```

The colour is that of the panel's camera error (PL:781).

## 4. Tests

All blocks are in TA. The panel and the stores are real there, and a request that is not listed fails the case.

**TA-1.**

```
<<<<<<< SEARCH
 * panel, the indicator, the stores and the camera hook are real. `fetch` answers the routes below, and a request for anything else
 * fails the case. */
=======
 * panel, the indicator, the stores and the camera hook are real. `fetch` answers the routes below, and a request for anything else
 * fails the case. BF-1192 (the last describe): a change of camera that the vessel did not confirm. */
>>>>>>> REPLACE
```

**TA-2.**

```
<<<<<<< SEARCH
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
=======
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
>>>>>>> REPLACE
```

**TA-3.**

```
<<<<<<< SEARCH
    await pass(1000);
    expect(sent()).toEqual(['yeo-1,ezri-1', 'ezri-1']);
  });
});
=======
    await pass(1000);
    expect(sent()).toEqual(['yeo-1,ezri-1', 'ezri-1']);
  });
});

describe('BF-1192: a change of camera that the vessel did not confirm', () => {
  const answered = (status: number): string => (
    `The vessel did not confirm the camera change (${status}). Check it with REFRESH DEVICES.`
  );
  const SILENT = 'The camera change got no answer from the vessel. Check it with REFRESH DEVICES.';
  const refused = async (): Promise<Response> => json({ error: 'persist_failed' }, 500);
  const lost = (): Promise<Response> => Promise.reject(new TypeError('network'));
  const notes = (id = 'yeo-1'): Array<string | null> => (
    within(screen.getByTestId(`perception-camera-binding-row-${id}`)).queryAllByRole('alert').map((line) => line.textContent)
  );
  /** From here on, an answer that waits for `gate` waits until `release`. */
  const hold = (): void => { gate = new Promise<void>((resolve) => { release = resolve; }); };

  it.each<{ name: string; reply: () => Promise<Response>; text: string }>([
    { name: 'refused', reply: refused, text: answered(500) },
    { name: 'not ok', reply: async () => json({ ok: false }), text: answered(200) },
    { name: 'not JSON', reply: async () => new Response('<html>'), text: answered(200) },
    { name: 'no answer', reply: lost, text: SILENT },
  ])('N-1 [$name] the row says so, and the camera from before stays', async ({ reply, text }) => {
    refusal = reply;
    await openTable();
    expect(notes(), 'premise: no note yet').toEqual([]);
    await choose(FRONT.deviceId);
    expect(binds, 'premise: it was asked').toEqual([{ agent_id: 'yeo-1', device_id: 'front-cam-0001' }]);
    expect(notes()).toEqual([text]);
    expect(chosen()).toBe('Side Cam');
  });

  it('N-2 the next change takes the note away at once, and a confirmed one leaves none', async () => {
    refusal = refused;
    await openTable();
    await choose(FRONT.deviceId);
    expect(notes(), 'premise: the first change left a note').toEqual([answered(500)]);

    hold();
    refusal = async () => { await gate; return json({ ok: true }); };
    await choose(FRONT.deviceId);
    expect([binds.length, chosen()], 'premise: the second change is under way').toEqual([2, 'Side Cam']);
    expect(notes()).toEqual([]);

    release();
    await pass();
    expect([chosen(), notes()]).toEqual(['Front Cam', []]);
  });

  it('N-3 an earlier change that fails late says nothing over a confirmed one', async () => {
    await openTable();
    hold();
    let late = false;
    refusal = async () => { await gate; late = true; return refused(); };
    await choose('');
    refusal = null;
    await choose(FRONT.deviceId);
    expect([binds.length, chosen(), late], 'premise: only the second change was answered').toEqual([2, 'Front Cam', false]);

    release();
    await pass();
    expect([late, chosen(), notes()]).toEqual([true, 'Front Cam', []]);

    refusal = refused;
    await choose(SIDE.deviceId);
    expect(notes(), 'the newest change still speaks').toEqual([answered(500)]);
  });

  it('N-4 each member has his own note', async () => {
    bindings = { 'yeo-1': SIDE.deviceId, 'ezri-1': FRONT.deviceId };
    const chooseForEzri = async (deviceId: string): Promise<void> => {
      fireEvent.change(screen.getByTestId('perception-camera-binding-select-ezri-1'), { target: { value: deviceId } });
      await pass();
    };
    await openTable();
    refusal = refused;
    await choose('');
    expect([notes(), notes('ezri-1')]).toEqual([[answered(500)], []]);

    refusal = null;
    await chooseForEzri(SIDE.deviceId);
    expect([notes(), notes('ezri-1')]).toEqual([[answered(500)], []]);

    refusal = lost;
    await chooseForEzri('');
    expect([notes(), notes('ezri-1')]).toEqual([[answered(500)], [SILENT]]);
  });

  it('N-5 the clear button says so too, and a read leaves the note', async () => {
    refusal = refused;
    await openTable();
    await press(CLEAR);
    expect(notes()).toEqual([answered(500)]);
    expect(chosen()).toBe('Side Cam');
    expect(screen.queryByTestId(CLEAR)).not.toBeNull();

    bindings = { 'yeo-1': '' }; // after this 500 the running vessel holds the change (routers/perception.py:713-723)
    await press('perception-camera-bindings-refresh');
    expect([reads, chosen()], 'premise: the bindings were read again').toEqual([2, '(unbound)']);
    expect(notes()).toEqual([answered(500)]);
  });

  it('N-6 an earlier change that is confirmed late leaves the note of the newer one', async () => {
    await openTable();
    hold();
    refusal = async () => { await gate; return json({ ok: true }); };
    await choose('');
    refusal = refused;
    await choose(FRONT.deviceId);
    expect([chosen(), notes()]).toEqual(['Side Cam', [answered(500)]]);

    release();
    await pass();
    expect([chosen(), notes()]).toEqual(['(unbound)', [answered(500)]]);
  });
});
>>>>>>> REPLACE
```

| Case | On the base: the first failing assertion |
|---|---|
| N-1, all four | the note: none |
| N-2 | its first premise, the note of the first change |
| N-3 | the last assertion. The parts before it hold on the base too: there they guard, and row 7 of section 6 shows that they can fail |
| N-4, N-5, N-6 | the first note |

- **Timers of the code under test.** `bindAgent` and the panel's own code start none, and `bindAgent` has no time limit. The panel's roster read (`readAmbientVision`, in the effect on `bindingsExpanded`) goes through `requestResource`, which sets a 15 s deadline with `setTimeout` (`RESOURCE_TIMEOUT_MS`, `ui/src/utils/resourceState.ts:14` and `:102-105`) and clears it when the read ends (`:115`). The file's double answers `GET /api/crew/roster` at once, the panel aborts a read that is still running when it unmounts, and the file runs on fake timers (`vi.useFakeTimers()` in its `beforeEach`), so no deadline is pending when a case ends. None of the nine new runs starts the camera. A held answer waits for `gate`, and TA's `afterEach` releases it after a failed assertion too, then flushes and resets the store.
- **The store is tested through the panel.** A second set of cases against the store alone would repeat these.
- **`ok: false`** is a shape that this vessel does not send (section 1). It guards the branch.
- **A 200 whose body is `null`** gives the text of the status as well (`json?.ok`). It has no case of its own, because a throw there would end in the same text.

**No browser row.** The change is one line of text under a control that, by reading, stays mounted and enabled, and whose focus is expected to stay (focus retention was not measured in a browser). No request is new, and a failed request rejects in the browser as in the double.

**The consumers.** Five test files send a change of camera:

| File | What it asserts | Result |
|---|---|---|
| TA U-1 to U-4 | the select, the clear button, the bindings, the frames | stay green. The two U-2 runs now show a note that they do not read |
| `PerceptionLivePanel.unnamedCameras.bf1162` (`:188-193`) | what was sent, both confirmed | stays green |
| `cameraBindings.bf1154` S-2 (`:375`), `useCameraMultiplexerStore.test` (`:51`) | the bindings after a confirmed change | stay green |
| `PerceptionLivePanel.cameraBindings` (`:75-117`) | what was sent | stays green. Its double has only two answers, which two reads take first, so the change gets `undefined` and the row now shows the text for no answer (by reading) |

No test expects that a failed change shows nothing, and none looks for an alert in this panel.

## 5. Enumeration

**The class:** a write of this panel whose failure is silent. The writes of its three stores are `bindAgent` (this change), `setSources` (`ui/src/store/useSourceBindingsStore.ts:58-75`) and `setMode` (`ui/src/store/usePerceptionModeStore.ts:98-114`). The last two are section 9's first row.

## 6. Mutation table

14 rows. Each `old` occurs once in its final file. "(none)" removes it. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | MS | `let note = UNANSWERED;` | `let note = '';` | N-1 ['no answer'], N-4 |
| 2 | MS | `note = unconfirmed(resp.status);` | (none) | N-1 ['refused'] |
| 3 | MS | `const json = resp.ok ? await resp.json() : null;` | `if (!resp.ok) return; const json = await resp.json();` | N-1 ['refused'] |
| 4 | MS | `if (json?.ok) {` | `if (resp.ok) {` | N-1 ['not ok'] |
| 5 | MS | `const json = resp.ok ? await resp.json() : null;` | `const json = resp.ok ? await resp.json().catch(() => ({ ok: true })) : null;` | N-1 ['not JSON'] |
| 6 | MS | `put(change);` | `put(Object.assign(change, { note: get().lastChange[agentId]?.note ?? null }));` | N-2 |
| 7 | MS | `if (get().lastChange[agentId] === change) put({ note });` | `put({ note });` | N-3 |
| 8 | MS | `{ ...state.lastChange, [agentId]: next }` | `{ [agentId]: next }` | N-4 |
| 9 | MS | `return;` | `put(change); return;` | N-6 |
| 10 | MS | `set({ bindings: next, loaded: true });` | `set({ bindings: next, loaded: true, lastChange: {} });` | N-5 |
| 11 | MS | `await get().bindAgent(agentId, '');` | `await get().bindAgent(agentId, ''); set({ lastChange: {} });` | N-5 |
| 12 | MS | `put({ note });` | `put({ note }); set((state) => ({ bindings: { ...state.bindings, [agentId]: deviceId } }));` | N-1 |
| 13 | PL | `const failure = lastChange[agentId]?.note;` | `const failure = Object.values(lastChange).find((c) => c.note)?.note;` | N-4 |
| 14 | PL | `role="alert"` | `role="note"` | N-1 |

- **Row 1:** its `new` is written without a bar, because a table cell cannot hold one; an empty note shows nothing, as `let note: string | null = null;` would.
- **Row 6** keeps the old note while the next change runs. **Row 8** lets one member's change drop the others' notes, and **row 13** shows one member's note to all.
- **Row 12** stores a camera that was not confirmed.

The campaign runs once, on the reviewed tree. Its baseline is TA (15 runs), and every row runs TA. Record the base tree and the sha256 of MS and PL.

## 7. Milestones

One Builder delegation, about 8 tool calls; stop and report at 16. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in MS, PL or TA since the tree in the header goes to the Architect. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of MS, PL and TA as the blocks produce them.
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
4. **Measures the base counts** of Run B, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B (15) | `useCameraMultiplexerStore`, `cameraBindings.bf1154`, `useCameraStream.bf933`, `cameraErrors.bf1178`, `PerceptionLivePanel.cameraBindings`, `PerceptionLivePanel.bindingNotes.bf1153`, `PerceptionLivePanel.unnamedCameras.bf1162`, `PerceptionLivePanel.sourceBindings`, `PerceptionLivePanel.modeSection`, `PerceptionParentChild`, `CameraLiveIndicator.perAgent`, `SettingsFields.ad1312s3`, `CompactApp.camera.bf1153`, `MobileShell.camera.bf1161`, `singleEntry.guard.ad1308` |

Each run is guarded: one worker, the lane's memory cap and time limit. The counts of Run B are the orchestrator's measurement on the base.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. TA is expected to read 0. BF-1183's Build notes recorded 4 for `PerceptionLivePanel.cameraBindings` and 7 for `PerceptionLivePanel.sourceBindings`. In the first of these the new note arrives while the test waits in `waitFor`, so no rise is expected. More than 0 in TA, or a rise in a file of Run B, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 to TA-3 on the base; Run A | 15 run, 9 fail and 6 pass, each fail at the assertion of section 4, no hang |
| M2 | MS-1 to MS-3, PL-1 to PL-3; Runs A and B | A 15 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 14 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The vessel, its route, and the request: its address, method, header and body.
- What a confirmed change does (BF-1183), and the reads with their order (BF-1154).
- The select, its options, the clear button, the lines about ambient vision and another live camera, and the SOURCES buttons.
- The camera's stream and `useCameraStore.error`; the production and test files of BF-1190 and BF-1191.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F478 on #2034.

**New rows for #2034.** All are pre-existing and by reading. A search of the issue's comments for `sources/binding`, `setSources`, `toggleSource`, `persist_failed` and `cameras/binding` found none of them. Search once more before filing.

1. **A SOURCES button or a MODE button whose write fails says nothing** (P3, ordinary reach: the vessel is not reachable or answers with an error; size: small). `setSources` and `setMode` end without a word (`useSourceBindingsStore.ts:65-74`, `usePerceptionModeStore.ts:105-113`), and the button keeps its old state. F435 is about the mode's read, not its write.
2. **For the main lane (vessel): a camera binding that could not be written stays in the running vessel** (P4, reach: the profile store cannot write; size: no). The route sets `camera_device_id` on the profile that the store holds, and on the error of `update` it answers 500 without putting the old id back (RP:713-723, CP:644-646, 666-670). The next read answers with the new camera, and a restart brings the old one.
3. **An earlier change of camera that is confirmed after a newer one takes its place in the select** (P4, reach not shown; size: no). `bindAgent` stores each confirmed id in the order of the answers. N-6 shows the state.
4. **The perception stores and the frame uploads send no crew-scope token** (P3, vessels with a crew-scope token only; size: no). Plain `fetch` in MS:43 and `:73`, `useSourceBindingsStore.ts:35` and `:60`, `usePerceptionModeStore.ts:65` and `:100`, `useCameraStream.ts:209` and `useScreenStream.ts:144`. The bindings routes ask for it (RP:663, 692, 742, 771); check the mode and frame routes when filing. F312 is the same gap in the settings snapshot and hides this panel first.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. Every change that ends without a confirmation leaves a note in that member's row, if no newer change was started for him. A confirmed change leaves none of its own.
2. A late failure of an earlier change shows nothing. A late confirmation of an earlier change leaves the newer note.
3. A member's note is neither shown for nor cleared by another member's change.
4. After an unconfirmed change `bindings` is as before, and no read clears a note.
5. The request is the same as on the base.
6. The texts are true for each answer in section 1's table.
7. Every new case fails on the base at the assertion of section 4 and leaves no request open, also when it fails.
8. The files compile under `strict`, and each `old` of section 6 occurs once in its final file.
9. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1192, claimed on #2173 (`8253697093`). The Architect found no use in the commit messages of all refs or in this tree on 2026-12-31. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1192 -- a camera binding that the vessel did not confirm says so in the member's row (<date>, #2034 F478)
- **The rule.** The camera multiplexer store keeps each member's newest change of camera. When the vessel does not confirm that change, the member's row in SOURCE BINDINGS says so under the select, as an alert. The select shows the stored camera, as before.
- **The words.** "Did not confirm" with the status, or "got no answer". Not "not saved": after a 500 the running vessel holds the change although it was not written, and after no answer nobody knows.
- **The order.** A new change takes the old note away when it starts. A late failure of an earlier change says nothing, and a late confirmation of an earlier change leaves the newer note. Members do not share notes.
- **What it does not cover.** The note stays until the next change for that member or a reload of the page; a read does not clear it, REFRESH DEVICES included. After a 500, REFRESH DEVICES shows what the running vessel holds, which can be gone after a restart. A request that never ends says nothing, and nothing marks a change that is under way. With two changes under way for one member, the select shows the one that was confirmed last. The note shows only in the open table, while the member is in it. The SOURCES and MODE buttons still say nothing when their write fails.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1192 (<date>), #2034 -- a camera binding that the vessel did not confirm says so in the member's row.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: the rows of section 9.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: a camera choice that the vessel did not confirm says so`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1192: a camera binding that the vessel did not confirm says so (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1192 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In Settings, Perception, SOURCE BINDINGS, a camera choice that did not reach the vessel, or that it answered with an error, went back to the camera from before without a word.
  - Now the crew member's row says that the vessel did not confirm the change, with the status, or that no answer came. The clear button does the same. The line goes when a new choice is made for that crew member.
  - What it does not do: the line stays until that next choice or a reload of the page, also after REFRESH DEVICES. After an error with status 500 the running vessel can hold the new camera although it was not written, so REFRESH DEVICES may show it and a restart may bring the old one. A request that never ends says nothing. The SOURCES and MODE buttons still say nothing when their write fails.
  - No request changes.
  - The change was tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite on the candidate: **628** files, **7,738** passed, 1 skipped with this change alone. If the measured base differs from 628 files and 7,729 passed, add 9 passed and no file to it.

**The Captain,** optional, after rebuilding `ui/dist`; not run against the real vessel. Open SOURCE BINDINGS in Settings, Perception. In the browser's developer tools, set the network to Offline, and choose another camera for a member: the select goes back, and the line for no answer stands under it. Nothing is written. Set the network back to normal. The line goes with the next choice, which is saved, or with a reload.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 14 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: the wording rule of `unconfirmedNote` (BF-1121), and the entry that only its own write may finish, from `NotificationWrites` (`bridgeWrites.ts:137-149`). BF-1183's contract found this row.

**External.** None searched: this is one text in one row of this page.

**Blind spots that the row does not name**

- After a 500 the vessel holds the change in memory (section 1, N-5).
- Two changes can be under way at once (N-3, N-6).
- The two other writes of this panel are silent too (section 9).

## 15. Verified Against Codebase (2026-12-31, tree `5fa024aca`)

| Claim | Line |
|---|---|
| the change, its three silent ends, the clear path | MS:71-91 |
| a successful read replaces the bindings; an overtaken one asks again | MS:39-57 |
| the row, its select, the clear button and the lines under them | PL:429-525 |
| the panel's camera error and its colour; REFRESH DEVICES | PL:778-785; PL:392-410 |
| the route and its answers | RP:658-660, 692-732 |
| the store returns the profile it holds; an update keeps it in memory and then writes; a failed write raises | CP:644-646, 666-670, 684-698 |
| the crew-scope check | `src/probos/routers/auth.py:52-72` |
| the panel is mounted once in production | `ui/src/components/settings/SettingsMain.tsx:305` |
| `strict`; ES2020; the tests are type-checked | `ui/tsconfig.json:3, 14, 21` |

### Absence Verified

- **No other caller of the two actions.** `bindAgent` and `clearAgent` over `ui`: production calls at PL:463, PL:487 and MS:90 only. The tests that call `bindAgent` directly are the two that section 4 names.
- **No other test changes a camera select.** `fireEvent.change`, `selectOptions` and `bindAgent(` over the tests of `settings`, `hooks`, the store and `PerceptionLivePanel.sourceBindings`: the five files of section 4; the other hits are settings fields and the settings search.
- **No role in the panel today.** `role=` over PL: 0.
- **No browser spec reads the table.** `SOURCE BINDINGS`, `camera-binding`, `cameras/binding` and `perception-camera` over `ui/e2e`: 0.
- **No test pins MS or PL by name as text.** `?raw` imports and `import.meta.glob` over the tests of `ui/src`: only the glob of `singleEntry.guard.ad1308.test.ts:9` reaches them. By BF-1184's contract it looks for three navigation names, and this change adds none.
- **The new names are free.** `CameraChange`, `lastChange`, `did not confirm the camera` and `camera change` over `ui/src` and `ui/e2e`: 0.
- **The number is free.** `BF-1192` or `bf1192` over `prompts`, `ui/src`, `src`, `docs/development` and the two trackers: 0. `git log --all --grep=BF-1192`: 0.
- **The tracker anchors occur once.** `^## Era V` followed by a space in `DECISIONS.md`: line 11. `# ProbOS Progress` is line 1 of `PROGRESS.md`.

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines and the mutation killers are by reading.

## Build notes

Built on 2026-12-31 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f205` on the branch `fix/bf-1192-a-camera-binding-that-the-vessel-did-not-confirm-says-so-in-the-members-row-20261231`, cut from `origin/main` `1863f13930e5` (the merge of the HXI batch 8's pull request #2356, merged on 2026-12-31 at 14:32:59Z; its `ui` tree is `10c045679675a34894b19ac6559e9741ec91dc69`), and merged, with the other items of batch 9 (BF-1190, BF-1191 and BF-1192), into the batch branch `fix/bf-1190-bf-1191-bf-1192-the-hxi-batch-9-20261231`, cut from `origin/main` `1863f13930e5b0d34442e5a484c3a4e30656f2dd` (the merge of batch 8's pull request #2356, merged 2026-12-31 at 14:32:59Z; its `ui` tree is `10c045679675a34894b19ac6559e9741ec91dc69`) by three merge commits (`7b8eb2794` for BF-1190, `535bbc2d8` for BF-1191 and `f3a331441` for BF-1192; the batch's `ui` tree is `144746219251bb40846f191eca704db3da3194d1`, which differs from `10c045679675` only by the 7 `ui/` paths of the three items; no merge conflict arose), and then `origin/main` `d18492278a50d09eea7c22e1fa998422c5fd9860` (the main lane's pull request #2357, merged 2026-12-31 at 15:51:46Z: 20 paths, none of them under `ui/`) by a fourth merge commit, `c46cdb1f5`, also without a conflict (none of its paths is one of this batch's), which leaves the batch's `ui` tree at `144746219251`. One change for #2034 (F478): **BF-1192**: a camera binding that the vessel did not confirm says so in the member's row. UI and documents only; no new AD number. The number BF-1192 was claimed on #2173 (`8253697093`, with BF-1190, BF-1191 and BF-1193 to BF-1195), and the main lane confirmed it (`8254208895` at 12:39Z and `8256798610` at 14:32Z); the orchestrator enumerated the BF numbers on 2026-12-31 at 14:46Z, before this contract was committed (`enum_bf_numbers.py --floor 1184`; the record is `bf-enum-b9-bf1192.txt` in the lane's files): BF-1192 stood in no git subject and in no prompt file, only in the notes of #2173 (its contract was committed at 14:47Z), in no issue title (the highest in a title is BF-1158) and in no row of the roadmap's Bug Tracker (the highest there is BF-927); the notes of #2173 name BF-1190 to BF-1195 as the lane's and BF-1187 to BF-1189 and BF-1196 and higher as the main lane's. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1192-a-camera-binding-that-the-vessel-did-not-confirm-says-so-in-the-members-row.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-31 and revised four times by the orchestrator: a formal change before the first review (the provenance line, and the `new` cell of mutation row 1, which is written without a bar because a table cell cannot hold one), revision 1 after contract review round 1 (four P4 text findings, all verified and adopted: a census that said four test files where the table under it lists five, a sentence about timers that forgot the existing case U-4, a claim that the select keeps its focus that was not marked as read from the code and not measured, and "shares no file" without saying which kind of file), revision 2 after round 2, a review of the delta (one P4 text finding, adopted: the evidence of absence in section 15 still said four files, because the table has four rows and five files), and revision 3 after the code review of the built candidate (one P4 text finding, adopted: the sentence about timers forgot the panel's roster read, which sets a 15 s deadline that the read clears; committed separately as `0a935c861` at 15:38:57Z). The contract was committed before the code, as `79019ddf5` (revision 2) at 14:47:19Z. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1192: a change of camera that the vessel does not confirm leaves a line in the member's row.** In Settings, Perception, SOURCE BINDINGS the store's `bindAgent` (`useCameraMultiplexerStore.ts`, MS) ended without a word when the answer had an error status (MS:78 on the base), when its body was not `ok` (MS:80) and when the request failed (MS:84-87), and the select went back to the stored camera (`PerceptionLivePanel.tsx:462`); the clear button takes the same path (`clearAgent` calls `bindAgent(agentId, '')`). Now MS keeps each member's newest change in a new record `lastChange`, keyed by his agent id: a new change puts its own entry in the place of the old one at once, and with it the old note; a change that the vessel does not confirm sets a note on its entry only while that entry is still the newest (an identity comparison with the object that `put` stored), so a late failure of an earlier change says nothing and a late confirmation of an earlier change leaves the newer note. The note reads `The vessel did not confirm the camera change (<status>). Check it with REFRESH DEVICES.` for any answer that does not confirm and `The camera change got no answer from the vessel. Check it with REFRESH DEVICES.` for none, and `PerceptionLivePanel.tsx` (PL) shows it as a `role="alert"` line (the colour of the panel's camera error) under the member's select. The wording is "did not confirm" because after a 500 the running vessel already holds the new camera (the route changes the profile in memory before it writes it: `perception.py:713-723`, `crew_profile.py:644-646`) and after no answer nobody knows. A confirmed change touches no note and changes `bindings` as before; `bindings` never changes for an unconfirmed one; the request is the same as on the base. Limits, as the contract states them: the note stays until the next change for that member or a reload of the page, and a read does not clear it, REFRESH DEVICES included; after a 500, REFRESH DEVICES shows what the running vessel holds, which can be gone after a restart (a row for the main lane); a request without an end says nothing (`bindAgent` has no time limit); with two changes under way for one member the select shows the one that was confirmed last, as before; the note shows only in the open table and only while the member is in it; what a screen reader says was not measured; and only jsdom was measured, no browser.
- **The files.** Production (2): `ui/src/store/useCameraMultiplexerStore.ts` (92 to 109 lines, +21 and -4; MS-1 to MS-3) and `ui/src/components/settings/sections/PerceptionLivePanel.tsx` (788 to 791 lines, +3 and -0; PL-1 to PL-3). Tests: 1 existing file changed, `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.unbind.bf1183.test.tsx` (TA, 210 to 323 lines, +115 and -2; TA-1 to TA-3): 9 new runs (N-1 with four `it.each` cases, then N-2 to N-6) in a new describe at the end of the file, 15 runs in the file; no existing case changes and none is retired. Three paths in all, 139 insertions and 6 deletions (the commit `d97d7b67c` at 15:38:39Z). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied TA-1 to TA-3, then MS-1 to MS-3 and PL-1 to PL-3, checked by hash (25 tool calls). The orchestrator compared the hashes itself, on the work tree and again on the commit: `useCameraMultiplexerStore.ts` `F183855B3129366E2F6B85A0DDC6815B3699860D14AA3813C04D5B5E3778915E` (the base's is `623D99A529AF5C9DC61C9A5EA68880B16A9823B4AEB63D386BEAFBD5473799B4`), `PerceptionLivePanel.tsx` `8922A1514CA2D47D5FC78F3839D009529E0CB7E043AEB0B7C4C5F47C16A0D170` (the base's is `7D701B90FFE7AFF9F031045F52BED1052D4457A002FAB533DF49BDE41DAD1F6A`) and TA `FE67DF79D5A79C6AAE63E5964C7C78A9666DB743E8D77115021CD793C077D22E` (the base's is `540E177427C34D4FC79695C034D5E6C7E011A120639D54D60B2E798FEF582F4B`). The block checker read revision 3 CLEAN (6 production blocks, 3 test blocks, 1 tracker block, 0 new files, 10 SEARCH/REPLACE pairs, 14 mutation rows).
- **Not changed,** as the contract's section 8 lists: the vessel, its route, and the request (its address, method, header and body); what a confirmed change does (BF-1183) and the reads with their order (BF-1154); the select, its options, the clear button, the lines about ambient vision and another live camera, and the SOURCES buttons; the camera's stream and `useCameraStore.error`; the other tests that render the panel or read the store; and the production and test files of BF-1190 and BF-1191.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA (15 runs, 9 of them new); **B** = fifteen neighbouring files that render the panel or read the multiplexer store (`useCameraMultiplexerStore.test` 2 runs, `cameraBindings.bf1154` 22, `useCameraStream.bf933` 22, `cameraErrors.bf1178` 10, `PerceptionLivePanel.cameraBindings` 4, `PerceptionLivePanel.bindingNotes.bf1153` 12, `PerceptionLivePanel.unnamedCameras.bf1162` 10, `PerceptionLivePanel.sourceBindings` 4, `PerceptionLivePanel.modeSection` 3, `PerceptionParentChild` 6, `CameraLiveIndicator.perAgent` 3, `SettingsFields.ad1312s3` 10, `CompactApp.camera.bf1153` 4, `MobileShell.camera.bf1161` 7 and `singleEntry.guard.ad1308` 4), run in two groups of 12 and 3 files. **The base** is the tree of `6bd4c238e` (a clean scratch tree, `D:\ProbOS-worktrees\speech-hxi-scratch9`, whose `ui` tree equals that of `origin/main` `1863f13930e5`; the candidate's TA was copied over the base's tracked file for the red table, and the file was restored from the index afterwards: 0 entries left). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record; Vitest's own `Start at` line in each retained log is a few seconds later), and for `npx tsc -b` the stamp of the guarded wrapper's ledger (`tsc-guarded.csv`), written when the run ended; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1192` of the lane's files, the last two holding the two groups of B as their sections B-1 and B-2; the raw logs are in `C:\Users\seang\AppData\Local\Temp\hxi-capped\`, copied to `capped-b9` of the lane's files). Each run was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (15:29:09Z) | exit 0 (25.3 s, peak 1,566 MB) |
| The red table (TA over the base's code, 15:29:15Z) | **A: 15 run, 9 failed and 6 passed**, exit 1 (4.5 s, peak 330 MB), with no hang and no `not wrapped in act` line, each failure at the assertion the contract names (a note that the row should show is missing: the four runs of N-1 at TA line 236 of the candidate's file, then N-2 at 244, N-3 at 273, N-4 at 285, N-5 at 300 and N-6 at 317); the 6 runs that pass on the base are the file's 6 earlier runs |
| Green on the candidate (15:29:34Z) | **A 15 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (4.0 s, peak 347 MB) |
| B on the base (15:29:53Z and 15:30:21Z) | **123 passed** (15 files in two groups; 23.2 s and 13.7 s, peaks 426 and 517 MB), 8 `stderr |` headers, 12 `not wrapped in act` lines in 3 files (7 in `PerceptionLivePanel.sourceBindings`, 4 in `PerceptionLivePanel.cameraBindings` and 1 in `PerceptionLivePanel.modeSection`) |
| B on the candidate (15:30:45Z and 15:31:14Z) | **123 passed** (15 files in two groups; 23.1 s and 12.9 s, peaks 406 and 479 MB), each file's passed, failed and skipped counts equal to the base's, the same 8 headers and the same 12 act lines in the same 3 files |

### Campaign of record

The mutation campaign is the 14 rows of the contract's section 6 over a baseline of 15 runs (TA; every row runs that one file). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in a scratch work tree (`D:\ProbOS-worktrees\speech-hxi-camp9`) whose files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change of `useCameraMultiplexerStore.ts` (rows 1 to 12) or of `PerceptionLivePanel.tsx` (rows 13 and 14) that the cases its cell names are to kill. **It ran once, as 15 runs (the baseline and 14 rows) from 15:36:24Z to 15:38:17Z (the stamps of the runs' logs): the baseline passed 15 of 15, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 346 to 366 MB, 3.5 to 3.9 s each).** The record is `campaign-bf1192.json` in the lane's files (the runner's log is `campaign-run.log`; the base tree is `6bd4c238e`; the campaign copy of the contract, `contract-r2-campaign.md`, differs from revision 2 only in the killer cells of rows 1 to 5, where the labels are written without quotes for the runner). Row 1 sets the first note to an empty text in place of the no-answer text (it is written without a bar, and an empty note shows nothing), and only N-1 [no answer] and N-4 fail; rows 2 and 3 take away the status from the note and return early on a refusal, which fail the three other runs of N-1 and the later cases that read a note (8 and 6 runs fail); rows 4 and 5 take the status or the parse of the body as the confirmation, and only N-1 [not ok] and N-1 [not JSON] fail; rows 6 to 11 each fail one case: N-2 (the old note kept while the next change runs), N-3 (a late failure of an earlier change speaks), N-4 (one member's change drops the others' notes), N-6 (a late confirmation takes the newer entry's place) and N-5 twice (a read, and a clear, that drop the notes); row 12 stores a camera that was not confirmed and fails 10 runs, among them the existing U-2; row 13 shows one member's note to all, which only N-4 sees; and row 14 draws the line with another role, which fails 9 runs because the cases read the alerts of the row.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 15 runs | none (baseline) | none | 15 passed (15) | none |
| 1 | `ui/src/store/useCameraMultiplexerStore.ts` | N-1 [no answer], N-4 | 2 failed, 13 passed (15) | **N-1**, **N-4** |
| 2 | `ui/src/store/useCameraMultiplexerStore.ts` | N-1 [refused] | 8 failed, 7 passed (15) | **N-1**, N-2, N-3, N-4, N-5, N-6 |
| 3 | `ui/src/store/useCameraMultiplexerStore.ts` | N-1 [refused] | 6 failed, 9 passed (15) | **N-1**, N-2, N-3, N-4, N-5, N-6 |
| 4 | `ui/src/store/useCameraMultiplexerStore.ts` | N-1 [not ok] | 1 failed, 14 passed (15) | **N-1** |
| 5 | `ui/src/store/useCameraMultiplexerStore.ts` | N-1 [not JSON] | 1 failed, 14 passed (15) | **N-1** |
| 6 | `ui/src/store/useCameraMultiplexerStore.ts` | N-2 | 1 failed, 14 passed (15) | **N-2** |
| 7 | `ui/src/store/useCameraMultiplexerStore.ts` | N-3 | 1 failed, 14 passed (15) | **N-3** |
| 8 | `ui/src/store/useCameraMultiplexerStore.ts` | N-4 | 1 failed, 14 passed (15) | **N-4** |
| 9 | `ui/src/store/useCameraMultiplexerStore.ts` | N-6 | 1 failed, 14 passed (15) | **N-6** |
| 10 | `ui/src/store/useCameraMultiplexerStore.ts` | N-5 | 1 failed, 14 passed (15) | **N-5** |
| 11 | `ui/src/store/useCameraMultiplexerStore.ts` | N-5 | 1 failed, 14 passed (15) | **N-5** |
| 12 | `ui/src/store/useCameraMultiplexerStore.ts` | N-1 | 10 failed, 5 passed (15) | **N-1**, N-2, N-3, N-5, N-6, U-2 |
| 13 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | N-4 | 1 failed, 14 passed (15) | **N-4** |
| 14 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | N-1 | 9 failed, 6 passed (15) | **N-1**, N-2, N-3, N-4, N-5, N-6 |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1190-bf-1191-bf-1192-the-hxi-batch-9-20261231` at `f3a331441` (its `ui` subtree `144746219251bb40846f191eca704db3da3194d1`; against `origin/main` `1863f13930e5` (the merge of batch 8's pull request #2356), whose `ui` subtree is `10c045679675a34894b19ac6559e9741ec91dc69`, seven `ui/` paths differ). The merge of `origin/main` `d18492278a50` into the batch branch (the main lane's pull request #2357, merged at 15:51:46Z, which holds no `ui/` path: its `ui` subtree is still `10c045679675`), made after this run (the merge commit `c46cdb1f5`, 15:57:28Z), leaves the batch's `ui` subtree at `144746219251`; that does not make this run a measurement of the merged tree: four test files of the suite (`BridgeFaults.test.tsx`, `ownedStepsApi.test.ts`, `ApprovalWave.test.tsx` and `IntentSurface.bf812.test.tsx`) start a Python process with the work tree's `src` on `PYTHONPATH`, and the merge brought in changes under `src/` (seven files, among them `src/probos/cognitive/cognitive_agent.py`, which `ownedStepsApi.test.ts` imports); the pull request's CI runs the whole UI suite on the merge ref. `npx tsc -b` on the tree at `f3a331441`: exit 0 (23.8 s, peak 1,562 MB; the ledger `tsc-guarded.csv`, 15:42:05Z). The whole suite ran in three shards of one worker each through the orchestrator's runner, started together with the type check (the host had 32 logical processors and no gate of either lane), after the start note on the coordination issue (`8258499046`) and each after a read of that issue (shards at 15:41:44Z, 15:41:44Z and 15:41:44Z; the commit charges read at their starts: 63.1%, 63.1% and 63.1%): **628 files, 7,748 passed and 1 skipped** (shard 1: 210 files and 2,429 passed, 504.4 s, peak 1,401 MB; shard 2: 209 files and 2,800 passed, 535.1 s, peak 1,250 MB; shard 3: 209 files and 2,519 passed and 1 skipped, 487.9 s, peak 1,443 MB). The base is that `ui` subtree `10c045679675`, on which the whole-suite run of the previous batch measured **628 files, 7,729 passed and 1 skipped**; this batch adds 19 runs and no file (BF-1190 6 runs, BF-1191 4 runs and BF-1192 9 runs, each in an existing file), and 628 files and 7,729 + 19 passed are the measured 628 and 7,748. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page.** None: the contract gives no browser row, because the change is one line of text under a control that, by reading, stays mounted and enabled and whose focus is expected to stay (focus retention was not measured in a browser), no request is new, and a failed request rejects in the browser as in the double. The change was tested in jsdom only, and not against the real vessel.

### Review

- **Contract:** round 1 NOT READY (four P4 text findings, `Size findings` 0; all verified and adopted as revision 1), round 2 (a delta review by the same reviewer) NOT READY (one P4 text finding, `Size findings` 0; repaired as revision 2); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run. No round 3, under the lane's rule for text-only repairs.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 12,069 bytes), run on the staged diff (index tree `ba35cfb571cec7a08b4b7e97e6804ff0662bc35a`; no test, build, browser or server was started by it): **NOT READY with one P4 finding of ordinary reach in the contract's text and none in the code, `Size findings` 0:** the sentence about timers said that the reads and the panel start none, and the panel's roster read goes through `requestResource`, which sets a 15 s deadline with `setTimeout` and clears it when the read ends (`resourceState.ts:14`, `:102-105`, `:115`). I read those lines and confirmed it, and repaired the sentence as revision 3 (committed separately before the batch merge); the code did not change, so the staged tree and its hashes stand. The reviewer derived the first failing assertion of each new run on the base from the base's code (the same lines that the red run then showed), read the vessel's route and store for each status (`perception.py:658-660, 702-732`, `crew_profile.py:644-646, 666-698`, `auth.py:52-72`), counted 20 external `setState` calls on the store (11 partial merges and 9 replacements from `getInitialState`, none that leaves the panel without `lastChange`) and found no module mock of it.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates): the four rows of the contract's section 9: (1) a SOURCES button or a MODE button whose write fails says nothing (P3, ordinary reach: `setSources` and `setMode` end without a word, `useSourceBindingsStore.ts:65-74` and `usePerceptionModeStore.ts:105-113`); (2) for the main lane (vessel): a camera binding that could not be written stays in the running vessel (P4, reach: the profile store cannot write: the route sets `camera_device_id` on the profile that the store holds and answers 500 on the error of `update` without putting the old id back, `perception.py:713-723`, `crew_profile.py:644-646, 666-670`; a restart brings the old one); (3) an earlier change of camera that is confirmed after a newer one takes its place in the select (P4, reach not shown); and (4) the perception stores and the frame uploads send no crew-scope token (P3, vessels with a crew-scope token only: plain `fetch` in `useCameraMultiplexerStore.ts`, `useSourceBindingsStore.ts`, `usePerceptionModeStore.ts`, `useCameraStream.ts` and `useScreenStream.ts`; F312 is the same gap in the settings snapshot). Row F478 is repaired by this change. #2034 stays open.
