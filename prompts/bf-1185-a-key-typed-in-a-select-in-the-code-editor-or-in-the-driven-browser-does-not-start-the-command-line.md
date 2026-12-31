# BF-1185 -- a key typed in a select, in the code editor or in the driven browser does not start the command line, and a letter typed beside the line is not kept

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Revised by:** the HXI orchestrator, 2026-12-31, after round 1 of the contract review (six P4 text findings) and round 2, the review of the delta (one P4 wording finding). The Architect wrote the code hunk of TA-3.

**Status:** revision 1b, after round 2 of the contract review
**Issue:** #2034 (F461 and F462). It stays open.
**Depends on:** nothing. BF-1186 also changes `IntentSurface.tsx`, in other regions; the two apply in either order.
**Tests:** 5 new runs in 1 existing file. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `e7d4c0628dd3e39023d793d59c0674a09efe54e6` (read at `498d4333846242e1acd6e31ed6f91db82e87ba20`). The orchestrator re-anchors on the merged tree.

## 0. Scope

On the desktop, a key that belongs to a select, to the code editor or to the driven browser no longer starts the command line. A letter typed while the line is shown, with the focus elsewhere, no longer brings the line back later. UI only.

**Short names:** **AP** `ui/src/App.tsx`; **IS** `ui/src/components/IntentSurface.tsx`; **BS** `ui/src/components/browser/BrowserStreamPanel.tsx`; **ST** `ui/src/store/useStore.ts`; **WP** `ui/src/components/workstation/WorkstationPanel.tsx`; **WB** `ui/src/components/work/WorkBoard.tsx`; **TA** `ui/src/__tests__/App.keys.bf1172.test.tsx`; Two files of the package `monaco-editor` 0.58.0 are outside the tree and are cited by their full names: `nativeEditContext.js` and `screenReaderSupport.js`, under `esm/vs/editor/browser/controller/editContext/native` in the lab's `node_modules`.

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| AP-1, IS-1, TA-1 to TA-4 | 5 | 5 fail; the 8 runs of BF-1172 pass | 9 | 627 files, 7,702 passed |

## 1. Problem

| Premise | Evidence |
|---|---|
| The handler is a `window` listener. It passes on every printable key without Ctrl, Alt or Meta, except a space inside a button, a key while an `INPUT` or `TEXTAREA` has the focus, and any key while an element with `aria-modal="true"` is in the document | AP:55-68 |
| It does not ask whether an element has already used the key | the same lines |
| The driven stream forwards a printable key and cancels it | BS:169-172 |
| The code editor focuses a `div` where the browser has `EditContext`, and gives it `role="textbox"` | `nativeEditContext.js:60-61, 323-324, 337`; `screenReaderSupport.js:90` |
| Elsewhere the code editor focuses a `textarea`, which the handler already leaves alone | `textAreaEditContext.js:134`; `editorOptions.js:711` |
| The command line consumes the stored character only while it is not active | IS:183-190; ST:3140-3143 |

**What the Captain sees today,** by reading; section 12 measures two of the cases. A letter pressed in a select starts the command line, which schedules a focus attempt with a 50 ms timer. The code workstation covers the whole window above the command line (WP:63, `zIndex: 30`; the line's `zIndex` is 20). There the first letter goes into the editor. The next ones go into a line that cannot be seen, and Enter would send them as a chat message.

**F462.** With the line shown and the focus on another control, a letter is stored and nothing shows. When the line goes away, it comes back at once with that letter.

## 2. Solution

**Rule 1.** The handler passes on no key that an element has cancelled (`defaultPrevented`). React's handlers run before a `window` listener in the bubble phase, so the flag is set by then.

**Rule 2.** The handler passes on no key while the focused element is an input, a textarea, a select, or has `role="textbox"`.

**Rule 3.** The command line always consumes the stored character. If the line is already shown, the character is dropped.

| Rule | Covers | Misses |
|---|---|---|
| 1 | the driven stream, and any element that cancels the key it uses | a native control, because the browser acts after the listeners; the code editor, which does not cancel a letter |
| 2 | native fields, selects and the code editor | an element that takes keys without such a role, unless it cancels them |

**Side effect of rule 1, wanted.** Space on a card of the Work Board (WB:163) and on a row of the clinical view (`ClinicalPanel.tsx:351`) already does its work and cancels the key. Today it also starts the command line with a space. It no longer does. A room's title (`GroupChatHeader.tsx:180`) cancels its Space key too, but it is left out of this claim: its work draws an input that takes the focus (`autoFocus`, `:150-153`), and whether the base also started the line there was not measured.

**Order.** `defaultPrevented`, the space in a button, the focused element, BF-1172's modal rule, then the printable test. Each only returns, so the order changes no result.

**What the Captain sees.** Letters typed in a select, in the code editor or in the driven browser stay there. With the focus on the page or on a button, a letter starts the command line as before. A letter typed beside the shown line does nothing, and the line stays away once it is dismissed.

### Limits

- A letter typed while the line is shown and the focus is elsewhere is not put into the line. It was not before either (section 9, row 1).
- Space on a disclosure or on an audio player outside the command line still starts the line as well (section 9, row 2).
- The full-window layers that do not say that they are modal are F463. That row stays open: each layer needs its own decision whether it is modal. Rules 1 and 2 cover only the keys typed in a field, a select, the code editor or the stream inside such a layer.
- The code editor's part rests on the role that Monaco 0.58.0 sets. An upgrade that drops the role would bring the defect back.
- The wake word and hands-free speech still start the line (IS:295, 355).

### Rejected

- **A rule for content-editable elements.** The page's own source has none (section 5). It would have nothing to act on, and jsdom does not implement `isContentEditable`.
- **Rule 1 alone, with a cancel added to each select.** Cancelling the key would stop the select's own search.
- **Rule 2 alone, with a role on the stream's image.** The image is not a text box, and the Space cases of a card and a clinical row would stay.
- **Putting the dropped letter into the shown line.** A new behaviour: it needs a rule for the caret, for the two pickers and for taking the focus from the control in use.
- **Not storing while the line is shown.** The handler cannot see it: `active` is the line's own state.

## 3. The change

**AP-1.** In `ui/src/App.tsx`. The SEARCH occurs once.

```
<<<<<<< SEARCH
    function handleGlobalKey(e: KeyboardEvent) {
      if (e.key === ' ' && e.target instanceof Element && e.target.closest('button')) return;
      // Don't capture if another input is focused
      if (document.activeElement?.tagName === 'INPUT' ||
          document.activeElement?.tagName === 'TEXTAREA') return;
=======
    function handleGlobalKey(e: KeyboardEvent) {
      // BF-1185 (#2034 F461): an element that cancelled the key has used it, as the driven browser's stream does.
      if (e.defaultPrevented) return;
      if (e.key === ' ' && e.target instanceof Element && e.target.closest('button')) return;
      // Don't capture a key while a field or a select has the focus. The code workstation's editor can focus a div with role="textbox".
      if (document.activeElement?.matches('input, textarea, select, [role="textbox"]')) return;
>>>>>>> REPLACE
```

**IS-1.** In `ui/src/components/IntentSurface.tsx`, lines 184 to 190. The SEARCH occurs once. The number of lines stays the same, so no later line moves.

```
<<<<<<< SEARCH
    if (pendingChar && !active) {
      const char = consumePendingChar();
      setActive(true);
      setInput(char);
      setTimeout(() => inputRef.current?.focus(), 50);
    }
  }, [pendingChar, active, consumePendingChar]);
=======
    if (!pendingChar) return;
    const char = consumePendingChar();
    if (active) return; // BF-1185 (#2034 F462): dropped. Kept, it would open the line again after the line closes.
    setActive(true);
    setInput(char);
    setTimeout(() => inputRef.current?.focus(), 50);
  }, [pendingChar, active, consumePendingChar]);
>>>>>>> REPLACE
```

## 4. Tests

All four blocks are in `ui/src/__tests__/App.keys.bf1172.test.tsx`. Each SEARCH occurs once. The harness there is used as it is: the App, its handler, the command line and the stores are real, every request is answered with a 503, one that is not in `READS` fails the case, and the teardown waits 200 ms for the line's timers. The new cases make no other request.

**TA-1.** The header.

```
<<<<<<< SEARCH
 * `prompts/bf-1172-a-printable-key-does-not-start-the-command-line-behind-a-modal-dialog.md`. */
=======
 * `prompts/bf-1172-a-printable-key-does-not-start-the-command-line-behind-a-modal-dialog.md`.
 * BF-1185 (#2034 F461, F462) adds the L cases: a key that belongs to another element, and a letter typed beside the open line. */
>>>>>>> REPLACE
```

**TA-2.** The import.

```
<<<<<<< SEARCH
import App from '../App';
=======
import App from '../App';
import { BrowserStreamPanel } from '../components/browser/BrowserStreamPanel';
>>>>>>> REPLACE
```

**TA-3.** The comment names the timers instead of citing their lines, which IS-1 and BF-1186 move.

```
<<<<<<< SEARCH
  // The command line does not cancel its timers when it unmounts: 50, 100 and 150 ms (IntentSurface.tsx:188, 202, 2342).
=======
  // The command line's focus (50 ms), thread scroll (100 ms) and picker close (150 ms) timers survive its unmount.
>>>>>>> REPLACE
```

**TA-4.** The cases, after the last one.

```
<<<<<<< SEARCH
    await user.keyboard('{Escape}');
    expectNothingOpened();
  });
});
=======
    await user.keyboard('{Escape}');
    expectNothingOpened();
  });
});

describe('BF-1185: a key that belongs to another element, and a letter typed beside the open line', () => {
  it.each([
    { name: 'a select', field: <select aria-label="Own keys"><option>One</option></select> },
    // The shape of the code editor's focused element (monaco-editor 0.58.0, where the browser has EditContext).
    { name: 'a text box that is a div', field: <div role="textbox" aria-label="Own keys" tabIndex={0} /> },
  ])('L-1 [$name] a letter typed there opens no command line', async ({ field }) => {
    const user = userEvent.setup();
    await mount(field);
    const target = screen.getByLabelText('Own keys');
    focusOn(target);
    await user.keyboard('x');
    expectNothingOpened();
    expect(document.activeElement).toBe(target);
  });

  it('L-2 a letter typed in the driven browser is forwarded once and opens no command line', async () => {
    const user = userEvent.setup();
    const forward = vi.fn();
    await mount(<BrowserStreamPanel sessionId="s1" streamingUrl="/s" driveEnabled onForwardInput={forward} />);
    const stream = screen.getByTestId('browser-stream-panel-img');
    focusOn(stream);
    await user.keyboard('x');
    expect(forward).toHaveBeenCalledExactlyOnceWith({ kind: 'type', text: 'x' });
    expectNothingOpened();
    expect(document.activeElement).toBe(stream);
  });

  it('L-3 a space that an element uses and cancels opens no command line', async () => {
    const user = userEvent.setup();
    const used = vi.fn();
    await mount(
      <div role="button" aria-label="Card" tabIndex={0} onKeyDown={(e) => { if (e.key === ' ') { e.preventDefault(); used(); } }} />,
    );
    focusOn(screen.getByRole('button', { name: 'Card' }));
    await user.keyboard(' ');
    expect(used, 'premise: the element used the key').toHaveBeenCalledTimes(1);
    expectNothingOpened();
  });

  it('L-4 a letter typed beside the open command line does not open it again after it closes', async () => {
    const user = userEvent.setup();
    await mount();
    await user.keyboard('a');
    await waitFor(() => expect(commandLine()).toHaveFocus());
    focusOn(screen.getByRole('button', { name: 'Behind' }));
    await user.keyboard('x');
    const line = screen.getByPlaceholderText('Ask ProbOS...');
    expect(line, 'premise: the command line is still open, without the letter').toHaveValue('a');
    focusOn(line);
    await user.keyboard('{Escape}');
    expectNothingOpened();
  });
});
>>>>>>> REPLACE
```

| Case | On the base |
|---|---|
| L-1 ['a select'], ['a text box that is a div'] | both fail: the command line is there |
| L-2 | fails after the forwarded letter was asserted: the command line is there |
| L-3 | fails after its premise: the command line is there |
| L-4 | fails after its premises: the line is there again, with `x` |
| K-1 (4 runs), K-2 to K-5 | pass |

No case waits for something that the base never does, so the red run ends by assertions. K-3 and K-4 are the controls: with the focus on the page or on a button, a letter opens the line.

## 5. Enumeration

**Elements that take typed keys,** production files of `ui/src`:

| Element | Count | Reaches `triggerInput` today | After |
|---|---|---|---|
| `input`, `textarea` | not counted: one rule covers all | no | no |
| `<select` | 21 elements in 9 files (22 lines; `Select.tsx:6` is a comment) | yes | no (rule 2) |
| the code editor (`MonacoSurface.tsx:36`) | 1 | yes, where the browser has `EditContext` | no (rule 2) |
| the driven stream (BS:146-178) | 1 | yes | no (rule 1) |
| `contentEditable`; `role` `textbox`, `combobox` or `searchbox` | 0 | | |
| `role="listbox"` | 1 (`CommandPalette.tsx:20`); its keys are typed in the command field | no | no |
| Space handlers | 9 lines in 7 files | see below | see below |
| the pickers of the command line | their keys are typed in the command field (IS:2340) | no | no |

57 `onKeyDown=` stand in 42 production files. BS is the only one that acts on every printable key; the 9 Space lines are the only others that act on one.

| Space handler | Cancels the key | Shown where the handler runs |
|---|---|---|
| WB:163, `ClinicalPanel.tsx:351`, `GroupChatHeader.tsx:180` | yes | yes: rule 1 now applies |
| `ProjectRow.tsx:103` | yes | no: only in the threads list of Compact and Mobile |
| `ThreadSidebar.tsx:201, 240, 418`, `MoveToProjectMenu.tsx:140`, `ProjectContextMenu.tsx:117` | no | no: the same |

**Unit tests.** Three suites mount App: TA, `Artifact.ad1074c` and `App.unload.bf1126`.

- `Artifact.ad1074c`:438-570 types with the focus on a button, on a `div` with `tabIndex={-1}`, in an input and in a textarea, and sends keys to `window` and `document`. No handler there cancels a key. All unchanged.
- `App.unload.bf1126` presses no key.
- 27 test files mount IS. Only TA and `Artifact.ad1074c` name `pendingChar`, and no test calls `triggerInput` or `consumePendingChar`. In the files without App nothing stores a character.
- No test expects a key typed in a select or in the stream, or a letter typed beside the shown line, to open it. `BrowserStreamPanel.test.tsx` (in `components/browser`) asserts the forwarding only, and BS does not change.

**Tests that read AP or IS as text.** `App.bf710`:44 and `ShipNav.ad1308s2b`:16 import AP; neither reads the handler. `singleEntry.guard.ad1308`:9 globs the production sources and looks for three names that no block holds.

**Browser specs.** `ad1308s2-host`:239 is the only spec that opens the line with a key, from the page; it is unchanged. No other browser spec expects a printable key to open it. None types in a select, in the code editor or in the driven stream.

## 6. Mutation table

9 rows. Each `old` occurs once in its final file. "(none)" removes it. A case named without a bracket means every run of it. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test. "Artifact fields" means the two runs `preserves native Space and letter editing in Local input` and `... in Local textarea` of `Artifact.ad1074c`.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | AP | `if (e.defaultPrevented) return;` | (none) | L-2, L-3 |
| 2 | AP | `if (e.defaultPrevented) return;` | `if (document.activeElement?.matches('[data-driving]')) return;` | L-3 |
| 3 | AP | `'input, textarea, select, [role="textbox"]'` | `'input, textarea, [role="textbox"]'` | L-1 ['a select'] |
| 4 | AP | `'input, textarea, select, [role="textbox"]'` | `'input, textarea, select'` | L-1 ['a text box that is a div'] |
| 5 | AP | `'input, textarea, select, [role="textbox"]'` | `'select, [role="textbox"]'` | Artifact fields |
| 6 | AP | `if (document.activeElement?.matches('input, textarea, select, [role="textbox"]')) return;` | `if (document.activeElement !== document.body) return;` | K-4 |
| 7 | IS | `if (active) return; // BF-1185` | `// BF-1185` | L-4 |
| 8 | IS | `if (!pendingChar) return;` | `if (!pendingChar) return; if (active) return;` | L-4 |
| 9 | IS | `if (active) return; // BF-1185` | `if (char) return; // BF-1185` | K-3, K-4, K-5, L-4 |

Row 7 lets the letter replace the text of the shown line. Row 8 keeps the letter, as the base does. Row 9 consumes it in every case, so the line never opens.

The campaign runs once, on the reviewed tree. Its baseline is TA (13 runs) and `Artifact.ad1074c` (34), and every row runs both. Record the base tree and the sha256 of AP and IS.

## 7. Milestones

One Builder delegation, about 5 tool calls; stop and report at 15. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in AP, BS, TA or IS:120-240 since the tree in the header goes to the Architect. BF-1186's hunks in IS are expected. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of AP, IS and TA as the blocks produce them.
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
4. **Runs the page of section 12 on the base.**
5. **Measures the base counts** of Run B, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B (7) | `Artifact.ad1074c`, `App.unload.bf1126`, `App.bf710`, `ApprovalsKeyboard.bf724`, `ShipNav.ad1308s2b`, `singleEntry.guard.ad1308`, `IntentSurface.commandPalette` |

Each run is guarded: one worker, the lane's memory cap and time limit. BF-1172's Build notes measured 88 passed for the same Run B on their tree; measure it again.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. TA is expected to read 0. BF-1172's notes recorded 105 for `IntentSurface.commandPalette` and 3 for `Artifact.ad1074c`. More than 0 in TA, or a rise elsewhere, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 to TA-4 on the base; Run A | 13 run, 5 fail, 8 pass, each as section 4 says |
| M2 | AP-1, IS-1; Runs A and B | A 13; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the page and the existing spec on the candidate | exit 0; section 12's counts; 9 rows killed; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- A letter with the focus on the page or on a button, and a space on a native button.
- BF-1172's modal rule, and its eight runs.
- The command palette, the pill, the wake word and hands-free speech.
- ST (`triggerInput`, `consumePendingChar`), BS, every select and the code workstation.
- F463's layers, and BF-1186's regions of IS (`approveBuild` and the Build This Agent button).
- The vessel.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F461 and F462 on #2034. F463 stays open.

**New rows for #2034.** All are pre-existing and by reading. Search the issue before filing.

1. **A letter typed beside the shown command line is not entered** (P4, ordinary reach; size: small, after a decision). With the focus on another control while the line is shown, a letter does nothing. The same holds for a second letter within the 50 ms before the new line takes the focus (IS:189 after this change). It needs a decision: put the letter into the line and take the focus, or leave it.
2. **Space on a disclosure or on an audio player outside the command line also starts the command line** (P4, keyboard reach; size: small). The browser acts on these after the listeners, so nothing has cancelled the key: `CrewCollaborationPanel.tsx:522`, `LiveToolProgress.tsx:73` and `LessonRecordings.tsx:338`. The audio player of a chat attachment (IS:2285) is drawn only while the command line is shown (IS:1078-2524), where IS-1 drops the key: it is not an example.
3. **A letter pressed with Ctrl, Alt or Meta in the driven stream is sent as the plain letter** (P4, ordinary reach; size: small). BS:170-172 looks only at the key's length, and it cancels the browser's own shortcut.

**For the main lane (vessel):** none.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. No key reaches `triggerInput` when an element has cancelled it, or while an input, a textarea, a select or an element with `role="textbox"` has the focus.
2. For every other key, the set that reaches `triggerInput` is the same as on the base.
3. The new lines of the handler only return: they neither cancel a key nor stop it, so the select, the editor and the stream get the same keys as before.
4. After the effect has run, no character is stored, whether or not the line was shown. A line that was not shown opens with the character.
5. Section 5 names every production element that acts on a printable key, and what happens to its key.
6. No existing test or browser spec expects the old behaviour.
7. Each `old` of section 6 occurs once in its final file, and each `new` compiles under `strict`.
8. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1185, claimed on #2173 (`8244291084`). The Architect found no use in the commit messages of all refs or in this tree on 2026-12-30. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope. Give the Chromium version and the samples of section 12 on both trees.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1185 -- a key typed in a select, in the code editor or in the driven browser does not start the command line, and a letter typed beside the line is not kept (<date>, #2034 F461, F462)
- **The rule for a key.** The desktop's type-to-focus handler passes on no key that an element has cancelled, and no key while an input, a textarea, a select or an element with `role="textbox"` has the focus.
- **The code editor.** Monaco 0.58.0 focuses a `div` where the browser has `EditContext`, and sets the role itself. An upgrade that drops the role would bring the defect back.
- **The rule for a stored letter.** The command line consumes it always. If the line is already shown, the letter is dropped: it is not put into the line, as before, and it no longer brings the line back.
- **What it does not cover.** Space on a disclosure or on an audio player outside the command line, which the browser acts on after the listeners. Full-window layers that do not say that they are modal.
- **Rejected.** A rule for content-editable elements (the page's own source has none), and putting the dropped letter into the line (a new behaviour that needs its own decision).
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1185 (<date>), #2034 -- a key typed in a select, in the code editor or in the driven browser does not start the command line.**`
  - It keeps every qualification of the DECISIONS entry, and it says that only Chromium was measured.
  - Remaining: the three rows of section 9, and F463.
  - The orchestrator runs the ledger's status-word search on both headings before the commit. By reading, neither holds one.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: typing in a select, the code editor or the driven browser no longer starts the command line`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1185: a key typed in a select, the code editor or the driven browser does not start the command line (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1185 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - A letter typed in a select, in the code workstation or in the driven browser also started the command line, which then took the focus. In the code workstation the line was hidden, and further letters went into it.
  - Now such a letter stays where it is typed. A space that a card or a clinical row uses no longer starts the line either.
  - A letter typed while the line is shown and the focus is elsewhere no longer brings the line back after it is dismissed. As before, that letter is not put into the line.
  - What it does not change: with the focus on the page or on a button, a letter starts the line. A space on a disclosure or on an audio player outside the command line still starts it too.
  - The measurement: the Chromium version, the select and the code workstation on the base and on the candidate. The driven browser was tested in jsdom only. No other browser was measured.
- `npx tsc -b`, and the whole UI suite on the candidate: **627** files, **7,702** passed, 1 skipped on this tree. If the measured base differs from 627 files and 7,697 passed, add 0 files and 5 passed to it.

**The existing spec,** on the candidate, in the lab (its `src`, `e2e` and configuration made equal to the candidate's), through the lane's capped runner: `npx playwright test -c playwright.ad1308s2.config.ts --workers=1 -g "the Bridge stays beside a room"`. Expected: 4 passed. If a run fails, run the same project on the base. The same failure there is not this change: record it and go on. If the base passes, stop: it goes to the Architect.

**The page.** Two rows, because jsdom has no select search and does not load the code editor. The stream needs none: L-2 runs the real component and the real order of the listeners. F462 needs none: it is the order of state in one component.

Lab files outside the repository, in `D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui`:

| File | Made from | Changes |
|---|---|---|
| `e2e/bf1185-probe.spec.ts` | the lab's `e2e/bf1172-probe.spec.ts`: its warm-up, isolation, fixtures, `openApp`, samples, records and teardown | the two rows below; the label check of "The tree" below |
| `playwright.bf1185probe.config.ts`, `vite.bf1185probe.config.ts` | the lab's two `bf1172probe` configurations | their own spec, port and output folder (`chromium-bf1185`) |

- **Port 5274,** from `PROBOS_BF1185_PORT` with that default. No lab configuration named it on 2026-12-30. Check before every run that nothing listens on it.
- **Command,** in the lab's `ui`, through the lane's capped runner, with `PROBE_LABEL` ending in `base` or `cand`: `npx playwright test -c playwright.bf1185probe.config.ts --workers=1 --max-failures=0`. Every run has its own label.
- **The tree.** The lab's `src` equals the tree under test by hash before each run. The record holds the sha256 of AP, IS and `MonacoSurface.tsx`, and the version in `monaco-editor/package.json`. A `cand` label needs `e.defaultPrevented` in AP, and a `base` label needs it absent.
- **The code editor's files.** The warm-up opens the code workstation once, so that Vite has published the editor. The isolation also allows GET requests under `/node_modules/monaco-editor/`, for the editor's worker. The reads that the Work Board makes are added to the fixtures.
- **Records.** Each sample is written to the row's JSON before anything is asserted on it. No write request is permitted.

**A sample** holds the focused element (tag, `role`, class, `placeholder`), whether the field `Ask ProbOS...` is there with its value, and the row's own reading: the select's value, or the text of `.view-lines`. B-2 also records whether the element at the centre of the command field is inside `workstation-panel` (covered).

| Row | Set-up | Expected on the base | Expected on the candidate |
|---|---|---|---|
| B-1 | `__store.setState({ mainViewer: 'work' })`; `focus()` on the select that holds "No Swim Lanes" (WB:626). Sample, press `b`, wait 300 ms, sample | the line is there with `b` and has the focus | no line; the focus is on the select |
| B-2 | `__store.getState().openWorkstation({ kind: 'scratch', title: 'Scratch', language: 'markdown', content: '' })`, the call of the Bridge's Workstation button; click `.monaco-editor .view-lines`. Sample, press `x`, wait 300 ms, sample, press `y`, wait 300 ms, sample | after `x`: the line is there with `x`, has the focus and is covered. After `y`: the line holds `xy` | after `x` and after `y`: no line, the focus is on the editor's `div`; the editor's text is `xy` |

B-1's select value is recorded and not judged.

**Premises of both rows, asserted first,** on the first sample: the command line is not there, and the focus is on the row's element. For B-2 that is a `DIV` with `role="textbox"`.

**The result table.** The first line that fits a run decides it. The base rows run before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a page error, a denied request, a label that does not fit the tree, or the command line is there in the first sample | the page is wrong. Repair it and run the row again |
| 2 | the premise on the focus failed | run that row on both trees with `PROBE_CHANNEL=chromium`, if the full Chromium is installed. If it fails there too, or it is not installed, stop: it goes to the Architect with the recorded element. For B-2 another tag or role means that rule 2 rests on a wrong premise |
| 3 | on the base, any difference from the base column | stop. The premise goes back to the Architect |
| 4 | on the candidate, any difference from the candidate column | stop. The finding goes to the Architect. A second run does not replace it |
| 5 | the row reads as its column says | go on |

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel. On the Bridge, press Workstation and type a few letters in the editor: all of them stay there, and Escape leaves no command line behind. On the Work Board, focus the swim-lane list and press B: no command line opens. Neither step writes stored data.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 9 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. Both rows of the page end on line 5 of the result table, on both trees, and the existing spec passes or fails as on the base.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** BF-1172 found both rows and gave the harness. The overlay lifecycle (`ui/src/components/ui/overlay.ts:128`) already leaves a cancelled key alone; rule 1 is the same convention. `docs/research/reference-projects.md` lists no project on keyboard handling.

**External.** Technical references only.

- [tinykeys](https://cdn.jsdelivr.net/gh/jamiebuilds/tinykeys@main/README.md) ignores keys from inputs, textareas, selects and content-editable elements by default. Adopted for the first three; the fourth has no element here.
- [hotkeys-js](https://github.com/jaywcjlove/hotkeys-js) and [TanStack Hotkeys](https://tanstack.com/hotkeys/latest/docs/overview.md?framework=react) also leave a select alone by default.
- [MDN on the EditContext API](https://developer.mozilla.org/en-US/docs/Web/API/EditContext_API/Guide): it makes an element editable without a content-editable attribute. So a rule on that attribute would miss the code editor, and the role is used.

**Blind spots that the rows do not name**

- Space on a card and on a clinical row did its work and started the line too. Covered (rule 1, L-3).
- In the code workstation the line opens where it cannot be seen, so further letters and Enter go to the chat (B-2).
- A letter typed beside the shown line is lost (section 9, row 1).
- Considered, deferred: one shared helper for "does this element take keys". There is one caller.

## 15. Verified Against Codebase (2026-12-30, tree `498d43338`)

| Claim | Line |
|---|---|
| the handler, its order and its listener | AP:55-69 |
| the stored character and its two actions | ST:2008, 3140-3145 |
| the effect; the other places that open or shut the line | IS:183-190; 225, 295, 355, 386, 619 |
| Escape in the field shuts the line and gives up the focus | IS:598-622 |
| the line's timers | IS:188, 202, 2342 |
| the stream's keys, and its host in the page | BS:144-178; `BrowserWorkstation.tsx:599-609` |
| the shared select is one native `<select>` | `ui/src/components/ui/Select.tsx:10-14` |
| the code workstation covers the window; its button | WP:60-64; `bridge/stations.tsx:194-195` |
| the editor's element, its focus, its `EditContext`, its role | `nativeEditContext.js:60-61, 323-324, 337`; `screenReaderSupport.js:88-90` |
| the editor chooses that element where the browser has `EditContext`; the option is on by default, and the page does not set it | `editorConfiguration.js:106`; `editorOptions.js:711, 3283`; `MonacoSurface.tsx:42` |
| the page exposes the store that the probe uses | ST:4427 |
| `strict`; tests are type-checked; `ui/e2e` is not | `ui/tsconfig.json:14, 21` |
| `monaco-editor` 0.58.0, `vitest` 4.1.12, `jsdom` 29 | `ui/package.json:24, 43, 46` |

### Absence Verified

"Production" means `ui/src` without `*.test.*` and `__tests__`.

| Claim | Search | Found |
|---|---|---|
| 21 selects in 9 files | `<select` over production | 22 lines in 9 files; `Select.tsx:6` is a comment |
| no content-editable element | `contentEditable`, `contenteditable` and `isContentEditable` over `ui/src` | 0 |
| no text-box role in the page's own source | `role=` with `textbox`, `combobox` or `searchbox` over `ui/src` | 0 |
| no caller gives the editor another role | `setAriaOptions(` over `monaco-editor/esm/vs` | 10 lines: five definitions, three forwards and two calls (`suggestWidget.js:323, 368`) that pass only `activeDescendant` |
| jsdom does not implement `isContentEditable` | `isContentEditable` over `jsdom/lib` | 0 |
| one element acts on every printable key | `key.length` over production | AP:64, BS:170 |
| 9 lines act on Space, besides AP:56 | `key === ' '` over production | 9 lines in 7 files (section 5), read one by one |
| the threads list is not in the full HXI | imports of `ThreadSidebar` over production | `CompactApp.tsx:18`, `MobileShell.tsx:20` |
| one caller and one consumer | `triggerInput`, `pendingChar` and `consumePendingChar` over `ui/src` and `ui/e2e` | the call at AP:65; IS:122-190; ST; tests: TA:50, `Artifact.ad1074c`:388, 472, 537; `ui/e2e` 0 |
| three suites mount App | `<App />` over `*.test.tsx` | TA, `App.unload.bf1126`, `Artifact.ad1074c`; a comment in `App.bf710` |
| 27 test files mount IS | `<IntentSurface` over `*.test.tsx` | 27 |
| no browser spec types in a select, the editor or the stream | in `ui/e2e`: calls that press a single character, `Space` or a variable; `keyboard.type(`; `insertText(`; then `monaco`, `browser-stream` and `selectOption` | 22 lines in 10 specs, none in such an element; `monaco` only in a worker filter (`agent-telemetry`:153); `browser-stream` 0; one `selectOption`, which presses no key (`ad738f-voice-picker`:284) |
| the new names are free | `BF-1185` and `bf1185` over `prompts`, `ui` and the trackers; `git log --all --grep=BF-1185` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines, the mutation killers and every browser column are by reading.

## Build notes

Built on 2026-12-31 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f200` on the branch `fix/bf-1185-a-key-typed-in-a-select-in-the-code-editor-or-in-the-driven-browser-does-not-start-the-command-line-20261231`, cut from `190645ac3` (the head of the HXI batch 7, merged as #2354 on 2026-12-31 at 07:15:43Z by the merge commit `bd997892df5f`; its `ui` tree is `e7d4c0628dd3e39023d793d59c0674a09efe54e6`, which `origin/main` has too), and merged, with the other items of batch 8 (BF-1184, BF-1185 and BF-1186), into the batch branch `fix/bf-1184-bf-1185-bf-1186-the-hxi-batch-8-20261231`, cut from `origin/main` `bd997892df5f0cc21c2659dd952ceb0ff0b79aaf` (the merge of batch 7's pull request #2354, merged 2026-12-31 at 07:15:43Z; its `ui` tree is `e7d4c0628dd3e39023d793d59c0674a09efe54e6`) by three merge commits (`6b7770620` for BF-1184, `165190446` for BF-1185 and `c01611218` for BF-1186; the batch's `ui` tree is `10c045679675a34894b19ac6559e9741ec91dc69`, which differs from `e7d4c0628dd3` only by the 7 `ui/` paths of the three items; no merge conflict arose, and `IntentSurface.tsx`, which BF-1185 and BF-1186 both change, merged automatically), and then `origin/main` `4b16f7bc7de7b78649f10d2b84d9019646b1eeaf` (the main lane's pull request #2355, merged 2026-12-31 at 11:20:10Z: 20 paths, none of them under `ui/`) by a fourth merge commit, `b97ff8425`, also without a conflict (none of its paths is one of this batch's), which leaves the batch's `ui` tree at `10c045679675`. One change for #2034 (F461 and F462): **BF-1185**: a key typed in a select, in the code editor or in the driven browser does not start the command line, and a letter typed beside the line is not kept. UI and documents only; no new AD number. The number BF-1185 was claimed on #2173 (`8244291084`, with BF-1184 and BF-1186), and the main lane confirmed it (`8245166788` and `8245552407`); the orchestrator enumerated the BF numbers on 2026-12-31 at 07:43Z (`enum_bf_numbers.py --floor 1170`; the record is `bf-enum-b8-0743z.txt` in the lane's files): in git subjects and in prompt files the highest was BF-1185 (BF-1184 and BF-1185 stood in this batch's own contract commits; BF-1186 was claimed in the notes of #2173 and its contract was committed later, at 08:05Z), in no issue title (the highest in a title is BF-1158) and in no row of the roadmap's Bug Tracker (the highest there is BF-927); the notes of #2173 name BF-1184 to BF-1186 as claimed and BF-1187 and higher as free (the main lane's notes `8245166788` and `8245552407`), so the counter's own "next free" line, BF-1188, counts BF-1187 as named, not as used. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1185-a-key-typed-in-a-select-in-the-code-editor-or-in-the-driven-browser-does-not-start-the-command-line.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-30 and revised twice by the orchestrator: revision 1 after contract review round 1 (six P4 text findings, all verified and adopted; the Architect wrote the one code hunk, the comment of TA-3, which now names the three timers instead of citing lines that BF-1186 moves) and revision 1b after round 2, a review of the delta (one P4 wording finding, adopted: the audio player is outside the command line). It was committed before the code, as `45330f5ce` (revision 1b). The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1185: a key that belongs to another element no longer starts the command line, and a letter typed beside the shown line is not kept.** The desktop's type-to-focus handler (`handleGlobalKey` in `App.tsx`, a `window` listener) turned every printable key into the command line's first letter except a space inside a button, a key while an `INPUT` or `TEXTAREA` had the focus, and any key while an element with `aria-modal="true"` was in the document. So a letter typed in a select, in the code editor of the workstation (where the browser has `EditContext`, Monaco 0.58.0 focuses a `div` with `role="textbox"`) or in the driven browser's stream (which forwards the key and cancels it) also started the line, which schedules a focus on its input 50 ms later (a timer, by reading); in the code workstation the line is hidden behind the window, and the next letters went into it. Now the handler passes on a key that an element has cancelled (`e.defaultPrevented`: React's handlers run before a `window` listener in the bubble phase) and on any key while the focused element matches `input, textarea, select, [role="textbox"]`. The command line's effect (`IntentSurface.tsx`) now always consumes the stored character and drops it when the line is already shown, where the base left it stored until the line closed and then opened the line again with a letter nobody was typing (F462). Limits, as the contract states them: a letter typed while the line is shown and the focus is elsewhere is not put into the line (as before); Space on a disclosure or on an audio player outside the command line still starts the line (the browser acts on those after the listeners); the full-window layers that do not say that they are modal are F463 and stay open; the code editor's part rests on the role that Monaco 0.58.0 sets; the wake word and hands-free speech still start the line; and a space that a card of the Work Board or a clinical row uses and cancels no longer starts the line either.
- **The files.** Production (2): `ui/src/App.tsx` (+4 and -3) and `ui/src/components/IntentSurface.tsx` (+6 and -6; the same number of lines, so no later line moves). Tests: 1 existing file changed, `ui/src/__tests__/App.keys.bf1172.test.tsx` (TA, +58 and -2: 5 new runs, L-1 for a select and for a text box that is a div, L-2 the driven browser's stream, L-3 a space that an element uses and cancels, and L-4 a letter typed beside the open line; an import, a sentence of the header and the comment of the timers); no existing case changes and none is retired, the file has 13 runs. Three paths in all, 68 insertions and 11 deletions (the commit `a658433fa`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied TA-1 to TA-4, then AP-1 and IS-1, checked by hash. The orchestrator compared the hashes itself, on the work tree and again on the commit: `App.tsx` `72561952041ADAA4E5854B6F7A19E175B9CBDB986CEE02C9F324A213E70F1778` (the base's is `BD9391B48200239157F52D0D1A9C6C9004AF9EF334B933F1BCDCA91FD812F4BC`), `IntentSurface.tsx` `13995DCDFF7BC1CAB5E2318C70151B69FA38A6B90D2095A28E6132D5AAC020AF` (the base's is `8E3C9E6A5A71AC26484670FD62749797ADB4D03D161CA9C41267B1FDBA3D7DAB`) and TA `7EDB12E88B94F7C43DBCE150D51096A8F593BAEEA44999C55ECBC257AFC09B43` (the base's is `A8AEA9BE360109FCA8E029F8C7AA7F6A5DD0C2DB3D421A892A62112BE7125E33`). The block checker read revision 1b CLEAN (2 production blocks, 4 test blocks, 1 tracker block, 0 new files, 7 SEARCH/REPLACE pairs, 9 mutation rows).
- **Not changed,** as the contract's section 8 lists: a letter with the focus on the page or on a button, and a space on a native button; BF-1172's modal rule and its eight runs; the command palette, the pill, the wake word and hands-free speech; `useStore.ts` (`triggerInput` and `consumePendingChar`), `BrowserStreamPanel.tsx`, every select and the code workstation; F463's layers, and BF-1186's regions of `IntentSurface.tsx`; and the vessel.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA (13 runs, 5 of them new); **B** = seven neighbouring files (`Artifact.ad1074c` 34 runs, `App.unload.bf1126` 1, `App.bf710` 10, `ApprovalsKeyboard.bf724` 19, `ShipNav.ad1308s2b` 14, `singleEntry.guard.ad1308` 4 and `IntentSurface.commandPalette` 6). **The base** is the tree of `190645ac3` (a clean scratch tree, `D:\ProbOS-worktrees\speech-hxi-scratch8`; the candidate's TA was copied over the base's tracked file for the red table, and the file was restored from the index afterwards). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record; Vitest's own `Start at` line in each retained log is a few seconds later), and for `npx tsc -b` the stamp of the guarded wrapper's ledger (`tsc-guarded.csv`), written when the run ended; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-A-cand.txt`, `run-A-red.txt`, `run-B-base.txt` and `run-B-cand.txt` in `bf1185` of the lane's files). Each run was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (07:06:01Z) | exit 0 (19.8 s, peak 1,428 MB) |
| Green on the candidate (07:06:14Z) | **A 13 passed** (the 8 runs of BF-1172 and the 5 new), 8 `stderr` headers, 0 `not wrapped in act` lines (14.0 s, peak 568 MB) |
| The red table (TA over the base's code, 07:06:37Z) | **A: 13 run, 5 failed and 8 passed**, exit 1 (13.5 s, peak 572 MB), with no hang: the five new runs fail (L-1 for a select, L-1 for a text box that is a div, L-2, L-3 and L-4), each after its premises, at the assertion that the command line is not there (`expected <input> to be null`), and the 8 runs of BF-1172 pass, as the contract's table says |
| B on the base (07:07:20Z) | **88 passed** (7 files; 34.2 s, peak 573 MB), 16 `stderr |` headers, 108 `not wrapped in act` lines in 2 files (105 in `IntentSurface.commandPalette.test.tsx` and 3 in `Artifact.ad1074c.test.tsx`) |
| B on the candidate (07:08:16Z) | **88 passed** (7 files; 37.3 s, peak 588 MB), each file's passed, failed and skipped counts equal to the base's (10, 1, 34, 6, 19, 14 and 4), the same 16 headers and the same 108 act lines in the same two files |

### Campaign of record

The mutation campaign is the 9 rows of the contract's section 6 over a baseline of 47 runs (TA 13 and `Artifact.ad1074c` 34; every row runs both files). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the work tree whose files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change of `App.tsx` or `IntentSurface.tsx` that the cases its cell names are to kill. **It ran once, as 10 runs (the baseline and 9 rows) from 07:10:01Z to 07:14:51Z: the baseline passed 47 of 47, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 559 to 612 MB, 21.6 to 23.0 s each).** The record is `campaign-bf1185.json` in the lane's files (the runner's log is `campaign-run.log`; the base tree is `190645ac3`). Row 1 takes away the `defaultPrevented` rule (the stream and the space that an element uses are let through); row 2 replaces it with a test of the stream's own `data-driving` attribute (`BrowserStreamPanel.tsx:149`), so the stream is still let alone and only L-3, an element that cancels a key and has no such attribute, fails; rows 3 and 4 take away the select and the `role="textbox"` parts of the selector; row 5 narrows it to the select and the role, so the two runs of `Artifact.ad1074c` that type in a local input and textarea fail; row 6 stops a key unless the body has the focus, which fails K-4 and seven more runs of `Artifact.ad1074c` (its `preserves background ...`, `preserves button non-Space` and `preserves non-Element ...` runs). Row 7 lets the letter replace the text of the shown line, row 8 keeps the letter as the base does, and row 9 consumes it in every case so that the line never opens: rows 7 and 8 are killed by L-4 alone, and row 9 by K-3, K-4, K-5 and L-4 and the same seven runs of `Artifact.ad1074c`.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 13 runs and AR (`Artifact.ad1074c`) 34 runs | none (baseline) | none | 47 passed (47) | none |
| 1 | `ui/src/App.tsx` | L-2, L-3 | 2 failed, 45 passed (47) | **L-2**, **L-3** |
| 2 | `ui/src/App.tsx` | L-3 | 1 failed, 46 passed (47) | **L-3** |
| 3 | `ui/src/App.tsx` | L-1 ['a select'] | 1 failed, 46 passed (47) | **L-1 ['a select']** |
| 4 | `ui/src/App.tsx` | L-1 ['a text box that is a div'] | 1 failed, 46 passed (47) | **L-1 ['a text box that is a div']** |
| 5 | `ui/src/App.tsx` | AF-1 (the two runs `preserves native Space and letter editing in Local input` and `... in Local textarea`) | 2 failed, 45 passed (47) | **both runs of AF-1** |
| 6 | `ui/src/App.tsx` | K-4 | 8 failed, 39 passed (47) | **K-4**, and seven runs of AR (`preserves background Shift-letter`, `background Space`, `background focus moved to button`, `background letter`, `button non-Space`, `non-Element document` and `non-Element window`, each `through the real delayed consumer`) |
| 7 | `ui/src/components/IntentSurface.tsx` | L-4 | 1 failed, 46 passed (47) | **L-4** |
| 8 | `ui/src/components/IntentSurface.tsx` | L-4 | 1 failed, 46 passed (47) | **L-4** |
| 9 | `ui/src/components/IntentSurface.tsx` | K-3, K-4, K-5, L-4 | 11 failed, 36 passed (47) | **K-3**, **K-4**, **K-5**, **L-4**, and the same seven runs of AR as row 6 |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1184-bf-1185-bf-1186-the-hxi-batch-8-20261231` at `b97ff84258ba1b9ef4463eee9abdcbf491c36dec` (its `ui` subtree `10c045679675a34894b19ac6559e9741ec91dc69`; against `origin/main` `4b16f7bc7` (the merge of the main lane's pull request #2355, which holds no `ui/` path), whose `ui` subtree is `e7d4c0628dd3e39023d793d59c0674a09efe54e6`, seven `ui/` paths differ). `npx tsc -b` there: exit 0 (28.8 s, peak 1,567 MB; the ledger `tsc-guarded.csv`, 12:45:04Z). The whole suite ran in three shards of one worker each through the orchestrator's runner, started together (the three shards and the type check overlapped, where the shards of the earlier batches ran one after the other; the host had 32 logical processors and no gate of either lane), after the start note on the coordination issue (`8254322306`) and each after a read of that issue (shards at 12:44:38Z, 12:44:38Z and 12:44:37Z; the commit charges read at their starts: 63.8%, 63.8% and 63.6%): **628 files, 7,729 passed and 1 skipped** (shard 1: 210 files and 2,423 passed, 515.3 s, peak 1,370 MB; shard 2: 209 files and 2,796 passed, 547.3 s, peak 1,302 MB; shard 3: 209 files and 2,510 passed and 1 skipped, 496.7 s, peak 1,438 MB). The base is that `ui` subtree `e7d4c0628dd3`, on which the whole-suite run of the previous batch measured **627 files, 7,697 passed and 1 skipped**; this batch adds 1 file and 32 runs (BF-1184 10 runs in its new file, BF-1185 5 runs in an existing file and BF-1186 17 runs in an existing file), and 627 + 1 and 7,697 + 32 are the measured 628 and 7,729. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page.** **The existing browser spec** of the contract's section 12, run on the candidate in the Playwright lab (its own `node_modules`; the lab's `src` made equal to the candidate's tree, 1,040 files, proved by file count and SHA-1 by the synchronization; the spec `e2e/ad1308s2-host.spec.ts` and the Playwright and Vite configurations equal the tree's by SHA-256, compared after the run; the lab keeps its own `e2e/_helpers.ts`, sha256 `54D890846A44ACD34FA82D40656D9E4153009B3F6563B5FF3F46CA65B9F00E28`, which differs from the tree's by one line, a read of `localStorage` made safe) through the orchestrator's beside-runner with one worker: `npx playwright test -c playwright.ad1308s2.config.ts --workers=1 --max-failures=0 -g "the Bridge stays beside a room"` (11:29:27Z, 28 s, peak 1,883 MB): **4 passed**, one in each project (w390, w768, w1440 and w1920; `e2e/ad1308s2-host.spec.ts:228`; Playwright's own line is `4 passed (22.1s)`). It passed on the candidate, so the contract's rule that the same project runs on the base after a failure did not apply.

**The page (the probe in Chromium 148.0.7778.96, 2026-12-31; port 5274; the project `w1440`, the full App at 1440 x 900; every request answered by the probe's own stubs, except the editor's own files, which the probe's route let through to the dev server: 101 requests under `/node_modules/monaco-editor/`, the worker's script included, none failed; the lab's source made equal to each tree's by file count and SHA-1).** The probe (three lab files outside the repository, not committed) was written by a `general-purpose` agent on `claude-sonnet-5.5` from the contract's section 12 and the lane's `bf1172-probe` files, and nothing was run by it; the orchestrator type-checked it (`npx tsc --noEmit -p tsconfig.bf1185-e2e.json`, a lab file: 11:26:20Z, exit 0 in 2.8 s, and a `--listFilesOnly` run at 11:26:46Z that listed `e2e/bf1185-probe.spec.ts` among its 199 files). The runs went through the orchestrator's runner, on the base first (a scratch tree at `190645ac3`; the label `bf1185-r1-base`, 11:27:24Z to 11:27:43Z) and then on the candidate (`a658433fa`; the label `bf1185-r1-cand`, 11:28:36Z to 11:28:56Z): **both rows passed on both sides, with no failed premise and no failed verdict** (B-1: 19 premises and 7 verdicts on the base, 6 on the candidate; B-2: 27 premises and 12 verdicts on the base, 11 on the candidate), and on every run no request was denied or escaped, no write request was made and the page raised no error. The record's tree identity holds the digests of `App.tsx`, `IntentSurface.tsx` and `MonacoSurface.tsx` and the version of the editor package (0.58.0), and the label check held: the served `App.tsx` has `e.defaultPrevented` on the candidate and not on the base.

| Row | On the base | On the candidate |
|---|---|---|
| B-1 (the Work Board; the focus on the select that holds "No Swim Lanes"; `b` pressed) | the key reaches the window's bubble phase, not cancelled (`defaultPrevented` false); the command line is there, holds `b` and has the focus | the key reaches the window in the same way; no command line; the focus stays on the select |
| B-2 (the code workstation; a click on `.monaco-editor .view-lines`, where the focus is a `div` with `role="textbox"` and the class `native-edit-context`, inside the editor; then `x`, then `y`) | after `x` the command line is there with `x`, has the focus and lies under the workstation panel (the element at its centre is inside the panel); after `y` it holds `xy` | after `x` and after `y` no command line; the focus stays on the editor's `div`; the editor's text is `xy` |

What the rows show: Monaco does not cancel the key in this browser (its `div` leaves `defaultPrevented` false), so on the candidate it is the `role="textbox"` rule that keeps the letters in the editor, and the rule for a key that an element has already cancelled (the driven browser's stream, which forwards and cancels its keys) is tested in jsdom only (L-2). Only Chromium was measured, headless, from the Playwright lab and not against the real vessel; no other browser was measured. The evidence is in the lane's files (`chromium-bf1185`, the labels `bf1185-r1-base` and `bf1185-r1-cand`).

### Review

- **Contract:** round 1 NOT READY (six findings, all P4 text, `Size findings` 0; all verified and adopted as revision 1), round 2 (a delta review by the same reviewer) NOT READY (one P4 wording finding, `Size findings` 0: the audio player's qualification "outside the command line" was missing in section 2, in DC-1 and in the pull request's text; adopted as revision 1b); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run. No round 3, under the lane's rule for text-only repairs.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol`, run on the staged diff (no test, build, browser or server was started by it): **READY, no finding, `Size findings` 0.** It reconstructed the three files by applying the contract's six production and test blocks in memory (all three sha256 values equal), checked that the nine mutation `old` strings occur exactly once in their files, and read each property against the code: the key that an element cancelled, the selector and the elements it covers, the stored character that is consumed before the return for a shown line, and the conditions that are kept (the space in a native button, the modal rule, the modifiers and the printable-key test). It traced the desktop's `main.tsx` through `App.tsx` and the store to the command line, and `BrowserWorkstation`'s drive gating and forwarding sink, and ran a read-only census of the page's key handlers (57 `onKeyDown=` lines in 42 files, 21 selects in nine files and one comment, nine other comparisons with Space in seven files) without finding another page-owned typing consumer; the only new character loss it found is the one the contract states (a letter typed while the line is shown). It read the retained output of the five new runs on the base (each reaches its check that nothing opened, with a command input drawn, and none fails an earlier premise) and on the candidate, and noted that the test is not a literal network-only mount of the whole App (the existing file's peripheral display and audio mocks remain) and that L-1 does not load Monaco. It did not compile the candidate or the mutants (the candidate's type check, `npx tsc -b` exit 0, is the orchestrator's measured result above; the nine mutants were run under Vitest, which does not type-check, and were not type-checked), it did not measure Monaco's focus role or any key in a browser (the contract's section 12 rows), and it did not review these documents or the pull request's text. The report is retained verbatim as `review-code1-report.md` in `bf1185` of the lane's files.
- **Follow-ups** (by reading, to be filed on #2034 after the merge, after a search for duplicates): the three rows of the contract's section 9: a letter typed beside the shown command line is not entered (P4, ordinary reach: it needs a decision, to put the letter into the line and take the focus, or to leave it); Space on a disclosure or on an audio player outside the command line also starts the command line (P4, keyboard reach: `CrewCollaborationPanel.tsx:522`, `LiveToolProgress.tsx:73` and `LessonRecordings.tsx:338`); and a letter pressed with Ctrl, Alt or Meta in the driven stream is sent as the plain letter (P4, ordinary reach: `BrowserStreamPanel.tsx:170-172` looks only at the key's length). For the main lane (vessel): none. F463 stays open. Rows F461 and F462 are repaired by this change. #2034 stays open.
