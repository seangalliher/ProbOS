# BF-1241 -- A DISCARD during an APPLY says that the save goes on

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-02

**Status:** revision 1, after round 1 of the contract review
**Issue:** #2034. It stays open.
**Closed by this change, after the merge:** F326
**Depends on:** BF-1126 (merged) and batch 18 (the tree only, no behaviour)
**Tests:** 5 new runs in 1 existing file. No existing case changes.
**Tree of every anchor:** `HEAD:ui` = `21ec0d5fdffefac19ee182c1543bfb98f29a49bf` (read at `e22446c53b4e0fe83eacde0d848304b9df457c9f`). Blobs: TB `5369c6af84452ccb49b3d52c4c97cc081c45482b`, SP `49422ea291e0e423179ca71fb81c8e6b0f09d208`, TD `a2aea64f94c6966e3203f3196a3aedc7879d7291`, ST `a3d301adca377f727bf2ea0ae6afcf3d42445514`. The orchestrator re-anchors on the tree the batch is built on.

## 0. Scope

Two texts of the Settings panel. UI only.

**Short names:** **TB** `ui/src/components/settings/SettingsTopBar.tsx`; **SP** `ui/src/components/settings/SettingsPanel.tsx`; **TD** `ui/src/components/settings/__tests__/SettingsDraft.bf1126.test.tsx`; **ST** `ui/src/store/useSettingsStore.ts` (read only).

In this prompt's sentences, `APPLY in progress...` stands for the text in TB, which ends with the one character U+2026. The code blocks hold that character.

**Other changes.** `git diff --stat 911f5fbed HEAD -- ui` lists five files for batch 18. TB, SP and TD are not among them. BF-1221 changes `ThreadSidebar.tsx`, and BF-1240 `GroupChatHeader.tsx`. Every change edits the trackers.

| Blocks | New runs | TD on the base's code | Mutation rows | Whole suite, this change alone on the read tree |
|---|---|---|---|---|
| TB-1, SP-1 to SP-3, TD-1, TD-2 | 5 | 4 fail, 11 pass | 1 to 5 | 634 files, 8,019 passed, 1 skipped (predicted) |

## 1. Problem

While an APPLY runs, DISCARD (TB:32) and "Discard and close" (SP:77) empty the draft. They do not stop the save, because `discardDraft` leaves `applying` and the request alone (ST:292-293). The page does not say so:

- The close strip asks `Discard 1 unsaved change?` about a change that is being saved (SP:26, 104).
- The status bar says `APPLY in progress...`, as it did before the press (TB:185).

So the vessel can still save a change that he discarded.

**Reach.** Ordinary, by reading, not measured in a browser: he discards while an APPLY waits for one of its requests (ST:297-390). SP is mounted only in `ui/src/App.tsx:149`, so this is the full HXI, and not Compact or Mobile.

## 2. Solution

DISCARD keeps working during an APPLY, as BF-1126 decided. Two texts say what it does not do:

- **Status bar,** while an APPLY runs and the draft is empty: `APPLY in progress... Discarding does not stop it.`
- **Close strip,** while an APPLY runs: its question, followed by `An APPLY is running; discarding does not stop it.` This is part of the strip's `message`, so it is also in its accessible name (`ui/src/components/ui/ConfirmStrip.tsx:45-46`).

**Why an empty draft is enough.** When the page draws an empty draft while an APPLY runs, he discarded it:

- **It starts with a draft.** The APPLY button is the only production caller of `applyDraft` (TB:34), and it is disabled when the draft is empty and no APPLY runs (TB:108).
- **Nothing else empties it.** The draft is written in four places: its initial value, an edit, `discardDraft` and `afterSave` (ST:240, 289, 293, 110). An edit never removes a field, also when the value goes back to the running one. Reading the settings does not write the draft.
- **`afterSave` empties it only at the end** (ST:344-362). A second store update then ends `applying` (ST:390), with no wait between them. A direct store subscriber can see the state in between; the page does not draw it.

**What happens.** In each row he does nothing that the row does not say.

| Case | Base | After |
|---|---|---|
| 1. An APPLY runs. He presses DISCARD, or "Discard and close" and then opens Settings again | the status bar says `APPLY in progress...` | `APPLY in progress... Discarding does not stop it.` |
| 2. An APPLY runs and the draft holds a field. He presses Close | the strip says `Discard 1 unsaved change?` | the same, then `An APPLY is running; discarding does not stop it.` |
| 3. As row 2, and the APPLY ends while the strip is open and the draft still holds a field (one that he edited since, or all of them after a failed save) | only the question | the same: the sentence goes |
| 4. As row 1, and then he edits a field | `APPLY in progress...` | the same: the sentence goes until he discards again |
| 5. As row 1, and then the APPLY ends | the text of its outcome | the same |
| 6. He discards, or presses Close, while no APPLY runs | no message in the status bar after a discard; only the question in the strip | the same |

Rows 1 and 2 are the change. With the draft still empty, another DISCARD cannot be pressed; another edit enables it again (TB:88).

### Limits

- If the APPLY ends soon after DISCARD, he may see only the outcome.
- A save that fails after a discard can ask him to press an APPLY that is disabled (section 9).

### Rejected

- **Holding DISCARD while an APPLY runs.** The requests have no time limit, so the button could stay locked.
- **Cancelling the request.** A save that succeeds is written before its answer (`src/probos/routers/config.py:362, 449`), so a cancelled one can still be stored.
- **A flag in the store that he discarded.** The empty draft already says it.
- **`DISCARD did not stop it.`** It names one of the two buttons, and it is a claim about a past press. The rule is true however the draft was emptied.

## 3. The change

Each SEARCH occurs once in its file.

**TB-1.** In `SettingsStatusBar`.

```
<<<<<<< SEARCH
  const applyMessage = useSettingsStore(s => s.applyMessage);
  const applying = useSettingsStore(s => s.applying);
  const message = applying ? 'APPLY in progress…' : applyMessage;
=======
  const applyMessage = useSettingsStore(s => s.applyMessage);
  const applying = useSettingsStore(s => s.applying);
  // BF-1241 (#2034 F326): an APPLY starts with a draft, and its save empties the draft only as it ends. So an empty draft
  // that is drawn while one runs was discarded.
  const running = draftCount === 0 ? 'APPLY in progress… Discarding does not stop it.' : 'APPLY in progress…';
  const message = applying ? running : applyMessage;
>>>>>>> REPLACE
```

**SP-1.**

```
<<<<<<< SEARCH
const discardMessage = (n: number): string => `Discard ${n} unsaved ${n === 1 ? 'change' : 'changes'}?`;
=======
const discardMessage = (n: number, applying: boolean): string =>
  `Discard ${n} unsaved ${n === 1 ? 'change' : 'changes'}?${applying ? ' An APPLY is running; discarding does not stop it.' : ''}`;
>>>>>>> REPLACE
```

**SP-2.**

```
<<<<<<< SEARCH
  const draftCount = useSettingsStore(s => s.draftCount);
  const closeSettings = useSettingsStore(s => s.closeSettings);
=======
  const draftCount = useSettingsStore(s => s.draftCount);
  const applying = useSettingsStore(s => s.applying);
  const closeSettings = useSettingsStore(s => s.closeSettings);
>>>>>>> REPLACE
```

**SP-3.**

```
<<<<<<< SEARCH
          testId="settings-close-confirm"
          message={discardMessage(draftCount)}
=======
          testId="settings-close-confirm"
          message={discardMessage(draftCount, applying)}
>>>>>>> REPLACE
```

## 4. Tests

The new cases go into TD. It already has the real band, panel and store and every double they need: a stand-in for `CommercialOverlayBadge`, a `fetch` with its queues of answers and its records, and held answers.

- **Field.** The cases edit only `system.name`. TD's snapshot makes `system.version` a text field; the vessel's is readonly (`src/probos/settings/section_registry.py:74`).
- **Requests.** The double answers any other address with a 404 and does not record it. So each case compares every `fetch` call by method and address: one read and one save for S-1 to S-3, while the save is out and after its end, and one read for S-4.
- **Held answers.** `whileApplyRuns` gives the answer in a `finally`, also when the setup or an assertion throws.
- **Completion.** It then waits until the APPLY button is no longer busy, so the outcome is drawn before it is checked.

Each SEARCH occurs once in TD.

**TD-1.**

```
<<<<<<< SEARCH
 * with an unsaved draft refuses beforeunload, so the browser asks. The real band, panel and store, with fetch stubbed. The
 * answers have the shapes of src/probos/routers/config.py. */
=======
 * with an unsaved draft refuses beforeunload, so the browser asks. The real band, panel and store. The doubles: an empty
 * CommercialOverlayBadge; fetch, with a queue of answers for the reads and one for the saves and records of both; and held
 * answers, which a case gives by hand. The answers have the shapes of src/probos/routers/config.py.
 * BF-1241 (#2034 F326) adds the S cases: what the strip and the status bar say about a discard while an APPLY runs. */
>>>>>>> REPLACE
```

**TD-2.**

```
<<<<<<< SEARCH
    await waitFor(() => expect(applyButton()).toBeDisabled());
  });
});

describe('BF-1126: a page with an unsaved Settings draft', () => {
=======
    await waitFor(() => expect(applyButton()).toBeDisabled());
  });
});

describe('BF-1241: a discard while an APPLY runs', () => {
  const RUNNING = 'APPLY in progress…';
  const DISCARDED = 'APPLY in progress… Discarding does not stop it.';
  const GOES_ON = ' An APPLY is running; discarding does not stop it.';
  const SENT = [{ system: { name: 'Renamed' } }];

  const press = (testId: string): void => { fireEvent.click(screen.getByTestId(testId)); };
  /** The strip's accessible name, which is its message; empty when no strip is shown. */
  const stripName = (): string => screen.queryByTestId('settings-close-confirm')?.getAttribute('aria-label') ?? '';
  /** Every `fetch` call, for any address. */
  const asked = (): string[] => vi.mocked(fetch).mock.calls.map(([input, init]) => `${init?.method ?? 'GET'} ${String(input)}`);
  const READ = 'GET /api/config';
  const READ_AND_SAVE = [READ, 'POST /api/config'];

  /** Edits the name, presses APPLY, runs `during` while the save is out, and then lets the save end with `response`. */
  async function whileApplyRuns(response: Response, during: () => void | Promise<void>): Promise<void> {
    await mountSettings();
    edit('system.name', 'Renamed');
    const held = hold(response);
    saveAnswers.push(held.answer);
    try {
      press('settings-topbar-apply');
      await waitFor(() => expect(saves).toEqual(SENT));
      expect(asked()).toEqual(READ_AND_SAVE);
      expect(statusText()).toBe(RUNNING);
      await during();
    } finally {
      await held.release();
    }
    await waitFor(() => expect(applyButton()).not.toHaveAttribute('aria-busy'));
    expect(saves).toEqual(SENT);
    expect(asked()).toEqual(READ_AND_SAVE);
  }

  it('S-1 DISCARD says that the APPLY goes on, until the next edit or the outcome', async () => {
    await whileApplyRuns(restart(), () => {
      press('settings-topbar-discard');
      expect(store().draftCount).toBe(0);
      expect(statusText()).toBe(DISCARDED);

      edit('system.name', 'Again');
      expect(store().draft).toEqual({ 'system.name': 'Again' });
      expect(statusText()).toBe(RUNNING);

      press('settings-topbar-discard');
      expect(store().draftCount).toBe(0);
      expect(statusText()).toBe(DISCARDED);
    });
    expect(statusText()).toBe(RESTART);
  });

  it('S-2 the close strip says it before Discard and close, and the status bar when Settings is opened again', async () => {
    await whileApplyRuns(restart(), async () => {
      press('settings-topbar-close');
      expect(stripName()).toBe(`Discard 1 unsaved change?${GOES_ON}`);

      press('settings-close-confirm-confirm');
      expect(screen.queryByTestId('settings-panel')).toBeNull();
      expect(store().draftCount).toBe(0);
      await openSettings();
      expect(stripName()).toBe('');
      expect(statusText()).toBe(DISCARDED);
    });
    expect(statusText()).toBe(RESTART);
  });

  it.each<[string, () => Response]>([
    ['saved', restart],
    ['refused', () => json({ error: 'write_failed' }, 500)],
  ])('S-3 [%s] a strip that is still open when the APPLY ends no longer says it', async (_outcome, response) => {
    await whileApplyRuns(response(), () => {
      edit('system.name', 'Again');
      press('settings-topbar-close');
      expect(stripName()).toBe(`Discard 1 unsaved change?${GOES_ON}`);
    });
    expect(stripName()).toBe('Discard 1 unsaved change?');
  });

  it('S-4 with no APPLY running, the strip only asks and DISCARD leaves no message', async () => {
    await mountSettings();
    edit('system.name', 'Renamed');
    expect(store().applying).toBe(false);
    expect(asked()).toEqual([READ]);

    press('settings-topbar-close');
    expect(stripName()).toBe('Discard 1 unsaved change?');
    press('settings-topbar-discard');
    expect(store().draftCount).toBe(0);
    expect([stripName(), statusText()]).toEqual(['', '']);
    expect(asked()).toEqual([READ]);
  });
});

describe('BF-1126: a page with an unsaved Settings draft', () => {
>>>>>>> REPLACE
```

| Case | Rows of section 2 | On the base: the first failing assertion |
|---|---|---|
| S-1 | 1, 4, 5 | the first `expect(statusText()).toBe(DISCARDED)`: it receives `APPLY in progress...` |
| S-2 | 1, 2, 5 | the first `expect(stripName())`: it receives `Discard 1 unsaved change?` |
| S-3 [saved], [refused] | 3 | the first `expect(stripName())`: it receives `Discard 1 unsaved change?` |
| S-4 | 6 | none: it passes, and guards today's texts |

**Existing cases that read these texts.** They run unchanged.

- **TD,** P-1 expects `APPLY in progress...` twice (TD:221, 227), and its draft is not empty. P-2 presses DISCARD during an APPLY and checks no text.
- **`SettingsLifecycle.ad1312s3`** checks the strip's exact name twice (`:252, 271`), and no APPLY runs there. Another case presses APPLY with the strip open (`:440-449`) and reads only whether the strip is there.
- **`useSettingsStore.bf999` and `bf1000`** read the status bar's outcome texts.

**No browser row.** Only text changes: no element, focus call or request. The status text has 47 characters, and the bar already shows messages of over 110 (ST:101, 361). The strip's row wraps (`ConfirmStrip.tsx:22`). Over `ui/e2e`, `APPLY` or `DISCARD` is on 10 lines of 3 files. `ad1312s3-settings.spec.ts` reads the strip's question and presses DISCARD, and it never presses APPLY (its line 32). In the other two files the word is a skill level. No spec has to be run for this change.

## 5. Mutation table

5 rows. Each `old` occurs once in the final file. Killers are by reading. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | TB | `draftCount === 0 ? 'APPLY` | `draftCount < 0 ? 'APPLY` | S-1, S-2 |
| 2 | TB | `draftCount === 0 ? 'APPLY` | `draftCount >= 0 ? 'APPLY` | S-1, S-2, S-3 [saved], S-3 [refused], P-1 |
| 3 | TB | `applying ? running : applyMessage` | `draftCount === 0 ? running : applyMessage` | S-1, S-2, S-3 [saved], S-3 [refused], S-4, P-1 |
| 4 | SP | `' An APPLY is running; discarding does not stop it.'` | `''` | S-2, S-3 [saved], S-3 [refused] |
| 5 | SP | `discarding does not stop it.' : ''` | `discarding does not stop it.' : ' An APPLY is running; discarding does not stop it.'` | S-3 [saved], S-3 [refused], S-4 |

- **Row 1** is the old status text. **Row 2** shows the sentence also when the draft holds a field. **Row 3** shows it also when no APPLY runs.
- **Row 4** is the old strip. **Row 5** shows its sentence always.
- **Bounded.** Every row runs TD only. No row changes an effect, a dependency list or a request, so none can loop.

The campaign runs once, on the reviewed tree. Its baseline is TD (15 runs). Record the base tree and the sha256 of TB, SP and TD.

## 6. Milestones

One Builder delegation, about 8 tool calls; stop and report at 12. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in TB, SP, TD or ST since the tree in the header goes to the Architect.
2. **Applies all blocks** in a scratch tree, records the three sha256, and runs `npx tsc -b` and the tables below. A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of both runs and of the whole suite.

| Run | Files |
|---|---|
| A (1) | TD |
| B (8) | `SettingsLifecycle.ad1312s3`, `SettingsPanel.test`, `SettingsLabels.ad1202`, `settingsStore.ad1312s3`, `useSettingsStore.bf999`, `useSettingsStore.bf1000`, `convertedAreas.guard`, `App.unload.bf1126` |

Run B is every other test file that mounts SP itself, a guard that reads TB and SP as text, and the App test that holds a draft. `App.keys.bf1172` and `Artifact.ad1074c` also mount the App, and neither edits a setting. `singleEntry.guard.ad1308` also loads both as text; it looks only for uses of the three `useStore` openers `openAgentProfile`, `openGroupChatThread` and `openWardRoom`, and neither file has one: `rg -n 'openAgentProfile|openGroupChatThread|openWardRoom' ui/src/components/settings` on the base tree gives 0 lines.

Each run is guarded: one worker, the lane's memory cap and time limit. Count the `not wrapped in act` lines of each file of both runs, on the base and on the candidate. A rise in any file of Run B goes to the Architect. For TD, report the new cases' share. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TD-1, TD-2 on the base; Run A | 15 run, 4 fail and 11 pass, each fail at the assertion of section 4, no hang |
| M2 | TB-1, SP-1 to SP-3; Runs A and B | A 15 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 11's counts; 5 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 7. What does not change

- ST: what an APPLY sends, what a save leaves in the draft, and every outcome text.
- DISCARD and "Discard and close": when they can be pressed, and that they empty the draft at once.
- The status bar's `in sync` and `unsynced` texts, and the band's `unsaved` marker.
- The vessel.

## 8. Enumeration

**The class:** a place that says something about a discard, or about an APPLY that runs. Over the three production files, `applyDraft`, `discardDraft` or `applying` is on 20 lines (TB 9, SP 2, ST 9). Two places call `discardDraft`, and the texts beside them are the two of section 1. The access drafts of the crew pages have their own `applying`. There, Discard does nothing while it is true (`ui/src/components/crew/AccessDraftStrip.tsx:48`).

## 9. Follow-ups (not here)

**Closed by this change, after the merge: F326**

**Already a row, unchanged, with its recorded class:** F327 (P3, every restart-required save; pre-existing; by reading; size: no): the form shows the running value again after such a save. Owner: the main lane first (a vessel answer), then the HXI.

**New row for #2034.**

1. **(P4, ordinary reach: a save fails after he discarded while its APPLY ran; pre-existing; by reading; size: no.)** **A save that fails after a discard leaves advice that he cannot follow.**
   - Two of the failure texts end with `Press APPLY to try again.` (ST:316, 377), and APPLY is disabled because the draft is empty. After any failed save the status bar also says `unsynced (0 drafts)` (TB:188, 208). DISCARD is disabled too, so he can clear it with a new edit and DISCARD, or with a later APPLY, or by reloading the page.
   - **Owner:** the HXI lane. Searched in the dump: `Press APPLY`, `unsynced`, `0 drafts`, `in sync`: 0 lines each. `try again`: 9 lines, none about Settings.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. An empty draft that is drawn while an APPLY runs was discarded (section 2), and both sentences are true at every wait of `applyDraft`.
2. Each row of the table in section 2 holds, on the base and after.
3. The four red runs fail on the base at the named assertion, and S-4 passes there. No run leaves an answer held, also when an assertion throws.
4. TD-2 compiles under `strict`, and each `old` of section 5 occurs once in its final file.
5. The comment, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking, PR text and checks

- **Number:** BF-1241, of the lane's range BF-1240 to BF-1249, claimed on #2173 (`8301655589`). The orchestrator enumerates again before the commit.
- **ASCII only:** the DECISIONS entry, the PROGRESS entry, the Build notes and the pull request's text hold no other character, apart from the em dashes of the two `## Era V` anchor lines below. Write `APPLY in progress...` with three dots.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1241 -- A DISCARD during an APPLY says that the save goes on (<date>, #2034)
- **The rule.** In Settings, a discard empties the draft at once and does not stop a save that is already running, and the panel says so while it is shown. The close strip says it while an APPLY runs. The status bar says it while an APPLY runs and the draft is empty. This closes F326 on #2034.
- **How.** No new state. An APPLY starts with a draft, and its save empties the draft only as it ends, so an empty draft that is drawn during an APPLY was discarded.
- **Rejected.** Holding DISCARD, because the requests have no time limit. Cancelling the request, because a save that succeeds is written before its answer.
- **What it does not cover.** The outcome's text is as before. A save that fails after a discard can still ask for a press of APPLY, which is then disabled (a new row on #2034: P4, ordinary reach; pre-existing; by reading; size: no).
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the lane's entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1241 (<date>), #2034 -- A DISCARD during an APPLY says that the save goes on.**`
  - It keeps the last bullet of the DECISIONS entry whole.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0. The roadmap gets no row.
- **Pull request:** one with its batch, one gate. Title, if it goes alone: `HXI: A DISCARD during an APPLY says that the save goes on`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- **Commit messages:**
  1. `BF-1241: A DISCARD during an APPLY says that the save goes on (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1241 (#2034)`
- **The body says:**
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In Settings, discarding does not stop a save that is already running, and the page did not say so.
  - Now, while Settings is shown and an APPLY runs, the confirmation strip says it, and the status bar says it if the draft is empty.
  - What it does not do: it does not stop or undo the save, and the text of the outcome is as before.
  - Tested in jsdom, not in a browser.
- **`npx tsc -b`** on the batch tree: this slot stays empty until it is measured.
- **The whole UI suite** with this change alone on the read tree, predicted: **634** files, **8,019** passed, 1 skipped (the measured base: 634 files, 8,014 passed, 1 skipped). On the batch tree, add 5 passed and no file to its own base, which the orchestrator measures again.

**No live check is asked of the Captain.** It would need a real save that he then discards.

## 12. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 5 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 11, and the broad gate is green on the pushed tree.
4. No file changes but TB, SP, TD, this prompt and the trackers of section 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Prior Art and Blind Spots

**Internal.** Adopted: BF-1126's decision that DISCARD works during an APPLY, and BF-1223's rule that a text about a press says what the press does not take back. **External.** None searched: two texts in one panel.

**Blind spots that the row does not name:** the second path of row 1, row 3 (section 2), and the new row of section 9.

## 15. Verified Against Codebase (2027-01-02, tree `e22446c53`)

| Claim | Line |
|---|---|
| the two buttons; the strip's message; the status text | TB:32, 86-104; SP:77, 101-110; SP:26, 104; TB:185 |
| `discardDraft`; the guard, the start and the end of `applying` | ST:292-293; 296-297, 389-390 |
| the patch is built from the draft before the first wait | ST:300-304 |
| the waits: a token read, the save (sent again after a 403), a read of the new values | ST:310, 325, 334, 337 |
| the requests carry no signal or time limit | ST:165, 325-332 |
| APPLY is disabled for an empty draft unless an APPLY runs, and while one runs a press does nothing | TB:108-109; `ui/src/components/ui/Button.tsx:74` |
| opening Settings again sends no read once the settings are loaded | ST:275-278 |
| an emptied draft closes the strip | SP:59, 75 |
| a save that succeeds is written before its answer | `src/probos/routers/config.py:362, 449` |
| TD's double, held answers and teardown | TD:51-55, 93-116 |
| `strict` is on, and the tests are type-checked | `ui/tsconfig.json:14, 21` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| SP has one production mount | `SettingsPanel` over `App.tsx`, `CompactApp.tsx`, `MobileShell.tsx`, `main.tsx` in `ui/src` | 2 lines, both `App.tsx` (29, 149) |
| only the APPLY button calls `applyDraft` | `applyDraft` over `ui/src`, tests apart | 4 lines: TB:24, 34; ST:76, 295 |
| nothing else writes the draft | `draft:`, `draftCount:`, `setDraftField`, `useSettingsStore.setState` over `ui/src`, tests apart | the four writes of section 2; one caller of `setDraftField` (`SettingsMain.tsx:339`); no `setState` from outside |
| no other test expects the running text | `APPLY in progress` over `ui/src` and `ui/e2e` | TB:185; TD:221, 227 |
| the new sentences are not there yet | `APPLY is running`, `Discarding does` over `ui/src` and `ui/e2e` | 0 |
| the number is not used for other work | `BF-1241` over `prompts`, `ui/src`, `docs/development` and `DECISIONS.md`; `git log --all --grep=BF-1241` | 0; 0 |
| the anchors of the two trackers | `^## Era V ` in `DECISIONS.md`; the first line of `PROGRESS.md` | line 11 only; `# ProbOS Progress` |

Not run for this prompt: any test, build, type check, block checker or browser.
