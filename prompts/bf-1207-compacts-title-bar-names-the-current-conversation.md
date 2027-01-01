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

**Reach.** Ordinary: any conversation in Compact that is not Yeo's. Compact is what the tray app loads first (CA:8-10). By reading; not measured in a browser.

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
