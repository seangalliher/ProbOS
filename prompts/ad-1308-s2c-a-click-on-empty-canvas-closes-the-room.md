# AD-1308 slice 2c: a click on empty canvas closes the open crew room

**One line.** Set `onPointerMissed` on the `<Canvas>` in `CognitiveCanvas.tsx` so a primary click on empty canvas closes the open crew room through the same store action as the room's Close (✕) and Escape. Measure drag-to-orbit in a real browser first; if a drag can close the room, guard the close by the pointer's whole path, not drop the feature.

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-05

| | |
|---|---|
| Issue | #1363 (AD-1308), program #1360; the decision is #2034 F53 (Captain, comment 7402830905, 2026-12-04 05:52Z). The PR says `Refs #1363.` and closes nothing (slice 3 remains). |
| Status | **Built** (2026-12-05): M1 to M4 are done; section 24 (the build notes) records where the build departed from this contract. Drafted as: ready to build; 2a (`8f306eff`, PR #2052) and 2b (`449b0cbe`, PR #2054) had merged and 2b did not take F53, so it is its own slice. M0 failed closed. |
| Verified against | `40fafc432d7283e6b47438323086b15e09feeeff` (`git rev-parse HEAD`, the merge of PR #2059), 2026-12-05. `git log -- ui/src/components/CognitiveCanvas.tsx`: last change `33efb788` (slice 1 M3), so 2a and 2b left the file as slice 1 built it. fiber, drei and three were read in `D:\ProbOS-worktrees\speech-hxi-1a\ui\node_modules` (this worktree has none); their versions equal this tree's `package-lock.json` (fiber 9.5.0 `:1915`, drei 10.7.7 `:1875`, three 0.172.0 `:5987`). |
| Decisions | S2c-D1 to S2c-D9 (section 3). The 2a slice-wide decisions (S2-D1 to D15) and 2b's (S2b-D1 to D13) are unchanged. |
| Numbering | No new number: slice 2c of AD-1308. No BF. `scripts/ad_ceiling.py` was not run (nothing allocated). Follow-ups are `2c-1`, `2c-2`, ...; the orchestrator assigns F numbers when filing them on #2034. |
| Estimated tests | **14 new Vitest cases** in 2 new files, **+7** if the guard is built (S2c-D5): 21. **1 changed existing case** (slice 1's 6.4-2, `navigationPaths.ad1308.test.tsx:198-212`, authorized here). **1 isolated Playwright spec**: 4 tests over 4 projects (10 runs). |
| Scope | UI only. No backend contract, dependency, store field, CSS file or `localStorage` key. |

---

## 0. The slice (quotable)

With a crew room open, a primary click on empty canvas closes the room exactly as its Close button does: the room's unsent text is kept, the address loses its crew link, and nothing else closes. A drag to orbit, a right-button pan, a wheel zoom, a touch drag or a pinch never closes it; a click while a call is live on the room does not close it either.

---

## 1. Problem (anchors read 2026-12-05 at `40fafc43`)

- `CognitiveCanvas.tsx:105-115` renders `<Canvas camera gl dpr style onCreated>`: no `onPointerMissed`. `rg -n onPointerMissed ui/src` (all files) finds only a comment, `navigationPaths.ad1308.test.tsx:201`.
- fiber 9.5.0 reports a click that hits nothing only through `Canvas.onPointerMissed` (`events-5a94e5eb.esm.js:823-830`); the instanced mesh's `onClick` is never called. So the click handler's miss branch (`CognitiveCanvas.tsx:46-52`, `closeAgentProfile` when a room is open) is unreachable for a real empty-canvas click. The slice-1 M5 probe showed both halves in a real browser (slice-1 contract `:758`).
- The Captain decided F53: build it, after 2a (which keeps the room's unsent text), and measure drag-to-orbit first.

---

## 2. Solution

1. A pure, dependency-injected module `ui/src/navigation/canvasMiss.ts` decides whether a miss closes the room and, if it does, calls `closeAgentProfile()`.
2. `CognitiveCanvas` passes `onPointerMissed={(event) => closeRoomOnCanvasMiss(event, deps)}` to its `<Canvas>`.
3. **M1 measures** the Captain's literal one-line wiring in a real browser against a pointer matrix (section 9.4). The decision rule (S2c-D5) says, in advance, whether M2 adds the path guard (`createCanvasGesture`, capture-phase pointer handlers on the canvas's wrapper `div`).
4. The click handler's dead miss branch is removed (S2c-D6): the canvas owns the empty-space close.

**Rejected, one line each:**
- *Close on `pointerdown` outside the room (the dismissable-layer pattern):* a drag to orbit starts with a `pointerdown`, so every orbit would close the room; the Captain's rule forbids it.
- *Read OrbitControls' `start`/`end`/`change` events as the guard:* `start` fires on every `pointerdown`, click or not, and `change` fires every frame while `autoRotate={connected}` (`CognitiveCanvas.tsx:145`), so neither separates a click from a drag.
- *Route the close through the shell host:* the host has no close of its own; it reacts only to opens (`host.ts:89-96,105-122`), and its room action is `minimizeAgentProfile` (`host.ts:128`), a displacement that marks the conversation minimized. The Captain asked for a close, the same as ✕.
- *A layer registry so a canvas click closes only an open in-room menu first:* real, but a new cross-cutting mechanism; follow-up 2c-2.
- *A configurable slop:* nothing needs another value; fiber's own threshold is 2 px (`events-5a94e5eb.esm.js:826`).

---

## 3. Decisions (recorded on #1363 as "decided by the Architect"; the Captain can overrule)

| # | Decision | Reason and evidence |
|---|---|---|
| S2c-D1 | **The trigger is `onPointerMissed` on `CognitiveCanvas`'s `<Canvas>`.** The logic is in `navigation/canvasMiss.ts`, pure, with the store injected. | fiber reports a miss only there (`events-5a94e5eb.esm.js:828`). The other three `<Canvas>` (`CrewAvatarPopout.tsx:326`, `MeetingView.tsx:159`, `ShipLayoutView.tsx:148`) are untouched. `CognitiveCanvas` mounts only when `mainViewer === 'canvas'` (`App.tsx:129`). |
| S2c-D2 | **It calls `closeAgentProfile()`**, the same action as ✕ (`AgentProfilePanel.tsx:780`) and Escape (`:386`, through `useOverlayLifecycle`). | `closeAgentProfile` sets `activeProfileAgent`, `activeProfileThreadId` and `notificationNavigation` to null and nothing else (`useStore.ts:1928`). `chatDrafts` and `composerDrafts` (`:683-684`) are untouched, so the composer's unsent text is kept. `installRoomUrlSync` strips the crew link when the room id changes to null (`roomUrl.ts:101-113`). The focus restore runs on `open` turning false, whatever closed it (`overlay.ts:82-86`). The host sees no open and closes nothing (`host.ts:105-122`). So a canvas close leaves the same state as ✕. |
| S2c-D3 | **Only a primary click closes:** `event.type === 'click'` and `event.button === 0`. A `contextmenu` (right button) or `dblclick` miss never closes. | fiber reports `click`, `contextmenu` and `dblclick` as misses alike (`events-5a94e5eb.esm.js:812,825`). The right button is OrbitControls' PAN (`OrbitControls.js:113`), so a right-click is a camera gesture. A double click is two clicks first; the first already closed the room. The middle button sends `auxclick`, which fiber does not listen to (`DOM_EVENTS`, `:16101-16112`), so it is never a miss. |
| S2c-D4 | **No close while a call is live on the room** (`roomMeetingActive`, `host.ts:59-67`). | Escape is off during a call for the same reason (S2-D6, `AgentProfilePanel.tsx:390`): an accidental gesture must not drop the call surface. ✕ still closes it: that is deliberate. |
| S2c-D5 | **The path guard, decided by M1's measurement.** If any matrix row whose pointer path went beyond 2 px closes the room (section 9.4) in any viewport, M2 builds the guard: close only when one primary pointer went down inside the canvas wrapper and never moved more than `CANVAS_CLICK_SLOP_PX` (2) from that point, measured along the path in client px, with no `pointercancel`. Otherwise M2 builds no guard and the spec pins the bare behaviour. **Expected result: guard required**, because fiber measures the net distance between `pointerdown` and the click (`calculateDistance`, `:526-533`; `initialClick` set on `pointerdown`, `:818-820`), not the path, so a drag that orbits away and returns within 2 px of its start counts as a click. | The Captain's rule: "a drag to orbit must not close the room ... guard the close rather than drop the feature." 2 px matches fiber's own threshold (`:826`). |
| S2c-D6 | **The handler's miss branch is removed** (`CognitiveCanvas.tsx:46-52` become no branch): a click that hits the instanced mesh with no agent for its index does nothing and still calls `stopPropagation`. Slice 1's 6.4-2 changes to assert that; slice 1's mutation row 16 is retired, replaced by row 9 here. | One owner for the empty-space close. The branch's only reachable case is a hit on a visible orb whose index has no agent, which is not empty canvas; and the mesh is keyed by count (`agents.tsx:382`, `key={\`agents-${count}\`}`), so the index is in range in practice. |
| S2c-D7 | **Touch:** a tap closes like a click (fiber receives the tap's `click`); a touch drag and a pinch never close (the guard's path and one-pointer rules). | One rule for every pointer type. Pinned by the `w390-touch` project (9.3). |
| S2c-D8 | **The measurement is a hard gate.** M2 does not start until M1's matrix is recorded for all three viewports and the S2c-D5 outcome stated. The final spec asserts the drag rows in every viewport, guard or no guard. | The Captain: "One thing must be measured in a real browser first." |
| S2c-D9 | **Meshes without handlers are empty canvas.** A click on a team cluster, a connection, a particle or the electron ring closes the room. | fiber ray-casts only objects that carry a handler (`internal.interaction`, `events-5a94e5eb.esm.js:547`). In this canvas only the agent mesh and the VRM orbs do (`agents.tsx:385-387,434-436`, `agentVRM.tsx:112-114`); the electrons opt out (`raycast={() => null}`, `agents.tsx:405`). To the eye these are scenery, not targets. |

---

## 4. Contracts

### 4.1 `ui/src/navigation/canvasMiss.ts` (new, pure)

```ts
/* ProbOS HXI — the empty-canvas click (AD-1308 slice 2c)
 *
 * PURE and dependency-injected, like host.ts: fiber reports a click that hits no
 * handler-bearing object through Canvas.onPointerMissed (events-5a94e5eb.esm.js
 * :823-830). This decides whether that miss closes the crew room, and closes it
 * with the room's own Close action (closeAgentProfile), as ✕ and Escape do.
 */
import { roomMeetingActive } from './host';

type StoreHook = typeof import('../store/useStore').useStore;

export type CanvasMissOutcome = 'closed' | 'not_primary_click' | 'no_room' | 'meeting' | 'not_a_click';

/** Order: a primary click, then an open room, then no live call, then (guard only) a still pointer. */
export function closeRoomOnCanvasMiss(
  event: Pick<MouseEvent, 'type' | 'button'>,
  deps: { store: StoreHook; gesture: CanvasGesture },   // `gesture` only when S2c-D5 builds the guard
): CanvasMissOutcome;
```

Body: `if (event.type !== 'click' || event.button !== 0) return 'not_primary_click'`; `const state = deps.store.getState(); if (state.activeProfileAgent === null) return 'no_room'`; `if (roomMeetingActive(state)) return 'meeting'`; (guard) `if (!deps.gesture.wasClick()) return 'not_a_click'`; `state.closeAgentProfile(); return 'closed'`. No store write on any other outcome. No logging (a UI click; the outcome is returned for tests).

**Guard only (S2c-D5), same file:**

```ts
/** fiber's own click threshold (events-5a94e5eb.esm.js:826), applied to the whole path, not the net distance. */
export const CANVAS_CLICK_SLOP_PX = 2;

export interface PointerSample { pointerId?: number; clientX: number; clientY: number; button?: number; isPrimary?: boolean }

export interface CanvasGesture {
  down(e: PointerSample): void;
  move(e: PointerSample): void;
  up(e: PointerSample): void;
  cancel(e: PointerSample): void;
  /** True only after a gesture of one pointer, started with button 0, that never left CANVAS_CLICK_SLOP_PX of its start and was not cancelled. */
  wasClick(): boolean;
}

export function createCanvasGesture(): CanvasGesture;
```

Rules: a `down` when no pointer is down starts a new gesture (origin, `maxDistance = 0`, `multi = false`, `cancelled = false`, `primary = (button ?? 0) === 0 && isPrimary !== false`); a `down` while another is down sets `multi = true`. A `move` of a down pointer raises `maxDistance` to `max(maxDistance, hypot(dx, dy))` from the origin (unrounded). `up` and `cancel` remove the pointer; `cancel` also sets `cancelled`. A missing `pointerId` counts as one id (`-1`), so a `MouseEvent`-typed sample works. `wasClick()` is false before any `down`. The gesture is kept after `up` until the next `down` (the `click` follows `pointerup`).

### 4.2 `ui/src/components/CognitiveCanvas.tsx`

- `handleClick` (`:41-54`): the `else` branch (`:46-52`) is removed; the comment says the canvas's `onPointerMissed` owns the empty-space close (AD-1308 S2c). `navigate(ref)` when `ref`, and `e.stopPropagation()`, are unchanged.
- `CognitiveCanvas`: `<Canvas ... onPointerMissed={(event) => closeRoomOnCanvasMiss(event, { store: useStore /*, gesture */ })}>`.
- **Guard only:** `const gesture = useMemo(createCanvasGesture, [])` (or a `useRef` holding one), and on the wrapper `div` (`:81`): `onPointerDownCapture={(e) => gesture.down(e)}`, `onPointerMoveCapture`, `onPointerUpCapture`, `onPointerCancelCapture`. Capture phase, so no descendant can stop them; React's synthetic pointer event carries `pointerId`, `clientX`, `clientY`, `button`, `isPrimary`.

Nothing else in the file changes (camera, `gl`, `dpr`, `OrbitControls` props, children, the disconnected overlay).

### 4.3 What 2c consumes (M0 checks each; fail closed)

| Consumed | Where (read at `40fafc43`) |
|---|---|
| `closeAgentProfile` sets three fields | `useStore.ts:744` (type), `:1928` (body) |
| `roomMeetingActive(state)` exported | `host.ts:59-67` |
| the room's Close and Escape call `closeAgentProfile` | `AgentProfilePanel.tsx:780`, `:386`; `closeOnEscape: !roomInMeeting` `:390` |
| `installRoomUrlSync` strips on any room change to null | `roomUrl.ts:101-113` |
| the overlay restores focus when `open` turns false | `overlay.ts:82-86` |
| fiber miss rule | `events-5a94e5eb.esm.js:526-533, 547, 812-830, 16101-16112`; `react-three-fiber.esm.js:86` (events connect to the Canvas's own `div`) |
| OrbitControls buttons and capture | `OrbitControls.js:113` (`RIGHT: MOUSE.PAN`), `:1155` (`setPointerCapture`); drei connects it to `events.connected` (`drei/core/OrbitControls.js:27`) |
| `onPointerMissed?: (event: MouseEvent) => void` | `fiber/dist/declarations/src/core/events.d.ts:56` |
| `window.__store` in dev | `useStore.ts:4251-4254` |

---

## 5. Implementation sections

### Section 1 (M2): the decision and the wiring
`canvasMiss.ts` without the guard parts; `CognitiveCanvas.tsx` 4.2 bullets 1 and 2; tests 6.1-1 to 6.1-10, 6.2-1 to 6.2-4, and 6.3.

### Section 2 (M2, only if S2c-D5 requires it): the guard
`CANVAS_CLICK_SLOP_PX`, `PointerSample`, `CanvasGesture`, `createCanvasGesture`, the `gesture` dependency and the `'not_a_click'` outcome; 4.2 bullet 3; tests 6.1-11 to 6.1-16 and 6.2-5.

### Section 3 (M1 then M3): the browser spec
M1: the two configs and the spec's measurement test (9.4), run against the Captain's literal line (9.1). M3: tests 9.2, 9.3 and the measurement test against the final code.

---

## 6. Vitest tests (named cases)

Store hygiene for both new files: snapshot `useStore.getState()` in `beforeEach` and `useStore.setState(snapshot, true)` in `afterEach`; no shared mutable state; order-independent.

### 6.1 `ui/src/navigation/__tests__/canvasMiss.ad1308s2c.test.ts` (10, +6 with the guard)

Setup helper: open alpha's 1:1 room through `navigate({ kind: 'crew', agentId: 'alpha' })` with a seeded roster; a draft in `chatDrafts.alpha` and one in `composerDrafts`; alpha's `agentConversations` entry with `minimized: false`. With the guard, every unconditional case first feeds a stationary primary gesture (`down`/`up` at one point).

1. `closes the open room on a primary click`: outcome `'closed'`; `activeProfileAgent`, `activeProfileThreadId`, `notificationNavigation` null; `chatDrafts`, `composerDrafts` and `agentConversations` deep-equal their values before (so `minimized` stayed false: not a minimize).
2. `leaves the same state as the room's Close`: two identical setups; one closed by the miss, the other by `useStore.getState().closeAgentProfile()`; the two states, functions excluded, are deep-equal.
3. `does nothing when no room is open`: outcome `'no_room'`; a `useStore.subscribe` spy is not called.
4. `a contextmenu miss never closes`: `{ type: 'contextmenu', button: 2 }` → `'not_primary_click'`; room open.
5. `a dblclick miss never closes`: `{ type: 'dblclick', button: 0 }` → `'not_primary_click'`.
6. `a click with another button never closes`: `button: 1` and `button: 2` → `'not_primary_click'`.
7. `a live call keeps the room open`: `chatThreads` holds the room's thread with `metadata.meeting_active: true` (the thread `resolveProfileThreadId` gives) → `'meeting'`; room open.
8. `a group room closes and loses its override`: opened with `navigate({ kind: 'room', hostId: 'alpha', threadId: 'g1' })` (the group ref, `destinations.ts:22`, opened through `openGroupChatThread` at `:49`) → `'closed'`; `activeProfileThreadId` null.
9. `closes nothing else`: `bridgeOpen: true` and `chatsOpen: false` with the room open, with `installShellHost` installed on the real stores and a 1440 viewport → after the miss, `bridgeOpen` true and every other host flag unchanged.
10. `the address loses its crew link`: `installRoomUrlSync` with fake `location` (`hash '#desktop&view=crew&agent=alpha'`) and a `replaceState` spy → after the miss, the hash is `#desktop`; one `replaceState`.

Guard only:

11. `a drag that leaves and returns never closes`: `down(10,10)`, `move(30,10)`, `move(10,10)`, `up(10,10)` → `'not_a_click'`; room open.
12. `the slop boundary`: path max `(12,10)` from `(10,10)` (2 px) → `'closed'`; `(13,10)` (3 px) → `'not_a_click'`; `(12,12)` (2.83 px) → `'not_a_click'`.
13. `a second pointer makes it not a click`: two `down`s with different `pointerId`, no movement → `'not_a_click'`.
14. `a cancelled gesture is not a click`: `down`, `cancel` → `'not_a_click'`.
15. `no gesture, no close`: a fresh gesture with no `down` → `'not_a_click'`.
16. `the next pointerdown starts afresh`: after case 11's gesture, a stationary `down`/`up` → `'closed'`.

### 6.2 `ui/src/__tests__/CognitiveCanvas.pointerMissed.ad1308s2c.test.tsx` (4, +1 with the guard)

The prop boundary, with a mocked `Canvas`. Copy the mocks and the `WebSocket` stub of `CognitiveCanvas.fleetHook.test.tsx:6-66`, except `Canvas`, which records its props and renders `<div data-testid="r3f" />` (children not rendered):

```ts
const canvasProps = vi.hoisted(() => ({ current: null as null | Record<string, unknown> }));
vi.mock('@react-three/fiber', () => ({
  Canvas: (props: Record<string, unknown>) => { canvasProps.current = props; return <div data-testid="r3f" />; },
  useFrame: () => {},
}));
```

1. `the Canvas receives onPointerMissed`: a function.
2. `a primary click miss closes the open room`: room open; (guard: `fireEvent.pointerDown` and `pointerUp` on `r3f` at one point); `act(() => onPointerMissed(new MouseEvent('click', { button: 0 })))` → `activeProfileAgent` null.
3. `a contextmenu miss leaves the room open`: `new MouseEvent('contextmenu', { button: 2 })`.
4. `a live call leaves the room open`.
5. *(guard)* `an orbit that returns to its start leaves the room open`: on `r3f`, `pointerDown (100,100)`, `pointerMove (130,100)`, `pointerMove (100,100)`, `pointerUp (100,100)`, then the click miss → room open. This proves the wrapper's capture handlers feed the gesture. M0 check 6 decides whether `fireEvent.pointer*` carries `clientX` in this jsdom; if not, dispatch `new MouseEvent('pointerdown', { bubbles: true, clientX, clientY, button: 0 })` (React maps the event by type; the gesture tolerates a missing `pointerId`).

### 6.3 Changed: slice 1's 6.4-2 (`ui/src/navigation/__tests__/navigationPaths.ad1308.test.tsx:198-212`)

Title becomes `orb handler: a click with no instance, or one past the last, leaves the room open; the canvas miss owns the empty-space close (AD-1308 S2c)`. For `miss` of `undefined` and `2`: `clickOrb(1)`, `expectAlphaRoom()`, `clickOrb(miss)`, then `expectAlphaRoom()` (room still open) and `stopPropagation` called once. The comment at `:201-203` is replaced by one line naming `canvasMiss.ad1308s2c.test.ts` and `CognitiveCanvas.pointerMissed.ad1308s2c.test.tsx` as the owners. This is the only existing assertion that changes; the reason is S2c-D6.

---

## 7. What jsdom proves and what only a browser proves

| Claim | Proof |
|---|---|
| the decision (button, room, call, guard rules) and the resulting state | 6.1 |
| `CognitiveCanvas` hands the handler to `<Canvas>` and its wrapper feeds the gesture | 6.2 |
| fiber calls `onPointerMissed` for a real empty-canvas click and not for an orb | browser 9.2 (S1) |
| a drag, a right drag, a wheel zoom never close; the out-and-back drag | browser 9.2 (S2), 9.4 |
| touch tap closes; touch drag and pinch do not | browser 9.3 |
| a press that starts on a panel and ends on the canvas, or the reverse | browser 9.4 rows PE and EP (report-only; read: the first is a `click` on the common ancestor, outside fiber's `div`, so no miss; the second depends on how the browser targets a `click` under OrbitControls' pointer capture) |

---

## 8. Other consumers and hazards (read, not assumed)

- **Handlers on or near the canvas** (`rg -n "onPointer(Down|Up|Move)(Capture)?=|addEventListener\(['\"](pointerdown|pointerup|click|mousedown)" ui/src`, non-test, pasted in 25.2): the agent mesh and VRM orbs (hits, never misses); document-level outside-press closers that already fire on any canvas press and stay as they are: `AgentTooltip.tsx:46` (unpins), `IntentSurface.tsx:200`, `ShipNav.tsx:60` (Navigate disclosure), `CallMenu.tsx:78`, `ProfileChatTab.tsx:690,712` (mic and screen-share menus). With 2c, one canvas click with one of the room's menus open closes the menu and the room (follow-up 2c-2). `CameraPreviewPanel.tsx:210`, `WorkBoard.tsx:472`, `SpatialExplorerPanel.tsx:198-200,272-274` and `MobileShell.tsx:167-168` are their own surfaces, not the canvas.
- **Panels over the canvas** (the room, the Bridge, the band, the hearing block, the camera and screen indicators, the Ward Room, Conversations) are siblings outside `CognitiveCanvas`'s `div`: their clicks never reach fiber. An overlay with `pointer-events: none` over the canvas (the disconnected notice, `CognitiveCanvas.tsx:93`) lets the click through to the canvas: correct, it is not a control.
- **The Bridge and its inert state:** `closeAgentProfile` does not touch `bridgeOpen`; at 1440 the Bridge stays open beside a closed room (6.1-9, 9.2 S1). The Bridge's `inert` handling and `BridgeNotifications.tsx` are not touched.
- **#1373 ordering** (open the room, then close or inert the Bridge): unchanged. 2c adds a close, not an open; the host and `BridgeNotifications` are not edited. `closeAgentProfile` clears `notificationNavigation` exactly as ✕ does today.
- **First-run flows:** the welcome card covers the window on a first visit (`ad1308s2b-band.spec.ts:219-220`), so the canvas takes no click; no room is open during them anyway, and a miss with no room is a no-op.
- **AD-1378 surfaces** (the hearing block, voice and music): not touched.
- **Existing browser specs that click the canvas:** `conversation-viewport.spec.ts:1352-1353` clicks an orb with no room open (a hit; and a miss with no room is a no-op); `agent-telemetry.spec.ts:589` clicks inside another view. Neither expects a room to stay open after a canvas click (M3 runs the slice-1, 2a and 2b specs to confirm).
- **Hazard: in-room forms.** The Captain's premise "a click that closes a room by accident loses nothing" holds for the composer (`chatDrafts`, `composerDrafts`). An in-room form with its own state, e.g. the Work tab's create-task title (`ProfileWorkTab.tsx:308-309`, `createTitle` in component state), is lost when the room closes by any trigger, ✕ and host displacement included. Pre-existing for those triggers, newly reachable by an accidental click: follow-up 2c-1.

---

## 9. The browser spec (`ui/e2e/ad1308s2c-canvas-miss.spec.ts`)

**Configs.** `ui/playwright.ad1308s2c.config.ts` and `ui/vite.ad1308s2c.config.ts`, cloned from `playwright.ad1308s2b.config.ts` and `vite.ad1308s2b.config.ts`: env `PROBOS_AD1308S2C_PORT`, default **5205** (taken: 5173, 5187, 5189, 5191, 5193, 5195, 5197, 5199, 5201; 5203 is left for slice 3, which is drafted in parallel; M0 check 4), `strictPort: true`, `proxy: {}`, `testMatch: 'ad1308s2c-canvas-miss.spec.ts'`, `outputDir: './test-results/ad1308s2c'`, `--use-angle=d3d11` on win32 (`playwright.ad1308s2b.config.ts:22`, the mechanism every isolated config and the slice-1 probe used). Projects: `w390` (390x844), `w768` (768x1024), `w1440` (1440x1000), all `hasTouch: false`, and `w390-touch` (390x844, `hasTouch: true`, `isMobile: false`, so the layout is the same shell).

**Harness.** As `ad1308s2b-band.spec.ts`: `installIssue1369Isolation` in `beforeEach` with `alpha` and `beta`, the welcome card suppressed (`:213-221`); `afterEach` asserts `escapedHttp`, `escapedSockets` and `browserErrors` empty (`:223-232`). Copy (do not import) `openApp` (`:252`), `openAlphaByPalette` (`:274`), `room` (`:239`), `reportOnly` (`:202`) and the fixtures they need. A `beforeAll` warm-up as 2b's.

**WebGL precondition (fail closed).** After `openApp`, `page.evaluate(() => { const c = document.querySelector('canvas'); return !!c && c.getContext('webgl2') !== null; })` must be true (three 0.172 renders with WebGL 2, which returns the existing context). If false, the test fails with "no WebGL: picking cannot be measured"; no row is recorded.

**The empty point.** Scan the viewport on a 24 px grid; keep points where `document.elementFromPoint` is the `canvas` and which lie outside the room's and the Bridge's rects; order them by distance from the canvas centre, farthest first (orbs sit near the centre). For each candidate: `page.mouse.move` there, wait two frames, and accept it when `__store.getState().hoveredAgent` is null. Report the chosen point (`reportOnly`). Re-check before every row (auto-rotate moves the orbs).

### 9.1 M1's temporary wiring (never committed)

Exactly the Captain's line, in the build worktree only: `<Canvas ... onPointerMissed={() => useStore.getState().closeAgentProfile()}>`. Run only the measurement test (9.4) in `w390`, `w768`, `w1440` and `w390-touch`, then `git checkout -- ui/src/components/CognitiveCanvas.tsx`. Record the matrix in the M1 note (section 11) and in a #1363 comment.

### 9.2 Test S1/S2 (mouse projects): `a click on empty canvas closes the room as Close does; a drag never does`

- **S1.** Open alpha by palette; type `unsent words` in the composer; click the empty point. The room region is gone; `activeProfileAgent` null; `location.hash` has no `view=crew`. Reopen alpha: the composer holds `unsent words`. Then compare with ✕: open alpha, read `{activeProfileAgent, activeProfileThreadId, notificationNavigation, bridgeOpen, chatsOpen, crewManifestOpen, wardRoomOpen}` after a canvas close and after a ✕ close from the same start: equal. At 1440 only: open the Bridge, then alpha; the canvas click closes the room and `bridgeOpen` stays true.
- **S2.** With the room open before each row, at the empty point: R3, R5, R20 (straight drags of 3, 5 and 20 px, `steps: 5`), O20 (20 px out and back to the start), O20-1 (out 20 and back to 1 px), RC (right click), RD (right drag, 20 px out and back), W (three wheel notches, `deltaY: -120`). Each leaves the room open. This test is the Captain's rule; it holds in every mouse viewport.

### 9.3 Test S3 (`w390-touch` only): `a tap closes; a touch drag or pinch does not`

Tap: `page.touchscreen.tap` at the empty point (precedent: `conversation-viewport.spec.ts:1352`) → room closed. Touch drag 20 px, touch out-and-back, and a two-finger pinch, through a CDP session (`Input.dispatchTouchEvent`: `touchStart`, `touchMove` x5, `touchEnd`) → room open each time.

### 9.4 Test S4 (all projects, report-only): `measurement: the pointer matrix`

Rows, each from a freshly opened room at a re-checked empty point: R0, R1, R2, R3, R5, R20, O20, O20-1, RC, RD, MC (middle click), DC (double click), W, PE (press on the room's heading, release at the empty point), EP (press at the empty point, release on the room's heading); touch project: T-tap, T-drag20, T-out-back, T-pinch. Each row records `{row, viewport, closed: boolean, pointRect}`; attach the JSON and a `reportOnly` line. It asserts only the WebGL precondition and the isolation evidence.

**The decision rule (applied to M1's run, stated before it):**
- **Feature check.** R0 and T-tap must close in every viewport where a point was found. If either does not, stop: the wiring does not work as the slice-1 probe showed; hand back to the Architect.
- **Guard needed** if any of R3, R5, R20, O20, O20-1, RD, T-drag20, T-out-back or T-pinch closes the room in any viewport. Then Section 2 is built.
- **No guard** if none of them closes. Then Section 2 is not built, 6.1-11 to 6.1-16 and 6.2-5 are dropped, and 9.2/9.3 pin the bare behaviour.
- RC, DC and MC do not decide the guard: S2c-D3 handles them by event type in either case. R1 and R2 closing is fiber's rule and is accepted (a 1-2 px move is a click, and orbits the camera under 1°).
- **Prediction from the source** (not evidence): O20, O20-1 and RD close (net distance ≤ 2 px), so the guard is expected.

---

## 10. What does not change (do not build)

- The other three `<Canvas>`, `OrbitControls`' props, `autoRotate`, the camera, the orb click path (`navigate(ref)`), `agents.tsx`, `agentVRM.tsx`.
- `host.ts`, `roomUrl.ts`, `destinations.ts`, `navigate.ts`, `BridgeNotifications.tsx`, `useStore.ts` (no new field or action), `overlay.ts`, `AgentProfilePanel.tsx`.
- Escape's rule (S2-D6), the ✕ behaviour (closes even during a call), the host's displacement rule.
- The document-level outside-press closers (8, first bullet).
- The mobile and compact shells (slice 3).

---

## 11. Milestones

The build worktree only; never `D:\ProbOS\ui`, `--outDir` or `playwright.config.ts`. **Playwright and `npm ci` only when the orchestrator says the host is free** (the other lane's nightly gate). The live vessel serves `D:\ProbOS\ui\dist`: never build into it, never restart the vessel. `config/system.yaml` is never touched.

| M | Files | Focused gate | Exit | Budget |
|---|---|---|---|---|
| **M0** drift | none | the checks below | all hold | 15 calls |
| **M1** measure | the two configs and the spec with test S4 only (committed); the 9.1 line (never committed) | `npx playwright test -c playwright.ad1308s2c.config.ts -g "measurement"` (all 4 projects), with 9.1 applied; then revert 9.1 and confirm `git diff --stat -- ui/src` is empty | the matrix recorded for all projects; the S2c-D5 outcome stated; escapes empty | 50 calls |
| **M2** wiring | Section 1, and Section 2 if required; 6.1, 6.2, 6.3 | `npx vitest run src/navigation src/__tests__/CognitiveCanvas src/components/profile/__tests__/AgentProfilePanel.escape.ad1308s2.test.tsx src/components/profile/__tests__/AgentProfilePanel.copyLink.ad1308s2.test.tsx` and `npx tsc -b` | green; the only changed assertion is 6.3 | 70 calls |
| **M3** browser | tests S1-S3 added to the spec | `npx playwright test -c playwright.ad1308s2c.config.ts`; then `-c playwright.ad1308.config.ts`, `-c playwright.ad1308s2.config.ts`, `-c playwright.ad1308s2b.config.ts`; then `npm run build` in the build worktree | all green, escapes and browser errors empty | 80 calls |
| **M4** audit, mutations, trackers | `PROGRESS.md`, `DECISIONS.md`, the ledger via `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `--check` | section 12; section 13 | every mutant killed or explained | 60 calls |

**M1 note (2026-12-05; recorded on the slice's issue, comment 7436427191).** Chromium (ANGLE/d3d11), one worker per run, the Captain's literal one-line wiring in the working tree only (9.1; in no commit). The matrix was identical at `w390`, `w768`, `w1440` and `w390-touch`: **closed** R0, R1, R2, O20, O20-1, RC, RD, DC; **open** R3, R5, R20, MC, W, PE, EP; with touch, T-tap closed and T-drag20, T-out-back and T-pinch stayed open (Chromium sent no click after any of those three gestures that moved: a 20 px drag, a 20 px out and back, a 14 px pinch). The empty point was (300,12) at `w390` (93 candidate cells) and (36,36) at `w768` and `w1440` (697 and 1,751 cells). **Outcome: guard required.** O20 (path 20 px, net 0) and O20-1 (path 20 px, net 1) closed the room with a primary click on record and the path completed as planned, at every viewport; RD closed with no click (a contextmenu closes the room under the bare wiring), so it is not guard evidence. The first instrument pressed PE on the room's heading, which is its draggable title bar (the committed spec presses on the room's body); the matrix above is that first version's, and the decision rows did not depend on PE.

**M0 checks (stop on any failure).**
1. `git merge-base --is-ancestor 449b0cbe HEAD` (2b) and `git merge-base --is-ancestor 8f306eff HEAD` (2a) succeed.
2. `git diff --stat 40fafc43 HEAD -- ui/src/components/CognitiveCanvas.tsx ui/src/navigation ui/src/store/useStore.ts ui/src/components/profile/AgentProfilePanel.tsx ui/src/components/ui/overlay.ts ui/src/canvas/agents.tsx ui/src/navigation/__tests__/navigationPaths.ad1308.test.tsx ui/src/__tests__/CognitiveCanvas.fleetHook.test.tsx ui/e2e/ad1308s2b-band.spec.ts ui/package.json ui/package-lock.json`: only line shifts. Re-anchor every line in sections 1, 3, 4 and 8 by grep.
3. `rg -n onPointerMissed ui/src` returns only `navigationPaths.ad1308.test.tsx:201`; `ui/package-lock.json` still pins `@react-three/fiber` 9.5.0, and the build worktree's installed `node_modules/@react-three/fiber/dist/events-*.esm.js` still has `if (isClickEvent && !hits.length) {` followed by `if (delta <= 2) {`. A different fiber version or rule: stop, the contract's reading of a miss is void.
4. No `ui/*.config.ts` uses port 5205 (`rg -n "5205" ui --glob "*.config.ts"`), including any slice-3 config that landed meanwhile. If taken, use the next free odd port and say so.
5. `ui/src/__tests__/CognitiveCanvas.pointerMissed.ad1308s2c.test.tsx`, `ui/src/navigation/canvasMiss.ts` and `ui/e2e/ad1308s2c-canvas-miss.spec.ts` do not exist.
6. In the build worktree, `rg -n "PointerEvent" node_modules/jsdom/lib/jsdom/living/interfaces.js`: note whether jsdom defines `PointerEvent` (decides 6.2-5's event constructor).

**Staging.** Explicit paths; `git add -p` for the trackers; check `git diff --cached --stat`; never `prompts/_hxi_*`, `prompts/_TEMPLATE.md`, `prompts/ad-1308-s3*` or `config/system.yaml`.

---

## 12. Mutation table (the M3 tree; one campaign of record: record the base tree and each mutated file's sha256)

| # | File | Mutation | Killed by (Vitest) | Browser |
|---|---|---|---|---|
| 1 | `CognitiveCanvas.tsx` | drop the `onPointerMissed` prop | 6.2-1, 6.2-2 | S1 |
| 2 | `canvasMiss.ts` | drop the `event.type === 'click'` check | 6.1-4, 6.1-5, 6.2-3 | S2 (RC) |
| 3 | `canvasMiss.ts` | drop the `button === 0` check | 6.1-6 | n/a |
| 4 | `canvasMiss.ts` | drop the meeting check | 6.1-7, 6.2-4 | n/a |
| 5 | `canvasMiss.ts` | drop the no-room check (close always) | 6.1-3 | n/a |
| 6 | `canvasMiss.ts` | call `minimizeAgentProfile` instead | 6.1-1, 6.1-2 | n/a |
| 7 | `canvasMiss.ts` | also `setState({ bridgeOpen: false })` | 6.1-9 | S1 (1440 Bridge) |
| 8 | `canvasMiss.ts` | also clear `chatDrafts[agent]` | 6.1-1, 6.1-2 | S1 (draft kept) |
| 9 | `CognitiveCanvas.tsx` | restore the handler's miss branch | 6.3 | n/a |
| 10 | `canvasMiss.ts` | `setState({ activeProfileAgent: null })` instead of the action | 6.1-2, 6.1-8 | S1 (hash) |
| 11 | guard | slop by net distance (`up` vs `down`) instead of the path | 6.1-11, 6.2-5 | S2 (O20) |
| 12 | guard | `<= 2` becomes `<= 3` | 6.1-12 | n/a |
| 13 | guard | ignore `multi` | 6.1-13 | S3 (pinch) |
| 14 | guard | `cancel` does not set `cancelled` | 6.1-14 | n/a |
| 15 | guard | `wasClick()` true with no `down` | 6.1-15 | n/a |
| 16 | guard | a new `down` does not reset `maxDistance` | 6.1-16 | n/a |
| 17 | guard | bubble-phase wrapper handlers instead of capture | expected to survive | expected to survive: neither fiber nor OrbitControls stops a native pointer event's propagation (`OrbitControls.js:1149-1168`); explain if it survives |

Rows 11 to 17 exist only if Section 2 is built. Slice 1's row 16 is retired (replaced by row 9).

---

## 13. Section audit

| Section | Milestone | Proven by |
|---|---|---|
| 1 decision and wiring | M2 | 6.1-1 to 6.1-10, 6.2-1 to 6.2-4, 6.3; rows 1 to 10 |
| 2 guard (conditional) | M2 | 6.1-11 to 6.1-16, 6.2-5; rows 11 to 17 |
| 3 browser | M1, M3 | S4 (M1 matrix), S1, S2, S3; the slice-1, 2a and 2b specs green |

---

## 14. Dependencies

- 2a merged (`8f306eff`, #2052): draft keeping, the host, the address sync. 2b merged (`449b0cbe`, #2054): the band and room placement the empty point avoids.
- Independent of slice 3 (drafted in parallel). Files in common: none expected; if slice 3 edits `CognitiveCanvas.tsx`, the later one rebases.
- The gate, PR and merge follow `.github/agents/orchestrator.agent.md` (**Gate, Batch and Push**, **Selected gate**, **Nightly merge freeze**).

---

## 15. Tracking

**`PROGRESS.md`:**

```markdown
**AD-1308 slice 2c (2026-MM-DD), #1363 -- a click on empty canvas closes the crew room; UI only.**
- **The close.** A primary click on empty canvas closes the open room with the room's own Close action: the unsent text is kept, the crew link leaves the address, nothing else closes. Never during a live call.
- **Not a click.** A drag to orbit, a right-button pan, a wheel zoom, a touch drag and a pinch leave the room open [path guard: built / not needed, per the M1 matrix].
- **Not claimed.** In-room forms with their own state (the Work tab's create task) are lost on any close (2c-1); a canvas click with a room menu open closes both (2c-2); the phone shells are slice 3.
```

**`DECISIONS.md`:** append to 2a's "AD-1308 slice 2" entry:

```markdown
- *2c.* A click on empty canvas closes the crew room (Captain, #2034 F53) through `closeAgentProfile`, as Close and Escape do: a primary click only, never during a live call [, and only when one pointer stayed within 2 px along its whole path, because fiber measures only the net distance]. Meshes without handlers count as empty canvas. The canvas owns the empty-space close; the orb handler's miss branch is gone.
```

**Ledger:** regenerate, then `--check`. **`roadmap.md`:** nothing.

---

## 16. Acceptance criteria

0. M0 passes.
1. M1's matrix is recorded for `w390`, `w768`, `w1440` and `w390-touch`, with the S2c-D5 outcome, before any `ui/src` change is committed; 9.1's line is in no commit (`git log -p -- ui/src/components/CognitiveCanvas.tsx` shows no `onPointerMissed={() => useStore.getState().closeAgentProfile()}`).
2. Each milestone's Vitest list is green and `npx tsc -b` is clean. The only changed existing assertion is 6.3.
3. `npx playwright test -c playwright.ad1308s2c.config.ts` passes in all four projects, with escapes and browser errors empty; the slice-1, 2a and 2b configs pass.
4. At 390, 768 and 1440: a click on empty canvas closes the room and leaves the state the room's Close leaves; the unsent text returns on reopening (S1).
5. In the same viewports, no drag, right drag, right click or wheel zoom closes the room (S2); on touch, a tap closes and a drag or pinch does not (S3).
6. `npm run build` writes only the build worktree's `ui/dist`.
7. Every mutant in section 12 fails a named test, or its survival is explained.
8. `scripts/gen_ad_ledger.py --check` passes.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

---

## 17. Review brief (paste to the Diff Reviewer)

Claim: a primary empty-canvas click closes the crew room through `closeAgentProfile`; no other gesture or state does. Consumer that must accept it: the room's lifecycle and the address sync (state after a canvas close equals the state after ✕) and fiber 9.5.0's event layer. Verify: (1) every outcome other than `'closed'` writes nothing to the store; (2) the handler cannot close during a live call or on `contextmenu`/`dblclick`; (3) with the guard, the slop is the path maximum, a second pointer or a cancel defeats it, and the wrapper handlers are capture-phase; (4) the old miss branch is gone and 6.3 asserts the room stays; (5) the 9.1 line is in no commit; (6) no change outside the files in 4.2, 4.1, the tests, the spec, the configs and the trackers.

---

## 18. The Captain's live check (after he rebuilds `ui/dist`; no restart; about two minutes)

In his words: **with a room open, click empty canvas and the room closes. Drag to orbit and it stays open.** Also: type a few words in the room before the click, reopen the room, and the words are still there.

---

## 19. Follow-ups (`2c-N`; the orchestrator assigns F numbers on #2034)

| # | P | Finding | Evidence |
|---|---|---|---|
| 2c-1 | P2 | In-room forms with their own state lose typed input when the room closes by any trigger (✕, host displacement, now a canvas click). The Captain's "loses nothing" holds for the composer only. Options: keep those inputs in the store's drafts, or ask before closing a dirty form. | `ProfileWorkTab.tsx:308-309` (`createTitle` local state); drafts kept: `useStore.ts:683-684` |
| 2c-2 | P3 | Outside-press is not innermost-first: with a room menu open, one canvas click closes the menu (on `pointerdown`) and the room (on `click`), while Escape closes only the menu (S2-D6). No layer registry exists, and `aria-expanded` cannot serve as one (the screen-share trigger has none; `ConsultedEvidence.tsx:79` is a disclosure, not a layer). | `CallMenu.tsx:78`, `ProfileChatTab.tsx:690,712`; `rg -n aria-expanded ui/src/components/profile` (25.2) |
| 2c-3 | P3 | Rows PE and EP (a press that crosses between a panel and the canvas) are report-only; if M1 shows EP closing the room, file it. | 9.4 |

---

## 20. Prior Art and Blind Spots

- **Internal.** Slice 1's M5 probe (contract `:758`) and R6 (`:949`); 2a S2-D4 to S2-D6 (minimize vs close, the #1373 order, Escape's call rule) — absorbed: S2c-D2 and S2c-D4 follow them. No `docs/research/` study covers canvas pointer semantics (it is plumbing).
- **fiber's events documentation and source** ([pmnd.rs events](https://docs.pmnd.rs/react-three-fiber/api/events)): `onPointerMissed` is documented as a click that missed; the source shows the 2 px rule is the net distance. Absorbed: the guard measures the path.
- **Dismissable layers** ([Radix DismissableLayer](https://www.mintlify.com/radix-ui/primitives/api/dismissable-layer)): dismisses on `pointerdown` outside, to mimic OS layers. Rejected for the canvas: a drag to orbit starts with a `pointerdown`. Its innermost-layer-first idea is deferred (2c-2).
- **`docs/research/reference-projects.md`** (date used 2026-12-05): no listed project covers canvas picking or dismissal; the overdue `AG-UI` row (`never`) is an agent-UI streaming protocol, not relevant: considered, deferred.
- **Blind spots named:** right-button pan and contextmenu misses (S2c-D3), live calls (S2c-D4), scenery meshes (S2c-D9), out-and-back drags (S2c-D5), in-room forms (2c-1), in-room menus (2c-2), pointermove sampling (R1).

---

## 21. Risks not closed

| # | Risk | Status |
|---|---|---|
| R1 | Chromium aligns `pointermove` to frames, so a flick out and back within one frame reads as a click. | Accepted; a real orbit spans frames. |
| R2 | Headless Chromium with ANGLE and synthetic input is not the Captain's mouse or trackpad (tap-to-click jitter, high-DPI). | The Captain's live check (18). |
| R3 | `hasTouch` emulation on desktop Chromium is not a phone; the phone shells are slice 3. | Recorded in PROGRESS "Not claimed". |
| R4 | Auto-rotate moves the orbs; a chosen point could meet one. | The point is re-checked by hover before every row. |
| R5 | Removing the miss branch makes a hit on an orb index with no agent a no-op instead of a close. | Unreachable in practice (`agents.tsx:382`); recorded. |

---

## 22. Verified Against Codebase (2026-12-05, `40fafc43`)

### 22.1 Anchors (commands run; all read now)

```
git rev-parse HEAD                                   -> 40fafc432d7283e6b47438323086b15e09feeeff
git log --oneline -12 --first-parent                 -> 40fafc43 (#2059), 449b0cbe (#2054, 2b), 8f306eff (#2052, 2a)
git log --oneline -6 -- ui/src/components/CognitiveCanvas.tsx -> 33efb788 (slice 1 M3) newest
Read ui/src/components/CognitiveCanvas.tsx (whole)
  41-54  handleClick; 46-52 the else branch calling store.closeAgentProfile()
  81     wrapper div; 93 overlay pointerEvents none; 105-115 <Canvas> props; 141-151 OrbitControls (autoRotate={connected} 145)
Grep closeAgentProfile ui/src (non-test)
  useStore.ts:744, :1928; CognitiveCanvas.tsx:50; AgentProfilePanel.tsx:386, :780
Read useStore.ts:1923-1928 (closeAgentProfile), :2243-2255 (minimizeAgentProfile), :2990-3001 (drafts), :4251-4254 (__store, DEV)
Grep composerDrafts -> useStore.ts:684, :1805; ProfileChatTab.tsx:349
Read AgentProfilePanel.tsx:378-392 (useOverlayLifecycle, closeOnEscape !roomInMeeting), :778-787 (Close profile)
Read navigation/host.ts (whole): roomMeetingActive 59-67; openedSurfaces 89-96; surfacesToClose 105-122; CLOSE.room minimize 128
Read navigation/roomUrl.ts (whole): installRoomUrlSync 101-113
Grep navigation/destinations.ts: 22 { kind: 'room'; hostId; threadId }, 49 state.openGroupChatThread(ref.hostId, ref.threadId)
Read components/ui/overlay.ts:60-113: close on !open 82-86
Read fiber dist/events-5a94e5eb.esm.js (speech-hxi-1a node_modules)
  526-533 calculateDistance (net, rounded); 547 eventsObjects = internal.interaction
  767-772 pointerMissed (object handlers); 812 isClickEvent click|contextmenu|dblclick
  818-821 initialClick on pointerdown; 825-830 miss when !hits.length and delta <= 2
  16101-16112 DOM_EVENTS (no auxclick)
Grep fiber react-three-fiber.esm.js: 86 events.connect(eventSource ?? divRef.current)
Grep fiber declarations core/events.d.ts:56 onPointerMissed?: (event: MouseEvent) => void
Grep three OrbitControls.js: 113 mouseButtons RIGHT: MOUSE.PAN; 199 contextmenu listener; 1155 setPointerCapture
Grep drei core/OrbitControls.js:27 explDomElement = domElement || events.connected || gl.domElement
Versions: fiber package.json 9.5.0; three 0.172.0; lock :1875 drei 10.7.7, :1915 fiber 9.5.0, :5987 three 0.172.0
Read canvas/agents.tsx:372-441: mesh handlers 385-387, key agents-${count} 382, electrons raycast null 405, VRM onClick 436
Grep "<Canvas\b" ui/src (non-test) -> CognitiveCanvas.tsx:105, CrewAvatarPopout.tsx:326, MeetingView.tsx:159, ShipLayoutView.tsx:148
Grep "<CognitiveCanvas" ui/src (non-test) -> App.tsx:129 (mainViewer === 'canvas')
Read __tests__/CognitiveCanvas.fleetHook.test.tsx (whole): mocks 6-45, WebSocket stub 50-74
Read navigation/__tests__/navigationPaths.ad1308.test.tsx:20-49 (mocks), :185-212 (6.4-1, 6.4-2)
Read navigation/__tests__/singleEntry.guard.ad1308.test.ts (whole): polices openers only; requires CognitiveCanvas.tsx to exist (:39)
Read playwright.ad1308s2b.config.ts, vite.ad1308s2b.config.ts (whole); use-angle :22
Grep ports in ui/*.config.ts -> 5173, 5187, 5189, 5191, 5193, 5195, 5197, 5199, 5201
Read e2e/ad1308s2b-band.spec.ts:1-40, :195-239; Grep openApp :252, openAlphaByPalette :274
Read e2e/conversation-viewport.spec.ts:1286-1365 (orb picking, tap at :1352)
Read e2e/agent-telemetry.spec.ts:580-593
Read prompts/ad-1308-s1-...md :298, :758, :949; Grep 6.4-2 / row 16 -> :425, :715, :745
Read prompts/ad-1308-s2a-...md :101-102 (S2-D5, S2-D6)
Read ProfileWorkTab.tsx:296-309; ProfileChatTab.tsx:680-715; AgentTooltip.tsx:30-51; CallMenu.tsx:68-83
Grep package.json: jsdom ^29.0.0, vitest 4.1.12, @testing-library/react ^16.3.2, @playwright/test ^1.60.0
```

### 22.2 Absence Verified (2026-12-05)

```
CLAIM: nothing in ui/ (outside node_modules) sets onPointerMissed or a drag threshold
RUN:   Grep "onPointerMissed|dragThreshold|pointerMissed" ui (excluding node_modules)
FOUND: ui/src/navigation/__tests__/navigationPaths.ad1308.test.tsx:201 (a comment)
HOLDS: yes

CLAIM: no other canvas object carries a pointer handler (so scenery is empty canvas)
RUN:   Grep "on(Click|Pointer\w+|DoubleClick|ContextMenu|Wheel)=|<Html|dragThreshold|onPointerMissed" ui/src/canvas
FOUND: agents.tsx:385-387, :434-436; agentVRM.tsx:112-114
HOLDS: yes (no <Html> overlay inside the canvas either)

CLAIM: the pointer and outside-press handlers in ui/src (non-test) are the ones in section 8
RUN:   Grep "onPointer(Down|Up|Move)(Capture)?=|addEventListener\(['\"](pointerdown|pointerup|click|mousedown)" ui/src (non-test)
FOUND: agents.tsx:385; AgentTooltip.tsx:46; IntentSurface.tsx:200; CameraPreviewPanel.tsx:210,248; MobileShell.tsx:167-168;
       CognitiveCanvas.tsx:58; SpatialExplorerPanel.tsx:198-200,272-274; WorkBoard.tsx:472,566; ShipNav.tsx:60;
       ThreadSidebar.tsx:344; ProjectContextMenu.tsx:47; MoveToProjectMenu.tsx:46; CallMenu.tsx:78; ProfileChatTab.tsx:690,712
HOLDS: yes

CLAIM: no existing test mocks Canvas to read its props, and no ?raw test pins CognitiveCanvas's source text
RUN:   Grep "vi\.mock\(['\"]@react-three/(fiber|drei)|CognitiveCanvas|onPointerMissed" ui/src/**/__tests__/**
       Grep "\?raw" ui/src -> 31 files; none imports CognitiveCanvas.tsx?raw (singleEntry.guard globs all sources but matches opener names only)
FOUND: Canvas mocks return null or pass through; CognitiveCanvas.fleetHook.test.tsx renders CognitiveCanvas with Canvas -> null
HOLDS: yes

CLAIM: the room's menus cannot be found by aria-expanded
RUN:   Grep "aria-expanded" ui/src/components/profile (non-test)
FOUND: CallMenu.tsx:117, ConsultedEvidence.tsx:79, ProfileChatTab.tsx:3062 (mic only)
HOLDS: yes (no screen-share trigger; ConsultedEvidence is a disclosure)

CLAIM: no ad1308s2c config, spec or module exists yet
RUN:   Glob ui/{playwright,vite}.ad1308*.config.ts; Glob ui/e2e/ad1308*; Glob prompts/ad-1308*
FOUND: ad1308, ad1308s2, ad1308s2b configs and specs only; prompts s1, s2a, s2b
HOLDS: yes
```

### 22.3 Drift against the anchors the brief and earlier contracts cite

| Anchor as cited | Where | Now (`40fafc43`) | Status |
|---|---|---|---|
| fiber `events-5a94e5eb.esm.js:823-830` | F53 row; slice 1 `:298`, `:1017` | `:823-830` (miss block) | holds |
| fiber `:770`, `:803` | the brief | `:770` object `onPointerMissed`; `:803` reads the root `onPointerMissed` | holds |
| `navigationPaths.ad1308.test.tsx:201` | F53 row | `:201` comment | holds |
| the handler's empty-space branch `CognitiveCanvas.tsx:43-49` | slice 1 `:298` (pre-build) | `:46-52` | moved +3 (slice 1 M3 added `crewRefForInstance`/`navigate`) |
| test 6.4-2 | slice 1 `:425`, `:715` | `navigationPaths.ad1308.test.tsx:198-212` | holds (content as slice 1 corrected it) |
| slice 1 mutation row 16 | slice 1 `:715`, `:745` | retired by S2c-D6, replaced by row 9 | changed by this slice |
| `closeAgentProfile` `useStore.ts:1928` | 2a S2-D5 | `:1928` | holds |
| `minimizeAgentProfile` `useStore.ts:2243-2255` | 2a S2-D4 | `:2243-2255` | holds |
| drafts `useStore.ts:683-684` | 2a S2-D4 | `:683-684` | holds |
| `closeOnEscape: !roomInMeeting` | 2a S2-D6 | `AgentProfilePanel.tsx:390` | holds |
| `use-angle=d3d11` | 2b config | `playwright.ad1308s2b.config.ts:22` | holds |
| isolation `beforeEach`/`afterEach` | 2b spec | `ad1308s2b-band.spec.ts:213-232` | holds |
| fiber/drei/three versions | — | read in `speech-hxi-1a` node_modules; equal to this tree's lock | holds (M0 check 3 re-checks in the build worktree) |

---

## 23. Execution instructions

1. M0 (fail closed). 2. When the orchestrator says the host is free: M1, with 9.1 applied only in the working tree; record the matrix and the outcome; revert 9.1; commit the configs and the measurement-only spec. 3. M2 per the outcome; Diff Reviewer with section 17. 4. M3. 5. M4. 6. The orchestrator runs the broad gate and owns the PR (`Refs #1363.`).

---

## 24. Build notes (2026-12-05, the orchestrator): where the build departed from this contract

The sections above are as drafted. These are the places the build departed from them or corrected them, with the evidence; where they disagree, these win.

1. **M1's outcome is "guard required"** (the note in section 11). S2c-D5's prediction held.
2. **The guard watches the document, not the wrapper (changes 4.1, 4.2, 6.2-5 and row 17).** M2's first guard took its pointer events from capture handlers on the wrapper `div`, as 4.2 says. Review round 1 found it blind to a pointer over a sibling panel: OrbitControls follows the pointer on the canvas's `ownerDocument` (three-stdlib `OrbitControls.js:619-620`; no `setPointerCapture` for a mouse), so a press on the canvas, a drag onto the room and back to the start read as "never moved", fiber reported the click as a miss and the room closed. The browser spec's row XO (one jump onto the room's body and one back) reproduced it in Chromium at 390, 768 and 1440 px on the first guard and stays open on the repaired one. The wrapper keeps only `onPointerDownCapture` (the press must start inside it); `pointermove`, `pointerup` and `pointercancel` are registered once on the wrapper's owner document with `capture: true` and removed in the effect's cleanup. Cases 6.2-6 (an orbit over a sibling panel and back leaves the room open), 6.2-7 (a release over a panel leaves nothing down, so a later finger tap closes) and 6.2-8 (unmounting removes what mounting added) were written first and failed against the first guard.
3. **`cancel` of a pointer that is not down changes nothing** (case 6.1-19). 4.1 says `cancel` sets `cancelled`; once the document delivers every pointer's cancel, a foreign cancel (a finger whose scroll on a panel the browser cancelled) must not undo a click.
4. **Counts.** 4's "21 Vitest cases" became 27 new cases (6.1: 19, 6.2: 8: the contract's 6.1-1 to 6.1-16 and 6.2-1 to 6.2-5, plus 6.1-17 the stale press, 6.1-18 the primary rule, 6.1-19 the foreign cancel and 6.2-6 to 6.2-8) and one changed assertion (6.3). The spec has four tests (S1 and S2 are two tests; 9.2 named one title with two parts), in four projects: 16 listed, 11 run, 5 skipped by design.
5. **Rows.** M3 added row XO to 9.4's matrix. PE presses on the room's body, not its heading: the heading is the room's draggable title bar, so the first version moved the room under the pointer and the release never reached the canvas.
6. **Citations.** The OrbitControls cites in S2c-D3, 4.3 and row 17 are for `three/examples`; production drei imports `three-stdlib`'s (a mouse press sets no pointer capture and the listeners are on the document; RIGHT is PAN in both). fiber's content-hashed chunk name (`events-5a94e5eb.esm.js`) will not survive a fiber update; the code cites the version and the rule. M0 check 6 proved only that jsdom's `PointerEvent` carries `clientX`: it defaults `isPrimary` to false, so the 6.2 events pass `isPrimary: true` and `pointerId: 1`.
7. **Mutation (section 12).** Row 2 is killed by 6.1-5 and by the button-0 `contextmenu` variants added to 6.1-4 and 6.2-3, not by the button-2 variants as written. Rows 18 to 28 were added: 18 the primary rule, 19 distance from the previous sample, 20 an `up` that does not release its pointer, 21 a gesture rebuilt on every render, 22 and 23 the document `pointermove` and `pointerup` registrations, 24 the cleanup, 25 an unconditional `cancel`, 26 round 1's wrapper-only wiring, 27 the `pointercancel` registration, 28 `capture: false`. The campaign of record (campaign tree at `0a9b7c45`) ran all 28: 26 killed; row 17 survives as expected; **row 15 survives and is equivalent**: `primary` starts false and only `down` assigns it, so `started && primary` is `primary`. Ten more mutants prepared by the orchestrator (rows 11, 18, 19, 20, 21, 22, 23, 24, 25, 26) were run by the reviewer: all killed by their expected cases. One gap is recorded, not closed: the document `pointercancel` glue is pinned by 6.2-8's registration check and, at the gesture level, by 6.1-14 and 6.1-19, but no 6.2 case dispatches a `pointercancel`, so a listener that called `gesture.up(e)` instead of `gesture.cancel(e)` would survive (not run; a browser or touch scroll cancel is followed by no click anyway).
8. **Follow-ups (section 19), as filed after the merge.** 2c-1 is F84 and 2c-2 is F85. 2c-3 is closed: EP and PE closed nothing in the matrix. New: **F86 (P3)**, two gesture edges, neither one a regression. (a) An origin with no finite coordinates (NaN or missing) and no `move` still reads as a click, because the path maximum starts at 0: the close is permitted (injected-only: real events carry finite coordinates; with a `move`, the distance is NaN and the click is refused). (b) A press whose release never arrives (the window lost focus mid-press) leaves its id in the guard's down-set, so a later pointer's tap reads as a second pointer and closes nothing until that stale pointer's next press, release or cancel clears the entry (a mouse has one pointer id, so its next release or press does; the Close button and Escape still work). New: **F87 (P2, injected-only)**, two gaps in the spec's assertions, found by the M3 review (round 1) and not repaired: the evidence "a click reached the canvas" (S1 `clickEmptyCanvas`; S2 rows O20, O20-1 and XO) accepts a click on any target (`sawEvent` matches `click@<target>`), although every recorded row shows `click@canvas`; and S3 asserts neither two touches (two downs, two ups, pointer type touch) for T-pinch nor, as S2 does, that the room still open after a non-closing row is alpha's.
9. **Real-browser evidence** (Chromium through the capped runner, one worker, the build worktree's tree and a snapshot of it): the first guard failed S2 on XO alone at all three mouse viewports; on the repaired code the slice's spec passes 11 tests (and again, 11 passed and 5 skipped, after the M3 review's round-1 repair of the spec), the slice 1, 2a and 2b specs pass (15, 18, 18) and `npm run build` exits 0. The Captain's live check (section 18) is the one thing no run here replaces: a real mouse or trackpad. Every browser input here is Chromium-dispatched (Playwright's mouse and tap, touch through CDP); physical devices, screen readers and other browsers were not run.
10. **Trackers (section 15).** `DECISIONS.md` carries a standalone, newest-first entry for slice 2c, in the style of 2a's and 2b's entries, not the append to 2a's "AD-1308 slice 2" entry that section 15 plans. `PROGRESS.md` has the entry section 15 drafts, with the final facts. `roadmap.md` is unchanged.
11. **The plan's "never" sentences** (section 0, S2c-D7, 16.5: a drag, a right drag, a right click, a wheel zoom, a touch drag or a pinch "never" closes the room) are claims about the measured gestures: R3, R5, R20, O20, O20-1, XO, RC, RD, W (mouse) and T-drag20, T-out-back, T-pinch (touch), each from a freshly opened room at an empty point, in Chromium. The unit cases hold the rule for any path (6.1), the matrix holds the real input.
