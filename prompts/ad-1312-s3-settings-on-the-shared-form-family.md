# AD-1312 slice 3: Settings on the shared form family

**One line.** Settings stops covering the navigation band and fits 390, 768 and 1440 px windows. Its fields, its section list, its top bar and the Bridge's six named fields move onto shared `Input`, `Select`, `Range`, `Toggle` and `Button` controls with a 24 px floor. Close or Escape with unsaved edits asks first, and opening another place keeps the edits. A failed config read shows its own status with Retry instead of "Loading…" forever. `openSettings(sectionId?)` lets the crew room's "Settings → Code Execution" hint open that section. A "Reset window layout" control clears the two presentation preferences.

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5, through the bridge), 2026-12-13
**Revised by:** `claude-architect` (Claude Code, Opus 5.5, through the bridge), 2026-12-13, after contract review round 1 (gpt-6.1-sol, NOT READY on 15 findings: see the review record the orchestrator adds in section 27 after the build), and after round 2 (7 findings)

| | |
|---|---|
| Issue | #1366 (AD-1312), program #1360. The PR says `Refs #1366.` and `Refs #1142` (F36, P-D6) and closes nothing: S3 is the fourth of five cuts (S1a #2126, S1b #2132 and S2 #2140 are merged). |
| Plan | `prompts/ad-1312-plan-contextual-crew-knowledge-and-administration.md` (section 1 S3 row at `:24`, P-D6 at `:42`, section 4.3 at `:103-105`, section 8 at `:120`, the disposition at `:150`). Section 26 of this file lists every plan claim that no longer holds. |
| Status | **Draft, awaiting build.** Nothing is built. Sections 27 and 28 are added by the orchestrator after the build. |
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
