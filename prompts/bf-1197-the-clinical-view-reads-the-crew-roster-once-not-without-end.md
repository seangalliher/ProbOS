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
