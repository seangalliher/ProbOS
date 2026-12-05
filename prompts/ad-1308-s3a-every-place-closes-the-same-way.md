# AD-1308 slice 3a: every place closes the same way (Conversations, Crew, the Ward Room and Ship's Records on the one lifecycle; focus back after inner layers; 24 px stage tabs)

**One line.** Conversations, the crew roster, the Ward Room and Ship's Records adopt the overlay lifecycle the Bridge and the quarters already use: focus moves into the place when it opens, Escape from inside closes it, and focus returns to the control that opened it or, when that control is gone, to the band item that names the place. The quarters' inner layers (task forms, revision notes, avatar editor, the New Chat pickers) return focus to their opener when they close. The stage tabs reach 24 px.

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-05

| | |
|---|---|
| Issue | #1363 (AD-1308), program #1360. The PR says `Refs #1363.` and closes nothing (slices 3b to 3d remain). |
| Plan | `prompts/ad-1308-s3-plan-shells-layout-and-rooms.md` (the cut, the order, the slice-wide decisions S3-D1 to S3-D12, the drift table and follow-ups F74 to F83). |
| Status | Ready to build. Nothing must merge first: 2a (`8f306eff`, #2052) and 2b (`449b0cbe`, #2054) are in `main`. M0 fails closed. |
| Verified against | `40fafc432d7283e6b47438323086b15e09feeeff` (merge of #2059), 2026-12-05, Read, Grep, Glob and `git` only. No test, build or install was run. |
| Numbering | No new number. AD ceiling **AD-1419** (`scripts/ad_ceiling.py`, 2026-12-05, GitHub issue titles, 1658 issues, not truncated; next AD-1420). No BF. Follow-ups continue at F74 (#2034 holds F1 to F73). |
| Estimated tests | **44 new Vitest cases** in 11 new files. **1 changed assertion** (5.5). **1 isolated Playwright spec**: 6 tests x 3 viewports. |
| Scope | UI only. No backend call, store field, persisted key, dependency or CSS file. |

---

## 0. The slice (quotable)

> AD-1308 slice 3a makes every place close the same way.
>
> **Conversations, Crew, the Ward Room and Ship's Records** now behave like the Bridge and a crew member's quarters: when one opens, keyboard focus moves into it; Escape pressed inside it closes it; focus then returns to the control that opened it, or to the band item that names the place (to **Navigate** below 900 px, to **Conversations** for the Ward Room). Escape pressed anywhere else no longer closes Ship's Records.
>
> **Inside the quarters**, closing a form or picker (a new task, a template, a voice or avatar revision note, the avatar editor, New Chat) puts focus back on the control that opened it, so the next Escape closes the quarters.
>
> **The stage tabs** (CANVAS, SYSTEM, WORK, BILLS) are 24 px tall and say which one is selected.
>
> **Not in 3a:** the compact and mobile shells (3b), the remembered layout and the indicators' clearance (3c), group-room links and new destination kinds (3d), Settings (AD-1312).

---

## 1. Problem (anchors read at `40fafc43`)

1. **Four places have no lifecycle (2a F25).** Opening them does not move focus; Escape does nothing or acts globally; focus is not returned.
   - Conversations: `ChatsPanel.tsx` mounts on open (`if (!open) return null;` `:266`), root `:389-412`. It hand-rolls an opener capture and returns focus on its Close only (`launcherOpenerRef` and `dismissLauncher`, `:106-115`; Close `:460-469` calls it at `:463`). No Escape.
   - Crew: `CrewRosterPanel.tsx` mounts on open (`:89`), root `:108-127`, Close is `IconButton label="Close crew roster"` (`:154-163`). No Escape.
   - Ward Room: `WardRoomPanel.tsx` is always mounted, `closedSurfaceProps(open)` on its root (`:267`). Its Close is a `span` with `onClick` (`:317-319`): no keyboard path at all.
   - Ship's Records: `KnowledgeBrowserPanel.tsx` mounts on open (`:76`), root `:107-124`. A `window` keydown listener closes it on **any** Escape, with no `defaultPrevented` check (`:67-74`), so one Escape aimed at the open Navigate list also closes Ship's Records (2b section 8, `prompts/ad-1308-s2b-the-navigation-band.md:394`).
2. **Focus falls to `body` after an inner layer of the quarters closes (2a F64).** The focused control unmounts with the layer, so the next Escape reaches neither the layer's parent nor the quarters. Sites: the create-task form and template picker (`ProfileWorkTab.tsx:292-343`, `:346-356`; the "+ Create Task" button `:294` is itself replaced while the form is open), the voice revision note (`ProfileInfoTab.tsx:99,710,743`), the avatar editor and revision note (`CrewAvatarPopout.tsx:100,119,271,378-387,532,580`), New Chat from an empty room (`EmptyChatAddPeople.tsx:26,38,64`) and from the group header (`GroupChatHeader.tsx:35,346`). `ChatsPanel`'s own New Chat already refocuses its launcher (`:826-828`).
3. **The stage tabs are 18 px tall (2b F67).** Raw `button`s, `fontSize: 9`, `padding: '3px 8px'` (`ViewSwitcher.tsx:48-67`); 2b measured 53.7x18.0 at 1440 (2b section 9). The selected tab is shown by colour only.

---

## 2. Solution

- **The one lifecycle, four more consumers.** Each of the four places calls 1a's `useOverlayLifecycle` (`components/ui/overlay.ts:60`) with its open flag, its store close action, its root as container (made focusable with `tabIndex={-1}`) and a `fallbackFocus` that reads the band. Its root takes the hook's `onKeyDown`. Ship's Records' `window` listener goes.
- **The band names its anchors.** `components/shell/navAnchors.ts` (new, small): the id of each band item and of **Navigate**, and `navFocusTarget(id)`, the live lookup the four fallbacks use. `ShipNav.tsx` sets the ids.
- **Inner layers return focus.** `overlay.ts` gains `useFocusReturnOnClose(open, fallback)`: when a layer closes and focus fell to `body`, focus the layer's opener, read live through a ref. Seven call sites; their own Escape handlers are untouched (2a S2-D6).
- **Stage tabs** become 1a's `Button` with their existing look and `aria-pressed`.

Heavier designs rejected:

| Rejected | What it would add | Why 3a does not need it |
|---|---|---|
| A focus manager or layer stack in the store | A new registry and store state | The capture-phase plus `defaultPrevented` order (2a S2-D6) and the one lifecycle already give innermost-first. Four consumers do not justify a manager (#1363: "do not create a new state store"). |
| `role="region"` landmarks on the four panels | Named landmarks | 16 existing cases assert `queryByRole('region')` is null with no name (absence 4); a landmark per panel is a separate accessibility change. |
| Converting every control in the four panels to 1a primitives | Keyboard paths for tabs and rows | #1363: "No one-shot mass conversion of every panel". 3a converts only the Ward Room's Close, the one control without a keyboard path that closes a place. |
| Moving the inner layers onto `useOverlayLifecycle` | Focus moved on open, opener capture | Several layers autofocus their first field (`ProfileWorkTab.tsx:311`); capturing the opener after that focus finds the field, not the opener. The opener read live through a ref is the reliable anchor. |
| Fixing the room-menu half of 2b `:394` | A containment test in three capture listeners | The menus must keep taking Escape aimed at the composer (innermost-first, 2a S2-D6), so containment would need the room's root in `ProfileChatTab`. The case needs a room menu and the Navigate list open at once; nothing is lost. Recorded as F76. |

---

## 3. Decisions (3a-specific; the slice-wide ones are in the plan, S3-D1 to S3-D12)

| # | Decision | Reason |
|---|---|---|
| S3a-D1 | **Conversations, Crew, the Ward Room and Ship's Records each call `useOverlayLifecycle` once**: `open` = their flag; `onClose` = their store close action (`closeChats`, `closeCrewManifest`, `closeWardRoom`, `closeKnowledgeBrowser`); `containerRef` = their root, which gets `tabIndex={-1}`; no `initialFocusRef` (the root takes focus); `closeOnEscape` default true; `fallbackFocus` = `() => navFocusTarget(<id>)` with `crew`, `conversations`, `knowledge` and `null` (Ward Room). The root carries `onKeyDown={lifecycle.onKeyDown}`. The hook call sits above each component's early `return null`. | #1363 acceptance: "Focus, hit-testing, stacking, dismiss, and optional pinning have one tested contract". It is the contract the Bridge (`BridgePanel.tsx:321`) and the quarters (`AgentProfilePanel.tsx:384-392`) already have. |
| S3a-D2 | **Ship's Records closes on Escape only from inside it.** Its `window` listener (`KnowledgeBrowserPanel.tsx:67-74`) is removed. One existing assertion changes (5.5). | One contract for every place. It fixes the Records half of 2b `:394`: the band's handler and Records' no longer see the same Escape. At 390 and 768 px its Close is off-screen (F74), but focus is inside it from the moment it opens, so Escape still leaves it, and the band's other places close it through 2a's host. |
| S3a-D3 | **Band anchors.** Every band item has an id: `hxi-nav-crew`, `hxi-nav-work`, `hxi-nav-knowledge`, `hxi-nav-settings`; Conversations keeps `hxi-conversations` (2a's `CONVERSATIONS_LAUNCHER_ID`). **Navigate** has `hxi-nav-more`. `navFocusTarget(id)` returns the item's element, else **Navigate**'s, else Conversations', else `null`; `navFocusTarget(null)` returns Conversations'. | APG dialog guidance: when the invoker is gone, return focus to an element that supports the workflow (the place's own name; below 900 px the folded list's toggle). Conversations is always rendered (2b), so the chain ends there. |
| S3a-D4 | **The Ward Room's Close becomes `IconButton label="Close Ward Room"`** with the same glyph (`<Close size={16} />`), colour and `onMouseDown` stop. Its fallback is Conversations (2b S2b-D13: the Ward Room's group threads are listed there). | F25: today it has no keyboard path. |
| S3a-D5 | **Conversations drops its hand-rolled focus return** (`launcherOpenerRef`, `dismissLauncher`, `:106-115`); Close calls `close` and the lifecycle returns focus. The AD-931 case (`ChatsPanel.test.tsx:129-141`) must pass unchanged. | One owner of focus return per surface. |
| S3a-D6 | **Inner layers of the quarters return focus** through `useFocusReturnOnClose(open, () => openerRef.current)` at the seven sites of 4.5. The layers' Escape handlers, autofocus and styles do not change. | F64. The opener ref is read at close time, so a re-mounted "+ Create Task" button (`ProfileWorkTab.tsx:292-302`) is found. |
| S3a-D7 | **Stage tabs** become `Button` with the existing style object and `aria-pressed={mainViewer === tab.key}`. `placement` roots are unchanged. | F67 (WCAG 2.2 SC 2.5.8); selection in the accessibility tree (WCAG 1.3.1). Band height stays 24 px (S2b-D1), so its bottom stays at 36. |
| S3a-D8 | **F22 closes without a change.** `useStageFallback` keeps writing `mainViewer: 'work'` when the Kanban tab disappears (`ViewSwitcher.tsx:6-19`). | Deriving the visible stage instead would make the board jump back to Kanban whenever a build starts, a stage change nobody chose. The only subscriber that must tell the write apart is 2a's host, which already does in one line (`host.ts:119`). |
| S3a-D9 | **F24 is answered without a change.** Closing or minimizing the quarters never ends a call: neither action writes `meeting_active` (`useStore.ts:1928,2243-2255`), and only the Start/End call controls do (absence 2). The Captain's call audio stops with the quarters (`useMeetingVoice` lives in `ProfileChatTab.tsx:1164`); reopening the quarters shows the call. Case 6.11 pins it. No surface outside the quarters shows that a call continues (F75). | Evidence, not a redesign; whether ✕ should offer to end the call is a product question for the calls owner (F75). |
| S3a-D10 | **No landmark roles.** The four roots get no `role` and no `aria-label`. | Absence 4. |

**Captain conditions:** none (presentation and accessibility inside #1360; no control weakened, no authority changed). **The one he is most likely to overrule:** S3a-D2 (Escape outside Ship's Records no longer closes it). Reverting it is one listener.

---

## 4. Contracts

### 4.1 `components/ui/overlay.ts` (addition)

```ts
/** AD-1308 S3a (F64): focus return for an inner layer whose host stays mounted. When `open` goes from true to false and
 *  focus is on `body` (the focused control unmounted with the layer), focus `fallback()`, read at that moment, if it is
 *  connected and not inside `[inert]`. It never moves focus on open, on unmount, or when focus is elsewhere. */
export function useFocusReturnOnClose(open: boolean, fallback: () => HTMLElement | null): void;
```

- A ref holds the previous `open` (initial value: the first `open`). A second ref holds the latest `fallback`, updated in a layout effect with no dependency array (the pattern of `latestFallback`, `overlay.ts:64-71`).
- A `useLayoutEffect` keyed on `[open]` runs in its **body** (never a cleanup, `overlay.ts:44-53`): if the previous value was true and `open` is false and `document.activeElement` is `null` or `document.body`, it focuses the fallback under the stated conditions. Then it stores `open`.
- No cleanup moves focus, so an unmount (the quarters closing over an open form) leaves focus to the quarters' own lifecycle.

### 4.2 `components/shell/navAnchors.ts` (new)

```ts
import { CONVERSATIONS_LAUNCHER_ID } from '../../navigation/host';
import type { ShipDestinationId } from '../../navigation/shipDestinations';

export const NAV_MORE_ID = 'hxi-nav-more';
/** `conversations` -> CONVERSATIONS_LAUNCHER_ID ('hxi-conversations'); every other id -> `hxi-nav-${id}`. */
export function navItemId(id: ShipDestinationId): string;
/** S3a-D3: the item, else Navigate, else Conversations, else null; `null` asks for Conversations. Reads `doc` (default `document`) live. */
export function navFocusTarget(id: ShipDestinationId | null, doc?: Document): HTMLElement | null;
```

### 4.3 `components/shell/ShipNav.tsx`

- `destinationItem` sets `id={navItemId(destination.id)}` on every item. The Conversations spread keeps its `data-testid` and `title`; its `id` now comes from `navItemId('conversations')`, which equals `CONVERSATIONS_LAUNCHER_ID`, so the import of that constant moves into `navAnchors.ts` if it becomes unused here.
- The `Disclosure` gets `id={NAV_MORE_ID}` (`Disclosure` passes `...rest` to `Button`, `Disclosure.tsx:13-16`).
- Nothing else changes: forms, widths, the list, the badge, Escape and outside clicks (S2b-D2 to D4).

### 4.4 The four places

| Place | File, hook placement | Root (container) | `fallbackFocus` | Other change |
|---|---|---|---|---|
| Conversations | `chats/ChatsPanel.tsx`, above `:266` | `:389` (`data-testid="chats-panel"`), `ref`, `tabIndex={-1}`, `onKeyDown` | `navFocusTarget('conversations')` | Remove `:106-115`; Close `onClick={close}` (`:463`). |
| Crew | `CrewRosterPanel.tsx`, above `:89` | `:109`, `ref`, `tabIndex={-1}`, `onKeyDown`, `data-testid="crew-roster-panel"` (new; none exists) | `navFocusTarget('crew')` | none |
| Ward Room | `wardroom/WardRoomPanel.tsx`, with the other hooks | `:267` (`data-testid="wardroom-panel"`), `ref`, `tabIndex={-1}`, `onKeyDown`; `closedSurfaceProps(open)` stays | `navFocusTarget(null)` | Close `span` `:317-319` becomes S3a-D4's `IconButton`. |
| Ship's Records | `KnowledgeBrowserPanel.tsx`, replacing `:67-74`, above `:76` | `:108` (`data-testid="knowledge-browser-panel"`), `ref`, `tabIndex={-1}`, `onKeyDown` | `navFocusTarget('knowledge')` | The `window` listener is gone. |

A `tabIndex={-1}` root takes focus but is not a Tab stop, so the roster's Tab order from its root is still Close, ALL, then the chips (`CrewRosterPanel.keyboard.ad1308s2b.test.tsx:82-86`).

### 4.5 The inner layers (F64)

| Layer | File | `open` | Opener ref on |
|---|---|---|---|
| Create task | `profile/ProfileWorkTab.tsx` | `showCreate` | "+ Create Task" (`:294`) |
| Template picker | same | `showTemplatePicker` | "From Template" (`:298`) |
| Voice revision note | `profile/ProfileInfoTab.tsx` | `showRevisionInput` (`:99`) | its toggle (`:710`) |
| Avatar editor | `profile/CrewAvatarPopout.tsx` | `editorOpen` (`:100`) | the toggle that calls `setEditorOpen((v) => !v)` (`:271`) |
| Avatar revision note | same | `revisionOpen` (`:119`) | its toggle (`:532`) |
| New Chat, empty room | `profile/EmptyChatAddPeople.tsx` | `pickerOpen` (`:26`) | the button at `:38` |
| New Chat, group header | `profile/GroupChatHeader.tsx` | `pickerOpen` (`:35`) | the control that opens it (locate with `grep -n "setPickerOpen" GroupChatHeader.tsx`) |

Each site adds one `useRef<HTMLButtonElement>(null)`, the `ref` on its opener and one `useFocusReturnOnClose(<open>, () => <ref>.current)`. Hooks go with the component's other hooks, above any early return.

### 4.6 `components/ViewSwitcher.tsx`

The `tabs.map` body (`:48-67`) renders `<Button key={tab.key} aria-pressed={mainViewer === tab.key} onClick={...unchanged} style={{ ...the same object }}>{tab.label}</Button>`. The `rootStyle` (`:42-44`), `useStageFallback` and `return null` on canvas are unchanged.

### 4.7 What 3a consumes (M0 checks each; fail closed)

| Anchor (read at `40fafc43`) | Form |
|---|---|
| 1a lifecycle | `useOverlayLifecycle({ open, onClose, containerRef, initialFocusRef?, fallbackFocus?, closeOnEscape? })` returns `{ onKeyDown }` (`overlay.ts:3-18,60-113`); `restoreFocus` focuses the opener if connected and not inert, else `fallbackFocus()` (`:29-38`) |
| 2a | `CONVERSATIONS_LAUNCHER_ID = 'hxi-conversations'` (`navigation/host.ts:34`); `installShellHost` installed in `App.tsx:105-107` |
| 2b | `ShipNav` (`components/shell/ShipNav.tsx:31-164`), `SHIP_NAV_WIDE_MIN = 900` (`:17`), `destinationItem` (`:79-103`), `Disclosure` (`:128-137`); `ShipDestinationId` (`navigation/shipDestinations.ts:11`) |
| 1a primitives | `Button` with 24 px minimum (`ui/Button.tsx:66-85`), `IconButton` (`ui/IconButton.tsx`), `Disclosure` passes `...rest` (`ui/Disclosure.tsx:13-21`) |
| Ports | 5173, 5187, 5189, 5191, 5193, 5195, 5197, 5199 and 5201 are taken (absence 6), and 5205 is reserved by the drafted slice 2c prompt (`prompts/ad-1308-s2c-a-click-on-empty-canvas-closes-the-room.md:293`); 3a uses **5203**. M0 re-greps `ui/*.config.ts` for 5203. |

---

## 5. Implementation sections

### Section 1 (M1): the anchors and the primitives
New: `components/shell/navAnchors.ts`; tests 6.1, 6.2, 6.8. Changed: `components/ui/overlay.ts` (4.1), `components/shell/ShipNav.tsx` (4.3), `components/ViewSwitcher.tsx` (4.6).

### Section 2 (M2): the four places
Changed: `chats/ChatsPanel.tsx`, `CrewRosterPanel.tsx`, `wardroom/WardRoomPanel.tsx`, `KnowledgeBrowserPanel.tsx` (4.4); the 5.5 assertion. New tests: 6.3, 6.4, 6.5, 6.6, 6.9, 6.10.

### Section 3 (M3): the inner layers and the call pin
Changed: the five files of 4.5. New tests: 6.7, 6.11.

### Section 4 (M4): the browser spec
Section 9.

### 5.5 Pin changes (update, never delete; record the reason inline)

| File | Today | After | Reason (write it as a comment on the case) |
|---|---|---|---|
| `src/__tests__/Ad562KnowledgeBrowserPanel.test.tsx:151-157` (`ESC keypress closes the panel`) | `fireEvent.keyDown(window, { key: 'Escape' })` | `fireEvent.keyDown(screen.getByTestId('knowledge-browser-panel'), { key: 'Escape' })` | `// AD-1308 S3a (S3a-D2): Escape closes Ship's Records from inside it, as every other place; a window-wide Escape no longer does.` |

No other existing assertion changes. Any other failure is a finding: stop and return.

---

## 6. Vitest tests (named cases)

Each file restores the store, `innerWidth` and `localStorage` it touches (enumerate `localStorage` with `length` and `key(i)`, not `Object.keys`, F70).

### 6.1 `components/ui/__tests__/overlay.focusReturn.ad1308s3a.test.tsx` (4)
1. `closing a layer with focus on body focuses the fallback`.
2. `focus that is not on body is left where it is`.
3. `unmounting while open moves nothing`.
4. `opening moves nothing, and a disconnected or inert fallback is not focused`.

### 6.2 `components/shell/__tests__/navAnchors.ad1308s3a.test.tsx` (4)
1. `at 900 px and above every band item carries its id, and Conversations keeps hxi-conversations`.
2. `below 900 px Navigate carries hxi-nav-more and the folded items exist only while the list is open`.
3. `navFocusTarget prefers the item, then Navigate, then Conversations, then null`.
4. `navFocusTarget(null) is Conversations`.

### 6.3 `components/chats/__tests__/ChatsPanel.lifecycle.ad1308s3a.test.tsx` (5)
1. `opening Conversations moves focus to its root`.
2. `Escape inside closes it; an Escape already prevented does not`.
3. `Escape on a control outside the panel does not close it`.
4. `Escape returns focus to the control that opened it`.
5. `with its opener gone, focus goes to hxi-conversations`.

### 6.4 `components/__tests__/CrewRosterPanel.lifecycle.ad1308s3a.test.tsx` (4)
1. `opening the roster moves focus to its root, and Tab then reaches Close, ALL and the first chip`.
2. `Escape inside closes the roster`.
3. `with its opener gone, focus goes to hxi-nav-crew at 1440 and to hxi-nav-more at 390`.
4. `closing while focus is outside the roster does not move focus`.

### 6.5 `components/wardroom/__tests__/WardRoomPanel.lifecycle.ad1308s3a.test.tsx` (5)
1. `Close is a button named Close Ward Room with a 24 px minimum`.
2. `opening moves focus to the root; the closed root is inert and is not focused`.
3. `Escape inside closes it and returns focus to the opener`.
4. `a reply typed in the open thread survives a close and a reopen` (the panel stays mounted).
5. `with its opener gone, focus goes to hxi-conversations`.

### 6.6 `src/__tests__/KnowledgeBrowserPanel.lifecycle.ad1308s3a.test.tsx` (5)
1. `opening Ship's Records moves focus to its root`.
2. `Escape inside closes it`.
3. `an Escape dispatched on window no longer closes it` (S3a-D2).
4. `an Escape already prevented inside does not close it`.
5. `with its opener gone, focus goes to hxi-nav-knowledge at 1440 and hxi-nav-more at 390`.

### 6.7 `components/profile/__tests__/innerLayers.focusReturn.ad1308s3a.test.tsx` (7)
One case per row of 4.5: open the layer from its opener, close it by its own Escape (the template picker by Cancel; the avatar editor by its Cancel), assert the opener (the live element for "+ Create Task") has focus.
1. `create task`. 2. `template picker`. 3. `voice revision note`. 4. `avatar editor`. 5. `avatar revision note`. 6. `New Chat from an empty room`. 7. `New Chat from the group header`.

Reuse each component's existing test harness (`ProfileWorkTab.test.ts`, `ProfileInfoTab.*.test.tsx`, `CrewAvatarPopout.editor.test.tsx`, `EmptyChatAddPeople.test.tsx`, `GroupChatHeader.test.tsx`) for mocks and props; locate them by Glob.

### 6.8 `src/__tests__/ViewSwitcher.targets.ad1308s3a.test.tsx` (3)
1. `each tab is a button with a 24 px minimum and its existing font size and padding`.
2. `the current stage's tab is aria-pressed true and the others false`.
3. `the fixed placement keeps its root style` (`position: fixed`, `top: 12`, `left: 12`, `zIndex: 25`).

### 6.9 `components/shell/__tests__/escapeLayers.ad1308s3a.test.tsx` (2, crossing)
Render the real `ShipNav` and `KnowledgeBrowserPanel` at 390 px.
1. `with Ship's Records open, Escape in the open Navigate list closes only the list` (Records open, focus on Navigate).
2. `Escape inside Ship's Records closes it and leaves the band as it was`.

### 6.10 `navigation/__tests__/hostLifecycle.ad1308s3a.test.tsx` (3, crossing: band, host, lifecycle)
Render `ShipNav`, `CrewRosterPanel`, `KnowledgeBrowserPanel` with `installShellHost` installed as `App.tsx:105-107` does.
1. `Crew then Knowledge from the band: the host closes the roster and focus is inside Ship's Records`.
2. `at 1440, Escape in Ship's Records returns focus to the Knowledge item`.
3. `at 390, Knowledge chosen in the Navigate list, then Escape: focus is on Navigate`.

### 6.11 `store/__tests__/roomClose.call.ad1308s3a.test.ts` (2)
With a thread whose `metadata.meeting_active` is true and `fetch` spied:
1. `closeAgentProfile leaves the call's flag and makes no request`.
2. `minimizeAgentProfile leaves the call's flag and makes no request`.

---

## 7. What jsdom proves and what only a browser proves

| Property | jsdom | Browser (section 9) |
|---|---|---|
| Focus on open, Escape, return and fallback | yes (6.3 to 6.6, 6.10) | specs 1 and 3 |
| One Escape, one layer (band versus Records) | yes (6.9) | spec 2 |
| Inner layers return focus | yes (6.7) | spec 4 (the create-task form) |
| 24 px stage tabs, no overlap in the band | inline styles (6.8) | spec 5 measures |
| Records at 390 and 768 | no | spec 6 (Escape leaves it; the Close's rect is reported, F74) |

---

## 8. Hazards

- **React's focus restoration.** Focus moves only in layout-effect bodies (`overlay.ts:44-53`). `useFocusReturnOnClose` follows the same rule; 6.1-1 fails if it runs in a cleanup.
- **The host and two lifecycles in one commit.** Opening Knowledge with the roster open: the host closes the roster in the same commit (2a S2-D2). The roster's unmount restore runs first and moves nothing (focus is on the band item, not in the roster); Records' open then focuses its root. 6.10-1 pins it.
- **Global type-to-focus.** `App.tsx:55-68` routes printable keys to the command bar when focus is not in an input. A focused panel root is not an input, so typing behaves as when nothing was focused. No change.
- **Ward Room drafts.** Its composers keep their text in component state (`WardRoomThreadDetail.tsx:63`, `WardRoomThreadList.tsx:15-16`, `ChatInput.tsx:15`); the panel stays mounted when closed, so an Escape close loses nothing (6.5-4).
- **Ward Room mention list.** `ChatInput.tsx:17` keeps a mention query and has no Escape of its own (absence 7), so Escape with a mention list open closes the Ward Room; the text is kept. F78.
- **2b's band spec** measures the stage tabs report-only (2b section 9); after 3a they are 24 px. It asserts nothing about their size, so it stays green; M4 runs it.
- **Specs that press Escape** (Grep `Escape` over `ui/e2e`, 23 hits in 7 files): 1a's, 1b's, slice 1's, 2a's and 2b's isolated specs; `conversation-viewport.spec.ts:958,1613`, which close the quarters' artifact drawer (its own handler, `ArtifactDrawer.tsx:321-326`; the quarters are untouched by 3a); and `approval-ui.spec.ts:607` (default config, not run here). None presses Escape in the four places. M4 runs every isolated one.

---

## 9. The browser spec (`ui/e2e/ad1308s3a-lifecycle.spec.ts`)

**Config pair.** `ui/playwright.ad1308s3a.config.ts` and `ui/vite.ad1308s3a.config.ts`, cloned from 2b's pair (`playwright.ad1308s2b.config.ts`, `vite.ad1308s2b.config.ts`), byte for byte except: env `PROBOS_AD1308S3A_PORT`, default **5203**, and its error text; `testMatch: 'ad1308s3a-lifecycle.spec.ts'`; `outputDir: './test-results/ad1308s3a'`; the vite config name in `webServer.command`. Kept: `host: '127.0.0.1'`, `strictPort: true`, `proxy: {}`, `workers: 1`, `retries: 0`, `reuseExistingServer: false`, `serviceWorkers: 'block'`, projects `w390` (390x844), `w768` (768x1024), `w1440` (1440x1000), Chromium, `isMobile: false`, `hasTouch: false`. 2b's `testMatch` does not match the new spec (absence 6).

**Setup.** Copy 2b's built spec (`e2e/ad1308s2b-band.spec.ts`): `assetPaths()` (`:65`), `missingDependencyFiles()` (`:83`) in the warm-up `beforeAll`, `fixtures()` (`:159`, its 24 keys; hearing answers `{ "agents": [], "input": null }` throughout) and the `installIssue1369Isolation` call (`:216`). Add keys only from `evidence.deniedHttp`, never a prefix. After every test assert `escapedHttp`, `escapedSockets` and `browserErrors` are each `[]` (as `:229`).

1. **`each place opened from the band takes focus, closes on Escape and returns focus to the band`.** For Crew, Conversations and Knowledge in turn: activate the band item by keyboard (at `w390` and `w768`, through Navigate); `document.activeElement` is inside the place's root (`crew-roster-panel`, `chats-panel`, `knowledge-browser-panel`); press Escape; the root is gone and focus is on `#hxi-nav-<id>` (`#hxi-conversations` for Conversations) at `w1440`, on `#hxi-nav-more` at the narrow widths (Conversations: `#hxi-conversations` at every width).
2. **`Escape aimed at the band leaves Ship's Records open`.** Open Knowledge. At `w390`/`w768`, focus Navigate, open the list, press Escape: the list is closed, Records is open, focus is on Navigate. At `w1440`, focus the Crew item and press Escape: Records is open.
3. **`the Ward Room closes by keyboard`.** Open the Ward Room through the palette with 2b spec 6's channel fixtures. Focus is inside `wardroom-panel`. Tab to `Close Ward Room` (at most 12 presses), press Enter: `#wardroom-panel` has `inert`, and focus is on `#hxi-conversations`.
4. **`a closed task form returns focus, and the next Escape closes the quarters`.** Open Alpha's quarters by the palette, choose the Work tab, activate `+ Create Task`, type `x`, press Escape: the form is gone and `+ Create Task` is focused. Press Escape: the region `Alpha` is gone and `#hxi-conversations` is focused.
5. **`the stage tabs are 24 px and the band still has no overlap`.** On the Work stage (via the band): every stage tab is at least 24x24 (at `w390`/`w768` inside the open Navigate list); 2b spec 1's no-overlap and band-bottom (at most 40) checks pass.
6. **`Ship's Records can be left by Escape at every width`.** Open Knowledge, press Escape: it is closed. Report only: the `knowledge-close` rect and whether it lies inside the viewport (annotation and a file under the output folder; F74).

Screenshots are not committed.

---

## 10. Proof that nothing else moved

**On screen:** the four places take focus when opened and close on Escape from inside; focus returns to the band; Records ignores Escape aimed elsewhere; the Ward Room's ✕ is a button; forms inside the quarters hand focus back; the stage tabs are 24 px.

**Unchanged, and shown by:** every existing test except 5.5; 2a's and 2b's suites (`*.ad1308s2*.test.*`); the isolated configs `ad1308s2b`, `ad1308s2`, `ad1308`, `ad1202`, `ad1207` and `issue1369` in M4 (`issue1369`'s only failure stays its known baseline test at `conversation-viewport.spec.ts:387`, #2034 F35a).

---

## 11. What does not change (do not build)

- `navigation/host.ts`, `roomUrl.ts`, `destinations.ts`, `shipDestinations.ts`, `deepLinkView.ts`, `entryRoute.ts`, `App.tsx`, `IntentSurface.tsx`, `AgentProfilePanel.tsx`, `BridgePanel.tsx`, `BridgeNotifications.tsx`, `stations.tsx`.
- `SettingsPanel` (AD-1312), the other panels (Personnel, Metrics, Notebooks, Explorer, the Locker, MCP, the workstations, the workspace, the game, Approvals).
- The three in-room menu listeners (`ProfileChatTab.tsx:688,710`, `CallMenu.tsx:77`) (F76), `NewChatModal.tsx`, `CrewAvatarEditor.tsx`, `LessonRecordings.tsx`, `HearingStatus.tsx`, `CameraLiveIndicator.tsx`.
- `CompactApp`, `MobileShell`, `ThreadSidebar` (3b). The layout, the indicators and every persisted key (3c).
- No store field, persisted key, dependency, CSS file or backend call.

---

## 12. Data honesty

Focus and dismissal only. Nothing new is shown, counted or claimed.

---

## 13. Milestones (each a bounded Builder delegation)

Run everything from `ui/` in the build worktree. Never `D:\ProbOS\ui`, never `--outDir`, never the default `playwright.config.ts`; `npm ci` and Playwright only when the orchestrator says the host is free. `npx tsc -b` after every milestone.

| M | Builds | Focused gate (new + immediate consumers) |
|---|---|---|
| M0 | nothing | Section 25's commands re-run at the build base; every row of 4.7 and every anchor of section 1 holds, or stop and return the drift. `git diff --stat 40fafc43 HEAD -- ui` lists only files outside 3a's footprint, or each moved anchor is re-read and reported. |
| M1 | Section 1 | 6.1, 6.2, 6.8; `overlay.test.tsx`, `ShipNav.ad1308s2b.test.tsx`, `ViewSwitcher.bf604.test.tsx`, `ComponentRendering.test.tsx` |
| M2 | Section 2 | 6.3 to 6.6, 6.9, 6.10; `ChatsPanel.test.tsx`, `ChatsPanel.drag.test.tsx`, `CrewRosterPanel.keyboard.ad1308s2b.test.tsx`, `CrewRosterPanel.presence.test.tsx`, `WardRoomPanel.test.tsx`, `WardRoomPanel.windowmode.test.tsx`, `Ad562KnowledgeBrowserPanel.test.tsx` (with 5.5), `Ad562KnowledgeBrowserToggle.test.tsx`, `dockedPanels.ad1308s2b.test.tsx`, `hostPaths.ad1308s2.test.tsx` |
| M3 | Section 3 | 6.7, 6.11; `ProfileWorkTab.test.ts`, `ProfileWorkTab.create.test.tsx`, `ProfileInfoTab.*.test.tsx`, `CrewAvatarPopout*.test.tsx`, `CrewAvatarEditor.test.tsx`, `EmptyChatAddPeople.test.tsx`, `GroupChatHeader*.test.tsx`, `AgentProfilePanel.escape.ad1308s2.test.tsx`, `AgentProfilePanel.escapeTabs.ad1308s2.test.tsx` |
| M4 | Section 4 | `npx playwright test -c playwright.ad1308s3a.config.ts` (18 runs); then on the final code `ad1308s2b`, `ad1308s2`, `ad1308`, `ad1202`, `ad1207`, `issue1369`; the browser mutants of section 14; `npm run build` into the build worktree's `ui/dist` only |

---

## 14. Mutation table (run once against the M4 tree; that run is the campaign of record: record the base tree and each mutated file's sha256, and which rows to rerun if a file differs)

| # | File | Mutation | Must fail |
|---|---|---|---|
| 1 | `overlay.ts` | `useFocusReturnOnClose` focuses the fallback whatever holds focus | 6.1-2 |
| 2 | same | it also runs on unmount | 6.1-3 |
| 3 | same | it moves focus in an effect cleanup instead of the body | 6.1-1 |
| 4 | `navAnchors.ts` | `navFocusTarget` skips Navigate | 6.2-3, 6.4-3 |
| 5 | `ShipNav.tsx` | the Disclosure loses `id` | 6.2-2, 6.10-3 |
| 6 | `ChatsPanel.tsx` | `closeOnEscape: false` | 6.3-2 |
| 7 | same | no `fallbackFocus` | 6.3-5 |
| 8 | `CrewRosterPanel.tsx` | root without `onKeyDown` | 6.4-2 |
| 9 | `WardRoomPanel.tsx` | Close back to a `span` | 6.5-1 |
| 10 | same | `open: true` passed to the lifecycle | 6.5-2 |
| 11 | `KnowledgeBrowserPanel.tsx` | the `window` listener restored | 6.6-3, 6.9-1 |
| 12 | same | root without `ref` | 6.6-1 |
| 13 | `ProfileWorkTab.tsx` | the create-task hook removed | 6.7-1 |
| 14 | same | the template picker's fallback is the create button's ref | 6.7-2 |
| 15 | `CrewAvatarPopout.tsx` | the editor's hook removed | 6.7-4 |
| 16 | `ViewSwitcher.tsx` | tabs back to raw `button` | 6.8-1 |
| 17 | same | `aria-pressed` removed | 6.8-2 |
| 18 | `useStore.ts` (injected only) | `closeAgentProfile` also clears `meeting_active` on the open thread | 6.11-1 |
| B1 | `KnowledgeBrowserPanel.tsx` | the `window` listener restored | spec 2 |
| B2 | `ShipNav.tsx` | the item ids removed | spec 1 |
| B3 | `WardRoomPanel.tsx` | Close back to a `span` | spec 3 |
| B4 | `ProfileWorkTab.tsx` | the create-task hook removed | spec 4 |

Row 18 tests the pin, not a 3a change; revert it at once.

---

## 15. Section audit (the Builder fills the evidence column)

| Section | Milestone | Evidence |
|---|---|---|
| 1 anchors and primitives | M1 | 6.1 (4), 6.2 (4), 6.8 (3); rows 1 to 5, 16, 17 |
| 2 the four places | M2 | 6.3 (5), 6.4 (4), 6.5 (5), 6.6 (5), 6.9 (2), 6.10 (3), 5.5; rows 6 to 12 |
| 3 inner layers, call pin | M3 | 6.7 (7), 6.11 (2); rows 13 to 15, 18 |
| 4 browser | M4 | spec (18 runs); five other configs; B1 to B4 |

---

## 16. Dependencies

- Nothing must merge first. 3a can run in parallel with 3b (disjoint files; plan section 5); 3c follows 3a (both edit `ShipNav.tsx`).
- The gate, the PR and the merge follow `.github/agents/orchestrator.agent.md` (**Gate, Batch and Push**, **Selected gate**, **Nightly merge freeze**).

---

## 17. Tracking

**`PROGRESS.md`:**

```markdown
**AD-1308 slice 3a (2026-MM-DD), #1363 -- every place closes the same way; UI only.**
- Conversations, Crew, the Ward Room and Ship's Records take focus when opened, close on Escape from inside, and return focus to their opener or the band item that names them.
- Forms and pickers inside a crew member's quarters return focus to their opener when they close. The stage tabs are 24 px.
- Not claimed: screen readers and touch were not tested; Settings (AD-1312), the compact and mobile shells (3b), the layout (3c) and room links (3d) are unchanged.
```

**`DECISIONS.md`:** a new entry "AD-1308 slice 3a": S3a-D1 to D3 and D8 (F22 kept as a write, why) and D9 (closing the quarters never ends a call).

**#2034:** add F74 to F83 (plan section 7) after the merge. **Ledger:** regenerate, then `--check`. **`roadmap.md`:** nothing.

---

## 18. Acceptance criteria

0. M0 passes.
1. Every milestone's focused list is green and `npx tsc -b` is clean.
2. Only the 5.5 assertion changes.
3. `npx playwright test -c playwright.ad1308s3a.config.ts` passes in all three projects with the escape arrays and browser errors empty; the six other configs of M4 pass, `issue1369` failing only at `conversation-viewport.spec.ts:387` (#2034 F35a).
4. A keyboard user opens Crew, Conversations or Knowledge from the band, closes it with Escape and lands back on the band (spec 1).
5. Escape aimed at the band never closes Ship's Records (spec 2, 6.9).
6. The Ward Room closes by keyboard (spec 3).
7. After a form in the quarters closes, the next Escape closes the quarters (spec 4).
8. Every stage tab is at least 24x24 and the band's bottom is at most 40 (spec 5).
9. Every mutant of section 14 fails a named test, or its survival is explained.
10. `npm run build` writes only the build worktree's `ui/dist`. `scripts/gen_ad_ledger.py --check` passes.
11. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

---

## 19. Review brief (paste to the Diff Reviewer)

> **Change.** AD-1308 slice 3a, UI only. Conversations, the crew roster, the Ward Room and Ship's Records adopt `useOverlayLifecycle`; the band names its anchors (`components/shell/navAnchors.ts`); `overlay.ts` adds `useFocusReturnOnClose` for seven inner layers of the quarters; the stage tabs become `Button`. Contract `prompts/ad-1308-s3a-every-place-closes-the-same-way.md`.
>
> **Properties.**
> 1. Each of the four places moves focus to its root on open, closes on an unprevented Escape from inside, and restores focus to its opener or to `navFocusTarget`'s result.
> 2. Ship's Records has no `window` key listener.
> 3. `useFocusReturnOnClose` moves focus only on a true-to-false transition, only from `body`, only in a layout-effect body.
> 4. No layer's own Escape handler changed; no store action, field or persisted key changed; no role was added.
> 5. The band's ids are stable and Conversations keeps `hxi-conversations` and `crew-collab-pill`.
> 6. The browser config cannot reach a backend (port 5203, `proxy: {}`, escapes empty).
>
> **Consumers.** `App.tsx` (mount points and 2a's host); `ShipNav`'s tests and 2b's band spec; `ad1202-bridge-shell.spec.ts:267-275` (Tab walk from `crew-collab-pill`); `CrewRosterPanel.keyboard.ad1308s2b.test.tsx:82-86` (Tab order); `ChatsPanel.test.tsx:129-141,325-340`; the 16 cases that assert no unnamed `region`; `conversation-viewport.spec.ts` (opens Conversations at every width).
>
> **Live probes.** None.

---

## 20. The Captain's live check (after he rebuilds `ui/dist`; no restart; about three minutes)

1. Hard-refresh (Ctrl+F5).
2. Click **Crew**, then press Escape: the roster closes and the amber ring is on **Crew**. Do the same with **Conversations** and **Knowledge**.
3. Open **Knowledge**, press Tab until the ring is on a band item, press Escape: Ship's Records stays open.
4. Open the Ward Room from the Bridge's Communications station, Tab to its ✕ and press Enter: it closes.
5. Open a crew member's quarters, choose **Work**, then **+ Create Task**, then press Escape: the form closes and the ring is on **+ Create Task**. Press Escape again: the quarters close.
6. Choose **Work** in the band: the CANVAS, SYSTEM, WORK and BILLS tabs are a little taller and still sit in the band.
7. Make the window narrower than 900 px, choose **Knowledge** under **Navigate**, press Escape: the ring is on **Navigate**.

---

## 21. PR text rules

Subject without `AD-`/`BF-` and without close, fix or resolve, for example: `HXI: every place closes the same way (slice 3a)`. Body: UI only, rebuild `ui/dist`, no restart, review rounds, `Size findings: <n>`, the broad gate's label and kind per **Selected gate**; it ends with `Refs #1363.` Before the merge the orchestrator runs `scripts/nightly_status.py --check-merge`.

---

## 22. Follow-ups

3a records F74 to F78 (plan section 7 has the full table, F74 to F83). F22 and F24 close by S3a-D8 and S3a-D9; F25, F64 and F67 close with this slice; the Records half of 2b `:394` closes, the room-menu half is F76.

---

## 23. Prior Art and Blind Spots

Date used for the overdue checks: **2026-12-05**.

| Source | Decision | Reason |
|---|---|---|
| Internal: 1a `useOverlayLifecycle` (`overlay.ts:60`), 2a S2-D6 and S2-D7 | **Absorb** | The four places reuse the one lifecycle; the inner layers keep 2a's Escape order. |
| [WAI-ARIA APG dialog pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialogmodal/); [W3C technique on a removed trigger](https://www.w3.org/WAI/WCAG21/Techniques/failures/F85.html); [focus restoration notes](https://www.uxpin.com/studio/blog/restore-focus-after-modal-dialogs/) | **Adopt** | Return focus to the invoker, or to a logical alternative when it is gone: the band item, then Navigate, then Conversations (S3a-D3). |
| [WHATWG issue on Escape focus return when the invoker is removed](https://github-users.yhajoa.workers.dev/whatwg/html/issues/8367) | **Adapt** | Browsers leave focus at the dialog's DOM position when the invoker is gone; a fixed panel has no meaningful position, so 3a names the alternative explicitly. |
| `docs/research/` | **Considered** | No study covers HXI dismissal or focus. |
| `docs/research/reference-projects.md`: MCP Apps (2026-04-08, 180-day interval: overdue), AG-UI (*never*) | **Considered, deferred** | Neither is about dismissal or focus. No row examined, none updated. |

**Blind spots named:** React's focus restoration after cleanups (section 8); two lifecycles in one host commit (6.10-1); a re-mounted opener (the "+ Create Task" ref); Ward Room drafts on close (6.5-4); the mention list (F78); Records off-screen at narrow widths (F74); the unnamed-region assertions (S3a-D10); the room menus' capture listeners (F76).

---

## 24. Risks not closed

| # | Risk | Mitigation |
|---|---|---|
| R1 | Focusing a panel root on open changes a default-config spec's keyboard path | Those specs proxy to the vessel and are not run here. The isolated configs run in M4. |
| R2 | Screen readers and touch were not tested | Not claimed. |
| R3 | Escape with a Ward Room mention list open closes the Ward Room (F78) | The text is kept (6.5-4). |
| R4 | The panel roots have no visible focus ring when focused by the lifecycle | Programmatic focus after a pointer activation is not `:focus-visible`; keyboard users land on the root and Tab into it. Recorded, not changed. |

---

## 25. Verified Against Codebase (2026-12-05, `40fafc432d7283e6b47438323086b15e09feeeff`)

Read, Grep, Glob and `git` only; no test, build or install was run.

```text
git rev-parse HEAD
  40fafc432d7283e6b47438323086b15e09feeeff
Read ui/src/components/ui/overlay.ts
  3-18 OverlayLifecycleOptions; 29-38 restoreFocus; 44-53 focus moves only in layout-effect bodies; 60-113 useOverlayLifecycle; 105-110 onKeyDown ignores defaultPrevented
grep -n "useOverlayLifecycle(" ui/src (tests excluded)
  BridgePanel.tsx:321; profile/AgentProfilePanel.tsx:384
Read ui/src/components/profile/AgentProfilePanel.tsx:380-395
  384-392 the room's lifecycle; 391 fallbackFocus -> CONVERSATIONS_LAUNCHER_ID
Read ui/src/navigation/host.ts
  34 CONVERSATIONS_LAUNCHER_ID = 'hxi-conversations'; 105-122 surfacesToClose; 119 the ViewSwitcher fallback exception; 138-153 installShellHost
Read ui/src/App.tsx
  55-68 global type-to-focus; 105-107 installShellHost; 139-145 the panels mounted
Read ui/src/components/shell/ShipNav.tsx
  17 SHIP_NAV_WIDE_MIN = 900; 79-103 destinationItem; 84-88 Conversations id and testid; 128-137 Disclosure
Read ui/src/navigation/shipDestinations.ts
  11 ShipDestinationId
Read ui/src/components/ui/Disclosure.tsx
  13-21 ...rest passed to Button
Read ui/src/components/ui/Button.tsx:40-86
  66-85 Button; 80-81 minWidth/minHeight size.minTarget
Read ui/src/components/ViewSwitcher.tsx
  6-19 useStageFallback writes mainViewer 'work'; 42-44 rootStyle; 48-67 the tabs
Read ui/src/components/chats/ChatsPanel.tsx:82-131, 380-475
  83 open; 84 close; 106-115 launcherOpenerRef/dismissLauncher; 266 if (!open) return null; 389-412 root; 460-469 Close (onClick :463)
grep -n "focus(" ui/src/components/chats/ChatsPanel.tsx
  114 (dismissLauncher); 828 (New Chat return)
Read ui/src/components/CrewRosterPanel.tsx:86-165
  89 if (!open) return null; 108-127 root; 154-163 IconButton "Close crew roster"
grep -n "data-testid=|close|IconButton|return (" ui/src/components/CrewRosterPanel.tsx
  no data-testid in the file
Read ui/src/components/wardroom/WardRoomPanel.tsx:107-136, 316-343
  108 open; 109 onClose = closeWardRoom; 267 root with closedSurfaceProps(open); 317-319 Close is a span
Read ui/src/components/KnowledgeBrowserPanel.tsx:50-160
  53 open; 54 close; 67-74 window keydown, Escape -> close, no defaultPrevented; 76 return null; 107-124 root; 146-152 Close
Read ui/src/__tests__/Ad562KnowledgeBrowserPanel.test.tsx:145-159
  151-157 'ESC keypress closes the panel' fires on window
Read ui/src/components/chats/__tests__/ChatsPanel.test.tsx:120-145, 320-345
  129-141 focus returns to opener on Close; 325-340 New Chat cancel and Close by keyboard
Read ui/src/components/__tests__/CrewRosterPanel.keyboard.ad1308s2b.test.tsx:60-157
  82-86 Tab order Close, ALL, ENGI
Read ui/src/components/profile/ProfileWorkTab.tsx:286-361
  292-302 opener buttons replaced while the form is open; 294 "+ Create Task"; 298 "From Template"; 305-307 form Escape; 311 autoFocus; 347-356 picker Escape
grep -n "useState(false)|setShowRevisionInput|setRevisionOpen|setEditorOpen|setPickerOpen|<CrewAvatarEditor" profile/{EmptyChatAddPeople,GroupChatHeader,ProfileInfoTab,CrewAvatarPopout}.tsx
  ProfileInfoTab.tsx:99,710,743; GroupChatHeader.tsx:35; EmptyChatAddPeople.tsx:26,38; CrewAvatarPopout.tsx:100,119,271,378-387,532,580
grep -n "<NewChatModal" ui/src/components
  EmptyChatAddPeople.tsx:64; GroupChatHeader.tsx:346 (ChatsPanel's own mount returns focus at :826-828)
grep -n "setMeetingActive(" ui/src (tests excluded)
  threadApi.ts:617 (definition); GroupChatHeader.tsx:119; ProfileChatTab.tsx:1252,1266
Read ui/src/store/useStore.ts:1900-1931
  1906-1913 openAgentProfile; 1917-1922 openGroupChatThread; 1928 closeAgentProfile
grep -n "useMeetingVoice" ui/src (tests excluded)
  ProfileChatTab.tsx:11,1164
grep -n "useState('')|<textarea|<input" ui/src/components/wardroom (tests excluded)
  WardRoomThreadDetail.tsx:63; WardRoomThreadList.tsx:15-16; ChatInput.tsx:15,17
grep -n "Escape" across ui/src (tests excluded)
  window/document listeners at BehavioralMetricsPanel.tsx:183, ShipsLockerPanel.tsx:162, KnowledgeBrowserPanel.tsx:70, SpatialExplorerPanel.tsx:103, McpAppsPanel.tsx:51, McpServersPanel.tsx:417, WorkstationPanel.tsx:51, BrowserWorkstationPanel.tsx:48, WorkspacePanel.tsx:91; none in chats/, wardroom/, CrewRosterPanel.tsx
Read ui/e2e/ad1202-bridge-shell.spec.ts:258-279
  267-275 Tab walk starts by focusing crew-collab-pill (no activation)
grep -n "function assetPaths|missingDependencyFiles(|installIssue1369Isolation(|function fixtures|escapedHttp|test('" ui/e2e/ad1308s2b-band.spec.ts
  65, 83, 159, 216, 229; tests at 377, 446, 501, 583, 611
grep -n "PORT ?? '|5[12][0-9][0-9]" ui/playwright*.config.ts ui/vite*.config.ts
  5173, 5187, 5189, 5191, 5193, 5195, 5197, 5199, 5201 (ad738f)
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py
  CEILING: AD-1419 (GitHub issue titles, 1658 issues, not truncated); NEXT: AD-1420
```

### Absence Verified (2026-12-05, at `40fafc43`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | No Escape handling in Conversations, the roster or the Ward Room | Grep `key === 'Escape'\|key !== 'Escape'` over `ui/src` (tests excluded) | none in `chats/ChatsPanel.tsx`, `CrewRosterPanel.tsx`, `wardroom/` (NewChatModal `:72` is the picker) | yes |
| 2 | Closing or minimizing the quarters writes no call state | Grep `setMeetingActive\(` over `ui/src` (tests excluded) | `GroupChatHeader.tsx:119`, `ProfileChatTab.tsx:1252,1266`: the call controls only | yes |
| 3 | No surface outside the quarters reads `meeting_active` | Grep `meeting_active` over `ui/src` (tests excluded), files | `navigation/host.ts`, `sidebar/threadApi.ts`, `profile/ProfileChatTab.tsx`, `profile/GroupChatHeader.tsx`, `profile/CallMenu.tsx`, `audio/useMeetingMic.ts`, `audio/useMeetingVoice.ts`; `canvas/agents.tsx` 0 | yes (F75) |
| 4 | Tests assert an unnamed `region` is absent | Grep `ByRole\('region'\)` over `ui/` | 15 `queryByRole('region')` null assertions (`navigationPaths.ad1308.test.tsx:279`, `AgentProfilePanel.copyLink/escape/escapeTabs/focus/lessonsNav` files) and `LiveToolProgress.test.tsx:177` `getByRole('region')` | yes: S3a-D10 adds no role |
| 5 | The band has no ids but Conversations' | Grep `hxi-nav-\|5203` over `ui/` | none | yes |
| 6 | Port 5203 and the spec name are free | as 5, and the config grep above | 5203 absent; `testMatch` values are per-spec names | yes |
| 7 | The Ward Room's mention input has no Escape | Grep `Escape` in `wardroom/` | none | yes (F78) |

### Drift against 2a and 2b as built (anchors 3a reuses)

| Contract line | At `40fafc43` |
|---|---|
| 2a F25: "Only the Ship's Locker has Escape" | Stale since 2a: Records (`KnowledgeBrowserPanel.tsx:67-74`) and seven other panels have window Escape listeners (absence 1's run). 3a converts the four F25 names only. |
| 2a F24 anchors `ProfileChatTab.tsx:950-952,2445-2446` | Moved: meeting reads at `:957,967`; Start/End call writes at `:1252,1266`. |
| 2a 4.5: the room's lifecycle `AgentProfilePanel.tsx:384-392` | Holds. |
| 2b 4.3: Conversations carries `CONVERSATIONS_LAUNCHER_ID` and `crew-collab-pill` | Holds (`ShipNav.tsx:84-88`). |
| 2b F67 anchor `ViewSwitcher.tsx:37-51` | Moved to `:48-67` (2b inserted `useStageFallback` and `placement`). |
| 2b section 8 (`:394`): Records' listener `KnowledgeBrowserPanel.tsx:67-73` | Holds at `:67-74`. |
| 2b 4.7: Ward Room docked `top: TOP_BAND_BOTTOM` | Not touched by 3a. |

---

## 26. Execution instructions (the highest-risk constraints, restated)

- Hooks above every early `return null`. Focus moves only in layout-effect bodies.
- No new `role`, no store change, no persisted key.
- Do not touch the three in-room menu listeners, `NewChatModal.tsx` or `AgentProfilePanel.tsx`.
- Only the 5.5 assertion may change. Stage explicit paths; never `git add -A`; `prompts/_hxi_*` and `prompts/_TEMPLATE.md` are never committed.
- Never build into `D:\ProbOS\ui\dist`, never restart the vessel, never touch `config/system.yaml`.
