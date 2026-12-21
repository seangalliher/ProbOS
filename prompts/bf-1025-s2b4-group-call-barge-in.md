# BF-1025 slice 2b-4 -- speaking over the crew in a group call stops the whole room (#1959)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-19
**Revised by:** claude-architect (Claude Code, Opus 5.5), 2026-12-20, after a pre-build review
**Status:** ready to build after slice 2b-2 merges. Every block is written against tree `692541d98f71651087af72e2defe92ffd613dbcb` (2b-2's frozen candidate merged with `origin/main` `862ea38d3`). If main moves an anchor line, re-anchor mechanically; ask the Architect only if a design point moves.
**Dependencies:** 2b-2 merged. Built in one wave with the #2034 F250/F251/F252 companion slice: one gate, one pull request.
**Estimated tests:** §4.
**Save as:** `prompts/bf-1025-s2b4-group-call-barge-in.md`

## 0. Scope

**In scope (UI only):**
- barge-in in a group call: the speaker stops, the rest of the batch is dropped, and the replies stay as text;
- the episode line's third path, `path=group`;
- the press stop ends a group batch at once as well.

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/` and `desktop/`, and any built `ui/dist`;
- `transformersStt.ts`, `IntentSurface.tsx`, `voice.ts`, `voiceActivity.ts`, `bargeInDetector.ts`, `meetingVoice.ts`, `conversationTuning.ts`;
- the detector's thresholds, `canListen`, `replyActive`, BF-1088's hold, the release time, 2b-1's pause and cue;
- cancelling the server's turns, 2b-3, 2c, 2b-5.

## 1. Problem (anchors in tree `692541d98`)

1. **A group call never listens for barge-in.** The view reports `ttsActive && meetingParticipantIds.length < 2` (`ProfileChatTab.tsx:1383`). In a room of two or more crew members the report is false whatever plays; B6 pins this (`ProfileChatTab.pressStop.bf1025s2a.test.tsx:1288-1298`).
2. **Nothing ends a crew batch at once.**
   - `useMeetingVoice` offers its caller no stop (Absence row 3). A batch settles inside the hook, among other places when a newer batch supersedes it (`useMeetingVoice.ts:132-133`) or the meeting context changes (`:85-91`).
   - The view's group stop, `endGroupSpeech` (`ProfileChatTab.tsx:1736-1742`), bumps an epoch that the batch reads only at its next reply (`:2184-2187`, `:2197`).
   - The sequencer waits for a reply's final `'end'` or its safety timeout, which is at least 20 s (`meetingVoice.ts:78`, `:149`, `:152-153`). After a stop between two sentences no `'end'` comes (BF-918's R32), so the speaker, which is the call's echo gate (`ProfileChatTab.tsx:2479`), stays set until that timeout. This applies to the press too (`:1791-1792`): 2a's deferral (`prompts/bf-1025-s2a-press-stops-speech.md:884`).
3. **The episode line can name only `call` or `chat`** (`conversationController.ts:248`, `:286`).

## 2. Solution (the rule is stated here only; every other mention refers to this section)

1. **The report.** `OpenMicCapture.agentSpeaking(playing: boolean | 'group')`.
   - `'group'` acts exactly like `true` (2b-2's §2.1), except that the detector it attaches logs `path=group`.
   - A detector keeps the path it attached with until it detaches. A report that changes while one listens keeps that detector and its path (S12).
2. **The view's report.** `callSpeech = meetingParticipantIds.length < 2 ? ttsActive : (speakingAgentId != null && 'group')`. It is reported from an effect on that value and, when the call arm starts, through the ref its `onCapture` reads (2b-2's §2.4).
   - A call with one crew member keeps 2b-2's rule.
   - In a group call the report follows the meeting voice's speaker as the view commits it, and ends when the committed speaker becomes null. Among the places the meeting voice clears the speaker: the reply's final `'end'` or `'dropped'`, its safety timeout (`meetingVoice.ts:127`, `:152-153`, `:193`), a newer batch, a context change (`useMeetingVoice.ts:85-91`), or a stop (§2.3, §2.4). Between two replies it clears the speaker (`meetingVoice.ts:193`) and sets the next one after an `await` (`:177`, `:186`); if React commits both in one render, the null is never reported and one detector spans both replies. No count of detectors or episode lines per reply is promised; §12 reads a batch's lines together.
   - The lead's own speech with no crew reply speaking reports nothing in a group call (B6).
3. **The barge-in stop** (`stopSpeechForBargeIn`, which is still the call arm's `onBargeIn`).
   - When `speakingAgentIdRef.current != null` (a crew batch is speaking; only a group send starts one, Absence row 2), it calls `stopMeetingReplies()`, then `endGroupSpeech(<the active thread>)`.
   - In every case it then calls `stopSpeaking()` and `openSpeechGate()`, as in 2b-2.
   - Effects in a group call:
     - the current speaker stops (`stopSpeaking`, `voice.ts:1241-1244`);
     - no later reply of the batch is spoken (the sequencer's `shouldContinue` is false once its batch has settled, `useMeetingVoice.ts:141-148`);
     - every reply of the batch shows as text (`onBatchSettled` is `settleReplyDisplay`, `ProfileChatTab.tsx:2150-2155`, `:2195`);
     - the meeting voice sets its speaker to null at once (`useMeetingVoice.ts:117`), also between two sentences. The echo gate, `speakingAgentIdRef`, follows at the next commit through its mirror effect (`ProfileChatTab.tsx:1374-1376`). `canListen` reads it when a transcript arrives (`conversationController.ts:608-615`), and G4 delivers his words after `voiceFrames`' `act` has committed. A transcript that arrives before that commit is gated as it was a moment before the stop (Rejected below: the ref is not cleared in the stop);
     - the "… is speaking" beat clears (G1);
     - an answer to a message sent before the stop that arrives after it is shown as text and not spoken, because of the epoch (G3);
     - his barge-in words go as his next turn under BF-1088's unchanged rules (§0): at once when no turn is pending and no speech is held, and the answer to them is spoken (G1; G4 pins the send); otherwise BF-1088 holds them (`conversationController.ts:617-623`) and sends them at a later look (`:770-778`).
   - In a call with one crew member nothing new runs, because the guard is false: B1–B8 and G5.
4. **The press stop** (`stopSpeechThenPress`). After its `endGroupSpeech`, it calls `stopMeetingReplies()` when `speakingAgentIdRef.current != null`, so the speaker clears at once after a press, also between two sentences, and the echo gate follows at the next commit (§2.3) (G6). Nothing else in 2a's press lifecycle changes.
5. **`useMeetingVoice().stopReplies()`.** It ends the current batch the way a newer batch does (`useMeetingVoice.ts:133`):
   - its `settle` runs: `speakingAgentId` clears, `onBatchSettled` runs once, and `shouldContinue` turns false, so no later reply is spoken or revealed through `onUtteranceEnd`;
   - it does not flush the queue; the device is the caller's (`stopSpeaking`);
   - without a batch it does nothing;
   - it is reference-stable;
   - the next `speakReplies` plays as usual (M1, M2).
6. **The setting.** Unchanged: `bargeInEnabled` false attaches no detector for `'group'` either (S11, G2).
7. **Privacy.** The line adds one enum word, `group`. It holds no agent id (AD-733c-7).

**Rejected:**
- A path field on `ArmOptions`: the arm effect does not re-run when the room changes size (`ProfileChatTab.tsx:2720`).
- Keying the group report on `ttsActive`: BF-300's gate ignores a peer's speech (`:760`).
- A separate "batch active" state: the speaker is already the echo gate.
- Clearing `speakingAgentIdRef` in the stop, ahead of its mirror effect: no case can tell it apart (each T3 step's `act` commits before the next), and it would pass a transcript that reaches `canListen` in the same task as the stop, one the gate held a moment before.
- Flushing inside `stopReplies`: `stopSpeaking` already flushes every queued entry.
- Passing the path to `onBargeIn`: the view's own speaker ref decides, so the controller API stays smaller.
- Stopping only the current speaker: an interruption addresses the room.
- Cancelling the server's turns: server work, and the batch's replies have already arrived (`:2112`).

## 3. The change

### 3.1 `ui/src/audio/useMeetingVoice.ts`

**UMV-E1** (`:54-57`)

SEARCH:
```ts
  /** The agent currently speaking (``null`` between utterances / when idle).
   *  AD-923 presence-indicator seam. */
  speakingAgentId: string | null;
}
```
REPLACE:
```ts
  /** The agent currently speaking (``null`` between utterances / when idle).
   *  AD-923 presence-indicator seam. */
  speakingAgentId: string | null;
  /** BF-1025 S2b-4 (#1959): the Captain spoke over the room. Ends the current batch at once, as a newer batch does:
   *  ``speakingAgentId`` clears, ``onBatchSettled`` runs, and the sequencer speaks no later reply of it and reveals none
   *  through ``onUtteranceEnd``. The utterance now playing is the caller's to stop (``stopSpeaking``). Without a batch
   *  it does nothing. Reference-stable. */
  stopReplies: () => void;
}
```

**UMV-E2** (`:176-182`)

SEARCH:
```ts
    } catch {
      settle();
    }
  }, []);

  return { speakReplies, speakingAgentId };
}
```
REPLACE:
```ts
    } catch {
      settle();
    }
  }, []);

  const stopReplies = useCallback((): void => {
    batchSettledRef.current?.(); // BF-1025 S2b-4: as a newer batch does; settle clears speakingAgentId
  }, []);

  return { speakReplies, speakingAgentId, stopReplies };
}
```

### 3.2 `ui/src/audio/conversationController.ts`

**CC-E1** (`:34-36`)

SEARCH:
```ts
 *   (call path: speech while the agent's turn is pending is held and sent as the next turn; BF-1088)
 *   (call path: while the view reports the reply playing, the AD-760 detector listens; a fire stops the reply; BF-1025 S2b-2)
 *
```
REPLACE:
```ts
 *   (call path: speech while the agent's turn is pending is held and sent as the next turn; BF-1088)
 *   (call path: while the view reports the reply playing, the AD-760 detector listens; a fire stops the reply; BF-1025 S2b-2)
 *   (group call: the same while the view reports a crew reply playing, and the episode line reads path=group; BF-1025 S2b-4)
 *
```

**CC-E2** (`:88-93`)

SEARCH:
```ts
  /** BF-1025 S2b-2 (#1959): the view reports whether the agent's reply is playing. For a call arm (``submitTranscript``
   *  given) that owns the controller, ``true`` attaches the AD-760 detector once the capture is tapped, unless
   *  ``bargeInEnabled`` is false, and ``false`` detaches it. A fire detaches it and calls ``ArmOptions.onBargeIn``; the
   *  next ``true`` attaches it again. Ignored by an arm that does not own the controller and by a 1:1 chat arm, whose
   *  detector follows ``agent_speaking``. */
  agentSpeaking(playing: boolean): void;
```
REPLACE:
```ts
  /** BF-1025 S2b-2 (#1959): the view reports whether the agent's reply is playing. For a call arm (``submitTranscript``
   *  given) that owns the controller, ``true`` attaches the AD-760 detector once the capture is tapped, unless
   *  ``bargeInEnabled`` is false, and ``false`` detaches it. A fire detaches it and calls ``ArmOptions.onBargeIn``; the
   *  next ``true`` attaches it again. Ignored by an arm that does not own the controller and by a 1:1 chat arm, whose
   *  detector follows ``agent_speaking``. BF-1025 S2b-4: ``'group'`` is ``true`` for a crew reply in a group call, and
   *  its episode line reads ``path=group``. A detector keeps the path it attached with until it detaches. */
  agentSpeaking(playing: boolean | 'group'): void;
```

**CC-E3** (`:188-189`)

SEARCH:
```ts
let _bargeInDisarm: (() => void) | null = null;
let _agentPlaying = false; // BF-1025 S2b-2: the call arm's view reports the agent's reply playing (agentSpeaking)
```
REPLACE:
```ts
let _bargeInDisarm: (() => void) | null = null;
let _agentPlaying: boolean | 'group' = false; // BF-1025 S2b-2: the call arm's view reports the agent's reply playing (agentSpeaking); S2b-4: 'group'
```

**CC-E4** (`:246-248`)

SEARCH:
```ts
/** AD-760: attach the detector for this owner unless one listens or ``bargeInEnabled`` is false. ``path`` names the arm
 *  in the episode line: ``chat`` (``agent_speaking``) or ``call`` (BF-1025 S2b-2, ``OpenMicCapture.agentSpeaking``). */
function _attachBargeIn(owner: ControllerOwner, path: 'call' | 'chat', onBargeIn: () => void): boolean {
```
REPLACE:
```ts
/** BF-1025 S2b-4 (#1959): the arm an episode line names. */
type BargeInPath = 'call' | 'chat' | 'group';

/** AD-760: attach the detector for this owner unless one listens or ``bargeInEnabled`` is false. ``path`` names the arm
 *  in the episode line: ``chat`` (``agent_speaking``), ``call`` (BF-1025 S2b-2, ``OpenMicCapture.agentSpeaking``) or
 *  ``group`` (BF-1025 S2b-4, ``agentSpeaking('group')``). */
function _attachBargeIn(owner: ControllerOwner, path: BargeInPath, onBargeIn: () => void): boolean {
```

**CC-E5** (`:285-287`)

SEARCH:
```ts
function _logBargeInEpisode(
  path: 'call' | 'chat',
  episode: BargeInEpisode,
```
REPLACE:
```ts
function _logBargeInEpisode(
  path: BargeInPath,
  episode: BargeInEpisode,
```

**CC-E6** (`:306-308`)

SEARCH:
```ts
/** BF-1025 S2b-2 (#1959): ``OpenMicCapture.agentSpeaking``. */
function _agentSpeaking(owner: ControllerOwner, playing: boolean): void {
  if (!_owns(owner)) return;
```
REPLACE:
```ts
/** BF-1025 S2b-2 (#1959): ``OpenMicCapture.agentSpeaking``. */
function _agentSpeaking(owner: ControllerOwner, playing: boolean | 'group'): void {
  if (!_owns(owner)) return;
```

**CC-E7** (`:318-320`)

SEARCH:
```ts
  if (_agentPlaying && _vadUnsub !== null) {
    _attachBargeIn(owner, 'call', () => _onCallBargeIn(owner));
  } else {
```
REPLACE:
```ts
  if (_agentPlaying && _vadUnsub !== null) {
    _attachBargeIn(owner, _agentPlaying === 'group' ? 'group' : 'call', () => _onCallBargeIn(owner)); // BF-1025 S2b-4
  } else {
```

### 3.3 `ui/src/components/profile/ProfileChatTab.tsx`

**CH-E1** (`:1362-1366`)

SEARCH:
```ts
  const meetingParticipantIds = (workspaceThread?.participants ?? []).filter(
    (id) => id !== 'captain' && agentsMap.get(id)?.isCrew,
  );
  const { speakReplies: speakMeetingReplies, speakingAgentId } = useMeetingVoice({
    meetingActive,
```
REPLACE:
```ts
  const meetingParticipantIds = (workspaceThread?.participants ?? []).filter(
    (id) => id !== 'captain' && agentsMap.get(id)?.isCrew,
  );
  const { speakReplies: speakMeetingReplies, speakingAgentId, stopReplies: stopMeetingReplies } = useMeetingVoice({
    meetingActive,
```

**CH-E2** (`:1380-1388`)

SEARCH:
```ts
  // BF-1025 S2b-2 (#1959): the open mic hears whether this agent's reply plays in a call with one crew member (a group
  // call's speech is 2b-4's; a 1:1 chat arm ignores it). The call arm reads the ref when it starts, so an arm made
  // mid-reply listens too.
  const oneToOneCallSpeech = ttsActive && meetingParticipantIds.length < 2;
  const agentSpeakingRef = useRef(false);
  useEffect(() => {
    agentSpeakingRef.current = oneToOneCallSpeech;
    openMicRef.current?.agentSpeaking(oneToOneCallSpeech);
  }, [oneToOneCallSpeech]);
```
REPLACE:
```ts
  // BF-1025 S2b-2/S2b-4 (#1959): the open mic hears what plays in the call: ``true`` while this agent's reply plays in a
  // call with one crew member (BF-300's gate), ``'group'`` while the meeting voice speaks a crew reply in a group call
  // (its ``speakingAgentId``). A 1:1 chat arm ignores it. The call arm reads the ref when it starts, so an arm made
  // mid-reply listens too.
  const callSpeech: boolean | 'group' = meetingParticipantIds.length < 2 ? ttsActive : speakingAgentId != null && 'group';
  const agentSpeakingRef = useRef<boolean | 'group'>(false);
  useEffect(() => {
    agentSpeakingRef.current = callSpeech;
    openMicRef.current?.agentSpeaking(callSpeech);
  }, [callSpeech]);
```

**CH-E3** (`:1754-1759`)

SEARCH:
```ts
  // BF-1025 S2b-2 (#1959): the open mic's detector heard the Captain over this agent's reply in a 1:1 call. The open
  // mic is already listening and his utterance is in progress, so no press follows and nothing waits for an 'end'.
  const stopSpeechForBargeIn = useCallback((): void => {
    stopSpeaking(); // BF-1025 S2b-2: the reply stops at once; no press follows
    openSpeechGate(); // BF-1025 S2b-2: a stop between two sentences sends no 'end' (R25)
  }, [openSpeechGate]);
```
REPLACE:
```ts
  // BF-1025 S2b-2 (#1959): the open mic's detector heard the Captain over this agent's reply in a 1:1 call, or (S2b-4)
  // over a crew reply in a group call. The open mic is already listening and his utterance is in progress, so no press
  // follows and nothing waits for an 'end'.
  const stopSpeechForBargeIn = useCallback((): void => {
    // BF-1025 S2b-4: a crew batch is speaking (only a group send starts one): the whole room stops.
    if (speakingAgentIdRef.current != null) {
      stopMeetingReplies(); // BF-1025 S2b-4: no later reply is spoken, the replies show as text, the speaker clears
      endGroupSpeech(transcriptOwnerRef.current.threadId); // BF-1025 S2b-4: an earlier send's answer is not spoken; the speaking beat clears
    }
    stopSpeaking(); // BF-1025 S2b-2: the reply stops at once; no press follows
    openSpeechGate(); // BF-1025 S2b-2: a stop between two sentences sends no 'end' (R25)
  }, [openSpeechGate, endGroupSpeech, stopMeetingReplies]);
```

**CH-E4** (`:1791-1793`)

SEARCH:
```ts
    endGroupSpeech(activeThreadId);
    stopSpeaking();
  }, [activeThreadId, endGroupSpeech, openSpeechGate]);
```
REPLACE:
```ts
    endGroupSpeech(activeThreadId);
    if (speakingAgentIdRef.current != null) stopMeetingReplies(); // BF-1025 S2b-4: the batch ends now, also where no 'end' comes (R32)
    stopSpeaking();
  }, [activeThreadId, endGroupSpeech, openSpeechGate, stopMeetingReplies]);
```

## 4. Tests (counts stated here and in §6 only)

| File | Cases | Red on the base, and why | Green on the base (guards) |
|---|---|---|---|
| T1 `ui/src/audio/__tests__/useMeetingVoice.test.tsx` | M1, M2 | M1, M2: `stopReplies` does not exist (TypeError) | none |
| T2 `ui/src/audio/__tests__/conversationController.bargeIn.bf1025s2b2.test.ts` | S10, S11, S12 | S10, S12: `'group'` attaches with `path=call` | S11 (the flag check is shared) |
| T3 `ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx` | G1–G6; B6 retitled | G1, G3, G4, G6: a group call attaches no detector. Row V7 (§6) shows that G6 pins the press | G2 (nothing listens on the base either), G5 (the base's 1:1 stop has no group half), B6 |

- Totals: 11 new cases, 11 runs. 8 are red on the base (M1, M2, S10, S12, G1, G3, G4, G6); 3 are green (S11, G2, G5).
- B6 changes its title and comment only. Its premise and assertions stay; it now guards that a group call's report ignores `ttsActive`.
- Existing guards: B1–B8 and P1–P16 (the 1:1 path and the press), S1–S9, and the `useMeetingVoice` cases.
- T3-E9 makes the speech double's `start` return the id it minted, and the G cases' `speakResponse` returns it, as production `speakResponse` does with an engine (`voice.ts:401`, `:432`). The real sequencer therefore matches terminal events by utterance id (`meetingVoice.ts:138-140`, `:157`), not by agent. No case's expected result changes. With the premise that 'First reply.' is the first `start` after `speech.reset()`, it is minted id 1. G1 and G3: the stop emits `end` with id 1 and `final: true`, which ends the wait. G1: the answer 'Host answer.' is minted id 2. G4 and G6: `sentenceEnds` emits id 1 with `final: false`, which the sequencer ignores (`meetingVoice.ts:149`), and the stop then emits nothing. G2 never stops. G5 and the B cases reach `start` only through `agentSpeaks` (`:429`, its one caller), which discards the return value.

**T1-E1** (`useMeetingVoice.test.tsx:331-336`)

SEARCH:
```ts
    unmount();
    expect(flushSpeechQueue).not.toHaveBeenCalled();
  });
});

describe('useMeetingVoice source hygiene', () => {
```
REPLACE:
```ts
    unmount();
    expect(flushSpeechQueue).not.toHaveBeenCalled();
  });
});

describe('BF-1025 S2b-4 (#1959): stopReplies', () => {
  // M1: a two-reply batch whose first reply is speaking; the Captain spoke over the room.
  it('M1 stopReplies ends the batch at once: no speaker, settled once, and nothing later of it is spoken or revealed', async () => {
    const batch = pendingBatch();
    mocks.speakRepliesSequentially.mockReturnValueOnce(batch.promise);
    useStore.setState({ callAudioEnabled: true });
    const { result, unmount } = renderHook(() => useMeetingVoice({ meetingActive: true, owner: 'surface' }));
    const onBatchSettled = vi.fn();
    const onUtteranceStart = vi.fn();
    const onUtteranceEnd = vi.fn();
    const replies = [reply('first'), reply('second')];
    act(() => { result.current.speakReplies(replies, { onBatchSettled, onUtteranceStart, onUtteranceEnd }); });
    const deps = mocks.speakRepliesSequentially.mock.calls[0][1];
    act(() => { deps.onSpeakingChange('first'); deps.onUtteranceStart(replies[0]); });
    expect(result.current.speakingAgentId).toBe('first');
    expect(deps.shouldContinue()).toBe(true);

    act(() => { result.current.stopReplies(); });
    expect({
      speaking: result.current.speakingAgentId,
      settled: onBatchSettled.mock.calls.length,
      continues: deps.shouldContinue(),
      flushes: vi.mocked(flushSpeechQueue).mock.calls.length,
    }).toEqual({ speaking: null, settled: 1, continues: false, flushes: 0 });

    await act(async () => {
      deps.onSpeakingChange('second');
      deps.onUtteranceStart(replies[1]);
      deps.onUtteranceEnd(replies[0]);
      batch.resolve();
    });
    expect({
      speaking: result.current.speakingAgentId,
      starts: onUtteranceStart.mock.calls.length,
      ends: onUtteranceEnd.mock.calls.length,
      settled: onBatchSettled.mock.calls.length,
    }).toEqual({ speaking: null, starts: 1, ends: 0, settled: 1 });
    unmount();
    expect(onBatchSettled).toHaveBeenCalledTimes(1);
  });

  // M2: no batch is speaking; a batch starts after the stop.
  it('M2 stopReplies without a batch does nothing, and the next batch plays as usual', () => {
    useStore.setState({ callAudioEnabled: true });
    const { result } = renderHook(() => useMeetingVoice({ meetingActive: true, owner: 'surface' }));
    const stopReplies = result.current.stopReplies;
    act(() => { stopReplies(); });
    expect({ speaking: result.current.speakingAgentId, flushes: vi.mocked(flushSpeechQueue).mock.calls.length })
      .toEqual({ speaking: null, flushes: 0 });

    const onBatchSettled = vi.fn();
    act(() => { result.current.speakReplies([reply('next')], { onBatchSettled }); });
    const deps = mocks.speakRepliesSequentially.mock.calls[0][1];
    act(() => { deps.onSpeakingChange('next'); });
    expect({
      speaking: result.current.speakingAgentId,
      continues: deps.shouldContinue(),
      settled: onBatchSettled.mock.calls.length,
      stable: result.current.stopReplies === stopReplies,
    }).toEqual({ speaking: 'next', continues: true, settled: 0, stable: true });
  });
});

describe('useMeetingVoice source hygiene', () => {
```

**T2-E1** (`conversationController.bargeIn.bf1025s2b2.test.ts:4-6`)

SEARCH:
```ts
 * calls ``ArmOptions.onBargeIn`` without restarting the capture. Each detach logs one ``BF-1025 barge-in`` line of
 * numbers.
 *
```
REPLACE:
```ts
 * calls ``ArmOptions.onBargeIn`` without restarting the capture. Each detach logs one ``BF-1025 barge-in`` line of
 * numbers.
 *
 * BF-1025 slice 2b-4: the S10 to S12 cases report a crew reply in a group call (``agentSpeaking('group')``).
 *
```

**T2-E2** (`:294-301`)

SEARCH:
```ts
    call.capture().agentSpeaking(true);
    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    call.capture().agentSpeaking(false);
    expect(_taps.size).toBe(1);
    expect(bargeInLines()).toHaveLength(1);
  });
});
```
REPLACE:
```ts
    call.capture().agentSpeaking(true);
    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    call.capture().agentSpeaking(false);
    expect(_taps.size).toBe(1);
    expect(bargeInLines()).toHaveLength(1);
  });
});

describe('BF-1025 S2b-4 (#1959): agentSpeaking(\'group\')', () => {
  const GROUP_FIRED_LINE = FIRED_LINE.replace('path=call', 'path=group');

  // S10: a call arm, listening; the view reports a crew reply playing in a group call; then frames over the floor.
  it('S10 a group report attaches the detector, and a fire calls onBargeIn once and logs path=group', () => {
    const call = armCall();
    expect(getConversationState()).toBe('listening');
    expect(_taps.size).toBe(1);

    call.capture().agentSpeaking('group');
    expect(_taps.size).toBe(2);
    frames(8, LOUD, 0.95);
    expect({
      bargeIns: call.bargeIns(),
      taps: _taps.size,
      state: getConversationState(),
      sttArms: _stt.arms,
      sttDisarms: _stt.disarms,
      lines: bargeInLines(),
    }).toEqual({ bargeIns: 1, taps: 1, state: 'listening', sttArms: 1, sttDisarms: 0, lines: [GROUP_FIRED_LINE] });
  });

  // S11: a call arm with bargeInEnabled false; a group report, frames over the floor, then false.
  it('S11 with bargeInEnabled false a group report attaches no detector and logs nothing', () => {
    const call = armCall({ bargeInEnabled: false });
    expect(getConversationState()).toBe('listening');
    call.capture().agentSpeaking('group');
    expect(_taps.size).toBe(1);
    frames(8, LOUD, 0.95);
    call.capture().agentSpeaking(false);
    expect({ bargeIns: call.bargeIns(), lines: bargeInLines() }).toEqual({ bargeIns: 0, lines: [] });
  });

  // S12: a call arm; a group report attaches the detector, then a 1:1 report comes while it listens, then false.
  it('S12 a report that changes while the detector listens keeps it, and the episode keeps the path it attached with', () => {
    const call = armCall();
    call.capture().agentSpeaking('group');
    expect(_taps.size).toBe(2);
    call.capture().agentSpeaking(true);
    expect(_taps.size).toBe(2);
    call.capture().agentSpeaking(false);
    expect(_taps.size).toBe(1);
    expect(bargeInLines()).toHaveLength(1);
    expect(bargeInLines()[0]).toMatch(/^BF-1025 barge-in path=group outcome=missed frames=0 /);
  });
});
```

**T3-E1** (`ProfileChatTab.pressStop.bf1025s2a.test.tsx:11-13`)

SEARCH:
```ts
 *  BF-1025 slice 2b-2: the B cases (barge-in in a 1:1 call) send frames with a Silero score to every subscriber of the
 *  same mock, the real AD-760 detector among them.
 */
```
REPLACE:
```ts
 *  BF-1025 slice 2b-2: the B cases (barge-in in a 1:1 call) send frames with a Silero score to every subscriber of the
 *  same mock, the real AD-760 detector among them.
 *
 *  BF-1025 slice 2b-4: the G cases (barge-in in a group call) run the real meeting voice (`meeting.real`) over the
 *  same speech bus, so its sequencer speaks each reply through `speakResponse` and waits for that reply's `'end'`.
 */
```

**T3-E2** (`:145-149`)

SEARCH:
```ts
});

const meeting = vi.hoisted(() => ({ speaking: null as string | null }));

/** The voice-activity tap: it keeps its subscribers, so a case can reach the open mic's handler. */
```
REPLACE:
```ts
});

/** The meeting voice: the stand-in's speaker, or `real` for the real hook (a G case sets it before it mounts). */
const meeting = vi.hoisted(() => ({ speaking: null as string | null, real: false }));

/** The voice-activity tap: it keeps its subscribers, so a case can reach the open mic's handler. */
```

**T3-E3** (`:167-169`)

SEARCH:
```ts
  stopListening: vi.fn(),
  speakMeetingReplies: vi.fn(),
  startCameraStream: vi.fn(async () => undefined),
```
REPLACE:
```ts
  stopListening: vi.fn(),
  speakMeetingReplies: vi.fn(),
  stopMeetingReplies: vi.fn<() => void>(),
  startCameraStream: vi.fn(async () => undefined),
```

**T3-E4** (`:202-208`)

SEARCH:
```ts
vi.mock('../../../audio/useMeetingVoice', () => ({
  // Like the real hook, no crew member speaks outside an active meeting (useMeetingVoice.ts:121-124 settles such a batch at once).
  useMeetingVoice: (opts: { meetingActive: boolean }) => ({
    speakReplies: mocks.speakMeetingReplies,
    speakingAgentId: opts.meetingActive ? meeting.speaking : null,
  }),
}));
```
REPLACE:
```ts
vi.mock('../../../audio/useMeetingVoice', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../../audio/useMeetingVoice')>();
  return {
    // A G case sets `meeting.real` before it mounts and never while mounted, so each view calls one hook throughout.
    useMeetingVoice: (opts: Parameters<typeof actual.useMeetingVoice>[0]) => (meeting.real
      ? actual.useMeetingVoice(opts)
      // Like the real hook, no crew member speaks outside an active meeting (useMeetingVoice.ts:126-129 settles such a batch at once).
      : {
        speakReplies: mocks.speakMeetingReplies,
        speakingAgentId: opts.meetingActive ? meeting.speaking : null,
        stopReplies: mocks.stopMeetingReplies,
      }),
  };
});
```
*Reading for the Builder:* after UMV-E1, `rg -n "if \(!mountedRef.current \|\| !meetingActiveRef.current\)" ui/src/audio/useMeetingVoice.ts` must print `126:`. If it prints another number, put that number and the three lines after it into this comment, and record the change.

**T3-E5** (`:510-512`)

SEARCH:
```ts
  speech.reset();
  meeting.speaking = null;
  pcm.handlers.clear();
```
REPLACE:
```ts
  speech.reset();
  meeting.speaking = null;
  meeting.real = false;
  pcm.handlers.clear();
```

**T3-E6** (`:1168-1200`; moves the B cases' helpers to module scope so that the G cases share them)

SEARCH:
```ts
describe('BF-1025 S2b-2 barge-in in a 1:1 call', () => {
  /** About -20 dBFS: over the default -45 dB floor. */
  const LOUD = new Float32Array(480).fill(0.1);
  /** About -60 dBFS: under the floor. */
  const QUIET = new Float32Array(480).fill(0.001);
  let logged: string[] = [];

  /** Frames from the voice-activity loop, sent to every tap subscriber with their Silero score. */
  function voiceFrames(count: number, frame: Float32Array, score: number): void {
    act(() => {
      for (let i = 0; i < count; i += 1) {
        for (const handler of [...pcm.handlers]) handler.onFrame?.(frame, 16000, score);
      }
    });
  }

  const bargeInLines = (): string[] => logged.filter((line) => line.startsWith('BF-1025 barge-in '));

  /** A live group call of the lead and a peer, in conversation mode; startup settled. */
  async function mountGroupCallConversation(): Promise<void> {
    seed(mkThread(GROUP, ['captain', AGENT_ID, PEER_ID], true), { tts: false, callAudio: true, conversation: true });
    await renderProfileChat({ agentId: AGENT_ID, threadId: GROUP });
    await act(async () => { await flush(); });
  }

  beforeEach(() => {
    logged = [];
    vi.spyOn(console, 'info').mockImplementation((...args: unknown[]) => { logged.push(String(args[0])); });
  });

  afterEach(() => {
    vi.mocked(console.info).mockRestore();
  });
```
REPLACE:
```ts
/** About -20 dBFS: over the default -45 dB floor. */
const LOUD = new Float32Array(480).fill(0.1);
/** About -60 dBFS: under the floor. */
const QUIET = new Float32Array(480).fill(0.001);
/** The console.info lines of the B and G cases; each of their describes spies on it (`spyOnInfo`). */
let logged: string[] = [];

/** Frames from the voice-activity loop, sent to every tap subscriber with their Silero score. */
function voiceFrames(count: number, frame: Float32Array, score: number): void {
  act(() => {
    for (let i = 0; i < count; i += 1) {
      for (const handler of [...pcm.handlers]) handler.onFrame?.(frame, 16000, score);
    }
  });
}

const bargeInLines = (): string[] => logged.filter((line) => line.startsWith('BF-1025 barge-in '));

/** A live group call of the lead and a peer, in conversation mode; startup settled. */
async function mountGroupCallConversation(): Promise<void> {
  seed(mkThread(GROUP, ['captain', AGENT_ID, PEER_ID], true), { tts: false, callAudio: true, conversation: true });
  await renderProfileChat({ agentId: AGENT_ID, threadId: GROUP });
  await act(async () => { await flush(); });
}

function spyOnInfo(): void {
  logged = [];
  vi.spyOn(console, 'info').mockImplementation((...args: unknown[]) => { logged.push(String(args[0])); });
}

describe('BF-1025 S2b-2 barge-in in a 1:1 call', () => {
  beforeEach(spyOnInfo);

  afterEach(() => {
    vi.mocked(console.info).mockRestore();
  });
```

**T3-E7** (`:1287-1288`)

SEARCH:
```ts
  // B6: a group call of the lead and a peer in conversation mode; the lead's speech plays, then ends.
  it('B6 a group call attaches no detector: speech over the lead stops nothing', async () => {
```
REPLACE:
```ts
  // B6: a group call of the lead and a peer in conversation mode; the lead's speech plays with no crew reply speaking, then ends.
  it('B6 in a group call the lead\'s speech with no crew reply speaking attaches no detector: speech over it stops nothing', async () => {
```

**T3-E8** (`:1330-1335`)

SEARCH:
```ts
      const chatLines = bargeInLines()
        .filter((line) => line.startsWith('BF-1025 barge-in path=chat outcome=missed frames=0 '));
      expect(chatLines).toHaveLength(episodes);
    },
  );
});
```
REPLACE:
```ts
      const chatLines = bargeInLines()
        .filter((line) => line.startsWith('BF-1025 barge-in path=chat outcome=missed frames=0 '));
      expect(chatLines).toHaveLength(episodes);
    },
  );
});

describe('BF-1025 S2b-4 barge-in in a group call', () => {
  const FIRST: GroupReply = { agent_id: PEER_ID, callsign: 'Peer', text: 'First reply.' };
  const SECOND: GroupReply = { agent_id: AGENT_ID, callsign: 'Host', text: 'Second reply.' };

  /** The agent replies the group thread shows, sorted. */
  const shownReplies = (): string[] => (useStore.getState().threadMessages.get(GROUP) ?? [])
    .filter((message) => message.role === 'agent')
    .map((message) => message.text)
    .sort();

  /** The texts the meeting voice has asked to speak, in order. */
  const spokenTexts = (): string[] => mocks.speakResponse.mock.calls.map((call) => String(call[0]));

  const groupPosts = (): unknown[] => postsTo(`/api/threads/${GROUP}/messages`).map((body) => body.body);

  /** A group call in conversation mode with the real meeting voice; a typed message's two-reply batch starts with the
   *  peer speaking. Returns the tap count before the batch. */
  async function groupBatchPlays(): Promise<number> {
    meeting.real = true;
    mocks.speakResponse.mockImplementation((_text: string, _profile: unknown, agentId: string) => speech.start(agentId));
    groupReplies = [FIRST, SECOND];
    await mountGroupCallConversation();
    expect(getConversationState()).toBe('listening');
    const taps = pcm.handlers.size;
    sendTyped('Crew report');
    await act(async () => { await flush(); });
    await act(async () => { await flush(); });
    expect({ spoken: spokenTexts(), playing: speech.isPlaying(), shown: shownReplies() })
      .toEqual({ spoken: ['First reply.'], playing: true, shown: [] });
    return taps;
  }

  beforeEach(spyOnInfo);

  afterEach(() => {
    vi.mocked(console.info).mockRestore();
  });

  // G1: a group call in conversation mode; the peer speaks the first of two replies and the Captain's utterance has begun.
  it('G1 speaking over a crew reply in a group call stops it at once, speaks no later reply, shows both as text and sends his words', async () => {
    const taps = await groupBatchPlays();
    expect(pcm.handlers.size).toBe(taps + 1);
    expect(useStore.getState().typingAgent).toEqual({ threadId: GROUP, agentId: PEER_ID, callsign: 'Peer', verb: 'speaking' });
    heard('Wait, everyone.');

    voiceFrames(8, LOUD, 0.95);
    expect({
      stops: mocks.stopSpeaking.mock.calls.length,
      taps: pcm.handlers.size,
      typingAgent: useStore.getState().typingAgent,
      shown: shownReplies(),
      arms: legacyArms(),
      disarms: legacyDisarms(),
      jobs: legacyJobs(),
    }).toEqual({ stops: 1, taps, typingAgent: null, shown: ['First reply.', 'Second reply.'], arms: 1, disarms: 0, jobs: 1 });
    expect(bargeInLines()).toHaveLength(1);
    expect(bargeInLines()[0]).toMatch(/^BF-1025 barge-in path=group outcome=fired frames=8 /);

    groupReplies = [{ agent_id: AGENT_ID, callsign: 'Host', text: 'Host answer.' }];
    await transcribe();
    await act(async () => { await flush(); });
    expect(groupPosts()).toEqual(['Crew report', 'Wait, everyone.']);
    expect(spokenTexts()).toEqual(['First reply.', 'Host answer.']);
  });

  // G2: cognitive.conversation_barge_in_enabled false in the config snapshot; a group call's crew reply plays.
  it('G2 with barge-in off in the config, speech over a crew reply stops nothing and no detector listens', async () => {
    useSettingsStore.setState({
      snapshot: { config: { cognitive: { conversation_barge_in_enabled: false } } } as unknown as ConfigSnapshot,
    });
    const taps = await groupBatchPlays();
    expect(pcm.handlers.size).toBe(taps);
    voiceFrames(8, LOUD, 0.95);
    expect({ stops: mocks.stopSpeaking.mock.calls.length, playing: speech.isPlaying(), lines: bargeInLines() })
      .toEqual({ stops: 0, playing: true, lines: [] });
  });

  // G3: a crew reply plays; the Captain types a second message whose answer is held; he speaks over the reply; then the answer arrives.
  it('G3 an answer to a message sent before a barge-in that arrives after it is shown as text and not spoken', async () => {
    await groupBatchPlays();
    const answer = vi.mocked(global.fetch).getMockImplementation();
    const held: Array<() => void> = [];
    vi.mocked(global.fetch).mockImplementation((input, init) => {
      const reply = answer!(input, init);
      if (String(input) !== `/api/threads/${GROUP}/messages` || init?.method !== 'POST') return reply;
      return new Promise<Response>((resolve) => { held.push(() => { void reply.then(resolve); }); });
    });
    groupReplies = [{ agent_id: PEER_ID, callsign: 'Peer', text: 'Late reply.' }];
    sendTyped('One more thing');
    await act(async () => { await flush(); });
    expect(held).toHaveLength(1);

    voiceFrames(8, LOUD, 0.95);
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);
    await act(async () => { held[0](); await flush(); });
    await act(async () => { await flush(); });
    expect({ spoken: spokenTexts(), shown: shownReplies() })
      .toEqual({ spoken: ['First reply.'], shown: ['First reply.', 'Late reply.', 'Second reply.'] });
  });

  // G4: the peer's reply is between two sentences, where no 'end' follows a stop (BF-918's R32); the Captain speaks.
  it('G4 a barge-in between two sentences of a crew reply clears the speaker at once, and his words go', async () => {
    const taps = await groupBatchPlays();
    sentenceEnds(PEER_ID);
    expect(speech.isPlaying()).toBe(false);
    expect(pcm.handlers.size).toBe(taps + 1);
    voiceFrames(8, LOUD, 0.95);
    expect(mocks.stopSpeaking).toHaveBeenCalledTimes(1);
    await captainSays('Hold on.');
    expect(groupPosts()).toEqual(['Crew report', 'Hold on.']);
  });

  // G5: a 1:1 call in conversation mode; the thread shows a beat and the agent's reply plays; the Captain speaks over it.
  it('G5 a barge-in in a 1:1 call ends no crew batch and leaves the thread\'s beat', async () => {
    await mountDm(true, true);
    const beat = { threadId: DM, agentId: AGENT_ID, callsign: 'Host', verb: 'thinking' as const };
    act(() => { useStore.getState().setTypingAgent(beat); });
    agentSpeaks(AGENT_ID);
    expect(muted()).toBe(true);
    expect(useStore.getState().typingAgent).toEqual(beat);
    voiceFrames(8, LOUD, 0.95);
    expect({
      stops: mocks.stopSpeaking.mock.calls.length,
      batchStops: mocks.stopMeetingReplies.mock.calls.length,
      typingAgent: useStore.getState().typingAgent,
    }).toEqual({ stops: 1, batchStops: 0, typingAgent: beat });
  });

  // G6: a group call in conversation mode; the peer's reply is between two sentences (R32); the Captain presses, then speaks.
  it('G6 a press between two sentences of a crew reply clears the speaker, and his words go after the press', async () => {
    const taps = await groupBatchPlays();
    sentenceEnds(PEER_ID);
    expect(pcm.handlers.size).toBe(taps + 1);
    pressMic();
    await advance(500);
    await captainSays('Hold on.');
    expect(groupPosts()).toEqual(['Crew report', 'Hold on.']);
  });
});
```

**T3-E9** (`:120-124`; listed last, though its anchor lies between T3-E1's and T3-E2's)

SEARCH:
```ts
    start(agentId: string): void {
      utterances += 1;
      playing.set(agentId, utterances);
      emit({ type: 'start', agent_id: agentId, utterance_id: utterances });
    },
```
REPLACE:
```ts
    start(agentId: string): number {
      utterances += 1;
      playing.set(agentId, utterances);
      emit({ type: 'start', agent_id: agentId, utterance_id: utterances });
      return utterances;
    },
```

## 5. Enumeration (for the reviewer)

- **`agentSpeaking` and `stopReplies` sites:** `rg -c "agentSpeaking\(|stopReplies" ui/src` prints `conversationController.ts:4`, `conversationController.bargeIn.bf1025s2b2.test.ts:17`, `ProfileChatTab.tsx:2`. `stopReplies` appears nowhere on the base.
- **The meeting voice's production users:** `rg -n "useMeetingVoice\(" ui/src -g '!**/__tests__/**'` prints `useMeetingVoice.ts:59` (definition) and `ProfileChatTab.tsx:1365`.
- **Stand-ins for `useMeetingVoice`:** 19 files (Absence row 4). Their `speakingAgentId` is `null` except in T3, so the guarded `stopMeetingReplies()` calls never run in the other 18, whose stand-ins return no `stopReplies`.
- **`?raw` scanners:** Absence row 6.

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:** as 2b-2's §6. Each `old` is one line and `grep -c -F` prints 1 in its file. The baseline passes first. Restore the file after every row. Each row runs only the file of its named case. Record the base tree and each file's sha256; this is the campaign of record.

**Files:** `ctl` = `conversationController.ts`, `umv` = `useMeetingVoice.ts`, `chat` = `ProfileChatTab.tsx`. M cases are in T1, S cases in T2, B, G and P cases in T3.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| C1 | ctl | `    _attachBargeIn(owner, _agentPlaying === 'group' ? 'group' : 'call', () => _onCallBargeIn(owner)); // BF-1025 S2b-4` | `    _attachBargeIn(owner, 'call', () => _onCallBargeIn(owner));` | S10 |
| C2 | ctl | C1's `old` | `    _attachBargeIn(owner, _agentPlaying ? 'group' : 'call', () => _onCallBargeIn(owner));` | S1 |
| U1 | umv | `    batchSettledRef.current?.(); // BF-1025 S2b-4: as a newer batch does; settle clears speakingAgentId` | (empty) | M1 |
| V1 | chat | `  const callSpeech: boolean \| 'group' = meetingParticipantIds.length < 2 ? ttsActive : speakingAgentId != null && 'group';` | `  const callSpeech: boolean \| 'group' = meetingParticipantIds.length < 2 ? ttsActive : false;` | G1 |
| V2 | chat | V1's `old` | `  const callSpeech: boolean \| 'group' = meetingParticipantIds.length < 2 ? ttsActive : ttsActive \|\| (speakingAgentId != null && 'group');` | B6 |
| V3 | chat | `    if (speakingAgentIdRef.current != null) {` | `    if (true) {` | G5 |
| V4 | chat | `      stopMeetingReplies(); // BF-1025 S2b-4: no later reply is spoken, the replies show as text, the speaker clears` | (empty) | G4 |
| V5 | chat | `      endGroupSpeech(transcriptOwnerRef.current.threadId); // BF-1025 S2b-4: an earlier send's answer is not spoken; the speaking beat clears` | (empty) | G1 |
| V6 | chat | `    agentSpeakingRef.current = callSpeech;` | (empty) | B7 |
| V7 | chat | `    if (speakingAgentIdRef.current != null) stopMeetingReplies(); // BF-1025 S2b-4: the batch ends now, also where no 'end' comes (R32)` | (empty) | G6 |
| V8 | chat | `    openMicRef.current?.agentSpeaking(callSpeech);` | (empty) | B1 |

- Totals: 11 rows (2 ctl, 1 umv, 8 chat).
- The `\|` in the table is markdown escaping; the `old` text has a bare `|`.
- 2b-2's rows R16, R39, R40 and R41 named lines that this slice rewrites; C1, V1, V8 and V6 replace them.

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB)

**Run A (audio), 10 files:** `src/audio/__tests__/useMeetingVoice.test.tsx`, `src/audio/__tests__/meetingVoice.test.ts`, `src/audio/__tests__/conversationController.bargeIn.bf1025s2b2.test.ts`, `src/audio/__tests__/conversationController.test.ts`, `src/audio/__tests__/conversationController.capture.bf1025s2a.test.ts`, `src/audio/__tests__/conversationController.group.test.ts`, `src/audio/__tests__/conversationController.heldTurn.bf1088.test.ts`, `src/__tests__/BargeInDetector.test.ts`, `src/__tests__/IntentSurface.audioRender.test.tsx`, `src/components/profile/__tests__/MeetingView.speaking.test.tsx`.

**Run B (view), 12 files:** `src/components/profile/__tests__/ProfileChatTab.{pressStop.bf1025s2a,bf918,bf1088,voicewave,audioControl,bf1027,issue1340.groupUnmount,ad1291.e2e,callGreeting.bf1023}.test.tsx`, `src/__tests__/ProfileChatTab.conversationWiring.test.tsx`, `src/__tests__/ProfileChatTab.bf300.test.tsx`, `src/audio/__tests__/voice.balancedEnd.test.tsx`.

Neither run includes `ConsultedEvidence.test.tsx` or `IntentSurface.bf812.test.tsx`. No `tsc` while a gate runs.

| M | Who | Files | Commands | Records |
|---|---|---|---|---|
| M1 | Builder | T1-E1, T2-E1, T2-E2, T3-E1 to E9 | Apply them on the base; run T1, T2 and T3. §4's red/green table must hold; any departure is a hard stop. | each case's result |
| M2 | Builder | UMV-E1, E2; CC-E1 to E7; CH-E1 to E4 | Do the T3-E4 reading; run Run A, then Run B: all green | each run's counts; sha256 of the 3 production files |
| Campaign | orchestrator | none | §6 | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- **Readings for the Builder:**
  - Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
  - The one reading left to you is T3-E4's line number.
  - If a G case's premise assertion (`groupBatchPlays`) fails because the batch has not started after its two flushes, stop and report it. Do not add waits.
  - No `git stash`; stage by path.
- **Re-runs:** if a production file's sha256 changes after the campaign, rerun only that file's rows.

## 8. What does not change

- The 1:1 call path: its report, its stop (B1–B8, G5) and the press lifecycle apart from §2.4 (P1–P16).
- The chat arm's `agent_speaking` detector.
- The detector, its thresholds and its record (`bargeInDetector.ts`).
- 2b-1's pause: a detector asks for no hangover (2b-2's §8).
- `useMeetingVoice`'s supersede and context-end paths, including the context-end flush (`:85-91`).
- `meetingVoice.ts`, `voice.ts`, `transformersStt.ts`, `IntentSurface.tsx`.

## 9. Follow-ups

**Settled here:** 2b-2's "`useMeetingVoice` needs a batch stop" (`prompts/bf-1025-s2b2-auto-barge-in.md:1772`); 2a's stop between two sentences of a crew reply (`prompts/bf-1025-s2a-press-stops-speech.md:884`, `:928`), for barge-in (G4) and for the press (G6).

**Considered, deferred:**
- Resume after a false interruption: needs pause and resume in `voice.ts`.
- One playback chunk longer than BF-655's 45 s: it ends the 1:1 report (#2034 F251). The group report ends at the sequencer's length-scaled timeout instead (`meetingVoice.ts:92-100`).
- The episode record's missing end reason and timestamp: 2c, 2b-5.
- Cancelling the server's turns on a barge-in: server work.
- Loudspeaker bleed in a group call: the same exposure as in a 1:1 call; the setting turns barge-in off.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1025 slice 2b-4 (#1959), UI only. In a group call in conversation mode, speaking over a crew reply stops the whole room: the speaker, the rest of the batch, and the speaking of a stale answer. The replies stay as text, the episode line reads `path=group`, and a press ends a batch at once too. Contract: `prompts/bf-1025-s2b4-group-call-barge-in.md`, section 2.
>
> **Verify these properties:**
> 1. `agentSpeaking('group')` behaves as `true` except for `path=group`; a detector keeps its attach path; `bargeInEnabled` false attaches nothing (S10–S12).
> 2. The view reports 2b-2's rule with one crew member and the meeting voice's speaker with two or more; the lead's own speech with no crew reply reports nothing in a group call (B6, G1).
> 3. `stopReplies` settles the current batch exactly once, clears the speaker, speaks and reveals nothing later, does not flush, does nothing without a batch, and leaves the next batch working (M1, M2).
> 4. The barge-in stop runs its group half only while a crew batch speaks. The 1:1 call is unchanged (G5, B1–B8).
> 5. After a group stop: every reply shows as text, the beat clears, the meeting voice's speaker clears at once and the echo gate (`speakingAgentIdRef`) at the next commit, even between two sentences (G1, G4); a stale answer is not spoken (G3); his words go as his next turn under BF-1088's unchanged rules (§2.3): at once, and answered aloud, when no turn is pending and no speech is held (G1; G4 pins the send).
> 6. The press ends a batch at once as well (G6); the rest of the press lifecycle holds (P1–P16).
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`; in this order)

**Verify first:** `grep -c -F "### BF-1025 slice 2b-4 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` with M1's results, M2's counts, the campaign of record and any departures.
2. **`PROGRESS.md`:** a new top entry dated with the host's local date: `**BF-1025 slice 2b-4 (<date>), #1959 -- speaking over the crew in a group call stops the whole room; the replies stay as text.**` Bullets:
   - **Cause** (§1);
   - **Change** (§2; rebuild `ui/dist`, no restart);
   - **Tests:** "§4's counts; the mutation campaign of record";
   - **The Captain sees** (§12);
   - **Remaining on #1959** (copy the previous entry's list without 2b-4);
   - the contract path.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1025 slice 2b-4 -- speaking over the crew in a group call stops the whole room (<date>, #1959)
   - **The rule.** In a group call the view tells the open mic when the meeting voice speaks a crew reply (`agentSpeaking('group')`), and the AD-760 detector listens then, with the same thresholds and setting as a 1:1 call. A fire, or a press, ends the crew batch at once: the speaker stops, no later reply is spoken, every reply shows as text, the speaker and the beat clear (so the echo gate opens even between two sentences), and an answer to an earlier send that lands after the stop is shown, not spoken. His words go as his next turn. The episode line reads `path=group`.
   - **Why.** #1959: the Captain could not interrupt a group call, and a stop between two sentences of a crew reply kept the echo gate shut until the reply's timeout.
   - **Not covered.** Resume after a false interruption, cancelling the server's turns, the episode record's end reason (2c, 2b-5).
   - **Rejected.** A path field on the arm (the arm is not re-made when the room changes size); keying the group report on BF-300's gate (it misses a peer's speech); stopping only the current speaker (an interruption addresses the room).
4. **`docs/development/roadmap.md`:** no row.
5. **`docs/research/reference-projects.md`**, Speech and voice: replace the Pipecat row with:
   `| Pipecat (Silero VAD analyzer; interruptions) | 2026-12-19 | checked | BF-1025 S2b-2 (#1959) Prior Art: confidence 0.7, and its advice to profile before changing confidence or volume (absorbed: A1 measures before 2b-3 tunes); BF-1025 S2b-4, prompts/bf-1025-s2b4-group-call-barge-in.md section 14: an interruption discards queued output across the pipeline (absorbed: a barge-in ends the whole crew batch) |`
6. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
7. **One documents commit,** staged by path.
8. **Verify:** `gen_ad_ledger.py --check` exits 0.

## 12. PR text rules and the live check

**Title:** `HXI voice: speaking over the crew in a group call stops the whole room` (no `AD-` or `BF-`, and none of close, fix or resolve).

**Body:**
- UI only; rebuild `ui/dist`, no vessel restart.
- Decided by the Architect: the group report follows the meeting voice's speaker; a stop ends the whole batch and keeps the replies as text; the press gets the same batch stop.
- Review rounds and `Size findings: <n>`; the gate label, its kind and its worker count.
- The live check below.
- `Refs #1959`, with no closing word. It closes no issue.

**Commit messages** end their prose with `Refs #1959`, before the standard trailers. **Pre-push scan:** the scan in `prompts/bf-1025-s2a-press-stops-speech.md` §12, run over the commits, the title and the body, prints nothing.

**The live check (the Captain's actions, after the merge). Fold it into A1 if A1 is still pending; otherwise run it on its own.**

Prerequisites, all of them:
1. In `D:\ProbOS`, pull `main`, run `cd ui; npm run build`, then hard-refresh the HXI (Ctrl+Shift+R). No vessel restart.
2. **The audio loop:** `perception.vad_engagement_enabled` is true in the live configuration. Without it the browser's audio loop never starts (`ui/src/App.tsx:114-124`).
3. **The setting:** `cognitive.conversation_barge_in_enabled` is true (the default). The HXI reads it at each arm.
4. **The local speech model** is loaded (the mic's tooltip shows it ready), as in A1's prerequisite 4. Without it his words are not sent.
5. **A group call:** open a room with at least two crew members (for example Ezri and one more) and press **Start call** in the room header (`GroupChatHeader.tsx:266-269`). Call audio is on, and the call plays in this tab, because only that tab keeps an open mic (`ProfileChatTab.tsx:2450-2456`).
6. **Conversation mode** on the mic: right-click the mic, then pick **Conversation mode**.
7. **Headphones.**
8. **The console:** DevTools (F12), Console, levels including Info, filter text `BF-1025 barge-in`.
9. **Audible crew speech:** with the call started and before step 1, ask the room a one-line question and hear at least one crew member answer aloud in the headphones. If no voice is heard, the steps below say nothing about 2b-4: fix speech output first.

Rules: arm afresh and clear the console before each step, as in A1. Wait until every reply of a step has shown and finished playing before the next step.

Steps:
1. Ask the room: "Each of you, in short sentences, tell me about your department's week, about thirty seconds each." Say nothing until the first crew member speaks. About three seconds into that speech, say "Everyone, wait" without pausing.
   - Expected: the speaker stops within about half a second, and no voice reads any further reply to the first question. Every reply of the room appears as text, and the "… is speaking" label clears. One `path=group outcome=fired` line appears before his message shows. "Everyone, wait" is sent as his message, and the room's answer to it is spoken: a new batch, which can log lines of its own.
   - If only one reply appears as text, the step says nothing about a second speaker: repeat it.
   - Telling the two batches apart (the lines carry no batch id): a voice after the stop that reads one of the replies to the first question, which are on screen as text, is the original batch; a voice that answers "Everyone, wait" is the answer batch.
2. Do step 1 once more.
3. Ask the same question and stay silent until every reply has finished. Expected: no one is cut off, and only `path=group outcome=missed` lines appear.
4. Paste every step's lines on #1959, labelled by step. A batch can log more than one line; read the lines of one batch together.

A result that matches more than one row, or a row and a repeat in the steps, is decided by the Architect from the pasted lines, reading the matching rows together.

| Result | Decision |
|---|---|
| Steps 1 and 2: a stop, no further reply to the first question spoken, those replies as text, one fired `path=group` line before his message, and the answer to "Everyone, wait" spoken; step 3 only missed lines | 2b-4 holds |
| The speaker stopped, but a voice then read a reply to the first question | defect in the batch stop: paste the lines for the Architect |
| No lines at all, though a crew voice was heard | check prerequisites 2, 3, 5 and 6; if they all hold, defect |
| A `path=call` line in the group call | defect in the view's report |
| In step 1 or 2: no stop, first line `path=group outcome=missed` | decided as A1 decides a missed first line, with its procedure (its rows 1 to 6) |
| A fired line in step 3 while he was silent | a false fire: with headphones, 2b-3 with the floor in scope; on loudspeakers, repeat with headphones |
| In step 1 or 2: stopped, but "Everyone, wait" not sent | prerequisite 4; if it holds, defect |
| Replies missing from the thread after a stop | defect |
| A voice answers "Everyone, wait" after the stop | expected: the answer batch, not a defect |
| No crew voice heard in any step | prerequisite 9: the steps say nothing about 2b-4 |

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists `ui/src/audio/useMeetingVoice.ts`, `conversationController.ts`, `ProfileChatTab.tsx`, the three §4 test files, this prompt, `PROGRESS.md`, `DECISIONS.md`, `docs/research/reference-projects.md` and the ledger pair, plus the companion slice's files.
3. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge; report the whole-suite count.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1025 slice 2b-4 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt.
7. The §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [Pipecat interruptions](https://docs.pipecat.ai/pipecat/fundamentals/interruptions) and [system frames](https://docs.pipecat.ai/server/frames/system-frames): an interruption is handled immediately and every processor discards its queued output; the TTS step drops pending output. **Absorbed:** a barge-in ends the whole batch, not only the utterance that is playing.
- LiveKit Agents: reviewed 2026-12-19 for 2b-2; its false-interruption resume stays deferred (§9).
- `docs/research/reference-projects.md` was judged on 2026-12-19. LiveKit and Pipecat were reviewed that day; no Speech and voice row is overdue.
- Internal: AD-921 (the sequencer), AD-922 (the meeting-wide echo gate), AD-923 (the speaker seam), BF-621 (hear then see), BF-918 R32, #1340 (the queue owner), BF-1025 S2a and S2b-2.
- Blind spots settled: the room changing size under an arm (§2.2, S12); a stale answer (G3); the press's R32 (G6); stand-ins without `stopReplies` (§5).

## 15. Verified Against Codebase (2026-12-19, base: `692541d98f71651087af72e2defe92ffd613dbcb` = 2b-2 frozen candidate + `origin/main` `862ea38d3`)

```
rg -n "export interface UseMeetingVoiceResult|speakingAgentId: string \| null;|const genRef|const batchSettledRef|genRef.current \+= 1|batchSettledRef.current\?\.\(\)|const myGen|return \{ speakReplies" ui/src/audio/useMeetingVoice.ts
  48, 56, 72, 73, 86, 88, 132, 133, 181
rg -n "if \(!mountedRef.current \|\| !meetingActiveRef.current\)" ui/src/audio/useMeetingVoice.ts
  121
meetingVoice.ts (Read): 78 floor 20000; 127 'end'|'dropped'; 149 final:false ignored; 152-153 timer; 186 onSpeakingChange(agent); 193 finally null; 199 reveal only when spoken
voice.ts (Read): 625-634 flushSpeechQueue (unstarted only); 1241-1244 stopSpeaking = flush all + stop active
rg -n "agentSpeaking|_agentPlaying|path: 'call' \| 'chat'|_attachBargeIn\(owner, 'call'" ui/src/audio/conversationController.ts
  93, 189, 248, 286, 307, 310, 318, 319, 406, 923
conversationController.ts (Read): 35 header; 251 flag; 291 path field; 303 console.info; 309 chat arm ignores; 524 sync at tap; 897 teardown detach
bargeInDetector.ts (Read): 40-56 BargeInEpisode fields (no timestamp, no end reason); 202-208 one episode at first disarm
rg -n "conversation_barge_in_enabled|PRESS_STOP_SETTLE_MS =|const speakingAgentIdRef|const transcriptOwnerRef|useMeetingVoice\(|oneToOneCallSpeech =|const endGroupSpeech|const openSpeechGate|const stopSpeechForBargeIn|const stopSpeechThenPress|greetTokenRef.current \+= 1|const speechEpoch|const ownsSpeech|speakMeetingReplies\(|onBatchSettled: settleReplyDisplay|canListen: \(\)|onBargeIn: stopSpeechForBargeIn" ui/src/components/profile/ProfileChatTab.tsx
  163, 379, 608, 960, 1365, 1383, 1736, 1746, 1756, 1761, 1956, 2040, 2184, 2194, 2195, 2479, 2496
ProfileChatTab.tsx (Read): 760 BF-300 host filter; 1731 defersToMeetingSequencer; 2039 crewParticipantCount >= 2; 2081 body: text; 2112 per_agent_replies; 2150-2155 settleReplyDisplay; 2444-2465 meeting arm; 2720 arm deps; 3309-3311 press -> stopSpeechThenPress
rg -n "meetingActive \? 'End call' : 'Start call'" ui/src/components/profile/GroupChatHeader.tsx
  267
App.tsx (Read): 114-124 audio loop on perception.vad_engagement_enabled
Re-verified 2026-12-20 for the pre-build repair (Read): ProfileChatTab.tsx 1374-1376 speakingAgentIdRef mirror effect, 2481 replyActive reads sendingRef; conversationController.ts 608-615 canListen read at transcript arrival, 617-623 BF-1088 hold, 692-701 _turnPending, 695 hold bound, 770-778 held text sent at a look; useMeetingVoice.ts 117 settle clears the speaker, 122/129/137/146/175/177 other settle sites; meetingVoice.ts 138-140 id-or-agent match, 157 id set only when speak returns a number, 177 await between 193's clear and 186's set; voice.ts 401 speakResponse returns number | undefined, 404 mint, 432 return id; ProfileChatTab.pressStop.bf1025s2a.test.tsx 120-124 speech.start returns void, 429 its one caller; conversationController.heldTurn.bf1088.test.ts 176, 193 hold cases
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py
  CEILING: AD-1433 (git log --all subjects, prompts/ad-*.md filenames); NEXT: AD-1434 (unused: this is a BF-1025 slice)
```

### Absence Verified (2026-12-19, tree `692541d98`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | No production file imports `useMeetingMic` | `rg -n "from ['\"][./]*(audio/)?useMeetingMic['\"]" ui/src` | `ui/src/audio/__tests__/useMeetingMic.test.tsx:43` | yes |
| 2 | The meeting voice is handed replies at one site, a group send | `rg -n "speakMeetingReplies\(" ui/src/components/profile/ProfileChatTab.tsx` | `:2194`, inside `crewParticipantCount >= 2` (`:2039`) | yes |
| 3 | `useMeetingVoice` has no caller-facing stop | `rg -n -i "stop\|cancel\|barge\|abort\|interrupt\|clear\|flush\|queue" ui/src/audio/useMeetingVoice.ts`; `rg -n "batchSettledRef\.current\?\.\(\)\|genRef\.current \+= 1\|\+\+genRef\.current" ui/src/audio/useMeetingVoice.ts` | `:9`, `:24`, `:25` (comment), `:90`; `:86`, `:88`, `:132`, `:133` | yes |
| 4 | Every `useMeetingVoice` stand-in except T3's returns `speakingAgentId: null` | `rg -n "speakingAgentId: " ui/src -g "*.test.*"` | 19 lines; 18 `null`, and T3 `:206` | yes |
| 5 | No stand-in file other than T3 sends scored frames | `rg -l "onFrame\??\.?\(" ui/src -g "*.test.tsx"`, against `rg -l "vi\.mock\(['\"][./]*(audio/)?useMeetingVoice['\"]" ui/src` | 9 files and 19 files; the only file in both is `ProfileChatTab.pressStop.bf1025s2a.test.tsx` | yes |
| 6 | No `?raw` import that names `ProfileChatTab`, `conversationController` or `useMeetingVoice` matches a changed line | `rg -n "(ProfileChatTab\|conversationController\|useMeetingVoice)(\.tsx?)?\?raw" ui/src` (8 files), then `rg -n "speakMeetingReplies\|speakingAgentId\|stopSpeaking\|oneToOneCallSpeech\|agentSpeaking\|stopSpeechForBargeIn\|endGroupSpeech\|useMeetingVoice\("` over them | audioControl `:27,63,64,973,974,1005,1025,1068`; voicewave `:48,49,60,61`. `:1068`'s regex needs `toggleOutputAudio` within 500 characters before `stopSpeaking`; `toggleOutputAudio` sits at `:1198` and `:3222`, far from the edits near `:1756-1793`. voicewave `:49` (`canListen`) and `:61` (the mirror) are unchanged | yes |
| 7 | Only T3 cites a line of `useMeetingVoice.ts`; nothing cites `ProfileChatTab.tsx` by line | `rg -n "useMeetingVoice\.ts:\d" ui/src`; `rg -n "ProfileChatTab\.tsx:\d" ui/src` | T3 `:203`; nothing | yes |
| 8 | All uses of `oneToOneCallSpeech` and `agentSpeakingRef` | `rg -n "oneToOneCallSpeech\|agentSpeakingRef" ui/src` | `ProfileChatTab.tsx:1383,1384,1386,1387,1388,2464` | yes |
| 9 | No stand-in for the controller hands out a capture that calls `agentSpeaking`, apart from T2 | `rg -c "agentSpeaking\(\|stopReplies" ui/src` | `conversationController.ts:4`, T2 `:17`, `ProfileChatTab.tsx:2` | yes |

## Build notes

Written at M3 on 2026-12-20 from the tree at `9bebf20b0` (branch `fix/bf-1025-s2b4-bf-1091-batch-20261220`), the Builders' reports and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's, stated there once; the figures below are measurements, each labelled with its command and tree. This slice was built, reviewed and gated in one wave with BF-1091 (`prompts/bf-1091-gate-ceiling-and-silent-voice-failures.md`), whose Build notes carry the other half.

### What was built

- `73a0b2d94` BF-1025 slice 2b-4: the build prompt (speaking over the crew in a group call stops the whole room)
- `b0fa3cb13` BF-1091: the build prompt (the companion slice's contract)
- `54fa77fce` BF-1025 slice 2b-4, M1: the three test files (red first on the base)
- `cc24fe4a8` BF-1025 slice 2b-4, M2: the production blocks (stopReplies, the group report with its path, and the view's report and stops)
- `538c0a3fc` and `43fb3534d`: BF-1091's C1 (four test files) and C2 (three production files; its Build notes)
- `422848028` BF-1025 slice 2b-4 and BF-1091: the contracts take review round 1's repairs (six pairs of text, no code)
- `c4f20fd07` BF-1025 slice 2b-4: the contract's group-call decision table names the steps its rows apply to (review round 2: R2-2 and one self-audit row)
- `9bebf20b0` Merge origin/main (56a086f07) into the branch of BF-1025 slice 2b-4 and BF-1091 before its broad gate
- the documents commit that carries these Build notes (section 11 of both contracts: the Build notes, PROGRESS, DECISIONS, the reference-projects row and the regenerated ledger pair)

The base of this change is `88898e751` (the merge of slice 2b-2), so the lists below show the wave's files, three of them this slice's alone. `git diff --name-status 88898e751 9bebf20b0 -- ui`, at `9bebf20b0` (the five other files are BF-1091's):

```
M	ui/src/audio/__tests__/conversationController.bargeIn.bf1025s2b2.test.ts
M	ui/src/audio/__tests__/useMeetingVoice.test.tsx
M	ui/src/audio/conversationController.ts
M	ui/src/audio/useMeetingVoice.ts
M	ui/src/components/profile/ProfileChatTab.tsx
M	ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx
```

`git diff --numstat 54fa77fce^ cc24fe4a8 -- ui` (this slice's two commits; `ProfileChatTab.tsx` is also changed by BF-1091's C2 in other lines):

```
49	0	ui/src/audio/__tests__/conversationController.bargeIn.bf1025s2b2.test.ts
63	0	ui/src/audio/__tests__/useMeetingVoice.test.tsx
14	8	ui/src/audio/conversationController.ts
10	1	ui/src/audio/useMeetingVoice.ts
20	12	ui/src/components/profile/ProfileChatTab.tsx
194	37	ui/src/components/profile/__tests__/ProfileChatTab.pressStop.bf1025s2a.test.tsx
```

The six files are the contract's 25 blocks, in two stages. The orchestrator's script `check_blocks_s2b4.py` (not in the repository) dry-applied both contracts' blocks to the base's files in memory (every SEARCH once at its step; every `old` line of section 6 once in the final text; both orders pass, so the two contracts' blocks are disjoint) and emitted the expected files. The sha256 of each file at the two stages (working-tree line endings), which the six files in the tree equal:

| File | Base (`88898e751`) | After M1 (tests) | After M2 (final) |
|---|---|---|---|
| `useMeetingVoice.ts` | `37CFBEDCE99A716F148A91EA1E679263EA0F9F2F78E437A38C6A197525330005` | same | `9E7AC628F9B04F94BDF0FBE39C6BA26D7FE90FD09105F9EDC33A3D7F9FDDF71F` |
| `conversationController.ts` | `522BA3C0A733A77D8E09B705F097071C66265F7FB4EC77C8851543A332B16E7A` | same | `4F2401EE3595478B7EB8568E73481D66F02B88F5E8890132CE3365997D46C013` |
| `ProfileChatTab.tsx` | `480231C49DF60A18305CBBEA59628B800A2C1E1B63A0601711CB3B20AEBCAC65` | same | `55ABB921231BC0C2D78F40DF9001C3A29B2651CED1D0E17F8D242E630E16FC73` (this slice alone; `F56DD9A8DA209563764182DEC57018C02B7BF00F369C5FC6D058FAA0EBED0F83` with BF-1091's C2) |
| `useMeetingVoice.test.tsx` | `F9D3CD2234C0AC49BD663ECD17F0DA002AA56FF07B5DC10D1EAA03EE11651243` | `164FFD0407B29350E9893FE61FDE221A3F216C5D365FFD27900B651DD76FB836` | same |
| `conversationController.bargeIn.bf1025s2b2.test.ts` | `73BBF627FA84A65E84498FD7C12C0B01562BEAC2CF1BCF6D893257393B0FA930` | `F879A2A608E2B134C3AAC764DDFA576C0B12483F15B22599EC5E07779136F42B` | same |
| `ProfileChatTab.pressStop.bf1025s2a.test.tsx` | `63F28E8477F8ACA5C3B70335F00A97C9B65E58AB250696FF3BA9F7A42F3DB8E7` | `FBE8C3D9B94A773C65C8E63EBBDC35B3E4EFC95D0D3251BA81359143BB7B28D8` | same |

### Red first (M1) and the focused sets (M2)

The Builder's guarded runs (`vitest_guarded.ps1`, one worker; each row is the run's `Test Files` and `Tests` summary lines, read by the orchestrator from the saved logs in `%TEMP%\hxi-capped`, `m1-2b4-*` and `m2-2b4-*`):

| Run (label) | What was run | `Test Files` | `Tests` | Red cases |
|---|---|---|---|---|
| `m1-2b4-baseA` | Run A (10 files of section 7) on the unedited tree | 10 passed (10) | 187 passed (187) | none |
| `m1-2b4-baseB` | Run B (12 files) on the unedited tree | 12 passed (12) | 187 passed (187) | none |
| `m1-2b4-red` | M1: the three test files of section 4, no production block | 3 failed (3) | 8 failed, 84 passed (92) | M1, M2, S10, S12, G1, G3, G4, G6 |
| `m2-2b4-runA` | M2: Run A with the production blocks | 10 passed (10) | 192 passed (192) | none |
| `m2-2b4-runB` | M2: Run B with the production blocks | 12 passed (12) | 193 passed (193) | none |

The 8 red cases are the ones section 4's table lists; S11, G2, G5 and the 81 cases the files already had stayed green. The first failing assertion of each, from the saved red log: M1 and M2 `stopReplies is not a function`; S10 the logged line reads `path=call` where `path=group` is expected; S12 the same; G1, G4 and G6 the tap-subscriber count is 1 where 2 is expected (a group call attaches no detector on the base); G3 `stopSpeaking` was called 0 times where once is expected. T3-E4's one reading (the line number of its comment text) printed `126:`, so the comment text stands. The Builder found no blocker and no departure; the warnings of Run A and Run B equal the base's.

### Campaign of record

The joint campaign of both contracts' section 6 (27 rows, 11 of this slice), run by the orchestrator through the guarded wrapper with one worker on the final code (`tools/run_wave2_rows.py`, not in the repository; the wrapper's start bound was set to 84% commit charge). Each run applies the row's scratch edit to the bytes of its production file, runs the test file of the row's named case once, and restores the file by sha256; a row counts as killed only when its named case is among the failed cases. The probe asserts its premises (every `old` once in its file, every killer case present in its test file, the five production files at the expected hashes). The record has 29 runs, 0 restore failures and none not as expected; this slice's part:

| Run | File | Named case | `Tests` line | Cases that failed (named case in bold) |
|---|---|---|---|---|
| BASE-A | none (baseline: the three test files of slice 2b-4) | none | 92 passed (92) | none |
| 2b-4 C1 | `conversationController.ts` | S10 | 2 failed, 10 passed (12) | **S10**, S12 |
| 2b-4 C2 | `conversationController.ts` | S1 | 4 failed, 8 passed (12) | **S1**, S2, S5, S8 |
| 2b-4 U1 | `useMeetingVoice.ts` | M1 | 1 failed, 30 passed (31) | **M1** |
| 2b-4 V1 | `ProfileChatTab.tsx` | G1 | 4 failed, 45 passed (49) | **G1**, G3, G4, G6 |
| 2b-4 V2 | `ProfileChatTab.tsx` | B6 | 1 failed, 48 passed (49) | **B6** |
| 2b-4 V3 | `ProfileChatTab.tsx` | G5 | 1 failed, 48 passed (49) | **G5** |
| 2b-4 V4 | `ProfileChatTab.tsx` | G4 | 2 failed, 47 passed (49) | G1, **G4** |
| 2b-4 V5 | `ProfileChatTab.tsx` | G1 | 2 failed, 47 passed (49) | **G1**, G3 |
| 2b-4 V6 | `ProfileChatTab.tsx` | B7 | 1 failed, 48 passed (49) | **B7** |
| 2b-4 V7 | `ProfileChatTab.tsx` | G6 | 1 failed, 48 passed (49) | **G6** |
| 2b-4 V8 | `ProfileChatTab.tsx` | B1 | 9 failed, 40 passed (49) | **B1**, B2, B3, B4, G1, G3, G4, G5, G6 |

Row V7 is what shows that G6 pins the press stop: on the base G6 fails earlier, at its detector premise (section 4's cell was corrected in review round 1, finding F2).

### Type check and the whole UI suite

`npx tsc -b` exited 0 in 22.2 s (peak 1,353 MB) through the guarded wrapper (`tsc_guarded.ps1`, milestone `wave2-final`, no gate running) on the tree at `8500efaed`. The whole UI suite: `npx vitest run --maxWorkers=2 --cache=false` through the capped runner (`run_suite_bf1089.ps1`: 2 workers, a 2,560 MB tree cap, 900 s wall) on the same tree, whose `ui` tree (`dfd9974baa488182b12eff9bb5d5fad0f574d88c`) is the code candidate's: `Test Files` 561 passed (561), `Tests` 6717 passed | 1 skipped (6718), exit 0 in 540.9 s with a peak tree memory of 2,523 MB (37 MB under the cap), and the operator's archive file unchanged by the run (BF-1089's check). The count is slice 2b-2's whole-suite count (6698 passed | 1 skipped) plus this wave's 19 new cases (11 and 8). The merge of `origin/main` (`56a086f07`: pull requests #2206 and #2208, nothing under `ui/`) left the `ui` tree of the head unchanged (`git rev-parse 9bebf20b0:ui` prints `dfd9974baa488182b12eff9bb5d5fad0f574d88c`), so both results stand for the merged head.

### Review

Every review was by reading (no review ran code); each reviewer was a fresh `Diff Reviewer` on `gpt-6.1-sol`, a different model family from the Builders and the author, briefed with properties to verify. The reports are kept in the orchestrator's session records (`files/hxi/review-wave2-preview.out.md`, `review-wave2-preview-r2.out.md`, `review-wave2-r1.out.md`, `review-wave2-r2.out.md`, `review-wave2-r3.out.md`) with the Architect's answers beside them (`architect-wave2-repair.out.txt`, `architect-wave2-repair2.out.txt`, `architect-wave2-r1repair.out.txt`, `architect-wave2-r2repair.out.txt`, `architect-wave2-brake.out.txt`). This section is the accounting by finding id and disposition; the orchestrator verified each finding by reading before it was acted on, and the commit messages of the two contract commits, which state counts of the two pre-build reviews, are history of local commits and rest on this list.

**Before any code was built (the two contracts as drafted, with the code their blocks give).**

- **Pre-build review 1:** NOT READY, nine findings F1 to F9 and three suggestions S1 to S3, all settled by the Architect's repair 1 (39 pairs). F1 (the echo gate's ref is not cleared synchronously by the stop): adopted as wording only, the code change declined (no case can tell the clear from the mirror effect, and clearing it would pass a transcript the gate held a moment before: section 2.3 and its "Rejected" list). F2 (his words are held, not sent at once, when a newer send is pending): adopted as wording, the extra test case declined (BF-1088's own cases pin the held path). F3 (the speech double returned no utterance id, so the sequencer matched by agent): adopted, the new block T3-E9. F4 (the 5 min cap cannot protect every legitimate chunk) and F6 (a press reopens the gate in its continuation, not at once): adopted, BF-1091's text. F5 (the live check could class the answer batch's speech as a stop defect): adopted. F7 (one detector per reply is not guaranteed): adopted, section 2.2. F8 (the base's batch-ending census said "only"): adopted. F9 (S8 was reported as asserting no warning): adopted. S1 (the warning texts name what still happens) and S2 (the claim about `_detachBargeIn`'s catch): adopted, modified; S3 (the scope of F251's sentence in section 12): adopted.
- **Pre-build review 2** (of repair 1's delta): NOT READY, six findings R2-1 to R2-6 (three P2, three P3), every one introduced by repair 1's own new text: R2-1 (his words go at once only when no turn is pending and no speech is held), R2-2 (the live check's labelling of the answer batch), R2-3 (two decision rows for one observation), R2-4 (the unsubscribe text's closing sentence), R2-5 (the ceiling is only a self-heal allowance: a terminal `'end'` opens the gate at once), R2-6 (two test comments naming a block id or a slice). Settled by the Architect's repair 2 (14 pairs, deleting or narrowing only: A22 to A30 and B17 to B21). No third pre-build review was run.

**After the build (three rounds on the candidate and its repairs; no finding changed the code).**

- **Round 1** (the whole candidate `43fb3534d`): NOT READY, six findings F1 to F6 (one P2, five P3), `Size findings: 0`, and every one of the 15 code properties held. F1 (section 12's decision row routed every missed group line to 2b-3), F2 (G6's red-first cell named a failure the base never reaches), F3 (BF-1091's Absence row 5 said no scanner reads the tap or the detector) and F5 (BF-1091's instruction on how commits end): repaired by the Architect's pairs A31, A32, B22 and B23, with two self-audit pairs, A33 (Absence row 6) and B24 (the live-check sentence names A1 only). F4 (the updated source-level case of `voice.balancedEnd.test.tsx` has no case id in its title): declined, because it is an existing case identified by its title. F6 (the review counts of the two contract commits): answered by this section.
- **Round 2** (the six-line delta `e23917bd5`): NOT READY, two P3 findings. R2-1 (that commit's own reference lines ran in the wrong order): repaired by amending its message. R2-2 (the row for a first missed group line had no step qualifier): pair A34, with the self-audit pair A35 on the row "Stopped, but "Everyone, wait" not sent".
- **Round 3** (the delta `c4f20fd07`): NOT READY, two P3 findings, neither introduced by the delta. R3-1 (the decision table has no rule for a result that matches more than one row) and R3-2 (slice 2b-2's A1 table has the unqualified "not sent" row): at the round-three brake the Architect ruled rescope, no fourth round, and wrote A36 (one reading rule above the table) and C1 ("In step 1 or 2:" on A1's row), text only (commit `8500efaed`). R3-1 is rescoped by A36, R3-2 by C1.
- **Totals:** ten findings in the three rounds (6, 2 and 2), none about the code; each round ended `Size findings: 0`.

### Departures

None from the contract's blocks or its tests: every SEARCH occurred once and was applied as written, and the six files equal the oracle's stages. Two readings, neither a departure: (1) on the base G6 fails at its detector premise (the tap-subscriber count is 1 where 2 is expected) before it reaches the press, so section 4's cell for G6 was corrected in review round 1 (finding F2), and row V7 is what shows that G6 pins the press stop; (2) section 5's census counts are base counts: after the build `rg -c "agentSpeaking\(|stopReplies" ui/src` prints 5, 3, 25, 7, 3 and 1 lines in `conversationController.ts`, `useMeetingVoice.ts`, `conversationController.bargeIn.bf1025s2b2.test.ts`, `useMeetingVoice.test.tsx`, `ProfileChatTab.tsx` and `ProfileChatTab.pressStop.bf1025s2a.test.tsx` (the Builder's count; section 5's 4, 17 and 2 are the base's), and `useMeetingVoice(` is defined at `useMeetingVoice.ts:64`, five lines later than the base's 59, because UMV-E1 adds five lines.

### Findings recorded

- Review round 1's F4 (the updated source-level case of `voice.balancedEnd.test.tsx` has no case id in its title): declined and not filed, because it is an existing case identified by its title.
- Slice 2b-2's A1 table: its row "She stops but "Ezri, wait" is not sent" now applies to steps 1 and 2 only (C1, review round 3's R3-2); the body of the merged pull request #2205 keeps the old wording.
- Nothing else is filed: section 9's deferrals stay where they are (slices 2b-3, 2c and 2b-5 on #1959; #2034's F253).
