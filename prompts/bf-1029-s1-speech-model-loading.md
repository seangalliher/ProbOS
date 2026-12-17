# BF-1029 slice 1 -- the HXI says what speech model it is loading, and a model chosen without the vessel's answer is named and checked until the vessel answers (#1964)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-16
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17
**Amended:** Review round 1 (2026-12-17; the Architect's ruling through the bridge, design holds; built by the orchestrator's Builders): section 2 (the ready window; the retry rule), sections 3.2 and 3.3 (the retry comment; the effect's dependencies), section 3.4 (the ready row), sections 4 and 6 (case P11 and its row; the counts), section 12 item 3 and DECISIONS.md (the retry rate), section 15 (the retry rate) and the Build notes.
**Status:** ready to build on `origin/main` `4e69c1354`. **Dependencies (merged):** BF-1027 (#1961, PR #2175) and the batch for #1955 and #1959 (PR #2182); P10 reads the batch's `speechMicDevice` module. **Anchors** were re-read at `4e69c1354` (§17): `transformersStt.ts`, `transformersSttStatus.ts` and `transformersWorker.ts` are byte-identical to the draft's base `3b26f9dee`; the `ProfileChatTab.tsx` line numbers moved and are given as observed. **Tests:** §4, Counts. **Numbers:** BF-1029 is the issue's own number. No new AD or BF. **#1964 stays open** after this slice.

**License posture.** No new dependency and no copied code.

Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 0. Scope

**In scope (UI only):**
- A visible line next to the mic for each speech-model state that is not a failure: resolving, loading, downloading (percent and size), and a short "ready".
- When the first health read can't reach the vessel, the last model the vessel named loads, or `DEFAULT_MODEL` when this browser remembers none. Either way the model is marked as a fallback and the HXI says so.
- While a fallback is loaded, the health read is retried until the vessel answers.

**Not in scope.** Changing any of these is a hard stop:
- Every file under `src/` and every `tests/*.py` (main lane); `config/`, including `config/system.yaml`.
- `ui/src/audio/transformersWorker.ts` (S3, S4); the failure codes and their texts (`ProfileChatTab.tsx:157-170`); the 2 px bar and the tooltip.
- The conversation controller, `useMeetingMic.ts`, `IntentSurface.tsx`, the call-open path (S2), `voiceActivity.ts`, `speechMicDevice.ts`, `ui/e2e/_helpers.ts`.
- The batch's "Microphone status" region (`bf1022-mic-status`, `ProfileChatTab.tsx:3319-3340`), its `micStatus`/`micStatusText` lines (`:535-536`) and the call arm's `canListen`, `replyActive` and `silenceTimeoutMs`.
- `HEALTH_TIMEOUT_MS`'s value.
- The live vessel's `D:\ProbOS\ui\dist`: never built into.
- `ui/e2e/meeting-avatars.spec.ts` (F1).

## 1. Problem (anchors at `4e69c1354`)

1. **A slow or restarting vessel silently swaps the model.**
   - `_readHealth` counts a read that times out after `HEALTH_TIMEOUT_MS = 3000` (`transformersStt.ts:71`) as unreachable (`:349-362`, `:360`).
   - On unreachable, `_applyModelOutcome` posts `init` for `DEFAULT_MODEL` (`:68`, `:378`). The status it publishes (`:437`) does not say why.
   - The configured model the session learned is kept only in memory (`_knownModel`, `:178`), so every page reload during a vessel restart falls back to tiny.
2. **Loading shows no text.**
   - The only loading signs are a 2 px bar whose percentage is in its `title` (`ProfileChatTab.tsx:3281-3314`) and the mic tooltip (`transformersTitle`, `:172-187`, used at `:3218`).
   - The download size is never shown. `_trackLoad` sums the sized files' totals (`transformersStt.ts:621-628`) but publishes only the fraction (`:632`).
   - "Ready" is never said in text.
3. **The status type cannot carry a reason or a size** (`transformersSttStatus.ts:18-27`), and `_sameStatus` compares only state, model, fraction and failure (`:41-43`).

## 2. Solution

**Status store** (`transformersSttStatus.ts`, single writer `transformersStt.ts`):
- `loading` gains `bytes?` (present exactly when `fraction` is not null) and `fallback?`.
- `ready` gains `fallback?`.
- `TransformersSttFallback = 'default' | 'remembered'`.

**Model choice** (`transformersStt.ts`):

| Health outcome | No model loaded yet | Fallback loaded | Model named by the vessel loaded |
|---|---|---|---|
| `model` X | init X; remember X | X equals loaded: clear the mark (no reload). X differs: replace an idle worker; a busy one retries later | as today (switch when idle) |
| `unreachable` | init the remembered model (`remembered`), else `DEFAULT_MODEL` (`default`); start retries | retry later | as today (nothing) |
| `invalid` | fail as `invalid-model` (today) | fail as `invalid-model` | as today (warn, keep) |

- Every `model` outcome is written to `localStorage['hxi_stt_configured_model']` (`STT_MODEL_MEMORY_KEY`). On read it is checked with `_validModelId`, the same check a health answer gets.
- **Retry rule:** one pending timer. Delays are 2, 4, 8, 16, 32 s, then 60 s each. There is no count limit: once the backoff is spent, the automatic retries settle at one small GET every 60 s. A mic arm also reads, as before (joining a read in flight), so that spacing bounds the retries, not every read.
- The timer ends when the mark clears, the session fails, retires or is terminated, or the page closes.

**Notice** (`ProfileChatTab.tsx`):
- One status region named `Speech model status`, in the corner the error region uses.
- Precedence after the batch: microphone status, then the speech-model error, then this notice. The open mic menu hides all of them.
- The percentage and size are shown but `aria-hidden`, so the region announces once per state. The progress bar keeps `aria-valuenow`.
- "Ready" shows for 4 s from the first `ready` of a load this view saw. While a fallback mark stands its sentence takes the place; if the vessel confirms that model inside the 4 s, "ready" shows for the rest of them, and after them the note simply clears.
- The mic is never disabled while loading. Speech captured during loading is held and transcribed when the model is ready (`transformersWorker.ts:134`; `transformersStt.ts:438`, `:496-505`).

**Ranked fallback options:**
1. **Remembered model, else tiny, always marked and said, retried (chosen).** A slow but running vessel (BF-932) never costs the configured model after the first visit.
2. Wait and retry with no fallback. Rejected: only 4 utterances are held before init (`:72`, `:498`), and a slow vessel still takes chat.
3. Raise `HEALTH_TIMEOUT_MS` to 10 s. Rejected: it delays the first load whenever the vessel is down, and with (1) a timeout costs only a notice.
4. Silent tiny (today). Rejected by the issue.

**Is a fallback to tiny ever acceptable?** Yes, but only when this browser remembers no model, and always said.

**Rejected heavier designs:**
- A server push of the configured model over `/ws/events` (backend; it doesn't settle the reload case on its own).
- A count-limited retry (it needs a second wording state, and "checking again" would turn false).
- Using `progress_total` for the size (it counts cached files; BF-1011 A2 chose sized files).
- A new exported getter on `transformersStt` read by `ProfileChatTab` (24 test files factory-mock that module, and a consumer reading a new name breaks under every one; the batch's `speechMicDevice.ts:7-8` gives the same reason for being a separate module).
- A persistent always-mounted live region (it would change the BF-1011 and batch regions too: F2).

## 3. The change (M1, M2)

### 3.1 `ui/src/audio/transformersSttStatus.ts`

SEARCH
```ts
export type TransformersSttFailure = 'load-failed' | 'worker-failed' | 'invalid-model' | 'inference-failed';
```
REPLACE
```ts
export type TransformersSttFailure = 'load-failed' | 'worker-failed' | 'invalid-model' | 'inference-failed';

/** BF-1029 (#1964): why a model loads without the vessel naming it. ``default``: the vessel could not be
 *  reached and this browser remembers no model, so DEFAULT_MODEL; ``remembered``: the last model the vessel named. */
export type TransformersSttFallback = 'default' | 'remembered';
```

SEARCH
```ts
  /** ``fraction`` is null until a tracked sized file (one with a known total) has reported. */
  | { readonly state: 'loading'; readonly model: string; readonly fraction: number | null }
  /** Model named by the worker's own ready event. */
  | { readonly state: 'ready'; readonly model: string }
```
REPLACE
```ts
  /** ``fraction`` is null until a tracked sized file (one with a known total) has reported. BF-1029: ``bytes``
   *  (the sized files' total) is present exactly when ``fraction`` is not null; ``fallback`` only when set. */
  | {
    readonly state: 'loading'; readonly model: string; readonly fraction: number | null;
    readonly bytes?: number; readonly fallback?: TransformersSttFallback;
  }
  /** Model named by the worker's own ready event. */
  | { readonly state: 'ready'; readonly model: string; readonly fallback?: TransformersSttFallback }
```

SEARCH
```ts
  fraction?: number | null;
  failure?: string;
}
```
REPLACE
```ts
  fraction?: number | null;
  failure?: string;
  bytes?: number;
  fallback?: string;
}
```

SEARCH
```ts
  return a.state === b.state && a.model === b.model && a.fraction === b.fraction && a.failure === b.failure;
```
REPLACE
```ts
  return a.state === b.state && a.model === b.model && a.fraction === b.fraction && a.failure === b.failure &&
    a.bytes === b.bytes && a.fallback === b.fallback;
```

### 3.2 `ui/src/audio/transformersStt.ts`

**S1 (header contract).** SEARCH
```ts
 *   - ``DEFAULT_MODEL`` is used only when the server names no model or
 *     cannot be reached. An invalid configured id loads nothing.
```
REPLACE
```ts
 *   - ``DEFAULT_MODEL`` is used only when the server names no model, or
 *     cannot be reached and this browser remembers no model it named.
 *     An invalid configured id loads nothing.
 *
 * BF-1029 (#1964) fallback contract:
 *   - Every model the vessel names is remembered in this browser
 *     (``STT_MODEL_MEMORY_KEY``). When the first read cannot reach the
 *     vessel, the remembered model loads, or ``DEFAULT_MODEL`` when there
 *     is none; the status carries ``fallback`` so the HXI says so.
 *   - While a fallback is resident the read is retried (2, 4, 8, 16, 32 s,
 *     then every 60 s) until the vessel answers. An answer naming the same
 *     model clears the mark; another model replaces an idle worker; an
 *     invalid id fails the session as ``invalid-model``.
 *   - ``loading`` carries ``bytes`` (the sized files' total) whenever it
 *     carries a fraction.
```

**S2.** SEARCH
```ts
  type TransformersSttFailure,
} from './transformersSttStatus';
```
REPLACE
```ts
  type TransformersSttFailure,
  type TransformersSttFallback,
} from './transformersSttStatus';
```

**S3.** SEARCH
```ts
const HEALTH_TIMEOUT_MS = 3000;
const MAX_QUEUED_BEFORE_INIT = 4;
```
REPLACE
```ts
const HEALTH_TIMEOUT_MS = 3000;
// BF-1029 (#1964): while a fallback is resident the read is retried after 2, 4, 8, 16 and 32 s, then every
// 60 s, until the vessel answers. One pending timer and no count limit, so the HXI's "checking again until
// it answers" stays true. A mic arm also reads, as before; it joins a read already in flight.
const HEALTH_RETRY_BASE_MS = 2000;
const HEALTH_RETRY_MAX_MS = 60_000;
/** BF-1029: the last model the vessel named, kept in this browser; validated like a health answer on read. */
export const STT_MODEL_MEMORY_KEY = 'hxi_stt_configured_model';
const MAX_QUEUED_BEFORE_INIT = 4;
```

**S4.** SEARCH
```ts
  files: Map<string, { loaded: number; total: number } | 'unsized'>;
  fraction: number | null;
}
```
REPLACE
```ts
  files: Map<string, { loaded: number; total: number } | 'unsized'>;
  fraction: number | null;
  // BF-1029: the sized files' total behind ``fraction``; published only with a fraction.
  bytes: number;
  // BF-1029: set when the model was chosen without the vessel naming it; cleared when it does.
  fallback: TransformersSttFallback | null;
}
```

**S5.** SEARCH `let _resolveEpoch = 0;` REPLACE
```ts
let _resolveEpoch = 0;
// BF-1029: the one pending fallback retry, and how many have been scheduled in this fallback episode.
let _retryTimer: ReturnType<typeof setTimeout> | null = null;
let _retryCount = 0;
```

**S6.** SEARCH
```ts
  _resolveEpoch += 1;
  _resetTransformersSttStatus();
}
```
REPLACE
```ts
  _resolveEpoch += 1;
  _safely(() => localStorage.removeItem(STT_MODEL_MEMORY_KEY));
  _resetTransformersSttStatus();
}
```

**S7 (new helpers).** SEARCH
```ts
function _sessionBusy(session: WorkerSession): boolean {
```
REPLACE
```ts
// BF-1029: a model the vessel named, remembered for a page that opens while the vessel cannot be reached.
function _rememberedModel(): string | null {
  try {
    const value = localStorage.getItem(STT_MODEL_MEMORY_KEY);
    return _validModelId(value) ? value : null;
  } catch {
    return null;
  }
}

function _rememberModel(model: string): void {
  try {
    localStorage.setItem(STT_MODEL_MEMORY_KEY, model);
  } catch {
    console.warn('Local STT could not remember the configured speech model; a page opened while the vessel is unreachable uses the default.');
  }
}

function _cancelRetry(): void {
  if (_retryTimer !== null) clearTimeout(_retryTimer);
  _retryTimer = null;
}

// BF-1029: one pending retry at a time; the delay doubles from 2 s to at most 60 s. A pending timer
// implies the current session holds a fallback (every path that clears one cancels it).
function _scheduleRetry(): void {
  if (_retryTimer !== null) return;
  const delay = Math.min(HEALTH_RETRY_BASE_MS * 2 ** _retryCount, HEALTH_RETRY_MAX_MS);
  _retryCount += 1;
  _retryTimer = setTimeout(() => {
    _retryTimer = null;
    void _resolveConfiguredModel();
  }, delay);
}

// BF-1029: the only builders of loading and ready, so fraction, bytes and the fallback mark travel together.
function _publishLoading(session: WorkerSession, model: string): void {
  setTransformersSttStatus({
    state: 'loading', model, fraction: session.fraction,
    ...(session.fraction === null ? {} : { bytes: session.bytes }),
    ...(session.fallback === null ? {} : { fallback: session.fallback }),
  });
}

function _publishReady(session: WorkerSession, model: string): void {
  setTransformersSttStatus({ state: 'ready', model, ...(session.fallback === null ? {} : { fallback: session.fallback }) });
}

function _startFallback(session: WorkerSession): void {
  const remembered = _rememberedModel();
  _retryCount = 0; // a new fallback episode starts at 2 s
  _startInit(session, remembered ?? DEFAULT_MODEL, remembered === null ? 'default' : 'remembered');
  if (_session === session) _scheduleRetry();
}

function _confirmFallback(session: WorkerSession): void {
  session.fallback = null;
  _cancelRetry(); // confirmed: nothing to retry
  const model = session.model;
  if (model === null) return;
  if (getTransformersSttStatus().state === 'ready') _publishReady(session, model);
  else _publishLoading(session, model);
}

function _sessionBusy(session: WorkerSession): boolean {
```

**S8 (`_applyModelOutcome`, whole function).** SEARCH from `function _applyModelOutcome(outcome: ModelOutcome): void {` through its closing `}` (`:371-394`). REPLACE
```ts
function _applyModelOutcome(outcome: ModelOutcome): void {
  if (outcome.kind === 'model') {
    _knownModel = outcome.model;
    _rememberModel(outcome.model);
  }
  const session = _session;
  if (!session) return;
  if (session.model === null) {
    // BF-1029: unreachable loads the remembered model, else DEFAULT_MODEL, marked and retried; an invalid id loads nothing.
    if (outcome.kind === 'model') _startInit(session, outcome.model, null);
    else if (outcome.kind === 'unreachable') _startFallback(session);
    else _failWorker(session, 'invalid-model');
    return;
  }
  if (outcome.kind === 'unreachable') {
    if (session.fallback !== null) _scheduleRetry(); // still unreachable: try again later
    return;
  }
  if (outcome.kind === 'invalid') {
    if (session.fallback !== null) {
      _failWorker(session, 'invalid-model'); // the fallback stood in for an id that is not valid
      return;
    }
    console.warn('Configured speech model id is not valid; the loaded model stays in use until it is corrected.');
    return;
  }
  if (outcome.model === session.model) {
    // BF-1029: the vessel named the model already resident: no reload; the mark clears.
    if (session.fallback !== null) _confirmFallback(session);
    return;
  }
  // A busy session keeps its model; a fallback retries, otherwise the next arm reads again.
  if (_sessionBusy(session)) {
    if (session.fallback !== null) _scheduleRetry(); // busy: switch on a later retry
    return;
  }
  try {
    _createSession(outcome.model, session);
  } catch {
    console.warn('Local STT worker replacement failed; the loaded model stays in use until the next arm.');
    if (session.fallback !== null) _scheduleRetry(); // replacement failed: try again later
  }
}
```

**S9 (`_startInit`).** SEARCH
```ts
function _startInit(session: WorkerSession, model: string): void {
  if (_session !== session) return;
  session.model = model;
```
REPLACE
```ts
function _startInit(session: WorkerSession, model: string, fallback: TransformersSttFallback | null): void {
  if (_session !== session) return;
  session.model = model;
  session.fallback = fallback;
```
In the same function, SEARCH `  setTransformersSttStatus({ state: 'loading', model, fraction: null });` REPLACE `  _publishLoading(session, model);`

**S10 (`_createSession`).** SEARCH `    worker, detach: () => {}, model: null, queue: [], files: new Map(), fraction: null,` REPLACE `    worker, detach: () => {}, model: null, queue: [], files: new Map(), fraction: null, bytes: 0, fallback: null,`. SEARCH `  else _startInit(session, model);` REPLACE `  else _startInit(session, model, null);`

**S11 (`_retireSession`).** SEARCH
```ts
function _retireSession(session: WorkerSession): void {
  if (_session === session) _session = null;
```
REPLACE
```ts
function _retireSession(session: WorkerSession): void {
  if (_session === session) _session = null;
  _cancelRetry(); // a retired session's fallback retries end with it
```

**S12 (`_failWorker`).** SEARCH
```ts
  _session = null;
  session.detach();
  setTransformersSttStatus({ state: 'error', model: session.model, failure });
```
REPLACE
```ts
  _session = null;
  session.detach();
  _cancelRetry(); // a failed session retries nothing
  setTransformersSttStatus({ state: 'error', model: session.model, failure });
```

**S13 (`_trackLoad`).** SEARCH `    if (event.name === model) setTransformersSttStatus({ state: 'ready', model });` REPLACE `    if (event.name === model) _publishReady(session, model);`. SEARCH
```ts
  if (sumTotal === 0) return; // no sized file left: keep the last value (null if none yet)
  const next = Math.min(0.99, Math.max(session.fraction ?? 0, Math.floor((sumLoaded / sumTotal) * 100) / 100));
  if (next === session.fraction) return;
  session.fraction = next;
  setTransformersSttStatus({ state: 'loading', model, fraction: next });
```
REPLACE
```ts
  if (sumTotal === 0) return; // no sized file left: keep the last values (null and 0 if none yet)
  const next = Math.min(0.99, Math.max(session.fraction ?? 0, Math.floor((sumLoaded / sumTotal) * 100) / 100));
  // BF-1029: a joining file changes the size even while it stalls the fraction.
  if (next === session.fraction && sumTotal === session.bytes) return;
  session.fraction = next;
  session.bytes = sumTotal;
  _publishLoading(session, model);
```
After S13, `setTransformersSttStatus({ state: 'loading'` and `setTransformersSttStatus({ state: 'ready'` must each occur only inside `_publishLoading` and `_publishReady` (acceptance criterion 2).

### 3.3 `ui/src/components/profile/ProfileChatTab.tsx`

**E1.** SEARCH
```ts
/** BF-1011: the transformers line of the mic tooltip, from the model the worker confirmed
```
REPLACE
```ts
// BF-1029 (#1964): how long "ready" is said after this view saw the model load.
const STT_READY_NOTICE_MS = 4000;

/** BF-1029: the visible line for a speech model that has not failed. ``text`` is announced; ``detail`` (percent and
 *  size) is shown but hidden from assistive technology, so the region speaks once per state, not once per percent. */
function sttNotice(status: TransformersSttStatus, readyModel: string | null): { text: string; detail: string | null } | null {
  switch (status.state) {
    case 'resolving':
      return { text: 'Asking the vessel which speech model to load…', detail: null };
    case 'loading':
    case 'ready': {
      if (status.fallback === 'default') {
        return { text: `Using ${status.model} for now: the vessel did not say which speech model is configured. Checking again until it answers.`, detail: null };
      }
      if (status.fallback === 'remembered') {
        return { text: `Using ${status.model}, the last speech model the vessel named: the vessel did not answer. Checking again until it answers.`, detail: null };
      }
      if (status.state === 'ready') return readyModel === status.model ? { text: `Speech model ${status.model} is ready.`, detail: null } : null;
      const pct = sttPercent(status.fraction);
      if (pct === null || status.bytes === undefined) return { text: `Loading speech model ${status.model}…`, detail: null };
      return { text: `Downloading speech model ${status.model}`, detail: `: ${pct}% of ${Math.max(1, Math.round(status.bytes / 1_000_000))} MB` };
    }
    default:
      return null;
  }
}

/** BF-1011: the transformers line of the mic tooltip, from the model the worker confirmed
```

**E2.** SEARCH `  const sttPct = sttStatus.state === 'loading' ? sttPercent(sttStatus.fraction) : null;` REPLACE
```ts
  const sttPct = sttStatus.state === 'loading' ? sttPercent(sttStatus.fraction) : null;
  // BF-1029 (#1964): "ready" is said only after this view saw that model load, and only briefly.
  const [sttReadyModel, setSttReadyModel] = useState<string | null>(null);
  const sttLoadingSeenRef = useRef<string | null>(null);
  // The 4 s belong to the load, not to the snapshot: the effect reads only the state and the model, so a change
  // of the fallback mark alone (the vessel confirming the resident model) neither re-runs it nor ends the window.
  const sttStatusModel = 'model' in sttStatus ? sttStatus.model : null;
  useEffect(() => {
    if (sttStatus.state === 'loading') {
      sttLoadingSeenRef.current = sttStatus.model;
      setSttReadyModel(null);
      return undefined;
    }
    const seen = sttLoadingSeenRef.current;
    sttLoadingSeenRef.current = null;
    if (sttStatus.state !== 'ready' || seen !== sttStatus.model) {
      setSttReadyModel(null);
      return undefined;
    }
    setSttReadyModel(sttStatus.model);
    const timer = setTimeout(() => setSttReadyModel(null), STT_READY_NOTICE_MS);
    return () => clearTimeout(timer);
  }, [sttStatus.state, sttStatusModel]);
  const sttNoticeLine = sttNotice(sttStatus, sttReadyModel);
```

**E3.** SEARCH `sttStatus.state === 'error' && !micMenuOpen && (` REPLACE `sttStatus.state === 'error' && !micMenuOpen ? (`

**E4.** SEARCH
```tsx
                {sttFailureText(sttStatus)}
              </div>
            )}
```
REPLACE
```tsx
                {sttFailureText(sttStatus)}
              </div>
            ) : sttNoticeLine !== null && !micMenuOpen && (
              <div
                data-testid="bf1029-stt-notice"
                role="status"
                aria-label="Speech model status"
                style={{
                  position: 'absolute',
                  right: 0,
                  bottom: 'calc(100% + 6px)',
                  width: 260,
                  whiteSpace: 'normal',
                  fontSize: 10,
                  padding: '2px 6px',
                  borderRadius: 3,
                  pointerEvents: 'none',
                  background: 'rgba(10, 10, 18, 0.96)',
                  border: '1px solid rgba(240, 176, 96, 0.25)',
                  color: '#c4c4d4',
                }}
              >
                {sttNoticeLine.text}
                {sttNoticeLine.detail !== null && <span aria-hidden="true">{sttNoticeLine.detail}</span>}
              </div>
            )}
```

### 3.4 Every new string (wording table)

| Where | Text |
|---|---|
| notice, `resolving` | `Asking the vessel which speech model to load…` |
| notice, `loading` with no fraction | `Loading speech model <model>…` |
| notice, `loading` with a fraction | `Downloading speech model <model>` + hidden detail `: <pct>% of <MB> MB` |
| notice, `ready` within 4 s of a seen load (from the first `ready`, including the rest of that window after a fallback mark clears) | `Speech model <model> is ready.` |
| notice, fallback `default` | `Using <model> for now: the vessel did not say which speech model is configured. Checking again until it answers.` |
| notice, fallback `remembered` | `Using <model>, the last speech model the vessel named: the vessel did not answer. Checking again until it answers.` |
| region name | `Speech model status` |
| console | `Local STT could not remember the configured speech model; a page opened while the vessel is unreachable uses the default.` |

`<model>` is the full id, as in the existing failure texts. MB means 10^6 bytes, with a minimum of 1.

### 3.5 Where the merged batch for #1955 and #1959 meets these anchors (observed at `4e69c1354`)

- **E1:** anchor at `ProfileChatTab.tsx:172`, directly after `sttFailureText` (`:157-170`); `sttPercent` is at `:153`, the `TransformersSttStatus` import at `:44-46`.
- **E2:** anchor at `:533`. The batch's lines follow it (`:534-536`: the BF-1022 comment, `micStatus`, `micStatusText`). E2's block lands between `:533` and `:534`. `useState`, `useRef` and `useEffect` are imported at `:1`.
- **E3:** the batch's error opening is `) : sttStatus.state === 'error' && !micMenuOpen && (` at `:3341`. E3's SEARCH occurs once in the file, inside that line. After E3 it reads `) : sttStatus.state === 'error' && !micMenuOpen ? (`.
- **E4:** the error `<div>` is unchanged by the batch. E4's three SEARCH lines are `:3359-3361` (16, 14 and 12 spaces of indentation), and `{sttFailureText(sttStatus)}` occurs once.
- **The corner after E3 and E4** is one conditional chain: `micStatusText !== null && !micMenuOpen ? <mic status> : sttStatus.state === 'error' && !micMenuOpen ? <model error> : sttNoticeLine !== null && !micMenuOpen && <notice>`, followed by the menu at `:3362`. At most one status region renders. Precedence: microphone status, then the speech-model error, then this notice; the open menu hides all three.
- The notice copies the mic region's box (`right: 0`, `bottom: 'calc(100% + 6px)'`, `width: 260`, `whiteSpace: 'normal'`, `:3324-3337`), with a quieter border and text colour, because it is not a fault.
- `transformersStt.ts`, `transformersSttStatus.ts` and `transformersWorker.ts` are unchanged since `3b26f9dee`, so §3.1, §3.2 and §1's line numbers stand.

## 4. Tests

**Counts (stated once; other sections refer here):**
- **New named cases:** 27. File 1 has 16 (U1 to U15, plus S1); File 2 has 11 (P1 to P11). Each is one runtime test.
- **Existing tests amended:** 3 assertions in `transformersStt.bf1011.test.tsx` (A1 to A3).
- **Browser cases:** 2 (B1, B2).
- **Mutation rows:** 33 (§6).
- **Files changed:** 14. Production 3, Vitest 3, browser 3, documents 5.

**File 1, new: `ui/src/__tests__/transformersStt.bf1029.test.tsx`.** Copy the harness from `transformersStt.bf1011.test.tsx:10-139`: the hoisted `voiceActivity` mock, `FakeWorker`, `answer`, `loading`, `speak`, `finishJob`, `progress`, and `beforeEach`/`afterEach`. Import `STT_MODEL_MEMORY_KEY`. Count reads by wrapping the health source (`reads += 1`). Use fake timers wherever a case advances time (`advanceTimersByTimeAsync`). "Rejecting" means a source that returns `Promise.reject(new Error('down'))`.

| Case | Name | Fails without the change because |
|---|---|---|
| U1 | `unreachable_with_nothing_remembered_loads_the_default_marked_default` | status is `loading(TINY)` with no `fallback` |
| U2 | `unreachable_with_a_remembered_model_loads_it_marked_remembered` (key = small.en) | init is tiny |
| U3 | `an_invalid_remembered_value_is_ignored` (key = `../etc`): init TINY, `fallback: 'default'` | the status carries no `fallback: 'default'`: red on the unchanged code, so not a guard (Build notes, departure 1); it also kills T3, a mutant that loads `../etc` |
| U4 | `a_vessel_answer_is_remembered_in_this_browser` | key is null |
| U5 | `the_fallback_retries_on_the_backoff_schedule`: reads 1; +1999 → 1; +1 → 2; +3999 → 2; +1 → 3; +8000 → 4; +16000 → 5; +32000 → 6; +59999 → 6; +1 → 7; +60000 → 8 | there is no retry |
| U6 | `an_idle_fallback_switches_when_the_vessel_names_another_and_retries_stop`: worker 0 posts `['init','shutdown']`; worker 1 inits MEDIUM; `toEqual(loading(MEDIUM))`; key MEDIUM; +120000 → reads unchanged | there is no retry |
| U7 | `a_vessel_confirming_the_remembered_model_clears_the_mark_without_reload`: key small; reject, arm, emit ready → `{ready, small, fallback:'remembered'}`; answer small; `armTransformersStt(Symbol('second'))`; prime → `{state:'ready', model: small}` exactly; one worker; reads 2; +10000 → reads 2 | the mark never clears |
| U8 | `a_busy_fallback_switches_on_a_later_retry`: speak; answer MEDIUM; +2000 → one worker; finish the job; +4000 → worker 1 inits MEDIUM | there is no retry |
| U9 | `an_invalid_configured_id_after_a_fallback_fails_as_invalid_model`: +2000 → `{error, model TINY, failure 'invalid-model'}`; worker terminated; +60000 → reads 2 | there is no retry |
| U10 | `a_resident_vessel_named_model_schedules_nothing_on_unreachable`: `pendingTimers() === 0` (advance 0 ms, then `vi.getTimerCount()`: jsdom's Storage schedules a 0 ms timer for every write, so a bare `vi.getTimerCount() === 0` fails on correct code; Build notes, departure 2); `toEqual(loading(MEDIUM))` | (guard) |
| U11 | `terminate_cancels_the_retry_and_a_new_fallback_starts_at_two_seconds`: terminate, +10000 → reads unchanged; arm again (reject), +1999 → unchanged, +1 → +1; set the key, `_resetTransformersStt()` → key null | there is no retry |
| U12 | `progress_and_ready_keep_the_fallback_mark`: `a.onnx` 50/100 → `{loading, TINY, 0.5, bytes 100, fallback 'default'}`; ready → `{ready, TINY, fallback 'default'}` | no mark |
| U13 | `bytes_is_the_sized_total_and_present_only_with_a_fraction`: before → `'bytes' in status` false; `a.onnx` 50/100 → bytes 100; `b.onnx` 1/1000 → `{fraction 0.5, bytes 1100}` | there is no `bytes` |
| U14 | `a_failed_fallback_worker_stops_retrying`: a retry timer is pending first (`pendingTimers() === 1`; without that step `reads 1` also passes when nothing retries: Build notes, departure 3); progress `{status:'error'}` → load-failed; +10000 → reads 1 | there is no retry |
| U15 | `a_failed_replacement_keeps_the_fallback_and_retries`: factory throws on the second create; +2000 → warn and still `fallback: 'default'`; +4000 → read 3; factory works; +8000 → worker 2 inits MEDIUM | there is no retry |
| S1 | `a_change_in_bytes_or_fallback_alone_notifies` (store) | `_sameStatus` ignores them |

**File 2, new: `ui/src/__tests__/ProfileChatTab.bf1029.test.tsx`.** Copy the batch's harness from `ProfileChatTab.bf1022.test.tsx:16-145`: the hoisted mocks, `publish`, `setSttStatus`, `setupFetchWithHealth`, `renderTab` (it returns the mic button, whose `parentElement` is the shared corner) and `beforeEach`/`afterEach`. It is `ProfileChatTab.bf301.test.tsx`'s harness plus the microphone store. Add `_resetTransformersSttStatus()` and `publishSpeechMicStatus({ state: 'off' })` to `afterEach`. Query the region as `getByRole('status', { name: 'Speech model status' })`.

| Case | Name | Fails without the change because |
|---|---|---|
| P1 | `resolving_says_it_is_asking_the_vessel` | there is no region |
| P2 | `loading_without_a_fraction_names_the_model` | there is no region |
| P3 | `downloading_shows_percent_and_size_and_hides_them_from_assistive_tech`: fraction 0.45, bytes 780000000 → textContent `Downloading speech model Xenova/whisper-medium.en: 45% of 780 MB`; the `[aria-hidden="true"]` span holds `: 45% of 780 MB`; `bf301-progress` `aria-valuenow` is `45` | there is no region |
| P4 | `ready_is_said_for_four_seconds_after_this_view_saw_the_load` (fake timers: +3999 present, +1 absent) | no ready text |
| P5 | `ready_without_a_seen_load_says_nothing` | (guard) |
| P6 | `the_default_fallback_is_said_while_loading_and_while_ready_and_stays` (+10000 still present) | there is no region |
| P7 | `the_remembered_fallback_is_said` | there is no region |
| P8 | `the_error_region_takes_precedence_and_the_open_menu_hides_the_notice`: with loading, the notice shows; with error, `bf1011-stt-error` shows, the notice is absent and the corner holds one `[role="status"]`; back to loading with the menu open (right-click the mic), no notice; closed, it is back | there is no notice to hide |
| P9 | `idle_says_nothing` | (guard) |
| P10 | `a_microphone_reason_takes_the_place_of_the_notice`: premise, loading alone shows the notice and the corner holds one `[role="status"]`. Then `publish({ state: 'failed', kind: 'no_device', detail: '', stopped: false })`: `bf1022-mic-status` present, `bf1029-stt-notice` absent, the corner still holds one `[role="status"]`. Then `publish({ state: 'open', label: 'Microphone A', missingChoice: null })`: the notice is back | there is no notice: the premise (loading alone shows the notice) fails, so the case is red on the unchanged code and not a guard (Build notes, departure 4); its later steps hold the batch's precedence (pattern of `ProfileChatTab.bf1022.test.tsx:171-192`) |
| P11 | `confirming_the_fallback_inside_the_ready_window_says_ready_for_the_rest_of_it`: loading(SMALL, remembered) → remembered sentence; ready(SMALL, remembered) → remembered sentence; +1000; ready(SMALL) with no mark → `Speech model Xenova/whisper-small.en is ready.`, one `[role="status"]`; +2999 → still ready; +1 → no region; store `{ state: 'ready', model: SMALL }` | there is no region (base); on `f5f58dabb` the region is gone at the confirmation (review round 1, finding 1) |

**Amended existing assertions** (`transformersStt.bf1011.test.tsx`; record the reason inline, never delete):
- **A1** `:278`: `toEqual({ ...loading(TINY), fallback: 'default' })`, with the comment `// BF-1029: the fallback is marked so the HXI says so`.
- **A2** `:524`: `toEqual({ ...loading(RECORDED_MODEL, 0.99), bytes: sumTotal })`.
- **A3** `:549`: `toEqual(fractions[index] === null ? loading(MEDIUM, null) : { ...loading(MEDIUM, fractions[index]), bytes: 100 })`.
- Before editing, grep each line to confirm it is still the line named here.

## 5. Enumeration (for the reviewer)

**Consumers of the status type:**
- `ProfileChatTab.tsx:44-46` (import), `:532` (`useSyncExternalStore`).
- `CameraLiveIndicator.tsx:20`, `:85`, which reads only `.state === 'ready'`.
- Writer: `transformersStt.ts` only (`transformersSttStatus.ts:10-11`).

**Arm callers (the fallback reaches them all):** `ProfileChatTab.tsx:3141`, `conversationController.ts:346`, `useMeetingMic.ts:69`, `IntentSurface.tsx:305`.

**Mocks:** 24 files factory-mock `transformersStt` (21 at the draft's base, plus the batch's `ProfileChatTab.bf1022`, `conversationController.hangover.bf1025` and `conversationController.replyHold.bf1025`); no consumer reads a new name from it. `STT_MODEL_MEMORY_KEY` is read only by File 1. `transformersSttStatus` is never mocked.

**Tests that run the real module:** `transformersStt.bf1011`, `transformersStt.bf301` (`:104-118`), `voiceE2E.smoke` (`:198-215`), `IntentSurface.audioRender` (`:33-38`), `audio/__tests__/transformersStt.test.ts` (`:39-47`), `voiceActivity.inflight` (`:409-440`), `useMeetingMic.test` (`:58-60`) and `conversationController.test`'s `issue1367` describe (`:132-315`, through `vi.importActual`, `:139-143`). Each answers the health source with a model, so none reaches a fallback, and each calls `_resetTransformersStt`, which now clears the key. All eight run in M1's command: the first four by name, the rest under `src/audio/__tests__`.

**`runAllTimers`:** used only in `ProfileChatTab.bf1027`, `ProfileChatTab.audioControl` and `conversationController.test`. In the last, the `runAllTimersAsync` calls (`:353-553`) sit in the `AD-747` and `BF-671` describes (`:316`, `:559`), which use the mock; the real-module describe uses none.

**`?raw` scanners:**
- `ProfileChatTab.tsx` has seven: `ad1075`, `ad1062`, `a2ui`, `audioControl`, `voicewave`, `threadTranscript` and `voice.balancedEnd`. The batch added none.
- None pins a status region, `sttStatus`, `micMenuOpen` or the new names. `audioControl:1067-1068` forbids `speechSynthesis.cancel`, `_activeAudio.pause`, `callMicEnabled` and `toggleOutputAudio…stopSpeaking`; the new code contains none of them.
- `voice.balancedEnd:399` (`/setTimeout\([\s\S]*?PTT_TTS_WATCHDOG_MS\)/`) still matches (`ProfileChatTab.tsx:645`).
- `transformersStt.ts`, `transformersSttStatus.ts` and `speechMicDevice.ts` have no scanner.

**Tests that count the corner's status regions:** `ProfileChatTab.bf1022.test.tsx:178`, `:185`, `:191` assert one `[role="status"]` in the corner, with the model in `error` or `idle`. The notice never renders in `error` or `idle`, so they hold.

**Browser specs:**
- No spec pins `bf1011-stt-error` or `bf1029-stt-notice`.
- The unnamed `getByRole('status')` queries in `approval-ui.spec.ts:182-287` are scoped to `canonical-chat`. Those tests arm no speech, so the status stays `idle` and no notice renders.
- `meeting-avatars.spec.ts:157,168` is a pre-existing stale pin (F1); this change does not touch the bar title.

## 6. Mutation table (M4)

**Rules (BF-1064 §6):**
- Count each `old` with `grep -c -F`; each must print 1 in its file.
- The baseline passes first.
- Restore the file after every row.
- A kill counts only when the failing test's name is the row's case.
- Record the base tree and each file's sha256. This is the campaign of record: a Builder whose files match does not repeat it.

**Parts:**
- **B1029A** = `npx vitest run src/__tests__/transformersStt.bf1029.test.tsx src/__tests__/ProfileChatTab.bf1029.test.tsx src/__tests__/transformersStt.bf1011.test.tsx`
- **B1029B** = `npx playwright test -c playwright.bf1029.config.ts --workers=1 --reporter=list`

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| T1 | stt | `else if (outcome.kind === 'unreachable') _startFallback(session);` | `else if (outcome.kind === 'unreachable') _startInit(session, DEFAULT_MODEL, null);` | U1 |
| T2 | stt | `_startInit(session, remembered ?? DEFAULT_MODEL, remembered === null ? 'default' : 'remembered');` | `_startInit(session, DEFAULT_MODEL, 'default');` | U2 |
| T3 | stt | `return _validModelId(value) ? value : null;` | `return value;` | U3 |
| T4 | stt | `    _rememberModel(outcome.model);` | (empty) | U4 |
| T5 | stt | `const delay = Math.min(HEALTH_RETRY_BASE_MS * 2 ** _retryCount, HEALTH_RETRY_MAX_MS);` | `const delay = HEALTH_RETRY_BASE_MS;` | U5 |
| T6 | stt | `if (session.fallback !== null) _scheduleRetry(); // still unreachable: try again later` | (empty) | U5 |
| T7 | stt | `if (session.fallback !== null) _scheduleRetry(); // busy: switch on a later retry` | (empty) | U8 |
| T8 | stt | `if (session.fallback !== null) _confirmFallback(session);` | (empty) | U7 |
| T9 | stt | `_failWorker(session, 'invalid-model'); // the fallback stood in for an id that is not valid` | (empty) | U9 |
| T10 | stt | `_cancelRetry(); // a retired session's fallback retries end with it` | (empty) | U11 |
| T11 | stt | `_cancelRetry(); // a failed session retries nothing` | (empty) | U14 |
| T12 | stt | `_cancelRetry(); // confirmed: nothing to retry` | (empty) | U7 |
| T13 | stt | `if (next === session.fraction && sumTotal === session.bytes) return;` | `if (next === session.fraction) return;` | U13 |
| T14 | stt | `...(session.fallback === null ? {} : { fallback: session.fallback }),` | (empty) | U1 |
| T15 | stt | `setTransformersSttStatus({ state: 'ready', model, ...(session.fallback === null ? {} : { fallback: session.fallback }) });` | `setTransformersSttStatus({ state: 'ready', model });` | U12 |
| T16 | stt | `...(session.fraction === null ? {} : { bytes: session.bytes }),` | (empty) | U13 |
| T17 | stt | `session.fallback = fallback;` | (empty) | U1 |
| T18 | stt | `_retryCount = 0; // a new fallback episode starts at 2 s` | (empty) | U11 |
| T19 | stt | `if (session.fallback !== null) _scheduleRetry(); // replacement failed: try again later` | (empty) | U15 |
| ST1 | status | `    a.bytes === b.bytes && a.fallback === b.fallback;` | `    a.fallback === b.fallback;` | S1 |
| ST2 | status | `    a.bytes === b.bytes && a.fallback === b.fallback;` | `    a.bytes === b.bytes;` | S1 |
| P1 | chat | `if (status.fallback === 'default') {` | `if (false) {` | P6 |
| P2 | chat | `if (status.fallback === 'remembered') {` | `if (false) {` | P7 |
| P3 | chat | `if (status.state === 'ready') return readyModel === status.model ? {` | `if (status.state === 'ready') return false ? {` | P4 |
| P4 | chat | `const timer = setTimeout(() => setSttReadyModel(null), STT_READY_NOTICE_MS);` | `const timer = setTimeout(() => undefined, STT_READY_NOTICE_MS);` | P4 |
| P5 | chat | `if (sttStatus.state !== 'ready' \|\| seen !== sttStatus.model) {` | `if (sttStatus.state !== 'ready') {` | P5 |
| P6 | chat | `<span aria-hidden="true">{sttNoticeLine.detail}</span>` | `<span>{sttNoticeLine.detail}</span>` | P3 |
| P7 | chat | `) : sttNoticeLine !== null && !micMenuOpen && (` | `) : sttNoticeLine !== null && (` | P8 |
| P8 | chat | `sttStatus.state === 'error' && !micMenuOpen ? (` | `false ? (` | P8 |
| P9 | chat | `return { text: 'Asking the vessel which speech model to load…', detail: null };` | `return null;` | P1 |
| P10 | chat | `if (pct === null \|\| status.bytes === undefined) return {` | `if (true) return {` | P3 |
| P11 | chat | `}, [sttStatus.state, sttStatusModel]);` | `}, [sttStatus]);` | P11 |
| B1 | stt (Part B1029B) | T14's `old` | (empty) | B1 |

A mutant may fail more cases than its named one. Record the named one.

## 7. The browser verification (M3): `ui/e2e/bf1029-speech-model-status.spec.ts`

**Configs.** `ui/playwright.bf1029.config.ts` and `ui/vite.bf1029.config.ts` are copies of the bf1027 pair, changing:
- `PROBOS_BF1029_PORT`, default **5231** (5201 to 5229 are taken);
- `testMatch: 'bf1029-speech-model-status.spec.ts'`;
- `outputDir: './test-results/bf1029'`;
- one project, `w1440`.

**Setup.**
- Copy BF-1027's harness: `assetPaths`, `fixtures()`, the hooks and `openApp`. Open a 1:1 with Ezri.
- `installIssue1369Isolation` (`_helpers.ts:159`). It denies `Worker` (`:194-196`), so each case first runs, in `page.evaluate`:
  - `import('/src/audio/transformersStt.ts')`;
  - `_setTransformersWorkerOverride(() => fake)`, where `fake` is an `EventTarget` with `postMessage` recording into `window.__bf1029.posted[i]` and a no-op `terminate`, pushed onto `window.__bf1029.workers` (precedent `meeting-avatars.spec.ts:134-143`);
  - then `armTransformersStt()`.
- **Never `page.route`.** `GET /api/voice/health` is answered from the fixture map by a module-level `healthMode`:
  - `'answer'` returns `{ primary_stt: 'transformers', engine: 'transformers', backend_available: true, healthy: true, model: 'Xenova/whisper-small.en' }`;
  - `'abort'` returns `fixtureAbort('connectionrefused')` (`_helpers.ts:125`).
- If the copied `afterEach` checks storage, exempt only `hxi_stt_configured_model`, and record it.
- **The microphone region stays out of the way (premise from the batch).** The speech microphone opens only when the settings snapshot sets `perception.vad_engagement_enabled` (`App.tsx:114-124`). BF-1027's fixtures don't set it (no match in `ui/e2e`), and without the detector a first start publishes nothing (`voiceActivity.ts:607-612`; the isolation also denies `AudioContext` and `getUserMedia`, `_helpers.ts:185-196`). So the microphone status stays `off` and `bf1022-mic-status` never renders. Each case asserts that first (hard). If it fails, stop and report: the notice would be hidden by design (§3.5).

**Cases:**
- **B1 (fallback, then the vessel answers).**
  1. `healthMode = 'abort'`, then arm.
  2. Hard: the region `Speech model status` reads `Using Xenova/whisper-tiny.en for now: the vessel did not say which speech model is configured. Checking again until it answers.` Worker 0 posted `{type:'init', model:'Xenova/whisper-tiny.en'}`.
  3. Set `healthMode = 'answer'`. Within 6 s, hard: the region reads `Loading speech model Xenova/whisper-small.en…`; worker 0 posted `shutdown`; worker 1 posted `init` for small.en; `localStorage['hxi_stt_configured_model']` is small.en.
  4. Dispatch `{type:'progress', event:{status:'ready', name:'Xenova/whisper-small.en'}}` on worker 1. Hard: `Speech model Xenova/whisper-small.en is ready.` Within 6 s, the region is gone.
- **B2 (download percent and size; the menu hides it).**
  1. `healthMode = 'answer'`, then arm.
  2. Dispatch `{status:'progress', name:'Xenova/whisper-small.en', file:'onnx/encoder_model_quantized.onnx', loaded: 351000000, total: 780000000}`.
  3. Hard: the region's text is `Downloading speech model Xenova/whisper-small.en: 45% of 780 MB`, and its hidden span is `: 45% of 780 MB`.
  4. Right-click `Voice input`. Hard: the region is gone. Right-click again: it is back.
  - Report-only: the region's box and the mic button's box do not overlap, and the region's right edge is inside the viewport.
- Both cases: `escapedHttp` is empty, `deniedHttp` holds only what the copied harness allows, and `bf1022-mic-status` is absent throughout.

**What a browser run cannot show (the Captain's live check, §13):** the real Hugging Face download and Cache API, real load times, WebGPU, and real inference. The model is hundreds of MB and is never fetched in the lab.

## 8. Milestones (each Builder delegation at about 150 tool calls or fewer; tests first)

Run commands from `ui/`. Before a browser run, `netstat -ano | findstr :5231` shows no `LISTENING`.

| M | Files | Commands | Commit body records |
|---|---|---|---|
| M1 | `transformersSttStatus.ts`, `transformersStt.ts`, File 1, the bf1011 amendments | First File 1 red (each case red for its §4 reason; S1 red, U10 green as a guard). Then `npx tsc -b`; `npx vitest run src/__tests__/transformersStt.bf1029.test.tsx src/__tests__/transformersStt.bf1011.test.tsx src/__tests__/transformersStt.bf301.test.tsx src/__tests__/voiceE2E.smoke.test.tsx src/__tests__/IntentSurface.audioRender.test.tsx src/components/perception/__tests__/CameraLiveIndicator.bf1011.test.tsx src/audio/__tests__` | each case's red/green; the baseline count before and after |
| M2 | `ProfileChatTab.tsx`, File 2 | Before editing, grep the seven `?raw` scanners for `sttStatus.state === 'error'` and `sttFailureText(sttStatus)`. Then `npx tsc -b`; `npx vitest run src/__tests__/ProfileChatTab.bf1029.test.tsx src/__tests__/ProfileChatTab src/components/profile/__tests__ src/audio/__tests__/voice.balancedEnd.test.tsx` (the `src/__tests__/ProfileChatTab` filter includes the batch's `ProfileChatTab.bf1022.test.tsx`, the corner's other tests); then the whole UI suite `npx vitest run --maxWorkers=2` | the same, plus the whole-suite count |
| M3 | spec plus config pair | `npx playwright test -c playwright.bf1029.config.ts`; neighbour check `npx playwright test -c playwright.bf1027.config.ts` | Chromium version, results, report-only values |
| M4 (documents and campaign) | this prompt's Build notes, `PROGRESS.md`, `DECISIONS.md`, ledger pair | the §6 campaign; `gen_ad_ledger.py --check` | the campaign of record |

If a browser spec cannot boot in this worktree (`ui/node_modules` is a junction; BF-1010's note), run it in the Playwright lab and say so.

**Leftovers (AD-1359).** Remove only what this change made unused; nothing is expected. List each judgement you made where this prompt is silent.

**Departures.** Record any departure in the Build notes. When a departure amends a §4 case or a §6 row, amend that row in the same edit as its Departures note.

## 9. What does not change

- Everything under `src/`, `tests/`, `config/`, `scripts/` and `desktop/`.
- `transformersWorker.ts`, the conversation controller, `useMeetingMic.ts`, `IntentSurface.tsx` and the call-open path.
- `HEALTH_TIMEOUT_MS` (3000), `DEFAULT_MODEL`, the four failure codes and their texts, the bar and the tooltip.
- The batch's microphone region, `speechMicDevice.ts` and the call arm's options (`canListen`, `replyActive`, `silenceTimeoutMs`).
- A model the vessel named keeps today's switch and keep rules.
- The worker stays loaded across disarm and re-arm (BF-320).

## 10. Follow-ups and inheritance

1. **F1 (HXI; the orchestrator files a BF after a duplicate search).** `meeting-avatars.spec.ts:157,168` pin the pre-BF-1011 bar title `Loading STT model: 25%`. Since BF-1011 the title carries the model, and that spec's health fixture (`:84`) answers `engine: 'browser'`. The spec is stale. This slice does not touch it.
2. **F2 (considered, deferred).** A persistent, always-mounted status region would announce reliably in screen readers that miss a newly inserted live region. It would change the BF-1011 and batch regions too.
3. **What later slices inherit:**
   - **S2** shows this notice while preloading on call open. It must not make `ProfileChatTab` read a new export of `transformersStt` (24 mocks).
   - **S3** adds its error class to the `error` state; the precedence in §3.5 stays.
   - **S4** may extend the loading line with the chosen device.

## 11. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1029 slice 1 (#1964), UI only. The speech-model status gains `bytes` and a `fallback` mark. When the vessel can't be reached, the last model it named, or tiny, loads and is said. While that fallback is loaded the health read is retried (2, 4, 8, 16, 32 s, then every 60 s) until the vessel answers. A new region next to the mic, `Speech model status`, says resolving, loading, downloading (percent and size, hidden from assistive technology), ready (4 s, after a seen load) and the fallback. Contract: `prompts/bf-1029-s1-speech-model-loading.md`.
>
> **Properties.**
> 1. Production lines change only in `transformersSttStatus.ts`, `transformersStt.ts` and `ProfileChatTab.tsx` (E1 to E4).
> 2. A model the vessel named, once loaded, behaves exactly as before, including the existing switch, busy and invalid rules.
> 3. A pending retry exists only while the current session holds a fallback. Every path that clears one (confirm, failure, retirement, terminate) cancels the timer.
> 4. The remembered id passes `_validModelId` before it reaches `init`.
> 5. `loading` carries `bytes` exactly when it carries a fraction. The status is built only by `_publishLoading` and `_publishReady`.
> 6. The region announces once per state. The percentage and size are `aria-hidden`, and the progress bar keeps its value.
> 7. Precedence: microphone status, then error, then notice; the open menu hides all. One status region at a time in that corner (one conditional chain, §3.5). The batch's microphone region and its lines are unchanged.
> 8. No consumer reads a new name from `transformersStt`.
> 9. The three amended bf1011 assertions keep their original intent.
> 10. The spec holds requests only through the isolation fixture map; no `page.route`.
> 11. Each §6 `old` occurs exactly once.
>
> **Ask the reviewer to:** check the retry lifetime against every session transition, the "ready" effect's ordering on rapid loading→ready→loading, and that the wording table equals the code.
>
> **Tags.** Severity, reach, regression and size, as before.
>
> **Consumers.** Every `ProfileChatTab` mount; `CameraLiveIndicator`; the four arm callers (§5); the real-module test files (§5); `ProfileChatTab.bf1022.test.tsx` (the corner's region count); `bf1027-one-call-speaker.spec.ts`.
>
> **Live probes.** None.

## 12. Tracking (M4, in this order)

**Verify-first on the base.** `PROGRESS.md:3` starts `**BF-1022 + BF-1025 slice 1 (`, and `grep -c -F "### BF-1022 -- " DECISIONS.md` prints 1. If not (the batch isn't merged), put the entries at the top and report it.

1. **This prompt:** append `## Build notes` with the campaign of record, M3's results and any departure.
2. **`PROGRESS.md`:** a new top entry above the batch's, using the host's local date: `**BF-1029 slice 1 (<date>), #1964 -- the HXI says what speech model it is loading, and a model loaded without the vessel's answer is named and checked until the vessel answers.**` Bullets:
   - Cause (§1);
   - Change (§2; rebuild `ui/dist`, no restart);
   - Tests: "§4's counts; Chromium B1 and B2; the mutation campaign of record";
   - The Captain sees: "next to the mic, `Loading speech model …` or `Downloading … : 45% of 780 MB`, then `… is ready.`; if the vessel was down when the page opened, `Using <model> …` until it answers";
   - Remaining slices S2 to S4, with #1964 open;
   - Contract path.
3. **`DECISIONS.md`:** directly under `## Era V — Civilization (Phases 31-36)`, above the batch's entries. ASCII:

   ### BF-1029 slice 1 -- the HXI says what speech model it is loading; a model loaded without the vessel's answer is the last one it named (else tiny), is said, and is checked until the vessel answers (<date>, #1964)
   - **The rule.** Every model the vessel names is remembered in this browser. If the first read cannot reach the vessel, the remembered model loads, or tiny when there is none, and the HXI says so next to the mic. The read is retried after 2, 4, 8, 16 and 32 s and then every 60 s until the vessel answers: the same model clears the note without a reload, another model replaces an idle worker, an invalid id fails as invalid-model. Loading shows the model, and on a download the percent and size. "Ready" shows for 4 s after a load the view saw. The mic stays usable while the model loads; speech is held and transcribed when it is ready.
   - **Why.** A slow or restarting vessel (BF-932) made a 3 s timeout swap the configured model for tiny with no word. A remembered model makes a timeout cost only a notice. A retry that backs off to one small read every 60 s, with no count limit, keeps "checking again until it answers" true.
   - **Not covered.** Preload on call open (S2); the inference error class and the stuck conversation mic (S3); device and dtype per model (S4); a page opened in a fresh profile while the vessel is down loads tiny until it answers.
   - **Rejected.** Waiting with no fallback (only 4 utterances are held before init); a 10 s timeout (delays every first load when the vessel is down); a count-limited retry; `progress_total` for the size (counts cached files); a new export of the speech module read by the chat (24 test files mock it); announcing every percent.
4. **`docs/development/roadmap.md`:** no row.
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
6. **One documents commit:** stage by path; never `git add -A`.
7. **Verify:** `gen_ad_ledger.py --check` exits 0.

## 13. PR text rules

**Subject:**
- No `AD-` or `BF-`, and none of close, fix or resolve.
- Example: `HXI: the speech model says what it is loading and never swaps models silently`.

**Body:**
- UI only; rebuild `ui/dist`, no vessel restart.
- B1 and B2 results with the Chromium version.
- Decided by the Architect:
  - the remembered model, else tiny, always said;
  - the rate-bounded retry, with the timeout kept at 3 s;
  - the mic stays usable while loading;
  - the percentage hidden from assistive technology;
  - "ready" for 4 s after a seen load.
- Review rounds and `Size findings: <n>`.
- The broad gate's label `bf-1029-s1`, its kind and its worker count.
- F1 to be filed.
- The live check below.
- The body ends with exactly `Refs #1964.`

**No closing keyword next to an issue reference.** #1964 stays open. No commit message and no part of the PR title or body may put close, closes, closed, fix, fixes, fixed, resolve, resolves or resolved before an issue reference. That holds even negated: GitHub reads "does not close" followed by a reference as a close. Commit messages end with `Refs #1964`.

**Pre-push scan (the orchestrator).** Each must print nothing:
- `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"`
- the same `grep` over the PR title and the PR body file.

**The live check (the Captain's actions, not decisions):**
1. Rebuild `ui/dist` (no restart).
2. On a 1:1, press the mic: `Loading speech model Xenova/whisper-small.en…`, then `… is ready.` for about 4 s. In a fresh browser profile you'll see `Downloading … : N% of M MB` instead.
3. Restart the vessel and reload the HXI while it is down, then press the mic: `Using Xenova/whisper-small.en, the last speech model the vessel named …`. Within about a minute of the vessel coming back, the note clears with no reload.
4. In a private window with the vessel down: `Using Xenova/whisper-tiny.en for now …`. When the vessel answers, it switches to small.en.
5. Later slices need two measurements: DevTools timing of `/api/voice/health` (warm and just after a restart), and `chrome://gpu`'s WebGPU status.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 14. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `grep -c -F "setTransformersSttStatus({ state: 'loading'" ui/src/audio/transformersStt.ts` prints 0, and `grep -c -F "setTransformersSttStatus({ state: 'ready', model, ...(" ui/src/audio/transformersStt.ts` prints 1 (only the builders publish loading and ready).
3. `git diff --name-only origin/main...HEAD` lists exactly the files named in §8's table plus the five documents (the count is in §4).
4. All M1 to M3 commands exit 0. The cases in §4 pass; report the whole-suite count measured at M2.
5. The campaign of record shows every §6 row killed by its named case.
6. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1029 slice 1 -- " DECISIONS.md` prints 1.
7. The broad gate is green with a receipt: `scripts/run_test_gate.py --label bf-1029-s1 --receipt logs/gates/bf-1029-s1.receipt.json`.
8. The §13 scan prints nothing.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Prior Art and Blind Spots

**Internal:**
- BF-1011: the status store, A1's fixed failure codes and A2's sized-file fraction. Kept; this slice extends them.
- BF-320: the loaded worker. Kept.
- `docs/research/` holds no speech-to-text study (Grep `whisper|transformers.js` finds only `memvid-evaluation.md`, which is unrelated).
- `reference-projects.md`, judged against 2026-12-16: no row covers this problem. Overdue rows such as AG-UI (never reviewed) were considered and deferred as unrelated.

**External:**
- transformers.js `progress_callback` per-file events and v4.1's `progress_total` ([releases](https://github.com/huggingface/transformers.js/releases), [notes](https://instagit.com/huggingface/transformers.js/tracking-model-loading-progress-with-progress-callback-option.md)). Rejected for the size: it counts cached files, and A2 chose sized files.
- W3C [ARIA25](https://www.w3.org/WAI/WCAG22/Techniques/aria/ARIA25), [eBay](https://opensource.ebay.com/evo-web/components/progress-bar/accessibility) and [Visa](https://design.visa.com/components/progress/accessibility/): progress bars are not live regions, and announcing every change disrupts. Absorbed: announce on state change, keep the percentage visible but hidden, keep `aria-valuenow` on the bar.
- [Remotion is-whisper-model-cached](https://www.remotion.dev/docs/whisper-webgpu/is-whisper-model-cached) and transformers.js `is_cached` (`is_cached.d.ts:15`). Considered, deferred to S2 (preload at HXI start when cached).
- Capped exponential backoff is standard. Jitter was rejected: one local client per tab.

**Blind spots:**
1. A remembered model that fails to load shows the load-failed error; the next arm reads again.
2. A remembered model may be a large first download in a profile that never cached it.
3. The size grows as files join, because transformers.js starts files one after another.
4. A health answer that is malformed but 200 counts as unreachable, so a fallback keeps retrying (every 60 s once the backoff is spent) while that persists.
5. Browsers throttle timers in background tabs, so retries slow down there.
6. Every `ProfileChatTab` mount shows the notice and runs its own ready timer.
7. `localhost` and `127.0.0.1` are separate origins and remember separately.
8. Only the model id is stored; no audio.

## 16. Verified Against Codebase (2026-12-16, `3b26f9dee`; superseded by §17)

The draft's record, kept as the audit trail. The `ProfileChatTab.tsx`, `conversationController.ts` and mock-count lines below are as at `3b26f9dee`; §17 gives them at `4e69c1354`.

```
Read ui/src/audio/transformersStt.ts
  :23-33 BF-1011 contract   :48-53 status import   :68 DEFAULT_MODEL   :71 HEALTH_TIMEOUT_MS = 3000   :72 MAX_QUEUED_BEFORE_INIT
  :140-148 WorkerSession   :178 _knownModel   :181 _resolveEpoch   :213-231 _resetTransformersStt
  :339-347 _classifyHealth   :349-362 _readHealth (:360 unreachable)   :371-394 _applyModelOutcome (:378 DEFAULT)
  :427-439 _startInit (:437 loading publish)   :442-452 _createSession (:446 literal, :451)   :454-464 _retireSession
  :496-505 queue before init   :579-588 _failWorker   :594-633 _trackLoad (:599 ready, :628-632)
  :697-730 armTransformersStt (:716, :728)   :738-741 disarm keeps the worker   :748-753 terminate
Read ui/src/audio/transformersSttStatus.ts :10-11 single writer   :16   :18-27   :31-36   :41-43
Grep ProfileChatTab.tsx: :39-46 imports   :144-161 sttPercent/sttFailureText   :165-178 transformersTitle
  :505-518 health fetch   :522-533 sttStatus/sttPct/progress listener   :3195 tooltip   :3260-3291 bar
  :3294-3314 bf1011-stt-error   :3315 mic menu   :3118 arm   :994 claimStartedCall   :1315 Start
Read transformersWorker.ts :62-66 pipeline(task, model, {progress_callback}) (no device/dtype)   :134 awaits init   :154-158 catch
Grep conversationController.ts :49-53 imports   :327 armWhisperStt()   |  useMeetingMic.ts :69-70   |  IntentSurface.tsx :305
Read ui/node_modules/@huggingface/transformers/package.json :3 "version": "4.3.2"
  types/utils/devices.d.ts :19-32   dtypes.d.ts :17-31   hub.d.ts :168, :172   core.d.ts :222-247   model_registry/is_cached.d.ts :15
Read src/probos/routers/voice.py :44-93 /api/voice/health   Grep config.py :430, :438, :462-469
Grep D:\ProbOS\config\system.yaml :72 transformers_model: Xenova/whisper-small.en   (worktree copy :71 medium; never edited)
Read transformersStt.bf1011.test.tsx :100-101 loading helper   :268-284 (:278)   :390-406   :454-526 (:505, :524)   :528-557 (:549)
Read transformersStt.bf301.test.tsx :104-115   :191   |  ProfileChatTab.bf301.test.tsx :54-60   :300-307   :344-378
Read ui/e2e/_helpers.ts :125 fixtureAbort   :159 installIssue1369Isolation   :194-196 Worker denied   :233-247 fixture map
Read ui/e2e/meeting-avatars.spec.ts :84 health engine browser   :134-143 worker override   :157, :168 stale title pins
Batch draft (#1955/#1959): E8 after the sttPct line; E9 ternary on the error opening; "the existing BF-1011 <div> and its closing )} stay unchanged"; transformersStt.ts out of its scope; speechMicDevice exports publishSpeechMicStatus and SpeechMicStatus.
```

### Absence Verified (2026-12-16)

```
CLAIM: nothing but ProfileChatTab reacts to a speech-worker failure (the conversation controller cannot)
RUN:   Grep "onTransformersProgress|onTransformersSttStatus|status === 'error'" ui/src (non-test)
FOUND: ProfileChatTab.tsx:42,525; CameraLiveIndicator.tsx:20,85 (status read only); transformersStt.ts (definitions)
HOLDS: yes

CLAIM: no server route takes a client speech failure
RUN:   Grep "@router\.(get|post)\(" src/probos/routers/voice.py; Grep "client[_-]?(error|log|event|telemetry)" src/probos
FOUND: :44 /health, :117, :163, :235 (wake word); no client-log match
HOLDS: yes (S3 asks the main lane)

CLAIM: transformersSttStatus is never mocked; transformersStt is factory-mocked in 21 files
RUN:   Grep "vi\.mock\([^)]*transformersStt(Status)?'" ui/src (count)
FOUND: 21 files, all '…/transformersStt'
HOLDS: yes

CLAIM: no ?raw scanner reads transformersStt or its status module, and none pins the region
RUN:   Grep "(transformersStt|transformersSttStatus|transformersWorker|ProfileChatTab)(\.tsx?)?\?raw" ui; Grep "sttStatus|micMenuOpen|sttPct|bf1011" in the seven scanners
FOUND: seven ProfileChatTab scanners; no hit for the region names
HOLDS: yes

CLAIM: _setTransformersModel no longer exists
RUN:   Grep "_setTransformersModel" ui
FOUND: transformersStt.bf301.test.tsx:211 (a comment)
HOLDS: yes

CLAIM: port 5231 is free; no runAllTimers runs against the real speech module
RUN:   Grep "52[0-9][0-9]" ui/*.config.ts; Grep "runAllTimers" ui/src
FOUND: 5201-5229 only; ProfileChatTab.bf1027, ProfileChatTab.audioControl, conversationController.test (all mock transformersStt)
HOLDS: yes
```

### Builder verify-first steps (run on the actual base; report any difference before editing)

1. The batch and BF-1027 are merged: `grep -c -F 'data-testid="bf1022-mic-status"' ui/src/components/profile/ProfileChatTab.tsx` prints 1, and `ui/src/audio/speechMicDevice.ts` exports `publishSpeechMicStatus`. (True at `4e69c1354`.)
2. Every SEARCH anchor in §3 occurs exactly once.
3. Re-run the mock count (24) and the `?raw` list (7). A new file in either is reported.
4. The four files this slice edits or reads for anchors are unchanged since `4e69c1354`: `git diff 4e69c1354 -- ui/src/audio/transformersStt.ts ui/src/audio/transformersSttStatus.ts ui/src/components/profile/ProfileChatTab.tsx ui/src/__tests__/transformersStt.bf1011.test.tsx` is empty. If not, re-check §3.5's line numbers and report the difference before editing.
5. Port 5231 appears in no `ui/*.config.ts`.

## 17. Verified Against Codebase (2026-12-17, `4e69c1354`)

Re-verified on `origin/main` `4e69c1354` (PR #2182 merged; BF-1027's PR #2175 before it). The worktree is `D:\ProbOS-worktrees\speech-hxi-b22`, clean apart from the untracked prompt, `AGENTS.md` and `.codex/`. The bridge denies `git grep`, so the Grep tool did that work.

| # | Command (Read, Grep, git) | Result |
|---|---|---|
| 1 | `git log --oneline -3` | HEAD `4e69c1354` (merge of #2182) |
| 2 | `git diff 3b26f9dee 4e69c1354 --stat -- ui` | 18 files. Under `src/audio/`: `conversationController.ts`, `speechMicDevice.ts` (new), `voice.ts`, `voiceActivity.ts`, `voiceModulation.ts`. `voice.ts` and `voiceModulation.ts` come from `c4276f5c1` (#1910), merged into BF-1027 by `ee445a6d9`; this slice reads neither. Plus `BridgeEnvironment.tsx`, `ProfileChatTab.tsx` and tests |
| 3 | `git diff 3b26f9dee 4e69c1354 -- transformersStt.ts transformersSttStatus.ts transformersWorker.ts` | empty: §1, §3.1, §3.2 and their line numbers stand |
| 4 | `git diff 3b26f9dee 4e69c1354 -- ProfileChatTab.tsx` | +1 import `:49`, +8 `conversationSilenceTimeoutMs` `:143-149`, +1 `sendingRef` `:509`, +3 `micStatus` `:534-536`, +3 `:1236-1238`, call arm `:2225`, `:2260-2265`, `:2309`, +24 microphone region `:3317-3341` |
| 5 | `git diff 3b26f9dee 4e69c1354 --stat --` the bf1011, bf301, voiceE2E and IntentSurface tests, `ui/e2e`, the bf1027 configs, `components/perception` | empty |
| 6 | Read `transformersStt.ts` `:140-234`, `:326-465`, `:575-640`, `:695-756`; Grep the anchors | `:32-33` header, `:52` import, `:68` `DEFAULT_MODEL`, `:71` `HEALTH_TIMEOUT_MS = 3000`, `:72`, `:146-147` session, `:178` `_knownModel`, `:181` `_resolveEpoch`, `:229-231` reset tail, `:330` `_validModelId`, `:349-362` `_readHealth` (`:360`), `:364` `_sessionBusy`, `:371-394` `_applyModelOutcome` (`:378`), `:427-439` `_startInit` (`:437`), `:446`, `:451`, `:454-456` retire, `:581-583` fail, `:599`, `:621-632` `_trackLoad`, `:716`, `:728`, `:748-753` terminate calls `_retireSession` |
| 7 | Read `transformersSttStatus.ts` (whole, 75 lines) | `:16` failure type, `:23-26` loading/ready, `:31-36` `StatusFields`, `:41-43` `_sameStatus`: every §3.1 SEARCH matches |
| 8 | Read `ProfileChatTab.tsx` `:1`, `:36-49`, `:150-191`, `:3205-3374`; Grep anchors | `:1` React hooks; `:44-46` status import; `:153` `sttPercent`; `:157-170` failure texts; `:172` E1 anchor; `:174-187` `transformersTitle`; `:469` `micMenuOpen`; `:532-533` `sttStatus`/`sttPct` (E2); `:535-536` `micStatus`/`micStatusText`; `:3141` arm; `:3218` tooltip; `:3281-3314` bar (`:3290` `aria-valuenow`, `:3301-3303` title); `:3319-3340` microphone region; `:3341` E3; `:3359-3361` E4; `:3362` menu |
| 9 | Read `speechMicDevice.ts` (whole, 171 lines) | `SpeechMicStatus` `:20-25` (the `failed` variant has `kind`, `detail` and `stopped`); `publishSpeechMicStatus` `:86`; `speechMicStatusText` `:146-160` (null for `off`, `opening`, `refused` and an `open` with no missing choice). P10's literal type-checks |
| 10 | Read `ProfileChatTab.bf1022.test.tsx` `:1-221` | the harness at `:16-145`; it counts the corner's `[role="status"]` (`:178`, `:185`, `:191`) with the model `error` or `idle` |
| 11 | Read `transformersStt.bf1011.test.tsx` `:262-608`; Grep `toEqual(.*loading(` | `:100` helper; A1 `:278`, A2 `:524`, A3 `:549` are the lines named; `:381`, `:404` and `:447` are vessel-named models with no fallback, so they hold unchanged |
| 12 | Grep `vi\.mock\([^)]*transformersStt(Status)?'` in `ui/src` | 24 files (the 3 new ones are the batch's) |
| 13 | Grep `…ProfileChatTab(\.tsx)?\?raw` and friends in `ui` | the same 7 scanners; Grep in them for `sttStatus`, `micMenuOpen`, `bf1011`, `bf1022` and the region names finds nothing; `voice.balancedEnd:399` regex vs `ProfileChatTab.tsx:645` |
| 14 | Grep `runAllTimers`; Grep `describe(` in `conversationController.test.ts` | 3 files; the real-module describe `:132-315` runs no `runAllTimers` |
| 15 | Grep `_setTransformersHealthSource\|_resetTransformersStt()` in `ui/src` | 4 real-module users the draft did not list (§5); all answer with a model |
| 16 | Grep unnamed `ByRole('status')` | no `ProfileChatTab` unit test; the e2e `approval-ui.spec.ts:182-287` is scoped to `canonical-chat` (unchanged) |
| 17 | Grep `52[0-9][0-9]` in `ui/*.config.ts` | 5201 to 5229; 5231 free |
| 18 | Read `_helpers.ts` `:155-204`; Grep `:125` | `fixtureAbort` `:125`; isolation `:159`; media denied `:185-193`; `Worker`/`AudioContext` denied `:194-196` |
| 19 | Grep `meeting-avatars.spec.ts` | `:84` engine browser, `:139` worker override, `:157`/`:168` stale title pins (F1 unchanged) |
| 20 | Grep `startVoiceActivity(`; Read `voiceActivity.ts` `:605-654`; Grep `vad_engagement_enabled` in `ui/e2e` | `App.tsx:114-124` gates the mic on the flag; no e2e fixture sets it; `:607-612` a first start without the detector publishes nothing (the §7 premise) |
| 21 | Grep `CameraLiveIndicator.tsx` | `:20`, `:85` |
| 22 | Read `PROGRESS.md:3`; Grep `DECISIONS.md` | `:3` starts `**BF-1022 + BF-1025 slice 1 (`; `:11` Era V; `:13` `### BF-1022 -- ` (§12's verify-first holds) |
| 23 | `gh issue view 1964` | open; the body's lane note (§17, Schedule) |
| — | Not run | `tsc`, `vitest`, Playwright: nothing is built in a premise check; the Builder runs them (§8) |

**What changed from the draft (corrections; no design decision changed):**
- **Line numbers:** `ProfileChatTab.tsx` anchors and consumers moved (§0, §1, §3.5, §5). Every SEARCH block is unchanged; each still occurs once.
- **§3.5:** the predicted batch forms are replaced by the observed ones. The predictions were right: E8 sits after `sttPct`, E9's opening is a ternary, and the error `<div>` is unchanged.
- **Mock count:** 21 → 24 (§2, §5, §10, §12, Builder step 3).
- **§5:** four more real-module test files listed; the `runAllTimers` note restated (`conversationController.test` loads the real module in one describe, without `runAllTimers`); the corner-count tests added.
- **File 2's harness:** taken from `ProfileChatTab.bf1022.test.tsx` (it has the mic store and the corner). P8 and P10 also assert one `[role="status"]` in the corner. Counts unchanged.
- **§7:** the microphone-region premise is stated and asserted in B1 and B2.
- **§11:** the contract path was wrong (`…-speech-model-status.md`); it is now this file.
- **Builder step 4:** the base is now `4e69c1354` and covers all four files.

**Design check against the batch:**
- **One corner, one region per kind.** The batch made the corner one conditional chain. E3 and E4 add a third arm, so the microphone status, the model error and the notice never coexist, and no live region is duplicated. The bar is a `progressbar`, not a live region. When the microphone region shows, the notice is hidden: a microphone that won't open matters more than a loading note.
- **The error line shows only when the "Microphone status" region doesn't:** true (`:3319`, `:3341`).
- **P10 holds** (row 9). The slice reuses nothing from `speechMicDevice.ts` and leaves it alone. Its `localStorage` helpers belong to the device choice, and the speech-model memory belongs to the status store's single writer (`transformersStt.ts`). The slice adds no import from it; the precedence input (`micStatusText`) is already in `ProfileChatTab`.
- **Call arm:** the batch's `canListen`, `replyActive` and `silenceTimeoutMs` are untouched. The slice doesn't change when the mic listens, and speech captured during loading is still held (§2).

**Schedule.** #1964's body says "Not assigned to a lane: it is `ui/` work, so the HXI lane, after December 20 with the other HXI items" (filing session, 2026-11-29; the quoted Captain instruction is only "File it"). It routes the issue to a lane; no code or contract depends on that date. The HXI lane holds the claim and has merged the sibling HXI items (BF-1027, the batch). It does not gate S1.

## Build notes

Written at M4 on 2026-12-17 from the tree at `5cb3225cb` (M3's commit, branch `fix/bf-1029-s1-speech-model-loading-20261217`), the Builders' reports and the orchestrator's own runs. The counts of cases, rows and files are section 4's and section 6's, stated there once; the figures below are measurements, each labelled with its run. Review round 1 (below) repaired the candidate `f5f58dabb`; its figures are labelled with their trees.

### What was built

| Commit | Milestone | Content |
|---|---|---|
| `5e5315a0b` | this prompt | the Architect's 2026-12-16 draft, re-verified and revised in place against `origin/main` `4e69c1354` on 2026-12-17 (`Design: holds`, no premise failed) |
| `fa6954763` | M1 (Builder `bf1029-m1`) | `transformersSttStatus.ts`, `transformersStt.ts`, File 1 `ui/src/__tests__/transformersStt.bf1029.test.tsx`, and the amended assertions A1 to A3 of `transformersStt.bf1011.test.tsx` |
| `9985a1e17` | M2 (Builder `bf1029-m2`) | `ProfileChatTab.tsx` (E1 to E4) and File 2 `ui/src/__tests__/ProfileChatTab.bf1029.test.tsx` |
| `5cb3225cb` | M3 (Builder `bf1029-m3`) | `ui/e2e/bf1029-speech-model-status.spec.ts`, `ui/playwright.bf1029.config.ts`, `ui/vite.bf1029.config.ts` |

At `5cb3225cb`, `git log --oneline 4e69c1354..HEAD` lists these four. The comment-only commit of departure 8 follows M3. M4 is the documents phase: these Build notes, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.

Review round 1's repair follows (its own subsection below).

The production files (`transformersSttStatus.ts`, `transformersStt.ts` and `ProfileChatTab.tsx`) are the blocks of sections 3.1, 3.2 and 3.3 byte for byte: the orchestrator applied every SEARCH and REPLACE block to the base and got the Builders' files exactly.

### Red first

Each new case was run against the unchanged base code before the change: the Builders' runs, then the orchestrator's own on scratch exports of the base with the new file copied in and no stub. Every red case fails on behaviour. After the change every case of both files passes.

**File 1: 15 of its 16 cases are red; U10, a guard, is the one green.**

| Case | On the unchanged code |
|---|---|
| U1 | red: the missing `fallback` mark |
| U2 | red: init is tiny instead of the remembered small.en |
| U3 | red: the missing `fallback` mark (departure 1) |
| U4 | red: the key is null |
| U5 | red: there is no retry |
| U6 | red: there is no retry |
| U7 | red: the status stays `loading` |
| U8 | red: there is no retry |
| U9 | red: there is no retry |
| U10 | green: a guard (departure 2) |
| U11 | red: there is no retry |
| U12 | red: the missing `bytes` |
| U13 | red: the missing `bytes` |
| U14 | red: there is no retry |
| U15 | red: there is no retry |
| S1 | red: the missing `bytes` |

**File 2: 9 of its 11 cases are red; P5 and P9, the two guards, are green.** Each red case fails at its first notice assertion with `Unable to find an accessible element with the role "status" and name "Speech model status"`, after its premises passed.

| Case | On the unchanged code |
|---|---|
| P1 | red: the region is not found |
| P2 | red: the region is not found |
| P3 | red: the region is not found |
| P4 | red: the region is not found |
| P5 | green: a guard |
| P6 | red: the region is not found |
| P7 | red: the region is not found |
| P8 | red: the region is not found |
| P9 | green: a guard |
| P10 | red: the region is not found (its premise needs the notice; departure 4) |
| P11 | red: the region is not found (its premise needs the notice; added in review round 1, where it is also red on the reviewed candidate at the confirmation) |

### Counts on the built tree

Each is the Builder's run at the milestone named, repeated by the orchestrator on the built tree. The baseline is the base `4e69c1354` before the change.

| What | Command (from `ui/`) and tree | Result |
|---|---|---|
| types | `npx tsc -b` at `5cb3225cb` | exit 0 |
| M1 | section 8's M1 command at `fa6954763` | 57 files and 849 tests passed (baseline 56 files and 833 tests, plus File 1's 16) |
| M2 | section 8's M2 focused command, before its whole-suite step, at `9985a1e17` | 90 files and 1,054 tests passed (baseline 89 files and 1,044, plus File 2's 10) |
| the seven `?raw` scanners | their seven files by name (section 5), at `9985a1e17` | 7 files and 187 tests passed |
| `ProfileChatTab.bf1022.test.tsx` | that file by name, at `9985a1e17` | 4 tests passed |

### The whole UI suite

A measurement of this work tree, not of the change. The orchestrator ran `npx vitest run --maxWorkers=2 --cache=false` from `ui/` in `D:\ProbOS-worktrees\speech-hxi-b22` on the built tree (two runs, 573 to 692 s). Result: 546 files and 6,483 tests; 6,477 passed, 1 skipped and 5 failed, all five in one file, `src/__tests__/IntentSurface.bf812.test.tsx` (14 tests). That file's Python bridge (`tests/test_hxi_chat_integration.py:323`) asserts that the product code the venv imports lives under the work tree's own `src`. The venv (`D:\ProbOS\.venv`) is an editable install of `D:\ProbOS`, so in this work tree the assertion fails (run 1: `AssertionError`). With the work tree's `src` on `PYTHONPATH` the bridge starts and the file passes alone (14 of 14, 49 s); in a whole-suite run made while the other lane's gate was running, the bridge was killed by the test's own 50 s `execFile` timeout (run 2: `signal=SIGKILL` at 50,031 ms). `src/` and `tests/` are byte-identical between `4e69c1354` and this branch (`git diff --stat 4e69c1354 HEAD -- src tests` is empty at `5cb3225cb`), so neither failure can come from this change. CI's `ui-tests` job (`.github/workflows/ci.yml:230-274`) runs `npm run test` (`vitest run`, the whole suite) with `PROBOS_TEST_PYTHON` set to a venv installed from the checkout, and it passed on PR #2182, the merge that is this branch's base. Section 14 item 4 ("all M1 to M3 commands exit 0") therefore holds for every command except the whole-suite step of M2, which exits 1 in this work tree for the reason above.

### Browser results

Chromium 148.0.7778.96 (the Builder's runs and the orchestrator's): B1 and B2 pass (2 passed in about 15 s), twice in a row in the Builder's runs and again in the orchestrator's. The neighbour `playwright.bf1027.config.ts` still passes 4 of 4. B2's report-only values: the region's box is x 160.609, y 608.5, width 260, height 30; the mic button's box is x 398.609, y 644.5, width 22, height 25; the viewport is 1440 by 900; the boxes do not overlap and the region's right edge is inside the viewport. B1's reads of `/api/voice/health` were answered, then `connectionrefused`, then answered. `deniedHttp` and `deniedSockets` were empty in every run. The Builder checked its "never rendered" observer twice by adding a `bf1022-mic-status` element inside B2: B2 then failed at `the microphone region never rendered`, and the spec was restored.

### Departures

Eight departures from this prompt, numbered; each names the row it amends. Where one changes a section 4 case, that row was amended in the same edit as this note (section 8, Departures); section 6 needed none.

1. **U3 is red on the unchanged code.** Its scenario asserts `fallback: 'default'`, which the base never sets, so it is not a green guard as the "Fails without the change because" cell said; it kills T3. Amends: the section 4 row U3 (that cell) and section 8's M1 row ("U3/U10 green as guards" now reads "U10 green as a guard").
2. **U10's timer count.** `vi.getTimerCount() === 0` fails on correct code, because jsdom's `Storage` schedules a 0 ms timer for every `setItem`, `removeItem` and `clear` (`jsdom/lib/jsdom/living/webstorage/Storage-impl.js:74,81,89`) and `_rememberModel` writes on each vessel answer. File 1's helper `pendingTimers()` advances 0 ms and then counts; U10, U7, U11 and U14 use it. Amends: the section 4 row U10 (scenario text).
3. **U14 as worded is vacuous.** `+10000 -> reads 1` also passes when nothing retries, so U14, U7 and U11 assert a pending retry timer first. Amends: the section 4 row U14 (scenario text). The rows U7 and U11 stay as written: the added assertion does not contradict them.
4. **P10 is red on the unchanged code.** Its premise, that loading alone shows the notice, needs the notice, so it is not a green guard as the section 4 cell said; only P5 and P9 are. Amends: the section 4 row P10 (that cell).
5. **Section 6 escapes `||` as `\|\|`** in rows P5 and P10 (a table cell cannot hold a bare pipe), so `grep -c -F` of the cell text as written prints 0; a campaign unescapes the cell first (the orchestrator's did). Amends: nothing.
6. **File 2 is the 25th file that factory-mocks `transformersStt`.** Sections 2, 5, 10 and 12 (and `DECISIONS.md`, which copies section 12's entry) say 24, the count at the base `4e69c1354`; they stand as the count of that tree. On the built tree the section 17 row 12 command (Grep `vi\.mock\([^)]*transformersStt(Status)?'` in `ui/src`) lists 25 files, File 2 being the new one (M4's own run). Amends: nothing.
7. **M3 reads section 7 as follows.** (a) B2 step 2 names only the inner progress event, so the spec wraps it as `{type: 'progress', event}` on worker 0, as B1 step 4 does. (b) The spec's `fixtures()` keeps the GET entries and drops the four write entries (synthesis, playback, PATCH, chat POST), because the spec writes nothing (three of the GET entries were deleted again in review round 1, finding 3). (c) `deniedHttp` is asserted fully empty (the copied harness allowed audio reads). (d) The spec keeps no storage check, so no `hxi_stt_configured_model` exemption was needed. (e) Section 7 says `vad_engagement_enabled` has no match in `ui/e2e`; the only fixture that names it is `ui/e2e/fixtures/ad1312s3-config-snapshot.json`, which sets it to `false` and which only `ad1312s3-settings.spec.ts` uses. The premise that no e2e fixture sets it true holds. Amends: nothing.
8. **Test comments.** PROMPT section 4 did not say what a case comment holds. M1 and M2 wrote comments that name the section 6 rows a case kills (for example `// U1: kills T1, T14, T17.`), and the comments of U3 and P10 called them guards although both are red on the unchanged code (departures 1 and 4). A comment-only Builder, run by the orchestrator after M3 and committed on its own, rewrote every case comment of File 1 (16) and File 2 (10), the last sentence of File 2's header comment and the second comment line of P10, to the case id and the premise only, as the Architect ruled for the BF-1022 batch (that contract's amendment A1: section 6 alone names rows). Nothing but `//` comment text changed; no code, no assertion. Amends: nothing.

### Readings where this prompt was silent

M1 (File 1 and the code):

- The harness copies only what File 1 uses.
- `beforeEach` installs fake timers for every case, clears the memory key and zeroes `reads`.
- Status shapes are asserted with `toStrictEqual` and init payloads with `toEqual` (rows U6 and U10 name `toEqual(loading(MEDIUM))`).
- U15's "worker 2" is the second worker created; its factory throws at +2 s and +6 s and works at +14 s.
- A2 and A3 got an inline reason too, and A3 is split over three lines.

M2 (File 2 and `ProfileChatTab.tsx`):

- `afterEach` drops `stopVoiceActivity()`, `_resetPcmSubscribers()` and the device-key removal (no case starts listening or writes the key) and adds `vi.useRealTimers()` and the two resets this prompt names, `_resetTransformersSttStatus()` and `publishSpeechMicStatus({ state: 'off' })`.
- `renderTab` also asserts that both stores are at rest and that the corner holds no status region.
- P4 and P6 install fake timers after `renderTab`, because the render waits on a real clock.
- P6 counts timers (through `pendingTimers()`) and asserts that the 4 s ready timer is armed and then fires.
- Extra assertions beyond the table: P2 (no hidden span), P3 (a second status checks the 1 MB minimum of section 3.4), P4 (the store stays `ready`), P6 (a loading-with-progress step where the fallback sentence still shows and the bar reads 50), P7 (a `ready` step).
- P8's order is loading first, then a right-click to open the menu, then a second right-click.
- P5 and P9 wait for the idle tooltip.

M3 (the browser spec):

- The 1:1 with Ezri opens with no call live (`metadata: {}`), as bf1027's `openChat` does.
- Three copied GET fixtures were never read in either case (`/api/threads?include_archived=false&limit=100`, `/api/threads/summaries` and `/api/avatars/tts/status`) and were deleted in review round 1 (finding 3).
- One module-level `page` is created in `beforeEach` before the isolation.
- "Absent throughout" is a first hard `toHaveCount(0)` plus a mutation observer over every added node, read at the end of each case.
- `posted` is compared as exact arrays.
- "Within 6 s" is `timeout: 6000`.
- Each case has `test.setTimeout(120_000)`.
- The ellipsis is written `\u2026` so the file stays ASCII.
- The attached evidence has a `healthReads` field that is not asserted.

### Campaign of record

Section 6's campaign, run by the orchestrator (the harness and the table tool are the orchestrator's, not in the repository) on an export of `a0e707754` (review round 1's code repair; tree `995bdafe8d474147ef1c7e7690d34c9aef6d2295`) in two parts: B1029A, the 32 Vitest rows, and B1029B, the browser row B1. sha256 of the three mutated files in that export (working-tree line endings; their git blobs are `4eafbe56af24`, `535c6f72fe85` and `eee3579a9a44`): `transformersStt.ts` `28f651d20582c5f64554d24c92c51806710dce6d661131ebcfadf07301aceebe`; `transformersSttStatus.ts` `1007d83997f3049af0eb33d4cc3aed9187c8cf6a2e87345cd2044c3748213881`; `ProfileChatTab.tsx` `097b673076edae25172746a960d545ba0c8f8c203811019c563349a6cd71d5d9`. **33 of 33 rows killed by the case their row names, 0 restore failures.** Baselines: part B1029A 81 passed (File 1, File 2 and the bf1011 file; 8.9 s) and part B1029B 2 passed (18.9 s). Each row's named case is among the failing titles of its full log (checked by script; the harness keeps at most 12 titles per row, so for T1, T14 and T17, which fail more, the named case U1 shows only in the full log). The documents commit after `a0e707754` changes no `ui` file, so the three mutated files are the candidate's. The first campaign, on `5cb3225cb` before review round 1's repair (32 of 32 rows killed, 0 restore failures, baselines 80 and 2; sha256 of `transformersStt.ts` `7730811b2fdd3e358dd415373422a3d579c9393516040c53ec5e3ce1c3ebe7e4` and of `ProfileChatTab.tsx` `c9f66ca616a12c6f2136032ef592708a9015be3dccbfa166996b912bf0b67a21`), is superseded: `transformersSttStatus.ts` was the same file, and the repair changed `transformersStt.ts` (two comment lines) and `ProfileChatTab.tsx` (4 insertions, 1 deletion).

Per file: `transformersStt.ts` 20 rows (T1 to T19 and B1), `transformersSttStatus.ts` 2 (ST1 and ST2), `ProfileChatTab.tsx` 11 (P1 to P11). A mutant may fail more cases than its named one (section 6): 15 of the 33 rows do (T1, T2, T4, T5, T10, T14 to T18, ST1, ST2, P2, P3 and P4; the largest, T1, fails 19 others, eight of them cases of `transformersStt.bf1011.test.tsx`; ST2, P2, P3 and P4 also fail P11, which reads the same paths); the other 18 fail only their named case. B1 is the browser kill of the mutant T14 also names (it drops the `fallback` mark from the published loading status): case B1 fails with `Expected: "Using Xenova/whisper-tiny.en for now: ..."` and `Received: "Loading speech model Xenova/whisper-tiny.en..."` (the received text ends in an ellipsis character; shown here as three dots), and B2 passes. No row survived and none was inconclusive.

### Review round 1

Round 1 (the whole candidate `f5f58dabb`, tree `99352f77899788fc7e48960afda349679121f7a1`; `Diff Reviewer`, `gpt-6.1-sol`, an independent model from the authors; 23.4 minutes): NOT READY, `Size findings: 1`. Properties 1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 16 and 17 held (the reviewer traced the retry lifetime through every session transition with line numbers; all 32 `old` counts were 1); 6, 14 and 15 did not hold completely, through findings 1 and 2. The reviewer ran nothing in Node.

| Finding | Severity, reach, regression | What | Ruling and repair |
|---|---|---|---|
| 1 | P2, ordinary, regression no | the ready effect depended on the whole status snapshot, so a change of the fallback mark alone (the vessel confirming the resident model inside the 4 s after the fallback model became ready) cancelled its timer and cleared the ready model; the "ready" line was lost | a defect; the Architect's option B (the 4 s belong to the load): the effect's dependencies are the state and the model (`ProfileChatTab.tsx`, E2); case P11 added to File 2 (red before the repair); row P11 added to section 6 |
| 2 | P3, ordinary, regression no | an at-most-one-GET-per-minute bound was written in the code comment, sections 2, 3.2 and 12 and DECISIONS.md, but the retry gaps are 2, 4, 8, 16 and 32 s before they settle at 60 s, and a mic arm also reads | the wording corrected in the code comment, sections 2, 3.2, 12 item 3 and 15 and DECISIONS.md; the implementation is unchanged |
| 3 | P3, ordinary (test harness), regression no, tagged size | three fixture entries of the browser spec that no case reads (saved isolation records: 0 deliveries in both cases, 23 and 21 in all) | deleted in round 1 with the other repairs; the afterEach that asserts no read was denied keeps the spec fail-closed |

The Architect's ruling (design holds; finding 1 a defect, option B; the wording; the deletion; round 2 a delta review) is in the bridge answer `architect-bf1029-r1.out.txt` of the orchestrator's session and in this contract's amended sections. The orchestrator confirmed finding 3 itself from the saved isolation records (counts 23 and 21, none for the three keys) and finding 1 by reading the effect; P11's red-first run is the reproduction.

The repair is the code commit `a0e707754`. Its runs, one command after the other, were the code Builder's; the orchestrator repeated `npx tsc -b`, the three-file command, the seven scanners, M2's command and both browser specs. `npx tsc -b` exit 0. File 1, File 2 and the bf1011 file: 81 passed (File 2 alone: 11). M1's command (section 8): 57 files and 849 tests passed. M2's focused command: 90 files and 1,055 tests passed (1,054 at the round-1 candidate, plus P11). The seven `?raw` scanners of `ProfileChatTab.tsx`: 7 files and 187 tests passed. Red first for P11 (the orchestrator's runs on scratch exports with the new File 2 copied in): on the round-1 candidate's production code exactly P11 fails (1 failed, 10 passed), with `Unable to find an accessible element with the role "status" and name "Speech model status"` at File 2 `:407`, step 5; on the base 9 of the 11 cases fail (P5 and P9 pass). Chromium 148.0.7778.96: B1 and B2 pass (2 passed in about 14 s; B2's report-only boxes are unchanged) and the neighbour `playwright.bf1027.config.ts` passes 4 of 4; the saved isolation records show B1 with 23 deliveries and B2 with 21, `deniedHttp` and `deniedSockets` empty, and none for the three deleted keys. The campaign of record above ran on this repaired code: 33 of 33 rows killed by their named case, row P11 by P11.

Round 2 (the delta of the repair, `f5f58dabb` to `b2a54b697`, 9 files; `Diff Reviewer`, `gpt-6.1-sol`; 12.9 minutes): **READY, no finding, `Size findings: 0`.** The reviewer traced the effect under the new dependencies through the sequences of round 1's property 14 and the six the Architect added (the mark clearing inside the window, after it, `loading(M, fallback)` to `loading(M)` to `ready(M)`, fraction ticks, `error` inside the window, a reset); enumerated every row's full campaign log (33 named failures, 33 restores by hash) and the three production blobs against the campaign record; read the saved isolation records (B1 23 deliveries and B2 21, none for the three deleted keys, `deniedHttp` and `deniedSockets` empty); ran the retired-phrase grep (only the corrected sentences and unrelated older entries match); and checked the scope (exactly the nine files), the counts and the ledger. It ran nothing in Node and did not replay all 24 section 3 blocks (the orchestrator's script did: all equal at `refs/review/bf1029-c2`). One remark on the orchestrator's brief, not on the candidate: fraction and bytes ticks still update the visible download detail and the progress value; they change no ready-window state and do not re-run the effect. `Size findings` over the slice: 1 (round 1's three unused fixture entries, deleted in round 1).

### Findings recorded

1. jsdom's `Storage` timers (departure 2) matter to any later case that counts timers while the memory key is written: advance 0 ms first, as `pendingTimers()` does.
2. `ui/tsconfig.json` includes only `src` (line 21), so the spec and the two configs are outside `npx tsc -b`.
3. Section 10's F1 is unchanged: `meeting-avatars.spec.ts` is byte-identical to the base (`git diff --stat 4e69c1354 HEAD -- ui/e2e/meeting-avatars.spec.ts` is empty at `5cb3225cb`), so the stale bar-title pins at `:157,168` stand. This slice does not touch that spec. The duplicate search found it already filed: F232 on #2034 (comment 7781521638) records the same two assertions (`:157` and `:168`), so no new issue is filed.
