# BF-1222 -- A member whose list of sources is not known has no SOURCES buttons

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01

**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2027-01-02, in three rounds of the contract review. Revision 1 (44 hunks) after round 1 (ten findings: one P2, six P3, two P4 and one size): the counter that the first draft added, which made a read ask again, discarded a newer valid read (P2), so the Architect replaced it with a log of the confirmed writes; the row now says `not known. Press REFRESH DEVICES.` (the note keeps its text); the state table names its predicate; the unchanged-behaviour lines speak of the same known lists; the new cases assert that a read has ended and end with the full request ledger; the vessel's third skip is named; the trackers are named as shared; and the recap section was deleted. Revision 2 (28 hunks) after round 2 (five findings: two P2 regressions of revision 1's log, which overwrote a valid arriving list with `undefined` and discarded a newer state that another window had written; two P3, a repeated-press explanation that had lost BF-1201's condition and an envelope predicate that was broader than the code; and one P4), under the lane's decision that the contract has no guard at all: the base's race between an older read and a confirmed press stays on F491, whose amendment now says what REFRESH DEVICES's added reach costs. The production blocks are SS-1, SS-2, SS-7 and PL-1 to PL-3, and the guard's cases L-8 and L-9 and its mutation rows are gone. Round 3 (a delta review by the same reviewer) found no blocker and no size finding.

**Status:** revision 2, after round 2 of the contract review
**Issue:** #2034. It stays open.
**Closed by this change, after the merge:** F503 (section 9).
**Depends on:** BF-1201 and BF-1215 (the same store and test file; merged).
**Tests:** 15 new runs and 1 removed, in 1 existing file.
**Tree of every anchor:** `HEAD:ui` = `5bb4b0948ebbc94b02f51c363ee8e13f5e07a0c2` (read at `911f5fbed00e2d7be9e58b70791d5dfe3de1a741`). Blobs: SS `b08cbf4cde8b7197e7b5e370b5537e528e6e5e71`, PL `f69d4d70b36b1684860dd702a0a8ac96f2a98e0f`, TA `f1f29c696c099ee4ffcc258854bb054f274858ae`. The orchestrator re-anchors on the tree the batch is built on, and records the sha256 of the three files.

## 0. Scope

Settings, Perception, SOURCE BINDINGS: what a member's SOURCES row shows, and what a press does, while the page knows no list for him. UI only.

**Short names:** **SS** `ui/src/store/useSourceBindingsStore.ts`; **PL** `ui/src/components/settings/sections/PerceptionLivePanel.tsx`; **TA** `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.unconfirmedWrites.bf1201.test.tsx`. Read only: **CS** `ui/src/store/useCameraMultiplexerStore.ts`; **RP** `src/probos/routers/perception.py`; **CP** `src/probos/crew_profile.py`.

**Other changes**
- Batch 17: `git diff --name-only origin/main...HEAD -- ui` lists eleven paths. SS, PL and TA are not among them.
- BF-1221 (`ThreadSidebar.tsx`) and BF-1223 (`IntentSurface.tsx`): no shared production file. The trackers are shared.

| Blocks | New runs | On the base | Mutation rows | Whole suite, this change alone on the read tree |
|---|---|---|---|---|
| SS-1, SS-2, SS-7, PL-1 to PL-3, TA-1 to TA-3 | 15 (and 1 removed) | 14 fail, 1 passes | 1 to 8 | 634 files, 8,006 passed, 1 skipped (predicted) |

## 1. Problem

When the page has no list of sources for a member, PL takes both sources as his list (PL:437), so CAMERA and SCREEN both show as pressed. A press while no change of his waits then sends a list computed from both (SS:110-113). With only the camera stored, such a press of CAMERA sends `["screen"]`. The vessel takes the list as a whole (RP:771-824), so if it stores it, the press has changed both sources without a word.

The comments call this the vessel's default (SS:25, PL:435-436). It is not: that default is a list, which the vessel sends (the second row of the table).

**What the vessel sends, by reading.** Both reads answer from the running vessel's memory at that moment.

| Member | `GET /api/perception/cameras` (RP:663-689) | `GET /api/perception/sources` (RP:742-768) |
|---|---|---|
| crew, with a profile that has a `perception` | his camera id, or `""` | his list |
| the same, and no list was ever stored | as above | `["camera", "screen"]` (CP:366-369, 395) |
| the same, and his list is empty | as above | `[]` |
| a stored name that is no source | as above | the list without that name (CP:380) |
| not crew, without a profile, or with one whose `perception` is None | left out (RP:679-683) | left out (RP:758-762) |
| the loop throws | 200 with the members so far (RP:685-689) | the same (RP:764-768) |

So two complete answers from the same registry and profiles hold the same members. A row without a list can come from a read that is pending or failed, from a loop that threw, or from a change of the crew between the two reads.

**Reach.** Ordinary, not measured in a browser. PL is mounted only in Settings (`SettingsMain.tsx:305`, `SettingsPanel.tsx:125`), in the full HXI (`App.tsx:149`).

## 2. Solution

**The rule.** Without a list for a member, his row shows `not known. Press REFRESH DEVICES.` (below: `not known`) in place of the two buttons, and `toggleSource` sends nothing for him.

**REFRESH DEVICES reads the sources too.** It is the table's button for reading again. On the base only opening the table reads the sources (PL:74-79).

His row is on screen. Unless the table's row says so, he does nothing, no read or write lands, and no change of his waits.

| State of his list | Base | Now |
|---|---|---|
| the page knows no list for him: `bindings[agentId]` is undefined. For example no read has succeeded yet, or the last one had no list for him, and no press for him has been confirmed since | both on; CAMERA sends `["screen"]` (PL:437, SS:110-113) | `not known`, no button |
| `not known`, then a read with his list lands | the buttons turn to that list | the buttons come, with that list |
| REFRESH DEVICES | does not read the sources (PL:398) | reads them |
| his newest change has no answer yet, and a read leaves him out; then that write ends | both on; a confirmed write shows its list, any other leaves its note (SS:92-104) | `not known`; a confirmed write brings the buttons with its list, any other leaves `not known` and its note |

**The text** stands where the buttons stand, in the same row, size and dim color as `SOURCES:`. It has no `role`: it describes a state and not the result of a press, as the table's other state lines do (PL:415-432, 524-532).

### Limits

- The text gives no cause, and it also shows while the first read has no answer yet.
- A member whom every answer leaves out cannot be changed here.
- A read has no deadline. If it hangs, REFRESH DEVICES or opening the table again sends another.
- Lists from reads and from confirmed presses are applied in the order in which they come, as on the base (SS:69, 93-95). So a read that began before a press and is answered after its confirmation can put the older list back, and of two reads that overlap the one answered last counts. REFRESH DEVICES is one more way to start such a read. The page cannot tell which list is newer (F491).
- In the last row of the table, the note's "press again" has no button to go to. The row above the note names REFRESH DEVICES.
- If a read takes the list away while one of his buttons has the focus, the focus is lost with the button (by reading).

### Rejected

- **Two disabled buttons with a title.** Each would still have to show on or off, which the page does not know.
- **One text for each cause.** It needs a state for each read, and what he can do is the same.
- **REFRESH DEVICES as it is.** After a failed read only closing and opening the table would read again, and nothing says so.
- **REFRESH DEVICES reads the sources only while a row has no list.** When both first reads failed there is no row yet, so the rows would come without lists and need a second press.
- **A guard that keeps a confirmed list when a read's answer comes** (for the whole answer, as the camera store does at CS:65-66, or for each member). The answer can hold a later change from another window, and such a guard discards it.
- **Another text for the note.** The row above it already names REFRESH DEVICES.
- **A read before the press.** The table already reads when it opens, and a read that hangs would hold the press.

## 3. The change

### SS: the store

**SS-1**

```
<<<<<<< SEARCH
   *  Absent key means "default: see all sources" (server-side default). */
  bindings: Record<string, string[]>;
=======
   *  BF-1222 (#2034 F503): undefined for a member means that the page knows no list for him. It is not the vessel's default. */
  bindings: Record<string, string[]>;
>>>>>>> REPLACE
```

**SS-2**

```
<<<<<<< SEARCH
  /** Ask for the opposite of what this source's button shows; POST the updated list. */
  toggleSource: (agentId: string, source: SourceName) => Promise<void>;
=======
  /** Ask for the opposite of what this source's button shows; POST the updated list. With no list known for the member, send nothing. */
  toggleSource: (agentId: string, source: SourceName) => Promise<void>;
>>>>>>> REPLACE
```

**SS-7**

```
<<<<<<< SEARCH
    // BF-1215: the button shows the list that was confirmed or read last, or both sources when none is known. The press turns over
    // what it shows. The other sources stay as the newest change that waits has them, or as the buttons show them when none waits.
    const { bindings, unanswered } = get();
    const shown = bindings[agentId] ?? [...ALL_SOURCES];
=======
    // BF-1215: the press turns over what the button shows. The other sources stay as the newest change that waits has them, or as
    // the buttons show them when none waits.
    // BF-1222 (#2034 F503): with no list known for the member the panel draws no button for him, and nothing is sent.
    const { bindings, unanswered } = get();
    const shown = bindings[agentId];
    if (!shown) return;
>>>>>>> REPLACE
```

### PL: the panel

**PL-1**

```
<<<<<<< SEARCH
              data-testid="perception-camera-bindings-refresh"
              onClick={() => { void refreshBindings(); setVisionReads((n) => n + 1); }}
=======
              data-testid="perception-camera-bindings-refresh"
              onClick={() => { void refreshBindings(); void refreshSourceBindings(); setVisionReads((n) => n + 1); }}
>>>>>>> REPLACE
```

**PL-2**

```
<<<<<<< SEARCH
              // AD-746 Layer 2: per-agent source bindings. Default
              // (absent key) = both sources; matches backend default.
              const agentSources = sourceBindings[agentId] ?? [...ALL_SOURCES];
=======
              // AD-746 Layer 2: per-agent source bindings. BF-1222 (#2034 F503): undefined when the page knows no list for the
              // member. His row then says so and has no buttons.
              const agentSources = sourceBindings[agentId];
>>>>>>> REPLACE
```

**PL-3**

```
<<<<<<< SEARCH
                    {ALL_SOURCES.map((src) => {
                      const isBound = agentSources.includes(src);
=======
                    {!agentSources && <span style={{ color: STROKE_DIM }}>not known. Press REFRESH DEVICES.</span>}
                    {agentSources && ALL_SOURCES.map((src) => {
                      const isBound = agentSources.includes(src);
>>>>>>> REPLACE
```

## 4. Tests

All in TA. It already has the route table, the held answers, the sources in `stored`, and a teardown that releases each held answer and fails a case that asked for an unlisted request.

**TA-1** (the header)

```
<<<<<<< SEARCH
 * SOURCES press keeps the changes that have no answer yet. The panel and the stores are real; the settings snapshot is seeded.
 * The doubles: `installRoutes` stands in for `fetch`, with fixed answers, the sources in `stored`, and `bind` and `setMode` for the
=======
 * SOURCES press keeps the changes that have no answer yet. BF-1222 (F503): a member whose list is not known has no SOURCES buttons.
 * The panel and the stores are real; the settings snapshot is seeded.
 * The doubles: `installRoutes` stands in for `fetch`, with fixed answers, the sources in `stored`, and `bind` and `setMode` for the
>>>>>>> REPLACE
```

**TA-2** (P-1 loses its fifth form, which expected the press that this change takes away)

```
<<<<<<< SEARCH
  it.each<[string, string[] | undefined, string[], string[]]>([
    ['off and off', BOTH, ['screen'], []],
    ['on and on', [], ['camera'], ['camera', 'screen']],
    ['on and off', ['screen'], ['screen', 'camera'], ['camera']],
    ['off and on', ['camera'], [], ['screen']],
    ['no list known', undefined, ['screen'], []],
  ])('P-1 [%s] the second of two quick presses holds the first', async (_name, start, one, two) => {
    stored = start === undefined ? { 'ezri-1': BOTH } : { ...stored, 'yeo-1': start };
    render(<PerceptionLivePanel />);
    await press(TABLE);
    expect(useSourceBindingsStore.getState().bindings['yeo-1'], 'premise: his list, as read').toEqual(start);
    expect([on(), sourceNotes()], 'premise: what the buttons show').toEqual([start ?? BOTH, []]);
=======
  // BF-1222: a fifth form, [no list known], expected a press without a list to send one computed from both sources. There is no such
  // press now (L-1 and L-2).
  it.each<[string, string[], string[], string[]]>([
    ['off and off', BOTH, ['screen'], []],
    ['on and on', [], ['camera'], ['camera', 'screen']],
    ['on and off', ['screen'], ['screen', 'camera'], ['camera']],
    ['off and on', ['camera'], [], ['screen']],
  ])('P-1 [%s] the second of two quick presses holds the first', async (_name, start, one, two) => {
    stored = { ...stored, 'yeo-1': start };
    render(<PerceptionLivePanel />);
    await press(TABLE);
    expect(useSourceBindingsStore.getState().bindings['yeo-1'], 'premise: his list, as read').toEqual(start);
    expect([on(), sourceNotes()], 'premise: what the buttons show').toEqual([start, []]);
>>>>>>> REPLACE
```

**TA-3** (the new cases)

```
<<<<<<< SEARCH
describe('BF-1201: the control', () => {
=======
describe('BF-1222: a member whose list of sources is not known', () => {
  const ROSTER = 'GET /api/crew/roster';
  const REFRESH = 'perception-camera-bindings-refresh';
  /** The whole text of a SOURCES row: without a list, and with the two buttons. */
  const UNKNOWN = 'SOURCES:not known. Press REFRESH DEVICES.';
  const BUTTONS = 'SOURCES:CAMERASCREEN';
  const FAILED: RouteSpec = { status: 500, body: { detail: 'x' } };
  const WITHOUT_HIM: RouteSpec = { body: { bindings: { 'ezri-1': ['camera'] } } };

  const row = (id = 'yeo-1'): string | null => screen.getByTestId(`perception-source-bindings-row-${id}`).textContent;
  const known = (): string[] | undefined => useSourceBindingsStore.getState().bindings['yeo-1'];
  /** A read of the sources has ended, with lists or without. */
  const ended = (): boolean => useSourceBindingsStore.getState().loaded;
  /** How often each was asked for: the cameras, the sources, the roster and a write of sources. */
  const asked = (): number[] => [READ_CAMERAS, READ_SOURCES, ROSTER, SOURCES].map((key) => installed().callsTo(key).length);

  async function openRows(): Promise<void> {
    render(<PerceptionLivePanel />);
    await press(TABLE);
  }

  it.each<[string, () => RouteHandler, boolean]>([
    ['no answer yet', () => hold({ body: { bindings: stored } }).route, false],
    ['refused', () => FAILED, true],
    ['not JSON', () => ({ text: '<html>' }), true],
    ['no answer', () => lost, true],
    ['left out', () => WITHOUT_HIM, true],
  ])('L-1 [%s] his row says so and has no button', async (_name, answer, done) => {
    installed().route(READ_SOURCES, answer());
    await openRows();
    expect([asked(), ended(), known()], 'premise: one read, which waits or has ended, and no list').toEqual([[1, 1, 1, 0], done, undefined]);

    expect([row(), sourceNotes()]).toEqual([UNKNOWN, []]);
  });

  it('L-2 without a list the store sends nothing', async () => {
    expect(useSourceBindingsStore.getState().bindings, 'premise: no list').toEqual({});
    await act(async () => { await useSourceBindingsStore.getState().toggleSource('yeo-1', 'camera'); });
    expect(asked()).toEqual([0, 0, 0, 0]);
  });

  it('L-3 the other members keep their buttons', async () => {
    installed().route(READ_SOURCES, WITHOUT_HIM);
    await openRows();
    expect(asked(), 'premise: one read').toEqual([1, 1, 1, 0]);
    expect([row(), row('ezri-1'), on('ezri-1')]).toEqual([UNKNOWN, BUTTONS, ['camera']]);

    await pressSource('screen', 'ezri-1');
    expect(bodies(SOURCES)).toEqual([{ agent_id: 'ezri-1', sources: ['camera', 'screen'] }]);
    expect([asked(), row(), row('ezri-1'), on('ezri-1')]).toEqual([[1, 1, 1, 1], UNKNOWN, BUTTONS, ['camera', 'screen']]);
  });

  it('L-4 the buttons come with the list, and a press starts from it', async () => {
    stored = { ...stored, 'yeo-1': ['camera'] };
    const first = hold({ body: { bindings: stored } });
    installed().route(READ_SOURCES, first.route);
    await openRows();
    expect([asked(), row()], 'premise: the read has no answer yet').toEqual([[1, 1, 1, 0], UNKNOWN]);

    await first.give();
    expect([row(), on()]).toEqual([BUTTONS, ['camera']]);
    await pressSource('camera');
    expect([asked(), bodies(SOURCES)]).toEqual([[1, 1, 1, 1], [{ agent_id: 'yeo-1', sources: [] }]]);
    expect([row(), on()]).toEqual([BUTTONS, []]);
  });

  it('L-5 an empty list is a list', async () => {
    stored = { ...stored, 'yeo-1': [] };
    await openRows();
    expect([asked(), known()], 'premise: an empty list was read').toEqual([[1, 1, 1, 0], []]);
    expect([row(), on()]).toEqual([BUTTONS, []]);

    await pressSource('screen');
    expect([asked(), bodies(SOURCES)]).toEqual([[1, 1, 1, 1], [{ agent_id: 'yeo-1', sources: ['screen'] }]]);
    expect(on()).toEqual(['screen']);
  });

  it('L-6 REFRESH DEVICES reads the sources again', async () => {
    stored = { ...stored, 'yeo-1': ['camera'] };
    installed().route(READ_SOURCES, FAILED);
    await openRows();
    expect([asked(), row()], 'premise: the first read failed').toEqual([[1, 1, 1, 0], UNKNOWN]);

    installed().route(READ_SOURCES, { body: { bindings: stored } });
    await press(REFRESH);
    expect(asked()).toEqual([2, 2, 2, 0]);
    expect([row(), on()]).toEqual([BUTTONS, ['camera']]);
  });

  it.each<[string, RouteHandler, string]>([
    ['refused', FAILED, BUTTONS],
    ['no answer', lost, BUTTONS],
    ['left out', WITHOUT_HIM, UNKNOWN],
  ])('L-7 [%s] what a later read does to a known list', async (_name, answer, text) => {
    await openTable();
    installed().route(READ_SOURCES, answer);
    useSourceBindingsStore.setState({ loaded: false }); // the next read sets it when it ends
    await press(REFRESH);
    expect([asked(), ended()], 'premise: the sources were read again, and that read ended').toEqual([[2, 2, 2, 0], true]);
    expect([row(), sourceNotes()]).toEqual([text, []]);
  });

  it.each<[string, RouteSpec, string, string[] | undefined, string[]]>([
    ['confirmed', { body: { ok: true, ...CAMERA_OFF } }, BUTTONS, ['screen'], []],
    ['refused', NO_STORE, UNKNOWN, undefined, [sourcesText(503)]],
  ])('L-10 [%s] a press that waits while a read leaves him out', async (_name, answer, text, list, notes) => {
    await openTable();
    const write = hold(answer);
    installed().route(SOURCES, write.route);
    await pressSource('camera');
    installed().route(READ_SOURCES, WITHOUT_HIM);
    await press(REFRESH);
    expect([asked(), bodies(SOURCES)], 'premise: one write waits, and the sources were read again').toEqual([[2, 2, 2, 1], [CAMERA_OFF]]);
    expect([row(), sourceNotes()]).toEqual([UNKNOWN, []]);

    await write.give();
    expect([asked(), row(), known(), sourceNotes()]).toEqual([[2, 2, 2, 1], text, list, notes]);
  });
});

describe('BF-1201: the control', () => {
>>>>>>> REPLACE
```

**On the base**

| Case | Runs | Base | First assertion that fails |
|---|---|---|---|
| L-1 | 5 | fail | the row's text: both buttons |
| L-2 | 1 | fail | one write was sent |
| L-3 | 1 | fail | his row has both buttons |
| L-4, L-6 | 2 | fail | the premise that holds `UNKNOWN` |
| L-5 | 1 | **pass** | none: it pins today's behaviour |
| L-7, L-10 | 5 | fail | the premise that counts two reads of the sources: the base has one |

TA has 45 runs: 31, less the fifth form of P-1, and 15 new. On the base 14 fail and 31 pass.

**Existing tests.** None but that form asserts the default. No case counts a read of the sources after REFRESH DEVICES: S-6 (TA:225) and P-8 (TA:456) close and open the table, so both stay at 2.

| File | What it gives for the sources | Effect |
|---|---|---|
| `PerceptionLivePanel.sourceBindings` | seeds a list before each look at a button | none; its press comes before any answer |
| `.bindingNotes.bf1153`, `.unbind.bf1183`, `.unnamedCameras.bf1162` | `{}` | the rows say `not known`; no case reads a button or that text; their REFRESH presses find the route listed |
| `cameraBindings.bf1154` | `{}` | L-3 presses REFRESH and counts no request |
| `.cameraBindings`, `SettingsFields.ad1312s3` | no list for the member | they read the camera select only |

**No browser row.** The change puts one short text in the place of two buttons, in a row that exists. It opens nothing and calls no focus. The row can be a few pixels lower without the buttons (by reading, not measured). No spec in `ui/e2e` opens this table (section 15).

## 5. Mutation table

8 rows. Each `old` occurs once in the final file. Killers are by reading, and other cases may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | SS | `const shown = bindings[agentId];` | `const shown = bindings[agentId] ?? [...ALL_SOURCES];` | L-2 |
| 2 | SS | `if (!shown) return;` | `if (!shown?.length) return;` | L-5 |
| 3 | SS | `if (!resp.ok) {` | `if (!resp.ok) { set({ bindings: {} });` | L-7 [refused] |
| 4 | PL | `void refreshSourceBindings(); setVisionReads(` | `setVisionReads(` | L-6 |
| 5 | PL | `const agentSources = sourceBindings[agentId];` | `const agentSources = sourceBindings[agentId] ?? [...ALL_SOURCES];` | L-1 |
| 6 | PL | `{!agentSources && <span style={{ color: STROKE_DIM }}>not known. Press REFRESH DEVICES.</span>}` | (none) | L-1 |
| 7 | PL | `{!agentSources && <span` | `{!agentSources?.length && <span` | L-5 |
| 8 | PL | `{!agentSources && <span` | `{true && <span` | L-4 |

- **Rows 1 and 5** are the base's default, in the store and in the panel. **Row 2** takes an empty list as not known in the store, **row 7** in the text.
- **Bounded.** Every row runs TA only. No row changes the dependencies of an effect or the identity of an action, and none adds a read.

The campaign runs once, on the reviewed tree. Its baseline is TA (45 runs). Record the base tree and the sha256 of SS, PL and TA.

## 6. Milestones

One Builder delegation, about 14 tool calls; stop and report at 20. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in SS, PL, TA or the route helper (`ui/src/__tests__/helpers/ad1378Routes.ts`) since the tree in the header goes to the Architect.
2. **Applies all blocks** in a scratch tree, records the three sha256, and runs `npx tsc -b` and the tables below. A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of TA (31 expected), of Run B and of the whole suite.

| Run | Files |
|---|---|
| A (1) | TA |
| B (11) | `PerceptionLivePanel.sourceBindings`, `.cameraBindings`, `.modeSection`, `.bindingNotes.bf1153`, `.unbind.bf1183`, `.unnamedCameras.bf1162`; `cameraBindings.bf1154`, `PerceptionParentChild`, `SettingsFields.ad1312s3`, `CameraLiveIndicator.perAgent`, `singleEntry.guard.ad1308` (it reads the sources) |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Act lines.** Count `not wrapped in act` for each file of both runs, on the base and on the candidate. BF-1215's Build notes record 0 for TA, and 7, 4 and 1 for `sourceBindings`, `cameraBindings` and `modeSection`. No rise is expected. A rise in any file goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 to TA-3 on the base; Run A | 45 run, 14 fail and 31 pass, each fail at the assertion of section 4, no hang |
| M2 | SS-1, SS-2, SS-7 and PL-1 to PL-3; Runs A and B | A 45 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 11's counts; 8 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 7. What does not change

- The requests: their addresses, methods, headers and the form of their bodies. The vessel.
- For the same known list, also an empty one, and the same waiting changes: what the two buttons show and the list that a press sends (BF-1215).
- The notes and their texts, the camera select, the MODE buttons and the reads when the table opens.
- A read that ends with an error status, a body that is not JSON or no answer keeps the lists that are known. An OK answer in JSON whose `bindings` is falsy, not an object or an array clears them (SS:59-62); the route sends none.

## 8. Enumeration

**The class:** the page's own default for a member whose list it was not given. `ALL_SOURCES`, tests left out, is used as a list in two places: SS:110 and PL:437. Both are repaired here. PL:548 draws the two buttons, and the other lines are the definition, its type and the import.

## 9. Follow-ups (not here)

**Closed by this change, after the merge: F503** (P3, ordinary reach). Its parts:

- **Two quick presses:** repaired by BF-1215.
- **No list is known:** repaired here, in the row and in the store. It covers a read that is pending or failed and an answer that leaves him out.
- **The evidence added at BF-1215's filing** (injected-only): a 200 without a truthy `ok` or without a list is not counted as a confirmation, and the note says so. The vessel's write route sends no such answer (RP:820-824). This is how the page is meant to count, so nothing is left to repair.
- **The order in which the vessel stores two writes:** not settled. It goes to F491.

**Amendment of F491** (P4, reach not shown; the row stays open):

- **One more way to the race of the sources' read** (the row already says that this read has no guard): a read that began before a press and is answered after its confirmation can put the older list back, and REFRESH DEVICES now starts such reads too. Section 2 says why there is no guard.
- **What stays for the sources:** an older write that is confirmed after a newer one still sets the buttons, and if the vessel stores two writes in the other order, it ends with the older list (from F503's first part). The page cannot tell which write was stored last.
- **Added evidence for the cameras:** the camera store also counts reads (CS:65-66), so an older read that answers first makes it drop a newer read's answer and ask again. If that read fails, the older bindings stay.

No new row, and nothing for the main lane.

## 10. Review brief and tracking

Verify these properties. Class each finding as ordinary reach or injected-only.

1. For every row of the table in section 2, under the premise stated above it, the row shows and a press sends what the table says, on the base and on the candidate.
2. No production path computes a list from both sources for a member without a list.
3. Lists from reads and from confirmed presses are applied in the order in which they come, as on the base. One press of REFRESH DEVICES sends one read of the sources, and nothing else adds one.
4. Fourteen of the 15 new runs fail on the base at the named assertion, and L-5 passes there. No run leaves an answer held, also when an assertion throws.
5. The three files compile under `strict`, and each `old` of section 5 occurs once in its final file.
6. The comments, the Limits, the pull request's text and the documents say what the code does.

**Tracking**

- **Number:** BF-1222, claimed on #2173 (`8290360931`). The orchestrator enumerates again before the commit.
- **ASCII only:** the DECISIONS entry, the PROGRESS entry, the Build notes and the pull request's text, apart from the em dashes of the two `## Era V` anchor lines below.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1222 -- A member whose list of sources is not known has no SOURCES buttons (<date>, #2034 F503)
- **The rule.** In Settings, Perception, the page does not guess a crew member's sources. While it knows no list for him, his row says "not known. Press REFRESH DEVICES." in place of CAMERA and SCREEN, and nothing is sent. An empty list is a list. The vessel's default is a list of both sources, so a missing list is not that default.
- **Reading again.** REFRESH DEVICES reads the sources too.
- **What it does not cover.** The text gives no cause, and it also shows while the first read has no answer yet. A member whom every answer leaves out cannot be changed there. Lists from reads and from confirmed presses are applied in the order in which they come, as before. So a read that began before a press and is answered after its confirmation can put the older list back, and REFRESH DEVICES is one more way to start such a read. The page cannot tell which list is newer. The order in which the vessel stores two writes is not settled either (F491).
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the lane's entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1222 (<date>), #2034 -- A member whose list of sources is not known has no SOURCES buttons.**`
  - It keeps the last bullet of the DECISIONS entry whole.
  - Remaining: `No new row. F503 (P3, ordinary reach) is ticked on #2034 after the merge. F491 stays open (P4, reach not shown) and is amended: REFRESH DEVICES is one more way to start a read whose older list can replace a confirmed press.`
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 11. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: a crew member whose sources are not known has no sources buttons`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1222: a member whose list of sources is not known has no SOURCES buttons (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1222 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In Settings, Perception, when the page had no list of sources for a crew member, CAMERA and SCREEN both showed as on, and a press could send a list computed from that guess. With only the camera stored, pressing CAMERA could ask for the screen alone.
  - Now his row says "not known. Press REFRESH DEVICES." and has no buttons until the page has his list. REFRESH DEVICES reads the sources too.
  - What it does not do: it gives no reason why the list is not known, and it does not settle the order of two changes at the vessel. As before, a read that began before a press and is answered after its confirmation can put the older list back, and REFRESH DEVICES is one more way to start such a read.
  - Tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite with this change alone on the read tree, predicted: **634** files, **8,006** passed, 1 skipped (the measured base: 634 files, 7,992 passed, 1 skipped). On the batch tree, add 14 passed and no file to its own base, which the orchestrator measures again.

## 12. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 8 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 11, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 10.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Prior Art and Blind Spots

**Internal.** Adopted: the camera table's line "The camera bindings have not been read." as the precedent for saying that nothing is known. Rejected: the camera store's guard (section 2). **External.** None searched: this is the local bookkeeping of one store.

**Blind spots that the row does not name:** nothing but opening the table read the sources again; an old answer after REFRESH DEVICES; a write that waits while a read leaves the member out.

## 15. Verified Against Codebase (2027-01-01, tree `911f5fbed`)

| Claim | Line |
|---|---|
| the store's read, write and press | SS:50-74, 75-105, 106-114 |
| the default in the panel, the buttons, the note | PL:435-437, 548-574, 576 |
| the table's reads; REFRESH DEVICES | PL:74-79; 396-414 |
| the camera store's guard; it keeps its map after a failed read | CS:37-38, 52, 65-66, 97; 56-64 |
| the two reads of the vessel, their skips and their catches | RP:663-689, 742-768 |
| the write takes the whole list; its 200 | RP:771-824; 820-824 |
| a member's default list; names that are no source are dropped; the store answers from memory | CP:366-369, 395; 380; 644-646 |
| the doubles and the teardown | TA:48-67, 105-133 |
| `strict` is on, and a missing key is not in the type | `ui/tsconfig.json:14`, no `noUncheckedIndexedAccess` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| only PL and SS are production users of the store and its buttons | `useSourceBindingsStore`, `toggleSource`, `perception-source`, `perception/sources` over `ui` | 9 files: PL (the press: PL:67, 557), SS and 7 test files |
| no browser spec uses the table | `PerceptionLive`, `perception-camera`, `perception-source`, `SOURCE BINDINGS`, `perception/sources` over `ui/e2e/*.ts` | 0 |
| no test reads SS or PL by name as text | `PerceptionLivePanel.tsx`, `PerceptionLivePanel?raw`, `useSourceBindingsStore.ts`, `useSourceBindingsStore?raw` over `ui` | 0 |
| the number is not used | `BF-1222` over `prompts`, `ui/src`, `docs/development` and the two trackers; `git log --all --grep=BF-1222` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V ` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser.
