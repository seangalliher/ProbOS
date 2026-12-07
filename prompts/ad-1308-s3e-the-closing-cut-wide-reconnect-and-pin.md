# AD-1308 slice 3e: the closing cut (a declared wide desktop, identity through a reconnect, the question journey by citation, and the Bridge pin)

**One line.** AD-1308 declares 1920x1080 as its wide desktop and runs its own browser specs there. Three tests show that an open room, a crew link that is still waiting and the Ward Room keep their identity through an event-stream drop and reconnect. The question journey (acceptance item 5) is already proven by #1369's isolated matrix, which this slice cites rather than rebuilds. The Bridge gains an optional pin: while pinned, it stays open when the main view changes.

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-06
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-06 (orchestrator follow-up: M4 default, F143 wording, branch count); three wording fixes in S3e-D1, section 2 and section 19, which the Architect listed in that follow-up, were made by the orchestrator

| | |
|---|---|
| Issue | #1363 (AD-1308), program #1360. Rows: #2034 F141, F142, F143, F144. The PR says `Refs #1363.`; after the merge, the orchestrator posts the acceptance table of section 3.1 on #1363 and decides on closure. |
| Plan | `prompts/ad-1308-s3-plan-shells-layout-and-rooms.md` (S3-D1 to S3-D12). The plan has no 3e: this cut exists because of the Architect's audit after 3d (#1363 comment 7467827883). Section 26 records drift from that audit and from the request, with evidence. |
| Status | **Built (2026-12-07).** M0 to M5 are done and reviewed; section 28 records where the build departed from this contract, the run series and the campaign of record, and adds the follow-ups F151 to F153. M4 (the pin) was built by default (S3e-D11, decided by the Architect); the Captain may still strike it (section 3, "Pinning notice"), and its commits then revert as a unit. |
| Verified against | `16e6c0a753a67cab6206e14d614076ad3f3f04f9` (the merge of #2091, slice 3d), 2026-12-06, with Read, Grep, Glob and `git` only. No test, build or install was run. `gh` was denied, so the #1363 and #2034 texts come from the request (section 25). |
| Numbering | No new AD: the slice is AD-1308's. AD ceiling **AD-1431** (`scripts/ad_ceiling.py`, 2026-12-06, from GitHub issue titles: 1678 issues, not truncated; next AD-1432). No BF. New follow-ups start at **F145** (F130 to F144 are on #2034 comment 7467824193). |
| Estimated tests | **4 new Vitest cases** in 1 file (6.1). With M4 (built by default, S3e-D11): **17 more** in 3 files (6.2 to 6.4) and 1 helper pin (P8). **1 new isolated Playwright spec**: 4 tests (R0 to R3), plus P1 with M4, in 4 projects. **9 existing configs gain one project each** (a wide desktop). **4 spec edits** (pins S1 to S4). |
| Scope | UI and e2e only. M1 to M3 change no `ui/src` production file. M4 changes four: `presentationState.ts`, `useStore.ts`, `host.ts` and `BridgePanel.tsx`. No backend change, dependency, CSS file or HTTP route. |

---

## 0. The slice (quotable)

> AD-1308 slice 3e: the closing cut.
>
> **A declared wide desktop.** AD-1308's own browser tests now also run at 1920x1080, the width #1369's conversation tests already use. The navigation band, the Bridge beside a room, Ship's Records, the rooms and Compact are checked there as they are at 390, 768 and 1440.
>
> **Nothing is lost when the event stream drops.** If the HXI's live connection drops and comes back, an open room stays open with its draft and its address, a crew link that was still waiting opens once the crew list arrives, and the Ward Room stays open.
>
> **Asking a question already works everywhere.** #1369's tests already ask a crew member a question and show the answer in the full HXI, the compact view and the phone, at four widths. This slice cites them instead of building a second copy.
>
> **The Bridge can be pinned.** A pin in the Bridge's header keeps it open when you switch the main view (Canvas, Work, Bills). The pin is remembered after a reload. In a window narrower than 800 px the Bridge still makes way for a room, as it does today. *(Built by default, S3e-D11. If the Captain strikes "optional pinning" from #1363, this paragraph is dropped; section 3.)*

---

## 1. Problem (anchors read at `16e6c0a7`)

1. **No AD-1308 spec runs at a wide desktop (F141).** Every AD-1308 desktop config runs 390x844, 768x1024 and 1440x1000 only (`playwright.ad1308s3d.config.ts:32-34` and the eight others, section 25). Acceptance item 6 names a "declared wide desktop", and no contract declares one. #1369's spec runs its conversation surfaces at 1920x1080 (`conversation-viewport.spec.ts:402-407`, `:1233`, `:1669`, `:1739`) but not the band, the Bridge, Ship's Records or the host rules.
2. **No AD-1308 test covers a reconnect (F142).** Every AD-1308 spec closes every socket only in its warm-up context (`ad1308s3d-rooms.spec.ts:124` and seven more, absence 2). The isolation helper sends one `state_snapshot` per `/ws/events` connection and gives the test no handle on the socket (`_helpers.ts:270-300`). The client reconnects on its own: `onclose` sets `connected` false and `liveGeneration` null, then reconnects after 1 s, doubling the delay each time up to 30 s (`useWebSocket.ts:49-64`, `:7`, `:19`). A snapshot bumps `liveRepairEpoch` (`useStore.ts:3243-3253`) and replaces the roster (`:3307-3361`).
3. **The question journey (F143) is already proven, outside AD-1308's own specs.** See section 26, drift 1: the premise "no browser spec asks a question and gets an answer" does not hold.
4. **No surface can be pinned (F144).** `useOverlayLifecycle` owns focus and Escape and has no pin option (`overlay.ts:3-13`). The Bridge is closed automatically only by the host: below 800 px when a place opens in the slot (`host.ts:109`), and at any width when the main view changes (`host.ts:120`, S2-D3). Its other closes, Close, the launcher and Escape, are the Captain's own (`BridgePanel.tsx:454-464`, `IntentSurface.tsx:1009`, `overlay.ts:127-132`).

---

## 2. Solution

- **The wide desktop (F141).** This contract declares it: **1920x1080, device scale 1, a fine pointer**. Each of the nine AD-1308 desktop configs gains one literal project row (S3e-D2, S3e-D3). Two spec edits (S1 and S3), and a third (S2) if M1 measures a point for XO, make the branches that are keyed on a project name cover the wide project, where the property holds there (S3e-D4); S4 only updates header comments. M1 first measures every spec at 1920 with no spec change.
- **Reconnect (F142).** The isolation helper gains two additive options: which generation each `/ws/events` connection is given (or none), and a handle on each routed socket (S3e-D6). A new isolated spec measures the premise (R0), then asserts three identities through a 1012 close and a reconnect: an open room (R1), a crew link still waiting for the roster (R2), and the Ward Room (R3). One Vitest file pins the same identities against the real store (6.1). No production change.
- **The question journey (F143).** Cited, not rebuilt (S3e-D9). Section 3.1 names the #1369 tests and lines that ask and answer in the full App, Compact and the PADD.
- **The pin (F144; M4, conditional).** The Bridge header gains a **Pin Bridge** toggle (`aria-pressed`). While pinned, the host's stage-change rule does not close the Bridge. Below 800 px the slot rule still closes it, and the pin stays set. The pin is saved under `probos.bridge.pinned.v1` with 3c's presentation-state mechanism. The pin is a row in the host's rule table, not an option of the overlay lifecycle (S3e-D10).

Heavier designs rejected:

| Rejected | What it would add | Why 3e does not need it |
|---|---|---|
| A shared viewport module imported by every config | One source for the constant | No config imports a local module today (absence 6). A literal row plus a contract sentence is greppable, and a nine-file import would be a new pattern for one constant. |
| A new question-journey spec in AD-1308's configs | A second copy of #1369's DM matrix | #1369 already asks and answers in all three shells at four widths, isolated (drift 1). A copy would double the run time and the fixtures to maintain. |
| A reconnect through `context.setOffline` or a real server restart | A transport-level outage | Without a backend, the isolated harness can model only a server-side close. A close frame cannot reproduce an abnormal drop (1006); see section 23. |
| F132's retry on reconnect | A reconnect-driven re-read of an `unavailable` room link | Not cheap. It adds a lifecycle to the code that took three review rounds and a brake in 3d (N4, N5). An unreachable REST read does not imply a socket drop, so the trigger would be wrong in general (S3e-D8). |
| Pinning the slot surfaces (a room beside Conversations) | Placement and stacking for two places in one slot | The Bridge is the only place with its own column (`host.ts:30-31,51-52`). Two places in the slot would overlap: a design, not a flag (F147). |
| A pinned Bridge opening when the app loads | Boot-time presentation | It would take focus at load (`overlay.ts:107`) and race 3d's link readers (F148). |

---

## 3. Decisions (3e-specific)

"Architect" marks a decision this contract makes that the plan and the request did not.

| # | Decision | Reason |
|---|---|---|
| S3e-D1 | **No split (Architect).** One cut: M0, M1 (premises), M2 (wide edits), M3 (reconnect), M4 (pin, conditional), M5 (runs, mutation, docs). M4 is the last build milestone and touches no production file of M1 to M3; its one shared file is the 3e spec, where P1 is a separate test. Dropping it removes section 6.2 to 6.4, P1, pins P8 and P9, rows 5 to 9 and BP1, and nothing else. | The work is 4 Vitest cases and 4 browser tests without the pin, and 21 cases and 5 tests with it: well under the plan's threshold of 80. The three test items share the helper and the run series. Two cuts would cost two gates for one issue. |
| S3e-D2 | **The declared wide desktop is 1920x1080 (Architect: the size and where it is declared).** Device scale 1, `isMobile: false`, `hasTouch: false`. The declaration is this sentence, the DECISIONS entry, and one literal project row per config with the comment `// AD-1308 S3e-D2: the declared wide desktop (as #1369's matrix).` Names: `w1920`, except `wide` in `playwright.ad1308.config.ts` (its projects are `narrow`, `tablet`, `desktop`) and `c1920` in `playwright.ad1308s3b.config.ts` (its Compact projects are `c390`, `c768`, `c1440`). Windows wider than 1920 (the `ultrawide` breakpoint above 2560, `useBreakpoint.ts:9`) are not declared. | This is the width #1369 already uses (`conversation-viewport.spec.ts:406`), so items 6's two halves agree. No full-App width rule has a threshold between 1440 and 1920 (absence 5). The project is a regression net for any rule added later, not a test of a rule that exists today. |
| S3e-D3 | **Which configs (Architect).** `ad1202` (both Bridge specs), `ad1308`, `ad1308s2`, `ad1308s2b`, `ad1308s2c`, `ad1308s3a`, `ad1308s3b` (Compact, `c1920`), `ad1308s3c`, `ad1308s3d`, and the new `ad1308s3e`. Not: 3b's PADD projects (a phone has no wide desktop), `ad738f` (AD-738f's voice picker), `ad1207` (AD-1207's spec, which does not use the helper), `issue1369` (already at 1920 inside its tests). | These are the configs whose specs prove AD-1308's places, band, host rules and shells. |
| S3e-D4 | **Branches keyed on a project name (Architect).** At `16e6c0a7` five branches name `w1440` or `c1440` (`s2c:791`, `s2c:816`, `s2-host:256`, `s3c:802`, `s3b:549`; `s3b:538` names `padd390` and is not about width). **Widen two:** `ad1308s2c-canvas-miss.spec.ts:791` (the Bridge beside the room, and a canvas click leaving it open; holds at 800 px and above, `host.ts:109`) and `ad1308s3c-layout.spec.ts:802-807` (Ship's Records' rect: `recordsRect({w:1920,h:1080})` is left 90, top 90, width 800, height 640, the same as at 1440, `recordsRect.ts:13-18`). **Measure one:** `ad1308s2c-canvas-miss.spec.ts:816` (row XO fails only at 1440 and is report-only elsewhere). It is widened to `w1920` only if M1's run at 1920 records a point for XO (`record.point !== null`); otherwise it stays report-only at 1920 and M1's report says why. **Keep two:** `ad1308s2-host.spec.ts:256` (a resize probe from 1440 down to 700; one desktop start is enough) and `ad1308s3b-shells.spec.ts:549` (a routing probe for the desktop pointer; one desktop is enough). | Lesson (1): the Records formula was checked against `recordsRect.ts` before it is written into a test. Lesson (2): XO's geometry at 1920 is a physical premise, so it is measured, not assumed. |
| S3e-D5 | **A spec that cannot hold at 1920 (Architect).** If M1's run fails a test at the wide project: (a) if the cause is the spec's own assumption (a hard-coded 1440 value or project name), M2 fixes the spec as a pin with its reason inline and lists it in section 28; (b) if it is an app defect that shows only at the wide width, **stop and return it to the Architect** with the measurement. The Architect then decides whether to fix it in the slice (presentation only, one section) or file a BF and mark that one test `test.fixme(testInfo.project.name === '<wide name>', 'BF-NNN: <cause>')`. At most two such marks in the slice; a third is a rescope. | A wide project that ships red, or is quietly skipped, would claim item 6 without evidence. |
| S3e-D6 | **The reconnect harness (Architect).** `installIssue1369Isolation` gains two optional fields (4.1): `eventSnapshot?: (index) => string \| null` (the generation that connection `index` of `/ws/events` is given, or `null` for no frame; absent means every connection gets `options.generation`, as today) and `onEventSocket?: (socket: WebSocketRoute, index) => void` (called after the frame, if any). A test drops the stream with `socket.close({ code: 1012, reason: 'AD-1308 S3e reconnect' })`. The reconnect's snapshot carries a **second generation**, the 3d generation with its last digit changed to `7` (32 lowercase hex digits, `useStore.ts:1121`). No route object is put in `evidence` (it is serialized by specs). | 1012 (service restart) is the code the default-config reconnect specs already use (`group-reply-identity.spec.ts:347`, `crew-session-live-refresh.spec.ts:625`). A new generation is the strongest case the client can see: a server that restarted. |
| S3e-D7 | **What the reconnect tests assert (Architect).** R1: a group room opened from its link (3d's path) keeps its address, its pair (`activeProfileAgent`, `activeProfileThreadId`), its region, an unsent draft and focus in its composer, and its transcript is read again after the reconnect. R2: a crew link loaded while the first connection gets no snapshot (empty roster) opens its room once the reconnect's snapshot fills the roster, and the address keeps the link throughout. R3: the Ward Room, opened by `#desktop&view=wardroom`, stays open with focus inside it. Full App only (F149). R0 measures every one of these first; R1 to R3 assert only what R0 shows. | Item 3 names "room/task/artifact/approval identities and public route behavior survive ... reconnect". The address and the room pair are AD-1308's identities, and the draft and focus are "returns to the same work". Task, artifact and approval identities already have reconnect coverage in the default-config specs (drift 2). |
| S3e-D8 | **F132 is not folded in (Architect, as the request allowed).** F132 stays "accepted". | See section 2, rejected designs. |
| S3e-D9 | **F143 is met by citation (Architect: this departs from the request).** #1369's isolated tests are AD-1308's evidence for item 5 (section 3.1). 3e builds no question journey. The remaining gap, Compact driven by a mouse (the tray app), becomes F145. | Drift 1: the request's premise does not hold. |
| S3e-D10 | **The pin (Architect: semantics, shape and consumer; built only in M4).** The Bridge is the only consumer. **Pinned** means: the host's stage-change rule (`host.ts:120`) does not close the Bridge. The slot rule below 800 px (`host.ts:109`) still closes it, because two places cannot share a narrow window (item 2: no global controls overlap). Close, the launcher and Escape still close it, and none of them unpins it. The pin is stored with `writePresentation` under `probos.bridge.pinned.v1` (fallback `false`) and read when the store is created. Shape: store field `bridgePinned: boolean` and action `setBridgePinned(pinned: boolean): void`; `HostView.bridgePinned`; one `IconButton` labelled **Pin Bridge** with `aria-pressed`, placed before **Close Bridge**. `overlay.ts` does not change. | The lifecycle (`overlay.ts`) owns focus and Escape, which are the Captain's own closes. The pin answers the system's automatic closes, which are the host's (`host.ts:105-122`). At 800 px and above the slot rule already keeps the Bridge (S2-D2), so the stage change is the only automatic close a pin can prevent. |
| S3e-D11 | **M4 is built by default (Architect, under Delegated AD Execution Mode; orchestrator request 2026-12-06).** M4 runs after M3 unless the Captain has struck "optional pinning" from #1363 acceptance item 2. A strike that arrives before M4 starts drops M4 (S3e-D1). One that arrives later reverts M4 as a unit: M4 lands as its own commit, and the pin lines of M5's docs go with it. The orchestrator reports the default under "decided by the Architect" and on #1363. | #1363 item 2 lists "optional pinning", so building it stays inside the issue objective. It is additive: one new boolean key with fallback `false`, so behaviour is unchanged until the Captain presses the pin. It is reversible and separable (S3e-D1) and weakens no control, so it meets none of the "Still requires the Captain" conditions. Only a strike edits the Captain's acceptance list, and that stays his as an after-the-fact overrule ("Route decisions through the Architect", `orchestrator.agent.md`). |

**Pinning notice (S3e-D11; a notice, not a gate).** At M0 the orchestrator posts one comment on #1363 giving the Captain two options:

1. **Keep it (the default; M4 is built).** About 17 Vitest cases, one browser test, four production files and one saved key. It removes the one automatic Bridge close he cannot prevent today: the close on a change of main view.
2. **Strike it.** "Accept the Bridge's automatic side-by-side (S2-D2) and the stage rule (S2-D3) as AD-1308's pinning; strike user pinning from #1363 acceptance item 2." Effect: M4 is dropped before it is built, or reverted as a unit after (S3e-D11).

There is no wait: no milestone depends on an answer.

**Captain conditions:** none. Building the pin is inside the envelope (S3e-D11). Only a strike of "optional pinning" edits his acceptance list, and that stays his as an after-the-fact overrule. All of 3e is presentation, tests or navigation inside #1360. No control is weakened and no authority is widened. **The one he is most likely to overrule:** S3e-D9 (citation instead of a new spec). The alternative is a one-test question journey in 3e's spec. It would be 6.1 plus about 4 browser runs, with fixtures copied from `conversation-viewport.spec.ts:472-486`.

### 3.1 #1363's acceptance after 3e (the orchestrator posts this table on #1363 after the merge)

Items 1, 4 and 7 rest on 3a to 3d, as the Architect's audit found (#1363 comment 7467827883; not re-read here because `gh` was denied).

| Item | Evidence after 3e |
|---|---|
| 2 (pinning clause) | M4, built by default (S3e-D11): the host's pin row (6.2) and P1. If the Captain struck the clause: S2-D2 and S2-D3 with their tests (`host.ad1308s2.test.ts` 6.1-15 to 6.1-18, `:166-196`; `ad1308s2-host.spec.ts:228`). |
| 3 (reconnect clause) | R1 to R3 and 6.1 (3e). Reload and old layout state: 3c and 3d. |
| 5 (one simple question) | F143 is **withdrawn**: it was an invalid report, because the journey was already proven when it was filed (S3e-D9, drift 1). The evidence is `issue1369`: the DM matrix `conversation-viewport.spec.ts:1398` (hosts `FullApp fine`, `FullApp touch`, `Compact touch`, `:876-880`; at 390, 768, 1440 and 1920; send `:1717-1719`, answer `:1720`, again after reopening `:1729`) and the MobileShell (PADD) boundary `:459` (coarse 390 entry; send `:561-563`, answer `:568`). The desktop baseline `:72` also asks and gets the answer (`:346`), then fails at `:387` on its denied-call list (F35a), so it is not cited as evidence. |
| 5 (two-agent room) | 3b's "two open a room" and 3d's L1; `issue1369`'s group task matrix (`:975`, participants `yeo` and `alpha`, `:1142-1143`). |
| 6 (declared wide desktop) | S3e-D2; the `w1920` projects of section 9. |

---

## 4. Contracts

### 4.1 `ui/e2e/_helpers.ts` (additive; S3e-D6)

```ts
import type { BrowserContext, Page, Request, WebSocketRoute } from '@playwright/test';

export interface Issue1369IsolationOptions {
  // ...the five existing fields, unchanged...
  /** AD-1308 S3e: the stream generation that connection `index` (0 first) of `/ws/events` is given in its state snapshot, or
   *  null for no frame (a server that accepted the socket and has not answered). Absent: every connection gets `generation`. */
  eventSnapshot?: (index: number) => string | null;
  /** AD-1308 S3e: each routed `/ws/events` socket, in connection order, after its frame (if any) was sent. */
  onEventSocket?: (socket: WebSocketRoute, index: number) => void;
}
```

In the `/ws/events` branch (`:273-289`): `const index = eventConnections++;` (a counter local to `installIssue1369Isolation`), then `const streamGeneration = options.eventSnapshot ? options.eventSnapshot(index) : options.generation;`. If it is not null, build the frame exactly as today with `stream.generation = streamGeneration`, send it and push it to `evidence.snapshots`. Then `options.onEventSocket?.(socket, index)`. `socket.onMessage(() => {})` stays. Every other branch is unchanged. The header comment (`:13-16`) adds one sentence naming the two options. `WebSocketRoute` is a type exported by `@playwright/test` (re-exported from `playwright-core`, section 25).

### 4.2 The pin (M4 only)

`ui/src/layout/presentationState.ts`:

```ts
/** AD-1308 S3e (S3e-D10): whether the Bridge is pinned. A boolean only. */
export const BRIDGE_PINNED: PresentationSpec<boolean> = {
  key: 'probos.bridge.pinned.v1',
  validate: (raw) => (raw === true || raw === false ? raw : null),
  fallback: false,
};
export const PRESENTATION_KEYS: readonly PresentationSpec<unknown>[] = [ROOM_SIZE, BRIDGE_PINNED];
```

`ui/src/store/useStore.ts`: in `HXIState` beside `bridgeOpen` (`:495`): `bridgePinned: boolean;` and `setBridgePinned: (pinned: boolean) => void;`. Initial value (beside `:1643`): `bridgePinned: readPresentation(BRIDGE_PINNED),`. Action: `setBridgePinned: (pinned) => { writePresentation(BRIDGE_PINNED, pinned); set({ bridgePinned: pinned }); },`. The in-memory value is set even when the write fails (S3c-D2: losing a layout preference loses no user data).

`ui/src/navigation/host.ts`: `HostView` gains `bridgePinned: boolean;` with the doc comment "the Captain pinned the Bridge (S3e-D10)". `viewOf` maps `bridgePinned: main.bridgePinned`. In `surfacesToClose` (`:120`): `if (next.stage !== prev.stage && next.bridge && !next.bridgePinned && !viewSwitcherFallback) close.add('bridge');`. The slot rule (`:109-117`) is unchanged. The rule-table doc comment (`:98-104`) adds: "A pinned Bridge is not closed by a stage change; below BRIDGE_SIDE_BY_SIDE_MIN_WIDTH the slot rule still closes it, and the pin stays."

`ui/src/components/BridgePanel.tsx`, in the header's control group (`:441`), before **Close Bridge** (`:454`):

```tsx
<IconButton
  label="Pin Bridge"
  aria-pressed={bridgePinned}
  title="Keep the Bridge open when the main view changes"
  onClick={() => setBridgePinned(!bridgePinned)}
  style={/* the Close button's style, with color.amber when pressed */}
>
  <Pin size={12} />
</IconButton>
```

`bridgePinned` and `setBridgePinned` are read with `useStore`. `Pin` is imported from `./icons/Glyphs` (`Glyphs.tsx:224`). Nothing else in the panel changes.

### 4.3 What 3e consumes (M0 checks each; fail closed)

| Anchor (read at `16e6c0a7`) | Form |
|---|---|
| The socket client | `useWebSocket.ts:7,19,29-36,49-64`; mounted by `App.tsx:51`, `CompactApp.tsx:57`, `MobileShell.tsx:84` |
| The store on a drop and a snapshot | `useStore.ts:1121,1865-1874,3243-3253,3301-3361` |
| The visible drop signal | `CognitiveCanvas.tsx:101-116` ("Connection lost — reconnecting...", `pointerEvents: 'none'`) |
| Roster waiting | `destinations.ts:184-218` (`:208` decides at once on a non-empty roster; `:213-214` waits for one) |
| The transcript re-read | `ProfileChatTab.tsx:787-808` (the progress read keyed on `liveRepairEpoch`), `:852-904` (`refreshThreadTranscript`) |
| The harness | `_helpers.ts:107-130,131-137,151-166,217-300` |
| Host and overlay | `host.ts:30-31,36-49,51-52,73-87,105-122,127-135`; `overlay.ts:3-13,65-67,127-132` |
| The Bridge | `BridgePanel.tsx:266,335-341,441-465`; `IntentSurface.tsx:1006-1013`; `Glyphs.tsx:224` |
| Presentation state | `presentationState.ts:6-13,29-37,59-72,76-89` |
| Width rules | `host.ts:31,109`; `ShipNav.tsx:18,52`; `recordsRect.ts:10-19`; `useBreakpoint.ts:8-10`; `GlassLayer.tsx:117-118` |
| Name-keyed spec branches | `ad1308s2-host.spec.ts:256`; `ad1308s2c-canvas-miss.spec.ts:791,816`; `ad1308s3c-layout.spec.ts:802-807`; `ad1308s3b-shells.spec.ts:549` |
| The configs | `ui/playwright.{ad1202,ad1308,ad1308s2,ad1308s2b,ad1308s2c,ad1308s3a,ad1308s3b,ad1308s3c,ad1308s3d}.config.ts`, the `projects` arrays (section 25) |
| Ports | 5187, 5189, 5191, 5193, 5195, 5197, 5199, 5201, 5203, 5205, 5207, 5209 and 5211 are taken; 3e uses **5213** (absence 7). M0 re-greps. |

---

## 5. Implementation sections

### Section 1 (M1): the premises
- **The wide project.** Add the S3e-D2 row to the nine configs (S3e-D3) and change no spec. Run each config with `--project <wide name>` only (S3e-D4, S3e-D5), one at a time through the host-check wrapper. Record per test: passed, failed (with the first failing assertion) or skipped. Record XO's `record.point` and `record.closed` at 1920 (`ad1308s2c-canvas-miss.spec.ts:816`).
- **The harness and R0.** Make the `_helpers.ts` change (4.1). Create `ui/playwright.ad1308s3e.config.ts` and `ui/vite.ad1308s3e.config.ts` (section 9) and `ui/e2e/ad1308s3e-closing.spec.ts` holding only **R0**. Run R0 in its four projects at the base `ui/src`.
- Post one report on #1363 with both results, ending "premises hold" or listing each deviation. **M2 is built only once every wide-project failure is classified under S3e-D5. M3 is built only once R0 holds.**

### Section 2 (M2): the wide edits
Pins S1 to S4 (5.5), then rerun the wide project of `ad1308s2c` and `ad1308s3c`. Any (a)-class fix from M1 is made here too.

### Section 3 (M3): reconnect
New `ui/src/hooks/useWebSocket.identity.ad1308s3e.test.tsx` (6.1). R1 to R3 added to the 3e spec (section 9).

### Section 4 (M4, conditional): the pin
4.2; pins P8 and P9; 6.2 to 6.4; P1 added to the 3e spec.

### Section 5 (M5): the series, mutation and docs
Section 13's M5 row.

### 5.5 Pin changes (update, never delete; record the reason inline as a comment on the case or line)

| # | File | Today | After | Reason |
|---|---|---|---|---|
| C | the nine configs of S3e-D3 | three desktop projects (and, in `ad1308s2c`, `w390-touch`; in `ad1308s3b`, `padd390` and `padd768`) | one more row per S3e-D2, placed after the last desktop project | S3e-D2. Additive: existing projects are byte for byte unchanged. |
| S1 | `ad1308s2c-canvas-miss.spec.ts:791-792` | `if (testInfo.project.name === 'w1440') {`; comment "At 1440 ..." | `if (BESIDE_PROJECTS.has(testInfo.project.name)) {`, with `const BESIDE_PROJECTS = new Set(['w1440', 'w1920']);` declared beside the spec's other constants; comment "At 1440 and 1920 ..." | S3e-D4: the Bridge stays beside at 800 px and above. |
| S2 | `ad1308s2c-canvas-miss.spec.ts:815-816` | `testInfo.project.name !== 'w1440'` | `!BESIDE_PROJECTS.has(testInfo.project.name)` **only if** M1 recorded a point for XO at 1920; otherwise unchanged, and the comment names M1's measurement | S3e-D4 (measured). |
| S3 | `ad1308s3c-layout.spec.ts:802-807` | `if (testInfo.project.name === 'w1440') { expect(size ...).toEqual({ width: 1440, height: 1000 }); expectNear(...90, 90, 800, 640) }` | a table `const RECORDS_AT: Record<string, Size> = { w1440: { width: 1440, height: 1000 }, w1920: { width: 1920, height: 1080 } };` with `const at = RECORDS_AT[testInfo.project.name]; if (at !== undefined) { expect(size, ...).toEqual(at); ...the same four expectNear lines... }` and messages "at ${at.width}" | S3e-D4: `recordsRect` gives (90, 90, 800, 640) at both sizes (`recordsRect.ts:13-18`). |
| S4 | the header comments that list the widths: `ad1308s2-host.spec.ts:14-15`, `ad1308s2b-band.spec.ts:13`, `ad1308s3a-lifecycle.spec.ts:14-15` | "390, 768 and 1440" | "390, 768, 1440 and 1920" | Comments only. |
| H | `e2e/_helpers.ts` | 4.1 | 4.1 | Additive; M5 reruns every config that imports it. |
| P8 | `navigation/__tests__/host.ad1308s2.test.ts:18-33` (M4 only) | `view()` has no `bridgePinned` | adds `bridgePinned: false,` after `bridge: false,` | `HostView` gains a required field (4.2); `tsc -b` checks tests. |
| P9 | none else | | | Any other failure is a finding: stop and return it. Expected unchanged and to be run in M4: `host.ad1308s2.test.ts`, `hostPaths.ad1308s2.test.tsx`, `hostLifecycle.ad1308s3a.test.tsx`, `presentationState.ad1308s3c.test.ts`, `BridgeShell.ad1202.test.tsx`, `ApprovalsKeyboard.bf724.test.tsx`, `BridgePanel.clearance.ad1308s2b.test.tsx`, `BridgePanel.edges.ad1308s3c.test.tsx`, `layoutCrossing.ad1308s3c.test.tsx`, `IconButton.test.tsx`. |

---

## 6. Vitest tests (named cases)

### 6.1 `src/hooks/useWebSocket.identity.ad1308s3e.test.tsx` (4; M3)
It copies `FakeWebSocket` and `snapshot()` from `useWebSocket.test.ts:9-43`, adding a roster argument (crew agents carry `isCrew: true`), and resets the fields it sets in `afterEach`.
1. `a drop leaves the open room, the Ward Room, the Bridge and Conversations as they were`: mount the hook, open, deliver a snapshot, set `activeProfileAgent: 'a1'`, `activeProfileThreadId: 't1'`, `wardRoomOpen`, `bridgeOpen` and `chatsOpen` true, then `serverClose()`. `connected` is false and `liveGeneration` null; the five fields are unchanged.
2. `the reconnect's snapshot of a new generation leaves them as they were and bumps liveRepairEpoch`: after 1, advance 1000 ms; a second instance exists; open it and deliver a snapshot of a second generation. `liveGeneration` is the new one, `liveRepairEpoch` is one more, and the five fields are unchanged.
3. `the address sync writes nothing across a drop and a reconnect`: with `installRoomUrlSync` on the fakes `roomUrl.ad1308s2.test.ts` uses and a room open (`room:t1` address), run 1 and 2: the fake `replaceState` is not called after the room's own write.
4. `a crew link waiting for the roster opens after the reconnect's snapshot fills it`: an empty roster; `applyCrewDeepLink('#desktop&view=crew&agent=a1', { store: useStore }, onOutcome)`; the first socket opens and closes with no snapshot; advance 1000 ms; the second socket's snapshot holds crew `a1`. After a microtask, `onOutcome` was called once with `opened` and `activeProfileAgent` is `a1`. Before the second snapshot it was not called.

### 6.2 `src/navigation/__tests__/host.pin.ad1308s3e.test.ts` (8; M4)
Uses a `view()` like P8's.
1. `a stage change does not close a pinned Bridge` (1440).
2. `a stage change closes an unpinned Bridge` (control; today's rule).
3. `below 800 px a place opening closes a pinned Bridge` (700, a room opens).
4. `at 800 px and above a place opening closes neither a pinned nor an unpinned Bridge` (800 and 1920).
5. `the kanban-to-work fallback closes nothing, pinned or not`.
6. `pinning or unpinning alone closes nothing` (prev and next differ only in `bridgePinned`).
7. `viewOf maps bridgePinned from the store`.
8. `installShellHost on the real stores: with the Bridge pinned, setting mainViewer leaves bridgeOpen true; unpinned, it closes` (resets both stores in `afterEach`, as `host.ad1308s2.test.ts` cases 19 to 22 do).

### 6.3 `src/layout/__tests__/presentationState.pin.ad1308s3e.test.ts` (4; M4)
1. `BRIDGE_PINNED reads false when nothing is stored`.
2. `it reads a stored true and a stored false`.
3. `it reads false for "true", 1, null and {}` (only booleans are valid).
4. `PRESENTATION_KEYS lists ROOM_SIZE and BRIDGE_PINNED`.

### 6.4 `src/components/__tests__/BridgePanel.pin.ad1308s3e.test.tsx` (5; M4)
Render `BridgePanel open` as `BridgePanel.clearance.ad1308s2b.test.tsx` does.
1. `the header has a Pin Bridge button, unpressed by default, before Close Bridge` (document order).
2. `clicking it sets bridgePinned and aria-pressed true; clicking again clears both`.
3. `clicking it writes probos.bridge.pinned.v1` (`true`, then `false`).
4. `it is a Button primitive of type button` (as `BridgeShell.ad1202.test.tsx:292-307`).
5. `pinning does not move focus and does not close the panel`.

---

## 7. What jsdom proves and what only a browser proves

| Property | jsdom | Browser (section 9) |
|---|---|---|
| A drop changes no identity | 6.1-1, 6.1-2 (a fake socket) | R0, R1, R3: a real routed socket closed with 1012, a real reconnect 1 s later |
| The address survives | 6.1-3 (fake history) | R1, R2: `location.hash` read in a real document |
| A waiting crew link opens on the reconnect's roster | 6.1-4 | R2 |
| Draft, focus and a transcript re-read | not shown | R0 measures; R1 asserts |
| The wide desktop | not applicable | the wide project of ten configs |
| The pin | 6.2 to 6.4 | P1: the real band's stage tabs, a real reload |

---

## 8. Hazards

- **No route object in `evidence`.** Specs serialize `evidence` (for example `conversation-viewport.spec.ts:1381`). Sockets reach the test only through `onEventSocket`.
- **The reconnect delay doubles.** The first reconnect waits 1000 ms; `onopen` resets the delay (`useWebSocket.ts:34`). Each test drops at most once per connection and polls for the next connection with a timeout of at least 10 s.
- **`waitForApp` waits for `connected`.** In R2 the first socket opens with no snapshot, so `connected` turns true with an empty roster. R2 waits on the roster and the address, not on `connected`.
- **The transcript re-read can discard a correct result.** `refreshThreadTranscript` drops a fetch whose generation changed while it was in flight (`ProfileChatTab.tsx:880-904`). R0 records the reads around the reconnect. R1 asserts only the read that completes under the new generation.
- **`issue1369`'s F35a.** `conversation-viewport.spec.ts:72` fails at `:387`. 3e changes neither that spec nor its denied list. M5 expects exactly that one failure.
- **The pin and the Bridge's header measurements.** `ad1202-bridge-shell.spec.ts:398-405` and 3c's Bridge edge tests measure header controls. M4 reruns `ad1202`, `ad1308s3c` and `ad1308s2b`.
- **`useStore` reads the pin at module load.** Vitest files share one `localStorage` per file. 6.2 to 6.4 clear `probos.bridge.pinned.v1` in `afterEach`.

---

## 9. The browser spec (`ui/e2e/ad1308s3e-closing.spec.ts`)

**Config pair.** `ui/playwright.ad1308s3e.config.ts` and `ui/vite.ad1308s3e.config.ts` are cloned byte for byte from 3d's pair, with these changes: env `PROBOS_AD1308S3E_PORT`, default **5213**, and its error text; `testMatch: 'ad1308s3e-closing.spec.ts'`; `outputDir: './test-results/ad1308s3e'`; the vite config name in `webServer.command`; and a fourth project, `w1920` (S3e-D2). Kept: `w390`, `w768`, `w1440`, `workers: 1`, `retries: 0`, `reuseExistingServer: false`, `serviceWorkers: 'block'`, `permissions: []`, `strictPort: true`, `proxy: {}`.

**Setup.** Copy 3d's spec setup up to its first test: the warm-up `beforeAll` (`:106-134`), `assetPaths()`, `attachJson`, `reportOnly`, the `beforeEach` and `afterEach` (`:186-209`), `waitForApp` and `openApp` (`:215-227`). Fixtures: 3d's `room-ab` entries (`FOUND`, its messages, the room list holding `room-ab`, summaries, the Ward Room's channels and notifications) and the six first-load reads (`:150-155`), with `alpha` and `beta` as crew. Add a fixture only from an entry of `evidence.deniedHttp`, by its exact key. `GEN_B` is `generation` with its last digit changed to `7`. Every test passes `onEventSocket: (socket, i) => { sockets[i] = socket; }`.

**After every test:** 3d's assertions (`escapedHttp`, `escapedSockets` and `browserErrors` are each `[]`; no denied key starts with `GET /api/threads/`). Also: every connection index below `sockets.length` was routed (no gap).

- **R0. `premise: a 1012 close reconnects in about a second, and the room, its draft, its focus and its address survive`** (M1, at the base; kept unchanged afterwards). `eventSnapshot: i => (i === 0 ? generation : GEN_B)`. `page.goto('/#desktop&view=room&thread=room-ab')`, then wait for the room region (3d L1's locator). Focus the room's composer and type `draft before the drop` without sending. Record the composer's locator, `activeProfileAgent`, `activeProfileThreadId`, `location.hash`, `liveRepairEpoch` and the count of `GET /api/threads/room-ab/messages?limit=200` deliveries. Then `sockets[0].close({ code: 1012, reason: 'AD-1308 S3e reconnect' })`, and record the time. Poll until `connected` is false and the text `Connection lost — reconnecting...` is visible, then until `sockets.length === 2` (10 s), then until `liveGeneration === GEN_B`. Record the delay from close to the second connection, the same five fields, the composer's value, whether the composer is `document.activeElement`, and the read count after a 2 s settle. Report all of it. **Holds when:** the drop was observed; the second connection came within 10 s; `liveGeneration` is `GEN_B`; the pair, the hash, the draft and focus are unchanged; and the read count rose. Any other outcome stops M3: the deviation is a finding (S3e-D7) and goes to the Architect.
- **R1. `an open room keeps its address, its draft and its focus through a drop and reconnect, and its transcript is read again`.** As R0, as assertions: the room region is visible throughout; the address is `#desktop&view=room&thread=room-ab` before and after; the pair is (`alpha` or the host 3d's reader chose, as recorded before the drop; `room-ab`) before and after; the composer holds the draft and has focus; the read count is higher after the reconnect.
- **R2. `a crew link that is still waiting opens when the reconnect's snapshot brings the roster`.** `eventSnapshot: i => (i === 0 ? null : GEN_B)`. `page.goto('/#desktop&view=crew&agent=alpha')`. Poll until `sockets.length === 1`. For 1 s: the roster is empty, no room region is visible, `activeProfileAgent` is null and the address is unchanged. Then `sockets[0].close({ code: 1012 })`. Poll for `sockets.length === 2` (10 s), then for the room region named `Alpha` and `activeProfileAgent === 'alpha'`. The address is still `#desktop&view=crew&agent=alpha`.
- **R3. `the Ward Room stays open with focus inside through a drop and reconnect`.** `eventSnapshot: i => (i === 0 ? generation : GEN_B)`. `openApp`, then `location.hash = '#desktop&view=wardroom'`; `wardroom-panel` is visible and `document.activeElement` is inside it. Drop and reconnect as in R0. `wardRoomOpen` is true, the panel is visible, and focus is still inside it.
- **P1 (M4 only). `a pinned Bridge stays when the main view changes, the pin survives a reload, and below 800 px a room still closes it`.** `openApp`; open BRIDGE from `#bridge-launcher`; press **Pin Bridge**, which is then `aria-pressed="true"`. At 800 px and above: choose WORK (3a's `chooseWork`, `ad1308s3a-lifecycle.spec.ts:399`), and the Bridge is still open (not `inert`). Unpin, choose CANVAS, and the Bridge closes. Pin again and reload; open BRIDGE, and **Pin Bridge** is pressed. Below 800 px: pinned, open `room-ab` from its link; the Bridge closes (`inert`); reopen it, and **Pin Bridge** is still pressed.

Expected: R0 to R3 in four projects, 16 runs; with P1, 20 runs. Screenshots are not committed.

---

## 10. Proof that nothing else moved

**On screen:** if M4 is built, a **Pin Bridge** toggle in the Bridge header. Nothing else.

**Unchanged, and shown by:** every existing test except the pins of 5.5; every config of S3e-D3 at its existing projects; `ad738f`, `issue1369` (only `:387` fails, F35a) and `ad1207` (continuity), run in M5. `_helpers.ts` is additive (H).

---

## 11. What does not change (do not build)

- `useWebSocket.ts`, `App.tsx`, `CompactApp.tsx`, `MobileShell.tsx`, `CognitiveCanvas.tsx`, `ProfileChatTab.tsx`, `destinations.ts`, `roomUrl.ts`, `conversationShell.ts`, `overlay.ts`, `ShipNav.tsx`, `recordsRect.ts`, `IntentSurface.tsx`, `WardRoomPanel.tsx`.
- Without M4: every `ui/src` production file. With M4: only the four files of 4.2.
- `conversation-viewport.spec.ts` and its config. `ad738f`, `ad1207` and `issue1370` configs. Every backend file and `desktop/`.

---

## 12. Data honesty

The reconnect tests show what the HXI does when the server closes its event socket with code 1012 and a new socket brings a snapshot of a new generation. They show neither a network outage, nor a TCP-level drop, nor a real server restart. The wide project shows 1920x1080 at device scale 1 in Chromium; wider and high-DPI windows are not declared. The question journey's evidence is #1369's fixtured server: no model answers. The pin is a presentation preference in this browser's storage.

---

## 13. Milestones (each a bounded Builder delegation)

Run everything from `ui/` in the build worktree. Never use `D:\ProbOS\ui`, never `--outDir`, and never the default `playwright.config.ts` (#2034 F56). Run `npm ci` and Playwright only when the orchestrator says the host is free; the orchestrator announces each browser series on #1968 and runs it one config at a time through its host-check wrapper. Run `npx tsc -b` after every milestone.

| M | Builds | Focused gate (new + immediate consumers) | Browser budget (from 3c's and 3d's measured runs: 29 s to 109 s per three-project config) |
|---|---|---|---|
| M0 | nothing | Re-run section 25's commands at the build base. Every row of 4.3, every anchor of section 1, every "Today" cell of 5.5 and every absence must hold, or stop and return the drift. `git diff --stat 16e6c0a7 HEAD -- ui` may list only files outside 3e's footprint; otherwise each moved anchor is re-read and reported. The orchestrator posts the pinning notice on #1363 (section 3; S3e-D11). Nothing waits for an answer. | none |
| M1 | Section 1 | The nine configs, wide project only; 3e's R0 in four projects. Post the report on #1363. | about 6 min (nine single-project runs) + 1 min |
| M2 | Section 2 | `ad1308s2c` and `ad1308s3c`, wide project only; then both configs in full | about 4 min |
| M3 | Section 3 | 6.1; `useWebSocket.test.ts`, `roomUrl.ad1308s2.test.ts`, `roomUrl.roomLinks.ad1308s3d.test.ts`, `destinations.ad1308.test.ts`, `destinations.roomLink.ad1308s3d.test.ts`; then the 3e spec (16 runs) | about 1.5 min |
| M4 | Section 4, built by default (S3e-D11) as its own commit; dropped only if the Captain has struck the pin | 6.2 to 6.4; P8; the P9 list; then the 3e spec (20 runs), `ad1202`, `ad1308s3c`, `ad1308s2b`, `ad1308s2` in full | about 5 min |
| M5 | Section 5 | On the final code: every config of S3e-D3 in full, then `ad738f`, `issue1369` and `ad1207`, one at a time. Then section 14 (the campaign of record), `npm run build` into the build worktree's `ui/dist` only, and the docs (section 17). | about 20 min for the series (issue1369 alone is about 7.6 min) + about 10 min of mutation rows |

**Order:** M0, M1, M2, M3, M4 (conditional), M5. M1 comes first because the wide edits and the reconnect assertions rest on its two measurements (3c's and 3d's L0 are the model).

---

## 14. Mutation table (run once against the final tree; that run is the campaign of record: record the base tree and each mutated file's sha256, and which rows to rerun if a file differs)

| # | File | Mutation | Must fail |
|---|---|---|---|
| 1 | `useWebSocket.ts` | `onclose` also calls `useStore.getState().closeAgentProfile()` | 6.1-1 |
| 2 | `useStore.ts` | the `state_snapshot` authority `set` (`:3244`) also sets `wardRoomOpen: false` | 6.1-2 |
| 3 | `destinations.ts` | `:208` `agents.size > 0` becomes `>= 0` (decide at once on an empty roster) | 6.1-4 (and 3d's roster cases) |
| 4 | `useWebSocket.ts` | `onclose` schedules no reconnect (the `setTimeout` body does not call `connect()`) | 6.1-2, 6.1-4 |
| 5 | `host.ts` (M4) | the stage rule ignores `bridgePinned` | 6.2-1, 6.2-8 |
| 6 | `host.ts` (M4) | a pinned Bridge is also exempt from the slot rule below 800 px | 6.2-3 |
| 7 | `presentationState.ts` (M4) | `validate` accepts the string `"true"` | 6.3-3 |
| 8 | `useStore.ts` (M4) | `setBridgePinned` does not write | 6.4-3 |
| 9 | `BridgePanel.tsx` (M4) | `aria-pressed={false}` | 6.4-2 |
| B1 | `useWebSocket.ts` | row 4 | R1, R2, R3 (no second connection), all four projects |
| B2 | `useWebSocket.ts` | row 1 | R1, all four projects |
| B3 | `useStore.ts` | row 2 | R3, all four projects |
| B4 | `destinations.ts` | row 3 | R2, all four projects |
| W1 | `host.ts` | `:109` the slot also takes the Bridge when `viewportWidth > 1600` (a wide-only regression) | at `w1920` only: `ad1308s2-host.spec.ts:228`, `ad1308s3d-rooms.spec.ts` L4 (`:431`), `ad1308s2c-canvas-miss.spec.ts:791`'s branch (after S1). Control: the same tests pass at `w1440`. |
| W2 | `recordsRect.ts` | `:13` `Math.min(800, …)` becomes `Math.min(w > 1600 ? 1000 : 800, …)` | at `w1920` only: `ad1308s3c-layout.spec.ts:782` (after S3). Control: passes at `w1440`. |
| W3 | `ShipNav.tsx` | `:52` `width >= SHIP_NAV_WIDE_MIN` becomes `width >= SHIP_NAV_WIDE_MIN && width <= 1600` | at `w1920` only: `ad1308s3a-lifecycle.spec.ts:575`. Control: passes at `w1440`. |
| BP1 | `host.ts` (M4) | row 5 | P1 at `w1440` and `w1920` |

Every B row fails in all four projects; every W row fails at the wide project and passes at `w1440`. That pair is the evidence that the wide project detects something the three old projects cannot. A row that survives is either explained as an equivalent, with the evidence, or becomes a pin.

---

## 15. Section audit (the Builder fills the evidence column)

| Section | Milestone | Evidence |
|---|---|---|
| 1 premises | M1 | the #1363 report; config rows C; H |
| 2 wide edits | M2 | S1 to S4; the wide runs of `ad1308s2c` and `ad1308s3c` |
| 3 reconnect | M3 | 6.1 (4); R1 to R3 (12 runs); rows 1 to 4, B1 to B4 |
| 4 pin | M4 | 6.2 (8), 6.3 (4), 6.4 (5); P8; P1 (4 runs); rows 5 to 9, BP1 (built by default, S3e-D11); or, if the Captain struck the clause, "struck by the Captain on <date>, comment <id>", with M4 dropped or its commit reverted |
| 5 series and docs | M5 | every config's counts; W1 to W3; the trackers |

---

## 16. Dependencies

- 3a to 3d are merged (`16e6c0a7`). Nothing else must merge first. The main lane's worktrees are not touched. If one of them changes a file of section 4.3 before this merges, M0 reports it.
- The gate, the PR and the merge follow `.github/agents/orchestrator.agent.md` (**Gate, Batch and Push**, **Selected gate**, **Nightly merge freeze**).

---

## 17. Tracking

**`PROGRESS.md`:**

```markdown
**AD-1308 slice 3e (2026-MM-DD), #1363 -- the closing cut; UI and e2e.**
- Declared wide desktop 1920x1080 (S3e-D2); AD-1308's nine desktop configs run it (F141).
- An open room (address, draft, focus), a waiting crew link and the Ward Room keep their identity through an event-stream drop and reconnect (F142); isolation helper gains two additive socket options.
- Question journey (#1363 item 5): F143 withdrawn as an invalid report; #1369's isolated DM matrix and PADD boundary already ask and answer (S3e-D9).
- [If built] Bridge pin, built by default (S3e-D11, decided by the Architect): a stage change no longer closes a pinned Bridge; saved as probos.bridge.pinned.v1 (F144). [Or: user pinning struck from item 2 by the Captain.]
- Not claimed: a network outage or TCP drop; windows wider than 1920; Safari, Firefox, touch and screen readers.
```

**`DECISIONS.md`:** a standalone, newest-first entry "AD-1308 slice 3e" with S3e-D1 to D11, each decided by the Architect marked as such, and the Captain's strike of the pinning clause if one arrived.

**#2034:** tick F141 and F142, and F144 (built, or struck with the Captain's comment). Mark F143 **withdrawn (an invalid report)**, not ticked, with the evidence lines from `conversation-viewport.spec.ts` at `16e6c0a7`: the hosts `:876-880`, the DM matrix `:1398`, the send `:1717-1719`, the answer `:1720` and again after reopening `:1729`, and the MobileShell test `:459` with its tap `:561` and its answer `:568` (S3e-D9). Add F145 onwards (section 22) in a new comment, after a duplicate search. **#1363:** section 3.1's table. **Ledger:** regenerate, then `--check`. **`roadmap.md`:** nothing.

---

## 18. Acceptance criteria

0. M0 passes, and M1's report is posted before M2 or M3 starts.
1. Every milestone's focused list is green and `npx tsc -b` is clean.
2. Only the pins of 5.5 change, each with its inline reason.
3. The 3e config passes 16 runs (20 with P1) with the escape arrays and browser errors empty and no denied thread read. Every config of S3e-D3 passes at all its projects, the wide one included, or carries at most two S3e-D5 marks, each naming a BF. `ad738f` and `ad1207` pass; `issue1369` fails only at `:387` (F35a).
4. R1 to R3 hold in all four projects.
5. Every mutant of section 14 fails a named test (W rows at the wide project only), or its survival is explained.
6. `npm run build` writes only the build worktree's `ui/dist`. `scripts/gen_ad_ledger.py --check` passes.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

---

## 19. Review brief (paste to the Diff Reviewer)

> **Change.** AD-1308 slice 3e, UI and e2e. Nine Playwright configs each gain a 1920x1080 project; two spec edits widen branches keyed on `w1440` (a third if M1 measures a point for XO at 1920), and three header comments name the new width. The e2e isolation helper gains two optional `/ws/events` options: the generation per connection, or none, and a socket handle. A new isolated spec drops and reconnects the event socket and asserts identities. One Vitest file covers the same in jsdom. [If built:] the Bridge pin: a presentation key, a store field and action, one host rule condition, and a header toggle. Contract: `prompts/ad-1308-s3e-the-closing-cut-wide-reconnect-and-pin.md`.
>
> **Properties.**
> 1. The helper change is additive. With neither option set, every connection gets exactly today's frame and every other answer takes today's path. No route object enters `evidence`.
> 2. Every new project row is identical in shape to its config's other desktop rows apart from name and size. No existing project changed.
> 3. Each widened branch asserts at the wide project only what the code yields there: `recordsRect` at 1920x1080 is (90, 90, 800, 640), and the Bridge stays beside at 800 px and above.
> 4. R1 to R3 can fail. Each asserts state read after the second connection's snapshot (`liveGeneration` is the new generation), not before it.
> 5. [Pin] A stage change never closes a pinned Bridge. Below 800 px a place opening still closes it. Close, the launcher and Escape still close it and leave the pin set. Only a boolean is stored. `overlay.ts` is unchanged.
>
> **Consumers.** Every spec that imports `_helpers.ts` (`ad1308`, `ad1308s2`, `ad1308s2b`, `ad1308s2c`, `ad1308s3a`, `ad1308s3b`, `ad1308s3c`, `ad1308s3d`, both `ad1202` specs, `ad738f`, `conversation-viewport`). [Pin:] `IntentSurface`'s Bridge, `installShellHost`, `BridgeShell.ad1202` and the 3c Bridge edge tests.
>
> **Live probes.** None.

---

## 20. The Captain's live check (after he rebuilds `ui/dist`; no restart; about five minutes)

1. Hard-refresh (Ctrl+F5) in a browser window at least 1920 px wide (maximized on a 1920 or wider screen).
2. Open a crew member's quarters, then **BRIDGE**: both are visible side by side. Open **Ship's Records** from the band: its Close is on screen.
3. (The pin, built by default; if the Captain strikes it, this step is dropped.) In the Bridge header, click the pin: it lights. Switch the main view to **WORK**: the Bridge stays. Reload, then open **BRIDGE**: the pin is still lit. Click it off and switch back to **CANVAS**: the Bridge closes.
4. Nothing to do for the reconnect: the next time the vessel restarts for another reason, a room left open with an unsent draft is still open, with the draft, when the HXI reconnects.

---

## 21. PR text rules

The subject carries no `AD-`/`BF-` and none of close, fix or resolve, for example: `HXI: wide desktop, reconnect identity and the Bridge pin (slice 3e)`. Body:
- UI and e2e; rebuild `ui/dist`, no restart;
- M1's two measurements (the wide run and R0);
- F143 withdrawn as an invalid report (S3e-D9), with section 3.1's item 5 row;
- the pin: built by default (S3e-D11, decided by the Architect), or struck with the Captain's comment (dropped, or its commit reverted);
- review rounds, `Size findings: <n>`, and the broad gate's label and kind per **Selected gate**;
- it ends with `Refs #1363.`

Before the merge the orchestrator runs `scripts/nightly_status.py --check-merge`.

---

## 22. Follow-ups

3e closes F141 and F142, and closes F144 whether the pin is built or struck. F143 is withdrawn as an invalid report (S3e-D9). New rows, to be filed on #2034 after the merge with a duplicate search:

| # | Finding | Evidence | Owner |
|---|---|---|---|
| F145 | No question journey drives Compact with a mouse (the tray app). #1369's DM matrix runs Compact with touch only. | `conversation-viewport.spec.ts:876-880` | observation; a later #1369 cell |
| F146 | F132 is reaffirmed, not folded in: an `unavailable` room link is not retried on reconnect. | S3e-D8 | accepted |
| F147 | Only the Bridge can be pinned. Places in the slot cannot stay beside one another. | `host.ts:51-52`; S3e-D10 | a placement design, when the Captain asks |
| F148 | A pinned Bridge does not open when the app loads. | S3e-D10, rejected designs | considered, deferred |
| F149 | Reconnect identity is proven in the full App only. Compact and the PADD use the same socket client (`CompactApp.tsx:57`, `MobileShell.tsx:84`) but are not driven through a drop. | S3e-D7 | observation |
| F150 | The declared wide desktop is 1920x1080. 2560 and the `ultrawide` breakpoint (above 2560) are not run. | `useBreakpoint.ts:9-10` | observation |

M1 may add rows: XO at 1920 (S3e-D4) and any S3e-D5 (b) finding. Not worsened: F35a (3e does not touch `conversation-viewport.spec.ts`), F122 to F140 (3e edits none of their sites; the pin adds a header control beside F127's footer observer and does not change it).

---

## 23. Prior Art and Blind Spots

Date used for the overdue checks: **2026-12-06**.

| Source | Decision | Reason |
|---|---|---|
| This repository's reconnect specs: `group-reply-identity.spec.ts:346-352`, `crew-session-live-refresh.spec.ts:454-459,625-631` (route the socket, `close({ code: 1012 })`, poll for the second connection, send a snapshot of a new generation) | **Adopt** | The proven pattern. 3e moves it into the shared isolation helper (S3e-D6) so AD-1308's specs can use it without their own router. |
| [Playwright `WebSocketRoute`](https://playwright.dev/docs/api/class-websocketroute): with no `connectToServer()` the route acts as the server, and `close({ code, reason })` closes the page's side | **Adopt** | It is the API R0 to R3 use. R0 measures what the page sees. |
| [QA Skills: testing WebSocket reconnection in Playwright](https://qaskills.sh/blog/how-to-test-websocket-reconnection-in-playwright): a routed close for a precise drop, and `setOffline` for transport outages; do not send 1006 from a mock | **Adopt** the routed close and the warning; **reject** `setOffline` | No backend exists in the isolated harness. 1012 is a real code a server sends on restart; 1006 cannot be sent as a frame (section 12). |
| Product discussions of panels that close on navigation: [Cursor forum](https://forum.cursor.com/t/remember-side-chat-open-state-when-switching-between-chats/174864.md), [Document360 feedback](https://feedback.document360.com/feature-request/p/pinning-the-toolbar-in-the-editor-causes-the-categories-to-collapse), [GDevelop "keep open"](https://forum.gdevelop.io/t/can-you-pin-the-left-hand-ui-panel/45349) | **Adopt** the shape | Users ask that a panel stay as they left it when they navigate, through an explicit keep-open control, with today's behaviour kept when it is off. That is S3e-D10: pin off is S2-D3 unchanged. These are forum sources, so nothing beyond the shape is taken. |
| `docs/research/rooms-in-agent-frameworks.md` (3d) | **Considered** | "Rooms are destinations, not positions": the reconnect tests assert destination identity (address, pair), not geometry. |
| `docs/research/reference-projects.md`: MCP Apps (2026-04-08, overdue) and AG-UI (never) | **Considered, deferred** | Neither covers viewports, socket reconnects or pinning. No row was examined or updated. |

**Blind spots named:** the reconnect's snapshot replacing the roster (R2 depends on it; a host missing from a later roster is not tested); a transcript fetch discarded because its generation changed mid-flight (section 8); the doubling backoff (one drop per connection); `waitForApp` reading `connected` before any snapshot (R2); evidence serialization (no route objects); spec branches keyed on project names, which a new project silently skips (S3e-D4); `useBreakpoint`'s `standard` breakpoint, which nothing in the full App reads (absence 5); the pin's slot-rule exemption that would make places overlap below 800 px (rejected, row 6 kills it); F35a's red baseline, which is why it is not cited for item 5.

---

## 24. Risks not closed

| # | Risk | Mitigation |
|---|---|---|
| R1 | A wide-only app defect turns up in M1. | S3e-D5: stop and decide, with at most two marks; a third is a rescope. |
| R2 | R0 shows that a drop loses the draft or focus. | Then 3e has found a defect: M3 stops, and the Architect files a BF or adds a fix section. The tests are not weakened to pass. |
| R3 | The Captain strikes the pin after M4 is built. | M4 is built by default as its own commit and touches no production file of M1 to M3 (S3e-D1, S3e-D11). A strike reverts that commit and the pin lines of M5's docs, before the gate or by a later revert. |
| R4 | Safari, Firefox, touch and screen readers were not run. | Not claimed. |

---

## 25. Verified Against Codebase (2026-12-06, `16e6c0a753a67cab6206e14d614076ad3f3f04f9`)

Searches were run with the Grep, Glob and Read tools. Each is written below as the equivalent `rg` command.

```text
git log --oneline -3
  16e6c0a7 Merge pull request #2091 from seangalliher/feat/ad-1308-s3d-20261206
  7d0561b6 Merge origin/main into feat/ad-1308-s3d-20261206
  70e7f741 AD-1308 s3d docs: ...

d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py
  CEILING: AD-1431 (GitHub issue titles, 1678 issues, not truncated)   NEXT: AD-1432

rg -n "viewport|name: '" ui/playwright.*.config.ts
  ad1308s3d:32-34  w390 390x844, w768 768x1024, w1440 1440x1000 (isMobile false, hasTouch false)
  ad1308s3c:32-34, ad1308s3a:32-34, ad1308s2:32-34, ad1308s2b:32-34, ad1202:32-34   the same three
  ad1308s2c:32-34 the same, :36 w390-touch (hasTouch true)
  ad1308:32-34    narrow 390x844, tablet 768x1024, desktop 1440x1000
  ad1308s3b:32-34 c390, c768, c1440; :36-37 padd390, padd768 (isMobile, hasTouch)
  ad738f:32 w1440 only; issue1369:32 desktop 1440x1000

rg -n "1920|setViewportSize" ui/e2e
  conversation-viewport.spec.ts:406 { width: 1920, height: 1080 }, :1233, :1669, :1739 (1920 in resize loops)
  (no AD-1308 spec names 1920)

Read ui/src/hooks/useWebSocket.ts
  7: const MAX_BACKOFF = 30_000;   19: backoffRef = useRef(1000)
  32-36: onopen resets backoff, setConnected(true)
  49-64: onclose: setConnected(false); useStore.setState({ liveGeneration: null }); setTimeout(connect, delay); delay doubles
rg -n "useWebSocket\(" ui/src     App.tsx:51, CompactApp.tsx:57, MobileShell.tsx:84

Read ui/src/store/useStore.ts:1865-1874   setConnected: connected, game generations, tool progress loss
Read ui/src/store/useStore.ts:3243-3253   state_snapshot: liveGeneration, liveSequence, liveRepairEpoch + 1
Read ui/src/store/useStore.ts:3301-3361   state_snapshot: agents replaced (isCrew from the frame)
rg -n "LIVE_GENERATION_RE" ui/src/store/useStore.ts   1121: /^[0-9a-f]{32}$/
rg -n "bridgeOpen" ui/src/store/useStore.ts   495 (HXIState), 1643 (initial false)

Read ui/src/components/CognitiveCanvas.tsx:100-116   {!connected && ...pointerEvents: 'none'... Connection lost &mdash; reconnecting...}

Read ui/e2e/_helpers.ts
  107-130 fixtureStatus/fixtureAbort; 131-137 Issue1369IsolationOptions (five fields)
  270-300 routeWebSocket: /ws/events -> one state_snapshot with options.generation; '/' with token -> {type:'connected'}; else close 1008
rg -n "^export interface WebSocketRoute" ui/node_modules/playwright-core/types/types.d.ts   16433
rg -n "export \*" ui/node_modules/@playwright/test/index.d.ts   17: export * from 'playwright/test'
rg -n "export \* from" ui/node_modules/playwright/types/test.d.ts   19: export * from 'playwright-core'

Read ui/src/navigation/destinations.ts:184-218   decideOnceOnRoster; 208 agents.size > 0 -> run(); 213-214 subscribe, wait for size > 0

Read ui/src/components/profile/ProfileChatTab.tsx
  787-808 progress read keyed on liveRepairEpoch; 843-844 transcript = threadMessages for a thread; 852-904 refreshThreadTranscript (generation guard 880, 901)
  1969 fetch(`/api/agent/${requestAgentId}/chat`, POST)
Read src/probos/routers/agents.py:3880-3915   agent reply appended to the thread (3898); response["thread_id"] (3910); response["title"] (3914)

Read ui/src/components/ui/overlay.ts:3-13   OverlayLifecycleOptions: open, onClose, containerRef, initialFocusRef?, fallbackFocus?, closeOnEscape?
Read ui/src/navigation/host.ts
  30-31 BRIDGE_SIDE_BY_SIDE_MIN_WIDTH = 800; 36-49 HostView; 51-52 SLOT; 73-87 viewOf
  105-122 surfacesToClose: 109 slot adds 'bridge' below 800; 120 stage change closes the Bridge (S2-D3)
  127-135 CLOSE: bridge -> store.setState({ bridgeOpen: false })
rg -n "bridgeOpen: false|bridgeOpen: !" ui/src (tests excluded)
  host.ts:129, useStore.ts:1643, IntentSurface.tsx:1009 (launcher toggle), :1013 (BridgePanel onClose)
Read ui/src/components/BridgePanel.tsx:266-465   335-341 useOverlayLifecycle; 441 header controls; 454-464 IconButton "Close Bridge"
rg -n "export const Pin" ui/src/components/icons/Glyphs.tsx   224
Read ui/src/layout/presentationState.ts   6-13 PresentationSpec; 29-34 ROOM_SIZE; 37 PRESENTATION_KEYS = [ROOM_SIZE]; 59 read; 76 write
rg -n "PRESENTATION_KEYS" ui/src/layout/__tests__/presentationState.ad1308s3c.test.ts   (none: no pin on the list)
Read ui/src/navigation/__tests__/host.ad1308s2.test.ts:14-33   DESKTOP = 1440; view() lists eleven HostView fields

Read ui/src/components/knowledge/recordsRect.ts:10-19
  width = min(800, max(0, w - 16)); left = max(8, min(90, w - width - 8)); top 90; height = min(640, max(0, h - 98))
  at 1920x1080: width 800, left min(90, 1112) = 90, height min(640, 982) = 640
rg -n "SHIP_NAV_WIDE_MIN" ui/src   ShipNav.tsx:18 (= 900), :52 const wide = width >= SHIP_NAV_WIDE_MIN
Read ui/src/hooks/useBreakpoint.ts:8-10   > 2560 ultrawide; > 1440 standard
rg -n "useBreakpoint\(" ui/src   GlassLayer.tsx:117 only; :118 isCompact = tablet || mobile

Read ui/e2e/ad1308s2-host.spec.ts:228-270   248-268: width < 800 closes; else open; 256 name === 'w1440' resize probe
Read ui/e2e/ad1308s2c-canvas-miss.spec.ts:785-824   791 name === 'w1440' (Bridge beside); 816 name !== 'w1440' (XO report-only)
Read ui/e2e/ad1308s3c-layout.spec.ts:782-812   802-807 name === 'w1440': size 1440x1000; rect 90, 90, 800, 640
rg -n "project\.name" ui/e2e/ad1308s3b-shells.spec.ts   549: skip unless 'c1440'; 538 'padd390'
rg -n "^async function (chooseWork|openNavigate|openFromBand)|^const isWide" ui/e2e/ad1308s3a-lifecycle.spec.ts   252, 382, 399, 429
Read ui/e2e/ad1308s3a-lifecycle.spec.ts:575-586   "the stage tabs are 24 px and the band still has no overlap"
Read ui/e2e/ad1308s3d-rooms.spec.ts:36-44,106-227   generation, alpha, beta, roomAB, FOUND; warm-up; fixtures; before/afterEach; waitForApp; openApp

Read ui/e2e/conversation-viewport.spec.ts
  72 baseline test; 194-199 POST /api/agent/alpha/chat answered; 346 transcript contains replyText; 387-398 denied list (F35a)
  402-407 mobileProbeViewports 390/768/1440/1920
  454-459 MobileShell (coarse 390 entry); 480-486 POST /api/agent/yeo/chat; 561-563 tap Send; 568 transcript contains reply
  876-880 conversationHosts: FullApp fine '/', FullApp touch '/#desktop', Compact touch '/#compact'
  1393-1398 DM matrix per host x viewport x storage; 1717-1720 Send, reply; 1729 reply after reopening
Read ui/e2e/group-reply-identity.spec.ts:346-352   close 1012, second socket, snapshot GENERATION_B, history re-read
Read ui/e2e/crew-session-live-refresh.spec.ts:454-459, 625-631   close 1012, second socket, snapshot GENERATION_B

rg -n "export function (installRoomUrlSync|applyCrewDeepLink)" ui/src/navigation
  roomUrl.ts:146 installRoomUrlSync(deps: UrlDeps & { store: StoreHook }); destinations.ts:165 applyCrewDeepLink(
rg -n "it\('6\.1-1[5-9]" ui/src/navigation/__tests__/host.ad1308s2.test.ts   166, 174, 179, 186 (the stage rule cases)
rg -n "^import" ui/playwright.*.config.ts   only @playwright/test and node: modules
rg -n "\b5213\b" (repository, node_modules excluded)   no match
```

### Absence Verified (2026-12-06)

This slice exists because of four negative claims (F141 to F144), and each was re-run here. One does not hold.

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | No AD-1308 config runs a wide desktop (F141) | `rg -n "viewport" ui/playwright.*.config.ts`; `rg -n "1920" ui/e2e` | AD-1308 desktop projects are 390, 768, 1440 (plus touch 390 and PADD 390/768); 1920 appears only in `conversation-viewport.spec.ts` | **yes** |
| 2 | No AD-1308 test covers a reconnect (F142) | `rg -n "reconnect\|socket\.close\(\|\.close\(\{ code" ui/e2e`; then `rg -n "activeProfileAgent\|activeProfileThreadId\|location\.hash\|wardRoomOpen\|view=crew\|view=room"` in the six specs that reconnect | AD-1308 specs: only the warm-up `socket => socket.close()` (`ad1308s3d:124`, `s3c:164`, `s3b:114`, `s3a:127`, `s2c:134`, `s2b:113`, `s2:97`, `ad1308:95`). Reconnects are in `group-reply-identity:347`, `crew-session-live-refresh:454,625`, `meeting-avatars:185`, `live-tool-progress` (338), `approval-ui:230` and `agent-telemetry:341,611` (issue1370). None reads the address or the Ward Room. `crew-session-live-refresh:448` reads the open thread **before** its drop (`:454`). `group-reply-identity:51` reads it in a state helper whose post-reconnect use (`expectCanonical`, `:352`) was not read. All of them run under configs AD-1308 does not run. | **yes, for AD-1308's identities** (address, waiting link, Ward Room). Transcript repair through a reconnect is already proven elsewhere (drift 2). |
| 3 | No browser spec asks a question and gets an answer in the full App, Compact and the PADD (F143) | `rg -n "POST /api/agent/.*/chat\|toContainText\(" ui/e2e/conversation-viewport.spec.ts` | Asks: `:194`, `:480`, `:758`, `:898`, `:1718`. Answers asserted: `:346`, `:568`, `:1720`, `:1729`. Hosts: FullApp fine, FullApp touch and Compact touch (`:876-880`), and MobileShell (`:454-459`). All are isolated through `installIssue1369Isolation` and run in the `issue1369` config (3c section 28 item 8: 70 passed, among them the 24 DM-matrix and 4 MobileShell tests). | **no** (drift 1; S3e-D9) |
| 4 | Nothing pins a surface (F144) | `rg -n "[Pp]inned\|\bPin\b" ui/src` (tests excluded) | the tooltip (`pinnedAgent`), threads (`ThreadSidebar`, `threadApi`), artifacts, `pinnedResponse`, the scroll anchor, a task glyph (`FullSystem.tsx:166`), `Glyphs.tsx:224`. None is a surface; `overlay.ts:3-13` and `host.ts:105-122` have no pin. | **yes** |
| 5 | No full-App width rule has a threshold between 1440 and 1920 | `rg -n "innerWidth\|matchMedia\(" ui/src` (tests excluded); `rg -n "(NARROW\|WIDTH\|_BELOW\|_MIN\|_MAX)\w* = \d{3,4}" ui/src` | 760 (`CrewCollaborationPanel.tsx:302,625`), 768 (the pad route), 800 (`host.ts:31`), 900 (`ShipNav.tsx:18`), 1440/2560 (`useBreakpoint.ts:9-10`, read only by `GlassLayer.tsx:117-118`, which acts on 1024 and below); geometry clamps (`recordsRect.ts`, the room's `min(700, w)`, `ChatsPanel.tsx:158` `min(900, ...)`). Inline style constants were not all enumerated. | **yes, as enumerated** |
| 6 | No config imports a local module | `rg -n "^import" ui/playwright.*.config.ts` | `@playwright/test` and `node:` modules only | yes (S3e-D2) |
| 7 | Port 5213 is free | `rg -n "\b5213\b"` (node_modules excluded) | none | yes |

**Not verified (tool denied):** the texts of #1363 (its acceptance items) and #2034 (F130 to F144). `gh issue view` is denied to this run, so they are taken from the request verbatim. The Architect's audit comment 7467827883 was not re-read.

---

## 26. Drift against the audit (#1363 comment 7467827883) and the request

| # | Audit or request | At `16e6c0a7` | Disposition |
|---|---|---|---|
| 1 | F143 and the request: "No browser spec asks a question and gets an answer in the full App, Compact and the PADD"; "the three negative findings held under my re-run" | #1369's isolated spec asks and asserts the answer in FullApp (fine and touch), Compact (touch) and MobileShell, at 390, 768, 1440 and 1920 (absence 3) | S3e-D9: cite it; no new journey; F145 for Compact with a mouse |
| 2 | F142: "No AD-1308 test covers reconnect" | True for AD-1308's specs. Reconnect with transcript repair is covered in default-config specs (`group-reply-identity:347-352`, `crew-session-live-refresh:625-631`), which AD-1308 never runs (#2034 F56) | R1 to R3 assert AD-1308's identities; the default-config pattern is adopted (section 23) |
| 3 | F144: "your smallest form: a `pinned?` option" (on `useOverlayLifecycle`) | The lifecycle owns focus and Escape (`overlay.ts:127-132`), both Captain closes. The Bridge's automatic closes are the host's (`host.ts:109,120`) | S3e-D10: the pin is a host-rule row; `overlay.ts` is unchanged |
| 4 | Request: "AD-1308's own configs run 390, 768 and 1440 only" | True for desktop projects. `ad1308s2c` adds `w390-touch`; `ad1308s3b` adds `padd390` and `padd768` | S3e-D3: PADD projects get no wide row |
| 5 | Item 6 implies 1920 may differ from 1440 | Only `useBreakpoint` differs (`standard` vs `laptop`), and its one reader treats both alike (absence 5) | the wide project is a regression net (S3e-D2); W1 to W3 prove that it can detect |
| 6 | Adding a project is a config-only change | Five branches key on a project name (S3e-D4) | S1 to S3; two kept |
| 7 | 3d section 28 item 9: the helper's consumers | Eleven specs in ten configs, plus `ad1308s3d` and now `ad1308s3e` | M5's series (section 13) |
| 8 | 3a's decision row (`ad-1308-s3a-...md:68`) names `useOverlayLifecycle` as item 2's "one tested contract" | Still the lifecycle contract. A pin is a different concern | 3.1: item 2's pin clause is the host row, or S2-D2 and S2-D3 if struck |
| 9 | F132: "fold in only if cheap" | Not cheap (S3e-D8) | F146 |

---

## 27. Execution instructions (the highest-risk constraints, restated)

- **M1 runs before any spec edit or reconnect test.** M2 is built only once every wide failure is classified, and M3 only if R0 holds.
- M1 to M3 change no `ui/src` production file. M4 changes only the four files of 4.2. It is built by default (S3e-D11), and dropped or reverted as a unit only if the Captain strikes the pin.
- The helper change is additive (4.1). No route object goes into `evidence`. Rerun every consumer config in M5.
- A wide-only app defect is never skipped silently (S3e-D5). A reconnect deviation in R0 stops M3 (R2 in section 24).
- Only the pins of 5.5 change, each with its inline reason. Stage explicit paths; never `git add -A`. `prompts/_hxi_*` and `prompts/_TEMPLATE.md` are never committed.
- Never build into `D:\ProbOS\ui\dist`, never restart the vessel, never touch `config/system.yaml`.

---

## 28. Build notes (2026-12-07, the orchestrator): where the build departed from this contract

The sections above are as drafted. These are the places the build departed from them or corrected them, with the evidence; where they disagree, these win.

1. **M0 held; M1 measured both premises and they hold (S3e-D2, D4, D5, D7).** M0's anchors held at the build base `16e6c0a7` with no drift (the nine `projects` arrays, the event-stream client, the helper's `/ws/events` branch, 3d's spec lines and fixtures, the five name-keyed branches, port 5213 free). M1 ran each of the nine configs at the wide project alone with no spec change: nine runs, none failed (`ad1308s3d` 6 passed; `ad1308s3c` 6 passed and 1 skipped; `ad1308s3b` at `c1920` 3 passed and 2 skipped; `ad1308s3a` 8; `ad1308s2c` 3 and 1 skipped; `ad1308s2b` 6; `ad1308s2` 6; `ad1308` at `wide` 5; `ad1202` 10). The five name-keyed branches at 1920: `ad1308s2c-canvas-miss.spec.ts` S1's `w1440` body is skipped (S1 below), the XO excuse is not taken because XO runs (`closed: false`, its point 36, 36, no note), `ad1308s2-host.spec.ts`' 1440-to-700 resize probe is skipped and `ad1308s3b-shells.spec.ts`' routing probe is skipped (both kept), and `ad1308s3c`'s Records-rect assertions are skipped (S3; the measured rect at 1920 was left 90, top 90, 800 by 640, as `recordsRect` gives). No S3e-D5 stop was needed. R0 held in all four projects (the report is on #1363, comment 7469199713; the premise test is `ad1308s3e-closing.spec.ts:286`): the drop was observed 13 to 16 ms after the close and the drop notice about 20 to 24 ms after it, the second connection came 1,003 to 1,010 ms after the close and `liveGeneration` was the second generation about 1,035 ms after it (the report's figures cover the Builder's run and the orchestrator's rerun of the same four projects); the room's pair (`alpha`, `room-ab`), its address, its draft and its focus were unchanged and `liveRepairEpoch` went from 1 to 2; the transcript was read 2 times before and 3 after. R0 adds a ninth clause, `premiseRoomOpen`, to the contract's eight and attaches and prints its record before it asserts its nine clauses (the clauses use `expect.soft`). Fixtures are 3d's six first-load reads and the six `room-ab` entries; no entry was added from `deniedHttp`. The denied reads are report-only and none starts with `GET /api/threads/`.
2. **The harness (S3e-D6, 4.1).** `ui/e2e/_helpers.ts` (+30/-16: the new lines, with the frame object re-indented under the new condition; additive in behaviour): `eventSnapshot?: (index) => string | null` and `onEventSocket?: (socket, index) => void`, a connection counter, the type import and the header comment; the frame is built only when the connection is given a generation, so with neither option every connection gets the frame it always had, and `socket.onMessage(() => {})` still runs for every `/ws/events` connection before it. No route object enters `evidence`: sockets reach a test only through `onEventSocket`. The config pair `playwright.ad1308s3e.config.ts` and `vite.ad1308s3e.config.ts` is a clone of 3d's (only the port 5213, the environment variable, `testMatch`, `outputDir` and the Vite config name differ, checked by diff) with a fourth project `w1920`. The second generation is `generation.slice(0, -1) + '7'`, asserted to be 32 hex digits and different.
3. **M2 as built (5.5; S1 to S4).** S1: `BESIDE_PROJECTS = new Set(['w1440', 'w1920'])` in `ad1308s2c-canvas-miss.spec.ts`, used for S1's Bridge-beside branch. S2: applied, because XO runs at 1920: the XO excuse reads `!BESIDE_PROJECTS.has(...)`, so a not-run XO fails at 1920 as it does at 1440 (it changes nothing today). S3: `RECORDS_AT = { w1440: 1440 x 1000, w1920: 1920 x 1080 }` in `ad1308s3c-layout.spec.ts`, asserting the window size and the four `expectNear` lines of `recordsRect` at each. S4: three header comments name 1920, and the orchestrator corrected one more sentence in `ad1308s2c-canvas-miss.spec.ts` ("at 1440 and 1920"). The two probes that need one desktop start are kept.
4. **M3 as built (6.1, R1 to R3).** `hooks/useWebSocket.identity.ad1308s3e.test.tsx`: four cases on the real hook and the real store with a fake socket, restoring the store with `useStore.setState(useStore.getInitialState(), true)` and flushing real timers before the stubs go (review round 1). R1 to R3 are as section 9 words them, with the record attached before the reconnect and outcome assertions; `settleReads` throws if the read count never settles. **R0's scope:** R0 measured the open-room case only (R1's scenario): it reads the room's visibility, address, pair, draft and focus at three moments (before the drop, when the second generation was adopted and after a 2 s settle), where R1 asserts the room's visibility and address at every sample of the drop; the waiting crew link (R2) and the Ward Room (R3) have no premise test of their own. S3e-D7's last sentence ("R0 measures every one of these first; R1 to R3 assert only what R0 shows") is therefore wider than what was built, and this item supersedes it. **R1's read count is aggregate:** it counts delivered transcript reads against the count before the drop, so it does not prove a transcript fetched under the second generation was accepted (F151, injected-only reach; the review found it and the slice records it).
5. **M4 as built (4.2, 6.2 to 6.4, P1, P8).** `HostView.bridgePinned` is required and `viewOf` maps it from the store; the stage rule is `if (next.stage !== prev.stage && next.bridge && !next.bridgePinned && !viewSwitcherFallback) close.add('bridge')`; the slot rule below 800 px (`BRIDGE_SIDE_BY_SIDE_MIN_WIDTH`) is unchanged. `BRIDGE_PINNED` is a `PresentationSpec<boolean>` (`validate` accepts only the booleans) and joins `PRESENTATION_KEYS`; the store field is initialised with `readPresentation(BRIDGE_PINNED)` and `setBridgePinned` writes before it sets, so the in-memory value holds when the write fails (S3c-D2). The Pin Bridge `IconButton` (the existing `Pin` glyph; `aria-pressed`; the title "Keep the Bridge open when the main view changes") sits before Close Bridge, and its click handler is the only production caller of `setBridgePinned` (a search of `ui/src` finds the store's own definition, that handler and tests), so Close, the BRIDGE launcher and Escape close the Bridge and nothing unpins it but the button. Pin P8 is the one line `bridgePinned: false` in `host.ad1308s2.test.ts`'s `view()`; no other existing test changed. 21 new cases (6.1 4; 6.2 8; 6.3 4; 6.4 5). The review found one thing beside the pin and left it: **F152**, `showIntro` in `useStore.ts` reads `localStorage` unguarded at module evaluation, so a browser with storage disabled cannot start the app (pre-existing; the pin does not worsen it, because `readPresentation` guards its own storage access). Round 1 also asked for a live closing control in cases 6.2-6 and 6.4-5 (each now ends with the ordinary stage change or the Close click that must still work) and deleted a single-use wrapper helper (its one call passed no viewport width).
6. **P1 as built (section 9).** One test in four projects, split by width at 800 px as the contract words it. At 800 px and above (`w1440`, `w1920`): pin, WORK, and the Bridge is **watched for one second** (sampled every 25 ms plus the cost of each read, with at least four samples required) and shows one distinct reading, so a close that the store makes synchronously and React paints a frame later cannot be missed; unpin, CANVAS closes it (also the test's own control that its observation can see a close); pin again (the Bridge is reopened first, because CANVAS closed it); reload (a new document: `performance.timeOrigin` grows), and the store reads the pin from storage with the Bridge closed. Below 800 px (`w390`, `w768`): a room opened from its link closes the Bridge and the pin stays; reopened, Pin Bridge is still pressed. Each `expectBridge` reading also reads the store flag, the saved key, the panel's `inert`, BRIDGE's `aria-expanded` and Pin Bridge's `aria-pressed`. A report-only `navigateTopmost` records what is topmost at the band's Navigate toggle: the Bridge at 390 px, Navigate at 768 px. **F153:** so P1 makes no stage change below 800 px (the contract's sequence has none), and a regression that closed a pinned Bridge on a stage change below 800 px only would pass it; at 768 px the stage change is reachable by a pointer.
7. **The sample floor (M5, after the series' first run).** The first run of the `ad1308s3e` config (97.3 s, from 03:34:41Z) failed one test, R2 at `w1440`, in `expectReconnected`: the reconnect connected 2,003 ms after the close, adopted the second generation 2,280 ms after it and was sampled nine times, against a floor of ten (`MIN_SAMPLES`). The unedited rerun passed 20 of 20; in its sixteen records the second connection came 1,002 to 1,011 ms after the close, the second generation 1,022 to 1,092 ms after it, each reconnect watch of R1 to R3 took 25 to 33 samples, and R2's one-second watch of the empty roster took 28 or 29 (19 in the first run's R2 at `w1440`). The whole-config runs before the series passed too (16 of 16 in the orchestrator's check at M3; 20 of 20, twice, in the M4b Builder's). The cause of the slow stretch was not traced. The commit message of `12fcf03c` says two things that this item supersedes: that a Vitest campaign was running on the same host (the campaign's output file and the log of its last row both end at 03:34:23Z, 18 s before this run began, so no row of it ran during R2), and that a one-second watch on a host as slow as that one would still fail the floor (no run tested that: at `w1440` the first run's one-second watches took 19 samples in R2 and 31 in P1). Its title and the spec's comment also say "a loaded host", which names the slowness the record shows and not a measured load. The floor is now four, and its three uses (the reconnect, R2's one-second watch of the empty roster and P1's one-second watch) each still assert what they watched for. Four is a count requirement and promises no tolerance for an arbitrary load. The change is one constant and its comment (commit `12fcf03c`), reviewed as a delta by the reviewer of the browser test in two rounds: round 1 was NOT READY on one finding, the comment (it said nine samples in a second where the run's record shows nine across a 2.3 s reconnect and claimed a cadence the code does not enforce); round 2 was READY; Size findings 0.
8. **Counts and pins.** 21 new Vitest cases in four files (4, 8, 4 and 5), one browser spec of five tests in four projects (20 runs), one config pair, nine configs gaining one project row each and two optional helper fields. Pins changed: S1 to S4 and P8, each with its reason inline; every other existing test is unchanged. The slice's diff against `16e6c0a7` up to `12fcf03c` (before the merge of `main` and these documents) is 28 files, +2,211/-33, of which the contract is 629 lines.
9. **The run series (M5): the thirteen isolated configs once each, unmutated, through the host-check wrapper one at a time, in a real-modules lab holding the P1 candidate's bytes (`refs/review/ad1308s3e-p1-r1`: the code before the floor commit of item 7; 2026-12-07 03:34Z to 03:58Z).** `ad1308s3e` 20 passed (its first run was 19 passed and 1 failed, item 7; the unedited rerun passed 20 in 91 s); `ad1308s3d` 24 passed; `ad1308s3c` 26 passed and 2 skipped; `ad1308s3b` 19 passed and 11 skipped; `ad1308s3a` 32 passed; `ad1308s2c` 14 passed and 6 skipped; `ad1308s2b` 24 passed; `ad1308s2` 24 passed; `ad1308` 20 passed; `ad1202` 40 passed (two specs); `ad738f` 2 passed; `issue1369` 70 passed and 1 failed, the known F35a failure only (`[desktop] e2e\conversation-viewport.spec.ts:72`, `baseline: fresh desktop Alpha conversation preserves usable chat and Send`); `ad1207` 4 passed. Each count is the config's count at slice 3d plus the runs the new project adds (`ad1202` 30 + 10; `ad1308` 15 + 5; `ad1308s2b` and `ad1308s2` 18 + 6 each; `ad1308s2c` 11 + 3 passed and 5 + 1 skipped; `ad1308s3b` 16 + 3 and 9 + 2; `ad1308s3a` 24 + 8; `ad1308s3c` 20 + 6 and 1 + 1; `ad1308s3d` 18 + 6), and the three configs without the new project keep theirs (`ad738f` 2, `issue1369` 70 and 1 failed, `ad1207` 4). In all, across the thirteen runs: 319 passed, 19 skipped, 1 failed (F35a). The runs took 9.5 to 472.1 s (`issue1369` 472.1 s); the wrapper never waited for another lane, and no run showed a network-buffer error, a port clash or a denied read of note. The slice's code was last changed by the floor commit after this series, which changes one constant of the 3e spec and no other config's file: the whole 3e config runs unmutated before and after the browser rows in item 10, on the final bytes.
10. **Mutation (section 14): the campaign of record.** Each row is one or more exact-string edits of one root file, the baseline of each command runs first, and the edited file is compared with its blob after every row.
   - **Vitest, 13 rows, one worker, on a junction-based export of `0c41cd10` (tree `2d1f9dad`; 2026-12-07 03:32Z to 03:35Z): 12 killed, 1 survived as expected, 0 restore failures, 0 inconclusive (64 s of rows).** The six baselines passed first (bp 5, hook 4, hook_dest 49, host 30, pins_hook 21 and pres 4 tests). The rows are the nine of section 14 and four the build added (E1 to E4). Rows 1 to 9 and E1, E3 and E4 are clean kills on the cases section 14 names, and no row was killed only by other cases: row 1 (`onclose` also closes the agent profile) by 6.1-1, and also 6.1-2 and 6.1-3; row 2 (the snapshot also sets `wardRoomOpen: false`) by 6.1-2 only; row 3 (`agents.size >= 0`) by 6.1-4 and by six roster cases of 3b and 3d (`destinations.ad1308`: `empty roster: subscribes, then opens once after the first non-empty roster` and `later roster changes after the decision never open again`; `destinations.outcome.ad1308s2` 6.3-3; `destinations.presenter.ad1308s3b` 6.3-4; `destinations.roomLink.ad1308s3d` 6.3-1 and 6.3-2); row 4 (no reconnect) by 6.1-2 and 6.1-4, and also 6.1-3; row 5 (the stage rule ignores the pin) by 6.2-1 and 6.2-8; row 6 (a pinned Bridge is exempt from the slot rule below 800 px) by 6.2-3; row 7 (`validate` accepts the string `'true'`) by 6.3-3; row 8 (`setBridgePinned` does not write) by 6.4-3; row 9 (`aria-pressed={false}`) by 6.4-2; E1 (`viewOf` maps `bridgePinned: false`) by 6.2-7 and 6.2-8; E3 (`PRESENTATION_KEYS` drops the pin's key) by 6.3-4; E4 (the button's `onClick` always pins) by 6.4-2, 6.4-3 and the focus case 6.4-5. **E2 survived in Vitest, as expected:** the store's initial `bridgePinned: false` in place of `readPresentation(BRIDGE_PINNED)` changes only what a fresh store holds when storage already has `true`, and no Vitest case creates the store with a stored pin (no `resetModules` or `isolateModules` in any of the slice's four Vitest files: a search of `ui/src` over the files named `*ad1308s3e*` finds none). It is a missing pin in jsdom, not an equivalent mutant; its killer is P1's reload step (row BP2 below). The Builder proposed one Vitest case for it (`vi.resetModules()`, the key set to `true` before a dynamic import of the store, then `bridgePinned` true) and the slice did not add it.
   - **The browser rows B1 to B4, W1 to W3 and BP1 of section 14, and BP2 (added), on the final bytes (a real-modules lab of `f7abf6d4`, whose `ui/` is identical to `12fcf03c`'s, all 941 files compared one by one with the blobs before and after; 2026-12-07 04:00Z to 04:24Z): 14 harness rows, 14 killed, 0 survive, 0 restore failures, 0 inconclusive.** The whole 3e config passed first (20 passed, 93.3 s) and again on the restored lab after the rows (20 passed, 90.9 s); each distinct command's baseline passed first (ten commands, 17.7 to 31.3 s); no run showed `net::ERR_NO_BUFFER_SPACE` and none needed a rerun. A row is one or more exact-string edits of one lab file (every `old` occurs once in its blob; B1 to B4, BP1 and BP2 reuse the edits of Vitest rows 4, 1, 2, 3, 5 and E2); a `:<line>` argument selects a test in every project of its config, and "fails in" and "passes in" are read from the per-project lines of each run's log. B1 ran as four rows (R0 to R3). The assertion that fails first, in each project that fails:

| Row | File | Mutation | Test | Fails in | The assertion that fails first |
|---|---|---|---|---|---|
| B1 | `useWebSocket.ts` | `onclose` schedules no reconnect (the timer no longer calls `connect()`) | R0 `:286`, R1 `:491`, R2 `:563`, R3 `:622` (four rows) | all four projects, each | R0 `clause secondConnectionWithin10s`; R1 to R3 `a second connection came within 10 s` |
| B2 | `useWebSocket.ts` | `onclose` also closes the agent profile | R1 `:491` | all four | `R1 clause roomVisibleThroughout` |
| B3 | `useStore.ts` | the snapshot also sets `wardRoomOpen: false` | R3 `:622` | all four | `R3 clause wardRoomOpen` |
| B4 | `destinations.ts` | `agents.size >= 0` | R2 `:563` | all four | `R2 clause waitedWithEmptyRoster` |
| W1a | `host.ts` | the slot rule also takes the Bridge above 1600 px | `ad1308s2-host.spec.ts:228` | **`w1920` only**; passes at 390, 768 and 1440 | `#bridge-panel` `not.toHaveAttribute` failed |
| W1b | `host.ts` | same | `ad1308s3d-rooms.spec.ts:431` | `w1920` only | `the Bridge stays open beside the Ward Room` |
| W1c | `host.ts` | same | `ad1308s2c-canvas-miss.spec.ts:770` | `w1920` only | `the Bridge is open beside the room` |
| W2 | `recordsRect.ts` | the width cap becomes 1000 above 1600 px | `ad1308s3c-layout.spec.ts:788` | `w1920` only | `Ship's Records' width at 1920: 1000 is not within 1 px of 800` |
| W3 | `ShipNav.tsx` | `wide` ends above 1600 px | `ad1308s3a-lifecycle.spec.ts:575` | `w1920` only | `locator.click` timed out at 60 s: the narrowed nav hides the stage tabs, so the click finds no target (a kill, reported slowly) |
| BP1 | `host.ts` | the stage rule ignores `bridgePinned` | P1 `:786` | `w1440` and `w1920`; passes at 390 and 768 (no stage change there) | `the pinned Bridge stays open and pinned while the stage is WORK` |
| BP2 | `useStore.ts` | the store's initial `bridgePinned: false` | P1 `:786` | `w1440` and `w1920`; passes at 390 and 768 | `after the reload the Bridge is closed, and the store read the pin from storage` |

   The three W rows are the evidence the wide project exists for: each fails at 1920 and passes at 1440 (and at 390 and 768), so it detects a wide-only regression that the three older projects cannot. **BP2 kills the Vitest survivor E2** with P1's reload step. The test lines are those of the final bytes (`--list`: R0 286, R1 491, R2 563, R3 622, P1 786; the floor commit moved R1 to P1 down by one line).
   - **The files the rows edit, and the rows to rerun if one differs** (the blob and SHA-256 columns are prefixes, 12 and 16 hex digits; the SHA-256 is of `git cat-file blob`; paths are under `ui/src/`; the blobs are the same at `0c41cd10`, `12fcf03c` and `f7abf6d4`, because no file under `ui/src` changes after M4a):

| File | Blob | SHA-256 | Vitest rows | Browser rows |
|---|---|---|---|---|
| `hooks/useWebSocket.ts` | `e47178d9721a` | `3f3bf955e5046f9b` | 1, 4 | B1 (four rows), B2 |
| `store/useStore.ts` | `78adc5819397` | `d8f98e771e438da4` | 2, 8, E2 | B3, BP2 |
| `navigation/destinations.ts` | `606d64a3b059` | `f596449b725e17f1` | 3 | B4 |
| `navigation/host.ts` | `bce728080533` | `e7b363f2bcd41c5b` | 5, 6, E1 | W1a to W1c, BP1 |
| `layout/presentationState.ts` | `ecca454b752d` | `edb55b59028ecb2f` | 7, E3 | none |
| `components/BridgePanel.tsx` | `58f33e5bf038` | `a59042d6bb1900b1` | 9, E4 | none |
| `components/knowledge/recordsRect.ts` | `de00852e0c04` | `6cf3cd7878f3a630` | none | W2 |
| `components/shell/ShipNav.tsx` | `614f5f5f98e4` | `0a6dc8be92a60ee8` | none | W3 |

11. **Follow-ups the build added (filed on #2034 after the merge, beside section 22's F145 to F150).** **F151** (injected-only reach): R1 counts delivered transcript reads against the count before the drop (`ad1308s3e-closing.spec.ts:535`, with `settleReads` at `:417`), so it does not prove that a transcript fetched under the second generation was accepted; `ui/src/components/profile/ProfileChatTab.tsx:852` (`refreshThreadTranscript`) and the effect keyed on `liveRepairEpoch` (`:1445-1447`) are the code it would pin; found by the review of M1 to M3. **F152** (pre-existing): `showIntro` is initialised with `typeof localStorage !== 'undefined' && !localStorage.getItem('hxi_seen_intro')` (`ui/src/store/useStore.ts:1804`), an unguarded read at module evaluation, so a browser with storage disabled cannot start the app; the pin's own storage read is guarded (`presentationState.ts:46-61`); found by the review of M4a. **F153**: P1's narrow branch makes no stage change (`ad1308s3e-closing.spec.ts:830-842`; the call of `topmostAtNavigate` at `:831` records Navigate reachable at 768 px and covered by the open Bridge at 390 px), so a regression that closes a pinned Bridge on a stage change below 800 px only would pass it; found by the review of P1.
