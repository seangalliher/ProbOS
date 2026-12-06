# AD-1308 slice 3a: every place closes the same way (Conversations, Crew, the Ward Room and Ship's Records on the one lifecycle; focus back after inner layers; 24 px stage tabs)

**One line.** Conversations, the crew roster, the Ward Room and Ship's Records adopt the overlay lifecycle the Bridge and the quarters already use: focus moves into the place when it opens, Escape from inside closes it, and focus returns to the control that opened it or, when that control is gone, to the band item that names the place. The quarters' inner layers (task forms, revision notes, avatar editor, the New Chat pickers) return focus to their opener when they close. The stage tabs reach 24 px.

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-05

| | |
|---|---|
| Issue | #1363 (AD-1308), program #1360. The PR says `Refs #1363.` and closes nothing (slices 3b to 3d remain). |
| Plan | `prompts/ad-1308-s3-plan-shells-layout-and-rooms.md` (the cut, the order, the slice-wide decisions S3-D1 to S3-D12, the drift table and follow-ups F74 to F83). |
| Status | **Built** (2026-12-06): M1 to M4 are done; section 27 (the build notes) records where the build departed from this contract. Drafted as: ready to build; nothing had to merge first (2a, `8f306eff`, #2052, and 2b, `449b0cbe`, #2054, were in `main`). |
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

---

## 27. Build notes (2026-12-06, the orchestrator): where the build departed from this contract

The sections above are as drafted. These are the places the build departed from them or corrected them, with the evidence; where they disagree, these win.

1. **Who last held focus (changes 4.1 and S3a-D1; `overlay.ts`).** 1a's lifecycle returned focus to a closing place whenever focus was on `body`. M2's first review found a case that breaks it, and the orchestrator reproduced it in jsdom at 390 and 850 px with the real `ShipNav`, `ChatsPanel` and `KnowledgeBrowserPanel`: Conversations open, the Navigate list opened, Knowledge chosen, Escape. The Navigate item that held focus is removed, so focus falls to `body`; the closing Conversations counts `body` as its own and focuses its still-connected opener; Knowledge's open effect then captures that element as its opener, and Escape sends focus to Conversations instead of Navigate. The Architect's decision: a closing place returns focus only if it was the last to hold it. `OverlaySession.focusInside` is set when the place takes focus on open and then by a capture-phase `focusin` listener on the document and by an `onFocus` on each place's root (`OverlayLifecycle` gains `onFocus`; React delivers it through a portal, so the avatar window, which portals into `body` but is mounted inside the quarters, counts as inside them). `restoreFocus` holds focus when it is inside the container, or on `body` while `focusInside` is true. All six consumers of `useOverlayLifecycle` attach `onFocus` (`BridgePanel`, `AgentProfilePanel`, `CrewRosterPanel`, `ChatsPanel`, `WardRoomPanel`, `KnowledgeBrowserPanel`); the one line in `AgentProfilePanel.tsx` is the exception to section 26's "do not touch" that the decision made. Pinned by 6.10-4 (the Navigate path at 390 and 850 px), 6.10-5 (focus held in the avatar window) and three primitive cases in `overlay.test.tsx`; the browser twin is spec test 7. Residual: Safari does not focus a button on a mouse click, so a mouse click on a button inside a place fires no `focusin` and the place's claim is not refreshed (S3a-R1); the listener's cost was not measured (S3a-R2).
2. **Eight inner layers, not seven (changes 4.5 and S3a-D6; 6.7 has 15 cases, not 7).** The group header's add control opens the seeded New Chat (`convertOpen`) for the Captain's 1:1 home DM and the inline add-participant popover (`pickerOpen`) in every other room, never both; row 7 of 4.5 named only `pickerOpen` under the label "New Chat", so both flags are hooked to the one `addRef` (6.7-8 covers the popover). The rule at every site: the hook gets the condition under which its layer is rendered, and the opener is read when the layer closes, not when it opens. Four sites needed more than the opener:
   - the avatar window's revision note renders only while `revisionOpen && !!proposedDsl && !atCap`, so that is its `open`; with the flag alone, approving a proposal while the note was open removed the note, the flag stayed true, the hook saw no transition and focus stayed on `body`;
   - the avatar editor's and the revision note's toggles can be disabled or gone when their layer closes (a proposal arrived while the editor was open; the last revision was sent), and a disabled button takes no focus, so the fallback is the toggle if it is mounted and not disabled, else the avatar window, whose root is now a focusable dialog (`tabIndex={-1}`: the layer fallback is the only way focus reaches it);
   - the template picker's opener, `From Template`, sits in the `!showCreate` branch and is unmounted while the create form is open, so its fallback is the form's title field (`titleRef`);
   - the group header is keyed by its room (`key={activeThreadId}` in `ProfileChatTab.tsx`): a picker or modal open across a room switch closes with its room instead of returning focus into the wrong one (the header had no key, so its flags persisted across a switch).

   6.11 pins that `closeAgentProfile` and `minimizeAgentProfile` leave `meeting_active` alone and make no request (S3a-D9).

   Where section 0 and acceptance 7 say "so the next Escape closes the quarters", read: the next Escape reaches the layer that now holds focus. That is the quarters for every layer whose opener sits in the quarters' own tabs and survives the close (the create-task form, the voice revision note's own dismissal, New Chat from an empty room, the seeded New Chat and the add-participant popover of a group header, and a template picker closed while the create form is not open), but not for the nested ones: the avatar editor and the avatar revision note return focus inside the avatar window, whose own Escape handler closes only that window (`CrewAvatarPopout.tsx:240-243`); a template picker closed while the create form is open returns focus to the form's title field, and the form's Escape closes the form first (`ProfileWorkTab.tsx:315-316`); and during a live call the quarters do not close on Escape at all (`closeOnEscape: !roomInMeeting`, `AgentProfilePanel.tsx:389-390`). Browser test 4 proves the create-task path; the other layers are proven up to the focus return by their jsdom cases.

   The voice revision note's own dismissal returns focus to its toggle (6.7-3). Approve and Reject (`ProfileInfoTab.tsx:698`, `:731`) are a different layer: `dismissProposal` removes the whole proposal preview (`:623`), including the note, its toggle and the pressed button. Focus falls to the page, as it did before 3a, so the next Escape does not reach the quarters. The avatar window's Approve and Reject do the same when its revision note is closed; with the note open they return focus to the avatar window (6.7, "avatar revision note removed by Approve"). Those layers are not among 4.5's rows (S3a-R16; decided by the Architect: recorded, not fixed in 3a).
3. **The panel roots draw no focus ring of their own (decision; adds M2b; changes R4 of section 24, section 5, section 14 and section 20).** M4a measured it in Chromium at 390, 768 and 1440 px, identically: a root the lifecycle focuses after a keyboard open matches `:focus-visible`, and the browser drew its default ring (`outline: auto 1px rgb(16, 16, 16)`) around the whole panel. The Architect's decision (option B): each of the five roots the lifecycle focuses (Conversations, Crew, the Ward Room's `baseChrome` for all three display modes, Ship's Records and the avatar window) sets `outline: 'none'`: a root takes focus only so that the next Tab starts inside, it is not a Tab stop and does nothing when activated, and every control inside keeps its own ring. The Bridge and the quarters focus a heading that carries its own ring and are unchanged. R4 now reads: "A panel root focused by the lifecycle matches `:focus-visible` after a keyboard open; it sets `outline: 'none'`, and its controls keep their rings. Pinned by 6.12-1 to 6.12-5 (one jsdom case per root; the Ward Room's covers docked, floating and maximized) and by spec test 8." Section 20 gains: "Open Crew from the band with the keyboard (Tab to it, press Enter): the panel opens with no border around it. Press Tab once: focus moves to Close, which shows the thin amber ring."
4. **The browser spec has eight tests, not six (changes sections 9, 13 and 18; 24 runs).** Tests 1 to 6 are as section 9 names them. Test 7 (with Conversations open, Knowledge chosen from the band: Escape returns focus to the control that opened Knowledge) is the browser twin of 6.10-4. Test 8 (each place's root shows no focus ring of its own and its first control does) pins item 3; it asserts `outline-style` only, never contrast. Measured first-control values (identical at the three widths): Crew's "Close crew roster" and the Ward Room's "Close Ward Room" show the amber ring (`solid 1px rgb(240, 176, 96)`); Conversations' `new-chat-button` and Records' `knowledge-refresh` show the browser's default ring (`auto 1px rgb(16, 16, 16)`), not the amber one; its contrast against the panel was not measured (S3a-R15). Test 4 dismisses the palette bar explicitly, because its outside-click listener is registered 100 ms after it opens (`IntentSurface.tsx:196-200`); test 5 requires all four stage labels (CANVAS, SYSTEM, WORK and BILLS are unconditional). The port is 5203.
5. **Counts.** Section 6's "44 new Vitest cases in 11 new files" became 59 new cases in 12 new files (6.1: 4, 6.2: 4, 6.3: 5, 6.4: 4, 6.5: 5, 6.6: 5, 6.7: 15, 6.8: 3, 6.9: 2, 6.10: 5, 6.11: 2, 6.12: 5), plus the three primitive cases in `overlay.test.tsx` and the one changed assertion of 5.5 (`Ad562KnowledgeBrowserPanel.test.tsx`).
6. **Mutation (section 14): the campaign of record.** One run on the final tree: the export of commit `7e9d3336` (tree `524ded42b95441e4e58691059c79422c4a8df52d`), one Vitest command per row at one worker, the baseline of each command first (nav4 9, nav5 8, new6 29, the five M2b files 6, 5, 6, 6 and 2, the lifecycle set 90, the inner layers 17 and the stage tabs 3 tests passed), and each mutated file checked equal to the commit's blob after every row (0 restore failures). **73 rows: 66 killed, 7 survive.**
   - **Rows 1 to 18 of section 14 are all killed, each by every case the section names for it:** 6.1-2; 6.1-3; 6.1-1; 6.2-3 and 6.4-3; 6.2-2 and 6.10-3; 6.3-2; 6.3-5; 6.4-2; 6.5-1; 6.5-2; 6.6-3 and 6.9-1; 6.6-1; 6.7-1; 6.7-2; 6.7-4; 6.8-1; 6.8-2; 6.11-1 (in the order of the rows).
   - **55 more rows restate the earlier rounds' mutants for the final text:** 20 from the M2 table (the primitive's rules r1 to r8, the six `onFocus` attachments, and the places' own rows), 28 from the M3 table (the header's key, the avatar layers' closure and predicates, and each layer's hook, ref and fallback) and 7 for the outline pins (the five roots, and the Ward Room pin kept in only some of its three display modes). All are killed except the seven survivors below.
   - **The seven survivors, all known:** the lifecycle listener ignoring `live.ended` (a dead guard, S3a-R6); an `onFocus` attachment removed from the Bridge, the Ward Room, Crew, Conversations or Records (five rows: equivalent today, because no production portal is rendered inside any of those five roots, S3a-R7: `createPortal(` appears at four sites in two files, three in `IntentSurface.tsx` in its own palette, picker and tooltip, which sit outside the `BridgePanel` it renders as a child and outside the other four roots, and one in `CrewAvatarPopout.tsx`, which is mounted inside the quarters, whose own attachment is killed); and the group header keyed by the agent instead of the room (no case switches between two threads of one agent, S3a-R13). Two more rows restate S3a-R8 for the final text: the header's picker hook and its seeded New Chat hook, each moved below the header's early return, both survive all 17 cases of the inner-layer files (no case renders the header while its thread is absent and then adds it); the production code has both above the return.
   - **The files and the rows to rerun if one differs** (the blob and SHA-256 columns are prefixes, 12 and 16 hex digits: compare by prefix; the SHA-256 is of `git cat-file blob`; the row ids are those of the harness spec `mut-spec-3a-final.json`: `c01` to `c18` are rows 1 to 18 above, `m2-`, `r4-` and `ob-` rows come from the M2, M3 and M2b tables):

| File | Blob (first 12) | SHA-256 (first 16) | Rows (rerun them if the file differs) |
|---|---|---|---|
| `components/BridgePanel.tsx` | `af25b3311a3c` | `ae2583e1fa9489a9` | m2-b1 |
| `components/CrewRosterPanel.tsx` | `46a90fa7bfd3` | `e37d8121c472248b` | c08, m2-b4, m2-e, m2-f, ob-r2 |
| `components/KnowledgeBrowserPanel.tsx` | `e30bfed75c34` | `7112dadaf6bcbe09` | c11, c12, m2-b6, m2-l, m2-n, ob-r4 |
| `components/ViewSwitcher.tsx` | `37f25dd19bc1` | `6e8fa1d86ada4c6b` | c16, c17 |
| `components/chats/ChatsPanel.tsx` | `40067ab52057` | `2bc8f55672672163` | c06, c07, m2-b5, m2-c, ob-r1 |
| `components/profile/AgentProfilePanel.tsx` | `b4247aa67a99` | `d4feb5ec6d05fe1e` | r4-b2 |
| `components/profile/CrewAvatarPopout.tsx` | `5e3726862c9d` | `0fac63e5d2d75112` | c15, ob-r5, r4-e, r4-f, r4-n1, r4-n2, r4-n3, r4-n5, r4-n6, r4-n7, r4-n8, r4-p1, r4-p2, r4-p3 |
| `components/profile/EmptyChatAddPeople.tsx` | `9e110997859a` | `f2dba5ac46eee710` | r4-h, r4-l |
| `components/profile/GroupChatHeader.tsx` | `c5edbce0ddc2` | `dc5a0ef11ab6b74b` | r4-i, r4-j, r4-n4 |
| `components/profile/ProfileChatTab.tsx` | `2d9b18f39598` | `d50822f54dc9cb46` | r4-k1, r4-k2 |
| `components/profile/ProfileInfoTab.tsx` | `14e95e64d290` | `cc6d6b78f33520ad` | r4-g |
| `components/profile/ProfileWorkTab.tsx` | `a1806616b20b` | `7756776320eb1997` | c13, c14, r4-c, r4-k, r4-k3, r4-k4, r4-k5 |
| `components/shell/ShipNav.tsx` | `58a6948663b2` | `bce81c5e5c35fb7f` | c05, m2-m |
| `components/shell/navAnchors.ts` | `222c3eed5edf` | `d7aa442d6fd8015f` | c04 |
| `components/ui/overlay.ts` | `66f44c60d69e` | `2efe213261f74a2c` | c01, c02, c03, m2-r1, m2-r2, m2-r3, m2-r4, m2-r5, m2-r6, m2-r7, m2-r8, r4-r9 |
| `components/wardroom/WardRoomPanel.tsx` | `cce9b22f7a64` | `c2fa7d6491e620a5` | c09, c10, m2-b3, m2-i, ob-r3, ob-w1, ob-w2 |
| `store/useStore.ts` | `4528070d4073` | `a34fca3dca5b37f1` | c18, r4-n |

   (The two S3a-R8 rows, `hb1` and `hb2`, mutate `components/profile/GroupChatHeader.tsx`; their spec is `mut-spec-3a-final-b.json`.)
7. **Real-browser evidence** (Chromium through the capped runner, one worker, the build worktree's tree; the dated runs are in the issue's progress comments): the slice's spec passes 24 of 24 (8 tests in 3 projects); on the final code `ad1308s2b` 18, `ad1308s2c` 11 (5 skipped by design), `ad1308s2` 18, `ad1308` 15, `ad1202` 30 and `ad1207` 4 pass, and `issue1369` passes 70 with its one known baseline failure (`conversation-viewport.spec.ts:387`, #2034 F35a); `npm run build` exits 0 and writes only the build worktree's `ui/dist`. The nine browser mutants were: B1 to B4 of section 14, B5 (the focus-ownership rule as it was before M2's repair: test 7 must fail at 390 and 768 px and pass at 1440 px, where focus is on a band item, not on `body`, when Conversations closes) and R1 to R4 (each place's `outline: 'none'` removed: test 8 must fail for that place). All nine were killed by the spec on the final tree: B1 by test 2; B2 by tests 1, 2, 3, 4, 6, 7 and 8 (only test 5, the stage tabs, passed); B3 by tests 3 and 8; B4 by test 4; B5 by test 7 at 390 and 768 px (it passed at 1440, as predicted); R1 to R4 by test 8, each naming only its own place (only test 8 was run for them, so that no other test fails was not checked). Every mutated file was put back byte for byte (each blob equals the commit's, `git status` empty). Every browser input here is dispatched by Playwright in Chromium; other browsers, physical devices, screen readers and touch were not run, and the Captain's live check (section 20) is the one thing no run here replaces.
8. **Follow-ups (section 22), as recorded by the build.** To be filed on #2034 after the merge (the S3a-R labels are the build's own; the F numbers are assigned when they are filed, and the plan's F74 to F83 are filed with them):
   - **S3a-R1** Safari mouse clicks fire no `focusin`, so a place's claim on focus is not refreshed (`overlay.ts`; Safari only; residual). **S3a-R2** the cost of the capture-phase `focusin` listener (one per open place) was not measured.
   - **S3a-R6** two dead guards in `overlay.ts` (the listener's `live.ended` and `onFocus`'s `!live.ended`: the listener effect's cleanup runs before the unmount effect's `endSession(true)`); size note. **S3a-R7** (recorded, not filed): the `onFocus` attachments of the Bridge, Ward Room, Crew, Conversations and Records change nothing observable today (only the quarters' matters: the avatar window is a React portal child); mutants that remove them are equivalent.
   - Test gaps, none a production defect: **S3a-R8** no case renders the group header while its thread is absent and then adds the thread, so moving the picker's hook below the early return survives; **S3a-R9** the listener-balance case in `overlay.test.tsx` counts add and remove calls, not callback identity; **S3a-R10** `AgentProfilePanel.avatarFocus.ad1308s3a.test.tsx:6,57`: the header says only the rendering and speech dependencies are stubbed, but the file also replaces `fetch` and `Element.prototype.scrollIntoView`, and the latter is never restored (file-local); **S3a-R11** `innerLayers.focusReturn.ad1308s3a.test.tsx:188` (`mountChatTab`) assigns `Element.prototype.scrollIntoView` when jsdom lacks it and never restores it (file-local); **S3a-R13** a header keyed by the agent instead of the room survives all 15 cases of 6.7 (no case switches between two threads of one agent with state that matters).
   - **S3a-R12** the title-save route (`src/probos/routers/threads.py:411`) can answer `{"id": thread_id}` alone when its final lookup fails, and the client stores any answer with a string id (`threadApi.ts:547-563`, `useStore.ts:2319-2322`); reading only, not reproduced; pre-existing and outside this slice; needs a duplicate search before filing.
   - **S3a-R14** the default `playwright.config.ts` collects every spec in `ui/e2e`, and the eight committed specs that call `installIssue1369Isolation` (and this slice's) reject its `localhost` base URL, so `npm run test:e2e` cannot run them and the isolated configs are the supported path; pre-existing since AD-1202 1a; needs a duplicate search before filing.
   - **S3a-R15** the first Tab target of Conversations and of Ship's Records draws only the browser's default ring (item 4); render those buttons through the shared `Button` or `IconButton`, or give them `data-hxi-focus`.
   - **S3a-R16** (found by the documents' round-2 review; decided by the Architect: recorded, not fixed in 3a) approving or rejecting a voice proposal in the Info tab (`ProfileInfoTab.tsx:698`, `:731`, through `dismissProposal` at `:207`) unmounts the proposal preview (`:623`), with or without the revision note open: focus falls to `body` (what that means for the next Escape is item 2's last paragraph). The avatar window's own proposal does the same when its revision note is closed: its hook (`CrewAvatarPopout.tsx:137`) engages only while the note is open, and Approve and Reject (`:535`, `:578`; the parent clears the proposal at `AgentProfilePanel.tsx:950` once the save succeeds, and at `:965`) unmount the preview (`:416`) with the pressed button; with the note open, Approve returns focus to the avatar window (6.7, "avatar revision note removed by Approve") and so did Reject in the probe below. Measured by the orchestrator in jsdom with a scratch probe that is not committed: in every case the pressed button held focus before the press and left with the preview, and focus was on `body` afterwards for the voice proposal (Approve and Reject, note open and closed) and for the avatar proposal with its note closed; for the avatar proposal with its note open it was on the avatar window. Reach: any keyboard user who completes a voice proposal (an ordinary flow, not a common one), and any who approves or rejects an avatar design without opening its revision note (the common path). Class: pre-existing (no code moved focus there before 3a), not a regression, not one of 4.5's rows. Fix direction (the Architect's): for the voice path, the follow-up chooses a focus target for when the preview is dismissed by Approve or Reject, whether the note is open or closed; the target must be in the document and enabled at that moment, and "Propose voice" (`ProfileInfoTab.tsx:585`) does not qualify on its own, because it stays disabled while a revision request is in flight (`:173`). For the avatar path, after Approve or Reject with the note closed, focus lands on an enabled control inside the avatar window; that window's own Escape closes only that window (`CrewAvatarPopout.tsx:243`), so its acceptance test differs from the voice path's.
9. **Trackers (section 17).** `DECISIONS.md` carries a standalone, newest-first entry for slice 3a, in the style of 2a's, 2b's and 2c's entries: S3a-D1 to D9 and the two decisions made during the build (items 1 and 3). `PROGRESS.md` has the entry section 17 drafts with the final facts. `roadmap.md` is unchanged. The ledger is regenerated and `scripts/gen_ad_ledger.py --check` passes.
10. **What the review rounds changed.** M1: 1 round, READY. M2: 3 rounds (round 1 NOT READY on item 1; rounds 2 and 3 READY, round 3 after two test pins). M2b: 1 round, READY. M3: 4 rounds (rounds 1 to 3 NOT READY on item 2: the avatar layers' disabled or removed toggles, the revision note's condition and the template picker's unmounted opener; the Architect decided the avatar-window fallback in round 1 and the scope of round 4). M4a: 2 rounds (round 1 NOT READY on a timer race in test 4, an incomplete stage-tab set and four size items). Size findings filed: M2 two, M3 one; the others none.
11. **The stage tabs keep a centred label (S3a-D7).** `Button`'s reset left-aligns and the raw button it replaced centred its label, so the style object that S3a-D7 keeps gains `textAlign: 'center'`; without it the tabs in the Navigate list would have changed their look.
