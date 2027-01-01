# BF-1208 -- After a state snapshot the page reads the work templates again

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31

**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2027-01-01, in four rounds of the contract review and two brake decisions: revision 1 after round 1 (one P2 regression, two P3 and six P4), revision 2 after round 2 (one P2 regression and three P4: the snapshot clears the list as the base does and reads it again), and revision 3, a redesign decided at the round-three brake (#2034, comment `8275607699`) after round 3 (one P2 regression): the board and the Work tab read the templates every time they are opened, which closes the class that the three P2 findings shared, in 53 hunks, with seven test files changed. Round 4, the one more round that a redesign grants, reviewed the whole candidate; the presence proof held, and it left one P3 (a test double that stays held when a loading assertion of one case fails: injected-only by the Architect's reading, and filed as a follow-up) and one P4 text finding. The second brake decision (#2034) landed the candidate with its blocks as revision 3 has them, and the orchestrator corrected the text under it: the catalog can differ from the base's when an added read sees another catalog than the list held, with or without overlap, the parked BF-1205 and the suite predictions, and the follow-up row of section 9. After the code review of the built candidate (round 1: READY for every property but one P4 comment finding, which the orchestrator verified), the orchestrator corrected the comment of TN-1, which said that a snapshot reads the templates whenever the store holds a list although a snapshot that carries templates reads none, and the note of TN-7 that named its wording; no block of code changes.

**Status:** revision 3, after round 4 of the contract review and the second brake decision (#2034): final
**Issue:** #2034 (F412, its templates part). The issue and the row stay open.
**Depends on:** BF-1149 (the snapshot keeps the work types; merged).
**Tests:** 10 new runs in 1 existing file, and one route in an existing helper. Three calls in two existing cases get an `await`. Five more test files that mount the board or the Work tab change: three fixtures, one comment, and one exact list of requests, which now names the new one too. No assertion is weakened and no case is retired.
**Tree of every anchor:** `HEAD:ui` = `a97e4fa6bd6ea952453718ef17b0cac5292dd5c3` (read at `4bfa3abe6309fcfb56e6f071f42afbad0858bc42`, which holds batch 12). US, TA and TN are the same there as at `0fc581fe4bbf5b85ddd4b6741401815a0dbe2024`, where revisions 0 to 2 were read; the vessel's files were read only there. The orchestrator re-anchors on the tree the batch is built on.

## 0. Scope

The event stream's snapshot and the list of work templates. UI only.

**Short names:** **US** `ui/src/store/useStore.ts`; **WB** `ui/src/components/work/WorkBoard.tsx`; **WT** `ui/src/components/profile/ProfileWorkTab.tsx`; **RW** `src/probos/routers/workforce.py`; **TA** `ui/src/__tests__/workTabMoves.bf1149.test.tsx`; **TN** `ui/src/__tests__/helpers/workItemNetwork.ts`; **TR** `ui/src/__tests__/WorkStateReconciliation.issue1375.test.tsx`; **CF** `ui/src/__tests__/WorkBoard.createForms.bf1147.test.tsx`; **CR** `ui/src/components/profile/ProfileWorkTab.create.test.tsx`; **ES** `ui/src/components/profile/__tests__/AgentProfilePanel.escapeTabs.ad1308s2.test.tsx`; **IL** `ui/src/components/profile/__tests__/innerLayers.focusReturn.ad1308s3a.test.tsx`. Only US, WB, WT, TA, TN, TR, CF, CR, ES and IL change. An **opening** is a mount of the board or of the Work tab.

- **Files read:** git blobs US `508d3f4dcebd`, WB `43a38c0a18d5`, WT `e28a15461486`, TA `108651c1b9eb`, TN `d2c5f5c2257c`, TR `00cb262568c3`, CF `6b956bbb9e82`, CR `d8271aba3ee1`, ES `ae8551cdb83b`, IL `03957a5f9614`. The orchestrator records the sha256 of each.
- **Shared files.** None with BF-1207 (`CompactApp.tsx`) or BF-1209 (`KnowledgeBrowserPanel.tsx`), and batch 12 is in the tree above. Of batch 13, BF-1204, BF-1206 and BF-1209 share none; BF-1205, which was to change US in other regions (the draft's type and the first thread of a chat), is parked and changes nothing. All of them edit `DECISIONS.md` and `PROGRESS.md`.
- **SEARCH texts in US:** two places in the snapshot handler's workforce block, its first line and its last two lines of the `set`. Every US line number in this prompt is the base's.

| Blocks | New runs | On the base | Mutation rows | Whole suite on `main`'s `ui` tree, one test skipped |
|---|---|---|---|---|
| US-1, US-2, WT-1, WB-1, TN-1 to TN-7, TA-1 to TA-7, CF-1, CR-1 to CR-3, ES-1, TR-1, IL-1 (25) | 10 | 7 fail, 3 pass | 1 to 6 | 629 files, 7,812 passed |

## 1. Problem

The board and the Work tab draw their template picker from `workTemplates` (WB:760; WT:409). Today both read the list only at an opening that finds none (WB:289-291; WT:146-148).

The vessel sends one snapshot on each connection. It carries no templates (RW:106-126). The handler turns that into `null` (US:3578).

After a reconnect, the template picker of a board or a Work tab that stayed open is empty. It stays empty until the board or the tab is opened again.

**Reach.** Ordinary: every reconnect while the board or the Work tab is open. By reading; not measured in a browser.

## 2. Solution

**Rule.** A snapshot that carries no templates clears the list, as today. If a list was held until then, the handler starts one read of it. Every opening reads the list, also while one is held. The read itself and the pickers stay as they are.

| When the snapshot arrives | The list | `GET /api/templates` |
|---|---|---|
| a list is held, also an empty one; the snapshot carries none | `null`, then the answer fills it | one |
| the same, and that read fails (an answer that is not OK, no answer, or a body that is `null`) | `null`, unless another read has filled it | one; one more at each opening |
| the same, and the board or the tab is opened while that read runs | `null` at the mount, which reads too; the answer that arrives last is the list | two |
| no list is held: nothing was read yet, a read runs, or it failed | stays `null`; a read that runs still fills it | none |
| the snapshot carries templates (by reading, the vessel never does; an empty list counts as none, as today) | is replaced | none |

| When the board or the tab is opened | The list | `GET /api/templates` |
|---|---|---|
| no list is held | the answer fills it | one, as today |
| a list is held, also an empty one | stays until the answer replaces it; a read that fails leaves it | one; today none |

- **Why every opening reads.** A list that is held at an opening can be gone a moment later: the next snapshot clears it, and that snapshot's own read can fail. The opening's own answer then fills the picker, as it does today.
- **Neither mount can loop.** Both effects keep their empty dependencies, so each runs once for each mount. The answer changes the list, and a changed list mounts nothing.
- **Why it still clears the list.** The vessel can have restarted with other templates. A list that is kept would still be offered, with no sign, when the read fails.
- **Why in the handler.** `connected` turns true before the snapshot arrives (`ui/src/hooks/useWebSocket.ts:31-42`). A read that starts at that moment can be answered before the snapshot, which then clears its list. The handler starts its read after the clearing, and it already starts two such reads (US:3586-3587).
- **Cost, at a snapshot.** One more GET for each snapshot that carries no templates and arrives while a list is held (`workTemplates !== null`), also when both surfaces are closed. With no list held it starts none. By reading, one place builds the frame, once for each connection (`src/probos/ws_event_stream.py:692-725`).
- **Cost, at an opening.** One more GET for each opening while a list is held. Today such an opening reads nothing.
- **No order guard for answers.** When two reads overlap, the answer that arrives last is the list, as today. By reading, the vessel fills its templates only when its store is built (`src/probos/workforce.py:2823-2838`), so two answers of one vessel process are the same list. Two answers from before and after a restart can differ (Limits).
- **Whenever today's code would hold a list, this one holds a list too:** it clears at the same moments and makes every read that today's code makes. Which list it is can differ when an added read sees another catalog than the list held, as after a restart of the vessel, whether or not reads overlap, or when an OK answer carries no usable list. The proof:
  1. Only the snapshot clears the list, and it does so at the same moments as today. A snapshot that carries templates writes the same list in both.
  2. Today's only read is the one of an opening that finds `null`. Here every opening reads, so each read that today's code makes is made here too, at the same moment. That it gets the same answer takes the vessel's answer as independent of the page's extra GETs.
  3. A read that succeeds writes a list, and one that fails writes nothing (US:3118-3127). So if today's code holds a list that a read brought, that read was answered after the last clearing. The same answer filled the list here, and nothing has cleared it since.
- **An opening with a list held** shows that list while its read runs. Both pickers key their buttons by the template's id (WB:768; WT:410), so an answer with the same templates replaces no button.
- **A template he has already opened** stays open with what he typed. The forms hold their own copy (WB:273-274; WT:410).

### Limits

- **The picker is empty while the read runs.** Before this change it stayed empty. By reading, the focus on one of its templates is lost at the snapshot, as before, and an answer that lacks the focused template removes its button and loses the focus too (not measured in a browser). The read has no deadline, as before.
- **If that read fails, the picker stays empty, and nothing says so,** as after every snapshot before this change, unless another read fills it. The next opening reads again, as every opening does. A further snapshot starts no read while no list is held.
- **Two reads across a restart of the vessel, and an opening that sees another catalog.** If an answer of the old process arrives after the answer of the new one, the old list stays until another read succeeds, the next snapshot or a page reload. The base has the same case when the read of a mount is on its way while the vessel restarts. The reads need not overlap for the catalog to differ from the base's: a list read from the old process can stay held while the new one starts, and a new opening then reads the new catalog where the base keeps the old list (a freshening, which S-7 models). The reads that this change adds give both more occasions.
- **A first read that failed** is still tried again only at the next mount.
- **An OK answer without a list.** An object whose `templates` is absent or falsy gives an empty list (US:3123). A body that is `null` is a failed read. A truthy `templates` that is not a list is stored unchecked, and the picker cannot draw it. All three are as at every read today, but there are more reads: at an opening with a list held, such an answer, the `null` body apart, now replaces a good list. By reading, the vessel always sends a list (RW:173-174).
- **Bookings and resources** are still emptied by every snapshot (section 9).

### Rejected

- **Leaving the old condition at the mounts** (revisions 0 to 2). A list that the snapshot's path keeps or brings back then cancels an opening's read, and that read is needed when the snapshot's read fails. Each review round found one such order (P2, ordinary reach, worse than the base):
  1. Round 1: the list was kept and its read failed. No later opening read again.
  2. Round 2: the tab was opened while the read ran, and skipped its own. The read then failed and cleared the list.
  3. Round 3: the read after one snapshot brought the list back, so the opening skipped its read. The next snapshot cleared the list, and its own read failed. On the base the opening's answer fills the picker (S-6).
- **A mark in the store that a read is needed:** every opening reads, so nothing has to be marked.
- **Keeping the list with no read:** it hides a restarted vessel's templates.
- **A read at the mounts when `connected` changes** (BF-1149's way for the work types): it starts before the snapshot, which then clears an answer that came early (Why in the handler).
- **A read at every snapshot:** it adds a request for every page that never opens the picker.
- **BF-1149's order guard:** its one case is an overlap across a restart (Limits), which the base has too.
- **Keeping the list on the screen while the read runs** (revision 1): if the read fails, the picker goes on offering templates that a restarted vessel may not have, with no sign. It would save one round trip of an empty picker.
- **A read in both components when the list becomes `null`:** with both open two reads start, and each component gets an effect that depends on the list it fills.
- **Templates in the vessel's snapshot:** a vessel change.

## 3. The change

**US-1.** The SEARCH text occurs once in `ui/src/store/useStore.ts`.

```
<<<<<<< SEARCH
          const wf = (data as any).workforce;
=======
          const wf = (data as any).workforce;
          const hadTemplates = get().workTemplates !== null;
>>>>>>> REPLACE
```

**US-2.** The SEARCH text occurs once in `ui/src/store/useStore.ts`.

```
<<<<<<< SEARCH
            workTemplates: wf.templates?.length ? wf.templates : null,
          });
=======
            workTemplates: wf.templates?.length ? wf.templates : null,
          });
          // BF-1208 (#2034 F412): the event stream's snapshot carries no templates, and a board or a Work tab that is open reads
          // them only when it mounts. So a list that was held is read again here. Until the answer, a mount still reads.
          if (hadTemplates && get().workTemplates === null) void get().fetchWorkTemplates();
>>>>>>> REPLACE
```

**WT-1.** The SEARCH text occurs once in `ui/src/components/profile/ProfileWorkTab.tsx`. The effect keeps its empty dependencies.

```
<<<<<<< SEARCH
    if (!workTemplates) fetchWorkTemplates();
=======
    // BF-1208 (#2034 F412): also while a list is held. The next snapshot clears that list, and its own read can fail.
    void fetchWorkTemplates();
>>>>>>> REPLACE
```

**WB-1.** The SEARCH text occurs once in `ui/src/components/work/WorkBoard.tsx`. The effect keeps its empty dependencies.

```
<<<<<<< SEARCH
    if (!workTemplates) fetchWorkTemplates();
=======
    // BF-1208 (#2034 F412): also while a list is held. The next snapshot clears that list, and its own read can fail.
    void fetchWorkTemplates();
>>>>>>> REPLACE
```

## 4. Tests

The cases go into TA. It mounts the real Work tab on the real store and already sends the vessel's snapshot; S-7 also mounts the real board. Its doubles are TN's `fetch`, which keeps every request it does not know in `unexpected` and fails the case on it, and TN's filter on `console.error`. Each SEARCH occurs once.

### The helper (TN)

**TN-1.**

```
<<<<<<< SEARCH
 *        the answers a case planned, one each; after them the built-in types and `field_repair` (BF-1149)
=======
 *        the answers a case planned, one each; after them the built-in types and `field_repair` (BF-1149)
 *   GET  /api/templates
 *        the answers a case planned, one each; after them an empty list. Each mount of the board or the Work tab asks for
 *        it, and so does a state snapshot that clears a held list (BF-1208)
>>>>>>> REPLACE
```

**TN-2.**

```
<<<<<<< SEARCH
  planTypes(...answers: PlannedAnswer[]): void;
=======
  planTypes(...answers: PlannedAnswer[]): void;
  /** Answers for the next reads of the templates, one each. */
  planTemplates(...answers: PlannedAnswer[]): void;
>>>>>>> REPLACE
```

**TN-3.**

```
<<<<<<< SEARCH
  const plannedTypes: PlannedAnswer[] = [];
=======
  const plannedTypes: PlannedAnswer[] = [];
  const plannedTemplates: PlannedAnswer[] = [];
>>>>>>> REPLACE
```

**TN-4.**

```
<<<<<<< SEARCH
    if (url === '/api/recreation/active') return Response.json({ game: null });
=======
    if (url === '/api/templates') return (plannedTemplates.shift() ?? (() => Response.json({ templates: [] })))();
    if (url === '/api/recreation/active') return Response.json({ game: null });
>>>>>>> REPLACE
```

**TN-5.**

```
<<<<<<< SEARCH
    if (!/^(Work item request failed|Failed to fetch work types)/.test(String(args[0]))) print(...args);
=======
    if (!/^(Work item request failed|Failed to fetch (work types|templates))/.test(String(args[0]))) print(...args);
>>>>>>> REPLACE
```

**TN-6.**

```
<<<<<<< SEARCH
    planTypes: (...answers) => { plannedTypes.push(...answers); },
=======
    planTypes: (...answers) => { plannedTypes.push(...answers); },
    planTemplates: (...answers) => { plannedTemplates.push(...answers); },
>>>>>>> REPLACE
```

**TN-7.** The header names the other double. TN-1's "a held list" is the list that the store holds when the snapshot arrives.

```
<<<<<<< SEARCH
 * Any other request, and a POST for which nothing is planned, gets a 404 and is kept in `unexpected`. */
=======
 * Any other request, and a POST for which nothing is planned, gets a 404 and is kept in `unexpected`.
 * It also filters `console.error`: the store's lines about a work-item request, a read of the work types or a read of the
 * templates that failed are dropped, and any other line is printed. */
>>>>>>> REPLACE
```

### The cases (TA)

**TA-1.**

```
<<<<<<< SEARCH
/** BF-1149 (#2034 F394, F395): a blocked or failed card of the Work tab offers the moves that its work type allows. */
=======
/** BF-1149 (#2034 F394, F395): a blocked or failed card of the Work tab offers the moves that its work type allows.
 * BF-1208 (#2034 F412, the last describe): after a state snapshot the page reads the work templates again, and every opening of
 * the Work tab or the board reads them.
 * The doubles are those of `installWorkItemNetwork`: `fetch`, and a filter on the store's own `console.error` lines. */
import type { ReactElement } from 'react';
>>>>>>> REPLACE
```

**TA-2.**

```
<<<<<<< SEARCH
import type { WorkItemView, WorkTypeDefinitionView } from '../store/types';
import { useStore } from '../store/useStore';
=======
import WorkBoard from '../components/work/WorkBoard';
import type { WorkItemTemplateView, WorkItemView, WorkTypeDefinitionView } from '../store/types';
import { useStore, workItemReconciler } from '../store/useStore';
>>>>>>> REPLACE
```

**TA-3.** The snapshot now waits for the reads that it starts, so that their answers reach the store inside `act`.

```
<<<<<<< SEARCH
function snapshot(workforce: Record<string, unknown>): void {
  act(() => {
    useStore.getState().handleEvent({
      type: 'state_snapshot', timestamp: 1, stream: { generation: GENERATION, sequence: 0 },
      data: {
        agents: [], connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0, workforce,
      },
    });
  });
}
=======
/** The store takes an answer within these turns, and the reconciler has no read left. */
async function answered(): Promise<void> {
  for (let turn = 0; turn < 5; turn += 1) await new Promise(next => setTimeout(next, 0));
  await workItemReconciler.whenIdle();
}

/** A snapshot arrives, and the reads that it starts are answered, except one that a case holds. */
async function snapshot(workforce: Record<string, unknown>): Promise<void> {
  await act(async () => {
    useStore.getState().handleEvent({
      type: 'state_snapshot', timestamp: 1, stream: { generation: GENERATION, sequence: 0 },
      data: {
        agents: [], connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0, workforce,
      },
    });
    await answered();
  });
}
>>>>>>> REPLACE
```

**TA-4** (M-5).

```
<<<<<<< SEARCH
    snapshot({ work_items: [], bookings: [], resources: [] });
=======
    await snapshot({ work_items: [], bookings: [], resources: [] });
>>>>>>> REPLACE
```

**TA-5** (M-6, its first snapshot).

```
<<<<<<< SEARCH
    snapshot({
      work_items: [], bookings: [], resources: [],
      work_types: [workType('field_repair', 'done failed', 'blocked>cancelled')],
=======
    await snapshot({
      work_items: [], bookings: [], resources: [],
      work_types: [workType('field_repair', 'done failed', 'blocked>cancelled')],
>>>>>>> REPLACE
```

**TA-6** (M-6, its second snapshot).

```
<<<<<<< SEARCH
    snapshot({ work_items: [], bookings: [], resources: [], work_types: [] });
=======
    await snapshot({ work_items: [], bookings: [], resources: [], work_types: [] });
>>>>>>> REPLACE
```

**TA-7.**

```
<<<<<<< SEARCH
    expect(isBefore(screen.getByText(FINAL), note)).toBe(true);
  });
});
=======
    expect(isBefore(screen.getByText(FINAL), note)).toBe(true);
  });
});

describe('BF-1208 a snapshot and the templates that were read', () => {
  /** The workforce block as the vessel sends it: no templates and no work types (src/probos/routers/workforce.py:122-126). */
  const AS_SENT = { work_items: [], bookings: [], resources: [] };
  const template = (template_id: string, name: string): WorkItemTemplateView => ({
    template_id, name, description: '', work_type: 'task', title_pattern: name, category: 'ops', estimated_tokens: 0,
    default_priority: 3, tags: [], default_steps: [], variables: [], ttl_seconds: null,
  });
  const FIRST = [template('tpl-health', 'Crew health check'), template('tpl-weekly', 'Weekly report')];
  const NEWER = [template('tpl-patrol', 'Patrol log')];
  const PICKER_FIRST = ['Crew health check', 'Weekly report', 'Cancel'];
  const PICKER_NEWER = ['Patrol log', 'Cancel'];
  const PICKER_EMPTY = ['Cancel'];
  const lists = (templates: readonly WorkItemTemplateView[]) => (): Response => Response.json({ templates });

  const templateReads = (): number => net.reads.filter(url => url === '/api/templates').length;
  /** The buttons of the open picker. No card is on the tab, so Cancel is the picker's own. */
  const offered = (): Array<string | null> =>
    within(screen.getByText('Cancel').parentElement!).getAllByRole('button').map(button => button.textContent);

  /** The Work tab is mounted, and then its template picker is opened. */
  async function openTab(): Promise<void> {
    render(<ProfileWorkTab agentId="worf" />);
    fireEvent.click(screen.getByText('From Template'));
    await act(async () => { await answered(); });
  }

  /** The same with no list read before, and with the answers of the reads planned. */
  async function openPicker(...answers: PlannedAnswer[]): Promise<void> {
    net = installWorkItemNetwork([]);
    useStore.setState({ workTemplates: null });
    net.planTemplates(...answers);
    await openTab();
  }

  /** A read of the templates that stays unanswered until `release`. */
  function heldTemplates(): { answer: PlannedAnswer; release: (answer: () => Response) => Promise<void> } {
    let resolve!: (response: Response) => void;
    const pending = new Promise<Response>((done) => { resolve = done; });
    return {
      answer: () => pending,
      release: async (answer) => {
        await act(async () => {
          resolve(answer());
          await answered();
        });
      },
    };
  }

  it('S-1 a snapshot as the vessel sends it empties the open picker, and one read fills it again', async () => {
    const second = heldTemplates();
    try {
      await openPicker(lists(FIRST), second.answer);
      expect(offered(), 'premise: the tab read the templates').toEqual(PICKER_FIRST);
      expect(templateReads(), 'premise: it read them once').toBe(1);

      await snapshot(AS_SENT);
      expect(useStore.getState().liveGeneration, 'premise: the snapshot was taken').toBe(GENERATION);
      expect(offered()).toEqual(PICKER_EMPTY);
      expect(templateReads()).toBe(2);
    } finally {
      await second.release(lists(NEWER));
    }
    expect(offered()).toEqual(PICKER_NEWER);
    expect(templateReads()).toBe(2);
  });

  it.each([
    ['an error', refusal(503, 'Workforce engine not enabled')],
    ['no answer', noAnswer],
    ['a body that is null', () => Response.json(null)],
  ] as Array<[string, PlannedAnswer]>)('S-2 [%s] when the read after a snapshot fails, opening the tab again reads the templates', async (_name, answer) => {
    await openPicker(lists(FIRST), answer, lists(NEWER));
    expect(offered(), 'premise: the tab read the templates').toEqual(PICKER_FIRST);

    await snapshot(AS_SENT);
    expect(templateReads()).toBe(2);
    expect(offered()).toEqual(PICKER_EMPTY);

    cleanup();
    await openTab();
    expect(templateReads()).toBe(3);
    expect(offered()).toEqual(PICKER_NEWER);
  });

  it('S-3 a snapshot starts no read while no list is held, and the first read still fills the picker', async () => {
    const first = heldTemplates();
    try {
      await openPicker(first.answer);
      expect(templateReads(), 'premise: the first read runs').toBe(1);
      expect(useStore.getState().workTemplates, 'premise: no list is held').toBeNull();

      await snapshot(AS_SENT);
      expect(useStore.getState().liveGeneration, 'premise: the snapshot was taken').toBe(GENERATION);
      expect(templateReads()).toBe(1);
      expect(offered()).toEqual(PICKER_EMPTY);
    } finally {
      await first.release(lists(FIRST));
    }
    expect(offered()).toEqual(PICKER_FIRST);
    expect(templateReads()).toBe(1);
  });

  it('S-4 a snapshot that carries templates replaces the list and starts no read', async () => {
    await openPicker(lists(FIRST));
    expect(offered(), 'premise: the tab read the templates').toEqual(PICKER_FIRST);

    await snapshot({ ...AS_SENT, templates: NEWER });
    expect(offered()).toEqual(PICKER_NEWER);
    expect(templateReads()).toBe(1);
  });

  it('S-5 a tab that is opened while the read after a snapshot runs reads too, and keeps its list when the older read fails', async () => {
    const older = heldTemplates();
    try {
      await openPicker(lists(FIRST), older.answer, lists(NEWER));
      await snapshot(AS_SENT);
      expect(templateReads()).toBe(2);

      cleanup();
      await openTab();
      expect(templateReads()).toBe(3);
      expect(offered()).toEqual(PICKER_NEWER);
    } finally {
      await older.release(refusal(503, 'Workforce engine not enabled'));
    }
    expect(offered()).toEqual(PICKER_NEWER);
    expect(templateReads()).toBe(3);
  });

  it('S-6 the read of a tab that was opened between two snapshots fills the picker when the read after the second one fails', async () => {
    const opening = heldTemplates();
    // The answer goes with the moment at which a read is asked for and not with its number: code that makes fewer reads gets
    // the same answer at the same moment.
    let answerNow: PlannedAnswer = lists(FIRST);
    const byMoment: PlannedAnswer = () => answerNow();
    try {
      await openPicker(byMoment, byMoment, byMoment, byMoment);
      expect(offered(), 'premise: the tab read the templates').toEqual(PICKER_FIRST);
      await snapshot(AS_SENT); // a read that starts here succeeds

      cleanup();
      answerNow = opening.answer;
      await openTab();

      answerNow = refusal(503, 'Workforce engine not enabled');
      await snapshot(AS_SENT);
      expect(offered()).toEqual(PICKER_EMPTY);
    } finally {
      await opening.release(lists(FIRST));
    }
    expect(offered()).toEqual(PICKER_FIRST);
  });

  it.each([
    ['the Work tab', <ProfileWorkTab agentId="worf" />],
    ['the board', <WorkBoard />],
  ] as Array<[string, ReactElement]>)('S-7 [%s] an opening with a list held shows it and reads once', async (_name, surface) => {
    net = installWorkItemNetwork([]);
    useStore.setState({ workTemplates: FIRST });
    net.planTemplates(lists(NEWER));
    render(surface);
    fireEvent.click(screen.getByText('From Template'));
    expect(screen.getByText('Weekly report'), 'premise: the held list is shown').toBeInTheDocument();

    await act(async () => { await answered(); });
    expect(templateReads()).toBe(1);
    expect(screen.getByText('Patrol log')).toBeInTheDocument();
    expect(screen.queryByText('Weekly report')).toBeNull();
  });
});
>>>>>>> REPLACE
```

| Case | `/api/templates` reads, in order | On the base: the first failing assertion |
|---|---|---|
| S-1 | the mount's; the snapshot's, held | `expect(templateReads()).toBe(2)` after the snapshot. It receives 1 |
| S-2 (3 runs) | the mount's; the snapshot's, which fails; the second mount's | `expect(templateReads()).toBe(2)`. It receives 1 |
| S-3 | the mount's, held | none: it passes on the base and guards today's behaviour |
| S-4 | the mount's | none: it passes on the base and guards today's behaviour |
| S-5 | the mount's; the snapshot's, held, which fails last; the second mount's | `expect(templateReads()).toBe(2)`. It receives 1 |
| S-6 | the mount's; the first snapshot's; the second mount's, held; the second snapshot's, which fails | none: it passes on the base, which makes the first and the third of these reads. It fails on the candidate with WT's old condition put back (row 5) |
| S-7 (2 runs) | the mount's | `expect(templateReads()).toBe(1)`. It receives 0 |

- **S-1 to S-5 keep their counts:** every mount in them finds no list.
- **The openings.** S-2 opens the tab after the snapshot's read has failed, S-5 while it runs, and S-6 after it has succeeded.
- **S-6 plans its answers by moment.** A queue would give the base the first snapshot's unused answer at the second mount.
- **Held answers.** S-1, S-3, S-5 and S-6 each hold one answer. Everything that can throw stands in the `try`, and the `finally` releases it.
- **Timers.** The cases themselves use only the zero-delay turns of `answered`, and each is awaited. `fetchWorkTemplates` and the snapshot's read of the active game set none. Two other reads each set the 15 s deadline of `requestResource` (`ui/src/utils/resourceState.ts:14, 102-105`): the reconciler's for the mounted tab (`ui/src/store/workItemReconciliation.ts:574, 713-714`) and the snapshot's of the build queue (`ui/src/store/buildQueueRead.ts:49`). Its `finally` clears the deadline (`:114-117`), and TN answers both reads at once.
- **The board** draws the same list (WB:760). S-7 mounts it; its work-item reads have the same deadline as the tab's, and TN answers them at once.

### The other files that mount the board or the Work tab

Each SEARCH occurs once in its file.

**CF-1.** Without it TN's empty list replaces the one that the four template cases press.

```
<<<<<<< SEARCH
  useStore.setState({ workTemplates: [WEEKLY] });
=======
  useStore.setState({ workTemplates: [WEEKLY] });
  net.planTemplates(() => Response.json({ templates: [WEEKLY] })); // BF-1208: the board reads them when it mounts
>>>>>>> REPLACE
```

**CR-1.** The helper.

```
<<<<<<< SEARCH
    createWorkItem,
  });
}
=======
    createWorkItem,
  });
}

/** BF-1208: the answer to a read of the templates is the very list that the store holds, so nothing is drawn again. */
const heldTemplates = () => ({ ok: true, json: async () => ({ templates: useStore.getState().workTemplates }) });
>>>>>>> REPLACE
```

**CR-2.**

```
<<<<<<< SEARCH
  // The component reads its agent's work on mount; stub every list page as empty.
  global.fetch = vi.fn(async () => ({
    ok: true,
    json: async () => ({ work_items: [], count: 0 }),
  })) as unknown as typeof fetch;
=======
  // The component reads the templates and its agent's work on mount; stub every list page of work as empty.
  global.fetch = vi.fn(async (url: RequestInfo | URL) => (String(url) === '/api/templates'
    ? heldTemplates()
    : { ok: true, json: async () => ({ work_items: [], count: 0 }) })) as unknown as typeof fetch;
>>>>>>> REPLACE
```

**CR-3.**

```
<<<<<<< SEARCH
    global.fetch = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => (init?.method === 'POST'
      ? posts(String(url), JSON.parse(String(init.body)))
      : Response.json({ work_items: [], count: 0 }))) as unknown as typeof fetch;
=======
    global.fetch = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => {
      if (init?.method === 'POST') return posts(String(url), JSON.parse(String(init.body)));
      return String(url) === '/api/templates' ? heldTemplates() : Response.json({ work_items: [], count: 0 });
    }) as unknown as typeof fetch;
>>>>>>> REPLACE
```

**ES-1.** Without it the answer empties the list that two cases press.

```
<<<<<<< SEARCH
    // The Work tab reads its agent's work on mount; every list page is empty.
=======
    // BF-1208: the Work tab reads the templates on mount. The answer is the very list that the store holds, so nothing is
    // drawn again.
    if (path === '/api/templates') return { ok: true, json: async () => ({ templates: useStore.getState().workTemplates }) };
    // The Work tab reads its agent's work on mount; every list page is empty.
>>>>>>> REPLACE
```

**TR-1.** The case pins every request of a board's mount. It still does, and the new one is named.

```
<<<<<<< SEARCH
    expect(urls).toEqual(BUCKET_TEMPLATES);
    expect(columnTitles('BACKLOG')).toEqual([expect.stringMatching(/^Work a/)]);
=======
    // BF-1208: the board also reads the templates when it mounts, once. It asks for nothing else.
    expect(urls.filter(url => url !== '/api/templates')).toEqual(BUCKET_TEMPLATES);
    expect(urls.filter(url => url === '/api/templates')).toHaveLength(1);
    expect(columnTitles('BACKLOG')).toEqual([expect.stringMatching(/^Work a/)]);
>>>>>>> REPLACE
```

**IL-1.** The comment would be false. The double's answer gives an empty list, which is what the store holds.

```
<<<<<<< SEARCH
/** The work tab reads these on mount; empty templates keep it from fetching them. */
=======
/** What the work tab draws from. It reads the templates on mount (BF-1208), and the answer here carries none. */
>>>>>>> REPLACE
```

### Census of the tests that mount the board or the Work tab

`rg -l "\bProfileWorkTab\b|\bWorkBoard\b" ui/src` prints 32 files: 4 production files and 28 test files. Of the 28, 15 stub the component, 2 call only the store (`WorkBoard.test.ts`, `ProfileWorkTab.test.ts`) and 11 render it. One more renders the real tab without naming it: `AgentProfilePanel.avatarPlacement`, which presses Work in the real crew room (`:146`). By a search for a press of Work, no other file that renders the crew room opens that tab.

| File | The list at the mount | The answer to the new read | Act lines | What the prompt does |
|---|---|---|---|---|
| TA, its 30 existing runs | `[]` | TN's empty list | no rise: it arrives inside `settled()` | nothing more |
| `workItemChanges.bf1146` | `[]` | TN's empty list | the same | nothing: it compares its reads only after the mount (`:158, 166, 191`), and its S-1 mounts nothing |
| CF | one template | planned by CF-1 | the same | CF-1 |
| CR | `[]`, or two templates | the held list itself | no rise: the same list renders nothing | CR-1 to CR-3 |
| ES | one template | the held list itself | the same | ES-1 |
| IL | `[]` | an object without `templates`: `[]` | no rise: each case goes on with `user-event`, whose wrapper turns the act check off until the answer is in | IL-1, a comment |
| `ad1192OwnedWorkSurfaces` | `[]` | the same | no rise: each case goes on to a `findBy` or a `waitFor`, with the same wrapper | nothing |
| TR, 19 mounts | `[]` | 4 mounts use the double that throws (TR:166, 233, 272, 488). The other 15 get a 404 from `serveWorkItems` (TR:560), which logs nothing | no rise: a failed read writes nothing | TR-1. The other assertions on its requests look only at work-item URLs |
| `WorkBoard.ad1321`, `.bf332`, `.bf604` | the mocked store's | none: `fetchWorkTemplates` is a `vi.fn()` | no rise | nothing |
| `AgentProfilePanel.avatarPlacement` | `null` | the base reads too | no rise | nothing |

**The console.** A failed read by a throw prints `Failed to fetch templates:`. TR gets 8 more such lines than on the base: 4 at its mounts and 4 at its snapshots (below). No other file gets one.

### Census of the tests that send a snapshot

`rg -l "state_snapshot" ui/src` prints 32 files. Two are production (US, and a comment in `IntentSurface.tsx`). The other 30 are 29 test files and the helper `helpers/ad1378Routes.ts`.

The handler touches the list only when the frame has a `workforce` block. `rg -n "workforce" ui/src ui/e2e` and a search of the JSON fixture show that three of the 30 send one:

| File | A list is held | More GETs at its snapshots | What the prompt does |
|---|---|---|---|
| TA, M-5 and M-6 | `[]`, from TN:134 | 1 and 2 | TN-4 adds the route. Without it `unexpected` fails both cases |
| TR, its four cases with a captured stream: the promoted turn, the native child, the restart, and the case that renders `BridgePanel` (TR:148, 249, 463, 739) | `[]` (TR:133) | 4, one in each case; with its 19 mounts TR makes 23 more. The fixture `ui/e2e/fixtures/issue1375_work_state.json` has its snapshots at lines 8, 175, 301 and 355, and two cases use the one at 175. The restart case delivers two: the first clears the list and its read brings none, so no list is held at the second | nothing for these. Three cases use a double that throws for any URL outside its captured routes, before it records anything (TR:76). The fourth's records the URL and throws, and its assertion looks only at work-item URLs (TR:741-751). The store logs the failure, and the list is `null`, as on the base. These four log lines are 4 of TR's 8 |
| `ui/src/store/__tests__/workItemReconciliation.test.ts:1402-1408` | `null`: the file never sets it | 0 | nothing |

The other 27 send no `workforce` block or no snapshot of their own, so nothing changes for them. `useStore.test.ts` and `ad1378Routes.ts` are among them. The two other users of TN, `workItemChanges.bf1146` and `WorkBoard.createForms.bf1147`, send no snapshot.

**No browser row.** The change is a store handler, a read, and the condition of two mount effects. jsdom delivers the same frame and mounts and unmounts the real components. No layout changes, and nothing moves the focus but what the Limits name.

**Existing browser specs are not affected.**
- The three that list `/api/templates` (`ad1312s3-settings`, `ad1312s4-administration`, `bf1064-pending-focus`) get a snapshot without a `workforce` block (`ui/e2e/_helpers.ts:287-299`).
- `ad1192-owned-steps.spec.ts` writes `[]` as it opens the board (`:79-85`) and the tab (`:104-116`), against a real backend. Each mount now adds one GET to that backend, and a snapshot can add one. By reading, its request guard allows it (`:37-48`), no assertion reads the templates, and no picker is open.
- Six more specs open the board or the tab: `ad1308s2b-band`, `ad1308s3a-lifecycle`, `ad1308s3c-layout`, `ad1308s3e-closing`, `ad1312s3-settings` and `meeting-avatars`. They write no list, so a first opening reads on the base too. Only `ad1312s3-settings` answers that read; a second opening there can add one GET, and its ledger refuses only writes (`:260`).

## 5. Enumeration

**The class:** the snapshot handler empties what the snapshot does not carry (US:3463-3589).

| State | Verdict |
|---|---|
| `workTemplates` | **the defect**: still emptied, and now read again here |
| `workTypeDefinitions` | none: BF-1149 |
| `workBookings`, `bookableResources` | emptied by every snapshot: they stay on F412 (section 9) |
| tasks, notifications, Ward Room channels, assignments, scheduled tasks | none: each is written only when the snapshot carries it (US:3525, 3548, 3553, 3562, 3566) |
| work items | none: rows are added and never removed (`ui/src/store/workItemReconciliation.ts:376-394`) |

**Writers of `workTemplates`** (`rg -n "workTemplates" ui/src ui/e2e`):
- `rg -l "workTemplates|fetchWorkTemplates" ui/src ui/e2e` prints 16 files: US, WB, WT and the 13 below.
- Production: the initial `null` (US:1852), the read (US:3123) and the snapshot (US:3578).
- Tests that call the real read with a faked `fetch`: `ui/src/__tests__/WorkBoard.test.ts:212-223`, which also asserts the initial `null`, and `ProfileWorkTab.test.ts:132-138`. Both are in Run B.
- Tests that write the real store: `ad1192OwnedWorkSurfaces`, TN, `ProfileWorkTab.test.ts`, `ProfileWorkTab.create`, `AgentProfilePanel.escapeTabs.ad1308s2`, `WorkBoard.createForms.bf1147`, `innerLayers.focusReturn.ad1308s3a`, TR, and the browser spec `ad1192-owned-steps`.
- `WorkBoard.bf332`, `.ad1321` and `.bf604` mock the store.

**Readers:** WB:246, 290, 760 and WT:61, 147, 409.

## 6. Mutation table

6 rows: 4 in US, 1 in WT, 1 in WB. Each `old` occurs once in the final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | US | `if (hadTemplates && get().workTemplates === null) void get().fetchWorkTemplates();` | `void hadTemplates;` | S-1, S-2, S-5 |
| 2 | US | `const hadTemplates = get().workTemplates !== null;` | `const hadTemplates = true;` | S-3 |
| 3 | US | `if (hadTemplates && get().workTemplates === null) void get().fetchWorkTemplates();` | `if (hadTemplates) void get().fetchWorkTemplates();` | S-4 |
| 4 | US | `workTemplates: wf.templates?.length ? wf.templates : null,` | `...(wf.templates?.length ? { workTemplates: wf.templates } : {}),` | S-1, S-2, S-5 |
| 5 | WT | `void fetchWorkTemplates();` | `if (!workTemplates) void fetchWorkTemplates();` | S-6, S-7 [the Work tab] |
| 6 | WB | `void fetchWorkTemplates();` | `if (!workTemplates) void fetchWorkTemplates();` | S-7 [the board] |

- **Row 1** is the base's handler. **Row 2** reads with no list held. **Row 3** reads although the snapshot brought templates. **Row 4** keeps the list and never reads it again. **Rows 5 and 6** put the old condition of each mount back.
- **Gone since revision 2:** the row that held an empty list while the read runs. Its killers needed a mount that skips its read, and none does now. What it still changes is one more GET at the snapshot after a failed read.
- **Bounded.** Every row runs TA only. No row changes an effect's dependencies or a function's identity. A snapshot starts at most one read of the templates, and a read starts no snapshot. No effect depends on the list: both mount effects have empty dependencies.

The campaign runs once, on the reviewed tree. Its baseline is TA (40 runs). Record the base tree and the sha256 of US, WT, WB, TA and TN.

## 7. Milestones

One Builder delegation, about 6 tool calls; stop and report at 12. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in US's snapshot handler or `fetchWorkTemplates`, or in WB, WT, RW, TA, TN, TR, CF, CR, ES or IL since the tree in the header goes to the Architect. So does a new test file that mounts the board or the Work tab. Repeat the searches of Absence Verified.
2. **Applies all blocks** in a scratch tree, records the sha256 of every file they change, and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of TA (30 expected), of Run B and of the whole suite.

| Run | Files |
|---|---|
| A (1) | TA |
| B (16) | TR, CF, CR, ES, IL, `workItemReconciliation.test`, `workItemChanges.bf1146`, `ad1192OwnedWorkSurfaces`, `WorkBoard.test`, `WorkBoard.ad1321`, `WorkBoard.bf332`, `WorkBoard.bf604`, `ProfileWorkTab.test`, `AgentProfilePanel.avatarPlacement`, `useStore.test`, `buildQueueReload.bf1155` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. TA is expected to read 0. BF-1149's record has 8 in CR, 4 in TR and 2 in ES, and 0 in the other files of Run B that it covers; it does not cover `AgentProfilePanel.avatarPlacement`, `useStore.test` and `buildQueueReload.bf1155`. By reading, no file gets more (section 4, the census of the mounts). More than 0 in TA, or a rise in a file of Run B, goes to the Architect. Silence nothing.

**Console lines.** Count `Failed to fetch templates` in the same way: 8 more in TR, none more in any other file.

| Step | Do | Oracle |
|---|---|---|
| M1 | the TN and TA blocks on the base; Run A | 40 run, 7 fail and 33 pass, each fail at the assertion of section 4, no hang |
| M2 | US-1, US-2, WT-1, WB-1 and the blocks of CF, CR, ES, TR and IL; Runs A and B | A 40 passed; B the same number of runs as on the base, 0 failed. TR-1 belongs here: on the base its second line fails, because the board reads no templates there |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 6 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- Both pickers, the create forms and `fetchWorkTemplates`. What the snapshot writes to the list does not change either. Both mount effects still run once at each mount; only their condition goes.
- The work types and their reads (BF-1149), and how the snapshot treats bookings, resources and work items.
- The vessel, its snapshot and its routes.

## 9. Follow-ups (not here)

**Closed by this change:** no row. F412 already names the bookings and the resources, so it is amended and **not ticked**. One new row is filed, after the merge (below).

**Amendment of F412 on #2034,** after the merge:

1. **Repaired by BF-1208:** the templates. After a snapshot that clears the list, the page reads it again, and the board and the Work tab read it every time they are opened.
2. **Stays on F412: the page has no lasting source for bookable resources and bookings** (P3, ordinary reach; by reading; size: medium).
   - **Resources.** The only production writer of `bookableResources` besides the initial value is the snapshot (US:3574), and the vessel always sends `[]` (RW:114, 125). So the list never fills, whatever the snapshot does.
     - The board's filter bar shows `Dept:` and `Agent:` with no choices (WB:409-411, 674-693).
     - "By Department" puts every item under "Unassigned" (WB:313-320, 392-394).
     - F412 says that a snapshot takes these choices away. They are never there.
   - **Bookings.** They come only with live `work_item_*` frames that carry one (US:4085-4101; `src/probos/workforce.py:11458, 11691`), and every snapshot empties them (US:3573). A card of the Work tab then loses its token count (WT:157-158, 268).
   - **Sources.** The vessel serves both by `GET /api/resources` and `GET /api/bookings` (RW:938-952, 967-979). Nothing under `ui/` reads either.
   - **Search terms** and the number of matching lines in the dump of #2034 (`dump-2034-b14sel.txt`), case-sensitive, then case-insensitive: `bookable` 1, 2; `department` 19, 20; `resource` 26, 36; `booking` 3, 3 (lines 2653, 2711 and 2939; only 2939 is F412); `swim` 0, 0. No row but F412 says this.

**New row for #2034** (the second brake decision, 2027-01-01: a follow-up of round four, not repaired here):

- **(P3, injected-only; pre-existing in its cause; by reading; size: small.)** **Case M3 of `ui/src/__tests__/WorkStateReconciliation.issue1375.test.tsx` (TR:633-645) releases its gate only when its two loading assertions pass.** Until `answer()` runs, the gate holds every request of the double, so when either assertion fails the held work-item reads stay pending (one at a time, `ui/src/store/workItemReconciliation.ts:520-543`, each with a 15 s deadline, `ui/src/utils/resourceState.ts:14, 102-105`) and, since this change, so does the board's template read, which has no deadline and which `whenIdle()` does not wait for; the `afterEach` then waits in `whenIdle()` past Vitest's default 10 s hook limit (`ui/vitest.config.ts` sets none).
  - **Reach:** a red M3 only: no green run and no product path reaches it. **Repair, when TR is next edited:** call `answer()` in a `finally`, which settles both reads; moving the 404 ahead of the gate would not. **Owner:** the HXI lane.

**For the main lane (vessel):** nothing.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. A snapshot as the vessel sends it clears the list, as on the base. If a list was held when it arrived, it starts exactly one `GET /api/templates`, whose answer fills the list.
2. With no list held a snapshot starts no read of the templates, and a read that runs still fills the list.
3. A snapshot that carries templates replaces the list and starts no read.
4. **Try to break this:** whenever the base would hold a list, this code holds one too, except as the Limits say. Section 2 has the proof, and its Rejected list has the three orders that broke the earlier revisions. Every mount of the board and the Work tab reads exactly once, whatever the list holds; a read that fails does not change the list; neither mount effect can loop.
5. S-1, S-2, S-5 and S-7 fail on the base at the assertion of section 4, and S-3, S-4 and S-6 pass there. S-6 fails on the candidate when WT's old condition is put back. No case makes a request that is not listed, and none of the ten new runs leaves a held answer behind, also when an assertion fails.
6. M-5 and M-6 assert what they asserted before.
7. The two censuses of section 4 name every test that mounts the board or the Work tab and every test that sends a snapshot with a `workforce` block, and each verdict is right. No assertion is weakened: TR-1 still pins every request of that mount.
8. The files compile under `strict`, and each `old` of section 6 occurs once in the final file.
9. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1208, claimed on #2173 (`8271500896`) and confirmed there (`8271534983`). The Architect found no use of it in the commit messages of all refs or in this tree on 2026-12-31. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1208 -- After a state snapshot the page reads the work templates again (<date>, #2034 F412)
- **The rule.** The event stream's snapshot carries no work templates and clears the list. If a list was held until then, the handler starts one read of it. The board and the Work tab read the list every time they are opened, also while one is held. A snapshot that carries templates replaces the list and starts no read.
- **Why both parts.** The handler's read fills a picker that stayed open. The two components used to skip their read while a list was held. Kept beside the handler's read, that condition made the page worse in one order: the list that the handler had brought back stopped an opening from reading, the next snapshot cleared it, and when that snapshot's read failed the picker stayed empty. Three rounds of the contract review each found such an order, so the condition went.
- **The comparison with the older code.** Whenever the older code would hold a list, this one holds a list too: it clears at the same moments and makes every read that the older code made. Which list it is can differ when an added read sees another catalog than the list held, as after a restart of the vessel, whether or not reads overlap, or when an OK answer carries no usable list.
- **Where the handler's read stands.** After the clearing, in the snapshot handler: the page reports the connection before the snapshot arrives, and a read that starts then can be cleared by it. When two reads overlap, the answer that arrives last is the list. By reading, the vessel fills its templates only when its store is built, so two answers of one vessel process are the same.
- **Cost.** One request for each snapshot that clears a held list, and one for each opening while a list is held.
- **What it does not cover.** The picker is empty while the handler's read runs. If that read fails, it stays empty with no sign until another read fills it; the next opening of the board or the tab starts one. If an answer from before a restart of the vessel arrives after one from after it, the older list stays until another read succeeds, the next snapshot or a page reload. Every snapshot still empties the bookings and the bookable resources; that part stays on F412.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1208 (<date>), #2034 -- After a state snapshot the page reads the work templates again.**`
  - Change names both parts: the handler's read after the clearing, and the reads of the board and the Work tab at every opening. Contract says that the mounts' condition was decided again at the round-three brake.
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: F412 stays open for the bookings and the bookable resources (section 9).
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: an open template picker fills again after a reconnect`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1208: after a state snapshot the page reads the work templates again (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1208 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - When the page connected to the vessel again, the template picker of a board or a Work tab that was already open became empty, until the board or the tab was opened again.
  - Now the page reads the templates once more after it has connected again, and the open picker fills again. The board and the Work tab also read them every time they are opened, not only when the page holds no list. A restarted vessel's templates show.
  - What it does not do: the picker is empty while that read runs. If the read fails, the picker stays empty with no sign, as it did after every new connection before, until another read fills it; opening the board or the tab again starts one. The list of bookings and the list of bookable resources are still emptied by every new connection; that part of the reported problem stays open.
  - It adds one request for each new connection that is made while the page holds a list of templates, and one each time the board or the Work tab is opened while it holds one.
  - The change was tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite with this change alone on `main`'s `ui` tree without batch 12: **629** files, **7,812** passed, 1 skipped (the measured base: 629 files, 7,802 passed). On the batch tree, add 10 passed and no file to its own base, which the orchestrator measures again.
- The prediction for the batch tree, always 631 files: batch 13, which is built first (BF-1204 3, BF-1206 9 and BF-1209 6 runs), measured 7,855 passed in its draft pull request's CI (batch 12 measured 7,837). This change adds 10 and makes it 7,865; with BF-1207 (5), batch 14 has 7,870.

**The Captain's optional live check.** Open the Work tab of a crew member, press From Template, restart the vessel and wait until the page is connected again. The templates come back in the picker, if the page could read them; if it stays empty, close the tab and open it again. This stores nothing if he creates nothing.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 6 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: BF-1155's read that the snapshot handler starts for what the snapshot does not carry. Not adopted: BF-1149's form, which keeps the list (section 2, Rejected).

**External.** None searched: this is one condition in our own store.

**Blind spots that the row does not name**

- Keeping the list alone would hide a restarted vessel's templates (section 2).
- A list that is held when the board or the tab is opened can be gone a moment later. So an opening reads whatever the page holds (section 2).
- One test pins the exact requests of a board's mount (TR:603), and a read that is added anywhere in the board breaks it.
- The resources that the row says are taken away never arrive, and bookings that did arrive are emptied too (section 9).

## 15. Verified Against Codebase (2026-12-31, tree `0fc581fe4`; the mounts and the tests that reach them 2027-01-01, tree `4bfa3abe6`)

| Claim | Line |
|---|---|
| the workforce block of the snapshot handler, and the reads it starts | US:3570-3581; 3586-3587 |
| the read: an answer that is not OK, and a throw, leave the list | US:3118-3127 |
| the order guard of the work types, which the templates do not have | US:1175-1176, 3103-3117 |
| the base's two mount effects with their condition and empty dependencies; both pickers, keyed by the template's id | WB:289-291, 757-776; WT:146-148, 407-416 |
| TR's exact list of a board mount's requests; the same assertion at TR:705 is for the Operations body, which mounts neither surface | TR:598-606, 700-706 |
| `serveWorkItems` records every URL and answers 404 outside the work items | TR:555-560 |
| the held lists of CF, CR, ES and IL, and their doubles | CF:24-29; CR:16-37, 108-119; ES:107, 113-123; IL:106-109, 207-214 |
| the testing library's wrapper turns the act check off and waits one timer turn | `ui/node_modules/@testing-library/react/dist/pure.js:83-103` |
| the crew room mounts the real tab when Work is pressed; the one unnamed user | `ui/src/components/profile/AgentProfilePanel.tsx:889`; `AgentProfilePanel.avatarPlacement.test.tsx:145-146` |
| the forms hold the chosen template themselves | WB:273-274, 768; WT:67-71, 410 |
| a failed create from a template is reported with the vessel's reason | WT:139-144, 437-439; RW:194-209 |
| the vessel's block has three keys, also without a work-item store; the key is always sent | RW:112-126; `src/probos/ws_event_stream.py:290-298` |
| one snapshot for each accepted connection | `src/probos/ws_event_stream.py:692-725` |
| `connected` is set when the socket opens; frames come after it; a closed socket is opened again after 1 s, doubling to 30 s | `ui/src/hooks/useWebSocket.ts:31-63` |
| templates are registered only when the vessel's store is built | `src/probos/workforce.py:851-863, 2823-2838` |
| the templates route: 503 without the store, otherwise a list | RW:166-174 |
| TN holds `[]` and keeps an unknown request in `unexpected` | TN:86-89, 120, 134 |
| M-5 and M-6 send the snapshot; the `afterEach` checks `unexpected` | TA:20-27, 167-190 |
| TR's double throws before it records; the double of its `BridgePanel` case records and throws | TR:73-82; 741-744 |
| TR's four cases that deliver a captured stream | TR:169, 276, 491 and 499, 746 |
| an untouched template form closes when the tab unmounts, so S-2's second opening starts with the picker closed | WT:80; `ui/src/store/workTabForms.ts:38-48` |
| the 15 s deadline of a resource read and its cleanup | `ui/src/utils/resourceState.ts:14, 102-105, 114-117, 141-147` |
| the name `hadTemplates` is free in US, and each SEARCH text of section 3 occurs once | `hadTemplates` in US: 0; US:3571; US:3578-3579; WT:147; WB:290 |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no other production writer or reader of the list | `workTemplates\|fetchWorkTemplates` over `ui/src` and `ui/e2e` (`\|` stands for the bar) | US 6 lines, WB 4, WT 4; the rest are tests, named in section 5 |
| no other production caller of the read on the base | `fetchWorkTemplates();` over the `.ts` and `.tsx` files of `ui/src` | 4 lines: WT:147, WB:290, and two tests of the store |
| no other test file names a surface | `\bProfileWorkTab\b\|\bWorkBoard\b` over `ui` without `node_modules` and `dist` | 32 files in `ui/src` (4 production, 28 tests) and `ad1192-owned-steps.spec.ts` |
| the page does not mount its effects twice | `StrictMode` in `ui/src/main.tsx` | 0 |
| no test of the vessel reads the two components as text | `WorkBoard\.tsx\|ProfileWorkTab\.tsx\|fetchWorkTemplates` over `tests` | 0 |
| one producer of the frame in the vessel | `state_snapshot` over `src/probos/**/*.py` | one frame: `ws_event_stream.py:700`. The other lines are comments or other names |
| only the socket hook hands frames to the store | `handleEvent\b` over `ui/src` without tests | `useWebSocket.ts:15, 42, 83`; US's own type and definition; two comments |
| nothing else registers a template | `template_store` over `src/probos/**/*.py` | 6 lines; the one `register` call is `workforce.py:2836`, in the constructor |
| no writer of the resources besides the snapshot | `bookableResources` over `ui/src` and `ui/e2e` | in production US:1850 (initial) and 3574; the rest are the type, the readers in WB and WT, and tests |
| the page reads no resources or bookings by REST | `api/resources\|api/bookings` over the `.ts`, `.tsx` and `.mjs` files of `ui` | 0 |
| no other test sends a `workforce` block | `workforce` over `ui` without `node_modules` and `dist` | 14 files: the three of the census (TR through its fixture); the others name it in comments, types, modules or the production code |
| the names of the new cases are free in TA | `S-[0-9]` in TA | 0 |
| the number is free | `BF-1208\|bf1208` over the `.md`, `.ts`, `.tsx`, `.py` and `.json` files of the tree; `git log --all --grep=BF-1208` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V ` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines and the mutation killers are by reading.

## Build notes

Built on 2027-01-01 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f223` on the branch `fix/bf-1208-after-a-state-snapshot-the-page-reads-the-work-templates-again-20270101`, cut from `33b7f2700eb054a8a28507082918cce58794442a` (batch 12's head when this contract was committed; its `ui` tree is `a97e4fa6bd6ea952453718ef17b0cac5292dd5c3`, which batch 12's pull request carried into `origin/main`), and merged, with the two items of batch 14 (BF-1207 and BF-1208), into the batch branch `fix/bf-1207-bf-1208-the-hxi-batch-14-20270101`, cut from `5c418448065ef7def9b777a4edc1c5d2883fb178` (`origin/main` after the main lane's pull request #2368, merged on 2027-01-01 at 09:45:50Z; its `ui` tree is `a97e4fa6bd6ea952453718ef17b0cac5292dd5c3`, the same as batch 12's, because that pull request changed no `ui/` path) by two merge commits (`1aa8ab915` for BF-1207 and `83b6cf3d0` for BF-1208; the batch's `ui` tree is `eb1b505755c397002fdb56a8e172e3b54135b3a6`, which differs from `a97e4fa6bd6e` only by the 12 `ui/` paths of the two items; no merge conflict arose). The branch then took batch 13's gated head `003475975abb94fa543f584d6a7762ee4511a016` (BF-1204, BF-1206 and BF-1209, in the draft pull request #2367; it already holds `5c418448`, and its `ui` tree is `da53dc918bcaae0d923baa7fe4a3358e42a4188e`) by a third merge, `205b68364b004722ee575f70583dc89840892cfd` (10:51:16Z; tree `d6034a5037d8cbae3911196c30adf7e578c7488f`): the two batches change no common `ui/` path, so the branch's `ui` tree is now `475844b7cc86e4200344dc5fef8d83300fc7e302`, and only the generated ledger pair conflicted, which was regenerated. One change for #2034 (F412, its templates part): **BF-1208**: after a state snapshot the page reads the work templates again. UI and documents only; no new AD number. The number BF-1208 was claimed on #2173 (`8271500896`, 2027-01-01 02:51:07Z, which names the range BF-1204 to BF-1209), and the main lane confirmed the range (`8271534983` at 02:53:14Z). The orchestrator enumerated the BF numbers again on 2027-01-01 at 10:24Z, before the documents (`enum_bf_numbers.py <tree> --floor 1195`; the record is `bf-enum-b14-1024z.txt` in the lane's files, and `bf-enum-b14-1024z-names.txt` lists the commits and the notes that name these numbers): the git subjects of all refs and the prompt files of every work tree name BF-1207 and BF-1208 only for this batch's own changes (seven commits: the contract commit, the code commit and the merge commit of BF-1207, and the contract commit, the repair of its comment, the code commit and the merge commit of BF-1208; and the two contracts), and the highest number in each of these two sources is BF-1209, the previous batch's; no issue title names a number above BF-1158 and no row of the roadmap's Bug Tracker one above BF-927; and four notes of #2173 name these numbers (three of this lane, and the main lane's START note of its gate `ad1449`, which names them as this lane's chain), none giving one to another work item (the range BF-1204 to BF-1209 was claimed for the lane in `8271500896` and confirmed in `8271534983`; the highest number named on #2173 is BF-1217, in this lane's claim of BF-1211 to BF-1216 for its next two batches, with BF-1210 and BF-1217 and higher left to the main lane). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's records.

### What was built

- **The contract** `prompts/bf-1208-after-a-state-snapshot-the-page-reads-the-work-templates-again.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-31 and revised by the Architect and the orchestrator on 2027-01-01 in four rounds of the contract review and two brake decisions (on #2034, comments `8275607699` and `8276597624`). Revision 1 followed round 1 (one P2 regression, two P3 and six P4); revision 2 followed round 2 (one P2 regression and three P4: the snapshot clears the list as the base does and reads it again); revision 3, a redesign decided at the round-three brake after round 3 (one P2 regression), made the board and the Work tab read the templates every time they are opened, which closes the class that the three P2 findings shared, in 53 hunks with seven test files changed. Round 4, the one more round that a redesign grants, reviewed the whole candidate: the presence proof (the page holds a list whenever the base would) held, and it left one P3 (a test double that stays held when a loading assertion of one case fails: injected-only, recorded as a follow-up row) and one P4 text finding; the second brake decision landed the candidate with its blocks as revision 3 has them, and the orchestrator corrected the text under it (the catalog can differ from the base's when an added read sees another catalog than the list held, the parked BF-1205, the suite predictions and the follow-up row of section 9). After the code review (below) the orchestrator corrected one comment of the block TN-1 and the note of TN-7 that named its wording. The contract was committed before the code, as `e4a18ac02c51206c83319484bb5a57b73cccb93f` at 08:22:54Z, and its comment repair as `9d56ef92b64fde83eaab49404c625747553a7230` at 08:47:02Z. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1208: after a state snapshot the page reads the work templates again.** The work board (`ui/src/components/work/WorkBoard.tsx`, WB) and the Work tab (`ui/src/components/profile/ProfileWorkTab.tsx`, WT) draw their template picker from `workTemplates`, and on the base read the list only at an opening that finds none (WB:289-291, WT:146-148). The vessel sends one snapshot on each connection and it carries no templates (`src/probos/routers/workforce.py`); the handler in `ui/src/store/useStore.ts` (US) turns that into `null`, so after a reconnect the picker of a board or a Work tab that stayed open was empty until it was opened again. Now the snapshot still clears the list, and when a list was held (`hadTemplates`, read before the `set`) and it is still `null` after it, the handler starts one `fetchWorkTemplates()` (US-1 and US-2); and both mount effects read the list at every opening, also while one is held (WT-1 and WB-1: the condition `if (!workTemplates)` goes, and the effects keep their empty dependencies). The read itself and the pickers stay as they are. Reach: ordinary (every reconnect while the board or the Work tab is open); by reading, not measured in a browser. Cost: one more GET for each snapshot that carries no templates and arrives while a list is held, and one more for each opening while a list is held. Limits, as the contract states them: the picker is empty while the read runs; if that read fails the picker stays empty and nothing says so, as after every snapshot before, unless another read fills it, and the next opening reads again; two reads across a restart of the vessel, and an opening that sees another catalog than the list held, can leave an older list (the base has the same case when the read of a mount is on its way while the vessel restarts); a first read that failed is tried again only at the next mount; an OK answer whose object has no `templates` gives an empty list, a `null` body is a failed read and a truthy `templates` that is not a list is stored unchecked, all as at every read today, but there are more reads; and the bookings and the resources are still emptied by every snapshot (F412 stays open for them).
- **The files.** Production (3): `useStore.ts` (4,428 to 4,432 lines, +4 and -0: US-1 and US-2), `ProfileWorkTab.tsx` (499 to 500, +2 and -1: WT-1) and `WorkBoard.tsx` (1,058 to 1,059, +2 and -1: WB-1). Tests (7 existing files, none new): the shared network helper `ui/src/__tests__/helpers/workItemNetwork.ts` (TN, 154 to 164 lines, +12 and -2: a route for `GET /api/templates` with `planTemplates`, a filter for the read's failure line on `console.error`, and comments), `ui/src/__tests__/workTabMoves.bf1149.test.tsx` (TA, 258 to 443, +193 and -8: the header and imports, the snapshot helper that now waits for the reads it starts, an `await` in three calls of the existing cases M-5 and M-6, and a new describe of ten runs, S-1 to S-7, of which S-2 is a table of three and S-7 of two), and five files that mount the board or the Work tab: `WorkBoard.createForms.bf1147.test.tsx` (CF, 266 to 267, +1), `ProfileWorkTab.create.test.tsx` (CR, 307 to 310, +11 and -8), `AgentProfilePanel.escapeTabs.ad1308s2.test.tsx` (ES, 324 to 327, +3), `WorkStateReconciliation.issue1375.test.tsx` (TR, 1,344 to 1,346, +3 and -1: its exact list of a board mount's requests now names the read) and `innerLayers.focusReturn.ad1308s3a.test.tsx` (IL, 561 to 561, +1 and -1: a comment). TA holds 40 runs, from 30; no existing case changes its assertions and none is retired. Ten paths in all, 232 insertions and 22 deletions (the slice commit).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied the 25 blocks of the code and the tests by hash (51 tool calls, 25 of them `edit`, as `builder-records-b13.txt` in the lane's files records from the session log; it reported that every SEARCH matched once and no hash differed). The orchestrator compared the hashes itself, on the work tree, at the pre-commit check and again after the comment repair; the files equal the emitted files of the repaired contract, and every one but TN equals those of the previous revision too. US `5E286465C62346B9B28C0C118774ABA049DE4CC18023BB5014880D6D575EAE0D` (the base's is `21219BBFB4C09A5F3E7EB17E069F59150C20665BCE5F06DCE9316AB4940F43A7`), WB `6E22A5C6980B56F2533CDAA21CC1A6689482C45C6C59728E2C9EDB1A6E8008A5` (`5F490343E6ADB5656F4742DF1D2695A8C03ED08244DECD6185AEB3C060418F0A`), WT `7D3AECE734C9FBB98D417E47F8698FD09AA5B8D7D0F9F93EA9DBBEDF0914554E` (`D95FC467D6D5C969952FAEF16FA7BDAB305696481605002AF9040D3A2265EFA0`), TN `2D0B2042D93CB4277AFEA83E5293474A163E4475726B4B754CFD1203D9FBB8B8` (`A931AD8D757CC027293B2402F38ADBD091BAC9F26E842E4AA1C56457DF23284E`), TA `3B2206AA9BFEA082833CCFB15C0FC7651912E6A00905B401B3DA78650FC11A96` (`029643F8DD4B3CB9FA17BE59F4CA1216F249C5DD5968845B8777DE618A073CD4`), CF `915842AB701854A557FA8084C584CFFE2E02AB5C7F89BC743F83D6F5331B8C97` (`0EEB2ECCB339D37C4BF44488D132741340F114FEAC7DCFE0A8292E0218AD4BDE`), CR `6B12CBAADE3D4002875D7FBDB6DD2BD215F7C22D32D18E8491A6491EBD822A68` (`274724038F4BF77F2EC6FA7C6CD98CF767DEBE512F188A6C2352427B8E7175CE`), ES `2695AFE0E8332BE4E3E58E15E88945E4FBE1F3DA8C149407817818C398A33D30` (`ADB5018AFAED4C79008F4E2C7CE1BC2BBC72B71099F4ADB86330E964BBC982B9`), TR `16B6883EEF3808981996B7D6B292630AC530E7D49D060F8AD9CEF78498791C12` (`236FB201E7243B9C9E17FC3B94F68D9BA168377C5BA6458E2F171468A558CBFB`) and IL `32A07FD83F59D27C0701BA0106EBB4F942637A92B545D5F3B288C58F6EA8D8A3` (`C2EF03480273E0729A4CFF6DB88DCADC2B934C9662C722989A047FF29A59B1DE`). The block checker read the repaired contract CLEAN on the base tree (4 production blocks, 21 blocks in test files, 1 tracker block, 26 SEARCH/REPLACE pairs, 6 mutation rows) and the oracle's `ui` hashes equal those of the tree of the contract's anchors. The index tree at the pre-commit check was `37e320e9f08b25be8fc0c7c978306b883e8a549e`, and `git diff --cached --check` was clean.
- **Not changed,** as the contract's section 8 lists: both pickers, the create forms and `fetchWorkTemplates`; what the snapshot writes to the list; the work types and their reads, and how the snapshot treats bookings, resources and work items; and the vessel, its snapshot and its routes.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA, `workTabMoves.bf1149.test.tsx` (40 runs: the 30 that the file held and S-1 to S-7); **B** = the 16 files of the contract's section 7 (the five changed test files `WorkStateReconciliation.issue1375.test.tsx`, `WorkBoard.createForms.bf1147.test.tsx`, `ProfileWorkTab.create.test.tsx`, `AgentProfilePanel.escapeTabs.ad1308s2.test.tsx` and `innerLayers.focusReturn.ad1308s3a.test.tsx`, and `workItemReconciliation.test.ts`, `workItemChanges.bf1146.test.tsx`, `ad1192OwnedWorkSurfaces.test.tsx`, `WorkBoard.test.ts`, `WorkBoard.ad1321.test.tsx`, `WorkBoard.bf332.test.tsx`, `WorkBoard.bf604.test.tsx`, `ProfileWorkTab.test.ts`, `AgentProfilePanel.avatarPlacement.test.tsx`, `useStore.test.ts` and `buildQueueReload.bf1155.test.tsx`). **The base** is the tree of `4bfa3abe6` (a clean tree, `D:\ProbOS-worktrees\speech-hxi-base13`, whose `ui` tree `a97e4fa6bd6e` equals this branch's base; the candidate's TN and TA were copied over its tracked files for the red table, and restored by `git checkout` afterwards). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record) and, for `npx tsc -b`, the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1208` of the lane's files; the raw logs are in `C:\Users\seang\AppData\Local\Temp\hxi-capped\`, copied to `capped-b14` of the lane's files). **The figures below are from runs on the final files:** the ten files equal the oracle's `final` by sha256 (the campaign's runner checked four of them when it started, US, WT, WB and TA, and after each row that the file that the row changed was back to its hash; the orchestrator compared all ten with the oracle again before the commit), and nothing touched the work tree between those checks and the runs. Each run of the figures was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (09:25:55Z) | exit 0 (26.0 s, peak 1,503 MB) |
| The red table (TN and TA over the base's code, 09:26:33Z) | **A: 40 runs, 7 failed and 33 passed**, exit 1 (9.5 s, peak 444 MB), with no hang and no `not wrapped in act` line; S-1, the three rows of S-2, S-5 and the two rows of S-7 fail at the counts of the contract (`expected 1 to be 2` for S-1, for each row of S-2 and for S-5, and `expected +0 to be 1` for the Work tab's and the board's row of S-7, each with `Object.is equality`); the 33 that pass on the base are the 30 cases that the file held and S-3, S-4 and S-6 |
| Green on the candidate (09:26:58Z) | **A 40 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (9.0 s, peak 442 MB) |
| B on the base (two chunks, 10:16:18Z and 10:17:12Z) | **378 passed** (16 files: 295 in 12 files, 44.7 s, peak 500 MB, and 83 in 4 files, 11.5 s, peak 508 MB), 53 `stderr \|` headers (31 and 22) and 14 `not wrapped in act` lines in 3 files (`WorkStateReconciliation.issue1375.test.tsx` 4, `AgentProfilePanel.escapeTabs.ad1308s2.test.tsx` 2 and `ProfileWorkTab.create.test.tsx` 8) |
| B on the candidate (two chunks, 10:17:43Z and 10:18:31Z) | **378 passed** (295 in 12 files, 42.0 s, peak 510 MB, and 83 in 4 files, 11.7 s, peak 467 MB), each file's passed, failed and skipped counts equal to the base's, and the same 14 act lines in the same three files; 58 `stderr \|` headers (36 and 22): the five more are in `WorkStateReconciliation.issue1375.test.tsx` (14 on the base, 19 on the candidate) and carry the 8 lines `Failed to fetch templates` that the contract predicts for that file (4 at its mounts and 4 at its snapshots; none on the base, and none in any other file) |
| The earlier chunks | The first chunk of 12 files also ran at 09:27:23Z on the base and at 09:34:55Z on the candidate, with the same 295 passed and 14 act lines in 3 files on both; the chunk of 4 files was refused then by the commit-charge bound of the lane's announcement (the nightly's gate was running), so the record above is the later one, whose two chunks ran on both sides; the refused and incomplete records are kept as `run-baseB.0928z-chunk2-refused.txt`, `run-candB.0928z-refused.txt`, `run-baseB.094438z-incomplete.txt` and `run-candB.101735z-incomplete.txt` in `bf1208` of the lane's files |

### Campaign of record

The mutation campaign is the 6 rows of the contract's section 6 over a baseline of 40 runs (TA; every row runs that one file). It runs one process at a time through the guarded wrapper (one worker, a memory cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f223`, at the contract's repair commit `9d56ef92b` with the candidate's ten files staged; the files equal the oracle, hash-checked first and restored by hash after every row), each row a one-line `old` to `new` change that the cases its cell names are to kill, and each row preceded by a read of the coordination issue. **It ran once, as 7 runs (the baseline and 6 rows) from 09:29:02Z to 09:32:36Z (the campaign's announcement and exit stamps in the chain's log): the baseline passed 40 of 40, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 438 to 450 MB, 8.8 to 9.3 s each).** The record is `campaign-bf1208.json` in the lane's files (the runner's log is `campaign-run.log`). Row 1 is the base's handler (the snapshot starts no read): it fails S-1, the three rows of S-2 and S-5; row 2 reads with no list held: S-3; row 3 reads although the snapshot brought templates: S-4; row 4 keeps the list and never reads it again: S-1, S-2 and S-5, and S-6 as well; rows 5 and 6 put the old condition of each mount back (the Work tab's, the board's): S-6 and S-7 for the Work tab, and S-7 for the board.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 40 runs | none (baseline) | none | 40 passed (40) | none |
| 1 | `ui/src/store/useStore.ts` | S-1, S-2, S-5 | 5 failed, 35 passed (40) | **S-1**, **S-2** (three rows), **S-5** |
| 2 | `ui/src/store/useStore.ts` | S-3 | 1 failed, 39 passed (40) | **S-3** |
| 3 | `ui/src/store/useStore.ts` | S-4 | 1 failed, 39 passed (40) | **S-4** |
| 4 | `ui/src/store/useStore.ts` | S-1, S-2, S-5 | 6 failed, 34 passed (40) | **S-1**, **S-2** (three rows), **S-5**, and S-6 |
| 5 | `ui/src/components/profile/ProfileWorkTab.tsx` | S-6, S-7 [the Work tab] | 2 failed, 38 passed (40) | **S-6**, **S-7** [the Work tab] |
| 6 | `ui/src/components/work/WorkBoard.tsx` | S-7 [the board] | 1 failed, 39 passed (40) | **S-7** [the board] |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53125190613`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), on the draft pull request #2369 (opened at 10:23:39Z only for this CI run, so that the whole suite does not occupy the shared host, which the nightly's gate and then this lane's own broad gate hold) whose head is the batch branch `fix/bf-1207-bf-1208-the-hxi-batch-14-20270101` at `83b6cf3d0528c8954950f120a9563a575a0f7bf4` (its `ui` subtree is `eb1b505755c397002fdb56a8e172e3b54135b3a6`; against `origin/main` `5c418448065ef7def9b777a4edc1c5d2883fb178` and its `ui` subtree `a97e4fa6bd6ea952453718ef17b0cac5292dd5c3`, twelve `ui/` paths differ, the production and test paths of the two items). The job ran on GitHub's merge ref of that head into `origin/main` (`5975920cf34e8d41576a2280c220a0185b1bb987`, made at 10:23Z over `5c4184480`). **`npm run test` read 631 test files passed and 7,852 tests passed with 1 skipped (7,853 in all) in 400.46 s (Vitest's `Start at` 10:24:32), and `npm run build` ran its type check and the Vite build to the end (`built in 36.24s`): the job's conclusion is success (10:23:44Z to 10:32:12Z).** The base is the previous batch's measured suite on the same base `ui` subtree (`a97e4fa6bd6e`, the CI run of pull request #2366: 631 files, 7,837 passed and 1 skipped); this batch adds 15 runs (BF-1207 5 runs and BF-1208 10 runs, each in an existing file) and no file, and 631 files and 7,837 + 15 passed are the measured 631 and 7,852. No test failed. The retained record is `ci-ui-tests-b14-draft.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path. The branch then took batch 13's gated head by the merge `205b68364` (above), and the CI of the same pull request on that head (the run `53128129997`, started 10:51:51Z; its job `ui-tests` ran from 10:51:54Z to 11:04:29Z and succeeded) read **631 test files passed and 7,870 tests passed with 1 skipped (7,871 in all) in 633.47 s, and `npm run build` ran to the end (`built in 44.82s`)**: the measured 7,837 of the base, the 18 runs of batch 13's three slices and the 15 runs of this batch (BF-1207 5 and BF-1208 10), with no new file of this batch. The retained record is `ci-ui-tests-b14-stacked.log.txt` in the lane's files (the job's log, read from the GitHub API).

**The page.** The contract has no browser row: the change is a store handler, a read and the condition of two mount effects, and jsdom delivers the same frame and mounts and unmounts the real components; no layout changes. The new cases were tested in jsdom only. The existing browser spec that opens the board and the tab against a real backend (`ui/e2e/ad1192-owned-steps.spec.ts`) was not run: by the contract's reading its request guard allows the one more read of each mount and of a snapshot, no assertion of it reads the templates, and no picker is open.

### Review

- **Contract:** four rounds and two brake decisions, as the first bullet says: round 1 (one P2 regression, two P3 and six P4, all adopted), round 2 (a delta review: one P2 regression and three P4, adopted), round 3 (one P2 regression: the brake decision of 2027-01-01, comment `8275607699` on #2034, was a redesign, in 53 hunks) and round 4 (the whole candidate: the presence proof held; one P3 and one P4: the second brake decision, comment `8276597624`, landed the candidate with its blocks unchanged and recorded the P3 as a follow-up); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run; the drafting and the two decisions by `claude-architect` through the bridge, read-only.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 9,754 bytes), run on the staged diff (index tree `862147a2e81897187736d727339c1a07adc61792`; no test, build, browser or server was started by it): **NOT READY with one P4 finding (ordinary reach, a comment, no runtime effect) and `Size findings` 0, no new follow-up; the properties of the contract's section 10 held by reading, except the comments (the finding), and the compilation was not run by it.** It checked the snapshot's three cases (a held list is cleared and read once, no held list starts no read, a snapshot that carries templates replaces the list and starts none), the presence proof and the three orders that the earlier revisions broke (each keeps the opening's own read), both mount effects (unconditional, with empty dependencies), the ten new runs (S-1, S-2, S-5 and S-7 fail on the base at the named counts; S-3, S-4 and S-6 stay green there; S-6 fails with WT's old condition put back; the four held answers are released in `finally`), M-5 and M-6 (their assertions unchanged), the two censuses (32, 32 and 14 matching paths, the indirect mount of `AgentProfilePanel.avatarPlacement` included) and TR's assertion (every existing URL in order and exactly one read of the templates), the six mutation anchors (once each), the timers of the changed files, and that all ten hashes equal the oracle's, with nothing unstaged and a clean cached whitespace check. **The finding:** the comment that TN-1 writes into the helper said that a state snapshot asks for the templates "while the store holds a list", although a snapshot that carries templates reads none (`useStore.ts:3579-3583`; S-4 pins the exception). The orchestrator verified it, corrected the comment ("a state snapshot that clears a held list") and the note of TN-7 in the contract (`9d56ef92b`) and the one line of the built file (the index tree is `37e320e9f08b25be8fc0c7c978306b883e8a549e` since), and ran no second round: the change is one comment of a test helper, which no test reads as text (no source-scan test reads it) and which three files import (CF, `workItemChanges.bf1146` and TA).
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates): **an amendment of F412, which stays open and is not ticked** (the templates are repaired by this change; what stays on F412 is that the page has no lasting source for bookable resources and bookings: P3, ordinary reach, size medium: the only production writer of `bookableResources` besides the initial value is the snapshot and the vessel always sends `[]`, so the board's `Dept:` and `Agent:` filters have no choices and "By Department" puts every item under "Unassigned"; bookings come only with live `work_item_*` frames that carry one, and every snapshot empties them, so a card of the Work tab then loses its token count; the vessel serves both by `GET /api/resources` and `GET /api/bookings`, which nothing under `ui/` reads), and **one new row** (P3, injected-only; the second brake decision's follow-up): case M3 of `WorkStateReconciliation.issue1375.test.tsx` releases its gate only when its two loading assertions pass, so that a red M3 leaves the held work-item reads and, since this change, the board's template read pending until the `afterEach` waits past Vitest's default 10 s hook limit (no green run and no product path reaches it; the repair, when TR is next edited, is to call `answer()` in a `finally`). Nothing for the main lane. #2034 stays open.
