# AD-1308 slice 3b: one way in on every shell (the parsed entry reader, room links and the Crew control in Compact and Mobile)

**One line.** The entry route reads the hash's keys instead of searching it for words, so a crew id holding `compact` or `desktop` no longer switches shells and every id can be linked. Compact and Mobile read crew links, and their threads list gets a **Crew** control. Both resolve these requests with the same `DestinationRef` requests the full App uses, through one presenter per shell that selects a conversation and never opens the desktop quarters. Mobile gets the threads list and can now show conversations other than Yeo's.

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-05

| | |
|---|---|
| Issue | #1363 (AD-1308), program #1360. The PR says `Refs #1363.` and closes nothing (3c and 3d remain). |
| Plan | `prompts/ad-1308-s3-plan-shells-layout-and-rooms.md` section 4.1 and the slice-wide decisions S3-D2 to S3-D6. Where this prompt departs from 4.1, section 26 says so and why. |
| Status | **Built** (2026-12-06): M1 to M4 are done; section 28 (the build notes) records where the build departed from this contract. Drafted as: ready to build; nothing had to merge first; it may run beside 3a (section 16). |
| Verified against | `fe0e4ee46303b39f99d6265b2ed699fe8afe8000` (merge of #2061, slice 2c), 2026-12-05, using Read, Grep, Glob, `git` and `gh` only. No test, build or install was run. |
| Numbering | No new number. AD ceiling **AD-1419** (`scripts/ad_ceiling.py`, 2026-12-05: GitHub issue titles, 1658 issues, not truncated; next AD-1420). No BF. Follow-ups continue at **F88** (#2034 holds F1 to F87; F74 to F83 are reserved for the plan's rows). |
| Estimated tests | **62 new Vitest cases** in 11 new files. **6 changed pins** (5.5): five Vitest assertions and one #1369 e2e line. **1 isolated Playwright spec**: 5 tests over 5 projects. |
| Scope | UI only. No backend call that does not exist today, no store field, no persisted key, no dependency, no CSS file. |

---

## 0. The slice (quotable)

> AD-1308 slice 3b gives every shell one way in.
>
> **Links.** A crew member's room link opens that crew member's conversation on a phone (the mobile shell) and in the Yeo chat page (`#compact`), as it opens their quarters in the full HXI. The shell is chosen from the address's keys (`#compact`, `#desktop`), never from words inside a crew id, so every crew id can be linked.
>
> **Crew.** The threads list in the Yeo chat page and on the phone has a **Crew** control. Pick one crew member and their conversation opens. Pick two or more and a room with them opens. The room you open from inside a conversation now appears in that same conversation pane.
>
> **The phone** gets the threads list (a slim rail that opens into a list) and shows whichever conversation you pick. With nothing picked it shows Yeo, as before.
>
> **Not in 3b:** a link pasted into the tray app itself (F88), keeping the conversation when you switch to the full HXI (F83), the layout and indicators (3c), group-room links (3d).

---

## 1. Problem (anchors read at `fe0e4ee4`)

1. **The entry route searches the hash for words (F15).** `resolveEntryTarget` lowercases the whole hash and tests `includes('compact')`, then `includes('desktop')` (`entryRoute.ts:8-13`). `#view=crew&agent=desktop-scout` therefore opens the full App on a phone, and `#view=crew&agent=%C2%ACompact` opens Compact. To avoid this, slice 2a refuses to link any id whose *encoded* form contains either word (`roomUrl.ts:63-69`, F61). `crewHash` also lowercases the keys it reads (`keyOf`, `roomUrl.ts:27-30`), while every reader reads `view` and `agent` exactly (`destinations.ts:88-90`, `deepLinkView.ts:50`) (F60).
2. **Compact and Mobile ignore links (F79; 2a `:640`).** `main.tsx:31-53` mounts `CompactApp` or `MobileShell`, and neither installs an address reader (`MobileShell.tsx:7-16` imports none; `CompactApp.tsx:12-27` imports none).
3. **Compact and Mobile cannot reach a crew member from navigation (2b `:478`, `:666`).** Compact's `ThreadSidebar` has **New chat** only, which always makes a Yeo thread (`ThreadSidebar.tsx:669-682`). Mobile shows Yeo only: both the render and the AD-1243 claim derive the thread from Yeo (`MobileShell.tsx:48-51,79-100`), and there is no thread list.
4. **In both shells, a room created from inside a conversation goes through the desktop path.** `ProfileChatTab` (mounted by `CompactApp.tsx:233` and `MobileShell.tsx:175`) renders `EmptyChatAddPeople` and `GroupChatHeader`, which open `NewChatModal`. The modal calls `navigate()` (`NewChatModal.tsx:47,63`), which sets `activeProfileAgent` and `activeProfileThreadId` (`useStore.ts:1906-1922`). The room shows only because the conversation pane falls back to `activeProfileThreadId` when no `activeThreadId` is set. Once a thread is selected (in Compact, `activeThreadId` is the pane's `threadId`, `CompactApp.tsx:233`), a room created this way is invisible. #1369 currently pins this desktop-state write for the Compact and Mobile hosts (`conversation-viewport.spec.ts:1140`).

---

## 2. Solution

- **One parsed reader for the shell.** `resolveEntryTarget` reads the hash's keys with `URLSearchParams` (the parser every hash reader uses). It routes on a key `compact` or `desktop`, compared case-insensitively, whatever its value. Values never route. Precedence is unchanged.
- **Every id is linkable.** `isLinkableCrewId` drops its word test, and `keyOf` stops lowercasing.
- **One presenter per shell.** `navigation/conversationShell.ts` (new) resolves a `DestinationRef` for Compact and Mobile:
  - a `crew` reference selects that crew member's canonical 1:1 thread, from the store when it is hydrated, otherwise from the existing `getOrCreateAgentThread`;
  - a `room` reference selects its thread.

  The presenter is latest-wins: a newer request, or a pick in the sidebar, aborts the one still in flight. It never touches the desktop quarters.
- **One way to reach the presenter.** `navigation/presenterContext.ts` (new) is a React context whose default is `navigate`. Compact and Mobile provide their presenter, and `NewChatModal` reads it. The Crew picker and every in-room New Chat (3a's files, unchanged) then use the shell's presenter, and the full App's behaviour does not change.
- **The readers.** `installConversationShellReaders` reuses `installHashNavigation` and `applyCrewDeepLink`, which gains an injected presenter and aborts it on cleanup. The readers only read: Compact and Mobile write nothing to the address.
- **The Crew control** sits in `ThreadSidebar`, behind a new optional `onCrew` prop. The shell renders the picker over its conversation row.
- **Mobile's selection is its own.** Mobile keeps a local `selectedThreadId` (`null` = Yeo, as today). The sidebar and the presenter set it, and AD-1243's claim logic reads it through a ref. AD-1243's pins pass unchanged because a foreign `activeThreadId` never changes what Mobile shows.

Heavier designs rejected:

| Rejected | What it would add | Why 3b does not need it |
|---|---|---|
| A `present` prop on `NewChatModal` (plan 4.1) | Prop threading through `ProfileChatTab` into `EmptyChatAddPeople` and `GroupChatHeader` | Those two are 3a's files. The in-room mounts sit inside `ProfileChatTab`, which both shells render. A context reaches them with no change to their source (S3b-D5). |
| Mobile follows `activeThreadId` as Compact does | One derivation for both shells | Breaks AD-1243 pins `MobileShell.test.tsx:326-340` (a foreign selection must not change the displayed thread) and `:391-402` (returning to chat claims Yeo's thread). The plan says to stop at that point. Local selection keeps both pins (S3b-D6). |
| A store field for the shell's selection | One more piece of shared state | The desktop would see it. #1363: "do not create a new state store". |
| A writer that strips an unknown-agent link in Compact and Mobile | Parity with the full App's F20 strip | It would need a URL sync in shells that own no room state. The tray reloads with its own hash. A refused link is harmless (S3b-D9). |
| A band or roster in Compact and Mobile | Every place on every shell | S3-D3: the band's other places do not exist in these shells. |
| Duplicating the roster wait in `conversationShell.ts` | Independence from `destinations.ts` | DRY. The wait in `applyCrewDeepLink` (`destinations.ts:106-134`) is the tested one; it gains an injected presenter instead (S3b-D4). |

---

## 3. Decisions (3b-specific; the slice-wide ones are S3-D1 to S3-D12 in the plan)

| # | Decision | Reason |
|---|---|---|
| S3b-D1 | **The parsed entry reader (S3-D4 as written).** Strip one `#`, read `new URLSearchParams(rest).keys()`, lowercase each key; `compact` wins over `desktop`, else the device gate. Keys are decoded as every reader decodes them (`%63ompact` is `compact`; a leading `?` on the first segment is stripped). It never throws. | F15. The readers' own parser, so the shell and the view agree on what a key is. |
| S3b-D2 | **The PADD widths.** `isPadDevice()` is a coarse pointer and `getBreakpoint() === 'mobile'`, which is `innerWidth <= 768` (`useBreakpoint.ts:12-13`). `index.html:5` sets `width=device-width`, so `innerWidth` is the CSS device width. Mobile is therefore phones in portrait (360 to 430) and a 768 px tablet in portrait; at 769 the full App mounts. The spec's PADD projects are **390x844** and **768x1024**, with a boundary probe at **769**. Playwright Chromium does report `(pointer: coarse)` under `hasTouch` and `isMobile`: #1369's spec asserts it (`conversation-viewport.spec.ts:455,499,536`). | The plan's P2. What only a real device confirms is in section 24 (R1, R2). |
| S3b-D3 | **The presenter.** `presentInConversationShell(ref, deps, signal?)`: <br>• `crew`: an agent missing from the roster gives `unknown_agent` (no request). If `threadIdByAgent` has a thread that `chatThreads` holds, select it **synchronously** and return `opened`. Otherwise POST once through `getOrCreateAgentThread`, then `setChatThread`, `setThreadForAgent` and select. A `null` answer gives `unavailable` and writes nothing. <br>• `room`: select its thread synchronously and return `opened`. <br>• An aborted signal never selects or writes. <br>`createShellPresenter(deps)` wraps it latest-wins (`present`, `cancel`). | S3-D2. The cache and room paths stay synchronous so the modal never has to await (`NewChatModal.test.tsx:96-106` asserts synchronously). The endpoint is crew-only and returns the race-safe default thread (`agents.py:2885-2914`; participants `[agent_id]`, `threads/__init__.py:1233`). |
| S3b-D4 | **`DestinationOutcome` gains `unavailable`, and `applyCrewDeepLink` gains an injected presenter.** `unavailable`: nothing was opened and a link stays. The 4th parameter `present?: DestinationPresenter` defaults to `openDestination`. A promise's outcome is delivered when it settles, unless the cleanup ran first, which also aborts the signal; a rejection is delivered as `unavailable`. The synchronous path behaves exactly as today. | A failed server read must not read as `unknown_agent`, which makes the full App strip a link (`roomUrl.ts:145-151`). The plan had planned this outcome for 3d; 3b adds the first consumer, and 3d adds `unknown_room` and `invalid`. |
| S3b-D5 | **The presenter reaches `NewChatModal` through `DestinationPresenterContext`** (default `navigate`). The modal calls `present(...)` without awaiting it, then `closeChats()` and `onClose()` as today. Its props do not change. | 3a builds `EmptyChatAddPeople.tsx` and `GroupChatHeader.tsx` now; a context needs no change there (section 16). Problem 4 is fixed in both shells. |
| S3b-D6 | **Mobile's selected conversation is Mobile-local** (`selectedThreadId`, default `null`). With `null` the display is exactly today's (Yeo, `resolveProfileThreadId`). With a selection, the agent is `conversationAgentOf(selected, chatThreads, yeoId)` (Compact's rule, `CompactApp.tsx:79-85`) and the thread is the selection. One pure function feeds both the render selectors and the claim effect. The claim effect keeps its single subscription and reads the selection through a ref. A selection change calls the effect's own sync. Selecting also shows the chat view. | AD-1243 holds: none of `MobileShell.test.tsx:192-437` changes. |
| S3b-D7 | **Mobile's header names the displayed conversation**: with a selection, the thread's title, else its agent's callsign, else `Yeo`; with none, `Yeo`. Compact's title bar is unchanged (F89). | A phone showing Alpha under a "Yeo" header misleads, and before 3b the constant was never wrong. Compact's title has named Yeo for every sidebar selection since AD-792, so that is a separate pre-existing finding. |
| S3b-D8 | **The Crew control.** Expanded header: 1a's `Button` with the text `CREW` (no glyph, to fit the 240 px header), after **NEW**. Collapsed rail: 1a's `IconButton` with the `UserPlus` glyph, after New chat. Both have the name **"Talk to a crew member"**, id `hxi-sidebar-crew` (one variant is mounted at a time), `data-testid="sidebar-crew"` and a 24 px minimum (`Button.tsx:80-81`). It is rendered only when `onCrew` is given. Activating it closes the narrow drawer first, then calls `onCrew`. The shell renders `NewChatModal` over its conversation row. On close, focus goes to `#hxi-sidebar-crew`, as `ChatsPanel` returns focus to its launcher (`ChatsPanel.tsx:826-829`). In Compact, a Start that selects a conversation then focuses the composer (the sidebar's own rule, `CompactApp.tsx:216-219`). On a phone, focus stays on the Crew control, so no keyboard pops up. | Plan S3-D3. WCAG 2.5.3: the visible "CREW" is in the name. |
| S3b-D9 | **Readers only.** Compact and Mobile read crew links (`view=crew&agent=`) at boot and on `hashchange`. They dispatch no other `view=` target, and they write nothing to the address for any outcome. | S3-D2's "no writer". `#compact&view=system` stays Compact and inert, as today. |
| S3b-D10 | **F83 stays a follow-up.** Leaving Compact (`CompactApp.tsx:41-51`) or Mobile (`MobileShell.tsx:29-33`) for the full HXI drops the conversation. | The tray's half needs a change to the Electron main process (`desktop/src/main/index.ts:111-117`). Doing the browser half alone gives two behaviours. |
| S3b-D11 | **F59 closes without a change (S3-D6), and the async path gets its own contract.** The synchronous cleanup semantics are untouched; an async presenter's cleanup aborts and suppresses its outcome (6.3-3). | F59 is injected-only on the synchronous path. |
| S3b-D12 | **The hearing lifecycle does not move.** `useHearingLifecycle()` stays at `CompactApp.tsx:56`, directly after `useWebSocket()`. Mobile still runs none (F77). Neither shell renders a hearing block (`useHearingLifecycle.ts:5-6`), so the picker covers nothing. | The request's item 5, answered from the code. |

**Captain conditions:** none. This is presentation and navigation inside #1360: no control is weakened, no authority widened, no backend contract designed. **The one he is most likely to overrule:** the 56 px threads rail on the phone (S3-D3, S3b-D6), which narrows the chat. The alternative is a list opened only from a header button. That is a styling change to `MobileShell.tsx` only.

---

## 4. Contracts

### 4.1 `ui/src/entryRoute.ts`

```ts
export type EntryTarget = 'compact' | 'mobile' | 'desktop';
/** AD-708b, AD-1308 S3b (F15): the shell is named by a hash KEY, read as every hash reader reads it (URLSearchParams after one `#`),
 *  compared case-insensitively, whatever its value. A value never routes, so a crew id holding `compact` or `desktop` stays a crew id.
 *  Precedence: compact (Electron tray) > desktop (escape hatch) > device gate. Never throws. */
export function resolveEntryTarget(hash: string, isPad: boolean): EntryTarget;
```

### 4.2 `ui/src/navigation/roomUrl.ts`

- `keyOf` (`:27-30`) returns the decoded key **exactly** (no `.toLowerCase()`); its comment says "as a reader sees it".
- `isLinkableCrewId` (`:63-69`) is `validCrewLinkId(id) && !LONE_SURROGATE.test(id)`. The comment loses the F15 paragraph and says "every well-formed id; the entry reader routes on keys (S3b-D1)".

### 4.3 `ui/src/navigation/destinations.ts`

```ts
/** `unknown_agent`: a crew reference whose agent is not in the roster; nothing was opened.
 *  `unavailable`: the place could not be reached now (the server did not answer); nothing was opened, and a link naming it is kept. */
export type DestinationOutcome = 'opened' | 'unknown_agent' | 'unavailable';

/** AD-1308 S3b: one shell's way of presenting a destination. The full App's is navigate(); Compact and Mobile have theirs
 *  (conversationShell.ts). A string result is final at return. A promise never rejects by contract; `signal` aborts it. */
export type DestinationPresenter = (ref: DestinationRef, signal?: AbortSignal) => DestinationOutcome | Promise<DestinationOutcome>;

export function applyCrewDeepLink(
  hash: string, deps: DestinationDeps, onOutcome?: (outcome: DestinationOutcome) => void, present?: DestinationPresenter,
): () => void;
```

`applyCrewDeepLink`'s behaviour, in addition to its existing doc (`:94-105`):
- It decides through `present ?? (ref => openDestination(ref, deps))`, called once with a fresh `AbortController`'s signal.
- A string result is delivered at once, as today. A promise result is delivered when it settles, unless the cleanup ran first. A rejection is delivered as `unavailable`.
- The returned cleanup, on every path including the immediate one, unsubscribes while still waiting, marks the link cancelled and aborts the controller. A synchronous outcome is already delivered, so for the existing callers the cleanup changes nothing.
- `openDestination` is unchanged. It never returns `unavailable`, and the `never` branch (`:51-54`) stays.

### 4.4 `ui/src/navigation/conversationShell.ts` (new)

```ts
import type { AD791aChatThreadView } from '../store/useStore';
import { getOrCreateAgentThread } from '../components/sidebar/threadApi';
import { applyCrewDeepLink, type DestinationOutcome, type DestinationPresenter, type DestinationRef } from './destinations';
import { installHashNavigation } from './roomUrl';

type StoreHook = typeof import('../store/useStore').useStore;

export interface ConversationShellDeps {
  store: StoreHook;
  /** The shell's own selection: Compact sets activeThreadId; Mobile sets its local selection. */
  select: (threadId: string) => void;
  /** Injected in tests; production reads the threadApi function at call time (never at render). */
  getOrCreateAgentThread?: (agentId: string, signal?: AbortSignal) => Promise<AD791aChatThreadView | null>;
}

/** S3b-D3. Never calls openAgentProfile or openGroupChatThread, never writes activeProfileAgent or activeProfileThreadId. */
export function presentInConversationShell(
  ref: DestinationRef, deps: ConversationShellDeps, signal?: AbortSignal,
): DestinationOutcome | Promise<DestinationOutcome>;

export interface ShellPresenter { present: DestinationPresenter; cancel(): void }
/** Latest wins: each `present` aborts the one in flight; an outer signal aborts this one too; `cancel` aborts any. */
export function createShellPresenter(deps: ConversationShellDeps): ShellPresenter;

/** S3b-D9: the boot crew link and each hashchange's, through `present`. Reads only: no history write, no other view. */
export function installConversationShellReaders(deps: {
  target: Parameters<typeof installHashNavigation>[0]['target'];
  location: { hash: string };
  store: StoreHook;
  present: DestinationPresenter;
}): () => void;

/** The conversation's agent: the thread's first participant (AD-792's rule), else `fallback`. */
export function conversationAgentOf(
  threadId: string | null | undefined,
  chatThreads: ReadonlyMap<string, Pick<AD791aChatThreadView, 'participants'>>,
  fallback: string | null,
): string | null;
```

- `installConversationShellReaders` is `installHashNavigation({ target, location, initial: applyCrewDeepLink(location.hash, { store }, undefined, present), apply: hash => applyCrewDeepLink(hash, { store }, undefined, present) })`.
- The crew path's cache hit requires `cached !== undefined && cached !== '' && chatThreads.has(cached)`.
- `getOrCreateAgentThread` is read as `deps.getOrCreateAgentThread ?? getOrCreateAgentThread` **inside** the cache-miss branch. An existing test that mocks `threadApi` without that export then never touches it.

### 4.5 `ui/src/navigation/presenterContext.ts` (new; no JSX)

```ts
import { createContext, useContext } from 'react';
import type { DestinationPresenter } from './destinations';
import { navigate } from './navigate';
/** AD-1308 S3b (S3b-D5): the presenter of the shell this subtree is mounted in. The full App provides none (navigate). */
export const DestinationPresenterContext = createContext<DestinationPresenter>(navigate);
export function useDestinationPresenter(): DestinationPresenter;
```

### 4.6 `ui/src/components/chats/NewChatModal.tsx`

- `const present = useDestinationPresenter();` goes with the other hooks.
- One agent (`:46-51`): `void present({ kind: 'crew', agentId: selected[0] }); closeChats(); onClose(); return;`.
- Two or more (`:53-65`): unchanged up to `setChatThread(thread)`, then `void present({ kind: 'room', hostId: selected[0], threadId: thread.id }); closeChats(); onClose();`.
- The import of `navigate` goes. The header comment (`:9-14`) says "the shell's presenter (`navigate` in the full App)". The props, the Escape handler (`:72`) and the markup do not change.

### 4.7 `ui/src/components/sidebar/ThreadSidebar.tsx`

- `export const SIDEBAR_CREW_ID = 'hxi-sidebar-crew';`
- `ThreadSidebarProps` (`:58-65`) gains `/** AD-1308 S3b: when given, a Crew control asks the shell to open its crew picker. */ onCrew?: () => void;`.
- `handleCrew = useCallback(() => { setNarrowOpen(false); onCrew?.(); }, [onCrew])`.
- Collapsed rail (after the New chat button, `:940-957`): `{onCrew && <IconButton id={SIDEBAR_CREW_ID} data-testid="sidebar-crew" label="Talk to a crew member" title="Talk to a crew member" onClick={handleCrew} style={{ border: \`1px solid ${BORDER}\`, padding: 6, borderRadius: 4, color: AMBER, textAlign: 'center' }}><UserPlus size={12} /></IconButton>}`.
- Expanded header (after **NEW**, `:1021-1046`): `{onCrew && <Button id={SIDEBAR_CREW_ID} data-testid="sidebar-crew" aria-label="Talk to a crew member" title="Talk to a crew member" onClick={handleCrew} style={{ border: \`1px solid ${BORDER}\`, color: AMBER, fontSize: 10, letterSpacing: 1.2, padding: '3px 8px', borderRadius: 3, textAlign: 'center' }}>CREW</Button>}`.
- The `THREADS` span (`:1020`) gains `minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap'`, so the header never pushes a control out of its 240 px box.
- Nothing else changes: New chat, rows, Escape, narrow measurement, persistence.

### 4.8 `ui/src/CompactApp.tsx`

- The hooks at `:54-151` stay in order; `useHearingLifecycle()` stays at `:56`.
- `derivedAgentId` (`:79-85`) becomes `useMemo(() => conversationAgentOf(activeThreadId, chatThreads, yeoId), [activeThreadId, chatThreads, yeoId])`, with the same result.
- New hooks after `:151`:
  - `selectConversation` (useCallback): `setActiveThread(threadId)` plus the composer-focus microtask of `:218`.
  - `presenter = useMemo(() => createShellPresenter({ store: useStore, select: selectConversation }), [selectConversation])`.
  - `useEffect(() => installConversationShellReaders({ target: window, location: window.location, store: useStore, present: presenter.present }), [presenter])`.
  - `useEffect(() => () => presenter.cancel(), [presenter])`.
  - `const [crewPickerOpen, setCrewPickerOpen] = useState(false)`.
- JSX:
  - The root `div` (`:154`) is wrapped in `<DestinationPresenterContext.Provider value={presenter.present}>`.
  - `ThreadSidebar` (`:214-221`): `onThreadSelected={(id) => { presenter.cancel(); selectConversation(id); }}` and `onCrew={() => setCrewPickerOpen(true)}`.
  - The row container (`:213`) gets a last child: `{crewPickerOpen && <NewChatModal onClose={() => { setCrewPickerOpen(false); document.getElementById(SIDEBAR_CREW_ID)?.focus(); }} />}`.
  - `compact-conversation` (`:222`) gets `data-agent-id={derivedAgentId ?? ''}` and `data-thread-id={activeThreadId ?? ''}`.
- The file comment (`:8-10`) says "a `compact` key in the hash".

### 4.9 `ui/src/MobileShell.tsx`

- **Module level:**
  - `mobileConversation(state, selected): { agentId: string | null; threadId: string | undefined }`. With `selected === null`, today's derivation (`:81-84`). Otherwise `agentId = conversationAgentOf(selected, state.chatThreads, findYeoId(state.agents))` and `threadId = agentId ? selected : undefined`.
  - `mobileConversationLabel(state, selected): string`, per S3b-D7.
- **State and refs:** `const [selectedThreadId, setSelectedThreadId] = useState<string | null>(null)`, `selectedRef` and `syncRef`.
- **Render selectors** (primitives only, never an object): `displayedAgentId`, `displayedThreadId`, `label`. They replace `yeoId`/`chatThreadId` at `:48-51`. The 5 s wait (`:55-60`) still keys on Yeo (`findYeoId`), so the placeholder text is unchanged.
- **The claim effect** (`:66-108`) changes in two places only:
  - `agentId`/`threadId` (`:81-84`) come from `mobileConversation(state, selectedRef.current)`;
  - `syncRef.current = syncVisibleThread` is set after the subscribe, and set to `null` in the cleanup.

  A second `useLayoutEffect(() => { selectedRef.current = selectedThreadId; syncRef.current?.(); }, [selectedThreadId])` is declared after it.
- **Presenter:** `selectConversation = useCallback((id) => { setSelectedThreadId(id); setView('chat'); }, [])`. The presenter, readers and cancel are as in Compact, with this `select`.
- **Header** (`:139`): `{label}`.
- **Chat body** (`:171-184`): `mobile-shell-chat` keeps its test id and becomes a row (`display: 'flex', flexDirection: 'row', position: 'relative'`). It holds:
  - `<ThreadSidebar initialCollapsed={loadSidebarCollapsed()} onThreadSelected={(id) => { presenter.cancel(); selectConversation(id); }} onCrew={() => setCrewPickerOpen(true)} activeThreadId={displayedThreadId ?? null} />`;
  - `<div data-testid="mobile-conversation" data-agent-id={displayedAgentId ?? ''} data-thread-id={displayedThreadId ?? ''} style={{ flex: '1 1 auto', minWidth: 0, minHeight: 0, display: 'flex', flexDirection: 'column' }}>`, containing the existing `ProfileChatTab` (with `displayedAgentId`/`displayedThreadId`) or the placeholder;
  - the picker. Its `onClose` focuses `#hxi-sidebar-crew` after both Cancel and Start (S3b-D8).
- The whole return is wrapped in the provider. The mesh branch, swipe, toggle and FULL HXI do not change.

### 4.10 What 3b consumes (M0 checks each; fail closed)

| Anchor (read at `fe0e4ee4`) | Form |
|---|---|
| Slice 1 / 2a | `DestinationRef` (`destinations.ts:20-22`); `openDestination` (`:41-56`); `parseCrewDeepLink` (`:86-92`); `applyCrewDeepLink` (`:106-134`); `installHashNavigation` (`roomUrl.ts:123-142`); `navigate` (`navigate.ts:5-7`); the single-entry guard's allowlist (`singleEntry.guard.ad1308.test.ts:15`) |
| AD-708a/b | `isPadDevice` (`usePadDevice.ts:43-45`); `getBreakpoint` (`useBreakpoint.ts:7-14`); `main.tsx:31` |
| AD-1243 | the claim effect `MobileShell.tsx:66-108`; its pins `MobileShell.test.tsx:192-437` |
| AD-1058 | `getOrCreateAgentThread(agentId, signal?)` (`threadApi.ts:593-609`) |
| Store | `setActiveThread` (`useStore.ts:2471`), `setThreadForAgent` (`:2314`), `setChatThread` (`:2319`), `window.__store` (`:4253`) |
| 1a primitives | `Button` (`ui/Button.tsx:66-85`, 24 px minimum at `:80-81`); `IconButton` (`ui/IconButton.tsx:8-14`); `UserPlus` (`icons/Glyphs.tsx:77`) |
| Ports | Taken: 5173, 5189, 5191, 5193, 5195, 5199, 5201, 5205 (2c); 5203 is reserved by 3a. 3b uses **5207**. M0 re-greps `ui/*.config.ts` for 5207. |

---

## 5. Implementation sections

### Section 1 (M1): the reader, the address and the presenter (pure)
- **Changed:** `entryRoute.ts` (4.1), `navigation/roomUrl.ts` (4.2), `navigation/destinations.ts` (4.3), and `deepLinkView.ts:44-46` (comment only: "so a compact hint and a view hint coexist; the entry reader routes on the `compact` key, S3b-D1").
- **New:** `navigation/conversationShell.ts` (4.4), `navigation/presenterContext.ts` (4.5).
- **Pins:** 5.5 rows 1 to 5.
- **Tests:** 6.1 to 6.6.

### Section 2 (M2): the sidebar, the modal and Compact
- **Changed:** `components/sidebar/ThreadSidebar.tsx` (4.7), `components/chats/NewChatModal.tsx` (4.6), `CompactApp.tsx` (4.8).
- **Pins:** 5.5 row 6.
- **Tests:** 6.7, 6.8, 6.9.

### Section 3 (M3): Mobile
- **Changed:** `MobileShell.tsx` (4.9).
- **Tests:** 6.10, 6.11.

### Section 4 (M4): the browser spec
Section 9.

### 5.5 Pin changes (update, never delete; record the reason inline)

| # | File and lines | Today | After | Reason (a comment on the case) |
|---|---|---|---|---|
| 1 | `navigation/__tests__/roomUrl.ad1308s2.test.ts:79,82` (6.2-3) | Comment: "...an escaped or upper-case key is replaced". `crewHash('#VIEW=agents&desktop', 'a1')` is `'#desktop&view=crew&agent=a1'` | Comment: "an escaped key is replaced (a reader decodes it); an upper-case key is another key for every reader, so it is kept". Expectation `'#VIEW=agents&desktop&view=crew&agent=a1'`. `:83` stays. | `// AD-1308 S3b (F60): keyOf reads a key exactly, as every reader does.` |
| 2 | same, `:132-147` (6.2-7) | Title "rejects ids containing compact or desktop...". The first loop expects `false` for the 11 word ids. `:144-147` expect `'compact'`/`'desktop'` | Title "rejects ids failing the link rule, and accepts ids holding compact or desktop (F61)". The 11 ids move into the accepted loop (`:139-142`, which already asserts `'mobile'`). `:143-147` expect `'mobile'` | `// AD-1308 S3b (S3-D4, F15/F61): the entry reader routes on keys, never values. These four lines pinned the substring router's fault.` |
| 3 | same, `:159` (6.2-8) | `buildCrewRoomLink(loc, 'my-desktop-1')` is null | `.toBe('https://probos.example:8443/hxi/#view=crew&agent=my-desktop-1')` | `// AD-1308 S3b (F61): every well-formed id has a link.` |
| 4 | same, `:245,250` (6.2-12) | Unlinkable ids `'my-desktop-1'` and `'compact-7'` | `'a'.repeat(129)` at `:245`; `'a\uD800'` replaces `'compact-7'` at `:250` | `// AD-1308 S3b (F61): ids holding compact or desktop are linkable now; these ids fail the link rule.` |
| 5 | `components/profile/__tests__/AgentProfilePanel.copyLink.ad1308s2.test.tsx:290-297` (6.6-5) | Title "an agent id containing desktop has no Copy link control"; `copyLinkButton()` null | Title "an agent id containing desktop has a Copy link control (F61)"; `expect(copyLinkButton()).not.toBeNull()` | `// AD-1308 S3b (F61): the id is linkable; 6.6 (3b) keeps the hidden-control case with an id that fails the link rule.` |
| 6 | `ui/e2e/conversation-viewport.spec.ts:1140` (#1369 group task) | `toMatchObject({ profileThread: fixture.roomId, room: ..., bindings: {} })` for every host | For `host.compact \|\| host.mobile`: `{ profileThread: null, activeThread: fixture.roomId, room: ..., bindings: {} }`. FullApp hosts unchanged. `:1141-1142` (the title and transcript on screen) unchanged | `// AD-1308 S3b (S3-D2, S3b-D5): Compact and Mobile present the new room in their conversation pane through their own presenter and never write the desktop quarters' state.` |

No other existing assertion changes. `entryRoute.test.ts:39-78`, `MobileShell.test.tsx:1-437`, `ThreadSidebar.*.test.tsx`, `NewChatModal.test.tsx`, `NewChatModal.hydrate.test.tsx`, `CompactApp.*.test.tsx` and `destinations.*.test.ts` pass unchanged. Any other failure is a finding: stop and return. A change to any AD-1243 case is a hard stop (plan P1).

---

## 6. Vitest tests (named cases)

Each file restores the store, `innerWidth`, `location.hash` and `localStorage` it touches. Enumerate `localStorage` with `length` and `key(i)` (F70). Shell tests reuse the harness of `CompactApp.sidebar-integration.test.tsx:13-46,87` and `MobileShell.test.tsx:13-27`: mocked WS and settings, a stubbed `ProfileChatTab` exposing `data-agent-id`/`data-thread-id`, and a `fetch` stub.

### 6.1 `src/__tests__/entryRoute.parsed.ad1308s3b.test.ts` (8)
1. `a compact key routes compact in any case and position` (`#compact`, `#COMPACT`, `#Compact&view=crew&agent=a1`, `#view=crew&compact`).
2. `a desktop key routes desktop whatever its value` (`#desktop=1`, `#view=crew&DESKTOP`).
3. `a value never routes` (`#view=crew&agent=compact` and `#view=crew&agent=desktop-scout`: `mobile` on a PADD, `desktop` off one).
4. `the encoded ids slice 2a refused route by device` (`%C2%ACompact`, `%C3%8Desktop`, `%2Compact`, `%3Desktop` as agent values).
5. `a key that only contains the word does not route` (`#compactness`, `#x-desktop=1`).
6. `compact wins over desktop` (`#desktop&compact`).
7. `malformed and edge hashes never throw` (`#%zz&compact` gives compact; `#&&`, `#`, `''` go by device; `#?compact` gives compact).
8. `the PADD boundary: a coarse pointer at 768 is mobile and at 769 is desktop` (the `entryRoute.test.ts:12-28` stub idiom).

### 6.2 `src/navigation/__tests__/roomUrl.ad1308s3b.test.ts` (3)
1. `crewHash keeps an upper-case VIEW or Agent segment verbatim, and the readers read the written link` (`#VIEW=agents&Agent=x`).
2. `ids holding compact or desktop are linkable, and the link round-trips`: `parseCrewDeepLink` gives the ref, and `resolveEntryTarget` routes by device.
3. `installRoomUrlSync writes a link for desktop-scout and keeps a leading #desktop segment that still routes desktop`.

### 6.3 `src/navigation/__tests__/destinations.presenter.ad1308s3b.test.ts` (5)
1. `a synchronous presenter receives the parsed ref and a signal, and its outcome is delivered at once`.
2. `a promise presenter's outcome is delivered when it settles`.
3. `a cleanup before it settles aborts the signal and no outcome is delivered`.
4. `with an empty roster the presenter is called once, after the first non-empty roster`.
5. `a rejected presenter is delivered as unavailable`.

### 6.4 `src/navigation/__tests__/conversationShell.presenter.ad1308s3b.test.ts` (10)
1. `a crew member with a hydrated 1:1 is selected synchronously, with no request`.
2. `without a cached thread it posts once, hydrates chatThreads and threadIdByAgent, and selects the answer`.
3. `a cached id whose thread is not hydrated still posts`.
4. `an agent missing from the roster is unknown_agent, with no request and no selection`.
5. `a null answer is unavailable and writes nothing`.
6. `a room selects its thread synchronously, with no request`.
7. `no path sets activeProfileAgent or activeProfileThreadId, and none calls openAgentProfile or openGroupChatThread` (spied).
8. `an aborted signal before the answer selects nothing and writes nothing`.
9. `createShellPresenter: a second presentation aborts the first and only the second selects`.
10. `createShellPresenter: cancel aborts the one in flight`.

### 6.5 `src/navigation/__tests__/conversationShell.readers.ad1308s3b.test.ts` (6)
1. `the boot hash #compact&view=crew&agent=a1 presents a1 once the roster fills`.
2. `a hashchange to another crew link presents it and aborts the previous one`.
3. `non-crew hashes (#compact&view=system, #view=wardroom) present nothing and call no store action`.
4. `no outcome writes history, unknown_agent included`.
5. `teardown removes the listener and aborts the presentation in flight`.
6. `conversationAgentOf gives the first participant, else the fallback (unknown, empty participants, null id)`.

### 6.6 `src/components/profile/__tests__/AgentProfilePanel.copyLink.ad1308s3b.test.tsx` (1)
1. `an id that fails the link rule (129 characters) has no Copy link control`.

### 6.7 `src/__tests__/ThreadSidebar.crew.ad1308s3b.test.tsx` (4)
1. `without onCrew there is no Crew control, expanded or collapsed`.
2. `expanded: a button named Talk to a crew member, id hxi-sidebar-crew, minimum 24 px, showing CREW; click and Enter call onCrew once each`.
3. `collapsed rail: the same name and id, glyph only, calls onCrew`.
4. `narrow drawer open: Crew closes the drawer, then calls onCrew; the rail's Crew control is then in the document by id` (the `clientWidth` stub of `ThreadSidebar.collapse.test.tsx:29`).

### 6.8 `src/components/chats/__tests__/NewChatModal.presenter.ad1308s3b.test.tsx` (3)
1. `under a provider, one crew member calls the presenter with a crew ref synchronously, then closes; activeProfileAgent stays null`.
2. `under a provider, two crew members create the thread, hydrate it, call the presenter with the room ref on the first selected, then close`.
3. `a seeded (in-room) modal under a provider presents the seeded host`.

### 6.9 `src/__tests__/CompactApp.shell.ad1308s3b.test.tsx` (8)
1. `a crew link at boot opens that crew member's conversation once the roster arrives` (`compact-conversation` `data-agent-id`/`data-thread-id`).
2. `a hashchange to another crew link switches the conversation`.
3. `Crew, one crew member: the picker opens over the conversation, Start selects their 1:1, and the composer is focused` (real chat renderer, as `CompactApp.sidebar-integration.test.tsx:99-152`).
4. `Crew, two crew members: createThread, then the room is the conversation` (agent is the first selected).
5. `Cancel and Escape close the picker and focus returns to the Crew control`.
6. `the room subtree receives Compact's presenter, not navigate` (the stubbed `ProfileChatTab` renders a probe that calls `useDestinationPresenter()`).
7. `activeProfileAgent and activeProfileThreadId stay null through a link, a Crew 1:1 and a Crew room`.
8. `a sidebar pick made while a Crew presentation is in flight wins`.

### 6.10 `src/__tests__/MobileShell.conversation.ad1308s3b.test.tsx` (12)
1. `the thread sidebar renders beside the chat, and with no selection the conversation is Yeo's`.
2. `a sidebar pick shows that conversation (first participant, that thread) and the header names it`.
3. `after a sidebar pick Mobile adds no claim of its own, and unmount leaves the selection` (the sidebar already set `activeThreadId`).
4. `a later setThreadForAgent for Yeo does not move a selected conversation`.
5. `a crew link at boot opens that crew member's conversation once the roster arrives`.
6. `a crew link arriving while the mesh is shown switches to the chat with that conversation`.
7. `Crew: one crew member shows their 1:1; two show the room`.
8. `Cancel and Start both return focus to the Crew control`.
9. `activeProfileAgent and activeProfileThreadId stay null through every path`.
10. `with a 390 px parent the sidebar is the 56 px rail and opens as the Thread navigation dialog; Escape closes it`.
11. `a presented conversation is claimed as activeThreadId, released on mesh and claimed again on chat`.
12. `one store subscription per chat mount still holds with the sidebar and the readers mounted` (the spy of `MobileShell.test.tsx:404-414`, no crew link).

### 6.11 `src/__tests__/shellJourney.ad1308s3b.test.tsx` (2, crossing: link, entry, reader, presenter, visible conversation)
1. `Compact: #compact&view=crew&agent=alpha routes compact, posts alpha's thread once, and the conversation pane shows it` (a real `ThreadSidebar`, `fetch` stubbed for `POST /api/agent/alpha/thread`).
2. `Mobile: #view=crew&agent=compact-scout on a PADD routes mobile, not compact, and opens compact-scout's conversation` (F15 end to end).

**Count:** 8 + 3 + 5 + 10 + 6 + 1 + 4 + 3 + 8 + 12 + 2 = **62**.

---

## 7. What jsdom proves and what only a browser proves

| Property | jsdom | Browser (section 9) |
|---|---|---|
| The parsed reader and its precedence | yes (6.1) | S4, S5 (a real module load per route) |
| Link to visible conversation, both shells | yes (6.9-1, 6.10-5, 6.11) | S2 |
| The Crew 1:1 and room journeys | yes (6.9-3/4, 6.10-7) | S3 |
| The Crew control at least 24x24, inside the 240 px header and the 56 px rail, hit-testable, the picker above the drawer | inline styles only (6.7-2) | S3 measures |
| Which widths route to Mobile under touch emulation | the code's boundary (6.1-8) | S1 measures 390, 768 and the 769 probe |
| AD-1243 claim rules | yes (`MobileShell.test.tsx` unchanged; 6.10-3/11/12) | #1369's MobileShell matrix (M4) |

---

## 8. Hazards

- **AD-1243.** The claim effect must keep one subscription. The selection reaches it through `selectedRef` and `syncRef` only, never through the effect's dependencies (`MobileShell.test.tsx:404-426`). The second layout effect is declared **after** the claim effect, so on mount the claim runs first.
- **Render selectors.** `useStore` selectors must return primitives. An object from `mobileConversation` would make `useSyncExternalStore` loop. Select `agentId`, `threadId` and `label` separately.
- **The single-entry guard** (`singleEntry.guard.ad1308.test.ts:34-50`) fails on any `.openAgentProfile` or `.openGroupChatThread` outside its allowlist. `conversationShell.ts` and the shells must not name them.
- **`threadApi` mocks.** 14 test files `vi.mock` `threadApi` with a factory (absence 4). None renders a shell, and `getOrCreateAgentThread` is read only inside the cache-miss branch, so none is affected. Do not import it into `CompactApp.tsx` or `MobileShell.tsx`.
- **Swipe.** The body's swipe handlers (`MobileShell.tsx:165-169`) also see horizontal swipes over the sidebar. A left swipe there shows the mesh (F91; unchanged, not measured).
- **The #1369 Compact matrix.** It pins the sidebar at 56 or 240 px (`conversation-viewport.spec.ts:1489-1495`), activates `sidebar-new-chat` by hit test (`:1155`), and Mobile's transcript must stay at least 280 px wide at 390 (`:520-521`). Compact meets the same width with the same rail plus the artifact strip (`:945`). M4 runs the config.
- **Desktop focus.** In the full App no provider exists, so `NewChatModal` calls `navigate` synchronously as today (`NewChatModal.test.tsx:96-106`).

---

## 9. The browser spec (`ui/e2e/ad1308s3b-shells.spec.ts`)

**Config pair.** `ui/playwright.ad1308s3b.config.ts` and `ui/vite.ad1308s3b.config.ts` are cloned byte for byte from 2c's pair (`playwright.ad1308s2c.config.ts`, `vite.ad1308s2c.config.ts`), except for:
- env `PROBOS_AD1308S3B_PORT`, default **5207**, and its error text;
- `testMatch: 'ad1308s3b-shells.spec.ts'`; `outputDir: './test-results/ad1308s3b'`; the vite config name in `webServer.command`;
- the projects: `c390` (390x844), `c768` (768x1024), `c1440` (1440x1000), all with `isMobile: false, hasTouch: false`; `padd390` (390x844) and `padd768` (768x1024), both with `isMobile: true, hasTouch: true`.

Kept: `strictPort: true`, `proxy: {}`, `workers: 1`, `retries: 0`, `reuseExistingServer: false` and `serviceWorkers: 'block'`.

**Setup.** Reuse 2b's built spec (`e2e/ad1308s2b-band.spec.ts`): `assetPaths()` (`:65`), `missingDependencyFiles()` (`:83`) in the warm-up `beforeAll`, `reportOnly` (`:202-207`) and the `installIssue1369Isolation` `beforeEach`/`afterEach` (`:213-232`). The agents are `yeo`, `alpha`, `beta`, `compact-scout` and `desktop-scout`. Fixtures (exact keys; add others only from `evidence.deniedHttp`, never a prefix):
- `POST /api/agent/<id>/thread` for each agent, answering `{ id: '<id>-dm', participants: ['<id>'], ... }`;
- `POST /api/threads`, answering the room `{ id: 'room-ab', title: 'Alpha, Beta', participants: ['alpha','beta'] }`;
- `GET /api/threads?include_archived=false&limit=100` and `GET /api/projects?include_archived=false&limit=100`;
- `GET /api/hearing/state`, answering `{ "agents": [], "input": null }`;
- each agent's `chat/history`, and `GET /api/config/avatars-enabled`.

After every test, `escapedHttp`, `escapedSockets` and `browserErrors` are each `[]`.

- **S1. `the PADD projects route to Mobile, and 769 does not`** (padd projects only). Goto `/`: `mobile-shell` is visible. Report only: `matchMedia('(pointer: coarse)').matches`, `innerWidth` and the breakpoint. Then `setViewportSize({ width: 769, height: 1024 })` and goto `/` again: `mobile-shell` and `compact-conversation` both have count 0. If the 768 project does not route to Mobile, fail with the measured values in the message: the code says it must (S3b-D2).
- **S2. `a crew link opens that crew member's conversation`.** Compact projects use `/#compact&view=crew&agent=alpha`; padd projects use `/#view=crew&agent=alpha`. The conversation wrapper (`compact-conversation` or `mobile-conversation`) has `data-agent-id="alpha"` and `data-thread-id="alpha-dm"`. `POST /api/agent/alpha/thread` is delivered exactly once. `activeProfileAgent` and `activeProfileThreadId` are `null` (`__store`). In Compact, `GET /api/hearing/state` is among the deliveries (the lifecycle still mounts).
- **S3. `Crew: one crew member opens their conversation, two open a room`** (Compact and padd projects).
  - The Crew control (`#hxi-sidebar-crew`) is at least 24x24, lies inside the `thread-sidebar` box and passes a hit test: in the rail at 390, in the header at 768 and 1440. It does not overlap `sidebar-new-chat`.
  - Focus it and press Enter, choose Beta, Start: the wrapper shows `beta`.
  - Crew again, choose Alpha and Beta, Start: `POST /api/threads` is delivered with participants `['alpha','beta']`, the wrapper shows `room-ab`, and `group-chat-title` reads `Alpha, Beta`.
  - Open Crew and press Escape: the picker is gone and `#hxi-sidebar-crew` is focused.
  - At 390, with the drawer open, Crew closes the drawer and the picker is the topmost element at its centre (`elementFromPoint`).
  - `activeProfileAgent` stays `null`.
- **S4. `an id holding compact opens the full App on a desktop, with a Copy link`** (`c1440` only). Goto `/#view=crew&agent=compact-scout`: no `compact-conversation`, and the region named `compact-scout`'s callsign is open. Its Copy link control exists.
- **S5. `#compact&view=crew&agent=desktop-scout stays Compact`** (Compact projects). `compact-conversation` is visible with `data-agent-id="desktop-scout"`.

Screenshots are not committed.

---

## 10. Proof that nothing else moved

**On screen:** links open conversations in Compact and on a phone; a Crew control appears in the threads list; the phone has the threads rail and names its conversation; ids holding the words route by device.

**Unchanged, and shown by:**
- every existing test except the six pins of 5.5;
- AD-1243's suite;
- 2a's, 2b's and 2c's suites (`*.ad1308s2*.test.*`);
- the isolated configs `ad1308s2c`, `ad1308s2b`, `ad1308s2`, `ad1308` and `issue1369` in M4. `issue1369`'s only failure stays its known baseline test at `conversation-viewport.spec.ts:387` (#2034 F35a), and its MobileShell matrix (`:454-674`) and Compact rows pass.

---

## 11. What does not change (do not build)

- **3a's files:** `components/ui/overlay.ts`, `components/shell/navAnchors.ts`, `components/shell/ShipNav.tsx`, `components/ViewSwitcher.tsx`, `chats/ChatsPanel.tsx`, `CrewRosterPanel.tsx`, `wardroom/WardRoomPanel.tsx`, `KnowledgeBrowserPanel.tsx`, `profile/ProfileWorkTab.tsx`, `profile/ProfileInfoTab.tsx`, `profile/CrewAvatarPopout.tsx`, `profile/EmptyChatAddPeople.tsx`, `profile/GroupChatHeader.tsx`.
- `App.tsx`, `main.tsx`, `navigation/host.ts`, `navigate.ts`, `shipDestinations.ts`, `canvasMiss.ts`, `CognitiveCanvas.tsx`, `AgentProfilePanel.tsx`, `ProfileChatTab.tsx`, `useStore.ts`, `threadApi.ts`, `MobileMesh.tsx` (F80), `useHearingLifecycle.ts`, `HearingStatus.tsx`.
- `desktop/` (F88), and every backend file.
- No store field, persisted key, dependency, CSS file or new HTTP route. No writer of the hash in Compact or Mobile.

---

## 12. Data honesty

Navigation only. A link to an agent the roster lacks opens nothing in any shell. A server that does not answer opens nothing, and nothing claims it did (`unavailable`). Mobile's header names the conversation it shows.

---

## 13. Milestones (each a bounded Builder delegation)

Run everything from `ui/` in the build worktree. Never use `D:\ProbOS\ui`, never `--outDir`, never the default `playwright.config.ts`. Run `npm ci` and Playwright only when the orchestrator says the host is free. Run `npx tsc -b` after every milestone.

| M | Builds | Focused gate (new + immediate consumers) |
|---|---|---|
| M0 | nothing | Re-run section 25's commands at the build base. Every row of 4.10, every anchor of section 1 and every "Today" cell of 5.5 must hold, or stop and return the drift. `git diff --stat fe0e4ee4 HEAD -- ui desktop` may list only files outside 3b's footprint (section 5), or each moved anchor is re-read and reported. If 3a has merged, confirm it touched none of 3b's files. |
| M1 | Section 1 | 6.1 to 6.6; `entryRoute.test.ts`, `roomUrl.ad1308s2.test.ts` (with pins 1 to 4), `destinations.ad1308.test.ts`, `destinations.outcome.ad1308s2.test.ts`, `navigationPaths.ad1308.test.tsx`, `hostPaths.ad1308s2.test.tsx`, `canvasMiss.ad1308s2c.test.ts`, `singleEntry.guard.ad1308.test.ts`, `deepLinkView.test.ts`, `AgentProfilePanel.copyLink.ad1308s2.test.tsx` (with pin 5) |
| M2 | Section 2 | 6.7, 6.8, 6.9; `ThreadSidebar.*.test.tsx` (12 files), `NewChatModal.test.tsx`, `NewChatModal.hydrate.test.tsx`, `CompactApp.sidebar-integration.test.tsx`, `CompactApp.hearing.test.tsx`, `EmptyChatAddPeople.test.tsx`, `GroupChatHeader.test.tsx`, `ChatsPanel.test.tsx`, `ProfileChatTab.threadTranscript.test.tsx`, `singleEntry.guard.ad1308.test.ts`. Pin 6 is edited here (run in M4). |
| M3 | Section 3 | 6.10, 6.11; `MobileShell.test.tsx` (every case, unchanged), `usePadDevice.test.ts`, `entryRoute.test.ts`, `singleEntry.guard.ad1308.test.ts` |
| M4 | Section 4 | `npx playwright test -c playwright.ad1308s3b.config.ts`. Then, on the final code: `ad1308s2c`, `ad1308s2b`, `ad1308s2`, `ad1308`, `issue1369`; the browser mutants of section 14; `npm run build` into the build worktree's `ui/dist` only |

---

## 14. Mutation table (run once against the M4 tree; that run is the campaign of record: record the base tree and each mutated file's sha256, and which rows to rerun if a file differs)

| # | File | Mutation | Must fail |
|---|---|---|---|
| 1 | `entryRoute.ts` | substring routing restored | 6.1-3, 6.1-4, 6.1-5, 6.11-2 |
| 2 | same | keys compared case-sensitively | 6.1-1, 6.1-2 |
| 3 | same | values route too (all params' values checked) | 6.1-3 |
| 4 | `roomUrl.ts` | `keyOf` lowercases again | 6.2-1, pin 1 |
| 5 | same | `isLinkableCrewId`'s word test restored | 6.2-2, 6.2-3, pins 2, 3, 5 |
| 6 | `destinations.ts` | `applyCrewDeepLink` ignores `present` | 6.3-1, 6.5-1 |
| 7 | same | the cleanup does not abort | 6.3-3, 6.5-5 |
| 8 | same | a rejection delivers nothing | 6.3-5 |
| 9 | `conversationShell.ts` | the crew path calls `navigate` | 6.4-7, 6.9-7, 6.10-9 |
| 10 | same | the cache hit skips the hydration check | 6.4-3 |
| 11 | same | an unknown agent posts anyway | 6.4-4 |
| 12 | same | a null answer returns `opened` | 6.4-5 |
| 13 | same | an aborted signal still selects | 6.4-8, 6.4-9 |
| 14 | same | `createShellPresenter` does not abort the previous one | 6.4-9, 6.9-8 |
| 15 | same | the readers write `crewHash(..., null)` on `unknown_agent` | 6.5-4 |
| 16 | `ThreadSidebar.tsx` | Crew calls `onCrew` without closing the drawer | 6.7-4 |
| 17 | same | Crew rendered without `onCrew` | 6.7-1 |
| 18 | `NewChatModal.tsx` | `navigate` instead of the context | 6.8-1, 6.8-3, 6.9-6 |
| 19 | same | `await present(...)` before `onClose` | `NewChatModal.test.tsx` "1 selected" (synchronous), 6.8-1 |
| 20 | `CompactApp.tsx` | no provider | 6.9-6, 6.9-7 |
| 21 | same | readers not installed | 6.9-1, 6.11-1 |
| 22 | same | the picker's `onClose` does not refocus | 6.9-5 |
| 23 | same | `useHearingLifecycle()` removed | `CompactApp.hearing.test.tsx` |
| 24 | `MobileShell.tsx` | the display follows `activeThreadId` instead of the local selection | `MobileShell.test.tsx` "yields to a newer %s selection" (AD-1243), 6.10-4 |
| 25 | same | readers not installed | 6.10-5, 6.11-2 |
| 26 | same | the selection effect does not call `syncRef` | 6.10-11 |
| B1 | `entryRoute.ts` | substring routing restored | S4 |
| B2 | `ThreadSidebar.tsx` | the `THREADS` span loses `minWidth: 0` and CREW gains a glyph | S3 (inside-the-box check), or survival reported with the measured header widths |
| B3 | `MobileShell.tsx` | readers not installed | S2 (padd) |
| B4 | `conversationShell.ts` | `select` replaced by `navigate` | S2, S3 (`activeProfileAgent` null) |

Row 9: the single-entry guard allows `navigate`, so only the named Vitest cases can catch this mutant. B2 may survive if the header still fits: report the widths, do not weaken S3.

---

## 15. Section audit (the Builder fills the evidence column)

| Section | Milestone | Evidence |
|---|---|---|
| 1 reader, address, presenter | M1 | 6.1 (8), 6.2 (3), 6.3 (5), 6.4 (10), 6.5 (6), 6.6 (1), pins 1 to 5; rows 1 to 15 |
| 2 sidebar, modal, Compact | M2 | 6.7 (4), 6.8 (3), 6.9 (8), pin 6; rows 16 to 23 |
| 3 Mobile | M3 | 6.10 (12), 6.11 (2), AD-1243 unchanged; rows 24 to 26 |
| 4 browser | M4 | spec (S1 on 2 projects, S2 and S3 on 5, S4 on 1, S5 on 3); five other configs; B1 to B4 |

---

## 16. Dependencies, and how 3a and 3b stay independent

- **Nothing must merge first.** The two slices have no file in common: 3a's footprint is section 11's first bullet, and 3b's is section 5.
- **The one shared seam is `NewChatModal`,** which 3a's `EmptyChatAddPeople.tsx:64` and `GroupChatHeader.tsx:346` render. 3b changes the modal's internals, not its props (`onClose`, `seedParticipantId`). The modal still calls `onClose` on Cancel, Escape and Start, so 3a's `useFocusReturnOnClose(pickerOpen, ...)` behaves the same. 3a's 6.7 cases render no provider, so the modal calls `navigate` exactly as before.
- **After both merge,** an in-room Start in Compact switches the conversation, which unmounts the empty-chat opener. 3a's focus return finds no connected opener and moves nothing. The composer focus comes from 3b.
- **3c edits `conversation-viewport.spec.ts`** at `:1478-1483` and 3b at `:1140`. These are separate hunks. Whichever merges second merges `main` first.
- **3d follows 3b** (`destinations.ts`' outcomes, `conversationShell.ts` room links).
- The gate, the PR and the merge follow `.github/agents/orchestrator.agent.md` (**Gate, Batch and Push**, **Selected gate**, **Nightly merge freeze**).

---

## 17. Tracking

**`PROGRESS.md`:**

```markdown
**AD-1308 slice 3b (2026-MM-DD), #1363 -- one way in on every shell; UI only.**
- The entry route reads hash keys (F15): crew ids holding `compact` or `desktop` no longer switch shells, and every id has a room link (F60, F61).
- Compact and Mobile open a crew link's conversation, and their threads list has a Crew control (one crew member: their 1:1; two or more: a room), through one presenter per shell that never opens the desktop quarters (S3-D2). Mobile has the threads list and names the conversation it shows.
- Not claimed: a link pasted into the tray app (F88), keeping the conversation when switching to the full HXI (F83), screen readers, and a real phone (only Playwright's touch emulation was run).
```

**`DECISIONS.md`:** a new entry "AD-1308 slice 3b" covering:
- S3b-D1 (keys, not words);
- S3b-D3 and D4 (the presenter, `unavailable`, the injected presenter);
- S3b-D5 (the context, and why not a prop);
- S3b-D6 (Mobile's own selection, AD-1243 kept).

**#2034:** close F15, F60, F61 and F79; record F59 closed without a change (S3-D6); add F88 to F91 (section 22) after the merge, with a duplicate search. **#1363:** the decisions above, marked "decided by the Architect". **Ledger:** regenerate, then `--check`. **`roadmap.md`:** nothing.

---

## 18. Acceptance criteria

0. M0 passes.
1. Every milestone's focused list is green, and `npx tsc -b` is clean.
2. Only the six pins of 5.5 change, each with its inline reason. No case in `MobileShell.test.tsx` changes.
3. `npx playwright test -c playwright.ad1308s3b.config.ts` passes in all five projects, with the escape arrays and browser errors empty. The five other configs of M4 pass; `issue1369` may fail only at `conversation-viewport.spec.ts:387` (#2034 F35a).
4. On a PADD project, `/#view=crew&agent=alpha` shows alpha's conversation. `/#compact&view=crew&agent=alpha` does the same in Compact (S2).
5. The Crew control opens a 1:1 and a room in both shells, and Escape returns focus to it (S3).
6. A crew id holding `compact` opens the full App on a desktop, with a Copy link (S4). `#compact&view=crew&agent=desktop-scout` stays Compact (S5).
7. `activeProfileAgent` and `activeProfileThreadId` are never set by Compact or Mobile (6.9-7, 6.10-9, S2, S3, pin 6).
8. Every mutant of section 14 fails a named test, or its survival is explained.
9. `npm run build` writes only the build worktree's `ui/dist`. `scripts/gen_ad_ledger.py --check` passes.
10. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

---

## 19. Review brief (paste to the Diff Reviewer)

> **Change.** AD-1308 slice 3b, UI only. Contract `prompts/ad-1308-s3b-one-way-in-on-every-shell.md`.
> - `entryRoute.ts` routes on hash keys.
> - `roomUrl.ts`' `keyOf` is exact and `isLinkableCrewId` drops its word test.
> - `destinations.ts` adds `unavailable`, `DestinationPresenter` and an injected presenter for `applyCrewDeepLink`.
> - The new `conversationShell.ts` presents `DestinationRef`s in Compact and Mobile; the new `presenterContext.ts` carries a presenter to `NewChatModal`.
> - `ThreadSidebar` gains an optional Crew control; `CompactApp` and `MobileShell` install readers and provide their presenter; Mobile gains a local selection and the sidebar.
>
> **Properties.**
> 1. No value in the hash changes the shell; only a `compact` or `desktop` key does, in any case.
> 2. Nothing under Compact or Mobile writes `activeProfileAgent` or `activeProfileThreadId`, or names `openAgentProfile`/`openGroupChatThread`.
> 3. The presenter selects only after a successful, unaborted answer, and the newest request wins.
> 4. `applyCrewDeepLink` with no presenter behaves exactly as before; with an async presenter, no outcome after cleanup.
> 5. Mobile with no selection behaves exactly as before. Its claim effect keeps one subscription and its rules.
> 6. Compact and Mobile write nothing to the address.
> 7. `NewChatModal`'s props and its synchronous desktop path are unchanged.
> 8. The browser config cannot reach a backend (port 5207, `proxy: {}`, escapes empty).
>
> **Consumers.**
> - `main.tsx:31` (entry) and `desktop/src/main/index.ts:115` (`#compact`).
> - `AgentProfilePanel.tsx:411` (Copy link).
> - `roomUrl.ts:107,145-151` (the full App's sync and its F20 strip, which must ignore `unavailable`).
> - `EmptyChatAddPeople.tsx:64` and `GroupChatHeader.tsx:346` (in-room modal).
> - `MobileShell.test.tsx:192-437` (AD-1243).
> - `conversation-viewport.spec.ts:454-674,1071-1160,1489-1514` (#1369 Compact and Mobile rows).
> - `singleEntry.guard.ad1308.test.ts`.
>
> **Live probes.** None.

---

## 20. The Captain's live check (after he rebuilds `ui/dist`; no restart; about four minutes)

1. Hard-refresh (Ctrl+F5) on the desktop and on the phone.
2. On the desktop, open a crew member's quarters and use **Copy link**. Open the link on the phone: that crew member's conversation opens, and the header shows their name.
3. On the phone, tap the chevron at the left to open the threads list, then tap the person-plus glyph (**Talk to a crew member**). Choose two crew members and **Start chat**: a room with both opens.
4. In a desktop browser tab, open the same link with `#compact&` in front of `view=` (for example `http://<host>/#compact&view=crew&agent=<id>`): the Yeo chat page opens on that crew member's conversation.
5. In that page, choose **CREW** at the top of the threads list, pick one crew member and **Start chat**: their conversation opens and the cursor is in the message box. Open **CREW** again and press Escape: the amber ring is back on **CREW**.
6. Open the copied link in an ordinary desktop tab: it still opens the quarters in the full HXI.

---

## 21. PR text rules

Subject without `AD-`/`BF-` and without close, fix or resolve, for example `HXI: one way in on every shell (slice 3b)`. The body covers:
- UI only; rebuild `ui/dist`, no restart;
- the review rounds and `Size findings: <n>`;
- the broad gate's label and kind, per **Selected gate**.

It ends with `Refs #1363.` Before the merge, the orchestrator runs `scripts/nightly_status.py --check-merge`.

---

## 22. Follow-ups

3b closes F15, F60, F61 and F79, and 2a `:640` and 2b `:478`, `:666` (S3-D2, S3-D3). F59 closes without a change (S3-D6, S3b-D11). F83 stays open (S3b-D10). New rows:

| # | Finding | Evidence | Owner |
|---|---|---|---|
| F88 | The tray app cannot receive a crew link. A `probos://` deep link becomes a path route plus `#compact` (`desktop/src/main/deepLink.ts:44-108`; `index.ts:111-117,204-205`), and the window has no address bar. Compact reads `#compact&view=crew&agent=<id>` after 3b, but nothing can deliver it to the tray. | 3b section 1, S3b-D9 | The Yeo tray app (`desktop/`; AD-759's parser rules) |
| F89 | Compact's title bar names Yeo for every conversation, including a sidebar pick or a link (`CompactApp.tsx:178-190` reads `yeo`, not the displayed agent). Mobile names its conversation after 3b. | S3b-D7 | A later HXI pass |
| F90 | A phone in landscape (CSS width above 768) or a tablet wider than 768 CSS px opens the full HXI. The PADD gate is a coarse pointer and `innerWidth <= 768` (`usePadDevice.ts:43-45`, `useBreakpoint.ts:12-13`), decided once at load (`main.tsx:31`). An observation, not a defect claim. | S3b-D2 | AD-708 owner |
| F91 | A horizontal swipe over Mobile's threads list switches to the mesh, because the swipe handlers sit on the whole body (`MobileShell.tsx:165-169`). Inferred from the code, not measured. | section 8 | AD-708d owner |

---

## 23. Prior Art and Blind Spots

Date used for the overdue checks: **2026-12-05**.

| Source | Decision | Reason |
|---|---|---|
| Internal: AD-708a/b (device gate), AD-1243 (Mobile thread ownership), AD-931/937 (the modal's branches), AD-1058 (`getOrCreateAgentThread`), slice 1's single-entry guard and 2a's readers | **Absorb** | 3b reuses every one; none is re-implemented. |
| [Matrix `matrix.to` navigation](https://spec.matrix.org/latest/appendices/#matrixto-navigation) | **Adopt** | A link names a room or user by identity and each client resolves it in its own way. That is S3-D2: one request, one presenter per shell. |
| [WHATWG URL `URLSearchParams`](https://url.spec.whatwg.org/#interface-urlsearchparams) | **Adopt** | One parser for the shell key and the view keys (S3b-D1). Decoding and the leading `?` behave as in every reader. |
| [React: passing data deeply with context](https://react.dev/learn/passing-data-deeply-with-context) | **Adopt** | Carries the shell's presenter to an inner modal without prop threading through another slice's files (S3b-D5). |
| [DOM `AbortController`](https://dom.spec.whatwg.org/#interface-abortcontroller) | **Adopt** | Latest-wins presentation and cancellation on cleanup (S3b-D3, D4). |
| Playwright touch emulation ([Playwright mobile emulation guide](https://www.mintlify.com/microsoft/playwright/guides/mobile-emulation), [Chromium pointer issue](https://issues.chromium.org/40878325)) | **Considered** | No source states that `hasTouch`/`isMobile` set `(pointer: coarse)`. This repo's own spec measures it (`conversation-viewport.spec.ts:536`), and S1 re-measures. |
| `docs/research/` | **Considered** | No study covers entry routing or shell navigation. |
| `docs/research/reference-projects.md`: MCP Apps (overdue), AG-UI (*never*) | **Considered, deferred** | Neither is about entry routing or link handling. No row examined, none updated. |

**Blind spots named:**
- AD-1243's pins against a "follow `activeThreadId`" design (S3b-D6).
- #1369 pinning the desktop-state write in Compact and Mobile (pin 6).
- The in-room modal being 3a's seam (section 16).
- A server failure that looks like an unknown agent (`unavailable`).
- A late answer after a newer pick (latest wins).
- Factory mocks of `threadApi` (section 8).
- The tray's missing address bar (F88).
- The landscape phone (F90).
- The swipe over the list (F91).
- Keyboard pop-up on a phone after Start (S3b-D8).

---

## 24. Risks not closed

| # | Risk | Mitigation |
|---|---|---|
| R1 | A real phone (iOS Safari, Android Chrome) was not used: whether it reports `(pointer: coarse)` and a portrait `innerWidth` at most 768 is assumed from the standards and Playwright's emulation | The Captain's live check, step 2. |
| R2 | At 390 px the 56 px rail narrows Mobile's chat to about 334 px | #1369's MobileShell matrix asserts at least 280 px for the transcript (`:520-521`) in M4; S3 reports the widths. |
| R3 | Screen readers and real touch beyond Playwright were not tested | Not claimed. |
| R4 | Compact's conversation agent is a group thread's first participant (AD-792's rule). A thread whose first participant is not a crew agent would show that id. | Inherited, unchanged; 3b's rooms are created with the crew first (`NewChatModal.tsx:56`). |

---

## 25. Verified Against Codebase (2026-12-05, `fe0e4ee46303b39f99d6265b2ed699fe8afe8000`)

Read, Grep, Glob, `git` and `gh` only. No test, build or install was run.

```text
git rev-parse HEAD
  fe0e4ee46303b39f99d6265b2ed699fe8afe8000
git diff --stat 40fafc432d7283e6b47438323086b15e09feeeff HEAD -- ui desktop
  only 2c's files: e2e/ad1308s2c-canvas-miss.spec.ts, playwright/vite.ad1308s2c.config.ts, CognitiveCanvas.tsx (+test), navigation/canvasMiss.ts (+test), navigationPaths.ad1308.test.tsx
Read ui/src/entryRoute.ts
  8-13 lowercases the hash, includes('compact') then includes('desktop')
Read ui/src/main.tsx
  31 resolveEntryTarget(window.location.hash, isPadDevice()); 33-53 three roots
Read ui/src/hooks/usePadDevice.ts; ui/src/hooks/useBreakpoint.ts
  43-45 coarse && getBreakpoint()==='mobile'; 12-13 w > 768 tablet, else mobile
grep -n "viewport" ui/index.html
  5: width=device-width, initial-scale=1.0
Read ui/src/CompactApp.tsx
  41-51 switchToFull; 54-56 useWebSocket, useHearingLifecycle; 77-85 derivedAgentId; 213 row container; 214-221 ThreadSidebar; 222 compact-conversation; 233 ProfileChatTab threadId=activeThreadId
Read ui/src/MobileShell.tsx
  7-16 imports (no reader); 29-33 #desktop; 48-51 Yeo resolution; 66-108 claim effect (81-84 derivation, 102 subscribe); 139 'Yeo'; 165-169 swipe; 171-184 chat
Read ui/src/__tests__/MobileShell.test.tsx
  192-437 AD-1243; 326-340 foreign selection keeps the displayed thread; 391-402 return to chat claims yeo-thread; 404-426 one subscription
Read ui/src/navigation/destinations.ts, navigate.ts, roomUrl.ts
  destinations 20-22, 24-25, 41-56, 86-92, 106-134; navigate 5-7; roomUrl 27-30 keyOf lowercases, 63-69 isLinkableCrewId, 101-113, 123-142, 145-151, 154-168
Read ui/src/navigation/__tests__/singleEntry.guard.ad1308.test.ts
  15 ALLOWLIST useStore.ts, destinations.ts; 17-18 detectors
Read ui/src/navigation/__tests__/roomUrl.ad1308s2.test.ts:1-260
  79-83 6.2-3; 132-148 6.2-7; 159 6.2-8; 240-257 6.2-12
Read ui/src/__tests__/entryRoute.test.ts
  39-78 (unchanged by 3b)
grep -rn "isLinkableCrewId|buildCrewRoomLink|my-desktop|compact-7" ui (node_modules excluded)
  roomUrl.ts:67,77-78,107; AgentProfilePanel.tsx:24,411; roomUrl.ad1308s2.test.ts only
Read ui/src/components/profile/__tests__/AgentProfilePanel.copyLink.ad1308s2.test.tsx:284-297
  70 DESKTOP='desktop-scout'; 290-297 6.6-5 no Copy link
Read ui/src/components/sidebar/ThreadSidebar.tsx:17-86, 170-224, 487-686, 896-1075
  50-51 widths 240/56; 58-65 props; 507-530 narrow (<600 at 513); 660-667 handleSelect; 669-682 New chat (Yeo); 929-958 rail; 986-994 dialog + Escape; 1009-1047 header
Read ui/src/components/chats/NewChatModal.tsx
  20 navigate; 26 props; 46-51 one agent; 53-65 group; 72 Escape
Read ui/src/components/chats/__tests__/NewChatModal.test.tsx:1-130
  96-106 one agent asserted synchronously
grep -n "<NewChatModal" ui/src
  ChatsPanel.tsx:826; GroupChatHeader.tsx:346; EmptyChatAddPeople.tsx:64; tests
grep -n "\bnavigate(" ui/src (tests excluded)
  agents.tsx:436; ChatsPanel.tsx:376; NewChatModal.tsx:47,63; CognitiveCanvas.tsx:47; BridgeNotifications.tsx:201; CrewRosterPanel.tsx:209; WorkBoard.tsx:865
Read ui/src/components/sidebar/threadApi.ts:116-127, 505-619
  listThreads catches; 516-531 createThread; 593-609 getOrCreateAgentThread
Read src/probos/routers/agents.py:2885-2914; grep get_or_create_default_for_agent src/probos
  crew-only (400), 404 unknown; threads/__init__.py:1233 participants [agent_id]
Read ui/src/components/profile/profileThreadResolution.ts
  12-19 prop > activeProfileThreadId > threadIdByAgent
Read ui/src/components/ui/Button.tsx, IconButton.tsx; grep minTarget tokens.ts; grep ^export Glyphs.tsx
  Button 66-85 (80-81 24 px); IconButton 8-14; tokens 27 minTarget 24; Glyphs 77 UserPlus
Read ui/src/components/perception/useHearingLifecycle.ts:1-12
  5-6 only HearingStatus renders
Read ui/src/deepLinkView.ts:38-95
  44-46 comment cites includes('compact'); 50 get('view')
Read ui/src/__tests__/CompactApp.sidebar-integration.test.tsx:1-100; ThreadSidebar.collapse.test.tsx:20-82
  13-46 mocks; 87 fetch stub; collapse 29 clientWidth stub, 39 dialog 'Thread navigation'
grep -n "?raw" ui/src
  no scan of entryRoute, roomUrl, ThreadSidebar, CompactApp, MobileShell; NewChatModal only for the emoji guard (ProfileChatTab.threadTranscript.test.tsx:31,541)
Read ui/e2e/conversation-viewport.spec.ts:400-410, 454-674, 876-960, 1071-1160, 1486-1525, 1628-1689
  402-407 probe viewports; 455/499/536 coarsePointer true under hasTouch+isMobile; 520-521 >=280; 633 header 'Yeo'; 884 MobileShell coarse host; 945; 1071-1099 reopen; 1123-1143 in-room group, 1140 profileThread pin; 1155-1156; 1489-1495 sidebar 56/240
Read ui/e2e/mobile-shell.spec.ts; ui/e2e/_helpers.ts:95-230
  4 PADD 390 (default config); isolation key = METHOD + path + search; denied -> abort; pageerror -> browserErrors
Read ui/playwright.ad1308s2c.config.ts, ui/vite.ad1308s2c.config.ts; ui/e2e/ad1308s2b-band.spec.ts:150-260
grep -n "PORT ?? '" ui/*.config.ts; grep 5207|5209|5211 ui/*.ts prompts/*.md
  5189, 5191, 5193, 5195, 5199, 5201, 5205 taken; 5207 only in the plan
Read desktop/src/main/index.ts:100-140, 195-233; desktop/src/main/deepLink.ts
  111-117 '#compact' or ''; 204-205 loadURL route + hash; deepLink 44-108 path routes only
gh issue view 2034 --json body (grep F15., F59., F60., F61., F8[4-7], F35a)
  F84 to F87 present; F88 free; F74 to F83 reserved
Read prompts/ad-1308-s2b-the-navigation-band.md:478, :666; prompts/ad-1308-s2a-one-place-at-a-time.md:640
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py
  CEILING: AD-1419 (GitHub issue titles, 1658 issues, not truncated); NEXT: AD-1420
```

### Absence Verified (2026-12-05, at `fe0e4ee4`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | Compact and Mobile install no address reader | Read both files' imports | `CompactApp.tsx:12-27`, `MobileShell.tsx:7-16`: no `roomUrl`, `destinations`, `deepLinkView` | yes |
| 2 | Only `CompactApp` mounts `ThreadSidebar`, and it calls no `useStore.subscribe` | Grep `<ThreadSidebar\|useStore\.subscribe` in `ui/src` (tests excluded) | `CompactApp.tsx:214`; subscribes only in `hearingLink.ts`, `connections.tsx`, `BridgeNotifications.tsx`, `approvalPolling.ts`, `MobileShell.tsx` | yes |
| 3 | No `navigate(` inside `ProfileChatTab`'s subtree but `NewChatModal`'s | Grep `\bnavigate\(` (tests excluded) | the 8 call sites in section 25 | yes |
| 4 | No test renders a shell with a factory mock of `threadApi` | Grep `vi.mock(.*threadApi` | 14 files under `profile/`, `chats/`, `crew/`; none renders `CompactApp` or `MobileShell` | yes |
| 5 | No e2e asserts that a `compact`/`desktop` id lacks a link | Grep `agent=[^&]*(compact\|desktop)` (i) in `ui` | e2e hits are `alpha`, `nobody`, `beta` behind `#desktop` | yes |
| 6 | Port 5207 and the spec name are free | Grep in configs and prompts | the plan only | yes |
| 7 | No writer of `activeProfile*` outside the store | Grep `activeProfileAgent:\|activeProfileThreadId:` (tests excluded) | `useStore.ts` and the resolver's parameter only | yes |

---

## 26. Drift against the plan (section 4.1, anchors read at `40fafc43`)

No 3b file changed between `40fafc43` and `fe0e4ee4` (2c touched none of them). The drift is against the plan's own text.

| Plan says | At `fe0e4ee4` | Decision |
|---|---|---|
| `NewChatModal` gets an optional `present` prop | The in-room mounts (`EmptyChatAddPeople.tsx:64`, `GroupChatHeader.tsx:346`, 3a's files) live inside `ProfileChatTab`, which both shells render, and they call `navigate` today (problem 4) | **Replaced** by a context (S3b-D5). The prop would need 3a's files or leave the in-room path on the desktop presenter. |
| Mobile: "the chat follows the selected conversation" | Following `activeThreadId` breaks `MobileShell.test.tsx:326-340,391-402` | **Mobile-local selection** (S3b-D6). AD-1243 is unchanged. |
| `presentInConversationShell(...) : Promise<DestinationOutcome>` | `NewChatModal.test.tsx:96-106` asserts the desktop path synchronously, and the cache and room paths need no wait | Returns `DestinationOutcome \| Promise` (S3b-D3). |
| Readers "built on `installHashNavigation` and `parseCrewDeepLink`" | `applyCrewDeepLink` already owns the roster wait (`destinations.ts:106-134`) | It gains an injected presenter (S3b-D4), and `unavailable` arrives in 3b, not 3d. |
| Pins: `roomUrl.ad1308s2.test.ts:141-147`, 6.2-3, the `isLinkableCrewId` cases, `entryRoute.test.ts:39-76` | `:141` already expects `mobile`; the fault pins are `:143-147`. Also `:133-135`, `:159`, `:245`, `:250`, `AgentProfilePanel.copyLink.ad1308s2.test.tsx:290-297`, and `conversation-viewport.spec.ts:1140`. `entryRoute.test.ts` runs to `:78`. | 5.5 lists all six. |
| `ThreadSidebar.tsx:501-525` narrow | Measurement at `:507-530` (`<600` at `:513`) | Re-anchored. |
| 3b's Captain sentence: a link "opens ... in the Yeo tray app" | The tray has no address bar, and its `probos://` links become path routes (`deepLink.ts:44-108`, `index.ts:111-117`) | **Narrowed** to the Compact page in a browser and the phone; F88. |
| `MobileShell.test.tsx:192-440` | The file ends at `:437` | Cited as `:192-437`. |
| "useHearingLifecycle mounts AD-1378's hearing block there" (request) | The hook renders nothing (`useHearingLifecycle.ts:5-6`); Compact calls it at `:56`, Mobile not at all | S3b-D12: nothing to move or cover. |
| PADD second width "to measure" | `useBreakpoint.ts:12-13`: at most 768 is mobile; #1369's spec shows coarse emulation at 390 | 768 and a 769 probe (S3b-D2, S1). |

---

## 27. Execution instructions (the highest-risk constraints, restated)

- No case in `MobileShell.test.tsx` may change. If one fails, stop and return: it is an AD-1243 contract.
- Nothing in `conversationShell.ts`, `CompactApp.tsx` or `MobileShell.tsx` names `openAgentProfile`, `openGroupChatThread`, `activeProfileAgent` or `activeProfileThreadId` as a write.
- Do not touch 3a's files (section 11). `NewChatModal`'s props do not change.
- Store selectors return primitives. The claim effect keeps one subscription.
- Only the six pins of 5.5 change, each with its inline reason. Stage explicit paths; never `git add -A`. `prompts/_hxi_*` and `prompts/_TEMPLATE.md` are never committed.
- Never build into `D:\ProbOS\ui\dist`, never restart the vessel, never touch `config/system.yaml`.

---

## 28. Build notes (2026-12-06, the orchestrator): where the build departed from this contract

The sections above are as drafted. These are the places the build departed from them or corrected them, with the evidence; where they disagree, these win.

1. **The presenter has an epoch, and a link waiting for the roster gets its own presenter (changes S3b-D3, S3b-D4, 4.4, 4.8, 4.9 and the readers).** M2's first review found, and the orchestrator reproduced by execution, that a boot link `#compact&view=crew&agent=alpha` still waiting for the roster presented when the roster arrived and replaced a sidebar pick made in between (measured shown `{alpha, alpha-dm}` with one DM POST), because `presenter.cancel()` aborts only a presentation already in flight. The Architect's decision: `createShellPresenter` keeps an epoch that `present()` and `cancel()` each advance, and `ShellPresenter` gains `deferred()`: a presenter for ONE application of a link, made when the link is read, that presents only while no `present` or `cancel` has happened since and otherwise answers `unavailable` with no select, no write and no request. `installConversationShellReaders` takes the shell's presenter and applies each link (at boot and on each `hashchange`) through its own `presenter.deferred()`; `CompactApp.tsx` and `MobileShell.tsx` pass the presenter to it, and the shell unmounting cancels it. 6.4, 6.5, 6.9 and 6.10 pin it. Where the text above shows `ShellPresenter { present; cancel }` (4.4) and the readers called with `present: presenter.present` (4.8 and 4.9), read `ShellPresenter { present; cancel; deferred }` and `presenter: presenter`.
2. **A Cancel during a group creation no longer opens the room (changes S3b-D5 and 4.6; a behaviour change in the full App).** M2's first review also found that a cancelled group creation (the `createThread` POST still pending, the modal gone) opened the room when the answer arrived and replaced a newer sidebar pick (measured shown `{alpha, room-ab}` instead of `{beta, side-1}`). The Architect's decision: `NewChatModal` keeps a `live` ref that its unmount clears (every mount unmounts the modal on close, so unmounting is Cancel in all four mounts); after the answer the room is always hydrated with `setChatThread` and announced, and only while the modal is live does it present the room and close Conversations and the modal. In the FULL App this means: **Cancel during a group creation now cancels the room opening; the created room stays in the thread list.** The modal's props do not change. 6.8 pins it, including a StrictMode host (the shipped app is not under StrictMode: `main.tsx:33-53`; S3b-F7).
3. **A room created from any New chat appears in an open Conversations list: a module channel, not a prop (changes S3b-D5, 4.6 and section 11).** M2's third review found that the list is a snapshot filled by `listThreads()` on open, so a room hydrated by a New chat mounted elsewhere (the in-room mounts in `EmptyChatAddPeople.tsx` and `GroupChatHeader.tsx`, which this slice must not edit) did not appear in it; the orchestrator reproduced it by execution with the quarters and the list open together. The Architect's decision: `components/chats/createdThreads.ts` (new; `announceThreadCreated`, `subscribeThreadCreated`; a module-level channel with no stored value, the shape of `indicatorInset.ts`) and a subscription in `ChatsPanel.tsx` while it is open (`prev.some` keeps a room that an open's fetch already holds from being listed twice: S3b-F8). The optional `onCreated` prop on `NewChatModal` that M2's round-3 candidate carried, passed only at `ChatsPanel`'s own mount, missed exactly these mounts and was replaced by this channel: neither `NewChatModal` nor `ChatsPanel` has it in the final build, and 4.6's "the modal's props do not change" stays true. `ChatsPanel.tsx` is therefore the one file of 3a's footprint that 3b edits (the subscription only).
4. **A deleted thread leaves nothing behind, and a deleted selection counts as none (changes 4.7 and 4.9; the delete site is in `ThreadSidebar.tsx`).** M3's review raised what Mobile shows when its selected thread is deleted, and the orchestrator found the same defect in Compact since AD-792: deleting an agent's default 1:1 left `threadIdByAgent` naming it, so the shell stayed mounted on the deleted thread. The Architect's decisions (the delete site, the rule and the late-read race):
   - Mobile's `liveSelection(state, selected)` treats a selection whose thread is not in `chatThreads` as none (Yeo's conversation, as before 3b); the selection is kept and comes back when its thread is hydrated again.
   - A confirmed delete in the sidebar writes ONE merged state update: the thread leaves `chatThreads`, every `threadIdByAgent` entry whose value is the thread goes, and `activeProfileThreadId` is cleared only if it names the thread; `activeProfileAgent` is left alone. It then clears `activeThreadId` as before and calls the new optional prop `onThreadDeleted(threadId)` once, after the delete request succeeded (never after a refused delete).
   - Both shells pass `onThreadDeleted={() => presenter.cancel()}`, so a confirmed delete cancels the shell's in-flight presentation, as a row pick does, and also voids a boot link still waiting for the roster. This fixes a race the slice's own presenter had: a crew read in flight when its default thread was deleted could restore and select the thread the user had just deleted (reproduced by execution; 6.10-18). It supersedes S3b-F3's earlier acceptance ("a deletion is not a navigation choice").
   - Pinned by 6.9-12 (the Compact twin), 6.10-16 to 6.10-18 and the four delete cases added to `ThreadSidebar.contextMenu.test.tsx`. The project cascade delete (`ThreadSidebar.tsx`, `handleProjectDeleteConfirm`) has the same stale mapping and was not changed (S3b-F14).
5. **Mobile's header is one line (a defect the browser spec's own measurement found; changes S3b-D7, 4.9, section 9's S3 and section 24's R2).** M4a's browser measurement (Chromium, 390x844 with touch) showed that the variable label of S3b-D7 broke the header for a long title: a 40-character title (`Alpha, Beta, Gamma, Delta, Epsilon, Zeta`) wrapped the label onto two lines (the header grew from 39 to 51 px), clipped the MESH button of the view toggle to "ME" (`scrollWidth` 102, `clientWidth` 72) and wrapped FULL HXI onto two lines; at 768 px nothing was squeezed, and `Yeo` and `Alpha, Beta` fit at 390. Before 3b the label was the constant `Yeo`. The Architect's decision (reduced option A; #1363, comment 7450779034): the label span is one line cut with an ellipsis (`minWidth: 0`, `overflow: 'hidden'`, `textOverflow: 'ellipsis'`, `whiteSpace: 'nowrap'`) and carries `title`, and the view toggle and FULL HXI have `flexShrink: 0`; no grow, no minimum width, no `aria-label` (the span's text is already the whole title). Pinned by case 6.10-19 (the seven values; jsdom has no layout) and by S3's long-title step at both phone projects, which asserts the header height equals the no-selection header's (39 px), the toggle's `scrollWidth` is at most its `clientWidth`, FULL HXI is one line (22 px), the label ends at or before the toggle, the computed `textOverflow` is `ellipsis` and `overflowX` is `hidden`, and, so that it cannot pass vacuously, that the label was cut at 390 px (`scrollWidth` 326 over `clientWidth` 187) and not at 768 px. The first form of the step passed with `overflow: 'hidden'` removed (the text then paints over the toggle while every measurement holds); the `overflowX` assertion kills it. `minWidth: 0` is redundant in a browser (a scroll container's automatic minimum size is already 0): removing it changes nothing in Chromium and only case 6.10-19 pins it. `HEADER_H = 34` is smaller than the 39 px header; that is older than 3b and was not measured for mesh-body overflow (S3b-F18). R2 of section 24 is measured: at 390 the rail is 55 px and the chat 334 px wide, above the 280 px #1369 asserts.
6. **Counts and pins.** Section 6's "62 new Vitest cases in 11 new files" became 81 new cases in 11 new files (6.1: 8, 6.2: 3, 6.3: 5, 6.4: 11, 6.5: 7, 6.6: 1, 6.7: 4, 6.8: 9, 6.9: 12, 6.10: 19, 6.11: 2), plus the four delete cases of the existing `ThreadSidebar.contextMenu.test.tsx`. The six pins of 5.5 changed as written; pin 6 (`conversation-viewport.spec.ts:1140`) is exercised by the `issue1369` config in M4b. No case of `MobileShell.test.tsx` changed (AD-1243).
7. **The browser spec.** `ui/e2e/ad1308s3b-shells.spec.ts`, with `playwright.ad1308s3b.config.ts` and `vite.ad1308s3b.config.ts` (port 5207, no proxy). It runs without a backend through the issue-1369 isolation helper (every request answered from an exact fixture or an enumerated app asset, `/ws/events` given a synthetic snapshot, everything else denied; each test ends with no escaped HTTP call, no escaped socket and no browser error), after a `beforeAll` warm-up that lets Vite publish its optimized dependencies. Five projects: c390, c768 and c1440 (a fine pointer: Compact on `#compact`, the full App otherwise) and padd390 and padd768 (touch phones: Mobile). Five tests: **S1** (the PADD projects) a coarse pointer at 390 and 768 px mounts Mobile, and the same pointer at 769 px mounts the full App; **S2** (all five) a crew link opens that crew member's conversation in the shell the project names, with `POST /api/agent/alpha/thread` once, the desktop quarters' `activeProfileAgent` and `activeProfileThreadId` still null and the address unchanged; **S3** (all five) the Crew control opens one conversation for one pick and a room for two (nothing is created before Start; the room request carries both participants and the title `Alpha, Beta`, which the endpoint requires, because the fixture answers with the same room whatever the request holds; the quarters stay untouched; Escape closes the picker and returns focus to Crew), Crew is at least 24 px, inside the threads list, clear of New chat and the element at its own centre (a hit test), at 390 px the open drawer is closed by Crew and the picker is the element at its own centre, and on the phones the long-title step of item 5 asserts Mobile's header (the two no-selection rows read `Yeo` and the two long-title rows read the 40-character title, each with the label and FULL HXI on one line, the label wider than 0 px, on top of the heights and widths item 5 lists); **S4** (c1440 only) an id holding `compact` opens the full App on a desktop, with a Copy link; **S5** (the Compact projects) `#compact&view=crew&agent=desktop-scout` stays Compact. 16 runs pass and 9 are skipped by design (S1 on the three fine-pointer projects, S4 on four projects, S5 on the two touch projects). Beyond what section 9 names, S2 asserts that the address is not written (it pins S3b-D9) and S3 that `activeProfileThreadId` stays null; the spec also attaches what it measured (the route facts, the threads header's boxes, Mobile's header rows) as report-only annotations.
8. **Mutation (section 14): the campaign of record.** The rows ran in four groups on scratch exports of this slice's tree, each row one or more exact-string edits of one export file; the baseline of each command ran first, and the edited file was compared with its blob after every row (0 restore failures and 0 inconclusive rows in any group). Every file a row edits and every test file the Vitest rows run is byte-identical in the M4a commit (tree `3b0dfa92c49cac60352962481321bd13156eeb26`) and in the first form of the spec that was reviewed (tree `a38b65e7e580e4c7b4b7f83b30c8fc5b051b7f6d`); the browser spec is the only difference, by the assertions the review added, so the browser rows were run on both forms.
   - **Vitest, 87 rows, one worker: 83 killed, 4 survive.** The five baselines passed first (59, 43, 14, 25 and 73 tests). The rows are M1's 19 (the entry route, the parsed room-link reader, the destinations and the presenter), M2's 30 (the presenter's epoch and deferred links, the modal's live flag, the list's channel and Compact's readers) and M3's 38 (Mobile's selection, label and readers, and the delete rule). 71 of the 72 killed rows that name cases fail every case they name (the 72nd names a range, 6.10-2 to 6.10-11; four cases fail, two of them inside that range); the other 11 name a case loosely or none, and are killed by the sidebar's and the other files' cases.
   - **The four survivors, all known:** the list appending an announced room at the end instead of the front (`m2-d9`: the render sorts by `last_active_at`, so only exact ties show it; S3b-F9) and the list not de-duplicating the added row (`m2-c4`, a defensive `prev.some`; S3b-F8); Mobile's label not using its own `liveSelection` (`m3-n34c`: a deleted selection's label falls to `Yeo` through the title miss and the fallback) and `syncRef` not cleared in the claim effect's cleanup (`m3-n47`: equivalent today, because the only route that changes the selection while the chat view is unmounted also sets the view to chat) (S3b-F13).
   - **Mobile's header rule, 7 rows in jsdom:** each of the seven values removed (`minWidth`, `overflow`, `textOverflow`, `whiteSpace`, the `title`, and `flexShrink` on the toggle and on FULL HXI) fails case 6.10-19. **In Chromium, 6 of them against the whole spec** (on the first form and again on the final one, with the same outcomes): `overflow` is killed at both phone projects ("the label clips what overflows it"), `textOverflow` at both ("the label is cut with an ellipsis"), and `whiteSpace`, the toggle's `flexShrink` and FULL HXI's `flexShrink` at 390 px (the header keeps its height; the toggle clips nothing); `minWidth: 0` survives, as an equivalent in a browser (a scroll container's automatic minimum size is already 0).
   - **The contract's rows B1 to B4 in Chromium** (on the first form and again on the final one, with the same outcomes): B1 (substring routing restored) is killed by S4 at 1440 px; B3 (readers not installed) by S2 at both phone projects; B4 (`select` replaced by `navigate`) by S2, S3 and S5 at every project; **B2 as worded survives**, as the contract allows (the row was run in a stronger form than the contract words it: THREADS loses `minWidth`, `overflow`, `textOverflow` and `whiteSpace`, not only `minWidth`, and CREW gains a glyph): the 239 px header still holds the toggle (22 px), THREADS (66 px), NEW (56 px) and CREW (57 px), the last ending at x = 229. A second variant, 90 px of horizontal padding on the header's CREW button instead of 8, makes it 182 px wide from x = 106, so it protrudes past the 240 px threads list; S3's inside-the-box check kills it at 768 and 1440 px and at the 768 px phone.
   - **The five rows the review of the spec asked for** (t1: the group request without its title; t2: the title `Alpha Beta`; h1: Mobile's header label always `Yeo`; h2: FULL HXI 40 px wide, so it wraps in every state; h3: the label box 0 px wide), run against the first form of the spec and against the final one: the first form missed t1, t2 and h2 completely, caught h1 only at the 390 px phone (its "really cut" check) and h3 only at the 768 px phone (its "fits" check); the final spec kills all five: t1 and t2 at every project by the title check, and h1, h2 and h3 at both phone projects by the label-text, FULL HXI line-count and label-width assertions the review added (0 restore failures in either run).
   - **The files and the rows to rerun if one differs** (the blob and SHA-256 columns are prefixes, 12 and 16 hex digits: compare by prefix; the SHA-256 is of `git cat-file blob`; the row ids are those of the harness specs: `m1-`, `m2-` and `m3-` rows are the Vitest rows, `j-` and `b-` the header rows, `B1` to `B4` the contract's browser rows, `t1`, `t2` and `h1` to `h3` the review's rows; paths are under `ui/src/`):

| File | Blob (first 12) | SHA-256 (first 16) | Rows (rerun them if the file differs) |
|---|---|---|---|
| `CompactApp.tsx` | `9b6562c57420` | `e2315bab339eada4` | m2-31, m2-g, m2-j, m2-f, m2-k, m2-h, m3-f2 |
| `MobileShell.tsx` | `362992aceabf` | `4fd5a1eecf60d169` | m3-n24, m3-n25, m3-n26, m3-n32, m3-n33, m3-n34, m3-n34b, m3-n34c, m3-n35, m3-n36, m3-n37, m3-n38, m3-n39, m3-n40, m3-n41, m3-n42, m3-n43, m3-n44, m3-n45, m3-n46, m3-n47, m3-n48, m3-n49, m3-d9, m3-f1, m3-f6, j-minw, j-ovf, j-te, j-nowrap, j-title, j-tshrink, j-fshrink, b-minw, b-ovf, b-te, b-nowrap, b-tshrink, b-fshrink, B3, h1, h2, h3 |
| `components/chats/ChatsPanel.tsx` | `ec5bf1ec096e` | `87e1e3c61255397d` | m2-d3, m2-d4, m2-d5, m2-d8, m2-d9, m2-c4 |
| `components/chats/NewChatModal.tsx` | `2c74208c3529` | `5d5aecb8e4f93a92` | m2-d1, m2-d2, m2-c3, m2-30, m2-r4, m2-r6, m2-d, m2-e, t1, t2 |
| `components/chats/createdThreads.ts` | `7a69fe1ead93` | `b9d01924ceaf364f` | m2-d6, m2-d7, m2-d10 |
| `components/sidebar/ThreadSidebar.tsx` | `2e98b2d890f3` | `439a01b17c53e0af` | m3-d1, m3-d2, m3-d3, m3-d4, m3-d5, m3-d6, m3-d7, m3-d8, m3-f3, m3-f4, m3-f5, B2a, B2b |
| `entryRoute.ts` | `216b4ba74f17` | `777a2257cba3562f` | m1-a, m1-b, m1-c, m1-d, B1 |
| `navigation/conversationShell.ts` | `0bae653f43bf` | `12322d7243bccbbf` | m1-l, m1-m, m1-n, m1-o, m1-p, m1-q, m1-r, m2-27, m2-28, m2-29, m2-r1, m2-r3, m2-r7, B4 |
| `navigation/destinations.ts` | `1b8e17c15d5b` | `8942b1cb6f934f8b` | m1-g, m1-h, m1-i, m1-j, m1-k |
| `navigation/roomUrl.ts` | `6cacc79fdbcb` | `dcd645b6d903c7b8` | m1-e, m1-f, m1-s, m2-r2 |
9. **Real-browser evidence** (Chromium through the capped runner, one worker; the dated runs are in the issue's progress comments): the slice's own spec passed 16 and skipped 9 by design (c390 3 and 2, c768 3 and 2, c1440 4 and 1, padd390 3 and 2, padd768 3 and 2), about 31 to 34 s a run, in every clean run on each form of the spec, the final committed bytes included (blob `0e8c095a`, the baseline of each group of the review's mutation runs). The M4b Builder then ran the seven other isolated configs once each on the same tree (2026-12-06, 04:06 to 04:22Z; the spec it ran was the first form, which none of them collects): `ad1308s2c` 11 passed and 5 skipped, `ad1308s2b` 18 passed, `ad1308s2` 18 passed, `ad1308` 15 passed, `ad1202` 30 passed, `ad1207` 4 passed, and `issue1369` 70 passed and 1 failed. The failure is `[desktop] conversation-viewport.spec.ts:72`, at its assertion on line 387: the list of denied calls holds two extra entries, `GET /api/hearing/state` and `GET /api/lessons/status`; it is #2034's F35a, and it failed the same way when rerun alone. The 70 that passed include the 4 `MobileShell` mounted-host matrix tests (declared at line 459), the 32 group-task matrix tests (line 980; pin 6 of 5.5, `conversation-viewport.spec.ts:1140`, lies inside this matrix) and the 24 DM matrix tests (line 1398). `npm run build` exited 0 in 49.5 s (`tsc -b` and `vite build`, 2741 modules; `ui/dist` 55.6 MB; the `MobileShell` chunk 8.71 kB); its warnings (an onnxruntime `eval`, a mixed dynamic and static import of `artifactApi.ts`, chunks over 500 kB) name no file this slice changed. Measured: a coarse pointer at 390 and 768 px mounts Mobile, and at 769 px the full App; at 768 and 1440 px the threads header is 239 px wide and holds the collapse toggle (22 px), THREADS (78 px), New chat (56 px) and Crew (45 px, ending at x = 229); at 390 px the rail is 55 px wide, with New chat 28 px and Crew 26 px; Mobile's header is 39 px. Not run: Safari, Firefox, a real phone (only Playwright's touch emulation), a screen reader and the tray app.
10. **Follow-ups (section 22), as recorded by the build.** To be filed on #2034 after the merge (the S3b labels are the build's own; the F numbers are assigned when they are filed, and F88 to F91 are filed with them); S3b-F3 is superseded (item 4) and S3b-F12 and S3b-F13 are records of reviews, not findings:
   - **S3b-F1** `presentInConversationShell` checks the abort signal before its store writes, but `setChatThread` notifies subscribers synchronously, so a subscriber that cancels during that write does not stop the remaining writes (injected-only: no production subscriber does). **S3b-F2** the full App's Conversations list is a `useState` snapshot, so a thread hydrated while it is open appears only through the channel of item 3 (the general liveness is its own design; pre-existing). **S3b-F4** `NewChatModal`'s Start has no in-flight guard, so a second press while a group creation is pending creates a second group (pre-existing; the repair of item 2 makes it more visible). **S3b-F5** an announce that arrives between an open's `listThreads` call and its resolution can be overwritten by the fetched list (accepted; the room returns on the next open). **S3b-F6** a stale comment at `ChatsPanel.tsx` says task rooms are excluded from the list (`isCollabRoom()` admits them; runtime is right). **S3b-F7** the shipped app is not under StrictMode (note).
   - Test gaps and equivalents, none a production defect: **S3b-F8** no case pins the subscriber's `prev.some` dedupe; **S3b-F9** the snapshot's order decides only exact `last_active_at` ties, so a subscriber that appends instead of prepending is an equivalent mutant; **S3b-F10** case 6.8-8 registers real subscribers and releases them only after its assertions; **S3b-F15** the sidebar's `onThreadDeleted` assertions do not pin that it runs after the cleanup write; **S3b-F16** 6.10-18's final assertions cannot tell no selection from a hidden deleted selection; **S3b-F17** (size) the Compact file's one-caller `deleteThroughSidebar` helper.
   - **S3b-F11** `hydrateChatThreads` replaces the whole `chatThreads` map with the 100 most recent threads, and the sidebar's mount runs it (Mobile remounts the sidebar on every mesh-to-chat switch), so a thread the presenter just created, or an old one outside the 100, can drop out of the map: Mobile then shows Yeo until it returns, and Compact (unchanged since AD-792) would mount Yeo on that thread id. Not measured; pre-existing and easier to reach with crew links.
   - **S3b-F14** the project cascade delete leaves `threadIdByAgent`, `activeProfileThreadId` and `activeThreadId` naming the deleted threads and cancels no presentation, so a home DM moved into a project and deleted with it leaves Compact and Mobile mounted on it (pre-existing; outside the single-delete scope).
   - The contract's own rows: **F88** the tray app cannot receive a crew link, **F89** Compact's title bar names Yeo for every conversation, **F90** a phone in landscape or a wider tablet opens the full HXI, **F91** a horizontal swipe over Mobile's threads list switches to the mesh. The build adds **S3b-F18** (Mobile's `HEADER_H = 34` is 5 px below the measured 39 px header, so the mesh viewport is sized 5 px taller than the space under the header; older than 3b; whether the mesh body overflows the window was not measured) and **S3b-F19** (the default `playwright.config.ts` also collects `ad1308s3b-shells.spec.ts`, whose isolation helper rejects the default `localhost` base URL: the same pre-existing property as 3a's S3a-R14, fixed once by a central `testIgnore`).
11. **Trackers (section 17) and the merge with 3a.** `DECISIONS.md` carries a standalone, newest-first entry for slice 3b, in the style of 3a's: S3b-D1, D3 to D6 and the decisions made during the build (items 1 to 5), each marked as decided by the Architect. `PROGRESS.md` has the entry section 17 drafts with the final facts. On #2034 the merge closes F15, F60, F61 and F79 and records F59 closed without a change (S3-D6). `roadmap.md` is unchanged. The ledger is regenerated and `scripts/gen_ad_ledger.py --check` passes. The code of the two slices was rehearsed together at the end of M4 (`git merge-tree` of 3a's `82ea587e` and 3b's `75740d6e`, base `fe0e4ee4`): clean; the only paths both touch are `prompts/ad-1308-s3-plan-shells-layout-and-rooms.md` and `ui/src/components/chats/ChatsPanel.tsx`. Both slices put their tracker entries at the top of `DECISIONS.md`, `PROGRESS.md` and the ledger pair, so the batch merge resolves those four files together.
12. **What the review rounds changed.** M1: 2 rounds (round 1 NOT READY; round 2 READY; one injected-only finding filed as S3b-F1). M2: 4 rounds (rounds 1 to 3 NOT READY on items 1 to 3; round 4 READY; the Architect decided the cancelled-creation and boot-link orderings, the list's notice and the channel). M3: 3 rounds (rounds 1 and 2 NOT READY on the deleted-selection rule and the late-read race; round 3 READY; the Architect decided the rule, the delete site and the late-read race). M4a: 2 rounds (round 1 NOT READY on three gaps in the browser spec, each a premise the spec measured or implied and did not assert: the room request's title, the header's label text, line counts and width, and a comment that claimed keyboard reachability where the spec focuses the control and presses Enter; round 2 READY on the delta). Size findings filed: M3 one (S3b-F17); the others none.
