# BF-1223 -- Skip and Reject on a proposal card of the main chat say only what the press did

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01

**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2027-01-02, in three rounds of the contract review and the round-three brake. Revision 1 (27 hunks: text and the test block TF-2; IS-1 to IS-3 unchanged) after round 1 (eleven findings: three P2, seven P3 and one size): the `sends nothing` cases also compare the number of `fetch` calls (an accepted read was invisible to the write ledger), each case asserts its premise after the setup and drains the opening timers, the text no longer says that the vessel does not learn of the press (the system line enters the chat history) or that the card stays (the chat draws its last 30 messages), the agent card is reply-local but its request can be shared across windows with the capability ladder on, two censuses are corrected, the recorded classes of F419 and F485 are kept, and a one-use wrapper was deleted. Revision 2 (6 hunks, text only) after round 2 (two findings of the text, a P2 and a P3, both in sentences that revision 1 had added): the order of an approval and the answer `started` is not promised (the route only schedules the task), and the no-poll argument of the counting cases names the first repeated read and the timers that the opening really starts. Revision 3 (2 hunks, text only) after round 3 (one P3 finding of the text) and the round-three brake, which the Architect decided as a rescope with the design line "holds", without a fourth round: the no-poll argument states that it assumes a wall clock that does not jump forward during a case. The three production blocks IS-1 to IS-3 are unchanged since the draft, and the test blocks since revision 1.

**Status:** revision 3, after the round-three brake of the contract review (rescope)
**Issue:** #2034. It stays open.
**Closed by this change, after the merge:** F420
**Depends on:** batch 17 (the tree only, no behaviour)
**Tests:** 8 new runs in 1 existing file. No existing case changes.
**Tree of every anchor:** `HEAD:ui` = `5bb4b0948ebbc94b02f51c363ee8e13f5e07a0c2` (read at `911f5fbed00e2d7be9e58b70791d5dfe3de1a741`). Blobs: IS `7fb85963cea226c559a07f3ade2f341095b4bd09`, TF `4f942a5159eaf528773fcf4ea363e01973290063`, CC `b3635e1d36c887fddad2606b7ba0da94d849c3b4`. The orchestrator re-anchors on the tree the batch is built on.

## 0. Scope

The chat line that Skip and the two Rejects add. UI only.

**Short names:** **IS** `ui/src/components/IntentSurface.tsx`; **TF** `ui/src/__tests__/IntentSurface.cardAnswers.bf1150.test.tsx`; **CC** `ui/src/store/chatCardRequests.ts` (read only).

**Other changes.** `git diff --name-only origin/main...HEAD -- ui` lists 11 paths for batch 17. IS, TF and CC are not among them. BF-1221 and BF-1222 change neither IS nor TF. The trackers are edited by every change.

| Blocks | New runs | On the base | Mutation rows | Whole suite, this change alone on the read tree |
|---|---|---|---|---|
| IS-1 to IS-3, TF-1, TF-2 | 8 | 6 fail, 2 pass | 1 to 7 | 634 files, 8,000 passed, 1 skipped (predicted) |

## 1. Problem

Three buttons of the main chat's proposal cards only add a line to the chat. They send nothing and read nothing about the card's own request.

| Button | Handler | Line today |
|---|---|---|
| Skip on an agent card (IS:1193) | IS:947-949 | `Skipped`, an em dash, `no agent created.` |
| Reject on a build card (IS:1419) | IS:972-974 | `Build rejected by Captain.` |
| Reject on a design card (IS:1734) | IS:977-979 | `Design proposal rejected by Captain.` |

- After Build Agent is answered `started`, that button is open again (CC:58). Skip then says that no agent was created. The page does not know that: the vessel scheduled a task for one (`src/probos/routers/chat.py:1464`).
- After Approve & Build is answered `forwarded`, that button is locked (CC:69, 147), but Reject is not. It then says that the proposal was rejected, although the vessel scheduled a build of it (`src/probos/routers/design.py:66`).
- `rejected by Captain` is also what the vessel records when it really rejects a queued build (`src/probos/build_dispatcher.py:455`).

**Reach.** Ordinary, by reading, not measured in a browser. The cards are drawn only in IS, and `ui/src/App.tsx:135` is its only production mount, so this is the full HXI and not Compact. One window is enough.

## 2. Solution

Each handler keeps its one chat line, and the line speaks only of the press:

- `Agent proposal skipped here.`
- `Build proposal rejected here.`
- `Design proposal rejected here.`

Each is followed by `This sent nothing to the vessel, and a request that was already sent is not taken back.`

No request is sent. The handlers do not read the card's state, so the line is the same in every state, and it is true in each:

| The card's own request when he presses | What the old line got wrong | Why the new line is true |
|---|---|---|
| none was sent | Skip: nothing. The Rejects read like the vessel's own record | the press sends nothing, and there is no request to take back |
| it waits for its answer | Skip: the vessel can still take the request | the press does not stop the request |
| the vessel took it (agent, design; the vessel takes no approval of a build card: `src/probos/routers/build.py:105-133`) | Skip claims an outcome that the page does not know: the scheduled task can still create an agent. Reject of a design reads as if it stopped the build | the press does not stop the scheduled task |
| it was refused, or ended without a usable answer | Skip: nothing after a refusal; after no answer it is not known | the press takes nothing back |
| another window sent it: build and design cards come from events; with the capability ladder on, agent cards in two windows can name one build request (`src/probos/cognitive/nl_gap_triage.py:119-122`) | as in the rows above | the line names no window for the request |
| he presses Skip or Reject twice | the same line twice | the same line twice, and both are true |

**"Captain" goes.** The old lines named him as the one who decided, which reads as a record of a decision. The press records none at the vessel.

**The cards do not change.** The handlers change no card and no lock. The chat draws its last 30 messages (IS:1103), so a new line can push the oldest one, with its card, out of view, as before.

### Limits

- The press sends no request. His next ordinary message carries the chat's last 10 lines as `history` (IS:467-478), and the vessel can pass them to its language step (`src/probos/routers/chat.py:925`). The new line can travel that way, as the old one could.
- Lines that the chat already holds keep their old text.

### Rejected

- **Sending the refusal.** It needs the vessel (section 9).
- **A line that depends on the card's state.** It needs the card's id in each handler and a record of taken requests, which the page does not keep for an open agent card. It would say nothing more that is certain.
- **"The vessel was not told."** His next message can carry the line there.
- **"A design that it already started goes on."** `started` means that a task was scheduled. With the capability ladder on, the task can end without a design (`src/probos/routers/chat.py:1587-1603`).
- **One text for both Rejects.** With both cards in the chat, he could not tell which one the line is about.

## 3. The change

Each SEARCH occurs once in IS.

**IS-1.**

```
<<<<<<< SEARCH
  const skipSelfMod = useCallback(() => {
    addChatMessage('system', 'Skipped \u2014 no agent created.');
  }, [addChatMessage]);
=======
  // BF-1223 (#2034 F420): Skip here and the two Rejects below each add one chat line and send no request. They do not
  // look at the card's own request, so the line says nothing about what became of it.
  const pressOnly = 'This sent nothing to the vessel, and a request that was already sent is not taken back.';
  const skipSelfMod = useCallback(() => {
    addChatMessage('system', 'Agent proposal skipped here. ' + pressOnly);
  }, [addChatMessage]);
>>>>>>> REPLACE
```

**IS-2.**

```
<<<<<<< SEARCH
  const rejectBuild = useCallback(() => {
    addChatMessage('system', 'Build rejected by Captain.');
  }, [addChatMessage]);
=======
  const rejectBuild = useCallback(() => {
    addChatMessage('system', 'Build proposal rejected here. ' + pressOnly);
  }, [addChatMessage]);
>>>>>>> REPLACE
```

**IS-3.**

```
<<<<<<< SEARCH
  const rejectDesign = useCallback(() => {
    addChatMessage('system', 'Design proposal rejected by Captain.');
  }, [addChatMessage]);
=======
  const rejectDesign = useCallback(() => {
    addChatMessage('system', 'Design proposal rejected here. ' + pressOnly);
  }, [addChatMessage]);
>>>>>>> REPLACE
```

`pressOnly` is a constant string, so it is not a dependency of the three callbacks.

## 4. Tests

The new cases go into TF. It already has the three things they need: the cards, a `fetch` double with a ledger (`sent`, and `unexpected`, which its `afterEach` asserts is empty), and held answers that its `afterEach` settles on every path. A new file would copy about 100 lines of it. The cases add no double.

- **Reads.** The double answers a listed read without a record. So each K case also compares the number of `fetch` calls before and after the press. By reading, no polled read falls between, provided that the wall clock does not jump forward during the case: each case mounts the page, whose first repeated reads come 10 s (`ui/src/utils/resourceState.ts:23, 27`) and 30 s (`ui/src/components/CommercialOverlayBadge.tsx:17`) later, and a case fails at Vitest's default limit of 5 s. The 10 s are measured with `Date.now()` (`ui/src/store/approvalPolling.ts:32`), so a forward jump can make those reads due at once and fail a correct case. It cannot hide a request, because the count only grows.
- **Timers.** The opened chat leaves a focus timer (50 ms, IS:387) and the delay of its outside-click listener (100 ms, IS:229-231). The K cases wait for both in their own `afterEach`.

Each SEARCH occurs once in TF.

**TF-1.**

```
<<<<<<< SEARCH
 * BF-1186 (#2034 F418, F421) adds the E cases (the enriched text) and the X cases (Approve Build). */
=======
 * BF-1186 (#2034 F418, F421) adds the E cases (the enriched text) and the X cases (Approve Build).
 * BF-1223 (#2034 F420) adds the K cases (Skip and Reject). */
>>>>>>> REPLACE
```

**TF-2.**

```
<<<<<<< SEARCH
    expect([running, waiting, locked(APPROVE)]).toEqual(['true', 'true', null]);
  });
});
=======
    expect([running, waiting, locked(APPROVE)]).toEqual(['true', 'true', null]);
  });
});

describe('BF-1223: Skip and Reject say only what the press did', () => {
  const REST = 'This sent nothing to the vessel, and a request that was already sent is not taken back.';

  const PRESSES = [
    { name: 'agent', show: showAgent, approve: 'Build Agent', control: '\u2014 Skip', line: `Agent proposal skipped here. ${REST}` },
    { name: 'design', show: showDesign, approve: '\u2609 Approve & Build', control: 'Reject', line: `Design proposal rejected here. ${REST}` },
    {
      name: 'build', approve: '\u2B22 Approve Build', control: 'Reject', line: `Build proposal rejected here. ${REST}`,
      show: () => frame('build_generated', {
        build_id: 'b-7', title: 'Add a cache', description: 'A small cache', ad_number: 0, change_count: 1, llm_output: '',
        file_changes: [{ path: 'src/cache.py', content: 'CACHE = {}\n', mode: 'create', after_line: null }],
        builder_source: 'native', message: "Generated 1 file(s) for 'Add a cache' \u2014 review and approve to apply.",
      }),
    },
  ];
  /** The two cards whose request the vessel can take, each with what CARDS says about that request. */
  const TAKEN = [{ ...PRESSES[0], card: CARDS[0] }, { ...PRESSES[1], card: CARDS[1] }];

  /** How often `fetch` was called, the reads that `network` answers without a record included. */
  const asked = (): number => vi.mocked(fetch).mock.calls.length;

  afterEach(async () => { await pause(200); }); // the timers of the opened chat end here, as after the E cases

  /** Opens the chat with the card and checks the start: one such button, an open approval, no write. Returns the lines. */
  async function start({ show, control, approve }: (typeof PRESSES)[number]): Promise<string[]> {
    await mount();
    show();
    expect(screen.getAllByText(control)).toHaveLength(1);
    expect(locked(approve)).toBeNull();
    expect(sent).toEqual([]);
    return lines();
  }

  it.each(PRESSES)('K-1 [$name] on a card that sent nothing, each press adds its line and sends nothing', async (entry) => {
    const { control, line } = entry;
    const earlier = await start(entry);
    const before = asked();

    press(control);
    press(control);
    await turns();

    expect(lines()).toEqual([...earlier, line, line]);
    expect(page()).toContain(line);
    expect(asked()).toBe(before);
    expect(sent).toEqual([]);
  });

  it.each(TAKEN)('K-2 [$name] after the vessel took the request, the line does not deny it', async (entry) => {
    const { control, line, card } = entry;
    const request = { url: card.url, body: card.body, token: null };
    const approve = card.again ? null : 'true';
    replies = [() => json(card.taken)];
    const earlier = await start(entry);
    press(card.control);
    await turns();
    expect(sent).toEqual([request]);
    expect(lines()).toEqual([...earlier, ...card.before]);
    expect(locked(card.control)).toBe(approve);
    const before = asked();

    press(control);
    await turns();

    expect(lines()).toEqual([...earlier, ...card.before, line]);
    expect(asked()).toBe(before);
    expect(sent).toEqual([request]);
    expect(locked(card.control)).toBe(approve);
  });

  it('K-3 while Build Agent waits for its answer, Skip adds its line and the request goes on', async () => {
    const [entry] = TAKEN;
    const { control, line, card } = entry;
    const held = hold();
    replies = [held.reply];
    const earlier = await start(entry);
    press(card.control);
    await turns();
    expect(sent).toHaveLength(1);
    expect(locked(card.control)).toBe('true');
    const before = asked();

    press(control);
    await turns();

    expect(lines()).toEqual([...earlier, ...card.before, line]);
    expect(asked()).toBe(before);
    expect(locked(card.control)).toBe('true');
    held.settle(json(card.taken));
    await turns();
    expect(locked(card.control)).toBeNull();
    expect(sent).toHaveLength(1);
  });

  it.each(TAKEN)('K-4 [$name] after the press, the card can still send its request', async (entry) => {
    const { control, card } = entry;
    replies = [() => json(card.taken)];
    await start(entry);
    const before = asked();

    press(control);
    await turns();
    expect(asked()).toBe(before);
    expect(sent).toEqual([]);
    expect(locked(card.control)).toBeNull();

    press(card.control);
    await turns();
    expect(sent).toEqual([{ url: card.url, body: card.body, token: null }]);
  });
});
>>>>>>> REPLACE
```

| Case | On the base: the first failing assertion |
|---|---|
| K-1 [agent], [design], [build] | `expect(lines())`: it receives the old line twice |
| K-2 [agent], [design] | the second `expect(lines())`, after Skip or Reject: it receives the old line |
| K-3 | `expect(lines())`: it receives the old line |
| K-4 [agent], [design] | none: they pass, and guard that the card still works |

**Not tested:** the press after a refusal or after no answer, and with a second window. The handlers read no state, so these rest on K-1, by reading.

**What exists today.** TF presses Build Agent, Approve & Build, Build This Agent and Approve Build, and asserts the lines after each. `IntentSurface.selfModApprove.test.tsx` presses Build Agent and asserts the request's body. No test presses one of the three buttons. `buildQueueReload.bf1155` counts the queue's own Reject, and `BuildQueueApprove.bf937` presses that one. The queue's Reject does send (IS:2031), and this change does not touch it. The old texts are in no test and no browser spec (section 15).

**Who mounts IS in a test.** 27 files directly: TF, the three of Run B, the 12 other `IntentSurface.*` files, `AgentProfilePanel.threadKeyed`, `BuildReview.bf978`, `safeMarkdown.surfaces.bf1140`, `ApprovalsKeyboard.bf724`, `ApprovalsInBridge`, `BridgeShell.ad1202`, `ProfileChatTab.ad1291.e2e`, `ProfileChatTab.pressLease.bf1107`, `ShipNav.ad1308s2b`, `hostPaths.ad1308s2` and `navigationPaths.ad1308`. Two through App: `App.keys.bf1172` and `Artifact.ad1074c`. Outside TF and Run B none shows one of the three cards (section 15), so none presses Skip or Reject on one.

**No browser row.** Only text in a chat bubble changes: no element, focus call or request. Over `ui/e2e`, `Reject` is on 5 lines of `ad1202-bridge-stations.spec.ts`, all about the Bridge, and `Skip`, `Build Agent` and `Approve Build` are on none. No spec has to be run for this change.

## 5. Mutation table

7 rows, all in IS. Each `old` occurs once in the final file. Killers are by reading. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | IS | `'Agent proposal skipped here. ' + pressOnly` | `'Skipped \u2014 no agent created.'` | K-1 [agent], K-2 [agent], K-3 |
| 2 | IS | `'Build proposal rejected here. ' + pressOnly` | `'Build rejected by Captain.'` | K-1 [build] |
| 3 | IS | `'Design proposal rejected here. ' + pressOnly` | `'Design proposal rejected by Captain.'` | K-1 [design], K-2 [design] |
| 4 | IS | `onClick={skipSelfMod}` | `onClick={rejectDesign}` | K-1 [agent], K-2 [agent], K-3 |
| 5 | IS | `onClick={rejectBuild}` | `onClick={rejectDesign}` | K-1 [build] |
| 6 | IS | `onClick={rejectDesign}` | `onClick={rejectBuild}` | K-1 [design], K-2 [design] |
| 7 | IS | `'Design proposal rejected here. ' + pressOnly);` | `'Design proposal rejected here. ' + pressOnly); void fetch('/api/system/extensions').catch(() => undefined);` | K-1 [design], K-2 [design], K-4 [design] |

- **Rows 1 to 3** are the old lines. **Rows 4 to 6** give a button another card's handler.
- **Row 7** sends a read with the press. The line stays right and the double answers the read, so only the count of `fetch` calls sees it.
- **Bounded.** Every row runs TF only. No row changes an effect or a dependency list, and each added call runs once for a press, so none can loop.

The campaign runs once, on the reviewed tree. Its baseline is TF (53 runs). Record the base tree and the sha256 of IS and TF.

## 6. Milestones

One Builder delegation, about 6 tool calls; stop and report at 10. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in IS, TF or CC since the tree in the header goes to the Architect.
2. **Applies all blocks** in a scratch tree, records both sha256, and runs `npx tsc -b` and the tables below. A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of both runs and of the whole suite.

| Run | Files |
|---|---|
| A (1) | TF |
| B (3) | `IntentSurface.selfModApprove`, `buildQueueReload.bf1155`, `BuildQueueApprove.bf937` |

Each run is guarded: one worker, the lane's memory cap and time limit. Count the `not wrapped in act` lines of each file of both runs, on the base and on the candidate. A rise in any file of Run B goes to the Architect. For TF, report the new cases' share. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TF-1, TF-2 on the base; Run A | 53 run, 6 fail and 47 pass, each fail at the assertion of section 4, no hang |
| M2 | IS-1 to IS-3; Runs A and B | A 53 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 11's counts; 7 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 7. What does not change

- CC: what each card sends, its lines and its locks.
- The three buttons: their labels, their places and when they can be pressed.
- Edit and Cancel of the enriched text, and the Build Queue's own Approve and Reject.
- The vessel.

## 8. Enumeration

**The class:** a button of a chat card that adds a line and sends nothing. `addChatMessage('system'` in IS, read for handlers of a card's button, gives the three of section 1. The fourth card, for a failed build, has no such button: each of its options goes through `sendFromCard` (IS:1576).

## 9. Follow-ups (not here)

**Closed by this change, after the merge: F420.**

**Already rows, unchanged, with their recorded class and owner:**
- F419 (P3, ordinary reach; by reading; size: no): an agent card can start several designs. Owner: the next change to the agent card.
- F485 (P3, ordinary reach; pre-existing; by reading; for the main lane, a decision, with an HXI half; size: no): the chat offers Approve Build although the vessel always refuses it. Owner: the main lane, with the HXI lane for the button.

**No new row.** Sending the refusal would be the main lane's decision, and is not filed. By reading:
- **Design card:** it needs a new route that drops the proposal from the vessel's `pending_designs` (`src/probos/routers/design.py:48-51`).
- **Agent card:** with the capability ladder on, its request could be denied through `POST /api/capability-requests/{id}/decide` while it is pending (`src/probos/routers/chat.py:1035-1056`; `src/probos/routers/capability_requests.py:169-193`). The background task attempts the approval; `started` does not establish whether it has committed (`src/probos/routers/chat.py:1587-1603`). With the ladder off, the default, the card names no request.
- **Build card:** the approval route gets the file changes from the card itself (CC:87-95) and runs nothing, so a refusal would have nothing to drop there.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. The new line is true in every row of the table in section 2, and it stays true when it travels later in `history`.
2. The three handlers send nothing, and each button has its own handler.
3. The six red runs fail on the base at the named assertion, and K-4 passes there. No run leaves an answer open, also when an assertion throws.
4. TF-2 compiles under `strict`, and each `old` of section 5 occurs once in the final IS.
5. The comment, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking, PR text and checks

- **Number:** BF-1223, the last of the lane's range, claimed on #2173 (`8290360931`). The orchestrator enumerates again before the commit.
- **ASCII only:** the DECISIONS entry, the PROGRESS entry, the Build notes and the pull request's text hold no other character, apart from the em dashes of the two `## Era V` anchor lines below.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1223 -- Skip and Reject on a proposal card of the main chat say only what the press did (<date>, #2034)
- **The rule.** A button that only adds a line to the chat says what the press did, and claims nothing about the vessel's work. Skip on an agent card and Reject on a build card or a design card now say that the proposal was skipped or rejected here, that this sent nothing to the vessel, and that a request that was already sent is not taken back. This closes F420 on #2034.
- **How.** The three handlers keep their one chat line and still send nothing. The line does not depend on the card's state, and it is true in each. It no longer says "by Captain", the words the vessel uses when it really rejects a queued build.
- **What it does not cover.** The press sends no request and takes none back. The Captain's next message can carry the line to the vessel's language step, in the chat's last 10 lines. An agent card can still start several designs (F419: P3, ordinary reach; by reading; size: no).
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the lane's entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1223 (<date>), #2034 -- Skip and Reject on a proposal card of the main chat say only what the press did.**`
  - It keeps the last bullet of the DECISIONS entry whole.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0. The roadmap gets no row.
- **Pull request:** one with its batch, one gate. Title, if it goes alone: `HXI: Skip and Reject on a proposal card say only what the press did`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- **Commit messages:**
  1. `BF-1223: Skip and Reject on a proposal card of the main chat say only what the press did (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1223 (#2034)`
- **The body says:**
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - Skip on an agent card said that no agent was created, also after the vessel had taken the request. Reject on a build card or a design card said that it was rejected by the Captain, although the press sent the vessel nothing.
  - Now each line says that the proposal was skipped or rejected here, that this sent nothing to the vessel, and that a request that was already sent is not taken back.
  - What it does not do: a press stops no work at the vessel, and it changes no button of the card.
  - Tested in jsdom, not in a browser.
- **`npx tsc -b`** on the batch tree: this slot stays empty until it is measured.
- **The whole UI suite** with this change alone on the read tree, predicted: **634** files, **8,000** passed, 1 skipped (the measured base: 634 files, 7,992 passed, 1 skipped). On the batch tree, add 8 passed and no file to its own base, which the orchestrator measures again.

**The Captain's optional check:** when the chat shows a proposal card that he does not want, press Skip or Reject. The chat adds the new line.

## 12. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 7 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 11, and the broad gate is green on the pushed tree.
4. No file changes but IS, TF, this prompt and the trackers of section 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 13. Prior Art and Blind Spots

**Internal.** Adopted: the rule of BF-1150 and BF-1186 that a card's line says what is known and no more (CC:1-4, 114-122). **External.** None searched: three lines of text in one component.

**Blind spots that the row does not name:** the chat's lines travel to the vessel as `history`; the old Rejects used the vessel's own words for a real rejection; with the capability ladder on, agent cards in two windows can name one build request.

## 14. Engineering notes

No new state, prop, import or exported name.

## 15. Verified Against Codebase (2027-01-01, tree `911f5fbed`)

| Claim | Line |
|---|---|
| the three handlers; their buttons | IS:947-949, 972-974, 977-979; 1193, 1419, 1734 |
| the cards are drawn from the message's own proposal, for the last 30 messages | IS:1152, 1349, 1616; 1103 |
| an agent card comes from the answer to his message; build and design cards from events | IS:547-550; `ui/src/store/useStore.ts:3962-3977, 4252-4268` |
| `again`, `taken` and the lock | CC:58, 69, 99, 147 |
| `addChatMessage` writes the store and `localStorage`, and sends nothing | `ui/src/store/useStore.ts:3348-3372` |
| the last 10 lines go out as `history`; the vessel passes them on | IS:467-478; `src/probos/routers/chat.py:925` |
| the agent route; a task that can end without a design | `src/probos/routers/chat.py:1454-1469, 1587-1603` |
| with the ladder on, a card names a request that is joined while it is pending; an approval needs it pending; a denial too | `src/probos/routers/chat.py:1035-1056`; `src/probos/cognitive/nl_gap_triage.py:119-122, 243-250`; `src/probos/routers/capability_requests.py:169-193` |
| the design route; the build route | `src/probos/routers/design.py:40-73`; `src/probos/routers/build.py:105-133` |
| TF's ledger, held answers and teardown | TF:32-63, 208-219 |
| `strict` is on, and the tests are type-checked | `ui/tsconfig.json:14, 21` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| nothing else uses the handlers | `skipSelfMod`, `rejectBuild`, `rejectDesign` over `ui` | 6 lines, all IS |
| no test or spec reads the old lines | `no agent created`, `rejected by Captain` over `ui` | 4 lines: IS:948, 973, 978, and a build's `error` in a fixture (`buildQueueReload.bf1155.test.tsx:61`) |
| IS has one production mount | `<IntentSurface` over `ui/src` and `ui/e2e` | `App.tsx:135`; all others are tests |
| no test reads IS as text | `IntentSurface\.tsx` or `IntentSurface.*\?raw` over `ui/src` and `ui/e2e` | 8 lines, all comments; no `?raw` import |
| no other mounted test shows one of the three cards | `selfModProposal`, `self_mod_proposal`, `buildProposal`, `architectProposal`, `build_generated`, `design_generated` over the tests of `ui/src` and `ui/e2e` | TF, `IntentSurface.selfModApprove`, and `useStore.test.ts`, which does not mount IS |
| the new sentences are not there yet | `sent nothing to the vessel`, `proposal skipped here`, `proposal rejected here` over `ui` | 0 |
| the number is not used for other work | `BF-1223` over `prompts`, `ui/src`, `docs/development` and the two trackers; `git log --all --grep=BF-1223` | 6 prompts and 3 commits, of batches 16 and 17; the prompt lines read name the lane's range |
| the anchors of the two trackers occur once | `^## Era V ` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser.

## Build notes

Built on 2027-01-02 (clock times below are UTC, written with `Z`, and every one of them is of 2027-01-02; the contract was drafted on 2027-01-01), in the work tree `D:\ProbOS-worktrees\speech-hxi-f241` on the branch `fix/bf-1223-skip-and-reject-on-a-proposal-card-of-the-main-chat-say-only-what-the-press-did-20270102`, cut from `aeeb0282478a9f181be5be27e3c6839d65b873b1` (`aeeb02824`: the merge of batch 17's pull request #2377 into `origin/main` at 03:37:42Z, the merge commit's own committer time reading 03:37:41Z; its `ui` tree is `5bb4b0948ebbc94b02f51c363ee8e13f5e07a0c2`, the `ui` tree that this contract anchors on: its "Tree of every anchor" line says that it was read at `911f5fbed00e2d7be9e58b70791d5dfe3de1a741`, the head of that pull request (the merge's second parent), whose `ui` tree is the same), and merged, with the batch's other slice (BF-1222 and BF-1223 are its two), into the batch branch `fix/bf-1222-bf-1223-the-hxi-batch-18-20270102`, cut from `73ceb4b3fcaab36e6830073b71b25ac2ae9e1ab5` (`origin/main` after the main lane's pull request #2379 merged on 2027-01-02 at 06:16:24Z; that merge changes 42 paths over `aeeb02824`, none under `ui/`, `scripts/`, `.github/`, `docker/` or `desktop/`, and its `ui` tree is `5bb4b0948ebbc94b02f51c363ee8e13f5e07a0c2`, the same as the slices' base) by two merge commits (`f433237c47aa` for BF-1222 and `eac16efd5696` for BF-1223, in that order, both made at 06:23:25Z; the batch's `ui` tree is `21ec0d5fdffefac19ee182c1543bfb98f29a49bf`, which differs from `5bb4b0948ebb` only by the 5 `ui/` paths of the two items; no merge conflict arose). The draft pull request #2380 (opened at 06:23:58Z) ran its CI on the head of the two merges, `eac16efd5696`, before the documents. One change for #2034: **BF-1223**: Skip and Reject on a proposal card of the main chat say only what the press did. It closes row F420 of #2034 (the contract's header says "Closed by this change, after the merge: F420"); the row is ticked after the merge. UI and documents only; no new AD number, no vessel change. The numbers BF-1218 to BF-1223 were claimed for the HXI lane on #2173 (`8290360931`), BF-1223 among them (the contract calls it the last of the lane's range). The orchestrator enumerated the BF numbers again on 2027-01-02 at 06:27Z, before the documents (`enum_bf_numbers.py <tree> --floor 1200`; the record is `bf-enum-b18-0627z.txt` in the lane's files, and `bf-enum-b18-0627z-commits.txt` and `bf-enum-b18-0627z-notes.txt` list the commits and the notes of #2173 that name the numbers BF-1221 to BF-1223): the git subjects of all refs and the prompt files of every work tree name BF-1222 and BF-1223 only for this batch's own changes (six commits by their subjects: for each of BF-1222 and BF-1223 the contract commit, the code commit and the merge commit; and the two contracts) and BF-1221 in none, and the highest number in each of these two sources is BF-1223; no issue title names a number above BF-1158 and no row of the roadmap's Bug Tracker one above BF-927; and nine notes of #2173 name these numbers (three of this lane, its claim `8290360931` and its END notes `8294282001` and `8297960662`, and six of the main lane: its START notes `8291025461`, `8294986937` and `8298580575` and its MERGED notes `8292615567`, `8296471794` and `8300691146`, which name them as this lane's), none giving one to another work item (the range BF-1218 to BF-1223 was claimed for the lane in `8290360931`; the highest number named on #2173 is BF-1224, in the main lane's notes, which keep BF-1203, BF-1210, BF-1217 and BF-1224 and higher for themselves and name BF-1218 to BF-1223 as this lane's). Counts are the contract's sections 0, 4, 5 and 6 and the orchestrator's records.

### What was built

Short names, as in the contract's section 0: **IS** `ui/src/components/IntentSurface.tsx` (the file that changes), **TF** `ui/src/__tests__/IntentSurface.cardAnswers.bf1150.test.tsx` (the existing test file that gets the new cases) and, read only, **CC** `ui/src/store/chatCardRequests.ts`; a reference such as IS:947 is a line of that file, and the lines of IS and CC are the base's unless the text says "on the candidate" (the change adds three lines above the handlers, so the lines of IS from 947 on move down by 3), while the lines of TF that the text gives (TF:3-4, 721, 763, 765, 785, 786, 806 and 823) are the candidate's, whose TF has 831 lines.

- **The contract** `prompts/bf-1223-skip-and-reject-on-a-proposal-card-of-the-main-chat-say-only-what-the-press-did.md` (460 lines as committed; the LF copy of the final text in the lane's files is 30,803 bytes, sha256 `021188AE4E20B5009AE1F3B49D59D93620B08FAA354FB00DD3758751273F0B2B`, and the committed prompt has the same text: its blob `87e5b72960569bc10a9888703558e5c6b93abec5` is what `git hash-object --no-filters` gives for that LF file): drafted by `claude-architect` (Opus 5.6) on 2027-01-01 and revised by the Architect and the orchestrator on 2027-01-02, in three rounds of the contract review and the round-three brake, as its provenance line counts them: three revisions, of 27, 6 and 2 hunks (the next three bullets). Round 1 read the draft after one mechanical edit by the orchestrator (the ids of the two test blocks, `T-1` and `T-2`, became `TF-1` and `TF-2`, so that the lane's block checker reads them; nothing else changed; the draft is 25,732 bytes and 431 lines, and the text that round 1 read 25,734 bytes). The contract depends on batch 17 for the tree only, with no behaviour (its header; batch 17 is in the base): by its section 0, IS, TF and CC are in none of the 11 paths that `git diff --name-only origin/main...HEAD -- ui` listed for batch 17's branch when the contract was drafted, and it says that BF-1221 and BF-1222 change neither IS nor TF (of the two, only BF-1222 is in this batch). The three production blocks IS-1 to IS-3 are as the Architect first wrote them (the `final` of IS is the same in the oracles of the draft and of every revision, and the provenance line says "unchanged since the draft"); the test blocks are as revision 1 left them (TF's `final` is the same in revisions 1, 2 and 3); rows 1 to 6 of the mutation table are as in the draft, and row 7 was rewritten in revision 1 (the draft's mutant sent a POST to `/api/design/approve`, which the write ledger already saw; the revised one sends an accepted GET of `/api/system/extensions`, which only the count of `fetch` calls sees, and its killed-by cell gained K-4 [design]); and the DECISIONS entry's text changed once, in revision 1. The contract was committed once, in its final form (revision 3), before the code, as `796631a27e41afa9e3247bf8ef05f8bfacca0ea4` at 05:22:35Z (it adds the prompt only; its `ui` tree is the base's). The DECISIONS entry is the contract's own (its section 11, with the build's date in the place of `<date>`); the orchestrator pastes it with the build's date, in the documents commit and not in the slice commit. The roadmap gets no row. For this change alone on the read tree the contract predicts 634 files and 8,000 passed with 1 skipped (predicted, not measured: its measured base was 634 files, 7,992 passed and 1 skipped, and this change adds 8 runs and no file).
- **Round 1 and revision 1.** Revision 1 (27 hunks, by the Architect: text, and the test block TF-2; IS-1 to IS-3 unchanged; the text became 28,891 bytes and 458 lines) followed round 1 (eleven findings, R1 to R11: three P2, seven P3 and one size finding, each of ordinary reach and none a production regression, verified by the reviewer by reading and searching; NOT READY; `Size findings` 1; the report is `review-contract-r1-report.txt`, verbatim, and the Architect confirmed every finding against the code): R1 (P2): the new cases checked that nothing was sent only through the write ledger (`sent`) and the list of unexpected requests, but the `fetch` double answers a listed read without a record, so a read added to a handler would have left every new case green (repaired: all eight runs compare the number of `fetch` calls before and after the press, and row 7 became an accepted read); R2 (P2): the text (section 2 and the DECISIONS entry) said that the vessel does not learn of the press, though the system line enters the chat's `history` (IS:467-478) and the vessel can pass it to its language step (`src/probos/routers/chat.py:925`) (repaired: "the press sends no request", with the `history` qualification kept); R3 (P2): the text treated an agent card as standing alone and put the limit of a denial at the answer `started`, though agent cards are reply-local but, with the capability ladder on, cards in two windows can name one pending build request (`src/probos/cognitive/nl_gap_triage.py:119-122`), and the approval runs in a task that `/selfmod/approve` only schedules (repaired in part: the window sentences were deleted, the shared request became a row of the table of states, and the cutoff sentence was rewritten, in which round 2 then found one clause wrong); R4 (P3): "the card stays" is not true at the boundary of the displayed history, because the chat draws its last 30 messages (IS:1103); R5 (P3): a green K run could end with the opened chat's focus timer still pending (K has its own `afterEach` with a pause of 200 ms); R6 (P3): the runs did not assert their premises right after the setup (the helper `start()`, with four callers, asserts one such button, an open approval and an empty ledger); R7 (P3): a cell of the table equated scheduling with creation (it now says that Skip claims an outcome that the page does not know); R8 (P3): two censuses were wrong (the search for `IntentSurface.tsx` finds 8 comment lines and no raw import, and BF-1222's contract names IS but does not change it) and the consumer census left out the two mounts through App (it now lists 27 direct mounts and 2 through App); R9 (P3): three instructions still used the block ids `T-1` and `T-2`; R10 (P3): section 9 dropped the recorded classes of F419 and F485 (kept); R11 (P3, size): a wrapper with one caller, `showBuildProposal` (deleted; the build frame is inlined in the `build` entry). In its own sweep the Architect repaired two more sentences (one said that the vessel was sent nothing, which is false after an approval; one said that a build "is scheduled" at the press, which may have ended by then) and deleted two sentences for size. The hunks, by their headings in `architect-r1-hunks.out.txt`: 1 the status line; 2 and 3 section 0; 4 section 1; 5 the reach; 6 to 8 section 2; 9 to 14 section 4 and TF-2; 15 the census of the mounts; 16 row 7; 17 the ids of M1; 18 section 9; 19 the block id in section 10; 20 the DECISIONS entry; 21 and 22 section 11; 23 section 13; 24 section 14; 25 to 27 section 15. Oracle files that changed: TF and DECISIONS.md, and not IS; no count moved (8 new runs, 6 red and 2 green on the base, 53 runs in TF, 7 rows).
- **Round 2 and revision 2.** Revision 2 (6 hunks, text only, by the Architect; 28,839 bytes and 458 lines) followed round 2 (a delta review of revision 1 by the same reviewer: NOT READY with two findings of the text, N1 (P2) and N2 (P3), both in sentences that revision 1 had added, each of ordinary reach, and neither needing a production change; `Size findings` 0; it found R1, R2 and R4 to R11 resolved and R3 resolved in part, N1 being what remained of it): N1: the sentence on the limit of a denial said that the task commits the approval after the answer `started`, an order that the code does not give (`/selfmod/approve` only schedules the task and answers `started` at once, `src/probos/routers/chat.py:1464-1469`, and the task can refuse without committing anything, `src/probos/routers/chat.py:1587-1603`); N2: the timing argument of the counting cases said that the page's own repeated reads come 10 s or more after the read before them, which is not general (a failed read is timed from the first failure: `ui/src/utils/resourceState.ts:22-27`), and named a scroll timer that these setups do not start (at opening the thread is not drawn, and that effect depends only on `active`: IS:200-208, IS:1091). The Architect confirmed both by reading and repaired them by narrowing: the clause became "The background task attempts the approval; `started` does not establish whether it has committed", and the no-poll argument now names only the first repeated read (10 s after the first read, also after a first failure, `resourceState.ts:23, 27`, and 30 s for the badge, `ui/src/components/CommercialOverlayBadge.tsx:17`) and the timers that the opening really starts (the focus timer of 50 ms, IS:387, and the delay of the outside-click listener, 100 ms, IS:229-231), a narrower bound than the one in the orchestrator's request, which needed ready or empty answers; in its sweep of revision 1's added sentences it cut three more (the words "of the writes" of the ledger, the sentence "A write would fail the same count." of row 7's note, and "belongs to one answer" of section 13). The hunks: the status line, section 4 (the ledger, and the reads and timers), row 7's note, section 9 and section 13. No oracle file changed: IS, TF and DECISIONS.md stay byte-identical. The round-2 report was not saved as a file: the record of it is the two findings that `architect-r2-hunks.req.md` quotes.
- **Round 3, the round-three brake and revision 3.** Revision 3 (2 hunks, text only, by the Architect under the round-three brake: the status line and one sentence of section 4) followed round 3 (a delta review of revision 2 by the same reviewer: NOT READY with one finding, N3, P3, of the text, of ordinary reach, with no production regression and no size finding; it found N1 resolved and N2's own defects repaired (N3 qualifies the repaired sentence), and everything else that it checked held: the cuts of revision 1's sentences, the byte-identity of the three oracle files, every anchor once, the seven mutation rows, the documents' ASCII and the pull request's text, 45 + 8 = 53 runs and 7,992 + 8 = 8,000): the no-poll argument of the counting cases compared deadlines from different clocks. Approval polling computes its deadlines, and re-arms on every store update, with `Date.now()` (`ui/src/store/approvalPolling.ts:32`), while the limit of a case is measured by Vitest's own elapsed time, so a forward correction of the system clock can make an approval poll due at once while the case is far below its 5 s; the chat line that the press adds updates the store and so re-arms that poll; the two ordinary approval reads can then raise the count of `fetch` calls during the wait and fail a correct handler's no-send assertion. With a clock that advances normally the reviewer agreed that the argument holds. The lane's rule forbids a fourth round on the orchestrator's own authority, so the orchestrator asked the Architect for one decision (continue, rescope, split or redesign), with a design line (the request is `architect-brake-r3.req.md`). The Architect answered `Design: holds` (IS-1 to IS-3 are byte-identical since the draft, and no finding of three rounds faults them; N3 can only turn a correct K case red, and it cannot hide a request, because the count of `fetch` calls only grows) and chose **rescope**, with no round four: N3 is repaired in the text, in 2 hunks (the answer is `architect-brake-r3.out.txt`, at 05:19Z): the status line, and the "Reads" sentence of section 4 (C:135 of the committed prompt), which now says that no polled read falls between "provided that the wall clock does not jump forward during the case", that the 10 s are measured with `Date.now()` so that a forward jump can make those reads due at once and fail a correct case, and that it cannot hide a request because the count only grows. The Architect rejected a clock double in the K cases (a frozen `Date` also reaches the message ids and timestamps, `ui/src/store/useStore.ts:3350, 3353`, and needs a restore on every path; it would reopen a converged oracle for a test-only limit) and a narrower count (leaving out the approval routes would hide a handler that reads them, and comparing right after the press, before the wait, needs no clock but misses a deferred read), found no other sentence with the same missing condition, and differed from the orchestrator's draft on one point: the sentence does not say "10 s or more", because a slightly shorter jump plus the elapsed time is enough. It added that a K case that goes red only at `expect(asked())` is to be reported as the contract's section 6 says, and that a clock jump is to be checked for before it is treated as a defect. No oracle file changed: IS, TF and DECISIONS.md stay byte-identical. There was no fourth round, and the repaired sentence was not reviewed again, because the Architect held that it has no code consequence and is not a P1, a regression or a finding that would break the next run; the code review of the built candidate reads it: its brief named C:135 as a property to verify. The decision is recorded on #2034 (comment `8299730660`). The round-3 report was not saved as a file: the record of it is the finding that the brake's request quotes. The contract's status line reads "revision 3, after the round-three brake of the contract review (rescope)"; its provenance line (line 5) was added to revision 3's text (29,143 bytes, 458 lines) to make the committed text.
- **BF-1223: Skip and Reject on a proposal card of the main chat say only what the press did.** On the base, three buttons of the main chat's proposal cards only added a line to the chat: Skip on an agent card (IS:1193, handler IS:947-949), Reject on a build card (IS:1419, IS:972-974) and Reject on a design card (IS:1734, IS:977-979). Each handler made one call of `addChatMessage`, sent nothing and read nothing about the card's own request, and its line said what the vessel did: `Skipped`, an em dash and `no agent created.`, `Build rejected by Captain.` and `Design proposal rejected by Captain.` (IS:948, 973 and 978). By reading, on the base: after Build Agent is answered `started`, that button is unlocked again (CC:58) and Skip then says that no agent was created, which the page does not know, since the vessel scheduled a task for one (`src/probos/routers/chat.py:1464`); after Approve & Build is answered `forwarded`, that button is locked (CC:69, 147) but Reject is not, and Reject then says that the proposal was rejected, although the vessel scheduled a build of it (`src/probos/routers/design.py:66`); and `rejected by Captain` is also what the vessel records when it really rejects a queued build (`src/probos/build_dispatcher.py:455`). Now each handler keeps its one chat line, and the line speaks only of the press: `Agent proposal skipped here.`, `Build proposal rejected here.` and `Design proposal rejected here.`, each followed by `This sent nothing to the vessel, and a request that was already sent is not taken back.` (IS-1 to IS-3: one constant string, `pressOnly`, which is not a dependency of the three callbacks, and the three lines). No request is sent, and the handlers change no card and no lock; they do not read the card's state, so the line is the same in every state. The contract's table of states (its section 2) has 6 rows, each for the state of the card's own request when he presses, and reads the new line as true in each, by reading: no request was sent (the press sends nothing, and there is no request to take back); the request waits for its answer (the press does not stop it); the vessel took it (agent, design; the vessel takes no approval of a build card: `src/probos/routers/build.py:105-133`; the press does not stop the scheduled task); it was refused or ended without a usable answer (the press takes nothing back); another window sent it (build and design cards come from events, and with the capability ladder on agent cards in two windows can name one build request: the line names no window for the request); and he presses Skip or Reject twice (the same line twice, and both are true). "Captain" is gone from the lines: the old lines named him as the one who decided, which reads as a record of a decision, and the press records none at the vessel.
- **Reach.** Ordinary, by reading, not measured in a browser (the contract's section 1). The cards are drawn only in IS, and `ui/src/App.tsx:135` is its only production mount, so this is the full HXI and not Compact; one window is enough. The cards are drawn from the message's own proposal, for the chat's last 30 messages (IS:1152, 1349, 1616 and 1103): an agent card comes from the answer to his message in this window (IS:547-550), and build and design cards come from events (`ui/src/store/useStore.ts:3962-3977, 4252-4268`). The code review's census of the mounts: `<IntentSurface` on 76 lines in 28 files, `App.tsx:135` and 27 test files.
- **Limits,** as the contract states them: the press sends no request; his next ordinary message carries the chat's last 10 lines as `history` (IS:467-478, each text cut at 300 characters), and the vessel can pass them to its language step (`src/probos/routers/chat.py:925`), so the new line can travel that way, as the old one could (the code review counted the three lines at 116, 117 and 118 characters, below the UI's 300-character cap and the decomposer's 200-character cap, `decomposer.py:391-394`: not cut); lines that the chat already holds keep their old text; the chat draws its last 30 messages (IS:1103), so a new line can push the oldest one, with its card, out of view, as before; and the counting cases assume a wall clock that does not jump forward during a case (section 4: such a jump can fail a correct case, and it cannot hide a request). Not tested, by the contract: the press after a refusal or after no answer, and with a second window; the handlers read no state, so these rest on K-1, by reading.
- **Rejected,** as the contract says: sending the refusal (it needs the vessel: section 9); a line that depends on the card's state (it needs the card's id in each handler and a record of taken requests, which the page does not keep for an agent card that can still be pressed, and it would say nothing more that is certain); "The vessel was not told." (his next message can carry the line there); "A design that it already started goes on." (`started` means that a task was scheduled, and with the capability ladder on the task can end without a design: `src/probos/routers/chat.py:1587-1603`); and one text for both Rejects (with both cards in the chat, he could not tell which one the line is about). The draft replaced the texts that the batch's selection consult had proposed (`The vessel was not told: a design that it already started goes on.`), because they can be false (the review brief of round 1 names this replacement among the draft's decisions to check).
- **The class and the prior art.** The contract's class (its section 8) is a button of a chat card that adds a line and sends nothing: `addChatMessage('system'` in IS, read for handlers of a card's button, gives the three of its section 1; the fourth card, for a failed build, has no such button, because each of its options goes through `sendFromCard` (IS:1576). Its section 13 adopts the rule of BF-1150 and BF-1186 that a card's line says what is known and no more (CC:1-4, 114-122), and searched no external source (three lines of text in one component); its blind spots that the row does not name: the chat's lines travel to the vessel as `history`, the old Rejects used the vessel's own words for a real rejection, and with the capability ladder on, agent cards in two windows can name one build request. Its section 14: no new state, prop, import or exported name.
- **The files.** Production (1): IS (2,608 to 2,611 lines, +6 and -3). IS-1 adds the constant `pressOnly` (`'This sent nothing to the vessel, and a request that was already sent is not taken back.'`) above Skip's handler, with a two-line comment (IS:947-949 on the candidate), and gives Skip the line `'Agent proposal skipped here. ' + pressOnly` (IS:951 on the candidate; the old line was IS:948); IS-2 gives the build Reject `'Build proposal rejected here. ' + pressOnly` (IS:976; the old line was IS:973) and IS-3 the design Reject `'Design proposal rejected here. ' + pressOnly` (IS:981; the old line was IS:978). The three lines are 116, 117 and 118 characters long (the code review's count). The dependency lists of the three callbacks (`[addChatMessage]`) and the three buttons do not change: the buttons are at IS:1196, 1422 and 1737 on the candidate (IS:1193, 1419 and 1734 on the base). Tests: 1 existing file, TF (718 to 831 lines, +114 and -1; the 45 runs that it held do not change: the code review counted 715 original body lines equal to HEAD's, the contract's commit, whose TF is the base's). TF-1 changes the header comment (one line replaced by two, TF:3-4: the header names the K cases), and TF-2 adds the describe "BF-1223: Skip and Reject say only what the press did" (TF:721 to the end of the file) of 8 runs, K-1 to K-4. K-1 (a table of three: agent, design, build) presses the button twice on a card that sent nothing and checks that the chat holds the earlier lines and then the new line twice, that the page shows it, that the number of `fetch` calls did not change and that the write ledger is empty. K-2 (a table of two: agent, design) first lets the vessel take the card's own request (the answers `started` and `forwarded`), then presses Skip or Reject, and checks the line, the count, that the ledger still holds only the card's own request and that the card's lock is as it was. K-3 holds the answer of Build Agent, presses Skip while it waits, and checks the line, the count and the locked button, and, after the held answer is settled, that the button is unlocked again and that the request was sent once. K-4 (a table of two: agent, design) presses Skip or Reject and then the card's own button, and checks that the press sent nothing and left the lock as it was, and that the card still sends its request. TF mounts the real `IntentSurface` and the real store and doubles `fetch` (its header says so); the new cases add no double, no import and no `vi.mock`: they use TF's ledger (`sent`, and `unexpected`, which its `afterEach` asserts is empty), its held answers (which its `afterEach` settles on every path) and two new helpers, `asked()`, which counts every `fetch` call, and `start()` (four callers), which mounts, shows the card and asserts one such button, an open approval and an empty ledger before the press; K has its own `afterEach` (a pause of 200 ms, which lets the opened chat's timers end). Two paths in all, 120 insertions and 4 deletions (the slice commit `40ca66e6b18cfdfde01d8646d7bd614075f16ce6` at 06:11:32Z, tree `d7450cd5c8cdef1fd8015f812910d926947bd008`, whose `ui` tree is `f4635f99071f6d4f45cfd2d94581d3e31fe8c43f`).
- **The files equal the oracle's files by sha256** (the files that the contract's blocks emit; the oracle also holds DECISIONS.md, which is not in the slice). The Builder was `build-bf1223`, a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test, type check or build in its brief (`builder-apply-brief.md` in `bf1223` of the lane's files): in one delegation, with 21 tool calls (the contract's section 6 sets about 6 and a stop at 10, and the brief about 12 and a stop at 20), it applied the two test blocks (M1: TF-1 and TF-2) and then the three production blocks (M2: IS-1 to IS-3) by hash. The orchestrator compared the sha256 of both files with the oracle's `final` itself (status, digest, line endings and `git diff --cached --check`), staged by path, and the pre-commit check (`precommit_check_b12.py`, about 05:25Z, RESULT OK: the staged files equal the oracle's `final`) compared them again: its index tree is `d7450cd5c8cdef1fd8015f812910d926947bd008`, the tree of the slice commit. Both files have CRLF line endings (`oracle-final\hashes.json` in `bf1223` of the lane's files). The hashes, base then final: IS `E21246C3AF22510F4675A4F2D2326C785879C5CD868407ED967FA262327474D9` then `4AFD28AE79B8ECC36E0492365B8C69225F2E2EA6E233549C2EDC822A73E3609A` (base blob `7fb85963cea226c559a07f3ade2f341095b4bd09`, committed blob `f632faf1297e5e260799c13c1f2462fdb76d70b4`); TF `6EEDFC85E76E94D775FDDE8844E4E13FCD91A36E1A1015F9D8BF149AED7A4692` then `85C23AD1A3368AB318E132FE283A50CD98B5A580C29BD06D593E3A912EBEB089` (base blob `4f942a5159eaf528773fcf4ea363e01973290063`, committed blob `98a6989c137a4a95ac76b19892eac60a3505bfd7`); DECISIONS.md, in the oracle only, `C1EE4C8A710707917A4B4505FA13AD4B352AC2500A64AA56B79E70BC1A10A0C0` then `D89A36BDE09A6EF2ECCFA3B5669D7B96282EF26BAE75E45A51CEA6A4B10D59AB`. IS's `final` is the same in the oracles of the draft and of every revision; TF's changed once, in revision 1 (it was `E07E414E6CBA20CE809F0CB55F4218E9E111A7F61F7AD2879EB3A1EED6733BDF` in the oracle of the draft as round 1 read it), and DECISIONS.md's changed once too, in revision 1 (`CC92E66C840DCDF3360E7DCC3ECDABD3CE869D31249292758877A63D9141FAF9` before); revisions 2 and 3 changed no oracle file. The block checker reads the contract against the base's `ui` tree (`5bb4b0948ebbc94b02f51c363ee8e13f5e07a0c2`), not against the branch's own tree, and read the committed contract CLEAN there (3 production blocks, 2 test blocks, 1 tracker block, 6 SEARCH/REPLACE pairs, 0 new files and 7 mutation rows). The base blobs of IS, TF and CC are the three that the contract's header names (so no hunk touched them between the contract's tree and the base), and CC is the same blob in the slice commit. The 3 lines that hold "BF-1223" in the two files are the contract's comments and describe (IS 1, TF 2: TF:4 and TF:721).
- **Not changed,** as the contract's section 7 lists: CC (what each card sends, its lines and its locks); the three buttons (their labels, their places and when they can be pressed); Edit and Cancel of the enriched text, and the Build Queue's own Approve and Reject (the queue's Reject does send, IS:2031 on the base, and this change does not touch it); and the vessel.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time). They ran after the end of the other lane's gate (its END note, comment `8300190975` on #2173, 2027-01-02 05:51:02Z), each step preceded by a read of #2173 (no new comment since that note) and a commit-charge check (at most 75%; the five readings were 69.7%, 67.8%, 69.1%, 65.7% and 68.1%). The chain (`host-chain-b18-run1.log`) ran both slices' five steps in one run, BF-1222's first; BF-1223's five steps ran from 05:54:12Z to 05:57:31Z by the chain's stamps. Run definitions: **A** = TF (53 runs: the 45 that the file held, A cases 28, E cases 9 and X cases 8, and the 8 new ones); **B** = the three neighbouring files of the contract's section 6 (33 runs): `ui/src/__tests__/IntentSurface.selfModApprove.test.tsx` (2 runs; it presses Build Agent and asserts the request's body), `ui/src/__tests__/buildQueueReload.bf1155.test.tsx` (15 runs; it counts the build queue's own Reject) and `ui/src/__tests__/BuildQueueApprove.bf937.test.tsx` (16 runs; it presses that one). **The base** is `D:\ProbOS-worktrees\speech-hxi-red15` (a clean work tree at `aeeb02824`, whose `ui` tree `5bb4b0948ebb` is this branch's base; the candidate's TF was copied over its tracked file for the red table, and the tree was restored afterwards: `base tree restored: 0 entries left` at 05:55:47Z in the chain's log); the candidate's runs are in the work tree `D:\ProbOS-worktrees\speech-hxi-f241`, on the contract's commit `796631a27` with the candidate's two files staged (the slice commit, made after the runs, holds that tree). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record) and, for `npx tsc -b`, the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1223` of the lane's files, and the chain's full log is `host-chain-b18-run1.log`; the raw logs, which name the cases and the failing assertions, are named by the `log=` field of each record, under `C:\Users\seang\AppData\Local\Temp\hxi-capped\`). **The figures below are from runs on the final files:** IS and TF equal the oracle's `final` by sha256 (the orchestrator compared both with the oracle, the pre-commit check compared the staged files again, and every run of the campaign restored IS to its hash). Each run of the figures was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (05:54:20Z) | exit 0 (22.8 s, peak 1,422 MB) |
| The red table (TF over the base's code, 05:54:53Z) | **A: 53 runs, 6 failed and 47 passed**, exit 1 (45.9 s, peak 485 MB), not killed by the cap, with no `stderr \|` header and no `not wrapped in act` line; the 6 that fail are K-1 [agent], K-1 [design] and K-1 [build] at TF:763 (`expect(lines()).toEqual([...earlier, line, line])`: each receives the old line twice, where the new line twice was expected), K-2 [agent] and K-2 [design] at TF:785 (the second `expect(lines())`, after Skip or Reject: each receives the old line) and K-3 at TF:806 (`expect(lines())`: it receives the old line), as the contract's section 4 says; the 47 that pass are the 45 runs that the file held and the two K-4 runs, which pass there by design: they guard that the press leaves the card's lock as it was and that the card still works |
| Green on the candidate (05:55:54Z) | **A: 53 passed**, 0 `stderr \|` headers and 0 `not wrapped in act` lines (39.4 s, peak 526 MB) |
| B on the base (05:56:48Z) | **33 passed** (3 files; 9.6 s, peak 395 MB), 24 `stderr \|` headers and 20 `not wrapped in act` lines in 1 file (all 20 in `BuildQueueApprove.bf937.test.tsx`: its baseline) |
| B on the candidate (05:57:12Z) | **33 passed** (3 files; 9.9 s, peak 492 MB), each file's passed, failed and skipped counts equal to the base's (`BuildQueueApprove.bf937` 16, `buildQueueReload.bf1155` 15 and `IntentSurface.selfModApprove` 2 passed; none failed or skipped), the same 24 headers (13,144 characters of stderr on each side) and the same 20 act lines in the same file, so the candidate adds no act line in any file: the contract's reading that the new cases add none holds, and the new cases' share of the act lines in TF is 0 (0 on the base's code and 0 on the candidate) |

### Campaign of record

The mutation campaign is the 7 rows of the contract's section 5 (all in IS) over a baseline of 53 runs (TF; every row runs that one file: `campaign-spec.json` holds 7 rows, 53 base runs, IS as the file that the rows change and TF as the test, which is its default). **The campaign ran on a campaign copy of the contract.** The campaign runner reads the mutation table between the headings `## 6. Mutation table` and `## 7. Milestones`, and the contract numbers those sections 5 and 6: the chain's first attempt (`campaign-chain-b18-run1.log`, from 05:58:20Z) stopped at the dry step of BF-1222, the other slice of the batch, at 05:58:33Z (`ValueError: substring not found`), so nothing ran, and BF-1223's steps did not start in it. The campaign of record ran in the chain's second run (`campaign-chain-b18-run2.log`: 05:59:26Z to 06:10:04Z for both slices, and from 06:02:33Z for this one) on a campaign copy of the contract, `contract-campaign-lf.md` in `bf1223` of the lane's files, in which only those two headings are renumbered (`## 6. Mutation table` and `## 7. Milestones` in the place of `## 5. Mutation table` and `## 6. Milestones`; it has the same 30,803 bytes as the final text); the committed contract is unchanged, and the table's rows are the contract's. The campaign runs one process at a time through the guarded wrapper (one worker, a memory cap) in the slice's work tree itself (`D:\ProbOS-worktrees\speech-hxi-f241`, at the contract's commit `796631a27` with the candidate's two files staged; the files equal the oracle: the cases file `cases-cand.json` was read at 06:02:39Z from the output of the candidate's Run A (the `log=` file of its record: 53 runs under 27 ids), and the runner's dry pass (stamped 06:02:45Z in the chain's log; nothing run) read the 7 rows, found every `old` once in its file, found every named killer in its row's cell with runs in the cases file and its title in TF, and passed its hash checks), each row an `old` to `new` change on one line of IS that the cases its cell names are to kill. The killers are by reading; a red from a transform error is not a kill; a survivor goes to the Architect and no test is weakened; every row runs TF only, no row changes an effect or a dependency list, and each added call runs once for a press, so none can loop (the contract's section 5). The campaign was preceded by a read of the coordination issue at 06:02:51Z (no new comment since `8300190975`) and a commit-charge check (68.8%; the two earlier steps of the chain read 67.5% and 68.1%). **It ran once, as 8 runs (the baseline and 7 rows), from 06:02:51Z to 06:10:04Z by the chain's log, the wrapper's processes starting from 06:03:01Z (the baseline) to 06:09:20Z (row 7) by the stamps in the names of their logs (the host's local time, converted), each taking 39.0 to 42.7 s with a peak of 494 to 536 MB: the baseline passed 53 of 53, every row failed exactly the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap.** The record is `campaign-bf1223.json` in `bf1223` of the lane's files (the runner's log is `campaign-run.log`, and the campaign chain's is `campaign-chain-b18-run2.log`, which also holds BF-1222's campaign). The table's baseline row prints the campaign tool's template in the File cell, "none (baseline: the four test files of the campaign)"; the baseline here is TF alone (`campaign-spec.json`), and the table below says so. The last column names cases, and a case can stand for several failed runs: K-1 is a table of three runs (agent, design, build), and K-2 and K-4 are tables of two (agent, design). Rows 1 to 3 put the old lines back, one for each card: row 1 gives Skip the old line `'Skipped \u2014 no agent created.'` and fails K-1 [agent] at TF:763 (it receives the old line twice, where the new line twice was expected), K-2 [agent] at TF:785 and K-3 at TF:806; row 2 gives the build Reject `'Build rejected by Captain.'` and fails K-1 [build] at TF:763; row 3 gives the design Reject `'Design proposal rejected by Captain.'` and fails K-1 [design] at TF:763 and K-2 [design] at TF:785. Rows 4 to 6 give a button another card's handler: row 4 gives Skip `rejectDesign` and fails K-1 [agent] at TF:763 (it receives the design line where the agent line was expected), K-2 [agent] at TF:785 and K-3 at TF:806; row 5 gives the build Reject `rejectDesign` and fails K-1 [build] at TF:763 (the design line where the build line was expected); row 6 gives the design Reject `rejectBuild` and fails K-1 [design] at TF:763 (the build line where the design line was expected) and K-2 [design] at TF:785. Row 7 sends an accepted read with the design Reject (`void fetch('/api/system/extensions').catch(() => undefined);` after its line): the line stays right and the double answers the read, so the line assertions pass and only the count of `fetch` calls sees it: K-1 [design] fails at TF:765 (`expect(asked()).toBe(before)`: it receives 6 where 4 were expected, because the press is made twice), K-2 [design] at TF:786 (6 where 5) and K-4 [design] at TF:823 (5 where 4). The raw logs that name the failing lines are named by the `log` field of each record in `campaign-bf1223.json`.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TF 53 runs | none (baseline) | none | 53 passed (53) | none |
| 1 | `ui/src/components/IntentSurface.tsx` | K-1 [agent], K-2 [agent], K-3 | 3 failed, 50 passed (53) | **K-1**, **K-2**, **K-3** |
| 2 | `ui/src/components/IntentSurface.tsx` | K-1 [build] | 1 failed, 52 passed (53) | **K-1** |
| 3 | `ui/src/components/IntentSurface.tsx` | K-1 [design], K-2 [design] | 2 failed, 51 passed (53) | **K-1**, **K-2** |
| 4 | `ui/src/components/IntentSurface.tsx` | K-1 [agent], K-2 [agent], K-3 | 3 failed, 50 passed (53) | **K-1**, **K-2**, **K-3** |
| 5 | `ui/src/components/IntentSurface.tsx` | K-1 [build] | 1 failed, 52 passed (53) | **K-1** |
| 6 | `ui/src/components/IntentSurface.tsx` | K-1 [design], K-2 [design] | 2 failed, 51 passed (53) | **K-1**, **K-2** |
| 7 | `ui/src/components/IntentSurface.tsx` | K-1 [design], K-2 [design], K-4 [design] | 3 failed, 50 passed (53) | **K-1**, **K-2**, **K-4** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53259784474`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), on the draft pull request #2380 (opened at 06:23:58Z only for this CI run, so that the whole suite does not occupy the shared host) whose head is the batch branch `fix/bf-1222-bf-1223-the-hxi-batch-18-20270102` at `eac16efd56961a70284dc5c71a1bbe83887ef1b8` (its `ui` subtree is `21ec0d5fdffefac19ee182c1543bfb98f29a49bf`; against `origin/main` `73ceb4b3fcaab36e6830073b71b25ac2ae9e1ab5` and its `ui` subtree `5bb4b0948ebbc94b02f51c363ee8e13f5e07a0c2`, five `ui/` paths differ, the production and test paths of the two items). The job ran on GitHub's merge ref of that head into `origin/main` (`edbad08a9310e2c19e774722790cd30a004ac989`, made at 06:23:59Z over `73ceb4b3f`; its tree `6eaccb4092272a40b5833db1514e287b1e2ee03e` is the head's own). **`npm run test` read 634 test files passed and 8,014 tests passed with 1 skipped (8,015 in all) in 480.63 s (Vitest's `Start at` 06:24:55), and `npm run build` ran its type check and the Vite build to the end (`built in 38.41s`): the job's conclusion is success (06:24:03Z to 06:34:02Z).** The base is the previous batch's measured suite on the same base `ui` subtree (`5bb4b0948ebb`, the CI run `53225138154` of pull request #2377 at its head `9ebe6cf3e`: 634 files, 7,992 passed and 1 skipped); this batch adds no test file and 22 runs in two existing files (BF-1222 15 new runs and 1 removed in `PerceptionLivePanel.unconfirmedWrites.bf1201.test.tsx`, so 14 more, and BF-1223 8 new runs in `IntentSurface.cardAnswers.bf1150.test.tsx`), and 634 files and 7,992 + 14 + 8 passed are the measured 634 and 8,014. No test failed. The retained record is `ci-ui-tests-b18.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path.

**The page.** The contract has no browser row (its section 4, "No browser row"): only text in a chat bubble changes, with no element, focus call or request. The contract's search of `ui/e2e` finds `Reject` on 5 lines of `ad1202-bridge-stations.spec.ts`, all about the Bridge (the code review's census found the browser `Reject` on 5 lines, of the Bridge spec), and `Skip`, `Build Agent` and `Approve Build` on none, so no browser spec presses these buttons and none has to be run for this change. The new cases were tested in jsdom only. The contract gives the Captain an optional check: when the chat shows a proposal card that he does not want, press Skip or Reject; the chat adds the new line.

### Review

- **Contract:** three rounds and the round-three brake (a rescope, no fourth round). Each reviewer was a read-only `Diff Reviewer` on `gpt-6.1-sol`, the same reviewer in all three rounds (briefs `review-contract-r1-brief.md`, `review-contract-r2-brief.md` and `review-contract-r3-brief.md` of 12,960, 8,072 and 6,428 bytes; the second and the third say that they are follow-ups of the same task), a different model family from the Architect that drafted and revised the contract. Round 1 (on the draft with the one mechanical edit; eleven findings, three P2, seven P3 and one size finding; NOT READY; `Size findings` 1): all eleven verified by the Architect against the code and adopted as revision 1, in 27 hunks (the bullet "Round 1 and revision 1" above lists them). Round 1 also held, by reading: the defect and its production reach (`rg 'skipSelfMod|rejectBuild|rejectDesign' ui/src` gave 6 lines, all in IS, and `App.tsx:135` is the only production mount found); the new wording as a report of the press in every state of the table (never sent, waiting, taken, refused or unusable answer, another window, a repeated press), with the three lines at 116, 117 and 118 characters, below both truncation thresholds of the `history` path (300 characters in the UI, 200 in the decomposer); the choice of the no-send branch, which leaves F419 and F485 as they are; the tests (its derived expectations: K-1 [agent], [design] and [build] first fail at `expect(lines())` with the old line twice, K-2 at the second `expect(lines())` after Skip or Reject, K-3 at `expect(lines())`, and K-4 passes; 45 + 8 = 53 runs, 6 failed and 47 passed on the base, and 2 + 15 + 16 = 33 runs in Run B: the figures that the host measured afterwards); the mutation table (all seven anchors once; rows 1 to 6 fail the named assertions, row 7's POST failed the write ledger; all rows bounded); the follow-ups (F420's branch covers all three presses and can close after the merge, F419 and F485 stay filed, and no new row was justified: its searches of the lane's dump of #2034, `dump-2034-b17g.txt`, gave `history` 60 lines, a system-and-history expression 8, capability-request spellings 9, `ladder` 1, in F419, and `pending_designs` and `refusal route` 0); and the form of the tracker text (the PROGRESS heading's form, the DECISIONS block unique, ASCII apart from the two `## Era V` anchor lines). It did not verify any execution: no test, mutation campaign, type check, build, browser, server, live-vessel probe or script was started by it, so pass counts, warning totals, visual wrapping and live timing with the ladder on were unmeasured. Round 2 (a delta review of revision 1 by the same reviewer; two findings of the text, N1 (P2) and N2 (P3), both in sentences that revision 1 had added, each of ordinary reach, and neither needing a production change; NOT READY; `Size findings` 0; the report was not saved as a file, and its record is the two findings quoted in `architect-r2-hunks.req.md`): both verified by reading and repaired as revision 2, in 6 hunks (the bullet "Round 2 and revision 2" above). Round 3 (a delta review of revision 2 by the same reviewer; one P3 finding of the text, of ordinary reach, N3; NOT READY; no size finding; the report was not saved as a file, and its record is the finding quoted in `architect-brake-r3.req.md`): repaired under the round-three brake, as revision 3 in 2 hunks, with no fourth round (the bullet "Round 3, the round-three brake and revision 3" above). The reviewers read files, searched and ran read-only commands and arithmetic; no test, type check, build, campaign, browser or server was started by them (round 1's report lists what it did not verify, and the round-2 and round-3 briefs set the same rules). The first failures that the contract's section 4 expects (K-1 and K-3 at `expect(lines())`, K-2 at its second `expect(lines())`, K-4 none) are the assertions at which the red table above failed.
- **Code, round 1:** a fresh read-only `Diff Reviewer` on `gpt-6.1-sol` (agent `75f1cc14-5807-4ef5-a610-fa6b61a666d2`, started at about 05:28Z, 692 s; brief `review-code1-brief.md`, 8,728 bytes; the lane did not keep the verbatim report, and `review-code1-report.txt` is the orchestrator's condensed record of the verdict and of the evidence counts that the reviewer gave), run on the staged diff (index tree `d7450cd5c8cdef1fd8015f812910d926947bd008`, which is the tree of the slice commit: nothing was repaired after it; 2 paths, +120 -4, on HEAD `796631a27`, the contract's commit; its base tree was `D:\ProbOS-worktrees\speech-hxi-aud15`, a clean work tree detached at `911f5fbed00e2d7be9e58b70791d5dfe3de1a741`, with the same `ui` tree; it ran nothing): **READY with no finding, `Size findings: 0`**, nothing to fix before the commit and no new finding to schedule. Its conclusions are by reading, searching and hashing, not by execution. Its brief named the sentence that the round-three brake had repaired without a review of its own (C:135 of the committed prompt, the "Reads" sentence of section 4) as a property to verify, and asked for it to be checked against the code as built. The record keeps, as the reviewer's evidence: the candidate (2 paths, +120 -4, no unstaged path, `git diff --cached --check` clean, and both staged files equal to the oracle's `final` hashes); the handlers (`pressOnly` on 4 lines, one definition and three uses; `skipSelfMod|rejectBuild|rejectDesign` on 6 lines, three definitions and three bindings; each body has one `addChatMessage` call, no request, lock or state-setter call, and one unchanged dependency list); the `history` path (the three lines are 116, 117 and 118 characters, below the UI's 300-character cap at IS:467-478 and the decomposer's 200-character cap at `decomposer.py:391-394`: not cut); the tests (27 declarations and 53 runs, A cases 28, E cases 9, X cases 8 and K cases 8; the base expectations hold: K-1 x3, K-2 x2 and K-3 x1 red, K-4 x2 green; `await start(` at 4 call sites; 13 of 13 imported bindings used; 0 `vi.mock(`; the 7 mutation anchors once each; and 715 original body lines equal to HEAD's, so that the 45 original runs are unchanged); the repaired sentence C:135, which holds under its stated assumption (the first repeat comes 10,000 ms after the first read for a ready answer, an empty one and a first failure, `resourceState.ts:22-27`; the badge's interval is 30,000 ms, `CommercialOverlayBadge.tsx:17, 38`; approval polling subtracts `Date.now()` and re-arms on store updates, `approvalPolling.ts:14-58`; no test timeout is overridden, and Vitest 4.1.12 has a default of 5,000 ms; K's 200 ms drain covers the opening timers; and the counts are sampled before the press and after the wait, so a poll can raise the count and cannot hide an added request); the consumers (`IntentSurface` on 195 matches in 62 files; `<IntentSurface` on 76 lines in 28 files, 27 direct test files and `App.tsx:135`; 2 mounts through App; tests of the proposal fields and events in 3 files; the browser `Reject` on 5 lines, of the Bridge spec; the old phrases on 2 lines, the build queue's fixture and the dispatcher's record); and the suite prediction (7,992 + 8 = 8,000; it did not measure the 634-file base). It ran no test, type check, mutation campaign, act-line count or browser.
- **In all:** three rounds of the contract review and the round-three brake, a contract repaired three times (revisions 1, 2 and 3; revision 3 was not reviewed again, under the brake's decision), after one mechanical edit of the orchestrator's; **`Size findings: 1` in all**: the contract review's round 1 R11 (a wrapper with one caller, `showBuildProposal`), deleted in round 1 by revision 1, and none in round 2, in round 3 or in the code review (`Size findings: 0` in each); and one round of the code review, which found nothing, so the built code was never repaired.
- **Follow-ups** (by reading), as the contract's section 9 words them: **nothing is to be filed**: no new row and no amendment, and nothing for the main lane. **Closed by this change:** row F420 of #2034, to be ticked after the merge (not ticked yet). **Already rows, unchanged, with their recorded class and owner:** F419 (P3, ordinary reach; by reading; size: no): an agent card can start several designs; owner: the next change to the agent card. F485 (P3, ordinary reach; pre-existing; by reading; for the main lane, a decision, with an HXI half; size: no): the chat offers Approve Build although the vessel always refuses it; owner: the main lane, with the HXI lane for the button. Both stay filed and open. **Not filed:** sending the refusal would be the main lane's decision, and the contract does not file it. By reading: the design card needs a new route that drops the proposal from the vessel's `pending_designs` (`src/probos/routers/design.py:48-51`); the agent card's request could be denied, with the capability ladder on, through `POST /api/capability-requests/{id}/decide` while it is pending (`src/probos/routers/chat.py:1035-1056`; `src/probos/routers/capability_requests.py:169-193`), but the background task attempts the approval, and `started` does not establish whether it has committed (`src/probos/routers/chat.py:1587-1603`), and with the ladder off, the default, the card names no request; the build card's approval route gets the file changes from the card itself (CC:87-95) and runs nothing, so a refusal would have nothing to drop there. Row F420 is repaired by this change, and it is ticked on #2034 after the merge. #2034 stays open.
