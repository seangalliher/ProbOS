# BF-1090 -- the main chat's wake-word capture gets its own capture scope, so it and a profile's open mic stop cancelling each other (#1959, F247 and F248 of #2034)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-19
**Status:** ready to build on `origin/main` `cf1ffd30b`. It ships after the BF-1023 UI + BF-1089 batch PR merges, with its own gate and pull request (section 12).
**Dependencies:** none in code. It repairs a regression of #1959 slice 2a (`prompts/bf-1025-s2a-press-stops-speech.md`, section 9), whose lines it does not touch.
**Estimated tests:** section 4.
**Save as:** `prompts/bf-1090-main-chat-stt-scope.md`

## 0. Scope

**In scope (UI only):** the capture ownership of the main chat's offline speech-to-text effect (`IntentSurface.tsx`), and F248's two comments.

**Not in scope.** Changing any of these is a hard stop:
- Every file under `src/`, `tests/`, `config/`, `scripts/` and `desktop/`, and any built `ui/dist` in `D:\ProbOS`.
- `ui/src/audio/transformersStt.ts` (slice 4 lands there next), `ui/src/audio/conversationController.ts` and `ui/src/components/profile/ProfileChatTab.tsx`.
- The AD-705 wake-word loop effect (`IntentSurface.tsx:233-290`).
- Slice 2b (automatic barge-in), and F249 (cross-talk, section 9).

## 1. Problem (anchors in `cf1ffd30b`)

1. With wake-word mode on, the main chat arms the speech module's legacy capture (`IntentSurface.tsx:304-305`). A profile's open mic arms the same capture (`conversationController.ts:395`).
2. Whichever side arms second gets the module's single disarm back (`transformersStt.ts:844`). That disarm cancels the whole legacy capture and writes no status (`:882-885`, `:303-334`).
3. **F247 (from slice 2a).** Turning wake-word mode off (`IntentSurface.tsx:322`) cancels the open mic's capture. `live()` still reads true (`conversationController.ts:332`; `_sttCaptureLost` is set only on an `error` status, `:428-429`). So a press with nothing playing returns at `ProfileChatTab.tsx:3238` and nothing listens.
4. **Reverse (older than slice 2a).** The controller's release (`conversationController.ts:792-794`) cancels the main chat's capture. The main chat's listener stays registered (`transformersStt.ts:315-327` releases only scoped registrations) and hears nothing, with no status, until the effect runs again: its dependencies are `sttEnabled` and `wakeWordEnabled` (`IntentSurface.tsx:324`), and a remount runs it too.

## 2. Solution: capture ownership (stated here only; every other mention refers to this section)

1. Each run of `IntentSurface`'s offline speech-to-text effect creates `Symbol('main chat wake-word STT')`. It arms (`armWhisperStt(scope)`), subscribes to transcripts (`onTranscript(listener, scope)`) and subscribes to the transcribing state (`onTranscribing(listener, scope)`) with that scope. Its cleanup is unchanged.
2. A scoped arm's return cancels only its own capture (`transformersStt.ts:873`), and a legacy disarm cancels only the legacy capture (`:882-885`). Neither side can cancel the other's capture, in either arm order.
3. Nothing else changes: no status, no callback, no new export, no change to `live()` or `restart()`.
4. Effects:
   - while both are on, each capture transcribes the utterance (S3);
   - the main chat gets final transcripts only (`transformersStt.ts:793`) and empty finals, which it ignores (`IntentSurface.tsx:307-308`);
   - after a speech-worker failure the main chat's registrations are released (`:315-327`), and it stays off until its effect runs again (wake-word mode or offline speech-to-text toggled, or the view remounted).

**Rejected:**
- Every press restarts: it drops what the open mic heard on each press.
- A liveness read in `transformersStt.ts`: it repairs only the press, leaves the reverse direction, touches slice 4's file, and the module's factory mocks lack the export.
- A scope for the controller: every restart and retap would have to subscribe again (`:315-327`), which rewrites slice 2a's and slice 3's re-arm paths.
- Reference-counting the legacy capture: it changes the arm's documented legacy semantics (`:833`), and cross-talk stays.

## 3. The change

### 3.1 `ui/src/components/IntentSurface.tsx`

**E1.** The effect. Anchored on `:303-319`.

SEARCH
```
  useEffect(() => {
    if (!sttEnabled || !wakeWordEnabled) return;
    const unarm = armWhisperStt();
    const unsubTranscript = onTranscript((text: string) => {
      const trimmed = (text || '').trim();
      if (!trimmed) return;
      setActive(true);
      setInput(trimmed);
      setTimeout(() => {
        const form = inputRef.current?.closest('form');
        if (form) form.requestSubmit();
      }, 50);
    });
    const unsubTranscribing = onTranscribing((active: boolean) => {
      setSttTranscribing(active);
    });
    return () => {
```
REPLACE
```
  useEffect(() => {
    if (!sttEnabled || !wakeWordEnabled) return;
    // BF-1090 (#1959): a capture scope of the main chat's own. The legacy domain is a profile's open mic; sharing
    // it let turning wake-word mode off cancel that open mic, and the open mic's release cancel this capture,
    // with no status either way.
    const scope = Symbol('main chat wake-word STT');
    const unarm = armWhisperStt(scope);
    const unsubTranscript = onTranscript((text: string) => {
      const trimmed = (text || '').trim();
      if (!trimmed) return;
      setActive(true);
      setInput(trimmed);
      setTimeout(() => {
        const form = inputRef.current?.closest('form');
        if (form) form.requestSubmit();
      }, 50);
    }, scope);
    const unsubTranscribing = onTranscribing((active: boolean) => setSttTranscribing(active), scope);
    return () => {
```

### 3.2 Test-file edits

**File A, `ui/src/__tests__/IntentSurface.audioRender.test.tsx`.**

**T1.** Imports (`:9-11`).

SEARCH
```
import * as voiceActivity from '../audio/voiceActivity';
import * as wakeWord from '../audio/wakeWord';
import { soundEngine } from '../audio/soundEngine';
```
REPLACE
```
import * as voiceActivity from '../audio/voiceActivity';
import * as wakeWord from '../audio/wakeWord';
import { soundEngine } from '../audio/soundEngine';
import {
  armConversationMode,
  disarmConversationMode,
  getConversationState,
  _resetConversationControllerForTests,
  type OpenMicCapture,
} from '../audio/conversationController';
import { _resetForTests as _resetArbiter } from '../audio/speechRecognitionArbiter';
```

**T2.** U1: the pin of the legacy arm becomes a pin of the scoped arm (`:113-118`).

SEARCH
```
  it.each(['success', 'empty', 'error'] as const)('arm-before-subscribe routes a genuine legacy job: %s', async (outcome) => {
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      expect(capture.armSpy).toHaveBeenCalledWith();
      expect(capture.armSpy.mock.invocationCallOrder[0]).toBeLessThan(capture.subscribeSpy.mock.invocationCallOrder[0]);
```
REPLACE
```
  it.each(['success', 'empty', 'error'] as const)('U1 arm-before-subscribe routes a job of the main chat scope: %s', async (outcome) => {
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      // U1 (BF-1090): the main chat arms and subscribes in one capture scope of its own, not the legacy domain.
      const scope = capture.armSpy.mock.calls[0]?.[0];
      expect(typeof scope).toBe('symbol');
      expect(capture.subscribeSpy.mock.calls[0]?.[1]).toBe(scope);
      expect(capture.armSpy.mock.invocationCallOrder[0]).toBeLessThan(capture.subscribeSpy.mock.invocationCallOrder[0]);
```

**T3.** U2: the title (`:152`).

SEARCH
```
  it.each(['disable', 'unmount'] as const)('%s preserves scoped PCM and fences late legacy replies from the restarted UI', async (shutdown) => {
```
REPLACE
```
  it.each(['disable', 'unmount'] as const)('U2 %s preserves scoped PCM and fences late replies of the cancelled main chat capture from the restarted UI', async (shutdown) => {
```

**T4.** U2: the variable name (`:192-197`). The assertions are unchanged.

SEARCH
```
      const legacy = fresh.find((job) => job.captureId !== survivor.captureId)!;
      const sibling = fresh.find((job) => job.captureId === survivor.captureId)!;
      expect(legacy).toBeDefined();
      expect(sibling).toBeDefined();
      expect(Array.from(legacy.samples)).toEqual([0.875]);
      act(() => { capture.finish(legacy, 'fresh surface report'); capture.finish(sibling, 'fresh scoped report'); });
```
REPLACE
```
      const mainChat = fresh.find((job) => job.captureId !== survivor.captureId)!;
      const sibling = fresh.find((job) => job.captureId === survivor.captureId)!;
      expect(mainChat).toBeDefined();
      expect(sibling).toBeDefined();
      expect(Array.from(mainChat.samples)).toEqual([0.875]);
      act(() => { capture.finish(mainChat, 'fresh surface report'); capture.finish(sibling, 'fresh scoped report'); });
```

**T5.** New cases S1 to S3, inside the `issue1367 ownership IntentSurface real STT` describe block, after the BF-1011 case (`:216-221`).

SEARCH
```
      expect(capture.worker.postMessage).not.toHaveBeenCalled();
      await act(async () => { await capture.stt._primeTransformersModel(); });
      expect(capture.worker.postMessage.mock.calls[0][0]).toEqual({ type: 'init', model: 'Xenova/whisper-medium.en' });
    } finally { capture.dispose(); }
  });
});
```
REPLACE
```
      expect(capture.worker.postMessage).not.toHaveBeenCalled();
      await act(async () => { await capture.stt._primeTransformersModel(); });
      expect(capture.worker.postMessage.mock.calls[0][0]).toEqual({ type: 'init', model: 'Xenova/whisper-medium.en' });
    } finally { capture.dispose(); }
  });

  /** BF-1090: arms the conversation controller as a profile's open mic does, with a call-path submit. */
  function armOpenMic() {
    const submitTranscript = vi.fn(async (_text: string, _history: Array<{ role: string; content: string }>) => undefined);
    const handles: OpenMicCapture[] = [];
    armConversationMode({ agentId: 'ezri', submitTranscript, onCapture: (handle) => { handles.push(handle); } });
    expect(handles).toHaveLength(1);
    return { submitTranscript, openMic: handles[0] };
  }

  it.each(['wake-word mode first', 'open mic first'] as const)('S1 turning wake-word mode off leaves the open mic hearing (%s)', async (order) => {
    // S1: with the main chat's wake-word capture and a profile's open mic both armed, turning wake-word mode off
    // leaves the open mic's capture hearing, and its utterance is submitted.
    const capture = await setupCapture();
    try {
      const surfaceFirst = order === 'wake-word mode first';
      if (surfaceFirst) render(<IntentSurface />);
      const { submitTranscript, openMic } = armOpenMic();
      if (!surfaceFirst) render(<IntentSurface />);
      expect(getConversationState()).toBe('listening');
      expect(openMic.live()).toBe(true);
      expect(capture.stt._isArmed()).toBe(true);
      act(() => { useStore.setState({ wakeWordEnabled: false }); });
      expect(openMic.live()).toBe(true);
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.5, 0.25]); });
      expect(posted).toHaveLength(1);
      act(() => { capture.finish(posted[0], 'open mic still hears'); });
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(submitTranscript).toHaveBeenCalledTimes(1);
      expect(submitTranscript).toHaveBeenCalledWith('open mic still hears', []);
      expect(capture.submissions()).toEqual([]);
    } finally {
      _resetConversationControllerForTests();
      _resetArbiter();
      capture.dispose();
    }
  });

  it.each(['wake-word mode first', 'open mic first'] as const)('S2 the open mic ending leaves the main chat hearing (%s)', async (order) => {
    // S2: with both armed, the open mic's release leaves the main chat's wake-word capture hearing, and its
    // utterance is submitted to the main chat.
    const capture = await setupCapture();
    try {
      const surfaceFirst = order === 'wake-word mode first';
      if (surfaceFirst) render(<IntentSurface />);
      const { submitTranscript, openMic } = armOpenMic();
      if (!surfaceFirst) render(<IntentSurface />);
      expect(getConversationState()).toBe('listening');
      expect(openMic.live()).toBe(true);
      act(() => { disarmConversationMode(); });
      expect(getConversationState()).toBe('inactive');
      expect(openMic.live()).toBe(false);
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.5, 0.25]); });
      expect(posted).toHaveLength(1);
      act(() => { capture.finish(posted[0], 'main chat still hears'); });
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(capture.submissions()).toHaveLength(1);
      expect(JSON.parse(String(capture.submissions()[0][1]?.body)).message).toBe('main chat still hears');
      expect(submitTranscript).not.toHaveBeenCalled();
    } finally {
      _resetConversationControllerForTests();
      _resetArbiter();
      capture.dispose();
    }
  });

  it('S3 with both armed, each owner hears its own capture and the preview follows the main chat only', async () => {
    // S3: with both armed, one utterance gives one job per owner; each transcript reaches one owner, and the main
    // chat's preview shows exactly while the main chat's own job is pending.
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      const { submitTranscript, openMic } = armOpenMic();
      expect(getConversationState()).toBe('listening');
      expect(openMic.live()).toBe(true);
      expect(screen.queryByTestId('stt-transcript-preview')).toBeNull();
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.5, 0.25]); });
      expect(posted).toHaveLength(2);
      expect(posted[0].captureId).not.toBe(posted[1].captureId);
      expect(screen.queryByTestId('stt-transcript-preview')).not.toBeNull();
      act(() => { capture.finish(posted[0], 'alpha'); });
      const mainChatHeardFirst = screen.queryByDisplayValue('alpha') !== null;
      expect(screen.queryByTestId('stt-transcript-preview') === null).toBe(mainChatHeardFirst);
      act(() => { capture.finish(posted[1], 'bravo'); });
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(screen.queryByTestId('stt-transcript-preview')).toBeNull();
      expect(submitTranscript).toHaveBeenCalledTimes(1);
      expect(capture.submissions()).toHaveLength(1);
      expect(new Set([
        submitTranscript.mock.calls[0][0],
        JSON.parse(String(capture.submissions()[0][1]?.body)).message,
      ])).toEqual(new Set(['alpha', 'bravo']));
    } finally {
      _resetConversationControllerForTests();
      _resetArbiter();
      capture.dispose();
    }
  });
});
```

**File B, `ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts` (F248, comments only).**

**F1.** The header (`:1-5`).

SEARCH
```
/**
 * BF-1029 slice 3 (#1964): conversation mode hears again after a speech-worker failure once a mic press has
 * loaded the model again. The real controller, speech module and status store; doubles only at the worker,
 * the PCM tap and speech output.
 */
```
REPLACE
```
/**
 * BF-1029 slice 3 (#1964): conversation mode hears again after a speech-worker failure once an explicit scoped arm
 * (for example a press-to-talk capture) has loaded the model again. The Conversation-mode button's own recovery is
 * BF-1025 slice 2a's case P10 (ProfileChatTab.pressStop.bf1025s2a.test.tsx). The real controller, speech module
 * and status store; doubles at the worker, the model-health source, the PCM tap and speech output, and the file
 * passes the controller its own `submitTranscript` and `canListen`.
 */
```

**F2.** X1's comment (`:106`).

SEARCH
```
    armTransformersStt(Symbol()); // the mic press: an explicit arm starts a new worker
```
REPLACE
```
    armTransformersStt(Symbol()); // an explicit scoped arm (for example a press-to-talk capture) starts a new worker
```

The unchanged lines of File B were checked: X1's assertions and its title (`:92`, true of a press-to-talk press). F1 also corrects the header's inventory, which said the file doubles only the worker, the PCM tap and speech output: its `beforeEach` also substitutes the model-health source (`_setTransformersHealthSource`, `:80`) and the file passes the controller its own `submitTranscript` and `canListen` (`:93-94`; all line numbers of this paragraph are the base file's); the same inventory is part (b) of F246 (#2034 comment 7852763734; its part (a), the import comment in `conversationController.ts`, is not changed here).

## 4. Tests (counts stated here and in section 6 only)

| Case | File | Premise asserted first | On `cf1ffd30b` with section 3.2 applied and E1 not | After E1 |
|---|---|---|---|---|
| U1 x3 (edited) | A | the surface's arm and subscribe carry the same symbol | **red**: the arm is called with no argument | green |
| U2 x2 (edited, assertions unchanged) | A | a scoped sibling survives the surface's disable or unmount | green (guard) | green |
| S1 x2 (new) | A | listening, `live()` true, a capture armed | **red**: the toggle cancels the shared capture, so no job is posted | green |
| S2 x2 (new) | A | listening, then inactive after the release | **red**: the release cancels the shared capture, so no job is posted | green |
| S3 (new) | A | listening, no preview before the utterance | **red**: one job (shared capture), not two | green |
| X1 (comments only) | B | as before | green | green |
| BF-1011 case and the AD-720e cases | A | as before | green | green |

**Totals:** 5 new runs (S1 x2, S2 x2, S3) and 5 edited runs (U1 x3, U2 x2) in File A; File B has comments only.

## 5. Enumeration (for the reviewer)

- Production legacy arms after E1: section 15, census C1.
- `IntentSurface` tests that enable offline STT: census C3.

## 6. Mutation table (M2)

**Rules:**
- Each `old` is one line, and `grep -c -F` prints 1 for it in its file.
- The baseline passes first.
- Restore the file after every row.
- A kill counts only when it comes from the named case.
- Record the base tree and the sha256 of `IntentSurface.tsx` and File A. This is the campaign of record.

**Run (guarded runner, one worker):** `npx vitest run src/__tests__/IntentSurface.audioRender.test.tsx --maxWorkers=1`. File A is not on the lane's cap-culprit list.

| Row | `old` (in `ui/src/components/IntentSurface.tsx`) | `new` | Killed by |
|---|---|---|---|
| R1 | `    const unarm = armWhisperStt(scope);` | `    const unarm = armWhisperStt();` | S1 |
| R2 | `    }, scope);` | `    });` | S3 |
| R3 | `    const unsubTranscribing = onTranscribing((active: boolean) => setSttTranscribing(active), scope);` | `    const unsubTranscribing = onTranscribing((active: boolean) => setSttTranscribing(active));` | S3 |

Totals: 3 rows.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runs only: one worker, at most 12 files, never a cap-culprit file)

**Focused set (F):**
- `src/__tests__/IntentSurface.audioRender.test.tsx`
- `src/__tests__/conversationSttRecovery.bf1029s3.test.ts`
- `src/__tests__/IntentSurface.engage.test.tsx`
- `src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts`
- `src/audio/__tests__/conversationController.sttRecovery.bf1029s3.test.ts`
- `src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx`

| M | Who | Steps | Commit body records |
|---|---|---|---|
| M1 | Builder | 1. Record HEAD's sha; it must be `cf1ffd30b`. Run F unedited: all green, or hard stop. 2. Apply T1 to T5, F1 and F2. Run File A: exactly U1 x3, S1 x2, S2 x2 and S3 red, everything else green; any other result is a hard stop. 3. Apply E1. Run F: all green. 4. Record the sha256 of `IntentSurface.tsx` and Files A and B. | the red and green results of each step; the sha256s |
| M2 | orchestrator | section 6, every row, on the M1 tree | the campaign of record |
| M3 | orchestrator | after the batch PR merges: merge `origin/main`, then section 11 | the tracking |

**Readings for the Builder:**
- If `armOpenMic` does not reach `listening`, report the arbiter's state and stop; do not change the harness.
- `npx tsc -b`, the whole UI suite and any Python are not yours (section 12).
- No `git stash`. Stage by path; never `git add -A`.
- List every judgement you made where this prompt is silent.

## 8. What does not change

- `transformersStt.ts`, `conversationController.ts` and `ProfileChatTab.tsx`, including slice 2a's press, `OpenMicCapture.live()` and `restart()`, slice 3's retap, BF-300, the four failure codes and slice 3's error class.
- The AD-705 wake-word loop and its arbiter lease.
- The press-to-talk scoped capture (`ProfileChatTab.tsx:3284`, `:3323`).
- Stated consequences of section 2 (not defects):
  - two transcriptions per utterance while both are on;
  - the main chat gets finals only;
  - after a speech-worker failure the main chat stays off until its effect runs again (wake-word mode or offline speech-to-text toggled, or the view remounted).

## 9. Follow-ups and inheritance

- **F249 (filed on #2034, comment 7872271647):** the main chat's offline STT takes no mic lease (compare `wakeWord.ts:367`), so while a profile conversation is armed, each utterance is also submitted to the main chat, and the reverse. This is older than slice 2a and unchanged here.
- **Slice 2b** builds on the unchanged `OpenMicCapture`.
- **Considered, deferred:**
  - moving the controller onto its own scope;
  - the main chat re-arming itself after a speech-worker failure.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1090 (#1959; F247 and F248 of #2034), UI only. The main chat's offline speech-to-text effect arms and subscribes in a capture scope of its own, created per effect run, instead of the legacy domain that a profile's open mic uses. Contract: `prompts/bf-1090-main-chat-stt-scope.md`, section 2. F248 rewords two comments in slice 3's test.
>
> **Verify these properties:**
> 1. The arm, the transcript subscription and the transcribing subscription all carry the same per-run symbol, and the cleanup releases all three as before.
> 2. `transformersStt.ts`, `conversationController.ts` and `ProfileChatTab.tsx` are unchanged.
> 3. The main chat's listener still ignores empty or whitespace text, which the scoped domain delivers (`transformersStt.ts:794`), and loses only partials (`:793`).
> 4. Turning wake-word mode off cannot cancel the open mic's capture, and the open mic's release cannot cancel the main chat's, in either arm order (S1, S2).
> 5. S1 to S3 use the real speech module, the real controller and the real `IntentSurface`, and the harness `setupCapture` (`IntentSurface.audioRender.test.tsx:40-80` at `cf1ffd30b`) substitutes the worker, the model-health source, the PCM tap, the wake-word loop, the routing sound and fetch, and runs on fake timers. Each asserts its premise before its claim, and each resets the controller and the arbiter in `finally`.
> 6. U1 replaces a pin of the legacy arm with a pin of the scoped arm. U2's assertions are unchanged.
> 7. File B's edits are comments only, and its assertions are unchanged.
> 8. Section 8's consequences are acceptable and are stated, not hidden.
>
> **Consumers.** The open mic's press and restart; slice 3's retap; the main chat's wake-word path; the press-to-talk scoped capture.
>
> **Live probes.** None.

## 11. Tracking (M3, orchestrator, after the batch merges and `origin/main` is merged in)

**Verify-first:** `grep -c -F "### BF-1090 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's results and the campaign of record.
2. **`PROGRESS.md`:** a new top entry dated with the host's local date: `**BF-1090 (<date>), #1959 -- the main chat's wake-word capture and a profile's conversation capture no longer turn each other off.**` (the heading says "conversation capture" and not "open mic" because `scripts/gen_ad_ledger.py` reads the whole word `open` in the first 120 characters of a head as the status `allocated-open`, and the ledger then reports a disagreement with the DECISIONS entry) Bullets:
   - Cause (section 1);
   - Change (section 2; rebuild `ui/dist`, no restart);
   - Tests: "section 4's counts; the mutation campaign of record";
   - What the Captain sees (section 12);
   - "F247 and F248 of #2034 repaired (with part (b) of F246); F249 filed on #2034 (section 9); #1959 stays open for slices 2b and 2c";
   - Contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry. ASCII:

   ### BF-1090 -- the main chat's wake-word capture gets its own capture scope (<date>, #1959, F247 of #2034)
   - **The rule.** The main chat's always-on offline speech-to-text arms and listens in a capture scope of its own. The legacy capture domain is left to the conversation controller's open mic. Neither can cancel the other's capture.
   - **Why.** Both shared the legacy domain, whose disarm cancels it for everyone with no status. Turning wake-word mode off left a profile's open mic deaf while it still read live, so a mic press did nothing (F247, from BF-1025 slice 2a). The open mic's release left the main chat deaf in the same way.
   - **Not covered.** Cross-talk while both are on (each still hears the microphone; F249); two transcriptions per utterance in that state; the main chat stays off after a speech-worker failure until its effect runs again (wake-word mode or offline speech-to-text toggled, or the view remounted).
   - **Rejected.** A liveness read in the speech module (repairs only the press); a scope for the controller (rewrites slice 2a's restart and slice 3's retap); reference-counting the legacy domain (changes its contract); every press restarts (drops what the open mic heard).
4. **`docs/development/roadmap.md`:** no row.
5. **Ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
6. **One documents commit**, staged by path.
7. **Verify:** `gen_ad_ledger.py --check` exits 0.

## 12. PR text rules and the live check

- **Its own PR, after the BF-1023 UI + BF-1089 batch PR merges.**
  1. Merge `origin/main` into this branch.
  2. On that final candidate, run `npx tsc -b` and the whole UI suite once (guarded, one worker).
  3. Run the broad gate (section 13, item 6).
  It may batch with another READY item of this lane (up to three in all); it does not wait for one.
- **Subject:** no `AD-` or `BF-`, and none of close, fix or resolve. Example: `HXI voice: the main chat's wake-word capture and a profile's open mic stop turning each other off`.
- **Body:** `Refs #1959` and `Refs #2034`, with no closing word. **It closes no issue.**
- **Commit messages** end their prose with `Refs #1959`, before the trailers.
- **Pre-push scan:** the S2a contract's section 12 scan prints nothing.
- **The live check (the Captain's actions):**
  1. Rebuild `ui/dist` and hard-refresh. The browser's audio loop must be running: it starts only when `perception.vad_engagement_enabled` is true (`App.tsx:114-124`; it is true in `config/system.yaml` under `perception:`), and with it off no capture hears anything. Steps 3 to 5 also need the open mic's quiet time (Settings, "Conversation silence timeout (ms)", `cognitive.conversation_silence_timeout_ms`) to be at least 30000 ms: if it is shorter, set it to 30000 for this check.
  2. With offline speech-to-text on, turn on wake-word mode in the main chat.
  3. Open a profile, set the mic to Conversation, and let the open mic listen. Speak to the agent once without pressing: the agent receives it and answers (the open mic hears). The open mic releases after the configured quiet time (`cognitive.conversation_silence_timeout_ms`, which the HXI accepts from 1000 to 300000 ms; it is 30000, that is 30 s, in `config/system.yaml`) and the view then says "Open mic off": do steps 4 and 5 within that time of the agent's last answer. If "Open mic off" appears before step 5 is done, begin again at step 2 (wake-word mode on, the open mic armed by a mic press, one spoken test).
  4. Turn wake-word mode off. Speak to the agent again without pressing: the agent receives it and answers.
  5. Press the mic while nothing plays: nothing changes, and the open mic keeps listening (the view does not say "Open mic off").
  6. Turn wake-word mode on again. End the conversation (switch to press-to-talk, or wait for "Open mic off"), then speak a request to the main chat: it is submitted.
  7. Expected, and not this change's defect: while both are on, speech to the agent also appears in the main chat (F249).
- **Before the merge:** `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each section 6 `old` prints 1 with `grep -c -F` in its file. Each SEARCH block of section 3 occurs once on `cf1ffd30b`.
2. On the final candidate, `git diff --name-only origin/main...HEAD` lists exactly: `IntentSurface.tsx`, Files A and B, this prompt, `PROGRESS.md`, `DECISIONS.md` and the files `gen_ad_ledger.py` rewrites.
3. M1's commands give the stated results. On the final candidate, the whole UI suite and `npx tsc -b` exit 0.
4. The campaign of record shows every row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1090 -- " DECISIONS.md` prints 1.
6. This change's broad gate is green with a receipt on its final candidate; label `bf-1090`, or the batch's label.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- **External:** none sought. This reuses ProbOS's existing capture-scope mechanism (Internal, below). `docs/research/reference-projects.md`, Speech and voice (interval 180 days): every row was reviewed on or after 2026-11-29, so nothing is overdue as of 2026-12-19.
- **Internal:** #1367 added capture scopes for per-owner isolation (`a82760764`, "isolate avatar and microphone ownership"). The press-to-talk capture already uses one (`ProfileChatTab.tsx:3284`, `:3323`). **Adopted:** this change moves one more consumer onto that mechanism.
- **Blind spots settled:**
  1. Both arm orders (S1, S2).
  2. The reverse direction (S2).
  3. Empty and partial transcripts on a scope (section 2, item 4).
  4. Worker failure (section 8).
  5. Cross-talk, recorded as F249.

## 15. Verified Against Codebase (2026-12-19, base `origin/main` `cf1ffd30b`)

```
IntentSurface.tsx:12-14   armTransformersStt as armWhisperStt, onTransformersTranscript as onTranscript, onTransformersTranscribing as onTranscribing
IntentSurface.tsx:304-305 if (!sttEnabled || !wakeWordEnabled) return; / const unarm = armWhisperStt();
IntentSurface.tsx:306-318 onTranscript(...) setInput/requestSubmit; onTranscribing(... setSttTranscribing(active) ...)
IntentSurface.tsx:322,324 try { unarm(); } ... / }, [sttEnabled, wakeWordEnabled]);
IntentSurface.tsx:983     data-testid="stt-transcript-preview"
transformersStt.ts:122    export type TransformersCaptureScope = symbol;
transformersStt.ts:303-334 _cancelCapture; :315-327 scoped registrations released
transformersStt.ts:595-601 eligible: registration.scope === owner.scope && (owner.scope === undefined || registration.owner === owner)
transformersStt.ts:793-794 scoped drops partials; empty text skipped for legacy only
transformersStt.ts:844,873 legacy return is disarmTransformersStt; scoped return cancels its owner only
transformersStt.ts:882-885 disarmTransformersStt cancels the legacy owner
conversationController.ts:332 live: () => _owns(owner) && _whisperUnsubArmed !== null && !_sttCaptureLost
conversationController.ts:395 _whisperUnsubArmed = armWhisperStt();
conversationController.ts:428-429 error status sets _sttCaptureLost
conversationController.ts:453-468 _restartCapture; :792-799 teardown disarm
ProfileChatTab.tsx:3238  if (openMic !== null && ((openMic.live() && !afterStop) || openMic.restart())) return;
App.tsx:130,135          <IntentSurface /> / <AgentProfilePanel />
wakeWord.ts:367          priority: PRIORITY_WAKE_WORD
speechRecognitionArbiter.ts:134 export function _resetForTests
conversationController.ts:76,293,307,700,827 OpenMicCapture, getConversationState, armConversationMode, disarmConversationMode, _resetConversationControllerForTests
IntentSurface.audioRender.test.tsx:117 expect(capture.armSpy).toHaveBeenCalledWith();
conversationSttRecovery.bf1029s3.test.ts:2-3,106 the F248 wording
ProfileChatTab.pressStop.bf1025s2a.test.tsx:704 'P10 a press after a speech-worker failure restarts the open mic ...'
```

### Absence Verified (2026-12-19)

```
C1 CLAIM: after E1 the legacy domain's production arms are the controller's alone
   RUN:   Grep "armTransformersStt|disarmTransformersStt|terminateTransformersStt" ui/src, tests excluded
   FOUND: conversationController.ts:54,55; transformersStt.ts (definitions); useMeetingMic.ts:21,22,69,70;
          IntentSurface.tsx:12 (call :305, scoped by E1); ProfileChatTab.tsx:40 (one call, :3323, scoped)
C2 CLAIM: useMeetingMic has no production caller
   RUN:   Grep "useMeetingMic" ui/src, tests excluded
   FOUND: useMeetingMic.ts; ProfileChatTab.tsx:2647 (comment: removed); MeetingMicButton.tsx:2 (comment)
C3 CLAIM: File A is the IntentSurface test that enables offline STT
   RUN:   Grep "offline_stt_enabled: true" ui/src
   FOUND: CameraLiveIndicator.bf1011.test.tsx (does not render IntentSurface), IntentSurface.audioRender.test.tsx
C4 CLAIM: no source-scan pin of IntentSurface.tsx, and no `scope` identifier in it before E1
   RUN:   Grep "IntentSurface(\.tsx)?\?raw|armWhisperStt\(\)" ui/src; Grep "\bscope\b" IntentSurface.tsx
   FOUND: no ?raw hit; armWhisperStt() in IntentSurface.tsx only at :305; no `scope`
C5 CLAIM: _sttCaptureLost is set true only on an error status
   RUN:   Grep "_sttCaptureLost" conversationController.ts
   FOUND: :166 decl, :332 read, :429 = true (inside state === 'error'), :432-433, :812 = false
C6 CLAIM: BF-1090 is unused
   RUN:   git log --all --format=%s -i --grep="BF-109[0-9]"; gh issue list --state all --search "BF-1090 in:title"; Glob prompts/bf-109*
   FOUND: nothing in all three
```

## Build notes

Written at M3 on 2026-12-19 from the tree at `b71f1f86a` (branch `fix/bf-1090-main-chat-stt-scope-20261219`), the Builders' reports and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's, stated there once; the figures below are measurements, each labelled with its command and tree.

### What was built

| Commit | What it is | Tree | `ui` tree |
|---|---|---|---|
| `0cd63916d8db38d9b0bb989b5ebb70f71577133a` | this prompt: the Architect's draft (`Drafted by: claude-architect`, a read-only consult of 2026-12-19, 14:38Z to 14:53Z, against `origin/main` `cf1ffd30b`; `Design: revised`), copied byte for byte by the orchestrator's extraction script (`extract_architect_prompt.py`, not in the repository) | `79c6560a7338994ab495cacfc0e929dad2c370ad` | `19ca3b47e1ce7a9a818d4d4bd68df0eb4e0a1d81` |
| `4b57db73baf4e6acab3741c8b368a17348983eca` | M1 (Builder `bf1090-m1`): the tests first (blocks T1 to T5, F1 and F2), then the production block E1; guarded runs only | `fa1d0c1f19526eb500c5afe43787f5ecafdaa13b` | `f8699a7de3de02440daf44f3800ae4f515898699` |
| `b99c2dc2b62cbce83f0343ad194c407586bb7300` | the contract's repair of review round 1 (the live check's prerequisite, two case titles, the harness inventory, the recovery wording, one absence claim); no `ui` file changes | `e3befbaa0f658c2400e7bf908bfe0f241db3f6df` | `f8699a7de3de02440daf44f3800ae4f515898699` |
| `0cb593538297e9ca627da052d618c1be12b05f62` | M1b (Builder `bf1090-m1b`): the case ids `U1` and `U2` in the titles of the two edited cases (blocks T2 and T3 as amended) | `114c78c2b57ffa11b32702922f93fcfbdab6ed1d` | `a773589fb7c471050140a1345cc92c9317d392c6` |
| `b71f1f86a384fbe4fc889245dde5a6b75f030f2f` | the merge of `origin/main` (f83a0eaf1), after the pull request #2198 of the batch of #1956 and #2192; clean: this branch had not yet touched `PROGRESS.md`, `DECISIONS.md` or the ledger pair, so none of them conflicted and this change's documents are written on top of main's entries | `06d223487fd79ed68d22c0e738dec3e945f34e99` | `7e2f56ac7f51e055a985c141b4d1fc93bbc657f9` |

The table is as of the merge `b71f1f86a`. The commits after it: M3 `f19085b2e` (these notes, `PROGRESS.md`, `DECISIONS.md`, the ledger pair), `ea57b9fae` (the documents' repair of review round 2), M1c `357abc6a6` (the header of File B), `7b561cab2` (the review-round-2 section of these notes) and the commit that adds the review-round-3 section and the round-3 repair of the documents.

This change's base is `origin/main` `f83a0eaf1905e4fdd02e941448c0c072e95e04fe`. `git diff --name-status f83a0eaf1 b71f1f86a -- ui`, at `b71f1f86a`:

```
M	ui/src/__tests__/IntentSurface.audioRender.test.tsx
M	ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts
M	ui/src/components/IntentSurface.tsx
```

`git diff --numstat f83a0eaf1 b71f1f86a -- ui`, at `b71f1f86a`:

```
119	7	ui/src/__tests__/IntentSurface.audioRender.test.tsx
5	4	ui/src/__tests__/conversationSttRecovery.bf1029s3.test.ts
7	5	ui/src/components/IntentSurface.tsx
```

The three files are the contract's blocks. The orchestrator's script `check_blocks_bf1090.py` (not in the repository) applied the blocks E1, T1 to T5, F1 and F2 (T2 and T3 as amended by review round 1, so that the two edited cases carry the ids U1 and U2) to the base's files and emitted the expected files, asserting that each SEARCH occurs once; the files of the tree of `0cb593538` have the same sha256 (working-tree line endings): `IntentSurface.tsx` `E55EB50AE599D421ED5D078EA98565F5503C423A92020E1263F361ED494C6AAE`, `IntentSurface.audioRender.test.tsx` `DE7616EE344ADDE6C221288BF449B8AFA8E5212CAC1B3FE8F90F009EDC9B2A05` and `conversationSttRecovery.bf1029s3.test.ts` `790682814977A57BB0983D12D34E34BFE23C83DD1F1FD84BA67202800668B0E3`. Before the two titles of M1b, File A's sha256 was `343C2C6E5292D68988E620EE922F28340202A15CAE5F10635ED4C750989ECFA1` (the tree of `4b57db73b`). After M1c (`357abc6a6`: the header of File B, review round 2 finding 3) File B's sha256 is `E9696F9FE1F3012AD45BB31387F25B767EC5D53CCB4A8986C13910F01891BDED`, equal to the file the script emits from the contract's blocks as amended in `ea57b9fae`; `IntentSurface.tsx` and File A keep the sha256 above.

### Red first (M1)

The Builder's guarded runs (`vitest_guarded.ps1`, one worker; each line is the run's `Tests` line from its log):

| Run (label) | What was run | `Test Files` | `Tests` |
|---|---|---|---|
| `m1-1090-base` | the six files of the contract's section 7 on the unedited tree of `0cd63916d` | 6 passed (6) | 52 passed (52) |
| `m1-1090-red` | File A and File B, the tests applied, E1 not: red are the three variants of U1 (`arm-before-subscribe`, before its title carried the id) (3 in the log), S1 (2), S2 (2) and S3 (1); the other cases pass | 1 failed, 1 passed (2) | 8 failed, 7 passed (15) |
| `m1-1090-green` | the six files with E1 | 6 passed (6) | 57 passed (57) |
| `m1b-1090` | File A with the case ids in the titles of U1 and U2 | 1 passed (1) | 14 passed (14) |

### Campaign of record (M2)

Each run is `tools/run_bf1090_rows.py` (the orchestrator's script, not in the repository) calling the guarded wrapper once on File A with the row's scratch edit applied to `IntentSurface.tsx`, on the tree of `0cb593538`; the files' sha256 before each run are the expected ones above, and each scratch edit was reverted by restoring the file's bytes and comparing the sha256. A kill counts only when it comes from the case the row names.

| Run | Scratch edit | `Tests` line | Cases that failed (named case in bold) |
|---|---|---|---|
| BASE | none (the candidate as built) | 14 passed (14) | none |
| R1 | the main chat arms in the legacy domain again (`armWhisperStt()`) | 10 failed, 4 passed (14) | **S1**, S2, S3, U1, U2 |
| R2 | the main chat subscribes to transcripts in the legacy domain | 8 failed, 6 passed (14) | S2, **S3**, U1, U2 |
| R3 | the main chat subscribes to the transcribing state in the legacy domain | 1 failed, 13 passed (14) | **S3** |

### Review round 1 and its repair

The first review (a fresh `Diff Reviewer` on `gpt-6.1-sol`, the whole candidate at `4b57db73b`, a read-only review that ran no test) returned NOT READY with `Size findings: 0` and the findings 1 to 6; each was confirmed by reading and repaired (the contract's repair is the commit `b99c2dc2b`, the titles are M1b).

| Finding | Priority | What it was | Resolution |
|---|---|---|---|
| 1 | P2 | The live check omitted the prerequisite that the browser's audio loop runs (it starts only when `perception.vad_engagement_enabled` is true) | Section 12's live check states it and asks for one spoken test before the toggle |
| 2 | P3 | The titles of the two edited cases U1 and U2 lacked their case ids | Blocks T2 and T3 and File A carry `U1 ` and `U2 ` (M1b) |
| 3 | P3 | The M1 commit message says that every listed failure follows its premise assertion, while the three runs of U1 fail at their first assertion | Corrected here, and that commit message is not rewritten: U1 fails the scoped-arm assertion, which has no premise before it; S1 to S3 fail after their setup premises |
| 4 | P3 | The harness inventory ("doubles only at ...") was incomplete | Section 10's property 5 names what `setupCapture` substitutes; File B's header sentence, which had the same inventory, was left for a follow-up in this round and is corrected in round 2 (finding 3 below) |
| 5 | P3 | The main chat's recovery after a speech-worker failure was described as needing a wake-word toggle | The places that said so now say "until its effect runs again (wake-word mode or offline speech-to-text toggled, or the view remounted)" |
| 6 | P3 | "No outside analogue" had no evidence | Section 14 says that the change reuses ProbOS's existing capture-scope mechanism |

### Review round 2 and its repair

The second review (a fresh `Diff Reviewer` on `gpt-6.1-sol`, the delta of the round-1 repair, the merge of `origin/main` and the documents at `f19085b2e`, a read-only review that ran no test) returned NOT READY with `Size findings: 0` and four findings, each confirmed by reading; the repair is in `ea57b9fae` (the documents), M1c `357abc6a6` (the header of File B) and the commit that wrote this section, and review round 3 (below) found three findings in that repair.

| Finding | Priority | What it was | Resolution |
|---|---|---|---|
| 1 | P2 | The live check's spoken test before the toggle started the open mic's release timer, so steps 4 and 5 could test an open mic that had already been released | Steps 3 to 5 of section 12 say that the open mic releases after 30 s of quiet (`cognitive.conversation_silence_timeout_ms`, 30000 in `config/system.yaml:74`), that steps 4 and 5 are done within that time of the agent's last answer, and what to do when "Open mic off" appears |
| 2 | P3 | The `PROGRESS.md` heading said "open mic" within its first 120 characters, which `scripts/gen_ad_ledger.py` reads as the status `allocated-open`; the ledger reported a disagreement with the DECISIONS entry | The heading (section 11 and `PROGRESS.md`) says "conversation capture"; the ledger pair was regenerated, its check exits 0 and the disagreement line is gone from `docs/development/open-ads-report.md` |
| 3 | P3 | Finding 4 of round 1 was not completely repaired: File B's header and block F1 still said the file doubles only the worker, the PCM tap and speech output, and this section said that each finding was repaired | Block F1 and File B's header name the model-health source and the callbacks the file supplies (M1c; part (b) of F246 on #2034 is repaired with it; the first version of this row said part (a), which round 3's finding 2 corrected); the round-1 table's row 4 is corrected |
| 4 | P3 | `PROGRESS.md` said F249 was recorded in section 9, while section 11 said "F249 filed", and the M3 commit message called the entries the Architect's text, pasted | Section 11 and `PROGRESS.md` said that F249 is recorded now and filed on #2034 after the merge, the Architect's ruling of 2026-12-19 at 14:53Z (round 3's finding 3 replaced this by filing F249 at once); the departures below say which entry is pasted and which is expanded |

### Review round 3 and its repair

The third review (a fresh `Diff Reviewer` on `gpt-6.1-sol`, the delta from `f19085b2e` to `7b561cab2`, a read-only review that ran no test) returned NOT READY with `Size findings: 0` and three findings, each confirmed by the orchestrator by reading; the repair is the commit that wrote this section.

| Finding | Priority | What it was | Resolution |
|---|---|---|---|
| 1 | P2 | The live check assumed a release time of 30 s; the HXI accepts any `cognitive.conversation_silence_timeout_ms` from 1000 to 300000 ms (`ProfileChatTab.tsx:150-152`), so a shorter configured time releases before step 5 | Step 3 of section 12 says "the configured quiet time" (30000 in `config/system.yaml`), asks for steps 4 and 5 within it, and says to begin again at step 2 if "Open mic off" appears before step 5 is done |
| 2 | P3 | The repaired sub-item of F246 was named (a); the comment (`#2034` comment 7852763734) assigns (a) to the import comment in `conversationController.ts` and (b) to the header of slice 3's test | The references in section 3, section 11, the round-2 table and the findings recorded, and in `PROGRESS.md`, say (b) (`grep -n F246` on the two files lists them), and the pull request text is to say (b); the messages of `ea57b9fae`, `357abc6a6` and `7b561cab2` say (a), are not rewritten, and this row is the correction |
| 3 | P3 | The words "filed on #2034 at the merge, as this lane files each follow-up" (section 11; `PROGRESS.md` said "is filed on #2034 at the merge") were false (F245, F246 and F248 were filed before their merges) and it justified F249's timing | The sentence is removed; F249 is filed on #2034 now (comment 7872271647, with its duplicate search), and section 9, section 11, `PROGRESS.md` and these notes say "filed" |

### Departures

1. PROMPT's M1 step 1 expects HEAD to be `cf1ffd30b`; the tree's HEAD was the contract's own commit `0cd63916d` on top of it (the Builder's brief said so); no block depends on it.
2. Section 11 item 2 said "F249 filed" in the `PROGRESS.md` entry and put "open mic" in its heading; M3 wrote "recorded in contract section 9" and the first version of the heading (round 2, findings 2 and 4), and round 3 (finding 3) filed F249 on #2034 (comment 7872271647), so section 11 and `PROGRESS.md` now say "filed", the contract's own first wording. The `DECISIONS.md` block is pasted from section 11 item 3 with the date; the `PROGRESS.md` entry is the orchestrator's expansion of section 11 item 2's outline. The M3 commit message, which is not rewritten, calls both pasted.
3. Block F1 was extended in round 2 (finding 3) beyond F248's two recovery comments: File B's header also names the doubles it had omitted, so File B changed by one more comment line than the contract's first version said.

### Findings recorded

1. The focused set of the contract's section 7 passes on the unedited tree and with the production block; the two files of the tests-first run fail exactly in the cases of the red-first table above (the Builder's runs).
2. The whole UI suite and `npx tsc -b` had not been run on this candidate when these notes were written; they run once on the frozen candidate after the review of these documents, and the pull request carries the results.
3. Part (b) of F246 on #2034 (the inventory of doubles in the header of slice 3's test) is repaired by M1c; its part (a), the import comment in `conversationController.ts`, is not changed. F249 (cross-talk while both are on) is filed on #2034 (comment 7872271647).
