# BF-1206 -- the Clinical view says that its crew roster could not be read, with Retry, and not "No crew aboard"

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31

**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2027-01-01: after round 1 of the contract review (five findings, one P3 and four P4, all in the text, which the Architect held true against the tree, with three differences of detail: the outcome table omitted the shared reader's availability envelope (it decides after 401, 403, 404 and 410 and before the other statuses, and gives `unauthorized` and `disabled` no Retry; the roster route sends none); the suggestions follow-up is latent on this tree, because no production host passes `agentId`; the Workspace census verdict (the workstation is not mounted when its catalog could not be read, latent because nothing opens the Workspace, so it is recorded as an addition to F2 and not as a third item of the new row); the property on the renders that start a read; and the width at 390 px, 348 px or 349 px docked) and, by the orchestrator, after round 2 (two P4 text findings, each verified against the code: the third dependency of the roster effect, `rosterAttempt`, and the longest word of the lines, 13 characters; no round 3, under the lane's rule for text-only repairs). The production blocks, the test blocks and the mutation rows are as the Architect first wrote them.

**Status:** revision 2, after round 2 of the contract review
**Issue:** #2034 (F496). It stays open.
**Depends on:** BF-1197 (the roster is read once for each mount; merged).
**Tests:** 9 new runs in 1 existing file. One existing case (R-2, 2 runs) changes one assertion and its title. None is retired.
**Tree of every anchor:** `HEAD:ui` = `310f8d23f934a87a9d6966cbf8f91349e6b20eb9` (read at `0fc581fe4bbf5b85ddd4b6741401815a0dbe2024`). The orchestrator re-anchors on the tree the batch is built on.

## 0. Scope

The crew picker of Personnel's Clinical view. UI only. This change shares no production or test file with BF-1204 (`SkillManagement.tsx`), BF-1205 (`ProfileChatTab.tsx`) or the three changes of batch 12. All of them add entries to `DECISIONS.md` and `PROGRESS.md`.

**Short names:** **CP** `ui/src/components/clinical/ClinicalPanel.tsx`; **TA** `ui/src/components/clinical/ClinicalPanel.members.bf1184.test.tsx`; **CT** `ui/src/components/clinical/ClinicalPanel.test.tsx`; **RS** `ui/src/utils/resourceState.ts`; **RL** `ui/src/components/ui/ResourceStatus.tsx`; **CR** `ui/src/components/personnel/crewReads.ts`; **PC** `ui/src/components/personnel/CrewPersonnelConsole.tsx`. Only CP and TA change. The **rail** is CP's crew picker, the column on the left.

| Blocks | New runs | On the base | Mutation rows | Whole suite on `main`'s `ui` tree, one test skipped |
|---|---|---|---|---|
| CP-1 to CP-6, TA-1 to TA-4 | 9 | TA: 10 fail, 19 pass | 1 to 10 | 629 files, 7,811 passed |

## 1. Problem

CP reads `/api/crew/roster` once for each mount. Three outcomes set an empty list, and an empty list draws "No crew aboard" (CP:475-478):

- an answer that is not OK (CP:301-304);
- an answer without a `crew` list (CP:306);
- no answer, or a body that is not JSON (CP:307-309).

Nothing says that the read failed, and there is no Retry. The line stays until the view is chosen again.

**Reach.** Ordinary: the read fails once with the Clinical view open, for example while the vessel restarts. By reading; not measured in a browser.

## 2. Solution

**Rule.** The rail says "No crew aboard" only for a list that the vessel sent empty.

| The read | The rail shows |
|---|---|
| runs | `Crew roster: Loading.` |
| 503, no answer, or no answer within 15 s | `Crew roster: Unavailable. Retry the request.` and Retry |
| another error status, a body that is not JSON, or one without a valid `crew` list | `Crew roster: Request failed. Retry the request.` and Retry |
| 401 or 403 | `Crew roster: Access denied. Request appropriate access.`, no Retry |
| a body with a valid `availability` envelope, at any status but 401, 403, 404 and 410; it counts before the status and the `crew` list (RS:68-79) | the line of the envelope's own state: `unavailable` and `failed` with Retry, `unauthorized` and `disabled` (`Crew roster: Disabled. Review configuration with the operator.`) without |
| an empty list | `No crew aboard`, as before |
| a list | the rows, as before |

- **The read.** The effect stays, and with it the rule that `authorized={false}` reads nothing. It reads through the shared `requestResource`, which takes the panel's `doFetch` (RS:87-94), and it checks the answer with the pickers' `isRosterPayload` (CR:88-90).
- **The state.** One resource state replaces `roster` and `rosterLoaded`. Only the rail reads them (CP:473-480). Every read starts with no list, so a failure and a list never show together.
- **Retry** raises an attempt number in the effect's dependencies. Only a press changes that number, so no answer can start a read.
- **Focus.** Retry's button goes when the read starts. The press first moves the focus to the rail, which carries `tabIndex={-1}` and `data-hxi-focus`, as Personnel's other regions do (`ServiceRecord.tsx:554, 616`; `SkillCoverage.tsx:134`; `ToolCertifications.tsx:388`).
- **Words.** The line and Retry are the shared `ResourceStatus`, under the label "Crew roster" that the Role picker and Tool Certifications use (`RolePicker.tsx:170`; `ToolCertifications.tsx:386`).
- **A refused roster does not swap the panel.** Only a refused read of a member's record or notes does that, as before (CP:335-338).

### Limits

- After a good read there is no Retry. A crew member who comes aboard later is listed when the view is chosen again, as before.
- After "Access denied" or "Disabled" he chooses another Personnel view and then Clinical to read again. By reading, the vessel's route sends no 401, 403 or 503 of its own and no `availability` envelope: its two answers hold only `crew` and `count` (`src/probos/routers/crew.py:39-166`, at 61 and 166). No case of TA sends such an envelope; the shared reader's own test does (`ui/src/__tests__/ResourceState.issue1368.test.ts:27-51`).
- A read now ends after 15 s (RS:14, 102-105) and offers Retry. Before, the page waited as long as the request did.
- One entry whose `agent_id` is not text, or whose `callsign` or `post` is neither text, `null` nor absent, fails the whole read, as in the two pickers. By reading, the vessel sends `agent_id` for every entry (`crew.py:91-98`).
- Leaving the view now also aborts a read that runs. Before, only its answer was dropped.
- A caller that passes a new `fetchImpl` sees Loading again until the new answer. No production mount passes one (PC:421).
- By reading, a click on an empty part of the rail now gives the focus to the rail and no longer to the console's root. Escape still reaches the root's handler (PC:292-294).

### Rejected

- **`usePanelRead`, the row's suggestion.** It takes no fetch and reads at every mount (CR:24-48). It would bypass `fetchImpl` and the rule for `authorized={false}`. Two options on a hook that three views use, for one caller, is the larger change.
- **Keeping `roster` and `rosterLoaded` and adding an error flag.** It would repeat the sorting of outcomes that `requestResource` already does.
- **Focus on the whole panel, set by script as in CR:50-57.** In Chromium that draws the browser's default ring around the panel (F101, measured for BF-1132).
- **Keeping "Loading roster..." beside the shared line.** The line would then change its element when the read fails.

## 3. The change

All blocks are in `ui/src/components/clinical/ClinicalPanel.tsx`. Each SEARCH occurs once.

**CP-1.**

```
<<<<<<< SEARCH
import { useMemberState } from '../personnel/useMemberState';
import { Button } from '../ui/Button';
=======
import { isRosterPayload, ROSTER_URL } from '../personnel/crewReads';
import { useMemberState } from '../personnel/useMemberState';
import { Button } from '../ui/Button';
import { ResourceStatus } from '../ui/ResourceStatus';
import { idleResource, loadingResource, requestResource } from '../../utils/resourceState';
import type { ResourceState } from '../../utils/resourceState';
>>>>>>> REPLACE
```

**CP-2.**

```
<<<<<<< SEARCH
interface RosterRow {
  agent_id: string;
  callsign?: string;
  agent_type?: string;
  department?: string | null;
}
=======
interface RosterRow {
  agent_id: string;
  callsign?: string | null;
  agent_type?: string;
  department?: string | null;
}

interface RosterData {
  crew: RosterRow[];
}

/** BF-1206: every read of the roster starts here, with no list, so a failed read never looks like an empty crew. */
const LOADING_ROSTER: ResourceState<RosterData> = loadingResource(idleResource<RosterData>(ROSTER_URL), ROSTER_URL);
>>>>>>> REPLACE
```

**CP-3.**

```
<<<<<<< SEARCH
  const [roster, setRoster] = useState<RosterRow[]>([]);
  const [rosterLoaded, setRosterLoaded] = useState(false);
=======
  const [rosterRead, setRosterRead] = useState(LOADING_ROSTER);
  const [rosterAttempt, setRosterAttempt] = useState(0);
  const railRef = useRef<HTMLDivElement>(null);
  // BF-1206 (#2034 F496): null unless a read gave the list; the picker then draws how the read stands, with Retry when that can help.
  const roster = rosterRead.data?.crew ?? null;
>>>>>>> REPLACE
```

**CP-4.**

```
<<<<<<< SEARCH
    let cancelled = false;
    (async () => {
      try {
        const resp = await doFetch('/api/crew/roster');
        if (!resp.ok) {
          if (!cancelled) setRoster([]);
          return;
        }
        const data = await resp.json();
        if (!cancelled) setRoster(Array.isArray(data?.crew) ? data.crew : []);
      } catch {
        // Tier-1 honest-degrade — an empty picker beats a crashed shell.
        if (!cancelled) setRoster([]);
      } finally {
        if (!cancelled) setRosterLoaded(true);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [authorized, doFetch]);
=======
    const reading = new AbortController();
    setRosterRead(LOADING_ROSTER);
    void requestResource<RosterData>(
      ROSTER_URL, LOADING_ROSTER, isRosterPayload, () => false, reading.signal, doFetch,
    ).then(next => {
      if (next !== null && !reading.signal.aborted) setRosterRead(next);
    });
    return () => reading.abort();
  }, [authorized, doFetch, rosterAttempt]);
>>>>>>> REPLACE
```

**CP-5.**

```
<<<<<<< SEARCH
        data-testid="clinical-picker"
=======
        ref={railRef}
        tabIndex={-1}
        data-hxi-focus=""
        data-testid="clinical-picker"
>>>>>>> REPLACE
```

**CP-6.**

```
<<<<<<< SEARCH
        {!rosterLoaded ? (
          <div style={{ fontSize: 11, color: DIM }}>Loading roster...</div>
        ) : roster.length === 0 ? (
=======
        {roster === null ? (
          <ResourceStatus
            label="Crew roster"
            state={rosterRead}
            // Retry's button goes when the read starts, so the focus moves to the rail first.
            onRetry={() => { railRef.current?.focus(); setRosterAttempt(attempt => attempt + 1); }}
          />
        ) : roster.length === 0 ? (
>>>>>>> REPLACE
```

**One type question for `npx tsc -b`.** `isRosterPayload` names a list whose entries have `agent_id`, `callsign` and `post`. CP-4 passes it where a check for `RosterData` is expected. By reading, that compiles, because `agent_type` and `department` are optional. A message there goes to the Architect.

## 4. Tests

All blocks are in TA, and each SEARCH occurs once when the blocks are applied in order. TA renders the real panel and doubles `fetch` only. Its double lists the requests it expects, fails the case on any other one (TA:38-48, 107), and releases every held answer in its teardown (TA:104-108).

**TA-1.**

```
<<<<<<< SEARCH
 * each crew member. BF-1197 (the last describe): the roster is read once, also through the page's own `fetch`. */
=======
 * each crew member. BF-1197 (the third describe): the roster is read once, also through the page's own `fetch`. BF-1206 (the last
 * describe): a roster that could not be read says so, with Retry. */
>>>>>>> REPLACE
```

**TA-2.**

```
<<<<<<< SEARCH
  ])('R-2 [$what] a failed read shows the empty line and is not repeated', async ({ reply }) => {
=======
  ])('R-2 [$what] a failed read does not show the empty line and is not repeated', async ({ reply }) => {
>>>>>>> REPLACE
```

**TA-3.**

```
<<<<<<< SEARCH
    expect(screen.queryByTestId('clinical-roster-empty')?.textContent).toBe('No crew aboard');
=======
    // Until BF-1206 this required 'No crew aboard', the false line of F496. What a failed read says is in the last describe.
    expect(screen.queryByTestId('clinical-roster-empty')).toBeNull();
>>>>>>> REPLACE
```

**TA-4.**

```
<<<<<<< SEARCH
    rerender(<ClinicalPanel fetchImpl={noting(passed)} />);
    await turns();
    expect(passed).toEqual([ROSTER, ROSTER]);
    expect(asked).toEqual([]);
  });
});
=======
    rerender(<ClinicalPanel fetchImpl={noting(passed)} />);
    await turns();
    expect(passed).toEqual([ROSTER, ROSTER]);
    expect(asked).toEqual([]);
  });
});

describe('BF-1206: a roster that could not be read says so', () => {
  const ROSTER = 'GET /api/crew/roster';
  const FAILED = 'Crew roster: Request failed. Retry the request.';
  const UNAVAILABLE = 'Crew roster: Unavailable. Retry the request.';
  let reads = 0;

  /** The answers to the reads of the roster, in order. A further read fails the case. */
  const serve = (...replies: Route[]): void => {
    routes.set(ROSTER, (body) => {
      const reply = replies[reads];
      reads += 1;
      if (reply !== undefined) return reply(body);
      unexpected.push(`${ROSTER}, read ${reads}`);
      return answer({}, 503);
    });
  };
  const serverError: Route = () => ({ ok: false, status: 500, json: () => Promise.reject(new SyntaxError('not JSON')) });
  const noAnswer: Route = () => Promise.reject(new TypeError('Failed to fetch'));

  const line = (): string | null => screen.queryByRole('status', { name: 'Crew roster status' })?.textContent ?? null;
  const emptyLine = (): string | null => screen.queryByTestId('clinical-roster-empty')?.textContent ?? null;
  const retry = (): HTMLElement | null => screen.queryByRole('button', { name: 'Retry Crew roster' });
  const aboard = (): (string | null)[] => screen.queryAllByTestId(/^clinical-agent-row-/).map((row) => row.textContent);
  const pressRetry = async (): Promise<void> => {
    const button = screen.getByRole('button', { name: 'Retry Crew roster' });
    button.focus();
    expect(document.activeElement, 'premise: Retry has the focus').toBe(button);
    await act(async () => { fireEvent.click(button); });
  };

  beforeEach(() => { reads = 0; });

  it.each<{ what: string; reply: Route; says: string }>([
    { what: 'an error (500)', reply: serverError, says: FAILED },
    { what: 'unavailable (503)', reply: () => answer({ detail: 'Service Unavailable' }, 503), says: UNAVAILABLE },
    { what: 'no answer', reply: noAnswer, says: UNAVAILABLE },
    { what: 'no crew list', reply: () => answer({ count: 0 }), says: FAILED },
    { what: 'a null body', reply: () => answer(null), says: FAILED },
  ])('N-1 [$what] a failed read says so, with Retry, and not that no crew is aboard', async ({ reply, says }) => {
    serve(reply);
    await open();
    expect(reads, 'premise: the roster was read').toBe(1);
    expect(emptyLine()).toBeNull();
    expect(line()).toBe(says);
    expect(retry()).not.toBeNull();
  });

  it('N-2 Retry reads again: a second failure says so again, and an answer lists the crew and selects no one', async () => {
    const works = routes.get(ROSTER) as Route;
    serve(noAnswer, serverError, works);
    await open();
    expect([reads, emptyLine(), line()]).toEqual([1, null, UNAVAILABLE]);

    await pressRetry();
    expect([reads, emptyLine(), line()]).toEqual([2, null, FAILED]);

    const give = hold(ROSTER);
    await pressRetry();
    expect([reads, emptyLine(), line()]).toEqual([3, null, 'Crew roster: Loading.']);
    expect(retry()).toBeNull();
    expect(document.activeElement).toBe(screen.getByTestId('clinical-picker'));

    await give();
    expect([reads, line(), aboard()]).toEqual([3, null, ['x', 'y']]);
    expect(screen.queryByTestId('clinical-empty')).not.toBeNull();
    expect(document.activeElement).toBe(screen.getByTestId('clinical-picker'));
  });

  it.each([401, 403])('N-3 [%i] a refused roster says so, without Retry, and does not swap the panel', async (status) => {
    serve(() => answer({ detail: 'Forbidden' }, status));
    await open();
    expect(reads, 'premise: the roster was read').toBe(1);
    expect(emptyLine()).toBeNull();
    expect(line()).toBe('Crew roster: Access denied. Request appropriate access.');
    expect(retry()).toBeNull();
    expect(screen.queryByTestId('clinical-unauthorized')).toBeNull();
  });

  it('N-4 a list that the vessel sent empty still says that no crew is aboard', async () => {
    serve(() => answer({ crew: [], count: 0 }));
    await open();
    expect(reads, 'premise: the roster was read').toBe(1);
    expect([emptyLine(), line()]).toEqual(['No crew aboard', null]);
    expect(retry()).toBeNull();
  });
});
>>>>>>> REPLACE
```

| Case | On the base: the first failing assertion |
|---|---|
| R-2, both runs | the changed line: it receives the element of the empty line |
| N-1, all five runs | `expect(emptyLine()).toBeNull()`: it receives `No crew aboard` |
| N-2 | the first `toEqual`: `No crew aboard` in place of `null`, and `null` in place of the failure line |
| N-3, both runs | `expect(emptyLine()).toBeNull()`: it receives `No crew aboard` |
| N-4 | none: a control of today's behaviour |

- **Requests.** N-1, N-3 and N-4 read the roster once, N-2 three times. None of the new cases selects a crew member or writes.
- **Held answer.** N-2 holds its third read. The file's teardown releases it also after a failed assertion.
- **Timers.** The one timer on the path is the 15 s limit of a read (RS:102). The read's `finally` clears it on an answer and on the abort at unmount (RS:114-117). No case waits for it. The limit itself is tested in `ui/src/__tests__/ResourceState.issue1368.test.ts:112-136`.
- **The 500** has a body that is not JSON, as an unhandled error's plain-text answer has.
- **Existing cases.** R-1 and R-3 still pin one read for each mount and for each function passed. CT's `client_unauthorized_placeholder_does_not_fetch` (CT:167-172) still pins that the unauthorized presentation reads nothing. The rosters of TA and CT pass `isRosterPayload` (TA:81-83; CT:17-19).

**No browser row.**

- BF-1132 measured this same line, its Retry from the keyboard and the focus move in Chromium at 390 and 1440 px, in three other Personnel views (its Build notes, "A real browser", item 2).
- What is new here is the rail's width, and it is the same in every shell: 200 px, and it does not shrink (CP:454-455). Less 12 px and 1 px on its right side and the line's own 20 px, 167 px remain. The longest word of the lines has 13 characters (`configuration`, in the line of a `disabled` state), and Retry needs 36 px with its margin. The text wraps at its spaces.
- At 390 px the console fills the window in every mode (`personnelRect.ts:24`). Less the console's borders (PC:243, 256, 267) and the pane's padding of 20 px on each side (PC:419), the view has 348 px floating or maximized, as BF-1132 measured for its views, and 349 px docked (by reading). The whole rail shows.

## 5. Enumeration

**The class:** a reader in Clinical or Personnel that takes a failed read for an empty list. Both searches are over `ui/src`, without `*.test.*` files.

- S1 `set\w*\(\[\]\)|set\w*\(EMPTY\w*\)`: 29 lines in 15 files, 7 of them in `clinical/` and `personnel/`.
- S2 `requestResource\(|readResource\(|usePanelRead\(` in `components/personnel`: 16 lines in 9 files. A search for `\bfetch\(` there finds none.

| Where | Verdict |
|---|---|
| CP:302, 309, and the `[]` of CP:306 | **the defect**, repaired here |
| CP:327 | none: a selection starts, and the loading line shows |
| CP:349-350 | none: a failed read of a member says "Could not load clinical streams. Showing an empty record." |
| `SkillLibrary.tsx:125`, `ToolCertifications.tsx:233` | none: each empties a form |
| the 16 lines of S2 | none: a failed read there has its own state and is not stored as an empty list. `ServiceRecord.tsx:413-416` gives "unknown" |

**Outside these two areas** (by reading) S1 also finds three members of the class:

- `McpAppGallery.tsx:70`: ordinary reach (section 9, the new row).
- `CoEditPanel.tsx:113`: latent, because no production host mounts that panel (section 9, the new row).
- `WorkspacePanel.tsx:108`: latent. When the catalog could not be read it is empty (an error status gives an empty list at `WorkstationLauncher.tsx:46`). A tab without a label of its own then shows its type id, and the active workstation is not mounted: "<label> is not yet available." stands in its place (`WorkspacePanel.tsx:229-230, 255-267`). `App.tsx:153` mounts the panel, but nothing calls `openWorkspace`, so it stays closed (section 9, the addition to F2).

`WorkstationLauncher.tsx:135` has no production mount. The other lines of S1 were not judged.

**What mounts CP:** PC:421 in production, and TA and CT. No other test and no browser spec chooses the Clinical tab.

## 6. Mutation table

10 rows, all in CP. Each `old` occurs once in the final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | CP | `const roster = rosterRead.data?.crew ?? null;` | `const roster = rosterRead.data?.crew ?? (rosterRead.status === 'loading' ? null : []);` | R-2, N-1, N-2, N-3 |
| 2 | CP | `const roster = rosterRead.data?.crew ?? null;` | `const roster = rosterRead.data?.crew.length ? rosterRead.data.crew : null;` | N-4 |
| 3 | CP | `isRosterPayload, () => false,` | `(p: unknown): p is RosterData => true, () => false,` | N-1 [no crew list], N-1 [a null body] |
| 4 | CP | `[authorized, doFetch, rosterAttempt]` | `[authorized, doFetch]` | N-2 |
| 5 | CP | `if (authorized === false) return;` | `void authorized;` | CT-1 |
| 6 | CP | `state={rosterRead}` | `state={{ ...rosterRead, retryable: true }}` | N-2, N-3 |
| 7 | CP | `railRef.current?.focus();` | `void railRef;` | N-2 |
| 8 | CP | `tabIndex={-1}` | `data-no-tab=""` | N-2 |
| 9 | CP | `setRosterRead(LOADING_ROSTER);` | `void LOADING_ROSTER;` | N-2 |
| 10 | CP | `reading.signal, doFetch,` | `reading.signal,` | R-3, N-2 |

- **CT-1** is the alias for CT's case `client_unauthorized_placeholder_does_not_fetch`, whose title holds no id.
- **Row 1** is the base. **Row 2** takes an empty crew for a missing list. **Row 3** accepts any body. **Row 4** makes Retry read nothing. **Row 5** reads in the unauthorized presentation. **Row 6** offers Retry after a refusal. **Rows 7 and 8** lose the focus. **Row 9** keeps the old failure on the screen while Retry runs. **Row 10** ignores the function that is passed.
- **Bounded.** Every row runs TA and CT. No row adds a dependency to an effect or makes a new function in a render.
  - Row 4 removes a dependency that only a press changes.
  - Row 5 makes the one mount of CT-1 read once. Its double is one function for the whole case.
  - Row 9 removes a state change. The other rows change what one render computes, one press or one read.

The campaign runs once, on the reviewed tree. Its baseline is TA and CT (36 runs). Record the base tree and the sha256 of CP, TA and CT.

## 7. Milestones

One Builder delegation, about 12 tool calls; stop and report at 20. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in CP, TA, CT, RS, RL or CR since the tree in the header goes to the Architect. Repeat the searches of Absence Verified.
2. **Applies all blocks** in a scratch tree, records the sha256 of CP and TA, and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of TA (20 expected), of Run B (27 expected) and of the whole suite.

| Run | Files |
|---|---|
| A (1) | TA |
| B (4) | CT, `CrewPersonnelConsole.test`, `PersonnelLifecycle.ad1312s4`, `singleEntry.guard.ad1308` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. TA is expected to read 0. BF-1197's record gives 4 for Run B, all in `CrewPersonnelConsole.test.tsx`. More than 0 in TA, or a rise in a file of Run B, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 to TA-4 on the base; Run A | 29 run, 10 fail and 19 pass, each fail at the assertion of section 4, no hang |
| M2 | CP-1 to CP-6; Runs A and B | A 29 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 10 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- One read of the roster for each mount and for each passed function, and no read for `authorized={false}`.
- The address and the method of the request. It now carries an abort signal.
- The rows, "No crew aboard" for an empty list, and the access-denied panel.
- A member's reads, the notes and Save Note.
- RS, RL, CR, PC and the vessel.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F496 on #2034. Its Done line says that the repair is not the `usePanelRead` the row suggests, and why (section 2, Rejected).

**Addition to F2 on #2034,** not a new row. F2 is open: `WorkspacePanel` is mounted but unreachable, and its owner (AD-1308) wires or retires it. If it is wired, a workstation catalog that could not be read says "<label> is not yet available." and does not mount the workstation (section 5; P4, latent; by reading). Search terms: `is not yet available`, `workspace-workstation-unavailable` and `fetchTypes` have no hit in `dump-2034-b13sel.txt`; `WorkspacePanel` has F2, a list of search words and a row on the command line.

**New row for #2034,** after a duplicate search. Search terms: `MCP App Host disabled`, `McpAppGallery`, `No pending suggestions`, `listWorkspaceSuggestions`. None of them has a hit in `dump-2034-b13sel.txt`. `CoEditPanel` has one row, F155, which is another fault (absent presence reads as offline).

1. **The MCP Apps panel says "MCP App Host disabled." when its list could not be read; the code workstation's suggestions have the same fault, latent: "No pending suggestions"** (P4; the MCP Apps half is ordinary reach: the read fails once; the suggestions half is injected-only on this tree; pre-existing; by reading; size: small).
   - MCP Apps: the client throws for any error but a 404 (`ui/src/components/mcp/mcpAppsApi.ts:22-28`), and the gallery then shows the disabled line (`McpAppGallery.tsx:67-73, 96-99`). `McpAppGallery.test.tsx:69` expects that line. The Bridge opens the panel (`ui/src/components/bridge/stations.tsx:191`).
   - Suggestions: the client gives an empty list for an error status and for no answer (`ui/src/components/workstation/workspaceSuggestionsApi.ts:41-51`), and an empty list draws that line (`CoEditPanel.tsx:216-218`). By reading, no one meets it today: `CoEditPanel` is mounted only when `CodeWorkstation` gets an `agentId` (`CodeWorkstation.tsx:452-453`), and no production host passes one (`WorkstationPanel.tsx:93`; `nativeWorkstations.ts:22` with `WorkstationLauncher.tsx:85`). It needs the repair when a host does.
   - Owner: the HXI lane. A likely repair: the shared status line with Retry.

**For the main lane (vessel):** none.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. "No crew aboard" shows only after an OK answer with an empty `crew` list and no valid `availability` envelope. Every failed read shows the line of its state. Retry shows for `unavailable` and `failed`, and not for `unauthorized` and `disabled`.
2. Retry starts one read for a press. No answer, and no render that leaves `authorized`, `doFetch` and the attempt number as they were, starts one. Unless `authorized` is `false`, a read starts at the mount, when `authorized` becomes `true`, when the function that is used changes (R-3), and at a press of Retry.
3. `authorized={false}` makes no request, and a passed `fetchImpl` is used for the roster.
4. At a press of Retry the focus moves to the rail before the button goes, and it stays there when the list comes.
5. The ten runs of section 4's table fail on the base at the assertion named there, and N-4 passes. No case makes a request that is not listed or leaves a held answer or a timer behind, also when an assertion fails.
6. R-2 keeps its claim that a failed read is not repeated.
7. Section 5 names every member of the class that its searches find in the two areas, and each verdict is right.
8. The files compile under `strict`, and each `old` of section 6 occurs once in the final CP.
9. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1206, claimed on #2173 (`8271500896`) and confirmed there (`8271534983`). The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1206 -- the Clinical view says that its crew roster could not be read, with Retry (<date>, #2034 F496)
- **The rule.** The crew picker of Personnel's Clinical view says "No crew aboard" only for a list that the vessel sent empty. A failed read shows the shared status line: with Retry when the roster was unavailable or the request failed, and without it when access was denied or the answer calls the roster disabled. BF-1197's entry names this as what it did not cover.
- **How.** The roster effect reads through `requestResource` with the panel's own `fetch`, and Retry starts it again. `usePanelRead`, which the neighbouring views use, takes no injected `fetch` and would also read for the unauthorized presentation.
- **Focus.** Retry first moves the focus to the picker, which carries the HXI focus ring.
- **What it does not cover.** After a good read there is no Retry, so a crew member who comes aboard later is listed when the view is chosen again. After "Access denied" or "Disabled" the view must be chosen again too. A read that takes more than 15 s now counts as failed, and one malformed entry fails the whole list, as in the neighbouring pickers.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1206 (<date>), #2034 -- the Clinical view says that its crew roster could not be read, with Retry.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: the row of section 9.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: the Clinical view says that its crew roster could not be read, with Retry`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1206: the Clinical view says that its crew roster could not be read (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1206 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - When the crew roster could not be read, Personnel's Clinical view said "No crew aboard", and the only way to read again was to choose the view again.
  - Now it says that the roster is unavailable or that the request failed, with a Retry button. If access is denied, or the answer calls the roster disabled, it says so, without Retry; by reading, the vessel's roster route sends neither itself. "No crew aboard" shows only when the vessel sends an empty list.
  - While the roster is read, the line now says "Crew roster: Loading.". A read that takes more than 15 seconds counts as failed.
  - What it does not do: after a good read the list does not follow a change until the view is chosen again.
  - The change was tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite with this change alone on `main`'s `ui` tree: **629** files, **7,811** passed, 1 skipped (the measured base: 629 files, 7,802 passed). On batch 12's tree, whose 631 files and 7,837 passed are a prediction, add 9 passed and no file. The orchestrator measures the base again on the batch tree.

**The Captain,** optional, after rebuilding `ui/dist`; not measured. It only reads and stores nothing. With Personnel open, block requests to `crew/roster` in the browser's developer tools and choose Clinical: the line says that the roster is unavailable. Remove the block and press Retry: the crew is listed.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 10 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: the resource model with the shared status line, the roster check of BF-1132 (F330 repaired the same class in three Personnel views), and the focus markup of the Service Record's regions.

**External.** None searched: this is our own shared read, used in one more place.

**Blind spots that the row does not name**

- An OK answer without a list read as an empty crew too (section 1).
- A read that never ended left the loading line for good. It now ends after 15 s (Limits).
- The suggested hook would have read in the unauthorized presentation (Rejected).

## 15. Verified Against Codebase (2026-12-31, tree `0fc581fe4`)

| Claim | Line |
|---|---|
| the fallback `fetch`; the two states; the effect | CP:272-277; 293-317 |
| the rail and what it draws | CP:450-522 |
| the swap of the panel after a refused member read | CP:335-338, 412 |
| in this order: 401 and 403; 404 and 410; a body that is not JSON; a valid `availability` envelope; another error status; a body of the wrong shape | RS:68-79 |
| what makes an envelope valid; the line of each state | RS:50-60; 155-166 |
| an abort gives `null`; any other exception gives `unavailable` | RS:95, 112-113 |
| which failures offer Retry; a loading or failed read that starts from idle has no data | RS:30-48 |
| the status line, its name, its padding and its Retry button | RL:14-18, 29-44; `IconButton.tsx:8-14` |
| the roster check and its address; the hook's reads and its focus move | CR:75-90; 24-57 |
| the mount without a prop; the view's padding; the console's root and its key handler | PC:421; 419; 289-297 |
| the focus ring's rule | `ui/src/components/ui/FocusRingStyle.tsx:5-6` |
| boxes are `border-box` | `ui/index.html:16` |
| the console's borders: maximized, docked (left only), floating | PC:243; 256; 267 |
| the roster route and its answer | `src/probos/routers/crew.py:39-61, 89-112, 165-166` |
| `strict`; the tests are type-checked | `ui/tsconfig.json:14, 21` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| only the rail reads `roster` and `rosterLoaded` | `\broster\b\|rosterLoaded\|setRoster` in CP (`\|` stands for the bar) | the states, the effect, CP:473-480 and comments |
| no test or spec pins the loading line, or chooses the Clinical tab | `Loading roster` and `personnel-tab-clinical` over `ui/src`; `[Cc]linical` over `ui/e2e` | CP:474; 0; one name in a list of boxes, `ad1312s4-administration.spec.ts:539` |
| `clinical-roster-empty` is pinned by R-2 only | the id over `ui` | CP:476; TA:440 |
| the changed path starts one timer | `setTimeout\|setInterval\|requestAnimationFrame` over `components/clinical`, CR, RL and RS | RS:102, and its type at RS:97 |
| the new ids are free | `N-1` to `N-4` over `components/clinical` | 0 |
| the vessel's roster route sends no envelope | `availability` in `src/probos/routers/crew.py` | 0 |
| no production host passes `agentId` to `CodeWorkstation` | `CodeWorkstation` over `ui/src` and `agentId` over `components/workstation`, both without `*.test.*` | one element, `WorkstationPanel.tsx:93`, and the registry entry, `nativeWorkstations.ts:22`; neither has it |
| nothing opens `WorkspacePanel` | `openWorkspace` over `ui/src`; `workspaceOpen` there without `*.test.*` | its type and its definition, `useStore.ts:975, 2207`; no line outside the store sets it |
| the number is free | `BF-1206` over `prompts`, `ui/src` and the three trackers; `git log --all --grep=BF-1206` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V ` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines and the mutation killers are by reading.
