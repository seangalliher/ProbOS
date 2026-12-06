# AD-1308 slice 3c: the layout remembers, and nothing covers the way out (the first versioned key; the band, the launcher and Ship's Records stay reachable; the privacy indicators clear what they used to cover)

**One line.** The quarters' size moves to the first versioned presentation key, `probos.room.size.v1`, through a small module that migrates the legacy key and keeps writing it for a rollback. A full-height room stops below the navigation band and the BRIDGE launcher. Ship's Records fits the window. The hearing block and the camera indicator, in any corner, no longer cover the Bridge's last row, the room's composer, the open Navigate list, the band or the BRIDGE launcher.

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-06

| | |
|---|---|
| Issue | #1363 (AD-1308), program #1360. Rows: S2-D12's first key; #2034 F31, F68, F69, F71, F74; #1990 UH-F6 (F32). The PR says `Refs #1363.` and closes nothing (3d remains). |
| Plan | `prompts/ad-1308-s3-plan-shells-layout-and-rooms.md`: S3-D7 to S3-D10, section 4.2 (binding), section 6. Where this contract departs from the plan, section 26 (drift) says why, with evidence. |
| Status | Ready to build. 3a and 3b are in `main` (#2082, merged 2026-12-06 07:17Z). |
| Verified against | `38e630b7c5eefd97ff73408807392b80ca643e42` (merge of #2082), 2026-12-06, with Read, Grep, Glob, `git` and `gh` only. No test, build or install was run. |
| Numbering | No new AD: the slice is AD-1308's. AD ceiling **AD-1431** (`scripts/ad_ceiling.py`, 2026-12-06, from GitHub issue titles: 1675 issues, not truncated; next AD-1432). No BF. New follow-ups start at **F118** (#2034 and its three comments hold F1 to F117). |
| Estimated tests | **75 new Vitest cases** in 11 new files, or 70 if M1 does not confirm F32 (section 13). **11 pin changes** (5.5, P1 to P11; P1 to P4 only on the F32 branch): harness, import and call-shape edits, one spec geometry pin and the F32 stack pins; no other assertion changes. **1 isolated Playwright spec**: 7 tests in 3 projects. |
| Scope | UI only. One new persisted key (`probos.room.size.v1`); the legacy key is still written. One new `z` token (`menu`). No backend call, store field, dependency or CSS file. |

---

## 0. The slice (quotable)

> AD-1308 slice 3c: the layout remembers, and nothing covers the way out.
>
> **The quarters' size** is now stored under `probos.room.size.v1`. On the first load the saved size is copied from the old key. The old key is still written on every change, so going back to an older build keeps the size.
>
> **A crew member's quarters sized to the full screen** start just below the navigation band and the BRIDGE launcher, so Crew, Conversations, Navigate and BRIDGE stay visible and clickable. Below 900 px the Navigate list opens on top of the quarters.
>
> **Ship's Records** fits a narrow window, with its ✕ on screen at 390 and 768 px. At 1440 px it is unchanged.
>
> **The privacy indicators.** The hearing block in a bottom corner no longer covers the Bridge's last row or the quarters' message box. In the top-left corner it no longer covers the open Navigate list. The CAMERA LIVE and SCREEN LIVE indicators start one step below the band in the top corners, so they no longer cover BRIDGE or Crew. All of them stay on top of everything, as before.
>
> **Not in 3c:** a reset for saved layout (F81, Settings), the other layout keys (section 6 of the plan), group-room links and the Ward Room destination (3d).

---

## 1. Problem (anchors read at `38e630b7`)

1. **No versioned key (S2-D12).** The quarters' size is read and written raw under `hxi_profile_panel_size` (`AgentProfilePanel.tsx:137-150`). The read accepts any finite positive pair. The write (`:149`) is unguarded, so a `setItem` that throws (quota, private mode) throws inside an effect. No `probos.*.v<N>` key exists (absence 1).
2. **A full-height room covers the band (F31).** `placeRoom` clamps a room to the viewport (`roomPlacement.ts:13-16`) and clears only the one published hearing rect (`:17`). A stored size of the viewport or larger places the room at `top: 0`, and its `z.room` (27) paints over the band's `z.launcher` (25) (`tokens.ts:30`; `ShipNav.tsx:115`; `BridgeLauncher.tsx:28-31`). By the same clamp, a full-height room that does not reach the band but does reach the BRIDGE launcher (`top: 12, right: 12`) covers BRIDGE. Below 900 px, the open Navigate list sits inside the nav's stacking context (`ShipNav.tsx:139-147`), so a room that starts below the band still paints over the list.
3. **Ship's Records ignores the viewport (F74).** Its root is fixed at `top: 90, left: 90, width: 800, height: 640` (`KnowledgeBrowserPanel.tsx:117-119`), so at 390 and 768 px its ✕ (`knowledge-close`, `:154-160`) is off-screen.
4. **A bottom-corner hearing block is not published (F68).** The block measures and publishes only in `tl` and `tr` (`HearingStatus.tsx:166-181`, the corner test at `:169`), so in `bl` and `br` it covers the Bridge's last rows and the room's composer and resize grip.
5. **A non-finite rect passes publication (F69).** `publishIndicatorRect` stores any rect (`indicatorInset.ts:15-26`). The comparison in `clearanceBelow` (`:48-51`) then yields `NaN`, which reaches the Bridge's `marginTop` (`BridgePanel.tsx:450-452`) and the room's `top`. Injected-only today.
6. **A top-left hearing block covers the Navigate list (F71).** The list opens at `calc(100% + 4px)` under the nav (`ShipNav.tsx:143`), at viewport y 40. In `tl` the block starts at 44 (`HearingStatus.tsx:41-44`) at `z.indicator` 999, so it covers the list. Measured by 2b: block (8,44)-(166,166), list (12,40)-(192,160).
7. **The camera and screen indicators cover the BRIDGE launcher and the band (F32, #1990 UH-F6).** They sit at `top: 8` in the top corners (`CameraLiveIndicator.tsx:33-38`, the screen indicator 36 below, `:114-120`) at z 999. BRIDGE is at `top: 12, right: 12`; the band's first control is at (12, 12). The hearing block already starts one step down for this reason (UH1, `HearingStatus.tsx:36-44`). The camera indicators were never moved and are not published. The plan (P4) records this as computed, not measured.

---

## 2. Solution

- **`ui/src/layout/presentationState.ts` (new).** `readPresentation(spec)` and `writePresentation(spec, value)` with `spec = { key, legacyKey?, validate, fallback }`. Neither ever throws. A read returns a valid value: from the key, else migrated from the legacy key, else the fallback. A write stores only a valid value, under both keys (the expand phase). `ROOM_SIZE` is its one spec. The quarters read and write their size through it.
- **The inset module gets named producers with an edge.** `indicatorInset.ts` keeps one entry per producer (`band`, `launcher`, `hearing`, `camera`), each `{ edge: 'top' | 'bottom', rect }`, and refuses a non-finite rect (F69). It adds `clearanceAbove`, the bottom-edge twin of `clearanceBelow`, and one producer hook, `useInsetProducer`, which every producer uses. The single-value API (`publishIndicatorRect` and its three siblings) goes. Its two 2b test files get local adapters (5.5).
- **Producers.** The band (`ShipNav`) and BRIDGE (`BridgeLauncher`) publish their rects (edge top). The hearing block publishes in every corner, with the corner's edge (F68). Once M1 has measured F32: the camera and screen indicators start one step down in the top corners and publish their union (edge by corner), and the hearing block steps one further down below them.
- **Consumers.** The room (`placeRoom`) clears the band, the launcher and the top indicators from above, and the bottom indicators from below (F31, F68). The Bridge clears the indicators only, top and bottom (F68). The open Navigate list clears the top indicators (F71) and, while open, the nav paints at the new `z.menu` (35), above the room and Records.
- **Ship's Records** is placed by a pure `recordsRect(viewport)` (F74).

Heavier designs rejected:

| Rejected | What it would add | Why 3c does not need it |
|---|---|---|
| Zustand `persist` over one presentation store | A store, `version` and `migrate` | The keys belong to separate components (plan section 6). One key has one consumer in 3c (#1142: no unused library). The version lives in the key (S2-D12). |
| Reserving a strip at the top of the viewport for the band | Every surface starts below 40 px | 2b rejected it: it moves all of #1369's geometry pins. Clearing a published rect changes only the rooms that actually reach the band. |
| The Popover API (top layer) for the Navigate list | The list escapes every stacking context | It changes `Disclosure`'s semantics and focus behaviour (1a, 2b) and is a primitive change of its own. One `z` token, set only while the list is open, settles the room case. |
| A shared viewport hook for the room, the Bridge and Records | One `useViewport` | It would touch two files that 3c otherwise changes only in their placement math. Recorded as a size note. |
| Timestamps in the stored size, to tell which key is newer after a re-upgrade | Reads compare two values | Section 3 (S3c-D2) accepts the re-upgrade limitation. The contract phase removes it (F119). |

---

## 3. Decisions (3c-specific; the slice-wide ones are S3-D1 to S3-D12 in the plan)

"Architect" marks a decision this contract makes that the plan did not.

| # | Decision | Reason |
|---|---|---|
| S3c-D1 | **No split (Architect).** The drafting count is 75 named cases (section 6), under the plan's threshold of 80; the M4a round-1 repair added four (6.5-10, 6.5-11, 6.8-6, 6.8-7), 79 in all, still under it. If a round-three brake splits the slice, the cut is 3c1 = M2, M3 and F69 (the module keeps it) and 3c2 = M4's F68, F71 and F32 with their spec tests L4 to L6. | The plan's rule (section 4.2). F69 lives in the module rewrite that 3c1 needs, so moving it costs nothing. |
| S3c-D2 | **Read and write rules (Architect, within S3-D7).** Read: a valid value under `key` wins. Otherwise a valid legacy value is returned and copied to `key`. Otherwise the fallback is returned. An **invalid** value under `key` counts as absent. A valid `key` value wins over a different legacy value. Write: validate first. Only a valid value is written: `key`, then `legacyKey`, as identical JSON (`{"w":…,"h":…}`). Returns `true` when both writes succeed. Never throws. Storage errors are ignored: this is the swallow tier, because losing a layout preference leaves the in-memory size and no user data. `PRESENTATION_KEYS` lists every spec, for the future reset (F81). | S3-D7's expand phase. The limitation: after a rollback and a re-upgrade, a size changed on the older build is ignored, because `key` is still valid. It costs one resize and is removed by the contract phase (F119). Preferring the legacy value whenever the two differ would make the versioned key carry no authority during the whole expand phase. |
| S3c-D3 | **A stored size outside S3-D7's range is not restored (Architect, behaviour change).** The resize handle writes `min(available, max(320, …))` (`AgentProfilePanel.tsx:326-330`), so a value below 280x200 is written when less space than that remains. Under S3-D7 such a value is invalid: it is neither restored nor written, and the quarters open at the default (clamped to the viewport). | S3-D7's bounds are binding. A room under 280 px wide is narrower than #1369's 280 px transcript minimum. F120 records it. |
| S3c-D4 | **Named producers with an edge, and the single-value API removed (Architect).** Section 4.3. `getInsets()` returns the same object until something changes (it is `useSyncExternalStore`'s snapshot). The 2b tests keep their assertions through local adapters (5.5, pins P5 and P6). | The plan's "named producers" (4.2). With an API kept only for tests, production would have two ways to publish the same thing. |
| S3c-D5 | **The band is cleared with the hearing block's rule (`gap` 8) (Architect).** A room that overlaps the band horizontally starts at `band.bottom + 8` (44 when the band's bottom is 36), not at 40. | The plan says both "exactly as it clears a top-corner hearing block" and "starts at 40". With the band's bottom at 36 (3a section 9 test 5), those two disagree. One rule needs no new constant, and 44 is also where the top-corner indicators start. |
| S3c-D6 | **BRIDGE is a producer too (Architect).** `BridgeLauncher` publishes as `launcher`, and the room clears it like the band. | The same clamp lets a full-height room at the right cover BRIDGE without the user asking. The plan's Captain sentence promises "Crew, Conversations and the rest are always visible". It costs one hook call. |
| S3c-D7 | **While the Navigate list is open, the nav paints at `z.menu` (35) (Architect).** A new token between `overlay` (30) and `modal` (40). When the list is closed, the nav stays at `z.launcher`. | Below 900 px the band's places live in that list. A full-height room at 44 (`z.room`) would otherwise paint over it, and so would Ship's Records at 390 px (`z.overlay`). A menu opened from a launcher paints above the place it was opened over. Pin P11. |
| S3c-D8 | **The Bridge clears the indicators, not the band or BRIDGE.** Its top and bottom clearances use the `hearing` and `camera` producers only. | The Bridge's header starts at `top: 0`, so clearing the band from its scroll area would uncover nothing. The Bridge covering the band below about 600 px is recorded as F118 and measured report-only (L1). |
| S3c-D9 | **F68.** The hearing block publishes in every corner, with edge `top` in `tl`/`tr` and `bottom` in `bl`/`br`. The room shortens so that it ends 8 px above an overlapping bottom rect. The Bridge's column gets the twin as `paddingBottom` on the panel root, so the column ends 8 px above the block: the SHUTDOWN footer's bottom edge is there, and the scroll area ends above the footer. The footer is not covered, and its height F is counted by both of the Bridge's floors (M4a round 1, A2). Both keep the `MIN_CLEARED_HEIGHT` floor: if less than 120 px would remain, nothing is cleared (as 2b). | S3-D10, and the plan's "both consumers clear it from the bottom". The room shrinks rather than moves, as with a top clearance, and its stored size is unchanged. The first draft put the margin on the scroll area only: that subtracted the footer twice and left SHUTDOWN, a way out, under a z 999 block. |
| S3c-D10 | **F71.** While the list is shown, it opens `calc(100% + ${4 + shift}px)` below the nav. `shift = clearanceBelowAll(top rects of hearing and camera, { left: nav.left, right: nav.left + max(180, listWidth), bottom: innerHeight }, nav.bottom + 4)`. With `shift` 0 the style string is exactly today's `calc(100% + 4px)`. The span's `bottom` is the tracked viewport `height` (state, set on every resize). The open list is `box-sizing: border-box` with `maxHeight = max(0, height - (nav.bottom + 4 + shift) - 4)` and `overflowY: auto`, so its last control can be scrolled into view, with or without a shift, whenever `maxHeight` is at least that control's height plus the list's 10 px of border and padding (34 px for a button at the 24 px `size.minTarget` floor); below that no claim is made (M4a round 1, A1 and A3; round 3, N3). | The fix text of F71: "open the list clear of a published block, as the Bridge and the room do". The first draft left the list unbounded: a shift accepted by the 120 px floor could put its lower controls below the window, and a height-only resize left the shift stale. |
| S3c-D11 | **F32 is measured first (M1), then fixed (Architect: the plan's mechanism does not fix it).** Publishing the camera's rect moves nothing on top of BRIDGE: the launcher reads no inset. If M1 confirms the cover: in `tl` and `tr` the camera indicator starts at `top: 44` and the screen indicator at 80 (one `STACK_STEP` down, as the hearing block, UH1), and the bottom corners are unchanged. The two indicators publish their union as `camera` (edge by corner), so the room, the Bridge and the Navigate list clear them. In the top corners the hearing block steps one further down: none 44, camera 80, screen or both 116. If M1 does not confirm it, nothing in 4.4's camera rows is built: UH-F6 is answered "measured, not reproduced", 6.9 and pins P1 to P4 are dropped, and L6 asserts the measured state. | UH-F6's own repair text ("start the camera and screen indicators below the navigation band too"). The indicators stay above everything (z 999), in the same corner, 36 px lower. No privacy signal is hidden. |
| S3c-D12 | **The camera fixture is the store, not a camera (Architect).** The isolated harness denies `getUserMedia` (`e2e/_helpers.ts:147-155`), so no real stream can start. The spec imports `/src/store/useCameraStore.ts` and `/src/store/useScreenStore.ts` in `page.evaluate`, as `consulted-evidence.spec.ts:286` does for `useStore`. These are allowed app assets (`_helpers.ts:213-223`; 3a's `assetPaths` includes `src`). It then sets `active`. The indicator reads nothing else to render (`CameraLiveIndicator.tsx:48-103`). Every use asserts that the indicator is visible with the expected `data-corner`, so a second module instance fails loudly rather than passing vacuously. | Answers the request's decision 2. The visible-indicator check is the guard 3b's build notes asked for (item 5: "so that it cannot pass vacuously"). |
| S3c-D13 | **F74.** `recordsRect({ w, h })`: `width = min(800, max(0, w - 16))`, `left = max(8, min(90, w - width - 8))`, `top = 90`, `height = min(640, max(0, h - 98))`. At 1440x1000 that is (90, 90, 800, 640), today's rect. Records updates on `resize`. Its top never moves, so it never meets the band. | "Bounded to the viewport". Section 26 drift 8: the roster the plan names as the model is not itself bounded. |
| S3c-D14 | **F69 refusal is silent.** A producer entry with any non-finite field is stored as absent (`null`) and notifies only if that changes the store. Nothing is logged. | A layout measurement is redone on the next render or resize, and a log on every frame would flood the console. This is the swallow tier, justified. |

**Captain conditions:** none. All of this is presentation inside #1360. No control is weakened: the privacy indicators keep z 999 and their corners. No authority changes, and no recorded Captain decision is reversed. **The ones he is most likely to overrule:** S3-D9 with S3c-D5 (a full-height room is about 44 px shorter), and S3c-D11 (CAMERA LIVE moves 36 px down in the top corners). Reverting either is one constant.

---

## 4. Contracts

### 4.1 `ui/src/layout/presentationState.ts` (new)

```ts
/* AD-1308 S3c (S3-D7, S2-D12): versioned presentation state, one key per consumer: `probos.<surface>.<name>.v<N>`.
 * A read never throws and returns a valid value; a write never throws and stores only a valid value. */
export interface PresentationSpec<T> {
  readonly key: string;
  /** Read when `key` holds no valid value (and copied to `key`); written beside `key` while the expand phase lasts. */
  readonly legacyKey?: string;
  /** The normalised value, or null when `raw` is not valid. */
  readonly validate: (raw: unknown) => T | null;
  readonly fallback: T;
}
export interface RoomSize { readonly w: number; readonly h: number }
/** Finite numbers, 280 <= w <= 7680 and 200 <= h <= 4320 (S3-D7); returns a new { w, h } with no other field. */
export function validRoomSize(raw: unknown): RoomSize | null;
export const ROOM_SIZE: PresentationSpec<RoomSize>;          // key 'probos.room.size.v1', legacyKey 'hxi_profile_panel_size', fallback { w: 420, h: 580 }
export const PRESENTATION_KEYS: readonly PresentationSpec<unknown>[];   // [ROOM_SIZE]
export function readPresentation<T>(spec: PresentationSpec<T>, storage?: Storage | null): T;
export function writePresentation<T>(spec: PresentationSpec<T>, value: T, storage?: Storage | null): boolean;
```

- `storage` defaults to `window.localStorage`, read inside `try`. If that throws, or `storage` is `null`, a read returns `fallback` and a write returns `false`.
- Every `getItem`, `JSON.parse` and `setItem` runs inside `try`. A `null` item, unparsable JSON or a validator `null` counts as absent.
- The rules are S3c-D2's. No function logs.

### 4.2 `components/profile/AgentProfilePanel.tsx`

- `:137-147` becomes `useState<RoomSize>(() => readPresentation(ROOM_SIZE))`. `:148-150` becomes `useEffect(() => { writePresentation(ROOM_SIZE, size); }, [size]);`.
- `:157`: `const insets = useInsets();` (with the other hooks), then `placeRoom({ size, pos, viewport, above: edgeRects(insets, 'top', ROOM_ABOVE), below: edgeRects(insets, 'bottom', ROOM_BELOW) })`. Here `ROOM_ABOVE = ['band', 'launcher', 'hearing', 'camera']` and `ROOM_BELOW = ['hearing', 'camera']` are module constants.
- Nothing else changes: the drag and resize handlers, `onFocus` on the root (3a section 27 item 1) and the lifecycle. Import `useInsets` and `edgeRects`, not `useIndicatorRect`.

### 4.3 `components/ui/indicatorInset.ts`

```ts
export interface IndicatorRect { top: number; bottom: number; left: number; right: number }   // unchanged
export const MIN_CLEARED_HEIGHT = 120;                                                          // unchanged
export type InsetProducer = 'band' | 'launcher' | 'hearing' | 'camera';
export const INSET_PRODUCERS: readonly InsetProducer[];   // ['band', 'launcher', 'hearing', 'camera']
export type InsetEdge = 'top' | 'bottom';
export interface InsetEntry { readonly edge: InsetEdge; readonly rect: IndicatorRect }
export type Insets = Readonly<Partial<Record<InsetProducer, InsetEntry>>>;
/** S3c-D4, S3c-D14 (F69): a non-finite field stores absence. Copies the entry; notifies only when the producer's entry changes. */
export function publishInset(producer: InsetProducer, entry: InsetEntry | null): void;
export function getInsets(): Insets;                  // the same object until a change
export function subscribeInsets(listener: () => void): () => void;
export function useInsets(): Insets;                  // useSyncExternalStore(subscribeInsets, getInsets, getInsets)
/** The rects of `producers` (in INSET_PRODUCERS order) whose entry has `edge`. */
export function edgeRects(insets: Insets, edge: InsetEdge, producers: readonly InsetProducer[]): IndicatorRect[];
export function clearanceBelow(rect, span, top, gap?): number;   // unchanged (indicatorInset.ts:42-52)
/** Pure twin: how far above `bottom` content must end to clear `rect` within the span (rect.top - gap); 0 without overlap;
 *  0 when span.top is given and less than MIN_CLEARED_HEIGHT would remain between span.top and the new bottom. */
export function clearanceAbove(rect: IndicatorRect | null, span: { left: number; right: number; top?: number }, bottom: number, gap?: number): number;
export function clearanceBelowAll(rects: readonly IndicatorRect[], span: { left: number; right: number; bottom?: number }, top: number, gap?: number): number;
export function clearanceAboveAll(rects: readonly IndicatorRect[], span: { left: number; right: number; top?: number }, bottom: number, gap?: number): number;
/** One producer hook: after every render, on window resize and when an observed element resizes, publish the union of the
 *  rendered elements' rects with `edge` (no rendered element: null); publish null on unmount only (a re-render's cleanup must not). */
export function useInsetProducer(producer: InsetProducer, edge: InsetEdge, elements: () => readonly (Element | null)[]): void;
```

- `useInsetProducer` is `HearingStatus.tsx:166-183` moved here unchanged in shape: one `useLayoutEffect` with no dependency array (measure, `ResizeObserver` when defined, `resize` listener, cleanup disconnects and removes), and one `useLayoutEffect(() => () => publishInset(producer, null), [])`.
- The union is the minimum `top` and `left` and the maximum `bottom` and `right`.
- **Removed:** `publishIndicatorRect`, `getIndicatorRect`, `subscribeIndicatorRect`, `useIndicatorRect`. Absence 4 lists every caller, and each one moves (4.2, 4.4, 4.6, 5.5).
- The file header says the module holds several producers, each with an edge, and that a bottom-corner block is now published (it used to say the opposite, `:1-3`).

### 4.4 The producers

| Producer | File | Change |
|---|---|---|
| `band` | `components/shell/ShipNav.tsx` | `useInsetProducer('band', 'top', () => [rootRef.current])`, with the other hooks. |
| `launcher` | `components/bridge/BridgeLauncher.tsx` | `const ref = useRef<HTMLButtonElement>(null)`; `ref={ref}` on the `Button` (`Button` takes `ref`, `ui/Button.tsx:66,71`); `useInsetProducer('launcher', 'top', () => [ref.current])`. Style, id and ARIA unchanged. |
| `hearing` | `components/perception/HearingStatus.tsx` | `:165-183` becomes `useInsetProducer('hearing', corner === 'tl' \|\| corner === 'tr' ? 'top' : 'bottom', () => [regionRef.current])`, above `:193`'s early return. Its comment `:165` and the file header (`:1-11`) say that every corner publishes. **F32 branch only:** `stackOffset` (`:41-44`) becomes `STACK_STEP * (slots + (top corner ? 1 : 0))`, and its comment (`:36-40`) says why (the camera indicators now start one step down). |
| `camera` | `components/perception/CameraLiveIndicator.tsx` | **F32 branch only.** `CORNER_STYLES.tl` and `.tr` (`:34-35`) get `top: 44`; the screen offset (`:116-120`) is unchanged, so SCREEN LIVE sits at 80. Add `cameraRef` and `screenRef` on the two `div`s (`:124`, `:388`) and `useInsetProducer('camera', top corner ? 'top' : 'bottom', () => [cameraRef.current, screenRef.current])` **above `:103`'s early return** (3a section 27 item 2: hooks above every early return). A comment on `CORNER_STYLES` says the top corners start below the band and BRIDGE (UH-F6). |

### 4.5 `components/profile/roomPlacement.ts`

```ts
export function placeRoom(input: {
  size: { w: number; h: number }; pos: { x: number; y: number }; viewport: { w: number; h: number };
  above?: readonly IndicatorRect[];   // the room starts below each it overlaps horizontally (the band, BRIDGE, top indicators)
  below?: readonly IndicatorRect[];   // the room ends above each it overlaps horizontally (bottom indicators, F68)
}): RoomPlacement;
```

`width`, `baseHeight`, `left` and `baseTop` are unchanged (`:13-16`). Then:
- `span = { left, right: left + width }`
- `top = max(baseTop, clearanceBelowAll(above ?? [], { ...span, bottom: viewport.h }, 0))`
- `fitted = max(0, min(baseHeight, viewport.h - top))`
- `height = max(0, fitted - clearanceAboveAll(below ?? [], { ...span, top }, top + fitted))`

With no rects, the result equals 2b's (6.6-7). The header comment says what is cleared.

### 4.6 `components/BridgePanel.tsx`

- `:279` becomes `const insets = useInsets();`, and `:292`'s dependency becomes `[open, insets]`.
- `:450-452`: with `span = { left: vw.w - Math.min(380, vw.w), right: vw.w }` and `F` the SHUTDOWN footer's height, `topClear = clearanceBelowAll(edgeRects(insets, 'top', BRIDGE_CLEARS), { ...span, bottom: vw.h - F }, headerBottom)` and `bottomClear = clearanceAboveAll(edgeRects(insets, 'bottom', BRIDGE_CLEARS), { ...span, top: headerBottom + topClear + F }, vw.h)`. Both are 0 while closed. The scroll area gets `marginTop: topClear`; the panel root gets `paddingBottom: bottomClear` (the baseline `vw.h` is right because the root spans the viewport). So the footer ends 8 px above the block, and the scroll area, the flex-1 space between the header and the footer, is at least `MIN_CLEARED_HEIGHT` tall whenever a clearance is applied. `F` is measured from a `footerRef` (the existing footer `div`, now `data-testid="bridge-footer"`, style unchanged) in the same layout effect and the same resize observer as `headerBottom`, with the same dependencies; it does not depend on either clearance, so there is no feedback. The top floor's `- F` is the same double subtraction in the other direction (it came in with 2b). (M4a round 1, A2.)
- `BRIDGE_CLEARS = ['hearing', 'camera']` (S3c-D8). The comment at `:287-289` names both edges.

### 4.7 `components/shell/ShipNav.tsx` (the list, F71, and the z, S3c-D7)

- `LIST_GAP = 4`, `LIST_MIN_WIDTH = 180` (module constants; `minWidth` at `:144` uses the second). Add `listRef` on the `ul`.
- `const insets = useInsets();`, `const [height, setHeight] = useState(readHeight)` beside `width` (`readHeight` is `readWidth`'s twin: the finite, non-negative `window.innerHeight`; the resize handler sets both; the rule that closes the list at 900 px or wider is unchanged), `const [listShift, setListShift] = useState(0);` and `const [listMaxHeight, setListMaxHeight] = useState<number | undefined>(undefined);`. A `useLayoutEffect` keyed on `[listShown, insets, width, height]`:
  - when not shown, `setListShift(0)` and `setListMaxHeight(undefined)`;
  - otherwise it reads the nav's and the list's rects, sets `listShift` per S3c-D10 (the span's bottom is `height`), with `LIST_CLEARS = ['hearing', 'camera']`, and sets `listMaxHeight = max(0, height - (nav.bottom + LIST_GAP + shift) - LIST_GAP)`.
  - Neither state is a dependency: both are this effect's outputs, and the nav's rect, which the effect reads, depends on neither (the list is absolutely positioned). (M4a round 1, A1 and A3.)
- The list's `top` is `` `calc(100% + ${LIST_GAP + listShift}px)` ``; its style gains `boxSizing: 'border-box', maxHeight: listMaxHeight, overflowY: 'auto', overflowX: 'hidden'` (`ui/index.html:14` already resets every element to `border-box`; the inline value makes `maxHeight` the outer height whatever the reset does).
- The nav's `zIndex` is `listShown ? z.menu : z.launcher`.
- Unchanged: 3a's ids (`navItemId`, `NAV_MORE_ID`, `:84`, `:130`), Escape, outside clicks, widths and the badge.

### 4.8 Ship's Records (F74)

- New `components/knowledge/recordsRect.ts`: `export function recordsRect(viewport: { w: number; h: number }): { left: number; top: number; width: number; height: number }` (S3c-D13). A non-finite or negative dimension counts as 0.
- `KnowledgeBrowserPanel.tsx`: a `viewport` state read from `innerWidth` and `innerHeight` (non-finite counts as 0), with a `resize` listener effect. Both sit **above `:78`'s `if (!open) return null`**, next to the lifecycle (`:69-76`). `:117-119` takes `recordsRect(viewport)`.
- Kept, as 3a built them: `ref`, `tabIndex={-1}`, `onKeyDown`, `onFocus` and `outline: 'none'` (`:110-127`), and the two header buttons (F101: not converted here).

### 4.9 `components/ui/tokens.ts`

`z` gains `menu: 35` after `overlay`, with the comment "a disclosure menu opened from a launcher, while open (AD-1308 S3c-D7)". The ordering pin in `tokens.test.ts:29-33` changes (P11).

### 4.10 What 3c consumes (M0 checks each; fail closed)

| Anchor (read at `38e630b7`) | Form |
|---|---|
| 2b inset module | `indicatorInset.ts:6,9,15-26,28-39,42-52` |
| 2b placement | `roomPlacement.ts:8-21`; its only production caller is `AgentProfilePanel.tsx:157` |
| Bridge | root `position: fixed; top: 0; right: 0; bottom: 0; zIndex: z.bridge` (`BridgePanel.tsx:376-384`); scroll area `:446-453` |
| Band and launcher | `ShipNav` `:109-118` (fixed at 12,12, `z.launcher`), list `:139-147`; `BridgeLauncher` `:21-31`; both rendered by `IntentSurface.tsx:1006,1016` |
| 3a on the files 3c edits | `ShipNav` ids (`:84`, `:130`); `KnowledgeBrowserPanel` lifecycle and root (`:69-78`, `:110-127`); `AgentProfilePanel` root `onFocus` (3a section 27 item 1) |
| Hearing block | `HearingStatus.tsx:25,29-34,41-51,165-183,193,205` |
| Camera indicators | `CameraLiveIndicator.tsx:33-38,103,114-120,124-130,387-393`; corner key `useCameraStore.ts:7,12-22` (default `tr`) |
| Size key | `AgentProfilePanel.tsx:137-150`; default `profilePanelPos` `{ x: 100, y: 100 }` (`useStore.ts:1671`) |
| Ports | 5201, 5203, 5205 and 5207 are taken (`ui/*.config.ts`); 5211 is reserved for 3d (plan `:103`). 3c uses **5209**. M0 re-greps. |

---

## 5. Implementation sections

### Section 1 (M1): the harness and the F32 measure
New: `ui/playwright.ad1308s3c.config.ts`, `ui/vite.ad1308s3c.config.ts`, and `ui/e2e/ad1308s3c-layout.spec.ts` holding only test **L0** (section 9). No `ui/src` change. Run L0 at the base and post its report on #1363 before M4 is delegated.

### Section 2 (M2): the versioned key
New: `layout/presentationState.ts` (4.1). Changed: `AgentProfilePanel.tsx`'s size only (4.2, first item), and pins P8 and P9. Tests 6.1, 6.2.

### Section 3 (M3): the module, the band, BRIDGE, the room and Records
Changed: `indicatorInset.ts` (4.3); `ShipNav.tsx` (the band producer and 4.7's `z` only; the list's shift is M4); `BridgeLauncher.tsx`; `HearingStatus.tsx` (moves to `useInsetProducer` with the **top-only** behaviour of today: edge `top` in `tl`/`tr` and `null` in a bottom corner, so M3 changes no behaviour of the block); `BridgePanel.tsx` (4.6, top only); `roomPlacement.ts` (4.5, `above` only); `AgentProfilePanel.tsx` (4.2, second item); `tokens.ts` (4.9); `recordsRect.ts` and `KnowledgeBrowserPanel.tsx` (4.8). Pins P5, P6, P7, P10 and P11. Tests 6.3, 6.4, 6.5-1 to 6.5-4, 6.6-1 to 6.6-7, 6.10, 6.11-1.

### Section 4 (M4): the indicators (F68, F71 and, per M1, F32)
Changed: `HearingStatus.tsx` (bottom edge); `roomPlacement.ts` (`below`); `BridgePanel.tsx` (bottom); `ShipNav.tsx` (the list's shift); with F32 confirmed, `CameraLiveIndicator.tsx` and `HearingStatus.tsx`'s `stackOffset`, and pins P1 to P4. Tests 6.5-5 to 6.5-9, 6.6-8 to 6.6-12, 6.7, 6.8, 6.9 (F32), 6.11-2 to 6.11-4.

### Section 5 (M5): the browser spec
Section 9 (L1 to L6 added to L0); the M5 runs of section 13.

### 5.5 Pin changes (update, never delete; record the reason inline as a comment on the case)

| # | File | Today | After | Reason |
|---|---|---|---|---|
| P1 | `HearingStatus.test.tsx:618-628` (`stacks_below_camera_indicator`) | camera `44px`, camera+screen `80px` | `80px`, `116px` | F32 branch (S3c-D11): CAMERA LIVE now starts at 44 in the top corners, so the block steps below it. |
| P2 | same, `:647` (`the_top_corners_start_below_the_navigation_band`) | `[[f,f,'44px'],[t,f,'44px'],[f,t,'80px'],[t,t,'80px']]` | `[[f,f,'44px'],[t,f,'80px'],[f,t,'116px'],[t,t,'116px']]` | same; bottoms (`:658`) unchanged |
| P3 | same, `:674`, `:676`, `:678` (`stacks_below_the_screen_indicator_too`) | `80px`, `80px`, `44px` | `116px`, `116px`, `80px` | same |
| P4 | same, `:682-683` (`follows the camera indicator corner`, the `tl`/`tr` rows' stacked value) | `top: '44px'` | `top: '80px'` | same; `bl`/`br` unchanged |
| P5 | `BridgePanel.clearance.ad1308s2b.test.tsx:8` | `import { publishIndicatorRect } from '../ui/indicatorInset'` | import `publishInset`; a local `const publishIndicatorRect = (rect: IndicatorRect \| null) => publishInset('hearing', rect && { edge: 'top', rect });` and reset in `beforeEach` and `afterEach` with `INSET_PRODUCERS.forEach(p => publishInset(p, null))`; no call or assertion changes | S3c-D4: the single-value API is gone; the hearing producer's top edge is what 2b published. |
| P6 | `HearingStatus.inset.ad1308s2b.test.tsx:18` | imports `getIndicatorRect`, `publishIndicatorRect` | local adapters: `getIndicatorRect = () => { const e = getInsets().hearing; return e?.edge === 'top' ? e.rect : null; }` and `publishIndicatorRect` as P5. In 6.4-4 (`:93-108`), a comment: "after S3c (F68) a bottom block publishes under edge `bottom` (6.7-1); this adapter reads the top edge, so null is still right." | same. **Note:** in M3 its assertions pass unchanged (the block is still top-only); in M4 they still pass because the adapter reads the top edge. |
| P7 | `roomPlacement.ad1308s2b.test.ts:52,60,67,84,94,100,101,115-117` | `indicator: X` | `above: [X]`, and `indicator: null` becomes `above: []` | 4.5: the input names the side; values and expectations unchanged. |
| P8 | `AgentProfilePanel.threadKeyed.test.tsx:151,170-171` and the AD-954a case `:344,387-388` | save and restore `hxi_profile_panel_size` only | also save, **remove before the case** and restore `probos.room.size.v1` (enumerate with `length` and `key(i)` if you list keys, F70) | Harness: a `.v1` written by one case's mount would otherwise survive into the next case and win over its seeded legacy value (S3c-D2). No assertion changes. |
| P9 | `AgentProfilePanel.avatarPlacement.test.tsx:81-82,108-109`; `AgentTelemetry.issue1370.test.tsx:107,128-129` | same | same as P8 | same |
| P10 | `e2e/conversation-viewport.spec.ts:1484` (inside `:1481-1486`) | `box.height ≈ min(stored, current.height)` | read the nav (`nav[aria-label="Ship navigation"]`) and `#bridge-launcher` boxes in the poll. For `oversized-saved`, `clear = max(nav bottom, launcher bottom) + 8`; for `clean`, `clear = 0`. Assert `box.height ≈ min(stored, current.height) - clear` and `box.y ≈ clear`. `:1483` and `:1485` unchanged. | S3-D9 with S3c-D5 and S3c-D6: an oversized room overlaps the band and BRIDGE, so it starts below them. The clean room sits at y 100 at all four viewports (`:402-407`) and is unaffected. |
| P11 | `components/ui/__tests__/tokens.test.ts:29-33` | `z` equals the seven keys; `ordered` has six | add `menu: 35`; `ordered` gains `z.menu` between `z.overlay` and `z.modal` | S3c-D7 |
| P12 | none else | | | Any other failure is a finding: stop and return it. |

P1 to P4 apply only if M1 confirms F32.

---

## 6. Vitest tests (named cases)

Each file restores everything it touches: the store, `innerWidth` and `innerHeight`, `localStorage` (enumerate keys with `length` and `key(i)`, F70) and every producer (`INSET_PRODUCERS.forEach(p => publishInset(p, null))`). Prototype stubs are restored in `afterEach` (#2034 F97, F98). jsdom has no layout, so rects come from `getBoundingClientRect` stubs scoped to `data-testid`, as `HearingStatus.inset.ad1308s2b.test.tsx:29-36` does.

### 6.1 `src/layout/__tests__/presentationState.ad1308s3c.test.ts` (12)
1. `a valid versioned value is returned and nothing is written`.
2. `with no versioned value, a valid legacy value is returned and copied to the versioned key; the legacy item is byte-identical`.
3. `an invalid legacy value (unparsable, null, a string number, out of range, non-finite) gives the fallback and writes nothing`.
4. `an invalid versioned value counts as absent: a valid legacy value replaces it`.
5. `a valid versioned value wins over a different legacy value, and the legacy item is untouched`.
6. `with neither key, the fallback is returned and nothing is written`.
7. `getItem that throws gives the fallback and never throws; a null or throwing storage does too`.
8. `a migration whose setItem throws still returns the legacy value`.
9. `a valid write stores identical JSON under both keys and returns true`.
10. `an invalid write stores nothing under either key and returns false`.
11. `a spec without a legacy key reads and writes only its own key`.
12. `validRoomSize accepts 280 to 7680 by 200 to 4320 inclusive, rejects 279, 7681, 199, 4321, NaN and Infinity, and returns only w and h`.

### 6.2 `src/components/profile/__tests__/AgentProfilePanel.size.ad1308s3c.test.tsx` (6)
1. `a legacy-only size is restored and migrated on mount; the legacy key keeps its value`.
2. `a versioned size is restored, and a different legacy value is ignored`.
3. `resizing writes the new size under both keys`.
4. `invalid stored values give 420x580 and the quarters mount`.
5. `a resize that ends below 280x200 (a 250x300 viewport) is not stored: both keys keep the previous value`.
6. `when localStorage throws on read and on write, the quarters mount at 420x580 and resizing does not throw`.

### 6.3 `src/components/ui/__tests__/indicatorInset.producers.ad1308s3c.test.ts` (8)
1. `producers are independent, and getInsets returns the same object until an entry changes`.
2. `an unchanged entry notifies nobody; a changed edge or rect notifies once`.
3. `F69: an entry with NaN or an infinite top, bottom, left or right is stored as absent`.
4. `F69: a non-finite entry replaces a finite one with absence and notifies once; a second non-finite entry notifies nobody`.
5. `edgeRects returns the rects of the named producers with that edge, in INSET_PRODUCERS order`.
6. `clearanceAbove is 0 without a rect or without overlap, bottom - (rect.top - gap) when overlapping, never negative`.
7. `clearanceAbove is 0 when less than MIN_CLEARED_HEIGHT would remain below span.top`.
8. `clearanceBelowAll and clearanceAboveAll take the largest clearance; an empty list is 0`.

### 6.4 `src/components/ui/__tests__/useInsetProducer.ad1308s3c.test.tsx` (4)
1. `it publishes the union of the rendered elements with the given edge on mount`.
2. `it republishes on window resize and when a re-render changes the edge`.
3. `with no rendered element it publishes null; unmount publishes null; a re-render publishes null at no point (count the notifications)`.
4. `a non-finite measured rect publishes absence`.

### 6.5 `src/components/shell/__tests__/ShipNav.inset.ad1308s3c.test.tsx` (11)
1. `the band publishes the nav's rect as band, edge top, and clears it on unmount`.
2. `opening the Navigate list does not change the published band rect`.
3. `BRIDGE publishes its rect as launcher, edge top` (renders `BridgeLauncher` alone).
4. `the nav is at z.launcher while the list is closed and at z.menu while it is shown`.
5. `below 900 px a top hearing rect over the list's span opens the list at calc(100% + 4 + shift px), shift = rect.bottom + 8 - (nav.bottom + 4)`.
6. `no rect, a bottom rect, or a top rect clear of the list's span leaves calc(100% + 4px)`.
7. `a shift that would leave less than MIN_CLEARED_HEIGHT keeps calc(100% + 4px)`.
8. `the open list follows a rect published while it is open, and clears a camera rect like a hearing rect`.
9. `the band's and BRIDGE's own rects do not move the list`.
10. `the shown list is bounded to the window and scrolls: maxHeight = innerHeight - (nav.bottom + 4 + shift) - 4` (nav bottom 36, list 180 wide, `innerHeight` 360, a top hearing rect with bottom 200 over the span: `top` `calc(100% + 172px)`, `maxHeight` `148px`, `overflowY` `auto`, `boxSizing` `border-box`; with no rect `calc(100% + 4px)` and `316px`). Added by M4a round 1 (A1).
11. `a height-only resize while the list is open re-runs the clearance` (nav bottom 36, hearing bottom 144, `innerHeight` 260: `calc(100% + 4px)` and `216px`, the shift of 112 refused because 108 px would remain; then `innerHeight` 800 and a `resize` event: `calc(100% + 116px)` and `644px`). Added by M4a round 1 (A3).

### 6.6 `src/components/profile/__tests__/roomPlacement.clearance.ad1308s3c.test.ts` (12)
1. `a room overlapping the band starts at band.bottom + 8 and is that much shorter; the size argument is not mutated`.
2. `a room clear of the band horizontally keeps top 0`.
3. `a room already below the band is unchanged`.
4. `a narrow full-height room at the right starts below BRIDGE's rect`.
5. `with several above rects the largest clearance wins`.
6. `the band is not cleared when less than MIN_CLEARED_HEIGHT would remain`.
7. `with no rects the result equals 2b's clamp (three rows from 6.3-6 of 2b)`.
8. `F68: a room reaching an overlapping bottom rect ends 8 px above it`.
9. `F68: a room ending above the bottom rect is unchanged`.
10. `F68: a bottom rect clear of the room horizontally changes nothing`.
11. `F68: the room keeps its height when less than MIN_CLEARED_HEIGHT would remain`.
12. `above and below together: top from above, the height reduced from below, and the floor measured from the new top`.

### 6.7 `src/components/perception/__tests__/HearingStatus.edges.ad1308s3c.test.tsx` (4)
1. `a block in bl publishes its rect as hearing, edge bottom`.
2. `moving the block bl, tr, br switches the edge bottom, top, bottom`.
3. `unmount publishes null in a bottom corner`.
4. `a bottom-corner block that renders nothing publishes null`.

### 6.8 `src/components/__tests__/BridgePanel.edges.ad1308s3c.test.tsx` (7)
1. `a bottom rect over the open panel gives the panel root paddingBottom = innerHeight - (rect.top - 8), and the scroll area no marginBottom`.
2. `a bottom rect clear of the panel horizontally gives paddingBottom 0`.
3. `paddingBottom is 0 when less than MIN_CLEARED_HEIGHT would remain for the scroll area between the cleared top and the footer`.
4. `top and bottom rects together set marginTop on the scroll area and paddingBottom on the root`.
5. `band and launcher rects move neither the margin nor the padding; a camera top rect is cleared like the hearing rect`.
6. `the bottom floor counts the footer` (header bottom 60, `bridge-footer` stubbed at height 50, `innerHeight` 800: a bottom rect at top 237 gives `paddingBottom` 0px, at top 238 gives 570px; the old formula accepts 237). Added by M4a round 1 (A2).
7. `the top floor counts the footer` (same stubs: a top rect at bottom 623 gives `marginTop` 0px, at bottom 622 gives 570px). Added by M4a round 1 (A2).

### 6.9 `src/components/perception/__tests__/CameraLiveIndicator.inset.ad1308s3c.test.tsx` (5; F32 branch only)
1. `in tl and tr CAMERA LIVE starts at 44 and SCREEN LIVE at 80`.
2. `in bl and br they stay at bottom 8 and 44`.
3. `the indicators publish their union as camera with the corner's edge; cycling the corner switches the edge`.
4. `with neither live it publishes null; unmount publishes null`.
5. `rendered together, the hearing block in a top corner sits at 44, 80 with the camera, 116 with the screen; bottom corners unchanged`.

### 6.10 `src/components/knowledge/__tests__/recordsRect.ad1308s3c.test.tsx` (6)
1. `at 1440x1000 Ship's Records keeps 90, 90, 800, 640`.
2. `at 390x844 it is 8, 90, 374, 640 and its right edge is inside the window`.
3. `at 768x1024 it is 8, 90, 752, 640`.
4. `at 390x500 the height is 402`.
5. `a zero, negative or non-finite viewport gives finite non-negative values`.
6. `the panel follows a window resize and removes its listener on unmount`.

### 6.11 `src/__tests__/layoutCrossing.ad1308s3c.test.tsx` (4, crossing; real components, rect stubs only)
1. `an oversized legacy size, the real ShipNav and the real quarters: the size migrates, the band publishes, and the room starts below the band`.
2. `the real hearing block in bl and the real Bridge: the Bridge's column (scroll area and SHUTDOWN footer) ends above the block` (asserts the root's `paddingBottom`).
3. `the real hearing block in tl and the real ShipNav below 900 px: the open list starts below the block`.
4. `F32 branch: the real CameraLiveIndicator live in tr, the real hearing block and the quarters: the room starts below the lowest of band, camera and hearing`. Without the F32 branch, this case renders the hearing block and BRIDGE instead.

**Count:** 12 + 6 + 8 + 4 + 11 + 12 + 4 + 7 + 5 + 6 + 4 = **79** (74 without 6.9); 75 and 70 at the first draft, before the M4a round-1 repair added 6.5-10, 6.5-11, 6.8-6 and 6.8-7.

---

## 7. What jsdom proves and what only a browser proves

| Property | jsdom | Browser (section 9) |
|---|---|---|
| Migration, validation, dual write, no throw | yes (6.1, 6.2) | L2 (a real reload) |
| The band and BRIDGE clear a full-height room | arithmetic with stubbed rects (6.6, 6.11-1) | L1: real geometry, hit tests and `z` |
| The list above the room | the `z` value (6.5-4) | L1 at w390 and w768 (hit tests on list items) |
| Records in the window | arithmetic (6.10) | L3 |
| Bottom block vs the Bridge and composer | arithmetic (6.6, 6.8, 6.11-2) | L4 |
| Top-left block vs the list | arithmetic (6.5, 6.11-3) | L5 |
| Camera vs BRIDGE and the band | styles (6.9) | L0 measures; L6 asserts |

---

## 8. Hazards

- **Hooks above every early return** (3a section 27 item 2; 3b's build). These are `useInsetProducer` in `CameraLiveIndicator` (its return at `:103`) and the viewport state and effect in `KnowledgeBrowserPanel` (its return at `:78`).
- **The snapshot must be stable.** `getInsets()` returns the stored object until a change; `edgeRects` builds new arrays, but only inside render, never as the snapshot.
- **No render loop.** ShipNav's list effect sets state only to a computed number; React bails out on an equal value. Its dependencies do not include `listShift`.
- **jsdom zero rects.** Without a stub, every producer publishes `{0,0,0,0}`. That overlaps no span with `left > 0`, but a span with `left: 0` (an oversized room) has `rect.right (0) > span.left (0)` false. So no clearance, which is right. Tests that need a rect stub it.
- **Vitest shares one `localStorage` per file.** P8 and P9 exist for this reason. Any new case that seeds the legacy key removes `probos.room.size.v1` first.
- **Three browser rows are measured as they stand, not assumed:** the band's bottom (3a measured it at most 40), the BRIDGE launcher's bottom, and the hearing block's height. The spec reads them live and never hard-codes 36 or 44.
- **Specs that seed the legacy key** (`room-attachments.spec.ts:27`, `group-reply-identity.spec.ts:154`, `crew-session-live-refresh.spec.ts:178`) proxy to the vessel and are not run here. They seed through `addInitScript` in a fresh context, so the migration path serves them. Their values are within S3-D7's range for every viewport at least 360x320.
- **F35a.** `issue1369`'s known failure at `conversation-viewport.spec.ts:387` is the denied-call list; 3c adds no HTTP read.

---

## 9. The browser spec (`ui/e2e/ad1308s3c-layout.spec.ts`)

**Config pair.** `ui/playwright.ad1308s3c.config.ts` and `ui/vite.ad1308s3c.config.ts` are cloned byte for byte from 3a's pair (`playwright.ad1308s3a.config.ts`, `vite.ad1308s3a.config.ts`), except for:
- env `PROBOS_AD1308S3C_PORT`, default **5209**, and its error text;
- `testMatch: 'ad1308s3c-layout.spec.ts'`; `outputDir: './test-results/ad1308s3c'`; the vite config name in `webServer.command`.

Kept: projects `w390` (390x844), `w768` (768x1024) and `w1440` (1440x1000), `isMobile: false`, `hasTouch: false`; `workers: 1`, `retries: 0`, `reuseExistingServer: false`, `serviceWorkers: 'block'`, `permissions: []`; the vite pair's `strictPort: true` and `proxy: {}`.

**Setup.** Copy 3a's built spec (`e2e/ad1308s3a-lifecycle.spec.ts`):
- `assetPaths()` `:79`, `missingDependencyFiles()` `:97` in the warm-up `beforeAll`;
- `fixtures()` `:150`; its hearing key answers `() => hearingNow`, as 2b's `:167` does, with 2b's `hearingCrew` (`ad1308s2b-band.spec.ts:128`) and `emptyHearing` (`:149`);
- `reportOnly` `:203`, `openApp` `:285`, `openAlphaByPalette` `:307`, `bandBoxes` `:317`, `openNavigate` `:382`, `openFromBand` `:429`.

The corner is seeded with `localStorage.setItem('probos.camera.indicator_corner', …)` before load (2b `:425`). The camera fixture is S3c-D12's. Add fixture keys only from `evidence.deniedHttp`, never a prefix. After every test, `escapedHttp`, `escapedSockets` and `browserErrors` are each `[]`. Every measurement is also attached as report-only.

- **L0. `F32 measure: a live camera indicator in each top corner, against BRIDGE and the band (report-only)`** (M1, at the base, and kept unchanged in the final spec). For `tr` and then `tl`, set the camera live through the store module, then the screen too:
  - assert that `camera-live-indicator` is visible with that `data-corner` (the fixture guard), and that `screen-live-indicator` is visible;
  - report both rects, `#bridge-launcher`'s rect, every band control's rect, their intersections, and for each control whether `elementFromPoint` at its centre is that control or inside it.

  **F32 is confirmed** if, at any width, BRIDGE's centre or any band control's centre hits an indicator.
- **L1. `an oversized stored room starts below the band and BRIDGE, and every band control and Navigate item is hit-testable`.**
  - Seed `hxi_profile_panel_size` `{2400,1600}` and open Alpha.
  - The room's top is within 1 px of `max(nav bottom, launcher bottom) + 8`, and its bottom is at most `innerHeight`.
  - Every band control and BRIDGE passes a centre hit test.
  - At w390 and w768, open Navigate: every list item passes a centre hit test over the room (S3c-D7).
  - Report only: the Bridge open at each width, and whether the band's controls still pass the hit test (F118).
- **L2. `a legacy room size migrates, survives reloads, and the legacy key keeps the latest size`.**
  - After `openApp`, `page.evaluate` sets the legacy key to `{"w":700,"h":500}`. Remove `.v1` if it is present, then reload and open Alpha.
  - The room is `min(700, innerWidth)` x `min(500, innerHeight)`. `.v1` equals the legacy JSON and the legacy key is unchanged.
  - Reload again: the same.
  - Drag `Resize panel` by (-40, -40): both keys hold the same new value. That legacy value is what an older build reads (`AgentProfilePanel.tsx:139-143` at `38e630b7`).
- **L3. `Ship's Records' Close is on screen at every width`.**
  - Open Knowledge from the band. The panel's box and `knowledge-close`'s box lie inside the window, and `knowledge-close` passes a centre hit test.
  - At w1440 the panel is (90, 90, 800, 640) within 1 px.
- **L4. `a bottom-corner hearing block covers neither the Bridge's last row nor the composer`.**
  - Corner `bl`, then `br`, with `hearingCrew`.
  - Open the Bridge. Where the block overlaps `bridge-scroll` horizontally, `bridge-scroll`'s bottom is at most the block's top. The same for `bridge-footer`: its bottom is at most the block's top, and its SHUTDOWN button passes a centre hit test (M4a round 1, A2).
  - Open Alpha with `{2400,1600}`: where the block overlaps the room horizontally, the composer (`input[placeholder="Message..."]`) and `Resize panel` lie above the block's top, and the composer passes a centre hit test.
  - Report which corner and width overlapped.
- **L5. `a top-left hearing block does not cover the open Navigate list`** (w390 and w768; skipped at w1440 by design).
  - Corner `tl`, `hearingCrew`. Open Navigate.
  - The list's top is at least the block's bottom + 8 - 1, and every list item passes a centre hit test.
  - The assertion must not pass vacuously: first assert that the block's box intersects the list's horizontal span.
  - Two short-window phases run first, on the same test (M4a round 1, A1 and A3). **Refusal and resize:** measure the block's bottom `Bb` with the list closed. Set the viewport height to `Bb + 108` and open Navigate: assert that the shift was refused (the list's top is less than `Bb`, so the phase cannot pass vacuously) and that the list's box bottom is at most the window's height. Then, without closing the list, set the viewport back to the project's height: the assertions above run on that same open list, which proves that a height-only resize re-runs the clearance. **Overflow:** with the list closed again, put the main viewer off the canvas (choose Work), so that the list also holds the View tabs and is taller than the space left. Set the viewport height to `Bb + 8 + 130` (the shift is accepted: 130 px remain, over the 120 floor) and open Navigate: assert that the list's top is at least `Bb + 8 - 1`, that its box bottom is at most the window's height, that its `scrollHeight` exceeds its `clientHeight` (the premise: the content overflows its bound, which a list without `maxHeight` would let out of the window), and that its last row's control, scrolled into view, lies inside the window and passes a centre hit test, all before the viewport is restored.
- **L6. `a live camera indicator covers neither BRIDGE nor the band, and the hearing block sits below it`.**
  - Corners `tr` and `tl`, camera and screen live (S3c-D12), `hearingCrew`.
  - BRIDGE and every band control pass a centre hit test.
  - No two of the camera, screen and hearing boxes intersect.
  - Without the F32 branch, this is the measured state that M1 recorded.

Expected: L0 to L4 and L6 in three projects, and L5 in two, so 20 runs pass and 1 is skipped by design. Screenshots are not committed.

---

## 10. Proof that nothing else moved

**On screen:** a full-height room starts below the band and BRIDGE; the Navigate list paints above it; Records fits the window; the indicators clear the Bridge, the composer and the list; CAMERA LIVE starts below the band (F32 branch).

**Unchanged, and shown by:**
- every existing test except the pins of 5.5;
- 2a's, 2b's, 2c's, 3a's and 3b's suites (`*.ad1308s2*.test.*`, `*.ad1308s3a.test.*`, `*.ad1308s3b.test.*`);
- the isolated configs `ad1308s3b`, `ad1308s3a`, `ad1308s2c`, `ad1308s2b`, `ad1308s2`, `ad1308`, `ad1202`, `ad1207` and `issue1369`, run in M5. `issue1369`'s only failure stays its known baseline at `:387` (F35a); its DM matrix (`:1398`) passes with P10.

---

## 11. What does not change (do not build)

- `navigation/*`, `App.tsx`, `IntentSurface.tsx`, `CompactApp.tsx`, `MobileShell.tsx`, `ThreadSidebar.tsx`, `ChatsPanel.tsx`, `CrewRosterPanel.tsx`, `WardRoomPanel.tsx`, `ViewSwitcher.tsx`, `overlay.ts`, `navAnchors.ts`, `CameraPreviewPanel.tsx`, `useCameraStore.ts`, `useScreenStore.ts`, `useStore.ts`.
- Every other persisted key (plan section 6, S3-D8). No reset (F81). No contract phase: the legacy key is still read and written (F121).
- Records' header buttons (F101), the Bridge's header, the room's drag and resize handlers, the indicators' z (999) and corners, and `profilePanelPos`.
- `desktop/` and every backend file. No store field, dependency, CSS file or HTTP route.

---

## 12. Data honesty

Layout only. A stored size is used only if it is valid, and the legacy value is never rewritten from anything but the current size. The privacy indicators move but are never hidden or reordered under other content.

---

## 13. Milestones (each a bounded Builder delegation)

Run everything from `ui/` in the build worktree. Never use `D:\ProbOS\ui`, never `--outDir`, never the default `playwright.config.ts` (#2034 F56). Run `npm ci` and Playwright only when the orchestrator says the host is free. Run `npx tsc -b` after every milestone.

| M | Builds | Focused gate (new + immediate consumers) |
|---|---|---|
| M0 | nothing | Re-run section 25's commands at the build base. Every row of 4.10, every anchor of section 1 and every "Today" cell of 5.5 must hold, or stop and return the drift. `git diff --stat 38e630b7 HEAD -- ui` may list only files outside 3c's footprint (sections 4 and 5.5), or each moved anchor is re-read and reported. |
| M1 | Section 1 | `npx playwright test -c playwright.ad1308s3c.config.ts` (L0 only, three runs) at the base `ui/src`. Post the report on #1363 and state "F32 confirmed" or "not confirmed" against L0's rule. **M4's F32 rows are built only on "confirmed".** |
| M2 | Section 2 | 6.1, 6.2; `AgentProfilePanel.threadKeyed.test.tsx` (P8), `AgentProfilePanel.avatarPlacement.test.tsx` and `AgentTelemetry.issue1370.test.tsx` (P9), every other `AgentProfilePanel.*.test.tsx` |
| M3 | Section 3 | 6.3, 6.4, 6.5-1 to 6.5-4, 6.6-1 to 6.6-7, 6.10, 6.11-1; `roomPlacement.ad1308s2b.test.ts` (P7), `BridgePanel.clearance.ad1308s2b.test.tsx` (P5), `HearingStatus.inset.ad1308s2b.test.tsx` (P6), `HearingStatus.test.tsx`, `tokens.test.ts` (P11), `ShipNav.ad1308s2b.test.tsx`, `navAnchors.ad1308s3a.test.tsx`, `BridgeShell.ad1202.test.tsx`, `Ad562KnowledgeBrowserPanel.test.tsx`, `KnowledgeBrowserPanel.lifecycle.ad1308s3a.test.tsx`, `AgentProfilePanel.*.test.tsx`, `App.bf710.test.tsx` |
| M4 | Section 4 | 6.5-5 to 6.5-11, 6.6-8 to 6.6-12, 6.7, 6.8, 6.9 (F32), 6.11-2 to 6.11-4; `HearingStatus.test.tsx` (P1 to P4 with F32), `HearingStatus.inset.ad1308s2b.test.tsx`, `CameraLiveIndicator*.test.tsx` (five files, unchanged), `BridgePanel.clearance.ad1308s2b.test.tsx`, `roomPlacement.ad1308s2b.test.ts`, `ShipNav.ad1308s2b.test.tsx`, `escapeLayers.ad1308s3a.test.tsx` |
| M5 | Section 5 | `npx playwright test -c playwright.ad1308s3c.config.ts` (21 runs). Then, on the final code: `ad1308s3b`, `ad1308s3a`, `ad1308s2c`, `ad1308s2b`, `ad1308s2`, `ad1308`, `ad1202`, `ad1207`, `issue1369` (P10). Then section 14's browser mutants, and `npm run build` into the build worktree's `ui/dist` only. |

---

## 14. Mutation table (run once against the M5 tree; that run is the campaign of record: record the base tree and each mutated file's sha256, and which rows to rerun if a file differs)

| # | File | Mutation | Must fail |
|---|---|---|---|
| 1 | `presentationState.ts` | the legacy key is read before the versioned one | 6.1-5, 6.2-2 |
| 2 | same | migration does not write the versioned key | 6.1-2, 6.2-1 |
| 3 | same | an invalid versioned value returns the fallback without trying the legacy key | 6.1-4 |
| 4 | same | the validator's upper bounds removed | 6.1-12 |
| 5 | same | a write stores only the versioned key | 6.1-9, 6.2-3 |
| 6 | same | a write skips validation | 6.1-10, 6.2-5 |
| 7 | same | `getItem` outside `try` | 6.1-7, 6.2-6 |
| 8 | `AgentProfilePanel.tsx` | the size read restored to `:137-147` as at `38e630b7` | 6.2-2 |
| 9 | same | `ROOM_ABOVE` without `band` | 6.11-1 |
| 10 | `indicatorInset.ts` | non-finite rects accepted | 6.3-3, 6.3-4, 6.4-4 |
| 11 | same | an unchanged entry notifies | 6.3-2 |
| 12 | same | `edgeRects` ignores the edge | 6.3-5, 6.5-6 |
| 13 | same | `clearanceAbove` without its floor | 6.3-7, 6.6-11 |
| 14 | same | `useInsetProducer` publishes null in the per-render cleanup | 6.4-3 |
| 15 | `ShipNav.tsx` | the band producer removed | 6.5-1, 6.11-1 |
| 16 | same | `zIndex` stays `z.launcher` while the list is shown | 6.5-4 |
| 17 | same | the list ignores the insets | 6.5-5, 6.11-3 |
| 18 | same | `LIST_CLEARS` includes `band` and `launcher` | 6.5-9 |
| 19 | `BridgeLauncher.tsx` | the producer removed | 6.5-3 |
| 20 | `roomPlacement.ts` | only the first `above` rect is cleared | 6.6-5 |
| 21 | same | `below` ignored | 6.6-8, 6.6-12 |
| 22 | `BridgePanel.tsx` | no `paddingBottom` on the panel root | 6.8-1, 6.11-2 |
| 23 | same | the Bridge also clears `band` | 6.8-5 |
| 24 | `HearingStatus.tsx` | a bottom corner publishes null (2b's rule) | 6.7-1, 6.11-2 |
| 25 | same | the edge is always `top` | 6.7-2 |
| 26 | `CameraLiveIndicator.tsx` (F32) | top corners back to `top: 8` | 6.9-1 |
| 27 | same | the producer removed | 6.9-3, 6.11-4 |
| 28 | `HearingStatus.tsx` (F32) | `stackOffset` not stepped for the camera | 6.9-5 |
| 29 | `recordsRect.ts` | width not bounded | 6.10-2, 6.10-3 |
| 30 | `KnowledgeBrowserPanel.tsx` | no resize listener | 6.10-6 |
| 31 | `BridgePanel.tsx` | the bottom floor without `footerHeight` | 6.8-6 |
| 32 | same | the top floor without `footerHeight` | 6.8-7 |
| 33 | `ShipNav.tsx` | no `maxHeight` on the list | 6.5-10 |
| 34 | same | `height` missing from the effect's dependencies, or not set on resize | 6.5-11 |
| B1 | `ShipNav.tsx` | the band producer removed | L1 |
| B2 | same | `zIndex` stays `z.launcher` | L1 at w390 and w768 |
| B3 | `presentationState.ts` | no legacy write | L2 |
| B4 | `KnowledgeBrowserPanel.tsx` | the fixed 800x640 rect restored | L3 at w390 and w768 |
| B5 | `HearingStatus.tsx` | bottom corners publish null | L4 |
| B6 | `ShipNav.tsx` | the list ignores the insets | L5 |
| B7 | `CameraLiveIndicator.tsx` (F32) | top corners back to `top: 8` | L6 |
| B8 | `BridgePanel.tsx` | the M4a round-1 shape: `marginBottom` on the scroll area instead of `paddingBottom` on the root | L4 (the footer assertion) |
| B9 | `ShipNav.tsx` | `height` missing from the effect's dependencies | L5 after the resize phase at w390 and w768 |

Rows 26 to 28 and B7 run only on the F32 branch. Rows 31 to 34, B8 and B9 were added by the M4a round-1 repair. Every browser row names the projects where it must fail. A row that survives is either explained as an equivalent (with the evidence) or becomes a pin.

---

## 15. Section audit (the Builder fills the evidence column)

| Section | Milestone | Evidence |
|---|---|---|
| 1 harness and measure | M1 | L0 report on #1363; the F32 verdict |
| 2 versioned key | M2 | 6.1 (12), 6.2 (6), P8, P9; rows 1 to 8 |
| 3 module, band, BRIDGE, room, Records | M3 | 6.3 (8), 6.4 (4), 6.5-1 to 4, 6.6-1 to 7, 6.10 (6), 6.11-1; P5, P6, P7, P10, P11; rows 9 to 20, 29, 30 |
| 4 indicators | M4 | 6.5-5 to 11, 6.6-8 to 12, 6.7 (4), 6.8 (7), 6.9 (5, F32), 6.11-2 to 4; P1 to P4 (F32); rows 21 to 28, 31 to 34 |
| 5 browser | M5 | 21 runs; nine other configs; B1 to B9 |

---

## 16. Dependencies

- 3a and 3b are merged (`38e630b7`). 3d follows 3c, because it edits `AgentProfilePanel.tsx`.
- The gate, the PR and the merge follow `.github/agents/orchestrator.agent.md` (**Gate, Batch and Push**, **Selected gate**, **Nightly merge freeze**).

---

## 17. Tracking

**`PROGRESS.md`:**

```markdown
**AD-1308 slice 3c (2026-MM-DD), #1363 -- the layout remembers, and nothing covers the way out; UI only.**
- The quarters' size is the first versioned key (`probos.room.size.v1`), migrated from `hxi_profile_panel_size`, which is still written (rollback).
- A full-height room starts below the band and BRIDGE; the Navigate list opens above it; Ship's Records fits the window (F31, F74).
- The hearing block in any corner and the camera indicators clear the Bridge, the composer, the Navigate list, the band and BRIDGE (F68, F69, F71, F32 <confirmed | measured, not reproduced>).
- Not claimed: screen readers, touch, Safari and Firefox were not tested; no layout reset (F81).
```

**`DECISIONS.md`:** a standalone, newest-first entry "AD-1308 slice 3c" with S3c-D2, D3, D5 to D7, D11 and D12, each one the Architect decided marked as such.

**#2034:** tick F31, F68, F69, F71 and F74 with their evidence; add F118 to F121 (section 22) in a new comment, with a duplicate search. **#1990:** tick UH-F6, or answer it with L0's report. **Ledger:** regenerate, then `--check`. **`roadmap.md`:** nothing.

---

## 18. Acceptance criteria

0. M0 passes, and M1's F32 verdict is posted before M4 starts.
1. Every milestone's focused list is green and `npx tsc -b` is clean.
2. Only the pins of 5.5 change, each with its inline reason.
3. The 3c config passes 20 runs (1 skipped by design) with the escape arrays and browser errors empty. The nine other configs of M5 pass, `issue1369` failing only at `:387` (F35a).
4. An oversized saved room leaves every band control, BRIDGE and every Navigate item hit-testable (L1).
5. The saved size survives a reload, and the legacy key holds the latest size (L2).
6. Records' ✕ is on screen at 390, 768 and 1440 (L3).
7. No bottom-corner block covers the Bridge's scroll area, its SHUTDOWN footer or the composer (L4). No top-left block covers the open list, and the open list's last control can be scrolled into view in a short window (L5). No camera indicator covers BRIDGE or the band (L6).
8. Every mutant of section 14 fails a named test, or its survival is explained.
9. `npm run build` writes only the build worktree's `ui/dist`. `scripts/gen_ad_ledger.py --check` passes.
10. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

---

## 19. Review brief (paste to the Diff Reviewer)

> **Change.** AD-1308 slice 3c, UI only. A versioned presentation-state module (`layout/presentationState.ts`) with one key, the quarters' size, migrated from `hxi_profile_panel_size` and dual-written. `indicatorInset.ts` holds named producers with an edge and refuses non-finite rects. Producers are the band, BRIDGE, the hearing block (every corner) and, if M1 confirmed F32, the camera indicators (moved one step down in the top corners). The room, the Bridge and the Navigate list clear them. The nav paints at `z.menu` while its list is open. Ship's Records is bounded to the viewport. Contract: `prompts/ad-1308-s3c-the-layout-remembers-and-nothing-covers-the-way-out.md`.
>
> **Properties.**
> 1. `readPresentation` and `writePresentation` never throw. A read never returns an invalid value. A write stores only a valid value, under both keys with identical JSON. The legacy key is never removed.
> 2. `getInsets()` returns the same object until a producer's entry changes. A non-finite field stores absence. Every producer publishes null on unmount and at no other time without a change.
> 3. With no producer entries, `placeRoom`, the Bridge's margins and the list's `top` equal their values at `38e630b7`.
> 4. The Bridge clears only `hearing` and `camera`. The list clears only `hearing` and `camera`. The room clears all four producers above and the two indicators below.
> 5. Every hook added to `CameraLiveIndicator` and `KnowledgeBrowserPanel` sits above their early returns.
> 6. 3a's ids, lifecycle, `onFocus` and `outline: 'none'` on the files 3c edits are unchanged.
> 7. The browser config cannot reach a backend (port 5209, `proxy: {}`, escapes empty). The camera fixture asserts that it took effect.
>
> **Consumers.** `AgentProfilePanel`; `BridgePanel`; `ShipNav`'s tests, 2b's band spec and 3a's lifecycle spec; `tokens.test.ts`; `conversation-viewport.spec.ts`'s DM matrix (`:1398`, P10); the 2b inset, placement and clearance tests (P5 to P7); `HearingStatus.test.tsx` (P1 to P4); the five `CameraLiveIndicator*.test.tsx` files; an older `ui/dist` reading `hxi_profile_panel_size` (rollback).
>
> **Live probes.** None.

---

## 20. The Captain's live check (after he rebuilds `ui/dist`; no restart; about five minutes)

1. Hard-refresh (Ctrl+F5).
2. Open a crew member's quarters and drag the resize grip to the bottom-right corner of the screen, then drag the title bar to the top. The quarters stop just below the band: Crew, Conversations and BRIDGE stay visible and clickable.
3. Reload: the quarters keep that size.
4. Make the window narrower than 900 px and click **Navigate**: the list opens on top of the quarters.
5. Choose **Knowledge**: Ship's Records fits the window and its ✕ is visible.
6. Start the camera (Settings, Perception). CAMERA LIVE sits below BRIDGE, not on it. Press its move control until it is in the bottom-left. Open the Bridge: its last section is not under the hearing block. Open the quarters: the message box is not under it.

---

## 21. PR text rules

Subject without `AD-`/`BF-` and without close, fix or resolve, for example: `HXI: the layout remembers, and nothing covers the way out (slice 3c)`. Body:
- UI only; rebuild `ui/dist`, no restart;
- the one new key and that the old one is still written;
- M1's F32 verdict;
- review rounds, `Size findings: <n>`, and the broad gate's label and kind per **Selected gate**;
- it ends with `Refs #1363.`

Before the merge the orchestrator runs `scripts/nightly_status.py --check-merge`.

---

## 22. Follow-ups

3c closes F31, F68, F69, F71, F74 and S2-D12's first key, and closes or answers #1990 UH-F6 (F32). New rows, to be filed on #2034 after the merge with a duplicate search:

| # | Finding | Evidence | Owner |
|---|---|---|---|
| F118 | The open Bridge covers the band below about 600 px: it is full height at `z.bridge` (26), above `z.launcher` (25), and `min(380, vw)` wide. | `BridgePanel.tsx:376-384`; `tokens.ts:30`; L1's report-only step | a later AD-1308 cut |
| F119 | After a rollback and a re-upgrade, a size changed on the older build is ignored, because the valid versioned value wins (S3c-D2). | 6.1-5 | the contract-phase cleanup slice |
| F120 | A room size below 280x200 (written only when less space than that remains) is no longer restored (S3c-D3). | `AgentProfilePanel.tsx:326-330`; 6.2-5 | accepted; revisit if the Captain reports it |
| F121 | The contract phase: stop reading and writing `hxi_profile_panel_size` once no supported build reads it. | S3-D7 | the cleanup slice |

Not worsened: F101 (Records' header buttons are untouched), F102, F77.

---

## 23. Prior Art and Blind Spots

Date used for the overdue checks: **2026-12-06**.

| Source | Decision | Reason |
|---|---|---|
| Plan section 10 (Zustand `persist` `version` and `migrate`; expand/contract) | **Adapt**, as the plan did | The version lives in the key; the migration is per key; the dual write is the expand phase (S3c-D2). |
| [Schema migration: dual write and dual read](https://en.wikipedia.org/wiki/Schema_migration); [the rollback compatibility problem](https://juntao.substack.com/p/the-hidden-compatibility-problem); [`@jmondi/browser-storage`: legacy key kept if the write fails, idempotent migration](https://jsr.io/@jmondi/browser-storage/2.2.0/README.md) | **Adopt** | Keep the legacy key readable and unchanged until rollback is no longer supported; make migration idempotent; a failed write leaves the legacy value. 6.1-2, 6.1-8 and L2 pin each. |
| [Android `WindowInsets.getInsets(typeMask)`](https://developer.android.com/reference/androidx/core/view/WindowInsetsCompat) | **Adapt** | Insets come from named sources (system bars, display cutout), and each consumer asks for the union of the types it must avoid. `edgeRects(insets, edge, producers)` is that shape: the room, the Bridge and the list each name their own set (S3c-D8, S3c-D10). |
| [The top layer and the Popover API](https://developer.chrome.com/blog/what-is-the-top-layer) | **Considered, deferred** | It is the platform's answer to "a menu above every stacking context", but it changes `Disclosure` (1a) and its focus handling. One token while open is enough for 3c (S3c-D7). |
| `docs/research/` | **Considered** | No study covers persisted layout or overlay clearance. |
| `docs/research/reference-projects.md`: MCP Apps (2026-04-08, overdue), AG-UI (never) | **Considered, deferred** | Neither is about layout or persisted presentation state. No row examined, none updated. |

**Blind spots named:**
- Vitest's shared `localStorage` within a file (P8, P9).
- The resize handle writing sizes below S3-D7's floor (S3c-D3).
- The open list under a room that starts below the band (S3c-D7).
- BRIDGE under a full-height room at the right (S3c-D6).
- The Bridge over the band at narrow widths (F118).
- The re-upgrade staleness (F119).
- The camera fixture's module identity (S3c-D12).
- jsdom's zero rects (section 8).
- F32's plan mechanism not fixing F32 (S3c-D11).

---

## 24. Risks not closed

| # | Risk | Mitigation |
|---|---|---|
| R1 | L0 uses a store-level camera fixture, not a camera. | The indicator reads only store flags to render; L0 and L6 assert that the fixture took effect. A real camera is in the Captain's live check (step 6). |
| R2 | The list's shift may leave a visible gap between Navigate and its list. | That is F71's chosen fix; the list stays readable and clickable (L5). |
| R3 | A full-height room is about 44 px shorter at every width. | S3-D9; the Captain may overrule (one constant). |
| R4 | Safari, Firefox, touch and screen readers were not run. | Not claimed. |

---

## 25. Verified Against Codebase (2026-12-06, `38e630b7c5eefd97ff73408807392b80ca643e42`)

Read, Grep, Glob, `git` and `gh` only; no test, build or install was run.

```text
git log --oneline -5
  38e630b7 Merge pull request #2082 ... (3a and 3b)
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py
  CEILING: AD-1431 (GitHub issue titles, 1675 issues, not truncated); NEXT: AD-1432
gh issue view 2034 --json body (grep F31|F68|F69|F71|F74)
  :113 F31 "A crew room sized to the viewport (#1369 allows top: 0) covers the band (z 27 over 25)"
  :279 F68 bottom corner not published; :282 F69 NaN passes publishIndicatorRect; :288 F71 (8,44 to 166,166) vs list (12,40 to 192,160)
  F32 "is #1990 UH-F6 (open) ... stays with AD-1308"
gh issue view 2034 --comments (grep F74|F101|F102)
  F74 "fixed at 800 x 640 from (90, 90) ... Close button lies outside the window"; F101; F102; comment part 3 holds F103 to F117
gh issue view 1990 (grep UH-F6)
  OPEN; CameraLiveIndicator.tsx:33-37,110-120; "Start the camera and screen indicators below the navigation band too, or fold it into AD-1308"
Read ui/src/components/ui/indicatorInset.ts (53 lines)
  1-3 "a bottom block ... nothing is published"; 9 MIN_CLEARED_HEIGHT = 120; 15-26 publishIndicatorRect (no finiteness check); 28-39 get/subscribe/use; 42-52 clearanceBelow
Read ui/src/components/profile/roomPlacement.ts (22 lines)
  8-21 placeRoom({ size, pos, viewport, indicator }); 17 the one clearance
Read ui/src/components/profile/AgentProfilePanel.tsx:120-180
  137-147 reads hxi_profile_panel_size (finite, > 0); 148-150 writes it unguarded; 157 placeRoom(... useIndicatorRect())
Grep "setSize\(|readViewport" AgentProfilePanel.tsx
  53 readViewport; 326-330 nw = min(available, max(320, ...)), nh = min(available, max(360, ...)); setSize
Grep "Resize panel|Close profile|z\.room" AgentProfilePanel.tsx
  488 zIndex: z.room; 780 "Close profile"; 1008 aria-label="Resize panel"
Read ui/src/components/BridgePanel.tsx:274-303, 425-474; Grep position/top/zIndex
  279 useIndicatorRect(); 290-292 headerBottom effect [open, indicator]; 376-384 fixed top 0 right 0 bottom 0, z.bridge; 446-453 bridge-scroll marginTop clearanceBelow(...)
Read ui/src/components/shell/ShipNav.tsx (166 lines)
  15 navAnchors import; 39 rootRef; 84 id={navItemId(...)}; 109-118 nav fixed top 12 left 12 z.launcher; 130 id={NAV_MORE_ID}; 139-147 ul absolute top calc(100% + 4px) minWidth 180
Read ui/src/components/bridge/BridgeLauncher.tsx (51 lines)
  21-31 Button fixed top 12 right 12 z.launcher; Grep Button.tsx: 66,71 takes ref
Grep "<ShipNav|<BridgeLauncher|<BridgePanel" IntentSurface.tsx
  1006 BridgeLauncher; 1013 BridgePanel; 1016 ShipNav
Read ui/src/components/perception/HearingStatus.tsx (238 lines)
  25 STACK_STEP 36; 29-34 corners at 8; 36-44 stackOffset (top corners at least one step); 165-183 publish (top corners only, :169), null on unmount only; 193 early return; 199-206 fixed, z 999
Read ui/src/components/perception/CameraLiveIndicator.tsx (450 lines)
  33-38 CORNER_STYLES top 8 / bottom 8; 103 early return; 114-120 screen +36; 124-130 camera div fixed z 999; 387-393 screen div
Read ui/src/store/useCameraStore.ts
  7 'probos.camera.indicator_corner'; 12-22 default 'tr'; 116 setActive; 119-128 cycle/set corner
Grep "setIndicatorCorner|cycleIndicatorCorner" ui/src (tests excluded)
  only useCameraStore.ts and CameraLiveIndicator.tsx:52 (the corner is changed only from the live indicator)
Read ui/src/hooks/useCameraStream.ts:215-297
  253 getUserMedia; 291 setActive(true, sessionId)
Read ui/src/components/KnowledgeBrowserPanel.tsx:60-194
  69-76 useOverlayLifecycle; 78 if (!open) return null; 110-131 root (117-119 top 90 left 90 800x640; 120 zIndex 30; 127 outline none); 147-160 knowledge-refresh, knowledge-close
Read ui/src/components/CrewRosterPanel.tsx:112-136; Grep geometry
  78-79 drag clamp only; 120-126 fixed left/top pos, 360x520, zIndex 25
Read ui/src/components/ui/tokens.ts:26-35
  30 hud 20, launcher 25, bridge 26, room 27, overlay 30, modal 40; 32 indicator 999
Grep "z\.|launcher" ui/src/components/ui/__tests__/tokens*.test.ts
  tokens.test.ts:29-33 z pinned exactly, ordered array
Grep "hxi_profile_panel_size" (repo, node_modules/prompts/dist excluded)
  AgentProfilePanel.tsx:139,149; threadKeyed test 127,151,170,171,179,226,245,246,262,294,344,353,378,387,388 (15);
  avatarPlacement.test.tsx 81,82,108,109; AgentTelemetry.issue1370.test.tsx 107,128,129;
  conversation-viewport.spec.ts 985,1403,1437; room-attachments.spec.ts 27; group-reply-identity.spec.ts 154; crew-session-live-refresh.spec.ts 178; DECISIONS.md
Read ui/src/__tests__/AgentProfilePanel.threadKeyed.test.tsx:115-390
  126-132 mountPanel seeds the legacy key; 147-173 save/restore legacy only; 222-228 oversized; 240-249 invalid values; 340-390 AD-954a case
Grep "clearanceBelow|useIndicatorRect|getIndicatorRect|publishIndicatorRect|subscribeIndicatorRect|MIN_CLEARED_HEIGHT|indicatorInset" ui
  production: BridgePanel.tsx:21,279,451; AgentProfilePanel.tsx:28,157; HearingStatus.tsx:18,169,171,183; roomPlacement.ts:4,17
  tests: BridgePanel.clearance.ad1308s2b (8 and 9 calls), HearingStatus.inset.ad1308s2b (18 and calls), roomPlacement.ad1308s2b (4 and calls); createdThreads.ts:3 (a comment)
Read HearingStatus.inset.ad1308s2b.test.tsx:20-110
  93-108 6.4-4 bottom corner -> getIndicatorRect() null
Read HearingStatus.test.tsx:612-696
  618-628, 643-667 (647, 658), 669-679, 681-694 the stack pins
Grep "top|bottom|corner|Style" CameraLiveIndicator.test.tsx
  data-corner only (no style pin)
Grep "calc\(100% \+ 4px\)|zIndex.*(launcher|25)|ship-nav" ui/src tests
  ViewSwitcher.targets.ad1308s3a.test.tsx:62 (ViewSwitcher's fixed placement, not the nav); BridgeShell.ad1202.test.tsx:352 (launcher style, unchanged); App.bf710.test.tsx:156-157 (comment)
Read ui/e2e/conversation-viewport.spec.ts:1380-1490; Grep viewports/hosts/storage
  402-407 viewports 390x844, 768x1024, 1440x1000, 1920x1080; 876-880 hosts; 1401-1406 oversized seeds {2400,1600}; 1483-1485 width, height, bounds; 1436-1438 storedLayout (report); 1671-1672 the Chats panel, not the room
Grep room-geometry assertions in ui/e2e/ad1*.spec.ts
  ad1308-crew-room.spec.ts:257-260 bounds only
Read ui/e2e/_helpers.ts:100-234
  147-155 getUserMedia and friends denied; 188-228 routes: exact fixtures; GET non-/api assets in assetPaths with v/t/import/url query keys continue; everything else denied
Read ui/e2e/ad1308s2b-band.spec.ts:60-99, 150-239; Grep tests and fixtures
  65-78 assetPaths includes src; 128 hearingCrew; 149 emptyHearing; 167 hearing key -> hearingNow; 202-207 reportOnly; 425 corner 'tl' seeded through localStorage
Grep helpers in ui/e2e/ad1308s3a-lifecycle.spec.ts
  79, 97, 150, 203, 285, 307, 317, 382, 429 (the helpers 3c copies); 246-247 nav and #bridge-launcher locators
Read ui/e2e/consulted-evidence.spec.ts:282-299
  286 await import('/src/store/useStore.ts') inside page.evaluate
Read ui/playwright.ad1308s3a.config.ts (43 lines); Grep "PORT ?? '" ui/*.config.ts
  5201 ad738f, 5203 s3a, 5205 s2c, 5207 s3b; no 5209
Grep "5209|5211" prompts
  the plan's 3c (5209) and 3d (5211) lines only
Grep "profilePanelPos" useStore.ts
  1671 { x: 100, y: 100 }; 4253 (window as any).__store = useStore
```

### Absence Verified (2026-12-06, at `38e630b7`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | No versioned presentation key exists | Grep `\.v[0-9]+['"]` in `ui/src`, tests excluded | none | yes |
| 2 | Nothing named `probos.room`, `presentationState` or `readPresentation` exists, and there is no `ui/src/layout/` | Grep over `ui` (node_modules excluded); Glob `ui/src/layout/**` | none; none | yes |
| 3 | The legacy key's only production reader and writer is the quarters | Grep `hxi_profile_panel_size` repo-wide | `AgentProfilePanel.tsx:139,149`; the rest are tests, specs and `DECISIONS.md` (section 25) | yes |
| 4 | The single-value inset API has four production callers, and its tests are the three 2b files | Grep the four names over `ui` | section 25 | yes |
| 5 | The camera and screen stores are not on `window` | Grep `window as .*__\|__store` in `ui/src`, tests excluded | `useStore.ts:4253` only | yes (S3c-D12 imports the module) |
| 6 | No CameraLiveIndicator test pins its position | Grep `top\|bottom\|corner\|Style` in `CameraLiveIndicator.test.tsx`; Grep style pins in camera tests | `data-corner` only | yes |
| 7 | No test pins the nav's `zIndex` or the list's `top` | Grep `calc\(100% \+ 4px\)\|zIndex.*(launcher\|25)\|ship-nav` in `ui/src` tests | three hits, none on the nav (section 25) | yes |
| 8 | No shared viewport hook exists | Grep `export function use(Viewport\|WindowSize\|InnerSize)` in `ui/src` | none | yes |
| 9 | Port 5209 is free | Grep `PORT ?? '` in `ui/*.config.ts` | 5201, 5203, 5205, 5207 | yes |
| 10 | The indicator corner can be changed only from the live indicator or `localStorage` | Grep `setIndicatorCorner\|cycleIndicatorCorner` in `ui/src`, tests excluded | `useCameraStore.ts`, `CameraLiveIndicator.tsx:52` | yes (live check step 6 starts the camera first) |

---

## 26. Drift against the plan (anchors read at `40fafc43`)

| # | Plan | At `38e630b7` | Disposition |
|---|---|---|---|
| 1 | F74's anchor `KnowledgeBrowserPanel.tsx:111-113` | `:117-119` (3a added the lifecycle) | re-anchored |
| 2 | S3-D9: "exactly as it clears a top-corner hearing block" and "starts at 40" | The rule (`gap` 8, `indicatorInset.ts:49`) gives `band.bottom + 8` = 44 for a band bottom of 36 | S3c-D5: 44 |
| 3 | 4.2: the threadKeyed cases at `:229-235` and the oversized cases change for F31 | Those cases render `AgentProfilePanel` alone (`:126-132`), so no band rect is published and their geometry stays. The one case that renders `IntentSurface` (`:183-220`) asserts only z order, and jsdom's zero rect clears nothing. | no threadKeyed assertion changes; P10 is the one geometry pin |
| 4 | 4.2: the 15 legacy reads "stay true by the expand-phase dual write" | Within one Vitest file, a `.v1` written by an earlier case's mount wins over the next case's seeded legacy value (the file restores only the legacy key, `:170-171`). There are also 7 more lines in two files the plan did not count (`avatarPlacement`, `AgentTelemetry.issue1370`). | P8, P9 |
| 5 | `conversation-viewport.spec.ts:1478-1483` | the height assertion is `:1484` | P10 |
| 6 | S3-D10: `CameraLiveIndicator` "publishes its rect too" closes F32 | BRIDGE reads no inset (`BridgeLauncher.tsx:21-31`), so publishing moves nothing off it | S3c-D11: move one step down, then publish |
| 7 | F32 as a #2034 row | It is #1990 UH-F6 (open); #2034's body says so | tracking (section 17) |
| 8 | F74: "bounded to the viewport like the roster" | The roster is fixed 360x520 at its position with a drag clamp only (`CrewRosterPanel.tsx:78-79,120-126`) | S3c-D13 defines Records' bound itself |
| 9 | S3-D7's validator restores "the Captain's size" | The resize handle can write sizes below the validator's floor (`AgentProfilePanel.tsx:326-330`) | S3c-D3, F120 |
| 10 | Section 4.2's file list | It omits `BridgeLauncher.tsx` (S3c-D6), `tokens.ts` (S3c-D7) and a new `recordsRect.ts` (S3c-D13) | added |
| 11 | P4: F32 "computed, not measured" | still true | M1 measures before any indicator change |

---

## 27. Execution instructions (the highest-risk constraints, restated)

- **M1 runs before any indicator change**, and M4's F32 rows depend on its verdict.
- Hooks go above every early return. A producer publishes null only on unmount or when nothing renders.
- The legacy key is never removed or rewritten except with the current valid size. No other persisted key is touched.
- Do not touch the files in section 11, or 3a's ids, lifecycle, `onFocus` and `outline` on the files 3c edits.
- Only the pins of 5.5 change, each with its inline reason. Stage explicit paths; never `git add -A`. `prompts/_hxi_*` and `prompts/_TEMPLATE.md` are never committed.
- Never build into `D:\ProbOS\ui\dist`, never restart the vessel, never touch `config/system.yaml`.
