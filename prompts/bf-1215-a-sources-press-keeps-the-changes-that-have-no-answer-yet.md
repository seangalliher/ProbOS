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

## Build notes

Built on 2027-01-01 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f233` on the branch `fix/bf-1215-a-sources-press-keeps-the-changes-that-have-no-answer-yet-20270101`, cut from `2dde57967d8ae35a6a30fe2e7f42ecd10d3f14e3` (`2dde57967`: the merge of batch 15's pull request #2371 into `origin/main` at 18:49:02Z; its `ui` tree is `94ab162caa42830ff4288a648efa22d431a512b3`, the `ui` tree that this contract anchors on: its "Tree of every anchor" line says that it was read at `7a197de60f82c0379c8677339084c57bd2aa8887`, batch 15's gated head, whose `ui` tree is the same), and merged, with the batch's other two slices (BF-1214, BF-1215 and BF-1216 are its three), into the batch branch `fix/bf-1214-bf-1215-bf-1216-the-hxi-batch-16-20270101`, cut from `e11d2bb746aa697d598869aa718977ab29a7dc8c` (`origin/main` after the main lane's pull request #2373 merged on 2027-01-01 at 20:32:32Z; it changes 26 paths, none under `ui/`, so its `ui` tree is `94ab162caa42830ff4288a648efa22d431a512b3`, the same as the slices' base) by three merge commits (`f1634aedddde` for BF-1214, `d651e1234716` for BF-1215 and `7c1a3a087d4a` for BF-1216, in that order, made at 21:28:12Z to 21:28:13Z; the batch's `ui` tree is `43957eddb26603187062166d69c62d717779951c`, which differs from `94ab162caa42` only by the 6 `ui/` paths of the three items; no merge conflict arose). A fourth merge, `9f263c40c6bb992488a8da0c24312b27318f9657` (22:02:33Z), took BF-1215's branch again for the repair of its contract after the delta code review (the prompt only; the `ui` tree is the same), after the draft pull request's CI had run on the head of the three merges. One change for #2034 (row F503, amended and left open for its second part, and row F491, amended; no new row): **BF-1215**: A SOURCES press keeps the changes that have no answer yet. UI and documents only; no new AD number, no vessel change. The numbers BF-1211 to BF-1216 were claimed on #2173 (`8278480317`), BF-1215 among them, and the main lane confirmed the range (`8279204662` at 10:45:02Z). The orchestrator enumerated the BF numbers again on 2027-01-01 at 21:45Z, before the documents (`enum_bf_numbers.py <tree> --floor 1200`; the record is `bf-enum-b16-2145z.txt` in the lane's files, and `bf-enum-b16-2145z-commits.txt` and `bf-enum-b16-2145z-notes.txt` list the commits and the notes of #2173 that name these numbers): the git subjects of all refs and the prompt files of every work tree name BF-1214, BF-1215 and BF-1216 only for this batch's own changes (twelve commits by their subjects: for BF-1214 the contract commit, the code commit and the merge commit; for BF-1215 the contract commit, two repairs of its contract, the code commit and the merge commit; for BF-1216 the contract commit, one repair, the code commit and the merge commit; and the three contracts; `bf-enum-b16-2145z-commits.txt` searches whole messages and lists three more, the contract commits of batch 15's three items, whose bodies, not their subjects, name the range), and the highest number in each of these two sources is BF-1216; no issue title names a number above BF-1158 and no row of the roadmap's Bug Tracker one above BF-927; and twelve notes of #2173 name these numbers (six of this lane and six of the main lane: its confirmation `8279204662`, its START notes `8283786566`, `8288810302` and `8291025461`, and its MERGED notes `8285348840` and `8290370174`, which name them as this lane's), none giving one to another work item (the range BF-1211 to BF-1216 was claimed for the lane in `8278480317` and confirmed in `8279204662`; the highest number named on #2173 is BF-1224, in the main lane's note `8291025461`, which keeps BF-1203, BF-1210, BF-1217 and BF-1224 and higher for itself and names BF-1218 to BF-1223, claimed in `8290360931`, as this lane's). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's records.

### What was built

Short names, as in the contract's section 0: **SS** `ui/src/store/useSourceBindingsStore.ts` and **TA** `ui/src/components/settings/sections/__tests__/PerceptionLivePanel.unconfirmedWrites.bf1201.test.tsx` (the two files that change), and, read only, **PL** `ui/src/components/settings/sections/PerceptionLivePanel.tsx` and **RP** `src/probos/routers/perception.py`; a reference such as SS:96 is a line of that file.

- **The contract** `prompts/bf-1215-a-sources-press-keeps-the-changes-that-have-no-answer-yet.md` (605 lines as committed): drafted by `claude-architect` (Opus 5.6) on 2027-01-01 and revised by the Architect and the orchestrator on 2027-01-01, in three rounds of the contract review and the round-three brake, and twice more, after the first and the second round of the code review, as its provenance line counts them. Revision 1 (24 hunks) followed round 1 (nine findings, two P2, five P3 and two P4, each verified against the code): the statements about the lifetime of a waiting list and about older lists were restated for the queue of waiting lists and not for the buttons, because a later confirmation retires the earlier lists, also those whose requests have no answer yet, and an older request that is confirmed after that still sets the buttons, as on the base (P2); F503 is amended and left open, with no new row and no tick, because the row already holds its second part (P2); the claim that the vessel most likely stores the writes in the order of the presses was dropped, because the handler's storing before it answers does not fix the order in which the answers of two requests arrive (P3); three Limits and three promises got their conditions (two P3 findings); the base cell of row 7 of the table of outcomes is `[]` (P3); a fifth form of P-1, which starts from the camera alone, raised the new runs from 11 to 12 (the red ones from 10 to 11), the runs of the file from 30 to 31 and the predicted suite from 7,927 to 7,928 passed (P3); TA-1's header names the doubles (P4); and the F491 amendment carries its classification (P4). Revision 2 (25 hunks, text only: the production and test blocks are unchanged) followed round 2 (five P3 findings of the text): an older reply's promise needs a confirmation and no read or confirmation in between; the carry-forward holds for a press of the other button while the first change is the newest that waits; the Captain's optional check states its result conditionally and treats reopening as an attempt; "can still lose" was restored; and the Problem's premise names reads and other confirmations. Revision 3 (10 hunks) followed round 3 (six findings, four P3 and two P4, all of the text) and the round-three brake, which the Architect decided as a rescope with the design line "holds", without a fourth round: the running vessel's memory of a refused list is stated at the handler's return; the Reach says when a press differs from the base's; the second list is computed from what the buttons show when the first was refused; the pull request's text and DC-1 carry their conditions; the Captain's check restores one button at a time and reads again; and the comment of SS-7 names the read list and the fallback (the only change to a production block: two comment lines, no logic). The repairs of revision 3 had no review of their own: the code review of the built candidate (round 1) read them against the code, and the documents audit is asked to read them again (the ten hunks are in the brake's answer, `architect-brake-r3.ans.txt` in the lane's files). Revision 4 (one hunk, text only: no block, no code line and no oracle file changed) followed that code review, which found nine of the ten hunks true of the built code and, in the tenth, one finding of ordinary reach (P3, verified against the code by reading): the Captain's optional check waited only for the read of the sources, but the SOURCES buttons are drawn from the camera bindings, so with the camera read pending or failed there is no row and no button. The check now waits for both reads and for his row, and says what it decides when the row is missing; the Architect's re-read of its five steps added that SCREEN must be pressed before the first write has answered (or the base also ends with both off), that a confirmed write is read as status 200 in the network list (the page shows no note for an older refused write), that the restore is needed also after a check that decided nothing, that a refused restore write is pressed again, and that a read is waited for before the buttons are trusted. Revision 5 (one hunk, text only: again no block, code line or oracle file changed) followed round 2 of the code review (the delta review of revision 4: three findings of ordinary reach, all P3 and all in the same check, each verified against the code by the orchestrator): step 1 waited for the reads to have "answered", but a read that fails never answers (a regression of revision 4: the page then says that the camera bindings have not been read); step 4 trusted a read only "after every write had answered", although step 2 lets him go on when a write has failed; and the pull request's paragraph left out the wait after the retry of the reads. The check now defines once what it means for a request to have ended, to be pending, to be confirmed (a write) and to hold a crew member (a read), and uses only those words in its five steps and in the paragraph; the Architect's enumeration of the states of each request added that step 2 waits for every write that was sent, that step 5 says what to do when its last read decided nothing, that step 1 names a failed or refused read as a reason for no row, and that an unconfirmed write may also have changed what the vessel stores (RP:805-815). The contract was committed before the code, as `4b24f6ab031350c67e740d603a4a82d8ddf43751` at 20:38:39Z (the prompt only: revision 2, the first revision committed), and repaired as `68fff020d19bed3278089153ad661077a11517ef` at 20:44:35Z (revision 3; the prompt only: 14 insertions and 12 deletions); the repair of revision 4 is `5e71dcfcf6582f5d59645c0f7ecb8bb2b9347cfb` at 21:23:40Z, after the build and the first round of the code review and before the slice commit (the prompt only: 7 insertions and 7 deletions); the repair of revision 5 is `8d89757644e9290399037d1289be9ca7ca211bf3` at 21:53:40Z, after the slice commit and the second round of the code review (the prompt only: 8 insertions and 8 deletions), which reached this branch by a fourth merge, `9f263c40c6bb992488a8da0c24312b27318f9657` at 22:02:33Z. The hunks of the five revisions are the Architect's (`architect-r1-hunks.out.txt`, `architect-r2-hunks.out.txt`, `architect-brake-r3.ans.txt`, `architect-f1-code1.ans.txt` and `architect-f2-code2.ans.txt` in the lane's files). The DECISIONS entry is the contract's own (its section 11, DC-1: four bullets, "The rule", "What waits", "The order" and "What it does not cover"); the orchestrator pastes it with the build's date. The roadmap gets no row.
- **BF-1215: A SOURCES press keeps the changes that have no answer yet.** `toggleSource` (SS:94-100 on the base) computed a member's whole list from the list that the buttons show (the last one confirmed or read, or both sources when none is known: `get().bindings[agentId] ?? [...ALL_SOURCES]`, SS:95-98 on the base) and handed it to `setSources`, which sends it (the vessel takes the list as a whole, RP:771-824). A change that was sent and has no answer yet is not in that list, unless a read or another confirmation has already brought the same state. So, with both buttons showing on, CAMERA and then SCREEN before the first answer came, and no read in between, sent `["screen"]` and then `["camera"]`: if the vessel stores them in that order it ends with the second list, and the camera is on again; and when both are confirmed, no note says so. Now SS keeps, for each member, the lists that were sent and wait for an answer, in the order of the presses: a new field of the store, `unanswered` (SS:27-29 and SS:48). `setSources` adds each list that it sends (SS:79-82); a list leaves when its request ends without a confirmation, whatever the answer (SS:103), and a confirmed list takes the earlier ones with it, also those whose requests have no answer yet (SS:96-97, `lists.slice(lists.indexOf(sources) + 1)`: if a later list has already taken it along, the index is -1 and all that wait are newer, and stay). A press asks for the opposite of what its button shows at that moment: `toggleSource` reads the list that the buttons show (`shown`) and the newest list that waits (`newest`, which is `shown` when none waits), takes the other sources from `newest`, and adds the pressed source when its button shows off (SS:109-113). When nothing waits, the list is the one that the base computes from the same buttons, in the same order; a waiting list is found by its reference (`toggleSource`, the only caller of `setSources`, makes a new list for each press); the buttons still show only what was confirmed or read: a confirmed answer still sets `bindings` to the list in it (SS:93-95); and `lastChange` and its note stay as BF-1201 made them (the newest change of a member owns the note). The request, its address, method, header and body are the base's, and PL does not read `unanswered`, so no render changes. Six of the ten rows of the contract's table of outcomes (its section 2, each starting with both buttons on) differ from the base: CAMERA waits, then SCREEN (base `["camera"]`, now `[]`); CAMERA and SCREEN wait, then CAMERA again (base `["screen"]`, now `[]`); CAMERA was refused and SCREEN waits, then CAMERA again (base `["screen"]`, now `[]`); CAMERA has no answer yet and SCREEN, sent later, was confirmed, then CAMERA (base `[]`, now `["camera"]`); CAMERA waits, then a read lands with the old list, then SCREEN (base `["camera"]`, now `[]`); no list is known and CAMERA waits, then SCREEN (base `["camera"]`, now `[]`); the other four send what the base sent (nothing waits, then CAMERA; CAMERA waits, then CAMERA again; SCREEN, sent later, was refused and CAMERA waits, then CAMERA again; and another member's press while CAMERA waits). Reach: ordinary, by reading, not measured in a browser: PL is mounted only in Settings (`SettingsMain.tsx:305`), in the full HXI (`App.tsx:149`), and is the only caller of `toggleSource` (PL:67, used at PL:557); for the same buttons, a press sends another list than the base's only while an earlier change for that member waits, so a slow vessel or a slow connection makes it likelier. Limits, as the contract states them: the page does not settle the order in which the vessel stores two requests, so two writes that it stores in the other order can still lose the newer choice (it ends with the older list, which can lack it), and answers that arrive in another order than the stores can leave the buttons wrong: if the older write is confirmed last while the vessel holds a newer, different list, the buttons disagree with the vessel until a read or another confirmation puts them right (F491's class; by reading, not measured); a press of the other button, made while the first change is the newest that waits, carries the first along, so if the first is then refused and the second is confirmed, the vessel has stored both choices and no note tells of the refusal, while a second press of the same button follows its button instead (if the button has turned over in between, it asks for the opposite of the first choice), and if the first is refused before the second press and nothing waits, the second list is computed from what the buttons show then; the list of a write that never ends waits until a later one for that member is confirmed or the page is reloaded, and a press starts from it only while no newer list waits (with both shown on and CAMERA hanging, SCREEN sends `[]`, and while that list waits it is the start; if the newer one is refused, the hanging one is the start again); while a list waits, the other sources of a press do not take in what a read has brought from another page or window, but the pressed source does, because it follows its button (CAMERA waits with `["screen"]`, a read brings `[]`, and SCREEN then sends `["screen"]`, for its button now shows off); and when no list is known and nothing waits, a press still sends a list computed from both sources, and if the vessel stores it, it replaces his stored choice (the second part of F503, which stays). Rejected, as the contract says: turning over the waiting list also for the pressed button (a second press of the same button while the first waits would take the first one back, although the button can still show the old state, and BF-1201's S-3 would fail); sending a write only after the one before it is answered (it would settle the order), and buttons that are disabled while a change waits (both fail for the same two reasons: a write that hangs would hold every later one, and S-3 and S-5 rely on the second going out); showing the waiting list on the buttons (it changes what they mean, confirmed or read, and a refusal would have to put it back); ignoring an older confirmation that comes after a newer one (if the vessel stored the older write last, the buttons could show a choice that it does not hold, and the page cannot tell which was stored last, so a confirmation sets the buttons when it comes, as on the base); and a read before a press when no list is known (it needs its own decisions: what the buttons show, and what a failed or hanging read does to the press). The contract's class enumeration (its section 5: a press that computes a whole list from the last one confirmed or read, and sends it; a search for `.filter((x) => x !== y)` over `ui/src`, tests left out) gives four lines: SS:97 on the base (repaired here), `NewChatModal.tsx:59` (a local selection, not a write), `MeetingView.tsx:410` (display only) and `useHearingStore.ts:277` (the same kind of bookkeeping for presses under way, which the contract adopts as its prior art, section 14); the search finds this form only.
- **The files.** Production (1): SS (101 to 115 lines, +21 and -7: SS-1 to SS-7, seven edits: SS-1 the field `unanswered` in the state's type, with its comment; SS-2 the comment of `toggleSource` in that type; SS-3 the second sentence of BF-1201's comment on the repeated press, which is no longer true in every case, and one sentence more; SS-4 the field's initial value; SS-5 the helper `wait` and the entry of each list that is sent; SS-6 the leaving of a list, at a confirmation and at every other end of the request; SS-7 the press's computation and its comment). Tests: 1 existing file changed, TA (318 to 475 lines, +159 and -2: TA-1 replaces the 2 lines of the header comment by 5, which now name the doubles (`installRoutes`, which stands in for `fetch` with fixed answers, the sources in `stored`, and `bind` and `setMode` for the two writes; `hold`, which keeps an answer back until the case or the teardown lets it go; and vitest's fake clock); TA-2 replaces one line, the opening of the file's last describe (BF-1201: the control), by a describe of 12 new runs that ends with that line again (155 lines): P-1 is a table of five starting states (both sources, none, SCREEN only, CAMERA only and no list known; the records name its forms [off and off], [on and on], [on and off], [off and on] and [no list known]) and P-2 to P-8 are one run each (P-1: the second of two quick presses holds the first; P-2: the same button again asks for the same, until the button shows it; P-3: with two presses under way, the next one starts from the newer; P-4: a refused first press leaves the second one as the start; P-5: a refused second press is not carried along; P-6: a confirmed press takes the earlier waiting lists with it, and the buttons show the answer that came last; P-7: each member has his own changes; P-8: a read of the old list between two presses takes nothing away), with five helpers (`BOTH`, `sent`, `confirmed`, `inOrder` and `pressHeld`, which presses one of yeo's buttons, holds the answer, checks the premise that one more list was sent and no button moved, and gives what lets the answer go; the teardown releases every held answer too)): 31 runs in the file, from 19; no existing case changes its assertions and none is retired. Two paths in all, 180 insertions and 9 deletions (the slice commit `3b25bb474c6aeabd1ae072b11e13b5f394b05692` at 21:25:38Z, tree `d8882aa4caefb132d720936cea96ec3d9a58b338`, whose `ui` tree is `ae0d7cd52a8c8c6f08adf6f3d5bbf6a9ec51bdca`). The batch's other two slices share no production or test file with this one (the contract's section 0).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief (agent `186af6bb-29b6-40fe-9420-9290bae2a478`, 237 s, 29 tool calls; its brief is `builder-apply-brief.md` in the lane's files): in one delegation it applied TA-1 and TA-2 (M1) and then SS-1 to SS-7 (M2) by hash, on HEAD `68fff020d`. The orchestrator compared the hashes of both files with the oracle's `final` itself (status, digest, line endings and `git diff --cached --check`) and staged by path; the code review compared the staged files again (2 of 2 equal, 0 messages from `git diff --cached --check`), and the pre-commit check (`precommit_check_b12.py`: the staged files equal the oracle's `final`; RESULT OK at 21:25:37Z, just before the slice commit) compared them a last time: SS `FD4B64FEDCA95438A14EDE67F41517F6F1C33720129B6EFCAC1CFCFF3C3084D0` (the base's is `8C102412081A36B288AE9E9283FEFEB7218B308AF3EB24F09268D3706AC3EB37`) and TA `C438DE7EB91710B44CDC21548F4ABF09F40466ECCEFF5CA43A906F6C3145596C` (the base's is `8DB1928E29E7FFF53DAF2B9518C2ABC928380E7FECBA92C9FE114DBB5BCA26F1`), both with CRLF line endings (`hashes.json` of `oracle-final2` and `oracle-final3` in the lane's files, each equal to `oracle-final`'s: the run records were made against `oracle-final`, and the repairs of revisions 4 and 5 changed no oracle file). The block checker read the committed contract CLEAN against the base's `ui` tree, `94ab162caa42` (read in the work tree `speech-hxi-red15` at `2dde57967`; the branch's own `ui` tree is the base's at the first three of its four commits and is the built slice's at the fourth, which the checker does not accept, because the build changed text that its SEARCH blocks quote), at each of its four commits (7 production blocks, 2 test blocks, 1 tracker block, 10 SEARCH/REPLACE pairs, 12 mutation rows), and SS and TA are, on this branch's base, the two blobs that the contract's header names (`4d3f0bedca12011ff409aec3e75a15664ef7bd3f` and `6a3a50692060c9471d95cb4e9ca184f65d9924ae`); the committed blobs are `b08cbf4cde8b7197e7b5e370b5537e528e6e5e71` (SS) and `f1f29c696c099ee4ffcc258854bb054f274858ae` (TA). The base's `ui` tree is the tree of the contract's anchors (`94ab162caa42830ff4288a648efa22d431a512b3`, read at `7a197de60`), so no file of `ui` moved between the anchors and the build (batch 15's nine `ui` paths do not include SS, PL or TA, as the contract's section 0 says). The index tree at the code review was `5956722a734f5e7c81fad0932d72135f2227127f` (HEAD `68fff020d` with the candidate staged), and the index tree at the pre-commit check was `d8882aa4caefb132d720936cea96ec3d9a58b338` (HEAD `5e71dcfcf` with the same candidate staged), the tree of the slice commit: the two trees have the same `ui` tree (`ae0d7cd52a8c8c6f08adf6f3d5bbf6a9ec51bdca`) and differ only by the prompt, which the repair of revision 4 changed. `git diff --cached --check` was clean.
- **Not changed,** as the contract's section 8 lists: the request (its address, method, header and the form of its body) and the vessel; how the list of a press is computed when no list waits (from what the buttons show); where the buttons get their state (the list that was last confirmed or read, or both sources when none is known), the notes and their texts, and the two reads at opening; `toggleSource`, `setSources`, `refresh`, `bindings`, `lastChange` and `loaded`: their names and types (the store gains `unanswered`); and PL, the camera select and the MODE buttons.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time). They ran after the main lane's END note on the coordination issue #2173 (comment `8289894855`, 20:11:02Z) and before the slice commit, each step preceded by a read of #2173, which showed no new comment since the main lane's MERGED note (`8290370174`, 20:36:02Z, which followed that END note), and by a check of the commit charge; the main lane's next comment, a pre-start note (`8290816424`, 21:00:02Z), came after the campaign. Run definitions: **A** = TA, `PerceptionLivePanel.unconfirmedWrites.bf1201.test.tsx` (31 runs: the 19 that the file held, which are BF-1201's S-1 to S-7, M-1 to M-4 and K-1, and the 12 of P-1 to P-8); **B** = the eleven files of the contract's section 7 (93 runs): `ui/src/__tests__/PerceptionLivePanel.sourceBindings.test.tsx`; in `ui/src/components/settings/sections/__tests__/`, `PerceptionLivePanel.cameraBindings`, `.modeSection`, `.bindingNotes.bf1153`, `.unbind.bf1183` and `.unnamedCameras.bf1162`; `ui/src/hooks/__tests__/cameraBindings.bf1154.test.tsx`; in `ui/src/components/settings/__tests__/`, `PerceptionParentChild.test.tsx` and `SettingsFields.ad1312s3.test.tsx`; `ui/src/components/perception/__tests__/CameraLiveIndicator.perAgent.test.tsx`; and `ui/src/navigation/__tests__/singleEntry.guard.ad1308.test.ts` (it reads the sources). **The base** is the tree of `2dde57967` (a clean tree, `D:\ProbOS-worktrees\speech-hxi-red15`, whose `ui` tree `94ab162caa42` is this branch's base; the candidate's TA was copied over its tracked file for the red table, and the tree was restored afterwards: `base tree restored: 0 entries left` at 20:53:36Z in the chain's log); the candidate's runs are in the work tree `D:\ProbOS-worktrees\speech-hxi-f233`, on HEAD `68fff020d` with the candidate's two files staged (the slice commit, made after the runs, holds the same two files, and the `ui` tree of the code review's index (index tree `5956722a734f`) is the slice commit's). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record) and, for `npx tsc -b`, the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr \|` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1215` of the lane's files, and the chain's full log is `host-chain-b16-run2-bf1215.log`: the chain ran from 20:52:35Z to 20:55:16Z; the raw logs, which name the cases and the failing assertions, are named by the `log=` field of each record, under `C:\Users\seang\AppData\Local\Temp\hxi-capped\`). **The figures below are from runs on the final files:** SS and TA equal the oracle's `final` by sha256 (the orchestrator compared both with the oracle, the code review compared the staged files again, and every row of the campaign restored the file to its hash). Each run of the figures was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (20:52:43Z) | exit 0 (25.4 s, peak 1,385 MB) |
| The red table (TA over the base's code, 20:53:21Z) | **A: 31 runs, 11 failed and 20 passed**, exit 1 (5.8 s, peak 340 MB), not killed by the cap, with no `stderr \|` header and no `not wrapped in act` line; the 11 that fail are the five runs of P-1 and P-3, P-4, P-5, P-6, P-7 and P-8, each at the first assertion that compares what was sent (TA:343 for the five runs of P-1, TA:370, 382, 398 and 417 for P-3, P-4, P-5 and P-6, TA:442 for P-7, where the ledger of the requests is compared, and TA:459 for P-8), the second list lacking the first change, as the contract's section 4 says (for example `expected [ [ 'screen' ], [ 'camera' ] ] to deeply equal [ [ 'screen' ], [] ]` for P-4 and P-8); the 20 that pass on the base are the 19 runs that the file held and the control P-2, which guards today's behaviour |
| Green on the candidate (20:53:42Z) | **A 31 passed**, 0 `stderr \|` headers and 0 `not wrapped in act` lines (5.5 s, peak 352 MB) |
| B on the base (20:54:03Z) | **93 passed** (11 files; 26.3 s, peak 440 MB), 8 `stderr \|` headers and 12 `not wrapped in act` lines, in 3 files: `PerceptionLivePanel.sourceBindings.test.tsx` 7, `PerceptionLivePanel.cameraBindings.test.tsx` 4 and `PerceptionLivePanel.modeSection.test.tsx` 1 (the counts that the contract quotes from BF-1201's Build notes) |
| B on the candidate (20:54:43Z) | **93 passed** (11 files; 25.3 s, peak 437 MB), each file's passed, failed and skipped counts equal to the base's (`PerceptionLivePanel.sourceBindings` 4, `CameraLiveIndicator.perAgent` 3, `PerceptionParentChild` 6, `SettingsFields.ad1312s3` 10, `PerceptionLivePanel.bindingNotes.bf1153` 12, `PerceptionLivePanel.cameraBindings` 4, `PerceptionLivePanel.modeSection` 3, `PerceptionLivePanel.unbind.bf1183` 15, `PerceptionLivePanel.unnamedCameras.bf1162` 10, `cameraBindings.bf1154` 22 and `singleEntry.guard.ad1308` 4 passed; none failed or skipped), the same 8 headers and the same 12 act lines in the same 3 files, so the candidate adds no act line (the contract expects no rise, because no component reads the new field) |

### Campaign of record

The mutation campaign is the 12 rows of the contract's section 6 (all in SS) over a baseline of 31 runs (TA; every row runs that one file: `campaign-spec.json` holds 12 rows, 31 base runs, SS as the file that the rows change and TA as the test, which is its default). It runs one process at a time through the guarded wrapper (one worker, a memory cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f233`, on HEAD `68fff020d` with the candidate's two files staged; the files equal the oracle: the runner's dry pass (stamped 20:55:37Z in the chain's log; nothing run) read the 12 rows, found every `old` once in its file, found every killer id in its row's cell with runs in the case list (made from the candidate's A run: 31 runs, 20 ids) and its title in the test file, and passed its hash checks; every record shows the file restored to its hash, and after the campaign the tree held only the slice's 2 staged files), each row a one-line `old` to `new` change of SS that the case its cell names is to kill; each step was preceded by a read of the coordination issue (no new comment since `8290370174`). **It ran once, as 13 runs (the baseline and 12 rows), the campaign chain running from 20:55:25Z to 20:59:34Z and the wrapper's processes starting from 20:55:52Z (the baseline) to 20:59:29Z (row 12) by the stamps in the names of their logs (the host's local time, converted), each taking 4.3 to 5.2 s with a peak of 360 to 408 MB: the baseline passed 31 of 31, every row failed the case its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap.** The record is `campaign-bf1215.json` in the lane's files (the runner's log is `campaign-run.log`, and the campaign chain's is `campaign-chain-b16-run2-bf1215.log`). The last column names cases, and a case can stand for several failed runs (P-1 is a table of five, so row 1's 11 failed runs are the five of P-1 and six others). Row 1 is the base: it starts every press from the buttons' list (`unanswered[agentId]?.slice(-1)[0] ?? shown` becomes `shown`), and fails the 11 runs of the red table; row 2 starts from the oldest waiting list and not the newest (`slice(0, 1)[0]`): P-3; row 3 turns over the waiting list for the pressed source too (`newest.includes(source)` for `shown.includes(source)`), the option that the contract rejects: P-2 kills it, and it also fails P-3, P-4, P-5, P-6 and BF-1201's S-3 (the case that the contract's Rejected list names); row 4 starts from no source, and not from both, when no list is known (`?? []`): P-1 [no list known]; row 5 leaves a list that ended without a confirmation in the waiting lists: P-5; row 6 takes all the waiting lists out when one of them ends without a confirmation: P-4; row 7 lets a confirmation take only its own list: P-6; row 8 lets it take all of them: P-6; row 9 ignores an older confirmation that comes after a newer one (the setter of `bindings` applies only while the list still waits): P-6; row 10 starts from the newest waiting list of any member: P-7; row 11 lets one member's update drop the waiting lists of the others: P-7; row 12 lets a read empty all the waiting lists: P-8. The contract's "Bounded" bullet: every row runs TA only, no row changes the dependencies of an effect or the identity of an action, PL does not read `unanswered`, and each press still sends one request, so none can loop.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 31 runs | none (baseline) | none | 31 passed (31) | none |
| 1 | `ui/src/store/useSourceBindingsStore.ts` | P-1 | 11 failed, 20 passed (31) | **P-1**, P-3, P-4, P-5, P-6, P-7, P-8 |
| 2 | `ui/src/store/useSourceBindingsStore.ts` | P-3 | 1 failed, 30 passed (31) | **P-3** |
| 3 | `ui/src/store/useSourceBindingsStore.ts` | P-2 | 6 failed, 25 passed (31) | **P-2**, P-3, P-4, P-5, P-6, S-3 |
| 4 | `ui/src/store/useSourceBindingsStore.ts` | P-1 [no list known] | 1 failed, 30 passed (31) | **P-1** |
| 5 | `ui/src/store/useSourceBindingsStore.ts` | P-5 | 1 failed, 30 passed (31) | **P-5** |
| 6 | `ui/src/store/useSourceBindingsStore.ts` | P-4 | 1 failed, 30 passed (31) | **P-4** |
| 7 | `ui/src/store/useSourceBindingsStore.ts` | P-6 | 1 failed, 30 passed (31) | **P-6** |
| 8 | `ui/src/store/useSourceBindingsStore.ts` | P-6 | 1 failed, 30 passed (31) | **P-6** |
| 9 | `ui/src/store/useSourceBindingsStore.ts` | P-6 | 1 failed, 30 passed (31) | **P-6** |
| 10 | `ui/src/store/useSourceBindingsStore.ts` | P-7 | 1 failed, 30 passed (31) | **P-7** |
| 11 | `ui/src/store/useSourceBindingsStore.ts` | P-7 | 1 failed, 30 passed (31) | **P-7** |
| 12 | `ui/src/store/useSourceBindingsStore.ts` | P-8 | 1 failed, 30 passed (31) | **P-8** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53202391008`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), on the draft pull request #2374 (opened at 21:28:50Z only for this CI run, so that the whole suite does not occupy the shared host) whose head is the batch branch `fix/bf-1214-bf-1215-bf-1216-the-hxi-batch-16-20270101` at `7c1a3a087d4a47cea4b3ec2b77860e02ff4da938` (its `ui` subtree is `43957eddb26603187062166d69c62d717779951c`; against `origin/main` `e11d2bb746aa697d598869aa718977ab29a7dc8c` and its `ui` subtree `94ab162caa42830ff4288a648efa22d431a512b3`, six `ui/` paths differ, the production and test paths of the three items). The job ran on GitHub's merge ref of that head into `origin/main` (`e167a7fbe854bbc0348758bb1a7e8b4e14b8fa2d`, made at 21:28:51Z over `e11d2bb74`; its tree `1b22bb129c16876238f5d3ae4a85454772325f22` is the head's own). **`npm run test` read 632 test files passed and 7,944 tests passed with 1 skipped (7,945 in all) in 414.09 s (Vitest's `Start at` 21:29:58), and `npm run build` ran its type check and the Vite build to the end (`built in 33.83s`): the job's conclusion is success (21:29:04Z to 21:37:51Z).** The base is the previous batch's measured suite on the same base `ui` subtree (`94ab162caa42`, the CI run of pull request #2371 at its final head: 632 files, 7,916 passed and 1 skipped); this batch adds 28 runs (BF-1214 7 runs, BF-1215 12 runs and BF-1216 9 runs, each in one existing file) and no file, and 632 files and 7,916 + 28 passed are the measured 632 and 7,944. No test failed. The retained record is `ci-ui-tests-b16.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path.

**The page.** The contract has no browser row (its section 4, "No browser row"): the change is the content of a request, and it adds no element and moves no focus; jsdom can hold an answer, which makes the two presses certain, and a browser would need the same held route and would show nothing more. No spec in `ui/e2e` names the panel, its buttons or the route (0 hits for `SOURCE BINDINGS`, `perception-source`, `PerceptionLive` and `perception/sources` over `ui/e2e`), so there is no browser spec to run for it. The new cases were tested in jsdom only. The contract gives the Captain an optional check, which is not measured and changes that crew member's stored sources, so that it ends with a restore: with the network list of the browser's developer tools open, at normal speed, he opens Settings, Perception, SOURCE BINDINGS, waits until both reads that this sends (`/api/perception/cameras` and `/api/perception/sources`) have ended (a request has ended when the network list shows its whole answer, whatever the status, or shows that it failed; until then it is pending and gives no result), and chooses a crew member whom both reads hold (they ended with status 200 and he is in their answers) and whose row is on screen with CAMERA and SCREEN both on (if there is none, for example because a read failed or was refused, he presses SOURCE BINDINGS twice, which sends both reads again, waits until both have ended and chooses again; if there is still none he stops: the check decides nothing and has changed nothing); then, on a slow network profile, he presses CAMERA and then, while its write is still pending, SCREEN in that row; if SCREEN was pressed while the first write was pending, both writes were confirmed (ended with status 200) and the buttons show both off, the page did what this change intends; he then waits until every write has ended, reads again and restores his sources one button at a time (its steps 4 and 5).

### Review

- **Contract:** three rounds and the round-three brake, and no fourth round. Round 1 (nine findings, two P2, five P3 and two P4; NOT READY; `Size findings` 0): each verified against the code and adopted as revision 1, in 24 hunks (the first bullet above lists them); it found that the lane's dump of #2034 already holds both parts of F503 (at its lines 3874-3878) and the classification of F491 (at 3706-3709 and 3895), and it held, by reading, the consumers (a census of 31 lines in 9 files) and the mutation table (12 bounded rows, with unique anchors and named killers). Round 2 (a delta review of revision 1 by the same reviewer: five P3 findings of the text, N1 to N5, and no production regression, SS being byte-identical; NOT READY; `Size findings` 0): repaired as revision 2, in 25 hunks of text, with SS and TA unchanged. Round 3 (a delta review of revision 2 by the same reviewer, 20:19Z to 20:36Z: six findings, four P3 and two P4, all of ordinary reach and all of the text, R3-1 to R3-6, of which R3-1 and R3-4 were text regressions of revision 2; NOT READY; `Size findings` 0; it said that no further round was to begin on its own) ended in the brake: the Architect (Opus 5.6, 20:40:09Z to 20:42:32Z; recorded on #2034 as comment `8290541508` at 20:45:10Z) held the design (`Design: holds: 20 findings in three rounds named no sequence where SS sends a list other than the rule's, and the SS and TA blocks are byte-identical since revision 1.`), upheld all six findings by hand simulation on the oracle's SS and on `perception.py:805-815`, and decided a rescope: the contract review ends, all six findings are repaired now and none moves to the follow-up, in ten hunks (revision 3), with the logic of SS and TA as they were; it withdrew its own earlier choice to leave the comment of SS-7 alone for the hash, because nothing was built yet, and set a condition: the ten hunks are not a second-model review, so the code review's brief must name them as properties to verify against the built code, and the documents audit reads them again. The reviewer was one read-only `Diff Reviewer` on `gpt-6.1-sol` for the three rounds (agent `d1464a47-6781-4140-8c4d-81b024337953`; briefs of 13,466, 7,512 and 8,403 bytes); it read files, searched and ran read-only commands, and started no test, compiler, campaign, block checker, build, server, browser or endpoint. The drafting and the hunks of the five revisions are the Architect's (Opus 5.6); the orchestrator applied them to the prompt and ran the block checker.
- **Code, round 1:** a fresh read-only `Diff Reviewer` on `gpt-6.1-sol` (agent `732796e9-8608-4ac3-88bf-a69bb5198800`, started at about 20:52Z and finished at about 21:17Z, 1,502 s; brief `review-code1-brief.md`, 14,139 bytes, which named the ten hunks of the brake as properties to verify against the built code, as the brake requires), run on the staged diff (index tree `5956722a734f5e7c81fad0932d72135f2227127f`, with HEAD `68fff020d`: 2 paths, +180 -9, the indexed files equal to the oracle's `final` by sha256, 0 messages from `git diff --cached --check`); it started no test, build, server or browser, and ran two short read-only in-memory commands, to compare hashes and to apply blocks: **NOT READY with one P3 finding (ordinary reach, not a regression, text only) and `Size findings` 0**, and nothing new to file. It held, by reading and hand simulation: hunks 1 to 9 of the brake against the built code (the counts of hunks and findings in the provenance line; the vessel's memory at the return of a 500; the Reach, with the proof that with nothing waiting a press sends the base's list in the base's order, and that a waiting list for the member is what makes a press differ, a same-button press after a read included; the buttons' state and order; each clause of the second Limit; the comments of SS-1 to SS-7; the unchanged-state bullet; DC-1's order; and the pull request's two-press sequence, with 0 non-ASCII characters, 0 numbering hits and 0 closing-word hits); all ten rows of the table of outcomes and the no-wait table, on the base's `toggleSource` and on the built SS; the new runs (11 red and 1 control on the base, each red at the named first assertion; every premise before the discriminating assertion; a teardown that settles every held answer, restores the real timers, resets the stores and uninstalls the routes; a timer enumeration of 9 lines, 7 call sites and 2 type references, none started by SS, PL, TA or the route helper; the five new helpers all used: `BOTH` 9 times, `sent` 17, `confirmed` 22, `inOrder` 3 and `pressHeld` 23); the 12 mutation rows (every `old` once; each killer the case that the contract names, by reading and not by a campaign); TA's count (19 on the base: 10 `it` and the tables of 5 and 4; 31 after: 17 `it` and the tables of 5, 4 and 5); the consumers (9 files name the store: SS, PL and 7 test files; the 11 files of Run B were located and their consumers, resets and guards read; no changed request, action identity or selected field predicts a new list, request or console line in an existing test); the reach (`App:149` to `SettingsPanel:125` to `SettingsMain:305` to `PL:557` to `toggleSource`, with no new flag and no other production caller); the added cost, by reading (two store updates for each request that ends, and still one POST for each press); and the size (no unnecessary helper, binding, type, setting, dependency or neighbouring change). Its reading predicted the 11 failures on the base and the green control, which the red table above measured; it ran neither the type check nor any test, and did not measure the act-line counts or the whole suite. **The finding (F1, P3):** the Captain's optional check (the prompt's lines 560 to 564 hold its five steps) waited, in step 1, only for the read of `/api/perception/sources`, but PL draws the CAMERA and SCREEN buttons from the camera-binding map (PL:433 iterates it, PL:437 looks up the source state only inside that iteration, PL:549-555 draws the buttons inside each camera-binding row; the camera store starts with `{}` and keeps it after a failed read, `useCameraMultiplexerStore.ts:47-67`; and the two reads start independently, PL:74-79): with the camera bindings `{}` and a source read that answers, the page draws 0 rows and 0 buttons, and step 2 cannot be done; a camera read that is still pending or that failed reaches this in ordinary operation. The orchestrator verified it by reading the panel and the two stores, and the Architect wrote the repair (`architect-f1-code1.req.md` and `architect-f1-code1.ans.txt`, 21:19:41Z to 21:21:41Z): one hunk, the five steps, text only, which is revision 4 (the first bullet above lists what it added). The block checker read the repaired contract clean again, and the files it emits are byte-identical to the earlier oracle (`oracle-final`; the new one is `oracle-final2`), so no block, no code line and no oracle file changed. One incident of method, recorded by the reviewer: during its later reads the work tree temporarily held changes that matched mutation rows 11 and 12, because the orchestrator's campaign was running in that tree (20:55:25Z to 20:59:34Z, rows 11 and 12 being its last); `git diff` on SS showed the row-12 text at that moment while `git show :SS` stayed correct, and the reviewer's last `git diff --name-only` returned 0 paths (the campaign's restore was complete: 0 restore failures in the record); the reviewer neither started nor changed those mutations, and it reviewed the index, not the work tree.
- **Code, round 2** (the delta of that repair): a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code2-brief.md`, 9,716 bytes), asked to read `git diff 68fff020d 5e71dcfcf` (the prompt only: its provenance line, its Status line and the five steps of the check, 7 insertions and 7 deletions), with the candidate in the index unchanged (index tree `d8882aa4caefb132d720936cea96ec3d9a58b338`, 2 paths, +180 -9, `git diff --cached --check` clean); it was asked to verify that F1 is repaired (each of the five steps against the panel, the camera store, SS and the vessel's two reads and its write, and what each step needs in order to be done), the discrimination claim of step 3 (by hand simulation on the base's `toggleSource` and on the built SS), steps 4 and 5 for every readback, step 1's fallback (press SOURCE BINDINGS twice, which sends both reads again), the pull request's paragraph against the five steps, the provenance and Status lines, and that nothing else changed. The slice commit was made while it was running, as its message says. **Result** (agent `b506eafe-17ee-4909-9ed6-ac101941caff`, about 21:37Z to 21:52Z, 877 s; the report is condensed in `review-code2-report.txt` in the lane's files): **NOT READY with three P3 findings of ordinary reach, all of the text, all in the optional check and its mirror in the pull request's text, and `Size findings` 0**, each verified by the orchestrator against the code: F2, a regression of revision 4 (step 1 waited for the two reads to have "answered", but a read that fails never answers: `useCameraMultiplexerStore.ts` keeps the empty map and the page says that the camera bindings have not been read, so the wait could not end where the fallback is meant to apply); F3 (step 4 trusted a read only "after every write had answered", although step 2 lets him go on when a write has failed); and F4 (the paragraph left out the wait after the retry of the reads). It held, by reading and hand simulation: F1's row requirement repaired; step 3's discrimination by four cases (SCREEN before the first answer, SCREEN after CAMERA was confirmed, the answers in the other order, and a first write that is refused); nine classes of readback; the reopening of the table and the claim about REFRESH DEVICES; the paragraph's parity apart from the wait; and the delta as exactly the provenance line, the Status line and the five steps. The Architect repaired the check in one hunk (`architect-f2-code2.req.md` and `architect-f2-code2.ans.txt`, 21:50:30Z to 21:52:23Z), which is revision 5; the block checker read the prompt clean again and emitted files byte-identical to the earlier oracle (`oracle-final3`).
- **Code, round 3** (the delta of revision 5; the same reviewer as round 2, by a follow-up message, about 22:10Z to 22:22Z; brief `review-code3-brief.md`, 9,218 bytes; condensed in `review-code3-report.txt`): **READY, with `Size findings` 0.** F2, F3 and F4 are resolved; the defined words (ended, pending, confirmed, holds) occur 27 times in the check and 25 in the paragraph and are true of the code for the real route's responses; the enumeration of the states of each request, steps 3 to 5 against every readback (nine classes), and the Architect's four further gaps held by hand simulation (a failed first write with a confirmed second, a refused restore, a final read that leaves him out); the paragraph kept all six waits of the steps; and the delta was the prompt's one path (+8 -8), with the `ui` tree unchanged. **One finding was recorded and not repaired (P3, injected-only, not a regression, not a size finding):** the check counts a write as confirmed when it ended with status 200, while the store (`useSourceBindingsStore.ts:91-104`) also requires a body with a truthy `ok` and an array `sources`; the real route's ordinary 200 always carries both (RP:771-824), so it arises only for an answer that the route does not send; the repair would be to add that acknowledgment to the definition and to the paragraph. It goes into the amendment of F503 as added evidence when that is filed.
- **Repairs, in all:** the contract review took three rounds and the brake; the contract was revised five times (revision 1, 24 hunks, which changed the blocks of TA; revision 2, 25 hunks of text; revision 3, 10 hunks, whose only change to a block is the two comment lines of SS-7; revision 4, one hunk of text, after round 1 of the code review; revision 5, one hunk of text, after round 2), and the built code was never repaired: SS and TA are the files of the oracle that the Builder was given.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates), as the contract's section 9 words them: **no new row** and **two amendments** of existing rows, **both of which stay open, and none is ticked**. **An amendment of F503** (P3, ordinary reach; size: small; the HXI lane as owner; the row stays open for its second part): this change repairs its first bullet: a press of the other button, made while the first change is the newest that waits, now sends a list that holds the first change, and if the vessel stores the two writes in the other order it still ends with the older list, which can lack the second choice. What stays: when no source list is known for a member (no read has succeeded yet, or the last one had no list for him, and no press for him has been confirmed since), both buttons show as pressed (PL:437); a press while nothing waits then sends a list computed from both sources, and if the vessel stores it, it replaces his stored choice (with only the camera stored, such a press of CAMERA sends `["screen"]`). Its condition: a read that fails with an error status or an exception keeps a list that is already known (SS:48-51 and 65-68 on the read tree; the lines are to be read again at the filing). Added evidence: a 200 can leave a member out (if reading one profile throws, the vessel answers with the members it had so far, RP:756-768). To decide: what the buttons show before his list is known, and what a press does when the read fails or hangs. **An amendment of F491** (P4, reach not shown; size: no; evidence only): P-6 sets the order of two confirmations for the sources, the earlier write confirmed after the newer one, and the buttons then show its list until the next confirmation; that shows what the page does with such an order, not that it occurs, and the page cannot tell which write the vessel stored last, so ignoring the older confirmation is not a plain repair. Nothing for the main lane (vessel); this implementation does not settle the order of two writes at the vessel. Row F503 is repaired in its first part by this change and is not ticked; #2034 stays open.
