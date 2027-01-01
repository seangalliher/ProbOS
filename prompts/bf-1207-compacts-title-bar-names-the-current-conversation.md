# BF-1207 -- Compact's title bar names the current conversation

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31

**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2027-01-01: after round 1 of the contract review (ten findings, three P3 and seven P4, all in the text or in the test file's comments, which the Architect held true against the tree, in 20 hunks: the tracker headings no longer hold the word "open", which the ledger reads as a status, and the prompt's title, the pull request title and the first commit message follow; the non-crew limit (the vessel refuses a non-crew agent before it creates a thread) and the row of section 15 that was false for the same reason; the conditions of Yeo's own title (a locked title wins, and a custom role can change to the callsign) in the rule line, the table and the text of section 12; the rename limit; the waiting text and the timers of the code under test; the scope of the 390 px window; the greeting census; the doubles named in TA-1's header; the scope of the request guarantees; and "can name" for the vessel's auto-naming) and, by the orchestrator, after round 2 (three P4 text findings, each verified against the code: a thread without participants keeps the name Yeo in the tracker summary and in the non-crew limit, the rename limit names the raw `title_locked` flag and a successful answer, and the test header grows by three lines, not two; applied as text edits with no round 3, under the lane's rule for text-only repairs). The production blocks, the cases of the new runs and the mutation rows are as the Architect first wrote them; only the comment of TA-1 changes.

**Status:** revision 2, after round 2 of the contract review
**Issue:** #2034 (F89). It stays open.
**Depends on:** nothing that is not merged.
**Tests:** 5 new runs in 1 existing file. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `310f8d23f934a87a9d6966cbf8f91349e6b20eb9` (read at `0fc581fe4bbf5b85ddd4b6741401815a0dbe2024`). Blobs read: CA `8bfdc8efd6dd047744be056945a40fe7ca3eabbf`, TA `ec1daa4df04b03bf24f8fa3d8560de28b4d19951`. The orchestrator re-anchors on the tree the batch is built on and records the sha256 of both files.

## 0. Scope

The name in Compact's title bar. UI only.

This change shares no production or test file with BF-1208 (`useStore.ts`) or BF-1209 (`KnowledgeBrowserPanel.tsx`), nor with the three changes of batch 12 or the three of batch 13, by the file lists of their contracts. Every one of them edits the trackers `DECISIONS.md` and `PROGRESS.md`. This change reads the store's agents and threads and changes nothing in the store.

**Short names:** **CA** `ui/src/CompactApp.tsx`; **CF** `ui/src/components/chats/chatFilters.ts`; **CS** `ui/src/navigation/conversationShell.ts`; **MS** `ui/src/MobileShell.tsx`; **GH** `ui/src/components/profile/GroupChatHeader.tsx`; **TA** `ui/src/__tests__/CompactApp.shell.ad1308s3b.test.tsx`. Only CA and TA change.

| Blocks | New runs | On the base | Mutation rows | Whole suite on `main`'s `ui` tree, one test skipped |
|---|---|---|---|---|
| CA-1 to CA-5, TA-1, TA-2 | 5 | 4 fail, 1 passes | 1 to 12 | 629 files, 7,807 passed |

## 1. Problem

The title draws `yeo?.displayName || yeo?.callsign || 'Yeo'` (CA:205-207): always Yeo. The chat below follows the open thread (CA:81-84, 249, 260). After a pick in the sidebar, a crew link or the Crew picker, the bar says Yeo over another crew member's chat. The room header inside that chat names the right one (`ui/src/components/profile/ProfileChatTab.tsx:2847`; GH:196), so the two contradict each other.

**Reach.** Ordinary: any conversation in Compact that is not Yeo's. Compact is the tray app's default HXI shell (CA:8-10). By reading; not measured in a browser.

## 2. Solution

**Rule.** The title names the conversation whose agent `conversationAgentOf` (CS:155-165) decides. Where that function falls back to Yeo, so does the title.

In the table, a thread is **locked** when its `title_locked` is set and its title is not blank, and a member is **known** when the roster holds that agent as crew with a callsign. "Yeo" is what the bar reads with the checked-in crew profiles.

| Open thread | The chat below is bound to | Title before | Title now |
|---|---|---|---|
| none | Yeo | Yeo | Yeo |
| an id that the store does not hold | Yeo | Yeo | Yeo |
| held, no participants | Yeo | Yeo | Yeo, also if the thread has a stored or a locked title |
| held, not locked, Yeo only, and he is known | Yeo | Yeo | Yeo |
| held, not locked, one other known crew member | that member | Yeo | that member's callsign |
| held, not locked, several known crew members | the first participant | Yeo | the callsigns of all of them, joined by ", ", without the Captain |
| held, with participants, locked | the first participant | Yeo | the locked title, also in Yeo's own thread |
| held, not locked, with participants, none of them known (the roster is not there yet, or the agent is not crew) | the first participant | Yeo | the stored title, or "Chat" when it is blank |
| no Yeo on the roster and no participant to go by | nobody: "Connecting to Yeo…", and once Yeo was missing for 5 s "Waiting for Yeo to come online… make sure the ProbOS runtime is running." (CA:146-150, 276-278) | Yeo | Yeo |

- **One function for the bar and the room header.** `chatDisplayName` (CF:95-103) also names the room in the header of the chat (GH:196) and in the list of chats, so the bar and the header below it agree for every open thread with participants.
- **Yeo's own title does not change** where the title falls back to him, nor in his own unlocked thread once the roster holds him, with the checked-in profiles. The vessel takes his role from the crew profiles that it loads (`src/probos/crew_profile.py:727-749`; `src/probos/runtime.py:2393-2398`), and `config/standing_orders/crew_profiles/` has no file for the yeoman. So by reading his role is empty, and the bar reads his callsign today, and still does. Two cases differ:
  - His own thread, when it is locked, shows its title.
  - With a yeoman profile that gives him a role, the bar reads that role today. It would then read his callsign in his own unlocked thread, and still the role where the title falls back to him.
- **A callsign, not a role.** With today's expression for the displayed agent, Bones would read "Diagnostician".
- **It follows the store.** The title is computed in the render from `agents`, `chatThreads` and `activeThreadId`, to which CA already subscribes. There is no memo.
- **The dot stays as it is.** It says that Yeo is aboard, not who is shown.

**Layout.** The title was one short word; now it can be any length. It is one line, cut with an ellipsis, and carries the whole name as its `title`, as on Mobile (MS:214-215). Compact's title stands in a row of its own inside the bar, so that row also needs `minWidth: 0`; without it, the row keeps the full width of its text and pushes FULL HXI out.

| | 480 px | 390 px |
|---|---|---|
| bar without its padding (12 + 12; it has no side border) | 456 | 366 |
| FULL HXI: 8 characters at 6 + 1.2, padding 20, border 2 | 79.6 | 79.6 |
| gap before it | 8 | 8 |
| dot and its gap | 16 | 16 |
| left for the title | 352.4, about 40 characters | 262.4, about 29 characters |

- The figures take 0.6 em for a character, plus the letter spacing. No font file is bundled, so the widths depend on the host's monospace font: an estimate, not a measurement.
- 480 x 760 is the tray's window (`desktop/src/main/index.ts:80-83`), its frame included, so the page is a little narrower. 390 is the narrowest window of the browser configuration that the probe follows (`ui/playwright.ad1308s3b.config.ts:32, 38`). Three other configurations have a window of 360.
- The longest name of the probe has 79 characters: ten callsigns, about 695 px.
- A screen reader reads the whole text, because the cut is style only. No `aria` is needed.

### Limits

- **A selected thread that has participants, none of them crew,** hydrated or cached, is named by its stored title, or "Chat" when that is blank; one without participants keeps the name Yeo (the table). A crew link to an agent that is not crew, with no cached thread, opens nothing: the vessel refuses it with 400 before it creates a thread (`src/probos/routers/agents.py:3033-3037`), the page reads the refusal as no thread (`ui/src/components/sidebar/threadApi.ts:659`), and the link ends as `unavailable` (CS:51-66). By reading.
- **Before the roster arrives,** an open thread with participants shows its stored title, or "Chat" when that is blank.
- **Without an open thread,** the bar says Yeo even if he gave Yeo's thread a name, which the room header then shows. As before.
- **After a rename in the sidebar,** the page writes the new title at once, and the lock only when the vessel has answered (`ui/src/components/sidebar/ThreadSidebar.tsx:735-750`). So a thread whose `title_locked` flag was not set, with known crew members, shows the new name after a successful answer that supplies the flag, and keeps its callsigns when the PATCH fails (`ui/src/components/sidebar/threadApi.ts:564-590` gives `null` for a failure). A thread that already had its `title_locked` flag set, or one that shows its stored title, shows the new name at once, and keeps it if the PATCH fails, until the thread is read again.
- **Mobile keeps its own rule:** the stored title first (MS:78-84).
- **A room whose first participant is the Captain's own entry** has its chat bound to that entry, as before (section 9).

### Rejected

- **Mobile's rule.** The vessel can name an unlocked 1:1 from its first message (`src/probos/threads/__init__.py:1040-1072`; `src/probos/routers/agents.py:3251-3260`), so Yeo's own chats could lose his name.
- **The role of the displayed agent,** or a mix of role and callsign. Two names for one person in one window.
- **A dot for the displayed agent.** The row does not ask for it, and it would take away the only sign that Yeo is aboard.
- **One shared title component for both shells.** Their rules differ on purpose.

## 3. The change

All in `ui/src/CompactApp.tsx`. Each SEARCH occurs once.

**CA-1.**

```
<<<<<<< SEARCH
import { NewChatModal } from './components/chats/NewChatModal';
=======
import { NewChatModal } from './components/chats/NewChatModal';
import { chatDisplayName } from './components/chats/chatFilters';
>>>>>>> REPLACE
```

**CA-2.**

```
<<<<<<< SEARCH
    () => conversationAgentOf(activeThreadId, chatThreads, yeoId),
    [activeThreadId, chatThreads, yeoId],
  );
=======
    () => conversationAgentOf(activeThreadId, chatThreads, yeoId),
    [activeThreadId, chatThreads, yeoId],
  );

  // BF-1207 (#2034 F89): the title names the conversation below it. Where the lookup above falls back to Yeo (no open
  // thread, one that the store does not hold, or one without participants), the title is Yeo's too.
  const titleThread = activeThreadId ? chatThreads.get(activeThreadId) : undefined;
  const conversationTitle = titleThread && titleThread.participants.length > 0
    ? chatDisplayName(titleThread, agents)
    : yeo?.displayName || yeo?.callsign || 'Yeo';
>>>>>>> REPLACE
```

**CA-3.** The comment, and a gap before the button.

```
<<<<<<< SEARCH
      {/* Slim title bar — agent identity + switch-to-full link. */}
      <div
        style={{
          flex: '0 0 auto',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
=======
      {/* Slim title bar — the open conversation's name + switch-to-full link. The dot says whether Yeo is aboard. */}
      <div
        style={{
          flex: '0 0 auto',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 8,
>>>>>>> REPLACE
```

**CA-4.** The dot and the title.

```
<<<<<<< SEARCH
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span
            style={{
              width: 8,
              height: 8,
=======
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
          <span
            style={{
              flexShrink: 0, // a long title does not squeeze the dot
              width: 8,
              height: 8,
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
          <span style={{ fontSize: 13, fontWeight: 600, letterSpacing: 1 }}>
            {yeo?.displayName || yeo?.callsign || 'Yeo'}
          </span>
=======
          <span
            title={conversationTitle}
            style={{
              fontSize: 13, fontWeight: 600, letterSpacing: 1,
              minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
            }}
          >
            {conversationTitle}
          </span>
>>>>>>> REPLACE
```

**CA-5.** The button.

```
<<<<<<< SEARCH
          title="Switch to the full HXI experience"
          style={{
=======
          title="Switch to the full HXI experience"
          style={{
            flexShrink: 0, // and the button keeps its size
>>>>>>> REPLACE
```

## 4. Tests

**Why TA.** Its agents are typed and are crew, its fetch double records every request, and it puts the store, the address and the storage back after each case. The agents of `CompactApp.sidebar-integration.test.tsx` have no `isCrew` (`:54-55`), so no crew name would resolve there.

Each SEARCH occurs once in TA.

**TA-1.**

```
<<<<<<< SEARCH
 * mounted, checked against what the stub was given. The store, the address and localStorage are put back after each case.
=======
 * mounted, checked against what the stub was given. The store, the address and localStorage are put back after each case.
 *
 * Also doubled: the camera cleanup (stopCameraStream) and the empty greeting in every case, `scrollIntoView` in 6.9-3
 * and `clientWidth` in 6.9-5.
 *
 * BF-1207 (the last describe): the title bar names the conversation that is open. It adds no double. Each of its cases
 * lists the reads that Compact makes and fails on any other request.
>>>>>>> REPLACE
```

**TA-2.**

```
<<<<<<< SEARCH
    expect(useStore.getState().activeThreadId).toBeNull();
    expect(shown()).toEqual({ agent: 'yeo', thread: '' });
  });
});
=======
    expect(useStore.getState().activeThreadId).toBeNull();
    expect(shown()).toEqual({ agent: 'yeo', thread: '' });
  });
});

describe('BF-1207 the title bar names the conversation that is open', () => {
  /** The reads Compact makes here: the sidebar's two lists, the hearing state and the artifacts of an open thread. */
  const READS = /^GET \/api\/(?:(?:threads|projects)\?include_archived=false&limit=100|hearing\/state|artifacts\/thread\/[\w-]+\?limit=1001)$/;
  const surprises = (net: ReturnType<typeof installNetwork>): string[] =>
    net.requests.map((request) => request.key).filter((key) => !READS.test(key));

  const fullHxi = (): HTMLElement => screen.getByRole('button', { name: 'FULL HXI' });
  /** The dot and the title, beside the button. The dot has no text. */
  const lead = (): HTMLElement => fullHxi().previousElementSibling as HTMLElement;
  const title = (): string => lead().textContent ?? '';

  /** As the vessel sends them: a crew member has a role in displayName, and Yeo, who has no profile file, has none. */
  const bones = (callsign = 'Bones'): Agent => ({ ...mkAgent('bones', callsign), displayName: 'Diagnostician' });
  const aboard = (doctor: Agent = bones()): Map<string, Agent> => roster().set('bones', doctor);

  async function change(write: () => void): Promise<void> {
    await act(async () => { write(); await tick(); });
  }

  async function open(threads: AD791aChatThreadView[], agents: Map<string, Agent> = aboard()) {
    useStore.setState({
      agents,
      chatThreads: new Map(threads.map((thread): [string, AD791aChatThreadView] => [thread.id, thread])),
    });
    const net = installNetwork();
    await change(() => { render(<CompactApp />); });
    return net;
  }

  const choose = (threadId: string): Promise<void> =>
    change(() => { fireEvent.click(screen.getByTestId(`thread-row-${threadId}`)); });

  it('T-1 a picked crew member is named by callsign, Yeo again on his own thread, and a crew link names its member', async () => {
    useStore.setState({ threadIdByAgent: new Map([['bones', 'bones-dm']]) });
    const net = await open([mkThread('yeo-dm', ['yeo'], 'Morning brief'), mkThread('bones-dm', ['bones'], 'A headache')]);
    expect(shown(), 'premise: no thread is open').toEqual({ agent: 'yeo', thread: '' });
    expect(title()).toBe('Yeo');

    await choose('bones-dm');
    expect(shown(), "premise: the chat is Bones's").toEqual({ agent: 'bones', thread: 'bones-dm' });
    expect(title()).toBe('Bones');

    await choose('yeo-dm');
    expect(shown(), "premise: the chat is Yeo's").toEqual({ agent: 'yeo', thread: 'yeo-dm' });
    expect(title()).toBe('Yeo');

    await hashChange('#compact&view=crew&agent=bones');
    expect(shown(), 'premise: the link was followed').toEqual({ agent: 'bones', thread: 'bones-dm' });
    expect(title()).toBe('Bones');
    expect(surprises(net)).toEqual([]);
  });

  it('T-2 a room is named by its crew, without the Captain, and a name that he gave it wins', async () => {
    const named = { ...mkThread('named', ['alpha', 'bones', 'captain'], 'Launch Planning'), metadata: { title_locked: true } };
    const net = await open([mkThread('room', ['alpha', 'bones', 'captain'], 'Hello Alpha'), named]);

    await choose('room');
    expect(shown(), 'premise: the room is open').toEqual({ agent: 'alpha', thread: 'room' });
    expect(title()).toBe('Alpha, Bones');

    await choose('named');
    expect(shown(), 'premise: the named room is open').toEqual({ agent: 'alpha', thread: 'named' });
    expect(title()).toBe('Launch Planning');
    expect(surprises(net)).toEqual([]);
  });

  it('T-3 where the chat falls back to Yeo, so does the title: a thread without participants, and one the store does not hold', async () => {
    const log = { ...mkThread('log', [], 'Ship log'), metadata: { title_locked: true } };
    const net = await open([log]);

    await choose('log');
    expect(shown(), "premise: the chat is Yeo's").toEqual({ agent: 'yeo', thread: 'log' });
    expect(title()).toBe('Yeo');

    await change(() => { useStore.setState({ activeThreadId: 'gone' }); });
    expect(useStore.getState().chatThreads.has('gone'), 'premise: the store does not hold it').toBe(false);
    expect(shown(), "premise: the chat is Yeo's").toEqual({ agent: 'yeo', thread: 'gone' });
    expect(title()).toBe('Yeo');
    expect(surprises(net)).toEqual([]);
  });

  it('T-4 the title follows the roster, a callsign and the members while the same thread stays open', async () => {
    const net = await open([mkThread('bones-dm', ['bones'], 'A headache')], new Map());
    await choose('bones-dm');
    expect(shown(), 'premise: the thread is open, and nobody is aboard yet').toEqual({ agent: 'bones', thread: 'bones-dm' });
    expect(title()).toBe('A headache');

    await change(() => { useStore.setState({ agents: aboard() }); });
    expect(title()).toBe('Bones');
    await change(() => { useStore.setState({ agents: aboard(bones('McCoy')) }); });
    expect(title()).toBe('McCoy');
    await change(() => { useStore.getState().setChatThread(mkThread('bones-dm', ['bones', 'alpha'], 'A headache')); });
    expect(title()).toBe('McCoy, Alpha');
    expect(shown(), 'the same thread is open').toEqual({ agent: 'bones', thread: 'bones-dm' });
    expect(surprises(net)).toEqual([]);
  });

  it('T-5 a long title is one line cut with an ellipsis, with its whole text in title, and the dot and FULL HXI keep their size', async () => {
    const net = await open([mkThread('room', ['alpha', 'bones', 'beta'], 'Hello')]);
    await choose('room');
    expect(shown(), 'premise: the room is open').toEqual({ agent: 'alpha', thread: 'room' });
    expect(title()).toBe('Alpha, Bones, Beta');

    // jsdom has no layout: this pins the styles; the lab probe measures the pixels.
    const dot = lead().firstElementChild as HTMLElement;
    const label = lead().lastElementChild as HTMLElement;
    expect(label.getAttribute('title')).toBe('Alpha, Bones, Beta');
    expect(label.style.minWidth).toBe('0px');
    expect(label.style.overflow).toBe('hidden');
    expect(label.style.textOverflow).toBe('ellipsis');
    expect(label.style.whiteSpace).toBe('nowrap');
    expect(lead().style.minWidth).toBe('0px');
    expect(dot.style.flexShrink).toBe('0');
    expect(fullHxi().style.flexShrink).toBe('0');
    expect(surprises(net)).toEqual([]);
  });
});
>>>>>>> REPLACE
```

| Case | On the base: the first failing assertion |
|---|---|
| T-1 | `expect(title()).toBe('Bones')` after the pick. It receives `Yeo` |
| T-2 | `expect(title()).toBe('Alpha, Bones')`. It receives `Yeo` |
| T-3 | none: it passes on the base and guards today's behaviour |
| T-4 | `expect(title()).toBe('A headache')`. It receives `Yeo` |
| T-5 | `expect(title()).toBe('Alpha, Bones, Beta')`. It receives `Yeo` |

- **Requests in T-1 to T-5.** All are reads of `READS`, and the double answers each with a 404. None of these five cases sends a write or holds an answer; existing cases of TA do both.
- **`data-agent-id`** is read through `shown()` before each title that follows a selection, so each case proves which chat stands below.
- **Timers in T-1 to T-5,** by reading. Three start:
  - `tick`, 0 ms, which every `change` and `hashChange` awaits;
  - CA's 5 s wait for Yeo (CA:146-150), in T-4 only, because its roster is empty at first. It is cleared when the roster arrives; an unmount would clear it too;
  - the 10 s deadline of the hearing read (`ui/src/store/useHearingStore.ts:115-127`). The `finally` of that read clears it once the 404 is in, before the case ends. The unmount does not: the lifecycle effect passes no signal (`ui/src/components/perception/useHearingLifecycle.ts:19`).

  Four more in the mounted parts stay idle: the sidebar's 0 ms rename selection and 300 ms search (`ui/src/components/sidebar/ThreadSidebar.tsx:183, 616`; no case renames or searches), the camera's 1.5 s speech flash (`ui/src/components/perception/CameraLiveIndicator.tsx:125`; no speech event) and the 65 s speech hold (`ui/src/audio/speechHold.ts:32`; nobody listens). Modules that are only imported hold others, such as the speech-mic guard's 3 s wait (`ui/src/audio/speechMicGuard.ts:83`, behind the mocked voice activity), on paths that no new case takes.

**Existing tests.** Six other files render Compact (Run B). By a search, none of them reads the bar's text, and none looks for a text or a `title` that the bar could now double. In the browser specs that open `#compact`, no assertion reads Compact's bar: the header that `ui/e2e/ad1308s3b-shells.spec.ts:280-298` measures is Mobile's.

**A browser row is warranted: one lab probe, not committed.** That a nested flex row gives way, and that FULL HXI stays inside the bar, is layout. Mobile's label was measured, but it has no nested row.

- **File:** a new `ui/e2e/bf1207-title.probe.spec.ts` with its own configuration, in the lab `D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui`. The isolation is that of `ad1308s3b-shells.spec.ts:96-188`. Use one free port, and check before each run that nothing listens on it.
- **Windows:** 480 x 760 and 390 x 844, fine pointer.
- **Roster:** Yeo and ten crew members, in this order: Number One, Forge, Troi, LaForge, O'Brien, Bones, Selar, Ogawa, Brahms, Pulaski. `GET /api/threads?include_archived=false&limit=100` answers one room with those ten.
- **Steps:** open `#compact`; wait until the roster and the room are in the store and `compact-conversation` has `data-agent-id="yeo"`; measure the bar, the dot and FULL HXI (**the short title**). Then set the room open through `window.__store.getState().setActiveThread(id)`, and measure again (**the long title**). Write every text and box to the row's JSON before anything is asserted.

| Row | Asserts |
|---|---|
| P-0, the premise | the short title reads `Yeo` on one line; after the step, `data-thread-id` is the room. A failure here says nothing about the change: repair the probe |
| P-1 | the title reads the ten callsigns; it is one line; its `scrollWidth` is greater than its `clientWidth`; it ends at least 7.5 px before FULL HXI; the bar's height, the button's box and the dot's 8 px are those of the short title, within 0.5 px; the button ends inside the window |

| Tree | P-0 | P-1 | Otherwise |
|---|---|---|---|
| base | passes | fails at the title's text (`Yeo`) | the probe is wrong: repair it |
| candidate | passes | passes | the build stops, and the JSON goes to the Architect |
| candidate with mutation row 8 | passes | fails at the button's box | P-1 cannot see the defect: repair it |

Run `ui/e2e/ad1308s3b-shells.spec.ts` with `playwright.ad1308s3b.config.ts` on the base and on the candidate too. The results must be equal.

## 5. Enumeration

**The class:** a place in Compact's shell that names Yeo for the whole conversation, whatever thread is open.

**Search** over `ui/src`, without `*.test.*` files: `'Yeo'|Yeo is|Yeo to come online|Connecting to Yeo|YeoEmptyGreeting|YeoStarterChips|document\.title`: 22 lines in 6 files. `document.title` has none.

| Where | Wrong for another crew member's conversation? |
|---|---|
| CA:206 | **yes: the defect**, repaired here |
| CA:16, 17, 68, 234 | no: imports, the lookup, a comment |
| CA:255-256, with `YeoEmptyGreeting.tsx` and `YeoStarterChips.tsx` | no: they show in any empty chat, but the greeting wishes the Captain a good morning, afternoon or evening by the hour (`:31-35`), with a status line of unread Ward Room threads and, when it is above zero, the crew count, or "All quiet." (`:79-89`), and the chips go to the displayed agent's draft. Neither shows Yeo's name |
| CA:277-278 | no: they show only when `conversationAgentOf` finds nobody, so he waits for Yeo |
| `ui/src/components/sidebar/ThreadSidebar.tsx:491, 951` | no: the New chat button opens a chat with Yeo |
| `ui/src/components/leftrail/LeftRail.tsx:52` | not in Compact |
| MS:3, 46, 81, 83, 273, 274 | not Compact: Mobile names its conversation |
| the tray's tooltip, `desktop/src/main/index.ts:367` | no: `ProbOS` and the state of the connection |

No further row comes from this census.

## 6. Mutation table

12 rows, all in CA. Each `old` occurs once in the final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | CA | `titleThread.participants.length > 0` | `titleThread.participants.length > 99` | T-1, T-2, T-4, T-5 |
| 2 | CA | `chatDisplayName(titleThread, agents)` | `(titleThread.title.trim() ? titleThread.title : chatDisplayName(titleThread, agents))` | T-1, T-2, T-4, T-5 |
| 3 | CA | `chatDisplayName(titleThread, agents)` | `chatDisplayName({ ...titleThread, metadata: undefined }, agents)` | T-2 |
| 4 | CA | `titleThread && titleThread.participants.length > 0` | `titleThread` | T-3 |
| 5 | CA | `const titleThread = activeThreadId ? chatThreads.get(activeThreadId) : undefined;` | `const titleThread = useMemo(() => (activeThreadId ? chatThreads.get(activeThreadId) : undefined), [activeThreadId]);` | T-4 |
| 6 | CA | `chatDisplayName(titleThread, agents)` | `(agents.get(titleThread.participants[0])?.callsign ?? 'Yeo')` | T-2, T-4, T-5 |
| 7 | CA | `chatDisplayName(titleThread, agents)` | `(agents.get(titleThread.participants[0])?.displayName ?? chatDisplayName(titleThread, agents))` | T-1, T-4 |
| 8 | CA | `gap: 8, minWidth: 0 }` | `gap: 8 }` | T-5 |
| 9 | CA | `flexShrink: 0, // a long title does not squeeze the dot` | `flexShrink: 1,` | T-5 |
| 10 | CA | `flexShrink: 0, // and the button keeps its size` | `flexShrink: 1,` | T-5 |
| 11 | CA | `minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',` | `minWidth: 0,` | T-5 |
| 12 | CA | `title={conversationTitle}` | `title={yeo?.callsign}` | T-5 |

- **Row 1** is the base. **Row 2** is Mobile's rule, **row 3** ignores the lock, and **row 4** shows a stored title where the chat is Yeo's. **Row 5** is a stale memo, **row 6** names the first member only, and **row 7** names the role.
- **Bounded.** Every row runs TA only. Rows 1 to 4 and 6 to 12 change what one render computes. Row 5 adds a memo that no effect or callback depends on. No row changes the dependencies of an effect or the identity of a function, so none can loop.
- **The bar's `gap: 8`** has no row: only the probe sees it.

The campaign runs once, on the reviewed tree. Its baseline is TA (17 runs). Record the base tree and the sha256 of CA and TA.

## 7. Milestones

One Builder delegation, about 5 tool calls; stop and report at 10. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in CA, CF, CS or TA since the tree in the header goes to the Architect.
2. **Applies all blocks** in a scratch tree, records the sha256 of CA and TA, and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of TA (12 expected), of Run B and of the whole suite.

| Run | Files |
|---|---|
| A (1) | TA |
| B (8) | `CompactApp.sidebar-integration`, `CompactApp.camera.bf1153`, `CompactApp.hearing`, `liveToolProgress.shells`, `shellJourney.ad1308s3b`, `conversationShell.roomLinks.ad1308s3d`, `chatFilters.test`, `singleEntry.guard.ad1308` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Act lines.** Count `not wrapped in act` in both streams of every run, for each file, on the base and on the candidate. A rise in any file goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 and TA-2 on the base; Run A | 17 run, 4 fail and 13 pass, each fail at the assertion of section 4, no hang |
| M2 | CA-1 to CA-5; Runs A and B | A 17 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the probe and the existing spec | exit 0; section 12's counts; 12 rows killed; the tables of section 4 |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The conversation that is shown, its thread, the greeting, the chips and the waiting lines.
- The dot's meaning, its colours and the FULL HXI button's action.
- `chatDisplayName`, `conversationAgentOf`, the store, Mobile and the vessel.
- No request is added or removed.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F89 on #2034.

**New row for #2034:**

- **(P4, rare; pre-existing; by reading; size: small.)** **A room whose first participant is the Captain's own entry opens in Compact and Mobile on an agent that does not exist.** `conversationAgentOf` returns `participants[0]` (CS:155-165; its callers are CA:82 and MS:74, 82).
  - **How it comes about:** the vessel appends `captain` when he first writes to a room with two or more crew members, or to one that an agent started (`src/probos/routers/threads.py:585-592`), and a later member is appended after him. When the members before him are then removed (GH:101-104, 233; the vessel keeps the order, `src/probos/threads/__init__.py:1004-1006`), `captain` is first.
  - **Effect:** the chat is bound to the agent id `captain`. With one crew member left, the page is past the group path (`ui/src/components/profile/ProfileChatTab.tsx:2147-2153`), and by reading the vessel answers 404 to a chat with an unknown agent (`src/probos/routers/agents.py:3104`). What the page then shows was not followed.
  - **Likely repair:** the first crew participant, as `hostAgentId` gives the full HXI (CF:78-80).
  - **Owner:** the HXI lane.
  - **Searched in the dump:** `participants[0]`, `conversationAgentOf`, `hostAgentId`, `first participant`, `Captain sentinel`, `remove_participant`: 0 each.

**Amendments:** none. **For the main lane:** nothing.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. For every row of the table in section 2, the title and the agent of the chat below are as the table says.
2. Where `conversationAgentOf` returns its fallback, the title is the expression that the base had.
3. The title changes in the same render as the roster, a callsign, a thread's members or its lock.
4. A long title does not move, shrink or wrap FULL HXI, shrink the dot or raise the bar.
5. T-1, T-2, T-4 and T-5 fail on the base at the assertion of section 4, and T-3 passes there. No case makes a request that `READS` does not list.
6. Section 5 names every place of the class that its search finds, and each verdict is right.
7. The files compile under `strict`, and each `old` of section 6 occurs once in the final file.
8. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1207, claimed on #2173 (`8271500896`) and confirmed there (`8271534983`). The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1207 -- Compact's title bar names the current conversation (<date>, #2034 F89)
- **The rule.** The title names the conversation below it. Where the chat falls back to Yeo (no open thread, one that the store does not hold, or one without participants), so does the title.
- **How.** It uses the function that names the room in the chat's own header: the callsigns of the crew, or the name that the Captain gave the thread. A long name is one line, cut with an ellipsis, with the whole name as its tooltip.
- **Why not Mobile's rule.** Mobile shows the stored title first. The vessel can name an unlocked 1:1 from its first message, so Yeo's own chats could lose his name in Compact.
- **What it does not cover.** The dot still says that Yeo is aboard, not who is shown. Before the roster arrives, and for a thread that has participants, none of them crew, the bar shows the thread's stored title, or "Chat" when that is blank; a thread without participants keeps the name Yeo. Mobile keeps its own rule. A room whose first participant is the Captain's own entry still has its chat bound to that entry.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1207 (<date>), #2034 -- Compact's title bar names the current conversation.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: the new row of section 9.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: Compact's title bar names the current conversation`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1207: Compact's title bar names the current conversation (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1207 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - In the compact window, the title bar said Yeo for every conversation, also over another crew member's chat.
  - Now it names the conversation that is open: the crew member's callsign, the members of a room, or the name that he gave the conversation. A long name is cut with an ellipsis, and the whole name shows when the pointer rests on it.
  - What it does not do: the dot beside the name still says that Yeo is aboard, and the phone view keeps its own title.
  - No request changes.
  - Tested in jsdom, and the layout in Chromium at two widths: this slot stays empty until the probe has run.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite with this change alone on `main`'s `ui` tree: **629** files, **7,807** passed, 1 skipped (the measured base: 629 files, 7,802 passed). On batch 13's tree, whose 631 files and 7,860 passed are a prediction, add 5 passed and no file. The orchestrator measures the base again on the batch tree.

**The Captain's optional check:** in the tray window, pick a chat with another crew member in the sidebar, one that he has not renamed. The bar shows that callsign. Pick a chat with Yeo that he has not renamed, and it says Yeo again.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 12 mutation rows are killed.
3. The probe and the existing browser spec give the results of section 4.
4. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: the naming rule of chats and room headers (CF:82-103) and the ellipsis of Mobile's header. Rejected: Mobile's title rule (section 2).

**External.** None searched: this is one derived name in our own bar.

**Blind spots that the row does not name**

- A thread without participants has a title of its own, while its chat is Yeo's.
- A title of any length squeezes the dot and the button, or pushes the button out.
- The first participant can be the Captain's own entry (section 9).

## 15. Verified Against Codebase (2026-12-31, tree `0fc581fe4`)

| Claim | Line |
|---|---|
| the lookup of Yeo, the store reads, the chat's agent | CA:61, 66-73, 79-84 |
| the bar, the dot, the title, the button | CA:183-227 |
| the chat is bound to the derived agent and the open thread | CA:249, 260 |
| the thread's first participant, or the fallback | CS:155-165 |
| the display name; the crew filter; the Captain's entry | CF:95-103; 27-31; 19 |
| the room header stands in every chat with a thread and uses the same name | `ProfileChatTab.tsx:470-472, 2847`; GH:51, 196 |
| Mobile's label and its style | MS:78-84, 211-215 |
| `displayName` is the vessel's `display_name`; `isCrew` comes from the vessel | `ui/src/store/useStore.ts:3475, 3481`; `src/probos/runtime.py:2388-2406` |
| the yeoman is crew by his post | `config/ontology/organization.yaml:76-81, 387-389`; `src/probos/ontology/departments.py:75-82` |
| Compact follows a crew link for any agent of the roster; for one that is not crew and has no cached thread, the vessel refuses and nothing opens | CS:50-66; `ui/src/components/sidebar/threadApi.ts:659`; `src/probos/routers/agents.py:3033-3037` |
| a rename sets the lock | `ThreadSidebar.tsx:746`; GH:91 |
| the reads of the sidebar, the hearing state and the artifacts | `ThreadSidebar.tsx:591-594`; `ui/src/components/perception/hearingApi.ts:77`; `ui/src/components/artifacts/artifactApi.ts:77` |
| `strict` is on, and unused names are no error | `ui/tsconfig.json:14-16` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| the yeoman has no profile file | the files of `config/standing_orders/crew_profiles/`; `**/*yeo*.{yaml,yml}` over the tree | 15 profiles and `_default.yaml`, none for him; 0 |
| no unit test reads the text of Compact's bar | `ByText`, `ByTitle`, `toHaveTextContent` and `textContent` in the six other files of Run B that render Compact, and in TA | none on the bar. `header()` in `shellJourney.ad1308s3b` (`:146`) and `conversationShell.roomLinks.ad1308s3d` (`:427`) is Mobile's |
| no browser spec reads Compact's bar | `FULL HXI\|Full HXI\|Switch to the full` over `ui/e2e` (`\|` stands for the bar) | `ad1308s3b-shells.spec.ts` (Mobile's header) and `mobile-shell.spec.ts` |
| no contract of batches 12 and 13 changes CA or TA | `CompactApp` in the six contracts | cites of CA in BF-1200, BF-1202 and BF-1205, no change; their file lists name neither |
| the number is free | `BF-1207\|bf1207` over `prompts`, `ui/src`, `docs/development` and the two trackers; `git log --all --grep=BF-1207` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V ` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines, the mutation killers and the widths are by reading.

## Build notes

Built on 2027-01-01 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f222` on the branch `fix/bf-1207-compacts-title-bar-names-the-current-conversation-20270101`, cut from `33b7f2700eb054a8a28507082918cce58794442a` (batch 12's head when this contract was committed; its `ui` tree is `a97e4fa6bd6ea952453718ef17b0cac5292dd5c3`, which batch 12's pull request carried into `origin/main`), and merged, with the two items of batch 14 (BF-1207 and BF-1208), into the batch branch `fix/bf-1207-bf-1208-the-hxi-batch-14-20270101`, cut from `5c418448065ef7def9b777a4edc1c5d2883fb178` (`origin/main` after the main lane's pull request #2368, merged on 2027-01-01 at 09:45:50Z; its `ui` tree is `a97e4fa6bd6ea952453718ef17b0cac5292dd5c3`, the same as batch 12's, because that pull request changed no `ui/` path) by two merge commits (`1aa8ab915` for BF-1207 and `83b6cf3d0` for BF-1208; the batch's `ui` tree is `eb1b505755c397002fdb56a8e172e3b54135b3a6`, which differs from `a97e4fa6bd6e` only by the 12 `ui/` paths of the two items; no merge conflict arose). The branch then took batch 13's gated head `003475975abb94fa543f584d6a7762ee4511a016` (BF-1204, BF-1206 and BF-1209, in the draft pull request #2367; it already holds `5c418448`, and its `ui` tree is `da53dc918bcaae0d923baa7fe4a3358e42a4188e`) by a third merge, `205b68364b004722ee575f70583dc89840892cfd` (10:51:16Z; tree `d6034a5037d8cbae3911196c30adf7e578c7488f`): the two batches change no common `ui/` path, so the branch's `ui` tree is now `475844b7cc86e4200344dc5fef8d83300fc7e302`, and only the generated ledger pair conflicted, which was regenerated. One change for #2034 (F89): **BF-1207**: Compact's title bar names the current conversation. UI and documents only; no new AD number. The number BF-1207 was claimed on #2173 (`8271500896`, 2027-01-01 02:51:07Z, which names the range BF-1204 to BF-1209), and the main lane confirmed the range (`8271534983` at 02:53:14Z). The orchestrator enumerated the BF numbers again on 2027-01-01 at 10:24Z, before the documents (`enum_bf_numbers.py <tree> --floor 1195`; the record is `bf-enum-b14-1024z.txt` in the lane's files, and `bf-enum-b14-1024z-names.txt` lists the commits and the notes that name these numbers): the git subjects of all refs and the prompt files of every work tree name BF-1207 and BF-1208 only for this batch's own changes (seven commits: the contract commit, the code commit and the merge commit of BF-1207, and the contract commit, the repair of its comment, the code commit and the merge commit of BF-1208; and the two contracts), and the highest number in each of these two sources is BF-1209, the previous batch's; no issue title names a number above BF-1158 and no row of the roadmap's Bug Tracker one above BF-927; and four notes of #2173 name these numbers (three of this lane, and the main lane's START note of its gate `ad1449`, which names them as this lane's chain), none giving one to another work item (the range BF-1204 to BF-1209 was claimed for the lane in `8271500896` and confirmed in `8271534983`; the highest number named on #2173 is BF-1217, in this lane's claim of BF-1211 to BF-1216 for its next two batches, with BF-1210 and BF-1217 and higher left to the main lane). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's records.

### What was built

- **The contract** `prompts/bf-1207-compacts-title-bar-names-the-current-conversation.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-31 and revised by the Architect and the orchestrator on 2027-01-01: after round 1 of the contract review (ten findings, three P3 and seven P4, all in the text or in the test file's comments, which the Architect held true against the tree, in 20 hunks: the tracker headings no longer hold the word "open", which the ledger reads as a status, and the prompt's title, the pull request title and the first commit message follow; the non-crew limit (the vessel refuses a non-crew agent before it creates a thread) and the row of section 15 that was false for the same reason; the conditions of Yeo's own title (a locked title wins, and a custom role can change to the callsign) in the rule line, the table and the text of section 12; the rename limit; the waiting text and the timers of the code under test; the scope of the 390 px window; the greeting census; the doubles named in TA-1's header; the scope of the request guarantees; and "can name" for the vessel's auto-naming) and, by the orchestrator, after round 2 (three P4 text findings, each verified against the code: a thread without participants keeps the name Yeo in the tracker summary and in the non-crew limit, the rename limit names the raw `title_locked` flag and a successful answer, and the test header grows by three lines, not two; applied as text edits with no round 3, under the lane's rule for text-only repairs). The production blocks, the cases of the new runs and the mutation rows are as the Architect first wrote them; only the comment of TA-1 changes. The contract was committed before the code, as `70f4433c54c66606553b1555762c2aac0cdf9fce` at 06:40:12Z. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1207: Compact's title bar names the current conversation.** The title bar of Compact (`ui/src/CompactApp.tsx`, CA) drew `yeo?.displayName || yeo?.callsign || 'Yeo'` (CA:205-207 on the base): always Yeo, although the chat below follows the open thread, so that after a pick in the sidebar, a crew link or the Crew picker the bar said Yeo over another crew member's chat while the room header inside the chat named the right one. Now `conversationTitle` is `chatDisplayName(titleThread, agents)` (the function that names the room in the chat's own header: the callsigns of the crew, joined by ", " and without the Captain, or the name that the Captain locked) when the open thread is held in the store and has participants, and the base's expression otherwise (no open thread, one that the store does not hold, or one without participants: where `conversationAgentOf` falls back to Yeo, so does the title). It is computed in the render from `agents`, `chatThreads` and `activeThreadId`, with no memo. The title is one line, cut with an ellipsis, with the whole name as its `title` attribute; the row that holds it has `minWidth: 0`, the dot and the FULL HXI button do not shrink (`flexShrink: 0`), and the bar has a `gap: 8` before the button. No request, store write or element is added. Reach: ordinary (any conversation in Compact that is not Yeo's; Compact is the tray app's default HXI shell); by reading. Limits, as the contract states them: a thread whose participants are none of them crew shows its stored title, or "Chat" when that is blank, and one without participants keeps the name Yeo; before the roster arrives an open thread with participants shows its stored title, or "Chat"; without an open thread the bar says Yeo even if he gave Yeo's thread a name; after a rename in the sidebar the page writes the new title at once and the lock only when the vessel has answered, so a thread whose `title_locked` flag was not set, with known crew members, keeps its callsigns if the PATCH fails; Mobile keeps its own rule (the stored title first); and a room whose first participant is the Captain's own entry has its chat bound to that entry, as before.
- **The files.** Production (1): `CompactApp.tsx` (296 to 313 lines, +21 and -4: CA-1 to CA-5, six edits). Tests: 1 existing file changed, `ui/src/__tests__/CompactApp.shell.ad1308s3b.test.tsx` (TA, 599 to 723 lines, +124 and -0; TA-1 a header comment of six more lines, TA-2 a new describe of five runs, T-1 to T-5, after the last describe): 17 runs in the file, from 12; no existing case changes and none is retired. Two paths in all, 145 insertions and 4 deletions (the slice commit).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied CA-1 to CA-5 and TA-1 and TA-2 by hash (21 tool calls, eight of them `edit`, as `builder-records-b13.txt` in the lane's files records from the session log). The orchestrator compared the hashes itself, on the work tree and again at the pre-commit check: CA `4837870F88D267736ADDC495850429586B6208B27C9BC387E8DF07C10359ADFE` (the base's is `71977614E6A2C1BC59CE5C95A2A4EC81B3D88FB9CACEB19746DB5A416308E632`) and TA `6CCB861BD8CB699D94FDA965D4EBA14429726847ABF91AFE73E766F9FB84A0D4` (the base's is `0479A52AC42183D91E59C5B0AF28E686AFE47ECBD6D1053D4ACCEAD01B27FB37`). The block checker read the committed contract CLEAN on this branch's tree (5 production blocks, 2 test blocks, 1 tracker block, 9 SEARCH/REPLACE pairs, 12 mutation rows) and the oracle's `ui` hashes equal those of the tree of the contract's anchors. The index tree at the pre-commit check was `b31d53be39d61e2168ae31546832e4ed68cfba89`, and `git diff --cached --check` was clean.
- **Not changed,** as the contract's section 8 lists: the conversation that is shown, its thread, the greeting, the chips and the waiting lines; the dot's meaning and colours and the FULL HXI button's action; `chatDisplayName`, `conversationAgentOf`, the store, Mobile and the vessel; and no request is added or removed.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA, `CompactApp.shell.ad1308s3b.test.tsx` (17 runs: the 12 that the file held and T-1 to T-5); **B** = the eight files of the contract's section 7 (`CompactApp.sidebar-integration.test.tsx`, `CompactApp.camera.bf1153.test.tsx`, `CompactApp.hearing.test.tsx`, `liveToolProgress.shells.test.tsx`, `shellJourney.ad1308s3b.test.tsx`, `conversationShell.roomLinks.ad1308s3d.test.tsx`, `chatFilters.test.ts` and `singleEntry.guard.ad1308.test.ts`). **The base** is the tree of `4bfa3abe6` (a clean tree, `D:\ProbOS-worktrees\speech-hxi-base13`, whose `ui` tree `a97e4fa6bd6e` equals this branch's base; the candidate's TA was copied over its tracked file for the red table, and restored by `git checkout` afterwards). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record) and, for `npx tsc -b`, the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1207` of the lane's files; the raw logs are in `C:\Users\seang\AppData\Local\Temp\hxi-capped\`, copied to `capped-b13` of the lane's files). **The figures below are from runs on the final files:** CA and TA equal the oracle's `final` by sha256 (the campaign's runner checked both when it started, and after each row that the file that the row changed was back to its hash; the orchestrator compared both with the oracle again before the commit), and nothing touched the work tree between those checks and the runs. Each run of the figures was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (07:24:26Z) | exit 0 (21.0 s, peak 1,453 MB) |
| The red table (TA over the base's code, 07:24:58Z) | **A: 17 runs, 4 failed and 13 passed**, exit 1 (8.5 s, peak 504 MB), with no hang and no `not wrapped in act` line; T-1, T-2, T-4 and T-5 fail at the assertion of the contract's section 4 (`expected 'Yeo' to be 'Bones'`, `'Alpha, Bones'`, `'A headache'` and `'Alpha, Bones, Beta'`, in that order, each with `Object.is equality`); the 13 that pass on the base are the 12 cases that the file held and T-3, the control (where the chat falls back to Yeo, so does the title: a thread without participants, and one that the store does not hold) |
| Green on the candidate (07:25:18Z) | **A 17 passed**, 0 `not wrapped in act` lines (8.7 s, peak 472 MB), with the one `stderr \|` header that the red run has too (the Three.js import warning) |
| B on the base (07:25:38Z) | **59 passed** (8 files; 25.0 s, peak 459 MB), 22 `stderr \|` headers and 2 `not wrapped in act` lines, both in `CompactApp.sidebar-integration.test.tsx` |
| B on the candidate (07:26:18Z) | **59 passed** (8 files; 24.7 s, peak 481 MB), each file's passed, failed and skipped counts equal to the base's (the camera file 4, the hearing file 8, the sidebar-integration file 3, `liveToolProgress.shells` 17, `shellJourney` 2, `chatFilters` 13, `conversationShell.roomLinks` 8 and `singleEntry.guard` 4 passed; none failed or skipped), the same 22 headers and the same 2 act lines in the same file |

### Campaign of record

The mutation campaign is the 12 rows of the contract's section 6 over a baseline of 17 runs (TA; every row runs that one file). It runs one process at a time through the guarded wrapper (one worker, a memory cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f222`, at the contract's commit `70f4433c5` with the candidate's two files staged; the files equal the oracle, hash-checked first and restored by hash after every row), each row a one-line `old` to `new` change of CA that the cases its cell names are to kill, each row preceded by a read of the coordination issue. **It ran once, as 13 runs (the baseline and 12 rows) from 07:27:30Z to 07:31:25Z (the campaign's start and exit stamps in the chain's log): the baseline passed 17 of 17, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap.** The record is `campaign-bf1207.json` in the lane's files (the runner's log is `campaign-run.log`). Row 1 is the base (the participants condition can never hold): it fails T-1, T-2, T-4 and T-5; row 2 is Mobile's rule (the stored title first): the same four; row 3 ignores the lock: T-2; row 4 shows a stored title where the chat is Yeo's: T-3; row 5 is a stale memo of the open thread: T-4; row 6 names the first member only: T-2, T-4 and T-5; row 7 names the role: T-1 and T-4 (it also fails T-2 and T-5); rows 8 to 12 are the layout and the tooltip (the row's `minWidth: 0`, the dot's and the button's `flexShrink`, the ellipsis style, the tooltip's text): each fails T-5.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 17 runs | none (baseline) | none | 17 passed (17) | none |
| 1 | `ui/src/CompactApp.tsx` | T-1, T-2, T-4, T-5 | 4 failed, 13 passed (17) | **T-1**, **T-2**, **T-4**, **T-5** |
| 2 | `ui/src/CompactApp.tsx` | T-1, T-2, T-4, T-5 | 4 failed, 13 passed (17) | **T-1**, **T-2**, **T-4**, **T-5** |
| 3 | `ui/src/CompactApp.tsx` | T-2 | 1 failed, 16 passed (17) | **T-2** |
| 4 | `ui/src/CompactApp.tsx` | T-3 | 1 failed, 16 passed (17) | **T-3** |
| 5 | `ui/src/CompactApp.tsx` | T-4 | 1 failed, 16 passed (17) | **T-4** |
| 6 | `ui/src/CompactApp.tsx` | T-2, T-4, T-5 | 3 failed, 14 passed (17) | **T-2**, **T-4**, **T-5** |
| 7 | `ui/src/CompactApp.tsx` | T-1, T-4 | 4 failed, 13 passed (17) | **T-1**, T-2, **T-4**, T-5 |
| 8 | `ui/src/CompactApp.tsx` | T-5 | 1 failed, 16 passed (17) | **T-5** |
| 9 | `ui/src/CompactApp.tsx` | T-5 | 1 failed, 16 passed (17) | **T-5** |
| 10 | `ui/src/CompactApp.tsx` | T-5 | 1 failed, 16 passed (17) | **T-5** |
| 11 | `ui/src/CompactApp.tsx` | T-5 | 1 failed, 16 passed (17) | **T-5** |
| 12 | `ui/src/CompactApp.tsx` | T-5 | 1 failed, 16 passed (17) | **T-5** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53125190613`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), on the draft pull request #2369 (opened at 10:23:39Z only for this CI run, so that the whole suite does not occupy the shared host, which the nightly's gate and then this lane's own broad gate hold) whose head is the batch branch `fix/bf-1207-bf-1208-the-hxi-batch-14-20270101` at `83b6cf3d0528c8954950f120a9563a575a0f7bf4` (its `ui` subtree is `eb1b505755c397002fdb56a8e172e3b54135b3a6`; against `origin/main` `5c418448065ef7def9b777a4edc1c5d2883fb178` and its `ui` subtree `a97e4fa6bd6ea952453718ef17b0cac5292dd5c3`, twelve `ui/` paths differ, the production and test paths of the two items). The job ran on GitHub's merge ref of that head into `origin/main` (`5975920cf34e8d41576a2280c220a0185b1bb987`, made at 10:23Z over `5c4184480`). **`npm run test` read 631 test files passed and 7,852 tests passed with 1 skipped (7,853 in all) in 400.46 s (Vitest's `Start at` 10:24:32), and `npm run build` ran its type check and the Vite build to the end (`built in 36.24s`): the job's conclusion is success (10:23:44Z to 10:32:12Z).** The base is the previous batch's measured suite on the same base `ui` subtree (`a97e4fa6bd6e`, the CI run of pull request #2366: 631 files, 7,837 passed and 1 skipped); this batch adds 15 runs (BF-1207 5 runs and BF-1208 10 runs, each in an existing file) and no file, and 631 files and 7,837 + 15 passed are the measured 631 and 7,852. No test failed. The retained record is `ci-ui-tests-b14-draft.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path. The branch then took batch 13's gated head by the merge `205b68364` (above), and the CI of the same pull request on that head (the run `53128129997`, started 10:51:51Z; its job `ui-tests` ran from 10:51:54Z to 11:04:29Z and succeeded) read **631 test files passed and 7,870 tests passed with 1 skipped (7,871 in all) in 633.47 s, and `npm run build` ran to the end (`built in 44.82s`)**: the measured 7,837 of the base, the 18 runs of batch 13's three slices and the 15 runs of this batch (BF-1207 5 and BF-1208 10), with no new file of this batch. The retained record is `ci-ui-tests-b14-stacked.log.txt` in the lane's files (the job's log, read from the GitHub API).

**The page.** The contract has one browser row, a lab probe that is not committed, and the existing Chromium spec of the shells was run on both trees. **The existing spec** `ui/e2e/ad1308s3b-shells.spec.ts` (five cases over six windows, 30 runs: the route to Mobile or Compact by window, a crew link that opens that member's conversation, the Crew picker with one member and with two, an id that holds compact, and a deep link that stays Compact) was run as `npx playwright test -c playwright.ad1308s3b.config.ts --workers=1 --reporter=list` in the lab (`D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui`, its `src` and the tree's e2e files made equal to each tree, by hash, before the run), through the capped runner (Node 22, a heap cap, a wall limit, a process-tree limit; the coordination issue read before each step; nothing listened on the port first), in Chromium with a Vite dev server on port 5207: **19 passed and 11 skipped on the base (07:32:57Z, 41.8 s, the tree's peak 1,952 MB; and again at 09:36:57Z, 47.4 s, peak 2,143 MB) and 19 passed and 11 skipped on the candidate (09:39:37Z, 45.1 s, peak 1,930 MB), the same cases on both trees.** **The probe** is the lab's `ui/e2e/bf1207-probe.spec.ts` (written by a Builder agent from the contract's section 4, with its own configuration and type-check configuration; it was type-checked first, `tsc --noEmit -p tsconfig.bf1207-e2e.json`, exit 0, and is not committed), run through the lab's probe runner on port 5279 in two windows (w480, the tray's window, and w390) with `--max-failures=0`, because P-1 fails by design on the base. Its row P-0 is the premise (Compact shows a short title that reads Yeo on one line, and after the room is set open through the store its conversation is the room) and its row P-1 is the title of an open room: the ten callsigns (79 characters) on one line, cut inside the bar, with the bar, the dot and FULL HXI keeping the boxes that they had with the short title. **On the base** (09:37:20Z, 19 s, peak 1,198 MB): P-0 passes and P-1 fails in both windows, at the title's text (it reads "Yeo", 3 characters, and not the ten callsigns) and at its `scrollWidth` being greater than its `clientWidth` (24 against 24). **On the candidate** (10:19:09Z to 10:19:28Z, 19 s, peak 1,459 MB): **4 passed**, P-0 and P-1 in both windows, with no failed premise and no failed verdict. **With mutation row 8** (`gap: 8, minWidth: 0 }` to `gap: 8 }`, applied once to a scratch copy of the candidate's `ui/src`, `D:\ProbOS-worktrees\scratch-bf1207-mut8`; 10:19:47Z to 10:20:07Z, 19 s, peak 1,461 MB): P-0 passes and **P-1 fails in both windows with three verdicts**, read whole: its `scrollWidth` is greater than its `clientWidth`, the button's box is the short title's within 0.5 px, and the button ends inside the window. So the probe sees the layout that jsdom cannot, and what it sees holds on the candidate. The records are `browser-b14-base.txt`, `browser-b14-cand.txt`, `pw-b14-bf1207-base.out.txt`, `pw-b14-bf1207-cand.out.txt` and `pw-b14-bf1207-mut8cand.out.txt` in the lane's files.

### Review

- **Contract:** round 1 (ten findings, three P3 and seven P4, all held true and adopted as revision 1) and round 2 (a delta review by the same reviewer: three P4 text findings, each verified and applied by the orchestrator as revision 2, with no round 3); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 6,906 bytes), run on the staged diff (index tree `b31d53be39d61e2168ae31546832e4ed68cfba89`; no test, build, browser or server was started by it): **READY with no finding, `Size findings` 0.** It verified by reading the nine rows of the contract's table, the preserved fallback expression, the title computed in the render, the style contract (the pixels are left to the probe), the five red expectations (T-1, T-2, T-4 and T-5 fail on the base and T-3 stays green), the census of the places that name the conversation (22 matches in 6 files on the base and 23 on the candidate, the extra one being the new comment), the nine distinct `old` strings of the mutation table (once each), the count of 17 runs of TA against 12, and both sha256 values and the index tree.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates): one new row (the contract's section 9; P4, rare): a room whose first participant is the Captain's own entry opens in Compact and Mobile on an agent that does not exist (`conversationAgentOf` returns `participants[0]`; the vessel appends `captain` when he first writes to a room with two or more crew members, and when the members before him are removed `captain` is first; with one crew member left the page is past the group path, and by reading the vessel answers 404 to a chat with an unknown agent; the likely repair is the first crew participant, as `hostAgentId` gives the full HXI). No amendment, and nothing for the main lane. Row F89 is repaired by this change. #2034 stays open.
