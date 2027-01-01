# BF-1209 -- a knowledge view that is switched off in configuration is not "Degraded"

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31

**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2027-01-01: the orchestrator rewrote the short-names line (the Architect had no hashing tool and wrote git blob ids beside two file names, which the block checker cannot read) and added a bullet that records the blobs; then, after round 1 of the contract review (eight findings, one P3 and seven P4, all in the text, which the Architect held true against the tree): the premise that a skill queue that is off holds no requests, and the numerical repair of the Approvals count that rested on it, are withdrawn (the queue's database keeps its undecided rows), and that row stays as a design question with no proposed repair; the stale-data limit is qualified to a view that was ready and is read again with the same filters; the browser spec's Browse state is corrected; the screen-reader sentence says that the behaviour was not measured; the row on retries says that the Knowledge Browser does not poll and that Refresh reads a switched-off view again; the settlement claim is scoped to the six new runs; the test's comment names its synthetic fixtures; and one search count is corrected. Round 2, a review of the delta by the same reviewer, was READY with no finding. The production block, the cases of the new runs and the mutation rows are as the Architect first wrote them; only the comment of TA-2 changes.

**Status:** revision 1, reviewed in round 2 (READY with no finding)
**Issue:** #2034 (F183). It stays open.
**Depends on:** nothing that is not merged.
**Tests:** 6 new runs in 1 existing file. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `310f8d23f934a87a9d6966cbf8f91349e6b20eb9` (read at `0fc581fe4bbf5b85ddd4b6741401815a0dbe2024`). The orchestrator re-anchors on the tree the batch is built on.

## 0. Scope

The "Degraded" line of the Knowledge Browser. UI only.

**Short names:** **KP** `ui/src/components/KnowledgeBrowserPanel.tsx`; **TA** `ui/src/__tests__/Ad562KnowledgeBrowserPanel.test.tsx`; **RS** `ui/src/utils/resourceState.ts`; **US** `ui/src/store/useStore.ts`; **RR** `src/probos/routers/records.py`; **RD** `src/probos/routers/readiness.py`. Only KP and TA change.

- **Files read:** git blobs KP `9a00162feee7`, TA `f6171450169d`. The orchestrator records the sha256 of each.

This change shares no production or test file with BF-1207 (`CompactApp.tsx`) or BF-1208 (US, which this prompt only reads), nor with the changes of batches 12 and 13. All of them add entries to `DECISIONS.md` and `PROGRESS.md`.

| Blocks | New runs | On the base | Mutation rows | Whole suite on `main`'s `ui` tree, one test skipped |
|---|---|---|---|---|
| KP-1, TA-1, TA-2 | 6 | 1 fails, 5 pass | 1 to 6 | 629 files, 7,808 passed |

## 1. Problem

The line "Degraded: some knowledge resources are unavailable or failed." shows when one view was read and another is `disabled`, `unauthorized`, `unavailable` or `failed` (KP:84-85, 198). A view that is off in configuration is neither unavailable nor failed.

**Reach.** Ordinary, by reading. Records ships on and the Knowledge Browser ships off. Each refresh reads Browse, Graph and Timeline, and a selected entry adds the Document and Backlinks (US:112-117). The vessel answers Graph, Timeline and Backlinks with `disabled` when the Knowledge Browser is off (RR:329-334, 359-364, 395-400; RD:37-45). So with the shipped settings the line shows whenever the list was read. #1368 records a live review of 2026-09-07 in which those three answered 503. The setting of the live vessel was not read for this prompt.

## 2. Solution

**Rule.** A view that is switched off does not make the line show. A view that was refused, is unavailable or failed does, as before, when at least one other view was read.

| Browse | Graph | Timeline | On the base | After | Case |
|---|---|---|---|---|---|
| ready | disabled | disabled | line | **no line** | L-1 |
| ready | disabled | unavailable | line | line | L-2 |
| ready | unauthorized | ready | line | line | L-3 |
| ready | failed | ready | line | line | L-4 |
| disabled | unavailable | unavailable | no line | no line | L-5 |
| disabled | disabled | disabled | no line | no line | L-6 |
| not asked | not asked | not asked | no line | no line | - |

- `empty` counts as read, as `ready` does. `idle` and `loading` count as neither, as before, so the line can go while a view is read again and come back after it.
- The Document, Backlinks and Search count in the same way once they are asked for.
- **What decides a state,** in this order (RS:68-80):
  1. 401 or 403 is `unauthorized`.
  2. 404 or 410 is `failed`.
  3. A body that is not JSON is `unavailable` with a 503, else `failed`.
  4. A valid `availability` envelope gives its own state.
  5. Any other answer that is not OK is `unavailable` with a 503, else `failed`.
  6. A wrong shape is `failed`.

  A read that gets no answer, or none in 15 s, is `unavailable` (RS:102-113).
- **`unauthorized` stays.** A view that was refused is unavailable to the Captain in the ordinary sense of the word, and the view itself says "Access denied." By reading, the records routes send neither 401 nor 403.
- **No new text.** A switched-off view says "Disabled. Review configuration with the operator." in a `status` region when it is shown, and offers no Retry (`ui/src/components/ui/ResourceStatus.tsx:31-42`; RS:46, 159). The line's words and its `aria-label` stay as they are.

### Limits

- From the list, nothing says that Graph and Timeline are switched off. The Captain sees it when he opens them.
- If a view was read and is then switched off, and the page stays open and is refreshed with the same filters, the store keeps the view's last data. A view that was `ready` still shows that data, under "Disabled" and "Stale: showing last successful result." A view that was `empty` shows only its status, with "Stale: last successful result was empty." (KP:57-60; `ResourceStatus.tsx:34`). The line no longer shows for either.
- Whether a screen reader announces a `status` region that appears with its text was not measured. This change does not touch it. The line has no explicit live-region role or `aria-live`; its announcement behaviour was not measured.

### Rejected

- **A second line, "Some views are switched off".** It would stand on every vessel with the shipped settings and repeat what the views say.
- **Taking `unauthorized` out as well.** A refused view would then say nothing until it is opened.
- **Hiding the tabs of switched-off views.** A larger change, which the row does not ask for.

## 3. The change

**KP-1.** The SEARCH text occurs once in KP.

```
<<<<<<< SEARCH
  const degraded = resourceValues.some(state => state.status === 'ready' || state.status === 'empty')
    && resourceValues.some(state => ['disabled', 'unauthorized', 'unavailable', 'failed'].includes(state.status));
=======
  // BF-1209 (#2034 F183): a view that is switched off in configuration is not degraded; the view says so itself.
  const degraded = resourceValues.some(state => state.status === 'ready' || state.status === 'empty')
    && resourceValues.some(state => ['unauthorized', 'unavailable', 'failed'].includes(state.status));
>>>>>>> REPLACE
```

## 4. Tests

Both blocks are in TA. It renders the panel over the real store and already has the fetch double. Each SEARCH occurs once.

**TA-1.**

```
<<<<<<< SEARCH
 * Mocks heavy children (RecordsGraphView pulls react-force-graph-3d).
 */
=======
 * Mocks heavy children (RecordsGraphView pulls react-force-graph-3d). Every case that reads doubles `fetch`.
 * BF-1209 (the last describe): a view that is switched off in configuration is not "Degraded".
 */
>>>>>>> REPLACE
```

**TA-2.**

```
<<<<<<< SEARCH
    expect(useStore.getState().knowledgeBrowserSelectedPath).toBe('x.md');
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});
=======
    expect(useStore.getState().knowledgeBrowserSelectedPath).toBe('x.md');
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});

/* A view that a case does not list gets a good answer. `mockReads` turns a request it does not know into a failed read, so each case
 * checks the requests that were made and the state that each one left. The bodies with an `availability` are the vessel's
 * (records.py, readiness.py). L-3's 401 is not one of its answers: it guards how the page classes a refusal. L-2's Timeline
 * gets no answer at all. */
describe('the "Degraded" line (BF-1209)', () => {
  type Answers = Partial<Record<KnowledgeResource, () => Response | Promise<Response>>>;

  beforeEach(reset);
  afterEach(() => { cleanup(); reset(); vi.restoreAllMocks(); });

  const OFF = 'Disabled. Review configuration with the operator.';
  const notRead = (status: number, error: string, state: string, code: string, message: string, retryable: boolean): Response =>
    jsonResp({ error, availability: { state, code, message, retryable } }, status);
  const recordsOff = (): Response =>
    notRead(503, "Ship's Records not available", 'disabled', 'records.disabled', OFF, false);
  const browserOff = (): Response =>
    notRead(503, 'Knowledge Browser not available', 'disabled', 'knowledge_browser.disabled', OFF, false);
  const browserDown = (): Response =>
    notRead(503, 'Knowledge Browser not available', 'unavailable', 'knowledge_browser.unavailable', 'Unavailable. Retry the request.', true);
  const graphFailed = (): Response =>
    notRead(500, 'graph assembly failed', 'failed', 'knowledge_browser.graph_failed', 'graph assembly failed', true);

  const asked = (fetchMock: ReturnType<typeof mockReads>): string[] =>
    fetchMock.mock.calls.map(call => routeResource(String(call[0]))).sort();
  const states = (...resources: KnowledgeResource[]): string[] =>
    resources.map(resource => useStore.getState().knowledgeBrowserResources[resource].status);
  const line = (): HTMLElement | null => screen.queryByLabelText('Knowledge partial results');

  it('L-1 with the list read and the Knowledge Browser switched off there is no line, and a switched-off view says so when it is shown', async () => {
    const answers: Answers = { graph: browserOff, timeline: browserOff, backlinks: browserOff };
    const fetchMock = mockReads(resource => answers[resource]?.());
    await openPanel();
    expect(asked(fetchMock), 'premise: the three reads of a refresh').toEqual(['browse', 'graph', 'timeline']);
    expect(states('browse', 'graph', 'timeline'), 'premise: what each read left').toEqual(['ready', 'disabled', 'disabled']);
    expect(line()).toBeNull();

    fireEvent.click(screen.getByTestId('knowledge-tab-graph'));
    expect(screen.getByRole('status', { name: 'Graph status' })).toHaveTextContent(`Graph: ${OFF}`);
    expect(screen.queryByRole('button', { name: 'Retry Graph' })).toBeNull();

    await act(async () => { await useStore.getState().selectKnowledgeBrowserEntry('x.md'); });
    expect(asked(fetchMock), 'premise: the entry adds two reads').toEqual(['backlinks', 'browse', 'document', 'graph', 'timeline']);
    expect(states('document', 'backlinks'), 'premise: what each read left').toEqual(['ready', 'disabled']);
    expect(screen.getByRole('status', { name: 'Backlinks status' })).toHaveTextContent(`Backlinks: ${OFF}`);
    expect(line()).toBeNull();
  });

  it.each<[string, Answers, string[], boolean]>([
    ['L-2 the Graph is switched off and the Timeline gets no answer: the line shows',
      { graph: browserOff, timeline: () => Promise.reject(new TypeError('Failed to fetch')) }, ['ready', 'disabled', 'unavailable'], true],
    ['L-3 the Graph is refused: the line shows',
      { graph: () => jsonResp({ detail: 'denied' }, 401) }, ['ready', 'unauthorized', 'ready'], true],
    ['L-4 the Graph failed: the line shows',
      { graph: graphFailed }, ['ready', 'failed', 'ready'], true],
    ['L-5 no view was read, with Records switched off and the others unavailable: no line',
      { browse: recordsOff, graph: browserDown, timeline: browserDown }, ['disabled', 'unavailable', 'unavailable'], false],
    ['L-6 every view is switched off: no line',
      { browse: recordsOff, graph: browserOff, timeline: browserOff }, ['disabled', 'disabled', 'disabled'], false],
  ])('%s', async (_title, answers, left, shown) => {
    const fetchMock = mockReads(resource => answers[resource]?.());
    await openPanel();
    expect(asked(fetchMock), 'premise: the three reads of a refresh').toEqual(['browse', 'graph', 'timeline']);
    expect(states('browse', 'graph', 'timeline'), 'premise: what each read left').toEqual(left);
    expect(line() !== null).toBe(shown);
  });
});
>>>>>>> REPLACE
```

**On the base** L-1 fails at its first `expect(line()).toBeNull()`, before the Graph tab is pressed: the line is there. L-2 to L-6 pass and guard what stays.

- **Where the states come from.** L-3's 401 is not an answer of the vessel's records routes (by reading), but the page honours one. L-5 is the vessel's answer with Records off and the Knowledge Browser on (`src/probos/startup/finalize.py:2088-2094`). L-2's Timeline is a read that the vessel did not answer.
- **Settled.** None of the six new runs holds an answer open. In them, `openPanel` and the selection await their reads, and each read clears its own 15 s limit (RS:114-117). Nothing else in the page's code on their path sets a timer; jsdom queues one of 0 ms when the panel takes the focus (TA:416).

**Existing tests that see the line** stay green, by reading:

- TA's "keeps list and reader usable when graph, timeline and backlinks return 503" (TA:193-208): its 503 has no envelope, so the views are `unavailable`. It passes on both sides.
- `KnowledgeBrowserPanel.search.ad1312s2.test.tsx:683-697`, "a healthy panel": its premise comment stays true and is now stricter than the line needs.
- `ui/e2e/ad1312s2-knowledge.spec.ts:648-703`: its Graph answers with the disabled envelope, but its Timeline answers 503 with `{ detail }`. Browse starts `empty` and is `ready` once the notebooks chip has narrowed it to three documents (`:193, 246, 662-668`). At `:692` the Timeline is `unavailable`, so the line that the spec expects still shows.

**No browser row.** The line is a boolean computed while rendering, and jsdom shows it. No focus, remount, request or text changes. The spec above renders both states in a real browser and needs no edit.

## 5. Enumeration

**The class:** a place that sums up several states and counts one that is off in configuration as a fault.

**Searches** over `ui/src`, without `*.test.*` files: `'disabled'`; `"disabled"` and the same word in backticks; `status (!==|===) '(ready|empty)'`; `\.(some|every|filter|find)\([^\n]*\.status\b`; `[Dd]egraded`.

| Where | Verdict |
|---|---|
| KP:84-85 | **the defect**, repaired here |
| `ui/src/hooks/useServiceStatus.ts:139-140` | **the same fault:** "Integration checks degraded." counts integrations that are off. Row 1 of section 9 |
| `ui/src/components/approvals/ApprovalsCenterPanel.tsx:39-43, 185-188`; `ui/src/components/BridgePanel.tsx:323-324, 534-535, 642` | **a different question:** what the count should say while the skill queue is off. "Unknown" names no fault, and it is true: undecided requests can be left from an earlier run. Row 2 of section 9 |
| `BehavioralMetricsPanel.tsx:75-77, 347`; `SkillManagement.tsx:88-90, 363`; KP:36 and the other hosts of `ResourceStatus` | none: each shows the state of its own read, and "Disabled" reads as such |
| `ui/src/components/profile/AgentProfilePanel.tsx:221-223` | none: the vision state is unknown then, and nothing is called a fault |
| `ui/src/store/workItemReconciliation.ts:154-176, 614, 634` | none today: by reading, the work routes send no `disabled` (RD's function is used by the records, ontology and skill-request routes and the services list only) |
| RS:24, 46 | none: a switched-off read offers no Retry of its own, and where a reader polls, its schedule stops. The Knowledge Browser does not poll; its Refresh reads a switched-off view again (US:2295-2298) |
| `ui/src/audio/voice.ts:842`, `CoEditPanel.tsx:141`, `CodeWorkstation.tsx:261`, `workspaceFileApi.ts:57` | none: another `disabled`, not the state of a view |

## 6. Mutation table

6 rows, all in KP. Each `old` occurs once in the final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | KP | `['unauthorized', 'unavailable', 'failed']` | `['disabled', 'unauthorized', 'unavailable', 'failed']` | L-1 |
| 2 | KP | `['unauthorized', 'unavailable', 'failed']` | `['unavailable', 'failed']` | L-3 |
| 3 | KP | `['unauthorized', 'unavailable', 'failed']` | `['unauthorized', 'failed']` | L-2 |
| 4 | KP | `['unauthorized', 'unavailable', 'failed']` | `['unauthorized', 'unavailable']` | L-4 |
| 5 | KP | `const degraded = resourceValues.some(state => state.status === 'ready'` | `const degraded = resourceValues.some(state => state.identity !== ''` | L-5 |
| 6 | KP | `.includes(state.status));` | `.includes(state.status)) && !resourceValues.some(state => state.status === 'disabled');` | L-2 |

- **Row 1** is the base. **Rows 2 to 4** each forget one state. **Row 5** takes a view that was asked for as one that was read. **Row 6** hides the line as soon as any view is off.
- L-6 kills no row. It pins the last case of section 2's rule.
- **Bounded.** Every row runs TA only and changes what one render computes. No row changes an effect, a dependency or a function.

The campaign runs once, on the reviewed tree. Its baseline is TA (58 runs). Record the base tree and the sha256 of KP and TA.

## 7. Milestones

One Builder delegation, about 5 tool calls; stop and report at 10. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in KP, TA or RS since the tree in the header, or in the Knowledge Browser's part of US, goes to the Architect. Repeat the searches of Absence Verified.
2. **Applies all blocks** in a scratch tree, records the sha256 of KP and TA, and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of TA (52 expected, by counting its cases), of Run B and of the whole suite.

| Run | Files |
|---|---|
| A (1) | TA |
| B (7) | `KnowledgeBrowserPanel.search.ad1312s2`, `KnowledgeBrowserPanel.lifecycle.ad1308s3a`, `KnowledgeBrowserPanel.notebooks.ad1312s2`, `recordsRect.ad1308s3c`, `escapeLayers.ad1308s3a`, `hostLifecycle.ad1308s3a`, `App.unload.bf1126` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. The new cases are expected to add none. A rise in any file goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 and TA-2 on the base; Run A | 58 run, 1 fails (L-1, at the assertion of section 4) and 57 pass |
| M2 | KP-1; Runs A and B | A 58 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, and in `ui` `npx playwright test --config playwright.ad1312s2.config.ts` | exit 0; section 12's counts; 6 rows killed; the spec as on the base |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The reads, what starts them, their states and their Retry.
- The line's words, colour, place and `aria-label`.
- What each view says when it is off, refused, unavailable or failed.
- RS, US, the shipped settings and the vessel.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F183 on #2034.

**New rows for #2034,** after a duplicate search. Each of these terms has 0 hits in `dump-2034-b14sel.txt`: `Integration checks`, `useServiceStatus`, `partial / unknown`, `approvalsKnown`, `Current count unknown`, `ApprovalQueueStatus`. A GitHub issue search for `Integration checks degraded` and for `approvals unknown skill requests disabled` found nothing.

1. **The System view says "Integration checks degraded." when an integration is off in configuration** (P3; ordinary reach with the shipped settings; pre-existing; by reading; size: small).
   - Any state but `initialized` and `ready` counts (`ui/src/hooks/useServiceStatus.ts:139-140`). The Bridge's System section and the System view draw the line (`BridgeSystem.tsx:58`, used by `FullSystem.tsx:7`). The list under it says "Disabled." for the same integration.
   - The Knowledge Browser, skill requests and the Spatial Explorer are off by default (`src/probos/config_models/experience.py:638, 857`; `src/probos/config_models/crew.py:252`), and the vessel reports each as `disabled` (`src/probos/routers/system.py:333-345`).
   - A likely repair: `disabled` does not count. `FullSystem.test.tsx:232, 385` pin the line for an unavailable NATS only.
   - Owner: the HXI lane.
2. **A design question: what should the Approvals count say while skill requests are off in configuration?** (P4; filed as a question, not as a defect; it shows with the shipped settings; pre-existing; by reading).
   - The dialog's title says "unknown" when nothing is pending, and always adds "last-known total; partial / unknown" (`ApprovalsCenterPanel.tsx:185-188`). Its status line adds "Current count unknown." to "Disabled." (`:42-43`). The Bridge's Approvals section says "unknown" (`BridgePanel.tsx:534-535`), and its line for an empty Bridge cannot show (`:642`).
   - The vessel answers the skill queue with `disabled` (`src/probos/routers/skill_requests.py:100-105`), because it opens no store while the setting is off (`src/probos/startup/communication.py:694-703`).
   - "Unknown" is true. Requests filed while the setting was on stay in `skill_requests.db`, and those still undecided are pending again when it is next on (`src/probos/skill_request.py:125-154, 366-368`). A count of the other queue alone could hide them.
   - No repair is proposed. To decide when the row is taken: whether the count should say that one queue is switched off, in place of "unknown".
   - Owner: the HXI lane.

**For the main lane (vessel),** P4, only with Records switched off; by reading: `GET /api/records/search` answers 503 without the `availability` that `/browse` and `/documents` send (RR:236-237 against `:127-129, 277-280`), so the page says "Search results: Unavailable. Retry the request." for a service that is off. Search term `records/search`: 0 hits in the dump.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. With at least one view read, the line shows exactly when some view is `unauthorized`, `unavailable` or `failed`. With none read it never shows.
2. A switched-off view says "Disabled. Review configuration with the operator." when it is shown, and offers no Retry.
3. L-1 fails on the base at the assertion of section 4, and L-2 to L-6 pass there. Each case checks the requests it made and the state that each one left before it looks for the line.
4. Each new body is accepted by RS's envelope check and has the shape that the vessel sends, except L-3's, which section 4 names.
5. Section 5 names every member of the class that its searches find, and each verdict is right.
6. The files compile under `strict`, and each `old` of section 6 occurs once in the final KP.
7. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1209, claimed on #2173 (`8271500896`) and confirmed there (`8271534983`). The Architect found no use of it in the commit messages of all refs or in this tree on 2026-12-31. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1209 -- a knowledge view that is switched off in configuration is not "Degraded" (<date>, #2034 F183)
- **The rule.** The Knowledge Browser's "Degraded" line counts a view that was refused, is unavailable or failed, when another view was read. A view that is off in configuration does not count.
- **Why.** The Knowledge Browser ships switched off, so the line stood over every list that was read and named a fault that was none.
- **No new text.** A switched-off view says "Disabled. Review configuration with the operator." when it is shown.
- **What it does not cover.** From the list, nothing says that Graph and Timeline are switched off. The System view's "Integration checks degraded." still counts an integration that is off. What the Approvals count should say while skill requests are off is an open design question.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1209 (<date>), #2034 -- a knowledge view that is switched off in configuration is not "Degraded".**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: row 1, the design question of row 2, and the note for the main lane, all of section 9.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: a knowledge view that is switched off in configuration is not "Degraded"`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1209: a knowledge view that is switched off is not "Degraded" (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1209 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - The Knowledge Browser said "Degraded: some knowledge resources are unavailable or failed." when its Graph, Timeline and Backlinks were only switched off in configuration, which is how they ship.
  - Now the line shows only when a view was refused, is unavailable or failed, and another view was read.
  - A view that is switched off still says "Disabled. Review configuration with the operator." when it is opened. From the list, nothing says that it is off.
  - No request and no text changes.
  - The new cases were tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite with this change alone on `main`'s `ui` tree: **629** files, **7,808** passed, 1 skipped (the measured base: 629 files, 7,802 passed). On the batch tree, add 6 passed and no file to its own base, which the orchestrator measures again.

**The Captain,** optional, after rebuilding `ui/dist`; not measured. It only reads. With the Knowledge Browser switched off in the configuration, open Ship's Records: there is no "Degraded" line once the list is there. Choose GRAPH: it says that it is disabled.

## 13. Acceptance criteria

1. Every case of section 4 behaves as it says, on the base and on the candidate.
2. All 6 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** #1368 separated configured-off from unavailable and failed for each view. This change applies the same distinction to the line that sums them up.

**External.** None searched: this is one condition in our own panel.

**Blind spots that the row does not name**

- One other summary, the System view's, makes the same mistake with the shipped settings. The Approvals count raises a different question (section 9).
- The search route does not say that Records is off (section 9).
- A view that was `ready` and is then switched off still shows its old data after a refresh with the same filters (Limits).

## 15. Verified Against Codebase (2026-12-31, tree `0fc581fe4`)

| Claim | Line |
|---|---|
| the condition, the line, and each view's own status | KP:82-85; 198; 30-63 |
| the six resources, what a refresh reads, and what a selection adds | US:97-99; 112-117, 2295-2298; 2299-2319 |
| what stores the state of a read | US:2345-2367 |
| `loading` keeps the data but not the status; a failed read keeps the data unless it was refused, or answered 404 or 410; which states can be retried | RS:34-48, 69 |
| the order of decision, the envelope check, and the limit of a read | RS:62-85; 50-60; 102-117 |
| the words of each state; Retry only when it can be retried | RS:155-166; `ui/src/components/ui/ResourceStatus.tsx:20-45` |
| the vessel's answers for Browse, a document, Backlinks, Graph and Timeline without their service | RR:275-280; 124-129; 329-334; 359-364; 395-400 |
| the vessel's failed Graph | RR:24-28, 376-378; RD:57-64 |
| `disabled` only when the typed setting is off | RD:37-54 |
| the shipped settings | `config/system.yaml:778-779, 1739-1740`; `src/probos/config_models/knowledge.py:322`; `src/probos/config_models/experience.py:636-638` |
| Knowledge Browser on, Records off: no service, so `unavailable` | `src/probos/startup/finalize.py:2088-2094` |
| the fetch double, the route names, and the panel's opening in TA | TA:72-77; 50-58; 85-91 |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| one production place draws the line, and three tests look for it | `Degraded\|partial results` over `ui/**/*.{ts,tsx}`, case-sensitive | 8 lines in 5 files: KP:198; TA:199; `KnowledgeBrowserPanel.search.ad1312s2.test.tsx:683, 695, 696`; `ui/e2e/ad1312s2-knowledge.spec.ts:692`; and `SelfImageTab.tsx:283, 518`, another component |
| the records routes raise no 401 or 403 | `auth\|HTTPException\|dependencies=` in RR | 7 lines: the import, `except HTTPException: raise` (`:137`), and five that only hold the word `author` |
| no earlier case shows the line for a disabled view | `'disabled'` in TA, read with TA:242-256 | one case, which answers the Timeline with a disabled envelope and does not look for the line |
| the names of the new cases are free in TA | `L-\d` in TA | 0 |
| the number is free | `BF-1209\|bf1209` over the `.md`, `.ts`, `.tsx`, `.py` and `.json` files of the tree; `git log --all --grep=BF-1209` | 0; 0 |
| batch 12 changes neither KP nor TA | `git diff --stat HEAD <batch 12 branch> -- ui/src ui/e2e` | 8 files, neither of them |
| batch 13 changes neither | the file lists of its three contracts | `SkillManagement.tsx`, `ProfileChatTab.tsx`, `ClinicalPanel.tsx` and one test file each |
| the anchors of the two trackers occur once | `^## Era V ` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

(`\|` stands for the bar.)

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines and the mutation killers are by reading.

## Build notes

Built on 2027-01-01 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f221` on the branch `fix/bf-1209-a-knowledge-view-that-is-switched-off-in-configuration-is-not-degraded-20270101`, cut from `33b7f2700eb054a8a28507082918cce58794442a` (batch 12's head when this contract was committed; its `ui` tree is `a97e4fa6bd6ea952453718ef17b0cac5292dd5c3`, which batch 12's pull request carried into `origin/main`), and merged, with the other items of batch 13 (BF-1204, BF-1206 and BF-1209), into the batch branch `fix/bf-1204-bf-1206-bf-1209-the-hxi-batch-13-20270101`, cut from `f2b7d3785aa1552d0c163e0796dc95b37249a0c8` (`origin/main` after my own pull request #2366, merged on 2027-01-01 at 07:34:21Z; its `ui` tree is `a97e4fa6bd6ea952453718ef17b0cac5292dd5c3`, the tree that batch 12's gate ran on) by three merge commits (`a0ce93ef9` for BF-1204, `522df2ba5` for BF-1206 and `83adde029` for BF-1209; the batch's `ui` tree is `da53dc918bcaae0d923baa7fe4a3358e42a4188e`, which differs from `a97e4fa6bd6e` only by the 6 `ui/` paths of the three items; no merge conflict arose). One change for #2034 (F183): **BF-1209**: a knowledge view that is switched off in configuration is not "Degraded". UI and documents only; no new AD number. The number BF-1209 was claimed on #2173 (`8271500896`, 2027-01-01 02:51:07Z, which names the range BF-1204 to BF-1209), and the main lane confirmed the range (`8271534983` at 02:53:14Z). The orchestrator enumerated the BF numbers again on 2027-01-01 at 07:43Z, before the documents (`enum_bf_numbers.py <tree> --floor 1184`; the record is `bf-enum-b13-0743z.txt` in the lane's files, and `bf-enum-b13-0743z-names.txt` lists the commits and the notes that name these numbers): the git subjects of all refs and the prompt files of every work tree name BF-1204, BF-1206 and BF-1209 only for this batch's own changes (nine commits: the contract commit, the code commit and the merge commit of each slice; and the contract files), and BF-1207, of the next batch, only through its contract commit (the highest in each source is BF-1209); no issue title names a number above BF-1158 and no row of the roadmap's Bug Tracker one above BF-927; and nine notes of #2173 name these numbers, all as this lane's (the range claim, the main lane's confirmation of it, five later notes of the main lane that repeat that BF-1204 to BF-1209 are this lane's, and two notes of this lane), none giving one to another work item (the highest number named on #2173 is BF-1210, as the first number that nobody has claimed). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's records.

### What was built

- **The contract** `prompts/bf-1209-a-knowledge-view-that-is-switched-off-in-configuration-is-not-degraded.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-31 and revised by the Architect and the orchestrator on 2027-01-01: the orchestrator rewrote the short-names line (the Architect had no hashing tool and wrote git blob ids beside two file names, which the block checker cannot read); then, after round 1 of the contract review (eight findings, one P3 and seven P4, all in the text, which the Architect held true against the tree, in 14 hunks: the premise that a skill queue that is off holds no requests, and the numerical repair of the Approvals count that rested on it, are withdrawn, because the queue's database keeps its undecided rows, and that row stays as a design question with no proposed repair; the stale-data limit is qualified to a view that was ready and is read again with the same filters; the browser spec's Browse state is corrected; the screen-reader sentence says that the behaviour was not measured; the row on retries says that the Knowledge Browser does not poll and that Refresh reads a switched-off view again; the settlement claim is scoped to the six new runs; the test's comment names its synthetic fixtures; and one search count is corrected). Round 2, a review of the delta by the same reviewer, was READY with no finding. The production block, the cases of the new runs and the mutation rows are as the Architect first wrote them; only the comment of TA-2 changes. The contract was committed before the code, as `6dea50b05f9cbb48e5365a3d18c663d0b752e601` at 05:47:39Z. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1209: a knowledge view that is switched off in configuration is not "Degraded".** The Knowledge Browser (`ui/src/components/KnowledgeBrowserPanel.tsx`, KP) showed "Degraded: some knowledge resources are unavailable or failed." when one view was read and another was `disabled`, `unauthorized`, `unavailable` or `failed` (KP:84-85 and 198 on the base). Records ships on and the Knowledge Browser ships off, and the vessel answers Graph, Timeline and Backlinks with `disabled` when it is off (`src/probos/routers/records.py:329-334, 359-364, 395-400`; `src/probos/routers/readiness.py:37-45`), so with the shipped settings the line stood over every list that was read. Now `['unauthorized', 'unavailable', 'failed']` is the second condition of the `degraded` line: a view that is off does not make the line show, and a view that was refused, is unavailable or failed does, as before, when another view was read (`ready` and `empty` count as read; `idle` and `loading` count as neither, so the line can go while a view is read again and come back after it); no text, request or element is added, because a switched-off view says "Disabled. Review configuration with the operator." itself, with no Retry. Reach: ordinary (with the shipped settings, whenever the list was read); by reading, and the setting of the live vessel was not read. Limits, as the contract states them: from the list, nothing says that Graph and Timeline are switched off; a view that was read and is then switched off keeps its last data on a refresh with the same filters (a `ready` one under "Disabled" and "Stale: showing last successful result.", an `empty` one with its status only "Stale: last successful result was empty."); whether a screen reader announces the `status` region that appears with its text was not measured.
- **The files.** Production (1): `KnowledgeBrowserPanel.tsx` (244 to 245 lines, +2 and -1: KP-1, one comment line and the second condition). Tests: 1 existing file changed, `ui/src/__tests__/Ad562KnowledgeBrowserPanel.test.tsx` (TA, 471 to 539 lines, +69 and -1; TA-1 a header comment, TA-2 a new describe of six runs, L-1 and a table of L-2 to L-6, after the last describe): 58 runs in the file, from 52 (18 plain cases and 34 table rows before; 19 and 39 after); no existing case changes and none is retired. Two paths in all, 71 insertions and 2 deletions (the slice commit).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied KP-1, TA-1 and TA-2 by hash (16 tool calls, three of them `edit`, as `builder-records-b13.txt` in the lane's files records from the session log; it reported that every SEARCH matched once and no hash differed). The orchestrator compared the hashes itself, on the work tree and again at the pre-commit check: KP `57E0DA4CA48CABBB9BB5052F733CFE476F92B1DB2CBB647A892B78C5FB4C389D` (the base's is `9784E2E731BB72EC47DE04A1FE938BFD535F0258ACF1C3BD6E60086A48265B35`) and TA `44FEA64808CDEBAB92E4C1DD3EB38759F19488A902BB030F9E494C9FC2533D8A` (the base's is `F08035ABD026EB14EC834D258FA249179E94D842288820A2C8FDED70BFFFBE57`). The block checker read the committed contract CLEAN on this branch's tree (1 production block, 2 test blocks, 1 tracker block, 4 SEARCH/REPLACE pairs, 6 mutation rows) and the oracle's `ui` hashes equal those of the tree of the contract's anchors. The index tree at the pre-commit check was `55fe240d8b1fbf4e3f5ad069e0b5674e9e47f40a`, and `git diff --cached --check` was clean.
- **Not changed,** as the contract's section 8 lists: the reads, what starts them, their states and their Retry; the line's words, colour, place and `aria-label`; what each view says when it is off, refused, unavailable or failed; and the shared reader `resourceState.ts`, the store, the shipped settings and the vessel.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA, `Ad562KnowledgeBrowserPanel.test.tsx` (58 runs: the 52 that the file held and L-1 to L-6); **B** = the seven files of the contract's section 7 (`KnowledgeBrowserPanel.search.ad1312s2.test.tsx`, `KnowledgeBrowserPanel.lifecycle.ad1308s3a.test.tsx`, `KnowledgeBrowserPanel.notebooks.ad1312s2.test.tsx`, `recordsRect.ad1308s3c.test.tsx`, `escapeLayers.ad1308s3a.test.tsx`, `hostLifecycle.ad1308s3a.test.tsx` and `App.unload.bf1126.test.tsx`). **The base** is the tree of `4bfa3abe6` (a clean tree, `D:\ProbOS-worktrees\speech-hxi-base13`, whose `ui` tree `a97e4fa6bd6e` equals this branch's base; the candidate's TA was copied over its tracked file for the red table, and restored by `git checkout` afterwards). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record) and, for `npx tsc -b`, the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1209` of the lane's files; the raw logs are in `C:\Users\seang\AppData\Local\Temp\hxi-capped\`, copied to `capped-b13` of the lane's files). **The figures below are from runs on the final files:** KP and TA equal the oracle's `final` by sha256 (checked by the campaign before its first row and after its last, and again by the orchestrator before the commit), and nothing touched the work tree between those checks and the runs. Each run of the figures was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (07:16:07Z) | exit 0 (26.5 s, peak 1,296 MB) |
| The red table (TA over the base's code, 07:16:45Z) | **A: 58 runs, 1 failed and 57 passed**, exit 1 (8.5 s, peak 412 MB), with no hang and no `not wrapped in act` line; L-1 fails at its assertion that there is no line while the list is read and the Knowledge Browser is off (`expected <div ...>...</div> to be null`, abridged); the 57 that pass on the base are the 52 cases that the file held and L-2 to L-6 (the cases that say what the line still says) |
| Green on the candidate (07:17:05Z) | **A 58 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (7.1 s, peak 436 MB) |
| B on the base (07:17:24Z) | **47 passed** (7 files; 25.3 s, peak 433 MB), 0 `stderr \|` headers and 0 `not wrapped in act` lines |
| B on the candidate (07:18:04Z) | **47 passed** (7 files; 24.9 s, peak 433 MB), each file's passed, failed and skipped counts equal to the base's (the search file 20, the lifecycle file 6, the notebooks file 8, `recordsRect` 6, `escapeLayers` 2, `hostLifecycle` 4 and `App.unload` 1 passed; none failed or skipped), the same 0 headers and 0 act lines |

### Campaign of record

The mutation campaign is the 6 rows of the contract's section 6 over a baseline of 58 runs (TA; every row runs that one file). It runs one process at a time through the guarded wrapper (one worker, a memory cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f221`, at the contract's commit `6dea50b05` with the candidate's two files staged; the files equal the oracle, hash-checked first and restored by hash after every row), each row a one-line `old` to `new` change of KP that the case its cell names is to kill. **It ran once, as 7 runs (the baseline and 6 rows) from 07:19:15Z to 07:21:23Z (the campaign's start and exit stamps in the chain's log): the baseline passed 58 of 58, every row failed the case its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 425 to 437 MB, 7.0 to 7.6 s each).** The record is `campaign-bf1209.json` in the lane's files (the runner's log is `campaign-run.log`). Row 1 is the base's condition (it adds `disabled` to the states that count): it fails L-1; rows 2 to 4 each forget one of the three states (`unauthorized`, `unavailable`, `failed`): they fail L-3, L-2 and L-4; row 5 takes a view that was only asked for as one that was read: it fails L-5; row 6 hides the line as soon as any view is off: it fails L-2. Row 3 also fails one case that the file held, `keeps list and reader usable when graph, timeline and backlinks return 503`; L-6 kills no row, as the contract says.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 58 runs | none (baseline) | none | 58 passed (58) | none |
| 1 | `ui/src/components/KnowledgeBrowserPanel.tsx` | L-1 | 1 failed, 57 passed (58) | **L-1** |
| 2 | `ui/src/components/KnowledgeBrowserPanel.tsx` | L-3 | 1 failed, 57 passed (58) | **L-3** |
| 3 | `ui/src/components/KnowledgeBrowserPanel.tsx` | L-2 | 2 failed, 56 passed (58) | **L-2**, and one case that the file held: `keeps list and reader usable when graph, timeline and backlinks return 503` |
| 4 | `ui/src/components/KnowledgeBrowserPanel.tsx` | L-4 | 1 failed, 57 passed (58) | **L-4** |
| 5 | `ui/src/components/KnowledgeBrowserPanel.tsx` | L-5 | 1 failed, 57 passed (58) | **L-5** |
| 6 | `ui/src/components/KnowledgeBrowserPanel.tsx` | L-2 | 1 failed, 57 passed (58) | **L-2** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53108476969`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), on the draft pull request #2367 (opened at 07:42:58Z only for this CI run, so that the whole suite does not occupy the shared host, which the other lane's gate holds) whose head is the batch branch `fix/bf-1204-bf-1206-bf-1209-the-hxi-batch-13-20270101` at `83adde029ba0f0d5cc9b19ef8e9f0f217a46ab21` (its `ui` subtree is `da53dc918bcaae0d923baa7fe4a3358e42a4188e`; against `origin/main` `f2b7d3785aa1552d0c163e0796dc95b37249a0c8` and its `ui` subtree `a97e4fa6bd6ea952453718ef17b0cac5292dd5c3`, six `ui/` paths differ, the production and test paths of the three items). The job ran on GitHub's merge ref of that head into `origin/main` (`6880295e0093a7031518de8548cc748e43237268`, made at 07:43Z over `f2b7d3785`). **`npm run test` read 631 test files passed and 7,855 tests passed with 1 skipped (7,856 in all) in 562.87 s (Vitest's `Start at` 07:43:59), and `npm run build` ran its type check and the Vite build to the end (`built in 41.12s`): the job's conclusion is success (07:43:04Z to 07:54:34Z).** The base is the previous batch's measured suite on the same base `ui` subtree (`a97e4fa6bd6e`, the CI run of pull request #2366: 631 files, 7,837 passed and 1 skipped); this batch adds 18 runs (BF-1204 3 runs, BF-1206 9 runs and BF-1209 6 runs, each in an existing file) and no file, and 631 files and 7,837 + 18 passed are the measured 631 and 7,855. No test failed. The retained record is `ci-ui-tests-b13-draft.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path, so the `ui` tree is still this branch's; the final head's CI runs the whole UI suite again on its merge ref.

**The page.** The contract has no browser row of its own, because the change is a line that shows or not; the existing Chromium spec of the panel was run on both trees. `ui/e2e/ad1312s2-knowledge.spec.ts` has, at `:648`, a case in which the Graph answers `disabled` and the Timeline answers 503, and which expects the partial-results line (`aria-label="Knowledge partial results"`, the "Degraded" line) to be visible once the Timeline is open (`:692`); the line must still show there on the candidate, because an unavailable view counts. The run was `npx playwright test -c playwright.ad1312s2.config.ts --workers=1 --reporter=list` in the lab (`D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui`, its `src` and the tree's e2e files made equal to each tree, by hash, before the run), through the capped runner (Node 22, a heap cap, a wall limit, a process-tree limit; the coordination issue read before each step; nothing listened on the port first), in Chromium with a Vite dev server on port 5219, in two windows (w390 and w1440) with four cases each: **8 passed on the base (07:22:06Z, 25.8 s by the spec's own clock, the tree's peak 2,007 MB) and 8 passed on the candidate (07:22:50Z, 25.4 s, peak 1,908 MB), the same eight cases on both trees.** That is all the page was asked: no case of the spec opens the list with the Knowledge Browser off, so the new behaviour was measured in jsdom only; the records are `browser-b13-base.txt` and `browser-b13-cand.txt` in the lane's files.

### Review

- **Contract:** round 1 (eight findings, one P3 and seven P4, all held true and adopted as revision 1) and round 2 (a delta review by the same reviewer: READY, no finding); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 6,117 bytes), run on the staged diff (index tree `55fe240d8b1fbf4e3f5ad069e0b5674e9e47f40a`; no test, build, browser or server was started by it): **READY with no finding, `Size findings` 0.** It verified the candidate's identity (both hashes, the two staged paths, no unstaged difference), and held the seven properties of the contract by reading: the line shows exactly when a view is `unauthorized`, `unavailable` or `failed` beside one that was read (all six resources of the store take part, the Document, Backlinks and Search too), and never with none read; a switched-off view says its text and offers no Retry (`resourceState.ts:39-47`, `ResourceStatus.tsx:31-42`); L-1 checks its requests and the state of each read before it looks for the line and fails on the base at that assertion, while L-2 to L-6 stay green there; the four envelope fixtures satisfy `availabilityStatus` and match the vessel's bodies, L-3's 401 being the documented synthetic one; the mutation anchors occur once each and the named killers are right (rows 1 to 6: L-1, L-3, L-2, L-4, L-5, L-2; L-6 kills no row, as the contract says). It re-ran the contract's searches over `ui/src` without test files (29, 69, 50 and 24 matching lines for the four search families) and found the class accounted for: the Knowledge Browser's line, the System view's integration line and the Approvals question. It counted the runs of TA by enumeration: 19 `it(` lines and 8 `it.each` tables of 39 rows, so 58 (52 before), and 7,802 + 6 = 7,808. One production mount of the panel (`App.tsx:148`), three line-related matches in the seven files of Run B (all in the healthy-panel case of the search file, whose premises still imply the absence of the line), and the existing browser spec's expectation at `:692` (the Timeline answers 503 with `{ detail }`, so it is `unavailable` and the line still shows) remain valid.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge): two new rows after a duplicate search (the System view says "Integration checks degraded." when an integration is off in configuration (P3; ordinary reach with the shipped settings); and a design question, what the Approvals count should say while skill requests are off in configuration (P4; a question and not a defect, with no proposed repair)), a note for the main lane (P4, only with Records switched off: `GET /api/records/search` answers 503 without the `availability` that `/browse` and `/documents` send, so the page says "Unavailable" for a service that is off), and nothing else. Row F183 is repaired by this change. #2034 stays open.
