# AD-1308 slice 2b: the navigation band (named destinations, a clear top band, the roster by keyboard, the room's controls)

**One line.** Replace the Crew pill and the floating stage switcher with one navigation band at the top left: **Crew · Conversations · Work · Knowledge · Settings**, folded into **Conversations** and a **Navigate** disclosure below 900 px. The band stays visible during global chat. It is laid out so the band, the BRIDGE launcher, the stage tabs and the badge slot never overlap. The Bridge's content and the crew room move clear of the hearing block, which stays where it is and above everything. The crew roster becomes keyboard-operable, and the room's Close and Minimize reach 24 px.

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-02
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04 — refreshed against AD-1202 slices 1a and 1b, AD-1308 slice 1 as merged and slice 2a as built (`312ba405`), and given the Captain's rooms direction of 2026-12-04 (S2b-D13, F66): anchors, section 4.8, M0, the M1 gate, the M4 exit, spec 1's size rule, mutation row 1's 2a test, F67 and the orchestration pointers; no other decision, milestone, test count or mutation row changed. Changes listed in section 25b.
**Amended by:** the HXI-lane orchestrator (GitHub Copilot), 2026-12-04, after 2a merged: the tokens for the merge are filled (`8f306eff`, PR #2052), and four statements the merge made false are updated (the Status and Verified against rows, section 16's first bullet and risk R1). No decision, milestone, test count or mutation row changed.
**Amended by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-04, on the orchestrator's consult (M2 built, before its review): a hearing block anchored in a bottom corner (`bl`, `br`) or taller than the space below it made the clearance push the Bridge's content down by about a viewport height and collapse the quarters to height 0 (computed, probe in the orchestrator's session). Ruling: only a top-corner block is published (S2b-D6), and both consumers share a floor, `MIN_CLEARED_HEIGHT` 120 (S2b-D7, S2b-D8, 4.5); the Bridge reads the window size from state (4.7); 5 new cases (6.3-9, 6.3-10, 6.4-4, 6.5-4, 6.5-5; total 49), mutation rows 17 to 20, section 8 bullets, R6, F68, absence 13.
**Amended by:** the HXI-lane orchestrator and a Builder (GitHub Copilot, Claude Sonnet 5.5), 2026-12-04 — after the build and its reviews: the interfaces and cases as built (sections 4.1, 4.3, 4.4, 4.7, S2b-D10 and 6), the pre-authorized fixture as applied (5.5), the browser spec as built (section 9), the as-built record (section 13), the mutation tables (section 14), the audit evidence (section 15), the tracking note (section 17), the follow-ups F69 to F71 (section 22), the risk statuses (section 24), absence 3 and a new section 25c that lists these edits. No decision was reversed. The cases rose from 49 to 52.

| | |
|---|---|
| Issue | #1363 (AD-1308), program #1360. The PR says `Refs #1363.` and closes nothing (slice 3 remains). |
| Status | **Built and reviewed in the pull request that adds this file; AD-1308 slice 2a had merged** (`prompts/ad-1308-s2a-one-place-at-a-time.md`; merge `8f306eff`, PR #2052). Its predecessors have merged: AD-1202 slice 1a (`54505c33`), AD-1308 slice 1 (`fc3a7d3c`) and AD-1202 slice 1b (`bdf03fbe`). M0 fails closed and first checks that 2a is in the tree. |
| Verified against | Re-verified 2026-12-04 at `312ba405` (`refs/review/hxi2a-m4-r4`, 2a's final tree on `feat/ad-1308-s2a-20261203`), with 1a at `54505c33`, slice 1 at `fc3a7d3c` and 1b at `bdf03fbe`; 2a then merged as `8f306eff` (PR #2052), and the `ui/` tree of that merge equals the `ui/` tree of `312ba405`. `git diff --stat 1dda87fb origin/main -- ui` was empty before that merge, so every `ui/` anchor outside 2a's files is main's. Every anchor is read from the built tree; each one that moved is in section 25b. First drafted at `b4e3e196db78e53abbb07233a68c34218100e87e`. |
| Decisions | Recorded once, in 2a section 3: S2-D14 (taxonomy) and S2-D15 (first run, keyboard), unchanged in 2a as built (2a contract `:119-126`); S2b-D2 refines S2-D15's fold (Conversations stays outside **Navigate**). 2b-only decisions are in section 3 below, with the rooms mapping in S2b-D13. |
| Numbering | No new number. AD ceiling **AD-1419** (`scripts/ad_ceiling.py`, re-run 2026-12-04, GitHub issue titles: 1658 issues, not truncated; next free AD-1420). No BF. |
| Estimated tests | **52 new Vitest cases** in 8 new files. **0 changed assertions** in existing tests. **1 isolated Playwright spec**: 6 tests x 3 viewports. One fixture addition to `conversation-viewport.spec.ts` (two lines), pre-authorized by 5.5 and applied in M4 (see 5.5, as applied). |
| Scope | UI only. No backend contract, dependency, store field, CSS file or `localStorage` key. |

---

## 0. The slice (quotable)

> AD-1308 slice 2b gives the HXI named places.
>
> **The band.** One navigation band at the top left lists **Crew** (the roster, the way to each crew member's quarters), **Conversations** (the 1:1 and group conversations), **Work** (the Work Board), **Knowledge** (Ship's Records) and **Settings**. The **BRIDGE** launcher stays at the top right as the place for attention. Below 900 px the band shows **Conversations** and a **Navigate** button that lists the rest. Off the canvas, the stage tabs (CANVAS, KANBAN, SYSTEM, WORK, BILLS) sit inside the band instead of underneath the Crew pill. The band stays visible while the Captain talks to ProbOS in the global chat.
>
> **The hearing block.** It stays where it is and above everything. When it sits in a top corner (its default), the Bridge's content now starts below it, and a crew member's quarters no longer slide under it. In a bottom corner it overlaps as before (F68).
>
> **Keyboard.** The crew roster's rows and department filters are buttons, so the Captain can reach any crew member's quarters by keyboard. The Close and Minimize controls of the quarters, and their tabs, are at least 24 px.
>
> **Not in 2b:**
> - the Lessons controls and their dialog (the AD-1202 Dialog slice);
> - Settings as a full view over the band (AD-1312);
> - the compact and mobile shells, group-room links and versioned layout (slice 3).

---

## 1. Problem (anchors re-read 2026-12-04 at `312ba405`, 2a's final tree)

1. **Three things share one corner (1a F4, B3-2, B3-6).**
   - `ViewSwitcher` sits at `top: 12, left: 12, zIndex: 25` (`ViewSwitcher.tsx:32-35`).
   - The Crew pill uses the same position and z, rendered after it, so it paints over the CANVAS tab (`IntentSurface.tsx:1017,1021-1043`; position `:1028`). Since 2a it carries `id={CONVERSATIONS_LAUNCHER_ID}` (`:1023`).
   - The commercial badge slot uses the same position again (`App.tsx:170-172`).
   - The pill hides during global chat (`IntentSurface.tsx:1021`, `!active`), so navigation disappears exactly when the Captain is talking to the ship, and 2a's focus fallback finds no target then (S2-D7).
2. **The names are hidden.** Every destination lives in a Bridge station (`stations.tsx:82-217`), and the only top-level entry is a pill labelled "Crew" that opens Chats (`IntentSurface.tsx:1025,1041`).
3. **The hearing block covers controls (1a F12, slice 1 F16).**
   - The block is z 999 at `top: 44 + 36*n`, `right: 8`, up to 380 px wide (`HearingStatus.tsx:24,35-49,180-189`).
   - The open Bridge is 380 px wide at the right edge (`BridgePanel.tsx:351-367`, width `:354-355`). Its content starts under a header about 47 px tall (`:374-419`), so the first section header and its Expand control sit under the block.
   - A crew member's quarters (the crew room) clamp to the viewport only (`AgentProfilePanel.tsx:154-157`). At 390 px they span the full width, so the block can cover their title bar and Close.
4. **The roster has no keyboard path (F14).** The filter chips and crew rows are `div`s with `onClick` (`CrewRosterPanel.tsx:217-240,242-265`), and its close control is a `div` reading `x` (`:152-160`).
5. **The room's chrome controls are small (F17).** Minimize and Close are raw buttons with `fontSize: 16, padding: '0 4px'` (`AgentProfilePanel.tsx:766-789`). The tabs are raw buttons (`:824-849`). 2a's Copy link before them is already 1a's `IconButton` (`:544-557`).
6. **The docked Ward Room's header lies under the top-left band, and the docked Personnel console's lies under the launcher** (B3-5; `WardRoomPanel.tsx:250-257` and `CrewPersonnelConsole.tsx:186-193` are both at `top: 0`, z 20).

---

## 2. Solution

- **`ui/src/navigation/shipDestinations.ts`** (pure): the five destinations as data, each with an `open` that calls an existing initializer and an `isCurrent`. 2a's host keeps them one at a time with no extra code.
- **`ui/src/components/shell/ShipNav.tsx`**: the band. It is a `<nav>`, built on 1a's `Button` and `Disclosure`.
  - It renders `ViewSwitcher` in flow and the commercial badge slot at its end.
  - The Conversations item carries the pill's `data-testid` and 2a's `CONVERSATIONS_LAUNCHER_ID`.
- **`ui/src/components/shell/topBand.ts`**: `TOP_BAND_BOTTOM = 40`. The Work Board's clearance and the docked panels read it.
- **`ui/src/components/ui/indicatorInset.ts`**: the hearing block publishes its measured rect while it sits in a top corner, and two consumers read it. Neither clears a block that would leave less than `MIN_CLEARED_HEIGHT` below it:
  - the Bridge starts its scroll area below the block;
  - the room's placement, `profile/roomPlacement.ts`, starts below the block when the two overlap horizontally.
- **The roster** (`CrewRosterPanel.tsx`) and **the room's chrome**: 1a's primitives, with the same styles.

Heavier designs rejected:

| Rejected | What it would add | Why 2b does not need it |
|---|---|---|
| A new navigation store or a destination registry | State and an unused layer | The five destinations are five existing initializers. The band is their only consumer. |
| `role="menu"` / `menubar` for the band | Arrow-key roving focus and typeahead | The APG recommends disclosure navigation for site navigation. Tab and Enter are enough for five items. |
| Reserving the top 40 px for the crew room | A changed room clamp | It breaks the #1369 bounded-host pins (`AgentProfilePanel.threadKeyed.test.tsx:177-319` expects `top: 0` for large rooms). #1369's sizes stay (B6). The room moves only to clear the hearing block. |
| Moving or shrinking the hearing block | Touching AD-1378's placement and its pins (`HearingStatus.test.tsx:617-678`) | The block is the privacy indicator: it stays put and on top. Its neighbours make room (1a F12). |
| A CSS variable for the inset | The app's first `var(--…)` (1a D1: inline styles, tokens as TypeScript) | One tiny external-store module, read with `useSyncExternalStore`. |
| Icons-only band at narrow widths | Five new glyphs and names that are only spoken by screen readers | Words carry the taxonomy. Folding into **Navigate** keeps them. |

---

## 3. Decisions specific to 2b (the slice-wide ones are 2a S2-D1 to D15)

| # | Decision | Reason |
|---|---|---|
| S2b-D1 | **The band is one `<nav aria-label="Ship navigation">` at `top: 12, left: 12`, z `z.launcher` (25), one row, its bottom at most 40 px (24 px controls).** | One row keeps the Work Board's 40 px clearance (`WorkBoard.tsx:76-77`; pinned at `WorkBoard.bf604.test.tsx:42`). The z matches the launcher's. |
| S2b-D2 | **The forms.** At 900 px and above: Crew, Conversations, Work, Knowledge and Settings, then the stage tabs when off the canvas, then the badge slot. Below 900 px: Conversations, then the **Navigate** disclosure. Its list holds Crew, Work, Knowledge and Settings, and, off the canvas, a "View" group with the stage tabs. | Conversations is the pill's successor. It keeps its testid and is always one click away (`conversation-viewport.spec.ts` activates it at every viewport: `:916,1086,1128,1363,1499`). Five labels plus up to five tabs do not fit 390 px beside the launcher. |
| S2b-D3 | **The current destination carries `aria-current="page"`** and the amber colour (`color.amber`). Current means: the roster, Chats, Ship's Records or Settings is open, or the stage is `work`. | WCAG 1.3.1 / 4.1.2. "Selected" is shown in colour and in the accessibility tree. |
| S2b-D4 | **The disclosure.** Activating an item closes it. Escape on the toggle or the list closes it, calls `preventDefault`, and focuses the toggle. A pointer-down outside the band closes it. It never traps focus. | APG disclosure navigation. |
| S2b-D5 | **The band is visible during global chat.** The `!active` gate goes. | #1363: "Keep navigation reachable during global chat". The live review observed "global chat hides Crew". Spec 3 proves the band does not meet the expanded intent surface. |
| S2b-D6 | **The hearing block publishes its rect** (`top`, `bottom`, `left`, `right`, from `getBoundingClientRect`) when it renders in a top corner (`tl` or `tr`). It publishes `null` when it renders nothing, sits in a bottom corner (`bl`, `br`) or unmounts. It re-measures on resize, via `ResizeObserver` when it exists and on `window` `resize`. | The block's height depends on live crew entries. Only a measurement is honest. jsdom has no `ResizeObserver` (`ui/src/test` has no polyfill), so the guard is required. Both consumers clear a block that covers the *start* of their content, and only a block anchored at the top does that. A bottom block (`HearingStatus.tsx:32-33`) would push the Bridge's content and the quarters to the bottom of the viewport (computed 2026-12-04 at 1440x1000: Bridge `marginTop` 953, quarters height 0). The corner is the producer's own fact, so the producer decides. A bottom block stays as before 2b (F68). |
| S2b-D7 | **The Bridge's scroll area gets `marginTop = max(0, block.bottom + 8 - headerBottom)`** when the Bridge is open and the block overlaps its horizontal span. Otherwise 0. It is also 0 when less than `MIN_CLEARED_HEIGHT` (120) would remain between `block.bottom + 8` and the viewport's bottom; the block then overlaps as before 2b. The span and the floor use the window size read on mount and on `resize`. | The block stays on top, and the Bridge's first section header and its Expand control are no longer under it. The scroll area itself starts lower, so nothing scrolls under the block. The floor keeps a block with no maximum height (its rows follow the operator's `hearing.crew_allowlist`) from leaving the Bridge no content. |
| S2b-D8 | **The room's top is at least `block.bottom + 8` when the block overlaps the room horizontally and at least `MIN_CLEARED_HEIGHT` (120) of viewport remains below that line.** Height then shrinks to fit. Otherwise, and with no block, placement is byte-identical to today. | Settles F16 without moving the privacy indicator, and keeps #1369's pins (they publish no block). The same floor as D7: a room of height 0 is open but invisible. |
| S2b-D9 | **Docked Ward Room and docked Personnel start at `TOP_BAND_BOTTOM`** (40) instead of 0. | B3-5. These are full-height side panels. Floating and maximized modes are unchanged (`WardRoomPanel.windowmode.test.tsx:48`, `CrewPersonnelConsole.test.tsx:79` pin floating `top: 80px`). |
| S2b-D10 | **The roster.** Chips become `Button` with `aria-pressed`. Rows become `Button` (`width: '100%'`, `textAlign: 'left'`, the same padding and hover), disabled when the entry has no `agentId`. Close becomes `IconButton label="Close crew roster"`. Each keeps its visible text and styles. A row's inner layout elements are `span`s, because a native `<button>` may hold phrasing content only (M3 review round 1); the roster's close adds no `textAlign`. | F14. A keyboard path from Crew to a room. |
| S2b-D11 | **Room chrome.** Minimize and Close become `IconButton` (`label` the existing `aria-label`, `title` kept: tests use `getByTitle('Close', { exact: true })`). The tabs become `Button` with their existing style. Lessons controls are not touched. | F17. The F13 Lessons controls move to the AD-1202 Dialog slice together with F6, so `LessonRecordings.tsx` is changed once. This revises S1-D9. |
| S2b-D12 | **The commercial badge slot moves from `App.tsx` into the band**, after the stage tabs, still mounted unconditionally. | It renders `null` in OSS. AD-944 requires it to stay mounted. In the band it can never overlap another control. |
| S2b-D13 | **The labels and the rooms** (the Captain's direction of 2026-12-04 on #1363, comment 7403115566: the vessel is made of rooms). The five labels stay as S2-D14 set them; each maps to the direction's table as follows: | The direction asks that 2b say how its labels map to the rooms, and that the crew room be called **quarters** where a label is needed. It does not ask for new labels, and every room it lists that has no HXI surface today is a candidate destination (F66), not 2b work. |
| | - **Crew**: the roster, which is not a room; it is the way to every crew member's **Quarters** (a row opens them through `navigate`, by identity). | |
| | - **Conversations**: a view across two rooms, not a room: the 1:1 conversations held in each crew member's Quarters and the group threads of the **Ward Room** (`{kind: 'room'}`). The Ward Room itself gets no label in 2b; it stays in the Bridge's Communications station and the palette (S2-D14). | |
| | - **Work**: no room. It is the Work Board stage, a view of the ship's work; department spaces may hold it later (F66). | |
| | - **Knowledge**: the room **Ship's Records** (`KnowledgeBrowserPanel`). The label keeps #1363's word; the place it opens is Ship's Records. | |
| | - **Settings**: no room; the ship's configuration (a full view, F30). | |
| | - The **BRIDGE** launcher at the top right is the room **Bridge**. | |
| | User-facing text in 2b says **quarters** for the crew room; the code keeps its names (`AgentProfilePanel`, `{kind: 'crew'}`), and the existing control names (`Close profile`, `Minimize profile`) are unchanged (S2b-D11). | |

**Captain conditions:** none (presentation and accessibility inside #1360; no control weakened). **Data honesty:** the band shows only names and the current place. It shows no counts, no activity and no progress. **Full access:** the Captain always has full access to every room, crew quarters included (settled, #1363, 2026-12-04); no 2b control, label or fold hides a room from him (below 900 px the four other names move into **Navigate**, one activation away).

---

## 4. Contracts

### 4.1 `ui/src/navigation/shipDestinations.ts` (new, pure)

```ts
type StoreHook = typeof import('../store/useStore').useStore;
type SettingsHook = typeof import('../store/useSettingsStore').useSettingsStore;
import type { HXIState } from '../store/useStore';
import type { SettingsState } from '../store/useSettingsStore';

export type ShipDestinationId = 'crew' | 'conversations' | 'work' | 'knowledge' | 'settings';
export interface ShipDestination {
  id: ShipDestinationId;
  label: string;                               // 'Crew' | 'Conversations' | 'Work' | 'Knowledge' | 'Settings'
  isCurrent(main: HXIState, settings: Pick<SettingsState, 'open'>): boolean;   // the band subscribes to settings.open only
  open(deps: { store: StoreHook; settings: SettingsHook }): void;
}
export const SHIP_DESTINATIONS: readonly ShipDestination[];   // in that order
```

| id | `open` | `isCurrent` |
|---|---|---|
| `crew` | `void store.getState().openCrewManifest()` (`useStore.ts:1930`) | `crewManifestOpen` |
| `conversations` | `store.getState().openChats()` (`:2009`) | `chatsOpen` |
| `work` | `store.setState({ mainViewer: 'work' })` (the idiom of `stations.tsx:154`, `deepLinkView.ts:67`) | `mainViewer === 'work'` |
| `knowledge` | `void store.getState().openKnowledgeBrowser()` (`:2140`) | `knowledgeBrowserOpen` |
| `settings` | `void settings.getState().openSettings()` (`useSettingsStore.ts:159`) | `settings.open` |

### 4.2 `ui/src/components/shell/topBand.ts` (new)

```ts
/** AD-1308 S2b: the top band's bottom edge (12 px inset + 24 px controls + 4 px). The Work Board clears it;
 *  docked side panels start below it. The hearing block's first step (44) sits just under it. */
export const TOP_BAND_BOTTOM = 40;
```

`WorkBoard.tsx:77` becomes `const TAB_BAR_CLEARANCE = TOP_BAND_BOTTOM;`, with the import added. The value is unchanged and `WorkBoard.bf604.test.tsx:42` holds.

### 4.3 `ui/src/components/shell/ShipNav.tsx` (new)

```ts
export const SHIP_NAV_WIDE_MIN = 900;
export const ShipNav: React.MemoExoticComponent<() => React.JSX.Element>;
```

- **Root.** `<nav aria-label="Ship navigation" data-testid="ship-nav">` with style `position: 'fixed', top: 12, left: 12, zIndex: z.launcher, display: 'flex', alignItems: 'center', gap: 4, flexWrap: 'nowrap', maxWidth: 'calc(100vw - 120px)'`. The 120 px clears the launcher at `right: 12`.
- **The viewport width.** `innerWidth`, read on mount and on `resize`, in the pattern of `AgentProfilePanel.tsx:148-153`. `SHIP_NAV_WIDE_MIN` (900) is independent of 2a's `BRIDGE_SIDE_BY_SIDE_MIN_WIDTH` (800, `navigation/host.ts:31`), which the host reads per store notification; 2b neither reads nor changes it. A non-finite `innerWidth` reads as 0.
- **Subscriptions and the stage fallback.** The band is `memo`. It subscribes to `useSettingsStore((s) => s.open)`, to the main store through a selector that returns the ids of the current destinations as one string, and through one that tells whether the stage is off the canvas, so a parent render or an unrelated settings or store change does not re-render it (M1 review round 1). It calls `useStageFallback()` (4.4) itself: below `SHIP_NAV_WIDE_MIN` the stage tabs are folded into a list that is mounted only while it is open, and the Kanban-to-Work fallback must not depend on that list (M1 review round 1).
- **Item style.** `Button` with the pill's look: `padding: '4px 10px'`, `borderRadius: 12`, `border: '1px solid rgba(240,176,96,0.35)'`, `background: 'rgba(20,22,30,0.85)'`, `fontFamily: font.mono`, `fontSize: 11`, `fontWeight: 600`, `letterSpacing: 0.5`. The colour is `color.amber` when current, else `color.text`.
- **Conversations item.** It carries `id={CONVERSATIONS_LAUNCHER_ID}` (2a, `navigation/host.ts:34`; the room's `fallbackFocus` reads it, `AgentProfilePanel.tsx:391`) and `data-testid="crew-collab-pill"`, and `title="Conversations: 1:1 and group conversations with the crew"` (S2b-D13: rooms are places, not conversations). It keeps the pill's people glyph before the word (`IntentSurface.tsx:1036-1040`). It is rendered at every width and during global chat, so 2a's focus fallback always finds it.
- **Wide form.** The five items, then `<ViewSwitcher placement="inline" />`, then `<CommercialOverlayBadge />`.
- **Narrow form.**
  - The Conversations item, then `Disclosure` (label "Navigate", `ChevronDown` glyph, `expanded`, `controls={listId}`), then the badge.
  - When expanded, a `<ul id={listId}>` at `position: 'absolute', top: 'calc(100% + 4px)', left: 0`, with the band's panel colours and `minWidth: 180`. One `<li>` per remaining destination, each a full-width `Button`. Off the canvas, a final `<li>` holds a "View" label and `<ViewSwitcher placement="list" />`.
- **Selection.** Each item runs `open({ store: useStore, settings: useSettingsStore })`, then closes the list. The band closes nothing itself: 2a's host (installed by `App.tsx:106-108`) applies the one-at-a-time rule to the flag the item set, through the store's own close actions (S2-D2, S2-D3). It writes no hash; when its open minimizes a crew member's quarters, 2a's address sync removes the crew keys (S2-D8), as for any other opener. A stage tab chosen in the list also closes it (`ViewSwitcher`'s `onSelect`), and so does a `resize` to `SHIP_NAV_WIDE_MIN` or wider.
- **Escape and outside clicks.** S2b-D4. The list's `pointerdown` listener lives on `document`, only while the list is open, and is removed on close.

### 4.4 `ViewSwitcher.tsx` (prop added)

`export function ViewSwitcher({ placement = 'fixed', onSelect }: { placement?: 'fixed' | 'inline' | 'list'; onSelect?: () => void } = {})`:
- `fixed` keeps today's root style byte for byte.
- `inline` drops `position`, `top`, `left` and `zIndex`.
- `list` also sets `flexDirection: 'column'`.
- `onSelect` runs after a tab has set the stage.
- `export function useStageFallback(): void` holds the Kanban-to-Work fallback effect (it was `ViewSwitcher.tsx:15-19`), exported so that the band can run it while the tabs are not mounted. The effect re-reads the live store (`useStore.getState()`) before it writes, and writes `{ mainViewer: 'work' }` only if the stage is still `kanban` with no builds: the band's call and a mounted switcher's call can both run in one commit, and the second finds the first's write and writes nothing (case 6.2-14; the object form is what `ViewSwitcher.bf604.test.tsx:54` asserts).

The tabs, their styles and `return null` on canvas are unchanged; the fallback effect moved into `useStageFallback`. `ComponentRendering.test.tsx:102-131` and `ViewSwitcher.bf604.test.tsx` use the default and pass unchanged.

### 4.5 `ui/src/components/ui/indicatorInset.ts` (new)

```ts
export interface IndicatorRect { top: number; bottom: number; left: number; right: number }
export function publishIndicatorRect(rect: IndicatorRect | null): void;     // notifies only on a changed value
export function getIndicatorRect(): IndicatorRect | null;
export function subscribeIndicatorRect(listener: () => void): () => void;
export function useIndicatorRect(): IndicatorRect | null;                    // useSyncExternalStore
/** Content shorter than this after clearing is not worth clearing for: the block overlaps it, as before 2b. */
export const MIN_CLEARED_HEIGHT = 120;
/** Pure: how far below `top` content must start to clear `rect` within the horizontal span; 0 when no overlap,
 *  or when `span.bottom` is given and less than MIN_CLEARED_HEIGHT would remain below the cleared line. */
export function clearanceBelow(rect: IndicatorRect | null, span: { left: number; right: number; bottom?: number }, top: number, gap?: number): number;
```

Let `c = max(0, rect.bottom + (gap ?? 8) - top)` when `rect` overlaps `span` horizontally (`rect.left < span.right && rect.right > span.left`), else 0. `clearanceBelow` returns `span.bottom !== undefined && span.bottom - (top + c) < MIN_CLEARED_HEIGHT ? 0 : c`. Callers that pass no `bottom` (6.3-1, 6.3-2) are unchanged. A `null` rect means no block is shown, or it sits in a bottom corner (S2b-D6).

### 4.6 `profile/roomPlacement.ts` (new, pure)

```ts
export interface RoomPlacement { left: number; top: number; width: number; height: number }
export function placeRoom(input: {
  size: { w: number; h: number }; pos: { x: number; y: number };
  viewport: { w: number; h: number }; indicator: IndicatorRect | null;
}): RoomPlacement;
```

- **Width and left.** `width = min(size.w, viewport.w)`; `left` is clamped exactly as `AgentProfilePanel.tsx:156`.
- **Base top.** `baseHeight = min(size.h, viewport.h)`; `baseTop` is clamped exactly as `:157`.
- **Clearance.** `minTop = clearanceBelow(indicator, { left, right: left + width, bottom: viewport.h }, 0)`. Then `top = max(baseTop, minTop)` and `height = max(0, min(baseHeight, viewport.h - top))`.
- **No indicator.** With `indicator === null` the result equals today's four values. Test 6.3-6 checks this against every case of the #1369 matrix it can reproduce.

`AgentProfilePanel.tsx:154-157` is replaced by `const { left, top, width, height } = placeRoom({ size, pos, viewport, indicator: useIndicatorRect() });`. The hook call goes with the other hooks, above the `return null` line (`:420`).

### 4.7 Other changes

- **`HearingStatus.tsx`.** Add a `ref` on the region `div` (`:175` in 2a's code; `:197` as built). Above its first `return`, add a `useLayoutEffect` with no dependency array. It publishes the region's rect when the ref is set and `corner` is `tl` or `tr`, and `null` otherwise, and installs a `ResizeObserver` (when defined) and a `window` `resize` listener. On unmount it publishes `null`. The unmount publication is its own mount-only layout effect, so that a re-render's cleanup does not publish `null` and notify every subscriber twice. No style and no placement change.
- **`BridgePanel.tsx`.** A `ref` on the header `div` (`:374` in 2a's code; `:397` as built), and `headerBottom` read in a layout effect keyed on `open` and the indicator. A mount-only effect also observes the header with a `ResizeObserver` (when one exists, so not in jsdom) and re-reads `headerBottom` when the header's size changes (a "Mark all read" control appearing, the header wrapping at a narrow or zoomed window; M2 review round 1; case 6.5-6). The header and the scroll `div` carry `data-testid="bridge-header"` and `data-testid="bridge-scroll"`. The panel keeps the window size in state, `useState(() => ({ w: window.innerWidth, h: window.innerHeight }))`, updated by a `window` `resize` listener in an effect, as `AgentProfilePanel.tsx:148-153` does (`:151-156` as built). The scroll `div` (`:422` in 2a's code; `:445` as built) gains `marginTop: open ? clearanceBelow(indicator, { left: vw.w - Math.min(380, vw.w), right: vw.w, bottom: vw.h }, headerBottom) : 0`. The effect's cleanup is written `return () => window.removeEventListener(...)`, never `return (` followed by a newline. Nothing else changes, and the first JSX `return (` followed by a newline is still `BridgeSection`'s (`:48` in 2a's code, `:49` as built; `App.bf710.test.tsx:62`). The file is also scanned by `convertedAreas.guard.test.ts:14`: the ref and the style add no form tag, no `onClick` on a passive tag and no `role="button"`. 1b's two comment hunks in this file (`:143-148` in `StationActionRow` and `:218-221` in `ApprovalRow` in 2a's code; `:144-149` and `:219-222` as built) are not touched (section 16).
- **`IntentSurface.tsx`.** Remove `<ViewSwitcher />` with its comment (`:1016-1017`) and the Crew pill block (`:1019-1043`). Render `<ShipNav />` in their place. Remove the now-unused `ViewSwitcher` import (`:31`) and `CONVERSATIONS_LAUNCHER_ID` import (`:8`), which moves to `ShipNav.tsx`.
- **`App.tsx`.** Remove the badge wrapper (`:167-172`, the AD-944 comment `:167-169`) and its import (`:28`). Move the AD-944 comment into `ShipNav.tsx`. 2a's three effects (`:100-110`) are unchanged.
- **`WardRoomPanel.tsx:254`** and **`CrewPersonnelConsole.tsx:190`.** `top: 0` becomes `top: TOP_BAND_BOTTOM` in the docked branch only.
- **`CrewRosterPanel.tsx`.** S2b-D10.
- **`AgentProfilePanel.tsx:766-789, 824-849`.** S2b-D11. 2a's Copy link (`:544-557`), link row (`:793-814`) and lifecycle (`:384-392`) are not touched.

### 4.8 What 2b consumes (M0 checks each; fail closed)

| Anchor (as built; read at `312ba405`) | Form |
|---|---|
| 2a 4.1 | `CONVERSATIONS_LAUNCHER_ID = 'hxi-conversations'` exported from `navigation/host.ts:34`; `BRIDGE_SIDE_BY_SIDE_MIN_WIDTH = 800` (`:31`); `installShellHost` (`:138`) installed once in `App.tsx:106-108` |
| 2a 4.2 | `installAddressReaders` and `installRoomUrlSync` installed in `App.tsx:102-104,110`; `replaceState` and `hashchange` only in `navigation/roomUrl.ts` (absence 6) |
| 2a 4.6 | the Crew pill carries that id (`IntentSurface.tsx:1023`, import `:8`; 2b moves it) |
| 2a 4.5 | the room's `closeOnEscape: !roomInMeeting` and `fallbackFocus: () => document.getElementById(CONVERSATIONS_LAUNCHER_ID)` (`AgentProfilePanel.tsx:390-391`); its Copy link control sits first in the title-bar group (`:544-557`; 2b leaves it as it is) |
| 1a 4.1 | `z.launcher` 25, `color.amber`, `color.text`, `font.mono` (`components/ui/tokens.ts:7,12,23,30`) |
| 1a 4.3-4.5 | `Button` (`ui/Button.tsx:66`, 24 px minimum `:80-81`), `IconButton` (`ui/IconButton.tsx:8`), `Disclosure` (`ui/Disclosure.tsx:13`: `expanded`, `onToggle`, `controls`; `aria-controls` set only while expanded, `:18`) |
| 1a 4.2 | the focus-ring CSS (`ui/FocusRingStyle.tsx:5-6`) mounted by `BridgePanel` as `HxiApprovalFocus` (`BridgePanel.tsx:372`), always mounted through `IntentSurface.tsx:1014` |
| Slice 1 | the roster row calls `navigate({ kind: 'crew', agentId })` (`CrewRosterPanel.tsx:206`) |
| Ports | 5191 (2a, `playwright.ad1308s2.config.ts:3`), 5193 (1a and 1b), 5195 (slice 1), 5197 (`ad1207`); 2b uses **5199** |

---

## 5. Implementation sections

### Section 1 (M1): the band

New:
- `navigation/shipDestinations.ts`, `components/shell/topBand.ts`, `components/shell/ShipNav.tsx`;
- tests 6.1 and 6.2.

Changed:
- `ViewSwitcher.tsx` (4.4);
- `IntentSurface.tsx` and `App.tsx` (4.7);
- `work/WorkBoard.tsx:77` (4.2).

### Section 2 (M2): clearance

New:
- `components/ui/indicatorInset.ts`, `components/profile/roomPlacement.ts`;
- tests 6.3, 6.4, 6.5 and 6.8.

Changed:
- `perception/HearingStatus.tsx`, `BridgePanel.tsx`;
- `profile/AgentProfilePanel.tsx` (placement only);
- `wardroom/WardRoomPanel.tsx`, `personnel/CrewPersonnelConsole.tsx`.

### Section 3 (M3): keyboard and chrome

Changed:
- `CrewRosterPanel.tsx` (S2b-D10);
- `profile/AgentProfilePanel.tsx` (S2b-D11).

New: tests 6.6 and 6.7.

### Section 4 (M4): the browser spec

Section 9.

### 5.5 Pin changes

**None** are planned. One conditional, pre-authorized fixture addition:
- **Condition.** At M4, `conversation-viewport.spec.ts` fails a room-geometry or hit-test assertion at a narrow stage, *and* its trace shows the hearing problem panel ("Could not read the hearing state from the vessel."; the spec does not fixture `GET /api/hearing/state`, absence 3).
- **Remedy.** Add the exact fixture `GET /api/hearing/state` → `{ "agents": [], "input": null }` to that spec's fixture table, with the comment `// AD-1308 S2b: keep this spec independent of the hearing block (as AD-1202 1a D14); the room now clears the block when it is shown.` Then rerun.
- **Anything else** is a finding: stop.

**As applied (M4, 2026-12-04).** The condition's first half held. The first `issue1369` run on the M4 tree failed 8 FullApp `oversized-saved` cases, at 390, 768, 1440 and 1920, at the profile-geometry assertion (`:1481`, "profile restores preferred size within viewport"); the rerun that changed only the fixture passed them, which shows that the unanswered hearing read was what failed them. The condition's second half, that the trace shows the hearing problem panel, was not inspected for this record. The condition's words "at a narrow stage" held, since cases failed at 390 and 768 px; they also failed at 1440 and 1920, and a fixture is not applied per stage, so the one fixture serves all four widths. The fixture was added verbatim, with its comment, to the fixture table `viewportFixtures` (+2/-0). With it `issue1369` fails only its known baseline test, the pinned denied-key list (`:387`; #2034 F35a); that test builds its own table, so it still denies `GET /api/hearing/state`, as it did in the first run. F33 (the spec's missing hearing-state fixture) is therefore fixed for the tests that use `viewportFixtures` and not for the baseline test or the MobileShell test (`:472`), which keep their own tables. One Compact 1920 case of the same file also timed out once in that first run (R8, section 24). It did not recur in the two runs on the final code (7.6 s and 7.7 s); the cause of the one timeout was not found.

---

## 6. Vitest tests (named cases)

### 6.1 `navigation/__tests__/shipDestinations.ad1308s2b.test.ts` (6)

1. `the five destinations in order with their labels`.
2. `crew opens the roster through openCrewManifest` (a spy store).
3. `conversations opens Chats; work sets mainViewer to work`.
4. `knowledge opens Ship's Records; settings opens Settings through the settings store`.
5. `isCurrent reflects each surface's own flag, and work only on the work stage`.
6. `no destination calls more than one action`.

### 6.2 `components/shell/__tests__/ShipNav.ad1308s2b.test.tsx` (14)

Set `innerWidth` per case and restore it.

1. `at 1440 a nav landmark named Ship navigation holds five buttons, in order`.
2. `the Conversations button has id hxi-conversations and data-testid crew-collab-pill, and opens Chats`.
3. `the open destination has aria-current=page and the others none`.
4. `at 390 only Conversations and Navigate show; Navigate has aria-expanded=false` (then a round trip through 1440: a list opened at 390 does not come back when the band narrows again).
5. `Navigate expands a list (aria-controls points at it) holding Crew, Work, Knowledge and Settings`.
6. `choosing Crew from the list opens the roster and closes the list`.
7. `Escape in the list closes it and focuses Navigate; the event is defaultPrevented`.
8. `a pointerdown outside the band closes the list`.
9. `off the canvas at 1440 the stage tabs render inside the nav, after the five items, and not fixed`.
10. `off the canvas at 390 the stage tabs render inside the list under View` (choosing WORK there sets the stage and closes the list).
11. `the badge slot renders inside the nav exactly once, and App no longer mounts it` (`vi.mock` `CommercialOverlayBadge` to a marker; `App.tsx` is read with `?raw` and must not name `CommercialOverlayBadge`).
12. `rendered inside IntentSurface, the band stays visible while the intent surface is active` (focus the input).
13. `the Kanban fallback still runs while Navigate is closed`.
14. `the Kanban fallback writes once when the band and a mounted switcher both see the builds go`.

### 6.3 `components/profile/__tests__/roomPlacement.ad1308s2b.test.ts` (10, pure; also `clearanceBelow`)

1. `clearanceBelow is 0 without a rect or without horizontal overlap`.
2. `clearanceBelow is rect.bottom + 8 - top when overlapping, never negative`.
3. `placeRoom at 390 with the block at 44..96 on the right puts the room's top at 104 when pos.y is 0`.
4. `placeRoom keeps pos.y when it is already below the block`.
5. `placeRoom shrinks the height so the room ends at the viewport bottom`.
6. `placeRoom with no indicator equals the pre-2b clamp` for the threadKeyed cases (100,100,420,580), (0,0,900,1000), (80,240,820,760) and (0,0,320,360).
7. `a block on the right does not move a room at the left at 1440`.
8. `width and left are unchanged by the block`.
9. `clearanceBelow is 0 when less than MIN_CLEARED_HEIGHT would remain above span.bottom` (rect 44..96, span 0..150, top 0: `bottom` 224 gives 104; 223 gives 0; no `bottom` gives 104).
10. `placeRoom keeps the pre-2b clamp when the block reaches too close to the viewport bottom` (viewport 1440x1000, size 420x580, pos (1000,100), block x 1052..1432: bottom 992 gives the legacy clamp; 872 gives top 880 and height 120; 873 gives the legacy clamp).

### 6.4 `components/perception/__tests__/HearingStatus.inset.ad1308s2b.test.tsx` (4)

The setup of `HearingStatus.test.tsx`, with `getBoundingClientRect` stubbed on the region.

1. `a rendered block publishes its rect`.
2. `a block that renders nothing publishes null`.
3. `unmount publishes null`.
4. `a block in a bottom corner publishes null, and moving it between a top and a bottom corner clears and restores the rect` (render at `bl` gives null; set `tr` gives the rect; set `br` gives null).

### 6.5 `components/__tests__/BridgePanel.clearance.ad1308s2b.test.tsx` (6)

1. `open with a published block overlapping the right edge: the scroll area's marginTop is block.bottom + 8 - headerBottom` (header rect stubbed).
2. `no block: marginTop is 0`.
3. `closed: marginTop is 0`.
4. `a block that would leave less than MIN_CLEARED_HEIGHT below it leaves marginTop 0` (block bottom `innerHeight - 128 + 1` gives `0px`; `innerHeight - 128` gives `bottom + 8 - headerBottom`).
5. `a window resize re-reads the Bridge's span` (block 8..388; at `innerWidth` 1024 gives `0px`; stub 600 and dispatch `resize` gives `96 + 8 - headerBottom`).
6. `a header resize re-measures its bottom (ResizeObserver)` (a fake `ResizeObserver` observes the header; changing the stubbed header bottom and running its callback moves `marginTop`; unmount disconnects).

### 6.6 `components/__tests__/CrewRosterPanel.keyboard.ad1308s2b.test.tsx` (6)

1. `filter chips are buttons with aria-pressed; ALL is pressed initially`.
2. `Enter on a department chip filters the list and presses that chip`.
3. `crew rows are buttons named by their callsign`; no row holds a div.
4. `Enter on a row opens that crew member's room (activeProfileAgent)`.
5. `a manifest entry without agentId renders a disabled row`.
6. `the roster's close is a button named Close crew roster and closes it`.

### 6.7 `components/profile/__tests__/AgentProfilePanel.chrome.ad1308s2b.test.tsx` (4)

1. `Minimize and Close are buttons named Minimize profile and Close profile, titled Minimize and Close, with data-hxi-focus`.
2. `their inline min width and height are 24px`.
3. `tab buttons carry data-hxi-focus and keep their font size and padding`.
4. `Close still calls closeAgentProfile and Minimize minimizeAgentProfile`.

### 6.8 `components/__tests__/dockedPanels.ad1308s2b.test.tsx` (2)

1. `the docked Ward Room's top is 40px; floating stays 80px`.
2. `the docked Personnel console's top is 40px`.

Total: 6 + 14 + 10 + 4 + 6 + 6 + 4 + 2 = **52**.

---

## 7. What jsdom proves and what only a browser proves

| Property | jsdom | Browser |
|---|---|---|
| Destinations, forms, disclosure keys | yes (6.1, 6.2) | spec 1, 2 |
| No overlap in the top band | no | spec 1 (rects at 390, 768, 1440) |
| The band versus the expanded global chat | presence only (6.2-12) | spec 3 (rects) |
| Clearance arithmetic | yes (6.3, 6.5) | spec 4 with a real, measured block |
| The roster by keyboard | yes (6.6) | spec 2 |
| Target sizes | inline styles (6.7) | spec 1 and 4 measure 24 px |

---

## 8. Hazards

- **#1369's room geometry.** `placeRoom(…, indicator: null)` must equal today's clamp. 6.3-6 and the unchanged threadKeyed pins prove it.
- **The hearing block's own tests** (`HearingStatus.test.tsx:617-678`) must pass unchanged. 2b adds a ref and an effect, not a style.
- **The bottom corners.** With the indicator at `bl` or `br`, the block is not published (S2b-D6). The Bridge and the quarters behave exactly as before 2b, so the block still covers the Bridge's last rows and the lower part of the quarters (composer, resize grip). That is F68.
- **A block taller than the space below it.** Clearing never leaves less than `MIN_CLEARED_HEIGHT`. Past that point the block overlaps as before 2b, which 6.3-10 and 6.5-4 prove. The block has no maximum height, and its rows follow the operator's `hearing.crew_allowlist`.
- **The quarters' stored position.** Resize start writes the placed `top` into `profilePanelPos` (`AgentProfilePanel.tsx:315`), so after a resize while the block is shown, the quarters keep the cleared top when the block goes away. This is session-only, because `profilePanelPos` is not persisted (`useStore.ts:1671,2308`). Accepted. Drag clamps against the placed height (`:299`), and `placeRoom` re-clamps, so the quarters never pass under the block or off-screen.
- **The `tl` corner.** If the Captain moved the indicator to the top left, the block sits at `top: 44, left: 8`, under the band (bottom 36) but over an open Navigate list. The block stays on top (privacy), and the list is still reachable by keyboard. Recorded as R3, report-only in spec 1.
- **Other Escape listeners (2a as built).** The band is outside the room's DOM, so the room's overlay hook (`AgentProfilePanel.tsx:384-392`) never sees an Escape aimed at the band. The three in-room menu listeners run on `document` in the capture phase and call `preventDefault` while their menu is open (`ProfileChatTab.tsx:691,713`, `CallMenu.tsx:79`), and window listeners such as Ship's Records' (`KnowledgeBrowserPanel.tsx:67-73`, no `defaultPrevented` check) close their surface on any Escape. So one Escape in an open Navigate list, while a room menu or Ship's Records is open, also closes that menu or Ship's Records. Nothing typed is lost; S2b-D4 is unchanged, and slice 3's Escape work (2a F25) owns the window listeners.

---

## 9. The browser spec (`ui/e2e/ad1308s2b-band.spec.ts`)

**Config pair.** `ui/playwright.ad1308s2b.config.ts` and `ui/vite.ad1308s2b.config.ts`, cloned from 2a's `ad1308s2` pair (itself cloned from `issue1369`):
- env `PROBOS_AD1308S2B_PORT`, default **5199**;
- `strictPort: true`, `proxy: {}`, `host: '127.0.0.1'`;
- `testMatch: 'ad1308s2b-band.spec.ts'` (2a's `testMatch: 'ad1308s2-host.spec.ts'`, `playwright.ad1308s2.config.ts:11`, does not match it, and it matches no other spec);
- projects `w390`, `w768` and `w1440`;
- `outputDir: './test-results/ad1308s2b'`.

Like every isolated spec, it is also discovered by the default `playwright.config.ts` (no `testMatch`), where `installIssue1369Isolation` refuses its `localhost` base URL (#2034 F56). 2b adds no `testIgnore`.

**Setup.** Copy 2a's built spec (`e2e/ad1308s2-host.spec.ts`): its `assetPaths()` (`:49`), its warm-up `test.beforeAll` with `missingDependencyFiles()` (`:67-110`; #2034 F35c), its `fixtures()` (`:111`) and its `installIssue1369Isolation` call (`:148`), with agents `alpha` and `beta` (crew). `GET /api/hearing/state` is `{ "agents": [], "input": null }` (1a D14, as 2a's spec `:119`) **except in test 4**. After every test, assert `escapedHttp`, `escapedSockets` and `browserErrors` are each `[]`.

1. **`the band, the launcher and the stage tabs never overlap, and every band control is at least 24 px`.**
   - On the canvas, then on the Work stage (via the band).
   - Collect the rects of every button inside `nav[aria-label="Ship navigation"]` and the BRIDGE launcher. No two intersect and each lies inside the viewport. Each of the band's own controls (the destinations, **Navigate** and its list items) and the launcher is at least 24x24. The stage tabs keep `ViewSwitcher`'s raw buttons and styles (4.4: `fontSize: 9`, `padding: '3px 8px'`, no minimum size, `ViewSwitcher.tsx:37-51`); that they reach 24 px is not established, so their sizes are measured and reported, not asserted (F67).
   - At `w1440`, five named items. At `w390` and `w768`, Conversations and Navigate.
   - The band's bottom is at most 40, and the Work Board's first header child starts at or below 40.
   - Report only: with the corner set to `tl` (`window.__store` cannot reach the camera store, so set `localStorage['probos.camera.indicator_corner'] = 'tl'` before load; the store reads the raw string, not JSON), screenshot the open Navigate list.
2. **`keyboard: from the top of the page to a crew room through Crew`.**
   - Focus `body` and press Tab until focus is inside the nav (at most 3 presses).
   - Open Crew: Enter on it at `w1440`; at narrow widths, Enter on Navigate, then Tab to Crew and Enter.
   - Tab into the roster, reach the `Alpha` row and press Enter. The region `Alpha` (Alpha's quarters) is open and the roster is gone (2a's host, S2-D2).
   - Press Escape. Focus is on `#hxi-conversations` (2a's `fallbackFocus`, S2-D7: the roster row that opened the quarters has unmounted).
3. **`the band stays clear of the global chat`.**
   - Click "Ask ProbOS" and type a long line. The nav is visible, and its rect does not intersect the intent surface container's rect (the element holding `input[placeholder="Ask ProbOS..."]`, walked to its fixed ancestor).
4. **`the hearing block covers neither the Bridge's first section nor the room's Close`.**
   - Fixture `GET /api/hearing/state` with two crew entries, shaped as in `HearingStatus.test.tsx`'s fixtures (locate by grep). The block (`[data-testid="hearing-status"]`) is visible.
   - Open the Bridge. The first `#bridge-panel button[aria-expanded]`'s rect does not intersect the block's rect.
   - Close the Bridge and open Alpha's room by the palette. `elementFromPoint` at the centre of `Close profile` resolves inside it.
5. **`the stage tabs live in the band`.**
   - At `w1440`, choose Work. The tab `CANVAS` is inside the nav and has no `position: fixed`.
   - At `w390`, open Navigate: the View group lists CANVAS.
6. **`the docked Ward Room starts below the band`.**
   - `window.__store.setState({ wardRoomDisplayMode: 'docked' })`, then open the Ward Room through the palette (the Ward Room station action), with the channel fixtures of 1a's spec.
   - `[data-testid="wardroom-panel"]` has `top` 40 and does not intersect any nav button.

**As built (2026-12-04).** The spec has the six tests above with these titles, run in 3 projects (18 runs). It differs from the text above in these ways.
- **Config pair.** The pair is 2a's byte for byte except the port variable `PROBOS_AD1308S2B_PORT` (default 5199) and its error text, `testMatch: 'ad1308s2b-band.spec.ts'`, `outputDir: './test-results/ad1308s2b'` and the vite config name in `webServer.command`.
- **Test 4 uses four hearing entries, not two.** The entries are `Alpha`, `Beta`, `Gamma` and `Delta` (`agent_id` the lowercase callsign). This is a recorded deviation from the two entries above: with two, removing the room's clearance (`const minTop = 0;` in `roomPlacement.ts`) survived at 390, because the room's Close lies below a block 44 to 102 px tall. Four entries make the block 44 to 166 px tall at 390, so an unclamped room's Close sits under it. At 768 and 1440 the block (right edge) and the room (left) never overlap horizontally, so the room's clearance cannot be shown there; the Bridge's can. Test 4 also asserts that the room's Close is at least 24x24, not only that it is hit-testable (M4 review round 1, F2: the hazard table says specs 1 and 4 measure 24 px).
- **The Bridge assertion waits for the slide-in.** The panel slides in, so it is measured once its left edge has settled at the viewport width minus `min(380, viewport width)`.
- **The fixture table holds 24 keys.** Eight are 2a's (avatars, the two profiles and their histories, hearing, the recreation game and the crew manifest) and sixteen are added. Each added key was a `deniedHttp` entry of the spec's first run: `GET /api/capability-requests/actionable`, `GET /api/skill-requests?status=pending`, `GET /api/faults?limit=50&offset=0`, `GET /api/wardroom/channels`, `GET /api/wardroom/notifications?agent_id=captain`, `GET /api/wardroom/dms`, `GET /api/wardroom/channels/chan-general/threads?limit=50&sort=recent`, and nine `GET /api/work-items?status=<s>&limit=<n>` keys (`limit=101` for blocked, draft, failed, in_progress, open, review and scheduled; `limit=21` for cancelled and done). `GET /api/hearing/state` answers `{ agents: [], input: null }` except in test 4 and in test 1's report-only step, which answer the four crew entries: a module variable that the fixture reads when the request arrives, set for each test in `beforeEach`. The helper aborts the reads the table does not answer, and the after-hook asserts only the three escape arrays, not that `deniedHttp` is empty (2a's spec is the same); the review's static enumeration found these reads unanswered: `GET /api/config`, `GET /api/system/extensions`, `GET /api/perception/budget`, `GET /api/crew/presence`, `GET /api/voice/health`, `GET /api/lessons/status` and `GET /api/templates`.
- **Readings where this section was silent.** The Work Board's "first header child" is the `CREW WORK BOARD` span. Test 2 presses Tab until focus is inside the nav, at most three presses (the BRIDGE launcher may come first). At narrow widths the Work stage is entered through the Navigate list.
- **Report-only values** are an annotation and a file under the test's output folder, not assertions: the stage tabs' sizes, the room and block rects, and the `tl` step of test 1. In that step the indicator is set to the top left, the hearing state answers the four crew entries and the page reloads; the step asserts only its premises (the band is visible; the hearing block is visible, has a size and lies in the left half of the viewport, so the camera store read `tl`), opens Navigate at the narrow widths, and records the block's rect, the list's rect (the band's at 1440), whether they intersect and a screenshot (`tl-corner-navigate-<project>.png`). The plan's example stored `'"tl"'`, which the store does not decode, so the first build reloaded in the default corner and showed no block (M4 review round 1, F1); the repaired step fails at its premise when the quoted form is stored again, at all three widths.
- **The `tl` measurement (R3, F71).** At 390 and 768 the block (8,44 to 166,166) and the open Navigate list (12,40 to 192,160) intersect, and the screenshot shows the block's rows over the list's items; at 1440 the band (12,12 to 407,36) and the block do not intersect.
- **Stage-tab sizes (F67).** Measured on the Work stage at 1440: CANVAS 53.7x18.0, SYSTEM 53.7x18.0, WORK 41.8x18.0, BILLS 47.8x18.0; in the narrow Navigate list each tab is 170.0x18.0 (the same values on the final code and in the first run on older code). They are below 24 px high, so F67 stands.

Results: the spec passes 18 of 18 (6 tests in 3 projects) and passed 18 of 18 again as the last run, after the mutants. On the final code `ad1308s2` passes 18, `ad1308` 15, `ad1202` 30 and `ad1207` 4, and `issue1369` passes 70 and fails 1, the known baseline test (`:387`, F35a), in each of two runs; `npm run build` exits 0 (2,737 modules; run before the one-file repair, which `vite build` does not read). `tsc -b` covers `src/` only, so the spec and both configs were type-checked on their own: a temporary tsconfig in a clean export, exit 0, and an injected error was reported, so the check discriminates. The 12 browser mutants are in section 14. The logs of the runs on the final code (the browser configs, the Vitest campaign, the integration runs, the full UI suite and the build) are indexed in #1363 comment 7422343195; the spec's runs before its repair and the standalone type check are not (the comment says so, and the type check has no retained log).

Screenshots of tests 1 and 4 go under `test-results/ad1308s2b/`. They are not committed.

---

## 10. Proof that nothing else moved

**On screen:**
1. The Crew pill is now the band: Crew, Conversations, Work, Knowledge, Settings, folded below 900 px.
2. Off the canvas, the stage tabs sit in the band.
3. The band stays during global chat.
4. The Bridge's content starts below the hearing block, and the room moves down only when the block would cover it (a block in a top corner; a bottom-corner block is unchanged, F68).
5. The docked Ward Room and Personnel start 40 px lower.
6. The roster's rows and filters, and the room's Close, Minimize and tabs, take the keyboard and the amber ring.

**Unchanged, and shown by:**
- the hearing block's placement (`HearingStatus.test.tsx` unchanged);
- the room's #1369 geometry (threadKeyed pins unchanged; 6.3-6);
- `ViewSwitcher`'s default (`ComponentRendering`, `bf604` unchanged);
- the Work Board clearance (`WorkBoard.bf604:42`);
- the isolated specs `ad1308s2`, `ad1308`, `ad1202`, `issue1369` and `ad1207`, run in M4.

---

## 11. What does not change (do not build)

- `stations.tsx` (the Bridge keeps every station action), `paletteCommands.ts`, `deepLinkView.ts`, `entryRoute.ts`, `BridgeNotifications.tsx`, 2a's host and URL modules.
- 2a's other files: `components/ui/clipboard.ts`, `navigation/destinations.ts`, `ProfileChatTab.tsx`, `CallMenu.tsx`, `CrewAvatarPopout.tsx`, `CrewAvatarEditor.tsx`, `NewChatModal.tsx`, `ProfileWorkTab.tsx`, `ProfileInfoTab.tsx`, `e2e/ad1308s2-host.spec.ts` and its config pair (`git diff --name-status 1dda87fb 8f306eff -- ui`). 2b edits only `App.tsx`, `IntentSurface.tsx` and `AgentProfilePanel.tsx` among them, in the parts 2a section 11 leaves to 2b (the top band, the pill, `ViewSwitcher`, the badge slot, the room's other controls) and the room's placement clamp, which 2a did not touch.
- Of AD-1202 slice 1b's `ui/` paths (`git diff --name-only 4089fb44 bdf03fbe -- ui`), only `BridgePanel.tsx` is edited, outside 1b's hunks (4.7, section 16).
- `HearingStatus`'s placement, z, corner logic and Mute button (1a F13's Mute part stays with a later AD-1202 slice, never disabled). `CameraLiveIndicator`.
- The Lessons UI and its dialog (AD-1202 Dialog slice).
- Settings as a full view (AD-1312). The room's size key `hxi_profile_panel_size` and its #1369 clamp without a block.
- `CompactApp`, `MobileShell`, `ThreadSidebar`: they do not render `IntentSurface`'s band. Slice 3 decides their navigation.
- No store field, persisted key, dependency, CSS file or backend call.

---

## 12. Data honesty

The band lists places, not activity. It shows no counts and no presence, and "current" is shown only for a surface that is actually open. The clearance rules move content only by measured geometry. They never hide the privacy indicator.

---

## 13. Milestones

Commands and boundaries as 2a section 13: the build worktree only; never `D:\ProbOS\ui`, `--outDir` or `playwright.config.ts`; `npm ci` and Playwright only when the orchestrator says the host is free.

| M | Files | Focused gate | Exit | Budget |
|---|---|---|---|---|
| **M0** drift | none | the checks below | all hold | 15 calls |
| **M1** band | section 1 | `npx vitest run src/navigation src/components/shell src/__tests__/ComponentRendering.test.tsx src/__tests__/ViewSwitcher.bf604.test.tsx src/__tests__/WorkBoard src/__tests__/IntentSurface. src/__tests__/CommercialOverlayBadge.test.tsx src/__tests__/App.bf710.test.tsx src/__tests__/Artifact.ad1074c.test.tsx src/components/bridge src/components/approvals src/__tests__/AgentProfilePanel.threadKeyed.test.tsx src/__tests__/BuildQueueApprove.bf937.test.tsx src/__tests__/BuildReview.bf978.test.tsx src/components/profile/__tests__/ProfileChatTab.ad1291.e2e.test.tsx` (every test that renders `IntentSurface`, 22 files at `312ba405`, among them 2a's `hostPaths.ad1308s2.test.tsx` and 1a's `BridgeShell.ad1202.test.tsx`) and `npx tsc -b` | green, 0 pin edits | 120 calls |
| **M2** clearance | section 2 | `npx vitest run src/components/ui src/components/perception src/components/profile src/__tests__/AgentProfilePanel src/components/__tests__ src/components/approvals src/components/bridge src/components/wardroom src/components/personnel src/__tests__/WardRoomPanel.test.tsx` and `npx tsc -b` | green, 0 pin edits | 120 calls |
| **M3** keyboard, chrome | section 3 | `npx vitest run src/components/__tests__ src/__tests__/CrewRoster src/components/profile src/__tests__/AgentProfilePanel src/navigation` and `npx tsc -b` | green, 0 pin edits | 80 calls |
| **M4** browser | section 4 | `npx playwright test -c playwright.ad1308s2b.config.ts`; then `-c playwright.ad1308s2.config.ts`, `-c playwright.ad1308.config.ts`, `-c playwright.issue1369.config.ts` (5.5 rule), `-c playwright.ad1202.config.ts`, `-c playwright.ad1207.config.ts`; then `npm run build` in the build worktree | all green, except the issue-1369 baseline test's known failure at `conversation-viewport.spec.ts:387` (#2034 F35a, as 2a's M4), which must be its only failure and fail at `:387`; escapes and errors empty | 130 calls |
| **M5** audit, mutations, trackers | `PROGRESS.md`, `DECISIONS.md`, the ledger via `scripts/gen_ad_ledger.py` then `--check` | section 14; section 15 | every mutant killed or explained | 80 calls |

**As built (2026-12-04).** M1 is `ffc6f437` (9 paths: `ShipNav.tsx`, `shipDestinations.ts`, `topBand.ts`, `ViewSwitcher.tsx`, `IntentSurface.tsx`, `App.tsx`, `WorkBoard.tsx` and the tests 6.1 and 6.2). M2 is `fcde26e5` (11 paths: `indicatorInset.ts`, `roomPlacement.ts`, `HearingStatus.tsx`, `BridgePanel.tsx`, `AgentProfilePanel.tsx` (placement only), `WardRoomPanel.tsx`, `CrewPersonnelConsole.tsx` and the tests 6.3, 6.4, 6.5 and 6.8). M3 is `7115b98e` (4 paths: `CrewRosterPanel.tsx`, `AgentProfilePanel.tsx` (chrome only) and the tests 6.6 and 6.7). M4 is `276771b4` (the spec, the two configs and the two-line fixture in `conversation-viewport.spec.ts`). The slice edits 23 `ui/` paths after M3 (`git diff --name-only 8f306eff HEAD -- ui`; `AgentProfilePanel.tsx` is touched by M2 and M3) and 27 with M4. Of slice 1b's 22 `ui/` paths (`git diff --name-only 4089fb44 bdf03fbe -- ui`) only `BridgePanel.tsx` is edited. `git diff --name-only 312ba405 8f306eff -- ui` is empty: 2a merged as reviewed. Each milestone was built in a scratch tree stacked on the previous candidate and reviewed once or more before it was committed (rounds: M1 3, M2 2, M3 3, M4 2). The M1 to M3 gates were run on the integrated tree; their figures are in the milestones' commit messages (M1: 30 files / 447 tests and 19 / 189; M2: 113 / 1509 and 11 / 112; M3: 88 / 1045, 19 / 189 and the two other consumers of the panels, 2 / 57; `tsc -b` clean each time) and their logs are indexed in #1363 comment 7422343195.

**M0 checks.**
1. 2a is in the tree: `git merge-base --is-ancestor 8f306eff HEAD` succeeds, and `ui/src/navigation/host.ts` exports `CONVERSATIONS_LAUNCHER_ID`. If either fails, stop: 2b does not start before 2a merges. This contract was re-verified at `312ba405`, 2a's final reviewed tree; confirm `git diff --stat 312ba405 8f306eff -- ui` is empty (2a merged as reviewed).
2. Run `git diff --stat 8f306eff HEAD --` over this slice's files and what they consume: `IntentSurface.tsx`, `App.tsx`, `ViewSwitcher.tsx`, `BridgePanel.tsx`, `HearingStatus.tsx`, `AgentProfilePanel.tsx`, `CrewRosterPanel.tsx`, `WardRoomPanel.tsx`, `CrewPersonnelConsole.tsx`, `WorkBoard.tsx`, `navigation/host.ts`, `navigation/roomUrl.ts`, `components/ui/{Button,IconButton,Disclosure,tokens}.ts*`, `e2e/conversation-viewport.spec.ts`, `e2e/ad1308s2-host.spec.ts`, `package*.json`. Only line shifts are allowed.
3. Grep the rows of 4.8.
4. Grep the tests for the BridgePanel scroll container's style (`overflowY: 'auto', overflowX: 'hidden'`) and for the docked `top`. Any assertion on them is a finding: stop.
5. Re-anchor every line number in sections 1 and 4.7 by grep. Re-run the absences of section 25 (1 to 12).

**Stop rule.** Stop on a failed check 1, an interface that differs, a content change beyond line shifts, or any check-4 hit.

**Staging.** As 2a: explicit paths; `git add -p` for the trackers; check `--cached --stat`; never `prompts/_hxi_*`, `prompts/_TEMPLATE.md` or `config/system.yaml`.

---

## 14. Mutation table (the M4 tree; campaign of record, base tree and file sha256 recorded)

| # | File | Mutant | Must fail |
|---|---|---|---|
| 1 | `ShipNav.tsx` | the Conversations item loses its id | 6.2-2, 2a 6.5-1 (`hostPaths.ad1308s2.test.tsx:249`, which renders `IntentSurface`), spec 2, 2a spec 1 (`ad1308s2-host.spec.ts:224`) |
| 2 | `ShipNav.tsx` | the wide threshold at 0 (always wide) | 6.2-4, spec 1 (`w390` overlap) |
| 3 | `ShipNav.tsx` | Escape closes the list without `preventDefault` | 6.2-7 |
| 4 | `IntentSurface.tsx` | the `!active` gate restored around `<ShipNav />` | 6.2-12, spec 3 |
| 5 | `ShipNav.tsx` | `ViewSwitcher` rendered with the default placement | 6.2-9, spec 1, spec 5 |
| 6 | `shipDestinations.ts` | `isCurrent` for work ignores the stage | 6.1-5, 6.2-3 |
| 7 | `indicatorInset.ts` | `clearanceBelow` ignores the horizontal span | 6.3-1, 6.3-7 |
| 8 | `roomPlacement.ts` | the clearance applied without overlap | 6.3-7 |
| 9 | `roomPlacement.ts` | the height not shrunk | 6.3-5 |
| 10 | `HearingStatus.tsx` | never publishes `null` on unmount | 6.4-3 |
| 11 | `BridgePanel.tsx` | `marginTop` applied while closed | 6.5-3 |
| 12 | `CrewRosterPanel.tsx` | rows back to `div` | 6.6-3, 6.6-4, spec 2 |
| 13 | `CrewRosterPanel.tsx` | chips without `aria-pressed` | 6.6-1 |
| 14 | `AgentProfilePanel.tsx` | Close without `title="Close"` | 6.7-1, `AgentProfilePanel.threadKeyed.test.tsx:203` |
| 15 | `WardRoomPanel.tsx` | docked `top` back to 0 | 6.8-1, spec 6 |
| 16 | `App.tsx` | the badge wrapper left in place as well | 6.2-11 (its `?raw` assertion that `App.tsx` names no `CommercialOverlayBadge`) |
| 17 | `HearingStatus.tsx` | publishes the rect in every corner | 6.4-4 |
| 18 | `indicatorInset.ts` | the `MIN_CLEARED_HEIGHT` floor removed | 6.3-9, 6.3-10, 6.5-4 |
| 19 | `roomPlacement.ts` | `bottom: viewport.h` not passed | 6.3-10 |
| 20 | `BridgePanel.tsx` | the window size read once, no `resize` listener | 6.5-5 |
| 21 | `ViewSwitcher.tsx` | the fallback writes without re-reading the live store | 6.2-14 |
| 22 | `BridgePanel.tsx` | the header observer never observes | 6.5-6 |

Rows 1 to 22 are the plan. The build added the six rows below (campaign ids `r15b`, `r23` to `r27`); the campaign ran 28 rows. One cell of the plan table was corrected after the campaign: as drafted, row 8 named 6.3-6 as well as 6.3-7. The mutant widens the span that `placeRoom` passes to `clearanceBelow` to infinity; 6.3-6 publishes no block, and `clearanceBelow` returns 0 for a null rect whatever the span is, so 6.3-6 cannot fail for it. The campaign's run failed 6.3-7 only, and the cell now names that.

| # | File | Mutant | Must fail |
|---|---|---|---|
| 15b | `CrewPersonnelConsole.tsx` | docked `top` back to 0 | 6.8-2 |
| 23 | `CrewRosterPanel.tsx` | a row without an agent id is not disabled | 6.6-5 |
| 24 | `CrewRosterPanel.tsx` | the roster's close loses its name | 6.6-6 |
| 25 | `AgentProfilePanel.tsx` | Minimize without `title="Minimize"` | 6.7-1 |
| 26 | `AgentProfilePanel.tsx` | the quarters' tabs back to raw buttons | 6.7-3 |
| 27 | `AgentProfilePanel.tsx` | Close calls minimize | 6.7-4 |

**Campaign of record (2026-12-04).** Run on the slice's final product code in clean exports: the 28 Vitest rows on an export of tree `c0a8204f772e9822ce72bf7440b876b2ff6a021b` (M3's, `7115b98e`; the campaign's row files name their base by the id M3 had before its commit message was amended, and the tree is the same) and the browser rows on the M4 Builder's tree, which is that tree plus the four M4 paths (M4 changes nothing under `ui/src/`, so both runs read the same product code). Every Vitest row is one mutant made of one or more exact-string edits (31 edits in the 28 rows; `r12`, `r16` and `r26` have two) applied to the export, run once with `npx vitest run --maxWorkers=2 --cache=false` over the 19 files of this slice's tests and their neighbours (206 tests; the unmutated baseline passed all of them), and restored and hash-verified afterwards (0 restore failures). The rows are the 22 of the plan table and the six added below it (`15b`, `23` to `27`); all 28 were killed, and the table lists every case that failed. The campaign, with the separate run of 2a's spec 1 against row 1's mutant (below), matched every cell of the plan but one: row 8, whose cell is corrected above. Row 14's plan cell cites the threadKeyed case by its Close lookup (`AgentProfilePanel.threadKeyed.test.tsx:203`) and the table by the case's first line (`:183`); it is the same case.

The 12 browser mutants are the M4 Builder's, run on the repaired spec: each applied to its tree, run with `playwright.ad1308s2b.config.ts` (3 projects, 18 tests, `--workers=1`) through the capped runner, and restored and hash-checked by the Builder (`git hash-object` against the committed blob; every restore matched). The orchestrator checked each of the 13 edits against the committed blobs: each `old` text occurs once, at the line the second table gives. Six mutants are the browser killers the plan names for contract rows 1, 2, 4, 5, 12 and 15; the other six are further mutants of product files. Three results are narrower than a wider reading of the plan: `x01` (row 5) fails specs 1 and 5 at 1440 only, the one project at or above the band's 900 px threshold, where `ShipNav.tsx:123` renders; `x06` (row 2) fails at 390 and 768 only, because the band is wide at 1440 already; and `x04` fails at 390 only, because at 768 and 1440 the room (100 to 520 px from the left) does not meet the hearing block (602 to 760 and 1274 to 1432 px), so its clearance is zero whatever the code says. Row 1's plan cell also names 2a's spec 1 (`ad1308s2-host.spec.ts:224`), which the browser campaign did not run. The orchestrator ran it afterwards, with row 1's edit (`y2`) applied to the M4 Builder's tree, through 2a's `playwright.ad1308s2.config.ts` (3 projects, 18 tests, `--workers=1`, the capped runner, Node 22.23.5): 3 failed and 15 passed. The first test of 2a's spec (`:208`) fails in each of the three projects at `:224` (`expect(#hxi-conversations).toBeFocused()` finds no element) and the other five tests pass in each project, so that cell holds; the file was restored afterwards and its blob hash matched the committed one. The row logs, that run's log, the campaign files, the scripts and their SHA-256 are indexed in #1363 comment 7422343195; none of them is in the repository.

**The 28 Vitest rows.** The killers are every case that failed in the row's run; a dash in the last column: the row's plan names no browser spec and none was run.

| # | Mutant | Vitest killers | Browser killers |
|---|---|---|---|
| 1 | `ShipNav.tsx`: the Conversations item loses its id | 6.2-2, 6.2-12, 2a 6.5-1 | `y2`: spec 2 at 390, 768 and 1440 |
| 2 | `ShipNav.tsx`: the wide threshold at 0 (always wide) | 6.2-4, 6.2-5, 6.2-6, 6.2-7, 6.2-8, 6.2-10, 6.2-12, 6.2-13 | `x06`: specs 1, 2 and 5 at 390 and 768 |
| 3 | `ShipNav.tsx`: Escape closes the list without preventDefault | 6.2-7 | - |
| 4 | `IntentSurface.tsx`: the !active gate restored on the band | 6.2-12 | `x02`: specs 3 and 6 at 390, 768 and 1440 |
| 5 | `ShipNav.tsx`: ViewSwitcher rendered with the default placement | 6.2-9 | `x01`: specs 1 and 5 at 1440 |
| 6 | `shipDestinations.ts`: isCurrent for work ignores the stage | 6.1-5, 6.2-3 | - |
| 7 | `indicatorInset.ts`: clearanceBelow ignores the horizontal span | 6.3-1, 6.3-7, 6.5-5 | - |
| 8 | `roomPlacement.ts`: the clearance applied without overlap (the span is infinite) | 6.3-7 | - |
| 9 | `roomPlacement.ts`: the height not shrunk | 6.3-5, 6.3-10 | - |
| 10 | `HearingStatus.tsx`: never publishes null on unmount | 6.4-3 | - |
| 11 | `BridgePanel.tsx`: marginTop applied while closed | 6.5-3 | - |
| 12 | `CrewRosterPanel.tsx`: crew rows back to div | 6.6-2, 6.6-3, 6.6-4, 6.6-5 | `x07`: spec 2 at 390, 768 and 1440 |
| 13 | `CrewRosterPanel.tsx`: chips without aria-pressed | 6.6-1, 6.6-2 | - |
| 14 | `AgentProfilePanel.tsx`: Close without title="Close" | 6.7-1, AgentProfilePanel.threadKeyed.test.tsx:183 | - |
| 15 | `WardRoomPanel.tsx`: docked Ward Room top back to 0 | 6.8-1 | `x05`: spec 6 at 390, 768 and 1440 |
| 15b | `CrewPersonnelConsole.tsx`: docked Personnel console top back to 0 (not in the contract's table) | 6.8-2 | - |
| 16 | `App.tsx`: the badge wrapper left in place in App as well | 6.2-11 | - |
| 17 | `HearingStatus.tsx`: publishes the rect in every corner | 6.4-4 | - |
| 18 | `indicatorInset.ts`: the MIN_CLEARED_HEIGHT floor removed | 6.3-9, 6.3-10, 6.5-4 | - |
| 19 | `roomPlacement.ts`: bottom: viewport.h not passed | 6.3-10 | - |
| 20 | `BridgePanel.tsx`: the window size read once, no resize update | 6.5-5 | - |
| 21 | `ViewSwitcher.tsx`: the fallback writes unguarded (the pre-repair form) | 6.2-14 | - |
| 22 | `BridgePanel.tsx`: the header observer never observes | 6.5-6 | - |
| 23 | `CrewRosterPanel.tsx`: a row without an agent id is not disabled | 6.6-5 | - |
| 24 | `CrewRosterPanel.tsx`: the roster close loses its name | 6.6-6 | - |
| 25 | `AgentProfilePanel.tsx`: Minimize without title="Minimize" | 6.7-1 | - |
| 26 | `AgentProfilePanel.tsx`: the quarters' tabs back to raw buttons | 6.7-3 | - |
| 27 | `AgentProfilePanel.tsx`: Close calls minimizeAgentProfile | 6.7-4, AgentProfilePanel.threadKeyed.test.tsx:183 | - |

Vitest rows: 28; killed: 28; restore failures: 0; total row time: 796 s; peak memory of a row: 774 MB; the unmutated baseline of the same command: exit 0, 206 passed (206).

**The 12 browser mutants** (the M4 Builder's, on the repaired spec; `Row` is the contract row whose plan names the browser killer, a dash: a further mutant of a product file).

| Mutant | Row | File and line | Edit | Fails |
|---|---|---|---|---|
| `x01` | 5 | `shell/ShipNav.tsx:123` | ViewSwitcher rendered with the default placement | specs 1 and 5 at 1440 |
| `x02` | 4 | `IntentSurface.tsx:1016` | the !active gate restored around the band | specs 3 and 6 at 390, 768 and 1440 |
| `x03` | - | `BridgePanel.tsx:449` | the Bridge's scroll area never clears the block (marginTop 0) | spec 4 at 390, 768 and 1440 |
| `x04` | - | `profile/roomPlacement.ts:17` | the room's minimum top is 0 (no clearance) | spec 4 at 390 |
| `x05` | 15 | `wardroom/WardRoomPanel.tsx:256` | the docked Ward Room's top back to 0 | spec 6 at 390, 768 and 1440 |
| `x06` | 2 | `shell/ShipNav.tsx:17` | the wide threshold at 0 (always wide) | specs 1, 2 and 5 at 390 and 768 |
| `x07` | 12 | `CrewRosterPanel.tsx:256` | crew rows back to div (two edits, applied together) | spec 2 at 390, 768 and 1440 |
| `x08` | - | `work/WorkBoard.tsx:78` | the Work Board's tab bar clearance at 0 | spec 1 at 390, 768 and 1440 |
| `x09` | - | `perception/HearingStatus.tsx:170` | the hearing block never publishes its rect | spec 4 at 390, 768 and 1440 |
| `y1` | - | `ui/Button.tsx:80` | Button's minimum width and height at 0 | specs 1 and 4 at 390, 768 and 1440 |
| `y2` | 1 | `shell/ShipNav.tsx:84` | the Conversations item loses its id | spec 2 at 390, 768 and 1440 |
| `y3` | - | `shell/ShipNav.tsx:131` | Navigate loses aria-controls | specs 1 and 5 at 390 and 768 |

Browser rows: 12 mutants (13 edits; `x07` is two edits applied together); killed: 12. Each `old` text occurs once in the committed blob, at the line given.

**The mutated files**, at `7115b98e` (the git blob id and the SHA-256 of the committed content, `git cat-file blob 7115b98e:<path>`).

| File | git blob | sha256 |
|---|---|---|
| `ui/src/App.tsx` | `2783603482703418b2434c0f751b450bb121901d` | `cb01abc4c7d8070590dc4392631cede6be5c9fbe9335b2bb70a0b396f481a3c6` |
| `ui/src/components/BridgePanel.tsx` | `85fe09950e9276d6364522baf503eb5927b433e3` | `4b0c06d67b6d51658e451a0cb1fbf1ac27838a2b0b1980f4138e15535f1ae786` |
| `ui/src/components/CrewRosterPanel.tsx` | `a1c171f5731ed4bf54db2d5a8d657c8a3e010da0` | `f6b81fbae055604a9ce84fe23bf975e5c94f8674a26f6e86e5d45c0c828ba3b6` |
| `ui/src/components/IntentSurface.tsx` | `ef4e9d07337c17cc4863c449312db88fb8ba9c24` | `a39ee84900d8a98e2fa30aeb3b7b7a0a4c36f4fb95b1079117134dae1c24c86b` |
| `ui/src/components/ViewSwitcher.tsx` | `c4a22aee2eeccdd92c5fb50d1c1fd9413dd6ed0f` | `97d782354cee1c22bcc53be068e9df89fb0e725b30c761d2029cd1e7210dbfd1` |
| `ui/src/components/perception/HearingStatus.tsx` | `1030bca2e0b7e0df17631fd3227b08c31b413126` | `a966bec6c7a1f3db14efde98c7593daed1d7f3ffbace9b2e6846a7f60c624ddb` |
| `ui/src/components/personnel/CrewPersonnelConsole.tsx` | `54f3337ca7becc00989074898491d2308cbf181f` | `8b6f817302924fb1f0e63c516d64e83ca8a199f6c06fc7b36fa71fd57ca3b785` |
| `ui/src/components/profile/AgentProfilePanel.tsx` | `92c9a193947f726b54042590c5008fffa6505b49` | `c4f283437de2ebcd99225d728a55537a816d1d7dd0957da184eeee65e7aa7906` |
| `ui/src/components/profile/roomPlacement.ts` | `802af52c26953f083991c12df0d0851d10254e94` | `72fae2d5d7649f408b4bc55f0fda527dbe50cae10dce8a1ed2f87a3246d95c19` |
| `ui/src/components/shell/ShipNav.tsx` | `2644731350ee43f572f9bb960b61bd94c1588ecb` | `1246ec7259332412d3482321731731dbbd8152e9d6869964698ec700d66aa780` |
| `ui/src/components/ui/Button.tsx` | `580243d04e9afc966b8cef378e44a3389b821c86` | `d3401c0b2be111f0d205515c0cf0bb43e84b982dc3cdc3ea264af70e1289437f` |
| `ui/src/components/ui/indicatorInset.ts` | `ff5a21145ee776e51a30be9b37a4f1902b24d731` | `64d8626d5e8b3aed572bf441d841420544cf9851de75366bfebe616e27c250d9` |
| `ui/src/components/wardroom/WardRoomPanel.tsx` | `d361de5ff0d8251f872b7c820afe5ce35cf0fac0` | `6dbd0ff5384236c23f8e37af1194d0f8c0065b40eecd71d02637324d181d73bd` |
| `ui/src/components/work/WorkBoard.tsx` | `a580aa8b447ff2119c35f5bf1dc41f27f4dd8ef4` | `0dca45f37519859fcac45799fb8637d8604210b9d01d547beca3827af5b89c99` |
| `ui/src/navigation/shipDestinations.ts` | `9906ddf0fb0b91eee763a137e9a498056f981e40` | `2e8581a36c69ad231b80af83784b342652461109f88ce880771eaf6478ad33ae` |

---

## 15. Section audit

| Section | Milestone | Proven by |
|---|---|---|
| 1 band | M1 | 6.1 (6 cases), 6.2 (14), browser specs 1, 3 and 5; mutation rows 1 to 6, 16, 21 |
| 2 clearance | M2 | 6.3 (10), 6.4 (4), 6.5 (6), 6.8 (2), browser specs 4 and 6; mutation rows 7 to 11, 15, 15b, 17 to 20, 22 |
| 3 keyboard and chrome | M3 | 6.6 (6), 6.7 (4), browser spec 2; mutation rows 12 to 14, 23 to 27 |
| 4 browser | M4 | `ad1308s2b-band.spec.ts` (6 tests, 18 runs: specs 1 to 6); the five other browser configs on the final code (`ad1308s2` 18, `ad1308` 15, `ad1202` 30, `ad1207` 4; `issue1369` 70 passed and 1 failed, its known baseline test at `:387`); 12 browser mutants, all killed (section 14) |

---

## 16. Dependencies

- **2a** has merged (`8f306eff`, PR #2052): the id, the host, the room's focus fallback and its Copy link position.
- **AD-1202 slice 1b** has merged (`bdf03fbe`, #2041). It changed `BridgePanel.tsx`, comments only (`git diff --stat 4089fb44 bdf03fbe -- ui/src/components/BridgePanel.tsx`: two comment hunks, `:143-148` and `:218-221`), so the earlier claim that 1b does not own the file was wrong. 1b section 16 says 2a and 2b edit none of 1b's files; that line governs order and parallel work, and its purpose (no conflict with 1b's station bodies and cards) holds: 1b merged first, and 2b's Bridge edit is the header's `ref` and the scroll container's `marginTop` (`BridgePanel.tsx:374,422`), disjoint from 1b's hunks, with no new control for `convertedAreas.guard.test.ts` to flag. Spec 4 measures the Bridge as 1b left it.
- **Can 2a and 2b run in parallel?** No. Both edit `IntentSurface.tsx` and `AgentProfilePanel.tsx`, and 2b moves 2a's id.
- **The gate, the PR and the merge** follow `.github/agents/orchestrator.agent.md` (**Gate, Batch and Push**, **Selected gate**, **Nightly merge freeze**).

---

## 17. Tracking

The text of this section is the plan. The entries as built are in `PROGRESS.md` and `DECISIONS.md`; the decisions entry is its own entry (the plan said to append to 2a's entry).

**`PROGRESS.md`:**

```markdown
**AD-1308 slice 2b (2026-MM-DD), #1363 -- the navigation band; UI only.**
- **Band.** Crew, Conversations, Work, Knowledge, Settings at the top left (Conversations + Navigate below 900 px); stage tabs and the badge slot inside it; visible during global chat; the Bridge stays the attention place at the top right.
- **Clear of the hearing block.** The Bridge's content and a crew member's quarters start below the measured block (top corners; a bottom-corner block is unchanged, F68); the block itself does not move.
- **Keyboard.** The roster's rows and filters are buttons; the Close, Minimize and tabs of the quarters use the shared controls (24 px).
- **Not claimed.** Screen readers and touch were not tested; Settings over the band (AD-1312), the Lessons controls (AD-1202) and the compact/mobile shells (slice 3) are unchanged.
```

**`DECISIONS.md`:** append to 2a's "AD-1308 slice 2" entry:

```markdown
- *2b.* The band is disclosure navigation, not a menu; one row under 40 px; Conversations always visible. The privacy indicator never moves: its neighbours clear its measured rect. #1369's room geometry is unchanged when no indicator shows. The labels map to the Captain's rooms (S2b-D13): Crew leads to each crew member's quarters, Knowledge is Ship's Records, the BRIDGE launcher is the Bridge; the Ready Room, department spaces and the Holodeck are candidate destinations (F66).
```

**Ledger:** regenerate it, then run `--check`. **`roadmap.md`:** nothing.

---

## 18. Acceptance criteria

0. M0 passes.
1. Each milestone's Vitest list is green, and `npx tsc -b` is clean.
2. No existing assertion changes. The 5.5 fixture is added only under its condition.
3. `npx playwright test -c playwright.ad1308s2b.config.ts` passes in all projects, with escapes and browser errors empty. The five other isolated configs of M4 pass, except the issue-1369 baseline test's known failure at `conversation-viewport.spec.ts:387` (#2034 F35a), which must be its only failure and fail at `:387`.
4. At 390, 768 and 1440, no two top-band controls overlap, each of the band's own controls and the launcher is at least 24x24 (the stage tabs are reported, F67), and the band's bottom is at most 40 (spec 1).
5. A keyboard user reaches a crew member's quarters from the band through Crew, and Escape returns focus to Conversations (spec 2).
6. The band is visible and clear of the expanded global chat (spec 3).
7. With the hearing block shown in its default top-right corner, the Bridge's first section control and the Close of the quarters are not under it (spec 4).
8. `HearingStatus.test.tsx`, the threadKeyed geometry pins and `WorkBoard.bf604.test.tsx` pass unchanged.
9. `npm run build` writes only the build worktree's `ui/dist`.
10. Every mutant in section 14 fails a named test, or its survival is explained.
11. `scripts/gen_ad_ledger.py --check` passes.
12. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

---

## 19. Review brief (paste to the Diff Reviewer)

> **Change.** AD-1308 slice 2b, UI only.
> - The navigation band (`components/shell/ShipNav.tsx`, `navigation/shipDestinations.ts`), replacing the Crew pill and the fixed stage switcher.
> - The hearing block's measured rect (`components/ui/indicatorInset.ts`), used by the Bridge's scroll area and the room's placement (`profile/roomPlacement.ts`).
> - Docked panels below the band.
> - The roster and the room's chrome on 1a's primitives.
>
> Contract `prompts/ad-1308-s2b-the-navigation-band.md`.
>
> **Properties.**
> 1. The band is a `nav` of buttons: five at 900 px and above, Conversations and Navigate below. Conversations keeps `id="hxi-conversations"` and `data-testid="crew-collab-pill"`.
> 2. Each destination calls exactly one existing initializer.
> 3. The band is visible during global chat.
> 4. No top-band controls overlap, each is at least 24 px, and the band's bottom is at most 40.
> 5. The hearing block's placement, z and styles are unchanged. Its neighbours move by its measured rect only. Only a top-corner block is published; no consumer clears a block that would leave less than 120 px.
> 6. With no block, the room's placement equals the old clamp.
> 7. Roster rows and chips are buttons. Close and Minimize keep their titles and names.
> 8. No store field, persisted key, dependency, CSS file or backend call.
> 9. The browser config cannot reach a backend (port 5199, `proxy: {}`, escapes empty).
>
> **Consumers.**
> - `IntentSurface` and `App` (mount points).
> - `WorkBoard` (40 px clearance).
> - `conversation-viewport.spec.ts` and `crew-session-live-refresh.spec.ts`, which click `crew-collab-pill`; `ad1202-bridge-shell.spec.ts:268`, whose Tab walk starts from it.
> - 2a's consumers of `#hxi-conversations`: the room's `fallbackFocus` (`AgentProfilePanel.tsx:391`), `hostPaths.ad1308s2.test.tsx:249` and `ad1308s2-host.spec.ts:224`; and 2a's host, which must see the band's opens as ordinary flag changes.
> - `HearingStatus.test.tsx`, the threadKeyed geometry pins, `ComponentRendering.test.tsx` and `CrewRosterPanel.presence.test.tsx`.
> - The guards `singleEntry.guard.ad1308.test.ts` (no new file names `openAgentProfile` or `openGroupChatThread`) and `convertedAreas.guard.test.ts` (scans `BridgePanel.tsx`).
>
> **Live probes.** None.

---

## 20. The Captain's live check (after he rebuilds `ui/dist`; no restart; about four minutes)

1. Hard-refresh (Ctrl+F5).
2. The top left now reads **Crew · Conversations · Work · Knowledge · Settings**. Click **Crew**, **Conversations**, **Knowledge** and **Settings** in turn: each opens its place and closes the previous one (slice 2a; close Settings with its own control). **Work** shows the Work Board, with CANVAS and the other view tabs beside the names, nothing on top of anything; it changes the view and leaves an open list or panel where it is (slice 2a).
3. Click **Ask ProbOS** and start typing. The names stay at the top left.
4. Press Tab from a fresh page: the ring reaches the names within three presses. Press Enter on **Crew**, then Tab down to a crew member and press Enter: their quarters open.
5. With hearing on and the indicator in its default top-right corner, open the Bridge: its first section starts below the hearing block, and the block is unchanged. Open a crew member's quarters: their ✕ is clear of the block.
6. Make the window narrow (under 900 px wide). The names fold into **Conversations** and **Navigate**. Open **Navigate** and choose **Knowledge**.

---

## 21. PR text rules

Subject without `AD-`/`BF-` and without close, fix or resolve, for example: `HXI navigation band and a clear top band (slice 2b)`. The body: UI only, rebuild `ui/dist`, no restart, review rounds, `Size findings: <n>`, and the broad gate's label and kind as **Selected gate** in `.github/agents/orchestrator.agent.md` requires (while its status line reads "not in effect", every broad gate is the full gate). It ends with `Refs #1363.` Before the merge, the orchestrator runs `scripts/nightly_status.py --check-merge` and acts on its exit code (**Nightly merge freeze**, same file).

---

## 22. Follow-ups (continuing 2a's F22 to F29; F30, F31 and F33 are filed on #2034 as written, F32 is #1990 UH-F6; 2a's F59 to F65 are reserved, so new rows start at F66); F66 to F71 are new in 2b and are filed on #2034 after the merge

| # | Finding | Evidence | Owner |
|---|---|---|---|
| F30 | Settings is a full view (`inset: 0`, z 30) that covers the band, so navigation is unreachable while it is open (#1363: reachable "during full views") | `settings/SettingsPanel.tsx` (2026-11-28 verification B1 table: z 30, inset 0) | AD-1312 |
| F31 | A crew room sized to the viewport (#1369 allows `top: 0`) covers the band (z 27 over 25). The Captain can Escape or minimize it. | `AgentProfilePanel.threadKeyed.test.tsx:225,261,283-301` | AD-1308 slice 3 (restored layout) |
| F32 | When the camera is live, `CameraLiveIndicator` sits at `top: 8, right: 8` (z 999) in the BRIDGE launcher's corner (`top: 12, right: 12`). Not measured. Only the hearing block is published (absence 13), so when hearing shows nothing and a camera or screen is live, those indicators (top 8 to 36 and 44 to 72 at the right) cover the Bridge's Close and the start of its first section, and the top of the quarters. Computed, not measured; true before 2b. | `CameraLiveIndicator.tsx:128-130`; `HearingStatus.tsx:35-39` (comment) | AD-1308 slice 3, needs a browser measure with a camera fixture |
| F33 | The isolated `conversation-viewport.spec.ts` does not fixture `GET /api/hearing/state`, so a hearing problem panel is part of its screen | absence 3 (four other isolated specs do fixture it) | 2b 5.5 if it bites; otherwise the BF for 1a F1; partly fixed by 2b M4 (5.5, as applied): `viewportFixtures` answers the read, the baseline test (`:72`) and the MobileShell test (`:472`) keep their own tables and do not |
| F66 | Candidate destinations from the Captain's rooms direction, not built in 2b: the **Ready Room** (the Captain's planning, briefings, reports and decisions; backend only, AD-475, `src/probos/cognitive/ready_room/`), the **department spaces** (Engineering, Sickbay, Science and the others; station content on the Bridge today) and the **Holodeck** (training, trials and onboarding, always disclosed to the crew; backend references only). Each would be a new `DestinationRef` kind, addressed by identity as quarters and Ward Room threads are. | #1363, the Captain's direction of 2026-12-04 (comment 7403115566) and its research comment (recommendations 1, 5, 7 and 8) | AD-1308 slice 3 (destination model) or their own items |
| F67 | The stage tabs (`ViewSwitcher`'s raw buttons, `fontSize: 9`, `padding: '3px 8px'`) have no 24 px minimum; 2b moves them into the band unchanged, and spec 1 reports their sizes. | `ViewSwitcher.tsx:37-51`; spec 1 | AD-1202 later slice (convert `ViewSwitcher` to `Button`) or AD-1308 slice 3 with F22 |
| F68 | A hearing block in a bottom corner (`bl`, `br`; Captain-selectable, `useCameraStore.ts:7,121`) is not published, so it still covers the Bridge's last rows and the lower part of the quarters (composer, resize grip), as before 2b. Clearing it needs a bottom inset for both consumers. | `HearingStatus.tsx:32-33`; S2b-D6; computed 2026-12-04 (orchestrator probe, 1440x1000: Bridge `marginTop` 953 and quarters height 0 had the block been published) | AD-1308 slice 3 (layout) or an AD-1202 slice |
| F69 | A published hearing-block rect whose `bottom` is not finite (a `NaN`) and that overlaps a consumer's span passes `publishIndicatorRect`; the floor comparison in `clearanceBelow` is then false and the clearance stays `NaN`, which reaches the Bridge's `marginTop` and the quarters' `top` and `height` as invalid style values. Injected-only: the one producer publishes `getBoundingClientRect()` values, which are finite. Smallest fix: reject a non-finite rect at publication (degrade to `null`) with a boundary case. | `indicatorInset.ts:15` (`publishIndicatorRect`) and `:42-52` (`clearanceBelow`); `BridgePanel.tsx:450`; `roomPlacement.ts:17`; M2 review round 1 | AD-1308 slice 3 (layout), or the next change that adds a publisher |
| F70 | The 2b tests that snapshot `localStorage` enumerate it with `Object.keys(localStorage)`; jsdom's Storage proxy leaves out stored names that Storage itself defines (`length`, `getItem`, and so on), so such a key is cleared and not restored. Injected-only: no case stores such a key. Smallest fix: enumerate with `localStorage.length` and `localStorage.key(i)`. | `CrewRosterPanel.keyboard.ad1308s2b.test.tsx:47`, `AgentProfilePanel.chrome.ad1308s2b.test.tsx:76`, `dockedPanels.ad1308s2b.test.tsx:13`; jsdom 29.0.0 `lib/generated/idl/Storage.js:287-300` (`ownKeys`); M3 review round 2 | The next change to those files, or an HXI test-hygiene pass |
| F71 | With the privacy indicator in the top-left corner (`tl`; Captain-selectable, the default is `tr`) and a hearing block showing, the open Navigate list below 900 px lies under the block: with four hearing entries the block (8,44 to 166,166) intersects the list (12,40 to 192,160) at 390 and 768, and the block's rows are drawn over the list's items; at 1440 the band (12,12 to 407,36) and the block do not intersect. The block stays on top by design (S2b-D6). R3's mitigation, that the list stays reachable by keyboard, was not measured. Fix: open the list clear of a published block, as the Bridge and the room do (`clearanceBelow`), or where the block does not reach. | M4's report-only step (test 1, `report-only-tl-corner.txt`, screenshot `tl-corner-navigate-w390.png`); `HearingStatus.tsx:29-34,41-51,203-206` (the top-left block starts one step below the band, z 999); R3 | AD-1308 slice 3 (layout) or an AD-1202 slice |

---

## 23. Prior Art and Blind Spots

| Source | Decision | Reason |
|---|---|---|
| [APG disclosure navigation](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/examples/disclosure-navigation/); [MDN on `role=menu`](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Roles/menu_role); [Adrian Roselli, link + disclosure navigation](https://adrianroselli.com/2019/06/link-disclosure-widget-navigation.html) | **Adopt** | Buttons with `aria-expanded` and `aria-controls`, not a menu. Roselli's warning about links as triggers is moot: every trigger here is a button. |
| Internal: AD-944 (the stations hold every launch), `stations.tsx` | **Keep** | The band adds names. It removes no station action. |
| Internal: 1a D1 (TypeScript tokens, no CSS variables) | **Absorb** | The inset is a module, not `var(--…)`. |
| Internal: B6 (#1369 sizes stay) | **Absorb** | The room's clamp without a block is byte-identical. |
| `docs/research/` | **Considered** | Nothing on HXI layout or navigation. |
| The Captain's rooms direction and its research (#1363, 2026-12-04: comment 7403115566 and the research comment; report uncommitted) | **Absorb** the naming and the mapping (S2b-D13), the candidate rooms (F66) and the full-access rule (section 3). **Defer** the rest | Nothing in the research changes a 2b decision or test. It confirms two 2b choices: rooms addressed by identity (the band opens existing surfaces; quarters open through `navigate`), and no visit or presence signal in the band (recommendation 2: one standing access policy, no alert per visit). Recommendations 1, 5 and 7 inform slice 3's destination model; 4 belongs with AD-1392; 2 is its own item (standing orders and an access log); 6, 8 and 9 are candidate follow-ups. |
| `reference-projects.md` (AG-UI *never*, MCP Apps overdue) | **Considered, deferred** | Not about navigation or layout. No row updated. |

**Blind spots named:** the `tl` indicator corner (R3); the unfixtured hearing state in the #1369 spec (F33, 5.5); the band during global chat (spec 3); a room that fills the viewport (F31); Settings over the band (F30); the camera indicator's corner (F32); one Escape in the Navigate list also reaching a room menu or Ship's Records (section 8); the stage tabs' size (F67); the bottom corners (F68); a block taller than the space below it (`MIN_CLEARED_HEIGHT`); the stored position after a resize (section 8).

---

## 24. Risks not closed

| # | Risk | Mitigation |
|---|---|---|
| R1 | 2a merges differently from its reviewed tree `312ba405` | M0 checks 1 and 2. At the merge (`8f306eff`) the `ui/` tree equals that of `312ba405`; M0 repeats the check. |
| R2 | Five labels at 900 px do not fit beside the launcher and the stage tabs at some font metric | Spec 1 measures at 1440, and the threshold is one constant. If a run at about 900 px fails, raise `SHIP_NAV_WIDE_MIN` and record why. The spec does not run at 900, so this is a measured risk at the threshold only. Status at the build: M4 ran spec 1 at 390, 768 and 1440 (no overlap); 900 px itself was not measured, as this risk says. |
| R3 | `tl` indicator over the Navigate list | Report-only screenshot. The block stays on top, and the list stays reachable by keyboard. Status at the build: the report-only step of M4's test 1 measured it with four hearing entries and the indicator at the top left: at 390 and 768 the block (8,44 to 166,166) intersects the open Navigate list (12,40 to 192,160) and its rows are drawn over the list's items; at 1440 the band (12,12 to 407,36) and the block do not intersect. Nothing asserts on it, and the keyboard reach was not measured. Recorded as F71, not fixed. |
| R4 | The expanded intent surface grows into the band at 390 px with a long conversation | Spec 3 uses one long line, not a long history. A failure there is a finding. Status at the build: spec 3 (one long line) ran at 390, 768 and 1440. |
| R5 | Screen readers and touch were not tested | Not claimed. |
| R6 | A bottom-corner block still covers the Bridge's last rows and the quarters' lower part | Not worse than before 2b. F68. Status at the build: unchanged; F68. |
| R7 | The quarters' chrome test prints 15 `act(...)` warnings (12 blocks) under `--reporter=verbose` | Cosmetic: the existing quarters tests print the same kind (`AgentProfilePanel.threadKeyed.test.tsx` prints 20 in 22 blocks, measured 2026-12-04 with the same reporter); they come from promise completions outside the opening `act`; the runner's default reporter hides them; recorded, not changed (M3 review round 2). |
| R8 | A Compact 1920 DM case of `conversation-viewport.spec.ts` timed out once (180 s) in M4's first `issue1369` run | Not attributed to 2b: `CompactApp.tsx` imports none of the modules 2b changed, its neighbours ran in 7 to 9 s, and it passed in the next run. It also passed in both runs on the final code (7.6 s and 7.7 s); the cause of the one timeout was not found. |

---

## 25. Verified Against Codebase (2026-12-02, `b4e3e196`; re-verified 2026-12-04 at `312ba405`, 2a's final tree)

Re-read 2026-12-04 at `312ba405` with Read, Grep, Glob and `git` only; no test, build or install was run. The commands are shared with 2a section 25, plus:

```text
Read IntentSurface.tsx:1000-1054      :8 host import; :31 ViewSwitcher import; :1007-1011 BridgeLauncher; :1014 BridgePanel;
                                      :1016-1017 ViewSwitcher; :1019-1043 pill (:1021 !active, :1023 id, :1024 testid,
                                      :1025 openChats, :1026 title, :1028 position, :1036-1040 glyph, :1041 Crew)
Read ViewSwitcher.tsx (whole)         unchanged: :15-19 fallback; :21 null on canvas; :23-29 tabs; :32-35 fixed root; :37-51 tab style
Read App.tsx:52-177                   :28 badge import; :55-69 type-to-focus; :94-96 legacy reader; :100-110 2a's effects;
                                      :167-172 badge wrapper top 12 left 12 z 25
Read navigation/host.ts (whole)       :31 800; :34 'hxi-conversations'; :105-122 surfacesToClose; :138-153 installShellHost
Read HearingStatus.tsx:20-49,149-193  unchanged: :24 STACK_STEP 36; :28-33 corners; :35-43 stackOffset; :171 return null; :174-190 region
rg "style\.top|toHaveStyle\(\{[^}]*\btop\b" ui/src (*.test.tsx)
                                      HearingStatus.test:623-678; threadKeyed:138,367; WardRoomPanel.windowmode:48 (80px
                                      floating); CrewPersonnelConsole.test:79 (80px floating); ChatsPanel.drag; CameraPreviewPanel
Read AgentProfilePanel.threadKeyed.test.tsx:115-224; rg mountPanel|expectGeometry   matrix :178,225,280,298; IntentSurface case :183-220
Read AgentProfilePanel.tsx:48-55,130-159,383-392,520-560,760-851
                                      readViewport :50-55; size key :134-147; resize :148-153; clamp :154-157; lifecycle :384-392;
                                      return null :420; Copy link :544-557; Minimize :766-777; Close :778-789; link row :793-814; tabs :824-849
Read BridgePanel.tsx:340-424          root :343-368 (style :351-367); HxiApprovalFocus :372; header :374-419; scroll div :422
git diff 4089fb44 bdf03fbe -- ui/src/components/BridgePanel.tsx   1b: comments only, :143-148 and :218-221
rg "top: 0|zIndex: 20" WardRoomPanel.tsx, CrewPersonnelConsole.tsx   docked :250-257 (top :254); :186-193 (top :190)
rg TAB_BAR_CLEARANCE WorkBoard.tsx    :76 comment; :77 const 40; :577 paddingTop; bf604:42 '40px'
Read CrewRosterPanel.tsx:136-270      chips :217-240; rows :242-265; close :152-160; heading :139-141; navigate :206
rg "<IntentSurface" ui                22 files (App.tsx and 21 tests; M1's gate)
rg "hxi-conversations|CONVERSATIONS_LAUNCHER_ID|crew-collab-pill" ui    host.ts:34; IntentSurface:8,1023,1024; AgentProfilePanel:23,391;
                                      escape.ad1308s2:126,323-345; hostPaths.ad1308s2:249; ad1308s2-host.spec:179,224;
                                      ad1202-bridge-shell.spec:268; conversation-viewport:916,1086,1128,1363,1499; crew-session-live-refresh:468
rg "openAgentProfile|openGroupChatThread" guard   singleEntry.guard.ad1308.test.ts:9-18 (every non-test src file, ?raw)
Read convertedAreas.guard.test.ts     scans BridgePanel.tsx (:14) and eight bridge files; rules :61-65
rg "testMatch|PORT|51\d\d" ui/*.config.ts   ad1308s2 :3 5191, :11 'ad1308s2-host.spec.ts'; ad1202 5193; ad1308 5195; ad1207 5197
Read ad1308s2-host.spec.ts            assetPaths :49; warm-up :67-110; fixtures :111 (hearing :119); isolation :148; test 1 :208-226
Read conversation-viewport.spec.ts:370-399   the denied-read pin :387 (#2034 F35a)
rg "ResizeObserver|matchMedia|innerWidth" ui/src/test     (none)
Read icons/Glyphs.tsx exports         ChevronDown :24 (no link glyph; Copy link draws its own, AgentProfilePanel.tsx:552-555)
gh issue view 2034                    2b's F30, F31, F33 filed; F32 is #1990 UH-F6
scripts/ad_ceiling.py                 AD-1419 (GitHub issue titles), next AD-1420
WebSearch "WAI-ARIA APG disclosure navigation ..."         (sources in section 23; 2026-12-02)
```

### Absence Verified (2026-12-02; re-run 2026-12-04 at `312ba405`)

```text
1 CLAIM: no test reads the pill by its "Crew" text or role name, and no test or spec that renders the band queries
         a button by one of its new names
  RUN:   rg "getByRole\('button', \{ name: /?\^?Crew|getByText\('Crew'|name: 'Crew'" ui (excl. node_modules);
         rg -i "name: ['\"/]\^?(settings|work|knowledge|conversations|navigate|crew)\b" ui/src;
         rg "name: /?\^?(Settings|Work|Knowledge|Conversations|Navigate|Crew)\b|getByText\(['\"](Settings|...)['\"]|getByRole\('navigation'" ui/e2e
  FOUND: none for Crew; Work only in AgentProfilePanel.test:90, avatarPlacement:140, escapeTabs.ad1308s2:155,156,244,
         ProfileLessonsTab:231, WorkStateReconciliation.issue1375:695,816,861,878 ("Work odd...", "Work items"...) and
         ProfileWorkTab.test:125 ("Crew Health Check") (none renders IntentSurface or the band; the last two were missing
         from the 2026-12-02 and 12-04 lists and were found by the M0 re-run on 2026-12-04); ui/e2e none
  HOLDS: yes (renaming the label to Conversations breaks no query; the testid is kept)
2 CLAIM: no test pins the docked top of the Ward Room or Personnel
  RUN:   rg "style\.top|toHaveStyle\(\{[^}]*\btop\b" (*.test.tsx)
  FOUND: floating 80px only (WardRoomPanel.windowmode:48, CrewPersonnelConsole.test:79)
  HOLDS: yes (M0 check 4 re-runs it)
3 CLAIM: conversation-viewport.spec.ts does not fixture the hearing state (narrowed: the 2026-12-02 claim "no e2e spec
         fixtures it" no longer holds)
  RUN:   rg "hearing" ui/e2e/conversation-viewport.spec.ts; rg "hearing/state" ui/e2e
  FOUND: none in conversation-viewport; fixtured by ad1202-bridge-stations:104, ad1202-bridge-shell:143,
         ad1308-crew-room:116, ad1308s2-host:119
  HOLDS: yes (hence F33 and the 5.5 rule)
  AS BUILT (M4): conversation-viewport.spec.ts now fixtures GET /api/hearing/state (5.5, as applied; the fixture table of viewportFixtures, :725-726 in the M4 candidate); F33 is fixed for the tests that use that table, not for the baseline test (:72) or the MobileShell test (:472), which keep their own.
4 CLAIM: jsdom setup has no ResizeObserver
  RUN:   rg "ResizeObserver|matchMedia|innerWidth" ui/src/test
  FOUND: none
  HOLDS: yes (S2b-D6 guards it)
5 CLAIM: port 5199 free
  RUN:   rg "testMatch|PORT|51\d\d" ui/*.config.ts
  FOUND: fixed 5173, 5187, 5189, 5191, 5193, 5195, 5197; ad1174, ad1192, approval-ui, consulted-evidence pick an owned port
  HOLDS: yes
6 CLAIM: no hashchange listener and no replaceState or pushState outside 2a's roomUrl.ts, and no hash write anywhere
  RUN:   rg "hashchange|replaceState|pushState" ui/src (non-test); rg "location\.hash\s*=" ui/src (non-test)
  FOUND: roomUrl.ts:6-7,85,92,116-139,153 and an App.tsx:101 comment; no `location.hash =`
  HOLDS: yes (none in a file 2b edits; the band writes no hash)
7 CLAIM: the stage switcher has no Escape or key handler
  RUN:   rg "onKeyDown|Escape|keydown" ui/src/components/ViewSwitcher.tsx
  FOUND: none
  HOLDS: yes
8 CLAIM: nothing but the pill carries id hxi-conversations in production code
  RUN:   rg "id=\"hxi-conversations\"|id=\{CONVERSATIONS_LAUNCHER_ID\}|'hxi-conversations'" ui/src
  FOUND: host.ts:34 (the constant); IntentSurface.tsx:1023; escape.ad1308s2.test.tsx:126 (its own test button)
  HOLDS: yes (2b moves the one production use to ShipNav)
9 CLAIM: no test asserts the Bridge scroll container's style
  RUN:   rg "overflowX: 'hidden'" ui/src (*.test.*)
  FOUND: none
  HOLDS: yes (M0 check 4 re-runs it)
10 CLAIM: 2b's new files collide with no existing file
  RUN:   Glob ui/**/*{s2b,ShipNav,shipDestinations,topBand,indicatorInset,roomPlacement,dockedPanels}*; Glob ui/src/components/shell/**
  FOUND: no match
  HOLDS: yes
11 CLAIM: no test pins the roster's close by its text x
  RUN:   rg "getByText\('x'|SHIP'S COMPLEMENT" ui (excl. node_modules)
  FOUND: no getByText('x') (2a removed conversation-viewport:281); the heading in ad1308-crew-room:272,
         ad1308s2-host:177, conversation-viewport:279,282, hostPaths.ad1308s2:316,322
  HOLDS: yes (the heading text is kept; rows are clicked by text, which a Button keeps)
12 CLAIM: no test pins the 2a pill's position or title
  RUN:   rg "getByTitle\('Crew Collaboration|Crew Collaboration —" ui (excl. node_modules), with run 1's first pattern
  FOUND: IntentSurface.tsx:1026 (the source) only
  HOLDS: yes (the new title breaks no query)
13 CLAIM: only HearingStatus publishes the indicator rect, from one mount
   RUN:   Grep publishIndicatorRect|useIndicatorRect|getIndicatorRect|clearanceBelow ui/src; Grep <HearingStatus ui/src (non-test)
   FOUND: HearingStatus.tsx, BridgePanel.tsx, AgentProfilePanel.tsx, indicatorInset.ts, roomPlacement.ts and three tests; the mount is App.tsx:155 only
   HOLDS: yes (the Architect's ruling of 2026-12-04; the check re-runs at M0 for the files that exist by then)
```

### Drift (2b-specific; the shared table is 2a section 25a)

| Anchor | Status |
|---|---|
| Slice 1 F14 (roster keyboard), F16, F17; 1a F4, F12 | settled here |
| Slice 1 / 1a F13 (Lessons sizes) | **reassigned** to the AD-1202 Dialog slice with F6 (S2b-D11) |
| 1a D15 (launcher bottom at most 40, clear of the block's 44) | kept: the band's bottom is also at most 40 |
| 2026-11-28 B3-2, B3-5, B3-6 | settled here |
| `HearingStatus.tsx:35-39` comment ("never covers the navigation band ... Crew button at the top left (y=12 to 40)") | still true: the band's bottom is at most 40 |

### 25b. Drift against the merged slices and slice 2a (2026-12-04)

Read at `312ba405` (2a's final tree; `git diff --name-status 1dda87fb 312ba405 -- ui` lists 2a's 27 paths, and `git diff --stat 1dda87fb origin/main -- ui` is empty). Files 2b edits that no slice touched since `b4e3e196` keep their anchors: `ViewSwitcher.tsx`, `HearingStatus.tsx` and its test, `useStore.ts`, `useSettingsStore.ts`, `WorkBoard.bf604.test.tsx`, `ComponentRendering.test.tsx`, `CameraLiveIndicator.tsx`.

| File | Old anchor or statement | Now | Decision or count |
|---|---|---|---|
| `IntentSurface.tsx` (1a, slice 1, 2a) | import `:28`; `ViewSwitcher` `:1027-1028`; pill `:1030-1053`, `!active :1032`, `openChats :1035`, word `:1051`, glyph `:1046-1050` | host import `:8`; import `:31`; `:1016-1017`; pill `:1019-1043` (`!active :1021`, id `:1023`, `openChats :1025`, glyph `:1036-1040`, word `:1041`) | 4.7 also drops the `CONVERSATIONS_LAUNCHER_ID` import; none |
| `App.tsx` (slice 1, 2a) | badge import `:26`; wrapper `:151-156` (problem 1 said `:154-156`) | `:28`; `:167-172`; 2a's effects `:100-110` | none |
| `BridgePanel.tsx` (1a; 1b comments) | root `:366-375`; header `:388-394`; scroll `:431`; "1b does not own it" | root `:343-368`; header `:374-419`; scroll `:422`; 1b changed two comments (`:143-148`, `:218-221`); scanned by `convertedAreas.guard.test.ts:14` | section 16 corrected; S2b-D7 unchanged |
| `AgentProfilePanel.tsx` (slice 1, 2a) | resize `:142-147`; clamp `:148-151`; chrome `:671-694`; tabs `:706-731` | `:148-153`; `:154-157`; `:766-789`; `:824-849`; `return null :420`; `fallbackFocus :391`; Copy link `:544-557` | none |
| `CrewRosterPanel.tsx` (slice 1) | "a row calls `navigate`" from the prompt | `:206`; chips, rows, close unchanged in place | none |
| `WardRoomPanel.tsx`, `CrewPersonnelConsole.tsx` (1a) | docked top `:253`, `:189` | `:254`, `:190`; both now spread `closedSurfaceProps(open)` | none |
| `WorkBoard.tsx` (slice 1) | `TAB_BAR_CLEARANCE` `:76` | `:77` | none |
| `stations.tsx` (1a) | `:88-207`; work idiom `:146` | `buildBridgeStations :82-217`; `:154` | none |
| `e2e/conversation-viewport.spec.ts` (2a) | assumed green; `getByText('x')` at `:281` | `:281` is now 2a's comment; baseline test red at `:387` (#2034 F35a) | M4 exit and acceptance 3 allow that one failure; no count change |
| isolated specs and `GET /api/hearing/state` | "no e2e spec fixtures it" (absence 3) | four do (absence 3); `conversation-viewport.spec.ts` still does not | absence 3 narrowed; F33 unchanged |
| `ad1308s2-host.spec.ts`, its config (2a) | prompt only | setup `:49-148`; `testMatch` `'ad1308s2-host.spec.ts'` | section 9 copies its setup and names 2b's `testMatch`; no count change |
| `hostPaths.ad1308s2.test.tsx` (2a) | none | renders `IntentSurface`; asserts the pill's testid and id (`:249`) | M1 gate widened; mutation row 1 names it instead of 2a 6.4-8 (that case renders its own launcher, `escape.ad1308s2.test.tsx:126`) |
| `ad1202-bridge-shell.spec.ts` (1a) | none | its Tab walk starts at `crew-collab-pill` (`:268`) | review-brief consumer; M4 already runs it |
| `ViewSwitcher.tsx` (unchanged) | spec 1: "every control is at least 24 px" | the stage tabs keep raw 9 px buttons (`:37-51`), so the claim was never established for them | spec 1 and acceptance 4 assert 24 px for the band's own controls and report the tabs (F67); no count change |
| 2a S2-D14, S2-D15 | recorded in 2a section 3 | unchanged (2a contract `:119-126`) | none; S2b-D2 refines S2-D15's fold |

**2a's consequences for 2b.**
- S2-D2 (the slot): the band's Crew, Conversations, Knowledge and Settings opens close the other slot surfaces and minimize a crew member's quarters, through 2a's host and no 2b code (4.3 Selection). Live check step 2 now says so; S2b-D3 unchanged.
- S2-D3 (the stage): Work through the band closes an open Bridge at any width and leaves a slot surface open, so Work can be current beside one other item. Live check step 2 corrected; S2b-D3 and 6.2-3 unchanged.
- S2-D6 (capture listeners with `preventDefault`): one Escape in the Navigate list can also close a room menu (section 8). S2b-D4 unchanged.
- S2-D7 and `fallbackFocus` (`AgentProfilePanel.tsx:391`): after 2b the Conversations item always renders, so the fallback always resolves; spec 2's last step relies on it. Mutation row 1's 2a case corrected.
- S2-D8 (address sync): the band writes no hash; a band open that minimizes quarters lets 2a's sync strip the crew keys. No 2b change.
- `BRIDGE_SIDE_BY_SIDE_MIN_WIDTH` 800 against `SHIP_NAV_WIDE_MIN` 900: independent constants (4.3). No change.
- 2a 5.5 row 3 removed the roster's `getByText('x')` click (absence 11): S2b-D10's close conversion breaks no query.
- 2a section 11 leaves the top band, the pill, `ViewSwitcher`, the badge slot, the roster's controls and the room's other controls to 2b, which permits 2b's edits to `IntentSurface.tsx`, `App.tsx` and `AgentProfilePanel.tsx` (section 11).

**Collisions and guards (2b's code in the tree, read statically).**
- Files and names: no existing file matches 2b's new paths (absence 10); 2b's test files end `.ad1308s2b.test.ts(x)`, 2a's `.ad1308s2.test.ts(x)`; spec `ad1308s2b-band.spec.ts` against 2a's `ad1308s2-host.spec.ts`; port 5199 against 5191, 5193, 5195 and 5197 (absence 5); each config's `testMatch` names one spec.
- `singleEntry.guard.ad1308.test.ts` reads every non-test `src` file (`:9-12`) and flags `.openAgentProfile`, `.openGroupChatThread` or a bare call of either (`:17-18`). 2b's code names neither, not even in a string: the band calls `openCrewManifest`, `openChats`, `openKnowledgeBrowser`, `openSettings` and `setState`, and the roster's rows keep slice 1's `navigate` call. Nothing in 2b opens a room or a thread directly.
- `convertedAreas.guard.test.ts` scans `BridgePanel.tsx` (`:14,53`): 2b adds a `ref` and a style there, no form tag, no `onClick` on a passive tag, no `role="button"`, and the file still imports a shared control. 2b adds no file to the guard.
- `?raw` pins on 2b's files: `App.bf710.test.tsx:62` (the first `return (` plus newline in `App.tsx` and `BridgePanel.tsx`; 2b adds none before them) and `AgentProfilePanel.ad1074a.test.tsx:14` (the `ProfileChatTab` props, untouched).
- 1b's files: only `BridgePanel.tsx`, outside its hunks (section 16). 2a's files: only the parts 2a section 11 leaves to 2b.

**Rooms direction (2026-12-04).** S2b-D13 maps the five labels; "quarters" replaces "crew room" in user-facing text (sections 0, 17, 18, 20, spec 2); the Conversations title no longer calls conversations rooms (4.3); full access is stated under section 3; the candidate rooms are F66; the research row is in section 23. No other decision, milestone, test count or mutation row changed for it.

### 25c. Amendments after the build and its reviews (2026-12-04)

1. Sections 4.1, 4.3, 4.4, 4.7, S2b-D10, 5.5, 6, 9, 13, 14, 15, 17, 22, 24 and 25 (absence 3), the header and the trackers (the orchestrator and a Builder, 2026-12-04, after the M1 review (three rounds: not ready, not ready, ready), the M2 review (two rounds: not ready, ready), the M3 review (three rounds: not ready, not ready, ready) and the M4 review (two rounds: not ready, ready); reviewer gpt-6.1-sol, a different model from the Builders); the review record, with where each result is recorded, is #1363 comment 7422343195. **M1:** the Kanban-to-Work fallback moved into an exported hook the band runs, a stage tab chosen in the list closes it, the band is memoized and subscribes to settings.open only, 6.2-11 reads App.tsx with ?raw (it kills row 16), 6.2-13 and 6.2-14 were added, and a second fallback instance no longer writes twice. **M2:** the Bridge re-measures its header when it resizes (a ResizeObserver; case 6.5-6) and the tests restore their environment; a non-finite published bottom is recorded as F69. **M3:** the rows' layout elements are spans (a native button holds phrasing content only), the roster close lost an unrequested textAlign (a size finding), and the Object.keys(localStorage) snapshot is recorded as F70. **M4:** round 1 (not ready; size findings 1) found: F1 (P2) the report-only `tl` step stored the quoted `'"tl"'` of the plan, which the camera store does not decode, so the page reloaded in the default corner, and test 1's hearing state was empty, so no block was measured; F2 (P2) the room's Close was asserted only as hit-testable, not as 24x24; F3 (P3) test 4's four hearing entries against the plan's two (recorded in section 9, no code change); F4 (P3) two overstated comments; F5 (P3, size) two unused members of the spec's `AppState`. The repair (one file) stores `tl`, answers the four-entry hearing state in the step, makes the step fail at its premise when the quoted form is stored again, asserts the Close at 24x24, corrects the comments and deletes the two members; round 2 (the delta): ready, size findings 0. The plan's `tl` bullet now says what was built, and test 4's four hearing entries against the plan's two are recorded in the as-built list of section 9 (the plan's bullet keeps its two); what the step measured is R3's status and F71 (sections 24 and 22). Size findings for 2b: 2 (M3 round 1, the roster close's `textAlign`; M4 round 1, the two unused members), each deleted inside the repair its round already required.

---

## 26. Execution instructions

1. Start after 2a merges (`8f306eff`) and M0 passes.
2. Do not change `HearingStatus`'s placement or styles. Add only the ref and the publishing effect.
3. `placeRoom` with no indicator must equal the old clamp. If a threadKeyed pin moves, stop.
4. Keep `data-testid="crew-collab-pill"` and `id="hxi-conversations"` on the Conversations item at every width.
5. No existing assertion changes. The only permitted spec edit is the conditional fixture in 5.5.
6. Browser runs use only the isolated configs. Never touch `D:\ProbOS\ui\dist`, and never restart the vessel.
