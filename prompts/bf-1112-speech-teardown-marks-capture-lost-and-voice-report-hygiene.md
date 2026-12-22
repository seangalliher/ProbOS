# BF-1112 -- a speech-model teardown marks the conversation arm's capture lost as a failure does, the barge-in detector's failure reports are best effort, and three comments state the rules the code implements (#2034 F245, F257, F244, F242)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22
**Status:** ready to build after batch 1 (BF-1107 to BF-1109) and batch 2 (BF-1110, BF-1111) merge, in its own branch. Blocks are written against `4066936b35809c9e74b246dabe9007cbfe4209bc` (`origin/main` `8cb5184f5` plus batch 1). Neither BF-1110 nor BF-1111 touches `ui/src/audio` or `ui/src/__tests__/BargeInDetector.test.ts`. If a blob differs at the build base, re-anchor mechanically, and ask the Architect if a design point moves.
**Dependencies:** none.
**Estimated tests:** §4. 6 new cases (6 red) in 2 existing files. No existing assertion is rewritten.
**Save as:** `prompts/bf-1112-speech-teardown-marks-capture-lost-and-voice-report-hygiene.md`

## 0. Scope

**In scope (UI only):** #2034 F245 (plus its sibling, a teardown with no failure before it), F257, F244 and F242.

Files:
- production: `ui/src/audio/conversationController.ts`, `ui/src/audio/bargeInDetector.ts`, `ui/src/audio/transformersStt.ts` (comments only), `ui/src/audio/speechMicGuard.ts` (a comment only);
- tests: `ui/src/audio/__tests__/conversationController.sttRecovery.bf1029s3.test.ts` and `ui/src/__tests__/BargeInDetector.test.ts` (cases appended).

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `ProfileChatTab.tsx`, `transformersSttStatus.ts`, `speechRecognitionArbiter.ts`, `voiceActivity.ts`;
- every test file not named in §4;
- shipped contracts under `prompts/` (they are archival);
- the other open items of #2034.

## 1. Problem (anchors in `4066936b`)

1. **A teardown consumes the arm's recovery (F245).**
   - `_onSttStatus` (`conversationController.ts:545-556`) sets `_sttCaptureLost` only at `error` (`:547-548`). It clears the mark at the next status that is not `error` (`:551-552`) and queues `_retapAfterFailure` (`:555`), which returns at `idle` or `error` (`:560`).
   - `terminateTransformersStt` publishes `idle` (`transformersStt.ts:895`) and then cancels every capture (`:896`). It runs from `beforeunload` (`:955-957`) and from the tests' reset (`:244-245`).
   - Three sequences tap nothing:
     - (a) `error`, `idle`, the microtask, then a worker;
     - (b) `error`, a worker, `idle` before the microtask, then a worker;
     - (c) `idle` alone, then a worker.
2. **The Captain's press is ignored there.** After each sequence the mark is false, and `_whisperUnsubArmed` keeps its old value, so `live()` (`:417`) reads true while the capture is cancelled. The press at `ProfileChatTab.tsx:3384` then returns without the restart that would start a worker.
3. **Two failure reports can throw (F257).** `_reportEpisodeObserverFailure` (`bargeInDetector.ts:90-94`) and `_reportCallbackFailure` (`:105-109`) call `console.warn` unguarded, inside the `catch` blocks at `:193`, `:221` and `:224`. A console that throws escapes them: at `:221` the disarm stops before `state.unsub = null` (`:222`) and before the episode report (`:224`). BF-1095 guards the same shape at `speechRecognitionArbiter.ts:199`.
4. **Two comments state a rule the code does not implement (F244).** These are `transformersStt.ts:817-818` and `:838-839`. The rule is:
   - a session with no model yet loads the model the read names (`:474-476`);
   - the read's model is compared with the current session's (`:493`);
   - a pending job keeps the model (`:499-501`; `_sessionBusy`, `:460-465`);
   - otherwise the session is replaced (`:504` → `_retireSession`, `:560`).
5. **A comment names one cause where there are two (F242).** `speechMicGuard.ts:103` says "the slot belongs to the newer one". A startup also stops being current when a stop (`voiceActivity.ts:823`) or the automatic-reopen limit's release (`:551`) calls `_releaseLoop` (`:842`), and then no newer startup follows.

## 2. Solution (where another section restates a rule, this section governs)

1. **The rule (F245).**
   - A status with no worker, `error` or `idle`, marks the arm's capture lost.
   - The next status with a worker (`resolving`, `loading` or `ready`) clears the mark and queues one retap.
   - The retap taps only if the status still has a worker when it runs (`:560`, unchanged). A status with no worker before then marks the capture lost again.
   - The arm's end clears the mark (`:936`, unchanged).

   The change is one condition in `_onSttStatus`, plus the four comments that state the rule (CC-E1 to CC-E4).
2. **`live()` reads false while the capture is marked lost,** from a status with no worker to the next status with a worker. The Captain's press in that time therefore restarts the capture (`ProfileChatTab.tsx:3384`, unchanged), and that restart is the explicit arm that starts a worker. That next status clears the mark (`:552`) and then queues one retap (`:555`), so clearing the mark does not wait for the retap. `live()` (`:417`) is unchanged: the arm owns the controller, its capture handle is not null, and the mark is clear. CC-E1's comment says so.
3. **The two failure reports are best effort (F257)**, in the arbiter's form (`speechRecognitionArbiter.ts:199`): `try { console.warn(...); } catch { /* ... */ }`. The once-per-page flags are set before the report, as today.
4. **Three comments are reworded:** two for F244 (ST-E1, ST-E2) and one for F242 (MG-E1). Each states the rule at the lines §1 cites. `transformersStt.ts:43` was checked and is not changed: "another model" there means another than the resident model, and a busy worker is retried at `:500`.
5. **Visible text:** none added or changed. **Log lines:** none added. The two reports keep their texts.

**Rejected:**
- Clearing the mark only at a tap (the filed owner text). It needs a guard against two queued retaps, and it leaves sequence (c) unmarked.
- A `pageshow` re-arm: new lifecycle wiring the rule does not need.
- Retrying a failed retap: it would warn at every status change (§9).
- A shared safe-warn helper: three call sites in two files, one of them outside this wave.

*Decided by the Architect within the delegated envelope:* a UI recovery, a logging guard and comments. No control is weakened.

## 3. The change

### 3.1 `ui/src/audio/conversationController.ts`

**CC-E1**
SEARCH:
```ts
/** BF-1025 S2a (#1959): an arm's handle to the open mic's capture (``ArmOptions.onCapture``). */
export interface OpenMicCapture {
  /** True while this arm owns the controller and its capture listens: the mic lease was granted, the capture is
   *  tapped, and no speech-worker failure has cancelled it since (BF-1029 S3's ``_sttCaptureLost``). */
  live(): boolean;
```
REPLACE:
```ts
/** BF-1025 S2a (#1959): an arm's handle to the open mic's capture (``ArmOptions.onCapture``). */
export interface OpenMicCapture {
  /** False when this arm no longer owns the controller or holds no capture, and while a speech-worker failure or a
   *  teardown of the speech module has marked its capture lost (BF-1029 S3's ``_sttCaptureLost``; BF-1112 added the
   *  teardown). The next status with a worker clears the mark, then queues one retap; clearing the mark does not
   *  wait for that retap. */
  live(): boolean;
```

**CC-E2**
SEARCH:
```ts
let _sttStatusUnsub: (() => void) | null = null; // BF-1029 S3: this arm's watch on the speech model's status
let _sttCaptureLost = false; // BF-1029 S3: a speech-worker failure cancelled this arm's capture
let _ownershipGeneration = 0;
```
REPLACE:
```ts
let _sttStatusUnsub: (() => void) | null = null; // BF-1029 S3: this arm's watch on the speech model's status
let _sttCaptureLost = false; // BF-1029 S3, BF-1112: a speech-worker failure or a teardown cancelled this arm's capture
let _ownershipGeneration = 0;
```

**CC-E3**
SEARCH:
```ts
  _whisperUnsubArmed = armWhisperStt();
  if (!_owns(owner)) return;
  // BF-1029 S3 (#1964): a failed worker cancels this capture; the arm taps the next worker an explicit arm starts.
  _sttStatusUnsub = onTransformersSttStatus(() => _onSttStatus(owner));
```
REPLACE:
```ts
  _whisperUnsubArmed = armWhisperStt();
  if (!_owns(owner)) return;
  // BF-1029 S3 (#1964), BF-1112: a failed worker or a teardown cancels this capture; the arm taps the next worker.
  _sttStatusUnsub = onTransformersSttStatus(() => _onSttStatus(owner));
```

**CC-E4**
SEARCH:
```ts
/** BF-1029 slice 3 (#1964): a failed speech worker cancels every capture, this arm's too (transformersStt's
 *  ``_failWorker``), and the arm went on listening and heard nothing, even after a mic press loaded the model
 *  again. The failure is marked here. When an explicit arm elsewhere (a mic press) starts a new worker, the
 *  status leaves ``error`` and this arm taps that worker once. The arm never starts a worker after a failure
 *  itself: only an explicit arm retries a failed model (BF-1011). */
function _onSttStatus(owner: ControllerOwner): void {
  if (!_owns(owner)) return;
  if (getTransformersSttStatus().state === 'error') {
    _sttCaptureLost = true;
    return;
  }
  if (!_sttCaptureLost) return;
  _sttCaptureLost = false; // one tap per failure
  // The new worker's status is published from inside the other arm's session start (transformersStt.ts
  // ``_startInit``, before its queue flush), so this arm taps after that arm returns.
  queueMicrotask(() => _retapAfterFailure(owner));
}
```
REPLACE:
```ts
/** BF-1029 slice 3 (#1964): a failed speech worker cancels every capture, this arm's too (transformersStt's
 *  ``_failWorker``), and the arm went on listening and heard nothing, even after a mic press loaded the model
 *  again. BF-1112 (#2034 F245): a teardown (``terminateTransformersStt``, which publishes ``idle``) cancels every
 *  capture too. So a status with no worker, ``error`` or ``idle``, marks this arm's capture lost. The next status
 *  with a worker (``resolving``, ``loading`` or ``ready``) clears the mark and queues one retap, which taps only
 *  if the status still has a worker when it runs; a status with no worker before then marks the capture lost
 *  again. The arm never starts a worker itself after a failure or a teardown: only an explicit arm retries a
 *  failed model (BF-1011). */
function _onSttStatus(owner: ControllerOwner): void {
  if (!_owns(owner)) return;
  const state = getTransformersSttStatus().state;
  if (state === 'error' || state === 'idle') {
    _sttCaptureLost = true;
    return;
  }
  if (!_sttCaptureLost) return;
  _sttCaptureLost = false; // at most one tap per lost capture
  // A new worker's status is published from inside its session start (transformersStt.ts ``_createSession`` or
  // ``_startInit``, before its queue flush), so this arm taps after that start returns.
  queueMicrotask(() => _retapAfterFailure(owner));
}
```

### 3.2 `ui/src/audio/bargeInDetector.ts`

**BD-E1**
SEARCH:
```ts
/** BF-1025 S2b-2 (#1959): log-and-degrade, once per page. The detector is already detached and only that episode's
 *  report is lost; an observer that throws may throw again at every later disarm. The warning's text is fixed and
 *  holds no audio, no transcript and no agent id; its second argument is the observer's own thrown value, passed as it
 *  is (the record the detector hands the observer is numbers and one boolean). */
function _reportEpisodeObserverFailure(err: unknown): void {
  if (_episodeObserverFailureReported) return;
  _episodeObserverFailureReported = true;
  console.warn('[voice] BF-1025: a barge-in episode observer failed; the detector is detached and that episode is not reported.', err);
}
```
REPLACE:
```ts
/** BF-1025 S2b-2 (#1959): log-and-degrade, once per page. The detector is already detached and only that episode's
 *  report is lost; an observer that throws may throw again at every later disarm. The warning's text is fixed and
 *  holds no audio, no transcript and no agent id; its second argument is the observer's own thrown value, passed as it
 *  is (the record the detector hands the observer is numbers and one boolean). BF-1112 (#2034 F257): the report is
 *  best effort, as BF-1095's arbiter report is: a console that throws is ignored, so the disarm still resets the
 *  detector and returns. */
function _reportEpisodeObserverFailure(err: unknown): void {
  if (_episodeObserverFailureReported) return;
  _episodeObserverFailureReported = true;
  try { console.warn('[voice] BF-1025: a barge-in episode observer failed; the detector is detached and that episode is not reported.', err); } catch { /* BF-1112: best effort; a console that throws must not stop the disarm */ }
}
```

**BD-E2**
SEARCH:
```ts
/** BF-1091 (#2034 F252): the detector's two other callback failures, each reported once per page like ``onEpisode``'s
 *  (log-and-degrade). The texts are fixed and hold no audio, no transcript and no agent id; the second argument is the
 *  thrown value, passed as it is. */
type DetectorCallbackFailure = 'barge-in' | 'unsubscribe';
```
REPLACE:
```ts
/** BF-1091 (#2034 F252): the detector's two other callback failures, each reported once per page like ``onEpisode``'s
 *  (log-and-degrade). The texts are fixed and hold no audio, no transcript and no agent id; the second argument is the
 *  thrown value, passed as it is. BF-1112 (#2034 F257): best effort, like ``onEpisode``'s: a console that throws is
 *  ignored, so the frame handler returns and the disarm still reports the episode. */
type DetectorCallbackFailure = 'barge-in' | 'unsubscribe';
```

**BD-E3**
SEARCH:
```ts
function _reportCallbackFailure(which: DetectorCallbackFailure, err: unknown): void {
  if (_callbackFailuresReported.has(which)) return;
  _callbackFailuresReported.add(which);
  console.warn(_CALLBACK_FAILURE_WARNINGS[which], err);
}
```
REPLACE:
```ts
function _reportCallbackFailure(which: DetectorCallbackFailure, err: unknown): void {
  if (_callbackFailuresReported.has(which)) return;
  _callbackFailuresReported.add(which);
  try { console.warn(_CALLBACK_FAILURE_WARNINGS[which], err); } catch { /* BF-1112: best effort; a console that throws must not stop the frame handler or the disarm */ }
}
```

### 3.3 `ui/src/audio/transformersStt.ts` (comments only)

**ST-E1**
SEARCH:
```ts
 * BF-1029 slice 2 (#1964): load the configured model with no capture, so the first arm after it only listens.
 * Starts a worker when none is resident and re-reads the configured model, as an arm does: a model the vessel
 * names since the last read replaces an idle worker now, not at the next arm. A failed model is not retried
 * here; an explicit arm retries it, as the failure text says. Registered with ./speechModelPreload, which
 * ProfileChatTab calls when a call opens.
 */
function _preloadModel(): void {
```
REPLACE:
```ts
 * BF-1029 slice 2 (#1964): load the configured model with no capture, so the first arm after it only listens.
 * Starts a worker when none is resident and re-reads the configured model, as an arm does: a session with no
 * model yet loads the model the read names, and one whose model differs from the read's is replaced when no job
 * is pending on it, now rather than at the next arm (BF-1112, #2034 F244). A failed model is not retried here;
 * an explicit arm retries it, as the failure text says. Registered with ./speechModelPreload, which
 * ProfileChatTab calls when a call opens.
 */
function _preloadModel(): void {
```

**ST-E2**
SEARCH:
```ts
 * only re-subscribe the PCM tap; the model stays resident. BF-1011:
 * a new arm also re-reads the configured model; an idle resident worker
 * is retired and replaced when it changed, and a failed one is replaced.
 */
export function armTransformersStt(scope?: TransformersCaptureScope): () => void {
```
REPLACE:
```ts
 * only re-subscribe the PCM tap; the model stays resident. BF-1011:
 * a new arm also re-reads the configured model; a resident worker whose
 * model differs from the read's is retired and replaced when no job is
 * pending on it (BF-1112, #2034 F244), and a failed one is replaced.
 */
export function armTransformersStt(scope?: TransformersCaptureScope): () => void {
```

### 3.4 `ui/src/audio/speechMicGuard.ts` (a comment only)

**MG-E1**
SEARCH:
```ts
    const refusal = speechMicVerdict({ label, channelCount }, await hearingForGuard());
    // A startup that is no longer current publishes nothing: the slot belongs to the newer one.
    if (owner !== undefined && !owner.current()) return false;
```
REPLACE:
```ts
    const refusal = speechMicVerdict({ label, channelCount }, await hearingForGuard());
    // A startup that is no longer current publishes nothing: the slot belongs to a newer startup or to nobody.
    if (owner !== undefined && !owner.current()) return false;
```

## 4. Tests

**Test files (keys).** A block whose id begins with one of these keys is a test block:

| Test file |
|---|
| T1 `ui/src/audio/__tests__/conversationController.sttRecovery.bf1029s3.test.ts` |
| T2 `ui/src/__tests__/BargeInDetector.test.ts` |

- **T1** mocks the speech module at the import boundary. `_stt.arm` is a call counter that returns a no-op disarm. The status store is the real module, written by the cases. The cases rely on the arm's call count; C13 also reads the conversation state and the `live()` of the capture its arm hands to `onCapture`. The real arm creates no session while one is resident (`transformersStt.ts:860`), so a retap publishes nothing, and neither does the mock. T1's `beforeEach` and `afterEach` reset the controller, the arbiter and the status.
- **T2** replaces `voiceActivity`'s `subscribePcm`; `captured.unsub` is the real unsubscribe's shape (it returns `void`). The `afterEach` of the BF-1091 `describe` restores the `console.warn` spy, which is where the new cases go.
- **State after a failed assertion:** no case holds a deferred request or a recognition. The `afterEach` blocks above also run after a failure.

| Case | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|
| C11 | red | premise: after `error`, `idle` and a flush, the arm has 1 call. After `LOADING` and `READY` the arm has 1 call; expected 2 |
| C12 | red | premise: after `error`, `LOADING`, `idle` and a flush, the arm has 1 call. After the next `LOADING` the arm has 1 call; expected 2 |
| C13 | red | premise: after `READY`, `{ arms: 1, live: true }`. After `idle` and a flush, `{ arms: 1, live: true }`; expected `{ arms: 1, live: false }` |
| D7 | red | premises: the observer threw, and `warn` was called and threw. `thrown` is `Error: console refused`; expected `null` |
| D8 | red | premises: `onBargeIn` threw, and `warn` was called and threw. `thrown` is `Error: console refused`; expected `null` |
| D9 | red | premises: the unsubscribe threw, and `warn` was called and threw. `{ thrown: Error('console refused'), episodes: 0 }`; expected `{ thrown: null, episodes: 1 }` |

Totals: 6 new cases (6 red). **Green guards** (existing, unchanged): C3 (`error` then `idle` taps nothing), C4, C6 (one tap per lost capture), C9 and C10 for F245; D3, D5 and D6 for F257.

### 4.1 `ui/src/audio/__tests__/conversationController.sttRecovery.bf1029s3.test.ts`

**T1-E1**
SEARCH:
```ts
  it('C10 a new arm after a failure taps once, at its own arm, and not again when the worker loads', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    disarmConversationMode();
    armConversationMode({ agentId: 'ezri' });
    expect(_stt.arm).toHaveBeenCalledTimes(2);
    setTransformersSttStatus(LOADING);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });
});
```
REPLACE:
```ts
  it('C10 a new arm after a failure taps once, at its own arm, and not again when the worker loads', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    disarmConversationMode();
    armConversationMode({ agentId: 'ezri' });
    expect(_stt.arm).toHaveBeenCalledTimes(2);
    setTransformersSttStatus(LOADING);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });

  // C11 to C13 (BF-1112, #2034 F245): a teardown publishes idle and cancels every capture, as a failure does.
  it('C11 a failure and then a teardown (idle) leave the capture lost: the next worker is tapped once', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus({ state: 'idle' });
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(1); // premise: nothing is tapped while no worker is resident (C3)
    setTransformersSttStatus(LOADING);
    await flushMicrotasks();
    setTransformersSttStatus(READY);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });

  it('C12 a teardown (idle) after a new worker, before its retap runs, leaves the capture lost: the worker after it is tapped once', async () => {
    armConversation();
    setTransformersSttStatus(FAILED);
    setTransformersSttStatus(LOADING);
    setTransformersSttStatus({ state: 'idle' });
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(1); // premise: the queued retap found no worker and tapped nothing
    setTransformersSttStatus(LOADING);
    await flushMicrotasks();
    expect(_stt.arm).toHaveBeenCalledTimes(2);
  });

  it('C13 a teardown (idle) alone marks the capture lost: live() reads false while the mark is set, and the next worker is tapped once', async () => {
    const captures: Array<{ live(): boolean }> = [];
    armConversationMode({ agentId: 'ezri', onCapture: (capture) => { captures.push(capture); } });
    expect(getConversationState()).toBe('listening');
    expect(captures).toHaveLength(1);
    setTransformersSttStatus(READY);
    await flushMicrotasks();
    // premise: a worker with no lost capture before it is not tapped again (C4), and the capture is live
    expect({ arms: _stt.arm.mock.calls.length, live: captures[0].live() }).toEqual({ arms: 1, live: true });
    setTransformersSttStatus({ state: 'idle' });
    await flushMicrotasks();
    expect({ arms: _stt.arm.mock.calls.length, live: captures[0].live() }).toEqual({ arms: 1, live: false });
    setTransformersSttStatus(LOADING);
    await flushMicrotasks();
    expect({ arms: _stt.arm.mock.calls.length, live: captures[0].live() }).toEqual({ arms: 2, live: true });
  });
});
```

### 4.2 `ui/src/__tests__/BargeInDetector.test.ts`

**T2-E1**
SEARCH:
```ts
    const second = attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn(), onEpisode });
    captured.unsub.mockImplementation(() => { throw new Error('unsubscribe failed'); });
    expect(() => second()).not.toThrow();
    expect(onEpisode).toHaveBeenCalledTimes(2);
    expect(warn).toHaveBeenCalledTimes(2);
  });
});
```
REPLACE:
```ts
    const second = attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn(), onEpisode });
    captured.unsub.mockImplementation(() => { throw new Error('unsubscribe failed'); });
    expect(() => second()).not.toThrow();
    expect(onEpisode).toHaveBeenCalledTimes(2);
    expect(warn).toHaveBeenCalledTimes(2);
  });

  // D7 to D9 (BF-1112, #2034 F257): each failure report meets a console whose warn throws.
  it('D7 an onEpisode that throws, reported to a console that throws, does not make the disarm throw', () => {
    _resetBargeInDetectorForTests();
    const warn = vi.spyOn(console, 'warn').mockImplementation((): void => { throw new Error('console refused'); });
    const onEpisode = vi.fn((): void => { throw new Error('observer'); });
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn(), onEpisode });
    let thrown: unknown = null;
    try { disarm(); } catch (err) { thrown = err; }
    expect(onEpisode.mock.results.map((result) => result.type)).toEqual(['throw']); // premise: the observer threw
    expect(warn.mock.results.map((result) => result.type)).toEqual(['throw']); // premise: its report reached the console, which threw
    expect(thrown).toBeNull();
  });

  it('D8 an onBargeIn that throws, reported to a console that throws, does not make the frame handler throw, and the episode records the fire', () => {
    _resetBargeInDetectorForTests();
    const warn = vi.spyOn(console, 'warn').mockImplementation((): void => { throw new Error('console refused'); });
    const onBargeIn = vi.fn((): void => { throw new Error('stop failed'); });
    const onEpisode = vi.fn();
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn, onEpisode });
    try {
      let thrown: unknown = null;
      try { fire(); } catch (err) { thrown = err; }
      expect(onBargeIn.mock.results.map((result) => result.type)).toEqual(['throw']); // premise: the detector fired and the callback threw
      expect(warn.mock.results.map((result) => result.type)).toEqual(['throw']); // premise: its report reached the console, which threw
      expect(thrown).toBeNull();
    } finally {
      disarm(); // released even when an assertion above fails
    }
    expect(onEpisode.mock.calls).toEqual([[expect.objectContaining({ fired: true })]]);
  });

  it('D9 an unsubscribe that throws, reported to a console that throws, does not make the disarm throw, and the disarm still reports the episode once', () => {
    _resetBargeInDetectorForTests();
    const warn = vi.spyOn(console, 'warn').mockImplementation((): void => { throw new Error('console refused'); });
    const onEpisode = vi.fn();
    const disarm = attachBargeInDetector({ ...OPTS, onBargeIn: vi.fn(), onEpisode });
    captured.unsub.mockImplementation(() => { throw new Error('unsubscribe failed'); });
    let thrown: unknown = null;
    try { disarm(); } catch (err) { thrown = err; }
    expect(captured.unsub.mock.results.map((result) => result.type)).toEqual(['throw']); // premise: the unsubscribe threw
    expect(warn.mock.results.map((result) => result.type)).toEqual(['throw']); // premise: its report reached the console, which threw
    expect({ thrown, episodes: onEpisode.mock.calls.length }).toEqual({ thrown: null, episodes: 1 });
    disarm();
    expect(captured.unsub).toHaveBeenCalledTimes(1); // the first disarm let go of the tap's handle
  });
});
```

## 5. Enumeration (for the reviewer)

- **`_sttCaptureLost`** (Absence 3): written at `:548`, `:552` and `:936` (the arm's end); read at `:417` (`live()`) and `:551`; named in comments at `:85` and `:571`. The `:571` comment (`_restartCapture`: the status its arm publishes clears the mark) stays true and is not changed.
- **`idle` producers** (Absence 1): `transformersStt.ts:895` (`terminateTransformersStt`, before it cancels every capture at `:896`) and `transformersSttStatus.ts:92` (the test seam). Callers: `:956` (`beforeunload`), `:245` and `:262` (`_resetTransformersStt`). In `ui/e2e`, `meeting-avatars.spec.ts:471` calls it in a `finally` cleanup.
- **Status consumers** (Absence 2): the controller (`:510`, `:547`, `:559`); `transformersStt.ts:456`, `:729`, `:823`; `CameraLiveIndicator.tsx:85` (reacts to `ready` only); `ProfileChatTab.tsx:659`. This change alters only the controller's own reaction.
- **`live()` consumer** (Absence 4): `ProfileChatTab.tsx:3384`. While a status with no worker has marked the capture lost, `live()` is false, so the press calls `restart()`.
- **The detector's production caller** (Absence 6): `conversationController.ts:274`. Its disarm is wrapped in a `try` at `:291`, and the PCM tap isolates a throw from `onFrame` (`voiceActivity.ts:229-234`).
- **Existing tests where a status with no worker meets a real controller** (Absence 7): T1's C3 and §4's new cases. In the other five files of Absence 7 that publish `idle` beside a real controller, and in `ProfileChatTab.pressStop`, each publication is in a hook, in a setup helper before the arm, or in a dispose after the controller reset or at the end of its case, so no assertion reads a listening controller after it.
- **Readers of the files as text** (Absence 8): no per-file `?raw` import. One glob reads every non-test source (`singleEntry.guard.ad1308.test.ts:9-12`); its predicates (`:17-18`) match `open*` names only.
- **Shipped contracts quoting the old text:** `prompts/bf-1029-s2-speech-model-preload.md:158` (ST-E1's old text), `prompts/bf-1029-s3-inference-error-class.md:476` and `:1151` (CC-E4's old line), `prompts/bf-1091-gate-ceiling-and-silent-voice-failures.md:159` (BD-E3's old line). They are archival and are not edited; the Build notes record the supersession.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in its file at stage `final`. In this table, `\|` stands for `|`.
- The baseline passes first, and the file is restored after every row.
- Each row runs only its killer's test file.
- Record the base tree and the sha256 of each mutated file: this is the campaign of record.

**Files:** `cc` = `conversationController.ts` (killers in T1); `bd` = `bargeInDetector.ts` (killers in T2).

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| R1 | cc | `  if (state === 'error' \|\| state === 'idle') {` | `  if (state === 'error') {` | C11 (also C12, C13) |
| R2 | cc | `  if (!_owns(owner) \|\| state === 'error' \|\| state === 'idle') return;` | `  if (!_owns(owner) \|\| state === 'error') return;` | C12 (its premise assertion) |
| R3 | cc | `  _sttCaptureLost = false; // at most one tap per lost capture` | (an empty line) | C6 |
| R4 | bd | `  try { console.warn('[voice] BF-1025: a barge-in episode observer failed; the detector is detached and that episode is not reported.', err); } catch { /* BF-1112: best effort; a console that throws must not stop the disarm */ }` | `  console.warn('[voice] BF-1025: a barge-in episode observer failed; the detector is detached and that episode is not reported.', err);` | D7 |
| R5 | bd | `  try { console.warn(_CALLBACK_FAILURE_WARNINGS[which], err); } catch { /* BF-1112: best effort; a console that throws must not stop the frame handler or the disarm */ }` | `  console.warn(_CALLBACK_FAILURE_WARNINGS[which], err);` | D8 (also D9) |

- Totals: 5 rows (3 `cc`, 2 `bd`).
- R2 mutates a line this change does not edit. Under this change an `idle` queues no retap, so C3 no longer reaches the line; C12 does.
- **No rows for the comment blocks** (CC-E1 to CC-E3, the docblocks of CC-E4 and BD-E1, BD-E2, ST-E1, ST-E2, MG-E1). Comments run no code; §10 item 5 says how each is verified.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB; never `ConsultedEvidence.test.tsx` or `IntentSurface.bf812.test.tsx`)

**Run M1 (2 files):** `src/audio/__tests__/conversationController.sttRecovery.bf1029s3.test.ts`, `src/__tests__/BargeInDetector.test.ts`.

**Run A (6 files):**
- `src/audio/__tests__/conversationController.sttRecovery.bf1029s3.test.ts`
- `src/__tests__/BargeInDetector.test.ts`
- `src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts`
- `src/audio/__tests__/conversationController.test.ts`
- `src/__tests__/conversationSttRecovery.bf1029s3.test.ts`
- `src/audio/__tests__/conversationController.bargeIn.bf1025s2b2.test.ts`

**Run B (3 files):**
- `src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx`
- `src/__tests__/IntentSurface.audioRender.test.tsx`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`

The comment-only files (`transformersStt.ts`, `speechMicGuard.ts`) change no code a test runs. The one glob reader of them is in Run B, and the rest of their tests run in M3's whole suite. No `tsc` while a gate runs.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's, then §3's | From the saved prompt, on the base: apply T1-E1 and T2-E1 (stage `tests`). Then apply CC-E1 to CC-E4, BD-E1 to BD-E3, ST-E1, ST-E2 and MG-E1 (stage `final`). Each SEARCH must match exactly once on the working-tree (CRLF) form, and each §6 `old` once in stage `final`. Type-check the emitted files in a scratch tree (`tsc_oracle.ps1`) before M1. | the base tree; the sha256 of each stage's emitted files |
| M1 | Builder | T1-E1, T2-E1 | Apply them on the base; run Run M1. §4's table must hold: 6 red at the named assertions, and every existing case green. Any departure is a hard stop. | each new case's result and first failing assertion; both files' sha256 against stage `tests` |
| M2 | Builder | CC-E1 to CC-E4, BD-E1 to BD-E3, ST-E1, ST-E2, MG-E1 | Runs A and B: all green | each run's counts and warning lines; the four production files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 (the runner's dry run first) | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - No `git stash`; stage by path.
  - A red case that fails at its premise, rather than at the assertion §4 names, is a harness finding for the Architect: stop and report it.
- **Reruns:** if a mutated file's sha256 changes after the campaign, rerun that file's rows. If T1 or T2 changes, rerun the rows they kill. If a review round changes a block, emit the oracle again before the Builder applies it.

## 8. What does not change

- `_retapAfterFailure` (`:558-566`), its warning, and the case where its arm fails (§9).
- `_restartCapture` and its comment (`:568-587`); the arm's end (`:936`); C1 to C10.
- The speech module's behaviour, its status store, and every status consumer outside the controller (§5).
- The detector's thresholds, its episode record, and the texts and once-per-page rule of its reports.
- `speechMicGuard`'s behaviour, and `transformersStt.ts:43`.
- **Visible text:** none.

## 9. Follow-ups

**Settled here:** #2034 F245 (with sequence (c), a teardown with no failure before it), F257, F244, F242.

**Considered, deferred (the orchestrator files each on #2034 after the merge, after a duplicate search):**
- **A failed retap leaves `live()` true** (pre-existing; it needs the retap's arm to throw). `_retapAfterFailure`'s `catch` (`:563-565`) leaves the old `_whisperUnsubArmed` and a cleared mark, so the press at `ProfileChatTab.tsx:3384` returns, and only the console says why. Proposal: in that `catch`, set `_whisperUnsubArmed = null` and stop watching the status, as `_restartCapture`'s `catch` does (`:578-584`), so that presses open a capture of their own.
- **A capture lost to a teardown shows no notice.** The status `idle` renders nothing (`ProfileChatTab.tsx:3632`, `:3690`). The conversation keeps listening and hears nothing until the Captain presses.

**Stated limit:** whether a page with an open microphone can be restored from the back/forward cache after `beforeunload` was not checked (§14).

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1112 (#2034 F245, F257, F244, F242), UI only. Contract: `prompts/bf-1112-speech-teardown-marks-capture-lost-and-voice-report-hygiene.md`, section 2.
>
> **Verify these properties:**
> 1. In `conversationController.ts`, a status of `error` or `idle` sets `_sttCaptureLost`. The next status with a worker clears it and queues one retap, which taps only while the status has a worker. Nothing else clears it except the arm's end (`:936`). Check this against the three sequences of §1 item 1 and against C1 to C13.
> 2. `live()` reads false while the capture is marked lost, from a status with no worker to the next status with a worker (C13), and the press path (`ProfileChatTab.tsx:3384`) is unchanged.
> 3. Both `console.warn` calls in `bargeInDetector.ts` are inside a `try`. The once-per-page flags are set before the report. The texts and arguments are unchanged (D3, D5, D6 still pass).
> 4. Each new case asserts its premise first and its title starts with its case id. Each negative assertion follows the flush or call it is about.
> 5. **Each reworded comment states only what the code does.** Check each against these lines:
>    - CC-E1 to CC-E4 against `:417`, `:545-566` (as changed) and `transformersStt.ts:892-897`;
>    - ST-E1 and ST-E2 against `transformersStt.ts:474-476`, `:493-504`, `:460-465`, `:558-560`, `:704`, `:860`;
>    - MG-E1 against `voiceActivity.ts:359`, `:551`, `:580-582`, `:612-613`, `:823`, `:842`;
>    - BD-E1 to BD-E3 against `bargeInDetector.ts:219-230`.
> 6. No production or test file outside §0's list changes; §11's tracking files change too.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; steps 1 to 7 in this order before the merge, step 8 after it)

**Before step 3:** `grep -c -F "### BF-1112 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's results, the run counts, the campaign of record, any departures, and the supersession of the three shipped contracts' quoted lines (§5).
2. **`PROGRESS.md`:** a new top entry dated with the host's local date. The heading's first 120 characters must not contain the word `open`. The heading: `**BF-1112 (<date>), #2034 F245, F257, F244, F242 -- a speech-model teardown marks the conversation arm's capture lost as a failure does, the barge-in detector's failure reports are best effort, and three comments state the code's rules.**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; the Captain rebuilds `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - "reach: F245's recovery needs a teardown that the page survives (restoration from the back/forward cache with an open microphone is unverified), and F257's guards need a console whose warn throws; validated in jsdom only, with no browser run";
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1112 -- a speech-model teardown marks the conversation arm's capture lost (`<date>`, #2034 F245)
   - **The rule.** A speech status with no worker (error or idle) marks the conversation arm's capture lost; the next status with a worker clears the mark and queues one retap, which taps only while the status still has a worker. The arm's end clears the mark. live() reads false while the mark is set, so a press restarts the capture.
   - **Why.** terminateTransformersStt publishes idle and cancels every capture; before this change an idle cleared or skipped the mark, so the arm stayed deaf while live() read true, and the press did nothing.
   - **Also.** The barge-in detector's two failure reports are best effort (a console that throws is ignored), as BF-1095's arbiter report is.
   - **Rejected.** Clearing the mark only at a tap (misses a teardown with no failure before it); a pageshow re-arm; a shared safe-warn helper.
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`:** no row. The change is UI plumbing, and no row was examined.
6. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
7. **One documents commit,** staged by path, before the merge (it is part of the pull request). Verify that `gen_ad_ledger.py --check` exits 0 and that `grep -c -F "### BF-1112 -- " DECISIONS.md` prints 1.
8. **#2034, after the merge (the orchestrator owns GitHub; #2034 stays open).**
   - Post: `F245 (with a teardown that has no failure before it), F257, F244 and F242 done by BF-1112 in pull request #<n> (merge commit <sha>, <date>). Contract: prompts/bf-1112-speech-teardown-marks-capture-lost-and-voice-report-hygiene.md.`
   - File §9's two deferrals as new items, numbered after #2034's highest item id, after a duplicate search.

## 12. PR text rules and the live check

**Title:** `HXI voice: a speech-model teardown no longer leaves the conversation arm deaf, the barge-in detector's failure reports are best effort, and three comments state the rules the code implements` (no `AD-` or `BF-`, and none of close, fix or resolve).

**Body:**
- UI only. The Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- Decided by the Architect: a status of `idle` marks the arm's capture lost as `error` does; the detector's reports are best effort (section 2).
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check: none (below).
- Follow-ups: section 9.
- `Refs #2034`, with no closing word. It closes no issue.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers.

**Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing. Run the same pattern over the title and the body.

**What a person can observe:** a change only after a teardown that the page survives, or with a console whose `warn` throws.
- F245 needs a teardown (`beforeunload`) that the page survives. No handler in `ui/src` cancels an unload (§15 Absence 5), and a back/forward-cache restore with an open microphone was not checked.
- F257 needs a console whose `warn` throws.
- F244 and F242 change comments only.

**The live check:** none for the Captain. **Without the Captain:** no browser run, a stated validation limit. The jsdom cases of §4 inject the statuses and the throwing console; a browser run of F245 would need a page that survives its `beforeunload` teardown, which was not reproduced, so whether a real browser differs from them is untested.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists the four production files, the two test files, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
3. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1112 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [web.dev, Back/forward cache](https://web.dev/bfcache): a `beforeunload` listener alone does not make a page ineligible. **Absorbed** as the reason the reach is "a browser matter", not "none". Eligibility with an open microphone was not checked (§9).
- Internal: BF-1029 S3 (the mark and the retap), BF-1025 S2a (`OpenMicCapture`, the restart), BF-1095 R2 (the guarded arbiter report), BF-1107 L8 (a throwing console in a case).
- `docs/research/reference-projects.md`: not examined (UI plumbing; date used 2026-12-22).
- Blind spots settled:
  - a teardown with no failure before it (C13);
  - `live()` while the capture is lost (C13);
  - a status with no worker between the queue and the retap (C12; R2's killer moved there from C3);
  - two worker statuses after a lost capture, before the retap runs: by reading, the first clears the mark (`:552`) and the second returns at `:551`, on the base too. Not tested: C2 flushes after one worker status, C6 flushes between its two, and C4 has no lost capture;
  - the detector's production caller and the PCM tap already isolate a throw, so the guard protects the detector's own disarm (D9's episode count).

## 15. Verified Against Codebase (2026-12-22 at `4066936b35809c9e74b246dabe9007cbfe4209bc`; read by path at `D:\ProbOS-worktrees\speech-hxi-f114`, whose HEAD could not be printed: `git -C` was denied)

```
git ls-tree 4066936b <files>
  e89397d4637ba4e16337941cc5d9d6b74ae0c6f7 ui/src/audio/conversationController.ts
  eabb9c978ebcea8e988c0a35f18a618ea78aff03 ui/src/audio/bargeInDetector.ts
  f43d9cb2f28b2f487c84d2a3ac4dde586fea41b0 ui/src/audio/transformersStt.ts
  c833128f4da8e9a732f6ef498314f9972894799b ui/src/audio/speechMicGuard.ts
  74e51f3593bb5791620740177f278f52ed761731 ui/src/audio/transformersSttStatus.ts
  56ac3febe87a248390d332e1a05b7d796db78c09 ui/src/audio/voiceActivity.ts
  f89b8617fc02cce5ed4a2424aec7e2d8e51ef998 ui/src/audio/__tests__/conversationController.sttRecovery.bf1029s3.test.ts
  6839dacd860e1973448af3c86b432d02371550a0 ui/src/__tests__/BargeInDetector.test.ts
git diff --stat 8cb5184f5 4066936b -- <the six files of §0>   conversationController.ts only (BF-1107 a3cb2a24d: lines 37-45 and 60)
git diff --stat cc8f277e0 refs/review/bf1110-c4 -- ui/src/audio ui/src/__tests__/BargeInDetector.test.ts   (no output)
git diff --stat cc8f277e0 refs/review/bf1111-c1 -- ui/src/audio ui/src/__tests__/BargeInDetector.test.ts   (no output)
git log 4066936b -- each file: controller a3cb2a24d (BF-1107 M2); bargeInDetector 43fb3534d (BF-1091 C2); transformersStt 98ab5da59 (BF-1029 S3 M2); speechMicGuard 092f87de1 (AD-1378 UH1)
conversationController.ts 82-86 OpenMicCapture.live; 199-201; 274 attach; 289-294 _detachBargeIn (291 try); 416-420 onCapture/live; 504-538 (507 arm, 509 comment, 510 subscribe); 540-566 _onSttStatus and _retapAfterFailure; 568-587 _restartCapture; 916-936 teardown (936 clear)
bargeInDetector.ts 83-115 reports and reset; 186-231 onFrame and disarm (193, 221, 222, 224, 226-229)
speechRecognitionArbiter.ts 196-200 the guarded report
transformersStt.ts 43; 244-263; 432-441; 456; 460-465; 467-509; 542-568; 570-581; 702-715; 815-841; 843-844, 860; 892-897; 954-958
transformersSttStatus.ts 25-44, 78-93 (whole file read)
voiceActivity.ts 227-234, 350-371, 542-555, 578-582, 606-613, 812-847
ProfileChatTab.tsx 659-682 (status), 3374-3387 (press), 3632, 3690
BargeInDetector.test.ts 1-44, 226-396 (whole new-case context read); sttRecovery test 1-174 (whole file read)
capture.bf1025s2a.test.ts 300-378 (C6, C7); pressStop 45-108, 519-551, 765-798 (P10); conversationSttRecovery 74-121 (X1)
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py   CEILING AD-1433, NEXT AD-1434 (unused: this is a BF)
git log --all --format=%s | grep -o -E "BF-11[0-9]{2}" | grep -v -E "BF-110[0-9]"   BF-1110, BF-1111 only
git log --all --name-only --format="" -- "prompts/bf-111*.md" "prompts/bf-112*.md"   bf-1110, bf-1111
git branch --list -a "*bf-111*" "*bf-112*"   fix/bf-1110-... only
gh issue list --state all --search "\"BF-1112\""   []
git show origin/main:docs/development/roadmap.md | grep -o -E "BF-11[0-9]{2}"   (no output)
```

### Absence Verified (2026-12-22, frozen tree `speech-hxi-f114`)

A row's `Grep` ran the Grep tool (ripgrep) on that tree. The glob `!**/__tests__/**` also excludes `ui/src/__tests__/`. In the table, `\|` stands for `|`.

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | `idle` has two producers in production | Grep `setTransformersSttStatus\|_resetTransformersSttStatus\|terminateTransformersStt\|_resetTransformersStt\b` in `ui/src`, glob `!**/__tests__/**`; Grep `\bIDLE\b` likewise; Read `transformersStt.ts:432-441` | Writer calls: `transformersStt.ts:433` (loading), `:441` (ready), `:566` (resolving), `:708` (error), `:895` (`IDLE`), `transformersSttStatus.ts:92` (`IDLE`); callers `:245`, `:262`, `:956`. `IDLE` elsewhere: `:63` (import), status `:44`, `:56`; `ContextRibbon.tsx:34` is an unrelated label | yes |
| 2 | Status consumers in production are those of §5 | Grep `getTransformersSttStatus\|onTransformersSttStatus\|transformersSttStatus'` in `ui/src`, glob `!**/__tests__/**` | controller `:64`, `:510`, `:547`, `:559`; `sttErrorClass.ts:17`, `transformersWorker.ts:32` (type imports); `transformersStt.ts:64`, `:70`, `:456`, `:729`, `:823`; `CameraLiveIndicator.tsx:20`, `:85`; `ProfileChatTab.tsx:58-59`, `:659` | yes |
| 3 | `_sttCaptureLost` has the readers and writers of §5 | Grep `_sttCaptureLost\|_retapAfterFailure\|_onSttStatus\|one tap per failure` in `ui/src` | `conversationController.ts:85`, `:200`, `:417`, `:510`, `:545`, `:548`, `:551`, `:552`, `:555`, `:558`, `:571`, `:936` | yes |
| 4 | `live()` has one production consumer | Grep `\.live\(\)\|onCapture` in `ui/src`, glob `!**/__tests__/**` | controller `:82`, `:154`, `:416`; `ProfileChatTab.tsx:2508`, `:2592` (handlers), `:3384` (the only `.live()` call) | yes |
| 5 | No production handler cancels an unload | Grep `beforeunload\|returnValue\|pagehide\|pageshow` in `ui/src`, glob `!**/__tests__/**`; Read `App.tsx:69-75` | `App.tsx:73-74`, `CompactApp.tsx:123-124`, `transformersStt.ts:890` (comment), `:955`, `useCameraStream.ts:6` (comment); no `returnValue` | yes |
| 6 | The detector has one production caller, and its throws are isolated there | Grep `attachBargeInDetector\|bargeInDetector'` in `ui/src`, glob `!**/__tests__/**`; Grep `\.onFrame\(` in `voiceActivity.ts` | `bargeInDetector.ts:130` (definition); `conversationController.ts:70`, `:274` (disarm in `try` at `:291`); `voiceActivity.ts:230` inside `try` at `:229-234` | yes |
| 7 | Outside T1's C3, no existing case publishes a status with no worker to a listening real controller and then asserts | Grep `armConversationMode` in `ui/src`, glob `**/__tests__/**` (38 files); Grep `_resetTransformersStt\(\|_resetTransformersSttStatus\(\|terminateTransformersStt\(\|'beforeunload'` likewise (23 files); Grep `setTransformersSttStatus\([^)]*idle\|setTransformersSttStatus\(\s*IDLE` in `ui/src`; Grep `vi\.mock\([^)]*conversationController` in `ui/src` (24 files, row 9); Grep `ProfileChatTab'\|conversationController'\|IntentSurface'` in the ten files named last; context reads. The glob also matches `ui/src/__tests__/`; the git pathspec `ui/src/**/__tests__/**` misses that folder and prints 24 and 13 | In both the 38 and the 23: 12 files. The controller is mocked in six of them: `ProfileChatTab.bf1022` (`:45`), `ProfileChatTab.bf1029` (`:46`), `ProfileChatTab.bf301` (`:48`), `voiceE2E.preload` (`:57`), `voiceE2E.smoke` (`:87`) and `ProfileChatTab.preload.bf1029s2` (`:64`; its hooks `:199`, `:208` reset the status beside the mock). Real in the other six: sttRecovery `:64`, `:71` (hooks) and `:100` (C3); conversationSttRecovery `:81`, `:90` (hooks); bargeIn `:89` (`_resetAll`, after the controller reset); capture `:126` (hook); conversationController.test `:140` (setup, before the arm), `:190` (dispose, after the controller reset); IntentSurface.audioRender `:51` (setup), `:120` (dispose, called at the end of each case). In the 23 but not the 38: 11. `ProfileChatTab.pressStop` renders ProfileChatTab with a real controller and publishes `idle` only in its hooks (`:522`, `:548`). The other ten (`CameraLiveIndicator.bf1011`, `voiceActivity.inflight`, `voiceActivity.loopStop.bf1032`, `useMeetingMic`, `sttErrorClass.bf1029s3`, `transformersStt.preload.bf1029s2`, `transformersStt`, `transformersStt.bf1011`, `transformersStt.bf1029`, `transformersStt.bf301`) import no ProfileChatTab, controller or IntentSurface. In tests, `idle` is set directly only at `transformersStt.bf1011:802` (no controller) and C3 | yes |
| 8 | No per-file text reader of the four production files | Grep `\?raw\|import\.meta\.glob` in `ui/src`; Grep `(conversationController\|bargeInDetector\|transformersStt\|speechMicGuard)\.ts` in `ui/src/**/__tests__/**`, `ui/e2e`, `ui/scripts`, `tests`, `scripts` | no `?raw` of the four; the one glob at `singleEntry.guard.ad1308.test.ts:9-12` (predicates `:17-18`); other hits are comments or e2e dynamic `import('/src/audio/transformersStt.ts')` (`meeting-avatars.spec.ts`, `bf1029-speech-model-status.spec.ts`), which run the module rather than read its text | yes |
| 9 | No mock of a changed module runs the changed code or reads its text | Grep `vi\.mock\([^)]*(bargeInDetector\|transformersSttStatus\|speechMicGuard)` in `ui/src`; Grep `vi\.mock\([^)]*conversationController` in `ui/src`; Grep `vi\.mock\([^)]*transformersStt'` in `ui/src`; Grep `vi\.mock\([^)]*(conversationController\|transformersStt)(\.ts)?['"]\s*\)` (a call without a factory), `(conversationController\|transformersStt)(\.ts)?['"].*import(Original\|Actual)` (a factory that takes the actual module as its parameter), `import(Original\|Actual)[^;]*(conversationController\|transformersStt)(\.ts)?['"]`, `vi\.(do)?mock\(\s*$` (a call whose module is on the next line) and `vi\.doMock\(\|vi\.unmock\(` in `ui/src`; Grep `(conversationController\|transformersStt\|ProfileChatTab\|IntentSurface\|beforeunload)(\.tsx?)?"\|(conversationController\|transformersStt\|ProfileChatTab\|IntentSurface)\.tsx?'` in `ui/src`, glob `**/__tests__/**` (the double-quoted and suffixed forms that the apostrophe searches of rows 7 and 9 cannot match) | The three: 0 files. `conversationController`: 24 files; `transformersStt'`: 36 files (T1 at `:14`). No call without a factory, no factory that takes the actual module, and no call split over two lines. `vi.doMock` mocks only `useStore` (`voice.speakResponse.modulation.test.ts:58`, `:82`) and `pcmCaptureWorklet.js?url` (`voiceActivity.startup.test.ts:211`); there is no `vi.unmock`, and no double-quoted or suffixed form. So none of the 60 runs the controller's changed guard; no mock reads a module's text (row 8). `vi.importActual` loads the real `transformersStt` at `conversationController.test.ts:139`, `useMeetingMic.test.tsx:57` and `IntentSurface.audioRender.test.tsx:50`; that module's change is comments only | yes |
| 10 | A failed session leaves no resident session, so an arm replaces it | Read `transformersStt.ts:702-715`, `:860` | `:704` `_session = null`; `:860` `if (!_session) _createSession(_knownModel)` | yes |
| 11 | `owner.current()` turns false only when the generation moves | Grep `_generation\s*(\+=\|=\|\+\+)\|\+\+_generation` in `voiceActivity.ts`; Grep `_releaseLoop\(\|_beginStartup\(` there | writes at `:359` (in `_beginStartup`), `:370` (the declaration), `:842` (in `_releaseLoop`); `_releaseLoop` is called at `:551`, `:580`, `:823`; `_beginStartup` at `:355`, `:582` | yes |

---

**Memory:** I wrote `.claude/agent-memory/claude-architect/feedback_widen_set_before_moving_clear.md` and added one line to that folder's `MEMORY.md` index. No repository file was edited.

Sources:
- [web.dev — Back/forward cache](https://web.dev/bfcache)

## Build notes

Written at M3 on 2026-12-22 from the tree at `ad10042f6` (the HXI batch branch `fix/bf-1110-avatar-telemetry-reads-and-sockets-send-crew-scope-token-20261222`, which holds this change with BF-1110 and BF-1111), the Builder's report and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (6 new cases in two existing test files: C11, C12 and C13 in T1, D7, D8 and D9 in T2, all 6 red on the base; 5 mutation rows); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-22 (wave 12 of the HXI queue), written against the batch-1 tree `4066936b3`. The build took four review rounds and one round-three brake: round 1 (the whole candidate) returned `NOT READY` with seven findings (six P3, one P4) and none against the rule the change adds; round 2 (the delta of the repair) returned `NOT READY` with two findings introduced by that repair; round 3 (the delta of round 2's repair) returned `NOT READY` with one P3 finding, the third time one sentence about what `live()` reads between a worker status and the queued retap was found wrong; the round-three brake (a fresh read-only Architect call, design check `Design: holds`) decided **continue** and replaced the claim by the predicate and the order of two statements; and round 4 returned `READY` with `Size findings: 0`.

### What was built

- `21dd9250c` BF-1112: the build prompt (a speech-model teardown marks the conversation arm's capture lost as a failure does, the barge-in detector's failure reports are best effort, and three comments state the rules the code implements)
- `94c6c1262` BF-1112: the contract after review round 1 (the Architect's 18 pairs on the findings R1 to R7)
- `acf079af6` BF-1112: the contract after review round 2 (the Architect's 3 pairs on the findings R1 and R2)
- `100be6f9a` BF-1112: the contract after review round 3 and the round-three brake (the Architect's 2 pairs on the finding R1) (the candidate of round 4, `READY`)
- `f6605ae83` BF-1112, M1: the tests (six red on the base: C11, C12, C13, D7, D8 and D9)
- `4e0a3da03` BF-1112, M2: a speech-model teardown marks the open mic's capture lost as a failure does, the barge-in detector's failure reports are best effort, and three comments state the rules (#2034 F245, F257, F244, F242)
- `ad10042f6` Merge BF-1112 into the HXI batch-2 branch (clean: no file changed on both sides; the six code and test files have the oracle's stage-final sha256 there, and the eight BF-1110 and BF-1111 files keep theirs)

The change's own files, `git diff --numstat 4066936b3 4e0a3da03` limited to `ui/`:

```
46	0	ui/src/__tests__/BargeInDetector.test.ts
43	0	ui/src/audio/__tests__/conversationController.sttRecovery.bf1029s3.test.ts
7	4	ui/src/audio/bargeInDetector.ts
17	11	ui/src/audio/conversationController.ts
1	1	ui/src/audio/speechMicGuard.ts
7	5	ui/src/audio/transformersStt.ts
```

The code changes are two: CC-E4's one condition in `conversationController.ts` (`_onSttStatus` marks the capture lost at `idle` as at `error`) and the `try`/`catch` around the `console.warn` of each of the detector's failure reports (BD-E1 and BD-E3). The other blocks are comments: CC-E1 to CC-E3 and CC-E4's docblock, BD-E2, ST-E1 and ST-E2 (`transformersStt.ts`), MG-E1 (`speechMicGuard.ts`). T1 gains C11, C12 and C13 and T2 gains D7, D8 and D9 (D8's assertions sit inside a `try` with the disarm in `finally`, after round 1).

| File | At the batch-1 tree (`4066936b3`) | At `4e0a3da03` (the oracle's stage final) |
|---|---|---|
| `conversationController.ts` | `46FF96DF2727BC0057B93F9725ED228BDA484DBE65B4F4F16D2153301B7F04BD` (43,628 bytes) | `BB4CF85576CD3FE3D9AE555696480129C32128D9AB1EE6CFB7C676092CF07046` (44,188 bytes) |
| `bargeInDetector.ts` | `268AA768C2ED6EFF2A0D5546AC781FA3151415125CE2D5A188858DD89FEB12D8` (10,121 bytes) | `1BE1AC8D55D1D2BE3B2AF3F37397E1E6CFEC61AF44B19866B41726C4CB238977` (10,673 bytes) |
| `transformersStt.ts` | `F62640CE1D7CA8448FF3AB30EC2FD4344006F16B2E338EF0A1F7D2D60CF4B4E0` (41,118 bytes) | `48724CC0C380031FA32EBAE7EE55B5168155046E1228EFDB05DDC5C9DCD5D176` (41,297 bytes) |
| `speechMicGuard.ts` | `F0A7297E1794A6511F517E1144E312F3D2493D7D32F4DC0CAF84F8B28FD58217` (5,719 bytes) | `A437637AF8C8D97324B00A679E578A263BB4E917065CE980556F852B2AB906B0` (5,734 bytes) |
| `conversationController.sttRecovery.bf1029s3.test.ts` (T1) | `4C2525F68BD96B34630C9F624734151ADB4B1D5570429074360DDC3EE5FF5451` (6,090 bytes) | `58D4E6D8951BDAA3BF5DFEFA0D2DF15001DDFD85D76595B6E0BB43713EF3879F` (8,405 bytes) |
| `BargeInDetector.test.ts` (T2) | `ABC278C93696AC2593D265B7834E19D88495779D60297643B83859DDEFA3FA0E` (15,358 bytes) | `424B4DF7E229FB7D013FBF8D8DC5B41E673A57380CCFDC45BB27E849681D9A7B1` (18,454 bytes) |

The six files equal the files the orchestrator's script emitted from the contract's blocks (`check_blocks_bf1110.py`: 12 blocks, 10 production and 2 test, each SEARCH once; working-tree line endings, CRLF). Across the contract's rounds the emitted controller changed three times (`52F25A3C...` at the draft, `B27764F7...` after round 1, `55FF7587...` after round 2, `BB4CF855...` after round 3: CC-E1's comment lines) and the two test files once (after round 1: C13's title and D8's `try`/`finally`; T1 `EFA1DAD6...` to `58D4E6D8...`, T2 `EDC94C58...` to `424B4DF7...`); the other three production files never changed.

### Red first (M1) and the focused set (M2)

The guarded runs (`vitest_guarded.ps1`, one worker, a 1,024 MB cap, `--reporter=verbose`; each row is the run's summary line, read by the orchestrator from the saved logs in `%TEMP%\hxi-capped`):

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run M1 (T1 and T2; the Builder, `m1-bf1112-red`) | the production files at the base, M1's tests | 2 | 6 failed, 27 passed (33) |
| The same two files (the orchestrator's saved run, `base-bf1112-c1`; the tests are unchanged since) | the batch-1 tree | 2 | 6 failed, 27 passed (33) |
| Run A on the base (the orchestrator, `bf1112-baseA`) | the batch-1 tree | 6 | 106 passed |
| Run B on the base (the orchestrator, `bf1112-baseB`) | the batch-1 tree | 3 | 78 passed |
| Run A (6 files; the Builder, `m2-bf1112-runA`) | `4e0a3da03` | 6 | 112 passed |
| Run B (3 files; the Builder, `m2-bf1112-runB`) | `4e0a3da03` | 3 | 78 passed |

The 6 red cases fail after their premises pass, at the assertions the contract's section 4 table names (locations from Run M1's `.err.txt`: T1 185, 197 and 211, T2 407, 421 and 438): C11 and C12 the arm has 1 call, expected 2; C13 `{ arms: 1, live: true }`, expected `{ arms: 1, live: false }`; D7 and D8 `thrown` is `Error: console refused`, expected `null`; D9 `{ thrown: Error('console refused'), episodes: 0 }`, expected `{ thrown: null, episodes: 1 }`. The other 27 cases of the two files are green on the base. Run M1's stderr is byte-identical (sha256 `06CEA38441FE...`, 5,170 bytes) to the saved base run's.

**Warnings** (the runs' stderr, taken with `--reporter=verbose`, which prints console output): Run A prints 1,575 bytes and Run B 8,856 bytes, with no `not wrapped in act` line in either; the base runs of the same files with the same reporter print the same sizes and the same lines but for 6 and 3 stack-frame lines (the work-tree path and the line numbers the added comment lines shift), so no line is new in kind.

### Campaign of record

The orchestrator's runner `run_rows_bf1112.py` (not in the repository; a row counts as killed only when EVERY case id its cell names fails), one guarded run (one worker) of the killer's test file per row, the file restored and hashed after each run, on the candidate's tree `4e0a3da03` (labels `b1112-`, runs between 23:10:42 and 23:11:31Z on 2026-12-22, each 2.4 to 3.5 s):

| Row | File mutated | Killer run | Failed cases |
|---|---|---|---|
| BASE (T1 and T2, unedited code) | none | both files | 0 of 33 |
| R1 (`idle` dropped from the marking condition) | `conversationController.ts` | T1 | 3 of 14: C11, C12, C13 |
| R2 (`idle` dropped from the retap's guard) | `conversationController.ts` | T1 | 1 of 14: C12 |
| R3 (`_sttCaptureLost = false;` deleted) | `conversationController.ts` | T1 | 3 of 14: C6, C11, C13 |
| R4 (the episode observer's `console.warn` unguarded) | `bargeInDetector.ts` | T2 | 1 of 19: D7 |
| R5 (the callback failures' `console.warn` unguarded) | `bargeInDetector.ts` | T2 | 2 of 19: D8, D9 |

0 restore failures in the 6 runs; every run ended as expected and every named killer is among the failed cases of its row (R3 also fails C11 and C13: the same deleted line changes the retap count that C11 reads and the `live()` that C13 reads).

### Type check, the whole UI suite and the browser

- `npx tsc -b` through `tsc_guarded.ps1`: on this change's branch before the merge (milestone `bf1112-m2-4e0a3da03`) **exit 0** in 19.5 s (peak 1,469 MB); the oracle's emitted files were type-checked over the batch-1 tree before each build (`tsc_oracle.ps1`: 19.1 s, 28.2 s and 24.1 s for the draft, round 1 and round 2, and 22.0 s for round 3, **exit 0** each). On the batch head `ad10042f6` (milestone `bf1112-batch-ad10042f6`, with BF-1110 and BF-1111): **exit 0** in 20.8 s (peak 1,391 MB).
- The whole UI suite through `run_suite_bf1089.ps1` (one worker, two shards, no gate running): the batch's whole suite (BF-1110, BF-1111 and this change) on `ad10042f6`: 573 files, 6,852 tests passed and 1 skipped (`agentVRM.test.tsx:165`, a `test.skip` this batch does not touch). Shard 1 (`bf1112-b3-cad10042f6-s1`, 23:13:14 to 23:23:18Z): 287 files and 3,553 tests in 600.37 s, peak tree 1,369 MB, runner exit 0; shard 2 (`-s2`, 23:23:19 to 23:32:46Z): 286 files and 3,299 tests, 1 skipped, in 563.32 s, peak 1,487 MB, runner exit 0. No gate was running and no pre-start note of the other lane was out; the live archive (`archive.db`, 61,440 bytes, modified 2026-12-19 09:41:45Z) was unchanged after each shard (`LIVE UNCHANGED: True`). The six new cases fall in shard 1 (3,547 tests on `52649d51d` before this change was merged, 3,553 now).
- **No browser run: a stated validation limit.** F245's recovery needs a teardown the page survives (no handler in `ui/src` cancels an unload, and a back/forward-cache restore with an open microphone was not checked), and F257's guards need a console whose `warn` throws; the jsdom cases inject both, so whether a real browser differs from them is untested (section 12).

### Supersession

Three shipped contracts quote the text this change replaces. They are archival and are not edited; this change supersedes the quoted lines: `prompts/bf-1029-s2-speech-model-preload.md:158` (ST-E1's old comment), `prompts/bf-1029-s3-inference-error-class.md:476` and `:1151` (CC-E4's old line `_sttCaptureLost = false; // one tap per failure`, and the mutation row that quotes it) and `prompts/bf-1091-gate-ceiling-and-silent-voice-failures.md:159` (BD-E3's old line).

### Review

Each round a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builder), by reading.

- **Round 1** (the whole candidate, 22.2 minutes): `NOT READY`, `Size findings: 0`, seven findings (six P3, one P4); the reviewer found the departure from the filed F245 owner text supported and the rule's edges sound. R1 (P3): case D8 skipped its detector's disarm when its assertion failed (no `finally`). R2 (P3): `live()` reads true between the status with a worker and the queued retap (the mark clears at the status, not at the tap), so "false until the next worker is tapped" overstated it. R3 (P3): the mock census (Absence row 9) omitted two of the four changed modules (the controller and the speech module; the commit message of `94c6c1262` says "three of the four", which the report does not support), and row 7 misclassified one file and miscounted. R4 (P3): "two worker statuses before the retap (C2, C6)" is not what those cases do. R5 (P3): "injected-only reach" was asserted over an unverified page lifecycle (a `beforeunload` the page survives). R6 (P3): section 11's order put the post-merge #2034 post before the pre-merge ledger and documents commit. R7 (P4): section 10's "no file outside section 0" contradicted section 11. The Architect repaired it with 18 pairs (6.3 minutes): three blocks changed (CC-E1's comment, C13's title, D8's `try`/`finally`).
- **Round 2** (the delta, 15.9 minutes): `NOT READY`, `Size findings: 0`, two findings, both introduced by round 1's repair: R1 (P3) the replacement comment and section 2 promised that `live()` reads true from the status with a worker until the queued retap runs, which is not so when a status with no worker arrives first (case C12's order); R2 (P4) Absence row 9's recorded factory check had a stray apostrophe in its `transformersStt` alternative and could not match the ordinary factory-less form. The Architect repaired it with 3 pairs (2.1 minutes); the orchestrator re-ran the row's eight searches: they match his results.
- **Round 3** (the delta, 11.3 minutes): `NOT READY`, `Size findings: 0`, one P3 finding: on the restart path (`ProfileChatTab.tsx:3384`, then `_restartCapture`) the worker status is published inside the speech arm while the controller's handle is null, so `live()` reads false at the status, and the arm taps the new worker before it returns, so the worker can already be tapped before the queued retap runs; "reads true from that status" and "the new worker not yet tapped" were not general. **The round-three brake** (a fresh read-only Architect call, 1.1 minutes): `Design: holds` (what `live()` reads in that interval depends on who published the status; the design never relies on it); decision **continue**, round 4 on the delta (rescope is never for a regression of a repair, and this was the same sentence for the third time); the repair is a deletion: 2 pairs, so section 2 item 2 and CC-E1's comment now state only the order of the two statements in `_onSttStatus` and the three operands of `live()`; recorded on #2034.
- **Round 4** (the two-pair delta, 4.8 minutes): `READY`, `Size findings: 0`; round 3's finding resolved at every place the claim appeared. Totals: review 54.2 minutes over four rounds, Architect 26.9 (17.4 for the draft, 6.3, 2.1 and 1.1).

### Departures

None in the code: the four production files and the two test files at `4e0a3da03` equal the oracle's stage final (sha256 compared), the Builder (a fresh `claude-sonnet-5.5` agent, about 5 minutes, no refused run and no wait) applied every block once without a departure, and it reported no finding against the contract or the tree. The contract's text changed after the draft: 18 pairs after round 1, 3 after round 2 and 2 after round 3 (687 lines at the draft, 691 from round 1's repair on).

### Findings recorded

- **To be filed on #2034 after the merge, after a duplicate search** (section 9): a failed retap leaves `live()` true (pre-existing; it needs the retap's arm to throw: `_retapAfterFailure`'s `catch` leaves the old handle and a cleared mark, so the press returns and only the console says why; proposal: set the handle to null and stop watching the status, as `_restartCapture`'s `catch` does); a capture lost to a teardown shows no notice (the status `idle` renders nothing, so the conversation keeps listening and hears nothing until the Captain presses).
- **Stated limit** (sections 9 and 14): whether a page with an open microphone can be restored from the back/forward cache after `beforeunload` was not checked, and no browser run is made: the recovery needs a teardown the page survives, so the change is exercised by the test cases only.
