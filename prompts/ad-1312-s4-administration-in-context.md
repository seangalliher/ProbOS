# AD-1312 slice 4: administration in context

**One line.** Personnel's authority edits (a crew member's tool, skill and mesh-capability rows, ambient vision, tool certifications) and the profile's proactive-cooldown slider stop writing on one press: each press opens a one-change draft that names the crew member, the item, the value now and the change, where the value comes from and what the ship will actually do, with Apply and Discard. Apply reads the item fresh, writes once with today's route, body and reason, and reads again, and the row shows only what the ship reports. The crew member's pending capability requests appear in their Service Record through the shared card. Trust leaves the Health tab for a captioned "reported" row. Personnel, Metrics and the Ship's Locker join the one overlay lifecycle, Personnel fits narrow windows without rewriting its stored layout, and the native fields and raw buttons of the files S4 scans move onto the shared controls (the Clinical view's one textarea stays, F205).

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5, through the bridge), 2026-12-13
**Revised by:** claude-architect (Claude Code, Opus 5.5, through the bridge), 2026-12-13, review rounds 1 to 3

| | |
|---|---|
| Issue | #1366 (AD-1312), program #1360. The PR says `Refs #1366.` and closes nothing. S4 is the last cut of the plan (S1a #2126, S1b #2132, S2 #2140 and S3 #2147 are merged). |
| Plan | `prompts/ad-1312-plan-contextual-crew-knowledge-and-administration.md`: the S4 row at `:25`, P-D7 at `:43`, P-D8 at `:44`, section 4.4 at `:107-109`, the dependency row at `:121`. Section 26 lists every plan claim that no longer holds. |
| Status | **Draft, awaiting build.** Sections 27 (commits and review record) and 28 (build notes) are written by the orchestrator after the build. |
| Base | `e85f6a4b0d1c24fba07af62fc78641fbcbc631c7` (`origin/main` after S3 merged as #2147). Branch `feat/ad-1312-s4-20261213`. |
| Verified against | That commit, 2026-12-13, with Read, Grep, Glob, `git`, `gh`, `scripts/ad_ceiling.py` and web search for prior art (section 25). No test, build, install or script other than the AD ceiling was run. |
| Inputs | The first call's verification (`architect-1312s4-verify.out.txt`, decisions S4-D1 to S4-D12) and the measurement `measure-1312s4-admin.md` / `.json` (session `d5af8105`). The browser sections 1 to 9 were produced while this contract was drafted: 30 of 30 tests passed, 2026-12-13, 16:00 to 16:06 local, Chromium at 390 by 844, 768 by 1024 and 1440 by 900, through the capped runner (report header and section 1; JSON `"browser": {"executed": true, "date": "2026-12-13"}`). S4-D11's constants come from its sections 3 and 4 (S4-D11 states the derivation). Its route and code facts (section 10) were checked by this call (section 25) and hold, with one addition (F207). Its premises were checked: the fixtures are the consumers' minimal valid shapes, the spec asserts them, and no write was delivered or denied. It records one unexplained 25 GB memory reading on a first `w1440` run, not reproduced on the rerun, and one mislabelled probe (`escapeB` blurs the launcher first). Neither touches a number used here. |
| Numbering | No new AD and no BF: the slice is AD-1312's. AD ceiling AD-1431, next AD-1432 (`scripts/ad_ceiling.py`, 2026-12-13, from GitHub issue titles, 1688 issues, not truncated); not used. Follow-ups: **F201 is a reference row to #2146** (the Off/On semantics of `POST /api/agent/{id}/capabilities/set`, filed by the orchestrator as a main-lane bug); S4's own follow-ups are **F202 to F210** (section 22). The highest F number on #2034 and on #1366 is F200 (section 25, rows 3 and 4, rerun in review round 1, row 66). |
| Estimated tests | **76 named Vitest cases** (74 in 11 new files, 2 appended to existing files) and **88 runtime Vitest tests**: the guard's `it.each` (`convertedAreas.guard.test.ts:169`) adds one test per newly scanned file that is not control-free, 12 in all (section 6). Pin changes P1 to P7 (section 5.5). **1 new isolated Playwright spec**: 3 tests in 3 projects (9 runs) on a new config pair on port **5223**. |
| Scope | `ui/` only, plus the tracking documents of section 17. New production files: `components/ui/ConfirmStrip.tsx` (moved from `settings/SettingsConfirmStrip.tsx`), `components/ui/Textarea.tsx`, `components/crew/accessDraft.ts`, `components/crew/AccessDraft.tsx`, `components/crew/TrustReading.ts`, `components/personnel/personnelRect.ts`. Changed: `settings/SettingsPanel.tsx`, `settings/SettingsSidebar.tsx` (import path only); `profile/CapabilityPanel.tsx`, `profile/ProfileHealthTab.tsx`, `profile/ProfileInfoTab.tsx`; `personnel/CrewPersonnelConsole.tsx`, `ServiceRecord.tsx`, `ToolCertifications.tsx`, `SkillManagement.tsx`, `SkillLibrary.tsx`, `StandingOrders.tsx`, `RolePicker.tsx`, `SkillCoverage.tsx`; `BehavioralMetricsPanel.tsx`; `bridge/ShipsLockerPanel.tsx`; `store/useStore.ts` (one `export` word). No backend change, no route change, no new dependency, no CSS file, no new storage key. |

---

## 0. The slice (quotable)

> AD-1312 slice 4: administration in context.
>
> **An authority edit is a draft first.** In Personnel's Service Record, the buttons beside a tool, skill or mesh capability, beside ambient vision, and in Tool Certifications no longer write on one press. Each opens a draft under its row: the crew member, the item, what the ship reports now, the change, where the value comes from, and what the ship will actually do. For example, a tool's restriction reads "Adds a restriction at read. This record lowers a higher permission to read and never goes below read, so on its own it does not block the tool. Records already on file stay, and the ship applies them in the order it holds them." Discard (or Escape) closes it and changes nothing. Apply reads the item again first and sends nothing if it changed meanwhile. It writes once, with the same route, body and reason as before, and reads again, and the row shows only what the ship then reports. One draft is open at a time in each place. Selecting another crew member, switching Personnel's view or closing Personnel ends the draft.
>
> **The proactive-cooldown slider no longer writes on every step.** Moving it opens the same kind of draft. Apply reads the current interval first and sends nothing if it changed meanwhile; otherwise it sends exactly one write and says what the ship reported. The draft states that the write replaces any override, including one the Counselor set.
>
> **Pending capability requests where the crew member is.** The Service Record shows that crew member's pending capability requests through the shared decision card. Requests filed by the system or under another name are not listed there, and the record says so.
>
> **Trust is a reported number, not a verdict.** The Health tab no longer leads with Trust. The Profile tab shows "Trust score (reported)" with the caption "The ship sends a number whether or not trust was measured."
>
> **One lifecycle.** Personnel, Metrics and the Ship's Locker close on Escape and return focus to the control that opened them. Personnel's and Metrics' controls are real buttons. The Locker no longer covers the navigation band, and a failed catalog read says so, with Retry. Personnel fits a narrow window without rewriting the layout it stored.

---

## 1. Problem (anchors read at `e85f6a4b0`)

1. **Personnel writes authority on one press, optimistically.** `CapabilityPanel.tsx:258-271` flips the row before the POST (`:262`) and reverts on failure, with no identity check, so a late answer for one crew member can land on the next. The mesh toggle does the same (`:277-287`). The vision button flips first too (`ServiceRecord.tsx:365-385`). Tool certifications POST on one press (`ToolCertifications.tsx:170-213`).
2. **The words do not say what the server does.** A tool's Off issues a restriction **at read** (`src/probos/routers/agents.py:1829-1832`). A restriction only lowers a permission (`src/probos/tools/registry.py:331-335`), so this restriction never lowers it below read (another restriction on file can). A tool or skill On issues a grant and revokes nothing (`agents.py:1829-1832,1841-1844`), and a skill restriction beats a grant (`src/probos/cognitive/skill_catalog.py:395-396`). These are filed as #2146 (F201). The vision write flips the live profile **of the agent type** (`src/probos/crew_profile.py:831-836`) and saves the override per type (`agents.py:1177`), so it affects every crew member of that type, now and after a restart. The cooldown write deletes a Counselor's saved reason (`src/probos/proactive.py:1057-1060`).
3. **One tool can have several rows, and the UI keys them by tool id.** The capabilities route emits one row per active grant record, restrictions included (`agents.py:1264-1277`; measurement 10.1: `file_writer` and `report_writer` each printed twice). The editor keys rows by `c.id` (`CapabilityPanel.tsx:315,323`) and the inspect view too (`:475`), and the optimistic flip maps over every row with that id (`:262`).
4. **The cooldown slider writes on every change and hides failures.** `ProfileHealthTab.tsx:136-146` PUTs on each `onChange` and swallows errors (`:145`). React's `onChange` on a range fires per input step.
5. **Trust leads the Health tab with a verdict.** `ProfileHealthTab.tsx:27-58` shows Trust first with high/medium/low words (`:37`) and a colour band (`:12`), although the ship sends the prior mean for an unmeasured agent (`src/probos/consensus/trust.py:1020-1021`; `agents.py:256`). The Service Record prints a trust of 0 as a dash (`ServiceRecord.tsx:568`, F177).
6. **No pending request is shown where the crew member is.** P-D8 is decided but not built: `approvalResources.capability` (`useStore.ts:1003,1878`) is rendered only by the Bridge's queue (`CapabilityRequestPanel.tsx:47`) and the chat's inline card (`InlineCapabilityApproval.tsx:44`).
7. **Three panels have no shared lifecycle.** Personnel has no Escape at all (it stays mounted, `CrewPersonnelConsole.tsx:267`); its header controls are `span role="button"` (`:287-318`, F157) and its roster rows `div role="button"` (`:431-455`, F162). Metrics and the Locker close from window-level listeners (`BehavioralMetricsPanel.tsx:196-204`, `ShipsLockerPanel.tsx:242-247`); Metrics' Refresh and Close are `div onClick` (`:288-310`, F173); the Locker covers the band (`inset: 0`, `:268`) and its failed catalog read is "Catalog unavailable." with no Retry (`:301`, F172).
8. **Personnel does not fit narrow windows.** The stored rectangle is used unclamped (`useStore.ts:1214-1242`; default `{ x: 120, y: 80, w: 880, h: 660 }` at `:1212`), docked mode is 520 px wide at every width (`CrewPersonnelConsole.tsx:231`) and the roster pane 260 px (`:402`). Measured (report sections 3 and 8):
   - The floating default shows 270 px at 390 and 648 px at 768, and its three header controls lie at x 917 to 983, outside the viewport at both widths.
   - Docked sits 130 px off the left edge at 390, and its record pane is 259 px wide at every width (the Capabilities section 211 px).
   - Maximized covers every band item at every width, and its record pane is 96 px wide at 390.
   - A stored `{x: 5000, y: 5000}` leaves 0 by 0 px visible; `{x: -700, y: -300}` puts the header above the viewport.
   - Escape never closes Personnel (section 9).

   S1a's and S1b's specs record the overflow report-only (`ad1312s1a-crew.spec.ts:344-350`, `ad1312s1b-records.spec.ts:400-423`; F156). **Metrics at 390** is 270 px wide, and its Refresh and Close sit at x 429 to 495, outside the window and the viewport (report section 5).
9. **Fifteen native fields remain in `personnel/`, and 31 raw buttons in the files S4 scans** (27 in `personnel/`, 2 in `CapabilityPanel`, 2 in the Locker); the console also has 4 `role="button"` sites. Section 25, rows 30 and 31.
10. **Failed reads read as empty lists.** `SkillManagement.tsx:70-97` turns a failed skills or registry read into `[]` (F174, its half).

---

## 2. Solution

- **One pure module states each draft** (`crew/accessDraft.ts`): the draft's data, a fingerprint of the item per kind, the draft's status (open, stale, gone, foreign), every sentence the strip shows, the refusal table and the outcome sentences. Nothing in it touches the DOM or the network.
- **One hook hosts one draft** (`crew/AccessDraft.tsx`, `useAccessDraft`): the draft and its in-flight flag in one state object, cleared during render when the crew member changes or Personnel closes (S3's E-M3b-1 rule), focus moves before an unmount, identity-checked settles. Four hosts use it: the capability editor, the Service Record's vision row, Tool Certifications and the Health tab's slider.
- **The strip is S3's, promoted** to `ui/ConfirmStrip.tsx` (the third consumer, as S3 section 2 planned), with six optional props (S4-D2). Settings' two uses render the same DOM.
- **Writes are confirmed, never optimistic**: fresh read, one write, fresh read (for the cooldown, the room's own profile reload is the read after the write, S4-D8). The route, method, body and reason string of each write are unchanged.
- **Personnel, Metrics and the Locker use `useOverlayLifecycle`**; Personnel's box is a pure function of its stored rectangle, mode and window, applied at render and never written back.
- **The shared controls everywhere the guard can see.** The guard scans the converted files, with an empty allowlist.

Heavier designs rejected:

| Rejected | What it would add | Why S4 does not need it |
|---|---|---|
| One drafts panel per crew member, batching changes | A batch surface and partial-failure semantics | The routes are per item (P-D7). |
| A modal dialog per draft | `aria-modal`, a trap, an inert page | #1142 F6 owns modals; the record must stay readable beside the draft. |
| Compare-and-set on the routes | An ETag or version and a 412 | A backend change; S4 is UI only. F202. |
| Switching the UI to `POST /api/crew/{id}/tools` (permission `none`) so Off really blocks | A tool Off that blocks | That route emits no `CAPABILITY_ACCESS_RESOLVED` audit event (`crew.py:402-447`); changing which audit trail a Captain action produces is not S4's to decide. #2146 fixes the route. |
| One draft for the whole Service Record (vision and capabilities share a host) | One open draft per record | It threads the host through `CapabilityPanel`'s props, which 40 existing renders use without one (section 25, row 21). The two writes are independent, each confirmed by its own read. |
| Personnel as a host surface or band destination | The slot rule for three Bridge tools | The reason F181 was deferred; a separate slice. |

---

## 3. Decisions (each "decided by the Architect"; nothing in S4 needs the Captain)

| # | Decision | Rejected alternative (one line) |
|---|---|---|
| S4-D1 | **Draft host and anatomy.** Each press opens an inline draft under its row, built by the pure helpers of 4.2 and shown by `AccessDraftStrip` (4.3). The lines, in order: **Crew member** (callsign), **Item** (name and kind), **Now** (what the ship reports when the draft opens), **Change**, **Source**, **What the ship does** (W1 to W11 of 4.13, each stated from the route that runs, with its evidence in 4.13). **Changed from the first answer:** the vision sentence. The first answer said "Now: this crew member. After a restart: every crew member of type X." The live flip is per type as well (`crew_profile.py:831-836`), so W7 says "every crew member of that type, now and after a restart." | One drafts panel per crew member (a batch, against P-D7). A dialog (#1142 F6). |
| S4-D2 | **The strip is promoted** to `components/ui/ConfirmStrip.tsx` with the optional props `children`, `status`, `pending`, `confirmDisabled`, `focusCancelOnMount` and `cancelRef` (4.1). With none of them, as Settings uses it, it renders exactly S3's DOM. The `?raw` guard's path moves with it (P1). **Changed from the first answer:** `pending` marks **both** buttons busy, because a Discard during a write cannot undo it (S4-D3). | A separate access-draft component: two strips doing one job. |
| S4-D3 | **Lifecycle and focus.** The opener is a `Disclosure` (`aria-expanded`, `aria-controls` while open). Discard is focused when the strip mounts, except for the slider (S4-D8). Escape inside the strip calls `preventDefault`, so the surrounding lifecycle ignores it (`overlay.ts:128`); it then discards, unless a write is in flight. Discard and a finished Apply move focus to the opener **before** the strip unmounts, or to the host's region when there is no opener (a gone row) or when the caller says the opener is being removed (an applied revoke, 4.6). A refused or unanswered Apply keeps focus on Apply. While a write is in flight both buttons are `pending` (focusable, busy, inert), and Discard and Escape do nothing. Selecting another crew member, closing Personnel or switching its view ends the draft without asking: nothing was written, and one press redoes it. **Changed in review round 2:** a host that unmounts (a Personnel view switch, or the profile room leaving the Health tab, `AgentProfilePanel.tsx:888`) ends its draft too, and a write not yet sent when it unmounts is not sent (4.3). A write already sent still completes, and its outcome is shown the next time that crew member's record is shown in the same mounted host (4.3). **Changed in review round 1:** the host retains only its most recent completion; another completion replaces it. Per-member retention was not built: it needs a map keyed by crew member in each host for a case (a second write completing while the first member's record is away) that the next read already answers. | S3's ask-on-close strip: F23's rule is for Settings' multi-field draft. |
| S4-D4 | **Stale, identity, one at a time.** A draft records `{agentId, kind, itemId, rowKey, from}`, where `from` is the item's fingerprint (4.2). Its status is derived at render (`draftStatus`), never kept as a flag. **Foreign** (another crew member) or a closed Personnel: the hook clears the draft during render (the E-M3b-1 rule). **Stale:** "Now X; this draft was made from Y.", Apply `aria-disabled`. **Gone:** "No longer listed. Discard this draft." The strip then renders after the host's list, because its row has gone (4.3; **changed in review round 1**: the first contract rendered it only under its row, so a gone draft had no visible Discard; **changed in review round 2**: the moved strip takes focus only when focus fell to `body` with the strip it replaced, because in Tool Certifications a row can also leave through a second selection read, not only through Apply). Apply's fresh read updates the rows, so a change found there shows as stale and nothing is sent. While a draft is open, the host's other openers are `aria-disabled` with the title "Finish the open change first" and do nothing; the open draft's own opener discards it. **One at a time is per host**: the vision row and a capability row may each hold one, as independent writes each confirmed by its own read (section 2). | A second press replaces the draft (loses it silently). No re-read before the write (an approval can change the value meanwhile). |
| S4-D5 | **Writes are confirmed.** Fresh read, one write, fresh read, with no optimistic change. The write's route, method, body (key order included) and reason string are today's (4.4 to 4.8). **Refusals** that these routes raise before they write (400, 404, 422, 503; section 25, rows 9 to 13) give "Refused: …", "Refused as malformed." or "Unavailable: …", each ending "Nothing changed", with no re-read. **Any other status, or no answer,** gives a re-read, and the outcome says what it shows. **Changed from the first answer:** 403 and "Refused (HTTP n)" are no longer separate messages. No route here raises 403 (row 13), and a status outside the table may come after a partial write (for example a 500 from `set_override` after the live flip, `agents.py:1168-1177`), so it is re-read. Every settle checks the draft's identity by reference. | Optimistic with revert. A free-text reason (changes audit text; F203). |
| S4-D6 | **Pending capability requests in the Service Record** (P-D8). A "Pending Capability Requests" section above Capabilities filters `approvalResources.capability` rows by `agent_id === agentId`, adds feedback-only ids whose `outcome.request.agent_id` is this crew member (the pattern of `InlineCapabilityApproval.tsx:43`), renders `CapabilityRequestCard` for each, and needs no new lease (`main.tsx:15`, `approvalPolling.ts:36-80`). The status line uses the resource's own vocabulary, and a note says requests filed by the system or under another name are not listed (measurement 10.3: `nl_gap_triage.py:52`, `repair_dispatch.py:286`, `runtime.py:442,450`; F209). `onRetired` focuses the section's region. **This is the S4 decision most likely to be overruled.** What overruling costs is section 21. | Also in the profile's Service tab: the profile is inspect-only (P-D2). |
| S4-D7 | **Trust (F161, F175 caption, F177).** Health loses the Trust block and its sparkline. The Profile tab shows "Trust score (reported): 62%" under Rank with the caption "The ship sends a number whether or not trust was measured." No high/medium/low words and no colour band. The Service Record's row uses the same `trustText` (0 reads "0%"). "Not measured" waits for R6. | Remove trust entirely (hides a field the route sends). Move it to the Service tab (about access). |
| S4-D8 | **Cooldown (F163).** The native range becomes S3's `Range`, named "Proactive think interval". A change opens the draft without moving focus, so arrow keys keep adjusting. Escape on the slider discards, with `preventDefault`. Apply reads the profile fresh (`GET /api/agent/{id}/profile`, the URL the room's loader reads, validated by the exported `validProfile`), sends nothing if its `proactiveCooldown` differs from the draft's `from`, and otherwise sends exactly one PUT, then calls `onRefresh`. A changed `profileData.proactiveCooldown` makes the draft stale. **Changed in review round 2:** a different value found by Apply's fresh read also makes the draft stale at once (Apply `aria-disabled`), without waiting for the room's reload, and also when that reload fails (4.8). **Changed in review round 1:** the first contract sent the PUT with no fresh read, against S4-D5. The read is the tab's own, so the tab's props do not change and its one production caller (`AgentProfilePanel.tsx:888`) is untouched. The PUT body stays an absolute value, and W8 still says it replaces a Counselor override; between the read and the write the value can still change (F202). | Debounce the existing write: still no draft. A pre-read through a changed `onRefresh` contract: a shared prop changed for one caller. |
| S4-D9 | **Which writes get drafts.** **Drafts:** capability tool, skill and mesh rows; vision; cooldown; tool-certification grant or restriction and revoke (the draft replaces the second press). **Unchanged writes:** `SkillManagement` (its two-press confirms stay; S4 moves its reads onto `ResourceStatus` and its select onto `Select`), `RolePicker` apply-role (F204), StandingOrders' directives (AD-900/901), SkillLibrary's catalog edits, and **the room's ambient-vision button** (`AgentProfilePanel.tsx:244-268`, which already writes then re-reads; F208). **Changed from the first answer:** that answer missed the room's vision button, and F171 and the StandingOrders half of F174 stay open. StandingOrders' reads share one component with the directive queue (F171's own text), so the fix needs a prop through the Service Record's tiers read. | Everything behind drafts now (the room button's host is a 1000-line panel with its own tested reconcile path). |
| S4-D10 | **Shared controls and one lifecycle.** Personnel's header controls become `IconButton` (F157). Roster rows become `Button` with `aria-current` (F162). The view switcher becomes `Button` with `aria-pressed` (S3-D3's pattern; F158 stays with AD-1202's Tabs). Personnel, Metrics and the Locker get `useOverlayLifecycle`, and the window listeners go. Fallback focus is `navFocusTarget('crew')` for Personnel and `navFocusTarget(null)` for Metrics and the Locker. Metrics' `div`s become `IconButton` (F173). The Locker's catalog moves onto `ResourceStatus` with a caller-owned Retry region (F172; F187 avoided locally). The Locker's box starts at `TOP_BAND_BOTTOM` (measured: it covers every band item at every width, report section 8). Metrics' box is unchanged, but its header wraps (`flexWrap: 'wrap'`), so Refresh and Close stay inside its 270 px window at 390 (measured: outside it today, report section 5). | Host surfaces (the F181 reason). A Tabs primitive here. Narrowing Metrics' 60 px inset: the wrap is enough to bring the controls back into reach. |
| S4-D11 | **Personnel's box (F156).** `personnelRect(stored, mode, innerWidth, innerHeight)` (4.9) is applied at render and never written back, and adds no key. **Below 768 px (S3-D5's threshold)** every mode fills the window under the band. **From 768 px** the floating box is clamped into the window below the band, docked keeps 520 px at the right edge, and maximized keeps its 16 px inset below the band. The master and detail panes stack when the box is narrower than `PERSONNEL_PANES_STACK_BELOW` = **640**. **Where the numbers come from** (report sections 3 and 4):
   - Side by side, the record pane is the box width minus the roster's 260 px and the box's side borders: minus 262 px floating and maximized (two 1 px borders, `CrewPersonnelConsole.tsx:217,245`: 880 gives 618, 736 gives 474, 1408 gives 1146) and minus 261 px docked (left border only, `:232`: 520 gives 259). The Capabilities section is the pane minus 48 px (570, 426, 211, 1098).
   - At 640 the floating section is 330 px (640 − 262 − 48), enough for S3's widest field (320 px). Docked (520) therefore stacks, and its section grows from 211 px to 487 px (520 − 1 − 2 × 16, derived). Maximized at 768 (736) does not stack.
   - Stacked, the roster pane's `maxHeight` is `max(160, round(0.4 × height))`: at 390 a cap of 322 px of the 804 px box (12 roster rows of the measured 26 px; a shorter roster takes less). The header (41 px) and the view-tab bar were measured in the old layout (the bar is 35 px at 519 px wide and 47 px at 356 px, report section 3.1); if they keep those heights, at least 804 − 322 − 41 − 47 = 394 px remain for the record pane (406 px with a 35 px bar), less the box's top and bottom borders (2 px floating and maximized, 0 docked). The old layout's 560 px or more below any Capabilities row (all nine cells, report section 4) does not measure the stacked layout; E1 does (X5).
   - The stacked record padding is 16 px (S3-D5's stacked value), giving derived content widths at 390 of 356 px with two side borders (floating, maximized) and 357 px with one (docked).

   Clamping fixes the measured cases. At 768 the floating default becomes 768 px wide at x 0, with its header controls in view. `{5000, 5000}` and `{-700, -300}` land inside the window below the band. Maximized no longer covers the band. | Write a clamped rectangle back (rewrites the Captain's layout). |
| S4-D12 | **The remaining native fields and buttons.** The 15 native fields in `personnel/` (section 25, row 30) move onto `Input`, `Select` or `Textarea`, each named. The 31 raw buttons in the scanned files (row 31) become `Button`, `IconButton` or `Disclosure`. The guard scans 13 more files with the allowlist still empty. `ClinicalPanel`'s one native field (`ClinicalPanel.tsx:725`, row 67) goes to F205. | Only the files S4 already edits: the guard would scan a half-converted Personnel. |
| S4-D13 | **A shared `Textarea`** (`components/ui/Textarea.tsx`, S3-D1's shape) for the two textareas (`SkillLibrary.tsx:366`, `StandingOrders.tsx:236`). **New:** the first answer said "a textarea with a Field-named control". The guard flags any raw `<textarea>` (`convertedAreas.guard.test.ts:76,122`), and its allowlist may hold only Bridge files (`:262`), so a raw one would fail it. | Allowlist entries: `:261-262` forbid them outside the Bridge files. |
| S4-D14 | **A tool row is a record.** Each record has its own row and opener, keyed by its `grant_id` (or `id#n` without one), so two records of one tool no longer collide (`rowIdentities`, 4.2). An opener proposes the opposite of its record. The draft's Now lists every record of that tool, in the order the route lists them. The UI never infers the effective permission, because the route does not report it (R1, F164) and the order the ship applies records after a restart is not guaranteed (F207). **New.** | One row per tool with an inferred state: it would assume an order the store does not guarantee (`permissions.py:88-93`). |
| S4-D15 | **Reads that fail say so (F170, F172, F174 half).** The editor's read moves onto `ResourceState` with a validator of every member it renders. So do the Locker's catalog read and `SkillManagement`'s two reads. The statuses use the labels "Capabilities", "Locker catalog", "Skill records" and "Skill catalog". "Skill records" rather than "Developmental skills", because S1b's spec asserts that "Developmental skills" is absent from a failed record pane (`ad1312s1b-records.spec.ts:442`). | Leave them: a failure keeps reading as "No skills". |

---

## 4. Contracts

The quoted lines are the mutation anchors of section 14. **Write them exactly as given.** A build that must depart from one records it in section 28, and the row's anchor is re-derived from the built line.

### 4.1 `components/ui/ConfirmStrip.tsx` (moved; S4-D2)

`git mv ui/src/components/settings/SettingsConfirmStrip.tsx ui/src/components/ui/ConfirmStrip.tsx`, then:

```tsx
import { useLayoutEffect, useRef } from 'react';

import { Button } from './Button';

export interface ConfirmStripProps {
  testId: string; message: string; cancelLabel: string; confirmLabel: string;
  onCancel: () => void; onConfirm: () => void;
  /** AD-1312 S4: details between the message and the buttons. */
  children?: React.ReactNode;
  /** AD-1312 S4: undefined renders no status region; null renders an empty one, so a later outcome is announced. */
  status?: string | null;
  /** AD-1312 S4: a confirm in flight. Both buttons stay focusable, are announced busy and do nothing. */
  pending?: boolean;
  /** AD-1312 S4: Confirm cannot run (a stale draft). It stays focusable and is never natively disabled. */
  confirmDisabled?: boolean;
  /** AD-1312 S4: default true. False leaves focus where it is (a slider that opened the strip). */
  focusCancelOnMount?: boolean;
  cancelRef?: React.RefObject<HTMLButtonElement | null>;
}
```

`STRIP_STYLE` and `STRIP_BUTTON` are kept byte for byte. The component:

```tsx
/* AD-1312 S3 (S3-D8, S3-D12), promoted by S4 (S4-D2): an inline confirmation, not a modal. Cancel takes focus when it
 * appears unless the caller says otherwise; Escape inside it is Cancel, never while pending. The caller moves focus before it unmounts. */
export function ConfirmStrip({
  testId, message, cancelLabel, confirmLabel, onCancel, onConfirm, children, status, pending = false,
  confirmDisabled = false, focusCancelOnMount = true, cancelRef,
}: ConfirmStripProps): React.JSX.Element {
  const ownCancelRef = useRef<HTMLButtonElement>(null);
  const cancel = cancelRef ?? ownCancelRef;
  useLayoutEffect(() => { if (focusCancelOnMount) cancel.current?.focus(); }, []);
  const onKeyDown = (event: React.KeyboardEvent<HTMLDivElement>): void => {
    if (event.key !== 'Escape') return;
    event.preventDefault();
    if (!pending) onCancel();
  };
  const confirm = (): void => { if (!confirmDisabled) onConfirm(); };
  return (
    <div role="group" aria-label={message} data-testid={testId} onKeyDown={onKeyDown} style={STRIP_STYLE}>
      <span>{message}</span>
      {children}
      {status !== undefined && <span role="status">{status ?? ''}</span>}
      <Button ref={cancel} data-testid={`${testId}-cancel`} pending={pending} onClick={onCancel} style={STRIP_BUTTON}>{cancelLabel}</Button>
      <Button data-testid={`${testId}-confirm`} pending={pending} aria-disabled={confirmDisabled || undefined} onClick={confirm} style={STRIP_BUTTON}>{confirmLabel}</Button>
    </div>
  );
}
```

`SettingsPanel.tsx:17` and `SettingsSidebar.tsx:11` import `{ ConfirmStrip } from '../ui/ConfirmStrip'` and rename the JSX tag. They pass none of the new props. With `pending` false the Buttons render no extra attribute (`Button.tsx:70`), and `aria-disabled={undefined}` renders nothing, so Settings' DOM is unchanged. Settings' existing tests are the proof (section 18 item 2).

### 4.2 `components/crew/accessDraft.ts` (new, pure; S4-D1, S4-D4, S4-D5, S4-D14)

```ts
/* AD-1312 S4 (S4-D1, S4-D4, S4-D5, S4-D14): the one-change access draft as data and words. No DOM, store or network. */
import { provenanceWord } from './crewTruth';

export type SwitchKind = 'tool' | 'skill' | 'capability' | 'vision';

interface DraftBase {
  readonly agentId: string;
  readonly callsign: string;
  readonly itemId: string;
  readonly itemName: string;
  readonly rowKey: string;
  readonly from: string;
  readonly fromText: string;
  readonly sourceText: string;
}

export type AccessDraft =
  | (DraftBase & { readonly kind: SwitchKind; readonly enabled: boolean; readonly agentType?: string })
  | (DraftBase & { readonly kind: 'cooldown'; readonly seconds: number })
  | (DraftBase & { readonly kind: 'certify'; readonly permission: string; readonly isRestriction: boolean; readonly reason: string })
  | (DraftBase & { readonly kind: 'revoke'; readonly toolId: string });

export interface ToolRow { readonly id: string; readonly granted: boolean; readonly source: string; readonly permission?: string; readonly grant_id?: string }
export interface SwitchRow { readonly id: string; readonly granted?: boolean; readonly source?: string }
export interface CertRow { readonly grant_id: string; readonly tool_id: string; readonly permission: string; readonly is_restriction: boolean }

export type DraftStatus = 'open' | 'stale' | 'gone' | 'foreign';

export function draftStatus(draft: AccessDraft, agentId: string, current: string | null): DraftStatus {
  if (draft.agentId !== agentId) return 'foreign';
  if (current === null) return 'gone';
  return current === draft.from ? 'open' : 'stale';
}

export function toolFingerprint(rows: readonly ToolRow[], toolId: string): string | null {
  const records = rows.filter(row => row.id === toolId);
  if (records.length === 0) return null;
  return records.map(row => `${row.grant_id ?? ''}:${row.source}:${row.permission ?? ''}:${String(row.granted)}`).join('|');
}

export function switchFingerprint(row: SwitchRow | undefined): string | null {
  return row === undefined ? null : `${String(row.granted ?? true)}:${row.source ?? ''}`;
}

export function certFingerprint(certs: readonly CertRow[], toolId: string): string {
  return certs.filter(cert => cert.tool_id === toolId)
    .map(cert => `${cert.grant_id}:${cert.permission}:${String(cert.is_restriction)}`).join('|');
}

export function revokeFingerprint(certs: readonly CertRow[], grantId: string): string | null {
  const cert = certs.find(row => row.grant_id === grantId);
  return cert === undefined ? null : `${cert.grant_id}:${cert.permission}:${String(cert.is_restriction)}`;
}

export interface RowIdentity { readonly key: string; readonly occurrence: number }

export function rowIdentities(rows: readonly { id: string; grant_id?: string }[]): RowIdentity[] {
  const seen = new Map<string, number>();
  return rows.map(row => {
    const occurrence = (seen.get(row.id) ?? 0) + 1;
    seen.set(row.id, occurrence);
    const key = typeof row.grant_id === 'string' && row.grant_id !== '' ? row.grant_id : `${row.id}#${occurrence}`;
    return { key, occurrence };
  });
}

export function toggleTestId(prefix: string, id: string, occurrence: number): string {
  return occurrence === 1 ? `${prefix}-${id}` : `${prefix}-${id}-${occurrence}`;
}

export function formatSeconds(seconds: number): string {
  const whole = Math.round(seconds);
  const minutes = Math.floor(whole / 60);
  const rest = whole % 60;
  if (minutes === 0) return `${rest} s`;
  return rest === 0 ? `${minutes} min` : `${minutes} min ${rest} s`;
}
```

**"Now" texts** (exported): `toolNowText(rows, toolId)`: each record of the tool, in the listed order, as `provenanceWord(source, 'tool')` followed by `` ` · ${permission}` `` when `permission` is a non-empty string, joined by `'; '`; no record gives `GONE_TEXT`. `skillNowText(row)`: `` `${row.granted === true ? 'On' : 'Off'} (${provenanceWord(row.source, 'skill')})` ``. `meshNowText(row)`: `row.granted === false ? 'Disabled for this crew member' : provenanceWord(row.source, 'mesh')`. `visionNowText(value)`: `value ? 'Granted' : 'Off'`. `certNowText(certs, toolId)`: each record of the tool as `` `${permission}${is_restriction ? ' (restriction)' : ''}` `` joined by `'; '`, or `'No records on file'`.

**Words** (exported constants, exact strings in 4.13): `EXPLICIT_ONLY`, `SOURCE_NOT_REPORTED` (`'Source not reported'`), `GONE_TEXT`, `PRE_READ_FAILED`, `REREAD_FAILED`, `FINISH_FIRST`, and W1 to W11. Then:

```ts
const KIND_WORDS: Record<AccessDraft['kind'], string> = {
  tool: 'tool', skill: 'cognitive skill', capability: 'mesh capability', vision: 'camera and screen access',
  cooldown: 'how often this crew member reviews activity independently', certify: 'tool certification', revoke: 'tool certification',
};

export interface DraftLine { readonly label: string; readonly text: string }

export function draftMessage(draft: AccessDraft): string {
  switch (draft.kind) {
    case 'cooldown': return `Change the think interval for ${draft.callsign}?`;
    case 'revoke': return `Revoke a ${draft.toolId} record for ${draft.callsign}?`;
    default: return `Change ${draft.itemName} for ${draft.callsign}?`;
  }
}

export function changeText(draft: AccessDraft): string {
  switch (draft.kind) {
    case 'tool': return draft.enabled ? 'A grant at read' : 'A restriction at read';
    case 'skill': return draft.enabled ? 'A grant' : 'A restriction';
    case 'capability': return draft.enabled ? 'Enabled for this crew member' : 'Disabled for this crew member';
    case 'vision': return draft.enabled ? 'Granted' : 'Off';
    case 'cooldown': return formatSeconds(draft.seconds);
    case 'certify': return draft.isRestriction ? 'A restriction at none' : `A grant at ${draft.permission}`;
    case 'revoke': return 'Revoked';
  }
}

export function shipDoes(draft: AccessDraft): string {
  switch (draft.kind) {
    case 'tool': return draft.enabled ? W2_TOOL_GRANT : W1_TOOL_RESTRICT;
    case 'skill': return draft.enabled ? W4_SKILL_GRANT : W3_SKILL_RESTRICT;
    case 'capability': return draft.enabled ? W6_MESH_ENABLE : W5_MESH_DISABLE;
    case 'vision': return draft.agentType ? `Sets ambient vision for crew type ${draft.agentType}: every crew member of that type, now and after a restart.` : W7B_VISION_UNTYPED;
    case 'cooldown': return W8_COOLDOWN;
    case 'certify': return draft.isRestriction ? W10_CERT_RESTRICT : `Adds a grant at ${draft.permission}. It raises a lower permission to ${draft.permission}. Records already on file stay, and the ship applies them in the order it holds them.`;
    case 'revoke': return W11_REVOKE;
  }
}

export function draftLines(draft: AccessDraft): DraftLine[] {
  return [
    { label: 'Crew member', text: draft.callsign },
    { label: 'Item', text: `${draft.itemName} (${KIND_WORDS[draft.kind]})` },
    { label: 'Now', text: draft.fromText },
    { label: 'Change', text: changeText(draft) },
    { label: 'Source', text: draft.sourceText },
    { label: 'What the ship does', text: shipDoes(draft) },
  ];
}

export function staleText(nowText: string, fromText: string): string {
  return `Now ${nowText}; this draft was made from ${fromText}.`;
}
```

**Answers and outcomes:**

```ts
export interface WriteAnswer { readonly status: number; readonly detail: string | null; readonly body: unknown }

export const isSuccess = (answer: WriteAnswer): boolean => answer.status >= 200 && answer.status < 300;

export async function readAnswer(response: Response): Promise<WriteAnswer> {
  let body: unknown = null;
  try { body = await response.json(); } catch { body = null; }
  const raw = body !== null && typeof body === 'object' ? (body as { detail?: unknown }).detail : undefined;
  const detail = typeof raw === 'string' ? raw : null;
  return { status: response.status, detail, body };
}

export function refusalMessage(answer: WriteAnswer): string | null {
  const why = answer.detail ?? 'no reason given';
  switch (answer.status) {
    case 400:
    case 404: return `Refused: ${why}. Nothing changed.`;
    case 422: return 'Refused as malformed. Nothing changed.';
    case 503: return `Unavailable: ${why}. Nothing changed; Apply can be tried again.`;
    default: return null;
  }
}

export type Confirmation = 'applied' | 'unchanged' | 'inert';
export type Via = 'answer' | 'network' | number;

export function confirmTool(before: readonly ToolRow[], after: readonly ToolRow[], toolId: string, enabled: boolean): Confirmation {
  const known = new Set(rowIdentities(before).map(identity => identity.key));
  const keys = rowIdentities(after);
  const fresh = after.filter((row, index) => row.id === toolId && !known.has(keys[index].key));
  return fresh.some(row => row.granted === enabled && row.permission === 'read') ? 'applied' : 'unchanged';
}

export function confirmSwitch(kind: 'skill' | 'capability', after: SwitchRow | undefined, enabled: boolean): Confirmation {
  if (after === undefined) return 'unchanged';
  if ((after.granted ?? true) === enabled) return 'applied';
  return kind === 'skill' && enabled ? 'inert' : 'unchanged';
}

export function confirmCertify(before: readonly CertRow[], after: readonly CertRow[], draft: Extract<AccessDraft, { kind: 'certify' }>): Confirmation {
  const known = new Set(before.map(cert => cert.grant_id));
  const permission = draft.isRestriction ? 'none' : draft.permission;
  return after.some(cert => !known.has(cert.grant_id) && cert.tool_id === draft.itemId
    && cert.permission === permission && cert.is_restriction === draft.isRestriction) ? 'applied' : 'unchanged';
}

export function confirmRevoke(after: readonly CertRow[], grantId: string): Confirmation {
  return after.some(cert => cert.grant_id === grantId) ? 'unchanged' : 'applied';
}

export function outcomeText(draft: AccessDraft, confirmation: Confirmation, via: Via, nowAfter: string): string {
  if (via === 'network') return confirmation === 'applied' ? 'No answer, but a fresh read shows the change applied.' : 'No answer, and a fresh read shows no change.';
  if (typeof via === 'number') return `The ship answered HTTP ${via}, and a fresh read shows ${confirmation === 'applied' ? 'the change applied' : 'no change'}.`;
  if (confirmation === 'inert') return 'Applied, but the ship still reports this skill as restricted.';
  if (confirmation === 'unchanged') return 'Sent, but a fresh read shows no change.';
  if (draft.kind === 'tool') return draft.enabled ? 'Applied. The ship lists a new grant at read.' : 'Applied. The ship lists a new restriction at read.';
  return `Applied. The ship now reports: ${nowAfter}.`;
}
```

`toolNowText` filters with `rows.filter(record => record.id === toolId)` and `confirmTool` with `after.filter((row, index) => …)`, so the anchors of rows P3 and P9 each occur once.

`'inert'` (T7) is reached only by a skill grant answered 2xx whose re-read lists the skill and still reports it restricted: `confirmSwitch` gives `'unchanged'` for an absent row, and `outcomeText` tests `via` first, so an unanswered or non-2xx grant gets T9 or T10 whatever the confirmation (**changed in review round 1**).

### 4.3 `components/crew/AccessDraft.tsx` (new; S4-D3, S4-D4)

```tsx
export interface AccessState { readonly draft: AccessDraft; readonly applying: boolean; readonly message: string | null }

export interface AccessHost {
  readonly access: AccessState | null;
  readonly outcome: string | null;
  readonly stripId: string;
  readonly regionRef: React.RefObject<HTMLElement | null>;
  readonly discardRef: React.RefObject<HTMLButtonElement | null>;
  open(draft: AccessDraft): void;
  toggle(draft: AccessDraft): void;
  discard(): void;
  begin(draft: AccessDraft): boolean;
  isCurrent(draft: AccessDraft): boolean;
  settle(draft: AccessDraft, message: string | null): void;
  finish(draft: AccessDraft, text: string, stripTestId: string, focusRegion?: boolean): void;
}

export function useAccessDraft(agentId: string, active: boolean): AccessHost {
  const [access, setAccess] = useState<AccessState | null>(null);
  const [outcome, setOutcome] = useState<{ agentId: string; text: string } | null>(null);
  const current = useRef<AccessState | null>(null);
  const regionRef = useRef<HTMLElement>(null);
  const discardRef = useRef<HTMLButtonElement>(null);
  const stripId = useId();
  // AD-1312 S4 (S4-D4, the E-M3b-1 rule): a draft for another crew member, or in a closed Personnel, ends during render.
  if (access !== null && (!active || access.draft.agentId !== agentId)) setAccess(null);
  useLayoutEffect(() => { current.current = access; });
  // AD-1312 S4 (review round 2): an unmounted host ends its draft, so no continuation after the unmount writes or moves focus.
  useLayoutEffect(() => () => { current.current = null; }, []);

  const focusOpener = (rowKey: string): void => {
    const openers = regionRef.current?.querySelectorAll<HTMLElement>('[data-access-opener]') ?? [];
    const opener = Array.from(openers).find(element => element.dataset.accessOpener === rowKey);
    (opener ?? regionRef.current)?.focus();
  };
  const open = (draft: AccessDraft): void => {
    const live = current.current;
    if (live !== null && (live.applying || live.draft.rowKey !== draft.rowKey)) return;
    setAccess({ draft, applying: false, message: null });
  };
  const discard = (): void => {
    const live = current.current;
    if (live === null || live.applying) return;
    focusOpener(live.draft.rowKey);
    setAccess(null);
  };
  const toggle = (draft: AccessDraft): void => {
    const live = current.current;
    if (live !== null && live.draft.rowKey !== draft.rowKey) return;
    if (live !== null) { discard(); return; }
    setAccess({ draft, applying: false, message: null });
  };
  const begin = (draft: AccessDraft): boolean => {
    const live = current.current;
    if (live === null || live.draft !== draft || live.applying) return false;
    current.current = { ...live, applying: true, message: null };
    setAccess(current.current);
    return true;
  };
  const isCurrent = (draft: AccessDraft): boolean => current.current?.draft === draft;
  const settle = (draft: AccessDraft, message: string | null): void => {
    setAccess(live => (live !== null && live.draft === draft ? { ...live, applying: false, message } : live));
  };
  const finish = (draft: AccessDraft, text: string, stripTestId: string, focusRegion = false): void => {
    setOutcome({ agentId: draft.agentId, text });
    if (current.current?.draft !== draft) return;
    const focused = document.activeElement;
    const inStrip = focused instanceof Element && focused.closest(`[data-testid="${stripTestId}"]`) !== null;
    if (focused === null || focused === document.body || inStrip) {
      if (focusRegion) regionRef.current?.focus(); else focusOpener(draft.rowKey);
    }
    setAccess(live => (live !== null && live.draft === draft ? null : live));
  };
  return {
    access, stripId, regionRef, discardRef, open, toggle, discard, begin, isCurrent, settle, finish,
    outcome: outcome !== null && outcome.agentId === agentId ? outcome.text : null,
  };
}
```

**Unmount (review round 2).** The second layout effect has an empty dependency array (`[]`), so its cleanup runs only when the host unmounts, and it sets `current` to null; `begin`, `isCurrent` and `finish` then find no draft, so a continuation that resumes after the unmount sends no write, moves no focus and resets no form. StrictMode's simulated unmount at mount (React 19, `ui/package.json:27`) runs that cleanup and then both setups again, so the first effect points `current` at the committed state as before. A write already sent completes; its `finish` records the outcome in a component React has unmounted, which React ignores, and returns before any focus move. The cooldown's fresh read takes no `AbortSignal`: the invalidation, not an abort, is what stops its write.

`AccessDraftStrip({ host, access, testId, status, nowText, onApply, focusDiscardOnMount = true, relocated = false })` renders `<div id={host.stripId}>` around a `ConfirmStrip`. The strip takes `message={draftMessage(draft)}`, `cancelLabel="Discard"`, `confirmLabel="Apply"`, `onCancel={host.discard}`, `onConfirm={onApply}`, `status={access.message}`, `pending={access.applying}`, `confirmDisabled={status !== 'open'}`, `focusCancelOnMount={focusDiscardOnMount && !relocated}` and `cancelRef={host.discardRef}`. A `relocated` strip (rendered after its host's list, below) runs its own mount effect instead, which focuses Discard only when focus is on `body`:
  `  useLayoutEffect(() => { if (relocated && (document.activeElement === null || document.activeElement === document.body)) host.discardRef.current?.focus(); }, []);` Its children are a `<dl>` with `flexBasis: '100%'`, holding `draftLines(draft)` as `dt`/`dd` pairs. After it comes `{status === 'stale' && <span data-testid={`${testId}-stale`}>{staleText(nowText, draft.fromText)}</span>}` or `{status === 'gone' && <span data-testid={`${testId}-gone`}>{GONE_TEXT}</span>}`. The outcome line is the host's: `{host.outcome !== null && <div role="status" data-testid={`${testId}-outcome`}>{host.outcome}</div>}`, rendered in the host's region whether or not a draft is open. **`AccessDraft.tsx` holds no control of its own** (it renders `ConfirmStrip`), so the guard lists it as control-free (P1).

**Review round 1 additions to 4.3:**
- **Committed renders.** The render-phase `setAccess(null)` makes React discard that render and render again; the discarded render's local `access` is never committed. A harness therefore records `host.access` in a layout effect, once per committed render (6.3).
- **One outcome slot.** The host retains only its most recent completion; another completion replaces it (S4-D3).
- **Regions are `<section>`s.** Every host's `regionRef` is attached to a `<section>` (4.4, 4.5, 4.6, 4.8): a `RefObject<HTMLElement | null>` fits a `section`'s ref, and not a `div`'s, which needs `HTMLDivElement`.
- **Where the strip renders (D-R4; changed in review round 2).** A host renders `AccessDraftStrip` under the row whose key equals the draft's `rowKey`. When no rendered row has that key, the host renders the same strip once after its list, inside its region, with the same test id and `relocated`. The move remounts the strip. Its mount effect runs after the commit that removed the old strip: when focus was in the old strip it has fallen to `body`, and the effect focuses the new Discard; when focus is anywhere else, it stays there (4.12 row 4). Discard there finds no opener and focuses the region. **What can remove a row while its draft is open** (section 25, rows 77 to 79): in the editor, its own Apply (`showRows`), because its read effect reruns on a crew change, which clears the draft, on Retry, which renders only when the read is not ready, when no rows render, and on a new `_fetch`, which is a module function unless a test passes `deps` (`CapabilityPanel.tsx:234,242-256`); in Tool Certifications, its own Apply (`showCerts`) and the selection read (`refreshCertifications`, `ToolCertifications.tsx:135-168`): selecting a member, another, and the first again before the first read answers leaves two reads for one member, and the earlier answer can replace the list under a draft opened from the later one (4.6). Neither file polls (row 79). The round-1 premise ("rows leave a list only through that host's own Apply") was false for Tool Certifications. The vision region and the cooldown block stay rendered while their draft is open (4.5, 4.8), so their strips do not move.
- **`focusRegion`.** A caller that knows its opener is being removed passes `focusRegion = true` to `finish`, which then focuses the region instead of looking for the opener in the DOM that is about to change (4.6's revoke).

**Strip test ids per host:** `cap-draft` (capability editor), `sr-vision-draft`, `tool-cert-draft`, `cooldown-draft`; Discard and Apply are `<id>-cancel` and `<id>-confirm`.

### 4.4 Capability editor: `profile/CapabilityPanel.tsx` (S4-D1, S4-D4, S4-D5, S4-D14, S4-D15)

- `AgentCapability` gains `grant_id?: string`. `CapabilityPanelProps` gains `callsign?: string` (default `agentId`) and `active?: boolean` (default `true`). `deps.setCapability`'s type becomes `(agentId, kind, id, enabled) => Promise<WriteAnswer>`.
- `setCapability` keeps its `fetch` call byte for byte (URL `/api/agent/${agentId}/capabilities/set`, method, header, and the body keys in the order `kind, id, enabled, reason`), including this unchanged line, and returns `readAnswer(resp)`:
  `      reason: enabled ? 'Captain enabled capability' : 'Captain disabled capability',`
- `readCapabilities` validates with `isCapabilitiesBody`: `tools` and `skills` are arrays of objects with string `id` and `name`, boolean `granted`, string `source`, and string-or-absent `permission`, `origin`, `grant_id` and `description`; `mesh_intents` is an array of objects with string `id`, `name`, `tier` and `origin`, boolean `requires_consensus` and `reachable`, boolean-or-absent `served` and `granted`, and string-or-absent `source`, `description` and `usage_hint`. A missing array is still `[]`. The inspect fixture (`CapabilityPanel.inspect.ad1312s1a.test.tsx:25-43`) passes it.
- The editor's default fetcher is `readCapabilities` (it was `fetchCapabilities`). Its read is `ResourceState<CapabilitiesResponse>` with identity `agentId` and an `attempt` counter, as `CapabilityInspect` does (`:430-451`). It is shown by `ResourceStatus label="Capabilities"` inside `<section ref={host.regionRef} tabIndex={-1} data-hxi-focus="" aria-label="Capabilities editor">`, whose Retry is `() => { host.regionRef.current?.focus(); setAttempt(n => n + 1); }`. "Loading capabilities…" and "Capabilities unavailable." are removed.
- Rows write through one identity-checked setter:
  `  const showRows = (identity: string, data: CapabilitiesResponse): void => setRead(previous => (previous.identity === identity ? readyRead(identity, data) : previous));`
  `readyRead` is the object `CapabilityInspect` builds at `:441-444`, extracted as one local function and used by both.
- **Rows.** `const toolIds = rowIdentities(tools)` and `const skillIds = rowIdentities(skills)`. Each tool row renders in a `Fragment` keyed by the row's key:
  `        tools.map((c, index) => <Fragment key={toolIds[index].key}>{toolRow(c, toolIds[index])}</Fragment>)`
  and the same for skills with `skillIds`. A row holds a state span, an opener, the name, the origin and the source:
  - state span: `data-testid={toggleTestId(`cap-state-${kind}`, c.id, identity.occurrence)}`, text `On`/`Off`;
  - opener: `<Disclosure data-testid={toggleTestId(`cap-toggle-${kind}`, c.id, identity.occurrence)} data-access-opener={rowKey} expanded={isOpen} controls={host.stripId} aria-label={`${verb} ${c.name}`} aria-disabled={blocked ? true : undefined} title={blocked ? FINISH_FIRST : undefined} onToggle={() => openSwitch(kind, c, rowKey)}>{verb}</Disclosure>`, where `rowKey = `${kind}:${identity.key}``, `verb = c.granted ? 'Restrict…' : 'Grant…'`, `isOpen = host.access?.draft.rowKey === rowKey` and `blocked = host.access !== null && !isOpen`;
  - source span: `toggleTestId(`cap-source-${kind}`, …)`, text `kind === 'tool' ? toolProvenance(c) : provenanceWord(c.source, 'skill')` (the S1a words; `sourceLabel` is removed).
  The open row is followed by `<AccessDraftStrip testId="cap-draft" …/>`. When the draft's `rowKey` matches no rendered tool, skill or mesh row, the strip renders once after the mesh list instead, inside the region, with `relocated` (4.3).
- Mesh rows: one per id, `rowKey = `mesh:${mi.id}``. The opener keeps `data-testid={`mesh-toggle-${mi.id}`}`, the verb is `granted ? 'Disable…' : 'Enable…'`, and the state span is `mesh-state-${mi.id}` (`Enabled`/`Disabled`). SERVES rows keep no opener.
- The inspect view's tool and skill lists key by `rowIdentities` too:
  `        tools.map((c, index) => <CapabilityInspectRow key={inspectToolIds[index].key} cap={c} kind="tool" />)`
- **Opening.** `openSwitch` calls `host.toggle` with a draft whose `from` is `toolFingerprint(tools, id)` (tools) or `switchFingerprint(row)` (skills and mesh). Its `fromText` is the matching Now text, its `sourceText` is `EXPLICIT_ONLY` (tools), `provenanceWord(source, 'skill')` or `meshNowText(row)`, and its `enabled` is `!c.granted` (mesh: `!(mi.granted ?? true)`).
- **Status at render:** `const status = draft === null || data === null ? 'open' : draftStatus(draft, agentId, fingerprintIn(draft, data));`, where `fingerprintIn` dispatches on the draft's kind as above, and `nowIn` gives the Now text.
- **Apply:**

```ts
  const apply = async (draft: SwitchDraft): Promise<void> => {
    if (!host.begin(draft)) return;
    let before: CapabilitiesResponse;
    try {
      before = await _fetch(draft.agentId);
    } catch {
      host.settle(draft, PRE_READ_FAILED);
      return;
    }
    showRows(draft.agentId, before);
    if (!host.isCurrent(draft)) return;
    if (fingerprintIn(draft, before) !== draft.from) {
      host.settle(draft, null);
      host.discardRef.current?.focus();
      return;
    }
    let answer: WriteAnswer | null = null;
    try {
      answer = await _set(draft.agentId, routeKind(draft), draft.itemId, draft.enabled);
    } catch {
      answer = null;
    }
    const refusal = answer === null ? null : refusalMessage(answer);
    if (refusal !== null) {
      host.settle(draft, refusal);
      return;
    }
    const via: Via = answer === null ? 'network' : isSuccess(answer) ? 'answer' : answer.status;
    let after: CapabilitiesResponse;
    try {
      after = await _fetch(draft.agentId);
    } catch {
      host.finish(draft, REREAD_FAILED, 'cap-draft');
      return;
    }
    showRows(draft.agentId, after);
    const text = outcomeText(draft, confirmIn(draft, before, after), via, nowIn(draft, after));
    if (via !== 'answer' && confirmIn(draft, before, after) !== 'applied') host.settle(draft, text);
    else host.finish(draft, text, 'cap-draft');
  };
```

The identity check comes before the stale branch (**changed in review round 1**), so a late fresh read for a replaced draft moves no focus and sets no message. `routeKind` maps `capability` to `'capability'` and keeps `tool` and `skill`. `confirmIn` dispatches to `confirmTool(before.tools, after.tools, id, enabled)`, or to `confirmSwitch('skill' | 'capability', row in after, enabled)`. The header comment `:9-12` ("Toggling is optimistic with revert-on-failure") is rewritten to say what S4 does.

### 4.5 Service Record: `personnel/ServiceRecord.tsx` (S4-D1, S4-D6, S4-D7)

- `Props` gains `active?: boolean` (default `true`). It passes `callsign` and `active` to `<CapabilityPanel agentId={agentId} callsign={callsign} active={active} />`.
- **Vision.** `const visionHost = useAccessDraft(agentId, active);`. The region is `<section ref={visionHost.regionRef} tabIndex={-1} aria-label="Ambient vision">`, rendered whenever the record is, around today's conditional row; the strip renders inside the section after the row whenever a vision draft is open (4.3). The row holds the label, `<span data-testid="sr-vision-state">{visionCapable ? 'Granted' : 'Off'}</span>` and the opener `<Disclosure data-testid="sr-vision-toggle" data-access-opener="vision" expanded={…} controls={visionHost.stripId} aria-label={`${verb} ambient vision`} …>{verb}</Disclosure>` with `verb = visionCapable ? 'Revoke…' : 'Grant…'`. The opener and the state render under today's condition (`visionCapable !== null`, `:360`). The draft: `kind: 'vision'`, `itemId: 'vision'`, `itemName: 'Ambient vision'`, `rowKey: 'vision'`, `enabled: !visionCapable`, `agentType: summary?.agent_type ?? ''`, `from: String(visionCapable)`, `fromText: visionNowText(visionCapable)`, `sourceText: SOURCE_NOT_REPORTED`.
- **Vision Apply:** `begin`, then the fresh read in a `try`: ``const record = await readResource(`/api/crew/${encodeURIComponent(draft.agentId)}/record`, isCrewRecord);`` (`readResource` from `utils/resourceState.ts:141`; `isCrewRecord` is exported by this file, `ServiceRecord.tsx:181`; **changed in review round 2**: the round-1 text put the URL in single quotes, so its placeholder stayed literal, and named `agentId` and an undefined `controller`). A rejected read, or a record without a boolean `vision_capable`, gives `PRE_READ_FAILED`. Otherwise it sets `vision` through the identity-checked setter of `:368-370` (lifted out of the handler). If the draft is no longer current, it stops there (before any focus move or message). Then `String(value) !== draft.from` gives a stale draft, nothing sent and focus on Discard. The POST is today's `fetch` at `:373-380` byte for byte, including this unchanged line:
  `                        reason: next ? 'Captain granted ambient vision' : 'Captain revoked ambient vision',`
  (with `next` now `draft.enabled`), answered through `readAnswer`. Then refusal, re-read and outcome as 4.4, with `confirmValue = after === draft.enabled ? 'applied' : 'unchanged'` and `nowAfter = visionNowText(after)`. Status at render: `draftStatus(draft, agentId, visionCapable === null ? null : String(visionCapable))`.
- **Pending requests** (S4-D6), a new local component `PendingCapabilityRequests({ agentId })` rendered between the skills section and `sr-section-capabilities`:

```tsx
  const resource = useStore(state => state.approvalResources.capability);
  const feedback = useStore(state => state.capabilityDecisionFeedback);
  const regionRef = useRef<HTMLElement>(null);
  const rows = (resource.data?.requests.filter(isCapabilityRequestView) ?? []).filter(row => row.agent_id === agentId);
  const byId = new Map(rows.map(row => [row.id, row]));
  const ids = [...byId.keys(), ...[...feedback.entries()].filter(([id, entry]) => !byId.has(id) && entry.outcome.request.agent_id === agentId).map(([id]) => id)];
```

  It renders `<section ref={regionRef} tabIndex={-1} data-hxi-focus="" aria-label="Pending capability requests" data-testid="sr-section-requests">` with the header "Pending Capability Requests" (`sectionHeader` style). Then a `<div role="status" aria-label="Pending capability requests status">` holds R1 when the resource is `ready` or `empty` and `ids` is empty, otherwise `resourceMessage(resource.status)` when the status is neither `ready` nor `empty`, followed by R2 when `resource.stale || resource.refreshing`. Then a note `<div data-testid="sr-requests-note">` with R3. Then `{ids.map(id => <CapabilityRequestCard key={id} requestId={id} request={byId.get(id)} onRetired={() => regionRef.current?.focus()} />)}`.
- **Trust:** `labelRow('Trust score (reported)', trustText(rec.trust))`, followed in the Experience block by `<div data-testid="sr-trust-caption" …>{TRUST_CAPTION}</div>`. `trustText` and `TRUST_CAPTION` live in `crew/TrustReading.ts`:

```ts
export const TRUST_CAPTION = 'The ship sends a number whether or not trust was measured.';
export function trustText(value: unknown): string {
  const score = reportedNumber(value);
  if (score !== null) return `${Math.round(score * 100)}%`;
  return typeof value === 'string' && value !== '' ? value : NOT_REPORTED;
}
```

- `CrewPersonnelConsole` passes `active={open}`: `<ServiceRecord agentId={selected.agent_id} summary={selected} active={open} />`.

### 4.6 Tool certifications: `personnel/ToolCertifications.tsx` (S4-D9)

- `ToolCertifications` gains the prop `active?: boolean` (default `true`; today it takes no props), and `CrewPersonnelConsole` renders `<ToolCertifications active={open} />` (`:377`), so closing Personnel ends a certification draft as it ends the record's (S4-D3; **changed in review round 1**: the first contract passed `true`, and Personnel stays mounted when closed, `:267`). `const host = useAccessDraft(selectedAgentId, active);` and `const selectedRef = useRef(selectedAgentId);` updated in a layout effect. `showCerts(agentId, rows)` writes the list only when `selectedRef.current === agentId`. Every fresh read and re-read below is shown through `showCerts`. **Changed in review round 3 (R3-1):** `Certification` (`ToolCertifications.tsx:38-45`, file-local: no `export`) changes `reason` and `issued_by` (`:43-44`) to `reason?: string | null;` and `issued_by?: string | null;`, matching `ToolCert` (`ServiceRecord.tsx:114-115`), so `isCertificationsPayload`'s rows type-check into the list; `GrantForm.reason` (`:50`) stays `string`. The file reads `reason` at one place, `{c.reason && …}` (`:412-413`), which renders nothing for null or absent, and has no `.issued_by` read (section 25, row 89). **Changed in review round 2 (F3):** the selection read writes through `showCerts` too (`refreshCertifications`, `:135-151`, and its effect, `:164-168`), and the list is tagged with its crew member: `const [certs, setCerts] = useState<{ agentId: string; rows: Certification[] }>({ agentId: '', rows: [] });`, `showCerts` sets `{ agentId, rows }`, and
  `  const certifications = certs.agentId === selectedAgentId ? certs.rows : null;`
  `certifications` is null while the list's tag names another member: after a member change it stays null until that member's read is shown, except for a reselection (below). The list renders from it alone: null renders neither the records list nor `tool-cert-empty` (`length === 0` gives `tool-cert-empty`, as today, `:377`). So no previous member's rows, opener or draft render after a member change (today they stay until the new answer, `:135-168,383`). Reselecting a member whose rows are still tagged shows those rows while their re-read is pending; a draft opened from them is checked by its Apply's fresh read. **Changed in review round 3 (R3-2):** no certify draft opens from an unknown list (Certify, below). The selection read's four writes (`:137,143,147,149`) go through `showCerts`, so a failed read (`:143,149`) or a payload without a `certifications` array (`:147`) is shown as the member's empty list, as today (section 24, X8).
- The content under the header select is wrapped in `<section ref={host.regionRef} tabIndex={-1} data-hxi-focus="" aria-label="Tool qualifications">`.
- **Certify / Restrict.** `submitGrant` keeps its three validation errors (`:172-183`, in `tool-grant-error`), then (**review round 3, R3-2**) refuses an unknown list with a literal, set with `setGrantError` like the three, on this line:
  `    if (certifications === null) { setGrantError('Tool qualifications were still loading. Try again.'); return; }`
  The message stays until the next submit clears it (`:171`), as the three do; the selection effect does not clear `grantError` (`:164-168`). Then it opens the draft instead of the POST: `kind: 'certify'`, `itemId: grant.tool_id`, `itemName` the catalog name or the id, `rowKey: 'certify'`, `permission: grant.permission`, `isRestriction: grant.is_restriction`, `reason: grant.reason`, `from: certFingerprint(certifications, grant.tool_id)`, `fromText: certNowText(certifications, grant.tool_id)`, `sourceText: EXPLICIT_ONLY`; both read the narrowed, non-null `certifications` (`certifications` is a `const` of the render, so the narrowing holds inside the callback). `certifications` joins `submitGrant`'s dependency list (today `[selectedAgentId, grant, refreshCertifications]`, `:213`), which names each render value the new body reads. The submit button is a `Disclosure` with `data-testid="tool-grant-submit"` and `data-access-opener="certify"`. The strip `tool-cert-draft` renders below the form.
- **Apply (certify):** fresh read ``readResource(`/api/crew/${encodeURIComponent(draft.agentId)}/tools`, isCertificationsPayload)`` (exported by `ServiceRecord.tsx:198`; `draft.agentId`, because the component has no `agentId`, **review round 2**), stale check against `certFingerprint`, then today's POST, whose body keeps its key order and this line:
  `          permission: draft.isRestriction ? 'none' : draft.permission,`
  The pre-read's identity check comes before its stale branch, as in 4.4. Then refusal, re-read, `confirmCertify`. On finish the form resets only for a draft that is still current, tested before `finish` clears it: `const reset = host.isCurrent(draft);`, then `host.finish(draft, text, 'tool-cert-draft');`, then this line:
  `      if (reset) setGrant(EMPTY_GRANT);`
  Server-detail errors no longer go to `tool-grant-error` (the strip says them).
- **Revoke:** `tool-revoke-${grant_id}` becomes a `Disclosure` with `data-access-opener={`revoke:${grant_id}`}` that opens a `revoke` draft (`rowKey: 'revoke:' + grant_id`, `toolId`, `from: revokeFingerprint(…)`, `fromText` the record's permission and restriction text). The strip renders below that row, or once below the records list, with `relocated`, when that row has gone (4.3). `tool-revoke-confirm-*` and `confirmRevokeId` are removed. Apply: `begin`; the fresh read, shown through `showCerts`; then the identity check, on its own line, before the gone check and before the DELETE (**changed in review round 2**):
  `    if (!host.isCurrent(draft)) return; // revoke: before the gone check and the DELETE`
  then `revokeFingerprint(…) === null` gives gone (`host.settle(draft, null)`, focus on Discard, 4.12 row 4) and no DELETE; then today's DELETE, refusal, re-read, `confirmRevoke`. An applied revoke calls `host.finish(draft, text, 'tool-cert-draft', true)`: the region takes focus before the draft clears, because the re-read removes the row's opener in the same commit (**changed in review round 1**: the first contract inferred the removal from the DOM, where the opener was still present). `rowError` and `tool-row-error` are removed (the leftovers rule; their only writer was `revoke`).

### 4.7 `personnel/SkillManagement.tsx` (S4-D9, S4-D15)

The skills read becomes `ResourceState<SkillsPayload>` via `requestResource(`/api/crew/${agentId}/skills`, …, isSkillsPayload, payload => payload.skills.length === 0, signal)`, shown by `<ResourceStatus label="Skill records" state={…} onRetry={retry} emptyText="No developmental skills." />` inside `<section ref={regionRef} tabIndex={-1} aria-label="Skill records">`. Retry focuses the region first. `isSkillsPayload` requires `skills` to be an array of objects with string `skill_id`, finite number `proficiency`, string-or-absent `name`, `category` and `proficiency_label`, and boolean-or-absent `suspended`. The registry read goes through `requestResource('/api/skills/registry', …, isRegistryPayload, …)`. `isRegistryPayload` requires a present `skills` to be an array of objects with string `skill_id` and string-or-absent `name` and `category` (the members `RegistrySkill` declares and the pick renders, `SkillManagement.tsx:30-34,297-298`); a missing `skills` is `[]`, as today (`:93`). It uses `ResourceStatus label="Skill catalog"`, rendered only when its status is `disabled`, `unauthorized`, `unavailable` or `failed`. The pick `<select>` becomes `<Select aria-label="Skill to acquire" data-testid="skill-acquire-pick" …>`. Its writes and two-press confirms are unchanged. After a write, `refresh` re-reads through the same resource.

### 4.8 Profile: `profile/ProfileHealthTab.tsx`, `profile/ProfileInfoTab.tsx` (S4-D7, S4-D8)

- Health: the Trust block and sparkline (`:27-58`) and `trust` and `trustColor` (`:10,12`) are removed.
- Cooldown: at the top of the component, unconditionally (hooks), `const host = useAccessDraft(agent.id, true);` and `const base = profileData?.proactiveCooldown ?? null;` (`profileData` may be null, `ProfileHealthTab.tsx:4`, and the cooldown is `number | null`, `types.ts:527`). The block keeps today's guard (`profileData && profileData.isCrew && profileData.proactiveCooldown != null`, `:124`), or renders while a cooldown draft is open, so a draft whose value has gone keeps its strip (4.3). The `Range` renders only when `base !== null`, with `shown = host.access?.draft.kind === 'cooldown' ? host.access.draft.seconds : base`. **M3b** converts today's native range into this `Range` (named P2) with today's `onChange` write, so the M3b guard run sees no raw control; **M4** replaces that handler with the draft below (D-R9).

```tsx
            <Range
              aria-label="Proactive think interval"
              data-access-opener="cooldown"
              min={60}
              max={1800}
              step={30}
              value={shown}
              onChange={(event) => changeCooldown(Number(event.target.value))}
              onKeyDown={onRangeKeyDown}
              style={{ flex: 1, accentColor: '#5090d0' }}
            />
```

  The value text beside it is `formatSeconds(shown)`. The region is the block's `<section ref={host.regionRef} tabIndex={-1}>` (4.3). `changeCooldown(seconds)` returns when `base === null` or while applying; if `seconds === base` it calls `host.discard()`; otherwise `host.open({ kind: 'cooldown', …, rowKey: 'cooldown', seconds, from: String(base), fromText: formatSeconds(base), sourceText: SOURCE_NOT_REPORTED, callsign: agent.callsign || agent.id, itemName: 'Proactive think interval', itemId: 'cooldown' })`.

```ts
  const onRangeKeyDown = (event: React.KeyboardEvent<HTMLInputElement>): void => {
    if (event.key !== 'Escape' || host.access === null) return;
    event.preventDefault();
    host.discard();
  };
```

  **Changed in review round 2 (F2).** The value Apply's fresh read found is kept with the draft it was read for, and the status is derived from it at once; `draft.from` does not change:

```tsx
  const [found, setFound] = useState<{ draft: CooldownDraft; value: number | null } | null>(null);
  const draft = host.access?.draft.kind === 'cooldown' ? host.access.draft : null;
  const checked = found !== null && found.draft === draft;
  const currentCooldown = checked ? found.value : base;
  const cooldownNow = (currentCooldown === null ? NOT_REPORTED : formatSeconds(currentCooldown)) + (checked ? ' at the last Apply check' : '');
```

  The guard is derived once (`checked`), so a mutant of it is not masked by a second check of the same condition. `checked ? found.value : base` type-checks by TypeScript's aliased-condition narrowing (TypeScript 4.4 and later; the repo resolves 5.9.3, `ui/package-lock.json:6250-6251`): `checked` and `found` are both `const`, `found` from the `useState` destructuring above (section 25, row 92).

  `found` counts only while its draft is the open draft (by reference; the draft carries the crew member), so it stops counting when that draft ends: Discard, finish, a crew change (cleared during render), an unmount (the state goes with the component) or a new draft. The next stale fresh read replaces it. Until its draft ends it wins over a later `profileData`, so the draft stays stale even if the room's reload brings back the drafted value; after Discard, the slider and a new draft use `profileData` again. While `found` counts, the strip's stale line and the settled message give its value as the last Apply check's (`Now 10 min at the last Apply check; this draft was made from 5 min.`), because a later room read may report another value. Otherwise the value is the room's latest profile (**review round 3, R3-3**).

  The strip, rendered while `draft !== null`, is `<AccessDraftStrip testId="cooldown-draft" focusDiscardOnMount={false} status={draftStatus(draft, agent.id, currentCooldown === null ? null : String(currentCooldown))} nowText={cooldownNow} … />`. **Apply** (S4-D8, changed in review round 1), with `CooldownDraft = Extract<AccessDraft, { kind: 'cooldown' }>`, `readResource` from `utils/resourceState.ts:141` and `validProfile` from `hooks/useProfileResource.ts:47`:

```ts
  const apply = async (draft: CooldownDraft): Promise<void> => {
    if (!host.begin(draft)) return;
    let fresh: AgentProfileData;
    try {
      fresh = await readResource(`/api/agent/${encodeURIComponent(agent.id)}/profile`, (value): value is AgentProfileData => validProfile(value, agent.id));
    } catch {
      host.settle(draft, PRE_READ_FAILED);
      return;
    }
    if (!host.isCurrent(draft)) return;
    if (String(fresh.proactiveCooldown) !== draft.from) {
      setFound({ draft, value: fresh.proactiveCooldown });
      host.settle(draft, staleText(`${fresh.proactiveCooldown === null ? NOT_REPORTED : formatSeconds(fresh.proactiveCooldown)} at the last Apply check`, draft.fromText));
      host.discardRef.current?.focus();
      onRefresh?.();
      return;
    }
```

  It continues with one `fetch(`/api/agent/${agent.id}/proactive-cooldown`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ cooldown: draft.seconds }) })` (the same URL, method, header and JSON as today's `JSON.stringify({ cooldown })`), then `readAnswer`. A refusal settles with its message. Otherwise `onRefresh?.()`. On success it finishes with C1, C2 or C3 (4.13), from `reportedNumber(body.cooldown)`; otherwise it settles with C4 or C5. A stale value found by the fresh read is shown at once (**changed in review round 2**): `setFound` makes the status stale in the same render as the settled message, so Apply is `aria-disabled` and `cooldown-draft-stale` reads the found value before `onRefresh` brings a new `profileData`, and also if that reload fails (a failed read keeps the last profile except after a 401, which drops it, `resourceState.ts:39-43`; `found` decides either way). If the tab unmounts while the fresh read is pending, the read's answer meets `isCurrent` false (4.3) and nothing is sent.
- Info: under the Rank row (`ProfileInfoTab.tsx:248-253`):

```tsx
        <div>
          <span style={{ color: '#8888a0' }}>Trust score (reported): </span>
          <span data-testid="profile-trust" style={{ color: '#e0dcd4' }}>{trustText(profileData.trust)}</span>
        </div>
        <div data-testid="profile-trust-caption" style={{ color: '#8888a0', fontSize: 10 }}>{TRUST_CAPTION}</div>
```

### 4.9 Personnel: `personnel/personnelRect.ts` (new, pure) and `CrewPersonnelConsole.tsx` (S4-D10, S4-D11)

```ts
/* AD-1312 S4 (S4-D11): Personnel's box from its stored rectangle, mode and window, applied at render and never stored. */
import type { WardRoomDisplayMode, WardRoomWindowRect } from '../../store/useStore';
import { PERSONNEL_DEFAULT_RECT } from '../../store/useStore';
import { TOP_BAND_BOTTOM } from '../shell/topBand';

export const PERSONNEL_FULL_BELOW = 768;          // S3-D5's threshold
export const PERSONNEL_PANES_STACK_BELOW = 640;   // S4-D11: the record pane is the box minus 262 px (261 docked), its section 48 px less (measured)
export const PERSONNEL_ROSTER_SHARE = 0.4;        // S4-D11 (S3-D5's share)
export const PERSONNEL_ROSTER_MIN = 160;          // S4-D11 (S3-D5's floor)
export const PERSONNEL_STACKED_PADDING = 16;      // S4-D11 (S3-D5's stacked padding)
const DOCKED_WIDTH = 520;
const MAX_INSET = 16;

export interface PersonnelPlacement { left: number; top: number; width: number; height: number; full: boolean; stacked: boolean }

const finite = (value: number, fallback: number): number => (Number.isFinite(value) ? value : fallback);
const clamp = (value: number, low: number, high: number): number => Math.min(Math.max(value, low), Math.max(low, high));

export function personnelRect(stored: WardRoomWindowRect, mode: WardRoomDisplayMode, innerWidth: number, innerHeight: number): PersonnelPlacement {
  const usable = Math.max(0, innerHeight - TOP_BAND_BOTTOM);
  const placed = (left: number, top: number, width: number, height: number, full: boolean): PersonnelPlacement => (
    { left, top, width, height, full, stacked: width < PERSONNEL_PANES_STACK_BELOW }
  );
  if (innerWidth < PERSONNEL_FULL_BELOW) return placed(0, TOP_BAND_BOTTOM, innerWidth, usable, true);
  if (mode === 'docked') return placed(innerWidth - Math.min(DOCKED_WIDTH, innerWidth), TOP_BAND_BOTTOM, Math.min(DOCKED_WIDTH, innerWidth), usable, false);
  if (mode === 'maximized') return placed(MAX_INSET, TOP_BAND_BOTTOM, innerWidth - 2 * MAX_INSET, Math.max(0, usable - MAX_INSET), false);
  const width = Math.min(finite(stored.w, PERSONNEL_DEFAULT_RECT.w), innerWidth);
  const height = Math.min(finite(stored.h, PERSONNEL_DEFAULT_RECT.h), usable);
  const left = clamp(finite(stored.x, PERSONNEL_DEFAULT_RECT.x), 0, innerWidth - width);
  const top = clamp(finite(stored.y, PERSONNEL_DEFAULT_RECT.y), TOP_BAND_BOTTOM, innerHeight - height);
  return placed(left, top, width, height, false);
}

export const rosterCap = (height: number): number => Math.max(PERSONNEL_ROSTER_MIN, Math.round(PERSONNEL_ROSTER_SHARE * height));
```

`useStore.ts:1212` becomes `export const PERSONNEL_DEFAULT_RECT`. In the console:

- A local `readViewport` (as `SettingsPanel.tsx:21-24`) and a resize listener (as `:42-46`). `rootRef`, and
  `    fallbackFocus: () => navFocusTarget('crew'),` inside `useOverlayLifecycle({ open, onClose: close, containerRef: rootRef, fallbackFocus: … })`.
- `const placement = personnelRect(windowRect, displayMode, viewport.w, viewport.h);`. Every mode's style uses `left: placement.left, top: placement.top, width: placement.width, height: placement.height` with `position: 'fixed'`. Each mode keeps its chrome, `zIndex`, opacity or visibility, and the docked `transform`. `inset: 16`, `right: 0`, `bottom: 0` and `width: 520` are removed.
- The root gains `ref={rootRef}`, `tabIndex={-1}`,
  `      onKeyDown={lifecycle.onKeyDown}`
  and `onFocus={lifecycle.onFocus}`. `closedSurfaceProps(open)` stays.
- Drag: `onHeaderMouseDown` returns when `displayMode !== 'floating' || placement.full`, and its offset uses `placement.left` and `placement.top`. The resize handle renders only when floating and `!placement.full`. Drag and resize keep writing through the store as today, and nothing else writes the rectangle.
- Header controls become `<IconButton label={…same aria-label…} title={…} onMouseDown={e => e.stopPropagation()} onClick={…}>` with today's glyphs. Roster rows become `<Button data-testid={`personnel-roster-row-${entry.agent_id}`} aria-current={isSel ? 'true' : undefined} onClick={…} style={{ …today's row style, width: '100%', textAlign: 'left', border: 'none', borderLeft: … }}>`. View buttons become `<Button aria-pressed={active} data-testid={`personnel-tab-${key}`} …>`.
- Panes: the body's `flexDirection` is `placement.stacked ? 'column' : 'row'`. A stacked roster pane is `width: '100%'`, `maxHeight: rosterCap(placement.height)`, `flexShrink: 0` and `borderBottom`; otherwise it is `width: 260` with `borderRight`. The record pane's padding is `placement.stacked ? PERSONNEL_STACKED_PADDING : 24`.

### 4.10 Metrics and the Locker (S4-D10, S4-D15)

- **Metrics:** above `if (!open) return null;` go `rootRef` and `useOverlayLifecycle({ open, onClose: close, containerRef: rootRef, fallbackFocus: () => navFocusTarget(null) })`. The root gains `ref`, `tabIndex={-1}`, `onKeyDown={lifecycle.onKeyDown}` and `onFocus`. The window listener (`:196-204`) is removed. The header container (`:236-239`) gains
  `        display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', rowGap: 6,`
  in place of its first style line, so the controls wrap inside the window. Refresh becomes `<IconButton label="Refresh behavioral metrics" title="Refresh" data-testid="behavioral-metrics-refresh" onClick={() => { void refresh(); }} …>↻</IconButton>` and Close `<IconButton label="Close behavioral metrics" data-testid="behavioral-metrics-close" onClick={close} …>×</IconButton>`. The box is unchanged.
- **Locker:** the same lifecycle (fallback `navFocusTarget(null)`). The window listener (`:242-247`) is removed. The root style replaces `inset: 0` with
  `        position: 'fixed', top: TOP_BAND_BOTTOM, left: 0, right: 0, bottom: 0, zIndex: 30, background: 'rgba(6,6,12,0.94)',`
  Close becomes `IconButton label="Close Ship's Locker"` (same name, same test id). The pack expander becomes a `Disclosure` (`expanded={expandedPack === p.name}`, same test id and text). **Catalog:** `const [catalogRead, setCatalogRead] = useState<ResourceState<Catalog>>(…)` with a `catalogAttempt`. The fetch goes through `_fetch()` (the injected fetcher, or the default `fetchCatalog`, which now returns `readResource('/api/tools/catalog', isCatalogBody)` normalized as today: a missing array is `[]`, missing `counts` the zeros). `isCatalogBody` requires every present array to hold records with: tools: string `id`, `name`, `origin` and string-array `held_by`; skills: string `id` and `name`, string-or-absent `department`, string-array `held_by`; mesh intents: string `id`, `name` and `tier`, boolean `requires_consensus`; MCP servers: string `url`. Present `counts` must hold finite numbers. The body is wrapped in `<section ref={catalogRef} tabIndex={-1} data-hxi-focus="" aria-label="Locker catalog">` with `<ResourceStatus label="Locker catalog" state={catalogRead} onRetry={() => { catalogRef.current?.focus(); setCatalogAttempt(n => n + 1); }} />`. `ships-locker-error` and `ships-locker-loading` are removed.

### 4.11 Native fields, buttons and the guard (S4-D12, S4-D13)

- **`components/ui/Textarea.tsx`** (new): `export type TextareaProps = Omit<React.ComponentPropsWithRef<'textarea'>, 'aria-label' | 'aria-labelledby'> & ControlName;` and `export function Textarea({ style, ...rest }: TextareaProps)`, rendering one `<textarea {...rest} data-hxi-focus="" style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }} />` (S3-D1's shape).
- **The 15 fields** (section 25, row 30): each keeps its `data-testid`, `value` and handler, and is named by its visible label through `Field` where the label sits above it (ToolCertifications' Tool, Permission, Reason), or by an `aria-label` equal to its visible label or placeholder otherwise. The crew picker in Tool Certifications is "Crew member".
- **The buttons** (row 31): each raw `<button>` in the scanned files becomes `Button` with the same props (no `<form>` exists in `personnel/`, Absence 4, so no `type="submit"` is needed). An expander becomes `Disclosure`, and an icon-only control becomes `IconButton`.
- **The guard** (`convertedAreas.guard.test.ts`, P1): `ADMIN_FILES` holds the 13 files of section 5.5 P1. `CONTROL_FREE` adds `'crew/AccessDraft.tsx'`. `SHARED_CONTROL_IMPORT` becomes
  `const SHARED_CONTROL_IMPORT = /from\s+['"](?:\.{1,2}\/ui\/|\.\/)(?:Button|IconButton|Disclosure|Toggle|Field|Input|Select|Range|Textarea)['"]/;`
  so `ui/ConfirmStrip.tsx`'s `'./Button'` counts. The existing self-test `:244-251` still holds (`'./elsewhere/Button'` does not match).

### 4.12 Focus after each press

Two timing contracts (**changed in review round 1**). Rows 1 to 8 are the strip's and the hosts': focus moves **before** the strip, opener or status unmounts or is disabled, with one exception (**review round 2**): a strip moved after its list (row 4) takes focus in its mount effect, **after** the commit that moved it, and only when focus is on `body` (4.3). Row 9 is `useOverlayLifecycle`'s, unchanged: it restores focus **after** the close has committed (`overlay.ts:45-57`).

| # | Press | Focus goes to (rows 1 to 8: before the unmount or disable; row 9: after the close commits) | Then |
|---|---|---|---|
| 1 | An opener | (strip mounts) Discard, by `ConfirmStrip`'s layout effect; the slider keeps focus (S4-D8) | |
| 2 | Discard, Escape in the strip, the open draft's own opener, Escape on the slider | the opener (`data-access-opener` = `rowKey`), else the host region | the strip unmounts |
| 3 | Apply | stays on Apply (`pending`, focusable) | |
| 4 | Apply, stale or gone at the fresh read | Discard (Apply becomes `aria-disabled`), moved by the Apply's own code before the commit, wherever focus is, because the Captain's Apply started it. A gone row's strip moves after the list in the commit that removes the row: the old Discard goes with it, focus falls to `body`, and the moved strip's mount effect then focuses its Discard. A move caused by a read that is not this Apply's leaves focus where it is unless it is on `body` (4.3) | |
| 5 | Apply, refusal, no answer with no change, or pre-read failure | stays on Apply | |
| 6 | Apply, finished | the opener, or the region when no opener is rendered or the caller passes `focusRegion` (an applied revoke, 4.6); only if focus was in the strip or on `body` | the strip unmounts; the outcome line shows |
| 7 | Retry in the editor, the Locker catalog or Skill records | the read's region | the status unmounts |
| 8 | A card's decision that retires it | the requests region (`onRetired`) | |
| 9 | Escape on Personnel, Metrics or the Locker (not in a strip), or their header Close | the opener, else `navFocusTarget('crew')` / `navFocusTarget(null)` (the lifecycle, after the commit) | |

### 4.13 Wording: every new user-visible string, and the field it states

| Id | String | States |
|---|---|---|
| L1 to L6 | `Crew member`, `Item`, `Now`, `Change`, `Source`, `What the ship does` | the draft's lines (S4-D1) |
| D1 | `Discard` / `Apply` | the strip's buttons |
| D2 | `Change {item} for {callsign}?`; `Change the think interval for {callsign}?`; `Revoke a {tool} record for {callsign}?` | the strip's group name |
| D3 | `Restrict…` / `Grant…` (tool and skill rows); `Disable…` / `Enable…` (mesh); `Revoke…` / `Grant…` (vision) | the opener: the route call it drafts (`enabled` false / true) |
| D4 | `On` / `Off` (tool and skill state); `Enabled` / `Disabled` (mesh state); `Granted` / `Off` (vision state) | the row's `granted` (mesh: `granted ?? true`), or `vision_capable` |
| D5 | `Finish the open change first` (`FINISH_FIRST`) | a blocked opener (S4-D4) |
| D6 | `Tool qualifications were still loading. Try again.` | a certify submit while the selected member's list is unknown (4.6; review round 3) |
| W1 | `Adds a restriction at read. This record lowers a higher permission to read and never goes below read, so on its own it does not block the tool. Records already on file stay, and the ship applies them in the order it holds them.` | `agents.py:1829-1832`; `registry.py:331-335` (what this restriction itself does; an existing restriction at none still applies, so the effective permission is not stated, S4-D14; **changed in review round 1**) |
| W2 | `Adds a grant at read. It raises a lower permission to read. Records already on file stay, and the ship applies them in the order it holds them.` | `agents.py:1829-1832`; `registry.py:336-339`; append-only `permissions.py:151` |
| W3 | `Adds a restriction. The skill is withheld while any restriction on it stands.` | `skill_catalog.py:395-396` |
| W4 | `Adds a grant. A restriction already on file stays in force, so a restricted skill stays withheld.` | `agents.py:1841-1844`; `skill_catalog.py:395-396` |
| W5 | `Replaces the earlier decision with a restriction: this crew member cannot request it.` | `agents.py:1854-1862` (revoke then issue) |
| W6 | `Replaces the earlier decision with a grant: this crew member may request it.` | the same |
| W7 | `Sets ambient vision for crew type {agent_type}: every crew member of that type, now and after a restart.` | `crew_profile.py:831-836`; `agents.py:1177` |
| W7B | `Sets ambient vision for this crew member's type, now and after a restart. The type is not reported, so who else shares it is not known.` | the roster sent an empty `agent_type` (`crew.py:89,95`) |
| W8 | `Replaces any think-interval override, including one the Counselor set; the Counselor's reason is removed.` | `proactive.py:1053-1060` |
| W9 | `Adds a grant at {permission}. It raises a lower permission to {permission}. Records already on file stay, and the ship applies them in the order it holds them.` | `crew.py:402-447`; `registry.py:336-339` |
| W10 | `Adds a restriction at none. It lowers the tool to none. Records already on file stay, and the ship applies them in the order it holds them.` | `ToolCertifications.tsx:192` (permission `none`); `registry.py:332-335` |
| W11 | `Revokes this record. The ship keeps it for audit and stops applying it.` | `permissions.py:160-174` (revoked flag, cache drop); `ToolCertifications.tsx:11-13` |
| S1 | `Explicit records only; the effective permission is not reported` (`EXPLICIT_ONLY`) | the tool route lists grant records only (`agents.py:1264-1277`); R1 absent (F164) |
| S2 | `Source not reported` | vision and cooldown: no route reports their source (Absence 1) |
| T1 | `Now {now}; this draft was made from {from}.` | a stale draft; for the cooldown, while the value Apply's fresh read found counts, `{now}` is `{formatSeconds} at the last Apply check` (4.8; review round 3) |
| T2 | `No longer listed. Discard this draft.` (`GONE_TEXT`) | the item is absent from the fresh read |
| T3 | `Could not read the current value. Nothing was sent.` (`PRE_READ_FAILED`) | the fresh read before the write failed |
| T4 | `Refused: {detail}. Nothing changed.` / `Refused as malformed. Nothing changed.` / `Unavailable: {detail}. Nothing changed; Apply can be tried again.`; `{detail}` is the server's string detail, else `no reason given` | 400 and 404; 422; 503; each raised before any write (rows 9 to 13) |
| T5 | `Applied. The ship lists a new grant at read.` / `Applied. The ship lists a new restriction at read.` | a new tool record matching the change (`confirmTool`); nothing about the effective permission (**changed in review round 1**) |
| T6 | `Applied. The ship now reports: {now}.` | the fresh read equals the change |
| T7 | `Applied, but the ship still reports this skill as restricted.` | a skill grant answered 2xx whose fresh read lists the skill, still restricted (#2146); an unanswered or non-2xx grant gets T9 or T10 (4.2) |
| T8 | `Sent, but a fresh read shows no change.` | 2xx, fresh read unchanged |
| T9 | `No answer, but a fresh read shows the change applied.` / `No answer, and a fresh read shows no change.` | the write threw |
| T10 | `The ship answered HTTP {n}, and a fresh read shows the change applied.` / `… shows no change.` | a status outside T4 |
| T11 | `Sent, but the result could not be read. Check before trying again.` (`REREAD_FAILED`) | the fresh read after the write failed |
| C1 | `Applied. The think interval is now {formatSeconds}.` | the PUT's `cooldown` equals the draft |
| C2 | `Applied; the ship reports {formatSeconds}.` | it differs (for example the literal 300.0, `agents.py:440`) |
| C3 | `Applied; the ship did not report the new interval.` | no numeric `cooldown` |
| C4 | `No answer. The profile is read again to show the current interval.` | the PUT threw |
| C5 | `The ship answered HTTP {n}. The profile is read again to show the current interval.` | a status outside T4 |
| R1 | `No pending capability requests for this crew member.` | the filtered list is empty and the resource is known |
| R2 | ` Showing last-known requests; current count unknown.` | stale or refreshing |
| R3 | `Requests filed by the system or under another name are not listed here.` | 10.3's filers |
| R4 | `Pending Capability Requests` | the section header |
| P1 | `Trust score (reported)` and `The ship sends a number whether or not trust was measured.` | `trust.py:1020-1021`; `agents.py:256,386` |
| P2 | `Proactive think interval` | the slider's name |
| N1 | `Capabilities editor`, `Ambient vision`, `Tool qualifications`, `Skill records`, `Locker catalog`, `Pending capability requests` | region names |
| N2 | `Refresh behavioral metrics`, `Close behavioral metrics`, `Skill to acquire`, `Crew member` | control names |
| N3 | `Capabilities`, `Locker catalog`, `Skill records`, `Skill catalog` | `ResourceStatus` labels (their messages are `resourceMessage`'s) |

Removed: `Loading capabilities…`, `Capabilities unavailable.`, `Catalog unavailable.`, `Loading catalog…`, `Confirm revoke`, `high`/`medium`/`low`, the Health tab's `Trust` heading, and the titles `Enabled (…) — click to disable` and `Ambient vision ON …`.

---

## 5. Implementation sections

### Section 1 (M0): the strip, the pure module, the hook, the Textarea, the constants
4.1, 4.2, 4.3, 4.11's Textarea, P1's strip path, and S4-D11's constants checked against the report (section 13, M0). Cases 6.1, 6.2, 6.3, 6.11-1.

### Section 2 (M1): the capability editor
4.4 and P2, P3. Cases 6.4.

### Section 3 (M2): the Service Record, Tool Certifications, Skill records
4.5, 4.6, 4.7 and P4 to P6. Cases 6.5, 6.6, 6.7.

### Section 4a (M3a): Personnel's lifecycle and box, Metrics, the Locker
4.9, 4.10 and P7. Cases 6.8, 6.9, 6.10.

### Section 4b (M3b): the fields, the buttons and the guard
4.11, P1's admin files, and 4.8's conversion of the Health tab's native range to `Range` with today's write handler (D-R9, review round 1: P1 scans `profile/ProfileHealthTab.tsx` from M3b). Case 6.11-2.

### Section 5 (M4): the profile, the browser spec, the campaign, the documents
4.8 (Trust removal, the cooldown draft and its fresh read), section 9, section 14, section 17. Cases 6.12.

### 5.5 Pin changes (update, never delete; the reason inline in the test)

| # | File:line | Change | Reason |
|---|---|---|---|
| P1 | `ui/src/components/ui/__tests__/convertedAreas.guard.test.ts:28,60,310` and `:80`, `:73-74` | The import becomes `'../ConfirmStrip.tsx?raw'` under the key `'ui/ConfirmStrip.tsx'` in a new `SHARED_FILES` group. `SETTINGS_FILES` and its sorted expectation (`:309-312`) lose the strip. `SHARED_CONTROL_IMPORT` is 4.11's. `CONTROL_FREE` adds `'crew/AccessDraft.tsx'`. `ADMIN_FILES` adds 13 files: `personnel/CrewPersonnelConsole.tsx`, `personnel/ServiceRecord.tsx`, `personnel/ToolCertifications.tsx`, `personnel/SkillManagement.tsx`, `personnel/SkillLibrary.tsx`, `personnel/StandingOrders.tsx`, `personnel/RolePicker.tsx`, `personnel/SkillCoverage.tsx`, `profile/CapabilityPanel.tsx`, `profile/ProfileHealthTab.tsx`, `BehavioralMetricsPanel.tsx`, `bridge/ShipsLockerPanel.tsx`, `crew/AccessDraft.tsx`. | S4-D2 moves the strip (the `?raw` path follows it); S4-D12 and S4-D13 convert those files |
| P2 | `ui/src/components/profile/__tests__/CapabilityPanel.test.tsx:32,51,64,75,91,107,190,202` | `:32` and `:107` assert "Capabilities: Loading." and "Capabilities: Request failed. Retry the request."; `:51` asserts `cap-state-*` text and `aria-expanded="false"` on `cap-toggle-*`; `:64` asserts the S1a words (`Granted explicitly`, `Restricted`, `From department and rank`, and `Source not reported` for the fixture's tool `role_default`, a source the tool route never sends, measurement 10.1); `:75`, `:91`, `:190` and `:202` press the opener, then Apply, with `setCapability` returning a `WriteAnswer`, and assert no change before the re-read | S4-D5 (no optimistic flip), S4-D15, S4-D1's words |
| P3 | `ui/src/components/profile/__tests__/CapabilityPanel.inspect.ad1312s1a.test.tsx:65`, `:106-112`, `:260-277` | `:65`'s premise counts `[aria-expanded]`; `:106-112`'s premise presses the first `cap-toggle-` and then `cap-draft-confirm` to reach `setCapability`; `:260-277` assert `cap-state-*` and `aria-expanded` | the editor no longer renders `aria-pressed` or writes on one press |
| P4 | `ui/src/components/personnel/ServiceRecord.vision.test.tsx:40,47,81` and `:54,68,90` | the value is read from `sr-vision-state`; the write cases press `sr-vision-toggle` then `sr-vision-draft-confirm`, with a record stub that answers the new value after the POST | S4-D5 |
| P5 | `ui/src/components/personnel/__tests__/ServiceRecord.truth.ad1312s1b.test.tsx:181`, `:420-493`, `:550-577` | `:181` reads `valueOf('Trust score (reported)')` as `'75%'`; `:420-493` reads the value from `sr-vision-state` (the null checks on `sr-vision-toggle` stay: opener and state render together); `:550-577` opens the draft, presses Apply with the POST held, rerenders with Spock, answers 500, and asserts Spock's state, title-free | S4-D5, S4-D7 |
| P6 | `ui/src/components/personnel/ToolCertifications.test.tsx:102,131,148,168,188` | each submit or revoke is followed by `tool-cert-draft-confirm`; `:148`'s rejection is read from the strip (`Refused: …`). `:102`, `:168` and `:188` change the crew member and then submit without waiting (`:107-110`, `:172-178`, `:192-194`), so each first awaits the selection read, `await screen.findByTestId('tool-cert-grant-1')` after the `tool-agent-select` change, with the reason inline ("the certify gate, review round 3"); `:131` and `:148` already await it (`:136`, `:153`) | S4-D9 |
| P7 | `ui/src/components/bridge/__tests__/ShipsLockerPanel.test.tsx:47-50,97-103,105-108`; `ShipsLockerPanel.truth.ad1312s1b.test.tsx:164` | "Locker catalog: Loading." and "Locker catalog: Request failed. Retry the request."; Escape is fired on the panel root, not `window` | S4-D10, S4-D15 |

---

## 6. Vitest tests (named cases)

All new cases use `@testing-library/user-event` for presses and keys, real `Response` objects for fetch stubs, and an `afterEach` that runs `cleanup()`, restores every store the case mounts (`useStore`'s `approvalResources`, `capabilityDecisionFeedback`, `personnel*`, `shipsLockerOpen`, `behavioralMetricsOpen`; `useSettingsStore` where a card mounts), `vi.unstubAllGlobals()` and `localStorage.clear()`. Every negative assertion has a premise assertion that the same selector finds the thing where it exists. **Totals: 76 named cases**, 74 in 11 new files and 2 appended (6.11); review round 1 appended one case (6.3-6), review round 2 appended three (6.3-7, 6.6-6, 6.12-7), and both extended others in place. The guard's `it.each` adds 12 runtime tests (one per new non-control-free file of P1), so **88 runtime tests**.

### 6.1 `ui/src/components/crew/__tests__/accessDraft.ad1312s4.test.ts` (10; M0)
1. `shipDoes` and `changeText` for tool, skill and capability, each both ways, equal W1 to W6 and their Change texts exactly.
2. Vision with `agentType: 'counselor'` gives W7 with `counselor`; `''` and absent give W7B. Cooldown gives W8 and `formatSeconds(seconds)`; certify gives W9 with `write`, and W10; revoke gives W11. `draftMessage` covers its three forms.
3. `draftLines` gives the six labels in order, and Item reads `{itemName} ({kind word})` for each kind.
4. `draftStatus`: foreign beats gone (another agent with `current` null gives `'foreign'`); then gone, stale and open.
5. `toolFingerprint` is null without a record. It lists every record of the id in order, changes when one record's `grant_id`, `source`, `permission` or `granted` changes, and ignores other ids. `switchFingerprint` treats a missing `granted` as true. `certFingerprint` is `''` with none. `revokeFingerprint` is null when absent.
6. `refusalMessage`: 400 and 404 with a detail; 422 ignores its detail; 503; 200, 401, 403, 409 and 500 give null. `readAnswer` with real `Response`s: a string detail is kept, an array detail gives null and `'no reason given'`, and a non-JSON body gives null detail and null body.
7. `confirmTool`: a new record with the target and `read` is applied; a new record at `write`, no new record, or only a removed record is unchanged. `confirmCertify` with a new matching record is applied. `confirmRevoke` is applied when absent.
8. `confirmSwitch`: a skill grant still restricted is `'inert'`; a skill restriction still granted is `'unchanged'`; a capability row without `granted` counts as granted. An absent row (`after` undefined) is `'unchanged'` for both kinds and both directions.
9. `formatSeconds`: 60 `1 min`, 90 `1 min 30 s`, 300 `5 min`, 330 `5 min 30 s`, 1800 `30 min`. `outcomeText` covers each `via` against each confirmation, the two tool forms, inert, and T11, T3, T2 and `staleText` exactly. `'inert'` with `via` `'network'` gives T9's second form, and with `500` gives T10's second form; T7 comes only with `via` `'answer'`.
10. `rowIdentities`: a `grant_id` is the key; a missing or empty one gives `id#n`, numbered per id; occurrences count 1, 2 per id. `toggleTestId`'s two forms.

### 6.2 `ui/src/components/ui/__tests__/ConfirmStrip.ad1312s4.test.tsx` (4; M0)
1. With S3's six props: a group named by the message, Cancel focused on mount, and Escape `preventDefault`ed (a parent listener sees `defaultPrevented`) and calling `onCancel`. No `role="status"`, no `aria-disabled` and no `aria-busy` in the strip.
2. `pending`: both buttons `aria-busy` and `aria-disabled`, still focusable. Click and Enter call nothing; Escape is prevented and does not call `onCancel`.
3. `confirmDisabled`: Confirm `aria-disabled="true"`, never the `disabled` attribute, focusable; click and Enter do not call `onConfirm`; Cancel works.
4. `focusCancelOnMount={false}` leaves focus on a prior input. `children` render between the message and the buttons. `status={null}` renders an empty `role="status"`, which later shows a passed string.

### 6.3 `ui/src/components/crew/__tests__/useAccessDraft.ad1312s4.test.tsx` (7; M0)
A harness renders the hook, two `Disclosure` openers with `data-access-opener` inside a `<section>` holding `regionRef`, and `AccessDraftStrip` when open. It records `host.access` in a layout effect, once per committed render (4.3).
1. Open a draft for agent A, rerender with agent B: no committed render with agent B has a non-null `access`, and then B's opener opens a draft.
2. `active` false clears the draft during render; back to true shows none.
3. With A's draft open, the second opener is refused (no strip change). Pressing the open draft's opener discards it, and within that same press focus is on the opener when the strip has gone.
4. Open draft D1, begin it, switch to agent B, then open draft D2 there. `settle(D1, 'x')` leaves D2's message null, and `finish(D1, 'done', 'h')` records `'done'` for agent A (visible after rerendering with A), leaves D2 open, and leaves focus on D2's Discard.
5. `begin` returns true, then false. While applying, `discard()` and Escape in the strip do nothing (the strip stays, focus stays on Apply, Escape is `defaultPrevented`).
6. (Review round 1.) Open and begin a draft, then blur the focused element; premise: `document.activeElement === document.body`. `finish(D, 'done', <strip id>)` focuses the draft's opener. Again with focus on a button rendered outside the region: `finish` leaves focus on that button. Again with focus on Apply and `focusRegion` true: `finish` focuses the region, not the opener.
7. (Review round 2.) Open and begin draft D (premise: `begin(D)` is true and `isCurrent(D)` is true), keep the host object the harness last committed, and unmount the harness: `isCurrent(D)` and `begin(D)` are false, and `finish(D, 'done', <strip id>)` moves no focus (a button rendered outside the harness keeps it). Again with the harness inside `<StrictMode>`: after the mount (whose simulated unmount and remount have run), opening and beginning D gives `begin(D)` true and `isCurrent(D)` true; after a real unmount, `isCurrent(D)` is false.

### 6.4 `ui/src/components/profile/__tests__/CapabilityPanel.draft.ad1312s4.test.tsx` (16; M1)
Fixture: agent `kirk`, callsign `Kirk`; tools `file_reader` (grant, read, `grant_id` g1) and `web_search` (restriction, read, g2); skills `summarize` (grant) and `translate` (restriction); mesh `http_fetch` (role_default).
1. Pressing `cap-toggle-skill-translate` ("Grant…") opens `cap-draft` after its row. Discard is focused; the opener has `aria-expanded="true"` and `aria-controls` equal to the strip wrapper's id; every other opener is `aria-disabled="true"` with title D5. No fetch beyond the first read.
2. A tool Off draft on `file_reader` reads, line by line: `Kirk`; `File Reader (tool)`; `Granted explicitly · read`; `A restriction at read`; S1; W1.
3. Escape in the strip: a listener on the panel's parent sees `defaultPrevented`, the strip is gone, focus is on `cap-toggle-skill-translate`, and nothing was sent.
4. Apply on `web_search` ("Grant…"): the fetch calls run GET, POST and GET in that order. The POST body is exactly `{"kind":"tool","id":"web_search","enabled":true,"reason":"Captain enabled capability"}`. With the POST held, `cap-state-tool-web_search` still reads `Off` and Apply is `aria-busy` and focused. After the answer, the rows are the re-read's, `cap-draft-outcome` reads T5's grant form, and focus is on the opener.
5. Skill grant on `translate`, with the re-read still restricted: the outcome is T7. With the POST rejected instead (no answer) and the same re-read, the outcome is T9's second form and the strip stays.
6. A 404 with detail `Skill not found: translate` gives T4's first form. No re-read is sent (the GET count stays 2), and focus stays on Apply. A 422 gives `Refused as malformed. Nothing changed.`. A 503 gives `Unavailable: skill_grant_store_unavailable. Nothing changed; Apply can be tried again.`, then a second Apply succeeds.
7. The POST rejects. A re-read showing a new restriction record gives T9's first form and closes the strip; in a second render, a re-read unchanged gives T9's second form and the strip stays, Apply enabled.
8. A 500 with a re-read unchanged gives `The ship answered HTTP 500, and a fresh read shows no change.`. The same 500 on the skill grant of `translate`, whose re-read still lists it restricted, gives the same sentence, not T7.
9. The fresh read shows `file_reader` with a second record: no POST, `cap-draft-stale` reads T1, Apply is `aria-disabled="true"`, and focus is on Discard.
10. The fresh read lacks `translate`: no POST, and `cap-draft-gone` reads T2. The strip is rendered after the mesh list (its row has gone; premise: no `cap-toggle-skill-translate` exists), and Discard is focused. Discard removes the strip, focuses the `Capabilities editor` region, and leaves no opener `aria-disabled`.
11. The fresh read rejects: T3, no POST, and focus on Apply.
12. With the fresh read held, rerender with `spock`. The strip is absent from Spock's first render. Releasing Kirk's read sends no POST, and Spock's rows are not Kirk's. Second run: with Kirk's fresh read held, rerender with `spock`, open a draft on Spock's row and move focus to its Apply; then release Kirk's read with a changed `file_reader` fingerprint. Focus stays on Spock's Apply, Spock's strip shows no message, and no POST is sent.
13. Two records of `file_writer` (grant write g3, restriction read g4) give two rows. `console.error` records no key warning in the editor or in inspect mode. The openers are `cap-toggle-tool-file_writer` and `cap-toggle-tool-file_writer-2`. Both drafts' Now read `Granted explicitly · write; Restricted · read`. After Apply, nothing changes before the re-read.
14. A 503 read shows "Capabilities: Unavailable. Retry the request."; Retry moves focus to the "Capabilities editor" region before the status unmounts, and reads again. Through the real `readCapabilities`, with `fetch` stubbed, a tool whose `name` is an object is a failed read with no render error.
15. Mesh `http_fetch` "Disable…": the Change line is `Disabled for this crew member` and What the ship does is W5. The POST body has `kind: "capability"` and `enabled: false`. A re-read with `granted: false` gives `Applied. The ship now reports: Disabled for this crew member.`.
16. With the POST held, rerender with `spock`. Answering Kirk's POST and re-read leaves Spock's rows and outcome line empty of Kirk's. Rerendering with `kirk` shows Kirk's outcome line.

### 6.5 `ui/src/components/personnel/__tests__/ServiceRecord.access.ad1312s4.test.tsx` (8; M2)
1. Vision `Off` for summary `agent_type: 'yeoman'`: "Grant…" opens `sr-vision-draft` with W7 naming `yeoman`. Apply sends a GET whose URL is exactly `/api/crew/<the summary's agent_id>/record` (asserted as a string), POST `{"enabled":true,"reason":"Captain granted ambient vision"}`, and a GET of the same URL; the state reads the re-read's value, and focus is on the opener.
2. Summary `agent_type: ''` gives W7B.
3. A fresh record with a different `vision_capable` sends no POST, and the draft is stale.
4. The store holds requests for `kirk` (one row), for `spock`, and for `system`, plus a feedback-only id for `kirk` and a feedback-only id for `spock` (each a valid feedback entry whose `outcome.request.agent_id` names its crew member). Premise: `capabilityDecisionFeedback` holds Spock's id. The section shows exactly two cards (Kirk's row and Kirk's feedback-only id), none for Spock's feedback-only id, and the header is R4.
5. No row for `kirk` with a `ready` resource gives R1. A `failed` resource gives `resourceMessage('failed')`. A stale resource appends R2. R3 is present in each.
6. A card retiring itself (its decision through the store, the card's own path) moves focus to the `Pending capability requests` region.
7. A record `trust: 0` gives `0%` and the caption P1. No `trust` gives `Not reported`.
8. Rerendering with `active={false}` removes an open vision draft during render.

### 6.6 `ui/src/components/personnel/__tests__/ToolCertifications.draft.ad1312s4.test.tsx` (6; M2)
Premise (review round 3): every certify draft below opens after the selected member's tools read has answered (a record row or `tool-cert-empty` renders). In 6.6-5's revoke-then-certify leg, the second member's read answers before its certify draft opens.
1. Certify `file_reader` at `write` opens `tool-cert-draft` with W9 (`write`), and a Now that lists the tool's records, with no POST. Apply sends GET tools, POST `{"tool_id":"file_reader","permission":"write","reason":"","is_restriction":false}`, GET tools; the form resets and focus is on `tool-grant-submit`.
2. Restrict mode gives W10, and the body has `"permission":"none"` and `"is_restriction":true`.
3. "Revoke" opens a revoke draft with W11, and no `tool-revoke-confirm-*` exists. Apply sends GET, DELETE `/api/crew/a1/tools/grant-1`, GET; the row is gone, and focus is on the `Tool qualifications` region. A `focusin` listener on the document, attached before Apply, records no focus on `tool-revoke-grant-1` after Apply was pressed, and its last record is the `Tool qualifications` region.
4. Revoke with `grant-1` absent from the fresh read gives T2 and no DELETE. The strip is rendered below the records list (premise: no `tool-revoke-grant-1` exists), and Discard is focused; Discard removes the strip and focuses the `Tool qualifications` region.
5. Choosing another crew member in "Crew member" removes the draft during render. A 400 `Invalid permission` gives `Refused: Invalid permission. Nothing changed.`. Late results: with a certify draft's re-read held, choose another crew member and type `audit` into the Reason field, then release the re-read: the Reason field still reads `audit`. With a revoke draft's fresh read held, choose another crew member, open a certify draft there and move focus to its Apply, then release the fresh read without `grant-1`: focus stays on that Apply and no DELETE is sent. (Review round 2.) With a revoke draft's fresh read held, choose another crew member, then release the fresh read still listing `grant-1` unchanged (its fingerprint matches the draft's `from`): no DELETE is sent (the identity check precedes the gone check and the DELETE, 4.6).
6. (Review round 2.) Leg 1: choose `a1` (its tools read answers with `grant-1`; premise: `tool-revoke-grant-1` renders), then choose `a2` with its read held: no `tool-cert-grant-1`, no `tool-revoke-grant-1` and no `tool-cert-empty` render while it is pending. (Review round 3.) With `a2`'s read still pending, a valid form (`file_reader`, `write`) submitted at `tool-grant-submit` shows `Tool qualifications were still loading. Try again.` in `tool-grant-error`, no `tool-cert-draft`, and no request beyond the held read. Releasing it renders `a2`'s rows. Leg 2: choose `a1` with its read (first) held, choose `a2` (answered at once), and choose `a1` again (second read held). Release the second read listing `grant-1`, open its revoke draft (premise: Discard is focused), and click the Reason field. Release the first read without `grant-1`: the strip renders below the records list (premise: no `tool-revoke-grant-1`), focus is still on the Reason field, and nothing was sent. Discard then focuses the `Tool qualifications` region.

### 6.7 `ui/src/components/personnel/__tests__/SkillManagement.reads.ad1312s4.test.tsx` (2; M2)
1. A 503 skills read shows `Skill records: Unavailable. Retry the request.` and not `No developmental skills.`; Retry reads again, and the rows render. An empty list shows `No developmental skills.`. A record with `proficiency: 'x'` is a failed read.
2. A failed registry read shows `Skill catalog: Request failed. Retry the request.`, and the pick is a `combobox` named "Skill to acquire". Through a real `Response`, a registry entry whose `skill_id` is a number is a failed read with the same status, never a render error; a valid entry renders as an option (premise).

### 6.8 `ui/src/components/personnel/__tests__/personnelRect.ad1312s4.test.ts` (3; M3a)
1. At 390 by 844, every mode gives `{ left: 0, top: 40, width: 390, height: 804, full: true, stacked: true }`.
2. At 1440 by 900, floating: `{ x: 2000, y: -50, w: 2000, h: 2000 }` gives left 0, top 40, width 1440, height 860. `NaN` members fall back to the default rectangle's (left 120, top 80). Docked gives left 920, width 520; maximized gives left 16, top 40, width 1408, height 844.
3. `stacked` is true just below `PERSONNEL_PANES_STACK_BELOW` and false at it.

### 6.9 `ui/src/components/personnel/__tests__/PersonnelLifecycle.ad1312s4.test.tsx` (7; M3a)
1. With an outside button focused, open Personnel; Escape on the console closes it (`personnelConsoleOpen` false), and focus is on that button. With the opener removed, focus is on a stub `#hxi-nav-crew`. Reopened from the outside button, pressing the header Close `IconButton` closes it, and after the close commits focus is on the outside button (the lifecycle's restore, 4.12 row 9).
2. Escape inside an open capability draft removes only the draft; a second Escape closes Personnel.
3. Tab reaches the header `IconButton`s, and Enter on "Dock Crew Personnel Console" docks. Roster rows are buttons, the selected one with `aria-current="true"`, and Enter selects. The view buttons carry `aria-pressed`.
4. Switching to the Tool Certs view, or selecting another crew member, removes an open draft, and nothing is sent.
5. At 390 by 844 with a stored rectangle: `probos.personnel.rect` keeps its bytes and the store's rectangle is unchanged after render. The console box is full width under the band, and the roster sits above the record.
6. With a draft open, close Personnel through the store and reopen it: no strip. The same in the Tool Certs view: with a `tool-cert-draft` open, close and reopen Personnel: no `tool-cert-draft`, and nothing was sent.
7. A `resize` from 390 to 1440 gives the stored left and top.

### 6.10 `ui/src/__tests__/MetricsLocker.lifecycle.ad1312s4.test.tsx` (4; M3a)
1. Metrics: Escape on the panel closes it and returns focus to the opener. A `keydown` Escape on `window`, with focus outside the panel, leaves it open (premise: it was open). Reopened, its Close `IconButton` closes it, and after the close commits focus is on the opener.
2. Metrics' Refresh and Close are buttons named N2, their style ends with the 24 px floors, and their header container's `style.flexWrap` is `wrap`.
3. Locker: Escape on the panel closes it with focus returned, and the root's `style.top` is `40px`. Reopened, its Close `IconButton` closes it, and after the close commits focus is on the opener.
4. Locker: a 503 catalog read shows `Locker catalog: Unavailable. Retry the request.`; Retry focuses the `Locker catalog` region and reads again. A tool whose `held_by` is `[3]` (the real `fetchCatalog`, with fetch stubbed) is a failed read, never a render error.

### 6.11 Cases appended at the end of existing files
1. `ui/src/components/ui/__tests__/formPrimitives.ad1312s3.test.tsx`, new last `describe('Textarea')` (M0): one `<textarea>` with no wrapper, `data-hxi-focus`, and hostile `minWidth`, `minHeight` and `boxSizing` overridden by the floors.
2. `ui/src/components/ui/__tests__/convertedAreas.guard.test.ts`, new last `describe('AD-1312 S4')` (M3b): `Object.keys(ADMIN_FILES).sort()` equals P1's 13 paths, each is in `CONVERTED`, and `crew/AccessDraft.tsx` is control-free. The premise: the scan flags `<input />` appended to a copy of `ToolCertifications.tsx`. Then `judge(CONVERTED, ALLOWLIST)` equals `{ violations: [], stale: [], ambiguous: [] }`.

### 6.12 `ui/src/components/profile/__tests__/ProfileHealth.ad1312s4.test.tsx` (7; M4)
1. With `trust: 0.62` and `trustHistory` of three values, Health has no `Trust` heading, no polyline and no `high`, `medium` or `low`. Rendered with `profileData={null}`, and with `isCrew: false`, Health renders no slider and no `cooldown-draft`, and `console.error` records nothing (premise: the crew profile renders the slider).
2. `ProfileInfoTab` (mounted as `ProfileInfoTab.volumeSlider.test.tsx` does) shows `profile-trust` `62%` and `profile-trust-caption` P1, after the Rank row.
3. The slider is named P2. One ArrowRight from 300 opens `cooldown-draft` (Now `5 min`, Change `5 min 30 s`), focus stays on the slider, and no PUT is sent.
4. Apply sends `GET /api/agent/<id>/profile` (answered with a valid profile whose `proactiveCooldown` is 300), then exactly one PUT with body `{"cooldown":330}`, in that order, and `onRefresh` is called once. The answer `{ cooldown: 330 }` gives C1.
5. Rerendering with `proactiveCooldown: 600` makes the draft stale (Apply `aria-disabled`). Discard puts the value back to 600's text and focuses the slider. A new draft and Escape on the slider discard it, `defaultPrevented`. Rerendered back at `proactiveCooldown: 300`, a new draft whose fresh profile read reports `proactiveCooldown: 600` sends no PUT, settles with `Now 10 min at the last Apply check; this draft was made from 5 min.`, focuses Discard and calls `onRefresh`; a fresh read that rejects gives T3 and no PUT. (Review round 2.) In that stale leg the parent's reload never reaches the tab: `onRefresh` is a mock that does not rerender (a held reload). Right after the settle, with `profileData` still at 300, Apply is `aria-disabled="true"` and `cooldown-draft-stale` reads `Now 10 min at the last Apply check; this draft was made from 5 min.` (review round 3). A second run rerenders, after `onRefresh`, with the same `profileData` object (a failed reload that kept the last profile): Apply is still `aria-disabled="true"`. A third run rerenders, after `onRefresh`, with `proactiveCooldown: 900`: Apply is still `aria-disabled="true"` and `cooldown-draft-stale` still reads the last-Apply-check text (review round 3).
6. A 400 gives T4's first form with the server detail. Rerendering with another `agent` removes the draft during render.
7. (Review round 2.) Open a draft at 330 and press Apply with the fresh profile read held, then unmount the tab (the room's tab switch unmounts it, `AgentProfilePanel.tsx:888`). Release the read answering `proactiveCooldown: 300`, which matches the draft's `from`: no PUT is sent, `onRefresh` is not called, and `console.error` records nothing (premise: the same steps without the unmount send the PUT, as 6.12-4 shows).

---

## 7. What jsdom proves and what only a browser proves

| Claim | jsdom (Vitest) | Browser (section 9) |
|---|---|---|
| Draft words, statuses, route bodies, refusal handling, identity | yes (6.1 to 6.7, 6.12) | no |
| Focus moves (strip, opener, region, lifecycle) | as `document.activeElement`; jsdom keeps focus on a disabled element (S3 X9), so `aria-disabled` is used | the keyboard walks E1 to E3 |
| Escape not leaking to the room or Personnel | `defaultPrevented` | E1, E3 |
| Personnel's box at 390, 768, 1440 and the band reachable | the numbers of `personnelRect` only (jsdom has no layout) | E1 (boxes, `elementFromPoint` on the band, no sideways scroll) |
| Native Tab order through the converted controls | no (jsdom does not do native Tab) | E1, E2 |

---

## 8. Hazards (S4's instance of each lesson of S3 sections 27 and 28)

| Hazard (where it was learned) | S4's instance | Pinned by |
|---|---|---|
| A flag set by a request that fires later, after its reason has gone (E-M3b-1) | `applying` and `message` live in the draft's state object; a foreign or closed draft is cleared during render in the hook; settles compare the draft by reference; an unmounted host's draft is no longer current (review round 2) | 6.3-1, 6.3-2, 6.3-4, 6.3-7, 6.12-7; rows H1, H2, H6, H7, H11 |
| A mutation anchor that occurs twice | every `old` of section 14 is checked with `grep -c -F` before the run (section 14, rule 1) | M4 |
| A row naming a case that cannot kill it | each row names a case that asserts the value its mutant changes | section 14 |
| A count of one kind compared with another | 6.4-13 compares openers with records of one tool, not tools with rows | 6.4-13 |
| A deliveries count that ignores a joined read | the GET counts of 6.4-6 count the editor's first read plus the fresh read | 6.4-6 |
| A focus drop after a press that unmounts its own button | 4.12 rows 2, 6, 7; revoke's opener disappears (`focusRegion`); a gone row's strip moves after the list (4.3) and takes focus only from `body` (review round 2); focus on `body` at finish | 6.3-3, 6.3-6, 6.4-3, 6.4-10, 6.6-3, 6.6-4, 6.6-6, 6.4-14 |
| A host close that leaves an inner layer open | a closed Personnel ends the draft (`active`), in the record and in Tool Certifications | 6.3-2, 6.9-6 |
| Totals mixing named cases with runtime tests | 76 named and 88 runtime are counted separately | section 6 |
| A browser-template copy that omits `AppState` members the app reads | the S4 spec's `AppState` names the members it reads: `connected`, `agents`, `bridgeOpen`, `personnelConsoleOpen`, `behavioralMetricsOpen`, `shipsLockerOpen`, `openAgentProfile`, `openPersonnelConsole`, `openBehavioralMetrics`; its `AppWindow.__store` declares `getState` and `setState` (the store itself is exposed, `useStore.ts:4348`) | M4's review |
| A "24 by 24" claim custom panels contradict | S4 claims the floors only for the converted controls; `ClinicalPanel` is excluded (F205) and `ProfileInfoTab`'s own fields are not scanned | section 0, section 12 |
| A store a new test mounts but does not restore | section 6's preamble lists them | each file's `afterEach` |
| A plain object where the code reads a `Response` | new cases use `new Response(…)`; old stubs that are plain objects keep working because `classifyResourceResponse` reads `status`, `ok` and `json()` only (`resourceState.ts:62-85`) | section 6 |
| A pin whose second leg cannot fail | each negative has a premise (6.2-1, 6.10-1, 6.11-2, 6.12-1) | section 6 |
| A comment claiming more than the code keeps | `CapabilityPanel.tsx:9-12` and `ServiceRecord.tsx:251-255` comments are rewritten | M1, M2 review |
| The denied-read list not required empty (F200) | the S4 spec's `afterEach` requires `deniedHttp` empty and no write delivered or denied | section 9 |
| A `?raw` test pinning the defect | P1 moves the strip path and widens the import pattern; no line is deleted | P1 |
| Drop points enumerated only for failure | "what discards a correct result?" a late fresh read for another crew member (identity setters, and the identity check before any focus move); a finish for a replaced draft (records the outcome, focuses nothing, resets no form) | 6.4-12, 6.4-16, 6.3-4, 6.6-5 |

---

## 9. The browser spec (`ui/e2e/ad1312s4-administration.spec.ts`)

Config `ui/playwright.ad1312s4.config.ts` and `ui/vite.ad1312s4.config.ts`, copies of S3's with `PROBOS_AD1312S4_PORT`, default **5223**, `testMatch: 'ad1312s4-administration.spec.ts'`, `outputDir: './test-results/ad1312s4'`, projects `w390`, `w768`, `w1440`.

**Setup** (a local copy of `ad1312s3-settings.spec.ts`): `assetPaths`, `missingDependencyFiles` and the warm-up `beforeAll`; `attachJson` and `reportOnly`; the `beforeEach` with `installIssue1369Isolation` (agents `EZRI`, `KIRA`) and `hxi_seen_intro`; `nav`, `navigateToggle`, `boxOf`, `overflowing`, `tabUntilFocused` and `settle`. It differs in four places. The `AppState` interface names the members of section 8's row. The fixtures add every read the walks make: roster, record, tools, standing orders, capabilities, skills, skill registry, actionable requests with one request for Ezri, behavioral metrics and history, tools catalog, packs, Ezri's profile with `proactiveCooldown: 300`, and `GET /api/system/services` answered `{ services: [] }` (expanding Engineering mounts `useServiceStatus`, which reads it, `useServiceStatus.ts:51,105`; `{ services: [] }` passes its validator, `:58-62`, and is the answer `ad1202-bridge-stations.spec.ts:102` gives; S3's spec has no such fixture). The Settings locators are not copied. **`afterEach` asserts `escapedHttp`, `escapedSockets`, `browserErrors` and `deniedHttp` all `toEqual([])`, and that no `POST`, `PUT`, `PATCH` or `DELETE` was delivered or denied.** The write assertion is exhaustive over HTTP, which is how every write in S4 travels. Each test also asserts its anchor read was delivered.

Each of E1 and E2 has two parts (**changed in review round 1**). The station actions open their surface and leave the Bridge open (`stations.tsx:129-132,182-183`), and the open Bridge's panel covers its own launcher in the band (measurement section 5, `:164`) and, by reading, the docked Personnel header beneath it. So the keyboard and focus-return checks run with the Bridge open, and the geometry, band and header-control checks run after the Bridge is closed: Escape with focus on a station action closes the Bridge (`BridgeShell.ad1202.test.tsx:219`), and `bridgeOpen` must then read false.

- **E1 Personnel.** *Part A, Bridge open:* open the Bridge, Tab to the Personnel station action and press Enter. Personnel opens. Tab to Ezri's roster row and press Enter. Tab to the capability opener of the restricted skill and press Enter: the strip opens and focus is on Discard. Escape: the strip is gone, focus is on the opener, and Personnel is still open. Escape again: Personnel closes and focus is on the station action. *Part B, Bridge closed:* Escape closes the Bridge; reopen Personnel with `__store.getState().openPersonnelConsole(EZRI.id)`. At `w390` its box is full width under the band, from top 40, and at `w768` and `w1440` it lies inside the window below the band. `overflowing(page)` is empty. Every band item is reachable by `elementFromPoint`. At every width the Dock (or Undock) and Close header controls are in view and reachable by `elementFromPoint`, and are at least 24 by 24. The stacked layout at `w390` and the docked stack at `w1440` (after pressing Dock) are asserted as the roster box ending above the record box. With the restricted skill's strip open (its opener focused and Enter pressed), the strip's box lies inside the record pane horizontally. Report-only: each box, compared with the report's section 3 cells.
- **E2 Metrics and the Locker.** *Part A, Bridge open:* open each from its station by keyboard: focus moves into the window. Escape closes it, and focus returns to the station action. *Part B, Bridge closed:* Escape closes the Bridge. Open the Locker with `__store.setState({ shipsLockerOpen: true })`: every band item is reachable by `elementFromPoint`; close it with Escape. Open Metrics with `__store.getState().openBehavioralMetrics()`: at every width its Close and Refresh are reachable by `elementFromPoint` and lie inside the Metrics window's box (at `w390` today they lie outside it, report section 5).
- **E3 Cooldown.** Open Ezri's profile, then the Health tab. Tab to the slider and press ArrowRight: the strip appears, focus stays on the slider, and no PUT is delivered or denied (also covered by `afterEach`). Escape: the strip goes, the slider reads `5 min`, and the room is still open.

Before the first run, M4 checks that no process listens on port 5223 (no tracked UI file names it, section 25 row 41, but listener availability was not checked while drafting) and records the command and its output in section 28. Run: `npx playwright test -c playwright.ad1312s4.config.ts` (9 runs). The specs that observe moved things rerun unchanged: `ad1312s1a-crew`, `ad1312s1b-records`, `ad1202-bridge-shell` and `ad1312s3-settings` (section 18 item 3).

---

## 10. Proof that nothing else moved

- `git diff --stat e85f6a4b0 -- src/ config/ scripts/` (from the build worktree root) is empty.
- No storage key in production code: `git diff e85f6a4b0 -- ui/src ":(glob,exclude)ui/src/**/*.test.*" | grep -E "^\+.*(setItem|getItem|removeItem)\("` finds no line. The pathspec excludes every test file (all of S4's end in `.test.ts` or `.test.tsx`), because 6.9-5 seeds and reads `probos.personnel.rect` (**changed in review round 1**; the pathspec was run at the base and is accepted by git, section 25 row 68).
- Routes, methods, bodies and reason strings: 6.4-4, 6.4-15, 6.5-1, 6.6-1, 6.6-3 and 6.12-4 assert each byte for byte. In production code, `git diff e85f6a4b0 -- ui/src ":(glob,exclude)ui/src/**/*.test.*" | grep -E "^[-+].*(Captain (enabled|disabled) capability|Captain (granted|revoked) ambient vision)"` shows each reason line removed only where it is re-added unchanged (the new tests' exact-body assertions add those strings, so test files are excluded).
- Settings' strip DOM: the Settings suites pass unchanged (section 18 item 2).

---

## 11. What does not change (do not build)

- No backend file, route, response, audit event or grant semantics: #2146, F202 and F206 are main-lane.
- `SkillManagement`'s, `RolePicker`'s, `StandingOrders`' and `SkillLibrary`'s writes; the room's vision button (F208); `ClinicalPanel` (F205); `ProfileServiceTab` (inspect-only, P-D2).
- `CapabilityRequestCard`, the decide route, the approval polling, and the Bridge's and chat's request surfaces.
- `useOverlayLifecycle`, `Button`, `IconButton`, `Disclosure`, `Range`, `Input`, `Select`, `Field`, `ResourceStatus`, `resourceState.ts`.
- Settings' behaviour; Personnel's drag, resize and stored keys; the band; the host's slot rule.

---

## 12. Data honesty

- Every "What the ship does" sentence is the route's behaviour with its evidence (4.13). None says Off blocks a tool, and none says On lifts a skill restriction.
- No effective tool permission is shown or inferred (S4-D14): the route does not report it (F164), and its order after a restart is not guaranteed (F207).
- Vision and cooldown say "Source not reported". No route reports either source (Absence 1).
- Trust is "reported" and captioned; no verdict word.
- The requests section says what its filter leaves out (R3).
- A write outside the refusal table is never called refused: it is re-read and reported (T9, T10, C4, C5).
- Not claimed: screen readers, touch, Safari and Firefox; dragging (the measurement did not drag); the stacked layout's numbers beyond the arithmetic of S4-D11 until E1 runs.

---

## 13. Milestones (each a bounded Builder delegation, at most about 150 tool calls)

Focused gate after each, from `ui/`: `npx vitest run <the milestone's files and the files of its pins>`, then `npx tsc -b`. M0 also checks that the base is `e85f6a4b0` (`git rev-parse HEAD`), and that `git status --short` lists only this contract.

| M | What | Files | Cases |
|---|---|---|---|
| M0 | **First: check the constants against the report.** Read the measurement's sections 3 and 4 and confirm S4-D11's offsets (record pane = box − 262 px floating and maximized, box − 261 px docked; section = pane − 48 px) in the floating, docked and maximized cells. A difference of more than 2 px is a hard stop for the Architect, not a silent change. Then build the strip, the pure module, the hook, the Textarea, `personnelRect.ts`'s constants and P1's strip path. | `ui/ConfirmStrip.tsx`, `settings/SettingsPanel.tsx`, `settings/SettingsSidebar.tsx`, `crew/accessDraft.ts`, `crew/AccessDraft.tsx`, `ui/Textarea.tsx`, `personnelRect.ts` (constants only), guard | 6.1, 6.2, 6.3, 6.11-1 (22) |
| M1 | The capability editor | `profile/CapabilityPanel.tsx`, P2, P3 | 6.4 (16) |
| M2 | Vision, requests, trust row, Tool Certifications, Skill records | `ServiceRecord.tsx`, `crew/TrustReading.ts`, `ToolCertifications.tsx`, `SkillManagement.tsx`, P4 to P6 | 6.5, 6.6, 6.7 (16) |
| M3a | Personnel's lifecycle, controls and box; Metrics; the Locker | `CrewPersonnelConsole.tsx` (including `active={open}` to `ServiceRecord` and `ToolCertifications`), `personnelRect.ts`, `useStore.ts`, `BehavioralMetricsPanel.tsx`, `ShipsLockerPanel.tsx`, P7 | 6.8, 6.9, 6.10 (14) |
| M3b | Fields, buttons, guard | `SkillLibrary.tsx`, `StandingOrders.tsx`, `RolePicker.tsx`, `SkillCoverage.tsx`, `ToolCertifications.tsx` (fields), `SkillManagement.tsx` (select), `ProfileHealthTab.tsx` (the native range becomes `Range`, named P2, with today's write handler; D-R9), guard (P1 admin files) | 6.11-2 (1) |
| M4 | Profile; browser spec; campaign; documents | `ProfileHealthTab.tsx` (Trust removed; the cooldown draft and its fresh read), `ProfileInfoTab.tsx`, the spec and its config pair, section 17's documents | 6.12 (7) |

Total 76 (22 + 16 + 16 + 14 + 1 + 7). The consolidated focused run on the frozen candidate is every file of section 6 plus the pins' files and the Settings suites (`ui/src/components/settings/__tests__/`).

---

## 14. Mutation table: exact edits (written now; run once against the final tree; that run is the campaign of record)

**Rules.**
1. Each row is one edit of one file: the anchor (one line quoted from section 4, or from the base file for an unchanged line), `old` (a substring of it), `new`, and the case that must fail. Before the first row, M4 checks each anchor against the built file and counts `old` with `grep -c -F`, which must give exactly 1 in that file. A row whose built line departs from section 4 has its anchor re-derived, and the departure is recorded in section 28. No row is skipped.
2. Each part's command runs its baseline first, and the baseline must pass. The file is compared with its original after every row.
3. Each kill is confirmed by the **name of the failing test**, which must be the row's case.
4. The campaign records the base tree and each mutated file's sha256, and lists which rows to rerun if a file differs. A Builder whose files match does not repeat it.
5. Probe ids are qualified by part: S4A, S4B, S4C, S4D, S4E (browser).

**Survivors.** Three classes are possible: **(1) equivalent** (recorded with evidence); **(2) missing pin** (a new case appended at the end of its file, numbered after that file's last case, and the row rerun against it); **(3) killed only by a wider selection of existing tests** (recorded under "Not pins" with the killing test; no new case). **Expected survivors: none.** The access filter that would make H1 equivalent was not added (4.3 returns `access` unfiltered).

**Part commands** (from `ui/`):
- S4A: `npx vitest run src/components/crew/__tests__/accessDraft.ad1312s4.test.ts src/components/ui/__tests__/ConfirmStrip.ad1312s4.test.tsx src/components/crew/__tests__/useAccessDraft.ad1312s4.test.tsx src/components/settings/__tests__`
- S4B: `npx vitest run src/components/profile/__tests__/CapabilityPanel.draft.ad1312s4.test.tsx src/components/profile/__tests__/CapabilityPanel.test.tsx src/components/profile/__tests__/CapabilityPanel.inspect.ad1312s1a.test.tsx`
- S4C: `npx vitest run src/components/personnel/__tests__/ServiceRecord.access.ad1312s4.test.tsx src/components/personnel/__tests__/ToolCertifications.draft.ad1312s4.test.tsx src/components/personnel/__tests__/SkillManagement.reads.ad1312s4.test.tsx src/components/profile/__tests__/ProfileHealth.ad1312s4.test.tsx`
- S4D: `npx vitest run src/components/personnel/__tests__/personnelRect.ad1312s4.test.ts src/components/personnel/__tests__/PersonnelLifecycle.ad1312s4.test.tsx src/__tests__/MetricsLocker.lifecycle.ad1312s4.test.tsx src/components/ui/__tests__/convertedAreas.guard.test.ts`
- S4E: the S4 spec at all three projects, per row.

| # | File (under `ui/src/components/`) | Anchor line (verbatim, trimmed) | `old` | `new` | Must fail |
|---|---|---|---|---|---|
| S1 | `ui/ConfirmStrip.tsx` | `if (!pending) onCancel();` | `if (!pending) onCancel();` | `onCancel();` | 6.2-2 |
| S2 | `ui/ConfirmStrip.tsx` | `const confirm = (): void => { if (!confirmDisabled) onConfirm(); };` | `if (!confirmDisabled) onConfirm();` | `onConfirm();` | 6.2-3 |
| S3 | `ui/ConfirmStrip.tsx` | `<Button data-testid={`${testId}-confirm`} pending={pending} aria-disabled={confirmDisabled \|\| undefined} onClick={confirm} style={STRIP_BUTTON}>{confirmLabel}</Button>` | `aria-disabled={confirmDisabled \|\| undefined} ` | `` | 6.2-3 |
| S4 | `ui/ConfirmStrip.tsx` | `useLayoutEffect(() => { if (focusCancelOnMount) cancel.current?.focus(); }, []);` | `if (focusCancelOnMount) ` | `` | 6.2-4 |
| S5 | `ui/ConfirmStrip.tsx` | `{status !== undefined && <span role="status">{status ?? ''}</span>}` | `status !== undefined &&` | `status &&` | 6.2-4 |
| S6 | `ui/ConfirmStrip.tsx` | `<Button ref={cancel} data-testid={`${testId}-cancel`} pending={pending} onClick={onCancel} style={STRIP_BUTTON}>{cancelLabel}</Button>` | `pending={pending} onClick={onCancel}` | `onClick={onCancel}` | 6.2-2 |
| P1 | `crew/accessDraft.ts` | `if (draft.agentId !== agentId) return 'foreign';` | `if (draft.agentId !== agentId) return 'foreign';` | `` | 6.1-4 |
| P2 | `crew/accessDraft.ts` | `return current === draft.from ? 'open' : 'stale';` | `current === draft.from ? 'open' : 'stale'` | `'open'` | 6.1-4 |
| P3 | `crew/accessDraft.ts` | `const records = rows.filter(row => row.id === toolId);` (in `toolFingerprint`) | `rows.filter(row => row.id === toolId)` | `rows.filter(() => true)` | 6.1-5 |
| P4 | `crew/accessDraft.ts` | ``return records.map(row => `${row.grant_id ?? ''}:${row.source}:${row.permission ?? ''}:${String(row.granted)}`).join('\|');`` | `:${row.permission ?? ''}` | `` | 6.1-5 |
| P5 | `crew/accessDraft.ts` | ``const key = typeof row.grant_id === 'string' && row.grant_id !== '' ? row.grant_id : `${row.id}#${occurrence}`;`` | `typeof row.grant_id === 'string' && row.grant_id !== ''` | `false` | 6.1-10 |
| P6 | `crew/accessDraft.ts` | `case 404: return `Refused: ${why}. Nothing changed.`;` | `case 404: ` | `case 4040: ` | 6.1-6 |
| P7 | `crew/accessDraft.ts` | `case 503: return `Unavailable: ${why}. Nothing changed; Apply can be tried again.`;` | `case 503: ` | `case 5030: ` | 6.1-6 |
| P8 | `crew/accessDraft.ts` | `const detail = typeof raw === 'string' ? raw : null;` | `typeof raw === 'string' ? raw : null` | `raw === undefined ? null : String(raw)` | 6.1-6 |
| P9 | `crew/accessDraft.ts` | `return fresh.some(row => row.granted === enabled && row.permission === 'read') ? 'applied' : 'unchanged';` | ` && row.permission === 'read'` | `` | 6.1-7 |
| P10 | `crew/accessDraft.ts` | `return kind === 'skill' && enabled ? 'inert' : 'unchanged';` | `kind === 'skill' && enabled ? 'inert' : 'unchanged'` | `'unchanged'` | 6.1-8 |
| P11 | `crew/accessDraft.ts` | `case 'tool': return draft.enabled ? W2_TOOL_GRANT : W1_TOOL_RESTRICT;` | `W2_TOOL_GRANT : W1_TOOL_RESTRICT` | `W1_TOOL_RESTRICT : W2_TOOL_GRANT` | 6.1-1 |
| P12 | `crew/accessDraft.ts` | the `case 'vision':` line of `shipDoes` | `draft.agentType ?` | `false ?` | 6.1-2 |
| P13 | `crew/accessDraft.ts` | `return rest === 0 ? `${minutes} min` : `${minutes} min ${rest} s`;` | `rest === 0 ?` | `true ?` | 6.1-9 |
| P14 | `crew/accessDraft.ts` | `return after.some(cert => cert.grant_id === grantId) ? 'unchanged' : 'applied';` | `'unchanged' : 'applied'` | `'applied' : 'unchanged'` | 6.1-7 |
| H1 | `crew/AccessDraft.tsx` | `if (access !== null && (!active \|\| access.draft.agentId !== agentId)) setAccess(null);` | the whole line | `` | 6.3-1 |
| H2 | `crew/AccessDraft.tsx` | as H1 | `!active \|\| ` | `` | 6.3-2 |
| H3 | `crew/AccessDraft.tsx` | `if (live !== null && live.draft.rowKey !== draft.rowKey) return;` (in `toggle`) | `if (live !== null && live.draft.rowKey !== draft.rowKey) return;` | `` | 6.3-3 |
| H4 | `crew/AccessDraft.tsx` | `if (live === null \|\| live.applying) return;` (in `discard`) | `if (live === null \|\| live.applying) return;` | `if (live === null) return;` | 6.3-5 |
| H5 | `crew/AccessDraft.tsx` | `focusOpener(live.draft.rowKey);` | `focusOpener(live.draft.rowKey);` | `` | 6.3-3 |
| H6 | `crew/AccessDraft.tsx` | `if (current.current?.draft !== draft) return;` | the whole line | `` | 6.3-4 |
| H7 | `crew/AccessDraft.tsx` | `setAccess(live => (live !== null && live.draft === draft ? { ...live, applying: false, message } : live));` | ` && live.draft === draft ? { ...live, applying: false, message }` | ` ? { ...live, applying: false, message }` | 6.3-4 |
| H8 | `crew/AccessDraft.tsx` | `if (live === null \|\| live.draft !== draft \|\| live.applying) return false;` | ` \|\| live.applying) return false;` | `) return false;` | 6.3-5 |
| H9 | `crew/AccessDraft.tsx` | `outcome: outcome !== null && outcome.agentId === agentId ? outcome.text : null,` | ` && outcome.agentId === agentId` | `` | 6.4-16 |
| H10 | `crew/AccessDraft.tsx` | the `confirmDisabled={status !== 'open'}` prop of `AccessDraftStrip` | `status !== 'open'` | `false` | 6.4-9 |
| H11 | `crew/AccessDraft.tsx` | `useLayoutEffect(() => () => { current.current = null; }, []);` | `{ current.current = null; }` | `{}` | 6.3-7 |
| H12 | `crew/AccessDraft.tsx` | `useLayoutEffect(() => { if (relocated && (document.activeElement === null \|\| document.activeElement === document.body)) host.discardRef.current?.focus(); }, []);` | `(document.activeElement === null \|\| document.activeElement === document.body)` | `true` | 6.6-6 |
| C1 | `profile/CapabilityPanel.tsx` | `if (fingerprintIn(draft, before) !== draft.from) {` | `fingerprintIn(draft, before) !== draft.from` | `false` | 6.4-9 |
| C2 | `profile/CapabilityPanel.tsx` | `if (!host.isCurrent(draft)) return;` | the whole line | `` | 6.4-12 |
| C3 | `profile/CapabilityPanel.tsx` | `const refusal = answer === null ? null : refusalMessage(answer);` | `answer === null ? null : refusalMessage(answer)` | `null` | 6.4-6 |
| C4 | `profile/CapabilityPanel.tsx` | `if (via !== 'answer' && confirmIn(draft, before, after) !== 'applied') host.settle(draft, text);` | `via !== 'answer' && ` | `false && ` | 6.4-7 |
| C5 | `profile/CapabilityPanel.tsx` | `showRows(draft.agentId, before);` | the whole line | `` | 6.4-9 |
| C6 | `profile/CapabilityPanel.tsx` | `const showRows = (identity: string, data: CapabilitiesResponse): void => setRead(previous => (previous.identity === identity ? readyRead(identity, data) : previous));` | `previous.identity === identity ?` | `true ?` | 6.4-16 |
| C7 | `profile/CapabilityPanel.tsx` | `tools.map((c, index) => <Fragment key={toolIds[index].key}>{toolRow(c, toolIds[index])}</Fragment>)` | `key={toolIds[index].key}` | `key={c.id}` | 6.4-13 |
| C8 | `profile/CapabilityPanel.tsx` | `tools.map((c, index) => <CapabilityInspectRow key={inspectToolIds[index].key} cap={c} kind="tool" />)` | `key={inspectToolIds[index].key}` | `key={c.id}` | 6.4-13 |
| C9 | `profile/CapabilityPanel.tsx` | the tool and skill opener's `aria-disabled={blocked ? true : undefined}` | `blocked ? true : undefined` | `undefined` | 6.4-1 |
| C10 | `profile/CapabilityPanel.tsx` | the tool and skill opener's `data-access-opener={rowKey}` | `data-access-opener={rowKey}` | `data-x={rowKey}` | 6.4-3 |
| C11 | `profile/CapabilityPanel.tsx` | `reason: enabled ? 'Captain enabled capability' : 'Captain disabled capability',` | `'Captain enabled capability'` | `'Captain enabled'` | 6.4-4 |
| R1 | `personnel/ServiceRecord.tsx` | `const rows = (resource.data?.requests.filter(isCapabilityRequestView) ?? []).filter(row => row.agent_id === agentId);` | `.filter(row => row.agent_id === agentId)` | `` | 6.5-4 |
| R2 | `personnel/ServiceRecord.tsx` | the `ids` line | ` && entry.outcome.request.agent_id === agentId` | `` | 6.5-4 |
| R3 | `personnel/ServiceRecord.tsx` | `onRetired={() => regionRef.current?.focus()}` | `regionRef.current?.focus()` | `undefined` | 6.5-6 |
| R4 | `crew/TrustReading.ts` | `if (score !== null) return `${Math.round(score * 100)}%`;` | `score !== null` | `score` | 6.5-7 |
| R5 | `personnel/ServiceRecord.tsx` | `reason: next ? 'Captain granted ambient vision' : 'Captain revoked ambient vision',` | `'Captain granted ambient vision'` | `'Captain granted'` | 6.5-1 |
| T1 | `personnel/ToolCertifications.tsx` | `permission: draft.isRestriction ? 'none' : draft.permission,` | `draft.isRestriction ? 'none' : draft.permission` | `draft.permission` | 6.6-2 |
| T2 | `personnel/ToolCertifications.tsx` | `if (reset) setGrant(EMPTY_GRANT);` | `if (reset) setGrant(EMPTY_GRANT);` | `` | 6.6-1 |
| T3 | `personnel/ToolCertifications.tsx` | `if (reset) setGrant(EMPTY_GRANT);` | `if (reset) ` | `` | 6.6-5 |
| T4 | `personnel/ToolCertifications.tsx` | `const certifications = certs.agentId === selectedAgentId ? certs.rows : null;` | `certs.agentId === selectedAgentId ? certs.rows : null` | `certs.rows` | 6.6-6 |
| T5 | `personnel/ToolCertifications.tsx` | `if (!host.isCurrent(draft)) return; // revoke: before the gone check and the DELETE` | `if (!host.isCurrent(draft)) return; // revoke` | `// revoke` | 6.6-5 |
| T6 | `personnel/ToolCertifications.tsx` | `if (certifications === null) { setGrantError('Tool qualifications were still loading. Try again.'); return; }` (review round 3) | `if (certifications === null) { setGrantError('Tool qualifications were still loading. Try again.'); return; }` | `` | 6.6-6 (leg 1: no message in `tool-grant-error`; the mutant also reaches `certFingerprint(null, …)`, which throws, so no draft opens either way) |
| Q1 | `personnel/personnelRect.ts` | `if (innerWidth < PERSONNEL_FULL_BELOW) return placed(0, TOP_BAND_BOTTOM, innerWidth, usable, true);` | `innerWidth < PERSONNEL_FULL_BELOW` | `false` | 6.8-1 |
| Q2 | `personnel/personnelRect.ts` | `const top = clamp(finite(stored.y, PERSONNEL_DEFAULT_RECT.y), TOP_BAND_BOTTOM, innerHeight - height);` | `TOP_BAND_BOTTOM, innerHeight - height` | `0, innerHeight - height` | 6.8-2 |
| Q3 | `personnel/personnelRect.ts` | `const width = Math.min(finite(stored.w, PERSONNEL_DEFAULT_RECT.w), innerWidth);` | `finite(stored.w, PERSONNEL_DEFAULT_RECT.w)` | `stored.w` | 6.8-2 |
| Q4 | `personnel/personnelRect.ts` | `{ left, top, width, height, full, stacked: width < PERSONNEL_PANES_STACK_BELOW }` | `width < PERSONNEL_PANES_STACK_BELOW` | `false` | 6.8-3 |
| L1 | `personnel/CrewPersonnelConsole.tsx` | `onKeyDown={lifecycle.onKeyDown}` | `onKeyDown={lifecycle.onKeyDown}` | `` | 6.9-1 |
| L2 | `personnel/CrewPersonnelConsole.tsx` | `fallbackFocus: () => navFocusTarget('crew'),` | `navFocusTarget('crew')` | `null` | 6.9-1 |
| L3 | `personnel/CrewPersonnelConsole.tsx` | `<ServiceRecord agentId={selected.agent_id} summary={selected} active={open} />` | ` summary={selected} active={open}` | ` summary={selected}` | 6.9-6 |
| L4 | `personnel/CrewPersonnelConsole.tsx` | the roster row's `aria-current={isSel ? 'true' : undefined}` | `isSel ? 'true' : undefined` | `undefined` | 6.9-3 |
| M1 | `BehavioralMetricsPanel.tsx` | `onKeyDown={lifecycle.onKeyDown}` | `onKeyDown={lifecycle.onKeyDown}` | `` | 6.10-1 |
| M5 | `BehavioralMetricsPanel.tsx` | `display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', rowGap: 6,` | ` flexWrap: 'wrap',` | `` | 6.10-2 |
| M2 | `bridge/ShipsLockerPanel.tsx` | `position: 'fixed', top: TOP_BAND_BOTTOM, left: 0, right: 0, bottom: 0, zIndex: 30, background: 'rgba(6,6,12,0.94)',` | `top: TOP_BAND_BOTTOM` | `top: 0` | 6.10-3 |
| M3 | `bridge/ShipsLockerPanel.tsx` | the `held_by` member check of `isCatalogBody` for tools | the check | `true` | 6.10-4 |
| M4 | `bridge/ShipsLockerPanel.tsx` | `onRetry={() => { catalogRef.current?.focus(); setCatalogAttempt(n => n + 1); }}` | `catalogRef.current?.focus(); ` | `` | 6.10-4 |
| K1 | `personnel/SkillManagement.tsx` | the `proficiency` check of `isSkillsPayload` | `Number.isFinite(` the member `)` | `true` | 6.7-1 |
| E1 | `profile/ProfileHealthTab.tsx` | `event.preventDefault();` (in `onRangeKeyDown`) | `event.preventDefault();` | `` | 6.12-5 |
| E2 | `profile/ProfileHealthTab.tsx` | the PUT's `body: JSON.stringify({ cooldown: draft.seconds })` | `JSON.stringify({ cooldown: draft.seconds })` | `JSON.stringify({ cooldown: draft.seconds + 30 })` | 6.12-4 |
| E3 | `profile/ProfileHealthTab.tsx` | the strip's `status={draftStatus(draft, agent.id, currentCooldown === null ? null : String(currentCooldown))}` (review round 2) | `draftStatus(draft, agent.id, currentCooldown === null ? null : String(currentCooldown))` | `draftStatus(draft, agent.id, draft.from)` | 6.12-5 |
| E4 | `profile/ProfileHealthTab.tsx` | the strip's `focusDiscardOnMount={false}` | `{false}` | `{true}` | 6.12-3 |
| E5 | `profile/ProfileHealthTab.tsx` | `if (String(fresh.proactiveCooldown) !== draft.from) {` | `String(fresh.proactiveCooldown) !== draft.from` | `false` | 6.12-5 |
| E6 | `profile/ProfileHealthTab.tsx` | `setFound({ draft, value: fresh.proactiveCooldown });` | `setFound({ draft, value: fresh.proactiveCooldown });` | `` | 6.12-5 |
| G1 | `ui/__tests__/convertedAreas.guard.test.ts` | `const SHARED_CONTROL_IMPORT = /from\s+['"](?:\.{1,2}\/ui\/\|\.\/)(?:Button\|IconButton\|Disclosure\|Toggle\|Field\|Input\|Select\|Range\|Textarea)['"]/;` | `\|\.\/` | `` | the `it.each` row "ui/ConfirmStrip.tsx still imports a shared control…" |
| B1 | (browser) `personnel/CrewPersonnelConsole.tsx` | as L1 | as L1 | as L1 | E1, all projects |
| B2 | (browser) `personnel/personnelRect.ts` | as Q1 | as Q1 | as Q1 | E1 at `w390` |
| B3 | (browser) `profile/ProfileHealthTab.tsx` | as E4 | as E4 | as E4 | E3 |
| B4 | (browser) `bridge/ShipsLockerPanel.tsx` | as M2 | as M2 | as M2 | E2, all projects |
| B5 | (browser) `BehavioralMetricsPanel.tsx` | as M5 | as M5 | as M5 | E2 at `w390` |

Anchor rows written as "the X prop" or "the X check" (C9, C10, L4, M3, K1, E2, E3, E4, H10, P12, R2; E2 and E3 quote their exact `old` since review round 1) have their exact built line quoted by M4 before the run, with `grep -c -F` giving 1. A line that occurs more than once (for example C9 in two openers) is disambiguated by mutating one site per row and naming the site; section 28 records the split.

---

## 15. Section audit (the Builder fills the evidence column)

| Section | Built (commit) | Evidence (file:line, case) |
|---|---|---|
| 4.1 ConfirmStrip | | |
| 4.2 accessDraft.ts | | |
| 4.3 AccessDraft.tsx | | |
| 4.4 CapabilityPanel | | |
| 4.5 ServiceRecord | | |
| 4.6 ToolCertifications | | |
| 4.7 SkillManagement | | |
| 4.8 Profile | | |
| 4.9 Personnel | | |
| 4.10 Metrics, Locker | | |
| 4.11 Fields, buttons, guard | | |
| 9 Browser spec | | |
| 14 Campaign | | |
| 17 Tracking | | |

---

## 16. Dependencies

- Nothing must merge first. S3 (`Input`, `Select`, `Range`, the strip, E-M3b-1), S1a and S1b (`ResourceStatus`, `requestResource`, `provenanceWord`, the record validators) and AD-1202 (`Button`, `IconButton`, `Disclosure`, `useOverlayLifecycle`, the guard) are in the base.
- S4 does not wait for #2146 (F201). When #2146 lands, W1, W2, W4, T5 and T7 must be revisited; the main-lane fix's contract should name them (section 22, F201).
- The gate, the PR and the merge follow `.github/agents/orchestrator.agent.md` (**Gate, Batch and Push**, **Selected gate**, **Nightly merge freeze**).

---

## 17. Tracking

**`PROGRESS.md`** (newest first, at the top):

```markdown
**AD-1312 slice 4 (2026-MM-DD), #1366 -- Administration in context; UI only.**
- Personnel's tool, skill and mesh-capability rows, ambient vision and tool certifications open a one-change draft (crew member, item, now, change, source, what the ship does) with Apply and Discard; Apply reads fresh, writes once with today's route, body and reason, and reads again; no optimistic change. The profile's cooldown slider drafts too, reads the profile fresh, and sends one PUT.
- The drafts state what the server does today: a tool's restriction is at read and does not by itself block (#2146), a skill grant leaves a restriction in force, vision applies to the whole crew type now and after a restart, the cooldown write replaces a Counselor override.
- The Service Record shows the crew member's pending capability requests through the shared card (P-D8); Trust is a captioned "reported" row on the Profile tab.
- Personnel, Metrics and the Ship's Locker on the one overlay lifecycle; Personnel fits 390 px without rewriting its stored layout; the Locker clears the band and its catalog read says when it fails; the native fields and raw buttons of the scanned Personnel files on the shared controls (new `Textarea`; the Clinical view's textarea stays, F205).
- Not claimed: screen readers, touch, Safari and Firefox; compare-and-set (F202); the room's vision button (F208).
```

**`DECISIONS.md`:** a standalone, newest-first entry "AD-1312 slice 4", with S4-D1 to S4-D15, each marked "decided by the Architect". S4-D6 notes that it is the decision most likely to be overruled, and S4-D9 that the room's vision button stays as built (F208).

**`docs/development/capability-affordance-layer.md:180`:** append one sentence after the AD-983c paragraph: "AD-1312 slice 4 replaced Personnel's optimistic toggles with one-change drafts confirmed by a fresh read."

**#2034:** F202 to F210 (section 22), in a new comment after a duplicate search. **#2146:** a comment naming W1, W2, W4, T5 and T7 as the UI strings to revisit when it lands. **#1366:** after the merge, the acceptance progress of section 18 item 8. **Ledger:** from the build worktree root, regenerate (`scripts/gen_ad_ledger.py`), then run `--check`. **`roadmap.md`:** nothing.

---

## 18. Acceptance criteria

0. M0 passes: base `e85f6a4b0`, and S4-D11's offsets match the report's sections 3 and 4 within 2 px.
1. Every milestone's focused run and the consolidated run (section 13) are green, with 76 named cases and 88 new runtime tests, and `npx tsc -b` is clean (from `ui/`).
2. The only pin changes are P1 to P7, each with its reason inline. Every other existing test passes unchanged, the Settings suites included (`npx vitest run src/components/settings` from `ui/`).
3. The S4 config passes 9 runs, with `deniedHttp`, the escape arrays and browser errors empty, and no write delivered or denied (`npx playwright test -c playwright.ad1312s4.config.ts`). `ad1312s1a-crew`, `ad1312s1b-records`, `ad1202-bridge-shell` and `ad1312s3-settings` pass with their own configs.
4. Every string of 4.13 appears where it says and claims no more than its field. The removed strings are gone: `git grep -n -E "Loading capabilities|Capabilities unavailable|Catalog unavailable|Confirm revoke|click to disable|Ambient vision ON" -- ui/src` (from the build worktree root) finds no production line.
5. No write route, body or reason changed (section 10's three commands), and `git diff --stat e85f6a4b0 -- src/ config/ scripts/` is empty.
6. Every row of section 14 fails its named case or browser test. Any survivor is classified (class 1, 2 or 3) with its evidence. Every row has an anchor, an `old` and a `new`, and `old` occurs once (`grep -c -F`).
7. `npm run build` (from `ui/`) writes only the build worktree's `ui/dist`. `scripts/gen_ad_ledger.py --check` passes.
8. #1366's acceptance after S4: P-D7 and P-D8 are built; F156, F157, F161, F162, F163, F170 (the editor), F172, F173, F174 (SkillManagement's half), F175 (the caption only) and F177 are closed by S4. F158, F164, F171, F174's StandingOrders half, F176 and F205 stay open with their owners (section 22).
9. Storage: `git diff e85f6a4b0 -- ui/src ":(glob,exclude)ui/src/**/*.test.*" | grep -E "^\+.*(setItem|getItem|removeItem)\("` finds nothing (no key read or written by new production code; tests may seed and read keys, as 6.9-5 does).
10. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

---

## 19. Review brief (paste to the Diff Reviewer)

> **Change.** AD-1312 slice 4, UI only. Personnel's authority writes (capability tool, skill and mesh rows; ambient vision; tool certification grant, restriction and revoke) and the profile's cooldown slider move behind one-change drafts: a fresh read, one write with today's route, method, body and reason, and a fresh read. S3's confirm strip is promoted to `ui/ConfirmStrip.tsx` with optional props. A pure module (`crew/accessDraft.ts`) and a hook (`crew/AccessDraft.tsx`) carry the draft. The Service Record shows the crew member's pending capability requests through the shared card. Trust moves to a captioned Profile-tab row. Personnel, Metrics and the Locker use `useOverlayLifecycle`. Personnel's box comes from `personnelRect` at render. The native fields and raw buttons of the 13 scanned files move onto the shared controls, with a new `Textarea` (`ClinicalPanel` excepted, F205). Contract: `prompts/ad-1312-s4-administration-in-context.md`.
>
> **Properties.**
> 1. Each write's URL, method, headers, body key order and reason string equal the base's (`CapabilityPanel.tsx:91-100`, `ServiceRecord.tsx:373-380`, `ToolCertifications.tsx:185-196,218-221`, `ProfileHealthTab.tsx:139-143`). No other write is added.
> 2. No row, value or state changes before a fresh read reports it. A write is sent only when the fresh read's fingerprint (for the cooldown, the fresh profile's `proactiveCooldown` as a string, S4-D8) equals the draft's `from` and the draft is still current.
> 3. The draft and its in-flight flag are one state object. A draft for another crew member, or with `active` false, is cleared during render (in the record, Tool Certifications and the Health tab). Every settle compares the draft by reference, every row write compares the read's identity, and a late result for a replaced draft moves no focus and resets no form (4.4, 4.6). After a host unmounts, its draft is no longer current, so a write not yet sent is not sent (4.3). Each host retains only its most recent outcome. After a member change, Tool Certifications shows no previous member's records, and opens no certify draft while the selected member's list is unknown (4.6).
> 4. Every press in 4.12 rows 1 to 8 that removes or disables the focused element moves focus first. A gone row's strip moves after its list and keeps a Discard; its mount effect, after that commit, takes focus only from `body` (4.3, 4.12 row 4). The lifecycle (row 9) restores focus after the close commits, as `useOverlayLifecycle` does today (`overlay.ts:45-57`). An Escape handled by the strip or the slider is `preventDefault`ed. No window-level keydown listener remains in the three panels.
> 5. Every sentence of 4.13 is true of the route it names (#2146 included: no sentence says a tool restriction blocks, or that a skill grant lifts a restriction). The refusal table names only statuses the routes raise before writing; every other status is re-read.
> 6. `ConfirmStrip` with S3's six props renders S3's DOM; Settings' behaviour is unchanged.
> 7. `personnelRect` never writes. No storage key is read or written by new production code (test files are excluded from section 10's command). Drag and resize write as before.
> 8. The guard's allowlist is empty, `ADMIN_FILES` lists P1's 13 files, `crew/AccessDraft.tsx` is control-free, and `SHARED_CONTROL_IMPORT` still rejects `./elsewhere/Button`.
> 9. The new validators (editor, Locker catalog, skill records, skill catalog) check the members their render reads; a malformed member is a failed read, never a render error. Tool Certifications reuses `isCertificationsPayload`, which does not check `reason` (F210, pre-existing).
> 10. The mutation manifest names, for every row, an anchor whose `old` occurs exactly once, and a `new`. Each kill names the row's case.
>
> **Consumers.** `ProfileServiceTab` (inspect mode, unchanged); `SettingsPanel` and `SettingsSidebar` (the strip); `CrewPersonnelConsole`'s preselect path (S1a); the Bridge stations (openers); `CapabilityRequestCard` and the approval store; the specs `ad1312s1a-crew`, `ad1312s1b-records`, `ad1202-bridge-shell`, `ad1312s3-settings`.
>
> **Live probes.** None.

---

## 20. The Captain's live check (after he rebuilds `ui/dist`; no restart; about five minutes)

Each step starts from the state the steps before it leave, named at the end of each step in italics (the Bridge, Personnel, and where focus is). Steps 1 to 4 and 6 write nothing. Step 5 is optional and changes a real crew member's access, and says how to undo it. **Changed in review round 2:** the Captain closes the Bridge before he reads Personnel, whatever display mode Personnel restored from storage (`useStore.ts:1221-1223`): the open Bridge is fixed at the right edge, 380 px wide, above Personnel (`BridgePanel.tsx:399-408`, z 26 against 20), and covers most of a docked Personnel (`CrewPersonnelConsole.tsx:231-233`). The Bridge's own **Close Bridge** button (`BridgePanel.tsx:469-479`) sets only `bridgeOpen` to false (`IntentSurface.tsx:1013`), so Personnel stays open. Personnel's production openers are the Bridge's Personnel station action and the profile room's Service tab (section 25, row 81), so it is opened from the Bridge before the Bridge is closed.

1. Hard-refresh (Ctrl+F5). Open the Bridge with its launcher (top right of the band) and press **Personnel** under the Personnel station. Personnel opens below the navigation band. Press Escape: Personnel closes and focus returns to the Personnel button. Press it again: Personnel opens. Then press **Close Bridge** (the × at the top right of the Bridge): the Bridge closes, Personnel stays open, and focus returns to the Bridge launcher (the Bridge's lifecycle restore, `BridgePanel.tsx:337-343`). *State: the Bridge closed, Personnel open with no crew member selected, focus on the Bridge launcher.*
2. Select a crew member in Personnel's roster. In the Service Record, scroll to **Capabilities**. Beside a skill, press **Grant…** or **Restrict…**. A strip opens under the row with six lines. Read **What the ship does**. Press Escape: the strip closes, focus is on the button you pressed, and Personnel is still open. Nothing was sent. **If the row changed, tell the Architect: it is S4-D5.** *State: the Bridge closed, Personnel open on that crew member with no draft, focus on the button you pressed.*
3. Press a tool's button and read the strip (a restriction says that on its own it does not block the tool: #2146). Press **Discard**. Press the button again, so a draft is open, and select another crew member in the roster: the strip goes. *State: the Bridge closed, Personnel open on the second crew member with no draft, focus on that crew member's roster row.*
4. If that crew member has pending capability requests, the section **Pending Capability Requests** above Capabilities shows them as the Bridge does. Otherwise it reads "No pending capability requests for this crew member." Close Personnel with Escape: focus goes to the band's **Crew** destination (or **Navigate** when Crew is folded into it), because Personnel's opener is inside the closed, `inert` Bridge (`overlay.ts:39-41,171-173`; `navAnchors.ts:16-22`; 4.12 row 9). *State: the Bridge and Personnel closed, focus on Crew (or Navigate).*
5. *(Optional; this changes a real crew member's ambient vision for their whole crew type.)* Open the Bridge, press **Personnel**, then **Close Bridge**. Choose a crew member whose **Ambient vision** reads Off. Press **Grant…**, read the strip (it names the crew type), and press **Apply**. The strip closes and a line reads "Applied. The ship now reports: Granted." **To undo:** press **Revoke…** and **Apply**. The value is back to Off; the data directory now holds an override for that type with the original value. Close Personnel with Escape. *State: the Bridge and Personnel closed, focus on Crew (or Navigate), vision as it was.*
6. Open a crew member's profile from the Crew roster, then the **Health** tab: no Trust block. On the **Profile** tab, "Trust score (reported)" sits under Rank with its caption. Back on **Health**, Tab to **Proactive think interval** and press the Right arrow once: a strip appears and focus stays on the slider. Press Escape: the strip goes and the room stays open. Nothing was sent. Close the profile room. Finally open the Bridge, then **Ship's Locker** from the Engineering station: the Locker starts below the navigation band. Press Escape to close the Locker (focus returns to the Ship's Locker action), then Escape again to close the Bridge. *State: the Bridge, Personnel, the profile room and the Locker closed, focus on the Bridge launcher.*

Optional: narrow the window to about 400 px and open Personnel (from the Bridge, then **Close Bridge**). It fills the window under the band, with the roster above the record.

---

## 21. PR text rules

The subject carries no `AD-`/`BF-` and none of close, fix or resolve. For example: `HXI: administration in context (slice 4)`.

Body:
- UI only; rebuild `ui/dist`, no restart.
- The decisions the Captain can overrule, each "decided by the Architect", with what overruling it costs. Enumerate the cost with `git grep -n -E "<pattern>" -- ui/` at the built HEAD (`ui/e2e` included), and record the sites in section 28. This contract's sites:
  - **Pending requests in the Service Record** (S4-D6, the most likely to be overruled). Pattern: `PendingCapabilityRequests|sr-section-requests|sr-requests-note|Pending Capability Requests|Pending capability requests|No pending capability requests for this crew member`. **Code:** delete the local component and its one render in `ServiceRecord.tsx` (and the `useStore`, `isCapabilityRequestView` and `CapabilityRequestCard` imports if unused). **Tests:** delete 6.5-4, 6.5-5 and 6.5-6; rows R1 to R3. **Spec:** E1's fixture request for Ezri may stay. **Documents:** sections 0, 2, 3 (S4-D6), 4.5, 4.12 row 8, 4.13 R1 to R4 and N1, 12, 17 and 20 step 4; P-D8 then stays unbuilt and needs its own record.
  - **Drafts at all** (P-D7 as built: S4-D1, S4-D3 to S4-D5). Pattern: `useAccessDraft|AccessDraftStrip|cap-draft|sr-vision-draft|tool-cert-draft|cooldown-draft`. Reverting restores the optimistic writes and needs the inverse of P2 to P6. This is the slice; overruling it is a revert.
  - **Trust on the Profile tab** (S4-D7). Pattern: `trustText|TRUST_CAPTION|profile-trust|sr-trust-caption|Trust score \(reported\)`; cases 6.5-7, 6.12-1 and 6.12-2; row R4; P5's `:181`.
  - **Personnel's box below 768 px** (S4-D11). Pattern: `personnelRect|PERSONNEL_FULL_BELOW|PERSONNEL_PANES_STACK_BELOW|rosterCap`; cases 6.8, 6.9-5 and 6.9-7; rows Q1 to Q4 and B2; E1's box assertions.
  - **The Textarea primitive** (S4-D13). Pattern: `ui/Textarea|<Textarea`; case 6.11-1; then the two textareas need guard allowlist entries, which `convertedAreas.guard.test.ts:262` forbids outside Bridge files (that pin must change too).
- Review rounds, `Size findings: <n>`, and the broad gate's label and kind per **Selected gate** (`full`, or `selected` with its target count).
- It ends with `Refs #1366.`

Before the merge the orchestrator runs `scripts/nightly_status.py --check-merge`.

---

## 22. Follow-ups (filed on #2034 after the merge, with a duplicate search; the search for this draft is section 25, rows 3 and 4)

| # | Finding | Evidence | Severity | Owner |
|---|---|---|---|---|
| F201 | **Reference row: #2146.** `POST /api/agent/{id}/capabilities/set` issues a READ restriction for a tool's Off, which by itself never lowers a permission below read; a tool or skill On revokes nothing, so a skill restriction stays in force. Verified by the orchestrator with two in-process probes. S4's W1, W2, W4, T5 and T7 state today's behaviour and must be revisited when #2146 lands. | `agents.py:1829-1832,1841-1844`; `registry.py:331-339`; `skill_catalog.py:395-396`; #2146 | High (#2146's label: `bug`) | the main lane (#2146) |
| F202 | No compare-and-set on the capability, vision, cooldown and certification routes: a value can change between the fresh read and the write. | `agents.py:1801-1889,1145-1201,427-440`; `crew.py:402-462` (no precondition, no 409; section 25 row 12) | Medium | the main lane |
| F203 | The Captain cannot give a reason for a capability or vision change; the route accepts one (`reason` ≤ 280) and the UI sends fixed text. | `api_models.py:472-485,463-469`; `CapabilityPanel.tsx:98`; `ServiceRecord.tsx:378` | Low | a later UI slice |
| F204 | Role apply has no draft: one press applies a role template. | `RolePicker.tsx:119-120` | Medium | a later UI slice |
| F205 | `ClinicalPanel`'s one native field (a textarea) is not on the primitives; Personnel's Clinical view is the only unscanned Personnel view. | `ClinicalPanel.tsx:725` (section 25, row 67: the one native field in `components/clinical/`) | Low | a later UI slice |
| F206 | The cooldown write deletes a Counselor's saved reason, and no route reports the cooldown's source. | `proactive.py:1053-1060`; `agents.py:397`; Absence 1 | Medium | the main lane |
| F207 | The tool-permission cache is loaded without `ORDER BY` (`SELECT * … WHERE revoked = 0 …`), and the resolver applies records in cache order, so after a restart the order in which a grant and a restriction of one tool are applied rests on SQLite's scan order. The capabilities route lists rows in that order. The measurement's DB-less run could not show it. | `permissions.py:84-93` (load), `:190-201` (read), `registry.py:330-339` (resolve), `agents.py:1264` | Medium (by reading) | the main lane, with #2146 |
| F208 | The profile room's ambient-vision button writes on one press, type-wide, without a draft (it re-reads after writing). | `AgentProfilePanel.tsx:244-268,721-727` | Medium | a later UI slice |
| F209 | Capability requests filed as `"system"` or under a `requested_by` string appear in no crew member's record (S4-D6's filter). | `nl_gap_triage.py:52,134`; `repair_dispatch.py:286`; `runtime.py:442,450,4666`; measurement 10.3 | Low | the main lane (map the filer to an agent id) |
| F210 | (Review round 1.) Tool Certifications' reads, S4's fresh reads included, validate with `isCertificationsPayload`, which checks four members but not `reason`, which the list renders: an object-valued `reason` passes and fails at render. Pre-existing; injected-only. The fix validates every rendered optional text member and adds a real-`Response` malformed-member case. | `ServiceRecord.tsx:198-202`; `ToolCertifications.tsx:412-413` | Low | a later UI slice |

Re-owned, unchanged: **F171** and **F174's StandingOrders half** (a later UI slice, with StandingOrders' reads); **F176** (Metrics keeps its tiles with no "Stale" marker after a 401, 403, 404 or 410: a store projection S4 does not touch; injected-only, `prompts/ad-1312-s1b-the-records-say-what-they-do-not-know.md:814`; a later Metrics slice). The first answer listed F176 as closed by S4; no S4 change addresses it. Not worsened: F154, F158 (AD-1202), F164 (R1), F181, F183, F187 (avoided locally), F192 and F197 (Settings only).

---

## 23. Prior Art and Blind Spots

**Internal.** P-D7 and P-D8 (plan `:43-44`) are the decisions built here. The 2026-09-07 live UX review recommends "retain explicit draft/apply/discard where appropriate" (`docs/development/hxi-live-ux-review-2026-09-07.md:571`): **absorbed**. The AD-983c design note describes the toggles as "optimistic with revert-on-failure" (`docs/development/capability-affordance-layer.md:180`): **superseded**; a sentence is appended (section 17). `docs/research/` holds no study of authority-edit UI (Grep for `optimistic|one-click|explicit draft` found only the two documents above and an unrelated research table).

**External** (searches run 2026-12-13; section 25 rows 60 to 64).
- Staged pending changes in security consoles. Sonrai's Cloud Permissions Firewall stages changes in a Pending Changes screen with per-item discard; Netskope keeps policy edits pending until applied ([Sonrai](https://docs.sonraisecurity.com/cpf-public/permissions-firewall/pending-changes/pending-changes-intro), [Netskope](https://docs.netskope.com/en/pending-changes/)). **Adapted:** a draft before apply, but one change at a time, because the routes are per item and have no batch semantics (P-D7).
- Optimistic UI and security changes. Practitioner guidance reserves optimistic updates for low-risk actions and confirms security and permission changes with the server ([DEV: pessimistic UI for destructive actions](https://dev.to/137foundry/why-pessimistic-ui-is-still-the-right-call-for-destructive-actions-447j), [OpenReplay: client vs server authorization](https://blog.openreplay.com/client-side-vs-server-side-authorization/)). **Absorbed:** S4-D5.
- Lost updates. HTTP's `If-Match` with a strong ETag makes a write conditional on the version read, with 412 on mismatch ([MDN If-Match](https://developer.mozilla.org/docs/Web/HTTP/Headers/If-Match)). **Considered, deferred:** the routes emit no ETag; F202.
- Switch versus disclosure. The APG switch pattern is for a state that follows the press ([W3C APG Switch](https://w3.org/WAI/ARIA/apg/patterns/switch)). **Absorbed:** the openers are disclosure buttons (`aria-expanded`), not switches whose state would not follow the press (S4-D3).
- Range commit timing. Native range `input` fires per step and `change` on commit; the APG slider pattern sets no commit rule ([W3C APG Slider](https://www.w3.org/WAI/ARIA/apg/patterns/slider/), [Impressive Webs](https://www.impressivewebs.com/onchange-vs-oninput-for-range-sliders/)). **Adapted:** each step updates the draft, and Apply is the one commit (S4-D8).

**Reference projects** (`docs/research/reference-projects.md`, judged on 2026-12-13): none of the listed projects addresses authority-edit UI, so no search was spent on one. The overdue rows AG-UI (never), MCP Apps (2026-04-08) and Hermes Agent (2026-06-06) were considered and deferred as not relevant to this problem. No row is updated.

**Blind spots named.**
- **A write in flight when its draft ends** (crew switch, close) still completes. Its outcome is kept for that crew member in the mounted host (4.3) until another completion in that host replaces it (the host retains only its most recent completion), and is lost if the host unmounts (a view switch). The next read shows the value either way.
- **Two records of one tool** (S4-D14) and the order question (F207).
- **The room's vision button** (F208) stays one-press.
- **Requests not filed by an agent** (F209) appear in no record.
- **A stale draft found at Apply, or by the room's polling** (**changed in review round 2**). The capability editor's, the vision row's and Tool Certifications' reads do not poll (section 25, row 79), so for them staleness shows at Apply's fresh read or when the record is read again. The profile room polls the profile while the Profile or Health tab shows (`AgentProfilePanel.tsx:197-199`; `useProfileResource.ts:203-204`; row 69), so a cooldown draft can turn stale without an Apply (S4-D8), and a stale value found by Apply's fresh read disables Apply at once (4.8).

---

## 24. Risks not closed

| # | Risk | Why it stays |
|---|---|---|
| X1 | The value can change between the fresh read and the write. | No compare-and-set on the routes (F202). |
| X2 | A correct draft applies a write that does not do what the Captain may intend (a tool restriction does not block). | #2146; the draft says so (W1). |
| X3 | Vision applies to the whole crew type. | The route's design (`crew_profile.py:831-836`); the draft says so (W7). |
| X4 | A write that gets no answer is ambiguous until the fresh read answers; if that read fails too, T11 asks the Captain to check. | The network. |
| X5 | The stacked layout (roster share, 16 px padding) is derived from measured side-by-side boxes, not measured itself. | It does not exist before S4; E1 measures it at `w390` and the docked `w1440` cell. |
| X6 | Screen readers, touch, Safari and Firefox are not run. | Out of the lab. |
| X7 | These routes have no auth or CSRF check. | Pre-existing (measurement 10.4); not S4's. |
| X8 | A failed selection read in Tool Certifications reads as an empty list (review round 3): the certify gate (4.6) passes, and a certify draft opened then says `No records on file` as its Now. Apply's fresh read decides: it reads the records, finds the draft stale if the member has records of that tool, or fails and sends nothing (T3). Reach: a failed tools read plus an opened draft. | Pre-existing (`ToolCertifications.tsx:142-150` writes `[]` on failure); S4 does not change it. |

---

## 25. Verified Against Codebase (2026-12-13, `e85f6a4b0d1c24fba07af62fc78641fbcbc631c7`)

Shell commands (Bash, from the worktree root):

| # | Command | Result |
|---|---|---|
| 1 | `git status --short` | empty |
| 2 | `git log --oneline -3` | `e85f6a4b0 Merge pull request #2147 …`; `100702dd0 AD-1312 s3 docs …`; `54c93175c Merge origin/main …` |
| 3 | `gh issue view 2034 --repo seangalliher/ProbOS --json comments --jq ".comments[].body" \| grep -o -E "\bF2[0-9][0-9]\b"` | `F200` (four times); no F201 or above |
| 4 | `gh issue view 1366 … \| grep -o -E "\bF2[0-9][0-9]\b"` | `F200`; no F201 or above |
| 5 | `gh issue view 2146 --repo seangalliher/ProbOS --json number,title,state,labels` | OPEN, label `bug`, title "The Captain's Off for a tool removes no access, and an On after an Off does nothing for a skill: POST /api/agent/{id}/capabilities/set" |
| 6 | `d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py` | CEILING AD-1431 (GitHub issue titles, 1688 issues, not truncated); NEXT AD-1432 |

Reads and Greps (Read, Grep and Glob tools):

| # | Check | Result |
|---|---|---|
| 7 | Read `agents.py:1801-1889` | tool `issue_grant(..., ToolPermission.READ, is_restriction=not req.enabled, ...)` `:1829-1832`; skill `:1841-1844`; mesh revoke-then-issue `:1857-1862`; event `:1866-1876`; 404/503 raises at `:1818,1824,1827,1837,1840,1849,1853`, all before the write |
| 8 | Read `agents.py:1145-1201` | 404 `:1164`; live flip `:1168-1170`; 404 `:1172-1175` when the flip failed; `set_override(agent_type, …)` `:1177` |
| 9 | Read `agents.py:427-440` | 404 `:432`; 400 `:434,437`; write `:439`; answer `:440` (literal 300.0 without a loop) |
| 10 | Read `crew_profile.py:807-842` | `set_vision_capable` writes `self._type_to_profile[agent_type]["vision_capable"]` (`:831-836`) |
| 11 | Read `proactive.py` (Grep `set_agent_cooldown`) | `:1053-1060`: an empty reason deletes `_cooldown_reasons[agent_id]` |
| 12 | Grep the measurement 10.4 table against rows 7 to 9 | the raises listed match; no 409 or 403 raised by these routes (measurement 10.4, checked for `agents.py`; `crew.py` lines taken from the measurement) |
| 13 | Read `registry.py:312-341` | base READ when no matrix (`:326`); restriction lowers (`:332-335`), grant raises (`:336-339`), in cache order |
| 14 | Read `skill_catalog.py:380-401` | `granted`/`restricted` sets (`:395-396`) |
| 15 | Read `agents.py:1258-1277` | one tool row per active grant record, with `permission`, `granted`, `source`, `grant_id`, `reason` |
| 16 | Read `permissions.py:84-93,178-201` and Grep `ORDER BY` | the cache load has no `ORDER BY` (`:88-90`); `ORDER BY issued_at DESC` only in `list_grants` (`:210,216`); new grants append (`:151`) |
| 17 | Read `trust.py:1017-1022`; Grep `trust_score` in `agents.py` | prior mean for an unknown agent; `TRUST_DEFAULT` `:256`; `format_trust` `:386` |
| 18 | Read `crew.py:86-99` | roster `agent_id` and `agent_type` from the agent (`:89-95`) |
| 19 | Read `CapabilityPanel.tsx` (whole) | optimistic flip `:262`; keys by id `:315,323,475`; reason `:98`; inspect read `:428-459` |
| 20 | Read `ServiceRecord.tsx` (whole) | vision `:360-399` (reason `:378`); trust `:568`; `isCertificationsPayload` exported `:198` |
| 21 | Grep `<CapabilityPanel` in `ui/src` | one production edit-mode caller (`ServiceRecord.tsx:467`); 40 test renders in two files |
| 22 | Read `SettingsConfirmStrip.tsx` and `SettingsPanel.tsx`; Grep `SettingsConfirmStrip` | importers `SettingsPanel.tsx:17`, `SettingsSidebar.tsx:11`, the guard `:28,60,310` only |
| 23 | Read `convertedAreas.guard.test.ts` (whole) | `ALLOWLIST` empty `:36`; `CONTROL_FREE` `:74`; `FORM_TAGS` include `textarea` `:76`; `SHARED_CONTROL_IMPORT` `:80`; `it.each` `:169`; allowlist entries must be Bridge files `:262` |
| 24 | Read `overlay.ts` (whole) | the lifecycle ignores a prevented Escape (`:128`); `closedSurfaceProps` `:171` |
| 25 | Read `Button.tsx:44-85`, `Disclosure.tsx`, `Range.tsx`, `Input.tsx`, `Field.tsx` | `pending` gives `aria-disabled` and `aria-busy` (`:50,70`); `Disclosure` sets `aria-controls` only when expanded; `ControlName` required |
| 26 | Read `CrewPersonnelConsole.tsx` (whole) | `span role="button"` `:287-318`; row `div role="button"` `:431-455`; docked width `:231`; roster `:402`; `closedSurfaceProps` `:267`; drag/resize clamps `:161-162,188-189` |
| 27 | Grep `PERSONNEL_DEFAULT_RECT|probos\.personnel\.` in `useStore.ts` | `:1210-1212`, `:1214`, `:1896`, `:2704` |
| 28 | Read `BehavioralMetricsPanel.tsx:186-319`; Read `ShipsLockerPanel.tsx:20-49,146-377` | Metrics window listener `:196-204`, divs `:288-310`, box `:221-223`; Locker listener `:242-247`, `inset: 0` `:268`, error `:301`, pack button `:366-372` |
| 29 | Read `ProfileHealthTab.tsx` (whole); Read `ProfileInfoTab.tsx:225-264` | Trust block `:27-58`; range `:130-148`; Rank `:248-253` |
| 30 | Grep `<(button\|input\|select\|textarea)\b\|role="button"` in `personnel/` (non-test) | fields: SkillLibrary `:226,339,347,354,366,374,381`; ToolCertifications `:253,304,328,345`; StandingOrders `:236,257`; SkillManagement `:280`; RolePicker `:185` = **15** |
| 31 | Grep (count) `<button\b` in `personnel/` (non-test), in `CapabilityPanel.tsx` and in `ShipsLockerPanel.tsx`; Grep (count) `onClick=` in `personnel/` (non-test); rerun in review round 1 | raw buttons in `personnel/`: **27** across 8 files (console 1, SkillLibrary 6, ToolCertifications 5, StandingOrders 4, SkillManagement 7, RolePicker 2, SkillCoverage 1, ServiceRecord 1); plus CapabilityPanel 2 (`:136,181`) and Locker 2 (`:287,366`) = **31 raw buttons**. `onClick=` in `personnel/`: 31 across the same 8 files, a different population: the 27 raw buttons plus the console's 4 `role="button"` sites (console 5 = 1 + 4; every other file's count equals its raw buttons), so no hidden `div onClick`. Metrics: 2 `div onClick` |
| 32 | Read `CapabilityRequestCard.tsx:19-78`, `CapabilityRequestPanel.tsx`, `InlineCapabilityApproval.tsx` | props `requestId, request, inline, onDecided, onRetired` (`:19-25`); retire focus `:78`; the panel's id merge `:28-30` |
| 33 | Read `types.ts:20-34`; Grep `approvalResources` in `useStore.ts` | `agent_id` `:22`; `approvalResources` `:1003,1878` |
| 34 | Grep `method: '(POST\|PUT\|PATCH\|DELETE)'` in `profile/` (non-test) | authority writes: `CapabilityPanel.tsx:92`, `AgentProfilePanel.tsx:255` (vision), `ProfileHealthTab.tsx:140`; the others are chat, avatar and voice |
| 35 | Read `AgentProfilePanel.tsx:236-268`; Grep `toggleVision` | the room's vision write, then reconcile (`:244-268`); button `:721-727` |
| 36 | Read the four existing test files of P2, P3, P4 and the relevant ranges of P5, P6, P7 | the lines listed in 5.5 |
| 37 | Read `SkillManagement.tsx:1-130`, its test `:1-73` | reads `:70-97`; the test's stubs are plain objects with `ok` and `json` |
| 38 | Grep `No developmental skills` in `ui/` | `SkillManagement.tsx:187`; `ad1312s1b-records.spec.ts:441` (a comment), and `:442` asserts `not.toContainText('Developmental skills')` |
| 39 | Read `ad1312s1b-records.spec.ts:432-447`; Grep its fixtures | skills and registry answered `{ skills: [] }` (`:267-268`); `RECORD_UNREADABLE` `:137` |
| 40 | Read `ad1312s3-settings.spec.ts:1-264`; `playwright.ad1312s3.config.ts`; `vite.ad1312s3.config.ts` | the setup parts named in section 9; F200's `afterEach` `:246-261` |
| 41 | Grep `\b52(2[2-9]\|3[0-9])\b` in `ui/` (not `node_modules`) | 0: no tracked UI file names port 5223. Listener availability was not checked; M4 checks it before the first run (section 9) |
| 42 | Grep `export type ShipDestinationId` | `'crew' \| 'conversations' \| 'work' \| 'knowledge' \| 'settings'` (`navigation/shipDestinations.ts:11`) |
| 43 | Grep `navFocusTarget` in `navAnchors.ts` | `:16-23` |
| 44 | Grep `TOP_BAND_BOTTOM` in `topBand.ts`; `z` in `tokens.ts` | 40 (`:3`); `overlay: 30`, `launcher: 25`, `bridge: 26` (`:30`) |
| 45 | Grep `fetchCatalog` outside the Locker files | no importer |
| 46 | Read `ShipsLockerPanel.test.tsx:40-114`; Read `.truth…:150-165` | P7's lines |
| 47 | Read `CrewPersonnelConsole.test.tsx` (whole) | `:77-83` holds under `personnelRect` at jsdom's 1024 by 768 (left 120, top 80); header labels unchanged |
| 48 | Read `resourceState.ts:39-166`; `ResourceStatus.tsx` | classification reads `status`, `ok`, `json()`; Retry is an `IconButton` that unmounts (F187) |
| 49 | Read `crewTruth.ts:14-68` | `NOT_REPORTED`, `reportedNumber`, `provenanceWord` and its three maps |
| 50 | Read plan `:25`, `:43-44`, `:107-109`, `:121` | P-D7, P-D8, the S4 row |
| 51 | Grep `\| F1(5[6-9]\|6[0-9]\|7[0-7])` in `prompts/` | F156 to F163 (plan `:139-146`), F164 (S1 contract `:505`), F171 to F175 (S1b `:501-505`), F176 and F177 (S1b `:814-815`) |
| 52 | Read `measure-1312s4-admin.md` (whole, twice: at the start of the call and before finishing) and the JSON's `browser` and `notMeasured` keys | first read: browser sections pending; final read: 30 of 30 passed, 2026-12-13 (JSON `"executed": true`, `:13-14`); the numbers used are section 3.1 to 3.4 (boxes, header controls, stored rectangles), 4 (pane and section widths, free height), 5 (Metrics' controls at 390, the Locker's band cover), 6 (range 316 by 16, no name), 8 and 9 (Escape never closes Personnel) |
| 53 | Read the first call's answer (whole) | S4-D1 to S4-D12; changes recorded in section 26 |
| 54 | Read `docs/development/capability-affordance-layer.md:174-182` | "optimistic with revert-on-failure" `:180` |
| 55 | Read `Disclosure.tsx` | `aria-controls` only while expanded |
| 56 | Grep `render\(\s*<ProfileHealthTab\|<ProfileHealthTab` in test files | 0 |
| 57 | Grep `render\(<ProfileInfoTab` | 5 test files mount it (`ProfileInfoTab.volumeSlider.test.tsx` among them) |
| 58 | Grep `^\s+callsign\??:` and the interface lines in `types.ts` | `Agent.callsign: string` (`:78`, interface `:75`); `AgentProfileData` at `:505` with `trust: number` `:516`, `trustHistory` `:517`, `proactiveCooldown` `:527` |
| 59 | Read `CapabilityPanel.inspect.ad1312s1a.test.tsx:1-127,260-277` | fixture `:25-43` passes `isCapabilitiesBody`; premises `:65-67`, `:106-112` |
| 60 | WebSearch "admin console permission change review changes before apply staged draft" | Sonrai, Netskope pending changes (section 23) |
| 61 | WebSearch "optimistic UI not recommended for permission or security changes" | practitioner guidance (section 23) |
| 62 | WebSearch "HTTP If-Match ETag lost update prevention" | MDN If-Match (section 23) |
| 63 | WebSearch "WAI-ARIA slider commit value on change vs on release" | APG slider, Impressive Webs (section 23) |
| 64 | The first call's search | APG switch (section 23) |
| 65 | Review round 1: Read `ProfileHealthTab.tsx:1-9`, Grep `profileData\|proactiveCooldown` in it; Grep `<(button\|input\|select\|textarea)\b\|role="button"` in it | `profileData: AgentProfileData \| null` `:4`, `agent: Agent` `:5`, `onRefresh?` `:6`; guard `:124`; its one raw control is the range at `:130` |
| 66 | Review round 1: rows 3 and 4 rerun (`gh issue view 2034 …` and `gh issue view 1366 …` with the same `grep -o`) | `F200` four times on #2034, once on #1366; F201 to F209 are this contract's, so F210 is free |
| 67 | Review round 1: Grep `<(input\|select\|textarea)\b` in `ui/src/components/clinical`; Grep (count) the same in `personnel/` (non-test) | clinical: one hit, `ClinicalPanel.tsx:725` (`<textarea`); personnel: 15 across 5 files (ToolCertifications 4, RolePicker 1, StandingOrders 2, SkillLibrary 7, SkillManagement 1) |
| 68 | Review round 1: `git diff --stat e85f6a4b0 -- ui/src ":(glob,exclude)ui/src/**/*.test.*"` | no output and no pathspec error at the base (the syntax is accepted; there is no diff yet) |
| 69 | Review round 1: Grep `proactive-cooldown` in `agents.py`; Grep for `refreshProfile` and the profile URL in `components/` (non-test); Grep `^export` in `useProfileResource.ts`; Read `resourceState.ts:141-152`; Read `AgentProfilePanel.tsx:188-199` | only a PUT route for the cooldown (`agents.py:427`), no GET; the room reads `/api/agent/${encodeURIComponent(agentId)}/profile` (`AgentProfilePanel.tsx:194`) and polls it while the Profile or Health tab is shown (`:197-199`); `validProfile(value, agentId)` exported `:47`; `readResource(url, validate, signal?, fetchImpl?)` `:141` |
| 70 | Review round 1: Grep `border` in `CrewPersonnelConsole.tsx`; Read `:369-378` | `border: '1px solid …'` `:217,245`, `borderLeft` only `:232`, roster `borderRight` `:403`; `<ToolCertifications />` with no props `:377` |
| 71 | Review round 1: Grep `setGrant\(\|EMPTY_GRANT\|selectedAgentId` in `ToolCertifications.tsx` | `selectedAgentId` is local state `:100`; `setGrant(EMPTY_GRANT)` once today, `:208`, inside `submitGrant` (replaced by S4); no reset on a crew change |
| 72 | Review round 1: Read `SkillManagement.tsx:28-35,84-97` | `RegistrySkill { skill_id: string; name?: string; category?: string }` `:30-34`; `/api/skills/registry` `:87`; a missing `skills` is `[]` `:93` |
| 73 | Review round 1: Grep `IDENTITY\|services` in `useServiceStatus.ts` | `IDENTITY = '/api/system/services'` `:51`; validator `:58-62`; read `:105` |
| 74 | Review round 1: Read `stations.tsx:120-189`; Grep `bridgeOpen: (false\|!)` in `ui/src` (non-test); Grep `__store` in `ui/src` (non-test); Grep `openPersonnelConsole\|openBehavioralMetrics\|shipsLockerOpen` in `useStore.ts`; Grep `Escape` in `components/**/Bridge*.tsx` | station actions open and do not close the Bridge (`:129-132,182-183`); `useStore` is exposed as `window.__store` (`useStore.ts:4348`); `openPersonnelConsole` `:990`, `openBehavioralMetrics` `:955`; "Escape inside the Bridge closes it and returns focus to the launcher" (`BridgeShell.ad1202.test.tsx:219`) |
| 75 | Review round 1: Read `overlay.ts:44-59` (`ui/src/components/ui/overlay.ts`) | opening and closing run in a layout-effect body, after React's post-commit refocus (`:45-57`) |
| 76 | Review round 1: Read `measure-1312s4-admin.md:12,66-67,164`; Grep its headings | free height 560.81 / 636.47 / 597.22 measured in the old layout (`:12`, section 4); header 41 px and tab bar 35 px in the old layout (`:66-67`); "With the Bridge open (z 26) the Bridge panel covers its own launcher" (`:164`, section 5) |
| 77 | Review round 2: Grep `setCertifications\(\|refreshCertifications\(` in `ToolCertifications.tsx`; Read `:90-268,370-399` | the list's writers are in `refreshCertifications` (`:137,143,147,149`, inside `:135-151`), called by the selection effect on every selection (`:164-168`, no cancellation, no member tag) and by `submitGrant` `:209` and `revoke` `:233`, which S4 replaces with its Apply reads; the list renders `certifications` (`:377-383`) |
| 78 | Review round 2: Read `CapabilityPanel.tsx:236-257`; Grep `_fetch =\|_set =\|deps\??\.` in it; Grep `setVision\w*\(` in `ServiceRecord.tsx`; Read `ServiceRecord.tsx:255-292` | the editor's one read effect, deps `[agentId, _fetch]` (`:242-256`), `_fetch` a module function unless `deps` is passed (`:234`); vision's writers are the record read `:274` (effect deps `[agentId, recordAttempt]`, `:277`) and the handler's setter `:368` (lifted by S4) |
| 79 | Review round 2: Grep (count) `setInterval\|setTimeout\|pollWhen` with the glob `{**/CapabilityPanel.tsx,**/ToolCertifications.tsx,**/ServiceRecord.tsx}` under `ui/src/components`; the same with `useState` added | 0; with `useState`, 24 lines across the three files, so the glob reads them |
| 80 | Review round 2: Read `ui/src/components/BridgePanel.tsx:335-480`; Read `IntentSurface.tsx:998-1017` | lifecycle fallback the launcher (`:337-343`); fixed, right 0, width 380, `z.bridge` (`:399-408`); the header's **Close Bridge** `IconButton` calls `onClose` (`:469-479`); `onClose` sets only `bridgeOpen: false` (`IntentSurface.tsx:1013`); the launcher toggles `bridgeOpen` (`:1006-1010`) |
| 81 | Review round 2: Grep `openPersonnelConsole` in `ui/src` (non-test) | `stations.tsx:130` (the Bridge's Personnel station action), `ProfileServiceTab.tsx:201` (the profile room's Service tab), and the store's declaration and implementation (`useStore.ts:990,2692`) |
| 82 | Review round 2: Read `overlay.ts:1-75`; Grep `export function closedSurfaceProps\|inert` in it | the restore runs only when the surface holds focus, and goes to the opener only if it is connected and not inside `[inert]`, else to the fallback (`:33-43`); a closed surface is `inert` (`:171-173`) |
| 83 | Review round 2: Grep `export function navFocusTarget` in `ui/src` | `shell/navAnchors.ts:16-22`: the destination's item, else the **Navigate** control (`NAV_MORE_ID`, `ShipNav.tsx:168-176`), else the conversations launcher |
| 84 | Review round 2: Read `resourceState.ts:100-153`; Grep `export function requestResource\|^\s+(signal\|…)[:?]` and `export function failedResource` in it; Grep `export (function\|const) isCertificationsPayload\|isCrewRecord` in `ServiceRecord.tsx` | `requestResource` requires a `signal` (`:87-93`); `readResource(url, validate, signal?, fetchImpl?)` rejects on any read that is not `ready` (`:141-153`); a failed read keeps the previous data except `unauthorized` (`:39-43`); `isCrewRecord` `:181`, `isCertificationsPayload` `:198` |
| 85 | Review round 2: Grep `"react"\|"react-dom"` in `ui/package.json`; Grep `activeTab\|ProfileHealthTab\|profileData=` in `AgentProfilePanel.tsx`; Read `useProfileResource.ts:186-215` | `^19.0.0` (`:27-28`); Health renders only while it is the effective tab (`:888`), the profile polls while Profile or Health shows (`:197-199`) and the poll is rescheduled after each read (`useProfileResource.ts:203-204`) |
| 86 | Review round 2: Grep (count) `\bcurrent\b\|\bfound\b\|setFound` in `ProfileHealthTab.tsx`; Grep `interface (Certification\|GrantForm)\b\|const EMPTY_GRANT` in `ToolCertifications.tsx` | 0, so the new names collide with nothing; `Certification` `:38`, `GrantForm` `:47`, `EMPTY_GRANT` `:56` |
| 87 | Review round 2 (F4): Grep (count of lines) `'[^']*\$\{` over this contract, before and after the repair; Grep `"[^"`]*\$\{` | before: 17 lines, one of them the plain-quoted vision URL (r2 `:546`); after: 16 lines (17 with this row, whose own text quotes the pattern), each match starting at a quote inside a template literal (for example `''` and `'Off'` inside `${…}` in 4.2 and row P4) or in prose before a code span; the double-quote match is `[data-testid="${stripTestId}"]`, inside 4.3's template literal |
| 88 | Review round 2: Grep `^[0-9]+\. ` (line numbers) over sections 6.1 to 6.12; Grep (count) section 14's row pattern `^\| [A-Z][0-9]+ \| (` + file or `(browser)` + `)` | cases 10, 4, 7, 16, 8, 6, 2, 3, 7, 4, 2, 7 = 76 (6.11's 2 appended, 74 in new files); 79 mutation rows, one contiguous table (80 after review round 3, row 93) |
| 89 | Review round 3 (R3-1): Read `ToolCertifications.tsx:36-215`; Grep `issued_by\|\.reason\|export ` in it; Read `ServiceRecord.tsx:107-123` | `interface Certification` `:38-45`, no `export` (the file's one `export` is the component, `:97`), fields `grant_id`, `tool_id`, `permission: string`, `is_restriction: boolean`, `reason: string` `:43`, `issued_by: string` `:44`; `issued_by` occurs only at `:44`; `reason` is read at `{c.reason && (` `:412` and `{c.reason}` `:413` (the other matches are `grant.reason`, `:193,347`); `ToolCert` `:109-118` has `reason?: string \| null` and `issued_by?: string \| null` (`:114-115`); `CertificationsPayload.certifications: ToolCert[]` `:120-122` |
| 90 | Review round 3 (R3-2): the same Read of `ToolCertifications.tsx` | `submitGrant` is a `useCallback` (`:170`): `setGrantError(null)` `:171`, then `Select a crew member first.` `:172-175`, `Tool is required.` `:176-179`, `Permission is required.` `:180-183`, each through `setGrantError`; deps `[selectedAgentId, grant, refreshCertifications]` `:213`; the selection effect `:164-168` clears `confirmRevokeId` and `rowError`, not `grantError`; the selection read writes `[]` for no member, a non-OK answer and a thrown read (`:137,143,149`) and a non-array payload as `[]` (`:147`) |
| 91 | Review round 3 (P6): Grep `tool-grant-submit\|tool-agent-select\|findBy\|waitFor\|^\s*it\(` in `ToolCertifications.test.tsx`; Read it `:20-199` | the stub answers every `/api/crew/{id}/tools` GET with `CERTS` (`grant-1`, `:40-49,63-67`); `:102`, `:168` and `:188` change `tool-agent-select` and click `tool-grant-submit` with no wait for the list (`:107-110`, `:172-178`, `:192-194`); `:131` and `:148` await `tool-cert-grant-1` before pressing (`:136`, `:153`); `:120` submits with no tool, so `Tool is required` precedes the gate and it needs no change |
| 92 | Review round 3 (R3-3): Grep `typescript` in `ui/package.json`; Grep `"node_modules/typescript": \{` in `ui/package-lock.json` | `"typescript": "^5.7.0"` (`ui/package.json:44`); resolved `5.9.3` (`ui/package-lock.json:6250-6251`); aliased-condition narrowing exists since TypeScript 4.4, so `checked ? found.value : base` narrows `found` (both `const`, 4.8) |
| 93 | Review round 3: Grep (content) section 14's row pattern `^\| [A-Z][0-9]+ \| (` + file or `(browser)` + `)`; Grep each literal `old` of rows T1 to T6 and E1 to E6 over this contract | 87 matches: 7 are 5.5's pins P1 to P7, 80 are section 14's rows, contiguous from S1 to B5; T6 is the one new row. Within 4.6's text each T `old` occurs on one line (T1 `:589`, T2 and T3 `:591`, T4 `:582`, T5 `:594`, T6 `:586`), and within 4.8's each E `old` on one line (E1 `:625`, E2 `:666`, E3 and E4 `:644`, E5 `:657`, E6 `:658`); the repair changed no text of 4.1 to 4.5, 4.7 or 4.9 to 4.11, which hold the other rows' anchors |

### Absence Verified (2026-12-13)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | No route or UI reports a cooldown's source or a Counselor's reason | Grep `cooldown_reason\|cooldownReason` in `src/probos/routers/**` and `ui/src/**` | 0 | yes (the reason exists only inside `proactive.py`) |
| 2 | No other importer of `SettingsConfirmStrip` | Grep `SettingsConfirmStrip` in `ui/` | `SettingsPanel.tsx:17`, `SettingsSidebar.tsx:11`, the guard `:28,60,310`, and its own file | yes |
| 3 | No other production edit-mode `CapabilityPanel` | Grep `<CapabilityPanel` in `ui/src` | `ServiceRecord.tsx:467` (edit), `ProfileServiceTab.tsx:211` (inspect), tests | yes |
| 4 | No `<form>`, `type="submit"` or `onSubmit` in `personnel/` | Grep `<form\|type="submit"\|onSubmit` in `ui/src/components/personnel` | 0 | yes |
| 5 | No test renders `ProfileHealthTab` | row 56 | 0 | yes |
| 6 | No F201 or above on #2034 or #1366 | rows 3, 4 | F200 only | yes (snapshot) |
| 7 | No `ORDER BY` at the permission cache load | row 16 | none at `:88-90` | yes |
| 8 | No importer of `fetchCatalog` outside the Locker | row 45 | 0 | yes |
| 9 | No tracked UI file names port 5223 | row 41 | 0 | yes (whether anything listens on it was not checked; M4 checks before the first run) |
| 10 | The editor's, the vision row's and Tool Certifications' reads do not poll | row 79 | 0 timers or `pollWhen` in the three files | yes (at the base; S4 adds none) |
| 11 | Nothing writes Tool Certifications' list except `refreshCertifications` | row 77 | four `setCertifications(` calls, all inside `refreshCertifications` `:135-151` | yes; its callers are the selection effect and the two writes S4 replaces |
| 12 | Personnel has no production opener outside the Bridge's station and the profile room's Service tab | row 81 | `stations.tsx:130`, `ProfileServiceTab.tsx:201` | yes (the store's own lines aside) |

---

## 26. Drift: the plan and the first answer against the code at `e85f6a4b0`

1. The anchors of F156, F157, F158 and F162 moved; the current lines are in section 1. The #2034 comment cites `useStore.ts:1140` for the default rectangle, which is now `:1212`.
2. "Today's Service tab is a one-click optimistic write" no longer holds: S1a made it inspect-only (`ProfileServiceTab.tsx:211`). The one-click writes are in Personnel (section 1).
3. Plan 4.4 calls tool certifications and skills "switches". Certifications are a form with a two-press revoke, and "skills" means both the cognitive skill grants (`CapabilityPanel`) and the developmental records (`SkillManagement`).
4. P-D7's "source layer" is the capabilities route's `source`. R5 (browser refusals) is unrelated, so "policy links where R5 exists" means none in S4.
5. The capabilities route has no precondition and no 409 (F202).
6. The host's slot rule and the band's `isCurrent` do not apply to Personnel, Metrics or the Locker.
7. The Off/On semantics (F201 → #2146).
8. **New in this call:** the first answer's vision sentence ("Now: this crew member") is wrong. The live flip is per agent type too (`crew_profile.py:831-836`), so W7 says type-wide, now and after a restart.
9. **New:** the measurement says the route lists records "in issue order". That holds for its DB-less store. After a restart the order rests on the cache load, which has no `ORDER BY` (`permissions.py:88-90`; F207). S4-D14 therefore infers nothing from order.
10. **New:** the first answer's enumeration of writes missed the room's vision button (`AgentProfilePanel.tsx:254`; F208, S4-D9).
11. **New:** the measurement's browser sections arrived while this contract was drafted. They confirm the first answer's 768 rule and set S4-D11's constants (640, from the measured 262 px (261 docked) and 48 px offsets). They add one defect the first answer did not name: Metrics' controls lie outside its window at 390 (S4-D10's header wrap).
12. **New:** the plan's "about 58" cases are 76 (72 before review round 1 appended 6.3-6, 73 before review round 2 appended 6.3-7, 6.6-6 and 6.12-7): four hosts, the hook, the Textarea, and three reads moved onto `ResourceState`.
13. **New:** the first answer kept a raw textarea, which the guard forbids (S4-D13).
14. **New:** the first answer listed F171 as closed by S4; S4-D9 leaves it, and the StandingOrders half of F174, open.
15. **New:** the first answer listed F176 (Metrics' missing "Stale" marker) as closed by S4; no S4 change addresses it, so it stays open (section 22).
16. `docs/development/capability-affordance-layer.md:180` ("optimistic with revert-on-failure") no longer describes Personnel after S4 (section 17).
