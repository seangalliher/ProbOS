# AD-1308 slice 3: the plan (the cut, the slice-wide decisions, the drift and the follow-ups)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-05

| | |
|---|---|
| Issue | #1363 (AD-1308), program #1360. Slice 3 per the issue: "Remaining full/compact/mobile hosts, restored-layout migration, and compatibility checks. Each slice must have a real mounted consumer, not an unused registry." |
| Read at | `40fafc432d7283e6b47438323086b15e09feeeff` (merge of #2059), 2026-12-05. 1a `54505c33`, slice 1 `fc3a7d3c`, 1b `bdf03fbe`, 2a `8f306eff`, 2b `449b0cbe` are in it. Read, Grep, Glob, `git` and `gh` only; no test, build or install. |
| This file | Decisions and contracts for all four cuts. The build prompt for **3a** is `prompts/ad-1308-s3a-every-place-closes-the-same-way.md`. 3b, 3c and 3d each get their own build prompt, drafted when its predecessor has merged, with anchors re-read then (section 4 says why). |
| Numbering | No new AD (ceiling AD-1419, next AD-1420, `scripts/ad_ceiling.py` 2026-12-05). No BF. Follow-ups F74 to F83 (#2034 holds F1 to F73). |

---

## 1. The cut and the order (S3-D1)

Slice 3 as the issue states it is about 220 Vitest cases and 14 milestones of real risk. It is cut into four:

| Cut | Name | Scope | Est. Vitest | Milestones | Depends on |
|---|---|---|---|---|---|
| **3a** | Every place closes the same way | The remaining full-App hosts: Conversations, Crew, the Ward Room, Ship's Records on the one lifecycle (F25); inner layers return focus (F64); Records stops closing on stray Escapes (2b `:394`, Records half); stage tabs 24 px (F67); F22 and F24 settled by decision | 44 | 4 | nothing |
| **3b** | One way in on every shell | A parsed entry reader (F15, F60, F61); Compact and Mobile honour room links and reach any crew member and a two-agent room through the same `DestinationRef` requests (2b `:478`, `:666`; 2a `:640`) | about 56 | 4 | nothing (parallel with 3a) |
| **3c** | The layout remembers, and nothing covers the way out | S2-D12's first versioned key and its migration; the band stays reachable over a full-height room (F31); Ship's Records bounded to the viewport (F74); the privacy indicators' remaining clearance (F68, F69, F71, F32) | about 62 (may split into 3c1 layout and 3c2 indicators at drafting) | 4 | 3a (both edit `ShipNav.tsx`) |
| **3d** | Rooms by identity | Group-room links with a thread-existence check (F29, F63, F65); the Ward Room as a `DestinationRef` kind (F66's first extension) | about 50 | 4 | 3b (`roomUrl.ts`, the parsed reader) and 3c (`AgentProfilePanel.tsx`) |

**Order:** 3a first, the cut the Captain feels first: every place he opens every day answers Escape and gives focus back. 3b may run in parallel with 3a (disjoint files, section 5). 3c follows 3a; 3d follows 3b and 3c.

Where the orchestrator's guess differs: the compact and mobile navigation is not cut together with the full App's Escape and focus work, because the two share no file, carry different risk (AD-1243's mobile thread ownership and the #1369 compact cases against 1a's lifecycle) and different reviewers' consumers. The layout migration is not cut alone, because its first real consumer is the room's size and F31 (the room covering the band), so the band's reachability travels with it.

---

## 2. Slice-wide decisions (recorded on #1363 as "decided by the Architect")

| # | Decision | Reason |
|---|---|---|
| S3-D1 | The cut and order of section 1. | Builder-sized cuts; each has a mounted consumer. |
| S3-D2 | **One semantic request model, one presenter per shell.** Every entry point on every shell asks for a place with a `DestinationRef` (`navigation/destinations.ts:20-22`). The full App presents it with `openDestination` (the store's room initializers, consumed by `AgentProfilePanel`). Compact and Mobile present it with a new pure `presentInConversationShell(ref, deps)` (3b): `crew` selects that crew member's default 1:1 thread (`threadIdByAgent`, else the existing `getOrCreateAgentThread`, `threadApi.ts:593-609`, which returns the canonical default and forks nothing); `room` selects the thread. Both return the same `DestinationOutcome`. Compact and Mobile never set `activeProfileAgent` or `activeProfileThreadId`. | #1363: "Desktop/touch/keyboard actions produce the same semantic requests" and "Route ... desktop/compact/mobile entry points through public destination actions that initialize the same consumer". Compact and Mobile have no quarters to open; their consumer is the conversation pane, driven by `activeThreadId` (`CompactApp.tsx:77-85`). AD-1243 pins that Mobile leaves the desktop profile alone (`MobileShell.test.tsx:192-201`). |
| S3-D3 | **Compact and Mobile navigate with `ThreadSidebar`, not the band.** Compact already mounts it (`CompactApp.tsx:214-221`); Mobile gets it as a drawer (it already becomes a `role="dialog"` overlay with Escape below 600 px, `ThreadSidebar.tsx:986-994`). The sidebar gains one control, **Crew** (`aria-label="Talk to a crew member"`), that opens the existing `NewChatModal` with the shell's presenter injected (one agent: a `crew` request; two or more: a thread, then a `room` request, as `NewChatModal.tsx:47,63` do with `navigate`). The existing **New chat** (a Yeo thread, `ThreadSidebar.tsx:669-682`) is unchanged. | The band's other places (the roster, the Work Board, Ship's Records, Settings) do not exist in these shells, so a band there would list places it cannot open. Conversations is what they are. The two-agent room journey is #1363's acceptance line for "CompactApp and supported mobile entry". |
| S3-D4 | **The entry route is parsed (F15).** `resolveEntryTarget` reads the hash's segments as the hash readers do (strip one `#`, split on `&`, a segment's key is the text before its first `=`, decoded by `URLSearchParams`) and routes on a segment whose key is `compact` or `desktop`, compared case-insensitively, whatever its value; values never route. Precedence is unchanged: compact, then desktop, then the device gate. | `entryRoute.ts:9-11` lowercases the whole hash and tests substrings, so an agent id holding either word reroutes the shell. Today's hashes (`#compact`, `#desktop`, `#compact&view=system`, `desktop/src/main/index.ts:115`) route as before (`entryRoute.test.ts:39-58` unchanged). |
| S3-D5 | **With S3-D4, `isLinkableCrewId` drops its `compact`/`desktop` test (F61), and `crewHash`'s `keyOf` stops lowercasing (F60).** | The test existed only because of the substring reader (`roomUrl.ts:65-69`). Every reader takes `view` and `agent` exactly (`destinations.ts:88-90`, `deepLinkView.ts:50`), so the writer must too. Pins change in 3b (section 4.1). |
| S3-D6 | **F59 closes without a change.** | Injected-only: the deferred cleanup of `applyCrewDeepLink` (`destinations.ts:118-133`) is called once, by the first `hashchange` or the unmount (`roomUrl.ts:123-142`). |
| S3-D7 | **The first versioned key is the quarters' size: `probos.room.size.v1`**, value `{ "w": number, "h": number }`, valid when both are finite and `w` is in [280, 7680] and `h` in [200, 4320]. Migration is additive (S2-D12): with `.v1` absent, read `hxi_profile_panel_size`, validate it, write `.v1`, leave the legacy key. **Expand phase:** every write also writes the legacy key, until a cleanup slice removes it, so an older `ui/dist` (a rollback) still restores the Captain's size and the 15 existing reads of the legacy key in tests and specs stay true. A missing, unparsable or invalid value gives the default `{420, 580}` and never throws. | The quarters are the place whose restored size can hide the way out (F31), and the issue's acceptance says old layout state must survive. The module, `ui/src/layout/presentationState.ts`, has exactly this consumer in 3c; the second key comes with its own consumer. |
| S3-D8 | **Not migrated in 3c:** every other layout key (Conversations' size, the Ward Room's and Personnel's mode and rect, the sidebar, the artifact drawer, the workspace rail, the camera preview and corner, the meeting heights), every preference, and all user content (section 6). **No presentation reset is built** (S2-D12's reset needs a control, and Settings is AD-1312's; F81). | One key, one consumer (#1142's "no unused library"). The reset rule stands for when it is built: only `probos.*.v*` and listed legacy layout keys, never `hxi_chat_history`. |
| S3-D9 | **The band stays reachable over a full-height room (F31).** The band publishes its rect through 2b's inset module as a second producer; `placeRoom` clears it exactly as it clears a top-corner hearing block (`roomPlacement.ts:17-19`, the same `MIN_CLEARED_HEIGHT` floor). A room that overlaps the band horizontally starts at 40 and is 40 px shorter; its stored size is unchanged. | #1363: "Keep navigation reachable during ... full views". 2b rejected reserving the strip because it moves #1369's geometry pins; #1369 is a usability issue ("keep conversation, drawers, and primary controls usable", closed), not a Captain decision, so 3c changes those pins with recorded reasons: the top-left cases of `AgentProfilePanel.threadKeyed.test.tsx` and `conversation-viewport.spec.ts:1478-1483` (height `min(stored, viewport)` becomes `min(stored, viewport - 40)` where the room covers the band). |
| S3-D10 | **The indicators (3c):** a non-finite rect is refused at publication (F69); a bottom-corner hearing block publishes and both consumers clear it from the bottom (F68); the Navigate list opens below a published top-left block (F71); `CameraLiveIndicator` publishes its rect too, after a browser measure with a camera fixture confirms F32. Ship's Records is bounded to the viewport like the roster (F74). | 2b's remaining clearance rows, with the module that already exists. |
| S3-D11 | **Group-room links (3d):** `#view=room&thread=<encoded id>`; the reader asks the existing `GET /api/threads/{id}` (`src/probos/routers/threads.py:363-369`, 404 when unknown) through a new tri-state `readThreadPresence` (found, missing, unavailable; `getThread`, `threadApi.ts:571-584`, maps both 404 and a network failure to `null`). Found: open as Conversations opens a room (the host rule of `ChatsPanel.tsx`'s open path, `:376`). Missing: clear the keys, outcome `unknown_room`. Unavailable: open nothing, keep the keys. Rooms with a thread override get Copy link with this form (F63). `openDestination` refuses an empty or invalid id (F65). No backend change. | F29 needs the existence check; the endpoint exists. Matrix addresses rooms by a stable id and reports a missing one as not found, never as an empty room. |
| S3-D12 | **The destination model's first extension (3d) is `{ kind: 'wardroom'; channelId?: string }`**, opened through `openWardRoom(channelId)` (`useStore.ts:2510-2532`). Its consumers are real today: the Bridge's Communications station (`stations.tsx:101,112`) and the `#view=wardroom` reader (`deepLinkView.ts:79-81`), both moved onto it. The Ready Room, department spaces and the Holodeck stay candidate destinations (F66): none has an HXI surface or an HTTP route (absence 3), so each needs a backend contract first. The research's recommendation 5 (cheap, deterministic transitions with admission outcomes, no model call deciding where to go) is adopted as `DestinationOutcome`; recommendations 1 and 7 (a room state object; departments as spaces with restricted joins) need a server-side room-state read model, which is the main lane's to design (F82). | The Captain's direction (#1363, comment 7403115566): rooms are destinations by identity, new kinds added the same way, the Ready Room and departments not in scope now. "Only as far as a real mounted consumer uses it." |

**Captain conditions.** None is met: all are presentation, navigation or accessibility inside #1360; no control weakened, no authority widened, no backend contract designed, no recorded Captain decision reversed (the Captain's full-access rule is unaffected: no cut hides a room from him). **The one he is most likely to overrule:** S3-D9 (a full-height room becomes 40 px shorter so the band stays visible). The alternative is to keep #1369's geometry and accept F31.

---

## 3. What the Captain will see (three sentences per cut)

- **3a.** Every place he opens from the band (Crew, Conversations, Knowledge) and the Ward Room takes the keyboard when it opens and closes on Escape, and the amber ring lands back on the name he chose. Inside a crew member's quarters, closing a task form or a picker puts the ring back on its button, so one more Escape closes the quarters. Ship's Records no longer vanishes when he presses Escape somewhere else, and the view tabs are a little taller.
- **3b.** A room link he copied opens that crew member's conversation in the Yeo tray app and on his phone, instead of Yeo's. In both, a **Crew** control in the threads list starts a 1:1 with anyone aboard or a room with two of them. Hand-typed links whose ids happen to contain "compact" or "desktop" no longer flip the HXI into another shell.
- **3c.** A crew member's quarters sized to fill the screen now stop just under the navigation band, so Crew, Conversations and the rest are always visible, and Ship's Records fits a narrow window with its ✕ on screen. His saved quarters size carries over and survives going back to an older build. The hearing block in any corner, and a top-left one over the Navigate list, no longer cover controls.
- **3d.** A group room has a Copy link like the 1:1 quarters, and a link to a room that no longer exists says so and opens nothing instead of an empty room. The Ward Room opens through the same address-by-identity path as quarters and rooms. Nothing else changes on screen.

---

## 4. The later cuts at contract level

Each later prompt re-reads its anchors at its base: 3a changes `ShipNav.tsx` and the four panels, and 3b changes `roomUrl.ts`, so anchors read now would be stale by then (the measured cost of drafting ahead: 2b's three re-verification passes). The contracts below are binding; line numbers are as read at `40fafc43`.

### 4.1 3b: one way in on every shell

**Files.** `entryRoute.ts` (S3-D4); `navigation/roomUrl.ts` (`keyOf`, `isLinkableCrewId`); new `navigation/conversationShell.ts` (`presentInConversationShell(ref, deps: { store; getOrCreateAgentThread }) : Promise<DestinationOutcome>` and `installConversationShellReaders({ target, location, store, present })`, built on `installHashNavigation` and `parseCrewDeepLink`); `CompactApp.tsx` (install the readers; pass the presenter to the sidebar); `MobileShell.tsx` (the drawer; the chat follows the selected conversation, Yeo by default, keeping AD-1243's claim rules); `sidebar/ThreadSidebar.tsx` (optional `onCrew` prop rendering the **Crew** control); `chats/NewChatModal.tsx` (optional `present` prop, default `navigate`). No writer of the hash in Compact or Mobile (readers only).

**Migrations and their pins.**
- `entryRoute.ts`: `entryRoute.test.ts:39-76` unchanged. `roomUrl.ad1308s2.test.ts:141-147` pinned the defect (`'\u00ACompact'` and the like route to compact or desktop): they change to `'mobile'` with the reason inline (a `?raw`-style pin of the shipped fault).
- `keyOf`: 6.2-3's `#VIEW=agents&desktop` expectation and its false comment change (2a F60's own fix text).
- `isLinkableCrewId`: the cases asserting a `compact`/`desktop` id is not linkable change; the Builder enumerates them with `grep -n "compact\|desktop" ui/src/navigation/__tests__/*.ts` at M0.
- `MobileShell`: every case of `MobileShell.test.tsx:192-440` (AD-1243) passes unchanged; 3b adds the selected-conversation path beside them. If that is not possible without changing one, stop: it is an AD-1243 contract.
- `ThreadSidebar.newChat.test.tsx` unchanged (New chat still creates a Yeo thread).

**Tests (about 56).** Parsed reader (8), `roomUrl` additions (3), presenter (10), shell readers (6), Compact (8), Mobile drawer and derivation (12), sidebar Crew control (4), `NewChatModal` presenter (3), crossing tests link → presenter → visible conversation (2).

**Browser spec.** `ui/e2e/ad1308s3b-shells.spec.ts`, its own config pair cloned from 2b's, port **5207** (5205 is reserved by the drafted slice 2c prompt, `prompts/ad-1308-s2c-a-click-on-empty-canvas-closes-the-room.md:293`), `installIssue1369Isolation`, escapes empty. Projects: Compact at 390x844, 768x1024 and 1440x1000 (`/#compact`), and a PADD at 390x844 (`isMobile: true`, `hasTouch: true`; the 3b drafting session measures which other width `getBreakpoint()` calls `mobile`, `hooks/usePadDevice.ts:43-45`). Tests: a crew link opens that crew member's conversation (Compact, PADD); the two-agent room journey through **Crew** (Compact, PADD); a crew id containing `compact` opens the full App on a desktop; `#compact&view=crew&agent=<id>` stays Compact.

**Milestones.** M1 the reader, `roomUrl` and the presenter; M2 Compact; M3 Mobile; M4 the browser spec plus `issue1369` (its Compact and MobileShell cases are the consumers), `ad1308s2`, `ad1308`. **Mutation headlines:** substring routing restored; `keyOf` lowercases; the presenter sets `activeProfileAgent`; the sidebar's Crew control calls `navigate`; Mobile ignores the reader. **Live check:** copy a crew member's room link, open it in the tray app and on a phone; use **Crew** to start a room with two crew members in each.

### 4.2 3c: the layout remembers, and nothing covers the way out

**Files.** New `ui/src/layout/presentationState.ts` (`readPresentation(spec)`, `writePresentation(spec, value)`; `spec = { key, legacyKey?, validate, fallback }`; never throws); `profile/AgentProfilePanel.tsx` (`:137-150` read and write through it); `components/ui/indicatorInset.ts` (named producers, refusal of non-finite rects); `components/shell/ShipNav.tsx` (publishes its rect; the Navigate list clears a top-left block); `profile/roomPlacement.ts` (the band clearance); `BridgePanel.tsx` (the bottom inset); `perception/HearingStatus.tsx` (bottom corners publish); `perception/CameraLiveIndicator.tsx` (publishes, after the measure); `KnowledgeBrowserPanel.tsx` (bounded to the viewport, F74).

**Migrations and their pins.**
- `hxi_profile_panel_size` → `probos.room.size.v1` (S3-D7). `AgentProfilePanel.threadKeyed.test.tsx` (15 reads of the legacy key) and the four specs that seed it (`conversation-viewport.spec.ts:985,1400,1434`, `crew-session-live-refresh.spec.ts:178`, `group-reply-identity.spec.ts:154`, `room-attachments.spec.ts:27`) stay true by the expand-phase dual write; new cases prove the migration, the validator and that a bad value never breaks boot.
- F31 geometry (S3-D9): the threadKeyed cases whose placed room overlaps the band (`:229-235` and the oversized cases) and `conversation-viewport.spec.ts:1478-1483` change, each with its reason inline. Everything else in #1369's matrix stays.
- `HearingStatus.test.tsx` and 2b's `roomPlacement` and `indicatorInset` cases: the bottom-corner and producer changes add cases; any existing expectation that a bottom block publishes `null` changes with the reason inline.

**Tests (about 62).** Presentation state (12), the room's size (6), band producer and placement (12), F69 (3), F68 (10), F71 (5), F32 (4), Records bounds (6), crossing (4). If the drafting count passes 80, cut 3c1 (versioned key, F31, F74) from 3c2 (F68, F69, F71, F32).

**Browser spec.** `ad1308s3c-layout.spec.ts`, port **5209**, projects 390x844, 768x1024, 1440x1000. Tests: an oversized stored room leaves the band visible and hit-testable; the legacy size migrates and the stored legacy value survives; Records' ✕ is on screen at 390 and 768; a bottom-corner block covers neither the Bridge's last row nor the composer; a top-left block does not cover the open Navigate list; a camera indicator (fixture) does not cover the BRIDGE launcher. **Live check:** drag the quarters to full height: the band stays above them; reload: the size is kept; move the hearing indicator to the bottom left and open the Bridge.

### 4.3 3d: rooms by identity

**Files.** `navigation/destinations.ts` (the `wardroom` kind; outcomes `unknown_room`, `unavailable`, `invalid`; id admission for F65), `navigation/roomUrl.ts` (room links), `sidebar/threadApi.ts` (`readThreadPresence`), `profile/AgentProfilePanel.tsx` (Copy link for rooms with a thread override), `bridge/stations.tsx` and `deepLinkView.ts` (Ward Room through `navigate`), `conversationShell.ts` (room links in Compact and Mobile).

**Migrations and their pins.** `deepLinkView.test.ts`' Ward Room dispatch expectation (it asserts `openWardRoom` is called; it still is, through `openDestination`); the stations' tests that assert the Ward Room action; `destinations.ad1308.test.ts`' exhaustive-kind cases (the `never` branch, `destinations.ts:51-54`). Each found by grep at M0, each updated with its reason.

**Tests (about 50).** Thread presence (6), room link writer and reader (12), Copy link for rooms (8), admission (5), the `wardroom` kind and its two consumers (8), Compact and Mobile room links (6), crossing link → presence → room (5).

**Browser spec.** `ad1308s3d-rooms.spec.ts`, port **5211**: a group room's Copy link reopens it after a reload; a stale room link clears itself and opens nothing; an unreachable thread read leaves the link in place; the Ward Room opens from the Communications station. **Live check:** copy a group room's link, reload, it opens; delete that room in Conversations, reload the link: nothing opens and the address clears.

---

## 5. Readiness

| Question | Answer |
|---|---|
| What must merge first | Nothing: 2a and 2b are in `main` at `40fafc43`. |
| Anything blocking a Builder | No. 3a is ready (its prompt). 3b's prompt can be drafted now in parallel; 3c's after 3a merges; 3d's after 3b and 3c merge. |
| Slice 2c | The untracked `prompts/ad-1308-s2c-a-click-on-empty-canvas-closes-the-room.md` (F53) edits `CognitiveCanvas.tsx` and a new `canvasMiss.ts` and reserves port 5205; it shares no file with any slice-3 cut and may run beside 3a. |
| Parallel | 3a with 3b: their files are disjoint (3a: `overlay.ts`, `navAnchors.ts`, `ShipNav.tsx`, `ViewSwitcher.tsx`, the four panels, five in-room files; 3b: `entryRoute.ts`, `roomUrl.ts`, `conversationShell.ts`, `CompactApp.tsx`, `MobileShell.tsx`, `ThreadSidebar.tsx`, `NewChatModal.tsx`). Each merges `main` before its gate. 3c and 3d are serial. |
| Backend asks | None for 3a to 3d. One ask is recorded for the main lane, not designed here: a per-room state read model (members, join rule, history visibility, purpose, duty or free mode) for each `DestinationRef`, which the research's recommendations 1 and 7 and any Ready Room, department or Holodeck destination need (F82). |
| Research files | `D:\ProbOS\reports\Rooms in agent frameworks.md` and its notes are read, not used by 3a; 3d is the first cut that cites them and commits them (the Captain's comment 7403559180). |

---

## 6. Persisted presentation state at `40fafc43`

`git grep -n "localStorage" -- ui/src` with tests excluded gives 20 files at `40fafc43`; one of them is a test outside `__tests__` (`components/personnel/CrewPersonnelConsole.test.tsx`), so **19 source files**. Two (`CameraLiveIndicator.tsx:8`, `sidebar/ProjectRow.tsx:11`) mention it in comments only.

| Kind | Keys (file) | 3c |
|---|---|---|
| Layout | `hxi_profile_panel_size` (`AgentProfilePanel.tsx:139,149`) | **migrated** to `probos.room.size.v1` (S3-D7) |
| Layout | `probos.chatsPanel.size` (`ChatsPanel.tsx:129,170`); `probos.wardroom.mode`, `probos.wardroom.rect` (`useStore.ts:1015-1016`); `probos.personnel.mode`, `probos.personnel.rect` (`useStore.ts:1070-1071`); `probos.sidebar.collapsed`, `probos.sidebar.projects.expanded` (`ThreadSidebar.tsx:52,56`); `probos.artifactDrawer.collapsed` (`ArtifactDrawer.tsx:25`, `useStore.ts:2503`); `probos.workspaceFiles.collapsed`, `probos.workspaceFiles.previewW` (`WorkspaceFilesRail.tsx:54,302`); `probos.camera.indicator_corner`, `probos.camera.preview_enabled`, `probos.camera.preview_position` (`useCameraStore.ts:7-9`); `hxi_meeting_chat_height` (`chat/meetingChatHeight.ts:8`); `hxi_meeting_gallery_scale` (`MeetingView.tsx:29`); the left-rail flags (`leftrail/LeftRail.tsx:60-79`) | not migrated; read as today |
| Preference | `hxi_sound_volume` (`soundEngine.ts:28`), `hxi_sound_enabled`, `hxi_voice_enabled`, `hxi_wake_word_enabled`, `hxi_atmosphere_prefs` (`useStore.ts`), `hxi_voice_name` (`voice.ts:137`), `probos.proactive.softDisable` (`ProactiveStatusSection.tsx:18`), per agent `hxi_chat_tts_<id>`, `hxi_chat_screen_mode_<id>`, `hxi_chat_mic_mode_<id>` (`ProfileChatTab.tsx:120-130,537`) | not layout; untouched |
| Dismissal | `hxi_seen_intro` (`useStore.ts:1795`, `WelcomeOverlay.tsx:19`), `hxi_mic_hint_dismissed` (`MicPermissionHint.tsx:17`) | untouched |
| User content | `hxi_chat_history` (`useStore.ts:1628,3201,3305`; `IntentSurface.tsx:2524`) | never touched by any migration or reset (S2-D12) |

---

## 7. Follow-ups (F74 onward; filed on #2034 after 3a merges)

| # | Finding | Evidence | Owner |
|---|---|---|---|
| F74 | Ship's Records is fixed at 800x640 from (90, 90), not bounded to the viewport: at 390 and 768 px its ✕ is off-screen. | `KnowledgeBrowserPanel.tsx:111-113`; 3a spec 6 reports the rect | 3c |
| F75 | After the quarters close during a call, no surface shows that the call is still live: only the quarters and the host read `meeting_active`. Whether ✕ should offer to end the call is a product question. | absence 3 of the 3a prompt; S3a-D9 | the calls owner, or a later AD-1308 cut |
| F76 | One Escape in the open Navigate list still closes an open room menu: the three menus' capture listeners close on any Escape. | `ProfileChatTab.tsx:688,710`; `CallMenu.tsx:77`; 2b section 8 | accepted (3a section 2); revisit with a room-scoped layer test |
| F77 | Compact runs the hearing lifecycle but renders no hearing block, and Mobile runs neither. AD-1378 S1-H chose this for Compact (`CompactApp.tsx:55-56`; `CompactApp.hearing.test.tsx:119`). Whether another indicator in Compact shows a live speech mic was not checked. | `useHearingLifecycle.ts:5-6`; `MobileShell.tsx` imports no hearing module | AD-1378 owner (observation, not a defect claim) |
| F78 | The Ward Room's composer keeps a mention query with no Escape of its own, so Escape with a mention list open closes the Ward Room (the text is kept). Inferred from the code, not measured. | `wardroom/ChatInput.tsx:15,17`; 3a absence 7 | an HXI accessibility pass |
| F79 | Mobile entry ignores every link: a room link opened on a PADD shows Yeo. | `main.tsx:31-41`; `MobileShell.tsx` installs no address reader | 3b |
| F80 | The mobile mesh is display-only, so a PADD cannot select a crew member from it. | `components/mesh/MobileMesh.tsx` (no click, tap or select handler; Grep) | AD-708 follow-up (3b reaches the crew through the sidebar instead) |
| F81 | S2-D12's presentation reset has no control to consume it. | S3-D8 | AD-1312 (Settings) |
| F82 | Room state (members, join rule, history visibility, purpose, mode) has no read model, so the research's recommendations 1 and 7 and the Ready Room, department and Holodeck destinations cannot be presented. | research comment 7403559180; absence 3 | the main lane's backend queue (an issue to file) |
| F83 | Leaving Compact for the full HXI drops the current conversation: the browser fallback clears the hash and the tray loads an empty hash. | `CompactApp.tsx:41-51`; `desktop/src/main/index.ts:111-117` | 3b if cheap, else a follow-up |

### Inherited rows, disposition

| Row | Disposition |
|---|---|
| F15, F60, F61 | 3b (S3-D4, S3-D5) |
| F22 | Closed without a change (S3a-D8) |
| F24 | Answered without a change (S3a-D9); F75 |
| F25, F64, F67; 2b `:394` (Records half) | 3a |
| 2b `:394` (room-menu half) | F76 |
| F29, F63, F65 | 3d (S3-D11) |
| F31, F68, F69, F71, F32 | 3c (S3-D9, S3-D10) |
| F59 | Closed without a change (S3-D6) |
| F66 | 3d builds the Ward Room kind (S3-D12); the Ready Room, departments and Holodeck stay F66 and need F82 |
| 2b `:478`, `:666`; 2a `:640` | 3b (S3-D2, S3-D3) |
| S2-D12 | 3c (S3-D7, S3-D8) |

---

## 8. Drift against 2a and 2b as built, and against the request

| Claim | At `40fafc43` |
|---|---|
| Request: "`useHearingLifecycle.ts` mounts AD-1378's hearing block there" (Compact and Mobile) | **Does not hold.** The hook renders nothing ("only HearingStatus renders anything", `useHearingLifecycle.ts:5-6`); Compact calls it (`CompactApp.tsx:56`) and renders no `HearingStatus`; Mobile calls neither (Grep `useHearingLifecycle\|HearingStatus` outside tests: `App.tsx:40,155`, `CompactApp.tsx:26,56`, `HearingStatus.tsx:20,151` only). The block exists only in the full App. |
| Request: 20 files hold `localStorage` | Holds; one is a test outside `__tests__` (section 6). |
| 2a `:640`: Compact, Mobile, `ThreadSidebar` and `useHearingLifecycle` mount no `App` | Holds (`main.tsx:33-53`). |
| 2b `:478`: Compact, Mobile and `ThreadSidebar` do not render the band | Holds (`ShipNav` is rendered only by `IntentSurface`, which only `App.tsx:131` mounts). |
| 2a F24's anchors | Moved (3a section 25). |
| 2a F25 "only the Ship's Locker has Escape" | Stale (3a section 25). |
| 2b F67's anchor | Moved to `ViewSwitcher.tsx:48-67`. |
| 2a S2-D8: ids holding `compact`/`desktop` are never written | Holds (`roomUrl.ts:67-69`); 3b removes it with the parsed reader. |
| 2b F66: the Ready Room is backend only (AD-475) | Holds: no HTTP route and no UI (absence 3). |
| 2a S2-D12's scheme `probos.<surface>.<name>.v<N>` | Unbuilt (no `.v1` key in `ui/src`); 3c builds it. |

---

## 9. Risks the plan cannot close

| # | Risk | Where it is settled |
|---|---|---|
| P1 | Mobile's selected-conversation path may not fit beside AD-1243's claim rules without changing a pinned case | 3b M3 stops and returns if a case must change |
| P2 | The width at which a PADD routes to Mobile besides 390 is not measured | 3b drafting reads `useBreakpoint`; 3b's spec measures |
| P3 | F31's fix changes #1369 geometry pins in the isolated #1369 spec | 3c records each change; the Captain may overrule S3-D9 |
| P4 | F32 (camera and screen indicators over the BRIDGE launcher) is computed, not measured | 3c measures with a camera fixture before changing code |
| P5 | Screen readers and touch beyond the PADD project are not tested | Not claimed in any cut |

---

## 10. Prior Art and Blind Spots

Date used for the overdue checks: **2026-12-05**.

| Source | Decision | Reason |
|---|---|---|
| Captain's rooms direction and research (#1363 comments 7403115566, 7403559180; `D:\ProbOS\reports\Rooms in agent frameworks.md`, "Ranked recommendations" and "What not to copy") | **Absorb** rooms by identity (S3-D2, S3-D12), recommendation 5 as `DestinationOutcome` admission (S3-D11). **Defer** 1 and 7 to a backend read model (F82); 4 to AD-1392; 2, 6, 8, 9 as recorded there | The UI can present identity and outcomes; room state is server-owned. "Do not copy spatial deliberation": nothing in slice 3 uses coordinates. |
| [Zustand `persist`: `version` and `migrate`](https://zustand.docs.pmnd.rs/reference/integrations/persisting-store-data) ([middleware reference](https://zustand.docs.pmnd.rs/reference/middlewares/persist)) | **Adapt** | A versioned value with a migration function is the established shape; ProbOS keeps the version in the key (S2-D12) and migrates per key, because its keys are distributed across components, not one persisted store. Zustand drops a mismatched version without `migrate`; S3-D7 always falls back to the validated legacy value or the default. |
| Expand/contract migration | **Adopt** | The dual write (S3-D7) is the expand phase; the cleanup slice is the contract phase, so a rollback reads valid state. |
| [Matrix room ids versus aliases](https://spec.matrix.org/v1.7/client-server-api/) | **Adopt** | A link names the stable id; a missing room is reported as not found (S3-D11), never opened empty. |
| [APG dialog pattern](https://www.w3.org/WAI/ARIA/apg/patterns/dialogmodal/) and [W3C F85](https://www.w3.org/WAI/WCAG21/Techniques/failures/F85.html) | **Adopt** (3a) | Focus to a logical alternative when the invoker is gone. |
| `docs/research/` | **Considered** | No study covers HXI navigation, entry routing or persisted layout. |
| `docs/research/reference-projects.md`: MCP Apps (overdue), AG-UI (*never*) | **Considered, deferred** | Not about navigation, entry or layout. No row examined, none updated. |

**Blind spots named:** a rollback of `ui/dist` against a migrated key (the dual write); AD-1243's mobile thread ownership (S3-D2); the PADD width (P2); a stale versus an unreachable thread (S3-D11's third state); a hash id that reroutes the shell (S3-D4); the #1369 geometry pins (S3-D9); Compact's hidden hearing block (F77); a phone opening a copied link (F79).

---

## 11. Verified Against Codebase (2026-12-05, `40fafc43`)

The 3a prompt's section 25 lists the commands for 3a's anchors. The plan adds:

```text
git rev-parse HEAD
  40fafc432d7283e6b47438323086b15e09feeeff
gh issue view 1363 --json body
  "3. Remaining full/compact/mobile hosts, restored-layout migration, and compatibility checks."; acceptance lines on semantic requests, old layout state, CompactApp and mobile journeys, 390x844/768x1024/1440x1000
gh issue view 1363 --json comments (filtered to 7403115566, 7403559180)
  the rooms table; "slice 3 ... should treat rooms as destinations by identity"; recommendations 1, 5, 7 for slice 3's destination model
Read D:\ProbOS\reports\Rooms in agent frameworks.md:98-137
gh issue view 1369 --json title,state
  "HXI: Keep conversation, drawers, and primary controls usable at supported viewport sizes" | CLOSED
gh issue view 2034 (body and comments, grep F7x)
  F70 to F73 present; no F74
Read ui/src/entryRoute.ts
  8-13 lowercases the hash and tests substrings
Read ui/src/main.tsx
  31 resolveEntryTarget(window.location.hash, isPadDevice()); 33-53 three roots
Read ui/src/CompactApp.tsx
  41-51 switchToFull; 54-56 useWebSocket, useHearingLifecycle; 77-85 agent from activeThreadId; 214-221 ThreadSidebar; 233 ProfileChatTab
Read ui/src/MobileShell.tsx
  42-108 Yeo only, AD-1243 claim and release of activeThreadId; 64 chat/mesh toggle; no reader, no hearing
Read ui/src/__tests__/MobileShell.test.tsx:186-205
  193-201 Mobile sets no activeProfileAgent/activeProfileThreadId
Read ui/src/components/sidebar/ThreadSidebar.tsx:1-66, 487-526, 655-694, 900-1034
  58-65 props; 501-525 narrow below 600 px; 669-682 New chat creates a Yeo thread; 986-994 dialog role and Escape when narrow
Read ui/src/components/sidebar/threadApi.ts:505-619
  571-584 getThread maps 404 and failure to null; 593-609 getOrCreateAgentThread
Read src/probos/routers/threads.py:159-172, 363-369
  GET /api/threads/{thread_id} -> 404 "Thread not found"
Read ui/src/navigation/destinations.ts, navigate.ts, roomUrl.ts, host.ts, shipDestinations.ts
  destinations.ts:20-22 DestinationRef; 41-56 openDestination; 72-75 validCrewLinkId; 86-92 parseCrewDeepLink; 106-134 applyCrewDeepLink
  roomUrl.ts:28-30 keyOf lowercases; 67-69 isLinkableCrewId; 123-142 installHashNavigation; 154-168 installAddressReaders
Read ui/src/deepLinkView.ts:12-91
  26-36 VIEW_TARGETS; 79-81 wardroom -> openWardRoom()
Grep "openWardRoom\(|openKnowledgeBrowser\(|openCrewManifest\(|openChats\(" ui/src (tests excluded)
  deepLinkView.ts:77,80; shipDestinations.ts:25,31,43; stations.tsx:101,112,114,126,142
Read ui/src/store/useStore.ts:2505-2534
  2510-2532 openWardRoom(channelId?)
Read ui/src/components/profile/roomPlacement.ts
  8-21 placeRoom; 17 clearanceBelow against the indicator only
Read ui/src/components/profile/AgentProfilePanel.tsx:125-170
  137-150 the size key read and write; 157 placeRoom
Grep "hxi_profile_panel_size" ui (node_modules excluded)
  AgentProfilePanel.tsx:139,149; threadKeyed test 15 lines; conversation-viewport.spec.ts:985,1400,1434; crew-session-live-refresh.spec.ts:178; group-reply-identity.spec.ts:154; room-attachments.spec.ts:27
Read ui/e2e/conversation-viewport.spec.ts:1390-1484
  1398-1403 oversized-saved seeds; 1478-1483 the room's height is min(stored, viewport)
Grep "localStorage" ui/src (tests under __tests__ and test/ excluded) and Grep "(_KEY|STORAGE_KEY)\s*=" for the key names
  section 6
Read desktop/src/main/index.ts:105-134
  115 "#compact" or ""; 125-127 #view=<id> for management views
Grep "ready.?room|holodeck" (case-insensitive) src/probos/routers and ui/src
  none in either
Grep "onClick|onSelect|onTap|navigate\(|setActiveThread" ui/src/components/mesh
  none
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py
  CEILING: AD-1419; NEXT: AD-1420
```

### Absence Verified (2026-12-05)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | Mobile installs no address reader and no hearing lifecycle | Read `MobileShell.tsx` (193 lines) | imports at `:7-16`: no `roomUrl`, `destinations`, `deepLinkView` or hearing module | yes |
| 2 | Nothing but `entryRoute.ts` decides the shell | Grep `resolveEntryTarget` over `ui/` | `entryRoute.ts:8`, `main.tsx:8,31`, tests | yes |
| 3 | No Ready Room or Holodeck surface or route | Grep `ready.?room\|holodeck` (i) in `src/probos/routers` and `ui/src` | none | yes |
| 4 | No versioned presentation key exists | Grep `localStorage` (section 6) for `\.v[0-9]` names | none | yes |
| 5 | The mobile mesh selects nothing | Grep `onClick\|onSelect\|onTap\|navigate\(\|setActiveThread` in `components/mesh` | none | yes (F80) |
