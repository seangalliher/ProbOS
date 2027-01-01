# BF-1202 -- New Chat from an empty chat goes when the room changes to another crew member

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31

**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01: after round 1 of the contract review (three findings, which the Architect held true against the tree: a request ledger for each new case, the settlement of E-2's held request and queued answer on a failing path, and the focus statements); the production block, the mutation rows and the red table are as first written. Round 2, of the delta, was READY with no finding. After the code review (round 1, one P4 finding, verified by the orchestrator) the comment that TA-1 adds and one sentence of section 4 say that E-2 also gives New Chat a recording presenter.

**Status:** revision 1, after round 2 of the contract review
**Issue:** #2034 (F305). It stays open.
**Depends on:** BF-1119 (what New Chat does when it is cancelled during a creation; merged). It shares no production or test file with BF-1200 (`ProfileChatTab.tsx`) or BF-1201 (two stores and `PerceptionLivePanel.tsx`). All three add entries to `DECISIONS.md` and `PROGRESS.md`.
**Tests:** 3 new runs in 1 existing file. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `310f8d23f934a87a9d6966cbf8f91349e6b20eb9` (read at `0fc581fe4bbf5b85ddd4b6741401815a0dbe2024`). The orchestrator re-anchors on the tree the batch is built on.

## 0. Scope

The Add people button of a crew member's chat that has no thread yet, and the New Chat that it opens. UI only.

**Short names:** **EC** `ui/src/components/profile/EmptyChatAddPeople.tsx`; **NC** `ui/src/components/chats/NewChatModal.tsx`; **PC** `ui/src/components/profile/ProfileChatTab.tsx`; **AP** `ui/src/components/profile/AgentProfilePanel.tsx`; **IL** `ui/src/components/profile/__tests__/innerLayers.focusReturn.ad1308s3a.test.tsx`; **TA** `ui/src/components/profile/__tests__/EmptyChatAddPeople.test.tsx`. Only EC and TA change. **A** and **B** are two crew members whose chats have no thread on this page.

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| EC-1, TA-1 to TA-3 | 3 | 2 fail, 1 passes | 1 to 4 | 629 files, 7,805 passed |

## 1. Problem

He opens A's room, presses Add people, and then opens B's room. A's New Chat stays on top of B's chat.

**Why.** EC keeps the open flag (EC:27) and draws New Chat from it (EC:68-70). Nothing remounts EC when the crew member changes:

| Mount | Key | When the crew member changes |
|---|---|---|
| EC in PC:2862 | none | kept, while neither chat has a thread |
| PC in AP:879 | none | kept, while the Chat tab shows and both are crew |
| AP in `ui/src/App.tsx:140` | none | kept |
| PC in `ui/src/CompactApp.tsx:260` and `ui/src/MobileShell.tsx:268` | none | kept. Without a thread both show Yeo only (`CompactApp.tsx:81-84`; `MobileShell.tsx:60-76`), so A to B does not occur there |

**What he then has in B's room.** New Chat takes its seed once, when it mounts (NC:52).

- It still lists A. A's chip can now be removed, because only the current seed is locked (NC:58, 157). B is not picked.
- Start with nobody added opens A's room again (NC:66-71).
- Start with others added creates a group with A and without B.
- A creation that was running when he changed opens A's group over B's room (NC:90-95).

**Reach.** Ordinary but narrow: New Chat open in a chat without a thread, and then any control outside that chat that opens another crew member's room. By reading; not measured in a browser.

## 2. Solution

**Rule.** An open New Chat belongs to the crew member it was opened for. EC becomes a wrapper that draws its present body with `key={agentId}`. A change of crew member unmounts the body, and New Chat with it. The same id remounts nothing. `CrewAvatarPopout.tsx:76-78` has the same form.

**What happens at the change**

| What was there | Now |
|---|---|
| New Chat is open | it goes, as after Cancel. What was picked in it is gone. Add people in B's room opens a new one, seeded with B |
| a creation is running | its request goes on. If it gives a group, the group is kept and announced to the Conversations list, but not opened: NC takes an unmount for a Cancel (NC:43-48, 86-90) |
| the focus was inside New Chat or on the Add people button | both go, so the focus falls to the page. The chat then tries to focus its message box, if the Conversations list is closed (PC:1965-1970). The try fails while the box is disabled, which it is during a send that is not an open-mic turn (PC:3200), and the end of that send alone does not repeat it. By reading; not measured in a browser. IL:527-530 measures the try that succeeds, in jsdom, for the group header's New Chat |
| the focus was on an element outside EC that stays | the remount does not move it |

Start itself is not cut short: it opens the seed's own room, or a group whose host is the seed (NC:67, 93), so the crew member stays the same.

### Limits

- Going back to A does not bring A's New Chat back.
- If a creation that was running at the change fails, nothing says so, as after a Cancel today.
- The focus is not given back to the Add people button: `useFocusReturnOnClose` does nothing on an unmount (`ui/src/components/ui/overlay.ts:142-164`).

### Rejected

- **`key={agentId}` at the mount in PC.** It works, but BF-1200 changes that file, and each later mount would have to repeat it.
- **A key on PC itself.** It would remount the whole chat, with its microphone, speech and call state.
- **A key on New Chat only.** New Chat would stay open over B's chat, where he did not ask for it.
- **An effect that shuts it.** A's New Chat would be drawn once in B's room first.

## 3. The change

**EC-1.** The SEARCH text occurs once in `ui/src/components/profile/EmptyChatAddPeople.tsx`.

```
<<<<<<< SEARCH
export function EmptyChatAddPeople({ agentId }: EmptyChatAddPeopleProps) {
  const agent = useStore((s) => s.agents.get(agentId));
=======
/** BF-1202 (#2034 F305): an open New Chat belongs to the crew member it was opened for. The chat tab keeps this component
 *  when the crew member changes, so the key unmounts the body, and New Chat with it, which New Chat takes for a Cancel. */
export function EmptyChatAddPeople({ agentId }: EmptyChatAddPeopleProps) {
  return <ParticipantAddPeople key={agentId} agentId={agentId} />;
}

function ParticipantAddPeople({ agentId }: EmptyChatAddPeopleProps) {
  const agent = useStore((s) => s.agents.get(agentId));
>>>>>>> REPLACE
```

The body keeps its hooks, their order and everything it draws.

## 4. Tests

All three blocks are in TA, the component's own file. It has the real store and the real New Chat, with `createThread` doubled and, in E-2 only, a recording destination presenter. Each SEARCH occurs once.

**TA-1.**

```
<<<<<<< SEARCH
// the locked host chip, modal close, clickability, and the HXI no-emoji guard.
=======
// the locked host chip, modal close, clickability, and the HXI no-emoji guard.
// BF-1202 (the last describe): New Chat goes when the room changes to another crew member.
// Only E-2 also gives New Chat a recording DestinationPresenter; the rest of the file doubles only createThread.
>>>>>>> REPLACE
```

**TA-2.**

```
<<<<<<< SEARCH
import { render, screen, fireEvent, cleanup } from '@testing-library/react';
import { useStore } from '../../../store/useStore';
import type { Agent } from '../../../store/types';
=======
import { act, render, screen, fireEvent, cleanup } from '@testing-library/react';
import type { DestinationPresenter } from '../../../navigation/destinations';
import { DestinationPresenterContext } from '../../../navigation/presenterContext';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import type { Agent } from '../../../store/types';
>>>>>>> REPLACE
```

**TA-3.**

```
<<<<<<< SEARCH
    expect(/\p{Extended_Pictographic}/u.test(container.innerHTML)).toBe(false);
  });
});
=======
    expect(/\p{Extended_Pictographic}/u.test(container.innerHTML)).toBe(false);
  });
});

describe('BF-1202: New Chat goes when the room changes to another crew member', () => {
  const aboard = (): Agent[] => [
    mkAgent({ id: 'a1', callsign: 'Vex' }), mkAgent({ id: 'a2', callsign: 'Lume' }), mkAgent({ id: 'a3', callsign: 'Rix' }),
  ];

  /** Opens New Chat in a1's room and adds a3. */
  function openAndAdd(): void {
    fireEvent.click(screen.getByTestId('empty-chat-add-people'));
    fireEvent.click(screen.getAllByTestId('add-participant-row')[1]);
    expect(screen.getByTestId('new-chat-seed-a1'), 'premise: New Chat is open for a1').toBeInTheDocument();
    expect(screen.getByTestId('new-chat-selected-a3'), 'premise: a3 was added').toBeInTheDocument();
  }

  it('E-1 New Chat goes with the crew member it was opened for, and the next one is seeded with the new one', () => {
    seedAgents(aboard());
    const view = render(<EmptyChatAddPeople agentId="a1" />);
    openAndAdd();

    view.rerender(<EmptyChatAddPeople agentId="a2" />);

    expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    fireEvent.click(screen.getByTestId('empty-chat-add-people'));
    expect(screen.getByTestId('new-chat-seed-a2')).toBeInTheDocument();
    expect(screen.queryByTestId('new-chat-seed-a1')).toBeNull();
    expect(screen.queryByTestId('new-chat-selected-a1')).toBeNull();
    expect(screen.queryByTestId('new-chat-selected-a3')).toBeNull();
    expect(mockedCreateThread, 'no creation was sent').not.toHaveBeenCalled();
  });

  it('E-2 a creation that runs when the crew member changes gives its group, and does not open it', async () => {
    let answer = (): void => {}; // does nothing until the creation has started
    const present = vi.fn<DestinationPresenter>(() => 'opened');
    const room = (agentId: string) => (
      <DestinationPresenterContext.Provider value={present}>
        <EmptyChatAddPeople agentId={agentId} />
      </DestinationPresenterContext.Provider>
    );
    seedAgents(aboard());
    try {
      mockedCreateThread.mockImplementationOnce(() => new Promise<AD791aChatThreadView>((resolve) => {
        answer = () => resolve({ id: 'g1', title: 'Vex, Rix', participants: ['a1', 'a3'], created_at: 0, last_active_at: 0 });
      }));
      const view = render(room('a1'));
      openAndAdd();
      fireEvent.click(screen.getByTestId('new-chat-start'));
      expect(mockedCreateThread, 'premise: one creation was sent').toHaveBeenCalledTimes(1);
      expect(screen.getByTestId('new-chat-start'), 'premise: it is running').toHaveTextContent('Creating…');

      view.rerender(room('a2'));
      await act(async () => { answer(); });

      expect(mockedCreateThread.mock.calls, 'the one creation of this case').toStrictEqual([
        [{ title: 'Vex, Rix', participants: ['a1', 'a3'] }],
      ]);
      expect(useStore.getState().chatThreads.has('g1'), 'the group is kept').toBe(true);
      expect(present).not.toHaveBeenCalled();
      expect(screen.queryByTestId('new-chat-modal')).toBeNull();
    } finally {
      // Also when an assertion failed: no queued answer is left for a later case, and a started creation ends here.
      mockedCreateThread.mockReset();
      await act(async () => { answer(); });
    }
  });

  it('E-3 New Chat stays, with what was added, when the same crew member is drawn again and the roster is read again', () => {
    seedAgents(aboard());
    const view = render(<EmptyChatAddPeople agentId="a1" />);
    openAndAdd();
    const newChat = screen.getByTestId('new-chat-modal');

    view.rerender(<EmptyChatAddPeople agentId="a1" />);
    act(() => { seedAgents(aboard()); });

    expect(screen.getByTestId('new-chat-modal')).toBe(newChat);
    expect(screen.getByTestId('new-chat-seed-a1')).toBeInTheDocument();
    expect(screen.getByTestId('new-chat-selected-a3')).toBeInTheDocument();
    expect(mockedCreateThread, 'no creation was sent').not.toHaveBeenCalled();
  });
});
>>>>>>> REPLACE
```

| Case | On the base: the first failing assertion |
|---|---|
| E-1 | `new-chat-modal` is still there after the change |
| E-2 | `present` was called, with a1's group |
| E-3 | none: it passes on the base and guards today's behaviour |

- **Requests and timers.** The files that the cases render (EC, NC, `AddParticipantPopover.tsx`, `AgentAvatarBadge.tsx`, `Button.tsx`, `overlay.ts`) start no timer and send no request of their own. `createThread` is the one request, and it is doubled. Each new case checks its calls at the end, and any other call fails it:

  | Case | Calls of `createThread` |
  |---|---|
  | E-1, E-3 | none |
  | E-2 | exactly one, with `{ title: 'Vex, Rix', participants: ['a1', 'a3'] }` (NC:74-78: the seed first, then in the order picked), checked after the answer has been handled |

- **A failing path leaves nothing behind.** E-2's `finally` resets the double with `mockReset`, which also drops an answer that was queued and not used, and then releases a creation that has started, inside `act`. E-1 and E-3 queue no answer and hold no request. The shared teardown does not change: its `vi.clearAllMocks()` empties the calls between cases but not a queued answer, and only E-2 queues one.
- **The 8 existing cases** never call `createThread`, and one of them asserts that. They are not affected.
- **Focus.** New Chat's filter field takes the focus when it mounts (`AddParticipantPopover.tsx:76-78`). No new case asserts the focus. The shared `cleanup` unmounts everything.
- **Why no case renders PC.** The key holds whatever the parent does. What PC adds is that it passes the crew member on screen, and PC:2862 is that line.

**No browser row.** The change is a remount, which jsdom shows. No layout changes, and the focus rule above is PC's own and does not change.

## 5. Enumeration

**The class:** a picker or modal that keeps its own open flag or seed inside a component that survives a change of crew member.

**Search:** `useState[<(]` over the files of `ui/src/components/profile` outside `__tests__`: 137 lines in 27 files. I also read `<NewChatModal` (5 production mounts) and the children of PC and AP that live in other folders.

| Where | Verdict |
|---|---|
| EC:27, 68-70 | **the defect**, repaired here |
| `GroupChatHeader.tsx:37-47` (add picker, New Chat, title) | none: keyed by its thread (PC:2847) |
| PC:583, 594 (the screen and mic menus) | none: both are shut when the crew member changes (PC:775-790) |
| `CallMenu.tsx:67` | the flag survives, but it holds no seed: its items start a call with the crew member on screen, and a pointer press outside shuts it (`:71-84`). No row |
| `CrewAvatarPopout.tsx:76-78` (editor, revision note) | none: keyed by crew member. The window stays open by design (AP:161) |
| `ProfileWorkTab.tsx:67-80` (the two create forms) | none: kept by crew member in the store |
| `ProfileWorkTab.tsx:84-85, 304` (the managed steps) | none: drawn only inside the card of its own work item |
| `ProfileInfoTab`, `ProfileMemoryTab`, `ProfileLessonsTab` | none: keyed by crew member (AP:890, 893, 898) |
| `ProfileHealthTab.tsx:23-31`; AP:400-415 (the room link) | none: each is tied to its crew member or room |
| `WorkspaceFilesRail.tsx:206` (the start dialog) | none: shut when the thread changes (`:266-281`) |
| `CompactApp.tsx:290`, `MobileShell.tsx:279`, `ui/src/components/chats/ChatsPanel.tsx:840` (New Chat) | none: no seed, and not inside a crew room |

Two states of another class came up: text of one crew member that shows under another (section 9).

## 6. Mutation table

4 rows, all in EC. The `old` occurs once in the final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | EC | `<ParticipantAddPeople key={agentId} agentId={agentId} />` | `<ParticipantAddPeople agentId={agentId} />` | E-1, E-2 |
| 2 | EC | `<ParticipantAddPeople key={agentId} agentId={agentId} />` | `<ParticipantAddPeople key="room" agentId={agentId} />` | E-1, E-2 |
| 3 | EC | `<ParticipantAddPeople key={agentId} agentId={agentId} />` | `<ParticipantAddPeople key={Math.random()} agentId={agentId} />` | E-3 |
| 4 | EC | `<ParticipantAddPeople key={agentId} agentId={agentId} />` | `<ParticipantAddPeople key={agentId} agentId="" />` | E-1, E-2, E-3 |

- **Row 1** is the base's behaviour. **Row 2** is a key that does not change. **Row 3** is a key that changes at each drawing. **Row 4** passes no crew member; an empty text, because leaving the prop out is a type error.
- **Bounded.** Every row runs TA only. No effect depends on the key, and nothing below the wrapper makes the wrapper draw again, so row 3 remounts once for each `rerender` of a case.

The campaign runs once, on the reviewed tree. Its baseline is TA (11 runs). Record the base tree and the sha256 of EC and TA.

## 7. Milestones

One Builder delegation, about 6 tool calls; stop and report at 12. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in EC, NC or TA since the tree in the header goes to the Architect. PC:2862 must still pass `agentId`. Repeat the searches of Absence Verified.
2. **Applies all blocks** in a scratch tree, records the sha256 of EC and TA, and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of TA (8 expected), of Run B and of the whole suite.

| Run | Files |
|---|---|
| A (1) | TA |
| B (5) | IL, `AgentProfilePanel.escape.ad1308s2`, `NewChatModal.presenter.ad1308s3b`, `ui/src/__tests__/ProfileChatTab.test.tsx`, `singleEntry.guard.ad1308` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. TA is expected to read 0 on the candidate. More than 0 there, or a rise in a file of Run B, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 to TA-3 on the base; Run A | 11 run, 2 fail and 9 pass, each fail at the assertion of section 4, no hang |
| M2 | EC-1; Runs A and B | A 11 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 4 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The button, its look, and that only a crew member has it.
- New Chat itself: its locked seed, its Start, its request, its Cancel and its words.
- The focus going back to the button when he shuts New Chat himself (IL:333-347).
- PC, AP, the group header and the two smaller shells. The vessel.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F305 on #2034.

**New rows for #2034,** after a duplicate search. Both are pre-existing and by reading.

1. **The Service tab shows the previous crew member's instructions until the new ones are read** (P3, ordinary reach: the Service tab open, then another crew member; size: small).
   - `ui/src/components/profile/ProfileServiceTab.tsx:64-74`: the answer is kept without the crew member it is for, and the tab has no key (AP:891; `:212`). If the earlier read answers last, the wrong instructions and model tier stay.
   - Cure: keep the answer with its crew member, as the tool access above it does (`:170-172`).
   - Search terms: `InstructionsSection`, `Instructions unavailable`, `standing-order tiers`.
2. **The Work tab's ownership error stays when the crew member changes** (P4, ordinary reach: a work action whose ownership read failed, then another crew member; size: small).
   - `ui/src/components/profile/ProfileWorkTab.tsx:86, 185, 198, 328`: one text for the tab, emptied only by the next action. It names no work item, so it reads as the new crew member's.
   - Search terms: `ownershipError`, `Step ownership could not be determined`, `profile-work-ownership-error`.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. A change of `agentId` unmounts the open New Chat; the same `agentId` remounts nothing.
2. A group whose creation ends after the change is in the store and announced, and is not opened.
3. Start is never cut short by the key.
4. E-1 and E-2 fail on the base at the assertion of section 4, and E-3 passes there. Each new case makes exactly the creation calls that section 4 lists. No case leaves a request, a queued answer or a timer behind, also when an assertion fails.
5. Section 5 names every picker of the class that its searches find, and each verdict is right.
6. The files compile under `strict`, and the `old` of section 6 occurs once in the final file.
7. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1202, claimed on #2173 (`8264780183`). The Architect found no commit message with it in all refs on 2026-12-31, and in this tree only the three prompts of the batch before, which name the claimed range. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1202 -- New Chat from an empty chat goes when the room changes to another crew member (<date>, #2034 F305)
- **The rule.** A New Chat that was opened with Add people belongs to the crew member it was opened for. When the room changes to another crew member it goes, as after a Cancel, and the next one is seeded with the crew member on screen.
- **How.** The component draws its body with the crew member's id as its key, the form that the avatar window has. The rule stands in the component, so each place that mounts it has it.
- **What it prevents.** The open New Chat stayed over the new room with the first crew member still picked, so that Start made the group for the wrong room, and a group whose creation ended after the change was opened over the new room.
- **What it does not cover.** Going back to the first crew member does not bring the New Chat back. A group whose creation was running at the change is kept but not opened, and if that creation fails, nothing says so, as after a Cancel.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1202 (<date>), #2034 -- New Chat from an empty chat goes when the room changes to another crew member.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: the two rows of section 9.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: New Chat from an empty chat goes when the room changes to another crew member`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1202: New Chat from an empty chat goes when the room changes to another crew member (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1202 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - New Chat, opened with Add people in a crew member's empty chat, stayed on screen when the room changed to another crew member whose chat is empty too. It still had the first crew member picked, so Start made the group for the wrong room.
  - Now it goes with the crew member it was opened for. Add people in the new room opens one for the crew member on screen.
  - A group that was being created at that moment is kept, but it is not opened. If that creation fails, nothing says so, as after Cancel.
  - No request changes.
  - The change was tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite on the candidate: **629** files, **7,805** passed, 1 skipped with this change alone. If the measured base differs from 629 files and 7,802 passed, add 3 passed and no file to it.

**The Captain (optional):** open a crew member with an empty chat, press Add people, then open another crew member with an empty chat. New Chat is gone. Without a press of Start chat, no group is created.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 4 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: the keyed wrapper of `CrewAvatarPopout.tsx:76-78`, and NC's rule that an unmount is a Cancel.

**External.** None searched: this is one key in our own form.

**Blind spots that the row does not name**

- No creation has to be running: the picked first crew member is enough (section 1).
- A creation that fails after the change is silent (Limits).

## 15. Verified Against Codebase (2026-12-31, tree `0fc581fe4`)

| Claim | Line |
|---|---|
| the open flag, the focus return, the crew check, the button and New Chat | EC:27, 29-30, 33, 38-64, 68-70 |
| New Chat's seed, lock, Start, Cancel during a creation and announcement | NC:52, 58, 62-96, 157 |
| the unmount mark is set back at each mount | NC:43-48 |
| the mounts and their missing keys | PC:2862; AP:872-879; `App.tsx:140`; `CompactApp.tsx:260`; `MobileShell.tsx:268` |
| opening another crew member's room sets the new id directly, without an empty state between | `ui/src/store/useStore.ts:2118-2125`; `ui/src/navigation/destinations.ts:59-62` |
| which thread a chat has | `ui/src/components/profile/profileThreadResolution.ts:12-19`; PC:470-471 |
| New Chat covers the chat tab only | NC:104-105; PC:2797 |
| at a change of crew member the chat tries to focus the message box, if the focus is on the page and the Conversations list is closed; the effect does not depend on `sending` | PC:1965-1970 |
| the message box is disabled during a send that is not an open-mic turn | PC:3200 |
| the Add people button is inside the keyed body | EC:38-64 |
| what New Chat passes to `createThread` | NC:74-78; `ui/src/components/sidebar/threadApi.ts:530` |
| `mockClear` keeps the queued answers of a double; `mockReset` drops them and gives a bare `vi.fn()` its default back | `ui/node_modules/@vitest/spy/dist/index.js:142-157` |
| the focus return runs in an effect body keyed on the flag, never on an unmount | `overlay.ts:145-164` |
| the presenter's context and type | `ui/src/navigation/presenterContext.ts:6-10`; `destinations.ts:31-35` |
| the existing case of a cancelled creation | `NewChatModal.presenter.ad1308s3b.test.tsx:189-222` |
| the existing displacement case of two rooms with threads | IL:509-535 |
| `strict`; the tests are type-checked; jest-dom is loaded for every test | `ui/tsconfig.json:14, 21`; `ui/src/test/setup.ts:1` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| one production mount of EC | `EmptyChatAddPeople` over `ui/src` and `ui/e2e` | production: EC, and PC:86 and 2862; the rest are tests and comments |
| no test reads EC as text, except the guard that reads every production source | `EmptyChatAddPeople` as above; then the raw imports of the guard tests | no raw import of EC; `singleEntry.guard.ad1308.test.ts:9-12` reads all, for three names that EC does not hold |
| no timer and no request in the files that the cases render | `setTimeout\|setInterval\|requestAnimationFrame\|fetch\(` (`\|` stands for the bar) in the six files of section 4 | 0 |
| the new name is free | `ParticipantAddPeople` over `ui` | 0 |
| the number is free | `BF-1202\|bf1202` over the tree; `git log --all --grep=BF-1202` | the prompts of BF-1197, BF-1198 and BF-1199 only; 0 |
| the anchors of the two trackers occur once | `^## Era V ` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines and the mutation killers are by reading.

## Build notes

Built on 2027-01-01 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f217` on the branch `fix/bf-1202-new-chat-from-an-empty-chat-goes-when-the-room-changes-to-another-crew-member-20270101`, cut from `a5dc1899af53fa2c72c1d2b256805e20362d123a` (batch 11's gated head when this contract was written; its `ui` tree is `310f8d23f934a87a9d6966cbf8f91349e6b20eb9`, which batch 11's pull request #2363 carried into `origin/main` as the merge commit `e8ec28d6a4c4e70b482e449375176a437113b064` at 02:33:44Z), and merged, with the other items of batch 12 (BF-1200, BF-1201 and BF-1202), into the batch branch `fix/bf-1200-bf-1201-bf-1202-the-hxi-batch-12-20270101`, cut from `dfe04a474c45f8917554187489451e835612c874` (`origin/main` after the main lane's pull request #2365, merged on 2027-01-01 at 04:06:23Z; that pull request changed no `ui/` path, so the `ui` tree of `dfe04a474` is `310f8d23f934a87a9d6966cbf8f91349e6b20eb9`, the same as the slices' own base) by three merge commits (`9d46e19d5` for BF-1200, `7bb7c70a3` for BF-1201 and `2667f42c7` for BF-1202; the batch's `ui` tree is `a97e4fa6bd6ea952453718ef17b0cac5292dd5c3`, which differs from `310f8d23f934` only by the 8 `ui/` paths of the three items; no merge conflict arose). One change for #2034 (F305): **BF-1202**: New Chat from an empty chat goes when the room changes to another crew member. UI and documents only; no new AD number. The number BF-1202 was claimed on #2173 (`8264780183`, 2026-12-31 20:32:43Z, which names the range BF-1197 to BF-1202), and the main lane confirmed the range (`8266209958` at 21:46:50Z: "BF-1197 to BF-1202 are yours (I used none)"). The orchestrator enumerated the BF numbers twice on 2027-01-01 (`enum_bf_numbers.py <tree> --floor 1184` at 02:50Z, record `bf-enum-b13-0251z.txt`, and `--floor 1195` at 04:19Z over the batch tree, after the slice commits, record `bf-enum-b12-0420z.txt`, both in the lane's files): the git subjects of all refs and the prompt files of every work tree name BF-1200 to BF-1202 only through this batch's own commits and contract files (the highest in each is BF-1202); no issue title names a number above BF-1158 and no row of the roadmap's Bug Tracker one above BF-927; and 15 notes of #2173 name these three numbers (listed with `gh api repos/seangalliher/ProbOS/issues/2173/comments --paginate` and a filter for `BF-120[0-2]`: from the range claim `8264780183` of 2026-12-31 20:32:43Z to `8271500896` of 2027-01-01 02:51:07Z), among them the main lane's confirmation `8266209958`; the highest number named in the notes is BF-1210, the main lane's. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's records.

### What was built

- **The contract** `prompts/bf-1202-new-chat-from-an-empty-chat-goes-when-the-room-changes-to-another-crew-member.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-31 and revised once by the Architect on 2027-01-01, after round 1 of the contract review: three findings, which the Architect held true against the tree (a request ledger for each new case; the settlement of E-2's held request and queued answer on a failing path; and the focus statements); the production block, the mutation rows and the red table are as first written. Round 2, a review of the delta by the same reviewer, was READY with no finding. The contract was committed before the code, as `78779cb59670f8bbf5b8085b5f008531420c2630` at 01:42:14Z. After the code review (round 1, one P4 finding, verified by the orchestrator) the comment that TA-1 adds and one sentence of section 4 say that E-2 also gives New Chat a recording presenter (the repair commit `acea6a48bb35ee565600b8872d19afa1f3d124ec` at 02:22:07Z). The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1202: New Chat from an empty chat goes when the room changes to another crew member.** In a crew member's chat that has no thread yet, the Add people button opens New Chat (`ui/src/components/profile/EmptyChatAddPeople.tsx`, EC). Nothing remounted EC when the crew member changed: its mount in `ProfileChatTab.tsx` has no key, and neither has `ProfileChatTab` in `AgentProfilePanel.tsx` or the panel in `App.tsx`. So an open New Chat of crew member A stayed on top of B's chat. It still listed A (New Chat takes its seed once, when it mounts), A's chip could be removed, and B was not picked; Start with nobody added opened A's room again, Start with others added created a group with A and without B, and a creation that was running when he changed opened A's group over B's room. Now EC is a wrapper that draws its former body, renamed `ParticipantAddPeople`, with `key={agentId}`: a change of crew member unmounts the body and New Chat with it, which New Chat takes for a Cancel, and the same id remounts nothing. A creation that is running goes on; if it gives a group, the group is kept and announced to the Conversations list, but not opened. Reach: ordinary but narrow (New Chat open in a chat without a thread, and then any control outside that chat that opens another crew member's room); by reading; not measured in a browser. Limits, as the contract states them: going back to A does not bring A's New Chat back; if a creation that was running at the change fails, nothing says so, as after a Cancel today; the focus is not given back to the Add people button (`useFocusReturnOnClose` does nothing on an unmount), and when the focus was inside New Chat or on that button it falls to the page, from where the chat tries to focus its message box if the Conversations list is closed (by reading; not measured in a browser).
- **The files.** Production (1): `EmptyChatAddPeople.tsx` (73 to 79 lines, +6; EC-1). Tests: 1 existing file changed, `ui/src/components/profile/__tests__/EmptyChatAddPeople.test.tsx` (TA, 118 to 202 lines, +86 and -2, the two import lines that it widens; TA-1 to TA-3): 3 new runs (E-1 to E-3) in a new describe at the end of the file, 11 runs in the file; no existing case changes and none is retired. Two paths in all, 92 insertions and 2 deletions (the commit `aee73fe67` at 04:18:04Z). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied EC-1 and TA-1 to TA-3 by hash, and, after the code review, a second call of the same kind put the one comment line of the repair in the test file. The orchestrator compared the hashes itself, on the work tree and again after the commit: EC `F008AFD7002CFBDB6848C6CCE5369F5C045F20FB481CC4CC41E4A7B99B8F17A9` (the base's is `235C376DE783D24659D904C2CEB3B228C5675393882220DF523383470E543BE8`) and TA `DCF6B6BE0B40EFF08877639DAA05983454A88769FD47E41A72224F46CA8560C1` (the base's is `1597AB8624BD2B3233F7FABCF6B518EC723F00807C3FB4807ABE5122DB5C3EF6`). The block checker read the committed contract CLEAN.
- **Not changed,** as the contract's section 8 lists: the button, its look, and that only a crew member has it; New Chat itself (its locked seed, its Start, its request, its Cancel and its words); that the focus goes back to the button when he shuts New Chat himself; `ProfileChatTab.tsx`, `AgentProfilePanel.tsx`, the group header and the two smaller shells; and the vessel.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA, `EmptyChatAddPeople.test.tsx` (11 runs: the 8 that the file held and E-1 to E-3); **B** = the five files of the contract's section 7 (`src/__tests__/ProfileChatTab.test.tsx`, `src/components/chats/__tests__/NewChatModal.presenter.ad1308s3b.test.tsx`, `src/components/profile/__tests__/AgentProfilePanel.escape.ad1308s2.test.tsx`, `src/components/profile/__tests__/innerLayers.focusReturn.ad1308s3a.test.tsx` and `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`): 50 runs. **The base** is the tree of `a5dc1899a` (a clean tree, `D:\ProbOS-worktrees\speech-hxi-base12`, whose `ui` tree `310f8d23f934` equals the contract commit's; the candidate's TA was copied over its tracked file for the red table, and restored by `git checkout` afterwards). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record) and, for `npx tsc -b`, the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1202` of the lane's files; the raw logs are in `C:\Users\seang\AppData\Local\Temp\hxi-capped\`, copied to `capped-b12` of the lane's files). **The figures below are from runs on the final files:** EC and TA equal the oracle's `final` by sha256 (checked by the campaign before its first row and after its last, at 03:51Z and 03:52Z, and again by the orchestrator before the commit), and nothing touched the work tree between those checks and the runs. Earlier runs of the same steps read the same but were made before the last change of TA (the comment repair, 02:23Z) and are not the figures: a type check at 02:15Z (exit 0), a red table and a Run A at 02:15Z (2 failed and 9 passed on the base, 11 passed on the candidate) and a Run B (50 runs, both trees, 02:16Z and 02:17Z); they stay in the same folder (`run-tsc.0215z.txt`, `run-baseB.0216z.txt`, `run-candB.0217z.txt` and the first entries of `run-redA.txt` and `run-candA.txt`). Each run of the figures was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (04:02:06Z) | exit 0 (20.4 s, peak 1,391 MB) |
| The red table (TA over the base's code, 03:51:12Z) | **A: 11 runs, 2 failed and 9 passed**, exit 1 (3.5 s, peak 361 MB), with no hang and no `not wrapped in act` line; E-1 fails at its first assertion, that no New Chat stays on screen (`expected <div ...>...</div> to be null`, abridged), and E-2 at its assertion that the destination presenter was not called (`expected "vi.fn()" to not be called at all, but actually been called 1 times`); the 9 that pass on the base are the 8 cases that the file held and E-3, the control |
| Green on the candidate (03:51:26Z) | **A 11 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (4.6 s, peak 350 MB) |
| B on the base (04:02:38Z) | **50 passed** (5 files; 25.1 s, peak 500 MB), 6 `stderr |` headers and 5 `not wrapped in act` lines in 2 files (`NewChatModal.presenter.ad1308s3b.test.tsx` 3 and `AgentProfilePanel.escape.ad1308s2.test.tsx` 2) |
| B on the candidate (04:03:17Z) | **50 passed** (5 files; 24.7 s, peak 494 MB), each file's passed, failed and skipped counts equal to the base's, the same 6 headers and the same 5 act lines in the same 2 files |

### Campaign of record

The mutation campaign is the 4 rows of the contract's section 6 over a baseline of 11 runs (TA; every row runs that one file). It runs one process at a time through the guarded wrapper (one worker, a memory cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f217`, at the contract's repair commit `acea6a48b` with the candidate's two files staged; the files equal the oracle, hash-checked first and restored by hash after every row), each row a one-line `old` to `new` change of EC that the cases its cell names are to kill. **It ran once, as 5 runs (the baseline and 4 rows) from 03:51:59Z to 03:52:40Z (the campaign's start and exit stamps in the chain's log): the baseline passed 11 of 11, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 368 to 416 MB, 3.2 to 3.5 s each).** The record is `campaign-bf1202.json` in the lane's files (the runner's log is `campaign-run.log`). Row 1 takes the key away and row 2 gives the body a constant key (`"room"`): both fail E-1 and E-2, and neither fails E-3; row 3 gives it a key that changes at every render (`Math.random()`): it fails E-3, the case that says that New Chat stays, with what was added, when the same crew member is drawn again; row 4 gives the body an empty crew member: it fails E-1, E-2 and E-3 and also five cases that the file held (8 failed and 3 passed of 11).

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 11 runs | none (baseline) | none | 11 passed (11) | none |
| 1 | `ui/src/components/profile/EmptyChatAddPeople.tsx` | E-1, E-2 | 2 failed, 9 passed (11) | **E-1**, **E-2** |
| 2 | `ui/src/components/profile/EmptyChatAddPeople.tsx` | E-1, E-2 | 2 failed, 9 passed (11) | **E-1**, **E-2** |
| 3 | `ui/src/components/profile/EmptyChatAddPeople.tsx` | E-3 | 1 failed, 10 passed (11) | **E-3** |
| 4 | `ui/src/components/profile/EmptyChatAddPeople.tsx` | E-1, E-2, E-3 | 8 failed, 3 passed (11) | **E-1**, **E-2**, **E-3**, and five cases that the file held: the three `AD-937:` cases, `renders the add-people affordance for a crew agent` and `the button is clickable (not disabled)` |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53087573680`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), on the draft pull request #2366 (opened at 04:19:23Z only for this CI run, so that the whole suite does not occupy the shared host) whose head is the batch branch `fix/bf-1200-bf-1201-bf-1202-the-hxi-batch-12-20270101` at `2667f42c70b35d7bdecbb087de4d9fcfdfab7014` (its `ui` subtree is `a97e4fa6bd6ea952453718ef17b0cac5292dd5c3`; against `origin/main` `dfe04a474c45f8917554187489451e835612c874` and its `ui` subtree `310f8d23f934a87a9d6966cbf8f91349e6b20eb9`, eight `ui/` paths differ, the eight production and test paths of the three items). The job ran on GitHub's merge ref of that head into `origin/main` (`34347741336547cd45d53f4a696a61a2831e940f`, made at 04:19Z over `dfe04a474`). **`npm run test` read 631 test files passed and 7,837 tests passed with 1 skipped (7,838 in all) in 483.60 s (Vitest's `Start at` 04:20:16), and `npm run build` ran its type check and the Vite build to the end (`built in 39.54s`): the job's conclusion is success (04:19:28Z to 04:29:24Z).** The base is the previous batch's measured suite on the same `ui` subtree (`310f8d23f934`, the CI run of pull request #2363: 629 files, 7,802 passed and 1 skipped); this batch adds 35 runs (BF-1200 13 runs and BF-1201 19 runs, each in a new file, and BF-1202 3 runs in an existing file) and 2 files, and 631 files and 7,802 + 35 passed are the measured 631 and 7,837. No test failed. The retained record is `ci-ui-tests-b12-draft.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path, so the `ui` tree is still this branch's; the final head's CI runs the whole UI suite again on its merge ref.

**The page.** None: the contract gives no browser row, because the change adds a key to a wrapper and the question it answers (whether New Chat is still drawn after the crew member changes) is a matter of what React mounts, which jsdom shows with the real modal; the repair adds no layout, network or timer mechanism. The change was tested in jsdom only; where the focus falls after the change was not measured in a browser.

### Review

- **Contract:** round 1 (three findings, all held true and adopted as revision 1) and round 2 (a delta review by the same reviewer) READY with no finding; the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 5,612 bytes), run on the staged diff (index tree `e7d8aed658bdacfaa3e2e70b08f25874b0f8bed6`; no test, build, browser or server was started by it): **NOT READY, one P4, `Size findings` 0.** The finding, verified by the orchestrator: the header of `EmptyChatAddPeople.test.tsx` (its line 3) says that the file "mocks only `threadApi.createThread`", and the contract's section 4 repeated "only `createThread` doubled", but E-2 also replaces the destination presenter with a recording `vi.fn(() => 'opened')`; E-2 observes calls to it and does not exercise real navigation, which the descriptions overstated. It held the other six properties by reading: the key on the stateful body with its hooks in place and the identity kept for the same id; the group that a creation gives after the change being stored and announced but not opened (`NewChatModal.tsx:78-90`); Start never cut short by the key; the request ledger of each new case and the settlement of E-2's held creation in a `finally`; section 5's enumeration, which it repeated (137 matching lines in 27 files, 5 production mounts of the modal, and 27 matches of `EmptyChatAddPeople` in 8 files with one production JSX mount); and the route from `CrewRosterPanel.tsx:249` through `openAgentProfile` and `AgentProfilePanel.tsx:879` to `ProfileChatTab.tsx:2862`. It read Vitest 4.1.12's spy implementation (`mockReset` clears calls and queued implementations, `clearAllMocks` only the calls), and a search for timers and `fetch` across the changed files and the render path gave 0 matches.
- **Repair and code, round 2:** the orchestrator repaired the finding with one comment line in the test file and one sentence of the contract (a separate contract commit, `acea6a48b`), and sent the delta to the same reviewer (brief `review-code2-brief.md`, 4,295 bytes): **READY with no finding, `Size findings` 0.** It found `DestinationPresenterContext` 3 times in TA (the import and E-2's two provider tags), `vi.fn<DestinationPresenter>` once, 1 `vi.mock`, 2 `vi.fn` calls and 0 `vi.spyOn`, so that the doubles are exactly the creation and E-2's presenter; it compared the two oracles and found that removing the added comment line restores round 1's file byte for byte, that the new oracle equals the work tree and the staged file, and that the repair commit touches only the contract; and it noted that the predicted failing assertions of the red table shift by a line (143 to 144, 178 to 179) and that the contract and the review brief name assertions, not line numbers.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates): the two rows of the contract's section 9: the Service tab shows the previous crew member's instructions until the new ones are read (`ProfileServiceTab.tsx:64-74` keeps the answer without the crew member it is for, and the tab has no key; P3, ordinary reach: the Service tab open, then another crew member), and the Work tab's ownership error stays when the crew member changes (`ProfileWorkTab.tsx:86, 185, 198 and 328`: one text for the tab, emptied only by the next action, which names no work item; P4). Row F305 is repaired by this change. #2034 stays open.
