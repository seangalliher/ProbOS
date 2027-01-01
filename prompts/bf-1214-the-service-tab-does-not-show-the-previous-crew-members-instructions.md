# BF-1214 -- The Service tab does not show the previous crew member's instructions

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01

**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2027-01-01, in two rounds of the contract review. Revision 1 (13 hunks) after round 1 (six findings, one P2, one P3 and four P4, each verified against the code, and one injected-only item): the typographic ellipsis of the DECISIONS block and of the pull request's text, which the lane's paste tool refuses, is written in ASCII words; the number of reads is stated with Retry, return visits and stable readers; the test file's header names the three readers and the global `fetch` stub; the hung-read limit names every way out and the base's three outcomes; the Self-image row separates a retained answer from a displayed one and names both 503 sources; the instructions row says that Retry is offered only for an unavailable or failed read; and a third follow-up row records the inspection test's unsettled reads (injected-only). Revision 2 (text only, by the orchestrator) after round 2 (one P4 finding of ordinary reach and two injected-only P4 findings, each verified against the code): the hung-read clause of the second follow-up row, the end of the loading line in the first limit, in the DECISIONS entry and in the pull request's text ("answers or fails"), and the reach of the third row; no round 3, under the lane's rule for text-only repairs. The production block and the cases of the new runs are as the Architect first wrote them, and so are the three mutation rows, except that the orchestrator added the table's `File` column (PS), which the campaign runner reads; only the comment of TB-1 changed.

**Status:** revision 2, after round 2 of the contract review: final
**Issue:** #2034. It stays open.
**Closed by this change:** F506
**Depends on:** batch 15 (the tree only, no behaviour).
**Tests:** 7 new runs in 1 existing file. No existing case changes.
**Tree of every anchor:** `HEAD:ui` = `94ab162caa42830ff4288a648efa22d431a512b3` (read at `7a197de60f82c0379c8677339084c57bd2aa8887`). Blobs: PS `5eacd75244a503b0f84f641706ea9f59234c0f52`, TB `7b5d193b35bfd39673c30ce9d2a4e858a2a08e88`. The orchestrator re-anchors on the tree the batch is built on, and records the sha256 of both files.

## 0. Scope

What the Instructions and Model sections of the Service tab show after a change of crew member. UI only.

**Short names:** **PS** `ui/src/components/profile/ProfileServiceTab.tsx`; **AP** `ui/src/components/profile/AgentProfilePanel.tsx` (read only); **TB** `ui/src/components/profile/__tests__/ProfileServiceTab.test.tsx`.

**Other changes**
- Batch 15: `git diff --name-only origin/main HEAD -- ui` lists nine paths. PS, AP and TB are not among them.
- BF-1215 (`useSourceBindingsStore.ts`) and BF-1216 (`useServiceStatus.ts` and the System section): no shared production or test file. Nothing is read from them.
- The trackers `DECISIONS.md` and `PROGRESS.md` are edited by every change.

| Blocks | New runs | On the base | Mutation rows | Whole suite, this change alone on the read tree |
|---|---|---|---|---|
| PS-1, TB-1, TB-2 | 7 | 5 fail, 2 pass | 1 to 3 | 632 files, 7,923 passed, 1 skipped (predicted) |

## 1. Problem

`InstructionsSection` keeps its answer without the crew member it is for (PS:66-67). Its read stores whatever comes back (PS:69-72). Neither PS:212 nor AP:891 has a key, so the section and its state live on when the crew member changes.

- The earlier crew member's instructions and model tier stay under the new name until the new read answers.
- If the earlier read answers last, they stay after that too.
- If the earlier read fails after the change, "Instructions unavailable." stays, even when the new read succeeds: only the start of a read resets `error` (PS:70).

**Reach.** Ordinary, by reading, not measured in a browser. AP is the only production mount of the tab, and `ui/src/App.tsx:140` the only mount of AP, so this is the full HXI and not Compact or Mobile. The chosen tab stays chosen when the crew member changes (AP:122, 470). These change the crew member under an open Service tab:

| What he does | Line |
|---|---|
| presses another row of the crew roster | `ui/src/components/CrewRosterPanel.tsx:249` |
| presses another orb | `ui/src/components/CognitiveCanvas.tsx:47`; `ui/src/canvas/agents.tsx:436` |
| runs a crew command in the command palette, which the keyboard reaches | `ui/src/components/bridge/paletteCommands.ts:59`; `ui/src/components/IntentSurface.tsx:178` |
| starts a new chat with one crew member | `ui/src/components/chats/NewChatModal.tsx:67` |
| opens an ordinary 1:1 conversation from the chats list or from a work item | `ui/src/components/chats/ChatsPanel.tsx:384`; `ui/src/components/work/WorkBoard.tsx:927` |
| types a crew link into the address bar | `ui/src/navigation/roomUrl.ts:179-183, 233` |

A group room shows only Chat, and a notification selects Chat (AP:127-133, 462-463), so neither shows the fault.

**The vessel, by reading.** `GET /api/agent/{id}/instructions` (`src/probos/routers/agents.py:1724-1808`) answers 200 with `agent_id`, `agent_type`, `department`, `instructions`, `standing_order_tiers` and `model`. It answers 404 for an unknown crew member (`:1749-1750`). The reads of the tiers and of the model tier are guarded, so a fault there still gives a 200 with defaults. Any other exception is a 500. The page treats every status that is not OK, and a request that fails, alike (PS:44, 71).

## 2. Solution

`InstructionsSection` gets `key={agentId}`. A change of crew member removes the old section and mounts a new one, which starts at "Loading…" and reads for its own crew member. `ProfileInfoTab`, `ProfileMemoryTab` and `ProfileLessonsTab` have the same key in AP (`:890, 893, 898`).

A is the crew member before, B the one on screen.

| Moment | On the base | Now |
|---|---|---|
| A's first read runs | "Loading…" | the same |
| A's read has answered | A's text | the same |
| A was on screen; B's read runs | **A's text and model tier** | "Loading…" |
| both reads run | "Loading…" | the same |
| A answers first; B's read runs | **A's text** until B answers | "Loading…" |
| A answers after B | **A's text**, and it stays | B's text |
| A fails first; B's read runs | **"Instructions unavailable."**, and it stays after B's answer | "Loading…", then B's text |
| A fails after B has answered | **"Instructions unavailable."**, and it stays | B's text |
| A had failed before the change; B's read runs | "Loading…", after one render with A's error line | "Loading…" |
| B's read fails | "Instructions unavailable." | the same |
| A is chosen again while A is on screen | nothing is read, A's text stays | the same |
| he goes back from B to A | **B's text** until the new read answers | "Loading…" |

**A late answer does nothing.** React DOM 19.2.4 cuts a removed component from its parent when it commits the removal (`react-dom-client.development.js:14571-14572`, then `:14197-14216`). A later `setInfo` or `setError` finds no root (`:4619-4643`), so nothing is scheduled (`:9167-9175`). It does not throw, and it gives no `act` warning, because that check runs only when an update is scheduled (`:16409`).

**The other two sections keep their state.** Tool access and the capability panel have no key and stand before the keyed child, so React matches them by place (`:6616-6668`). Each already names whose answer it holds (PS:170-172; `CapabilityPanel.tsx:583-585`) and drops a late one. PS:212 is the only mount of `InstructionsSection`, so its injected `fetcher` behaves as before.

### Limits

- A read that hangs shows "Loading…" until it ends (with a body that holds the lists, or with a failure; the third limit has the body that does not), he leaves the tab, or he chooses another crew member. On the base the earlier crew member's text stayed instead, but only when an answer was held and no error was set. With an error set the base showed the error line, and with neither it showed "Loading…" too.
- A failed read still gives no reason and no Retry. Choosing another tab and coming back reads again. Section 9 has the row.
- The body is still not checked. A body `null` leaves "Loading…", and one without the lists fails to render, as on the base. By reading, the vessel sends neither.

### Rejected

- **Keeping the answer with its crew member, the row's cure.** More code, and the identity alone is not enough: a late answer for A would replace B's stored one, and B would then say "Loading…" for good. It also needs the `alive` guard of PS:152-166.
- **The key on `ProfileServiceTab` (AP:891) or on the tab's outer element.** It rebuilds two sections that are right, and the element that scrolls.
- **A Retry here.** The row does not ask for it.

`setError(false)` at PS:70 now has no effect in production, because each section reads once. It stays: removing it is not this change.

## 3. The change

The SEARCH occurs once.

**PS-1.**

```
<<<<<<< SEARCH
      <ToolAccessSection agentId={agentId} fetcher={deps?.fetchToolAccess} />
      <CapabilityPanel agentId={agentId} deps={deps} mode="inspect" />
      <InstructionsSection agentId={agentId} fetcher={deps?.fetchInstructions} />
=======
      <ToolAccessSection agentId={agentId} fetcher={deps?.fetchToolAccess} />
      <CapabilityPanel agentId={agentId} deps={deps} mode="inspect" />
      {/* BF-1214 (#2034 F506): this section does not check whose answer it holds. The key gives each crew member a new
          one, so the earlier one's text goes with him, and an answer for him that comes late changes nothing. */}
      <InstructionsSection key={agentId} agentId={agentId} fetcher={deps?.fetchInstructions} />
>>>>>>> REPLACE
```

## 4. Tests

**TB-1.** The header and the imports.

```
<<<<<<< SEARCH
// Instructions + Model sections. Uses the deps passthrough so the test stays
// hermetic (no global fetch mock). HXI #3 (no emoji) is asserted.
import { describe, it, expect, afterEach, vi } from 'vitest';
import { render, screen, cleanup, waitFor } from '@testing-library/react';
=======
// Instructions + Model sections. The older cases use the deps passthrough: their
// fetchToolAccess, fetchCapabilities and fetchInstructions are injected, and no
// global fetch is mocked. HXI #3 (no emoji) is asserted.
// The BF-1214 describe passes in its own three readers of those names. They record
// each read, and every instructions read is held until the case or its afterEach
// settles it. Its global `fetch` is a stub that none of the readers calls: it records
// and rejects any request that the readers do not cover.
import { describe, it, expect, afterEach, beforeEach, vi } from 'vitest';
import { act, render, screen, cleanup, waitFor } from '@testing-library/react';
>>>>>>> REPLACE
```

**TB-2.** The new cases.

```
<<<<<<< SEARCH
    render(<ProfileServiceTab agentId="bones" deps={d} />);
    await waitFor(() => expect(screen.getByTestId('instructions-error')).toBeTruthy());
  });
});
=======
    render(<ProfileServiceTab agentId="bones" deps={d} />);
    await waitFor(() => expect(screen.getByTestId('instructions-error')).toBeTruthy());
  });
});

describe('the instructions shown are those of the crew member on screen (BF-1214)', () => {
  const LOADING = 'Loading…';
  const FAILED = 'Instructions unavailable.';
  const TIER: Record<string, string> = { kirk: 'deep', spock: 'fast' };

  /** One crew member's answer: the file of his personal orders and the model tier tell whose it is. */
  const answerOf = (id: string): AgentInstructions => {
    const base = instr();
    return {
      ...base,
      agent_type: id,
      standing_order_tiers: [
        ...base.standing_order_tiers.slice(0, 3),
        { tier: 'agent', source_file: `${id}.md`, present: true, char_count: 7 },
      ],
      model: { ...base.model, resolved_tier: TIER[id] },
    };
  };
  const textOf = (id: string): string => `Personal7 chars${id}.md Tier${TIER[id]}`;

  /** What the section shows: its loading line, its error line, or the personal orders and the model tier. */
  const shown = (): string => {
    const line = screen.queryByTestId('instructions-loading') ?? screen.queryByTestId('instructions-error');
    if (line) return line.textContent ?? '';
    return `${screen.getByTestId('instr-tier-agent').textContent} ${screen.getByTestId('model-resolved').textContent}`;
  };

  let reads: string[];
  let held: Array<{ id: string; resolve: (value: AgentInstructions) => void; reject: (reason: Error) => void }>;
  const readsOf = (id: string): string[] => [`tools ${id}`, `capabilities ${id}`, `instructions ${id}`];

  const answer = (id: string): Promise<void> => act(async () => {
    for (const read of held) if (read.id === id) read.resolve(answerOf(id));
  });
  const fail = (id: string): Promise<void> => act(async () => {
    for (const read of held) if (read.id === id) read.reject(new Error('instructions fetch failed: 404'));
  });

  beforeEach(() => {
    reads = [];
    held = [];
    vi.stubGlobal('fetch', async (input: unknown): Promise<Response> => {
      reads.push(`fetch ${String(input)}`);
      throw new Error('Not expected');
    });
  });
  // Settles every read that a case left open, also when one of its assertions threw.
  afterEach(async () => {
    await act(async () => { for (const read of held) read.resolve(answerOf(read.id)); });
    vi.unstubAllGlobals();
  });

  /** Opens the tab for kirk, with his instructions read still held. Gives what shows a crew member in the same tab. */
  async function open(): Promise<(id: string) => Promise<void>> {
    const readers = {
      fetchToolAccess: async (id: string) => { reads.push(`tools ${id}`); return ['file_reader']; },
      fetchCapabilities: async (id: string) => { reads.push(`capabilities ${id}`); return caps(); },
      fetchInstructions: (id: string) => {
        reads.push(`instructions ${id}`);
        return new Promise<AgentInstructions>((resolve, reject) => { held.push({ id, resolve, reject }); });
      },
    };
    const view = render(<ProfileServiceTab agentId="kirk" deps={readers} />);
    await act(async () => {});
    expect(shown(), "premise: kirk's read runs").toBe(LOADING);
    expect(reads, 'premise: one read of each kind').toEqual(readsOf('kirk'));
    return async (id) => {
      view.rerender(<ProfileServiceTab agentId={id} deps={readers} />);
      await act(async () => {});
    };
  }

  it('I-1 while the new read runs, the section says that it loads, and the tab is the same element', async () => {
    const show = await open();
    await answer('kirk');
    expect(shown(), "premise: kirk's text is on screen").toBe(textOf('kirk'));
    const tab = screen.getByTestId('profile-service-tab');

    await show('spock');
    expect(shown()).toBe(LOADING);
    expect(tab.isConnected, 'the tab was not rebuilt').toBe(true);

    await answer('spock');
    expect(shown()).toBe(textOf('spock'));
    expect(reads).toEqual([...readsOf('kirk'), ...readsOf('spock')]);
  });

  it.each<[string, (id: string) => Promise<void>, boolean]>([
    ['answers last', answer, true],
    ['fails last', fail, true],
    ['answers first', answer, false],
    ['fails first', fail, false],
  ])('I-2 the earlier read %s: it changes nothing', async (_label, settle, last) => {
    const show = await open();
    await show('spock');
    expect(shown(), 'premise: no text yet').toBe(LOADING);
    expect(reads, 'premise: both reads run').toEqual([...readsOf('kirk'), ...readsOf('spock')]);
    if (last) {
      await answer('spock');
      expect(shown(), "premise: spock's text is on screen").toBe(textOf('spock'));
    }

    await settle('kirk');
    expect(shown()).toBe(last ? textOf('spock') : LOADING);

    await answer('spock');
    expect(shown()).toBe(textOf('spock'));
    expect(reads).toEqual([...readsOf('kirk'), ...readsOf('spock')]);
  });

  it('I-3 the error of one crew member does not stay for the next', async () => {
    const show = await open();
    await fail('kirk');
    expect(shown(), "premise: kirk's error is on screen").toBe(FAILED);

    await show('spock');
    expect(shown()).toBe(LOADING);
    await answer('spock');
    expect(shown()).toBe(textOf('spock'));
    expect(reads).toEqual([...readsOf('kirk'), ...readsOf('spock')]);
  });

  it('I-4 the same crew member again reads nothing and keeps the text', async () => {
    const show = await open();
    await answer('kirk');
    expect(shown(), "premise: kirk's text is on screen").toBe(textOf('kirk'));

    await show('kirk');
    expect(shown()).toBe(textOf('kirk'));
    expect(reads).toEqual(readsOf('kirk'));
  });
});
>>>>>>> REPLACE
```

| Case | On the base: the first failing assertion |
|---|---|
| I-1 | `expect(shown()).toBe(LOADING)` after the change: it receives kirk's text |
| I-2 [answers last], [fails last] | `expect(shown()).toBe(last ? …)`: it receives kirk's text, or "Instructions unavailable." |
| I-2 [answers first], [fails first] | the same assertion: the same two texts in place of "Loading…" |
| I-3, I-4 | none: they pass, and guard today's behaviour |

- **Held reads.** Every instructions read is held. The `afterEach` settles what is left on every path. Settling a read twice does nothing.
- **Timers.** The section and the new cases start none, and its read has no deadline. The two other sections' readers are injected, so no request deadline runs.

**What exists today.** A search for `InstructionsSection|ProfileServiceTab` over `ui/src` gives 42 lines in 19 files:

| Files | Lines | Use |
|---|---|---|
| PS, AP | 5 | production |
| TB | 10 | mounts the tab. One case pins `instructions-error` for a failed read. None asserts the loading line or changes the crew member |
| `ProfileServiceTab.inspect.ad1312s1a.test.tsx` | 12 | mounts the tab. Its last case changes the crew member, for the tool access only. It asserts nothing about the loading or error state of the instructions |
| 15 files, each with one `vi.mock` of the tab | 15 | stubs |

Eleven more test files mount AP without that stub (`avatarFocus`, `avatarPlacement`, `designAvatar`, `groupSurface`, `threadKeyed`, `uploadVRM`, `visionToggle`, `size`, `layoutCrossing`, `liveToolProgress.shells`, `ProfileChatTab.bf918`). By a search for the tab's name, only `AgentTelemetry.issue1370` selects Service, and it stubs the tab. None of these needs a change.

**No browser row.** The repair is React's own keyed remount, which jsdom runs with the same React. It moves no focus and adds no element. In `ui/e2e`, two specs open the Service tab: `ad1312s1a-crew.spec.ts:341` and `ad1312s1b-records.spec.ts:397`. Each answers the instructions read for one crew member and changes nobody, and a first mount is the same as before. They must stay green where the lane runs them, and need no run of their own here.

## 5. Enumeration

**The class:** a tab of the crew panel that shows what it read for the crew member before. The mounts are AP:872-899.

| Tab | Verdict |
|---|---|
| Service, `ProfileServiceTab` | repaired here: one section of three |
| Self-image, `SelfImageTab` (AP:895, no key) | the same fault: section 9 |
| Work, `ProfileWorkTab` (AP:889, no key) | its error text is F507, already a row |
| Profile, Memory, Lessons | keyed by the crew member |
| Health, `ProfileHealthTab` | draws the panel's own profile read and starts none |
| Chat, `ProfileChatTab` | keeps its state across crew members by design (`ProfileChatTab.tsx:749`); not read for this prompt |

## 6. Mutation table

3 rows, all in PS. Each `old` occurs once in the final file. Killers are by reading. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | PS | `<InstructionsSection key={agentId}` | `<InstructionsSection` | I-1, I-2 |
| 2 | PS | `data-testid="profile-service-tab"` | `key={agentId} data-testid="profile-service-tab"` | I-1 |
| 3 | PS | `key={agentId}` | `key={Math.random()}` | I-4 |

- **Row 1** is the base: a stale answer is stored and shown. A key on one of the other two sections in place of this one is the same mutant for this section.
- **Row 2** puts the key on the wrong element too: the whole tab is rebuilt.
- **No row removes `setError(false)`** (PS:70). With the key it is an equivalent mutant: each section starts with `error` false. So no row is killed by I-3 alone.
- **Bounded.** Every row runs TB only. No row changes the dependencies of an effect or the identity of a function. In row 3 the key changes only when `ProfileServiceTab` renders, and it has no state and no store subscription, so each `rerender` gives one more read and none can loop.

The campaign runs once, on the reviewed tree. Its baseline is TB (14 runs). Record the base tree and the sha256 of PS and TB.

## 7. Milestones

One Builder delegation, about 4 tool calls; stop and report at 8. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in PS or TB since the tree in the header goes to the Architect.
2. **Applies all blocks** in a scratch tree, records both sha256, and runs `npx tsc -b` and the tables below. A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of TB (7 expected), of Run B (10 expected) and of the whole suite.

| Run | Files |
|---|---|
| A (1) | TB |
| B (2) | `ProfileServiceTab.inspect.ad1312s1a` (6), `singleEntry.guard.ad1308` (4; it reads the sources) |

Each run is guarded: one worker, the lane's memory cap and time limit. Count the `not wrapped in act` lines of each file of both runs, on the base and on the candidate. The seven new runs add none, by reading. A rise in any file goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TB-1 and TB-2 on the base; Run A | 14 run, 5 fail and 9 pass, each fail at the assertion of section 4, no hang |
| M2 | PS-1; Runs A and B | A 14 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 3 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The request, its URL, and what the vessel answers.
- `fetchInstructions`, `InstructionsSection` and `ProfileServiceTab`: their names, props and texts. No other file imports the first two.
- The tool access and capability sections, AP, and the tab that is chosen.
- When a read starts. With stable readers, as in production, each of the three sections reads once when it mounts and once at each change of the crew member's id, a return to an earlier one included. The same id again starts none. Retry on the tool access or the capabilities, and a later mount of the tab, read again as before. The key adds no read: on the base the instructions were also read once at each change of the id.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F506 on #2034.

**New rows for #2034:**

- **(P3, ordinary reach: the Self-image tab on screen, then another crew member; pre-existing; by reading; size: small.)** **The Self-image tab shows the previous crew member's telemetry until the first answer for the new one.** `SelfImageTab` keeps its last snapshot and its divergence history in state (`ui/src/components/profile/SelfImageTab.tsx:82-83, 304-305`), and its effects do not empty them when the crew member changes (`:85-98, 307-310`). AP:895 mounts it without a key.
  - If the new crew member's telemetry read fails, the old snapshot stays under the error line (`:264-284`). A 503 on his history read hides the history panel, though the old answer is still held (`:315-318, 343`); the vessel sends it when the telemetry or its divergence detection is off (`src/probos/routers/agents.py:2629-2632`). Any other failed history read leaves the display as it was, with no word (`:328-331`).
  - A late answer is already dropped (`cancelled`).
  - **A likely repair:** the same key, at AP:895. **Owner:** the HXI lane.
  - **Searched in the dump:** `setSnap`, `Awaiting telemetry`, `PanelDivergenceHistory`, `self-image-tab`: 0 each. `previous crew member`: 2 lines, both about F506. The rows that name `SelfImageTab` are about its token and its polling.
- **(P4, ordinary reach: the read fails or does not end; pre-existing; by reading; size: small.)** **The Service tab's instructions say "Instructions unavailable." without a reason and without Retry, and a read that hangs keeps the loading line while that crew member's section stays mounted.** PS:42-46, 69-81. The two sections above it use the shared status line (PS:174; `CapabilityPanel.tsx:587`). It reports a classified status, and offers Retry for an unavailable or failed read (`ui/src/components/ui/ResourceStatus.tsx:36`; `ui/src/utils/resourceState.ts:46`). Choosing another tab and coming back reads again.
  - **Owner:** the HXI lane.
  - **Searched in the dump:** `fetchInstructions`, `/instructions`: 0 each. `Instructions unavailable`: 1 line, F506's own search terms. `no Retry`: 9 lines, none about this tab.
- **(P4, test hygiene, injected-only reach: one pending read that is never settled, and two answers that a failed assertion leaves unsettled; pre-existing; by reading; size: small.)** **The Service tab's inspection test leaves injected reads unsettled.** In `ui/src/components/profile/__tests__/ProfileServiceTab.inspect.ad1312s1a.test.tsx` the pending read at `:120` has no resolver at all, so it stays unsettled on every path. The two held answers of the last case (`:178-183`) are settled at `:196` and `:200`, after assertions, so an assertion that fails leaves them unsettled, and the file has no `finally`. The fallback for an unexpected id (`:184`) cannot settle. An unresolved promise is not evidence of a hang, and no production code is concerned.
  - **A likely repair,** when that file is next edited: gates that can be released, settled in a `finally` on every path, and a rejection for an unexpected id. Do not expand PS-1 or Run B for it. **Owner:** the HXI lane.
  - **Searched in the dump:** `ProfileServiceTab.inspect`, `a tool access response for the previous crew member`: 0 each. `ad1312s1a`: 3 lines, all about other files. F293, done, is the same class in three Bridge test files.

**Amendments:** none. Nothing for the main lane.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. For every row of the table in section 2, the section shows what the row says, on the base and on the candidate.
2. A late answer or a late failure for a crew member who is gone changes nothing on screen and does not throw.
3. The tool access and capability sections, and the tab's element, are not rebuilt by a change of crew member.
4. Five of the seven new runs fail on the base at the named assertion, and I-3 and I-4 pass there. No run leaves a read open, also when an assertion throws.
5. TB compiles under `strict`, and each `old` of section 6 occurs once in the final PS.
6. The comment, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1214, claimed on #2173 (`8278480317`). The orchestrator enumerates again before the commit.
- **ASCII only:** the DECISIONS entry, the PROGRESS entry, the Build notes and the pull request's text hold no other character, apart from the em dashes of the two `## Era V` anchor lines below.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1214 -- The Service tab does not show the previous crew member's instructions (<date>, #2034 F506)
- **The rule.** The Instructions and Model sections of the Service tab belong to the crew member on screen. When he changes, they start again at the loading line. An answer or a failure for the crew member before changes nothing, whenever it comes.
- **How.** `InstructionsSection` is keyed by the crew member, as three other tabs of the crew panel are. Keeping the answer with its crew member, as the tool access does, would also need a guard against a late answer.
- **What it does not cover.** A failed read still says "Instructions unavailable." without a reason or a Retry, and a read that hangs keeps the loading line until it answers or fails, the Captain leaves the tab, or he chooses another crew member; choosing another tab and coming back reads again. The Self-image tab still shows the previous crew member's telemetry until the first answer for the new one.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the lane's entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1214 (<date>), #2034 -- The Service tab does not show the previous crew member's instructions.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: the three new rows of section 9, each with its priority and its reach.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: the Service tab does not show the previous crew member's instructions`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1214: the Service tab does not show the previous crew member's instructions (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1214 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - With the Service tab on screen, choosing another crew member left the earlier one's instructions and model tier there until the new ones were read. If the earlier read ended last, its text or its error stayed.
  - Now the two sections give way to the loading line until the new crew member's own read answers or fails.
  - What it does not do: a failed read still has no reason and no Retry, and the Self-image tab still has the same kind of fault.
  - Tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite with this change alone on the read tree, predicted: **632** files, **7,923** passed, 1 skipped (the measured base: 632 files, 7,916 passed, 1 skipped). The orchestrator measures again on the batch tree.

**The Captain's optional check:** choose a crew member's Service tab, scroll to INSTRUCTIONS, then press another crew member in the roster. The section shows the loading line, perhaps too briefly to see, and then the new crew member's own file under Personal.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 3 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: the key by crew member (AP:890, 893, 898). Not adopted: the identity and `alive` guard of the tool access (AD-1312 S1a), for its size. **External.** None searched: a keyed remount is React's own way to reset state.

**Blind spots that the row does not name:** a late failure stays on screen as a late answer does; the identity check that the row cites does not stop a late answer by itself; the Self-image tab has the same fault.

## 15. Verified Against Codebase (2027-01-01, tree `7a197de60`)

| Claim | Line |
|---|---|
| the section's state, read, error and loading lines | PS:66-67, 69-74, 76-81 |
| the three sections in order, the only mount | PS:210-212 |
| the tool access and the capabilities check whose answer they hold, and drop a late one | PS:152-166, 170-172; `CapabilityPanel.tsx:572-585` |
| the tab's mount, the chosen tab, the group and notification rules | AP:891; 122, 470; 462-463, 127-133 |
| one caller each of `openAgentProfile(` and `openGroupChatThread(` outside tests | `ui/src/navigation/destinations.ts:61, 65` |
| React and React DOM 19.2.4, Testing Library 16.3.2, Vitest 4.1.12 | `ui/package-lock.json:2401, 5477, 5486, 6532` |
| the React DOM lines of section 2 | read in `D:\ProbOS\ui\node_modules`, version 19.2.4; this tree has no `node_modules` |
| the vessel's tiers: four records, the personal file named by the agent type | `src/probos/cognitive/standing_orders.py:187-205` |
| `strict` is on, and the tests are type-checked | `ui/tsconfig.json:14, 21` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no file but PS imports `fetchInstructions` or `InstructionsSection` | both names over `ui` | PS:42, 64, 65, 184, 212; the tests name `fetchInstructions` only as a reader they pass in |
| no test reads PS as text, but one guard that reads the sources for other names | `ProfileServiceTab`, `import\.meta\.glob` and `readdirSync` over `ui/src` | `singleEntry.guard.ad1308.test.ts:9`, in Run B |
| no browser spec changes the crew member under the Service tab | `Service` as a button name, and `instructions`, over `ui/e2e` | the two specs of section 4, one crew member each |
| the number is not used | `BF-1214` over `prompts`, `ui/src`, `docs/development` and the two trackers; `git log --all --grep=BF-1214` | `docs/development/open-ads-report.md:32`, which names it as the next free number; 0 |
| the anchors of the two trackers occur once | `^## Era V ` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser.

## Build notes

Built on 2027-01-01 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f231` on the branch `fix/bf-1214-the-service-tab-does-not-show-the-previous-crew-members-instructions-20270101`, cut from `2dde57967d8ae35a6a30fe2e7f42ecd10d3f14e3` (`2dde57967`: the merge of batch 15's pull request #2371 into `origin/main` at 18:49:02Z; its `ui` tree is `94ab162caa42830ff4288a648efa22d431a512b3`, the `ui` tree that this contract anchors on: its "Tree of every anchor" line says that it was read at `7a197de60f82c0379c8677339084c57bd2aa8887`, batch 15's gated head, whose `ui` tree is the same), and merged, with the batch's other two slices (BF-1214, BF-1215 and BF-1216 are its three), into the batch branch `fix/bf-1214-bf-1215-bf-1216-the-hxi-batch-16-20270101`, cut from `e11d2bb746aa697d598869aa718977ab29a7dc8c` (`origin/main` after the main lane's pull request #2373 merged on 2027-01-01 at 20:32:32Z; it changes 26 paths, none under `ui/`, so its `ui` tree is `94ab162caa42830ff4288a648efa22d431a512b3`, the same as the slices' base) by three merge commits (`f1634aedddde` for BF-1214, `d651e1234716` for BF-1215 and `7c1a3a087d4a` for BF-1216, in that order, made at 21:28:12Z to 21:28:13Z; the batch's `ui` tree is `43957eddb26603187062166d69c62d717779951c`, which differs from `94ab162caa42` only by the 6 `ui/` paths of the three items; no merge conflict arose). A fourth merge, `9f263c40c6bb992488a8da0c24312b27318f9657` (22:02:33Z), took BF-1215's branch again for the repair of its contract after the delta code review (the prompt only; the `ui` tree is the same), after the draft pull request's CI had run on the head of the three merges. One change for #2034 (F506): **BF-1214**: The Service tab does not show the previous crew member's instructions. UI and documents only; no new AD number, no vessel change. The numbers BF-1211 to BF-1216 were claimed on #2173 (`8278480317`), BF-1214 among them, and the main lane confirmed the range (`8279204662` at 10:45:02Z). The orchestrator enumerated the BF numbers again on 2027-01-01 at 21:45Z, before the documents (`enum_bf_numbers.py <tree> --floor 1200`; the record is `bf-enum-b16-2145z.txt` in the lane's files, and `bf-enum-b16-2145z-commits.txt` and `bf-enum-b16-2145z-notes.txt` list the commits and the notes of #2173 that name these numbers): the git subjects of all refs and the prompt files of every work tree name BF-1214, BF-1215 and BF-1216 only for this batch's own changes (twelve commits by their subjects: for BF-1214 the contract commit, the code commit and the merge commit; for BF-1215 the contract commit, two repairs of its contract, the code commit and the merge commit; for BF-1216 the contract commit, one repair, the code commit and the merge commit; and the three contracts; `bf-enum-b16-2145z-commits.txt` searches whole messages and lists three more, the contract commits of batch 15's three items, whose bodies, not their subjects, name the range), and the highest number in each of these two sources is BF-1216; no issue title names a number above BF-1158 and no row of the roadmap's Bug Tracker one above BF-927; and twelve notes of #2173 name these numbers (six of this lane and six of the main lane: its confirmation `8279204662`, its START notes `8283786566`, `8288810302` and `8291025461`, and its MERGED notes `8285348840` and `8290370174`, which name them as this lane's), none giving one to another work item (the range BF-1211 to BF-1216 was claimed for the lane in `8278480317` and confirmed in `8279204662`; the highest number named on #2173 is BF-1224, in the main lane's note `8291025461`, which keeps BF-1203, BF-1210, BF-1217 and BF-1224 and higher for itself and names BF-1218 to BF-1223, claimed in `8290360931`, as this lane's). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's records.

### What was built

- **The contract** `prompts/bf-1214-the-service-tab-does-not-show-the-previous-crew-members-instructions.md` (483 lines): drafted by `claude-architect` (Opus 5.6) on 2027-01-01 and revised by the Architect and the orchestrator on 2027-01-01, in two rounds of the contract review, as its provenance line counts them. Revision 1 (13 hunks, by the Architect) followed round 1 (six findings, one P2, one P3 and four P4, each verified against the code, and one injected-only item): the typographic ellipsis of the DECISIONS block and of the pull request's text, which the lane's paste tool refuses, is written in ASCII words (P2); the count of reads is stated for stable readers, with Retry, return visits and the same id again (P3); the test file's header names the three readers and the global `fetch` stub (P4: the comment of TB-1); the limit on a read that hangs names every way out and the base's three outcomes (P4); the Self-image row separates a retained answer from a displayed one and names both 503 sources (P4); the instructions row says that Retry is offered only for an unavailable or failed read (P4); and a third follow-up row records the inspection test's unsettled reads (the injected-only item). Revision 2 (text only, by the orchestrator) followed round 2 (one P4 finding of ordinary reach and two injected-only P4 findings, each verified against the code): the hung-read clause of the second follow-up row (it said that a read that hangs keeps the loading line "for as long as it hangs"; it now says "while that crew member's section stays mounted"), the end of the loading line in the first limit, in the DECISIONS entry and in the pull request's text ("answers or fails": a read that completes with a body `null` still leaves the loading line, as the third limit says), and the reach of the third row (the pending read of the inspection test has no resolver on any path, so the unsettled reads are not only "when an assertion fails"). There was no round 3, under the lane's rule for text-only repairs, so revision 2 is the final contract. The production block and the cases of the new runs are as the Architect first wrote them, and so are the three mutation rows, except that the orchestrator added the table's `File` column (PS), which the campaign runner reads; only the comment of TB-1 changed. The contract was committed before the code, as `d9a85086faf2e8523e8a834740bee15a90b2ec46` at 19:48:00Z (it adds the prompt only; its `ui` tree is the base's). The DECISIONS entry is the contract's own (its section 11, with the build's date in the place of `<date>`); the orchestrator pastes it with the build's date. The roadmap gets no row.
- **BF-1214: The Service tab does not show the previous crew member's instructions.** `InstructionsSection` (`ui/src/components/profile/ProfileServiceTab.tsx`, PS) held its answer (`info`) and its error flag (`error`) without the crew member they were for (PS:66-67 on the base), and its read stored whatever came back (PS:69-72); neither PS:212 (the mount of the section) nor `AgentProfilePanel.tsx`:891 (AP, the mount of the tab) had a key, so the section and its state lived on when the crew member changed. Then the earlier crew member's instructions and model tier stayed under the new name until the new read answered; if the earlier read answered last, they stayed after that too; and if the earlier read failed after the change, "Instructions unavailable." stayed even when the new read succeeded, because only the start of a read resets `error` (PS:70). Now PS mounts the section with `key={agentId}` (PS:214 on the candidate: one line, with a two-line comment at PS:212-213), the key that `ProfileInfoTab`, `ProfileMemoryTab` and `ProfileLessonsTab` already have in AP (AP:890, 893, 898): a change of crew member removes the old section and mounts a new one, which starts at the loading line and reads for its own crew member, so the earlier text goes with him, and a late answer or failure of the removed section changes nothing. By reading the installed React DOM 19.2.4 (the contract's section 2; round 1 of the contract review and the code review read the installed package again; nothing was run for it): it cuts the removed component from its parent when it commits the removal (`react-dom-client.development.js:14571-14572`, then `:14197-14216`), a later `setInfo` or `setError` finds no root (`:4619-4643`), so nothing is scheduled (`:9167-9175`), and it neither throws nor gives an `act` warning, because that check runs only when an update is scheduled (`:16409`). The contract's table of states (its section 2) has 12 rows, each for the crew member before (A) and the one on screen (B), and the code review held all 12 by reading. The tool access and capability sections have no key and stand before the keyed child, so by reading React matches them by place (`:6616-6668`) and they are not rebuilt; each already names whose answer it holds and drops a late one (PS:152-166, 170-172; `CapabilityPanel.tsx:572-585`); nor is the tab's own element rebuilt (I-1 asserts it). Rejected, as the contract says: keeping the answer with its crew member, the row's cure (more code, and the identity alone is not enough: a late answer for A would replace B's stored one, and B would then say the loading line for good; it also needs the `alive` guard of PS:152-166); a key on `ProfileServiceTab` (AP:891) or on the tab's outer element (it rebuilds two sections that are right, and the element that scrolls); and a Retry here (the row does not ask for it). Reach: ordinary, by reading, not measured in a browser: AP is the only production mount of the tab, and `ui/src/App.tsx:140` the only mount of AP, so this is the full HXI and not Compact or Mobile; the chosen tab stays chosen when the crew member changes (AP:122, 470), and these change the crew member under an open Service tab: a press on another row of the crew roster (`ui/src/components/CrewRosterPanel.tsx:249`), on another orb (`ui/src/components/CognitiveCanvas.tsx:47`; `ui/src/canvas/agents.tsx:436`), a crew command of the command palette, which the keyboard reaches (`ui/src/components/bridge/paletteCommands.ts:59`; `ui/src/components/IntentSurface.tsx:178`), a new chat with one crew member (`ui/src/components/chats/NewChatModal.tsx:67`), an ordinary 1:1 conversation opened from the chats list or from a work item (`ui/src/components/chats/ChatsPanel.tsx:384`; `ui/src/components/work/WorkBoard.tsx:927`), and a crew link typed into the address bar (`ui/src/navigation/roomUrl.ts:179-183, 233`); a group room shows only Chat and a notification selects Chat (AP:127-133, 462-463), so neither shows the fault. Limits, as the contract states them: a read that hangs shows the loading line until it answers or fails (with a body that holds the lists, or with a failure), he leaves the tab, or he chooses another crew member, where on the base the earlier crew member's text stayed instead, but only when an answer was held and no error was set (with an error set the base showed the error line, and with neither it showed the loading line too); a failed read still gives no reason and no Retry (the page treats every status that is not OK, and a request that fails, alike: PS:44, 71), and choosing another tab and coming back reads again; the body is still not checked (a body `null` leaves the loading line, and one without the lists fails to render, as on the base; by reading, the vessel sends neither); `setError(false)` at PS:70 now has no effect in production, because each section reads once, and it stays, since removing it is not this change. The contract's class enumeration (its section 5: the tabs of the crew panel that show what they read for the crew member before, AP:872-899) finds the same fault in the Self-image tab (`SelfImageTab`, AP:895, no key: the first follow-up below), gives the Work tab (AP:889, no key) the verdict that its error text is F507, already a row, finds Profile, Memory and Lessons keyed by the crew member, finds that Health starts no read of its own, and leaves Chat (`ProfileChatTab.tsx:749`, which keeps its state across crew members by design) unread for this prompt.
- **The files.** Production (1): `ProfileServiceTab.tsx` (PS, 215 to 217 lines, +3 and -1: PS-1, one edit: the keyed mount at PS:214 and its two-line comment). Tests: 1 existing file changed, `ui/src/components/profile/__tests__/ProfileServiceTab.test.tsx` (TB, 107 to 245 lines, +142 and -4: TB-1 replaces 4 lines by 9 (two lines of the header comment and the two import lines), so that `beforeEach` and `act` join the imports, and the header says that the older cases inject their three readers with no global `fetch` mock, and that the new describe passes in its own three readers, which record each read, with every instructions read held until the case or its `afterEach` settles it, and a global `fetch` stub that none of the readers calls and that records and rejects any request they do not cover; TB-2 adds 133 lines at the end of the file, a blank line and a describe of 7 runs, I-1 to I-4, three cases and one table of four (I-2), in which the crew members kirk and spock are told apart by the file of their personal orders and their model tier): 14 runs in the file, from 7; no existing case changes. Two paths in all, 145 insertions and 5 deletions (the slice commit `20efc7fa51f9848bf61e7aa498c3d7d9453005bf` at 20:23:51Z, tree `922b997802ed2664eefaa0b5b161b02849311248`, whose `ui` tree is `93afcc08b35d65e2596afe253846b8217cb7d664`).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief (its brief is `builder-apply-brief.md` in the lane's files): in one delegation it applied TB-1 and TB-2 (M1) and then PS-1 (M2) by hash. The orchestrator compared the hashes of both files with the oracle's `final` itself (status, digest, line endings and `git diff --cached --check`) and staged by path, and the pre-commit check (`precommit_check_b12.py`, RESULT OK: the staged files equal the oracle's `final`) compared them again: PS `D8924D1BC75ECA155B6AAD28A0143A7F6B0B597D5E32328D6785766D7DA21024` (the base's is `5472C5A3E55F5AB952948C0A68E3AFD7237557625EDD566F131F1F868A5C868B`) and TB `D20ED3FB2C40797088C2B8862B06E1EA529EBF2B6717D73126173164AE2782D1` (the base's is `97DE06B05F263F728DEB6A9C1A922773A18FE87B958495AA022C3DBCEECCE549`), both with CRLF line endings (`oracle-f231\hashes.json` in the lane's files). PS's `final` is the same in the oracles of the draft (revision 0) and of revisions 1 and 2, because the production block did not change; TB's is the same in revisions 1 and 2, and the draft's was `A6E579F564CB85BC045F9791C304B34F6C296B3C4B0A30FA973E10E7A1FA38C5` (the header comment of TB-1 changed in revision 1). The block checker read the committed contract CLEAN on this branch's `ui` tree (1 production block, 2 test blocks, 1 tracker block, 4 SEARCH/REPLACE pairs, 3 mutation rows), and the base blobs of PS and TB (`5eacd75244a503b0f84f641706ea9f59234c0f52` and `7b5d193b35bfd39673c30ce9d2a4e858a2a08e88`) are the two that the contract's header names. The index tree at the pre-commit check was `922b997802ed2664eefaa0b5b161b02849311248` (PS +3 -1, TB +142 -4), the tree of the slice commit, and `git diff --cached --check` was clean.
- **Not changed,** as the contract's section 8 lists: the request, its URL, and what the vessel answers; `fetchInstructions`, `InstructionsSection` and `ProfileServiceTab`: their names, props and texts (no other file imports the first two); the tool access and capability sections, AP, and the tab that is chosen; and when a read starts: with stable readers, as in production, each of the three sections reads once when it mounts and once at each change of the crew member's id, a return to an earlier one included, the same id again starts none, and Retry on the tool access or the capabilities, and a later mount of the tab, read again as before; the key adds no read, for on the base the instructions were also read once at each change of the id.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue #2173 read before each step: no new comment since the main lane's END note, `8289894855` at 20:11:02Z). Run definitions: **A** = TB, `ProfileServiceTab.test.tsx` (14 runs: the 7 that the file held and the 7 of I-1 to I-4); **B** = the two files of the contract's section 7 (10 runs): `ui/src/components/profile/__tests__/ProfileServiceTab.inspect.ad1312s1a.test.tsx` (6 runs) and `ui/src/navigation/__tests__/singleEntry.guard.ad1308.test.ts` (4 runs; it reads the sources). **The base** is the tree of `2dde57967` (a clean tree, `D:\ProbOS-worktrees\speech-hxi-red15`, whose `ui` tree `94ab162caa42` is this branch's base; the candidate's TB was copied over its tracked file for the red table, and the tree was restored afterwards: `base tree restored: 0 entries left` at 20:13:15Z in the chain's log); the candidate's runs are in the work tree `D:\ProbOS-worktrees\speech-hxi-f231`, on the contract's commit with the candidate's two files staged (the slice commit, made after the runs, holds that tree). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record) and, for `npx tsc -b`, the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1214` of the lane's files, and the chain's full log is `host-chain-b16-run1.log`; the raw logs, which name the cases and the failing assertions, are named by the `log=` field of each record, under `C:\Users\seang\AppData\Local\Temp\hxi-capped\`). **The figures below are from runs on the final files:** PS and TB equal the oracle's `final` by sha256 (the orchestrator compared both with the oracle, the pre-commit check compared the staged files again, and every row of the campaign restored the file to its hash). Each run of the figures was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (20:12:21Z) | exit 0 (25.9 s, peak 1,425 MB) |
| The red table (TB over the base's code, 20:13:00Z) | **A: 14 runs, 5 failed and 9 passed**, exit 1 (4.3 s, peak 342 MB), not killed by the cap, with no `stderr \|` header and no `not wrapped in act` line; the 5 that fail are I-1, at TB:193 (`expect(shown()).toBe(LOADING)`: it receives the earlier member's text, `Personal7 charskirk.md Tierdeep`, where the loading line was expected), and the four runs of I-2, all at TB:217 (`expect(shown()).toBe(last ? textOf('spock') : LOADING)`: [answers last] and [answers first] receive the earlier member's text, and [fails last] and [fails first] receive "Instructions unavailable."), as the contract's section 4 says; the 9 that pass on the base are the 7 runs that the file held and the controls I-3 and I-4, which guard today's behaviour |
| Green on the candidate (20:13:24Z) | **A 14 passed**, 0 `stderr \|` headers and 0 `not wrapped in act` lines (3.7 s, peak 399 MB) |
| B on the base (20:13:39Z) | **10 passed** (2 files; 10.8 s, peak 447 MB), 0 `stderr \|` headers and 0 `not wrapped in act` lines |
| B on the candidate (20:14:05Z) | **10 passed** (2 files; 10.5 s, peak 474 MB), each file's passed, failed and skipped counts equal to the base's (`ProfileServiceTab.inspect.ad1312s1a` 6 and `singleEntry.guard.ad1308` 4 passed; none failed or skipped), 0 headers and 0 act lines, so the candidate adds no act line: the contract's reading that the seven new runs add none holds, with 0 act lines in every file of both runs, on the base and on the candidate |

### Campaign of record

The mutation campaign is the 3 rows of the contract's section 6 (all in PS) over a baseline of 14 runs (TB; every row runs that one file: `campaign-spec.json` holds 3 rows, 14 base runs, PS as the file that the rows change and TB as the test, which is its default). It runs one process at a time through the guarded wrapper (one worker, a memory cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f231`, at the contract's commit `d9a85086f` with the candidate's two files staged; the files equal the oracle: the runner's dry pass (stamped 20:17:54Z in the chain's log; nothing run) read the 3 rows, found every `old` once in its file and passed its hash checks, and every record shows the file restored to its hash), each row a one-line `old` to `new` change of PS that the cases its cell names are to kill; the step was preceded by a read of the coordination issue (no new comment since `8289894855`). **It ran once, as 4 runs (the baseline and 3 rows), from 20:18:00Z to 20:18:58Z by the chain's log, the wrapper's processes starting from 20:18:12Z (the baseline) to 20:18:54Z (row 3) by the stamps in the names of their logs, each taking 3.7 to 3.8 s with a peak of 362 to 369 MB: the baseline passed 14 of 14, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap.** The record is `campaign-bf1214.json` in the lane's files (the runner's log is `campaign-run.log`, and the chain's is `campaign-chain-b16-run1.log`). The last column names cases, and a case can stand for several failed runs: I-2 is a table of four, so row 1's 5 failed runs are I-1 and the four runs of I-2. Row 1 removes the key from `InstructionsSection`, which is the base's behaviour for the section (the contract: "a stale answer is stored and shown"): it fails the five runs of the red table, I-1 at TB:193 and the four of I-2 at TB:217; row 2 puts the key on the tab's own element as well, so that the whole tab is rebuilt: I-1 passes its loading-line check and fails at TB:194, the assertion labelled `the tab was not rebuilt` (`tab.isConnected` is false); row 3 gives the section a new key at every render of `ProfileServiceTab` (`key={Math.random()}`): I-4, the same crew member again, fails at TB:242, receiving the loading line where his text was expected, and the contract finds the row bounded, because `ProfileServiceTab` has no state and no store subscription, so each `rerender` adds one read and none can loop. The contract gives no row to `setError(false)` (PS:70): with the key it is an equivalent mutant, because each section starts with `error` false, so no row is killed by I-3 alone; I-3, like I-4, is a control that passes on the base.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TB 14 runs | none (baseline) | none | 14 passed (14) | none |
| 1 | `ui/src/components/profile/ProfileServiceTab.tsx` | I-1, I-2 | 5 failed, 9 passed (14) | **I-1**, **I-2** |
| 2 | `ui/src/components/profile/ProfileServiceTab.tsx` | I-1 | 1 failed, 13 passed (14) | **I-1** |
| 3 | `ui/src/components/profile/ProfileServiceTab.tsx` | I-4 | 1 failed, 13 passed (14) | **I-4** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53202391008`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), on the draft pull request #2374 (opened at 21:28:50Z only for this CI run, so that the whole suite does not occupy the shared host) whose head is the batch branch `fix/bf-1214-bf-1215-bf-1216-the-hxi-batch-16-20270101` at `7c1a3a087d4a47cea4b3ec2b77860e02ff4da938` (its `ui` subtree is `43957eddb26603187062166d69c62d717779951c`; against `origin/main` `e11d2bb746aa697d598869aa718977ab29a7dc8c` and its `ui` subtree `94ab162caa42830ff4288a648efa22d431a512b3`, six `ui/` paths differ, the production and test paths of the three items). The job ran on GitHub's merge ref of that head into `origin/main` (`e167a7fbe854bbc0348758bb1a7e8b4e14b8fa2d`, made at 21:28:51Z over `e11d2bb74`; its tree `1b22bb129c16876238f5d3ae4a85454772325f22` is the head's own). **`npm run test` read 632 test files passed and 7,944 tests passed with 1 skipped (7,945 in all) in 414.09 s (Vitest's `Start at` 21:29:58), and `npm run build` ran its type check and the Vite build to the end (`built in 33.83s`): the job's conclusion is success (21:29:04Z to 21:37:51Z).** The base is the previous batch's measured suite on the same base `ui` subtree (`94ab162caa42`, the CI run of pull request #2371 at its final head: 632 files, 7,916 passed and 1 skipped); this batch adds 28 runs (BF-1214 7 runs, BF-1215 12 runs and BF-1216 9 runs, each in one existing file) and no file, and 632 files and 7,916 + 28 passed are the measured 632 and 7,944. No test failed. The retained record is `ci-ui-tests-b16.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path.

**The page.** The contract has no browser row (its section 4, "No browser row"): the repair is React's own keyed remount, which jsdom runs with the same React; it moves no focus and adds no element. Two browser specs open the Service tab (`ui/e2e/ad1312s1a-crew.spec.ts:341` and `ui/e2e/ad1312s1b-records.spec.ts:397`): each answers the instructions read for one crew member and changes nobody, and a first mount is the same as before, so by the contract they must stay green where the lane runs them and need no run of their own here. The new cases were tested in jsdom only. The contract gives the Captain an optional check: choose a crew member's Service tab, scroll to INSTRUCTIONS, then press another crew member in the roster; the section shows the loading line, perhaps too briefly to see, and then the new crew member's own file under Personal.

### Review

- **Contract:** two rounds and no third. Round 1 (six findings, one P2, one P3 and four P4, each of ordinary reach, and one injected-only item; NOT READY; `Size findings` 0): all adopted as revision 1, in 13 hunks (the first bullet above lists them); round 1 also held, by reading, the table of states, the React DOM 19.2.4 lines, the counts (TB 7 runs, then 14; Run B 10 runs in 2 files) and that each `old` of the mutation table occurs once in PS. Round 2 (a delta review of revision 1, by the same reviewer: one P4 finding of ordinary reach, N1, and two injected-only P4 findings, N2 and N3; it found findings 1, 2, 3, 5 and 6 of round 1 resolved, finding 4 resolved in part only (N1 and N2 are what remained of it), and the reach of the recorded item in need of N3's qualification; NOT READY; `Size findings` 0): all three were verified and repaired by the orchestrator as text, revision 2, with no round 3 under the lane's rule for text-only repairs. Each reviewer was a read-only `Diff Reviewer` on `gpt-6.1-sol` (agent `6fc527b7-ed9b-4a7a-9cc3-7c7938b333a1` for both rounds; briefs of 10,916 and 6,473 bytes) and started no test, type check, build, campaign, block checker, document script, browser, server or endpoint; the drafting and revision 1 were by `claude-architect`, revision 2 by the orchestrator.
- **Code, round 1:** a fresh read-only `Diff Reviewer` on `gpt-6.1-sol` (agent `1c44010f-d59b-44ad-b7be-363536afcdc0`, started about 19:58Z; brief `review-code1-brief.md`, 8,002 bytes), run on the staged diff (index tree `922b997802ed2664eefaa0b5b161b02849311248`, which is the tree of the slice commit: nothing was repaired after it; PS +3 -1 and TB +142 -4, "+145/-5" as the reviewer counted; no test, build, type check, mutation campaign, server, browser or Node process was started by it): **READY with no finding, `Size findings` 0**, nothing verified that had to be fixed before the commit, and nothing new to schedule (the contract's section 9 follow-ups stay outside the review). It held, by reading and by executed read-only searches and counts: all 12 rows of the contract's table of states (PS:66-81 on the base, and PS:214 gives a replacement identity a fresh state); that a late settlement of a removed section cannot change the screen (the React DOM 19.2.4 lines above: `react-dom-client.development.js:14571-14572`, :4619-4643 and :9167-9175); that the sibling sections and the tab's element keep their identity (PS:189-214 changes only the instructions child's key, and React's reconciliation, :6408-6429 and :6616-6668, keeps the unkeyed siblings that stand before it); the discrimination and the cleanup of the new runs (I-1 first fails on the base at TB:193 and all four runs of I-2 at TB:217; I-3 and I-4 pass on the base, deliberate controls; a premise opens each run, at TB:178-179, 189, 209-213, 227 and 239; the `afterEach` at TB:161-163 settles the held reads and restores the globals after a case's assertion fails: Vitest 4.1.12 runs that describe's hook before the file's cleanup and invokes the teardown after catching a test failure, `@vitest/runner/dist/chunk-artifact.js:2608-2638` and :2965-2983); that `agentId` is a string at PS:181 and stays an explicit prop at PS:214, and the real path of a change of crew member (`CrewRosterPanel:249`, `navigate:6`, `destinations:61`, `useStore:2120-2127`, AP:118-122, 470, 891); the strict types (`ui/tsconfig.json:14-21`: strict, tests included; the installed `act` and `it.each` declarations accept the new signatures) and that each mutation `old` occurs once in PS; the size of the test file (all 13 imports have a use, and no added helper or binding is unreferenced; PS:70's redundant reset is retained by the contract); and the scope (the staged files are exactly PS and TB; no dependency, tracker or neighbouring-file change is staged). The consumer census was re-run: `git grep -n -E 'ProfileServiceTab|InstructionsSection' HEAD -- ui/src ui/e2e` gives 44 lines in 21 files (the contract's 42 lines in 19 files over `ui/src`, and 2 comment lines in 2 browser specs), and 46 lines in 21 files with the staged change (the two more are the new test mounts); `fetchInstructions|InstructionsSection` in `ui` gives 11 lines in 3 files, and neither export is imported elsewhere; the six cases of the inspection file and the four of the source guard were inspected (the guard scans the raw PS but detects navigation initializers, not this key), and the two browser specs keep their single-member Service journeys. The timer enumeration over four files found two matches, both in `resourceState.ts:97, 102`, which the injected readers bypass; TB has none. The reviewer's expected killers (TB:193 and :217 for removing the key, :194 for a key on the tab's root element, :242 for a key that changes) are the lines at which the red table and the campaign above failed; it did not check the compile, and ran no test.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates), as the contract's section 9 words them: **three new rows**, each with the HXI lane as owner, and **no amendment**. **(1) P3, ordinary reach (the Self-image tab on screen, then another crew member; size small): the Self-image tab shows the previous crew member's telemetry until the first answer for the new one.** `SelfImageTab` keeps its last snapshot and its divergence history in state (`ui/src/components/profile/SelfImageTab.tsx:82-83, 304-305`), and its effects do not empty them when the crew member changes (`:85-98, 307-310`); AP:895 mounts it with no key. If the new crew member's telemetry read fails, the old snapshot stays under the error line (`:264-284`); a 503 on his history read hides the history panel, though the old answer is still held (`:315-318, 343`; the vessel sends it when the telemetry or its divergence detection is off: `src/probos/routers/agents.py:2629-2632`), and any other failed history read leaves the display as it was, with no word (`:328-331`); a late answer is already dropped (`cancelled`). A likely repair: the same key, at AP:895. Searched in the dump: `setSnap`, `Awaiting telemetry`, `PanelDivergenceHistory` and `self-image-tab`: 0 each; `previous crew member`: 2 lines, both about F506; the rows that name `SelfImageTab` are about its token and its polling. **(2) P4, ordinary reach (the read fails or does not end; size small): the Service tab's instructions say "Instructions unavailable." without a reason and without Retry, and a read that hangs keeps the loading line while that crew member's section stays mounted** (PS:42-46, 69-81). The two sections above it use the shared status line (PS:174; `CapabilityPanel.tsx:587`), which reports a classified status and offers Retry for an unavailable or failed read (`ui/src/components/ui/ResourceStatus.tsx:36`; `ui/src/utils/resourceState.ts:46`); choosing another tab and coming back reads again. Searched in the dump: `fetchInstructions` and `/instructions`: 0 each; `Instructions unavailable`: 1 line, F506's own search terms; `no Retry`: 9 lines, none about this tab. **(3) P4, test hygiene, injected-only reach (one pending read that is never settled, and two answers that a failed assertion leaves unsettled; size small): the Service tab's inspection test leaves injected reads unsettled.** In `ui/src/components/profile/__tests__/ProfileServiceTab.inspect.ad1312s1a.test.tsx` the pending read at `:120` has no resolver at all, so it stays unsettled on every path; the two held answers of the last case (`:178-183`) are settled at `:196` and `:200`, after assertions, so an assertion that fails leaves them unsettled, and the file has no `finally`; the fallback for an unexpected id (`:184`) cannot settle. An unresolved promise is not evidence of a hang, and no production code is concerned. A likely repair, when that file is next edited: gates that can be released, settled in a `finally` on every path, and a rejection for an unexpected id; PS-1 and Run B are not expanded for it. Searched in the dump: `ProfileServiceTab.inspect` and `a tool access response for the previous crew member`: 0 each; `ad1312s1a`: 3 lines, all about other files; F293, done, is the same class in three Bridge test files. Nothing for the main lane. Row F506 is repaired by this change, and it is ticked on #2034 after the merge. #2034 stays open.
