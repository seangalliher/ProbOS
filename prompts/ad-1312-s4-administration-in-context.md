# AD-1312 slice 4: administration in context

**One line.** Personnel's authority edits (a crew member's tool, skill and mesh-capability rows, ambient vision, tool certifications) and the profile's proactive-cooldown slider stop writing on one press: each press opens a one-change draft that names the crew member, the item, the value now and the change, where the value comes from and what the ship will actually do, with Apply and Discard. Apply reads the item fresh, writes once with today's route, body and reason, and reads again, and the row shows only what the ship reports. The crew member's pending capability requests appear in their Service Record through the shared card. Trust leaves the Health tab for a captioned "reported" row. Personnel, Metrics and the Ship's Locker join the one overlay lifecycle, Personnel fits narrow windows without rewriting its stored layout, and the native fields and raw buttons of the files S4 scans move onto the shared controls (the Clinical view's one textarea stays, F205).

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5, through the bridge), 2026-12-13
**Revised by:** claude-architect (Claude Code, Opus 5.5, through the bridge), 2026-12-13, review rounds 1 to 3

| | |
|---|---|
| Issue | #1366 (AD-1312), program #1360. The PR says `Refs #1366.` and closes nothing. S4 is the last cut of the plan (S1a #2126, S1b #2132, S2 #2140 and S3 #2147 are merged). |
| Plan | `prompts/ad-1312-plan-contextual-crew-knowledge-and-administration.md`: the S4 row at `:25`, P-D7 at `:43`, P-D8 at `:44`, section 4.4 at `:107-109`, the dependency row at `:121`. Section 26 lists every plan claim that no longer holds. |
| Status | **Built (2026-12-14).** M0 to M5 are done and reviewed (M5 restated the tool and skill drafts for #2146's repair, which landed on `origin/main` as #2155 during the build), pin P8 is in (the one neighbouring browser spec that named a changed control), the browser spec and the mutation campaign (97 rows: 92 Vitest rows, the 91 of parts A to E and the new P15, with the M5 rerun in part G, and the 5 browser rows of part F) are done, section 14 carries the manifest, section 27 records the commits and the review rounds, section 28 records where the build departed from this contract, the campaign of record, the run series and the follow-ups F211 to F224. |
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

**Manifest of the campaign of record (2026-12-14, generated by the orchestrator's script from the table above and the built files, each `old` counted by git in the blob at its part's base ref; the orchestrator inserted it verbatim).** 96 lines in 6 lists, one line per edit and one edit per row: the row, the part, the file, the anchor (the line of the built file that holds `old`; for the browser rows, the Vitest row whose edit they repeat), `old`, `new`, and the number of times `old` occurs in that file at the part's base ref, counted by a search of the blob and not recalled: it is 1 on every line. `departure:` marks the 7 rows whose contract anchor is not the built line (the line the row mutates is the one quoted). The browser rows `B1` to `B5` repeat the edits of `L1`, `Q1`, `E4`, `M2` and `M5` and run the whole browser spec, with the killer named in the table above. Section 28 records the campaign of record, its counts and each row's killer.

*Part A: Vitest rows S1 to S6, P1 to P14, H1 to H8 and H11, at M3a `4ddcf39fe`* (mut-manifest-1312s4-a.md, 29 edits)

- row `S1` | part S4A | `ui/src/components/ui/ConfirmStrip.tsx` | anchor: `if (!pending) onCancel();` | old: `if (!pending) onCancel();` | new: `onCancel();` | count: 1
- row `S2` | part S4A | `ui/src/components/ui/ConfirmStrip.tsx` | anchor: `const confirm = (): void => { if (!confirmDisabled) onConfirm(); };` | old: `if (!confirmDisabled) onConfirm();` | new: `onConfirm();` | count: 1
- row `S3` | part S4A | `ui/src/components/ui/ConfirmStrip.tsx` | anchor: `` <Button data-testid={`${testId}-confirm`} pending={pending} aria-disabled={confirmDisabled || undefined} onClick={confirm} style={STRIP_BUTTON}>{confirmLabel}</Button> `` | old: ` aria-disabled={confirmDisabled || undefined}  ` | new: (empty) | count: 1 | departure: the contract's anchor was `<Button data-testid={`
- row `S4` | part S4A | `ui/src/components/ui/ConfirmStrip.tsx` | anchor: `useLayoutEffect(() => { if (focusCancelOnMount) cancel.current?.focus(); }, []);` | old: ` if (focusCancelOnMount)  ` | new: (empty) | count: 1
- row `S5` | part S4A | `ui/src/components/ui/ConfirmStrip.tsx` | anchor: `{status !== undefined && <span role="status">{status ?? ''}</span>}` | old: `status !== undefined &&` | new: `status &&` | count: 1
- row `S6` | part S4A | `ui/src/components/ui/ConfirmStrip.tsx` | anchor: `` <Button ref={cancel} data-testid={`${testId}-cancel`} pending={pending} onClick={onCancel} style={STRIP_BUTTON}>{cancelLabel}</Button> `` | old: `pending={pending} onClick={onCancel}` | new: `onClick={onCancel}` | count: 1 | departure: the contract's anchor was `<Button ref={cancel} data-testid={`
- row `P1` | part S4A | `ui/src/components/crew/accessDraft.ts` | anchor: `if (draft.agentId !== agentId) return 'foreign';` | old: `if (draft.agentId !== agentId) return 'foreign';` | new: (empty) | count: 1
- row `P2` | part S4A | `ui/src/components/crew/accessDraft.ts` | anchor: `return current === draft.from ? 'open' : 'stale';` | old: `current === draft.from ? 'open' : 'stale'` | new: `'open'` | count: 1
- row `P3` | part S4A | `ui/src/components/crew/accessDraft.ts` | anchor: `const records = rows.filter(row => row.id === toolId);` | old: `rows.filter(row => row.id === toolId)` | new: `rows.filter(() => true)` | count: 1
- row `P4` | part S4A | `ui/src/components/crew/accessDraft.ts` | anchor: `` return records.map(row => `${row.grant_id ?? ''}:${row.source}:${row.permission ?? ''}:${String(row.granted)}`).join('|'); `` | old: `:${row.permission ?? ''}` | new: (empty) | count: 1
- row `P5` | part S4A | `ui/src/components/crew/accessDraft.ts` | anchor: `` const key = typeof row.grant_id === 'string' && row.grant_id !== '' ? row.grant_id : `${row.id}#${occurrence}`; `` | old: `typeof row.grant_id === 'string' && row.grant_id !== ''` | new: `false` | count: 1
- row `P6` | part S4A | `ui/src/components/crew/accessDraft.ts` | anchor: `` case 404: return `Refused: ${why}. Nothing changed.`; `` | old: ` case 404:  ` | new: ` case 4040:  ` | count: 1 | departure: the contract's anchor was `case 404: return`
- row `P7` | part S4A | `ui/src/components/crew/accessDraft.ts` | anchor: `` case 503: return `Unavailable: ${why}. Nothing changed; Apply can be tried again.`; `` | old: ` case 503:  ` | new: ` case 5030:  ` | count: 1 | departure: the contract's anchor was `case 503: return`
- row `P8` | part S4A | `ui/src/components/crew/accessDraft.ts` | anchor: `const detail = typeof raw === 'string' ? raw : null;` | old: `typeof raw === 'string' ? raw : null` | new: `raw === undefined ? null : String(raw)` | count: 1
- row `P9` | part S4A | `ui/src/components/crew/accessDraft.ts` | anchor: `return fresh.some(row => row.granted === enabled && row.permission === 'read') ? 'applied' : 'unchanged';` | old: `  && row.permission === 'read' ` | new: (empty) | count: 1
- row `P10` | part S4A | `ui/src/components/crew/accessDraft.ts` | anchor: `return kind === 'skill' && enabled ? 'inert' : 'unchanged';` | old: `kind === 'skill' && enabled ? 'inert' : 'unchanged'` | new: `'unchanged'` | count: 1
- row `P11` | part S4A | `ui/src/components/crew/accessDraft.ts` | anchor: `case 'tool': return draft.enabled ? W2_TOOL_GRANT : W1_TOOL_RESTRICT;` | old: `W2_TOOL_GRANT : W1_TOOL_RESTRICT` | new: `W1_TOOL_RESTRICT : W2_TOOL_GRANT` | count: 1
- row `P12` | part S4A | `ui/src/components/crew/accessDraft.ts` | anchor: `` case 'vision': return draft.agentType ? `Sets ambient vision for crew type ${draft.agentType}: every crew member of that type, now and after a restart.` : W7B_VISION_UNTYPED; `` | old: `draft.agentType ?` | new: `false ?` | count: 1
- row `P13` | part S4A | `ui/src/components/crew/accessDraft.ts` | anchor: `` return rest === 0 ? `${minutes} min` : `${minutes} min ${rest} s`; `` | old: `rest === 0 ?` | new: `true ?` | count: 1 | departure: the contract's anchor was `return rest === 0 ?`
- row `P14` | part S4A | `ui/src/components/crew/accessDraft.ts` | anchor: `return after.some(cert => cert.grant_id === grantId) ? 'unchanged' : 'applied';` | old: `'unchanged' : 'applied'` | new: `'applied' : 'unchanged'` | count: 1
- row `H1` | part S4A | `ui/src/components/crew/AccessDraftStrip.tsx` | anchor: `if (access !== null && (!active || access.draft.agentId !== agentId)) setAccess(null);` | old: `if (access !== null && (!active || access.draft.agentId !== agentId)) setAccess(null);` | new: (empty) | count: 1
- row `H2` | part S4A | `ui/src/components/crew/AccessDraftStrip.tsx` | anchor: `if (access !== null && (!active || access.draft.agentId !== agentId)) setAccess(null);` | old: ` !active ||  ` | new: (empty) | count: 1
- row `H3` | part S4A | `ui/src/components/crew/AccessDraftStrip.tsx` | anchor: `if (live !== null && live.draft.rowKey !== draft.rowKey) return;` | old: `if (live !== null && live.draft.rowKey !== draft.rowKey) return;` | new: (empty) | count: 1
- row `H4` | part S4A | `ui/src/components/crew/AccessDraftStrip.tsx` | anchor: `if (live === null || live.applying) return;` | old: `if (live === null || live.applying) return;` | new: `if (live === null) return;` | count: 1
- row `H5` | part S4A | `ui/src/components/crew/AccessDraftStrip.tsx` | anchor: `focusOpener(live.draft.rowKey);` | old: `focusOpener(live.draft.rowKey);` | new: (empty) | count: 1
- row `H6` | part S4A | `ui/src/components/crew/AccessDraftStrip.tsx` | anchor: `if (current.current?.draft !== draft) return;` | old: `if (current.current?.draft !== draft) return;` | new: (empty) | count: 1
- row `H7` | part S4A | `ui/src/components/crew/AccessDraftStrip.tsx` | anchor: `setAccess(live => (live !== null && live.draft === draft ? { ...live, applying: false, message } : live));` | old: `  && live.draft === draft ? { ...live, applying: false, message } ` | new: `  ? { ...live, applying: false, message } ` | count: 1
- row `H8` | part S4A | `ui/src/components/crew/AccessDraftStrip.tsx` | anchor: `if (live === null || live.draft !== draft || live.applying) return false;` | old: `  || live.applying) return false; ` | new: `) return false;` | count: 1
- row `H11` | part S4A | `ui/src/components/crew/AccessDraftStrip.tsx` | anchor: `useLayoutEffect(() => () => { current.current = null; }, []);` | old: `{ current.current = null; }` | new: `{}` | count: 1

*Part B: Vitest rows H9, H10 and C1 to C13, at M3a `4ddcf39fe`* (mut-manifest-1312s4-b.md, 15 edits)

- row `H9` | part S4B | `ui/src/components/crew/AccessDraftStrip.tsx` | anchor: `outcome: outcome !== null && outcome.agentId === agentId ? outcome.text : null,` | old: `  && outcome.agentId === agentId ` | new: (empty) | count: 1
- row `H10` | part S4B | `ui/src/components/crew/AccessDraftStrip.tsx` | anchor: `confirmDisabled={status !== 'open'}` | old: `status !== 'open'` | new: `false` | count: 1
- row `C1` | part S4B | `ui/src/components/profile/CapabilityPanel.tsx` | anchor: `if (fingerprintIn(draft, before) !== draft.from) {` | old: `fingerprintIn(draft, before) !== draft.from` | new: `false` | count: 1
- row `C2` | part S4B | `ui/src/components/profile/CapabilityPanel.tsx` | anchor: `if (!host.isCurrent(draft)) return;` | old: `if (!host.isCurrent(draft)) return;` | new: (empty) | count: 1
- row `C3` | part S4B | `ui/src/components/profile/CapabilityPanel.tsx` | anchor: `const refusal = answer === null ? null : refusalMessage(answer);` | old: `answer === null ? null : refusalMessage(answer)` | new: `null` | count: 1
- row `C4` | part S4B | `ui/src/components/profile/CapabilityPanel.tsx` | anchor: `if (via !== 'answer' && confirmIn(draft, before, after) !== 'applied') host.settle(draft, text);` | old: ` via !== 'answer' &&  ` | new: ` false &&  ` | count: 1
- row `C5` | part S4B | `ui/src/components/profile/CapabilityPanel.tsx` | anchor: `showRows(draft.agentId, before);` | old: `showRows(draft.agentId, before);` | new: (empty) | count: 1
- row `C6` | part S4B | `ui/src/components/profile/CapabilityPanel.tsx` | anchor: `const showRows = (identity: string, data: CapabilitiesResponse): void => setRead(previous => (previous.identity === identity ? readyRead(identity, data) : previous));` | old: `previous.identity === identity ?` | new: `true ?` | count: 1
- row `C7` | part S4B | `ui/src/components/profile/CapabilityPanel.tsx` | anchor: `tools.map((c, index) => <Fragment key={toolIds[index].key}>{toolRow(c, toolIds[index])}</Fragment>)` | old: `key={toolIds[index].key}` | new: `key={c.id}` | count: 1
- row `C8` | part S4B | `ui/src/components/profile/CapabilityPanel.tsx` | anchor: `tools.map((c, index) => <CapabilityInspectRow key={inspectToolIds[index].key} cap={c} kind="tool" />)` | old: `key={inspectToolIds[index].key}` | new: `key={c.id}` | count: 1
- row `C9` | part S4B | `ui/src/components/profile/CapabilityPanel.tsx` | anchor: `aria-disabled={blocked ? true : undefined}` | old: `blocked ? true : undefined` | new: `undefined` | count: 1
- row `C10` | part S4B | `ui/src/components/profile/CapabilityPanel.tsx` | anchor: `data-access-opener={rowKey}` | old: `data-access-opener={rowKey}` | new: `data-x={rowKey}` | count: 1
- row `C11` | part S4B | `ui/src/components/profile/CapabilityPanel.tsx` | anchor: `reason: enabled ? 'Captain enabled capability' : 'Captain disabled capability',` | old: `'Captain enabled capability'` | new: `'Captain enabled'` | count: 1
- row `C12` | part S4B | `ui/src/components/profile/CapabilityPanel.tsx` | anchor: `else host.finish(draft, text, 'cap-draft', !openerKeys(after).has(draft.rowKey));` | old: `, !openerKeys(after).has(draft.rowKey)` | new: (empty) | count: 1
- row `C13` | part S4B | `ui/src/components/profile/CapabilityPanel.tsx` | anchor: `host.finish(draft, REREAD_FAILED, 'cap-draft', !openerKeys(before).has(draft.rowKey));` | old: `, !openerKeys(before).has(draft.rowKey)` | new: (empty) | count: 1

*Part C: Vitest rows H12, R1 to R5, T1 to T6, K1 and K2, at M3b `d8cd2d380`* (mut-manifest-1312s4-c.md, 14 edits)

- row `H12` | part S4C | `ui/src/components/crew/AccessDraftStrip.tsx` | anchor: `useLayoutEffect(() => { if (relocated && (document.activeElement === null || document.activeElement === document.body)) host.discardRef.current?.focus(); }, []);` | old: `(document.activeElement === null || document.activeElement === document.body)` | new: `true` | count: 1
- row `R1` | part S4C | `ui/src/components/personnel/ServiceRecord.tsx` | anchor: `const rows = (resource.data?.requests.filter(isCapabilityRequestView) ?? []).filter(row => row.agent_id === agentId);` | old: `.filter(row => row.agent_id === agentId)` | new: (empty) | count: 1
- row `R2` | part S4C | `ui/src/components/personnel/ServiceRecord.tsx` | anchor: `const ids = [...byId.keys(), ...[...feedback.entries()].filter(([id, entry]) => !byId.has(id) && entry.outcome.request.agent_id === agentId).map(([id]) => id)];` | old: `  && entry.outcome.request.agent_id === agentId ` | new: (empty) | count: 1
- row `R3` | part S4C | `ui/src/components/personnel/ServiceRecord.tsx` | anchor: `{ids.map(id => <CapabilityRequestCard key={id} requestId={id} request={byId.get(id)} onRetired={() => regionRef.current?.focus()} />)}` | old: `regionRef.current?.focus()` | new: `undefined` | count: 1 | departure: the contract's anchor was `onRetired={() => regionRef.current?.focus()}`
- row `R4` | part S4C | `ui/src/components/crew/TrustReading.ts` | anchor: `` if (score !== null) return `${Math.round(score * 100)}%`; `` | old: `score !== null` | new: `score` | count: 1 | departure: the contract's anchor was `if (score !== null) return`
- row `R5` | part S4C | `ui/src/components/personnel/ServiceRecord.tsx` | anchor: `reason: next ? 'Captain granted ambient vision' : 'Captain revoked ambient vision',` | old: `'Captain granted ambient vision'` | new: `'Captain granted'` | count: 1
- row `T1` | part S4C | `ui/src/components/personnel/ToolCertifications.tsx` | anchor: `permission: draft.isRestriction ? 'none' : draft.permission,` | old: `draft.isRestriction ? 'none' : draft.permission` | new: `draft.permission` | count: 1
- row `T2` | part S4C | `ui/src/components/personnel/ToolCertifications.tsx` | anchor: `if (reset) setGrant(EMPTY_GRANT);` | old: `if (reset) setGrant(EMPTY_GRANT);` | new: (empty) | count: 1
- row `T3` | part S4C | `ui/src/components/personnel/ToolCertifications.tsx` | anchor: `if (reset) setGrant(EMPTY_GRANT);` | old: ` if (reset)  ` | new: (empty) | count: 1
- row `T4` | part S4C | `ui/src/components/personnel/ToolCertifications.tsx` | anchor: `const certifications = certs.agentId === selectedAgentId ? certs.rows : null;` | old: `certs.agentId === selectedAgentId ? certs.rows : null` | new: `certs.rows` | count: 1
- row `T5` | part S4C | `ui/src/components/personnel/ToolCertifications.tsx` | anchor: `if (!host.isCurrent(draft)) return; // revoke: before the gone check and the DELETE` | old: `if (!host.isCurrent(draft)) return; // revoke` | new: `// revoke` | count: 1
- row `T6` | part S4C | `ui/src/components/personnel/ToolCertifications.tsx` | anchor: `if (certifications === null) { setGrantError('Tool qualifications were still loading. Try again.'); return; }` | old: `if (certifications === null) { setGrantError('Tool qualifications were still loading. Try again.'); return; }` | new: (empty) | count: 1
- row `K1` | part S4C | `ui/src/components/personnel/SkillManagement.tsx` | anchor: `&& Number.isFinite(member.proficiency)` | old: `Number.isFinite(member.proficiency)` | new: `true` | count: 1
- row `K2` | part S4C | `ui/src/components/personnel/SkillManagement.tsx` | anchor: `if (!agentId || live.current === null || live.current.agentId !== agentId) return;` | old: `  || live.current.agentId !== agentId ` | new: (empty) | count: 1

*Part D: Vitest rows Q1 to Q4, L1 to L5, M1 to M10, G1, R6, R7, W1, W2, N1, D1 and V1, at M3b `d8cd2d380`* (mut-manifest-1312s4-d.md, 27 edits)

- row `Q1` | part S4D | `ui/src/components/personnel/personnelRect.ts` | anchor: `if (innerWidth < PERSONNEL_FULL_BELOW) return placed(0, TOP_BAND_BOTTOM, innerWidth, usable, true);` | old: `innerWidth < PERSONNEL_FULL_BELOW` | new: `false` | count: 1
- row `Q2` | part S4D | `ui/src/components/personnel/personnelRect.ts` | anchor: `const top = clamp(finite(stored.y, PERSONNEL_DEFAULT_RECT.y), TOP_BAND_BOTTOM, innerHeight - height);` | old: `TOP_BAND_BOTTOM, innerHeight - height` | new: `0, innerHeight - height` | count: 1
- row `Q3` | part S4D | `ui/src/components/personnel/personnelRect.ts` | anchor: `const width = Math.min(finite(stored.w, PERSONNEL_DEFAULT_RECT.w), innerWidth);` | old: `finite(stored.w, PERSONNEL_DEFAULT_RECT.w)` | new: `stored.w` | count: 1
- row `Q4` | part S4D | `ui/src/components/personnel/personnelRect.ts` | anchor: `{ left, top, width, height, full, stacked: width < PERSONNEL_PANES_STACK_BELOW }` | old: `width < PERSONNEL_PANES_STACK_BELOW` | new: `false` | count: 1
- row `L1` | part S4D | `ui/src/components/personnel/CrewPersonnelConsole.tsx` | anchor: `onKeyDown={lifecycle.onKeyDown}` | old: `onKeyDown={lifecycle.onKeyDown}` | new: (empty) | count: 1
- row `L2` | part S4D | `ui/src/components/personnel/CrewPersonnelConsole.tsx` | anchor: `fallbackFocus: () => navFocusTarget('crew'),` | old: `navFocusTarget('crew')` | new: `null` | count: 1
- row `L3` | part S4D | `ui/src/components/personnel/CrewPersonnelConsole.tsx` | anchor: `<ServiceRecord agentId={selected.agent_id} summary={selected} active={open} />` | old: `  summary={selected} active={open} ` | new: `  summary={selected} ` | count: 1
- row `L4` | part S4D | `ui/src/components/personnel/CrewPersonnelConsole.tsx` | anchor: `aria-current={isSel ? 'true' : undefined}` | old: `isSel ? 'true' : undefined` | new: `undefined` | count: 1
- row `M1` | part S4D | `ui/src/components/BehavioralMetricsPanel.tsx` | anchor: `onKeyDown={lifecycle.onKeyDown}` | old: `onKeyDown={lifecycle.onKeyDown}` | new: (empty) | count: 1
- row `M5` | part S4D | `ui/src/components/BehavioralMetricsPanel.tsx` | anchor: `display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', rowGap: 6,` | old: `justifyContent: 'space-between', flexWrap: 'wrap',` | new: `justifyContent: 'space-between',` | count: 1
- row `M2` | part S4D | `ui/src/components/bridge/ShipsLockerPanel.tsx` | anchor: `position: 'fixed', top: TOP_BAND_BOTTOM, left: 0, right: 0, bottom: 0, zIndex: 30, background: 'rgba(6,6,12,0.94)',` | old: `top: TOP_BAND_BOTTOM` | new: `top: 0` | count: 1
- row `M3` | part S4D | `ui/src/components/bridge/ShipsLockerPanel.tsx` | anchor: `&& isTextList(tool.held_by);` | old: `isTextList(tool.held_by)` | new: `true` | count: 1
- row `M4` | part S4D | `ui/src/components/bridge/ShipsLockerPanel.tsx` | anchor: `onRetry={() => { catalogRef.current?.focus(); setCatalogAttempt(n => n + 1); }}` | old: `onRetry={() => { catalogRef.current?.focus(); setCatalogAttempt(n => n + 1); }}` | new: `onRetry={() => { setCatalogAttempt(n => n + 1); }}` | count: 1
- row `G1` | part S4D | `ui/src/components/ui/__tests__/convertedAreas.guard.test.ts` | anchor: `const SHARED_CONTROL_IMPORT = /from\s+['"](?:\.{1,2}\/ui\/|\.\/)(?:Button|IconButton|Disclosure|Toggle|Field|Input|Select|Range|Textarea)['"]/;` | old: `|\.\/` | new: (empty) | count: 1
- row `M6` | part S4D | `ui/src/components/BehavioralMetricsPanel.tsx` | anchor: `<ResourceStatus label="Behavioral metrics" state={resource} onRetry={() => { rootRef.current?.focus(); refresh(); }} />` | old: ` state={resource} onRetry={() => { rootRef.current?.focus();  ` | new: ` state={resource} onRetry={() => {  ` | count: 1
- row `M7` | part S4D | `ui/src/components/BehavioralMetricsPanel.tsx` | anchor: `<ResourceStatus label="Metric history" state={historyResource} onRetry={() => { rootRef.current?.focus(); refresh(); }} />` | old: ` state={historyResource} onRetry={() => { rootRef.current?.focus();  ` | new: ` state={historyResource} onRetry={() => {  ` | count: 1
- row `M8` | part S4D | `ui/src/components/bridge/ShipsLockerPanel.tsx` | anchor: `<ResourceStatus label="Capability packs" state={packs} onRetry={() => { catalogRef.current?.focus(); loadPacks(); }} />` | old: `catalogRef.current?.focus(); loadPacks();` | new: `loadPacks();` | count: 1
- row `M9` | part S4D | `ui/src/components/bridge/ShipsLockerPanel.tsx` | anchor: `<ResourceStatus label="Pack components" state={detail} onRetry={() => { catalogRef.current?.focus(); loadDetail(p.name); }} />` | old: `catalogRef.current?.focus(); loadDetail(p.name);` | new: `loadDetail(p.name);` | count: 1
- row `M10` | part S4D | `ui/src/components/bridge/ShipsLockerPanel.tsx` | anchor: `style={{ cursor: 'pointer', color: '#c8d0e0', flexBasis: 160, flexShrink: 0, overflowWrap: 'anywhere' }}` | old: `flexShrink: 0, overflowWrap: 'anywhere'` | new: `flexShrink: 0` | count: 1
- row `L5` | part S4D | `ui/src/components/personnel/CrewPersonnelConsole.tsx` | anchor: `onRetry={() => { rootRef.current?.focus(); void readRoster(); }}` | old: `rootRef.current?.focus(); void readRoster();` | new: `void readRoster();` | count: 1
- row `R6` | part S4D | `ui/src/components/personnel/ServiceRecord.tsx` | anchor: `onRetry={() => { recordStatusRef.current?.focus(); setRecordAttempt((n) => n + 1); }}` | old: ` recordStatusRef.current?.focus();  ` | new: (empty) | count: 1
- row `R7` | part S4D | `ui/src/components/personnel/ServiceRecord.tsx` | anchor: `onRetry={() => { qualificationsRef.current?.focus(); setCertAttempt((n) => n + 1); }}` | old: ` qualificationsRef.current?.focus();  ` | new: (empty) | count: 1
- row `W1` | part S4D | `ui/src/components/personnel/RolePicker.tsx` | anchor: `<Field label="Apply to crew member" style={{ marginBottom: 14, width: 'fit-content', minWidth: 240 }}>` | old: `minWidth: 240` | new: `minWidth: 0` | count: 1
- row `W2` | part S4D | `ui/src/components/personnel/ToolCertifications.tsx` | anchor: `<div style={{ minWidth: 200 }}>` | old: `minWidth: 200` | new: `minWidth: 0` | count: 1
- row `N1` | part S4D | `ui/src/components/personnel/StandingOrders.tsx` | anchor: `aria-label="Issue a Captain's order..."` | old: `aria-label="Issue a Captain's order..."` | new: `aria-label="Issue a Captain's order"` | count: 1
- row `D1` | part S4D | `ui/src/components/personnel/SkillCoverage.tsx` | anchor: `const expandable = s.holders.length > 0;` | old: `s.holders.length > 0` | new: `true` | count: 1
- row `V1` | part S4D | `ui/src/components/personnel/SkillCoverage.tsx` | anchor: `const retry = (): void => { regionRef.current?.focus(); load(); };` | old: ` regionRef.current?.focus();  ` | new: (empty) | count: 1

*Part E: Vitest rows E1 to E6, at M4a `2fd26c7c0`* (mut-manifest-1312s4-e.md, 6 edits)

- row `E1` | part S4C | `ui/src/components/profile/ProfileHealthTab.tsx` | anchor: `event.preventDefault();` | old: `event.preventDefault();` | new: (empty) | count: 1
- row `E2` | part S4C | `ui/src/components/profile/ProfileHealthTab.tsx` | anchor: `body: JSON.stringify({ cooldown: draft.seconds }),` | old: `JSON.stringify({ cooldown: draft.seconds })` | new: `JSON.stringify({ cooldown: draft.seconds + 30 })` | count: 1
- row `E3` | part S4C | `ui/src/components/profile/ProfileHealthTab.tsx` | anchor: `status={draftStatus(draft, agent.id, currentCooldown === null ? null : String(currentCooldown))}` | old: `draftStatus(draft, agent.id, currentCooldown === null ? null : String(currentCooldown))` | new: `draftStatus(draft, agent.id, draft.from)` | count: 1
- row `E4` | part S4C | `ui/src/components/profile/ProfileHealthTab.tsx` | anchor: `focusDiscardOnMount={false}` | old: `{false}` | new: `{true}` | count: 1
- row `E5` | part S4C | `ui/src/components/profile/ProfileHealthTab.tsx` | anchor: `if (String(fresh.proactiveCooldown) !== draft.from) {` | old: `String(fresh.proactiveCooldown) !== draft.from` | new: `false` | count: 1
- row `E6` | part S4C | `ui/src/components/profile/ProfileHealthTab.tsx` | anchor: `setFound({ draft, value: fresh.proactiveCooldown });` | old: `setFound({ draft, value: fresh.proactiveCooldown });` | new: (empty) | count: 1

*Part F: browser rows B1 to B5, on the M4b candidate (frozen as `refs/review/ad1312s4-m4b2`, committed as `4814c93fe`)* (mut-manifest-1312s4-f.md, 5 edits)

- row `B1` | part S4F | `ui/src/components/personnel/CrewPersonnelConsole.tsx` | anchor: as L1 | old: `onKeyDown={lifecycle.onKeyDown}` | new: (empty) | count: 1
- row `B2` | part S4F | `ui/src/components/personnel/personnelRect.ts` | anchor: as Q1 | old: `innerWidth < PERSONNEL_FULL_BELOW` | new: `false` | count: 1
- row `B3` | part S4F | `ui/src/components/profile/ProfileHealthTab.tsx` | anchor: as E4 | old: `{false}` | new: `{true}` | count: 1
- row `B4` | part S4F | `ui/src/components/bridge/ShipsLockerPanel.tsx` | anchor: as M2 | old: `top: TOP_BAND_BOTTOM` | new: `top: 0` | count: 1
- row `B5` | part S4F | `ui/src/components/BehavioralMetricsPanel.tsx` | anchor: as M5 | old: `justifyContent: 'space-between', flexWrap: 'wrap',` | new: `justifyContent: 'space-between',` | count: 1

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
| F201 | **Reference row: #2146, resolved by #2155 (BF-1061) before S4 merged; M5 restated W1 to W4, D7 and T5 and removed T7 (section 28). Nothing to file.** | `src/probos/routers/agents.py` `set_agent_capability` at HEAD; `tests/test_bf1061_capability_switch_effect.py` | Resolved (was High: #2146's label `bug`) | none (resolved by #2155) |
| F202 | No compare-and-set on the capability, vision, cooldown and certification routes: a value can change between the fresh read and the write. | `agents.py:1801-1889,1145-1201,427-440`; `crew.py:402-462` (no precondition, no 409; section 25 row 12) | Medium | the main lane |
| F203 | The Captain cannot give a reason for a capability or vision change; the route accepts one (`reason` ≤ 280) and the UI sends fixed text. | `api_models.py:472-485,463-469`; `CapabilityPanel.tsx:98`; `ServiceRecord.tsx:378` | Low | a later UI slice |
| F204 | Role apply has no draft: one press applies a role template. | `RolePicker.tsx:119-120` | Medium | a later UI slice |
| F205 | `ClinicalPanel`'s one native field (a textarea) is not on the primitives; Personnel's Clinical view is the only unscanned Personnel view. | `ClinicalPanel.tsx:725` (section 25, row 67: the one native field in `components/clinical/`) | Low | a later UI slice |
| F206 | The cooldown write deletes a Counselor's saved reason, and no route reports the cooldown's source. | `proactive.py:1053-1060`; `agents.py:397`; Absence 1 | Medium | the main lane |
| F207 | The tool-permission cache is loaded without `ORDER BY` (`SELECT * … WHERE revoked = 0 …`), and the resolver applies records in cache order, so after a restart the order in which a grant and a restriction of one tool are applied rests on SQLite's scan order. The capabilities route lists rows in that order. The measurement's DB-less run could not show it. | `permissions.py:84-93` (load), `:190-201` (read), `registry.py:330-339` (resolve), `agents.py:1264` | Medium (by reading) | the main lane, with #2146 |
| F208 | The profile room's ambient-vision button writes on one press, type-wide, without a draft (it re-reads after writing). | `AgentProfilePanel.tsx:244-268,721-727` | Medium | a later UI slice |
| F209 | Capability requests filed as `"system"` or under a `requested_by` string appear in no crew member's record (S4-D6's filter). | `nl_gap_triage.py:52,134`; `repair_dispatch.py:286`; `runtime.py:442,450,4666`; measurement 10.3 | Low | the main lane (map the filer to an agent id) |
| F210 | (Review round 1.) Tool Certifications' reads, S4's fresh reads included, validate with `isCertificationsPayload`, which checks four members but not `reason`, which the list renders: an object-valued `reason` passes and fails at render. Pre-existing; injected-only. The fix validates every rendered optional text member and adds a real-`Response` malformed-member case. | `ServiceRecord.tsx:198-202`; `ToolCertifications.tsx:412-413` | Low | a later UI slice |
| F211 | A Skill coverage row with no holders is a tab stop that does nothing (pre-existing; S4 keeps it a `Button` with no false expanded state, M3b round 1). Make it non-interactive. | `architect-1312s4-m3b-r1.out.txt` lines 95 and 139; `SkillCoverage.tsx` empty-row branch | Low | a later UI slice |
| F212 | The shared fields' 24 px floor replaces any larger caller `minWidth`; S4 worked around it twice with wrappers (M3b round 1). Floor at `max(24px, caller)`. | same file, line 140; `Select.tsx:13`, `Input.tsx:22`, `Textarea` | Low | a later UI slice |
| F213 | M4b round 1, F2: the docked stacking comparison accepts an unshown roster (a hidden roster's zero box passes), so E1 can stay green while the docked roster disappears. Recorded, not repaired. | `ui/e2e/ad1312s4-administration.spec.ts` (the `toBeLessThanOrEqual` on the roster's bottom); the round-1 report (`review-1312s4-m4b-r1`, P2, injected-only) | Medium (injected-only) | a test-quality slice |
| F214 | `conversation-viewport.spec.ts:72` fails at `:387`: its pinned list of denied reads lacks `GET /api/hearing/state` and `GET /api/lessons/status`, reads made by app-wide stores of other slices. It fails identically on the pre-S4 tree (the baseline run, section 28 item 8). | `ui/e2e/conversation-viewport.spec.ts:387`; `useHearingLifecycle.ts:18`; `useLessonsStore.ts` | Low (pre-existing) | a test-quality slice |
| F215 | M1 round 1, F3: case 6.4-14 does not prove focus-before-unmount (record whether Retry or the status is still connected when the region takes focus). | `review-1312s4-m1-r1.report.md` (the F3 finding; the enumeration found no connection witness); `CapabilityPanel.tsx:488` | Low (injected-only) | a test-quality slice |
| F216 | M1 round 1, finding 2, deferred: a served mesh row's line-through is not announced. The honest word is about origination ("Origination restricted"), not `Disabled`, and needs its own 4.13 row. | `architect-1312s4-m1-r1.out.txt` lines 63 to 74 (Finding 2, "Least sure") | Low | a later UI slice |
| F217 | M3a observations (the orchestrator's notes; not review findings, to be verified by whoever takes them): the floating header's `grab` cursor shows below 768 px where the box fills the window and the drag guard refuses; the resize starts from the stored rectangle; Escape from inner controls. | `CrewPersonnelConsole.tsx:306` (cursor), `:201` (resize start from `windowRect`) | Low | a later UI slice |
| F218 | Retry focus outside S4's overlays: whether other `ResourceStatus` Retries that start a read unmount a focused button was not enumerated. Enumerate the hosts inside a container-scoped Escape (`useOverlayLifecycle`) outside Personnel, Metrics and the Locker; this records an open question, not a measured defect. | `architect-1312s4-m3a-r2.out.txt` ("Section 22 follow-up for #2034") | Medium | a later UI slice |
| F219 | A proposed repo-wide guard against case-colliding file names (the Architect considered it and deferred it as new scope): the S4 M0 collision of `crew/AccessDraft.tsx` and `crew/accessDraft.ts` was invisible to Linux CI. | `architect-1312s4-m0-collision.out.txt` | Low | the main lane or a tooling slice |
| F220 | **Resolved in M5 before the commit; nothing to file.** W3 and W4 end at "effective skill set" and make no claim about the runtime skill loaders, so #2150 (BF-1062) leaves them true. The first M5 text ended with a sentence about the loaders, which the Architect's second decision removed (section 28 item 3). | `architect-1312s4-bf1061.out.txt` sections 1 and 5 (its "F211"); `architect-1312s4-bf1062.out.txt` sections 1 and 2; #2150 | Resolved | none |
| F221 | The Tool Certifications list does not re-read after a capability switch revokes its rows (the same staleness already existed the other way: a certification write does not refresh the capability rows). The pre-read stops any write from a stale view. Duplicate search when filing. | `architect-1312s4-bf1061.out.txt` section 5 (its "F212") | Low | a later UI slice |
| F222 | After #2150 slice 3 (`c73a5e8c4`, merged in #2156: the Service Record's cognitive block shows the effective set) two S1b strings already on main misdescribe that block: `ServiceRecord.tsx:384` "COGNITIVE SKILLS VISIBLE TO THIS RANK AND DEPARTMENT" and `:566` "None visible to this rank and department." (a granted skill from outside the department appears under that heading, a restricted skill is missing from it; slice 3 also falls back to the defaults when the grant read fails, so "effective skill set" alone would overclaim). Not S4's work: slice 3 reached main as #2156 (`c73a5e8c4`, merge `c47b0f518`), so both strings misdescribe the cognitive block on main whether or not this pull request merges (`git grep -n` at HEAD finds them at `ServiceRecord.tsx:384` and `:566`). A notice is posted on #2150 (`issuecomment-7707788046`); the orchestrator files a BF after this slice merges and builds it on top of S4's merge, because S4 edits `ServiceRecord.tsx`. | `architect-1312s4-bf1062.out.txt` section 5; `ServiceRecord.tsx:384,566` | Medium (a misdescription on main since #2156) | the lane (a BF after S4 and BF-1064) |
| F223 | M5 round 1, R1 (P3, ordinary reach; the two M5-touched sites were repaired in M5): the capability-panel draft test reads four expected strings from production code and the pure-module test two (at the M5 round-1 review the capability-panel test read five; its `EXPLICIT_ONLY` expectation became a local literal, `EXPLICIT_ONLY_TEXT`, in M5's repair; in the pure-module test `GONE_TEXT` and `formatSeconds(330)`, a function result, are the two). All but `FINISH_FIRST` also have an independent literal assertion, so a reworded string still fails a test; `FINISH_FIRST`'s wording is asserted nowhere (`rg -nF "Finish the open change first" ui/src` finds the constant only). Convert to typed literals. | `CapabilityPanel.draft.ad1312s4.test.tsx` `FINISH_FIRST` (about `:137`), `GONE_TEXT` (`:366`), `PRE_READ_FAILED` (`:388`), `W5_MESH_DISABLE` (`:546`); `accessDraft.ad1312s4.test.ts` `GONE_TEXT` (`:280`) and `formatSeconds(330)` (`:72`); the independent assertions at that file's `:268`, `:269`, `:20`, `:73` and `EXPLICIT_ONLY` at `:31`; the M5 round-1 report (R1) | Low | a test-quality slice |
| F224 | M5 round 1, R2 (P3, injected-only, not a regression: M4b has the same behaviour): `confirmTool`'s positional fallback key for rows without `grant_id` (`id#n`) can read an unchanged unkeyed grant as fresh when a keyed row is removed (a keyed row `g4` and an unkeyed grant have keys `g4` and `file_reader#2`; remove `g4` and the survivor is `file_reader#1`), so an On reads `applied`. The reviewer's calculation contradicts the Architect's note that fallback-key movement can only give a false `unchanged`. The real GET always supplies `grant_id` (`agents.py:1275`), so the ordinary path is unaffected. Make confirmation conservative when positional identity cannot establish freshness (or count unkeyed identities independently of keyed rows) and add a mixed keyed and unkeyed case. | `accessDraft.ts:57-64`, `:201-207`; the M5 round-1 report (R2) | Low (injected-only) | a test-quality slice |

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

---

## 27. Commits and review record (2026-12-14, the orchestrator)

Branch `feat/ad-1312-s4-20261213`, code base `e85f6a4b0d1c24fba07af62fc78641fbcbc631c7` (`origin/main` after S3 merged as #2147). Every review below is by `gpt-6.1-sol`, as a Diff Reviewer, and each round reviewed a frozen candidate kept as a local ref `refs/review/ad1312s4-<name>`: twenty-two rounds in all, nine first rounds (whole candidates: the nine delegations of the facts file's section B) and thirteen deltas (a further turn of the reviewer that ran the first round: contract rounds 2 to 4, M0 round 2, M1 rounds 2 and 3, M2 round 2, M3a rounds 2 and 3, M3b round 2, M4a round 2, M4b round 2 and M5 round 2; M5's first round was a fresh reviewer, per its commit body). The Architect role ran as the real `claude-architect` (Opus 5.5, through `scripts/claude_architect.py`), not as a fallback. The notes record fourteen calls: the verification of the plan against the tree, the draft, the three repairs after contract rounds 1 to 3, the round-three brake, and eight decisions during the build (the M0 file collision, M1 round 1, M2 round 2, M3a round 2, M3b round 1, pin P8, and two on M5: its scope, and the wording of W3 and W4 against #2150). The answer of each is a file `architect-1312s4-*.out.txt` in the session folder, and section 28 gives the substance of each.

For each milestone the committed tree equals the tree of its last candidate (`git rev-parse <commit>^{tree}` against `git rev-parse refs/review/ad1312s4-<name>^{tree}`, run for this record, first eight hex digits): the contract `ba2df6a5` (`...-contract-r4`), M0 `2a827c21` (`...-m0b`), M1 `e1813c5b` (`...-m1c`), M2 `99bff04c` (`...-m2b`), M3a `93254798` (`...-m3a3`), M3b `4d1b2661` (`...-m3b2`), M4a `69d1fd2f` (`...-m4a2`), M4b `a458f107` (`...-m4b2`) and M5 `b52d32d7` (`...-m5c`). The reviewer of every milestone's last round therefore read the bytes that were committed; the documents commit is reviewed separately (see its body).

| Commit | Subject | Diff |
|---|---|---|
| `3709e979c` | Add the build prompt for slice 4: administration in context (AD-1312 s4) | 1 paths, +1484/-0 |
| `84c60a4f1` | S4 M0: the promoted confirm strip, the pure access-draft module and its hook, the Textarea and Personnel's constants (AD-1312 s4) | 13 paths, +1285/-46 |
| `af1e18684` | S4 M1: the capability editor opens a one-change draft under its row and shows only what the ship reports (AD-1312 s4) | 5 paths, +1051/-260 |
| `95861a9ae` | S4 M2: the Service Record's vision draft, requests and trust row, Tool Certifications' draft host and Skill records' reads (AD-1312 s4) | 10 paths, +1439/-212 |
| `4ddcf39fe` | S4 M3a: Personnel's box and lifecycle, Metrics' and the Locker's lifecycle, the Locker catalog's read and the Retry focus of the Service Record's two reads (AD-1312 s4) | 11 paths, +936/-109 |
| `d8cd2d380` | S4 M3b: the administration areas' fields and buttons on the shared controls, the Health range, the guard and the Skill coverage Retry focus (AD-1312 s4) | 9 paths, +394/-192 |
| `2fd26c7c0` | S4 M4a: the Profile's cooldown draft with its fresh read, and Trust moved to the Info tab as a reported row (AD-1312 s4) | 3 paths, +529/-64 |
| `4814c93fe` | S4 M4b: the isolated browser spec for administration in context, and pin P8 for a neighbouring spec (AD-1312 s4) | 4 paths, +926/-2 |
| `f6e0256a2` | S4 M5: the tool and skill drafts follow #2146's repair, which landed on main during the build (AD-1312 s4) | 3 paths, +92/-36 |

Merge commits on the branch (their own diffs are not listed above): `bfad2d099` Merge origin/main (c47b0f518) into the branch of #1366 slice 4, before its documents and its broad gate; `5c9463393` Merge origin/main (5227abd01) into the branch of #1366 slice 4, before its last milestone, its documents and its broad gate

Total of the branch's own work (`bfad2d099` against main's tip `c47b0f518`, which the branch merged; the two sides share main's files): 48 files changed, 8098 insertions(+), 883 deletions(-)
Under `ui/`: 47 files changed, 6614 insertions(+), 883 deletions(-)
The merge `5c9463393` of `origin/main` (`5227abd01`, which is the merge of #2155) was made after M4b and before M5 (parents `4814c93fe` and `5227abd01`; `git rev-list --count 4814c93fe..5227abd01` gives 27 commits of main, among them #2155's `7a3c106ee`, the repair of #2146 (BF-1061); it changes 39 files and none under `ui/`: `git diff --name-only 4814c93fe 5c9463393 -- ui/` lists nothing). A second merge, `bfad2d099` of `origin/main` (`c47b0f518`, which is the merge of #2156: BF-1062 slices 1 to 3, `ba34a9b58`, `37af7583c` and `c73a5e8c4`, the repair of #2150), was made after M5 and before the documents (parents M5 `f6e0256a2` and `c47b0f518`; `git diff --name-only f6e0256a2 bfad2d099` lists 20 files, and `git diff --name-only f6e0256a2 bfad2d099 -- ui/ src/probos/routers/` lists none). It changes no `ui/` file: `git rev-parse HEAD:ui f6e0256a2:ui` prints the same tree id twice (`ac47b853ff85...`), so M5's `ui/` bytes are the merge's. The documents commit follows it and is recorded in its own body, as is any further merge of `origin/main` that the orchestrator makes before the broad gate, if main has moved again.

**Review rounds, by milestone.** The durations are the Diff Reviewer delegations of the session's events log (the facts file's section B: nine delegations from 2026-12-13 20:00 UTC; the log was trimmed at host restarts and holds only the delegations it still has), matched to the rounds by date and start time, and for eight of the nine by the minutes the commit bodies give for the same round (contract round 1 about 41, M0 13, M1 17, M2 21, M3b 19, M4a 12.4, M4b about 20, M5 16.3); the ninth, 16.3 minutes starting 2026-12-14 09:05:04 UTC, is M3a's round 1 by elimination (it is the only delegation left, and it falls between M2 round 1 and M3b round 1; M3a's commit body gives no minutes). A delta has no row in the facts file: the minutes of a delta below are the commit bodies' ("about"), and a round with no figure has none recorded. The findings of the contract's four rounds are those of the reviewer's saved reports; the milestone rounds' findings are the commit bodies' and the saved reports'. That each finding was verified, and what became of it, is the orchestrator's record.

| M | Round | Candidate | Verdict | Findings, and what became of each |
|---|---|---|---|---|
| contract | 1 (whole, 40.9 minutes, started 2026-12-13 23:33:17 UTC) | `refs/review/ad1312s4-contract-r1` (`c630be2f6`) | NOT READY | Twenty-three findings (17 P2, 1 P2 injected-only, 5 P3, 1 of them tagged size), all verified by the orchestrator; 22 were repaired by the Architect's first repair call, and the injected-only one (18) was recorded as F210. P2: (1) the render-recording test rejected the prescribed hook; (2) an unanswered or failed skill grant could be announced as "Applied"; (3) T5 inferred effective read access from an explicit record; (4) a vanished row also removed the strip that explains it; (5) identity checks did not protect every late-result side effect; (6) the prescribed host and Health declarations did not satisfy their real types; (7) Revoke's focus fallback consulted DOM about to disappear; (8) tool-certification drafts survived closing Personnel; (9) M3b scanned Health before M4 converted its native range; (10) the cooldown was exempted from the fresh-read contract without updating its consumers; (11) production-invariant commands also rejected the required test evidence; (12) three mutation `old` strings were not unique in the prescribed implementation; (13) R2's named case could not kill it; (14) the focus evidence omitted the body branch and conflated two timing contracts; (15) E1 and E2 required an uncovered band while leaving the Bridge open; (16) E2's fixture list omitted a known request; (17) the Captain's walk did not preserve its stated start and end states. P2 injected-only: (18) the reused certification validator lets a malformed rendered member through (F210). P3: (19) the measurement's derivation and attribution; (20) inventory and count claims; (21) per-member outcome retention promised by a single-slot implementation; (22) a source grep does not establish that TCP port 5223 is free; (23, size) an unsupported exhaustive-evidence sentence, deleted. Size findings: 1. |
| contract | 2 (delta, about 46 minutes per the commit body, which does not say whether a delta's figure is its own or the reviewer's running total) | `...-contract-r2` (`9ea4c4708`) | NOT READY | Eight findings (6 P2, 1 P2 injected-only, 1 P3 size), all verified. P2: (F1) an unmounted draft still authorized its pending write (the new cooldown pre-read); (F2) a cooldown found stale by the pre-read stayed Apply-enabled; (F3) fallback relocation could take focus without an Apply; (F4) the vision pre-read held a literal, uninterpolated `${encodeURIComponent(agentId)}` in single quotes; (F5) the new late-revoke leg did not discriminate the no-write identity guard; (F6) the repaired live walk still failed with an ordinary persisted docked mode (the open Bridge covers a docked Personnel). P2 injected-only: (F7) K1's finiteness kill depended on an unspecified validator layout; deferred to the M4 witness note (K1 is killed by 6.7-1 in part C of the campaign). P3 size: (F8) the retained no-polling assertion was false (profile polling is on the Health tab), qualified. F1 to F6 and F8 were repaired by the Architect's second repair call. The orchestrator also made three small corrections of its own inside the candidate (a dropped word in a quoted UI string, an unobservable focus assertion, a tab-bar height). Size findings: 1. |
| contract | 3 (delta, about 58 minutes per the commit body) | `...-contract-r3` (`b2422b940`) | NOT READY | Seven findings (2 P2, 5 P3, 3 of them tagged size). P2: (R3-1) the certification DTO did not fit the prescribed list-state type (`reason` and `issued_by` required strings against the read's optional, nullable ones; `tsc` would fail a faithful build); (R3-2) an unread certification list was presented as an empty one ("No records on file") in a certify draft's Now. P3: (R3-3) the cooldown's retained probe value was labelled as the current value; (R3-4, size) member tagging alone did not establish the "nothing renders while pending" guarantee; (R3-5) the live walk named a control "More" that the UI shows as "Navigate"; (R3-6, size) the failed-reload explanation omitted 403, 404 and 410; (R3-7, size) row 87's count was right and its classification was not. **Round-three brake** (the Architect, read-only, 2026-12-13 20:07 host-local): **continue**, one more delta round, scope R3-1, R3-2 (with R3-4 folded in), R3-3 and R3-5; R3-6 and R3-7 are filed, not repaired (they break nothing and sit in sentences no in-scope fix touches). The repair (the Architect's third call, 20:17) wrote: `Certification`'s `reason` and `issued_by` as `string | null` optional (as `ToolCert`), a gate that opens no certify draft while the selected member's list is unknown (D6), the cooldown's "at the last Apply check" label, and "Navigate". Orchestrator corrections inside the candidate: a self-referential count and an ambiguous dependency-array phrase. Size findings: 3. |
| contract | 4 (delta, under 26 minutes) | `...-contract-r4` (`58cff5564`) | READY | No new finding. The reviewer reproduced the totals (76 named cases, 88 runtime tests, 80 mutation rows), found all 72 literal `old` strings it checked occurring exactly once, and confirmed the repairs (R3-1 to R3-5) by reading; it ran no test, build, type check or mutation. Orchestrator corrections inside the candidate: the tense of a gate message that would have become false on screen, one contradicting sentence, one unlabelled cooldown message. **Size findings: 3** (R3-4 resolved in this round within R3-2's repair; R3-6 and R3-7 filed); new in this round: 0. This is the tree committed as `3709e979c`; no reviewer read a different one. |
| M0 | 1 (whole, 13.1 minutes, started 2026-12-14 04:26:57 UTC) | `refs/review/ad1312s4-m0` (`1ab85b309`) | NOT READY | Three P3 findings, ordinary reach, all test defects; Size findings 0. The reviewer found the six quoted code blocks of 4.1 to 4.3 as contiguous matches and all 32 of the S, P and H rows' `old` strings on one line each. (1) The pending case of 6.2-2 had no enabled-state premise for its no-call assertions; (2) the appended Textarea case lacked its id (`6.11-1`); (3) the contract's global teardown (`vi.unstubAllGlobals()`, `localStorage.clear()`) was missing. Repaired test-only: four files, +32/-4. |
| M0 | 2 (delta, the same reviewer) | `...-m0b` (`0b5c3f067`) | READY | No finding; Size findings 0. The reviewer's own capped `tsc -b` and 13-file run passed in an export. The orchestrator's checks on the frozen tree: `tsc -b` exit 0; 13 files and 138 tests (the three new files, the Textarea file, the guard and the Settings suites; section 28 item 8). |
| M1 | 1 (whole, 16.9 minutes, started 2026-12-14 05:50:49 UTC) | `...-m1` (`9078bafdf`) | NOT READY | Three findings; Size findings 0. (1) P2, ordinary, regression: `finish` could focus an opener that the same commit removes. (2) P2, ordinary, missed requirement: SERVES rows lacked the required state span. (3) P3, injected-only: case 6.4-14 did not establish focus-before-unmount. **The Architect's decision** (2026-12-13 23:29 host-local): (1) option A with one change, the same key set the render uses (the helper `openerKeys`, built from `reachableIntents`' rule); row C12 added (81 rows); a leg appended to 6.4-4; (2) **reading B**: SERVES rows keep their pre-slice shape, with no opener and no state word (section 28 item 2); (3) filed as F215. |
| M1 | 2 (delta) | `...-m1b` (`cb3518687`) | NOT READY | One finding, P2, ordinary, not a regression: the same defect on the failed re-read path (a failed re-read could finish while a pre-read removes the opener). Repaired (the failed-re-read call of `finish` takes `!openerKeys(before).has(draft.rowKey)`; row C13 edits that line). Size findings 0. |
| M1 | 3 (delta) | `...-m1c` (`edc53d7e0`) | no code finding (the commit body gives no verdict word for it) | The reviewer could not run the spot mutations (it has no edit tool), and the Builder's spot checks stand: without the fourth argument the new legs fail at the region assertion with the body focused, each restore proved by hash. Size findings 0. The orchestrator's checks: `tsc -b` exit 0; 13 files and 171 tests; `src/components/profile` and `src/components/personnel`, 88 files and 1,013 tests. |
| M2 | 1 (whole, 20.7 minutes, started 2026-12-14 06:45:01 UTC) | `...-m2` (`d7f153815`) | NOT READY | Five findings; Size findings 1. (F1) P2, ordinary: a late skill write left the selected member on "Loading" (repaired: a write refreshes the list only for the member it was made for; row K2 edits that selected-member check); (F2) P2, ordinary: the wording of the requests section, the trust caption and the tool source sentence was asserted through the production constants (repaired: literals typed in the tests); (F3) P3: 6.5-6 did not drive a decision through the card and the store (repaired); (F4) P3: the new skills suite lacked `localStorage.clear()` (repaired); (F5) P3, size: a helper comment claimed more than the helper did (deleted). |
| M2 | 2 (delta) | `...-m2b` (`24c792a56`) | NOT READY | F1 to F5 confirmed repaired; one more finding, (F6) P2, ordinary, not a regression (the card predates S4): the shared request card gives its decision buttons the native `disabled` while a decision is pending, so a decision held over the network can drop focus before the card retires and `onRetired`'s containment check fails. **The Architect's decision** (2026-12-14 02:20 host-local): S4 does not change the card (section 11 excludes it, it serves three surfaces, the finding comes from reading and not from a browser, and `ui/e2e/approval-ui.spec.ts:610-614` partly contradicts it); recorded as a risk and filed as **BF-1064 (#2153)**, measured and fixed next in the lane; no case asserts that focus lands on `body`. No source change followed; Size findings 0. |
| M3a | 1 (whole, 16.3 minutes, started 2026-12-14 09:05:04 UTC: by elimination, see above) | `...-m3a` (`6c68696de`) | NOT READY | Four findings, all ordinary reach; Size findings 1. (1) P2: four existing Retry paths lost Escape-to-close (a Retry that starts a read unmounts its own button, focus falls to the document, and the root-scoped Escape stops reaching it); (2) P2: the pack expander lost its 160 px column to the button's 24 px floor; (3) P3: the suite lacked `localStorage.clear()`; (4) P3, size: two single-use test wrappers (deleted). |
| M3a | 2 (delta) | `...-m3a2` (`162ec5b8a`) | NOT READY | Three findings; Size findings 0. (1) P2, ordinary, not introduced by the repair: Personnel's roster Retry stranded focus in the same way (found with the full enumeration of the Retry paths in the three overlays); (2) P2, a regression of round 1's repair: a 64-character unbroken pack name did not wrap in the fixed column (the real manifest accepts one: `manifest.py:94-102`); (3) P2, contract text: row M4's `old` became ambiguous (`catalogRef.current?.focus(); ` now occurs three times). **The Architect's decision** (2026-12-14 03:16 host-local): fix every Retry in the three overlays' subtrees in its own host (Q1, option B, nine sites in all), make the pack column wrap anywhere (Q2), re-derive M4 and M5 and add nine rows (Q3). |
| M3a | 3 (delta) | `...-m3a3` (`a48d9124f`) | READY | No finding; Size findings 0. |
| M3b | 1 (whole, 19.5 minutes, started 2026-12-14 10:22:10 UTC) | `...-m3b` (`e8050e080`) | NOT READY | Four findings, all ordinary reach; Size findings 0. (F1) P2, regression: both crew selects lost their larger minimum widths to the shared floor; (F2) P3: Role picker's label above its select was not linked to it; (F3) P3, regression: an empty Skill coverage row could announce an expansion with no body; (F4) P3: Standing Orders' field name lacked its placeholder's dots. The Skill coverage Retry focus was already decided (M3a round 2, item d). **The Architect's decision** (2026-12-14 03:52 host-local): five local fixes in one bounded step (wrappers for the two crew pickers' minimum widths, `Field` for Role picker, an empty coverage row becomes a `Button`, the dots on the Standing Orders `aria-label`, the Skill coverage Retry region); a new case 6.9-8; rows W1, W2, N1, D1 and V1; follow-ups F211 and F212. |
| M3b | 2 (delta, the same reviewer, 20 minutes per the commit body) | `...-m3b2` (`381a51a04`) | READY | No finding; Size findings 0. The browser measurement of the two pickers' widths is M4b's. |
| M4a | 1 (whole, 12.4 minutes, started 2026-12-14 13:50:06 UTC) | `...-m4a` (`b33eb3e3f`) | NOT READY | One finding, P2, ordinary reach, a defect of the new test and not of the runtime: case 6.12-3 read W8's expected sentence from the production constant, so a changed sentence would leave it passing. Repaired: a literal typed in the test (one test file, +1/-2; the spot check, the production sentence without its final period, fails the case). Size findings 0. The reviewer also noted that a reported `null` cooldown gives status `gone`, not `stale` (section 28 item 2). |
| M4a | 2 (delta) | `...-m4a2` (`171258df7`) | READY | No finding; Size findings 0. By direct git it confirmed the three-path scope, the unchanged caller and shared blobs, and the PUT's URL, method, headers and body key equal to the base's (only the value is the draft's); fresh execution was blocked by host load. |
| M4b | 1 (whole, 20.0 minutes, started 2026-12-14 15:26:19 UTC) | `...-m4b` (`e69349dae`) | NOT READY | Three findings; Size findings 0. (F1) P2, ordinary: three reads were asserted delivered without being awaited (E1's pickers loop, E2's catalog and packs checks) while the components load them independently (repaired: awaited polls); (F3) P3, ordinary: the header counted four differences from S3's setup and there are five (corrected); (F2) P2, injected-only: the docked stacking comparison accepts an unshown roster (recorded as F213, not repaired). During this round the lab series found `ad1312s1a-crew` failing: **pin P8** (the Architect's decision, 2026-12-14 08:35 host-local; section 28 item 2), landing in M4b's commit, and sent to the reviewer in round 2. |
| M4b | 2 (delta, about 14 minutes, the same reviewer) | `...-m4b2` (`25cc1f610`) | READY | No finding; Size findings 0. It confirmed, by git and reading, the three sites as awaited polls under the configured 10 s timeout, the header's five clauses, the production producers of `data-access-opener` inside the record pane for that test's fixtures, and an enumeration of the e2e specs' matches for the controls S4 changed (218 lines in 32 files, 202 of them outside the S4 spec) with none selecting one. |
| M5 | 1 (whole, 16.3 minutes, started 2026-12-14 17:24:35 UTC; a fresh reviewer, no Node) | `...-m5b` (`c92a4ef70`) | NOT READY | Two P3 findings; Size findings 0. The Architect's decisions came first (section 28 item 3). (R1) ordinary reach, a regression at the new assertion: the new case 6.4-17 expected the imported production constant `EXPLICIT_ONLY`, so it did not independently assert S1's wording; repaired at the two assertions M5 wrote or changed (a literal typed in the test, `EXPLICIT_ONLY` dropped from the import), and the older production-fed expectations of M1 to M3 recorded as F223. (R2) injected-only, not a regression (M4b behaves the same): `confirmTool`'s positional fallback key for rows without `grant_id` can read an unchanged unkeyed grant as fresh when a keyed row is removed; recorded as F224, not repaired. The reviewer executed the route's own function bodies against real DB-less stores and confirmed W1 to W4 clause by clause, the Off row (false, restriction, none), the On rows (write and full grants kept, a new read grant) and the skill rows. |
| M5 | 2 (delta, the same reviewer) | `...-m5c` (`9ab52c5fb`) | READY | No finding; Size findings 0. The orchestrator's checks and the mutation rerun on this candidate are in the M5 commit body and in section 28 items 3, 7 and 8. |

**Size findings:** contract rounds 1 to 4: 1, 1, 3 and 0 (5 in all: text findings, all repaired except R3-6 and R3-7, which are filed); M2 round 1 and M3a round 1: 1 each (deleted in the repairs); M0, M1, M3b, M4a, M4b and M5: 0 in every round. The documents' own review rounds are recorded in the documents commit, not here.

---

## 28. Build notes (2026-12-14, the orchestrator): where the build departed from this contract

The sections above are as drafted. These are the places the build departed from them or corrected them, with the evidence; where they disagree, these win.

1. **M0, and the Windows case collision.** M0's first step (section 13) is the constants check: all nine cells of the measurement match S4-D11's offsets (0 px difference; M0's commit body). No correction of a section 25 count is recorded for M0: its commit body gives only the constants check and the case counts, and its two review rounds found the six quoted code blocks of 4.1 to 4.3 as contiguous matches and all 32 of the S, P and H rows' `old` strings on exactly one line each (the round-1 report, properties 1 and 2). Slice 3's M0 also re-ran section 25's rows; no source records that this slice's did, and none is claimed. **The file collision (the Architect's decision B, `architect-1312s4-m0-collision.out.txt`).** The contract's `crew/AccessDraft.tsx` and `crew/accessDraft.ts` differ only by case. On Windows an extensionless `./AccessDraft` import (the component's) resolved to the `.ts` file and `tsc` failed (TS2724, TS2305, TS1149), while the Linux CI resolves each correctly. The component is built as **`crew/AccessDraftStrip.tsx`**: wherever this contract says `crew/AccessDraft.tsx` (23 lines of the committed text name it: `git show 3709e979c:prompts/ad-1312-s4-administration-in-context.md` searched for `AccessDraft\.tsx`) read `crew/AccessDraftStrip.tsx`: the header's Scope row, section 2's hook bullet, the 4.3 heading and prose, 4.11's guard bullet, P1's `ADMIN_FILES` and `CONTROL_FREE` entries (5.5), the guard's case 6.11-2 (section 6), section 13's M0 row, section 14's rows H1 to H12 (the 12 H rows all mutate it, and their facts-file rows name the built path), section 15's 4.3 row, and section 19 (the change summary and item 8). Hosts import `{ useAccessDraft, AccessDraftStrip }` from `'../crew/AccessDraftStrip'` and the pure module from `'../crew/accessDraft'`, both without an extension, and each matches exactly one file on every file system. No anchor and no `old` string changed (the Architect searched the table for the file name and an import specifier of it and found none; each H row's `grep -c -F` was counted in the renamed file). At HEAD `git grep -n -E "AccessDraft\.tsx|crew/AccessDraft'" HEAD -- ui/` finds 0 lines and the same search of the other files under `prompts/` finds none; `git ls-tree HEAD ui/src/components/crew/` lists `AccessDraftStrip.tsx` and `accessDraft.ts` and no `AccessDraft.tsx`. The comment that told importers to use the extension was deleted with the trap. The contract was not edited, and no review round was spent on the rename. A proposed repo-wide guard against case-colliding file names is F219.

2. **The text of this contract corrected by the build** (corrected here, not rewritten above; the entries are in the order of the milestones).

   - **M1 round 1, finding 1 (decided by the Architect): the editor's Apply passes `focusRegion` when the re-read no longer renders the draft's opener.** The line is `host.finish(draft, text, 'cap-draft', !openerKeys(after).has(draft.rowKey))`, where `openerKeys` is one module-level function that also builds the render's `rowKeys` (tools, skills and the CAN-REQUEST mesh rows, which are `!mi.served`; a re-read can move an intent into SERVES, which keeps `mesh:<id>` listed and removes its opener), so the keys have a single source. This extends 4.3's `focusRegion` bullet and 4.12 row 6 ("an applied revoke, 4.6") to "or an editor Apply whose re-read drops the row, 4.4". Case 6.4-4 gains a leg: the re-read replaces `g2` with `g5` (premise: `cap-toggle-tool-web_search` exists after the commit), and the `Capabilities editor` region has focus and `cap-draft` is absent. **Row C12** is added (81 rows): `else host.finish(draft, text, 'cap-draft', !openerKeys(after).has(draft.rowKey));`, `old` `, !openerKeys(after).has(draft.rowKey)`, `new` empty, killed by 6.4-4. The hazard row "focus drop" adds 6.4-4. The cases (76) and runtime tests (88) did not change at this step: the leg is inside the existing case. **Round 2** found the same defect on the failed re-read path; that call is `host.finish(draft, REREAD_FAILED, 'cap-draft', !openerKeys(before).has(draft.rowKey))`, and row C13 edits that line (killed by 6.4-15).
   - **M1 round 1, finding 2 (the Architect's reading B): SERVES rows keep their pre-S4 shape.** 4.4's "SERVES rows keep no opener" means they keep the shape they had, with no opener and no `mesh-state` span. `granted` on a mesh intent is the origination-grant resolution (`agents.py:1342-1343`), not whether the agent serves the intent (`:1329-1332`, from `intent_descriptors`), so an `Enabled` or `Disabled` word on a served intent would state a field the row does not represent (section 12). The reviewer accepted the reading in round 2. Making the served row's line-through accessible is deferred: F216.
   - **M2 round 2 (the Architect's option A): the shared request card's pending buttons use the native `disabled`, and S4 does not change the card; BF-1064 (#2153).** The card gives Approve, Retry fulfilment and Deny the native `disabled` while a decision is pending (`CapabilityRequestCard.tsx:61,179,187`), so focus can leave the card before `onRetired`'s containment check (`:77-79`). S4's wiring is as designed (4.5, 4.12 row 8). The texts the Architect wrote, which the sections above do not hold: **4.12 row 8's "Focus goes to" cell** reads "the requests region (`onRetired`), when focus is inside the card as it unmounts (the card's rule, `CapabilityRequestCard.tsx:77-79`). A decision held over the network disables the focused button first (`:61,179,187`), which can leave focus on `body` before the card retires (X9)."; **4.12's timing paragraph** gains "Row 8 is the shared card's timing, which S4 does not change (section 11; X9)."; **section 24 gains a row X9** (the committed section 24 ends at X8): "A keyboard decision held over the network that ends with the card removed outright (a failed decision that reconciles to no longer actionable) can leave focus on `body` instead of the requests region. | Pre-existing in the shared card (native `disabled` while pending; retirement checks focus containment); section 11 excludes the card. It affects the Bridge and chat surfaces equally. Fixed by BF-1064, next in the lane. Reach: ordinary, uncommon." No case asserts that focus lands on `body`, and no code changed in S4 after round 2. The Builder's report says "a production path to `onRetired`" and not "the only production path": ordinary polling that drops a request reaches it too (`main.tsx:15`; `approvalPolling.ts:29-31`; `ServiceRecord.tsx:272-284`, as the Architect cited them).
   - **M3a round 2: the Retry-focus repair at all sites (the Architect's Q1, option B; Q2; Q3).** A Retry that starts a read unmounts its own focused button, and S4-D10's root-scoped Escape then stops reaching it. It is fixed at every `onRetry` in the three overlays' subtrees, **nine sites**, each in its host and each focusing an element that survives both the loading and the success state before it reads: Personnel's roster (`rootRef`), the Service Record's record read (`sr-record-status`, a wrapper that stays in the DOM, with no `aria-label`) and its tool certifications read (`sr-section-qualifications`), Skill coverage (one outer `<section aria-label="Skill coverage">` around both returns, landing in M3b), Metrics' two reads (its root) and the Locker's catalog, pack list and pack detail (the catalog section). **4.12 row 7** reads: "Retry in the editor, the Locker catalog, pack list or pack detail, Skill records, Metrics' two reads, Personnel's roster, the Service Record's record or tool certifications, or Skill coverage | the read's region (the Locker catalog section; Metrics' and Personnel's roots; sr-record-status; sr-section-qualifications; the Skill coverage region), present while loading and after success | the status unmounts". Section 13 gives M3a `ServiceRecord.tsx` (two Retry targets) and M3b `SkillCoverage.tsx` (the coverage region). All four legs sit in case 6.9-1 (roster, record, qualifications, coverage: the cases and runtime tests do not change). `useOverlayLifecycle` and `ResourceStatus` are unchanged (section 11 holds). **The pack expander** is a fixed 160 px column whose long names wrap anywhere (`flexBasis: 160, flexShrink: 0, overflowWrap: 'anywhere'`): the base was a 160 px minimum that grew, and `Button` writes its `minWidth` after the caller's style (`Button.tsx:80`); 6.10-3 gains a leg with a pack named by 64 alphanumeric characters (the most `manifest.py:94-102` accepts) asserting `style.overflowWrap === 'anywhere'` and `style.flexBasis === '160px'`. **Rows:** M4 is re-derived (its `old` is the whole handler `onRetry={() => { catalogRef.current?.focus(); setCatalogAttempt(n => n + 1); }}`, `new` `onRetry={() => { setCatalogAttempt(n => n + 1); }}`, killed by 6.10-4) and M5 is re-derived (`old` `justifyContent: 'space-between', flexWrap: 'wrap',`, `new` `justifyContent: 'space-between',`, killed by 6.10-2), and nine rows are added: **M6, M7, M8, M9, M10, L5, R6, R7, V1** (92 rows). No X10: nothing in S4's overlays is left open; the hosts outside them are F218.
   - **M3b round 1 (the Architect's five local fixes).** (1) `Select` writes its 24 px floor after the caller's style (S3-D1, section 11), so Role picker's 240 px floor moves to its `Field` container (`width: 'fit-content', minWidth: 240`; the column stretches the select) and Tool Certifications' 200 px floor to a wrapper `div`, now the header row's flex item, with the select at `fieldStyle`'s `width: '100%'`; F212 records the floor. (2) Role picker's label is a `Field` label, linked through `for` and `aria-labelledby`, and its `aria-label` is removed. **4.11 is amended** to: "...through `Field` where the label sits above it (ToolCertifications' Tool, Permission, Reason; RolePicker's Apply to crew member), or by an `aria-label` equal to its visible label or placeholder, punctuation included, otherwise." (3) A coverage row with no holders is a `Button` with no `aria-expanded` (as a `Disclosure` it could read expanded with no body); its cursor and its holders body both read one test, `const expandable = s.holders.length > 0;`, so **the cursor now comes from `holders.length` instead of `holder_count`** (the two match on a consistent payload); F211 records the tab stop. (4) The order textarea's `aria-label` includes its placeholder's dots: `Issue a Captain's order...`. (5) The queued Skill coverage Retry region (above). **New case 6.9-8**, appended to `PersonnelLifecycle.ad1312s4.test.tsx` as a numbered case after 6.9-7 (6.11 is for files S4 did not create), with four legs (a) Role picker's style and label link, (b) the Tool Certifications wrapper, (c) the Skill coverage rows, (d) the order textarea's name, and an empty `writes(calls)` at the end. **Rows W1, W2, N1, D1 and V1** (V1 was already among M3a's nine; the two decisions list it twice and the count is 92 + 4 = 96). Section 13's M3b test column reads "6.11-2, 6.9-8 (2); 6.9-1 leg 4". E1 Part B gained a leg that measures both pickers at all three widths (the browser result is item 5), with a `GET /api/crew/roles` fixture.
   - **M4a: a reported `null` cooldown reads `gone`, not `stale`.** 4.8's code gives the settle message `NOT_REPORTED at the last Apply check` for a fresh read that reports no cooldown, but the draft's status comes from `draftStatus(draft, agentId, current)`, which returns `'gone'` for a `null` current value (`crew/accessDraft.ts:29-32`), so the strip shows T2 and not T1; Apply stays disabled and no PUT is sent (the round-1 reviewer's brief qualification, which follows the binding 4.8 implementation).
   - **Readings the Builders took where the contract was silent** (from the commit bodies and the M4b Builder's report). M0: `ConfirmStrip` has six optional props and Settings' two uses pass none; the guard's strip path follows the move and the old file is deleted. M1: `fetchCapabilities`, the old default fetcher, is deleted because the change left it with no caller (the leftovers rule); and one case the contract's pin list missed, `personnel/__tests__/ServiceRecord.truth.ad1312s1b.test.tsx`, "the populations are named", whose note now sits above the editor's region and whose row state is its own span with an opener beside it. M2: the record forwards `callsign` and `active` to the editor and `active` to Tool Certifications; the list is tagged with the member it was read for, and the confirm button and the row error are removed. M3a: the default rectangle is exported from the store (`useStore.ts`, one `export` word). M4a: **the C1 to C5 literals are typed once in `apply`**, because `crew/accessDraft.ts` has no C constants (the M4a Builder brief had said the module held them, and 4.13's C rows name no constant), and the sentences have one caller; the value Apply's fresh read found is kept with its draft (`found`). M4b: a `GET /api/config` fixture (the app reads it at boot) and a `GET /api/tools` fixture (Tool Certs); each station is expanded by keyboard (disclosure, then Enter) before Tab reaches its action, because the actions mount only while it is expanded; Part B opens the draft with `focus()` and Enter and Part A is the Tab walk; the strip-fit check also runs docked at 1440; box comparisons use a half-pixel tolerance; side-by-side at 768 and at 1440 floating is reported, not asserted; the band premise is 3 items below 900 px and 6 from 900 px with the Navigate list closed; `overflowing` covers the document and Personnel's panes and fails if Personnel is not open; there is no `tts/voices` fixture (E3 never opens the Info tab). M5: `confirmSwitch` keeps its now-unused `kind` parameter (the Architect's decision), so `CapabilityPanel.tsx` is unchanged.
   - **Pin P8 (M4b): `ui/e2e/ad1312s1a-crew.spec.ts`.** The contract said the specs that observe moved things rerun unchanged. In the lab (synced to the M4b round-1 candidate) `ad1312s1a-crew` gave 6 passed and 2 failed, at `:391` (`w390` and `w1440`), with `[aria-pressed]` not found in `personnel-record-pane`. Cause: S4-D3, which the contract mandates, turned the record pane's switches into `Disclosure` openers (`aria-expanded`), and the pin list P1 to P7 named no browser spec. The fix (the Architect's option A, in M4b's commit as its fourth path) replaces the two base lines 390-391 with three: a two-line comment at `:390-391` and the assertion at **`:392`**, which finds Personnel's access openers by `[data-access-opener]`, S4's own opener marker (`CapabilityPanel.tsx`, `ServiceRecord.tsx`, `AccessDraftStrip.tsx` already relies on it). The assertion is kept, not weakened, and the inspect-side contrast at `:373-374` is untouched (`:374` is the Service tab's `getByRole('button')` count of 0, so a `[data-access-opener]` count of 0 there would repeat it). The Architect's text said `:390-391`, the two base lines; at HEAD the assertion is `:392` (`git show 4814c93fe -- ui/e2e/ad1312s1a-crew.spec.ts`: 3 insertions, 2 deletions). The title and header of that spec are unchanged (the title "Service tab with no switches" is still true). The edits to this contract that the decision names, which the sections above do not hold: **section 5.5 gains a row** `| P8 | ui/e2e/ad1312s1a-crew.spec.ts:390-391 | the record-pane assertion selects [data-access-opener] instead of [aria-pressed]; the comment says why and points to :374 as the inspect-side contrast | S4-D3 (openers are Disclosures with aria-expanded; no aria-pressed is left in personnel-record-pane) |` (read `:392` for the assertion); **section 18 item 2** reads "The only pin changes are P1 to P8..." and **item 3** "...`ad1312s1a-crew` (with pin P8), `ad1312s1b-records`, `ad1202-bridge-shell` and `ad1312s3-settings` pass with their own configs."; **section 9's last sentence** reads "The specs that observe moved things rerun: `ad1312s1b-records`, `ad1202-bridge-shell` and `ad1312s3-settings` unchanged, `ad1312s1a-crew` with pin P8 (section 5.5; section 18 item 3)."; **section 21's "Drafts at all" bullet** reads "the inverse of P2 to P6 and P8", and because its grep pattern does not match `data-access-opener`, the P8 site is recorded in item 10 below. The other specs were enumerated (the Architect's Grep over `ui/e2e`, and the round-2 reviewer's: 218 lines in 32 files, 202 of them outside the S4 spec, none selecting a control S4 changed): `ad1312s1b-records:422-423` (the record pane's box report), `ad1202-bridge-shell:442,477` (Bridge controls), `conversation-viewport:618-621` (the chat's `MESH` button, not `mesh-toggle-*`), `ad1308s3e-closing`, `audio-output-control` and `ad1312s2-knowledge` match only unrelated controls. The M5 amendment is the next item.

3. **The M5 amendment (#2155, and the second Architect decision on #2150).** The sources are `architect-1312s4-bf1061.out.txt` (sections 1 to 5), `architect-1312s4-bf1062.out.txt` (its section 1 supersedes the first decision's text for W3 and W4: **both end at "effective skill set"; the sentence about the runtime skill loaders that the first M5 decision drafted ("The skills this crew member loads while working still follow department and rank only.") was dropped before the commit, because #2150 (BF-1062) was landing first and would make it false once it merged: option X; #2150 then merged as #2156 (`c47b0f518`), so W3 and W4 are true before and after it, and the first M5 sentence would have been false on main from then on**) and M5's commit body (`f6e0256a2`).
   - **The situation.** PR #2155 (BF-1061, the repair of #2146; merge `5227abd01`, commit `7a3c106ee`) reached `origin/main` after S4's base `e85f6a4b0`, and this branch merged main as `5c9463393` (no `ui/` file changed). The contract assumed #2146 would land after S4 (F201, S4-D14, section 16, section 17's "#2146 comment" line). The route at HEAD, read for this record in `src/probos/routers/agents.py`: `set_agent_capability` (`:1818-1819`) writes **one new row per switch** that carries the reason, then soft-revokes the rows it supersedes through `_revoke_superseded` (`:1801`). In the tool branch (`:1847`) the new row is `perms.issue_grant(...)` with `ToolPermission.READ if req.enabled else ToolPermission.NONE` and `is_restriction=not req.enabled` (`:1861-1864`): **a tool Off is a restriction at none and an On is a grant at read**. An On supersedes every restriction and every grant that does not reach write (`tool_superseded`, `:1870-1874`), so a grant at write or full stays; an Off supersedes every earlier record of the tool (`:1878`); the revocation is `_revoke_superseded(perms, tool_superseded)` (`:1879`), written after the new row. In the skill branch (`:1881`) the new row is `grant_store.issue_grant(...)` (`:1893`) and every earlier row of that skill is revoked (`:1897`): one live decision per skill. The capability (mesh) branch (`:1899`) is unchanged: W5 and W6 stand. The GET still reports records only: the tool rows come from `perms.get_active_grants_sync(agent_id)` (`:1264`) each with its `grant_id` (`:1275`), and the skills' effective set from `effective_entries_for_agent` (`:1294`). The route's test is `tests/test_bf1061_capability_switch_effect.py`; its stacked-rows case `test_stored_stacked_tool_rows_collapse_on_the_next_off` (`:436-452`) asserts the tuple `(False, "restriction", "none")` after an Off, which is the fresh read case 6.4-17 uses. **Why M5 exists:** without it every successful tool Off would have read "Sent, but a fresh read shows no change.", because `confirmTool` demanded a new row at `read`, and W1, W3, W4, T5 and T7 stated the old route (the Architect's decision A, with no Captain decision needed: it is S4's own wording and confirmation logic, inside the contract's scope, and it fails section 19 item 5 on the merged tree if left). The merge did not invalidate the campaign: no `ui/` file changed on main.
   - **The new `confirmTool`** (`crew/accessDraft.ts:201-208`), with its comment: `confirmTool` derives one permission and confirms only a fresh row of that permission and that direction:

     ```ts
     // BF-1061 (#2155): On is a grant at read, Off a restriction at none.
     const permission = enabled ? 'read' : 'none';
     return fresh.some(row => row.granted === enabled && row.permission === permission) ? 'applied' : 'unchanged';
     ```

     `fresh` is unchanged (the rows of the tool whose key was not in `before`). **`Confirmation` is narrowed to `'applied' | 'unchanged'` (`:198`); `'inert'` and T7 are removed**: after #2155 a 2xx skill On has already revoked every earlier row (a revoke failure propagates as a 500), so T7 could appear only if another writer acted between the write and the read, and for that race T8 ("Sent, but a fresh read shows no change.") is the honest text. `confirmSwitch` is `if (after === undefined) return 'unchanged'; return (after.granted ?? true) === enabled ? 'applied' : 'unchanged';` and keeps its `kind` parameter. A pre-repair row at `read` is in `before`, so it is never counted as fresh; the effective permission stays unstated (S1 `EXPLICIT_ONLY` stays true, S4-D14 holds): after an On, scope layers 1 and 2 can still return none before any grant applies (`registry.py:299-315`), and W1's "It lowers the tool to none" describes what the record itself does, in the wording of the already-approved W10.
   - **The four strings, verbatim as `crew/accessDraft.ts:86-89` has them at HEAD** (`W1_TOOL_RESTRICT`, `W2_TOOL_GRANT`, `W3_SKILL_RESTRICT`, `W4_SKILL_GRANT`; the same literals are typed in the unit test, so a reworded string fails it):
     - **W1:** `Adds a restriction at none and revokes every record of this tool already on file for this crew member, Tool Certifications records included. It lowers the tool to none.`
     - **W2:** `Adds a grant at read and revokes every restriction on this tool and every grant below write already on file for this crew member, Tool Certifications records included. A grant at write or full stays. It raises a lower permission to read.`
     - **W3:** `Adds a restriction and revokes every record of this skill already on file for this crew member, so the skill is out of this crew member's effective skill set.`
     - **W4:** `Adds a grant and revokes every record of this skill already on file for this crew member, restrictions included, so the skill is in this crew member's effective skill set.`
     - **D7 (a new 4.13 row): the tool Change line** reads `A grant at read` (On) or `A restriction at none` (Off) (`changeText`, `accessDraft.ts:138`); it had no row, and the contract's `:276` sample says `A restriction at read`. **T5's Off form** reads `Applied. The ship lists a new restriction at none.` (the On form `Applied. The ship lists a new grant at read.` is unchanged; `outcomeText`, `:230`). T7 is removed. W3 and W4 end at "effective skill set" and make no claim about the loaders: "effective skill set" is what the route computes and reports (`effective_entries_for_agent`, `:1294`), it is true before and after #2150, and the Architect rejected keeping the caveat until the merge (a base that moves after the gate, or an extra cycle of amendment, review and gate) and naming #2150 in a Captain-facing string. F220 records this resolution; F222 records the two Service Record strings that #2150's slice 3 (`c73a5e8c4`, in #2156) made false on main and that S4 did not write.
   - **The cases it changed** (the commit body): the `W1` to `W4` consts of the unit test; 6.1-1 and 6.1-3 (`A restriction at none`); **6.1-7** (the BF-1061 shapes: an Off confirmed by `[restriction none]` after `[g1 grant read]`, an On that keeps a write grant and adds a new read grant, and the old route's restriction at read now `unchanged`); **6.1-8** (a skill row that still reads the other way is `unchanged` for a skill as for a capability; retitled); **6.1-9** (the `'inert'` rows and the T7 loop deleted; T5's Off form); 6.4-2 (`A restriction at none`); 6.4-4 (code unchanged; a comment that the first re-read keeps the old restriction, a shape the route no longer gives a tool, and stands for the generic surviving-opener path, with 6.4-17 as the route's shape); 6.4-5 (a skill grant whose re-read still reads restricted says T8; retitled); 6.4-7 (its Off row at none); 6.4-8 (retitled). **New 6.4-17**: two old `file_reader` records (a restriction at read `g6` and a grant at read `g1`); "Restrict..." on the grant record lists both, the Change line is `A restriction at none` and What the ship does is W1; Apply POSTs `{"kind":"tool","id":"file_reader","enabled":false,"reason":"Captain disabled capability"}`; the re-read is the route's own tuple (one restriction at none, `g-new`); T5's Off form shows, the strip closes, one `file_reader` row reads `Off`, and the region has focus; a second half re-reads the old shape (the old records and a new restriction at read) and reads "Sent, but a fresh read shows no change.". The expected strings 6.4-2 and 6.4-17 compare are literals typed in the test (the round-1 repair of finding R1).
   - **The counts.** **78** named cases (one more than before M5), **90** runtime tests, **97** mutation rows (92 Vitest and 5 browser). The mutation rows: **P9** is re-anchored to the new return line (`old`: ` && row.permission === permission`, `new` empty; killed by 6.1-7), **P10** is retargeted to `const permission = enabled ? 'read' : 'none';` (`old` `enabled ? 'read' : 'none'`, `new` `'read'`, the pre-repair regression; killed by 6.1-7) and **P15** is new: the same edit as P10, run in part S4B against the panel (killed by 6.4-7 and 6.4-17); P11's anchor is unchanged. The campaign's part G is the record of these three (item 7).
   - **How to read the sections above now.** Sections 0 (`:26`), 1 item 2 (`:41`) and 2's rejected-alternatives row (`:76`) describe the old route (a restriction at read, an On that revokes nothing): read them as the route above. **4.2:** `changeText`'s tool case (`:276`) says `A restriction at none`; `Confirmation` (`:340`) is `'applied' | 'unchanged'`; `confirmTool` (`:343-348`) is the code above, and `confirmSwitch` (`:350-354`) is the two-line body above (no `'inert'`, `:353`); `outcomeText`'s `'inert'` line (`:370`) is deleted and T5's Off form (`:372`) says `a new restriction at none`; the paragraph at `:379` about `'inert'` and T7 is void. **4.13:** W1 to W4 (`:773-776`) are the four strings above (their evidence cells are `agents.py:1847-1897` and `registry.py:299-339`), T5 (`:791`) has the new Off form, T7 (`:793`) is removed, and D7 is added. **6:** items 1, 3, 7, 8 and 9 of 6.1 (`:856`, `:858`, `:862-864`) and items 2, 4, 5, 7 and 8 of 6.4 (`:886`, `:888-889`, `:891-892`; item 5's "the outcome is T7" is now T8, and item 8's "not T7" is void) read as the cases above, and 6.4-17 follows item 16. **14:** P9 (`:1094`, manifest `:1181`) and P10 (`:1095`, `:1182`) read as above and P15 is added; the manifest block keeps the 96 rows of parts A to F as written, and part G is the record of the rerun; the row total is 97. **16** (`:1305`): #2146 landed first (#2155, `7a3c106ee`) and M5 restated the strings. **17:** the PROGRESS bullet at `:1317` becomes "a tool or skill switch says which records it revokes, as #2155 left the route, and a skill switch says the skill leaves or joins the crew member's effective skill set" (the vision and cooldown clauses stay), and S4-D14 gains two sentences: "After #2155 an Off leaves one record; the UI still infers nothing, because the route reports records only and the scope layers can give none after On." and "The skill drafts name the effective skill set the route reports; they say nothing about the runtime loaders, which #2150 owns." (`DECISIONS.md` carries these two sentences as written, with the stated clause update; `PROGRESS.md` summarizes them, except that the last clause of the second, "which #2150 owns", reads "(#2150 merged as #2156 after M5, and the drafts' wording is true before and after it)" in `DECISIONS.md` because #2150 has merged); the "#2146 comment" line (`:1327`) becomes **#2146: none, closed by #2155; #2150: a notice naming the two Service Record strings of F222 is posted on it**. **19 item 5** (`:1356`) and **20 step 3** (`:1375`) state the repaired route: a tool Off revokes every record of the tool, Tool Certifications records included; a tool On adds a grant at read and revokes every restriction and every grant below write; a skill switch revokes every earlier record of the skill and says only that the skill leaves or joins the effective skill set (so "a restriction says that on its own it does not block the tool" in step 3 is void: the strip says what W1 says). **22:** F201 and F220 are resolved (nothing to file) and F221 to F224 are open. **24, X2:** "A tool Off also revokes Tool Certifications records; W1 says so." (the row's old text, "a tool restriction does not block", is void). **25:** rows 5 (#2146 OPEN at drafting; it is closed by #2155) and 7 (`agents.py:1801-1889` and `:1829-1832`, `:1841-1844`: the base's lines; the route is as above) cite the old route. **21 (PR text):** one bullet is added: "Merged main with #2155 (BF-1061), which repaired #2146: before this PR the tool and skill drafts were restated for the repaired route (W1 to W4, the tool Off change line, T5), and the 'still restricted' outcome (T7) was removed." It does not write close, fix or resolve next to `#2146`. A second bullet follows the second merge: "Merged main again with #2156 (BF-1062 slices 1 to 3, the runtime skill loaders) before the documents: no `ui/` file or route changed, and the drafts' wording stands." No disclosure line is added: #2150's runtime loaders reached main as #2156 before the gate (the pre-gate checks below), so the PR carries no "Until #2150 lands" line. **Not edited:** sections 0 to 26 keep their prebuild wording except the Status row and the F201 row (section 22); this record adds, outside those two rows, the manifest block under section 14, the follow-up rows F211 to F224 in section 22, and sections 27 and 28; **this entry wins** where they disagree. **The pre-gate checks** were required at S4's merge to decide only whether the PR carried that one disclosure line (not the strings), and whether main's move touched `ui/` or the routers. They were run at the second merge (`bfad2d099`, `origin/main` at `c47b0f518`), and each was run once more for this record with the same output: (1) `git log --oneline origin/main --grep "a skill switched Off no longer loads on a turn"` finds `37af7583c`; (2) `git grep -n "_admit_for_agent" origin/main -- src/probos/cognitive/skill_catalog.py` finds it at `:413`, `:415`, `:520`, `:559` and `:606`, and on five more lines (`:510`, `:539`, `:579`, `:623`, `:643`); (3) `git diff --stat 5227abd01 origin/main -- ui/ src/probos/routers/` prints nothing (exit 0). The loader repair is on main, so there is no disclosure line, and no hit of the third check was left to read before the gate.

4. **M1, M2, M3a, M3b, M4a and M5 as built** (the commit bodies are the sources; section 27 has the review rounds and item 2 the departures and readings; this item says what each commit holds). **M1** `af1e18684` (5 paths, +1051/-260): `profile/CapabilityPanel.tsx` is rebuilt on the M0 modules. A press on a tool, skill or mesh row opens a draft under that row (crew member, item, now, change, source, what the ship does) with Apply and Discard; Apply reads the item again, stops if it changed, writes once with today's route, body and reason, reads again and says what the ship now reports. The read moves onto `ResourceState` with a validator of every member the editor renders (a malformed row is a failed read with a Retry that focuses the region, not a render error); each tool record is its own row keyed by its grant id; a draft whose row has gone renders its strip after the mesh list; a late read or write for another crew member lands nowhere. 16 named cases (6.4); pins P2 and P3, and the one case the pin list missed (item 2). **M2** `95861a9ae` (10 paths, +1439/-212): the Service Record's ambient vision is a one-change draft (Apply reads the crew record fresh, `GET /api/crew/{id}/record`, stops if the value changed, writes once with today's route, body and reason, and reads again; the row's state is its own span and its opener says what a press would change), the crew member's pending capability requests show in their own section through the shared request card (a filter that says what it leaves out, and a region that takes focus when a card retires), Trust is one reported row with a caption in `crew/TrustReading.ts`; Tool Certifications' list is tagged with the member it was read for, Certify and Restrict open a draft (a certify opened before the list has loaded says so: D6), Revoke opens a draft whose Apply checks that the grant is still listed before it sends the DELETE, and an applied revoke gives the region focus; Skill records' two reads move onto `ResourceState` with validators. 16 named cases: 6.5 (8), 6.6 (6), 6.7 (2); pins P4 (`ServiceRecord.vision.test.tsx`), P5 (three ranges of `ServiceRecord.truth.ad1312s1b.test.tsx`) and P6 (`ToolCertifications.test.tsx`: each submit first awaits the member's list, each submit or revoke is followed by Apply). The new tests assert every 4.13 sentence they cover as a literal typed in the test. **M3a** `4ddcf39fe` (11 paths, +936/-109): the box comes from the stored rectangle, the display mode and the window through the pure `personnel/personnelRect.ts`, applied at render and never stored (full window below 768 px, docked and maximized as today, the panes stacked below 640 px with the roster capped at 40% of the height with a 160 px floor; drag and resize keep writing the rectangle through the store, and only above 768 px in floating mode); the console takes the shared overlay lifecycle (Escape closes it from anywhere inside it; focus returns to the opener, or to the Crew navigation entry when the opener is gone; an open draft is ended by Escape first and by closing, and a switch of view or member removes it); the header controls, roster rows and view buttons are shared buttons with their old names and test ids and the state in `aria-current` and `aria-pressed`. Metrics and the Locker take the same lifecycle; Metrics' header wraps; Refresh and Close are shared icon buttons; the Locker starts under the band, its catalog read goes through the resource model with a validator, and a pack's expander is a `Disclosure` in a fixed column. 14 named cases: 6.8 (3), 6.9 (7), 6.10 (4); pin P7 (the two `ShipsLockerPanel` suites hear Escape on the panel and read the catalog's loading and failure lines as the shared status text). **M3b** `d8cd2d380` (9 paths, +394/-192): every native field and button in the thirteen administration files comes from the shared controls: 15 fields (Skill library's seven, Tool Certifications' four, Standing Orders' two, Skill management's pick and Role picker's crew picker) on `Input`, `Select` and `Textarea`, 22 buttons on `Button`, the expanders on `Disclosure`, and the Health tab's slider on `Range` with today's write handler (its draft is M4a); each field is named by its visible label through `Field` or by an `aria-label` equal to its visible label or placeholder; `convertedAreas.guard.test.ts` scans the 13 files (`crew/AccessDraftStrip.tsx` among them, control-free) and its shared-import pattern names `Textarea`; the Skill coverage Retry region; 2 named cases (6.11-2, and 6.9-8 appended to Personnel's lifecycle file). **M4a** `2fd26c7c0` (3 paths, +529/-64): Health's Trust block and sparkline are gone (F161, F177); the cooldown slider (the shared `Range`, "Proactive think interval") no longer writes on every move: a change opens a one-change draft under it (W8: the write replaces any think-interval override, a Counselor's included), the slider keeps focus so the arrow keys keep adjusting, Escape on it discards, and a step back to the shown value discards too. Apply reads the profile fresh (`GET /api/agent/{id}/profile` through `readResource` and the exported `validProfile`) and sends nothing when the fresh cooldown differs from the draft's (the draft goes stale at once and the value found is kept with it, so it stays stale whatever the room's reload brings); otherwise it sends exactly one PUT with today's URL, method, header and body, asks the room to read again and says what the ship reports (C1 to C5). The draft ends with its host (the Health tab leaving) or a change of crew member, and a write not yet sent is not sent. Info shows "Trust score (reported)" under Rank with its caption (0 reads 0%, a missing value reads Not reported). 7 named cases (6.12-1 to 6.12-7). **M5** `f6e0256a2` (3 paths, +92/-36: `crew/accessDraft.ts` and the two test files that carry its wording and logic): the amendment of item 3; its checks, on the frozen candidate in an export (Node 22, the capped runner): `tsc -b` exit 0 (its first run listed one error, TS2307 at `ui/src/__tests__/voiceModulation.test.ts:245`, because the export lacked `tests/fixtures/intent_parity_vectors.json`, which that untouched test imports from outside `ui/`; with that one file added from the same commit, exit 0); Vitest over `src/components/crew`, `src/components/profile`, `src/components/personnel` and the `convertedAreas` guard, one worker: 100 files and 1,179 tests, 1,175 passed, and the 4 that failed are the ConsultedEvidence production HTTP crossing cases that need the Python bridge `tests/fixtures/consulted_evidence_bridge.py`, absent from the export (the same file passes in the full build tree, 19 of 19; neither test file is touched by S4); every new S4 test file (the `ad1312s4` name filter): 11 files, 76 tests, all pass; the mutation rerun (item 7).

5. **M4b as built (section 9).** `4814c93fe` has 4 paths, +926/-2: three new files, tests and test data only, and pin P8's two lines in an existing spec; no production file. `ui/e2e/ad1312s4-administration.spec.ts` is 863 lines as committed (`git show 4814c93fe:ui/e2e/ad1312s4-administration.spec.ts`; the Builder's saved report counted 862, before the round-1 repair), with the config pair `ui/playwright.ad1312s4.config.ts` (42 lines) and `ui/vite.ad1312s4.config.ts` (18 lines). **The config pair** is S3's cloned: port **5223** (`PROBOS_AD1312S4_PORT`, default 5223, an integer from 1024 to 65535), `testMatch` `ad1312s4-administration.spec.ts`, `outputDir` `./test-results/ad1312s4`, one worker, no retry, `timeout` 60 s and `expect.timeout` 10 s (the timeout of the awaited polls), `webServer.command` `npm run dev -- --config vite.ad1312s4.config.ts` (Vite's development modules, `strictPort`, `proxy: {}`, `reuseExistingServer: false`), and three projects: `w390` at 390 by 844, `w768` at 768 by 1024 and `w1440` at 1440 by 900. **Port check** (section 9 asks for the command and its output): `Get-NetTCPConnection -LocalPort 5223 -State Listen -ErrorAction SilentlyContinue` printed nothing at the Builder's first check and at every later one, and no listener on 5193, 5215, 5217, 5221 or 5223 remained after the runs (the Builder's report). **The three tests** (the `test(` lines of the committed spec; each runs in the three projects, 9 runs): E1 at `:611`, "E1 Personnel: the keyboard walk with the Bridge open, then its box, the band, the header controls and the crew pickers with the Bridge closed"; E2 at `:753`, "E2 Metrics and the Ship's Locker: opened from their stations by keyboard, Escape returns focus, and with the Bridge closed the band is clear and Metrics' controls are in reach"; E3 at `:831`, "E3 Cooldown: ArrowRight opens the draft with focus kept on the slider and nothing sent, and Escape closes it with the interval unchanged". **The five differences from S3's setup** (a local copy of `ad1312s3-settings.spec.ts`; the contract's section 9 counted four): (1) the app state names the members these walks read; (2) the fixtures add every read the walks make (`GET /api/system/services` included: expanding Engineering mounts `useServiceStatus`); (3) the Settings locators are not copied; (4) the hooks also require `deniedHttp` empty (`afterEach` asserts `escapedHttp`, `escapedSockets`, `browserErrors` and `deniedHttp` all empty, that the test's anchor read was delivered, and that no `POST`, `PUT`, `PATCH` or `DELETE` was delivered or denied); (5) **`assetPaths` also allows Vite's client env module at its computed real `/@fs/` path** (`:72-76`), because `ui/node_modules` may be a junction into another worktree's install and Vite then serves `env.mjs` from the package's real location, which S3's in-root-only list denies (the Builder's first nine runs failed on it: 9 failed in 434.9 s). **The fixtures: 46 exact keys, all `GET`**, through the issue-1369 isolation helper (counted from the committed spec: 37 entries written one by one, 7 work-item status reads at `limit=101` and 2 at `limit=21`), each answered in the shape its consumer's validator takes: roster `isRosterPayload`, record `isCrewRecord`, capabilities `isCapabilitiesBody`, certifications `isCertificationsPayload`, skills `isSkillsPayload`, registry `isRegistryPayload`, the actionable requests (one pending for Ezri) `isCapabilityRequestView`, metrics and history `isBehavioralMetricsLatest` and `isBehavioralMetricsHistory`, the Locker's catalog and packs `isCatalogBody` and `isPacksInventory`, Ezri's profile with `proactiveCooldown: 300` `validProfile`, `GET /api/config` `isConfigSnapshot`, `{ services: [] }` for `useServiceStatus`'s `validPayload`, `GET /api/tools`, `GET /api/crew/roles` (`{ roles: [] }`, as `fetchRolesApi` reads it), and S3's first-load keys without the Settings ones (the validators are the Builder's report's). **The report-only boxes** are attached next to the measurement's cells and never asserted (the Builder's report): at `w390` Personnel's container went from the measurement's 120,80,880x660 to 0,40,390x804, the roster pane to 1,137,388x97 above the record pane 1,234,388x609, and Dock and Maximize from 15x15, and Close from 16x16, off screen to 24x24 at x 281, 315 and 349; at `w768` the container is 0,80,768x660 with the panes side by side (260 and 506 wide); at `w1440` the floating container is unchanged and the docked stack's panes are 519 wide each; the header is 49 px tall at every width where the measurement had 41; the pickers are 200 px (`tool-agent-select`) and 240 px (`role-agent-select`) wide at all three widths, so the fallback of the M3b decision was not needed; Metrics at 390 has its window at 60,60,270x724 with Refresh at x 127.5 (was 428.92) and Close at x 166.5 (was 467.92); the Locker starts at y 40 at every width. **The three browser-run series.** (a) The Builder's, in the build worktree, on the round-0 bytes: 9 failed (the junction); then 9 passed (34.9 s) and 9 passed (37.7 s); after the round-1 repair, 9 passed twice more (33.0 s, 31.6 s) and 9 passed (31.5 s) on the committed bytes. The four neighbouring specs (`ad1312s1a-crew`, `ad1312s1b-records`, `ad1202-bridge-shell`, `ad1312s3-settings`) share the same in-root-only `assetPaths`; `ad1312s1a-crew` ran in the build worktree and failed 8 of 8 on that one denied `/@fs/` read, which is the junction and not an S4 change, and the other three were not run there; all four ran in the lab. The specs without an `assetPaths` allowlist (16 of 34, by `git grep -L assetPaths f6e0256a2 -- ':(glob)ui/e2e/*.spec.ts'`) were not examined for this. (b) The lab's, on the round-1 tree (item 8). (c) The lab's, on the final M4b bytes (item 8). **Review:** two rounds (section 27): F1 (three reads awaited), F3 (the header's count of five) and the recorded F2 (F213); round 2 added pin P8's path and returned READY.

6. **Counts and pins.** The facts file's section C counts the **new** test files only: **11 files and 76 cases**, counting each row of an `it.each` as one. The contract's own totals were **76 named cases** (74 in 11 new files and 2 appended to existing files) and **88 runtime tests** (the 76 and the guard's `it.each`, which adds one test per newly scanned file that is not control-free: the 13 administration files less the control-free `crew/AccessDraftStrip.tsx`, 12); they became **77 and 89** with M3b's case 6.9-8 (the Architect's M3b decision; **row C12 changed no count**: its leg is inside 6.4-4, and the M1 decision says "Cases: 76, unchanged" and "Runtime tests: 88, unchanged") and **78 and 90** with M5's case 6.4-17 (M5's commit body). The cases each milestone added, and the running total:

   | M | Added | Where | Named total |
   |---|---|---|---|
   | M0 | 22 | 6.1 (10), 6.2 (4), 6.3 (7) in new files; 6.11-1 appended to `formPrimitives.ad1312s3.test.tsx` | 22 |
   | M1 | 16 | 6.4 (16) | 38 |
   | M2 | 16 | 6.5 (8), 6.6 (6), 6.7 (2) | 54 |
   | M3a | 14 | 6.8 (3), 6.9 (7), 6.10 (4) | 68 |
   | M3b | 2 | 6.11-2 appended to `convertedAreas.guard.test.ts`; 6.9-8 appended to the lifecycle file | 70 |
   | M4a | 7 | 6.12 (7) | 77 |
   | M5 | 1 | 6.4-17 in the capability-panel draft file | 78 |

   Reconciliation with the facts file's table: 10 + 4 + 7 (M0's three files) + 17 (6.4, with 6.4-17) + 8 + 6 + 2 (M2's three) + 3 + 8 + 4 (M3a's three, with 6.9-8 in the 8) + 7 (6.12) = **76 cases in 11 new files**, and 76 + the 2 appended cases (6.11-1 and 6.11-2) = **78**. **The cases S4 added to existing files, and the pins P1 to P8, counted from git** (`git diff e85f6a4b0 f6e0256a2 -- <file>` for each of the ten existing files the facts file lists; the added and removed `it(` and `test(` lines are the lines matching `^[+-]\s*(it|test)(\.each\(|\()`): exactly **2** are new cases, `6.11-1` in `formPrimitives.ad1312s3.test.tsx` (+26/-1) and `6.11-2` in `convertedAreas.guard.test.ts` (+72/-9). The other added `it(` lines are retitled pre-existing cases, each with a removed counterpart: 3 added and 3 removed in `ServiceRecord.vision.test.tsx` (P4, +31/-15), 1 and 1 in `CapabilityPanel.inspect.ad1312s1a.test.tsx` (P3, +22/-13) and 7 and 7 in `CapabilityPanel.test.tsx` (P2, +99/-48); `ToolCertifications.test.tsx` (P6, +18/-4), `ServiceRecord.truth.ad1312s1b.test.tsx` (P5, +32/-21), `ShipsLockerPanel.test.tsx` (+6/-3) and `ShipsLockerPanel.truth.ad1312s1b.test.tsx` (+2/-1) (P7) and `ui/e2e/ad1312s1a-crew.spec.ts` (P8, +3/-2) have none. `convertedAreas.guard.test.ts` also carries P1. The pins are therefore **eight in nine existing files** (P1 the guard; P2, P3, P4, P5, P6; P7 in two; P8 the browser spec), and the tenth file of the facts table is the one with 6.11-1. The contract's "76 named cases" counted 6.11-1 and 6.11-2 as its two appended cases, which this count confirms.

7. **The mutation campaign of record (section 14, its manifest and the rows the build added).** Each row is one or more exact-string edits of one file (the manifest block in section 14: 96 lines in 6 lists, parts A to F, written from the files built at M3b and M4a, `old` occurring once on every line); each distinct command's baseline ran first, and the restored file was compared with the original after every row by hash: **no restore failure in any run**. A row is KILLED when its command fails, and each kill was confirmed by the name of the failing test, which is the row's case. **The counts (the facts file's section D):** part A 29 Vitest rows and part B 15 at M3a (`4ddcf39fe682`), part C 14 and part D 27 at M3b (`d8cd2d380ad4`) and part E 6 at M4a (`2fd26c7c0ab7`): **91 first-run Vitest rows, all killed**; part F, the **5 browser rows** B1 to B5, run against the M4b candidate (`refs/review/ad1312s4-m4b2`, the tree committed as `4814c93fe`), all killed. That is **96 of 96 killed before M5**, with no survivor. Part G, the rerun that section 14's rule 4 requires after M5, ran 19 rows on the M5 candidate (`refs/review/ad1312s4-m5c`, the tree committed as `f6e0256a2`): the 18 rows of parts A and B that M5's three files affect and the new row P15, **19 of 19 killed**, baselines S4A 77 passed (77) and S4B 46 passed (46). That is **97 of 97 killed after M5 (92 Vitest rows and 5 browser rows), 115 row runs, no survivor and no restore failure.** (The facts file's part G lists every row KILLED; checked against the table below.) The tables are the facts file's section D, each part's run of record; the "killed by" column is the failing test's case id, or its title where it has none.

- part A (Vitest rows) at `4ddcf39fe682`: 29 rows; KILLED 29; restore failures 0; baselines: S4A 77 passed (77)
- part B (Vitest rows) at `4ddcf39fe682`: 15 rows; KILLED 15; restore failures 0; baselines: S4B 45 passed (45)
- part C (Vitest rows) at `d8cd2d380ad4`: 14 rows; KILLED 14; restore failures 0; baselines: S4C 16 passed (16)
- part D (Vitest rows) at `d8cd2d380ad4`: 27 rows; KILLED 27; restore failures 0; baselines: S4D 79 passed (79)
- part E (Vitest rows) at `2fd26c7c0ab7`: 6 rows; KILLED 6; restore failures 0; baselines: S4C 23 passed (23)
- part F (browser rows (Playwright, nine runs)) at `refs/review/ad1312s4-m4b2`: 5 rows; KILLED 5; restore failures 0; baselines: S4E 9 passed (33.1s)
- part G (Vitest rows rerun at M5 (rule 4) and the new row P15) at `refs/review/ad1312s4-m5c`: 19 rows; KILLED 19; restore failures 0; baselines: S4A 77 passed (77), S4B 46 passed (46)
- all parts: 115 row runs, 97 distinct rows; part G repeats 18 rows of parts A and B at M5 (the record for them) and adds 1 new (P15).

### Part A, the run of record (Vitest)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| S1 | ui/ConfirmStrip.tsx | if (!pending) onCancel(); | KILLED | 6.2-2 |
| S2 | ui/ConfirmStrip.tsx | const confirm = (): void => { if (!confirmDisabled) onConfirm(); }; | KILLED | 6.2-3 |
| S3 | ui/ConfirmStrip.tsx | <Button data-testid={ | KILLED | 6.2-3 |
| S4 | ui/ConfirmStrip.tsx | useLayoutEffect(() => { if (focusCancelOnMount) cancel.current?.focus(); }, []); | KILLED | 6.2-4 |
| S5 | ui/ConfirmStrip.tsx | {status !== undefined && <span role="status">{status ?? ''}</span>} | KILLED | 6.2-1, 6.2-4, 6.3-4 |
| S6 | ui/ConfirmStrip.tsx | <Button ref={cancel} data-testid={ | KILLED | 6.2-1, 6.2-2 |
| P1 | crew/accessDraft.ts | if (draft.agentId !== agentId) return 'foreign'; | KILLED | 6.1-4 |
| P2 | crew/accessDraft.ts | return current === draft.from ? 'open' : 'stale'; | KILLED | 6.1-4 |
| P3 | crew/accessDraft.ts | const records = rows.filter(row => row.id === toolId); | KILLED | 6.1-5 |
| P4 | crew/accessDraft.ts | return records.map(row => `${row.grant_id ?? ''}:${row.source}:${row.permission ?? ''}:${S | KILLED | 6.1-5 |
| P5 | crew/accessDraft.ts | const key = typeof row.grant_id === 'string' && row.grant_id !== '' ? row.grant_id : `${ro | KILLED | 6.1-10 |
| P6 | crew/accessDraft.ts | case 404: return | KILLED | 6.1-6 |
| P7 | crew/accessDraft.ts | case 503: return | KILLED | 6.1-6 |
| P8 | crew/accessDraft.ts | const detail = typeof raw === 'string' ? raw : null; | KILLED | 6.1-6 |
| P9 | crew/accessDraft.ts | return fresh.some(row => row.granted === enabled && row.permission === 'read') ? 'applied' | KILLED | 6.1-7 |
| P10 | crew/accessDraft.ts | return kind === 'skill' && enabled ? 'inert' : 'unchanged'; | KILLED | 6.1-8 |
| P11 | crew/accessDraft.ts | case 'tool': return draft.enabled ? W2_TOOL_GRANT : W1_TOOL_RESTRICT; | KILLED | 6.1-1, 6.1-3 |
| P12 | crew/accessDraft.ts |  | KILLED | 6.1-2 |
| P13 | crew/accessDraft.ts | return rest === 0 ? | KILLED | 6.1-2, 6.1-9 |
| P14 | crew/accessDraft.ts | return after.some(cert => cert.grant_id === grantId) ? 'unchanged' : 'applied'; | KILLED | 6.1-7 |
| H1 | crew/AccessDraftStrip.tsx | if (access !== null && (!active \|\| access.draft.agentId !== agentId)) setAccess(null); | KILLED | 6.3-1, 6.3-2, 6.3-4 |
| H2 | crew/AccessDraftStrip.tsx |  | KILLED | 6.3-2 |
| H3 | crew/AccessDraftStrip.tsx | if (live !== null && live.draft.rowKey !== draft.rowKey) return; | KILLED | 6.3-3 |
| H4 | crew/AccessDraftStrip.tsx | if (live === null \|\| live.applying) return; | KILLED | 6.3-5 |
| H5 | crew/AccessDraftStrip.tsx | focusOpener(live.draft.rowKey); | KILLED | 6.3-3, 6.3-5 |
| H6 | crew/AccessDraftStrip.tsx | if (current.current?.draft !== draft) return; | KILLED | 6.3-4 |
| H7 | crew/AccessDraftStrip.tsx | setAccess(live => (live !== null && live.draft === draft ? { ...live, applying: false, mes | KILLED | 6.3-4 |
| H8 | crew/AccessDraftStrip.tsx | if (live === null \|\| live.draft !== draft \|\| live.applying) return false; | KILLED | 6.3-5 |
| H11 | crew/AccessDraftStrip.tsx | useLayoutEffect(() => () => { current.current = null; }, []); | KILLED | 6.3-7 |

Rows of this part rerun at M5 (part G holds the record for them, on the M5 candidate): P1, P2, P3, P4, P5, P6, P7, P8, P9, P10, P11, P12, P13, P14.

### Part B, the run of record (Vitest)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| H9 | crew/AccessDraftStrip.tsx | outcome: outcome !== null && outcome.agentId === agentId ? outcome.text : null, | KILLED | 6.4-16 |
| H10 | crew/AccessDraftStrip.tsx |  | KILLED | 6.4-9 |
| C1 | profile/CapabilityPanel.tsx | if (fingerprintIn(draft, before) !== draft.from) { | KILLED | 6.4-9, 6.4-10 |
| C2 | profile/CapabilityPanel.tsx | if (!host.isCurrent(draft)) return; | KILLED | 6.4-12 |
| C3 | profile/CapabilityPanel.tsx | const refusal = answer === null ? null : refusalMessage(answer); | KILLED | 6.4-6 |
| C4 | profile/CapabilityPanel.tsx | if (via !== 'answer' && confirmIn(draft, before, after) !== 'applied') host.settle(draft,  | KILLED | 6.4-5, 6.4-7, 6.4-8, "a failed POST leaves the row as the ship repor...", "a failed capability POST leaves the row as the..." |
| C5 | profile/CapabilityPanel.tsx | showRows(draft.agentId, before); | KILLED | 6.4-9, 6.4-10, 6.4-15 |
| C6 | profile/CapabilityPanel.tsx | const showRows = (identity: string, data: CapabilitiesResponse): void => setRead(previous  | KILLED | 6.4-12, 6.4-16 |
| C7 | profile/CapabilityPanel.tsx | tools.map((c, index) => <Fragment key={toolIds[index].key}>{toolRow(c, toolIds[index])}</F | KILLED | 6.4-13 |
| C8 | profile/CapabilityPanel.tsx | tools.map((c, index) => <CapabilityInspectRow key={inspectToolIds[index].key} cap={c} kind | KILLED | 6.4-13 |
| C9 | profile/CapabilityPanel.tsx |  | KILLED | 6.4-1 |
| C10 | profile/CapabilityPanel.tsx |  | KILLED | 6.4-1, 6.4-3, 6.4-4, 6.4-10 |
| C11 | profile/CapabilityPanel.tsx | reason: enabled ? 'Captain enabled capability' : 'Captain disabled capability', | KILLED | 6.4-4, 6.4-13 |
| C12 | profile/CapabilityPanel.tsx | else host.finish(draft, text, 'cap-draft', !openerKeys(after).has(draft.rowKey)); | KILLED | 6.4-4 |
| C13 | profile/CapabilityPanel.tsx | host.finish(draft, REREAD_FAILED, 'cap-draft', !openerKeys(before).has(draft.rowKey)); | KILLED | 6.4-15 |

Rows of this part rerun at M5 (part G holds the record for them, on the M5 candidate): C4, C10, C11, C12.

### Part C, the run of record (Vitest)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| H12 | crew/AccessDraftStrip.tsx | useLayoutEffect(() => { if (relocated && (document.activeElement === null \|\| document.acti | KILLED | 6.6-6 |
| R1 | personnel/ServiceRecord.tsx | const rows = (resource.data?.requests.filter(isCapabilityRequestView) ?? []).filter(row => | KILLED | 6.5-4, 6.5-5 |
| R2 | personnel/ServiceRecord.tsx |  | KILLED | 6.5-4 |
| R3 | personnel/ServiceRecord.tsx | onRetired={() => regionRef.current?.focus()} | KILLED | 6.5-6 |
| R4 | crew/TrustReading.ts | if (score !== null) return | KILLED | 6.5-7 |
| R5 | personnel/ServiceRecord.tsx | reason: next ? 'Captain granted ambient vision' : 'Captain revoked ambient vision', | KILLED | 6.5-1 |
| T1 | personnel/ToolCertifications.tsx | permission: draft.isRestriction ? 'none' : draft.permission, | KILLED | 6.6-2 |
| T2 | personnel/ToolCertifications.tsx | if (reset) setGrant(EMPTY_GRANT); | KILLED | 6.6-1 |
| T3 | personnel/ToolCertifications.tsx | if (reset) setGrant(EMPTY_GRANT); | KILLED | 6.6-5 |
| T4 | personnel/ToolCertifications.tsx | const certifications = certs.agentId === selectedAgentId ? certs.rows : null; | KILLED | 6.6-6 |
| T5 | personnel/ToolCertifications.tsx | if (!host.isCurrent(draft)) return; // revoke: before the gone check and the DELETE | KILLED | 6.6-5 |
| T6 | personnel/ToolCertifications.tsx | if (certifications === null) { setGrantError('Tool qualifications were still loading. Try  | KILLED | 6.6-6 |
| K1 | personnel/SkillManagement.tsx | && Number.isFinite(member.proficiency) | KILLED | 6.7-1 |
| K2 | personnel/SkillManagement.tsx | if (!agentId \|\| live.current === null \|\| live.current.agentId !== agentId) return; | KILLED | 6.7-1 |

### Part D, the run of record (Vitest)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| Q1 | personnel/personnelRect.ts | if (innerWidth < PERSONNEL_FULL_BELOW) return placed(0, TOP_BAND_BOTTOM, innerWidth, usabl | KILLED | 6.8-1, 6.9-5, 6.9-7 |
| Q2 | personnel/personnelRect.ts | const top = clamp(finite(stored.y, PERSONNEL_DEFAULT_RECT.y), TOP_BAND_BOTTOM, innerHeight | KILLED | 6.8-2 |
| Q3 | personnel/personnelRect.ts | const width = Math.min(finite(stored.w, PERSONNEL_DEFAULT_RECT.w), innerWidth); | KILLED | 6.8-2 |
| Q4 | personnel/personnelRect.ts | { left, top, width, height, full, stacked: width < PERSONNEL_PANES_STACK_BELOW } | KILLED | 6.8-1, 6.8-2, 6.8-3, 6.9-5 |
| L1 | personnel/CrewPersonnelConsole.tsx | onKeyDown={lifecycle.onKeyDown} | KILLED | 6.9-1, 6.9-2 |
| L2 | personnel/CrewPersonnelConsole.tsx | fallbackFocus: () => navFocusTarget('crew'), | KILLED | 6.9-1 |
| L3 | personnel/CrewPersonnelConsole.tsx | <ServiceRecord agentId={selected.agent_id} summary={selected} active={open} /> | KILLED | 6.9-6 |
| L4 | personnel/CrewPersonnelConsole.tsx |  | KILLED | 6.9-3 |
| M1 | BehavioralMetricsPanel.tsx | onKeyDown={lifecycle.onKeyDown} | KILLED | 6.10-1 |
| M5 | BehavioralMetricsPanel.tsx | display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap',  | KILLED | 6.10-2 |
| M2 | bridge/ShipsLockerPanel.tsx | position: 'fixed', top: TOP_BAND_BOTTOM, left: 0, right: 0, bottom: 0, zIndex: 30, backgro | KILLED | 6.10-3 |
| M3 | bridge/ShipsLockerPanel.tsx | && isTextList(tool.held_by); | KILLED | 6.10-4 |
| M4 | bridge/ShipsLockerPanel.tsx | onRetry={() => { catalogRef.current?.focus(); setCatalogAttempt(n => n + 1); }} | KILLED | 6.10-4 |
| G1 | ui/__tests__/convertedAreas.guard.test.ts | const SHARED_CONTROL_IMPORT = /from\s+['"](?:\.{1,2}\/ui\/\|\.\/)(?:Button\|IconButton\|Discl | KILLED | "ui/ConfirmStrip.tsx still imports a shared con..." |
| M6 | BehavioralMetricsPanel.tsx | <ResourceStatus label="Behavioral metrics" state={resource} onRetry={() => { rootRef.curre | KILLED | 6.10-1 |
| M7 | BehavioralMetricsPanel.tsx | <ResourceStatus label="Metric history" state={historyResource} onRetry={() => { rootRef.cu | KILLED | 6.10-1 |
| M8 | bridge/ShipsLockerPanel.tsx | <ResourceStatus label="Capability packs" state={packs} onRetry={() => { catalogRef.current | KILLED | 6.10-3 |
| M9 | bridge/ShipsLockerPanel.tsx | <ResourceStatus label="Pack components" state={detail} onRetry={() => { catalogRef.current | KILLED | 6.10-3 |
| M10 | bridge/ShipsLockerPanel.tsx | style={{ cursor: 'pointer', color: '#c8d0e0', flexBasis: 160, flexShrink: 0, overflowWrap: | KILLED | 6.10-3 |
| L5 | personnel/CrewPersonnelConsole.tsx | onRetry={() => { rootRef.current?.focus(); void readRoster(); }} | KILLED | 6.9-1 |
| R6 | personnel/ServiceRecord.tsx | onRetry={() => { recordStatusRef.current?.focus(); setRecordAttempt((n) => n + 1); }} | KILLED | 6.9-1 |
| R7 | personnel/ServiceRecord.tsx | onRetry={() => { qualificationsRef.current?.focus(); setCertAttempt((n) => n + 1); }} | KILLED | 6.9-1 |
| W1 | personnel/RolePicker.tsx | <Field label="Apply to crew member" style={{ marginBottom: 14, width: 'fit-content', minWi | KILLED | 6.9-8 |
| W2 | personnel/ToolCertifications.tsx | <div style={{ minWidth: 200 }}> | KILLED | 6.9-8 |
| N1 | personnel/StandingOrders.tsx | aria-label="Issue a Captain's order..." | KILLED | 6.9-8 |
| D1 | personnel/SkillCoverage.tsx | const expandable = s.holders.length > 0; | KILLED | 6.9-8 |
| V1 | personnel/SkillCoverage.tsx | const retry = (): void => { regionRef.current?.focus(); load(); }; | KILLED | 6.9-1 |

### Part E, the run of record (Vitest)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| E1 | profile/ProfileHealthTab.tsx | event.preventDefault(); | KILLED | 6.12-5 |
| E2 | profile/ProfileHealthTab.tsx |  | KILLED | 6.12-4 |
| E3 | profile/ProfileHealthTab.tsx |  | KILLED | 6.12-5 |
| E4 | profile/ProfileHealthTab.tsx |  | KILLED | 6.12-3 |
| E5 | profile/ProfileHealthTab.tsx | if (String(fresh.proactiveCooldown) !== draft.from) { | KILLED | 6.12-5 |
| E6 | profile/ProfileHealthTab.tsx | setFound({ draft, value: fresh.proactiveCooldown }); | KILLED | 6.12-5 |

### Part F, the run of record (E1 to E3 are the browser spec's tests)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| B1 | personnel/CrewPersonnelConsole.tsx | as L1 (ui/src/components/personnel/CrewPersonnelConsole.tsx): 'onKeyDown={lifecycle.onKeyD | KILLED | E1[w1440], E1[w390], E1[w768] |
| B2 | personnel/personnelRect.ts | as Q1 (ui/src/components/personnel/personnelRect.ts): 'innerWidth < PERSONNEL_FULL_BELOW'  | KILLED | E1[w390] |
| B3 | profile/ProfileHealthTab.tsx | as E4 (ui/src/components/profile/ProfileHealthTab.tsx): '{false}' -> '{true}' | KILLED | E3[w1440], E3[w390], E3[w768] |
| B4 | bridge/ShipsLockerPanel.tsx | as M2 (ui/src/components/bridge/ShipsLockerPanel.tsx): 'top: TOP_BAND_BOTTOM' -> 'top: 0' | KILLED | E2[w1440], E2[w390], E2[w768] |
| B5 | BehavioralMetricsPanel.tsx | as M5 (ui/src/components/BehavioralMetricsPanel.tsx): "justifyContent: 'space-between', fl | KILLED | E2[w390] |

### Part G, the run of record (Vitest; the record for the rows it repeats)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| P1 | crew/accessDraft.ts | if (draft.agentId !== agentId) return 'foreign'; | KILLED | 6.1-4 |
| P2 | crew/accessDraft.ts | return current === draft.from ? 'open' : 'stale'; | KILLED | 6.1-4 |
| P3 | crew/accessDraft.ts | const records = rows.filter(row => row.id === toolId); | KILLED | 6.1-5 |
| P4 | crew/accessDraft.ts | return records.map(row => `${row.grant_id ?? ''}:${row.source}:${row.permission ?? ''}:${S | KILLED | 6.1-5 |
| P5 | crew/accessDraft.ts | const key = typeof row.grant_id === 'string' && row.grant_id !== '' ? row.grant_id : `${ro | KILLED | 6.1-7, 6.1-10 |
| P6 | crew/accessDraft.ts | case 404: return | KILLED | 6.1-6 |
| P7 | crew/accessDraft.ts | case 503: return | KILLED | 6.1-6 |
| P8 | crew/accessDraft.ts | const detail = typeof raw === 'string' ? raw : null; | KILLED | 6.1-6 |
| P9 | crew/accessDraft.ts | && row.permission === permission removed | KILLED | 6.1-7 |
| P10 | crew/accessDraft.ts | enabled ? 'read' : 'none' -> 'read' | KILLED | 6.1-7 |
| P11 | crew/accessDraft.ts | case 'tool': return draft.enabled ? W2_TOOL_GRANT : W1_TOOL_RESTRICT; | KILLED | 6.1-1, 6.1-3 |
| P12 | crew/accessDraft.ts |  | KILLED | 6.1-2 |
| P13 | crew/accessDraft.ts | return rest === 0 ? | KILLED | 6.1-2, 6.1-9 |
| P14 | crew/accessDraft.ts | return after.some(cert => cert.grant_id === grantId) ? 'unchanged' : 'applied'; | KILLED | 6.1-7 |
| C4 | profile/CapabilityPanel.tsx | if (via !== 'answer' && confirmIn(draft, before, after) !== 'applied') host.settle(draft,  | KILLED | 6.4-5, 6.4-7, 6.4-8, "a failed POST leaves the row as the ship repor...", "a failed capability POST leaves the row as the..." |
| C10 | profile/CapabilityPanel.tsx |  | KILLED | 6.4-1, 6.4-3, 6.4-4, 6.4-10 |
| C11 | profile/CapabilityPanel.tsx | reason: enabled ? 'Captain enabled capability' : 'Captain disabled capability', | KILLED | 6.4-4, 6.4-13 |
| C12 | profile/CapabilityPanel.tsx | else host.finish(draft, text, 'cap-draft', !openerKeys(after).has(draft.rowKey)); | KILLED | 6.4-4, 6.4-17 |
| P15 | crew/accessDraft.ts | enabled ? 'read' : 'none' -> 'read' | KILLED | 6.4-7, 6.4-17 |
**The rows the review rounds added or re-derived** (sections 27 and 28 item 2): C12 (M1 round 1) and C13 (the failed re-read path; the M1 round-2 repair); K2 (the Skill records' selected-member check; the M2 round-1 repair): the Architect's M3a decision counts the table as "80 plus C12, C13, K2" (83), and the sources do not say in which round C13 and K2 entered the table, so this record states only that they were in it by then; the contract's own 80 rows already include the rows its rounds changed (the round-3 report names H11 (6.3-7), H12 (6.6-6), T4, T5, T6, E3 and E6 as changed kill relationships, T6 the one new row). M3a round 2: M4 and M5 re-derived, and M6, M7, M8, M9, M10, L5, R6, R7 and V1 added (92). M3b round 1: W1, W2, N1 and D1 added, with V1 already counted (96). M5: P9 and P10 re-derived and P15 added (97). **The browser rows are clean kills:** B1 (L1's edit) fails E1 at all three widths ("the second Escape closes Personnel"), B2 (Q1's) fails E1 at `w390` ("at 390 Personnel starts under the band, from top 40"), B3 (E4's) fails E3 at all three ("focus stays on the slider"), B4 (M2's) fails E2 at all three ("every band item is in view and reachable by elementFromPoint") and B5 (M5's) fails E2 at `w390` ("Refresh is in view"); the M4b round-1 reviewer's by-reading predictions named the same assertions. The first version of the browser analyser compared `E1` with the title `E1 Personnel` and labelled the five kills "elsewhere"; it was fixed by taking the title's first token, and the table above is the corrected analysis.

**Rule 4 (compare each mutated file and its tests against the final tree), as done.** At M4b (the notes): the 38 files that the rows mutate or run, per part at that part's ref, equal the M4b tree's blobs, except `ProfileHealth.ad1312s4.test.tsx`, which did not exist at M3b (part C's command named it as a filter); no part A to D row names a 6.12 case (the six are E1 to E6, run at M4a, whose blob `c79f7b517` equals the final's). **M5 then changed `crew/accessDraft.ts` and two test files, so the rerun set (part G) is:** every row whose mutated file is `crew/accessDraft.ts` (P1 to P14: the file's blob differs at M3a, as the second table below says), every row whose killer case M5 edited (C4, C10, C11 and C12 on the capability panel, whose killers include 6.4-4, 6.4-5, 6.4-7, 6.4-8 and 6.4-13) and the new P15. The browser rows B1 to B5 stand: no e2e or targeted file changed (`ui/e2e` has no `capabilities/set` and none of the M5 strings: the Architect's check). P9 and P10 were re-derived for the new `confirmTool` (item 3).

The files the campaign edited, with the git blob and the SHA-256 of the blob's bytes at `f6e0256a2`, and the rows that edit each (the facts file's section E; "same blob at the ref of every run that edits it" is checked at the ref of each part whose rows edit that file, and a file is not compared at a ref where none of its rows ran):

| File | Blob | SHA-256 | Same blob at the ref of every run that edits it | Vitest rows | Browser rows |
|---|---|---|---|---|---|
| `BehavioralMetricsPanel.tsx` | `0ddaf89e7ec7` | `15afdc26955db597` | yes | M1, M5, M6, M7 | B5 |
| `bridge/ShipsLockerPanel.tsx` | `750f1b349fd3` | `362a1c2d66b676ad` | yes | M2, M3, M4, M8, M9, M10 | B4 |
| `crew/AccessDraftStrip.tsx` | `efa07f468862` | `6646be793c32cbce` | yes | H1, H2, H3, H4, H5, H6, H7, H8, H9, H10, H11, H12 | - |
| `crew/TrustReading.ts` | `a5aed2d0beb5` | `241dc3ad57b402d5` | yes | R4 | - |
| `crew/accessDraft.ts` | `c2e68988cc62` | `7c32f60a5449fdad` | differs at 4ddcf39fe (every row on it was rerun in part G at the final blob) | P1, P2, P3, P4, P5, P6, P7, P8, P9, P10, P11, P12, P13, P14, P15 | - |
| `personnel/CrewPersonnelConsole.tsx` | `ccc5d64baa61` | `dffb76b181855fce` | yes | L1, L2, L3, L4, L5 | B1 |
| `personnel/RolePicker.tsx` | `268e3a789221` | `9ab986d338989b0a` | yes | W1 | - |
| `personnel/ServiceRecord.tsx` | `e1f378c2d2b0` | `abf81d39ac553016` | yes | R1, R2, R3, R5, R6, R7 | - |
| `personnel/SkillCoverage.tsx` | `b1718f04e37d` | `f2c784272205c118` | yes | D1, V1 | - |
| `personnel/SkillManagement.tsx` | `450d873df931` | `ec4a50c52ff48bc3` | yes | K1, K2 | - |
| `personnel/StandingOrders.tsx` | `2e77a7e22e30` | `1ee8557ae86c8a91` | yes | N1 | - |
| `personnel/ToolCertifications.tsx` | `dd4511193f3b` | `4d53d6713352b47f` | yes | T1, T2, T3, T4, T5, T6, W2 | - |
| `personnel/personnelRect.ts` | `de009abce995` | `ad6b0d3043de908f` | yes | Q1, Q2, Q3, Q4 | B2 |
| `profile/CapabilityPanel.tsx` | `e66f7debd870` | `a3002dea23c5335b` | yes | C1, C2, C3, C4, C5, C6, C7, C8, C9, C10, C11, C12, C13 | - |
| `profile/ProfileHealthTab.tsx` | `2ce7bcd8aea0` | `0f73c2621eaf8ed5` | yes | E1, E2, E3, E4, E5, E6 | B3 |
| `ui/ConfirmStrip.tsx` | `9a214248ed77` | `9bbfab06a90bf16b` | yes | S1, S2, S3, S4, S5, S6 | - |
| `ui/__tests__/convertedAreas.guard.test.ts` | `a7507cfe5b67` | `0fec63cf638875b4` | yes | G1 | - |
8. **The run series.** **The capped runs** (the facts file's section F; the time column is the host's local clock, UTC-7; each row is a capped-run log, started by the capped runner). The first seven rows, 2026-12-13 16:00 to 16:05, are the measurement's browser runs that the header's "Inputs" row cites (30 of 30 tests); the table also shows the first `w768` run with 1 failed and its rerun with 10 passed, and no source in this record explains that failure, so none is stated. Then the focused checks of the frozen candidates: `ad1312s4-orch-tsc`, `-m0` and `-m0b` (M0: 13 files and 138 tests, twice), `m3a2-*` and `m3a3-*` (M3a: the candidates of rounds 2 and 3), `m3b2-*` (M3b), `m4a2-*` (M4a); `s4tsc` and `s4vt` (2026-12-13 22:43 and 22:44: a `tsc` and 58 tests in 5 files, passed) precede M1's round-1 candidate, and no source names their milestone, so they are listed and not attributed. The table has no summary line for its `tsc -b` rows (each exit 0 is in a commit body: section 27), for the rows labelled `-list`, for `s4-w1440-r1` (rerun as `s4-w1440-r2`), for `s4-m4b-nb-s1b` (the Builder's neighbouring-spec queue stopped there: its report) or for the first `m4a2-new`, `m4a2-set` and `s4base-1369` rows (each is followed, minutes later, by a row of the same label with a result), and the notes record no result for those, so none is stated. **The `m4a2-set` row's 4 failures, explained.** The row of 2026-12-14 08:04:08 reads "4 failed | 1149 passed (1153)" in "1 failed | 88 passed (89)" files, and M4a's commit body records the orchestrator's check as "89 files and 1,153 tests" on the frozen tree "in the build tree with the Python bridge fixtures" (it lists no failure). They are the same 89 files and 1,153 tests, run in an export that holds `ui` and `prompts` only: the log's own `RUN` line names `D:/ProbOS-worktrees/speech-hxi-rv54/ui`, its one failing file is `src/components/profile/__tests__/ConsultedEvidence.test.tsx` (19 tests, 4 failed: the four "production HTTP crossing" cases), and its error is "Missing prerequisite: the parent-owned fixture does not exist yet at D:\ProbOS-worktrees\speech-hxi-rv54\tests\fixtures\consulted_evidence_bridge.py", the repository's Python bridge fixture that `ui/src/__tests__/helpers/consultedEvidenceBridge.ts` starts (`git ls-tree HEAD tests/fixtures/consulted_evidence_bridge.py` lists it in the repository; `git diff --name-only e85f6a4b0 f6e0256a2` over that fixture, the test and the helper lists none, so S4 changed none of the three). The log is `%LOCALAPPDATA%\Temp\hxi-capped\m4a2-set-20261214-080408.out.txt` (and its `.err.txt`).

   **The Playwright lab.** The build worktree's `ui/node_modules` is a junction into another work tree's install, so Vite serves its client env module under `/@fs/` at the real path, which the in-root-only `assetPaths` of S3's isolation denies: the S4 spec, a copy of it, failed its first nine runs there on that denied read (the fifth difference of item 5 is the S4 spec's one computed entry). The four neighbouring specs (`ad1312s1a-crew`, `ad1312s1b-records`, `ad1202-bridge-shell`, `ad1312s3-settings`) share the same in-root-only `assetPaths`; `ad1312s1a-crew` was run in the build worktree and failed 8 of 8 on that denied read, and the other three were not run there. The specs without an `assetPaths` allowlist (16 of 34, by `git grep -L assetPaths f6e0256a2 -- ':(glob)ui/e2e/*.spec.ts'`) were not examined for this. The neighbouring specs therefore ran in the lab `D:\ProbOS-worktrees\speech-hxi-lab1312s3`, which has a real `node_modules`, one config at a time, each run a fresh process of the capped runner. **On the M4b round-1 tree** (the facts file's rows of 2026-12-14 08:25 to 08:30): `ad1312s4-administration` 9 passed (33.0 s); `ad1312s1b-records` 8 (32.9 s); `ad1202-bridge-shell` 40; `ad1312s3-settings` 15 (38.4 s); **`ad1312s1a-crew` 6 passed and 2 failed** (47.6 s; `:391`, `[aria-pressed]` not found in `personnel-record-pane`) -> **pin P8**. **The wider series** (ten unchanged configs, each once, on the round-1 tree, 08:38 to 09:01): `conversation-viewport` (config `issue1369`) 70 passed and 1 failed; `ad1308s2` 24; `ad1308s2b` 24; `ad1308s2c` 14 passed and 6 skipped; `ad1308s3a` 32; `ad1308s3b` 19 passed and 11 skipped; `ad1308s3c` 26 passed and 2 skipped; `ad1308s3d` 24; `ad1308s3e` 20; `ad1312s2` 8 (the skips are the specs' own `test.skip` calls). **On the final M4b bytes** (09:02 and 09:03): `ad1312s4-administration` 9 passed (29.7 s) and `ad1312s1a-crew` **8 passed** (25.4 s) with P8. **The baseline run proves the one failure is not S4's:** `conversation-viewport.spec.ts:72` fails at `:387` (its pinned list of denied reads lacks `GET /api/hearing/state` and `GET /api/lessons/status`, reads made by app-wide stores of other slices). `tools\run_baseline_1369_lab.ps1` (log `baseline-1369-lab.log`) swapped the lab's `ui\src` (887 files) and `ui\e2e` (46 files) for `e85f6a4b0`'s, proved by SHA-1 that the lab held exactly that tree, ran that one test (**1 failed, the same two extra reads**) and restored the candidate trees (903 and 47 files, identical by hash); the spec is byte-equal at the base and at the candidate. It fails identically on the pre-S4 tree: F214. **On the M5 tree** (the lab synced to it and proved by SHA-1: 903 `src` and 47 `e2e` files identical; the same script and so the same labels as the M4b series, which is why the facts file lists `s4m4b-lab-s4`, `-s1a`, `-s1b`, `-1202` and `-s3` in three groups (host local time): (a) the five-run series on the M4b round-1 tree, 08:25 to 08:30 (`s1a` there: 6 passed and 2 failed, the finding pin P8 repaired); (b) the S4 spec and `s1a` again on the final M4b bytes, 09:02 to 09:03 (9 passed and 8 passed, with P8); (c) the five-run series on the committed M5 bytes, 11:09 to 11:12, directly after the baseline run: these are the M5 runs): `ad1312s4-administration` 9 passed (30.9 s), `ad1312s1a-crew` 8 (18.2 s), `ad1312s1b-records` 8 (19.1 s), `ad1202-bridge-shell` 40 and `ad1312s3-settings` 15 (35.8 s). The wider series was not rerun at M5 (M5 changes no component and no layout, only draft wording and `confirmTool`'s predicate; its M4b result and F214 stand). `tsc -b` does not check `ui/e2e/` (`tsconfig.json` includes only `src`), so the spec is checked by running it. **The broad gate** is recorded in the PR.

   **The runs of the last milestone and of the whole tree** (each with its tree and place; all on the `ui/` tree of M5 `f6e0256a2`, which equals the merge `bfad2d099`'s: `git rev-parse HEAD:ui f6e0256a2:ui` prints one id twice). (1) **The browser series on the committed M5 bytes, in the lab** `D:\ProbOS-worktrees\speech-hxi-lab1312s3`: the S4 spec 9 passed, `ad1312s1a` 8, `ad1312s1b` 8, `ad1202` 40 and `ad1312s3` 15, the five `s4m4b-lab-*` rows of the facts file's section F dated 2026-12-14 11:09 to 11:12 local (group (c) above). (2) **M5's consolidated check, in an export of `refs/review/ad1312s4-m5c`** (`ui` and `prompts` only; Node 22, the capped runner; M5's commit body): `tsc -b` exit 0 once the one fixture `tests/fixtures/intent_parity_vectors.json`, which `ui/src/__tests__/voiceModulation.test.ts:245` imports from outside `ui/`, was added; Vitest over `src/components/crew`, `src/components/profile`, `src/components/personnel` and the `convertedAreas` guard: 100 files and 1,179 tests, 1,175 passed, the 4 failures being the same ConsultedEvidence cases as above (which pass 19 of 19 in the build work tree); the `ad1312s4` name filter: 11 files and 76 tests, all passed. (3) **The whole UI suite, in the build work tree** `D:\ProbOS-worktrees\speech-hxi-s4\ui` (`npx vitest run --maxWorkers=2 --cache=false`; the orchestrator, started 11:22:38): 531 files passed, 6,229 tests passed and 1 skipped (6,230), exit 0, 484.44 s; log `%LOCALAPPDATA%\Temp\hxi-capped\orch-s4-whole-ui-20261214-112229.out.txt`. (4) **`npm run build`** (`tsc -b && vite build`, the build work tree): exit 0 in 52.7 s (Vite's own line reads "built in 33.74s"); log `%LOCALAPPDATA%\Temp\hxi-capped\orch-s4-build-20261214-113206.out.txt`. The exit codes are the orchestrator's record: the two logs hold the output and no exit line. The broad gate has not run: it is recorded in the PR and nothing more is stated here.

| Label | Started | Summary |
|---|---|---|
| s4-list2 | 2026-12-13 16:00:05 | (no summary line) |
| s4-w390-r1 | 2026-12-13 16:00:16 | 10 passed (33.1s) |
| s4-w768-r1 | 2026-12-13 16:01:00 | 9 passed (30.7s); 1 failed |
| s4-w768-r2 | 2026-12-13 16:02:20 | 10 passed (32.7s) |
| s4-w1440-r1 | 2026-12-13 16:03:01 | (no summary line) |
| s4-w1440-r2 | 2026-12-13 16:05:03 | 10 passed (32.5s) |
| s4-w390-r2 | 2026-12-13 16:05:49 | 10 passed (33.5s) |
| ad1312s4-orch-tsc | 2026-12-13 21:20:22 | (no summary line) |
| ad1312s4-orch-m0 | 2026-12-13 21:20:51 | Tests  138 passed (138); Test Files  13 passed (13) |
| ad1312s4-orch-m0b | 2026-12-13 21:23:48 | Tests  138 passed (138); Test Files  13 passed (13) |
| s4tsc | 2026-12-13 22:43:43 | (no summary line) |
| s4vt | 2026-12-13 22:44:11 | Tests  58 passed (58); Test Files  5 passed (5) |
| m3a2-tsc | 2026-12-14 02:53:29 | (no summary line) |
| m3a2-set1 | 2026-12-14 02:53:49 | Tests  96 passed (96); Test Files  10 passed (10) |
| m3a2-set2 | 2026-12-14 02:54:03 | Tests  440 passed (440); Test Files  48 passed (48) |
| m3a3-tsc | 2026-12-14 03:27:03 | (no summary line) |
| m3a3-set1 | 2026-12-14 03:27:24 | Tests  96 passed (96); Test Files  10 passed (10) |
| m3a3-set2 | 2026-12-14 03:27:36 | Tests  54 passed (54); Test Files  8 passed (8) |
| m3b2-tsc | 2026-12-14 04:54:24 | (no summary line) |
| m3b2-setA | 2026-12-14 04:54:52 | Tests  39 passed (39); Test Files  6 passed (6) |
| m3b2-setB | 2026-12-14 04:55:01 | Tests  1088 passed (1088); Test Files  91 passed (91) |
| m4a2-tsc | 2026-12-14 08:02:02 | (no summary line) |
| m4a2-new | 2026-12-14 08:02:03 | (no summary line) |
| m4a2-set | 2026-12-14 08:02:04 | (no summary line) |
| s4-m4b-list | 2026-12-14 08:02:49 | (no summary line) |
| s4-m4b-run1 | 2026-12-14 08:02:53 | 9 failed |
| m4a2-tsc | 2026-12-14 08:03:39 | (no summary line) |
| m4a2-new | 2026-12-14 08:04:02 | Tests  7 passed (7); Test Files  1 passed (1) |
| m4a2-set | 2026-12-14 08:04:08 | Tests  4 failed \| 1149 passed (1153); Test Files  1 failed \| 88 passed (89) |
| s4-m4b-nb-s1a | 2026-12-14 08:10:10 | 8 failed |
| s4-m4b-nb-s1b | 2026-12-14 08:16:34 | (no summary line) |
| s4-m4b-runA | 2026-12-14 08:19:24 | 9 passed (34.9s) |
| s4-m4b-runB | 2026-12-14 08:20:02 | 9 passed (37.7s) |
| s4-m4b-tsc | 2026-12-14 08:20:43 | (no summary line) |
| s4m4b-lab-s4 | 2026-12-14 08:25:11 | 9 passed (33.0s) |
| s4m4b-lab-s1a | 2026-12-14 08:25:49 | 6 passed (47.6s); 2 failed |
| s4m4b-lab-s1b | 2026-12-14 08:26:41 | 8 passed (32.9s) |
| s4m4b-lab-1202 | 2026-12-14 08:28:36 | 40 passed |
| s4m4b-lab-s3 | 2026-12-14 08:30:12 | 15 passed (38.4s) |
| s4wide-issue1369 | 2026-12-14 08:38:01 | 70 passed; 1 failed |
| s4wide-ad1308s2 | 2026-12-14 08:46:44 | 24 passed (55.6s) |
| s4wide-ad1308s2b | 2026-12-14 08:51:35 | 24 passed (59.2s) |
| s4wide-ad1308s2c | 2026-12-14 08:52:38 | 14 passed |
| m4b-r1-list | 2026-12-14 08:52:58 | (no summary line) |
| m4b-r1-run1 | 2026-12-14 08:53:04 | 9 passed (33.0s) |
| m4b-r1-run2 | 2026-12-14 08:53:43 | 9 passed (31.6s) |
| s4wide-ad1308s3a | 2026-12-14 08:55:07 | 32 passed |
| s4wide-ad1308s3b | 2026-12-14 08:56:13 | 19 passed (37.0s) |
| s4wide-ad1308s3c | 2026-12-14 08:56:55 | 26 passed |
| s4wide-ad1308s3d | 2026-12-14 08:58:39 | 24 passed (53.8s) |
| m4b-r1b-list | 2026-12-14 08:59:06 | (no summary line) |
| m4b-r1b-run | 2026-12-14 08:59:12 | 9 passed (31.5s) |
| s4wide-ad1308s3e | 2026-12-14 08:59:36 | 20 passed |
| s4wide-ad1312s2 | 2026-12-14 09:01:15 | 8 passed (26.0s) |
| s4m4b-lab-s4 | 2026-12-14 09:02:18 | 9 passed (29.7s) |
| s4m4b-lab-s1a | 2026-12-14 09:02:53 | 8 passed (25.4s) |
| s4base-1369 | 2026-12-14 09:05:54 | (no summary line) |
| s4base-1369 | 2026-12-14 09:06:19 | 1 failed |
| s4m4b-lab-s4 | 2026-12-14 11:09:10 | 9 passed (30.9s) |
| s4m4b-lab-s1a | 2026-12-14 11:09:51 | 8 passed (18.2s) |
| s4m4b-lab-s1b | 2026-12-14 11:10:13 | 8 passed (19.1s) |
| s4m4b-lab-1202 | 2026-12-14 11:10:35 | 40 passed |
| s4m4b-lab-s3 | 2026-12-14 11:11:54 | 15 passed (35.8s) |
9. **The follow-ups F211 to F224** (to be filed on #2034 after the merge, as one comment with a duplicate search first; none is filed yet; section 22 carries each row's evidence, and F220 and F201 are resolved). One line each, with severity, reach and where found: **F211** a Skill coverage row with no holders is a tab stop that does nothing (Low; pre-existing; M3b round 1). **F212** the shared fields' 24 px floor replaces a larger caller `minWidth` (Low; ordinary reach; M3b round 1). **F213** the docked stacking check accepts an unshown roster (Medium; injected-only; M4b round 1, F2). **F214** `conversation-viewport.spec.ts:72` fails at `:387` on the pre-S4 tree too (Low; pre-existing, ordinary; the wider series and the baseline run). **F215** case 6.4-14 does not prove focus-before-unmount (Low; injected-only; M1 round 1, F3). **F216** a served mesh row's line-through is not announced (Low; the Architect's deferral at M1 round 1, finding 2). **F217** three observations on Personnel's header cursor, resize start and Escape from inner controls (Low; unverified; the orchestrator's notes at M3a). **F218** an open question: enumerate the Retry hosts outside S4's overlays and decide which still need a persistent focus target (Medium; not a measured defect; M3a round 2). **F219** a proposed repo-wide guard against case-colliding file names (Low; M0). **F220** resolved in M5 before the commit: W3 and W4 end at "effective skill set" (nothing to file; the Architect's second M5 decision). **F221** the Tool Certifications list does not re-read after a capability switch revokes its rows (Low; the first M5 decision). **F222** since #2150 slice 3 reached main (#2156) the Service Record's two S1b strings misdescribe its cognitive block (Medium; a misdescription on main since #2156, independent of this pull request; the second M5 decision; a notice naming the two strings is posted on #2150, `issuecomment-7707788046`, and the orchestrator files a BF after this slice merges, built on top of it because it edits `ServiceRecord.tsx`). **F223** four expected strings in the capability-panel draft test and two in the pure-module test are derived from production code (the former `EXPLICIT_ONLY` expectation became a local literal in M5) (Low; ordinary reach; M5 round 1, R1). **F224** `confirmTool`'s positional fallback key can read an unchanged unkeyed grant as fresh (Low; injected-only; M5 round 1, R2). **Three more are filed under their own names in the same comment:** **R3-6** (the failed-reload explanation omits 403, 404 and 410) and **R3-7** (row 87's classification of a match at the closing quote of `case 'cooldown'`), the contract's round-three size findings (not repaired: `review-1312s4-contract-r3.report.md`), and **X8** (a failed Tool Certifications selection read reads as an empty list; pre-existing; section 24). BF-1064 (#2153), the card's pending decision buttons, is already filed (M2 round 2) and is not in this list.

10. **The sites of the decisions the Captain can overrule** (section 21 asks for them), at `HEAD` (`f6e0256a2`). Each command was run from the worktree root and is printed so it can be run again (`-c` prints the count of matching lines per file, where section 21's `-n` prints the lines; the pattern is section 21's). A count is lines, not occurrences, and these are matching source lines classified by file, not an edit count: a match can be an import or a declaration, and the case and row lists are section 21's. The documents' sites (sections of this contract, `PROGRESS.md`, `DECISIONS.md`) are not under `ui/` and are not counted here.
   - **Pending requests in the Service Record (S4-D6).** `git grep -c -E "PendingCapabilityRequests|sr-section-requests|sr-requests-note|Pending Capability Requests|Pending capability requests|No pending capability requests for this crew member" HEAD -- ui/`: **22 lines in 2 files**: `ui/src/components/personnel/ServiceRecord.tsx` 7 (the production sites) and `ui/src/components/personnel/__tests__/ServiceRecord.access.ad1312s4.test.tsx` 15. It agrees with section 21's list: the code is in `ServiceRecord.tsx`, the tests are in the file of 6.5 (the pattern does not classify its 15 lines by case), and the browser spec has no match (E1's fixture request for Ezri stays).
   - **Drafts at all (S4-D1, S4-D3 to S4-D5).** `git grep -c -E "useAccessDraft|AccessDraftStrip|cap-draft|sr-vision-draft|tool-cert-draft|cooldown-draft" HEAD -- ui/`: **175 lines in 18 files**: production 34 in 5 files (`crew/AccessDraftStrip.tsx` 4, `personnel/ServiceRecord.tsx` 7, `personnel/ToolCertifications.tsx` 8, `profile/CapabilityPanel.tsx` 7, `profile/ProfileHealthTab.tsx` 8); S4's new test files 112 in 6 (`crew/__tests__/useAccessDraft.ad1312s4.test.tsx` 6, `personnel/__tests__/PersonnelLifecycle.ad1312s4.test.tsx` 14, `ServiceRecord.access.ad1312s4.test.tsx` 13, `ToolCertifications.draft.ad1312s4.test.tsx` 19, `profile/__tests__/CapabilityPanel.draft.ad1312s4.test.tsx` 39, `ProfileHealth.ad1312s4.test.tsx` 21); the pinned existing tests 18 in 5 (`ServiceRecord.vision.test.tsx` 3, `ToolCertifications.test.tsx` 7, `ServiceRecord.truth.ad1312s1b.test.tsx` 1, `CapabilityPanel.inspect.ad1312s1a.test.tsx` 1, `CapabilityPanel.test.tsx` 6: P2 to P6); the guard 7 (`ui/__tests__/convertedAreas.guard.test.ts`); the browser spec 4 (`ui/e2e/ad1312s4-administration.spec.ts`). It differs from section 21's list in two places: the **pin P8's site is not found** (its pattern has no `data-access-opener`): it is `ui/e2e/ad1312s1a-crew.spec.ts:392` (item 2); and the pattern also finds the lifecycle file `PersonnelLifecycle.ad1312s4.test.tsx` (14 lines, the cases that draft inside Personnel), which section 21's "inverse of P2 to P6 and P8" does not name.
   - **Trust on the Profile tab (S4-D7).** `git grep -c -E "trustText|TRUST_CAPTION|profile-trust|sr-trust-caption|Trust score \(reported\)" HEAD -- ui/`: **19 lines in 6 files**: production `crew/TrustReading.ts` 2, `personnel/ServiceRecord.tsx` 3 and `profile/ProfileInfoTab.tsx` 4; tests `personnel/__tests__/ServiceRecord.access.ad1312s4.test.tsx` 4 (6.5-7), `profile/__tests__/ProfileHealth.ad1312s4.test.tsx` 4 (6.12-1 and 6.12-2) and `personnel/__tests__/ServiceRecord.truth.ad1312s1b.test.tsx` 2 (P5's `:181`). Section 21 lists cases, row R4 and P5's `:181`, which the pattern finds; it names no production file, and the production sites are the three above.
   - **Personnel's box below 768 px (S4-D11).** `git grep -c -E "personnelRect|PERSONNEL_FULL_BELOW|PERSONNEL_PANES_STACK_BELOW|rosterCap" HEAD -- ui/`: **28 lines in 3 files**: `personnel/personnelRect.ts` 6, `personnel/CrewPersonnelConsole.tsx` 3 and `personnel/__tests__/personnelRect.ad1312s4.test.ts` 19 (6.8). It differs from section 21's list in what it cannot find: cases 6.9-5 and 6.9-7 (no line of `PersonnelLifecycle.ad1312s4.test.tsx` matches) and E1's box assertions (no line of the browser spec matches) do not contain these identifiers, so overruling the decision still touches them, by section 21's list.
   - **The Textarea primitive (S4-D13).** `git grep -c -E "ui/Textarea|<Textarea" HEAD -- ui/`: **5 lines in 3 files**: `personnel/SkillLibrary.tsx` 2 and `personnel/StandingOrders.tsx` 2 (the two textareas section 21 names) and `ui/__tests__/formPrimitives.ad1312s3.test.tsx` 1 (case 6.11-1). `ui/Textarea.tsx` itself and the guard (which names `Textarea` in its shared-import pattern, without a `ui/` prefix) do not match the pattern; the guard pin section 21 says must change is `convertedAreas.guard.test.ts`.
