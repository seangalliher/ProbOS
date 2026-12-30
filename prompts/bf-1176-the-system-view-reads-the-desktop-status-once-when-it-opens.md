# BF-1176 -- the System view reads the desktop status once when it opens

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Revised by:** the HXI orchestrator, 2026-12-30, after round 1 of the contract review (nine findings), round 2, the review of the delta (one wording finding and one size finding), and the code review (one finding, on the teardown of TA-1: the hunk is the Architect's).

**Status:** revision 1c, after the code review
**Issue:** #2034 (F430). It stays open.
**Depends on:** nothing. BF-1177 and BF-1178 may merge before or after it.
**Tests:** 4 new runs in 1 new file. One comment of an existing test changes. No test is retired.
**Tree of every anchor:** `HEAD:ui` = `a7156692f76f727d90be434b75484062dc2e5a63` (read at `4427cee04b6d810de5d7c148698275471b7bc91f`). The orchestrator re-anchors on the merged tree.

## 0. Scope

The "Desktop Integration" readout of the System view stops reading `/api/desktop/status` without end. UI only.

**Short names:** **DK** `ui/src/components/desktop/DesktopConsole.tsx`; **FS** `ui/src/components/bridge/FullSystem.tsx`; **TA** `ui/src/components/desktop/DesktopConsole.reads.bf1176.test.tsx` (new); **TB** `ui/src/components/bridge/__tests__/threadLists.readFailed.bf1151.test.tsx`; **RT** `src/probos/routers/desktop.py`.

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| DK-1, TA-1, TB-1 | 4 | 3 fail, 1 passes | 1 to 5 | 622 files, 7,646 passed |

## 1. Problem

| Premise | Evidence |
|---|---|
| Without `fetchImpl`, each render makes a new `doFetch` | DK:111 |
| `load` depends on `doFetch`, and the effect that calls it depends on `load`, so after each committed render a new `doFetch` makes a new `load` and the effect runs again | DK:115-128, 130-132 |
| A good answer is a new object, so it renders again | DK:119-122 |
| The one production mount passes no `fetchImpl` | FS:265 |

**Which states loop on the base**

| Answer | Reads |
|---|---|
| good, a new object each time (every real answer) | without end |
| good, the same object each time (the existing doubles) | 2 |
| the first read fails | 2: `loaded` turns true, which renders once more |
| a read fails after a good one | the loop ends there, and the last good readout stays |

**Measured** by BF-1151's probe (row P-3, Chromium 148.0.7778.96, each answer after 50 ms): 22 reads in about 1.3 s on that change's base.

**Reach.** Ordinary: the System view is open.

## 2. Solution

**Rule.** The readout reads the status once each time the System view opens. The fallback is the page's `fetch` itself, which is the same function on every render.

**What the Captain sees.** The same readout as today. If the desktop's state changes while the view is open, the readout keeps what it read. Leaving the System view and opening it again reads it again, and so does reloading the page.

**Why one read is enough.** The route reports the configured values and what was wired when the vessel booted (RT:1-9, 66-73).

- No desktop field is in the settings registry, so a save never applies one to the running vessel (`routers/config.py:386-403`).
- Two values can change without a restart: whether the lock file is there (RT:84), and the wired state during a shutdown.
- After a restart the readout is stale until the view is opened again. On the base a read that fails during the restart can end the loop that is running, but a later committed render of the parent can cause another read: that loop never was a dependable refresh.

**The neighbours**

| Child of the System view | Reads |
|---|---|
| `ServicesGrid` | at mount, then every 10 s while reads are good, and on Refresh (`useServiceStatus.ts:88-127`) |
| `ThreadTable` | at mount and on Retry (`useThreadActivity.ts:16-22`) |
| `ConnectPhoneCard` | nothing; it shows the settings snapshot |

`ServicesGrid` polls because it shows connections that change. This readout does not.

### Limits

- The lock file's presence is as old as the last opening of the view.
- A failed read shows nothing and is not repeated until the view is opened again.
- A caller that passes a `fetchImpl` gets one read for each new function it passes. The readout's own state does not render its parent, so an inline function in a parent does not loop.
- An answer that arrives after the view was left is ignored: React does nothing with a state update of an unmounted component. The request is not aborted.

### Rejected

- **A poll, or a read when the window regains the focus.** Outside a shutdown, only one shown value is live while the vessel runs.
- **A Refresh control.** New layout for a view that reads again when it is opened.
- **A module-level wrapper function, or `useCallback` as in `SkillRequestPanel.tsx:239-242`.** Both are stable. `fetch` already is, and `resourceState.ts:93` and `lipSyncCapture.ts:135` use it the same way.
- **An effect that runs on mount only.** It would ignore a changed `fetchImpl` and hide the dependency from the reader.
- **An `AbortController`.** One small read needs no cancelling.

## 3. The change

**DK-1.** In `ui/src/components/desktop/DesktopConsole.tsx`. The SEARCH occurs once.

```
<<<<<<< SEARCH
export default function DesktopConsole({ fetchImpl }: { fetchImpl?: FetchImpl } = {}) {
  const doFetch: FetchImpl = fetchImpl ?? ((...args) => fetch(...args));
  const [status, setStatus] = useState<DesktopStatusView | null>(null);
=======
export default function DesktopConsole({ fetchImpl }: { fetchImpl?: FetchImpl } = {}) {
  // BF-1176 (#2034 F430): the fallback is the page's own `fetch`, the same function on every render. `load` depends on it and the
  // effect below on `load`, so a function made here would be new on each render and the effect would run after each commit.
  const doFetch: FetchImpl = fetchImpl ?? fetch;
  const [status, setStatus] = useState<DesktopStatusView | null>(null);
>>>>>>> REPLACE
```

## 4. Tests

**TA-1.** New file `ui/src/components/desktop/DesktopConsole.reads.bf1176.test.tsx`:

```tsx
/** BF-1176 (#2034 F430): the desktop readout reads its status once each time it is shown. The components are real and `fetch` is
 * doubled. The double answers a new object for each read, as the vessel does: one shared object stops the loop that this change
 * repairs. A request that is not listed fails the case. */
import type { ReactElement } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, render, screen } from '@testing-library/react';

import { FullSystem } from '../bridge/FullSystem';
import DesktopConsole, { type DesktopStatusView } from './DesktopConsole';

const STATUS = 'GET /api/desktop/status';
const SERVICES = 'GET /api/system/services';
const THREADS = 'GET /api/wardroom/activity?limit=25&sort=recent';

/** The double answers this many reads of the status and leaves the next one open, so that code that reads without end stops. */
const ANSWERED = 10;

interface Answer { ok: boolean; status: number; json: () => Promise<unknown> }

const answer = (body: unknown, status = 200): Answer => (
  { ok: status >= 200 && status < 300, status, json: () => Promise.resolve(body) }
);
const desktopStatus = (): DesktopStatusView => ({
  enabled: true, active: true, tray: { active: true, autostart: true }, hotkey: { active: true, binding: 'ctrl+shift+space' },
  notifications: { active: true, timeout_sec: 5 }, quiet_hours: { start: '19:00', end: '08:00' }, autostart_enabled: false,
  lock: { name: 'yeo.lock', present: true },
});

let asked: string[] = [];
let unexpected: string[] = [];
/** One for each read of the status that the double left open; the teardown calls them. */
let held: ((reply: Answer) => void)[] = [];
let answerStatus: () => Promise<Answer>;

const count = (key: string): number => asked.filter((entry) => entry === key).length;

function network(input: RequestInfo | URL, init?: RequestInit): Promise<Answer> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  asked.push(key);
  if (key === STATUS) return count(STATUS) > ANSWERED ? new Promise<Answer>((resolve) => { held.push(resolve); }) : answerStatus();
  if (key === SERVICES) return Promise.resolve(answer({ services: [] }));
  if (key === THREADS) return Promise.resolve(answer({ threads: [] }));
  unexpected.push(key);
  return Promise.resolve(answer({ detail: 'Not Found' }, 404));
}

beforeEach(async () => {
  asked = []; // The last case may have left more than ANSWERED reads counted; the premise reads below must be answered.
  unexpected = [];
  held = [];
  answerStatus = () => Promise.resolve(answer(desktopStatus()));
  const first = await (await network('/api/desktop/status')).json();
  const second = await (await network('/api/desktop/status')).json();
  expect(first, 'premise: the double answers a new object for each read').not.toBe(second);
  asked = [];
  vi.stubGlobal('fetch', network);
});

afterEach(async () => {
  cleanup(); // Leaving clears the services poll's timer; the readout starts no timer.
  // Only code that reads without end leaves a read open. An unmounted readout ignores the answer, so no other read starts.
  await act(async () => { for (const settle of held) settle(answer({}, 503)); });
  vi.useRealTimers();
  vi.unstubAllGlobals();
  expect(unexpected).toEqual([]);
});

describe('BF-1176: the reads of the desktop status', () => {
  it('R-1 the System view reads the status once and shows it, also after a minute', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'] });
    await act(async () => { render(<FullSystem />); });
    expect(screen.getByTestId('desktop-row-hotkey')).toHaveTextContent('ctrl+shift+space');
    expect(count(STATUS)).toBe(1);

    await act(async () => { await vi.advanceTimersByTimeAsync(60_000); });
    expect(count(SERVICES), 'premise: the view went on reading its services').toBeGreaterThan(1);
    expect(count(STATUS)).toBe(1);
  });

  it.each([
    { what: 'an error (503)', reply: (): Promise<Answer> => Promise.resolve(answer({}, 503)) },
    { what: 'no answer', reply: (): Promise<Answer> => Promise.reject(new TypeError('Failed to fetch')) },
  ])('R-2 [$what] a failed read shows nothing and is not repeated', async ({ reply }) => {
    answerStatus = reply;
    await act(async () => { render(<DesktopConsole />); });
    expect(screen.queryByTestId('desktop-console')).toBeNull();
    expect(count(STATUS)).toBe(1);
  });

  it('R-3 a parent that passes a new function on each of its renders gets one read for each', async () => {
    const Parent = (): ReactElement => (
      <DesktopConsole fetchImpl={(input: RequestInfo | URL, init?: RequestInit) => network(input, init) as Promise<Response>} />
    );
    let rerender: (ui: ReactElement) => void = () => {};
    await act(async () => { ({ rerender } = render(<Parent />)); });
    expect(screen.getByTestId('desktop-console')).toBeInTheDocument();
    expect(count(STATUS)).toBe(1);

    await act(async () => { rerender(<Parent />); });
    expect(count(STATUS)).toBe(2);
  });
});
```

| Case | On the base |
|---|---|
| R-1 | fails at the first count: 11, not 1 (10 answered, one left open) |
| R-2 ['an error (503)'], ['no answer'] | both fail: 2, not 1 |
| R-3 | passes: a control. The passed function is stable while the parent does not render |

- **How the reads are counted.** `act` returns when no work is left, and every answer is a resolved promise, so no real time is involved. Without the limit in the double, `act` would never return on the base.
- **Timers.** `ServicesGrid` starts the poll timer and a request's time limit. The thread list starts a time limit. Leaving the view clears the poll and cancels the services request (`useServiceStatus.ts:121-126`); each time limit is cleared when its request settles (`resourceState.ts:114-117`). Two timers start only from a press or a blur, which R-1 never makes: the Shutdown button's 200 ms timer on blur (`FullSystem.tsx:222`) and the copy timer of `ConnectPhoneCard` (`:62`). The thread list has no cleanup when it leaves; in R-1 its reply settles at once, which clears its time limit.
- **The read left open.** Only code that reads without end reaches it: R-1 on the base, and some cases with a mutation row applied. The double keeps its resolver. The teardown unmounts first, then settles it with a 503 inside `act`, and only then restores the timers and the globals, also after a failed assertion. The unmounted readout ignores that answer and starts no other read.
- **Unmounting before the answer** has no case. It would pass on the base and kill no mutant.

**TB-1.** In `ui/src/components/bridge/__tests__/threadLists.readFailed.bf1151.test.tsx`. The comment describes the defect that this change removes. The SEARCH occurs once.

```
<<<<<<< SEARCH
// Each route answers with the same object every time. The System view's DesktopConsole reads its status again whenever it gets a
// new object, a defect of its own that no case here is about.
const READS = new Map<string, unknown>([
=======
// Each route answers with the same object every time.
const READS = new Map<string, unknown>([
>>>>>>> REPLACE
```

## 5. Enumeration

**The class:** a function or object made in a component's body as a fallback, then used in a dependency list whose hook reads the vessel. The search is in Absence Verified: 16 lines in 7 files.

| Lines | Verdict |
|---|---|
| DK:111 | loops; repaired here |
| `clinical/ClinicalPanel.tsx:269` | **loops** (section 9) |
| `mcp/McpAgentAccess.tsx:212-215`, `mcp/McpToolRisk.tsx:183-185` | do not loop: the reading effects depend on `serverId` only. The other uses are callbacks that a press calls |
| `skill/SkillRequestPanel.tsx:233` | a comment about the same defect, repaired by BF-710 |
| `profile/ProfileChatTab.tsx:306, 313, 320` | do not loop: a prop, in no dependency list |
| `chat/staggerReplies.ts:108-110` | not a component |

The other injected readers in `components` (`deps?.x ?? xApi`, `fetcher ?? readToolAccess` and the like) fall back to a function of a module, which is stable. The search finds functions, not fallback arrays. Three arrays that were read feed callbacks and memos, not a read: `personnel/ToolCertifications.tsx:139` (used at `:218`), `work/WorkBoard.tsx:306` (a callback at `:320`, memos at `:410-411`) and `profile/ProfileLessonsTab.tsx:179` (two memos, `:180-181`). The production files of `ui/src` hold 117 lines with `?? []`; the others were not read.

**Unit tests that render the readout** (3 files):

| File | Its double | Reads on the base, then now |
|---|---|---|
| `DesktopConsole.test`, 5 cases | an injected `vi.fn`: one shared object, a rejection, or `null` | 1, then 1 |
| `FullSystem.test`, the cases that mount FS | the global `fetch`, one shared object (`:23-32, 43`) | 2, then 1 |
| TB, the cases that mount FS | the global `fetch`, one shared object (`:34-42`) | 2, then 1 |

None asserts a count of this read, so none changes its result. `App.unload.bf1126` replaces FS by a stub.

**Browser specs** (38 in `ui/e2e`; CI runs none): none opens the System view. Three name the `SYSTEM` tab in a list of labels and do not press it. No existing spec is run for this change.

## 6. Mutation table

5 rows, all in DK. Each `old` occurs once in the final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | `old` | `new` | Killed by |
|---|---|---|---|
| 1 | `fetchImpl ?? fetch;` | `fetchImpl ?? ((...args) => fetch(...args));` | R-1, R-2 |
| 2 | `fetchImpl ?? fetch;` | `fetch;` | R-3 |
| 3 | `}, [doFetch]);` | `}, []);` | R-3 |
| 4 | `}, [load]);` | `});` | R-1, R-2 |
| 5 | `}, [load]);` | `}, []);` | R-3 |

Row 1 is the base's code. The base's code passes R-3; that case holds the contract with a caller that passes `fetchImpl`.

The campaign runs once, on the reviewed tree. Its baseline is TA (4 runs) and `DesktopConsole.test` (5), and every row runs both. Record the base tree and the sha256 of DK.

## 7. Milestones

One Builder delegation, about 6 tool calls; stop and report at 15. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** Any hunk in DK, FS, TB or the files of Run B since the tree in the header goes to the Architect. An edit of TB by BF-1177 that leaves its lines 32-34 as they are needs nothing. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of DK, TA and TB as the blocks produce them.
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
4. **Runs the page of section 12 on the base.**
5. **Measures the base counts** of Run B, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B (3) | `DesktopConsole.test`, `FullSystem.test`, TB |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** For Run B I counted the lines that match `^\s*(it|test)(\.each)?\(`. An `.each` line counts once, so these are lower bounds: 5, 27, 8.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. TA is expected to read 0. More than 0 there, or a rise in a file of Run B, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 on the base; Run A | 4 run, 3 fail, 1 passes (section 4) |
| M2 | DK-1, TB-1; Runs A and B | A 4; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the page on the candidate | exit 0; section 12's counts; 5 rows killed; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The readout's texts, rows and layout, its "Off" readout, and that it shows nothing before the first answer or after a failed first read.
- FS and its other children, with their polls and controls.
- `ClinicalPanel.tsx`, `GET /api/desktop/status`, and the vessel.
- The files of BF-1171 to BF-1173.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F430 on #2034.

**New row for #2034:**

- **Personnel's Clinical view can read `/api/crew/roster` without end** (P3, ordinary reach: the Clinical view is open; pre-existing; by reading; size: no).
  - `ui/src/components/clinical/ClinicalPanel.tsx:269` makes a new fallback `doFetch` on each render. The roster effect depends on it (`:284-306`), and each answer installs a new array.
  - A failed read loops too, because it installs a new empty array (`:291, 298`).
  - `CrewPersonnelConsole.tsx:421` mounts it without `fetchImpl`. Its unit tests all inject one, so they never take the fallback.
  - Cure: as here, `fetchImpl ?? fetch`, with a double that answers a new object for each read.

**For the main lane (vessel):** none.

**Considered, no row:** on a vessel with a crew-scope token the readout does not show, because the route asks for the token (RT:54) and this read sends none. That is the class of F312 (the Connect a Device card). The orchestrator may add this place to F312.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. With no `fetchImpl`, the identity of `doFetch` does not change between renders, so `load` runs once for each mount.
2. The status request and what is drawn for each answer are the same as on the base.
3. TA's double answers a new object for each read, and the base's code ends in every case.
4. Every request that a mounted FS makes in R-1 is listed, and no request and no timer outlives a case, also after a failed assertion.
5. The enumeration names every fallback function made in a component's body, and each verdict is right.
6. Each `old` of section 6 occurs once in the final DK.
7. The comment, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1176, claimed on #2173 (`8228326658`). The Architect found no other use in the commit messages of all refs or in this tree on 2026-12-30. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1176 -- the System view reads the desktop status once when it opens (<date>, #2034 F430)
- **The rule.** The Desktop Integration readout reads `/api/desktop/status` once each time the System view opens. It has no poll and no Refresh control.
- **Why.** The route reports the configured values and what was wired when the vessel booted, and no save applies a desktop setting without a restart. Outside a shutdown, only the presence of the lock file is live while the vessel runs. The services beside it are polled because they show connections that change.
- **What it does not cover.** The lock file's presence is as old as the last opening of the view, and a shutdown that clears the wired state (`startup/shutdown.py:1984-1996`) is not followed either. After a vessel restart the readout is stale until the view is opened again. A failed read is not repeated until then.
- **For components that take an injected `fetch`.** The fallback is a function that already exists, not one made in the component's body: an effect that depends on the latter, directly or through a callback, runs after every committed render. A test double for such a read answers a new object each time, because one shared object hides the loop.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1176 (<date>), #2034 -- the System view reads the desktop status once when it opens.**`
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
  - It keeps the qualifications of the DECISIONS entry, including "outside a shutdown", and it says that only Chromium was measured.
  - Remaining: the new row of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: the System view no longer reads the desktop status without end`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1176: the System view reads the desktop status once when it opens (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1176 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - While the System view was open, its Desktop Integration readout asked the vessel for its status again after every good answer.
  - Now it asks once each time the view is opened. The readout looks the same.
  - What it does not do: it does not follow a change while the view stays open. Open the view again to read it again.
  - The measurement: the Chromium version, the window, and the counts on the base and on the candidate. No other browser was measured.
- `npx tsc -b`, and the whole UI suite on the candidate: **622** files, **7,646** passed, 1 skipped on this tree. If the measured base differs from 621 files and 7,642 passed, add 1 file and 4 passed to it.

**The page.** Lab files outside the repository, in `D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui`.

| File | Made from | Changes |
|---|---|---|
| `e2e/bf1176-probe.spec.ts` | `bf1151-probe.spec.ts` in the lane's folder `bf1151-probe` | its boot, isolation, fixtures, hygiene and `openBridge`, and the opening of P-3, with a good answer for the thread list; the row below in place of P-1 to P-6; the tree identity is DK and FS |
| `playwright.bf1176probe.config.ts`, `vite.bf1176probe.config.ts` | the two `bf1151probe` configurations | their own spec, port and output folder (`chromium-bf1176`) |

- **Port 5271,** from `PROBOS_BF1176_PORT` with that default, in both configurations. No lab configuration named it on 2026-12-30. Check before every run that nothing listens on it. If something does, set the variable to a free port that no lab configuration names, and note it.
- **Command,** in the lab's `ui`, through the lane's capped runner, with `PROBE_LABEL` ending in `base` or `cand`: `npx playwright test -c playwright.bf1176probe.config.ts --workers=1`. Every run has its own label.
- **The tree.** The lab's `src` equals the tree under test by hash before each run. A `cand` label needs `fetchImpl ?? fetch;` in DK, and a `base` label needs it absent.
- **Records.** Each count and text is written to the row's JSON before anything is asserted on it.
- The stub answers `/api/desktop/status` after 50 ms with the "Off" payload. The page parses each answer, so each is a new object.

**Row P-1,** in one page:

1. Open the Bridge and press "Expand Engineering to full view". Count the reads of the status in the 3,000 ms from the first one: **count A**. Record the readout's text.
2. Press `CANVAS` and wait until "System Management" is gone. Wait 500 ms.
3. Open the System view again in the same way. Count the reads in the 3,000 ms from the first new one: **count B**.

**Premises, asserted first:** before step 1 the stub saw no read of the status; in steps 1 and 3 "System Management" is on screen and at least one read arrived; the readout says "Desktop integration: Off".

| | Expected on the base | Expected on the candidate |
|---|---|---|
| count A | more than 10 | exactly 1 |
| count B | more than 10 | exactly 1 |

**The result table.** The first line that fits a run decides it. The base row runs before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a page error, a denied request, a label that does not fit the tree, or a failed premise | the page is wrong. Repair it and run the row again |
| 2 | on the base, a count of 10 or fewer | stop. The premise goes back to the Architect |
| 3 | on the candidate, a count other than 1 | stop. The finding goes to the Architect. A second run does not replace it |
| 4 | the row reads as its column says | go on |

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel. Open the browser's Network tools and filter the list by `desktop/status`, then open the System view. The request appears once and the count stays at one. The application's other requests (the approvals' polls, for one) go on; this check does not cover them.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 5 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. Row P-1 ends on line 4 of the result table, on both trees.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** BF-710 found and repaired the same defect in `SkillRequestPanel.tsx:233-242`; its comment names why the tests of that time missed it: they all injected `fetchImpl`. Its answer is the precedent of R-1: `__tests__/ApprovalPanels.bf710.test.tsx:185-199` stubs the global `fetch` and renders the panel without `fetchImpl`. AD-841a mounted this readout without `fetchImpl` on purpose (DD-1). BF-1151 measured the loop.

**External.** [React on `useEffect`](https://react.dev/reference/react/useEffect): a function created on every render and used as a dependency makes the effect run again after every commit. Adopted: the function is no longer created while rendering. No further search: this is a known React rule with a local precedent.

**Blind spots that the row does not name**

- A failed first read is sent twice (R-2).
- A failed read ends the loop that is running and a later committed render of the parent can cause another read, so the loop never was a dependable refresh.
- The same defect stands in Personnel's Clinical view, where a failed read loops as well (section 9).
- Considered, deferred: a lint rule for hook dependencies over `ui/src`, which would report this class.

## 15. Verified Against Codebase (2026-12-30, tree `4427cee04`)

| Claim | Line |
|---|---|
| the fallback, the read, the effect, and what is drawn before an answer | DK:111, 115-128, 130-132, 135-137 |
| the readout is mounted without a prop, beside its neighbours | FS:264-268 |
| the System view mounts when it is chosen and leaves when another view is chosen | `ui/src/App.tsx:132` |
| no `StrictMode`, so one mount is one read, also under the development server | `ui/src/main.tsx:34-53` |
| the route: configured values, presence at boot, the lock file, and its token check | RT:54, 66-73, 84, 88-109 |
| what is wired is set at startup and partly cleared at shutdown | `startup/finalize.py:162-165`; `startup/shutdown.py:1984-1996` |
| a save reaches the running vessel only when every changed field is registered for it | `routers/config.py:386-403` |
| a good read of the services is followed by the next after 10 s | `resourceState.ts:22-24` |
| React 19.2.4; tests are type-checked with `strict` | `ui/package-lock.json:5476-5486`; `ui/tsconfig.json:14, 21` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| one production mount | `DesktopConsole` over `ui/src` | production: FS:5, 265 and DK itself; else three test files |
| one reader of the route | `/api/desktop` over the production files of `ui/src` | the call at DK:117; else two comments of DK |
| the class has one more looping member | `(\?\?\|\|\|)\s*\(\s*(async\s*)?(\([^)]*\)\|\w+)\s*=>` over `ui/src` without `*.test.*` and `__tests__` (`\|` stands for the bar) | 16 lines in 7 files, read one by one (section 5) |
| no desktop field is registered for the settings | `["']desktop[."']` over `src/probos/**/*.py` | 5 lines, none a settings field |
| no desktop-status event | `desktop`, `tray`, `hotkey`, ignoring case, over `src/probos/events.py`; `desktop` over the production files of `ui/src/store` | one line, a comment on the foreground-window sensor; 0 |
| no production code replaces the page's `fetch` | `(window\|globalThis\|self)\.fetch\s*=[^=]` over `ui/src` | 14 lines in 6 files, all in tests |
| fallback arrays are not enumerated | `\?\?\s*\[\]` over the production files of `ui/src` (`*.ts`, `*.tsx`, without `*.test.*` and `__tests__`) | 117 lines; three read (section 5) |
| no browser spec opens the System view | `System`, `SYSTEM`, `view=`, `mainViewer`, `full view`, `desktop/status` over `ui/e2e` | no `system` view is set, linked or expanded |
| the new row is not filed | `ClinicalPanel`, `crew/roster` over #2034's body and comments | F205 (its textarea) only |
| the new names are free | `BF-1176`, `bf1176` over this tree; `git log --all --grep=BF-1176` | 0; 0 |
| port 5271 is free | four-digit ports 52xx over the lab's `playwright*.ts` and `vite*.ts` | not named |
| the anchors of the two trackers occur once | `^## Era V` followed by a space in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines, the mutation killers and every browser column are by reading.
