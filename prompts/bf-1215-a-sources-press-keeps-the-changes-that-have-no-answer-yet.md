# BF-1215 -- A SOURCES press keeps the changes that have no answer yet

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01

**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2027-01-01, in three rounds of the contract review and the round-three brake. Revision 1 (24 hunks) after round 1 (nine findings: two P2, five P3 and two P4): the statements about lifetime and older lists were restated for the queue of waiting lists and not for the buttons; F503 is amended and left open, with no new row and no tick; the claim that the vessel most likely stores the writes in the order of the presses was dropped; three Limits and three promises got their conditions; the base cell of row 7 is `[]`; a fifth P-1 form starts from the camera alone (12 new runs, 11 red, TA 31, suite 7,928); TA-1's header names the doubles; and the F491 amendment carries its classification. Revision 2 (25 hunks, text only: the production and test blocks are unchanged) after round 2 (five P3 findings of the text): an older reply's promise needs a confirmation and no read or confirmation in between; the carry-forward holds for a press of the other button while the first change is the newest that waits; the Captain's optional check states its result conditionally and treats reopening as an attempt; "can still lose" was restored; and the Problem's premise names reads and other confirmations. Revision 3 (10 hunks) after round 3 (six findings: four P3 and two P4, all of the text) and the round-three brake, which the Architect decided as a rescope with the design line "holds", without a fourth round: the running vessel's memory of a refused list is stated at the handler's return; the Reach says when a press differs from the base's; the second list is computed from what the buttons show when the first was refused; the pull request's text and DC-1 carry their conditions; the Captain's check restores one button at a time and reads again; and the comment of SS-7 names the read list and the fallback (the only change to a production block: two comment lines, no logic). The repairs of revision 3 had no review of their own: the code review of the built candidate (round 1) read them against the code, and the documents audit is asked to read them again (the ten hunks are in the brake answer, `architect-brake-r3.ans.txt`). Revision 4 (one hunk, text only: no block, no code line and no oracle file changed) after that code review, which found nine of the ten hunks true of the built code and, in the tenth, one finding of ordinary reach (P3, verified against the code by reading): the Captain's optional check waited only for the read of the sources, but the SOURCES buttons are drawn from the camera bindings, so with the camera read pending or failed there is no row and no button. The check now waits for both reads and for his row, and says what it decides when the row is missing; the Architect's re-read of the five steps added that SCREEN must be pressed before the first write has answered (or the base also ends with both off), that a confirmed write is read as status 200 in the network list (the page shows no note for an older refused write), that the restore is needed after a check that decided nothing, that a refused restore write is pressed again, and that a read is waited for before the buttons are trusted. Revision 5 (one hunk, text only, again no block, code line or oracle file) after the delta code review of that repair (round 2: three findings of ordinary reach, all P3 and all in the same check, verified against the code): step 1 waited for the reads to have "answered", but a read that fails never answers (a regression of revision 4); step 4 trusted a read only "after every write had answered", although step 2 lets him go on when a write has failed; and the pull request's paragraph left out the wait after the retry. The check now defines once what it means for a request to have ended, to be pending, to be confirmed (a write) and to hold a crew member (a read), and uses only those words in the five steps and in the paragraph; the Architect's enumeration of the states of each request added that step 2 waits for every write that was sent, that step 5 says what to do when its last read decided nothing, that step 1 names a failed or refused read as a reason for no row, and that an unconfirmed write may also have changed what the vessel stores (RP:805-815).

**Status:** revision 5, after the code review of the built candidate, rounds 1 and 2 (two hunks of the text): final
**Issue:** #2034. It stays open.
**Closed by this change:** no row. It repairs the first part of F503, which stays open for its second part (section 9).
**Depends on:** BF-1201 (the same store and test file; merged) and batch 15 (the tree only).
**Tests:** 12 new runs in 1 existing file. No existing case changes.
**Tree of every anchor:** `HEAD:ui` = `94ab162caa42830ff4288a648efa22d431a512b3` (read at `7a197de60f82c0379c8677339084c57bd2aa8887`). Blobs: SS `4d3f0bedca12011ff409aec3e75a15664ef7bd3f`, TA `6a3a50692060c9471d95cb4e9ca184f65d9924ae`. The orchestrator re-anchors on the tree the batch is built on, and records the sha256 of both files.

## 0. Scope

Settings, Perception, SOURCE BINDINGS: the list that a press of a SOURCES button sends. UI only.

**Short names:** **SS** `ui/src/store/useSourceBindingsStore.ts`; **PL** `ui/src/components/settings/sections/PerceptionLivePanel.tsx` (read only); **RP** `src/probos/routers/perception.py` (read only); **TA** `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.unconfirmedWrites.bf1201.test.tsx`.

**Other changes**
- Batch 15: `git diff --name-only origin/main HEAD -- ui` lists nine paths. SS, PL and TA are not among them.
- BF-1214 (`ProfileServiceTab.tsx`) and BF-1216 (`useServiceStatus.ts` and the System section): no shared production or test file. Nothing is read from them.
- The trackers `DECISIONS.md` and `PROGRESS.md` are edited by every change.

| Blocks | New runs | On the base | Mutation rows | Whole suite, this change alone on the read tree |
|---|---|---|---|---|
| SS-1 to SS-7, TA-1, TA-2 | 12 | 11 fail, 1 passes | 1 to 12 | 632 files, 7,928 passed, 1 skipped (predicted) |

## 1. Problem

Each press sends the member's whole list. `toggleSource` computes it from the list that the buttons show: the last one confirmed or read, or both sources when none is known (SS:95-98). A change that was sent and has no answer yet is not in that list, unless a read or another confirmation has already brought the same state.

Both buttons show on. He presses CAMERA and then SCREEN before the first answer comes, and no read lands in between. The page sends `["screen"]` and then `["camera"]`. If the vessel stores them in that order, it ends with the second list, so the camera is on again. When both are confirmed, no note says so.

**The host, by reading**
- **The buttons** show the list that was last confirmed or read, or both sources when none is known (PL:437, 549-555). Between a press and its answer they change only if a read or another confirmation lands. Nothing marks a change under way.
- **The vessel** takes the list as a whole (RP:771-824). It removes blanks and duplicates. An unknown source gets 400, no profile store 503, an unknown member 404, and a failed write 500. When the handler returns that 500, the running vessel holds the new list in memory (RP:805-815); a later write can replace it, also before the page gets the 500. Otherwise it answers with the stored list. The handler has no `await`, so each one runs whole, in the order in which the requests reach it.

**Reach.** Ordinary, not measured in a browser. PL is mounted only in Settings (`SettingsMain.tsx:305`), in the full HXI (`App.tsx:149`). For the same buttons, a press sends another list than the base's only while an earlier change for that member waits (section 2), so a slow vessel or a slow connection makes it likelier.

## 2. Solution

**The rule.** A press asks for the opposite of what its button shows at that moment. The other sources go into the list as the newest waiting list has them, or as the buttons show them if no list waits.

**What waits.** SS keeps, for each member, the sent lists that can still start a press (`unanswered`). A list waits from its press until its request ends, whatever the answer, or until a later list is confirmed. So a confirmed list takes the earlier ones with it, also those whose requests have no answer yet.

This is about the waiting lists only. If such an older request is confirmed later, the buttons show its list, as on the base, until another confirmation or a read replaces it. If it is refused or lost, the buttons stay as they are. When nothing waits, a press starts from whatever list the buttons show at that moment.

Each row starts with CAMERA and SCREEN shown on. No list waits, and no read or answer lands, but those that the row names. "Sends" is the list of the last press in the row.

| State, then the press | Base sends | Now sends | The buttons and the note |
|---|---|---|---|
| nothing waits; CAMERA | `[screen]` | the same | unchanged until it is confirmed |
| CAMERA waits; SCREEN | **`[camera]`** | `[]` | unchanged; each confirmation then shows its list |
| CAMERA waits; CAMERA again | `[screen]` | the same | the button still shows on, so he asks for off again |
| CAMERA and SCREEN wait; CAMERA again | **`[screen]`** | `[]` | as above |
| CAMERA was refused, SCREEN waits; CAMERA again | **`[screen]`** | `[]` | no note for CAMERA: the newer change speaks |
| SCREEN (sent later) was refused, CAMERA waits; CAMERA again | `[screen]` | the same: the refused choice is not carried along | SCREEN's note, until the new press |
| CAMERA has no answer yet, SCREEN (sent later) was confirmed; CAMERA | **`[]`** (its SCREEN press sent `[camera]`) | `[camera]` (its SCREEN press sent `[]`) | before the press: on the base CAMERA on and SCREEN off, now both off |
| CAMERA waits, then a read lands with the old list; SCREEN | **`[camera]`** | `[]` | the buttons show the read |
| no list known, CAMERA waits; SCREEN | **`[camera]`** | `[]` | both show on by default |
| CAMERA waits; another member's press, for whom nothing waits | his own list | the same | his own |

`lastChange` and its note stay as BF-1201 made them: the newest change of a member owns the note. A confirmed answer still sets `bindings` to the list in it.

**The order that this relies on**
- **Sending:** the page sends the writes in the order of the presses. Each later list takes the other sources from the newest list that still waits, or from the buttons if none waits. The pressed source follows its button: while CAMERA shows off, a CAMERA press asks for on. If the vessel handles the writes in the order of the presses and no other page writes, it ends with the last list that it stored. That can be one that it answered with a 500 (section 1).
- **If the vessel stores two writes in the other order,** it ends with the older list, which can lack the newer choice. This implementation does not settle the order.
- **The answers can arrive in another order than the stores.** The page cannot tell in which order the vessel stored the writes.
- **The buttons show the list that was confirmed or read last,** or both sources when none is known, as on the base. P-6 pins that for the page's order of two confirmations only. If the older write is confirmed last while the vessel holds a newer, different list, the buttons disagree with the vessel until a read or another confirmation puts them right (F491's class; by reading, not measured).

### Limits

- Two writes that the vessel stores in the other order can still lose the newer choice, and answers in another order than the stores can leave the buttons wrong, as above.
- A press of the other button, made while the first change is the newest that waits, carries the first along in its list. If the first is then refused and the second is confirmed, the vessel has stored both choices, and no note tells of the refusal. A second press of the same button follows its button instead: if the button has turned over in between, the press asks for the opposite of the first choice. If the first is refused before the second press and nothing waits, the second list is computed from what the buttons show then.
- The list of a write that never ends waits until a later one for that member is confirmed or the page is reloaded. A press starts from it only while no newer list waits: with both shown on and CAMERA hanging, SCREEN sends `[]`, and while that list waits it is the start. If the newer one is refused, the hanging one is the start again.
- While a list waits, the other sources of a press do not take in what a read has brought from another page or window. The pressed source does, because it follows its button: CAMERA waits with `[screen]`, a read brings `[]`, and SCREEN then sends `[screen]`, for its button now shows off.
- When no list is known and nothing waits, a press still sends a list computed from both sources. If the vessel stores it, it replaces his stored choice (section 9).

### Rejected

- **Turning over the waiting list,** also for the pressed button: a second press of the same button while the first waits would take the first one back, although the button can still show the old state. BF-1201's S-3 would fail.
- **Sending a write only after the one before it is answered.** It would settle the order, but a write that hangs would hold every later one, and S-3 and S-5 rely on the second going out.
- **Buttons that are disabled while a change waits:** the same two reasons.
- **Showing the waiting list on the buttons.** It changes what they mean (confirmed or read), and a refusal would have to put it back.
- **Ignoring an older confirmation that comes after a newer one.** If the vessel stored the older write last, the buttons could show a choice that it does not hold. The page cannot tell which was stored last, so the base's behaviour stays: a confirmation sets the buttons when it comes.
- **A read before a press when no list is known.** It needs its own decisions: what the buttons show, and what a failed or hanging read does to the press.

## 3. The change

All blocks are in SS. Each SEARCH occurs once.

**SS-1.**

```
<<<<<<< SEARCH
  bindings: Record<string, string[]>;
  loaded: boolean;
=======
  bindings: Record<string, string[]>;
  /** BF-1215 (#2034 F503): each member's lists that were sent and wait for an answer, in the order of the presses. A confirmed one
   *  takes the earlier ones with it. */
  unanswered: Record<string, string[][]>;
  loaded: boolean;
>>>>>>> REPLACE
```

**SS-2.**

```
<<<<<<< SEARCH
  /** Toggle a single source for an agent; POST updated list. */
=======
  /** Ask for the opposite of what this source's button shows; POST the updated list. */
>>>>>>> REPLACE
```

**SS-3.** The old second sentence is no longer true in every case.

```
<<<<<<< SEARCH
/** BF-1201: "did not confirm", because the vessel may hold a change that it answered with an error, or did not answer. The same press
 * sends the same list again while that member's bindings have not changed, either through a read or through a confirmed write. */
=======
/** BF-1201: "did not confirm", because the vessel may hold a change that it answered with an error, or did not answer. The same press
 * asks for the same choice again while that member's bindings have not changed, either through a read or through a confirmed write.
 * The other source in its list can differ: it follows the changes that wait (BF-1215). */
>>>>>>> REPLACE
```

**SS-4.**

```
<<<<<<< SEARCH
  lastChange: {},
  loaded: false,
=======
  lastChange: {},
  unanswered: {},
  loaded: false,
>>>>>>> REPLACE
```

**SS-5.**

```
<<<<<<< SEARCH
    put(change);
    let note = UNANSWERED;
=======
    put(change);
    const wait = (next: (lists: string[][]) => string[][]): void => set((state) => ({
      unanswered: { ...state.unanswered, [agentId]: next(state.unanswered[agentId] ?? []) },
    }));
    wait((lists) => [...lists, sources]);
    let note = UNANSWERED;
>>>>>>> REPLACE
```

**SS-6.**

```
<<<<<<< SEARCH
        return; // confirmed: this change has no note
      }
    } catch {
      // Tier-2: no answer, or one that is not JSON. `note` says which, and the binding stays.
    }
=======
        // BF-1215: the earlier lists go with this one. If a later one has already taken it along, all that wait are newer, and stay.
        wait((lists) => lists.slice(lists.indexOf(sources) + 1));
        return; // confirmed: this change has no note
      }
    } catch {
      // Tier-2: no answer, or one that is not JSON. `note` says which, and the binding stays.
    }
    wait((lists) => lists.filter((list) => list !== sources));
>>>>>>> REPLACE
```

**SS-7.**

```
<<<<<<< SEARCH
    const current = get().bindings[agentId] ?? [...ALL_SOURCES];
    const next = current.includes(source)
      ? current.filter((s) => s !== source)
      : [...current, source];
    await get().setSources(agentId, next);
=======
    // BF-1215: the button shows the list that was confirmed or read last, or both sources when none is known. The press turns over
    // what it shows. The other sources stay as the newest change that waits has them, or as the buttons show them when none waits.
    const { bindings, unanswered } = get();
    const shown = bindings[agentId] ?? [...ALL_SOURCES];
    const newest = unanswered[agentId]?.slice(-1)[0] ?? shown;
    const others = newest.filter((s) => s !== source);
    await get().setSources(agentId, shown.includes(source) ? others : [...others, source]);
>>>>>>> REPLACE
```

- **When nothing waits,** the list is the one that the base computes from the same buttons, in the same order.
- **Identity.** A waiting list is found by its reference. `toggleSource`, the only caller of `setSources`, makes a new list for each press.
- **No new render.** PL does not read `unanswered`.

## 4. Tests

TA already has the real panel, the held answers, the request ledger and the teardown.

**TA-1.**

```
<<<<<<< SEARCH
/** BF-1201 (#2034 F489): a SOURCES press or a MODE press that the vessel did not confirm says so under its buttons. The panel and the
 * stores are real. `uninstallRoutes` fails a case that asked for an unlisted request. */
=======
/** BF-1201 (#2034 F489): a SOURCES press or a MODE press that the vessel did not confirm says so under its buttons. BF-1215 (F503): a
 * SOURCES press keeps the changes that have no answer yet. The panel and the stores are real; the settings snapshot is seeded.
 * The doubles: `installRoutes` stands in for `fetch`, with fixed answers, the sources in `stored`, and `bind` and `setMode` for the
 * two writes; `hold` keeps an answer back until the case or the teardown lets it go; the clock is vitest's fake one.
 * `uninstallRoutes` fails a case that asked for an unlisted request. */
>>>>>>> REPLACE
```

**TA-2.**

```
<<<<<<< SEARCH
describe('BF-1201: the control', () => {
=======
describe('BF-1215: a SOURCES press keeps the changes that have no answer yet', () => {
  const BOTH = ['camera', 'screen'];
  const sent = (): string[][] => bodies(SOURCES).map((body) => (body as { sources: string[] }).sources);
  const confirmed = (sources: string[]): RouteSpec => ({ body: { ok: true, agent_id: 'yeo-1', sources } });
  const inOrder = (sources: string[]): string[] => ALL_SOURCES.filter((source) => sources.includes(source));

  /** Presses one of yeo's buttons and holds the answer. Gives what lets the answer go; the teardown does it too. */
  async function pressHeld(source: 'camera' | 'screen', answer: RouteSpec): Promise<() => Promise<void>> {
    const [count, before] = [sent().length, on()];
    const held = hold(answer);
    installed().route(SOURCES, held.route);
    await pressSource(source);
    expect([sent().length, on()], 'premise: one more list was sent, and no button moved').toEqual([count + 1, before]);
    return held.give;
  }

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

    const first = await pressHeld('camera', confirmed(one));
    const second = await pressHeld('screen', confirmed(two));
    expect(sent()).toEqual([one, two]);

    await first();
    expect(on()).toEqual(inOrder(one));
    await second();
    expect([on(), sourceNotes()]).toEqual([inOrder(two), []]);
  });

  it('P-2 the same button again asks for the same, until the button shows it', async () => {
    await openTable();
    const first = await pressHeld('camera', confirmed(['screen']));
    const second = await pressHeld('camera', confirmed(['screen']));
    expect(sent()).toEqual([['screen'], ['screen']]);

    await first();
    await second();
    expect(on(), 'premise: the button shows the choice').toEqual(['screen']);
    installed().route(SOURCES, bind);
    await pressSource('camera');
    expect([sent()[2], on()]).toEqual([['screen', 'camera'], BOTH]);
  });

  it('P-3 with two presses under way, the next one starts from the newer', async () => {
    await openTable();
    const first = await pressHeld('camera', confirmed(['screen']));
    const second = await pressHeld('screen', confirmed([]));
    const third = await pressHeld('camera', confirmed([]));
    expect(sent()).toEqual([['screen'], [], []]);

    await first();
    await second();
    await third();
    expect([on(), sourceNotes()]).toEqual([[], []]);
  });

  it('P-4 a refused first press leaves the second one as the start', async () => {
    await openTable();
    const first = await pressHeld('camera', NO_STORE);
    const second = await pressHeld('screen', confirmed([]));
    expect(sent()).toEqual([['screen'], []]);

    await first();
    expect([on(), sourceNotes()], 'the newer press speaks for itself').toEqual([BOTH, []]);
    const third = await pressHeld('camera', confirmed([]));
    expect(sent()[2]).toEqual([]);

    await second();
    await third();
    expect([on(), sourceNotes()]).toEqual([[], []]);
  });

  it('P-5 a refused second press is not carried along', async () => {
    await openTable();
    const first = await pressHeld('camera', confirmed(['screen']));
    const second = await pressHeld('screen', NO_STORE);
    expect(sent()).toEqual([['screen'], []]);

    await second();
    expect([on(), sourceNotes()], 'premise: refused, and it says so').toEqual([BOTH, [sourcesText(503)]]);
    const third = await pressHeld('camera', confirmed(['screen']));
    expect(sent()[2]).toEqual(['screen']);
    const fourth = await pressHeld('screen', confirmed([]));
    expect(sent()[3]).toEqual([]);

    await first();
    await third();
    await fourth();
    expect([on(), sourceNotes()]).toEqual([[], []]);
  });

  it('P-6 a confirmed press takes the earlier waiting lists with it, and the buttons show the answer that came last', async () => {
    await openTable();
    const first = await pressHeld('camera', confirmed(['screen']));
    const second = await pressHeld('screen', confirmed([]));
    expect(sent()).toEqual([['screen'], []]);

    await second();
    expect(on(), 'premise: only the newer press was answered').toEqual([]);
    const third = await pressHeld('camera', confirmed(['camera']));
    expect(sent()[2], 'the screen stays off').toEqual(['camera']);

    // The page cannot tell which of the two writes the vessel stored last. This case sets the order of the answers only.
    await first();
    expect(on()).toEqual(['screen']);
    const fourth = await pressHeld('screen', confirmed(['camera']));
    expect(sent()[3], 'the third press still counts').toEqual(['camera']);

    await third();
    await fourth();
    expect([on(), sourceNotes()]).toEqual([['camera'], []]);
  });

  it('P-7 each member has his own changes', async () => {
    await openTable();
    const first = await pressHeld('camera', confirmed(['screen']));
    installed().route(SOURCES, bind);
    await pressSource('screen', 'ezri-1');
    expect([on(), on('ezri-1')], 'premise: only her press was answered').toEqual([BOTH, ['camera']]);
    const second = await pressHeld('screen', confirmed([]));
    expect(bodies(SOURCES)).toEqual([
      CAMERA_OFF, { agent_id: 'ezri-1', sources: ['camera'] }, { agent_id: 'yeo-1', sources: [] },
    ]);

    await first();
    await second();
    expect([on(), on('ezri-1')]).toEqual([[], ['camera']]);
  });

  it('P-8 a read of the old list between two presses takes nothing away', async () => {
    await openTable();
    const first = await pressHeld('camera', confirmed(['screen']));
    await press(TABLE);
    await press(TABLE);
    expect([installed().callsTo(READ_SOURCES).length, on()], 'premise: read again, and nothing stored yet').toEqual([2, BOTH]);

    const second = await pressHeld('screen', confirmed([]));
    expect(sent()).toEqual([['screen'], []]);
    await first();
    await second();
    expect(on()).toEqual([]);
  });
});

describe('BF-1201: the control', () => {
>>>>>>> REPLACE
```

| Case | On the base: the first failing assertion |
|---|---|
| P-1, all five | `toEqual([one, two])`: the second list lacks the first change |
| P-2 | none: it passes, and guards today's behaviour |
| P-3, P-4, P-5, P-6, P-8 | the first `expect(sent())`: the second list is `['camera']` |
| P-7 | `expect(bodies(SOURCES))`: his second list is `['camera']` |

- **Held answers.** `hold` registers each one, and the teardown releases all of them on every path. Releasing one twice does nothing.
- **Fixtures.** Each held confirmation carries the list that its case asserts was sent, as the vessel's answer does.
- **Titles.** A title describes the sequence of its own case. P-1 presses the two different buttons with no read in between, and every answer in P-6 is a confirmation.
- **Timers.** SS starts none. The roster read's 15 s deadline is as in BF-1201's contract: each opening answers it at once (P-8 opens twice).

**BF-1201's cases, by reading, stay green.** S-3's second press of CAMERA sends `['screen']` again. At its last press and at each press of S-2, S-4 and S-7 nothing waits for that member, so the list starts from what the buttons show, as on the base. In S-5 the late confirmation still sets the buttons. S-1, S-6 and K-1 press a SOURCES button once.

**What exists today.** `useSourceBindingsStore|toggleSource|setSources` over `ui` gives 31 lines in 9 files: SS 6, PL 7, and seven test files with 18. None is in `ui/e2e`.

| Test file | Lines | Use |
|---|---|---|
| `PerceptionLivePanel.sourceBindings` | 6 | seeds `bindings`; one case presses once and expects `['screen']` |
| TA | 2 | the cases above |
| `PerceptionLivePanel.bindingNotes.bf1153`, `.unbind.bf1183`, `.unnamedCameras.bf1162`, `cameraBindings.bf1154`, `SettingsFields.ad1312s3` | 10 | reset the store to its initial state, which now holds `unanswered` |

No file replaces the store by a module mock, and none but TA and `sourceBindings` presses a SOURCES button.

**No browser row.** The change is the content of a request. It adds no element and moves no focus. jsdom can hold an answer, which makes the two presses certain; a browser would need the same held route and would show nothing more. No spec in `ui/e2e` names the panel, its buttons or the route (0 hits).

## 5. Enumeration

**The class:** a press that computes a whole list from the last one confirmed or read, and sends it. A search for `.filter((x) => x !== y)` over `ui/src`, tests left out, gives four lines:

| Line | Verdict |
|---|---|
| SS:97 | repaired here |
| `NewChatModal.tsx:59` | a local selection, not a write |
| `MeetingView.tsx:410` | display only |
| `useHearingStore.ts:277` | the same kind of bookkeeping for presses under way; adopted in section 14 |

The search finds this form only.

## 6. Mutation table

12 rows, all in SS. Each `old` occurs once in the final file. Killers are by reading, and other cases may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | SS | `unanswered[agentId]?.slice(-1)[0] ?? shown` | `shown` | P-1 |
| 2 | SS | `slice(-1)[0]` | `slice(0, 1)[0]` | P-3 |
| 3 | SS | `shown.includes(source)` | `newest.includes(source)` | P-2 |
| 4 | SS | `bindings[agentId] ?? [...ALL_SOURCES]` | `bindings[agentId] ?? []` | P-1 [no list known] |
| 5 | SS | `lists.filter((list) => list !== sources)` | `lists` | P-5 |
| 6 | SS | `lists.filter((list) => list !== sources)` | `[]` | P-4 |
| 7 | SS | `lists.slice(lists.indexOf(sources) + 1)` | `lists.filter((one) => one !== sources)` | P-6 |
| 8 | SS | `lists.slice(lists.indexOf(sources) + 1)` | `[]` | P-6 |
| 9 | SS | `bindings: { ...state.bindings, [agentId]: json.sources as string[] },` | `bindings: state.unanswered[agentId]?.includes(sources) ? { ...state.bindings, [agentId]: json.sources as string[] } : state.bindings,` | P-6 |
| 10 | SS | `unanswered[agentId]?.slice(-1)[0]` | `Object.values(unanswered).flat().slice(-1)[0]` | P-7 |
| 11 | SS | `{ ...state.unanswered, [agentId]: next(` | `{ [agentId]: next(` | P-7 |
| 12 | SS | `set({ bindings: out, loaded: true });` | `set({ bindings: out, loaded: true, unanswered: {} });` | P-8 |

- **Row 1** is the base. **Row 3** turns over the waiting list. **Rows 5 and 6:** a refusal leaves its list, or takes all. **Rows 7 and 8:** a confirmation takes only its own list, or all.
- **Row 9** ignores an older confirmation that comes after a newer one. The opposite, that its list is shown when it comes, is the base's behaviour and is kept (section 2).
- **Bounded.** Every row runs TA only. No row changes the dependencies of an effect or the identity of an action, and PL does not read `unanswered`. Each press still sends one request, so none can loop.

The campaign runs once, on the reviewed tree. Its baseline is TA (31 runs). Record the base tree and the sha256 of SS and TA.

## 7. Milestones

One Builder delegation, about 10 tool calls; stop and report at 16. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in SS, PL, TA or the route helper (`ui/src/__tests__/helpers/ad1378Routes.ts`) since the tree in the header goes to the Architect.
2. **Applies all blocks** in a scratch tree, records both sha256, and runs `npx tsc -b` and the tables below. A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of TA (19 expected), of Run B and of the whole suite.

| Run | Files |
|---|---|
| A (1) | TA |
| B (11) | `PerceptionLivePanel.sourceBindings`, `.cameraBindings`, `.modeSection`, `.bindingNotes.bf1153`, `.unbind.bf1183`, `.unnamedCameras.bf1162`; `cameraBindings.bf1154`, `PerceptionParentChild`, `SettingsFields.ad1312s3`, `CameraLiveIndicator.perAgent`, `singleEntry.guard.ad1308` (it reads the sources) |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Act lines.** Count `not wrapped in act` in both streams for each file of both runs, on the base and on the candidate. BF-1201's Build notes recorded 0 for TA, 7 for `sourceBindings`, 4 for `cameraBindings` and 1 for `modeSection`. No rise is expected, because no component reads the new field. A rise in any file goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 and TA-2 on the base; Run A | 31 run, 11 fail and 20 pass, each fail at the assertion of section 4, no hang |
| M2 | SS-1 to SS-7; Runs A and B | A 31 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 12 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The request: its address, method, header and the form of its body. The vessel.
- How the list of a press is computed when no list waits: from what the buttons show.
- Where the buttons get their state (the list that was last confirmed or read, or both sources when none is known), the notes and their texts, and the two reads at opening.
- `toggleSource`, `setSources`, `refresh`, `bindings`, `lastChange` and `loaded`: names and types. The store gains `unanswered`.
- PL, the camera select and the MODE buttons.

## 9. Follow-ups (not here)

**Two amendments on #2034,** after the merge. Both rows stay open. No row is filed and none is ticked.

- **F503** (P3, ordinary reach; pre-existing; by reading; size: small): BF-1215 repairs its first bullet, and the row stays open for its second.
  - **Repaired:** a press of the other button, made while the first change is the newest that waits, now sends a list that holds the first change. If the vessel stores the two writes in the other order, it still ends with the older list, which can lack the second choice.
  - **What stays:** when no source list is known for a member (no read has succeeded yet, or the last one had no list for him, and no press for him has been confirmed since), both buttons show as pressed (`ui/src/components/settings/sections/PerceptionLivePanel.tsx:437`). A press while nothing waits then sends a list computed from both sources, and if the vessel stores it, it replaces his stored choice. With only the camera stored, such a press of CAMERA sends `["screen"]`.
  - **Its condition:** a read that fails with an error status or an exception keeps a list that is already known (`ui/src/store/useSourceBindingsStore.ts:48-51, 65-68` on the read tree; read the lines again at the filing).
  - **Added evidence:** a 200 can leave a member out. If reading one profile throws, the vessel answers with the members it had so far (`src/probos/routers/perception.py:756-768`).
  - **To decide:** what the buttons show before his list is known, and what a press does when the read fails or hangs.
  - **Owner:** the HXI lane.
- **F491** (P4, reach not shown; pre-existing; by reading; size: no): evidence only. P-6 sets the order of two confirmations for the sources: the earlier write is confirmed after the newer one, and the buttons then show its list, until the next confirmation. That shows what the page does with such an order, not that it occurs. The page cannot tell which write the vessel stored last, so ignoring the older confirmation is not a plain repair.

Nothing for the main lane. This implementation does not settle the order of two writes at the vessel.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. For every row of the table in section 2, the list sent and the buttons are what the row says, on the base and on the candidate.
2. A list leaves `unanswered` when its request ends, whatever the answer, or already when a later list is confirmed. When a list is confirmed, no earlier one stays there. If such an earlier request is confirmed later, its list still becomes what the buttons show, until another confirmation or a read replaces it; if it is refused or lost, the buttons stay. When nothing waits, a press starts from what the buttons show at that moment.
3. When no list waits, each press sends the list that the base computes from the same buttons, in the base's order.
4. BF-1201's 19 runs hold unchanged, and its note rules with them.
5. Eleven of the twelve new runs fail on the base at the named assertion, and P-2 passes there. No run leaves an answer held, also when an assertion throws.
6. SS and TA compile under `strict`, and each `old` of section 6 occurs once in the final SS.
7. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1215, claimed on #2173 (`8278480317`). The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1215 -- A SOURCES press keeps the changes that have no answer yet (<date>, #2034 F503)
- **The rule.** In Settings, Perception, a SOURCES press asks for the opposite of what its button shows at that moment. The other sources go into the list as the newest waiting list has them, or as the buttons show them if none waits. So a press of the other button, made while the first change is the newest that waits, sends a list that holds the first choice. The same button pressed twice asks for the same thing twice, unless a read or a confirmation in between has turned it over.
- **What waits.** The page keeps, for each member, the sent lists that can still start a press. A list leaves when its request ends, or already when a later list is confirmed. This is about the waiting lists only: if an older request is confirmed after that, the buttons show its list, as before, until another confirmation or a read replaces it; if it is refused or lost, they stay as they are. When nothing waits, a press starts from what the buttons show at that moment.
- **The order.** The buttons show the list that was confirmed or read last, or both sources when none is known, as before. The page cannot tell in which order the vessel stored two writes, and the answers can arrive in another order than the stores, so the buttons can then disagree with the vessel (by reading, not measured). This implementation does not settle the order. Hiding an older confirmation would not settle it either, because it could hide what the vessel holds.
- **What it does not cover.** Two writes that the vessel stores in the other order can still lose the newer choice. If the other button is pressed while the first change is the newest that waits, and the first is then refused and the second confirmed, the vessel has stored both choices and no note tells of the refusal. The list of a write that never ends waits until a later one for that member is confirmed or the page is reloaded, and a press starts from it only while no newer list waits. While a list waits, the other sources of a press do not take in what a read has brought from another page; the pressed source follows its button, which shows what was confirmed or read last. When no list is known for a member and nothing waits, a press still sends a list computed from both sources, and if the vessel stores it, it replaces his stored choice (F503 stays open for this).
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the lane's entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1215 (<date>), #2034 -- A SOURCES press keeps the changes that have no answer yet.**`
  - It keeps the last bullet of the DECISIONS entry whole.
  - Remaining: `F503 stays open for its second part: a press when no source list is known for the member (P3, ordinary reach; pre-existing; by reading; size: small). F491 stays open (P4, reach not shown; pre-existing; by reading; size: no): P-6 shows what the page does when an older write is confirmed after a newer one, not that it occurs.`
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: a sources press keeps the changes that have no answer yet`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1215: a SOURCES press keeps the changes that have no answer yet (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1215 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In Settings, Perception, pressing CAMERA and then SCREEN for one crew member before the first answer came sent a second list without the first change, unless the buttons already showed that change by then. When the vessel stored and confirmed both lists in that order, the first choice was undone without a word.
  - Now, if the first change still waits for its answer when SCREEN is pressed, the second list holds it. The buttons still change only when the vessel has confirmed a change or when the page reads the stored sources again.
  - What it does not do: it does not settle the order of two requests. If the vessel stores them in the other order, it keeps the older list, which can lack the newer choice. If the older request is confirmed last, the buttons show the older list until another confirmation or a read replaces it. When the page knows no stored sources for a crew member (not read yet, or missing from the last read) and no change of his waits, a press still starts from both sources.
  - Tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite with this change alone on the read tree, predicted: **632** files, **7,928** passed, 1 skipped (the measured base: 632 files, 7,916 passed, 1 skipped). The orchestrator measures again on the batch tree.

**The Captain's optional check,** not measured; it changes that crew member's stored sources. A request has **ended** when the network list shows its whole answer, whatever the status, or shows that it failed. Until then it is **pending** and gives no result: where a step waits for it, keep waiting. A write is **confirmed** when it ended with status 200. A read **holds** a crew member when it ended with status 200 and he is in its answer.

1. Open the network list of the browser's developer tools. At normal speed, open Settings, Perception, SOURCE BINDINGS, and wait until both reads that this sends, `/api/perception/cameras` and `/api/perception/sources`, have ended. Choose a crew member whom both reads hold, with both sources in the second, and whose row is on screen with CAMERA and SCREEN both on (amber; off is grey). The row shows his id from the answers, in capitals. If there is none, for example because a read failed or was refused, press SOURCE BINDINGS twice, which sends both reads again, wait until both have ended, and choose again. If there is still none, stop: the check decides nothing, and it has changed nothing.
2. Only now set the network to a slow profile. In his row press CAMERA and then, while its write (`/api/perception/sources/binding`) is still pending, SCREEN. Wait until every write that was sent has ended.
3. If SCREEN was pressed while the first write was pending, both writes were confirmed and the buttons show both off, the page did what this change intends. In any other case the check decides nothing. Either way his stored sources may have changed, also through a write that was not confirmed: restore them with step 5.
4. To read again, first wait until every write has ended. Then press SOURCE BINDINGS twice, so that the table is open again, and wait until both reads have ended. The buttons show what the vessel answered only if his row is on screen and this read of the sources holds him; otherwise this step decides nothing. A read of the sources that failed or was refused keeps the old buttons, and one that leaves him out shows both on. A read of the cameras that failed or was refused keeps his row, and one that leaves him out removes it, with both buttons.
5. To restore, set the network back to normal. If his row is not on screen, read again as in step 4 until it is: while it is missing, the page cannot restore him. Press only a button that shows off, one at a time, and wait until its write has ended. If the write was not confirmed and the button still shows off, press it again. When both show on, press no more and read again as in step 4. He is restored if that read of the sources holds him and his row still shows both on. If a button shows off, press it in the same way and read again. If that step decided nothing, read again.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 12 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: the hearing store's list of posts under way for each member, whose newest one counts (`useHearingStore.ts:94, 266-284`). Ours is a field of the store, so the tests' reset empties it. **External.** None searched: this is the local bookkeeping of one store.

**Blind spots that the row does not name:** an older write that has no answer yet when a newer one is confirmed, and its answer after that; a refused change that a later one carries along; a read that lands between two presses; BF-1201's comment on the repeated press.

## 15. Verified Against Codebase (2027-01-01, tree `7a197de60`)

| Claim | Line |
|---|---|
| the store's read, write and toggle; the comment on the repeated press | SS:45-69, 70-93, 94-100; 35-36 |
| what the buttons show, and the press | PL:437, 548-575 |
| the sources are read when the table opens | PL:74-79 |
| the only mount of the panel; Settings in the full HXI | `SettingsMain.tsx:305`; `SettingsPanel.tsx:125`; `App.tsx:149` |
| the vessel's read and write | RP:742-768, 771-824 |
| the profile store keeps an update in memory and then writes it | `src/probos/crew_profile.py:666-670` |
| the held answers, the teardown, the ledger | TA:58-64, 121-130; `ad1378Routes.ts:132-135, 168-173` |
| `strict`; ES2020, so no `.at()`; unused names are allowed | `ui/tsconfig.json:14; 3, 5; 15-16` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| nothing but PL calls `toggleSource`, and nothing but `toggleSource` calls `setSources` | both names over `ui` | PL:67, used at PL:557; SS:99. The rest are SS's own lines |
| the new name is free in SS and its consumers | `unanswered` over `ui/src`, tests left out | two comments elsewhere (`workItemNetwork.ts:41`, `ProfileChatTab.tsx:1176`) |
| no browser spec uses the panel | `SOURCE BINDINGS`, `perception-source`, `PerceptionLive`, `perception/sources` over `ui/e2e` | 0 |
| the handler has no `await` | RP:771-824, read whole | 0 |
| the number is not used | `BF-1215` over `prompts`, `docs`, `ui/src` and the two trackers; `git log --all --grep=BF-1215` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V ` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser.
