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
