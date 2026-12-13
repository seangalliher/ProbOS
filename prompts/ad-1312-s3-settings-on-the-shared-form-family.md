# AD-1312 slice 3: Settings on the shared form family

**One line.** Settings stops covering the navigation band and fits 390, 768 and 1440 px windows. Its fields, its section list, its top bar and the Bridge's six named fields move onto shared `Input`, `Select`, `Range`, `Toggle` and `Button` controls with a 24 px floor. Close or Escape with unsaved edits asks first, and opening another place keeps the edits. A failed config read shows its own status with Retry instead of "Loading…" forever. `openSettings(sectionId?)` lets the crew room's "Settings → Code Execution" hint open that section. A "Reset window layout" control clears the two presentation preferences.

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5, through the bridge), 2026-12-13
**Revised by:** `claude-architect` (Claude Code, Opus 5.5, through the bridge), 2026-12-13, after contract review round 1 (gpt-6.1-sol, NOT READY on 15 findings: see the review record the orchestrator adds in section 27 after the build), and after round 2 (7 findings)

| | |
|---|---|
| Issue | #1366 (AD-1312), program #1360. The PR says `Refs #1366.` and `Refs #1142` (F36, P-D6) and closes nothing: S3 is the fourth of five cuts (S1a #2126, S1b #2132 and S2 #2140 are merged). |
| Plan | `prompts/ad-1312-plan-contextual-crew-knowledge-and-administration.md` (section 1 S3 row at `:24`, P-D6 at `:42`, section 4.3 at `:103-105`, section 8 at `:120`, the disposition at `:150`). Section 26 of this file lists every plan claim that no longer holds. |
| Status | **Built (2026-12-13).** M0 to M4c are done and reviewed, the campaign pins are in (14 cases) and reviewed, the browser spec and the mutation campaign (the 94 Vitest rows of parts A to C and the 7 browser rows) are done, section 14 carries the manifest, section 27 records the commits and the review rounds, and section 28 records where the build departed from this contract, the campaign of record, the run series and the follow-ups F191 to F200. |
| Base | `36026cb1475e4f929c2b954d9d4a46ebd7d49452` (`origin/main` after S2 merged as #2140). Branch `feat/ad-1312-s3-20261213`. |
| Verified against | That commit, 2026-12-13, with Read, Grep, Glob, `git`, `gh`, and web search for prior art (section 25). No test, build, install or script was run. |
| Numbering | No new AD and no BF: the slice is AD-1312's. New follow-ups start at **F191**. This slice proposes F191 to F197 (section 22). F179 to F190 are S2's (#2034 comment 7669141362). A search of #2034 and #1366 on 2026-12-13, re-run after review round 1, found no F191 to F209 (section 25, rows 40, 41 and 70). No backend request is made: R4 is used only if merged, and it is not (row 37). |
| Estimated tests | **74 named Vitest cases** (71 in 7 new files, 3 appended to existing files) and **80 runtime Vitest tests**: the guard's `it.each` (`convertedAreas.guard.test.ts:154-156`) adds one test per scanned file that is not control-free, 2 at M1 (Knowledge) and 4 at M3b (Settings) (section 6). Six pin changes (P1 to P6, section 5.5). **1 new isolated Playwright spec**: 5 tests in 3 projects (15 runs) on a new config pair on port **5221**, with one new fixture file. |
| Scope | `ui/` only. Production files: new `components/ui/Input.tsx`, `Select.tsx`, `Range.tsx`, `components/settings/settingsLayout.ts` and `SettingsConfirmStrip.tsx`. Changed: `components/settings/SettingsPanel.tsx`, `SettingsMain.tsx`, `SettingsSidebar.tsx`, `SettingsTopBar.tsx`, `sections/PerceptionLivePanel.tsx` (one select); `store/useSettingsStore.ts`; `navigation/host.ts` (the draft exemption and the unused `settingsDraft` member and projection removed); `layout/presentationState.ts`; `store/useStore.ts` (one listener); `components/profile/AgentProfilePanel.tsx` (one listener) and `WorkspaceFolder.tsx`; `components/bridge/BridgeSystem.tsx`, `BridgeCommunications.tsx` and `BridgeEnvironment.tsx` (the six fields); `components/knowledge/FilterRail.tsx` and `KnowledgeSearchBox.tsx` (one input each). No backend change, dependency, CSS file, HTTP route or new storage key. |

---

## 0. The slice (quotable)

> AD-1312 slice 3: Settings on the shared form family.
>
> **Settings sits below the navigation band.** The band and the Bridge launcher stay visible and can be pressed while Settings is open. With the Bridge open beside it (a window of 800 px or more), Settings ends at the Bridge's edge. In a window narrower than 768 px the section list sits above the fields. Below 1024 px each field's label sits above its control. No field runs off the window at 390, 768 or 1440 px. Every Settings control outside the three custom panels (Perception's live panel, Proactive and Connectors) is at least 24 by 24 px; those panels keep their own controls, and Proactive's checkbox stays 13 by 13 px (F191).
>
> **Edits are not lost by accident.** Close or Escape with unsaved edits asks "Discard N unsaved changes?" and offers **Keep editing** or **Discard and close**. Opening another place from the band closes Settings and keeps the edits, which are still there when Settings reopens; closing Settings also closes the YAML view. Escape closes the YAML view first. Focus is never left on the page: it goes to Keep editing, back to Close, back to the button that opened the YAML view, back to the band, or, after DISCARD or a save that clears the edits, to the Settings region.
>
> **A config read that fails says so.** "Settings: Unavailable. Retry the request." (or Access denied, or Request failed) replaces the endless "Loading…". Retry keeps focus. A snapshot that fails the checks of section 4.2 is a failed read, never a crash.
>
> **Links into Settings.** `openSettings('execution')` opens Code Execution. The crew room's Work tab uses it: "Code execution is disabled. Enable it in **Settings → Code Execution**." is now a button.
>
> **Reset window layout.** One control at the foot of the section list resets the crew room's size and the Bridge pin, after a confirmation. Chat history, drafts and every other setting are left alone.

---

## 1. Problem (anchors read at `36026cb14`)

1. **Settings covers the band.** `SettingsPanel.tsx:23-25` is `position: 'fixed'`, `inset: 0`, `zIndex: 30`. The band is `position: fixed` at 12,12 with `z.launcher` 25 (`ShipNav.tsx:153-155`, `tokens.ts:30`), and `TOP_BAND_BOTTOM` is 40 (`shell/topBand.ts:3`). The measurement (section 25, row M) found **0 of 2** band items reachable by pointer at 390 and 768 px, and **0 of 5** at 1440 px.
2. **Settings does not fit narrow windows.** The sidebar is fixed at 280 px (`SettingsSidebar.tsx:43-44`). Each row has a 240 px label cell (`SettingsMain.tsx:199`), a text input of 320 px (`:181`) and a number input of 180 px (`:156`). The enum group does not wrap (`:100`). Measured: **89 of 89** fields overflow the viewport at 390 px and **29 of 89** at 768 px. **80 of 80** interactive controls are under 24 px tall at every width (row M).
3. **Settings has no lifecycle.** A Grep of `components/settings` for `useOverlayLifecycle|Escape|onKeyDown|closedSurfaceProps|role="dialog"` finds 0 matches (row 9). Measured: Escape does nothing, and focus after opening is `body` at 390 and 768 px. The YAML modal's close button has no accessible name (`SettingsTopBar.tsx:226-237`) and no Escape.
4. **Close silently drops a draft.** `closeSettings` only sets `open: false` (`useSettingsStore.ts:194`). The next `openSettings` resets the draft (`:164-166`). Measured: after Close, reopening shows the default value and APPLY disabled.
5. **A surface opened from the band would open under Settings.** The host keeps a drafted Settings open (`host.ts:117`). Once the band is reachable (item 1), Knowledge, Crew or Conversations opened from it would sit under Settings: they mount earlier in `App.tsx:137-143`, and every panel is at z 25 to 30.
6. **A failed config read reads "Loading…" forever.** After a failure, `loading` is false and `snapshot` is null (`useSettingsStore.ts:139-141,172-174`). `SettingsMain.tsx:231` then prints "Loading…". The error text is set in `applyMessage`, but `SettingsStatusBar` returns null without a snapshot (`SettingsTopBar.tsx:153`).
7. **The snapshot and the 422 errors are used unchecked.** `openSettings` and `loadSnapshot` cast the body (`useSettingsStore.ts:143,176`). The store keeps `body.errors ?? []` without checking its members (`:283`). `SettingsMain.tsx:244` calls `err.loc.filter` on each error.
8. **The boot sends two GETs, and the second can lose a requested section.** `App.tsx:84` calls `loadSnapshot()`. In the same commit `App.tsx:93` applies `#view=settings`, which calls `openSettings()` (`deepLinkView.ts:84-85`). `openSettings` checks `loaded` but not `loading` (`useSettingsStore.ts:164,169`), so it sends a second GET. Each answer sets `selectedSectionId` to `sections[0]` (`:149,182`).
9. **The sidebar's section rows are not keyboard-operable.** They are `div`s with `onClick` (`SettingsSidebar.tsx:127-129`). Measured: they are not in the Tab order.
10. **F36 is open.** Six Bridge fields are on the guard's allowlist (`components/ui/__tests__/convertedAreas.guard.test.ts:31-38`) until `Input` and `Select` exist (`:28`). `Range` has no primitive. Its only S3 consumer is the Bridge volume (`BridgeEnvironment.tsx:127`).
11. **No caller can link to a section.** `openSettings: () => Promise<void>` (`useSettingsStore.ts:63`). `WorkspaceFolder.tsx:102` prints "Enable it in Settings → Code Execution." as plain text.
12. **No presentation reset.** `PRESENTATION_KEYS` is exported "so a future reset can clear all of them" (`layout/presentationState.ts:43-44`). A read copies a valid legacy value back into `.v1` (`:71-75`), so a reset that leaves the legacy key undoes itself.

---

## 2. Solution

- **Three thin primitives** in the style of `Button`: one native element, no wrapper, `data-hxi-focus`, the caller's style, then the floors. A name is required by type.
- **Settings' rect and layout are pure functions** of the window width, the window height and the Bridge flag (`settingsLayout.ts`). The panel reads the viewport with a resize listener, as Knowledge does (`KnowledgeBrowserPanel.tsx:67-70,103-108`).
- **The panel joins the one overlay lifecycle** (`useOverlayLifecycle`). Its close request goes through a local confirm strip when there is a draft. The YAML view is an inner layer with its own Escape and focus return.
- **The draft outlives the window** (S3-D9). The host's draft exemption, its now unused `HostView.settingsDraft` (S3-D17) and the reopen reset are removed.
- **One config read at a time, on the shared resource vocabulary.** A store field `configRead: ResourceState<ConfigSnapshot>` is classified by the shared `classifyResourceResponse` with a validator. The panel shows it with `ResourceStatus`.
- **`openSettings(sectionId?)`** holds a pending section until the snapshot is here.
- **`resetPresentation()`** removes each listed spec's key and legacy key, then tells listeners. The main store unpins the Bridge in memory, and the room returns to its default size.

Heavier designs rejected:

| Rejected | What it would add | Why S3 does not need it |
|---|---|---|
| A modal Settings dialog with a focus trap | `aria-modal`, a trap, an inert page | #1142 F6 owns modals. The band must stay operable (F30). |
| A shared `ui/ConfirmStrip` now | A library component | Both consumers (close and reset) are inside Settings. Promote it when S4's drafts are the third (rule of two across places). |
| `requestResource` with abort for the config read | An `AbortController` per read | An existing test pins `fetch('/api/config')` with one argument (`LiveToolProgress.test.tsx:175`, the only `toHaveBeenCalledWith('/api/config')` in `ui/src`, section 25 row 63). There is one identity, so a sequence number is enough to drop a late answer. |
| Persisting the draft (sessionStorage) | Survives a reload | It adds a storage key, which the slice rules forbid. F192. |
| A shared `useViewport` hook | One resize listener for four panels | It touches three files outside S3. The panel keeps a local copy of Knowledge's six lines. |
| List-then-detail navigation below 768 px | A sidebar that hides after a press | It breaks `ad1202-bridge-shell.spec.ts:488`, which presses every `settings-section-*` in turn at every width. |

---

## 3. Decisions (each "decided by the Architect"; nothing in S3 needs the Captain)

| # | Decision | Rejected alternative (one line) |
|---|---|---|
| S3-D1 | **Primitives.** `Input`, `Select` and `Range`, one file each in `components/ui/`. Each renders one native element with no wrapper and `data-hxi-focus=""`. The style order is `{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }`, where `FIELD_DEFAULTS = { maxWidth: '100%' }`. The cap is a default the caller may narrow. `border-box` and both floors (width and height, S3-D18) land last, as `Button.tsx:75-82` does. The name is required by type (`ControlName`: `aria-labelledby` or `aria-label`), so a `Field` spread, a `useField` spread and an `aria-label` all fit. `Input.type` is `'text' \| 'number' \| 'search'` (default `'text'`). `Range` writes `type="range"` after the caller's props and requires numeric `min`, `max` and `step`. `Toggle` (`Toggle.tsx:18-20`) is reused, not rebuilt. **Changed from the first answer:** that answer put `maxWidth: '100%'` last. That would override `BridgeEnvironment.tsx:137` (`maxWidth: 240`), so the cap is now a default. | One `Control` with a `kind` prop: three element contracts in one component. Primitives that own `Field`: this breaks rows whose label sits beside the control (`BridgeCommunications.tsx:58-60`). |
| S3-D2 | **bool fields are `Toggle`**: `role="switch"`, `aria-checked`, with the ON/OFF text kept. | Keep `aria-pressed` buttons: the APG treats an on/off setting as a switch (section 23). |
| S3-D3 | **enum fields stay a group of `Button`s** with `aria-pressed`, inside the `useField` group (`SettingsMain.tsx:100`), now wrapping (`flexWrap: 'wrap'`). | `Select`: it breaks `SettingsLabels.ad1202.test.tsx:177-192` and `ad1202-bridge-shell.spec.ts:502` ('INFO', 'DEBUG'). |
| S3-D4 | **Consumers migrated:** `FieldRow` (int, float and text on `Input`; bool on `Toggle`; enum options on `Button`); the sidebar search (`Input type="text"`, so its `textbox` role and its pin at `SettingsLabels.ad1202.test.tsx:216` hold); the section rows, top-bar buttons and "Open YAML editor" (`Button`); Close and the YAML close (`IconButton`); Perception's camera select (`Select`, `aria-label`); the six Bridge fields (allowlist emptied; `SHARED_CONTROL_IMPORT` widened to `Input\|Select\|Range`); Knowledge's two inputs (`FilterRail.tsx:156`, `KnowledgeSearchBox.tsx:48`). The guard also scans the five Settings files and the two Knowledge files (section 5.5, P5). **Left native:** Connectors (9 controls) and Proactive (1 checkbox) go to F191. Personnel's 15 go to S4, which rewrites those files (P-D7). `FullSystem.tsx:242` is outside S3. | The same without the Bridge: `Range` would have no consumer (#1142: "no unused library"), and F36 would not close. Personnel now: S4 rewrites those files. |
| S3-D5 | **Layout rule, from the measured numbers (section 25, row M).** `settingsLayout(panelWidth)`, where `panelWidth` is the window width minus the Bridge's 380 px when the Bridge is beside Settings. **Below 768 px: `stacked`.** The section list sits above the fields, full width, with its own scroll and a height cap of `max(160, round(0.4 × (innerHeight − 40)))`. Each field is one column: label block above control, text `Input` at `width: 100%` up to 320 px, number `Input` at 100% up to 180 px. Main padding is 16 px. **768 to 1023 px: `single`.** The 280 px section list sits beside the fields, and the fields are one column. **1024 px and up: `wide`.** Rows are as today (240 px label cell, 320 and 180 px inputs). In every layout enum groups wrap, the top bar wraps (`flexWrap: 'wrap'`, labels `nowrap`), and every control outside `settings-custom-section` (Perception's live panel, Proactive, Connectors: F191) is at least 24 × 24 px. **Why these thresholds.** At 768 px the 28 text rows need 240 + 16 + 320 = 576 px but the content box is 440 px, and the `system.log_level` enum is 331 px wide (row M). So 768 needs one column: the first answer's "if 768 does not overflow, move the row break down to 768" outcome did not happen. Two columns need about 587 px of content, which is reached from about 915 px. 1024 keeps a margin. At 390 px the main pane was 110 px wide (row M), so the list must stack. Stacked, the content width is 390 − 32 = 358 px, which holds a 320 px input and the wrapped enum. The top bar at 390 px did not clip (the page's `scrollWidth` was 390; its labels wrapped inside the buttons), so the wrap only guards the BF-300 camera padding (`SettingsTopBar.tsx:30`). | A section `Select` below 768 px: it removes the `settings-section-*` buttons. List-then-detail: section 2's table. |
| S3-D6 | **Rect, from the measured numbers (row M).** `settingsRect(innerWidth, bridgeOpen) = { top: TOP_BAND_BOTTOM (40), left: 0, right: bridgeOpen && innerWidth >= 800 ? 380 : 0, bottom: 0 }`, with `zIndex: z.overlay` (30) and no modal. The band occupies y 12 to about 36 at every width, and its items were covered at all three widths (row M), so the top must clear it at every width, not only at 390. The Bridge launcher (`BridgeLauncher.tsx:35-38`, top 12, right 12, z 25) is in the same strip and becomes reachable too. At 800 px and up the Bridge is outside the slot rule (`host.ts:113`), so Settings must end at its edge (`BridgePanel.tsx:400-408`: right 0, width 380, `z.bridge` 26). Otherwise BRIDGE would appear to do nothing. | Clear the band only (`top: 40` and `right: 0`): it hides an open Bridge under Settings. A bounded rect like `recordsRect`: Settings needs the whole width at 390 px. |
| S3-D7 | **Lifecycle.** `useOverlayLifecycle` on the panel root (`tabIndex={-1}`), with `fallbackFocus: () => navFocusTarget('settings')` and `onClose` set to the close request (S3-D8). This is Knowledge's pattern (`KnowledgeBrowserPanel.tsx:93-100,143-148`). **The YAML view is an inner layer.** On open it records the focused element and focuses its `IconButton` "Close YAML". Escape inside it calls `preventDefault` and closes it; the panel's handler ignores a prevented event (`overlay.ts:128`). `useFocusReturnOnClose` returns focus to the recorded opener (`overlay.ts:145-164`). Closing Settings closes the YAML view too (S3-D15). | A window-level Escape listener: S3a-D1 forbids it. |
| S3-D8 | **Close with a draft asks.** One local component, `settings/SettingsConfirmStrip.tsx`, is used twice (here and by S3-D12). It is a `role="group"` named by its message, with Cancel (focused on mount) and Confirm `Button`s. Escape inside it calls `preventDefault` and then Cancel. For close the message is "Discard N unsaved changes?" (N is `draftCount`; "change" when N is 1), Cancel is **Keep editing** and Confirm is **Discard and close**. Close (×) or Escape with `draftCount > 0` shows the strip; with no draft, Settings closes. Keep editing moves focus to Close **before** the strip unmounts. Discard and close calls `discardDraft()` and `closeSettings()`, and the lifecycle returns focus to the opener or the band. The strip is shown only while `confirming && draftCount > 0`, and a close by the host clears `confirming`. **Changed from the first answer:** the component is generic (two uses) and named `SettingsConfirmStrip`, not `SettingsCloseConfirm`. Under S3-D9 the band offers close-and-keep, so the strip has no third button. | `window.confirm`: it blocks, has no focus rule and cannot be tested in jsdom. Close never discards (no strip): F23's line is "Close with a draft asks" (plan `:105`). A third "Close and keep" button: one more control and case for what the band already does. |
| S3-D9 | **The draft outlives the window.** Delete the reset at `useSettingsStore.ts:164-166` and the exemption at `host.ts:117`. Opening another slot surface closes Settings like any other. The draft stays in the store, and reopening shows it: "unsynced (N drafts)", DISCARD and APPLY enabled, fields marked dirty. Only the Captain's own Close or Escape asks (S3-D8). This reverses a sub-rule of AD-1308 S2-D2 (`prompts/ad-1308-s2a-one-place-at-a-time.md:29,98,177`), which was an Architect decision (that section's heading, `:93`: "decided by the Architect"), so it is inside the envelope. `HostView.settingsDraft` (`host.ts:48,86`) is read by no rule after S3, so it is removed (S3-D17; git is the rollback record). **This is the decision most likely to be overruled.** What overruling costs is section 21. | Keep the exemption: surfaces opened from the band are hidden under Settings (item 5). Keep it and stack the new surface above Settings: a z-order rule for one surface. |
| S3-D10 | **`openSettings(sectionId?: string): Promise<void>`.** An id is stored as `pendingSectionId` (last call wins; a call without an id keeps the pending one). **Loaded:** a known id is selected and the search cleared; an unknown id leaves the selection unchanged; either way the pending id is cleared, nothing is thrown and no GET is sent. **Not loaded:** the call joins a read in flight, or starts one. When the snapshot lands, a known pending id is selected (search cleared); otherwise the first section is selected, as today; the pending id is cleared. **Already open:** the section switches and the draft is kept. The boot's `loadSnapshot` and a deep link's `openSettings` share one GET. **First caller:** `WorkspaceFolder.tsx:102` (S3-D13's neighbour, section 4.8). | "API only": a real caller exists. A browser-refusal caller: R5 is absent (#1366). |
| S3-D11 | **The config read.** It uses `configRead: ResourceState<ConfigSnapshot>`, classified by `classifyResourceResponse` (`resourceState.ts:62-85`) with `isConfigSnapshot`, and shown by `ResourceStatus` labelled "Settings". The status sits in a `section` named "Settings resource" (`tabIndex={-1}`) that wraps the panel body in every state, so Retry's focus survives the change to the loaded view. Retry moves focus to that section **before** its button unmounts (F187's class). **`isConfigSnapshot` checks these members:** `config` is an object, `section_count` is a number, `config_path` is a string or absent, `domain_order` is a string array or absent, `sections` is an array of objects with string `section_id`, `label` and `domain`, a string or absent `description`, and an array `fields` of objects with string `field_id`, `label` and `kind`. An `enum` field has a string-array `enum_values`, and `description` is a string or absent. **It does not check `secret_present`, `domain_counts` or `csrf_token`:** each is read through `?.` or `??`, so the read cannot throw for any JSON value (`SettingsMain.tsx:301` `snapshot.secret_present?.[field.field_id]`, used only for its truth value at `:61-68`; `SettingsSidebar.tsx:37` `Object.keys(snapshot.domain_counts ?? {})`; `useSettingsStore.ts:230` `get().snapshot?.csrf_token ?? ''`). This is not schema validation. **A snapshot that fails the checks of section 4.2 is a failed read, never a crash.** **Any string `kind` is accepted:** a running vessel registers the Perception section, whose `perception.vision_supervisor_strategy` has kind `"str"` (`src/probos/perception/__init__.py:147-150,202`; F196), and `FieldRow`'s last branch renders it as text, as today. `_fetchSnapshot` (the save path's reads) uses the same validator. A 422's `errors` keeps only members with an array `loc` and a string `msg`. The router sends exactly these (`routers/config.py:294-303`), so no producer sends a malformed one; the filter keeps a render throw out if one ever arrives. | Reject unknown kinds: the live vessel's Settings would be a failed read (F196). Leave the 422 unfiltered: `SettingsMain.tsx:244` throws on a member without `loc`. |
| S3-D12 | **The presentation reset.** `presentationState.ts` gains `resetPresentation(storage?): number`. It removes each `PRESENTATION_KEYS` spec's `key` **and** `legacyKey` that holds a value, never throws, never scans by prefix, returns the number removed and then calls every listener. It also gains `onPresentationReset(listener): () => void`. The main store unpins the Bridge in memory, without writing. `AgentProfilePanel` returns to `ROOM_SIZE.fallback` (`{ w: 420, h: 580 }`). When that changes the room's size state, its existing `[size]` effect writes the default to both room keys (`AgentProfilePanel.tsx:143-144`; the component is mounted for the whole session, `App.tsx:135`, with its hooks above the early return at `:417`); otherwise the keys stay removed. In a session that never stored a size the state already is the `ROOM_SIZE.fallback` object (`readPresentation` returns `spec.fallback` itself, `presentationState.ts:68,72`), so React keeps the state and the effect does not run. S2-D12 allows the write: it limits which keys may be touched. **The control:** a "Window layout" block at the foot of the section list with **Reset window layout**, confirmed through `SettingsConfirmStrip` (message W6, Cancel **Keep layout**, Confirm **Reset**), and a polite note "Window layout reset." afterwards. Focus returns to the Reset window layout button before the strip unmounts. **Never touched:** `hxi_chat_history`, `probos.proactive.softDisable` and every key not in `PRESENTATION_KEYS`. **Changed from the first answer:** that answer's E5 said "exactly three removed". Three are removed, and when the reset changes the room's size (E5 seeds a non-default size) the room's write effect rewrites its two keys with the default (section 9, E5). | Removal only, with "takes effect on reload": the reset would not be visible. Remove and reload: it loses the in-memory draft. A `probos.*.v*` prefix scan (plan `:105`): S3 removes listed keys only, which is narrower (section 26, row 7). |
| S3-D13 | **The Tools section keeps the server's copy** (`section_registry.py:453`, "forward marker AD-741-2"). No domain field is shown. | Edit the copy client-side: it is server-owned, and R4 is not merged (F193). |
| S3-D14 | **DISCARD and a saved APPLY move focus to the "Settings resource" region** (added after review round 1, F5). Both keep native `disabled={!dirty}`, and a focused button that becomes disabled drops focus to `body` (`Button.tsx:53-56`). DISCARD moves focus to the region in its handler **before** the draft clears. APPLY moves it after `applyDraft()` settles, and only when the draft is then empty and `document.activeElement` is the APPLY button, `body` or null: a refused save keeps focus on APPLY, and a Captain who moved elsewhere during the save keeps his place. The region is already Retry's sink (S3-D11) and persists into the loaded view. | `aria-disabled` instead of native `disabled` (the shared `Button`'s `pending` pattern): it changes the native-`disabled` pins at `SettingsPanel.test.tsx:168,176-177` and makes an empty APPLY focusable for no gain. |
| S3-D15 | **Closing Settings closes the YAML view** (F6): `closeSettings` sets `yamlOpen: false` as well as `open: false`; the draft is kept. Otherwise a host close leaves `yamlOpen` true (`useSettingsStore.ts:194,325`), and on reopen the YAML child's layout effect focuses Close YAML before the panel's lifecycle focuses the root, so Escape reaches the panel, not the YAML view. | Close the YAML view in the panel's `[open]` effect: a second writer of a store flag from a component, and `yamlOpen` would still be true between the close and the effect. |
| S3-D16 | **`configRead` is the initial read's resource; `snapshot` is the live copy** (F10). `readConfig` writes both. The save path's reads replace only `snapshot` (`useSettingsStore.ts:228,262`), so after an applied save `configRead.data` may be older than `snapshot`. Nothing in this contract reads `configRead.data`: the panel passes `configRead` to `ResourceStatus` only while `snapshot` is null (4.5), and `retryConfigRead` sends nothing once `loaded` is true (6.2-7, row B35). No writer is added. | Make `snapshot` a projection of `configRead` and route the save path's reads through it: two more writers of `configRead` for a value nothing reads. |
| S3-D17 | **`HostView.settingsDraft` is removed** (F15) with its projection (`host.ts:48,86`) and its two test fixture members (`host.ad1308s2.test.ts:29`, `host.pin.ad1308s3e.test.ts:34`; P1, P6), by the leftovers rule (`.github/copilot-instructions.md`, "Leftovers and readings"): after S3 no rule reads it. Row B14 is re-expressed as "Settings is never closed by the slot rule", which needs no retained field. | Keep it for a one-line revert (the first draft): production state kept only for a hypothetical reversal; git is the rollback record. |
| S3-D18 | **The primitives floor width as well as height** (filing (b) of review round 1): `minWidth: size.minTarget` lands last beside `minHeight`, as `Button.tsx:80-81` does, so no caller can make a field narrower than 24 px. 6.1-2, 6.1-5 and 6.1-7 pass hostile `minWidth`, `minHeight` and `boxSizing`. | Limit the stated guarantee to height and file the width floor: the fix is one property per primitive, and the guarantee would differ from `Button`'s. |
| S3-D19 | **The sidebar groups sections in a prototype-free record** (filing (c)): `const byDomain: Record<string, SectionDescriptorDTO[]> = Object.create(null);` replaces `{}` (`SettingsSidebar.tsx:32`). `isConfigSnapshot` accepts any string `domain`, and a domain such as `constructor` or `__proto__` makes `byDomain[s.domain]` an inherited value, so `.push` (`:35`) or `sections.map` throws at render. The same class as S1a F168 (an inherited-property rank or department name). Section 0 says "A snapshot that fails the checks of section 4.2 is a failed read, never a crash."; a snapshot with a `constructor` or `__proto__` domain passes those checks, and this fix makes it render; X10 names what was not audited. Pinned by 6.4-6 (row C34). | File the known grouping render throw instead of fixing it here: a few-line fix in a file S3 already edits. |
| S3-D20 | **A saved APPLY clearing newer edits is filed, not fixed** (filing (a)): F197. It is pre-existing, and `applyDraft`'s rules are out of scope (section 11). X5 and F192 state its reach. | Fix it in S3: it changes `applyDraft`'s draft rules (BF-999, BF-1000), which S3 does not touch. |

---

## 4. Contracts

The lines quoted in this section are the mutation anchors of section 14. **Write them exactly as given.** A build that must depart from one records it in section 28, and the row's anchor is re-derived from the built line.

### 4.1 `components/ui/Input.tsx`, `Select.tsx`, `Range.tsx` (new; S3-D1)

```tsx
// Input.tsx
import { size } from './tokens';

/** AD-1312 S3 (S3-D1): a field's name is required: a visible label by id, or an aria-label, never both. */
export type ControlName =
  | { 'aria-labelledby': string; 'aria-label'?: undefined }
  | { 'aria-label': string; 'aria-labelledby'?: undefined };

/** A default the caller may narrow (BridgeEnvironment's volume sets 240); the floors are not. */
export const FIELD_DEFAULTS: React.CSSProperties = { maxWidth: '100%' };

export type InputProps = Omit<React.ComponentPropsWithRef<'input'>, 'type' | 'aria-label' | 'aria-labelledby'>
  & ControlName & { type?: 'text' | 'number' | 'search' };

/* AD-1312 S3 (S3-D1, #1142 F36): the shared text, number and search field. Exactly one <input>, no wrapper.
 * The caller's style lands on the defaults; border-box and the 24 px width and height floors (WCAG 2.2 SC 2.5.8) land last. */
export function Input({ type = 'text', style, ...rest }: InputProps): React.JSX.Element {
  return (
    <input
      {...rest}
      type={type}
      data-hxi-focus=""
      style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}
    />
  );
}
```

`Select.tsx` has the same shape. It uses `React.ComponentPropsWithRef<'select'>` minus the two name props, plus `ControlName`, takes `children` (the options), imports `ControlName` and `FIELD_DEFAULTS` from `./Input`, and renders `<select {...rest} data-hxi-focus="" style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }} />`. Each attribute sits on its own line, as in `Input`.

`Range.tsx`:

```tsx
export type RangeProps = Omit<React.ComponentPropsWithRef<'input'>, 'type' | 'min' | 'max' | 'step' | 'aria-label' | 'aria-labelledby'>
  & ControlName & { min: number; max: number; step: number };

export function Range({ style, ...rest }: RangeProps): React.JSX.Element {
  return (
    <input
      {...rest}
      type="range"
      data-hxi-focus=""
      style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}
    />
  );
}
```

**Consumers (M1):**
- `BridgeSystem.tsx:128`: `<input {...reasonControl}` becomes `<Input {...reasonControl}`. Drop the caller's `minHeight` (now the primitive's).
- `BridgeCommunications.tsx:60,78`: `<select {...dmRank.controlProps} data-hxi-focus=""` becomes `<Select {...dmRank.controlProps}`, and the same for `playRank`; the closing `</select>` becomes `</Select>`.
- `BridgeCommunications.tsx:95`: `<input {...search.controlProps} data-hxi-focus=""` becomes `<Input {...search.controlProps}`.
- `BridgeEnvironment.tsx:127`: `<input {...volumeControl} type="range"` becomes `<Range {...volumeControl}`, written on one line, with `min={0} max={1} step={0.05}` (numbers, not strings). The caller keeps `maxWidth: 240`.
- `BridgeEnvironment.tsx:166`: `<select {...voiceControl}` becomes `<Select {...voiceControl}`.
- `FilterRail.tsx:156`: `<input {...control} data-testid=...` becomes `<Input {...control} data-testid=...`.
- `KnowledgeSearchBox.tsx:48`: `<input {...control} ref={inputRef} type="search"` becomes `<Input {...control} ref={inputRef} type="search"`.

Every test id, value and handler is kept.

### 4.2 Store: `store/useSettingsStore.ts` (S3-D9, S3-D10, S3-D11)

Imports: `import { create, type StoreApi } from 'zustand';` and `import { classifyResourceResponse, failedResource, idleResource, loadingResource, type ResourceState } from '../utils/resourceState';`.

`SettingsState` gains `configRead: ResourceState<ConfigSnapshot>;`, `/** AD-1312 S3 (S3-D10): the section an openSettings call asked for, until it is applied. */ pendingSectionId: string | null;` and `retryConfigRead: () => Promise<void>;`. `openSettings` becomes `(sectionId?: string) => Promise<void>`. The initial state gains `configRead: idleResource<ConfigSnapshot>(CONFIG_IDENTITY),` and `pendingSectionId: null,`, with `const CONFIG_IDENTITY = 'config';`.

**`configRead` and `snapshot` (S3-D16).** `configRead` is the initial read's resource: only `readConfig` writes it, and the panel shows it only while `snapshot` is null. `snapshot` is the live copy: `readConfig` sets it, and the save path's reads replace it (`useSettingsStore.ts:228,262`) without touching `configRead`. After an applied save `configRead.data` may hold the older snapshot; nothing reads it. Once `loaded` is true no read is sent again (`loadSnapshot`'s guard; 6.2-7's last sentence; row B35).

**Validators** (above `_fetchSnapshot`):

```ts
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every(item => typeof item === 'string');
}

function optionalString(value: unknown): boolean {
  return value === undefined || typeof value === 'string';
}

function isFieldDescriptor(field: unknown): boolean {
  if (!isRecord(field)) return false;
  if (typeof field.field_id !== 'string') return false;
  if (typeof field.label !== 'string') return false;
  if (typeof field.kind !== 'string') return false;
  if (field.kind === 'enum' && !isStringArray(field.enum_values)) return false;
  return optionalString(field.description);
}

function isSectionDescriptor(section: unknown): boolean {
  if (!isRecord(section)) return false;
  if (typeof section.section_id !== 'string') return false;
  if (typeof section.label !== 'string') return false;
  if (typeof section.domain !== 'string') return false;
  if (!optionalString(section.description)) return false;
  return Array.isArray(section.fields) && section.fields.every(isFieldDescriptor);
}

/** AD-1312 S3 (S3-D11): a snapshot that fails these checks is a failed read, never a crash. Any string kind is accepted (F196);
 * secret_present, domain_counts and csrf_token are not checked: they are read through ?. or ??. */
export function isConfigSnapshot(payload: unknown): payload is ConfigSnapshot {
  if (!isRecord(payload) || !isRecord(payload.config)) return false;
  if (typeof payload.section_count !== 'number') return false;
  if (!optionalString(payload.config_path)) return false;
  if (payload.domain_order !== undefined && !isStringArray(payload.domain_order)) return false;
  return Array.isArray(payload.sections) && payload.sections.every(isSectionDescriptor);
}

function applyErrorsOf(body: unknown): ApplyError[] {
  const errors = isRecord(body) ? body.errors : undefined;
  if (!Array.isArray(errors)) return [];
  return errors.filter((error): error is ApplyError => isRecord(error) && Array.isArray(error.loc) && typeof error.msg === 'string');
}
```

`_fetchSnapshot`: replace `return (await resp.json()) as ConfigSnapshot;` with two lines: `const body: unknown = await resp.json();` then `return isConfigSnapshot(body) ? body : 'config GET failed: malformed snapshot';`. The 422 branch's `applyErrors: body.errors ?? [],` becomes `applyErrors: applyErrorsOf(body),`.

**The one read** (module level, below `_fetchSnapshot`):

```ts
type SetSettings = StoreApi<SettingsState>['setState'];
type GetSettings = StoreApi<SettingsState>['getState'];

// AD-1312 S3 (S3-D10, S3-D11): one config read at a time. A call while one runs joins it, so the boot load and a deep link to
// Settings send one GET; a read that is no longer the latest (a reset store started another) never lands.
let configReadInFlight: Promise<void> | null = null;
let configReadSeq = 0;

function readConfig(set: SetSettings, get: GetSettings): Promise<void> {
  if (get().loading && configReadInFlight !== null) return configReadInFlight;
  const seq = ++configReadSeq;
  set({ loading: true, configRead: loadingResource(get().configRead, CONFIG_IDENTITY) });
  const run = (async () => {
    let next: ResourceState<ConfigSnapshot>;
    let message = '';
    try {
      const resp = await fetch('/api/config');
      next = await classifyResourceResponse(resp, get().configRead, isConfigSnapshot, () => false);
      if (next.status !== 'ready') message = resp.ok ? 'config GET failed: malformed snapshot' : `config GET failed: ${resp.status}`;
    } catch (err) {
      next = failedResource(get().configRead, 'unavailable');
      message = `config GET error: ${String(err)}`;
    }
    if (seq !== configReadSeq) return;
    if (next.status === 'ready' && next.data !== null) {
      const snapshot = next.data;
      const pending = get().pendingSectionId;
      const requested = pending !== null && snapshot.sections.some(s => s.section_id === pending) ? pending : null;
      set({
        configRead: next,
        snapshot,
        loading: false,
        loaded: true,
        csrfFetchedAt: Date.now(),
        selectedSectionId: requested ?? (snapshot.sections[0]?.section_id ?? 'system'),
        ...(requested !== null ? { search: '' } : {}),
        pendingSectionId: null, // AD-1312 S3-D10: answered, whether or not the section was known
        applyStatus: 'idle',
        applyErrors: [],
        applyMessage: '',
      });
    } else {
      set({ configRead: next, loading: false, applyMessage: message });
    }
  })();
  configReadInFlight = run;
  void run.finally(() => {
    if (configReadInFlight === run) configReadInFlight = null;
  });
  return run;
}

function selectPending(set: SetSettings, get: GetSettings): void {
  const pending = get().pendingSectionId;
  if (pending === null) return;
  const known = get().snapshot?.sections.some(s => s.section_id === pending) ?? false;
  set(known ? { selectedSectionId: pending, search: '', pendingSectionId: null } : { pendingSectionId: null });
}
```

**Actions** (replace the bodies of `loadSnapshot`, `openSettings` and `closeSettings`; add `retryConfigRead`):

```ts
  loadSnapshot: async () => {
    if (get().loaded) return;
    await readConfig(set, get);
  },

  openSettings: async (sectionId) => {
    // AD-1312 S3 (S3-D9, S3-D10): opening never resets the draft; a requested section is selected once the snapshot is here.
    set({ open: true, openedAt: Date.now(), ...(sectionId !== undefined ? { pendingSectionId: sectionId } : {}) });
    if (get().loaded) {
      selectPending(set, get);
      return;
    }
    await readConfig(set, get);
  },

  retryConfigRead: () => get().loadSnapshot(),

  // AD-1312 S3 (S3-D15): the YAML view is a layer of the open panel, so it closes with Settings; the draft stays.
  closeSettings: () => set({ open: false, yamlOpen: false }),
```

Behaviour kept:
- `fetch('/api/config')` is called with one argument (`LiveToolProgress.test.tsx:175`).
- A failure leaves `loading` false, `loaded` false and `snapshot` null, and writes `applyMessage` as today (`config GET failed: <status>`, `config GET error: <error>`, and `config GET failed: malformed snapshot` for an invalid body).
- `classifyResourceResponse` reads only `status`, `ok` and `json()`, so the fake responses of `SettingsPanel.test.tsx:97-104` and `useSettingsStore.bf999.test.tsx:32-39` still work.
- The join requires `loading`, so a test that resets the store through `setState` starts a fresh read. The sequence check drops the old read's answer.

### 4.3 Host: `navigation/host.ts` (S3-D9)

Delete line 117, `        if (surface === 'settings' && next.settingsDraft) continue;`. Line 116, `        if (surface === opened[0] || !isOpen(next, surface)) continue;`, stays as it is. Delete the member `  settingsDraft: boolean;` (`:48`) and its projection `    settingsDraft: settings.draftCount > 0,` (`:86`), which no rule reads after S3 (S3-D17). In the doc comment at `:102-104`, "except Settings with unsaved edits and a room with a call in progress" becomes "except a room with a call in progress (Settings keeps its draft in the store: AD-1312 S3-D9)".

### 4.4 Rect and layout: `components/settings/settingsLayout.ts` (new, pure; S3-D5, S3-D6)

```ts
import { TOP_BAND_BOTTOM } from '../shell/topBand';
import { BRIDGE_SIDE_BY_SIDE_MIN_WIDTH } from '../../navigation/host';

export type SettingsLayout = 'stacked' | 'single' | 'wide';
export interface SettingsRect { top: number; left: number; right: number; bottom: number }

/** The Bridge's width (BridgePanel.tsx:402, not exported there). */
export const SETTINGS_BRIDGE_WIDTH = 380;
/** AD-1312 S3 (S3-D5): below this the section list sits above the fields; measured at 768 px, the 28 text rows overflow beside it. */
export const SETTINGS_STACK_BELOW = 768;
/** At and above this a field's label sits beside its control; two columns need about 915 px. */
export const SETTINGS_WIDE_MIN = 1024;

/** AD-1312 S3 (S3-D6): below the band; beside the Bridge when it is open beside the slot (800 px and up). */
export function settingsRect(viewportWidth: number, bridgeOpen: boolean): SettingsRect {
  const right = bridgeOpen && viewportWidth >= BRIDGE_SIDE_BY_SIDE_MIN_WIDTH ? SETTINGS_BRIDGE_WIDTH : 0;
  return { top: TOP_BAND_BOTTOM, left: 0, right, bottom: 0 };
}

export function settingsLayout(panelWidth: number): SettingsLayout {
  if (panelWidth < SETTINGS_STACK_BELOW) return 'stacked';
  return panelWidth < SETTINGS_WIDE_MIN ? 'single' : 'wide';
}

export function stackedSidebarMaxHeight(viewportHeight: number): number {
  return Math.max(160, Math.round(0.4 * (viewportHeight - TOP_BAND_BOTTOM)));
}
```

### 4.5 Panel, top bar, confirm strip, YAML view (S3-D7, S3-D8, S3-D11)

**`SettingsPanel.tsx`.** Every hook sits above `if (!open) return null;`.

```tsx
  const open = useSettingsStore(s => s.open);
  const snapshot = useSettingsStore(s => s.snapshot);
  const configRead = useSettingsStore(s => s.configRead);
  const draftCount = useSettingsStore(s => s.draftCount);
  const closeSettings = useSettingsStore(s => s.closeSettings);
  const discardDraft = useSettingsStore(s => s.discardDraft);
  const retryConfigRead = useSettingsStore(s => s.retryConfigRead);
  const bridgeOpen = useStore(s => s.bridgeOpen);
  const rootRef = useRef<HTMLDivElement>(null);
  const regionRef = useRef<HTMLElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const [confirming, setConfirming] = useState(false);
  const [viewport, setViewport] = useState(readViewport);
  useEffect(() => {
    const onResize = (): void => setViewport(readViewport());
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);
  useEffect(() => { if (!open) setConfirming(false); }, [open]);
  const requestClose = useCallback((): void => {
    if (useSettingsStore.getState().draftCount > 0) setConfirming(true);
    else closeSettings();
  }, [closeSettings]);
  const lifecycle = useOverlayLifecycle({
    open,
    onClose: requestClose,
    containerRef: rootRef,
    fallbackFocus: () => navFocusTarget('settings'),
  });

  if (!open) return null;

  const rect = settingsRect(viewport.w, bridgeOpen);
  const layout = settingsLayout(viewport.w - rect.right);
  const showConfirm = confirming && draftCount > 0;
  const keepEditing = (): void => { closeButtonRef.current?.focus(); setConfirming(false); };
  const discardAndClose = (): void => { setConfirming(false); discardDraft(); closeSettings(); };
  const retry = (): void => { regionRef.current?.focus(); void retryConfigRead(); };
```

`readViewport` is a local copy of `KnowledgeBrowserPanel.tsx:67-70`. The root `div` keeps `data-testid="settings-panel"` and its visual style, and adds `ref={rootRef}`, `tabIndex={-1}`, `onKeyDown={lifecycle.onKeyDown}`, `onFocus={lifecycle.onFocus}` and `position: 'fixed', ...rect, zIndex: z.overlay` (replacing `inset: 0`, `zIndex: 30`). Its children, in order:

1. `<SettingsTopBar closeRef={closeButtonRef} focusSinkRef={regionRef} onRequestClose={requestClose} />`
2. `{showConfirm && <SettingsConfirmStrip testId="settings-close-confirm" message={discardMessage(draftCount)} cancelLabel="Keep editing" confirmLabel="Discard and close" onCancel={keepEditing} onConfirm={discardAndClose} />}`
3. `<section ref={regionRef} tabIndex={-1} data-hxi-focus="" aria-label="Settings resource" style={{ flex: 1, display: 'flex', flexDirection: layout === 'stacked' ? 'column' : 'row', minHeight: 0, minWidth: 0 }}>`. It holds `snapshot === null ? <div style={{ flex: 1, padding: 24 }}><ResourceStatus label="Settings" state={configRead} onRetry={retry} /></div> : <><SettingsSidebar layout={layout} viewportHeight={viewport.h} /><SettingsMain layout={layout} /></>`.
4. `<SettingsStatusBar />`, `<YamlModal />`

`discardMessage(n)` returns `` `Discard ${n} unsaved ${n === 1 ? 'change' : 'changes'}?` ``. "Loading config…" (`SettingsPanel.tsx:38`) is removed.

**`SettingsTopBar.tsx`.**
- `SettingsTopBar` takes the required props `{ closeRef: React.Ref<HTMLButtonElement>; focusSinkRef: React.RefObject<HTMLElement | null>; onRequestClose: () => void }`.
- The container gains `flexWrap: 'wrap',` and `rowGap: 6`. `paddingRight: cameraActive ? 190 : 14` (BF-300) stays.
- VIEW YAML, DISCARD and APPLY become `Button`s with their test ids, their styles, native `disabled={!dirty}` on DISCARD and APPLY, and `whiteSpace: 'nowrap', textAlign: 'center'`. VIEW YAML keeps `onClick={openYaml}`. DISCARD gets `onClick={discard}`; APPLY gets `ref={applyRef}` and `onClick={() => { void apply(); }}`, with (S3-D14):

```tsx
  const applyRef = useRef<HTMLButtonElement>(null);
  // AD-1312 S3 (S3-D14): DISCARD and a saved APPLY disable the focused button, which drops focus to the page (Button.tsx:53-56).
  const discard = (): void => { focusSinkRef.current?.focus(); discardDraft(); };
  const apply = async (): Promise<void> => {
    await applyDraft();
    const active = document.activeElement;
    const dropped = active === null || active === document.body || active === applyRef.current;
    if (useSettingsStore.getState().draftCount === 0 && dropped) focusSinkRef.current?.focus();
  };
```
- Close becomes `<IconButton ref={closeRef} label="Close settings" data-testid="settings-topbar-close" onClick={onRequestClose} style={{ ...today's style, textAlign: 'center' }}>×</IconButton>`.
- `closeSettings` is no longer read by the top bar.

**`YamlModal`.** Its hooks sit above `if (!yamlOpen) return null;`:

```tsx
  const closeYamlRef = useRef<HTMLButtonElement>(null);
  const openerRef = useRef<HTMLElement | null>(null);
  useLayoutEffect(() => {
    if (!yamlOpen) return;
    const active = document.activeElement;
    openerRef.current = active instanceof HTMLElement && active !== document.body ? active : null;
    closeYamlRef.current?.focus();
  }, [yamlOpen]);
  useFocusReturnOnClose(yamlOpen, () => openerRef.current);
```

Its root `div` gains `onKeyDown={onYamlKeyDown}`, a named handler of three statements:

```tsx
  const onYamlKeyDown = (event: React.KeyboardEvent<HTMLDivElement>): void => {
    if (event.key !== 'Escape') return;
    event.preventDefault();
    closeYaml();
  };
```

The close button becomes `<IconButton ref={closeYamlRef} label="Close YAML" data-testid="settings-yaml-close" onClick={closeYaml} style={...}>×</IconButton>`.

**`settings/SettingsConfirmStrip.tsx` (new).**

```tsx
export interface SettingsConfirmStripProps {
  testId: string; message: string; cancelLabel: string; confirmLabel: string;
  onCancel: () => void; onConfirm: () => void;
}

/* AD-1312 S3 (S3-D8, S3-D12): an inline confirmation inside Settings, not a modal. Cancel takes focus when it appears;
 * Escape inside it is Cancel. The caller moves focus before it unmounts. */
export function SettingsConfirmStrip({ testId, message, cancelLabel, confirmLabel, onCancel, onConfirm }: SettingsConfirmStripProps): React.JSX.Element {
  const cancelRef = useRef<HTMLButtonElement>(null);
  useLayoutEffect(() => { cancelRef.current?.focus(); }, []);
  const onKeyDown = (event: React.KeyboardEvent<HTMLDivElement>): void => {
    if (event.key !== 'Escape') return;
    event.preventDefault();
    onCancel();
  };
  return (
    <div role="group" aria-label={message} data-testid={testId} onKeyDown={onKeyDown} style={STRIP_STYLE}>
      <span>{message}</span>
      <Button ref={cancelRef} data-testid={`${testId}-cancel`} onClick={onCancel} style={STRIP_BUTTON}>{cancelLabel}</Button>
      <Button data-testid={`${testId}-confirm`} onClick={onConfirm} style={STRIP_BUTTON}>{confirmLabel}</Button>
    </div>
  );
}
```

`STRIP_STYLE`: `display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8, padding: '6px 14px', fontSize: 11, color: '#e08040', borderBottom: '1px solid rgba(240,176,96,0.15)', background: 'rgba(10,10,18,0.85)'`. `STRIP_BUTTON`: `padding: '4px 10px', fontSize: 10, letterSpacing: 1, border: '1px solid rgba(240,176,96,0.4)', borderRadius: 3, textAlign: 'center'`.

### 4.6 Fields and section list (S3-D2 to S3-D5)

**`SettingsMain.tsx`.**
- `SettingsMain({ layout = 'wide' }: { layout?: SettingsLayout })`. The default is today's layout, for standalone renders such as `PerceptionParentChild.test.tsx:102`.
- It passes `layout` to `FieldRow`. `if (!snapshot) return null;` replaces the "Loading…" line at `:231`.
- Its root gains `data-testid="settings-main"`, `minWidth: 0`, `minHeight: 0` and `padding: layout === 'stacked' ? '16px 16px' : '20px 24px'`, and keeps `overflowY: 'auto'`. Overflow is never hidden.
- The three custom sections (`:294-296`) sit inside one `<div data-testid="settings-custom-section">`.

In `FieldRow`, `const oneColumn = layout !== 'wide';`, and:

- **bool:**
  ```tsx
  <Toggle
    {...a11y.controlProps}
    checked={Boolean(value)}
    onCheckedChange={next => { if (!disabled) onChange(next); }}
    disabled={disabled}
    aria-disabled={disabled}
    title={disabled ? disabledReason : undefined}
    data-testid={`field-bool-${field.field_id}`}
    style={{ ...today's style, textAlign: 'center' }}
  >
    {value ? 'ON' : 'OFF'}
  </Toggle>
  ```
- **enum:** the group `div` keeps `{...a11y.groupProps}` and its test id, with `style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}`. Each option is a `Button` with today's props and style plus `textAlign: 'center'`.
- **int and float:** `<Input data-testid={`field-number-${field.field_id}`}` (one line), then `{...a11y.controlProps}`, `type="number"`, today's value, handlers, `disabled`, `aria-disabled`, `title` and parse rule, and `style={{ ...fieldInputStyle(dirty, disabled), width: oneColumn ? '100%' : 180, maxWidth: 180 }}`.
- **text and any other kind:** `<Input data-testid={`field-text-${field.field_id}`}` (one line), then `{...a11y.controlProps}`, `type="text"`, the same props, and `style={{ ...fieldInputStyle(dirty, disabled), width: oneColumn ? '100%' : 320, maxWidth: 320 }}`.
- `fieldInputStyle(dirty, disabled)` is today's input style without `width`. It is one function shared by both branches.
- **Row:** `display: 'flex', flexDirection: oneColumn ? 'column' : 'row', alignItems: oneColumn ? 'stretch' : 'flex-start', gap: oneColumn ? 6 : 16`, with today's padding and border. Label cell: `oneColumn ? { minWidth: 0 } : { width: 240, flex: '0 0 240px' }`. Control cell: `{ flex: 1, minWidth: 0 }`.
- readonly and secret rows are unchanged.

**`SettingsSidebar.tsx`.**
- `SettingsSidebar({ layout = 'wide', viewportHeight = 0 })`, and `const stacked = layout === 'stacked';`. The hooks (including M4's) sit above `if (!snapshot) return null;`.
- The grouping at `:32` becomes `const byDomain: Record<string, SectionDescriptorDTO[]> = Object.create(null);` (S3-D19), so a domain named like an `Object.prototype` member (`constructor`, `__proto__`) is an own key and never an inherited value, both in the grouping (`:33-36`) and in the lookup by `domain_order` (`:108-110`). The rest of the grouping is unchanged.
- Root style: `width: stacked ? undefined : 280,`, `flex: stacked ? '0 0 auto' : '0 0 280px',`, `maxHeight: stacked ? stackedSidebarMaxHeight(viewportHeight) : undefined,`, `borderRight: stacked ? 'none' : '1px solid rgba(240,176,96,0.12)'`, `borderBottom: stacked ? '1px solid rgba(240,176,96,0.12)' : 'none'`, with today's padding, `overflowY` and background. A stacked list has auto width and stretches in the column, so its padding cannot push it past the edge.
- Search: `<Input type="text" ... aria-label="Search settings" data-testid="settings-search" placeholder="⌕ Search settings…" />`, with today's style except `outline: 'none'`. The inline outline would hide the focus ring (`Button.tsx:20-22`).
- Section rows: `<Button key=... data-testid={`settings-section-${section.section_id}`} aria-current={active ? 'true' : undefined} onClick={() => selectSection(section.section_id)} style={{ ...today's style, width: '100%' }}>`. "Open YAML editor →" becomes a `Button` with its test id.

**`sections/PerceptionLivePanel.tsx:427-448`:** `<select` becomes `<Select`, with every prop kept and `</Select>`.

### 4.7 Reset: `layout/presentationState.ts`, `useStore.ts`, `AgentProfilePanel.tsx`, the sidebar block (S3-D12)

```ts
const resetListeners = new Set<() => void>();

/** AD-1312 S3 (S3-D12, F81): told after every reset, so a consumer can drop its in-memory copy. Returns the unsubscribe. */
export function onPresentationReset(listener: () => void): () => void {
  resetListeners.add(listener);
  return () => { resetListeners.delete(listener); };
}

/** Removes each listed spec's key and legacy key that holds a value: never a prefix scan, never another key. Never throws.
 * Returns how many items it removed, then tells every listener (a listener's failure does not stop the next). */
export function resetPresentation(storage?: Storage | null): number {
  const store = resolveStorage(storage);
  let removed = 0;
  if (store !== null) {
    for (const spec of PRESENTATION_KEYS) {
      for (const key of [spec.key, spec.legacyKey]) {
        if (key === undefined) continue;
        try {
          if (store.getItem(key) === null) continue;
          store.removeItem(key);
          removed += 1;
        } catch {
          // A storage error leaves that item; the reset goes on (S3c-D2).
        }
      }
    }
  }
  for (const listener of [...resetListeners]) {
    try {
      listener();
    } catch {
      // One listener's failure does not stop the others.
    }
  }
  return removed;
}
```

The comment at `:43` becomes "Every spec; `resetPresentation` clears exactly these (AD-1312 S3-D12)."

- **`useStore.ts`:** directly after the `create(...)` call that defines `useStore`, add `// AD-1312 S3 (S3-D12): a reset unpins the Bridge in memory; the key is already gone, so nothing is written.` and `onPresentationReset(() => useStore.setState({ bridgePinned: false }));`. Import `onPresentationReset` on the existing line `:56`.
- **`AgentProfilePanel.tsx`:** after `:144`, add `useEffect(() => onPresentationReset(() => setSize(ROOM_SIZE.fallback)), []);`. Import it on `:31`.
- **Sidebar block** (after "Advanced configuration"):

```tsx
  const resetRef = useRef<HTMLButtonElement>(null);
  const [confirmReset, setConfirmReset] = useState(false);
  const [resetNote, setResetNote] = useState('');
  const keepLayout = (): void => { resetRef.current?.focus(); setConfirmReset(false); };
  const doReset = (): void => { resetPresentation(); resetRef.current?.focus(); setConfirmReset(false); setResetNote(RESET_DONE); };
```

The block renders, in order:
1. A `div` `data-testid="settings-window-layout"` styled as the Advanced block, with the heading "Window layout".
2. `<Button ref={resetRef} data-testid="settings-reset-layout" onClick={() => setConfirmReset(true)} ...>Reset window layout</Button>`.
3. `{confirmReset && <SettingsConfirmStrip testId="settings-reset-confirm" message={RESET_MESSAGE} cancelLabel="Keep layout" confirmLabel="Reset" onCancel={keepLayout} onConfirm={doReset} />}`.
4. `<div aria-live="polite" data-testid="settings-reset-note" ...>{resetNote}</div>`. It has no `role="status"`.

### 4.8 First caller: `components/profile/WorkspaceFolder.tsx` (S3-D10)

- `_hint` takes `React.ReactNode`.
- Add `const CODE_EXECUTION_SECTION = 'execution';`. The section id and its label are at `section_registry.py:221-222`.
- The disabled branch (`:102`) becomes:

```tsx
          ? _hint(
            <>
              Code execution is disabled. Enable it in{' '}
              <Button data-testid="workspace-settings-link" onClick={() => { void useSettingsStore.getState().openSettings(CODE_EXECUTION_SECTION); }} style={LINK_STYLE}>
                Settings {'\u2192'} Code Execution
              </Button>.
            </>,
          )
```

`LINK_STYLE`: `display: 'inline-flex', alignItems: 'center', padding: '0 2px', color: '#f0b060', textDecoration: 'underline'`. Opening Settings minimizes the room through the slot rule (`host.ts:130-132`). Settings' lifecycle takes focus on open.

### 4.9 Focus after activation (the class: every press that can remove the focused element)

| # | Press | Focused element survives? | Where focus ends | Pinned by |
|---|---|---|---|---|
| 1 | Open Settings (band, Bridge row, link) | n/a | the panel root (lifecycle) | 6.5-2, E2 |
| 2 | Close (×) or Escape, no draft | no (panel unmounts) | the opener, else `navFocusTarget('settings')` | 6.5-3, E2 |
| 3 | Close or Escape with a draft | yes | Keep editing, when the strip first shows (its mount effect); a repeated request while it is shown leaves focus on the pressed control and does not remount the strip | 6.5-5 (the repeat included), 6.5-8, E2 |
| 4 | Keep editing, or Escape in the strip | no (strip unmounts) | Close (moved in the handler first) | 6.5-6, 6.5-8, E2 |
| 5 | Discard and close | no | the opener, else the band | 6.5-7, E2 |
| 6 | VIEW YAML or Open YAML editor | yes | Close YAML (layer mount) | 6.5-9 |
| 7 | Close YAML, or Escape in the YAML view | no | the button that opened it | 6.5-9 |
| 8 | Retry Settings | no (status unmounts) | the "Settings resource" section (moved in the handler; the section persists into the loaded view) | 6.5-10, E3 |
| 9 | A section row, a field, the search, a toggle, an enum option | yes (stable keyed controls: a value or selection update re-renders them without replacing their DOM nodes) | itself | 6.4-6, 6.4-2 |
| 10 | Reset window layout | yes | Keep layout, when the strip first shows (its mount effect); a repeated request while it is shown leaves focus on the pressed control and does not remount the strip | 6.6-6 (the repeat included) |
| 11 | Keep layout, Reset, or Escape in that strip | no | Reset window layout (moved first) | 6.6-6, E5 |
| 12 | "Settings → Code Execution" | no (room minimized) | the Settings panel root | 6.7-2, E4 |
| 13 | DISCARD (top bar) | no (native `disabled` once the draft clears) | the "Settings resource" region (moved in the handler before the draft clears; S3-D14) | 6.5-12, E2 |
| 14 | APPLY | if the save clears the draft: no (native `disabled`) | the region, only when focus is then on APPLY, `body` or null; a refused save keeps focus on APPLY; focus moved elsewhere during the save stays there (S3-D14) | 6.5-12, 6.5-13 (a) to (c) (jsdom only: an APPLY in the browser spec would be a write, which section 9 forbids) |
| 15 | A close of Settings while the YAML view is open (any surface), then reopen | n/a | the panel root; the YAML view is closed (S3-D15) | 6.2-14, 6.5-14 |

Here "focus has fallen" means `document.activeElement` is `body` (as the installed jsdom shows; S2 section 28 item 2) or `null` (`overlay.ts:159-160` admits both).

### 4.10 Wording: every new user-visible string, the field it states, its limit

| W | String | States | Limit |
|---|---|---|---|
| W1 | "Discard N unsaved changes?" / "Discard 1 unsaved change?" | `draftCount` (the number of changed fields, `useSettingsStore.ts:198`) | Counts fields, not keystrokes. |
| W2 | "Keep editing" | the strip's cancel | None |
| W3 | "Discard and close" | `discardDraft()` then `closeSettings()` | Does not undo an APPLY already sent (X5). |
| W4 | "Window layout" | the heading of the reset block | None |
| W5 | "Reset window layout" | the control | None |
| W6 | "Resets the crew room size and the Bridge pin. Chat history, drafts and other settings are not changed." | `PRESENTATION_KEYS` = `ROOM_SIZE` (with its legacy key) and `BRIDGE_PINNED` (`presentationState.ts:29-44`) | It names both specs. "other settings" covers every other storage key and the server config, none of which `resetPresentation` touches. |
| W7 | "Reset" / W8 "Keep layout" | confirm and cancel | None |
| W9 | "Window layout reset." | after `resetPresentation()` and its listeners have run | The room's size is reset in memory. When that changes the room's size state, its effect writes the default to both room keys; otherwise they stay removed (S3-D12). |
| W10 | "Close YAML" | the YAML view's close | None |
| W11 | "Settings: <`resourceMessage(status)`>", "Retry Settings", region "Settings resource", status "Settings status" | `configRead` through the shared `ResourceStatus` and `resourceMessage` (`resourceState.ts:155-166`), unchanged | Shared strings; no new string in `resourceState.ts`. |
| W12 | "Settings → Code Execution" (in "Code execution is disabled. Enable it in Settings → Code Execution.") | `info.enabled === false`; the section `execution` labelled "Code Execution" (`section_registry.py:221-222`) | The sentence is unchanged; only the link is new. |

**Removed:** "Loading config…" (`SettingsPanel.tsx:38`) and the "Loading…" of `SettingsMain.tsx:231`. A Grep of `ui` finds no test that names either (section 25, absence 1).

---

## 5. Implementation sections

### Section 1 (M1): the primitives and their first consumers
Build 4.1, the guard's M1 changes (5.5, P5 part a), and the appended case 6.8-1. Tests 6.1 and 6.8-1.

### Section 2 (M2): the store and the host
Build 4.2 and 4.3, and pins P1 to P3 and P6. Tests 6.2.

### Section 3a (M3a): the fields and the layout
Build 4.4, 4.6 and the panel's viewport and layout wiring (the `layout` and `viewportHeight` props only; the rect is M3b), and pin P4. Tests 6.3 and 6.4.

### Section 3b (M3b): the rect, the lifecycle, the strip, the YAML view and the read status
Build 4.5, the guard's M3b changes (P5 part b) and the appended case 6.8-2. Tests 6.5 and 6.8-2.

### Section 4 (M4): the reset, the first caller, the browser spec, the campaign and the docs
Build 4.7 and 4.8, then sections 9, 14 and 17. Tests 6.6 and 6.7. **Pre-declared split** (the orchestrator may use it without a contract change): M4a builds 4.7, 4.8, 6.6 and 6.7; M4b builds the browser spec (section 9); M4c runs the manifest, the campaign and the docs.

### 5.5 Pin changes (update, never delete; the reason inline)

| # | File | Today | After | Reason |
|---|---|---|---|---|
| P1 | `navigation/__tests__/host.ad1308s2.test.ts:116-121` (6.1-7), and the `view()` fixture member `settingsDraft: false,` at `:29` | "Settings with a draft is never closed": `view({ settings: true, settingsDraft: true, crew: true })`, `['crew']` | "6.1-7 Settings closes like any other slot surface; the host's view no longer carries a draft (AD-1312 S3-D9, S3-D17: the draft stays in the settings store)": `view({ settings: true, crew: true })`, `['crew', 'settings']` for both the Conversations and the room open; the `:29` member is deleted (`HostView` has no `settingsDraft`, so `tsc -b` would reject it) | S3-D9, S3-D17 |
| P2 | the same file, `:324-335` (the journey's steps 3 and 4) | step 3 expects Settings open after the Ward Room opens (`:328`); step 4 expects it still open (`:335`) | step 3: `settings().open` is false and `settings().draftCount` is 2; step 4: `settings().open` is false; the comments say why | S3-D9 |
| P3 | `navigation/__tests__/hostPaths.ad1308s2.test.tsx:354-365` (6.5-6) | Settings with a draft stays open | "6.5-6 Settings with a draft closes when another place opens and keeps its draft": after `chatsOpen`, `open` is false and `draftCount` is 1; after `navigate(room)`, the same | S3-D9 |
| P4 | `components/settings/__tests__/SettingsLabels.ad1202.test.tsx:160-175` | `getByRole('button', { name: 'Consolidation' })`, `aria-pressed` | `getByRole('switch', { name: 'Consolidation' })`, `aria-checked` "true", then "false"; the title says "reports aria-checked" | S3-D2 |
| P5 | `components/ui/__tests__/convertedAreas.guard.test.ts` | the allowlist has 6 entries (`:31-38`); `NATIVE_FIELD` (`:28`); `SHARED_CONTROL_IMPORT` (`:65`); "exactly six field entries" (`:240-250`) | **(a) M1:** `ALLOWLIST` is `[]` with the comment "AD-1312 S3: F36 closed; no native field remains"; `NATIVE_FIELD` is deleted; the regex gains `\|Input\|Select\|Range`; the case title reads "exactly zero field entries" and the length is 0; `KNOWLEDGE_FILES` (`knowledge/FilterRail.tsx`, `knowledge/KnowledgeSearchBox.tsx`, by `?raw`) joins `CONVERTED`. **(b) M3b:** `SETTINGS_FILES` (`settings/SettingsMain.tsx`, `SettingsSidebar.tsx`, `SettingsTopBar.tsx`, `SettingsConfirmStrip.tsx`, `SettingsPanel.tsx`) joins `CONVERTED`, and `CONTROL_FREE` gains `settings/SettingsPanel.tsx`, which renders no control of its own | S3-D4; the guard's own premise (`:154`) keeps each scanned file honest |
| P6 | `navigation/__tests__/host.pin.ad1308s3e.test.ts:34` | the `view()` fixture (`:23-38`, typed `HostView`) sets `settingsDraft: false,` | the member is deleted, with the comment "AD-1312 S3-D17: HostView has no settingsDraft"; no case changes | S3-D17 (`tsc -b` rejects an unknown member of a `HostView` literal) |

**Expected unchanged, and run** (any failure is a finding: stop and return it):
- Settings tests: `SettingsPanel.test.tsx`, `SettingsSidebar.test.tsx`, `ProactiveSection.test.tsx`, `PerceptionParentChild.test.tsx`, the other six cases of `SettingsLabels.ad1202.test.tsx` (it has seven, section 25 row 60), and `sections/__tests__/PerceptionLivePanel.modeSection.test.tsx` and `.cameraBindings.test.tsx`.
- Other Perception and camera tests: `__tests__/PerceptionLivePanel.sourceBindings.test.tsx` and `perception/__tests__/CameraLiveIndicator.perAgent.test.tsx`.
- Store tests: `useSettingsStore.bf999.test.tsx` and `.bf1000.test.tsx`. Their reopen paths at `bf999:176-188` and `bf1000:203` clear the draft through the applied save, not through the reopen.
- Navigation and shell tests: `navigation/__tests__/host.pin.ad1308s3e.test.ts` (its cases; P6 changes only its fixture), `hostLifecycle.ad1308s3a.test.tsx`, `shipDestinations.ad1308s2b.test.ts` (`:77` asserts one call, `toHaveBeenCalledTimes(1)`), `canvasMiss.ad1308s2c.test.ts`, `singleEntry.guard.ad1308.test.ts`, `deepLinkView.test.ts` (`:88`), `components/shell/__tests__/escapeLayers.ad1308s3a.test.tsx`, `navAnchors.ad1308s3a.test.tsx` and `ShipNav.ad1308s2b.test.tsx`.
- Tests that read the config store: `__tests__/liveToolProgress.shells.test.tsx` (`:151-162`), `profile/__tests__/LiveToolProgress.test.tsx` (`:163-178`) and `capability/__tests__/ApprovalWave.test.tsx` (`:229-241`).
- Bridge tests: `bridge/__tests__/BridgeEnvironmentFeed.ad1202.test.tsx` (`:371-401` styles, `:478-546` the field scan), `BridgeSystemComms.ad1202.test.tsx` and `__tests__/BridgeEnvironment.test.tsx`.
- Knowledge tests: `knowledge/__tests__/FilterRail.ad1312s2.test.tsx`, `__tests__/KnowledgeBrowserPanel.search.ad1312s2.test.tsx` and `.notebooks.ad1312s2.test.tsx`.
- Layout and profile tests: `layout/__tests__/presentationState.ad1308s3c.test.ts`, `presentationState.pin.ad1308s3e.test.ts` (`:49-53` holds: `PRESENTATION_KEYS` is unchanged), `profile/__tests__/AgentProfilePanel.size.ad1308s3c.test.tsx` (the first cases), `profile/__tests__/WorkspaceFolder.test.tsx` (`:38`, "disabled") and `__tests__/AgentProfilePanel.ad1074a.test.tsx` (a `?raw` reader of `AgentProfilePanel.tsx`; its five assertions at `:9-21` name none of the lines S3 adds).

**`?raw` readers of S3's files** (section 25, row 30): `convertedAreas.guard.test.ts` (P5) and `AgentProfilePanel.ad1074a.test.tsx` (unchanged). `singleEntry.guard.ad1308.test.ts:9-12` reads every production source for three room initializers, and S3 calls none of them.

---

## 6. Vitest tests (named cases)

Every case resets what it touches in `beforeEach` and `afterEach`: `useSettingsStore.setState(useSettingsStore.getInitialState(), true)`, the main store's touched fields, `localStorage.clear()` where storage is used, and spies restored. Component cases that press controls use `@testing-library/user-event`. `fetch` is stubbed per case with real `Response` objects unless the case says it reuses a file's fake. "Focus has fallen" is defined in 4.9. Counts are Vitest tests; an `it.each` row is one test. Every focus assertion that follows a press which can remove the focused element first asserts its premise (the element was `document.activeElement` before the press).

### 6.1 `ui/src/components/ui/__tests__/formPrimitives.ad1312s3.test.tsx` (8; M1)
1. `Input renders exactly one input and no wrapper`: the render container's only child is an `INPUT`. It has `data-hxi-focus=""` and `type="text"` when no type is given.
2. `Input lands the caller's style on the defaults and the floors last`: with `style={{ minHeight: 10, minWidth: 10, boxSizing: 'content-box', width: 180 }}`, `style.minHeight` and `style.minWidth` are `24px`, `boxSizing` is `border-box`, `width` is `180px` and `maxWidth` is `100%`. With `style={{ maxWidth: 320 }}`, `maxWidth` is `320px` (the default yields to the caller).
3. `Input keeps the role of its type`: `type="text"` is `textbox`, `"number"` is `spinbutton` and `"search"` is `searchbox`, each found by `getByRole` with its `aria-label`.
4. `Input is named through Field and through useField, keeps native disabled, and forwards its ref`: `getByLabelText('Reason')` inside `<Field label="Reason">` is the input; a `useField` spread names it by its label element; `disabled` makes it `toBeDisabled()`; `ref.current` is the element.
5. `Select renders one select with its options, controlled, with the same floors and names`: one `SELECT`, no wrapper; two `option`s; `onChange` fires with the chosen value; with the hostile `style={{ minHeight: 10, minWidth: 10, boxSizing: 'content-box' }}`, `style.minHeight` and `style.minWidth` are `24px`, `boxSizing` is `border-box` and `maxWidth` is `100%`; named by `aria-label` (Perception's pattern) and through `Field`; `disabled` is native.
6. `Range renders one range input from numeric min, max and step, and a type passed through a cast is ignored`: `type="range"`, `min="0"`, `max="1"`, `step="0.05"`; with `{...({ type: 'text' } as object)}` the type is still `range`.
7. `Range lands the floors last and passes aria-valuetext`: with the caller's `style={{ minHeight: 10, minWidth: 10, boxSizing: 'content-box', maxWidth: 240 }}`, `style.minHeight` and `style.minWidth` are `24px`, `boxSizing` is `border-box` and `maxWidth` is `240px`; `aria-valuetext="40%"` is present; `getByRole('slider', { name: 'Ambient volume' })` through `Field`.
8. `a field without a name, and a Range without min, max or step, is a type error`: `// @ts-expect-error` lines for `<Input />`, `<Select />` and `<Range aria-label="x" min={0} max={1} />`, inside a function that is never called. The proof is `npx tsc -b`, which includes the test sources. The case's runtime assertion is that the function exists.

### 6.2 `ui/src/store/__tests__/settingsStore.ad1312s3.test.ts` (30; M2)
A local `snapshot()` builder returns a valid body with three sections (`system`, `memory`, `execution`), each with one text field, plus `section_count`, `config_path` and `domain_order`.
1. `openSettings("execution") before load sends one GET and selects Code Execution when it lands`. Premise: the search is "xyz" and `selectedSectionId` is "system". After landing, `selectedSectionId` is "execution", `search` is "", `pendingSectionId` is null and `loaded` is true.
2. `an unknown id never throws`. Before load: `openSettings("nope")` lands on the first section and leaves `pendingSectionId` null. After load: `openSettings("nope")` leaves the selection as it was, sends no GET and leaves `pendingSectionId` null.
3. `opening keeps the draft`. After load, with `setDraftField("system.name", "X")`, `openSettings("memory")` selects "memory" and leaves `draft` and `draftCount` as they were. `closeSettings()` keeps the draft. After the user selects "system" (`selectSection`), a reopen through `openSettings()` keeps the draft and leaves the selection on "system".
4. `while a read runs the last requested section wins and a call without an id keeps it`: during one held GET, `openSettings("memory")`, `openSettings("execution")` and `openSettings()` are called. After landing, `selectedSectionId` is "execution" and the GET count is 1.
5. `the boot load and a deep link share one GET`: `loadSnapshot()`, then `openSettings("execution")` in the same tick. `fetch` is called exactly once, with exactly one argument, `'/api/config'`. After both settle, `selectedSectionId` is "execution".
6. `a failed read is a status, never a loading flag left on`. A 503: `loading` is false, `loaded` false, `snapshot` null, `configRead.status` is "unavailable", `retryable` is true and `applyMessage` is "config GET failed: 503". A throw (`TypeError('network down')`): "unavailable" and "config GET error: TypeError: network down". A 401: "unauthorized" with `retryable` false.
7. `retryConfigRead after a failure reads again and recovers`: a second GET; `configRead.status` is "ready", `loaded` is true and the snapshot is the answer. With `loaded` already true, `retryConfigRead()` sends no GET.
8. `a snapshot that fails a check of section 4.2 is a failed read with no snapshot, and rendering the panel does not throw` (`it.each`, 17 rows, one per check). Each row starts from `snapshot()` with one change. It asserts `configRead.status` is "failed" (not "unavailable": a validator that throws is caught as a network error and would read "unavailable"), `snapshot` is null and `applyMessage` is "config GET failed: malformed snapshot". It then renders `<SettingsPanel />` with `open: true` without an error. Rows:
   - **8a** `config` is null
   - **8b** `section_count` is "3"
   - **8c** `config_path` is `{}`
   - **8d** `domain_order` is `{}`
   - **8e** `sections` is `{}`
   - **8f** a section is null
   - **8g** a section's `section_id` is 1
   - **8h** a section's `label` is null
   - **8i** a section's `domain` is 2
   - **8j** a section's `description` is `{}`
   - **8k** a section's `fields` is `{}`
   - **8l** a field is null
   - **8m** a field's `field_id` is 1
   - **8n** a field's `label` is `{}`
   - **8o** a field's `kind` is 3
   - **8p** an enum field's `enum_values` is `["INFO", 5]`
   - **8q** a field's `description` is `{}`
9. `a field whose kind is "str" is accepted`. The row copies `perception.vision_supervisor_strategy` (`src/probos/perception/__init__.py:147-150`). `configRead.status` is "ready". Rendered with `layout="wide"` in its section, it is a `textbox` named "Supervisor strategy" (the text branch).
10. `a 422 keeps only well-formed errors`. The body's `errors` are `[{loc: ['memory','max_episodes'], msg: 'Must be at least 1', type: 'x'}, {msg: 'no loc'}, {loc: 'memory', msg: 'x'}, {loc: ['a'], msg: 5}, null]`. `applyErrors` holds only the first. Rendering the panel on the Memory section shows "Must be at least 1" and does not throw. A body with no `errors` gives `[]`.
11. `an answer for a read that is no longer the latest never lands`. Read A is held. The store is reset with `setState({ loading: false, loaded: false, snapshot: null })`. Read B is started and answered with B's snapshot. Then A answers with a different `config_path`. The snapshot is B's and `configRead.observedAt` is B's.
12. `the save path's reads use the same validator`. After load, with a draft and `csrfFetchedAt: 0`, `applyDraft()`'s token read answers a malformed body. `applyMessage` is "Could not get a save token (config GET failed: malformed snapshot); nothing was saved. Press APPLY to try again.", no POST is sent and the snapshot is unchanged.
13. `opening another place closes a drafted Settings and keeps its draft`. Install the host on the real stores, as `hostPaths.ad1308s2.test.tsx:229` does. Settings is open with `draftCount: 2`. `useStore.setState({ crewManifestOpen: true })`. `open` is false, and `draft` and `draftCount` are as before. `openSettings()` reopens with `draftCount` 2.
14. `closing Settings closes the YAML view and keeps the draft` (S3-D15). After load, with `setDraftField("system.name", "X")` and `yamlOpen: true` (premise: `yamlOpen` is true and `open` is true), `closeSettings()` leaves `open` false, `yamlOpen` false and `draft` and `draftCount` as they were.

### 6.3 `ui/src/components/settings/__tests__/settingsLayout.ad1312s3.test.ts` (4; M3a)
1. `settingsLayout`: 390 and 767 are "stacked", 768 and 1023 are "single", and 1024 and 1440 are "wide".
2. `settingsRect`: with no Bridge, `{ top: 40, left: 0, right: 0, bottom: 0 }`. With the Bridge open, `right` is 380 at 800 and 1440 and 0 at 799. With the Bridge closed at 1440, `right` is 0.
3. `the layout follows the width Settings has beside the Bridge`: `settingsLayout(1440 - 380)` is "wide", `settingsLayout(1280 - 380)` is "single" and `settingsLayout(800 - 380)` is "stacked".
4. `stackedSidebarMaxHeight`: 844 gives 322, 1024 gives 394, and 300 gives 160 (the floor).

### 6.4 `ui/src/components/settings/__tests__/SettingsFields.ad1312s3.test.tsx` (8; M3a)
Renders `<SettingsMain layout=... />` and `<SettingsSidebar layout=... viewportHeight={844} />` over a seeded store, as `SettingsLabels.ad1202.test.tsx:106-114` seeds it.
1. `text and number fields are Inputs and parse as before`. `field-text-system.name` and `field-number-memory.max_episodes` each are one `INPUT` with `data-hxi-focus` and `style.minHeight` `24px`, named by their labels. Typing "42" sets the int draft to 42. "0.5" in a float sets 0.5. Clearing sets "". "abc" in a float input of `type="number"`: the empty value jsdom reports leaves "", as today.
2. `a bool field is a switch`. `getByRole('switch', { name: 'Consolidation' })` is `field-bool-memory.consolidation`, with `aria-checked` "true" and the text "ON". Space flips the draft to false (`aria-checked` "false", "OFF"), and focus stays on it. Disabled (Perception gating, `SettingsMain.tsx:308-318`): native `disabled`, `aria-disabled="true"` and `title` "Enable the Perception subsystem first.".
3. `an enum field is a wrapping group of Buttons`: `field-enum-system.log_level` has `style.flexWrap` `wrap`; each option has `style.minHeight` `24px`; `aria-pressed` follows the value; Enter on DEBUG selects it and keeps focus on it.
4. `readonly and secret rows are unchanged`: no `input`, `select`, `textarea` or `button` inside them, and the same text as today.
5. `layouts`. With `layout="wide"`, a row's `flexDirection` is `row`, its label cell is `240px` wide and the text Input's `width` is `320px`. With "single" and "stacked", the row's `flexDirection` is `column`, the text Input has `width: 100%` and `maxWidth: 320px`, and the number Input has `width: 100%` and `maxWidth: 180px`. The sidebar with "stacked" has `style.width` "", `maxHeight: 322px` and `overflowY` `auto`. With "single" and "wide" it is `280px` with no `maxHeight`. The main pane's padding is `16px` stacked and `20px 24px` otherwise.
6. `the section rows are Buttons and the search is an Input`. Each `settings-section-<id>` is a `button` named by its label. Only the selected one has `aria-current="true"`. Enter on a focused row selects it and focus stays on it. `getByRole('textbox', { name: 'Search settings' })` is `settings-search`, with its placeholder kept, and typing "memory" filters the rows. With a snapshot whose two sections have the domains `constructor` and `__proto__`, rendered once without `domain_order` and once with `domain_order: ['constructor', '__proto__']`, the sidebar renders without throwing, with the headings "CONSTRUCTOR" and "__PROTO__" and one `settings-section-<id>` under each (S3-D19).
7. `Perception's camera select is a Select`: `perception-camera-binding-select-<id>` has `data-hxi-focus` and `style.minHeight` `24px`, and is named "Camera for <id>". The props come from the fixture of `PerceptionLivePanel.cameraBindings.test.tsx`, with the table expanded.
8. `the custom sections sit inside one wrapper and the fields outside it`: for section `proactive`, `settings-custom-section` contains the Proactive status; for section `system`, no field row is inside a `settings-custom-section`.

### 6.5 `ui/src/components/settings/__tests__/SettingsLifecycle.ad1312s3.test.tsx` (14; M3b)
Renders, in one tree, a band stand-in (`<button id="hxi-nav-settings">Settings</button>` and `<button id="hxi-nav-crew">Crew</button>`) and `<SettingsPanel />` over the real stores. Settings is opened by focusing the stand-in and calling `openSettings()`. `window.innerWidth` is set per case and a `resize` event is dispatched.
1. `the rect clears the band and the side-by-side Bridge`. At 1440 with no Bridge: `top: 40px`, `left: 0px`, `right: 0px`, `bottom: 0px` and `zIndex` `30`. At 1440 with `bridgeOpen: true`, `right` is `380px`; at 790 it is `0px`. At 1280 with the Bridge, a text field's Input has `width: 100%` (single). At 1280 without it, `320px` (wide).
2. `opening moves focus into the panel`: `document.activeElement` is `settings-panel`, whose `tabIndex` is -1.
3. `with no draft, Close and Escape close and focus returns`. Escape inside the panel closes it, and focus is on the stand-in. Reopened, Close (`getByRole('button', { name: 'Close settings' })`, test id `settings-topbar-close`) closes it too. Opened a third time from a separate button `opener` that the case then removes from the document, Escape sends focus to `hxi-nav-settings`, and not to `hxi-nav-crew` (the fallback, `navFocusTarget('settings')`).
4. `the read status`. With `snapshot: null` and `configRead` unavailable, the "Settings resource" region holds a `status` reading "Settings: Unavailable. Retry the request." and a button "Retry Settings". No "Loading" text is in the panel. With `configRead` loading, the status reads "Settings: Loading.".
5. `with a draft, Close shows the strip and focuses Keep editing`. After `setDraftField` twice, Close shows `settings-close-confirm`, a group named "Discard 2 unsaved changes?". `document.activeElement` is "Keep editing", the panel is still open and `draftCount` is 2. **The repeated request (4.9 row 3):** the strip element is kept in a variable; Shift+Tab from Keep editing reaches Close (premise: `settings-topbar-close` is `document.activeElement`); Enter on Close again: exactly one `settings-close-confirm` is rendered, it is the same element as the kept one, and `document.activeElement` is still `settings-topbar-close`. With one draft the message is "Discard 1 unsaved change?".
6. `Keep editing hides the strip and puts focus on Close`: the strip is gone, `document.activeElement` is `settings-topbar-close` (not `body`), and the draft is kept.
7. `Discard and close discards, closes and returns focus`: `draftCount` is 0, the panel is gone, and `document.activeElement` is the stand-in.
8. `Escape asks and Escape answers`. With a draft, Escape on a field shows the strip and the panel stays open. Escape inside the strip hides it, focus is on Close and the panel is still open with the strip absent (the panel did not also hear the Escape).
9. `the YAML view is an inner layer`. Pressing VIEW YAML moves focus to `getByRole('button', { name: 'Close YAML' })`. Escape closes the YAML view only: the panel is open, no strip shows even with a draft, and focus is back on VIEW YAML. The same through "Open YAML editor", with focus back on `settings-open-yaml`. Close YAML by Enter: focus back on the opener.
10. `Retry keeps focus on the Settings region`. From a 503 status, with the retried GET held: Enter on "Retry Settings" makes `document.activeElement` the region named "Settings resource", while the read is held and after it lands. Once it lands, `settings-sidebar` is inside that region.
11. `the top bar wraps, and the strip never outlives its reason`:
    - The top bar container has `flexWrap` `wrap`. VIEW YAML, DISCARD and APPLY are buttons with `style.minHeight` `24px`, and DISCARD and APPLY are natively disabled without a draft.
    - With the strip shown, pressing DISCARD in the top bar removes the strip.
    - With the strip shown, a host close (`useSettingsStore.getState().closeSettings()`, which the host's close calls, `host.ts:138`) followed by `openSettings()` shows no strip, and `draftCount` is kept: the status bar reads "unsynced (2 drafts)" and the edited field's border is amber.
12. `DISCARD and a saved APPLY leave focus on the Settings region` (S3-D14). With a draft, DISCARD is focused (premise: it is `document.activeElement`); Enter: `draftCount` is 0, DISCARD is natively disabled, and `document.activeElement` is the region named "Settings resource". With a new draft, a fresh token (`csrfFetchedAt: Date.now()`), the POST answered 200 `{ restart_required: false }` and the post-save GET answered with the snapshot: APPLY is focused (premise), Enter, and once `draftCount` is 0 `document.activeElement` is the region.
13. `APPLY moves focus only when the save cleared the draft and focus had not moved to another control` (S3-D14). (a) The POST answers 422 with one well-formed error: after it settles, `applyStatus` is "rejected", `draftCount` is 1 and `document.activeElement` is still APPLY. (b) The POST is held; while it is held the user focuses `settings-search` (premise: it is `document.activeElement`); the POST then answers 200 `{ restart_required: true }`: `draftCount` is 0 and `document.activeElement` is still `settings-search`. (c) Fallen focus (the browser's case, X9): with a fresh token as in 6.5-12 and the POST held, APPLY is focused (premise) and pressed with Enter; while the POST is held, `(document.activeElement as HTMLElement).blur()` is called and the premise `document.activeElement === document.body` is asserted (jsdom keeps a focused button as `activeElement` until it is blurred, even when disabled); the POST then answers 200 `{ restart_required: true }`: `draftCount` is 0 and `document.activeElement` is the region named "Settings resource" (row C35).
14. `a close while the YAML view is open leaves no YAML view on reopen` (S3-D15). VIEW YAML is pressed (premise: Close YAML is `document.activeElement`); `closeSettings()` is called, as the host's close calls it; `openSettings()` reopens. No `settings-yaml-modal` is rendered, `yamlOpen` is false, `document.activeElement` is `settings-panel`, and Escape with no draft closes the panel.

### 6.6 `ui/src/layout/__tests__/presentationReset.ad1312s3.test.tsx` (5) and one case appended to `profile/__tests__/AgentProfilePanel.size.ad1308s3c.test.tsx` (M4)
1. `resetPresentation removes exactly the listed keys and their legacy key`. Seed `probos.room.size.v1`, `hxi_profile_panel_size`, `probos.bridge.pinned.v1`, `hxi_chat_history`, `probos.proactive.softDisable`, `probos.wardroom.mode` and `probos.room.size.v2` (a look-alike). The call returns 3, the first three keys are absent, and the other four are byte-identical. With only the Bridge key seeded it returns 1.
2. `a storage that throws, or none, never throws and still tells the listeners`: a storage whose `getItem` throws returns 0; `null` returns 0; a listener is called once in each case.
3. `listeners`: one is called once per reset, its unsubscribe stops it, and a throwing listener does not stop the next.
4. `the store unpins the Bridge in memory and writes nothing`: with `bridgePinned: true` and the key seeded, after the reset `bridgePinned` is false and `probos.bridge.pinned.v1` is absent.
5. (appended to `AgentProfilePanel.size.ad1308s3c.test.tsx`, after its last case, using its setup) `a presentation reset returns the room to its default size and writes the default`. Seeded `{ w: 600, h: 700 }`, mounted. After `resetPresentation()`, the room's rendered size is 420 × 580, and both `probos.room.size.v1` and `hxi_profile_panel_size` hold `{"w":420,"h":580}`.
6. `the Window layout control`:
   - Render `<SettingsSidebar />` over a seeded store. `settings-reset-layout` ("Reset window layout") shows the strip `settings-reset-confirm`, named by W6, with "Keep layout" focused.
   - The repeated request (4.9 row 10): the strip element is kept in a variable; Shift+Tab from Keep layout reaches `settings-reset-layout` (premise: it is `document.activeElement`); Enter on it again: exactly one `settings-reset-confirm` is rendered, it is the same element as the kept one, and `document.activeElement` is still `settings-reset-layout`. A Tab then returns to Keep layout (premise: it is `document.activeElement`), where the next bullet continues.
   - Keep layout removes nothing and puts focus on the Reset window layout button.
   - Pressing again, then Escape inside the strip, behaves as Keep layout.
   - Pressing again, then "Reset": the seeded keys of row 1 are removed as there, `settings-reset-note` reads "Window layout reset.", and focus is on the Reset window layout button.

### 6.7 `ui/src/components/profile/__tests__/WorkspaceFolder.settingsLink.ad1312s3.test.tsx` (2; M4)
1. `with code execution off, the hint links to Code Execution`: `getByRole('button', { name: 'Settings → Code Execution' })` exists inside `workspace-folder`, whose text still contains "disabled". With execution on, there is no such button.
2. `the link opens Settings on Code Execution`: with the real settings store and a stubbed `GET /api/config` (sections `system` and `execution`), pressing the link (Enter) leaves `open` true and `selectedSectionId` "execution".

### 6.8 Cases appended to existing files (M1, M3b)
1. (M1; `convertedAreas.guard.test.ts`, after its last case) `the Knowledge fields are scanned, and the shared import pattern names Input, Select and Range`: `KNOWLEDGE_FILES` scan clean; `importsSharedControl` is true for `import { Input } from '../ui/Input';`, `'./ui/Select'` and `'../ui/Range'`.
2. (M3b; the same file, after 6.8-1) `the Settings files are scanned and clean, and SettingsPanel is control-free`: `judge(CONVERTED, ALLOWLIST)` equals `{ violations: [], stale: [], ambiguous: [] }`, and `CONTROL_FREE` includes `settings/SettingsPanel.tsx`. Premise: a synthetic `<input>` added to a copy of the `SettingsMain` source is flagged.

**Total: 74 named cases and 80 runtime tests.** Named, by file: 8 + 30 + 4 + 8 + 14 + 5 + 2 = 71 in the **7 new files**, plus 3 appended (6.6-5, 6.8-1, 6.8-2). Runtime: the 74, plus the guard's `it.each` (`convertedAreas.guard.test.ts:154-156`), which runs one test per `CONVERTED` file that is not control-free: 2 more at M1 (the two Knowledge files) and 4 more at M3b (the five Settings files less the control-free `SettingsPanel.tsx`). By milestone (named / runtime): M1 9 / 11, M2 30 / 30, M3a 12 / 12, M3b 15 / 19, M4a 8 / 8. The first draft said 70 in 8 files: it counted 7 new files as 8 and left out the guard's dynamic rows (review round 1, F8); round 1's repairs add 6.2-14 and 6.5-12 to 6.5-14. The first answer estimated about 54; the 17 rows of 6.2-8 (one per check of 4.2) and the guard cases make up most of the difference. Round 2's repairs add sub-steps to existing cases (6.5-5's and 6.6-6's repeated request, 6.5-13 (c)) and no case, so the totals hold.

---

## 7. What jsdom proves and what only a browser proves

| Property | jsdom | Browser (section 9) |
|---|---|---|
| Settings clears the band and the Bridge | 6.3-2, 6.5-1 (the style) | E1 (`elementFromPoint` on the band; the panel's top at 40) |
| Nothing overflows; every control outside `settings-custom-section` is at least 24 × 24 (the custom panels' sizes are reported only: F191) | 6.1-2, 6.1-5, 6.1-7, 6.4-1 to 6.4-5 (style values only) | E1 (rects, three widths, every section; the stacked list's width) |
| Close with a draft asks; focus never falls to the page | 6.5-3 to 6.5-9, 6.5-12, 6.5-13 | E2 (a keyboard walk, DISCARD included; a browser APPLY would be a write, so APPLY's focus is jsdom only) |
| Closing Settings closes the YAML view | 6.2-14, 6.5-14 | none |
| A domain named like an `Object.prototype` member renders | 6.4-6 | none |
| A failed read is a status and Retry keeps focus | 6.2-6, 6.5-4, 6.5-10 | E3 |
| `openSettings(id)` from a real caller | 6.2-1 to 6.2-5, 6.7-2 | E4 |
| The reset removes only the listed keys | 6.6-1 to 6.6-6 | E5 (real `localStorage`) |
| No render error from a snapshot that fails a check of 4.2, or from a malformed 422 error | 6.2-8, 6.2-10 | the `browserErrors` assertion after every test |
| The draft survives a slot close | 6.2-13, 6.5-11 | none (the Captain's check, step 4) |

---

## 8. Hazards

| Class (where found) | S3 instance | Pinned by (section 14 rows) |
|---|---|---|
| A validator checks the array and not its members (S1a F170; S1b, S2 6.2-6) | The config snapshot's sections and fields, `domain_order`, `section_count`, `config_path`, descriptions (each rendered or indexed: `SettingsSidebar.tsx:13-16,72,122`, `SettingsMain.tsx:101,200-204,269,291`, `SettingsTopBar.tsx:172`); a 422's `errors` (`SettingsMain.tsx:244`); the save path's `_fetchSnapshot` | 6.2-8a to q, 6.2-10, 6.2-12 (B15 to B31, B33, B12, B13) |
| An inherited-property lookup by a server string (S1a F168: an inherited-property rank or department name) | The sidebar's grouping by `domain` (`SettingsSidebar.tsx:32-35,108-110`): `constructor` or `__proto__` passes the validator | 6.4-6 (C34; S3-D19) |
| Retained data and its projection (S2) | `readConfig` writes `configRead` and `snapshot`; the save path's reads replace only `snapshot` (`useSettingsStore.ts:228,262`) | S3-D16: `configRead` is the initial read's resource and nothing reads its data once loaded; 6.2-7's last sentence (B35). No writer is added |
| A validator stricter than the producer (S2 F189) | The live Perception section's kind `"str"` | 6.2-9 (no mutation; S3-D11) |
| A late answer for the previous read lands (S1b, S2) | Two reads when a store reset starts a second; the boot double GET | 6.2-5, 6.2-11 (B1, B2) |
| A hand-over consumed before its data (S2) | `openSettings(id)` before the snapshot; the last call wins | 6.2-1 to 6.2-4 (B3 to B6, B9 to B11) |
| A failed read shown as empty or loading (S2's "No notebooks yet.") | "Loading…" forever (`SettingsMain.tsx:231`) | 6.2-6, 6.5-4 (B7, B8) |
| A focused control that unmounts drops focus to the page (S2 section 4.3) | Retry; Keep editing; Discard and close; Close YAML; Keep layout and Reset; the Work-tab link; DISCARD and a saved APPLY, which disable themselves (4.9) | 6.5-3, 6.5-6 to 6.5-10, 6.5-12, 6.5-13, 6.6-6 (C9, C11, C14 to C19, C30 to C33, C35, D7); E4 supplies the Work-tab link's focus |
| A transient layer that outlives its container | `yamlOpen` left true by a close of Settings (4.9 row 15) | 6.2-14, 6.5-14 (B34; S3-D15) |
| An Escape heard twice (S3a's layers) | The strip's and the YAML view's Escape bubble to the panel's lifecycle | 6.5-8, 6.5-9 (C16, C19) |
| A pin that encodes the old rule | The host's draft exemption (P1 to P3) and the removed `settingsDraft` fixture members (P1, P6) | re-valued with the reason inline |
| A module-level cache outlives a test's store reset | `configReadInFlight` | joined only while `loading` (4.2); 6.2-11; B32 is an expected survivor |
| Fetch shape pinned by consumers | `fetch('/api/config')` with one argument (`LiveToolProgress.test.tsx:175`); fake `Response` objects (`SettingsPanel.test.tsx:97-104`) | the "expected unchanged" list of 5.5 |
| Hook order | `SettingsPanel`, `YamlModal` and `SettingsSidebar` return null when closed or unloaded | every hook above the early return (4.5, 4.6, 4.7) |
| `setState(getInitialState(), true)` (`escapeLayers.ad1308s3a.test.tsx:64`, `hostLifecycle.ad1308s3a.test.tsx:87`) | the new fields `configRead` and `pendingSectionId` | both have initial values (4.2) |
| A storage reset that undoes itself (`presentationState.ts:71-75`) | The legacy room key | 6.6-1 (D1) |
| A browser assertion satisfied by other text (S1b M4a) | E1 to E5 assert inside `settings-panel`, `[aria-label="Settings status"]`, `settings-reset-note` | section 9 |
| Documents: every number, "every", "only", "none" and absence has its command (S2's 17 of 20 review rounds) | sections 0, 3, 4.10, 12, 22 and 25 | section 25 |

---

## 9. The browser spec (`ui/e2e/ad1312s3-settings.spec.ts`)

**Config pair.** `ui/playwright.ad1312s3.config.ts` and `ui/vite.ad1312s3.config.ts` are cloned from S2's pair (`ui/playwright.ad1312s2.config.ts`, `ui/vite.ad1312s2.config.ts`) with:
- env `PROBOS_AD1312S3_PORT`, default **5221** (section 25, row 38), and its error text;
- `testMatch: 'ad1312s3-settings.spec.ts'` and `outputDir: './test-results/ad1312s3'`;
- the vite config name in `webServer.command`;
- projects `w390` (390x844), `w768` (768x1024) and `w1440` (1440x900): the measurement's three viewports (row M).

Every other setting is as S2's pair. Never the default `playwright.config.ts` (#2034 F56).

**Fixture.** `ui/e2e/fixtures/ad1312s3-config-snapshot.json`. Generate it with the measurement's Python (its section 10), plus one `import probos.perception` before the call, so the Perception section is registered as on a running vessel (`api.py:325,374` imports the router, and `routers/perception.py:29` imports the package, whose `__init__.py:202` inserts the section). It is expected to hold 14 sections and 107 fields: 89 static plus 18 (section 25, rows 12 and 15). Record the counts it holds. If the import fails in the build environment, return that as a finding; do not silently use 13 sections. `config` is trimmed as the measurement trimmed it, keeping the keys every field uses plus `perception`, `discovery` and `agentic_loop`, and `csrf_token` is "fixture".

**Setup.** Copy S2's spec setup, `ui/e2e/ad1312s2-knowledge.spec.ts`, in one piece:
- the imports (`:1-9`); `generation`, `telemetry` and `ezriProfile` (`:39-43`); `NARROW_BELOW` (`:45`);
- `assetPaths`, `missingDependencyFiles` and the warm-up `beforeAll` (`:67-125`); `wardChannels`, `emptyWorkPage` and `emptyHearing` (`:127-131`);
- `fixtures()` with its first-load entries (`:224-244`): 16 array elements that expand to **23 keys** (12 plain keys, a spread of 7 `status=…&limit=101` keys, a spread of 2 `limit=21` keys and 2 plain keys; the comment at `:221` says "the first 23 keys");
- `attachJson`, `reportOnly`, the hooks and `deliveredTo` (`:259-317`), and `rosterHolds` (`:318-320`), which `openApp` calls;
- `nav`, `navigateToggle`, `placeRoot`, `viewportWidth`, `isWide`, `bandItemId` and `focusIn` (`:322-328`); `openApp` and `openNavigate` (`:330-352`); `openFromBand` (`:354-368`); `tabUntilFocused` (`:398-411`); `reportBox` (`:417-424`).

Every helper the copied ones call is in the list: `openApp` reads `connected` and calls `rosterHolds`; `openFromBand` calls `placeRoot`, `isWide`, `openNavigate`, `bandItemId` and `focusIn`; `tabUntilFocused` writes `tabWalks` (`:280`); `isWide` reads `NARROW_BELOW`; the hooks read `generation`, `assetPaths` (with `depsDirectory` and `missingDependencyFiles`, `:82-125`), `fixtures`, `EZRI` and `KIRA` (section 25, row 47). `markNode` and `isMarked` (`:414-415`) are not copied.

Delete what is S2's own: the header comment (write S3's), the Records constants and bodies (`:133-222`), the keys after `:244`, the Knowledge locators (`:370-379`), `openNotebooksFromBridge` (`:381-396`) and the four tests. Set `Place = 'settings'` (`ROOT_TEST_ID` `settings-panel`). In `AppState`, keep `connected: boolean` and `agents: Map<string, { callsign: string }>` (read by `openApp` and `rosterHolds`), drop S2's Knowledge members, and add what the tests read through `window.__store` (`useStore.ts:4345`): `bridgePinned: boolean`, `bridgeOpen: boolean` and `openAgentProfile: (agentId: string) => void`. Add `GET /api/config` (the fixture), `GET /api/proactive/status` and `GET /api/connectors/scan-config` with the shapes the measurement served (its section 1), and `GET /api/connectors/m365/mail-folders` answered 401. Add any other read only from an entry of `evidence.deniedHttp`, by its exact key; this covers Perception's reads.

**Tests** (each asserts its anchor read was delivered; after every test, S2's assertions: `escapedHttp`, `escapedSockets` and `browserErrors` are `[]`, and no delivered or denied key is a write):

- **E1. `Settings sits below the band, fits the window, and every control outside the custom panels is at least 24 by 24`.** Anchor `GET /api/config`.
  - `openApp`, then `openFromBand(page, 'settings')`: `#hxi-nav-settings` at `w1440` (`isWide`), the Navigate list at `w390` and `w768`.
  - **Stacking:** at `w390` the `settings-sidebar` rect's width equals the panel's (within 1 px) and its top is above `settings-main`'s; at `w768` and `w1440` the sidebar is 280 px wide (within 1 px) and beside `settings-main`.
  - **Band:** the panel's `getBoundingClientRect()` is `{ top: 40, left: 0, right: innerWidth, bottom: innerHeight }`. `document.elementFromPoint` at the centre of the band control (`#hxi-nav-settings` wide, the Navigate toggle narrow) is that control or inside it. At narrow widths, a press on Navigate sets `aria-expanded="true"` while Settings stays open, and Escape closes the list. `settings-topbar-close` is in the viewport (`toBeInViewport`).
  - **Premises** (run once per width, before the walk): a `div` 100 px wider than the main pane, appended to `settings-main`, makes the overflow check report that pane; a 20 × 20 `button` appended to the panel is reported by the size check. Both are removed afterwards.
  - **Walk:** for each section of the fixture, press its `settings-section-<id>` (Enter on focus) and assert, inside `settings-panel`:
    - (a) `document.documentElement.scrollWidth <= clientWidth`, and the panel's and `settings-main`'s `scrollWidth <= clientWidth + 1`;
    - (b) the field rows rendered equal the section's fixture fields; the primary controls, one per interactive field (kinds other than `readonly` and `secret_present_only`), are the elements whose test id starts with `field-text-`, `field-number-`, `field-bool-` or `field-enum-` (an enum field counts once, by its group), and their count equals the section's interactive fields; and each `field-enum-<id>` group holds exactly as many `button`s as that field's `enum_values`. **Worked premise, the System section** (`section_registry.py:67-80`): 3 field rows (`system.name` text, `system.version` readonly, `system.log_level` enum of 6); 2 interactive fields, so 2 primary controls (`field-text-system.name` and the group `field-enum-system.log_level`); the group holds 6 buttons; so (c) sizes 7 controls in System's field rows (1 input and 6 options), besides the top bar's and the sidebar's;
    - (c) every `input, select, textarea, button` inside the panel but outside `settings-custom-section` has a rect at least 24 × 24, enum option buttons included.
  - Inside `settings-custom-section`, sizes are reported (`reportOnly`), never asserted (F191). An overflow there is asserted with (a) like everything else; if it fails, the Builder returns it as a finding.
  - Reported: the panel, sidebar, main pane, top bar and status bar rects; the controls scanned per section; the Tab count from the panel root to the first field.

- **E2. `the keyboard walk: Escape asks, Keep editing returns to Close, Discard and close returns to the band`.** Anchor `GET /api/config`.
  - Open Settings from the band by keyboard (focus on the band item or Navigate, then Enter). The panel root is focused (`toBeFocused`).
  - `tabUntilFocused` to the Memory section row, Enter. `tabUntilFocused` to the first text field, and type "X".
  - Escape: `settings-close-confirm` is visible and "Keep editing" is focused. Enter: the strip is gone and `settings-topbar-close` is focused (`toBeFocused` polls; nothing calls `focus()` between the press and the assertion).
  - Escape again; `tabUntilFocused` to "Discard and close"; Enter. The panel is gone, and focus is on `#hxi-nav-settings` at `w1440` or on the Navigate toggle at `w390` and `w768` (the list item that opened it is gone: S3a-D3).
  - Reopen: `settings-topbar-apply` is disabled and the status bar reads "in sync".
  - **DISCARD (S3-D14):** `tabUntilFocused` to the Memory section row, Enter; `tabUntilFocused` to the first text field and type "Y"; `tabUntilFocused(page, discard, { backwards: true })` to `settings-topbar-discard`; Enter. `[aria-label="Settings resource"]` is focused (`toBeFocused`), DISCARD is disabled and the status bar reads "in sync".
  - Reported: the Tab counts.

- **E3. `an open joins the held boot read, a refused read says so, and Retry recovers with focus kept`.** Anchor `GET /api/config`. The isolation awaits a fixture's answer before it fulfils the request and records the delivery after fulfilling it (`_helpers.ts:139,235-240`; section 25, row 48), so the boot read can be held:
  - Before `openApp`: `let release!: () => void; const gate = new Promise<void>(resolve => { release = resolve; }); let arrivals = 0;` and `answers.set('GET /api/config', async () => { arrivals += 1; await gate; return fixtureStatus(503, { error: 'unavailable' }); })`.
  - `openApp`; `expect.poll(() => arrivals).toBe(1)` (the boot read has arrived and is held). `openFromBand(page, 'settings')` while it is held. Inside `[aria-label="Settings status"]`: "Settings: Loading.". `arrivals` is still 1 and `deliveredTo('GET /api/config')` has 0 entries: the open joined the read in flight (S3-D10) instead of sending a second GET.
  - `release()`. Inside `[aria-label="Settings status"]`: "Settings: Unavailable. Retry the request." and a button "Retry Settings". The panel contains no "Loading". `deliveredTo('GET /api/config')` has exactly 1 entry, the 503.
  - `answers.set('GET /api/config', () => snapshot)` (the fixture). Focus "Retry Settings", Enter. `settings-sidebar` is visible, and `[aria-label="Settings resource"]` is focused (`toBeFocused`). `deliveredTo('GET /api/config')` has exactly 2 entries: the boot read (joined by the open) and the retry.

- **E4. `the Work tab's hint opens Settings on Code Execution`.** Anchor `GET /api/agent/<EZRI.id>/workspace`, answered `{ enabled: false, persistent: false, root: '', path: null, owner: null, exists: false, files: [], total_bytes: 0 }`.
  - `openApp`; `window.__store.getState().openAgentProfile(EZRI.id)`. Press the profile tab named "Work" (`AgentProfilePanel.tsx:37`), located by role and name as the existing profile specs locate tabs.
  - Focus "Settings → Code Execution" and press Enter. `settings-panel` is visible, the level-2 heading "Code Execution" is visible, and `settings-section-execution` has `aria-current="true"`. Focus is inside the panel (`focusIn`).

- **E5. `Reset window layout clears the two presentation preferences and nothing else`.** Anchor `GET /api/config`.
  - Before load (`addInitScript`), seed `probos.room.size.v1` and `hxi_profile_panel_size` to `{"w":600,"h":700}`, `probos.bridge.pinned.v1` to `true`, `hxi_chat_history` to `"[]"`, `probos.proactive.softDisable` to `"1"` and `probos.wardroom.mode` to `"docked"`.
  - Premise: `window.__store.getState().bridgePinned` is true.
  - Open Settings and press "Reset window layout": the strip shows W6, and "Keep layout" is focused. Press "Reset". `settings-reset-note` reads "Window layout reset.", and "Reset window layout" is focused.
  - Afterwards: `bridgePinned` is false and `probos.bridge.pinned.v1` is absent. Both room keys hold `{"w":420,"h":580}`, written back by the room component's effect: the seeded size differs from the default, so the reset changes the room's size state and its `[size]` effect runs (S3-D12; in a session that never stored a size the keys would stay removed). The other three keys are byte-identical.

Expected: 5 tests in 3 projects, 15 runs. Screenshots are not committed. The spec's header says that Chromium runs against Vite's development modules, not a production build.

---

## 10. Proof that nothing else moved

**On screen:**
- Settings' position (below the band; beside an open Bridge at 800 px and up) and its narrow layouts.
- The switches, the wrapping enum groups, the section rows as buttons, the 24 px controls (outside the custom panels) and the read status.
- The confirm strip, the YAML view's named close and the Window layout block.
- The Work tab's link.
- The Bridge's six fields, which look the same: the primitives keep the caller's style, and those fields already have the height floor (`BridgeEnvironmentFeed.ad1202.test.tsx:544` pins `minHeight` `24px` on all six today; no test pins their `minWidth`, section 25 row 66; the new width floor changes only a field narrower than 24 px, and their widths were not measured). Knowledge's two inputs **gain** the 24 px height floor: their `inputStyle` (`FilterRail.tsx:30-40`) has none today, so they may grow a few pixels taller.

Nothing else.

**Unchanged, and shown by:** the 5.5 list; `ad1202` (Settings' names at four widths: `ad1202-bridge-shell.spec.ts:456-505`); `ad1308s2b` (the band: `:386,392,403` list the band's items and do not open Settings); `ad1308s3a`, `ad1308s3c` and S2's spec (Knowledge).

---

## 11. What does not change (do not build)

- `ConnectorsSection.tsx`, `ProactiveStatusSection.tsx` (F191), Personnel's files (S4) and `FullSystem.tsx`.
- `Button.tsx`, `IconButton.tsx`, `Toggle.tsx`, `Field.tsx`, `useField.ts`, `tokens.ts`, `overlay.ts`, `ResourceStatus.tsx`, `resourceState.ts` and `navAnchors.ts`: consumed unchanged.
- `applyDraft`'s rules (BF-999, BF-1000; F197 is filed, S3-D20), `discardDraft`, `setDraftField`, `selectSection`, `openYaml` and `closeYaml`. The top bar wraps the DISCARD and APPLY presses for focus only (S3-D14).
- `shipDestinations.ts`, `deepLinkView.ts` and `stations.tsx`: their calls without an argument still match.
- `BridgePanel.tsx`, `ShipNav.tsx` and `recordsRect.ts` (F194).
- BF-300's camera padding (`SettingsTopBar.tsx:30`) stays (X6).
- Every backend file (the Tools copy is F193; Perception's kind is F196), `desktop/`, every existing Playwright config and spec, and `e2e/_helpers.ts`.
- No storage key, route, destination kind, dependency or CSS file.

---

## 12. Data honesty

- Settings shows what `GET /api/config` returned, after the checks of section 4.2. A snapshot that fails the checks of section 4.2 is a failed read ("Settings: Request failed. Retry the request."), never a crash or a partial render. `secret_present`, `domain_counts` and `csrf_token` are not checked; they are read through `?.` or `??` (S3-D11).
- The draft lives in memory only. It survives closing Settings and opening other places, but not a reload (F192), and a saved APPLY clears edits typed while it was outstanding (F197). The strip's count is the number of changed fields.
- "Disabled" can appear only if the router sends an `availability` envelope, which `/api/config` does not (`routers/config.py:231-248`). So a refused read reads "Unavailable", "Access denied" or "Request failed".
- The reset removes `probos.room.size.v1`, `hxi_profile_panel_size` and `probos.bridge.pinned.v1` when present. When the reset changes the room component's size state, it then writes the default size back to the first two; otherwise they stay removed (S3-D12). Nothing else is touched.
- The field counts in this contract are the static registry's (89 in 13 sections, measured), plus the Perception section's 18. The 107 on a running vessel is computed, not measured (section 25, rows 12 to 16).
- The browser tests use a fixtured server.

---

## 13. Milestones (each a bounded Builder delegation, at most about 150 tool calls)

Run the UI build and test commands (`npm ci`, `npx vitest`, `npx tsc -b`, `npm run build`, Playwright) from `ui/` in the build worktree. Run M0, every `git` command and every script (`scripts/…`, the fixture's Python) from the build worktree root: the paths in section 25, in section 18's commands, in section 17's ledger step and in section 21's `git grep` are relative to that root (from `ui/`, the pathspec `ui` would select `ui/ui`, which matches nothing: section 25, row 74). Never use `D:\ProbOS\ui`, never `--outDir`, and never the default `playwright.config.ts` (#2034 F56). Run `npm ci` and Playwright only when the orchestrator says the host is free. The orchestrator runs each browser config one at a time through its host-check wrapper. Run `npx tsc -b` after every milestone; it does not check `ui/e2e/`.

| M | Builds | Focused gate: `npx vitest run <files>`, then `npx tsc -b` | Cases | Browser |
|---|---|---|---|---|
| M0 | nothing | From the build worktree root, re-run section 25's commands at the build base. **Stop conditions:** the code-state rows (every row not tagged *snapshot* or *provenance*) and the footprint check, run from the build worktree root: `git diff --stat 36026cb14 HEAD -- ui` may list no file of S3's footprint (the header's Scope row and 5.5). On a failure, stop and return the drift. **Not stop conditions** (re-run them and report what differs): the snapshot rows (36, 37, 40, 41, 70 and 82: GitHub state as of the draft) and the provenance rows (1, M, 43 and 74: the draft's HEAD, the measurement's report, the web searches and the working-directory demonstration on the draft's HEAD). | 0 | none |
| M1 | Section 1 | `src/components/ui/__tests__/formPrimitives.ad1312s3.test.tsx`, `src/components/ui/__tests__/convertedAreas.guard.test.ts`, `src/components/bridge/__tests__/BridgeEnvironmentFeed.ad1202.test.tsx`, `src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx`, `src/__tests__/BridgeEnvironment.test.tsx`, `src/components/knowledge/__tests__/FilterRail.ad1312s2.test.tsx`, `src/__tests__/KnowledgeBrowserPanel.search.ad1312s2.test.tsx`, `src/__tests__/KnowledgeBrowserPanel.notebooks.ad1312s2.test.tsx`, `src/__tests__/Ad562KnowledgeBrowserPanel.test.tsx` | 9 named / 11 runtime | none |
| M2 | Section 2 | `src/store/__tests__/settingsStore.ad1312s3.test.ts`; the whole `src/store` directory; `src/navigation/__tests__/host.ad1308s2.test.ts`, `hostPaths.ad1308s2.test.tsx`, `host.pin.ad1308s3e.test.ts`, `hostLifecycle.ad1308s3a.test.tsx`, `shipDestinations.ad1308s2b.test.ts`, `canvasMiss.ad1308s2c.test.ts`; `src/deepLinkView.test.ts`; `src/__tests__/liveToolProgress.shells.test.tsx`; `src/components/profile/__tests__/LiveToolProgress.test.tsx`; `src/components/capability/__tests__/ApprovalWave.test.tsx`; `src/components/settings/__tests__/SettingsPanel.test.tsx`, `SettingsLabels.ad1202.test.tsx`, `ProactiveSection.test.tsx`, `PerceptionParentChild.test.tsx`; `src/components/settings/sections/__tests__/PerceptionLivePanel.modeSection.test.tsx`. With these, the list holds all 12 test files that name `draftCount` or `settingsDraft` (section 25, row 45) | 30 | none |
| M3a | Section 3a | `src/components/settings/__tests__/settingsLayout.ad1312s3.test.ts`, `SettingsFields.ad1312s3.test.tsx`; every file under `src/components/settings`; `src/__tests__/PerceptionLivePanel.sourceBindings.test.tsx`; `src/components/perception/__tests__/CameraLiveIndicator.perAgent.test.tsx`; the M2 store files | 12 | none |
| M3b | Section 3b | `src/components/settings/__tests__/SettingsLifecycle.ad1312s3.test.tsx`; the guard; the M3a list; `src/components/shell/__tests__/escapeLayers.ad1308s3a.test.tsx`, `navAnchors.ad1308s3a.test.tsx`, `ShipNav.ad1308s2b.test.tsx`; `src/navigation/__tests__/hostLifecycle.ad1308s3a.test.tsx`; `src/store/__tests__/useSettingsStore.bf999.test.tsx`, `useSettingsStore.bf1000.test.tsx` | 15 named / 19 runtime | none |
| M4a | 4.7, 4.8 | `src/layout/__tests__/presentationReset.ad1312s3.test.tsx`, `presentationState.ad1308s3c.test.ts`, `presentationState.pin.ad1308s3e.test.ts`; `src/components/profile/__tests__/AgentProfilePanel.size.ad1308s3c.test.tsx`, `WorkspaceFolder.test.tsx`, `WorkspaceFolder.settingsLink.ad1312s3.test.tsx`; `src/__tests__/AgentProfilePanel.ad1074a.test.tsx`; `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`; the M3b list | 8 | none |
| M4b | section 9 | The S3 spec: 5 tests × 3 projects = 15 runs. Then, one at a time: `ad1202` (Settings' names), `ad1308s2b` (the band) and S2's spec (Knowledge's two inputs). Record each config's passed/failed counts, from the run, not from this contract. | 0 | about 2 min for S3, plus the three |
| M4c | section 14, docs | First the manifest: every row's anchor checked against the built file, `old` counted (it must occur exactly once) and `new` recorded. Then the campaign of record. Then `npm run build` into the build worktree's `ui/dist` only, and section 17. | 0 | the browser rows of section 14 |

**Order:** M0, M1, M2, M3a, M3b, M4a, M4b, M4c. M3a needs M2's `configRead` only in the panel (M3b), so M3a depends on M2 only for the store files it runs. M3b needs M3a's props. M4b needs everything.

**Final consolidated run** (the orchestrator, once, on the frozen candidate): `npx vitest run` over the seven new files and every file the M1 to M4a lists name (it runs the 80 new runtime tests); then `npx tsc -b`.

---

## 14. Mutation table: exact edits (written now; run once against the final tree; that run is the campaign of record)

**Rules.**
1. Each row is one edit of one file: the anchor (one line, quoted from section 4, or from the base file for an unchanged line), `old` (a substring of that line), `new`, and the case or browser test that must fail. Before the first row, M4c checks each anchor against the built file and counts `old`, which must occur exactly once in the file. A row whose built line departs from section 4 gets its anchor re-derived and the departure recorded in section 28. A row is never skipped.
2. Each part's distinct command runs its baseline first, and the baseline must pass. The restored file is compared with the original after every row.
3. Each kill is confirmed by the **name of the failing test**, which must be the row's case.
4. The campaign records the base tree and each mutated file's sha256, and lists which rows to rerun if a file differs. A Builder whose files match does not repeat it.
5. Probe ids are qualified by part: S3A, S3B, S3C, S3D and S3E (browser).

**Survivors.** Three classes are possible, and each is handled as follows:
- **(1) Equivalent:** the mutant cannot change behaviour. Record it with the evidence.
- **(2) Missing pin:** add a new case **appended at the end of its test file**, numbered after that file's last case so the existing numbers hold, and rerun the row against it.
- **(3) Killed only by a wider selection of existing tests:** record it under "Not pins" with the killing test and its file. No new case.

**Expected survivors:** B32 (class 1: a stale `configReadInFlight` is never joined, because the join requires `loading`, and every settle sets `loading` false). Any other survivor is classified as above. **Re-derived after review round 1:** each repaired row (A5 and A7 now meet hostile `minHeight`, `minWidth` and `boxSizing` in 6.1-5 and 6.1-7; B6 is killed by 6.2-1, which starts unloaded and asserts `pendingSectionId` null after landing; E3 is killed by E1's stacked-width assertion at `w390`) and each new row (A10 to A12, B34, B35, C30 to C34, E7) names a case that asserts the very value its mutant changes, so B32 stays the only expected survivor. **Added after review round 2:** C35 (the `body` term of APPLY's `dropped` test), killed by 6.5-13 (c), the one case whose premise is `document.activeElement === document.body`; 6.5-12 and 6.5-13 (a) and (b) reach only the APPLY branch, because jsdom keeps a disabled element as `activeElement` (X9).

**Part commands** (from `ui/`):
- S3A: `npx vitest run src/components/ui/__tests__/formPrimitives.ad1312s3.test.tsx src/components/ui/__tests__/convertedAreas.guard.test.ts`
- S3B: `npx vitest run src/store/__tests__/settingsStore.ad1312s3.test.ts src/navigation/__tests__/host.ad1308s2.test.ts src/navigation/__tests__/hostPaths.ad1308s2.test.tsx`
- S3C: `npx vitest run src/components/settings/__tests__/settingsLayout.ad1312s3.test.ts src/components/settings/__tests__/SettingsFields.ad1312s3.test.tsx src/components/settings/__tests__/SettingsLifecycle.ad1312s3.test.tsx src/components/ui/__tests__/convertedAreas.guard.test.ts`
- S3D: `npx vitest run src/layout/__tests__/presentationReset.ad1312s3.test.tsx src/components/profile/__tests__/AgentProfilePanel.size.ad1308s3c.test.tsx src/components/profile/__tests__/WorkspaceFolder.settingsLink.ad1312s3.test.tsx`
- S3E: the whole S3 spec at all three projects, per row.

| # | File | Anchor line (verbatim, trimmed) | `old` | `new` | Must fail |
|---|---|---|---|---|---|
| A1 | `components/ui/Input.tsx` | `style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}` | `...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget` | `...FIELD_DEFAULTS, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget, ...style` | 6.1-2 |
| A2 | `components/ui/Input.tsx` | `export const FIELD_DEFAULTS: React.CSSProperties = { maxWidth: '100%' };` | `{ maxWidth: '100%' }` | `{}` | 6.1-2 |
| A3 | `components/ui/Input.tsx` | `type={type}` | `type={type}` | `type="text"` | 6.1-3 |
| A4 | `components/ui/Input.tsx` | `data-hxi-focus=""` | `data-hxi-focus=""` | `data-hxi-focus={undefined}` | 6.1-1 |
| A5 | `components/ui/Select.tsx` | as A1 | as A1 | as A1 | 6.1-5 |
| A6 | `components/ui/Range.tsx` | `type="range"` | `type="range"` | `type={(rest as { type?: string }).type ?? 'range'}` | 6.1-6 |
| A7 | `components/ui/Range.tsx` | as A1 | as A1 | as A1 | 6.1-7 |
| A8 | `components/bridge/BridgeEnvironment.tsx` | `<Range {...volumeControl}` (the line as built) | `<Range {...volumeControl}` | `<input {...volumeControl} type="range"` | guard "the seven Bridge files scan clean with exactly zero field entries" (P5) |
| A9 | `components/knowledge/FilterRail.tsx` | `<Input {...control} data-testid={`filter-${field}`}` (as built) | `<Input {...control}` | `<input {...control}` | 6.8-1 |
| A10 | `components/ui/Input.tsx` | as A1 | `minWidth: size.minTarget, ` | `` | 6.1-2 |
| A11 | `components/ui/Select.tsx` | as A1 | `minWidth: size.minTarget, ` | `` | 6.1-5 |
| A12 | `components/ui/Range.tsx` | as A1 | `minWidth: size.minTarget, ` | `` | 6.1-7 |
| B1 | `store/useSettingsStore.ts` | `if (get().loading && configReadInFlight !== null) return configReadInFlight;` | `get().loading && configReadInFlight !== null` | `false` | 6.2-5 |
| B2 | same | `if (seq !== configReadSeq) return;` | `seq !== configReadSeq` | `false` | 6.2-11 |
| B3 | same | `const requested = pending !== null && snapshot.sections.some(s => s.section_id === pending) ? pending : null;` | `pending !== null && snapshot.sections.some(s => s.section_id === pending) ? pending : null` | `pending` | 6.2-2 |
| B4 | same | `selectedSectionId: requested ?? (snapshot.sections[0]?.section_id ?? 'system'),` | `requested ?? (snapshot.sections[0]?.section_id ?? 'system')` | `snapshot.sections[0]?.section_id ?? 'system'` | 6.2-1 |
| B5 | same | `...(requested !== null ? { search: '' } : {}),` | `requested !== null ? { search: '' } : {}` | `{}` | 6.2-1 |
| B6 | same | `pendingSectionId: null, // AD-1312 S3-D10: answered, whether or not the section was known` | `pendingSectionId: null, // AD-1312 S3-D10: answered` | `pendingSectionId: get().pendingSectionId, // AD-1312 S3-D10: answered` | 6.2-1 |
| B7 | same | `next = failedResource(get().configRead, 'unavailable');` | `'unavailable'` | `'failed'` | 6.2-6 |
| B8 | same | `` if (next.status !== 'ready') message = resp.ok ? 'config GET failed: malformed snapshot' : `config GET failed: ${resp.status}`; `` | `` 'config GET failed: malformed snapshot' : `config GET failed: ${resp.status}` `` | `'config GET failed: malformed snapshot' : 'config GET failed'` | 6.2-6 |
| B9 | same | `set({ open: true, openedAt: Date.now(), ...(sectionId !== undefined ? { pendingSectionId: sectionId } : {}) });` | `sectionId !== undefined ? { pendingSectionId: sectionId } : {}` | `{ pendingSectionId: sectionId ?? null }` | 6.2-4 |
| B10 | same | `if (get().loaded) {` | `if (get().loaded) {` | `if (get().loaded) { set({ draft: {}, draftCount: 0 });` | 6.2-3 |
| B11 | same | `set(known ? { selectedSectionId: pending, search: '', pendingSectionId: null } : { pendingSectionId: null });` | `set(known ?` | `set(true ?` | 6.2-2 |
| B12 | same | `return isConfigSnapshot(body) ? body : 'config GET failed: malformed snapshot';` | `isConfigSnapshot(body)` | `true` | 6.2-12 |
| B13 | same | `return errors.filter((error): error is ApplyError => isRecord(error) && Array.isArray(error.loc) && typeof error.msg === 'string');` | `Array.isArray(error.loc) && typeof error.msg === 'string'` | `true` | 6.2-10 |
| B14 | `navigation/host.ts` | `if (surface === opened[0] \|\| !isOpen(next, surface)) continue;` | `!isOpen(next, surface)) continue;` | `!isOpen(next, surface) \|\| surface === 'settings') continue;` (Settings is never closed by the slot rule; S3-D17) | 6.2-13; P1 to P3; 6.1-8 (`host.ad1308s2.test.ts:123-126`, unchanged: a clean Settings closes when Conversations opens) |
| B15 | `store/useSettingsStore.ts` | `if (!isRecord(payload) \|\| !isRecord(payload.config)) return false;` | ` \|\| !isRecord(payload.config)` | `` | 6.2-8a |
| B16 | same | `if (typeof payload.section_count !== 'number') return false;` | `typeof payload.section_count !== 'number'` | `false` | 6.2-8b |
| B17 | same | `if (!optionalString(payload.config_path)) return false;` | `!optionalString(payload.config_path)` | `false` | 6.2-8c |
| B18 | same | `if (payload.domain_order !== undefined && !isStringArray(payload.domain_order)) return false;` | `payload.domain_order !== undefined && !isStringArray(payload.domain_order)` | `false` | 6.2-8d |
| B19 | same | `return Array.isArray(payload.sections) && payload.sections.every(isSectionDescriptor);` | `Array.isArray(payload.sections) && ` | `` | 6.2-8e |
| B20 | same | `if (!isRecord(section)) return false;` | `!isRecord(section)` | `false` | 6.2-8f |
| B21 | same | `if (typeof section.section_id !== 'string') return false;` | `typeof section.section_id !== 'string'` | `false` | 6.2-8g |
| B22 | same | `if (typeof section.label !== 'string') return false;` | `typeof section.label !== 'string'` | `false` | 6.2-8h |
| B23 | same | `if (typeof section.domain !== 'string') return false;` | `typeof section.domain !== 'string'` | `false` | 6.2-8i |
| B24 | same | `if (!optionalString(section.description)) return false;` | `!optionalString(section.description)` | `false` | 6.2-8j |
| B25 | same | `return Array.isArray(section.fields) && section.fields.every(isFieldDescriptor);` | `Array.isArray(section.fields) && ` | `` | 6.2-8k |
| B26 | same | `if (!isRecord(field)) return false;` | `!isRecord(field)` | `false` | 6.2-8l |
| B27 | same | `if (typeof field.field_id !== 'string') return false;` | `typeof field.field_id !== 'string'` | `false` | 6.2-8m |
| B28 | same | `if (typeof field.label !== 'string') return false;` | `typeof field.label !== 'string'` | `false` | 6.2-8n |
| B29 | same | `if (typeof field.kind !== 'string') return false;` | `typeof field.kind !== 'string'` | `false` | 6.2-8o |
| B30 | same | `if (field.kind === 'enum' && !isStringArray(field.enum_values)) return false;` | `field.kind === 'enum' && !isStringArray(field.enum_values)` | `false` | 6.2-8p |
| B31 | same | `return Array.isArray(value) && value.every(item => typeof item === 'string');` | ` && value.every(item => typeof item === 'string')` | `` | 6.2-8p |
| B32 | same | `if (configReadInFlight === run) configReadInFlight = null;` | `if (configReadInFlight === run) configReadInFlight = null;` | `` | **expected survivor** (class 1) |
| B33 | same | `return optionalString(field.description);` | `optionalString(field.description)` | `true` | 6.2-8q |
| B34 | same | `closeSettings: () => set({ open: false, yamlOpen: false }),` | `, yamlOpen: false` | `` | 6.2-14 |
| B35 | same | `if (get().loaded) return;` (in `loadSnapshot`) | `if (get().loaded) return;` | `if (false) return;` | 6.2-7 |
| C1 | `components/settings/settingsLayout.ts` | `const right = bridgeOpen && viewportWidth >= BRIDGE_SIDE_BY_SIDE_MIN_WIDTH ? SETTINGS_BRIDGE_WIDTH : 0;` | `viewportWidth >= BRIDGE_SIDE_BY_SIDE_MIN_WIDTH` | `viewportWidth > BRIDGE_SIDE_BY_SIDE_MIN_WIDTH` | 6.3-2 |
| C2 | same | same line | `bridgeOpen && ` | `` | 6.3-2 |
| C3 | same | `return { top: TOP_BAND_BOTTOM, left: 0, right, bottom: 0 };` | `top: TOP_BAND_BOTTOM` | `top: 0` | 6.3-2, 6.5-1 |
| C4 | same | `if (panelWidth < SETTINGS_STACK_BELOW) return 'stacked';` | `panelWidth < SETTINGS_STACK_BELOW` | `panelWidth <= SETTINGS_STACK_BELOW` | 6.3-1 |
| C5 | same | `return panelWidth < SETTINGS_WIDE_MIN ? 'single' : 'wide';` | `panelWidth < SETTINGS_WIDE_MIN` | `panelWidth <= SETTINGS_WIDE_MIN` | 6.3-1 |
| C6 | same | `return Math.max(160, Math.round(0.4 * (viewportHeight - TOP_BAND_BOTTOM)));` | `Math.max(160, ` | `Math.max(0, ` | 6.3-4 |
| C7 | `components/settings/SettingsPanel.tsx` | `const layout = settingsLayout(viewport.w - rect.right);` | `viewport.w - rect.right` | `viewport.w` | 6.5-1 |
| C8 | same | `if (useSettingsStore.getState().draftCount > 0) setConfirming(true);` | `getState().draftCount > 0` | `getState().draftCount > 99` | 6.5-5 |
| C9 | same | `const keepEditing = (): void => { closeButtonRef.current?.focus(); setConfirming(false); };` | `closeButtonRef.current?.focus(); ` | `` | 6.5-6 |
| C10 | same | `const discardAndClose = (): void => { setConfirming(false); discardDraft(); closeSettings(); };` | `discardDraft(); ` | `` | 6.5-7 |
| C11 | same | `const retry = (): void => { regionRef.current?.focus(); void retryConfigRead(); };` | `regionRef.current?.focus(); ` | `` | 6.5-10 |
| C12 | same | `const showConfirm = confirming && draftCount > 0;` | `confirming && draftCount > 0` | `confirming` | 6.5-11 |
| C13 | same | `useEffect(() => { if (!open) setConfirming(false); }, [open]);` | `if (!open) setConfirming(false);` | `` | 6.5-11 |
| C14 | same | `fallbackFocus: () => navFocusTarget('settings'),` | `navFocusTarget('settings')` | `navFocusTarget('crew')` | 6.5-3 |
| C15 | `components/settings/SettingsConfirmStrip.tsx` | `useLayoutEffect(() => { cancelRef.current?.focus(); }, []);` | `cancelRef.current?.focus();` | `` | 6.5-5 |
| C16 | same | `event.preventDefault();` | `event.preventDefault();` | `` | 6.5-8 |
| C17 | `components/settings/SettingsTopBar.tsx` | `closeYamlRef.current?.focus();` | `closeYamlRef.current?.focus();` | `` | 6.5-9 |
| C18 | same | `useFocusReturnOnClose(yamlOpen, () => openerRef.current);` | `() => openerRef.current` | `() => null` | 6.5-9 |
| C19 | same | `event.preventDefault();` (in `onYamlKeyDown`; the file's only one) | `event.preventDefault();` | `` | 6.5-9 |
| C20 | same | `flexWrap: 'wrap',` (the top bar container; the file's only one) | `flexWrap: 'wrap',` | `` | 6.5-11 |
| C21 | same | `onClick={onRequestClose}` (the Close IconButton, as built) | `onClick={onRequestClose}` | `onClick={() => useSettingsStore.getState().closeSettings()}` | 6.5-5 |
| C22 | `components/settings/SettingsMain.tsx` | `checked={Boolean(value)}` | `checked={Boolean(value)}` | `checked={!value}` | 6.4-2 |
| C23 | same | `style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}` (as built, on the enum group) | `flexWrap: 'wrap', ` | `` | 6.4-3 |
| C24 | same | `const oneColumn = layout !== 'wide';` | `layout !== 'wide'` | `layout === 'stacked'` | 6.4-5 |
| C25 | same | the text Input's style line, containing `maxWidth: 320` | `maxWidth: 320` | `maxWidth: 'none'` | 6.4-5 |
| C26 | same | ``<Input data-testid={`field-text-${field.field_id}`}`` | ``<Input data-testid={`field-text-`` | ``<input data-testid={`field-text-`` | 6.8-2 |
| C27 | `components/settings/SettingsSidebar.tsx` | `aria-current={active ? 'true' : undefined}` | `active ? 'true' : undefined` | `undefined` | 6.4-6 |
| C28 | same | `width: stacked ? undefined : 280,` | `stacked ? undefined : 280` | `280` | 6.4-5 |
| C29 | same | `maxHeight: stacked ? stackedSidebarMaxHeight(viewportHeight) : undefined,` | `stacked ? stackedSidebarMaxHeight(viewportHeight) : undefined` | `undefined` | 6.4-5 |
| C30 | `components/settings/SettingsTopBar.tsx` | `const discard = (): void => { focusSinkRef.current?.focus(); discardDraft(); };` | `{ focusSinkRef.current?.focus(); discardDraft(); }` | `{ discardDraft(); }` | 6.5-12 |
| C31 | same | `if (useSettingsStore.getState().draftCount === 0 && dropped) focusSinkRef.current?.focus();` | `dropped) focusSinkRef.current?.focus();` | `dropped) void 0;` | 6.5-12 |
| C32 | same | same line | `useSettingsStore.getState().draftCount === 0 && ` | `` | 6.5-13 (a) |
| C33 | same | same line | ` && dropped)` | `)` | 6.5-13 (b) |
| C34 | `components/settings/SettingsSidebar.tsx` | `const byDomain: Record<string, SectionDescriptorDTO[]> = Object.create(null);` | `Object.create(null)` | `{}` | 6.4-6 |
| C35 | `components/settings/SettingsTopBar.tsx` | `const dropped = active === null \|\| active === document.body \|\| active === applyRef.current;` | ` \|\| active === document.body` | `` | 6.5-13 (c) |
| D1 | `layout/presentationState.ts` | `for (const key of [spec.key, spec.legacyKey]) {` | `[spec.key, spec.legacyKey]` | `[spec.key]` | 6.6-1 |
| D2 | same | `if (store.getItem(key) === null) continue;` | `if (store.getItem(key) === null) continue;` | `` | 6.6-1 |
| D3 | same | `for (const spec of PRESENTATION_KEYS) {` | `const spec of PRESENTATION_KEYS` | `const spec of [BRIDGE_PINNED]` | 6.6-1 |
| D4 | same | `return () => { resetListeners.delete(listener); };` | `resetListeners.delete(listener);` | `` | 6.6-3 |
| D5 | `store/useStore.ts` | `onPresentationReset(() => useStore.setState({ bridgePinned: false }));` | `bridgePinned: false` | `bridgePinned: true` | 6.6-4 |
| D6 | `components/profile/AgentProfilePanel.tsx` | `useEffect(() => onPresentationReset(() => setSize(ROOM_SIZE.fallback)), []);` | `setSize(ROOM_SIZE.fallback)` | `undefined` | 6.6-5 |
| D7 | `components/settings/SettingsSidebar.tsx` | `const doReset = (): void => { resetPresentation(); resetRef.current?.focus(); setConfirmReset(false); setResetNote(RESET_DONE); };` | `resetPresentation(); resetRef.current?.focus(); ` | `resetPresentation(); ` | 6.6-6 |
| D8 | same | same line | `resetPresentation(); ` (it occurs once in the file: the import has no call) | `` | 6.6-6 |
| D9 | `components/profile/WorkspaceFolder.tsx` | the link's `onClick` line containing `openSettings(CODE_EXECUTION_SECTION)` | `openSettings(CODE_EXECUTION_SECTION)` | `openSettings()` | 6.7-2 |
| D10 | same | `const CODE_EXECUTION_SECTION = 'execution';` | `'execution'` | `'tools'` | 6.7-2 |
| E1 | `components/settings/settingsLayout.ts` | as C3 | as C3 | as C3 | browser E1 (all three projects) |
| E2 | `components/settings/SettingsMain.tsx` | as C24 | as C24 | as C24 | browser E1 (`w768`) |
| E3 | `components/settings/SettingsSidebar.tsx` | as C28 | as C28 | as C28 | browser E1 (`w390`: the stacked list's width equals the panel's) |
| E4 | `components/settings/SettingsPanel.tsx` | as C9 | as C9 | as C9 | browser E2 |
| E5 | `components/settings/SettingsPanel.tsx` | as C11 | as C11 | as C11 | browser E3 |
| E6 | `components/profile/WorkspaceFolder.tsx` | as D9 | as D9 | as D9 | browser E4 |
| E7 | `components/settings/SettingsTopBar.tsx` | as C30 | as C30 | as C30 | browser E2 (the DISCARD step) |

`old` is counted in its own file: C16 (`SettingsConfirmStrip.tsx`) and C19 (`SettingsTopBar.tsx`) share a string but not a file. A row whose `old` occurs more than once in its built file is reworded to a longer substring of its line. D1's legacy-key removal is not used as a browser row: in E5's seeded state the room component rewrites the default to both room keys (S3-D12), so E5 cannot tell the mutant apart. 6.6-1 kills it.

**Round-1 anchor check (done for this revision).** Each row's future file was assembled in memory from its base file (section 25, rows 3, 50, 52, 57, 59, 68 and 69) and section 4's text, and each `old` was counted in it. It found the reviewer's four collisions (B6: `pendingSectionId: null,` in the initial state and the settlement; C26: `<Input data-testid` in the number and the text branch; D1: `, spec.legacyKey` also at `presentationState.ts:71`; D3: `PRESENTATION_KEYS` also at `:44`) and one more, **C8**: `draftCount > 0` occurs in `requestClose` and in `showConfirm`. All five are reworded above. C14 and C22 are tightened as well (`'settings'` and `Boolean(value)` are short; the base `SettingsMain.tsx:82` has `aria-pressed={Boolean(value)}`, which the `Toggle` replaces). Every other `old` occurs once. M4c still counts each `old` against the built file (section 13).

**Round-2 anchor check (done for this revision).** C35's `old`, ` || active === document.body`, was counted in `SettingsTopBar.tsx` assembled in memory from the base file and section 4.5: the base file has no `document.body` (section 25, row 76); section 4.5 adds two, the `dropped` line, which holds it once, and `YamlModal`'s `active instanceof HTMLElement && active !== document.body`, which does not contain it. So it occurs once.

**Row count: 99** (A1 to A12, B1 to B35, C1 to C35, D1 to D10, E1 to E7: 12 + 35 + 35 + 10 + 7). Round 1's revision had 98; round 2 adds C35.

**Manifest of the campaign of record (2026-12-13, written by the campaign Builders from the built files at the commit `031e10274`; the orchestrator inserted it verbatim).** 164 lines in 4 lists, one line per edit, in the order the Builders' manifests list them: the row, the file, the anchor (the line or consecutive lines of the built file that hold `old`), `old`, `new`, and the number of times `old` occurs in that file at the commit, counted by a search of the blob and not recalled: it is 1 on every line. An id that appears on more than one line is one mutant made of that many edits applied together. Probe ids are qualified by part (`S3A-P1`, `S3B-P1`, `S3C-P1`); the wide reruns (ids ending in `w` or `w2`) repeat a probe's edit against more test files and are not listed again. The browser rows `E1` to `E7` repeat the edits of the Vitest rows `C3`, `C24`, `C28`, `C9`, `C11`, `D9` and `C30` and run them against the whole browser spec, with the anchors read from the built files at the same commit. Section 28 records the campaign of record, its counts and each survivor with its reason.

*Part A: Vitest rows A1 to A12 and D1 to D10 and probes S3A-P1 to S3A-P16* (mut-manifest-1312s3-a.md, 43 edits)

- row `A1` | `ui/src/components/ui/Input.tsx` | anchor: `style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}` | old: `...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget` | new: `...FIELD_DEFAULTS, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget, ...style` | count: 1
- row `A2` | `ui/src/components/ui/Input.tsx` | anchor: `export const FIELD_DEFAULTS: React.CSSProperties = { maxWidth: '100%' };` | old: `{ maxWidth: '100%' }` | new: `{}` | count: 1
- row `A3` | `ui/src/components/ui/Input.tsx` | anchor: `type={type}` | old: `type={type}` | new: `type="text"` | count: 1
- row `A4` | `ui/src/components/ui/Input.tsx` | anchor: `data-hxi-focus=""` | old: `data-hxi-focus=""` | new: `data-hxi-focus={undefined}` | count: 1
- row `A5` | `ui/src/components/ui/Select.tsx` | anchor: `style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}` | old: `...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget` | new: `...FIELD_DEFAULTS, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget, ...style` | count: 1
- row `A6` | `ui/src/components/ui/Range.tsx` | anchor: `type="range"` | old: `type="range"` | new: `type={(rest as { type?: string }).type ?? 'range'}` | count: 1
- row `A7` | `ui/src/components/ui/Range.tsx` | anchor: `style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}` | old: `...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget` | new: `...FIELD_DEFAULTS, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget, ...style` | count: 1
- row `A8` | `ui/src/components/bridge/BridgeEnvironment.tsx` | anchor: `<Range {...volumeControl}` | old: `<Range {...volumeControl}` | new: `<input {...volumeControl} type="range"` | count: 1
- row `A9` | `ui/src/components/knowledge/FilterRail.tsx` | anchor: `` <Input {...control} data-testid={`filter-${field}`} value={value} onChange={e => setFilters({ [field]: e.target.value })} style={inputStyle} /> `` | old: `<Input {...control}` | new: `<input {...control}` | count: 1 | departure: the contract's anchor was `` <Input {...control} data-testid={`filter-${field}`} `` (a part of the built line); the anchor above is the built line
- row `A10` | `ui/src/components/ui/Input.tsx` | anchor: `style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}` | old: ` minWidth: size.minTarget,  ` | new: (empty) | count: 1
- row `A11` | `ui/src/components/ui/Select.tsx` | anchor: `style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}` | old: ` minWidth: size.minTarget,  ` | new: (empty) | count: 1
- row `A12` | `ui/src/components/ui/Range.tsx` | anchor: `style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}` | old: ` minWidth: size.minTarget,  ` | new: (empty) | count: 1
- row `D1` | `ui/src/layout/presentationState.ts` | anchor: `for (const key of [spec.key, spec.legacyKey]) {` | old: `[spec.key, spec.legacyKey]` | new: `[spec.key]` | count: 1
- row `D2` | `ui/src/layout/presentationState.ts` | anchor: `if (store.getItem(key) === null) continue;` | old: `if (store.getItem(key) === null) continue;` | new: (empty) | count: 1
- row `D3` | `ui/src/layout/presentationState.ts` | anchor: `for (const spec of PRESENTATION_KEYS) {` | old: `const spec of PRESENTATION_KEYS` | new: `const spec of [BRIDGE_PINNED]` | count: 1
- row `D4` | `ui/src/layout/presentationState.ts` | anchor: `return () => { resetListeners.delete(listener); };` | old: `resetListeners.delete(listener);` | new: (empty) | count: 1
- row `D5` | `ui/src/store/useStore.ts` | anchor: `onPresentationReset(() => useStore.setState({ bridgePinned: false }));` | old: `bridgePinned: false` | new: `bridgePinned: true` | count: 1
- row `D6` | `ui/src/components/profile/AgentProfilePanel.tsx` | anchor: `useEffect(() => onPresentationReset(() => setSize(ROOM_SIZE.fallback)), []);` | old: `setSize(ROOM_SIZE.fallback)` | new: `undefined` | count: 1
- row `D7` | `ui/src/components/settings/SettingsSidebar.tsx` | anchor: `const doReset = (): void => { resetPresentation(); resetRef.current?.focus(); setConfirmReset(false); setResetNote(RESET_DONE); };` | old: ` resetPresentation(); resetRef.current?.focus();  ` | new: ` resetPresentation();  ` | count: 1
- row `D8` | `ui/src/components/settings/SettingsSidebar.tsx` | anchor: `const doReset = (): void => { resetPresentation(); resetRef.current?.focus(); setConfirmReset(false); setResetNote(RESET_DONE); };` | old: ` resetPresentation();  ` | new: (empty) | count: 1
- row `D9` | `ui/src/components/profile/WorkspaceFolder.tsx` | anchor: `<Button data-testid="workspace-settings-link" onClick={() => { void useSettingsStore.getState().openSettings(CODE_EXECUTION_SECTION); }} style={LINK_STYLE}>` | old: `openSettings(CODE_EXECUTION_SECTION)` | new: `openSettings()` | count: 1 | departure: the contract names the line by description; the anchor is derived from the built file
- row `D10` | `ui/src/components/profile/WorkspaceFolder.tsx` | anchor: `const CODE_EXECUTION_SECTION = 'execution';` | old: `'execution'` | new: `'tools'` | count: 1
- row `S3A-P1` | `ui/src/components/ui/Select.tsx` | anchor: `data-hxi-focus=""` | old: `data-hxi-focus=""` | new: `data-hxi-focus={undefined}` | count: 1
- row `S3A-P2` | `ui/src/components/ui/Range.tsx` | anchor: `data-hxi-focus=""` | old: `data-hxi-focus=""` | new: `data-hxi-focus={undefined}` | count: 1
- row `S3A-P3` | `ui/src/components/ui/Range.tsx` | anchor: `style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}` | old: ` ...FIELD_DEFAULTS,  ` | new: (empty) | count: 1
- row `S3A-P4` | `ui/src/components/ui/Input.tsx` | anchor: `style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}` | old: `, minHeight: size.minTarget` | new: (empty) | count: 1
- row `S3A-P4` | `ui/src/components/ui/Select.tsx` | anchor: `style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}` | old: `, minHeight: size.minTarget` | new: (empty) | count: 1
- row `S3A-P4` | `ui/src/components/ui/Range.tsx` | anchor: `style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}` | old: `, minHeight: size.minTarget` | new: (empty) | count: 1
- row `S3A-P5` | `ui/src/components/ui/Input.tsx` | anchor: `style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}` | old: ` boxSizing: 'border-box',  ` | new: (empty) | count: 1
- row `S3A-P5` | `ui/src/components/ui/Select.tsx` | anchor: `style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}` | old: ` boxSizing: 'border-box',  ` | new: (empty) | count: 1
- row `S3A-P5` | `ui/src/components/ui/Range.tsx` | anchor: `style={{ ...FIELD_DEFAULTS, ...style, boxSizing: 'border-box', minWidth: size.minTarget, minHeight: size.minTarget }}` | old: ` boxSizing: 'border-box',  ` | new: (empty) | count: 1
- row `S3A-P6` | `ui/src/components/bridge/BridgeEnvironment.tsx` | anchor: `<Select {...voiceControl}` | old: `<Select {...voiceControl}` | new: `<select {...voiceControl}` | count: 1
- row `S3A-P6` | `ui/src/components/bridge/BridgeEnvironment.tsx` | anchor: `</Select>` | old: `</Select>` | new: `</select>` | count: 1
- row `S3A-P7` | `ui/src/components/knowledge/KnowledgeSearchBox.tsx` | anchor: `<Input {...control} ref={inputRef} type="search" data-testid="knowledge-search-input" value={draft} onChange={e => setDraft(e.target.value)} style={inputStyle} />` | old: `<Input {...control} ref={inputRef}` | new: `<input {...control} ref={inputRef}` | count: 1
- row `S3A-P8` | `ui/src/layout/presentationState.ts` | anchor: `// A storage error leaves that item; the reset goes on (S3c-D2).` | old: `// A storage error leaves that item; the reset goes on (S3c-D2).` | new: `throw new Error('storage');` | count: 1
- row `S3A-P9` | `ui/src/layout/presentationState.ts` | anchor: `// One listener's failure does not stop the others.` | old: `// One listener's failure does not stop the others.` | new: `throw new Error('listener');` | count: 1
- row `S3A-P10` | `ui/src/layout/presentationState.ts` | anchor: `for (const listener of [...resetListeners]) {` | old: `for (const listener of [...resetListeners]) {` | new: `for (const listener of resetListeners) {` | count: 1
- row `S3A-P11` | `ui/src/layout/presentationState.ts` | anchor: `if (key === undefined) continue;` | old: `if (key === undefined) continue;` | new: (empty) | count: 1
- row `S3A-P12` | `ui/src/layout/presentationState.ts` | anchor: `if (store !== null) {` | old: `if (store !== null) {` | new: `if (true) {` | count: 1
- row `S3A-P13` | `ui/src/components/profile/AgentProfilePanel.tsx` | anchor: `useEffect(() => onPresentationReset(() => setSize(ROOM_SIZE.fallback)), []);` | old: `useEffect(() => onPresentationReset(() => setSize(ROOM_SIZE.fallback)), []);` | new: `useEffect(() => { onPresentationReset(() => setSize(ROOM_SIZE.fallback)); }, []);` | count: 1
- row `S3A-P14` | `ui/src/components/profile/AgentProfilePanel.tsx` | anchor: `useEffect(() => onPresentationReset(() => setSize(ROOM_SIZE.fallback)), []);` | old: `fallback)), []);` | new: `fallback)));` | count: 1
- row `S3A-P15` | `ui/src/components/settings/SettingsSidebar.tsx` | anchor: `const keepLayout = (): void => { resetRef.current?.focus(); setConfirmReset(false); };` | old: `{ resetRef.current?.focus(); setConfirmReset(false); }` | new: `{ setConfirmReset(false); }` | count: 1
- row `S3A-P16` | `ui/src/components/profile/WorkspaceFolder.tsx` | anchor: `display: 'inline-flex', alignItems: 'center', padding: '0 2px', color: _AMBER, textDecoration: 'underline',` | old: `, textDecoration: 'underline'` | new: (empty) | count: 1

*Part B: Vitest rows B1 to B35 and probes S3B-P1 to S3B-P14* (mut-manifest-1312s3-b.md, 49 edits)

- row `B1` | `ui/src/store/useSettingsStore.ts` | anchor: `if (get().loading && configReadInFlight !== null) return configReadInFlight;` | old: `get().loading && configReadInFlight !== null` | new: `false` | count: 1
- row `B2` | `ui/src/store/useSettingsStore.ts` | anchor: `if (seq !== configReadSeq) return;` | old: `seq !== configReadSeq` | new: `false` | count: 1
- row `B3` | `ui/src/store/useSettingsStore.ts` | anchor: `const requested = pending !== null && snapshot.sections.some(s => s.section_id === pending) ? pending : null;` | old: `pending !== null && snapshot.sections.some(s => s.section_id === pending) ? pending : null` | new: `pending` | count: 1
- row `B4` | `ui/src/store/useSettingsStore.ts` | anchor: `selectedSectionId: requested ?? (snapshot.sections[0]?.section_id ?? 'system'),` | old: `requested ?? (snapshot.sections[0]?.section_id ?? 'system')` | new: `snapshot.sections[0]?.section_id ?? 'system'` | count: 1
- row `B5` | `ui/src/store/useSettingsStore.ts` | anchor: `...(requested !== null ? { search: '' } : {}),` | old: `requested !== null ? { search: '' } : {}` | new: `{}` | count: 1
- row `B6` | `ui/src/store/useSettingsStore.ts` | anchor: `pendingSectionId: null, // AD-1312 S3-D10: answered, whether or not the section was known` | old: `pendingSectionId: null, // AD-1312 S3-D10: answered` | new: `pendingSectionId: get().pendingSectionId, // AD-1312 S3-D10: answered` | count: 1
- row `B7` | `ui/src/store/useSettingsStore.ts` | anchor: `next = failedResource(get().configRead, 'unavailable');` | old: `'unavailable'` | new: `'failed'` | count: 1
- row `B8` | `ui/src/store/useSettingsStore.ts` | anchor: `` if (next.status !== 'ready') message = resp.ok ? 'config GET failed: malformed snapshot' : `config GET failed: ${resp.status}`; `` | old: `` 'config GET failed: malformed snapshot' : `config GET failed: ${resp.status}` `` | new: `'config GET failed: malformed snapshot' : 'config GET failed'` | count: 1
- row `B9` | `ui/src/store/useSettingsStore.ts` | anchor: `set({ open: true, openedAt: Date.now(), ...(sectionId !== undefined ? { pendingSectionId: sectionId } : {}) });` | old: `sectionId !== undefined ? { pendingSectionId: sectionId } : {}` | new: `{ pendingSectionId: sectionId ?? null }` | count: 1
- row `B10` | `ui/src/store/useSettingsStore.ts` | anchor: `if (get().loaded) {` | old: `if (get().loaded) {` | new: `if (get().loaded) { set({ draft: {}, draftCount: 0 });` | count: 1
- row `B11` | `ui/src/store/useSettingsStore.ts` | anchor: `set(known ? { selectedSectionId: pending, search: '', pendingSectionId: null } : { pendingSectionId: null });` | old: `set(known ?` | new: `set(true ?` | count: 1
- row `B12` | `ui/src/store/useSettingsStore.ts` | anchor: `return isConfigSnapshot(body) ? body : 'config GET failed: malformed snapshot';` | old: `isConfigSnapshot(body)` | new: `true` | count: 1
- row `B13` | `ui/src/store/useSettingsStore.ts` | anchor: `return errors.filter((error): error is ApplyError => isRecord(error) && Array.isArray(error.loc) && typeof error.msg === 'string');` | old: `Array.isArray(error.loc) && typeof error.msg === 'string'` | new: `true` | count: 1
- row `B14` | `ui/src/navigation/host.ts` | anchor: `if (surface === opened[0] || !isOpen(next, surface)) continue;` | old: `!isOpen(next, surface)) continue;` | new: `!isOpen(next, surface) || surface === 'settings') continue;` | count: 1
- row `B15` | `ui/src/store/useSettingsStore.ts` | anchor: `if (!isRecord(payload) || !isRecord(payload.config)) return false;` | old: `  || !isRecord(payload.config) ` | new: (empty) | count: 1
- row `B16` | `ui/src/store/useSettingsStore.ts` | anchor: `if (typeof payload.section_count !== 'number') return false;` | old: `typeof payload.section_count !== 'number'` | new: `false` | count: 1
- row `B17` | `ui/src/store/useSettingsStore.ts` | anchor: `if (!optionalString(payload.config_path)) return false;` | old: `!optionalString(payload.config_path)` | new: `false` | count: 1
- row `B18` | `ui/src/store/useSettingsStore.ts` | anchor: `if (payload.domain_order !== undefined && !isStringArray(payload.domain_order)) return false;` | old: `payload.domain_order !== undefined && !isStringArray(payload.domain_order)` | new: `false` | count: 1
- row `B19` | `ui/src/store/useSettingsStore.ts` | anchor: `return Array.isArray(payload.sections) && payload.sections.every(isSectionDescriptor);` | old: ` Array.isArray(payload.sections) &&  ` | new: (empty) | count: 1
- row `B20` | `ui/src/store/useSettingsStore.ts` | anchor: `if (!isRecord(section)) return false;` | old: `!isRecord(section)` | new: `false` | count: 1
- row `B21` | `ui/src/store/useSettingsStore.ts` | anchor: `if (typeof section.section_id !== 'string') return false;` | old: `typeof section.section_id !== 'string'` | new: `false` | count: 1
- row `B22` | `ui/src/store/useSettingsStore.ts` | anchor: `if (typeof section.label !== 'string') return false;` | old: `typeof section.label !== 'string'` | new: `false` | count: 1
- row `B23` | `ui/src/store/useSettingsStore.ts` | anchor: `if (typeof section.domain !== 'string') return false;` | old: `typeof section.domain !== 'string'` | new: `false` | count: 1
- row `B24` | `ui/src/store/useSettingsStore.ts` | anchor: `if (!optionalString(section.description)) return false;` | old: `!optionalString(section.description)` | new: `false` | count: 1
- row `B25` | `ui/src/store/useSettingsStore.ts` | anchor: `return Array.isArray(section.fields) && section.fields.every(isFieldDescriptor);` | old: ` Array.isArray(section.fields) &&  ` | new: (empty) | count: 1
- row `B26` | `ui/src/store/useSettingsStore.ts` | anchor: `if (!isRecord(field)) return false;` | old: `!isRecord(field)` | new: `false` | count: 1
- row `B27` | `ui/src/store/useSettingsStore.ts` | anchor: `if (typeof field.field_id !== 'string') return false;` | old: `typeof field.field_id !== 'string'` | new: `false` | count: 1
- row `B28` | `ui/src/store/useSettingsStore.ts` | anchor: `if (typeof field.label !== 'string') return false;` | old: `typeof field.label !== 'string'` | new: `false` | count: 1
- row `B29` | `ui/src/store/useSettingsStore.ts` | anchor: `if (typeof field.kind !== 'string') return false;` | old: `typeof field.kind !== 'string'` | new: `false` | count: 1
- row `B30` | `ui/src/store/useSettingsStore.ts` | anchor: `if (field.kind === 'enum' && !isStringArray(field.enum_values)) return false;` | old: `field.kind === 'enum' && !isStringArray(field.enum_values)` | new: `false` | count: 1
- row `B31` | `ui/src/store/useSettingsStore.ts` | anchor: `return Array.isArray(value) && value.every(item => typeof item === 'string');` | old: `  && value.every(item => typeof item === 'string') ` | new: (empty) | count: 1
- row `B32` | `ui/src/store/useSettingsStore.ts` | anchor: `if (configReadInFlight === run) configReadInFlight = null;` | old: `if (configReadInFlight === run) configReadInFlight = null;` | new: (empty) | count: 1
- row `B33` | `ui/src/store/useSettingsStore.ts` | anchor: `return optionalString(field.description);` | old: `optionalString(field.description)` | new: `true` | count: 1
- row `B34` | `ui/src/store/useSettingsStore.ts` | anchor: `closeSettings: () => set({ open: false, yamlOpen: false }),` | old: `, yamlOpen: false` | new: (empty) | count: 1
- row `B35` | `ui/src/store/useSettingsStore.ts` | anchor: `if (get().loaded) return;` | old: `if (get().loaded) return;` | new: `if (false) return;` | count: 1
- row `S3B-P1` | `ui/src/store/useSettingsStore.ts` | anchor: `return value === undefined || typeof value === 'string';` | old: ` value === undefined ||  ` | new: (empty) | count: 1
- row `S3B-P2` | `ui/src/store/useSettingsStore.ts` | anchor: `if (payload.domain_order !== undefined && !isStringArray(payload.domain_order)) return false;` | old: ` payload.domain_order !== undefined &&  ` | new: (empty) | count: 1
- row `S3B-P3` | `ui/src/store/useSettingsStore.ts` | anchor: `applyErrors: applyErrorsOf(body),` | old: `applyErrors: applyErrorsOf(body),` | new: `applyErrors: body.errors ?? [],` | count: 1
- row `S3B-P4` | `ui/src/store/useSettingsStore.ts` | anchor: `const errors = isRecord(body) ? body.errors : undefined;` | old: `isRecord(body) ? body.errors : undefined` | new: `(body as { errors?: unknown }).errors` | count: 1
- row `S3B-P5` | `ui/src/store/useSettingsStore.ts` | anchor: `return isConfigSnapshot(body) ? body : 'config GET failed: malformed snapshot';` | old: `isConfigSnapshot(body) ? body : 'config GET failed: malformed snapshot'` | new: `isConfigSnapshot(body) ? body : 'config GET failed'` | count: 1
- row `S3B-P6` | `ui/src/store/useSettingsStore.ts` | anchor: `loaded: true,` | old: `loaded: true,` | new: (empty) | count: 1
- row `S3B-P7` | `ui/src/store/useSettingsStore.ts` | anchor: `loaded: true,\n        csrfFetchedAt: Date.now(),` | old: `loaded: true,\n        csrfFetchedAt: Date.now(),` | new: `loaded: true,` | count: 1
- row `S3B-P8` | `ui/src/store/useSettingsStore.ts` | anchor: `pendingSectionId: null, // AD-1312 S3-D10: answered, whether or not the section was known\n        applyStatus: 'idle',` | old: `was known\n        applyStatus: 'idle',` | new: `was known` | count: 1
- row `S3B-P9` | `ui/src/store/useSettingsStore.ts` | anchor: `applyErrors: [],\n        applyMessage: '',\n      });` | old: `applyErrors: [],\n        applyMessage: '',\n      });` | new: `applyErrors: [],\n      });` | count: 1
- row `S3B-P10` | `ui/src/store/useSettingsStore.ts` | anchor: `set(known ? { selectedSectionId: pending, search: '', pendingSectionId: null } : { pendingSectionId: null });` | old: `search: '', pendingSectionId: null }` | new: `pendingSectionId: null }` | count: 1
- row `S3B-P11` | `ui/src/store/useSettingsStore.ts` | anchor: `retryConfigRead: () => get().loadSnapshot(),` | old: `retryConfigRead: () => get().loadSnapshot(),` | new: `retryConfigRead: () => Promise.resolve(),` | count: 1
- row `S3B-P12` | `ui/src/store/useSettingsStore.ts` | anchor: `set({ open: true, openedAt: Date.now(), ...(sectionId !== undefined ? { pendingSectionId: sectionId } : {}) });` | old: ` openedAt: Date.now(),  ` | new: (empty) | count: 1
- row `S3B-P13` | `ui/src/store/useSettingsStore.ts` | anchor: `if (get().loading && configReadInFlight !== null) return configReadInFlight;` | old: ` get().loading &&  ` | new: (empty) | count: 1
- row `S3B-P14` | `ui/src/navigation/host.ts` | anchor: `if (surface === 'room' && next.roomInMeeting) continue;` | old: `if (surface === 'room' && next.roomInMeeting) continue;` | new: (empty) | count: 1

*Part C: Vitest rows C1 to C37 and probes S3C-P1 to S3C-P24, with the single-site rows S3C-P15a to S3C-P15c and S3C-P23a to S3C-P23c* (mut-manifest-1312s3-c.md, 65 edits)

- row `C1` | `ui/src/components/settings/settingsLayout.ts` | anchor: `const right = bridgeOpen && viewportWidth >= BRIDGE_SIDE_BY_SIDE_MIN_WIDTH ? SETTINGS_BRIDGE_WIDTH : 0;` | old: `viewportWidth >= BRIDGE_SIDE_BY_SIDE_MIN_WIDTH` | new: `viewportWidth > BRIDGE_SIDE_BY_SIDE_MIN_WIDTH` | count: 1
- row `C2` | `ui/src/components/settings/settingsLayout.ts` | anchor: `const right = bridgeOpen && viewportWidth >= BRIDGE_SIDE_BY_SIDE_MIN_WIDTH ? SETTINGS_BRIDGE_WIDTH : 0;` | old: ` bridgeOpen &&  ` | new: (empty) | count: 1
- row `C3` | `ui/src/components/settings/settingsLayout.ts` | anchor: `return { top: TOP_BAND_BOTTOM, left: 0, right, bottom: 0 };` | old: `top: TOP_BAND_BOTTOM` | new: `top: 0` | count: 1
- row `C4` | `ui/src/components/settings/settingsLayout.ts` | anchor: `if (panelWidth < SETTINGS_STACK_BELOW) return 'stacked';` | old: `panelWidth < SETTINGS_STACK_BELOW` | new: `panelWidth <= SETTINGS_STACK_BELOW` | count: 1
- row `C5` | `ui/src/components/settings/settingsLayout.ts` | anchor: `return panelWidth < SETTINGS_WIDE_MIN ? 'single' : 'wide';` | old: `panelWidth < SETTINGS_WIDE_MIN` | new: `panelWidth <= SETTINGS_WIDE_MIN` | count: 1
- row `C6` | `ui/src/components/settings/settingsLayout.ts` | anchor: `return Math.max(160, Math.round(0.4 * (viewportHeight - TOP_BAND_BOTTOM)));` | old: ` Math.max(160,  ` | new: ` Math.max(0,  ` | count: 1
- row `C7` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `const layout = settingsLayout(viewport.w - rect.right);` | old: `viewport.w - rect.right` | new: `viewport.w` | count: 1
- row `C8` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `if (useSettingsStore.getState().draftCount > 0) setConfirming(true);` | old: `getState().draftCount > 0` | new: `getState().draftCount > 99` | count: 1
- row `C9` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `const keepEditing = (): void => { closeButtonRef.current?.focus(); setConfirming(false); };` | old: ` closeButtonRef.current?.focus();  ` | new: (empty) | count: 1
- row `C10` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `const discardAndClose = (): void => { setConfirming(false); discardDraft(); closeSettings(); };` | old: ` discardDraft();  ` | new: (empty) | count: 1
- row `C11` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `const retry = (): void => { regionRef.current?.focus(); void retryConfigRead(); };` | old: ` regionRef.current?.focus();  ` | new: (empty) | count: 1
- row `C12` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `const showConfirm = confirming && draftCount > 0;` | old: `confirming && draftCount > 0` | new: `confirming` | count: 1
- row `C13` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `useEffect(() => { if (!open) setConfirming(false); }, [open]);` | old: `if (!open) setConfirming(false);` | new: (empty) | count: 1
- row `C14` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `fallbackFocus: () => navFocusTarget('settings'),` | old: `navFocusTarget('settings')` | new: `navFocusTarget('crew')` | count: 1
- row `C15` | `ui/src/components/settings/SettingsConfirmStrip.tsx` | anchor: `useLayoutEffect(() => { cancelRef.current?.focus(); }, []);` | old: `cancelRef.current?.focus();` | new: (empty) | count: 1
- row `C16` | `ui/src/components/settings/SettingsConfirmStrip.tsx` | anchor: `event.preventDefault();` | old: `event.preventDefault();` | new: (empty) | count: 1
- row `C17` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `closeYamlRef.current?.focus();` | old: `closeYamlRef.current?.focus();` | new: (empty) | count: 1
- row `C18` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `useFocusReturnOnClose(yamlOpen, () => openerRef.current);` | old: `() => openerRef.current` | new: `() => null` | count: 1
- row `C19` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `event.preventDefault();` | old: `event.preventDefault();` | new: (empty) | count: 1
- row `C20` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `flexWrap: 'wrap',` | old: `flexWrap: 'wrap',` | new: (empty) | count: 1
- row `C21` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `onClick={onRequestClose}` | old: `onClick={onRequestClose}` | new: `onClick={() => useSettingsStore.getState().closeSettings()}` | count: 1
- row `C22` | `ui/src/components/settings/SettingsMain.tsx` | anchor: `checked={Boolean(value)}` | old: `checked={Boolean(value)}` | new: `checked={!value}` | count: 1
- row `C23` | `ui/src/components/settings/SettingsMain.tsx` | anchor: `` <div data-testid={`field-enum-${field.field_id}`} {...a11y.groupProps} style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}> `` | old: ` flexWrap: 'wrap',  ` | new: (empty) | count: 1
- row `C24` | `ui/src/components/settings/SettingsMain.tsx` | anchor: `const oneColumn = layout !== 'wide';` | old: `layout !== 'wide'` | new: `layout === 'stacked'` | count: 1
- row `C25` | `ui/src/components/settings/SettingsMain.tsx` | anchor: `style={{ ...fieldInputStyle(dirty, disabled), width: oneColumn ? '100%' : 320, maxWidth: 320 }}` | old: `maxWidth: 320` | new: `maxWidth: 'none'` | count: 1
- row `C26` | `ui/src/components/settings/SettingsMain.tsx` | anchor: `` <Input data-testid={`field-text-${field.field_id}`} `` | old: `` <Input data-testid={`field-text- `` | new: `` <input data-testid={`field-text- `` | count: 1
- row `C27` | `ui/src/components/settings/SettingsSidebar.tsx` | anchor: `aria-current={active ? 'true' : undefined}` | old: `active ? 'true' : undefined` | new: `undefined` | count: 1
- row `C28` | `ui/src/components/settings/SettingsSidebar.tsx` | anchor: `width: stacked ? undefined : 280,` | old: `stacked ? undefined : 280` | new: `280` | count: 1
- row `C29` | `ui/src/components/settings/SettingsSidebar.tsx` | anchor: `maxHeight: stacked ? stackedSidebarMaxHeight(viewportHeight) : undefined,` | old: `stacked ? stackedSidebarMaxHeight(viewportHeight) : undefined` | new: `undefined` | count: 1
- row `C30` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `const discard = (): void => { focusSinkRef.current?.focus(); discardDraft(); };` | old: `{ focusSinkRef.current?.focus(); discardDraft(); }` | new: `{ discardDraft(); }` | count: 1
- row `C31` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `if (useSettingsStore.getState().draftCount === 0 && dropped) focusSinkRef.current?.focus();` | old: `dropped) focusSinkRef.current?.focus();` | new: `dropped) void 0;` | count: 1
- row `C32` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `if (useSettingsStore.getState().draftCount === 0 && dropped) focusSinkRef.current?.focus();` | old: ` useSettingsStore.getState().draftCount === 0 &&  ` | new: (empty) | count: 1
- row `C33` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `if (useSettingsStore.getState().draftCount === 0 && dropped) focusSinkRef.current?.focus();` | old: `  && dropped) ` | new: `)` | count: 1
- row `C34` | `ui/src/components/settings/SettingsSidebar.tsx` | anchor: `const byDomain: Record<string, SectionDescriptorDTO[]> = Object.create(null);` | old: `Object.create(null)` | new: `{}` | count: 1
- row `C35` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `const dropped = active === null || active === document.body || active === applyRef.current;` | old: `  || active === document.body ` | new: (empty) | count: 1
- row `C36` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `if (confirming && draftCount === 0) setConfirming(false);` | old: `if (confirming && draftCount === 0) setConfirming(false);` | new: (empty) | count: 1
- row `C37` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `if (confirming && draftCount === 0) setConfirming(false);` | old: `confirming && draftCount === 0` | new: `draftCount === 0` | count: 1
- row `S3C-P1` | `ui/src/components/settings/settingsLayout.ts` | anchor: `export const SETTINGS_BRIDGE_WIDTH = 380;` | old: `SETTINGS_BRIDGE_WIDTH = 380` | new: `SETTINGS_BRIDGE_WIDTH = 381` | count: 1
- row `S3C-P2` | `ui/src/components/settings/settingsLayout.ts` | anchor: `export const SETTINGS_STACK_BELOW = 768;` | old: `SETTINGS_STACK_BELOW = 768` | new: `SETTINGS_STACK_BELOW = 767` | count: 1
- row `S3C-P3` | `ui/src/components/settings/settingsLayout.ts` | anchor: `export const SETTINGS_WIDE_MIN = 1024;` | old: `SETTINGS_WIDE_MIN = 1024` | new: `SETTINGS_WIDE_MIN = 1023` | count: 1
- row `S3C-P4` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `onClose: requestClose,` | old: `onClose: requestClose,` | new: `onClose: closeSettings,` | count: 1
- row `S3C-P5` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `if (useSettingsStore.getState().draftCount > 0) setConfirming(true);` | old: `useSettingsStore.getState().draftCount > 0` | new: `draftCount > 0` | count: 1
- row `S3C-P6` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `const keepEditing = (): void => { closeButtonRef.current?.focus(); setConfirming(false); };` | old: `closeButtonRef.current?.focus(); setConfirming(false);` | new: `setConfirming(false); closeButtonRef.current?.focus();` | count: 1
- row `S3C-P7` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `const retry = (): void => { regionRef.current?.focus(); void retryConfigRead(); };` | old: `regionRef.current?.focus(); void retryConfigRead();` | new: `void retryConfigRead(); regionRef.current?.focus();` | count: 1
- row `S3C-P8` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `` const discardMessage = (n: number): string => `Discard ${n} unsaved ${n === 1 ? 'change' : 'changes'}?`; `` | old: `n === 1 ? 'change' : 'changes'` | new: `'changes'` | count: 1
- row `S3C-P9` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `data-hxi-focus=""` | old: `data-hxi-focus=""` | new: (empty) | count: 1
- row `S3C-P10` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `style={{ flex: 1, display: 'flex', flexDirection: layout === 'stacked' ? 'column' : 'row', minHeight: 0, minWidth: 0 }}` | old: `flexDirection: layout === 'stacked' ? 'column' : 'row'` | new: `flexDirection: 'row'` | count: 1
- row `S3C-P11` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `w: Number.isFinite(window.innerWidth) ? window.innerWidth : 0,` | old: `w: Number.isFinite(window.innerWidth) ? window.innerWidth : 0,` | new: `w: window.innerWidth,` | count: 1
- row `S3C-P12` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `<SettingsSidebar layout={layout} viewportHeight={viewport.h} />` | old: `viewportHeight={viewport.h}` | new: `viewportHeight={0}` | count: 1
- row `S3C-P13` | `ui/src/components/settings/SettingsConfirmStrip.tsx` | anchor: `if (event.key !== 'Escape') return;` | old: `if (event.key !== 'Escape') return;` | new: (empty) | count: 1
- row `S3C-P14` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `rowGap: 6,` | old: `rowGap: 6,` | new: (empty) | count: 1
- row `S3C-P15` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `whiteSpace: 'nowrap',\ntextAlign: 'center',\n}}\n>\nVIEW YAML` | old: `whiteSpace: 'nowrap',\n          textAlign: 'center',\n        }}\n      >\n        VIEW YAML` | new: `textAlign: 'center',\n        }}\n      >\n        VIEW YAML` | count: 1
- row `S3C-P15` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `whiteSpace: 'nowrap',\ntextAlign: 'center',\n}}\n>\nDISCARD` | old: `whiteSpace: 'nowrap',\n          textAlign: 'center',\n        }}\n      >\n        DISCARD` | new: `textAlign: 'center',\n        }}\n      >\n        DISCARD` | count: 1
- row `S3C-P15` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `whiteSpace: 'nowrap',\ntextAlign: 'center',\n}}\n>\nAPPLY ↵` | old: `whiteSpace: 'nowrap',\n          textAlign: 'center',\n        }}\n      >\n        APPLY` | new: `textAlign: 'center',\n        }}\n      >\n        APPLY` | count: 1
- row `S3C-P16` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `await applyDraft();` | old: `await applyDraft();` | new: `void applyDraft();` | count: 1
- row `S3C-P17` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `const dropped = active === null || active === document.body || active === applyRef.current;` | old: `  || active === applyRef.current ` | new: (empty) | count: 1
- row `S3C-P18` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `openerRef.current = active instanceof HTMLElement && active !== document.body ? active : null;` | old: `active instanceof HTMLElement && active !== document.body ? active : null` | new: `active instanceof HTMLElement ? active : null` | count: 1
- row `S3C-P19` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `if (event.key !== 'Escape') return;` | old: `if (event.key !== 'Escape') return;` | new: (empty) | count: 1
- row `S3C-P20` | `ui/src/components/settings/SettingsMain.tsx` | anchor: `opacity: disabled ? 0.4 : 1,\ncursor: disabled ? 'not-allowed' : 'text',` | old: `opacity: disabled ? 0.4 : 1,\n    cursor: disabled ? 'not-allowed' : 'text',` | new: (empty) | count: 1
- row `S3C-P21` | `ui/src/components/settings/SettingsMain.tsx` | anchor: `onCheckedChange={next => { if (!disabled) onChange(next); }}` | old: `{ if (!disabled) onChange(next); }` | new: `{ onChange(next); }` | count: 1
- row `S3C-P22` | `ui/src/components/settings/SettingsMain.tsx` | anchor: `` aria-disabled={disabled}\ntitle={disabled ? disabledReason : undefined}\ndata-testid={`field-bool-${field.field_id}`} `` | old: `` aria-disabled={disabled}\n        title={disabled ? disabledReason : undefined}\n        data-testid={`field-bool- `` | new: `` title={disabled ? disabledReason : undefined}\n        data-testid={`field-bool- `` | count: 1
- row `S3C-P23` | `ui/src/components/settings/SettingsMain.tsx` | anchor: `aria-disabled={disabled}\naria-pressed={selected}` | old: `aria-disabled={disabled}\n              aria-pressed={selected}` | new: `aria-pressed={selected}` | count: 1
- row `S3C-P23` | `ui/src/components/settings/SettingsMain.tsx` | anchor: `aria-disabled={disabled}\ntitle={disabled ? disabledReason : undefined}\nstyle={{ ...fieldInputStyle(dirty, disabled), width: oneColumn ? '100%' : 180, maxWidth: 180 }}` | old: `aria-disabled={disabled}\n        title={disabled ? disabledReason : undefined}\n        style={{ ...fieldInputStyle(dirty, disabled), width: oneColumn ? '100%' : 180` | new: `title={disabled ? disabledReason : undefined}\n        style={{ ...fieldInputStyle(dirty, disabled), width: oneColumn ? '100%' : 180` | count: 1
- row `S3C-P23` | `ui/src/components/settings/SettingsMain.tsx` | anchor: `aria-disabled={disabled}\ntitle={disabled ? disabledReason : undefined}\nstyle={{ ...fieldInputStyle(dirty, disabled), width: oneColumn ? '100%' : 320, maxWidth: 320 }}` | old: `aria-disabled={disabled}\n        title={disabled ? disabledReason : undefined}\n        style={{ ...fieldInputStyle(dirty, disabled), width: oneColumn ? '100%' : 320` | new: `title={disabled ? disabledReason : undefined}\n        style={{ ...fieldInputStyle(dirty, disabled), width: oneColumn ? '100%' : 320` | count: 1
- row `S3C-P24` | `ui/src/components/settings/SettingsMain.tsx` | anchor: `{section.section_id === 'connectors' && <ConnectorsSection />}\n</div>` | old: `{section.section_id === 'connectors' && <ConnectorsSection />}\n      </div>` | new: `</div>\n        {section.section_id === 'connectors' && <ConnectorsSection />}` | count: 1

*Browser rows E1 to E7* (mut-manifest-1312s3-browser.md, 7 edits)

- row `E1` | `ui/src/components/settings/settingsLayout.ts` | anchor: `return { top: TOP_BAND_BOTTOM, left: 0, right, bottom: 0 };` | old: `top: TOP_BAND_BOTTOM` | new: `top: 0` | count: 1
- row `E2` | `ui/src/components/settings/SettingsMain.tsx` | anchor: `const oneColumn = layout !== 'wide';` | old: `layout !== 'wide'` | new: `layout === 'stacked'` | count: 1
- row `E3` | `ui/src/components/settings/SettingsSidebar.tsx` | anchor: `width: stacked ? undefined : 280,` | old: `stacked ? undefined : 280` | new: `280` | count: 1
- row `E4` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `const keepEditing = (): void => { closeButtonRef.current?.focus(); setConfirming(false); };` | old: `closeButtonRef.current?.focus(); ` | new: `` | count: 1
- row `E5` | `ui/src/components/settings/SettingsPanel.tsx` | anchor: `const retry = (): void => { regionRef.current?.focus(); void retryConfigRead(); };` | old: `regionRef.current?.focus(); ` | new: `` | count: 1
- row `E6` | `ui/src/components/profile/WorkspaceFolder.tsx` | anchor: `<Button data-testid="workspace-settings-link" onClick={() => { void useSettingsStore.getState().openSettings(CODE_EXECUTION_SECTION); }} style={LINK_STYLE}>` | old: `openSettings(CODE_EXECUTION_SECTION)` | new: `openSettings()` | count: 1
- row `E7` | `ui/src/components/settings/SettingsTopBar.tsx` | anchor: `const discard = (): void => { focusSinkRef.current?.focus(); discardDraft(); };` | old: `{ focusSinkRef.current?.focus(); discardDraft(); }` | new: `{ discardDraft(); }` | count: 1

---

## 15. Section audit (the Builder fills the evidence column)

| Section | Milestone | Evidence |
|---|---|---|
| 1 primitives and consumers | M1 | 6.1, 6.8-1 (9 named, 11 runtime with the guard's 2 dynamic rows); rows A1 to A12; the guard's allowlist empty |
| 2 store and host | M2 | 6.2 (30); rows B1 to B35; P1 to P3 and P6 |
| 3a fields and layout | M3a | 6.3, 6.4 (12); rows C1 to C6, C22 to C29 and C34; P4 |
| 3b rect, lifecycle, strip, YAML, status | M3b | 6.5, 6.8-2 (15 named, 19 runtime with the guard's 4 dynamic rows); rows C7 to C21, C30 to C33 and C35; P5 (b) |
| 4 reset, caller, browser, campaign, docs | M4a to M4c | 6.6, 6.7 (8); rows D1 to D10 and E1 to E7; 15 runs of the S3 spec; the three other configs' counts; the manifest (99 rows); the trackers |

---

## 16. Dependencies

- Nothing must merge first. S1a (`ResourceStatus`), S2 (`Field` on Knowledge's fields) and AD-1202 1a/1b (`Button`, `Toggle`, `Field`, `useField`, the guard) are in the base.
- S4 depends on S3: its drafts can promote `SettingsConfirmStrip` to `ui/` as the third consumer, and its rewritten Personnel files take the remaining native fields.
- R4 (the Tools copy) is not merged (section 25, row 37). S3-D13 keeps the server's copy, and F193 records it.
- The gate, the PR and the merge follow `.github/agents/orchestrator.agent.md` (**Gate, Batch and Push**, **Selected gate**, **Nightly merge freeze**).

---

## 17. Tracking

**`PROGRESS.md`** (newest first, at the top):

```markdown
**AD-1312 slice 3 (2026-MM-DD), #1366 -- Settings on the shared form family; UI only.**
- Settings sits below the navigation band (the band and the Bridge launcher stay pressable) and ends at the Bridge's edge when the Bridge is open beside it; it fits 390, 768 and 1440 px windows (the section list stacks below 768 px, fields go to one column below 1024 px), and every control outside the Perception, Proactive and Connectors panels is at least 24 by 24 px.
- Shared `Input`, `Select` and `Range` primitives with 24 px width and height floors (#1142 F36): Settings' fields, the Bridge's six named fields and Knowledge's two inputs use them; bool fields are switches; the section rows and the top bar are buttons; the guard's allowlist is empty.
- Close or Escape with unsaved edits asks first (Keep editing / Discard and close); opening another place keeps the edits; closing Settings closes the YAML view, and Escape closes the YAML view first; focus never falls to the page, DISCARD and a saving APPLY included.
- A failed config read shows its status with Retry; a snapshot that fails the validator's checks is a failed read, never a crash; `openSettings(sectionId)` with one GET at boot; the crew room's "Settings → Code Execution" hint opens that section.
- Reset window layout clears the crew room size and the Bridge pin, and nothing else.
- Not claimed: screen readers, touch, Safari and Firefox; the draft across a reload (F192) or across a save that clears edits typed meanwhile (F197); Connectors' and Proactive's native controls (F191).
```

**`DECISIONS.md`:** a standalone, newest-first entry "AD-1312 slice 3", with S3-D1 to S3-D20, each marked "decided by the Architect". S3-D9 notes that it reverses a sub-rule of AD-1308 S2-D2.

**#2034:** F191 to F197 (section 22) in a new comment, after a duplicate search. **#1142:** a comment that F36 is closed by S3 (`Refs #1142`). **#1366:** after the merge, the acceptance progress of section 18 item 8. **Ledger:** from the build worktree root, regenerate (`scripts/gen_ad_ledger.py`), then run `--check`. **`roadmap.md`:** nothing.

---

## 18. Acceptance criteria

0. M0 passes.
1. Every milestone's focused list and the final consolidated run (section 13) are green, with 74 named cases and 80 new runtime tests, and `npx tsc -b` is clean (6.1-8's `@ts-expect-error` lines included).
2. The only pin changes are P1 to P6, each with its reason inline. Every other existing test passes unchanged.
3. The S3 config passes 15 runs, with the escape arrays and browser errors empty and no write delivered or denied. `ad1202`, `ad1308s2b` and S2's spec pass with the counts M4b records.
4. Every string of 4.10 appears where it says and claims no more than its field. The removed strings are gone: `git grep -n -E "Loading config|>Loading…<" -- ui/src/components/settings` (from the build worktree root) finds nothing.
5. A snapshot that fails the checks of section 4.2 is a failed read, never a crash (6.2-8a to q, 6.2-12), and the 422 filter keeps only records with an array `loc` and a string `msg` (6.2-10). A `"str"` kind is accepted (6.2-9).
6. Every row of section 14 (99 rows) fails its named case or browser test, except B32 (expected, class 1). Any other survivor is classified (class 1, 2 or 3) with its evidence. The manifest is complete: every row has its anchor, `old` and `new`, and `old` occurs once.
7. `npm run build` writes only the build worktree's `ui/dist`. `scripts/gen_ad_ledger.py --check` passes.
8. #1366's acceptance after S3:
   - Line 4 ("every field has a visible and programmatic label") is **met for Settings' fields, the Bridge's fields and Knowledge's fields** (Connectors and Proactive keep their `<label>`-wrapped native controls: F191; Personnel is S4).
   - F11, F23, F30, F36 and F81 are closed by S3.
   - The other lines are later cuts.
9. Storage: `git grep -n -E "removeItem|localStorage\.clear" -- ui/src` finds S3's one new `removeItem` (in `presentationState.ts`), and no other line added by S3. No key is added: `git diff 36026cb14 -- ui/src | grep -E "^\+.*(setItem|getItem)\("` finds no new key string.
10. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

---

## 19. Review brief (paste to the Diff Reviewer)

> **Change.** AD-1312 slice 3, UI only. Settings sits below the band, beside an open Bridge, and fits 390, 768 and 1440 px windows. Its fields, section rows and top bar, the Bridge's six named fields and Knowledge's two inputs move onto the new shared `Input`, `Select` and `Range` (and the existing `Toggle`, `Button` and `IconButton`). Settings joins the overlay lifecycle. Close or Escape with a draft asks through a local confirm strip, and opening another place closes Settings and keeps the draft (the host's draft exemption and its unused `settingsDraft` view member are removed). Closing Settings closes the YAML view. DISCARD and a saving APPLY keep focus on the Settings region. The sidebar groups sections in a prototype-free record. The config read moves onto `ResourceState` and `ResourceStatus`, with the validator of section 4.2. `openSettings(sectionId?)` is added, with one read in flight. `resetPresentation` and a Reset window layout control are added. Contract: `prompts/ad-1312-s3-settings-on-the-shared-form-family.md`.
>
> **Properties.**
> 1. `Input`, `Select` and `Range` each render one native element with no wrapper. The caller's style lands on `FIELD_DEFAULTS`, and `boxSizing` and the 24 px `minWidth` and `minHeight` land last. The name is required by type. `Range`'s `type` cannot be overridden.
> 2. `isConfigSnapshot` makes the checks section 4.2 lists and accepts any string `kind`; it does not check `secret_present`, `domain_counts` or `csrf_token`, which are read through `?.` or `??` (S3-D11). A snapshot that fails the checks of section 4.2 is a failed read, never a crash. Each check has a case that fails without it (6.2-8a to q). `_fetchSnapshot` uses it. The 422 filter keeps only an array `loc` with a string `msg`.
> 3. `fetch('/api/config')` is still called with one argument. A call while a read runs joins it only while `loading` is true. A superseded read never lands. A failure leaves `loading` false and `snapshot` null and writes the same `applyMessage` forms as before.
> 4. `openSettings` never resets the draft. A pending section is applied when the snapshot lands, the last call wins, and an unknown id changes nothing. `closeSettings` also sets `yamlOpen` false and keeps the draft. `configRead` is written only by the initial read; the save path's reads replace only `snapshot` (S3-D16).
> 5. `host.ts` loses line 117 and the `settingsDraft` member and projection (`:48,86`), and its doc comment says why. Every other host rule, `HostView` field and close action is unchanged. Only the two test fixtures of P1 and P6 named `settingsDraft`.
> 6. The panel's rect is `settingsRect` and its layout is `settingsLayout` of the width beside the Bridge. Nothing in Settings hides overflow.
> 7. Every row of the focus table (4.9) holds. Where a press removes or disables the focused element, the handler moves focus first (Keep editing, Retry, Keep layout, Reset, DISCARD), APPLY moves it after a save that cleared the draft and only when focus is then on APPLY, `body` or null, or the lifecycle or `useFocusReturnOnClose` restores it (Close, Discard and close, Close YAML). An Escape handled by the strip or the YAML view is `preventDefault`ed, and the panel's lifecycle ignores it.
> 8. `resetPresentation` touches only `PRESENTATION_KEYS`' keys and legacy keys, never throws, and calls every listener even if one throws. The main store's listener writes nothing. No storage key is added. `hxi_chat_history` and `probos.proactive.softDisable` are never touched.
> 9. Every string of 4.10 claims no more than its field.
> 10. The guard's allowlist is empty, it scans the seven Bridge files, the two Knowledge files and the five Settings files, and `SettingsPanel.tsx` is control-free.
> 11. The mutation manifest (section 14, 99 rows) names, for every row, an anchor whose `old` occurs exactly once and a `new`. Each kill names the failing test of the row. B32 is the only expected survivor.
> 12. `SettingsSidebar` groups by a prototype-free record, so a `domain` such as `constructor` or `__proto__` renders as a group and never throws.
>
> **Consumers.** `App.tsx` (the boot load and the deep link); `deepLinkView.ts`, `shipDestinations.ts`, `stations.tsx` (calls without an argument); `host.ts` and its tests; `LiveToolProgress`, `ApprovalWave` and the other readers of `useSettingsStore` (`snapshot`, `loaded`, `loading` keep their meaning); the Bridge's and Knowledge's tests; the specs `ad1202`, `ad1308s2b` and S2's.
>
> **Live probes.** None.

---

## 20. The Captain's live check (after he rebuilds `ui/dist`; no restart; about five minutes)

Each step starts from the state the steps before it leave, named at the end of each step in italics. Use a desktop-sized window.

1. Hard-refresh (Ctrl+F5). *State: the app freshly loaded; Settings closed.*
2. Press **Settings** in the navigation band. Settings opens **below** the band. The band and the Bridge launcher are still visible above it, and the section list is on the left. Focus is inside Settings: the next Tab lands on VIEW YAML. *State: Settings open on the first section, no draft.*
3. Press **Memory** in the section list (or Tab to it and press Enter). Change one field (type a character in a text field, or flip a switch). APPLY and DISCARD light up, and the status bar reads "unsynced (1 drafts)". *State: Settings open on Memory, one draft.*
4. Press **Crew** in the band. The Crew roster opens and Settings closes. Press **Settings** in the band again: your change is still there (the status bar still reads "unsynced (1 drafts)", and the field is marked). **If the change is gone, tell the Architect: it is S3-D9.** *State: Settings open, one draft.*
5. Press Escape. A strip reads "Discard 1 unsaved change?" with **Keep editing** highlighted. Press Enter: the strip goes, and the amber focus ring is on Settings' Close (×). Press Escape again, Tab to **Discard and close**, and press Enter: Settings closes, and the focus ring is on the band's Settings. *State: Settings closed, no draft.*
6. Open the Bridge (the launcher at the top right), then press **Settings** in the band. Settings ends at the Bridge's left edge, and both are usable. Close Settings (×). *State: Settings closed, the Bridge open.*
7. Pin the Bridge (its pin control), then open **Settings** and press **Reset window layout** at the foot of the section list. The strip says what it resets. Press **Reset**: "Window layout reset." appears, and the Bridge's pin shows unpinned. *State: Settings open, the Bridge unpinned, the room size at its default.*
8. (Only if a crew member's code execution is off on this vessel; skip otherwise.) Open that crew member, then their **Work** tab, and press **Settings → Code Execution**. Settings opens on Code Execution. *State: Settings open on Code Execution.*

Optional: narrow the window to about 400 px. The section list sits above the fields, each label above its control, and nothing scrolls sideways.

---

## 21. PR text rules

The subject carries no `AD-`/`BF-` and none of close, fix or resolve. For example: `HXI: Settings on the shared form family (slice 3)`.

Body:
- UI only; rebuild `ui/dist`, no restart.
- The decisions the Captain can overrule, each "decided by the Architect", each with what overruling it costs. Enumerate the cost by `git grep` of its strings, names and test ids at the built HEAD, `ui/e2e` included; section 28 records the sites, and this contract's sites are below:
  - **The draft outlives the window** (S3-D9; the most likely to be overruled). The sites, from the Grep of section 25 row 71 (re-run it at the built HEAD; section 28 records the result):
    - **Code:** restore the reopen reset in `openSettings` (row B10's mutant text) and a Settings draft exemption in `host.ts`, which now also needs `HostView.settingsDraft` and its projection re-added (`:48,86`; S3-D17) and its fixture members in `host.ad1308s2.test.ts` and `host.pin.ad1308s3e.test.ts`. Correct the comments 4.2 prescribes in `openSettings` ("opening never resets the draft") and 4.3 prescribes in the host's doc comment.
    - **Tests:** revert P1 to P3 and P6; re-value 6.2-3, 6.2-13 and 6.5-11's last bullet.
    - **Mutation row B10:** rewrite or drop it; after the revert its mutant would be the restored reopen reset (an equivalent mutant). **Row B14 stays a valid row:** its mutant skips Settings unconditionally, while the restored rule skips Settings only with a draft, so it is not the restored code. After the revert 6.1-8 (`host.ad1308s2.test.ts:123-126`, a clean Settings closes) still kills it; 6.2-13 and P1 to P3, re-valued to keep a drafted Settings open, no longer do, so its "Must fail" cell becomes 6.1-8 alone.
    - **Documents:** the one-line summary; section 0 ("Edits are not lost by accident"); sections 2 and 3 (S3-D9, S3-D17); 7 (the last row); 12 (the second bullet); 17 (PROGRESS bullet 3); 19 (the change paragraph and properties 4 and 5); 20 (step 4); 22 (F192); 24 (X1) and 26 (item 3).
    - Then a surface opened from the band sits under a drafted Settings again, which needs its own follow-up and fix (z-order or keep-on-top).
  - **bool fields as switches** (S3-D2). One `Toggle` in `SettingsMain.tsx`; 6.4-2 and P4.
  - **The confirm strip** (S3-D8). `SettingsConfirmStrip.tsx`, the panel's `requestClose`, `keepEditing` and `discardAndClose`; 6.5-5 to 6.5-8, 6.5-11 and E2.
  - **The layout thresholds** (S3-D5). Three constants in `settingsLayout.ts`; 6.3-1, 6.3-3 and 6.4-5; E1.
  - **The Bridge fields on the primitives** (S3-D4). Six lines in three Bridge files, the guard's allowlist (P5) and 6.8-1.
  - **The reset control** (S3-D12). The sidebar block, `resetPresentation` and the two listeners; 6.6-1 to 6.6-6 and E5.
  - **Focus after DISCARD and APPLY** (S3-D14). The top bar's `discard` and `apply` wrappers and the `focusSinkRef` prop; 6.5-12, 6.5-13, rows C30 to C33, C35 and E7, and E2's DISCARD step.
- Review rounds, `Size findings: <n>`, and the broad gate's label and kind per **Selected gate** (`full`, or `selected` with its target count).
- It ends with `Refs #1366.` and `Refs #1142` (F36, P-D6).

Before the merge the orchestrator runs `scripts/nightly_status.py --check-merge`.

---

## 22. Follow-ups (filed on #2034 after the merge, with a duplicate search; the search run for this draft is section 25, rows 40, 41 and 70)

| # | Finding | Evidence | Severity | Owner |
|---|---|---|---|---|
| F191 | Connectors' 9 and Proactive's 1 native controls are not on the primitives. Each is named by a wrapping `<label>`. Measured: Proactive's checkbox is 13 × 13 px; Connectors' subsection button is 24 px tall at 390 px only. | `ConnectorsSection.tsx:110,302,316,334,344,357,367,379,397`; `ProactiveStatusSection.tsx:90`; row M (report section 4) | Low | a Settings follow-up slice |
| F192 | The draft lives in memory only, so a reload loses it. S3-D9 makes it outlive the window; a reload is still a silent loss, and so is an edit typed while an APPLY is outstanding (F197). | `useSettingsStore.ts:46-47,196-199` | Low | S4 (drafts) or later |
| F193 | The Tools section's server copy still says "forward marker AD-741-2". R4 (#1366) is not merged. | `src/probos/settings/section_registry.py:453`; row 37 | Low (UX-19) | the main lane (R4) |
| F194 | Knowledge covers the side-by-side Bridge below about 1270 px: its rect spans x 90 to 890 (`recordsRect.ts:13-15`) and the Bridge starts at `innerWidth − 380` (`BridgePanel.tsx:381`). Computed, not measured. | as cited | Medium | the next knowledge slice |
| F195 | The profile's "Configured globally in Settings -> LLM Tiers." note is server text, not a link; `openSettings('llm_tiers')` now exists. | `src/probos/routers/agents.py:1786`; `section_registry.py:84-85` | Low | the main lane plus a UI line |
| F196 | The Perception section, registered at runtime, gives `perception.vision_supervisor_strategy` the kind `"str"`, which is outside `FieldKind`. It renders as free text, where the description lists five values. The measurement's fixture missed the section (it imported only the config router), so 13 sections were measured where a running vessel serves 14 (the UX review counted 14). | `src/probos/perception/__init__.py:147-151,202`; `section_registry.py:39-45,560-567`; `api.py:325,374`; `docs/development/hxi-live-ux-review-2026-09-07.md:562` | Low | the main lane (kind `enum` with the five values) |
| F197 | A successful APPLY clears the whole draft, including fields edited after its patch was built. `applyDraft` builds `patch` from the draft, then can await a token GET, a second POST after a 403 and a post-save GET before a 200 sets `draft: {}` and `draftCount: 0`. Pre-existing; any Captain who edits a field while a save is outstanding loses that edit silently. Out of S3: `applyDraft`'s rules are not changed (section 11, S3-D20). | `useSettingsStore.ts:209-212` (patch), `:216-228` (token GET), `:233-242` (POST, 403 retry), `:245` (post-save GET), `:257,267,277` (draft cleared); review round 1, filing (a) | Medium | a Settings follow-up slice (or S4's drafts) |
| F198 | The Select case 6.1-5 would also pass for an uncontrolled select: it starts at the first option and changes the native selection with `user.selectOptions`, so a `<select>` that ignored its `value` prop would still pass. Fix: change the controlled value through props without a selection event, and assert that the native select follows. Today the Bridge consumer test is what pins the controlled value. A weakness of a new test, recorded and not repaired. | `formPrimitives.ad1312s3.test.tsx:32-47` (`RankSelect`) and `:111-126` (the case); the protection is `BridgeSystemComms.ad1202.test.tsx:230-231`; M1 (`3ffce327e`), review round 1 | P3 (injected-only) | the next form-family slice or a test-quality slice |
| F199 | The boundary controls of case 6.2-8 are incomplete. Missing: a `domain_order` array with a mixed member (replacing its check with an array-only check survives), a null root, an array-valued `config`, and a valid enum premise for row 8p (it changes `kind` and `enum_values` together from a valid text baseline). Fix: extend the existing 6.2-8 rows and premises. | `settingsStore.ad1312s3.test.ts:116-138` (rows a to q; row p at `:131-137`); `useSettingsStore.ts:134` (`isConfigSnapshot`) and `:138` (the `domain_order` check); M2 (`150e31804`), review round 1, R2 | P2 (injected-only) | the next form-family slice or a test-quality slice |
| F200 | The browser spec's `afterEach` does not require the denied-read list to be empty. It attaches `deniedHttp` to the report, and its assertions are that `escapedHttp`, `escapedSockets` and `browserErrors` are empty, that the test's own anchor read (`GET /api/config`; the workspace read in E4) was delivered and that no write was delivered or denied; E1 also requires the Proactive status read and the mail-folders read to be delivered, and `GET /api/connectors/scan-config` has no delivery assertion, so a failed scan-config read would leave the Connectors panel silently on its `DEFAULT_CONFIG`. Fix: assert that `denied` is empty in `afterEach` (S2's spec tolerated denied app-chrome reads; this spec's fixtures answer the seven reads that the first runs showed denied). | `ad1312s3-settings.spec.ts:246-261` (`afterEach`) and `:133,196` (`SCAN_CONFIG`); `ConnectorsSection.tsx:49,174,184` (`DEFAULT_CONFIG`, the initial state, the read); M4b (`508b2a704`), review round 1, finding 2 | P2 (injected-only) | the next form-family slice or a test-quality slice |

Not worsened: F152, F154 to F190. **F187** (Retry in the shared `ResourceStatus` drops focus) is avoided locally for Settings, as S2 did for Records (4.9 row 8); the shared view stays as it is.

---

## 23. Prior Art and Blind Spots

Date used for overdue checks: **2026-12-13**.

| Source | Decision | Reason |
|---|---|---|
| WAI-ARIA APG Switch pattern ([w3.org](https://www.w3.org/WAI/ARIA/apg/patterns/switch/), [example using an HTML button](https://www.w3.org/WAI/ARIA/apg/patterns/switch/examples/switch-button/)) | **Adopt** for bool fields (S3-D2) | A `<button role="switch" aria-checked>` named by a visible label through `aria-labelledby`; Space toggles. This is exactly `Toggle.tsx`. |
| WCAG 2.2 SC 2.5.8 Target Size (Minimum) ([Understanding](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html)) | **Adopt** the 24 × 24 CSS px floor | Already the floor of `Button` (`tokens.ts:27`). The inline-link exception is not used: the Work-tab link is a `Button`. |
| Cloudscape "Unsaved changes" pattern ([cloudscape.design](https://cloudscape.design/patterns/general/unsaved-changes/)); NN/g on confirmation dialogs ([nngroup.com](https://www.nngroup.com/articles/confirmation-dialog/)) | **Adapt** | Confirm only when there is something to lose (no draft, no strip); a specific question with action-word buttons (W1 to W3); no "don't ask again". Adapted to an inline strip, not a modal, because Settings is non-modal and #1142 F6 owns modals. |
| The lane's own patterns: `useOverlayLifecycle` and `useFocusReturnOnClose` (`overlay.ts:65-164`), Knowledge's lifecycle and viewport (`KnowledgeBrowserPanel.tsx:67-108`), `Button`'s floors (`Button.tsx:66-85`), S2's Retry focus rule (S2 section 4.3) | **Adopt** | One lifecycle, one floor rule and one focus class across the lane. |
| `docs/research/` | **Checked; nothing applies** | A Grep for unsaved, settings panel, form control and target size found no file (section 25, absence 8). |
| `docs/research/reference-projects.md` | **Considered; none relevant** | Its rows are agent frameworks, memory systems and agent protocols (rows 28 to 77), none a form or settings UI. Overdue rows (MCP Apps, last 2026-04-08; AG-UI, never) were considered and deferred: not about forms. No row was examined, so none is updated. |
| UX review UX-19 (`docs/development/hxi-live-ux-review-2026-09-07.md:558-573`) | **Adopt** its "link denials directly to the relevant policy" as the motive for `openSettings(sectionId)`; its "14 sections" is the evidence for F196 | — |

**Blind spots named:**
- A running vessel's Perception section with a `"str"` kind, which a strict validator would have turned into a failed read on the live vessel (S3-D11, F196).
- The measurement's 13-section fixture (F196; E1's fixture adds the section).
- Close during an in-flight APPLY (X5).
- The room component rewriting its size after a reset (S3-D12, E5).
- The Bridge's 380 px reducing Settings to 420 px at 800 px (S3-D5 uses the width beside the Bridge).
- BF-300's camera padding at 390 px (X6).
- Four local copies of `readViewport` (section 2's table).
- Added after review round 1: DISCARD and a saved APPLY disabling the focused button (S3-D14); the YAML view left open across a close of Settings (S3-D15); `configRead` and `snapshot` diverging after a save (S3-D16); a `domain` named like an `Object.prototype` member (S3-D19); a saved APPLY clearing newer edits (F197).

---

## 24. Risks not closed

| # | Risk | Mitigation |
|---|---|---|
| X1 | The Captain overrules S3-D9. | Section 21 gives the cost and its enumerated sites (section 25, row 71). |
| X2 | The Perception section's own panel (`PerceptionLivePanel`) overflows at 390 px. It was not measured (F196). | E1 asserts overflow in every section, including Perception's; a failure is returned as a finding, not hidden. |
| X3 | jsdom has no layout, so all geometry is proven only in the browser spec (E1). | Section 7. |
| X4 | Touch, screen readers, Safari and Firefox are not run. | Not claimed. |
| X5 | Close during an in-flight APPLY: the save operation is under way (it may still be awaiting its token GET, the second POST after a 403, or the post-save GET: `useSettingsStore.ts:216-245`), `draftCount` is still non-zero, and "Discard and close" discards the local draft while the save may still succeed. On reopen the status bar shows the save's answer. A 200 also clears any field edited meanwhile (F197). | Not changed by S3 (`applyDraft` is out of scope, section 11). The window is the whole APPLY operation, not one POST. |
| X6 | BF-300's `paddingRight: 190` (`SettingsTopBar.tsx:30`) may be unnecessary once Settings starts at 40 px: the camera indicator sits at top 8. | Kept. The top bar wraps, so Close stays reachable (E1 asserts `toBeInViewport`). |
| X7 | `import probos.perception` may fail in the Builder's environment, so E1's fixture cannot include Perception. | Returned as a finding (section 9), never silently skipped. |
| X8 | A test outside the 5.5 list depends on the reopen reset or the draft exemption. | M2's focused list includes all 12 test files that name `draftCount` or `settingsDraft` (section 25, row 45; the first draft's list missed four Settings tests). |
| X9 | APPLY's focus rule (S3-D14) is proven in jsdom only: a browser APPLY would be a write, which section 9's isolation forbids. A browser drops a disabled element's focus to `body` (`Button.tsx:53-56`). jsdom keeps a disabled element as `document.activeElement`: its getter returns `_lastFocusedElement \|\| body` with no disabled check (`jsdom/lib/jsdom/living/nodes/DocumentOrShadowRoot-impl.js:7-23`), and user-event compensates for it ("Browser does not yield disabled elements as document.activeElement - jsdom does", `@testing-library/user-event/dist/cjs/utils/focus/getActiveElement.js:10`). So 6.5-12 and 6.5-13 (a) and (b) reach only the APPLY branch of `dropped`. The rule accepts both. | 6.5-13 (c) blurs APPLY so that the premise is `body`, the browser's case (row C35); 6.5-12 and 6.5-13 (a) and (b) pin the APPLY branch, the refused save and the moved-away case; E2 proves DISCARD's half in Chromium. |
| X10 | Other server strings used as plain-object keys elsewhere in Settings (for example `getNested` over `config` by `field_id`) were not audited in round 1. | Out of S3's findings; S3-D19 fixes only the sidebar's grouping, which the reviewer traced to a render throw. |

---

## 25. Verified Against Codebase (2026-12-13, `36026cb1475e4f929c2b954d9d4a46ebd7d49452`)

Run by `claude-architect` through the bridge, in `D:\ProbOS-worktrees\speech-hxi-s3` (branch `feat/ad-1312-s3-20261213`), with Read, Grep (ripgrep), Glob, `git`, `gh` and WebSearch. No test, build, install or script was run. Line numbers are those of the commit above. Every path and command in this section is relative to the worktree root, and M0 re-runs them from the build worktree root (section 13). Row classes for M0: *snapshot* rows record GitHub state; *provenance* rows record what the draft read; every other row is a code-state check.

| # | Command or read | Result |
|---|---|---|
| 1 *(provenance)* | `git log -1 --format="%H %s" HEAD`; `git status --short` | `36026cb1475e4f929c2b954d9d4a46ebd7d49452 Merge pull request #2140 from seangalliher/feat/ad-1312-s2-20261212`; clean |
| M *(provenance)* | The measurement: `C:\Users\seang\.copilot\session-state\d5af8105-…\files\hxi\measure-1312s3-settings.md` and `.json` (tree `36026cb14`, 2026-12-13; Chromium against Vite dev modules; commands in its section 10: `npx playwright test -c playwright.ad1312s3.config.ts --workers=1 --reporter=list` through the capped runner, 9 of 9 passed; the snapshot from `probos.routers.config.get_config` with `SystemConfig()`) | **Premises:** 13 sections, 89 fields (bool 29, text 28, float 12, int 8, secret 7, enum 3, readonly 2; JSON `meta.snapshot.kinds`); 89 rendered = 89 in the snapshot; 80 interactive. **Totals (report section 3):** interactive under 24 px tall 80/80 at 390, 768 and 1440; overflowing the viewport 89/89, 29/89 and 0/89; sections scrolling sideways 13/13, 9/13 and 0; unnamed 0. **At 768:** the 29 are the 28 text inputs (240 + 16 + 320 = 576 > 440 content) and `system.log_level` (right edge 891). **At 390:** main pane 110 px (content 62), `scrollWidth` 611. **Window (section 5):** fixed, inset 0, z 30, no role; band items reachable 0/2, 0/2 and 0/5; at 390 VIEW YAML and DISCARD overlap the band; focus after opening `body`, `body`, and the covered band button. **Top bar:** 39 px (50 at 390, labels wrapped), page `scrollWidth` = 390. **Close and Escape (section 6):** Escape does nothing; Close drops the draft silently. **Keyboard (section 7):** 4 Tabs from VIEW YAML to the first field; section rows not in the Tab order. **Checked by the Architect:** the field count equals the registry (row 12); the fixture's `config` trim cannot change a size, because Settings reads `config` only through `getNested` (`SettingsMain.tsx:14-22,299,312`). **What it could not measure** (its section 9): Perception, the expanded M365 panel, and opening another surface with a draft. **Premise gap found by the Architect:** its "the registry has no perception section" holds for the static tuple only (rows 13 to 16). |
| 2 | Read `ui/src/components/settings/SettingsPanel.tsx` (50 lines) | `:23-25` fixed, inset 0, z 30; `:37-38` "Loading config…"; `:35-47` children |
| 3 | Read `ui/src/store/useSettingsStore.ts` (326 lines) | `:63` `openSettings: () => Promise<void>`; `:95-103` `_fetchSnapshot`; `:134-157` `loadSnapshot` (`:135` skips when loaded or loading); `:159-192` `openSettings` (`:164-166` the draft reset; `:169` no `loading` check; `:182` `sections[0]`); `:194` `closeSettings`; `:280-285` the 422 branch (`:283` `body.errors ?? []`) |
| 4 | Read `SettingsMain.tsx` (335 lines) | `:49,55,73,98,129,162` the kinds; `:100` enum group no wrap; `:131,164` native inputs; `:156,181` widths 180 and 320; `:199` label cell 240; `:231` "Loading…"; `:244` `err.loc.filter`; `:294-296` custom sections; `:308-318` Perception gating |
| 5 | Read `SettingsSidebar.tsx` (206 lines) | `:43-44` 280 px; `:87-106` the search input (`aria-label` "Search settings"); `:127-149` rows are `div onClick`; `:186-202` Open YAML editor |
| 6 | Read `SettingsTopBar.tsx` (263 lines) | `:30` BF-300 padding; `:46-111` four native buttons; `:108` "Close settings"; `:153` status bar null without a snapshot; `:172` `config_path` printed; `:226-237` the YAML close, no name |
| 7 | Read `ui/src/components/ui/{Button,Toggle,Field,useField,IconButton,ResourceStatus,overlay,tokens}.tsx?` | `Button.tsx:66-85` the floor order; `Toggle.tsx:18-20`; `Field.tsx:41-56`; `useField.ts:20-38`; `ResourceStatus.tsx:20-45`; `overlay.ts:65-140,145-164,128` (Escape skips a prevented event); `tokens.ts:27,29-35` |
| 8 | Read `ui/src/utils/resourceState.ts` (166 lines) | `:30-48` idle, loading, failed; `:62-85` `classifyResourceResponse`; `:155-166` `resourceMessage` |
| 9 | Grep `useOverlayLifecycle\|Escape\|onKeyDown\|closedSurfaceProps\|role="dialog"` in `ui/src/components/settings` (first answer; re-read of the five files above confirms no match in their text) | 0 matches |
| 10 | Read `ui/src/navigation/host.ts` (157 lines, row 56) | `:25` `HostSurface`; `:31` 800; `:48,86` `settingsDraft`; `:54` SLOT; `:113` the Bridge joins below 800; `:116-117`; `:130-139` CLOSE |
| 11 | Read `ui/src/layout/presentationState.ts` (96 lines, row 56); Grep `readPresentation\|writePresentation\|ROOM_SIZE\|BRIDGE_PINNED` non-test | `:29-34` ROOM_SIZE with legacy; `:37-41` BRIDGE_PINNED; `:44` `PRESENTATION_KEYS`; `:71-75` copy-back. Consumers: `useStore.ts:56,1784,1787`; `AgentProfilePanel.tsx:31,143,144` |
| 12 | Grep count `FieldDescriptor\(` and `section_id="` in `src/probos/settings/section_registry.py` | 89 and 13; the 89 matches lie at lines 73 to 463, each inside a section's `fields` (listing read) |
| 13 | Grep `insert_section\|FieldDescriptor\(\|section_id=` in `src/probos/perception/__init__.py` | `:16` import, `:44` `section_id="perception"`, 18 `FieldDescriptor(` (`:55` to `:187`), `:202` `insert_section(_PERCEPTION_SECTION, before="avatars")` |
| 14 | Read `src/probos/perception/__init__.py:140-155`; Grep kinds | `:147-151` `"perception.vision_supervisor_strategy"`, kind `"str"`; the other 17 are bool, int and float |
| 15 | Grep `perception` in `src/probos/api.py`; `from probos.perception import` in `src/probos/routers/perception.py` | `api.py:325` imports the router module, `:374` includes it; `routers/perception.py:29` imports the package |
| 16 | Read `docs/development/hxi-live-ux-review-2026-09-07.md:558-573` | `:562` "Settings offers 14 sections" |
| 17 | Read `src/probos/routers/config.py:200-332` | `:207-228` `_section_payload` sends `kind` as is; `:231-248` GET (no availability envelope); `:294-303` 422 errors with `loc`, `msg`, `type`; `:325-330` 409 errors without `msg` (never read: only 422 sets `applyErrors`, row 3) |
| 18 | Read `ui/src/App.tsx:78-147` | `:84` `loadSnapshot`; `:93` `applyDeepLinkView`; `:100-102` address readers; `:104-106` host; `:135` `<AgentProfilePanel />`; `:137-144` panel order |
| 19 | Grep `openSettings\(\|closeSettings\(\|loadSnapshot\(` in `ui/src` excluding `__tests__` | `MobileShell.tsx:102`, `App.tsx:84`, `CompactApp.tsx:131`, `deepLinkView.ts:85`, `host.ts:138`, `shipDestinations.ts:49`, `stations.tsx:214`, `LiveToolProgress.tsx:23` |
| 20 | Read the tests `SettingsPanel.test.tsx:1-215`, `SettingsLabels.ad1202.test.tsx:100-252`, `useSettingsStore.bf999.test.tsx:1-191`, `bf1000.test.tsx:196-220`, `PerceptionParentChild.test.tsx:96-141`, `LiveToolProgress.test.tsx:155-179`, `ApprovalWave.test.tsx:215-244` | fake responses `SettingsPanel.test.tsx:97-104`; P4 at `SettingsLabels:160-175`; the search pin `:213-220`; GET counting `bf999:131,171,184`; `fetch` one argument `LiveToolProgress:175`; one GET on failure `ApprovalWave:240` |
| 21 | Read `host.ad1308s2.test.ts:110-123,318-339,360-387`; `hostPaths.ad1308s2.test.tsx:350-366` | P1, P2 and P3 as quoted; `:365-386` unaffected |
| 22 | Grep `settingsDraft\|draftCount` in `ui` (excluding `node_modules`) | **43 lines in 15 files** (corrected in round 1; the first draft said 37): see row 45 |
| 23 | Read `ui/src/components/ui/__tests__/convertedAreas.guard.test.ts` (275 lines) | `:28` NATIVE_FIELD; `:31-38` six entries; `:59` CONTROL_FREE; `:65` the regex; `:154-156` the import premise; `:240-250` "exactly six" |
| 24 | Grep `<(input\|select\|textarea)\b\|reasonControl\|…` in the three Bridge files; reads `BridgeSystem.tsx:122-141`, `BridgeCommunications.tsx:55-109`, `BridgeEnvironment.tsx:118-185` | the six fields at `BridgeSystem:128`, `BridgeCommunications:60,78,95`, `BridgeEnvironment:127,166`; `:137` `maxWidth: 240` |
| 25 | Read `BridgeEnvironmentFeed.ad1202.test.tsx:371-401,478-546` | `:544` each field's `style.minHeight` is `24px`; `:524-525` the six names |
| 26 | Grep `<(input\|select\|textarea)\b` in `ui/src/components/knowledge` and `ui/src/components/settings` | `FilterRail.tsx:156`, `KnowledgeSearchBox.tsx:48`; Settings: `SettingsMain:131,164`, `SettingsSidebar:87`, `PerceptionLivePanel:427`, `ProactiveStatusSection:90`, `ConnectorsSection:110,302,316,334,344,357,367,379,397`, and one test line (`SettingsLabels.ad1202.test.tsx:224`) |
| 27 | Read `PerceptionLivePanel.tsx:418-467` | `:427-448` the one select (`aria-label` `:429`); `:450-453` is a button (`aria-label` "clear binding for …"), not a second select as the report's section 8 says |
| 28 | Read `KnowledgeBrowserPanel.tsx:60-151`; `shell/navAnchors.ts` (23 lines); `shell/topBand.ts`; `BridgePanel.tsx:376-411`; `BridgeLauncher.tsx` (Grep) | `:67-70` readViewport; `:93-100` lifecycle; `:143-148` root; `navAnchors.ts:16-23`; `TOP_BAND_BOTTOM = 40`; `BridgePanel:381,400-408`; launcher `:35-38` top 12, right 12, `z.launcher` |
| 29 | Read `WorkspaceFolder.tsx:1-125`; `WorkspaceFolder.test.tsx:1-50`; Grep `ProfileWorkTab\|{ key: 'work'` | `:65-67` `_hint`; `:102` the hint; test `:38` "disabled"; `ProfileWorkTab.tsx:451`; `AgentProfilePanel.tsx:37` the Work tab, `:883` |
| 30 | Grep `(Settings\w*\|useSettingsStore\|host\|presentationState\|WorkspaceFolder\|FilterRail\|KnowledgeSearchBox\|PerceptionLivePanel\|Bridge(System\|Communications\|Environment)\|useStore\|AgentProfilePanel)\.tsx?\?raw` in `ui/src`; read `AgentProfilePanel.ad1074a.test.tsx` (Grep) | the guard (3 Bridge files) and `AgentProfilePanel.ad1074a.test.tsx:5` (assertions `:9-21`, none on S3's lines) |
| 31 | Grep `import\.meta\.glob` in `ui/src`; read `singleEntry.guard.ad1308.test.ts` | one file; it polices `openAgentProfile`, `openGroupChatThread` and `openWardRoom` only |
| 32 | Read `ui/e2e/ad1202-bridge-shell.spec.ts:450-505`; `ad1308s2b-band.spec.ts:370-414`; Grep `settings-\|openSettings\|view=settings` in `ui/e2e` | only `ad1202` opens Settings (`:457`), presses rows by `.click()` (`:488`) and expects the named controls (`:501-504`); `ad1308s2b:386,392,403` list band items |
| 33 | Grep `^(test\(\|const \|function \|…)` in `ui/e2e/ad1312s2-knowledge.spec.ts`; read `:1-12`, `:224-257` | the setup's parts and ranges as named in section 9; `fixtures()` first-load keys `:227-244` |
| 34 | Grep `section_id="execution"\|label="Code Execution"` and `AD-741-2` in `section_registry.py` | `:221-222`; `:453` |
| 35 | Grep `LLM Tiers` in `src/probos` | `routers/agents.py:1734` (a docstring) and `:1786` (the note F195 names); `section_registry.py:85` |
| 36 *(snapshot)* | `gh issue view 1366 --comments \| grep -o -E "F19[0-9]\|F18[0-9]\|R[4-9]\b"` | F181, F182, F183 and F187 to F190 (not F184 to F186), R4 to R7; no F191 to F199 (re-run in round 1: same) |
| 37 *(snapshot)* | Grep `AD-741-2` at the base (row 34) and the first answer's `gh search issues "domain_allowlist"` | R4 not merged: the copy is unchanged |
| 38 | Grep `\b(5219\|5221\|5223)\b` in `ui` excluding `node_modules` | only 5219 (S2's pair and spec); 5221 free |
| 39 | Grep `"strict"\|noUnused…` in `ui/tsconfig*.json` | `strict: true`; `noUnusedLocals: false` |
| 40 *(snapshot)* | `gh issue view 2034 --comments \| grep -o -E "F19[0-9]" \| head -20` | five lines, each `F190`; no F191 to F199 |
| 41 *(snapshot)* | row 36 | as row 36 |
| 42 | Read `recordsRect.ts` (20 lines) | `:13-15` width 800 from left 90 |
| 43 *(provenance)* | WebSearch (3 standard queries; not re-runnable as a code-state check): the APG switch pattern; unsaved-changes confirmation patterns; WCAG 2.2 SC 2.5.8 | section 23's sources |
| 44 | Glob `prompts/ad-1308-s2a*.md`; Grep `S2-D2.*(draft\|unsaved)\|unsaved edits\|settingsDraft` and `^\| S2-D2` in it; read `:90-94` | `prompts/ad-1308-s2a-one-place-at-a-time.md`: `:29` "never closed by the host: Settings with unsaved edits"; `:93` the decisions heading "decided by the Architect"; `:98` S2-D2; `:177` the skip rule |
| 45 | Grep count `settingsDraft\|draftCount` in `ui` (excluding `node_modules`) (round 1) | 43 lines in 15 files: production `useSettingsStore.ts` (9), `SettingsTopBar.tsx` (5), `host.ts` (3); 12 test files: `useSettingsStore.bf999` (3), `.bf1000` (4), `SettingsPanel.test` (2), `SettingsLabels.ad1202` (1), `ProactiveSection` (1), `PerceptionParentChild` (2), `sections/__tests__/PerceptionLivePanel.modeSection` (1), `host.pin.ad1308s3e` (1), `host.ad1308s2` (4), `liveToolProgress.shells` (2), `hostPaths.ad1308s2` (3), `profile/__tests__/LiveToolProgress` (2) |
| 46 | Grep count `SettingsTopBar\|SettingsStatusBar\|YamlModal` in `ui`, glob `*.{test,spec}.{ts,tsx}` (round 1) | 0 |
| 47 | Read `ui/e2e/ad1312s2-knowledge.spec.ts:1-70,220-430`; Grep its top-level declarations (round 1) | `AppState` `:50-59` (`connected`, `agents` and six Knowledge members: `openNotebooks`, `selectNotebookAuthor`, `knowledgeBrowserOpen`, `knowledgeBrowserLoading`, `knowledgeBrowserFilters`, `knowledgeBrowserSelectedPath`; corrected in round 2, row 77); the lines below are declaration lines, and section 9's ranges start at the comment above a declaration where it has one (row 77); `fixtures()` `:224-257`, first-load entries `:227-244` (16 elements, 23 keys; `:221` "The first 23 keys"); hooks `:284-312`; `deliveredTo` `:314-316`; `rosterHolds` `:318-320`; `nav` to `focusIn` `:322-328`; `openApp` `:330-338` (reads `connected`, calls `rosterHolds`); `openNavigate` `:341-352`; `openFromBand` `:357-368`; Knowledge locators `:370-379`; `openNotebooksFromBridge` `:383-396`; `tabUntilFocused` `:401-411`; `markNode`/`isMarked` `:414-415`; `reportBox` `:418-424`; `depsDirectory` `:82`, `missingDependencyFiles` `:85` |
| 48 | Read `ui/e2e/_helpers.ts:125-164,200-278` (round 1) | `:139` a fixture may return `unknown \| Promise<unknown>`; `:235` `const response = await fixture(request);`; `:239-240` fulfil, then record the delivery; `:120` `fixtureStatus` |
| 49 | Read `src/probos/settings/section_registry.py:64-83`; `SettingsMain.tsx:95-129` (round 1) | System: `system.name` text, `system.version` readonly, `system.log_level` enum of 6 (`:73-80`); the enum renders one `button` per option inside its group (`:100-127`) |
| 50 | Read `ui/src/store/useSettingsStore.ts:90-325` (round 1) | `_fetchSnapshot` `:95-103`; initial state `:106-122` (`yamlOpen: false,` `:114`); `closeSettings` `:194`; `discardDraft` `:201-202`; `applyDraft` `:204-309`: patch `:209-212`, token GET `:216-228` (`snapshot` replaced `:228`), POST `:233-240`, 403 retry `:242`, post-save GET `:245`, `snapshot` replaced `:262`, draft cleared `:257,267,277`; `closeYaml` `:325`. (The review brief cited `:227,263` for the two `snapshot` writes; they are `:228,262`.) |
| 51 | Read `ui/src/components/ui/Button.tsx:45-85` (round 1) | `:53-56` "a focused button that becomes disabled drops focus to `body`"; `:80-81` `minWidth` and `minHeight` floors |
| 52 | Read `SettingsTopBar.tsx:14-111,186-262` (round 1) | DISCARD `:62-78` (`onClick={discardDraft}` `:63`, `disabled={!dirty}` `:64`); APPLY `:79-96` (`disabled={!dirty}` `:81`); Close `:97-111`; `YamlModal` `:186-262` (no `flexWrap`, no `preventDefault`, no backdrop handler) |
| 53 | Grep `settings-topbar-(apply\|discard)` in `ui` excluding `node_modules` (round 1) | `SettingsPanel.test.tsx:167-168,174-177` (native `.disabled`), `:188`; `bf999:300,304`; `bf1000:96,153,156`; `SettingsLabels.ad1202.test.tsx:242` |
| 54 | Grep `settingsDraft` in `ui` excluding `node_modules` (round 1) | `host.ts:48,86,117`; `host.ad1308s2.test.ts:29,117`; `host.pin.ad1308s3e.test.ts:34` |
| 55 | Read `host.pin.ad1308s3e.test.ts:18-42`; `host.ad1308s2.test.ts:14-38,110-123` (round 1) | each `view()` returns a `HostView` literal (`:23-38`; `:18-34`); 6.1-7 `:116-121`; 6.1-8 `:123` |
| 56 | `wc -l ui/src/navigation/host.ts ui/src/layout/presentationState.ts ui/src/components/settings/SettingsSidebar.tsx` (round 1) | 157, 96, 206 |
| 57 | Read `presentationState.ts` (round 1) | `:44` `PRESENTATION_KEYS`; `:68,72` `return spec.fallback;`; `:71` `readValid(store, spec.legacyKey, spec.validate)` |
| 58 | Read `AgentProfilePanel.tsx:138-147` (round 1) | `:143` `useState<RoomSize>(() => readPresentation(ROOM_SIZE))`; `:144` the `[size]` write effect |
| 59 | Read `SettingsSidebar.tsx:8-43,104-128` (round 1) | `:32` `const byDomain: Record<string, SectionDescriptorDTO[]> = {};`; `:34-35` grouping and `.push`; `:108-110` lookup by `domain_order` |
| 60 | Grep `^\s*(it\|test)(\.each)?\(` in `SettingsLabels.ad1202.test.tsx` (round 1) | 7 cases (`:126,138,160,177,194,213,222`) |
| 61 | Grep `LLM Tiers` in `src/probos` (round 1) | `section_registry.py:85`, `routers/agents.py:1734,1786` |
| 62 | Read `shipDestinations.ad1308s2b.test.ts:74-78` (round 1) | `:77` `toHaveBeenCalledTimes(1)` |
| 63 | Grep `toHaveBeenCalledWith\('/api/config'` in `ui/src` (round 1) | `LiveToolProgress.test.tsx:175` only |
| 64 | Read `FilterRail.tsx:28-41` (round 1) | `inputStyle` `:30-40` has no `minHeight` |
| 65 | Read `convertedAreas.guard.test.ts:40-66,145-157`; Grep `tabIndex\|onKeyDown\|onClick\|rule: '` in it (round 1) | `CONVERTED` `:52-56`; `CONTROL_FREE` `:59`; `SHARED_CONTROL_IMPORT` `:65`; the `it.each` over non-control-free files `:154-156`; a keyboard handler on a region is allowed (`:182`) |
| 66 | Grep `minWidth\|minHeight\|toHaveStyle` in `BridgeEnvironmentFeed.ad1202.test.tsx`; `minWidth\|minHeight` in `components/knowledge/__tests__` (round 1) | `:535-536` buttons' `minWidth` and `minHeight`; `:544` fields' `minHeight` only; Knowledge tests: none |
| 67 | Read the plan `:103-105` (round 1) | `:105` "F36 primitives with mounted consumers (Settings' `FieldRow`, the Personnel and Knowledge fields left over)" |
| 68 | Grep `bridgePinned` in `ui/src/store/useStore.ts`; `ROOM_SIZE\.fallback\|setSize\(` in `AgentProfilePanel.tsx`; `'execution'\|openSettings\|Button` in `WorkspaceFolder.tsx` (round 1) | `useStore.ts:630,1784,1788` (no `bridgePinned: false` today); `AgentProfilePanel.tsx:327` only; `WorkspaceFolder.tsx`: none |
| 69 | Grep `'unavailable'\|if \(get\(\)\.loaded\|yamlOpen: false\|pendingSectionId\|config GET failed\|isRecord\|optionalString\|getState\(\)` in `useSettingsStore.ts`; `flexWrap\|Boolean\(value\)\|maxWidth: 320\|'true' : undefined\|byDomain\|preventDefault\|getState\(\)` in `components/settings/*.tsx` (round 1) | store: `:98,114,135,140,164,173,325`; Settings: `SettingsMain.tsx:82` `aria-pressed={Boolean(value)}`, `SettingsSidebar.tsx:32,34,35,108,109`, and test lines only |
| 70 *(snapshot)* | `gh issue view 1366 --comments \| grep -c -E "F19[1-9]\|F20[0-9]"`; the same for 2034 (round 1) | 0 and 0 |
| 71 | Grep (`-o`) `S3-D9\|S3-D17\|settingsDraft\|draft exemption\|reopen reset\|keeps? (the\|its) (draft\|edits)\|outlives? the window\|closes like any other\|never closed by the slot rule\|never resets the draft\|unsynced \(1 drafts\)`, then `surviv\|\| B10 \|`, over this contract (round 1; F11) | the S3-D9 reversal sites listed in section 21: the one-line summary, the Scope row, section 0, section 2, S3-D8/D9/D17, 4.2 (the `openSettings` comment), 4.3, 5.5 (P1 to P3, P6), 6.2-3, 6.2-13, 6.5-11, section 7's last row, section 8 (the pin row), section 12, rows B10 and B14, 17, 19, 20 (steps 3 and 4), 21, 22 (F192), 24 (X1, X8), 25 and 26 (item 3) |
| 72 | Read `SettingsMain.tsx:290-297` (round 1) | the custom panels: `perception` `:294`, `proactive` `:295`, `connectors` `:296` |
| 73 | Grep `SettingsSidebar\|SettingsConfirmStrip` in `ui/src` tests (round 1) | `SettingsSidebar.test.tsx:56,63,78` render `<SettingsSidebar />` with no props (the new props are optional) |
| 74 *(provenance)* | From the worktree root: `git diff --name-only HEAD^1 HEAD -- ui \| wc -l`, and `git diff --name-only HEAD^1 HEAD -- ui/ui \| wc -l` (what the pathspec `ui` selects from `ui/`) (round 2, F1) | 22 and 0 |
| 75 | Read `ui/node_modules/jsdom/lib/jsdom/living/nodes/DocumentOrShadowRoot-impl.js`; Grep `disabled` in `ui/node_modules/@testing-library/user-event/dist/cjs/utils/focus/getActiveElement.js` (round 2, F2) | `:7-23` `activeElement` is `this._ownerDocument._lastFocusedElement \|\| this._ownerDocument.body`, retargeted, with no disabled check; `:10` "Browser does not yield disabled elements as document.activeElement - jsdom does" |
| 76 | Grep count `document\.body` in `ui/src/components/settings/SettingsTopBar.tsx` (round 2, F2) | 0 |
| 77 | Read `ui/e2e/ad1312s2-knowledge.spec.ts:48-61,219-258,352-357,379-383,396-401,411-425`; Grep its top-level declarations (round 2, F3) | `AppState` `:50-59`: `connected`, `agents` and six Knowledge members (`:53-58`); `fixtures()` `:224-257`, first-load entries `:227-244`: 12 plain elements, two spreads (7 and 2 keys) and 2 plain, so 16 elements and 23 keys; comments above `openFromBand` (`:354-356`), `openNotebooksFromBridge` (`:381-382`), `tabUntilFocused` (`:398-400`), `markNode` (`:413`) and `reportBox` (`:417`) |
| 78 | Read `ui/src/navigation/__tests__/host.ad1308s2.test.ts:114-127` (round 2, F4) | 6.1-7 `:116-121`; 6.1-8 `:123-126`: `view({ settings: true })`, Conversations opens, `toEqual(['settings'])` |
| 79 | Grep `secret_present\|domain_counts\|csrf_token` in `ui/src` excluding `__tests__`; `secretPresent\|token` in `SettingsMain.tsx` and `useSettingsStore.ts` (round 2, F5) | `SettingsMain.tsx:301` `snapshot.secret_present?.[field.field_id]`, used at `:61,62,68` for its truth value only; `SettingsSidebar.tsx:37` `Object.keys(snapshot.domain_counts ?? {}).length`; `useSettingsStore.ts:25,27,32` (types), `:230` `get().snapshot?.csrf_token ?? ''`, `:237` sent as the `X-Probos-CSRF` header |
| 80 | Grep (`-o`) `F16[7-9][^\|]{0,140}` in `prompts/ad-1312-s1-find-a-collaborator-and-tell-unknown-from-none.md`; `F170[^\|]{0,200}` in `prompts/ad-1312-s*.md`; read `prompts/ad-1312-s2-one-knowledge-place.md:939-941`; Grep `\b(S1a\|S1b\|S2)('s)? F\d+` in this contract (round 2, F7) | S1a `:619` "an inherited-property rank or department name breaks the label and grouping lookups (pre-existing): F168"; `:659` F167 is stale evidence after a 401, 403, 404 or 410, F168 the inherited-property lookup, F169 the UNAS chip, F170 validators that accept arrays without their members; S1b `:818` "F154 to F170 are slice 1a's"; S2 `:939` F187 (Retry drops focus) and `:941` F189 (a validator stricter than the producer); this contract before the repair: `:99` "S1b's F167", `:822` "S1a F170" (correct), `:823` "S1b F167", `:825` "S2 F189" (correct) |
| 81 | Re-run of rows 45 to 73 by their commands (round 2, F3 sweep): Grep count `settingsDraft\|draftCount` in `ui`; Grep count `SettingsTopBar\|SettingsStatusBar\|YamlModal` in `ui` test and spec files; Grep `settings-topbar-(apply\|discard)` and `settingsDraft` in `ui`; `wc -l` of `host.ts`, `presentationState.ts`, `SettingsSidebar.tsx`; Grep the cases of `SettingsLabels.ad1202.test.tsx`; `toHaveBeenCalledWith\('/api/config'`; `minWidth\|minHeight\|toHaveStyle` in `BridgeEnvironmentFeed.ad1202.test.tsx` and `components/knowledge/__tests__`; `bridgePinned`, `ROOM_SIZE\.fallback\|setSize\(`, `'execution'\|openSettings\|Button`; row 69's two Greps; `CONVERTED\|CONTROL_FREE\|…` in the guard; `toHaveBeenCalledTimes\(1\)` in `shipDestinations.ad1308s2b.test.ts`; `LLM Tiers`; reads of `section_registry.py:66-81`, `AgentProfilePanel.tsx:142-144`, `presentationState.ts:43-74`, `SettingsMain.tsx:290-296`, `FilterRail.tsx:29-40`; the store's `snapshot: \|draft: \{\}\|const patch\|…` lines | every figure holds (43 lines in 15 files with the per-file counts of row 45; 0; the lines of rows 53 and 54; 157, 96, 206; 7 cases; `LiveToolProgress.test.tsx:175` only; `:535-536,544`, Knowledge 0; `useStore.ts:630,1784,1788`; `AgentProfilePanel.tsx:327`; `WorkspaceFolder.tsx` 0; row 69's lines; `CONVERTED` `:52`, `CONTROL_FREE` `:59`, `SHARED_CONTROL_IMPORT` `:65`, `it.each` `:154`; `:77`; `:85,1734,1786`; the System enum of 6; `:143-144`; `:44,68,71,72`; `:294-296`; no `minHeight`; `:209,228,242,245,257,262,267,277`) except row 47's "five", corrected to six (row 77). Absence rows 5, 9, 10 and 11 (changed in round 1) hold: rows 46, 82, 54 and 66 |
| 82 *(snapshot)* | `gh issue view 2034 --comments \| grep -c -E "F19[1-9]\|F20[0-9]"`; the same for 1366 (round 2; re-run of row 70) | 0 and 0 |

### Absence Verified (2026-12-13)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | No test names "Loading config…", the "Loading…" of `SettingsMain`, or "Select a section." | Grep `Loading config\|Loading…\|Select a section` in `ui` excluding `node_modules` | only source lines: `ArtifactViewer.tsx:159`, `SettingsMain.tsx:231,238`, `SettingsTopBar.tsx:253` (YAML), `SettingsPanel.tsx:38`, `ProfileServiceTab.tsx:80`, `WorkspaceFolder.tsx:99` | yes |
| 2 | The settings store is not exposed on `window` | Grep `__store\|__settings` in `ui/src` excluding `__tests__` | `useStore.ts:4345` only | yes: E2 checks the draft through the UI |
| 3 | No exported Bridge-width constant exists | Grep `\b380\b` in `ui/src` excluding `__tests__` | `host.ts:30` (comment), `BridgePanel.tsx:381,402`, and unrelated literals | yes: `SETTINGS_BRIDGE_WIDTH` cites `:402` |
| 4 | No test sets `loading: true` on the settings store | Grep `useSettingsStore\.setState\(\{[^}]*loading: true` in `ui/src` | none | yes |
| 5 | No test or spec renders `SettingsTopBar`, `SettingsStatusBar` or `YamlModal` directly | Grep `SettingsTopBar\|SettingsStatusBar\|YamlModal` in `ui`, glob `*.{test,spec}.{ts,tsx}` (row 46; corrected in round 1: the first draft's query also matched `PerceptionLivePanel` and returned ten files) | 0 matches | yes: their new required props break no test |
| 6 | No e2e spec opens Settings except `ad1202` | row 32 | `ad1202-bridge-shell.spec.ts` only | yes |
| 7 | No test feeds `/api/config` a body that passes today and fails `isConfigSnapshot` | Grep `api/config` in `ui/src/**/__tests__/**` | `bf999:9-30`, `bf1000:55-66` and `SettingsPanel.test.tsx:13-75` carry every checked member; `ApprovalWave:230` and `LiveToolProgress:172` answer 503; the rest are `/api/config/avatars-enabled` | yes: a body without `sections` already failed today (`snapshot.sections[0]` threw inside the `try`, `useSettingsStore.ts:149,182`) |
| 8 | `docs/research` has nothing on these patterns | Grep `(?i)unsaved\|settings panel\|form control\|target size` in `docs/research` | none | yes |
| 9 | F191 to F209 are unallocated | rows 36, 40 and 70 | none | yes (snapshot) |
| 10 | Only P1's and P6's fixtures name `settingsDraft` outside `host.ts` | row 54 | `host.ad1308s2.test.ts:29,117`, `host.pin.ad1308s3e.test.ts:34` | yes |
| 11 | No test pins a Bridge field's `minWidth` | row 66 | `minWidth` only on buttons (`:535`) | yes |

---

## 26. Drift: the plan and the first answer against the code at `36026cb14`

1. Plan section 4.3 (`:105`) names the form family's consumers collectively ("F36 primitives with mounted consumers (Settings' `FieldRow`, the Personnel and Knowledge fields left over)", row 67); it does not say which primitive each uses, so it implies no Range consumer. None of those areas has a range: Settings has no range kind (`useSettingsStore.ts:8`), and the six non-test `type="range"` sites are `BridgeEnvironment:127`, `CrewAvatarEditor:415`, `ProfileHealthTab:131` and `ProfileInfoTab:473,487,520` (first answer). Range's only S3 consumer is the Bridge volume.
2. Plan section 7's disposition (`:150`) leaves out Settings joining the overlay lifecycle, which AD-1308 S3a hands to AD-1312 (`ad-1308-s3a-every-place-closes-the-same-way.md:29,306`). It is S3's (S3-D7).
3. **New, caused by F30:** with the band reachable, the draft exemption (`host.ts:117`) would put surfaces opened from the band under Settings (S3-D9).
4. **New defects in S3's own files**, not in the plan: the "Loading…" after a failed read; sidebar rows not keyboard-operable; the unnamed YAML close with no Escape; the boot double GET that can lose a requested section (section 1 items 3, 6, 8 and 9).
5. "Personnel's remaining native fields" (plan `:24`) are all in files S4 rewrites, so they move to S4.
6. The "75 fields" baseline (the 2026-12-02 record). The static registry has **89** fields in 13 sections (row 12). The first answer's "at least one match that is not a field" was wrong: all 89 matches are inside sections' field lists. A running vessel adds Perception's 18 (rows 13 to 16), so 107 are expected live. The 75 matches neither, and its definition is not on record (report section 2).
7. Plan `:105` says the reset covers "only `probos.*.v*` and listed legacy layout keys". S3 removes the listed specs' keys and legacy keys only, with no prefix scan. This is narrower and is S2-D12's rule. The two `probos.*.v*` keys today are exactly the listed ones (first answer, F81).
8. First answer's E5 ("exactly three removed"): when the reset changes the room's size state (E5 seeds a non-default size), the room component's effect rewrites the default size to its two keys; otherwise they stay removed (S3-D12, rows 57 and 58).
9. First answer's S3-D1 (`maxWidth: '100%'` last): it would override `BridgeEnvironment.tsx:137`. The cap is a default.
10. First answer's paths: `presentationState.ts` is `ui/src/layout/presentationState.ts`; the guard is `ui/src/components/ui/__tests__/convertedAreas.guard.test.ts`.
11. First answer's boot race: the deep link is applied by `applyDeepLinkView` at `App.tsx:93`, not by the address readers at `:100`. The race holds: same commit as `:84`.
12. First answer's pins `ad1308s2b-band.spec.ts:386,392,403` list the band's items and do not open Settings, so they are unchanged (row 32).
13. The measurement's report, section 8, cites `PerceptionLivePanel.tsx:453` as a second select. It is a button's `aria-label` (row 27).
14. The measurement's "the registry has no perception section" holds for the static tuple only (rows 13 to 16; F196).
15. **This contract's first draft, corrected after review round 1** (each by a command in rows 45 to 73): 37 matching lines (43); Absence 5's query (it matched ten files); "M2 includes every draft test" (four Settings tests were missing); the browser copy without `rosterHolds`, `connected`, `agents` and `openFromBand`, and "18 entries" (16 elements, 23 keys); E1 counting enum options against fields; E3's three deliveries (a joined read gives two); 70 tests in 8 files (74 named, 80 runtime, 7 new files); "every control" without the custom-panel exclusion; four ambiguous mutation anchors, plus C8; `HostView.settingsDraft` kept for a revert; the room's write-back stated as unconditional; X5's one-POST window; the eleven factual rows of the review's finding 14.
16. New in round 1, not in the plan: DISCARD and a saved APPLY drop focus (S3-D14); a close leaves the YAML view open (S3-D15); a prototype-property `domain` throws in the sidebar (S3-D19); a saved APPLY clears newer edits (F197, filed).
17. **This contract's round-1 revision, corrected after review round 2** (each by a command in rows 74 to 82): M0 and the `git` commands were told to run from `ui/`, where the pathspec `ui` selects nothing (row 74; section 13's preface); APPLY's `body` branch had no discriminating case (6.5-13 (c), row C35; 99 mutation rows); row 47's "five" Knowledge members (six); rows B10 and B14 both said to become equivalent after a reversal of S3-D9 (B14 does not: 6.1-8 kills it, section 21); "every member Settings renders or indexes" and "a member of the wrong type" (the validator does not check `secret_present`, `domain_counts` or `csrf_token`: S3-D11); 4.9 rows 3 and 10 promised focus on a repeated request (mount-only); "S1b's F167 to F169" (S1a F168).

---

## 27. Commits and review record (2026-12-13, the orchestrator)

Branch `feat/ad-1312-s3-20261213`, code base `36026cb1475e4f929c2b954d9d4a46ebd7d49452` (`origin/main` after S2 merged as #2140). Every review below is by `gpt-6.1-sol`, as a Diff Reviewer, and each round reviewed a frozen candidate kept as a local ref `refs/review/ad1312s3-<milestone>-r<n>` (`contract`, `m1`, `m2`, `m3a`, `m3b`, `m4a`, `pins`, `m4b`): fifteen rounds in all, eight first rounds (the eight delegations of the facts file's section B) and seven deltas. The Architect role ran as the real `claude-architect` (Opus 5.5, through `scripts/claude_architect.py`), not as a fallback: the verification and the draft, the repairs of contract rounds 1 and 2 (its third and fourth calls, of 17 and 7 minutes), the round-three brake and the decision on the confirming flag (E-M3b-1). Its decisions are on #1366 as comments `7672073342` (the build prompt, decisions S3-D1 to S3-D20 and the round-three brake) and `7674870115` (the confirming-flag defect, erratum E-M3b-1).

For each milestone the committed tree equals the tree of its last candidate (`git rev-parse <commit>^{tree}` against the ref): M1 `65eb0056` (`...-m1-r1`), M2 `3560162e` (`...-m2-r2`), M3a `6b13f568` (`...-m3a-r2`), M3b `c71fb6b2` (`...-m3b-r1`), M4a `51fbba32` (`...-m4a-r1`) and M4b `92aade19` (`...-m4b-r2`). The pins' candidates were built on M4a, before M4b was committed, so their trees differ from the pins commit's (`79156eeb`) by the four M4b paths: `git diff --name-only refs/review/ad1312s3-pins-r3 86e45f0a7` lists exactly those four, so the pins commit's seven paths are blob-equal to the last candidate's. The contract's committed tree is `33a70c3f`; the tree its round three read is `08c43405`, and the commit differs from that candidate by 3 insertions and 3 deletions (`git diff --numstat 9d053e108 a61cb3e77`: the three one-clause repairs of the round-three brake). No reviewer read the committed contract. The `ui/` tree of the merge `54c93175c` (`2e9ac2de`) equals the pins commit's.

| Commit | Subject | Diff |
|---|---|---|
| `a61cb3e77` | Add the build prompt for slice 3: Settings on the shared form family (AD-1312 s3) | 1 paths, +1418/-0 |
| `3ffce327e` | S3 M1: the shared form primitives and their first consumers (AD-1312 s3) | 10 paths, +320/-32 |
| `150e31804` | S3 M2: the settings store's resource-state read, and the host without a Settings draft exception (AD-1312 s3) | 6 paths, +537/-76 |
| `eeb95843b` | S3 M3a: the layout rule, and Settings' fields and section list on the shared controls (AD-1312 s3) | 9 paths, +589/-74 |
| `f0ee0d7ad` | S3 M3b: the panel's rect and lifecycle, the confirm strip, the YAML layer and the read status (AD-1312 s3) | 5 paths, +744/-28 |
| `031e10274` | S3 M4a: the presentation reset with its Window layout control, and the first caller of openSettings(sectionId) (AD-1312 s3) | 8 paths, +488/-6 |
| `508b2a704` | S3 M4b: the Settings browser spec, its config pair and the config fixture (AD-1312 s3) | 4 paths, +818/-0 |
| `86e45f0a7` | S3 M4c pins: 14 cases for the probes the mutation campaign left alive (AD-1312 s3) | 7 paths, +263/-0 |

Merge commits on the branch (their own diffs are not listed above): `54c93175c` Merge origin/main (b5cfc9a7b) into the branch of #1366 slice 3, before its documents and its broad gate

Total against `36026cb14` (the branch tip before the merge, `86e45f0a7`): 40 files changed, 5176 insertions(+), 215 deletions(-)
Under `ui/`: 39 files changed, 3758 insertions(+), 215 deletions(-)
The merge of `origin/main` (`b5cfc9a7b`) into the branch (`54c93175c`) is already in, and the documents commit follows the table and is recorded in its own body.

**Review rounds, by milestone.** The durations are the Diff Reviewer delegations of the session's events log (the facts file's section B: eight delegations from 2026-12-13 08:00 UTC; the log was trimmed at host restarts and holds only the delegations it still has), matched to the rounds by date and start time. A delta is a further turn of a reviewer already running and has no row there: the minutes of a delta below are the notes' ("about"), and a round with no figure has none recorded. The findings of the contract's three rounds are those of the reviewer's saved reports; that each was verified, and what became of it, is the orchestrator's record.

| M | Round | Candidate | Verdict | Findings, and what became of each |
|---|---|---|---|---|
| contract | 1 (whole, 36.3 minutes, started 09:57:23 UTC) | `refs/review/ad1312s3-contract-r1` (`4b54f3347`) | NOT READY | Fifteen findings (9 P2, 5 P3 and 1 P3 tagged size) and three items to file, all verified by the orchestrator; the fifteen findings and two of the three items were repaired by the Architect's third call (17 minutes), and the third item (F197) was recorded, not repaired. P2: (1) M0 rejected its own base (row 22 said 37 matching lines where there are 43, and Absence 5's query matched ten files); (2) the browser-template copy left out `rosterHolds` and the `connected` and `agents` members of `AppState`; (3) E1 compared a count of enum options with a count of fields; (4) E3 expected three deliveries where a joined read gives two; (5) DISCARD and a saved APPLY drop focus to the page (S3-D14); (6) a host close left the YAML view open across the next opening (S3-D15); (7) four mutation anchors occurred twice (B6, C26, D1, D3; the Architect's anchor check found a fifth, C8) and four rows named a case that could not kill them (A5, A7, B6, E3); (8) the totals said 70 tests in 8 new files, where there are 7 files and the guard's `it.each` adds six rows (the repair counts 74 named cases and 80 runtime tests); (9) the 24 by 24 claim contradicted the custom panels (F191). P3: (10) `configRead` and `snapshot` can differ after a save (S3-D16); (11) S3-D9's reversal cost was incomplete; (12) the room's key write-back is conditional; (13) X5 bounded the save window to one POST and F192 overstated what remains; (14) eleven factual rows; (15) size: `HostView.settingsDraft` was kept with no reader (removed: S3-D17). The three items to file: a saved APPLY clears fields typed while it runs (F197, S3-D20); the primitives floored height only (repaired: S3-D18); a section domain named like an `Object.prototype` member breaks the sidebar's grouping (repaired: S3-D19). Size findings: 1 (15). |
| contract | 2 (delta, about 30 minutes, the same reviewer) | `...-contract-r2` (`09fbec9ce`) | NOT READY | Seven findings (2 P2, 5 P3), all verified and repaired by the Architect's fourth call (7 minutes). P2: (1) M0's footprint check named the pathspec `ui` from the `ui/` directory, where it selects `ui/ui` (section 13's preface, row 74); (2) APPLY's `document.body` branch had no discriminating case, a gap the round-1 repair introduced (6.5-13 (c), row C35). P3: (3) row 47 said five Knowledge members where `AppState` names six; (4) B14 would not become an equivalent mutant after a reversal of S3-D9, because 6.1-8 kills it (section 21); (5) the snapshot guarantee was broader than the validator (`secret_present`, `domain_counts` and `csrf_token` are not checked: S3-D11); (6) 4.9 rows 3 and 10 promised focus on a repeated request, which a mount-only effect does not give; (7) size: a historical aside named S1b's F167 to F169 for S1a's F168. The orchestrator also changed two phrases (section 0 and S3-D19, the "never a crash" wording) before this round froze. Size findings: 1 (7). |
| contract | 3 (delta, about 24 minutes) | `...-contract-r3` (`9d053e108`) | NOT READY | Three wording findings, none needing a design decision. P2, introduced by the round-2 repair and tagged size: section 18 item 4 said that every command of that section runs from the worktree root, which contradicts section 13's preface for `npx tsc -b` and `npm run build`. P3, size: S3-D19's rejected-alternative cell kept a rationale that no longer held. P3, injected-only: section 18 item 5 said that a malformed 422 error never reaches a render, where the filter keeps any record with an array `loc` and a string `msg`. **Round-three brake:** the Architect (read-only, 2026-12-13 12:18Z, comment `7672073342`) decided to rescope, with no round four: the orchestrator made the three one-clause repairs with the Architect's texts (S3-D19's cell and items 4 and 5 of section 18: exactly 3 insertions and 3 deletions against the reviewed candidate, checked by Grep and by diff) and committed the contract as `a61cb3e77`, which no reviewer read. Size findings: 2. |
| M1 | 1 (whole, 9.0 minutes, started 12:42:13 UTC) | `refs/review/ad1312s3-m1-r1` (`91303a098`) | READY | No must-fix finding; Size findings 0; M0 found no drift. One P3, injected-only (a weakness of a new test), recorded and not repaired as F198: the Select case 6.1-5 starts at the first option and changes the selection with `user.selectOptions`, so it would also pass for an uncontrolled select; the Bridge consumer test pins the controlled value (`BridgeSystemComms.ad1202.test.tsx:230-231`). The reviewer also ran `singleEntry.guard.ad1308` and `hostLifecycle.ad1308s3a` (8 tests, green). |
| M2 | 1 (whole, 16.1 minutes, started 13:13:57 UTC) | `...-m2-r1` (`1937eb361`) | NOT READY | Five findings, none a production regression; Size findings 0. (R1) P2: pin P3's second leg (`navigate(room)`) asserted `open === false` when Settings was already closed, so it could not fail (`hostPaths.ad1308s2.test.tsx:354-368`): repaired by reopening Settings, draft kept, before `navigate(room)`, with premises (item 2). (R2) P2, injected-only: boundary controls of 6.2-8 were missing (a mixed-member `domain_order`, a null root, an array-valued `config`, a valid enum premise for row 8p): recorded as F199. (R3) P3: `type Body = Record<string, any>` in the new store test: repaired (typed bodies and one `invalid(value: unknown): never` cast helper; no `any` is left in the file). (R4) P3, injected-only: section 14's "every settle sets `loading` false" is not true of a superseded read, which returns at `useSettingsStore.ts:184` before it writes: recorded as a correction of this contract (item 2), the runtime unchanged. (R5) P3: no blank line between the third-party and the local imports of `useSettingsStore.ts:3-4`: repaired. The repair was one Builder (167 s, 3 paths). |
| M2 | 2 (delta, about 5 minutes, 13:39Z to 13:44Z, the same reviewer) | `...-m2-r2` (`77fc9926d`) | READY | R1, R3 and R5 repaired as described; no new finding; Size findings 0. The reviewer traced the R1 repair through the navigation path to the host's close (discrimination by reading, no executed mutant); it did not check the Vitest matrix, `tsc`, mutations, a live API or a browser (M4c runs the mutation rows). |
| M3a | 1 (whole, 12.5 minutes, started 14:18:50 UTC) | `...-m3a-r1` (`991f5ccd7`) | NOT READY | Four findings, all ordinary reach; Size findings 0. (R1) P2, a regression of S3-D2: `ad1202-bridge-shell.spec.ts` selected `input, select, textarea, button[aria-pressed]` in `scanFields`, so the bool field, now a switch, was no longer scanned and the spec's required `field-bool-memory.consolidation` would fail: repaired by pin P7 (item 2). (R2) P3: `resetStores()` of the new fields test restored two stores, although 6.4-7's table expansion refreshes the source-bindings store (its sibling `PerceptionLivePanel.cameraBindings.test.tsx` has the same leak: not S3's): repaired (all four other stores `PerceptionLivePanel` imports are reset). (R3) P3: 6.4-7 pressed the table toggle with `fireEvent.click` where section 6 asks for `user-event`: repaired. (R4) P3: 6.4-8's fetch stub was a plain `{ ok, json }` object where section 6 asks for real `Response` objects: repaired, and 6.4-7's stub with it. The repair was one Builder (115 s, 2 paths). Before this round the orchestrator had a Builder insert the missing blank line after the `react` import of `SettingsPanel.tsx` (28 s: item 2). |
| M3a | 2 (delta, about 7 minutes, 14:39:40Z to about 14:46:40Z, the same reviewer) | `...-m3a-r2` (`3453d7318`) | READY | All four resolved; no new finding; Size findings 0. The reviewer judged P7 right ("the smallest correction that preserves both S3-D2 and browser coverage"). Its caveat, true and noted: legacy `fireEvent.click` calls remain in `SettingsLabels.ad1202.test.tsx:117,172,190` (existing, unchanged), so "no `fireEvent` press in the nine files" would be false. |
| M3b | 1 (whole, 17.1 minutes, started 15:26:42 UTC; the Architect's decision on E-M3b-1 came first: item 2) | `...-m3b-r1` (`667b24c95`) | READY | No finding; Size findings 0. The reviewer judged E-M3b-1's render-phase update safe (17 hooks in both states, no loop, strict-mode safe) and found no other stale-request state besides `pendingSectionId`, which S3-D10 keeps (X11). The repair Builder (365 s) had applied the Architect's line and the case's assertions before the candidate was frozen. |
| M4a | 1 (whole, 8.3 minutes, started 16:09:57 UTC) | `...-m4a-r1` (`2703b0811`) | READY | No finding; Size findings 0. The one gap the Builder reported, that no committed test pins Escape inside the reset strip inside the panel, was judged not a finding: the panel's case 6.5-8 covers that strip and the panel's interaction with it. |
| pins | 1 (whole, 14.7 minutes, started 17:41:30 UTC; its own capped runs: 87 tests shuffled, seed 131288, no `act` warning from the new cases) | `...-pins-r1` (`9324b10bc`) | NOT READY | Five findings; Size findings 0. The 13 cases then in the candidate were found non-vacuous (the mutants were read from the Builders' logs, not re-executed). (1) P2: the room case mounts the room, which starts a Lessons read, and the file's `afterEach` restores no Lessons store: repaired (`resetLessonsStoreForTests()` in a `finally`). (2) P3: the room case ran on the file's inherited `fetch` stub, a plain `{ ok, json }` object: repaired (a wrapper that returns a fresh real `Response`). (3) P3: the Range case sat before the last block of its file, where section 14 puts a pin at the end of its file (the orchestrator's brief had said "after the last case of its describe"): moved to the end, in a new top-level `describe('Range')`. (4) P3: 6.4-9's visual assertions looped over text and int fields although its title says enum too (`SettingsMain.tsx:141,143` gives the enum options their own opacity and cursor): the loop now includes the options. (5) P3, injected-only, a review-record error: the class-1 reason given for probe S3C-P11, "no test in `ui/src` sets a non-finite `innerWidth`", is false (`recordsRect.ad1308s3c.test.tsx:113-140`): P11 became a pin, case 6.5-18 (item 5). Two Builders repaired in parallel. |
| pins | 2 (delta, the same reviewer; shuffled, seed 9131312, 45 tests on the four touched files; no duration recorded: the notes' figures for it disagree) | `...-pins-r2` (`c7d85b6c4`) | NOT READY | One P3, introduced by the repair: the `finally` comment said that the case leaves the Lessons store as it found it, but `resetLessonsStoreForTests()` installs the store's initial data and bumps its epoch (`useLessonsStore.ts:219-223`): the comment now reads "The mount started a Lessons read; reset the Lessons data and invalidate pending reads." The reviewer confirmed the other findings' repairs (the six hunks, the counters that still discriminate P13 and P14, 6.5-18, the enum loop against `SettingsMain.tsx:141,143`) and that S3C-P11 is a pin. Size findings 0. |
| pins | 3 (delta over that one comment line, about 3 minutes, from 18:41Z, the same reviewer) | `...-pins-r3` (`472628eda`) | READY | No finding; Size findings 0. The delta is exactly line 316 of `AgentProfilePanel.size.ad1308s3c.test.tsx`, and the comment is true against `useLessonsStore.ts:219-223` and the epoch check of `readOnce()` (`:134-139`). |
| M4b | 1 (whole, 17.4 minutes, started 17:46:11 UTC) | `...-m4b-r1` (`517b43a36`) | NOT READY | Six findings (2 P2, 4 P3); Size findings 0. The reviewer found the seven browser mutation rows discriminating by reading. (1) P2, ordinary: E4 activated the Work tab with `.click()`, the candidate's only pointer activation (the orchestrator's brief required keyboard activation; the contract's word is "Press"): repaired. (2) P2, injected-only: `deniedHttp` is attached to the report and `afterEach` does not require it to be empty (it asserts no write, and that the test's anchor read was delivered), and `SCAN_CONFIG` is answered with no delivery assertion: recorded as F200, not repaired. (3) P3: the header and the Builder's receipt overstated what E5 reads (`stored()` reads the six seeded keys only; the room keys end holding the default): repaired. (4) P3: the comments of `settle` and of E3 called two animation frames a React barrier: repaired. (5) P3: the `tabUntilFocused` comment promised focus-loss detection that the helper does not enforce: repaired. (6) P3: DISCARD's disabled premise was asserted after its focus outcome: reordered. The repair was five edits to the spec, then one comment re-wrap. |
| M4b | 2 (delta, about 13 minutes, started 18:20Z, the same reviewer) | `...-m4b-r2` (`07a1ab7ad`) | READY | No new finding; Size findings 0. The reviewer read the six hunks: E4 is not vacuous (the Work tab is a native `Button` that mounts `ProfileWorkTab`, and the tab starts as Chat); no `.click(`, `.dblclick(`, `.tap(` or `mouse.` remains; moving DISCARD's premise weakens nothing; F200 is agreed as a non-blocking follow-up. It did not check a browser or the mutation rows. |

**Size findings:** contract rounds 1, 2 and 3: 1, 1 and 2 (text findings, all repaired); M1, M2, M3a, M3b, M4a, the campaign pins and M4b: 0 in every round, 4 in all. The documents' own review rounds are recorded in the documents commit, not here.

---

## 28. Build notes (2026-12-13, the orchestrator): where the build departed from this contract

The sections above are as drafted. These are the places the build departed from them or corrected them, with the evidence; where they disagree, these win.

1. **M0 and the section 25 count corrections.** M0 ran at the contract commit and found no drift in any code-state row (the M1 commit body says so); the later milestones' M0 reruns found only line shifts that M2's own edits to `host.ts` caused (the slot rule `:113` -> `:111`, `:138` -> `:135`, `:130-132` -> `:128-129`). No count of section 25 changed on that account. Re-run, some rows differ from their drafted results, and none is a stop condition under section 13's classes. Row 19's grep also matches a doc comment, `ui/src/components/bridge/ConnectPhoneCard.tsx:6`, beside its eight listed sites (re-run for this record at the base: nine lines). Row 79's grep also matches `SettingsMain.tsx:55` and `useSettingsStore.ts:57` (the M0 Builder's report); the re-run for this record at the base finds a third, `useSettingsStore.ts:8`, the kind union that names `'secret_present_only'`. Row 71's self-grep returns 102 matches on 46 lines (the contract compares it with nothing; re-run at HEAD and at `a61cb3e77` it gives the same: item 9). The snapshot rows 36, 41, 70 and 82 differ because the orchestrator's S3 progress comment on #1366 names F191 twice and F197 twice (#1366 has 3 lines that match `F19[1-9]`, #2034 has 0), so absence row 9 ("F191 to F209 are unallocated") is no longer literally none; the follow-ups are filed after the merge. The provenance rows differ as expected: row 1 (HEAD is the contract commit) and row 74 (0 and 0, where the draft's HEAD gave 22 and 0).
2. **Text of this contract corrected by the build (corrected here, not rewritten above).**
   - *E-M3b-1: the close request outlived its reason (a defect in 4.5's own code, found by M3b's Builder, which stopped and reported it; decided by the Architect on 2026-12-13 at 15:16Z, comment `7674870115`; no Captain decision).* As drafted, only a close cleared `confirming`. After DISCARD, or a saved APPLY, with the strip shown, the draft empties and the strip unmounts, but `confirming` stays true, so the next edit brings the strip back and its mount effect moves focus to Keep editing in the middle of typing. The Builder's probe printed `strip present: true; draftCount: 1; focus: settings-close-confirm-cancel`, and the orchestrator verified it by reading. The Architect ranked four repairs: **(C)** clear `confirming` during render as soon as the draft is empty, which React discards and re-renders before anything reaches the screen (no extra commit, no flash, no window for a new edit, no hook added); (A) a passive effect on `draftCount`, which leaves a short window after paint; (D) clear it from the DISCARD and APPLY handlers, which needs a new top-bar prop and every future path that empties the draft must remember it; (B) the effect without the `draftCount > 0` conjunct, which commits one frame of "Discard 0 unsaved changes?". It chose C: `if (confirming && draftCount === 0) setConfirming(false);`, with a comment, at `SettingsPanel.tsx:48-50` (above the early return, after the `[open]` effect). **What now reads differently above:** (1) **4.5's code** gains that line after the `[open]` effect and before `requestClose`; `showConfirm = confirming && draftCount > 0` stays (`SettingsPanel.tsx:66`). (2) **S3-D8's closing sentence** reads: "The strip is shown only while `confirming && draftCount > 0`. A close by the host, or the draft reaching zero, clears `confirming`." (3) **4.9 rows 3, 13 and 14** gain: a request cleared by DISCARD or a saved APPLY does not come back on the next edit, and focus stays on the region. (4) **Case 6.5-11** gains assertions in its DISCARD bullet and a saved-APPLY bullet (a later edit shows no strip and leaves focus on the region; each block first asserts that the strip was shown, so it cannot pass vacuously); no case is added and the counts do not change. The Architect's snippet used the APPLY button captured before the case's own host close and reopen, which is detached after the remount; the repair Builder stopped on that failed premise (three turns, 365 s), and the orchestrator read it as a slip of the snippet, with no design choice: the case queries APPLY afresh (`applyNow`, `SettingsLifecycle.ad1312s3.test.tsx:442`). (5) **Section 14** gains rows **C36** (the line deleted; killed by 6.5-11) and **C37** (the `confirming &&` guard dropped, so that each render sets state again until React throws "Too many re-renders"), which makes **101 rows** (A1 to A12, B1 to B35, C1 to C37, D1 to D10, E1 to E7: 12 + 35 + 37 + 10 + 7), and **C12** (`showConfirm = confirming`) becomes an expected survivor, class 1: with the line in place, a render with `confirming && draftCount === 0` is discarded before it commits, so the conjunct can no longer change behaviour in any environment. **The expected survivors are B32 and C12.** The places that say 99 rows, or that B32 is the only expected survivor, now read as 101 rows with B32 and C12: section 14's "Expected survivors" paragraph and its "Row count: 99" line, section 15's last row, section 18 item 6 ("Every row of section 14 (99 rows) ... except B32") and section 19's property 11 ("99 rows" and "B32 is the only expected survivor"); section 26 item 17's "99 mutation rows" is drift history and stays. The Architect's own list of lines to change also names line 1050, which is row C8's mutant text (`draftCount > 99`) and not a row count: `git show HEAD:prompts/ad-1312-s3-settings-on-the-shared-form-family.md` line 1050 is the C8 row, and it stays. (6) **Section 24** gains **X11**: a deep link's `pendingSectionId` survives a failed read and a close, so a plain reopen followed by a successful read selects the earlier section. It has the shape of the defect (a request that fires after its reason is gone) and is not one: S3-D10 chose it ("a call without an id keeps the pending one"), the request has not been answered yet, acting on it only selects a section, it moves no focus, loses no data and wipes no search text (the search box renders only once a snapshot exists), and clearing it on close would change B34's anchor and 6.2-14 for no gain. The Architect's class check, over `confirming`, `YamlModal.openerRef`, `yamlOpen`, `configReadInFlight`, the module's `applying` flag, the top bar's post-save focus rule and `pendingSectionId`, found no other instance, and M3b's review round 1 found none either.
   - *Pin P7, a seventh pin change that 5.5 does not list (a contract gap found by M3a's review round 1, P2).* Section 10 says that `ad1202` stays unchanged and is shown by `ad1202-bridge-shell.spec.ts:456-505`. That was wrong for the bool field: `scanFields` selected `input, select, textarea, button[aria-pressed]`, and `field-bool-memory.consolidation`, which the spec requires through `arrayContaining` (`:503`), is now a `Toggle` (`role="switch"`, `aria-pressed` cleared), so the browser test would fail on it. The orchestrator verified that by reading and, as a reading under AD-1359 (no design choice, the only reading that does not weaken the test and changes least), added `, [role="switch"]` to the selector and one clause to the comment (`ad1202-bridge-shell.spec.ts` +2/-2; `:428` and `:442` at HEAD). Round 2 judged it right ("the smallest correction that preserves both S3-D2 and browser coverage"; restoring `aria-pressed`, or dropping the bool field from the required list, would be wrong). The spec was not run in M3a (a Playwright run is M4b's); M4b ran `ad1202`: 40 passed (item 7). The class is bounded by two enumerations at HEAD: `git grep -n "button\[aria-pressed\]" HEAD -- ui/e2e` finds only that line, and `ad1202-bridge-stations.spec.ts:457,526` already select `role="switch"`; in `ui/src/components/settings` the `aria-pressed` assertions are the enum options' (6.4-3, `SettingsLabels.ad1202.test.tsx:187-192`), not a bool field's.
   - *The pin changes of 5.5 as built, and the Builders' readings.* P1 and P2 (`host.ad1308s2.test.ts`, +11/-10): case 6.1-7 is retitled "Settings closes like any other slot surface; the host's view no longer carries a draft", the journey's steps 3 and 4 expect Settings closed with its draft kept, and premise assertions were added to both. P3 (`hostPaths.ad1308s2.test.tsx`, +11/-3): case 6.5-6 reads "Settings with a draft closes when another place opens and keeps its draft". P4 (`SettingsLabels.ad1202.test.tsx`, +5/-4): the bool case finds `getByRole('switch', { name: 'Consolidation' })` and reads `aria-checked`, as 5.5 words it. P5 (the guard, +61/-17): in M1 the allowlist empties, the import pattern names `Input|Select|Range` and `KNOWLEDGE_FILES` joins the scan; in M3b `SETTINGS_FILES` joins it and `CONTROL_FREE` gains `settings/SettingsPanel.tsx`. P6 (`host.pin.ad1308s3e.test.ts`, +1/-1): the fixture member is replaced by the comment "AD-1312 S3-D17: HostView has no settingsDraft." (the M2 Builder's reading: the comment stands in for the deleted member). The diffs are the facts file's section C.
   - *Pin P3's second leg (M2 review round 1, R1).* 5.5's wording for P3 ("after `navigate(room)`, the same") asserts that Settings is closed after `navigate(room)` when the `chatsOpen` before it had already closed it, so the leg could not fail; the M2 Builder reported it and kept it as written (its reading 3), and the review made it a finding. The repair reopens Settings, its draft kept, before `navigate(room)`, with premises, so that the second leg shows what the host does to an open Settings when the room opens. It strengthens 5.5's literal wording.
   - *Section 14's "every settle sets `loading` false" must read "every current-read settlement" (M2 review round 1, R4).* A read that is no longer the latest returns at `useSettingsStore.ts:184` (`if (seq !== configReadSeq) return;`) without writing `loading`, because its replacement may still be loading. B32 stays the expected survivor for the reason of 4.2 (the join at `:170` needs `loading`), and the runtime is not changed.
   - *Acceptance item 9's grep (section 18) is literally contradicted by S3's own tests (a reading).* The item says that `git grep -n -E "removeItem|localStorage\.clear" -- ui/src` finds S3's one new `removeItem` (in `presentationState.ts`) and no other line added by S3. `git diff -U0 36026cb14 HEAD -- ui/src` adds, besides the production line `store.removeItem(key);` in `presentationState.ts`, six lines in `presentationReset.ad1312s3.test.tsx` that match the pattern: three `localStorage.clear()` (the cases' resets, which section 6's preface requires) and three that name `removeItem` (the throwing-storage mock of 6.6-2). The reading that changes least: the production code gains one `removeItem`, in `presentationState.ts`, and S3's own tests name both calls.
   - *`window.__store` is at `useStore.ts:4348` at HEAD, not `:4345`.* Section 9 and absence row 2 give `:4345`, which is the base's line (`git grep -n "__store" 36026cb14 -- ui/src/store/useStore.ts`); at HEAD it is `:4348` because M4a added the three lines of the reset listener above it (`git diff -U0 36026cb14 HEAD -- ui/src/store/useStore.ts` adds exactly those, `:4319-4321`, and changes the import at `:56`). The spec reads the store as `window.__store` and does not name the line.
   - *A Builder-reported tool-call count that the harness contradicted.* The M3a Builder's report says "about 80" tool calls; the harness counted 121. The report understated; both are inside section 13's bound of about 150.
   - *The pre-review blank-line repair of M3a.* The M3a Builder's `SettingsPanel.tsx` had the new `react` import directly above the local imports with no separator (the same class as M2's R5). The orchestrator decided the repair before the candidate was frozen and a Builder made it (28 s): one blank line, +1 line (the repaired file is blob `cf74b646`, in the frozen candidate and in `eeb95843b`; its `react` import is followed by a blank line there).
   - *Two manifest anchors departed from section 14's table (its rule 1 says the departure is recorded here).* **A9**: the contract's anchor was the opening of the built line of `FilterRail.tsx` (`<Input {...control} data-testid=...`); the manifest's anchor is the whole built line, and `old` and `new` are as drafted. **D9**: the contract names the `WorkspaceFolder.tsx` line by description; the manifest derives the anchor from the built file. Both carry a `departure:` note in the manifest, and every line of it has `count: 1`.
   - *The campaign's class decisions* (the S3C-P11 decision and its correction, S3A-P14, the class 3 probes and the expected survivors) are in item 6.

3. **M1, M2, M3a, M3b and M4a as built** (the commit bodies are the sources, with the notes for the Builders' readings).
   - **M1** (`3ffce327e`; 10 paths, +320/-32; 9 named cases and 11 runtime tests: 8 in `formPrimitives.ad1312s3.test.tsx` and 6.8-1 appended to the guard, whose `it.each` adds two rows). As drafted: the new `Input.tsx`, `Select.tsx` and `Range.tsx` (one native element, no wrapper, `data-hxi-focus`, the caller's style on the `maxWidth: 100%` default, and `border-box` and both 24 px floors last; a name required by type; `Range` with numeric `min`, `max` and `step`), the Bridge's six fields and Knowledge's two inputs on them, and the guard's allowlist emptied (F36 closed) with its import pattern naming the three primitives. The Builder's readings: the callers' redundant `minHeight` is dropped in all three Bridge places (the contract words it for `BridgeSystem.tsx:128` only); the `size` imports that became unused in `BridgeSystem.tsx` and `BridgeCommunications.tsx` are removed (the leftovers rule); `FilterRail.tsx`'s inputs now render an explicit `type="text"`; the guard's `ALLOWLIST` comment keeps its old sentence and appends the new one; the `ALLOWLIST.every(...)` line is kept (the reviewer called it vacuous: it contributes no evidence); 6.8-1 sits in a new final `describe` with two premise assertions. Checked by the orchestrator on the frozen tree: `tsc -b` exit 0; the 9 files of the M1 list, 166 passed (8 + 46 + 9 + 8 + 6 + 9 + 20 + 8 + 52 by file; the guard from 43 tests to 46).
   - **M2** (`150e31804`; 6 paths, +537/-76; 30 cases in `settingsStore.ad1312s3.test.ts`: 13 blocks and the 17 rows of 6.2-8). As drafted: the first config read is a `ResourceState` (`configRead`) and a snapshot that fails `isConfigSnapshot` is a failed read, never a crash (S3-D11); one read runs at a time, a call while it runs joins it, and a read that is no longer the latest never lands (S3-D10); `openSettings` never resets the draft, records the section it was asked for (`pendingSectionId`), selects it once the snapshot is here and drops an unknown id; `retryConfigRead` asks again; `closeSettings` closes the YAML layer too and keeps the draft (S3-D15); `host.ts` loses `HostView.settingsDraft` and the slot rule loses its Settings exception (S3-D9, S3-D17). The Builder's readings: case 6.2-9 renders `<SettingsMain />` without a `layout` prop (the prop arrives in M3a); the P3 second leg, the premise assertions of P2 and P3 and the P6 comment are in item 2. Checked by reading, by the orchestrator: the producer's body passes the validator (`routers/config.py:243,245` send `domain_order` as a list and `config_path` as `str(... or "")`, `:220` sends `enum_values` as a list, and `section_registry.py:46,58` make `FieldDescriptor.description` default to `""` while `SectionDescriptor.description` is required, so a section's description is always a string). Checked on the frozen tree: `tsc -b` exit 0; `src/store` 23 files, 568 tests (538 and the new 30); the seven navigation and deep-link files 77; the eight component files 164. The decisions of review round 1 (R1 to R5) are in section 27 and item 2.
   - **M3a** (`eeb95843b`; 9 paths, +589/-74; 12 cases: 4 in `settingsLayout.ad1312s3.test.ts` and 8 in `SettingsFields.ad1312s3.test.tsx`). As drafted: `settingsLayout.ts` (the orchestrator compared it with the 4.4 block by script: byte-identical); `SettingsMain.tsx` and `SettingsSidebar.tsx` as 4.6 writes them (a `Toggle` for bool fields, a wrapping group of `Button`s for enum options, an `Input` for int, float and text with one shared style and a width by layout, the three custom sections in one wrapper, a prototype-free `byDomain`); Perception's camera select as a `Select`; and `SettingsPanel.tsx` with its viewport state and the `layout` and `viewportHeight` props only. The Builder's readings: `SettingsPanel` computes `rect` as 4.5 writes it and uses only `rect.right` until M3b; `settings-custom-section` renders unconditionally (empty for a section with no custom panel); `FieldRow.layout` is required (the component is private); `fieldInputStyle` is top-level and `const stacked` sits after the sidebar's early return; 6.4-1 also asserts that a `"str"` kind renders as a text `Input`, 6.4-6 also asserts no inline outline and the font size, 6.3-3 also derives the widths through `settingsRect`, and 6.4-7 sets `navigator.mediaDevices` with `Object.defineProperty` and deletes it in `afterEach`. Its first run of the new files failed 6.4-6 on its own seed (`search: 'memory'`), which it repaired (`seed()` sets `search: ''`); the runner refused twice for host load and the Builder waited about ten minutes (not a failure). Its temporary five-mutant probe of its own cases (a `{}` grouping, the sidebar width, a native `<input>`, `checked={!value}`, no `flexWrap`; each restored by hash) is its report, not the campaign of record. Before the milestone the settings directory held 7 files and 31 tests and five other files 62; after it the settings directory holds 9 files and 43 tests, which with the same 62 is the 105 of the 14 files of the consolidated check. The decisions of review rounds 1 and 2 (R1 to R4, P7) are in section 27 and item 2.
   - **M3b** (`f0ee0d7ad`; 5 paths, +744/-28; 15 named cases and 19 runtime tests: 14 in `SettingsLifecycle.ad1312s3.test.tsx` and 6.8-2 appended to the guard, whose `it.each` adds four rows). As drafted (the new `SettingsConfirmStrip`; the panel's rect, lifecycle, strip and "Settings resource" region with the read status; the wrapping top bar with `Button`s and an `IconButton` Close; DISCARD's and APPLY's focus rule; the YAML view as an inner layer with its own Escape; the guard's five Settings files), plus E-M3b-1 (item 2). The Builder's readings: the YAML close `IconButton` keeps today's style and adds `textAlign: 'center'`; `SettingsTopBarProps` is exported; `STRIP_STYLE` and `STRIP_BUTTON` are typed `React.CSSProperties`; 6.5-11's bullets run in the order (a), host close, DISCARD; the amber border is compared as `style.border === '1px solid rgb(240, 176, 96)'`, because jsdom has no computed `border` shorthand and `toHaveStyle` would pass vacuously; 6.5-4 drives a held GET and then a 503; 6.5-3's Close path asserts focus before the click; 6.5-13 (c) blurs through an `instanceof HTMLElement` guard; the YAML view keeps its own loading text in its `pre`. Before the milestone the settings directory held 9 files and 43 tests and the nine consumer files 102; after it the lifecycle file holds 14 and the guard 51 (46, four dynamic rows and 6.8-2), the settings directory 10 files and 57 tests, and the consumers with the store files 10 files and 137. Checked by the orchestrator on the frozen tree: `tsc -b` exit 0; 16 files, 170 passed; 4 files, 24 passed. The Builder's own `tsc -b` after the top bar and the strip failed once on `SettingsPanel.tsx(54,8)` (TS2739, missing props: expected until the panel was built).
   - **M4a** (`031e10274`; 8 paths, +488/-6; 8 cases: 5 in `presentationReset.ad1312s3.test.tsx`, 6.6-5 appended to `AgentProfilePanel.size.ad1308s3c.test.tsx` and 2 in `WorkspaceFolder.settingsLink.ad1312s3.test.tsx`). As drafted: `resetPresentation` and `onPresentationReset` in `presentationState.ts` (the 4.7 block is contained verbatim in the built file: the orchestrator compared them by script); the two listeners (the main store unpins the Bridge in memory, the room returns to its default size); the sidebar's "Window layout" block through `SettingsConfirmStrip`; and the Work tab's link, the first caller of `openSettings(sectionId)`. The Builder's readings: the `settings-window-layout` div sits after the Advanced block with its styles copied from it; the Reset button is `display: 'block'` with `marginBottom: 8`; `LINK_STYLE` uses the file's `_AMBER`; the `_hint` parameter is renamed `content`; the "Window layout reset." note is not cleared by a later request; two comment lines are added (the room's effect and `CODE_EXECUTION_SECTION`); 6.6-4 takes `setBridgePinned(true)` as its premise; 6.6-2 also covers a throwing `removeItem` and a blocked `window.localStorage`; 6.6-5 adds one import line. Its throwaway probe, which rendered the real panel and was deleted, showed that Escape inside the reset strip keeps Settings open and puts focus on Reset window layout, and that no committed test pins that inside the panel (6.6-6 renders the sidebar only); the Builder said so, and the reviewer judged it not a finding (section 27). Before the milestone 17 files held 146 tests; after it 147 (only `AgentProfilePanel.size` moved, 6 -> 7; the guard stays 51). Checked on the frozen tree: `tsc -b` exit 0; 18 files, 103 passed; 10 files, 137 passed. Its sanity mutants (D2 and D4 to D10, killed by the named cases and restored by hash; D1 and D3 not run) are its report, not the campaign of record.
4. **M4b as built (section 9).** Four new files (`508b2a704`; 4 paths, +818/-0; tests and test data only, no production file): `ui/e2e/ad1312s3-settings.spec.ts` (757 lines as committed; the round-1 candidate had 755), the config pair `ui/playwright.ad1312s3.config.ts` and `ui/vite.ad1312s3.config.ts`, and `ui/e2e/fixtures/ad1312s3-config-snapshot.json`. **The config pair** is S2's cloned: port **5221** (`PROBOS_AD1312S3_PORT`, default 5221; `testMatch` `ad1312s3-settings.spec.ts`; `outputDir` `test-results/ad1312s3`; one worker, no retry; `webServer.command` `npm run dev -- --config vite.ad1312s3.config.ts`, so the app is Vite's development modules and not a production build), with three projects: `w390` at 390x844, `w768` at 768x1024 and `w1440` at 1440x900. **The fixture** is the router's own `get_config` answer for a default configuration with the Perception section registered (one `import probos.perception` before the call, as on a running vessel): 14 sections and 107 fields (`bool` 36, `enum` 3, `float` 15, `int` 15, `readonly` 2, `secret_present_only` 7, `str` 1, `text` 28, counted from the committed blob), 41,108 bytes on one line. **The five tests** (the `test(` lines of the committed spec; each runs in the three projects, 15 runs): E1 at line 422, "Settings sits below the band, fits the window, and every control outside the custom panels is at least 24 by 24"; E2 at 564, "the keyboard walk: Escape asks, Keep editing returns to Close, Discard and close returns to the band"; E3 at 644, "an open joins the held boot read, a refused read says so, and Retry recovers with focus kept"; E4 at 685, "the Work tab's hint opens Settings on Code Execution"; E5 at 710, "Reset window layout clears the two presentation preferences and nothing else". The setup is a local copy of S2's spec (`ad1312s2-knowledge.spec.ts`), which differs in the four places the spec's header names: the place is Settings, the app state adds the Bridge's pin and open flags and the profile opener, the fixtures after the first 23 keys are Settings' own, and the Knowledge locators, the Notebooks opener and the node marks are not copied. **Fixtures:** 34 exact keys through the issue-1369 isolation helper: the first 23 are the S3a first-load entries (with Ezri for its Alpha and without its Beta); 4 are this spec's own (`GET /api/config`, `GET /api/proactive/status`, `GET /api/connectors/scan-config`, and `GET /api/connectors/m365/mail-folders` answered 401); and **7 were added from `evidence.deniedHttp`**, by their exact keys, because the first runs showed them denied: `GET /api/system/extensions`, `GET /api/perception/budget`, `GET /api/voice/health`, `GET /api/lessons/status`, `GET /api/templates`, and the two `GET /api/work-items?assigned_to=<Ezri>` reads (`&limit=101` and `&status=done&limit=11`), each answered in the idle shape its consumer takes. After every test `escapedHttp`, `escapedSockets` and `browserErrors` are empty, the read that anchors the test was delivered and no write was delivered or denied (the `afterEach` asserts each); **`afterEach` does not require an empty denied-read list (F200).** **E3's fixed wait was replaced.** The first Builder's E3 held a fixed 500 ms wait; the M4b-run Builder replaced it with a page-level counter of the page's own `window.fetch` calls (`countFetches` and `fetchesIssued`, installed by `addInitScript`), read after `settle(page)` (two animation frames, which the comment has called not a React barrier since round 1), and its probe, a synthetic second GET, made E3 fail in all three projects. Its other changes to the first Builder's spec are the seven fixtures above and a `reportBox` comment fix. **What the runs reported** (the M4b-run Builder's report; `tabUntilFocused` records the walks in the `tab-walks` attachment, and the counts are identical at all three widths): E1, from the panel root to the first field, 20 Tab presses; E2, from the root to the Memory row 6, to the first text field 17, from Keep editing to Discard and close 1, and Shift+Tab to DISCARD 23; E5, from Keep layout to Reset 1. **The rects the runs reported** (`reportBox`, as `[left, top, right, bottom]`; E1 also asserts the panel's rect and the sidebar's width): the panel at `w390` [0,40,390,844], at `w768` [0,40,768,1024] and at `w1440` [0,40,1440,900]; the section list at `w390` [0,81,390,403], at `w768` [0,81,280,1005] and at `w1440` [0,81,280,881]; the main pane at `w390` [0,403,390,825], at `w768` [280,81,768,1005] and at `w1440` [280,81,1440,881]; the top bar 41 px tall and the status bar 19 px. **Controls scanned per section** (401 in all; scanned, and of those in the main pane): system 28 and 7, llm_tiers 49 and 28, memory 25 and 4, execution 27 and 6, voice 36 and 15, perception 39 and 18, avatars 26 and 5, ward_room 26 and 5, federation 23 and 2, channels 27 and 6, cloud_pickers 28 and 7, tools 25 and 4, proactive 21 and 0, connectors 21 and 0. **Undersized inside `settings-custom-section`** (reported only, F191): the Perception mode buttons are 20 px tall (358x20 at `w1440`, 134x20 at `w768`, 106.7x20 at `w390`), two Perception toggles are 13 px tall, the Proactive input is 13x13 and a Connectors button is 12 px tall. **The three other configs** ran with these counts: `ad1202` 40 passed, `ad1308s2b` 24 passed and `ad1312s2` 8 passed (before the last comment edits; none of them loads these files). The run series is item 7 and the review (two rounds) is in section 27. `tsc -b` does not check `ui/e2e/`, so the spec is checked by running it.

5. **Counts and pins.** **88 named cases and 94 runtime tests at HEAD**: the contract's 74 and 80 (section 18 item 1) plus the 14 pins of the campaign (`86e45f0a7`). The facts file's section C counts the new test files only: **68 `it` and `it.each` blocks and 84 cases**, counting each row of an `it.each` as one (section 6's rule). The 17 rows of 6.2-8 are one block, so the contract's 71 named cases in the 7 new files are 55 blocks, and the 13 pins in those files make the 68. The cases S3 added to existing files are counted here from the diff against the base.

| File | Cases at HEAD | Contract | Added by the pins |
|---|---|---|---|
| `ui/src/components/ui/__tests__/formPrimitives.ad1312s3.test.tsx` | 9 | 8 | 1 (6.1-9) |
| `ui/src/store/__tests__/settingsStore.ad1312s3.test.ts` | 34 | 30 | 4 (6.2-15 to 6.2-18) |
| `ui/src/components/settings/__tests__/settingsLayout.ad1312s3.test.ts` | 4 | 4 | 0 |
| `ui/src/components/settings/__tests__/SettingsFields.ad1312s3.test.tsx` | 10 | 8 | 2 (6.4-9, 6.4-10) |
| `ui/src/components/settings/__tests__/SettingsLifecycle.ad1312s3.test.tsx` | 18 | 14 | 4 (6.5-15 to 6.5-18) |
| `ui/src/layout/__tests__/presentationReset.ad1312s3.test.tsx` | 6 | 5 | 1 (a reset passes: the sixth case) |
| `ui/src/components/profile/__tests__/WorkspaceFolder.settingsLink.ad1312s3.test.tsx` | 3 | 2 | 1 (6.7-3) |
| **the 7 new files** | **84** | **71** | **13** |
| `ui/src/components/profile/__tests__/AgentProfilePanel.size.ad1308s3c.test.tsx` (existing) | +2 | 1 (6.6-5) | 1 (the room unmounts) |
| `ui/src/components/ui/__tests__/convertedAreas.guard.test.ts` (existing) | +2 named and +6 rows | 2 named (6.8-1, 6.8-2) and 6 rows | 0 |
| **total** | **88 named, 94 runtime** | **74 named, 80 runtime** | **14** |

**How the existing files were counted** (`git diff 36026cb14 HEAD -- <file>`, with `git show <rev>:<file>` counted by a script). The size file: the diff adds two `it(` lines, "a presentation reset returns the room to its default size and writes the default" and "the room stops listening for a presentation reset when it unmounts", and the file holds 6 `it(` lines at the base and 8 at HEAD. The guard: the diff adds three `it(` lines, one of which is the Bridge case with its title changed from "exactly six field entries" to "exactly zero field entries" (P5), so the new cases are 6.8-1 and 6.8-2 (`it(` count 9 at the base and 11 at HEAD; `it.each(` count 4 at both); the diff adds `KNOWLEDGE_FILES` (2 files) and `SETTINGS_FILES` (5 files) to `CONVERTED` and `settings/SettingsPanel.tsx` to `CONTROL_FREE`, and the `it.each` over the converted files that are not control-free gains 2 + (5 - 1) = 6 rows. The Vitest baselines agree: the guard ran 43 tests at the base (the M1 commit body), 46 after M1 and 51 after M3b (facts D, `guard 51 passed (51)`), which is +8 = 2 + 6. So the new runtime tests are 84 + 2 + 2 + 6 = 94, and the named cases 84 + 2 + 2 = 88. The campaign's baselines (facts D) check the per-file counts: S3A 60 = 9 + 51, S3D 17 = 6 + 8 + 3, S3C 83 = 10 + 4 + 18 + 51. By milestone the commit bodies give named and runtime counts of M1 9 and 11, M2 30 and 30, M3a 12 and 12, M3b 15 and 19, and M4a 8 and 8, which are the contract's 74 and 80: section 18 item 1 holds at M4a and reads 88 and 94 after the pins. The existing test files S3 changed (facts C): `ui/e2e/ad1202-bridge-shell.spec.ts` +2/-2 (P7), `AgentProfilePanel.size.ad1308s3c.test.tsx` +57/-0, `SettingsLabels.ad1202.test.tsx` +5/-4 (P4), `convertedAreas.guard.test.ts` +61/-17 (P5, 6.8-1, 6.8-2), `host.ad1308s2.test.ts` +11/-10 (P1, P2), `host.pin.ad1308s3e.test.ts` +1/-1 (P6) and `hostPaths.ad1308s2.test.tsx` +11/-3 (P3).

**The 14 pins (`86e45f0a7`; 4 + 4 + 6), the case and the probes each kills.** Probe ids are per part (`S3A-P1`, `S3B-P1`, `S3C-P1`) and are not the follow-ups F191 to F200. Each case is appended at the end of its file so that the contract's numbers hold; the harness reports a row KILLED whenever its command fails, so each kill was confirmed by the name of the failing test, which is the new case (the pins proofs, facts D).

| Part | Case (file) | Probes it kills |
|---|---|---|
| A | 6.1-9 "Range with no style from the caller keeps the default maxWidth of 100%" (`formPrimitives.ad1312s3.test.tsx`) | S3A-P3 |
| A | "a reset tells the listeners it had when the pass began: one removed or added during the pass changes the next reset, not this one" (`presentationReset.ad1312s3.test.tsx`, its sixth case) | S3A-P10 |
| A | "the room stops listening for a presentation reset when it unmounts" (`AgentProfilePanel.size.ad1308s3c.test.tsx`; a hoisted counter and a call-through `vi.mock` of `layout/presentationState` count each subscribe and unsubscribe) | S3A-P13 **and S3A-P14** |
| A | 6.7-3 "the link is underlined, so colour is not the only cue that the hint holds a link" (`WorkspaceFolder.settingsLink.ad1312s3.test.tsx`) | S3A-P16 |
| B | 6.2-15 "a snapshot that omits its optional fields is accepted" | S3B-P1 and S3B-P2 |
| B | 6.2-16 "a 422 whose body is null is a rejection with an empty error list and the validation text" | S3B-P4 (and S3B-P3, which 6.2-10 already killed) |
| B | 6.2-17 "a recovered read clears the message of the failed one" | S3B-P9 |
| B | 6.2-18 "opening a known section after load clears the search" | S3B-P10 |
| C | 6.4-9 "gated text, number and enum fields are disabled, say why and look dimmed" | S3C-P20, S3C-P23 and its single sites S3C-P23a, b and c |
| C | 6.4-10 "the Connectors section sits inside the one custom-section wrapper" | S3C-P24 |
| C | 6.5-15 "the stacked panel is a column with a focus region and a height-capped section list" (322 px = `Math.max(160, Math.round(0.4 * (844 - 40)))`, the figure of 4.4) | S3C-P9, S3C-P10, S3C-P12 |
| C | 6.5-16 "the top bar keeps a 6px row gap and its three buttons never wrap their labels" | S3C-P14, S3C-P15 and its single sites S3C-P15a, b and c |
| C | 6.5-17 "a key other than Escape leaves the YAML view open" | S3C-P19 |
| C | 6.5-18 "a window that reports no finite width reads as the narrowest layout" | S3C-P11 |

These pin 20 probes: of the 29 probes that survived the first runs (A 7, B 8, C 14), 20 are pinned (A 5, B 5, C 10), 2 are class 3 (S3A-P2, S3B-P7) and 7 are class 1 (item 6). **The numbering of the result tables.** In `presentationReset.ad1312s3.test.tsx` the tables number the cases by their position in the file: the Window layout control (this contract's 6.6-6, because the contract's 6.6-5 is the room case appended to the size file) is the fifth case and the tables call it 6.6-5 (they kill D1, D3, D7, D8 and S3A-P15 by it), and the sixth case, the pin of S3A-P10, is the tables' 6.6-6. In the other new files the `it(` order at HEAD (`git show HEAD:<file>`) gives the contract's number or the pin's number above, and the existing size file and guard are named by title in the tables. **The room case also killed S3A-P14**, which the part A brief had classed as not observable: re-subscribing after every render shows in the subscribe count, so P14 left the equivalents (item 6). **The correction of the class decision for S3C-P11.** The orchestrator left it alive in the first runs as class 1, equivalent, on the reason "no test in `ui/src` sets a non-finite `innerWidth`". That absence claim was false: `recordsRect.ad1308s3c.test.tsx:113-140` sets one (`mountRecordsAt(Number.NaN, Number.NaN)`; the `Number.NaN` rows are at `:121,124,126` and the consumer case at `:140`, found again for this record with `git grep -n "NaN"` on that file at HEAD). The orchestrator's grep, a pattern of the form `innerWidth[^\n]{0,40}(NaN|Infinity)`, missed it because the helper takes the width as an argument, and a claim of absence rested on a search that could not find the case. The pins review (round 1, finding 5) disproved it; P11 is pinned by 6.5-18 (`SettingsLifecycle.ad1312s3.test.tsx:601-604`, with the premise `expect(window.innerWidth).toBeNaN()`; the probe fails it with `'row'` against `'column'`), and it is the only verdict of the campaign that changed after the first final run.
6. **The mutation campaign of record (section 14, its manifest and the rows the build added).** Each row is one or more exact-string edits across one or more files (the manifest after section 14: 164 lines in 4 lists, written from the files built at `031e10274`; `old` occurs once on every line); each distinct command's baseline ran first, and the restored file was compared with the original after every row: **no restore failure in any run** (facts D). A row is KILLED when its command fails, and each kill was confirmed by the name of the failing test, which is the row's case. The three Vitest parts ran in three lab roots, each found equal to the tree at M4a by the orchestrator's `compare_lab_tree.py` (1,064 entries, 0 mismatches), and the browser rows in the browser lab at M4a plus the four M4b files. The production files the campaign edited are the same blobs at HEAD (the second table below), so the campaign of record is a campaign of the committed code.

   **The counts.** The 101 rows of section 14 as corrected (item 2) are 94 Vitest rows (A1 to A12 and D1 to D10, 22; B1 to B35, 35; C1 to C37, 37) and the 7 browser rows E1 to E7. **First runs, before the pins:** part A 22 rows, all KILLED, and 16 probes (KILLED 9, SURVIVED 7); part B 49 rows (the 35 and 14 probes: KILLED 40, SURVIVED 9, the 9 being B32 and 8 probes); part C 89 rows (KILLED 46, SURVIVED 43; of its 24 probes 10 were killed and 14 survived: the Builder's count). The wide reruns of the surviving probes (part A 7 rows: 1 killed, 6 survived; part B 8 rows: 1 killed, 7 survived, then 4 second reruns: 4 survived) told class 3 from the rest. Every row of section 14 as drafted was killed by a case it names, except B32 and (after E-M3b-1) C12. **The pins proofs** (each surviving probe against its new case): part A 4 rows, part B 5 rows and part C 15 rows, every one KILLED. **The pins' repair proofs:** part A 3 rows (S3A-P3, P13 and P14, killed), part B none (no result file), part C 6 rows (S3C-P11, P20, P23 and its three sites, killed). **The final runs** (the record: `final2` for parts A and C and `final` for part B, on the test files after the pins and their repair): part A 54 rows, KILLED 51, SURVIVED 3; part B 67 rows, KILLED 48, SURVIVED 19; part C 115 rows, KILLED 64, SURVIVED 51 (its first final, before the pins repair: KILLED 63, SURVIVED 52, the difference being S3C-P11). **The browser rows:** E1 to E7, 7 rows, all KILLED, run twice, on the spec before its review repair and on the committed spec. **What the wide rows mean.** Rows whose id ends in `w` or `w2` repeat a probe's edit against a wider selection of existing test files, and each is conditioned "only if the narrow probe survives", yet the final records ran them for every probe. A wide row that survives beside a narrow row that a pin killed records only that the wider selection does not hold the pin's file: it is not a survivor. By the tables, 46 of part C's 51 survivors are wide rows (8 of them of the four probes that stay alive), 15 of part B's 19 are (2 of them of probes that stay alive), and 1 of part A's 3 is (S3A-P12w). A wide row that is KILLED beside a surviving narrow row is class 3.

- part A, first run file mut-out-1312s3-a.json (before the pins): 22 rows; KILLED 22; restore failures 0; baselines: S3A 59 passed (59), S3D 14 passed (14)
- part A, first run file mut-out-1312s3-a-probes.json (before the pins): 16 rows; KILLED 9, SURVIVED 7; restore failures 0; baselines: S3A 59 passed (59), S3D 14 passed (14)
- part A, first run file mut-out-1312s3-a-wide.json (before the pins): 7 rows; KILLED 1, SURVIVED 6; restore failures 0; baselines: S3Aw 103 passed (103), S3Dw 33 passed (33), S3Dwl 18 passed (18), S3Dwr 19 passed (19)
- part A, the pins proofs (the surviving probes against the new cases): 4 rows; KILLED 4; restore failures 0; baselines: S3A 60 passed (60), S3D 17 passed (17)
- part A, the pins repair proofs (the review repair): 3 rows; KILLED 3; restore failures 0; baselines: S3A 60 passed (60), S3D 17 passed (17)
- part A, final run (the record: final2, after the pins repair): 54 rows; KILLED 51, SURVIVED 3; restore failures 0; baselines: S3A 60 passed (60), S3Aw 104 passed (104), S3D 17 passed (17), S3Dw 36 passed (36), S3Dwl 19 passed (19), S3Dwr 21 passed (21)
- part A, the first final run (before the pins repair): 54 rows; KILLED 51, SURVIVED 3; restore failures 0; baselines: S3A 60 passed (60), S3Aw 104 passed (104), S3D 17 passed (17), S3Dw 36 passed (36), S3Dwl 19 passed (19), S3Dwr 21 passed (21)
- part B, first run file mut-out-1312s3-b.json (before the pins): 49 rows; KILLED 40, SURVIVED 9; restore failures 0; baselines: s3b 62 passed (62)
- part B, first run file mut-out-1312s3-b-wide.json (before the pins): 8 rows; KILLED 1, SURVIVED 7; restore failures 0; baselines: storewide 57 passed (57)
- part B, first run file mut-out-1312s3-b-wide2.json (before the pins): 4 rows; SURVIVED 4; restore failures 0; baselines: storewide2 47 passed (47)
- part B, the pins proofs (the surviving probes against the new cases): 5 rows; KILLED 5; restore failures 0; baselines: s3b 66 passed (66)
- part B, the pins repair proofs (the review repair): no result file.
- part B, final run (the record: final): 67 rows; KILLED 48, SURVIVED 19; restore failures 0; baselines: hostwide 12 passed (12), s3b 66 passed (66), storewide 57 passed (57), storewide2 47 passed (47)
- part C, first run file mut-out-1312s3-c.json (before the pins): 89 rows; KILLED 46, SURVIVED 43; restore failures 0; baselines: fields 8 passed (8), guard 51 passed (51), layout 4 passed (4), layoutlife 18 passed (18), life 14 passed (14), s3c 77 passed (77), wide 24 passed (24), wide2 30 passed (30)
- part C, the pins proofs (the surviving probes against the new cases): 15 rows; KILLED 15; restore failures 0; baselines: s3c 82 passed (82)
- part C, the pins repair proofs (the review repair): 6 rows; KILLED 6; restore failures 0; baselines: s3c 83 passed (83)
- part C, final run (the record: final2, after the pins repair): 115 rows; KILLED 64, SURVIVED 51; restore failures 0; baselines: fields 10 passed (10), guard 51 passed (51), layout 4 passed (4), layoutlife 22 passed (22), life 18 passed (18), s3c 83 passed (83), wide 24 passed (24), wide2 30 passed (30)
- part C, the first final run (before the pins repair): 115 rows; KILLED 63, SURVIVED 52; restore failures 0; baselines: fields 10 passed (10), guard 51 passed (51), layout 4 passed (4), layoutlife 21 passed (21), life 17 passed (17), s3c 82 passed (82), wide 24 passed (24), wide2 30 passed (30)
- browser rows, mut-out-1312s3-browser.json (the first run, on the spec before its review repair): 7 rows; KILLED 7; restore failures 0; baselines: spec
- browser rows, mut-out-1312s3-browser-final.json (the final run, on the committed spec): 7 rows; KILLED 7; restore failures 0; baselines: spec

### Part A, final run (the record)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| A1 | ui/Input.tsx | Input: the caller's style spread after the floors (the floors no longer land last) | KILLED | "Input lands the callers style on the defaults ..." |
| A2 | ui/Input.tsx | Input: FIELD_DEFAULTS loses maxWidth 100% | KILLED | 6.1-5, 6.1-9, "Input lands the callers style on the defaults ..." |
| A3 | ui/Input.tsx | Input: the type attribute is always text (a number or search field loses its role) | KILLED | 6.1-3 |
| A4 | ui/Input.tsx | Input: the focus marker is not rendered | KILLED | 6.1-1 |
| A5 | ui/Select.tsx | Select: the caller's style spread after the floors | KILLED | 6.1-5 |
| A6 | ui/Range.tsx | Range: the type attribute takes a caller's type (a cast bypasses the Omit) | KILLED | 6.1-6 |
| A7 | ui/Range.tsx | Range: the caller's style spread after the floors | KILLED | 6.1-7 |
| A8 | bridge/BridgeEnvironment.tsx | BridgeEnvironment: the ambient-volume Range is a raw <input type=range> | KILLED | "BridgePanel.tsx and BridgeLauncher.tsx hold no...", "the Settings files are scanned and clean, and ...", "the seven Bridge files scan clean with exactly..." |
| A9 | knowledge/FilterRail.tsx | FilterRail: the filter field is a raw <input> | KILLED | "BridgePanel.tsx and BridgeLauncher.tsx hold no...", "the Knowledge fields are scanned, and the shar...", "the Settings files are scanned and clean, and ...", "the seven Bridge files scan clean with exactly..." |
| A10 | ui/Input.tsx | Input: the minWidth floor removed | KILLED | "Input lands the callers style on the defaults ..." |
| A11 | ui/Select.tsx | Select: the minWidth floor removed | KILLED | 6.1-5 |
| A12 | ui/Range.tsx | Range: the minWidth floor removed | KILLED | 6.1-7, 6.1-9 |
| D1 | layout/presentationState.ts | resetPresentation: the legacy key is not removed | KILLED | 6.6-1, 6.6-2, 6.6-3, 6.6-5 |
| D2 | layout/presentationState.ts | resetPresentation: an absent key is removed and counted (the getItem null check removed) | KILLED | 6.6-1, 6.6-2 |
| D3 | layout/presentationState.ts | resetPresentation: only the Bridge spec is walked (the room keys survive) | KILLED | 6.6-1, 6.6-2, 6.6-3, 6.6-5 |
| D4 | layout/presentationState.ts | onPresentationReset: the unsubscribe does nothing | KILLED | 6.6-3, 6.6-6 |
| D5 | store/useStore.ts | useStore: the reset listener pins the Bridge instead of unpinning it | KILLED | 6.6-4 |
| D6 | profile/AgentProfilePanel.tsx | AgentProfilePanel: the room's reset listener does nothing | KILLED | "a presentation reset returns the room to its d..." |
| D7 | settings/SettingsSidebar.tsx | SettingsSidebar doReset: focus is not put back on the Reset window layout button | KILLED | 6.6-5 |
| D8 | settings/SettingsSidebar.tsx | SettingsSidebar doReset: the reset is never called | KILLED | 6.6-5 |
| D9 | profile/WorkspaceFolder.tsx | WorkspaceFolder: the link opens Settings with no section | KILLED | 6.7-2 |
| D10 | profile/WorkspaceFolder.tsx | WorkspaceFolder: the link names a section that is not Code Execution | KILLED | 6.7-2 |
| S3A-P1 | ui/Select.tsx | protects the focus marker of Select (the shared focus ring keys on data-hxi-focus); S3A | KILLED | 6.1-5 |
| S3A-P2 | ui/Range.tsx | protects the focus marker of Range (Input is A4, Select is P1); S3A | SURVIVED | - |
| S3A-P3 | ui/Range.tsx | protects the maxWidth 100% default in Range (the caller may narrow it; 6.1-7 passes maxWid | KILLED | 6.1-9 |
| S3A-P4 | ui/Input.tsx, ui/Range.tsx, ui/Select.tsx | protects the minHeight floor of all three primitives (three edits, one run; each primitive | KILLED | 6.1-5, 6.1-7, "Input lands the callers style on the defaults ..." |
| S3A-P5 | ui/Input.tsx, ui/Range.tsx, ui/Select.tsx | protects the border-box floor of all three primitives (three edits, one run; the caller's  | KILLED | 6.1-5, 6.1-7, "Input lands the callers style on the defaults ..." |
| S3A-P6 | bridge/BridgeEnvironment.tsx | protects the Bridge's other swapped field: the Voice picker (two edits: the opening and th | KILLED | "BridgePanel.tsx and BridgeLauncher.tsx hold no...", "the Settings files are scanned and clean, and ...", "the seven Bridge files scan clean with exactly..." |
| S3A-P7 | knowledge/KnowledgeSearchBox.tsx | protects Knowledge's other swapped field: the search box; S3A | KILLED | "BridgePanel.tsx and BridgeLauncher.tsx hold no...", "the Knowledge fields are scanned, and the shar...", "the Settings files are scanned and clean, and ...", "the seven Bridge files scan clean with exactly..." |
| S3A-P8 | layout/presentationState.ts | protects the try/catch around each storage call of resetPresentation (the catch rethrows,  | KILLED | 6.6-2 |
| S3A-P9 | layout/presentationState.ts | protects the try/catch around each listener (the catch rethrows, so one listener's failure | KILLED | 6.6-3 |
| S3A-P10 | layout/presentationState.ts | protects the copy of the listener set made before iterating (a listener that unsubscribes  | KILLED | 6.6-6 |
| S3A-P11 | layout/presentationState.ts | protects the legacyKey === undefined skip (the Bridge spec has no legacy key; without the  | KILLED | 6.6-2 |
| S3A-P12 | layout/presentationState.ts | protects the store !== null guard of resetPresentation (a null store would throw inside th | SURVIVED | - |
| S3A-P13 | profile/AgentProfilePanel.tsx | protects the room's unsubscribe: the effect returns nothing, so the listener outlives the  | KILLED | "the room stops listening for a presentation re..." |
| S3A-P14 | profile/AgentProfilePanel.tsx | protects the room's effect dependency []: with none the effect re-subscribes after every r | KILLED | "the room stops listening for a presentation re..." |
| S3A-P15 | settings/SettingsSidebar.tsx | protects keepLayout's focus return to the Reset window layout button; S3D | KILLED | 6.6-5 |
| S3A-P16 | profile/WorkspaceFolder.tsx | protects the link's underline in WorkspaceFolder (LINK_STYLE: the only cue besides colour  | KILLED | 6.7-3 |
| S3A-P1w | ui/Select.tsx | WIDE RERUN (only if S3A-P1 survives): protects the focus marker of Select (the shared focu | KILLED | 6.1-5, "every control in the fully expanded Bridge is ..." |
| S3A-P2w | ui/Range.tsx | WIDE RERUN (only if S3A-P2 survives): protects the focus marker of Range (Input is A4, Sel | KILLED | "every control in the fully expanded Bridge is ..." |
| S3A-P3w | ui/Range.tsx | WIDE RERUN (only if S3A-P3 survives): protects the maxWidth 100% default in Range (the cal | KILLED | 6.1-9 |
| S3A-P4w | ui/Input.tsx, ui/Range.tsx, ui/Select.tsx | WIDE RERUN (only if S3A-P4 survives): protects the minHeight floor of all three primitives | KILLED | 6.1-5, 6.1-7, "Input lands the callers style on the defaults ...", "every control in the fully expanded Bridge is ..." |
| S3A-P5w | ui/Input.tsx, ui/Range.tsx, ui/Select.tsx | WIDE RERUN (only if S3A-P5 survives): protects the border-box floor of all three primitive | KILLED | 6.1-5, 6.1-7, "Input lands the callers style on the defaults ..." |
| S3A-P6w | bridge/BridgeEnvironment.tsx | WIDE RERUN (only if S3A-P6 survives): protects the Bridge's other swapped field: the Voice | KILLED | "BridgePanel.tsx and BridgeLauncher.tsx hold no...", "the Settings files are scanned and clean, and ...", "the seven Bridge files scan clean with exactly..." |
| S3A-P7w | knowledge/KnowledgeSearchBox.tsx | WIDE RERUN (only if S3A-P7 survives): protects Knowledge's other swapped field: the search | KILLED | "BridgePanel.tsx and BridgeLauncher.tsx hold no...", "the Knowledge fields are scanned, and the shar...", "the Settings files are scanned and clean, and ...", "the seven Bridge files scan clean with exactly..." |
| S3A-P8w | layout/presentationState.ts | WIDE RERUN (only if S3A-P8 survives): protects the try/catch around each storage call of r | KILLED | 6.6-2 |
| S3A-P9w | layout/presentationState.ts | WIDE RERUN (only if S3A-P9 survives): protects the try/catch around each listener (the cat | KILLED | 6.6-3 |
| S3A-P10w | layout/presentationState.ts | WIDE RERUN (only if S3A-P10 survives): protects the copy of the listener set made before i | KILLED | 6.6-6 |
| S3A-P11w | layout/presentationState.ts | WIDE RERUN (only if S3A-P11 survives): protects the legacyKey === undefined skip (the Brid | KILLED | 6.6-2 |
| S3A-P12w | layout/presentationState.ts | WIDE RERUN (only if S3A-P12 survives): protects the store !== null guard of resetPresentat | SURVIVED | - |
| S3A-P13w | profile/AgentProfilePanel.tsx | WIDE RERUN (only if S3A-P13 survives): protects the room's unsubscribe: the effect returns | KILLED | "the room stops listening for a presentation re..." |
| S3A-P14w | profile/AgentProfilePanel.tsx | WIDE RERUN (only if S3A-P14 survives): protects the room's effect dependency []: with none | KILLED | "the room stops listening for a presentation re..." |
| S3A-P15w | settings/SettingsSidebar.tsx | WIDE RERUN (only if S3A-P15 survives): protects keepLayout's focus return to the Reset win | KILLED | 6.6-5 |
| S3A-P16w | profile/WorkspaceFolder.tsx | WIDE RERUN (only if S3A-P16 survives): protects the link's underline in WorkspaceFolder (L | KILLED | 6.7-3 |

### Part A, proofs (mut-out-1312s3-a-pins.json: each surviving probe against its new or repaired case)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| S3A-P3 | ui/Range.tsx | protects the maxWidth 100% default in Range (the caller may narrow it; 6.1-7 passes maxWid | KILLED | 6.1-9 |
| S3A-P10 | layout/presentationState.ts | protects the copy of the listener set made before iterating (a listener that unsubscribes  | KILLED | 6.6-6 |
| S3A-P13 | profile/AgentProfilePanel.tsx | protects the room's unsubscribe: the effect returns nothing, so the listener outlives the  | KILLED | "the room stops listening for a presentation re..." |
| S3A-P16 | profile/WorkspaceFolder.tsx | protects the link's underline in WorkspaceFolder (LINK_STYLE: the only cue besides colour  | KILLED | 6.7-3 |

### Part A, proofs (mut-out-1312s3-a-pinsrepair1.json: each surviving probe against its new or repaired case)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| S3A-P3 | ui/Range.tsx | protects the maxWidth 100% default in Range (the caller may narrow it; 6.1-7 passes maxWid | KILLED | 6.1-9 |
| S3A-P13 | profile/AgentProfilePanel.tsx | protects the room's unsubscribe: the effect returns nothing, so the listener outlives the  | KILLED | "the room stops listening for a presentation re..." |
| S3A-P14 | profile/AgentProfilePanel.tsx | protects the room's effect dependency []: with none the effect re-subscribes after every r | KILLED | "the room stops listening for a presentation re..." |

### Part B, final run (the record)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| B1 | store/useSettingsStore.ts | a call while a read runs no longer joins it (two GETs); 6.2-4 also sends three GETs | KILLED | 6.2-4, 6.2-5 |
| B2 | store/useSettingsStore.ts | a read that is no longer the latest lands anyway (the seq check is off) | KILLED | 6.2-11 |
| B3 | store/useSettingsStore.ts | a pending id is applied without the known-section check (an unknown id selects itself befo | KILLED | 6.2-2 |
| B4 | store/useSettingsStore.ts | a landed read ignores the requested section (it always selects the first) | KILLED | 6.2-1, 6.2-4, 6.2-5 |
| B5 | store/useSettingsStore.ts | a landed read with a requested section no longer clears the search | KILLED | 6.2-1 |
| B6 | store/useSettingsStore.ts | a landed read keeps the pending id (the comment is part of the anchor: counted as built) | KILLED | 6.2-1, 6.2-2 |
| B7 | store/useSettingsStore.ts | a thrown read is a failed resource, not an unavailable one | KILLED | 6.2-6 |
| B8 | store/useSettingsStore.ts | a refused read loses its status in the message ("config GET failed") | KILLED | 6.2-6, 6.2-17 |
| B9 | store/useSettingsStore.ts | a call without an id clears the pending id instead of keeping it | KILLED | 6.2-4 |
| B10 | store/useSettingsStore.ts | opening a loaded store resets the draft again (the pre-S3 behaviour) | KILLED | 6.2-3, 6.2-13 |
| B11 | store/useSettingsStore.ts | an unknown pending id after load is selected anyway (the known check is always true) | KILLED | 6.2-2 |
| B12 | store/useSettingsStore.ts | the save path trusts any body (the validator is skipped in _fetchSnapshot) | KILLED | 6.2-12 |
| B13 | store/useSettingsStore.ts | a 422 keeps every record, well-formed or not (the loc and msg checks are removed) | KILLED | 6.2-10 |
| B14 | navigation/host.ts | Settings is never closed by the slot rule (the S3-D17 rule is reverted); the host cases 6. | KILLED | 6.1-1, 6.1-7, 6.1-8, 6.5-6, 6.1-21, 6.2-13 |
| B15 | store/useSettingsStore.ts | the config record check is removed | KILLED | 6.2-8a |
| B16 | store/useSettingsStore.ts | the section_count type check is off | KILLED | 6.2-8b |
| B17 | store/useSettingsStore.ts | the config_path check is off | KILLED | 6.2-8c |
| B18 | store/useSettingsStore.ts | the domain_order check is off | KILLED | 6.2-8d |
| B19 | store/useSettingsStore.ts | the sections array check is removed (a throw reads unavailable, not failed) | KILLED | 6.2-12, 6.2-8e |
| B20 | store/useSettingsStore.ts | the section record check is off (a throw reads unavailable) | KILLED | 6.2-8f |
| B21 | store/useSettingsStore.ts | the section_id check is off | KILLED | 6.2-8g |
| B22 | store/useSettingsStore.ts | the section label check is off | KILLED | 6.2-8h |
| B23 | store/useSettingsStore.ts | the section domain check is off | KILLED | 6.2-8i |
| B24 | store/useSettingsStore.ts | the section description check is off | KILLED | 6.2-8j |
| B25 | store/useSettingsStore.ts | the section fields array check is removed (a throw reads unavailable) | KILLED | 6.2-8k |
| B26 | store/useSettingsStore.ts | the field record check is off (a throw reads unavailable) | KILLED | 6.2-8l |
| B27 | store/useSettingsStore.ts | the field_id check is off | KILLED | 6.2-8m |
| B28 | store/useSettingsStore.ts | the field label check is off | KILLED | 6.2-8n |
| B29 | store/useSettingsStore.ts | the field kind check is off | KILLED | 6.2-8o |
| B30 | store/useSettingsStore.ts | the enum_values check of an enum field is off | KILLED | 6.2-8p |
| B31 | store/useSettingsStore.ts | isStringArray accepts any array (the every check is removed) | KILLED | 6.2-8p |
| B32 | store/useSettingsStore.ts | the finally that clears configReadInFlight is removed; a stale promise is never joined bec | SURVIVED | - |
| B33 | store/useSettingsStore.ts | the field description check is off | KILLED | 6.2-8q |
| B34 | store/useSettingsStore.ts | closeSettings no longer closes the YAML view | KILLED | 6.2-14 |
| B35 | store/useSettingsStore.ts | loadSnapshot reads again when already loaded (retryConfigRead after recovery sends a third | KILLED | 6.2-7 |
| S3B-P1 | store/useSettingsStore.ts | protects the absent-optional rule of optionalString: a missing config_path or description  | KILLED | 6.2-15 |
| S3B-P2 | store/useSettingsStore.ts | protects the absent-optional rule of domain_order: a snapshot without domain_order is acce | KILLED | 6.2-15 |
| S3B-P3 | store/useSettingsStore.ts | protects the wiring of applyErrorsOf in applyDraft: the 422 branch stores the filtered err | KILLED | 6.2-10, 6.2-16 |
| S3B-P4 | store/useSettingsStore.ts | protects the record guard of applyErrorsOf: a 422 whose JSON body is null gives no errors  | KILLED | 6.2-16 |
| S3B-P5 | store/useSettingsStore.ts | protects the failure string of _fetchSnapshot for a malformed body (the save path's messag | KILLED | 6.2-12 |
| S3B-P6 | store/useSettingsStore.ts | protects readConfig's loaded write (a landed read marks the store loaded) | KILLED | 6.2-1, 6.2-2, 6.2-7, 6.2-11, 6.2-15, 6.2-18 |
| S3B-P7 | store/useSettingsStore.ts | protects readConfig's csrfFetchedAt write (a landed read stamps the token's age; the save  | SURVIVED | - |
| S3B-P8 | store/useSettingsStore.ts | protects readConfig's applyStatus reset on a landed read | SURVIVED | - |
| S3B-P9 | store/useSettingsStore.ts | protects readConfig's applyMessage reset on a landed read (a recovered read no longer show | KILLED | 6.2-17 |
| S3B-P10 | store/useSettingsStore.ts | protects selectPending's search reset: a requested section after load clears the search (t | KILLED | 6.2-18 |
| S3B-P11 | store/useSettingsStore.ts | protects retryConfigRead: it reads again after a failure (the action made a no-op) | KILLED | 6.2-7, 6.2-17 |
| S3B-P12 | store/useSettingsStore.ts | protects openSettings's openedAt write (the stamp of each open) | SURVIVED | - |
| S3B-P13 | store/useSettingsStore.ts | protects the loading term of the join in readConfig (the evidence behind B32): a call afte | KILLED | 6.2-11, 6.2-12, 6.2-13, 6.2-14, 6.2-15, 6.2-16, 6.2-17, 6.2-18 |
| S3B-P14 | navigation/host.ts | protects the unchanged room exemption of surfacesToClose next to the deleted Settings line | KILLED | 6.1-9, 6.1-21 |
| S3B-P1w | store/useSettingsStore.ts | WIDE RERUN (only if S3B-P1 survives): protects the absent-optional rule of optionalString: | SURVIVED | - |
| S3B-P2w | store/useSettingsStore.ts | WIDE RERUN (only if S3B-P2 survives): protects the absent-optional rule of domain_order: a | SURVIVED | - |
| S3B-P3w | store/useSettingsStore.ts | WIDE RERUN (only if S3B-P3 survives): protects the wiring of applyErrorsOf in applyDraft:  | SURVIVED | - |
| S3B-P4w | store/useSettingsStore.ts | WIDE RERUN (only if S3B-P4 survives): protects the record guard of applyErrorsOf: a 422 wh | SURVIVED | - |
| S3B-P5w | store/useSettingsStore.ts | WIDE RERUN (only if S3B-P5 survives): protects the failure string of _fetchSnapshot for a  | SURVIVED | - |
| S3B-P6w | store/useSettingsStore.ts | WIDE RERUN (only if S3B-P6 survives): protects readConfig's loaded write (a landed read ma | KILLED | "the first save sends the token the page mount ..." |
| S3B-P7w | store/useSettingsStore.ts | WIDE RERUN (only if S3B-P7 survives): protects readConfig's csrfFetchedAt write (a landed  | KILLED | "a token 239.999 s old is sent as it is", "a 200 with a flag of 0 keeps the restart statu...", "a 200 with a null body keeps the restart statu...", "a 200 with no flag keeps the restart status an...", "a save refused by validation keeps the draft, ...", "a save refused with 403 is sent once more with...", "a second 403 stops after one resend, keeps the...", "a second press while a save is in flight sends...", "a token read that answers 503 sends no save, k...", "a token read that throws sends no save, keeps ...", "an applied save after a restart-required one w...", "an applied save shows no restart banner, the l...", "an applied save whose reload fails still repor...", "applied saves after a restart-required one kee..." |
| S3B-P8w | store/useSettingsStore.ts | WIDE RERUN (only if S3B-P8 survives): protects readConfig's applyStatus reset on a landed  | SURVIVED | - |
| S3B-P9w | store/useSettingsStore.ts | WIDE RERUN (only if S3B-P9 survives): protects readConfig's applyMessage reset on a landed | SURVIVED | - |
| S3B-P10w | store/useSettingsStore.ts | WIDE RERUN (only if S3B-P10 survives): protects selectPending's search reset: a requested  | SURVIVED | - |
| S3B-P11w | store/useSettingsStore.ts | WIDE RERUN (only if S3B-P11 survives): protects retryConfigRead: it reads again after a fa | KILLED | 6.5-10 |
| S3B-P12w | store/useSettingsStore.ts | WIDE RERUN (only if S3B-P12 survives): protects openSettings's openedAt write (the stamp o | SURVIVED | - |
| S3B-P13w | store/useSettingsStore.ts | WIDE RERUN (only if S3B-P13 survives): protects the loading term of the join in readConfig | SURVIVED | - |
| S3B-P14w | navigation/host.ts | WIDE RERUN (only if S3B-P14 survives): protects the unchanged room exemption of surfacesTo | SURVIVED | - |
| S3B-P1w2 | store/useSettingsStore.ts | SECOND WIDE RERUN (only if S3B-P1w survives): protects the absent-optional rule of optiona | SURVIVED | - |
| S3B-P2w2 | store/useSettingsStore.ts | SECOND WIDE RERUN (only if S3B-P2w survives): protects the absent-optional rule of domain_ | SURVIVED | - |
| S3B-P9w2 | store/useSettingsStore.ts | SECOND WIDE RERUN (only if S3B-P9w survives): protects readConfig's applyMessage reset on  | SURVIVED | - |
| S3B-P10w2 | store/useSettingsStore.ts | SECOND WIDE RERUN (only if S3B-P10w survives): protects selectPending's search reset: a re | SURVIVED | - |

### Part B, proofs (mut-out-1312s3-b-pins.json: each surviving probe against its new or repaired case)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| S3B-P1 | store/useSettingsStore.ts | protects the absent-optional rule of optionalString: a missing config_path or description  | KILLED | 6.2-15 |
| S3B-P2 | store/useSettingsStore.ts | protects the absent-optional rule of domain_order: a snapshot without domain_order is acce | KILLED | 6.2-15 |
| S3B-P4 | store/useSettingsStore.ts | protects the record guard of applyErrorsOf: a 422 whose JSON body is null gives no errors  | KILLED | 6.2-16 |
| S3B-P9 | store/useSettingsStore.ts | protects readConfig's applyMessage reset on a landed read (a recovered read no longer show | KILLED | 6.2-17 |
| S3B-P10 | store/useSettingsStore.ts | protects selectPending's search reset: a requested section after load clears the search (t | KILLED | 6.2-18 |

### Part C, final run (the record)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| C1 | settings/settingsLayout.ts | the Bridge counts beside the slot at 801 and up, not at 800 (>= becomes >) | KILLED | 6.3-2, 6.3-3 |
| C2 | settings/settingsLayout.ts | a closed Bridge still reserves 380 px (the bridgeOpen term removed) | KILLED | 6.3-2 |
| C3 | settings/settingsLayout.ts | the rect starts at the top of the viewport, under the band (top: 0) | KILLED | 6.3-2, 6.5-1 |
| C4 | settings/settingsLayout.ts | 768 is stacked (< becomes <=) | KILLED | 6.3-1 |
| C5 | settings/settingsLayout.ts | 1024 is single (< becomes <=) | KILLED | 6.3-1 |
| C6 | settings/settingsLayout.ts | the stacked sidebar has no 160 px floor (Math.max(160, x) becomes Math.max(0, x)) | KILLED | 6.3-4 |
| C7 | settings/SettingsPanel.tsx | the layout ignores the width the Bridge takes (viewport.w - rect.right becomes viewport.w) | KILLED | 6.5-1 |
| C8 | settings/SettingsPanel.tsx | Close with a draft closes at once unless there are 100 drafts (> 0 becomes > 99) | KILLED | 6.5-5, 6.5-6, 6.5-7, 6.5-8, 6.5-11 |
| C9 | settings/SettingsPanel.tsx | Keep editing does not move focus to Close | KILLED | 6.5-6, 6.5-8 |
| C10 | settings/SettingsPanel.tsx | Discard and close closes without discarding the draft | KILLED | 6.5-7 |
| C11 | settings/SettingsPanel.tsx | Retry does not move focus to the Settings region | KILLED | 6.5-10 |
| C12 | settings/SettingsPanel.tsx | EXPECTED SURVIVOR (class 1): the strip shows on confirming alone; the render-phase line ab | SURVIVED | - |
| C13 | settings/SettingsPanel.tsx | a host close does not end the close request (the open effect is emptied) | KILLED | 6.5-11 |
| C14 | settings/SettingsPanel.tsx | the fallback focus target is the Crew button, not the Settings one | KILLED | 6.5-3 |
| C15 | settings/SettingsConfirmStrip.tsx | the strip does not focus Keep editing when it appears | KILLED | 6.5-5, 6.5-6, 6.5-7, 6.5-8 |
| C16 | settings/SettingsConfirmStrip.tsx | the strip does not claim its Escape (preventDefault removed): the panel hears it as well | KILLED | 6.5-8 |
| C17 | settings/SettingsTopBar.tsx | the YAML view does not focus Close YAML when it opens | KILLED | 6.5-9, 6.5-14, 6.5-17 |
| C18 | settings/SettingsTopBar.tsx | closing the YAML view returns focus to nothing (the opener getter returns null) | KILLED | 6.5-9 |
| C19 | settings/SettingsTopBar.tsx | the YAML view does not claim its Escape (preventDefault removed): the panel hears it as we | KILLED | 6.5-9 |
| C20 | settings/SettingsTopBar.tsx | the top bar does not wrap | KILLED | 6.5-11 |
| C21 | settings/SettingsTopBar.tsx | the top bar Close closes at once (the host close), not through the panel request | KILLED | 6.5-5, 6.5-6, 6.5-7, 6.5-11 |
| C22 | settings/SettingsMain.tsx | the switch shows the opposite of the value | KILLED | 6.4-2, 6.4-9 |
| C23 | settings/SettingsMain.tsx | the enum group does not wrap (flexWrap removed; as built the enum group line is the one ho | KILLED | 6.4-3 |
| C24 | settings/SettingsMain.tsx | single is wide for the rows (oneColumn only when stacked) | KILLED | 6.4-5 |
| C25 | settings/SettingsMain.tsx | the text Input has no 320 px maximum (as built the text Input style line) | KILLED | 6.4-5 |
| C26 | settings/SettingsMain.tsx | the text field is a hand-rolled <input> (as built the text Input opening line) | KILLED | "BridgePanel.tsx and BridgeLauncher.tsx hold no...", "the Settings files are scanned and clean, and ...", "the seven Bridge files scan clean with exactly..." |
| C27 | settings/SettingsSidebar.tsx | no section row says it is the current one (aria-current removed) | KILLED | 6.4-6 |
| C28 | settings/SettingsSidebar.tsx | the stacked sidebar keeps its 280 px width | KILLED | 6.4-5 |
| C29 | settings/SettingsSidebar.tsx | the stacked sidebar has no maximum height | KILLED | 6.4-5 |
| C30 | settings/SettingsTopBar.tsx | DISCARD does not move focus before it disables itself | KILLED | 6.5-11, 6.5-12 |
| C31 | settings/SettingsTopBar.tsx | a saved APPLY does not move focus to the region (the call becomes void 0) | KILLED | 6.5-11, 6.5-12, 6.5-13 |
| C32 | settings/SettingsTopBar.tsx | APPLY moves focus even when the save left the draft (the draft-count term removed) | KILLED | 6.5-13 |
| C33 | settings/SettingsTopBar.tsx | APPLY takes focus back from a control the user moved to (the dropped term removed) | KILLED | 6.5-13 |
| C34 | settings/SettingsSidebar.tsx | the domain lookup is a plain object: the constructor and __proto__ domains collide with Ob | KILLED | 6.4-6 |
| C35 | settings/SettingsTopBar.tsx | fallen focus (document.body) is not a dropped focus | KILLED | 6.5-13 |
| C36 | settings/SettingsPanel.tsx | the render-phase line that clears a close request when the draft empties is deleted | KILLED | 6.5-11 |
| C37 | settings/SettingsPanel.tsx | the line drops its confirming guard: each render sets state again until React throws Too m | KILLED | 6.5-1, 6.5-2, 6.5-4, 6.5-6, 6.5-7, 6.5-8, 6.5-9, 6.5-10, 6.5-12, 6.5-13, 6.5-14, 6.5-15, 6.5-17, 6.5-18 |
| S3C-P1 | settings/settingsLayout.ts | protects SETTINGS_BRIDGE_WIDTH: the Bridge takes 380 px beside the slot (380 becomes 381) | KILLED | 6.3-2, 6.5-1 |
| S3C-P2 | settings/settingsLayout.ts | protects SETTINGS_STACK_BELOW: 767 is the last stacked width (768 becomes 767, so 767 is s | KILLED | 6.3-1 |
| S3C-P3 | settings/settingsLayout.ts | protects SETTINGS_WIDE_MIN: 1023 is the last single width (1024 becomes 1023, so 1023 is w | KILLED | 6.3-1 |
| S3C-P4 | settings/SettingsPanel.tsx | protects the useOverlayLifecycle onClose option: Escape asks through requestClose (onClose | KILLED | 6.5-8 |
| S3C-P5 | settings/SettingsPanel.tsx | protects the call-time draft read of requestClose: the callback is memoised on closeSettin | KILLED | 6.5-5, 6.5-6, 6.5-7, 6.5-8, 6.5-11 |
| S3C-P6 | settings/SettingsPanel.tsx | protects the order of keepEditing: focus moves to Close before the strip unmounts (the two | SURVIVED | - |
| S3C-P7 | settings/SettingsPanel.tsx | protects the order of retry: focus moves to the region before the read starts (the two sta | SURVIVED | - |
| S3C-P8 | settings/SettingsPanel.tsx | protects the singular of discardMessage: Discard 1 unsaved change (the plural always) | KILLED | 6.5-5 |
| S3C-P9 | settings/SettingsPanel.tsx | protects data-hxi-focus on the Settings region (the amber focus ring selector; the attribu | KILLED | 6.5-15 |
| S3C-P10 | settings/SettingsPanel.tsx | protects the region direction: the stacked layout is a column (flexDirection is row at eve | KILLED | 6.5-15, 6.5-18 |
| S3C-P11 | settings/SettingsPanel.tsx | protects the Number.isFinite guard of the viewport width read (a non-finite window.innerWi | KILLED | 6.5-18 |
| S3C-P12 | settings/SettingsPanel.tsx | protects the viewport height the panel hands the sidebar (viewportHeight={viewport.h} beco | KILLED | 6.5-15 |
| S3C-P13 | settings/SettingsConfirmStrip.tsx | protects the Escape-only test of the confirm strip handler (any key then cancels the strip | KILLED | 6.5-5, 6.5-7 |
| S3C-P14 | settings/SettingsTopBar.tsx | protects the top bar rowGap of 6 between wrapped lines (rowGap removed) | KILLED | 6.5-16 |
| S3C-P15 | settings/SettingsTopBar.tsx | protects whiteSpace nowrap on VIEW YAML, DISCARD and APPLY (three sites, one run; the site | KILLED | 6.5-16 |
| S3C-P16 | settings/SettingsTopBar.tsx | protects the await of apply: focus is read after the save settles (await applyDraft() beco | KILLED | 6.5-11, 6.5-12, 6.5-13 |
| S3C-P17 | settings/SettingsTopBar.tsx | protects the applyRef term of dropped: a disabled APPLY that jsdom (and a browser, for a m | KILLED | 6.5-11, 6.5-12 |
| S3C-P18 | settings/SettingsTopBar.tsx | protects the body exclusion of the YAML opener capture: an opener that is the page itself  | SURVIVED | - |
| S3C-P19 | settings/SettingsTopBar.tsx | protects the Escape-only test of onYamlKeyDown (any key then closes the YAML view, includi | KILLED | 6.5-17 |
| S3C-P20 | settings/SettingsMain.tsx | protects the disabled look of a text or number field: opacity 0.4 and cursor not-allowed ( | KILLED | 6.4-9 |
| S3C-P21 | settings/SettingsMain.tsx | protects the disabled guard of the switch handler: a natively disabled switch never reache | SURVIVED | - |
| S3C-P22 | settings/SettingsMain.tsx | protects aria-disabled on the switch (Perception gating; the attribute removed from the bo | KILLED | 6.4-2 |
| S3C-P23 | settings/SettingsMain.tsx | protects aria-disabled on the enum buttons and on the number and text Inputs (three sites, | KILLED | 6.4-9 |
| S3C-P24 | settings/SettingsMain.tsx | protects the one wrapper of the custom sections: the Connectors section is a sibling of th | KILLED | 6.4-10 |
| S3C-P15a | settings/SettingsTopBar.tsx | SINGLE SITE a of S3C-P15 (run only if S3C-P15 is killed): protects whiteSpace nowrap on VI | KILLED | 6.5-16 |
| S3C-P15b | settings/SettingsTopBar.tsx | SINGLE SITE b of S3C-P15 (run only if S3C-P15 is killed): protects whiteSpace nowrap on VI | KILLED | 6.5-16 |
| S3C-P15c | settings/SettingsTopBar.tsx | SINGLE SITE c of S3C-P15 (run only if S3C-P15 is killed): protects whiteSpace nowrap on VI | KILLED | 6.5-16 |
| S3C-P23a | settings/SettingsMain.tsx | SINGLE SITE a of S3C-P23 (run only if S3C-P23 is killed): protects aria-disabled on the en | KILLED | 6.4-9 |
| S3C-P23b | settings/SettingsMain.tsx | SINGLE SITE b of S3C-P23 (run only if S3C-P23 is killed): protects aria-disabled on the en | KILLED | 6.4-9 |
| S3C-P23c | settings/SettingsMain.tsx | SINGLE SITE c of S3C-P23 (run only if S3C-P23 is killed): protects aria-disabled on the en | KILLED | 6.4-9 |
| S3C-P1w | settings/settingsLayout.ts | WIDE RERUN (only if S3C-P1 survives): protects SETTINGS_BRIDGE_WIDTH: the Bridge takes 380 | SURVIVED | - |
| S3C-P2w | settings/settingsLayout.ts | WIDE RERUN (only if S3C-P2 survives): protects SETTINGS_STACK_BELOW: 767 is the last stack | SURVIVED | - |
| S3C-P3w | settings/settingsLayout.ts | WIDE RERUN (only if S3C-P3 survives): protects SETTINGS_WIDE_MIN: 1023 is the last single  | SURVIVED | - |
| S3C-P4w | settings/SettingsPanel.tsx | WIDE RERUN (only if S3C-P4 survives): protects the useOverlayLifecycle onClose option: Esc | SURVIVED | - |
| S3C-P5w | settings/SettingsPanel.tsx | WIDE RERUN (only if S3C-P5 survives): protects the call-time draft read of requestClose: t | SURVIVED | - |
| S3C-P6w | settings/SettingsPanel.tsx | WIDE RERUN (only if S3C-P6 survives): protects the order of keepEditing: focus moves to Cl | SURVIVED | - |
| S3C-P7w | settings/SettingsPanel.tsx | WIDE RERUN (only if S3C-P7 survives): protects the order of retry: focus moves to the regi | SURVIVED | - |
| S3C-P8w | settings/SettingsPanel.tsx | WIDE RERUN (only if S3C-P8 survives): protects the singular of discardMessage: Discard 1 u | SURVIVED | - |
| S3C-P9w | settings/SettingsPanel.tsx | WIDE RERUN (only if S3C-P9 survives): protects data-hxi-focus on the Settings region (the  | SURVIVED | - |
| S3C-P10w | settings/SettingsPanel.tsx | WIDE RERUN (only if S3C-P10 survives): protects the region direction: the stacked layout i | SURVIVED | - |
| S3C-P11w | settings/SettingsPanel.tsx | WIDE RERUN (only if S3C-P11 survives): protects the Number.isFinite guard of the viewport  | SURVIVED | - |
| S3C-P12w | settings/SettingsPanel.tsx | WIDE RERUN (only if S3C-P12 survives): protects the viewport height the panel hands the si | SURVIVED | - |
| S3C-P13w | settings/SettingsConfirmStrip.tsx | WIDE RERUN (only if S3C-P13 survives): protects the Escape-only test of the confirm strip  | SURVIVED | - |
| S3C-P14w | settings/SettingsTopBar.tsx | WIDE RERUN (only if S3C-P14 survives): protects the top bar rowGap of 6 between wrapped li | SURVIVED | - |
| S3C-P15w | settings/SettingsTopBar.tsx | WIDE RERUN (only if S3C-P15 survives): protects whiteSpace nowrap on VIEW YAML, DISCARD an | SURVIVED | - |
| S3C-P16w | settings/SettingsTopBar.tsx | WIDE RERUN (only if S3C-P16 survives): protects the await of apply: focus is read after th | SURVIVED | - |
| S3C-P17w | settings/SettingsTopBar.tsx | WIDE RERUN (only if S3C-P17 survives): protects the applyRef term of dropped: a disabled A | SURVIVED | - |
| S3C-P18w | settings/SettingsTopBar.tsx | WIDE RERUN (only if S3C-P18 survives): protects the body exclusion of the YAML opener capt | SURVIVED | - |
| S3C-P19w | settings/SettingsTopBar.tsx | WIDE RERUN (only if S3C-P19 survives): protects the Escape-only test of onYamlKeyDown (any | SURVIVED | - |
| S3C-P20w | settings/SettingsMain.tsx | WIDE RERUN (only if S3C-P20 survives): protects the disabled look of a text or number fiel | SURVIVED | - |
| S3C-P21w | settings/SettingsMain.tsx | WIDE RERUN (only if S3C-P21 survives): protects the disabled guard of the switch handler:  | SURVIVED | - |
| S3C-P22w | settings/SettingsMain.tsx | WIDE RERUN (only if S3C-P22 survives): protects aria-disabled on the switch (Perception ga | KILLED | "master ON -> all children enabled", "draft master toggle flip -> children re-enable...", "master OFF -> camera.enabled child receives ar...", "master OFF -> master toggle itself stays enabl..." |
| S3C-P23w | settings/SettingsMain.tsx | WIDE RERUN (only if S3C-P23 survives): protects aria-disabled on the enum buttons and on t | SURVIVED | - |
| S3C-P24w | settings/SettingsMain.tsx | WIDE RERUN (only if S3C-P24 survives): protects the one wrapper of the custom sections: th | SURVIVED | - |
| S3C-P1w2 | settings/settingsLayout.ts | SECOND WIDE RERUN (only if S3C-P1 survives): protects SETTINGS_BRIDGE_WIDTH: the Bridge ta | SURVIVED | - |
| S3C-P2w2 | settings/settingsLayout.ts | SECOND WIDE RERUN (only if S3C-P2 survives): protects SETTINGS_STACK_BELOW: 767 is the las | SURVIVED | - |
| S3C-P3w2 | settings/settingsLayout.ts | SECOND WIDE RERUN (only if S3C-P3 survives): protects SETTINGS_WIDE_MIN: 1023 is the last  | SURVIVED | - |
| S3C-P4w2 | settings/SettingsPanel.tsx | SECOND WIDE RERUN (only if S3C-P4 survives): protects the useOverlayLifecycle onClose opti | SURVIVED | - |
| S3C-P5w2 | settings/SettingsPanel.tsx | SECOND WIDE RERUN (only if S3C-P5 survives): protects the call-time draft read of requestC | SURVIVED | - |
| S3C-P6w2 | settings/SettingsPanel.tsx | SECOND WIDE RERUN (only if S3C-P6 survives): protects the order of keepEditing: focus move | SURVIVED | - |
| S3C-P7w2 | settings/SettingsPanel.tsx | SECOND WIDE RERUN (only if S3C-P7 survives): protects the order of retry: focus moves to t | SURVIVED | - |
| S3C-P8w2 | settings/SettingsPanel.tsx | SECOND WIDE RERUN (only if S3C-P8 survives): protects the singular of discardMessage: Disc | SURVIVED | - |
| S3C-P9w2 | settings/SettingsPanel.tsx | SECOND WIDE RERUN (only if S3C-P9 survives): protects data-hxi-focus on the Settings regio | SURVIVED | - |
| S3C-P10w2 | settings/SettingsPanel.tsx | SECOND WIDE RERUN (only if S3C-P10 survives): protects the region direction: the stacked l | SURVIVED | - |
| S3C-P11w2 | settings/SettingsPanel.tsx | SECOND WIDE RERUN (only if S3C-P11 survives): protects the Number.isFinite guard of the vi | SURVIVED | - |
| S3C-P12w2 | settings/SettingsPanel.tsx | SECOND WIDE RERUN (only if S3C-P12 survives): protects the viewport height the panel hands | SURVIVED | - |
| S3C-P13w2 | settings/SettingsConfirmStrip.tsx | SECOND WIDE RERUN (only if S3C-P13 survives): protects the Escape-only test of the confirm | KILLED | 6.6-5 |
| S3C-P14w2 | settings/SettingsTopBar.tsx | SECOND WIDE RERUN (only if S3C-P14 survives): protects the top bar rowGap of 6 between wra | SURVIVED | - |
| S3C-P15w2 | settings/SettingsTopBar.tsx | SECOND WIDE RERUN (only if S3C-P15 survives): protects whiteSpace nowrap on VIEW YAML, DIS | SURVIVED | - |
| S3C-P16w2 | settings/SettingsTopBar.tsx | SECOND WIDE RERUN (only if S3C-P16 survives): protects the await of apply: focus is read a | SURVIVED | - |
| S3C-P17w2 | settings/SettingsTopBar.tsx | SECOND WIDE RERUN (only if S3C-P17 survives): protects the applyRef term of dropped: a dis | SURVIVED | - |
| S3C-P18w2 | settings/SettingsTopBar.tsx | SECOND WIDE RERUN (only if S3C-P18 survives): protects the body exclusion of the YAML open | SURVIVED | - |
| S3C-P19w2 | settings/SettingsTopBar.tsx | SECOND WIDE RERUN (only if S3C-P19 survives): protects the Escape-only test of onYamlKeyDo | SURVIVED | - |
| S3C-P20w2 | settings/SettingsMain.tsx | SECOND WIDE RERUN (only if S3C-P20 survives): protects the disabled look of a text or numb | SURVIVED | - |
| S3C-P21w2 | settings/SettingsMain.tsx | SECOND WIDE RERUN (only if S3C-P21 survives): protects the disabled guard of the switch ha | SURVIVED | - |
| S3C-P22w2 | settings/SettingsMain.tsx | SECOND WIDE RERUN (only if S3C-P22 survives): protects aria-disabled on the switch (Percep | SURVIVED | - |
| S3C-P23w2 | settings/SettingsMain.tsx | SECOND WIDE RERUN (only if S3C-P23 survives): protects aria-disabled on the enum buttons a | SURVIVED | - |
| S3C-P24w2 | settings/SettingsMain.tsx | SECOND WIDE RERUN (only if S3C-P24 survives): protects the one wrapper of the custom secti | SURVIVED | - |

### Part C, proofs (mut-out-1312s3-c-pins.json: each surviving probe against its new or repaired case)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| S3C-P9 | settings/SettingsPanel.tsx | protects data-hxi-focus on the Settings region (the amber focus ring selector; the attribu | KILLED | 6.5-15 |
| S3C-P10 | settings/SettingsPanel.tsx | protects the region direction: the stacked layout is a column (flexDirection is row at eve | KILLED | 6.5-15 |
| S3C-P12 | settings/SettingsPanel.tsx | protects the viewport height the panel hands the sidebar (viewportHeight={viewport.h} beco | KILLED | 6.5-15 |
| S3C-P14 | settings/SettingsTopBar.tsx | protects the top bar rowGap of 6 between wrapped lines (rowGap removed) | KILLED | 6.5-16 |
| S3C-P15 | settings/SettingsTopBar.tsx | protects whiteSpace nowrap on VIEW YAML, DISCARD and APPLY (three sites, one run; the site | KILLED | 6.5-16 |
| S3C-P19 | settings/SettingsTopBar.tsx | protects the Escape-only test of onYamlKeyDown (any key then closes the YAML view, includi | KILLED | 6.5-17 |
| S3C-P20 | settings/SettingsMain.tsx | protects the disabled look of a text or number field: opacity 0.4 and cursor not-allowed ( | KILLED | 6.4-9 |
| S3C-P23 | settings/SettingsMain.tsx | protects aria-disabled on the enum buttons and on the number and text Inputs (three sites, | KILLED | 6.4-9 |
| S3C-P24 | settings/SettingsMain.tsx | protects the one wrapper of the custom sections: the Connectors section is a sibling of th | KILLED | 6.4-10 |
| S3C-P15a | settings/SettingsTopBar.tsx | SINGLE SITE a of S3C-P15 (run only if S3C-P15 is killed): protects whiteSpace nowrap on VI | KILLED | 6.5-16 |
| S3C-P15b | settings/SettingsTopBar.tsx | SINGLE SITE b of S3C-P15 (run only if S3C-P15 is killed): protects whiteSpace nowrap on VI | KILLED | 6.5-16 |
| S3C-P15c | settings/SettingsTopBar.tsx | SINGLE SITE c of S3C-P15 (run only if S3C-P15 is killed): protects whiteSpace nowrap on VI | KILLED | 6.5-16 |
| S3C-P23a | settings/SettingsMain.tsx | SINGLE SITE a of S3C-P23 (run only if S3C-P23 is killed): protects aria-disabled on the en | KILLED | 6.4-9 |
| S3C-P23b | settings/SettingsMain.tsx | SINGLE SITE b of S3C-P23 (run only if S3C-P23 is killed): protects aria-disabled on the en | KILLED | 6.4-9 |
| S3C-P23c | settings/SettingsMain.tsx | SINGLE SITE c of S3C-P23 (run only if S3C-P23 is killed): protects aria-disabled on the en | KILLED | 6.4-9 |

### Part C, proofs (mut-out-1312s3-c-pinsrepair1.json: each surviving probe against its new or repaired case)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| S3C-P11 | settings/SettingsPanel.tsx | protects the Number.isFinite guard of the viewport width read (a non-finite window.innerWi | KILLED | 6.5-18 |
| S3C-P20 | settings/SettingsMain.tsx | protects the disabled look of a text or number field: opacity 0.4 and cursor not-allowed ( | KILLED | 6.4-9 |
| S3C-P23 | settings/SettingsMain.tsx | protects aria-disabled on the enum buttons and on the number and text Inputs (three sites, | KILLED | 6.4-9 |
| S3C-P23a | settings/SettingsMain.tsx | SINGLE SITE a of S3C-P23 (run only if S3C-P23 is killed): protects aria-disabled on the en | KILLED | 6.4-9 |
| S3C-P23b | settings/SettingsMain.tsx | SINGLE SITE b of S3C-P23 (run only if S3C-P23 is killed): protects aria-disabled on the en | KILLED | 6.4-9 |
| S3C-P23c | settings/SettingsMain.tsx | SINGLE SITE c of S3C-P23 (run only if S3C-P23 is killed): protects aria-disabled on the en | KILLED | 6.4-9 |

### Browser rows (mut-out-1312s3-browser.json)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| E1 | settings/settingsLayout.ts | the panel's top is 0, not 40: it covers the band (Vitest row C3) | KILLED | E1[w390], E1[w768], E1[w1440] |
| E2 | settings/SettingsMain.tsx | the one-column rule applies only when stacked: a beside layout at 768 px keeps its columns | KILLED | E1[w768] |
| E3 | settings/SettingsSidebar.tsx | the stacked section list keeps its 280 px width instead of the panel's (Vitest row C28) | KILLED | E1[w390] |
| E4 | settings/SettingsPanel.tsx | Keep editing does not move focus to Close (Vitest row C9) | KILLED | E2[w390], E2[w768], E2[w1440] |
| E5 | settings/SettingsPanel.tsx | Retry does not move focus to the region (Vitest row C11) | KILLED | E3[w390], E3[w768], E3[w1440] |
| E6 | profile/WorkspaceFolder.tsx | the Work tab's link does not open Settings (Vitest row D9) | KILLED | E4[w390], E4[w768], E4[w1440] |
| E7 | settings/SettingsTopBar.tsx | DISCARD does not move focus off the disabled button (Vitest row C30) | KILLED | E2[w390], E2[w768], E2[w1440] |

### Browser rows (mut-out-1312s3-browser-final.json)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| E1 | settings/settingsLayout.ts | the panel's top is 0, not 40: it covers the band (Vitest row C3) | KILLED | E1[w390], E1[w768], E1[w1440] |
| E2 | settings/SettingsMain.tsx | the one-column rule applies only when stacked: a beside layout at 768 px keeps its columns | KILLED | E1[w768] |
| E3 | settings/SettingsSidebar.tsx | the stacked section list keeps its 280 px width instead of the panel's (Vitest row C28) | KILLED | E1[w390] |
| E4 | settings/SettingsPanel.tsx | Keep editing does not move focus to Close (Vitest row C9) | KILLED | E2[w390], E2[w768], E2[w1440] |
| E5 | settings/SettingsPanel.tsx | Retry does not move focus to the region (Vitest row C11) | KILLED | E3[w390], E3[w768], E3[w1440] |
| E6 | profile/WorkspaceFolder.tsx | the Work tab's link does not open Settings (Vitest row D9) | KILLED | E4[w390], E4[w768], E4[w1440] |
| E7 | settings/SettingsTopBar.tsx | DISCARD does not move focus off the disabled button (Vitest row C30) | KILLED | E2[w390], E2[w768], E2[w1440] |
   **Each survivor, with its class and its reason** (the final records; the reasons are read from the code at HEAD, with the lines found again for this record; the pins review confirmed or corrected them):
   - **B32 and C12, the two expected survivors (class 1).** **B32** (the `finally` that clears `configReadInFlight`, `useSettingsStore.ts:208`): a stale promise is never joined, because the join (`:170`) requires `loading`, and every current-read settlement sets `loading` false (the corrected wording of item 2: a superseded read returns at `:184` before it writes, and its replacement may still be loading). **C12** (`showConfirm = confirming`, `SettingsPanel.tsx:66`): an expected survivor only since E-M3b-1: with the render-phase line at `:50` in place, a render with `confirming && draftCount === 0` is discarded before it commits, so the conjunct can no longer change behaviour in any environment (item 2). They are the only rows of section 14's table, numbered A1 to E7, that survived the final runs.
   - **S3A-P12** (class 1; `presentationState.ts:111`, the `store !== null` guard of `resetPresentation` replaced by `true`): with a null store the loop's `store.getItem(key)` (`:116`) throws a TypeError inside the `try` that follows (`:115-121`) and the `catch` swallows it, so nothing is counted and the listeners are still told (`:125-131`). Its wide rerun (S3A-P12w) also survives.
   - **S3B-P8** (class 1; `readConfig`'s landing reset of `applyStatus: 'idle'`, `useSettingsStore.ts:198`): `git grep -n "readConfig(" HEAD -- ui/src ui/e2e` finds its definition (`:169`) and two calls, `:253` in `loadSnapshot` and `:263` in `openSettings`; `loadSnapshot` returns before `:253` when `loaded` is true (`:252`) and `openSettings` returns before `:263` when it is (`:259-262`); `loaded: false` appears only as the initial value (`:223`); and `applyDraft` returns before any status change when there is no snapshot (`:280`), so `applyStatus` is still its initial `'idle'` (`:232`) whenever a read lands. Its wide rerun also survives.
   - **S3B-P12** (class 1; the stamp `openedAt: Date.now()` in `openSettings`, `useSettingsStore.ts:258`): `openedAt` has no reader. `git grep -n "openedAt" HEAD -- ui/src ui/e2e` finds the type (`useSettingsStore.ts:58`), the initial value (`:235`), the write (`:258`) and `openedAt: 0` in the state seeds of five test files (`PerceptionParentChild.test.tsx`, `ProactiveSection.test.tsx`, `SettingsLabels.ad1202.test.tsx`, `SettingsPanel.test.tsx` and `PerceptionLivePanel.modeSection.test.tsx`), and no expression that reads it. Its wide rerun also survives.
   - **S3C-P6 and S3C-P7** (class 1; `SettingsPanel.tsx:67` and `:69`): each swaps two statements of one React event handler (`keepEditing`: `closeButtonRef.current?.focus()` and `setConfirming(false)`; `retry`: `regionRef.current?.focus()` and `void retryConfigRead()`), and the re-render that those statements start, which unmounts the strip or shows the read's status, runs only after the handler returns, so focus lands on the still-mounted target in either order.
   - **S3C-P18** (class 1; `SettingsTopBar.tsx:225`, the `active !== document.body` term of the YAML opener's capture): an opener that is the page itself would be recorded, and `useFocusReturnOnClose` would then call `body.focus()` on close (`overlay.ts:159-162`), which does nothing; without the term the opener is null and no call is made.
   - **S3C-P21** (class 1; `SettingsMain.tsx:100`, the `if (!disabled)` guard of the switch's handler): the switch is a `Toggle`, which renders a `Button` and forwards `disabled` (`Toggle.tsx`; `SettingsMain.tsx:101`), and a natively disabled button receives no click, so the handler is never reached with `disabled` true.
   - **S3A-P14** (class 1 before the pin; `AgentProfilePanel.tsx:146`, the room's effect dependency `[]`): first read as equivalent (re-subscribing after every render is not observable), then killed by the room case written for S3A-P13, whose subscribe count shows it (item 5): it is a pin, not an equivalent.
   - **S3C-P11** (a class decision of the orchestrator, overturned). The `Number.isFinite(window.innerWidth)` guard of `readViewport` (`SettingsPanel.tsx:22`) is the house idiom of `KnowledgeBrowserPanel.tsx:68`, `AgentProfilePanel.tsx:61` and `ShipNav.tsx:35`, and the first classification was "class 1: the guard defends a state no supported engine reports, no test in `ui/src` sets a non-finite width, so a test of it would only restate the implementation". The second clause was false (item 5), the pins review disproved it, and P11 is pinned by 6.5-18: it is a pin (class 2), not an equivalent.
   - **S3A-P2 and S3B-P7 (class 3, "Not pins": killed only by a wider selection of existing tests).** **S3A-P2** (Range's `data-hxi-focus` marker; its siblings A4 and S3A-P1 are killed by 6.1-1 and 6.1-5) survives its narrow command and is killed in its wide rerun (S3A-P2w) by the existing case "every control in the fully expanded Bridge is a shared primitive or a named native field" (`BridgeEnvironmentFeed.ad1202.test.tsx:478`). **S3B-P7** (`readConfig`'s `csrfFetchedAt` stamp) survives its narrow command and is killed in its wide rerun (S3B-P7w) by 14 existing cases of the BF-999 and BF-1000 files (the table names them; they sit at `useSettingsStore.bf999.test.tsx:209,221,241,278` and `useSettingsStore.bf1000.test.tsx:176,204` among others). Neither is a pin: the files that kill them are in the commands of the focused checks.
   - **Not probed, as the Builders reported it** (the notes, part C): the resize listener of `SettingsPanel.tsx`, the options of its `useOverlayLifecycle` call, the region's `tabIndex` and `aria-label`, and the five changed lines of `PerceptionLivePanel.tsx` (no row names them); the part C Builder listed 14 lines in all, and the notes name these only. The repair Builder of part C also reports that no probe removes only the enum buttons' own `opacity` and `cursor` (`SettingsMain.tsx:141,143`), whose style 6.4-9's loop now asserts. None is filed (item 8).

   **The files the rows edit, and the rows to rerun if one differs** (blob and SHA-256 are prefixes of 12 and 16 hex digits, the SHA-256 of the blob bytes; paths are under `ui/src/components/`, except `layout/presentationState.ts`, `navigation/host.ts`, `store/useSettingsStore.ts` and `store/useStore.ts`, which are under `ui/src/`; at HEAD each blob is the file the campaign's final run mutated, and the column "Same blob at the campaign base" is `yes` for all of them):

| File | Blob | SHA-256 | Same blob at the campaign base | Vitest rows | Browser rows |
|---|---|---|---|---|---|
| `bridge/BridgeEnvironment.tsx` | `6263409231aa` | `4820bf23e5175288` | yes | A8, S3A-P6, S3A-P6w | - |
| `knowledge/FilterRail.tsx` | `badce91ac486` | `57ef984e77c40c1c` | yes | A9 | - |
| `knowledge/KnowledgeSearchBox.tsx` | `dd6d1db54f47` | `a59676e7568fd00b` | yes | S3A-P7, S3A-P7w | - |
| `profile/AgentProfilePanel.tsx` | `68da24c33e26` | `d8128c79a823b69a` | yes | D6, S3A-P13, S3A-P14, S3A-P13w, S3A-P14w | - |
| `profile/WorkspaceFolder.tsx` | `2d9aa8c60c12` | `048479e32c5cd43f` | yes | D9, D10, S3A-P16, S3A-P16w | E6 |
| `settings/SettingsConfirmStrip.tsx` | `584e00c799a0` | `40a9d62cdfc590e8` | yes | C15, C16, S3C-P13, S3C-P13w, S3C-P13w2 | - |
| `settings/SettingsMain.tsx` | `9bea63a992ad` | `d6e90336a5a75859` | yes | C22, C23, C24, C25, C26, S3C-P20, S3C-P21, S3C-P22, S3C-P23, S3C-P24, S3C-P20w, S3C-P21w, S3C-P22w, S3C-P23a, S3C-P23b, S3C-P23c, S3C-P23w, S3C-P24w, S3C-P20w2, S3C-P21w2, S3C-P22w2, S3C-P23w2, S3C-P24w2 | E2 |
| `settings/SettingsPanel.tsx` | `a076dbf7a275` | `5a30ddb3fb11fc80` | yes | C7, C8, C9, C10, C11, C12, C13, C14, C36, C37, S3C-P4, S3C-P5, S3C-P6, S3C-P7, S3C-P8, S3C-P9, S3C-P10, S3C-P11, S3C-P12, S3C-P4w, S3C-P5w, S3C-P6w, S3C-P7w, S3C-P8w, S3C-P9w, S3C-P10w, S3C-P11w, S3C-P12w, S3C-P4w2, S3C-P5w2, S3C-P6w2, S3C-P7w2, S3C-P8w2, S3C-P9w2, S3C-P10w2, S3C-P11w2, S3C-P12w2 | E4, E5 |
| `settings/SettingsSidebar.tsx` | `1898a9448de0` | `19fe77c7d23a7817` | yes | D7, D8, C27, C28, C29, C34, S3A-P15, S3A-P15w | E3 |
| `settings/SettingsTopBar.tsx` | `2fea60a7b8f6` | `a7495c176373562e` | yes | C17, C18, C19, C20, C21, C30, C31, C32, C33, C35, S3C-P14, S3C-P15, S3C-P16, S3C-P17, S3C-P18, S3C-P19, S3C-P14w, S3C-P15a, S3C-P15b, S3C-P15c, S3C-P15w, S3C-P16w, S3C-P17w, S3C-P18w, S3C-P19w, S3C-P14w2, S3C-P15w2, S3C-P16w2, S3C-P17w2, S3C-P18w2, S3C-P19w2 | E7 |
| `settings/settingsLayout.ts` | `4ad99aa6695c` | `935945e12bb3e35c` | yes | C1, C2, C3, C4, C5, C6, S3C-P1, S3C-P2, S3C-P3, S3C-P1w, S3C-P2w, S3C-P3w, S3C-P1w2, S3C-P2w2, S3C-P3w2 | E1 |
| `ui/Input.tsx` | `ccff9b30cc2c` | `c95885576f29efe0` | yes | A1, A2, A3, A4, A10, S3A-P4, S3A-P5, S3A-P4w, S3A-P5w | - |
| `ui/Range.tsx` | `4d6c026edae3` | `ed9360c777cd140f` | yes | A6, A7, A12, S3A-P2, S3A-P3, S3A-P4, S3A-P5, S3A-P2w, S3A-P3w, S3A-P4w, S3A-P5w | - |
| `ui/Select.tsx` | `a2ccecc25451` | `39090b25003ddc25` | yes | A5, A11, S3A-P1, S3A-P4, S3A-P5, S3A-P1w, S3A-P4w, S3A-P5w | - |
| `layout/presentationState.ts` | `6ba52d33aa4c` | `77db37ae2aed4976` | yes | D1, D2, D3, D4, S3A-P8, S3A-P9, S3A-P10, S3A-P11, S3A-P12, S3A-P8w, S3A-P9w, S3A-P10w, S3A-P11w, S3A-P12w | - |
| `navigation/host.ts` | `af92da4f7435` | `ac0d0aec928678dd` | yes | B14, S3B-P14, S3B-P14w | - |
| `store/useSettingsStore.ts` | `d40339ca9bfa` | `c613af49f4725cb6` | yes | B1, B2, B3, B4, B5, B6, B7, B8, B9, B10, B11, B12, B13, B15, B16, B17, B18, B19, B20, B21, B22, B23, B24, B25, B26, B27, B28, B29, B30, B31, B32, B33, B34, B35, S3B-P1, S3B-P2, S3B-P3, S3B-P4, S3B-P5, S3B-P6, S3B-P7, S3B-P8, S3B-P9, S3B-P10, S3B-P11, S3B-P12, S3B-P13, S3B-P1w, S3B-P2w, S3B-P3w, S3B-P4w, S3B-P5w, S3B-P6w, S3B-P7w, S3B-P8w, S3B-P9w, S3B-P10w, S3B-P11w, S3B-P12w, S3B-P13w, S3B-P1w2, S3B-P2w2, S3B-P9w2, S3B-P10w2 | - |
| `store/useStore.ts` | `980c3038128d` | `b4c0e96f9e6d857c` | yes | D5 | - |
7. **The run series.** **The capped runs** (the facts file's section F; the time column is the host's local clock, UTC-7; each row is a capped-run log). In order: the focused checks of each frozen candidate (`orch-m1-*`, `orch-m2-*`, `orch-m2r2-*`, `m3a-r1-*`, `m3a-r2-*`, `m3b-final-*`, `m3b-r1-*`, `m4a-final-*`, `m4a-r1-*`), whose counts item 3 gives; then the Playwright series (the `s3-*` rows are the M4b-run Builder's, `orch-s3-m4b-whole` and `orch-s3-m4b-r2-whole` the orchestrator's); then the pins' checks (`pins-r1-*`, `pins-r2-*` and `pins-r3-size`: 170, 171 and 8 tests in the files they name). The table has no summary line for its `tsc -b` rows (each exit 0 is in a commit body: item 3 and section 27) or for `orch-m4b-list` and `fin-build-s3`; the notes record no result for those two, so none is stated here.

| Label | Started | Summary |
|---|---|---|
| orch-m1-vitest | 2026-12-13 05:40:15 | Tests  166 passed (166); Test Files  9 passed (9) |
| orch-m1-tsc | 2026-12-13 05:40:34 | (no summary line) |
| orch-m2-store | 2026-12-13 06:11:27 | Tests  568 passed (568); Test Files  23 passed (23) |
| orch-m2-nav | 2026-12-13 06:11:44 | Tests  77 passed (77); Test Files  7 passed (7) |
| orch-m2-comp | 2026-12-13 06:11:53 | Tests  164 passed (164); Test Files  8 passed (8) |
| orch-m2-tsc | 2026-12-13 06:12:06 | (no summary line) |
| orch-m2r2-store | 2026-12-13 06:36:49 | Tests  568 passed (568); Test Files  23 passed (23) |
| orch-m2r2-nav | 2026-12-13 06:37:18 | Tests  77 passed (77); Test Files  7 passed (7) |
| orch-m2r2-comp | 2026-12-13 06:37:33 | Tests  164 passed (164); Test Files  8 passed (8) |
| orch-m2r2-tsc | 2026-12-13 06:37:55 | (no summary line) |
| m3a-r1-tsc | 2026-12-13 07:17:04 | (no summary line) |
| m3a-r1-vitest | 2026-12-13 07:17:22 | Tests  105 passed (105); Test Files  14 passed (14) |
| m3a-r2-tsc | 2026-12-13 07:37:52 | (no summary line) |
| m3a-r2-vitest | 2026-12-13 07:38:11 | Tests  105 passed (105); Test Files  14 passed (14) |
| m3b-final-a-tsc | 2026-12-13 08:07:01 | (no summary line) |
| m3b-final-b-new | 2026-12-13 08:07:25 | Tests  65 passed (65); Test Files  2 passed (2) |
| m3b-final-c1-settings-dir | 2026-12-13 08:07:42 | Tests  57 passed (57); Test Files  10 passed (10) |
| m3b-final-c2-consumers | 2026-12-13 08:07:59 | Tests  137 passed (137); Test Files  10 passed (10) |
| m3b-final-d-tsc | 2026-12-13 08:08:18 | (no summary line) |
| m3b-r1-tsc | 2026-12-13 08:25:13 | (no summary line) |
| m3b-r1-vitestA | 2026-12-13 08:25:33 | Tests  170 passed (170); Test Files  16 passed (16) |
| m3b-r1-vitestB | 2026-12-13 08:25:47 | Tests  24 passed (24); Test Files  4 passed (4) |
| m4a-final-a | 2026-12-13 09:03:37 | (no summary line) |
| m4a-final-b | 2026-12-13 09:04:00 | Tests  14 passed (14); Test Files  3 passed (3) |
| m4a-final-c1 | 2026-12-13 09:04:12 | Tests  147 passed (147); Test Files  17 passed (17) |
| m4a-final-c2 | 2026-12-13 09:04:35 | Tests  79 passed (79); Test Files  7 passed (7) |
| m4a-final-d | 2026-12-13 09:04:51 | (no summary line) |
| m4a-r1-tsc | 2026-12-13 09:07:51 | (no summary line) |
| m4a-r1-vitestA | 2026-12-13 09:08:11 | Tests  103 passed (103); Test Files  18 passed (18) |
| m4a-r1-vitestB | 2026-12-13 09:08:30 | Tests  137 passed (137); Test Files  10 passed (10) |
| s3-warm-1440 | 2026-12-13 10:22:51 | 5 passed (16.7s) |
| s3-whole-1 | 2026-12-13 10:33:27 | 15 passed (37.1s) |
| s3-whole-2 | 2026-12-13 10:34:24 | 15 passed (35.8s) |
| s3-other-ad1202 | 2026-12-13 10:35:16 | 40 passed |
| s3-other-s2b | 2026-12-13 10:36:39 | 24 passed (55.3s) |
| s3-other-s2 | 2026-12-13 10:37:44 | 8 passed (21.5s) |
| pins-r1-tsc | 2026-12-13 10:38:50 | (no summary line) |
| s3-final-1 | 2026-12-13 10:39:05 | 15 passed (38.0s) |
| pins-r1-x | 2026-12-13 10:39:12 | Tests  170 passed (170); Test Files  10 passed (10) |
| pins-r1-y | 2026-12-13 10:39:47 | Tests  60 passed (60); Test Files  9 passed (9) |
| s3-final-2 | 2026-12-13 10:39:51 | 15 passed (35.8s) |
| orch-s3-m4b-whole | 2026-12-13 10:44:12 | 15 passed (35.9s) |
| orch-m4b-list | 2026-12-13 10:45:08 | (no summary line) |
| orch-s3-m4b-r2-whole | 2026-12-13 11:11:47 | 15 passed (37.9s) |
| fin-build-s3 | 2026-12-13 11:20:52 | (no summary line) |
| pins-r2-tsc | 2026-12-13 11:26:23 | (no summary line) |
| pins-r2-x | 2026-12-13 11:26:41 | Tests  171 passed (171); Test Files  10 passed (10) |
| pins-r2-y | 2026-12-13 11:26:56 | Tests  69 passed (69); Test Files  10 passed (10) |
| pins-r3-size | 2026-12-13 11:37:08 | Tests  8 passed (8); Test Files  1 passed (1) |
Notes on the runs:
   - **The browser lab** (`speech-hxi-lab1312s3`) held the committed M4a code plus the four M4b files, and the Playwright series and the browser mutants (item 6) ran in it. The production code is unchanged between M4a and HEAD: `git diff --name-only 031e10274 HEAD -- ui/src` lists test files only (run for this record), and M4b, the pins and the merge change no other production file.
   - **The Playwright runs, in time order:** `s3-warm-1440` 5 passed (16.7 s); `s3-whole-1` 15 passed (37.1 s) and `s3-whole-2` 15 passed (35.8 s); the other configs, one at a time, `ad1202` 40 passed, `ad1308s2b` 24 passed (55.3 s) and `ad1312s2` 8 passed (21.5 s); `s3-final-1` 15 passed (38.0 s) and `s3-final-2` 15 passed (35.8 s); then the orchestrator's runs, `orch-s3-m4b-whole` 15 passed (35.9 s) on the frozen round-1 candidate and `orch-s3-m4b-r2-whole` 15 passed (37.9 s) on the round-2 candidate, whose spec is the committed one. The M4b commit body records that the whole config passed 15 in every run on the delivered bytes and in eight earlier runs, of which the capped-run logs hold the rows above, and that the three other configs ran once each, before the last comment edits, none of them loading this spec. The S3 config ran as a whole (three projects) in the lab, one config at a time, and nothing here says it passed at a tree other than the lab's.
   - **Which configs:** the contract's M4b row names the S3 config and three more, `ad1202` (Settings' names), `ad1308s2b` (the band) and S2's `ad1312s2` (Knowledge's two inputs). `git ls-tree --name-only HEAD ui/` lists 23 `playwright*.config.ts` files (S3's is the 23rd), and the runs above are of four of them; the other 19, among them the default `playwright.config.ts` that section 13 forbids, have no run recorded here.
   - **The Vitest runs** are the table's focused checks of each candidate (the files and counts are in item 3 and in the commit bodies of section 27); the last are the pins' (`pins-r2-x` 171 tests in 10 files and `pins-r2-y` 69 in 10 files on the round-2 candidate, `pins-r3-size` 8 in 1 file on the round-3 candidate).
   - **The broad gate** is not yet run when this is written: it is recorded in the PR.
   - **Not claimed:** no run was made on a host, a screen reader, a touch device, Safari or Firefox (section 7; X4), and Chromium ran against Vite's development modules, not a production build.
8. **The follow-ups F191 to F200** (to be filed on #2034 after the merge, with a duplicate search first; the section 22 rows carry the evidence, F198 to F200 are rows of section 22 that the build added, and sections 17 and 18 still say "F191 to F197", as drafted; the severities are section 22's, and the reviewers' priorities for the three new rows).
   - **F191** (Low; found by the measurement of Settings, report section 4; owner a Settings follow-up slice): Connectors' 9 and Proactive's 1 native controls are not on the primitives, and Proactive's checkbox is 13 x 13 px; the M4b run reports the undersized controls inside `settings-custom-section` (item 4) and asserts none.
   - **F192** (Low; from the draft, a consequence of S3-D9; owner S4 (drafts) or later): the draft lives in memory only, so a reload loses it.
   - **F193** (Low, UX-19; from the draft, row 37; owner the main lane (R4)): the Tools section's server copy still says "forward marker AD-741-2", because R4 (#1366) is not merged.
   - **F194** (Medium; from the draft, computed and not measured; owner the next knowledge slice): Knowledge covers the side-by-side Bridge below about 1270 px.
   - **F195** (Low; from the draft; owner the main lane plus a UI line): the profile's "Configured globally in Settings -> LLM Tiers." note is server text, not a link, and `openSettings('llm_tiers')` now exists.
   - **F196** (Low; found by the Architect's verification, rows 13 to 16; owner the main lane): the Perception section's `perception.vision_supervisor_strategy` has kind "str", outside `FieldKind`, and renders as free text; the measurement's 13-section fixture missed the section, which the M4b fixture holds (14 sections, 107 fields).
   - **F197** (Medium, pre-existing; found in contract review round 1, filing (a); owner a Settings follow-up slice or S4's drafts): a successful APPLY clears the whole draft, including fields edited after its patch was built.
   - **F198** (P3, injected-only; M1 commit `3ffce327e`, review round 1; owner the next form-family slice or a test-quality slice): the Select case 6.1-5 would also pass for an uncontrolled select (`formPrimitives.ad1312s3.test.tsx:32-47,111-126`; protected today by `BridgeSystemComms.ad1202.test.tsx:230-231`).
   - **F199** (P2, injected-only; M2 review round 1, R2; same owner): the boundary controls of 6.2-8 are incomplete (a mixed-member `domain_order`, a null root, an array-valued `config`, and a valid enum premise for row 8p).
   - **F200** (P2, injected-only; M4b review round 1, finding 2; same owner): the browser spec's denied-read oracle. Its `afterEach` attaches `deniedHttp` and does not require it to be empty (it asserts no write, and that the test's anchor read was delivered), and `GET /api/connectors/scan-config` has no delivery assertion, so a failed read would leave the Connectors panel on its `DEFAULT_CONFIG` without failing the spec; the fix is to assert that `denied` is empty (item 4).
   - **F154 to F190** are earlier slices': this slice worsens none of them (section 22).
   - **The campaign's unprobed lines, named and not filed** (item 6): the resize listener of `SettingsPanel.tsx`, the options of its `useOverlayLifecycle` call, the region's `tabIndex` and `aria-label`, and the five changed lines of `PerceptionLivePanel.tsx`; and an enum-only visual mutant of `SettingsMain.tsx:141,143`.
9. **The decisions the Captain can overrule, and what overruling each costs** (section 21's PR rule; section 21 names the sites and the case and row ids that move with each decision, and this item enumerates the sites by `git grep` at the built head `54c93175c`). Each command is printed so it can be run again and finds the same lines. A count is lines, not occurrences. These are matching source lines classified by file (production, test, browser spec), not a mandatory edit count or an assertion count: a match can be an import, a declaration or a helper call, and a pattern that names a string finds code that restates it. The case and row lists of each decision are section 21's.
   - **S3-D9 -- the draft outlives the window** (the decision most likely to be overruled)
     - `git grep -n -E "settingsDraft|AD-1312 S3-D9|AD-1312 S3 \(S3-D9|AD-1312 S3-D17|never resets the draft|6\.1-7 Settings closes like any other|Settings with a draft closes when another place opens|6\.2-3 opening keeps the draft|6\.2-13 opening another place closes|closes like any other surface when the next one opens" 54c93175c -- ui/src ui/e2e`: **10 lines in 6 files**.
       - production: 2 lines in 2 files: `ui/src/navigation/host.ts:102` (the host's doc comment) and `ui/src/store/useSettingsStore.ts:257` (the comment "opening never resets the draft").
       - test: 8 lines in 4 files: `ui/src/navigation/__tests__/host.ad1308s2.test.ts` (3); `ui/src/navigation/__tests__/host.pin.ad1308s3e.test.ts` (1); `ui/src/navigation/__tests__/hostPaths.ad1308s2.test.tsx` (2); `ui/src/store/__tests__/settingsStore.ad1312s3.test.ts` (2).
       - browser spec: none.
     - What this grep cannot find is code that no longer exists: the reopen reset, the host's Settings exception and `HostView.settingsDraft` with its projection are gone (`settingsDraft` survives only in the comment at `host.pin.ad1308s3e.test.ts:34`), so restoring them is new code in `openSettings` (`useSettingsStore.ts:257-263`) and in `host.ts`'s slot rule, with the fixture members back in the two host test files.
     - 6.5-11's last bullet: `git grep -n -E "unsynced \(2 drafts\)|shows no strip and keeps the draft" 54c93175c -- ui/src/components/settings/__tests__/SettingsLifecycle.ad1312s3.test.tsx`: 2 lines in 1 file.
     - **Row 71 of section 25, re-run over this contract as committed** (`git grep -n -o -E "S3-D9|S3-D17|settingsDraft|draft exemption|reopen reset|keeps? (the|its) (draft|edits)|outlives? the window|closes like any other|never closed by the slot rule|never resets the draft|unsynced \(1 drafts\)" 54c93175c -- prompts/ad-1312-s3-settings-on-the-shared-form-family.md`): **102 matches on 46 lines**, the same at `a61cb3e77` and the M0 Builder's figure. By section: the header 3 matches on 2 lines (the one-line summary and the Scope row), section 0 one, section 2 six, section 3 eight (S3-D8, S3-D9, S3-D17), section 4 ten (the 4.2 heading and its `openSettings` comment, and 4.3), section 5 fifteen (P1 to P3 and P6), section 6 five (6.2-3, 6.2-13 and 6.2-14), section 8 two, section 13 one, section 14 two (row B14), section 17 two, section 19 seven, section 20 three, section 21 ten, section 22 two (F192), section 24 four (X1 and X8), section 25 seventeen and section 26 four. The second grep of the row, read as `git grep -n -o -E "surviv|\| B10 \|"` (the row's `\|` are table-cell escapes): **12 matches of "surviv" on 10 lines** (sections 3, 4, 7, 8, 12, 14, 18, 19 and 25) and **1 match of `| B10 |`** (the row). **Where this differs from the draft's list** (the result cell of row 71): the first grep also finds case 6.2-14, the M2 row of section 13, the DECISIONS paragraph of section 17 and items 15 and 17 of section 26 (which quote the history), none of which the list names; the list's 6.5-11 is found by neither grep (its last bullet says "`draftCount` is kept"; the grep of `ui` above finds its test lines); section 7's last row and section 12's second bullet are found only by the second grep ("survives"), and row B10 only by its `| B10 |` cell; and most other "surviv" lines are not about S3-D9 (S3-D11's "survives the change", the header of the 4.9 table, B32's reasoning in sections 8, 14, 18 and 19, and row 71's own text in section 25).
     - **The sites an overruling reaches** (the union of the `ui` greps above): production 2 lines in 2 files; test 10 lines in 5 files; browser spec none; and mutation rows B10 and B14 and the documents of section 21.
   - **S3-D2 -- bool fields as switches**
     - `git grep -n -E "<Toggle\b" 54c93175c -- ui/src/components/settings`: **1 line in 1 file**: `ui/src/components/settings/SettingsMain.tsx:97`.
     - `git grep -n -E "field-bool-|name: 'Consolidation'|a bool field is a switch|reports aria-checked|button\[aria-pressed\], \[role=.switch.\]|AD-1312 S3-D2" 54c93175c -- ui/src ui/e2e`: **21 lines in 6 files**.
       - production: 1 line in 1 file: `ui/src/components/settings/SettingsMain.tsx:104` (the test id).
       - test: 15 lines in 3 files: `ui/src/components/settings/__tests__/PerceptionParentChild.test.tsx` (4); `ui/src/components/settings/__tests__/SettingsFields.ad1312s3.test.tsx` (6); `ui/src/components/settings/__tests__/SettingsLabels.ad1202.test.tsx` (5).
       - browser spec: 5 lines in 2 files: `ui/e2e/ad1202-bridge-shell.spec.ts` (3); `ui/e2e/ad1312s3-settings.spec.ts` (2).
     - **The sites an overruling reaches** (section 21: one `Toggle`, 6.4-2 and P4; and the build's P7, `ad1202-bridge-shell.spec.ts:428,442`, which section 21 does not list): production 2 lines in 1 file; test 15 lines in 3 files; browser spec 5 lines in 2 files.
   - **S3-D8 -- the confirm strip**
     - `git grep -n -E "SettingsConfirmStrip|requestClose|keepEditing|discardAndClose|discardMessage|settings-close-confirm|Keep editing|Discard and close" 54c93175c -- ui/src ui/e2e`: **45 lines in 6 files**.
       - production: 18 lines in 3 files: `ui/src/components/settings/SettingsConfirmStrip.tsx:5,20`; `ui/src/components/settings/SettingsPanel.tsx:17,26,51,57,67,68,91,93,94,95,96,97,98,99`; `ui/src/components/settings/SettingsSidebar.tsx:11,263` (the strip is also S3-D12's).
       - test: 16 lines in 2 files: `ui/src/components/settings/__tests__/SettingsLifecycle.ad1312s3.test.tsx` (13); `ui/src/components/ui/__tests__/convertedAreas.guard.test.ts` (3).
       - browser spec: 11 lines in 1 file: `ui/e2e/ad1312s3-settings.spec.ts` (11).
   - **S3-D5 -- the layout thresholds**
     - `git grep -n -E "SETTINGS_BRIDGE_WIDTH|SETTINGS_STACK_BELOW|SETTINGS_WIDE_MIN|settingsLayout|settingsRect|stackedSidebarMaxHeight" 54c93175c -- ui/src ui/e2e`: **39 lines in 8 files**.
       - production: 15 lines in 4 files: `ui/src/components/settings/SettingsMain.tsx:13`; `ui/src/components/settings/SettingsPanel.tsx:19,64,65`; `ui/src/components/settings/SettingsSidebar.tsx:12,60`; `ui/src/components/settings/settingsLayout.ts:8,10,12,15,16,20,21,22,25` (the three constants are at `:8`, `:10` and `:12`).
       - test: 23 lines in 3 files: `ui/src/components/settings/__tests__/SettingsFields.ad1312s3.test.tsx` (1); `ui/src/components/settings/__tests__/SettingsLifecycle.ad1312s3.test.tsx` (1); `ui/src/components/settings/__tests__/settingsLayout.ad1312s3.test.ts` (21).
       - browser spec: 1 line in 1 file: `ui/e2e/ad1312s3-settings.spec.ts` (1); the spec also holds the numbers under its own constants (`SECTION_LIST_WIDTH` 280 at `:343` and `STACK_BELOW` 768 at `:345`), which this grep does not match.
   - **S3-D4 -- the Bridge fields on the primitives**
     - `git grep -n -E "<(Input|Select|Range)\b" 54c93175c -- ui/src/components/bridge`: **6 lines in 3 files** (section 21's "six lines in three Bridge files"): `ui/src/components/bridge/BridgeCommunications.tsx:61,79,96`; `ui/src/components/bridge/BridgeEnvironment.tsx:129,168`; `ui/src/components/bridge/BridgeSystem.tsx:128`.
     - `git grep -n -E "ALLOWLIST|SHARED_CONTROL_IMPORT|KNOWLEDGE_FILES|the Knowledge fields are scanned" 54c93175c -- ui/src/components/ui/__tests__/convertedAreas.guard.test.ts`: **17 lines in 1 file** (the guard's allowlist, P5, and 6.8-1).
     - S3-D4 also moved Knowledge's two inputs, which section 21's cost line does not count: `git grep -n -E "<Input\b" 54c93175c -- ui/src/components/knowledge`: 2 lines in 2 files (`ui/src/components/knowledge/FilterRail.tsx:157`; `ui/src/components/knowledge/KnowledgeSearchBox.tsx:49`).
     - **The sites an overruling reaches:** production 8 lines in 5 files; test 17 lines in 1 file; browser spec none.
   - **S3-D12 -- the reset control**
     - `git grep -n -E "resetPresentation|onPresentationReset|settings-reset-|Reset window layout|Window layout reset|Keep layout" 54c93175c -- ui/src ui/e2e`: **60 lines in 7 files**.
       - production: 15 lines in 4 files: `ui/src/components/profile/AgentProfilePanel.tsx:31,146`; `ui/src/components/settings/SettingsSidebar.tsx:5,17,41,244,260,264,266,274`; `ui/src/layout/presentationState.ts:43,101,108`; `ui/src/store/useStore.ts:56,4320`.
       - test: 39 lines in 2 files: `ui/src/components/profile/__tests__/AgentProfilePanel.size.ad1308s3c.test.tsx` (5); `ui/src/layout/__tests__/presentationReset.ad1312s3.test.tsx` (34).
       - browser spec: 6 lines in 1 file: `ui/e2e/ad1312s3-settings.spec.ts` (6).
   - **S3-D14 -- focus after DISCARD and APPLY**
     - `git grep -n -E "focusSinkRef|applyRef|leave focus on the Settings resource region|APPLY moves focus only when|settings-topbar-discard" 54c93175c -- ui/src ui/e2e`: **17 lines in 5 files**.
       - production: 9 lines in 2 files: `ui/src/components/settings/SettingsPanel.tsx:91`; `ui/src/components/settings/SettingsTopBar.tsx:17,21,29,31,35,36,88,105`.
       - test: 7 lines in 2 files: `ui/src/components/settings/__tests__/SettingsLifecycle.ad1312s3.test.tsx` (5); `ui/src/components/settings/__tests__/SettingsPanel.test.tsx` (2).
       - browser spec: 1 line in 1 file: `ui/e2e/ad1312s3-settings.spec.ts` (1); the spec reads the region the focus lands on through `resourceRegion` (`:352`, the label "Settings resource"), which this grep does not match.
