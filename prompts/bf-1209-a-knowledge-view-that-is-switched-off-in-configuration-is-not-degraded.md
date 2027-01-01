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
