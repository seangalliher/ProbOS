# AD-1378 HXI — hearing on/muted, the listening indicator, the speech-mic guard, and the Lessons tab (S1-H and S2-H)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29
**Revised by:** the orchestrator (HXI lane), 2026-11-29, revision 1a: it records the repairs decided after the first review of UH1. Section 18 lists them and the sections they change (6b, 6d, 6e, 6h, 9, 11, 15 and 17 are updated in place); nothing else in the Architect's text changed.
**Revised by:** the orchestrator (HXI lane), 2026-11-29, revision 1b: it records the repairs decided after the second review of UH1 (an abandoned startup changing a newer startup's speech-mic state; the no-profile notice). Section 18 lists them (6b, 6e, 9, 10 and 17 are updated in place); nothing else changed.
**Revised by:** the orchestrator (HXI lane), 2026-11-29, revision 1c: it records the repair decided after the third review of UH1, under the Architect's round-three-brake decision (a frame's score and a voice-activity answer touch only the loop that issued them). Section 18 lists it (6e, 9, 10 and 17 are updated in place); nothing else changed.
**Revised by:** the orchestrator (HXI lane), 2026-11-29, revision 1c: it records the repairs decided after the first review of UH2, with the Architect's speech-hold design (`arch-hold-answer.txt`, `claude-architect` session `d5dae74c-1c37-4bfc-a2f5-5e9f01fbaf42`, applied as decided). Section 19 lists them and the sections they change (7a, 7c, 7d, 7e, 7g, 8, 9, 10 and 17 are updated in place); nothing else changed.
**Revised by:** the orchestrator (HXI lane), 2026-11-29, revision 1d: it records the repairs decided after the second review of UH2, with the Architect's held-pause amendment of the speech hold (`arch-uh2-r2-answer.txt`, `claude-architect` session `91cd09e0-1fe8-4b6b-aa67-96870c6f2bd7`, applied as decided). Section 20 lists them and the sections they change (7a, 7g, 9, 10 and 17 are updated in place); nothing else changed.
**Revised by:** the orchestrator (HXI lane), 2026-11-30, revision 1e (UH2): it records the repair after the third review of UH2, with the Architect's wait-only first-sound gate and synchronous clearance read (`arch-uh2-brake3-answer.txt`, `claude-architect` session `84e94ca7-4744-4d85-ae53-443d1d392f4d`, applied as decided). Section 21 lists it and the sections it changes (7g, 9, 10 and 17 are updated in place); nothing else changed.
**Revised by:** the orchestrator (HXI lane), 2026-11-30, revision 1f (UH2): it records the repair after the fourth review of UH2, with the Architect's onset rule (`arch-uh2-brake4-answer.txt`, `claude-architect` session `3f883a4e-ddbb-4251-b3ea-fb800516223e`, applied as decided): no media event is proof of onset. Section 22 lists it and the sections it changes (7g, 9, 10 and 17 are updated in place); nothing else changed.
**Label note (2026-11-30, the orchestrator):** UH1's and UH2's repair revisions were numbered independently after both slices branched from revision 1b, so **"revision 1c" and "revision 1d" each name two different revisions, one per slice**; every occurrence says UH1 or UH2, or sits in section 18 (UH1) or in sections 19 and 20 (UH2). UH2's later revisions continue with labels no UH1 revision uses: revision 1e (UH2) is the repair after the third review of UH2 (section 21).

**One line:** The HXI lane's two `ui/`-only slices of AD-1378. **UH1 (S1-H)** shows, app-wide and always, whether each hearing crew member's hearing is on or muted, with the Captain's Mute/Unmute control (the server's answer only, never an optimistic flip), a separate and more prominent listening indicator, the speech-mic guard, the transcript-filter markers, the worklet channel-0 pin and the TTS playback signal. **UH2 (S2-H)** adds one `Lessons` tab to her profile: start (mute-aware), the live panel with the paused banner, recordings (bearer-fetched playback, confirmed deletion), progress with earlier crews kept apart, and the speech deferral. Both are built now against mocked routes whose shapes are fixed by the S1 and S2 contracts.

**Status:** draft. **Owning issue:** #1935 (stays open). Commits say `Refs #1935.` and never use a closing keyword.
**Dependencies:** none to build. The server routes (S1 H4, S2 L5, S2 section 8) are not on disk yet (Absence Verified, A4); every test mocks them with fixtures that copy the contract shapes (section 4). UH2 builds on UH1 (it reuses UH1's store, auth helper and mute button): **UH1 → UH2**, one branch, two commits.
**Contracts mirrored:** S1 `prompts/ad-1378-s1-hearing-the-violin.md` revision 2a (branch `feat/ad-1378-s1-hearing-20261129`, read in `D:\ProbOS-worktrees\speech-ad1378-s1`); S2 `prompts/ad-1378-s2-the-lesson-loop.md` revision 2a (branch `feat/ad-1378-s2-lesson-loop-20261129`, read in `D:\ProbOS-worktrees\speech-ad1378-s2`). Where a shape the UI must render is not pinned there, section 12 asks for an amendment and section 4 states the shape the fixtures use until it is answered.
**AD number:** AD-1378 (#1935). These slices allocate no AD or BF. Ceiling **AD-1387** (GitHub issue titles; git subjects say AD-1378, prompt files AD-1361), next AD-1388 (`scripts/ad_ceiling.py`, 2026-11-29).
**Estimated tests:** about 100 new vitest cases in 11 new files and 2 extended files (UH1 about 45, UH2 about 55). No Python test changes.

---

## 1. Problem (each premise verified in section 16)

1. **No hearing UI exists.** `ui/src` has no `/api/hearing`, `/api/lessons`, `tts-playback`, `hearing_mute_changed` or `lesson_changed` (A1). S1 section 14 (`:536-556`) and S2 section 11 (`:305-315`) specify the HXI half as interfaces; the Captain's live checks (S1 section 15 steps 5-8, S2 section 18) need it: without it he cannot see that hearing is on, mute it, see that the input is open, start a lesson or manage recordings.
2. **The speech path's device is the browser's choice** (S1 P2, P3, D12 `:142`). The one speech `getUserMedia` call is `voiceActivity.ts:251-257` (`echoCancellation`, `noiseSuppression`, `autoGainControl` all true); it checks nothing about the device it opened. S1-H must refuse to arm speech capture on the hearing input (S-2, S-4, `:269`, `:271`).
3. **The transcript filter's music markers are untested, and one repeated-tag case passes.** `_isMeaningfulTranscript` (`transformersWorker.ts:65-75`) drops a single bracketed tag (`:69`) and symbol-only text (`:73`), so `[Music]`, `(music)`, `♪♪`, `[MUSIC PLAYING]` and `(violin playing)` are dropped today; but `[Music] [Music]` contains letters and does not match the single-tag regex, so it **passes** (read of `:69`: `^[\[\(][^\]\)]*[\]\)]$` cannot span two tags). The function is private (A5).
4. **The worklet's channel-0 rule has no test.** `pcmCaptureWorklet.js:28-32` reads `inputs[0][0]` (S1 P4); nothing pins it (A5).
5. **No server-side TTS signal exists** (S1 P6, D13 `:143`); `voice.ts` knows (`onSpeechEvent`, `:92`). S2 D11 (`:108`) needs the HXI to post `start` and `end`, with `expected_s` "when known", but the `start` event carries no duration (`voice.ts:61-86`, `:804`), although the server path knows it (`playMs`, `:736-737`).
6. **The speech queue cannot be held.** `_drainSpeechQueue` (`voice.ts:439-458`) dispatches the next entry as soon as the previous ends; S2-H item 6 needs "hold new playback while a capture is listening, queue, do not drop".
7. **There is no shared bearer-fetch helper.** The page token is read from `?token=` in three private copies (`threadApi.ts:101-104`, `useConsultedTrace.ts:78-94`, `BridgeNotifications.tsx:36-39`); `useConsultedTrace`'s copy drops `init.headers` when a token is present (`:92`), which would lose `Content-Type` on a POST (A2).

## 2. Solution

**UH1** adds one small store (`useHearingStore`) fed by `GET /api/hearing/state` and the two S1 events, one app-wide component (`HearingStatus`) mounted beside `CameraLiveIndicator` in the same corner stack, a reusable `HearingMuteButton`, an injected speech-mic guard on `startVoiceActivity`, the transcript filter moved to a pure module, the worklet test, and the TTS signal (with an additive `expected_ms` on the `start` event). **UH2** adds a `Lessons` tab to `AgentProfilePanel` (one tab key, one visibility filter, one render line), a lessons store and API module, four presentational parts, and a speech-hold primitive in `voice.ts` driven from the hearing store.

Events reach the stores through the existing `useStore.handleEvent` switch (one delegating case per event); snapshots reload whenever the stream's `liveRepairEpoch` or `liveGeneration` changes, as `useProfileResource` already does; a read that an event overtook is discarded through `liveReadFence`. No navigation is added; the tab reuses the existing tab bar; nothing celebrates.

**Rejected heavier designs (one line each):**
- *Extend `CameraLiveIndicator` itself:* it returns null unless a camera or screen is live (`CameraLiveIndicator.tsx:103`) and is 450 lines; hearing must show always, so a sibling in the same corner stack is smaller and leaves its five test files untouched.
- *Put hearing and lessons state in `useStore`:* it is a 4,200-line store; a domain store with a one-line delegation per event (the `refreshScheduledTasks`/`fetchBillInstances` shape, `useStore.ts:4163-4203`) keeps the reducer testable alone.
- *Use `useProfileResource` for the snapshots:* it polls, sends no bearer header and has no event reducer (`useProfileResource.ts:106-244`); only its reload-on-epoch rule is borrowed.
- *`<audio src=".../audio?token=...">`:* `require_crew_scope` accepts a `?token=` fallback (`routers/auth.py:38-41`, `:62-64`), but it puts the token in the URL (history, logs); S2 section 11 item 3 chose the bearer fetch, kept.
- *A lesson-aware deferral that loads lesson state app-wide:* deferring while any hearing listen is open needs only the hearing store and protects S1's captures equally (decision 5b, amendment S2-A9).
- *Migrating the three private token copies to the new helper:* out of scope; follow-up F1.

## 3. Decisions (the orchestrator's eight questions)

| # | Question | Decision | Reason (evidence) |
|---|---|---|---|
| 1 | Where the app-wide state and indicator live | A new sibling `ui/src/components/perception/HearingStatus.tsx`, mounted in `App.tsx` on the line after `<CameraLiveIndicator />` (`App.tsx:136`), in the **same corner** (`useCameraStore.indicatorCorner`, `useCameraStore.ts:5-21`), stacked 36 px below each live camera or screen indicator (the offset rule of `CameraLiveIndicator.tsx:110-120`). It renders the on/muted rows and mute buttons, the listening indicator (on top, larger, pulsing), and the speech-mic line. Not in her profile. | `CameraLiveIndicator` is the existing app-wide privacy indicator for the camera (AD-733, `:1-9`, mounted at `App.tsx:136`); the hearing state is the same kind of control. It cannot host hearing because it hides itself (`:103`). |
| 2 | How events reach components | **One delegating case per event in `useStore.handleEvent`'s switch** (`useStore.ts:3298`, before `default:` at `:4205`): `hearing_*` → `applyHearingEvent(type, data)`, `lesson_*` → `applyLessonEvent(type, data)`. The frame has already passed the generation and sequence checks (`:3253-3286`). **Reconcile:** each store's `load()` runs on mount and whenever `connected`, `liveGeneration` or `liveRepairEpoch` changes; `liveRepairEpoch` is bumped on `state_snapshot` (`:3246`), `resync_required` (`:3263`) and a sequence gap (`:3280`). **Race:** each load stamps `liveReadFence.begin()`; each event calls `liveReadFence.observe(key)`; a load applies an entry only if `accepts(key, issuedAt)`, else it keeps the event's state and re-reads once. | The reload-on-epoch rule is `useProfileResource.ts:107-111` (identity includes generation and repair epoch); `AgentProfilePanel.tsx:105-107` reads the same three values. The fence is the issue #1375 primitive (`liveReadFence.ts:4-77`), reset per test by `src/test/setup.ts:24-29`. The domain-store import precedent is `useStore.ts:45` (`useSettingsStore`). |
| 3 | "Recent labels" for Start | **Kept, from `GET /api/lessons?agent_id=<id>&limit=100`** (S2 section 10, `:297`): distinct `phrase_label`s of lessons whose `crew` is `"current"`, newest first, at most 8, offered through a `<datalist>`; free text stays allowed. The same list feeds the progress section's phrase keys, so it costs no extra call. | The route already returns lesson summaries; it needs `phrase_label` and `phrase_key` in each summary (amendment S2-A5). Without them the datalist is empty and the field is still free text (no fabricated suggestions). |
| 4 | How `Play` plays, and the auth helper | **New `ui/src/utils/crewScopeFetch.ts`** (`crewScopeFetch(input, init)`: same-origin, `redirect: 'error'`, `cache: 'no-store'`, `Authorization: Bearer <?token=>` merged into `init.headers`). Play: `crewScopeFetch('/api/lessons/recordings/<id>/audio')` → 200 → `blob()` → `URL.createObjectURL` → one `<audio controls>` in the tab. **Lifecycle:** one object URL at a time; revoke it on the next Play (before assigning the new one), on the tab's unmount and on an agent change; never while it is the element's current source. 410 → the row shows as removed and the recordings reload; 404 → "Recording not found." | No exported shared helper exists (A2); the three private copies are the pattern (`threadApi.ts:101-104`). Merging headers fixes the `useConsultedTrace.ts:92` loss for our POSTs. |
| 5 | The guard when speech is not armed | Shown in `HearingStatus`'s speech line, `role="alert"`, wording pinned in 6e. 5b: **the deferral (S2-H item 6) runs while any `listening` is true**, lesson or not. | 6e gives each case. `HearingStatus` renders the speech line even while hearing is unavailable, so "show the opened device's label in any case" holds. |
| 6 | Slicing and budgets | **Two Builder milestones**: UH1 about 90 tool calls, UH2 about 140. **Two review candidates**: R1 = UH1 (high risk: the privacy controls), R2 = UH2 (high risk: deletion). Mutation rows U1-U34 (U17-U34 added by revision 1a) and V1-V17 (section 10). Focused commands in section 10. If UH2 passes 150 calls before 7e, stop and hand back; the orchestrator splits 7e-7f into UH2b. | Matches the expected 80/130; UH2 is near the size of S2's L2 (130). |
| 7 | Contract changes | Nine requests to S2, four to S1 (section 12), none blocking: the fixtures use the requested shapes, and a changed answer edits only the fixtures and one validator. | The UI cannot render a shape the contract leaves open (the error envelope, the lesson snapshot, the recordings grouping, the progress series). |
| 8 | Blockers before the routes exist | **None.** Fixtures are JSON files in `ui/src/__tests__/fixtures/ad1378/` that copy the contract shapes; one route helper mocks `fetch`. Amendments S1-A4 and S2-A10 ask the server tests to check their real answers against the same key sets, so drift fails a test on the server side (a cross-seam check, not two halves). | Section 4. |

## 4. The shapes the UI renders (mirrored from the contracts; the fixtures)

All bodies are JSON. **Times are ISO-8601 Z** (S1 `:200`). **Validation:** each API module checks the listed keys and their types and ignores extra keys (forward-compatible); an answer that fails is "not understood": the store keeps its last state, marks it `stale`, and the UI says "The vessel's answer was not understood." (log-and-degrade). Event payloads are checked the same way; an invalid event is ignored and triggers one `load()` (a discontinuity, not a crash).

**Error envelope (amendments S1-A1, S2-A6):** `errorCode(body)` returns `body.detail` when it is a string, else `body.detail.code` when that is a string, else `null`; `errorMessage(body)` returns `body.detail.message` when it is a string, else `null`. FastAPI's `HTTPException(detail="code")` gives `{"detail": "code"}` (the shape `agent_stop.py:56-58` produces); a dict detail gives `{"detail": {...}}`. Both are accepted.

### 4a. S1 (S1 4d `:423-425`, section 14 `:540-548`, section 0 `:198-199`)

| Fixture file | Body |
|---|---|
| `hearing-state.json` | `{"agents": [{"agent_id": "counselor-0", "agent_type": "counselor", "callsign": "Ezri", "hearing": "on", "muted": false, "mute_changed_at": null, "mute_durable": true, "problem": null, "listening": false, "listen_id": null, "listen_started_at": null}], "input": {"label": "Analog (3+4) (RME Babyface Pro)", "device": "Analog (3+4) (RME Babyface Pro)", "channel": 1}}` |
| `hearing-state-muted-missing.json` | as above with `"hearing": "muted", "muted": true, "problem": "profile_missing"`, `"input": null, "input_problem": "profile not found"` |
| `hearing-state-listening.json` | as `hearing-state.json` with `"listening": true, "listen_id": "listen-1", "listen_started_at": "2026-12-01T18:00:00Z"` |
| `hearing-state-label-differs.json` | as `hearing-state.json` with `"input": {"label": "Line 3+4", "device": "Analog (3+4) (RME Babyface Pro)", "channel": 1}` (the operator's label differs from the Windows device name; the guard must use `device`) |
| `hearing-mute-200.json` | `{"agent_id": "counselor-0", "muted": true, "changed": true, "changed_at": "2026-12-01T18:00:05Z", "durable": true}` |
| `hearing-unmute-200.json` | the same with `"muted": false` |
| `hearing-mute-503-not-durable.json` | `{"detail": {"code": "mute_not_durable", "applied_until_restart": true}}` |
| `hearing-unmute-503-write-failed.json` | `{"detail": {"code": "mute_store_write_failed"}}` |
| `hearing-unmute-404-profile.json` | `{"detail": "profile_not_found"}` |
| `hearing-unavailable-503.json` | `{"detail": "hearing_unavailable"}` |
| `event-hearing-mute-changed.json` | `{"agent_id": "counselor-0", "muted": true, "changed_at": "2026-12-01T18:00:05Z", "durable": true}` |
| `event-hearing-listening-on.json` / `-off.json` | `{"agent_id": "counselor-0", "listen_id": "listen-1", "listening": true, "input_label": "Analog (3+4) (RME Babyface Pro)", "channel": 1, "started_at": "2026-12-01T18:00:00Z", "ended_by": null}`; off: `"listening": false, "ended_by": "phrase_end"` |

`input` may hold `clip` instead of `device` (S1 4d: `{"label", "device" | "clip", "channel"}`); the guard then compares `channelCount` only.

### 4b. S2 (section 10 `:292-301`, section 8 `:267`, section 0 `:136-137`, section 5 `:214-218`, section 6 `:231-235`)

| Fixture file | Body (fields marked † are amendment requests, section 12) |
|---|---|
| `lessons-status.json` | `{"enabled": true, "agents": [{"agent_id": "counselor-0", "callsign": "Ezri", "slot_id": "counselor-0", "hearing": "on"}], "timeline_id": "tl-current-0001", "lesson": null, "floor": {"held": null, "signal_seen": false}, "recordings_bytes": 0}` |
| `lessons-status-open.json` | as above with `"lesson":` the snapshot below |
| lesson snapshot † (S2-A2) | the `lesson_changed` payload (`lesson_id, agent_id, thread_id, timeline_id, phrase_key, status, state, round, paused, records_audio, ended_by`) plus `phrase_label`, `started_at`, `last_measured: null \| {"round", "beat", "stats": {"note_errors", "wrong_notes", "missed", "extra", "median_abs_onset_ms", ...}}` |
| `lessons-start-200.json` | the snapshot plus `"start_check": {"ok": true, "findings": []}` † (S2-A3); amber variant `"ok": false, "findings": ["Recording rec-… is missing and has no removal record."]` |
| `lessons-start-409-muted.json` | `{"detail": {"code": "hearing_muted", "message": "Hearing is muted for Ezri. Unmute it in the HXI to start a lesson; the lesson service never unmutes it."}}` † (S2-A6; the D2 sentence, `:99`) |
| `lessons-list.json` † (S2-A5) | `{"lessons": [{"lesson_id", "agent_id", "phrase_key", "phrase_label", "started_at", "ended_at", "status", "timeline_id", "crew": "current" \| "earlier" \| "not_attributed", "rounds_completed"}]}` |
| `lessons-recordings.json` † (S2-A4) | `{"lessons": [{"lesson_id", "phrase_label", "started_at", "timeline_id", "crew", "callsign", "recordings": [{"recording_id", "label", "kind", "round", "beat", "seconds", "bytes", "created_at", "status": "kept" \| "removed" \| "pending_unlink", "removed_by_captain_at", "removed_note"}]}]}`; labels exactly "The Captain's violin" and "Ezri, playing a synthesizer voice" (D17 `:114`) |
| `lessons-progress-current.json` † (S2-A7) | `{"timeline_id", "crew": "current", "phrase_key", "rows": [{"lesson_id", "date", "first_attempt": {stats} \| null, "retention": {stats} \| null, "rounds_completed", "clean_retries", "stasis_before"}], "direction": {"note_errors", "median_abs_onset_ms", "retention_note_errors"}, "caveat": "<server text>"}`; the fixture's caveat is **"FIXTURE caveat: rows as measured."**, so a UI that hard-codes the contract's sentence fails (V15) |
| `lessons-progress-all.json` † | `{"phrase_key", "series": [<one object shaped as above per timeline>]}` |
| `lessons-delete-200.json` † (S2-A8) | `{"results": {"rec-…a": "removed", "rec-…b": "already_removed", "rec-…c": "pending_unlink", "rec-…d": "not_found"}}` (the outcomes of `remove_by_captain`, `:255`) |
| `lessons-delete-403.json` | `{"detail": "lesson_delete_requires_crew_scope_token"}` |
| `event-lesson-changed.json` | section 0 payload (`:136`) |
| `event-lesson-recordings-removed.json` | `{"recording_ids": [...], "removed_at", "lesson_ids": [...]}` (`:137`) |
| `tts-playback` request | `{"agent_id": str \| null, "utterance_id": str (1-128), "state": "start" \| "end", "expected_s": number 0-600 \| null}`, exactly these keys (`extra="forbid"`, `:267`); answers 204, or 503 `audio_floor_unavailable` |

**The route helper** (`ui/src/__tests__/helpers/ad1378Routes.ts`): `installRoutes(table)` stubs `fetch` with `vi.stubGlobal`, keys `"<METHOD> <path without query>"`, returns `new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}})` (or a `Blob` for audio), records every call (`method`, `url`, `headers`, parsed `body`) and throws on an unrouted request (no silent default). `afterEach(() => vi.unstubAllGlobals())`. Its header comment lists each fixture's contract source line. `frame(type, data, sequence)` and `installSnapshot()` copy `crewSessionLiveRefresh.test.ts:85-93` (`GENERATION = 'a'.repeat(32)`, `:11`).

## 5. Constraints (hard)

- **Worktree only.** Build and test only inside your own worktree. `cd ui; npm ci` is allowed there (it installs from `ui/package-lock.json`; `ui/package.json` declares vitest 4.1.12). **No build is needed: do not run `npm run build` or `vite build` anywhere.** Never run any command whose working directory or target is under `D:\ProbOS` (the live vessel serves `D:\ProbOS\ui\dist`); never restart the vessel.
- **Never edit `config/system.yaml`.** No Python file changes.
- **No new npm dependency** is expected or needed (React, zustand, vitest, Testing Library and jsdom are present). If you believe one is needed, **stop and report**; do not add it. Any dependency would also need its `THIRD_PARTY_LICENSES.md` line, no copyleft (LGPL or MPL-2.0 only unmodified).
- **Labels (#1935 framing):** "Ezri, playing a synthesizer voice", never "playing the violin"; the UI shows the server's labels verbatim and composes no performance claim. No celebration, no progress the records do not hold, no invented activity (#1360, `docs/development/hxi-spatial-collaboration-program.md:17`, `:143-144`).
- **No navigation:** no new panel, route, deep link, menu item or global button beyond the `HearingStatus` overlay and the one tab (the redesign, AD-1202/AD-1308, migrates both).
- **`?raw` source tests on touched files:** `App.bf710.test.tsx` reads `App.tsx` and anchors on the first `return (` + newline (`:62`); write no effect in `App.tsx` that contains `return (` followed by a newline. `AgentProfilePanel.ad1074a.test.tsx:9-21` pins the chat-tab block; do not touch it. Both must pass unchanged.
- Stage by explicit path; never `git add -A`.

## 6. Section 1 — UH1 (S1-H)

### 6a. `ui/src/utils/crewScopeFetch.ts` (new)

```ts
/* AD-1378 (#1935) S1-H/S2-H: one same-origin fetch that carries the page's crew-scope token.
 * The token is the page's `?token=` (as threadApi.ts:101-104); headers are MERGED, never replaced. */
export function pageToken(): string { /* new URLSearchParams(window.location.search).get('token') ?? '' */ }
export function crewScopeFetch(input: string, init: RequestInit = {}): Promise<Response> { /* mode same-origin, redirect error, cache no-store */ }
export function jsonPost(input: string, body: unknown): Promise<Response> { /* Content-Type application/json */ }
export async function readJson(response: Response): Promise<unknown> { /* null on a body that is not JSON */ }
export function errorCode(body: unknown): string | null { /* section 4 */ }
export function errorMessage(body: unknown): string | null { /* section 4 */ }
```

### 6b. `ui/src/components/perception/hearingApi.ts` and `ui/src/store/useHearingStore.ts` (new)

`hearingApi.ts`: `fetchHearingState(signal) -> {kind: 'ready', state} | {kind: 'unavailable'} | {kind: 'error', status: number | null}`: 200 with a valid body → ready; 503 with code `hearing_unavailable`, or **404** (a server without S1) → unavailable; anything else (network, timeout, invalid body, other status) → error. `postMute(agentId, muted) -> {kind: 'ok', answer} | {kind: 'refused', status, code, body} | {kind: 'error'}` (POST `/api/hearing/{encodeURIComponent(agentId)}/mute` or `/unmute`, no body). The validators `isHearingState`, `isMuteAnswer`, `isMuteChanged`, `isListeningChanged` are exported for the tests.

`useHearingStore` (zustand, `create`, as `useSourceBindingsStore.ts:30`):
- State: `status: 'unknown' | 'ready' | 'unavailable' | 'error'`; `stale: boolean`; `agents: Record<string, HearingAgent>`, where `HearingAgent = HearingAgentView & { muteKnown: boolean }` (the 4a entry fields; the wire types do not change; `muteKnown` is `false` only for the minimal entry a listening-only event creates for an agent not shown yet, until a GET, a mute event or a mute answer says whether she is muted); `input`, `inputProblem`; `notice: Record<string, string | null>` (per agent, section 6d texts); `speech: {label: string, channelCount: number | null, armed: boolean, refusal: SpeechRefusal | null} | null`.
- `load(): Promise<void>`: one in flight at a time (a second call while loading sets a `again` flag and re-runs once after). Stamps `liveReadFence.begin()`. On ready, for each agent applies the entry (`muteKnown: true`) only if `liveReadFence.accepts('hearing:' + agent_id, issuedAt)` and then `markApplied`; if any was rejected, re-reads once. An accepted entry also clears the agent's notice **when that state disproves it**: `Still muted: the unmute was not saved.` when `muted` is false; `Still muted: there is no profile to save the unmute in.` when `muted` is false **or the entry's `problem` is no longer `'profile_missing'`** (the profile is back, revision 1b); `Muted until the next restart: …` when `muted` is false or the mute is durable; and `Could not reach the vessel. …` after any accepted entry; no other notice is cleared by a read, and an entry the fence rejected clears none. On unavailable: if the key of any agent already shown was overtaken by an event after the read was issued (`!accepts`), nothing changes and the read runs again (the event is news the 503 does not contradict); otherwise `status = 'unavailable'`, agents and notices cleared. On error: `status` stays what it was if data exists, else `'error'`; `stale = true`.
- `applyHearingEvent(type, data)` (exported function, called from `useStore`): validates; `observe('hearing:' + agent_id)`; `hearing_mute_changed` sets `muted`, `hearing` (`"muted"`/`"on"`), `mute_changed_at`, `mute_durable`, `muteKnown: true` and clears the agent's notice; `hearing_listening_changed` with `listening: true` sets `listening`, `listen_id`, `listen_started_at`, and the input label from `input_label`; with `listening: false` clears them **only if `listen_id` matches the stored one or none is stored** (a stale `false` for an older listen never closes a newer one). An event for an agent not in `agents` creates a minimal entry (callsign unknown) and calls `load()`. An invalid payload calls `load()`.
- `mute(agentId)`, `unmute(agentId)`: post; **never change `muted` before the answer.** Each POST is stamped `liveReadFence.begin()` when it is issued. On `ok`: the answer is applied (`muted`, `changed_at` **assigned as it is, null included**, `durable`, `muteKnown: true`; the notice cleared) **only if** `accepts('hearing:' + agent_id, issuedAt)`: an event for the agent that arrived after the POST was issued is newer than the answer, which describes the vessel as it was when it answered. A refused answer changes nothing; the `load()` that follows reconciles. An applied answer is `observe`d (it is newer than any read already on its way). With two POSTs in flight the first applied answer makes the second one older, so the second is refused and the follow-up read shows its result. On `refused`/`error`: set the notice (6d); then `load()`. A `pending: Record<string, boolean>` flag and a `pendingAction: Record<string, 'mute' | 'unmute'>` map (the direction of the latest POST in flight; removed when the last one settles) drive the "Muting…"/"Unmuting…" text, which follows the request and never the server's state; they **never disable the button**.
- `setSpeech(next)`; `resetHearingStoreForTests()`.

### 6c. `useStore.ts` events (edit)

SEARCH (`useStore.ts:4200-4206`):
```ts
      case 'bill_role_assigned': {
        get().fetchBillInstances();
        break;
      }

      default:
```
REPLACE:
```ts
      case 'bill_role_assigned': {
        get().fetchBillInstances();
        break;
      }

      // AD-1378 S1-H / S2-H (#1935): hearing and lesson state live in their own stores.
      case 'hearing_mute_changed':
      case 'hearing_listening_changed': {
        applyHearingEvent(type, data);
        break;
      }
      case 'lesson_changed':
      case 'lesson_recordings_removed': {
        applyLessonEvent(type, data);
        break;
      }

      default:
```
Add `import { applyHearingEvent } from './useHearingStore';` beside `import { useSettingsStore } from './useSettingsStore';` (`:45`). **UH1 adds only the two hearing cases**; UH2 adds the two lesson cases and `import { applyLessonEvent } from './useLessonsStore';`. Neither store imports `useStore` (no cycle); components read `connected`, `liveGeneration` and `liveRepairEpoch` from `useStore` and call `load()`.

### 6d. `HearingStatus.tsx` and `HearingMuteButton.tsx` (new, `ui/src/components/perception/`), mounted in `App.tsx`

`App.tsx`: `import HearingStatus from './components/perception/HearingStatus';` after `:38`, and in the tree:

SEARCH (`App.tsx:136-137`):
```tsx
      <CameraLiveIndicator />
      <CameraPreviewPanel />
```
REPLACE:
```tsx
      <CameraLiveIndicator />
      {/* AD-1378 S1-H (#1935): hearing on/muted, the listening indicator and the speech mic, always visible. */}
      <HearingStatus />
      <CameraPreviewPanel />
```

`HearingStatus` (default export):
- Calls the hook `useHearingLifecycle()` (new, `ui/src/components/perception/useHearingLifecycle.ts`), which holds the two effects: `useEffect` on `[connected, liveGeneration, liveRepairEpoch]` → `useHearingStore.getState().load()`, and `useEffect(() => startHearingLink(), [])` (6h). **`CompactApp` calls the same hook**, so compact mode also re-reads hearing after a reconnect or a repair, re-checks the speech mic and posts the TTS signal; it still renders no hearing state (follow-up F3).
- **Position:** `position: fixed`, the corner of `useCameraStore.indicatorCorner`, vertical offset `36 × (cameraActive + screenActive)` from `useCameraStore.active` and `useScreenStore.active` (`CameraLiveIndicator.tsx:48-50`, `:114-120`); `zIndex: 999`; the same mono font and palette (`#f0b060` amber, `STROKE_DIM` `#666680`). **In either top corner it starts at least one step (36 px) down** (`top: 44` with no camera indicator): the navigation band, the BRIDGE toggle at `top: 12`, `right: 12` and the Crew button at the top left (y = 12 to 40), is never covered. Bottom corners are unchanged.
- **Renders nothing** when `status` is `'unknown'` or `'unavailable'` (503 `hearing_unavailable` hides it, S1 item 1) **and** `speech` is null. With `status === 'unavailable'` and `speech` set, it renders only the speech line.
- **Listening block (first, most prominent):** for each agent with `listening: true`: a 12 px pulsing red dot (the `CameraLiveIndicator.tsx:144-148` motion), **"LISTENING"**, the callsign and "input: <label>" (`input.label` from GET, or the event's `input_label`), on a red-tinted background (`rgba(180,40,40,0.15)`, border `#c84030`, as CAMERA LIVE, `:135-136`). `data-testid="hearing-listening-<agent_id>"`.
- **On/muted rows:** for each agent: callsign, then **"Hearing on"**, or **"Hearing muted"** with `<time dateTime={mute_changed_at}>` (local `HH:MM`, and the local date when not today), or, with `problem === 'profile_missing'`, **"Hearing muted: no profile"**; then `<HearingMuteButton agentId=… />`. With `stale`: " (not current)" after the state. While the mute state has not been read (`muteKnown` false) the text is **"Hearing: state not read yet"**, `data-muted="unknown"`, and the button (enabled; it says "Mute", the safe direction) has no `aria-pressed`. While a POST is in flight " Muting…" or " Unmuting…" follows **the request's direction** (`pendingAction`), never the server's state. `data-testid="hearing-state-<agent_id>"`, `data-muted`.
- **Notices** (per agent, `role="alert"`), exact texts:
  - mute → 503 `mute_not_durable`: **"Muted until the next restart: the mute was not saved."**
  - unmute → 503 `mute_store_write_failed`: **"Still muted: the unmute was not saved."**
  - unmute → 404 `profile_not_found`: **"Still muted: there is no profile to save the unmute in."**
  - any → 503 `hearing_unavailable`: no notice; the reload hides the block.
  - network failure: **"Could not reach the vessel. The state shown is the last one it reported."**
  - any other refusal: **"The vessel refused: <code or HTTP status>."**
  - A notice goes away at the next mute action or mute event, and also when an accepted GET entry disproves it (6b); no other read clears one.
- **Speech line** (6e).

`HearingMuteButton({agentId})` (named export; UH2 reuses it): one `<button type="button">`, text **"Mute"** when the server says on, **"Unmute"** when muted; `aria-label` "Mute hearing for <callsign>" / "Unmute hearing for <callsign>"; `aria-pressed={muted}` once the mute state is known and absent before it (`muteKnown` false); `aria-busy={pending}`; never `disabled`; calls `mute`/`unmute`. It sets no `outline: none` (keeps the browser's focus ring).

### 6e. The speech-mic guard (S1 item 3; S-2, S-4)

**`voiceActivity.ts` (edit).** Add to `VadOptions` (`:30-37`):
```ts
  /** AD-1378 S1-H (#1935): checked after getUserMedia, before anything is wired. A refusal stops
   *  the stream and leaves the loop unarmed. Absent: today's behaviour, byte for byte. */
  guard?: SpeechMicGuard;
```
and export `interface SpeechMicOwner { current(): boolean }` and `interface SpeechMicGuard { check(stream: MediaStream, owner?: SpeechMicOwner): Promise<boolean>; released(owner?: SpeechMicOwner): void }` (revision 1b: both parameters are optional, so a guard double with the old shape keeps working). After the `getUserMedia` try/catch (after `:261`, before the `AudioContext` block at `:262`):
```ts
  if (opts.guard) {
    let armed = false;
    try { armed = await opts.guard.check(stream, owner); } catch { armed = false; }
    if (!armed) {
      try { stream.getTracks().forEach((t) => t.stop()); } catch { /* Tier-2 */ }
      session.destroy();
      return false;
    }
  }
```
Store `guard: opts.guard ?? null` and `guardOwner: owner` on `_state`, and call `_state.guard?.released(_state.guardOwner)` in `stopVoiceActivity` (`:335`) inside its own try. `App.tsx:106` and `CompactApp.tsx:138` become `void startVoiceActivity({ guard: speechMicGuard });` (import from `./audio/speechMicGuard`). The existing `voiceActivity.test.ts` calls pass no guard and stay unchanged.

**The startup is cancellable (review finding F1).** `_state` is assigned only at the end of the async startup, so a `stopVoiceActivity()` while it waits (on `createVadSession`, `getUserMedia`, the guard's check, the worklet import or `addModule`) would be a no-op and the startup would then arm. Keep a module-level generation counter and a single pending startup: `startVoiceActivity` takes a new generation after its idempotence check; **a second call while a startup is pending returns the pending promise** (no second `getUserMedia`); **after every `await` the startup checks its generation** and, when it changed, releases exactly what it had acquired (VAD session `destroy()`, the stream's tracks `stop()`, the audio context `close()`, the source and worklet node disconnected), calls `opts.guard.released(owner)` in its own try if it had already passed the guard's check (so `speech.armed` ends `false` when this startup's own publication is the one in the slot) and returns `false`. `stopVoiceActivity()` increments the generation and clears the pending startup **before** its `if (!_state) return`, so it cancels a pending startup as well as stopping a running loop. A start, stop, start sequence (React StrictMode runs effects that way) ends with exactly one loop and no leaked track. Without a guard every existing caller behaves as before.

**Ownership (review round 2, finding 1; revision 1b).** The one `speech` slot of the store belongs to the latest startup that published it. Each startup creates one owner, `{ current: () => !cancelled() }`, and passes it to `check` and to its late `released`; the loop keeps it as `guardOwner` for `stopVoiceActivity`'s release. `speechMicGuard.check(stream, owner)` returns `false` and publishes **nothing** when `owner` is no longer current after its awaited hearing answer; otherwise it records `owner` as the slot's owner (a module variable) and publishes. `released(owner)` sets `armed: false` **only when `owner` is the slot's owner**; called with no owner it clears as before. So a cancelled startup whose check returned late publishes nothing; one that published and was cancelled during the worklet load clears its own publication only; a newer startup's label, channel count, `armed` and refusal are never overwritten by an older one's, in either order; and a later hearing snapshot that names the newer microphone as the hearing input stops the newer loop (`recheckSpeechMic` sees a truthful slot). A refusal releases the stream locally and never calls `released`.

**In-flight work belongs to the loop that issued it (review round 3, findings R3-1 and R3-2; revision 1c).** The same invariant as ownership, at the two awaits of the running loop. `_processFrame(buffer, now)` (the exported test seam; its signature is unchanged) captures `const loop = _state` at entry and returns at once for no loop, an inactive loop, a loop without a session or a loop latched `endpointOff`, so a frame that arrives when its loop cannot take it is not scored at all. After `await loop.session.score(buffer)` it runs a check, `_loopStale(loop)` (`loop !== _state || !loop.active || loop.endpointOff`), and **discards the frame before any fan-out, store write or POST** when the check fails: no PCM subscriber callback (`onFrame`, `onSpeechStart`, `onSpeechEnd`), no `noteSpeechEvent`, no POST, no write to the speech window and no change to a replacement loop. A score that **rejects** after the loop went stale returns silently; a rejection for the current loop propagates exactly as before (a single uninterrupted loop behaves as it did). Every later use of the module's `_state` in the function is the captured `loop`. `_emitSpeechEvent(loop)` (module-private) takes the issuing loop, and the continuation after its `fetch` writes `loop.endpointOff` on **that loop only**, so an older loop's 503 can never latch a replacement. The Architect's decision at the round-three brake (record in section 18): done structurally inside these two functions, with no change to an exported signature, `PcmTapHandler`, `SpeechMicGuard`, `SpeechMicOwner` or the store's shape, and no source-scan test. The module-level tap state (`_speechActiveForTap`, `_silenceStartAt`) survives a loop change: a pre-existing defect outside UH1's files, recorded in section 17 (UH-F14).

**A stop raised inside a frame's own work ends that frame (review round 4, finding R4-1; revision 1d).** After `stopVoiceActivity()` returns, nothing more happens for a frame that arrived before the stop, **including a stop raised inside that frame's own fan-out or by a store subscriber of its `noteSpeechEvent`**: no later PCM handler, no tap-state change (`_speechActiveForTap`, `_silenceStartAt`), no speech note, no POST. Round 3 checked the loop once, after the score; the callbacks that follow it (the PCM handlers, the speech note's store subscribers) run consumer code that can stop the loop synchronously, so the check is repeated at the boundaries that follow a call-out, through one module-private predicate `_loopStale(loop)` = `loop !== _state || !loop.active || loop.endpointOff` (it replaces round 3's local closure): **(1)** before every handler call in each of the three fan-out loops (`onFrame`, `onSpeechStart`, `onSpeechEnd`), so the later handlers of the frame get nothing; **(2)** after the `onFrame` loop, before the tap-state block; **(3)** after the speech-boundary block, before the threshold block (no `speechStartedAt` write, no emit); **(4)** in `_emitSpeechEvent(loop)`, after `noteSpeechEvent()` and before the POST. A stale frame returns silently. These are the only places: a check at the entry of `_emitSpeechEvent` would be redundant with (3). No exported signature, `PcmTapHandler`, `SpeechMicGuard`, `SpeechMicOwner` or store shape changes. A stop raised by one handler can leave a later speech-to-text consumer that already received `onSpeechStart` without an `onSpeechEnd`; that stranded buffer shares UH-F14's cause and is covered by BF-1032 (#1979), which also clears a flag an earlier, valid frame set.

**`ui/src/audio/speechMicGuard.ts` (new).** The pure part:
```ts
export type SpeechRefusal =
  | { kind: 'hearing_input'; label: string }
  | { kind: 'multichannel'; label: string; channelCount: number }
  | { kind: 'unchecked'; label: string };
export function speechMicVerdict(
  track: { label: string; channelCount: number | null },
  hearing: { status: 'ready' | 'unavailable' | 'error'; inputDevice: string | null },
): SpeechRefusal | null
```
Rules, in order: `status === 'unavailable'` → null (arm). `status === 'error'` → `unchecked`. `ready`: `inputDevice !== null && track.label === inputDevice` → `hearing_input` (exact string equality, as S1 says "equals"); `track.channelCount !== null && track.channelCount >= 2` → `multichannel` (amendment S1-A3: "2 or more"); else null. While hearing answers 200 the rule applies **muted or not** (S1 `:276`).

`speechMicGuard: SpeechMicGuard`: `check(stream)` reads `stream.getAudioTracks?.()[0]`, `label` (empty → `""`), `getSettings?.().channelCount` (absent → null); if `useHearingStore.getState().status` is `'unknown'` it starts `load(controller.signal)` and waits **only until the store's `status` leaves `'unknown'`** (the first accepted answer, good or failed: `useHearingStore.subscribe`) **or 3 s pass** (`AbortController`; the abort on timeout is unchanged), and in either case reads the store's current `status` and `input` afterwards: still `'unknown'` is `error` (`unchecked`), anything else is the verdict's input. It does not wait for a second read the fence asked for (review finding F9). It records `setSpeech({label, channelCount, armed, refusal})` and returns `refusal === null`, unless its owner has gone stale (above). `released(owner)` sets `speech.armed = false` only when `owner` is the slot's owner.

**Exact texts** in `HearingStatus`'s speech line (`data-testid="speech-mic"`; `role="alert"` when refused, plain text otherwise). `<label>` is the track label, or "an unnamed device" when empty:
- armed: **"Speech mic: <label>"**; after `released()`: **"Speech mic: off"**.
- `hearing_input`: **"Speech capture not armed: the speech path opened <label>, which is the hearing input. Choose your speech microphone in the browser's site settings, then reload."**
- `multichannel`: **"Speech capture not armed: the speech path opened <label>, a <n>-channel device. Route your microphone to its own Windows input device, then reload."**
- `unchecked`: **"Speech capture not armed: the speech path opened <label>, and the hearing input could not be checked because the vessel did not answer. Reload to retry."**

**Re-check after a read** (in `hearingLink`, 6h): when a read changes the hearing store's `status` or `input` and the new `status` is `ready`, and `speech.armed` with `speechMicVerdict` now refusing (hearing was enabled by a restart while the tab stayed open), call `stopVoiceActivity()` and record the refusal. A failed read never makes the status `ready`, so it re-checks nothing: an armed path stays armed on no news. That is narrower than the verdict's own `unchecked` rule for `error`; review finding F15 is recorded as a follow-up (section 17), and this paragraph states the behaviour as built.

### 6f. The transcript filter (S1 section 7 S-2)

Move `_isMeaningfulTranscript` (`transformersWorker.ts:56-75`) into a new pure module `ui/src/audio/transcriptFilter.ts` as `export function isMeaningfulTranscript(text: string): boolean`, with the BF-309/BF-315 comment kept, and import it in the worker (the two call sites `:163`, `:170` keep their logic). Extend it by one rule, documented `// AD-1378 S1-H (S-2)`: **strip every bracketed or parenthesised tag (`[...]`, `(...)`) and every music symbol (`♪ ♫ ♬ 🎵 🎶`); if no letter or digit remains, drop.** Kept text is never altered. So: dropped `[Music]`, `(music)`, `♪♪`, `[MUSIC PLAYING]`, `(violin playing)`, `[Music] [Music]`, `♪ (music) ♪`; kept `Ezri, listen.`, `[Music] Ezri, listen.` (speech remains), `A4`. Whisper's fluent hallucinations ("Thank you.") are **not** filtered (S-3 is not claimed; S1 `:270`).

### 6g. The worklet test (S-4, P4)

New `ui/src/audio/__tests__/pcmCaptureWorklet.test.ts`: stub `AudioWorkletProcessor` (a class whose instances get `port = {postMessage: vi.fn()}`) and `registerProcessor` (captures the class) with `vi.stubGlobal`, `vi.resetModules()`, `await import('../pcmCaptureWorklet.js')`, construct the captured class, call `process([[ch0, ch1]])` four times with 128-sample blocks where `ch0[i] = i/1000` and `ch1[i] = -1`; assert the one posted frame (480 samples) equals the first 480 values of `ch0` exactly and contains no `-1`. Second case: a mono input posts the same frame. No source change.

### 6h. The TTS playback signal (S1 item 4 = S2 section 11 item 5) and `hearingLink`

**`voice.ts` (edit, additive):** add to `SpeechEvent` (`:61-86`):
```ts
  /** AD-1378 S2-H (#1935): on a server-path 'start' only, this sentence's expected playing time in ms
   *  (the synthesizer's duration at the profile's rate). Absent when unknown. */
  expected_ms?: number;
```
SEARCH (`voice.ts:804`):
```ts
      audio.addEventListener('play', () => _fire({ type: 'start', agent_id, utterance: synth, source: 'server', utterance_id }));
```
REPLACE:
```ts
      audio.addEventListener('play', () => _fire({
        type: 'start', agent_id, utterance: synth, source: 'server', utterance_id,
        ...(prepared.playMs > 0 ? { expected_ms: prepared.playMs } : {}),
      }));
```
(`prepared` is the function's parameter, non-null on this path, `:776-781`; `playMs` is set at `:736-737`.)

**`ui/src/audio/ttsPlaybackSignal.ts` (new):** `startTtsPlaybackSignal(): { stop(): void; resume(): void }` subscribes `onSpeechEvent` (`voice.ts:92`):
- `start` with a numeric `utterance_id`: post `{"agent_id": e.agent_id ?? null, "utterance_id": String(e.utterance_id), "state": "start", "expected_s": e.expected_ms ? Math.min(600, e.expected_ms / 1000) : null}`. **Every sentence's `start` is posted** (under AD-1071 pipelining each sentence fires its own `start` with the reply's id, `voice.ts:71-79`), so each one renews the lease (amendment S2-A8).
- `end` with `final !== false`, or `dropped`: post `state: "end"` with `expected_s: null`. An `end` with `final === false` posts nothing (more of the reply follows, `:80-84`).
- An event without `utterance_id` posts nothing (it cannot be paired).
- The body has exactly those four keys. A network failure is swallowed (D11: "a failed post is dropped silently"; the server degrades to its lease). **A 404 or 503 answer stops posting until `resume()`** (as `voiceActivity.ts:202-204` stops on 503), so a vessel without S2 is not sent a post per sentence. **`resume()` increments an epoch and each post captures the epoch it was issued under; a 404 or 503 halts only while that epoch is still the current one**, so an old refusal never halts a signal that was already resumed (review finding F10).

**`ui/src/audio/hearingLink.ts` (new):** `startHearingLink(): () => void`, called once by `useHearingLifecycle()` (6d), which `HearingStatus` and `CompactApp` both call. It starts the signal; on every change of `useStore`'s `liveRepairEpoch` or `liveGeneration` calls `signal.resume()`; subscribes `useHearingStore` for the guard re-check (6e); and in UH2 drives the speech hold (7g). It returns a cleanup that undoes all of it.

## 7. Section 2 — UH2 (S2-H)

### 7a. `ui/src/components/profile/lessons/lessonsApi.ts` and `ui/src/store/useLessonsStore.ts` (new)

`lessonsApi.ts` (the `components/<area>/<area>Api.ts` pattern of `artifactApi.ts`, `inputsApi.ts`, `todosApi.ts`): `fetchLessonStatus`, `startLesson(agentId, {thread_id, phrase_label, retention_check})`, `lessonAction(lessonId, 'next-round' | 'skip-retention' | 'end')`, `fetchLessons(agentId)`, `fetchRecordings(agentId)`, `fetchRecordingAudio(recordingId) -> {kind: 'audio', blob} | {kind: 'removed'} | {kind: 'not_found'} | {kind: 'error'}`, `deleteRecordings(ids)`, `fetchProgress(agentId, phraseKey, timeline)`. All through `crewScopeFetch`; validators exported. **The start body is exactly** `{"thread_id", "phrase_label", "retention_check"}` (`extra="forbid"`, `:295`); `phrase_label` is trimmed, 1-60 characters, checked before posting ("A phrase label is 1 to 60 characters.").

`useLessonsStore`: `status` (`'unknown' | 'ready' | 'unavailable' | 'error'`), `enabled`, `agents` (from `/status`), `timelineId`, `lesson` (the snapshot or null), `recordingsEpoch: number`, `load()` (fenced on key `'lesson'`, as 6b), `applyLessonEvent(type, data)` (exported): `lesson_changed` → `observe('lesson')`, apply the payload's fields to `lesson` at once (a new `lesson_id` replaces it; `status: "closed"` keeps it shown as closed), then `load()` for the fields the event lacks (`phrase_label`, `last_measured`); `lesson_recordings_removed` → `recordingsEpoch += 1`. `/status` answering 404 (no S2) → `unavailable`.

**Revision 1c (UH2 round 1, findings 3 and 6).** `applyRead` decides the fence once, for the whole result, before any branch (`liveReadFence.accepts('lesson', issuedAt)`): a `ready` or `unavailable` result the fence refuses changes nothing (not `status`, `enabled`, `agents`, `timelineId`, `lesson` or `stale`) and the read runs again; an accepted one is applied and marked. A failed read (`error`) is no news in either case: it keeps what was reported and marks it stale. A Start or an action is stamped when it is **issued** (`stampAction(): number`, over the fence; components never import the fence) and its answer goes to `applySnapshot(snapshot, issuedAt)`, which applies it only if `accepts('lesson', issuedAt)` (an applied answer is `observe`d: it is newer than any read on its way); a refused answer changes nothing and the status is read again. `LessonStart` and `LessonLive` take the stamp before they post.

**Revision 1d (UH2 round 2, finding 4).** The store's root `timelineId` follows an accepted **open** lesson. `timelineAfter(current, lesson)` returns `lesson.timeline_id` when the lesson is not closed and names one, and `current` otherwise: a closed lesson is history and never rewinds the timeline, and a lesson that names none changes nothing. It applies on both paths that accept a lesson: `applyLessonEvent('lesson_changed', ...)` (from the event's own fields, before the reconciling read) and `applySnapshot` for an accepted answer (a refused answer changes nothing). The tab's cache already drops when `timelineId` changes (7c), so a newly reported open lesson of another timeline drops the previous timeline's figures at once, even when the reconciling read fails; the next accepted read is the authority.

### 7b. `AgentProfilePanel.tsx` (edit: the tab)

- `type ProfileTab` (`:21`) gains `| 'lessons'`; `TAB_LABELS` (`:23-31`) gains `{ key: 'lessons', label: 'Lessons' }` after `self_image`.
- After `visibleTabs` (`:372-376`) is computed, filter: `const lessonsVisible = isCrew && !isGroupSurface && !!agentId && lessonAgentIds.includes(agentId);` and drop `lessons` when false, where `lessonAgentIds = useLessonsStore(s => s.enabled ? s.agents.map(a => a.agent_id) : [])` (a stable selector: select `s.agents` and `s.enabled`, derive outside).
- One effect: when the panel has a crew `agentId`, `useLessonsStore.getState().load()` on `[agentId, isCrew, connected, liveGeneration, liveRepairEpoch]` (all already read at `:105-107`, `:359`).
- After the `self_image` line (`:755-757`): `{effectiveTab === 'lessons' && lessonsVisible && <ProfileLessonsTab agentId={agentId} threadId={artifactThreadId ?? null} callsign={callsign} />}` (`artifactThreadId` is the profile chat's thread, `:332-334`).
Nothing else in the file changes; the tab buttons keep their style (`:690-716`).

### 7c. `ProfileLessonsTab.tsx` and `lessons/LessonStart.tsx` (new)

`ProfileLessonsTab` loads `fetchLessons`, `fetchRecordings` and the progress calls on mount and on `[connected, liveGeneration, liveRepairEpoch, recordingsEpoch, lesson?.status, timelineId]`, and lays out, top to bottom: the paused banner (7d), Start or the live panel, Recordings, Progress.

**Muted** for the tab is the first link of this chain that decides, each on its own (revision 1c, finding 1): (1) the hearing store's entry for her, when the store is `ready`, has her **and the entry's `muteKnown` is true** (a listening-only event creates an entry whose mute state nothing has reported): `entry.muted`; (2) otherwise the `/status` entry for her, if there is one: `hearing === 'muted'` (an entry that says `on` beats a lesson's `paused`); (3) otherwise, **only while her lesson is open**, `lesson.paused === 'hearing_muted'`; otherwise not muted. A closed lesson's `paused` never counts. (The hearing store follows `hearing_mute_changed` live, so it wins when it knows.)

**What the tab has read belongs to a timeline (revision 1c, findings 8 and 9).** The cached reads record the timeline id (the lessons store's `timelineId`) they were read under; when that id changes the cache is dropped at once and the tab reads again (a read of the old timeline is aborted and ignored); a part whose read fails keeps what it had **only if it was read under the same timeline**; the current table renders only series whose `crew` is `'current'` and, when both ids are known, whose `timeline_id` equals the store's. A start check is kept with the id of the lesson that produced it (`onStartCheck({ lessonId, check })`) and is shown only while the open lesson's id equals it; it is cleared when that lesson closes.

`LessonStart` (shown when no lesson is open, or the open one has closed):
- `<label>` "Phrase" + `<input list="lesson-recent-labels" maxLength={60}>`, the `<datalist>` from decision 3; `<label>` + checkbox **"Check retention first"**, checked by default.
- **Start lesson** button. Disabled when: muted; no `threadId` (then the text **"Open a chat with <callsign> first: the lesson runs in that conversation."**); a lesson is open for another agent (**"A lesson is open with <its callsign>."**); a post is in flight.
- **While muted:** the text **"Hearing is muted for <callsign>. Unmute it to start a lesson."** (S2 `:308`, verbatim) with the Captain's control beside it: `LessonMuteControl` (exported from `LessonLive.tsx`), which wraps `HearingMuteButton` with `fallback={{ callsign, muted: true }}` and `onSettled` = the lessons store's `load()`. The tab never unmutes on its own. **Revision 1c (finding 2):** wherever the tab says muted, in this row and in the paused banner (7d), the Captain has a working Mute/Unmute control whichever link of the chain above decided. `HearingMuteButton` takes two optional props: `fallback` (`{ callsign, muted }`: it stands in for an entry that is missing or whose mute state nothing has reported) and `onSettled` (runs after the action and the read that follows it); without them nothing changes. A click goes through the hearing store's `mute`/`unmute` (the POST), never an optimistic flip; the store's refusal text for her (`notice[agentId]`) is shown beside the control as `role="alert"` when no hearing row exists to show it (`HearingStatus` shows it otherwise, so it is never said twice); after the action settles the lessons status is read again, so the fallback state follows the server.
- Answers: 200 → the store takes the snapshot; the `start_check` banner: `ok` → a green-bordered note **"Start check: no findings."**; else amber with each finding verbatim. 409 `hearing_muted` → `errorMessage(body)` verbatim (fallback: the code). 409 `lesson_in_progress` → **"A lesson is already open."** and `load()`. 422 `thread_not_with_agent` → **"That conversation is not with <callsign>."**; `not_enabled_for_agent` → **"Lessons are not enabled for <callsign>."**; `bad_label` → **"The vessel refused the label."**; 503 `lessons_unavailable` → **"Lessons are not available on this vessel."**; network → "Could not reach the vessel."

### 7d. `lessons/LessonLive.tsx` (new) and the paused banner

For the open lesson of this agent: the heading **"<callsign>, playing a synthesizer voice: lesson <local date>, <phrase label>"** (D17's heading, `:114`, `:176`); **State**, **Round**, and **Next** from this pinned map (state → text; `<c>` is the callsign):

| state | Next |
|---|---|
| `retention_check` | "Retention check: <c> plays the phrase from memory first. You can skip it." |
| `awaiting_phrase` | "Your turn: play the phrase while <c> listens." |
| `awaiting_attempt` | "<c> plays the phrase back." |
| `awaiting_model` | "Your turn: play the correction while <c> listens." |
| `awaiting_retry` | "<c> plays the phrase again, with your correction." |
| `closed` | "The lesson has ended." |

An unknown state shows the raw state name and no Next. **Last measured:** from `last_measured` (`round`, `beat`, `stats.note_errors`, `stats.median_abs_onset_ms`) as "Round N, <beat>: note errors <n>, median onset error <ms> ms"; null → "Nothing measured yet."; figures are printed as given, never rounded up or described.
**"Listening and recording"** (`role="status"`) whenever the hearing store's entry for the lesson's agent has `listening: true`.
**Paused banner** above everything: **"Paused: hearing is muted. Nothing is listened to or recorded until you unmute."** (`:309`, verbatim) whenever the lesson's agent is muted (the 7c rule), with `LessonMuteControl` (7c; the banner takes the callsign for it).
**Buttons:** "Skip retention check" (only in `retention_check`), "Next round", "End lesson"; all usable while paused (D20); each takes the store's stamp (7a), posts and applies the 200 snapshot if no newer event arrived meanwhile; 404 `lesson_not_found` or 409 `not_allowed_now` → the code's sentence ("That lesson is no longer open." / "Not possible at this step.") and `load()`.

### 7e. `lessons/LessonRecordings.tsx` (new)

Groups from `fetchRecordings(agentId)`: **this crew's lessons** first (`crew === "current"`), heading per lesson "<local date>, <phrase label>"; earlier crews' groups are rendered in 7f's section, by the same row component.
Each row: the server `label` verbatim, "round N", the beat, `seconds` (one decimal) and size (KB), and the status: kept → nothing more; `removed` → `removed_note` verbatim when present, else **"removed by the Captain on <local date of removed_by_captain_at>"**; `pending_unlink` → the same plus " (the file is deleted at the next check)". Removed rows have no Play and no checkbox.
**Play** (decision 4): one shared `<audio controls>` with `aria-label="Recording: <label>, round N"`; a 410 marks that row removed at once and reloads; 404 → "Recording not found."; network → "Could not fetch the recording."
**Delete:** a checkbox per kept row (`aria-label="Select <label>, round N, <beat>"`); **"Delete selected (N)"** (disabled at 0; at more than 50: **"Select at most 50 at a time."** and disabled). It opens an inline confirmation (`role="alertdialog"`, `aria-labelledby` its heading) with the text, exactly: **"Delete N recording(s)? The audio is deleted. The lesson record keeps the figures and will say 'removed by the Captain on <today's local date>'."** and buttons **Delete** and **Cancel**; focus moves to Cancel on open; on close by Cancel or Escape it returns to "Delete selected"; after a **successful** deletion the selection is empty and that button is disabled, so focus moves to the results status (`data-testid="delete-results"`, revision 1c, decided by the orchestrator after the first review of UH2: a disabled button cannot take focus); Escape cancels. The Delete button of the dialog is disabled whenever the chosen count is 0 or above 50 and `confirmDelete` itself refuses to post in either case (revision 1c, review finding 7); what is posted is the set the dialog's text names at the moment of the click; the live count drives the dialog (a reload that leaves nothing chosen closes it, with focus on the results status if one is shown, otherwise nowhere in particular). The tab's one shared `player` (`useRecordingPlayer`) is a **required** prop of `LessonRecordings` and of `LessonProgress`'s embedded lists: neither brings a standalone player of its own, and neither takes an `agentId` (revision 1c, a size finding). Delete posts `{"recording_ids": [...], "confirmed": true}` (exactly these keys). 200 → per-id outcomes shown ("removed", "already removed", "removed; the file is deleted at the next check", "not found"), selection cleared, reload. **403** `lesson_delete_requires_crew_scope_token` → **"Deleting recordings is a Captain order: set a crew-scope token first (the same token that stops an agent), then open the HXI with it."**; 403 `crew_scope_token_unavailable` → **"The crew-scope token cannot be read on the vessel, so nothing can be deleted."**; 401 → **"The token in this page's address was refused."**; 422 → "The vessel refused the request." (A missing HXI stop UI means there is no existing wording to copy; A3.)

### 7f. `lessons/LessonProgress.tsx` (new)

Phrase keys and labels from the lessons list (decision 3). Per phrase: `fetchProgress(agentId, key, 'current')` renders this crew's table: columns Date, First-attempt note errors, First-attempt median onset (ms), Retention note errors, Rounds, Clean retries, and a "After a stasis: figures not adjusted" mark on `stasis_before` rows; a null value is "—". Under it: "Note errors: <direction>", "Median onset error: <direction>", "Retention note errors: <direction>", each word as the server gives it (`fell`, `rose`, `unchanged`, `insufficient`), **all in the same neutral colour**; then the server's `caveat` **verbatim**. No colour, icon or word praises a direction.
**Earlier crews' lessons** (D21, `:118`): `fetchProgress(agentId, key, 'all')`, keep only series whose `crew` is not `"current"`, under the heading **"Earlier crews' lessons (records, not her memories)"**; each series separately, its rows labelled **"<callsign> of an earlier crew"** (or "not attributed" for `crew === "not_attributed"`), with its own direction words and caveat, followed by that crew's recording groups from 7e (playable and deletable alike). They never enter this crew's table.

### 7g. The speech deferral (S2 section 11 item 6; decision 5b; revision 1c)

**`ui/src/audio/speechHold.ts` (new, importless; revision 1c)** owns the hold state, so that a partial mock of `voice` can never break the link again:
```ts
/** AD-1378 S2-H (#1935): while a hearing capture is listening, new utterances wait in the queue
 *  (never dropped). Bounded: a hold that is not released ends itself after SPEECH_HOLD_MAX_MS
 *  (hearing caps a listen at 60 s, S1 4a) and says so. */
export const SPEECH_HOLD_MAX_MS = 65_000;
export function setSpeechPlaybackHold(held: boolean): void   // holding while held keeps the first timer
export function renewSpeechPlaybackHold(): void              // takes a hold, or restarts the max of the live one
export function isSpeechPlaybackHeld(): boolean
export function speechHoldReleased(): Promise<void> | null   // the live hold's release promise, or null
export function _resetSpeechHoldForTests(): void
```
Internally `{released: Promise<void>; release(): void; timer} | null`. `renewSpeechPlaybackHold()` keeps the same `released` promise (waiters keep waiting) and restarts the 65 s timer; `setSpeechPlaybackHold(true)` keeps its "does not extend" behaviour.

**`voice.ts` (edit):** it re-exports `SPEECH_HOLD_MAX_MS`, `setSpeechPlaybackHold`, `isSpeechPlaybackHeld` and `_resetSpeechHoldForTests` from `./speechHold` (the four names that existed before revision 1c; `renewSpeechPlaybackHold` and `speechHoldReleased` are imported from `./speechHold` where used). In `_drainSpeechQueue` (`:444-447`), SEARCH:
```ts
    for (;;) {
      if (state.abandoned) return;
      const entry = state.entries[0];
```
REPLACE:
```ts
    for (;;) {
      if (state.abandoned) return;
      // AD-1378 S2-H: hold before dispatch, so a held entry is still unstarted (flushable, droppable
      // by barge-in) and no join timer runs. Not held: no await, so the idle-queue path stays synchronous.
      const held = speechHoldReleased();
      if (held !== null) { await held; continue; }
      const entry = state.entries[0];
```
The max timer logs `console.warn('[voice] AD-1378: speech hold released after 65 s without a listening:false')`.

**Revision 1c (Architect, 2026-11-29; UH2 round 1, findings 4 and 5).** The hold has two gates. (1) **Dispatch**, as above: an unstarted entry waits in the queue. (2) **First sound:** an utterance dispatched before the hold began does not make its first sound while held. `_awaitFirstSoundGate(utterance_id)` (a `Promise<boolean>` in revision 1c; **since revision 1e a `Promise<void>` that only waits**) is awaited, only while held (the no-hold path gains no await), at the three sites where a first sound follows an await: before the browser fallback after the status probe in `_playNow`; at the top of `_playPreparedSpeech` for an utterance's **first** sentence (before both `audio.play()` and the `prepared === null` fallback; a new `first` parameter, true from `_synthesizeAndPlay` and for `index === 0` of the pipelined queue; the function returns `Promise<boolean>`, `false` meaning cancelled at the gate with the prepared audio discarded); and before the fallback of a first `play()` that was rejected before any `'play'` event. While gated, the entry's join timer (GUARD 2) is suspended (a per-entry join control with `suspend()` and `resume()`, registered by `_awaitEntry` and keyed by the entry id); on release it is re-armed for a **full** `SPEECH_JOIN_TIMEOUT_MS`. A barge-in (`stopSpeaking`), a newer dispatch (the takeover in `_playNow`) and `_resetTtsStatusForTests` wake the gate at once: the entry fires `dropped` (`cancelled-before-audio`) and its prepared audio is discarded. An utterance whose first sound has started is never stopped or paused by a hold, and its later sentences are not held. `flushSpeechQueue` still skips the dispatched entry (a gated entry is the in-flight entry). A gated utterance records no `bf918:first-audio` measure. Not gated: the synchronous fast paths, the catch fallback, the no-engine `'end'`, viseme injection, `_notePlaying`.

**Revision 1d (Architect, 2026-11-29; UH2 round 2, findings 1, 2, 3 and 5).** *First sound, amended (and again by revision 1f).* A server sentence has made its first sound only when a synchronous read of its element shows it is not paused and its `currentTime` is above 0; **no media event is proof of onset** (revision 1f, section 22: a queued `'playing'` can follow `pause()` or a re-play while the clock is still 0). Before that it is **pending**: `play()` has been called and nothing is audible. A pending first sentence may be paused without breaking the rule that a hold never pauses sounding speech. *The hook.* `speechHold.ts` exports `onSpeechHoldTaken(listener)`: one listener slot (registering again replaces it), called only when a hold is created and never on a renewal, after the hold is set, inside a `try`/`catch` that warns (`'[voice] AD-1378: the speech-hold taken listener failed; the hold stands'`) so a failing listener never stops the hold being taken. `voice.ts` registers it once at module load and does not re-export it. *The held-pause.* `_playPreparedSpeech` registers `_pendingFirstSound` for a `first` sentence right after it calls `audio.play()`; the registration is cleared at settlement and when a hold reads the media clock above 0 on an element that is not paused, and never at `'playing'` (revision 1f). The hook runs it: if the sentence is not settled, the gate does not already own it, it is still the active utterance and element, `!audio.paused` and `audio.currentTime === 0`, it sets `gateOwned`, calls `audio.pause()` (counted in `pauseOwed`) and enters `_awaitFirstSoundGate`. When the gate answers: lost ownership discards the preparation and settles (an `end` if its `start` was emitted, otherwise nothing was emitted and `onUnsounded` runs); a pass with the element failed while held settles with an `end`; a healthy pass clears `gateOwned` and re-plays with a new attempt number, keeping the registration so that a second listen before `'playing'` holds it again. *Events while the gate owns a sentence* (held-paused, or waiting at the third gate after a refused first `play()`): `'pause'` is ignored (the gate's own: one per `pauseOwed`); `'error'` and `'ended'` are recorded in `gateFailed` and not settled; a `play()` rejection is ignored when its attempt is superseded or the gate owns it; a re-play's `'play'` emits no second `start`; a re-play that is refused after its `start` ends the utterance with one `end` and a warning. *Terminal rule.* Every utterance ends with exactly one terminal, an `end` if and only if it emitted `start`, otherwise `dropped`, and no `start` follows a settlement. It is scoped to the gate-owned paths: the non-gated `_finish` semantics are unchanged. *Ownership recheck (finding 1).* After every await on the gate the caller rechecks `_activeUtteranceId` as the last statement before its side effect (a re-play, a browser fallback, an `end`, the first `play()`), with nothing awaited in between. The sites are the status probe in `_playNow`, the top of `_playPreparedSpeech`, the held-pause continuation, the refused-first-`play()` fallback and the single-call path. *No added microtask (finding 5).* `_playPreparedSpeech` takes `onUnsounded?: () => void`, called synchronously on every exit of a first sentence that emitted nothing. The pipelined callback passes it for `index === 0` only (it sets `gateCancelled`, and `played === 0 || gateCancelled` fires `dropped`) and returns the play promise unwrapped for every index, so a sentence boundary costs the same 3 microtask turns as before the gate; `_wakeFirstSoundGates` returns at once when no gate waits. *Stated limits.* (1) While held-paused the sentence's `start` stays standing, and nothing is retracted: CrewVRM's mouth stays still (it is clocked on the element, BF-931), the push-to-talk gate stays closed and its 45 s watchdog self-heals (`ProfileChatTab.tsx:286`), and `ttsPlaybackSignal` has posted `start` with a lease bounded by `expected_s`. The window is rare, because the hold must be taken during the attachment load; the vessel-side `/api/audio/tts-playback` consumer is not in this branch. (2) **The browser engine's onset after `speechSynthesis.speak()` is not gated**: the browser path decides synchronously right before `speak()`, and Web Speech has no pre-onset hold that keeps content (`cancel()` drops it). Both are recorded in section 17.
**Revision 1e (Architect, 2026-11-30; UH2 round 3, findings F1 and F2; section 21).** *The gate only waits.* `_awaitFirstSoundGate(utterance_id)` returns `Promise<void>` and decides nothing. The decision is a private, synchronous, never-cached `_firstSoundClearance(utterance_id): 'go' | 'wait' | 'lost'` (`'lost'` when the utterance is no longer the active one; otherwise `'wait'` while the hold is live; otherwise `'go'`), read in the same synchronous turn as the first-sound side effect at every site: the status probe in `_playNow`, the top of `_playPreparedSpeech`, the held-pause step and the refused-first-`play()` step. On `'wait'` the gate is entered again, and the sentence stays gate-owned (`gateOwned` true) until `'go'` or `'lost'`. *The invariant:* a first-sound side effect (`play()`, `speak()`, or a terminal settled by the gate) runs only in the same synchronous turn as a clearance read; no decision about the hold or ownership crosses an `await` or a `.then`. The ownership recheck of revision 1d is subsumed: the clearance read is the recheck. *Settlement invalidates (F2).* `settleUnsounded` does `attempt += 1` before `_finish`, so a late rejection of an earlier `play()` produces nothing. With no hold, the dispatch is unchanged: one status request, zero gate calls and zero clearance calls. Stated limits are unchanged.
**`hearingLink`** (6h) tracks the **set of live listen identities**: the key is `` `${agent_id}\u0000${listen_id ?? ''}` `` for each agent with `listening: true` (a null `listen_id`, possible only on a GET entry, is keyed per agent), computed for the new and the previous state on every change. A new identity (in the new set, not the previous one) calls `renewSpeechPlaybackHold()`: each listen gets its own 65 s bound, and a repeated identity renews nothing. Otherwise a set that became empty calls `setSpeechPlaybackHold(false)`; any other change is inert. At start a non-empty set calls `renewSpeechPlaybackHold()` and an empty one `setSpeechPlaybackHold(false)`. Cleanup calls `setSpeechPlaybackHold(false)`. The hold only delays her speech; nothing is dropped except by a barge-in or a takeover, which already drop it. After a stop that cancels a gated entry, an entry spoken next is dispatched as soon as the hold releases (nothing waits on the join timeout). Tests: the Architect's 23 properties, named `p01_...` to `p23_...` (with `p15b_`), and seven more (`x01_...` to `x07_...`), in `voice.speechHold.test.tsx` (section 9). Revision 1d adds properties 24 to 35 there (`p24a_` to `p35_`, with `p08b_` to `p08d_` (`p08d_` is rewritten by revision 1f), `p09b_`, `p26a_` to `p26d_` and `p27a_` to `p27e_`) and the sweep cases `s01_` to `s04_` and `s06_`, on a `FakeAudio` that models the HTML media element, and `voice.hops.test.ts` (the 3 and 3 microtask turns at a sentence boundary, and the hook).

## 8. Accessibility (the Captain's privacy controls)

| Element | Rule | Test |
|---|---|---|
| `HearingStatus` | container `role="region"`, `aria-label="Hearing"` | `getByRole('region', {name: 'Hearing'})` |
| On/muted text | `aria-live="polite"`, `aria-atomic="true"` | attribute asserted; text changes on the event |
| Listening indicator | `role="status"`, `aria-live="polite"`, `aria-atomic="true"`; text, not colour alone ("LISTENING: Ezri, input …") | `getByRole('status', {name: /listening/i})` appears on the event, disappears on `false` |
| Mute button | real `<button>`, `aria-label` with the callsign, `aria-pressed`, `aria-busy` while pending, never `disabled`, keyboard-operable | `getByRole('button', {name: 'Mute hearing for Ezri'})`; Enter key posts; not disabled while pending |
| Notices, guard refusal, Start errors | `role="alert"` | `getByRole('alert')` text |
| Paused banner | `role="status"`, `aria-live="polite"` | attribute asserted |
| Start form | `<label>` for both inputs; Start's `aria-describedby` points at the muted sentence when disabled | `getByLabelText('Phrase')`, `getByLabelText('Check retention first')` checked |
| Delete confirmation | `role="alertdialog"`, labelled; focus to Cancel on open; on close by Cancel or Escape back to "Delete selected"; after a successful deletion (the button is disabled with nothing selected) to the results status; Escape cancels | focus assertions with `document.activeElement` |
| Audio | `controls`, `aria-label` naming the recording | attribute asserted |

Choice: `polite`, not `assertive`, for the indicator and the banner: both toggle on every beat of a lesson, and an assertive region would talk over the Captain's own reading each time; failures are `role="alert"`.

## 9. Tests (vitest, jsdom; every file new unless marked)

**UH1**
- `src/utils/__tests__/crewScopeFetch.test.ts`: `sends_bearer_from_page_token`, `merges_headers_on_post`, `no_header_without_token`, `errorCode_reads_string_and_object_detail`, `errorMessage_reads_detail_message`, `readJson_null_on_non_json`.
- `src/store/__tests__/useHearingStore.test.ts`: `load_ready_from_get`, `load_404_is_unavailable`, `load_503_hearing_unavailable_is_unavailable`, `load_network_error_keeps_last_state_stale`, `invalid_body_is_not_understood`, `mute_changed_event_updates_state`, `listening_false_for_older_listen_is_ignored`, `event_for_unknown_agent_loads`, `invalid_event_triggers_load`, `load_overtaken_by_event_keeps_event_state_and_rereads` (fence), `mute_state_changes_only_on_server_answer` (state unchanged while the POST is pending), `mute_200_applies_answer_then_reloads`, `useStore_handleEvent_delegates_hearing_events` (through `useStore.getState().handleEvent(frame(...))` after `installSnapshot()`).
- `src/components/perception/__tests__/HearingStatus.test.tsx`: `renders_on_state_from_get`, `renders_muted_with_time`, `profile_missing_text`, `hidden_on_503_hearing_unavailable`, `follows_mute_changed_event`, `button_posts_mute_route` / `button_posts_unmute_route` (URL and method), `mute_not_durable_message`, `mute_store_write_failed_message`, `profile_not_found_message`, `button_never_disabled_while_pending`, `listening_indicator_on_and_off_from_event`, `listening_indicator_from_get_on_load`, `reconciles_on_reconnect` (bump `liveRepairEpoch` via a new `state_snapshot` frame; the GET runs again and its listening state replaces the stale one), `stacks_below_camera_indicator` (offset 36 when `useCameraStore.active`), `a11y_roles_and_live_regions` (section 8 rows 1-5), `speech_line_shown_while_hearing_unavailable`.
- `src/audio/__tests__/speechMicGuard.test.ts`: `arms_when_hearing_unavailable`, `refuses_label_equal_to_input_device`, `refuses_label_equal_even_when_muted`, `refuses_two_channels`, `arms_label_differs_mono`, `clip_input_compares_channels_only`, `unchecked_when_get_fails`, `unchecked_on_3s_timeout` (fake timers), `refusal_texts_exact` (all three, and "an unnamed device"), `recheck_after_load_stops_voice_activity`.
- `src/audio/__tests__/voiceActivity.guard.test.ts`: `guard_refusal_stops_tracks_and_does_not_arm` (stubbed track with `label` and `getSettings`), `guard_absent_unchanged`, `released_called_on_stop`. **Extended, unchanged in behaviour:** `voiceActivity.test.ts` passes as is.
- `src/audio/__tests__/transcriptFilter.test.ts`: `it.each` dropped: `[Music]`, `(music)`, `♪♪`, `[MUSIC PLAYING]`, `(violin playing)`, `[Music] [Music]`, `♪ (music) ♪`, `[BLANK_AUDIO]`, `>>`, `""`; kept: `Ezri, listen.`, `[Music] Ezri, listen.`, `A4`.
- **Extended:** `src/__tests__/transformersStt.bf301.test.tsx`: one case in the "actual worker module" describe (`:630`), modelled on `:687-709`: the ASR returns `{text: '[Music] [Music]'}`; the marker never reaches a consumer: the worker settles the job with its **empty final transcript**, so the transcript replies are `['']` and the scoped listener's calls are exactly `[['']]` (as the silence cases of that describe do; the listener is called, with the empty final) (the worker uses the extracted filter).
- `src/audio/__tests__/pcmCaptureWorklet.test.ts`: `two_channel_input_forwards_channel_0_unchanged`, `mono_input_forwards_frame`.
- `src/audio/__tests__/ttsPlaybackSignal.test.ts`: `posts_start_with_expected_s`, `posts_end_on_final_end`, `no_post_on_nonfinal_end`, `posts_end_on_dropped`, `body_has_exactly_four_keys`, `no_post_without_utterance_id`, `failed_post_is_silent`, `stops_after_503_until_resume`, `stops_after_404_until_resume`.
- `src/audio/__tests__/voice.expectedMs.test.tsx`: `server_start_carries_expected_ms` (copy `voice.serverTts.test.tsx`'s `FakeAudio`, `:23`, with `duration_ms: 1000`), `zero_duration_start_has_no_expected_ms`, `browser_start_has_no_expected_ms`.
- **Revision 1a additions (the first review of UH1).** Store (`useHearingStore.test.ts`): `a_mute_answer_older_than_a_newer_unmute_event_is_not_applied`, `a_read_begun_while_the_post_was_in_flight_does_not_overwrite_its_answer`, `a_mute_answer_and_its_equal_event_end_in_one_state` (both orders), `a_mute_answer_makes_the_mute_state_known`, `a_null_changed_at_in_an_answer_is_authoritative`, `an_unavailable_read_overtaken_by_a_listening_event_keeps_it_and_rereads`, `an_unavailable_read_no_event_overtook_still_clears_the_agents_and_notices`, `a_listening_event_for_an_unseen_agent_invents_no_mute_state`, `a_mute_event_for_an_unseen_agent_makes_the_mute_state_known`, `a_notice_the_new_state_disproves_is_cleared` (`it.each` over the notices), `a_read_that_failed_or_was_overtaken_disproves_no_notice`, `the_pending_text_follows_the_request_not_the_server_state`, `with_two_posts_in_flight_the_latest_direction_shows_until_the_last_settles`. Status (`HearingStatus.test.tsx`): the unknown mute state (text, `data-muted="unknown"`, no `aria-pressed`), the pending text, the notice cleared by the new state, `the_top_corners_start_below_the_navigation_band`. Audio and compact root: `voiceActivity.startup.test.ts` (a stop during each wait releases everything and arms nothing; a hearing refusal during the worklet load leaves no active loop; a second start while one is pending joins it; start, stop, start ends with one loop and no leaked track), a `useHearingLifecycle` / `CompactApp` test (the compact root reads hearing on mount and after a repair, stops speech when hearing now names its device, posts the TTS signal), `speechMicGuard.test.ts` (`a_valid_answer_at_1s_is_used_when_a_second_read_is_still_pending`; `unchecked_on_3s_timeout` stays), `ttsPlaybackSignal.test.ts` (`an_older_refusal_does_not_halt_a_resumed_signal`).
- **Revision 1b additions (the second review of UH1).** `voiceActivity.ownership.test.tsx` (new, through the real `startVoiceActivity`, `stopVoiceActivity`, `speechMicGuard`, `useHearingStore` and `startHearingLink`): `its_late_release_does_not_clear_the_newer_published_slot`, `a_check_that_returns_after_it_was_cancelled_publishes_nothing` (asserts the sequence of slot changes, not only the end state), `two_checks_sharing_the_first_snapshot_publish_only_the_current_one`, `a_hearing_snapshot_naming_the_newer_microphone_stops_the_newer_loop`, `a_running_loops_stop_leaves_a_slot_a_newer_check_published`, and the guard `releases_the_stream_locally_and_never_calls_released`. `speechMicGuard.test.ts`: `a_stale_check_publishes_nothing_whichever_order` (the stale check asked first and last), `a_check_whose_owner_goes_stale_while_it_waits_publishes_nothing`, `a_release_clears_only_the_slot_its_owner_published`, `a_check_without_an_owner_still_publishes_and_a_release_without_one_still_clears`. `voiceActivity.startup.test.ts`: `start_stop_start_with_the_real_guard_leaves_the_newer_slot_published_and_armed` (the guardless overlap test could not discriminate this). `useHearingStore.test.ts`: the notice rows carry the entry's `problem` (`no_profile_for_the_unmute` with `{muted: false, problem: 'profile_missing'}` cleared; `no_profile_for_the_unmute_and_still_muted_without_a_profile` with `{muted: true, problem: 'profile_missing'}` survives; `no_profile_for_the_unmute_and_the_profile_is_back` with `{muted: true, problem: null}` cleared; these replace `no_profile_for_the_unmute_and_still_muted`, which pinned the defect), and the 404-unmute reload row reloads `hearingStateMutedMissing`. `HearingStatus.test.tsx`: `the_no_profile_notice_is_gone_once_an_accepted_snapshot_has_a_profile_though_still_muted`. `voiceActivity.guard.test.ts`: `check` is called with `(stream, { current })`.
- **Revision 1c additions (the third review of UH1).** `voiceActivity.inflight.test.tsx` (new; through the real `startVoiceActivity`, `stopVoiceActivity`, `_processFrame` and the PCM subscribers; deferred promises, no sleeps). A frame whose score is pending when its loop stops: `delivers_nothing_when_the_score_resolves_low_and_nothing_is_thrown`, `delivers_nothing_and_writes_no_speech_window_when_the_score_resolves_high`, `leaves_a_replacement_loop_untouched_when_the_older_score_resolves_high`, `is_not_delivered_when_its_loop_was_latched_off_while_the_score_was_pending`, `is_not_delivered_when_a_different_loop_is_current_even_if_its_own_flag_still_says_active`, `is_not_delivered_when_its_loop_is_no_longer_active`, `causes_no_speech_event_store_write_and_no_post_when_its_score_resolves_after_the_stop`, `returns_silently_when_its_score_rejects_after_the_stop`, `leaves_a_replacement_loop_untouched_when_the_older_score_rejects`, and the two that pin the unchanged behaviour, `still_rejects_when_the_score_of_the_current_loop_rejects` and `still_delivers_and_fires_the_speech_events_when_its_loop_is_current`. A frame that arrives when its loop cannot take it: `is_not_scored_and_delivers_nothing_when_it_arrives_after_the_stop`, `is_not_scored_and_delivers_nothing_when_its_installed_loop_is_no_longer_active` (an installed loop marked inactive while `_state` still points at it: after a stop `_state` is null and the first guard returns, so only this case reaches the `active` guard), `is_not_scored_and_delivers_nothing_when_it_arrives_after_the_503_latch` and `is_scored_when_its_loop_is_current_active_and_not_latched`. A voice-activity answer that arrives after its loop changed: `a_stale_503_does_not_latch_the_replacement_loop`, `a_503_for_the_current_loop_still_latches_it`, `a_503_after_the_loop_stopped_with_no_replacement_throws_nothing`. Through the real scoped speech-to-text consumer: `is_not_given_a_retired_microphones_frame_in_its_next_worker_job`. `voiceActivity.startup.test.ts`: `an_older_startups_end_does_not_forget_the_newer_pending_startup`, `a_stopped_loops_tick_timer_is_cleared_so_a_replacement_has_exactly_one` and `a_stopped_loops_worklet_handler_is_detached_so_a_replacement_never_receives_its_frames` (regression guards on guards that already existed: they pass on the round-3 candidate too). **The sweep (the Architect's closure condition for the family):** every `await`, promise continuation, timer callback, worklet `onmessage` and store-subscription callback in `voiceActivity.ts`, `speechMicGuard.ts`, `hearingLink.ts`, `useHearingStore.ts`, `HearingMuteButton.tsx`, `HearingStatus.tsx` and the arming effects of `App.tsx` and `CompactApp.tsx` is listed with the identity its continuation is bound to, a flip test and the mutation that removes its guard (the Builder's table, kept at `runs\uh1-r3-sweep.md`).
- **Revision 1d additions (the fourth review of UH1).** `voiceActivity.fanout.test.tsx` (new; through the real `startVoiceActivity`, `stopVoiceActivity`, `_processFrame`, `subscribePcm` and `usePerceptionModeStore`; no sleeps). A PCM subscriber that stops the loop (and, in the second form, starts a replacement from the same handler): in its `onFrame`, `gives_the_later_subscribers_nothing_and_leaves_no_note_and_no_post`; in its `onSpeechStart`, `gives_the_later_subscribers_no_start_and_leaves_no_note_and_no_post` and `ends_the_frame_before_the_threshold_block_when_it_is_the_last_subscriber`; in its `onSpeechEnd`, `gives_the_later_subscribers_no_end` and `leaves_the_speech_window_of_its_stopped_loop_as_it_was_when_it_is_the_last_subscriber`. A frame stopped inside its `onFrame` fan-out: `does_not_mark_the_speech_as_active_for_the_next_loop` and `does_not_start_the_silence_clock_for_the_next_loop` (observed through the next loop's deliveries, not private state). A store subscriber of the speech note that stops the loop: `has_seen_the_note_and_leaves_no_post`. The `replace` form asserts the replacement loop's `speechStartedAt`, `endpointOff`, subscribers and POSTs are untouched by the old frame, and that it then notes and POSTs normally. Two regression guards for the sweep's re-entry claim at the guard's release call-out (they pass on the 1c code too): `a_release_that_stops_the_loop_again_leaves_it_stopped_and_throws_nothing`, `a_release_that_starts_a_new_loop_does_not_lose_it_when_the_stop_ends`. The sweep, with its two row groups (continuations; outbound synchronous call-outs), is kept at `runs\uh1-r4-sweep.md`. `voiceActivity.inflight.test.tsx` loses its unused `posts` declaration.

**UH2**
- `src/store/__tests__/useLessonsStore.test.ts`: `status_404_is_unavailable`, `lesson_changed_applies_then_reloads`, `new_lesson_id_replaces_snapshot`, `recordings_removed_bumps_epoch`, `load_overtaken_by_event_is_discarded`, `useStore_delegates_lesson_events`.
- `src/components/profile/__tests__/ProfileLessonsTab.test.tsx`: `tab_visible_only_when_status_lists_agent`, `tab_hidden_on_group_surface`, `tab_hidden_when_disabled`, `start_disabled_while_muted_with_text_and_button`, `start_enabled_on_unmute_event`, `start_body_exact`, `label_length_checked`, `recent_labels_from_current_crew_only`, `no_thread_disables_start`, `start_409_hearing_muted_verbatim`, `start_check_green_and_amber`, `paused_banner_from_snapshot`, `paused_banner_from_hearing_mute_changed`, `paused_banner_clears_on_unmute_event`, `live_panel_next_text_per_state` (`it.each` over the six), `listening_and_recording_from_event`, `buttons_usable_while_paused`, `reconciles_on_reconnect` (snapshot and live parity: state set by an event, then a `state_snapshot` frame, the GET's snapshot is shown), `heading_says_synthesizer_voice`.
- `src/components/profile/__tests__/LessonRecordings.test.tsx`: `rows_show_server_labels_verbatim`, `removed_row_shows_removed_note`, `play_fetches_with_bearer_into_object_url` (spy `URL.createObjectURL`; the `<audio>` `src` is the blob URL, never the route), `previous_url_revoked_on_next_play`, `url_revoked_on_unmount`, `play_410_marks_row_removed`, `confirmation_text_exact`, `delete_posts_confirmed_true`, `delete_cap_50`, `delete_403_token_message`, `focus_moves_to_cancel_and_back`, `escape_cancels`.
- `src/components/profile/__tests__/LessonProgress.test.tsx`: `table_from_current_series`, `caveat_rendered_from_server` (the fixture caveat), `direction_words_same_colour`, `earlier_crews_listed_separately_and_labelled`, `earlier_crews_never_in_current_table`, `stasis_mark_shown`.
- `src/audio/__tests__/voice.speechHold.test.tsx`: `held_entry_waits_then_plays_on_release`, `held_entry_not_dropped`, `in_flight_utterance_not_stopped_by_hold`, `barge_in_drops_held_entries_observably`, `hold_auto_releases_after_max` (fake timers), `idle_queue_dispatch_stays_synchronous_when_not_held`, `hearing_link_holds_while_listening` (through `applyHearingEvent`).
- `src/__tests__/ad1378Labels.test.tsx`: renders `HearingStatus` and the tab with every fixture and asserts no text matches `/playing (the )?violin/i`; revision 1c: its last case really renders the start check (the amber start fixture) and asserts both that the check is on screen and that no text matches.
- **Revision 1c additions (the first review of UH2).** `ProfileLessonsTab.test.tsx`: the muted rule one link at a time (`an_entry_whose_mute_state_nothing_reported_is_not_trusted`, `a_status_entry_that_says_on_beats_an_open_lessons_paused`, `a_closed_lessons_paused_never_counts_whatever_the_status_says`, with guards that a known entry wins and that `paused` counts only without a status entry and only while the lesson is open); the Captain's control when the hearing store has nobody (`start_row_unmutes_through_the_store_and_the_status_is_read_again`, `the_paused_banner_has_the_control_too`, `a_refused_unmute_is_said_beside_the_control_and_the_tab_stays_muted`, `a_refusal_is_not_repeated_where_the_hearing_block_shows_it`; these replace `muted_from_the_status_alone_when_the_hearing_store_has_nobody`, which pinned the dead end); an older reply never rewinds a newer state (`an_action_reply_older_than_an_event_and_a_completed_read_changes_nothing`, `a_start_reply_older_than_an_event_and_a_completed_read_changes_nothing`, and the guard that a reply with no event in between is applied); another timeline's series never stay in this crew's table (`a_series_of_another_timeline_is_not_shown_in_the_current_table`, `the_old_table_goes_when_the_timeline_changes_not_when_a_read_returns`, `a_failed_progress_read_after_a_new_timeline_keeps_nothing_of_the_old_one`); `a_start_check_belongs_to_its_own_lesson_and_never_shows_on_another`. `useLessonsStore.test.ts`: a late answer changes nothing of what an event made (a late 404, a late 503 `lessons_unavailable`, an overtaken 200 with another agent list and timeline), `an_answer_older_than_an_event_is_refused_and_the_status_is_read_again`, `applySnapshot_takes_the_answer_and_fences_a_read_on_its_way`; `load_overtaken_by_event_is_discarded` now asserts that an overtaken read changes **nothing** (it used to pin a partial apply). `LessonRecordings.test.tsx`: the dialog posts what it names, within the bounds (`a_51st_selection_while_the_dialog_is_open_disables_Delete_and_posts_nothing`, `a_reload_that_removes_the_only_selected_row_closes_the_dialog_and_posts_nothing`, a row removed while open leaves the rest posted, the exact body), Cancel and Escape return focus to "Delete selected" and a successful deletion focuses the results status, and `the_player_is_a_required_prop_of_every_list` (a `@ts-expect-error` pin checked by `tsc`). `voice.speechHold.test.tsx` (43 tests): the 12 existing ones unedited, then the Architect's properties `p01_no_hold_adds_no_await_or_microtask` to `p23_a_stale_listening_false_for_an_older_listen_id_changes_nothing` (with `p15b_`) and `x01_...` to `x07_...` (back-to-back holds, a renewed hold keeps its `released` promise, the test reset wakes a gate, a first play rejected after its `'play'` event is not held, a stop at each of the three gates).
- **Revision 1d additions (the second review of UH2).** `voice.speechHold.test.tsx` (71 tests): a `FakeAudio` that models the HTML media element (in its own pending-media mode: `play()` sets `paused = false`, queues `'play'` and returns a promise that settles when `deliverData()` makes the media playable, which advances `currentTime` and queues `'playing'`; `pause()` queues `'pause'` and rejects the pending promise with an AbortError; `failLoad()` queues `'error'`; `refusePlay` rejects with a NotAllowedError and fires no `'play'`; events run when the test calls `runMedia()`). The Architect's properties 24 to 35: `p24a_`/`p24b_` (a hold taken while the attachment loads keeps a single reply, and sentence 0 of a pipeline, silent until release, and sentence 1 waits), `p25_` (a re-play after a held-pause fires no second `start`, and a second listen before `'playing'` holds it again), `p08b_` to `p08d_` (an utterance whose clock advanced is never paused, even before its `'playing'` event; **revision 1f reverses the third case:** `p08d_` now pins that a reported `'playing'` with the clock still at 0 is not onset and a hold pauses it), `p09b_` (a stop while held-paused after its `start` fires one `end`, `final: true`, and no `dropped`), `p26a_` to `p26d_` (an attachment error, a `'pause'` event or an `'ended'` event while the gate owns the sentence is recorded, not settled; no `end` until release), `p33_` to `p35_` (a stop while sentence 0 waits at the third gate, a stop while held-paused before the `'play'` event, a refused re-play), `p27a_` to `p27e_` (a stop landing after the gate passes and before the side effect, at each site of the sweep table), `p29_` (every utterance gets one terminal, an `end` iff a `start` was emitted), `p30c_` (`voice` does not re-export the hook), `p31_` (the join timer is suspended while held-paused, re-armed in full, and no first-audio measure is taken), `p32_` (80 stop and reset cycles leave no waker and no join control), and the sweep cases `s01_` to `s04_` and `s06_`. `voice.hops.test.ts` (4 tests): `p28_` (3 and 3 microtask turns between sentences, as before the gate) and `p30a_`, `p30b_`, `p30d_` (the hook runs once on a take and never on a renewal, a throwing listener still lets the hold be taken, registering again replaces it). `useLessonsStore.test.ts`, `ProfileLessonsTab.test.tsx`: `an_open_lesson_event_of_another_timeline_sets_it_even_when_the_read_fails`, the accepted-snapshot twin, `a_read_issued_before_the_event_does_not_overwrite_what_the_event_set_and_the_newer_read_wins`, `a_closed_lesson_of_another_timeline_never_changes_it`, `the_same_timeline_leaves_it_alone`, `a_refused_snapshot_does_not_set_it`, `an_open_lesson_of_no_known_timeline_changes_nothing`, and in the tab the old table goes when an open lesson of another timeline is reported though the status read fails. `LessonRecordings.test.tsx`: `the_zero_selection_dialog_a_commit_shows_before_it_closes_has_its_Delete_disabled` (the committed-DOM boundary: the dialog's Delete is disabled at a zero count before its closing effect runs).
- **Revision 1e additions (the third review of UH2).** `voice.speechHold.test.tsx` (seven new tests; every earlier test unedited): the `FakeAudio` gains a `deferAbort` knob (in its pending-media mode `pause()` keeps the AbortError of the `play()` it aborts until `deliverAbort()`) and a `soundsWhileHeld` log (a `play()` or a `speak()` that starts while `isSpeechPlaybackHeld()`). **`p38_<site>_a_hold_retaken_k_microtasks_after_its_release_keeps_the_first_sound_back_until_the_final_release`** for `g1`, `g2_single`, `g2_pipeline`, `g3` and `held_pause`: each releases the hold, waits `k` microtask hops for `k` from 0 to 10, retakes it (directly, and through `hearingLink`'s take path with an accepted `listen_id`), and asserts no sound while held, the first sound only after the final release, exactly one terminal, and at least one `k` where the retake lands before the side effect, so no sweep can pass vacuously. **`p40_an_element_failure_while_a_retaken_hold_has_the_gate_waiting_again_is_recorded_and_ends_the_utterance_only_at_the_final_release`** (the held-pause and G3 steps, `k` from 0 to 5). **`p41_a_hold_retaken_after_a_release_keeps_the_join_timer_suspended_so_a_46_s_hold_drops_nothing_and_releases_nothing_early`** (added after my own hand mutants found the join timer's clause of property 32 untested: single-call G2 and pipeline sentence 0 with a second entry queued behind, `k` from 0 to 5, the retake direct and through `hearingLink`; after the retake fake time advances 46 s, more than `SPEECH_JOIN_TIMEOUT_MS` and less than `SPEECH_HOLD_MAX_MS`; no sound and no event while held, nothing posted for the entry behind, then after the final release the first sound plays once, the entry behind is not dispatched at the release nor 44,999 ms later (the timer was re-armed for the full 45 s), and a stop gives exactly one terminal; from `k` = 3 the first sound already precedes the retake, so those iterations check only "no sound while held" and the terminal rule). **`p39_a_late_abort_error_after_a_gate_owned_settlement_fires_no_event_and_no_browser_speech`** (F2: a hold during the load, the held-pause, `failLoad()` while held, release, one `end`, then `deliverAbort()`; the events are exactly `['start','end']`, `browserCallsAfterEnd` is 0, one terminal). The properties of section 21 map to tests: 27 (amended), 32 and 34 to `p38_*` with `p27a_` to `p27e_`; 33 to `p39_` with `p26a_` to `p26d_` and `p35_`; 28 and 35 to `p01_` and `voice.hops.test.ts`; the join timer to `p11_`, `p12_`, `p16_` and `p31_`. **Revert check (the Builder, repeated by me):** the new tests fail on the round-3 `voice.ts` (`p38_*` at `k = 2` in both retake modes, `p39_` with the events `['start','end','start']`) and pass on the repaired one.
- **Revision 1f additions (the fourth review of UH2).** `voice.speechHold.test.tsx` (ten new tests and one rewritten; every other earlier test unedited): the `FakeAudio` gains an **`onsetLag`** knob (default off; in its pending-media mode `readyState` is 4 at construction, so the first `play()` resolves at once; `_startSounding` queues `'playing'` **without moving the clock**; `advanceClock()` adds 0.1 to `currentTime` only while the element is not paused), which models a queued `playing` that Chrome delivers before the clock moves or after a `pause()`. **`p42_...`** (8 cases: G2 single call and G2 pipeline sentence 0 at `k` = 0, 1 and 2, the pipeline retake through `hearingLink`'s take path, and two cases that deliver the stale `playing` while the element is still held-paused): after the stale `playing`, a retaken hold pauses the element again (`pause` called twice), `paused` stays true and `advanceClock()` leaves `currentTime` at 0 while held, the first sound comes only after the final release, and there is exactly one terminal. **`p42b_`** (a hold that cannot read a clock, `currentTime` undefined, retires nothing) and **`p42c_`** (no second pause while the gate owns an element whose `pause()` threw). **`p08d_` is rewritten** as `p08d_a_reported_playing_with_the_clock_still_at_zero_is_not_onset_and_a_hold_pauses_it` (with the clock reset to 0 after `'playing'`, a hold pauses the element once; after the release it re-plays and the events are exactly `['start','end']` with one terminal); `p08b_` and `p08c_` (the clock advanced, so a hold never pauses a sounding element) are unchanged. The properties of section 22 map to tests: 36 to `p42_*`, `p42b_` and `p08b_` to `p08d_`; 37 to `p42_*` and the mutants of section 10; 38 to the existing `p01_` and `p28_` and the native probes. **Revert check (the Builder):** all eight `p42_` cases and the rewritten `p08d_` fail on the round-3 `voice.ts` ("the retaken hold pauses the element: pause called 2 times, got 1") and pass on the repaired one.

**Consumers that must pass unchanged** (run in the focused commands): `voice.test.ts`, `voice.serverTts.test.tsx`, `voice.pipelining.test.tsx`, `voice.arbiter.test.ts`, `voice.balancedEnd.test.tsx`, `voiceActivity.test.ts`, `transformersStt.test.ts`, `transformersStt.bf301.test.tsx`, the five `CameraLiveIndicator*.test.tsx`, `App.bf710.test.tsx`, `AgentProfilePanel.*.test.tsx` (under `src/__tests__/`), `crewSessionLiveRefresh.test.ts`, `liveReadFence.test.ts`, `useStore.test.ts`.

## 10. Milestones, budgets, reviews, mutation rows, commands

| M | Content | Calls | Needs | Exit |
|---|---|---|---|---|
| UH1 | 6a-6h | ~90 | nothing | UH1 command green, `npx tsc --noEmit -p tsconfig.json` clean |
| UH2 | 7a-7g | ~140 | UH1 committed | UH2 command green, type check clean |

**Commands** (from the worktree's `ui/`; `npm ci` once first):
- UH1: `npx vitest run src/utils/__tests__/crewScopeFetch.test.ts src/store/__tests__/useHearingStore.test.ts src/components/perception src/audio/__tests__/speechMicGuard.test.ts src/audio/__tests__/voiceActivity.guard.test.ts src/audio/__tests__/voiceActivity.test.ts src/audio/__tests__/transcriptFilter.test.ts src/__tests__/transformersStt.bf301.test.tsx src/audio/__tests__/transformersStt.test.ts src/audio/__tests__/pcmCaptureWorklet.test.ts src/audio/__tests__/ttsPlaybackSignal.test.ts src/audio/__tests__/voice.expectedMs.test.tsx src/audio/__tests__/voice.test.ts src/audio/__tests__/voice.serverTts.test.tsx src/audio/__tests__/voice.pipelining.test.tsx src/audio/__tests__/voice.arbiter.test.ts src/__tests__/App.bf710.test.tsx src/store/__tests__/crewSessionLiveRefresh.test.ts src/store/__tests__/liveReadFence.test.ts src/__tests__/useStore.test.ts`
- UH1, revision 1a: the UH1 command above plus `src/audio/__tests__/voice.balancedEnd.test.tsx src/__tests__/AgentProfilePanel src/__tests__/CompactApp.sidebar-integration.test.tsx` and the new compact-root hearing test; then `npx tsc --noEmit -p tsconfig.json`.
- UH1, revision 1b: the revision 1a command plus `src/audio/__tests__/voiceActivity.ownership.test.tsx` (the other changed files are already in it); then `npx tsc --noEmit -p tsconfig.json`.
- UH1, revision 1c: the revision 1b command plus `src/audio/__tests__/voiceActivity.inflight.test.tsx` (the changed `voiceActivity.startup.test.ts` is already in it); then `npx tsc --noEmit -p tsconfig.json`.
- UH2: `npx vitest run src/store/__tests__/useLessonsStore.test.ts src/components/profile/__tests__/ProfileLessonsTab.test.tsx src/components/profile/__tests__/LessonRecordings.test.tsx src/components/profile/__tests__/LessonProgress.test.tsx src/audio/__tests__/voice.speechHold.test.tsx src/__tests__/ad1378Labels.test.tsx src/__tests__/AgentProfilePanel src/components/perception src/audio/__tests__/voice.test.ts src/audio/__tests__/voice.pipelining.test.tsx src/audio/__tests__/voice.arbiter.test.ts src/audio/__tests__/voice.balancedEnd.test.tsx src/store/__tests__/useHearingStore.test.ts src/__tests__/useStore.test.ts`
- UH2, revision 1c (the same 18 paths, plus the four suites the hold's design says must pass unchanged): `npx vitest run src/store/__tests__/useLessonsStore.test.ts src/components/profile/__tests__/ProfileLessonsTab.test.tsx src/components/profile/__tests__/LessonRecordings.test.tsx src/components/profile/__tests__/LessonProgress.test.tsx src/audio/__tests__/voice.speechHold src/__tests__/ad1378Labels.test.tsx src/__tests__/AgentProfilePanel src/components/perception src/audio/__tests__/voice.test.ts src/audio/__tests__/voice.pipelining.test.tsx src/audio/__tests__/voice.arbiter.test.ts src/audio/__tests__/voice.balancedEnd.test.tsx src/store/__tests__/useHearingStore.test.ts src/__tests__/useStore.test.ts src/__tests__/CompactApp.hearing.test.tsx src/audio/__tests__/voiceActivity.startup.test.ts src/audio/__tests__/speechMicGuard.test.ts src/audio/__tests__/ttsPlaybackSignal.test.ts src/audio/__tests__/voice.prefetch.bf918.test.tsx src/audio/__tests__/voice.serverTts.test.tsx src/audio/__tests__/voice.expectedMs.test.tsx src/audio/__tests__/voice.testGate.test.tsx`, then `npx tsc --noEmit -p tsconfig.json`.
- UH2, revision 1d (the 1c command plus `voice.hops.test.ts`: 23 paths): `npx vitest run src/store/__tests__/useLessonsStore.test.ts src/components/profile/__tests__/ProfileLessonsTab.test.tsx src/components/profile/__tests__/LessonRecordings.test.tsx src/components/profile/__tests__/LessonProgress.test.tsx src/audio/__tests__/voice.speechHold src/audio/__tests__/voice.hops.test.ts src/__tests__/ad1378Labels.test.tsx src/__tests__/AgentProfilePanel src/components/perception src/audio/__tests__/voice.test.ts src/audio/__tests__/voice.pipelining.test.tsx src/audio/__tests__/voice.arbiter.test.ts src/audio/__tests__/voice.balancedEnd.test.tsx src/store/__tests__/useHearingStore.test.ts src/__tests__/useStore.test.ts src/__tests__/CompactApp.hearing.test.tsx src/audio/__tests__/voiceActivity.startup.test.ts src/audio/__tests__/speechMicGuard.test.ts src/audio/__tests__/ttsPlaybackSignal.test.ts src/audio/__tests__/voice.prefetch.bf918.test.tsx src/audio/__tests__/voice.serverTts.test.tsx src/audio/__tests__/voice.expectedMs.test.tsx src/audio/__tests__/voice.testGate.test.tsx`, then `npx tsc --noEmit -p tsconfig.json`.
- No broad gate in the Builder's hands; the orchestrator runs one receipted gate per slice.

**Review candidates** (the Diff Reviewer, delegated by the orchestrator): **R1 = UH1**, high risk; properties: the shown mute state comes only from a server answer, an event or a GET; 503 `hearing_unavailable` hides the block; the indicator follows `listening` and reconciles on reconnect; the guard refuses on the hearing device (muted or not), on 2+ channels and when unchecked, and leaves `startVoiceActivity()` without a guard byte-identical; the filter keeps speech; the signal body has exactly four keys. **R2 = UH2**, high risk; properties: nothing deletes without the confirmation and `confirmed: true`; Start is disabled while muted and the tab never unmutes; earlier crews never enter this crew's table; the object URL is revoked; a hold never drops an utterance and always ends.

**Section audit (the Builder ticks each):** S1 §14 item 1 → 6b, 6d; item 2 → 6b, 6d; item 3 → 6e; item 4 → 6h; item 5 → section 9 UH1; S-2 → 6f; S-4 → 6e, 6g; S2 §11 item 1 → 7c; 2 → 7d; 3 → 7e; 4 → 7f; 5 → 6h; 6 → 7g; 7 → section 9 UH2; section 8 → the a11y tests.

**Hand mutation rows.** No JS mutation tool: apply each mutant by hand to the working tree, run the named test file, confirm it fails, then restore the file byte for byte (`git diff --stat` empty). One campaign of record per candidate, recorded with the base tree and each touched file's sha256.

| # | Mutant (UH1) | Must fail |
|---|---|---|
| U1 | `mute()` sets `muted = true` before awaiting the POST | `mute_state_changes_only_on_server_answer` |
| U2 | Swap the two 503 notice texts | `mute_not_durable_message`, `mute_store_write_failed_message` |
| U3 | `HearingStatus` renders the rows when `status === 'unavailable'` | `hidden_on_503_hearing_unavailable` |
| U4 | Delete the `hearing_mute_changed` case in `useStore` | `follows_mute_changed_event`, `useStore_handleEvent_delegates_hearing_events` |
| U5 | Drop `liveRepairEpoch` from `HearingStatus`'s load effect deps | `reconciles_on_reconnect` |
| U6 | Clear `listening` on any `listening:false`, ignoring `listen_id` | `listening_false_for_older_listen_is_ignored` |
| U7 | Guard compares the track label with `input.label` instead of `input.device` (the fixture `hearing-state-label-differs.json` sets `label` "Line 3+4" and `device` "Analog (3+4) (RME Babyface Pro)") | `refuses_label_equal_to_input_device` |
| U8 | Guard ignores `channelCount` | `refuses_two_channels` |
| U9 | Guard returns arm when the GET fails | `unchecked_when_get_fails` |
| U10 | Worklet reads `input[1]` | `two_channel_input_forwards_channel_0_unchanged` |
| U11 | Remove the strip-tags rule from `isMeaningfulTranscript` | `transcriptFilter` `[Music] [Music]` case, the bf301 case |
| U12 | Signal posts `end` on `final === false` | `no_post_on_nonfinal_end` |
| U13 | Signal keeps posting after a 503 | `stops_after_503_until_resume` |
| U14 | Drop `expected_ms` from the server `start` | `server_start_carries_expected_ms` |
| U15 | `load()` applies entries without `liveReadFence.accepts` | `load_overtaken_by_event_keeps_event_state_and_rereads` |
| U16 | `HearingMuteButton` sets `disabled={pending}` | `button_never_disabled_while_pending` |

Revision 1a rows (the first review of UH1; milestone r1a, then r1b; each recorded in the Builder's campaign with the test that killed it):

| # | Mutant (UH1, revision 1a) | Must fail |
|---|---|---|
| U17 | A POST answer is applied without `accepts` | `a_mute_answer_older_than_a_newer_unmute_event_is_not_applied` |
| U18 | The `unavailable` branch wipes the agents without the fence | `an_unavailable_read_overtaken_by_a_listening_event_keeps_it_and_rereads` |
| U19 | `minimalEntry` says `muteKnown: true` | `a_listening_event_for_an_unseen_agent_invents_no_mute_state` |
| U20 | An accepted GET entry never clears notices | `a_notice_the_new_state_disproves_is_cleared` |
| U21 | The pending text derives from `agent.muted` | `the_pending_text_follows_the_request_not_the_server_state` |
| U22 | An answer's null `changed_at` keeps the previous time | `a_null_changed_at_in_an_answer_is_authoritative` |
| U23 | The top-left corner starts at offset 0 again | `the_top_corners_start_below_the_navigation_band` |
| U24-U29 | No generation check after `getUserMedia`, after the guard's check, after the worklet load; `stopVoiceActivity` does not invalidate a pending startup; an abandoned post-guard startup does not call `released()`; a second start while one is pending starts again | the matching case in `voiceActivity.startup.test.ts` |
| U30-U32 | `CompactApp` does not call the lifecycle hook; the hook drops `startHearingLink()`; the hook drops `liveRepairEpoch` from the load effect | the compact-root hearing test |
| U33 | The guard awaits the whole `load()` cycle again | `a_valid_answer_at_1s_is_used_when_a_second_read_is_still_pending` |
| U34 | The TTS signal ignores the resume epoch | `an_older_refusal_does_not_halt_a_resumed_signal` |

Revision 1b rows (the second review of UH1; recorded in the Builder's campaign with the test that killed each, and repeated by the orchestrator, `runs\uh1-r2-orch-mutants.txt`):

| # | Mutant (UH1, revision 1b) | Must fail |
|---|---|---|
| U35 | `speechMicGuard.check`: a stale owner still publishes | `a_stale_check_publishes_nothing_whichever_order`, `a_check_that_returns_after_it_was_cancelled_publishes_nothing` |
| U36 | `released` ignores ownership | `a_release_clears_only_the_slot_its_owner_published`, `its_late_release_does_not_clear_the_newer_published_slot` |
| U37 | The loop's own stop calls `released()` without its owner | `a_running_loops_stop_leaves_a_slot_a_newer_check_published` |
| U38 | `check` does not record the publishing owner | `a_release_clears_only_the_slot_its_owner_published` |
| U39 | The no-profile notice is disproved only by `!muted` (the old rule) | `no_profile_for_the_unmute_and_the_profile_is_back`, `the_no_profile_notice_is_gone_once_an_accepted_snapshot_has_a_profile_though_still_muted` |
| U40 | The no-profile notice is disproved by `problem !== null` | `no_profile_for_the_unmute_and_still_muted_without_a_profile` |
| U41 | A refusal calls `released(owner)` | `releases_the_stream_locally_and_never_calls_released` |
| U42 | `owner.current()` is always true | `a_check_that_returns_after_it_was_cancelled_publishes_nothing` |

Revision 1c rows (the third review of UH1; the Builder's campaign, `runs\uh1-r3-mutation.txt`, and the orchestrator's `runs\uh1-r3-orch-mutants.txt`, which also re-ran the round-2 rows W1 to W10: all killed except W9, the accepted equivalent):

| # | Mutant (UH1, revision 1c) | Must fail |
|---|---|---|
| U43 | The check after the score is removed (a retired frame is delivered) | **equivalent since revision 1d** (it killed eight tests in 1c): the next statements are the per-handler check (when a subscriber exists) or check 2 (when none does), with no call-out in between, so the frame is dropped identically. The check stays (round 3's) |
| U44 | The check tests only `_state === null` (a replacement loop's frame is accepted) | `is_not_delivered_when_a_different_loop_is_current_even_if_its_own_flag_still_says_active` |
| U45 | The check omits `loop.endpointOff` | `is_not_delivered_when_its_loop_was_latched_off_while_the_score_was_pending` |
| U46 | The check omits `loop.active` | `is_not_delivered_when_its_loop_is_no_longer_active` |
| U47, U50 | A read or write below a check uses `_state` instead of `loop` | **The unconditional "equivalent" claim of 1c is withdrawn: it was refuted** (with the 1c code, substituting the current state at those reads turned a note and POST into an error when a handler had stopped the loop). **Since 1d it is equivalent again, but only because check 2 (before the tap-state reads) or check 3 (before the `speechStartedAt` reads and the threshold reads) precedes the access with no call-out in between**, so `_state === loop` there. The tests that kill the removal of those two checks are `does_not_mark_the_speech_as_active_for_the_next_loop` and `does_not_start_the_silence_clock_for_the_next_loop` (check 2), and `ends_the_frame_before_the_threshold_block_when_it_is_the_last_subscriber` and `leaves_the_speech_window_of_its_stopped_loop_as_it_was_when_it_is_the_last_subscriber` (check 3); no test kills the substitution itself |
| U48 | `_emitSpeechEvent` writes `_state.endpointOff` (the old code) | `a_stale_503_does_not_latch_the_replacement_loop` |
| U49 | The 503 latch is not applied | `a_503_for_the_current_loop_still_latches_it` |
| U51 | A stale loop's rejected score propagates | `returns_silently_when_its_score_rejects_after_the_stop`, `leaves_a_replacement_loop_untouched_when_the_older_score_rejects` |
| U52 | The entry check of `loop.endpointOff` is removed (a latched loop still scores) | `is_not_scored_and_delivers_nothing_when_it_arrives_after_the_503_latch` |
| U53 | The entry check of `loop.active` is removed (an inactive installed loop still scores) | `is_not_scored_and_delivers_nothing_when_its_installed_loop_is_no_longer_active` |
| U54 | Every rejected score is swallowed, the current loop's too | `still_rejects_when_the_score_of_the_current_loop_rejects` |

Revision 1d rows (the fourth review of UH1; the Builder's campaign, `runs\uh1-r4-mutation.txt`; every test below is in `voiceActivity.fanout.test.tsx`, each in its `stop` and `replace` form where the name is shared):

| # | Mutant (UH1, revision 1d) | Must fail |
|---|---|---|
| U55 | Check 1 removed at the `onFrame` handlers (a later subscriber receives the frame after one stopped the loop) | `gives_the_later_subscribers_nothing_and_leaves_no_note_and_no_post` |
| U56 | Check 1 removed at the `onSpeechStart` handlers | `gives_the_later_subscribers_no_start_and_leaves_no_note_and_no_post` |
| U57 | Check 1 removed at the `onSpeechEnd` handlers | `gives_the_later_subscribers_no_end` |
| U58 | Check 2 removed (a frame stopped in its last `onFrame` handler still writes the tap state) | `does_not_mark_the_speech_as_active_for_the_next_loop`, `does_not_start_the_silence_clock_for_the_next_loop` |
| U59 | Check 3 removed (a frame stopped in its last speech-boundary handler still writes `speechStartedAt` and emits) | `ends_the_frame_before_the_threshold_block_when_it_is_the_last_subscriber`, `leaves_the_speech_window_of_its_stopped_loop_as_it_was_when_it_is_the_last_subscriber` |
| U60 | Check 4 removed (a store subscriber of the note stops the loop and the POST is still issued) | `has_seen_the_note_and_leaves_no_post` |

The predicate weakened (without `loop.active`, without `loop.endpointOff`, `_state === null` only, without `loop !== _state`) is killed by the 1c tests U44 to U46 (and by the `is_not_delivered_when_a_different_loop_is_current...` case). The `_emitSpeechEvent` latch written to the current state is killed by `a_stale_503_does_not_latch_the_replacement_loop`; its `options` read after check 4 is equivalent for the same reason as U47 (check 4 directly precedes it).

| # | Mutant (UH2) | Must fail |
|---|---|---|
| V1 | Start ignores the muted rule | `start_disabled_while_muted_with_text_and_button` |
| V2 | The muted rule reads `/status` only (not the hearing store) | `start_enabled_on_unmute_event` |
| V3 | Paused banner reads `lesson.paused` only | `paused_banner_from_hearing_mute_changed` |
| V4 | Earlier-crew series rendered into the current table | `earlier_crews_never_in_current_table` |
| V5 | Delete posts without `confirmed` | `delete_posts_confirmed_true` |
| V6 | Confirmation text loses "The lesson record keeps the figures" | `confirmation_text_exact` |
| V7 | 410 on Play leaves the row kept | `play_410_marks_row_removed` |
| V8 | No `revokeObjectURL` on unmount | `url_revoked_on_unmount` |
| V9 | `<audio src>` set to the route URL | `play_fetches_with_bearer_into_object_url` |
| V10 | The hold flushes queued entries instead of waiting | `held_entry_not_dropped` |
| V11 | Remove the hold's max timer | `hold_auto_releases_after_max` |
| V12 | 409 `hearing_muted` shows a UI sentence instead of the server's | `start_409_hearing_muted_verbatim` |
| V13 | Tab visible for any crew agent | `tab_visible_only_when_status_lists_agent` |
| V14 | Lessons store not reloaded on `liveRepairEpoch` | `reconciles_on_reconnect` (tab) |
| V15 | Caveat hard-coded to S2's sentence | `caveat_rendered_from_server` |
| V16 | Start body gains `agent_id` | `start_body_exact` |
| V17 | Delete allowed above 50 | `delete_cap_50` |

Revision 1c rows (the first review of UH2; milestones r1a and r1b; each recorded in the Builder's campaign with the test that killed it; the orchestrator's own run repeated them, `runs\uh2-r1a-orch-mutants.txt` and `uh2-r1b-orch-mutants.txt`, outside the repository):

| # | Mutant (UH2, revision 1c) | Must fail |
|---|---|---|
| V18 | The tab trusts a hearing entry whose `muteKnown` is false | `an_entry_whose_mute_state_nothing_reported_is_not_trusted` |
| V19 | The muted chain ORs an open lesson's `paused` into the status link | `a_status_entry_that_says_on_beats_an_open_lessons_paused` |
| V20 | `paused` counts for a closed lesson | `a_closed_lessons_paused_never_counts_whatever_the_status_says` |
| V21 | No Captain control in Start's muted row | `start_row_unmutes_through_the_store_and_the_status_is_read_again` |
| V22 | No Captain control in the paused banner | `the_paused_banner_has_the_control_too` |
| V23 | The control's label flips before the server answers | `start_row_unmutes_through_the_store_and_the_status_is_read_again` |
| V24 | The lessons status is not read again after the action | `start_row_unmutes_through_the_store_and_the_status_is_read_again` |
| V25 | `applyRead` applies `enabled` and `agents` of an overtaken ready read | `load_overtaken_by_event_is_discarded` |
| V26 | A late `unavailable` wipes the lesson | `a late answer changes nothing of what an event made` (404, 503) |
| V27 | `applySnapshot` ignores the stamp | `an_answer_older_than_an_event_is_refused_and_the_status_is_read_again` |
| V28 | `applySnapshot` takes receipt as freshness | `applySnapshot_takes_the_answer_and_fences_a_read_on_its_way` |
| V29 | The dialog's Delete is enabled at zero | `the_zero_selection_dialog_a_commit_shows_before_it_closes_has_its_Delete_disabled` (revision 1d: the earlier "equivalent" reading was wrong at the committed DOM boundary, where the dialog shows a zero count before its closing effect runs) |
| V30 | The dialog's Delete is enabled above 50 | `a_51st_selection_while_the_dialog_is_open_disables_Delete_and_posts_nothing` |
| V31 | `confirmDelete` posts without the bounds check | unreachable through the UI (the button is disabled in the same states); kept as the defence at the submit boundary |
| V32 | The cache survives a timeline change | `the_old_table_goes_when_the_timeline_changes_not_when_a_read_returns` |
| V33 | The current table renders a series of another timeline | `a_series_of_another_timeline_is_not_shown_in_the_current_table` |
| V34 | A failed read keeps another timeline's data | `the_old_table_goes_when_the_timeline_changes_not_when_a_read_returns` |
| V35 | The start check shows for another lesson id | `a_start_check_belongs_to_its_own_lesson_and_never_shows_on_another` |
| V36 | The shared player becomes optional again | `npx tsc --noEmit` (`the_player_is_a_required_prop_of_every_list`) |
| V37 (r1a) | The store's refusal text is shown where a hearing row also shows it | `a_refusal_is_not_repeated_where_the_hearing_block_shows_it` |
| V37 (r1b) | The first-sound gate is awaited with no hold active | `p01_no_hold_adds_no_await_or_microtask` |
| V38 | The browser fallback after the status probe is not gated (G1) | `p02_hold_during_status_probe_keeps_browser_fallback_silent_until_release` |
| V39 | `audio.play()` is not gated (G2) | `p03_hold_during_single_call_post_keeps_play_silent_until_release` |
| V40 | Sentence 0 of a pipelined reply is not gated | `p04_hold_before_first_pipelined_sentence_holds_it_then_plays_in_order` |
| V41 | `first` is true for every sentence | `p05_hold_after_sentence_zero_sounded_does_not_delay_later_sentences` |
| V42 | The `prepared === null` fallback is not gated | `p06_failed_preparation_while_held_keeps_the_browser_fallback_silent_until_release` |
| V43 | The fallback of a rejected first `play()` is not gated (G3) | `p07_rejected_first_play_while_held_keeps_the_browser_fallback_silent_until_release` |
| V44 | A new listen stops the sounding utterance | `p08_a_sounding_utterance_is_never_paused_or_cancelled_by_a_hold` |
| V45 | `stopSpeaking` does not wake the gate | `p09_stop_while_gated_drops_once_at_once_and_discards_the_audio` |
| V46 | A woken gate returns true after the device was lost | `p10_after_a_stop_cancels_a_gated_entry_the_next_one_dispatches_on_release_not_on_the_join_timeout` |
| V47 | A gate cancelled by a stop fires no `dropped`, or keeps the prepared audio | `p09_...`, `x05_...` |
| V48 | The join timer keeps running while gated | `p11_a_gated_entry_survives_46_s_of_hold_with_no_timeout_no_drop_and_no_early_dispatch` |
| V49 | The timer is not re-armed in full from the gate's passing | `p12_after_release_the_join_timer_is_re_armed_for_the_full_45_s_from_the_gate_passing` |
| V50 | The max timer warns but does not release | `p13_at_the_65_s_max_the_hold_releases_itself_the_gated_entry_plays_and_one_warning_is_logged` |
| V51 | The takeover in `_playNow` does not wake the gate | equivalent: the takeover can only happen while no hold is live (written reason in the campaign) |
| V52 | An entry behind a gated one is dispatched early | `p15b_unflushed_entries_behind_a_gated_one_play_after_it_in_order` |
| V53 | A gated utterance records `bf918:first-audio` | `p16_a_gated_utterance_records_no_first_audio_measure` |
| V54 | The link watches only the aggregate false-to-true edge | `p17_a_new_listen_identity_after_the_hold_expired_holds_again` |
| V55 | `renewSpeechPlaybackHold` keeps the first timer | `p18_a_new_identity_while_held_restarts_the_max` |
| V56 | A repeated identity renews | `p19_the_same_identity_repeated_does_not_extend_the_hold` |
| V57 | An unrelated change takes or releases the hold | `p20_unrelated_store_changes_neither_take_nor_release_the_hold` |
| V58 | The hold ends when any one listener ends | `p21_the_hold_releases_only_when_the_set_of_live_listens_is_empty` |
| V59 | A null `listen_id` is ignored | `p22_a_listening_entry_with_a_null_listen_id_holds_and_a_later_id_renews_without_releasing` |
| V60 | A store write that adds no identity (a stale `listening: false`) releases | `p23_a_stale_listening_false_for_an_older_listen_id_changes_nothing` |
| O1 to O10 | back-to-back holds, a renewed hold's promise, the test reset, G3 after a play event, the pipelined `gateCancelled`, a cancelled G1 and G3 (dropped, discard), the re-arm, the entry ownership check | `x01_...` to `x07_...`; O10 (no ownership check on gate entry) is equivalent (every caller tests ownership synchronously just before awaiting the gate) |

Revision 1d rows (the second review of UH2; milestones r2a and r2b; each recorded in the Builder's campaign, `runs\uh2-r2a-mutation.txt` and `runs\uh2-r2b-mutation.txt`, with the test that killed it; the orchestrator's own run repeated them, `runs\uh2-r2-orch-mutants.txt`, outside the repository):

| # | Mutant (UH2, revision 1d) | Must fail |
|---|---|---|
| V61 | An accepted open lesson's timeline is not propagated (`timelineAfter` returns the current one) | `an_open_lesson_event_of_another_timeline_sets_it_even_when_the_read_fails`, the accepted-snapshot twin, and in the tab `an_open_lesson_event_of_another_timeline_drops_the_old_table_though_the_status_read_fails` |
| V62 | A closed lesson changes the timeline | `a_closed_lesson_of_another_timeline_never_changes_it` |
| V63 | An older read overwrites what an event established | `a_read_issued_before_the_event_does_not_overwrite_what_the_event_set_and_the_newer_read_wins` |
| V64 | The snapshot path does not propagate | `an_accepted_snapshot_..._sets_it` |
| V65 | The same timeline clears the cache | `the_same_timeline_neither_clears_the_table_nor_reads_the_records_again` |
| V67 | A refused snapshot still propagates its timeline | `a_refused_snapshot_does_not_set_it` |
| V68 | An open lesson with no timeline overwrites the current one | `an_open_lesson_of_no_known_timeline_changes_nothing` |
| M1 to M4 | The ownership recheck is removed after the gate at G1, G2, G3 or the held-pause continuation | `p27a_` to `p27e_` |
| M5 | The held-pause pauses a sentence whose clock advanced | `p08c_an_utterance_whose_media_clock_advanced_is_never_paused_even_before_its_playing_event` |
| M6, M9, M10 | The second `start`, the gate's own pause event, or a superseded rejection is not guarded | `p25_...` |
| M7, M8, M27, M39 | `'error'`, `'pause'` or `'ended'` settles the sentence while the gate owns it, or a failure recorded while held is ignored at release | `p26a_` to `p26d_` |
| M11, M32 | The hook fires on a renewal, or a throwing listener stops the hold | `p30a_`, `p30b_` |
| M12, M13, M16, X17 | `onUnsounded` is not called, or a lost gate always ends, or ends without a `start` | `p33_`, `p34_`, `p27c_`, `p27d_`, `x07_` |
| M14 | The pipelined callback is re-wrapped (an added microtask) | `p28_without_a_hold_each_sentence_boundary_takes_three_microtask_turns_as_before_the_gate` |
| M15, M30 | A stop or the test reset does not wake a gate | `p09_`, `p09b_`, `x03_`, `x05_` to `x07_` |
| M17 | The pending-first-sound registration is removed | `p24a_`, `p24b_`, `p25_` |
| M24, M25, M26 | The join control leaks, the gate keeps the first-audio start, or the gate does not suspend the join control | `p32_`, `p31_`, `p16_`, `p11_` |
| M36, M43 (revision 1d; **reversed by revision 1f**) | A reported `'playing'` counts as sounding (the hook is retired at `'playing'`) | `p08d_a_reported_playing_with_the_clock_still_at_zero_is_not_onset_and_a_hold_pauses_it` and the `p42_` cases kill the mutant that restores it |
| M40 | A refused re-play is not ended | `p35_` |
| Survivors | M29 (`_playNow` does not wake the gates) and M44 (the registration is not cleared at settlement) are equivalent in the enumerated production paths (a takeover needs the hold to have ended, which wakes the gate itself; the settled guard makes a stale registration inert); M35 (the registration's ownership guards) is redundant with the guards in `holdIfPending` | recorded in the campaign |

Revision 1e rows (the third review of UH2; milestone r3; the Builder's campaign, `runs\uh2-r3-mutation.txt`, `uh2-r3-mutation-r5.txt` and `uh2-r3-mutation-wake.txt`, with the r2 rows re-anchored; the orchestrator's own run repeated them outside the repository, `runs\uh2-r3-orch-mutants.txt`; the sweep S1 to S12 with each row's identity, flip test and mutants is `runs\uh2-r3-sweep.md`):

| # | Mutant (UH2, revision 1e) | Must fail |
|---|---|---|
| R3-1, R3-2 | G1 or G2 reads the clearance before the gate await | `p38_g1_...`, `p38_g2_single_...` |
| R3-3, R3-4 | The held-pause (S3) or G3 (S4) step decides on ownership alone after the gate, as revision 1d did | `p38_held_pause_...`, `p38_g3_...` |
| R3-5 | The step clears `gateOwned` before it reads the clearance (S3 and S4 share the step) | `p40_an_element_failure_while_a_retaken_hold_has_the_gate_waiting_again_...` (the first campaign run survived; `p40_` was added to kill it) |
| R3-6, R3-7 | G1 or G2 drops the loop (a single await) | `p38_g1_...`, `p38_g2_single_...` |
| R3-8 | The step does not enter the gate again on `'wait'` | `p38_g3_...`, `p38_held_pause_...` |
| R3-9, R3-10 | The gate returns a boolean that G2 or G1 trusts, with no clearance read | `p38_g2_single_...`, `p38_g1_...` |
| R3-11, R3-12, R3-13 | The clearance ignores the hold, ignores ownership, or reports `'lost'` for a held utterance | `p38_g1_...`, `p09_stop_while_gated_drops_once_at_once_and_discards_the_audio`, `p38_g1_...` |
| R3-14, R3-15, R3-16 | An await between a `'go'` and the first sound (G2, G1), or the step defers its side effect by a microtask | `p38_g2_single_...`, `p38_g1_...`, `p38_g3_...` |
| R3-17 | A gate-owned settlement does not invalidate the earlier attempt (F2) | `p39_a_late_abort_error_after_a_gate_owned_settlement_fires_no_event_and_no_browser_speech` |
| R3-19, R3-20 | The gate does not suspend the join timer on entry, or does not resume it on exit | `p11_...`, `p12_...` |
| H9, H16 (the orchestrator's) | The gate resumes the join timer inside its loop after every wake (so a hold retaken inside the gate's own loop runs with the timer armed); the gate suspends the join control only on its first entry (so a re-entry from the step leaves the timer the previous exit armed running) | `p41_a_hold_retaken_after_a_release_keeps_the_join_timer_suspended_...` (both survived all 113 earlier tests; `p41_` kills H9 at `k = 0` and the first-entry-only mutant at `k = 2`) |
| R3-22, R3-24, R3-25, R3-29, R3-30 | The gate keeps waiting after the device was lost (S7); the pipelined stop predicate always continues (S10); the dispatch hold does not re-read after its await (S8); the test reset (S9) or `stopSpeaking` (S9) does not wake the gates | `p09_...`, `x05_...`, `s06_...`, `x03_...`, `p09_...` |
| R4-a to R4-c9 (revision 1f; the Builder's `runs\uh2_r4_builder_mutants.py`, base tree `ffdfb426`) | a: the deleted `playing`-listener line put back; b: `holdIfPending` retires on any non-zero or undefined clock; c2: it ignores `gateOwned`; c3: it pauses a sounding element; c5: the `play` listener fires `start` more than once; c6: the `pause` listener does not absorb `pauseOwed`; c7 and c8: the `ended` and `error` listeners ignore `gateOwned`; c9: the `pause` listener ignores the `gateOwned` guard | a by all eight `p42_` cases and `p08d_`; b by `p42b_`; c2 by `p42c_`; c3 by 13 tests (`p05`, `p07`, `p08`, `p08b`, `p08c` and others); c5 by 14 tests; c6 by `p25` and `p31`; c7 by `p26d`; c8 by `p26a`, `p26b`, `p39`, `p40`; c9 by `p26c` |
| Survivors | R3-18 (a blanket `_settled` guard in `onPlayRejected`: the alternative the Architect rejected; it differs only on the non-gated path, whose ordering is deliberately not pinned), R3-21 (the join control's `resume` clears an armed timer first: defensive, `resume` always follows `suspend` in the same entry; recommended, not required), R3-23 (the gate's early return when the device is already lost: every caller reads ownership synchronously first, so it would only delay a drop), R3-26 (deferred visemes after a settlement: `_finish` also clears `_activeAudio`), R3-27 (the hook pauses an element the gate owns: `audio.paused` already returns), R3-28 (the takeover in `_playNow` does not wake the gates: revision 1d's M29 again; a takeover needs the hold released, which wakes the gate itself), and revision 1d's survivors; **the orchestrator's own 15 hand mutants (`runs\uh2_r3_orch_mutants.py`, H1 to H15) killed 12 once `p41_` existed and left three equivalent ones:** H1 (the step clears `gateOwned` after the side effect instead of before: nothing observes the flag between the two statements), H5 (G3 finishes before it speaks: the non-gated path has the same order, and no state `_finish` clears is read by the speak) and H15 (the step keeps the entry's clearance read: an utterance id is never reused, so a lost utterance cannot become unlost); **revision 1f's Builder campaign left two equivalent ones:** c1 (`holdIfPending` ignores `audio.paused`: while the gate owns an element it is paused, so `gateOwned` already stops a second pause, and a paused, un-owned, live, hooked element exists only in the microtask between a refused `play()` and its rejection continuation) and c4 (`_finish` does not retire the hook: `holdIfPending` returns on `_settled` first, so a stale hook only retains a closure) | recorded in the campaign |

## 11. What this does NOT change

- Any Python file, route, event or config (`config/system.yaml` untouched); the server contracts (amendments are requests, section 12).
- `CameraLiveIndicator`, `MicIndicator`, `MicPermissionHint`, `ProfileChatTab`, the existing tabs, the tab bar's styling, `CompactApp`'s layout and rendered output (it passes the guard and calls the shared `useHearingLifecycle()` hook, 6d; it renders no hearing state), the browser output device (S1 `:556`), the Web Speech API path in `speechInput.ts` (blind spot B2).
- `voice.ts` behaviour without a hold and for consumers that ignore `expected_ms`; `voiceActivity` without a guard.
- The three existing private token readers (follow-up F1).
- Navigation, menus, deep links (#1360).

## 12. Amendment requests (the orchestrator applies them to the contracts; none blocks a build)

**S1** (`prompts/ad-1378-s1-hearing-the-violin.md`):
- **S1-A1 (4d, the error body):** add after the 4d bullets: "Every refusal answers `{"detail": "<code>"}`, or `{"detail": {"code": "<code>", ...}}` when it carries fields (`mute_not_durable`: `{"detail": {"code": "mute_not_durable", "applied_until_restart": true}}`). S1-H reads `detail` or `detail.code`."
- **S1-A2 (4d, the id):** "`agent_id` in `GET /state`, the mute routes and both events is the runtime agent id (the key the HXI's agent map uses), never a certificate UUID or DID."
- **S1-A3 (section 14 item 3, S-4 row):** replace "`channelCount` is 2" with "`channelCount` is 2 or more".
- **S1-A4 (H4 route tests):** add "`test_state_shape_matches_the_hxi_fixture`: the keys of a real `GET /state` answer, of an agent entry and of `input` equal those of `ui/src/__tests__/fixtures/ad1378/hearing-state.json`; and the mute 200 keys those of `hearing-mute-200.json`."

**S2** (`prompts/ad-1378-s2-the-lesson-loop.md`):
- **S2-A1 (§10 `GET /status`):** pin the body: `{"enabled", "agents": [{"agent_id", "callsign", "slot_id", "hearing": "on" | "muted"}], "timeline_id", "lesson": <snapshot> | null, "floor", "recordings_bytes"}`; with lessons disabled it answers 200 with `"enabled": false` and `"agents": []`.
- **S2-A2 (the snapshot):** "The lesson snapshot (in `/status`, the start answer and the three action answers) is the `lesson_changed` payload plus `phrase_label`, `started_at` and `last_measured: null | {"round", "beat", "stats"}` (the last `measured.stats` of the lesson)."
- **S2-A3 (§12, `start_check`):** "`start_check` carries `ok: bool` and `findings: [str]` (each a sentence for the Captain); its other fields are free."
- **S2-A4 (§10 `GET /recordings`):** "`{"lessons": [{"lesson_id", "phrase_label", "started_at", "timeline_id", "crew", "callsign", "recordings": [{"recording_id", "label", "kind", "round", "beat", "seconds", "bytes", "created_at", "status": "kept" | "removed" | "pending_unlink", "removed_by_captain_at", "removed_note"}]}]}`, newest lesson first; `status` is derived from the sidecar; no path."
- **S2-A5 (§10 `GET ?agent_id=`):** "each summary: `lesson_id`, `agent_id`, `phrase_key`, `phrase_label`, `started_at`, `ended_at`, `status`, `timeline_id`, `crew`, `rounds_completed`, under `{"lessons": [...]}`."
- **S2-A6 (§10, the error body):** as S1-A1, and "409 `hearing_muted` answers `{"detail": {"code": "hearing_muted", "message": "<the D2 sentence>"}}`, which S2-H shows verbatim."
- **S2-A7 (§6 and §10 `/progress`):** "`timeline=current` answers one series `{"timeline_id", "crew", "phrase_key", "rows", "direction", "caveat"}`; `timeline=all` answers `{"phrase_key", "series": [<series>, ...]}`, each series carrying its `crew`."
- **S2-A8 (§8 and §10 delete):** "A repeated `start` for an active `utterance_id` renews its lease with the new `expected_s` (the HXI posts each sentence's start under AD-1071 pipelining)." And "`POST /recordings/delete` results are `removed`, `already_removed`, `pending_unlink` or `not_found` per id."
- **S2-A9 (§11 item 6 and D11):** replace "while a lesson capture is listening" with "while any hearing capture is listening (`hearing_listening_changed.listening` true), lesson or not". Reason: it needs no app-wide lesson state, and it protects S1's captures the same way.
- **S2-A10 (L5 route tests):** "`test_route_shapes_match_the_hxi_fixtures`: the key sets of `/status`, the snapshot, `/recordings`, the lesson list, both `/progress` forms and the delete answer equal those of the `ui/src/__tests__/fixtures/ad1378/lessons-*.json` files."

**For the Captain:** nothing.

## 13. Tracking

- `PROGRESS.md`: one line per milestone under AD-1378 ("S1-H built", "S2-H built"), from the Builder's report.
- `docs/development/roadmap.md`: none (no BF).
- `DECISIONS.md`: none (the decisions live here and on #1935).
- The orchestrator records sections 3 and 12 on #1935, and applies the reference-projects row update below in its next docs change.

## 14. Acceptance criteria

1. Both focused commands green; `npx tsc --noEmit -p tsconfig.json` clean; every consumer test in section 9 passes unchanged.
2. Every row of the section audit ticked, every mutation row killed, the campaign recorded.
3. The shown mute state never changes before a server answer or event; Mute is never disabled; 503 `hearing_unavailable` hides the block; the listening indicator follows the event and reconciles on reconnect.
4. The guard refuses as 6e and is absent unless passed; the transcript filter drops the S-2 markers and keeps speech; the worklet test pins channel 0.
5. The TTS signal posts exactly the four-key body; the hold queues and always ends.
6. Start is disabled while muted with the pinned sentence; deletion needs the confirmation text and `confirmed: true`; earlier crews are separate and labelled; labels never say "playing the violin".
7. No new dependency, no edit outside `ui/` (and this prompt's tracker lines), nothing run under `D:\ProbOS`, no build.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Prior art and blind spots

**Internal.** AD-733's `CameraLiveIndicator` (the app-wide privacy indicator, absorbed: same corner and motion language); issue #1375's `liveReadFence` (absorbed for the read/event race); `useProfileResource`'s reload-on-epoch rule (absorbed); BF-309/BF-315's filter (extended, not replaced); AD-1291's additive `dropped` event (the precedent for additive `expected_ms`); the S1 and S2 research and prior-art sections (`:571-612`, `:539-571`), not repeated.

**External** (searches 2026-11-29; `docs/research/reference-projects.md` judged against 2026-11-29):
- **AG-UI** (overdue: *never*): its state events are a full `STATE_SNAPSHOT` that the consumer must replace without merging, `STATE_DELTA` patches applied to the last snapshot plus every delta since, and a fresh snapshot on any inconsistency ([state events](https://docs.ag-ui.com/spec/draft/events/state.md), [snapshots](https://docs.ag-ui.com/spec/draft/basic/patterns/snapshots.md), [concepts](https://docs.ag-ui.com/concepts/state)). **Absorbed:** a GET answer replaces an agent's entry whole (no merge), and an invalid event or a gap triggers a reload, which is the same rule. The protocol itself is **not adopted** (the HXI's live stream is ProbOS's own). Row update: `AG-UI | 2026-11-29 | checked | AD-1378 HXI (#1935) Prior Art, prompts/ad-1378-hxi-hearing-and-lessons-ui.md (state snapshot replaces, deltas apply to the last snapshot, resync on inconsistency; the reload rule absorbed, the protocol not adopted)`.
- **MCP Apps** (overdue: 2026-04-08, 180 days): considered, deferred (not a host-UI state problem).
- **`channelCount` under echo cancellation:** MDN documents `getSettings().channelCount` as the opened track's count ([MDN](https://developer.mozilla.org/en-US/docs/Web/API/MediaTrackSettings/channelCount)); a Chromium media-dev thread reports that with `echoCancellation: true` and no explicit `channelCount: 2` the track reports 1 ([thread](https://groups.google.com/a/chromium.org/g/media-dev/c/TrQViZJncVA/m/M-ebc0veBAAJ)). **Consequence, stated honestly:** the stereo rule will rarely fire on this path (S1's S-4 is "not enforceable today", `:271`); the **label** rule is the effective guard. Nothing is claimed beyond that.
- **Whisper non-speech output:** bracketed noise tags such as `[music]` are a known Whisper output that a filter can treat as never transcript content ([whisper-guard](https://docs.rs/crate/whisper-guard/0.2.0)); Whisper-large-v3 emits text for nearly all non-speech clips ([arXiv 2501.11378](https://arxiv.org/html/2501.11378v1)). **Absorbed:** the strip-tags rule (6f). **Rejected:** the "bag of hallucinations" phrase list, which also drops common English phrases the Captain says ("Thank you."); S-3 stays unclaimed.

**Blind spots.**
- **B1:** a stale `listening: false` for an older listen closing a newer one: guarded by `listen_id` (U6).
- **B2:** the browser's Web Speech API (`speechInput.ts:198`) opens the default microphone itself; the guard cannot see that device. Documented, not enforced (as D12); follow-up F2.
- **B3:** `CompactApp` arms with the guard and runs the same hearing lifecycle (`useHearingLifecycle()`: reload after a reconnect or repair, the speech-mic re-check, the TTS signal) but shows no speech line or hearing state; follow-up F3.
- **B4:** hearing enabled by a restart while the tab stays open: the re-check after each load stops an armed speech loop on the hearing device (6e).
- **B5:** a lost `listening: false` would hold her speech: bounded at 65 s and logged (7g), and a reconnect reloads the state.
- **B6:** the object URL of a long recording held in memory: one at a time, revoked as 7e says.
- **B7:** `require_crew_scope`'s 401 when the page has a wrong token is shown as its own message (7e), not as a generic failure.

## 16. Verified Against Codebase (2026-11-29; HEAD `a787a618` = `origin/main`, detached, this worktree)

S1 contract (`D:\ProbOS-worktrees\speech-ad1378-s1\prompts\ad-1378-s1-hearing-the-violin.md`, revision 2a): section 14 `:536-556`; Section 0 `:184-200` (payloads `:198-199`, times `:200`); 4d `:422-425`; section 7 S-2 `:269`, S-3 `:270`, S-4 `:271`, guard scope `:276`; D11 `:141`, D12 `:142`, D13 `:143`; P2-P6 `:50-54`; output device `:556`.
S2 contract (`D:\ProbOS-worktrees\speech-ad1378-s2\prompts\ad-1378-s2-the-lesson-loop.md`, revision 2a): section 11 `:305-315`; section 8 `:260-267`; section 10 `:290-303`; Section 0 `:122-138`; D2 `:99`, D9 `:106`, D11 `:108`, D17 `:114`, D20 `:117`, D21 `:118`, D22 `:119`; §4 sentences `:159-165`; §5 heading `:176`, ref `:214-215`, sidecar `:218`; §6 `:220-236`; §7 `remove_by_captain` `:255`; §12 start check `:335-344`.

```
grep -n "export function onSpeechEvent" ui/src/audio/voice.ts
  92: export function onSpeechEvent(fn: SpeechListener): () => void {
grep -n "export interface SpeechEvent" ui/src/audio/voice.ts
  61: export interface SpeechEvent {          (fields to :86; utterance_id :79, final :85)
grep -n "addEventListener('play'" ui/src/audio/voice.ts
  804: audio.addEventListener('play', () => _fire({ type: 'start', agent_id, utterance: synth, source: 'server', utterance_id }));
grep -n "playMs:" ui/src/audio/voice.ts
  736: playMs: typeof data.duration_ms === 'number' && Number.isFinite(data.duration_ms) && data.duration_ms > 0
grep -n "async function _drainSpeechQueue" ui/src/audio/voice.ts
  439: async function _drainSpeechQueue(): Promise<void> {      (loop :444-454)
grep -n "export function stopSpeaking" ui/src/audio/voice.ts
  980: export function stopSpeaking(): void {
grep -n "function _fireDropped" ui/src/audio/voice.ts
  426: function _fireDropped(entry: SpeechQueueEntry, reason: string): void {
grep -n "stream = await md.getUserMedia" ui/src/audio/voiceActivity.ts
  251: stream = await md.getUserMedia({        (constraints :252-256; catch :258-261)
grep -n "interface VadOptions" ui/src/audio/voiceActivity.ts
  30: interface VadOptions {
grep -n "_state.endpointOff = true" ui/src/audio/voiceActivity.ts
  203: _state.endpointOff = true;
grep -n "export function stopVoiceActivity" ui/src/audio/voiceActivity.ts
  335: export function stopVoiceActivity(): void {
grep -n "const channel = input\[0\]" ui/src/audio/pcmCaptureWorklet.js
  31: const channel = input[0];
grep -n "function _isMeaningfulTranscript" ui/src/audio/transformersWorker.ts
  65: function _isMeaningfulTranscript(text: string): boolean {   (used :163, :170)
grep -n "type ProfileTab" ui/src/components/profile/AgentProfilePanel.tsx
  21: type ProfileTab = 'chat' | 'work' | 'profile' | 'health' | 'memory' | 'self_image' | 'service';
grep -n "const visibleTabs" ui/src/components/profile/AgentProfilePanel.tsx
  372: const visibleTabs = isGroupSurface
grep -n "effectiveTab === 'self_image'" ui/src/components/profile/AgentProfilePanel.tsx
  755: {effectiveTab === 'self_image' && isCrew && (
grep -n "const liveRepairEpoch" ui/src/components/profile/AgentProfilePanel.tsx
  106: const liveRepairEpoch = useStore(state => state.liveRepairEpoch);
grep -n "const artifactThreadId" ui/src/components/profile/AgentProfilePanel.tsx
  332: const artifactThreadId = useStore(state => agentId
grep -n "handleEvent: (event: WSEvent) => {" ui/src/store/useStore.ts
  3223: handleEvent: (event: WSEvent) => {      (switch :3298; default :4205)
grep -n "liveRepairEpoch: authority.liveRepairEpoch + 1" ui/src/store/useStore.ts
  3246, 3263, 3280
grep -n "import { useSettingsStore }" ui/src/store/useStore.ts
  45: import { useSettingsStore } from './useSettingsStore';
grep -n "export const liveReadFence" ui/src/store/liveReadFence.ts
  46: export const liveReadFence: LiveReadFence = {
grep -n "resetLiveReadFenceForTests" ui/src/test/setup.ts
  24 (import), 29 (beforeEach)
grep -n "const repairEpoch" ui/src/hooks/useProfileResource.ts
  109: const repairEpoch = useStore(state => state.liveRepairEpoch);
grep -n "<CameraLiveIndicator />" ui/src/App.tsx
  136: <CameraLiveIndicator />
grep -n "void startVoiceActivity()" ui/src/App.tsx ui/src/CompactApp.tsx
  App.tsx:106, CompactApp.tsx:138
grep -n "if (!active && !screenActive) return null" ui/src/components/perception/CameraLiveIndicator.tsx
  103
grep -n "indicatorCorner" ui/src/store/useCameraStore.ts       (IndicatorCorner :5, default 'tr' :21)
grep -n "headers: token ? { Authorization" ui/src/components/sidebar/threadApi.ts ui/src/hooks/useConsultedTrace.ts
  threadApi.ts:104, useConsultedTrace.ts:92
grep -n "query-param fallback" src/probos/routers/auth.py
  39, 62
grep -n "_TOKEN_REQUIRED = " src/probos/routers/agent_stop.py
  40: _TOKEN_REQUIRED = "agent_stop_requires_crew_scope_token"
grep -n "def ingress" src/probos/ws_event_stream.py
  416 (every runtime event reaches the HXI stream; registered at api.py:127)
grep -n "function frame" ui/src/store/__tests__/crewSessionLiveRefresh.test.ts
  85: function frame(type, data, sequence, generation = GENERATION): WSEvent {
grep -n "import appSource" ui/src/__tests__/App.bf710.test.tsx
  44 (anchor rule :62)
grep -n "outDir" ui/vite.config.ts
  17: outDir: 'dist',   (relative to the worktree's ui/)
```

### Absence Verified (2026-11-29)

```
A1 CLAIM: the UI has no hearing, lesson or TTS-signal surface
   RUN:   Grep "/api/hearing|/api/lessons|tts-playback|hearing_mute_changed|lesson_changed|setSinkId|holdSpeech|expected_ms" ui/src
   FOUND: no matches
   HOLDS: yes
A2 CLAIM: no exported shared bearer-fetch helper
   RUN:   Grep "get\('token'\)" ui/src (non-test); Grep "Authorization" ui/src (non-test); Grep "export (async )?function \w*(Fetch|fetch)\w*\(" ui/src
   FOUND: four private token reads (useConsultedTrace.ts:79, BridgeNotifications.tsx:36, useWebSocket.ts:11, threadApi.ts:101); three header sites; no exported helper
   HOLDS: yes
A3 CLAIM: the HXI has no stop UI whose 403 wording could be copied
   RUN:   Grep "/api/stops" ui/src; Grep "agent_stop_requires_crew_scope_token|requires_crew_scope" ui/src
   FOUND: no matches
   HOLDS: yes
A4 CLAIM: the hearing, lessons and audio routers are not on disk on either branch
   RUN:   Glob src/probos/routers/{hearing,lessons,audio}.py in speech-ad1378-s1 and speech-ad1378-s2
   FOUND: no files
   HOLDS: yes (so every UI test mocks them)
A5 CLAIM: the filter is private and untested directly; the worklet has no test
   RUN:   Grep "_isMeaningfulTranscript|isMeaningfulTranscript" ui/src; Grep "pcmCaptureWorklet" ui/src/**/*.test.*
   FOUND: transformersWorker.ts:65,163,170 and a comment in voiceE2E.smoke.test.tsx:26; no worklet test
   HOLDS: yes
A6 CLAIM: voiceActivity.ts:251 is the only speech getUserMedia
   RUN:   Grep "getUserMedia\(" ui/src (non-test); Grep "mediaDevices|webkitSpeechRecognition|new \w*SpeechRecognition" ui/src
   FOUND: voiceActivity.ts:251; useCameraStream.ts:253 (video; voiceActivity.ts:6 records that it requests audio: false); speechInput.ts:198 (Web Speech API, B2)
   HOLDS: yes, with B2 (the Builder confirms useCameraStream's audio: false before relying on it)
```

## 17. Follow-ups (the orchestrator files one consolidated issue after a duplicate search)

- **F1:** move `threadApi.ts:101-104`, `useConsultedTrace.ts:78-94` and `BridgeNotifications.tsx:36-39` onto `crewScopeFetch` (and fix `useConsultedTrace`'s header drop).
- **F2:** the Web Speech API path (`speechInput.ts`) is outside the speech-mic guard; document it in `docs/architecture/hearing.md` (S1 H6) and decide whether it should be refused while hearing is enabled.
- **F3:** `CompactApp` shows no hearing state or speech line (it does run the lifecycle, revision 1a); mount `HearingStatus` there when the compact layout is next touched.
- **Recorded from the first review of UH1 (revision 1a, section 18):** F11 `hearingApi.ts` accepts a hearing input with neither source key (injected-only P2); F12 a well-shaped mute answer naming another agent updates the requested one (injected-only P2); F14 the omitted-agent retention test does not discriminate retention (injected-only P3); F15 the re-check after a read skips a failed read although the verdict says `unchecked` (injected-only P3; the comment now says what the code does).
- **Recorded from the second review of UH1 (revision 1b, section 18):** a stop during the worklet load keeps the opened microphone until `addModule` answers (injected-only: it needs an `addModule` that never answers; the reviewer's probe wanted the microphone released at once, which section 6e does not require); twelve of the 47 round-1 cases pass against the reverted fix (they pin behaviour that existed before: sequential idempotence, post-resume refusal, ordinary `unavailable` clearing, POST-versus-older-GET protection, equal POST and event answers, failed or overtaken reads disproving no notice, five notice-preservation rows): kept as regression guards.
- **Recorded from the third review of UH1 (revision 1c, section 18):** **UH-F14 (its own issue; the Architect classified it P2):** `voiceActivity.ts`'s `_speechActiveForTap` and `_silenceStartAt` are module-level tap state that survives a loop change. A stop in mid-utterance (UH1's `recheckSpeechMic` makes that an ordinary path: `hearingLink.ts:24`) leaves `transformersStt.ts` with `owner.speaking` true and its ring buffer filled, so it ignores the next loop's `onSpeechStart` (`:539-541`) and later dispatches the pre-stop audio together with the new audio; `whisperStt.ts` discards its buffer only when it receives a fresh `onSpeechStart` (`:137-151`). Resetting only the two variables would be half a fix: the fix moves the tap state onto the loop and adds an optional "utterance aborted by loop stop" signal that both STT consumers use to discard their buffers, with its own review. The defect predates UH1 (the `App.tsx` stop path); UH1 makes it easier to reach. **W9** (the no-profile notice survives an accepted snapshot whose `problem` is `null` while muted; equivalent within the S1 contract's `null | "profile_missing"`; a test with an unknown `problem` string would strengthen it, P4).
- **Recorded from the first review of UH2 (revision 1c, section 19):** `LessonLive.nextText` reads `NEXT[state]`, which inherits `Object.prototype` names, so a validator-accepted unknown state named like one (`constructor`, `toString`) renders a wrong Next text or throws (injected-only P2: the vessel sends no such state; fix: an own-property lookup); after a reload removes every selected row while the delete dialog is open the dialog closes and focus goes to the results status when one is shown, otherwise nowhere in particular.
- **Recorded from the second review of UH2 (revision 1d, section 20):** the held-pause leaves the sentence's `start` standing (the push-to-talk gate stays closed until its 45 s watchdog, `ttsPlaybackSignal`'s lease is bounded by `expected_s`, CrewVRM's mouth stays still; if the vessel-side consumer shows a problem, emit `start` at `'playing'` for every sentence, which changes when `start` fires for every consumer and breaks eight test files whose `FakeAudio` dispatches only `'play'`); the browser engine's onset after `speechSynthesis.speak()` is not gated by a hold (verify whether `pause()` before onset works in Chrome and Edge and gate it like the server path, or document the limit in `docs/architecture/hearing.md`).
- **Recorded from the third review of UH2 (revision 1e, section 21; the Architect's Q5):** **S12** (P3, injected-only, not a regression, a pre-existing shape): a synchronous throw from `play()` inside the `_playPreparedSpeech` executor falls back after an await with no clearance read; **the non-gated path's ordering** (P3, reach likely ordinary but unmeasured): a load failure gives `start`, then `error` then `end`, then a NotSupportedError rejection, and the browser speaks after the server's `end`; the arbiter may already have dispatched the next entry, and the HTML media-failure steps fire `error` before they reject pending play promises. The Architect could not confirm that it predates UH2 (reading `voice.ts` at base `9653fca4` with `git show` was refused under the bridge): **measure it natively against that base before filing.** The browser engine's onset after `speak()` (the round-2 row above) is still to be filed if it has not been.
- **Recorded from the fourth review of UH2 (revision 1f, section 22; the Architect's Q5):** **new, P3, test infrastructure:** a Playwright native-media check of the speech hold, run on the e2e harness (`ui/package.json`; `ui/e2e/audio-output-control.spec.ts` plays no native media today) against a served audio fixture, **before S1 H4 goes live**: the `FakeAudio`'s fidelity was wrong twice (round 2's F2 and round 4's F1); the reviewers' probes (`nativePendingOnset.mjs`, `nativeRetakeSweep.mjs`, `nativeSettledContinuation.mjs`, kept under `uh2-r4-probes\` and `uh2-r3-probes\` in the session files) are the seed. The three items carried from section 21 (S12; the non-gated path's ordering; the browser engine's onset after `speak()`) are still to be filed.

---

## 18. Revision 1a: the first review of UH1 (2026-11-29, the orchestrator)

The Diff Reviewer's first round on UH1 was NOT READY with 16 findings. Findings 1 to 10, 13 and 16 are repaired in two milestones (the store and the status block, then the audio side), and the text above is updated in place:

| Finding | Severity | Repair | Sections |
|---|---|---|---|
| F1 | P1 | a cancellable, single-flight startup with a generation check after every `await` | 6e, 9 |
| F2 | P1 | each POST is stamped; its answer applies only if no newer event for the agent arrived | 6b, 9 |
| F3 | P1 | an `unavailable` read an event overtook keeps what the event reported and reads again | 6b, 9 |
| F4 | P1 | `useHearingLifecycle()` shared by `HearingStatus` and `CompactApp` | 6d, 6h, 9, 11, 15, 17 |
| F5 | P2 | `muteKnown`: a listening-only event invents no mute state | 6b, 6d, 9 |
| F6 | P2 | both top corners start below the navigation band | 6d, 9 |
| F7 | P2 | an accepted GET entry clears the notices its state disproves | 6b, 6d, 9 |
| F8 | P2 | the pending text follows the request's direction | 6b, 6d, 9 |
| F9 | P2 | the guard waits for the first accepted answer or 3 s, then reads the store | 6e, 9 |
| F10 | P2 | the TTS signal's resume epoch | 6h, 9 |
| F13 | P3 | a null `changed_at` in an answer is assigned as it is | 6b, 9 |
| F16 | P4 | the BF-301 case expects the honest empty final `[['']]`, not an uncalled listener | 9 |

F11, F12, F14 and F15 are recorded in section 17 and are not repaired in UH1.

### Revision 1b: the second review of UH1 (2026-11-29, the orchestrator)

The Diff Reviewer's second round on UH1 was NOT READY with two findings; both are repaired in one milestone and the text above is updated in place:

| Finding | Severity | Repair | Sections |
|---|---|---|---|
| R1 | P1 (a regression of the first repair) | an abandoned startup changed the newer startup's speech-mic state: both guard publication and release are now ownership-aware (`SpeechMicOwner`; the slot's owner) | 6e, 9, 10 |
| R2 | P2 | an accepted snapshot whose `problem` is no longer `profile_missing` clears the no-profile notice | 6b, 9, 10 |

Recorded, not repaired (section 17): a stop during the worklet load keeps the opened microphone until `addModule` answers (section 6e specifies after-await cleanup; the reviewer's probe wanted release at once: a stronger guarantee, injected-only because it needs an `addModule` that never answers).

### Revision 1c: the third review of UH1 (2026-11-29, the orchestrator, under the Architect's round-three-brake decision)

The Diff Reviewer's third round on UH1 was NOT READY with two findings of ordinary reach (neither a regression of round 2). The orchestrator took the round-three brake: the Architect (`claude-architect`, session `e24b803b-4cba-43bd-b390-b84f48273f62`) decided to **continue**, round 4 on the delta only, option A done structurally inside the two functions (not a source-scan test, not a change of the exported seam, not a split: R3-1 is a P1 that reaches speech-to-text), with a **sweep table** as the condition for counting the family closed (complete enumeration; each row's identity binding; a flip test; the mutation at the production site). The text above is updated in place:

| Finding | Severity | Repair | Sections |
|---|---|---|---|
| R3-1 | P1 | a pending score delivered PCM after the microphone was reported off and could modify a replacement loop: `_processFrame` captures its loop, discards the frame unless that loop is still current, active and not latched, and a stale loop's rejected score returns silently | 6e, 9, 10 |
| R3-2 | P2 | an older loop's 503 latched `endpointOff` on the replacement: `_emitSpeechEvent(loop)` writes the issuing loop only | 6e, 9, 10 |

Recorded, not repaired (section 17): UH-F14 (the tap state survives a loop change; its own issue) and W9's unknown-`problem` test (P4). The orchestrator's own hand mutants found two entry-guard survivors (U52, U53), closed with four tests.

**Round 4 (revision 1d; the fourth review, NOT READY, Size 1; the Architect's decision: continue, round 5 on the delta only).** R4-1 (P2, injected-only, a regression of round 3): a stop raised synchronously by a PCM subscriber or by a store subscriber of `noteSpeechEvent` did not fence the rest of its frame, so a later handler, a tap-state write, a note and a POST still ran after `stopVoiceActivity()` returned; repaired with `_loopStale(loop)` checked before every handler call, after the `onFrame` loop, after the speech-boundary block and after the note in `_emitSpeechEvent` (section 6e). R4-2 (P3): the sweep omitted `useHearingStore.ts:119` and `:120` (both local, request-local controller); the new sweep adds them and a second row group, the outbound synchronous call-outs (the lifetime sweep must list those, not only awaits). R4-3 (P4, size): an unused `posts` declaration, deleted. The "equivalent" claim for U47 and U50 is withdrawn and restated with its condition (section 10); U43 is now equivalent as well. Recorded, not repaired: BF-1032 (#1979) now also covers a later consumer left without an `onSpeechEnd` after a handler stopped the loop.

## 19. Revision 1c: the first review of UH2 (2026-11-29, the orchestrator)

The Diff Reviewer's first round on UH2 was NOT READY: nine P2 findings of ordinary reach, one injected-only P2, one P3 and two size findings. The repair ran as two milestones in one worktree (r1a: the tab and the store; r1b: the speech hold, on the Architect's design) and the text above is updated in place:

| Finding | Severity | Repair | Sections |
|---|---|---|---|
| 1 | P2 | the muted chain: a known hearing entry, else the `/status` entry, else an open lesson's `paused` | 7c, 9, 10 |
| 2 | P2 | the Captain's control (`LessonMuteControl`, `HearingMuteButton`'s `fallback` and `onSettled`) wherever the tab says muted | 7c, 7d, 9, 10 |
| 3 | P2 | `applyRead` fences the whole result | 7a, 9, 10 |
| 4 | P2 | the first-sound gate in `voice.ts` (the Architect's design A) | 7g, 9, 10 |
| 5 | P2 | the hold follows the set of live listen identities; `renewSpeechPlaybackHold` | 7g, 9, 10 |
| 6 | P2 | `stampAction` and `applySnapshot(snapshot, issuedAt)` | 7a, 7d, 9, 10 |
| 7 | P2 | the delete dialog's bounds and live count | 7e, 9, 10 |
| 8 | P2 | the tab's cache and the current table belong to one timeline | 7c, 9, 10 |
| 9 | P2 | a start check belongs to its lesson id | 7c, 9, 10 |
| focus | P3 | decided by the orchestrator: Cancel and Escape return focus to "Delete selected"; a successful deletion focuses the results status | 7e, 8 |
| size 1 | P3 | the unused standalone player is deleted; `player` is required | 7e, 9, 10 |
| size 2 | P3 | the framing case now renders the start check | 9 |
| injected-only | P2 | `nextText` reads an inherited property: recorded, unchanged | 17 |

The hold moves to `ui/src/audio/speechHold.ts` (importless), so a partial mock of `voice` can no longer break the link.

## 20. Revision 1d: the second review of UH2 (2026-11-29, the orchestrator)

The Diff Reviewer's second round on UH2 (candidate `refs/review/ad1378-uh2-r1`) was NOT READY: five findings of ordinary reach (four P2, one P3), two injected-only P3 findings and no size findings. The Architect's design (`arch-uh2-r2-answer.txt`) holds the hold's dispatch gate, first-sound gate and identity set, and amends one definition: first sound is the element's `'playing'` or a `currentTime` above 0, not the `play()` call. The repair ran as two milestones in one worktree (r2a: the store; r2b: the speech hold) and the text above is updated in place:

| Finding | Severity | Repair | Sections |
|---|---|---|---|
| 1 | P2, regression | the ownership recheck follows every gate await with nothing between it and the side effect | 7g, 9, 10 |
| 2 | P2 | the held-pause: `onSpeechHoldTaken`, `_pendingFirstSound`, `gateOwned`, `pauseOwed`, the re-play with an attempt number | 7g, 9, 10 |
| 3 | P2, regression | the gate owns the completion of an unsounded first play; the terminal rule (`end` iff `start`, otherwise `dropped`) | 7g, 9, 10 |
| 4 | P2 | `timelineAfter`: an accepted open lesson's timeline reaches the cache consumer | 7a, 9, 10 |
| 5 | P3, regression | `onUnsounded` replaces the `.then` wrapper; the pipelined callback returns the play promise unwrapped | 7g, 9, 10 |
| V29 | P3, injected-only | the committed-DOM boundary test; the "equivalent" reading is withdrawn | 9, 10 |
| X20 | P3, injected-only | the gate cleanup invariant test (`p32_`) | 9, 10 |

Stated limits, recorded in section 17: the held-pause leaves `start` standing, and the browser engine's onset after `speak()` is not gated. The `hearingLink`, the dispatch gate and the join control are unchanged.

## 21. Revision 1e: the third review of UH2 (2026-11-30, the orchestrator, under the Architect's round-three-brake decision)

The Diff Reviewer's third round on UH2 (candidate `refs/review/ad1378-uh2-r2`, `d9bda7d8`) was NOT READY, Size 0, with two findings in the code that runs after the first-sound gate returns. **F1 (P2, ordinary reach; an incomplete repair of round 2's finding 1):** a hold retaken after the gate released it but before the gate's caller resumed was ignored, so the first sound played while held (the caller acted on a decision made before a microtask hop). **F2 (P3, injected-only; a regression of round 2):** a held-pause that failed while held settled without invalidating its `play()` attempt, so a late rejection of the earlier attempt let the browser speak after the server's `end`. The Architect's decision (`arch-uh2-brake3-answer.txt`, `claude-architect` session `84e94ca7-4744-4d85-ae53-443d1d392f4d`, applied as decided): **the design holds; continue, round 4, delta only, against `refs/review/ad1378-uh2-r2`; one structural change, not a fourth patch.** The family of faults is one thing: a decision ("the hold is clear and we own the device") made inside `_awaitFirstSoundGate`, returned as a `boolean`, and acted on at least one microtask later. The change removes the cached decision, so no caller can carry one across an await.

**The contract text (the Architect's).** The first-sound gate only waits; it decides nothing. A synchronous clearance read (`'go'`, `'wait'` or `'lost'`, from the live hold and the live ownership) decides, in the same synchronous turn as the first-sound side effect. On `'wait'` the gate is entered again. Completion stays gate-owned until `'go'` or `'lost'`. A gate-owned settlement invalidates every earlier `play()` attempt, so a late rejection produces nothing. Stated limits are unchanged.

**The invariant.** A first-sound side effect (`play()`, `speak()`, or a terminal settled by the gate) runs only in the same synchronous turn as a `_firstSoundClearance(utterance_id)` read. `play()` and `speak()` need `'go'`; a lost-path terminal needs `'lost'`. No decision about the hold or ownership crosses an `await` or a `.then`, and the gate keeps ownership until that final read.

**The change, in `voice.ts` only** (`speechHold.ts`, its four re-exported names, `hearingLink.ts` and `SpeechEvent` are untouched; no exported signature changes):
1. `_awaitFirstSoundGate(utterance_id): Promise<void>` only waits. It returns when no hold is live or the utterance has lost the device; it no longer returns `true` or `false`. It keeps its suspend-on-entry, resume-on-exit and `_dispatchStartedAt` clearing, and re-entering it suspends the join timer again in the same synchronous turn, so GUARD 2 cannot fire in between.
2. New private, synchronous, never cached: `_firstSoundClearance(utterance_id): 'go' | 'wait' | 'lost'`: `'lost'` if `_activeUtteranceId !== utterance_id`; otherwise `'wait'` if `isSpeechPlaybackHeld()`; otherwise `'go'`.
3. **Every first-sound site loops on it,** and the side effect runs in the same synchronous turn as a `'go'`. **G1** (the status probe in `_playNow`) and **G2** (the top of `_playPreparedSpeech` for an utterance's first sentence) use `if (held) { do { await gate; c = clearance } while (c === 'wait') }` and then handle `'lost'`; the loop sits inside the existing `if (first && isSpeechPlaybackHeld())`, so the no-hold path gains no await and no call (property 28), and nothing may await between G2's `'go'` and `startPlay()` or `_speakBrowserFallback` (the `new Promise` executor runs synchronously). The **held-pause** (`resumeAfterHold`) becomes a step function: `'lost'` (or `_activeAudio !== audio`) settles; `'wait'` calls `void _awaitFirstSoundGate(id).then(step)` and leaves `gateOwned` true; only `'go'` clears `gateOwned`, then settles on `gateFailed` (an `end`) or calls `startPlay()`. **G3** (a refused first `play()`) uses the same step function, with `gateOwned` kept true until `'go'` or `'lost'`. `holdIfPending` keeps ignoring an element the gate owns; that is now correct, because the step re-reads the hold.
4. **F2:** `settleUnsounded` does `attempt += 1` before `_finish` (every settlement the gate owns goes through it). Rejected: a blanket `if (_settled) return` in `onPlayRejected`, which would also change the non-gated path, where an `error` then `end` followed by a rejection still falls back to the browser.

**The sweep (the closure condition of this family).** Each row has the identity its continuation is bound to, a flip test and a mutation at the production site; the Builder's table is kept at `runs\uh2-r3-sweep.md`.

| Row | Site | Kind | Requirement |
|---|---|---|---|
| S1 | G1 `_playNow`, status probe and gate | await (probe), await (gate) | step loop; retake sweep |
| S2 | G2 `_playPreparedSpeech` and the executor up to `startPlay` | await (gate) | step loop; no await before `startPlay` |
| S3 | held-pause step (`resumeAfterHold`) | `.then` | re-enter on `'wait'`; `gateOwned` stays true; `gateFailed` gives `end` only after `'go'` |
| S4 | G3 step (refused first `play()`) | `.then` | same as S3 |
| S5 | `onPlayRejected` | rejection continuation | F2 |
| S6 | `holdIfPending` | synchronous call-out from `renewSpeechPlaybackHold` (`speechHold.ts`), entered from inside `hearingLink`'s handler | ignoring an owned element is correct; it reaches `pause()` and the gate's synchronous prefix only |
| S7 | `_awaitFirstSoundGate` loop | `race`, wake | wait-only; suspend and resume balanced on re-entry |
| S8 | `_drainSpeechQueue` | await (hold) | the reference pattern; unchanged |
| S9 | `_playNow`, `stopSpeaking`, the test reset | synchronous wake call-outs | the continuation sees `'lost'` |
| S10 | `_synthesizeAndPlay`; the pipelined callback for index 0 | await (synthesis), queue hop | ownership recheck before the G2 entry; sentences 1 and later stay ungated (stated) |
| S11 | `deferredVisemes.then` | `.then` | not a sound; unchanged |
| S12 | the `catch` after `await new Promise` in `_playPreparedSpeech` | rejection after an executor throw | **recorded, not fixed:** reachable only by a synchronous throw from `play()` (injected-only, P3, a pre-existing shape) |

**Tests (the Architect's spec).** F1: extend the `p25_` family (`voice.speechHold.test.tsx`) with one sweep test per site: G1; G2 single call; G2 pipeline sentence 0; G3; and the held-pause re-play. Each releases the hold, waits `k` microtask hops (`k` from 0 to 10), then retakes it, and asserts: no `play()` and no `speak()` while `isSpeechPlaybackHeld()`; first sound only after the final release; exactly one terminal. At least one site's retake goes through `hearingLink`'s take path, not through `setSpeechPlaybackHold`. **Revert check:** every site's sweep must fail for at least one `k` on `d9bda7d8`'s production code (recorded in the Builder's report). **Mutations:** at each site, replace the clearance read with a value captured before the await; in S3 and S4, clear `gateOwned` before the step. F2: the injected form is enough (the contract is "no side effect after a gate-owned settlement", whichever order the browser delivers the two events in): a `deferAbort` knob on the pending `FakeAudio` (`pause()` keeps the AbortError until `deliverAbort()`); a hold during load, then the held-pause, then `failLoad()` while held, then release, one `end`, then `deliverAbort()`; the events are exactly `['start','end']`, `browserCallsAfterEnd === 0`, one terminal; removing the invalidation fails it. No test pins the non-gated ordering as a contract: its preservation is shown by the existing non-gated suites passing unchanged. Recommended, not required: the join timer's `resume` clears any armed timer before arming a new one.

**Properties for the round-4 reviewer (the Architect's).** 1 to 7 and 10 to 23 are unchanged from `arch-hold-answer.txt`; 8, 9 and 24 to 31 are as in `arch-uh2-r2-answer.txt` section C. **27 (amended):** a stop, a takeover **or a retaken hold** that lands after the gate is released but before the caller's side effect produces no `play()` and no `speak()` while held; a stop or takeover yields exactly one terminal; a retaken hold re-enters the gate, and the side effect happens only after the final release (every site in S1 to S4). **32:** if a hold is retaken at any microtask depth between a release and the side effect, the first sound is held back at G1, G2 (single call and pipeline sentence 0), G3 and the held-pause re-play; the join timer stays suspended throughout and is armed once, at the final pass; native evidence: `held=true` is never paired with `currentTime>0`, `playing`, `speak()` or `play()`. **33:** after the gate settles a sentence without re-playing it (lost, failed while held, or the re-play threw), a later rejection of any earlier attempt produces no event and no browser speech; the non-gated rejection handling is unchanged (the invalidation is only in `settleUnsounded`, and the existing suites pass unchanged). **34:** `_awaitFirstSoundGate` returns `Promise<void>`; no caller uses a gate result as a decision; each first-sound side effect is preceded, in the same synchronous turn, by a `_firstSoundClearance` read (by reading the code and by the per-site mutations). **35:** regression check for round 2's findings: with no hold, the dispatch still makes one status request, zero gate calls and zero clearance calls, and the hop counts are unchanged (property 28).

**Recorded, not repaired** (section 17): S12 above; the non-gated path's ordering (a load failure gives `start`, then `error` then `end`, then a rejection, and the browser speaks after the server `end`; the arbiter may already have dispatched the next entry; the Architect could not confirm that it predates UH2, so measure it natively against base `9653fca4` before filing); and the browser engine's onset after `speak()` (round 2's). **What comes back to the Architect:** a NOT READY round 4 (this decision grants one round only); any finding in the same family after this change (the trigger for `Design: suspect`, whose redesign question would be "should a hold that lands after dispatch requeue the entry, unstarted, at the head of the queue, reusing the proven dispatch hold, instead of pausing and resuming it?"); and any finding against the two stated limits.

## 22. Revision 1f: the fourth review of UH2 (2026-11-30, the orchestrator, under the Architect's second brake decision)

The Diff Reviewer's fourth round on UH2 (candidate `refs/review/ad1378-uh2-r3` = `b2033fc0`, delta against `refs/review/ad1378-uh2-r2-onuh1`) was NOT READY, Size 0, with **one finding: F1 (P2, ordinary reach, not a regression: the same probe fails 6 of 6 on round 3's code)**. A queued native `playing` event that Chrome delivers after `pause()` (the element is paused and `currentTime` is 0) retired the first-sound hold hook, so a second hold taken before real onset paused nothing and the media clock advanced while held (`nativePendingOnset.mjs`: `mediaTime=0.122534` and `0.107827` with `held=true`, `pausesAfterRetake=0`, `failures: 6`). The Architect's decision (`arch-uh2-brake4-answer.txt`, session `3f883a4e-ddbb-4251-b3ea-fb800516223e`, applied as decided): **the design holds; continue, round 5, delta only, the last under this decision.** The cause is one wrong premise in one row of his round-2 states table (`arch-uh2-r2-answer.txt:50`, "`'playing'` cannot occur while paused"), not the pause-and-resume mechanism; the media-clock check that answers it already exists in `holdIfPending`.

**The onset rule.** First sound has started only when a synchronous read of the active element shows `!audio.paused && audio.currentTime > 0`. **A media event is never proof of onset;** at most it is a prompt to read the element. `playing` is a queued task: it can arrive after the gate's `pause()` or after a re-play while the clock is still 0. (No `timeupdate`: a read at the moment the hold is taken is enough.)

**The invariant (contract sentence).** No media event is proof of the element's state. The first-sound hook is retired only by settlement, or by a synchronous read of the active element showing it not paused with `currentTime > 0`. Every media handler may run after a `pause()` or a re-play and must not infer hold or ownership state.

**The change (`ui/src/audio/voice.ts` only; a deletion, not a guard).** In the `playing` listener, delete `if (_pendingFirstSound === holdIfPending) _pendingFirstSound = null;`; the handler keeps only `_notePlaying(utterance_id)`. The hook is retired in exactly two places: `_finish` (settlement) and `holdIfPending` (on a live `currentTime > 0` of an element that is not paused); it is set once, where the first sentence's `play()` is called, and reset in the test reset. `holdIfPending` already returns early on `gateOwned` or `audio.paused` without retiring, so after a re-play the hook is still registered and a second hold taken before real onset finds `paused === false` and `currentTime === 0` and pauses the element. **The states-table row (the Architect's):** `'playing'` "may arrive queued after the gate's `pause()` or a re-play; not proof of onset; changes no hold state". **A consequence the Architect states:** an element that is truly sounding with its clock still at exactly 0 is paused by a hold; that is correct under the rule. (The old test `p08d_` pinned the opposite and is rewritten to pin this rule.) In the non-media modes (`currentTime` undefined) `holdIfPending` returns early as before. Nothing changes in `speechHold.ts`, `hearingLink.ts`, `SpeechEvent` or any exported signature.

**The sweep rows to add.** Each media handler is a queued call-out that can run stale. **S6 (amended)** `holdIfPending`: a synchronous call-out from a hold being taken; one of the two retirement sites; retires only on a live `currentTime > 0`. **S13** the `play` listener: a queued task that may follow a re-play; `start` once (`_playEventSeen`); reads no hold state; unchanged. **S14** the `playing` listener: a queued task that may follow `pause()` or a re-play; changes no hold or ownership state; diagnostic only (a held utterance records no `bf918:first-audio` because the gate cleared `_dispatchStartedAt`; `sentence-gap` applies only to sentences after the first, which are never held). **S15** the `pause` listener: absorbed by `pauseOwed`, or ignored while `gateOwned`; unchanged. **S16** the `ended` and `error` listeners: recorded while `gateOwned`; unchanged. **S17** the `play()` settlement continuations: tagged with their attempt; unchanged. **S18** the queued ordering `play`, `playing`, `pause()`, re-play, stale `playing`, retake at `k = 0, 1, 2` microtasks: the retake pauses and the clock stays 0 while held.

**Tests (the Architect's spec).** A fake that queues the event separately from the state change is enough (the defect is a queued event racing synchronous state). `FakeAudio` knob **`onsetLag`** (default off, so every existing suite is unchanged): `_startSounding` queues `playing` without moving the clock; a new `advanceClock()` adds 0.1 only if `!paused`. **`p42_`** (G2 single call and G2 pipeline sentence 0): `readyState = 4` and start the play; take a hold (the held-pause runs); release and wait `k = 0, 1, 2` microtasks (the re-play happens); `runMedia()` delivers the stale `playing`; retake the hold (in at least one case through `hearingLink`'s take path); assert `pause` was called again, `paused === true` while held, `advanceClock()` leaves `currentTime === 0` while held, first sound only after the final release, exactly one terminal. Plus one case: the stale `playing` delivered while still paused, then release, re-play and retake. **Revert check:** every case fails on `b2033fc0`'s production. **Mutations:** put the deleted line back; in `holdIfPending` retire on any `currentTime !== 0` without checking `> 0` (an existing test must kill it, or a case is added).

**Properties for the round-5 reviewer (the Architect's).** 1 to 35 are unchanged, as passed for round 4. **36.** No media event is proof of onset. The first-sound hook (`_pendingFirstSound`) is retired only in `_finish` and in `holdIfPending` on a live `!paused && currentTime > 0`. The `playing` handler changes no hold or ownership state. Native evidence: `nativePendingOnset.mjs` gives `{"failures":0}` over 6 cases (single and pipeline, three microtask depths), with `held=true` never paired with `mediaTime>0`, and a retake gives `pausesAfterRetake>=1`. **37.** `FakeAudio`'s `onsetLag` queues `playing` separately from the clock. The `p42_` cases fail on `b2033fc0` production and pass on the candidate. The two mutations above are killed. Suites without the knob are unchanged. **38.** Regression check: rerun the round-4 native probes (property 35's set plus `nativeRetakeSweep.mjs` and `nativeSettledContinuation.mjs`). With no hold, the dispatch still makes 1 status request, 0 gate calls and 0 clearance calls. Re-derive S13 to S18 and the amended S6; leave S1 to S12 alone unless the delta touches them. **Delta-only: yes** (no exported signature, none of `speechHold.ts`'s four names, no `SpeechEvent` change, no new shared function).

**What comes back to the Architect:** a NOT READY round 5; **any finding where a handler infers state from an event** (that triggers `Design: suspect`, whose redesign question would be "should the held-pause path be removed, so that a hold is honoured only at dispatch and an in-flight first sound is a stated limit?"; requeueing would not avoid the onset question); any finding against the stated limits. READY followed by a green gate needs nothing from him. **Recorded, not repaired** (section 17): the Playwright native-media check, before S1 H4 goes live (new, P3), and the three items carried from section 21.
