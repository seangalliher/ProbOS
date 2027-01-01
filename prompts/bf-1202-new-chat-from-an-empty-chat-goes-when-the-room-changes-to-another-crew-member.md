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
