# BF-1163 -- the mobile shell's FULL HXI button loads the full HXI

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-29
**Revised by:** the orchestrator, 2026-12-29 (revision 0b: the mutation table of section 6 names its file in a column, the form that the block checker reads; no other change)
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-29 (revision 1: the eight findings of contract review round 1; no change of code, test or mutation row)
**Revised by:** the orchestrator, 2026-12-29 (revision 1b: the Captain's check says "in a browser tab" where it names the way back, as the pull request text does; no other change)
**Revised by:** the orchestrator, 2026-12-29 (revision 1c: the two findings of contract review round 2: the condition for keeping run 2 as the base run, and the census's absolute sentence with the routes it missed; text only, no change of code, test or mutation row)

**Status:** revision 1c, after contract review round 2; the review of the repair is open
**Issue:** #2034 (row BS-1). It stays open.
**Depends on:** the batch of BF-1154, BF-1155 and BF-1156 (merged as #2309; main at `c517d984d` has this tree). BF-1157, BF-1160, BF-1161 and BF-1162 may merge before or after it.
**Tests:** one unit case is repaired and becomes 2 runs (+1 run, no new file); one browser test is added (CI runs no `ui/e2e` spec, so the orchestrator runs it by hand, section 7).
**Tree of every anchor:** `09dbb6e33a17bd66fcf8370050309f379abf4d60`, `HEAD:ui` = `752656cc3526e19e2a997d749846a3fd0e60062a`. Line numbers are those of this tree.

## 0. Scope

On a phone, a tap on FULL HXI loads the full HXI. UI only.

**Short names:** **MB** `ui/src/MobileShell.tsx`; **MT** `ui/src/__tests__/MobileShell.test.tsx`; **ES** `ui/e2e/mobile-shell.spec.ts`; **CA** `ui/src/CompactApp.tsx`; **ER** `ui/src/entryRoute.ts`.

| Blocks | Runs of MT | New cases on the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| MB-1, MT-1 to MT-3, ES-1 | 31 before, 32 after (calculated) | 2 fail | 1 to 5 | 614 files, 7,580 passed |

The suite figure is this tree's 614 files and 7,579 passed, plus 1 run. It is without BF-1157, BF-1160, BF-1161 and BF-1162. The orchestrator measures the base again.

## 1. Problem

| Premise | Evidence |
|---|---|
| The button sets the hash to `desktop` and calls `location.replace` | MB:35-39, 231 |
| An address that has a fragment and differs only there is the same document to a browser, so nothing is loaded | measured, below |
| The shell is chosen once, when the page loads | `ui/src/main.tsx:32` |
| The one listener for a changed hash reads crew and room links. It finds none in `#desktop` | `ui/src/navigation/roomUrl.ts:183`; `conversationShell.ts:123-152` |
| At a load, `#desktop` gives the full HXI, also on a phone | ER:14; `entryRoute.test.ts:45` |
| Compact's button removes its fragment, and that is a load | CA:52-54 |
| The design was a reload from the start (AD-708b): "sets the `#desktop` hash and reloads" | `DECISIONS.md:6627` |
| The unit case asserts only that `replace` was called | MT:81-99 |

**Measured** on the base in Chromium 148.0.7778.96 (`fullhxi-run1-base`). On Mobile at 390 x 844, a real tap gave no document load in 7 s, one `hashchange`, and Mobile still mounted. In Compact, a click gave one load, and Compact was gone. Run 2 (`fullhxi-run2-base`), which also reads the launcher, gave the same: on Mobile no load and an unchanged history length, and after the control reload the full HXI stood at 390 x 844.

**Reach.** Ordinary: any phone or small tablet with a coarse pointer and at most 768 px of width.

## 2. Solution

### Rules

1. A tap on FULL HXI loads the page once, at the same address with `#desktop` as its whole fragment.
2. The path and the query stay. The query can hold the crew-scope `token`.
3. The press adds no entry to the browser's history. Back follows the history that was there before: an earlier entry can still be an address of the HXI, or there is none.

**What the Captain sees.** The page goes blank for a moment and the full HXI comes. If this browser has never shown the full HXI, its welcome card is on top; "Got it" closes it. The time on a real phone was not measured.

### What a load keeps and loses

| Kept | Lost |
|---|---|
| the path and the query | unsent text and attachments (`composerDrafts`, in memory only: `useStore.ts:2000`) |
| the preferences in `localStorage` | which conversation was open, and whether the mesh was shown (MB:92, 113) |
| what the vessel holds: threads, stored messages, a call that is live on its thread | running camera, screen and microphone streams, which end with the page |

### Limits

- The losses above are those of any load, and Compact's button has them too. Until now this button did nothing, so on Mobile they are new.
- A crew or room link in Mobile's address is dropped, as the code already intends. Mobile never clears such a link, so it can name a conversation that he has left.
- In the page there is no way back from the full HXI to Mobile (section 9).
- Chromium only. Safari on an iPhone was not measured.

### Rejected

- **An address with a new query key.** It loads by itself, but the key stays in the address and has to be kept apart from `token`.
- **An entry that swaps the shells without a load.** `main.tsx` would have to unmount one shell and mount the other in one document, with its socket, its approval polling and its claim on the open thread. That is a new lifecycle to save one page load.
- **`assign` for `replace`.** Back would first go to Mobile's address and still show the full HXI.
- **`history.replaceState` for `replace`.** It works too, but the present line already does this half.
- **Asking before unsent text is lost.** Compact does not ask either (section 9).
- **A higher button.** It is 22 px high. This change does not touch its style.

## 3. The change

Blocks are applied in order. Each SEARCH occurs once in its file at the time it is applied.

**MB-1.** `ui/src/MobileShell.tsx`:

```
<<<<<<< SEARCH
/** Escape hatch / kill-switch: force the full desktop HXI via the `#desktop`
 *  hash + reload. Mirrors CompactApp's browser fallback, NO Electron bridge. */
function switchToFullHxi(): void {
  const url = new URL(window.location.href);
  url.hash = 'desktop';
  window.location.replace(url.toString());
}
=======
/** Escape hatch / kill-switch: force the full desktop HXI via the `#desktop`
 *  hash + reload, NO Electron bridge. BF-1163: an address that has a fragment and differs only there is the same page to a
 *  browser, so `replace` loads nothing here and the reload does. CompactApp removes its fragment, which is a load by itself. */
function switchToFullHxi(): void {
  const url = new URL(window.location.href);
  url.hash = 'desktop';
  window.location.replace(url.toString());
  window.location.reload();
}
>>>>>>> REPLACE
```

BF-1161 changes MB at line 14 (an import) and at line 238 (one element before the body). Neither text holds a line of this SEARCH, nor the reverse, so the blocks apply in either order.

## 4. Tests

**MT-1.** `ui/src/__tests__/MobileShell.test.tsx`, the import:

```
<<<<<<< SEARCH
import type { Agent } from '../store/types';
=======
import type { Agent } from '../store/types';
import { resolveEntryTarget } from '../entryRoute';
>>>>>>> REPLACE
```

**MT-2.** The model of the address:

```
<<<<<<< SEARCH
describe('AD-708b MobileShell', () => {
=======
/** BF-1163: jsdom cannot navigate, so this address follows the browser's rules, as measured in Chromium. A `replace` to an
 * address that has a fragment and differs only there loads nothing; one that removes the fragment, or changes more, loads;
 * `reload` loads. `loads` holds the address of each load. There is no `assign`: the button must not add an entry to the
 * history. */
function pageAddress(start: string) {
  let now = new URL(start);
  const loads: string[] = [];
  const location = {
    get href() { return now.href; },
    get origin() { return now.origin; },
    get pathname() { return now.pathname; },
    get search() { return now.search; },
    get hash() { return now.hash; },
    replace(to: string): void {
      const next = new URL(to, now);
      const sameDocument = next.href.includes('#') && next.href.split('#')[0] === now.href.split('#')[0];
      now = next;
      if (!sameDocument) loads.push(now.href);
    },
    reload(): void { loads.push(now.href); },
  };
  return { loads, location };
}

describe('AD-708b MobileShell', () => {
>>>>>>> REPLACE
```

**MT-3.** The case. The old one asserted the call that loads nothing:

```
<<<<<<< SEARCH
  it('the FULL HXI button forces the #desktop escape hatch', () => {
    useStore.setState({
      agents: new Map([['yeo-id', { id: 'yeo-id', callsign: 'Yeo' } as any]]),
    });
    const replace = vi.fn();
    const originalLocation = window.location;
    Object.defineProperty(window, 'location', {
      configurable: true,
      value: { href: 'http://localhost/', hash: '', replace },
    });
    try {
      render(<MobileShell />);
      fireEvent.click(screen.getByText('FULL HXI'));
      expect(replace).toHaveBeenCalledTimes(1);
      expect(String(replace.mock.calls[0][0])).toContain('#desktop');
    } finally {
=======
  // BF-1163: this case asserted only that `replace` was called, and in a browser that call loaded nothing.
  it.each([
    ['a plain address', 'http://localhost/', 'http://localhost/#desktop'],
    ['a query and a view', 'http://localhost/?token=t#view=agents', 'http://localhost/?token=t#desktop'],
  ])('F-1 [%s] FULL HXI loads the page once, at the address of the full HXI', (_name, start, expected) => {
    useStore.setState({
      agents: new Map([['yeo-id', { id: 'yeo-id', callsign: 'Yeo' } as any]]),
    });
    const page = pageAddress(start);
    const originalLocation = window.location;
    Object.defineProperty(window, 'location', { configurable: true, value: page.location });
    try {
      render(<MobileShell />);
      expect(resolveEntryTarget(window.location.hash, true), 'premise: a phone gets Mobile here').toBe('mobile');
      fireEvent.click(screen.getByRole('button', { name: 'FULL HXI' }));
      expect(page.loads).toEqual([expected]);
      expect(resolveEntryTarget(new URL(page.loads[0]).hash, true)).toBe('desktop');
    } finally {
>>>>>>> REPLACE
```

**ES-1.** `ui/e2e/mobile-shell.spec.ts`, one more test:

```
<<<<<<< SEARCH
    await page.goto('/#desktop');
    await page.waitForFunction(() => Boolean((window as unknown as { __store?: unknown }).__store));
    await expect(page.getByTestId('mobile-shell')).toHaveCount(0);
  });
=======
    await page.goto('/#desktop');
    await page.waitForFunction(() => Boolean((window as unknown as { __store?: unknown }).__store));
    await expect(page.getByTestId('mobile-shell')).toHaveCount(0);
  });

  // BF-1163: the unit case models the address, because jsdom cannot navigate. Here a browser presses the button.
  test('a tap on FULL HXI loads the full HXI', async ({ page }) => {
    await mockChatApi(page, {});
    await gotoApp(page);
    await expect(page.getByTestId('mobile-shell')).toBeVisible();
    await page.getByRole('button', { name: 'FULL HXI' }).tap();
    // Only the full HXI has the Bridge's launcher.
    await expect(page.locator('#bridge-launcher')).toHaveCount(1, { timeout: 20_000 });
    await expect(page.getByTestId('mobile-shell')).toHaveCount(0);
    await expect(page).toHaveURL(/\/#desktop$/);
  });
>>>>>>> REPLACE
```

| Case | Shows | On the base |
|---|---|---|
| F-1 [a plain address] | rule 1, and that the entry reads that address as the full HXI | fails: `loads` is empty |
| F-1 [a query and a view] | rule 2, and that the old fragment goes | fails: `loads` is empty |
| ES, a tap on FULL HXI | the real load, with a real tap | expected to fail at the launcher after 20 s |

The model is only as good as its two rules. Section 12 measures them again on both sides: FH-1 on the base for the fragment, FH-2 for the removed one.

## 5. Enumeration

Searches over all of `ui/src` (614 test files), `ui/e2e` (38 specs) and `ui/public`. In the page's own code only the two buttons change the shell: nothing else calls `location.replace`, `location.assign` or `location.reload`. A link that content shows navigates the page as any link does (the rows for frames and for a document's body below). "Production" is `ui/src` without the files named `*.test.ts(x)`; a match in a helper under `__tests__` is named in its row. No row of this table needs an edit beyond sections 3 and 4.

| Term | Production | Unit tests | `ui/e2e` |
|---|---|---|---|
| `location.replace` | 2 lines: CA:54, MB:38 | 0 | 0 |
| `location.assign`, `location.reload` | 0 | 0 | 0 |
| `location.href` | 2: CA:52, MB:36 | 5 lines in 5 files, none about a shell | 3 lines, all inside request stubs |
| an assignment to `.hash` | 2: CA:53, MB:37 | fakes of the link readers | 5 lines, all links in the full HXI |
| a `hashchange` listener on the page | 1: `roomUrl.ts:183` | -- | 0 |
| `history.replaceState` | 1: `roomUrl.ts:131`, the address of the open room; no load. A second match, `components/wardroom/__tests__/wardRoomNetwork.ts:208`, is a test helper | 91 lines in 31 files named `*.test.ts(x)`; each sets a test's address | 4 lines in 3 specs, the same |
| `history.pushState`, `back`, `forward`, `go`; `popstate` | 0 | 2 spies on `pushState` | 0 |
| `window.open` | 2: `components/CloudPicker.tsx:123`, `components/mcp/McpServersPanel.tsx:966`; a sign-in in its own window | stubs in 2 files | 0 |
| `target="_blank"` | 4 links: `BridgeFaults.tsx:28`, `InputsList.tsx:107`, `McpServersPanel.tsx:1193`, `AgentMarkdown.tsx:57`; a new tab | -- | -- |
| an assignment to a link's `.href` | 2 downloads: `ArtifactViewer.tsx:130`, `CodeWorkstation.tsx:219` | -- | -- |
| `<form` | 4; each submit handler calls `preventDefault` | -- | -- |
| a frame: `<iframe` | 3: `ArtifactViewer.tsx:193` (a PDF's object URL, no `sandbox`), `McpAppFrame.tsx:46` (`sandbox` is `allow-scripts`, and `allow-same-origin` is added when the app is not external) and `workstation/BrowserWorkstation.tsx:941` (`allow-scripts allow-same-origin allow-forms allow-popups`); the two sandboxes lack `allow-top-navigation`; each frame navigates itself | -- | -- |
| the body of a converted document: `dangerouslySetInnerHTML` | 1: `ArtifactViewer.tsx:208`, a DOCX as HTML (`mammoth` at `:88`, then `DOMPurify.sanitize` with its defaults at `:90`: `href` stays and `target` goes, so a hyperlink in the document navigates the page as any link does; `mammoth` writes `#`-links for the document's own anchors, `document-to-html.js:377`) | -- | -- |
| a call of `navigate(` | 8 (its definition: `navigation/navigate.ts:5`); it opens a room or the Ward Room through the store; no load | -- | -- |
| `.goto(`, `page.reload(` | -- | -- | 65 lines in 30 files, and 10 lines in 7 specs: the test's own navigation |
| the service worker, `ui/public/sw.js` | `client.navigate` (`:122`) and `clients.openWindow` (`:128`), both on a tap on a notification only | -- | -- |
| `FULL HXI` | 2 buttons: CA:225, MB:235 | 6 lines in 4 files | 9 lines in 1 spec |
| `resolveEntryTarget` | its definition; `main.tsx:8, 32` | 5 files, all on the pure function | 0 |
| a call of `isPadDevice` | `main.tsx:32`; `usePadDevice.ts:53, 59` | `usePadDevice`, `entryRoute` and `shellJourney` tests | 0 |

**What each consumer becomes**

| Consumer | State | Edit |
|---|---|---|
| MT:81-99, the one unit case that presses the button | -- | MT-3 |
| MT:67 | the button at rest | none |
| `MobileShell.conversation.ad1308s3b.test.tsx:846` | the button's style at rest | none |
| `CompactApp.camera.bf1153.test.tsx:96`, `CompactApp.hearing.test.tsx:193` | Compact's button at rest | none |
| `ad1308s3b-shells.spec.ts:283-307, 317, 522-532` | the button's box at rest; it is not pressed | none |
| `conversation-viewport`, `consulted-evidence`, `live-tool-progress` | open Mobile; none names the button | none |
| ES:15-21 | loads `/#desktop` directly | none; ES-1 stands after it |

So `mobile-shell` is the only browser spec that this change can affect. BF-1161's new unit file reads the button at rest only.

## 6. Mutation table

5 rows, all in MB. Each `old` occurs once in MB on the final tree. "(none)" removes it. Killers are by reading; others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | MB | `window.location.reload();` | (none) | F-1, both runs: no load |
| 2 | MB | `window.location.replace(url.toString());` | (none) | F-1, both runs: a load at the old address |
| 3 | MB | `window.location.replace(url.toString());` | `window.location.assign(url.toString());` | F-1, both runs: the model has no `assign`, so no load |
| 4 | MB | `url.hash = 'desktop';` | `url.hash = '';` | F-1, both runs: two loads, or the wrong address |
| 5 | MB | `new URL(window.location.href)` | `new URL(window.location.origin)` | F-1 [a query and a view] |

The campaign runs once, on the reviewed tree. Its baseline is MT with 32 runs, and every row runs MT. Record the base tree and the sha256 of MB and MT.

## 7. Milestones

One Builder delegation, about 6 tool calls; stop and report at 15. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Everything that starts a browser, a compiler or tests waits until the host is free: no gate of either lane runs, and the other lane has not asked for a quiet host.

**Before M1,** the orchestrator:

1. **Re-anchors.** `git diff --stat 09dbb6e33 origin/main --` over MB, MT, ES, CA, ER, `main.tsx` and `roomUrl.ts`. Only BF-1161's change of MB is expected. Run the block checker; every SEARCH once: go on. Anything else goes to the Architect. Repeat the searches of section 5.
2. **Takes run 2 as the base run of FH-1 and FH-2** (section 12), while the base's `HEAD:ui` is still `752656cc3526e19e2a997d749846a3fd0e60062a`, the tree that run 2 measured, and the probe and its setup are run 2's, with change 5 added for the candidate's run; on any other `ui/` tree it runs both again on the new base, because the readings depend on `main.tsx`, the device gate (`usePadDevice.ts`), `App.tsx` and the launcher, and a change anywhere under `ui/` can reach them. It runs `npx playwright test e2e/mobile-shell.spec.ts --workers=1` on the base (the default configuration; port 5173 must be free, because it reuses a server that runs there).
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b`, the red table (M1), the green table (M2) and `npx playwright test e2e/mobile-shell.spec.ts --list`, which must name 3 tests.
4. **Measures** MT's runs and its `not wrapped in act` lines on the base, and the whole suite's base.

| Step | Do | Oracle |
|---|---|---|
| M1 | MT-1 to MT-3 on the base; run MT | 32 run, 2 fail (F-1, both at `page.loads`), 30 pass |
| M2 | MB-1, ES-1; run MT | 32 pass; no more act lines than on the base |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, `mobile-shell` and section 12's page on the candidate | exit 0; section 12's counts; 5 rows killed; the tables below and in section 12 |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

The unit runs are guarded: one worker, the lane's memory cap and time limit. The count of 31 runs on the base is calculated: 27 declarations, 4 of them `.each` with two values. If the measured base differs, add 1 to it. If a case is red or green against this table, stop and report the first failing assertion.

**`mobile-shell` on the candidate**

| | Result | Then |
|---|---|---|
| 1 | an old test fails as it did on the base | it counts as not run; the Build notes name it |
| 2 | an old test passes on the base and fails here | stop; the Architect |
| 3 | the new test fails and FH-1 reads as its column says | the spec is wrong: report the first failing line to the Architect |
| 4 | the new test fails and FH-1 fails too | FH-1's table decides |
| 5 | 3 pass | go on |

## 8. What does not change

- Compact's `switchToFull` and its Electron bridge.
- The order in which ER reads the hash, the readers of crew and room links, and which device gets Mobile.
- The button's text, place, size and title. It has no test id and gets none.
- BF-1161's strip, and everything else in Mobile.
- The vessel.

## 9. Follow-ups (not here)

All by reading. Search for duplicates before filing.

**Closed by this change,** after the merge: row BS-1 on #2034, if it was filed there.

**New rows for #2034:**

- **On a phone, the full HXI has no way back to Mobile** (P3, ordinary reach once this change is in). The full HXI's own controls and its address sync keep the `desktop` key: the sync writes back every segment that is not a room's (`roomUrl.ts:68-80, 128-132`). In a browser tab he deletes `#desktop` from the address. The installed app asks for a window without an address bar (`manifest.webmanifest:7`). Its manifest recommends `/` as the start (`:5`), and a fresh navigation there follows the device gate (`usePadDevice.ts:43`). Whether opening the app again navigates or resumes was not measured.
- **FULL HXI drops unsent text and attachments without a word** (P4, ordinary reach; Mobile and Compact). `composerDrafts` lives in memory only.

The button's 22 px height gets no row, unless a later pass measures a real miss.

**For the main lane (vessel):** none.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. One press on Mobile gives exactly one document load, at the present path and query with `#desktop`.
2. The address already holds `#desktop` when the reload is asked for.
3. The model in MT-2 follows the browser's rules for the three kinds of navigation that it names, and the case fails without the reload.
4. Section 5 names every place that changes the page's address or answers a change of it to choose a shell.
5. The table of what a load keeps and loses is true, and the pull request's text says the losses.
6. Compact and the full HXI behave as before.
7. Each `old` of section 6 occurs once in MB, and each `new` compiles under `strict`.
8. The comments and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1163, claimed on #2173 (`8196738422`). The Architect found no other use in the tree or in the commit subjects of all refs on 2026-12-29. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree.
- **Order of merge.** BF-1161's DECISIONS block uses the same SEARCH, a heading that occurs once and that both blocks keep. Both apply in either order, after `origin/main` is merged (M3). PROGRESS gets its entry at the top in the same way. The ledger pair is generated again after that merge, never merged by hand.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1163 -- the mobile shell's FULL HXI button loads the full HXI (<date>, #2034)
- **The rule.** The button sets the address to `#desktop` and then loads the page. A browser does not load an address that has a fragment and differs only there, and the shell is chosen once, at the load. AD-708b had decided this reload; the code never did it. Compact's button removes its fragment, and that is a load by itself.
- **What a load costs.** Unsent text and attachments, the open conversation and running camera, screen and microphone streams go, as with Compact's button. A live call stays live on its thread. The path, the query and the preferences stay.
- **Tests.** jsdom cannot navigate, so the unit case uses an address that follows the browser's rules. The load itself is shown in Chromium only.
- **Rejected.** An address with a new query key, an entry that swaps the shells without a load, and a second entry in the browser's history.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers.
  - Heading: `**BF-1163 (<date>), #2034 -- the mobile shell's FULL HXI button loads the full HXI.**`
  - It names the losses of a load (unsent text and attachments, the open conversation, running camera, screen and microphone streams), and that only Chromium was measured. Remaining: the two rows of section 9.
  - Neither heading holds a word that the ledger reads as a status (`scripts/gen_ad_ledger.py:137-150`), by reading.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request, one gate, anchored on #2034. Title: `HXI: on a phone, the FULL HXI button loads the full HXI`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1163: the mobile shell's FULL HXI button loads the full HXI (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1163 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then reload the page on the phone). No vessel restart.
  - Before, a tap on FULL HXI changed the address and nothing else. Now the page loads and the full HXI comes.
  - The load drops unsent text and attachments, the open conversation and running camera, screen and microphone streams, as Compact's button does. A live call stays live on its thread.
  - The page has no way back to the mobile view. In a browser tab, delete `#desktop` from the address. What the installed app does when it is opened again was not measured.
  - The measurement: the Chromium version, and the loads after the press on the base and on the candidate. Only Chromium was measured, not Safari and not a real phone.
- `npx tsc -b`, and the whole UI suite on the candidate: **614 files, 7,580 passed, 1 skipped** on this tree. If the measured base differs, add 1 passed to it and no file.

**The page.** The lab's `fullhxi-probe.spec.ts` with its two configurations (port 5259), outside the repository. Changes 1 to 4 are in it, and run 2 on the base has them. Before the candidate's run, make change 5 and no more:

1. `Reading` and `read()` also hold `bridgeLauncher`, the number of `#bridge-launcher` elements, and `historyLength`, which is `history.length`.
2. `fullHxi` also asks for `bridgeLauncher === 1`. That element is in the full HXI only, so a blank page cannot pass for it.
3. After the press, the wait before `afterPress` is 3 s and no longer 1 s, so that a second load is seen.
4. The verdict also holds `loadsAfterPress` and `historyLengthUnchanged` (before the press against after it).
5. `mounted()` returns `true` or `false` and no longer throws when its time is over. It waits at most 30 s for the store and for a child of `#root`, and it replaces the separate waits for the store after the press and after the control reload. The verdict also holds `mountedAfterPress` (`null` if no load followed the press) and `mountedAfterReload`. So a page that loads and mounts nothing is a result, not a timeout.

| Row | Expected on the base | Expected on the candidate |
|---|---|---|
| FH-1 @m390, a real tap in Mobile | 0 loads; the marker survives; Mobile still mounted; `#desktop`; after the control reload the full HXI | 1 load; the marker is lost; the full HXI, no Mobile; `#desktop`; `historyLengthUnchanged` is true. After the control reload still the full HXI: a coarse pointer does not route back |
| FH-2 @c1280, a click in Compact | 1 load; the full HXI; the hash empty | as on the base |

Both columns also ask that every page that loaded has mounted: `mountedAfterReload` is `true`, and `mountedAfterPress` is `true` where the press loads. Run 2 has no such fields; its readings show a child of `#root` each time.

Record without judging: the list of navigations (two for FH-1 on the candidate, by reading), `testIds`, `canvases`, `elapsedMs`. Denied requests are normal in this page: run 1 had 13 on Mobile.

**The result table.** The first line that fits a run decides it. The orchestrator reads it; "stop" means that the Architect decides.

| | Result | Then |
|---|---|---|
| 1 | the run ends before its verdict, the control reload is not counted as a load, or `browserErrors` is not empty. Not when `mountedAfterPress` or `mountedAfterReload` is `false`: that is the product's answer, so read on | the page is wrong. Repair it and run the row again |
| 2 | the base: after the control reload no full HXI, or `mountedAfterReload` is `false` | stop. The full HXI does not mount at 390 px, and this repair would lead there |
| 3 | another result on the base differs from its column | stop |
| 4 | the candidate, FH-1: 0 loads, or the marker survives | stop. The reload does not happen after the change of the fragment |
| 5 | the candidate, FH-1: 2 loads or more | run it once more on the warm server, because Vite can reload a page by itself, and record both runs. Judge the second run by its whole column and by this table from line 1. Again 2 loads or more: stop |
| 6 | the candidate, FH-1: 1 load, but `mountedAfterPress` is not `true`, Mobile is mounted, or there is no full HXI | stop |
| 7 | the candidate: any other difference from a column | stop |
| 8 | every row reads as its column says | go on |

**The Captain,** optional, after rebuilding `ui/dist`; not measured on a real phone. Open the HXI on the phone and tap FULL HXI: the page loads and the ship's canvas with the BRIDGE button comes. To return, in a browser tab, delete `#desktop` from the address.

## 13. Acceptance criteria

1. The unit cases of section 4 behave as its table says, on the base and on the candidate. The browser test is judged by section 7's table.
2. All 5 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. The page ends on "go on" in section 12's result table.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** AD-708b decided the reload (`DECISIONS.md:6627`), and its test asserted the call (`:6629`). `ad1308s3d-rooms.spec.ts:391-392` had already measured that a changed fragment is the same document.

**External.** The [HTML navigation algorithm](https://html.spec.whatwg.org/multipage/browsing-the-web.html#navigate) takes the same-document path when only a fragment that is not null differs, as BF-1161's contract review cites it. [`location.reload()`](https://developer.mozilla.org/en-US/docs/Web/API/Location/reload) reloads the current address, as the Refresh button does. A manifest's [`start_url`](https://www.w3.org/TR/appmanifest/#start_url-member) is "purely advisory".

**Blind spots that the row does not name**

- With the repair, a press costs what a load costs. Before, it cost nothing because it did nothing.
- The query can hold a token, so a repair that builds a new address could lose it. F-1's second run guards that.
- The full HXI on a phone has no way back.
- Run 1 of the probe could not tell a blank page from the full HXI. Change 2 of section 12 closes that.
- Considered, deferred: carrying the open conversation into the full HXI.

## 15. Verified Against Codebase (2026-12-29, tree `09dbb6e33`)

| Claim | Line |
|---|---|
| the function and its button | MB:33-39, 231-236 |
| the entry is chosen at module load; three shells | `main.tsx:32, 34-54` |
| `compact`, then `desktop`, then the device | ER:13-15 |
| Mobile's width and pointer | `usePadDevice.ts:43`; BF-1161's section 15 |
| Mobile's link reader reads and never clears an address | `conversationShell.ts:119-152`; MB:174-177 |
| `#desktop` together with a view is read in the full HXI | `ad1308s2-host.spec.ts:289-294` |
| the address sync keeps other segments | `roomUrl.ts:68-80, 128-132` |
| the token is read from the query | `threadApi.ts:106`; `crewScopeFetch.ts:5` |
| a call lives on its thread, as `meeting_active` | `ProfileChatTab.tsx:1163, 1561-1565` |
| the service worker asks the network first for `/` and `/assets/`; its cache is the fallback | `ui/public/sw.js:47-73` |
| the worker is registered at each load | `main.tsx:58`; `pwa/register.ts:13` |
| the manifest recommends `/` as the start and asks for a window without an address bar; what a relaunch does is not measured | `manifest.webmanifest:5, 7` |
| the launcher stands in the full HXI, without a condition of its own | `IntentSurface.tsx:1037`; `App.tsx:131`; `BridgeLauncher.tsx:8, 29` |
| the welcome card shows until it was closed once in this browser; only the full HXI has it | `useStore.ts:1990`; `App.tsx:165` |
| the type check covers `src` only | `ui/tsconfig.json:21` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| in the page, no code but the two buttons loads it again (section 5 has the other routes) | `location\.(replace|assign|reload)`, `\.reload\(\)` over `ui/src`, `ui/e2e`, `ui/public` | CA:54 and MB:38; ten `page.reload()` in 7 specs. The worker's `client.navigate` (`sw.js:122`) and `openWindow` (`:128`) run on a tap on a notification only. They open the notification's address, or `/` if it has none (`:107, 114`) |
| no test presses either button in a browser | `FULL HXI` over `ui/e2e` | 9 lines, all in `ad1308s3b-shells`, which reads the box |
| no other test replaces the location of Mobile | `defineProperty(window, 'location'` over `ui/src` | MT:87, 97; `ConnectPhoneCard.test.tsx:34, 44` |
| Mobile asks nothing before a page goes | `beforeunload`, `pagehide` over production | `App.tsx:74`, CA:122, `SettingsPanel.tsx:54` (mounted by the full HXI), `transformersStt.ts:958` (stops its worker) |
| unsent text is not stored | `localStorage.setItem(` and `sessionStorage` over production | no key for `composerDrafts`; no `sessionStorage` |
| no control leads from the full HXI to Mobile | `#compact`, `#desktop`, `'compact'`, `'desktop'`, assignments to `.hash` over production | the two buttons, ER, `main.tsx` and comments. Compact's button removes the whole fragment (CA:53), but it stands in Compact only |
| CI runs no `ui/e2e` spec | `playwright`, `e2e`, in any case, over `.github/workflows` | no `e2e`; two comments name Playwright (`ci.yml:64`, `cowork-image.yml:30`). `cowork-image.yml:48-62` runs `docker/cowork-base/smoke/cowork_smoke.py`, whose check `chromium_launch` (`:317-335, 356`) starts Playwright's Chromium in the image; it opens no page of the HXI |
| the number is free | `BF-1163`, `bf1163` over the tree and the commit subjects of all refs | 0 |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the count of MT's runs, the act lines, the browser columns for the candidate and the mutation killers are by reading.

## Build notes

Built on 2026-12-30 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f180` on the branch `fix/bf-1163-the-mobile-shells-full-hxi-button-loads-the-full-hxi-20261229`, cut from `c517d984d` (the merge of the HXI batch of BF-1154 to BF-1156 as #2309, merged 2026-12-29 22:59:30Z; its `ui` tree is `752656cc3526e19e2a997d749846a3fd0e60062a`), and merged with BF-1157 into the batch branch `fix/bf-1157-bf-1163-the-hxi-batch-3-20261230` on `origin/main` `5b10cd0a26bf289d68df5bd47e90a23cb0b39359` (the main lane's merges since `c517d984d` touch nothing under `ui/`: the batch's `ui` tree differs from `752656cc3526` only by the paths of BF-1157 and BF-1163). One change for #2034 (row BS-1, filed there as F449): **BF-1163**: the mobile shell's FULL HXI button loads the full HXI. UI and documents only; no new AD number. The number BF-1163 was claimed on #2173 (`8196738422`). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1163-the-mobile-shells-full-hxi-button-loads-the-full-hxi.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-29 and revised four times: revision 0b (the orchestrator: the mutation table of section 6 names its file in a column, the form that the block checker reads; no other change), revision 1 (the Architect) after contract review round 1 (8 findings: 2 P3 and 6 P4; `Size findings` 0), revision 1b (the orchestrator: the Captain's check says "in a browser tab") and revision 1c (the orchestrator) after round 2, a delta review (1 P3 and 1 P4, both verified and repaired: the condition for keeping run 2 as the base run, and the census's absolute sentence with the routes it missed; `Size findings` 0); round 3, a delta review, read READY with no finding and `Size findings` 0. It was committed before the code, as `a11202fed`. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1163: the mobile shell's FULL HXI button loads the full HXI.** The button set the address to `#desktop` and called `location.replace`, but a browser does not load an address that has a fragment and differs only there, and the shell is chosen once, at the load (`ui/src/main.tsx`): a tap changed the address and nothing else. AD-708b had decided a reload, and the code never did it. The change is one line in `MobileShell.tsx`, `window.location.reload()` after the `replace`, with the comment of `switchToFullHxi` updated: a tap now loads the page once, at the same address with `#desktop` as its whole fragment. The path, the query (which can hold the crew-scope `token`) and the preferences in `localStorage` stay. Unsent text and attachments, the open conversation, whether the mesh was shown, and running camera, screen and microphone streams go with the load, as with Compact's button; a call that is live stays live on its thread. The press adds no entry to the browser's history, and the page still has no way back from the full HXI to Mobile (section 9 of the contract; in a browser tab, delete `#desktop` from the address). Only Chromium was measured, not Safari and not a real phone.
- **The files.** Production (1): `ui/src/MobileShell.tsx` (the added line and the comment: 4 changed lines). Tests: `ui/src/__tests__/MobileShell.test.tsx` (the case "the FULL HXI button forces the #desktop escape hatch", which asserted only that `replace` was called, is repaired: it now runs against a model of the address that follows the browser's rules, because jsdom cannot navigate, as two rows, `F-1 [a plain address]` and `F-1 [a query and a view]`, each expecting exactly one load at the address of the full HXI; 31 runs before, 32 after) and `ui/e2e/mobile-shell.spec.ts` (one browser test, "a tap on FULL HXI loads the full HXI", 12 lines; CI runs no `ui/e2e` specs, so it is run by hand). No new test file and none is retired. Three paths in all, 51 insertions and 10 deletions (the commit `2c296b2bc`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **Commits.** The contract `a11202fed`; commit 1, the code, `2c296b2bc58de0b88386fb7640dcd3c0b48e7515` (2026-12-30 00:21:35Z; tree `9ed123f326b9d3a010d19ef27431dc686ed7794d`; the three `ui/` paths), merged into the batch branch as `f8c25a139`. The documents are committed later, on the batch branch.
- **The files equal the Architect's emitted files by sha256.** The Builder was a fresh `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly (197 s, 21 tool calls: five edit calls, no test run in its brief). The orchestrator checked the three files against the block checker's `oracle-r1c` (3 of 3 SHA-256 equal: `MobileShell.tsx` `6CB3CD40...`, `MobileShell.test.tsx` `2FCD3C82...`, `mobile-shell.spec.ts` `82725547...`; the base's are `FC545257...`, `9AFCB36F...` and `0F39C839...`), and the commit is that tree.
- **Not changed,** as the contract's section 8 lists: Compact's button, the entry route and its tests, the shells' choice at the load, the button's style and size, the address's path and query, and every file of the other items of the batch.

### The measurement of the defect, the red table and the focused sets

**Chromium 148.0.7778.96** (the lab's Playwright, one worker, every request answered in the browser by the isolation helper). On the base, on Mobile at 390 x 844, a real tap on the 75.6 x 22 px button gave no document load (run 2 waits 3 s after the press), one same-document navigation to `#desktop`, one `hashchange`, the in-memory marker survived, Mobile was still mounted, the launcher of the full HXI was absent and the history length was unchanged (2 before and after); the control reload at that address mounted the full HXI. In Compact, a click at 1280 x 800 gave one document load, the marker was lost, the full HXI came and the hash was empty. The run of record on the base is run 2 (`fullhxi-run2-base-m390` and `-c1280`, 2026-12-29 22:41Z to 22:44Z), which stands because the base's `HEAD:ui` is still `752656cc3526`.

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap, a start at a commit charge of 75% or less, one process at a time beside the main lane's single-process pytest). Run definitions: **A** = `MobileShell.test.tsx`; **B1** = the nine files that mount Mobile or Compact or read the entry. **The base** is the tree of `c517d984d`: A 31 passed; B1 93 passed.

| Step | Result |
|---|---|
| The red table (the candidate's test file over the base's code in a scratch tree; 2026-12-30 00:36:13Z) | **A: 32 run, 2 failed, 30 passed**: the two F-1 rows (`expected [] to deeply equal [ 'http://localhost/#desktop' ]` and `[ 'http://localhost/?token=t#desktop' ]`: `loads` is empty on the base) |
| `npx tsc -b` in the work tree (2026-12-30 00:34:03Z) | exit 0 (28.1 s, peak 1,556 MB) |
| Green on the candidate (00:34:14Z and 00:34:27Z; the base 00:35:12Z and 00:35:20Z) | **A 32 passed** (one `stderr` header, the same as on the base: React's "Received NaN for the `r` attribute" in an existing case of `MobileShell.test.tsx`; 0 `not wrapped in act` lines; corrected on 2026-12-30: the first count said no header); B1 93 passed: each file's passed, failed and skipped counts equal the base's |

### Campaign of record

The mutation campaign is the 5 rows of the contract's section 6 over a baseline of 32 runs (the whole of `MobileShell.test.tsx`). It runs one process at a time through the guarded wrapper in the work tree whose three files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change that the cases its cell names are to kill. **2026-12-30, 00:37Z to 00:38:43Z (79 s of runs): the baseline passed 32 of 32; every one of the 5 rows failed the cases its cell names and no named case passed; there were 0 restore failures.** Row 3 (`assign` in place of `replace`) also ended with an unhandled error besides the two failed assertions (the click handler's `TypeError`: the model has no `assign`). The record is `campaign-bf1163.json` in the lane's files; the base tree is `c517d984d`.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE | none (baseline) | none | 32 passed (32) | none |
| 1 | `ui/src/MobileShell.tsx` | F-1, both runs: no load | 2 failed, 30 passed (32) | **F-1** |
| 2 | `ui/src/MobileShell.tsx` | F-1, both runs: a load at the old address | 2 failed, 30 passed (32) | **F-1** |
| 3 | `ui/src/MobileShell.tsx` | F-1, both runs: the model has no `assign`, so no load | 2 failed, 30 passed (32) | **F-1** |
| 4 | `ui/src/MobileShell.tsx` | F-1, both runs: two loads, or the wrong address | 2 failed, 30 passed (32) | **F-1** |
| 5 | `ui/src/MobileShell.tsx` | F-1 [a query and a view] | 1 failed, 31 passed (32) | **F-1** |

### Type check, the whole UI suite and the browser

`npx tsc -b`: exit 0 on the candidate (above). **The whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1157-bf-1163-the-hxi-batch-3-20261230` at `cc3091d3e` (its `ui` subtree `1ba740c2ceb8b174fe985cf40bd082e1acfab892`; against `origin/main` `5b10cd0a2`, whose `ui` subtree is `752656cc3526e19e2a997d749846a3fd0e60062a`, ten `ui/` paths differ). A later merge of `origin/main` `0e6fa99ca` into the batch branch (commit `6a3f85a39`) changed nothing under `ui/`. Three shards of one worker each through the orchestrator's runner, 2026-12-30 05:53:35Z to about 06:16:45Z (each shard started at a commit charge of 75% or less, after a read of the main lane's coordination issue): **615 files, 7,591 passed and 1 skipped** (shard 1: 205 files and 2,356 passed, 473 s, peak 1,416 MB; shard 2: 205 files and 2,775 passed, 465 s, peak 1,243 MB; shard 3: 205 files and 2,460 passed and 1 skipped, 436 s, peak 1,445 MB). The base is that `ui` subtree `752656cc3526`, on which the whole-suite run of the previous batch measured **614 files, 7,579 passed and 1 skipped**; this batch adds 1 file and 12 runs (BF-1157 11 runs in its new file, BF-1163 one run in `MobileShell.test.tsx`), and 614 + 1 and 7,579 + 12 are the measured 615 and 7,591. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page (the probe in Chromium 148.0.7778.96, 2026-12-30 00:39:13Z to 00:40:15Z, 61 s, peak 1,817 MB; the Architect's change 5, a bounded `mounted()` that returns a boolean).** On the candidate, FH-1 (Mobile at 390 x 844, a real tap): one document load after the press, the marker lost, Mobile gone, the full HXI mounted (`bridgeLauncher` 1, one child of `#root`), the address `#desktop`, the history length unchanged, `mountedAfterPress` true; after the control reload still the full HXI at 390 x 844 with a coarse pointer (`mountedAfterReload` true), so a coarse pointer does not route back; the list of navigations holds `http://127.0.0.1:5259/#desktop` twice (the replace and the reload). FH-2 (Compact at 1280 x 800, a click): one load, the full HXI, the hash empty, as on the base. `browserErrors` 0 and `escapedSockets` 0 in both rows. **The contract's result table, row 8: go on.**

**The repository's own browser spec** `ui/e2e/mobile-shell.spec.ts` (run through lab-only configurations on port 5265 without the proxy to the live vessel that the repository's default configuration has; one worker): the base's code with the base's spec 2 passed; the base's code with the candidate's spec 2 passed and the new test failed (`#bridge-launcher` expected 1, received 0 after 20 s), as the contract says; the candidate's code with the candidate's spec **3 passed** (the new test in 3.1 s).

### Review

- **Contract:** round 1 NOT READY (8 findings; `Size findings` 0), round 2 (a delta) NOT READY (2; `Size findings` 0), round 3 (a delta) READY with no finding and `Size findings` 0; each round a fresh read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run.
- **Code, round 1** (a read-only `Diff Reviewer` on `gpt-6.1-sol`, 617 s; nothing was run): **READY, no finding, `Size findings` 0**.
- **Follow-ups** (recorded, to be filed on #2034 after the merge): the two rows of the contract's section 9: on a phone the full HXI has no way back to Mobile (P3; what an installed app does when it is opened again was not measured), and FULL HXI drops unsent text and attachments without a word (P4; Mobile and Compact).
