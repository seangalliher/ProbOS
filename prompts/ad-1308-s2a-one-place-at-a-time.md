# AD-1308 slice 2a: one place at a time (the shared host, Escape, focus return and the room's address)

**One line.** Add one presentation host: a rule table in one pure module, installed once by `App`. When a navigation surface opens, it closes the others that would sit on top of it. The crew room is minimized, never discarded, and the #1373 order "open the room, then close the Bridge" holds by construction. Escape closes the crew room unless an inner layer took the key. A room opened with no surviving opener returns focus to the Conversations control. The address bar follows the crew room, and a **Copy link** control copies it.

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03 — refreshed against AD-1202 slices 1a and 1b and AD-1308 slice 1 as merged (`1dda87fb`): anchors, section 4.7, M0, the spec setup, the known issue-1369 failure (M4's exit and acceptance 4 now allow it) and the orchestration pointers; no decision, milestone split, test count or mutation row changed. Changes listed in section 25b.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04 — amended after the M1 review: S2-D5's record wording, the truthy call signal, the decoded crew key, well-formed ids, one owner for the boot crew link (M2), new assertions, one crossing case (62 cases), mutation rows 24 to 27 and F59. Changes listed in section 25c. Amended again the same day, after the M2+M3 review round 1 (the orchestrator's triage, decided by the Architect; section 25c, line 19), and a third time after round 2 (the orchestrator, applying S2-D6 as written; section 25c, line 20). A fourth time after round 3 (the orchestrator, with the Architect's round-three brake; section 25c, line 21): five key-condition pins, the mutation rows 50 to 59 and three corrected sentences.
**Amended by:** the HXI-lane orchestrator and a Builder (GitHub Copilot, Claude Sonnet 5.5), 2026-12-04 — after the build and its reviews: the as-built record (section 13), the mutation campaign of record (section 14, with two of its plan cells, rows 5 and 11, corrected to what the campaign measured; why the two planned cases do not fail was not investigated), the audit evidence (section 15), the risk statuses (section 24), the browser spec's two as-built differences (section 9, tests 4 and 6, and section 5.5 row 2), the corrected heading of section 25c, the plan label on section 17's heading, result pointers to the evidence record on #1363 (sections 13 to 15 and item 22), and two size findings deleted (sections 14 and 25c). Changes listed in section 25c, item 22.

| | |
|---|---|
| Issue | #1363 (AD-1308), program #1360 (AD-1307). The PR says `Refs #1363.` and closes nothing (2b and slice 3 remain). |
| Status | **Built and reviewed in the pull request that adds this file.** Its predecessors have merged: AD-1202 slice 1a (`54505c33`, #2036), AD-1308 slice 1 (`fc3a7d3c`, #2038) and AD-1202 slice 1b (`bdf03fbe`, #2041). M0 (section 13) is a drift check against `1dda87fb` that fails closed. |
| Verified against | Re-verified 2026-12-03 at `1dda87fb9e7037a41ab2a3dc4d5b8a0c20383b7f` (main after #2036, #2037 = BF-1037 `cf87ede8`, #2038, #2041 and the Python-only #2039 and #2042; `git diff --stat bdf03fbe 1dda87fb -- ui` is empty), with 1a merged at `54505c33`, slice 1 at `fc3a7d3c` and 1b at `bdf03fbe`. Every anchor in their files is now read from the built tree; every anchor that moved is in section 25b. First drafted at `b4e3e196db78e53abbb07233a68c34218100e87e`. |
| Numbering | No new number. AD ceiling **AD-1419** (`scripts/ad_ceiling.py`, re-run 2026-12-03, from GitHub issue titles: 1658 issues, not truncated; next free AD-1420). No BF is filed. |
| Sibling | `prompts/ad-1308-s2b-the-navigation-band.md` (the taxonomy, the top band, the roster's keyboard path, the room chrome). **2b builds on 2a; merge 2a first.** All slice-2 decisions are recorded once, here, in section 3. |
| Estimated tests | **76 new Vitest cases** in 7 new files. Changed assertions: 2, in slice 1's files (section 5.5). **1 new isolated Playwright spec**: 6 tests x 3 viewports. 1 existing isolated spec step removed, with the reason recorded inline (`conversation-viewport.spec.ts:281`). |
| Scope | UI only. No backend contract, no new dependency, no store field, no CSS file, no `localStorage` key. |

---

## 0. The slice (quotable for the PR and the issue)

> AD-1308 slice 2a makes the HXI hold one place at a time. A host rule, one pure table installed once by `App`, watches the existing open flags:
>
> - When the crew room, Conversations (Chats), the crew roster, the Ward Room, Ship's Records or Settings opens, the others close. The crew room is minimized, so its orb keeps the conversation and its draft.
> - The Bridge is the attention drawer. It stays beside a room on a screen at least 800 px wide, and it takes part in the one-at-a-time rule below that.
> - Leaving the canvas for another stage closes the Bridge, so it no longer covers the Work Board.
> - Two things are never closed by the host: Settings with unsaved edits, and a room with a call in progress.
>
> Escape now closes the crew room. The in-room menus, the avatar window (and its editor and revision note), New Chat, the Work tab's create-task form and template picker, the voice revision note, the artifact drawer and the Lessons delete confirmation each close first, on their own Escape. During a call, Escape does not close the room. A room opened from an orb or from a panel that has closed returns focus to the Conversations control.
>
> The address bar follows the crew room: `#view=crew&agent=<id>` while it is open, gone when it closes. Typing such a link into the address bar opens the room, and a stale link clears itself once the roster has loaded. **Copy link** in the room's title bar copies the address. It reports success only after the browser confirms, and otherwise shows the link to copy by hand.
>
> Not in 2a:
> - the named navigation, the top-band overlaps, the roster's keyboard path and the room's small controls (2b);
> - group-room links, a `tab` in the reference and versioned layout state (slice 3);
> - the compact and mobile shells (slice 3).

---

## 1. Problem (anchors re-read at `1dda87fb`, with 1a, slice 1 and 1b merged)

1. **Nothing closes anything.** Each opener sets only its own flag:
   - `openCrewManifest` (`store/useStore.ts:1930-1931`), `openChats` (`:2009`), `openKnowledgeBrowser` (`:2140-2141`), `openWardRoom` (`:2510-2511`);
   - `openSettings` (`store/useSettingsStore.ts:159-163`);
   - the Bridge toggle (`IntentSurface.tsx:1009`, passed to 1a's `BridgeLauncher`, `bridge/BridgeLauncher.tsx:26`), `AgentTooltip.tsx:186`, `glass/GlassTaskCard.tsx:56`;
   - the room (`openAgentProfile` / `openGroupChatThread`, `useStore.ts:1906-1922`; slice 1 routed every caller through `navigate`, `navigation/navigate.ts:5-7`, and pinned it with `navigation/__tests__/singleEntry.guard.ad1308.test.ts`).

   The z-layers overlap. The room is z 27 (`z.room`, `ui/tokens.ts:30`), the Bridge 26, the roster 25 at `{x:60,y:60}` with width 360 (`CrewRosterPanel.tsx:62,107-113`, so it lies under a room at its default `{100,100}`), Chats 30, Settings 30 at `inset: 0`, and the docked Ward Room 20 at the left, 420 px wide (`wardroom/WardRoomPanel.tsx:250-257`). Observed consequences:
   - 1a F9: the Communications and Operations Expand controls do not close the Bridge, and at 390 px the Ward Room opens under the full-width Bridge (`stations.tsx:99-102,154`; `BridgePanel.tsx:352-355`, 380 px with `maxWidth: '100vw'`).
   - B3-1: the Bridge covers the Work Board's Quick Create after Operations Expand.
   - B3-4: panels leave the previous ones open.
2. **The crew room cannot take Escape (F18).** Three in-room menus close on **bubble-phase document** listeners: the mic menu (`ProfileChatTab.tsx:685-692`), the screen-share menu (`:706-713`) and the call menu (`profile/CallMenu.tsx:76-81`). React's root listener runs before them, so a room-level Escape would close the room together with the menu. Slice 1 therefore set `closeOnEscape: false` (`AgentProfilePanel.tsx:384`). A fourth layer, the avatar window, is portalled out of the room's DOM. React still bubbles its keys to the room (`profile/CrewAvatarPopout.tsx:217-231`, `role="dialog"`), and it has no Escape handler.
3. **No return anchor (F19).** An orb click has no focusable opener. Chats (`ChatsPanel.tsx:375-377`) and New chat (`NewChatModal.tsx:46-50`) unmount as the room opens. Under the host, the roster will too. Closing the room then leaves focus on `body`.
4. **The address does not follow the room (F20).** `#view=crew&agent=<id>` stays after the room closes, so a reload reopens it. The hash is read only at boot (`App.tsx:93-95`, and slice 1's crew reader at `:99`). There is no `hashchange` listener and no `replaceState` call in `ui/src` (absence 2).
5. **No way to copy a room's address (F21).** The UI shows only the first 8 characters of an agent id (`ProfileInfoTab.tsx:191`).

---

## 2. Solution

The smallest design that settles 2a:

- **`ui/src/navigation/host.ts`**, pure and dependency-injected in the shape of `deepLinkView.ts:13-23`:
  - `viewOf(state, settings)` reduces both stores to a `HostView`;
  - `surfacesToClose(prev, next, viewportWidth)` is the whole rule;
  - `installShellHost(deps)` subscribes to both stores and runs the closures.

  `App` installs it once, so a component test that renders one panel never meets the host (absence 4).
- **`ui/src/navigation/roomUrl.ts`**: pure hash helpers (`crewHash`, `buildCrewRoomLink`), `installRoomUrlSync` (follow the crew room with `history.replaceState`) and `installHashNavigation` (apply a typed link on `hashchange`).
- **`ui/src/components/ui/clipboard.ts`**: `copyText(text): Promise<boolean>`, true only when the browser confirmed the write.
- **The room** (`AgentProfilePanel.tsx`, as slice 1 leaves it):
  - `closeOnEscape` becomes `!roomInMeeting`;
  - `fallbackFocus` targets the Conversations control;
  - a **Copy link** `IconButton` (1a) and a status row are added.
- **The three document listeners** register in the capture phase and call `preventDefault()` when they close their menu, so the room's Escape sees `defaultPrevented` (1a section 4.7). The avatar window gets its own Escape handler.
- **`IntentSurface.tsx`**: the Crew pill gets `id={CONVERSATIONS_LAUNCHER_ID}`. 2b moves that id to the Conversations item of the navigation band.

Heavier designs rejected:

| Rejected | What it would add | Why 2a does not need it |
|---|---|---|
| A navigation slice in the store (current surface, a stack, history) | A new store field, persistence and reset questions | #1363: "do not create a new state store". The open flags already are the state. The host only needs their transitions. |
| Routing every opener through `navigate` and applying the rule there | About 20 call-site migrations, in `stations.tsx` (changed by 1a), `deepLinkView.ts`, `AgentTooltip`, `GlassTaskCard`, the palette and the launcher | A subscription sees every opener, legacy ones included, and touches none of them. The one case a subscription cannot tell apart, an automatic stage change, is named and handled (`ViewSwitcher.tsx:15-19`, S2-D3). |
| A geometry-based rule (close only what actually overlaps) | Measuring every open surface's rect after each commit | Not testable in jsdom, and less predictable for the Captain. One width threshold (800 px = 380 Bridge + 420 room) gives the same result for the Bridge, the only drawer that can sit beside a room. |
| Converting every panel to the host (Personnel, Metrics, Notebooks, Explorer, the Locker, MCP, the workstations, the game, Approvals) | 9 more rows, and closing surfaces that hold documents | #1363 "No one-shot mass conversion". `closeWorkstation` discards its document (`useStore.ts:2013`). Slice 3 converts the rest, each with its own rule. |
| A `tab` field in `DestinationRef` | A store field and pending-intent semantics for the asynchronous Lessons tab | No 2a or 2b consumer. The room keeps its tab across a close (slice 1 problem 4). S2-D11. |
| Pushing history entries for rooms | Back-button semantics across surfaces | "Navigation history" is presentation state that #1363 slice 3 owns. `replaceState` keeps Back as it is today. |

---

## 3. Decisions (all of slice 2; the orchestrator records them on #1363 as "decided by the Architect")

| # | Decision | Reason |
|---|---|---|
| S2-D1 | **The host is a rule table in one pure module, `navigation/host.ts`, installed once by `App`.** It is not a state in the store and not a call-site migration. | Section 2. Only transitions matter, and the flags already exist. Installing it in `App` keeps every component test outside it (absence 4). |
| S2-D2 | **The slot.** At most one of these is open: the crew room, Conversations (`chatsOpen`), Crew (`crewManifestOpen`), the Ward Room (`wardRoomOpen`), Knowledge (`knowledgeBrowserOpen`) and Settings (`useSettingsStore.open`). The Bridge joins the slot only below 800 px. When exactly one slot surface opens, the host closes every other open slot surface, with two exceptions: Settings while it holds unsaved edits (`draftCount > 0`), and the room while a call is live in it. If zero or two or more open in one update, the host does nothing. | These are the "room, Bridge and navigation surfaces" of #1363 slice 2. They all sit left or centre and overlap one another (problem 1). The exceptions protect work: reopening Settings resets the draft (`useSettingsStore.ts:163-166`), and closing the room unmounts the call surface. The "two at once" rule keeps every test that seeds several flags in one `setState` untouched. |
| S2-D3 | **The stage rule.** When `mainViewer` changes while the Bridge is open, the Bridge closes, at any width. One exception: `kanban` to `work` when there are no builds, because that is `ViewSwitcher`'s automatic fallback (`ViewSwitcher.tsx:15-19`), not the Captain's choice. The stage never closes a slot surface. | B3-1: the Bridge covers the Work Board's Quick Create. A room opened by the Work Board's "Open conversation" stays over the board, as today. |
| S2-D4 | **The room is minimized (`minimizeAgentProfile`, `useStore.ts:2243-2255`), not closed.** | The orb keeps its conversation ring and unread pulse (`canvas/agents.tsx:270,297`). Drafts live in the store (`chatDrafts` and `composerDrafts`, `useStore.ts:683-684`), so nothing typed is lost. A group room loses its override, as minimize already does. It reopens from Conversations. |
| S2-D5 | **The #1373 order holds by construction.** The host reacts only to a committed open flag or room identity. It never reacts to `notificationNavigation`. The host itself calls no record setter (`setNotificationNavigation`) and writes no `activeThreadId`, `chatThreads` or drafts; the room action it calls (`minimizeAgentProfile`) clears the record, as the room actions always have (`useStore.ts:1907,1918,1928,2254`). | The pending notification open is cancelled by the source observer and the store subscription (`BridgeNotifications.tsx:139-160`). Both are disconnected before the room opens (`:168-169`). The room opens at `:201` (`navigate`). The host closes the Bridge, below 800 px only, inside that same synchronous call, before `:202-208` writes the navigation record. Tests 6.5 and 6.1-21 and mutation rows 4 and 24 pin it. |
| S2-D6 | **Escape closes the crew room unless an inner layer took it.** The three document listeners register with `capture: true` and call `preventDefault()` on the Escape that closes their menu. The avatar window handles its own Escape (`preventDefault`, `stopPropagation`, `onClose`). The already-correct React handlers stay as they are (`AddParticipantPopover.tsx:103-105`, `GroupChatHeader.tsx:147`, `ArtifactDrawer.tsx:321-326`, `LessonRecordings.tsx:286-290`). An inner layer is a menu, popover, window, dialog or inline form the Captain opens from inside the room, that can be dismissed without closing the room, and that would lose a choice or typed input if the room closed under it; Escape whose target is inside it does what its visible dismiss control does (`if (e.key === 'Escape' && !e.defaultPrevented) { e.preventDefault(); <dismiss>; }` on its root). Added by this rule: New Chat (`NewChatModal.tsx` root: `onClose`), the Work tab's create-task form (`ProfileWorkTab.tsx:304`: Cancel) and template picker (`:345`: Back at the variable stage, Cancel at the list), the voice revision note (`ProfileInfoTab.tsx:681`: hide; the note is kept), and, inside the avatar window, its editor form (`CrewAvatarEditor.tsx` root: Cancel) and its revision note (`CrewAvatarPopout.tsx`, the `revision-textarea-wrap` div: hide; the note is kept). The avatar window stays a layer of its own: the first Escape from inside one of its forms closes the form, the next one from inside the window closes the window. Not layers: always-shown fields (the composer, Info settings, Lessons start), views without input (memory node detail, Reassign list), forms with no dismiss control (the owned-steps repair editors, the A2UI and capability cards) and an opener outside its layer. While a call is live, `closeOnEscape` is false. Escape in the composer closes the room, and the draft is kept. | A capture listener on `document` runs before React's root listener. 1a's hook ignores a `defaultPrevented` Escape (1a section 4.7). This is the innermost-layer-first rule of nested dismissable layers, with no new dependency. During a call an accidental Escape must not drop the call surface. |
| S2-D7 | **Focus return.** The room keeps 1a's "return to the opener" rule. When the opener is gone, focus goes to the Conversations control (`id="hxi-conversations"`): the Crew pill in 2a, and the Conversations item of the band in 2b. If that control is not rendered (the pill hides during global chat until 2b), nothing is focused. | APG dialog guidance: return to an element that "supports the logical workflow". A room is a conversation, and Conversations is where the Captain picks the next one. |
| S2-D8 | **URL contract.** | |
| | - **Open and close.** While a crew room (no thread override) is open, the hash carries `view=crew&agent=<id>`, written with `history.replaceState`. On close, and on switching to a group room, the host removes `view` and `agent`, but only when `view` is `crew`. | `replaceState` fires no `hashchange` and adds no history entry, so Back is unchanged. |
| | - **Other segments.** Every other segment, `desktop` and `compact` included, is kept verbatim and in order. | Keeps F15 out of reach. |
| | - **Typed links.** On `hashchange`, the legacy reader and the crew reader both run. A typed crew link opens a known agent at once. | |
| | - **Reload.** Unchanged from slice 1: the link waits for the roster. | |
| | - **Stale links (F20).** When the crew reader decides `unknown_agent`, the crew keys are removed. | |
| | - **Ids that cannot be linked.** An id that fails slice 1's link rule, or that contains `compact` or `desktop` (any case) in its encoded form (the form the hash carries), is never written, and Copy link is not offered for it. A gate that screens a value screens the form its consumer reads (here the encoded hash, lowercased, `entryRoute.ts:9`), and every change to the codec is checked against the hash readers: `deepLinkView.ts:48-50`, `destinations.ts:86-91`, `entryRoute.ts:8-12` and `roomUrl.ts:57-58`. | `entryRoute.ts:9-11` would reroute the shell on reload (F15, slice 3). It lowercases the whole hash, so an encoded byte can start the word: `%C2%ACompact` holds `compact`, `%2Compact` (the id `,ompact`) holds it too, and `%3Desktop` (the id `=esktop`) holds `desktop`. |
| S2-D9 | **A room link is `<origin><pathname>#view=crew&agent=<encoded id>`.** It is copied with the room's **Copy link** control (rooms the address bar can carry: no thread override, so no group room, task room, or default 1:1 opened from Chats). Success is shown ("Link copied", 1.5 s, `role="status"`) only after `writeText` resolves. When the clipboard is unavailable (not a secure context, as on a LAN `http` address) or refuses, a read-only, selected field shows the link and says "Press Ctrl+C to copy". | It is a presentation link to an identity, not a capability. It grants nothing the opener's HXI could not already reach. No server-side link is needed, so no backend ask. The success rule is #1360's "no celebration of unverified success". `ConnectPhoneCard.tsx:70-72` breaks it (F28). |
| S2-D10 | **No group-room link in slice 2.** A `room` reference opens as given (S1-D2). A pasted stale thread id would open an empty room. | Slice 3, with a thread-existence check (F29). |
| S2-D11 | **No `tab` in `DestinationRef` in slice 2.** This revises S1-D1's plan. | No slice-2 consumer. A tab reference needs a store field and pending intent for the Lessons tab, which appears asynchronously. The room already keeps its tab across a close. |
| S2-D12 | **Versioned presentation state: the scheme is decided now and built with its first consumer, #1363 slice 3's "restored-layout migration".** Slice 2 writes no key. This revises S1-D5's "slice 2". The scheme: | Slice 2's only navigation state is the address (S2-D8). A helper with no consumer is an unused library (#1142 acceptance line 1). Recording the scheme now settles B4. |
| | - **Key names.** `probos.<surface>.<name>.v<N>`. | |
| | - **Values.** JSON, read through a per-key validator. A missing, unparsable or invalid value gives the default and never throws. | |
| | - **Migration** is additive. When `.vN` is absent, read the legacy key, validate it, write `.vN` and leave the legacy key. A later cleanup slice removes legacy keys. | |
| | - **Reset.** A presentation reset deletes only `probos.*.v*` and the listed legacy layout keys. It never touches `hxi_chat_history` or any user-content key. | |
| S2-D13 | **The palette keeps listing every crew member** (S1-D4 stands). | "Direct access to the crew" (#1360). Open rooms are what Conversations lists. |
| S2-D14 | **Taxonomy (built in 2b).** The destinations are **Crew**, **Conversations**, **Work**, **Knowledge** and **Settings**, plus the existing **BRIDGE** launcher as the attention destination at the top right: | #1363: "names distinguish crew, conversations, work, knowledge, attention and settings while retaining ship/department context". "Crew" is the issue's word and the ship's; "People" is dropped. Each destination opens a surface that exists today, so there is no new store and no unused registry. |
| | - **Crew**: the roster, by department, with presence. A row opens that crew member's room. | |
| | - **Conversations**: Chats, the 1:1 and group rooms. | |
| | - **Work**: the Work Board stage. | |
| | - **Knowledge**: Ship's Records. | |
| | - **Settings**. | |
| | Today's other panels stay where they are, in their Bridge stations and the palette: Personnel, Metrics, Notebooks, Explorer, System, the Locker, MCP, the workstations and the game. | |
| S2-D15 | **First-run state (2b): unchanged.** The canvas with the orbs, nothing open, and the band showing the five names. A keyboard user reaches the band by Tab from the top of the page (it is the first `nav` landmark), moves between items with Tab, and opens one with Enter or Space. Below 900 px the five names fold into one **Navigate** disclosure. | The canvas is the home (#1360: keep the orbs). The APG disclosure-navigation pattern is the recommended site navigation; `role="menu"` is for composite widgets. |

**Captain conditions.** None is met. Every decision is presentation, navigation or accessibility inside the #1360 direction. None weakens a control, widens an authority or touches the backend. None reverses a recorded Captain decision. **The one he is most likely to overrule is S2-D2's width rule for the Bridge** ("keep the Bridge open beside the room at every width" or "always close it"). It is one constant, `BRIDGE_SIDE_BY_SIDE_MIN_WIDTH`.

---

## 4. Contracts

### 4.1 `ui/src/navigation/host.ts` (new)

```ts
type StoreHook = typeof import('../store/useStore').useStore;            // type-only, as deepLinkView.ts:16
type SettingsHook = typeof import('../store/useSettingsStore').useSettingsStore;
import type { HXIState } from '../store/useStore';
import type { SettingsState } from '../store/useSettingsStore';
import { resolveProfileThreadId } from '../components/profile/profileThreadResolution';

export type HostSurface = 'room' | 'bridge' | 'conversations' | 'crew' | 'wardroom' | 'knowledge' | 'settings';
export const HOST_SURFACES: readonly HostSurface[] =
  ['room', 'bridge', 'conversations', 'crew', 'wardroom', 'knowledge', 'settings'];
/** 380 px Bridge + 420 px room or docked Ward Room (S2-D2). */
export const BRIDGE_SIDE_BY_SIDE_MIN_WIDTH = 800;
/** The focus anchor for a room whose opener is gone (S2-D7). */
export const CONVERSATIONS_LAUNCHER_ID = 'hxi-conversations';

export interface HostView {
  room: string | null;          // `${activeProfileAgent}\n${activeProfileThreadId ?? ''}`, or null when no room
  roomInMeeting: boolean;
  bridge: boolean; conversations: boolean; crew: boolean; wardroom: boolean; knowledge: boolean;
  settings: boolean; settingsDraft: boolean;
  stage: HXIState['mainViewer']; hasBuilds: boolean;
}
export function roomMeetingActive(state: Pick<HXIState,
  'activeProfileAgent' | 'activeProfileThreadId' | 'threadIdByAgent' | 'chatThreads'>): boolean;
export function roomKeyOf(agentId: string | null, threadId: string | null | undefined): string | null; // `${agentId}\n${threadId ?? ''}`, null without an agent; viewOf's room and the room's link feedback both use it
export function viewOf(main: HXIState, settings: SettingsState): HostView;
export function openedSurfaces(prev: HostView, next: HostView): HostSurface[];
export function surfacesToClose(prev: HostView, next: HostView, viewportWidth: number): HostSurface[];
export interface ShellHostDeps { store: StoreHook; settings: SettingsHook; viewportWidth: () => number }
export function installShellHost(deps: ShellHostDeps): () => void;
```

| Function | Behaviour |
|---|---|
| `roomMeetingActive` | `false` when `activeProfileAgent` is null. Otherwise the thread is `resolveProfileThreadId(undefined, activeProfileThreadId, threadIdByAgent, activeProfileAgent)` (`profileThreadResolution.ts:12-18`), and the result is the truthiness of `metadata.meeting_active` on that thread in `chatThreads` (`!!`, so `1` and `"false"` count as a call). This is the same signal, read the same way, as the call control (`ProfileChatTab.tsx:953-955`, truthiness at `:954` and `:964`; `GroupChatHeader.tsx:54`; `CallMenu active={meetingActive}` at `:2448-2449`). |
| `viewOf` | Reads only the listed fields: `wardRoomOpen`, `chatsOpen`, `crewManifestOpen`, `knowledgeBrowserOpen`, `bridgeOpen`, `mainViewer`, `missionControlTasks?.length`, settings `open` and `draftCount`. |
| `openedSurfaces` | Returns, in `HOST_SURFACES` order: each boolean surface that went from false to true, plus `room` when `next.room !== null && next.room !== prev.room`. |
| `surfacesToClose` | 1. `opened = openedSurfaces(prev, next)`. |
| | 2. If `opened.length === 1`: |
| | - `slot` is `['room','conversations','crew','wardroom','knowledge','settings']`, plus `'bridge'` when `viewportWidth < BRIDGE_SIDE_BY_SIDE_MIN_WIDTH`. |
| | - If `opened[0]` is in `slot`, close each other surface in `slot` that is open in `next`. Skip `settings` when `next.settingsDraft`, and skip `room` when `next.roomInMeeting`. |
| | 3. Independently, the stage rule (S2-D3): if `next.stage !== prev.stage && next.bridge`, and not (`prev.stage === 'kanban' && next.stage === 'work' && !next.hasBuilds`), add `'bridge'`. |
| | 4. Return the result deduplicated, in `HOST_SURFACES` order. |
| `installShellHost` | Compute `prev = viewOf(...)` once. Subscribe to both stores. On each notification: compute `next`, then `toClose = surfacesToClose(prev, next, deps.viewportWidth())`, then **set `prev = next` before acting**, so nested notifications compare against the updated view. Then run each close: |
| | - `room`: `minimizeAgentProfile()` |
| | - `bridge`: `store.setState({ bridgeOpen: false })` |
| | - `conversations`: `closeChats()` |
| | - `crew`: `closeCrewManifest()` |
| | - `wardroom`: `closeWardRoom()` |
| | - `knowledge`: `closeKnowledgeBrowser()` |
| | - `settings`: `settings.getState().closeSettings()` |
| | It returns a cleanup that unsubscribes both. It never calls any other action and never writes any other field; it calls no record setter, and `minimizeAgentProfile` clears the record as it always has (S2-D5). |

Head comment, like `deepLinkView.ts:1-11`: pure and dependency-injected; the table is the single source of the one-at-a-time rule; the #1373 order holds because the host only reacts to committed opens.

### 4.2 `ui/src/navigation/roomUrl.ts` (new)

```ts
type StoreHook = typeof import('../store/useStore').useStore;
import type { HXIState } from '../store/useStore';
import type { DestinationOutcome } from './destinations';

export function crewHash(hash: string, agentId: string | null): string;
export function hashHasCrewView(hash: string): boolean;
export function isLinkableCrewId(id: string): boolean;
export function crewRoomIdOf(state: Pick<HXIState, 'activeProfileAgent' | 'activeProfileThreadId'>): string | null;
export function buildCrewRoomLink(loc: { origin: string; pathname: string }, agentId: string): string | null;
export interface UrlDeps {
  location: { hash: string; pathname: string; search: string };
  history: { state: unknown; replaceState(data: unknown, unused: string, url?: string): void };
}
export function writeHash(deps: UrlDeps, nextHash: string): void;
export function installRoomUrlSync(deps: UrlDeps & { store: StoreHook }): () => void;
export function installHashNavigation(deps: {
  target: { addEventListener(t: 'hashchange', l: () => void): void; removeEventListener(t: 'hashchange', l: () => void): void };
  location: { hash: string };
  apply: (hash: string) => () => void;
  initial?: () => void;
}): () => void;
export function onCrewLinkOutcome(deps: UrlDeps): (outcome: DestinationOutcome) => void;
export function installAddressReaders(deps: UrlDeps & { target: <as installHashNavigation's target>; store: StoreHook; settings: SettingsHook }): () => void;
```

| Function | Behaviour |
|---|---|
| `crewHash` | Strip one leading `#` and split on `&`. Drop empty segments and every segment whose key is `view` or `agent`, but only when `agentId` is non-null or the dropped `view` is `crew`. A segment's key is read as a reader reads it: the text before the first `=`, percent-decoded as `new URLSearchParams` decodes it (which does not throw on a bad escape), then lowercased, so `%61gent` and `VIEW` count. Only the first segment of the input (index 0, empty segments counted) loses a leading `?`: it is read as `new URLSearchParams(segment)`, every later one as `new URLSearchParams('&' + segment)`, so a later `?view=wardroom` is the key `?view`, not `view`, and is kept. When `view` is not `crew` and `agentId` is null, return the input unchanged. When `agentId` is non-null, append `view=crew` and `agent=${encodeURIComponent(agentId)}`. Return `'#' + segments.join('&')`, or `''` when no segment remains. If the first kept segment was not the first of the input and starts with `?`, put one empty segment in front of it (`'#&' + ...`): a reader strips the `?` of the first segment only, so without it the kept segment would be read as an owned key (`#view=crew&?view=wardroom&agent=a1` becomes `#&?view=wardroom`, never `#?view=wardroom`, which a reader reads as `view=wardroom`). Every kept segment keeps the key and value a reader gave it, in the same order. Bare segments such as `desktop` stay bare (no `=` added). |
| `hashHasCrewView` | `new URLSearchParams(stripped).get('view')?.toLowerCase() === 'crew'`. |
| `isLinkableCrewId` | `validCrewLinkId(id)` (section 4.3) and the id is well-formed UTF-16: no lone surrogate, tested with a regex that has no lookbehind (`/[\uD800-\uDBFF](?![\uDC00-\uDFFF])\|(?:^\|[^\uD800-\uDBFF])[\uDC00-\uDFFF]/`), because the UI `lib` is ES2020 (`ui/tsconfig.json:5`), where `isWellFormed()` is not typed, and `encodeURIComponent` throws on a lone surrogate. No lookbehind: `ui/vite.config.ts` sets no `build.target`, so Vite 6 builds for `['es2020', 'edge88', 'firefox78', 'chrome87', 'safari14']`, a lookbehind needs Safari 16.4, and the regex runs at module load. Then, in that order (the encoding must follow the well-formedness test), `!/compact\|desktop/i.test(encodeURIComponent(id))` (F15): the ENCODED id, because that is what the hash holds and what `resolveEntryTarget` lowercases, and a percent-encoded byte can supply the first letter of the word (`'\u00ACompact'` encodes to `%C2%ACompact`, which holds `compact`). Every id that holds the word raw still holds it encoded. Slice 1's `validCrewLinkId` is unchanged. |
| `crewRoomIdOf` | `activeProfileThreadId === null ? activeProfileAgent : null`. |
| `buildCrewRoomLink` | `null` unless `isLinkableCrewId(agentId)`. Otherwise `${origin}${pathname}#view=crew&agent=${encodeURIComponent(agentId)}`. |
| `writeHash` | If `nextHash` equals `location.hash`, or both are empty, do nothing. Otherwise `history.replaceState(history.state, '', pathname + search + nextHash)`. |
| `installRoomUrlSync` | Track `prevId = crewRoomIdOf(initial)` and do **nothing** at install (the boot deep link must not be stripped before it decides). On each change of `crewRoomIdOf`: |
| | - a linkable id: write `crewHash(location.hash, id)`; |
| | - otherwise, when `hashHasCrewView(location.hash)`: write `crewHash(location.hash, null)`. |
| | It returns the unsubscribe. |
| `installHashNavigation` | `initial` is the starting value of `cleanup` (the boot application's cleanup; nothing when omitted). On `hashchange`, call the current cleanup, then `cleanup = apply(location.hash)`. It returns a function that removes the listener and calls the current cleanup (`initial` when no `hashchange` came). |
| `onCrewLinkOutcome` | Returns `(o) => { if (o === 'unknown_agent' && hashHasCrewView(location.hash)) writeHash(deps, crewHash(location.hash, null)); }`. |
| `installAddressReaders` | App's merged effect, moved unchanged (the Architect, 2026-12-04, after the M2+M3 review round 1): `installHashNavigation({ target, location, initial: applyCrewDeepLink(location.hash, { store }, onCrewLinkOutcome(deps)), apply: (hash) => { applyDeepLinkView(hash, { store, settings }); return applyCrewDeepLink(hash, { store }, onCrewLinkOutcome(deps)); } })`, returning its function. App's effect and 6.5-9 both call it, so the case runs the code App runs. |

### 4.3 `ui/src/navigation/destinations.ts` (slice 1's file, two additive changes)

- Slice 1 built its id rule as the private `isAgentId` (`destinations.ts:71-74`: non-empty, at most 128 characters, equal to its `trim()`, free of `[\u0000-\u001f\u007f]`), called by `parseCrewDeepLink` at `:90`. Rename it to `export function validCrewLinkId(id: string): boolean` and update that one call (no other reference exists in `ui/`). Its behaviour does not change, and slice 1's tests 6.1-14 to 6.1-16 must pass unchanged.
- `applyCrewDeepLink(hash, deps, onOutcome?: (outcome: DestinationOutcome) => void)` calls `onOutcome` exactly once, with `openDestination`'s result, whenever it decides: at once (`:104-106`), or in the deferred microtask (`:114-116`, only while `phase === 'decided'`). It is never called when parsing gives `null` or when the cleanup ran first. Slice 1's tests 6.1-19 to 6.1-24 pass unchanged, because they omit the argument.

### 4.4 `ui/src/components/ui/clipboard.ts` (new)

```ts
/** True only when the browser confirmed the write (#1360: no unverified success). */
export async function copyText(text: string): Promise<boolean>;
```
It returns `false` when `!window.isSecureContext` or when `navigator.clipboard?.writeText` is not a function. Otherwise it awaits the write and returns `true`. It returns `false` when the write rejects (log-and-degrade, no throw).

### 4.5 The room (`components/profile/AgentProfilePanel.tsx`, as slice 1 leaves it)

- Above the `if (!agentId || !agent) return null;` line (`:387`), with slice 1's lifecycle block (`:368-385`):
  - `const roomInMeeting = useStore(roomMeetingActive);`
  - the link state, described below.
- Slice 1's `useOverlayLifecycle({... closeOnEscape: false ...})` (`:379-385`; the option and its comment are `:384`) becomes:
  - `closeOnEscape: !roomInMeeting`;
  - `fallbackFocus: () => document.getElementById(CONVERSATIONS_LAUNCHER_ID)`.
- **Copy link.** It is rendered only when the address bar would carry the room: `crewRoomIdOf(state)` (`roomUrl.ts:70-71`, the address sync's own test, so no thread override) is not null and `buildCrewRoomLink(window.location, <that id>)` is not null. A group, a task room and any room opened with a thread override (an agent's default 1:1 opened from Chats included) have no Copy link (F63). It is placed first in the title-bar control group (the `div` at `:493`), so before **Design avatar** (`:494`) and **Minimize** (`:702-713`). It is 1a's `IconButton`, `label="Copy link to this room"` and `title="Copy link"`, with an inline 14 px link glyph (two linked rounded rectangles, `stroke="currentColor"`, as the vision-refresh glyph at `:695-697`). On click, `copyText(link)`:
  - `true`: `linkState = {roomKey, kind: 'copied'}`, cleared after 1500 ms (the `ArtifactViewer.tsx:114-124` timing). `roomKey = roomKeyOf(activeProfileAgent, activeProfileThreadId)` (another agent or thread is another room). An effect keyed on `roomKey` clears the timer and the state and bumps a write generation (a ref) on each room change and on unmount; each click bumps it too. After `await copyText(link)` the handler returns when the generation moved, before touching the timer or the state.
  - `false`: `linkState = {roomKey, kind: 'manual', url: link}`.
- **The link row.** It sits directly under the title bar, above the `visionError` row (`:730`), only while `linkState?.roomKey === roomKey` (the field's focus effect uses the same test; with no thread override the link depends on the agent alone, so the room key decides it):
  - `copied`: `<span role="status">Link copied</span>`;
  - `manual`: `<input readOnly aria-label="Room link" value={url}>`, focused and selected when it appears, followed by `<span>Press Ctrl+C to copy</span>` and an `IconButton label="Dismiss room link"` that clears the state.

  Style: the `visionError` row's padding and font size, colour `#a0a0b8`.

### 4.6 `components/IntentSurface.tsx`

The Crew pill (the `button` at `:1021-1024`, inside `{!active && (` at `:1020`) gains `id={CONVERSATIONS_LAUNCHER_ID}`, imported from `../navigation/host`. Nothing else in the file changes in 2a.

### 4.7 What 2a consumes from slice 1 and 1a (M0 checks each; fail closed)

| Anchor (as merged; read at `1dda87fb`) | Exact form 2a relies on |
|---|---|
| Slice 1: `navigation/destinations.ts` | `export type DestinationRef` (`:20-22`), `DestinationOutcome = 'opened' \| 'unknown_agent'` (`:25`), `openDestination(ref, deps)` (`:41`), `parseCrewDeepLink(hash)` (`:85-91`), `applyCrewDeepLink(hash, deps): () => void` (`:101-122`). The id rule is the private `isAgentId` (`:71-74`), called at `:90` (4.3). |
| Slice 1: `navigation/navigate.ts` | `navigate(ref): DestinationOutcome` (`:5-7`) |
| Slice 1: the room lifecycle block (`AgentProfilePanel.tsx:368-385`) | `useOverlayLifecycle({ open: Boolean(agentId && agent), onClose: () => useStore.getState().closeAgentProfile(), containerRef: roomRef, initialFocusRef: roomFocusTargetRef, closeOnEscape: false })` (`:379-385`), above the `return null` line (`:387`); its handler on the room root, `onKeyDown={roomLifecycle.onKeyDown}` (`:423`); `CrewAvatarPopout` rendered inside that root (`:811`) |
| Slice 1: `App.tsx` | `useEffect(() => applyCrewDeepLink(window.location.hash, { store: useStore }), []);` (`:99`), directly after the legacy reader effect (`:93-95`). M2 replaces this line with the merged effect (section 5, Section 2). |
| Slice 1 tests | `AgentProfilePanel.focus.ad1308.test.tsx` case 7 ("Escape inside the room does not close it", `:192`); `e2e/ad1308-crew-room.spec.ts` test 4 ("the opened room stays inside the viewport and Escape in the composer does not close it", `:239-268`); `playwright.ad1308.config.ts` on port 5195 (`:3`) |
| 1a: `components/ui/overlay.ts` | `fallbackFocus?: () => HTMLElement \| null` (`:10`) and `closeOnEscape?: boolean` (`:12`, default `true` at `:61`). The Escape branch (`:105-110`) returns when `!open \|\| !closeOnEscape \|\| event.key !== 'Escape' \|\| event.defaultPrevented`, else calls `preventDefault`, `stopPropagation` and `onClose`; the callback is rebuilt on each `closeOnEscape` change (deps `:110`). `fallbackFocus` is read at close (`:64,68,76`). `restoreFocus` (`:29-38`) acts only when focus is on `body` or inside the surface, and prefers an opener that is connected and outside any `[inert]` subtree. |
| 1a: `components/ui/IconButton.tsx` | `IconButton({ label, children, ...rest })` (`:3,8-14`); `label` becomes `aria-label`; `title` passes through to `Button` only when given |
| 1a: `bridge/BridgeLauncher.tsx` | `BRIDGE_PANEL_ID = 'bridge-panel'` (`:4`); the panel (`BridgePanel.tsx:345`) spreads `closedSurfaceProps(open)` (`:350`; `overlay.ts:120-122`), so it carries `inert` and `aria-hidden="true"` when closed |
| 1a and 1b: `playwright.ad1202.config.ts` | port 5193 (`:3`); `testMatch` `/ad1202-bridge-(shell\|stations)\.spec\.ts/` (`:11`, widened by 1b) |

---

## 5. Implementation sections

### Section 1 (M1): the pure core

New files, exactly as in 4.1, 4.2 and 4.4:
- `navigation/host.ts`, `navigation/roomUrl.ts`, `components/ui/clipboard.ts`;
- tests 6.1, 6.2 and 6.6's `copyText` cases.

In `navigation/destinations.ts`: the two changes of 4.3, with tests 6.3.

### Section 2 (M2): wiring in `App.tsx`

Slice 1's crew deep-link effect (`App.tsx:99`) is replaced by one merged effect, the single owner of the crew link: it applies the boot hash with the outcome callback and passes that application's cleanup to `installHashNavigation` as `initial`, so the first `hashchange` (or the unmount) cancels a boot link still waiting for the roster. The host and sync effects follow it. Placed first, the merged effect keeps today's order: the boot application runs before `installShellHost` and `installRoomUrlSync` subscribe. Each effect is in arrow form with no `return (` followed by a newline (`App.bf710.test.tsx:62` anchors on that). The legacy reader's boot call (`applyDeepLinkView`, `App.tsx:93-95`) is unchanged. The effect's argument is the exported `installAddressReaders({ target, location, history, store, settings })` in `navigation/roomUrl.ts` (4.2: the block moved unchanged), so App and 6.5-9 run the same code.

```text
SEARCH
  useEffect(() => applyCrewDeepLink(window.location.hash, { store: useStore }), []);
REPLACE
  /* AD-1308 S2a: the crew link at boot and when typed into the address bar (S2-D8). One owner:
     the boot application's cleanup is the first one the hashchange reader calls. */
  useEffect(() => installAddressReaders({
    target: window, location: window.location, history: window.history,
    store: useStore, settings: useSettingsStore,
  }), []);
  /* AD-1308 S2a: one place at a time (S2-D1..D5). */
  useEffect(() => installShellHost({
    store: useStore, settings: useSettingsStore, viewportWidth: () => window.innerWidth,
  }), []);
  /* AD-1308 S2a: the address follows the crew room (S2-D8). */
  useEffect(() => installRoomUrlSync({ store: useStore, location: window.location, history: window.history }), []);
```

Imports: `installShellHost` from `./navigation/host`, and `installRoomUrlSync` and `installAddressReaders` from `./navigation/roomUrl`. The import of `applyCrewDeepLink` (App no longer calls it) goes; `applyDeepLinkView` stays for the legacy boot effect.

### Section 3 (M3): the room, the Escape layers, the anchor

`ProfileChatTab.tsx`, both menus. The change for the mic menu (`:685-694`):

```text
SEARCH
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMicMenuOpen(false);
    };
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, [micMenuOpen]);
REPLACE
    // AD-1308 S2a (S2-D6): capture phase, so this runs before React's root listener; preventDefault
    // tells the crew room's Escape (AD-1202 overlay hook) that this Escape closed the menu, not the room.
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { event.preventDefault(); setMicMenuOpen(false); }
    };
    document.addEventListener('pointerdown', onPointerDown);
    document.addEventListener('keydown', onKeyDown, true);
    return () => {
      document.removeEventListener('pointerdown', onPointerDown);
      document.removeEventListener('keydown', onKeyDown, true);
    };
  }, [micMenuOpen]);
```

Make the same change at `:706-715` for `setScreenMenuOpen` and `[screenMenuOpen]`. The pointer listeners are unchanged.

`profile/CallMenu.tsx:76-82`, the same change:

```text
SEARCH
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false); };
    document.addEventListener('pointerdown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('pointerdown', onDown);
      document.removeEventListener('keydown', onKey);
    };
REPLACE
    // AD-1308 S2a (S2-D6): capture + preventDefault, so the crew room's Escape leaves the room open.
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') { e.preventDefault(); setOpen(false); } };
    document.addEventListener('pointerdown', onDown);
    document.addEventListener('keydown', onKey, true);
    return () => {
      document.removeEventListener('pointerdown', onDown);
      document.removeEventListener('keydown', onKey, true);
    };
```

`profile/CrewAvatarPopout.tsx`: the portalled root `div` (`:218-220`, `role="dialog"`) gains:

```tsx
      onKeyDown={(e) => {
        // AD-1308 S2a (S2-D6): the avatar window is portalled, but React still bubbles its keys to the
        // crew room. Close only this window.
        if (e.key === 'Escape' && !e.defaultPrevented) { e.preventDefault(); e.stopPropagation(); onClose(); }
      }}
```

`AgentProfilePanel.tsx`: section 4.5.
- Import `roomMeetingActive` and `CONVERSATIONS_LAUNCHER_ID` from `../../navigation/host`, `buildCrewRoomLink` from `../../navigation/roomUrl`, `copyText` from `../ui/clipboard` and `IconButton` from `../ui/IconButton`.
- Keep every hook above the `return null` line.
- Keep the `ProfileChatTab` element free of `>` inside its props (`AgentProfilePanel.ad1074a.test.tsx:14`).

`IntentSurface.tsx`: section 4.6.

### Section 4 (M4): the browser spec and the spec-step change

- Section 9's config pair and spec.
- The step change in `conversation-viewport.spec.ts` (5.5, row 3).

### 5.5 Pin changes (update, never delete a test; record the reason inline)

| # | File and case | Before | After | Reason (write it in the file) |
|---|---|---|---|---|
| 1 | `components/profile/__tests__/AgentProfilePanel.focus.ad1308.test.tsx` case 7 (slice 1, `:192`) | "Escape inside the room does not close it" | "Escape inside the room closes it and returns focus to the opener" | `// AD-1308 S2a (S2-D6): F18 settled; Escape closes the room unless an inner layer took it.` |
| 2 | `e2e/ad1308-crew-room.spec.ts` test 4 (slice 1, `:239-268`; the assertions `:262-267`) | Escape in the composer leaves the region visible | Escape in the composer closes the region, and `activeProfileAgent` is null; the test's title ends "closes it" now (it said "does not close it", the opposite of its assertion) | the same comment |
| 3 | `e2e/conversation-viewport.spec.ts:281` (the baseline test, 1440 px) | `await roster.getByText('x', { exact: true }).click();` | the line is removed; `:282` (`SHIP'S COMPLEMENT` count 0) stays and now proves the host closed the roster when Alpha's room opened | `// AD-1308 S2a (S2-D2): opening a room closes the roster; the roster's own close is no longer needed here.` |

`:278` ("Close Bridge") is **not** changed. The baseline runs at 1440 px, where the Bridge stays open beside the roster (S2-D2). Check it at M4. If it fails, stop: that is a finding, not a pin to edit. The same baseline test is already red on main at `:387` (#2034 F35a: two startup reads missing from its denied-read pin; 1b section 25c item 6 measured 70 passed, 1 failed). 2a does not repair it: at M4 that test must fail at `:387` and nowhere earlier, which shows that `:278-282` passed.

Slice 1's spec test 1 keeps its steps and assertions, but its comment at `ad1308-crew-room.spec.ts:215` ("Escape does not close the room (S1-D6)") is no longer true: reword it in the same M4 step (comment only, `// AD-1308 S2a: Escape also closes the room (S2-D6); this test closes it from the Close control.`).

Every other existing assertion passes unchanged. In particular:
- `CallMenu.test.tsx:65` dispatches `keyDown` on `document` itself, and a capture listener on the target fires at target.
- `AgentProfilePanel.test.tsx:87` (Escape closes the artifact drawer, not the room: `ArtifactDrawer.tsx:321-326` stops it).
- `AgentProfilePanel.threadKeyed.test.tsx:204-216` (the Bridge and the room open together; no host without `App`).
- `LessonRecordings.test.tsx:351` and `AddParticipantPopover.test.tsx:116`.

---

## 6. Vitest tests (named cases)

### 6.1 `ui/src/navigation/__tests__/host.ad1308s2.test.ts` (22, pure)

`view(overrides)` builds a `HostView` with everything closed, `stage: 'canvas'` and `hasBuilds: false`.

surfacesToClose, slot:

1. `opening Conversations closes an open room, roster, Ward Room, Knowledge and Settings`.
2. `opening the room closes Conversations and the roster`.
3. `switching the room from one agent to another counts as an open and closes the roster`.
4. `opening a group thread in the same host (thread changes) counts as an open`.
5. `closing the room (identity to null) closes nothing`.
6. `two surfaces opening in one update close nothing`.
7. `Settings with a draft is never closed`.
8. `Settings without a draft is closed`.
9. `a room with a live call is never closed`.

The Bridge and the width:

10. `at 1440 the room opening leaves the Bridge open`.
11. `at 799 the room opening closes the Bridge`.
12. `at 800 exactly the Bridge stays (the threshold is inclusive for side by side)`.
13. `at 799 opening the Bridge minimizes the room`.
14. `at 1440 opening the Bridge closes nothing`.

The stage rule:

15. `canvas to work with the Bridge open closes the Bridge, at 1440`.
16. `kanban to work with no builds (the ViewSwitcher fallback) leaves the Bridge`.
17. `kanban to work with builds closes the Bridge`.
18. `a stage change never closes the room or another slot surface`.

viewOf, roomMeetingActive and the installer:

19. `roomMeetingActive reads meeting_active on the resolved thread (override first, then the 1:1 slot)`. The signal is truthiness, as the call control reads it: a truthy non-boolean (`1`, `"false"`) is a call.
20. `installShellHost on real stores: openChats() with a room open minimizes it (activeProfileAgent null, conversation minimized true)`. Use `useStore` and `useSettingsStore` with `getInitialState`. Reset in `afterEach`. Then seed an open room (`activeProfileAgent: 'a1'`, `activeProfileThreadId: null`) and the open roster in one `setState` (two opens close nothing), and call the real `openGroupChatThread('a1', 't1')`: the roster closes and the room stays open (the thread is part of the room's identity).
21. `installShellHost calls no record setter; the room's minimize clears the record as it always has`. Seeded with a non-null `notificationNavigation`, at 390 and at 1440: (i) the host never calls `setNotificationNavigation` (a spy) and its only direct write is `{ bridgeOpen: false }`; (ii) the record is cleared only by the room's minimize; (iii) a `pending` record with the Bridge open makes the host close nothing. It never writes `activeThreadId` or `chatDrafts` (a `subscribe` spy records every changed key).
22. `the cleanup unsubscribes from both stores`.

### 6.2 `ui/src/navigation/__tests__/roomUrl.ad1308s2.test.ts` (14, pure)

crewHash:

1. `adds view=crew&agent= to an empty hash`.
2. `keeps #desktop bare and in front: #desktop -> #desktop&view=crew&agent=a1`.
3. `replaces an existing view=agents segment`. Encoded and upper-case keys are replaced too (`#%76iew=agents&%61gent=x` and `#VIEW=agents` give only the new pair), and a bad escape (`%zz=1`) is kept and does not throw. A later `?view=wardroom` is another key than `view` and stays (`#desktop&?view=wardroom&view=crew&agent=a1` with `a2` gives `#desktop&?view=wardroom&view=crew&agent=a2`); a first `?view=crew` is the owned key (`#?view=crew&agent=a1` gives `#view=crew&agent=a2`); and the empty-segment guard of case 4 holds when setting (`#view=agents&?view=wardroom` with `a2` gives `#&?view=wardroom&view=crew&agent=a2`, which `parseCrewDeepLink` reads as `a2`).
4. `removing (null) strips view and agent when view is crew, keeps desktop`. An encoded key is stripped too: `#desktop&view=crew&%61gent=a1` -> `#desktop`. A later `?`-led segment is kept (`#desktop&?view=wardroom&view=crew&agent=a1` -> `#desktop&?view=wardroom`), a first one is owned and goes (`#?view=crew&agent=a1` -> `''`), one that is first in the input stays first with nothing in front (`#?x=1&view=crew&agent=a1` -> `#?x=1`), and a kept `?`-led segment that would become the first one gets the empty segment in front (`#view=crew&?view=wardroom&agent=a1` and `#&?view=wardroom&view=crew&agent=a1` -> `#&?view=wardroom`: `parseViewTarget` reads that as no view, where it reads `#?view=wardroom` as `wardroom`). Only a leading `?` needs the guard: `#view=crew&x=a?b` -> `#x=a?b`.
5. `removing leaves a non-crew view untouched (#view=wardroom stays)`.
6. `encodes the id (a space becomes %20) and parseCrewDeepLink reads it back`.

isLinkableCrewId and buildCrewRoomLink:

7. `rejects ids containing compact or desktop in any case, and ids failing the link rule`. `'a\uD800'` (a lone surrogate) -> false, and `buildCrewRoomLink` returns `null` for it. The word is looked for in the ENCODED id: `'\u00ACompact'` (`%C2%ACompact`), `'\u00CDesktop'` (`%C3%8Desktop`) and `'x\u00ADESKTOP'` are refused, `'\u00ACompac'`, `'\u00CDesk'` and `'é'` are accepted, `resolveEntryTarget` (with `isPad` true, so that no hint answers `'mobile'`) reads the two refused links as `compact` and `desktop`, and answers `'mobile'` for every accepted id.
8. `buildCrewRoomLink gives origin + pathname + #view=crew&agent=<id>, or null`.

installRoomUrlSync (a recording `history` fake and a mutable `location`):

9. `does nothing at install, even with a crew link in the hash`.
10. `a crew room opening writes the hash once with replaceState`. Direct `writeHash` calls: a next hash of `'#'` over `location.hash` `''`, and `''` over `'#'`, write nothing (both are empty).
11. `closing strips the crew keys; switching to a group room strips them too`.
12. `an unlinkable id writes nothing and strips a previous crew link`.

installHashNavigation and onCrewLinkOutcome:

13. `hashchange calls apply with the new hash, and the previous cleanup first`. The `initial` cleanup runs before the first `apply`, and on teardown when no `hashchange` came.
14. `unknown_agent strips the crew keys; opened changes nothing`.

### 6.3 `ui/src/navigation/__tests__/destinations.outcome.ad1308s2.test.ts` (3)

1. `validCrewLinkId matches slice 1's parse rule on its boundary cases (128 passes, 129 fails, padded fails)`.
2. `applyCrewDeepLink calls onOutcome once with opened when the roster is present`. Inside `onOutcome`, assert that `openAgentProfile` has already been called (the report follows the open).
3. `deferred: onOutcome is called once with unknown_agent after the first non-empty roster, and never after cleanup`. A deferred `opened` (the agent is in the first non-empty roster) is reported the same way: inside `onOutcome`, `openAgentProfile` has already been called.

### 6.4 `ui/src/components/profile/__tests__/AgentProfilePanel.escape.ad1308s2.test.tsx` (17; cases 11, 12 and 14 in `AgentProfilePanel.escapeTabs.ad1308s2.test.tsx`, the same harness without the `ProfileWorkTab` and `ProfileInfoTab` mocks)

Harness: slice 1's 6.3 harness (the real `AgentProfilePanel`, heavy tabs mocked, an outside opener button), with the real `ProfileChatTab` where a case needs a menu. Stub `fetch` as `AgentProfilePanel.test.tsx:67-72`.

1. `Escape on the room heading closes the room and returns focus to the opener`.
2. `Escape in the composer closes the room and keeps the draft in the store`.
3. `with the mic menu open, Escape closes only the menu` (the real `ProfileChatTab`; the room stays open). The same case does the screen-share menu. Before each menu's Escape, a key that is not Escape (`a`) from its trigger returns `true` from `fireEvent.keyDown` (it was not cancelled) and leaves the menu mounted and the room open.
4. `with the call menu open, Escape closes only the menu`. Before the Escape, `a` from the call button is not cancelled and leaves the menu mounted and the room open.
5. `Escape inside the avatar window closes only the window` (render `CrewAvatarPopout` with an `onClose` spy inside the room's tree). The final Escape's `fireEvent.keyDown` returns false (the handler cancelled it).
6. `Escape in the Lessons delete confirmation closes only the confirmation` (the `ProfileLessonsTab.test.tsx:10-146` setup).
7. `with meeting_active on the room's thread, Escape does not close the room`.
8. `an opener removed before close: focus goes to #hxi-conversations when it is rendered`.
9. `no opener and no #hxi-conversations: focus stays on body and nothing throws`.
10. `New Chat opened from Add people takes one Escape from Cancel new chat, from Start chat and from a removable chip; the room stays open` (each step reopens it; `keyDown` returns false).
11. `the Work tab's create-task form and template picker each take one Escape; the next closes the room` (the create form keeps its typed title on reopen; the picker goes variables -> list -> closed). At the picker's list stage, before its Escape, `a` from a template button is not cancelled and leaves the picker mounted and the room open.
12. `Escape in the voice revision note hides only the note and keeps its text`.
13. `New Chat yields an Escape that an earlier claimant already cancelled: it closes on the next one`. The device is a capture-phase `document` keydown listener, registered by the test, that cancels Escape the way the mic, share and call menus do while open; the claimed Escape leaves the modal and the room open.
14. `the create-task form, the template picker and the voice revision note yield an Escape that an earlier claimant already cancelled` (the same device; each then closes on the next Escape).
15. `Escape in the avatar editor cancels only the editor; the next closes only the window` (from a form field and from Cancel; the window and the room stay after the first Escape). From each of the two, before its Escape, `a` is not cancelled and leaves the editor, the window and the room open.
16. `Escape in the avatar revision note hides only the note and keeps its text` (the window and the room stay; the note reopens with its text).
17. `the avatar editor and revision note yield an Escape that an earlier claimant already cancelled` (the device of case 13).

### 6.5 `ui/src/navigation/__tests__/hostPaths.ad1308s2.test.tsx` (10, the crossing test)

Harness: the real `IntentSurface` (which mounts `BridgePanel` and `BridgeNotifications`), `AgentProfilePanel`, `ChatsPanel` and `CrewRosterPanel`, with `installShellHost` installed in `beforeEach` and cleaned up in `afterEach`. Take the notification fixture, the `fetch` stub for the context read and the hydration path from `BridgeNotifications.test.tsx` (locate by grep). Set `window.innerWidth` per case and restore it.

1. `#1373 order at 390: the card opens the room, then the Bridge closes, and the navigation record is written after the open` (`notificationNavigation.destination` equals the room; `bridgeOpen` false; the card reads "Room context opened.").
2. `#1373 at 1280: the same journey leaves the Bridge open`.
3. `a pending card open cancels when the Captain opens Chats at 390` ("Context opening cancelled. Retry to open it from this view."; no room opened).
4. `the roster row opens the room and the roster closes`.
5. `Chats opens a room and the host has closed Chats by the time the open is announced` (a store subscriber registered after the host reads `useStore.getState().chatsOpen` at the first notification with the room open: false; at the end Chats is closed, the room is the group, no error. ChatsPanel's own trailing `close()` is not counted).
6. `Settings with a draft stays open when a room opens through navigate`.
7. `Operations Expand at 1440 sets the Work stage and closes the Bridge` (`stations.tsx:154`).
8. `minimized by the host, the room's conversation keeps its draft and reopens through navigate with the same text`.
9. `a boot crew link cancelled by a hashchange opens nothing when the roster arrives`. Call `installAddressReaders` (the function App's merged effect calls) with `target: window`, with the hash `#view=crew&agent=a1` and an empty roster. Set the hash to `#desktop` and dispatch `hashchange`, then seed the roster with `a1`: no room opens and `activeProfileAgent` stays null.
10. `installAddressReaders reads only what it is given: the target, the location and the history`. A fake target, location and history (one `replaceState` spy). A link in the injected location opens the room, while the window's own hash and an event on the window change nothing. A boot link to an agent the roster lacks clears itself once the roster is known (one `replaceState`, the hash empty), and so does a typed one. A typed link is cancelled by the next `hashchange`; the same sequence without it opens the room. This pins what 6.5-9 cannot: the injection, the unknown-agent paths and the typed-link cancellation.

### 6.6 `ui/src/components/profile/__tests__/AgentProfilePanel.copyLink.ad1308s2.test.tsx` (10)

1. `copyText returns false outside a secure context and when clipboard is missing, true when writeText resolves, false when it rejects` (pure, `components/ui/clipboard.ts`).
2. `Copy link writes origin + pathname + #view=crew&agent=<id> and shows Link copied only after the write resolves` (a deferred promise proves the order).
3. `a rejected write shows the read-only Room link field, focused and selected, and no Link copied`.
4. `a group room has no Copy link control`.
5. `an agent id containing desktop has no Copy link control`.
6. `a Room link field does not survive a move to a group on the same host (another thread, no close in between)`. The group room's composer takes the focus the field had: the row is gone in the same commit as the move.
7. `a write from an earlier room, an earlier click, or a closed room that settles late changes nothing and arms no timer` (Beta's Link copied stays and still clears at 1500 ms).
8. `a task room (one crew participant, task_id set) opened through navigate({ kind: 'room', hostId, threadId }) has no Copy link; the same agent opened without an override has one`.
9. `no commit shows another room's status`. A React `Profiler` records each commit with the room it shows and whether a status (Link copied or the Room link field) is on screen; after a move to another host, to another thread of the same host, and after a close, no commit in a room other than the one the status was made in shows it.
10. `a pending status timer ends with the room`. `setTimeout` and `clearTimeout` spies tell the status timer by its 1500 ms delay (the panel arms other timers); a room change and a close each clear the timer that room's copy armed.

Total: 22 + 14 + 3 + 17 + 10 + 10 = **76**.

---

## 7. What jsdom proves and what only a browser proves

| Property | jsdom | Browser (section 9) |
|---|---|---|
| The rule table, the width and stage rules | yes (6.1) | the real width at 390, 768 and 1440 (spec 2) |
| The #1373 order with the real `BridgeNotifications` | yes (6.5-1 to 6.5-3) | the cancel half only: 1b's isolated spec 5 (`ad1202-bridge-stations.spec.ts:545-575`) cancels a pending card open by closing the Bridge, and M4 runs it with the host installed. The completed open at 390 px is not driven in a browser. See R2. |
| Escape layering | logically (6.4) | Escape in the composer (spec 3) |
| `replaceState`, `hashchange`, reload | with fakes (6.2) | the real address bar (spec 4 and 5) |
| Clipboard | with stubs (6.6) | Chromium with granted permissions (spec 6) |
| Focus landing on `#hxi-conversations` | yes (6.4-8) | spec 1 |

---

## 8. The ordering hazard (pinned)

`BridgeNotifications.tsx:103-210` (`handleOpen`, at `1dda87fb`):
1. The observer and the subscription are torn down (`:168-169`).
2. The context is checked (`:172-199`).
3. `setChatThread` (`:200`), then the room opens (`:201`, `navigate`), then the navigation record is written (`:202-208`).

The host's closure of the Bridge runs inside step 3's `navigate`, after the room's identity is committed and before `:202`. No observer is listening by then, so nothing cancels.

The mutations that would break this:
- the host reacting to `notificationNavigation` (mutation row 4);
- the host closing the Bridge on a `pending` record;
- the host calling the record's setter, `setNotificationNavigation` (mutation row 24).

Tests 6.5-1 to 6.5-3 and 6.1-21 kill them. `BridgeNotifications.tsx` is **not edited** by 2a.

---

## 9. The browser spec (`ui/e2e/ad1308s2-host.spec.ts`)

**Config pair.** `ui/playwright.ad1308s2.config.ts` and `ui/vite.ad1308s2.config.ts`, cloned from `playwright.issue1369.config.ts` and `vite.issue1369.config.ts`:
- env `PROBOS_AD1308S2_PORT`, default **5191**;
- `host: '127.0.0.1'`, `strictPort: true`, `proxy: {}`;
- `testMatch: 'ad1308s2-host.spec.ts'`, `workers: 1`, `retries: 0`, `reuseExistingServer: false`, `serviceWorkers: 'block'`, `outputDir: './test-results/ad1308s2'`;
- projects `w390` (390x844), `w768` (768x1024) and `w1440` (1440x1000), all `isMobile: false, hasTouch: false`, Chromium.

Ports in use: 5173 (the default config), 5187 (`issue1370`), 5189 (`issue1369`), 5193 (1a and 1b, `playwright.ad1202.config.ts:3`), 5195 (slice 1, `playwright.ad1308.config.ts:3`), 5197 (`ad1207`). 5191 is free (absence 6). Like every isolated spec, this one is also discovered by the default `playwright.config.ts` (no `testMatch`), where `installIssue1369Isolation` refuses its `localhost` base URL (`e2e/_helpers.ts:125-128`; #2034 F56). 2a adds no `testIgnore`.

**Setup for every test.** Copy slice 1's built spec (`e2e/ad1308-crew-room.spec.ts`): its `assetPaths()` (`:47-60`), its warm-up `test.beforeAll` with `missingDependencyFiles()` (`:62-105`; #2034 F35c) and its `installIssue1369Isolation(context, { baseURL, agents, generation, assetPaths, fixtures })` call (`:137-141`; the helper is `e2e/_helpers.ts:122`):
- agents: crew `alpha` (callsign `Alpha`) and `beta` (callsign `Beta`), and one utility agent (as `relay`, `:32`);
- fixtures as slice 1's `fixtures()` (`:110-125`: `avatars-enabled`, alpha's `profile` and `chat/history`, `GET /api/hearing/state` answered `{ "agents": [], "input": null }` (1a D14), `recreation/active` and `GET /api/ontology/crew-manifest`), plus beta's `profile` (a copy of the telemetry profile with `id`, `callsign` and `displayName` set to beta's) and `chat/history`, and beta in the manifest answer.

Add further keys only from `evidence.deniedHttp`; never widen a key to a prefix. After every test, assert `escapedHttp`, `escapedSockets` and `browserErrors` are each `[]`.

1. **`opening a room closes the roster; Escape closes the room and focus returns to Conversations`.**
   - `/#desktop`. Open the roster with `window.__store.getState().openCrewManifest()`. Its `SHIP'S COMPLEMENT` heading is visible.
   - Click its `Alpha` row. The region named `Alpha` is visible, the roster is gone, and the composer is focused.
   - Press Escape. The region is gone, `#hxi-conversations` is focused and `activeProfileAgent` is null.
2. **`the Bridge stays beside a room at 800 px and above, and closes below`.**
   - Open the Bridge with the launcher, then open Alpha's room through the palette (`>alp`, Enter). The region `Alpha` is visible. At 390 px the open Bridge spans 380 of the 390 px (`BridgePanel.tsx:352-355`) and may cover the command bar: if a click on it is intercepted, type `>alp` with focus outside any input, which `App.tsx:55-68` routes to the command bar.
   - Read `page.viewportSize()`. Below 800 (`w390`, `w768`), `#bridge-panel` has `inert`. At 800 and above (`w1440`), it has no `inert`. `w1440` only: then `page.setViewportSize({ width: 700, height: 1000 })`, open Beta through the palette, and `#bridge-panel` has `inert`.
3. **`Escape in the composer closes the room; the draft survives`.**
   - Open Alpha by the palette and type `draft one` in the composer. Press Escape. The region is gone.
   - Reopen by the palette. The composer holds `draft one`.
4. **`the address follows the room and a stale link clears itself`.**
   - Open Alpha by the palette. `location.hash` is `#desktop&view=crew&agent=alpha`. Press Escape: it is `#desktop`.
   - As built: set `window.__m4marker = 1`, put the stale link in the address bar with `history.replaceState` (no `hashchange` fires), then `page.reload()` and assert that the marker is undefined (a fresh document, so the boot application of the link runs and the typed-link reader is not reached; a goto that differs only in its fragment would be a same-document navigation and would leave the boot application unproved). Poll until `agents` holds `alpha`. `location.hash` becomes `#desktop`, no region named `nobody` exists and `activeProfileAgent` is null. The route first written here (`page.goto('about:blank')`, then a goto of the stale link) fails inside the isolation helper: each width logged two `Failed to read the 'localStorage' property from 'Window': Access is denied for this document.` browser errors (measured 2026-12-04 on the M4 tree).
5. **`a link typed into the address bar opens the room`.**
   - `/#desktop`, roster loaded. `page.evaluate(() => { location.hash = '#desktop&view=crew&agent=beta'; })`. The region named `Beta` becomes visible. Then `location.hash = '#desktop&view=wardroom'`: the Ward Room is visible and the region `Beta` is gone (the room is minimized, not closed).
6. **`Copy link copies the room's address, confirmed`.**
   - `context.grantPermissions(['clipboard-read', 'clipboard-write'])`. Open Alpha, then click `Copy link to this room`.
   - Before the click, write the sentinel `ad1308s2-clipboard-sentinel` to the clipboard and read it back, so that the final assertion cannot pass on a clipboard that already held the link (M4 review F1; measured 2026-12-04: a spec whose `copyText` did not write failed at all three widths with the sentinel received).
   - `Link copied` is visible, and `navigator.clipboard.readText()` equals `${origin}/#view=crew&agent=alpha`.

Screenshots of tests 1 and 2 go under `test-results/ad1308s2/`, per project. They are not committed and not asserted.

---

## 10. Proof that nothing else moved

**What changes on screen in 2a:**
1. Opening the crew room, Conversations, the roster, the Ward Room, Ship's Records or Settings closes the others in that set. The room is minimized: its orb keeps its ring.
2. Below 800 px the Bridge takes part in that rule. At any width, leaving the canvas for Work, System, Kanban or Bills closes the Bridge.
3. Escape closes the crew room. Menus and windows inside the room close first.
4. The address bar shows `#view=crew&agent=<id>` while a crew room is open.
5. The room's title bar has a **Copy link** control.

**Unchanged, and shown by:**
- every surface outside the slot (section 11): no row in the table, and 6.1-1 lists the closed set;
- every existing test outside 5.5 passes with no edit;
- the isolated specs `ad1202` (1a's and 1b's, one config), `ad1207`, `issue1369` (with 5.5 row 3; its baseline test keeps its known F35a failure at `:387`) and `ad1308` (with 5.5 row 2) pass in M4.

---

## 11. What does not change (do not build)

- `BridgeNotifications.tsx`, `stations.tsx`, `deepLinkView.ts` and its test, `paletteCommands.ts`, `CommandPalette.tsx`, `entryRoute.ts` (F15 is slice 3; 2a only avoids writing ids that would trip it), and every `ui/` path AD-1202 slice 1b changed (`git diff --name-only 4089fb44 bdf03fbe -- ui`).
- `CognitiveCanvas.tsx`: whether a click on empty canvas closes the room is the Captain's open decision (#2034 F53). 2a assumes neither answer (section 25b).
- Any store action, field or initializer. The host calls only the close actions in 4.1.
- These surfaces are outside the host: Personnel, Metrics, Notebooks, Explorer, the Ship's Locker, MCP Servers, MCP Apps, the code and browser workstations, the workspace, the game, the Approvals Center, the camera preview, `CameraLiveIndicator` and `HearingStatus`. The indicators are never closed or moved.
- The top band, the Crew pill's position and text, `ViewSwitcher`, the badge slot, the roster's controls and the room's other controls (2b).
- Lessons (`ProfileLessonsTab`, `profile/lessons/*`). Its dialog keeps its handler (6.4-6).
- `CompactApp`, `MobileShell`, `ThreadSidebar` and `useHearingLifecycle` (slice 3). They mount no `App`, so the host, the URL sync and `hashchange` never run there.
- Persisted keys (S2-D12). No `pushState`. No server call.

---

## 12. Data honesty

- The host reports nothing. It closes surfaces whose own state is unchanged and recoverable: drafts, conversations and the room's tab.
- "Link copied" appears only after the browser resolves the write. The fallback says what to do, not that it worked.
- A stale link opens nothing and is removed. The address bar never shows a room that is not open.

---

## 13. Milestones (each a bounded Builder delegation, green on its own)

Commands run from `ui/` in the **build worktree** only:
- never `npm run build` in `D:\ProbOS\ui`, and never `--outDir`;
- never `playwright.config.ts` (it proxies to the live vessel, `vite.config.ts:8-14`);
- never restart the vessel.

Run `npm ci` and Playwright only when the orchestrator says the host is free.

| M | Files | Focused gate | Exit | Budget |
|---|---|---|---|---|
| **M0** drift (fail closed) | None changed. Checks below. | All hold | 15 calls |
| **M1** pure core | New: `navigation/host.ts`, `navigation/roomUrl.ts`, `components/ui/clipboard.ts`, tests 6.1, 6.2, 6.3. Changed: `navigation/destinations.ts`. | `npx vitest run src/navigation src/components/ui/__tests__ src/deepLinkView.test.ts` and `npx tsc -b` | green; slice 1's `destinations.ad1308.test.ts` unchanged and green | 80 calls |
| **M2** wiring | Changed: `App.tsx` (slice 1's crew effect at `:99` replaced by the merged effect, then the host and sync effects; section 5). | `npx vitest run src/__tests__/App.bf710.test.tsx src/__tests__/Artifact.ad1074c.test.tsx src/navigation` and `npx tsc -b` | green, 0 pin edits | 40 calls |
| **M3** room, layers, anchor | Changed: `profile/AgentProfilePanel.tsx`, `profile/ProfileChatTab.tsx`, `profile/CallMenu.tsx`, `profile/CrewAvatarPopout.tsx`, `IntentSurface.tsx`, `profile/__tests__/AgentProfilePanel.focus.ad1308.test.tsx` (5.5 row 1); and, in the repair round after the first review, `chats/NewChatModal.tsx`, `profile/ProfileWorkTab.tsx`, `profile/ProfileInfoTab.tsx`, `navigation/host.ts`, `navigation/roomUrl.ts` and `App.tsx`. New: tests 6.4, 6.5, 6.6. | `npx vitest run src/components/profile src/__tests__/AgentProfilePanel src/__tests__/ProfileChatTab src/__tests__/CrewAvatarPopout src/components/chats src/components/bridge src/__tests__/IntentSurface. src/__tests__/CrewRoster src/components/__tests__/CrewRosterPanel src/components/settings src/navigation src/components/ui src/audio/__tests__/voice.balancedEnd.test.tsx src/__tests__/liveToolProgress.shells.test.tsx src/__tests__/ProfileWorkTab src/__tests__/ProfileInfoTab src/__tests__/App src/deepLinkView` and `npx tsc -b` | green; the only pin edit is 5.5 row 1 | 140 calls |
| **M4** browser | New: `ui/playwright.ad1308s2.config.ts`, `ui/vite.ad1308s2.config.ts`, `ui/e2e/ad1308s2-host.spec.ts`. Changed: `e2e/ad1308-crew-room.spec.ts` (5.5 row 2), `e2e/conversation-viewport.spec.ts` (5.5 row 3). | `npx playwright test -c playwright.ad1308s2.config.ts`; then `-c playwright.ad1308.config.ts`, `-c playwright.issue1369.config.ts`, `-c playwright.ad1202.config.ts`, `-c playwright.ad1207.config.ts`; then `npm run build` once in the build worktree | all green, except the issue-1369 baseline test's known F35a failure at `conversation-viewport.spec.ts:387` (5.5); escapes and browser errors empty; the build writes only the worktree's `ui/dist` | 130 calls |
| **M5** audit, mutations, trackers | Changed: `PROGRESS.md`, `DECISIONS.md`; the ledger regenerated with `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `... --check` | the mutation table against the M4 tree; the section audit | every mutant killed or explained; every row evidenced | 90 calls |

**As built (2026-12-04).** M1 `e430a2c0` (8 paths). M2 `4bb2135e` (4 paths: `App.tsx`, `IntentSurface.tsx`, `navigation/roomUrl.ts` and test 6.5) and M3 `f7de82dc` (13 paths: `navigation/host.ts`, `profile/AgentProfilePanel.tsx`, `profile/ProfileChatTab.tsx`, `profile/CallMenu.tsx`, `profile/CrewAvatarPopout.tsx`, `profile/CrewAvatarEditor.tsx`, `chats/NewChatModal.tsx`, `profile/ProfileWorkTab.tsx`, `profile/ProfileInfoTab.tsx` and the tests 6.4, 6.6 and 5.5 row 1) were built, reviewed and repaired as one candidate: the crossing test 6.5 was written with M2 and runs against M3's files. M2's tree (commit `4bb2135e`) was also run alone, without M3's files: the M2 row's own command (above, run with `--maxWorkers=1 --cache=false`) passes on it (9 files, 128 tests) and `npx tsc -b` exits 0 (re-run 2026-12-04; the logs, and the console that holds the exit code, are listed in #1363 comment 7413861905, section 4). A first, wider run gave 30 files and 250 tests, the figures in that commit's message and in `PROGRESS.md`; its command was not kept (its runner log, `m2s-vitest-20261204-034752`, holds the counts and is listed in the same comment). M4 `574cf95d` (the two configs, the spec and 5.5 rows 2 and 3). The slice changes 27 `ui/` paths in all (`git diff --name-only 1dda87fb HEAD -- ui`); none of slice 1b's 22 (`git diff --name-only 4089fb44 bdf03fbe -- ui`) and none of `BridgeNotifications.tsx`, `stations.tsx`, `deepLinkView.ts`, `entryRoute.ts` or `CognitiveCanvas.tsx`.

**M0 checks.**
1. The merges are known: 1a `54505c33` (#2036), slice 1 `fc3a7d3c` (#2038), 1b `bdf03fbe` (#2041). This contract was verified at `1dda87fb`; confirm it is an ancestor of `HEAD` (`git merge-base --is-ancestor 1dda87fb HEAD`).
2. Run `git diff --stat 1dda87fb HEAD --` on the 2a files and what they consume: `App.tsx`, `IntentSurface.tsx`, `profile/AgentProfilePanel.tsx`, `profile/ProfileChatTab.tsx`, `profile/CallMenu.tsx`, `profile/CrewAvatarPopout.tsx`, `navigation/destinations.ts`, `navigation/navigate.ts`, `components/ui/overlay.ts`, `components/ui/IconButton.tsx`, `store/useStore.ts`, `store/useSettingsStore.ts`, `bridge/BridgeNotifications.tsx`, the three files of 5.5, `e2e/_helpers.ts`, `ui/package.json` and `ui/package-lock.json` (BF-1037 changed the lock at `cf87ede8`, before `1dda87fb`). It must be empty or line shifts only. `BridgeNotifications.tsx`'s order at the open must still be `setChatThread` (`:200`), `navigate` (`:201`), `setNotificationNavigation` (`:202-208`).
3. Grep each row of 4.7 in the tree. Read `overlay.ts`'s Escape branch (`:105-110`), and confirm that it checks `defaultPrevented` and reads `closeOnEscape` at event time. Run `npx vitest run src/components/ui/__tests__/overlay.test.tsx src/navigation/__tests__/destinations.ad1308.test.ts`.
4. Re-anchor by grep: the room lifecycle block (`AgentProfilePanel.tsx:379-385`), `App.tsx`'s crew effect (`:99`, the line M2 replaces with the merged effect), the Crew pill (`IntentSurface.tsx:1021-1024`), the two `ProfileChatTab` listeners (`:685-694`, `:706-715`) and `CallMenu.tsx:76`.

**Stop rule.** Stop and return to the Architect on any of these: a 4.7 interface that differs, a content change beyond line shifts, a failing check-3 test, or an `overlay.ts` that ignores `defaultPrevented` or freezes `closeOnEscape` at mount. Line shifts alone are re-anchored.

**Staging.** Commit per milestone with explicit paths (`git add <paths>`; never `git add -A`). `PROGRESS.md` and `DECISIONS.md` may carry unrelated Captain work, so stage only this slice's hunks (`git add -p`). Run `git diff --cached --stat` before each commit and stop on any unexpected file with more than 200 deletions. Never stage `prompts/_hxi_*`, `prompts/_TEMPLATE.md` or `config/system.yaml`.

---

## 14. Mutation table (run once against the M4 tree; that run is the campaign of record)

Record the base tree and each file's sha256. If a later candidate's files match, do not repeat the campaign. If a file differs, rerun only the rows that name it.

A row is `equivalent` only when the inputs on which the original and the mutant differ are listed and each is shown unable to change an observed output; a row without that list counts as surviving. A probe states the range of its corpus, and a corpus that omits a character class (ASCII, when it starts at U+0080) is not evidence for that class. (The Architect, at the round-three brake, 2026-12-04.)

| # | File | Mutant | Must fail |
|---|---|---|---|
| 1 | `host.ts` | the "exactly one opened" guard removed (act on any count) | 6.1-6 |
| 2 | `host.ts` | the draft exception removed | 6.1-7, 6.5-6 |
| 3 | `host.ts` | the meeting exception removed | 6.1-9 |
| 4 | `host.ts` | the Bridge closes when `notificationNavigation` becomes non-null | 6.5-1, 6.5-2, 6.1-21(iii) |
| 5 | `host.ts` | the room is closed with `closeAgentProfile` instead of minimized | 6.1-20 |
| 6 | `host.ts` | `<` changed to `<=` for the width threshold | 6.1-12 |
| 7 | `host.ts` | the Bridge always in the slot | 6.1-10, 6.5-2, spec 2 (w1440) |
| 8 | `host.ts` | the `kanban` to `work` exception removed | 6.1-16 |
| 9 | `host.ts` | `prev` updated after the closures run | 6.1-20 (the nested notification re-closes, or the second open is missed) |
| 10 | `roomUrl.ts` | `crewHash` turns bare `desktop` into `desktop=` | 6.2-2, spec 4 |
| 11 | `roomUrl.ts` | the sync strips at install | 6.2-9 |
| 12 | `roomUrl.ts` | `pushState` instead of `replaceState` | 6.2-10 (the fake records the method) |
| 13 | `roomUrl.ts` | the F15 filter removed | 6.2-7, 6.6-5; the well-formedness check removed fails 6.2-7's `'a\uD800'` assertion |
| 13b | `roomUrl.ts` | the F15 filter tests the raw id (not the encoded one), or encodes with `encodeURI` (it spares `,` and `=`, whose escapes `%2C` and `%3D` end in C and D), or runs before the well-formedness test (it throws on a lone surrogate), or loses its `i` flag | 6.2-7 (`'\u00ACompact'`, `'\u00CDesktop'`, `',ompact'`, `'=esktop'`; `'a\uD800'`; `'Desktop-1'`) |
| 14 | `destinations.ts` | `onOutcome` called twice on the deferred path | 6.3-3 |
| 15 | `ProfileChatTab.tsx` | the mic listener back in the bubble phase | 6.4-3 |
| 16 | `CallMenu.tsx` | `preventDefault` dropped | 6.4-4 |
| 17 | `CrewAvatarPopout.tsx` | the Escape handler removed | 6.4-5 |
| 17b | `CrewAvatarPopout.tsx` | `preventDefault` dropped from the Escape handler | 6.4-5 (`keyDown` returns true) |
| 18 | `AgentProfilePanel.tsx` | `closeOnEscape: true` regardless of the meeting | 6.4-7 |
| 19 | `AgentProfilePanel.tsx` | no `fallbackFocus` | 6.4-8, spec 1 |
| 20 | `AgentProfilePanel.tsx` | "Link copied" set before the write resolves | 6.6-2 |
| 21 | `clipboard.ts` | returns `true` when `navigator.clipboard` is missing | 6.6-1 |
| 22 | `App.tsx` | the host effect removed | spec 1, spec 2 |
| 23 | `App.tsx` | the merged `hashchange` effect removed | spec 5, slice 1 spec 2 (the merged effect also owns the boot crew link) |
| 24 | `host.ts` | the host calls `setNotificationNavigation` | 6.1-21(i) |
| 25 | `roomUrl.ts` | `installHashNavigation` ignores `initial` | 6.2-13, 6.5-9 |
| 26 | `roomUrl.ts` | `crewHash` compares the raw key (no decode) | 6.2-3, 6.2-4 (the encoded-key cases) |
| 27 | `host.ts` | the room's identity built from the agent alone (`viewOf` drops the thread) | 6.1-20 (`openGroupChatThread('a1', 't1')` leaves the roster open) |
| 28 | `roomUrl.ts` | `crewHash` reads every segment's key as the first (a later `?view` loses its `?` and is deleted), or the first as a later one | 6.2-3, 6.2-4 (the `?view=wardroom` and `#?view=crew&agent=a1` cases) |
| 29 | `roomUrl.ts` | the empty segment in front of a promoted `?`-led segment is not written (both paths, or the set path alone) | 6.2-4 (the promotion lines), 6.2-3 (`#view=agents&?view=wardroom`) |
| 30 | `roomUrl.ts` | that empty segment is written for a first-position segment, for any first kept segment, or for a `?` inside a value | 6.2-4 (`#?x=1&view=crew&agent=a1`, `#view=CREW&agent=a1&compact`, `#view=crew&x=a?b`) |
| 31 | `NewChatModal.tsx` | the root Escape handler removed, or its `preventDefault` dropped | 6.4-10 |
| 32 | `ProfileWorkTab.tsx` | the create-task form's handler removed | 6.4-11 |
| 33 | `ProfileWorkTab.tsx` | the picker's handler removed, or Escape at the variable stage closes the picker | 6.4-11 |
| 34 | `ProfileInfoTab.tsx` | the revision note's handler removed | 6.4-12 |
| 35 | `AgentProfilePanel.tsx` | link state keyed by `agentId` | 6.6-6 |
| 36 | `AgentProfilePanel.tsx` | Copy link gated by `isGroupSurface` again (not by `crewRoomIdOf`) | 6.6-8 |
| 37 | `AgentProfilePanel.tsx` | the post-await generation check removed; or not bumped by the cleanup; or not by a click | 6.6-7 |
| 38 | `host.ts` | the conversations closure removed | 6.5-5, 6.5-6, 6.5-8 |
| 39 | `roomUrl.ts` | `installAddressReaders` drops `initial` (the boot application kept) | 6.5-9 |
| 40 | `App.tsx` | `viewportWidth` captured once at install | spec 2 (`w1440` resize tail) |
| 41 | `roomUrl.ts` | `apply` no longer calls `applyDeepLinkView` | spec 5 (Ward Room step) |
| 42 | `CrewAvatarEditor.tsx` | the editor root's Escape handler removed, or its `preventDefault` dropped | 6.4-15 |
| 43 | `CrewAvatarEditor.tsx` | the handler's `!e.defaultPrevented` guard dropped | 6.4-17 |
| 44 | `CrewAvatarPopout.tsx` | the revision wrapper's handler removed, its `preventDefault` dropped, or the handler also clears the note | 6.4-16 |
| 45 | `CrewAvatarPopout.tsx` | the wrapper's `!e.defaultPrevented` guard dropped | 6.4-17 |
| 46 | `NewChatModal.tsx`, `ProfileWorkTab.tsx` (form and picker), `ProfileInfoTab.tsx` | one layer's `!e.defaultPrevented` guard dropped (one mutant per layer) | 6.4-13 (New Chat), 6.4-14 (the other three) |
| 47 | `AgentProfilePanel.tsx` | the status shown whatever room made it (`linkShown = linkState !== null`) | 6.6-9, and 6.6-6 (the composer is not focused) |
| 48 | `AgentProfilePanel.tsx` | the cleanup neither clears the status timer nor nulls the ref | 6.6-10 |
| 49 | `roomUrl.ts` | `installAddressReaders` listens on the window or reads `window.location` instead of its arguments, or its boot application or `apply` has no outcome handler, or `apply` drops the crew application's cleanup | 6.5-10 |
| 50 | `NewChatModal.tsx:72` | the handler's key condition removed (`e.key === 'Escape'` dropped: any key dismisses) | 6.4-10 |
| 51 | `ProfileWorkTab.tsx:306` (the create-task form) | the same | 6.4-11, 6.4-14 |
| 52 | `ProfileWorkTab.tsx:351` (the template picker) | the same | 6.4-11 (the list-stage pin) |
| 53 | `ProfileInfoTab.tsx:683` (the voice revision note) | the same | 6.4-12, 6.4-14 |
| 54 | `CrewAvatarEditor.tsx:294` | the same | 6.4-15 (the pin) |
| 55 | `CrewAvatarPopout.tsx:580` (the revision wrapper) | the same | 6.4-16, 6.4-17 |
| 56 | `CrewAvatarPopout.tsx:224` (the window) | the same | 6.4-5, 6.4-15, 6.4-16, 6.4-17 |
| 57 | `ProfileChatTab.tsx:688` (the mic menu listener) | the key condition removed (`event.key === 'Escape'` dropped: any key closes the menu and is cancelled) | 6.4-3 (the pin) |
| 58 | `ProfileChatTab.tsx:710` (the screen-share menu listener) | the same | 6.4-3 (the pin) |
| 59 | `CallMenu.tsx:77` | the same (`e.key`) | 6.4-4 (the pin) |

Rows 50 to 59 are the ten Escape handlers of this slice (R3-A, section 25c item 21); the line numbers are those of the M3 candidate. Before the pins, rows 52, 54, 57, 58 and 59 survived the focused files and the wider test commands of the campaign record.

Two cells of the table were corrected after the campaign of record: as drafted, row 5 named 6.5-8 and row 11 named slice 1's browser spec 2. The campaign's second runs killed row 5's mutant with 6.1-20 and 6.1-21 and no 6.5 case, and row 11's mutant survived `ad1308-crew-room.spec.ts` (6.2-9 kills it), so each cell now names what failed. Why 6.5-8 and slice 1's spec 2 do not fail for those mutants was not investigated.

Survivors that are not equivalents (the M2+M3 round-2 reviewer, R2-C; corrected after round 3, R3-B): the cleanup that clears the status timer but does not null `linkTimerRef` (`m3`), and the handler that clears the previous timer but does not null it (`m7b`), survive the campaign's test commands (the focused files named in the campaign record). The only reads of the ref are two guarded `clearTimeout` lines (`AgentProfilePanel.tsx:405,433`), so a mutant differs from the original only if a cleared handle can later name another timer. Chromium's allocator can: `DOMTimerCoordinator::NextID()` (`third_party/blink/renderer/core/scheduler/dom_timer.cc` on Chromium's `main`, read 2026-12-04; the build that Playwright bundles was not read) wraps its counter to 1 at `INT_MAX` and returns an id that no live timer holds, and HTML section 8.7 permits reuse after a clear. So a reuse needs a counter wrap followed by a stale clear: no occurrence was measured and no test reaches one, and it is not an ordinary path. The rows are recorded as surviving, not as equivalent. The production assignments stay.

**Rule for the campaign of record (the Architect, round-three brake on M2+M3, 2026-12-04).** A finding of the form "mutant X survives" is closed only after every sibling site of the same condition has been mutated and each has a row; the siblings are mutated before the repair, not after it. Rows 50 to 59 are the key condition of the ten Escape handlers (round 3, R3-A): one row per handler, none grouped, so that each site names its own killing case.

**Where the evidence for the record below is kept.** The campaign's row specifications and result files (`m23-2a-rows-r9*.json`, `m4-2a-rows-final*.json` and their `.out.json` files), its per-row and per-run runner logs and the scripts that produced this record are not in the repository. #1363 comment 7413861905 lists the row specifications, the result files, the scripts, the browser row logs and the runner logs one by one with their size and SHA-256 (sections 2 to 4), covers the 174 Vitest row logs by one manifest SHA-256 over their sorted `<name>  <sha256>` lines and does not list them individually (section 3), and names the commits and trees the runs used; the Vitest rows ran on the tree of M3's commit `f7de82dc`, and the `refs/review/...` refs named below are local to the lane's host.

**Campaign of record (2026-12-04).** Run on the final tree of slice 2a, in clean exports: the Vitest rows on `refs/review/hxi2a-m23-r9` (tree `3166d025b8326ef68cb10a21055c902803fa4a60`) and the browser rows on `refs/review/hxi2a-m4-r4` (tree `5d4277046809ff5278e7a935207f6c8363d896f4`). The two trees differ only in the five M4 files, and `ui/` of the branch head is the browser ref's. Every row is one exact-string edit applied to the export, run through the capped runner (Vitest with `--maxWorkers=1` on the test files of the row's own area, not the whole suite; Playwright with one worker) and restored and hash-verified afterwards (0 restore failures). The Vitest rows ran in three batches of 136, 18 (M1's rows, re-based on the final bytes of their files) and 10 (the key-condition rows 50 to 59), and the browser rows in one batch of 12. The plan, as drafted, named cases outside the area's test files for contract rows 2, 4, 5, 7, 13 and 25, so their 10 mutants ran a second time with one more test file in the command (the Copy link test (6.6) for row 13; the crossing test (6.5) for rows 2, 4, 5, 7 and 25), and the table lists the cases that failed in that second run. The plan, as drafted, also named browser cases that those 12 browser rows did not run, for contract rows 10, 11 and 23, so 4 more browser mutants ran on the browser ref (1 against this slice's browser spec and 3 against slice 1's, `ad1308-crew-room.spec.ts`, which has 5 tests), and the table lists the tests that failed in them. The 59 contract rows below account for 103 Vitest rows and 9 browser rows (a contract row that groups several mutants lists the cases that failed across them); the other 61 Vitest rows and 3 browser rows are further mutants of the same product files and are not in the table.

| # | Mutant (contract row) | Vitest killers | Browser killers (3 projects each) |
|---|---|---|---|
| 1 | `host.ts`: the "exactly one opened" guard removed | 6.1-6, 6.1-20 | n/a |
| 2 | `host.ts`: the draft exception removed | 6.1-7, 6.1-21, 6.5-6 | n/a |
| 3 | `host.ts`: the meeting exception removed | 6.1-9, 6.1-21 | n/a |
| 4 | `host.ts`: the Bridge closes when `notificationNavigation` becomes non-null | 6.1-21, 6.5-1 to 6.5-3 | n/a |
| 5 | `host.ts`: the room is closed with `closeAgentProfile`, not minimized | 6.1-20, 6.1-21 | n/a |
| 6 | `host.ts`: `<` changed to `<=` for the width threshold | 6.1-12, 6.1-14 | n/a |
| 7 | `host.ts`: the Bridge always in the slot | 6.1-10, 6.1-12, 6.1-14, 6.1-21, 6.5-2, 6.5-7 | h07: test 2 (w1440) |
| 8 | `host.ts`: the `kanban` to `work` exception removed | 6.1-16, 6.1-21 | n/a |
| 9 | `host.ts`: `prev` updated after the closures run | 6.1-20, 6.1-21 | n/a |
| 10 | `roomUrl.ts`: `crewHash` turns a bare segment into `desktop=` | 6.2-2 to 6.2-4, 6.2-6, 6.2-10, 6.2-11, 6.2-14 | bx10: test 4 (all widths) |
| 11 | `roomUrl.ts`: the sync strips at install | 6.2-9 | n/a |
| 12 | `roomUrl.ts`: `pushState` instead of `replaceState` | 6.2-10 to 6.2-12, 6.2-14 | n/a |
| 13 | `roomUrl.ts`: the F15 filter removed; the well-formedness check removed | 6.2-7, 6.2-8, 6.2-12, 6.6-5 | n/a |
| 13b | `roomUrl.ts`: the F15 filter tests the raw id, runs before the well-formedness test, loses its `i` flag, refuses one word, or encodes with `encodeURI` (or spares only `,` or only `=`) | 6.2-7, 6.2-8, 6.2-12 | n/a |
| 14 | `destinations.ts`: `onOutcome` called twice on the deferred path | 6.3-3 | n/a |
| 15 | `ProfileChatTab.tsx`: the mic listener back in the bubble phase (and the share menu's) | 6.4-3 | n/a |
| 16 | `CallMenu.tsx`: `preventDefault` dropped (and the bubble phase) | 6.4-4 | n/a |
| 17 | `CrewAvatarPopout.tsx`: the window's Escape handler removed (or `onClose` not called) | 6.4-5, 6.4-15 | n/a |
| 17b | `CrewAvatarPopout.tsx`: `preventDefault` dropped from the window's handler (and with `stopPropagation`) | 6.4-5, 6.4-15 | n/a |
| 18 | `AgentProfilePanel.tsx`: `closeOnEscape: true` regardless of the meeting | 6.4-7 | n/a |
| 19 | `AgentProfilePanel.tsx`: no `fallbackFocus` | 6.4-8 | a02: test 1 (all widths) |
| 20 | `AgentProfilePanel.tsx`: "Link copied" set before the write resolves | 6.6-2 | n/a |
| 21 | `clipboard.ts`: returns `true` when `navigator.clipboard` is missing | 6.6-1 | n/a |
| 22 | `App.tsx`: the host effect removed | n/a | x01: tests 1, 2 and 5 (all widths) |
| 23 | `App.tsx`: the address readers' effect removed; the address sync effect removed | n/a | x23: tests 4 and 5 (all widths); x02: test 4 (all widths); bx23r: slice 1 test 2 (all widths) |
| 24 | `host.ts`: the host calls `setNotificationNavigation` | 6.1-21 | n/a |
| 25 | `roomUrl.ts`: `installHashNavigation` ignores `initial` | 6.2-13, 6.5-9 | n/a |
| 26 | `roomUrl.ts`: `keyOf` compares the raw key (no decoding) | 6.2-3, 6.2-4 | n/a |
| 27 | `host.ts`: the room's identity built from the agent alone | 6.1-20 | n/a |
| 28 | `roomUrl.ts`: `keyOf` reads every segment's key as the first, or ignores the position | 6.2-3, 6.2-4 | n/a |
| 29 | `roomUrl.ts`: the empty segment in front of a promoted `?`-led segment is not written | 6.2-3, 6.2-4 | n/a |
| 30 | `roomUrl.ts`: that empty segment is written for a first-position segment, for any first kept segment, or for a `?` inside a value | 6.2-3, 6.2-4 | n/a |
| 31 | `NewChatModal.tsx`: the root Escape handler removed, or its `preventDefault` dropped | 6.4-10, 6.4-13 | n/a |
| 32 | `ProfileWorkTab.tsx`: the create-task form's handler removed, or its `preventDefault` dropped | 6.4-11, 6.4-14 | n/a |
| 33 | `ProfileWorkTab.tsx`: the picker's handler removed, or Escape at the variable stage closes the picker | 6.4-11, 6.4-14 | n/a |
| 34 | `ProfileInfoTab.tsx`: the revision note's handler removed, or its `preventDefault` dropped | 6.4-12, 6.4-14 | n/a |
| 35 | `AgentProfilePanel.tsx`: link state keyed by the host alone | 6.6-6, 6.6-9 | n/a |
| 36 | `AgentProfilePanel.tsx`: Copy link gated by `isGroupSurface`, not `crewRoomIdOf` | 6.6-4 to 6.6-6, 6.6-8 | n/a |
| 37 | `AgentProfilePanel.tsx`: the write generation not bumped by the cleanup, by a click, or not checked after the await | 6.6-7 | n/a |
| 38 | `host.ts`: the conversations closure removed | 6.5-5, 6.5-6, 6.5-8 | n/a |
| 39 | `roomUrl.ts`: `installAddressReaders` drops `initial` | 6.5-9, 6.5-10 | r39: test 4 (all widths) |
| 40 | `App.tsx`: `viewportWidth` captured once at install | n/a | x05: test 2 (w1440); x04: test 2 (all widths) |
| 41 | `roomUrl.ts`: `apply` no longer calls `applyDeepLinkView` | 6.5-10 | r41: test 5 (all widths) |
| 42 | `CrewAvatarEditor.tsx`: the root's Escape handler removed, or its `preventDefault` dropped | 6.4-15, 6.4-17 | n/a |
| 43 | `CrewAvatarEditor.tsx`: the handler's `!e.defaultPrevented` guard dropped | 6.4-17 | n/a |
| 44 | `CrewAvatarPopout.tsx`: the revision wrapper's handler removed, its `preventDefault` dropped, or it also clears the note | 6.4-16, 6.4-17 | n/a |
| 45 | `CrewAvatarPopout.tsx`: the wrapper's `!e.defaultPrevented` guard dropped | 6.4-17 | n/a |
| 46 | one layer's `!e.defaultPrevented` guard dropped (New Chat, the create form, the picker, the voice revision note) | 6.4-13, 6.4-14 | n/a |
| 47 | `AgentProfilePanel.tsx`: the status shown whatever room made it | 6.6-6, 6.6-9 | n/a |
| 48 | `AgentProfilePanel.tsx`: the cleanup neither clears the status timer nor nulls the ref | 6.6-10 | n/a |
| 49 | `roomUrl.ts`: `installAddressReaders` listens on the window or reads `window.location`, or its boot application or `apply` has no outcome handler, or `apply` drops the crew application's cleanup | 6.5-10 | n/a |
| 50 | `NewChatModal.tsx`: the key condition removed from the root handler | 6.4-10 | n/a |
| 51 | `ProfileWorkTab.tsx`: the key condition removed from the create-task form's handler | 6.4-11, 6.4-14 | n/a |
| 52 | `ProfileWorkTab.tsx`: the key condition removed from the template picker's handler | 6.4-11 | n/a |
| 53 | `ProfileInfoTab.tsx`: the key condition removed from the revision note's handler | 6.4-12, 6.4-14 | n/a |
| 54 | `CrewAvatarEditor.tsx`: the key condition removed from the root handler | 6.4-15 | n/a |
| 55 | `CrewAvatarPopout.tsx`: the key condition removed from the revision wrapper's handler | 6.4-16, 6.4-17 | n/a |
| 56 | `CrewAvatarPopout.tsx`: the key condition removed from the window's handler | 6.4-5, 6.4-15 to 6.4-17 | n/a |
| 57 | `ProfileChatTab.tsx`: the key condition removed from the mic menu's listener | 6.4-3 | n/a |
| 58 | `ProfileChatTab.tsx`: the key condition removed from the screen-share menu's listener | 6.4-3 | n/a |
| 59 | `CallMenu.tsx`: the key condition removed from the call menu's listener | 6.4-4 | n/a |

Result: the table's 61 rows (the 59 contract rows and the sub-rows 13b and 17b) were each killed by at least one named test, and every mutant of every one of them was killed. Every case that the `Must fail` cells of the plan table above name is among the killers listed here. In the extra browser runs, `bx11` (row 11, slice 1's spec) and `bx23s` (row 23, slice 1's spec) were not killed; the table lists no test for them, and the mutants of their rows are killed by the tests listed for the rows. Further Vitest rows: 59 of 61 killed. Further browser rows, all killed: `a04` (`AgentProfilePanel.tsx`: closeOnEscape inverted): tests 1, 3 and 4 (all widths); `x07` (`AgentProfilePanel.tsx`: the Copy link control is not rendered): test 6 (all widths); `x08` (`clipboard.ts`: M4 review F1: copyText confirms without writing): test 6 (all widths). Survivors outside the table: `m3` (SURVIVED), `m7b` (SURVIVED) (section 14's note under the table).

SHA-256 of each mutated file's committed blob at the final tree (`git cat-file blob <ref>:<path>`, the committed LF bytes):

| File | git blob | sha256 |
|---|---|---|
| `ui/src/App.tsx` | `03e7696b2c22b88ec75531ab812472d8d72508d9` | `c9b5d4986637881929fe9a359b5dd2504b629b5cab42df67ce8cdce045150461` |
| `ui/src/components/IntentSurface.tsx` | `66929c3ad463cde5494f4ee8ff4e9a2f9da95cf6` | `9dd2a2b5fb151b1c34876fc9213ac3b16a3b7c1c862918e0bfd4dd67a13967a4` |
| `ui/src/components/chats/NewChatModal.tsx` | `6fb801e253b28e35a17e296b74445043e1156628` | `c689852540482813d10e3bb04c377cf4fc7e5a0c9ddbc1feb973128b00f30fab` |
| `ui/src/components/profile/AgentProfilePanel.tsx` | `09683c5f9dee1a9d02efd987c6ebf05427e09a99` | `a7232b2961f168fc54aafe3f3033fe6afc1190abd1c9dc6c93b5bb1ad779a1a2` |
| `ui/src/components/profile/CallMenu.tsx` | `bc29d50a9dd8696989950c9a75747c636c818f39` | `3787cf13e6c1697a8c422e22b1d33dbec3fb139db52223fdd880249cfd2c9c12` |
| `ui/src/components/profile/CrewAvatarEditor.tsx` | `32815a5ab0a6d383a32d2dedbfd68341480c892a` | `700e6974b63ba01b0505fb23f5ad423ba7dc557fcaccdfb39e9bae6697f1873b` |
| `ui/src/components/profile/CrewAvatarPopout.tsx` | `efba60f56d62692c82a188b8b7df8d8558ac2819` | `ab822a7e6ab2516ba801f9d120142258693c7d00726e6f85a1a13f435f852adb` |
| `ui/src/components/profile/ProfileChatTab.tsx` | `9f42590d36bc1498ef2e22e5cfd61b80e5e8bc48` | `955ceb365cf28f7b4df1770a54d787e074a4ba61464f0d4371a046d2fb14a297` |
| `ui/src/components/profile/ProfileInfoTab.tsx` | `87774f80742072093803783a8b4472c82ff6f11d` | `98aba8e7343645219c1278ca19a9969dde8e792b9e9e4a5be1dc9809826b1fd5` |
| `ui/src/components/profile/ProfileWorkTab.tsx` | `6c961097292930bc428beb4e4f9ba61beb87350c` | `c2afc51513178983c0227a4bfde339664ca1755fb9de4d9b9c0ee39321c9850b` |
| `ui/src/components/ui/clipboard.ts` | `4436d373bdf7d0a99c74bea3154521a29fdf38fb` | `98c4d23f40d9199e19c473571bc8f4ba818fd23cc9632e9cf97bbf43626e330b` |
| `ui/src/navigation/destinations.ts` | `f480458d7c78d1583c183dcddb3bc61e12ae12c5` | `3c704b0ff69dde6833b51cf43b0a302b0bed1ab45f1262553c508090313be7cc` |
| `ui/src/navigation/host.ts` | `4e04bf1d3e8d83852ab16bf4be71ea25b997479f` | `de85b9e27c8a03b26ed629d817404736679aebe324bcb4844a11298f704a404d` |
| `ui/src/navigation/roomUrl.ts` | `01b1e7d42ba4221b8a4399a71da05910ee07b863` | `b74510690e71236e56e1b7758a43d74eb20d5e9029318a544dc7cc26e078778c` |

---

## 15. Section audit (the Builder fills the evidence column)

| Section | Delivered by | Proven by |
|---|---|---|
| 1 pure core | M1 | 6.1 (22 cases), 6.2 (14), 6.3 (3), `tsc -b` clean; mutation rows 1 to 14 (with 13b), 24 to 30 |
| 2 wiring | M2 | `App.bf710` unchanged; browser specs 1, 2, 4 and 5; mutation rows 7, 10, 19, 22, 23, 40, 41 |
| 2 merged crew-link effect (one owner; the boot cleanup is `initial`; before the host and sync effects) | M2 | 6.2-13, 6.5-9, 6.5-10, slice 1's browser spec 2, spec 5; mutation rows 23, 25, 39, 41, 49 |
| 3 Escape layers | M3 | 6.4-1 to 6.4-17 (14 cases in `AgentProfilePanel.escape.ad1308s2.test.tsx`, 3 in `...escapeTabs...`), browser spec 3; mutation rows 15 to 19 (with 17b), 31 to 34, 42 to 46, 50 to 59 |
| 3 focus anchor | M3 | 6.4-8, 6.4-9, browser spec 1; mutation rows 19, 22 |
| 3 Copy link | M3 | 6.6-1 to 6.6-10, browser spec 6 (with the clipboard sentinel); mutation rows 13, 20, 21, 35 to 37, 47, 48 |
| 3 host journeys and the #1373 order | M3 | 6.5-1 to 6.5-10; mutation rows 2, 4, 7, 25, 38, 39, 49 |
| 4 browser and the spec-step change | M4 | `ad1308s2-host.spec.ts`: 6 tests in 3 projects, 18 passed on the final tree, each ending with `escapedHttp`, `escapedSockets` and `browserErrors` empty; on the same tree `ad1308` 15 passed, `ad1207` 4 passed, `ad1202` 30 passed, and `issue1369` 70 passed and 1 failed, the known baseline test at `conversation-viewport.spec.ts:387` (#2034 F35a), so the steps `:278-282` passed; `npm run build` exit 0, 2,732 modules (the runner logs of these runs, with their SHA-256: #1363 comment 7413861905, section 4); mutation rows 7, 10, 19, 22, 23 and 39 to 41 (the browser column of the record) |

---

## 16. What 2b inherits; AD-1202 slice 1b

- **2b inherits:**
  - `CONVERSATIONS_LAUNCHER_ID`, which moves from the Crew pill to the band's Conversations item;
  - the host, which the band's destinations obey with no extra code, because they call the same initializers;
  - S2-D14 and S2-D15.
- **AD-1202 slice 1b** (merged `bdf03fbe`, #2041) changed the station bodies, the cards, `BridgeNotifications.tsx`'s buttons and `BridgePanel.tsx`'s comments (its section 16: 2a and 2b edit none of its files). 2a edits none of its `ui/` paths; the only files both touch are the trackers (`PROGRESS.md`, `DECISIONS.md` and the ledger pair, section 17). 2a's 6.5 harness and M4 specs run on 1b's tree from the start.
- **Merge order (as on #1360):** 1a, slice 1 and 1b have merged; 2a is next, then 2b. The gate, the PR and the merge follow `.github/agents/orchestrator.agent.md` (**Gate, Batch and Push**, **Nightly merge freeze**).

---

## 17. Tracking (the plan as drafted; the entries as built are in `PROGRESS.md` and `DECISIONS.md`)

**`PROGRESS.md`** (top, in the file's style):

```markdown
**AD-1308 slice 2a (2026-MM-DD), #1363 -- one place at a time; UI only.**
- **Host.** One rule table (`navigation/host.ts`), installed by `App`: the crew room, Conversations, the roster, the Ward Room, Ship's Records and Settings are one-at-a-time; the Bridge joins below 800 px; leaving the canvas closes the Bridge. The room is minimized, never discarded; Settings with unsaved edits and a room in a call are never closed.
- **Escape and focus.** Escape closes the crew room after any inner menu or window; focus returns to the opener, else to Conversations.
- **Address.** `#view=crew&agent=<id>` follows the room; typed links open; stale links clear; **Copy link** confirms only after the browser does.
- **Not claimed.** Screen readers and touch were not tested; group-room links, versioned layout state and the compact/mobile shells are slice 3.
```

**`DECISIONS.md`** (Era V):

```markdown
### AD-1308 slice 2 -- one rule table for the shared host; the address follows the room (2026-MM-DD, #1363)

- *Scope.* `navigation/host.ts`, `navigation/roomUrl.ts`, `components/ui/clipboard.ts` (new); `App.tsx`, the crew room, three in-room Escape listeners, the avatar window, the Crew pill's id. Contract `prompts/ad-1308-s2a-one-place-at-a-time.md` (2b: `prompts/ad-1308-s2b-the-navigation-band.md`).
- *S2-D1/D2.* The host is a pure table over the existing open flags, installed once by `App`; one slot of six surfaces, the Bridge joining below 800 px; Settings with a draft and a room in a call are exempt.
- *S2-D5.* The #1373 order holds by construction: the host reacts only to committed opens; the host itself calls no record setter; the room actions it calls clear the record as they always have.
- *S2-D6.* Escape is innermost-first: in-room document listeners run in the capture phase and mark the key handled.
- *S2-D8/D9.* The crew room's address is written with `replaceState`; a room link is an identity, copied only with browser confirmation.
- *S2-D12.* Versioned presentation keys: `probos.<surface>.<name>.v<N>`, validated JSON, additive migration, reset never touches user content; first built by slice 3's layout migration.
- *S2-D14.* Destinations: Crew, Conversations, Work, Knowledge, Settings; the Bridge is attention.
```

**Ledger.** Regenerate it with `scripts/gen_ad_ledger.py`, then run `--check`. Never hand-edit it. **`roadmap.md`: nothing** (no BF).

---

## 18. Acceptance criteria (a Builder can run every line)

0. M0 passes. Any drift beyond line shifts is returned.
1. Each milestone's `npx vitest run` list is green, and `npx tsc -b` is clean.
2. The only changed assertions are the three in 5.5, each with its reason inline.
3. `npx playwright test -c playwright.ad1308s2.config.ts` passes in all three projects, with `escapedHttp`, `escapedSockets` and `browserErrors` empty.
4. `-c playwright.ad1308.config.ts`, `-c playwright.issue1369.config.ts`, `-c playwright.ad1202.config.ts` (1a's and 1b's specs) and `-c playwright.ad1207.config.ts` pass, except the issue-1369 baseline test's known failure at `conversation-viewport.spec.ts:387` (#2034 F35a), which must be its only failure and fail at `:387`.
5. Opening any slot surface closes the other open slot surfaces, the room by minimize, except Settings with a draft and a room in a call (6.1, 6.5).
6. Below 800 px the Bridge closes when a slot surface opens; at 800 and above it stays (6.1-10 to 6.1-14, spec 2).
7. The #1373 card journey writes the navigation record after the open and closes the Bridge only after the room has opened (6.5-1).
8. Escape closes the crew room only when no inner layer took it, and never during a call (6.4, spec 3).
9. The address follows the crew room, typed links open, and stale links clear (6.2, specs 4 and 5).
10. "Link copied" appears only after a resolved write (6.6-2, spec 6).
11. `BridgeNotifications.tsx`, `stations.tsx`, `deepLinkView.ts` and `entryRoute.ts` are not in the diff, nor is any `ui/` path of `git diff --name-only 4089fb44 bdf03fbe -- ui` (AD-1202 slice 1b).
12. `npm run build` in the build worktree writes only that worktree's `ui/dist`.
13. Every mutant in section 14 fails a named test, or its survival is explained.
14. `scripts/gen_ad_ledger.py --check` passes.
15. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

---

## 19. Review brief (paste to the Diff Reviewer)

> **Change.** AD-1308 slice 2a, UI only.
> - A presentation host (`navigation/host.ts`) installed once by `App`.
> - The crew room's address sync and `hashchange` reader (`navigation/roomUrl.ts`).
> - `copyText` (`components/ui/clipboard.ts`).
> - Escape layering in the room (three listeners to the capture phase; the avatar window's own Escape; the inline layers' own handlers: New Chat, the Work tab's forms, the voice revision note, the avatar editor and revision note).
> - The room's focus fallback and Copy link.
> - The Crew pill's id.
>
> Contract `prompts/ad-1308-s2a-one-place-at-a-time.md`.
>
> **Properties to verify.**
> 1. The host closes only the surfaces in its table, only through their close actions, only when exactly one surface opened, and never Settings with a draft or a room in a call. It writes no other field.
> 2. Below 800 px the Bridge is in the slot. At 800 and above it is not. A stage change closes the Bridge, except `kanban` to `work` with no builds.
> 3. `BridgeNotifications.tsx` is not in the diff. On a card open, the Bridge (below 800 px) closes only after the room's identity is committed, and the navigation record is written after the open.
> 4. Each in-room Escape listener that closes a menu runs in the capture phase and calls `preventDefault`. The room closes on Escape only when `defaultPrevented` is false and no call is live.
> 5. The address is written only with `replaceState`, only for a linkable 1:1 crew room, and other hash segments are kept verbatim. Nothing is stripped at install.
> 6. "Link copied" appears only after `writeText` resolves. Otherwise the link is shown to copy by hand.
> 7. No store field, persisted key, dependency, CSS file or backend call is added.
> 8. The new browser config cannot reach a backend: `proxy: {}`, `strictPort`, port 5191, and escapes asserted empty.
>
> **Consumers that must accept it.**
> - `App.tsx`, which installs the host, the URL sync and both hash readers.
> - Every component whose open flag is in the table: `ChatsPanel`, `CrewRosterPanel`, `WardRoomPanel`, `KnowledgeBrowserPanel`, `SettingsPanel`, `BridgePanel`, `AgentProfilePanel`.
> - `BridgeNotifications`' observer and its navigation record.
> - `ProfileChatTab`'s menus and `CallMenu`, with their tests.
> - The isolated specs `conversation-viewport` and `ad1308`.
>
> **Tests that must not change** (apart from 5.5): every existing Vitest file, including `CallMenu.test.tsx`, `AgentProfilePanel.test.tsx`, `AgentProfilePanel.threadKeyed.test.tsx`, `LessonRecordings.test.tsx` and `BridgeNotifications.test.tsx`.
>
> **Live probes.** None. The live vessel and `D:\ProbOS\ui\dist` are out of bounds. Do not use `playwright.config.ts`.

---

## 20. The Captain's live check (after he rebuilds `ui/dist`; no restart; about four minutes)

1. Hard-refresh the HXI (Ctrl+F5).
2. Open the Bridge, expand **Personnel** and choose **Crew**: the crew list opens. Click a crew member: their room opens and the list closes. On your desktop screen the Bridge stays open beside the room.
3. Click **Crew** at the top left (the pill, which opens the conversations list). The room minimizes, and its orb keeps the conversation ring.
4. In the Bridge, expand **Operations** and click its Expand icon. The Work Board fills the screen and the Bridge closes, so **Quick Create** is uncovered.
5. Click an orb. Its room opens. Type a few words in the message box, then press **Escape**: the room closes, and the orb keeps its conversation ring. Click the orb again: your words are still in the message box.
6. Look at the address bar while the room is open: it ends `#view=crew&agent=…`. Click **Copy link** (the link icon, top right of the room). "Link copied" appears. Paste the link into a new tab: the same room opens there.
7. Optional: open the mic menu in a room (the arrow beside the mic) and press Escape. Only the menu closes. Press Escape again and the room closes.
8. Unchanged on purpose: the pill still says **Crew** and the panels keep their places and controls. The named navigation band, the hearing block's overlaps and the roster's keyboard path are slice 2b.

---

## 21. PR text rules (the orchestrator applies them)

- The subject has no `AD-` or `BF-` token and none of the words close, fix or resolve. For example: `HXI holds one place at a time; Escape and room links (slice 2a)`.
- The body says: UI only, the Captain rebuilds `ui/dist` after the merge, and no vessel restart. It carries the review rounds and `Size findings: <n>`, and names the broad gate's label and kind as **Selected gate** in `.github/agents/orchestrator.agent.md` requires (while its status line reads "not in effect", every broad gate is the full gate).
- It ends with `Refs #1363.`
- Before the merge, the orchestrator runs `scripts/nightly_status.py --check-merge` and acts on its exit code (**Nightly merge freeze**, same file).

---

## 22. Follow-ups (numbering continues slice 1's F14 to F21; the orchestrator files one consolidated issue after a duplicate search)

| # | Finding | Evidence | Owner |
|---|---|---|---|
| F22 | `ViewSwitcher`'s fallback writes `mainViewer` from an effect, so a store subscriber cannot tell it from the Captain's choice. 2a special-cases it. | `ViewSwitcher.tsx:15-19` | AD-1308 slice 3: derive the visible stage instead of writing it |
| F23 | Reopening Settings resets its draft, so any close loses unsaved edits. The host refuses to close Settings with a draft, but the Captain's own Close still discards it silently. | `useSettingsStore.ts:163-166,194` | AD-1312 (Settings) |
| F24 | It is unverified whether closing or minimizing the room ends a live call (the call surface unmounts with `ProfileChatTab`). 2a's host and Escape avoid it, and ✕ and Minimize behave as before. | `ProfileChatTab.tsx:950-952,2445-2446`; `AgentProfilePanel.tsx:671-694` | AD-1308 slice 3, with a browser check |
| F25 | Conversations, the roster, the Ward Room and Ship's Records have no Escape and no focus lifecycle. Only the Ship's Locker has Escape. | `bridge/ShipsLockerPanel.tsx:162`; 1a F8 | AD-1308 slice 3 (remaining hosts) |
| F26 | The `_helpers.ts` e2e helper opens Chats by `setState` in default-config specs. Under the host, a room open at that moment minimizes. | `e2e/_helpers.ts:455-470` | the BF for 1a's F1 (default-config specs) |
| F27 | Three components hand-roll clipboard writes. `copyText` now exists. | `ArtifactViewer.tsx:114-124`, `workstation/CodeWorkstation.tsx:205-208`, `bridge/ConnectPhoneCard.tsx:68-76` | AD-1202 later slice (migrate to `copyText`) |
| F28 | `ConnectPhoneCard` reports "copied" when `navigator.clipboard` is undefined: `await undefined` succeeds, so `setCopied(true)` runs. | `bridge/ConnectPhoneCard.tsx:70-71` | a BF (honesty defect; small) |
| F29 | Group rooms have no link. A `room` reference opens as given, so a stale thread id would open an empty room. | S1-D2; S2-D10 | AD-1308 slice 3 |
| F59 | The cleanup of `applyCrewDeepLink`'s deferred path is not re-checked after the open. Injected-only: nothing calls the cleanup re-entrantly (the merged effect calls it once, on the first `hashchange` or the unmount). | `destinations.ts:114-116` (the deferred microtask, `phase === 'decided'`); the M1 Diff Reviewer, 2026-12-04 | AD-1308 slice 3 |
| F60 | `crewHash` reads a key lowercased (`keyOf`), but every reader takes `view` and `agent` exactly (only the value is lowercased), so a hand-typed `#VIEW=agents` or `#Agent=desktop` is dropped although no reader read it as an owned key, and the second loses its desktop hint. Injected-only: no writer in the repo emits a capitalised key. Fix: drop `.toLowerCase()` in `keyOf`, change the `#VIEW=agents&desktop` expectation and its false comment ("or upper-case key") in 6.2-3, add a mutation row. | `roomUrl.ts:27` against `destinations.ts:88-89` and `deepLinkView.ts:50`; the Architect at the round-three brake and an executed probe, 2026-12-04 | the 2a follow-up issue (or AD-1308 slice 3) |
| F61 | `isLinkableCrewId` looks for `compact` and `desktop` in the encoded id only because `entryRoute.ts` tests the hash by substring (F15). When slice 3 replaces that test with a parsed reader, revisit the check. | the Architect at the round-three brake, 2026-12-04 | AD-1308 slice 3 |
| F62 | App's effects are not pinned for teardown or replay counts; `main.tsx` has no StrictMode, so they mount once and tear down only at unload. | the M2+M3 Diff Reviewer, 2026-12-04 | revisit if StrictMode is enabled |
| F63 | Closed in 2a: Copy link showed in a room with a non-group thread override (a task room opened from Chats, `ChatsPanel.tsx:376`) and copied the host's default 1:1 link; the panel now gates on `crewRoomIdOf`, the address sync's test. Left for slice 3: no room with a thread override (a default 1:1 opened from Chats included) has a link. | the Architect, 2026-12-04, reachability shown by the orchestrator's reading | AD-1308 slice 3, with F29 |
| F64 | After an inner layer closes on Escape, keyboard focus falls to `body` (the focused control unmounts), so the next Escape reaches neither the layer's parent nor the room; the cases refocus before it. `ChatsPanel`'s New Chat returns focus to its launcher; the two in-room mounts of New Chat, the Work tab's forms, the Info revision note and the avatar forms do not. Ordinary reach, keyboard only; it costs one click. | the M2+M3 Diff Reviewer, rounds 1 and 2; `EmptyChatAddPeople.tsx:64`, `GroupChatHeader.tsx:346`, `ChatsPanel.tsx:826-828` | AD-1308 slice 3 (a focus-return rule for in-room layers) |
| F65 | `roomKeyOf(a, null)` and `roomKeyOf(a, '')` are the same key (`a\n`) while `crewRoomIdOf` tells them apart, so an empty-string thread override could hide Copy link and leave an earlier manual link row in place. Injected-only for what has been established: a producer that writes an empty override is not established (the Work Board refuses one, `isBoundedId` at `WorkBoard.tsx:104-113`; neither `openDestination` and `openGroupChatThread` nor the thread API refuses one), and the id formats are not a bound either: an explicit `agent_id` is accepted (`src/probos/substrate/agent.py:42`) and thread ids include `system-main-chat` and `system-ships-computer` (`src/probos/threads/__init__.py:118-119`). Only `''` against `null` collides. Fix: validate id domains where the navigation state is admitted, or key the feedback on an identity that keeps null and `''` apart. | the M2+M3 Diff Reviewer, round 2 (R2-B); `host.ts` `roomKeyOf`, `roomUrl.ts:72-73`, `destinations.ts:48-49`, `threadApi.ts:527,580` | AD-1308 slice 3 |

Rows F22 to F29 are filed on #2034 as written above and stay so; F59 to F65 are added by section 25c and are not yet filed. At `1dda87fb`, F24's anchors read `ProfileChatTab.tsx:953-955,2448-2449` and `AgentProfilePanel.tsx:702-725`, and F25's "Ship's Records have no Escape" does not hold: `KnowledgeBrowserPanel.tsx:67-73` closes on a window Escape, unchanged since `b4e3e196` (section 25b). A later follow-up is numbered F66 or higher.

---

## 23. Prior Art and Blind Spots

Date used for the overdue checks: **2026-12-02**.

| Source | Decision | Reason |
|---|---|---|
| Internal: `deepLinkView.ts` (AD-841c), slice 1's `destinations.ts` | **Absorb** | Same pure, type-only, dependency-injected shape and recording-fake tests. |
| Internal: AD-1202 1a `useOverlayLifecycle` (`fallbackFocus`, `defaultPrevented`) | **Absorb** | The room's Escape and anchor are options of the existing hook. No new lifecycle. |
| Internal: #1363 "Default to one primary workspace plus contextual detail" | **Adopt** | The slot is the primary workspace. The Bridge is contextual detail where the screen allows. |
| Internal: `docs/research/` | **Considered** | No study covers HXI navigation, dismissal or URL state. |
| [Radix DismissableLayer](https://www.mintlify.com/radix-ui/primitives/api/dismissable-layer) (via [overlay notes](https://deepwiki.com/radix-ui/primitives/3.1-overlay-components)) | **Adapt** | Innermost layer first, by capture-phase listeners and a `defaultPrevented` gate. 2a gets the same order from three listeners and 1a's gate, with no dependency (1a D2). |
| [APG disclosure navigation](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/examples/disclosure-navigation/) | **Adopt** (2b) | The recommended site-navigation pattern. `role="menu"` is for composite widgets ([MDN](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Roles/menu_role)). |
| [APG dialog pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialogmodal/) | **Adopt** | When the invoker is gone, return focus to an element that supports the workflow (S2-D7). |
| Modal versus standard side sheets (Material) | **Adapt** | A side drawer that sits beside content on wide screens and over it on narrow ones: S2-D2's 800 px rule. |
| `docs/research/reference-projects.md`: AG-UI (*never*), MCP Apps (2026-04-08; overdue) | **Considered, deferred** | Agent-to-frontend streaming and embedded apps. Neither is about navigation, dismissal or URL state. No row was examined, so no row is updated. |

**Blind spots named.**
1. A store subscription cannot tell automatic writes from the Captain's: the ViewSwitcher fallback (S2-D3, F22).
2. Tests that seed several flags in one `setState` would see closures: the "exactly one opened" rule.
3. Closing surfaces can lose work: the Settings draft, a live call, and the workstation document (left out of the table).
4. A portalled window still bubbles keys through React: the avatar window.
5. Writing ids into the hash makes F15 reachable: the filter in `isLinkableCrewId`.
6. The boot deep link must not be stripped before it decides: the sync does nothing at install.
7. The clipboard is missing on a LAN `http` origin: the manual field.
8. The isolated spec that pinned "the roster stays open beside a room" (`conversation-viewport.spec.ts:281`).

---

## 24. Risks not closed

| # | Risk | Mitigation |
|---|---|---|
| R1 | Slice 1, 1a or 1b as built differs from what 2a reads | Re-verified at `1dda87fb` (section 25b); M0 fails closed on any later drift. Status at the build: M0 found no drift. |
| R2 | The completed #1373 journey is proven in jsdom with the real component, not in a browser | 6.5-1 to 6.5-3 use the real `BridgeNotifications`. 1b's isolated spec 5 (`ad1202-bridge-stations.spec.ts:545-575`) drives the cancel half in a browser and runs in M4. `crew-session-live-refresh.spec.ts` (default config) covers the open at 1280 px, where the Bridge stays; its `:328-342` expects the Bridge open, which holds at 1280. The default config proxies to the vessel and is not run here. Status at the build: the browser half ran in M4 (the ad1202 config: 30 passed). |
| R3 | `conversation-viewport.spec.ts` has steps beyond `:281` that assume two slot surfaces coexist | Statically, every other Crew-pill activation follows a room close (`:916`, `:1084-1088`, `:1128`, `:1358-1366`, `:1499-1517`). M4 runs it; the baseline test stops at its known F35a failure (`:387`), so its later steps are unreached until F35a is repaired. Any other failure is a finding: stop and return. Status at the build: M4 ran it: 70 passed, 1 failed, at `:387` and nowhere earlier, so its steps `:278-282` passed. |
| R4 | Escape closing the room while the Captain types may surprise him | The draft is kept (spec 3). S2-D6 can be narrowed to "not from the composer" in one line if he asks. |
| R5 | Screen readers and touch were not tested | Stated as not claimed. |
| R6 | `applyCrewDeepLink`'s deferred cleanup is not re-checked after the open (F59) | Injected-only: nothing calls the cleanup re-entrantly; the merged effect calls it once. |
| R7 | A cleared status timer's handle could name another timer, so the mutation rows `m3` and `m7b` survive | Injected-only: Chromium's id allocator wraps and can reuse an id, no reuse was measured and no test reaches one (section 14's note under the table); the production assignments stay. |
| R8 | After an inner layer closes on Escape, keyboard focus falls to `body` (F64) | Ordinary reach, keyboard only; it costs one click; recorded for slice 3 (section 22). |
| R9 | `roomKeyOf(a, null)` equals `roomKeyOf(a, '')` (F65) | Injected-only for what has been established; recorded for slice 3 (section 22). |

---

## 25. Verified Against Codebase (2026-12-02, `b4e3e196db78e53abbb07233a68c34218100e87e`; re-verified 2026-12-03 at `1dda87fb9e7037a41ab2a3dc4d5b8a0c20383b7f`)

This section and 25a are the record of the first verification, at `b4e3e196`. Section 25b re-verifies every anchor at `1dda87fb`, re-runs the absence checks and lists every line that moved; the body of the contract cites the `1dda87fb` lines.

Read, Grep, Glob and `git` only. No test, build or install was run. Grep and Glob are the tools' `rg` equivalents. "Non-test" excludes `__tests__/`, `test/`, `*.test.*` and `*.spec.*`.

```text
git rev-parse HEAD                     b4e3e196db78e53abbb07233a68c34218100e87e
git rev-parse origin/main              be749176c7e44fdc7c0145e3e20b870242fa4d73
git diff --stat b4e3e196 origin/main -- ui      (empty)
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py
  git log AD-1391; GitHub issue titles AD-1419 (1655, not truncated); prompts AD-1391; CEILING AD-1419; NEXT AD-1420
gh issue view 1363      OPEN; slice 2 = "Shared host lifecycle and migration of room/Bridge/navigation surfaces,
                        preserving context, drafts, selected crew and camera"; names: crew, conversations, work,
                        knowledge, attention, settings; "one primary workspace plus contextual detail"
Read ui/src/App.tsx (whole)                     :92-94 legacy reader; :121 AgentProfilePanel; :138-141 indicators;
                                                :150 ApprovalsCenter; :154-156 badge slot top 12 left 12 z 25
rg open flags (useStore.ts)                     :495 bridgeOpen; :591 wardRoomOpen; :624 crewManifestOpen; :639 chatsOpen;
                                                :653 knowledgeBrowserOpen; :1643-1780 initial values
Read useStore.ts:1900-1935, 1995-2014, 2140-2151, 2240-2255
                                                1906-1922 open actions; 1928 closeAgentProfile; 1930-1931, 1949;
                                                2009-2013 openChats/closeChats/openWorkstation/closeWorkstation (doc cleared);
                                                2140-2147 knowledge; 2243-2255 minimize (conversation minimized, nulls thread
                                                and notificationNavigation)
rg "openWardRoom|closeWardRoom|openPersonnelConsole" useStore.ts     :2510-2511, :2533, :2604-2605
rg "export (interface|type) (HXIState|SettingsState)" store          useStore.ts:465; useSettingsStore.ts:41
Read useSettingsStore.ts:157-168; rg draft     :42 open; :46-47 draft/draftCount; :163 open:true; :165-166 draft reset; :194
rg "\.minimized\b|minimized:" ui/src (non-test)   canvas/agents.tsx:269,296,347; useStore.ts:2249,2276,2296,2304
rg "composerDrafts|chatDrafts" useStore.ts      :683-684, :1804-1814, :2991-2993
Read BridgeNotifications.tsx:95-204             :99-107 sourceVisible; :116-127 cancel; :137-153 observer + subscription;
                                                :161-162 torn down; :193 setChatThread; :194 open; :195-201 record
Read ProfileChatTab.tsx:672-713                 :682-689 mic, :703-710 screen: bubble-phase document listeners
Read CallMenu.tsx:66-87                         :76-81 bubble-phase document listener
rg "Escape" profile tree, ArtifactDrawer        AddParticipantPopover.tsx:103-105 (preventDefault); GroupChatHeader.tsx:147;
                                                ArtifactDrawer.tsx:321-326 (preventDefault + stopPropagation);
                                                LessonRecordings.tsx:286-290 (stopPropagation)
rg createPortal ui/src/components (non-test)    CrewAvatarPopout.tsx:217 (role=dialog :219, z 1000 :231); IntentSurface x3
rg "meetingActive|CallMenu" ProfileChatTab.tsx  :950-952; :2445-2446 active={meetingActive}
rg "export function" profileThreadResolution.ts :12-18 resolveProfileThreadId
Read AgentProfilePanel.tsx:100-160, 355-465, 660-740   :106 activeTab; :128-151 size key and clamp; :366 return null;
                                                :385-395 tabs; :398-419 root (z 27 :411); :442-460 title; :664-666 glyph;
                                                :671-694 Minimize/Close; :699 visionError row; :706-731 tabs
Read IntentSurface.tsx:970-1080                 :63 active; :998-1022 launcher; :1025 BridgePanel; :1028 ViewSwitcher;
                                                :1032-1053 Crew pill (!active; testid crew-collab-pill; openChats)
Read ViewSwitcher.tsx (whole)                   :15-19 kanban -> work fallback; :21 null on canvas; :33 top 12 left 12 z 25
Read CrewRosterPanel.tsx:46-62, 80-270          :46 crewManifestOpen; :48 close; :62 pos {60,60}; :107-113 360x520 z 25
Read stations.tsx:40-215                        :94 Expand setState; :104 openWardRoom; :106 openChats; :118 crew;
                                                :134 knowledge; :146 work stage; :204 settings
rg "(wardRoomOpen|chatsOpen|crewManifestOpen|knowledgeBrowserOpen|bridgeOpen): true|mainViewer: '" (non-test)
                                                deepLinkView.ts:67,70; AgentTooltip.tsx:186; useStore.ts:1931,2009,2141,2511;
                                                stations.tsx:94,146,158,169; GlassTaskCard.tsx:56; ViewSwitcher.tsx:17
Read deepLinkView.ts:24-88                      :26-36 targets; :48-56 parse; :64-86 dispatch
Read entryRoute.ts (whole)                      :9-11 substring match
rg "hashchange|replaceState|pushState|navigator\.clipboard" ui/src (non-test)
                                                ArtifactViewer.tsx:117; CodeWorkstation.tsx:208; ConnectPhoneCard.tsx:70
Read ArtifactViewer.tsx:110-125; ConnectPhoneCard.tsx:62-79
rg "<App\s*/>|from '\.\./App'" ui/src           main.tsx; App.bf710.test.tsx; Artifact.ad1074c.test.tsx
Read Artifact.ad1074c.test.tsx:360-420          renders <App/> for the intent-surface artifact flow; opens no slot surface
rg "key: 'Escape'|\{Escape\}" profile/room tests   AddParticipantPopover.test:116; AgentProfilePanel.test:87;
                                                threadKeyed:209; CallMenu.test:65 (document); LessonRecordings.test:351
Read AgentProfilePanel.test.tsx:74-93; AgentProfilePanel.threadKeyed.test.tsx:195-216
rg "BRIDGE|bridgeOpen|...Open" ui/e2e           conversation-viewport:274; crew-session-live-refresh:236-443; fault-visibility:125
Read crew-session-live-refresh.spec.ts:320-349, 455-478; conversation-viewport.spec.ts:266-290
rg "crew-collab-pill|Close profile|SHIP'S COMPLEMENT|Close Bridge" conversation-viewport.spec.ts (with context)
rg "setViewportSize|test\(" conversation-viewport.spec.ts   baseline test :72 (no resize before :549)
rg "name:|viewport" playwright.issue1369.config.ts          one project, desktop 1440x1000 (:32)
rg "519[0-9]|518[0-9]" ui/*.config.ts           5187, 5189, 5197
rg '"zustand"|"react":' ui/package.json         zustand ^5.0.0; react ^19.0.0
```

### Absence Verified (2026-12-02)

```text
1 CLAIM: no opener closes another surface
  RUN:   Read each open action (useStore.ts:1930-1931, 2009, 2140-2141, 2510-2511; useSettingsStore.ts:159-166);
         rg "(…Open): true" (above)
  FOUND: each sets only its own flag (openSettings also its draft); no other writer of these flags outside tests
  HOLDS: yes
2 CLAIM: no hashchange listener, no replaceState/pushState in production code
  RUN:   rg "hashchange|replaceState|pushState|navigator\.clipboard" ui/src (non-test)
  FOUND: clipboard only (3 files); the replaceState hits are in useConsultedTrace.test.ts
  HOLDS: yes
3 CLAIM: no in-room document keydown listener uses the capture phase
  RUN:   rg "addEventListener\('keydown'|removeEventListener\('keydown'|key === 'Escape'" ui/src/components/profile (non-test)
  FOUND: ProfileChatTab.tsx:686,689,707,710; CallMenu.tsx:78,81 (no third argument)
  HOLDS: yes
4 CLAIM: only App-rendering tests would see the host
  RUN:   rg "<App\s*/>|from '\.\./App'|from '\./App'" ui/src
  FOUND: main.tsx, App.bf710.test.tsx (?raw), Artifact.ad1074c.test.tsx (opens no slot surface)
  HOLDS: yes
5 CLAIM: no existing clipboard helper to reuse
  RUN:   rg "navigator\.clipboard" ui/src (non-test); Glob ui/src/**/*clipboard*
  FOUND: three inline uses; no helper module
  HOLDS: yes
6 CLAIM: ports 5191 (2a) and 5199 (2b) are free
  RUN:   rg "519[0-9]|518[0-9]" ui/*.config.ts; slice 1 and 1a prompts
  FOUND: 5187, 5189, 5197 in configs; 5193 (1a), 5195 (slice 1) reserved
  HOLDS: yes
7 CLAIM: no automatic (non-user) writer of activeProfileAgent besides the eight openers
  RUN:   slice 1 absence 5 (same SHA): rg "activeProfileAgent\s*:|activeProfileThreadId\s*:" (non-test)
  FOUND: store actions only
  HOLDS: yes
```

### Evidence for the M1-review amendments (2026-12-04, read at `1dda87fb`)

```text
rg "useEffect\(\(\) => applyCrewDeepLink" ui/src/App.tsx
  99:  useEffect(() => applyCrewDeepLink(window.location.hash, { store: useStore }), []);   (the line M2 replaces)
rg "return \(" ui/src/__tests__/App.bf710.test.tsx
  62:  const start = source.search(/return \(\r?\n/);   (arrow-form effects do not match)
rg "meeting_active" ui/src/components (non-test)
  ProfileChatTab.tsx:954   !!(activeThreadId && (...)?.meeting_active)
  ProfileChatTab.tsx:964   return !!( resolvedThreadId && (...)?.meeting_active
  GroupChatHeader.tsx:54   const meetingActive = !!(thread.metadata ...)?.meeting_active;
rg "notificationNavigation: null" ui/src/store/useStore.ts
  1907, 1918 (openAgentProfile / openGroupChatThread), 1928 (closeAgentProfile), 2254 (minimizeAgentProfile)
rg '"lib"' ui/tsconfig.json
  5:    "lib": ["ES2020", "DOM", "DOM.Iterable"],   (isWellFormed() is ES2024, not typed)
rg "\bF59\b|\bF6[0-9]\b" prompts/; gh issue view 2034 --comments
  only this contract's "F59 or higher" line; #2034 names none   (F59 is free)
```

### Evidence for the round-2 amendments (2026-12-04, read at `2e0f263e`, the repaired M2+M3 candidate)

```text
the import closure of ui/src/components/profile/AgentProfilePanel.tsx
  (relative import, import() and export-from edges; test files excluded): 132 modules
markers searched in each module: <input|<textarea|<select; contentEditable;
  role="dialog|menu|listbox|alertdialog|form|combobox|tooltip"; createPortal; Escape;
  onKeyDown or a window/document 'key...' listener; useOverlayLifecycle;
  aria-haspopup|aria-expanded|aria-modal|role="menuitem|option|radiogroup|switch"
23 modules carry a marker. What each is under S2-D6:
  layers (each takes its own Escape: a React handler on its root, or a capture listener for a menu):
    chats/NewChatModal.tsx; profile/ProfileWorkTab.tsx (create form, template picker); profile/ProfileInfoTab.tsx (voice revision note);
    profile/CrewAvatarEditor.tsx (editor form); profile/CrewAvatarPopout.tsx (the window, and its revision note);
    profile/AddParticipantPopover.tsx; profile/GroupChatHeader.tsx (title editor, convert); artifacts/ArtifactDrawer.tsx;
    profile/lessons/LessonRecordings.tsx (delete confirmation); workspace/WorkspaceFilesRail.tsx (artifact preview, Start Work dialog);
    profile/ProfileChatTab.tsx and profile/CallMenu.tsx (the mic, share and call menus: capture-phase listeners);
    ui/overlay.ts (the room's own hook, which returns on a cancelled Escape)
  not layers (always shown, or no dismiss control):
    profile/AgentProfilePanel.tsx (the read-only Room link field holds nothing typed or chosen; a hidden VRM file input),
    profile/ProfileChatTab.tsx (the composer; a hidden file input), profile/ProfileInfoTab.tsx (the voice settings),
    profile/ProfileHealthTab.tsx (a range), profile/ProfileMemoryTab.tsx (a checkbox), profile/lessons/LessonStart.tsx,
    artifacts/ArtifactViewer.tsx (the version select, inside the drawer), a2ui/A2UIFormCard.tsx and
    capability/CapabilityRequestCard.tsx (cards in the transcript with Submit, or Approve and Deny, and no dismiss),
    workspace/TodosList.tsx (the owned-steps repair editors open from a button and have no close control; Edit note and
    Reassign use window.prompt), profile/ConsultedEvidence.tsx (a disclosure toggle), profile/MicIndicator.tsx (a glyph)
the avatar window's two forms (the layers added by R2-A): CrewAvatarEditor.tsx:292 (role="form", Cancel at :531) and
  CrewAvatarPopout.tsx:577 (revision-textarea-wrap; its toggle is request-revision-btn :531)
the window's own handler already yields to a cancelled key: CrewAvatarPopout.tsx:224 (`!e.defaultPrevented`)
rg "typeof data.id === 'string'" ui/src/components/sidebar/threadApi.ts
  527, 580   (a thread id is checked to be a string and nothing more: F65)
```

---

## 25a. Drift table

### Against the AD-1308 slice 1 prompt (drafted 2026-12-02 at `b4e3e196`; merged 2026-12-03 as `fc3a7d3c`)

| Slice 1 statement | 2a reading |
|---|---|
| S1-D1: "Slice 2 adds `tab?` together with the host and the persisted presentation state" | **Revised** (S2-D11): no `tab`. The room keeps its tab across a close, and nothing in slice 2 consumes one. |
| S1-D5: "Versioning comes with the first layout key that slice 2 migrates" | **Revised** (S2-D12): slice 2 migrates no key. The scheme is decided and is first built by slice 3's "restored-layout migration" (#1363 slice 3). |
| S1-D6 / F18: `closeOnEscape: false` | **Settled** (S2-D6); two slice-1 pins inverted (5.5) |
| S1-D6 / F19: no `fallbackFocus` | **Settled** (S2-D7) |
| S1-D8: never closes or inerts another surface | **Superseded** by the host. The #1373 order is kept (S2-D5). |
| F20, F21 | **Settled** (S2-D8, S2-D9) for 1:1 crew rooms; group rooms are F29 |
| F12, F13, F14, F16, F17; 1a F4 | **2b**, except F13 (Lessons controls), reassigned to the AD-1202 Dialog slice with F6, so that `LessonRecordings` is changed once |
| 1a F8 (focus after closing the docked Ward Room) | Not needed for host closures: the surface that opened takes focus. The Captain's own close is F25. |
| 1a F9 | **Settled** (the slot below 800 px; the stage rule) |
| F15 | Still slice 3. 2a avoids writing ids that would trip it. |
| Section 16: "Slice 2 adds the `wardroom` kind when the Ward Room joins the host" | **Not needed.** The host watches `wardRoomOpen`; the Ward Room's openers (`stations.tsx:99-102,112` at `1dda87fb`, `deepLinkView.ts:80`) are untouched. No `DestinationRef` kind is added in slice 2. |
| Section 4.1: `applyCrewDeepLink(hash, deps)` | **Extended** with an optional third argument (4.3) |
| Spec port 5195 | 2a uses 5191 |

### Against the AD-1202 slice 1a prompt (revised 2026-12-02 at `b4e3e196`; merged 2026-12-03 as `54505c33`)

| 1a statement | 2a reading |
|---|---|
| 4.7 `fallbackFocus`, `closeOnEscape`, the `defaultPrevented` gate | used; M0 reads the hook |
| 4.4 `IconButton` | used for Copy link and Dismiss |
| 4.8 `BRIDGE_PANEL_ID`; closed Bridge `inert` | used by spec 2 |
| Section 8: "AD-1308 must keep 'open the room, then close the Bridge'" | kept by construction (S2-D5) |
| D14 hearing fixture | reused |
| Port 5193 | 2a uses 5191 |

### Against the 2026-11-28 verification (`prompts/_hxi_verify_answer.md`, at `3e286500`)

| Anchor | At `b4e3e196` | Status |
|---|---|---|
| B1: z ranges 20, 25, 26, 27, 30, 40, 100, 998, 999 | unchanged; `CrewAvatarPopout` at 1000 (`:231`) adds one | held, with one addition |
| B1: `CrewRosterPanel :122`, unmounted when closed | `App.tsx:124`, `CrewRosterPanel.tsx:87` | moved |
| B3-1, B3-4 | `stations.tsx:146`; no mutual exclusion (absence 1) | held; settled by 2a |
| B3-5 (Crew pill over the docked Ward Room header) | `IntentSurface.tsx:1038`; `WardRoomPanel.tsx:250-257` | held; 2b |
| B3-6 (global chat hides Crew) | `IntentSurface.tsx:1032` | held; 2b |
| B4 (unversioned keys) | unchanged; slice 1 and 2 add none | held; S2-D12 |
| Risk 4 (additive migration, never `hxi_chat_history`) | adopted in S2-D12 | held |
| Risk 5 (#1373 cancellation) | `BridgeNotifications.tsx:99-162` | held; S2-D5 |
| Decision 8 (taxonomy in slice 2, inside the envelope) | S2-D14 | settled |

### 25b. Drift against the merged slices (2026-12-03)

Read at `1dda87fb9e7037a41ab2a3dc4d5b8a0c20383b7f` with Read, Grep, Glob and `git` only; no test, build or install was run. `git diff --name-status b4e3e196 1dda87fb -- ui` lists 71 files; a file it does not list is byte-identical to the first verification, so its anchors hold unchanged (among them `useStore.ts`, `useSettingsStore.ts`, `CallMenu.tsx`, `CrewAvatarPopout.tsx`, `ViewSwitcher.tsx`, `deepLinkView.ts`, `entryRoute.ts`, `ProfileInfoTab.tsx`, `ArtifactViewer.tsx`, `ConnectPhoneCard.tsx`, `CodeWorkstation.tsx`, `AgentTooltip.tsx`, `GlassTaskCard.tsx`, `profileThreadResolution.ts`, `e2e/_helpers.ts`, `e2e/conversation-viewport.spec.ts`, `crew-session-live-refresh.spec.ts` and every existing test file 5.5 and section 19 name, except the two slice-1 files in 5.5). `git diff --stat bdf03fbe 1dda87fb -- ui` is empty.

| File | At `b4e3e196` or as the prompt read it | At `1dda87fb` | Decision or count |
|---|---|---|---|
| `navigation/destinations.ts` (slice 1) | id rule inline in `parseCrewDeepLink` | private `isAgentId` `:71-74`, called at `:90`; `DestinationRef :20-22`, `DestinationOutcome :25`, `openDestination :41`, `parseCrewDeepLink :85-91`, `applyCrewDeepLink :101-122` (deferred open `:114-116`); slice 1's id cases are 6.1-14 to 16 (`destinations.ad1308.test.ts:139,145,154`) and its apply cases 6.1-19 to 24 (`:172-242`) | 4.3 renames and exports `isAgentId`; none |
| `navigation/navigate.ts` (slice 1) | prompt 4.2 | `:5-7`, as specified | none |
| `AgentProfilePanel.tsx` (slice 1) | lifecycle from the prompt; `return null :366`; glyph `:664-666`; Minimize `:671`; Minimize/Close `:671-694`; `visionError :699`; root z 27 `:411` | lifecycle `:368-385` (`closeOnEscape: false` `:384`); `return null :387`; root `div` from `:419` with `onKeyDown :423` and `z.room :436`; title-bar group `:493`; glyph `:695-697`; Minimize `:702-713`; Close `:714-725`; `visionError :730`; `CrewAvatarPopout` inside the root `:811`; clamp `:150-153` | 4.5 anchors only; none |
| `ProfileChatTab.tsx` (slice 1) | mic `:682-689`, screen `:703-710`, `meetingActive :950-952`, `CallMenu :2445-2446` | `:685-692`, `:706-713`, `:953-955`, `:2448-2449` (+3); the SEARCH text of section 3 is unchanged | none |
| `App.tsx` (slice 1) | legacy reader `:92-94`; crew effect from the prompt; `AgentProfilePanel :121`; badge slot `:154-156` | `:93-95`; crew effect `:99`, exactly as 4.7 quoted; `:126`; roster `:129`; badge slot `:159-161`; type-to-focus `:55-68` | none at the merge; since 25c, M2 replaces the `:99` effect with the merged one |
| `IntentSurface.tsx` (1a, slice 1) | toggle `:1000`; pill `:1032-1053`, button `:1033-1036` | `BridgeLauncher :1006-1010` (toggle `:1009`); `BridgePanel :1013`; `ViewSwitcher :1016`; pill `{!active && (` `:1020`, button `:1021-1024`, position `:1026`, word `Crew :1039` | none |
| `bridge/BridgeLauncher.tsx`, `BridgePanel.tsx` (1a; 1b changed comments only) | from the 1a prompt; Bridge style `:366-375` | `BRIDGE_PANEL_ID :4`; panel `id :345`, `closedSurfaceProps(open) :350`; fixed, 380 px, `maxWidth: '100vw'` `:352-355`; the Bridge's own `fallbackFocus` to the launcher `:303` | spec 2 gains a palette note; none |
| `components/ui/overlay.ts`, `IconButton.tsx` (1a) | 1a prompt 4.7, 4.4 | as 4.7 now states | none; M0 still reads the hook |
| `bridge/stations.tsx` (1a) | Expand `:94,146`; openers `:104,106,118,134,204` | Communications Expand calls `setWardRoomView` and `openWardRoom` `:99-102`; Operations Expand `:154`; Ward Room `:112`, Chats `:114`, Crew `:126`, Records `:142`, Settings `:212` | none: the host watches flags (S2-D2, S2-D3) |
| `bridge/BridgeNotifications.tsx` (slice 1, 1b) | `:99-162`, `:193-201` | `handleOpen :103-210`; `sourceVisible :106-114`; cancel `:123-134`; observer and subscription `:139-160`; torn down `:168-169`; checks `:172-199`; `setChatThread :200`, `navigate :201`, record `:202-208` | S2-D5's order holds; anchors only |
| `CrewRosterPanel.tsx` (slice 1) | open `:46`, close `:48` | `:47`, `:49`; a row calls `navigate` (`:206`) and the roster stays open, so 5.5 row 3 still holds | none |
| `ChatsPanel.tsx`, `NewChatModal.tsx` (slice 1) | `:377-379`; `:48-52` | `:375-377` (`navigate` then `close()`); `:46-50` | none |
| `canvas/agents.tsx` (slice 1) | `:269,296,347` | `:270,297,348` | none |
| `e2e/ad1308-crew-room.spec.ts` (slice 1) | fixtures from the prompt (threads, thread list) | `assetPaths :47-60`, warm-up `:62-105`, `fixtures() :110-125` (no thread fixtures), isolation call `:137-141`; test 4 `:239-268`; test 1's comment `:215` now stale | section 9 setup follows the built spec; 5.5 adds a comment-only step; no count change |
| `AgentProfilePanel.focus.ad1308.test.tsx` (slice 1) | case 7 from the prompt | `:192` | none |
| `playwright.ad1202.config.ts` (1b) | 1a's spec only | `testMatch` `:11` runs 1a's and 1b's specs | M4's `ad1202` run includes 1b's spec; no 2a count change |
| `conversation-viewport.spec.ts` (unchanged) | assumed green | its baseline test is red on main at `:387` (#2034 F35a; 1b section 25c item 6) | M4, acceptance 4 and R3 expect that one failure; no count change |
| `ad1202-bridge-stations.spec.ts` (1b) | none | spec 5 `:545-575` cancels a pending card open by closing the Bridge, in a browser | section 7 and R2 restated |
| `KnowledgeBrowserPanel.tsx` (unchanged) | F25: "Ship's Records have no Escape" | a window Escape closes it (`:67-73`) | F25's text is wrong as filed on #2034; erratum here (section 22), row kept |

**Absence re-verified (2026-12-03, at `1dda87fb`).**

```text
1 CLAIM: no opener closes another surface
  RUN:   rg "(wardRoomOpen|chatsOpen|crewManifestOpen|knowledgeBrowserOpen|bridgeOpen): true|bridgeOpen: !|mainViewer: '" ui/src (non-test)
  FOUND: deepLinkView.ts:67,70; AgentTooltip.tsx:186; useStore.ts:1931,2009,2141,2511; GlassTaskCard.tsx:56;
         IntentSurface.tsx:1009; stations.tsx:154,166,177; ViewSwitcher.tsx:17 (each sets only its own flag)
  HOLDS: yes
2 CLAIM: no hashchange listener, no replaceState/pushState in production code
  RUN:   rg "onPointerMissed|hashchange|replaceState|pushState|navigator\.clipboard" ui/src
  FOUND: replaceState only in tests (useConsultedTrace, crewScopeFetch, ttsPlaybackSignal, BridgeNotifications.preClear,
         hearingApi, threadApi.crewSession, LessonRecordings); clipboard ArtifactViewer.tsx:117, CodeWorkstation.tsx:208,
         ConnectPhoneCard.tsx:70
  HOLDS: yes
3 CLAIM: no in-room document keydown listener uses the capture phase
  RUN:   rg "addEventListener\('keydown'|removeEventListener\('keydown'" ui/src/components (non-test)
  FOUND: ProfileChatTab.tsx:689,692,710,713; CallMenu.tsx:78,81 (no third argument)
  HOLDS: yes
4 CLAIM: only App-rendering tests would see the host
  RUN:   rg "<App\s*/>|from '\.\./App'|from '\./App'" ui/src
  FOUND: main.tsx:48; App.bf710.test.tsx (comment; ?raw only); Artifact.ad1074c.test.tsx:9,394
  HOLDS: yes
5 CLAIM: no existing clipboard helper to reuse
  RUN:   Glob ui/src/**/*{clipboard,Clipboard}*; rg navigator.clipboard (above)
  FOUND: no file; three inline uses
  HOLDS: yes
6 CLAIM: ports 5191 (2a) and 5199 (2b) are free
  RUN:   rg "PORT|51\d\d" ui/*.config.ts
  FOUND: fixed 5173, 5187, 5189, 5193, 5195, 5197; ad1174, ad1192, approval-ui and consulted-evidence pick an owned port
         at run time (strictPort makes any clash fail loudly)
  HOLDS: yes
7 CLAIM: no automatic (non-user) writer of activeProfileAgent besides the store actions
  RUN:   rg "activeProfileAgent\s*:|activeProfileThreadId\s*:" ui/src (non-test)
  FOUND: useStore.ts:529,535 (types), 1666,1668 (initial), 1908,1911,1919,1920,1928,2254 (actions);
         profileThreadResolution.ts:14 (a parameter)
  HOLDS: yes
8 CLAIM: nothing sets Canvas.onPointerMissed (F53 still open)
  RUN:   rg "onPointerMissed" ui/src (run 2 above)
  FOUND: navigationPaths.ad1308.test.tsx:201 (a comment) only
  HOLDS: yes
9 CLAIM: the avatar window has no Escape handler
  RUN:   rg "createPortal|role=\"dialog\"|onKeyDown|Escape" ui/src/components/profile/CrewAvatarPopout.tsx
  FOUND: createPortal :4,217; role="dialog" :219; no onKeyDown, no Escape
  HOLDS: yes
10 CLAIM: nothing yet uses fallbackFocus in the room, the id hxi-conversations or 2a's new names
  RUN:   rg "fallbackFocus|hxi-conversations|CONVERSATIONS_LAUNCHER_ID|installShellHost|copyText" ui/src
  FOUND: fallbackFocus only in overlay.ts, its test and BridgePanel.tsx:303; none of the others
  HOLDS: yes
11 CLAIM: 2a's new files collide with nothing
  RUN:   Glob ui/{e2e/ad1308s2*,playwright.ad1308s2*,vite.ad1308s2*,src/navigation/host*,src/navigation/roomUrl*,
         src/navigation/**/*s2*,src/components/profile/__tests__/*s2*}; git ls-files ui/e2e ui/src/navigation ui/src/components/ui
  FOUND: no match
  HOLDS: yes
```

**Collisions and guards (2a's code in the tree, read statically).**
- `testMatch`: `playwright.ad1202.config.ts:11` (a regexp on `ad1202-bridge-(shell|stations)`) and `playwright.ad1308.config.ts:11` (`ad1308-crew-room.spec.ts`) do not match `ad1308s2-host.spec.ts`; 2a's config matches only its own spec.
- `singleEntry.guard.ad1308.test.ts` scans every non-test `src` file for `.openAgentProfile`, `.openGroupChatThread` or a bare call of either (`:9-18`). 2a's code names neither: the host calls `minimizeAgentProfile` and the close actions (4.1), and the hash reader opens a room only through `applyCrewDeepLink`, inside the allowlisted `destinations.ts`. Its probe list (`:37-42`) is unaffected. Nothing in 2a opens a room or a thread directly.
- `convertedAreas.guard.test.ts` scans nine files by `?raw` import (`:14-22`); none is a 2a file, so `components/ui/clipboard.ts` (not a control), the room's native read-only `input` and the edits to `IntentSurface.tsx`, `AgentProfilePanel.tsx` and `App.tsx` are outside it. Its shared-control import rule (`:65`) does not name `clipboard`.
- `?raw` pins on 2a's files: `App.bf710.test.tsx:62` (`return (` plus newline; 2a's effects are arrows), `AgentProfilePanel.ad1074a.test.tsx:14` (no `>` in the `ProfileChatTab` props), `CallMenu.test.tsx:70` (emoji only) and six `ProfileChatTab.*` `?raw` tests plus `voice.balancedEnd.test.tsx:20`, none of which reads the Escape listeners (rg `keydown|'Escape'|MenuOpen\(false\)` over them finds none).
- AD-1202 slice 1b's 28 paths (`git diff --name-only 4089fb44 bdf03fbe`): 2a edits none under `ui/`; it shares only `PROGRESS.md`, `DECISIONS.md` and the ledger pair, as every slice does.

**F53 (the Captain's open decision on #2034).** No 2a decision, rule, test or spec step assumes either answer: the host acts only on opens (6.1-5: a close closes nothing), the address sync strips on any close, focus return runs whichever way the room closes, and no test or spec step clicks empty canvas. 2a does not edit `CognitiveCanvas.tsx` (section 11).

**Orchestration text.** Sections 16 and 21 now point to `.github/agents/orchestrator.agent.md` for the gate (full while the selected gate is not in effect), the PR body's gate label and kind, and `scripts/nightly_status.py --check-merge` before the merge; sections 17, 18 and 26 copy no gate rule.

### 25c. Amendments after the reviews (2026-12-04)

Items 1 to 14: after the M1 review (gpt-6.1-sol, not ready; the Architect decided Q1 to Q6 and the orchestrator A1 to A8). Items 15 to 18: the M1 repair rounds 2 to 5. Items 19 to 21: the M2+M3 review rounds 1 to 3. Item 22: the build record, after the M2+M3 round 4 and the M4 review.

**Rule for the text of every amendment below (the Architect, round-three brake on M2+M3, 2026-12-04).** A factual sentence about something outside the diff (an engine, an id format, a reachability path) carries a file:line, spec-section or engine-source pointer, or is worded "not established". All three of round 3's contract findings (R3-B, R3-C and R3-D) were unsourced recollections of mine.

1. S2-D5 (section 3) and the DECISIONS text (section 17): "never writes `notificationNavigation`" -> "the host itself calls no record setter; the room actions it calls clear the record as they always have" (Q1). 4.1's installer row and section 26 item 3 say the same.
2. S2-D5's pins: "Test 6.5 and mutations 4 and 5" -> "Tests 6.5 and 6.1-21 and mutation rows 4 and 24"; section 8: "mutation 4"/"mutation 5" -> "mutation row 4" and "row 24" (Q1, A5).
3. 6.1-21: retitled; pins (i) no `setNotificationNavigation` call, (ii) the record cleared only by the room's minimize, (iii) a pending record closes nothing, at 390 and 1440, seeded with a non-null record (Q1).
4. 4.1 `roomMeetingActive`: `=== true` -> truthiness, with the three call-control anchors; 6.1-19 adds `1` and `"false"` (Q3, A4).
5. 4.2 `crewHash` key rule: raw lowercased -> percent-decoded, then lowercased; 6.2-3 and 6.2-4 add encoded-key cases (Q4).
6. 4.2 `isLinkableCrewId`: adds well-formed UTF-16 (lone-surrogate regex); 6.2-7 adds `'a\uD800'` (Q5).
7. 4.2 `installHashNavigation`: gains `initial?: () => void`, the starting value of `cleanup`; 6.2-13 asserts it runs before the first apply and on teardown (Q2).
8. Section 5 Section 2 (M2): the slice 1 SEARCH/REPLACE and the three added effects -> one merged effect in place of `App.tsx:99`, then the host and sync effects; the legacy `applyDeepLinkView` boot call unchanged. 4.7, M0 check 4, the M2 row of section 13 and 25b's `App.tsx` row say so (Q2, A8).
9. 6.1-20: adds the real `openGroupChatThread('a1', 't1')` step after a two-open `setState` (A1).
10. 6.2-10: direct `writeHash` cases for `'#'` and `''` (A3). 6.3-2 and 6.3-3: inside `onOutcome`, `openAgentProfile` was already called (A2).
11. 6.5: 8 -> 9 cases, adding 6.5-9 (a boot link cancelled by a `hashchange`); the slice 61 -> 62 Vitest cases (header and 6 total) (Q2, A6).
12. Section 14: row 4 kills on 6.1-21(iii); row 13 notes 6.2-7's lone-surrogate assertion; row 23 also kills on slice 1 spec 2; new rows 24 (`setNotificationNavigation` called), 25 (`initial` ignored), 26 (raw key), 27 (room identity from the agent alone) (Q1, Q2, Q4, Q5, A1).
13. Section 15: an audit line for the merged effect. Section 22: F59 (the deferred path's cleanup not re-checked after the open). Section 24: R6 (Q2, Q6).
14. Section 25: evidence for the `App.tsx:99` replacement, the truthiness anchors, the record-clearing actions, the ES2020 `lib` and F59's number.
15. 4.2 `isLinkableCrewId` (orchestrator, 2026-12-04, M1 repair round 2): the lone-surrogate regex has no lookbehind. Vite 6's default build target includes Safari 14, a lookbehind needs Safari 16.4, and the regex runs at module load, which M2 puts in the bundle. 6.2-7's not-linkable list gains `'a\uDC00'` and `'😀\uDE00'`; the counts are unchanged.
16. 4.2 `crewHash` (orchestrator, 2026-12-04, M1 repair rounds 3 and 4): a segment's key is read as a reader reads it (only the first segment of the input loses a leading `?`), and a kept `?`-led segment that would become the first one gets an empty segment in front. 6.2-3 and 6.2-4 gain the assertions named there; section 14 gains rows 28 to 30; the counts are unchanged. Found by the round 2 delta review (a later `?view=wardroom` was deleted) and confirmed by an executed probe over 17,724 generated cases; the first repair left the set path and a `?` inside a value unpinned, which a mutation row each found.
17. S2-D8's last row and 4.2 `isLinkableCrewId` (orchestrator, 2026-12-04, M1 repair round 4, found by the round 3 delta review and confirmed by an executed probe over 65,000 generated ids: 3,423 leaked): the `compact` and `desktop` filter tests the ENCODED id, after the well-formedness test, because `entryRoute.ts` lowercases the encoded hash and an encoded byte can supply the first letter of the word. 6.2-7 gains the ids and the router assertions named there; section 14 gains row 13b; the counts are unchanged. `entryRoute.ts` is not edited (F15 stays slice 3). Not claimed: replacing an owned `view` segment can remove a routing word that the segment's value held (`#view=compact`); that value is not a view the app reads, and only a reload of the link would show it.
18. S2-D8's last row, 4.2 `isLinkableCrewId`, section 14 row 13b and section 22 (orchestrator, 2026-12-04, M1 repair round 5, found by the round 4 delta review): 6.2-7's refused list gains `',ompact'` and `'=esktop'`, and its router premises gain the same two ids. `encodeURI` spares `,` and `=`, whose escapes `%2C` and `%3D` end in C and D, so a gate that encoded with `encodeURI` would let both ids through, and no assertion failed under that change: the mutation row for it survived and was recorded as equivalent without listing the characters on which the two functions differ (`; , / ? : @ & = + $ #`). Executed: over ASCII and the earlier corpus an `encodeURI` gate leaks on exactly `,` and `=`, the production gate on none, and it over-refuses none against the encoded-id rule; each new id kills a mutant the other does not (a gate that spares only `=`, a gate that spares only `,`). The production gate is unchanged and the counts are unchanged. S2-D8's last row gains the Architect's round-three-brake rule: a gate that screens a value screens the form its consumer reads, and every codec change is checked against the four hash readers. Section 22 gains F60 (a capitalised key is dropped by `keyOf`'s lowercase although no reader reads it) and F61 (revisit the encoded-form check when slice 3 replaces `entryRoute.ts`'s substring match); both are recorded, not repaired. Section 14's preamble gains two rules from the same brake: a row is `equivalent` only after the inputs on which the mutant differs are listed and shown unable to matter, and a probe states the range of its corpus.
19. S2-D6, 4.1, 4.2, 4.5, section 5 Section 2, 6.4, 6.5-5, 6.5-9, 6.6, section 9 tests 2, 4 and 5, sections 13 to 15 and 22 (the Architect, 2026-12-04, after the M2+M3 review round 1, `gpt-6.1-sol`, NOT READY, F1 to F6; each finding reproduced by an executed probe before the decision): S2-D6 states its inner-layer rule and adds New Chat, the Work tab's create form and template picker, and the voice revision note (F1: Escape from Cancel new chat, Start chat or a removable chip closed the room); the link feedback is keyed on `roomKeyOf` (agent and thread) and a write generation invalidates a pending write on any room change, a later click or unmount (F2: a group on the same host showed the 1:1's link; F3: an earlier room's late write erased the next room's "Link copied"); 6.5-5 observes the host's close at the open's announcement (F4); 6.4-5 asserts the cancelled Escape and row 17b replaces v04's equivalence label (F5: the avatar window holds selects and number, colour and range inputs, so the list behind the label was incomplete); the duplicate payload assertion is deleted (F6; Size findings for 2a: 3); the merged effect becomes `installAddressReaders` in `roomUrl.ts` so that 6.5-9 runs App's code; M4 gains a resize tail, a typed Ward Room step and a fresh-document stale link. 6.4 goes from 9 to 12 and 6.6 from 5 to 8 (62 -> 68, 7 new files); rows 17b and 31 to 41; F62 recorded. Same round, after the Architect's follow-up (F63: found by the Architect as unverified, shown reachable by the orchestrator's reading of `chatFilters.ts`, `ChatsPanel.tsx:354-379` and `AgentProfilePanel.tsx:91-96`): a task room (`task_id` set, one crew participant) is not a group, opens with a thread override, showed Copy link and copied the host's default 1:1 link while the address sync wrote no hash for it; Copy link is now gated by `crewRoomIdOf`, as the address sync is, so the button and the address bar cannot drift apart (S2-D9 says so); the row gate's `roomLink` half is dropped as redundant (with no thread override the link depends on the agent alone, so the room key decides it); 6.6 case 6 is one step, case 8 is new; row 36 is the gate mutant; F63 is closed in 2a, with the thread-link remainder left to slice 3.
20. S2-D6, 6.4 to 6.6, sections 14, 15 and 22 (the orchestrator, 2026-12-04, after the M2+M3 review round 2, `gpt-6.1-sol`, NOT READY: R2-A P2 with ordinary reach, R2-B and R2-C P2 without it, size findings 0; no new Architect decision: R2-A applies the rule the Architect wrote in item 19, and the rest are recorded). **R2-A:** the avatar window holds two more inline forms that satisfy S2-D6's definition and took no Escape: the editor (`CrewAvatarEditor.tsx` root, dismiss = Cancel) and the revision note (`CrewAvatarPopout.tsx`, the `revision-textarea-wrap` div, dismiss = hide, the note is kept). One Escape from inside either reached the window's own handler and closed the whole window with the staged input; the room survived. Each now carries the rule's exact handler (no `stopPropagation`), and the window stays a layer of its own (6.4-15 to 6.4-17, rows 42 to 45). The class is closed by an enumeration and not by recollection: the import closure of `AgentProfilePanel.tsx` (132 modules) was searched for input, textarea and select elements, dialog, menu, listbox, form and combobox roles, portals, `Escape`, `onKeyDown`, window and document key listeners and popup attributes (23 modules carry a marker); each is classified in section 25 ("Evidence for the round-2 amendments"). **R2-B** (injected-only, F65): `roomKeyOf(a, null)` equals `roomKeyOf(a, '')`; recorded. **R2-C:** the label "equivalent" on `m3` and `m7b` (the cleanup, or the handler, does not null `linkTimerRef` after `clearTimeout`) is withdrawn, because its input list was incomplete (HTML section 8.7 permits timer-id reuse); both survive, recorded under the table in section 14, and the production assignments stay. The reviewer's request for a composer-focus assertion is met in 6.6-6 (a stale row kept for one commit would leave the composer unfocused: `ProfileChatTab.tsx` focuses it on a room change only when focus is on `body`). The campaign's survivors on r6 became test-only pins: 6.4-13 and 6.4-14 (each layer yields an Escape that an earlier claimant cancelled; the claimant is a capture-phase listener that the test registers, standing in for the menu listeners at `ProfileChatTab.tsx:688,710` and `CallMenu.tsx:77`. New Chat opens only from `GroupChatHeader.tsx:346` and `EmptyChatAddPeople.tsx:64`, which `ProfileChatTab.tsx:2462,2477` renders, so on the keyboard path a menu left open is still mounted when it opens (a pointer click first closes the menu: `ProfileChatTab.tsx:677-683`); 6.4-13 is therefore reachable, though no test drives that journey. The create-task form, the template picker and the voice revision note are not: choosing the Work or Profile tab unmounts `ProfileChatTab` (`AgentProfilePanel.tsx:867`, `effectiveTab === 'chat'`) and with it all three menus (`ProfileChatTab.tsx:2451` renders `CallMenu`), so 6.4-14 pins the rule with an injected claimant only; round-3 reviewer, R3-C), 6.6-9 (a `Profiler`: no commit shows another room's status), 6.6-10 (the status timer ends with the room) and 6.5-10 (`installAddressReaders` reads only its arguments; the typed-link and unknown-agent paths), with rows 46 to 49. Cases: 6.4 12 -> 17, 6.5 9 -> 10, 6.6 8 -> 10 (68 -> 76; no new file). F64 (focus falls to `body` after an inner layer closes) and F65 are recorded. Size findings for 2a stay at 3.
21. S2-D6 (unchanged), 6.4, sections 14 and 22, and the wording of item 20 (the orchestrator, 2026-12-04, after the M2+M3 review round 3, `gpt-6.1-sol`, NOT READY: R3-A P2 on the ordinary input path, a test gap in new code and not a regression; R3-B, R3-C and R3-D P3; size findings 0). The round-three brake (the Architect, read-only; recorded on #1363, comment 7410067842) answered `Design: holds`: no finding in three rounds traces to the choice of one guarded handler per layer. It decided one more round, on the delta only, and added the two rules stated at the head of this section and under the table in section 14. **R3-A:** Each of the ten handlers of this slice was mutated once with `e.key === 'Escape'` removed from its condition (rows 50 to 59). Five were killed by the cases already in place: New Chat, the Work tab's create form, the voice revision note, the avatar revision wrapper and the avatar window. Five survived the focused test files and the wider commands of the campaign record (103, 41, 536 and 38 tests): the Work tab's template picker, the avatar editor and the mic, screen-share and call menus. Had a production handler lost that condition, any key typed inside the layer would have dismissed it and no test would have failed. Each of the five now has one pin inside a case that already existed, and every other assertion of those cases is unchanged: a key that is not Escape (`a`) is sent before the case's Escape, and the case asserts that `fireEvent.keyDown` returns `true` (the key was not cancelled), that the layer is still mounted and that the room is still open (6.4-3 for the mic and screen-share menus, 6.4-4, 6.4-11 at the picker's list stage, 6.4-15 from the editor's field and from Cancel). The three menu listeners (`ProfileChatTab.tsx:688,710`, `CallMenu.tsx:77`) are in this slice: S2-D6 gives them `capture` and `preventDefault`. The count stays 76 and no file is added. **R3-B:** the sentence under the table in section 14 that said Chromium never reuses a timer id is replaced by its source (`DOMTimerCoordinator::NextID()` wraps to 1 at `INT_MAX` and returns an id no live timer holds); no reuse was measured. **R3-C:** item 20's claim that the New Chat case is reachable by keyboard is kept for New Chat only; the sentence now carries the anchors (`GroupChatHeader.tsx:346`, `EmptyChatAddPeople.tsx:64`, `ProfileChatTab.tsx:2462,2477,677-683`, `AgentProfilePanel.tsx:867`). **R3-D:** F65's "UUID hex" is withdrawn: an explicit `agent_id` is accepted (`src/probos/substrate/agent.py:42`) and thread ids include `system-main-chat` and `system-ships-computer` (`src/probos/threads/__init__.py:118-119`); whether a producer writes an empty override is not established. The two rules: a finding of the form "mutant X survives" is closed only after every sibling site of the same condition has been mutated and has a row, the siblings before the repair; and a factual sentence in an amendment about something outside the diff carries a pointer or says "not established". This round raised no size finding.
22. Sections 9, 13 to 15, 17 (its heading only), 24 and 25c, 5.5 row 2, the header and the trackers (the orchestrator and a Builder, 2026-12-04, after the M2+M3 review round 4 (`gpt-6.1-sol`, READY; size findings 2) and the M4 review (a second reviewer, `gpt-6.1-sol`: round 1 NOT READY, round 2 READY)); the review record, with where each result is recorded, is #1363 comment 7413861905. **M2+M3 round 4:** READY (#1363 comment 7411576156), R3-A to R3-D resolved. Its two size findings, both in this file's text, are deleted here: item 21's lead sentence (it said nothing pinned the key condition of the Escape handlers, although five of the ten were already pinned) and the uncited sentence in section 14's note under the table (it said jsdom and fake timers do not reuse a timer id). **M4:** round 1 NOT READY (#1363 comment 7410067842): F1 (P2, injected-only) test 6 could pass on a clipboard that already held the link (measured 2026-12-04: each test starts with an empty clipboard, so the unsafe case needs a pre-seeded one: a clipboard that already holds the link would hide a `copyText` that does not write; the spec now writes a sentinel and reads it back before the click); F2 (P3, size) a false comment; F3 (P3, size) a helper with one caller, merged into the helper that holds the navigation and both polls. Round 2 (the delta) READY (#1363 comment 7413861905 and the message of `574cf95d`). Test 4's route is recorded as built (section 9) and 5.5 row 2 records the title change. Section 13 gains the as-built record, section 14 the campaign of record (59 contract rows; the two surviving rows `m3` and `m7b` are outside the table) and the correction of two plan cells that the campaign's second runs refuted (row 5 named 6.5-8 and row 11 named slice 1's browser spec 2; why those cases do not fail for those mutants was not investigated; section 15's lists for the crossing cases and the crew-link effect drop those two rows), section 15 the evidence, section 24 the risks R7 to R9. Size findings for 2a: 7 (M1 two, the M2+M3 round 1 one, the M4 two, the M2+M3 round 4 two; where each is recorded: #1363 comment 7413861905); each was deleted inside the repair its round already required, except the two of round 4, which are deleted in this documents commit. After the documents review round 1 (`gpt-6.1-sol`, NOT READY, three P3 findings, size findings 0), the header, section 13, section 14 (before the record), section 15 and this item gained pointers to the evidence record; the header and this item gained the clause that the reason for the two corrected cells was not investigated (the note under section 14's plan table already said it); and section 13's sentence on M2 alone now rests on a re-run (9 files, 128 tests, `tsc -b` exit 0) with the first run's figures kept as such. The third finding (the commit messages end with the `Co-authored-by` trailer after `Refs #1363.`) is not a defect and changed nothing.

---

## 26. Execution instructions (the highest-risk constraints, restated)

1. Start after M0 passes; 1a, slice 1 and 1b have merged (`54505c33`, `fc3a7d3c`, `bdf03fbe`). On drift beyond line shifts, stop.
2. Do not edit `BridgeNotifications.tsx`, `stations.tsx`, `deepLinkView.ts` or `entryRoute.ts`.
3. The host calls only the seven close actions of 4.1. It calls no record setter and itself writes no `activeThreadId`, `chatThreads` or drafts; `minimizeAgentProfile` clears the record as it always has (S2-D5).
4. Edit no existing assertion except the three in 5.5. A red existing test is a finding: return it.
5. Run browser specs only through the isolated configs. Never touch `D:\ProbOS\ui\dist`, and never restart the vessel.
