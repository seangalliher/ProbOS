# BF-1240 -- Leaving a chat's title unchanged does not lock its name

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-02

**Status:** revision 1, after contract review round 1
**Issue:** #2034. It stays open.
**Closed by this change, after the merge:** F526
**Depends on:** BF-1219 (merged) and batch 18 (the tree only, no behaviour)
**Tests:** 7 new runs in 1 existing file. One existing case, N-7, changes: it pinned the defect.
**Tree of every anchor:** `HEAD:ui` = `21ec0d5fdffefac19ee182c1543bfb98f29a49bf` (read at `e22446c53b4e0fe83eacde0d848304b9df457c9f`). Blobs: GH `cd97f13b5492bab195738b3c3aecf0dff71e8889`, TW `c70c1662b5fcb48d89a9b3b71195483e682861b3`. The orchestrator re-anchors on the tree the batch is built on.

## 0. Scope

The title editor in the header of a chat. UI only.

**Short names:** **GH** `ui/src/components/profile/GroupChatHeader.tsx`; **TW** `ui/src/components/profile/__tests__/GroupChatHeader.otherWrites.bf1219.test.tsx`. Read only: **PC** `ui/src/components/profile/ProfileChatTab.tsx`; **CF** `ui/src/components/chats/chatFilters.ts`.

**"The name on screen"** is what `chatDisplayName` gives (CF:95-103): a locked title that holds text, as it is. Otherwise the nonempty callsigns that the page has for the chat's crew; if there are none, the trimmed stored title, then `Chat`.

**Other changes.** `git diff --stat 911f5fbed HEAD -- ui` lists five files for batch 18. GH and TW are not among them. BF-1221 changes `ThreadSidebar.tsx`, and BF-1241 `SettingsPanel.tsx` and `SettingsTopBar.tsx`. Every change edits the trackers.

| Blocks | New runs | TW on the base's code | Mutation rows | Whole suite, this change alone on the read tree |
|---|---|---|---|---|
| GH-1 to GH-5, TW-1 to TW-5 | 7 | 6 fail, 26 pass | 1 to 8 | 634 files, 8,021 passed, 1 skipped (predicted) |

## 1. Problem

The editor starts with the name on screen (GH:104-107). `commitTitle` sends the trimmed text as the locked title unless it is empty or equals the **stored** title (GH:126-134). So when the trimmed name on screen is not the stored title and he opens the title, changes nothing and presses Enter or clicks elsewhere, that name is sent.

- **The effect.** Once the vessel has stored it (`src/probos/threads/__init__.py:461-477`), the name no longer follows the crew, and the title that was stored before is gone.
- **The reverse** is row 2 of section 2's table.

**Two examples,** by reading:

- **A 1:1 chat that the vessel named from his first message.** With one participant, no earlier message, no lock and a useful, different suggestion, the vessel can store a title made from the text (`src/probos/threads/__init__.py:1042-1072`). The header shows the callsign if the page has it. An expanded sidebar row of the chat, where one is drawn, shows the stored title (`ui/src/components/sidebar/ThreadSidebar.tsx:294`).
- **A chat to which a member was added.** That changes the participants and not the title (`src/probos/threads/__init__.py:677-684`).

**Reach.** Ordinary, by reading, not measured in a browser. PC draws GH for a chat that has a thread (PC:2893). PC is mounted in the crew panel (`AgentProfilePanel.tsx:879`), in Compact (`CompactApp.tsx:277`) and in Mobile (`MobileShell.tsx:268`).

## 2. Solution

"Unchanged" means unchanged from what the editor showed when it opened. Opening puts that name into the state `editing`, and a commit or Escape sets it back to `null`. `commitTitle` compares with it.

**What happens.** In each row he does nothing that the row does not say, the chat stays in the store, and a name has text and no spaces around it unless the row says so.

| Case | Base | After |
|---|---|---|
| 1. The name on screen differs from the stored title. He opens the title and leaves it unchanged (Enter, or a click elsewhere) | sends the name on screen as the locked title | sends nothing |
| 2. The editor opened with another name, and he types the stored title | sends nothing | sends it as the locked title |
| 3. He opens a locked title and leaves it unchanged | sends nothing; if it was stored with spaces around it, sends it without them | sends nothing |
| 4. While the editor is open, a locked title is replaced in the store by one set elsewhere. He leaves the editor unchanged | sends the old title back | sends nothing |
| 5. A rename failed and its note shows. He opens the title again and leaves it unchanged, in a chat as in row 1 | sends the name on screen, which clears the note | sends nothing, which clears no note |
| 6. He types a name that is neither of the two | sends it | the same |

**Row 4, for example:** he renamed the chat in another window. An answer can bring that title here: the reply in a 1:1 chat (`src/probos/routers/agents.py:4076`; PC:2447-2475), or the answer to another write of the header (GH:113, 179).

**Decisions**

- **Row 2 is a real rename.** He typed a name that the editor did not open with. The cost: one request where the base sent none. If the vessel confirms it, the name is locked.
- **The starting name lives in `editing`.** Only opening the editor sets it, and while it is set the title that opens the editor is not drawn. It survives a moment in which the store lacks the chat, as the flag of the base does.
- **Enter, then the blur.** By reading (React DOM 19.2.4), React handles no event while it removes the field (`react-dom-client.development.js:13790, 13861, 18079, 23582`), so Enter commits once, as on the base.
- **Spaces around either name do not count.** The text that he types is trimmed already. The vessel stores a title as it comes.

### Limits

- A chat whose name was already locked this way stays locked (section 9, new row 2).

### Rejected

- **A ref for the starting name.** It is a second thing to clear on each path.
- **A "he typed something" flag.** Typing a letter and deleting it again would send the unchanged name.
- **Not sending the stored title either.** A name that he typed would still be dropped in silence.

## 3. The change

Each SEARCH occurs once in its file.

**GH-1.**

```
<<<<<<< SEARCH
  const [editing, setEditing] = useState(false);
=======
  // BF-1240 (#2034 F526): the name that the title editor opened with. A commit or Escape sets it back to null.
  const [editing, setEditing] = useState<string | null>(null);
>>>>>>> REPLACE
```

**GH-2.**

```
<<<<<<< SEARCH
    setTitleDraft(chatDisplayName(thread, agents));
    setEditing(true);
=======
    const name = chatDisplayName(thread, agents);
    setTitleDraft(name);
    setEditing(name);
>>>>>>> REPLACE
```

**GH-3.**

```
<<<<<<< SEARCH
    setEditing(false);
    // No-op on an empty or unchanged title (no PATCH). Read the freshest
    // title from the store snapshot (avoids closure staleness).
    const currentTitle = useStore.getState().chatThreads.get(threadId)?.title ?? '';
    if (!next || next === currentTitle) return;
=======
    setEditing(null);
    // No PATCH for an empty title, or for the name that the editor opened with (BF-1240). Not the stored title: the name on
    // screen can differ from it, and sending a name that he did not change can lock it. Spaces around a name do not count.
    if (!next || next === editing?.trim()) return;
>>>>>>> REPLACE
```

**GH-4.**

```
<<<<<<< SEARCH
      {editing ? (
=======
      {editing !== null ? (
>>>>>>> REPLACE
```

**GH-5.**

```
<<<<<<< SEARCH
            else if (e.key === 'Escape') { e.preventDefault(); setEditing(false); }
=======
            else if (e.key === 'Escape') { e.preventDefault(); setEditing(null); }
>>>>>>> REPLACE
```

## 4. Tests

The new cases go into TW. It has what they need: the real header, store and thread requests, and one double, `fetch`. That double records **every** call before it looks for a route (`ui/src/__tests__/helpers/ad1378Routes.ts:129-135`), so an empty ledger means that nothing was asked.

**TW-1.**

```
<<<<<<< SEARCH
 * `GroupChatHeader.meetingWrites.bf1212.test.tsx` covers the call button's own note. */
=======
 * `GroupChatHeader.meetingWrites.bf1212.test.tsx` covers the call button's own note.
 * BF-1240 (#2034 F526) changes N-7 and adds the T cases: what the title editor sends. They use the same double and hold no answer. */
>>>>>>> REPLACE
```

**TW-2.** Two helpers.

```
<<<<<<< SEARCH
const WRITES: Record<Write, WriteCase> = {
=======
/** Opens the title editor, which starts with the name on screen, and gives its field. */
function openEditor(): HTMLElement {
  const name = shown().title;
  fireEvent.click(screen.getByTestId('group-chat-title'));
  const input = screen.getByTestId('group-chat-title-input');
  expect(input, 'premise: the editor starts with the name on screen').toHaveValue(name);
  return input;
}

/** Leaves the editor with Enter, or as a click elsewhere does. */
function leave(how: 'Enter' | 'blur'): void {
  const input = screen.getByTestId('group-chat-title-input');
  if (how === 'Enter') fireEvent.keyDown(input, { key: 'Enter' });
  else fireEvent.blur(input);
}

const WRITES: Record<Write, WriteCase> = {
>>>>>>> REPLACE
```

**TW-3.** The double answers a rename with the title that was sent. The existing renames that it confirms all send `NAME`, so nothing changes for them.

```
<<<<<<< SEARCH
  if (body.title !== undefined) return { body: WRITES.rename.done(stored()) };
=======
  if (body.title !== undefined) return { body: { ...WRITES.rename.done(stored()), title: body.title } };
>>>>>>> REPLACE
```

**TW-4.** N-7. It expected the request for an unchanged title, as the premise for "a failed one shows no note". That request is the defect.

```
<<<<<<< SEARCH
  it('N-7 a title that was opened and left as it was says nothing', async () => {
    routes.route(PATCH, REFUSED);
    open();
    typeName('Vex, Bones');
    await pass();

    expect(ledger(), 'premise: the stored title is another one, so a request was sent')
      .toEqual([[PATCH, { title: 'Vex, Bones', title_locked: true }]]);
    expect(shown()).toEqual(BEFORE);
    expectNoNotes();
  });
=======
  // BF-1240 (#2034 F526): this case used to expect a request here, because the stored title is another one. That request was the
  // defect: it asks the vessel to lock a name that he had not changed.
  it.each(['Enter', 'blur'] as const)('N-7 [%s] a title that was opened and left as it was sends nothing and says nothing', async (how) => {
    open();
    expect(stored().title, 'premise: the stored title is another one').toBe('New group chat');
    openEditor();
    leave(how);
    await pass();

    expect(ledger()).toEqual([]);
    expect(shown()).toEqual(BEFORE);
    expectNoNotes();
  });
>>>>>>> REPLACE
```

**TW-5.**

```
<<<<<<< SEARCH
describe('BF-1219: the "Meeting ended" line', () => {
=======
describe('BF-1240: the title editor compares with the name that it opened with', () => {
  /** The store takes the chat with a locked title, as after a rename that was stored. */
  function renamed(title: string): void {
    storeTakes({ ...stored(), title, metadata: { title_locked: true } });
    expect(stored(), 'premise: the store holds it').toMatchObject({ title, metadata: { title_locked: true } });
  }

  it('T-1 the stored title, typed while another name shows, is a rename', async () => {
    open();
    expect(stored().title, 'premise: the stored title is another one').toBe('New group chat');
    const input = openEditor();
    fireEvent.change(input, { target: { value: 'New group chat' } });
    expect(input, 'premise: he typed it').toHaveValue('New group chat');
    leave('Enter');
    await pass();

    expect(ledger()).toEqual([[PATCH, { title: 'New group chat', title_locked: true }]]);
    expect(shown()).toEqual({ ...BEFORE, title: 'New group chat' });
    expectNoNotes();
  });

  it.each([
    ['plain', 'Night watch'],
    ['with spaces around it', ' Night watch '],
  ])('T-2 [%s] a locked title that was left as it was sends nothing', async (_label, title) => {
    open();
    renamed(title);
    expect(shown().title, 'premise: the header shows the locked title').toBe(title);
    openEditor();
    leave('Enter');
    await pass();

    expect(ledger()).toEqual([]);
    expect(shown().title).toBe(title);
  });

  it('T-3 a name that was set elsewhere while the editor was open is not undone', async () => {
    open();
    renamed('Night watch');
    const input = openEditor();
    renamed('Day watch');
    expect(input, 'premise: the editor keeps the name that it opened with').toHaveValue('Night watch');
    leave('Enter');
    await pass();

    expect(ledger()).toEqual([]);
    expect(shown().title).toBe('Day watch');
  });

  it('T-4 after a rename that failed, opening the title again and leaving it sends nothing, and the note stays', async () => {
    routes.route(PATCH, REFUSED);
    open();
    await press('rename');
    expect(ledger(), 'premise: the rename was sent').toEqual([WRITES.rename.request]);
    expectNote(WRITES.rename.note);

    openEditor();
    leave('Enter');
    await pass();
    expect(ledger()).toEqual([WRITES.rename.request]);
    expectNote(WRITES.rename.note);
  });

  it('T-5 Escape sends nothing, and the editor then opens with the name on screen', async () => {
    open();
    const input = openEditor();
    fireEvent.change(input, { target: { value: NAME } });
    expect(input, 'premise: he typed a name').toHaveValue(NAME);
    fireEvent.keyDown(input, { key: 'Escape' });
    await pass();

    expect(ledger()).toEqual([]);
    openEditor();
  });
});

describe('BF-1219: the "Meeting ended" line', () => {
>>>>>>> REPLACE
```

| Case | On the base: the first failing assertion |
|---|---|
| N-7 [Enter], [blur] | `expect(ledger())`: it holds the PATCH with `Vex, Bones` |
| T-1 | `expect(ledger())`: it is empty |
| T-2 [with spaces around it] | `expect(ledger())`: it holds the PATCH with `Night watch` |
| T-3 | `expect(ledger())`: it holds the PATCH with `Night watch` |
| T-4 | the second `expect(ledger())`: it holds a second PATCH, with `Vex, Bones` |
| T-2 [plain], T-5 | none: they pass, and guard a locked title and Escape |

- **Table row 6** is held by N-1, N-2 and N-5 [rename], which do not change.
- **BF-1219's own guards.** Its campaign record lists N-7 as a killer of its rows 2 and 13. The same record shows that N-3 and N-8 kill them too, so N-7 is not needed there.

**Tests that drive the editor today:** `rg -n "group-chat-title-input" ui/src ui/e2e` gives 10 lines in 5 files. `commitTitle` and `beginEdit` are in GH only.

| File | What it asserts about the request |
|---|---|
| GH (1 line) | the field itself |
| TW (2) | above |
| `GroupChatHeader.test.tsx` (2) | a new name is sent (`:79-97`); an empty one is not (`:99-112`) |
| `GroupChatHeader.a11y.test.tsx` (4) | none: it opens the editor and does not leave it |
| `ui/e2e/conversation-viewport.spec.ts` (1) | a new name is sent with Enter (`:1150-1153`) |

`GroupChatHeader.meeting.test.tsx` reads GH as text, for call-audio names only.

**No new browser row.** Only a comparison changes. The field, its focus and the handlers of Enter and blur stay. The existing spec `conversation-viewport.spec.ts` already renames with Enter in a real browser, and its stub takes exactly one PATCH with the typed name (`:818-823`).

## 5. What does not change

- An empty title is not sent.
- BF-1219's note: its text, its place, the name that it holds, and the rules by which it goes. Its outcomes follow what is sent.
- What opens and closes the editor, and the request's body.
- The sidebar's own rename, and the vessel.

## 6. Mutation table

8 rows, all in GH. Each `old` occurs once in the final file. Killers are by reading, and other cases may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | GH | `next === editing?.trim()` | `next === useStore.getState().chatThreads.get(threadId)?.title` | N-7 [Enter], N-7 [blur], T-1, T-2 [with spaces around it], T-3, T-4 |
| 2 | GH | `next === editing?.trim()` | `next === chatDisplayName(thread!, agents).trim()` | T-3 |
| 3 | GH | `next === editing?.trim()` | `next === ''` | N-7 [Enter], N-7 [blur], T-2 [plain], T-3, T-4 |
| 4 | GH | `next === editing?.trim()` | `[editing?.trim(), useStore.getState().chatThreads.get(threadId)?.title].includes(next)` | T-1 |
| 5 | GH | `next === editing?.trim()` | `next === editing` | T-2 [with spaces around it] |
| 6 | GH | `setEditing(null); }` | `void commitTitle(); }` | T-5 |
| 7 | GH | `else if (!note.shown()) setFailed(note);` | `else void note;` | T-4, N-1 [rename 503] |
| 8 | GH | `const next = titleDraft.trim();` | `const next = titleDraft.trim(); setFailed(null);` | T-4 |

- **Bounded.** No row changes an effect, a dependency list or a public signature. Each row acts once for a key press or a blur, so none can loop.

The campaign runs once, on the reviewed tree. Its baseline, and every row, is TW (32 runs). Record the base tree and the sha256 of GH and TW.

## 7. Milestones

One Builder delegation, about 8 tool calls; stop and report at 12. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in GH or TW since the tree in the header goes to the Architect.
2. **Applies all blocks** in a scratch tree, records both sha256, and runs `npx tsc -b` and the two runs below. A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of both runs.

| Run | Files |
|---|---|
| A (1) | TW |
| B (7, 77 runs) | the other test files that import GH: `GroupChatHeader.test` (9), `.meeting` (11), `.a11y` (6), `.transcript` (4), `.meetingWrites.bf1212` (23), `innerLayers.focusReturn.ad1308s3a` (15), all in `ui/src/components/profile/__tests__/`, and `ui/src/components/chats/__tests__/NewChatModal.presenter.ad1308s3b` (9; four: F523, section 9) |

Each run is guarded: one worker, the lane's memory cap and time limit. Count the `not wrapped in act` lines of each file, on the base and on the candidate. BF-1219's record has 3 in `NewChatModal.presenter.ad1308s3b` and 0 in the others. A rise in any file, or more than 0 in TW, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TW-1 to TW-5 on the base; Run A | 32 run, 6 fail and 26 pass, each fail at the assertion of section 4, no hang |
| M2 | GH-1 to GH-5; Runs A and B | A 32 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 10's counts; 8 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. Each row of section 2's table holds, on the base and on the candidate.
2. Opening the editor sets `editing` to the name that it shows; a commit and Escape set it to `null`.
3. The rules of BF-1219's note are unchanged; its outcomes follow what is sent.
4. The six red runs fail on the base at the named assertion, after their premises. Every case that says "sends nothing" looks at the whole ledger.
5. The files compile under `strict`, and each `old` of section 6 occurs once in the final GH.
6. The comments, the Limits, the pull request's text and the documents say what the code does.

## 9. Follow-ups (not here)

**Closed by this change, after the merge: F526**

**Already rows, unchanged, with their recorded class and owner:** the rest of F502 (P4, ordinary reach: a double press of the group's End posts two "Meeting ended" lines) and F527 (P4, injected-only: the answer to that line is not checked for its `id`). Owner of both: the HXI lane.

**Amends F523** (P4, injected-only; owner: the HXI lane), which stays open; no new F number. Cases 6.8-4 to 6.8-7 of Run B's `NewChatModal.presenter.ad1308s3b.test.tsx` (`:189-330`) hold the answer of `createThread` and release it only after assertions (`:210, 252, 283, 322`), not in a `finally` or an `afterEach`.

**New rows for #2034.** Both are pre-existing and by reading.

1. **(P4, ordinary reach: he renames a 1:1 chat while the crew member's reply is on its way; size: small.)** **The reply can put the old title back on the page.**
   - The vessel reads the chat before the turn and sends that title with the reply (`src/probos/routers/agents.py:3149-3151, 3253-3255, 4076`). If the page still ties the reply to this chat and the title is not empty, it writes that title into the chat that it holds (PC:2447-2475). If the page took the confirmed rename in between, it then holds the old title with the lock, and shows it until something else replaces it. The vessel keeps the new name.
   - **Owner:** the HXI lane. Searched in the dump: `_threadView`, `maybe_auto_name`, `carries the title`, `renamed during`, `rename during`, `data.title`: 0 lines each.
2. **(P4, ordinary reach: a chat that was renamed once, or locked by F526; size: no, it needs the vessel.)** **A renamed chat cannot be made to follow its crew's names again.**
   - The vessel only ever writes the lock as true (`src/probos/threads/__init__.py:472`; `title_locked` is on 13 lines of `src`, and this is the only write). A PATCH with `title_locked: false` takes the path that leaves it alone (`src/probos/routers/threads.py:393, 413-422`). The page has no control for it.
   - **Owner:** the main lane, with an HXI half for the control. Searched in the dump, without case: `unlock`: 0 lines.

## 10. Tracking, PR text and checks

- **Number:** BF-1240, the first of the lane's range BF-1240 to BF-1249 (claimed on #2173 in `8301655589`). The orchestrator enumerates again before the commit.
- **ASCII only:** the DECISIONS entry, the PROGRESS entry, the Build notes and the pull request's text, apart from the em dashes of the two `## Era V` anchor lines below.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1240 -- Leaving a chat's title unchanged does not lock its name (<date>, #2034 F526)
- **The rule.** The title editor in a chat's header sends a name only if it differs from the name that the editor opened with. An empty name is not sent either. Spaces around a name do not count. This replaces the sentence in BF-1219's entry that the stored title is not sent.
- **Why.** The editor opens with the name on screen, which can differ from the stored title: an unlocked chat shows the callsigns that the page has for its crew, or, if there are none, the trimmed stored title, then "Chat". The header compared with the stored title. So where the two differed, opening and leaving a title sent the name on screen to be locked. Once stored, it no longer followed the crew.
- **What follows.** A stored title that is nonempty after trimming, typed into an editor that opened with another name, is sent as a rename. A name that was set elsewhere while the editor was open is not undone by leaving the editor unchanged. Opening and leaving a title unchanged does not itself clear the note of a rename that failed.
- **What it does not cover.** The name on screen cannot be locked by leaving it as it is. A chat whose name was locked this way before stays locked, and neither the page nor the vessel has a way to unlock it.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the lane's entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1240 (<date>), #2034 -- Leaving a chat's title unchanged does not lock its name.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: the two new rows of section 9, each with its priority, its reach and its owner.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0. The roadmap gets no row.
- **Pull request:** one with its batch, one gate. Title, if it goes alone: `HXI: leaving a chat's title unchanged does not lock its name`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- **Commit messages:**
  1. `BF-1240: leaving a chat's title unchanged does not lock its name (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1240 (#2034)`
- **The body says:**
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In a chat that was never renamed, clicking its title and then clicking elsewhere could lock the name on screen, although he had changed nothing. The name then no longer followed the crew.
  - Now the header sends a name only if it differs from the one that the editor opened with.
  - So a stored title that is nonempty after trimming, typed into an editor that opened with another name, is now sent. Before, it could go unsent.
  - What it does not do: a chat whose name was locked this way before stays locked.
  - Tested in jsdom, not in a browser.
- **`npx tsc -b`** on the batch tree: this slot stays empty until it is measured.
- **The whole UI suite** with this change alone on the read tree, predicted: **634** files, **8,021** passed, 1 skipped (the measured base: 634 files, 8,014 passed, 1 skipped). On the batch tree, add 7 passed and no file to its own base, which the orchestrator measures again.

**The Captain's optional check,** after the rebuild, in a wide Compact window with the sidebar expanded: find a 1:1 chat whose name in the sidebar differs from the one in its header. Click the name in the header, then click in the chat. The sidebar's name should stay as it was. If there is none, there is nothing to check.

## 11. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 8 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 10, and the broad gate is green on the pushed tree.
4. No file changes but GH, TW, this prompt and the trackers of section 10.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 12. Prior Art and Blind Spots

**Internal.** AD-794 (#718) made a manual rename win over the automatic name, and this change keeps that. **External.** None searched: this is one comparison in our own handler.

**Blind spots:** section 1, rows 4 and 5 of section 2's table, and N-7.

## 13. Verified Against Codebase (2027-01-02, tree `e22446c53`)

| Claim | Line |
|---|---|
| the editor's state, opening, commit, field and Escape | GH:52; 104-107; 125-145; 218-240; 227 |
| the note's clearing in `save` | GH:110-115 |
| the vessel's rename with a lock; its other path | `src/probos/routers/threads.py:393-411, 413-422` |
| the automatic name and its conditions | `src/probos/threads/__init__.py:1042-1072`; called at `src/probos/routers/agents.py:3251-3255` |
| a blur in the tests reaches React as `focusout` | `@testing-library/react` 16.3.2, `dist/fire-event.js:63-66` |
| React DOM and Testing Library versions | `ui/package-lock.json:2400-2401, 5485-5486` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| GH has one production mount | `GroupChatHeader\b` over `ui/src`, read for imports and JSX | PC:84, drawn at PC:2893 |
| `editing` has no other reader | `editing` in GH | 52, 218; its setter at 52, 106, 127, 227 |
| the number is not used | `BF-?1240` and `bf1240` over the tree's `.md`, `.ts`, `.tsx` and `.py` files; `git log --all --grep=BF-1240` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V` and `^# ProbOS Progress` | `DECISIONS.md:11`; `PROGRESS.md:1` |

Not run for this prompt: any test, build, type check, block checker or browser.
