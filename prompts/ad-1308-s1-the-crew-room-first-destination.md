# AD-1308 slice 1: the crew room as the first semantic destination

**One line.** Add one destination contract (`DestinationRef`, `openDestination`) that opens a crew room by identity through the existing store initializers. Route every production opener through it: both orb paths, the roster, New chat, Chats, the Work Board and the Bridge notification card. Add crew destinations to the command palette and a `#view=crew&agent=<id>` deep link. Give the room AD-1202's focus lifecycle: focus moves in on open and returns to the opener on close.

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-03 — the M3 review corrections: the empty-canvas premise (F53), the risk, 6.7-4 and mutation rows 4, 22 and 23, and the M4 findings (section 7 orb coverage, section 9 roster title and fixtures).

| | |
|---|---|
| Issue | #1363 (AD-1308), program #1360 (AD-1307). The PR says `Refs #1363.` and closes nothing (slices 2 and 3 remain). |
| Status | **Blocked until AD-1202 slice 1a merges** (`prompts/ad-1202-s1a-hxi-primitives-and-bridge-shell.md`). Then ready to build on a branch from the merge commit or later. Milestone M0 (section 13) is a drift check that fails closed. |
| Verified against | `origin/main` = `HEAD` = `b4e3e196db78e53abbb07233a68c34218100e87e` (2026-12-02). Every anchor of the 2026-11-28 outline (`prompts/_hxi_verify_answer.md`, section "AD-1308 slice 1") was re-run at this SHA: drift table in section 25. |
| Numbering | No new number. AD ceiling **AD-1419** (`scripts/ad_ceiling.py`, from GitHub issue titles, 1655 issues not truncated; next free AD-1420). AD-1308 exists. No BF is filed by this slice. |
| Depends on | AD-1202 slice 1a, as delivered: `ui/src/components/ui/overlay.ts` (`useOverlayLifecycle`), `ui/src/components/ui/tokens.ts` (`z.room`), and the focus-ring CSS mounted globally by `BridgePanel` (1a sections 4.2, 4.7, 16). The React, jsdom and Playwright versions are those 1a pins. |
| Estimated tests | **57 new Vitest cases** in 6 new files, plus 6 additions to one existing file (`paletteCommands.test.ts`). **0 changed assertions** in existing tests. **1 new isolated Playwright spec**: 5 tests x 3 viewports. |
| Scope | UI only. No backend contract, no new dependency, no new store or store field, no CSS file, no `localStorage` key. |

---

## 0. The slice (quotable for the PR and the issue)

> AD-1308 slice 1 makes the crew room the HXI's first semantic destination. A destination is an identity (`{kind: 'crew', agentId}` or `{kind: 'room', hostId, threadId}`), never a coordinate. One function, `openDestination`, opens it through the existing store initializers (`openAgentProfile`, `openGroupChatThread`).
>
> Every production path that opens a crew room now goes through it: the instanced orb and the VRM orb, the crew roster, New chat, Chats, the Work Board's "Open conversation" and the Bridge notification card (its final call only). A guard test fails on any new direct call. Two entry points are new: crew members in the command palette (`>` plus a callsign), and the deep link `#view=crew&agent=<id>`. The deep link waits for the roster and does nothing for an unknown agent.
>
> The room gets AD-1202's overlay lifecycle. Opening moves focus into the room: to the message box, or to the room's name when there is no chat. Closing returns focus to the control that opened it, unless the Captain has already moved focus elsewhere.
>
> Not in slice 1:
> - the shared host (closing or stacking other panels, the Bridge included) and Escape to close;
> - the People / Conversations navigation and the top-band overlaps;
> - versioned presentation state;
> - the compact and mobile shells.

---

## 1. Problem (anchors read at `b4e3e196`)

1. **Three initializers, eight call sites, no shared path.** A crew room (`components/profile/AgentProfilePanel.tsx`) opens from eight calls in seven files, each calling a store action directly:
   - instanced orb: `components/CognitiveCanvas.tsx:42`;
   - VRM orb: `canvas/agents.tsx:425,436`;
   - roster: `components/CrewRosterPanel.tsx:49,206`;
   - New chat: `components/chats/NewChatModal.tsx:49` (one agent) and `:65` (a group);
   - Chats: `components/chats/ChatsPanel.tsx:378`;
   - Work Board: `components/work/WorkBoard.tsx:864`;
   - Bridge notification card: `components/bridge/BridgeNotifications.tsx:194`.

   The actions are `openAgentProfile` (`store/useStore.ts:1906-1913`) and `openGroupChatThread` (`:1917-1922`). Nothing names the destination, and nothing checks that the agent exists. An unknown id leaves `activeProfileAgent` set while the panel renders nothing (`AgentProfilePanel.tsx:366`).
2. **The palette and deep links cannot reach a crew member.** Palette entries come only from Bridge station actions (`components/bridge/paletteCommands.ts:18-35`; built at `IntentSurface.tsx:137-144`). The `#view=` targets are `work, system, agents, wardroom, skills, settings` (`deepLinkView.ts:26-36`). `agents` opens the roster, not a room. The hash is read once at boot (`App.tsx:92-94`).
3. **The room has no open/close focus lifecycle.**
   - Opening from a keyboard control leaves focus on that control. The room's own composer effect only takes focus from `body` (`ProfileChatTab.tsx:1587-1592`).
   - Closing with "Close profile" (`AgentProfilePanel.tsx:683-694`) removes the focused element, so focus falls to `body`.
   - The room has no heading element and no landmark: the title is a `<span>` (`:446-453`), and the root `div` has no `role` (`:398-419`).
4. **The room is not unmounted when closed.** `AgentProfilePanel` stays mounted in `App.tsx:121` and returns `null` (`:366`). Its local `activeTab` state (`:106`) therefore survives a close. Reopening shows the last tab, Lessons included (`:33`, `:385-395`). Slice 1 keeps this behaviour (decision S1-D1).

---

## 2. Solution

The smallest design that settles slice 1:

- **`ui/src/navigation/destinations.ts`**, pure and dependency-injected, following the pattern of `deepLinkView.ts:13-23`. It holds:
  - `DestinationRef` and `openDestination`;
  - `crewRefForInstance`, which resolves an instanced orb's index to an identity;
  - `parseCrewDeepLink` and `applyCrewDeepLink`, the deep link that waits for the roster.

  The store is a type-only import.
- **`ui/src/navigation/navigate.ts`**: one line that binds the real store, so call sites do not repeat the dependencies.
- **`buildCrewPaletteCommands`** in `paletteCommands.ts`, a sibling of `buildPaletteCommands`. Its entries come after the station commands, so existing indices do not move.
- **The room lifecycle.** `AgentProfilePanel` calls 1a's `useOverlayLifecycle`, with:
  - initial focus on the composer, else on a new `<h2>` room heading;
  - no fallback target;
  - `closeOnEscape: false`.

  The root becomes `role="region"`, labelled by the heading. `ProfileChatTab` gains an optional `composerInputRef` prop, so the panel can target the message box.
- **Eight call-site migrations** (section 5.3), each keeping its order relative to the code around it.
- **A single-entry guard test**, which fails on any direct use of the two actions outside the store and `destinations.ts`.

Heavier designs rejected:

| Rejected | What it would add | Why slice 1 does not need it |
|---|---|---|
| A navigation store slice (current destination, history, tab) | New state, persistence questions | The issue forbids a new store ("do not create a new state store", #1363). The existing initializers already hold the state. A tab-carrying reference needs a store field: slice 2 (S1-D1). |
| A `wardroom` destination kind (the 2026-11-28 outline had it) | A third kind | No slice-1 consumer needs it. 1a already routes Communications Expand through `openWardRoom()` (1a section 5). Adding the kind would touch 1a's just-built `stations.tsx` and `deepLinkView.ts` for no change in behaviour. Slice 2 adds it when the Ward Room joins the host. |
| A shared host that closes the Bridge and other panels on navigation | Mutual exclusion, z-order ownership | That is slice 2 (#1363 slice 2, "shared host lifecycle"). Slice 1 never closes or inerts the Bridge, so #1373's "open the room, then close the Bridge" order is untouched (1a section 8). |
| Adding `crew` to `VIEW_TARGETS` in `deepLinkView.ts` | A changed drift guard (`deepLinkView.test.ts:110-120`) and a reader that must wait for the roster | The crew link needs the roster, which `deepLinkView` does not wait for. A separate reader keeps the six legacy targets byte-identical. `#view=crew` already parses to `null` there, so the legacy reader ignores it. |
| A `hashchange` listener | Live URL routing and back-button semantics | The existing reader is boot-only, and slice 2 owns URL sync. |
| Escape closes the room | — | Three Escape handlers inside the room are document-level listeners (`ProfileChatTab.tsx:683,704`, `CallMenu.tsx:76`). React's root listener runs before them, so the room would close when the Captain means to close a menu. Follow-up F18. |
| Converting the room's chrome and the Lessons controls to 1a primitives | About 20 controls and their pins | That is control migration, not navigation (F17, F13). Slice 1 adds no control. |

---

## 3. Decisions (the orchestrator records them on #1363 as "decided by the Architect")

| # | Decision | Reason |
|---|---|---|
| S1-D1 | **`DestinationRef` = `{kind: 'crew'; agentId: string}` \| `{kind: 'room'; hostId: string; threadId: string}`. No tab field in slice 1.** The Lessons tab is reached only through the crew room. | The tab is component-local state (`AgentProfilePanel.tsx:106`). Carrying it needs a store field, which slice 1 does not add. The Lessons tab's visibility is also asynchronous: it depends on `useLessonsStore` loading (`:359-364`), the agent's listing (`:385-386`) and `isCrew` from the profile read. A tab reference would therefore need pending-intent semantics. Slice 2 adds `tab?` together with the host and the persisted presentation state. Today's behaviour stays: a reopened room shows its last tab, or Profile when that tab is not visible (`:395`). |
| S1-D2 | **A `crew` reference opens only an agent present in `useStore.agents`, and returns `'unknown_agent'` otherwise. A `room` reference opens as given.** | For an unknown id, the store today holds a phantom `activeProfileAgent` behind an empty render (`:366`). Refusing it changes nothing visible and makes "unknown agent is a no-op" one rule for the palette, the deep link and the roster. Every `room` caller already resolved its host from a live thread: `hostAgentId` at `ChatsPanel.tsx:373` and `BridgeNotifications.tsx:176`, the created thread at `NewChatModal.tsx:58-65`, the item's conversation at `WorkBoard.tsx:864`. `openGroupChatThread` has never validated, so adding a check would change behaviour for no reported defect. |
| S1-D3 | **Deep link `#view=crew&agent=<id>`** (also with `#desktop&` in front; `view` is case-insensitive, the id is exact). The outcome depends on the id: | The hash is applied at boot, before the WebSocket snapshot has filled `agents`, so an immediate check would always refuse. Waiting for the first non-empty map is bounded: one subscription, ended by the decision or by App's cleanup. |
| | - An unknown agent: nothing opens, once the first non-empty roster arrives. | |
| | - A known agent with no thread yet: the room opens, and its 1:1 resolves as an orb click does (`profileThreadResolution.ts`; the server's `get_or_create_default_for_agent`, `NewChatModal.tsx:10-11`). | |
| | - A known agent whose profile read fails: the room opens and shows its existing status line (`AgentProfilePanel.tsx:735-745`). The link never invents a state. | |
| | - A malformed id (empty, padded, a control character, over 128 characters, the same bound as `useStore.ts:2260-2262`): ignored. | |
| | - No snapshot ever arrives: nothing opens. | |
| S1-D4 | **The palette lists every crew member** (`isCrew` and a callsign), not only those with an open room. Entries are sorted by callsign and deduplicated by callsign; the first in (callsign, id) order wins. Each has id `crew-room:<agentId>`, station `Crew`, label = callsign, and they come after every station command. | This is "direct access to the crew" (#1360). "Open rooms" is the Conversations destination (slice 2). The deduplication rule is the @-picker's (`IntentSurface.tsx:613-626`), so the two crew lists agree. Appending after the stations keeps today's indices: `IntentSurface.commandPalette.test.tsx:101-105` relies on index 1 of `>personnel`. |
| S1-D5 | **No persisted presentation state in slice 1.** No key is added, renamed or versioned. `hxi_profile_panel_size` (`AgentProfilePanel.tsx:128-141`) is untouched. | Versioning comes with the first layout key that slice 2 migrates (verification B4 and risk 4). Slice 1 owns no layout. |
| S1-D6 | **The room uses `useOverlayLifecycle`** with: | 1a section 4.7 and section 16. |
| | - `initialFocusRef`: the composer input when it is mounted and enabled, else the room heading; | This keeps today's result for an orb click: the composer focused by `ProfileChatTab.tsx:1588-1592`, which then finds focus already there and does nothing. A keyboard opener now hands focus to the room as well (WCAG 2.4.3). Moving focus to the destination's heading after a soft navigation is the reception the 2019 Gatsby and Fable user testing found best, and GitHub's Primer guidance recommends it. |
| | - no `fallbackFocus`; | An orb click has no focusable opener. Slice 2's host owns a return anchor (F19). |
| | - `closeOnEscape: false`. | F18. |
| S1-D7 | **The room heading becomes `<h2 tabIndex={-1}>`**, in both the crew and the group branch, with the same text, `margin: 0` and the existing font size and weight. `data-testid="group-surface-title"` stays. The root gets `role="region"` and `aria-labelledby`. The root's `zIndex` reads `z.room` (27, unchanged). | A focus target for non-chat tabs and a named landmark. It mirrors 1a D10. No test queries the title's tag or an unnamed region near the panel (absence 8). |
| S1-D8 | **Slice 1 never closes, inerts or reorders another surface.** The Bridge stays open when a room opens from it. | Mutual exclusion is slice 2. #1373's cancellation (`BridgeNotifications.tsx:99-162`) is therefore unaffected: the room opens after the observer has disconnected (`:161-162`). |
| S1-D9 | **Lessons work (1a follow-ups):** | |
| | - F13 (Lessons controls under 24 px): **slice 2**, with the room chrome (F17). | Slice 1 adds no control. |
| | - F6 (the hand-rolled `alertdialog`, `LessonRecordings.tsx:286-290,350`): **the AD-1202 Dialog slice**. | It is compatible with the room as is: its `stopPropagation` (`:288`) already keeps a future room Escape from closing both. |
| | - F12 (the hearing block over the Bridge): **slice 2**, with the new F16. | |
| | **None is in slice 1.** Slice 1 must keep the Lessons tab reachable and its suite green (section 6.5). | |
| S1-D10 | **Dependency injection as `deepLinkView`.** `destinations.ts` takes `{store}`; `navigate.ts` binds `useStore`. | Pure tests with recording fakes (the BF-287 discipline, `deepLinkView.test.ts:1-8`). The store is read at call time, so tests that replace an action with `useStore.setState({openX: spy})` still see their spy. |
| S1-D11 | **The orb's index-to-identity step is a pure function**, `crewRefForInstance(agents, instanceId)`. `AgentRaycastLayer` becomes a named export so jsdom can drive it. | A reference is an identity, never a coordinate. The index is resolved once, at the canvas edge, and is tested. |

Nothing here needs the Captain. Every decision is presentation, navigation or accessibility inside the #1360 direction. None weakens a control or touches an authority, and none reverses a recorded Captain decision.

---

## 4. Contracts

### 4.1 `ui/src/navigation/destinations.ts` (new)

```ts
type StoreHook = typeof import('../store/useStore').useStore;   // type-only, as deepLinkView.ts:16
import type { Agent } from '../store/types';

export type DestinationRef =
  | { kind: 'crew'; agentId: string }
  | { kind: 'room'; hostId: string; threadId: string };

export type DestinationOutcome = 'opened' | 'unknown_agent';

export interface DestinationDeps { store: StoreHook }

export function openDestination(ref: DestinationRef, deps: DestinationDeps): DestinationOutcome;
export function crewRefForInstance(agents: readonly Agent[], instanceId: number | undefined): DestinationRef | null;
export function parseCrewDeepLink(hash: string): DestinationRef | null;
export function applyCrewDeepLink(hash: string, deps: DestinationDeps): () => void;
```

| Function | Behaviour |
|---|---|
| `openDestination` | Reads `deps.store.getState()` once. `crew`: if `agents.has(agentId)` is false, return `'unknown_agent'` and call nothing; otherwise call `openAgentProfile(agentId)` and return `'opened'`. `room`: call `openGroupChatThread(hostId, threadId)` and return `'opened'`. An exhaustive `switch` with a `never` check. It calls no other action and sets no state itself. |
| `crewRefForInstance` | Returns `{kind: 'crew', agentId: agents[instanceId].id}` when `instanceId` is an integer with `0 <= instanceId < agents.length`, else `null`. It is the same rule as `CognitiveCanvas.tsx:40` today, plus integer and non-negative. |
| `parseCrewDeepLink` | Strips one leading `#` and reads `URLSearchParams`. Returns `null` unless `view` (lowercased) is `crew`, and unless `agent` is non-empty, at most 128 characters, equal to its own `trim()` and free of `[\u0000-\u001f\u007f]`. |
| `applyCrewDeepLink` | Parse, then decide: |
| | - Parsing gives `null`: return a no-op and do not subscribe. |
| | - `getState().agents.size > 0` now: `openDestination` once, and return a no-op. |
| | - Otherwise: subscribe. On the first notification whose `agents.size > 0`, unsubscribe and schedule `openDestination` with `queueMicrotask`, so the snapshot handler that filled the map (`useStore.ts:3301-3322`) finishes before another action writes. The microtask does nothing if the returned cleanup ran first. The returned cleanup unsubscribes if no decision was made. |
| | It never opens twice, and never opens after the first non-empty roster. |

Comment the file's head like `deepLinkView.ts:1-11`: the module is pure and dependency-injected, and a reference is an identity, never a coordinate.

### 4.2 `ui/src/navigation/navigate.ts` (new)

```ts
import { useStore } from '../store/useStore';
import { openDestination, type DestinationOutcome, type DestinationRef } from './destinations';

/** The production binding of openDestination (AD-1308 S1). Call sites use this; tests may use openDestination with fakes. */
export function navigate(ref: DestinationRef): DestinationOutcome {
  return openDestination(ref, { store: useStore });
}
```

### 4.3 `buildCrewPaletteCommands` (added to `ui/src/components/bridge/paletteCommands.ts`)

```ts
import type { Agent } from '../../store/types';
import type { DestinationRef } from '../../navigation/destinations';

export function buildCrewPaletteCommands(
  agents: Iterable<Agent>,
  open: (ref: DestinationRef) => unknown,
): PaletteCommand[];
```

- Filter `a.isCrew && a.callsign`, sort by `(callsign, id)` with `localeCompare`, then keep the first per callsign.
- Map each to `{ id: \`crew-room:${a.id}\`, label: a.callsign, station: 'Crew', run: () => { open({ kind: 'crew', agentId: a.id }); } }`.
- Pure: no store import.

### 4.4 `ProfileChatTab` prop (added)

The `Props` interface (`ProfileChatTab.tsx:103-106`) gains:

```ts
  /** AD-1308 S1: the message input, so that the crew room can move focus into it when it opens. */
  composerInputRef?: RefObject<HTMLInputElement | null>;
```

`:446` becomes `const ownTextInputRef = useRef<HTMLInputElement>(null);` followed by `const textInputRef = composerInputRef ?? ownTextInputRef;`. Every later use of `textInputRef` (`:1590`, `:1603`, `:2759`) is unchanged. `CompactApp` and `MobileShell` pass nothing, so they behave as before.

### 4.5 What slice 1 consumes from 1a (M0 checks each, fail closed)

| 1a anchor | Exact form slice 1 relies on |
|---|---|
| `ui/src/components/ui/overlay.ts` | `export function useOverlayLifecycle(options: OverlayLifecycleOptions): OverlayLifecycle`, with `OverlayLifecycleOptions` holding `open`, `onClose`, `containerRef`, `initialFocusRef?`, `fallbackFocus?` and `closeOnEscape?`, and `OverlayLifecycle` = `{ onKeyDown }` (1a section 4.7) |
| Its behaviour | Implemented in one `useLayoutEffect` keyed on `open`. Open: capture the opener (not `body`, not inside the container), then focus the initial target with `preventScroll`. Closed: return focus to the opener only when `document.activeElement` is inside the container, or is `body` or `null`, and the opener is connected and not inside `[inert]`. 1a tests 6.6-1, 6.6-2, 6.6-4, 6.6-5, 6.6-8 and 6.6-10 exist and pass. |
| `ui/src/components/ui/tokens.ts` | `export const z` with `room: 27` |
| Focus ring | `components/ui/FocusRingStyle.tsx` exists, `BridgePanel` still mounts it (1a section 4.2), and the CSS selector is `[data-hxi-focus]` |
| 1a's isolated spec port | `5193` (so slice 1 uses `5195`) |

**Correction to 1a section 16.** It says "the crew room unmounts on close". It does not: `AgentProfilePanel` stays mounted and renders `null` (`AgentProfilePanel.tsx:366`; `App.tsx:121`). Slice 1 relies on 1a's **becomes closed** row (the focused element is removed, so `activeElement` is `body`), not on **unmount while open**. The outcome is the same.

---

## 5. Implementation sections

Each section builds on its own. The milestone that owns it is in section 13.

### Section 1 (M1): the destination core

New files: `ui/src/navigation/destinations.ts` and `ui/src/navigation/navigate.ts`, exactly as in 4.1 and 4.2. Add `buildCrewPaletteCommands` to `components/bridge/paletteCommands.ts` (4.3), below `buildPaletteCommands`. `matchPaletteCommands` is unchanged.

### Section 2 (M2): the room lifecycle (`AgentProfilePanel.tsx`, `ProfileChatTab.tsx`)

`ProfileChatTab.tsx`: the prop and the ref choice in 4.4. No other line changes.

`AgentProfilePanel.tsx`:

1. Imports. Add `useId` to the React import (`:1`). Add:

   ```ts
   import { useOverlayLifecycle } from '../ui/overlay';
   import { z } from '../ui/tokens';
   ```

2. **Above** `if (!agentId || !agent) return null;` (`:366`), every hook must still run on every render. Add the following, **in this order**: the target-choosing layout effect must be declared before the `useOverlayLifecycle` call, because effects in one component run in declaration order and the lifecycle reads the target in its own layout effect.

   ```ts
   // AD-1308 S1: the crew room's open/close focus lifecycle (AD-1202 1a overlay hook).
   const roomRef = useRef<HTMLDivElement | null>(null);
   const roomHeadingRef = useRef<HTMLHeadingElement | null>(null);
   const roomHeadingId = useId();
   const composerInputRef = useRef<HTMLInputElement | null>(null);
   const roomFocusTargetRef = useRef<HTMLElement | null>(null);
   useLayoutEffect(() => {
     const composer = composerInputRef.current;
     roomFocusTargetRef.current = composer && composer.isConnected && !composer.disabled
       ? composer : roomHeadingRef.current;
   });
   const roomLifecycle = useOverlayLifecycle({
     open: Boolean(agentId && agent),
     onClose: () => useStore.getState().closeAgentProfile(),
     containerRef: roomRef,
     initialFocusRef: roomFocusTargetRef,
     closeOnEscape: false,   // S1-D6 / F18: in-room menus close on document-level Escape listeners
   });
   ```

   `agent` is computed at `:186`. Place this block after `:364` (the lessons load effect) and before `:366`.
3. Root `div` (`:398-419`):
   - add `ref={roomRef}`, `role="region"`, `aria-labelledby={roomHeadingId}` and `onKeyDown={roomLifecycle.onKeyDown}`;
   - `zIndex: 27` becomes `zIndex: z.room`.

   No other style key changes.
4. Heading (`:442-460`). Each `<span>` that carries the name becomes an `<h2>` with:
   - `ref={roomHeadingRef}`, `id={roomHeadingId}` and `tabIndex={-1}`;
   - `data-hxi-focus=""`, so the 1a ring shows on keyboard focus;
   - `style={{ margin: 0, fontWeight: 600, fontSize: 14 }}`.

   The group branch keeps `data-testid="group-surface-title"`. The `(displayName)` suffix `span` (`:454-458`) stays a `span`, outside the `h2`, so the accessible name is the callsign alone. (The crew branch renders `{displayName}` inside the `h2`.)
5. `ProfileChatTab` element (`:756`): add `composerInputRef={composerInputRef}`. Keep the element free of any `>` character inside its props: `AgentProfilePanel.ad1074a.test.tsx:14` matches `<ProfileChatTab[^>]*\/>`.

### Section 3 (M3): migrations, palette, deep link, guard

Each migration replaces the direct action with `navigate(...)` (`import { navigate } from '<relative>/navigation/navigate'`) and deletes the now-unused selector. The pinning tests are listed in 5.3.

```text
// CognitiveCanvas.tsx — export the layer and resolve identity at the edge
SEARCH
// Raycaster helper — resolve instanceId to agent (Fix 10)
function AgentRaycastLayer() {
REPLACE
// Raycaster helper — resolve instanceId to agent (Fix 10). Exported for the AD-1308 S1 path test.
export function AgentRaycastLayer() {

SEARCH
  const handleClick = useCallback((e: ThreeEvent<MouseEvent>) => {
    if (e.instanceId !== undefined && e.instanceId < agentListRef.current.length) {
      const agent = agentListRef.current[e.instanceId];
      useStore.getState().openAgentProfile(agent.id);
    } else {
REPLACE
  const handleClick = useCallback((e: ThreeEvent<MouseEvent>) => {
    // AD-1308 S1: the instance index becomes an identity here, once; the destination never sees an index.
    const ref = crewRefForInstance(agentListRef.current, e.instanceId);
    if (ref) {
      navigate(ref);
    } else {
```

The handler's empty-space branch (`:43-49`, `closeAgentProfile` when a profile is open) is unchanged. The real canvas never delivers an empty-space click to it: `@react-three/fiber` 9.5.0 reports a click that hits nothing through `Canvas.onPointerMissed` (`dist/events-5a94e5eb.esm.js:823-830`), which nothing in `ui/src` sets. So a click on empty canvas does not close the room, before or after this slice (follow-up F53 on #2034; whether it should is the Captain's decision).

```text
// canvas/agents.tsx
SEARCH
        const setHovered = useStore.getState().setHoveredAgent;
        const openProfile = useStore.getState().openAgentProfile;
        return (
REPLACE
        const setHovered = useStore.getState().setHoveredAgent;
        return (

SEARCH
            onClick={() => openProfile?.(agent.id)}
REPLACE
            onClick={() => navigate({ kind: 'crew', agentId: agent.id })}
```

```text
// CrewRosterPanel.tsx  (delete the selector at :49)
SEARCH
                onClickProfile={() => {
                  if (entry.agentId) openProfile(entry.agentId);
                }}
REPLACE
                onClickProfile={() => {
                  if (entry.agentId) navigate({ kind: 'crew', agentId: entry.agentId });
                }}
```

```text
// NewChatModal.tsx  (delete the selectors at :26 and :27-29 with their comment; update the docblock at :10-13
//                    to name `navigate({kind:'crew'})` and `navigate({kind:'room'})`)
SEARCH
    if (selected.length === 1) {
      openAgentProfile(selected[0]);
      closeChats();
REPLACE
    if (selected.length === 1) {
      navigate({ kind: 'crew', agentId: selected[0] });
      closeChats();

SEARCH
    setChatThread(thread);
    // AD-937: open the NEW group via the override so it does NOT clobber the
    // host's threadIdByAgent 1:1 slot — the original 1:1 stays reachable.
    openGroupChatThread(selected[0], thread.id);
REPLACE
    setChatThread(thread);
    // AD-937: open the NEW group via the override so it does NOT clobber the
    // host's threadIdByAgent 1:1 slot — the original 1:1 stays reachable.
    navigate({ kind: 'room', hostId: selected[0], threadId: thread.id });
```

```text
// ChatsPanel.tsx  (delete the selector at :87)
SEARCH
    setChatThread(fresh);
    openGroupChatThread(host, fresh.id);
    close();
REPLACE
    setChatThread(fresh);
    navigate({ kind: 'room', hostId: host, threadId: fresh.id });
    close();
```

```text
// WorkBoard.tsx  (delete the selector at :248)
SEARCH
                    setDetailItemId(null); setDetailOwnedView(null); setOwnershipError(''); setOwnershipActions([]);
                    openGroupChatThread(detailConversation.hostId, detailConversation.threadId);
                  }}>
REPLACE
                    setDetailItemId(null); setDetailOwnedView(null); setOwnershipError(''); setOwnershipActions([]);
                    navigate({ kind: 'room', hostId: detailConversation.hostId, threadId: detailConversation.threadId });
                  }}>
```

```text
// BridgeNotifications.tsx — the final call only; hydration (:187-192), setChatThread (:193) and the
// navigation record (:195-201) keep their order: openGroupChatThread clears notificationNavigation
// (useStore.ts:1918), so the record must still be written after it.
SEARCH
    current.setChatThread(thread);
    current.openGroupChatThread(hostId, thread.id);
    current.setNotificationNavigation({
REPLACE
    current.setChatThread(thread);
    navigate({ kind: 'room', hostId, threadId: thread.id });
    current.setNotificationNavigation({
```

**The palette** (`IntentSurface.tsx:137-144`). The memo becomes:

```ts
  const paletteCommands = useMemo<PaletteCommand[]>(() => {
    const totalUnread = Object.values(wardRoomUnread ?? {}).reduce((sum, n) => sum + n, 0);
    return [
      ...buildPaletteCommands(buildBridgeStations({
        dmChannelCount: (wardRoomDmChannels ?? []).length,
        workItemCount,
        totalUnread,
      })),
      // AD-1308 S1: crew destinations after every station command (S1-D4), so existing indices hold.
      ...buildCrewPaletteCommands(agentsMap.values(), navigate),
    ];
  }, [wardRoomDmChannels, workItemCount, wardRoomUnread, agentsMap]);
```

`agentsMap` is declared at `:84`. Import `buildCrewPaletteCommands` alongside the existing import at `:26`. Nothing else in `IntentSurface.tsx` changes. 1a edits the launcher region of this file (`:999-1022`), so re-anchor `:137-144` by grep (M0).

**The deep link** (`App.tsx`). Directly after the existing effect at `:92-94`:

```ts
  /* AD-1308 S1: `#view=crew&agent=<id>` opens that crew member's room once the roster has arrived
   * (S1-D3). The legacy `#view=` reader above ignores `crew`. The effect returns the reader's cleanup. */
  useEffect(() => applyCrewDeepLink(window.location.hash, { store: useStore }), []);
```

Import `applyCrewDeepLink` from `./navigation/destinations`. Write it exactly in this arrow form, with no `return (` text: `App.bf710.test.tsx:52-65` anchors on the first `return (` followed by a newline.

**The guard** is `ui/src/navigation/__tests__/singleEntry.guard.ad1308.test.ts` (section 6.6).

### 5.3 Migration table (each existing pin, and why it stays green)

| # | Call site (`b4e3e196`) | Becomes | Existing pin that must pass unchanged |
|---|---|---|---|
| 1 | `CognitiveCanvas.tsx:42` | `navigate(crewRefForInstance(...))` | none for the click today; new 6.4-1 and 6.4-2. `CognitiveCanvas.fleetHook.test.tsx` mocks `../canvas/agents` and must pass. |
| 2 | `canvas/agents.tsx:425,436` | `navigate({kind:'crew'})` | none (three.js); new guard case 6.6-4 |
| 3 | `CrewRosterPanel.tsx:49,206` | `navigate({kind:'crew'})` | `CrewRosterPanel.presence.test.tsx` (it renders rows and does not click); new 6.4-5 and 6.4-6 |
| 4 | `NewChatModal.tsx:49` | `navigate({kind:'crew'})` | `NewChatModal.test.tsx:96` ("1 selected -> openAgentProfile"; the agent comes from the popover, so it is in `agents`); `NewChatModal.hydrate.test.tsx` |
| 5 | `NewChatModal.tsx:65` | `navigate({kind:'room'})` | `NewChatModal.test.tsx` (2+ case), `NewChatModal.hydrate.test.tsx` |
| 6 | `ChatsPanel.tsx:378` | `navigate({kind:'room'})` | `ChatsPanel.test.tsx`, `ChatsPanel.hydrate.test.tsx`, `ChatsPanel.reopenPersist.test.tsx` |
| 7 | `WorkBoard.tsx:864` | `navigate({kind:'room'})` | `WorkStateReconciliation.issue1375.test.tsx:208-215,867-874` (they assert `activeProfileAgent` and `activeProfileThreadId`) |
| 8 | `BridgeNotifications.tsx:194` | `navigate({kind:'room'})` | `BridgeNotifications.test.tsx` (including `:111-112`, the `?raw` emoji guard), `BridgeNotifications.issue1414.test.tsx`, `BridgeNotifications.preClear.test.tsx`, `ProfileChatTab.crewSession.test.tsx:317-321,524-531` |

`?raw` pins on files this slice edits, checked line by line (absence 7). Each must pass unchanged:
- `ProfileChatTab.threadTranscript.test.tsx:30-31,539-543`, which scans `ChatsPanel.tsx` and `NewChatModal.tsx` for emoji only;
- `AgentProfilePanel.ad1074a.test.tsx:9-21`, whose ProfileChatTab element regex is handled in Section 2.5;
- `App.bf710.test.tsx:44-92,160`, whose `returnedTree` anchor is handled in Section 3;
- `BridgeNotifications.test.tsx:11,111-112`, emoji only;
- the `ProfileChatTab.tsx?raw` scans (`ProfileChatTab.ad1075`, `.a2ui`, `.ad1062`, `.voicewave`, `.audioControl`, `.threadTranscript`, `voice.balancedEnd`). No test names `textInputRef` or `composerRef` (absence 7).

---

## 6. Vitest tests (named cases)

### 6.1 `ui/src/navigation/__tests__/destinations.ad1308.test.ts` (24, pure, recording fakes as `deepLinkView.test.ts:19-36`)

The fake store is `{ getState: () => ({ agents, openAgentProfile, openGroupChatThread, openWardRoom }), subscribe(listener) }`, where `subscribe` records listeners and returns an unsubscribe that removes them. A `notify(state)` helper calls the listeners.

openDestination:
1. `crew for a known agent calls openAgentProfile once and returns opened`.
2. `crew for an unknown agent calls nothing and returns unknown_agent`.
3. `crew with an empty id returns unknown_agent`.
4. `room calls openGroupChatThread(hostId, threadId) once and returns opened`.
5. `room with a host not in agents still opens (unchanged behaviour, S1-D2)`.
6. `no destination calls openWardRoom or any other action`.

crewRefForInstance:

7. `a valid index resolves to that agent's identity`.
8. `undefined resolves to null`.
9. `an index equal to the length resolves to null`.
10. `a negative or fractional index resolves to null`.

parseCrewDeepLink:

11. `#view=crew&agent=a1 gives the crew ref`.
12. `#desktop&view=crew&agent=a1 gives the crew ref`.
13. `#view=CREW&agent=A1 keeps the id's case`.
14. `#view=crew without agent, or with agent= empty, gives null`.
15. `a padded id or one with a control character gives null`.
16. `an id of 129 characters gives null, and one of 128 passes`.
17. `#view=agents&agent=a1 and #view=bogus give null`.
18. `an empty hash or # gives null`.

applyCrewDeepLink:

19. `no crew link: nothing subscribes and nothing opens`.
20. `roster already present: opens at once and does not subscribe`.
21. `empty roster: subscribes, then opens once after the first non-empty roster` (await one microtask).
22. `unknown agent in the first roster: opens nothing and unsubscribes`.
23. `later roster changes after the decision never open again`.
24. `cleanup before the roster arrives: unsubscribes and never opens, even with the microtask pending`.

### 6.2 `ui/src/components/bridge/__tests__/paletteCommands.test.ts` (additions only, 6)

1. `buildCrewPaletteCommands lists only crew agents that have a callsign`.
2. `entries are sorted by callsign and deduplicated by callsign, the first in (callsign, id) order kept`.
3. `entry shape: id crew-room:<agentId>, station Crew, label the callsign`.
4. `run opens the crew destination with the agent's id` (an `open` spy).
5. `no agents gives an empty list`.
6. `matchPaletteCommands finds a crew entry by 'crew <callsign>' and by the callsign alone`.

The existing `:16-...` count of 16 station launches is untouched: `buildPaletteCommands` does not change.

### 6.3 `ui/src/components/profile/__tests__/AgentProfilePanel.focus.ad1308.test.tsx` (10)

Harness: real `AgentProfilePanel`. Mock the heavy tabs as `ProfileLessonsTab.test.tsx:30-38` does, but stub `ProfileChatTab` as `({ composerInputRef }) => <input ref={composerInputRef} placeholder="Message..." />` so the prop contract is exercised. Stub `fetch` as `AgentProfilePanel.test.tsx:67-72`. Render an outside `<button>Opener</button>` beside the panel.

1. `opened by navigate from a focused opener, focus moves to the composer; Close profile returns it to the opener` (keyboard: focus Close profile, press Enter).
2. `a non-crew agent (no chat tab) gets focus on the room heading, an h2 with tabindex -1`.
3. `the room is a region named by its heading (the callsign)`.
4. `a group room's heading is the group title and keeps data-testid group-surface-title; focus goes to the composer`.
5. `closing while focus is on an element outside the room leaves focus there` (no theft).
6. `closing after the opener was removed from the document leaves focus on body and does not throw`.
7. `Escape inside the room does not close it` (`activeProfileAgent` unchanged, S1-D6).
8. `minimize returns focus to the opener`.
9. `switching to another agent while open keeps the first opener: closing returns there`.
10. `the root's z-index equals z.room (27)`.

### 6.4 `ui/src/navigation/__tests__/navigationPaths.ad1308.test.tsx` (7, the crossing test)

Harness: the **real** `ProfileChatTab`, `AgentProfilePanel`, `IntentSurface`, `CrewRosterPanel` and `NewChatModal`. `vi.mock('../../canvas/agents', ...)` captures `AgentNodes`' `onClick`, and `AgentRaycastLayer` is rendered directly. Seed the store as `AgentProfilePanel.test.tsx:52-66`, with crew `alpha` (callsign `Alpha`) and `beta`. Stub `fetch` as there. Each path asserts the same end state, `{activeProfileAgent: 'alpha', activeProfileThreadId: null}`, and that the room heading reads `Alpha`.

1. `orb: the instanced layer's click opens alpha's room; the real composer is focused`.
2. `orb handler: a click with no instance, or one past the last, closes an open room (unchanged)`. It proves the handler's branch only; the real canvas never calls it for empty space (section 5, F53).
3. `palette: '>alpha' then Enter opens alpha's room, focus moves to the real composer, and Close profile (keyboard) returns focus to the intent input`. No `/api/chat` call.
4. `deep link: applyCrewDeepLink('#view=crew&agent=alpha') before the roster, then a real state_snapshot through useStore.getState().handleEvent (the frame shape of ProfileLessonsTab.test.tsx:66-74), opens alpha's room once`.
5. `roster: clicking alpha's row opens the room`.
6. `roster: a manifest entry whose agentId is not in agents opens nothing (S1-D2)`.
7. `New chat with one agent opens the room and closes Chats`.

The `room` paths (Chats, Work Board, notifications) are proven by their existing suites (5.3, rows 5 to 8). Those suites assert `activeProfileThreadId`, which is what `navigate({kind:'room'})` sets.

### 6.5 `ui/src/components/profile/__tests__/AgentProfilePanel.lessonsNav.ad1308.test.tsx` (2)

Harness: copy the `ProfileLessonsTab.test.tsx:10-146` setup (`ad1378Routes`, `lessonFixtures`, the snapshot helper and the route table).
1. `a room opened by navigate shows the Lessons tab, and it opens`.
2. `closed on Lessons and reopened by navigate, the room shows Lessons again (S1-D1, unchanged) and focus is on the room heading`.

### 6.6 `ui/src/navigation/__tests__/singleEntry.guard.ad1308.test.ts` (4)

Source: `import.meta.glob('/src/**/*.{ts,tsx}', { query: '?raw', import: 'default', eager: true })`, excluding `__tests__/`, `/test/`, `*.test.*`, `*.spec.*`. Strip block comments (`/\/\*[\s\S]*?\*\//g`) and line comments (`/(^|[^:])\/\/.*$/gm`).
1. `outside store/useStore.ts and navigation/destinations.ts, no source reads .openAgentProfile or .openGroupChatThread or calls either by bare name`. The patterns are `\.(openAgentProfile|openGroupChatThread)\b` and `\b(openAgentProfile|openGroupChatThread)\s*(\?\.)?\(`. The allowlist has exactly two entries.
2. `self-test: the detector finds a synthetic call, an optional call and a selector read`.
3. `self-test: the detector ignores the names inside comments`.
4. `the VRM orb's click is wired to navigate` (`canvas/agents.tsx?raw` contains `onClick={() => navigate({ kind: 'crew', agentId: agent.id })}`). Record inline why a `?raw` pin is acceptable here: the line is the wiring contract, and three.js cannot render in jsdom.

### 6.7 `ui/src/__tests__/IntentSurface.crewPalette.ad1308.test.tsx` (4)

Harness: `IntentSurface.commandPalette.test.tsx:12-67`, plus agents in the store.
1. `with crew present, '>personnel' ArrowDown Enter still runs the Personnel launch` (station indices unchanged).
2. `'>' lists every station command first, then the crew entries`.
3. `with no crew, the palette has exactly the station commands`.
4. `crew that arrive after the surface mounted appear in the open palette (the boot order)`. In production the roster arrives after `IntentSurface` mounts; cases 1 to 3 seed it before. Seed no crew, mount, open the palette with `>`, check the station commands only; add crew through the store inside `act`; then check the full list: stations first, then `Alpha`, `Beta`, and no non-crew agent.

### 6.8 Pin changes

**None.** Every existing assertion passes unchanged. If one fails, stop: it is a real finding. Do not edit the pin; return to the Architect.

---

## 7. What jsdom proves and what only a browser proves

| Property | jsdom | Browser (section 9) |
|---|---|---|
| Destination rules, parsing, deep-link timing | yes (6.1) | deep link at boot against a routed snapshot (spec 2, 3) |
| Focus moves in and returns | yes, logically (6.3, 6.4) | real focus and the real composer, with `preventScroll` (spec 1) |
| `inert` and focus fix-up | not needed: the room renders `null` when closed | — |
| The focus ring on the heading | no (no CSS) | report-only screenshot |
| The orb click on WebGL instances | handler only (6.4-1) | the instanced-mesh orb is driven by the unchanged issue-1369 spec: `canvas picking: fine\|touch <w>x<h> real pixels and selected identity` (`conversation-viewport.spec.ts:1271`, 8 runs at 390, 768, 1440 and 1920) finds the orb by pixel analysis, clicks it with the real mouse or touch and asserts `activeProfileAgent` `alpha` and the open room; all 8 passed on the M3 code (M4 gate, 2026-12-03). The VRM orb (`canvas/agents.tsx`) is not driven (avatars are off in the isolated run); the Captain's live check (section 20) covers it. No spec clicks empty canvas (F53). |

---

## 8. The one ordering hazard

`BridgeNotifications.tsx` writes `notificationNavigation` **after** opening the room (`:195-201`), because `openGroupChatThread` clears it (`useStore.ts:1918`). `navigate({kind:'room'})` calls the same action synchronously. The order therefore holds only while the call stays between `:193` and `:195`. Mutation 15 proves it.

---

## 9. The browser spec (`ui/e2e/ad1308-crew-room.spec.ts`)

**Config pair.** `ui/playwright.ad1308.config.ts` and `ui/vite.ad1308.config.ts` are cloned from `playwright.issue1369.config.ts` and `vite.issue1369.config.ts` with these changes:
- env `PROBOS_AD1308_PORT`, default **5195**;
- `testMatch: 'ad1308-crew-room.spec.ts'`;
- `outputDir: './test-results/ad1308'`;
- three projects: `narrow` 390x844, `tablet` 768x1024, `desktop` 1440x1000.

The Vite config keeps `proxy: {}`, `strictPort: true` and `host: '127.0.0.1'`. The ports in use: 5187 (`issue1370`), 5189 (`issue1369`), 5193 (1a), 5197 (`ad1207`). 5195 is free (absence 6).

**Setup for every test.** `installIssue1369Isolation(context, { baseURL, agents, generation, assetPaths, fixtures })` (`e2e/_helpers.ts:122-274`):
- agents: one crew member, `alpha` (callsign `Alpha`, `isCrew: true`), and one utility agent;
- `assetPaths` as in `conversation-viewport.spec.ts:44-57`;
- exactly these fixtures (measured in the M4 build, 2026-12-03; no thread, message or artifact fixture: in no run did the room read one):
  - `GET /api/config/avatars-enabled` answered `{ "enabled": false }`;
  - alpha's profile from the existing `ui/e2e/fixtures/issue1370-telemetry.json` (its `profile` key) and `GET /api/agent/alpha/chat/history` answered `{ "memories": [] }`;
  - `GET /api/hearing/state` answered `{ "agents": [], "input": null }` (1a D14: the hearing block then renders nothing);
  - `GET /api/recreation/active` answered `{ "game": null }` (a denied read puts a Tic-Tac-Toe error panel over the room);
  - `GET /api/ontology/crew-manifest` for test 5.
- Because no thread is served, the room shows its honest degraded status ("Thread association unverified..."). That is expected and asserted nowhere.

Add any further key by reading `evidence.deniedHttp` from a first run. Never widen a key to a prefix. A denied read that throws an unhandled rejection shows up as a `browserErrors` entry; give it an exact fixture.

**After every test:**

```ts
expect(isolation.escapedHttp).toEqual([]);
expect(isolation.escapedSockets).toEqual([]);
expect(isolation.browserErrors).toEqual([]);
```

1. **`the palette opens a crew room, focus moves in, and keyboard close returns to the command bar`.**
   - Open `/#desktop`, click the "Ask ProbOS" pill and type `>alp`.
   - The listbox shows an option `Alpha` with station `CREW` after the station options. Press Enter.
   - The region named `Alpha` is visible and the input with placeholder `Message...` is focused.
   - Focus `Close profile` and press Enter. The region is gone, `input[placeholder="Ask ProbOS..."]` is focused, and `window.__store.getState().activeProfileAgent` is `null`.
2. **`the deep link opens the room after the roster arrives`.**
   - Open `/#desktop&view=crew&agent=alpha`.
   - The region named `Alpha` becomes visible, `activeProfileAgent` is `alpha`, and the composer is focused.
3. **`a deep link to an unknown agent opens nothing`.**
   - Open `/#desktop&view=crew&agent=nobody`.
   - Poll until `agents` holds `alpha`, then wait one animation frame.
   - No element has `role="region"` and a name of `Alpha` or `nobody`, and `activeProfileAgent` is `null`.
4. **`the opened room stays inside the viewport and Escape in the composer does not close it`.**
   - Open the room through the palette as in test 1.
   - The region's rect lies within `[0, innerWidth] x [0, innerHeight]` (0.5 px tolerance, the #1369 bounds).
   - Press Escape in the composer: the region is still visible.
5. **`the legacy #view=agents link still opens the roster`.**
   - Open `/#desktop&view=agents`.
   - The roster panel is visible: its title text `SHIP'S COMPLEMENT` (`CrewRosterPanel.tsx:140`; its close control is a role-less `x` element, not a button, so do not query it by role) and its `Alpha` row (from `GET /api/ontology/crew-manifest`) are shown, and no crew room opened.

Screenshots: one of the open room per project, saved under `test-results/ad1308/`. They are not committed and not asserted.

---

## 10. Proof that nothing else moved

**What changes on screen in slice 1:**
1. The command palette lists crew members after the Bridge commands, marked `CREW`.
2. When a room opens from a keyboard control (palette, New chat, a notification card), focus moves into the room. An orb click focuses the composer, as it does today.
3. Closing the room from the keyboard returns focus to the control that opened it.
4. The room's name is a heading. With keyboard focus on it, it shows the amber ring. Its text, size and weight are unchanged.
5. `#view=crew&agent=<id>` opens a room.

**Unchanged, and shown by:**
- the room's layout: one `style` key changes (`zIndex` reads the token, same value), and 6.3-10 asserts 27;
- every existing test in the M2 and M3 gates passes with no edits (6.8);
- the three isolated specs `ad1202`, `ad1207` and `issue1369` pass unchanged in M4.

---

## 11. What does not change (do not build)

- Any store action, store field or initializer. `openAgentProfile`, `openGroupChatThread`, `closeAgentProfile`, `minimizeAgentProfile` and `openWardRoom` are untouched.
- `deepLinkView.ts` and its test, `stations.tsx`, `CommandPalette.tsx`.
- `BridgeNotifications.tsx`, apart from its one call and import: its observer, hydration and messages (`:99-202`) stay as they are.
- Closing, inerting or reordering the Bridge, the Ward Room, Chats or any other panel (S1-D8). There is no host.
- The room's tabs, the Lessons UI (`profile/ProfileLessonsTab.tsx`, `profile/lessons/*`), `HearingStatus` and the hearing and lessons stores.
- The room's controls: Close, Minimize, the tab bar and the Lessons controls keep their elements and sizes (F13, F17).
- `CompactApp`, `MobileShell` and `ThreadSidebar` (`setActiveThread` paths; slice 3).
- Orbs, connections, canvas, department colours and positions. The click handler's empty-space branch is unchanged; the real canvas never delivers an empty-space click to it (section 5, F53).
- Persisted keys (S1-D5). No `hashchange` listener. No URL rewrite when the room closes (F20).
- `WorkspacePanel` (1a D7). No new dependency, CSS file, backend call or store slice.

---

## 12. Data honesty

- The palette lists only agents in the live roster.
- The deep link opens only an agent the roster names.
- No path adds activity, progress, presence or a success message that a store or server did not report. The room's existing status line (`AgentProfilePanel.tsx:735-745`) remains the only report of a failed profile read.

---

## 13. Milestones (each a bounded Builder delegation, green on its own)

Commands run from `ui/` in the **build worktree** only:
- never `npm run build` in `D:\ProbOS\ui`, and never `--outDir`;
- never `playwright.config.ts` (it proxies to the live vessel, `vite.config.ts:8-14`);
- never restart the vessel.

Run `npm ci` and Playwright only when the orchestrator says the host is free.

| M | Files | Focused gate | Exit | Budget |
|---|---|---|---|---|
| **M0** drift (fail closed) | None changed. Four checks, below the table. | All four hold | 15 calls |
| **M1** core | New: `navigation/destinations.ts`, `navigation/navigate.ts`, `navigation/__tests__/destinations.ad1308.test.ts`. Changed: `components/bridge/paletteCommands.ts`, `components/bridge/__tests__/paletteCommands.test.ts` (additions). | `npx vitest run src/navigation src/components/bridge/__tests__/paletteCommands.test.ts src/deepLinkView.test.ts` and `npx tsc -b` | green | 70 calls |
| **M2** room lifecycle | Changed: `components/profile/AgentProfilePanel.tsx`, `components/profile/ProfileChatTab.tsx`. New: `profile/__tests__/AgentProfilePanel.focus.ad1308.test.tsx`, `profile/__tests__/AgentProfilePanel.lessonsNav.ad1308.test.tsx`. | `npx vitest run src/components/profile src/__tests__/AgentProfilePanel src/__tests__/ProfileChatTab src/__tests__/AgentTelemetry.issue1370.test.tsx src/__tests__/liveToolProgress.shells.test.tsx src/audio/__tests__/voice.balancedEnd.test.tsx src/components/ui` and `npx tsc -b` | green, 0 pin edits | 120 calls |
| **M3** migrations, palette, deep link, guard | Changed: `components/CognitiveCanvas.tsx`, `canvas/agents.tsx`, `components/CrewRosterPanel.tsx`, `components/chats/NewChatModal.tsx`, `components/chats/ChatsPanel.tsx`, `components/work/WorkBoard.tsx`, `components/bridge/BridgeNotifications.tsx`, `components/IntentSurface.tsx`, `App.tsx`. New: `navigation/__tests__/navigationPaths.ad1308.test.tsx`, `navigation/__tests__/singleEntry.guard.ad1308.test.ts`, `__tests__/IntentSurface.crewPalette.ad1308.test.tsx`. | `npx vitest run src/navigation src/components/chats src/components/bridge src/components/profile src/__tests__/WorkBoard src/__tests__/WorkStateReconciliation.issue1375.test.tsx src/__tests__/IntentSurface. src/__tests__/CommandPalette.test.tsx src/__tests__/CrewRoster src/components/__tests__/CrewRosterPanel src/__tests__/CognitiveCanvas src/__tests__/App.bf710.test.tsx src/__tests__/AgentProfilePanel src/deepLinkView.test.ts src/components/ui` and `npx tsc -b` | green, 0 pin edits | 140 calls |
| **M4** browser | New: `ui/playwright.ad1308.config.ts`, `ui/vite.ad1308.config.ts`, `ui/e2e/ad1308-crew-room.spec.ts`. | `npx playwright test -c playwright.ad1308.config.ts`; then unchanged: `-c playwright.ad1202.config.ts`, `-c playwright.issue1369.config.ts`, `-c playwright.ad1207.config.ts`; then `npm run build` once in the build worktree | all green; escapes and browser errors empty; the build writes only the worktree's `ui/dist` | 120 calls |
| **M5** audit, mutations, trackers | Changed: `PROGRESS.md`, `DECISIONS.md`; the ledger pair regenerated with `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `... --check` | the mutation table (section 14) against the M4 tree; the section audit (section 15) | every mutant killed or explained; every audit row evidenced | 90 calls |

**M0 checks:**
1. Find 1a's merge commit: `git log --oneline --grep "#1142" -n 5`. Then `git diff --stat <1a-merge> HEAD -- ui/src/components/profile/AgentProfilePanel.tsx ui/src/components/profile/ProfileChatTab.tsx ui/src/components/CognitiveCanvas.tsx ui/src/canvas/agents.tsx ui/src/components/CrewRosterPanel.tsx ui/src/components/chats/NewChatModal.tsx ui/src/components/chats/ChatsPanel.tsx ui/src/components/work/WorkBoard.tsx ui/src/components/bridge/BridgeNotifications.tsx ui/src/components/bridge/paletteCommands.ts ui/src/App.tsx ui/src/store/useStore.ts ui/e2e/_helpers.ts ui/package.json ui/package-lock.json`.
2. `git diff --stat b4e3e196 <1a-merge>` on the same paths shows none of them, except `useStore.ts` and `App.tsx` line shifts. 1a's footprint must not include them.
3. Grep the 1a interface rows of 4.5 (`export function useOverlayLifecycle`, the six option names, `room: 27`, `FOCUS_RING_CSS`, port `5193`) and run `npx vitest run src/components/ui/__tests__/overlay.test.tsx`.
4. Re-anchor `IntentSurface.tsx`'s palette memo and `App.tsx`'s deep-link effect by grep.

**Exit and stop rule.** Any content change to a listed path, any 1a interface that differs from 4.5, or a failing `overlay.test.tsx`: stop and return to the Architect. Line shifts alone are re-anchored by grep.

Commit per milestone with explicit paths (`git add <paths>`; never `git add -A`). `PROGRESS.md` and `DECISIONS.md` may carry unrelated Captain work: stage only this slice's hunks (`git add -p`). Run `git diff --cached --stat` before each commit, and stop on any unexpected file with more than 200 deletions. Never stage `prompts/_hxi_*`, `prompts/_TEMPLATE.md` or `config/system.yaml`.

---

## 14. Mutation table (run once against the M4 tree; that run is the campaign of record)

Record the base tree and each file's sha256 with the campaign. A later candidate whose files match does not repeat it; if a file differs, rerun only the rows that name it.

| # | File | Mutant | Must fail |
|---|---|---|---|
| 1 | `destinations.ts` | `crew` skips the known-agent check | 6.1-2, 6.1-22, 6.4-6, spec 3 |
| 2 | `destinations.ts` | `room` calls `openAgentProfile(hostId)` (drops the thread) | 6.1-4, `WorkStateReconciliation.issue1375:214`, `ChatsPanel.test.tsx` |
| 3 | `destinations.ts` | `parseCrewDeepLink` accepts an empty or padded id | 6.1-14, 6.1-15 |
| 4 | `destinations.ts` | the deep link decides on the first notification of any kind (not the first non-empty roster) | 6.1-21 |
| 5 | `destinations.ts` | the deep link never unsubscribes | 6.1-23 |
| 6 | `destinations.ts` | the cleanup does not cancel a pending microtask | 6.1-24 |
| 7 | `destinations.ts` | `crewRefForInstance` accepts `instanceId === length` | 6.1-9 |
| 8 | `paletteCommands.ts` | include non-crew agents | 6.2-1 |
| 9 | `IntentSurface.tsx` | crew entries before the stations | 6.7-1, 6.7-2, `IntentSurface.commandPalette.test.tsx:95-106` once crew are seeded |
| 10 | `AgentProfilePanel.tsx` | drop the lifecycle call | 6.3-1, 6.4-3, spec 1 |
| 11 | `AgentProfilePanel.tsx` | initial focus is always the heading | 6.3-1, 6.4-1, spec 1 |
| 12 | `AgentProfilePanel.tsx` | declare the target effect after the lifecycle call | 6.3-1 (first open lands on the heading or nowhere). If it survives, record that 1a's hook reads the ref later than its layout effect, and keep the order for clarity. |
| 13 | `AgentProfilePanel.tsx` | `h2` without `tabIndex={-1}` | 6.3-2 |
| 14 | `AgentProfilePanel.tsx` | `closeOnEscape` left at its default (true) | 6.3-7, spec 4 |
| 15 | `BridgeNotifications.tsx` | move `navigate(...)` after `setNotificationNavigation(...)` | `BridgeNotifications.test.tsx` (navigation record expected), `ProfileChatTab.crewSession.test.tsx:317-321` |
| 16 | `CognitiveCanvas.tsx` | the click handler's empty-space branch no longer closes | 6.4-2 |
| 17 | `singleEntry.guard` | the property pattern never matches | 6.6-2 |
| 18 | `canvas/agents.tsx` | restore `openProfile?.(agent.id)` | 6.6-1, 6.6-4 |
| 19 | `ProfileChatTab.tsx` | ignore `composerInputRef` | 6.4-1, 6.4-3, spec 1 (the heading gets focus, not the composer) |
| 20 | `navigate.ts` | return `'opened'` without calling `openDestination` | 6.4-1, 6.4-3, 6.4-5, spec 1 |
| 21 | `App.tsx` | drop the deep-link effect | spec 2 |
| 22 | `NewChatModal.tsx` | 1-agent path calls `navigate({kind:'room', hostId: id, threadId: ''})` | 6.4-7 |
| 23 | `IntentSurface.tsx` | the palette memo's dependency list drops the roster (`agentsMap`) | 6.7-4 |

Notes from the M3 campaign. Row 4: 6.4-4 does not discriminate it, because the real snapshot's first notification already carries the roster; 6.1-21 kills it. Row 22: `NewChatModal.test.tsx:96` does not catch it (it asserts the agent opened, not the thread); 6.4-7 does. Row 4 is not killed by spec 2 either: see the campaign of record below.

**Campaign of record (2026-12-03).** Run on the M4 tree, in clean exports with a copied install: the Vitest rows on `refs/review/hxi1308-m4-r1` and the browser rows on `refs/review/hxi1308-m4-r2`. The two differ only in the browser spec (r2 adds its warm-up); r2's root tree `64310d38f6a87d10973696c35694d5d4b6e4054d` is the root tree of commit `6fe42d82`, and the product files of both are byte-equal to those of M3 (`33efb788`, root tree `6a1c16fb6fc40ba399b8bdc128397a0a56337fb0`). Every row is one or two exact-string edits applied to the export, run through the capped runner, and restored and hash-verified afterwards (0 restore failures). The Vitest rows ran with `--maxWorkers=2` over the named files; the browser rows ran `npx playwright test -c playwright.ad1308.config.ts --workers=1` on the named test of the spec, in all three viewports. A row is killed when the named command fails.

| # | Mutant (contract row) | Vitest killers | Browser killers (3 viewports each) |
|---|---|---|---|
| 1 | `crew` skips the known-agent check | 6.1-2, 6.1-3, 6.1-22, 6.1-23, 6.4-6 | spec 3 |
| 2 | `room` opens the host's profile and drops the thread | 6.1-4, 6.1-5, 6.1-6, and the New chat, Chats and Work Board suites (the AD-937 override and Work Board reconciliation cases) | n/a |
| 3 | `parseCrewDeepLink` accepts an empty id (3a) or a padded id (3b) | 6.1-14 and 6.1-19 (3a), 6.1-15 (3b) | n/a |
| 4 | the deep link decides on the first notification of any kind | 6.1-21 only | spec 2 does NOT kill it (see below) |
| 5 | the deep link never unsubscribes after deciding | 6.1-21, 6.1-22 | n/a |
| 6 | the cleanup does not cancel a pending microtask | 6.1-24 | n/a |
| 7 | `crewRefForInstance` accepts `instanceId === length` | 6.1-9, 6.4-2 | n/a |
| 8 | the palette includes non-crew agents | 6.2-1 | n/a |
| 9 | crew entries before the stations | 6.7-1, 6.7-2, 6.7-4 | n/a |
| 10 | the lifecycle is never open | 6.3-1, 6.3-2, 6.3-4 to 6.3-9, 6.4-3, 6.5-2 | spec 1 |
| 11 | the initial focus target is always the heading | 6.3-1, 6.3-4 to 6.3-9, 6.4-1, 6.4-3 | spec 1 |
| 12 | the target effect is declared after the lifecycle call (killed: the order matters, because 1a's hook reads `initialFocusRef` inside its own layout effect, `overlay.ts:99`) | 6.3-1, 6.3-2, 6.3-4 to 6.3-9, 6.4-3, 6.5-2 | n/a |
| 13 | `h2` without `tabIndex` (both branches) | 6.3-2, 6.3-4, 6.5-2 | n/a |
| 14 | `closeOnEscape` left at its default (true) | 6.3-7 | spec 4 |
| 15 | `navigate` after the navigation record | the `BridgeNotifications` suites (the room-open, delivery and retry cases) | n/a |
| 16 | the click handler's empty-space branch no longer closes | 6.4-2 | n/a |
| 17 | the guard's property pattern never matches | 6.6-2 | n/a |
| 18 | the VRM orb goes back to the direct initializer | 6.6-1, 6.6-4 | n/a |
| 19 | the chat tab ignores `composerInputRef` | 6.4-1, 6.4-3 | spec 1 |
| 20 | `navigate` returns `opened` without opening | 6.4-1, 6.4-2, 6.4-3, 6.4-5, 6.4-6, 6.4-7 | spec 1 |
| 21 | the `App.tsx` deep-link effect is dropped | none (the selected Vitest cases do not assert App's crew-link effect) | spec 2 |
| 22 | New chat with one agent opens an empty thread of the host | 6.4-7 only | n/a |
| 23 | the palette memo's dependency list drops the roster | 6.7-4 | n/a |

Result: 24 Vitest rows (3 split in two), 23 killed and 1 survived (row 21, killed by spec 2); 8 browser rows, 7 killed and 1 survived (row 4). Every one of the 23 contract rows is killed by at least one named test.

Notes. Row 4: spec 2 does not kill it. Two further browser rows show what spec 2 does reach: disabling the open of the branch taken when the roster is already present leaves spec 2 green, and disabling the open of the waiting branch makes spec 2 fail in all three viewports, so test 2 reaches the link through the waiting branch. The row survives the browser test, probably because in the isolated boot the first store notification the link sees already carries the roster (the cause was not isolated); the unit case 6.1-21 is the pin for "the first non-empty roster, not the first notification". Row 22: `NewChatModal.test.tsx:96` asserts the agent opened, not the thread, so only 6.4-7 sees it.

A real-browser probe for the empty-canvas finding (F53), not part of the spec: with the room open, a real mouse click on a point where the canvas is the topmost element (the canvas received `pointerup`) leaves the room open and `activeProfileAgent` unchanged in all three viewports; the same probe with `onPointerMissed={() => useStore.getState().closeAgentProfile()}` added to the `Canvas` fails in all three, because the room closes. So the click handler's empty-space branch is not reached by a real click, and wiring `Canvas.onPointerMissed` would make an empty-canvas click close the room.

---

## 15. Section audit (the Builder fills the evidence column)

| Section | Delivered by | Proven by |
|---|---|---|
| 1 core | M1 | 6.1 (24 cases, `destinations.ad1308.test.ts`), 6.2 (6 cases added to `paletteCommands.test.ts`), `tsc -b` clean; mutation rows 1 to 8 |
| 2 room lifecycle | M2 | 6.3 (10 cases) and 6.5 (2 cases); browser tests 1 and 4 (6 runs in three viewports); mutation rows 10 to 14 and 19 |
| 3 migrations (8 rows of 5.3) | M3 | 6.4 (7 cases through the real components) and 6.6 (4 cases); the existing pins of 5.3 pass unchanged (the M3 gates: 29 files and 403 tests, 65 and 863, 23 and 166); the unchanged issue-1369 spec's 8 canvas-picking cases click a real orb on this code; mutation rows 2, 15, 16, 18, 20 and 22 |
| 3 palette | M3 | 6.2, 6.7 (4 cases), browser test 1; mutation rows 8, 9 and 23 |
| 3 deep link | M3 | 6.1-19 to 6.1-24, 6.4-4, browser tests 2, 3 and 5; mutation rows 3 to 6 and 21 |
| 3 guard | M3 | 6.6 (4 cases); mutation rows 17 and 18 |
| 9 browser | M4 | `npx playwright test -c playwright.ad1308.config.ts`: 15 of 15 on the first run in three fresh paths and on warm runs; the unchanged `ad1202` (15), `ad1207` (4) and `issue1369` (70 passed, 1 failed: the known baseline `conversation-viewport.spec.ts:72`, follow-up F35a) specs; escapes, sockets and browser errors empty after every test; `npm run build` exit 0 |

---

## 16. What slice 2 inherits (and 1b)

- **Slice 2 (host and taxonomy)** inherits:
  - the destination contract (adding `wardroom`, a `tab?` field and the host's open/close order);
  - the room's region and heading;
  - follow-ups F12, F13, F16 to F21, and 1a's F4, F8 and F9.
- **AD-1202 slice 1b** edits `BridgeNotifications.tsx`'s buttons. Slice 1 changes that file's import block and one line (`:194`). The two can be built in parallel worktrees. **Merge slice 1 first**: 1b's M0 then re-anchors by grep, and the only expected conflict is the import block.

---

## 17. Tracking

**`PROGRESS.md`** (top, in the file's style):

```markdown
**AD-1308 slice 1 (2026-MM-DD), #1363 -- the crew room is the HXI's first semantic destination; UI only.**
- **One path.** `ui/src/navigation/destinations.ts`: a destination is an identity (`crew` agent, or `room` host and thread), opened only through the existing store actions. Both orbs, the roster, New chat, Chats, the Work Board and Bridge notifications go through it; a guard test fails on a direct call.
- **New entry points.** Crew members in the command palette (`>` and a callsign); the deep link `#view=crew&agent=<id>`, which waits for the roster and ignores an unknown agent.
- **Focus.** The room takes AD-1202's overlay lifecycle: opening moves focus to the message box (or the room's heading), and closing returns it to the opener unless focus has moved elsewhere.
- **Not claimed.** No shared host: panels still stack and the Bridge stays open; Escape does not close the room; the People/Conversations navigation, top-band overlaps, versioned layout and the compact/mobile shells are slices 2 and 3.
```

**`DECISIONS.md`** (under Era V, in the file's style):

```markdown
### AD-1308 slice 1 -- destinations are identities, opened through existing initializers (2026-MM-DD, #1363)

- *Scope.* `ui/src/navigation/{destinations,navigate}.ts` (new); eight opener call sites; the command palette; `App.tsx` deep link; `AgentProfilePanel` focus lifecycle and heading; spec pair `playwright.ad1308.config.ts` / `vite.ad1308.config.ts`. Contract `prompts/ad-1308-s1-the-crew-room-first-destination.md`.
- *S1-D1.* `DestinationRef` is `crew {agentId}` or `room {hostId, threadId}`; no tab field until slice 2 adds the host and presentation state.
- *S1-D2.* A crew reference opens only a known agent; a room reference opens as given (unchanged).
- *S1-D3.* `#view=crew&agent=<id>` waits for the first non-empty roster, decides once, and never opens an unknown agent.
- *S1-D6.* The room uses the AD-1202 overlay lifecycle with focus to the composer or heading, no fallback, and no Escape close (in-room menus listen for Escape on the document).
- *S1-D8.* Slice 1 closes and reorders nothing; the shared host is slice 2.
```

**The ledger.** Regenerate `docs/development/ad-ledger*` with `scripts/gen_ad_ledger.py`, then `--check`. Never hand-edit it.

**`docs/development/roadmap.md`: nothing.** No BF is filed.

---

## 18. Acceptance criteria (a Builder can run every line)

0. M0 passes: 1a's interface matches 4.5, and no slice-1 file drifted beyond line shifts.
1. `npx vitest run` over each milestone's list is green, and `npx tsc -b` is clean.
2. No existing test assertion was edited (6.8). `git diff <base> -- ui/src --stat` shows no existing test file changed except `paletteCommands.test.ts` (additions only).
3. `npx playwright test -c playwright.ad1308.config.ts` passes in all three projects, with `escapedHttp`, `escapedSockets` and `browserErrors` empty.
4. `-c playwright.ad1202.config.ts`, `-c playwright.issue1369.config.ts` and `-c playwright.ad1207.config.ts` pass unchanged.
5. The guard (6.6) passes with an allowlist of exactly `store/useStore.ts` and `navigation/destinations.ts`.
6. Orb, palette, deep link, roster and New chat reach the same `{activeProfileAgent, activeProfileThreadId}` (6.4).
7. A keyboard-opened room takes focus, and closing it from the keyboard returns focus to the opener (6.3-1, 6.4-3, spec 1).
8. An unknown agent in the deep link, the roster or `openDestination` opens nothing (6.1-2, 6.4-6, spec 3).
9. `#view=agents` and the five other legacy targets behave as before (`deepLinkView.test.ts` unchanged, spec 5).
10. `BridgeNotifications.test.tsx`, `BridgeNotifications.issue1414.test.tsx` and `ProfileChatTab.crewSession.test.tsx` pass unchanged.
11. The Lessons suites (`ProfileLessonsTab.test.tsx`, `LessonRecordings.test.tsx`, `LessonProgress.test.tsx`) pass unchanged, and 6.5 passes.
12. `npm run build` in the build worktree succeeds and writes only that worktree's `ui/dist`.
13. Every mutant in section 14 fails at least one named test, or its survival is explained.
14. `scripts/gen_ad_ledger.py --check` passes.
15. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

---

## 19. Review brief (paste to the Diff Reviewer)

> **Change.** AD-1308 slice 1, UI only.
> - A destination contract, `ui/src/navigation/destinations.ts` and `navigate.ts`.
> - Every production opener of a crew room routed through it: both orbs, the roster, New chat (1 agent and group), Chats, the Work Board and the Bridge notification card's final call.
> - Crew entries in the command palette, and the deep link `#view=crew&agent=<id>`.
> - The crew room on AD-1202's `useOverlayLifecycle`, with a named heading and a region landmark.
>
> Contract `prompts/ad-1308-s1-the-crew-room-first-destination.md`.
>
> **Properties to verify.**
> 1. `openDestination` calls only `openAgentProfile` or `openGroupChatThread`, reads the store at call time, refuses a `crew` id not in `agents`, and never refuses a `room`.
> 2. No production source outside `store/useStore.ts` and `navigation/destinations.ts` reads or calls `openAgentProfile` or `openGroupChatThread`.
> 3. In `BridgeNotifications.tsx`, the room opens after `setChatThread` and before `setNotificationNavigation`. Hydration, the observer and the messages are byte-identical.
> 4. Palette crew entries come after every station command. They list only `isCrew` agents with a callsign, deduplicated by callsign.
> 5. The deep link opens at most once, only after the first non-empty roster, only a known agent, and never after its cleanup runs. Legacy `#view=` targets are unchanged.
> 6. The room moves focus in on open (composer, else heading). On close it returns focus to the opener only when focus was inside the room or on `body`. Escape does not close it.
> 7. The room's root keeps every style value. `zIndex` reads `z.room` (27), and the heading's text, size and weight are as before.
> 8. No store field, action, persisted key, dependency, CSS file or backend call is added. No surface is closed, inerted or reordered.
> 9. The new browser config cannot reach a backend: `proxy: {}`, `strictPort`, port 5195, and escapes asserted empty.
>
> **Consumers that must accept it.**
> - `App.tsx`, which mounts `AgentProfilePanel` and runs both hash readers.
> - Every importer of `ProfileChatTab`: `AgentProfilePanel`, `CompactApp` and `MobileShell`. The new prop is optional.
> - `IntentSurface`'s palette consumers: `CommandPalette` and its keyboard handling at `IntentSurface.tsx:546-600`.
> - Every test that renders `AgentProfilePanel` (11 files, absence 8).
> - `BridgeNotifications`' #1373 navigation record, read by `AgentProfilePanel.tsx:111-117` and `ProfileChatTab.tsx:1045-1064`.
>
> **Tests that must not change.** All existing tests. The only existing file with additions is `paletteCommands.test.ts`.
>
> **Live probes.** None. The live vessel and `D:\ProbOS\ui\dist` are out of bounds. Do not use `playwright.config.ts`.

---

## 20. The Captain's live check (after he rebuilds `ui/dist`; no restart; about four minutes)

1. Hard-refresh the HXI (Ctrl+F5).
2. Click **Ask ProbOS** and type `>` followed by the first letters of a crew member's callsign (for example `>ezr`). The Bridge commands come first, then the matching crew names, marked **CREW** on the right. Press Enter on the name. Their room opens and the cursor is in its message box.
3. Press Shift+Tab until **Close profile** (the ✕) has the ring, then press Enter. The room closes and the cursor is back in the command bar.
4. Click an orb. The room opens as before, with the cursor in the message box. Click the ✕: it closes as before.
5. If lessons are on for a crew member: open their room, choose **Lessons**, close the room, then reopen it from the palette. It is still on Lessons, and the ring is on the crew member's name.
6. Optional, the deep link. Open `/api/ontology/crew-manifest` on the same host and port as the HXI and copy an `agentId`. Then open `…/#view=crew&agent=<that id>` in a new tab: the room opens as soon as the crew loads. With a made-up id, nothing opens and nothing errors.
7. Unchanged on purpose:
   - the Bridge stays open when a room opens from a notification;
   - Escape does not close the room;
   - panels still stack.

   Those are slice 2.

---

## 21. PR text rules (the orchestrator applies them)

- The subject has no `AD-` or `BF-` token and none of the words close, fix or resolve. For example: `HXI crew room as the first navigation destination (slice 1)`.
- The body says: UI only, the Captain rebuilds `ui/dist` after the merge, and no vessel restart. It carries the review rounds and `Size findings: <n>`.
- It ends with `Refs #1363.`

---

## 22. Follow-ups (with evidence; the orchestrator files one consolidated issue after a duplicate search; numbering continues 1a's F1 to F13)

| # | Finding | Evidence | Owner |
|---|---|---|---|
| F14 | Roster rows and the department filter chips are clickable `div`s. The roster has no keyboard path to a crew room. | `CrewRosterPanel.tsx:224-238` (FilterChip), `:252-265` (CrewRow) | AD-1308 slice 2 (People) |
| F15 | Entry routing matches `compact` and `desktop` as substrings of the whole hash. A deep link whose agent id contains either word would switch shells. | `entryRoute.ts:9-11`; `main.tsx:31` | AD-1308 slice 3 (entry hosts); parse the hash keys instead |
| F16 | With hearing on and a camera or screen live, the hearing block (z 999, `top` 44, 80 or 116, `right: 8`) can cover the room's title bar and Close control at narrow widths. At 390 px the room clamps to `left: 0`, `top: 100` and the full width. | `HearingStatus.tsx:28-43,183`; `AgentProfilePanel.tsx:148-151`; `useStore.ts:1671` | AD-1308 slice 2, with F12. Keep the block visible and above the room. Needs a browser measure. |
| F17 | The room chrome uses raw buttons under 24 px: Close and Minimize (`fontSize 16`, `padding '0 4px'`), and the tab bar (`padding '8px 0'`, 12 px text). | `AgentProfilePanel.tsx:671-694,706-731` | AD-1308 slice 2 room chrome, with F13 (Lessons) |
| F18 | The room cannot take Escape-to-close yet. Three in-room menus close on document-level Escape listeners, which run after React's root listener. | `ProfileChatTab.tsx:683,704`; `profile/CallMenu.tsx:76` | AD-1308 slice 2: move them to React handlers with `preventDefault`, then set `closeOnEscape` to true |
| F19 | Focus has no return anchor when the opener is gone or never existed: orb clicks, and New chat and Chats, which unmount as the room opens. | `NewChatModal.tsx:48-52`, `ChatsPanel.tsx:377-379`, `CognitiveCanvas.tsx:39-51` | AD-1308 slice 2 host |
| F20 | `#view=crew&agent=` stays in the URL after the room closes, so a reload reopens it. This matches the other `#view=` targets (no `hashchange`). | `App.tsx:92-94`; absence 1 | AD-1308 slice 2 URL sync |
| F21 | The UI shows only the first 8 characters of an agent id, so the Captain cannot copy a room link from the HXI. | `ProfileInfoTab.tsx:191` | AD-1308 slice 2: a "copy link" action on the room |

---

## 23. Prior Art and Blind Spots

Date used for the overdue checks: **2026-12-02**.

| Source | Decision | Reason |
|---|---|---|
| Internal: `deepLinkView.ts` (AD-841c) | **Absorb** | Same pure, type-only-import, dependency-injected shape and recording-fake tests. The crew reader sits beside it, so the six legacy targets stay byte-identical. |
| Internal: the @-picker crew list (`IntentSurface.tsx:613-626`, AD-719) | **Absorb** | The same crew filter and callsign deduplication, so the palette and @-mentions agree. |
| Internal: AD-1202 1a `useOverlayLifecycle` (lifted from the BF-724 ApprovalsCenter lifecycle) | **Absorb** | One lifecycle for the Bridge and the room. |
| Internal: `docs/development/hxi-spatial-collaboration-program.md:184-199`; #1363 "Bounded slices" 1 | **Absorb** | "One real room destination crossing from orb/navigation/palette, with legacy route compatibility", and "a consumer starts on a verified compatible contract". |
| Internal: `docs/research/` | **Considered** | No study covers HXI navigation or focus management. The working-memory and ambient-awareness research is about crew cognition, not UI routing. |
| [Gatsby and Fable Tech Labs user testing of client-side routing](https://www.gatsbyjs.com/blog/2019-07-11-user-testing-accessible-client-routing) ([prototype notes](https://marcysutton.com/prototype-testing-accessible-clientside-routing/)), [GitHub Primer, app-like experiences](https://primer.style/accessibility/design-guidance/app-like-web-experiences/) | **Adopt** for non-chat rooms (focus the heading with `tabindex="-1"`); **adapt** for chat rooms (focus the composer) | Focus on the destination's heading after a soft navigation was the best-received technique. A conversation's primary action is its message box, and today's orb behaviour already focuses it. |
| [WAI-ARIA APG dialog pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialogmodal/) | **Adopt** focus return; **defer** the fallback | Return focus to the invoker. When the invoker is gone, focus should go to an element that "supports the logical workflow". Slice 1 has no host to own that target (F19). |
| VS Code Quick Open prefixes (`>` commands, `@` symbols; [summary](https://www.sigasi.com/manual/creating-editing-exploring-code/navigation/quick-open/)) | **Considered, deferred** | A dedicated crew prefix is cleaner than mixing crew into `>`. But `@` already opens the mention picker in the intent bar (AD-719), so a new prefix is a taxonomy choice for slice 2. Slice 1 appends crew to `>` without disturbing it. |
| `docs/research/reference-projects.md`: AG-UI (*never*), MCP Apps (2026-04-08; overdue at 2026-12-02) | **Considered, deferred** | Agent-to-frontend streaming and embedded apps, not navigation or focus. No row was examined, so no row is updated. |

**Blind spots named.**
1. The deep link is applied at boot, before the roster exists. S1-D3 waits instead of refusing.
2. The snapshot handler fills `agents` inside a longer handler (`useStore.ts:3243-3322`). Opening from inside that notification would write mid-handler, so the open goes through a microtask.
3. The room is not unmounted when closed, so it keeps its tab. 1a section 16 assumed otherwise: corrected in 4.5.
4. Initial focus would starve the composer's own focus effect. Targeting the composer keeps today's result (S1-D6).
5. In-room Escape listeners on the document make Escape-to-close unsafe (F18).
6. `?raw` pins on six of the edited files were checked line by line (5.3).
7. An agent id containing `compact` or `desktop` would reroute the shell (F15).
8. The hearing block can sit over the room at narrow widths (F16). The spec fixtures it empty so the tests do not depend on it.

---

## 24. Risks not closed

| # | Risk | Mitigation |
|---|---|---|
| R1 | 1a is built differently from its contract: hook options, `z` names or focus rules | M0 fails closed and returns to the Architect |
| R2 | AD-1378 (still active in the HXI lane) edits `AgentProfilePanel.tsx` or `ProfileChatTab.tsx` before this branch | M0's diff check, then re-anchor by grep or return |
| R3 | `conversation-viewport.spec.ts` (isolated, `issue1369`) relies on focus staying where it was when a desktop room opens | It runs in M4. A failure is a real finding: stop and return. Do not weaken it. |
| R4 | `crew-session-live-refresh.spec.ts` (default config, live proxy) cannot run safely here | Checked statically: it focuses the session band after the room opens (`ProfileChatTab.tsx:1049-1064`, a passive effect after the lifecycle's layout effect). The orchestrator's broad gate decides whether it runs there. |
| R5 | Screen readers and touch were not tested | Stated as not claimed in PROGRESS. |
| R6 | A click on empty canvas does not close an open room on the real canvas: nothing in `ui/src` sets `Canvas.onPointerMissed` (a pre-existing gap the contract had assumed away) | Follow-up F53 on #2034. The Captain decides whether to wire `onPointerMissed`. Slice 2's host should read F53 first. |

---

## 25. Verified Against Codebase (2026-12-02, `b4e3e196db78e53abbb07233a68c34218100e87e`)

Commands. Grep and Glob are the tools' `rg` equivalents. "Non-test" means the glob `!{**/__tests__/**,**/test/**,**/*.test.*,**/*.spec.*}`.

```text
git rev-parse origin/main HEAD
  b4e3e196db78e53abbb07233a68c34218100e87e (both)
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py
  CEILING: AD-1419 (GitHub issue titles, 1655 issues, not truncated); NEXT AD-1420
git diff --stat a787a618 b4e3e196 -- ui
  80 files changed, 13794 insertions(+), 72 deletions(-)
git diff --stat 3e2865002f383272b071da1be32d5ae9cef19d10 b4e3e196 -- <slice-1 files>
  App.tsx 6, profile/AgentProfilePanel.tsx 25, profile/ProfileChatTab.tsx 99, useStore.ts 16, Lessons files new;
  CognitiveCanvas, canvas/, CrewRosterPanel, chats/, WorkBoard, BridgeNotifications, paletteCommands,
  CommandPalette, deepLinkView: unchanged
rg -n "openAgentProfile|openGroupChatThread|openWardRoom\b|setActiveThread\(" ui/src (non-test)
  CognitiveCanvas.tsx:42  canvas/agents.tsx:425  CrewRosterPanel.tsx:49  NewChatModal.tsx:26,29,49,65
  ChatsPanel.tsx:87,378  WorkBoard.tsx:248,864  BridgeNotifications.tsx:194  useStore.ts:740,743,838,1906,1917,2510
  deepLinkView.ts:80  stations.tsx:104  CompactApp.tsx:217  MobileShell.tsx:77,98  ThreadSidebar.tsx:662,678,758
rg -n "" ui/src/store/useStore.ts (read ranges)
  1906-1913 openAgentProfile clears notificationNavigation, sets agent, clears thread and pinnedAgent
  1917-1922 openGroupChatThread; 1928 closeAgentProfile; 2243-2255 minimizeAgentProfile
  2510-2532 openWardRoom; 1671 profilePanelPos {100,100}; 3243-3252 snapshot sets liveGeneration first;
  3301-3322 then the agents Map; 4253 window.__store
rg -n "" ui/src/components/profile/AgentProfilePanel.tsx (read ranges)
  1 React import (no useId); 23-34 ProfileTab incl. 'lessons'; 106 activeTab useState; 111-117 notification -> chat;
  186 agent; 359-364 lessons load; 366 if (!agentId || !agent) return null; 385-395 lessonsVisible, visibleTabs,
  effectiveTab; 398-419 root div (zIndex 27 at 411); 446-453 title spans; 671-694 Minimize/Close; 706-731 tabs;
  756 <ProfileChatTab agentId onArtifactOpen composerRef />; 774-776 Lessons tab
rg -n "textInputRef|composerRef|export function ProfileChatTab" ui/src/components/profile/ProfileChatTab.tsx
  105 composerRef?: Ref<HTMLDivElement>; 341 signature; 446 useRef<HTMLInputElement>; 1590, 1603; 2617; 2759
rg -n "" ui/src/components/profile/ProfileChatTab.tsx:1587-1592
  focus composer only when !chatsOpen and activeElement is body or null
rg -n "" ui/src/components/CognitiveCanvas.tsx:20-60   AgentRaycastLayer (not exported), handleClick 39-51
rg -n "" ui/src/canvas/agents.tsx:418-440              VRM onClick openProfile?.(agent.id)
rg -n "" ui/src/components/CrewRosterPanel.tsx:45-49,200-265   selector :49, onClickProfile :205-207, CrewRow div :252
rg -n "" ui/src/components/chats/NewChatModal.tsx:24-68        :49 one agent, :65 group, closeChats/onClose
rg -n "" ui/src/components/chats/ChatsPanel.tsx:356-380        :373 hostAgentId, :377 setChatThread, :378, :379 close()
rg -n "" ui/src/components/work/WorkBoard.tsx:860-868          :864 inside "Open conversation" button
rg -n "" ui/src/components/bridge/BridgeNotifications.tsx:150-203   :161-162 observer off; :187 hydrate; :193-201
rg -n "" ui/src/components/bridge/paletteCommands.ts            :8-13 PaletteCommand; :18-35; :41-52
rg -n "" ui/src/components/CommandPalette.tsx                   :20 listbox, :45 option, :50 onMouseDown run
rg -n "paletteOpen|buildPaletteCommands|runPaletteCommand|const agentsMap" ui/src/components/IntentSurface.tsx
  :84 agentsMap; :87 paletteOpen; :137-144 memo; :546-600 keys; :613-626 crew rows; :681-687 run; :2407 input
rg -n "" ui/src/deepLinkView.ts                                 :16 type-only hook; :26-36 targets; :48-56; :80
rg -n "applyDeepLinkView|HearingStatus|AgentProfilePanel" ui/src/App.tsx   :6, :39, :92-94, :121, :140
rg -n "" ui/src/entryRoute.ts                                   :9-12 substring routing
rg -n "PORT \?\? '\d+'|port:|baseURL" ui/*.config.ts            5187, 5189, 5197 fixed; others dynamic
rg -n "" ui/e2e/_helpers.ts:110-274                             installIssue1369Isolation, evidence fields
rg -n "" ui/playwright.issue1369.config.ts ui/vite.issue1369.config.ts   cloned shape
rg -n "Escape" ui/src/components (non-test)                     profile tree: AddParticipantPopover:103 (preventDefault),
  GroupChatHeader:147 (preventDefault), ProfileChatTab:683,704 (document), CallMenu:76 (document),
  LessonRecordings:286-288 (stopPropagation), ArtifactDrawer:322 (preventDefault+stopPropagation)
rg -n "\?raw" ui/src                                            pins on edited files listed in 5.3
rg -n "document\.activeElement|toHaveFocus" (profile, chats, AgentProfilePanel, ProfileChatTab tests)
  ProfileChatTab.test.tsx:100-119; AgentProfilePanel.test.tsx:86-88; ChatsPanel.test.tsx:139,335;
  ProfileChatTab.crewSession.test.tsx:320-321,447,527,531; LessonRecordings.test.tsx (5)
rg -n "" ui/src/components/profile/__tests__/ProfileLessonsTab.test.tsx:1-146   harness reused by 6.5
rg -n "" ui/src/__tests__/App.bf710.test.tsx:44-92              returnedTree anchor
rg -n "" ui/src/__tests__/AgentProfilePanel.ad1074a.test.tsx    :14 ProfileChatTab regex
rg -n "" ui/src/__tests__/IntentSurface.commandPalette.test.tsx :95-106 index-1 '>personnel'
rg -n "" ui/src/components/perception/HearingStatus.tsx:28-43,183   corners, stack offset, z 999
gh issue view 1363                                              OPEN; slice 1 text quoted in section 23
rg -n "PointerMissed" ui/node_modules/@react-three/fiber/dist/events-5a94e5eb.esm.js   (2026-12-03, fiber 9.5.0)
  :823-830 a click with no hits calls pointerMissed, then Canvas.onPointerMissed; rg -n onPointerMissed ui/src (non-test): empty
rg -n "canvas picking" ui/e2e/conversation-viewport.spec.ts   (2026-12-03)
  :1271 the 8 canvas-picking cases (instanced-mesh orb, real pixels); all 8 passed on the M3 code in the M4 gate (2026-12-03)
```

### Absence Verified (2026-12-02)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | No `hashchange` listener | `rg -n "hashchange\|location\.hash\|window\.location\.hash" ui/src` | `CompactApp.tsx:8` (comment), `App.tsx:93`, `main.tsx:31` | yes |
| 2 | No navigation module or destination type exists yet | Glob `ui/src/{navigation,components/ui}/**`; `rg -l "DestinationRef\|openDestination\|destinations" ui/src` | 0 files; 1 file, `WorkspaceFilesRail.tsx`, whose `focusDestinationRef` at `:139` is an unrelated local ref | yes (1a creates `components/ui/` first) |
| 3 | No People or Conversations destination | `rg -n "People\|Conversations" ui/src/components/bridge/stations.tsx`; station labels `rg -n "label: '\|title: '" stations.tsx` | 0; labels at `:54-59,103-203` | yes |
| 4 | `openWorkspace` has no production caller | `rg -n "openWorkspace" ui/src` | `useStore.ts:816` (type), `:2014` (definition) | yes |
| 5 | Nothing else sets the room's identity | `rg -n "activeProfileAgent\s*:\|activeProfileThreadId\s*:" ui/src` (non-test) | `useStore.ts:529,535,1666,1668,1908,1911,1919,1920,1928,2254`; `profileThreadResolution.ts:14` (a parameter) | yes: the eight calls in section 1 are every opener |
| 6 | Port 5195 is free | `rg -n "51\d\d\|52\d\d\|port:" ui/{playwright,vite}.*.config.ts`; 1a section 13 | 5187, 5189, 5197; 1a uses 5193; the others choose a free port at run time | yes |
| 7 | No test pins the lines this slice edits beyond those named | `rg -n "textInputRef\|useRef<HTMLInputElement>\|composerRef" ui/src` (tests); `rg -n "zIndex: '?27\|z-index: 27" ui` | 0; only `AgentProfilePanel.tsx:411` | yes |
| 8 | No test would break on the new `h2` or region | `rg -n "getByRole\('(heading\|region)'" ui` | every hit is named, or scoped to another component (`LiveToolProgress.test.tsx:177` renders that component alone; `crew-session-live-refresh.spec.ts:477` is scoped to the band). 11 test files render `AgentProfilePanel` (`rg -c "<AgentProfilePanel" ui/src` gives 12 files, one of them `App.tsx`), and all 11 are in the M2 or M3 gate. | yes |

---

## 25a. Drift table

### Against the 2026-11-28 verification (`prompts/_hxi_verify_answer.md`, at `3e286500`)

| Anchor (2026-11-28) | At `b4e3e196` | Status |
|---|---|---|
| `CognitiveCanvas.tsx:42` | `:42` | held |
| `canvas/agents.tsx:425-436` | `:425` getter, `:436` call | held |
| `CrewRosterPanel.tsx:49` | `:49` selector; the call is at `:206` | held (call site named) |
| `NewChatModal.tsx:49,:65` | `:49`, `:65` | held |
| `ChatsPanel.tsx:378` | `:378` | held |
| `WorkBoard.tsx:864` | `:864` | held |
| `BridgeNotifications.tsx:187-201`, `:194` | `:187` hydrate, `:193` setChatThread, `:194` open, `:195-201` record | held |
| `useStore.ts:1905,1916` (clearing `notificationNavigation`) | `:1907`, `:1918` (actions at `:1906`, `:1917`) | moved (+2) |
| `useStore.ts:2508-2530` `openWardRoom` | `:2510-2532` | moved (+2) |
| `useStore.ts:2012` `openWorkspace` | `:2014` | moved (+2); still no caller |
| `deepLinkView.ts:29-36`, `:80` | same | held |
| `App.tsx:90-92` (hash read once) | `:92-94` | moved (+2) |
| `App.tsx:119` (`AgentProfilePanel`) | `:121`; `<HearingStatus />` added at `:140` | moved |
| `paletteCommands.ts:18,20-33` | same | held |
| `CommandPalette.tsx:20-46` | same | held |
| `AgentProfilePanel.tsx:353` ("unmounted when closed") | `:366` returns `null`; the component stays mounted | **changed**: the line moved, and the claim was imprecise (problem 4) |
| `AgentProfilePanel.tsx:411` (z 27) | `:411` | held |
| `AgentProfilePanel.tsx:25` (tabs) | `:23-34`, now 8 tabs with `lessons` | changed (AD-1378) |
| `ProfileChatTab.tsx:144` (`renderMessageBodyWithArtifacts`) | `:184` | moved (1a F3) |
| `IntentSurface.tsx:1032-1038` (Crew pill) | `:1030-1038` | held |
| `CompactApp.tsx:213` | `:217` | moved (+4; AD-1378 hearing lifecycle) |
| `MobileShell.tsx:66-108` | `:77,98` inside the range | held |
| `test/setup.ts:40` (WebSocket deleted) | `:40` | held |
| `_helpers.ts:122-274` | same | held |
| `hashchange` listener: none | none (absence 1) | held |
| People / Conversations destinations: none | none (absence 3) | held |
| The outline's `wardroom` destination kind | not built in slice 1 (section 2) | **changed by decision** |
| The outline's "unknown agent is a no-op" | refined: no-op after the first non-empty roster (S1-D3) | **refined** |

### Against the AD-1202 slice 1a prompt (revised 2026-12-02 at `b4e3e196`)

| 1a statement | Slice 1 reading |
|---|---|
| Section 16: `useOverlayLifecycle` and `closedSurfaceProps` | `useOverlayLifecycle` used; `closedSurfaceProps` not needed (the room renders `null`) |
| Section 16: "unmount while open returns focus (the crew room unmounts on close)" | **Corrected**: the room renders `null` while mounted. Slice 1 relies on the "becomes closed" row (1a tests 6.6-2, 6.6-4, 6.6-5). |
| Section 16: `z.room` is 27 | used, value unchanged |
| Section 16: `Button`, `IconButton` "if the slice adds a control" | slice 1 adds no control |
| Section 16: `BRIDGE_LAUNCHER_ID` as a fallback | not used (no fallback, S1-D6, F19) |
| Section 16: AD-1308 owns "open the room, then close or inert the Bridge" | slice 1 closes nothing (S1-D8). The order passes to slice 2. |
| Section 16 and F6, F13: "slice 1's room migration inherits" the Lessons dialog and sizes | **Reassigned** (S1-D9): F13 to slice 2, F6 to the AD-1202 Dialog slice |
| F12 (hearing block over the Bridge) | slice 2, together with F16 |
| D14 (hearing fixture) | reused in the slice 1 spec |
| Section 13: port 5193 | slice 1 uses 5195 |
| Section 11: 1a leaves `deepLinkView.ts` and the palette alone | slice 1 also leaves `deepLinkView.ts` alone. It edits only the palette memo in `IntentSurface.tsx`, outside 1a's launcher region. |

---

## 26. Execution instructions (the highest-risk constraints, restated)

1. Start only after 1a is merged, and only after M0 passes. On any drift beyond line shifts, stop.
2. In `BridgeNotifications.tsx`, change exactly one call and the import. The record must still follow the open (section 8).
3. In `AgentProfilePanel.tsx`, every new hook goes above `:366`, and the target effect goes before the lifecycle call.
4. Edit no existing assertion. A red existing test is a finding: return it.
5. Run browser specs only through `playwright.ad1308.config.ts` and the other isolated configs. Never touch `D:\ProbOS\ui\dist` and never restart the vessel.
