# BF-1190 -- a second press of Save Note before the answer does not save the note twice

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31

**Revised by:** the HXI orchestrator, 2026-12-31, after round 1 of the contract review (five P4 text findings, none in the blocks: the comparison that empties the box and the statements about the focus after a saved note qualified; the empty-text exception of "focusable"; the browser statements labelled by reading; the credential clause of a rejected alternative; a false count) and after round 2 (one P4 text finding, in the text of that repair: what the box and the button show after a save that was answered while the text had been edited depends on the current text, not on whether he typed). The blocks, the tests and the mutation table are as the Architect wrote them.

**Status:** draft, before the contract review
**Issue:** #2034 (the row filed after batch 8's merge: `<F number>`). It stays open.
**Depends on:** BF-1184 (the panel and the test file as it left them). BF-1191 and BF-1192 may merge before or after it.
**Tests:** 6 new runs in 1 existing file. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `10c045679675a34894b19ac6559e9741ec91dc69` (read at `5fa024acae6bbabbbb28048057e362db60621e2b`). The orchestrator re-anchors on the merged tree.

## 0. Scope

In Personnel's Clinical view, Save Note sends one request at a time for each crew member. While it runs, that crew member's button is dimmed and busy, and a press does nothing. UI only.

**Short names:** **CL** `ui/src/components/clinical/ClinicalPanel.tsx`; **CT** `ui/src/components/clinical/ClinicalPanel.test.tsx`; **TA** `ui/src/components/clinical/ClinicalPanel.members.bf1184.test.tsx`; **HK** `ui/src/components/personnel/useMemberState.ts`; **BT** `ui/src/components/ui/Button.tsx`. **X** and **Y** are two crew members.

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| CL-1 to CL-6, TA-1, TA-2 | 6 | 6 fail | 1 to 12 | 628 files, 7,735 passed |

## 1. Problem

- The button is off only while the text is empty (CL:755).
- `submitNote` keeps no mark of a running save (CL:363-397). The box is emptied only by the answer (CL:393), so a second press sends the same text again (CL:369-373).
- The vessel gives each request a new id and stores it (`src/probos/cognitive/clinical_notes_store.py:139-163`, called at `src/probos/routers/counselor.py:273-277`). No route of `counselor.py` removes a note.

So the note stands twice in the crew member's confidential record, and this view cannot remove either one.

**Reach.** Ordinary: a slow answer and a second press. Not measured in a browser.

## 2. Solution

**Rule.** One save at a time for each crew member. The mark is set at the press and ends with the request, whatever the outcome.

**What the Captain sees** (what the code is expected to give, by reading; no browser was measured)

| He does | Today | Now |
|---|---|---|
| presses Save Note | the button looks ready | it is dimmed, its text stays `Save Note`, and the pointer over it shows waiting |
| presses again before the answer (click, Enter or Space) | a second note | nothing |
| types on while the save runs | he can, and it is kept | the same |
| selects Y while X's save runs | Y's button works | the same. At X again, X's button is still busy |
| the note is saved | the box is emptied if its text is still the text of the press, and keeps what he typed after it otherwise | the same; the button is ready again, or off while the box is empty |
| the save fails | the failed-save line and the text | the same, and the button works again |

**How**

- **Two marks, one owner.** `saving`, a ref that holds a set of crew member ids, is read at the press, so it refuses a second press even before the page has drawn the first. `notePending`, from `useMemberState` with 0 or 1 (the hook takes text or a number), draws the button. `submitNote` sets both and its `finally` ends both. The skill request card has the same pair (`SkillRequestPanel.tsx:113, 190`).
- **The shared button.** `pending` marks the button busy, stops click, Enter and Space, and keeps it focusable (BT:53-59, 70-78; the caller's native `disabled`, here for an empty text, stays as it is: BT:66-78, so a button whose box is empty is not focusable, pending or not). A native `disabled` while the save runs would drop the focus, by reading (BT:53-54).
- **`disabled` stays as it is:** only for an empty text. An OK answer ends the mark, and empties the box in the same step only if its text still equals the untrimmed text captured at the press (the rule of BF-1184), so the button goes from busy to off. Otherwise the current text is retained, and after the answer the button is ready only when that text has a character other than white space; a text of white space only keeps it off, as before.
- **The words.** Issue Order and Acquire also keep their text while they are busy (`StandingOrders.tsx:341-355`, `SkillManagement.tsx:392`). A screen reader gets `aria-busy`. The colour follows the panel's own rule, amber for active and dim for inactive (CL:22).

### Limits

- **The marks last while the Clinical view is mounted,** as the texts do. If he opens another Personnel tab during a save, the request goes on, but the mark and the text are gone when he returns. The list is read again then, and leaves the note out if it was read before the vessel stored it.
- **There is no time limit.** A request that never ends keeps that crew member's button busy. He can still edit and copy the text, and save for another crew member. Another Personnel tab or a reload frees the button and drops the text.
- **A failed-save line does not prove that nothing was stored.** If the connection ends after the vessel stored the note, the line shows, and the next press stores it again. Today too.
- **Two browser windows** do not know of each other's saves. Today too.
- **After a saved note whose box is then empty the button is off,** and a focus on it is expected, by reading, to fall to the page. Today too (section 9). If the text when the answer comes is not the text captured at the press, the box is not emptied, and the button is then ready only when that text has a character other than white space (off otherwise).
- **The button takes the panel's typeface,** as its box has, and is at least 24 px high and wide (BT:23-42, 79-81; by reading).

### Rejected

- **The drawn mark alone.** Without the ref, two presses before a render both send.
- **A native `disabled` while the save runs.** It drops the focus, by reading (BT:53-54).
- **`CrewWrites` (`crewWrites.ts`), which Issue Order uses.** It sends through another sender, so it would add the page-address bearer token when one is present, change the failed-save wording and bypass `fetchImpl`.
- **Clearing the box at the press.** A refused save would lose the text.
- **`disabled={empty && !pending}`, as Issue Order has it.** It differs only if he empties the box during the save, and the focus is in the box then.
- **An id from the page that lets the vessel drop a repeat.** It would also cover the lost answer, but it needs the vessel (section 9).

## 3. The change

All blocks are in `ui/src/components/clinical/ClinicalPanel.tsx`, in this order. Each SEARCH occurs once.

**CL-1.**

```
<<<<<<< SEARCH
import { useMemberState } from '../personnel/useMemberState';
import { Sparkline } from './Sparkline';
=======
import { useMemberState } from '../personnel/useMemberState';
import { Button } from '../ui/Button';
import { Sparkline } from './Sparkline';
>>>>>>> REPLACE
```

**CL-2.**

```
<<<<<<< SEARCH
  const [noteError, setNoteError] = useMemberState<string>(selectedId ?? '', '');
=======
  const [noteError, setNoteError] = useMemberState<string>(selectedId ?? '', '');
  // BF-1190: one save at a time for each crew member. `saving` refuses a press at once; `notePending` (1 while it runs) draws it.
  const saving = useRef(new Set<string>());
  const [notePending, setNotePending] = useMemberState<number>(selectedId ?? '', 0);
>>>>>>> REPLACE
```

**CL-3.**

```
<<<<<<< SEARCH
    if (!body) return;
    setNoteError('');
    try {
=======
    if (!body) return;
    if (saving.current.has(selectedId)) return;
    saving.current.add(selectedId);
    setNotePending(1);
    setNoteError('');
    try {
>>>>>>> REPLACE
```

**CL-4.**

```
<<<<<<< SEARCH
      setNoteText(current => (current === noteText ? '' : current));
    } catch {
      setNoteError('Failed to save note. Try again.');
    }
  }, [doFetch, selectedId, noteText]);
=======
      setNoteText(current => (current === noteText ? '' : current));
    } catch {
      setNoteError('Failed to save note. Try again.');
    } finally { // BF-1190: also after a refusal or an error
      saving.current.delete(selectedId);
      setNotePending(0);
    }
  }, [doFetch, selectedId, noteText]);
>>>>>>> REPLACE
```

**CL-5.**

```
<<<<<<< SEARCH
  const s = streams ?? EMPTY_STREAMS;
  const latestZone = s.zones.length > 0 ? s.zones[s.zones.length - 1].zone : null;
=======
  const canSave = noteText.trim().length > 0 && notePending === 0;
  const s = streams ?? EMPTY_STREAMS;
  const latestZone = s.zones.length > 0 ? s.zones[s.zones.length - 1].zone : null;
>>>>>>> REPLACE
```

**CL-6.**

```
<<<<<<< SEARCH
                <button
                  type="button"
                  data-testid="clinical-note-submit"
                  aria-label="Save clinical note"
                  disabled={noteText.trim().length === 0}
                  onClick={() => void submitNote()}
                  style={{
                    fontSize: 11,
                    fontWeight: 700,
                    letterSpacing: 0.5,
                    color: noteText.trim().length === 0 ? DIM : AMBER,
                    background: 'transparent',
                    border: `1px solid ${noteText.trim().length === 0 ? DIM : AMBER}55`,
                    borderRadius: 4,
                    padding: '5px 12px',
                    cursor: noteText.trim().length === 0 ? 'default' : 'pointer',
                  }}
                >
                  Save Note
                </button>
=======
                <Button
                  data-testid="clinical-note-submit"
                  aria-label="Save clinical note"
                  disabled={noteText.trim().length === 0}
                  pending={notePending === 1}
                  onClick={() => void submitNote()}
                  style={{
                    fontSize: 11,
                    fontWeight: 700,
                    letterSpacing: 0.5,
                    color: canSave ? AMBER : DIM,
                    background: 'transparent',
                    border: `1px solid ${canSave ? AMBER : DIM}55`,
                    borderRadius: 4,
                    padding: '5px 12px',
                    cursor: canSave ? 'pointer' : 'default',
                  }}
                >
                  Save Note
                </Button>
>>>>>>> REPLACE
```

The dependencies of `submitNote` stay: `setNotePending`, like the two setters beside it, belongs to `selectedId`, which is one of them. `saving` is a ref.

## 4. Tests

Both blocks are in TA, whose network double, `hold` and helpers the new cases use as they are.

**TA-1.**

```
<<<<<<< SEARCH
 * made when the request is made. A request that is not listed fails the case. */
=======
 * made when the request is made. A request that is not listed fails the case. BF-1190 (the last describe): one save at a time for
 * each crew member. */
>>>>>>> REPLACE
```

**TA-2.**

```
<<<<<<< SEARCH
    expect(screen.getByTestId('clinical-notes-empty').textContent).toBe('No notes recorded');
  });
});
=======
    expect(screen.getByTestId('clinical-notes-empty').textContent).toBe('No notes recorded');
  });
});

describe('BF-1190: Save Note sends one request at a time for each crew member', () => {
  const AMBER = 'rgb(240, 176, 96)';
  const DIM = 'rgb(102, 102, 128)';
  const save = (): HTMLButtonElement => screen.getByTestId<HTMLButtonElement>(SAVE);
  const busy = (): string | null => save().getAttribute('aria-busy');
  const marks = (): unknown[] => [busy(), save().getAttribute('aria-disabled'), save().disabled, save().style.color];

  it('S-1 a second press before the answer sends nothing', async () => {
    const give = hold(X_SAVE);
    await open();
    await select('x');
    type('Slept badly.');
    await press(SAVE);
    expect(writes, 'premise: one save was sent').toEqual([{ at: X_SAVE, sent: { body: 'Slept badly.' } }]);
    await press(SAVE);
    expect(writes).toHaveLength(1);
    await give();
    expect([box(), listed()]).toEqual(['', ['Slept badly.', OLD_X]]);
  });

  it.each([
    { what: 'refused', failed: (): Answer => answer({ detail: 'clinical_notes_unavailable' }, 503) },
    {
      what: 'broken off',
      failed: (): Answer => ({ ok: true, status: 200, json: () => Promise.reject(new TypeError('network error')) }),
    },
  ])('S-2 [$what] a save that fails keeps the text, and the next press sends it', async ({ failed }) => {
    const works = routes.get(X_SAVE) as Route;
    routes.set(X_SAVE, failed);
    const give = hold(X_SAVE);
    await open();
    await select('x');
    type('Slept badly.');
    await press(SAVE);
    expect(writes, 'premise: one save was sent').toHaveLength(1);
    expect(busy()).toBe('true');

    await give();
    expect([box(), screen.getByTestId(ERROR).textContent]).toEqual(['Slept badly.', 'Failed to save note. Try again.']);
    expect(busy()).toBeNull();
    routes.set(X_SAVE, works);
    await press(SAVE);
    expect(writes).toHaveLength(2);
    expect([box(), listed()]).toEqual(['', ['Slept badly.', OLD_X]]);
  });

  it('S-3 a save for one crew member does not hold the button of another, and still runs when the first is selected again', async () => {
    const give = hold(X_SAVE);
    await open();
    await select('x');
    type('Slept badly.');
    await press(SAVE);
    expect(writes, 'premise: one save was sent, for X').toHaveLength(1);

    await select('y');
    type('Fit for duty.');
    expect(busy()).toBeNull();
    await press(SAVE);
    expect(writes[1]).toEqual({ at: Y_SAVE, sent: { body: 'Fit for duty.' } });
    expect([box(), listed()]).toEqual(['', ['Fit for duty.', OLD_Y]]);

    await select('x');
    expect([box(), busy()]).toEqual(['Slept badly.', 'true']);
    await press(SAVE);
    expect(writes).toHaveLength(2);
    await give();
    expect([box(), busy(), listed()]).toEqual(['', null, ['Slept badly.', OLD_X]]);
  });

  it('S-4 while a save runs the button is busy, dim and focusable; after it the next note can be saved', async () => {
    const give = hold(X_SAVE);
    await open();
    await select('x');
    type('Slept badly.');
    save().focus();
    expect(marks(), 'premise: the button is ready').toEqual([null, null, false, AMBER]);
    await press(SAVE);
    expect(marks()).toEqual(['true', 'true', false, DIM]);
    expect(document.activeElement).toBe(save());

    await give();
    expect(marks()).toEqual([null, null, true, DIM]);
    type('Ate well.');
    expect(marks()).toEqual([null, null, false, AMBER]);
    await press(SAVE);
    expect(writes).toHaveLength(2);
    expect(listed()).toEqual(['Ate well.', 'Slept badly.', OLD_X]);
  });

  it('S-5 two presses before the page has drawn the first send one request', async () => {
    const give = hold(X_SAVE);
    const drawn: (string | null)[] = [];
    await open();
    await select('x');
    type('Slept badly.');
    await act(async () => {
      save().click();
      drawn.push(busy());
      save().click();
    });
    expect(drawn, 'premise: the first press was not drawn when the second came').toEqual([null]);
    expect(writes).toHaveLength(1);
    await give();
    expect(listed()).toEqual(['Slept badly.', OLD_X]);
  });
});
>>>>>>> REPLACE
```

| Case | On the base: the first failing assertion |
|---|---|
| S-1 | the requests after the second press: 2, not 1 |
| S-2, both runs | the busy mark while the save is held: null |
| S-3 | the box and the mark at X again: the mark is null |
| S-4 | the marks while the save is held: not busy, amber |
| S-5 | the requests: 2, not 1 |

- **No hang.** On the base a second request at X is answered at once, because `hold` holds only the first. A held answer is released in the file's `afterEach`, also after a failed assertion.
- **No timer.** `components/clinical/`, HK and BT start none, so no case has one to end.
- **"Broken off"** is an answer whose body ends before it is read. It reaches the same `catch` as a request without an answer.
- **The focus.** jsdom keeps the focus on a natively disabled button too, so in S-4 the `disabled` value carries the rule, not the focus line.
- **Not covered:** Enter and Space. `Button.test.tsx:132-153` shows that a pending button stops both.

**The tests that press Save Note.** `SAVE\)` and `clinical-note-submit` over `components/clinical/` give 10 presses in two files.

| Test | What it does | Result |
|---|---|---|
| CT:144 | one press, answered at once; asserts the request and the listed note | stays green |
| TA T-1 (`:118, 122, 128`) | a press with an empty box, then one for Y and one for X, each answered at once | stays green |
| TA T-2, T-4, T-5 (`:139, 180, 192`) | one held save each; none presses again before the answer or reads the button | stay green |
| TA T-3 (`:160, 170`) | a held refusal, then a second press after its answer | stays green |
| TA T-8 (`:241`) | one press, answered at once | stays green |

**No browser row.** An ordinary double click is two events. By reading, React draws the first one's state before the second arrives, so the drawn mark already stops it; S-5 is stricter, with no render between the presses. The button is one element throughout and only its attributes change. The shared button's focus while it is pending has its own browser spec, `ui/e2e/bf1064-pending-focus.spec.ts`.

## 5. Enumeration

**The class:** a press in this panel that sends a write and leaves its control ready. In `components/clinical/` without tests, `doFetch\(` gives 4 calls (CL:294, 325, 326, 369), and only the last one writes. The late answers in CL were BF-1184's. The writes of the other Personnel panels were not searched here.

## 6. Mutation table

12 rows, all in CL. Each `old` occurs once in the final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | `old` | `new` | Killed by |
|---|---|---|---|
| 1 | `if (saving.current.has(selectedId)) return;` | `void saving;` | S-5 |
| 2 | `if (saving.current.has(selectedId)) return;` | `if (notePending === 1) return;` | S-5 |
| 3 | `if (saving.current.has(selectedId)) return;` | `if (saving.current.size > 0) return;` | S-3 |
| 4 | `setNotePending] = useMemberState<number>(selectedId ?? '', 0);` | `setNotePending] = useState(0);` | S-3 |
| 5 | `saving.current.add(selectedId);` | `void saving;` | S-5 |
| 6 | `setNotePending(1);` | `void setNotePending;` | S-4 |
| 7 | `saving.current.delete(selectedId);` | `void saving;` | S-2, both runs |
| 8 | `setNotePending(0);` | `void setNotePending;` | S-2, both runs |
| 9 | `} finally { // BF-1190: also after a refusal or an error` | `} { // BF-1190: also after a refusal or an error` | S-2 ['refused'] |
| 10 | `pending={notePending === 1}` | `pending={false}` | S-4 |
| 11 | `disabled={noteText.trim().length === 0}` | `disabled={!canSave}` | S-4 |
| 12 | `noteText.trim().length > 0 && notePending === 0;` | `noteText.trim().length > 0;` | S-4 |

- **Rows 1, 2 and 5** leave only the drawn mark. S-1 passes with them, because the pending button stops its second press.
- **Row 9** ends the marks after the `catch` but not after the refusal's early `return`. No one-line row keeps them only after an exception, because every outcome shares the `finally`; rows 7 and 8 cover that outcome through S-2 ['broken off'].
- **Row 11** is the native `disabled` that would drop the focus, by reading.

The campaign runs once, on the reviewed tree. Its baseline is TA (16 runs) and CT (7), and every row runs both. Record the base tree and the sha256 of CL, HK and BT.

## 7. Milestones

One Builder delegation, about 10 tool calls; stop and report at 20. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in CL, CT, TA, HK or BT since the tree in the header goes to the Architect. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of CL and TA as the blocks produce them.
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
4. **Measures the base counts** of Run B, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B (4) | CT, `CrewPersonnelConsole.test`, `PersonnelLifecycle.ad1312s4`, `singleEntry.guard.ad1308` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** A: 16. B: 27 by BF-1184's record (7, 8, 8 and 4).

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. TA is expected to read 0. BF-1184's record has 4 lines in `CrewPersonnelConsole.test`. More than 0 in TA, or a rise in a file of Run B, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 and TA-2 on the base; Run A | 16 run, 6 fail and 10 pass, each fail at the assertion of section 4, no hang |
| M2 | CL-1 to CL-6; Runs A and B | A 16; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 12 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The route, the request and its body (`{ body }`), and the failed-save line and its words.
- When the note is listed and when the box is emptied (BF-1184).
- The box stays editable while a save runs.
- Save Note is off while the text is empty.
- The roster, the rows, the reads, and what a 403 does on a read or on a save.
- HK, BT, CT, the ten cases of BF-1184, the other Personnel panels, the vessel, and the files of BF-1191 and BF-1192.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: the row filed after batch 8's merge, `<F number>` on #2034.

**New row for #2034,** after a duplicate search (`Issue Order`, `Save Note`, `focus` over the issue's body and comments):

- **After a saved note, an issued order or an acquired skill the focus falls to the page** (P4, ordinary reach: he presses the button and the vessel takes it; pre-existing; by reading; size: small). The answer empties the field when its text is still the text of the press, and the empty field disables the focused button natively (CL:755, `StandingOrders.tsx:346`, `SkillManagement.tsx:394`). BT:53-54 gives the rule.

**Unchanged rows:** F466 (the roster read) and F205 (the raw textarea). This change moves their line numbers.

**For the main lane (vessel):** nothing that this change needs.

**Considered, deferred:** an id from the page with each note, so that the vessel stores a repeat after a lost answer only once.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. While a save for a crew member runs, no press for that crew member sends a request, also before a render.
2. A save for one crew member never holds or marks another one's button.
3. Both marks end after an OK answer, a refusal and an exception, and always together.
4. While a save runs the button is not natively disabled, unless its text is empty.
5. After an OK answer the mark ends, and the box is emptied in the same render only if its text still equals the untrimmed text captured at the press.
6. Every new case fails on the base at the assertion of section 4, ends there, and leaves no request behind.
7. CL and TA compile under `strict`, and no import becomes unused.
8. Each `old` of section 6 occurs once in the final file, and each `new` compiles.
9. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1190, claimed on #2173 (`8253697093`). The Architect found no use in the commit messages of all refs or in this tree on 2026-12-31. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1190 -- a second press of Save Note before the answer does not save the note twice (<date>, #2034)
- **The rule.** In Personnel's Clinical view, Save Note sends one request at a time for each crew member. The mark is set at the press and ends with the request: an OK answer, a refusal or an exception. A save for one crew member does not hold the button of another.
- **Two marks.** A ref holds the crew members whose save runs, and refuses a press before the page has drawn the one before it. A value kept by crew member (`useMemberState`) draws the button. `submitNote` sets both and one `finally` ends both.
- **The button** is the shared one with its pending marks: dimmed, busy and focusable while its box is not empty (an empty box keeps the native `disabled`, also during a save), with the same words. The box stays editable while a save runs.
- **What it does not cover.** The marks last while the Clinical view is mounted: another Personnel tab or a reload drops them with the text, while the request goes on; the list that is read on return leaves the note out if it was read before the vessel stored it. There is no time limit: a request that never ends keeps that crew member's button busy until then. A failed-save line does not prove that nothing was stored: if the connection ends after the vessel stored the note, the next press stores it again (as before). Two browser windows do not know of each other's saves (as before). After a saved note whose box is then empty the button is off, and a focus on it is expected, by reading, to fall to the page (as before).
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1190 (<date>), #2034 -- a second press of Save Note before the answer does not save the note twice.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: the new row of section 9, F466 and F205.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: a second press of Save Note does not store the note twice`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1190: Save Note sends one request at a time for each crew member (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1190 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In Personnel's Clinical view, a second press of Save Note before the vessel had answered stored the note twice, and the view cannot remove one.
  - Now one save runs at a time for each crew member. While it runs the button is dimmed and busy and a press does nothing; the box can still be edited, and a note about another crew member can be saved. After a failed save the text is still there and the button works again.
  - What it does not do: there is no time limit, so a request that never ends keeps that crew member's button busy until another Personnel tab is opened or the page is reloaded, and both drop the text. If the connection ends after the vessel stored a note, the failed-save line shows and the next press stores it again, as before. Two browser windows do not know of each other's saves, as before. After a saved note whose box is then empty the button is off, and a focus on it is expected to fall to the page, as before (not measured in a browser).
  - The button now has the panel's typeface.
  - No request body changes. It was tested in jsdom. No browser was measured.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite on the candidate: **628** files, **7,735** passed, 1 skipped with this change alone. If the measured base differs from 628 files and 7,729 passed, add 6 passed and no file to it.

**The Captain,** optional, after rebuilding `ui/dist`; not run against the real vessel. This check stores a note that the view cannot remove, so do it only with a note he wants to keep: in the Clinical view, select a crew member, type the note and double-click Save Note. The note is listed once.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 12 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: the shared pending button (AD-1202 1b, BF-1064), the ref beside a drawn mark (the skill request card), and the value kept by crew member (BF-1181, BF-1184). BF-1184's contract found this row.

**External.** No search: the page already has the pattern, and the change only applies it.

**Blind spots that the row does not name**

- X's save must not hold Y's button, and must still show at X when he returns.
- A failed-save line can stand over a stored note (Limits).
- The focus after a saved note (section 9).

## 15. Verified Against Codebase (2026-12-31, tree `5fa024aca`)

| Claim | Line |
|---|---|
| the text and the error by crew member; the save; the box; the button | CL:282-283; 363-397; 732-749; 751-770 |
| a refusal returns early; an exception goes to the `catch` | CL:374-378; 394-396 |
| the hook: text or number, one value for each crew member, a setter that belongs to its render's crew member | HK:7-16 |
| the shared button: the pending marks, the stopped press, the wait cursor, a caller's `disabled` stays native | BT:46-59, 66-84 |
| tests of a pending button: click, Enter and Space do nothing; `disabled` wins | `ui/src/components/ui/__tests__/Button.test.tsx:132, 192` |
| the vessel stores each request under a new id, and answers `{id}` or a 503 | `clinical_notes_store.py:139-163`; `counselor.py:249-284` |
| the console's typeface; the view's only production mount | `CrewPersonnelConsole.tsx:232`; `:421` |
| TypeScript does not report unused locals | `ui/tsconfig.json:15` |

### Absence Verified

- **No route removes a note.** `@router\.(post|delete|put|patch)` over `counselor.py`: 3 lines, all `post` (`:150, 186, 249`).
- **No timer in `components/clinical/`.** `setTimeout`, `setInterval`, `requestAnimationFrame`, `setImmediate`: 0. HK and BT were read whole: none.
- **No other test or browser spec presses Save Note.** `ClinicalPanel`, `clinical-note`, `Save Note`, `Save clinical note` or `counselor/notes` over `ui` without `node_modules`: the panel, CT, TA, a comment in `ZoneStrip.tsx` and the import and mount in `CrewPersonnelConsole.tsx`.
- **One test reads CL as text.** `import\.meta\.glob`, `\?raw` and `readFileSync` over `ui/src`: only the glob of `singleEntry.guard.ad1308.test.ts:9-12` reaches CL. By BF-1184's contract it looks for three navigation names, and this change adds none.
- **The number is free.** `BF-1190` or `bf1190` over this tree: 0. `git log --all --grep=BF-1190`: 0.
- **The tracker anchors occur once.** `^## Era V ` in `DECISIONS.md`: line 11. `# ProbOS Progress` is line 1 of `PROGRESS.md`.

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines, the mutation killers and the change of typeface are by reading.

## Build notes

Built on 2026-12-31 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f203` on the branch `fix/bf-1190-a-second-press-of-save-note-before-the-answer-does-not-save-the-note-twice-20261231`, cut from `6bd4c238e` (the head of the HXI batch 8 branch, which was merged as #2356 on 2026-12-31 at 14:32:59Z by the merge commit `1863f13930e5`; its `ui` tree is `10c045679675a34894b19ac6559e9741ec91dc69`, which `origin/main` has too), and merged, with the other items of batch 9 (BF-1190, BF-1191 and BF-1192), into the batch branch `fix/bf-1190-bf-1191-bf-1192-the-hxi-batch-9-20261231`, cut from `origin/main` `1863f13930e5b0d34442e5a484c3a4e30656f2dd` (the merge of batch 8's pull request #2356, merged 2026-12-31 at 14:32:59Z; its `ui` tree is `10c045679675a34894b19ac6559e9741ec91dc69`) by three merge commits (`7b8eb2794` for BF-1190, `535bbc2d8` for BF-1191 and `f3a331441` for BF-1192; the batch's `ui` tree is `144746219251bb40846f191eca704db3da3194d1`, which differs from `10c045679675` only by the 7 `ui/` paths of the three items; no merge conflict arose), and then `origin/main` `d18492278a50d09eea7c22e1fa998422c5fd9860` (the main lane's pull request #2357, merged 2026-12-31 at 15:51:46Z: 20 paths, none of them under `ui/`) by a fourth merge commit, `c46cdb1f5`, also without a conflict (none of its paths is one of this batch's), which leaves the batch's `ui` tree at `144746219251`. One change for #2034 (the row filed after batch 8's merge, F481): **BF-1190**: a second press of Save Note before the answer does not save the note twice. UI and documents only; no new AD number. The number BF-1190 was claimed on #2173 (`8253697093`, with BF-1191 to BF-1195), and the main lane confirmed it (`8254208895` at 12:39Z and `8256798610` at 14:32Z); the orchestrator enumerated the BF numbers on 2026-12-31 at 14:46Z (`enum_bf_numbers.py --floor 1184`; the record is `bf-enum-b9-bf1192.txt` in the lane's files): BF-1190 and BF-1191 stood in git subjects and in prompt files only in this batch's own commits and BF-1192 only in the notes of #2173 (its contract was committed at 14:47Z), in no issue title (the highest in a title is BF-1158) and in no row of the roadmap's Bug Tracker (the highest there is BF-927); the notes of #2173 name BF-1190 to BF-1195 as the lane's and BF-1187 to BF-1189 and BF-1196 and higher as the main lane's. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1190-a-second-press-of-save-note-before-the-answer-does-not-save-the-note-twice.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-31 and revised twice by the orchestrator: revision 1 after contract review round 1 (five P4 text findings, all verified and adopted: the comparison that empties the box, the empty-text exception of "focusable", browser statements labelled as read from the code, a conditional credential clause and a false line count) and revision 2 after round 2, a review of the delta (one P4 text finding, adopted: the clauses about a text typed during the save promised the wrong completion state). It was committed before the code, as `24660dbfd` (revision 2) at 14:07:28Z. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1190: Save Note sends one request at a time for each crew member.** In Personnel's Clinical view the Save Note button was off only while the text was empty (`ClinicalPanel.tsx:755` on the base), and `submitNote` kept no mark of a request that was running, so a second press before the answer sent the same text again and the vessel stored it as a second note (`src/probos/cognitive/clinical_notes_store.py:130-163`, `write_note`: each request is a new note). Now `ClinicalPanel.tsx` keeps two marks for each crew member: `saving`, a `Set` of crew member ids in a `useRef`, read at the press, so that it refuses a second press even before the page has drawn the first, and `notePending`, a `useMemberState` of 0 or 1 (the existing hook, which is not changed) that draws the button; both are set at the press and both end in one `finally`, after an OK answer, a refusal and an exception. The native button is the shared `Button` with its `pending` marks (busy, dimmed, and a click, Enter or Space that does nothing, while it stays focusable); the native `disabled` stays for an empty text; the text `Save Note`, the testid and the aria-label stay; the colour follows a new `canSave`. The box stays editable during a save, and BF-1184's rule is unchanged: it is emptied only if its current text equals the untrimmed text captured at the press; if the text then is not the text captured, the box is not emptied and the button is ready only when that text has a character other than white space. Limits, as the contract states them: the marks last while the Clinical view is mounted (another Personnel tab or a reload drops them, and the request goes on); there is no time limit, so a request that never ends keeps that crew member's button busy while he can still edit, copy and save for another crew member; a failed-save line does not prove that nothing was stored (a connection that ends after the vessel stored the note shows the line, and the next press stores it again: as today); two browser windows do not know of each other's saves; the focus that falls to the page when a saved note empties the box and so turns the button off is as it was before (by reading; a row of its own); and only jsdom was measured, no browser.
- **The files.** Production (1): `ui/src/components/clinical/ClinicalPanel.tsx` (778 to 789 lines, +17 and -6; six SEARCH/REPLACE pairs, CL-1 to CL-6). Tests: 1 existing file changed, `ui/src/components/clinical/ClinicalPanel.members.bf1184.test.tsx` (TA, 264 to 372 lines, +109 and -1; two blocks, TA-1 and TA-2): 6 new runs (S-1, S-2 as two runs, S-3, S-4 and S-5) in a new describe at the end of the file, 16 runs in the file; no existing case changes and none is retired. Two paths in all, 126 insertions and 7 deletions (the commit `c56dc07e6` at 14:30:04Z). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied TA-1 and TA-2, then CL-1 to CL-6, checked by hash. The orchestrator compared the hashes itself, on the work tree and again on the commit: `ClinicalPanel.tsx` `4D77D5B0A2B8274B9574DAC722D49836695430E83B7910E534A57FA328B9D129` (the base's is `A0D9BD8E72F87A1897A49ECE8EF458A52787B09544FA2E873C8ED47D09F523D1`) and TA `6804F9AF06CAFB985C475861A4A7D2131E20AE45FD42B0FE144E27EEE79D9B63` (the base's is `A51D3DC55AD31CB5424B7A56990B94C00531A69EA45BC710E4BEC31085B5C8C4`). The block checker read revision 2 CLEAN (6 production blocks, 2 test blocks, 1 tracker block, 0 new files, 9 SEARCH/REPLACE pairs, 12 mutation rows).
- **Not changed,** as the contract's section 8 lists: the route, the request and its body, and the failed-save line and its words; when the note is listed and when the box is emptied (BF-1184); the box stays editable while a save runs; Save Note is off while the text is empty; the roster, the rows, the reads, and what a 403 does on a read or on a save; `useMemberState.ts`, `Button.tsx`, `ClinicalPanel.test.tsx`, the ten earlier cases of BF-1184's file, the other Personnel panels and the vessel; and the files of BF-1191 and BF-1192.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA (16 runs, 6 of them new); **B** = four neighbouring files (`ClinicalPanel.test` 7 runs, `CrewPersonnelConsole.test` 8, `PersonnelLifecycle.ad1312s4` 8 and `singleEntry.guard.ad1308` 4). **The base** is the tree of `6bd4c238e` (a clean scratch tree, `D:\ProbOS-worktrees\speech-hxi-scratch9`; the candidate's TA was copied over the base's tracked file for the red table, and the file was restored from the index afterwards: 0 entries left). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record; Vitest's own `Start at` line in each retained log is a few seconds later), and for `npx tsc -b` the stamp of the guarded wrapper's ledger (`tsc-guarded.csv`), written when the run ended; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1190` of the lane's files; the raw logs are in `G:\hxi-tmp\hxi-capped\`). Each run was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (14:12:04Z) | exit 0 (22.9 s, peak 1,459 MB) |
| The red table (TA over the base's code, 14:12:09Z) | **A: 16 run, 6 failed and 10 passed**, exit 1 (3.9 s, peak 337 MB), with no hang and no `not wrapped in act` line, each failure at the assertion the contract names: S-1 and S-5 at the number of requests (2, not 1), both runs of S-2 at the busy mark (`null`, not 1), S-3 at the returning member's mark (`['Slept badly.', null]`) and S-4 at the marks of the button (`[null, null, false, ...]`) |
| Green on the candidate (14:12:24Z) | **A 16 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (3.3 s, peak 366 MB) |
| B on the base (14:12:38Z) | **27 passed** (4 files; 17.4 s, peak 448 MB), 4 `stderr |` headers, 4 `not wrapped in act` lines, all in `CrewPersonnelConsole.test.tsx` |
| B on the candidate (14:13:07Z) | **27 passed** (4 files; 17.4 s, peak 454 MB), each file's passed, failed and skipped counts equal to the base's (7, 8, 8 and 4), the same 4 headers and the same 4 act lines in `CrewPersonnelConsole.test.tsx` |

### Campaign of record

The mutation campaign is the 12 rows of the contract's section 6 over a baseline of 23 runs (TA 16 and `ClinicalPanel.test` 7; every row runs both files). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in a scratch work tree (`D:\ProbOS-worktrees\speech-hxi-camp9`) whose files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change of `ClinicalPanel.tsx` that the cases its cell names are to kill. **It ran once, as 13 runs (the baseline and 12 rows) from 14:18:04Z to 14:20:46Z (the stamps of the runs' logs): the baseline passed 23 of 23, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 365 to 389 MB, 4.7 to 5.5 s each).** The record is `campaign-bf1190.json` in the lane's files (the runner's log is `campaign-run.log`; the base tree is `6bd4c238e`). Rows 1, 2 and 5 leave only the drawn mark, so S-1 still passes (the pending button stops the second press) and only S-5, whose two presses have no render between them, fails; rows 3 and 4 make the mark one for all crew members or one that is not kept for each member, which only S-3 shows; row 11 is the native `disabled` that would drop the focus, and row 12 a `canSave` without the pending part, and only S-4 fails for each. Rows 6 to 10 fail more than the named case: row 6 (no pending mark set) also fails S-2 and S-3; rows 7 and 8 (a mark that is not ended, or a pending mark that is not cleared) also fail S-4 and the existing T-3 (and S-3 for row 8); row 9, which ends the marks after the `catch` but not after the refusal's early `return` (no one-line row keeps them only after an exception, because every outcome shares the `finally`), also fails T-3; row 10 (a button that is never drawn pending) also fails S-2 and S-3.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 16 runs and CT 7 runs | none (baseline) | none | 23 passed (23) | none |
| 1 | `ui/src/components/clinical/ClinicalPanel.tsx` | S-5 | 1 failed, 22 passed (23) | **S-5** |
| 2 | `ui/src/components/clinical/ClinicalPanel.tsx` | S-5 | 1 failed, 22 passed (23) | **S-5** |
| 3 | `ui/src/components/clinical/ClinicalPanel.tsx` | S-3 | 1 failed, 22 passed (23) | **S-3** |
| 4 | `ui/src/components/clinical/ClinicalPanel.tsx` | S-3 | 1 failed, 22 passed (23) | **S-3** |
| 5 | `ui/src/components/clinical/ClinicalPanel.tsx` | S-5 | 1 failed, 22 passed (23) | **S-5** |
| 6 | `ui/src/components/clinical/ClinicalPanel.tsx` | S-4 | 4 failed, 19 passed (23) | S-2, S-3, **S-4** |
| 7 | `ui/src/components/clinical/ClinicalPanel.tsx` | S-2, both runs | 4 failed, 19 passed (23) | **S-2**, S-4, T-3 |
| 8 | `ui/src/components/clinical/ClinicalPanel.tsx` | S-2, both runs | 5 failed, 18 passed (23) | **S-2**, S-3, S-4, T-3 |
| 9 | `ui/src/components/clinical/ClinicalPanel.tsx` | S-2 [refused] | 2 failed, 21 passed (23) | **S-2**, T-3 |
| 10 | `ui/src/components/clinical/ClinicalPanel.tsx` | S-4 | 4 failed, 19 passed (23) | S-2, S-3, **S-4** |
| 11 | `ui/src/components/clinical/ClinicalPanel.tsx` | S-4 | 1 failed, 22 passed (23) | **S-4** |
| 12 | `ui/src/components/clinical/ClinicalPanel.tsx` | S-4 | 1 failed, 22 passed (23) | **S-4** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1190-bf-1191-bf-1192-the-hxi-batch-9-20261231` at `f3a331441` (its `ui` subtree `144746219251bb40846f191eca704db3da3194d1`; against `origin/main` `1863f13930e5` (the merge of batch 8's pull request #2356), whose `ui` subtree is `10c045679675a34894b19ac6559e9741ec91dc69`, seven `ui/` paths differ). The merge of `origin/main` `d18492278a50` into the batch branch (the main lane's pull request #2357, merged at 15:51:46Z, which holds no `ui/` path: its `ui` subtree is still `10c045679675`), made after this run (the merge commit `c46cdb1f5`, 15:57:28Z), leaves the batch's `ui` subtree at `144746219251`; that does not make this run a measurement of the merged tree: four test files of the suite (`BridgeFaults.test.tsx`, `ownedStepsApi.test.ts`, `ApprovalWave.test.tsx` and `IntentSurface.bf812.test.tsx`) start a Python process with the work tree's `src` on `PYTHONPATH`, and the merge brought in changes under `src/` (seven files, among them `src/probos/cognitive/cognitive_agent.py`, which `ownedStepsApi.test.ts` imports); the pull request's CI runs the whole UI suite on the merge ref. `npx tsc -b` on the tree at `f3a331441`: exit 0 (23.8 s, peak 1,562 MB; the ledger `tsc-guarded.csv`, 15:42:05Z). The whole suite ran in three shards of one worker each through the orchestrator's runner, started together with the type check (the host had 32 logical processors and no gate of either lane), after the start note on the coordination issue (`8258499046`) and each after a read of that issue (shards at 15:41:44Z, 15:41:44Z and 15:41:44Z; the commit charges read at their starts: 63.1%, 63.1% and 63.1%): **628 files, 7,748 passed and 1 skipped** (shard 1: 210 files and 2,429 passed, 504.4 s, peak 1,401 MB; shard 2: 209 files and 2,800 passed, 535.1 s, peak 1,250 MB; shard 3: 209 files and 2,519 passed and 1 skipped, 487.9 s, peak 1,443 MB). The base is that `ui` subtree `10c045679675`, on which the whole-suite run of the previous batch measured **628 files, 7,729 passed and 1 skipped**; this batch adds 19 runs and no file (BF-1190 6 runs, BF-1191 4 runs and BF-1192 9 runs, each in an existing file), and 628 files and 7,729 + 19 passed are the measured 628 and 7,748. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page.** None: the contract's section 4 gives no browser row. An ordinary double click is two events, and by reading React draws the first one's state before the second arrives, so the drawn mark already stops it; S-5 is stricter, with no render between the presses. The button is one element throughout and only its attributes change, and the shared button's focus while it is pending has its own browser spec (`ui/e2e/bf1064-pending-focus.spec.ts`). The change was tested in jsdom only, and not against the real vessel.

### Review

- **Contract:** round 1 NOT READY (five P4 text findings, `Size findings` 0; all verified and adopted as revision 1), round 2 (a delta review by the same reviewer) NOT READY (one P4 text finding, `Size findings` 0: what the box and the button show when the text was edited during the save; repaired as revision 2); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run. No round 3, under the lane's rule for text-only repairs.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 10,876 bytes), run on the staged diff (index tree `add6aea91ce6fa8da675cc7da1551682005db885`; no test, build, browser or server was started by it): **READY, no finding, `Size findings` 0.** It compared the staged tree with the reviewed tree (`git diff --cached --exit-code` returned 0) and both SHA-256 values, enumerated the 12 mutation rows (each `old` once), searched 9 files for timer APIs and found none, derived the six base failures from the base's code by reading, and read the boundary to the shared `Button` and to the vessel's route; it ran no test and measured no runtime cost.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates): the row of the contract's section 9: after a saved note, an issued order or an acquired skill the focus falls to the page (P4, ordinary reach: the answer empties the field when its text is still the text of the press, and the empty field turns the focused button natively off: `ClinicalPanel.tsx:755`, `StandingOrders.tsx:346`, `SkillManagement.tsx:394`). The rows F466 (the roster read) and F205 (the raw textarea) are unchanged, and this change moves their line numbers. Row F481 is repaired by this change. #2034 stays open.
