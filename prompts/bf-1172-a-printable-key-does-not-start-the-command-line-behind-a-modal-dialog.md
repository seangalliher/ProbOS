# BF-1172 -- a printable key does not start the command line behind a modal dialog

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Revised by:** the HXI orchestrator, 2026-12-30, after round 1 of the contract review (five findings, R1 to R5: the tree predicates of the result table's rows 3 and 4, the lab copy of `openApprovals` that asserted the focus before the first sample could be recorded, the browser census that missed the specs typing with `pressSequentially`, the conditions the follow-up rows had lost, and the 50 ms timer worded as a time of focus) and after round 2, a review of that repair (one P4 text finding: the follow-up rows' lead sentence said "no `aria-modal` element" where the handler tests for `aria-modal="true"`), and after round 1 of the code review (three findings: two P3 on TA, a network double that accepted any request and a teardown that left the command line's timers running, and one P4 on section 5, whose browser census lacked a spec that presses Space on a button)

**Status:** revision 1c, after code review round 1
**Issue:** #2034 (F453). It stays open.
**Depends on:** nothing. BF-1171 and BF-1173 may merge before or after it: no code file is shared.
**Tests:** 8 new runs in 1 new file. No existing test changes and none is retired.
**Tree of every anchor:** `f09e0d1d6bc313d194e5d70fecb30a3e4fff215c`, `HEAD:ui` = `29f217f4bc80997c77468ac7a3a8cb166fc94bae`. Line numbers are those of this tree.

## 0. Scope

On the desktop, typing no longer opens the command line while a modal dialog is shown. UI only.

**Short names:** **AP** `ui/src/App.tsx`; **IS** `ui/src/components/IntentSurface.tsx`; **AC** `ui/src/components/approvals/ApprovalsCenterPanel.tsx`; **WFR** `ui/src/components/workspace/WorkspaceFilesRail.tsx`; **BW** `ui/src/components/workstation/BrowserWorkstation.tsx`; **ST** `ui/src/store/useStore.ts`; **TA** `ui/src/__tests__/App.keys.bf1172.test.tsx` (new); **ES** `ui/e2e/bf1064-pending-focus.spec.ts` (not changed).

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| AP-1, TA-1 | 8 | 6 fail, 2 pass | 1 to 5 | 619 files, 7,623 passed |

## 1. Problem

| Premise | Evidence |
|---|---|
| A `window` listener passes every printable key without Ctrl, Alt or Meta to `triggerInput`. Its only exceptions are a space inside a button, and a focused `INPUT` or `TEXTAREA` | AP:55-64 |
| It does not ask whether a dialog is shown | the same lines |
| `triggerInput` only stores the character | ST:3126 |
| A closed command line opens with that character and schedules a focus attempt on its field with a 50 ms timer | IS:183-190 |
| If the line is already open, the character stays stored. When the line is closed, it opens again with it | the same lines |
| The Approvals dialog covers the window above the command line | AC:169 (`zIndex: 30`); IS:1063-1067 (`zIndex: 20`) |
| The dialog handles Escape and Tab on itself, so it hears neither once the command line has the focus | AC:114-148, 167 |

**Reach.** Ordinary, and wider than the row says. The dialog takes the focus when it opens (AC:106). So a letter typed right after opening, or with the focus on any button in it, already does this. The focus need not be on the page.

**What the Captain sees today,** by reading; section 12 measures it. A letter in the Approvals dialog seems to do nothing. The command line has opened behind the dialog and has the focus. Further letters go into it, and Enter would send them as a chat message (IS:391-475). The first Escape closes the hidden line and leaves the focus on the page. The dialog stays, and no further Escape reaches it.

## 2. Solution

**Rule.** While an element with `aria-modal="true"` is in the document, the handler passes on no key, wherever the focus is.

**How the dialogs are told apart.** Only the three modal dialogs of the page carry that attribute (section 5). The avatar window, the artifact drawer and the lesson alert have a dialog role without it, and the Bridge has neither. Beside those, typing still opens the command line.

**What the Captain sees.** With the Approvals dialog shown, a letter opens nothing and the focus stays where it is. Escape and Tab therefore keep working as long as the focus is inside the dialog. With no modal dialog, typing opens the command line as before.

### Limits

- With the focus on the page behind a modal dialog, Escape and Tab still do not reach the dialog. The causes are F452 and F454.
- Start Work covers only the files rail, and the browser session confirmation only its workstation. While one of them is shown, typing opens the command line nowhere. A click on the line still opens it.
- A layer that does not say `aria-modal="true"` is not covered (section 9).
- A modal dialog that is hidden but kept in the document would also stop typing from opening the line. None is today: all three leave the document when they close.
- The wake word and hands-free speech still open the line (IS:295, 355).

### Rejected

- **Asking whether the key's target is inside a dialog.** It misses a key pressed on the page behind the dialog, which is the row's case.
- **Asking for any `role="dialog"`.** Typing would then stop working beside the avatar window and the artifact drawer, which are not modal.
- **A flag in the store.** Each dialog would have to set it, and two of the three keep their state locally.
- **A listener on each dialog.** It does not hear a key pressed on the page.

## 3. The change

**AP-1.** In `ui/src/App.tsx`. The SEARCH occurs once.

```
<<<<<<< SEARCH
          document.activeElement?.tagName === 'TEXTAREA') return;
      // Only printable characters
=======
          document.activeElement?.tagName === 'TEXTAREA') return;
      // BF-1172 (#2034 F453): an element with aria-modal="true" says that the page behind it is not available. The command line
      // is on that page, so this handler opens it for no key while such an element is in the document, wherever the focus is.
      if (document.querySelector('[aria-modal="true"]')) return;
      // Only printable characters
>>>>>>> REPLACE
```

## 4. Tests

**TA-1.** New file `ui/src/__tests__/App.keys.bf1172.test.tsx`:

```tsx
/** BF-1172 (#2034 F453): a printable key does not start the command line behind a modal dialog. App, its key handler, the
 * command line, the Approvals dialog and the stores are real. Every request is answered with a 503, and one that is not in
 * READS fails the case. What the Captain sees is measured in a browser: section 12 of the contract
 * `prompts/bf-1172-a-printable-key-does-not-start-the-command-line-behind-a-modal-dialog.md`. */
import type { ReactNode } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import App from '../App';
import { useSettingsStore } from '../store/useSettingsStore';
import { useStore } from '../store/useStore';

vi.mock('../hooks/useWebSocket', () => ({ useWebSocket: () => {} }));
vi.mock('../components/CognitiveCanvas', () => ({ CognitiveCanvas: () => null }));
vi.mock('../components/GlassLayer', () => ({ GlassLayer: () => null }));
vi.mock('../components/BridgePanel', () => ({ BridgePanel: () => null }));
vi.mock('../components/WelcomeOverlay', () => ({ WelcomeOverlay: () => null }));
vi.mock('../components/perception/VisionBudgetBadge', () => ({ VisionBudgetBadge: () => null }));
vi.mock('../audio/voiceActivity', () => ({ startVoiceActivity: vi.fn(), stopVoiceActivity: vi.fn() }));

/** The command line's field. It is in the document only while the line is open. */
const commandLine = (): HTMLElement | null => screen.queryByPlaceholderText('Ask ProbOS...');
const modal = (): Element | null => document.querySelector('[aria-modal="true"]');
const closeButton = (): HTMLElement => screen.getByRole('button', { name: 'Close Approvals' });

async function mount(beside?: ReactNode): Promise<void> {
  await act(async () => { render(<><App /><button type="button">Behind</button>{beside}</>); });
  expect(commandLine(), 'premise: the command line is closed').toBeNull();
}

async function openApprovals(): Promise<void> {
  await act(async () => { useStore.setState({ approvalsCenterOpen: true }); });
  const dialog = screen.getByTestId('approvals-center-panel');
  expect(modal(), 'premise: the dialog is modal').toBe(dialog);
  expect(dialog, 'premise: the dialog took the focus').toHaveFocus();
}

/** Puts the focus on an element, or on the page itself when that element is the body. */
function focusOn(target: HTMLElement): void {
  act(() => {
    if (target === document.body) (document.activeElement as HTMLElement | null)?.blur();
    else target.focus();
  });
  expect(document.activeElement, 'premise: the focus is where the case needs it').toBe(target);
}

function expectNothingOpened(): void {
  expect(commandLine()).toBeNull();
  expect(useStore.getState().pendingChar).toBe('');
}

/** The reads that the App makes in these cases. */
const READS = new Set([
  'GET /api/config',
  'GET /api/config/avatars-enabled',
  'GET /api/hearing/state',
  'GET /api/system/extensions',
  'GET /api/capability-requests/actionable',
  'GET /api/skill-requests?status=pending',
]);
let unexpected: string[] = [];

/** Answers every request with a 503 and notes one that is not in READS. Throwing would not fail the case: the App's reads catch it. */
async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (!READS.has(key)) unexpected.push(key);
  return new Response('{}', { status: 503 });
}

beforeEach(() => {
  unexpected = [];
  localStorage.clear();
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  useStore.setState({ ...useStore.getInitialState(), voiceEnabled: false, wakeWordEnabled: false, bridgeOpen: false }, true);
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(async () => {
  cleanup();
  // The command line does not cancel its timers when it unmounts: 50, 100 and 150 ms (IntentSurface.tsx:188, 202, 2342).
  await act(async () => { await new Promise<void>((resolve) => { setTimeout(resolve, 200); }); });
  useStore.getState().cancelPendingApprovals();
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  localStorage.clear();
  expect(unexpected).toEqual([]);
});

describe('BF-1172: a printable key and a modal dialog', () => {
  it.each([
    { name: 'the page', target: () => document.body },
    { name: 'the dialog', target: () => screen.getByTestId('approvals-center-panel') },
    { name: 'a button in the dialog', target: closeButton },
    { name: 'a button behind the dialog', target: () => screen.getByRole('button', { name: 'Behind' }) },
  ])('K-1 [$name] a letter opens no command line behind the Approvals dialog', async ({ target }) => {
    const user = userEvent.setup();
    await mount();
    await openApprovals();
    const element = target();
    focusOn(element);
    await user.keyboard('x');
    expectNothingOpened();
    expect(document.activeElement).toBe(element);
  });

  it('K-2 the same holds for any modal dialog', async () => {
    const user = userEvent.setup();
    await mount(<div role="dialog" aria-modal="true" aria-label="Another dialog" />);
    expect(modal(), 'premise: a modal dialog is there').not.toBeNull();
    focusOn(document.body);
    await user.keyboard('x');
    expectNothingOpened();
  });

  it('K-3 after the dialog is closed a letter opens the command line again', async () => {
    const user = userEvent.setup();
    await mount();
    await openApprovals();
    await user.click(closeButton());
    expect(modal(), 'premise: the dialog is gone').toBeNull();
    focusOn(document.body);
    await user.keyboard('x');
    expect(commandLine()).toHaveValue('x');
    await waitFor(() => expect(commandLine()).toHaveFocus());
  });

  it('K-4 beside a dialog that is not modal a letter opens the command line', async () => {
    const user = userEvent.setup();
    await mount(<div role="dialog" aria-label="Side window"><button type="button">Inside</button></div>);
    expect(modal(), 'premise: no modal dialog is there').toBeNull();
    focusOn(screen.getByRole('button', { name: 'Inside' }));
    await user.keyboard('x');
    expect(commandLine()).toHaveValue('x');
  });

  it('K-5 a letter pressed in the dialog does not open the command line later', async () => {
    const user = userEvent.setup();
    await mount();
    await user.keyboard('a');
    expect(commandLine(), 'premise: the command line is open').toHaveValue('a');
    await waitFor(() => expect(commandLine()).toHaveFocus());
    await openApprovals();
    focusOn(closeButton());
    await user.keyboard('x');
    await user.keyboard('{Escape}');
    expect(modal(), 'premise: Escape closed the dialog').toBeNull();
    expect(commandLine(), 'premise: the focus is back in the command line').toHaveFocus();
    await user.keyboard('{Escape}');
    expectNothingOpened();
  });
});
```

| Case | On the base |
|---|---|
| K-1 ['the page'], ['the dialog'], ['a button in the dialog'], ['a button behind the dialog'] | all four fail: the command line is there |
| K-2 | fails: the same |
| K-3 | passes: a control |
| K-4 | passes: a control |
| K-5 | fails: the line is open again, with `x` |

- **The network double.** The App is mounted nearly whole, so TA lists the six reads that it makes in these cases and answers each with a 503. A write, or a read that is not listed, is answered the same way, noted, and fails the case after its cleanup. The double does not throw: the App's reads catch a failure, so a throw would not fail the case. If the App gets a new read of its own that has nothing to do with this change, add one line to `READS`.

## 5. Enumeration

**Dialogs.** 12 elements in 10 production files carry a dialog role. No menu does. `<dialog` and `showModal` do not occur.

| State | Elements |
|---|---|
| `aria-modal="true"`, holds Tab, leaves the document when closed | AC:163 (157); WFR:1052 (1049); BW:902 (901) |
| not modal, can be shown in the full HXI | `ArtifactDrawer.tsx:319`, `CrewAvatarPopout.tsx:238`, `LessonRecordings.tsx:364` |
| Compact and Mobile only, which do not have this key handler | `NewProjectModal.tsx:54`, `ProjectContextMenu.tsx:167, 289`, `ThreadSidebar.tsx:444, 1062` |
| mounted nowhere | `CloudPicker.tsx:203` |

**Other listeners.** 16 lines in 14 production files add a `keydown` listener to `window` or `document`. AP:65 is the only one that acts on printable keys without a modifier. `GlassLayer.tsx:225` acts on Ctrl+Shift+D. The other 14 lines act on Escape only.

**Unit tests that mount App** (2 files):

| File | State when it presses a printable key | Now |
|---|---|---|
| `Artifact.ad1074c`:438-570 | no modal dialog, in every case; the artifact drawer beside it is not modal | unchanged |
| `App.unload.bf1126` | presses no key | unchanged |

`ApprovalsKeyboard.bf724` mounts IS and AC without App, so this handler does not run there.

**Tests that read AP as text** (3 files): `App.bf710`:44 (the returned tree only), `ShipNav.ad1308s2b`:16, 225 (the absence of an overlay badge), `singleEntry.guard.ad1308`:9 (three function names, by a glob). None reads the handler.

**Browser specs** (38 `*.spec.ts` in `ui/e2e`, all at its top level; CI runs none):

| State when a printable key is pressed | Specs | Now |
|---|---|---|
| focus on the page, no modal dialog, to open the line | `ad1308s2-host`:239 only (the Bridge is shown beside it) | unchanged; run once (section 12) |
| focus on a field or a control | `ad1202-bridge-stations`, `ad1308s3a-lifecycle`, `ad1308s3e-closing`, `ad1312s2-knowledge`, `ad1312s3-settings`, `bf1064-pending-focus`, `conversation-viewport`, `crew-session-live-refresh` | none expects a printable key outside a field to open the command line; `crew-session-live-refresh`:252 presses Space on a focused button, which AP:56 passes on; unchanged |
| the command field already open and focused, typed into with `pressSequentially` | `ad1308-crew-room`:193, 205, 241; `ad1308s2-host`:199, 242, 263; `ad1308s2b-band`:269; `ad1308s2c-canvas-miss`:257; `ad1308s3a-lifecycle`:302; `ad1308s3c-layout`:555 | unchanged: the focused `INPUT` returns at AP:58-59, before the new line |
| modal dialog shown, focus on the page | none | |

`pressSequentially` over `ui` without `node_modules`: 10 lines in 6 files, all in `ui/e2e` and all in the row above.

## 6. Mutation table

5 rows, all in AP on the same `old`: `if (document.querySelector('[aria-modal="true"]')) return;`. It occurs once in the final file. "(none)" removes it. A case named without a bracket means every run of it. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | `new` | Killed by |
|---|---|---|
| 1 | (none) | K-1, K-2, K-5 |
| 2 | `if (e.target instanceof Element && e.target.closest('[aria-modal="true"]')) return;` | K-1 ['the page'], K-1 ['a button behind the dialog'], K-2 |
| 3 | `if (document.querySelector('[role="dialog"]')) return;` | K-4 |
| 4 | `if (useStore.getState().approvalsCenterOpen) return;` | K-2 |
| 5 | `if (document.querySelector('[aria-modal="true"]') && document.activeElement === document.body) return;` | K-1 ['the dialog'], K-1 ['a button in the dialog'], K-1 ['a button behind the dialog'], K-5 |

The campaign runs once, on the reviewed tree. Its baseline is TA (8 runs) and `Artifact.ad1074c`, and every row runs both. Record the base tree and the sha256 of AP.

## 7. Milestones

One Builder delegation, about 5 tool calls; stop and report at 15. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** Run `git diff --stat f09e0d1d6 origin/main --` over AP, IS, AC, WFR, BW, ES, `ui/e2e/ad1308s2-host.spec.ts` and the files of Run B. BF-1173's change in ES is expected and needs nothing. Any other hunk goes to the Architect. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of AP and TA as the blocks produce them.
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
4. **Runs the page of section 12 on the base.**
5. **Measures the base counts** and the `not wrapped in act` lines of each file of Run B, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B (7) | `Artifact.ad1074c`, `App.unload.bf1126`, `App.bf710`, `ApprovalsKeyboard.bf724`, `ShipNav.ad1308s2b`, `singleEntry.guard.ad1308`, `IntentSurface.commandPalette` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** For Run B I counted the lines that match `^\s*(it|test)(\.each)?\(`. An `.each` line counts once, so these are lower bounds, in the order of the table: 19, 1, 10, 19, 14, 4, 6. Record TA's act lines; more than 0 goes to the Architect, and so does a rise elsewhere. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 on the base; Run A | 8 run, 6 fail, 2 pass (section 4) |
| M2 | AP-1; Runs A and B | A 8; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the page and the existing spec on the candidate | exit 0; section 12's counts; 5 rows killed; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- Typing with no modal dialog, the rule for a space on a button, and the rule for a focused input or textarea.
- `triggerInput`, `pendingChar` and the command line.
- The markup, the key handling and the focus of every dialog.
- The files of BF-1171 (`SkillRequestPanel.tsx`) and BF-1173 (`CapabilityRequestCard.tsx`, its tests and ES).
- The vessel.

## 9. Follow-ups (not here)

By reading. **Closed by this change,** after the merge: F453 on #2034.

**New rows for #2034.** Each concerns a key that the global handler accepts: a printable key without Ctrl, Alt or Meta, that is not a space inside a button, with neither an `INPUT` nor a `TEXTAREA` focused (AP:56-61), and, once this change is in, with no element with `aria-modal="true"` in the document. A closed command line is what such a key opens (IS:184).

- **A letter typed in a list box or in the driven browser's stream also reaches the command line: a closed line opens with it and calls `focus()` on its field** (P3, ordinary reach, pre-existing). The handler counts only `INPUT` and `TEXTAREA` as places that take keys (AP:58-59). The page has 21 `<select` elements in 9 files, and `BrowserStreamPanel.tsx:144-177` forwards the key to the driven page while the handler takes it too. The code workstation's editor may be affected: Monaco 0.58.0 focuses a `div` where the browser supports edit contexts. That needs a measurement.
- **A letter that the handler accepts while the command line is open without the focus opens it again when it is closed** (P4, ordinary reach, pre-existing). The character stays stored while the line is active and is consumed when it is not (IS:184). It needs the focus outside every `INPUT` and `TEXTAREA`. This change ends it behind a modal dialog only.
- **Full-window layers that do not say they are modal** (P4, ordinary reach, pre-existing). A letter that the handler accepts still opens a closed command line behind them: `McpAppsPanel.tsx:64`, `McpServersPanel.tsx:544, 1071`, `WorkspacePanel.tsx:173`, `BrowserWorkstationPanel.tsx:60`, `WorkstationPanel.tsx:63`, `work/WorkBoard.tsx:876`, `WelcomeOverlay.tsx:28`. Each needs a decision whether it is modal.

**For the main lane (vessel):** none.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. While an element with `aria-modal="true"` is in the document, no key reaches `triggerInput`, whatever has the focus.
2. With no such element, the keys that reach `triggerInput` are the same set as on the base.
3. The new line only returns: it neither prevents the key's default action nor stops its propagation, so the dialogs hear the same keys.
4. The enumeration names every production element with a dialog role or `aria-modal`, and the state of each when closed.
5. Every test and browser spec that presses a printable key outside a field is in section 5, in its right state.
6. The `old` of section 6 occurs once in AP, and each `new` compiles under `strict`.
7. The comment, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1172, claimed on #2173 (`8217335047`). The Architect found no other use in the commit messages of all refs or in this tree on 2026-12-30. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope. Give the Chromium version and the samples of section 12 on both trees.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies in any order of merge and whether or not the entries of the batch before it or of the main lane are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1172 -- a printable key does not start the command line behind a modal dialog (<date>, #2034 F453)
- **The rule.** While an element with `aria-modal="true"` is in the document, the desktop's type-to-focus handler passes on no key, wherever the focus is. The attribute is the dialog's own statement that the page behind it is not available, so a new modal dialog that carries it is covered without a change here.
- **What it does not cover.** A layer that does not carry the attribute. A dialog with the role alone (the avatar window, the artifact drawer) is not modal, and typing beside it still opens the command line. Escape and Tab pressed on the page still do not reach the dialog. The wake word and hands-free speech still open the line.
- **What it asks of a modal dialog.** It must leave the document when it closes, as all three do today. One that is only hidden would keep typing from opening the command line. A modal dialog that covers only a part of the window has the same effect while it is shown.
- **Rejected.** Asking whether the key's target is inside a dialog (it misses the page), any dialog role (it silences typing beside windows that are not modal), and a flag in the store (every dialog would have to set it).
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1172 (<date>), #2034 -- a printable key does not start the command line behind a modal dialog.**`
  - The ledger reads a status word in the first 120 characters of a heading. Neither heading holds one, by reading; the orchestrator runs the word search on both before the commit.
  - It keeps the qualifications of the DECISIONS entry, and it says that only Chromium was measured.
  - Remaining: the three new rows of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: typing no longer opens the command line behind a modal dialog`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1172: a printable key does not start the command line behind a modal dialog (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1172 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - With the Approvals dialog shown, a letter opened the command line behind it. The line took the focus, so Escape no longer closed the dialog.
  - Now a letter opens nothing while a modal dialog is shown: Approvals, Start Work, or the confirmation of a browser session. The focus stays where it is.
  - What it does not change: with the focus on the page behind the dialog, Escape still does not close it. Layers that do not declare themselves modal are not covered. Speech still opens the line.
  - The measurement: the Chromium version, and the samples on the base and on the candidate. No other browser was measured.
- `npx tsc -b`, and the whole UI suite on the candidate: **619** files, **7,623** passed, 1 skipped on this tree. If the measured base differs from 618 files and 7,615 passed, add 1 file and 8 passed to it. With BF-1171 (1 file, 8 runs) also in the tree, that is 620 files and 7,631 passed.

**The existing spec,** on the candidate, in the tree's own `ui`, through the lane's capped runner, in every project of its configuration: `npx playwright test -c playwright.ad1308s2.config.ts --workers=1 -g "the Bridge stays beside a room"`. Expected: all pass. If a run fails, run the same project on the base. The same failure there is not this change: record it and go on. If the base passes, stop: it goes to the Architect.

**The page.** Lab files outside the repository, in `D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui`. ES is not edited.

| File | Made from | Changes |
|---|---|---|
| `e2e/bf1172-probe.spec.ts` | ES as it is on `f09e0d1d6`: its warm-up, isolation, fixtures, `openApp`, `openApprovals`, `sampleFocus` and teardown | the rows below in place of E1 to E7; no write is permitted; `openApprovals` waits for the dialog to be there and does not assert its focus (ES asserts it at its line 471, before a caller can record the first sample): the first sample, taken after two animation frames, records the focus, and the premise on the focus is judged from it |
| `playwright.bf1172probe.config.ts` | `ui/playwright.bf1064.config.ts` | its own spec, port, Vite configuration and output folder (`chromium-bf1172`); `PROBE_LABEL` and `PROBE_OUT` as in `playwright.bf1160probe.config.ts`; `channel: 'chromium'` when `PROBE_CHANNEL` is `chromium`, else no channel |
| `vite.bf1172probe.config.ts` | `ui/vite.bf1064.config.ts` | its own port |

- **Port 5268,** from `PROBOS_BF1172_PORT` with that default, in both configurations. No lab configuration named it on 2026-12-30, and BF-1171 takes 5267. Check before every run that nothing listens on it. If something does, set the variable to a free port that no lab configuration names, and note it.
- **Command,** in the lab's `ui`, through the lane's capped runner, with `PROBE_LABEL` ending in `base` or `cand`: `npx playwright test -c playwright.bf1172probe.config.ts --workers=1 --max-failures=0`. Every run has its own label.
- **The tree.** The lab's `src` and its `e2e/_helpers.ts` equal the tree under test by hash before each run. The record holds the sha256 of AP, IS, AC and the helper. A `cand` label needs `document.querySelector('[aria-modal="true"]')` in AP, and a `base` label needs it absent.
- **Type check.** As in section 7 of `prompts/bf-1157-the-request-cards-fields-and-buttons-keep-their-focus.md`, with this spec in the `include`: no message.
- **Records.** Each reading is written to the row's JSON before anything is asserted on it, the first sample included: the premise on the focus is judged from that sample, after it is on record. A product result that is missing is a failed verdict, not a failed premise, and it does not stop the later readings.

**A sample** holds:

- the focus: the element's `aria-label`, else its `placeholder`, else its `data-testid`, else the trimmed text of a button, else the tag name
- the command line: whether the field `Ask ProbOS...` is there, and its value
- if it is there, whether the element at the centre of the field (`elementFromPoint`) is inside the dialog, which means covered
- whether the dialog is there

**Every row** starts on a fresh page in a new context. It puts the focus in place, takes a sample, presses `x`, waits 300 ms and takes a sample. P-1 to P-3 then press Escape and take a third sample after two animation frames.

**Premises of every row, asserted first,** on the first sample: the command line is not there, the dialog is there (P-4: is not there), and the focus is the one the row names. If a premise fails, the row says nothing about the change.

| Row | Focus before `x` | Expected on the base | Expected on the candidate |
|---|---|---|---|
| P-1 | the dialog itself, as it opened (`approvals-center-panel`) | after `x`: the line is there with `x`, has the focus and is covered. After Escape: no line, the dialog is there, focus `BODY` | after `x`: no line, focus `approvals-center-panel`. After Escape: no dialog, focus on the Bridge's approval row |
| P-2 | `Approve`, by `focus()` | as P-1 | after `x`: no line, focus `Approve`. After Escape: as P-1 |
| P-3 | `BODY`, by `document.activeElement.blur()` | as P-1 | after `x`: no line, focus `BODY`. After Escape: the dialog is still there, focus `BODY` (Limits) |
| P-4 | the Bridge's approval row, after Escape has closed the dialog | after `x`: the line is there with `x` and has the focus | the same |

**The result table.** The first line that fits a run decides it. The base rows run before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a page error, a denied request, a label that does not fit the tree, or a premise other than the focus failed | the page is wrong. Repair it and run the row again |
| 2 | the premise on the focus failed | run that row on both trees with `PROBE_CHANNEL=chromium`, if the full Chromium is installed, and judge those runs from line 1. If it fails there too, or the full Chromium is not installed, stop: it goes to the Architect |
| 3 | on the base, any difference from the base column | stop. The premise goes back to the Architect |
| 4 | on the candidate, any difference from the candidate column | stop. The finding goes to the Architect. A second run does not replace it |
| 5 | the row reads as its column says | go on |

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel. Open the Approvals dialog from the Bridge, type a letter, and press Escape. The dialog closes and no command line is open. Type a letter again: the command line opens.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 5 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. Every row of the page ends on line 5 of section 12's result table, on both trees, and the existing spec passes or fails as on the base.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** BF-724 made the Approvals dialog modal; the change reads what it declares. BF-1157 (sections 1 and 9) found this row. AD-946's command palette uses the same `triggerInput` path and keeps working.

**External.**

- [MDN on `aria-modal`](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-modal): the attribute informs assistive technology and does not change what the page does, so the page's script must act on it. Adopted: AP-1 is that step.
- [Discourse](https://meta.discourse.org/t/application-level-keyboard-shortcuts-should-be-disabled-when-a-modal-is-open/69024): a request that application-wide shortcuts be off while a modal is shown. The same rule.
- [TanStack Hotkeys](https://tanstack.com/hotkeys/latest/docs/framework/vanilla/guides/accessibility): outer Escape hotkeys are skipped while a modal, a popover or an ARIA dialog is shown. Adapted: modal only, because this page has dialogs that are not modal.

**Blind spots that the row does not name**

- The dialog itself and its buttons have the same defect as the page (K-1, P-1, P-2).
- A letter pressed while the command line is already open comes back later (K-5).
- A modal dialog that covers a part of the window silences typing for the whole page (Limits).
- Considered, deferred: `inert` on the page behind a modal dialog. It would also take the focus and the pointer from the page, and it needs every dialog's place in the tree.

## 15. Verified Against Codebase (2026-12-30, tree `f09e0d1d6`)

Read in a tree whose `ui` differs from this one in nine camera and Mobile files only. This prompt names none of the nine.

| Claim | Line |
|---|---|
| the handler and its exceptions; the mounts of the command line and the dialog | AP:53-67, 131, 164 |
| the store's character and its two actions | ST:1998, 3126, 3128-3129 |
| the line opens, collapses on an outside press, and closes on Escape with a blur | IS:183-190, 211-236, 598-622 |
| the field's placeholder | IS:2336-2343 |
| the dialog takes the focus and gives it back to its opener | AC:101-112 |
| the dialog's keys, its return when closed, its attributes and its place | AC:114-148, 157, 163-169 |
| the other two modal dialogs and their Tab handling | WFR:1049-1054, 660-684; BW:901-912 |
| tests are type-checked with `strict`; `ui/e2e` is not | `ui/tsconfig.json:14, 21` |
| the command line's timers, which it does not cancel when it unmounts | IS:188, 202-206, 2342 |
| the App's six reads are relative strings, and each is caught where it is made | `useSettingsStore.ts:165-170, 192-198`; `AgentProfilePanel.tsx:180-183`; `CommercialOverlayBadge.tsx:28-34`; `hearingApi.ts:77, 153-163` through `crewScopeFetch.ts:24`; ST:2947-2950 through `resourceState.ts:109-113` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| three modal elements | `aria-modal` over `ui/src` | production: AC:164, WFR:1054, BW:902, each `"true"`; else two lines of `ApprovalsKeyboard.bf724.test.tsx` (9, 426) |
| 12 dialog roles | `role=("(alert)?dialog"\|\{[^}]*dialog)` over the `.tsx` of `ui/src` without tests (`\|` stands for the bar) | 12 lines in 10 files (section 5) |
| no native dialog | `<dialog`, `showModal` over `ui/src` | 0; 0 |
| no second handler of printable keys | `addEventListener('keydown'` over the production files of `ui/src`; `keyup`, `keypress`, `onkeydown =` listeners | 16 lines in 14 files, read one by one (section 5); 0 |
| one caller | `triggerInput` over the production files of `ui/src` | the call at AP:62; else ST's type and action |
| two suites mount App | `<App />` over `*.test.tsx` of `ui/src` | `Artifact.ad1074c`:394, `App.unload.bf1126`:64; a comment in `App.bf710`:34 |
| no browser spec names a modal dialog by its attribute | `aria-modal` over `ui/e2e` | 0 |
| the new rows are not filed on #2034 | `global key`, `triggerInput`, `pendingChar`, `command line`, `type-to-focus` over its comments | only F453 names the handler |
| the new names are free | `BF-1172`, `bf1172` over this tree; `git log --all --grep=BF-1172` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |
| no `Request` object reaches `fetch` | `new Request(` over `ui/src` without `*.test.*` and `__tests__` | 0 |
| every browser spec that sends a printable key, a space or typed text is in section 5 | `.press(`, `keyboard.press(`, `keyboard.type(`, `keyboard.insertText(`, `pressSequentially(` and `.type(` over `ui/e2e`; then the calls whose key is not Enter, Escape, Tab, Shift+Tab, an arrow, Home, End, PageUp, PageDown, Backspace, Delete or a chord | 197 lines in 29 of the 38 specs and none in a file that is not a spec; 31 lines with another key, 3 of them `backwards ? 'Shift+Tab' : 'Tab'`; the other 28 are in 13 specs, all in section 5 |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines, the mutation killers and every browser column are by reading. One exception, for revision 1c: the orchestrator ran the 8 cases once on the base with a logging copy of the double, to list the App's reads.

## Build notes

Built on 2026-12-30 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f186` on the branch `fix/bf-1172-a-printable-key-does-not-start-the-command-line-behind-a-modal-dialog-20261230`, cut from `d17bfdd29` (the merge of the HXI batch 4 as #2335, merged 2026-12-30 13:34:19Z; its `ui` tree is `29f217f4bc80997c77468ac7a3a8cb166fc94bae`), and merged, with the other items of batch 5 (BF-1171, BF-1172 and BF-1173), into the batch branch `fix/bf-1171-bf-1172-bf-1173-the-hxi-batch-5-20261230`, cut from `origin/main` `d17bfdd29b7cd4e2bd30196a2dd7b3228d4e9a19` (the merge of the HXI batch 4 as #2335, merged 2026-12-30 13:34:19Z; its `ui` tree is `29f217f4bc80997c77468ac7a3a8cb166fc94bae`) by three merge commits (`a80f7a3d7` for BF-1171, `6e266d360` for BF-1172 and `630513522` for BF-1173; the batch's `ui` tree is `a7156692f76f727d90be434b75484062dc2e5a63`, which differs from `29f217f4bc80` only by the seven `ui/` paths of the three items). One change for #2034 (F453): **BF-1172**: a printable key does not start the command line behind a modal dialog. UI and documents only; no new AD number. The number BF-1172 was claimed on #2173 (`8217335047`, with BF-1171 and BF-1173) and the main lane confirmed it as the HXI lane's (`8217440982`); the orchestrator enumerated the BF numbers again on 2026-12-30 at 15:53Z (`enum_bf_numbers.py --floor 1150`: the git subjects of all refs, the GitHub issue titles in all states, the `prompts/bf-*.md` of all work trees, the roadmap's Bug Tracker and the notes of #2173; the record is `bf-enum-b5-1559z.txt` in the lane's files): the highest number in use is BF-1175, and BF-1171 to BF-1173 stand in this batch's own commits and contracts, in no issue title and in no row of the roadmap's Bug Tracker. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1172-a-printable-key-does-not-start-the-command-line-behind-a-modal-dialog.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-30 and revised three times: revision 1 (the orchestrator) after contract review round 1 (five findings, R1 to R5: one P3 and four P4, all text: the tree predicates of the result table's rows 3 and 4, the lab copy of `openApprovals` that asserted the focus before the first sample could be recorded, the browser census that missed the specs typing with `pressSequentially`, the conditions that the follow-up rows had lost, and the 50 ms timer worded as a time of focus), revision 1b after round 2, a delta review (one P4 text finding: the follow-up rows' lead sentence said "no `aria-modal` element" where the handler tests for `aria-modal="true"`), and revision 1c after the first code review (two P3 findings on the unit file and one P4 gap in the browser census: see Review). It was committed before the code, as `b88030907` (revision 1b) and `675034c3f` (revision 1c). The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1172: a printable key does not start the command line behind a modal dialog.** On the desktop a `window` listener in `ui/src/App.tsx` passed every printable key without Ctrl, Alt or Meta to the command line, except a space pressed on a button and any key while an input or a textarea had the focus, also while the Approvals dialog or another modal dialog was shown. A letter typed there opened the command line behind the dialog, and the line took the focus: further letters went into it, and the first Escape closed the hidden line and not the dialog, so the dialog stayed and no further Escape reached it. Now the handler returns while an element with `aria-modal="true"` is in the document (one line and its two comment lines): the three modal dialogs of the page carry that attribute (the Approvals dialog, Start Work in the files rail and the browser session confirmation), and a layer that does not carry it (the avatar window, the artifact drawer, the lesson alert, the Bridge) still lets typing open the command line. The new line only returns: it neither prevents the key's default action nor stops its propagation, so the dialogs hear the same keys as before. Limits, as the contract states them: with the focus on the page behind a modal dialog, Escape and Tab still do not reach the dialog (F452 and F454); Start Work covers only the files rail and the browser session confirmation only its workstation, so while one of them is shown typing opens the command line nowhere; a layer that does not say `aria-modal="true"` is not covered; a modal dialog that is hidden but kept in the document would also stop typing from opening the line (none is today: all three leave the document when they close); the wake word and hands-free speech still open the line; and the page of the contract's section 12 measures only Chromium.
- **The files.** Production (1): `ui/src/App.tsx` (3 added lines: the guard and its two comment lines). Tests: 1 new file, `ui/src/__tests__/App.keys.bf1172.test.tsx` (TA, 153 lines, 8 runs, which mounts the real `App`, its key handler, the command line, the Approvals dialog and the stores, with the network doubled and the WebSocket hook, the canvas, the glass layer, the Bridge panel, the welcome overlay, the vision budget badge and the voice-activity hook replaced by stubs: seven `vi.mock` blocks); no existing test changes and none is retired. Two paths in all, 156 insertions and no deletion (the commit `d3c675672`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **Commits.** The contract `b88030907` and `675034c3f`; commit 1, the code, `d3c675672` (the two `ui/` paths).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied AP-1 and TA-1 for revision 1b (both files equal the block checker's `oracle-r1b`) and, after revision 1c, replaced TA by the checker's file for revision 1c. The orchestrator compared the hashes itself: `App.tsx` `BD9391B48200239157F52D0D1A9C6C9004AF9EF334B933F1BCDCA91FD812F4BC`, TA `A8AEA9BE360109FCA8E029F8C7AA7F6A5DD0C2DB3D421A892A62112BE7125E33` (7,161 bytes; the first TA was `AD01FE141512BD3C355C76B88799FF4745ABD8BAA789975F997043CEBDC4F63E`, 132 lines), and the commit is that tree. The block checker read revision 1c CLEAN (1 production block, 1 test block, 1 tracker block, 2 SEARCH/REPLACE pairs) with `f187` as its tree, because the scratch tree already held the untracked TA.
- **Not changed,** as the contract's section 8 lists: typing with no modal dialog, the rule for a space on a button and the rule for a focused input or textarea; `triggerInput`, `pendingChar` and the command line; the markup, the key handling and the focus of every dialog; the files of BF-1171 and BF-1173; and the vessel.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA; **B** = seven neighbouring files (`Artifact.ad1074c`, `App.unload.bf1126`, `App.bf710`, `ApprovalsKeyboard.bf724`, `ShipNav.ad1308s2b`, `singleEntry.guard.ad1308` and `IntentSurface.commandPalette`). **The base** is the tree of `d17bfdd29` (the detached work tree `speech-hxi-scratch5`, with the candidate's TA added there as an untracked file). The clock times of the table are the stamps of the guarded wrappers' ledgers (`tsc-guarded.csv` and `vitest-guarded.csv`), each written when its run ended, and the seconds and the tree's peaks are the ledgers' columns; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (`act-recount-b5.txt`; the runs' own files are in `capped-b5`, all in the lane's files).

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree, with the final TA (2026-12-30 14:46:51Z) | exit 0 (22.2 s, peak 1,550 MB) |
| Green on the candidate, with the final TA (14:42:54Z) | **A 8 passed**, 0 `not wrapped in act` lines; its stderr holds 8 headers: two import-time warnings of Three.js and, in six cases, the App's own console messages that its two queue reads failed (every request is answered with a 503 by design) (11.3 s, peak 630 MB) |
| The red table (the final TA over the base's code in the scratch tree, 14:43:13Z) | **A: 8 run, 6 failed and 2 passed**: K-1 four times, K-2 and K-5 fail, K-3 and K-4 pass as controls; exit 1 (11.4 s, peak 648 MB), as the contract says |
| B on the candidate (14:01:36Z) | **88 passed** (7 files; 41.4 s, peak 587 MB), 108 `not wrapped in act` lines of two existing files (105 in `IntentSurface.commandPalette` and 3 in `Artifact.ad1074c`) |
| B on the base (14:02:55Z) | **88 passed** (7 files; 38.6 s, peak 587 MB), each file's passed, failed and skipped counts and each file's act lines equal the candidate's (the same 108) |
| One check of the new network assertion (not a mutation row; 14:47:22Z): a scratch copy of TA with `'GET /api/config'` taken out of `READS`, in the candidate's tree, removed afterwards and the tree restored by hash | **8 failed of 8**, each with `expected [ 'GET /api/config' ] to deeply equal []` (11.6 s, peak 634 MB): the assertion works in every case |

The first TA (revision 1b) had also passed A on the candidate (14:00:38Z, 8 passed, 0 act lines) and failed 6 of 8 on the base (14:02:04Z); the code review then found that its network double accepted any request and that its teardown did not wait for the timers that the command line starts and never cancels (IS:188, 202 and 2342: 50, 100 and 150 ms), and the final TA lists the six reads that the mounted App makes in these cases (`GET /api/config`, `/api/config/avatars-enabled`, `/api/hearing/state`, `/api/system/extensions`, `/api/capability-requests/actionable` and `/api/skill-requests?status=pending`, each of them caught where it is made), notes any other request and fails the case on it after its cleanup, and waits 200 ms inside `act` for the three timers before it resets the stores. The six reads were first listed by running the 8 cases on the base with a logging copy of the double.

### Campaign of record

The mutation campaign is the 5 rows of the contract's section 6 over a baseline of 42 runs (TA 8 and `Artifact.ad1074c` 34; every row runs both files). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the work tree whose files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change in `App.tsx` that the cases its cell names are to kill. **The campaign of record ran on the final TA, 2026-12-30 14:43Z to 14:46Z (6 runs): the baseline passed 42 of 42; every one of the 5 rows failed the cases its cell names and no named case passed; there were 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 563 to 613 MB).** An earlier run of the campaign on the first TA (14:09Z to 14:11Z, a baseline of 42 of 42) also killed every row. The record is `campaign-bf1172c.json` in the lane's files; the base tree is `d17bfdd29` and the sha256 of `App.tsx` is the one above.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 8 runs and Artifact.ad1074c 34 runs | none (baseline) | none | 42 passed (42) | none |
| 1 | `ui/src/App.tsx` | K-1, K-2, K-5 | 6 failed, 36 passed (42) | **K-1**, **K-2**, **K-5** |
| 2 | `ui/src/App.tsx` | K-1 ['the page'], K-1 ['a button behind the dialog'], K-2 | 3 failed, 39 passed (42) | **K-1**, **K-2** |
| 3 | `ui/src/App.tsx` | K-4 | 1 failed, 41 passed (42) | **K-4** |
| 4 | `ui/src/App.tsx` | K-2 | 1 failed, 41 passed (42) | **K-2** |
| 5 | `ui/src/App.tsx` | K-1 ['the dialog'], K-1 ['a button in the dialog'], K-1 ['a button behind the dialog'], K-5 | 4 failed, 38 passed (42) | **K-1**, **K-5** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1171-bf-1172-bf-1173-the-hxi-batch-5-20261230` at `63051352270732cdb5247bd69beee26e85aba071` (its `ui` subtree `a7156692f76f727d90be434b75484062dc2e5a63`; against `origin/main` `d17bfdd29`, whose `ui` subtree is `29f217f4bc80997c77468ac7a3a8cb166fc94bae`, seven `ui/` paths differ). `npx tsc -b` there: exit 0 (19.4 s, peak 1,442 MB; the ledger `tsc-guarded.csv`, 16:34:14Z). The whole suite ran in three shards of one worker each through the orchestrator's runner, each after a read of the main lane's coordination issue: shard 1 at 15:13:59Z (the commit charge read at its start: 55.4%); shard 2 did not start after it, because the main lane had posted a pre-start note for its own gate, which went first, and shards 2 and 3 ran at 16:19:01Z and 16:26:50Z, after that gate's END note (commit charges 58.2% and 58%): **621 files, 7,642 passed and 1 skipped** (shard 1: 207 files and 2,392 passed, 459.8 s, peak 1,391 MB; shard 2: 207 files and 2,773 passed, 460.1 s, peak 1,251 MB; shard 3: 207 files and 2,477 passed and 1 skipped, 407.9 s, peak 1,479 MB). The base is that `ui` subtree `29f217f4bc80`, on which the whole-suite run of the previous batch measured **618 files, 7,615 passed and 1 skipped**; this batch adds 3 files and 27 runs (BF-1171 8 runs in its new file, BF-1172 8 and BF-1173 11; the four new browser tests are Playwright's and are not in this suite), and 618 + 3 and 7,615 + 27 are the measured 621 and 7,642. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page (the probe in Chromium 148.0.7778.96, 2026-12-30; port 5268; the project `w1440`, the full App at 1440 x 900; every request answered by the probe's own stubs, no write permitted; the lab's source made equal to each tree's by file count and SHA-1, and the lab's `e2e/_helpers.ts` the lab's own guarded copy, sha256 `54D890846A44ACD34FA82D40656D9E4153009B3F6563B5FF3F46CA65B9F00E28`, which differs from the tree's `51528F3524EE434DF1CF70911FD55B9308B3C2809F4DBCCA2C90565F77411EA7` by one `try`/`catch` around `Object.keys(localStorage)` in the isolation's init script).** The probe was written by a `general-purpose` agent on `claude-sonnet-5.5` from the contract's section 12, the browser spec `bf1064-pending-focus.spec.ts` and BF-1162's probe, and nothing was run by it; the orchestrator type-checked it (`npx tsc --noEmit -p tsconfig.bf1172-e2e.json`, a lab file; the first run, 14:48:51Z, showed two messages, TS2339 on `toEqual` of a generic `T` at lines 694 and 704, which the writer repaired with `expect<unknown>` and `expect.soft<unknown>`; the second run, 14:50:46Z, exit 0 with no message). The run went through the orchestrator's runner on the base first (scratch tree at `d17bfdd29`, 14:51:21Z to 14:51:38Z by the stamps of the run's files; 4 passed in 15.3 s by Playwright's own line, a tree peak of 2,267 MB) and then on the candidate (14:52:38Z to 14:52:56Z; 4 passed in 15.8 s, a peak of 2,389 MB): **all four rows passed on both trees, with no failed premise and no failed verdict, and no request was denied or escaped, no write was delivered and the page raised no error**; each row's record holds the sha256 of `App.tsx`, `IntentSurface.tsx`, `ApprovalsCenterPanel.tsx` and the helper, and the label agrees with the guard that the served `App.tsx` holds (the base's `App.tsx` `6860931F...`, the candidate's `BD9391B4...`).

| Row | The focus before `x` | On the base | On the candidate |
|---|---|---|---|
| P-1 | the dialog itself (`approvals-center-panel`) | after `x` the command line is there with `x`, has the focus and is covered by the dialog; after Escape there is no line, the dialog is still there and the focus is `BODY` | after `x` no line, the focus stays on the dialog; after Escape no dialog, and the focus is the Bridge's approval row |
| P-2 | `Approve` (by `focus()`) | as P-1 | after `x` no line, the focus stays on `Approve`; after Escape no dialog, the focus on the Bridge's approval row |
| P-3 | `BODY` | as P-1 | after `x` no line, the focus stays on `BODY`; after Escape the dialog is still there and the focus is `BODY` (a Limit) |
| P-4 | the Bridge's approval row, after Escape has closed the dialog | after `x` the line is there with `x` and has the focus | the same |

The contract's result table: line 5 on every row, on both trees: go on. Only Chromium was measured. The evidence is in the lane's files (`chromium-bf1172`, the labels `bf1172-r1-base` and `bf1172-r1-cand`).

**The existing spec `ad1308s2-host` ("the Bridge stays beside a room at 800 px and above, and closes below", which presses `>` with the focus on the page beside the open Bridge; `playwright.ad1308s2.config.ts`, all four projects w390, w768, w1440 and w1920).** Run in the work tree's own `ui` it failed 4 of 4 on the candidate (14:53:40Z to 14:57:00Z by the stamps of the run's files) and 4 of 4 on the base (14:57:22Z to 15:00:37Z), identically, in `openAppWithRoster` waiting for the store to connect: the `node_modules` of these work trees is a junction into another work tree, so Vite serves its files under `/@fs/D:/ProbOS-worktrees/speech-hxi-3b/...`, which the spec's isolation denies (the candidate's record names `GET /@fs/D:/ProbOS-worktrees/speech-hxi-3b/ui/node_modules/vite/dist/client/env.mjs`); that is not this change (the contract's rule: the same failure on the base is recorded and the run goes on). Run in the Playwright lab (the lab has its own `node_modules`; its `src`, `e2e` and configuration synchronised from the candidate's tree, `e2e/_helpers.ts` therefore the tree's), **4 passed of 4** on the candidate (15:02:26Z to 15:02:53Z by the stamps of the run's files; Playwright's own line is `4 passed (25.5s)`): the printable key beside a Bridge that is not modal still opens the command line.

### Review

- **Contract:** round 1 NOT READY (five findings, one P3 and four P4, all text; repaired), round 2 (a delta review by the same reviewer) NOT READY (one P4 text finding; repaired); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run.
- **Code, round 1** (a read-only `Diff Reviewer` on `gpt-6.1-sol`; nothing was run) **NOT READY, three findings**: F1 (P3, ordinary reach): the unit file answered every request with a 503 and had no list of the requests that it expected and no assertion on an unexpected one; F2 (P3, ordinary reach): its teardown unmounted and flushed an empty `act` but did not wait for the command line's timers (IS:188 and 202 and, found by the Architect when it drafted the repair, IS:2342); F3 (P4): the contract's browser census left out `crew-session-live-refresh.spec.ts`, which presses Space on a focused button (line 252), which the handler passes on (AP:56). The orchestrator verified each. The repair is revision 1c of the contract: the Architect (Opus 5.6; the consult ran 14:27:33Z to 14:29:46Z) drafted TA's list of the six reads, its assertion at the end of `afterEach` and its 200 ms wait, and found the third timer; the orchestrator added the spec to the census and an enumeration to the contract's table of verified claims (197 lines that send keys in 29 of the 38 browser specs; 31 with a key that is not a named key, 3 of them `backwards ? 'Shift+Tab' : 'Tab'`; the other 28 in 13 specs, all in the census). **Code, round 2** (a delta review, the same reviewer): **READY, no finding, `Size findings` 0.** It also found that the repository has a generic reader of test files as text, `scripts/wave-close-precheck.ps1:178-182`, and that the seven mock blocks that it extracts from TA are unchanged.
- **The page probe** (lab files outside the repository, not committed) was not given a review of its own: the orchestrator type-checked it as above and read each row's record against the contract's result table; the staged diff of the code review did not include it.
- **Follow-ups** (by reading, to be filed on #2034 after the merge): the three rows of the contract's section 9, each of which concerns a key that the global handler accepts (a printable key without Ctrl, Alt or Meta that is not a space inside a button, with neither an `INPUT` nor a `TEXTAREA` focused and, once this change is in, with no element with `aria-modal="true"` in the document): a letter typed in a list box or in the driven browser's stream also reaches the command line (P3, ordinary reach, pre-existing); a letter that the handler accepts while the command line is open without the focus opens it again when it is closed (P4, ordinary reach, pre-existing); and full-window layers that do not say they are modal (P4, ordinary reach, pre-existing: `McpAppsPanel.tsx:64`, `McpServersPanel.tsx:544, 1071`, `WorkspacePanel.tsx:173`, `BrowserWorkstationPanel.tsx:60`, `WorkstationPanel.tsx:63`, `work/WorkBoard.tsx:876`, `WelcomeOverlay.tsx:28`).
