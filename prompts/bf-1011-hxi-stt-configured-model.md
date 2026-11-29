# BF-1011 — The HXI applies the configured Whisper model and reports the model it actually loaded

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-28
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-28 — Amendments A1 (inference failure) and A2 (sized-file progress), milestone M1b
**Issue:** #1898 (BF number allocated by the issue title; no ceiling run needed)
**Status:** M1 built (`57116d21`). **M1b next** (Amendments A1, A2), then M2.
**Branch / base:** `fix/bf1011-hxi-stt-model-20261128` at main `3e286500`
**Dependencies:** none
**Scope:** UI only (`ui/`). No Python, no `config/system.yaml`, no default changes.
**Estimated tests:** about 30 new or rewritten vitest cases across 2 milestones

One line: `transformersStt.ts` resolves `cognitive.transformers_model` from `GET /api/voice/health` itself, so all four arm paths get it. It sends the worker `init` only once the model is known, retires the worker to change or retry a model, and publishes the model the worker actually loaded (with aggregated download progress, or the error) through a small status store. `ProfileChatTab` and `CameraLiveIndicator` render that store.

---

## Problem

All anchors below were re-verified at `3e286500` (see **Verified Against Codebase**).

1. **Nothing applies the configured model.** `DEFAULT_MODEL = 'Xenova/whisper-tiny.en'` (`ui/src/audio/transformersStt.ts:48`). `_model` starts from it (`:129`) and is reset to it (`:156`). `_setTransformersModel` (`:164-173`) has no production caller; its only callers are in `ui/src/__tests__/transformersStt.bf301.test.tsx:43,201-205`. The worker is created once per page in `armTransformersStt` (`:440-447`), which posts `{type:'init', model:_model}` (`:445`).
2. **Four arm paths, none reading the model:** `ProfileChatTab.tsx:2933` (scoped), `conversationController.ts:327` (legacy), `IntentSurface.tsx:299` (legacy), `useMeetingMic.ts:69` (legacy, injectable `deps.arm`). The shared seam is `transformersStt.ts`.
3. **The worker cannot change or retry a model.** `transformersWorker.ts:41` has its own tiny fallback. `_initialize()` (`:72-89`) caches `_initializing` for the worker's lifetime. The `init` handler (`:100-111`) sets `_model` only while `!_initializing` (`:101`), so a second `init` is ignored. A rejected `_initializing` stays rejected, so the worker can never recover. `transcribe` awaits `_initializing ?? reject` (`:136`).
4. **The UI shows the configured model, not the loaded one.** The tooltip is `Voice input (transformers · ${voiceHealth?.model ?? 'whisper-tiny.en'})` (`ProfileChatTab.tsx:3010`); `voiceHealth` comes from the component's own `GET /api/voice/health` (`:456-471`). `CameraLiveIndicator.tsx:79-103` sets `sttModelLoaded` from `healthy && backend_available`, and `:264-270` labels it "offline STT ready" or "model not loaded". Both are configuration, not a loaded model.
5. **The progress bar uses the wrong unit.** transformers.js 3.8.1 reports `progress` as 0..100 per file: the `ProgressStatusInfo` typedef in `src/utils/core.js:26-34` says "A number between 0 and 100", with `loaded` and `total` bytes, and `src/utils/hub.js:757-760` sends `{ progress: (loaded / total) * 100, loaded, total }`. A model is several files. `ProfileChatTab.tsx:3074-3091` treats `progress` as a 0..1 fraction (`progress < 1`, `Math.round(progress * 100)`), so the bar shows only during the first 1% of each file. The tests pin the wrong unit: `ProfileChatTab.bf301.test.tsx:129-223` (`0.5`, `1.0`) and `transformersStt.bf301.test.tsx:166-179` (`0.42`).
6. **The library sends its own `ready` event first.** `pipelines.js:3505-3509` dispatches `{status:'ready', task, model}` (no `name`) before `pipeline()` resolves. Then the worker posts `{status:'ready', name:_model}` (`transformersWorker.ts:85`). Only the worker's event confirms the pipeline the worker holds.
7. **Server truth exists; do not change it.** `src/probos/routers/voice.py:86` returns `model = config.cognitive.transformers_model` when the engine resolves to transformers, else `None`. `config.py:456-458` says the runtime does not validate the id ("typos surface as a model-load failure in the browser"). `config.py:464` marks the field "Hot-reload", so the configured model can change while a page is open.

**Consequence after the merge (the Captain must know; not Builder work):** once `ui/dist` is rebuilt, the HXI loads whatever `cognitive.transformers_model` says, today `Xenova/whisper-medium.en`. The vessel sends no COOP/COEP headers (`Cross-Origin` and `crossOriginIsolated` appear nowhere in `src/` or `ui/src/`), so onnxruntime-web runs single-threaded. The first load is a large download. This BF makes that load visible, honest and retryable. It does not make it fast.

**Measured on the Captain's machine (2026-11-28, shipped worker from `3e286500`, Chromium, not cross-origin isolated):** with `medium.en` configured, the first load downloads 778 MB (`encoder_model_quantized.onnx` 313.5 MB + `decoder_model_merged_quantized.onnx` 462.7 MB; 39 s cold, 4.4 s warm) and the worker reports `ready`. Then **every transcription fails**: the first after about 28 s, every later one in 90–190 ms (82 of 82 clips single-threaded, 3 of 3 with ONNX threads, also on a warm start). `small.en` and `tiny.en` transcribed all 82 clips. Before Amendment A1 that failure is silent (mic back to idle, nothing shown, for ever); after A1 it is an explicit error naming the model. The measurement table on #1898 (tiny.en, base.en, small.en, medium.en) shows it; **the Captain chooses the model**. Nothing about the model choice is in this contract.

---

## Solution (decisions A–F)

### A. Where the model is resolved: inside `transformersStt.ts`, at arm time

- **Resolver.** `transformersStt.ts` gains a private resolver. It reads the health answer through a *health source*: by default `fetch('/api/voice/health', { signal })`, then `res.ok ? res.json() : throw`. One in-flight read at a time: concurrent callers share its promise. Each read is bounded by `HEALTH_TIMEOUT_MS = 3000`, using `Promise.race` with a timer that is cleared on settle, and the controller is aborted on timeout. A resolve epoch, bumped by `_resetTransformersStt`, fences late results.
- **When it runs.** Every `armTransformersStt` call that creates a **new** owner starts a read, or joins the one in flight. An idempotent re-arm of a live owner (`:424-425`) does not. This picks up the hot-reloadable config without a page reload.
- **Classification** of one read (pure function, `_classifyHealth(json: unknown)`):

  | Health answer | Outcome |
  |---|---|
  | fetch rejects, `!ok`, non-JSON, timeout, not an object, or `engine` not a string | `unreachable` |
  | `engine !== 'transformers'` (e.g. `'browser'`) | `model(DEFAULT_MODEL)` |
  | `engine === 'transformers'`, `model` is `null`, `undefined` or `''` | `model(DEFAULT_MODEL)` |
  | `engine === 'transformers'`, `model` is a string passing `_validModelId` | `model(that id)` |
  | `engine === 'transformers'`, `model` is anything else | `invalid` |

  `_validModelId(value)`: a string of at most 192 chars that matches `^(?:[A-Za-z0-9][A-Za-z0-9._-]{0,95}\/)?[A-Za-z0-9][A-Za-z0-9._-]{0,95}$` and does not contain `..`. It accepts `Xenova/whisper-medium.en` and legacy un-namespaced ids, and rejects paths, URLs, whitespace and traversal.
- **Known model.** A `model(...)` outcome stores `_knownModel`. `unreachable` and `invalid` leave it unchanged, so the next arm re-reads.
- **Deferred init, synchronous arm.** `armTransformersStt` stays synchronous and keeps its return contract. When it creates a session:
  - if `_knownModel` is set, it posts `init` with that model at once, as today;
  - otherwise it creates the worker (so factory failures still throw synchronously, as `voiceE2E.smoke.test.tsx:382-397` requires) with `session.model = null` and posts **no** `init`.
- **No `transcribe` before `init`.** While `session.model === null`, `_dispatch` registers the job as it does today (so processing state shows) and appends the request to `session.queue` instead of posting it. When the model is applied, `init` is posted first and the queue is then flushed in order. A queued entry whose job is no longer in `_jobs`, or whose owner is inactive, is dropped. A post that throws settles its job without text, as `:291-296` does. The queue is capped at `MAX_QUEUED_BEFORE_INIT = 4`; beyond that the job is settled without text and a `console.warn` is logged.
- **Applying an outcome** (`_applyModelOutcome`), against the current `_session`:

  | Session state | `model(M)` | `unreachable` | `invalid` |
  |---|---|---|---|
  | no session | store only | nothing | nothing |
  | awaiting a model (`model === null`) | init with `M` | init with `DEFAULT_MODEL` (the Captain's fallback) | fail the session as `invalid-model`, with no `init` |
  | resident with `M` | nothing | nothing | `console.warn`; keep the resident model |
  | resident with a different model | switch (decision B) | nothing | `console.warn`; keep the resident model |

  A slow health read therefore holds the first `init` for at most 3 s and then loads tiny. The status says so (it names `Xenova/whisper-tiny.en`), and the next arm re-reads and switches when idle. That is the Captain's stated fallback, made visible.
- **Test seams** (the `_setTransformersWorkerOverride` pattern, `:136-140`):
  - `_setTransformersHealthSource(source: (() => Promise<unknown>) | null)` replaces the default fetch.
  - `_primeTransformersModel(): Promise<void>` starts a read, or joins the one in flight, and resolves once its outcome is applied.
  - `_resetTransformersStt` restores the default source, clears `_knownModel` and the in-flight read, and bumps the epoch.
- **`_setTransformersModel` is deleted.** It has no production caller, and it would be a second writer of the model that overrides the configuration. Its test (`transformersStt.bf301.test.tsx:201-205`) is replaced by the configured-model tests.

### B. Switching and retrying: one model per worker; retire the worker to change it

- **One `init` per worker lifetime.** The worker keeps its single-init cache. To change or retry a model, the main thread **retires** the worker and creates a new one. No `reinit` message.
- **Switch rule.** A `model(M)` outcome with `M !== session.model` switches only when **no `_jobs` entry belongs to that session** (`_sessionBusy`).
  - **The switch:** `_retireSession(old)`, then `_createSession(M)`. `init` is posted at once and the status becomes `loading(M)`.
  - **What it does not do:** it cancels no capture. Captures hold no session reference (`_dispatch` reads `_session` at `:262`), so later utterances go to the new worker, which queues them behind its own `_initializing` (`transformersWorker.ts:136`).
  - **When jobs are pending:** nothing happens. The next arm re-reads and retries. A long-lived capture that never re-arms (meeting mic, conversation mode) keeps the old model until its next arm. That is recorded under Risks.
- **`_retireSession(session)`** is factored out of `terminateTransformersStt` (`:476-489`): fence (`_session = null`), `detach()`, post `shutdown`, then `terminate()` after 250 ms via `_retiringWorkers`. `terminateTransformersStt` becomes: retire the current session, cancel every capture (unchanged behaviour), and set the status to `idle`.
- **Failed init is retryable.** When the worker reports `{status:'error'}` for its session, the main thread calls `_failWorker(session, 'load-failed')`:
  - it stops forwarding that worker event raw;
  - `_failWorker` emits exactly one `error` progress event, `{status:'error', name: session.model, file: <reason text>}`;
  - it sets the status to `error(session.model, 'load-failed')`;
  - it cancels captures and terminates the worker, as today at `:364-372`.

  The next arm creates a fresh worker and posts `init` again, with `_knownModel` (same or changed). The worker's stuck rejected `_initializing` becomes unreachable by construction. `_failWorker` uses `session.model`, not the deleted module `_model`.
- **Worker changes (small).**
  - `let _model: string | null = null`; the tiny literal at `:41` is removed.
  - An `init` whose `model` is not a non-empty string posts `{status:'error', file:'Local model initialization rejected: no model id.'}` and does not call `_pipeline`.
  - Header doc: "one `init` per worker lifetime; the main thread retires the worker to change or retry the model (BF-1011)". `_initialize`, `ready` (`:85`) and the error event (`:104-110`) are otherwise unchanged.

### C. Reporting the loaded model: a status store in a new sibling module

- **New `ui/src/audio/transformersSttStatus.ts`.** It holds only state: types and an external store. It imports nothing from `transformersStt.ts`; the dependency runs one way.

  ```ts
  export type TransformersSttFailure = 'load-failed' | 'worker-failed' | 'invalid-model' | 'inference-failed'; // last: Amendment A1
  export type TransformersSttStatus =
    | { readonly state: 'idle' }                       // no worker this page (initial, terminated, reset)
    | { readonly state: 'resolving' }                  // worker created, configured model not yet known
    | { readonly state: 'loading'; readonly model: string; readonly fraction: number | null }
    | { readonly state: 'ready'; readonly model: string }   // model named by the worker's own ready event
    | { readonly state: 'error'; readonly model: string | null; readonly failure: TransformersSttFailure };
  export function getTransformersSttStatus(): TransformersSttStatus;          // stable snapshot object
  export function onTransformersSttStatus(listener: () => void): () => void;  // useSyncExternalStore-shaped
  export function setTransformersSttStatus(next: TransformersSttStatus): void; // writer: transformersStt.ts only
  export function _resetTransformersSttStatus(): void;                         // test seam; back to idle
  ```

  `setTransformersSttStatus` freezes `next`. It notifies only when a field differs (state, model, fraction, failure) and calls listeners via try/catch (Tier 2, as `_emitProgress` at `:241-249`).
- **Why a sibling and not new `transformersStt` exports.** The 17 `ProfileChatTab` test files mock `transformersStt` with a factory. If the component imported a new name from that module, all 17 mocks would need it. With a sibling, **0 mock files change**: in those files the real status store stays `idle`.
- **Owner and writer.** `transformersStt.ts` is the only production writer:
  - creating a session without a model sets `resolving`;
  - posting `init` sets `loading(model, null)`;
  - progress updates `fraction` (decision D);
  - the worker's `ready` event with `name === session.model` (a string) sets `ready(name)`. The library's `ready` (no `name`; `pipelines.js:3505-3509`) and a `ready` naming another model do not mark ready;
  - `_failWorker` sets `error`;
  - `terminateTransformersStt` sets `idle`;
  - `_resetTransformersStt` calls `_resetTransformersSttStatus()`.

  Every write is fenced by `_session === session`.
- **The raw progress stream stays.** `onTransformersProgress` still forwards worker events verbatim, except the worker `error` event, which `_failWorker` re-emits once. `ProfileChatTab`'s error-cancel effect (`:476-490`) keeps using it, so none of the 17 mocks changes.

### D. Progress: aggregated bytes, monotonic, below 1 until ready

> **Superseded by Amendment A2 (2026-11-28).** The rule below counts every byte-bearing file. On the real stream the first such event is a small file with `loaded === total`, so the fraction jumps to 0.99 at about 300 ms and the monotonic `max` holds it there until `ready`. A2 counts only *sized* files. The original text stays for the audit trail; build A2.

- **Per-session table.** Each `WorkerSession` holds `files: Map<string, {loaded, total}>` (at most 64 entries) and `fraction: number`.
- **What counts.** On a `progress` event with a string `file` and finite `loaded >= 0` and `total > 0`, the entry is set to `{loaded: min(loaded, total), total}`. The library may grow `total` when content-length is missing (`hub.js:741-753`); the latest value is used. Events without `loaded`/`total` (old fixtures) do not change the fraction.
- **The fraction.** `raw = Σloaded / Σtotal` over the entries, then `next = min(0.99, max(previous, floor(raw * 100) / 100))`. It never goes down. It stays at most 0.99 while loading, because a later file (e.g. the decoder) may not have started yet when the small files finish. It is quantized to 1%, so React sees at most about 100 updates.
- **Status.** `fraction` is `null` until a byte-bearing event arrives (the bar then shows an empty track with no percentage: nothing is made up). The status leaves `loading` only on the worker's `ready` (complete) or an error.
- **Required real-shape fixture** (producer contract: the `ProgressInfo` typedefs in `core.js:11-50`; file names illustrative). One helper builds a whisper load as the library sends it:
  - `initiate`/`download`/`progress`/`done` for `config.json` (2 KB), `tokenizer.json` (2 MB) and `preprocessor_config.json` (1 KB), completing first;
  - **then** `initiate` and several `progress` events for `onnx/encoder_model_quantized.onnx` (30 MB) and `onnx/decoder_model_merged_quantized.onnx` (50 MB), each with `progress` in 0..100 and byte `loaded`/`total`;
  - the library `{status:'ready', task:'automatic-speech-recognition', model}`;
  - finally the worker `{status:'ready', name}`.

  The fraction must stay ≤ 0.99 after the small files complete, hold while the encoder starts, rise monotonically, and the status must be `ready` only after the last event.

### E. The visible error

- **Where.** In `ProfileChatTab`, inside the mic wrapper `div` (`:2816`, `position: relative`), render `data-testid="bf1011-stt-error"` with `role="status"` when `sttStatus.state === 'error'` and `!micMenuOpen` (the menu uses the same corner, `:3099-3109`). Style it inline in the existing look:
  - `position: absolute; right: 0; bottom: calc(100% + 6px)`, `whiteSpace: nowrap`, `fontSize: 10`, `padding: 2px 6px`, `borderRadius: 3`, `pointerEvents: 'none'`;
  - background `rgba(10, 10, 18, 0.96)`, border `1px solid rgba(240, 176, 96, 0.4)`, colour `#f0b060`;
  - text only: no emoji, no glyph needed.
- **Wording** (one helper `sttFailureText(status)`, also used by the tooltip):
  - `load-failed`: `Speech model ${model} failed to load. Press the mic to retry.`
  - `worker-failed`: `Speech worker for ${model ?? 'the speech model'} stopped. Press the mic to retry.`
  - `invalid-model`: `Configured speech model id is not valid (cognitive.transformers_model). Press the mic to retry.`
  - `inference-failed` (Amendment A1): `Speech model ${model ?? 'the speech model'} loaded but could not transcribe. Press the mic to retry, or configure another model (cognitive.transformers_model).` ("another", not "smaller": the cause is not known.)
- **The cancelled capture.** `_failWorker` cancels every capture at the seam, and ProfileChatTab's existing handler (`:483-487`) also cancels its own and sets listening and processing to false. The mic returns to idle, the input stays empty, and nothing is posted (`voiceE2E.smoke.test.tsx:399-422` already asserts this). The next press arms a fresh worker: that is the retry. The status leaves `error` when the new session sets `loading`.
- **Tooltip** (`:3007-3014`, the transformers line only). The `processing` and `listening` titles and the `aria-label` stay unchanged (tests find the button by label `'Voice input'`).
  - `idle` / `resolving` → `Voice input (transformers · model not loaded yet)`
  - `loading` → `Voice input (transformers · loading ${model} ${pct}%)`, or `… loading ${model})` when `fraction === null`
  - `ready` → `Voice input (transformers · ${model})`, the worker-confirmed id
  - `error` → `Voice input (transformers · ${sttFailureText(status)})`
- **Bar** (`:3073-3098`). It renders when `sttStatus.state === 'loading'`.
  - Keep `data-testid="bf301-progress"`.
  - Add `role="progressbar"`, `aria-label="Loading speech model"`, `aria-valuemin={0}`, `aria-valuemax={100}`, and `aria-valuenow={pct}` only when the fraction is known.
  - Inner width: `${pct}%`, with `pct = Math.round(fraction * 100)` (Amendment A2: `Math.floor(0.57 * 100)` is 56 by float error; fractions are on a 1% grid and at most 0.99, so rounding is exact and never shows 100), or `0%` when the fraction is `null`. The tooltip's `${pct}%` uses the same `pct`.
  - `title`: `Loading STT model ${model}: ${pct}%`, or `Loading STT model ${model}…`.
  - The `transformersProgress` state (`:475`) and its use for the bar are removed. The effect (`:476-490`) keeps only the `error` cancel branch.
- **`CameraLiveIndicator` is in scope, minimally.** It claims a *loaded* model ("offline STT ready") from configuration, which is the same lie the issue's point 2 targets. The fix is a few lines:
  - `sttModelLoaded = useSyncExternalStore(onTransformersSttStatus, getTransformersSttStatus).state === 'ready'`;
  - remove its `/api/voice/health` fetch (`:84-95`);
  - keep its `onTranscribing` import from the legacy `whisperStt` (`:19`, `:96-98`) **untouched**.

  The fact that it pulses from a dead legacy source is a separate defect, recorded as a follow-up below.

### F. Slices

| Milestone | Files | Budget |
|---|---|---|
| **M1: seam and worker** | `transformersSttStatus.ts` (new), `transformersStt.ts`, `transformersWorker.ts`, plus the test edits that M1's async init makes necessary (priming in the six real-STT test files, the smoke `model-error` expectation) and the new seam tests | about 90 tool calls |
| **M1b: repair (Amendments A1, A2)** | `transformersWorker.ts`, `transformersStt.ts`, `transformersSttStatus.ts`, `transformersStt.bf1011.test.tsx`, `transformersStt.bf301.test.tsx`, the moved fixture and its loader | about 60 tool calls |
| **M2: UI consumers** | `ProfileChatTab.tsx`, `CameraLiveIndicator.tsx`, their tests, the smoke chain test (plus the A1 text and the A2 rounding) | about 70 tool calls |

M1 must leave every existing test green on its own: the priming edits belong to M1, not M2. M1b likewise leaves every test green on its own.

### Rejected heavier designs

- **A `reinit` protocol in the worker.** It would need the worker to dispose a resident pipeline mid-life, fence in-flight jobs against the old pipeline and reset `_initializing`. Retiring the worker gets the same result with the existing `_retiringWorkers` machinery.
- **One shared voice-health client for ProfileChatTab and the STT seam.** It would remove one GET per press, but it changes ProfileChatTab's single-argument `fetch('/api/voice/health')`, which `ProfileChatTab.audioControl.test.tsx:718` pins with `toHaveBeenCalledWith('/api/voice/health')`, and about 20 fetch stubs keyed on that URL.
- **Status exports on `transformersStt.ts` itself.** All 17 `vi.mock` factories would need them.
- **Carrying the status over `onTransformersProgress`.** It overloads an existing raw-passthrough contract with a second meaning.
- **Fixed health caching (once per page).** It would miss the hot-reloadable `transformers_model` (`config.py:464`).

---

## Amendments (2026-11-28, after M1 `57116d21`)

Both come from the orchestrator's measurement of the shipped worker bundle (main `3e286500`) in Chromium, page not cross-origin isolated (single-threaded ORT, as on the vessel). They are built as milestone **M1b** on the M1 files, before M2.

### Amendment A1 — a model that loads but cannot transcribe is an explicit, retryable failure

**Finding.** `Xenova/whisper-medium.en` loads, and the worker posts its own `ready`. The first `transcribe` then throws inside the pipeline (ORT logs a numeric code, `"1291151464"`); every later job on that worker fails in 90–190 ms (dead ORT session); 82 of 82 clips, with and without threads, cold and warm. The worker's `catch` (`transformersWorker.ts:166-167`) logs and swallows; `finish('error')` (`:135-141`) posts `transcribing:false` and `complete{outcome:'error'}` and no transcript. The main thread's `complete` branch (`transformersStt.ts:630-631`) only settles the job. So the status stays `ready(medium)`, nothing is shown, and AD-826's empty-transcript counter (`ProfileChatTab.tsx:2925`) never moves. Decision B covers load, worker and invalid-id failures only.

**Decisions.**

1. **The worker names the failure with a fixed code.** `complete` gains an optional `reason: 'inference'`, sent only when the `asr(...)` call itself throws. Input rejections (`:146-147`), a rejected `_initializing`, a missing pipeline (`:150`), shutdown and cancellation carry **no** reason. No exception text crosses the boundary: a fixed literal needs no bounding or sanitising, the UI text is fixed, and the ORT message is a bare number with no diagnostic value to the Captain. (Rejected: up to 120 characters of `String(error)`. Nothing would render it, and library text is a second free-text channel to validate.)
2. **Retire on the first inference failure. No counter.** On a `complete` with `reason === 'inference'` from the current session, the main thread calls `_failWorker(session, 'inference-failed')`. That gives status `error(model, 'inference-failed')` and one raw `error` event naming the model; captures are cancelled and the worker terminated (the M1 `_failWorker` path, `transformersStt.ts:574-583`). The next arm creates a fresh worker, re-reads health, and posts `init` for the configured model: that is the retry. **Why not the proposed second consecutive failure:** the measurement shows a dead session after the first throw, so a second attempt on the same worker has no measured chance of success. Waiting for it would cost the Captain a second lost utterance and one more silent press. It would also add a counter, its reset-on-success state and two mutation rows. **What would change this:** a model measured to fail intermittently and then recover on the same worker. Then add a consecutive-failure counter.
3. **The check runs before the job lookup.** A dead ORT session belongs to the worker, not the job. So the check sits after `_isJobEvent` and the session fence, but before `_jobs.get(...)`. A failure on a job whose capture was already cancelled (PTT released during a 28 s run) still retires the worker.
4. **The validator does not change.** `_isJobEvent` (`:556-563`) keeps accepting `complete` by `outcome`. The only consumer of `reason` is a strict `=== 'inference'`, so any other value is inert. Rejecting the event instead would strand its job (a dropped `complete` never settles). The type gains `reason?: 'inference'`.
5. **AD-826's fall-through does not count inference failures. This is a follow-up.** The fall-through switches the next press to browser speech recognition (`ProfileChatTab.tsx:2957-2963`), which in Chromium may send audio to the browser vendor's service. On a local-model failure, that would silently change where the Captain's audio goes, a routing change nobody has approved. A1 makes the failure explicit and names the remedy (retry, or configure another model) instead. Recorded as follow-up 4.
6. **The UI text** is in decision E (`inference-failed`). `FAILURE_REASON` gains `'inference-failed': 'Local STT model could not transcribe; explicit re-arm can retry.'`

### Amendment A2 — progress counts only sized files

**Finding.** The recorded stream (`Xenova/whisper-small.en`, 125 events decimated from 2,597; values are the producer's own; moved by M1b to the fixture path below) has these properties:

- The five small files report `loaded === total` on **every** event, because the library grows `total` with `loaded` when there is no content-length (`hub.js:741-753`). `tokenizer.json` is even downloaded twice (`initiate` at 47 and 404 ms; progress restarts at 554 ms).
- The two ONNX files report a fixed `total` from their first event, with `loaded < total`: the decoder 156,780,181 B, first event at 738 ms, `done` at 9327; the encoder 92,324,819 B, first event at 884, `done` at 6380. They carry 99% of the bytes.
- The library's `ready` is at 10171 ms and the worker's at 10172: about 0.85 s of session creation after the last file.

M1's `_trackLoad` (`transformersStt.ts:587-610`) reaches `raw = 1.0` on the first small-file event (298 ms), stores 0.99, and the monotonic `max` holds it for the whole load. M1's test #13 pinned exactly that (`transformersStt.bf1011.test.tsx:496`: `expect(states[smallDone]).toEqual(loading(MEDIUM, 0.99))`). Its synthetic fixture (`whisperLoad`, `:131-157`) hid the real ordering and shape.

**Decisions.**

1. **Sized files only.** A file is *sized* when its first `progress` event (string `file`, finite `loaded ≥ 0`, `total > 0`) has `loaded < total`. It stays sized while later events repeat the same `total`. A sized file whose `total` changes becomes unsized for the rest of the session. A file whose first event has `loaded >= total` is unsized from the start: that covers both the grow-with-loaded small files and a cache-hit large file whose only event is `loaded === total`. Unsized files never affect the fraction. Per-file `loaded` is clamped to `[previous, total]`.
2. **The fraction** stays `null` until a sized file has reported. Then it is `Σloaded / Σtotal` over sized files, floored to the 1% grid, never decreasing, and capped at 0.99 until the worker's own `ready`. A second sized file that joins later may stall it but never lowers it. If no sized file remains (all became unsized), it keeps its last value. Writes happen only when the value changes.
3. **Session creation** (both ONNX files done, worker not yet `ready`: about 0.85 s for small.en, up to about 4 s for medium.en judging by its 4.4 s warm start) shows `loading(model, 0.99)`. The bar reads 99% and the tooltip still says **loading**. The bytes are in, the pipeline is not. Holding the last value claims no completion. A separate "preparing" state would add a status variant and UI text for under 5 s; considered and deferred.
4. **Warm (cached) loads** may send no sized event at all. The fraction stays `null` (empty track, no percentage, decision E) and `ready` follows quickly. No number is made up.
5. **Rejected: gate the fraction on every initiated file being `done` or sized.** That would close the case "one ONNX file finishes before the other's first byte". But the library sends no `done` for a missing optional file (`hub.js:537-542` and `:555` return `null` or `handleError` after `initiate` at `:418`), so the bar would freeze for the whole load. The ungated case is recorded as risk R-A2. The recorded stream interleaves the two ONNX downloads from 884 ms on, because the sessions load in parallel.

### Amendment A3 — review round 1 (candidate `3e286500..9a60cf35`, Diff Reviewer verdict NOT READY)

The independent review (gpt-6.1-sol, executed probes against the real Vite worker in Chromium) found four things; all are repaired in one round, with the orchestrator's mutation campaign extended (rows 33 to 35).

1. **P2, ordinary configuration reach: `_validModelId` was looser than its consumer.** transformers.js 3.8.1 rejects an id containing `--`, ending in `.git` or `.ipynb`, or with a segment that starts or ends with `-` or `.` (its `\b` boundaries). Decision A's pinned predicate let such ids through to `pipeline()`, so a misconfigured id ended as `load-failed` ("Press the mic to retry") instead of `invalid-model`; the review ran four such ids through the real worker and each reached four file-loader calls. **Decision A's predicate is replaced:** `_validModelId` mirrors the library's `isValidHfModelId` (`@huggingface/transformers/src/utils/hub.js:193-206`) exactly: the regex `/^(\b[\w\-.]+\b\/)?\b[\w\-.]{1,96}\b$/`, no `..`, no `--`, no `.git` or `.ipynb` suffix, plus the 192-character cap. The check must stay at least as strict as the library's; a transformers.js upgrade (batch F, U2) must re-read it.
2. **P2, reached only by a synchronous status subscriber, a regression: `loading` was published before `init` was posted.** `setTransformersSttStatus` runs subscribers synchronously; one that re-enters the PCM tap sent a `transcribe` to a worker that had not yet been sent its `init`. `_startInit` now sets `session.model`, posts `init`, then publishes `loading`, then flushes the queue. Decision A's rule "no `transcribe` before `init`" now holds for subscribers too.
3. **P2, test gap: the `_session !== session` fence inside `_trackLoad` is not redundant.** `_wireWorker` calls `_emitProgress` (synchronous subscribers) before `_trackLoad`, so a raw-progress subscriber can retire and re-arm the worker in between; without the inner fence the old session's `ready` marks the replacement ready. The campaign had called mutation row 18b an equivalent mutant: that was wrong. A new test pins it.
4. **P3, documentation:** the `fraction` comment in `transformersSttStatus.ts` described the superseded rule (known after any byte-bearing event); it is known once a tracked sized file has reported.

New tests (`transformersStt.bf1011.test.tsx`): `BF-1011 R1: a raw-progress subscriber that replaces the worker cannot mark the replacement ready`; `BF-1011 R1: status subscribers run after init is posted`; the invalid-id test gains `Xenova/whisper--small.en`, `Xenova/whisper-small.`, `Xenova/whisper-small.git`, `Xenova/whisper.ipynb`, `-bad/name`, `a/b/c`, and the accepted-id test gains `Xenova/whisper_small.en`. Mutation rows 33 (pre-R1 predicate), 34 (`loading` before `init`) and 35 (row 18b, the inner fence) must each fail their named test.

### Accepted M1 readings (Builder report on `57116d21`; verified in the code and consistent with decisions B and C)

| Reading | Code |
|---|---|
| `_createSession(model, replacing?)` runs the worker factory **first**, then retires the replaced session. A factory failure at switch time leaves the resident worker alone. This is better than the contract's "retire, then create". | `transformersStt.ts:436-439` |
| `_failWorker` fences and detaches, sets the status, cancels captures, terminates, and emits its single `error` event **last**. | `:574-583` |
| `terminateTransformersStt` retires, sets `idle`, then cancels captures. | `:718-723` |
| Health sources receive an `AbortSignal`: `(signal: AbortSignal) => Promise<unknown>`. | `:152`, `:195-199` |
| `_trackLoad` ignores byte events once the status has left `loading`. Kept in A2. | `:595` |

### M1b · Section 10 — `ui/src/audio/transformersWorker.ts` (A1)

```
<<<<<<< SEARCH
    const finish = (outcome: 'success' | 'error'): void => {
      if (finished) return;
      send({ type: 'transcribing', active: false });
      send({ type: 'complete', outcome });
=======
    const finish = (outcome: 'success' | 'error', reason?: 'inference'): void => {
      if (finished) return;
      send({ type: 'transcribing', active: false });
      // BF-1011 A1: a fixed code, never library or exception text.
      send(reason ? { type: 'complete', outcome, reason } : { type: 'complete', outcome });
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    let outcome: 'success' | 'error' = 'error';
    try {
=======
    let outcome: 'success' | 'error' = 'error';
    // BF-1011 A1: true only while the pipeline call runs, so input rejections and init failures carry no reason.
    let inferring = false;
    try {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
      const out = await asr(msg.samples, {
=======
      inferring = true;
      const out = await asr(msg.samples, {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
      } as Parameters<AutomaticSpeechRecognitionPipeline>[1]);
      const candidate = (out as { text?: unknown })?.text;
=======
      } as Parameters<AutomaticSpeechRecognitionPipeline>[1]);
      inferring = false;
      const candidate = (out as { text?: unknown })?.text;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    } finally {
      finish(outcome);
    }
=======
    } finally {
      finish(outcome, outcome === 'error' && inferring ? 'inference' : undefined);
    }
>>>>>>> REPLACE
```

Header (`:14-16`): add "a `complete` whose pipeline call threw carries `reason: 'inference'` (BF-1011)".

### M1b · Section 11 — `ui/src/audio/transformersSttStatus.ts` and `transformersStt.ts`

1. `transformersSttStatus.ts:16`: add `| 'inference-failed'` to `TransformersSttFailure`.
2. `transformersStt.ts:76-80`: add the `FAILURE_REASON` entry (A1 decision 6).
3. `transformersStt.ts:113`: `| { type: 'complete'; outcome: 'success' | 'error'; reason?: 'inference' }`. `_isJobEvent` is unchanged (A1 decision 4).
4. `_wireWorker` (`:625-626`):

   ```
   <<<<<<< SEARCH
       if (!_isJobEvent(msg)) return;
       const job = _jobs.get(msg.jobId);
   =======
       if (!_isJobEvent(msg)) return;
       if (msg.type === 'complete' && msg.reason === 'inference') {
         // BF-1011 A1: the pipeline threw. The measured failure leaves the ONNX session dead for
         // every later job, so the worker is retired whichever job it was; the next arm retries
         // with a fresh worker for the configured model.
         _failWorker(session, 'inference-failed');
         return;
       }
       const job = _jobs.get(msg.jobId);
   >>>>>>> REPLACE
   ```
5. `WorkerSession.files` (`:143`): `Map<string, { loaded: number; total: number } | 'unsized'>`.
6. Replace `_trackLoad` (`:585-610`) whole:

   ```ts
   // BF-1011 A2: byte fraction over *sized* files only. A file is sized when its first progress
   // event has loaded < total, and stays sized while its total is unchanged. Files whose total grows
   // with loaded (no content-length: the small JSON files) or whose only event is loaded === total
   // (a cache hit) never move the fraction. Monotonic, 1% grid, at most 0.99 until the worker's ready.
   function _trackLoad(session: WorkerSession, event: TransformersProgressEvent): void {
     const model = session.model;
     if (_session !== session || model === null) return;
     if (event.status === 'ready') {
       // The library sends its own ready (no name) before the worker's; only the worker's names the model.
       if (event.name === model) setTransformersSttStatus({ state: 'ready', model });
       return;
     }
     if (getTransformersSttStatus().state !== 'loading') return;
     const { file, loaded, total } = event;
     if (event.status !== 'progress' || typeof file !== 'string' ||
         loaded === undefined || total === undefined || total <= 0) return;
     const entry = session.files.get(file);
     if (entry === undefined) {
       if (session.files.size >= MAX_TRACKED_FILES) return;
       if (loaded >= total) {
         session.files.set(file, 'unsized');
         return;
       }
       session.files.set(file, { loaded, total });
     } else if (entry === 'unsized') {
       return;
     } else if (entry.total !== total) {
       session.files.set(file, 'unsized');
     } else {
       entry.loaded = Math.min(Math.max(entry.loaded, loaded), total);
     }
     let sumLoaded = 0;
     let sumTotal = 0;
     for (const value of session.files.values()) {
       if (value === 'unsized') continue;
       sumLoaded += value.loaded;
       sumTotal += value.total;
     }
     if (sumTotal === 0) return; // no sized file left: keep the last value (null if none yet)
     const next = Math.min(0.99, Math.max(session.fraction ?? 0, Math.floor((sumLoaded / sumTotal) * 100) / 100));
     if (next === session.fraction) return;
     session.fraction = next;
     setTransformersSttStatus({ state: 'loading', model, fraction: next });
   }
   ```

### M1b · Section 12 — the recorded fixture

- **Move** (do not copy; it is untracked) `prompts/_bf1011_progress_stream_whisper_small.json` to `ui/src/__tests__/fixtures/bf1011_progress_stream_whisper_small.json`, byte-identical. Record its sha256 in the report. The `prompts/` copy must not be committed.
- New `ui/src/__tests__/fixtures/bf1011ProgressStream.ts` (not collected as a test: vitest's default include is `*.test.*`/`*.spec.*`, `vitest.config.ts:4-16`). Load it with `?raw` and parse it, as the repo's source-scan tests do (`A2UIFormCard.test.tsx:18`). `tsconfig.json` has no `resolveJsonModule`, and `"types": ["vite/client"]` (`:19`) types `?raw`.

  ```ts
  // BF-1011 A2: the recorded transformers.js 3.8.1 load of Xenova/whisper-small.en (producer values).
  import raw from './bf1011_progress_stream_whisper_small.json?raw';

  export const RECORDED_MODEL = 'Xenova/whisper-small.en';
  const recorded = (JSON.parse(raw) as { events: Array<Record<string, unknown>> }).events;

  /** The events in recorded order, without `t`, with `name`/`model` re-pointed at `model` when present. */
  export function recordedWhisperLoad(model: string = RECORDED_MODEL): Array<Record<string, unknown>> {
    return recorded.map(({ t: _t, ...event }) => ({
      ...event,
      ...(event.name !== undefined ? { name: model } : {}),
      ...(event.model !== undefined ? { model } : {}),
    }));
  }
  ```

### M1b · Section 13 — tests

**`transformersStt.bf1011.test.tsx`.** Delete the `whisperLoad` helper (`:131-157`); it is a helper, not a test. Rewrite #13 with a `// BF-1011 A2:` reason, because the old assertion at `:496` pinned the defect. Add #13b, #13c and #20–#23.

- **13a `recorded whisper-small.en load: null until a sized file, tracks ONNX bytes, ≤0.99, ready last`.** Arm and prime with `RECORDED_MODEL`. Emit `recordedWhisperLoad()` in array order (`t` is non-decreasing) and record the status after each event. **The oracle is independent of the rule under test:** it selects files by the `.onnx` suffix, not by the sized rule.
  - Fixture guard: every `.onnx` progress event of a file repeats that file's first `total`, with first `loaded < total`; every other progress event has `loaded === total`. A re-recorded fixture of another shape then fails loudly.
  - `truth(i)` = Σ latest `.onnx` `loaded` / Σ of both `.onnx` totals, from the fixture.
  - Before the first `.onnx` progress event (index of t = 738), every status is `loading(RECORDED_MODEL, null)`.
  - Between it and the second `.onnx` file's first event (t = 884): `fraction ≤ 0.01`.
  - From then until the worker's `ready`: `truth − 0.01 − 1e-9 ≤ fraction ≤ min(0.99, truth) + 1e-9`.
  - At the first event where `truth ≥ 0.5`, the fraction is in `[0.40, 0.60]`. That is computed in the test; for the reader, it is the decoder event at t = 4790: 128,432,778 / 249,105,000 = 0.5156, so 0.51.
  - The non-null fractions never decrease, and their maximum is ≤ 0.99.
  - The library `ready` (index −2) leaves `loading(RECORDED_MODEL, 0.99)` (session creation, A2 decision 3). Only the last event gives `ready(RECORDED_MODEL)`.
- **13b `unsized shapes never move the fraction`** (`it.each`, synthetic):
  - (i) **Cache hit:** decoder sized to 40/100 (0.40), then `{file:'onnx/encoder_model_quantized.onnx', loaded: 92_324_819, total: 92_324_819}` leaves 0.40.
  - (ii) **Total changes:** file A at 40/100 (0.40), then A reports 300/300. A becomes unsized and the fraction stays 0.40.
  - (iii) **Warm load:** only `loaded === total` events, then both `ready` events. The fraction is `null` throughout and the last state is `ready`.
- **13c `a joining sized file stalls the fraction, never lowers it`.** Emit four events, recording the fraction after each:

  | Event | Σloaded / Σtotal | Fraction |
  |---|---|---|
  | A 50/100 | 50/100 | 0.50 |
  | B 1/1000 | 51/1100 = 0.046 | holds 0.50 |
  | B 650/1000 | 700/1100 = 0.636 | 0.63 |
  | A 100/100 | 750/1100 = 0.682 | 0.68 |

  Assert `[0.5, 0.5, 0.63, 0.68]`. Without the `max`, the second value is 0.04.
- **#14** (events without byte counts) **stays as is**.

New `describe('BF-1011 A1 inference failure')`. Arm, prime, emit the worker `ready`, speak, reply `transcribing:true`, then:

- **20 `an inference failure retires the worker with inference-failed`.** Reply `complete{outcome:'error', reason:'inference'}`.
  - The status is `{state:'error', model, failure:'inference-failed'}`.
  - `onTransformersProgress` receives exactly one `error` event, with `name === model`.
  - The worker is terminated, and the capture is cancelled (as #11 asserts for `load-failed`).
- **21 `an inference failure on a job whose capture was already cancelled still retires the worker`.** Cancel the capture, then reply as in #20; the status is `inference-failed`.
- **22 `a failed job without a reason keeps the worker`** (`it.each`: `complete{outcome:'error'}` with no `reason`, the shape of an input rejection or a failed init; and `reason:'timeout'`, an unknown value that must stay inert under A1 decision 4).
  - The status stays `ready(model)`, with no `error` event and no terminate.
  - The next utterance is posted to the same instance.
- **23 `after inference-failed the next arm re-reads health and inits a fresh worker`.** The health source is called again; `FakeWorker.instances[1].posted[0]` is `{type:'init', model}`; the status is `loading(model, null)`.

**`transformersStt.bf301.test.tsx`**, in `describe('issue1367 actual worker module over MessageChannel')` (`:630`):

- **24 `actual worker reports reason inference only when the pipeline call throws`.**
  - (a) `hoisted.pipeline` resolves an `asr` that rejects with `new Error('1291151464')`. The `complete` reply is `{outcome:'error', reason:'inference'}`, and its keys are exactly `captureId, jobId, sequence, type, outcome, reason` (no exception text).
  - (b) A `sampleRate: 48000` job gives a `complete` with no `reason` key (as at `:740`).
  - (c) A pipeline that rejects at init: the job's `complete` has no `reason` key.

**M1b focused gate:**

```
cd ui; npx vitest run src/__tests__/transformersStt.bf1011.test.tsx src/__tests__/transformersStt.bf301.test.tsx src/audio/__tests__/transformersStt.test.ts src/__tests__/voiceE2E.smoke.test.tsx src/audio/__tests__/conversationController.test.ts src/audio/__tests__/useMeetingMic.test.tsx src/__tests__/IntentSurface.audioRender.test.tsx
cd ui; npx tsc -b
```

`tsc -b` type-checks the `?raw` fixture loader and the `TransformersSttFailure` widening. That widening must not break the exhaustive `Record` at `transformersStt.ts:76`. It writes nothing (`noEmit`).

**M1b budget:** about 60 tool calls.

**The M1b Diff Reviewer must walk these properties:**

1. Every exit of the worker's `transcribe` handler. Only an `asr(...)` throw yields `reason:'inference'`. Input rejection, init rejection, missing pipeline, shutdown and cancellation yield none.
2. No library or exception text reaches any posted message.
3. The order in `_wireWorker`: session fence → `_isJobEvent` → inference check → job lookup.
4. `_failWorker` from a `ready` session leaves the status at `error(model,'inference-failed')` and emits exactly one raw `error` event.
5. The sized/unsized table: the first-event rule, total change, cap at `MAX_TRACKED_FILES`, the empty-sum early return, and no write when unchanged.
6. The 13a oracle selects by `.onnx`, not by the sized rule.
7. The fixture is byte-identical to the measured file (sha256 in the report), and the `prompts/` copy is not staged.
8. The consumers that must accept the change are M2's ProfileChatTab (status kinds) and the 17 mocked ProfileChatTab files. Those mock `transformersStt`, not the status module, so they are unaffected.

---

## Implementation

Both milestones run in this worktree only. `npm run build` writes to `ui/dist` inside this worktree (`vite.config.ts:16-17` `outDir: 'dist'`). Never build into `D:\ProbOS\ui\dist`. **Never stage `config/system.yaml`.** Stage explicit paths only; no `git add -A`.

### M1 · Section 1 — `ui/src/audio/transformersSttStatus.ts` (new)

Implement exactly the API in decision C, with no imports from `./transformersStt`. Export a frozen `IDLE` snapshot for the initial state and reset. The header doc names BF-1011 and the single-writer rule.

### M1 · Section 2 — `ui/src/audio/transformersStt.ts`

1. **Header doc (`:1-29`).** Replace "Worker model fetch fails …" (`:24-26`) with the BF-1011 contract:
   - the configured model is resolved from `/api/voice/health` at arm time;
   - `init` is deferred until it is known;
   - one model per worker, retired to change or retry;
   - the status lives in `./transformersSttStatus`;
   - the fallback to `DEFAULT_MODEL` applies only when the server gives no model or cannot be reached.
2. **Constants.** Keep `DEFAULT_MODEL` (`:48`) **unchanged**. Add `HEALTH_TIMEOUT_MS = 3000`, `MAX_QUEUED_BEFORE_INIT = 4`, `MAX_TRACKED_FILES = 64` and the model-id regex.
3. **`WorkerSession` (`:105-108`).** Add these fields:
   - `model: string | null`
   - `queue: Array<{ job: PendingJob; request: TransformersTranscribeRequest }>`
   - `files: Map<string, { loaded: number; total: number }>`
   - `fraction: number | null`
4. **Remove** `let _model` (`:129`), its reset (`:156`) and `_setTransformersModel` (`:164-173`). Add the module state: `_knownModel: string | null`, `_healthSource`, `_resolving: Promise<void> | null` and `_resolveEpoch: number`.
5. **Add the private functions** from decisions A, B and D:
   - `_defaultHealthSource`, `_classifyHealth`, `_validModelId`;
   - `_resolveConfiguredModel(): Promise<void>` (dedupe, timeout, epoch fence, then `_applyModelOutcome`);
   - `_createSession(model: string | null)`, `_startInit(session, model)` (status `loading`, post `init`; on throw `_failWorker(session, 'worker-failed')`; then flush the queue);
   - `_sessionBusy(session)`, `_retireSession(session)`, `_trackLoad(session, event)`.
6. **`_dispatch` (`:261-297`).** After the job is registered and the re-check at `:286` passes:
   - if `session.model === null`, queue the request (respecting the cap) and return;
   - otherwise post as today.
7. **`_failWorker(session, failure: TransformersSttFailure)` (`:364-372`).**
   - Emit one `{status:'error', name: session.model ?? undefined, file: <reason>}`.
   - Set `error(session.model, failure)`.
   - Keep the existing order of fence, detach, cancel and terminate.

   Callers: worker `error`/`messageerror` → `'worker-failed'`; a worker-reported progress `error` → `'load-failed'`; an `init` post that throws → `'worker-failed'`; an `invalid` outcome on an awaiting session → `'invalid-model'`.
8. **`_wireWorker` progress branch (`:378-381`).**
   - A valid event with `status === 'error'` → `_failWorker(session, 'load-failed')`, then return. It is **not** forwarded raw.
   - Otherwise `_emitProgress(event)`, then `_trackLoad(session, event)`.
9. **`armTransformersStt` (`:422-458`).**
   - Replace `:441-447`: `if (!_session) _createSession(_knownModel)`. A worker factory throw still propagates through the existing `catch` at `:453-456`.
   - After a **new** owner is armed successfully, call `void _resolveConfiguredModel()`.
   - The idempotent early return (`:424-425`) is unchanged and starts no read.
10. **`terminateTransformersStt` (`:476-489`).** Rewrite as retire, then cancel all captures, then status `idle`. The behaviour is otherwise identical (`shutdown`, then `terminate` after 250 ms).
11. **`_resetTransformersStt` (`:143-157`).** Also reset the health source, `_knownModel`, `_resolving`, bump `_resolveEpoch`, and call `_resetTransformersSttStatus()`.
12. **Export** `_setTransformersHealthSource` and `_primeTransformersModel` (test seams, with doc comments in the style of `:131-135`).

### M1 · Section 3 — `ui/src/audio/transformersWorker.ts`

- `:41`: `let _model: string | null = null;`
- `:100-111`: if `!_initializing`, accept `msg.model` only when it is a non-empty string. If none is accepted and `_model === null`, post `{type:'progress', event:{status:'error', file:'Local model initialization rejected: no model id.'}}` and return without calling `_initialize()`.
- `_initialize` must narrow `_model` to a string; add a guard that throws if it is `null`.
- Update the header (`:8-10`) with the one-init-per-lifetime rule.

### M1 · Section 4 — keep the existing real-STT tests green (required by M1's async init)

In each file below, right after `_resetTransformersStt()`, set a source answering `{engine:'transformers', model:'Xenova/whisper-tiny.en'}` and `await _primeTransformersModel()`. That keeps every existing synchronous `init` and `transcribe` assertion valid.

| File | Where |
|---|---|
| `ui/src/__tests__/transformersStt.bf301.test.tsx` | `beforeEach` `:102-109` (make it `async`). The `actualWorkerHarness` tests inherit this prime; only bf301 #19 overrides the source and re-primes inside its own body. |
| `ui/src/audio/__tests__/transformersStt.test.ts` | `beforeEach` `:36-39` |
| `ui/src/__tests__/voiceE2E.smoke.test.tsx` | `beforeEach` `:177-203`. Do **not** inject a source: prime through the default source against the file's own `global.fetch` stub (`:139-165`), so the real `fetch('/api/voice/health')` path is exercised. |
| `ui/src/audio/__tests__/conversationController.test.ts` | `setupCapture` after `:140`, **before** `fetchSpy` (`:159`), whose `toHaveBeenCalledTimes(1)` (`:216`) must not count a health read. Inject the source. |
| `ui/src/audio/__tests__/useMeetingMic.test.tsx` | `setupCapture` after `:58` |
| `ui/src/__tests__/IntentSurface.audioRender.test.tsx` | `setupCapture` after `:34` (fake timers are on; the source resolves through microtasks only) |

Required expectation changes, each with an inline `// BF-1011:` reason. Never delete a test.

- `transformersStt.bf301.test.tsx:201-205` (`_setTransformersModel propagates…`): replace it with "configured model from health reaches the first init".
- `transformersStt.bf301.test.tsx:166-179`: change the fixture to the real unit (`progress: 42, loaded: 42, total: 100, file: 'onnx/encoder_model_quantized.onnx'`). It still asserts verbatim passthrough.
- `voiceE2E.smoke.test.tsx:425`: change `toHaveLength(failure === 'model-error' ? 1 : 2)` to `toHaveLength(2)`, then assert `FakeWorker.instances[1].posted[0]` is `{type:'init', model:'Xenova/whisper-tiny.en'}`. Reason: a failed model init now retires the worker, and the next press retries with a fresh one. The old `1` pinned the defect (a failed worker reused for ever).

### M1 · Section 5 — new seam tests: `ui/src/__tests__/transformersStt.bf1011.test.tsx`

Copy the `FakeWorker` class and the `voiceActivity` mock from `transformersStt.bf301.test.tsx:15-31,48-84`. Every assertion reads observed `postMessage` payloads or the status store, never the source.

1. `cold arm posts no init until health resolves, then init carries the configured id` (source answers `Xenova/whisper-medium.en`; `posted` is empty after the arm; after `_primeTransformersModel()`, `posted[0]` is `{type:'init', model:'Xenova/whisper-medium.en'}`).
2. `utterance before resolution is queued and posted after init` (dispatch while awaiting; the order of `posted` types is `['init','transcribe']`; processing listener gets `[true]` before init).
3. `transcribe never precedes init across a cancelled queued job` (cancel the capture while queued; after resolution `posted` is `['init']` only; the job is settled).
4. `queue cap settles excess jobs without text`.
5. `unreachable health (reject), non-ok, timeout and wrong shape all init DEFAULT_MODEL` (`it.each`; the timeout case uses fake timers and a never-resolving source plus `advanceTimersByTime(3000)`).
6. `engine browser, null model and empty model init DEFAULT_MODEL` (`it.each`).
7. `invalid model id fails the awaiting session as invalid-model with no init` (`'../etc'`, `'a b'`, `'https://x/y'`, 300-char id; status `error(null,'invalid-model')`; worker terminated; next arm with a valid source retries).
8. `changed configured model re-initialises on next arm when idle` (instance 1 `init` tiny; source switches to medium; disarm and re-arm; await; instance 0 gets `shutdown`, instance 1 `posted[0]` init medium; status `loading(medium)`; the armed capture is still armed and its next utterance goes to instance 1).
9. `switch is deferred while a job is pending` (pending job on instance 0; resolution to medium; no new instance, no shutdown; after the job settles and a new arm happens, the switch occurs).
10. `unreachable or invalid answer keeps a resident model` (no shutdown, no new instance).
11. `failed init is retryable with the same and with a changed model` (`it.each`; the worker emits `{status:'error'}`; status `error(model,'load-failed')`; exactly one raw `error` event reaches `onTransformersProgress`, and it names the model; the next arm creates a new instance whose `posted[0]` is init with the same or new model).
12. `ready only from the worker event naming the session model` (the library ready `{status:'ready', task, model}` leaves `loading`; `{status:'ready', name:'other'}` leaves `loading`; `{status:'ready', name: model}` sets `ready(model)`).
13. `real-shape multi-file load: monotonic fraction, ≤0.99 until ready, ready last` (the decision D fixture; record every distinct fraction; assert it never decreases, its maximum is ≤ 0.99, and the state becomes `ready` only after the last event).
14. `progress events without loaded/total leave fraction null`.
15. `stale session events and late resolutions are fenced` (events from a retired worker do not change the status; a resolution settling after `_resetTransformersStt` posts nothing and leaves `idle`).
16. `_resetTransformersStt resets status, known model and health source` (after reset `getTransformersSttStatus().state === 'idle'`, and the next arm defers `init` again).
17. `terminateTransformersStt sets idle and an armed capture re-arms with the known model synchronously`.

Add to the `actual worker module over MessageChannel` describe in `transformersStt.bf301.test.tsx`:

18. `actual worker rejects init without a model id and never calls pipeline` (send `{type:'init'}` through `harness.send`; reply `{type:'progress', event:{status:'error', …}}`; `hoisted.pipeline` not called).
19. `actual worker loads the configured id` (arm with the source answering medium; `hoisted.pipeline` called with `('automatic-speech-recognition', 'Xenova/whisper-medium.en', expect.anything())`; a `ready` reply carries `name: 'Xenova/whisper-medium.en'`; the status is `ready`).

### M1 · Section 6 — one configured-model test per legacy arm path

Give each file's `setupCapture` an optional `{ model = 'Xenova/whisper-tiny.en', prime = true }` argument (the Section 4 priming is its default). Each test below calls `setupCapture({ model: 'Xenova/whisper-medium.en', prime: false })`. Arm through the consumer, `await _primeTransformersModel()` (wrapped in `act` where React is involved), then assert the first `init` payload. Consumer and path:

| Test file | Consumer that must accept | Test name |
|---|---|---|
| `conversationController.test.ts` | `conversationController` (`armConversationMode` → `:327`) | `BF-1011 conversation mode first init carries the configured model` |
| `useMeetingMic.test.tsx` | `useMeetingMic` (`toggleCapture` → `deps.arm` → real `armTransformersStt`) | `BF-1011 meeting mic first init carries the configured model` |
| `IntentSurface.audioRender.test.tsx` | `IntentSurface` (wake-word effect → `:299`) | `BF-1011 wake-word arm first init carries the configured model` |

The scoped path (`ProfileChatTab`) is covered in M2 Section 9.

**M1 focused gate:**

```
cd ui; npx vitest run src/__tests__/transformersStt.bf1011.test.tsx src/__tests__/transformersStt.bf301.test.tsx src/audio/__tests__/transformersStt.test.ts src/audio/__tests__/conversationController.test.ts src/audio/__tests__/conversationController.group.test.ts src/audio/__tests__/useMeetingMic.test.tsx src/__tests__/IntentSurface.audioRender.test.tsx src/__tests__/voiceE2E.smoke.test.tsx
```

### M2 · Section 7 — `ui/src/components/profile/ProfileChatTab.tsx`

- `:1`: add `useSyncExternalStore` to the React import.
- Add `import { getTransformersSttStatus, onTransformersSttStatus, type TransformersSttStatus } from '../../audio/transformersSttStatus';`. **Do not** add any name to the `../../audio/transformersStt` import (`:35-41`). Remove `type TransformersProgressEvent` from it only if it becomes unused.
- In the component: `const sttStatus = useSyncExternalStore(onTransformersSttStatus, getTransformersSttStatus);`
- `:472-490`: delete the `transformersProgress` state. The `onTransformersProgress` effect keeps only the `event.status === 'error' && localCaptureReleaseRef.current` branch.
- Add the module-level helpers `sttFailureText(status)` and `transformersTitle(status)` (decision E). The `:3010` branch becomes `voiceHealth?.engine === 'transformers' ? transformersTitle(sttStatus) :`.
- `:3073-3098`: replace the condition and the maths with decision E's bar.
- Inside the wrapper (`:2816`), after the bar: the `bf1011-stt-error` element (decision E).
- The `voiceHealth` fetch (`:456-471`) and the PTT routing (`:2943-2994`) are **unchanged**.

### M2 · Section 8 — `ui/src/components/perception/CameraLiveIndicator.tsx`

- `:11`: add `useSyncExternalStore`. Import `getTransformersSttStatus` and `onTransformersSttStatus` from `'../../audio/transformersSttStatus'`.
- Replace `useState` `sttModelLoaded` (`:79`) with the derived value from the store.
- In the effect (`:81-103`), delete the `fetch('/api/voice/health')` chain (`:84-95`). Keep the `onTranscribing` subscription and its cleanup byte-for-byte.
- Labels (`:264-270`) and styles unchanged. `whisperStt.test.ts:167-171` (a source scan for `perception-stt-badge` and `'#f0b060'`) must still pass. Do not edit it.

### M2 · Section 9 — UI tests

**`ui/src/__tests__/ProfileChatTab.bf301.test.tsx`.** It keeps its `transformersStt` mock; it drives the **real** status store via `setTransformersSttStatus`, and calls `_resetTransformersSttStatus()` in `beforeEach`. Rewrite, with `// BF-1011:` reasons:

- `:129-151`: `loading fraction 0.5 renders the bar at 50% with aria-valuenow 50`.
- `:153-176`: `ready clears the bar`.
- `:204-223`: `loading 0.99 renders 99%; the bar never renders outside loading` (the old "progress=1.0 hides" pinned the fraction unit).
- `:243-257`: `tooltip names the loaded model, not the configured one`. Health answers `Xenova/whisper-medium.en`, the status is `ready('Xenova/whisper-tiny.en')`, and the title contains `whisper-tiny.en` and not `whisper-medium.en`.

Add:

- `tooltip says model not loaded yet before any load`;
- `tooltip and bar say loading with percent`;
- `loading with null fraction shows an empty track and no percent`;
- `loading 0.57 renders 57% in the bar, aria-valuenow and title` (A2: `Math.round`; `Math.floor` would give 56);
- `error renders bf1011-stt-error naming the model for each failure kind` (`it.each` over all four kinds, including `inference-failed` with its exact decision E text);
- `error badge hidden while the mic menu is open`.

**`ui/src/__tests__/voiceE2E.smoke.test.tsx`.** Add `BF-1011 chain: configured model → init → real-shape progress → bar → ready → tooltip; failure → visible error → retry`. Real `ProfileChatTab` and real `transformersStt`; give `setDefaultFetch` (`:139`) an optional `model` argument (default `'Xenova/whisper-tiny.en'`) and call it with `Xenova/whisper-medium.en`; **reset without priming** for this test (at its start call `_resetTransformersStt()`, then set the worker override again, so the beforeEach prime is undone). Steps:

1. click; `posted` is empty;
2. `await flushMicrotasks()`; `posted[0]` is init medium;
3. emit `recordedWhisperLoad('Xenova/whisper-medium.en')` (M1b fixture loader) up to but excluding the worker's `ready`, in parts. Before the first `.onnx` progress event the bar has no `aria-valuenow`; afterwards `aria-valuenow` never decreases and stays ≤ 99;
4. emit the worker ready; the bar disappears and the title contains `whisper-medium.en`;
5. second sub-case (load failure): emit `{status:'error'}`; the mic is idle, `bf1011-stt-error` contains `Xenova/whisper-medium.en`, the input is empty and nothing is POSTed; click again; `FakeWorker.instances[1].posted[0]` is init medium;
6. third sub-case (A1, inference failure): after step 4, speak; the worker replies `transcribing:true` then `complete{outcome:'error', reason:'inference'}`. The mic is idle, `bf1011-stt-error` contains `loaded but could not transcribe` and `Xenova/whisper-medium.en`, the input is empty and nothing is POSTed. Click again: a new instance's `posted[0]` is init medium.

**`ui/src/components/perception/__tests__/CameraLiveIndicator.bf1011.test.tsx` (new).** Render as `CameraLiveIndicator.test.tsx` does, with the camera active and the settings snapshot `cognitive.offline_stt_enabled: true`. The `fetch` stub reports `healthy:true, backend_available:true`. Assertions:

- `perception-stt-badge` has `data-model-loaded="false"` and the aria-label `offline STT armed; model not loaded` while the status is `idle`, `loading` and `error`;
- after `setTransformersSttStatus({state:'ready', model})` it has `data-model-loaded="true"` and `offline STT ready`;
- `fetch` is never called with `/api/voice/health` by this component.

**M2 focused gate** (`ProfileChatTab` matches every ProfileChatTab test file, including the 17 that mock the seam):

```
cd ui; npx vitest run ProfileChatTab src/__tests__/voiceE2E.smoke.test.tsx src/components/perception/__tests__/CameraLiveIndicator src/audio/__tests__/whisperStt.test.ts
cd ui; npm run build
```

`npm run build` is `tsc -b && vite build` (`package.json:8`); it runs once at the end of M2 and writes to this worktree's `ui/dist` only.

---

## Mutation rows (campaign of record runs on the frozen candidate)

Revert one behaviour at a time. The named test must fail.

| # | Mutation | Must fail |
|---|---|---|
| 1 | `_startInit` always posts `DEFAULT_MODEL` | bf1011 #1, #8, #19; the three Section 6 tests; smoke chain |
| 2 | `_createSession` posts `init` with `DEFAULT_MODEL` when `_knownModel` is null (no deferral) | bf1011 #1, #2 |
| 3 | `_dispatch` posts while `session.model === null` (no queue) | bf1011 #2, #3 |
| 4 | Flush ignores a cancelled job (posts it anyway) | bf1011 #3 |
| 5 | No queue cap | bf1011 #4 |
| 6 | `unreachable` leaves the session awaiting (no fallback) | bf1011 #5 |
| 7 | `_classifyHealth` returns `model(raw)` for `engine:'browser'` or an empty model | bf1011 #6 |
| 8 | `_validModelId` always true | bf1011 #7 |
| 9 | No switch on a changed model | bf1011 #8 |
| 10 | Switch ignores `_sessionBusy` | bf1011 #9 |
| 11 | `unreachable` on a resident session switches to `DEFAULT_MODEL` | bf1011 #10 |
| 12 | Worker-reported `error` does not call `_failWorker` (session kept) | bf1011 #11; smoke `model-error` (`instances` length 2) |
| 13 | `_failWorker` emits two error events (raw forward kept) | bf1011 #11 |
| 14 | `ready` accepted without `name === session.model` | bf1011 #12 |
| 15 | Fraction from `progress / 100` of the latest event (per-file, no bytes) | bf1011 #13a |
| 16 | Remove the monotonic `max` | bf1011 #13c |
| 17 | Remove the 0.99 cap | bf1011 #13a (at t = 9086 `truth` is 1) |
| 16a | **M1's pinned logic restored** (every byte-bearing file counted, latest `total`) | bf1011 #13a (non-null at t = 298), #13b (i) |
| 16b | A file whose first event has `loaded === total` counted as sized | bf1011 #13a, #13b (i) |
| 16c | A sized file keeps counting after its `total` changes (latest `total` used) | bf1011 #13b (ii) |
| 16d | No sized file left returns `fraction: 0.99` or `null` instead of keeping the last value | bf1011 #13b (ii) |
| 18 | Status writes not fenced by `_session === session`, or the resolve epoch not checked | bf1011 #15 |
| 19 | `_resetTransformersStt` skips the status, known-model or source reset | bf1011 #16 |
| 20 | Worker keeps a tiny fallback for an `init` without a model | bf1011 #18 |
| 21 | ProfileChatTab title uses `voiceHealth.model` again | ProfileChatTab.bf301 "tooltip names the loaded model" |
| 22 | Bar width `Math.round(fraction)` (unit slip) | ProfileChatTab.bf301 "50%" |
| 23 | Error badge not rendered | ProfileChatTab.bf301 error `it.each`; smoke chain |
| 24 | CameraLiveIndicator back to health-derived `sttModelLoaded` | CameraLiveIndicator.bf1011 |
| 25 | Worker sends `reason:'inference'` on every `'error'` outcome (input rejection, failed init) | bf301 #24 (b), (c) |
| 26 | Worker omits `reason` when `asr(...)` throws | bf301 #24 (a) (the only test that runs the real worker; bf1011 and smoke use `FakeWorker`) |
| 27 | Worker puts `String(error)` in `complete` | bf301 #24 (a) (exact key set) |
| 28 | Main thread ignores `reason` (settles only, as M1) | bf1011 #20; smoke step 6 |
| 29 | Inference check moved after the job lookup | bf1011 #21 |
| 30 | Inference check matches any truthy `reason` | bf1011 #22 (`'timeout'`) |
| 31 | `_failWorker(session, 'load-failed')` used for inference | bf1011 #20 (failure kind); ProfileChatTab `it.each` text |
| 32 | ProfileChatTab `pct` back to `Math.floor` | ProfileChatTab.bf301 "57%" |

---

## Section audit (the Builder fills this in its report)

| Section | Spec item | Code location | Test |
|---|---|---|---|
| 1 | status store API, freeze, change-only notify, no `transformersStt` import | | bf1011 #12, #16 |
| 2.5–2.9 | resolver, classification, deferral, queue, switch, retire, fail, track | | bf1011 #1–#17 |
| 2.4 | `_setTransformersModel` and `_model` removed | | grep shows none |
| 3 | worker null model, rejecting `init` without a model | | bf301 #18, #19 |
| 4 | priming in 6 files; 3 expectation changes with reasons | | M1 gate green |
| 6 | three per-path tests | | names above |
| 7 | title, bar, error badge, effect trimmed, no new `transformersStt` import | | ProfileChatTab.bf301 |
| 8 | CameraLiveIndicator status-derived, fetch removed, `whisperStt` untouched | | CameraLiveIndicator.bf1011 |
| 9 | smoke chain test (steps 1–6) | | voiceE2E.smoke |
| 10 | worker `reason:'inference'` only on an `asr` throw | | bf301 #24 |
| 11 | `inference-failed` kind, `FAILURE_REASON`, type, check before the job lookup, sized-file `_trackLoad` | | bf1011 #13a–c, #20–#23 |
| 12 | fixture moved byte-identical (sha256), loader via `?raw`, `prompts/` copy unstaged | | bf1011 #13a |

---

## What This Does NOT Change

- Python, `src/probos/routers/voice.py`, `config.py`, `config/system.yaml`. Never stage `config/system.yaml`.
- `DEFAULT_MODEL` and every other default.
- The model choice (the Captain decides from the parallel measurement table on #1898; not Builder work).
- VAD and pre-roll (BF-310), server-side STT (AD-1371 / #1897 S3), other engines, WebGPU (`device`/`dtype` are not added to the pipeline options), COOP/COEP headers.
- ProfileChatTab's own health fetch, its engine routing (AD-760 / AD-826 counters), and the `aria-label`s.
- The legacy `whisperStt.ts` and CameraLiveIndicator's `onTranscribing` import from it.
- The 17 `vi.mock('…/transformersStt')` factories: **0 of them change**.
- The `components/ui` primitives (AD-1202). None exist (`ui/src/components/ui/` is absent), so the states are built inline.

## Follow-ups to record on #1898 (not built here)

1. CameraLiveIndicator's transcribing pulse subscribes to the legacy `whisperStt.onTranscribing` (`:19`, `:96-98`), which the transformers path never drives.
2. `IntentSurface` wake-word mode and the meeting mic have no on-surface STT error display. The status store is visible only where ProfileChatTab or CameraLiveIndicator is mounted.
3. A long-lived capture keeps the old model until its next arm (decision B).
4. (A1) Whether an inference failure should count towards AD-826's browser-speech fall-through. Not adopted: it would silently change where the Captain's audio goes. It needs a Captain decision on routing.
5. (A1) The cause of `medium.en`'s ORT failure under transformers.js 3.8.1 (ORT exception code `1291151464`, encoder finishes, failure in the model run). Not fixable here. A candidate for an upstream report once reproduced outside ProbOS.
6. (A2, risk R-A2) If one sized ONNX file finished before the other's first byte, the bar could read 99% while the second downloads. The library loads the sessions in parallel, and the recorded stream interleaves them, so this is not observed. Revisit if a re-recorded stream shows sequential downloads.

## Tracking

- `PROGRESS.md`: one top entry, `**BF-1011 (2026-11-28), #1898 -- the HXI applies the configured Whisper model and reports the model it loaded.**`, with bullets for: the resolver and deferral, the retire-to-switch and retry, the status store and the sized-file progress (A2), the explicit `inference-failed` retirement (A1), the UI consumers, and **Not claimed:** model choice, load speed on CPU, WebGPU, and a fix for `medium.en`'s inference failure.
- `docs/development/roadmap.md`: no row (its table lists only bugs deliberately left unfixed).
- `DECISIONS.md`: none.

## Acceptance Criteria

1. With a health answer of `Xenova/whisper-medium.en`, the first `init` posted by each of the four arm paths carries that id (bf1011 #1, the three Section 6 tests, the smoke chain).
2. No `transcribe` is ever posted to a worker before its `init` (bf1011 #2, #3).
3. Unreachable, slow, `browser`, `null` and empty answers load `DEFAULT_MODEL`. An invalid id loads nothing and shows `invalid-model` (bf1011 #5–#7).
4. A changed configured model re-initialises on the next arm when idle, and is deferred while a job is pending (bf1011 #8, #9).
5. A failed init shows an error naming the model, returns the capture to idle without text, does not fall back to tiny, and retries on the next arm (bf1011 #11, smoke chain, smoke `model-error`).
6. The tooltip names the model from the worker's own `ready` event. While loading it says "loading" with a percentage computed from **sized files only**: `null` until one reports, then tracking the ONNX bytes within 1% on the recorded whisper-small.en stream, monotonic, at most 99%. On error it names the failed model (bf1011 #13a–c, ProfileChatTab.bf301, smoke chain).
6a. (A1) A `transcribe` whose pipeline call throws retires the worker at once. The status becomes `error(model,'inference-failed')`, the UI shows `loaded but could not transcribe` with the model id, the capture returns to idle without text, and the next press re-reads health and inits a fresh worker. Input rejections, failed inits and unknown reasons do not retire the worker (bf1011 #20–#23, bf301 #24, smoke step 6).
7. CameraLiveIndicator says "offline STT ready" only when the status is `ready` (CameraLiveIndicator.bf1011).
8. All three focused gates (M1, M1b, M2) are green, `npx tsc -b` passes at M1b, and `npm run build` succeeds in this worktree. Every mutation row fails its named test.
9. `git diff --cached --stat` lists only files named in this prompt (plus `PROGRESS.md`). `config/system.yaml` and `prompts/_bf1011_progress_stream_whisper_small.json` are not staged.
10. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

---

## Verified Against Codebase (2026-11-28)

Worktree `D:\ProbOS-worktrees\speech-bf1011` at `3e286500` (`git log --oneline -3`: `3e286500 Merge pull request #1894 …`); `git status --short` was clean. Tools: Read, Grep, Glob. Line content quoted from the reads.

```
Read ui/src/audio/transformersStt.ts (whole, 551 lines)
  48:  const DEFAULT_MODEL = 'Xenova/whisper-tiny.en';
  105-108: interface WorkerSession { readonly worker: Worker; detach: () => void; }
  129: let _model = DEFAULT_MODEL;          156: _model = DEFAULT_MODEL;
  164-173: _setTransformersModel(model) … "Call sites may read ``voiceHealth.model``"
  262: const session = _session;            286: if (!owner.active || _session !== session …) return;
  364-372: _failWorker … _emitProgress({ status: 'error', name: _model, file: 'Local STT worker unavailable; …' })
  378-381: if (msg.type === 'progress' && _validProgress(msg.event)) { _emitProgress(msg.event); return; }
  424-425: const existing = _captures.get(scope); if (existing) return …
  441-447: if (!_session) { … _session = session; _wireWorker(session); try { session.worker.postMessage({ type: 'init', model: _model }); } …
  476-489: terminateTransformersStt … postMessage({ type: 'shutdown' }) … setTimeout(…, 250)
  536-541: export function onTransformersProgress(listener)
Read ui/src/audio/transformersWorker.ts (whole, 173 lines)
  41:  let _model = 'Xenova/whisper-tiny.en';
  72-89: _initialize() { if (_initializing) return _initializing; … _post({ type: 'progress', event: { status: 'ready', name: _model } });
  101: if (!_initializing) _model = typeof msg.model === 'string' && msg.model.length > 0 ? msg.model : _model;
  136: const asr = _asr ?? await (_initializing ?? Promise.reject(new Error('Local model not initialized.')));
Grep "transformersStt|armWhisperStt|armTransformersStt" ui/src (non-test)
  conversationController.ts:327: _whisperUnsubArmed = armWhisperStt();
  IntentSurface.tsx:299: const unarm = armWhisperStt();
  useMeetingMic.ts:69: const arm = opts.deps?.arm ?? armTransformersStt;
  ProfileChatTab.tsx:2933: if (!released && current()) retain(armWhisperStt(scope));
Grep ProfileChatTab.tsx
  1:   import { useState, useRef, useEffect, useCallback, type Ref } from 'react';
  21-27: interface VoiceHealth { … model?: string; }
  36-41: import { armTransformersStt as armWhisperStt, … onTransformersProgress, type TransformersProgressEvent } from '../../audio/transformersStt';
  456-471: const [voiceHealth, …]; … await fetch('/api/voice/health');
  475: const [transformersProgress, setTransformersProgress] = useState<TransformersProgressEvent | null>(null);
  483-487: if (event.status === 'error' && localCaptureReleaseRef.current) { cancelCapture(); …
  2816: <div style={{ position: 'relative', display: 'inline-flex', alignItems: 'center' }}>
  3010: voiceHealth?.engine === 'transformers' ? `Voice input (transformers · ${voiceHealth?.model ?? 'whisper-tiny.en'})` :
  3074: {transformersProgress && transformersProgress.progress !== undefined && transformersProgress.progress < 1 && (
  3087/3091: Math.round((transformersProgress.progress ?? 0) * 100)
  3099-3109: {micMenuOpen && ( <div … position: 'absolute', right: 0, bottom: 'calc(100% + 6px)'
Read CameraLiveIndicator.tsx
  11: import { useEffect, useState } from 'react';     19: import { onTranscribing } from '../../audio/whisperStt';
  79: const [sttModelLoaded, setSttModelLoaded] = useState(false);
  88-91: fetch('/api/voice/health') … setSttModelLoaded(Boolean(j?.healthy && j?.backend_available));
  264-270: 'offline STT armed; model not loaded' / 'offline STT transcribing' / 'offline STT ready'
Read src/probos/routers/voice.py:86
  model = config.cognitive.transformers_model if resolved_engine == "transformers" else None
Read src/probos/config.py:456-466
  "The runtime does NOT validate the model id against the HF hub" … "Hot-reload."
Grep "vi.mock(['\"][./]*(audio/)?transformersStt['\"]" ui/src → 20 files: 17 ProfileChatTab.* + useMeetingMic.test.tsx, conversationController.test.ts, conversationController.group.test.ts
Grep "onTransformersProgress" ui/src (count) → 1 in each of the 17 ProfileChatTab test files
Grep "_setTransformersWorkerOverride\(|importActual…transformersStt" ui/src → real-STT tests:
  transformersStt.bf301.test.tsx, audio/__tests__/transformersStt.test.ts, voiceE2E.smoke.test.tsx,
  conversationController.test.ts (139,158), useMeetingMic.test.tsx (57,78), IntentSurface.audioRender.test.tsx (33,65)
Read conversationController.test.ts:159,216
  const fetchSpy = vi.spyOn(global, 'fetch').mockResolvedValue(chatResponse(…));
  expect(capture.fetchSpy).toHaveBeenCalledTimes(1);
Grep ProfileChatTab.audioControl.test.tsx:718
  await waitFor(() => expect(global.fetch).toHaveBeenCalledWith('/api/voice/health'));
Read voiceE2E.smoke.test.tsx:399-426
  414: if (failure === 'model-error') worker.emit({ type: 'progress', event: { status: 'error' } });
  425: expect(FakeWorker.instances).toHaveLength(failure === 'model-error' ? 1 : 2);
Read voiceE2E.smoke.test.tsx:511-516
  fireEvent.click(micButton); expect(FakeWorker.instances).toHaveLength(1); expect(…posted[0]).toMatchObject({ type: 'init', model: 'Xenova/whisper-tiny.en' });
Read ProfileChatTab.bf301.test.tsx:145,220,256
  progress: 0.5 … progress: 1.0 … toContain('whisper-tiny.en')
Read transformersStt.bf301.test.tsx:174,201-205
  progress: 0.42 … _setTransformersModel('Xenova/whisper-base.en')
Read whisperStt.test.ts:167-171
  expect(cameraLiveIndicatorSource).toContain('perception-stt-badge'); … toContain("'#f0b060'")
Grep ui/package.json  8: "build": "tsc -b && vite build"   16: "@huggingface/transformers": "^3.8.1"   27: "react": "^19.0.0"
Grep ui/vite.config.ts 17: outDir: 'dist',
Grep ui/tsconfig.json 14: "strict": true   15: "noUnusedLocals": false
```

Library (read from `D:\ProbOS-worktrees\speech-hxi-arch\ui\node_modules\@huggingface\transformers\`, `package.json:3` `"version": "3.8.1"`; this worktree has no `node_modules`):

```
src/utils/core.js:26-34  ProgressStatusInfo … @property {number} progress A number between 0 and 100. … loaded … total
src/utils/core.js:43-47  ReadyProgressInfo … @property {string} task … @property {string} model
src/utils/hub.js:597-604 (Firefox cache path) progress: 100, loaded: buffer.length, total: buffer.length
src/utils/hub.js:741-760 if (newLoaded > total) { total = newLoaded; … } const progress = (loaded / total) * 100; progress_callback({ progress, loaded, total });
src/pipelines.js:3505-3509 dispatchCallback(progress_callback, { 'status': 'ready', 'task': task, 'model': model });
```

## Verified Against Codebase — Amendments A1/A2 (2026-11-28, at `57116d21`)

Worktree `D:\ProbOS-worktrees\speech-bf1011`. `git log --oneline -4` gives `57116d21` (M1), `1a938c4c` (contract), `3e286500`. `git status --short` shows only `?? prompts/_bf1011_progress_stream_whisper_small.json`. Tools: Read, Grep, Glob.

```
Read ui/src/audio/transformersWorker.ts:1-185
  44:  let _model: string | null = null;
  75-93: _initialize() … _post({ type: 'progress', event: { status: 'ready', name: model } });
  135-141: const finish = (outcome: 'success' | 'error'): void => { … send({ type: 'complete', outcome }); …
  143: let outcome: 'success' | 'error' = 'error';
  146-147: if (!(msg.samples instanceof Float32Array) || … msg.sampleRate !== 16000) return;
  148: const asr = _asr ?? await (_initializing ?? Promise.reject(…));
  150: if (!asr) throw new Error('Local model initialization returned no pipeline.');
  151: const out = await asr(msg.samples, {        161: } as Parameters<AutomaticSpeechRecognitionPipeline>[1]);
  166-170: } catch { console.warn('Local STT inference or initialization failed; …'); } finally { finish(outcome); }
Read ui/src/audio/transformersStt.ts:70-154, 256-280, 415-675; Grep :195-199, :718-723
  76-80: const FAILURE_REASON: Record<TransformersSttFailure, string> = { 'load-failed' … 'invalid-model' … };
  113: | { type: 'complete'; outcome: 'success' | 'error' }
  143: files: Map<string, { loaded: number; total: number }>;     152: type HealthSource = (signal: AbortSignal) => Promise<unknown>;
  436-439: // The factory runs first … const worker = (…)(); if (replacing) _retireSession(replacing);
  556-563: _isJobEvent … (value.type === 'complete' && (value.outcome === 'success' || value.outcome === 'error'))
  574-583: _failWorker: _session = null; detach; setTransformersSttStatus({ state:'error', … }); cancel; terminate; _emitProgress(…)
  595: if (getTransformersSttStatus().state !== 'loading') return;
  600: session.files.set(file, { loaded: Math.min(loaded, total), total });
  607: const next = Math.min(0.99, Math.max(session.fraction ?? 0, Math.floor((sumLoaded / sumTotal) * 100) / 100));
  625-631: if (!_isJobEvent(msg)) return; const job = _jobs.get(msg.jobId); … if (msg.type === 'complete') { _settleJob(job); }
  718-723: terminateTransformersStt: _retireSession; setTransformersSttStatus(IDLE); cancel captures
Grep ui/src/audio/transformersSttStatus.ts
  16: export type TransformersSttFailure = 'load-failed' | 'worker-failed' | 'invalid-model';
Read ui/src/__tests__/transformersStt.bf1011.test.tsx:90-176, 472-499
  131-157: function whisperLoad(model) … small('config.json' …) … then encoder/decoder steps (synthetic order)
  496: expect(states[smallDone]).toEqual(loading(MEDIUM, 0.99));   ← pins the A2 defect
Grep ui/src/__tests__/transformersStt.bf301.test.tsx
  630: describe('issue1367 actual worker module over MessageChannel', () => {
  740: harness.send({ ...job, jobId: `${job.jobId}-rate`, sampleRate: 48000 });
Grep "outcome: 'error'" ui/src → conversationController.test.ts:215, useMeetingMic.test.tsx:138,
  IntentSurface.audioRender.test.tsx:129, transformersStt.bf301.test.tsx:386 (none carries a reason: unaffected by A1)
Read ui/src/components/profile/ProfileChatTab.tsx:2950-2965; Grep emptyWhisperCountRef
  421: const emptyWhisperCountRef = useRef(0);   2925: emptyWhisperCountRef.current = meaningful ? 0 : … + 1;
  2957-2963: if (emptyWhisperCountRef.current >= 2) { … startBrowserCapture(false); return; }
Read ui/tsconfig.json   19: "types": ["vite/client"]   21: "include": ["src"]   (no resolveJsonModule)
Read ui/vitest.config.ts:4-16 (no custom include: default *.test.* / *.spec.*)
Grep "\?raw'" ui/src → A2UIFormCard.test.tsx:18: import cardSource from '../A2UIFormCard.tsx?raw';
Glob ui/src/__tests__/fixtures/** → none (M1b creates the directory)
Read prompts/_bf1011_progress_stream_whisper_small.json (125 events)
  298: tokenizer_config.json loaded 835 total 835   738: decoder loaded 14480 total 156780181
  884: encoder loaded 15519 total 92324819          4790: decoder 64825382 (+ encoder 63607396 @4725 → 0.5156)
  6380: encoder done   9086: decoder 156780181/156780181   9327: decoder done
  10171: {status:'ready', task, model}   10172: {status:'ready', name}
  554-563: tokenizer.json re-download, loaded restarts at 138495 with total === loaded
```

Library (`D:\ProbOS-worktrees\speech-hxi-arch\ui\node_modules\@huggingface\transformers\src\utils\hub.js`, 3.8.1):

```
418: status: 'initiate'    537-542: if (fatal) { … } else return null    555: return handleError(response.status, remoteURL, fatal);
572: status: 'download'    651: status: 'done'      (a non-fatal missing file returns before 'done': A2 decision 5)
```

## Absence Verified (2026-11-28)

```
CLAIM: (A1) no consumer of a failed job's reason exists today; complete only settles
RUN:   Read transformersStt.ts:625-643; Grep (case-sensitive, pattern included `reason`) ui/src/audio/transformersStt.ts
FOUND: no lowercase `reason`; the only hits were FAILURE_REASON at :76 and :582 (the progress `file` text)
HOLDS: yes

CLAIM: (A2) no existing test fixture directory to collide with
RUN:   Glob ui/src/__tests__/fixtures/**
FOUND: none
HOLDS: yes
```

```
CLAIM: _setTransformersModel has no production caller
RUN:   Grep "_setTransformersModel" ui/src
FOUND: transformersStt.ts:164-173 (definition, docstring), transformersStt.bf301.test.tsx:43,201-202
HOLDS: yes

CLAIM: the vessel sends no COOP/COEP headers; the page never checks isolation
RUN:   Grep "Cross-Origin|crossOriginIsolated" src/**/*.py, ui/src/**/*.{ts,tsx}, ui/vite.config.ts
FOUND: none
HOLDS: yes

CLAIM: no components/ui primitive layer exists
RUN:   Glob ui/src/components/ui/**
FOUND: none
HOLDS: yes

CLAIM: no test asserts CameraLiveIndicator's STT badge behaviour
RUN:   Grep -i "stt|fetch|offline_stt" components/perception/__tests__/CameraLiveIndicator*.test.tsx; Grep "perception-stt-badge|model-loaded|offline STT" **/__tests__/**
FOUND: CameraLiveIndicator.perAgent.test.tsx:103-105 (generic fetch stub); whisperStt.test.ts:169 (source scan only)
HOLDS: yes

CLAIM: nothing outside ProfileChatTab consumes onTransformersProgress in production
RUN:   Grep "onTransformersProgress" ui/src (count)
FOUND: transformersStt.ts:2, ProfileChatTab.tsx:2, test files only otherwise
HOLDS: yes

CLAIM: the server does not validate transformers_model
RUN:   Read config.py:455-466
FOUND: "The runtime does NOT validate the model id against the HF hub"
HOLDS: yes (client-side _validModelId is the only shape check)
```

## Prior Art and Blind Spots

- **Internal.** This BF builds on BF-301 (#775: transformers.js worker, honest-degrade on a failed fetch), BF-320 (#789: worker resident across arms; the retire-to-switch rule keeps residency for an unchanged model), issue #1367 (capture, job and session fencing; reused for the queue and the stale-session guards) and BF-310 (pre-roll; untouched).
- **External.** Not searched. This is a bug fix in ProbOS-specific plumbing. The producer contract was read directly from the transformers.js 3.8.1 source (`core.js`, `hub.js`, `pipelines.js`), which is the authority here. `docs/research/reference-projects.md` was not consulted (it applies to design ADs).
- **Blind spots found while drafting, and absorbed:**
  1. The library's own `ready` event arrives before the worker's. It is accepted only when `name` names the session model.
  2. `total` grows when content-length is missing. The latest `total` is used.
  3. Small files complete before the ONNX files start. Without the 0.99 cap the bar would show 100% early.
  4. The hot-reloadable config needs a read on each new arm.
  5. A read for health during the test fetch spies would break exact fetch-count assertions. The injected health source avoids it.
  6. The config has no id validation. `_validModelId` is the hostile-boundary check.
- **Blind spots found by measurement (Amendments, 2026-11-28):**
  7. A model can load and then fail every inference. This is a fourth failure class, now `inference-failed` (A1).
  8. The small files carry no content-length, so `loaded === total` on every event, and a synthetic fixture hid it. Progress must count only sized files (A2). The lesson: replay the producer's recorded stream, not a hand-built one.
  9. M1's test #13 pinned the defect (`:496`). It was rewritten with a reason, not deleted.
- **Considered, deferred:** surfacing the error on IntentSurface and the meeting mic; a shared health client; WebGPU (`device:'webgpu'`) and COOP/COEP for multi-threaded WASM (the Captain's measurement records whether WebGPU is usable; not adopted).
