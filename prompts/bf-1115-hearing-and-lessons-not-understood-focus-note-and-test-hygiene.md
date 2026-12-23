# BF-1115 -- the hearing guard and the Lessons tab name an answer they did not understand and the tab reads the lesson again, the delete dialog leaves a note that says why it closed and takes the focus only when no element holds it, and two test files wait with patience and release what they hold (#1990 UH-F9, UH-F13, UH-F18, UH-F23, UH-F24)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-22
**Status:** Ready to build after the HXI batch 2 (BF-1110, BF-1111, BF-1112) merges, in its own branch. Blocks are written against `bfcf902d807504dc5bec9855ca7bc2381ce81996`. If a blob differs at the build base, re-anchor mechanically, and ask the Architect if a design point moves.
**Dependencies:** none.
**Estimated tests:** §4. 10 new test instances (9 red, 1 green guard), 3 changed (red), and one it.each row moved into a new case, in 5 existing files.
**Save as:** `prompts/bf-1115-hearing-and-lessons-not-understood-focus-note-and-test-hygiene.md`

## 0. Scope

**In scope (UI only):** #1990 UH-F9, UH-F13, UH-F18, UH-F23, UH-F24. The HXI queue is #2034.

Files:
- production:
  - `ui/src/components/profile/lessons/LessonRecordings.tsx`
  - `ui/src/audio/speechMicGuard.ts`
  - `ui/src/components/profile/lessons/LessonLive.tsx`
- tests:
  - `ui/src/__tests__/transformersStt.bf301.test.tsx`
  - `ui/src/store/__tests__/useHearingStore.test.ts`
  - `ui/src/components/profile/__tests__/LessonRecordings.test.tsx`
  - `ui/src/audio/__tests__/speechMicGuard.test.ts`
  - `ui/src/components/profile/__tests__/ProfileLessonsTab.test.tsx`

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `HearingStatus.tsx`, `hearingLink.ts`, `useHearingStore.ts`, `useLessonsStore.ts`, `lessonsApi.ts`, `LessonStart.tsx`, `LessonProgress.tsx`;
- every test file not named in §4;
- shipped contracts under `prompts/` (they are archival);
- the other rows of #1990 and the items of #2034.

## 1. Problem (anchors in `bfcf902d8`)

1. **UH-F9.** In `transformersStt.bf301.test.tsx` there are 14 `vi.waitFor` calls (:604, :663, :673, :709, :736, :763, :769, :772, :775, :792, :811, :826, :843, :872).
   - All use the default patience of 1 s.
   - Each waits on a delivery over a real `MessageChannel`, which follows the host's scheduling.
   - The file's per-test timeout is vitest's default of 5 s: `ui/vitest.config.ts` sets none.
2. **UH-F13.** While the delete dialog is open, `chosen` can become empty in three ways (`LessonRecordings.tsx:237-240`): a new `groups` prop, a recording added to `player.removedNow`, or `selected` changing.
   - The closing effect then sets `confirming` false (`:257`).
   - The focus effect (`:250`) then finds the Delete button disabled or absent, and `resultsRef.current` null, because `outcomes` was cleared when the dialog opened (`:348`).
   - Nothing takes the focus. When a new `groups` or a `removedNow` change closes the dialog, the focus is left on `<body>` if the focused element unmounts: Cancel (where opening the dialog put the focus, `:246`) or the dialog's Delete, or the checkbox or Play button of a row that stops being kept (`:170-177`, `:183-191`). A control that survives keeps the focus. After a deselection (the row checkboxes stay usable while the dialog is open, `:164-175`), the focus is on that checkbox and stays there.
   - The lists of earlier crews render with `heading={null}` (`LessonProgress.tsx:154`).
3. **UH-F18.** When the guard's status is `error`, `speechMicVerdict` returns `unchecked` (`speechMicGuard.ts:33`). Its text says "because the vessel did not answer" (`:61`). The guard's status is `error` when the store's status is `error` (`:88-90`), and that happens for:
   - a network failure;
   - an HTTP error, where the vessel did answer;
   - a 200 whose body was not understood.
   The hearing block says "The vessel's answer was not understood." when `notUnderstood` is set, and "Could not read the hearing state from the vessel." otherwise (`HearingStatus.tsx:174-177`).
4. **UH-F23.** After a lesson action, the tab reads the status again only for the refusals `lesson_not_found` and `not_allowed_now` (`LessonLive.tsx:103-105`).
   - A 2xx answer the tab did not accept also leaves the shown lesson unconfirmed (`lessonsApi.ts:362-364`; since BF-1098 that includes a snapshot of another lesson, `:373-374`).
5. **UH-F24.** `useHearingStore.test.ts` holds answers through its assertions, with no `finally`:
   - 32 `deferred<RouteSpec>()` and two never-settling promises (`:220`, `:231`).
   - `resetHearingStoreForTests` bumps the epoch and aborts nothing (`useHearingStore.ts:367-373`).
   - A held read ends only at the store's 10 s timer (`:120`). The one at `:220` runs under fake timers and ends only when the case advances them.

## 2. Solution (where another section restates a rule, this section governs)

1. **UH-F9.** Each `vi.waitFor` in the file passes `WORKER_PATIENCE_MS` (10 000 ms). The describe `issue1367 actual worker module over MessageChannel` takes `{ timeout: 60_000 }`. A case there makes at most five waits (§5).
2. **UH-F13.** When `confirming` is true and `chosen` is empty, the closing effect closes the dialog and sets `nothingLeft`.
   - While `nothingLeft` is true, the list shows the note `Delete confirmation closed: no kept recording was selected.` (`role="status"`, `tabIndex={-1}`, `data-testid="delete-nothing-left"`). The text is true for each way `chosen` empties (§5): a reload, `removedNow`, a deselection.
   - When the dialog closes, the focus goes to the first of these that exists: the enabled Delete button, the results, the note. The note takes it only when no element holds the focus, that is, when the active element is `<body>` or null. A surviving control that holds the focus keeps it, as on the base: a checkbox that cleared the last choice, or any other control reached by Tab while the dialog was open (the dialog does not trap the focus). A focused row control that a reload removes leaves the focus on `<body>`, and the note takes it.
   - Opening the dialog clears `nothingLeft`.
3. **UH-F18.** The guard's status takes a fourth value, `not_understood`.
   - `hearingForGuard` returns it when the store's status is `error` and `notUnderstood` is true.
   - `speechMicVerdict` returns `{ kind: 'not_understood', label }` for that status, before the device rules.
   - The two texts:
     - `unchecked`: `${prefix}, and the hearing input was not checked: the hearing state could not be read from the vessel. Reload to retry.`
     - `not_understood`: `${prefix}, and the hearing input was not checked: the vessel's answer was not understood. Reload to retry.`
   - The states the guard refuses are unchanged: it still refuses whenever no read has given a state.
4. **UH-F23.** `act` reads the status again (`useLessonsStore.getState().load()`) after either of:
   - an answer with `kind === 'error' && status !== null`;
   - a refusal `lesson_not_found` or `not_allowed_now`.
5. **UH-F24.** `deferred()` registers its `reject` in `heldAnswers` and attaches a no-op `.catch`. `releaseHeldAnswers()` rejects every registered answer and empties the list.
   - The file's `afterEach` runs `uninstallRoutes(routes)` in a `try`, and in the `finally` resets the store, then calls `releaseHeldAnswers()`.
   - Lines `:220` and `:231` take `deferred<RouteSpec>().promise`.
   - F24-S1 resolves its own held answer in a `finally` and awaits its read. Its red-first failure on the base (`releaseHeldAnswers` undefined) therefore leaves no read held. After a release, that resolve changes nothing.
6. **Visible text.** One new note (UH-F13), one new refusal text, and the reworded `unchecked` text (UH-F18). **Log lines:** none.

**Rejected:**
- A focusable heading for UH-F13: the `heading={null}` lists have none, and a heading does not say why the dialog closed.
- A field on `unchecked` for UH-F18: it changes the shape that every existing `unchecked` comparison pins. Grep `kind: 'unchecked'` in `speechMicGuard.test.ts` prints 7 lines: five whole-refusal comparisons (`:134`, `:158` in a three-row it.each, `:174`, `:215`, `:327`; seven instances) and two text-row fixtures (`:367`, `:382`).
- Clearing the note on a new selection (UH-F13): the results note has the same lifecycle (cleared when the dialog opens, `LessonRecordings.tsx:348`), and the past-tense text stays true.
- Deriving the guard text from the store at render time: a later good read would change the text of a refusal recorded earlier.
- Re-reading after a network failure (UH-F23): no answer arrived.
- The store reset aborting its read (UH-F24): production code for a test seam, and it misses held POST answers.

*Decided by the Architect within the delegated envelope:* UI wording, a focus target, a re-read and test hygiene. No control is weakened.

## 3. The change

### 3.1 `ui/src/components/profile/lessons/LessonRecordings.tsx`

**LR-E1**
SEARCH:
```tsx
  const [failure, setFailure] = useState<string | null>(null);
  const deleteButtonRef = useRef<HTMLButtonElement | null>(null);
  const cancelRef = useRef<HTMLButtonElement | null>(null);
  const resultsRef = useRef<HTMLDivElement | null>(null);
  const wasConfirming = useRef(false);
```
REPLACE:
```tsx
  const [failure, setFailure] = useState<string | null>(null);
  const [nothingLeft, setNothingLeft] = useState(false);
  const deleteButtonRef = useRef<HTMLButtonElement | null>(null);
  const cancelRef = useRef<HTMLButtonElement | null>(null);
  const resultsRef = useRef<HTMLDivElement | null>(null);
  const nothingLeftRef = useRef<HTMLDivElement | null>(null);
  const wasConfirming = useRef(false);
```

**LR-E2**
SEARCH:
```tsx
  useEffect(() => {
    if (confirming) cancelRef.current?.focus();
    else if (wasConfirming.current) {
      const button = deleteButtonRef.current;
      // After a deletion the selection is empty and the button disabled: the results take the focus.
      (button !== null && !button.disabled ? button : resultsRef.current)?.focus();
    }
    wasConfirming.current = confirming;
  }, [confirming]);

  // The dialog names what is chosen now: when a reload leaves nothing to delete there is nothing to confirm.
  useEffect(() => {
    if (confirming && chosen.length === 0) setConfirming(false);
  }, [confirming, chosen.length]);
```
REPLACE:
```tsx
  useEffect(() => {
    if (confirming) cancelRef.current?.focus();
    else if (wasConfirming.current) {
      const button = deleteButtonRef.current;
      // After a deletion the selection is empty and the button disabled: the results take the focus. When the
      // dialog closed because no kept recording was selected, the note that says so takes it, but only if no element
      // holds the focus (the active element is <body> or null): a surviving control keeps it (UH-F13).
      const focusLost = document.activeElement === null || document.activeElement === document.body;
      (button !== null && !button.disabled ? button : resultsRef.current ?? (focusLost ? nothingLeftRef.current : null))?.focus();
    }
    wasConfirming.current = confirming;
  }, [confirming]);

  // The dialog names what is chosen now: when nothing chosen is left there is nothing to confirm, and the list says so.
  useEffect(() => {
    if (confirming && chosen.length === 0) {
      setConfirming(false);
      setNothingLeft(true);
    }
  }, [confirming, chosen.length]);
```

**LR-E3**
SEARCH:
```tsx
            disabled={!deletable}
            aria-describedby={tooMany ? capId : undefined}
            onClick={() => { setFailure(null); setOutcomes(null); setConfirming(true); }}
          >
```
REPLACE:
```tsx
            disabled={!deletable}
            aria-describedby={tooMany ? capId : undefined}
            onClick={() => { setFailure(null); setOutcomes(null); setNothingLeft(false); setConfirming(true); }}
          >
```

**LR-E4**
SEARCH:
```tsx
      {failure !== null && <div role="alert" style={alertStyle}>{failure}</div>}
      {outcomes !== null && (
        <div ref={resultsRef} role="status" tabIndex={-1} data-testid="delete-results" style={noteStyle}>
```
REPLACE:
```tsx
      {failure !== null && <div role="alert" style={alertStyle}>{failure}</div>}
      {nothingLeft && (
        <div ref={nothingLeftRef} role="status" tabIndex={-1} data-testid="delete-nothing-left" style={noteStyle}>
          Delete confirmation closed: no kept recording was selected.
        </div>
      )}
      {outcomes !== null && (
        <div ref={resultsRef} role="status" tabIndex={-1} data-testid="delete-results" style={noteStyle}>
```

### 3.2 `ui/src/audio/speechMicGuard.ts`

**MG-E1**
SEARCH:
```ts
export type SpeechRefusal =
  | { kind: 'hearing_input'; label: string }
  | { kind: 'multichannel'; label: string; channelCount: number }
  | { kind: 'unchecked'; label: string };

/** How long the guard waits for the first hearing read before it counts as an error. */
export const GUARD_LOAD_TIMEOUT_MS = 3000;

/** What the guard needs from the hearing store: `unavailable` means hearing is not enabled. */
export interface HearingForGuard {
  status: 'ready' | 'unavailable' | 'error';
  inputDevice: string | null;
}
```
REPLACE:
```ts
export type SpeechRefusal =
  | { kind: 'hearing_input'; label: string }
  | { kind: 'multichannel'; label: string; channelCount: number }
  | { kind: 'unchecked'; label: string }
  | { kind: 'not_understood'; label: string };

/** How long the guard waits for the first hearing read before it counts as an error. */
export const GUARD_LOAD_TIMEOUT_MS = 3000;

/** What the guard needs from the hearing store: `unavailable` means hearing is not enabled; `error`, that no read has
 *  given a state; `not_understood`, that no read has given a state and the latest answered 200 with a body the HXI did
 *  not understand (UH-F18). */
export interface HearingForGuard {
  status: 'ready' | 'unavailable' | 'error' | 'not_understood';
  inputDevice: string | null;
}
```

**MG-E2**
SEARCH:
```ts
  if (hearing.status === 'unavailable') return null;
  if (hearing.status === 'error') return { kind: 'unchecked', label: track.label };
  if (hearing.inputDevice !== null && track.label === hearing.inputDevice) {
```
REPLACE:
```ts
  if (hearing.status === 'unavailable') return null;
  if (hearing.status === 'not_understood') return { kind: 'not_understood', label: track.label };
  if (hearing.status === 'error') return { kind: 'unchecked', label: track.label };
  if (hearing.inputDevice !== null && track.label === hearing.inputDevice) {
```

**MG-E3**
SEARCH:
```ts
    case 'unchecked':
      return `${prefix}, and the hearing input could not be checked because the vessel did not answer. Reload to retry.`;
  }
```
REPLACE:
```ts
    case 'unchecked':
      return `${prefix}, and the hearing input was not checked: the hearing state could not be read from the vessel. Reload to retry.`;
    case 'not_understood':
      return `${prefix}, and the hearing input was not checked: the vessel's answer was not understood. Reload to retry.`;
  }
```

**MG-E4**
SEARCH:
```ts
  const { status, input } = useHearingStore.getState();
  if (status === 'unknown') return { status: 'error', inputDevice: null };
  return { status, inputDevice: hearingInputDevice(input) };
}
```
REPLACE:
```ts
  const { status, input, notUnderstood } = useHearingStore.getState();
  if (status === 'unknown') return { status: 'error', inputDevice: null };
  // UH-F18: the cause the hearing block names for this state (HearingStatus's `problem`).
  if (status === 'error' && notUnderstood) return { status: 'not_understood', inputDevice: null };
  return { status, inputDevice: hearingInputDevice(input) };
}
```

### 3.3 `ui/src/components/profile/lessons/LessonLive.tsx`

**LL-E1**
SEARCH:
```tsx
    setMessage(actionFailureText(result));
    if (result.kind === 'refused' && (result.code === 'lesson_not_found' || result.code === 'not_allowed_now')) {
      void useLessonsStore.getState().load();
    }
  };
```
REPLACE:
```tsx
    setMessage(actionFailureText(result));
    // The status is read again after an answer that was not understood (UH-F23) and after a refusal that says the
    // lesson moved on.
    const notUnderstood = result.kind === 'error' && result.status !== null;
    const movedOn = result.kind === 'refused' && (result.code === 'lesson_not_found' || result.code === 'not_allowed_now');
    if (notUnderstood || movedOn) void useLessonsStore.getState().load();
  };
```

## 4. Tests

**Test files (keys).** A block whose id begins with one of these keys is a test block:

| Test file |
|---|
| T1 `ui/src/__tests__/transformersStt.bf301.test.tsx` |
| T2 `ui/src/store/__tests__/useHearingStore.test.ts` |
| T3 `ui/src/components/profile/__tests__/LessonRecordings.test.tsx` |
| T4 `ui/src/audio/__tests__/speechMicGuard.test.ts` |
| T5 `ui/src/components/profile/__tests__/ProfileLessonsTab.test.tsx` |

**Stages.** Stage `tests` is the blocks annotated `(M1)`, and stage `final` is every block. The `tests` list below must name exactly the `(M1)` blocks: the block checker parses it, asserts that it equals the annotated set, and stops on a difference.
- stage `tests` = T2-E1, T3-E1, T4-E1 to T4-E5, T5-E1;
- stage `final` = every block (adding T1-E1 to T1-E14, T2-E2 to T2-E5, LR, MG, LL).

**Harness notes.**
- **T2** stubs `fetch` with the route helper. An aborted signal rejects a held call (`ad1378Routes.ts:145-153`), and a rejected handler makes the call reject (`:136-137`). `fetchHearingState` and `postMute` turn a rejected call into `{ kind: 'error', status: null }` (`hearingApi.ts:161-162`, `:178-179`).
- **T5:** `act` calls `load()` in the same continuation that sets the message (LL-E1), and `load()` reaches `fetch` before its first `await`:
  - `useLessonsStore.ts:143-160` → `:134-137` → `:73-80`;
  - `lessonsApi.ts:338-340`;
  - `crewScopeFetch.ts:20-24`.
  So a re-read is recorded before the alert renders, and F23-L2's negative assertion follows the alert.
- **State after a failed assertion:**
  - T1's harness cleans up in each case's `finally` (unchanged).
  - T2: F24-S1 ends its own held read in its `finally`, at both stages. At stage `final` the `afterEach` also releases every held answer (T2-E3); at stage `tests` it only resets, as on the base.
  - No other new case holds an answer.
  - F23-L2's `fetch` stub is removed by the `afterEach`'s `uninstallRoutes`, which calls `vi.unstubAllGlobals()` (`ad1378Routes.ts:169`).

| Case | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|
| F24-S1 | red | premises: one STATE call; after the reset and `settle()`, not settled. `releaseHeldAnswers()` throws `ReferenceError: releaseHeldAnswers is not defined`; the case's `finally` then resolves the held answer and awaits the read, and the case reports that `ReferenceError` |
| F13-R1 | red | premises: Cancel has the focus; after the reload the dialog is gone. `document.activeElement` is `<body>`; expected not `<body>` |
| F13-R2 | red | premises: Cancel has the focus; after the click that clears the only checked box, the dialog is gone, the box is unchecked and has the focus. `getByTestId('delete-nothing-left')` throws: no such element |
| F1-G1 (changed) | red | premise: the store is `{ status: 'error', notUnderstood: true, input: null }`. The refusal is `{ kind: 'unchecked', label: DEVICE }`; expected `not_understood` |
| F18-G1 | red | premise: the store has `notUnderstood: true`. The refusal is `{ kind: 'unchecked', label: 'Microphone (Brio)' }`; expected `not_understood` |
| F18-V1 | red | the verdict is `{ kind: 'hearing_input', label: DEVICE }`; expected `not_understood` |
| refusal_texts_exact (unchecked), (unchecked, an unnamed device) (changed) | red | the old "because the vessel did not answer" text |
| refusal_texts_exact (not_understood), (not_understood, an unnamed device) | red | `undefined` (the base switch has no case) |
| F23-L1 (two rows) | red | premises: `awaiting_model`, one STATUS read, the alert text. STATUS read count stays 1; expected 2 |
| F23-L2 | green | a guard: R8's killer |

Totals:
- 10 new test instances: F24-S1, F13-R1, F13-R2, F18-G1, F18-V1, two text rows, two F23-L1 rows, F23-L2.
- 3 changed: F1-G1 and two text rows.
- 12 red, 1 green.
- `unchecked_when_get_fails`'s "a body that is not understood" row moves into F18-G1.

**Green guards (existing, unchanged):**
- T3: `focus_moves_to_cancel_and_back`, `escape_cancels`, `after_a_deletion_the_focus_goes_to_the_results`, and the four cases of `the dialog posts what it names`.
- T4: `unchecked_when_get_fails` (2 rows), `unchecked_on_3s_timeout`, `a_load_that_rejects_does_not_wait_for_the_bound`, `applies_the_rules_in_order`.
- T5: `action_refusal_text` (4 rows), F20-L1, `a_lesson_that_is_no_longer_open_makes_the_tab_read_the_vessel_again`.
- T2: every existing case.

### 4.1 `ui/src/__tests__/transformersStt.bf301.test.tsx` (patience only; M2)

**T1-E1**
SEARCH:
```ts
function finish(worker: FakeWorker, request: TransformersTranscribeRequest, text: string): void {
  worker.reply(request, 1, { type: 'transcript', text, isPartial: false });
  worker.reply(request, 2, { type: 'complete', outcome: 'success' });
}

beforeEach(async () => {
```
REPLACE:
```ts
function finish(worker: FakeWorker, request: TransformersTranscribeRequest, text: string): void {
  worker.reply(request, 1, { type: 'transcript', text, isPartial: false });
  worker.reply(request, 2, { type: 'complete', outcome: 'success' });
}

/** UH-F9 (#1990): how long a wait on the actual worker over a MessageChannel may take. A wait returns as soon as its
 *  check passes; the delivery follows the host's scheduling. */
const WORKER_PATIENCE_MS = 10_000;

beforeEach(async () => {
```

**T1-E2**
SEARCH:
```ts
        // BF-1011: a failed init now retires the worker with terminate() only, which the fake cannot deliver to the actual worker module; close it directly.
        channel.port1.postMessage({ type: 'shutdown' });
        await vi.waitFor(() => expect(closed).toHaveBeenCalled());
```
REPLACE:
```ts
        // BF-1011: a failed init now retires the worker with terminate() only, which the fake cannot deliver to the actual worker module; close it directly.
        channel.port1.postMessage({ type: 'shutdown' });
        await vi.waitFor(() => expect(closed).toHaveBeenCalled(), WORKER_PATIENCE_MS);
```

**T1-E3**
SEARCH:
```ts
describe('issue1367 actual worker module over MessageChannel', () => {
  it('awaits initialization and preserves transferred identity, source PCM, sibling buffers and final-only delivery', async () => {
```
REPLACE:
```ts
// UH-F9 (#1990): a case here waits at most five times (its cleanup included), so its timeout is above five patiences.
describe('issue1367 actual worker module over MessageChannel', { timeout: 60_000 }, () => {
  it('awaits initialization and preserves transferred identity, source PCM, sibling buffers and final-only delivery', async () => {
```

**T1-E4**
SEARCH:
```ts
      legacyTap.onSpeechEnd(1);
      await vi.waitFor(() => {
        expect(hoisted.pipeline).toHaveBeenCalledTimes(1);
        expect(harness.handled.mock.calls.filter(([type]) => type === 'transcribe')).toHaveLength(2);
      });
```
REPLACE:
```ts
      legacyTap.onSpeechEnd(1);
      await vi.waitFor(() => {
        expect(hoisted.pipeline).toHaveBeenCalledTimes(1);
        expect(harness.handled.mock.calls.filter(([type]) => type === 'transcribe')).toHaveLength(2);
      }, WORKER_PATIENCE_MS);
```

**T1-E5**
SEARCH:
```ts
      resolveInit(asr);
      await vi.waitFor(() => expect(harness.replies.filter(reply => reply.type === 'complete')).toHaveLength(2));
```
REPLACE:
```ts
      resolveInit(asr);
      await vi.waitFor(() => expect(harness.replies.filter(reply => reply.type === 'complete')).toHaveLength(2), WORKER_PATIENCE_MS);
```

**T1-E6**
SEARCH:
```ts
      tap.onSpeechEnd(1);
      await vi.waitFor(() => expect(harness.replies.filter(reply => reply.type === 'complete')).toHaveLength(1));
      expect(hoisted.pipeline).toHaveBeenCalledTimes(1);
```
REPLACE:
```ts
      tap.onSpeechEnd(1);
      await vi.waitFor(() => expect(harness.replies.filter(reply => reply.type === 'complete')).toHaveLength(1), WORKER_PATIENCE_MS);
      expect(hoisted.pipeline).toHaveBeenCalledTimes(1);
```

**T1-E7**
SEARCH:
```ts
      await vi.waitFor(() => expect(harness.replies.filter(reply => reply.type === 'complete')).toHaveLength(1));
      expect(asr).toHaveBeenCalledTimes(1);
      // The marker never reaches a consumer: the worker settles the job with its empty final transcript.
```
REPLACE:
```ts
      await vi.waitFor(() => expect(harness.replies.filter(reply => reply.type === 'complete')).toHaveLength(1), WORKER_PATIENCE_MS);
      expect(asr).toHaveBeenCalledTimes(1);
      // The marker never reaches a consumer: the worker settles the job with its empty final transcript.
```

**T1-E8**
SEARCH:
```ts
      tap.onSpeechEnd(1);
      await vi.waitFor(() => expect(asr).toHaveBeenCalledTimes(1));
      const job = harness.requests.find(request => request.type === 'transcribe')!;
```
REPLACE:
```ts
      tap.onSpeechEnd(1);
      await vi.waitFor(() => expect(asr).toHaveBeenCalledTimes(1), WORKER_PATIENCE_MS);
      const job = harness.requests.find(request => request.type === 'transcribe')!;
```

**T1-E9**
SEARCH:
```ts
      harness.send({ ...job, jobId: null });
      await vi.waitFor(() => expect(harness.replies.filter(reply => reply.type === 'complete')).toHaveLength(3));
      expect(asr).toHaveBeenCalledTimes(1);
      terminateTransformersStt();
      await vi.waitFor(() => expect(harness.closed).toHaveBeenCalledTimes(1));
      chunk({ text: 'late partial' });
      resolveInference({ text: 'late final' });
      await vi.waitFor(() => expect(harness.replies.filter(reply => reply.type === 'complete')).toHaveLength(4));
```
REPLACE:
```ts
      harness.send({ ...job, jobId: null });
      await vi.waitFor(() => expect(harness.replies.filter(reply => reply.type === 'complete')).toHaveLength(3), WORKER_PATIENCE_MS);
      expect(asr).toHaveBeenCalledTimes(1);
      terminateTransformersStt();
      await vi.waitFor(() => expect(harness.closed).toHaveBeenCalledTimes(1), WORKER_PATIENCE_MS);
      chunk({ text: 'late partial' });
      resolveInference({ text: 'late final' });
      await vi.waitFor(() => expect(harness.replies.filter(reply => reply.type === 'complete')).toHaveLength(4), WORKER_PATIENCE_MS);
```

**T1-E10**
SEARCH:
```ts
      }
      await vi.waitFor(() => expect(harness.replies).toHaveLength(3));
      for (const reply of harness.replies) {
```
REPLACE:
```ts
      }
      await vi.waitFor(() => expect(harness.replies).toHaveLength(3), WORKER_PATIENCE_MS);
      for (const reply of harness.replies) {
```

**T1-E11**
SEARCH:
```ts
      armTransformersStt();
      await vi.waitFor(() => expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: 'Xenova/whisper-medium.en' }));
      expect(harness.requests[0]).toEqual({ type: 'init', model: 'Xenova/whisper-medium.en' });
```
REPLACE:
```ts
      armTransformersStt();
      await vi.waitFor(() => expect(getTransformersSttStatus()).toEqual({ state: 'ready', model: 'Xenova/whisper-medium.en' }), WORKER_PATIENCE_MS);
      expect(harness.requests[0]).toEqual({ type: 'init', model: 'Xenova/whisper-medium.en' });
```

**T1-E12**
SEARCH:
```ts
      tap.onSpeechEnd(1);
      await vi.waitFor(() => expect(harness.replies.filter(reply => reply.type === 'complete')).toHaveLength(1));
    };
```
REPLACE:
```ts
      tap.onSpeechEnd(1);
      await vi.waitFor(() => expect(harness.replies.filter(reply => reply.type === 'complete')).toHaveLength(1), WORKER_PATIENCE_MS);
    };
```

**T1-E13**
SEARCH:
```ts
      inference.send({ ...job, jobId: `${job.jobId}-rate`, sampleRate: 48000 });
      await vi.waitFor(() => expect(inference.replies.filter(reply => reply.type === 'complete')).toHaveLength(2));
      const rejected = inference.replies.find(reply => reply.type === 'complete' && reply.jobId === `${job.jobId}-rate`)!;
```
REPLACE:
```ts
      inference.send({ ...job, jobId: `${job.jobId}-rate`, sampleRate: 48000 });
      await vi.waitFor(() => expect(inference.replies.filter(reply => reply.type === 'complete')).toHaveLength(2), WORKER_PATIENCE_MS);
      const rejected = inference.replies.find(reply => reply.type === 'complete' && reply.jobId === `${job.jobId}-rate`)!;
```

**T1-E14**
SEARCH:
```ts
      await vi.waitFor(() => expect(harness.replies.filter(reply => reply.type === 'complete')).toHaveLength(1));
      expect(asr).toHaveBeenCalledTimes(1);
      const complete = harness.replies.find(reply => reply.type === 'complete')!;
```
REPLACE:
```ts
      await vi.waitFor(() => expect(harness.replies.filter(reply => reply.type === 'complete')).toHaveLength(1), WORKER_PATIENCE_MS);
      expect(asr).toHaveBeenCalledTimes(1);
      const complete = harness.replies.find(reply => reply.type === 'complete')!;
```

### 4.2 `ui/src/store/__tests__/useHearingStore.test.ts`

**T2-E1 (M1)**
SEARCH:
```ts
    controller.abort();
    await loading;
    expect(store().status).toBe('error');
  });
});

describe('useHearingStore events', () => {
```
REPLACE:
```ts
    controller.abort();
    await loading;
    expect(store().status).toBe('error');
  });

  it('F24-S1 releaseHeldAnswers ends a read the reset left held, and the read it ends changes nothing', async () => {
    // F24-S1: a read is held when the case would end; the reset alone does not end it (its epoch only fences state).
    const held = deferred<RouteSpec>();
    deferred<RouteSpec>(); // taken by no request: its release must not be an unhandled rejection
    routes = installRoutes({ [STATE]: () => held.promise });
    let settled = false;
    const loading = store().load().then(() => { settled = true; });
    try {
      expect(routes.callsTo(STATE)).toHaveLength(1);
      resetHearingStoreForTests();
      await settle();
      expect(settled).toBe(false);
      releaseHeldAnswers();
      await vi.waitFor(() => expect(settled).toBe(true));
      expect(store().status).toBe('unknown');
      expect(routes.callsTo(STATE)).toHaveLength(1);
    } finally {
      // The case ends its own read whatever failed (on the base, the missing helper). An answer released above is
      // already rejected, and resolving it changes nothing.
      held.resolve({ body: fixtures.hearingState });
      await loading;
    }
  });
});

describe('useHearingStore events', () => {
```

**T2-E2 (M2)**
SEARCH:
```ts
function deferred<T>(): { promise: Promise<T>; resolve: (value: T) => void } {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((r) => { resolve = r; });
  return { promise, resolve };
}
```
REPLACE:
```ts
/** UH-F24 (#1990): every answer a case holds back, so the file's afterEach can release one an assertion failure left
 *  held. A release rejects the answer; one already resolved stays resolved. */
const heldAnswers: Array<(reason: Error) => void> = [];

function deferred<T>(): { promise: Promise<T>; resolve: (value: T) => void } {
  let resolve!: (value: T) => void;
  let reject!: (reason: Error) => void;
  const promise = new Promise<T>((r, j) => { resolve = r; reject = j; });
  promise.catch(() => undefined); // an answer no request took is released without an unhandled rejection
  heldAnswers.push(reject);
  return { promise, resolve };
}

function releaseHeldAnswers(): void {
  for (const release of heldAnswers.splice(0)) release(new Error('UH-F24: released by the cleanup'));
}
```

**T2-E3 (M2)**
SEARCH:
```ts
afterEach(() => {
  uninstallRoutes(routes);
  routes = undefined;
  vi.useRealTimers();
  useStore.setState({ liveGeneration: null, liveSequence: 0, liveRepairEpoch: 0 });
  resetHearingStoreForTests();
});
```
REPLACE:
```ts
afterEach(() => {
  try {
    uninstallRoutes(routes);
  } finally {
    routes = undefined;
    vi.useRealTimers();
    useStore.setState({ liveGeneration: null, liveSequence: 0, liveRepairEpoch: 0 });
    resetHearingStoreForTests();
    // After the reset, so the store's epoch fences whatever a released answer ends.
    releaseHeldAnswers();
  }
});
```

**T2-E4 (M2)**
SEARCH:
```ts
    vi.useFakeTimers();
    routes = installRoutes({ [STATE]: () => new Promise<RouteSpec>(() => {}) });
```
REPLACE:
```ts
    vi.useFakeTimers();
    routes = installRoutes({ [STATE]: () => deferred<RouteSpec>().promise });
```

**T2-E5 (M2)**
SEARCH:
```ts
    routes = installRoutes({ [STATE]: () => new Promise<RouteSpec>(() => {}) });
    const controller = new AbortController();
```
REPLACE:
```ts
    routes = installRoutes({ [STATE]: () => deferred<RouteSpec>().promise });
    const controller = new AbortController();
```

### 4.3 `ui/src/components/profile/__tests__/LessonRecordings.test.tsx`

**T3-E1 (M1)**
SEARCH:
```tsx
      expect(screen.queryByRole('alertdialog')).toBeNull();
      expect(deleteSelected(0)).toBeDisabled();
      expect(routes.callsTo(DELETE)).toHaveLength(0);
    });

    it('the_zero_selection_dialog_a_commit_shows_before_it_closes_has_its_Delete_disabled', async () => {
```
REPLACE:
```tsx
      expect(screen.queryByRole('alertdialog')).toBeNull();
      expect(deleteSelected(0)).toBeDisabled();
      expect(routes.callsTo(DELETE)).toHaveLength(0);
    });

    it('F13-R1 when nothing chosen is left, the closed dialog leaves the focus on a note that says so, until it opens again', async () => {
      // F13-R1: the only selected row stops being kept while the dialog is open; the other row stays kept.
      routes = installRoutes({});
      const user = userEvent.setup();
      const { rerender, onChanged } = renderList();
      await user.click(screen.getByRole('checkbox', { name: "Select The Captain's violin, round 1, phrase" }));
      await user.click(deleteSelected(1));
      expect(within(dialog()).getByRole('button', { name: 'Cancel' })).toHaveFocus();
      const next = groups();
      next[0].recordings[0].status = 'removed';
      rerender(<Harness list={next} onChanged={onChanged} />);
      expect(screen.queryByRole('alertdialog')).toBeNull();
      expect(document.activeElement).not.toBe(document.body);
      const note = screen.getByTestId('delete-nothing-left');
      expect(note).toHaveTextContent(/^Delete confirmation closed: no kept recording was selected\.$/);
      expect(note).toHaveFocus();
      await user.click(screen.getByRole('checkbox', { name: 'Select Ezri, playing a synthesizer voice, round 1, attempt' }));
      await user.click(deleteSelected(1));
      expect(screen.queryByTestId('delete-nothing-left')).toBeNull();
    });

    it('F13-R2 when the last choice is cleared while the dialog is open, the dialog closes, the checkbox keeps the focus and the note says why', async () => {
      // F13-R2: the row checkboxes stay usable while the dialog is open; clearing the only choice leaves the row kept.
      routes = installRoutes({});
      const user = userEvent.setup();
      renderList();
      const box = screen.getByRole('checkbox', { name: "Select The Captain's violin, round 1, phrase" });
      await user.click(box);
      await user.click(deleteSelected(1));
      expect(within(dialog()).getByRole('button', { name: 'Cancel' })).toHaveFocus();
      await user.click(box);
      expect(screen.queryByRole('alertdialog')).toBeNull();
      expect(box).not.toBeChecked();
      expect(box).toHaveFocus();
      expect(screen.getByTestId('delete-nothing-left')).toHaveTextContent(/^Delete confirmation closed: no kept recording was selected\.$/);
    });

    it('the_zero_selection_dialog_a_commit_shows_before_it_closes_has_its_Delete_disabled', async () => {
```

### 4.4 `ui/src/audio/__tests__/speechMicGuard.test.ts`

**T4-E1 (M1)**
SEARCH:
```ts
  it('F1-G1 a first read whose input names no source is not understood, and the guard refuses as unchecked', async () => {
    // F1-G1: no read has answered yet; the track is mono and named DEVICE.
    expect(useHearingStore.getState().status).toBe('unknown');
    const state = clone(fixtures.hearingState);
    state.input = { label: 'Line 3+4', channel: 1 } as unknown as typeof state.input;
    routes = installRoutes({ [STATE]: { body: state } });
    await expect(speechMicGuard.check(streamOf(DEVICE, 1))).resolves.toBe(false);
    expect(useHearingStore.getState()).toMatchObject({ status: 'error', notUnderstood: true, input: null });
    expect(speech()).toEqual({ label: DEVICE, channelCount: 1, armed: false, refusal: { kind: 'unchecked', label: DEVICE } });
  });
```
REPLACE:
```ts
  it('F1-G1 a first read whose input names no source is not understood, and the guard refuses as not understood (UH-F18)', async () => {
    // F1-G1: no read has answered yet; the track is mono and named DEVICE.
    expect(useHearingStore.getState().status).toBe('unknown');
    const state = clone(fixtures.hearingState);
    state.input = { label: 'Line 3+4', channel: 1 } as unknown as typeof state.input;
    routes = installRoutes({ [STATE]: { body: state } });
    await expect(speechMicGuard.check(streamOf(DEVICE, 1))).resolves.toBe(false);
    expect(useHearingStore.getState()).toMatchObject({ status: 'error', notUnderstood: true, input: null });
    expect(speech()).toEqual({ label: DEVICE, channelCount: 1, armed: false, refusal: { kind: 'not_understood', label: DEVICE } });
  });
```

**T4-E2 (M1)**
SEARCH:
```ts
  it.each([
    ['a network failure', () => { throw new Error('network down'); }],
    ['an HTTP 500', () => ({ status: 500, body: {} })],
    ['a body that is not understood', () => ({ body: { agents: 'none' } })],
  ])('unchecked_when_get_fails (%s)', async (_name, handler) => {
    routes = installRoutes({ [STATE]: handler });
    await expect(speechMicGuard.check(streamOf('Microphone (Brio)', 1))).resolves.toBe(false);
    expect(speech()).toEqual({
      label: 'Microphone (Brio)', channelCount: 1, armed: false, refusal: { kind: 'unchecked', label: 'Microphone (Brio)' },
    });
  });
```
REPLACE:
```ts
  it.each([
    ['a network failure', () => { throw new Error('network down'); }],
    ['an HTTP 500', () => ({ status: 500, body: {} })],
  ])('unchecked_when_get_fails (%s)', async (_name, handler) => {
    routes = installRoutes({ [STATE]: handler });
    await expect(speechMicGuard.check(streamOf('Microphone (Brio)', 1))).resolves.toBe(false);
    expect(speech()).toEqual({
      label: 'Microphone (Brio)', channelCount: 1, armed: false, refusal: { kind: 'unchecked', label: 'Microphone (Brio)' },
    });
  });

  it("F18-G1 a first read that answers 200 with a body that is not understood refuses as not understood, in the hearing block's words", async () => {
    // F18-G1: the body the it.each above held until UH-F18; the hearing block says "The vessel's answer was not understood."
    routes = installRoutes({ [STATE]: { body: { agents: 'none' } } });
    await expect(speechMicGuard.check(streamOf('Microphone (Brio)', 1))).resolves.toBe(false);
    expect(useHearingStore.getState()).toMatchObject({ status: 'error', notUnderstood: true });
    expect(speech()?.refusal).toEqual({ kind: 'not_understood', label: 'Microphone (Brio)' });
    expect(speechRefusalText(speech()!.refusal!)).toBe(
      "Speech capture not armed: the speech path opened Microphone (Brio), and the hearing input was not checked: the vessel's answer was not understood. Reload to retry.",
    );
  });
```

**T4-E3 (M1)**
SEARCH:
```ts
    expect(speechMicVerdict({ label: 'Mic', channelCount: 1 }, ready)).toBeNull();
    expect(speechMicVerdict({ label: 'Mic', channelCount: null }, ready)).toBeNull();
  });

  it('compares_the_label_exactly', () => {
```
REPLACE:
```ts
    expect(speechMicVerdict({ label: 'Mic', channelCount: 1 }, ready)).toBeNull();
    expect(speechMicVerdict({ label: 'Mic', channelCount: null }, ready)).toBeNull();
  });

  it('F18-V1 a read that was not understood is refused as not understood, before the device rules', () => {
    // F18-V1: the label is the input device and the track has two channels; either device rule would refuse otherwise.
    expect(speechMicVerdict({ label: DEVICE, channelCount: 2 }, { status: 'not_understood', inputDevice: DEVICE }))
      .toEqual({ kind: 'not_understood', label: DEVICE });
  });

  it('compares_the_label_exactly', () => {
```

**T4-E4 (M1)**
SEARCH:
```ts
    [
      'unchecked',
      { kind: 'unchecked', label: 'Microphone (Brio)' },
      'Speech capture not armed: the speech path opened Microphone (Brio), and the hearing input could not be checked because the vessel did not answer. Reload to retry.',
    ],
```
REPLACE:
```ts
    [
      'unchecked',
      { kind: 'unchecked', label: 'Microphone (Brio)' },
      'Speech capture not armed: the speech path opened Microphone (Brio), and the hearing input was not checked: the hearing state could not be read from the vessel. Reload to retry.',
    ],
    [
      'not_understood',
      { kind: 'not_understood', label: 'Microphone (Brio)' },
      "Speech capture not armed: the speech path opened Microphone (Brio), and the hearing input was not checked: the vessel's answer was not understood. Reload to retry.",
    ],
```

**T4-E5 (M1)**
SEARCH:
```ts
    [
      'unchecked, an unnamed device',
      { kind: 'unchecked', label: '' },
      'Speech capture not armed: the speech path opened an unnamed device, and the hearing input could not be checked because the vessel did not answer. Reload to retry.',
    ],
  ] as const)('refusal_texts_exact (%s)', (_name, refusal, text) => {
```
REPLACE:
```ts
    [
      'unchecked, an unnamed device',
      { kind: 'unchecked', label: '' },
      'Speech capture not armed: the speech path opened an unnamed device, and the hearing input was not checked: the hearing state could not be read from the vessel. Reload to retry.',
    ],
    [
      'not_understood, an unnamed device',
      { kind: 'not_understood', label: '' },
      "Speech capture not armed: the speech path opened an unnamed device, and the hearing input was not checked: the vessel's answer was not understood. Reload to retry.",
    ],
  ] as const)('refusal_texts_exact (%s)', (_name, refusal, text) => {
```

### 4.5 `ui/src/components/profile/__tests__/ProfileLessonsTab.test.tsx`

**T5-E1 (M1)**
SEARCH:
```tsx
    expect(screen.getByTestId('lesson-state')).toHaveTextContent(/^awaiting_model$/);
    expect(screen.getByTestId('lesson-round')).toHaveTextContent(/^1$/);
  });

  it('a_lesson_that_is_no_longer_open_makes_the_tab_read_the_vessel_again', async () => {
```
REPLACE:
```tsx
    expect(screen.getByTestId('lesson-state')).toHaveTextContent(/^awaiting_model$/);
    expect(screen.getByTestId('lesson-round')).toHaveTextContent(/^1$/);
  });

  it.each([
    ['a 200 that is not a snapshot', { ok: true }],
    ['a snapshot of another lesson', { ...clone(lf.lessonsStatusOpen.lesson), lesson_id: 'lesson-0099', state: 'awaiting_retry', round: 3 }],
  ])('F23-L1 after an action answer that is not understood the tab reads the status again and shows its lesson: %s', async (_name, body) => {
    // F23-L1: the second status read reports lesson-0004 one round on.
    const user = await openTab({
      routes: {
        [STATUS]: [{ body: lf.lessonsStatusOpen }, { body: statusWith({ state: 'awaiting_phrase', round: 2 }) }],
        'POST /api/lessons/lesson-0004/next-round': { body },
      },
    });
    expect(await screen.findByTestId('lesson-state')).toHaveTextContent(/^awaiting_model$/);
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
    await user.click(screen.getByRole('button', { name: 'Next round' }));
    expect((await screen.findByRole('alert')).textContent).toBe("The vessel's answer was not understood.");
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
    await waitFor(() => expect(screen.getByTestId('lesson-state')).toHaveTextContent(/^awaiting_phrase$/));
    expect(screen.getByTestId('lesson-round')).toHaveTextContent(/^2$/);
  });

  it('F23-L2 an action that could not reach the vessel does not read the status again', async () => {
    // F23-L2: the action's POST fails as a refused connection does; the status route still answers.
    const user = await openTab({ routes: { [STATUS]: { body: lf.lessonsStatusOpen } } });
    expect(await screen.findByTestId('lesson-state')).toHaveTextContent(/^awaiting_model$/);
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
    const original = globalThis.fetch;
    vi.stubGlobal('fetch', vi.fn((input: any, init: any) => (String(input).includes('/next-round')
      ? Promise.reject(new TypeError('Failed to fetch')) : original(input, init))));
    await user.click(screen.getByRole('button', { name: 'Next round' }));
    expect((await screen.findByRole('alert')).textContent).toBe('Could not reach the vessel.');
    expect(routes!.callsTo(STATUS)).toHaveLength(1);
  });

  it('a_lesson_that_is_no_longer_open_makes_the_tab_read_the_vessel_again', async () => {
```

## 5. Enumeration (for the reviewer)

- **UH-F9 waits per case in the MessageChannel describe** (Absence 5):
  - `:631`: 3 (`:663`, `:673`, cleanup);
  - `:687`: 2;
  - `:720`: 2;
  - `:745`: 5 (`:763`, `:769`, `:772`, `:775`, cleanup);
  - `:785`: 2;
  - `:803`: 2;
  - `:819`: 5 (`:826` twice through `speakOnce`, `:843`, two cleanups);
  - `:860`: 2.
  The cleanup wait is `:604`, inside `actualWorkerHarness`. No other describe in the file calls `vi.waitFor`.
- **Ways `chosen` becomes empty and places that take focus in `LessonRecordings.tsx`** (Absence 7):
  - `chosen`'s inputs: `groups`, `player.removedNow`, `selected` (`:237-240`);
  - `setSelected`: `:261` (toggle), `:288` (after a deletion);
  - `setConfirming`: `:257`, `:276`, `:295`, `:348`, `:359`;
  - `.focus(`: `:246` and `:250` only.
- **Instances of the list** (Absence 7): `ProfileLessonsTab.tsx:224` (heading `Recordings`) and `LessonProgress.tsx:149-155` (`heading={null}`). The note does not depend on the heading.
- **The guard's text and kinds** (Absences 1, 2, 4):
  - text produced only at `speechMicGuard.ts:61`, pinned at `speechMicGuard.test.ts:368`, `:383`;
  - production consumers: `HearingStatus.tsx:214-215` (text), `hearingLink.ts:34-40` (status `ready` only), `useHearingStore.ts:10`, `:38` (type);
  - no HearingStatus test builds an `unchecked` refusal.
- **Status re-reads in the lessons components** (Absence 8): `LessonLive.tsx:55` (the mute control's `onSettled`), `:104` (this change); `LessonStart.tsx:78` (after `lesson_in_progress` only; §9).
- **Readers of the changed files as text** (Absence 3): none per file; the one glob is `singleEntry.guard.ad1308.test.ts:9-11`.
- **Other tests that open the delete dialog:** `AgentProfilePanel.escape.ad1308s2.test.tsx:292-296` (Escape; the focus goes back to the enabled button, unchanged).

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 in its file at stage `final`. In this table, `\|` stands for `|`.
- The baseline passes first, and the file is restored after every row.
- Each row runs only its killer's test file.
- Record the base tree and the sha256 of each mutated file: this is the campaign of record.

**Files:**
- `mg` = `speechMicGuard.ts` (killers in T4);
- `lr` = `LessonRecordings.tsx` (T3);
- `ll` = `LessonLive.tsx` (T5);
- `hs` = `useHearingStore.test.ts` (the file itself).

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| R1 | mg | `  if (status === 'error' && notUnderstood) return { status: 'not_understood', inputDevice: null };` | (an empty line) | F18-G1 (also F1-G1) |
| R2 | mg | `  if (hearing.status === 'not_understood') return { kind: 'not_understood', label: track.label };` | `  if (hearing.status === 'not_understood') return { kind: 'unchecked', label: track.label };` | F18-V1 (also F1-G1, F18-G1) |
| R3 | mg | `` return `${prefix}, and the hearing input was not checked: the vessel's answer was not understood. Reload to retry.`; `` (6 leading spaces) | `` return `${prefix}, and the hearing input was not checked: the hearing state could not be read from the vessel. Reload to retry.`; `` (6 leading spaces) | `refusal_texts_exact (not_understood)` and `(not_understood, an unnamed device)` |
| R4 | lr | `      setNothingLeft(true);` | (an empty line) | F13-R1 |
| R5 | lr | `      (button !== null && !button.disabled ? button : resultsRef.current ?? (focusLost ? nothingLeftRef.current : null))?.focus();` | `      (button !== null && !button.disabled ? button : resultsRef.current)?.focus();` | F13-R1 |
| R6 | lr | `            onClick={() => { setFailure(null); setOutcomes(null); setNothingLeft(false); setConfirming(true); }}` | `            onClick={() => { setFailure(null); setOutcomes(null); setConfirming(true); }}` | F13-R1 (its last assertion) |
| R7 | ll | `    const notUnderstood = result.kind === 'error' && result.status !== null;` | `    const notUnderstood = false;` | F23-L1 (both rows) |
| R8 | ll | `    const notUnderstood = result.kind === 'error' && result.status !== null;` | `    const notUnderstood = result.kind === 'error';` | F23-L2 |
| R9 | ll | `    const movedOn = result.kind === 'refused' && (result.code === 'lesson_not_found' \|\| result.code === 'not_allowed_now');` | `    const movedOn = false;` | `a_lesson_that_is_no_longer_open_makes_the_tab_read_the_vessel_again` |
| R10 | hs | `  heldAnswers.push(reject);` | (an empty line) | F24-S1 |
| R11 | hs | `  promise.catch(() => undefined); // an answer no request took is released without an unhandled rejection` | (an empty line) | the file run: vitest reports an Unhandled Rejection for F24-S1's untaken answer and exits non-zero (no case fails) |
| R12 | lr | `      const focusLost = document.activeElement === null \|\| document.activeElement === document.body;` | `      const focusLost = true;` | F13-R2 |

- Totals: 12 rows (3 `mg`, 4 `lr`, 3 `ll`, 2 `hs`).
- **No rows** for:
  - UH-F9's patience, which changes no outcome on an idle host;
  - the `afterEach` call of `releaseHeldAnswers()` (its `old` is not unique, and no case can observe it);
  - T2-E4 and T2-E5;
  - comments;
  - the reworded `unchecked` sentence (MG-E3): the two changed rows `refusal_texts_exact (unchecked)` and `(unchecked, an unnamed device)` pin it exactly and are red on the base (§4), so a reversion is red there.
  §10 item 6 says how the others are verified.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB; never `ConsultedEvidence.test.tsx` or `IntentSurface.bf812.test.tsx`)

**Run M1 (4 files):**
- `src/store/__tests__/useHearingStore.test.ts`
- `src/components/profile/__tests__/LessonRecordings.test.tsx`
- `src/audio/__tests__/speechMicGuard.test.ts`
- `src/components/profile/__tests__/ProfileLessonsTab.test.tsx`

**Run A (12 files):**
- `src/__tests__/transformersStt.bf301.test.tsx`
- `src/store/__tests__/useHearingStore.test.ts`
- `src/components/profile/__tests__/LessonRecordings.test.tsx`
- `src/audio/__tests__/speechMicGuard.test.ts`
- `src/components/profile/__tests__/ProfileLessonsTab.test.tsx`
- `src/components/perception/__tests__/HearingStatus.test.tsx`
- `src/audio/__tests__/voiceActivity.guard.test.ts`
- `src/components/profile/__tests__/LessonProgress.test.tsx`
- `src/components/profile/__tests__/AgentProfilePanel.escape.ad1308s2.test.tsx`
- `src/store/__tests__/useLessonsStore.test.ts`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`
- `src/__tests__/ad1378Labels.test.tsx`

No `tsc` while a gate runs.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's stage lists, then §3's | From the saved prompt, on the base: apply stage `tests`, then stage `final` (§4). Each SEARCH must match exactly once on the working-tree (CRLF) form, ignoring leading whitespace. Each §6 `old` must occur once at stage `final`. Type-check the emitted files in a scratch tree (`tsc_oracle.ps1`) before M1. | the base tree; the sha256 of each stage's emitted files |
| M1 | Builder | T2-E1, T3-E1, T4-E1 to T4-E5, T5-E1 | Apply them on the base; run Run M1. §4's table must hold: 12 red at the named assertions, F23-L2 green, and every existing case green. Any departure is a hard stop. | each new or changed case's result and first failing assertion; the four files' sha256 against stage `tests` |
| M2 | Builder | T1-E1 to T1-E14, T2-E2 to T2-E5, LR-E1 to LR-E4, MG-E1 to MG-E4, LL-E1 | Run A: all green. `grep -c -F "vi.waitFor(" src/__tests__/transformersStt.bf301.test.tsx` and `grep -c -F "WORKER_PATIENCE_MS);" src/__tests__/transformersStt.bf301.test.tsx` each print 14. `grep -c -F "new Promise" src/store/__tests__/useHearingStore.test.ts` prints 1. | the counts, the run's counts and warning lines; the eight files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 (the runner's dry run first) | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - No `git stash`; stage by path.
  - A red case that fails at its premise, rather than at the assertion §4 names, is a harness finding: stop and report it.
- **Reruns:**
  - If a mutated file's sha256 changes after the campaign, rerun that file's rows.
  - If T3, T4 or T5 changes, rerun the rows they kill.
  - If a review round changes a block, emit the oracle again before the Builder applies it.

## 8. What does not change

- `HearingStatus.tsx` and its two texts.
- The states the guard refuses.
- `hearingLink.ts`'s re-check (it passes `ready` only).
- The guard's 3 s bound and `GUARD_LOAD_TIMEOUT_MS`.
- The lessons store, its fence, and `LessonStart.tsx` (§9).
- No re-read after an action that could not reach the vessel (F23-L2).
- The dialog's Cancel, Escape and success focus paths, and a deselection's (the focus stays on the checkbox, F13-R2).
- The closing effect's trigger.
- `confirmDelete`.
- The note stays until the dialog next opens.
- `useHearingStore.ts` and its reset.
- Every existing case's assertions, except F1-G1's kind, the two `unchecked` text rows, and the moved it.each row.

## 9. Follow-ups

**Settled here:** #1990 UH-F9, UH-F13, UH-F18, UH-F23, UH-F24.

**Considered, deferred (the orchestrator adds each as a new row of #1990 after the merge, after a duplicate search):**
- **A not-understood Start answer does not read the status again** (`LessonStart.tsx:77-78` reads only after `lesson_in_progress`): UH-F23's shape on the Start route. Proposal: read the status again after a 2xx Start answer that was not understood, and test it.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1115 (#1990 UH-F9, UH-F13, UH-F18, UH-F23, UH-F24), UI only. Contract: `prompts/bf-1115-hearing-and-lessons-not-understood-focus-note-and-test-hygiene.md`, section 2.
>
> **Verify these properties:**
> 1. `speechMicGuard.ts`:
>    - `hearingForGuard` returns `not_understood` exactly when the store's status is `error` and `notUnderstood` is true.
>    - `speechMicVerdict` returns `{ kind: 'not_understood' }` for that status, before the device rules.
>    - It returns `null` only for `unavailable`, or for `ready` with neither device rule matching (as before).
>    - The two texts name the causes `HearingStatus.tsx:174-177` names.
> 2. `LessonRecordings.tsx`:
>    - The closing effect sets `nothingLeft` whenever it closes the dialog.
>    - The focus chain is: enabled button, then results, then the note, and the note only when no element holds the focus (the active element is `<body>` or null). A surviving control that holds the focus keeps it, such as a checkbox that cleared the last choice (F13-R2).
>    - The note's text is true for each way §5 lists that empties `chosen`.
>    - Opening the dialog clears the note.
>    - Check it against every path in §5 that empties the selection, and against the `heading={null}` instance.
> 3. `LessonLive.tsx`: `act` reads the status again exactly after an answer with `kind === 'error' && status !== null`, or a refusal `lesson_not_found` or `not_allowed_now`. Check that two reads cannot apply out of order (`useLessonsStore.ts:113-114`, `:143-160`).
> 4. `useHearingStore.test.ts`:
>    - Every held answer comes from `deferred()`.
>    - The `afterEach` releases them in its `finally`, after the reset.
>    - `releaseHeldAnswers` has two call sites.
>    - A release of an untaken answer raises no unhandled rejection.
>    - F24-S1 ends its own held read in its `finally` at both stages, and resolving an answer already released changes nothing.
> 5. Each new case asserts its premise first, and its title starts with its case id. Each negative assertion follows the event it is about (F23-L2: §4's harness note).
> 6. **Changes no case can make red:**
>    - UH-F9: the two `grep -c` counts of §7 M2 print 14 each, and the describe carries `{ timeout: 60_000 }` above five patiences (§5).
>    - T2-E3, T2-E4, T2-E5: by reading.
>    - Each comment states only what the code does.
> 7. No production or test file outside §0's list changes; §11's tracking files change too.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; steps 1 to 7 in this order before the merge, step 8 after it)

**Before step 3:** `grep -c -F "### BF-1115 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with:
   - M1's results;
   - the run counts and the §7 counts;
   - the campaign of record;
   - any departures;
   - the superseded `unchecked` text, quoted in shipped contracts, if any.
2. **`PROGRESS.md`:** a new top entry dated with the host's local date. The heading's first 120 characters must not contain the word `open`. The heading:
   `**BF-1115 (<date>), #1990 UH-F9, UH-F13, UH-F18, UH-F23, UH-F24 -- the speech guard names a hearing answer it did not understand, the Lessons tab reads the lesson again after an action answer it did not understand, the delete dialog leaves a note that says why it closed, and two test files wait with patience and release held answers.**`
   Bullets:
   - **Cause** (§1);
   - **Change** (§2; the Captain rebuilds `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - "reach: UH-F13 is seen by a keyboard user when a reload removes the chosen recordings while the dialog is open: the note shows, and takes the focus when no element holds it then, as when the focus was on Cancel (a deselection there shows the note and leaves the focus on the checkbox); UH-F18's reworded unchecked text is seen when the speech path opens while no hearing read has given a state (a network failure, an HTTP error, the 3 s bound, a rejected load), and its new not_understood text needs a first hearing read that answers 200 with a body the HXI cannot read; UH-F23 needs a 2xx action answer the HXI cannot read; UH-F9 and UH-F24 are test-only; validated in jsdom";
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1115 -- an answer the HXI did not understand is named and re-read (`<date>`, #1990 UH-F18, UH-F23, UH-F13)
   - **The rule.**
     - The speech-mic guard names the cause the hearing block names: not_understood when no read has given a state and the latest answered 200 with a body the HXI did not understand; otherwise unchecked ("the hearing state could not be read"). The states it refuses are unchanged.
     - The Lessons tab reads the status again after an action answer it did not understand, as after lesson_not_found and not_allowed_now.
     - When the delete dialog closes because no kept recording is selected, a note says so; it takes the focus only when no element holds it (the active element is the body or null), and a surviving control that holds the focus keeps it.
   - **Why.**
     - "The vessel did not answer" was false for a 200 not understood and for an HTTP error.
     - The shown lesson stayed unconfirmed after an answer that was not understood.
     - After a reload closed the dialog while Cancel held the focus, no element held it.
   - **Rejected.** A focusable heading (the embedded lists have none); a field on unchecked; re-reading after a network failure; aborting the store's read in the test reset.
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`:** no row (UI plumbing; no row examined).
6. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
7. **One documents commit,** staged by path, before the merge. Verify that `gen_ad_ledger.py --check` exits 0 and that `grep -c -F "### BF-1115 -- " DECISIONS.md` prints 1.
8. **#1990, after the merge (the orchestrator owns GitHub; #1990 stays open).**
   - Set rows UH-F9, UH-F13, UH-F18, UH-F23 and UH-F24 to `**repaired: BF-1115, #<pr>** (merged <date>)`.
   - Post on #1990: `UH-F9, UH-F13, UH-F18, UH-F23 and UH-F24 done by BF-1115 in pull request #<n> (merge commit <sha>, <date>). Contract: prompts/bf-1115-hearing-and-lessons-not-understood-focus-note-and-test-hygiene.md.`
   - Add §9's row, after a duplicate search.

## 12. PR text rules and the live check

**Title:** `HXI: the speech guard names a hearing answer it did not understand, the Lessons tab re-reads after an action answer it did not understand, the delete dialog's note takes the focus no element holds, two test files wait longer and release held answers` (249 characters). It contains no `AD-` or `BF-`, and none of close, fix or resolve.

**Body:**
- UI only. The Captain rebuilds `ui/dist` himself (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- Decided by the Architect (section 2): the guard's two texts and the new kind; the re-read; the focus note; the test file's cleanup.
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check (below).
- Follow-ups: section 9.
- The last two lines are `Refs #1990` and `Refs #2034`. No closing line; it closes no issue.

**Commit messages** end their prose with `Refs #1990`, before the standard trailers.

**Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing. Run the same pattern over the title and the body.

**What a person can observe:**
- UH-F13: a keyboard user sees it in the Lessons tab.
- UH-F18: the reworded `unchecked` text shows when the speech path opens while no hearing read has given a state (a network failure, an HTTP error, the 3 s bound, a rejected load: ordinary failures). The `not_understood` text needs a first hearing read that answers 200 with a body the HXI cannot read.
- UH-F23: needs a 2xx lesson action answer the HXI cannot read.
- UH-F9 and UH-F24: test-only.

**The live check (the Captain, optional).**
- **Prerequisites:**
  - `ui/dist` rebuilt;
  - two browser windows on the same agent's Lessons tab, both reloaded with Ctrl+Shift+R;
  - one lesson of the current crew with two kept recordings, one of which he is willing to delete.
- **Actions:**
  1. In window A, Tab to that recording's checkbox, press Space, Tab to "Delete selected (1)", and press Enter. The focus is on Cancel.
  2. In window B, select the same recording, delete it and confirm.
- **Expected:** window A's dialog closes, the note "Delete confirmation closed: no kept recording was selected." shows with the focus ring on it, and the next Tab continues from the note.
- **Limit:** this relies on the vessel sending `lesson_recordings_removed` to window A, which was not read on the server here. If window A's dialog does not close, attribute nothing yet. An accepted event only bumps `recordingsEpoch` (`useLessonsStore.ts:210-215`), and a recordings read that fails keeps the list it had (`ProfileLessonsTab.tsx:102-118`). First establish that window A accepted the event, that the recordings read after it succeeded, and that this read changed `groups` (the recording no longer kept) or `removedNow`.

**Without the Captain:** a scratch Playwright spec (not in `ui/e2e`) on a dev `ui` server can show UH-F13.
1. Stub the lessons routes with `page.route`.
2. Open the dialog with the keyboard.
3. Switch the recordings stub to report the chosen recording removed.
4. Bump `recordingsEpoch` through `page.evaluate(async () => { const m = await import('/src/store/useLessonsStore.ts'); m.useLessonsStore.setState((s) => ({ recordingsEpoch: s.recordingsEpoch + 1 })); })`.
5. Assert that `document.activeElement` carries `data-testid="delete-nothing-left"`.

If the profile panel cannot be opened without a vessel, report it; the jsdom cases of §4 then stand alone.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists the three production files, the five test files, this prompt, `PROGRESS.md`, `DECISIONS.md` and the ledger pair.
3. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1115 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [WAI-ARIA APG, Dialog (Modal)](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/): "When a dialog closes, focus returns to the element that invoked the dialog unless … the invoking element no longer exists. Then, focus is set on another element that provides logical work flow." **Absorbed:** the note is that element, and it says why the dialog closed.
- [Vitest `vi.waitFor`](https://vitest.dev/api/vi) (default timeout 1000 ms, interval 50 ms; a number sets the timeout) and [`describe` options](https://vitest.dev/api/describe) (test options apply to every test in a suite). **Absorbed** in UH-F9.
- Internal: BF-1097 (F1-G1, the source rule), BF-1098 (the action answer's lesson check, F3-S1), AD-1378 UH1 and UH2 (the guard, the dialog).
- `docs/research/reference-projects.md`: not examined (UI plumbing; date used 2026-12-22).
- Blind spots settled:
  - the `heading={null}` lists (the note, not a heading);
  - an HTTP error first read (the reworded `unchecked` text);
  - a never-settling read under fake timers (`:220`, now released);
  - a network failure after an action (F23-L2: no re-read);
  - a reload during a deletion in flight: the closing effect already closes the dialog then; the note takes the focus only if no element holds it at that moment, and the results or the failure that appear later do not move the focus, because the focus effect runs only when `confirming` changes.

## 15. Verified Against Codebase (2026-12-22 at `bfcf902d807504dc5bec9855ca7bc2381ce81996`; read by path at `D:\ProbOS-worktrees\speech-hxi-f115`; git run by commit id, `git -C` denied)

```
git ls-tree bfcf902d8 <files>
  724e206cf63e5b73dfb691053ed2b613c26e93e8 ui/src/__tests__/transformersStt.bf301.test.tsx
  3686e56354df05cca6d3e3cd1daeba8721a49087 ui/src/audio/__tests__/speechMicGuard.test.ts
  127363d233f2229e4b27adcda8d83d13fc3576e4 ui/src/audio/speechMicGuard.ts
  a10e2c539b468a3b2cf6cac2091c6f4404125ae7 ui/src/components/perception/HearingStatus.tsx
  bf2b28a93c59120440b901ed0e811d71e90a268c ui/src/components/profile/__tests__/LessonRecordings.test.tsx
  48056b9f9dc4f6fd17ff165468ca6528e2da0b46 ui/src/components/profile/__tests__/ProfileLessonsTab.test.tsx
  555a4cc63e480186dd6bf1b46d35fc0b4bb65560 ui/src/components/profile/lessons/LessonLive.tsx
  8652906590b9cbafc84ddc1e215031253c0d2859 ui/src/components/profile/lessons/LessonRecordings.tsx
  0bb22975645ce24b35c2b68a90ac7fe0510dd149 ui/src/store/__tests__/useHearingStore.test.ts
  54271f28126f7b2dfc49e842f760df4268c697b4 ui/src/store/useHearingStore.ts
git diff --stat 1140c4b9 bfcf902d8 -- <the wave's files>   speechMicGuard.ts | 2 +- (BF-1112 4e0a3da03, line 103); no other wave file
git log -1 --format="%h %s" bfcf902d8 -- <each of the eight files>
  transformersStt.bf301.test.tsx 98ab5da59 (BF-1029 slice 3, M2)
  useHearingStore.test.ts, LessonRecordings.test.tsx, ProfileLessonsTab.test.tsx bbb3faebc (BF-1098, M1)
  speechMicGuard.test.ts 080a5a968 (BF-1097, M1)
  LessonRecordings.tsx cef8636d1 (BF-1098, M2); LessonLive.tsx 2bc42799b (BF-1097, M2); speechMicGuard.ts 4e0a3da03 (BF-1112, M2)
git rev-parse origin/main   1140c4b9fc46cade96e580ce26426e6f3e4065b0
git log --oneline bfcf902d8..origin/main   (no output: every origin/main commit is in the frozen tree)
git log --oneline bfcf902d8..origin/main -- <the eight files>   (no output: no change to a wave file on origin/main outside the frozen tree; rerun at the build base)
speechMicGuard.ts 1-115 (whole file); HearingStatus.tsx 152-223; hearingLink.ts 1-67 (whole file); hearingApi.ts 148-165
useHearingStore.ts 86-230, 286-374; useLessonsStore.ts 69-163; lessonsApi.ts 334-401; crewScopeFetch.ts 20-24
LessonRecordings.tsx 200-375; LessonLive.tsx 1-140; LessonProgress.tsx 125-163; ProfileLessonsTab.tsx 140-189; LessonStart.tsx 18, 77-78
ad1378Routes.ts 1-175; vitest.config.ts (whole file); package.json vitest 4.1.12
transformersStt.bf301.test.tsx 96-121, 590-883; useHearingStore.test.ts 1-70, 196-245, 460-499, 630-661
LessonRecordings.test.tsx 30-85, 326-486; speechMicGuard.test.ts 1-225, 318-388; ProfileLessonsTab.test.tsx 1-200, 422-439, 735-830, 884-980
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py   CEILING AD-1433, NEXT AD-1434 (unused: this is a BF)
git log --all --format=%s | grep -o -E "BF-11[1-9][0-9]" | grep -v -E "BF-111[0-2]"   (no output)
git log --all --name-only --format="" -- "prompts/bf-111*.md" "prompts/bf-112*.md"   bf-1110, bf-1111, bf-1112
git branch --list -a "*bf-11*"   up to fix/bf-1112-...
gh issue list --state all --search "\"BF-1115\" in:title"   []
git show origin/main:docs/development/roadmap.md | grep -o -E "BF-11[0-9]{2}"   (no output)
BF-1113, BF-1114: reserved by the main lane (the orchestrator's relay of #2173; not read here)
```

### Absence Verified (2026-12-22, frozen tree `speech-hxi-f115`)

A row's `Grep` ran the Grep tool (ripgrep) on that tree. The glob `!**/__tests__/**` also excludes `ui/src/__tests__/`. In the table, `\|` stands for `|`.

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | The `unchecked` text has one producer and two pins | Grep `could not be checked\|did not answer\|Reload to retry` over the repo, glob `!{**/node_modules/**,**/dist/**,prompts/**}` | `speechMicGuard.ts:5` (header comment), `:61`; `speechMicGuard.test.ts:368`, `:383`. Other UI hits are other texts: `ProfileChatTab.tsx:225`, `ProfileChatTab.bf1029.test.tsx:78`, `e2e/bf1029-speech-model-status.spec.ts:159` (comment), `voiceActivity.deviceFollow.bf1022.test.ts:1273` (comment), `destinations.*.test.ts:181`, `:407`, `useSettingsStore.ts:61` (comment). In `docs/`: `docs/development/gate-flake-record.json:246`, `:1093`, `:1111`, unrelated texts in a gate-flake record (a long mechanism text at `:246`, and the assertion message "the red team's re-run did not answer in time" at `:1093` and `:1111`) | yes |
| 2 | Production consumers of the guard's refusal are those of §5 | Grep `refusal\|SpeechRefusal\|speechMicVerdict\|HearingForGuard` in `ui/src`, glob `!**/__tests__/**` | `hearingLink.ts:14`, `:34-40`; `speechMicGuard.ts` (own); `HearingStatus.tsx:214-215`; `useHearingStore.ts:10`, `:38`; `voiceActivity.ts:45`, `:702` (comments). Every other hit is a crew-scope, policy or capability refusal | yes |
| 3 | No per-file text reader of the eight changed files | Grep `\?raw\|import\.meta\.glob` in `ui`, glob `!{node_modules,dist}/**` | no `?raw` of any of them; the one glob at `singleEntry.guard.ad1308.test.ts:9-11` | yes |
| 4 | Tests that name the refusal kinds or texts are in T4, plus device-rule refusals elsewhere | Grep `unchecked\|HearingForGuard\|speechMicVerdict\|speechRefusalText\|SpeechRefusal\b` in `ui`, glob `!{node_modules,dist}/**`; Grep `refusal\|kind: '\|speech-mic` in `HearingStatus*.test.tsx`, `ad1378Labels.test.tsx`, `voiceActivity.guard.test.ts` | T4 `:21-22`, `:126`, `:134`, `:154`, `:158`, `:162`, `:174`, `:215`, `:321-327`, `:348`, `:366-367`, `:381-382`, `:386`; `ApprovalWave.test.tsx:105` (unrelated word). HearingStatus tests build `hearing_input` (`:813`) and `multichannel` (`:829`) only; `voiceActivity.guard.test.ts:101` builds `hearing_input` | yes |
| 5 | T1 has 14 waits with no options, and the UI sets no test timeout | Grep `waitFor\|^\s*(it\|describe)\(\|afterEach\|beforeEach\|finally` in T1; Grep `timeout\|interval\|\}, \{\|\}\)\);` in T1; Grep `testTimeout\|hookTimeout\|waitFor.*timeout\|asyncUtilTimeout` in `ui`, glob `!**/node_modules/**` | waits at `:604`, `:663`, `:673`, `:709`, `:736`, `:763`, `:769`, `:772`, `:775`, `:792`, `:811`, `:826`, `:843`, `:872`; the second search hits `:31`, `:32`, `:111`, `:213`, `:639`, `:789`, `:808`, `:811` (none a wait option); no timeout setting | yes |
| 6 | T2 holds answers only through `deferred` and two never-settling promises, with no `finally` | Grep `new Promise\|deferred<` (count) and `new Promise` (content) in T2; Grep `finally` in T2 | 35 total: 32 `deferred<RouteSpec>()`, `:38` (inside `deferred`), `:220`, `:231`; `finally` 0 | yes |
| 7 | The focus takers and selection paths in `LessonRecordings.tsx` are those of §5 | Grep `focus\|useEffect\|useRef\|setSelected\|selected\|dialog\|role=\|tabIndex\|<h\d\|aria-\|setOpen\|confirm\|setConfirming\|statusRef\|resultsRef` in the file (52 lines; `confirm` is case-sensitive and does not match `setConfirming`), and Grep `setConfirming\|\.focus\(\|setSelected` in the file (11 lines); Grep `<LessonRecordings\|heading=\|removedNow\|LessonRecordings'` in `ui/src`, glob `!**/__tests__/**` | `.focus(` at `:246`, `:250`; `setSelected` `:224` (declaration), `:261`, `:288`; `setConfirming` `:225` (declaration), `:257`, `:276`, `:295`, `:348`, `:359`; instances `ProfileLessonsTab.tsx:224`, `LessonProgress.tsx:149-155` (`heading={null}` `:154`) | yes |
| 8 | The lessons components read the status again only where §5 says, and LessonLive is tested in one file | Read `LessonLive.tsx:1-140`; Grep `load\(\)\|kind === 'error'\|kind === 'refused'\|lesson_in_progress` in `LessonStart.tsx`; Grep `LessonLive\|next-round\|skip-retention` in `ui/src`, glob `**/__tests__/**` (count) | `LessonLive.tsx:55`, `:104`; `LessonStart.tsx:77-78`; tests: `ProfileLessonsTab.test.tsx` only (9 hits) | yes |
| 9 | Other tests that open the delete dialog, or query a status role, in the profile tests | Grep `Delete selected\|alertdialog\|getByRole\('status'\|getAllByRole\('status'\|findByRole\('status'` in `ui/src/components/profile/__tests__` | the dialog: T3 and `AgentProfilePanel.escape.ad1308s2.test.tsx:292-296`; status roles only in unrelated panels (Capability, Health, Service, LiveToolProgress, InlineCapabilityApproval, ProfileChatTab.bf1027) | yes |
| 10 | The new names are unused | Grep `releaseHeldAnswers\|heldAnswers\|WORKER_PATIENCE_MS\|nothingLeft\|delete-nothing-left\|not_understood\|focusLost\|F13-R1\|F13-R2\|F18-G1\|F18-V1\|F23-L1\|F23-L2\|F24-S1` in `ui/src` | 6 lines: only the substring `_not_understood` inside six existing case titles in four files (`HearingStatus.test.tsx:243`, `ProfileLessonsTab.test.tsx:429`, `:894`, `useHearingStore.test.ts:176`, `:635`, `useLessonsStore.test.ts:91`); no identifier, test id or quoted `'not_understood'` | yes |

## Build notes

Written at M3 on 2026-12-22 (the local date; the clock times below are UTC, on 2026-12-23) from the tree at `f84bf212a` (the branch `fix/bf-1115-hearing-and-lessons-not-understood-focus-note-and-test-hygiene-20261222`, cut from the HXI batch-2 head `bfcf902d8`, whose tree is the tree of `origin/main` `6aedfc6c8` (the merge of pull request #2239), and merged at M3 with the main lane's pull request branch `chore/architect-opus-5-6`, head `ab045d838`), the Builder's report and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (10 new test instances, of which 9 red on the base and 1 green guard (F23-L2), 3 changed cases (all red on the base) and one `it.each` row moved into a new case, in 5 existing files: 12 red in all; 12 mutation rows); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-22 (wave 13 of the HXI queue), written against `bfcf902d8`. The build took three review rounds of the contract: round 1 (the whole candidate) returned `NOT READY` with nine findings (two P2, six P3, one P4), none against the rule the change adds; round 2 (the delta of the repair and the whole UH-F13 chain) returned `NOT READY` with three findings, two in the orchestrator's tools (the campaign runner, the block checker's docstring) and one in the contract's prose (how the focus rule was described); round 3 returned `NOT READY` with two P2 findings, **both in the orchestrator's campaign runner and none in the contract**: the runner was repaired and self-tested, the contract did not change after round 2, and no fourth round of the candidate was run. Every round reported `Size findings: 0`.

### What was built

- `5bc59f4e6` BF-1115: the build prompt (the hearing guard and the Lessons tab name an answer they did not understand and the tab reads the lesson again, the delete dialog leaves the focus on a note that says why it closed, and two test files wait with patience and release what they hold)
- `d57406110` BF-1115: the build prompt after review round 1 (the Architect's 35 pairs on the findings R2 to R9)
- `1373833a3` BF-1115: the build prompt after review round 2 (the Architect's 10 pairs; the focus rule is stated as the code establishes it: the note takes the focus only when no element holds it) (the candidate of round 3)
- `4df1a0e4f` BF-1115, M1: the tests first (the cases of UH-F13, UH-F18, UH-F23 and UH-F24 that go red on the base)
- `1761c31a7` BF-1115, M2: the three production files and the remaining test blocks (the not-understood guard kind, the lesson re-read, the focus note, the patience of the BF-301 waits)
- `f84bf212a` Merge the main lane's pull request branch (`chore/architect-opus-5-6`, head `ab045d838`, which holds `origin/main` `6aedfc6c8`) into the BF-1115 branch (clean: no file changed on both sides; `git diff --name-only 1761c31a7 f84bf212a -- ui` is empty, so `ui/` is M2's)

The change's own files, `git diff --numstat bfcf902d8 1761c31a7` limited to `ui/`:

```
20	15	ui/src/__tests__/transformersStt.bf301.test.tsx
31	5	ui/src/audio/__tests__/speechMicGuard.test.ts
13	5	ui/src/audio/speechMicGuard.ts
37	0	ui/src/components/profile/__tests__/LessonRecordings.test.tsx
33	0	ui/src/components/profile/__tests__/ProfileLessonsTab.test.tsx
5	3	ui/src/components/profile/lessons/LessonLive.tsx
18	5	ui/src/components/profile/lessons/LessonRecordings.tsx
48	8	ui/src/store/__tests__/useHearingStore.test.ts
```

The code changes are three. `speechMicGuard.ts`: a fourth guard status and refusal kind, `not_understood` (the hearing store's `error` with `notUnderstood` set), with its own refusal text, and the reworded `unchecked` text (MG-E1 to MG-E4). `LessonRecordings.tsx`: a `nothingLeft` note (`role="status"`, `tabIndex={-1}`, `data-testid="delete-nothing-left"`) that the closing effect sets when the dialog closes because no kept recording is selected, and that takes the focus only when no element holds it (the active element is the body or null); a surviving control that holds the focus keeps it (LR-E1 to LR-E4). `LessonLive.tsx`: the tab reads the status again after an action answer with `kind === 'error' && status !== null` (a 2xx the tab did not accept, or an HTTP error), and not after a network failure (LL-E1). The test blocks: T1-E1 to T1-E14 give the 14 `vi.waitFor` calls of the BF-301 file a patience of `WORKER_PATIENCE_MS` (10 s) and its describe a 60 s timeout; T2 (`useHearingStore.test.ts`) registers every held answer with `deferred()`, ends it in an `afterEach` `try`/`finally` (`releaseHeldAnswers()`) and adds F24-S1; T3 adds F13-R1 and F13-R2; T4 changes F1-G1 and the two `unchecked` text rows and adds F18-G1, F18-V1 and two `not_understood` text rows; T5 adds F23-L1 (two rows) and F23-L2 and moves one `it.each` row into the new case.

| File | At the base (`bfcf902d8`) | At `1761c31a7` (the oracle's stage final) |
|---|---|---|
| `speechMicGuard.ts` | `A437637AF8C8D97324B00A679E578A263BB4E917065CE980556F852B2AB906B0` (5,734 bytes) | `3C8D8D548A9369AD9125E0AC2CB9ACA952AD5E00D5A404EB59FD5D6015162087` (6,449 bytes) |
| `LessonRecordings.tsx` | `78D00C081FFCDA5A3FD5ADF05169058002400E69EBDC42B3FD5461CAC3869CAF` (15,820 bytes) | `EBB97A1A81B562ADE037305A9DC3A1014EE8F9718BF0D23BA100096DD6ACB47C` (16,640 bytes) |
| `LessonLive.tsx` | `2BB2D5C60A087633FB5DB89409E6A58DE82FF38D3B7EB26A602F666840D26A1B` (7,862 bytes) | `3C5CA60A64335F0CE522D152E4CF1C3854782E093191A0DAA652524AB2AE6D57` (8,112 bytes) |
| `transformersStt.bf301.test.tsx` (T1) | `6AD46B2A9FF61424A8D0F806A0B9F9509FBECB143C2EDC7099355B3C36A8EC23` (40,089 bytes) | `4CD26341376F04CE3789E779A19F3EA787E42FF4945CF2DFE9226097FF04756D` (40,733 bytes) |
| `useHearingStore.test.ts` (T2) | `9118808B149AAA738CEBC213CB92DDB4B6703FECDFF6B8E7EBB30FD10CB30BCC` (38,560 bytes) | `058C90CE4E15388C5622DE7511FF97C27FC9FD6AB5248EB62451171F235CF223` (40,475 bytes) |
| `LessonRecordings.test.tsx` (T3) | `38FF58EB6587DA2514FBE9CAF950ABB7860D1EF2A09ED31F32A1E66EF7C374CF` (27,411 bytes) | `9EDBC0BE09E12784C6B4EAC218ABA7FE82AE9072DBD83A03C03515568FA3938D` (29,715 bytes) |
| `speechMicGuard.test.ts` (T4) | `8531754493731A7591163689DC25D28159DC4F7F669348BE5A2A2158D24B5899` (23,177 bytes) | `BBB9F0223209C6B8FBFA48B980CBCFA4113B918C1E382FDDB2DEADF990984C49` (25,005 bytes) |
| `ProfileLessonsTab.test.tsx` (T5) | `8F3E34DB8BB3C1698CC3837C1EB43D858AD1A81171E8FAE0EF2C364D0B2DB3FE` (63,896 bytes) | `1A96FA5C8BA0D050BD965A280BB3AE0AF5BE4D88DE124C7C53DF6415863A5743` (66,115 bytes) |

The eight files equal the files the orchestrator's script emitted from the contract's blocks (`check_blocks_bf1115.py`: 9 production blocks, 26 test blocks and 0 new files, each SEARCH once, the stage `tests` holding the eight blocks annotated `(M1)`; working-tree line endings, CRLF); the orchestrator compared the sha256 of every file after the Builder applied the blocks (all eight equal). Across the contract's rounds the emitted files changed once: after round 1's repair the emitted tests changed and `LessonRecordings.tsx` changed again after round 2 (LR-E2's comment: `EBB97A1A...`); every tests-stage file was identical between the oracle of round 1 and round 2, so the red table measured for round 1 stands.

### Red first (M1) and the focused set (M2)

The guarded runs (`vitest_guarded.ps1`, one worker, a 1,024 MB cap, `--reporter=verbose`; each row is the run's summary line, read by the orchestrator from the saved logs in `%TEMP%\hxi-capped`):

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run M1 on the base (the orchestrator, `bf1115-base-m1-r1`; the oracle's four test files over `bfcf902d8`) | `bfcf902d8` plus stage `tests` | 4 | 12 failed, 239 passed (251) |
| Run M1 (the Builder, `m1-bf1115-red`; the production files at the base, M1's tests) | the branch at M1 | 4 | 12 failed, 239 passed (251) |
| Run A on the base (the orchestrator, `bf1115-baseA`) | `bfcf902d8` | 12 | 440 passed |
| Run A (the Builder, `m2-bf1115-runA`) | `1761c31a7` | 12 | 449 passed (440 + 9) |

The 12 red cases fail after their premises pass, at the assertions the contract's section 4 table names: F23-L1 (two rows) the status was read once, expected twice; F24-S1 `releaseHeldAnswers is not defined`; F13-R1 the active element is the page body, expected not to be; F13-R2 `Unable to find an element by: [data-testid="delete-nothing-left"]`; F1-G1 the guard's refusal (an object of four keys) does not equal the expected one; F18-G1 the refusal kind is `unchecked`, expected `not_understood`; F18-V1 the verdict is `hearing_input`, expected `not_understood` (the verdict must come before the device rules); and the four `refusal_texts_exact` rows (the two `unchecked` texts reworded, and the two new `not_understood` texts, which the base returns as `undefined`) at their text assertions. The other 239 cases of the four files are green on the base, F23-L2 among them. Run M1's stderr is byte-identical (34,722 bytes) to the saved base run's, and Run A's stderr (3,410 bytes, two `not wrapped in act` lines) is byte-identical to the base Run A's.

`grep -c -F "vi.waitFor(" src/__tests__/transformersStt.bf301.test.tsx` and `grep -c -F "WORKER_PATIENCE_MS);"` on it each print 14, and `grep -c -F "new Promise" src/store/__tests__/useHearingStore.test.ts` prints 1 (the Builder's M2 report; the orchestrator re-ran the three on the committed files).

### Campaign of record

The orchestrator's runner `run_rows_bf1115.py` (not in the repository; a row counts as killed only when EVERY case id its cell names fails, the run is complete, its stderr log is found and no framework timeout occurred; the baseline needs exit 0), one guarded run (one worker) of the killer's test file per row, the file restored and hashed after each run, on the candidate's tree `1761c31a7` (13 runs, 03:27:17 to 03:32:08Z on 2026-12-23):

| Row | File mutated | Killer run | Failed cases |
|---|---|---|---|
| BASE (the four M1 files, unedited code) | none | all four files | 0 of 251 |
| R1 | `speechMicGuard.ts` | `speechMicGuard.test.ts` | 2 of 48: F18-G1, F1-G1 |
| R2 | `speechMicGuard.ts` | `speechMicGuard.test.ts` | 3 of 48: F1-G1, F18-G1, F18-V1 |
| R3 | `speechMicGuard.ts` | `speechMicGuard.test.ts` | 3 of 48: F18-G1 and the two `refusal_texts_exact (not_understood...)` rows |
| R4 | `LessonRecordings.tsx` | `LessonRecordings.test.tsx` | 2 of 33: F13-R1, F13-R2 |
| R5 | `LessonRecordings.tsx` | `LessonRecordings.test.tsx` | 1 of 33: F13-R1 |
| R6 | `LessonRecordings.tsx` | `LessonRecordings.test.tsx` | 1 of 33: F13-R1 (its last assertion) |
| R7 | `LessonLive.tsx` | `ProfileLessonsTab.test.tsx` | 2 of 92: F23-L1 (both rows) |
| R8 | `LessonLive.tsx` | `ProfileLessonsTab.test.tsx` | 1 of 92: F23-L2 |
| R9 | `LessonLive.tsx` | `ProfileLessonsTab.test.tsx` | 1 of 92: `a_lesson_that_is_no_longer_open_makes_the_tab_read_the_vessel_again` |
| R10 | `useHearingStore.test.ts` | `useHearingStore.test.ts` | 1 of 78: F24-S1 |
| R11 | `useHearingStore.test.ts` | the file run | 0 of 78 failed, **an Unhandled Rejection reported and exit 1** |
| R12 | `LessonRecordings.tsx` | `LessonRecordings.test.tsx` | 1 of 33: F13-R2 |

0 restore failures in the 13 runs; every run ended as expected and every named killer is among the failed cases of its row (R3 and R4 also fail the extra cases listed). The BASE row passed 251 of 251 in 50.7 s. R11's killer is the whole-file run, because the held answer F24-S1 would have ended without its release makes the run report an unhandled rejection with no case failing (Vitest 4.1.12 fails the run for it by default).

### Type check, the whole UI suite and the browser

- `npx tsc -b` through `tsc_guarded.ps1` on the built tree (milestone `bf1115-m2-1761c31a7`): **exit 0** in 22.1 s (peak 1,408 MB). The oracle's emitted files were type-checked over the base before the build (`tsc_oracle.ps1`, **exit 0** for the round-1 and round-2 emits; the draft was not type-checked before round 1, because the host's gate window belonged to the other lane).
- The whole UI suite through `run_suite_bf1089.ps1` (one worker, two shards, no gate running) on `1761c31a7`: **573 files, 6,861 tests passed and 1 skipped** (batch 2's 6,852 plus this change's 9 new cases; the batch-2 run's one skip was `agentVRM.test.tsx:165`, a `test.skip` this change does not touch). Shard 1 (`bf1115-m2-1761c31a7`, 03:33:16 to 03:45:16Z on 2026-12-23): 287 files and 3,562 tests in 717.8 s, peak tree 1,363 MB, runner exit 0; shard 2 (03:45:17 to 03:55:20Z): 286 files and 3,299 tests, 1 skipped, in 600.7 s, peak 1,462 MB, runner exit 0. The live archive (`archive.db`, 61,440 bytes, modified 2026-12-19 09:41:45Z) was unchanged after each shard (`LIVE UNCHANGED: True`). After the merge of the main lane's pull request branch (`f84bf212a`; `ui/` byte-identical to M2's): `npx tsc -b` **exit 0** in 28.7 s (peak 1,449 MB) and Run A (12 files) **449 passed**, its stderr 3,410 bytes, the same as the base's and M2's. The whole UI suite was not repeated, because no `ui/` file changed in the merge, so the M2 run stands (CI's `ui-tests` job runs it on the pull request).
- **A real-browser check of UH-F13** (Chromium through Playwright against vite dev servers, every request answered inside the browser, candidate against base; 2026-12-23 04:13 to 04:14Z; the record is the orchestrator's `live-bf1115-chromium.md`): **S1**, a reload removes the chosen recording while the dialog is open and the focus is on Cancel: on the base the dialog closes with no note and `document.activeElement` is the page body; on the candidate the note `Delete confirmation closed: no kept recording was selected.` shows and holds the focus (`div`, `role="status"`, focus-visible); **S2**, the checkbox holds the focus when the selection is emptied with the dialog open: on both the checkbox keeps the focus, and on the candidate the note shows without taking it. One thing the run adds: the next Tab goes to the same control on both (Chromium continues sequential focus from where the removed element was), so the gain is the visible `role="status"` note and a focus that is on something, not a different tab order. A routed stub cannot show the vessel's `lesson_recordings_removed` event reaching the tab (the run bumped `recordingsEpoch` through the store), and whether a screen reader announces the note was not checked; UH-F9, UH-F18, UH-F23 and UH-F24 have no browser run (UH-F9 and UH-F24 are test-only; UH-F18 and UH-F23 need an answer the HXI cannot read, which a live vessel does not give on demand).

### Supersession

`prompts/ad-1378-hxi-hearing-and-lessons-ui.md` quotes the text and the type this change replaces: the `unchecked` refusal text at `:260` ("... and the hearing input could not be checked because the vessel did not answer. Reload to retry.") and the guard's status type at `:249` (`'ready' | 'unavailable' | 'error'`). It is archival and is not edited; this change supersedes the quoted lines.

### Review

Each round a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builder), by reading; every round reported `Size findings: 0`.

- **Round 1** (the whole candidate, about 38 minutes): `NOT READY`, nine findings. R1 (P2): the campaign runner could accept a capped mutation run as a completed kill (the orchestrator's tool). R2 (P2): the prescribed pull request title was 277 characters, over the 256 the host allows. R3 (P3): F24-S1 left its held read pending at its intended red failure (M1's red run). R4 (P3): deselecting a kept recording produced a false removal explanation, and the note took the focus from the checkbox. R5 (P3): the declared stage rule was not the checker's. R6 (P3): the live check inferred an absent event from an unchanged dialog. R7 (P3): the reach text said UH-F18's reworded text needed an unreadable answer, which it does not. R8 (P3): the recorded census and history contained false results. R9 (P4): the mutation-omission rationale missed the changed `unchecked` text. The Architect repaired it with 35 pairs (8.2 minutes): the note's text and focus rule, F24-S1 ends its own read, a pull request title of 249 characters, the stage rule and the evidence rows; the orchestrator repaired its runner and checker.
- **Round 2** (the delta and the whole UH-F13 chain, about 19 minutes): `NOT READY`, three findings. R1 (P2): the runner accepted a nonzero exit of the unedited baseline (the orchestrator's tool). R2 (P3): the contract described the focus rule by history ("it was in the dialog") where the guard `focusLost = activeElement === null || activeElement === document.body` establishes only that no element holds the focus. R3 (P4): the block checker's docstring. The Architect repaired the prose with 10 pairs (2.0 minutes); the orchestrator repaired both tools.
- **Round 3** (the delta, about 19 minutes): `NOT READY`, two P2 findings, both in the orchestrator's campaign runner: R11's unhandled-error evidence is in stderr, and a framework timeout was not classified as invalid. The runner was repaired and self-tested against a fake wrapper (a good baseline; a killed row; a timeout row; a row without its stderr log; the R11 evidence in stderr; a red baseline stops the loop) and ran the campaign above. The contract did not change, so the round-three brake (for a further round of the candidate) was not needed and no fourth round was run. Totals: review about 76 minutes over three rounds, Architect 30.1 minutes (19.7 for the draft, 8.2 and 2.0); the Builder (a fresh `claude-sonnet-5.5` agent, about 8 minutes, about 80 tool calls, no refused run and no wait).

### Departures

None in the code: the three production files and the five test files at `1761c31a7` equal the oracle's stage final (sha256 compared), the Builder applied every block once without a departure, and it reported no finding against the contract or the tree. The contract's text changed after the draft: 35 pairs after round 1 and 10 after round 2.

### Findings recorded

- **To be filed on #1990 after the merge, after a duplicate search** (section 9): a not-understood Start answer does not read the status again (`LessonStart.tsx:77-78` reads only after `lesson_in_progress`): UH-F23's shape on the Start route; proposal: read the status again after a 2xx Start answer that was not understood, and test it.
- **Stated limits** (sections 9 and 12): UH-F18's `not_understood` text needs a first hearing read that answers 200 with a body the HXI cannot read, and UH-F23 needs a 2xx action answer the HXI cannot read, so neither shows on a healthy vessel; UH-F13 relies on the vessel sending `lesson_recordings_removed` to the open window, which was not read on the server here (the browser run bumped the store's epoch instead).
