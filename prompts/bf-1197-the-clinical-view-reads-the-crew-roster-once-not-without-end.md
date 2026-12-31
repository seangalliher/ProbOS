# BF-1197 -- the Clinical view reads the crew roster once, not without end

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31

**Revised by:** the HXI orchestrator, 2026-12-31: after round 1 of the contract review (one P2 and two P4 findings of ordinary reach, verified by the orchestrator; a fourth finding, on the form of a killer cell, was not a defect and changed no text). Mutation row 4 keeps `roster` out of the dependencies of a mount that passes `fetchImpl`, because the existing cases of TA run under every row and their double has no limit; two statements are corrected (the existing cases, the vessel's answer). The blocks and the cases are as the Architect first wrote them.

**Status:** draft, before the contract review
**Issue:** #2034 (F466). It stays open.
**Depends on:** BF-1184 and BF-1190 (the panel and its test file; merged). It shares no production or test file with BF-1198 or BF-1199. All three also add entries to `DECISIONS.md` and `PROGRESS.md`.
**Tests:** 4 new runs in 1 existing file. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `ccd6c480ce87a08eb5af35b8899edb3e0600ace6` (read at `2b7e10904bf9c6c1d80829170bee868d0783cbca`). The orchestrator re-anchors on the tree the batch is built on.

## 0. Scope

The crew picker of Personnel's Clinical view stops reading `/api/crew/roster` without end. UI only.

**Short names:** **CP** `ui/src/components/clinical/ClinicalPanel.tsx`; **TA** `ui/src/components/clinical/ClinicalPanel.members.bf1184.test.tsx`; **CT** `ui/src/components/clinical/ClinicalPanel.test.tsx`; **PC** `ui/src/components/personnel/CrewPersonnelConsole.tsx`; **DK** `ui/src/components/desktop/DesktopConsole.tsx`.

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| CP-1, TA-1 to TA-3 | 4 | 3 fail, 1 passes | 1 to 5 | 628 files, 7,789 passed |

## 1. Problem

| Step today | Evidence |
|---|---|
| Without `fetchImpl`, each render makes a new `doFetch` | CP:272 |
| The one production mount passes no prop | PC:421 |
| The roster effect depends on `doFetch`, so it runs again after each committed render | CP:293-315 |
| Every answer sets a new array: the list, or `[]` for an answer that is not OK, for one without a list and for an exception. That renders again | CP:300, 304, 307 |

So each answer starts the next read, after a good answer and after a failed one. A render for another reason (a selection, a typed letter) also starts a read, and the answer of the read before it is dropped (CP:312-314).

**What does not loop.** The other two hooks that depend on `doFetch` are callbacks. `selectAgent` (CP:317-355) reads a member's record and notes when his row is pressed, and `submitNote` (CP:367-407) sends when Save Note is pressed. No effect calls them.

**What the panel draws.** "Loading roster..." until the first answer, then the crew, or "No crew aboard" for an empty list (CP:471-477). The loop does not bring the loading text back.

**Reach: ordinary.** The Clinical view was chosen in Personnel. By reading, the loop also goes on while Personnel is shut: the console stays mounted (PC:288, 297), and so does the view that was chosen (PC:116, 415-421). It ends when another view is chosen or the page is reloaded. Not measured in a browser.

## 2. Solution

**Rule.** The panel reads the roster once each time it is mounted. The fallback is the page's `fetch` itself, which is the same function on every render. A passed `fetchImpl` is still used in its place.

- **The three hooks keep their text.** Their `doFetch` no longer changes between renders. So the effect runs once for each mount, and the two callbacks are no longer made again because of `doFetch`.
- **What one answer does is unchanged:** a good answer lists the crew. An answer that is not OK, or an exception, shows "No crew aboard". Each of them ends the loading text.

**What the Captain sees.** The same view. The crew in it is as it was when he chose the view.

**Why one read is enough.** Role picker and Tool Certifications, the neighbouring views, read their roster when they are first shown (`crewReads.ts:22, 45-48`; `RolePicker.tsx:110`; `ToolCertifications.tsx:138`).

### Limits

- A crew member who comes aboard while the view is mounted is not listed until the view is chosen again. On the base the loop listed him.
- After a failed read "No crew aboard" stays. On the base a later read of the loop could replace it. There is no Retry (section 9).
- To read again: choose another view in Personnel and then Clinical, or reload the page. Shutting Personnel and opening it again does not read again by itself. Opening Personnel for a named crew member goes to its Roster view (PC:159-161), so Clinical reads again when it is chosen next.
- A caller that passes a `fetchImpl` gets one read for each new function it passes.
- An answer that arrives after the view was left is dropped, as before. The request is not aborted.

### Rejected

- **`useCallback` as in `SkillRequestPanel.tsx:239-242`, or a module-level wrapper.** Both are stable. `fetch` already is, and DK:113 uses it the same way (BF-1176).
- **Leaving `doFetch` out of the dependency list.** It would ignore a changed `fetchImpl` and hide the dependency from the reader.
- **`usePanelRead` with a Retry.** It would close the gap of the second Limit, but it replaces the read, its texts and the injected `fetchImpl` of the existing tests. It is a row of its own.

## 3. The change

**CP-1.** In `ui/src/components/clinical/ClinicalPanel.tsx`. The SEARCH occurs once.

```
<<<<<<< SEARCH
}: { fetchImpl?: typeof fetch; authorized?: boolean } = {}) {
  const doFetch: typeof fetch = fetchImpl ?? ((...a) => fetch(...a));

=======
}: { fetchImpl?: typeof fetch; authorized?: boolean } = {}) {
  // BF-1197 (#2034 F466): the fallback is the page's own `fetch`, the same function on every render. The roster effect below depends
  // on it, and every answer renders again, so a function made here would start the next read after each answer.
  const doFetch: typeof fetch = fetchImpl ?? fetch;

>>>>>>> REPLACE
```

## 4. Tests

All blocks are in TA. Its double lists the requests it expects, fails the case on another one, answers a new object for each read, and its teardown releases what a case left open. CT cannot hold the cases without a second double: it answers any other request with a 404 and does not fail on it (CT:85). Each SEARCH occurs once.

**TA-1.**

```
<<<<<<< SEARCH
 * made when the request is made. A request that is not listed fails the case. BF-1190 (the last describe): one save at a time for
 * each crew member. */
=======
 * made when the request is made. A request that is not listed fails the case. BF-1190 (the second describe): one save at a time for
 * each crew member. BF-1197 (the last describe): the roster is read once, also through the page's own `fetch`. */
>>>>>>> REPLACE
```

**TA-2.**

```
<<<<<<< SEARCH
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
=======
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
>>>>>>> REPLACE
```

**TA-3.**

```
<<<<<<< SEARCH
    expect(drawn, 'premise: the first press was not drawn when the second came').toEqual([null]);
    expect(writes).toHaveLength(1);
    await give();
    expect(listed()).toEqual(['Slept badly.', OLD_X]);
  });
});
=======
    expect(drawn, 'premise: the first press was not drawn when the second came').toEqual([null]);
    expect(writes).toHaveLength(1);
    await give();
    expect(listed()).toEqual(['Slept badly.', OLD_X]);
  });
});

describe('BF-1197: the roster is read once for each mount', () => {
  const ROSTER = 'GET /api/crew/roster';
  /** The double answers this many reads of the roster and leaves the next one open, so that code that reads without end stops. */
  const ANSWERED = 10;
  /** What was asked through the page's own `fetch`. */
  let asked: string[] = [];

  /** A `fetch` that writes each request to `log` and passes it on to the double. */
  const noting = (log: string[]): typeof fetch => (input: RequestInfo | URL, init?: RequestInit) => {
    log.push(`${init?.method ?? 'GET'} ${String(input)}`);
    return network(input, init);
  };
  const serve = (route: Route): void => {
    let reads = 0;
    routes.set(ROSTER, (body) => {
      reads += 1;
      if (reads <= ANSWERED) return route(body);
      return new Promise<Answer>((resolve) => { releases.push(() => resolve(answer({}, 503))); });
    });
  };
  /** Each awaited `act` ends only when no work of React is left, and waits for at least one more task of the event loop. */
  const turns = async (): Promise<void> => {
    for (let turn = 0; turn < 5; turn += 1) await act(async () => {});
  };

  beforeEach(async () => {
    asked = [];
    const works = routes.get(ROSTER) as Route;
    const crew = async (): Promise<unknown> => ((await (await works('')).json()) as { crew: unknown }).crew;
    expect(await crew(), 'premise: each answer holds a new list').not.toBe(await crew());
    serve(works);
    vi.stubGlobal('fetch', noting(asked));
  });

  // Runs before the file's own afterEach, which then releases a read that was left open: an unmounted panel drops that answer.
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it('R-1 a good answer lists the crew, and neither time, a selection nor a typed note reads the roster again', async () => {
    render(<ClinicalPanel />);
    await turns();
    expect(asked[0], 'premise: the page\'s own fetch was used').toBe(ROSTER);
    expect(asked).toEqual([ROSTER]);
    expect(screen.queryByTestId('clinical-agent-row-x')).not.toBeNull();

    await turns();
    expect(asked).toEqual([ROSTER]);

    await select('x');
    type('Slept badly.');
    await turns();
    expect(duties(), 'premise: X was read and is shown').toContain('3 executions');
    expect(asked).toEqual([ROSTER, X_READ, 'GET /api/counselor/notes/x']);
  });

  it.each([
    { what: 'an error (500)', reply: (): Promise<Answer> => Promise.resolve(answer({}, 500)) },
    { what: 'no answer', reply: (): Promise<Answer> => Promise.reject(new TypeError('Failed to fetch')) },
  ])('R-2 [$what] a failed read shows the empty line and is not repeated', async ({ reply }) => {
    serve(reply);
    render(<ClinicalPanel />);
    await turns();
    expect(asked[0], 'premise: the page\'s own fetch was used').toBe(ROSTER);
    expect(asked).toEqual([ROSTER]);
    expect(screen.queryByTestId('clinical-roster-empty')?.textContent).toBe('No crew aboard');

    await turns();
    expect(asked).toEqual([ROSTER]);
  });

  it('R-3 a passed fetchImpl is used in place of the page\'s fetch, and a new one is asked once', async () => {
    const passed: string[] = [];
    const { rerender } = render(<ClinicalPanel fetchImpl={noting(passed)} />);
    await turns();
    expect(passed).toEqual([ROSTER]);

    rerender(<ClinicalPanel fetchImpl={noting(passed)} />);
    await turns();
    expect(passed).toEqual([ROSTER, ROSTER]);
    expect(asked).toEqual([]);
  });
});
>>>>>>> REPLACE
```

| Case | On the base: the first failing assertion |
|---|---|
| R-1 | the first `toEqual([ROSTER])`: 11 entries, not 1 (10 answered, one left open) |
| R-2 ['an error (500)'], R-2 ['no answer'] | the first `toEqual([ROSTER])`: 11 entries, not 1 |
| R-3 | passes: a control. The passed function stays the same until the case passes another |

- **How the loop is bounded.** Every answer is a resolved or rejected promise, so no real time is involved. `act` flushes until its queue is empty (`react` 19.2.4, `cjs/react.development.js:561-580, 843-855`). On the base that happens when the double leaves the eleventh read open. Without that limit `act` would not return. The limit is made by `serve` inside the new describe only; an existing case of TA has none (section 6, row 4).
- **Timers of the code under test.** CP, `Sparkline`, `ZoneStrip`, `useMemberState` and `Button` start none (section 15). The new cases start none.
- **The read left open.** Only code that reads without end reaches it. The describe's `afterEach` runs before the file's (BF-1193 read this in the runner). So the panel is gone when the file's teardown releases that read with a 503 inside `act`. This also holds after a failed assertion.
- **The existing cases** of TA and CT pass one `fetchImpl` for each mount. Those that are authorized read the roster once before and after this change; `client_unauthorized_placeholder_does_not_fetch` (CT:167-172) passes `authorized={false}` and reads nothing before and after (CP:293-294).

**No browser row.** The loop is a chain of React renders and answers, and jsdom shows it. Nothing here depends on layout or focus. The one question for a real browser is whether the page's `fetch` works when it is called through a variable. BF-1176's probe answered it with this same line: in Chromium 148.0.7778.96 the System view read its status 49 times in 3 s on that base and once on the candidate.

## 5. Enumeration

**The class:** a function made in a component's body as a fallback, then listed in the dependencies of an effect that reads the vessel. In a shell with `rg`:

```
rg -n '(\?\?|\|\|)\s*\(\s*(async\s*)?(\([^)]*\)|\w+)\s*=>' ui/src -g '!*.test.*' -g '!**/__tests__/**'
rg -n '\[[^\]]*\b(doFetch|fetchImpl|fetcher)\b[^\]]*\]' ui/src -g '!*.test.*' -g '!**/__tests__/**'
```

The first gives 15 lines in 6 files:

| Lines | Verdict |
|---|---|
| CP:272 | loops; repaired here |
| `mcp/McpAgentAccess.tsx:212-215`, `mcp/McpToolRisk.tsx:183-185` | do not loop: the reading effects depend on `serverId` only (`McpAgentAccess.tsx:242`, `McpToolRisk.tsx:211`) |
| `skill/SkillRequestPanel.tsx:233` | a comment on the same defect, repaired by BF-710 |
| `profile/ProfileChatTab.tsx:306, 313, 320` | do not loop: a prop, in no dependency list |
| `chat/staggerReplies.ts:108-110` | not a component |

The second finds dependency lists written on one line: 9 lines in 5 files. Three are CP's. The others name a function that does not change by itself: DK:130 (the page's `fetch`), `SkillRequestPanel.tsx:241, 291, 321` (`useCallback` on the prop), `profile/WorkspaceFolder.tsx:90` (a function of the module, `:37`) and `chat/AgentActionLog.tsx:121` (the prop itself). **No other member of the class loops, so there is no further row.**

**Tests and browser specs that mount the panel.** `ClinicalPanel` over `ui/src` and `ui/e2e`: TA and CT, and PC in production. The tests that mount Personnel press its Roster, Skill Library, Tool Certs and Roles tabs, and none presses Clinical. `ui/e2e/ad1312s4-administration.spec.ts` opens the Tools and Roles views (`:724-729`) and names the Clinical pane only in a list of boxes to measure (`:539`). No browser spec is run for this change.

## 6. Mutation table

5 rows, all in CP. Each `old` occurs once in the final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | CP | `fetchImpl ?? fetch;` | `fetchImpl ?? ((...a) => fetch(...a));` | R-1, R-2 |
| 2 | CP | `fetchImpl ?? fetch;` | `fetch;` | R-3 |
| 3 | CP | `[authorized, doFetch]` | `[authorized]` | R-3 |
| 4 | CP | `[authorized, doFetch]` | `[authorized, doFetch, fetchImpl ? null : roster]` | R-1, R-2 |
| 5 | CP | `[authorized, doFetch]` | `[authorized, doFetch, selectedId]` | R-1 |

- **Row 1** is the base's code. **Row 2** ignores a passed function. **Row 3** ignores a changed one.
- **Row 4** depends on a value that every answer makes new, for a mount without `fetchImpl` only. Every existing case of TA passes `network`, so for it the third entry is `null` and it runs as on the final file. With `roster` alone in that place the double of the existing cases, which answers each read with a new list and has no limit, would keep the first `act` open until the run is stopped, and that is not a kill. **Row 5** reads the roster again at each selection.

The campaign runs once, on the reviewed tree. Its baseline is TA (20 runs), and every row runs TA. Record the base tree and the sha256 of CP and TA.

## 7. Milestones

One Builder delegation, about 6 tool calls; stop and report at 12. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in CP, TA, CT or PC since the tree in the header goes to the Architect. Repeat the searches of section 5; a new hit goes to the Architect.
2. **Applies all blocks** in a scratch tree, records the sha256 of CP and TA, and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of Run B, and the whole suite's base after batch 10.

| Run | Files |
|---|---|
| A (1) | TA |
| B (4) | CT, `CrewPersonnelConsole.test`, `PersonnelLifecycle.ad1312s4`, `singleEntry.guard.ad1308` |

Each run is guarded: one worker, the lane's memory cap and time limit. The counts of Run B are the orchestrator's measurement on the base.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. TA is expected to read 0. More than 0 there, or a rise in a file of Run B, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 to TA-3 on the base; Run A | 20 run, 3 fail and 17 pass, each fail at the assertion of section 4 |
| M2 | CP-1; Runs A and B | A 20 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 5 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The panel's texts, rows and layout, and what one answer of the roster does.
- A member's reads, the notes, Save Note and the access-denied state.
- That `authorized={false}` reads nothing.
- PC, DK, `SkillRequestPanel.tsx` and the vessel.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F466 on #2034. Its Done line adds what the row did not say: by reading, the loop also went on while Personnel was shut with Clinical chosen.

**New row for #2034,** after a duplicate search of the issue's body and comments (`No crew aboard`, `clinical-roster-empty`, `ClinicalPanel`, `usePanelRead`). In the lane's dump `dump-2034-b9final.txt` the first two have no hit. F330 repaired the same class in the Role picker, the Skill Library and Tool Certifications and does not name this panel.

1. **The Clinical view says "No crew aboard" when its roster could not be read** (P3, ordinary reach: the read fails once while the vessel restarts or is not reachable; by reading; size: small).
   - `ClinicalPanel.tsx` sets an empty list for a failed read, and an empty list draws that line. There is no Retry.
   - The wrong line is pre-existing. That it stays is new with this change: before, the loop read again. Choosing another Personnel view and then Clinical reads again; shutting Personnel and opening it again does not.
   - A likely repair: `usePanelRead(ROSTER_URL, isRosterPayload)` with its failure line and Retry, as in `RolePicker.tsx:110`.

**For the main lane (vessel):** none.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. With no `fetchImpl`, the identity of `doFetch` does not change between renders, so the roster is read once for each mount.
2. A passed `fetchImpl` is used for every request of the panel, and a changed one reads the roster once more.
3. The requests, and what each answer draws, are the same as on the base.
4. R-1 and both runs of R-2 fail on the base at the assertion of section 4 and do not hang. No case leaves a read open, a global stubbed or a panel mounted, also after a failed assertion.
5. The enumeration names every member of the class that its two searches find, and each verdict is right.
6. The files compile under `strict`, and each `old` of section 6 occurs once in the final CP.
7. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1197, claimed on #2173 (`8264780183`). The Architect found no use in the commit messages of all refs or in this tree on 2026-12-31. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1197 -- the Clinical view reads the crew roster once, not without end (<date>, #2034 F466)
- **The rule.** Personnel's Clinical view reads `/api/crew/roster` once each time it is mounted, that is, each time the view is chosen. Its fallback is the page's own `fetch`, by BF-1176's rule for components that take an injected `fetch`; a passed `fetchImpl` is still used in its place.
- **Why one read.** The Role picker and Tool Certifications beside it read their roster when they are first shown. The loop was no design: each answer started the next read, after a failed read as well, and by reading it went on while Personnel was shut with Clinical chosen.
- **What it does not cover.** A crew member who comes aboard while the view is mounted is not listed until the view is chosen again. After a failed read "No crew aboard" stays, with no Retry, where the loop could replace it. Choosing another Personnel view and then Clinical, or reloading the page, reads again; shutting Personnel and opening it again does not by itself.
- **The search for the class** found no other fallback function made in a component's body that an effect which reads the vessel depends on.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1197 (<date>), #2034 -- the Clinical view reads the crew roster once, not without end.**`
  - It keeps the third bullet of the DECISIONS entry whole, and it says that only jsdom was measured, no browser. Remaining: the row of section 9.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: the Clinical view no longer reads the crew roster without end`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1197: the Clinical view reads the crew roster once (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1197 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - Once Clinical was chosen in Personnel, the page asked the vessel for the crew roster again after every answer, also after a failed one.
  - Now it asks once each time the view is chosen. The view looks the same.
  - What it does not do: the list does not follow a change while the view stays chosen. After a failed read it says "No crew aboard" until the view is chosen again. Choose another Personnel view and then Clinical to read again; shutting Personnel and opening it again is not enough.
  - The change was tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite on the candidate: **628** files, **7,789** passed, 1 skipped with this change alone. If the measured base differs from 628 files and 7,785 passed, add 4 passed and no file to it.

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel. It only reads and stores nothing. Open Personnel, open the browser's Network tools and filter the list by `crew/roster`. Then press Clinical: one more request appears, and the count stays there while nothing else is opened. Other parts of the page read the same address when they are opened.

## 13. Acceptance criteria

1. R-1, both runs of R-2, and R-3 behave as section 4 says, on the base and on the candidate.
2. All 5 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: BF-1176's line (DK:113), its limit in the double and its control case. BF-710 repaired the same defect first, with `useCallback`.

**External.** None searched: BF-1176 cites the React rule for this class.

**Blind spots that the row does not name**

- Personnel stays mounted when it is shut, so the loop outlived the window (section 1).
- The loop also refreshed the list and recovered from a failed read (Limits, section 9).
- Considered, deferred: a lint rule for hook dependencies over `ui/src`, as BF-1176 noted.

## 15. Verified Against Codebase (2026-12-31, tree `2b7e10904`)

| Claim | Line |
|---|---|
| the fallback; the roster effect and its three `setRoster`; the end of loading | CP:272; CP:293-315 (300, 304, 307); CP:309 |
| the two callbacks that depend on `doFetch`, and their requests | CP:317-355 (329-330); CP:367-407 (376) |
| the callers of the two callbacks: row press, row key, Save Note | CP:361, 489-490, and the notes box |
| what is drawn while loading, for no crew and for a crew | CP:471-478 |
| the mount without a prop; the view choice; the console is rendered while shut | PC:421; PC:116, 415; PC:288, 297 |
| opening for a named crew member goes to the Roster view | PC:159-161 |
| the neighbours read when first shown | `crewReads.ts:22-24, 45-48`; `RolePicker.tsx:110`; `ToolCertifications.tsx:138` |
| by reading, a successful answer of the roster route is an object with a `crew` list (an error answer need not be) | `src/probos/routers/crew.py:39-61, 89-98, 166` |
| TA's double, its strict teardown, its helpers | TA:38-48, 104-108, 66-73 |
| every existing case of TA mounts through `open`, with `fetchImpl={network}`; the double answers each read of the roster with a new list | TA:65; TA:81-83 |
| of the seven existing cases of CT, six mount with `fetchImpl` and read once; one mounts with `authorized={false}` and reads nothing | CT:94, 103, 136, 159, 180, 190; CT:167-172 |
| the effect returns before any read when `authorized` is false | CP:293-294 |
| BF-1176's rule for an injected `fetch`, and its probe's counts | `DECISIONS.md:165` and the entry under it; `prompts/bf-1176-the-system-view-reads-the-desktop-status-once-when-it-opens.md:526` |
| `strict`; the tests are type-checked | `ui/tsconfig.json:14, 21` |

### Absence Verified

- **No timer in the code under test.** `setTimeout`, `setInterval`, `requestAnimationFrame` and `queueMicrotask` over `ui/src/components/clinical`: 0. `useMemberState.ts` and `Button.tsx`, read whole: none.
- **No production code replaces the page's `fetch`.** `(window|globalThis|self)\.fetch *=[^=]` over `ui/src`: hits in tests only.
- **No `StrictMode` in production,** so one mount is one read, also under the development server. `StrictMode` over `ui/src`: tests, and comments of `overlay.ts`.
- **No test pins CP by name as text.** `?raw` and `import.meta.glob` over the tests of `ui/src`: only the glob of `singleEntry.guard.ad1308.test.ts:9` reaches it. It looks for navigation names, and this change adds none.
- **The number is free.** `BF-1197`, `bf1197` and `bf-1197` over `prompts`, `ui/src`, `ui/e2e`, `docs` and the two trackers: 0. `git log --all --grep=BF-1197`: 0.
- **The tracker anchors occur once.** `^## Era V` followed by a space in `DECISIONS.md`: line 11. `^# ProbOS Progress` in `PROGRESS.md`: line 1.

Not run for this prompt: any test, build, type check, block checker or browser. React's `act` was read in the main checkout's installed package, because this tree has none. The red and green tables, the act lines and the mutation killers are by reading.

## Build notes

Built on 2026-12-31 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f211` on the branch `fix/bf-1197-the-clinical-view-reads-the-crew-roster-once-not-without-end-20261231`, cut from `2b7e10904bf9c6c1d80829170bee868d0783cbca` (the head of batch 10's branch when this contract was written; its `ui` tree is `ccd6c480ce87a08eb5af35b8899edb3e0600ace6`, which batch 10's pull request carries into `origin/main`), and merged, with the other items of batch 11 (BF-1197, BF-1198 and BF-1199), into the batch branch `fix/bf-1197-bf-1198-bf-1199-the-hxi-batch-11-20261231`, cut from `2dfb5c17777aeb5a22dcb0ba08187771b49a0a43` (batch 10's gated head, which batch 10's pull request #2362 merged into `origin/main` as `9f2a4efc6b64c4e74e06de18347731c15a18e31f` on 2026-12-31 at 23:05:54Z; its `ui` tree is `ccd6c480ce87a08eb5af35b8899edb3e0600ace6`) by three merge commits (`ae065a987` for BF-1197, `a8998833a` for BF-1198 and `58e780442` for BF-1199; the batch's `ui` tree is `310f8d23f934a87a9d6966cbf8f91349e6b20eb9`, which differs from `ccd6c480ce87` only by the 9 `ui/` paths of the three items; no merge conflict arose). One change for #2034 (F466): **BF-1197**: the Clinical view reads the crew roster once, not without end. UI and documents only; no new AD number. The number BF-1197 was claimed on #2173 (`8264780183`, 20:32:43Z, which names the range BF-1197 to BF-1202), and the main lane confirmed the range (`8266209958` at 21:46:50Z: "BF-1197 to BF-1202 are yours (I used none)"); the orchestrator enumerated the BF numbers on 2026-12-31 at 20:32Z, before this contract was committed (`enum_bf_numbers.py --floor 1184`; the record is `bf-enum-b11-2036z.txt` in the lane's files): BF-1197 stood in no git subject and in no prompt file (the highest in each is BF-1195, batch 10's), in no issue title (the highest in a title is BF-1158) and in no row of the roadmap's Bug Tracker (the highest there is BF-927), and no note of #2173 names it except through that range (the highest named there is BF-1196, the main lane's). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1197-the-clinical-view-reads-the-crew-roster-once-not-without-end.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-31 and revised once by the orchestrator, after contract review round 1: four findings, of which three were verified and adopted and one was not a defect. The adopted ones: a P2, that mutation row 4 added `roster` to the dependencies of the roster effect, which the 16 existing runs of the test file (whose double has no limit on the reads it answers) would have run without end, so that the campaign would have timed out and not killed (its `new` cell now reads `[authorized, doFetch, fetchImpl ? null : roster]`, which keeps the loop inside the new describe's bounded double); and two P4 text findings: the contract said that the existing cases read the roster once for each mount, although one of them (`authorized={false}`) reads nothing, and it stated the vessel's answer shape without "by reading" and without the route's normal return (`crew.py:61, 166`). The fourth, a P4 on the killer cell `R-1, R-2` (not in the single-id form), was not a defect, because the lane's runner reads comma-separated killer lists (`run_rows_bf1151.py:131-189`); the reviewer withdrew it in round 2. Round 2, a review of the delta (7 hunks) by the same reviewer, was READY with no finding, and `Size findings` was 0 in both rounds. The contract was committed before the code, as `d315c274b` at 21:48:19Z. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1197: the Clinical view reads the crew roster once.** The roster effect of Personnel's Clinical view (`ClinicalPanel.tsx`, CP) depended on `doFetch`, which without a `fetchImpl` was a new function on every render (`(...a) => fetch(...a)`, CP:272 on the base), and every answer of `/api/crew/roster` sets a new array, so each answer started the next read, after a failed read as well, and a render for another reason (a selection, a typed letter) started a read too. By reading, the loop also went on while Personnel was shut with the Clinical view chosen, because the console stays mounted. Now `doFetch` is `fetchImpl ?? fetch`, the page's own `fetch`, the same function on every render (BF-1176's rule for components that take an injected `fetch`), so the view reads the roster once each time it is mounted; a passed `fetchImpl` is still used in its place, and the three hooks that depend on `doFetch` keep their text. Reach: ordinary, by reading; not measured in a browser. Limits, as the contract states them: a crew member who comes aboard while the view is mounted is not listed until the view is chosen again; after a failed read "No crew aboard" stays, with no Retry, where the base's loop could replace it (a row of its own); to read again, choose another view in Personnel and then Clinical, or reload the page (shutting Personnel and opening it again does not by itself); a caller that passes a `fetchImpl` gets one read for each new function it passes; and an answer that arrives after the view was left is dropped, as before.
- **The files.** Production (1): `ui/src/components/clinical/ClinicalPanel.tsx` (789 to 791 lines, +3 and -1; CP-1). Tests: 1 existing file changed, `ui/src/components/clinical/ClinicalPanel.members.bf1184.test.tsx` (TA, 372 to 457 lines, +88 and -3; TA-1 to TA-3): 4 new runs (R-1, R-2 twice and R-3) in a new describe at the end of the file, 20 runs in the file; no existing case changes and none is retired. Two paths in all, 91 insertions and 4 deletions (the commit `1966c8240` at 22:50:46Z). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied TA-1 to TA-3, then CP-1, checked by hash (18 tool calls, 4 of them edits). The orchestrator compared the hashes itself, on the work tree and again after the commit: `ClinicalPanel.tsx` `887608782D93B4562FA0FFD67B186C43D8248A73F1A897CF7782638687F88CE6` (the base's is `4D77D5B0A2B8274B9574DAC722D49836695430E83B7910E534A57FA328B9D129`) and TA `E5A2E8A3CD1DE516D88B50ABAB2E47571F56475A98B7776DE166390690C9807F` (the base's is `6804F9AF06CAFB985C475861A4A7D2131E20AE45FD42B0FE144E27EEE79D9B63`). The block checker read revision 1 (the committed one) CLEAN.
- **Not changed,** as the contract's section 8 lists: the panel's texts, rows and layout and what one answer of the roster does; a member's reads, the notes, Save Note and the access-denied state (`authorized={false}` reads nothing); `CrewPersonnelConsole.tsx`, `DesktopConsole.tsx`, `SkillRequestPanel.tsx` and the vessel.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA (20 runs, 4 of them new); **B** = four neighbouring files that render the panel or its parent, or read the module (`ClinicalPanel.test` 7 runs, `PersonnelLifecycle.ad1312s4` 8, `CrewPersonnelConsole` 8 and `singleEntry.guard.ad1308` 4: 27 runs), run in one group. **The base** is the tree of `2b7e10904` (a clean scratch tree, `D:\ProbOS-worktrees\speech-hxi-scratch9`, whose `ui` tree `ccd6c480ce87` equals the contract commit's; the candidate's TA was copied over the base's tracked file for the red table, and the file was restored from the index afterwards: 0 entries left). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record; Vitest's own `Start at` line in each retained log is a few seconds later), and for `npx tsc -b` the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1197` of the lane's files; the raw logs are in `C:\Users\seang\AppData\Local\Temp\hxi-capped\`, copied to `capped-b11` of the lane's files). Each run was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (22:38:31Z) | exit 0 (25.8 s, peak 1,570 MB) |
| The red table (TA over the base's code, 22:39:09Z) | **A: 20 runs, 3 failed and 17 passed**, exit 1 (4.7 s, peak 332 MB), with no hang and no `not wrapped in act` line, each failure at the assertion the contract names (`expected [ 'GET /api/crew/roster', ...(10) ] to deeply equal [ 'GET /api/crew/roster' ]`: R-1 and both R-2 runs at their first `toEqual([ROSTER])`, 11 requests where one is expected: ten answered and one left open); the 17 runs that pass on the base are the file's 16 earlier runs and R-3, the control |
| Green on the candidate (22:39:29Z) | **A 20 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (3.3 s, peak 364 MB) |
| B on the base (22:39:44Z) | **27 passed** (4 files; 18.0 s, peak 452 MB), 4 `stderr |` headers, 4 `not wrapped in act` lines in 1 file (`CrewPersonnelConsole.test.tsx`) |
| B on the candidate (22:40:12Z) | **27 passed** (4 files; 18.1 s, peak 446 MB), each file's passed, failed and skipped counts equal to the base's, the same 4 headers and the same 4 act lines in the same file |

### Campaign of record

The mutation campaign is the 5 rows of the contract's section 6 over a baseline of 20 runs (TA; every row runs that one file). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f211`, at the contract's commit `d315c274b` with the candidate's two files staged, which the commit `1966c8240` holds exactly; the files equal the oracle, hash-checked first and restored by hash after every row), each row a one-line `old` to `new` change of `ClinicalPanel.tsx` that the cases its cell names are to kill. **It ran once, as 6 runs (the baseline and 5 rows) from 22:40:51Z to 22:41:43Z (the campaign's start and exit stamps in the chain's log): the baseline passed 20 of 20, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 344 to 359 MB, 3.1 to 3.7 s each).** The record is `campaign-bf1197.json` in the lane's files (the runner's log is `campaign-run.log`). Row 1 is the base's code (`(...a) => fetch(...a)`) and fails R-1 and both R-2 runs; row 2 ignores a passed function (`fetch;`) and fails R-3 and the 16 earlier runs, which all pass a `fetchImpl` (17 failed in all: only the three runs that stub the page's own `fetch` pass); row 3 ignores a changed function (`[authorized]`) and fails R-3 only; row 4 keeps `roster` in the dependencies of the fallback path (`[authorized, doFetch, fetchImpl ? null : roster]`) and fails R-1 and both R-2 runs, as the base's loop did; and row 5 lets a selection start a read (`[authorized, doFetch, selectedId]`) and fails R-1 only.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 20 runs | none (baseline) | none | 20 passed (20) | none |
| 1 | `ui/src/components/clinical/ClinicalPanel.tsx` | R-1, R-2 | 3 failed, 17 passed (20) | **R-1**, **R-2** |
| 2 | `ui/src/components/clinical/ClinicalPanel.tsx` | R-3 | 17 failed, 3 passed (20) | **R-3**, S-1, S-2, S-3, S-4, S-5, T-1, T-2, T-3, T-4, T-5, T-6, T-7, T-8, T-9 |
| 3 | `ui/src/components/clinical/ClinicalPanel.tsx` | R-3 | 1 failed, 19 passed (20) | **R-3** |
| 4 | `ui/src/components/clinical/ClinicalPanel.tsx` | R-1, R-2 | 3 failed, 17 passed (20) | **R-1**, **R-2** |
| 5 | `ui/src/components/clinical/ClinicalPanel.tsx` | R-1 | 1 failed, 19 passed (20) | **R-1** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53052380562`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), because the host was closed to this lane: the main lane's pre-start note on the coordination issue (`8267415814`, 22:54:02Z) allows no new Vitest, `tsc` or browser process of this lane from its lead until the END of its broad gate `ad1445`, which started at 23:03:28Z (its START note, `8267605647`), and by the lanes' rule none runs beside a gate. The pull request is a draft (opened 23:01:23Z only for this CI run) whose head is the batch branch `fix/bf-1197-bf-1198-bf-1199-the-hxi-batch-11-20261231` at `58e780442952bc420d424ab1acdbc08108356b57` (its `ui` subtree is `310f8d23f934a87a9d6966cbf8f91349e6b20eb9`; against batch 10's gated head `2dfb5c177` and its `ui` subtree `ccd6c480ce87a08eb5af35b8899edb3e0600ace6`, nine `ui/` paths differ, the nine production and test paths of the three items). The job ran on GitHub's merge ref of that head into `origin/main` (`cdea3e1a0dc3d5a26ad51cc0f434c65913e8c311`, made at 23:01Z over `95c3a5695`). **`npm run test` read 629 test files passed and 7,802 tests passed with 1 skipped (7,803 in all) in 467.79 s (Vitest's `Start at` 23:02:27), and `npm run build` ran its type check and the Vite build to the end (`built in 41.23s`): the job's conclusion is success (23:01:34Z to 23:11:24Z).** The base is batch 10's measured suite on the same base `ui` subtree `ccd6c480ce87`: 628 files, 7,785 passed and 1 skipped; this batch adds 17 runs and one file (BF-1197 4 runs and BF-1199 3 runs, each in an existing file, and BF-1198 10 runs in one new file), and 629 files and 7,785 + 17 passed are the measured 629 and 7,802. No test failed. The retained record is `ci-ui-tests-b11-draft.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path, so the `ui` tree is still this branch's.

**The page.** None: the contract gives no browser row, because the loop is a chain of React renders and answers, which jsdom shows, and nothing here depends on layout or focus. The one question for a real browser, whether the page's own `fetch` works when it is called through a variable, was answered by BF-1176's probe with this same line (the contract cites it: in Chromium 148.0.7778.96 the System view read its status 49 times in 3 s on that base and once on the candidate). The change was tested in jsdom only.

### Review

- **Contract:** round 1 NOT READY (one P2 and three P4 findings, `Size findings` 0; the P2 and two P4 verified and adopted as revision 1, the third P4 not a defect), round 2 (a delta review by the same reviewer) READY with no finding, `Size findings` 0 (it withdrew the third P4 after it ran the lane's runner parser on all five killer cells); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 10,673 bytes), run on the staged diff (index tree `12f4ad24e814cde40e1ab27d8f27784144ba1d23`; no test, build, browser or server was started by it): **READY with no finding, `Size findings` 0.** It confirmed the two-file scope and both hashes, derived the first failing assertion of each new run on the base from the base's code (11 requests, ten answered and one held), checked React 19.2.4's asynchronous `act` flushing and the order of Vitest 4.1.12's hooks in the installed runner (`chunk-artifact.js:2608-2637` and `:2948-2974`), re-ran the two searches of section 5 (14 lines in five files with CP's repaired match gone, and nine lines in five files), found that the one production mount is `CrewPersonnelConsole.tsx:421`, counted 0 timers in CP, its local dependencies and TA, and found each mutation row's `old` exactly once.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates): the one row of the contract's section 9: the Clinical view says "No crew aboard" when its roster could not be read, and keeps saying it, with no Retry (P3, ordinary reach: the read fails once while the vessel restarts or is not reachable; the wrong line is pre-existing, and that it stays is new with this change, because the base's loop read again; a likely repair is `usePanelRead(ROSTER_URL, isRosterPayload)` with its failure line and Retry, as in `RolePicker.tsx:110`). Row F466 is repaired by this change. #2034 stays open.
