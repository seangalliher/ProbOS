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

## Build notes

Built on 2027-01-02 (clock times below are UTC, written with `Z`, and are all of 2027-01-02, from the first contract review at about 03:20Z to the slice commit at 06:03:58Z; the Architect drafted the contract on 2027-01-01, the lane's local date, by its provenance line), in the work tree `D:\ProbOS-worktrees\speech-hxi-f240` on the branch `fix/bf-1222-a-member-whose-list-of-sources-is-not-known-has-no-sources-buttons-20270102`, cut from `aeeb0282478a9f181be5be27e3c6839d65b873b1` (`aeeb02824`: the merge of batch 17's pull request #2377 into `origin/main` at 03:37:42Z, the merge commit's own committer time reading 03:37:41Z; its `ui` tree is `5bb4b0948ebbc94b02f51c363ee8e13f5e07a0c2`, the `ui` tree that this contract anchors on: its "Tree of every anchor" line says that it was read at `911f5fbed00e2d7be9e58b70791d5dfe3de1a741`, a commit with the same `ui` tree), and merged, with the batch's other slice (BF-1222 and BF-1223 are its two), into the batch branch `fix/bf-1222-bf-1223-the-hxi-batch-18-20270102`, cut from `73ceb4b3fcaab36e6830073b71b25ac2ae9e1ab5` (`origin/main` after the main lane's pull request #2379 merged on 2027-01-02 at 06:16:24Z; that merge changes 42 paths over `aeeb02824`, none under `ui/`, `scripts/`, `.github/`, `docker/` or `desktop/`, and its `ui` tree is `5bb4b0948ebbc94b02f51c363ee8e13f5e07a0c2`, the same as the slices' base) by two merge commits (`f433237c47aa` for BF-1222 and `eac16efd5696` for BF-1223, in that order, both made at 06:23:25Z; the batch's `ui` tree is `21ec0d5fdffefac19ee182c1543bfb98f29a49bf`, which differs from `5bb4b0948ebb` only by the 5 `ui/` paths of the two items; no merge conflict arose). The draft pull request #2380 (opened at 06:23:58Z) ran its CI on the head of the two merges, `eac16efd5696`, before the documents. One change for #2034: **BF-1222**: A member whose list of sources is not known has no SOURCES buttons. It is the part of row F503 of #2034 that BF-1215 (batch 16) left unrepaired, and the contract, which lists F503's parts in its section 9, has this change tick the row after its own merge. UI and documents only; no new AD number, no vessel change. The numbers BF-1218 to BF-1223 were claimed for the HXI lane on #2173 (`8290360931`), BF-1222 among them. The orchestrator enumerated the BF numbers again on 2027-01-02 at 06:27Z, before the documents (`enum_bf_numbers.py <tree> --floor 1200`; the record is `bf-enum-b18-0627z.txt` in the lane's files, and `bf-enum-b18-0627z-commits.txt` and `bf-enum-b18-0627z-notes.txt` list the commits and the notes of #2173 that name the numbers BF-1221 to BF-1223): the git subjects of all refs and the prompt files of every work tree name BF-1222 and BF-1223 only for this batch's own changes (six commits by their subjects: for each of BF-1222 and BF-1223 the contract commit, the code commit and the merge commit; and the two contracts) and BF-1221 in none, and the highest number in each of these two sources is BF-1223; no issue title names a number above BF-1158 and no row of the roadmap's Bug Tracker one above BF-927; and nine notes of #2173 name these numbers (three of this lane, its claim `8290360931` and its END notes `8294282001` and `8297960662`, and six of the main lane: its START notes `8291025461`, `8294986937` and `8298580575` and its MERGED notes `8292615567`, `8296471794` and `8300691146`, which name them as this lane's), none giving one to another work item (the range BF-1218 to BF-1223 was claimed for the lane in `8290360931`; the highest number named on #2173 is BF-1224, in the main lane's notes, which keep BF-1203, BF-1210, BF-1217 and BF-1224 and higher for themselves and name BF-1218 to BF-1223 as this lane's). Counts are the contract's sections 0, 4, 5, 6 and 11 (it numbers its mutation table 5 and its milestones 6, where the lane's form has 6 and 7) and the orchestrator's records.

### What was built

Short names, as in the contract's section 0: **SS** `ui/src/store/useSourceBindingsStore.ts` (the store) and **PL** `ui/src/components/settings/sections/PerceptionLivePanel.tsx` (the panel), the two files that change; **TA** `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.unconfirmedWrites.bf1201.test.tsx`, the existing test file that grows; and, read only, **CS** `ui/src/store/useCameraMultiplexerStore.ts`, **RP** `src/probos/routers/perception.py` and **CP** `src/probos/crew_profile.py`. A reference such as SS:112 is a line of that file; the contract's references are the base's, and the text says "on the candidate" where a line is the slice's (TA lines are the candidate's).

- **The contract** `prompts/bf-1222-a-member-whose-list-of-sources-is-not-known-has-no-sources-buttons.md` (545 lines as committed; the LF copy of the final text in the lane's files, `contract-final-lf.md`, is 35,656 bytes, sha256 `DB5E155AEEA35055B8566CEC83566416A67E5AF3F721506D50D7632B41264458`, and the committed blob is the same bytes): drafted by `claude-architect` (Opus 5.6) on 2027-01-01 and revised by it, at the orchestrator's requests, and by the orchestrator on 2027-01-02, in three rounds of the contract review and two revisions, as its provenance line counts them: revision 1 (44 hunks) after round 1, revision 2 (28 hunks) after round 2, and a round 3 (a delta review by the same reviewer) that found no blocker and no size finding, so that no revision followed (the next three bullets). Its status line reads "revision 2, after round 2 of the contract review". The committed text is revision 2 (34,130 bytes, 543 lines) plus its provenance line and one blank line, and nothing else (the two files compared line by line). The draft (revision 0) was 36,465 bytes and 641 lines (sha256 `8B4AA749DAEECEA645DC828C3B1E3BCA492D2272D00095A1991234810D8919B6`) with 10 production blocks, 3 test blocks, 17 new runs and 12 mutation rows; revision 1 (38,470 bytes, 655 lines) had the same counts; revision 2 has 6 production blocks (SS-1, SS-2, SS-7 and PL-1 to PL-3), 3 test blocks (TA-1 to TA-3), 15 new runs and 8 mutation rows. The contract depends on BF-1201 and BF-1215 (the same store and test file; merged). By its section 0, SS, PL and TA are in none of batch 17's eleven changed paths (the command that lists them, `git diff --name-only origin/main...HEAD -- ui`, listed eleven paths when the contract was written; the code review's record notes that on the base, where batch 17 is merged, it lists 0, so that census is not current evidence, and that the pinned anchors still match), and the other changes of the lane that its section 0 names, BF-1223 of this batch among them, share no production file with it; the two trackers are shared. The contract was committed once, in its final form, before the code, as `d1999f57c491c45594641194cadf575b66d9a168` at 05:22:35Z (it adds the prompt only, 545 insertions; its `ui` tree is the base's; its message is `commit-contract.msg.txt` in the lane's files). The block checker reads the contract against the base's `ui` tree (`5bb4b0948ebbc94b02f51c363ee8e13f5e07a0c2`), not against the branch's own tree, and read the committed contract CLEAN there (6 production blocks, 3 test blocks, 1 tracker block, 10 SEARCH/REPLACE pairs, 0 new files, 8 mutation rows); the three base blobs that the contract's header names (SS `b08cbf4cde8b7197e7b5e370b5537e528e6e5e71`, PL `f69d4d70b36b1684860dd702a0a8ac96f2a98e0f` and TA `f1f29c696c099ee4ffcc258854bb054f274858ae`) are the blobs of `aeeb02824`. The DECISIONS entry is the contract's own (its section 10, block DC-1, with the build's date in the place of `<date>`); the orchestrator pastes it with the build's date, in the documents commit and not in the slice commit. The roadmap gets no row. For this change alone on the read tree the contract predicts 634 files and 8,006 passed with 1 skipped (predicted, not measured: its measured base was 634 files, 7,992 passed and 1 skipped, and this change adds 15 runs and removes 1); on the batch tree the contract has it add 14 passed and no file to that tree's own base (also a prediction), which the orchestrator measures again.
- **Round 1 and revision 1.** Revision 1 (44 hunks, by the Architect, in `architect-r1-hunks.out.txt`: session `471512d6-412c-45c3-a8e1-bebd900fe4e6`, stamped 04:29:12Z; its request is `architect-r1-hunks.req.md`) followed round 1 (a read-only reviewer, agent `dffe4368-deb3-4fa6-891a-7a8bf8718d63`, about 03:20Z, 3,603 s, on the draft; verbatim report `review-contract-r1-report.txt`: ten findings, one P2, six P3, two P4 and one size; NOT READY; `Size findings` 1). The orchestrator verified F1, F8 and F9 by reading and gave the other seven to the Architect as the reviewer's hypotheses, to confirm from the code before repairing; all ten were adopted. F1 (P2, ordinary reach, a regression of the draft): the draft added a guard against an older read, a counter of confirmed writes and answered reads that made a read ask again when it had moved, and a newer valid answer of the sources was then discarded when an older read answered first (the page could show the older list although it had received a successful read that showed the newer one: SS-3 to SS-6); the Architect replaced it with a log of the members of confirmed writes, with which a member whose write was confirmed since a read began keeps what the page has for him when that read's lists arrive, and no read asks again (revision 2 removed it: the next bullet). F2 (P3, a regression): the retained note "If the buttons do not show your choice, press again." asks for buttons that the change removes, because after a write waits a read can leave the member out; the Architect differed from the reviewer's repair, a changed note: the note keeps its text ("press again" is right whenever there are buttons, and a new text would turn 12 existing runs red on the base), and the row now says `not known. Press REFRESH DEVICES.`, which also helps after a failed first read, where there is no note. F3 (P3, text): the table of states stood on read history and not on its predicate (`bindings[agentId]` is undefined, and no press for him has been confirmed since), and its last row needed the condition that the waiting write is his newest change. F4 and F5 (P3, text): the claims that a chain of reads ends and that an overtaken read asks again, which fell away with the counter (the Architect deleted those sentences and did not qualify them). F6 (P3, text): the statement of what does not change covered what the guard changed, and now speaks of the same known lists. F7 (P3, tests): L-1's premises also held while its request was still pending, and L-3 and L-10 ended with no full count of requests; L-1 and L-7 now assert whether the read has ended (`loaded`), and L-3 and L-10 end with the full count. F8 (P4, text): the vessel's table left out its third skip (a profile whose `perception` is None). F9 (P4, text): "no shared file" was false for the two trackers, which every slice edits. F10 (size, P4): section 14 was a recap of evidence that other sections held, and was deleted.
- **Round 2, the lane's decision and revision 2.** Revision 2 (28 hunks, by the Architect, in `architect-r2-hunks.out.txt`: session `965e18cc-2b11-4ada-bfd2-8973b76db168`, stamped 05:07:51Z; its request, `architect-r2-hunks.req.md`, quotes round 2's findings) followed round 2 (a delta review of revision 1 by the same reviewer; brief `review-contract-r2-brief.md`, 12,611 bytes; 101 minutes across the two rounds by the request's account; NOT READY with five findings, two P2, two P3 and one P4, and `Size findings` 0 (that count is recorded only in the orchestrator's handoff file); the report was not saved as a file, and what else is known of it is in the request, which says that it resolved the ten findings of round 1 in substance and that all five new findings were about the replacement guard or the sentences around it). N1 (P2, ordinary reach, a regression of revision 1's log): its merge could overwrite a valid arriving list with `undefined` (a write confirmed, a read that leaves the member out, then an older read that answers with a list for him). N2 (P2, ordinary reach, a regression): the log discarded a newer state that another window had written (a read starts, this window's write confirms B, another window writes C, the read answers C, and B is put in its place where the base applies C). N3 (P3, text): the new explanation of a repeated press had lost BF-1201's condition (the same press sends the same list while that member's bindings have not changed). N4 (P3, text): the envelope and preservation claims were broader than their predicates (the code clears the map only when `json?.bindings` is falsy, not an object, or an array). N5 (P4, reporting): the Architect had written that revision 1 "gets shorter", and it had grown from 36,465 to 38,470 bytes (nothing in the contract to repair). **The lane's decision for the round was that the contract has no guard** (the Architect's option A of round 1): the client cannot tell an older snapshot from a newer one, so every guard that keeps a confirmed list over an arriving answer loses something that the base keeps (the draft's counter discarded a newer valid read, and revision 1's log discarded a newer vessel state and overwrote a list with `undefined`), and the reviewer had said that the no-guard design preserves the base's read semantics and leaves its existing race on F491. Revision 2 returns to that design: SS-3 to SS-6, the Solution's rule "A confirmed press stays", the guard's cases L-8 and L-9 and its four mutation rows are deleted, and the block ids and case ids of the others stay (so the new cases are L-1 to L-7 and L-10); N1 and N2 are moot; N3 is repaired by deleting the explanation; N4 by stating the top-level predicate once (section 7) and deleting the preservation promises; N5 needed no hunk. What REFRESH DEVICES's added reach costs is stated in the Limits, the DECISIONS entry, F491's amendment, the PROGRESS entry (in a short form) and the pull request's text. The Architect chose design A over C (REFRESH DEVICES does not read the sources, and only opening the table does, as on the base): C keeps the same race at the table's opening and leaves a failed first read without a button to recover with, and A only adds one more way into a race that F491 already holds (line 3901 of the lane's dump of #2034, `dump-2034-b17g.txt`, says that the sources' read has no guard). Its no-guard table has the page showing A, a read R1 made before the vessel stored B, a read R2 made after it, and W the confirmation of B, and gives what the page shows after each event: W, R1, R2: B, A, B; R1, W, R2: A, B, B; R1, R2, W: A, B, B; W, R2, R1: B, B, A; R2, W, R1: B, B, A; R2, R1, W: B, A, B (the page ends on A only when R1 comes last, as on the base). In its own sweep of revision 1's sentences it also narrowed three: two said that a crew member with no stored choice has a list (false for a member without a profile, whom the vessel leaves out), and one said that the store sends nothing (only `toggleSource` holds back). Against revision 1 the oracle's SS, TA and DECISIONS.md changed and PL did not (`hashes.json` of `oracle-r1` and `oracle-r2`).
- **Round 3, and no further revision.** Round 3 (a delta review of revision 2 by the same reviewer; brief `review-contract-r3-brief.md`, 8,747 bytes; the report was not saved as a file) found no blocker and no size finding: READY with no finding and `Size findings: 0`, by the contract's commit message, and its provenance line says the same in other words. So no revision followed and no round-three brake was needed. Its brief named what to check: that N1 to N5 are resolved; that the no-guard table re-simulates and that the Limits, the DECISIONS entry, F491's amendment, the PROGRESS line and the pull request's text all say the same, with REFRESH DEVICES's added reach stated once and consistently; that no fragment of SS-3 to SS-6 survives and SS-7 follows SS-2; each hit of `press again|same choice|asks for the same`; the top-level predicate of section 7 against the code of `refresh`; the three narrowed sentences; TA after the deletion of L-8 and L-9 (no binding, helper, import or constant that only they used may remain) and the counts; and that each `old` of the 8 rows occurs once in the final files. The brief also records the block checker's reading of revision 2 on the tree at `911f5fbed` (`D:\ProbOS-worktrees\speech-hxi-aud15`, whose `ui` tree is the base's): CLEAN, 10 SEARCH/REPLACE pairs in 10 blocks (SS-1, SS-2, SS-7, PL-1 to PL-3, TA-1 to TA-3 and DC-1), 8 mutation rows, no new file.
- **BF-1222: A member whose list of sources is not known has no SOURCES buttons.** By the contract's section 1 and by reading, on the base: PL took both sources as the list of a member for whom the page knows none (`const agentSources = sourceBindings[agentId] ?? [...ALL_SOURCES];`, PL:437), so his SOURCES row drew CAMERA and SCREEN both as on, and a press that came while no change of his waited sent a list computed from the same guess (`const shown = bindings[agentId] ?? [...ALL_SOURCES];`, SS:110-113): with only the camera stored, pressing CAMERA sent `["screen"]`, and since the vessel takes a list as a whole (RP:771-824), if it stored it the press had changed both sources without a word. The comments called the guess the vessel's default (SS:25, PL:435-436), which it is not: that default is a list, which the vessel sends. The page knows no list for a member (`bindings[agentId]` is undefined) when no read of the sources has succeeded yet, or the last one had no list for him, and no press for him has been confirmed since: a read that is pending or failed, a loop that threw, or a change of the crew between the two reads. Now a missing list means "not known". PL-3 draws the text `not known. Press REFRESH DEVICES.` in the place of the two buttons (PL:548 on the candidate, with the buttons drawn only when a list is known, PL:549): the text stands where the buttons stood, in the same row, size and dim color as `SOURCES:`, and has no `role`, because it describes a state and not the result of a press, as the table's other state lines do (PL:415-432 and 524-532 on the base). PL-2 takes the default out of `agentSources` (PL:437), with a new two-line comment. SS-7 puts an early return, `if (!shown) return;` (SS:112 on the candidate), in the place of the default, so `toggleSource` computes and sends nothing when the page knows no list for the member; SS-1 and SS-2 change the notes on `bindings` and on `toggleSource` (the note on `bindings` said that an absent key means the vessel's default: it now says that the page knows no list for the member, and that this is not the vessel's default). An empty list is still a list: its row draws both buttons off, and a press sends the list with that source added. PL-1 makes REFRESH DEVICES also read the sources (PL:398): it is the table's button for reading again, and on the base only opening the table read them (PL:74-79), so after a failed read only closing and opening the table would have read again, and nothing said so. No request, URL or store field changes: `refresh` and `setSources` of SS are the base's (the code review's record: equal to HEAD's), and the one new request is one more read of the sources for each press of REFRESH DEVICES. The contract's table of states (its section 2) has 4 rows, each with the base and the candidate: no list known (both on, and CAMERA sends `["screen"]`; now `not known` and no button); `not known`, then a read with his list lands (the buttons turn to that list; now the buttons come, with that list); REFRESH DEVICES (it does not read the sources; now it does); and his newest change has no answer yet while a read leaves him out, then that write ends (both on, and a confirmed write shows its list while any other leaves its note; now `not known`, and a confirmed write brings the buttons with its list while any other leaves `not known` and its note).
- **Reach.** Ordinary, by reading, not measured in a browser: Settings, Perception, the expanded source-binding row. PL is mounted only in Settings, for its Perception section (`SettingsMain.tsx:305`, `SettingsPanel.tsx:125`), in the full HXI (`App.tsx:149`; checked again on the slice commit). The row shows `not known` for a member whom the page has no list for: while the first read of the sources has no answer yet, after a read that failed, and after a read that leaves him out. Only SS and PL are production users of the store and its buttons (the contract's section 15: `useSourceBindingsStore`, `toggleSource`, `perception-source` and `perception/sources` over `ui` give 9 files, PL, SS and 7 test files; round 1 counted 50 lines on the contract's read tree, and the code review 56 lines on the candidate), and the one production caller of `toggleSource` is the press at PL:558 on the candidate.
- **The vessel's side,** by reading (the contract's section 1; RP and CP): `GET /api/perception/cameras` (RP:663-689) and `GET /api/perception/sources` (RP:742-768) both answer from the running vessel's memory at that moment (CP:644-646). For crew with a profile that has a `perception`, the cameras read gives his camera id or `""`, and the sources read gives his list: `["camera", "screen"]` when no list was ever stored (CP:366-369, 395), so that default is a list and not a missing one; `[]` when his list is empty; and the list without a name that is no source (CP:380). A member who is not crew, has no profile, or has one whose `perception` is None is left out of both reads (RP:679-683, 758-762), and if the loop throws, both answer 200 with the members so far (RP:685-689, 764-768). So two complete answers from the same registry and profiles hold the same members, and a row without a list can come from a read that is pending or failed, from a loop that threw, or from a change of the crew between the two reads. The write takes the list as a whole, and its 200 is at RP:820-824 (RP:771-824).
- **Limits,** as the contract states them: the text gives no cause, and it also shows while the first read has no answer yet; a member whom every answer leaves out cannot be changed here; a read has no deadline (if it hangs, REFRESH DEVICES or opening the table again sends another); lists from reads and from confirmed presses are applied in the order in which they come, as on the base (SS:69, 93-95), so a read that began before a press and is answered after its confirmation can put the older list back, and of two reads that overlap the one answered last counts, REFRESH DEVICES is one more way to start such a read, and the page cannot tell which list is newer (F491); in the last row of the table of states, the note's "press again" has no button to go to, and the row above the note names REFRESH DEVICES; and if a read takes the list away while one of his buttons has the focus, the focus is lost with the button (by reading).
- **Rejected,** as the contract says: two disabled buttons with a title (each would still have to show on or off, which the page does not know); one text for each cause (it needs a state for each read, and what he can do is the same); REFRESH DEVICES as it is (after a failed read only closing and opening the table would read again, and nothing says so); REFRESH DEVICES reading the sources only while a row has no list (when both first reads failed there is no row yet, so the rows would come without lists and need a second press); a guard that keeps a confirmed list when a read's answer comes, for the whole answer as the camera store does at CS:65-66 or for each member (the answer can hold a later change from another window, and such a guard discards it); another text for the note (the row above it already names REFRESH DEVICES); and a read before the press (the table already reads when it opens, and a read that hangs would hold the press).
- **The class and the prior art.** The contract's enumeration (its section 8: the page's own default for a member whose list it was not given; `ALL_SOURCES` over `ui`, tests left out) finds it used as a list in two places, SS:110 and PL:437, both repaired here; PL:548 draws the two buttons, and the other lines are the definition, its type and the import. On the candidate `[...ALL_SOURCES]` is on 0 lines of `ui` (the code review's count, and `git grep` on the slice commit gives the same), and `ALL_SOURCES` remains on 7 lines in 3 files: SS:15-16 (the definition and its type), PL:14 and 549 (the import and the buttons' map) and 3 lines of TA (the code review: "SS 2, PL 2, TA 3"). Its section 13 adopts the camera table's line "The camera bindings have not been read." as the precedent for saying that nothing is known, rejects the camera store's guard (its section 2), and searched no external source ("the local bookkeeping of one store"); it names three blind spots that the row does not: nothing but opening the table read the sources again (repaired here by REFRESH DEVICES), an old answer after REFRESH DEVICES (F491's amendment), and a write that waits while a read leaves the member out (L-10).
- **The files.** Production (2): SS (115 to 117 lines, +7 and -5: SS-1 and SS-2 change two notes, and SS-7 rewrites the press's comment and puts the early return in the place of the default, at SS:111-112 on the candidate) and PL (796 to 797 lines, +6 and -5: PL-1 the handler of REFRESH DEVICES, PL:398; PL-2 `agentSources` without the default and its comment, PL:435-437; PL-3 the text and the buttons' condition, PL:548-549): six blocks in two files. Tests (1 existing file): TA (475 to 597 lines, +127 and -5; no other test file changes). TA-1 names BF-1222 in the header comment. TA-2 takes the fifth form, `no list known`, out of the table of P-1 (it expected the press that this change takes away, a press with no list known that sent a list computed from both sources), so P-1 is a table of four and its lines no longer speak of an undefined start. TA-3 adds a describe of 15 runs, "BF-1222: a member whose list of sources is not known", before the describe "BF-1201: the control": L-1 (a table of five: the read has no answer yet, is refused, is not JSON, has no answer, or leaves him out; his row says `not known. Press REFRESH DEVICES.`, has no button and shows no note), L-2 (without a list the store sends nothing), L-3 (the other members keep their buttons, and a press on one of them sends its list), L-4 (the buttons come with the list when a held read answers, and a press starts from it), L-5 (an empty list is a list: its buttons are both off and a press sends the list with the source added; it passes on the base, where it pins today's behaviour), L-6 (REFRESH DEVICES reads the sources again after a failed read, and the buttons come with the list), L-7 (a table of three, what a later read does to a known list: an error status or no answer keeps the buttons, and an answer that leaves him out takes them away) and L-10 (a table of two, a press that waits while a read leaves him out: his row says `not known`, and when the write ends, a confirmed one brings the buttons with its list and no note, and a refused one leaves `not known` and its note). The ids L-8 and L-9 are not used (they were the guard's cases, deleted in revision 2). The new cases use TA's own doubles (the file's header: the panel and the stores are real, the settings snapshot is seeded, and `installRoutes` stands in for `fetch` with fixed answers and the sources in `stored`), held answers that the teardown releases and a teardown that fails a case that asked for an unlisted request; each case states its premise first, and the 6 constants and 5 helpers that the describe adds (`ROSTER`, `REFRESH`, `UNKNOWN`, `BUTTONS`, `FAILED`, `WITHOUT_HIM`; `row`, `known`, `ended`, `asked`, `openRows`) each have a use (the code review's count of the eleven). Three paths in all, 140 insertions and 15 deletions (the slice commit `72ebea6e21257ba6684fd1ad9723f6b8120d1d2d` at 2027-01-02 06:03:58Z, tree `ba4e33a0dc7796d40af7da0dc5e201b6eff59195`, whose `ui` tree is `12413e5126ff6b6097b067dd4acb162a2140e214`; its message is `commit-slice.msg.txt` in the lane's files); no file is added.
- **Existing tests,** as the contract's section 4 reads them: only the fifth form of P-1 asserted the default, and it is the one removed run. No case counts a read of the sources after a press of REFRESH DEVICES: S-6 and P-8 of TA close and open the table, so their counts stay at two. Of the neighbouring files, `PerceptionLivePanel.sourceBindings` seeds a list before each look at a button and presses before any answer; `.bindingNotes.bf1153`, `.unbind.bf1183` and `.unnamedCameras.bf1162` give `{}` for the sources, so their rows now say `not known`, no case reads a button or that text, and their REFRESH presses find the route listed; `cameraBindings.bf1154` gives `{}`, and its own case L-3 presses REFRESH and counts no request; `.cameraBindings` and `SettingsFields.ad1312s3` give no list for the member and read only the camera select. Run B below ran all eleven.
- **The files equal the oracle's files by sha256** (the files that the contract's blocks emit; the oracle also holds `DECISIONS.md`, which is not in the slice). The Builder was `build-bf1222`, a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test, type check or build in its brief (`builder-apply-brief.md` in the lane's files: "in this delegation you run no test, no type check and no build at all"): in one delegation, with 27 tool calls (its brief set about 18 and a stop at 28; the contract's section 6 says about 14 and a stop at 20), it applied the contract's 9 blocks by hash, 6 production (SS-1, SS-2, SS-7, PL-1, PL-2, PL-3) and 3 test (TA-1, TA-2, TA-3), the brief asking for M1, the test blocks, and then M2, the production blocks. The orchestrator compared the sha256 of all three files with the oracle's `final` itself (status, digest, line endings and `git diff --cached --check`) and staged by path, and the pre-commit check (`precommit_check_b12.py`, about 05:26Z, RESULT OK: the staged files equal the oracle's `final`) compared them again: SS `ADEA1B4FB5679E7AC3D717EF162E2C6014D41E788CDD442E7EDFF3C08D332BA3` (the base's is `FD4B64FEDCA95438A14EDE67F41517F6F1C33720129B6EFCAC1CFCFF3C3084D0`), PL `22F5BA3E72C38DE0ECF86C902B3972001741C5BE38964BC57B19B020C9F70291` (the base's `3D2BFE76B3B53D8AB27594A4762BB45622665F4D0781FDBCD646806E44CC834E`) and TA `89240B682D6A758DD8CC09BBF5A89728A01EC0758A422346DA156F9EE173403F` (the base's `C438DE7EB91710B44CDC21548F4ABF09F40466ECCEFF5CA43A906F6C3145596C`), all with CRLF line endings (`oracle-final\hashes.json` in the lane's files; the oracle's `DECISIONS.md` is `51E2C5F498B427EA8984A91EE9457B3A61010E32279791D9F42D010058864556`, the base's `C1EE4C8A710707917A4B4505FA13AD4B352AC2500A64AA56B79E70BC1A10A0C0`). The oracle's `final` is that of revision 2: PL's is also that of revision 1 (PL changed once, in revision 1: the text of the row), while SS, TA and DECISIONS.md differ in each of the revisions (`oracle-r0`, `oracle-r1` and `oracle-r2` in the lane's files). The committed blobs are SS `b327e8770ad81b43ea241688ea3c2835be1c739d`, PL `deeaaacccef1f895c85d0df8bbebe944b39bad32` and TA `5462ec7152fc261dfd75c49643cc5c97b395be37`. The index tree at the pre-commit check was `ba4e33a0dc7796d40af7da0dc5e201b6eff59195` (PL +6 -5, SS +7 -5, TA +127 -5), the tree of the slice commit, and `git diff --cached --check` was clean (the code review read that staged index and ran the whitespace check too: exit 0).
- **Not changed,** as the contract's section 7 lists: the requests (their addresses, methods, headers and the form of their bodies) and the vessel; for the same known list, an empty one included, and the same waiting changes, what the two buttons show and the list that a press sends (BF-1215); the notes and their texts, the camera select, the MODE buttons and the reads when the table opens; and `refresh` and `setSources` of SS. A read that ends with an error status, a body that is not JSON or no answer keeps the lists that are known, and an OK answer in JSON whose `bindings` is falsy, not an object or an array clears them (SS:59-62 on the base; the route sends none). What is new on the wire is one read of the sources for each press of REFRESH DEVICES: the contract's review properties say that one press sends one read of the sources and nothing else adds one, and the code review found 2 production call sites of `refreshSourceBindings()`, the opening of the table and REFRESH DEVICES, which calls it once and keeps `setVisionReads`.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time). They ran after the end of the other lane's gate (its END note, comment `8300190975` on #2173, 2027-01-02 05:51:02Z), after the code review (started at about 05:28Z, 706 s) and before the slice commit, each step preceded by a read of #2173 (no new comment since that note) and a commit-charge check (at most 75%; the five readings were 64.8%, 64.7%, 65.0%, 64.5% and 67.9%). The chain's record is `host-chain-b18-run1.log` (BF-1222's five steps from 05:51:31Z to 05:54:12Z by its stamps; it then ran the five steps of BF-1223). Run definitions: **A** = TA (1 file, 45 runs: the 30 that the file kept and the 15 new ones); **B** = the 11 neighbouring files of the contract's section 6 (93 runs; the file list is `runs.json`): `ui/src/__tests__/PerceptionLivePanel.sourceBindings.test.tsx` (4 runs), and in `ui/src/components/settings/sections/__tests__/` `PerceptionLivePanel.cameraBindings.test.tsx` (4), `PerceptionLivePanel.modeSection.test.tsx` (3), `PerceptionLivePanel.bindingNotes.bf1153.test.tsx` (12), `PerceptionLivePanel.unbind.bf1183.test.tsx` (15) and `PerceptionLivePanel.unnamedCameras.bf1162.test.tsx` (10), then `ui/src/hooks/__tests__/cameraBindings.bf1154.test.tsx` (22), `ui/src/components/settings/__tests__/PerceptionParentChild.test.tsx` (6), `ui/src/components/settings/__tests__/SettingsFields.ad1312s3.test.tsx` (10), `ui/src/components/perception/__tests__/CameraLiveIndicator.perAgent.test.tsx` (3) and `ui/src/navigation/__tests__/singleEntry.guard.ad1308.test.ts` (4; a scan of source text). **The base** is `D:\ProbOS-worktrees\speech-hxi-red15` (a clean work tree at `aeeb02824`, whose `ui` tree `5bb4b0948ebb` is this branch's base; the candidate's TA, a tracked file there, was copied over the base's for the red table and the tree was restored afterwards: `base tree restored: 0 entries left` at 05:52:31Z in the chain's log); the candidate's runs are in the work tree `D:\ProbOS-worktrees\speech-hxi-f240`, on the contract's commit `d1999f57c` with the candidate's three files staged (the slice commit, made after the runs, holds that tree). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record) and, for `npx tsc -b`, the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1222` of the lane's files; the raw logs, which name the cases and the failing assertions, are named by the `log=` field of each record, under `C:\Users\seang\AppData\Local\Temp\hxi-capped\`). **The figures below are from runs on the final files:** SS, PL and TA equal the oracle's `final` by sha256 (the orchestrator compared all three with the oracle, the pre-commit check compared the staged files again, and the campaign's dry pass passed its hash checks). Each run of the figures was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (05:51:40Z) | exit 0 (27.5 s, peak 1,530 MB) |
| The red table (TA over the base's code, 05:52:17Z) | **A: 45 runs in 1 file, 14 failed and 31 passed**, exit 1 (5.8 s, peak 428 MB), not killed by the cap, with no `stderr \|` header and no `not wrapped in act` line; the 14 that fail are the new runs L-1 (all 5), L-2, L-3, L-4, L-6, L-7 (all 3) and L-10 (both), each at the assertion of the contract's section 4: L-1 at TA:500 (`expect([row(), sourceNotes()]).toEqual([UNKNOWN, []])`, after its premise held: the row reads `SOURCES:CAMERASCREEN` where the `not known` line was expected), L-2 at TA:506 (`expect(asked()).toEqual([0, 0, 0, 0])`: it receives `[0, 0, 0, 1]`, one write of the sources), L-3 at TA:513 (his row has both buttons), L-4 at TA:525 and L-6 at TA:549 (the premises that hold `UNKNOWN`: the row has the buttons), and L-7 at TA:566 and L-10 at TA:580 (the premises that count two reads of the sources, where the base has one: L-7 receives `[[2, 1, 2, 0], false]` where `[[2, 2, 2, 0], true]` was expected, so the read has not ended either, and L-10 receives `[2, 1, 2, 1]` where `[2, 2, 2, 1]` was expected); the 31 that pass are the 30 retained runs and L-5, which pins today's behaviour by design |
| Green on the candidate (05:52:37Z) | **A: 45 passed**, with no `stderr \|` header and no `not wrapped in act` line (5.4 s, peak 360 MB) |
| B on the base (05:52:58Z) | **93 passed** (11 files; 26.5 s, peak 444 MB), 8 `stderr \|` headers (2 in `PerceptionLivePanel.cameraBindings.test.tsx`, 5 in `PerceptionLivePanel.sourceBindings.test.tsx` and 1 in `PerceptionLivePanel.modeSection.test.tsx`) and 12 `not wrapped in act` lines in those 3 files (7 in `PerceptionLivePanel.sourceBindings.test.tsx`, 4 in `PerceptionLivePanel.cameraBindings.test.tsx` and 1 in `PerceptionLivePanel.modeSection.test.tsx`: their baselines, as BF-1215's Build notes record them) |
| B on the candidate (05:53:38Z) | **93 passed** (11 files; 25.5 s, peak 434 MB), each file's passed, failed and skipped counts equal to the base's (none failed or skipped), the same 8 headers in the same 3 files (5,938 characters of stderr on each side) and the same 12 act lines in the same 3 files (7, 4 and 1), so the candidate adds no act line in any file, and TA has none on either side: the contract's reading that no rise is expected holds |

### Campaign of record

The mutation campaign is the 8 rows of the contract's mutation table (its section 5: rows 1 to 3 in SS, rows 4 to 8 in PL) over a baseline of 45 runs (TA; every row runs that one file: `campaign-spec.json` holds 8 rows, 45 base runs, SS and PL as the files that the rows change and TA as the test, which is its default). The header line of the runner's table reads "none (baseline: the four test files of the campaign)": that wording is the tool's template; the baseline here is the one test file of the slice, and the table below says so. **It ran on a campaign copy of the contract, and not on the committed file.** The campaign runner reads the mutation table between the headings `## 6. Mutation table` and `## 7. Milestones`, and this contract numbers those sections 5 and 6, so the chain's first attempt (`campaign-chain-b18-run1.log`, 05:58:20Z to 05:58:33Z) stopped at its dry step with `ValueError: substring not found` (the chain's note: "STOP: the dry run exited 1"; `campaign_slice exit 12`), and nothing ran. The second attempt (`campaign-chain-b18-run2.log`, 05:59:26Z to 06:02:33Z for this slice) ran on `contract-campaign-lf.md` in the lane's files, a copy of the final contract (35,656 bytes, 545 lines, sha256 `14895B3DA6EE01DCA1AC4F03DD69E80A0C4D7B8E3692F7CCD7032FBA4C9AA1DD`) in which only those two headings are renumbered (`## 5. Mutation table` became `## 6. Mutation table` and `## 6. Milestones` became `## 7. Milestones`; a line-by-line comparison with the final contract gives those two lines and no other): the committed contract is unchanged, and the table's rows are the contract's (the orchestrator changed no cell or column: revision 1 rewrote the draft's rows 3 to 6, the four rows of its guard, and changed the `old` cell of the row that deletes the text, to carry the new text of the row, and revision 2 removed the four rows of the guard, so the 8 rows are the draft's rows 1, 2 and 7 to 12, renumbered). The campaign runs one process at a time through the guarded wrapper (one worker, a memory cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f240`, at the contract's commit `d1999f57c` with the candidate's three files staged; the slice commit, made afterwards, holds that tree): the cases file `cases-cand.json` was read at 05:59:33Z from the output of the candidate's Run A (the `log=` file of its record: 45 runs under 28 ids), and the runner's dry pass (05:59:38Z in the chain's log; nothing run) read the 8 rows, found every `old` once in its file, found every named killer in its row's cell with runs in the cases file and its title in TA (row 3's killer `L-7 [refused]` matched to the one run of that name, and the killer `L-1` of rows 5 and 6 to its 5 runs), and passed its hash checks. Each row is a one-line `old` to `new` change of SS or PL that the cases its cell names are to kill; the campaign was preceded by a read of the coordination issue at 05:59:44Z (no new comment since `8300190975`) and a commit-charge check (68.3%). **It ran once, as 9 runs (the baseline and 8 rows), from 05:59:44Z to 06:02:32Z by the chain's log, the wrapper's processes starting from 05:59:52Z (the baseline) to 06:02:23Z (row 8) by the stamps in the names of their logs (the host's local time, converted), each taking 5.3 to 5.6 s with a peak of 361 to 389 MB: the baseline passed 45 of 45, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap or timed out; the tree held its 3 staged files only after the campaign.** The record is `campaign-bf1222.json` in the lane's files (the runner's log is `campaign-run.log`, the table `campaign-table.md`, and the chain's log `campaign-chain-b18-run2.log`, which also holds BF-1223's campaign). The killers are by reading, as the contract says: each named case fails with its row applied, and others may fail too; a red from a transform error is not a kill; none survived. The last column names cases, and a case can stand for several failed runs: L-1 is a table of five, L-7 of three and L-10 of two. Row 1 gives the store the base's default again (`bindings[agentId] ?? [...ALL_SOURCES]`): L-2 fails first at TA:506, where a write is sent, and no other case fails. Row 2 takes an empty list as not known in the store: L-5 fails first at TA:541 (no write is sent for its empty list), with P-1 [on and on], which starts from an empty list, at TA:343, and P-6 at TA:423, two cases that BF-1215 wrote. Row 3 makes a read that ends with an error status clear the known lists: L-7 [refused] fails first at TA:567, the row's text, after its premise at TA:566 holds, and the other two runs of L-7 pass (the row changes the branch for an error status only). Row 4 takes the read of the sources out of REFRESH DEVICES (the base's handler): L-6 fails first at TA:553 (the count of requests after the press lacks the second read of the sources), and the 3 runs of L-7 (TA:566) and the 2 of L-10 (TA:580) fail at the premises that count it, as on the base. Rows 5 and 6 give the panel the base's default, and delete the text, so that a member without a list has the buttons or nothing: the same 11 runs fail in both, L-1 (all 5) at TA:500, L-3 at TA:513, L-4 at TA:525 and L-6 at TA:549, the lines at which the red table failed, and L-7 [left out] at TA:567 and L-10 (both) at TA:581, one assertion after the premises at which the red table failed. Row 7 takes an empty list as not known in the panel: L-5 fails first at TA:538 (an empty list shows the text where both buttons were expected), and so does L-4 at TA:531, because its press leaves an empty list. Row 8 shows the text in every row, beside the buttons too: L-4 fails first at TA:528, and with it L-3 (TA:513), L-5 (TA:538), L-6 (TA:554), L-7 [refused] and [no answer] (TA:567) and L-10 [confirmed] (TA:584). The contract bounds the table: every row runs TA only, and no row changes the dependencies of an effect or the identity of an action, or adds a read, so none can loop.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 45 runs | none (baseline) | none | 45 passed (45) | none |
| 1 | `ui/src/store/useSourceBindingsStore.ts` | L-2 | 1 failed, 44 passed (45) | **L-2** |
| 2 | `ui/src/store/useSourceBindingsStore.ts` | L-5 | 3 failed, 42 passed (45) | **L-5**, P-1, P-6 |
| 3 | `ui/src/store/useSourceBindingsStore.ts` | L-7 [refused] | 1 failed, 44 passed (45) | **L-7** |
| 4 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | L-6 | 6 failed, 39 passed (45) | L-10, **L-6**, L-7 |
| 5 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | L-1 | 11 failed, 34 passed (45) | **L-1**, L-10, L-3, L-4, L-6, L-7 |
| 6 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | L-1 | 11 failed, 34 passed (45) | **L-1**, L-10, L-3, L-4, L-6, L-7 |
| 7 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | L-5 | 2 failed, 43 passed (45) | L-4, **L-5** |
| 8 | `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | L-4 | 7 failed, 38 passed (45) | L-10, L-3, **L-4**, L-5, L-6, L-7 |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53259784474`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), on the draft pull request #2380 (opened at 06:23:58Z only for this CI run, so that the whole suite does not occupy the shared host) whose head is the batch branch `fix/bf-1222-bf-1223-the-hxi-batch-18-20270102` at `eac16efd56961a70284dc5c71a1bbe83887ef1b8` (its `ui` subtree is `21ec0d5fdffefac19ee182c1543bfb98f29a49bf`; against `origin/main` `73ceb4b3fcaab36e6830073b71b25ac2ae9e1ab5` and its `ui` subtree `5bb4b0948ebbc94b02f51c363ee8e13f5e07a0c2`, five `ui/` paths differ, the production and test paths of the two items). The job ran on GitHub's merge ref of that head into `origin/main` (`edbad08a9310e2c19e774722790cd30a004ac989`, made at 06:23:59Z over `73ceb4b3f`; its tree `6eaccb4092272a40b5833db1514e287b1e2ee03e` is the head's own). **`npm run test` read 634 test files passed and 8,014 tests passed with 1 skipped (8,015 in all) in 480.63 s (Vitest's `Start at` 06:24:55), and `npm run build` ran its type check and the Vite build to the end (`built in 38.41s`): the job's conclusion is success (06:24:03Z to 06:34:02Z).** The base is the previous batch's measured suite on the same base `ui` subtree (`5bb4b0948ebb`, the CI run `53225138154` of pull request #2377 at its head `9ebe6cf3e`: 634 files, 7,992 passed and 1 skipped); this batch adds no test file and 22 runs in two existing files (BF-1222 15 new runs and 1 removed in `PerceptionLivePanel.unconfirmedWrites.bf1201.test.tsx`, so 14 more, and BF-1223 8 new runs in `IntentSurface.cardAnswers.bf1150.test.tsx`), and 634 files and 7,992 + 14 + 8 passed are the measured 634 and 8,014. No test failed. The retained record is `ci-ui-tests-b18.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path.

**The page.** The contract has no browser row (its section 4, "No browser row"): the change puts one short text in the place of two buttons, in a row that exists; it opens nothing and calls no focus; the row can be a few pixels lower without the buttons (by reading, not measured). No spec in `ui/e2e` opens this table: the contract's section 15 records a search for `PerceptionLive`, `perception-camera`, `perception-source`, `SOURCE BINDINGS` and `perception/sources` over `ui/e2e/*.ts` that found 0, so no browser spec has to be run for it. The new cases were tested in jsdom only, and the contract gives the Captain no live check. Two things that no test covers are in the record: the layout of the row in a narrow panel (the code review did not check it; its record says that PL:535-548 allows the row to wrap) and the loss of the focus when a read takes a member's list away while one of his buttons has it (the contract's Limits, by reading).

### Review

- **Contract:** three rounds and two revisions, with no round-three brake. Each reviewer was a read-only `Diff Reviewer` on `gpt-6.1-sol` (agent `dffe4368-deb3-4fa6-891a-7a8bf8718d63` for round 1, and the same reviewer for rounds 2 and 3, whose briefs say that they are follow-ups of the same task; briefs `review-contract-r1-brief.md`, `review-contract-r2-brief.md` and `review-contract-r3-brief.md` of 14,467, 12,611 and 8,747 bytes), a different model family from the Architect that drafted and revised the contract. Round 1 (about 03:20Z, 3,603 s, on the draft; ten findings, one P2, six P3, two P4 and one size; NOT READY; `Size findings` 1): all ten adopted as revision 1, in 44 hunks (the bullet "Round 1 and revision 1" above lists them). Round 1 also held, by reading: the missing-key repair itself (no list known: `SOURCES: not known`, no button, nothing sent); the vessel premise (both reads answer from the vessel's memory, two complete traversals of the same registry and profiles hold the same members, and that is no guarantee for a failed or changing traversal); the consumers of REFRESH DEVICES (`rg -n "perception-camera-bindings-refresh" ui/src ui/e2e`: 7 lines in 5 files, one production line and six lines in four test files; every fetch double accepts the extra sources read, and S-6 and P-8 of TA close and open the table and do not press REFRESH DEVICES); the 31 runs that TA held, simulated on the oracle (the fifth form of P-1 alone lacks the member's list); the act counts of Run B's files, 93 runs and 12 act lines, which are BF-1215's retained records and not a fresh measurement; that held answers are released in the `afterEach` and that the roster reader's 15,000 ms deadline is cleared at `resourceState.ts:115`; the mutation table (12 rows, each of the 11 distinct `old` patterns once); F503's parts and F491; and the tracker and pull request rules (ASCII except the two `## Era V` anchor lines, a 69-character title, 0 matches in the body search). It did not verify native browser focus, painting or layout, the act counts, allocations or latency, the live vessel's state or the order in which it stores writes, and it ran no test, type check, mutation campaign, block checker, server or browser. Round 2 (a delta review of revision 1; five findings, two P2, two P3 and one P4; NOT READY; `Size findings` 0, recorded only in the orchestrator's handoff file): repaired as revision 2, in 28 hunks, under the lane's decision that the contract has no guard (the bullet "Round 2, the lane's decision and revision 2" above); by the request's account it held, by reading, the guard's simulations for the pairs of reads, L-8 and L-9 request by request (L-9 passes on the base and on revision 1), the mutation rows (12, each `old` once), the 44 hunks, the census (50 lines in 9 files; REFRESH DEVICES's 7 lines in 5 files), the act counts (none expected), the ASCII and pull request rules, and the count of 12 existing runs that assert the note's text. Round 3 (a delta review of revision 2; READY with no finding; `Size findings: 0`): no revision followed. The reviewers read files, searched and ran read-only commands and arithmetic; no test, type check, build, campaign, browser or server was started by them (the round-1 report lists what it did not verify, and the briefs of rounds 2 and 3 set the same rules).
- **Code, round 1:** a fresh read-only `Diff Reviewer` on `gpt-6.1-sol` (agent `5c6270e9-ae60-4432-a2ac-74d9dabacd7f`, started at about 05:28Z, 706 s; brief `review-code1-brief.md`, 8,774 bytes), run on the staged diff (the index tree of the pre-commit check, `ba4e33a0dc7796d40af7da0dc5e201b6eff59195`, which is the tree of the slice commit: nothing was repaired after it; 3 paths, +140 -15; it ran nothing: its record lists only reading, searching and hashing): **READY with no finding, `Size findings: 0`**, with no required code repair and no new finding to schedule. The lane did not keep the verbatim report: `review-code1-report.txt` is a condensed record whose verdict and evidence counts are the reviewer's. It held, by reading, searching and hashing: the candidate is 3 modified paths with 0 unstaged, `git diff --cached --check` exit 0 and 3 of 3 oracle hashes matching (DC-1, the DECISIONS block, not staged); no guess is left (`rg -n "useSourceBindingsStore|toggleSource|perception-source|perception/sources" ui` gives 56 lines in 9 files, of which only SS and PL are production, `rg -n -F '[...ALL_SOURCES]' ui` gives 0, and the production callers of `toggleSource` number 1, PL:558); there is no guard against an older read (SS `refresh` and `setSources` equal HEAD's, a search for `_confirmed|_changes|slice(before|before = ` gives 0, and the production calls of `refreshSourceBindings()` number 2: the opening of the table, and REFRESH DEVICES, which calls it once and keeps `setVisionReads`); the tests (14 red and 31 green on the base in the modified TA, L-5 green; 28 declarations, 6 of them tables, with 5, 4, 4, 5, 3 and 2 rows, so 45 runs, 15 new and 30 retained; the suite prediction 7,992 + 15 - 1 = 8,006; one file-level `afterEach` and none nested, held answers released before the timers are restored, TA:125-133, also after a failed assertion, because Vitest 4.1.12 runs the teardown after an assertion failure; a capture-start census of 0; no timer in the changed files and, in the traced imports, only the roster's deadline, cleared at `resourceState.ts:115`); the 8 mutation rows (each `old` once, and each named killer holds by reading: L-2, L-5, L-7 [refused], L-6, L-1, L-1, L-5, L-4); leftovers and size (`ALL_SOURCES` matches SS 2, PL 2 and TA 3 lines, the definition and type and the button uses remaining; the eleven new named constants and helpers of TA each have a use, and `BOTH` and `inOrder` are still referenced); and the consumers (the census of REFRESH DEVICES gives 5 test files, and all five doubles accept the extra sources read; the retained presses, 31 lines in 3 files, have known lists first; the reach is App:149, SettingsPanel:125, SettingsMain:305 and PL:558). Its caveat is the one given in the bullet about the contract above: `git diff --name-only origin/main...HEAD -- ui` now gives 0 paths, not section 0's historical eleven, so that census is not current evidence, and the pinned anchors still match. It did not check: any execution (tests, `tsc`, the campaign, act lines), the layout of a narrow panel (PL:535-548 allows the row to wrap), and the pull request's and the DECISIONS block's texts.
- **In all:** three rounds of the contract review and two revisions (44 and 28 hunks), the third round READY with no finding, and **`Size findings: 1` in all**: the contract review's round 1 F10 (section 14, a recap of evidence that other sections held), deleted in round 1 by revision 1, and none in round 2 (recorded only in the orchestrator's handoff file), in round 3 (the contract's commit message and `Revised by` line) or in the code review (`Size findings: 0` in its record); and one round of the code review, which found nothing, so the built code was never repaired.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates; not filed yet), as the contract's section 9 words them: **no new row, one amendment** (of F491) and **one tick** (F503), and nothing for the main lane. **Closed by this change, after the merge: F503** (P3, ordinary reach; "A SOURCES press can undo another choice without a word": line 3878 of the lane's dump of #2034, `dump-2034-b17g.txt`, which round 1 of the contract review read, with BF-1215's amendment of it at lines 4122-4127). Its parts, as the contract lists them: two quick presses of different buttons are repaired by BF-1215; no list is known is repaired here, in the row and in the store, and it covers a read that is pending or failed and an answer that leaves him out; the evidence added at BF-1215's filing (injected-only: a 200 without a truthy `ok` or without a list is not counted as a confirmation, and the note says so; the vessel's write route sends no such answer, RP:820-824) is how the page is meant to count, so nothing is left to repair; and the order in which the vessel stores two writes is not settled and goes to F491. **Amendment of F491** (P4, reach not shown; the row stays open; the row is line 3708 of the dump, and its amendments are at lines 3901 and 4129): (a) one more way to the race of the sources' read (F491 already says that this read has no guard, line 3901): a read that began before a press and is answered after its confirmation can put the older list back, and REFRESH DEVICES now starts such reads too; the contract's section 2 says why this change adds no guard; (b) what stays for the sources: an older write that is confirmed after a newer one still sets the buttons, and if the vessel stores two writes in the other order it ends with the older list (from F503's first part), and the page cannot tell which write was stored last; (c) added evidence for the cameras: the camera store also counts reads (CS:65-66), so an older read that answers first makes it drop a newer read's answer and ask again, and if that read fails the older bindings stay. Row F503 is repaired by this change, and it is ticked on #2034 after the merge; F491 is not ticked. #2034 stays open.
