# AD-1202 slice 1a: HXI primitives, tokens and the Bridge shell

**One line.** Add the first shared HXI control layer (tokens, `Button`, `IconButton`, `Disclosure`, `useField`, the overlay lifecycle and `closedSurfaceProps`), move the Bridge shell and its launcher onto it, take closed surfaces out of the Tab order, route Communications Expand through `openWardRoom()`, and name every Settings field.

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-28
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02 (re-verified at `b4e3e196`; drift in section 25a; changes marked "revised 2026-12-02")
**Amended by:** the second orchestrator (Copilot SDK in VS Code, Claude Sonnet 5.5), 2026-12-03, after the M4 build and its reviews: the Architect's decision on the base's one failing browser test (#1142, comment 7371672010) is applied (section 18 item 4 and the lines that cite it), the mutation campaign of record is recorded (section 14) and section 9 test 3 follows the spec as built (changes marked "revised 2026-12-03")

| | |
|---|---|
| Issue | #1142 (AD-1202), program #1360 (AD-1307). The PR says `Refs #1142.` and closes nothing. |
| Status | **Ready to build** on a branch from `b4e3e196` or later (revised 2026-12-02: BF-1012 #1936 and batch F #1881/BF-1008 have both landed). Preflight M0 (section 13) first: the drift check and `npm ci` in the build worktree. |
| Verified against | `origin/main` = `HEAD` = `b4e3e196db78e53abbb07233a68c34218100e87e` (2026-12-02), re-verifying the 2026-11-28 draft made at `3e2865002f383272b071da1be32d5ae9cef19d10`. Every source file 1a edits, and every test, e2e spec and config it cites, is byte-identical between the two SHAs (section 25a, command 3), so their line anchors hold unchanged. Only the `useStore.ts` and `App.tsx` anchors and four follow-up anchors moved, and they are corrected in place. |
| Numbering | No new number. AD ceiling **AD-1419** (`scripts/ad_ceiling.py`, from GitHub issue titles; next free AD-1420; revised 2026-12-02). AD-1202 already exists. No BF is filed by this slice. |
| Depends on | React 19.2.4 (boolean `inert`), `@types/react` 19.2.14 (`inert?: boolean`), jsdom 29.0.0, Playwright 1.60.0, user-event 14.6.1. Batch F left all five unchanged; it pinned vite 6.4.6 and vitest 4.1.12 (were ^6.0.0 and ^4.1.0, lock 6.4.1 and 4.1.0). Risk R1 is closed (section 24). |
| Estimated tests | About 48 new Vitest cases in 7 new files; 3 changed assertions in 2 existing files (update, never delete); 1 new isolated Playwright spec (5 tests x 3 viewports). Unchanged by the revision: its two additions (D14, D15) are a fixture key and one assertion inside spec test 3. |
| Scope | UI only. No backend contract, no new dependency, no new store, no CSS file. |

---

## 0. The slice decision (quotable for the PR and the issue)

> AD-1202's first slice, the Captain's "primitives and tokens plus the complete Bridge exemplar", is delivered in two parts. **1a** (this prompt): the tokens, the shared primitives, the overlay lifecycle and closed-surface helper, the Bridge shell and its launcher, the closed-surface repairs for the docked Ward Room and Personnel console, Communications Expand through `openWardRoom()`, the Settings label repair and the converted-area guard. **1b** (next AD-1202 prompt, after AD-1308 slice 1): the station bodies and cards inside the Bridge (`bridge/BridgeSystem`, `BridgeCommunications`, `BridgeEnvironment`, `BridgeCards`, `BridgeNotifications`, `BridgeFaults`, `BridgeKanban`), with `Toggle` and the stacked `Field` component. 1a plus 1b is the complete Bridge exemplar; #1142 stays open until 1b merges.

**The cut holds.** After 1a alone the Bridge is not worse than today in any respect: its shell is keyboard-complete and inert when closed (today 12 of the first 14 Tab stops land off screen), and the station bodies are exactly as they are now. The only mixed state is visual: the shell's migrated controls are at least 24 px, while body controls such as `SHUTDOWN` (70x20) keep today's size until 1b. That is a smaller inconsistency than the defects 1a removes, so the cut does not move.

**Re-checked 2026-12-02 against the surfaces added since (`git diff --stat 3e286500 b4e3e196 -- ui`: 99 files).** None of them is in the Bridge, and none falls under 1a:

| New surface | Where | Closed-surface repair? | Tab-order fix? | Owner |
|---|---|---|---|---|
| Hearing status, AD-1378 S1-H (`perception/HearingStatus.tsx`, `HearingMuteButton.tsx`) | Mounted always at `App.tsx:140`; `position: fixed`, default corner `tr` (`useCameraStore.ts:21`), `top: 44`, `right: 8`, `zIndex: 999` (`HearingStatus.tsx:42,180-183`; pinned by `HearingStatus.test.tsx:623,637`) | No. It renders `null` when there is nothing to show (`:171`) and is never hidden by a transform. | No. Its stops (one Mute button per crew member) are on screen. | Its Mute button (`padding: '2px 6px'`, `fontSize: 9`, UA ring) is below 24 px: follow-up F13. Its block covers the open Bridge's first section header: follow-up F12 (AD-1308 slice 2). |
| Lessons tab, AD-1378 S2-H (`profile/ProfileLessonsTab.tsx`, `profile/lessons/*`) | An eighth tab of the crew room (`AgentProfilePanel.tsx:33`, rendered at `:774-776`) | No. The crew room renders `null` when closed (`AgentProfilePanel.tsx:366`; the component itself stays mounted at `App.tsx:121`, so its tab choice survives a close: corrected 2026-12-02 after the AD-1308 drafting call). | No: its stops exist only while the room is open. | AD-1308 slice 1 (the crew room, D6) inherits it: 6 raw `<button>`s, 3 `<input>`s, buttons and inputs under 24 px (11 px text, 3 px vertical padding: `lessonStyle.ts:37-39,49-51`), and a fourth hand-rolled dialog lifecycle (`LessonRecordings.tsx:287,350`; F6). |
| Compact root hearing lifecycle (`CompactApp.tsx`, `useHearingLifecycle.ts`) | `/#compact` only | n/a (renders nothing) | n/a | none |
| Monaco 0.58 (`workstation/MonacoSurface.tsx`) | Workstation | n/a | n/a | none |

**The cut still holds (revised 2026-12-02, same conclusion).** After 1a the Bridge is still no worse than today in every respect. The one new interaction is the hearing block (z 999) over the open Bridge (z 26). Today the Bridge header is about 40 px tall (`BridgePanel.tsx:392`, `padding: '12px 12px 10px'`), so the first section header (y about 40 to 70) already sits under the block's top edge at 44. After 1a the header grows to about 47 px, and that section header (y about 47 to 77) is still under the block. 1a neither creates nor removes the overlap (F12). The launcher grows from 18 to 24 px: its bottom edge moves from 30 to 36, still clear of the block's `top: 44`, and spec test 3 now asserts this (D15). The Lessons UI does not change the split either, because it lives in the crew room, which is AD-1308 slice 1's room and not the Bridge.

---

## 1. Problem (anchors re-read at `3e286500`)

1. **Closed surfaces stay in the Tab order (UX-22).** The Bridge is hidden by transform only: `BridgePanel.tsx:366-382` (`transform: open ? 'translateX(0)' : 'translateX(100%)'`, `pointerEvents: open ? 'auto' : 'none'`, no `inert`, no `aria-hidden`). The docked Ward Room (the default mode) does the same at `wardroom/WardRoomPanel.tsx:248-260`, and the docked Personnel console at `personnel/CrewPersonnelConsole.tsx:185-196`. The browser re-take on `3e286500` measured **12 of the first 14 Tab stops outside the viewport** at 390x844, 768x1024 and 1440x1000, every one a closed-Bridge control. Every other App overlay unmounts when closed.
2. **The Bridge has no open/close focus lifecycle.** No `.focus(`, `'Escape'` or `onKeyDown` in `BridgePanel.tsx`; opening leaves focus on the launcher, closing leaves it on a now-hidden control.
3. **The BRIDGE launcher is an invisible focus stop while the Bridge is open.** `IntentSurface.tsx:999-1022`: `opacity: bridgeOpen ? 0 : 1`, always tabbable, no `aria-expanded`, no `data-hxi-focus` (UA ring). The #1373 z-order repair (`BridgePanel.tsx:375`, `zIndex: 26` over the launcher's 25) fixed the pointer interception; the focus stop remains.
4. **Hit targets are below 24 px.** Re-take, Bridge open: 10 of 24 focusable controls are narrower or shorter than 24 px (`BRIDGE` 54x18, `Close Bridge` 22x16, the section `Expand` buttons 18x26, `Refresh approval queues` 14x19). No minimum is declared anywhere in `ui/src`.
5. **Communications Expand bypasses the Ward Room initializer (UX-13).** `bridge/stations.tsx:94` runs `useStore.setState({ wardRoomOpen: true, wardRoomView: 'channels' })`; the station action at `:103-104` runs `openWardRoom()` (`store/useStore.ts:2510-2532`, was `:2508-2530`: fetch channels when empty, select the first, refresh unread). Re-take: after Expand, 0 `openWardRoom` calls and 0 channels; after the action, 1 call, 2 channels, `chan-general` active.
6. **Settings fields have no accessible names (UX-22).** Re-take over all 13 sections: 75 visible fields, 1 named, 26 placeholder-only, 48 unnamed. The 48 are `SettingsMain.tsx:125` (number) and `:157` (text): the label is a plain `<div>{field.label}</div>` (`:192`) with no association, and the description (`:194-198`) and error (`:202-209`) are not linked. The bool and enum controls (`:72-121`) are buttons named "ON"/"OFF" or the option text, with no `aria-pressed` and no tie to the field label. The search box `SettingsSidebar.tsx:87-92` has a placeholder only; the camera-binding select `sections/PerceptionLivePanel.tsx:427-429` has no name.
7. **No primitive or token layer exists** (Glob `ui/src/**/*{token,Token,theme,Theme,primitive,Primitive}*`: 0; Glob `ui/src/components/ui/**`: 0). The proto-primitives are local: `BARE_BUTTON` (`BridgePanel.tsx:37-56`), the `[data-hxi-focus]` ring (`approvals/HxiApprovalFocus.tsx:1-8`), the ApprovalsCenter dialog lifecycle (`approvals/ApprovalsCenterPanel.tsx:101-148`).

---

## 2. Solution

Smallest design that settles the slice:

- **Tokens as TypeScript constants** in `components/ui/tokens.ts`, holding only values already in use (no new colour, HXI #3), plus named z-layers. Inline styles stay the codebase's idiom (0 CSS files, 0 `var(--`).
- **Four primitives with a production consumer in 1a:** `Button` (the lifted `BARE_BUTTON` plus a 24x24 minimum and the focus hook), `IconButton` (required accessible name), `Disclosure` (`aria-expanded`), and `useField` (label, description and error ids). Each renders exactly one element.
- **One lifecycle hook and one helper** in `components/ui/overlay.ts`: `useOverlayLifecycle` (opener capture, initial focus, Escape, guarded focus return) and `closedSurfaceProps(open)` (`inert` plus `aria-hidden` when closed).
- **Consumers in 1a:** `BridgePanel` (all 7 shell controls, the heading, the panel root), the extracted `bridge/BridgeLauncher.tsx`, the docked Ward Room and Personnel roots (`closedSurfaceProps` only), `stations.tsx` (Expand through `openWardRoom()`; accents from tokens), `SettingsMain`, `SettingsSidebar`, `PerceptionLivePanel` (names only, no pixels).
- **A guard** that fails on any raw control in the converted files.

Heavier designs rejected:

| Rejected | What it would add | Why 1a does not need it |
|---|---|---|
| React Aria, Radix or another primitive library | A dependency, a licence check, a second styling model | Native elements plus one lifted hook cover Button, Disclosure and field naming. Revisit in the slice that needs Menu or Combobox, after batch F (D2). |
| CSS custom properties or a stylesheet for tokens | A CSS pipeline the app does not have | 0 CSS files today; AD-1313 owns any visual-language move to a stylesheet. |
| A shared overlay manager or mutual exclusion between panels | A new store slice and host lifecycle | That is AD-1308's host; 1a gives it the hook it needs (B7). |
| Migrating ApprovalsCenterPanel and the other two dialog lifecycles onto the hook now | Touching #1166/#1175-owned approval UI | Out of the Bridge shell; follow-up F6 (the Dialog slice). |
| Shipping `Toggle` and the stacked `Field` component in 1a | Two primitives with no 1a consumer | #1142 acceptance line 1 forbids an unused library; their first consumers are 1b's `BridgeEnvironment` and `BridgeSystem`. |
| Pixel-diff screenshot baselines | Committed PNGs per viewport, a rebaseline workflow | The WebGL canvas and font rasterization make them flaky; computed-style and geometry assertions are reviewable (section 10). |

---

## 3. Decisions (settled; the orchestrator records them on #1142 as "decided by the Architect")

| # | Decision | Status vs the 2026-11-28 verification (§4) |
|---|---|---|
| D1 | Tokens are TypeScript constants; inline styles throughout; no CSS file. | Stands. |
| D2 | No new dependency in 1a or 1b. | Stands. |
| D3 | AD-1202 slice 1 is split into 1a and 1b (section 0). | Stands; the cut is re-checked and holds. |
| D4 | Voice picker becomes a native `<select>`, volume a visible labelled range. | Stands, **in 1b** (not touched here). |
| D5 | **Changed.** While the Bridge is open the launcher gets `tabIndex={-1}` and `aria-expanded="true"`, and stays **in the accessibility tree** (no `aria-hidden`, no `inert`). | Reason: the measured defect is the Tab stop, which `tabIndex=-1` removes. Hiding the launcher from assistive technology would hide the control that reports and toggles the panel's state, and it breaks four existing assertions for no user benefit: `ApprovalsInBridge.test.tsx:177,186` and `e2e/crew-session-live-refresh.spec.ts:413,443` query the launcher by role while the Bridge is open. MDN also scopes `inert` to sections, recommending `disabled` for single controls. The opacity stays 0, so `ApprovalsKeyboard.bf724.test.tsx:173` holds unchanged. |
| D6 | The first AD-1308 room is the crew room. | Stands (not built here). |
| D7 | `WorkspacePanel` (AD-1023) is left alone. | Stands. Re-verified: `openWorkspace` has no caller anywhere, tests included (section 25). |
| D8 | Slice 2's navigation taxonomy is drafted with AD-1308 slice 2. | Stands. |
| D9 | **New.** 1a ships `Button`, `IconButton`, `Disclosure` and `useField`; `Toggle` and the stacked `Field` component move to 1b. | No unused primitive (#1142 acceptance line 1). |
| D10 | **New.** The Bridge heading becomes a real `<h2>` (`tabIndex=-1`, the open-focus target); the panel root gets `id="bridge-panel"`, `role="region"` and `aria-labelledby`. | The Captain's "the open Bridge focuses its heading". Changes one pin (`bf724:174`). |
| D11 | **New.** The focus ring is unchanged: the same `[data-hxi-focus]` CSS string, byte for byte, moved into `components/ui/FocusRingStyle.tsx`. It newly applies to the launcher, `Mark all read` and the heading, which had the UA ring or none. | Keeps HXI #3 and `bf724:525-526`. A 2 px ring (WCAG 2.4.13, AAA) is considered and deferred to AD-1313. |
| D12 | **New.** The lifecycle uses `useLayoutEffect` and returns focus only when focus is inside the surface (or on `body`) at the moment it closes. | Runs before the browser's focus fix-up for the newly `inert` subtree, so it is deterministic; it never steals focus from a room the Captain moved to. |
| D13 | **New.** Settings is relabelled, not resized: attributes only, no pixel change. Settings sizing and overflow belong to AD-1312. | Keeps 1a out of the Settings redesign. |
| D14 | **New, 2026-12-02.** The isolated spec fixtures `GET /api/hearing/state` as `{ "agents": [], "input": null }`. | The hearing block (AD-1378, mounted at `App.tsx:140`) fetches it on load (`useHearingLifecycle.ts:18`, `hearingApi.ts:77,151`). Unfixtured, the request is aborted (`e2e/_helpers.ts:226-227`), the store goes to `error`, and the block renders a problem panel at `top: 44`, `right: 8`, over the open Bridge's first section, which is Communications when there are no approvals (`stations.tsx:89`). That would make spec tests 3 and 5 depend on an unrelated surface. A valid empty answer is `ready` with no entries, so the block renders nothing (`HearingStatus.tsx:164-171`). A 503 `hearing_unavailable` would also hide it, but the isolation helper fulfils fixtures as JSON with status 200 only (`_helpers.ts:207`). |
| D15 | **New, 2026-12-02.** Spec test 3 also asserts that the launcher's bottom edge is at most 40 px (before opening). | AD-1378 placed the hearing block one step down so it clears the BRIDGE toggle, assuming a toggle about 20 px tall (`HearingStatus.tsx:35-42`; `HearingStatus.test.tsx:635-637`). 1a makes the toggle 24 px tall (bottom 36). The assertion proves in a real browser that the two still do not touch. The jsdom test `HearingStatus.test.tsx:637` compares literals, not the toggle, so it passes unchanged and is not edited. |
| D16 | **Revised 2026-12-02.** The `z` token for the 999 layer is `indicator`, not `cameraIndicator`. | Two surfaces use it now: `CameraLiveIndicator.tsx:130,393` and `HearingStatus.tsx:183`. No 1a code reads it, so the rename costs nothing, and it stops the name from inviting a camera-only reading. |

Nothing here needs the Captain: every decision is presentation and accessibility inside the #1360 direction, weakens no control, and reverses no recorded Captain decision.

---

## 4. Contracts (new modules)

All new files live in `ui/src/components/ui/`. Signatures are exact; bodies are the Builder's.

### 4.1 `tokens.ts`

```ts
export const color = {
  amber: '#f0b060',            // active / attention (BridgePanel.tsx:397, :450)
  textMuted: '#888',           // header controls (BridgePanel.tsx:406, :420)
  textDim: '#666',             // chevrons, expand (BridgePanel.tsx:128, :147)
  textFaint: '#666680',        // timestamps (BridgePanel.tsx:275)
  text: '#c8cee0',             // approval ask (BridgePanel.tsx:282)
  panel: 'rgba(10, 10, 18, 0.92)',
  panelEdge: 'rgba(240, 176, 96, 0.15)',
  hairline: 'rgba(255,255,255,0.06)',
  station: {                   // moved from STATION_META (stations.tsx:53-60), values unchanged
    communications: '#b080d0', personnel: '#50b0a0', science: '#5090d0',
    operations: '#d0a030', engineering: '#70a0d0', command: '#f0b060',
  },
} as const;
export const font = {
  mono: "'JetBrains Mono', monospace",
  sans: "'Inter', -apple-system, BlinkMacSystemFont, sans-serif", // index.html:19
} as const;
export const size = { minTarget: 24 } as const;          // WCAG 2.2 SC 2.5.8 (AA)
export const z = {
  hud: 20, launcher: 25, bridge: 26, room: 27, overlay: 30, modal: 40,
  welcome: 100, ambient: 200, cameraPreview: 998,
  indicator: 999,  // privacy indicators: CameraLiveIndicator.tsx:130,393 and HearingStatus.tsx:183 (D16, revised 2026-12-02)
} as const;
export const motion = { panelSlide: 'transform 0.25s ease-out', fade: 'opacity 0.15s ease-out' } as const;
```

Only values already in the tree. `STATION_META` keeps its export and shape and reads its accents from `color.station` (so `stations.test.tsx:42-49` holds). The five other crew-department colour maps (`knowledge/colors.ts:6`, `bridge/BridgeCards.tsx:7`, `spatial/types.ts:34`, `chats/chatFilters.ts:21-22`, `profile/AgentProfilePanel.tsx:36`) are **not** touched (follow-up F7; they colour the orbs).

### 4.2 `FocusRingStyle.tsx`

`export const FOCUS_RING_CSS` = the exact string now at `approvals/HxiApprovalFocus.tsx:1-4`; `export function FocusRingStyle(): React.JSX.Element` renders `<style>{FOCUS_RING_CSS}</style>`. `HxiApprovalFocus.tsx` becomes a re-export (`export { FocusRingStyle as HxiApprovalFocus } from '../ui/FocusRingStyle';`) so its consumers' imports do not change. No global mount is added in 1a: every 1a primitive renders inside the Bridge tree or beside it in `IntentSurface`, where `BridgePanel` already mounts the style (`BridgePanel.tsx:386`).

### 4.3 `Button.tsx`

```ts
export type ButtonProps = Omit<React.ComponentPropsWithRef<'button'>, 'type'> & { type?: 'button' | 'submit' };
export function Button(props: ButtonProps): React.JSX.Element;
```

- Renders exactly one `<button>`: `type` defaults to `'button'`; `data-hxi-focus=""` always; style = the BF-724 `BARE_BUTTON` reset (lift it from `BridgePanel.tsx:37-56` with its comment), then the caller's `style`, then `boxSizing: 'border-box'`, `minWidth: size.minTarget`, `minHeight: size.minTarget` (the minimums are applied last and cannot be lowered by a caller).
- Never sets `outline` inline (the BF-724 rule; `bf724:503`).
- `disabled` passes through natively. No `pending` state in 1a (first consumer: 1b's Shutdown confirm).

### 4.4 `IconButton.tsx`

```ts
export type IconButtonProps = Omit<ButtonProps, 'aria-label' | 'children'> & { label: string; children: React.ReactNode };
export function IconButton(props: IconButtonProps): React.JSX.Element;
```

- `label` is required by type and becomes `aria-label`. `title` passes through only when the caller gives it (the Expand control keeps `title="Expand to full view"`, which `ApprovalsInBridge.test.tsx:269-270` queries).
- The glyph renders inside `<span aria-hidden="true" style={{ display: 'contents' }}>` (no layout box; Glyphs carry no `aria-hidden`, `icons/Glyphs.tsx:18-22`).
- A runtime guard is not added: a missing `label` is a type error (the boundary test uses `@ts-expect-error`); an empty string type-checks and is not caught by the type (corrected 2026-12-02 after the M1 review).

### 4.5 `Disclosure.tsx`

```ts
export type DisclosureProps = Omit<ButtonProps, 'aria-expanded' | 'onClick'> & {
  expanded: boolean; onToggle: () => void; controls?: string;
};
export function Disclosure(props: DisclosureProps): React.JSX.Element;
```

One `<button>` (no wrapper: `e2e/fault-visibility.spec.ts:137` and `ApprovalsInBridge.test.tsx:269` walk to its parent row). `aria-expanded={expanded}`; `aria-controls={expanded && controls ? controls : undefined}` (never points at an id that is not rendered). Its accessible name stays its visible content (WCAG 2.5.3), so `bf724:335` `/Approvals \(1\)/i` and `fault-visibility.spec.ts:135` `'Faults (1)'` hold.

### 4.6 `useField.ts`

```ts
export interface FieldA11y {
  labelId: string;
  descriptionId: string | undefined;
  errorId: string | undefined;
  /** Spread on an input, select or textarea, or on a single button control. */
  controlProps: { 'aria-labelledby': string; 'aria-describedby'?: string; 'aria-invalid'?: true };
  /** Spread on the container of a set of option buttons. */
  groupProps: { role: 'group'; 'aria-labelledby': string; 'aria-describedby'?: string };
}
export function useField(options: { hasDescription: boolean; hasError: boolean }): FieldA11y;
```

Ids from `React.useId()`. `aria-describedby` lists the description id then the error id, present ones only; `aria-invalid: true` only when `hasError`. Association is by `aria-labelledby`, not by turning the label `div` into a `<label>`, so no element and no pixel changes (D13).

### 4.7 `overlay.ts`

```ts
export interface OverlayLifecycleOptions {
  open: boolean;
  onClose: () => void;
  containerRef: React.RefObject<HTMLElement | null>;
  initialFocusRef?: React.RefObject<HTMLElement | null>;  // default: containerRef
  fallbackFocus?: () => HTMLElement | null;                 // when the captured opener is gone
  closeOnEscape?: boolean;                                  // default true
}
export interface OverlayLifecycle { onKeyDown: (event: React.KeyboardEvent<HTMLElement>) => void }
export function useOverlayLifecycle(options: OverlayLifecycleOptions): OverlayLifecycle;
export function closedSurfaceProps(open: boolean): { inert: boolean; 'aria-hidden': true | undefined };
```

Behaviour. Both transitions run in the BODY of a `useLayoutEffect` keyed on `open`, never in a cleanup: React runs a layout cleanup in the mutation phase and then re-focuses the element that was focused before the commit if it is still in the document, so a restore made in a cleanup is undone on a surface that stays mounted (the Bridge). A separate unmount cleanup covers an unmount while open. (Built that way 2026-12-02: the M1 Builder found the cleanup defeat in `react-dom` 19.2.4 and the review confirmed it; the draft said "all in one effect plus a cleanup".)

| Event | Behaviour |
|---|---|
| Becomes open (including first mount with `open=true`) | Capture the opener: `document.activeElement` if it is an `HTMLElement`, not `document.body`, and not inside the container. Then focus `initialFocusRef ?? containerRef` with `{ preventScroll: true }` (the panel is `position: fixed` and mid-slide). |
| First mount with `open=false` | Nothing. |
| Becomes closed | Only if `document.activeElement` is inside the container, or is `body`/`null`: focus the opener if it is connected and not inside an `[inert]` ancestor, else `fallbackFocus?.()`, else nothing. Clear the opener. If focus is elsewhere (the Captain moved into a room), do nothing. |
| Unmount while open | The same rule as closing. (The crew room does not use this row: it stays mounted and renders `null` when closed, `AgentProfilePanel.tsx:366`, `App.tsx:121`; it meets the "Becomes closed" row. Corrected 2026-12-02.) |
| StrictMode effect replay on a surface that stays (added 2026-12-02, M1 review round 1) | The simulated unmount restores as the row above says but keeps the session, marked ended; the replayed open effect resumes it (the same opener, focus moves in again). A replay never captures the element the cleanup just focused as an opener, and the close that follows restores to the original opener or the live fallback. |
| The container node is replaced during one open session (a changed `key`; added 2026-12-02) | The session follows the current node: the close rule compares focus with the node that exists now. |
| React `Activity` hides an open surface (added 2026-12-02, M1 review round 2) | Hiding runs the unmount cleanup like a real unmount: it applies the close rule above once and keeps the session, marked ended. Revealing runs the effect bodies again with the latest props: if `open` is still true the session resumes (the same opener); if `open` became false while hidden, the close finds the ended session and clears it without applying the rule a second time. |
| `Escape` keydown on the container while open and `!event.defaultPrevented` | `preventDefault()`, `stopPropagation()`, `onClose()`. Not when closed, not when `closeOnEscape === false`. |

`closedSurfaceProps(open)` returns `{ inert: !open, 'aria-hidden': open ? undefined : true }` (never `aria-hidden="false"`). React 19 renders boolean `inert` as `inert=""` and omits it when `false`; `@types/react` 19 types it `inert?: boolean` (`node_modules/@types/react/index.d.ts:2854`). Do **not** pass `''` or `'true'` (React 18 idioms; `''` is falsy in React 19).

No focus trap: the Bridge is non-modal. The ApprovalsCenter trap (`ApprovalsCenterPanel.tsx:114-148`, with its `'*'`-walk note) stays where it is.

### 4.8 `bridge/BridgeLauncher.tsx`

```ts
export const BRIDGE_PANEL_ID = 'bridge-panel';
export const BRIDGE_LAUNCHER_ID = 'bridge-launcher';
export function BridgeLauncher(props: { open: boolean; badgeCount: number; onToggle: () => void }): React.JSX.Element;
```

A `Button` with `id={BRIDGE_LAUNCHER_ID}`, `aria-expanded={open}`, `aria-controls={BRIDGE_PANEL_ID}`, `tabIndex={open ? -1 : undefined}`, text `'BRIDGE' + (badgeCount > 0 ? ` (${badgeCount})` : '')` (the accessible name every test matches with `/^BRIDGE/`), and the style of `IntentSurface.tsx:1001-1019` verbatim except `zIndex: z.launcher`, `fontFamily: font.mono`, `transition: motion.fade`, plus the primitive's 24 px minimum. `opacity: open ? 0 : 1` and `pointerEvents: 'auto'` are kept.

---

## 5. Implementation sections

Each section builds on its own and is listed with the milestone that owns it (section 13).

### Section 1 (M1): primitives, tokens, overlay, focus style

Create the seven `components/ui/` files of section 4 (`tokens.ts`, `FocusRingStyle.tsx`, `Button.tsx`, `IconButton.tsx`, `Disclosure.tsx`, `useField.ts`, `overlay.ts`) and their tests (section 6.1-6.6). Replace `approvals/HxiApprovalFocus.tsx` with the re-export:

SEARCH (`ui/src/components/approvals/HxiApprovalFocus.tsx`, whole file):
```tsx
const FOCUS_RING_CSS = `
[data-hxi-focus]:focus{outline:none}
[data-hxi-focus]:focus-visible{outline:1px solid #f0b060;outline-offset:-1px}
`;

export function HxiApprovalFocus(): React.JSX.Element {
  return <style>{FOCUS_RING_CSS}</style>;
}
```
REPLACE:
```tsx
/* AD-1202 1a: the ring moved, byte for byte, to the shared control layer. This
 * name stays so its consumers keep their imports. */
export { FocusRingStyle as HxiApprovalFocus } from '../ui/FocusRingStyle';
```

### Section 2 (M2): the launcher

Create `bridge/BridgeLauncher.tsx` (section 4.8). In `IntentSurface.tsx` replace lines 998-1022 (the `{/* ── Bridge toggle (AD-325) ── */}` comment through the closing `</button>`) with:

```tsx
      {/* ── Bridge launcher (AD-325; AD-1202 1a: shared Button, aria-expanded,
          out of the Tab order while the Bridge it opens covers it) ── */}
      <BridgeLauncher
        open={bridgeOpen}
        badgeCount={badgeCount}
        onToggle={() => useStore.setState((s) => ({ bridgeOpen: !s.bridgeOpen }))}
      />
```

and add `import { BridgeLauncher } from './bridge/BridgeLauncher';` beside `import { BridgePanel } from './BridgePanel';` (`:24`). `badgeCount` stays computed where it is (`:122-130`). Line 1025 (`<BridgePanel open={bridgeOpen} onClose=... />`) is unchanged.

### Section 3 (M2): the Bridge shell (`BridgePanel.tsx`)

| Element (line) | Change |
|---|---|
| `BARE_BUTTON` (`:21-56`) | Removed here; it lives in `Button.tsx` with its BF-724 comment. |
| Section disclosure (`:112-135`) | `Disclosure` with `expanded={open}`, `onToggle={() => setOpen(o => !o)}`, `controls={bodyId}` (`useId`), the same style (`flex: 1, minWidth: 0, display: 'flex', alignItems: 'center', gap: 6, padding: '8px 0', cursor: 'pointer'`) and the same children. The body `div` (`:157`) gets `id={bodyId}`. |
| Section expand (`:136-155`) | `IconButton label={`Expand ${title} to full view`} title="Expand to full view"`, the same style. |
| Approvals pulse (`:76-78`, `:101-103`) | `const reducedMotion = usePrefersReducedMotion();` (`hooks/usePrefersReducedMotion.ts:30`). When reduced: no `<style>` keyframes and no `animation`; the alerting edge stays `2px solid ${color}` at full colour, so the state is still shown. |
| `StationActionRow` (`:181-214`) | `Button`, the same `data-testid`, `aria-label` and style. |
| `ApprovalRow` (`:236-292`) | `Button`, the same `data-testid`, `data-queue`, `aria-label` and style (keep `width: '100%'`, `boxSizing`). |
| Panel root (`:366-382`) | `ref={panelRef}`, `id={BRIDGE_PANEL_ID}`, `data-testid="bridge-panel"`, `role="region"`, `aria-labelledby={headingId}`, `onKeyDown={lifecycle.onKeyDown}`, `{...closedSurfaceProps(open)}`; `zIndex: z.bridge`; `transition: reducedMotion ? 'none' : motion.panelSlide`; every other style key unchanged, `pointerEvents` included. |
| Heading (`:395-400`) | `<h2 ref={headingRef} id={headingId} tabIndex={-1} data-hxi-focus="" style={{ margin: 0, fontSize: 11, fontWeight: 700, letterSpacing: 2, textTransform: 'uppercase', color: color.amber }}>Bridge</h2>` |
| `Mark all read` (`:403-412`) | `Button`, the same style (`color: '#888', fontSize: 9, textDecoration: 'underline'`, the same `handleAckAll`). |
| Close (`:414-426`) | `IconButton label="Close Bridge"`, the same style (`color: '#888', fontSize: 16, padding: '0 4px', lineHeight: 1`). |
| Refresh (`:455-459`) | `IconButton label="Refresh approval queues" title="Refresh approval queues"`, the same style. |
| Lifecycle | `const lifecycle = useOverlayLifecycle({ open, onClose, containerRef: panelRef, initialFocusRef: headingRef, fallbackFocus: () => document.getElementById(BRIDGE_LAUNCHER_ID) });` |

Keep unchanged, because pins read them: the first JSX `return (` followed by a newline is still `BridgeSection`'s (`App.bf710.test.tsx:62`); `title="Approvals"`, `approvalsCenterOpen: true`, `(pendingApprovals.length > 0 || !approvalsEmpty) &&`, the `approvalsEmpty` declaration and the Approvals `<BridgeSection` props block ending on a line that is exactly `>` (`App.bf710.test.tsx:119-153`); `<HxiApprovalFocus />` inside the panel (`bf724:517-527`).

### Section 4 (M3): closed-surface repairs

`wardroom/WardRoomPanel.tsx:264` and `personnel/CrewPersonnelConsole.tsx:226`, in every display mode:

```tsx
<div data-testid="wardroom-panel" data-mode={displayMode} style={containerStyle} {...closedSurfaceProps(open)}>
```
```tsx
<div data-testid="personnel-console" data-mode={displayMode} style={containerStyle} {...closedSurfaceProps(open)}>
```

No other change (the floating and maximized branches already use `visibility: hidden`; the attributes are harmless there). No focus lifecycle for these two (follow-up F8, AD-1308).

### Section 5 (M3): Communications Expand

SEARCH (`ui/src/components/bridge/stations.tsx`):
```tsx
      count: ctx.dmChannelCount,
      onExpand: () => useStore.setState({ wardRoomOpen: true, wardRoomView: 'channels' }),
      body: () => (
```
REPLACE:
```tsx
      count: ctx.dmChannelCount,
      // AD-1202 1a (UX-13): the header Expand goes through the same public
      // initializer as the Ward Room action below (fetch channels when empty,
      // select the first, refresh unread). It keeps resetting the view to the
      // channel list, which openWardRoom alone does not do.
      onExpand: () => {
        useStore.getState().setWardRoomView('channels');
        void useStore.getState().openWardRoom();
      },
      body: () => (
```

`setWardRoomView` is `useStore.ts:2592`; `openWardRoom` is `:2510` (typed `(channelId?: string) => void` at `:838`, async in practice, so `void`). These lines moved by 2 since the draft, because AD-1378 added two imports at `:46-47`; the code is unchanged. Also point `STATION_META` accents at `color.station` (section 4.1).

### Section 6 (M3): Settings names

`settings/SettingsMain.tsx`, inside `FieldRow` (`:23-213`):

- `const a11y = useField({ hasDescription: Boolean(field.description), hasError: errors.length > 0 });`
- Number (`:125`) and text (`:157`) inputs: `{...a11y.controlProps}`.
- Bool button (`:72`): `{...a11y.controlProps}` and `aria-pressed={Boolean(value)}`. Its visible text stays ON/OFF; its name becomes the field label.
- Enum container (`:95`): `{...a11y.groupProps}`; each option button (`:99`): `aria-pressed={selected}`.
- Label `div` (`:192`): `id={a11y.labelId}`. Description `div` (`:195`): `id={a11y.descriptionId}`. Error `div` (`:203`): `id={a11y.errorId}`.
- Readonly and secret kinds (`:46-69`) are text, not controls: unchanged.

`settings/SettingsSidebar.tsx:87`: add `aria-label="Search settings"` (the placeholder stays). `settings/sections/PerceptionLivePanel.tsx:427`: add ``aria-label={`Camera for ${agentId}`}``. No style changes anywhere in Settings.

### Section 7 (M4): the guard

`ui/src/components/ui/__tests__/convertedAreas.guard.test.ts` imports `../../BridgePanel.tsx?raw` and `../../bridge/BridgeLauncher.tsx?raw` (the `?raw` idiom of `App.bf710.test.tsx:44-46`). For each converted file it fails on `<button\b`, `<input\b`, `<select\b`, `<textarea\b`, `role=["']button` and an `onClick=` inside a `div|span|li|tr|td|section|article|header|p|img|svg|g` opening tag, unless an `ALLOWLIST` entry `{ file, snippet, reason }` matches. It also fails when an allowlist entry no longer matches anything (a stale exclusion), when a converted file imports none of `./ui/Button`, `./ui/IconButton`, `./ui/Disclosure` (or `../ui/...`) (a vacuous scan), and, in a self-test, when the scanner does not flag a synthetic `<button onClick>` and a `<div onClick>`. The allowlist starts empty. 1b appends the seven `bridge/*` files.

### Section 8 (M4): the isolated browser spec

`ui/playwright.ad1202.config.ts` and `ui/vite.ad1202.config.ts`, cloned from `playwright.issue1369.config.ts` and `vite.issue1369.config.ts`: environment variable `PROBOS_AD1202_PORT`, default **5193** (unused: section 25), `host: '127.0.0.1'`, `strictPort: true`, `proxy: {}`, `hmr` on the same port, `testMatch: 'ad1202-bridge-shell.spec.ts'`, `workers: 1`, `retries: 0`, `reuseExistingServer: false`, `serviceWorkers: 'block'`, `outputDir: './test-results/ad1202'`, and three projects: `w390` (390x844), `w768` (768x1024), `w1440` (1440x1000), all `isMobile: false, hasTouch: false`. Spec `ui/e2e/ad1202-bridge-shell.spec.ts`, specified in section 9.

---

## 6. Vitest tests (named cases)

### 6.1 `ui/src/components/ui/__tests__/tokens.test.ts`
1. `z-layers keep today's order and values` (hud 20 < launcher 25 < bridge 26 < room 27 < overlay 30 < modal 40).
2. `station accents equal STATION_META's` (each `STATION_META[id].accent === color.station[id]`).
3. `every colour is a value already in the tree` (a fixed list of the literals cited in 4.1).
4. `minTarget is 24`.
5. `FOCUS_RING_CSS equals the pre-1a ring, byte for byte` (the literal from `HxiApprovalFocus.tsx:1-4` at `3e286500`).

### 6.2 `Button.test.tsx`
1. `renders one button of type button with the focus hook`.
2. `applies the bare reset: fontFamily inherit, border none, textAlign left, no inline outline`.
3. `keeps 24 px minimums even when the caller passes minWidth 0`.
4. `caller style wins over the reset except the minimums and box sizing`.
5. `disabled blocks activation` (Enter, Space and click).
6. `Enter and Space both activate` (native button).
7. `forwards a ref and arbitrary data attributes`.

### 6.3 `IconButton.test.tsx`
1. `accessible name is the label, not the glyph`.
2. `glyph wrapper is aria-hidden and has no layout box` (`display: contents`).
3. `title is rendered only when given`.
4. `label is required` (a `// @ts-expect-error` render without `label`; `tsc -b` proves it).

### 6.4 `Disclosure.test.tsx`
1. `aria-expanded tracks the prop`.
2. `aria-controls is set only while expanded`.
3. `the name is the visible content`.
4. `renders no wrapper: its parent is the caller's element`.

### 6.5 `useField.test.tsx`
1. `a control named by its label` (`getByLabelText`).
2. `description linked` (`toHaveAccessibleDescription`).
3. `error linked after the description, with aria-invalid`.
4. `no description and no error: no aria-describedby, no aria-invalid`.
5. `group props name a set of option buttons`.
6. `two fields never share an id`.

### 6.6 `overlay.test.tsx`
1. `open moves focus to the initial target without scrolling` (spy on `focus` arguments).
2. `close returns focus to the opener`.
3. `close with the opener removed falls back`.
4. `close with no opener and no fallback does nothing and does not throw`.
5. `close does not steal focus that moved outside the surface`.
6. `Escape closes only while open, and stops propagation` (an outer `onKeyDown` spy stays uncalled).
7. `Escape already handled by a child (defaultPrevented) is ignored`.
8. `closeOnEscape false ignores Escape`.
9. `first mount closed does nothing`.
10. `first mount open captures the opener and focuses in`.
11. `unmount while open returns focus`.
12. `closedSurfaceProps(false) gives inert and aria-hidden true; closedSurfaceProps(true) gives neither attribute` (render and read the attributes: `inert=""` present or absent, `aria-hidden` absent when open, never `"false"`).
13. `StrictMode's effect replay does not capture the fallback as the opener` (added 2026-12-02, M1 review round 1: no opener, a fallback, `reactStrictMode: true`; after the replay the session still has no opener, and the close restores to the live fallback).
14. `a surface replaced during one open session still counts as the surface when it closes` (added 2026-12-02, M1 review round 1: the `Host` helper's `version` prop re-keys the container node while the hook stays).
15. `a session that ended while its surface was hidden is not restored again when it closes during the hide` (added 2026-12-02, M1 review round 2: `Activity` from `react`, every step `await act(async ...)`; hide an open surface that had no opener, which restores once, to the fallback; reset the spy; blur whatever holds focus; close while hidden; reveal: `fallbackFocus` is not called again and `body` keeps focus).

### 6.7 `ui/src/components/bridge/__tests__/BridgeShell.ad1202.test.tsx` (the mounted exemplar)
Harness: `<IntentSurface /><ApprovalsCenterPanel />` as `ApprovalsKeyboard.bf724.test.tsx:114-121`, its `resetApprovalState` and `approvalsFetch` shapes.
1. `closed Bridge carries inert and aria-hidden; open Bridge carries neither`.
2. `launcher: aria-expanded and aria-controls track the Bridge; tabIndex -1 only while open; still found by role while open`.
3. `Enter on the launcher opens the Bridge and focuses its heading`.
4. `Escape inside the Bridge closes it and returns focus to the launcher`.
5. `Close Bridge returns focus to the launcher`.
6. `opened by another opener (a button outside), closing returns focus to that opener`.
7. `closing while focus is in another surface leaves focus there`.
8. `every shell control is a Button primitive` (each has `data-hxi-focus`, `type="button"`, inline `minWidth`/`minHeight` `24px`).
9. `styles the 1a migration must not change` (inline values, as today): disclosure `padding: 8px 0`; expand `padding: 8px 4px`, `font-size: 10px`, `color: #666`; station row `padding: 5px 6px`, `border-radius: 4px`, `width: 100%`; approval row `padding: 5px 6px`; close `font-size: 16px`, `padding: 0 4px`, `line-height: 1`, `text-align: center` (the old button took the UA's centring, which the shared reset's start edge would replace); mark-all-read `font-size: 9px`, `text-decoration: underline`; launcher `top: 12px`, `right: 12px`, `padding: 3px 8px`, `font-size: 9px`, `letter-spacing: 1px`, `z-index: 25`; panel `width: 380px`, `z-index: 26`, `right: 0`.
10. `reduced motion: no slide transition and a steady attention edge` (stub `matchMedia` for `(prefers-reduced-motion: reduce)`).
11. `the #1373 source check still cancels a pending open when the Bridge closes` (cross-seam): open the Bridge, put an `action_required` notification in the store, activate `Open room context` with a never-resolving context fetch (the shape of `BridgeNotifications.test.tsx:269-289`), close the Bridge, then expect `notificationNavigation` to be `null` and the card's status (query with `{ hidden: true }`: the card is now inside `aria-hidden`) to read `cancelled`.
12. `the same cancellation from inert and aria-hidden alone` (a wrapper with `{...closedSurfaceProps(false)}` and `pointerEvents: 'auto'`): pins that the observer reacts to the new attributes, not only to `pointerEvents`.
13. `opened with nothing focused, closing falls back to the launcher` (added after the round-1 review of M2: the body is focused, the Bridge opens through `useStore.setState({ bridgeOpen: true })`, Escape closes it, and the launcher has focus). Cases 4 and 5 reach the launcher through the opener path (the launcher was the opener), so only this case pins `BridgePanel`'s `fallbackFocus` wiring.

Extend existing files (additions only):
- `bridge/__tests__/stations.test.tsx`: `AD-1202 1a: Communications Expand runs openWardRoom and resets the view to channels` (spy `openWardRoom` via `useStore.setState`, as `IntentSurface.commandPalette.test.tsx:71-79`; seed `wardRoomView: 'dms'`; expect one call and `'channels'`).
- `settings/sections/__tests__/PerceptionLivePanel.cameraBindings.test.tsx` after `:104`: `expect(select).toHaveAccessibleName('Camera for e1')`.

### 6.8 `ui/src/components/settings/__tests__/SettingsLabels.ad1202.test.tsx`
Seed `useSettingsStore` with the snapshot shape of `SettingsPanel.test.tsx:25-70`, plus one int, one float and one bool field with descriptions and one apply error.
1. `number and text fields are named by their labels`.
2. `descriptions and errors are linked; aria-invalid only with an error`.
3. `bool control is named by its label and reports aria-pressed`.
4. `enum options sit in a group named by the label; the selected option is pressed`.
5. `readonly and secret rows are unchanged text`.
6. `the search box is named Search settings`.
7. `no control in the panel is placeholder-only or unnamed` (walk every `input, select, textarea, button` in `settings-panel`; each has a non-empty accessible name).

### 6.9 `ui/src/components/ui/__tests__/closedSurfaces.ad1202.test.tsx`
1. For Ward Room and Personnel in each of `docked`, `floating`, `maximized`: closed carries `inert` and `aria-hidden`; open carries neither; `containerStyle` is unchanged (`transform`, `visibility`, `pointerEvents` read back as today). Harness: `WardRoomPanel.windowmode.test.tsx` and `CrewPersonnelConsole.test.tsx`.

### 6.10 Pin-test changes (update, never delete; reason recorded inline)

| File:line | Old | New | Reason |
|---|---|---|---|
| `components/approvals/__tests__/ApprovalsKeyboard.bf724.test.tsx:174` | `screen.getByText('Bridge', { selector: 'span' })` | `screen.getByRole('heading', { name: 'Bridge' })` | D10: the heading is now an `<h2>` and the open-focus target. `:175`'s `parentElement!.parentElement!` still reaches the panel root (heading, then header row, then root). |
| same test, after `:173` | (none) | `expect(toggle).toHaveAttribute('tabindex', '-1'); expect(toggle).toHaveAttribute('aria-expanded', 'true');` | D5: the launcher leaves the Tab order but stays a named control. Addition. |
| same test, after `:185` | (none) | `expect(panel).toHaveAttribute('inert'); expect(panel).toHaveAttribute('aria-hidden', 'true'); expect(toggle).toHaveFocus(); expect(toggle).toHaveAttribute('aria-expanded', 'false');` | The closed panel is inert and focus returned. Addition. |
| `components/bridge/__tests__/BridgeFaults.test.tsx:136` (added 2026-12-02, decided by the Architect) | `screen.getByRole('status', { name: 'Fault reports status' })` | the same with `{ name: 'Fault reports status', hidden: true }`, and an inline comment giving the reason | D5 and 4.7: the closed Bridge is out of the accessibility tree by design, so a role query skips it. The test reads the panel's DOM state (a never-opened Bridge makes no request and says "Not requested"), not what assistive technology is offered. A query option only: the assertion is unchanged. It is the one role query in that file that runs while the Bridge is closed (`:140` and the rest mount or rerender open first). The M2 Builder stopped on it under 26-6; the draft's "must pass unchanged" list was wrong for this line. |

Every other pin the slice touches **must pass unchanged**, because 1a keeps what they read:

| Pin | Why it holds |
|---|---|
| `bf724:173` `opacity` `'0'` | Opacity kept (D5). |
| `bf724:176-178,185` pointer events and z order | `pointerEvents` unchanged; `z.bridge` 26 > `z.launcher` 25. |
| `bf724:179-181` Close has `type="button"` and `data-hxi-focus` | `IconButton` sets both. |
| `bf724:482-515` UA chrome neutralised, width and box sizing | `Button` carries the lifted reset; `ApprovalRow` keeps `width: 100%`. |
| `bf724:517-527` ring CSS | `FOCUS_RING_CSS` is byte-identical and still mounted in the panel. |
| `StationRowsKeyboard.bf725.test.tsx:52-181` | Rows stay buttons with `data-testid`, `aria-label="Open …"`, `data-hxi-focus`, inline `boxSizing` and `fontFamily: inherit`; headers stay buttons with `aria-expanded`. |
| `App.bf710.test.tsx:62-164` | Section 3, "Keep unchanged". The App tree gains nothing. |
| `ApprovalsInBridge.test.tsx:171-186,269-274` | Launcher found by role while open (D5); `title="Expand to full view"` kept; the disclosure is one element. |
| `AgentProfilePanel.threadKeyed.test.tsx:183-220` | z order unchanged; the dialog's Escape stops in the dialog (it is not inside the Bridge's DOM). |
| `BridgeNotifications.test.tsx` (whole file) | `BridgeNotifications.tsx` is not edited. |
| `perception/__tests__/HearingStatus.test.tsx:617-660` (added 2026-12-02) | It compares the block's inline `top` with literals (`12 + 20`) and never renders the toggle; the block's code is not edited. The real-browser clearance is spec test 3 (D15). |
| `e2e/fault-visibility.spec.ts:135-177` | Names and the parent-row walk kept. |
| `e2e/crew-session-live-refresh.spec.ts:236-265,342,362,410-451` | Static check only (it runs under the default config, which proxies to the live vessel, so it is **not run** in this build): the launcher keeps its name and opacity; the spec never queries Bridge content while the Bridge is closed. |

---

## 7. What jsdom proves and what only a browser proves

| Property | jsdom (Vitest) | Browser (isolated Playwright) |
|---|---|---|
| `inert`/`aria-hidden` attributes are set and cleared | Yes | Yes |
| A closed surface is **removed from the Tab order** | No: jsdom and user-event ignore `inert` | **Yes**: the 14-step Tab walk |
| Focus moves in on open, returns on close, Escape closes | Yes (`focus()` and `activeElement` are real) | Yes, with real keyboard events |
| Hit size at least 24x24 CSS px | No: jsdom has no layout | **Yes**: `getBoundingClientRect` |
| Computed font family and other inherited styles | No: inline only | **Yes** |
| Reachability (a control is not covered) | No | Report-only `elementFromPoint` |
| Accessible names | Yes (dom-testing-library) | Yes (scan) |
| Reduced motion | Yes (stubbed `matchMedia`) | Not asserted |
| #1373 cancellation | Yes (MutationObserver runs in jsdom) | Not required |

---

## 8. The `inert` mechanics

- **React and types.** React 19.2.4 (`node_modules/react/package.json:7`) supports `inert` as a boolean; `@types/react` 19 types it `inert?: boolean | undefined` (`index.d.ts:2854`). No module augmentation, no `''` or `'true'` strings. Production uses it nowhere today (`rg inert ui/src` finds only the observer's read at `BridgeNotifications.tsx:103,142` and comments).
- **Why `aria-hidden` as well.** `inert` already removes the subtree from the accessibility tree in browsers; `aria-hidden` is kept because jsdom and dom-testing-library ignore `inert`, so the closed state would otherwise be invisible to the unit tests, and because the #1373 observer already treats `aria-hidden="true"` as hidden (`:103`). Focus never stays inside an `aria-hidden` subtree: `inert` removes it in the same commit, and the lifecycle moves it out in a layout effect.
- **The #1373 observer.** `BridgeNotifications.tsx:99-144` cancels a pending open when the card or any ancestor becomes `hidden`, `inert`, `aria-hidden="true"`, `display: none`, `visibility: hidden` or `pointerEvents: none`, and it observes `style`, `class`, `hidden`, `inert` and `aria-hidden` on every ancestor. The closed Bridge is already `pointerEvents: none` (`BridgePanel.tsx:381`), so closing the Bridge during a pending open **already** cancels it. 1a adds `inert` and `aria-hidden` in the same commit as the `style` change: the observer receives one batch and cancels once. **Nothing changes in behaviour**; tests 6.7-11 and 6.7-12 pin it. Opening is unaffected: no pending open can start while the Bridge is closed, because `sourceVisible()` returns false at `:108`. 1a never auto-closes the Bridge, so the "open the room, then close the Bridge" order AD-1308 must keep is not touched here.
- **Escape and portals.** No `bridge/*` component uses `createPortal` or handles Escape (`rg` in section 25), so the Bridge's Escape cannot be triggered from a portalled child, and no inner control loses an Escape it needed. `ShipsLockerPanel`'s window listener (`bridge/ShipsLockerPanel.tsx:162`) is outside the Bridge; the Bridge's `stopPropagation` keeps one Escape from closing both.

---

## 9. The browser spec (`ui/e2e/ad1202-bridge-shell.spec.ts`)

Setup for every test: `installIssue1369Isolation(context, { baseURL, agents, generation, assetPaths, fixtures })` (`e2e/_helpers.ts:122-274`), `assetPaths` as `conversation-viewport.spec.ts:44-57`, `page.goto('/#desktop')` (forces the desktop shell, `entryRoute.ts:8-13`). Fixtures are exact `METHOD path?search` keys: start with `GET /api/config/avatars-enabled`, the approvals reads (one capability row shaped like `ApprovalsInBridge.test.tsx:33-47`, so the approval row and Refresh exist), `GET /api/faults…` (empty), the Ward Room reads (`GET /api/wardroom/channels` returning two channels, `chan-general` first; `notifications`; `dms`), `GET /api/config` (section 12) and `GET /api/hearing/state` returning `{ "agents": [], "input": null }` (D14, revised 2026-12-02: the hearing block then renders nothing). Add any further key by reading `evidence.deniedHttp` from a first run; never widen a key to a prefix. Fixtures answer with status 200 only (`_helpers.ts:207`), so a fixture cannot stand in for an error status. An unread notification for `Mark all read` is placed through `window.__store.setState` (`useStore.ts:4253`, dev only; was `:4236-4238`). After every test: `expect(isolation.escapedHttp).toEqual([])`, `expect(isolation.escapedSockets).toEqual([])`, `expect(isolation.browserErrors).toEqual([])`.

1. **`with every panel closed, 14 Tab steps never land outside the viewport`.** Focus `[data-testid="crew-collab-pill"]`, press Tab 14 times. Each step: if `document.activeElement` is `body` (focus wrapped), it passes; otherwise its rect lies within `[0, innerWidth] x [0, innerHeight]` (0.5 px tolerance, the re-take's test) and it has no `[inert]` or `[aria-hidden="true"]` ancestor. Record, report-only, whether `elementFromPoint` at its centre resolves inside it (the CANVAS tab under the Crew pill is a known residual, follow-up F4).
2. **`the open Bridge focuses its heading; Escape closes it and returns focus to the launcher`.** Focus the launcher, press Enter: the heading is focused and the panel has no `inert`. Press Tab once: focus is inside `#bridge-panel`. Press Escape: `bridgeOpen` is false, the panel has `inert`, the launcher is focused. Open again, focus `Close Bridge`, press Enter: the launcher is focused. While open, the launcher has `tabindex="-1"` and `aria-expanded="true"`.
3. **`every migrated control is at least 24x24 CSS px and keeps the panel font`.** With the Bridge open, Communications expanded and the unread notification placed: measure the launcher (before opening), `Close Bridge`, `Mark all read`, every `#bridge-panel button[aria-expanded]`, every `Expand … to full view`, the approval row and `Refresh approval queues`; then expand every other station section (a section mounts its rows only while it is open; revised 2026-12-03, M4 review round 1) and measure every `Open …` station row, whose `data-testid` set must equal the 15 action ids of `stations.tsx` (a sorted constant in the spec, updated when a station gains or loses an action). Each has width and height of at least 24, and a computed `font-family` starting with `"JetBrains Mono"`. The panel's box: `right` equals `innerWidth`, width `min(380, innerWidth)`. Before the Bridge opens, the launcher's `getBoundingClientRect().bottom` is at most 40, clear of the hearing block's `top: 44` (D15, revised 2026-12-02).
4. **`every visible Settings field has an accessible name`.** `page.goto('/#desktop&view=settings')` (`deepLinkView.ts:48-56`). For each section of the fixture, select it and walk every visible (non-zero rect) `input, select, textarea` and every `button[aria-pressed]` inside `[data-testid="settings-panel"]`: each has a non-empty accessible name from `aria-labelledby`, `aria-label` or a `<label>` (the re-take's method), and none is placeholder-only. Also record, report-only, the same scan over the whole document, so the build report can name the fields outside Settings that remain (section 12).
5. **`Communications Expand loads channels`.** Open the Bridge, expand Communications, activate `Expand Communications to full view`. Then: the `GET /api/wardroom/channels` fixture was delivered once; `wardRoomChannels` has 2 entries, `wardRoomActiveChannel` is `chan-general`, `wardRoomView` is `channels` (via `window.__store`); `[data-testid="wardroom-panel"]` has no `inert` and contains the first channel's name.

Screenshots: one of the open Bridge per project, saved under `test-results/ad1202/` for the build report. Not committed and not asserted.

---

## 10. Proof that nothing else moved

**What changes on screen in 1a:**
1. The launcher is at least 24 px tall (was 18) and shows the amber ring instead of the UA ring when keyboard-focused; it is still at top 12, right 12.
2. Bridge header: `Close Bridge` is 24x24 (was 22x16) and `Mark all read` is at least 24 px tall (was about 11), so the header row grows by up to 8 px and the content below moves down by the same amount.
3. Section `Expand` buttons are 24 px wide (were 18); `Refresh approval queues` is 24x24 (was 14x19); station rows are at least 24 px tall (were about 23).
3a. Typeface and alignment, which follow from the shared reset and which spec test 3 already asserts for the font. The differences the reset causes are listed here. `Mark all read`, the header's only text-labelled button, renders in the panel's JetBrains Mono (it was the browser's button face); its 9 px size, colour and underline are unchanged, and its width follows the new face. Its text is start-aligned instead of centred, which shows only if the label wraps onto a second line. `Close Bridge` also takes the panel's face; it draws only an inline icon, so no text changes, but the icon's vertical position follows the face's metrics and may move by a fraction of a pixel (not measured). The icon stays horizontally centred in the larger target (its style sets `text-align: center`, overriding the reset's start edge; test 6.7-9). The launcher is start-aligned instead of centred, which likewise shows only if its label wraps. The section disclosure's `min-width: 0` is overridden by the 24 px minimum, so it can no longer shrink below 24 px in a flex row.
4. The heading and `Mark all read` show the amber ring when focus lands on them by keyboard (D11). `Mark all read` showed the browser's own ring before; the heading took no focus and showed none.
5. Reduced-motion users only: the Bridge appears without sliding, and the Approvals edge is steady instead of pulsing.
6. Not visible, but measurable: the closed Bridge, the closed docked Ward Room and the closed docked Personnel console leave the Tab order and the accessibility tree; the launcher leaves the Tab order while the Bridge is open.

**How the Builder shows everything else is unchanged** (chosen: style and geometry assertions plus a bounded footprint; rejected: pixel-diff screenshot baselines, section 2):
- **Footprint.** The diff touches only the files in section 13. No global CSS is added; the one CSS string moves byte-identical (a test compares it to the literal).
- **Inline styles.** Test 6.7-9 asserts the pre-1a values of every migrated control. The existing pins `bf724:482-515` and `bf725:159-181` pass unchanged.
- **Computed styles and geometry in a real browser.** Spec test 3 checks the font family and the panel's box at three viewports.
- **Settings.** Attributes only: the Settings test files listed in M3 pass unchanged, and a reviewer sees no `style` key change in `SettingsMain.tsx`, `SettingsSidebar.tsx` or `PerceptionLivePanel.tsx` (check it with `git diff -U0 --word-diff=porcelain` over the three files: three one-line tags gained an attribute, so a plain `-U0` diff shows their unchanged `style` text on changed lines, but no `style` token is added or removed; revised 2026-12-03).

---

## 11. What does not change (do not build)

- Approval, task and shutdown behaviour: no change to `/api/system/shutdown` (`bridge/BridgeSystem.tsx:95`), `handleAckAll`, the approval polling lease (`BridgePanel.tsx:316-327`) or any decision path (#1166/#1175 own them).
- `BridgeNotifications.tsx`, including #1373's observer and hydration (`:99-201`).
- The station bodies (`bridge/BridgeSystem`, `BridgeCommunications`, `BridgeEnvironment`, `BridgeCards`, `BridgeKanban`, `BridgeFaults`): 1b.
- `ApprovalsCenterPanel` and the other dialogs; Menu, Tabs, a searchable option set, safe rich content (UX-06).
- The Crew pill, `ViewSwitcher`, `CommercialOverlayBadge` positions (UX-13 overlap: AD-1308 slice 2); closing the Bridge on navigation (AD-1308).
- The orbs, connections, canvas and department colours; any crew-department colour map.
- Settings layout, sizes and overflow (AD-1312); the voice picker (AD-738f S2, D4 in 1b).
- Persisted keys: no new `localStorage` key, none renamed.
- `WorkspacePanel` (D7); `deepLinkView.ts`; the palette.
- No new store slice, no backend contract, no new dependency, no CSS file, no change to `index.html`.
- AD-1378's surfaces (revised 2026-12-02): `perception/HearingStatus.tsx`, `HearingMuteButton.tsx`, `useHearingLifecycle.ts`, `profile/ProfileLessonsTab.tsx`, `profile/lessons/*`, `store/useHearingStore.ts`, `store/useLessonsStore.ts`, and their tests (`HearingStatus.test.tsx:617-660` included). Their placement, sizes and dialogs are F12, F13 and F6.

---

## 12. Settings accounting (the re-take is the measure)

| Re-take bucket (13 sections) | Where it comes from | After 1a | Owner of what remains |
|---|---|---|---|
| 48 unnamed | `SettingsMain.tsx:125,157` number and text inputs (24 of the 26 fields in LLM Tiers) | **0 of 48** remain | none |
| 26 placeholder-only, 2 per section | One is the Settings search box (`SettingsSidebar.tsx:87-92`): 13 counts. The other is one field **outside** the Settings panel that the re-take's document-wide scan counted in every section: the intent bar (`IntentSurface.tsx:2400-2407`, `placeholder="Ask ProbOS..."`) or the Bridge's Shutdown reason (`bridge/BridgeSystem.tsx:106-108`). | The 13 search-box counts close. The other 13 remain; spec test 4's document-wide report names the field. | Shutdown reason: 1b. Intent bar: follow-up F10. |
| 1 named | The Proactive checkbox in its `<label>` (`ProactiveStatusSection.tsx:89-90`) | unchanged | none |
| not counted by the re-take | Bool and enum buttons (named ON/OFF or by option text); the camera select (rendered only with bindings expanded) | Named by their field label, with `aria-pressed`; the select is named | none |
| 62 of 75 under 24 px tall; 48 of 75 overflow at 390 px | Settings sizing | **unchanged** (D13) | AD-1312 (UX-19/UX-22 form migration, program doc `:330`) |

**The fixture.** The repo spec does not commit the 80 KB `SystemConfig()` snapshot. It uses a hand-written `ConfigSnapshot` (`store/useSettingsStore.ts:23-33`) inline in the spec: three sections holding one field of each kind `FieldRow` renders (`int`, `float`, `text`, `bool`, `enum`, `readonly`, `secret_present_only`), with descriptions on some and `csrf_token: 'fixture'`, no real values and no secrets. That is equivalent for this measure because naming is decided per field **kind** (`SettingsMain.tsx:46-179`), not per section: one of each kind exercises every branch the 75-field snapshot does. Sections with their own fetches (`perception`, `proactive`, `connectors`) are left out of the browser fixture; jsdom covers the camera select (6.7).

---

## 13. Milestones (each a bounded Builder delegation, green on its own)

Commands run from `ui/` in the **build worktree** only. Never `npm run build` in `D:\ProbOS\ui`, never `--outDir`, never `playwright.config.ts` (it proxies to the live vessel at `127.0.0.1:18900`, `vite.config.ts:8-14`), never restart the vessel.

| M | Files | Focused gate | Exit | Budget |
|---|---|---|---|---|
| **M0** preflight (added 2026-12-02) | None changed. From the repository root: `git diff --stat b4e3e196 HEAD -- ui/src/components/BridgePanel.tsx ui/src/components/IntentSurface.tsx ui/src/components/approvals ui/src/components/bridge ui/src/components/wardroom/WardRoomPanel.tsx ui/src/components/personnel/CrewPersonnelConsole.tsx ui/src/components/settings ui/src/store/useStore.ts ui/src/App.tsx ui/e2e/_helpers.ts ui/playwright.issue1369.config.ts ui/vite.issue1369.config.ts ui/package.json ui/package-lock.json`. Then, in `ui/` of the build worktree, `npm ci` (the committed lock; no new dependency; this worktree has no `node_modules`). Run `npm ci` only when the orchestrator says the host is free. | Empty diff stat, or only line shifts in `useStore.ts` or `App.tsx` that the Builder re-anchors by grep. Any other change to a listed path (AD-1378's remaining work may touch them): stop and return to the Architect. `npm ci` exits 0. | 10 calls |
| **M1** primitives | New: `components/ui/{tokens.ts,FocusRingStyle.tsx,Button.tsx,IconButton.tsx,Disclosure.tsx,useField.ts,overlay.ts}`, `components/ui/__tests__/{tokens.test.ts,Button.test.tsx,IconButton.test.tsx,Disclosure.test.tsx,useField.test.tsx,overlay.test.tsx}`. Changed: `components/approvals/HxiApprovalFocus.tsx`. | `npx vitest run src/components/ui src/components/approvals/__tests__/ApprovalsKeyboard.bf724.test.tsx` and `npx tsc -b` | All green; `FOCUS_RING_CSS` byte-identical | 110 calls |
| **M2** Bridge shell and launcher | New: `components/bridge/BridgeLauncher.tsx`, `components/bridge/__tests__/BridgeShell.ad1202.test.tsx`. Changed: `components/BridgePanel.tsx`, `components/IntentSurface.tsx`, `components/approvals/__tests__/ApprovalsKeyboard.bf724.test.tsx` (6.10). | `npx vitest run src/components/bridge src/components/approvals src/components/__tests__/StationRowsKeyboard.bf725.test.tsx src/__tests__/App.bf710.test.tsx src/__tests__/AgentProfilePanel.threadKeyed.test.tsx src/__tests__/CapabilityRequestPanel.test.tsx src/__tests__/IntentSurface. src/__tests__/BuildReview.bf978.test.tsx src/__tests__/BuildQueueApprove.bf937.test.tsx src/components/profile/__tests__/ProfileChatTab.ad1291.e2e.test.tsx` and `npx tsc -b` | All green; the only pin changes are those in 6.10 | 140 calls |
| **M3** closed surfaces, Expand, Settings | Changed: `components/wardroom/WardRoomPanel.tsx`, `components/personnel/CrewPersonnelConsole.tsx`, `components/bridge/stations.tsx`, `components/settings/SettingsMain.tsx`, `components/settings/SettingsSidebar.tsx`, `components/settings/sections/PerceptionLivePanel.tsx`, `components/bridge/__tests__/stations.test.tsx` (addition), `components/settings/sections/__tests__/PerceptionLivePanel.cameraBindings.test.tsx` (addition). New: `components/ui/__tests__/closedSurfaces.ad1202.test.tsx`, `components/settings/__tests__/SettingsLabels.ad1202.test.tsx`. | `npx vitest run src/components/wardroom src/components/personnel src/components/settings src/components/bridge src/components/ui src/__tests__/WardRoomPanel.test.tsx src/__tests__/WardRoomDmSync.test.tsx src/__tests__/PerceptionLivePanel.sourceBindings.test.tsx src/__tests__/IntentSurface.commandPalette.test.tsx src/deepLinkView.test.ts` and `npx tsc -b` | All green; no `style` change in the three Settings files | 90 calls |
| **M4** guard and browser | New: `components/ui/__tests__/convertedAreas.guard.test.ts`, `ui/playwright.ad1202.config.ts`, `ui/vite.ad1202.config.ts`, `ui/e2e/ad1202-bridge-shell.spec.ts`. | `npx vitest run src/components/ui/__tests__/convertedAreas.guard.test.ts`; `npx playwright test -c playwright.ad1202.config.ts`; `npx playwright test -c playwright.ad1207.config.ts` (fault-visibility, isolated, port 5197); `npx playwright test -c playwright.issue1369.config.ts` (conversation viewport, isolated, port 5189); then `npm run build` once in the build worktree | All green except the base's known failure at `conversation-viewport.spec.ts:72` (section 18 item 4; revised 2026-12-03); escapes empty; the build writes only the worktree's `ui/dist` | 140 calls |
| **M5** audit, mutations, trackers | Changed: `PROGRESS.md`, `DECISIONS.md`; regenerated ledger pair via `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` (never hand-edited), then `... scripts/gen_ad_ledger.py --check`. | The mutation table (section 14) against the M4 tree; the section audit (section 15) | Every mutant killed or explained; audit rows all evidenced | 90 calls |

Commit per milestone with explicit paths (`git add <paths>`; never `git add -A`). `PROGRESS.md` and `DECISIONS.md` may carry unrelated Captain work: stage only this slice's hunks (`git add -p`). Run `git diff --cached --stat` before each commit; stop on any unexpected file with more than 200 deletions.

---

## 14. Mutation table (the campaign of record ran against the M4 commit on 2026-12-03; its record follows the table)

Record the base tree and each file's sha256 with the campaign. A later candidate whose files match does not repeat it; if a file differs, rerun only the rows that name it.

| # | File | Mutant | Must fail |
|---|---|---|---|
| 1 | `overlay.ts` | `closedSurfaceProps` returns `{}` | 6.6-12, 6.7-1, spec 1 |
| 2 | `overlay.ts` | drop `aria-hidden` only | 6.6-12, 6.7-1, 6.7-11 |
| 3 | `overlay.ts` | invert (`inert: open`) | 6.6-12, 6.7-1, 6.7-3 |
| 4 | `overlay.ts` | no focus return on close | 6.6-2, 6.7-4, spec 2 |
| 5 | `overlay.ts` | return focus even when focus is outside | 6.6-5, 6.7-7 |
| 6 | `overlay.ts` | no `stopPropagation` on Escape | 6.6-6 |
| 7 | `overlay.ts` | Escape closes while closed | 6.6-6 |
| 8 | `overlay.ts` | no initial focus | 6.6-1, 6.7-3, spec 2 |
| 9 | `overlay.ts` | no fallback when the opener is gone | 6.6-3 |
| 10 | `overlay.ts` | `useEffect` instead of `useLayoutEffect` | spec 2 (Escape returns focus to the launcher); if it survives, record it as equivalent under Chromium and keep the layout effect for D12's reason |
| 11 | `BridgeLauncher.tsx` | no `tabIndex={-1}` while open | 6.7-2, spec 2 |
| 12 | `BridgeLauncher.tsx` | `aria-hidden` while open | 6.7-2, `ApprovalsInBridge.test.tsx:177` |
| 13 | `Button.tsx` | drop the minimums | 6.2-3, 6.7-8, spec 3 |
| 14 | `Button.tsx` | drop `data-hxi-focus` | 6.2-1, `bf724:181`, `bf725:147-157` |
| 15 | `Button.tsx` | drop `fontFamily: 'inherit'` | 6.2-2, `bf724:495`, `bf725:171-181` |
| 16 | `Disclosure.tsx` | wrap the button in a `span` | 6.4-4, `ApprovalsInBridge.test.tsx:269-271` |
| 17 | `IconButton.tsx` | name from `title` instead of `label` | 6.3-1, `bf724:285` |
| 18 | `useField.ts` | omit `aria-describedby` | 6.5-2, 6.8-2 |
| 19 | `SettingsMain.tsx` | drop `controlProps` on the number input | 6.8-1, 6.8-7, spec 4 |
| 20 | `stations.tsx` | restore the old `setState` Expand | stations addition, spec 5 |
| 21 | `stations.tsx` | drop `setWardRoomView('channels')` | stations addition |
| 22 | `BridgePanel.tsx` | ignore reduced motion | 6.7-10 |
| 23 | `WardRoomPanel.tsx` | drop `closedSurfaceProps` | 6.9, spec 1 |
| 24 | `convertedAreas.guard.test.ts` | the button regex never matches | the guard's self-test |
| 25 | `FocusRingStyle.tsx` | `2px` instead of `1px` | `bf724:526`, 6.1-5 |
| 26 | `BridgeLauncher.tsx` | `top: 24` instead of `12` (bottom edge 48, under the hearing block) (added 2026-12-02) | spec 3 (D15), 6.7-9 |
| 27 | `overlay.ts` | the open effect never resumes an ended session (always captures a new opener) (added 2026-12-02, M1 review round 1) | 6.6-13 |
| 28 | `overlay.ts` | the open effect resumes but never clears `ended` (added 2026-12-02, M1 review round 1) | the StrictMode cases (6.6-13 and `StrictMode's effect replay keeps the opener`; the M5 campaign records which fail) |
| 29 | `overlay.ts` | drop the every-commit refresh of the session's container (added 2026-12-02, M1 review round 1) | 6.6-14 |
| 30 | `overlay.ts` | delete the `if (!ending.ended)` guard in `endSession` (added 2026-12-02, M1 review round 2) | 6.6-15, and only it (checked 2026-12-02 on the r3 candidate: the overlay file, 18 passed and 1 failed) |
| 31 | `BridgePanel.tsx` | `fallbackFocus: () => null` (added 2026-12-02, M2 review round 1) | 6.7-13, and only it (checked 2026-12-02 on the r2 candidate) |
| 32 | `BridgePanel.tsx` | drop `textAlign: 'center'` from the Close style (added 2026-12-02, M2 review round 1) | 6.7-9, and only it (checked 2026-12-02 on the r2 candidate) |
| 33 | `CrewPersonnelConsole.tsx` | the root drops `{...closedSurfaceProps(open)}` (added 2026-12-03, M5) | 6.9: exactly the three Personnel cases of the six |
| 34 | `SettingsMain.tsx` | the bool toggle's `aria-pressed` is always `true` (added 2026-12-03, M5) | 6.8 `bool control is named by its label and reports aria-pressed` |
| 35 | `SettingsMain.tsx` | the enum options' `aria-pressed` is always `false` (added 2026-12-03, M5) | 6.8 `enum options sit in a group named by the label; the selected option is pressed` |
| 36 | `SettingsSidebar.tsx` | the search box loses `aria-label="Search settings"` (added 2026-12-03, M5) | 6.8 `the search box is named Search settings` and `no control in the panel is placeholder-only or unnamed` |
| 37 | `PerceptionLivePanel.tsx` | the camera binding select loses its `aria-label` (added 2026-12-03, M5) | the camera addition `binding dropdown POSTs to /api/perception/cameras/binding` |
| 38 | `tokens.ts` | the colours of `communications` and `personnel` in `color.station` are swapped (two edits; added 2026-12-03, M5) | tokens `station accents keep the colours STATION_META had before 1a, and STATION_META reads them` |
| 39 | `stations.tsx` | `STATION_META.communications.accent` is the literal `'#b080d1'`, one digit from the token (added 2026-12-03, M5) | the same tokens case |
| 40 | `SettingsMain.tsx` | the enum wrapper drops `{...a11y.groupProps}` (added 2026-12-03, M5) | 6.8 `enum options sit in a group named by the label; the selected option is pressed` |
| 41 | `SettingsMain.tsx` | the error element drops `id={a11y.errorId}` (added 2026-12-03, M5) | 6.8 `descriptions and errors are linked; aria-invalid only with an error` |

**The campaign of record (M5, 2026-12-03).** Base: the M4 commit `182a255fc15040d0304705a7564f2a2e095c0c47`, tree `68f5b4820d4ba57c5dab7e081aa44ec976901fa5`, exported with `git archive` to a scratch directory with its own copy of `node_modules`. Every command ran through a capped runner: `npx vitest run --maxWorkers=2 --cache=false <files>` for the Vitest rows and `npx playwright test -c playwright.ad1202.config.ts --workers=1` (three projects) for the browser rows. A harness checked, with `git hash-object --path=<file>` (the export has CRLF line endings, because `core.autocrlf` is true, and that command normalises them as a commit would), that each edited file hashed to the commit's blob before the edit, made the row's exact-string edits (each `old` text occurs once, with its line endings made to match the file's), ran the row's command, wrote back the exact bytes it had read, and checked the file again with the same hash against the blob. A run ended by a limit would count as inconclusive, never as a kill; none was, and every command's unmutated baseline passed first.

- **Result.** 42 runs (rows 1 to 41, with row 10 run on both runners as `r10` and `r10b`), run twice: by the mutation Builder, then by the orchestrator on a second export. Both runs gave 40 killed and 2 survived, the same verdict for every row and the same failing cases, and 0 restore failures.
- **Row 10 survived on both runners:** the Vitest side (`overlay.test.tsx` and `BridgeShell.ad1202.test.tsx`, 32 passed) and the browser spec (15 passed). The row says to record it as equivalent under Chromium and keep the layout effect for D12's reason, and the equivalence is now measured. A probe (a test added to a scratch copy of the spec, not to the tree) installs capture listeners on `window` for `keydown` and `focusin`; each keydown starts a `setTimeout(0)` and a `requestAnimationFrame` that set a flag, and each focus arrival records the flags. The layout effect, the `useEffect` mutant and two controls were run in all three projects: with the layout effect focus reaches the heading after Enter on the launcher and the launcher after Escape in the keydown's task, before the next frame; with `useEffect` it does exactly the same; with the restore deferred by 100 ms (control `c10x`) the close assertion fails, and with the initial focus deferred by 100 ms (control `c10y`) the open assertion fails, so the probe can see a delay. For a keydown that opens or closes the Bridge the effect kind is therefore not observable by this measurement (React 18 documents that an update made in a discrete input event, such as a click or a keydown, has its effects flushed synchronously, which would explain it; this was not checked in the source of `react-dom` 19.2.4). Every writer of `bridgeOpen` outside the tests is a click, double-click or key handler (`AgentTooltip.tsx:186` and `GlassTaskCard.tsx:56` open it, `IntentSurface.tsx:1004` toggles it and `:1008` closes it, and `onClose` is called only from `BridgePanel.tsx:407` and the hook's Escape handler), so no close of the Bridge is outside a discrete event today. The layout effect stays for D12's reason, which holds for any close; the probe covers only these two.
- **Cells that named a case that did not fail.** Each of these rows was killed, by other cases: **row 3** (`inert: open`) did not fail 6.7-3, a jsdom case: jsdom 29 lets `focus()` land inside an `inert` subtree (a one-case scratch probe shows it, with a disabled button as the control that does refuse focus), so the inverted mutant still left the heading focusable there; 6.6-12, 6.7-1 and the Escape cases killed it, and the browser spec kills it too (see Spec killers). **Row 12** did not fail `ApprovalsInBridge.test.tsx:177`; another case in that file (`keeps the Bridge row and badge through failed fulfilment and removes them after explicit retry`) and three `BridgeShell.ad1202.test.tsx` cases killed it. **Row 17** (`title` for `aria-label`) did not fail 6.3-1 or `bf724:285`, because a `title` gives the same accessible name; the `IconButton` case `title is rendered only when given` killed it, which is the case that tells the two sources apart.
- **Spec killers.** The browser spec (three projects, 15 runs) was run against the nine other rows whose cell names a spec test (1, 4, 8, 11, 13, 19, 20, 23 and 26) and against row 3, by the orchestrator on the second export: all ten were killed with 0 restore failures, and the spec test each cell names failed in all three projects. Row 1: tests 1 and 2. Rows 4, 8 and 11: test 2. Rows 13 and 26: test 3. Row 19: test 4. Row 20: test 5. Row 23: test 1. Row 3 (`inert: open`; its cell names no spec test) failed tests 1, 2, 3 and 5 in all three projects: real Chromium sees the inverted `inert` that jsdom cannot. Row 10 is the survivor above. (Spec test numbers are those of section 9: 1 the 14 Tab steps, 2 focus and Escape, 3 sizes and font, 4 Settings names, 5 Communications Expand.)
- **Not run in the campaign:** `npx tsc -b` (the `IconButton` label-required rule is a type check; the final checks run it).
- **sha256 of the committed blob of each mutated file at the base** (`git cat-file blob 182a255f:<path> | sha256sum`; a CRLF checkout hashes differently):

| File | sha256 |
|---|---|
| `ui/src/components/ui/overlay.ts` | `46bc795b61927fd95c4c72213bbd29190d833016d8c387adeffd7689812133a7` |
| `ui/src/components/ui/Button.tsx` | `7f3bcea6739f01a0628a6ae6334c414868a45a520e7ffb8a452b513839587406` |
| `ui/src/components/ui/Disclosure.tsx` | `93590de8b0fd42ddb278d482e0bbfc2cbbd84903955c0cb1438904b6f834d662` |
| `ui/src/components/ui/IconButton.tsx` | `4dd684281eac95ec668bf6aab23f1c775d42fc63f6f8a038a22591cc08383915` |
| `ui/src/components/ui/useField.ts` | `37be7ccd1ff1d2d0b3649c1cc09a696046081c34100ddf1b6b629780677b57bb` |
| `ui/src/components/ui/FocusRingStyle.tsx` | `2a87d4f7d369dca2dad4fe5cffa4885b52cd58597c2e777cb24e00d0af2954d0` |
| `ui/src/components/ui/tokens.ts` | `4b330f1002bff57a04d2aa481e2b86543086b20b4e00323e4bcd69c7e951ad45` |
| `ui/src/components/ui/__tests__/convertedAreas.guard.test.ts` | `8d2353818a57883a39dcb41088de9fa12897aeaf170cdc7165c5e4e326371477` |
| `ui/src/components/BridgePanel.tsx` | `e4a0e11675ba928284bc047bbb6f5347a81d67451b752129e889bdbbf09b7412` |
| `ui/src/components/bridge/BridgeLauncher.tsx` | `e6b97e94814b7df04aec506d267dcae71d60d398d75cc397fbb845dd6c96546d` |
| `ui/src/components/bridge/stations.tsx` | `b067bd5e53a1ce5f1ae68f2cb0db7a7ca96dd35636a23d8b94fd74b5bebcd537` |
| `ui/src/components/wardroom/WardRoomPanel.tsx` | `bc0cd0a1ebd98cd42ed2667799ff26e68e121f2a30d76d8d540a5e5af6797479` |
| `ui/src/components/personnel/CrewPersonnelConsole.tsx` | `da3f9218b4c0714f48f77bd5548971b6e2c63be40378d0bacee506eb98b8a7aa` |
| `ui/src/components/settings/SettingsMain.tsx` | `7e8e927851a3ccfb576bc02dffac0c85f0a4e53b39dbfcce18ad3444d4dfa01a` |
| `ui/src/components/settings/SettingsSidebar.tsx` | `3d0e64f82a3e2c91c3709b60fcc62bf51d930195aaf43e985ab096fad170722f` |
| `ui/src/components/settings/sections/PerceptionLivePanel.tsx` | `99b341286c5c5c5cc5e0bce88bd42aae01ae25f53431e9aadb81eebdd56fb319` |

---

## 15. Section audit (the Builder fills the evidence column)

| Section | Delivered by | Proven by |
|---|---|---|
| 1 primitives and tokens | M1 | 6.1-6.6, `tsc -b` |
| 2 launcher | M2 | 6.7-2..5, spec 2 |
| 3 Bridge shell | M2 | 6.7, 6.10, spec 2-3 |
| 4 closed surfaces | M3 | 6.9, spec 1 |
| 5 Communications Expand | M3 | stations addition, spec 5 |
| 6 Settings names | M3 | 6.8, camera addition, spec 4 |
| 7 guard | M4 | guard test and self-test |
| 8 browser | M4 | the three Playwright runs, escapes empty; issue1369 shows only the base's known failure (section 18 item 4; revised 2026-12-03) |

---

## 16. What AD-1308 slice 1 can rely on from 1a (batched or not)

- `useOverlayLifecycle` and `closedSurfaceProps` from `components/ui/overlay.ts`, with the exact signatures and behaviour table of section 4.7, including **unmount while open returns focus** and **no focus theft** when focus has left the surface. (Corrected 2026-12-02: the crew room does not unmount on close; it stays mounted and renders `null`, `AgentProfilePanel.tsx:366`, so AD-1308 slice 1 relies on the "becomes closed" row.)
- `z` from `components/ui/tokens.ts`: `z.room` is 27 (the AgentProfilePanel's value today, `AgentProfilePanel.tsx:411`), `z.bridge` 26, `z.overlay` 30, `z.indicator` 999 (camera and hearing).
- (2026-12-02) The crew room now carries AD-1378's Lessons tab (`AgentProfilePanel.tsx:33,774-776`). Its controls are under 24 px and its delete confirmation is a hand-rolled `alertdialog` (`LessonRecordings.tsx:287,350`). Slice 1's room migration inherits both (F6, F13); 1a provides the hook and primitives they can move onto.
- `Button` and `IconButton` if the slice adds a control; `BRIDGE_LAUNCHER_ID` if a room needs the launcher as a fallback.
- Not provided: a Dialog, a host or any navigation state. 1a never closes the Bridge, so AD-1308 owns the "open the room, then close or inert the Bridge" order for #1373 (section 8).
- If batched: one coupled dependency (the hook), one gate. 1a's milestones run first; AD-1308 slice 1 touches none of 1a's files except reading `overlay.ts` and `tokens.ts`.

---

## 17. Tracking

**`PROGRESS.md`** (top, in the file's style):

```markdown
**AD-1202 slice 1a (2026-MM-DD), #1142 -- the first shared HXI controls and the Bridge shell; UI only.**
- **Primitives.** `components/ui/`: tokens as TypeScript constants (existing values only, named z-layers), `Button` (24 px minimum, the BF-724 reset, the amber focus hook), `IconButton` (a required name), `Disclosure`, `useField`, `useOverlayLifecycle` and `closedSurfaceProps`.
- **Bridge.** The shell and its launcher use them: the closed Bridge is inert, opening focuses its heading, Escape and Close return focus to the launcher, the launcher leaves the Tab order while the Bridge is open, reduced motion stops the slide and the attention pulse. The station bodies are slice 1b.
- **Repairs.** The docked Ward Room and Personnel console are inert when closed. Communications Expand runs `openWardRoom()`. Every Settings field is named by its label.
- **Measured.** With every panel closed, 14 Tab steps stay in the viewport at 390, 768 and 1440 px (12 of 14 left it before); the migrated controls are at least 24x24 px; 0 of the 48 unnamed Settings fields remain.
- **Not claimed.** Screen readers and touch devices were not tested; Settings sizing (AD-1312) and the Crew pill overlap (AD-1308) are unchanged.
```

**`DECISIONS.md`** (under Era V, in the file's style):

```markdown
### AD-1202 slice 1a -- shared HXI controls: TypeScript tokens, no dependency, one overlay lifecycle (2026-MM-DD, #1142)

- *Scope.* `ui/src/components/ui/*` (new), `BridgePanel.tsx`, `bridge/BridgeLauncher.tsx` (new), `IntentSurface.tsx`, `bridge/stations.tsx`, the Ward Room and Personnel roots, three Settings files, the isolated spec pair `playwright.ad1202.config.ts` / `vite.ad1202.config.ts`. Contract `prompts/ad-1202-s1a-hxi-primitives-and-bridge-shell.md`.
- *D1.* Tokens are TypeScript constants holding values already in use. The app has no CSS file and styles inline; a stylesheet is AD-1313's choice.
- *D2.* No dependency: native elements and one lifted lifecycle cover Button, Disclosure and field naming. Re-evaluated in the slice that needs Menu or Combobox.
- *D3.* One overlay lifecycle, lifted from the approvals centre: opener capture, initial focus, Escape, and focus return only when focus is still inside the surface, in a layout effect. Closed surfaces get `inert` and `aria-hidden` together (jsdom and the #1373 observer read the second).
- *D5.* The open-state launcher leaves the Tab order (`tabIndex=-1`) but stays a named, expanded control for assistive technology.
- *Slicing.* 1a plus 1b is the complete Bridge exemplar; #1142 stays open until 1b.
```

**The ledger.** `docs/development/ad-ledger*` is regenerated by `scripts/gen_ad_ledger.py` after the two edits above, then `--check` passes. Never hand-edit it.

**`docs/development/roadmap.md`: nothing.** Its Bug Tracker holds BF rows and this slice files no BF; AD-1202's progress lives on #1142 and in the program doc.

---

## 18. Acceptance criteria (a Builder can run every line)

0. M0's drift check against `b4e3e196` shows no change beyond line shifts, re-anchored by grep (added 2026-12-02).
1. `npx vitest run` over each milestone's file list is green, and `npx tsc -b` is clean.
2. The only changed assertions in existing tests are those in 6.10; every other test in the M2 and M3 lists passes unchanged.
3. `npx playwright test -c playwright.ad1202.config.ts` passes in all three projects with `escapedHttp`, `escapedSockets` and `browserErrors` empty. The first run in a tree that has never run the spec can fail its first test (the 45 s wait in `openApp`) and a second run passes; the cause is not known and a longer wait does not help (follow-up F35c; revised 2026-12-03).
4. `npx playwright test -c playwright.ad1207.config.ts` passes unchanged. `npx playwright test -c playwright.issue1369.config.ts` runs with `e2e/conversation-viewport.spec.ts` unchanged and gives 70 passed, 1 failed. The one failure is pre-existing: `conversation-viewport.spec.ts:72` ("baseline: fresh desktop Alpha conversation preserves usable chat and Send") fails at `:387` on the base `be749176` with the same diff, two extra denied reads `GET /api/hearing/state` and `GET /api/lessons/status`. AD-1378 UH1 (`092f87de`) and UH2 (`3dd1b87b`) added those startup reads without re-pinning the list; this was shown on a clean `git archive be749176 -- ui` export on 2026-12-03. Any other failure, or any other diff at `:387`, belongs to 1a and blocks. The re-pin is follow-up F35a (revised 2026-12-03, decided by the Architect, #1142 comment 7371672010).
5. With every panel closed, none of 14 Tab steps lands outside the viewport, at 390x844, 768x1024 and 1440x1000.
6. The open Bridge focuses its heading; Escape and Close return focus to the launcher; the launcher has `tabindex="-1"` and `aria-expanded="true"` while the Bridge is open.
7. Every migrated control is at least 24x24 CSS px.
8. Every visible field and pressed-state button inside the Settings panel has an accessible name; 0 of the re-take's 48 unnamed fields remain.
9. Communications Expand calls `openWardRoom()` once and leaves 2 channels loaded, the first selected, the view `channels`.
10. The guard fails on a synthetic raw `<button>` and passes on the converted files with an empty allowlist.
11. `BridgeNotifications.tsx` and `BridgeNotifications.test.tsx` are unchanged, and tests 6.7-11 and 6.7-12 pass.
12. `npm run build` in the build worktree succeeds and writes only that worktree's `ui/dist`.
13. Every mutant in section 14 fails at least one named test, or its survival is explained.
14. `scripts/gen_ad_ledger.py --check` passes.
15. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

---

## 19. Review brief (paste to the Diff Reviewer)

> **Change.** AD-1202 slice 1a, UI only: shared controls in `ui/src/components/ui/` (tokens, `Button`, `IconButton`, `Disclosure`, `useField`, `useOverlayLifecycle`, `closedSurfaceProps`); the Bridge shell and its extracted launcher migrated onto them; the docked Ward Room and Personnel roots inert when closed; Communications Expand through `openWardRoom()`; Settings fields named. Contract `prompts/ad-1202-s1a-hxi-primitives-and-bridge-shell.md`.
>
> **Properties to verify.**
> 1. With every panel closed, no Tab stop lies outside the viewport (the isolated spec, test 1).
> 2. A closed Bridge, docked Ward Room or docked Personnel console carries `inert` and `aria-hidden="true"`; an open one carries neither, and never `aria-hidden="false"`.
> 3. Opening the Bridge moves focus to its heading. Closing it by Escape or Close returns focus to the launcher, or to the element that opened it. Closing never moves focus that is already outside the Bridge.
> 4. While the Bridge is open the launcher is out of the Tab order (`tabIndex=-1`) and still a named button with `aria-expanded="true"`; its opacity, position and z-index are as before, and at 24 px tall its bottom edge stays above the hearing block's `top: 44` (AD-1378).
> 5. Every migrated control is a `<button type="button">` with `data-hxi-focus`, at least 24x24 CSS px, with the pre-1a inline padding, font size, colour and letter spacing (test 6.7-9 lists them). Its computed typeface and alignment differ from the pre-1a button only as section 10 item 3a lists (the shared reset: `Mark all read` takes the panel's face and is start-aligned; `Close Bridge` takes the face and stays centred; the launcher is start-aligned; the disclosure's `min-width: 0` is overridden by the 24 px minimum).
> 6. Approval, task and shutdown behaviour is unchanged: the same requests, in the same order, from the same controls (`BridgeSystem.tsx`, `BridgeCards.tsx` and the approval polling are untouched).
> 7. The notification-navigation suite passes unchanged (`BridgeNotifications.tsx` and its test file are not in the diff), and a pending room open still cancels when the Bridge closes.
> 8. Communications Expand calls `openWardRoom()` once and sets the view to `channels`; the Ward Room action and the palette are unchanged.
> 9. In Settings, every number, text, bool and enum control is named by its field label, descriptions and errors are linked, and no `style` value changed (check it with `git diff -U0 --word-diff=porcelain` over the three files: no `style` token is added or removed; revised 2026-12-03).
> 10. No new dependency, CSS file, `localStorage` key, store slice or backend call. The ring CSS is byte-identical.
> 11. The new browser config pair cannot reach a backend: `proxy: {}`, `strictPort`, port 5193, and the spec asserts `escapedHttp` and `escapedSockets` empty.
>
> **Consumers that must accept it.** Every importer of `BridgePanel` (`IntentSurface.tsx:24` and the tests that render it); every importer of `approvals/HxiApprovalFocus` (five: `ApprovalsCenterPanel.tsx`, `BridgePanel.tsx`, `capability/CapabilityRequestCard.tsx`, `capability/CapabilityRequestPanel.tsx`, `profile/ConsultedEvidence.tsx`; `skill/SkillRequestPanel.tsx`, `profile/CrewAvatarPopout.tsx` and `bridge/BridgeFaults.tsx` use only the `data-hxi-focus` attribute and import nothing from it: corrected 2026-12-02 by enumeration); `stations.tsx`'s consumers (`BridgePanel.tsx`, `IntentSurface.tsx:25`, `bridge/paletteCommands.ts`); `App.tsx` (mounts `WardRoomPanel`, `CrewPersonnelConsole`, `SettingsPanel`); `BridgeNotifications.tsx`'s observer, which reads `inert` and `aria-hidden` on the card's ancestors.
>
> **Tests that must not change** (apart from 6.10's four edits: three in `ApprovalsKeyboard.bf724.test.tsx` and one query option at `BridgeFaults.test.tsx:136`): `StationRowsKeyboard.bf725.test.tsx`, `App.bf710.test.tsx`, `ApprovalsInBridge.test.tsx`, `BridgeNotifications.test.tsx`, `AgentProfilePanel.threadKeyed.test.tsx`, `CapabilityRequestPanel.test.tsx`, `BridgeFaults.test.tsx` (apart from its `:136` query option), `HearingStatus.test.tsx` (its placement block assumes a toggle about 20 px tall and must pass unchanged), the Settings and Ward Room tests, `e2e/fault-visibility.spec.ts`, `e2e/conversation-viewport.spec.ts` (unchanged, although its test at `:72` already fails at the base: section 18 item 4), `e2e/crew-session-live-refresh.spec.ts`.
>
> **Live probes.** None. The live vessel and `D:\ProbOS\ui\dist` are out of bounds; do not start `npm run dev` without `--config`, do not use `playwright.config.ts`.

---

## 20. The Captain's live check (after he rebuilds `ui/dist`; no restart; about three minutes)

1. Hard-refresh the HXI (Ctrl+F5). Click once on the Crew button, then press Tab about 14 times: the focus ring stays on screen every time and never disappears off the right edge. It is amber, except on the hearing block's Mute button, which keeps the browser's own ring (F13).
2. Tab to **BRIDGE** and press Enter: the Bridge slides in and the ring sits on its **BRIDGE** heading. Press Tab: focus moves through the Bridge's controls. Press Escape: the Bridge closes and the ring is back on the BRIDGE button.
3. Open the Bridge, expand **Communications**, then **Tab** to its Expand icon and press Enter: the Ward Room opens with its channels listed and the first channel selected. (Use the keyboard here: with hearing on, the hearing block in the top-right corner covers the right end of the Bridge's first section header, so a mouse click may land on the block. That overlap is older than 1a; see F12.)
4. Bridge, Command, **Settings**, then any section with number or text fields. With Narrator on (Win+Ctrl+Enter), Tab into a field: Narrator reads the field's label (and its description), not just "edit". Turn Narrator off (Win+Ctrl+Enter).
5. Optional: with the Bridge closed by mouse, Tab again: there are still no hidden stops.
6. Look at the Bridge header: `Mark all read` (when there is something unread) is now in the panel's monospace face (it was the browser's default button face) and shows the amber ring when you Tab to it, and the `×` is centred in its button. They are listed in section 10 items 3a and 4.

---

## 21. PR text rules (the orchestrator applies them)

- Subject without an `AD-` or `BF-` token and without the words close, fix or resolve; for example: `HXI shared controls and the Bridge shell (slice 1a)`.
- The body says: UI only; the Captain rebuilds `ui/dist` after the merge; no vessel restart.
- It carries the review rounds and `Size findings: <n>`.
- It ends with `Refs #1142.`

---

## 22. Follow-ups (with evidence; the orchestrator files one consolidated issue after a duplicate search)

| # | Finding | Evidence | Owner |
|---|---|---|---|
| F1 | Five e2e specs do not route the WebSocket and run under the default config, which proxies `/api` and `/ws` to the live vessel; the helper comment says the socket "never connects" | `add-people`, `audio-output-control`, `draggable-chats`, `group-chat-open`, `mobile-shell` specs; `e2e/_helpers.ts:297-298`; `vite.config.ts:8-14`; `playwright.config.ts` `reuseExistingServer: !CI` | a BF |
| F2 | `WorkspacePanel` (AD-1023) is mounted but unreachable | `openWorkspace` defined at `store/useStore.ts:2014` (was `:2012`), no caller anywhere | AD-1308 (wire or retire) |
| F3 | Crew-room transcripts render Markdown literally (UX-06) | `profile/ProfileChatTab.tsx:184` (`renderMessageBodyWithArtifacts`; was `:144`) | AD-1202 safe rich content slice |
| F4 | The Crew pill covers the CANVAS tab; `CommercialOverlayBadge` shares the slot; the covered tab is a focus stop that may be obscured (WCAG 2.4.11) | `IntentSurface.tsx:1038`, `ViewSwitcher.tsx:33`, `App.tsx:155` (was `:150`); spec test 1's report | AD-1308 slice 2 |
| F5 | Comments and test rationales say the app has no global `box-sizing: border-box`; `index.html:14` sets it (only jsdom lacks it) | `BridgePanel.tsx:173-177,252-256`; `bf724:507-511`; `bf725:160-162` | comment-only repair, with 1b |
| F6 | Four hand-rolled dialog lifecycles duplicate what `useOverlayLifecycle` now provides (the fourth added 2026-12-02) | `ApprovalsCenterPanel.tsx:101-148`, `workspace/WorkspaceFilesRail.tsx:1052`, `workstation/BrowserWorkstation.tsx:902-905`, `profile/lessons/LessonRecordings.tsx:287,350` (AD-1378 delete confirmation, `role="alertdialog"`) | AD-1202 Dialog slice (the Lessons one may go with AD-1308 slice 1's crew room) |
| F7 | Six department colour maps (the sixth found 2026-12-02; it predates the draft) | `knowledge/colors.ts:6`, `bridge/BridgeCards.tsx:7`, `spatial/types.ts:34`, `stations.tsx:53`, `chats/chatFilters.ts:21-22`, `profile/AgentProfilePanel.tsx:36` | AD-1313 (must not change orb colours) |
| F8 | Closing the docked Ward Room or Personnel console leaves focus on `body` | Section 4 adds `inert` only | AD-1308 room lifecycle |
| F9 | Communications and Operations Expand do not close the Bridge; at 390 px the Ward Room opens under the full-width Bridge | `stations.tsx:94,146`; `BridgePanel.tsx:369-370` | AD-1308 |
| F10 | The intent bar's only name is its placeholder | `IntentSurface.tsx:2400-2407` | AD-1202 later slice |
| F11 | Settings: 62 of 75 fields under 24 px tall, 48 of 75 overflow at 390 px | re-take | AD-1312 |
| F12 | (2026-12-02) With hearing on, the hearing block (z 999, `top: 44`, `right: 8`, up to 380 px wide) covers the right end of the open Bridge's first section header, where its Expand control sits. This is Approvals when approvals are pending, otherwise Communications. A mouse click there lands on the block. Older than 1a, and 1a leaves it as it is (section 0). | `HearingStatus.tsx:40-43,180-188`; `HearingStatus.test.tsx:623`; `BridgePanel.tsx:366-375,392,444-453`; `stations.tsx:89` | AD-1308 slice 2 (top-band layout, with F4). The privacy block must stay visible: move the Bridge's content or the block; do not lower its z. |
| F13 | (2026-12-02) AD-1378's new controls sit outside the shared primitives. The hearing Mute button is about 15 px tall with the UA ring. The Lessons buttons and inputs are under 24 px. | `HearingMuteButton.tsx:43-62`; `lessonStyle.ts:37-51` | Mute button: a later AD-1202 slice. It must stay never-disabled (`HearingMuteButton.tsx:5-7`). Lessons: AD-1308 slice 1 (crew room). |

Review rows (added 2026-12-03; the orchestrator files them with F1 to F13 in the one consolidated issue): **F34** `overlay.ts`: a redundant comparison in the open effect (an M1 round-2 size finding). **F35** `BridgePanel.tsx`: `BridgeSection`'s local `color` shadows the imported token (an M2 naming note). **F35a** `e2e/conversation-viewport.spec.ts:72` already fails at the base because its denied-read pin lacks two AD-1378 reads (a two-key re-pin; section 18 item 4). **F35b** the process gap behind F35a: Playwright runs only locally, so a new startup read goes unseen. **F35c** the first run of an isolated browser spec in a tree that has never run it fails its first test and a second run passes; the cause is not known (section 18 item 3).

---

## 23. Prior Art and Blind Spots

Date used for overdue checks: **2026-11-28**. Re-checked **2026-12-02**: the revision adds no design area, so no new search was run. The reference rows are unchanged (`docs/research/reference-projects.md:70` MCP Apps, last reviewed 2026-04-08 and still overdue; `:71` AG-UI, *never*): considered, deferred, for the same reason as below.

| Source | Decision | Reason |
|---|---|---|
| Internal: the ApprovalsCenter lifecycle (`ApprovalsCenterPanel.tsx:101-148`, BF-724) | **Absorb** | The lifecycle is lifted from it, with its "`document.body` is not an opener" rule. |
| Internal: `hooks/usePrefersReducedMotion.ts` (AD-984b) | **Absorb** | Reused for the Bridge's slide and pulse; no new hook. |
| Internal: `docs/development/hxi-live-ux-review-2026-09-07.md` UX-13 (`:409`), UX-22 (`:634`); program doc `:134,181-185,330` | **Absorb** | The measures and owners in sections 12 and 22. |
| [WCAG 2.2](https://www.w3.org/TR/WCAG22/): SC 2.4.7 Focus Visible (AA), 2.4.11 Focus Not Obscured (Minimum) (AA), 2.4.13 Focus Appearance (AAA), [2.5.8 Target Size (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) (AA: at least 24 by 24 CSS px, with spacing, equivalent, inline, user-agent and essential exceptions), 2.5.5 Target Size (Enhanced) (AAA, 44 px), 1.3.1, 2.4.3, 4.1.2 | **Adopt** 2.4.7, 2.5.8 (without using the spacing exception) and 2.4.3; **report** 2.4.11 (F4); **defer** 2.4.13 and 2.5.5 | The AA bar the issue names. Numbers checked against the W3C pages. |
| [WAI-ARIA APG disclosure](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure) | **Adopt** | A button with `aria-expanded`; `aria-controls` is optional, so it is set only while the target exists. |
| [MDN `inert`](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Global_attributes/inert) | **Adopt**, with D5 | Removes a subtree from the Tab order, pointer events and the accessibility tree; Baseline since April 2023. Intended for sections, with `disabled` recommended for single controls, which is why the launcher gets `tabIndex=-1`, not `inert`. MDN does not say where focus goes when its element becomes inert, so D12's layout effect does not rely on it. |
| React 19 boolean `inert` ([WordPress note](https://developer.wordpress.org/block-editor/reference-guides/packages/packages-react-inert-value/), confirmed in `node_modules`) | **Adopt** | `inert={!open}`; React 18's `''`/`'true'` idioms are wrong under React 19. |
| [React Aria `useField`](https://react-aria.adobe.com/useField) | **Adapt** | Its `labelProps`/`fieldProps`/`descriptionProps`/`errorMessageProps` split becomes `useField`'s ids and props, with no dependency, associated by `aria-labelledby` so no element changes. |
| [React Aria `FocusScope`](https://react-spectrum.adobe.com/react-aria/FocusScope.html) `restoreFocus` | **Adapt** | Return focus to the element focused when the scope opened; 1a adds the "only if focus is still inside" guard for a non-modal panel. `contain` (a trap) is rejected for the Bridge. |
| React Aria or Radix as dependencies | **Reject for 1a** | D2. |
| `docs/research/reference-projects.md`, rows relevant to agent UIs: AG-UI (*never*), MCP Apps (2026-04-08, 180 days: overdue) | **Considered, deferred** | Agent-to-frontend streaming and embedded apps, not control primitives or focus; relevant to AD-1308/AD-1313. No row examined, so no row update. |

**Blind spots named.**
1. Focus fix-up timing when a focused element becomes `inert` is browser-defined; D12 avoids depending on it.
2. `aria-hidden` on a subtree that still holds focus is an ARIA error; prevented by `inert` and the layout effect in the same commit.
3. Batch F may move React, jsdom or Playwright: R1.
4. `getByRole` in both dom-testing-library and Playwright skips `aria-hidden` subtrees, which is what made D5 change; a test that looks up a closed-surface control by role must pass `{ hidden: true }` (6.7-11).
5. Tests that render `<BridgePanel open={true}>` now move focus to the heading on mount; every listed suite was checked to set focus explicitly before keyboard steps (`bf725:72`, `bf724:285,302`).
6. Programmatic focus during the 250 ms slide: `preventScroll: true`, and the panel is `position: fixed`.

---

## 24. Risks not closed

| # | Risk | Mitigation |
|---|---|---|
| R1 | ~~Batch F (#1881) lands first and may change React, `@types/react`, jsdom, user-event or Playwright.~~ **Closed 2026-12-02**: batch F landed and left all five at the draft's versions (section 25a, rows V1 to V6). | Not needed. M0's diff check covers any later change to `ui/package*.json`. |
| R5 | (2026-12-02) AD-1378 is still in progress in the HXI lane and could touch `App.tsx`, `IntentSurface.tsx` or `useStore.ts` before 1a branches. | M0's drift check. A shift in lines only is re-anchored by grep; any other change returns to the Architect. |
| R6 | (2026-12-02) An isolated run may meet another new global fetch from the app root that the fixtures do not list. | Spec setup already says to add exact keys from `evidence.deniedHttp`. A fetch that renders an on-screen surface over the Bridge when it fails (as the hearing one would) gets an empty valid fixture, never a denial. |
| R2 | `e2e/crew-session-live-refresh.spec.ts` cannot be run safely in this build (default config, live proxy). | Statically checked (6.10). The orchestrator's broad gate decides whether it runs there. |
| R3 | The 14-step Tab walk depends on what is tabbable after the Bridge; a new offscreen stop elsewhere would fail spec 1. | That would be a real finding; stop and return to the Architect, do not weaken the assertion. |
| R4 | Screen readers and touch were not tested. | Stated in PROGRESS as not claimed; the Captain's Narrator step covers one reader. |

---

## 25. Verified Against Codebase (2026-11-28, `3e2865002f383272b071da1be32d5ae9cef19d10`)

The original record, kept as written. Section 25a re-runs every row at `b4e3e196` and wins wherever the two differ.

```
git rev-parse HEAD origin/main
  3e2865002f383272b071da1be32d5ae9cef19d10 (both)
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py
  CEILING: AD-1372 (GitHub issue titles); NEXT: AD-1373
Read ui/src/components/BridgePanel.tsx (572 lines)
  37: const BARE_BUTTON: React.CSSProperties = {
  112-135: disclosure <button ... aria-expanded={open}
  136-155: expand <button ... aria-label={`Expand ${title} to full view`} ... title="Expand to full view"
  181-214: StationActionRow <button ... aria-label={`Open ${action.label}${countLabel}`}
  236-292: ApprovalRow <button ... data-testid="bridge-approval-row"
  366-382: root style ... zIndex: 26, transform: open ? 'translateX(0)' : 'translateX(100%)', pointerEvents: open ? 'auto' : 'none'
  386: <HxiApprovalFocus />
  395-400: <span ...>Bridge</span>
  403-412: <button onClick={handleAckAll} ...>Mark all read
  414-426: <button type="button" aria-label="Close Bridge" data-hxi-focus=""
  455: <button type="button" aria-label="Refresh approval queues" title="Refresh approval queues" data-hxi-focus=""
Read ui/src/components/IntentSurface.tsx:112-133, 968-1050, 2396-2409
  24: import { BridgePanel } from './BridgePanel';
  118: const bridgeOpen = useStore((s) => s.bridgeOpen);
  130: const badgeCount = needsAttentionCount + unreadCount + pendingApprovalCount;
  999-1022: BRIDGE toggle; 1005 zIndex: 25; 1017 opacity: bridgeOpen ? 0 : 1
  1025: <BridgePanel open={bridgeOpen} onClose={() => useStore.setState({ bridgeOpen: false })} />
  1034-1038: data-testid="crew-collab-pill" ... position: 'fixed', top: 12, left: 12, zIndex: 25
  2407: placeholder="Ask ProbOS..."
Read ui/src/components/approvals/HxiApprovalFocus.tsx (8 lines): FOCUS_RING_CSS at 1-4
Read ui/src/components/approvals/ApprovalsCenterPanel.tsx:95-174: lifecycle 101-112, Escape/Tab 117-148, root 160-167
Read ui/src/components/bridge/BridgeNotifications.tsx:90-209: sourceVisible 99-107, observer 137-144, openGroupChatThread 194
Read ui/src/components/bridge/stations.tsx:1-215: STATION_META 53-60; Communications onExpand 94; ward-room-action 103-104
Grep openWardRoom|setWardRoomView in ui/src/store/useStore.ts
  836: openWardRoom: (channelId?: string) => void;   843: setWardRoomView
  2508: openWardRoom: async (channelId?: string) => {   2590: setWardRoomView: ... => set({ wardRoomView: view })
Read ui/src/components/wardroom/WardRoomPanel.tsx:200-279: docked 248-260; root 264; open at 106
Read ui/src/components/personnel/CrewPersonnelConsole.tsx:150-219: docked 185-196; root 226; open at 65
Read ui/src/components/settings/SettingsMain.tsx (326 lines): bool 72, enum 95/99, number 125, text 157, label 192, description 194-198, error 202-209
Read ui/src/components/settings/SettingsSidebar.tsx:75-114: input 87-92 placeholder only
Read ui/src/components/settings/sections/PerceptionLivePanel.tsx:405-449: select 427-429
Read ui/src/components/bridge/BridgeSystem.tsx:85-134: Shutdown reason 106-108; POST /api/system/shutdown 95
Read ui/src/App.tsx:40-157: type-to-focus 52-65; panels 119-146; badge slot 150
Read ui/index.html: 14 `* { margin: 0; padding: 0; box-sizing: border-box; }`; 19 font-family 'Inter'
Grep inert ui/node_modules/@types/react/index.d.ts
  2854: inert?: boolean | undefined;
Grep "version" ui/node_modules/react/package.json
  7: "version": "19.2.4",
Read ui/package.json: react ^19.0.0, @types/react ^19.0.0, jsdom ^29.0.0, vitest ^4.1.0, @playwright/test ^1.60.0
Read ui/vitest.config.ts: jsdom, setupFiles ./src/test/setup.ts, exclude e2e/**
Grep noEmit ui/tsconfig.json: 12 "noEmit": true; 21 "include": ["src"]
Read ui/playwright.issue1369.config.ts, ui/vite.issue1369.config.ts: port 5189, strictPort, proxy {}
Grep proxy|testMatch ui/vite.ad1207.config.ts ui/playwright.ad1207.config.ts: proxy {}, fault-visibility.spec.ts, port 5197
Grep installIssue1369Isolation ui/e2e/_helpers.ts: 102-120 options/evidence; 122 export; 261 escapedHttp; 266 escapedSockets; 298 "never connects"
Read ui/e2e/conversation-viewport.spec.ts:1-75 (assetPaths 44-57), 715-767 (fixture keys)
Read ui/src/__tests__/App.bf710.test.tsx:40-166
Read ui/src/components/approvals/__tests__/ApprovalsKeyboard.bf724.test.tsx:100-541
Read ui/src/components/__tests__/StationRowsKeyboard.bf725.test.tsx (183 lines)
Read ui/src/components/approvals/__tests__/ApprovalsInBridge.test.tsx:160-274, 585-719
Read ui/src/__tests__/AgentProfilePanel.threadKeyed.test.tsx:180-239
Read ui/e2e/crew-session-live-refresh.spec.ts:236-478
Read ui/e2e/fault-visibility.spec.ts:118-180
Read ui/src/components/bridge/__tests__/BridgeNotifications.test.tsx:262-293
Read ui/src/components/bridge/__tests__/stations.test.tsx:1-80
Grep sections:|kind: ui/src/components/settings/__tests__/SettingsPanel.test.tsx: 25-65 fixture
Grep interface ConfigSnapshot ui/src/store/useSettingsStore.ts: 23-33; GET /api/config 97, 138, 171
Read ui/src/deepLinkView.ts:36-65: parseViewTarget accepts '#compact&view=…'
Grep resolveEntryTarget ui/src/entryRoute.ts: 10 compact, 11 desktop
Read ui/src/store/useStore.ts:4232-4238: window.__store in DEV
Read ui/src/hooks/usePrefersReducedMotion.ts: export function usePrefersReducedMotion(): boolean (30)
Read ui/src/components/icons/Glyphs.tsx:1-30: GlyphProps { size, className, style } (no aria props)
Grep "^export" ui/src/components/knowledge/colors.ts: DEPT_COLORS 6
```

### Absence Verified (2026-11-28)

```
CLAIM: no primitive, token or theme module exists
RUN:   Glob ui/src/**/*{token,Token,theme,Theme,primitive,Primitive}* ; Glob ui/src/components/ui/**
FOUND: 0 ; 0
HOLDS: yes

CLAIM: production code sets inert nowhere
RUN:   Grep inert ui/src
FOUND: BridgeNotifications.tsx:103,142 (reads it); the rest are comments or test names
HOLDS: yes

CLAIM: nothing opens WorkspacePanel
RUN:   Grep openWorkspace ui/src ; Grep "workspaceOpen: true" ui/src
FOUND: useStore.ts:814 (type), :2012 (definition) ; useStore.ts:2012 and WorkspacePanel.test.tsx only
HOLDS: yes

CLAIM: only bf724:174 reads the Bridge heading as a span
RUN:   Grep "getByText\('Bridge'|getByText\(/\^Bridge|selector: 'span'" ui (excluding node_modules)
FOUND: ApprovalsKeyboard.bf724.test.tsx:174
HOLDS: yes

CLAIM: tests that look up the launcher by role while the Bridge is open
RUN:   Grep "Close Bridge|Mark all read|to full view|Refresh approval queues|\^BRIDGE|name: 'BRIDGE'" ui (excluding node_modules)
FOUND: ApprovalsInBridge.test.tsx:177,186 and crew-session-live-refresh.spec.ts:413,443 (open); the rest query it closed or query Bridge controls while open
HOLDS: yes (this drove D5)

CLAIM: no bridge/* component portals or handles Escape
RUN:   Grep "createPortal|'Escape'|onKeyDown" ui/src/components/bridge (non-test)
FOUND: BridgeCommunications.tsx:100 (Enter only); ShipsLockerPanel.tsx:162 (window listener, its own panel)
HOLDS: yes

CLAIM: port 5193 and the ids bridge-panel / bridge-launcher are unused
RUN:   Grep "519[0-9]|518[0-9]" ui (excluding node_modules) ; Grep "bridge-panel|bridge-launcher|id=\"bridge" ui
FOUND: 5187, 5189, 5197 only ; bridge-approval-*, bridge-source, bridge-faults, bridge-work-* only
HOLDS: yes

CLAIM: no test reads Settings controls by role or name that 1a changes
RUN:   Grep "name: ?['/\"](ON|OFF)|getByText\('(ON|OFF)'" ui/src tests ; Grep "field-|settings-search|camera-binding|getByRole" in Settings/Perception/Proactive tests
FOUND: 0 ; test-id lookups only (SettingsPanel.test.tsx:134-140, PerceptionParentChild.test.tsx:103-138, SettingsSidebar.test.tsx:57-80, cameraBindings 55-122)
HOLDS: yes
```

---

## 25a. Re-verification (2026-12-02, `b4e3e196db78e53abbb07233a68c34218100e87e`): drift table

Status: **held** (same file content and line), **moved** (new line, same code), **changed** (content differs), **gone**. Read, grep and `git` only. No test, build or install was run (the host is held quiet).

```
1  git rev-parse origin/main HEAD
     b4e3e196db78e53abbb07233a68c34218100e87e (both)
2  d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py
     git log AD-1391; GitHub issue titles AD-1419 (1655 issues, not truncated); prompts AD-1391
     CEILING: AD-1419 (GitHub issue titles)  NEXT: AD-1420
3  git diff --stat 3e286500 b4e3e196 -- ui/src/components/BridgePanel.tsx ui/src/components/IntentSurface.tsx
     ui/src/components/approvals ui/src/components/bridge ui/src/components/wardroom ui/src/components/personnel
     ui/src/components/settings ui/src/components/icons ui/src/components/knowledge ui/src/hooks ui/src/deepLinkView.ts
     ui/src/entryRoute.ts ui/src/store/useSettingsStore.ts ui/index.html ui/e2e ui/playwright.issue1369.config.ts
     ui/vite.issue1369.config.ts ui/playwright.ad1207.config.ts ui/vite.ad1207.config.ts ui/playwright.config.ts
     ui/vite.config.ts ui/vitest.config.ts ui/tsconfig.json ui/src/__tests__/App.bf710.test.tsx ui/src/components/__tests__
     ui/src/__tests__/AgentProfilePanel.threadKeyed.test.tsx ui/src/test ui/src/components/workspace ui/src/components/chats
     ui/src/components/spatial
     (no output: every listed path is byte-identical)
4  git diff --stat 3e286500 b4e3e196 -- ui/src/__tests__/IntentSurface.commandPalette.test.tsx ui/src/__tests__/WardRoomPanel.test.tsx
     ui/src/__tests__/WardRoomDmSync.test.tsx ui/src/__tests__/PerceptionLivePanel.sourceBindings.test.tsx
     ui/src/__tests__/CapabilityRequestPanel.test.tsx ui/src/__tests__/BuildReview.bf978.test.tsx
     ui/src/__tests__/BuildQueueApprove.bf937.test.tsx ui/src/components/profile/__tests__/ProfileChatTab.ad1291.e2e.test.tsx
     ui/src/deepLinkView.test.ts ui/src/components/profile/ProfileChatTab.tsx ui/src/components/workstation ...
     only ProfileChatTab.tsx (99 lines) and workstation/MonacoSurface* changed
5  git diff --stat 3e286500 b4e3e196 -- ui    -> 99 files, +17780 -747
6  git diff 3e286500 b4e3e196 -- ui/package.json ui/src/App.tsx ui/src/CompactApp.tsx ui/src/store/useStore.ts
     ui/src/components/profile/AgentProfilePanel.tsx
```

| # | Draft claim (section 25 or body) | Re-run | Status |
|---|---|---|---|
| A1 | `origin/main` = `3e286500` | cmd 1 | **changed**: `b4e3e196` |
| A2 | AD ceiling AD-1372, next AD-1373 | cmd 2 | **changed**: AD-1419, next AD-1420. No number needed. |
| A3 | Every `BridgePanel.tsx` anchor (37, 112-135, 136-155, 181-214, 236-292, 366-382, 375, 381, 386, 395-400, 403-412, 414-426, 455) | cmd 3; Read `BridgePanel.tsx:364-463` | held |
| A4 | `IntentSurface.tsx` 24, 118, 122-130, 998-1022 (1005 z 25, 1017 opacity), 1025, 1034-1038, 2400-2407 | cmd 3 | held |
| A5 | `HxiApprovalFocus.tsx:1-8`; `ApprovalsCenterPanel.tsx:101-174` | cmd 3 | held |
| A6 | `BridgeNotifications.tsx:99-144,194`; observer reads `inert` at `:103,142` | cmd 3; Grep `\binert\b ui/src` | held |
| A7 | `stations.tsx` STATION_META 53-60, onExpand 94, action 103-104 | cmd 3; Grep `id: '…'`: communications `:89` first | held |
| A8 | `useStore.ts` 836 / 843 / 2508 / 2590 | Grep `openWardRoom: \|setWardRoomView: ` | **moved**: 838 / 845 / 2510 / 2592 (two imports added at `:46-47`) |
| A9 | `useStore.ts:4232-4238` `window.__store` | Grep `__store` | **moved**: `:4253` |
| A10 | `useStore.ts:814,2012` `openWorkspace` | Grep `openWorkspace\|workspaceOpen: true` ui | **moved**: `:816,2014`; still no caller (absence re-run, below) |
| A11 | `WardRoomPanel.tsx` 106, 248-260, 264; `CrewPersonnelConsole.tsx` 65, 185-196, 226 | cmd 3 | held |
| A12 | `SettingsMain.tsx` 72, 95/99, 125, 157, 192, 194-198, 202-209; `SettingsSidebar.tsx:87-92`; `PerceptionLivePanel.tsx:427-429` | cmd 3 | held |
| A13 | `BridgeSystem.tsx:95,106-108` | cmd 3 | held |
| A14 | `App.tsx` type-to-focus 52-65, panels 119-146, badge slot 150 | Grep in `App.tsx` | **moved**: keydown listener `:65`, panels `:116-150` (now including `<HearingStatus />` at `:140`), `CommercialOverlayBadge` `:155` |
| A15 | `index.html:14,19` | cmd 3 | held |
| V1 | React 19.2.4 | Grep lock `node_modules/react` | held (`package-lock.json:5476-5477`) |
| V2 | `@types/react` `inert?: boolean` at `index.d.ts:2854` | Grep `D:\ProbOS\ui\node_modules\@types\react` (read only; 19.2.14, the lock's version, `package-lock.json:2588-2589`) | held. This worktree has no `ui/node_modules` (`ls` failed), so it was checked in the main checkout's install of the same version. |
| V3 | jsdom ^29 | lock `:4106-4107` 29.0.0 | held |
| V4 | `@playwright/test` ^1.60 | lock `:1801-1802` 1.60.0; `playwright` `:5262-5263` 1.60.0 | held |
| V5 | user-event, RTL | lock 14.6.1 (`:2428`), 16.3.2 (`:2400`) | held |
| V6 | vitest ^4.1.0, vite ^6 | cmd 6; lock `:6531`, `:6456` | **changed**: pinned 4.1.12 and 6.4.6 (lock was 4.1.0 and 6.4.1). No API the slice uses moved. |
| T1 | `vitest.config.ts` (jsdom, setup, excludes `e2e/**`); `tsconfig.json` `noEmit`, `include: ["src"]` | cmd 3 | held |
| T2 | `playwright.issue1369` + `vite.issue1369` port 5189, `strictPort`, `proxy: {}`; `ad1207` port 5197 | cmd 3; Grep ports | held |
| T3 | `_helpers.ts` 102-120, 122, 261, 266, 297-298 | cmd 3 | held. New observation: fixtures are fulfilled as status-200 JSON (`:207`); unmatched requests are recorded and aborted (`:226-227`). That observation drives D14. |
| T4 | `conversation-viewport.spec.ts:44-57,715-767`; `fault-visibility.spec.ts:118-180`; `crew-session-live-refresh.spec.ts:236-478` | cmd 3 (`ui/e2e` unchanged) | held |
| T5 | Pins `bf724:100-541`, `bf725`, `App.bf710:40-166`, `ApprovalsInBridge:160-274`, `AgentProfilePanel.threadKeyed:180-239`, `BridgeNotifications.test:262-293`, `stations.test:1-80`, `SettingsPanel.test:25-65` | cmd 3 | held |
| T6 | M2 and M3 focused file lists exist | cmd 4 | held (`IntentSurface.audioRender.test.tsx` changed but still matches the `IntentSurface.` prefix) |
| T7 | CI and the gate (#2023, #2025, #2028) | `git log --grep`; `git diff --stat 8e8a2ee8^1 107b6dfa`; Grep `scripts/run_test_gate.py`, `scripts/select_tests.py`, `.github/workflows` | held, with a clarification. #2023/#2025 changed only the Python selector. `select_tests.py:259` widens on `ui/package*.json`, which 1a does not touch. `run_test_gate.py` runs no Vitest or Playwright. CI's `ui-tests` job runs `npm ci`, `npm run test` (the whole Vitest suite) and `npm run build` (`ci.yml:266-278`) and no Playwright. So the full Vitest suite runs once, in CI on the PR. The isolated Playwright runs are local only (M4). |
| F-2 | F2 `useStore.ts:2012` | A10 | **moved** `:2014` |
| F-3 | F3 `ProfileChatTab.tsx:144` | `git show 3e286500:…ProfileChatTab.tsx` lines 141-148; Grep `^function renderMessageBodyWithArtifacts` | **moved** `:184` |
| F-4 | F4 `App.tsx:150` | A14 | **moved** `:155` |
| F-6 | F6 `BrowserWorkstation.tsx:902` | Glob: the path is `workstation/BrowserWorkstation.tsx`; Grep `'Escape'` `:905` at both SHAs | held (path qualified); a fourth instance was added (`LessonRecordings.tsx:287,350`) |
| F-7 | F7 colour maps (`knowledge/colors.ts:6`, `BridgeCards.tsx:7`, `spatial/types.ts:34`, `stations.tsx:53`, `chats/chatFilters.ts:21-22`) | cmd 3; Grep `^const DEPT_COLORS` | held, but **incomplete**: `AgentProfilePanel.tsx:36` is a sixth map. It was present at `3e286500` too (it shows as context in cmd 6), so it was missed rather than added. F7 is corrected. |
| P1 | `AgentProfilePanel` z 27 (`z.room`) | Grep `zIndex` | held (value), **moved** to `:411` |
| N1 | New: hearing block placement | Read `HearingStatus.tsx` (whole), `HearingMuteButton.tsx` (whole), `useHearingLifecycle.ts`, `hearingApi.ts:77-162`, `crewScopeFetch.ts`; Grep `_loadCorner` (`useCameraStore.ts:21` default `'tr'`); Read `HearingStatus.test.tsx:612-651` | new; D14, D15, F12, F13 |
| N2 | New: Lessons tab | `git diff` of `AgentProfilePanel.tsx`; Grep raw controls in `*Lesson*.tsx`; Grep `lessonStyle.ts` | new; section 0, F6, F13 |
| N3 | New persisted keys from AD-1378? | Grep `localStorage\|sessionStorage` over the hearing and lessons stores, components and audio links | none, so section 11's "no new key" is unaffected |

### Absence re-verified (2026-12-02)

```
CLAIM: no primitive, token or theme module exists
RUN:   Glob ui/src/**/*{token,Token,theme,Theme,primitive,Primitive}* ; Glob ui/src/components/ui/**
FOUND: 0 ; 0
HOLDS: yes

CLAIM: production code sets inert nowhere
RUN:   Grep \binert\b ui/src
FOUND: BridgeNotifications.tsx:103,142 (reads it); the rest are comments or test names (BridgePanel.tsx:84, IntentSurface.tsx:507, voice.ts:58, SettingsMain.tsx:295, tests)
HOLDS: yes

CLAIM: nothing opens WorkspacePanel
RUN:   Grep "openWorkspace|workspaceOpen: true" ui (excluding node_modules)
FOUND: useStore.ts:816 (type), :2014 (definition); WorkspacePanel.test.tsx only
HOLDS: yes

CLAIM: only bf724:174 reads the Bridge heading as a span
RUN:   Grep "getByText\('Bridge'|getByText\(/\^Bridge|selector: 'span'" ui (excluding node_modules)
FOUND: ApprovalsKeyboard.bf724.test.tsx:174
HOLDS: yes

CLAIM: no new test queries a Bridge control by name (the D5 list is complete)
RUN:   Grep "Close Bridge|Mark all read|to full view|Refresh approval queues|\^BRIDGE|name: 'BRIDGE'" ui (files)
FOUND: 10 files (ApprovalsInBridge, bf724, ApprovalsCenterPanel, BridgePanel, AgentProfilePanel.threadKeyed,
       e2e conversation-viewport, crew-session-live-refresh, fault-visibility, capability-fulfilment-retry, approval-ui),
       every one byte-identical to 3e286500 (cmd 3), so the draft's D5 reading of them still holds; no new file matches
HOLDS: yes

CLAIM: no AD-1378 test renders the Bridge
RUN:   Grep "BridgePanel|IntentSurface|WardRoomPanel|CrewPersonnelConsole|SettingsMain|stations" in the new hearing, lessons and voice tests
FOUND: IntentSurface.audioRender.test.tsx (renders IntentSurface; does not query the launcher or the Bridge);
       HearingStatus.test.tsx:635 (a comment)
HOLDS: yes

CLAIM: no bridge/* component portals or handles Escape
RUN:   Grep "createPortal|'Escape'|onKeyDown" ui/src/components/bridge (non-test)
FOUND: BridgeCommunications.tsx:100 (Enter only); ShipsLockerPanel.tsx:162 (window listener)
HOLDS: yes

CLAIM: port 5193 and the ids bridge-panel / bridge-launcher are unused
RUN:   Grep "519[0-9]|518[0-9]" ui (excluding node_modules, lock, fixtures) ; Grep "bridge-panel|bridge-launcher|id=\"bridge" ui
FOUND: 5187 (issue1370, agent-telemetry), 5189 (issue1369), 5197 (ad1207) only ; bridge-approval-*, bridge-work-*, bridge-faults, bridge-source only
HOLDS: yes
```

---

## 26. Execution instructions (the highest-risk constraints, restated)

1. **The live vessel is out of bounds.** Never build into `D:\ProbOS\ui\dist`, never pass `--outDir`, never run `playwright.config.ts` or a bare `npm run dev`, never restart the vessel. Browser runs use only `playwright.ad1202.config.ts`, `playwright.ad1207.config.ts` and `playwright.issue1369.config.ts`.
2. **Update, never delete,** a pin; the only permitted edits to existing assertions are the four in 6.10 (the fourth added 2026-12-02), each with its reason inline.
3. **Do not touch** `BridgeNotifications.tsx`, `BridgeSystem.tsx`, `BridgeCards.tsx`, `ApprovalsCenterPanel.tsx` or any Settings `style`.
4. **Every primitive renders exactly one element**: no wrapper around the `<button>`.
5. **Never `git add -A`.** Stage by path; stage only this slice's hunks in `PROGRESS.md` and `DECISIONS.md`; never hand-edit the ledger.
6. **Stop and return to the Architect** if the 14-step walk finds an offscreen stop outside the three repaired surfaces, if M0's drift check shows a change beyond line shifts, or if any test outside 6.10 needs an assertion change (`HearingStatus.test.tsx` included).
7. **Run M0 first** (revised 2026-12-02): the drift check against `b4e3e196`, then `npm ci` only once the orchestrator clears the host.
