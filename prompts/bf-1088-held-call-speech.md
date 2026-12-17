# BF-1088 -- in a call, what the Captain says while a reply is pending is held and sent as his next turn, never dropped (#2183)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17 (M1 hard stop: the harness's reply signal before the first turn; §2, §4, §5, §6, §8, §9, §11, §15, §16)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17 (review round 1: F1 a rejected submit stranded held speech, F2 the latency statements; §2, §3.1 E2 E4 E8, §3.4 E13, §4, §5, §6, §8, §9, §10, §11, §12, §13, §15, §16)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17 (review round 2: R2-1 a throwing observer stranded held speech, R2-2 the quiet clock's timer start and refresh; §2, §3.5 E14 to E18, §4, §5, §6, §8, §9, §10, §11, §12, §15, §16)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17 (review round 3: R3-1 the period of an unbuilt retry, R3-2 the timing domain; §2, §3.6 E19 and W3, §10, §11, §12, §13, §15, §16)
**Status:** ready to build on `origin/main` `efbc202d3` (tree `0d80c17a`). **Dependencies (merged):** BF-1025 slice 1 (`replyActive`, `REPLY_HOLD_MAX_MS`), BF-1027, BF-1029 slice 1. **Tests:** §4, Counts. **Numbers:** BF-1088 is the issue's own number; no new AD or BF. **#2183 closes** with this change. **Refs #1959** (slice 2 inherits §2's rule).

**License posture.** No new dependency and no copied code.

Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 0. Scope

**In scope (UI only):**
- The conversation controller holds call speech that arrives while the agent's turn is pending, and sends it as the next turn once the turn has been over for a quiet window (the quiet clock is defined in section 2).
- `ProfileChatTab` shows the held text above the composer until it is sent or dropped.

**Not in scope.** Changing any of these is a hard stop:
- Every file under `src/`, `tests/`, `config/`, `scripts/` and `desktop/`.
- `sendText` and its busy guard (`ProfileChatTab.tsx:1781`), and the `submitTranscript` wrapper's body (`:2320-2323`).
- The values of `replyActive` and `canListen` (`:2312`, `:2314`).
- `useMeetingVoice.ts`, `voice.ts`, `voiceActivity.ts`, `transformersStt.ts`, `bargeInDetector.ts`.
- The 1:1 non-call arm (`:2357-2524`).
- `REPLY_HOLD_MAX_MS`, `REPLY_POLL_MS`, `CONVERSATION_SPEECH_END_HANGOVER_MS`, the release time.
- The echo gate and barge-in (#1959 S2).
- The live vessel's `D:\ProbOS\ui\dist`: never built into.

## 1. Problem (anchors at `efbc202d3`)

1. **The drop.**
   - The call arm (1:1 call and group call both run `ProfileChatTab.tsx:2285-2329`) passes `submitTranscript`, which calls `sendText` fire-and-forget (`:2320-2323`).
   - `sendText` returns at once while a reply is pending (`:1781`: `sending || progressSendRef.current`). It shows nothing and keeps nothing: the call arm sets no `onTranscript`, so not even the composer gets the text.
   - The controller still moves to `silence_pending` as if the turn had been sent (`conversationController.ts:420-431`).
2. **The window.**
   - `sending` stays true from `:1796` until the reply arrives: the 1:1 path clears it at `:2256`, the group path at `:1982`. BF-932 measured that turn start at 19-41 s.
   - BF-1025 S1 keeps the mic armed through it (`replyActive`, `:2314`; `REPLY_HOLD_MAX_MS`, `conversationController.ts:175`).
   - During playback the echo gate drops speech (`:2312`; `conversationController.ts:400-407`). That is barge-in's domain, not this drop.
3. **Why "send when `sending` clears" is wrong.**
   - `replyActive` reads false between a reply's arrival and its first audio, and between two crew replies (speech synthesis; BF-918 aims at about 1.5 s to first audio).
   - A new send bumps `greetTokenRef` (`:1799`). That ends `ownsSpeech()` (`:2027-2030`), and the group voice batch then stops at its next reply (`:2040`; `useMeetingVoice.ts:141-148`).
   - So held speech sent on the first false reading would cut the crew's spoken answer short.

## 2. Solution

**The rule (shared with #1959 S2; §10):**
- The Captain's call speech is never dropped silently.
- While the agent's turn is pending, speech is held, shown, and sent as his next turn once the turn has been over for a quiet window (the quiet clock is defined below, under "When held text is sent").
- While a reply plays, speech stays echo-gated until S2.

**Controller (`conversationController.ts`, the single owner of the held text):**
- **When speech is held.** On the call path (`submitTranscript` given), an utterance that passed the echo gate is held when either:
  - `replyActive` says the turn is pending, trusted while `silence_pending` for at most `REPLY_HOLD_MAX_MS` after the Captain's last submitted turn; or
  - something is already held, so the order is kept.
  - This applies in every state, including `listening` before the arm's first turn: a typed send still pending when the Captain first speaks, or an arm re-created while a reply is pending. Past the echo gate `replyActive` reads true only while a send is pending (`ProfileChatTab.tsx:2312`, `:2314`), and the send path drops a turn then (`:1781`), so submitting would lose it. The hold enters `silence_pending`, so the bound runs from the hold.
- **Joining.** Held utterances join in order with one space.
- **On each hold:**
  - the state becomes `silence_pending` if it was not, so the release timer's looks run;
  - the quiet clock is set to now;
  - `onHeldTranscript(text)` is called.
- **When held text is sent.**
  - The release timer looks every `REPLY_POLL_MS` (1 s), counted from its last start or refresh. The quiet clock restarts at each look that finds the turn pending, at each hold, and at each start or refresh of the release timer: entering `silence_pending` (after a submit completes, or at a hold from another state) and an echo drop's refresh. The held text goes at the first look that finds the turn over and at least W after the quiet clock last restarted, which is at least W and less than W + 1 s after that restart, in the timing domain below. W = `min(HELD_TURN_QUIET_MS, release time)`, and `HELD_TURN_QUIET_MS` = 4 s.
  - At the default release time (any release time of 4 s or more) held speech goes 3 to 5 s after the turn ends, and with a release time r under 4 s at least r - 1 s and less than r + 1 s after it, provided nothing restarts the quiet clock after the turn ends. In the call arm, within the bound, only more held speech can: each utterance held after the turn ends restarts the clock, and the speech then goes at least W and less than W + 1 s after the last of them. There an echo drop needs the turn pending (`canListen` false implies `replyActive` true, `ProfileChatTab.tsx:2312`, `:2314`) and the submit completes at once, so neither comes after the turn ends. With other options an echo drop after the turn ends, or an earlier submit that completes after it, restarts the clock in the same way (review round 2, R2-2); past the bound, see below.
  - The send check comes before the release check, so with a release time above 0 a look never releases the mic while speech is held.
- **The timing domain (review round 3, R3-2).** The controller takes the release time r (`silenceTimeoutMs`) unchecked, 30 s when it is absent (`conversationController.ts:562`); the call arm passes a whole number of milliseconds from 1000 to 300000, 30000 when the setting is absent or out of range (`ProfileChatTab.tsx:146-148`, `:2316`). Every statement of this contract, `PROGRESS.md` and `DECISIONS.md` about when held text is sent, or about the order of that send and the release, is made for r above 0, which the call arm always passes; the dated records (the Build notes and section 16) are excepted. The bound "at least W after the quiet clock last restarted" is the controller's own check of `Date.now()` (`conversationController.ts:588`); every other bound also assumes timers that fire on schedule, as the tests' fake clock does. Outside this domain nothing is claimed. For example, at r = 0 the first look, 1 s after the timer starts, comes W + 1 s after a hold that started the timer, and at r of 0 or less a look that finds the turn pending within the bound releases the mic and drops held text (injected options only; §10).
- **How it is sent.** Through the same submit path as a fresh utterance, without the echo gate again (it passed that gate when it was heard). `onHeldTranscript(null)` is called first.
- **When a submit fails.** If an earlier submit rejects while speech is held, the controller stays in `silence_pending` and the looks send the held text (E13, H13; review round 1, F1). With nothing held, a rejected submit returns to `listening` as before (H14). A held send that rejects is lost, as any rejected submit is. Restoring it is not built: it would need a retry policy with its own bound, so that a submit that keeps failing cannot keep the mic from being released (review round 3, R3-1). The call arm's submit never rejects today (`ProfileChatTab.tsx:2321-2324`).
- **When an observer throws (review round 2, R2-1).** `onStateChange` (E14) and `onTranscript` (E15) are Tier-2 observers, as the state listeners and `onHeldTranscript` already were: a throw is caught, and the transition or the turn completes; the ownership checks after each observer stay. Before, a throwing `onStateChange` left the state changed with the rest undone (after a submit, `silence_pending` with no looks, so a later hold skipped the entry and its text waited for the arm's end), and a throwing `onTranscript`, which runs after the timer is cancelled, did the same from `silence_pending` and lost the utterance. This holds for every arm; no production observer throws (candidate `ProfileChatTab.tsx:2327-2330`, `:2375-2377`, `:2514-2520`), so behaviour is unchanged there (H15, H16). So every hold leaves the looks running, which E13 relies on.
- **When the arm ends.** Disarm, a newer arm, pre-emption or reset drops held text (teardown). `onHeldTranscript` is not called then.
- **Past the bound.** After `REPLY_HOLD_MAX_MS` the signal is no longer trusted, so held text goes at the first look at least W after the quiet clock last restarted: the last look that trusted the signal, the last hold, or the last start or refresh of the release timer (H4: 179 s and 181 s, sent at 185 s). In the call arm a signal stuck on speech also makes every utterance an echo drop, and each refresh restarts the clock. If the send path is still busy then, the stuck-signal case the bound exists for, it drops the text as it does today.

**Chat (`ProfileChatTab.tsx`):**
- `heldUtterance` state.
- The call arm passes `onHeldTranscript` and clears the line on `'inactive'` and in its cleanup. The cleanup covers an `'inactive'` that the controller coalesced (BF-918's R21).
- A `role="status"` line above the composer: `Held until the reply ends, then sent: "<text>"`.

**Ranked options (the issue's three):**
1. **Hold, show, send as the next turn after a quiet window. Chosen.** Nothing is lost, the order is kept, and the agent sees turn 1, its reply, then turn 2 (`history`, `:1805-1811`).
2. Fold into the pending turn. Rejected: it needs a server-side cancel of the in-flight turn (the 1:1 chat POST and the AD-914 group fan-out run to completion; main lane).
3. Keep dropping and show "not sent". Rejected: the Captain repeats himself in a voice call.

**Rejected heavier designs:**
- A gapless `replyActive` (a group-batch token in `useMeetingVoice`, the 1:1 in-flight speech key). It would change BF-1025's release contract and R-UI1 (`audioControl.test.tsx:1138-1173`) and 14 `useMeetingVoice` mocks. That belongs to S2 (§10).
- A queue in `ProfileChatTab` keyed on `sending`. It would send in the synthesis gap (§1 item 3), and a 3,500-line file is the wrong owner.
- Handing dropped held text back to the composer. Every reachable drop is an action of the Captain's that ends the call (hang-up, switching tab or agent, press-to-talk).

## 3. The change (M1, M2)

### 3.1 `ui/src/audio/conversationController.ts`

**E1.** SEARCH
```ts
 *   (call path, ``replyActive`` given: the 30s counts only quiet after the agent's turn; BF-1025 S1)
 *
 * Press-to-talk preempts the conversation through the standard
```
REPLACE
```ts
 *   (call path, ``replyActive`` given: the 30s counts only quiet after the agent's turn; BF-1025 S1)
 *   (call path: speech while the agent's turn is pending is held and sent as the next turn; BF-1088)
 *
 * Press-to-talk preempts the conversation through the standard
```

**E2.** SEARCH
```ts
   *  ``markAgentReplyComplete``), the timer is unchanged. */
  replyActive?: () => boolean;
  /** Defaults; tests override. */
```
REPLACE
```ts
   *  ``markAgentReplyComplete``), the timer is unchanged. */
  replyActive?: () => boolean;
  /** BF-1088 (#2183): the call path (``submitTranscript`` given) holds an utterance spoken while
   *  ``replyActive`` says the agent's turn is pending, or while an earlier one is held, and submits the
   *  held text as the Captain's next turn at the first release-timer look that finds the turn over and at
   *  least min(HELD_TURN_QUIET_MS, release time) after the quiet clock last restarted: a look that found
   *  the turn pending, a hold, or the timer's start. This
   *  hears the held text (the utterances so far, joined by one space) on each hold, and ``null`` when
   *  it is submitted. A held text is dropped when the arm ends; this is not called then. */
  onHeldTranscript?: (text: string | null) => void;
  /** Defaults; tests override. */
```

**E3.** SEARCH
```ts
let _idleSince = 0; // BF-1025 S1: Date.now() when the call last had a pending reply or speech
let _opts: ArmOptions | null = null;
```
REPLACE
```ts
let _idleSince = 0; // BF-1025 S1: Date.now() when the call last had a pending reply or speech
let _heldTranscript: string | null = null; // BF-1088: the Captain's call speech waiting for the agent's turn to end
let _opts: ArmOptions | null = null;
```

**E4.** SEARCH
```ts
export const REPLY_HOLD_MAX_MS = 180_000;

function _owns(owner: ControllerOwner): boolean {
```
REPLACE
```ts
export const REPLY_HOLD_MAX_MS = 180_000;
/** BF-1088 (#2183): held speech goes at the first release-timer look that finds the turn over and at least
 *  this long after the quiet clock last restarted (a look that found the turn pending, a hold, or the timer's
 *  start). ``replyActive`` is false for
 *  a moment between a reply's arrival and its first audio, and between two crew replies (synthesis; BF-918
 *  aims at about 1.5 s to first audio), and a turn sent in that gap would cut the crew's spoken replies
 *  short. Never longer than the release time, so held speech goes before the mic is released. */
export const HELD_TURN_QUIET_MS = 4_000;

function _owns(owner: ControllerOwner): boolean {
```

**E5.** SEARCH
```ts
async function _onTranscript(owner: ControllerOwner, text: string): Promise<void> {
  if (!_owns(owner)) return;
  const trimmed = (text || '').trim();
  if (!trimmed) return;
  if (!_owns(owner) || _state === 'inactive') return;
```
REPLACE
```ts
async function _onTranscript(owner: ControllerOwner, text: string, fromHold = false): Promise<void> {
  if (!_owns(owner)) return;
  const trimmed = (text || '').trim();
  if (!trimmed) return;
  if (!_owns(owner) || _state === 'inactive') return;
```

**E6.** SEARCH
```ts
  // the mic mid-meeting). The 1:1 path passes no canListen and is unaffected.
  if (owner.opts.canListen) {
    if (!_owns(owner)) return;
    const canListen = owner.opts.canListen();
    if (!_owns(owner)) return;
    if (!canListen) {
      _refreshSilenceTimer(owner);
      return;
    }
  }
  if (!_owns(owner)) return;
  _cancelSilenceTimer(owner);
```
REPLACE
```ts
  // the mic mid-meeting). The 1:1 path passes no canListen and is unaffected.
  // BF-1088: held speech passed this gate when it was heard, so it is not gated again when it is sent.
  if (owner.opts.canListen && !fromHold) {
    if (!_owns(owner)) return;
    const canListen = owner.opts.canListen();
    if (!_owns(owner)) return;
    if (!canListen) {
      _refreshSilenceTimer(owner);
      return;
    }
  }
  // BF-1088 (#2183): in a call, speech while the agent's turn is pending, or behind speech already held,
  // waits and goes as the next turn: the send path drops a turn while a reply is pending.
  if (!fromHold && owner.opts.submitTranscript !== undefined
    && (_heldTranscript !== null || _turnPending(owner, Date.now()))) {
    _holdTranscript(owner, trimmed);
    return;
  }
  if (!_owns(owner)) return;
  _cancelSilenceTimer(owner);
```

**E7.** SEARCH
```ts
    _setState(owner, 'listening');
  }
}

/** Signal that the agent's TTS reply has finished. Starts the
```
REPLACE
```ts
    _setState(owner, 'listening');
  }
}

/** BF-1088 (#2183): the call's "the agent's turn is not over" signal. While the release timer runs it is
 *  trusted for at most REPLY_HOLD_MAX_MS after the Captain's last submitted turn; a predicate that throws
 *  counts as over (Tier-2: it cannot hold speech or the mic). */
function _turnPending(owner: ControllerOwner, now: number): boolean {
  const replyActive = owner.opts.replyActive;
  if (replyActive === undefined) return false;
  if (_state === 'silence_pending' && now - _replyHoldSince >= REPLY_HOLD_MAX_MS) return false;
  try {
    return replyActive() === true;
  } catch {
    return false;
  }
}

/** BF-1088: hold an utterance until the agent's turn is over; the release timer's looks send it. */
function _holdTranscript(owner: ControllerOwner, text: string): void {
  if (!_owns(owner)) return;
  _heldTranscript = _heldTranscript === null ? text : `${_heldTranscript} ${text}`;
  const held = _heldTranscript;
  if (_state !== 'silence_pending') _enterSilencePending(owner);
  if (!_owns(owner)) return;
  _idleSince = Date.now(); // the held utterance shows the turn is pending now
  _notifyHeld(owner, held);
}

/** BF-1088: send the held text as the Captain's next turn. */
function _sendHeld(owner: ControllerOwner): void {
  const text = _heldTranscript;
  if (text === null) return;
  _heldTranscript = null; // taken: it is sent once
  _notifyHeld(owner, null);
  if (!_owns(owner)) return;
  void _onTranscript(owner, text, true);
}

function _notifyHeld(owner: ControllerOwner, text: string | null): void {
  try {
    owner.opts.onHeldTranscript?.(text);
  } catch {
    // Tier-2: a display callback that throws must not lose or block the held turn.
  }
}

/** Signal that the agent's TTS reply has finished. Starts the
```

**E8.** SEARCH
```ts
    if (_state !== 'silence_pending') return;
    const now = Date.now();
    let active = false;
    try {
      active = now - _replyHoldSince < REPLY_HOLD_MAX_MS && replyActive() === true;
    } catch {
      active = false; // Tier-2: a predicate that throws cannot keep the mic open
    }
    if (!_owns(owner)) return;
    if (active) _idleSince = now;
    if (now - _idleSince >= timeoutMs) {
```
REPLACE
```ts
    if (_state !== 'silence_pending') return;
    const now = Date.now();
    const active = _turnPending(owner, now); // BF-1088: the hold uses the same reading
    if (!_owns(owner)) return;
    if (active) _idleSince = now;
    // BF-1088 (#2183): held speech goes before the release check, at a look that finds the turn over once
    // min(HELD_TURN_QUIET_MS, timeoutMs) has passed since _idleSince (the last pending look, hold or timer start).
    if (!active && _heldTranscript !== null && now - _idleSince >= Math.min(HELD_TURN_QUIET_MS, timeoutMs)) {
      _sendHeld(owner);
      return;
    }
    if (now - _idleSince >= timeoutMs) {
```
Inside the tick, `_turnPending` gives the same value as the old expression: the tick has already returned unless the state is `silence_pending`, the bound short-circuits before the predicate is called, and a throw counts as false. `const replyActive` at `:488` is still read at `:489`.

**E9.** SEARCH
```ts
  _opts = null;
  _agentId = null;
  _lease = null;
  _state = 'inactive';
  if (options.releaseLease && oldLease !== null) {
```
REPLACE
```ts
  _opts = null;
  _agentId = null;
  _lease = null;
  _heldTranscript = null; // BF-1088: a held utterance belongs to the arm that heard it
  _state = 'inactive';
  if (options.releaseLease && oldLease !== null) {
```
(The queued path at `:333-336` uses four-space indentation and has no `if (options.releaseLease` after it, so this SEARCH is unique. Every new arm passes through this teardown first, `:276-280`.)

### 3.2 `ui/src/components/profile/ProfileChatTab.tsx`

**E10.** SEARCH
```tsx
  const [sending, setSending] = useState(false);
  const [listening, setListening] = useState(false);
```
REPLACE
```tsx
  const [sending, setSending] = useState(false);
  const [listening, setListening] = useState(false);
  const [heldUtterance, setHeldUtterance] = useState<string | null>(null); // BF-1088 (#2183): call speech held until the reply ends
```

**E11.** SEARCH
```tsx
        submitTranscript: async (text: string) => {
          const send = sendTextRef.current;
          if (send) void send(text);
        },
        onStateChange: (state) => {
          console.info(`AD-985: meeting conversation state: ${state}`);
        },
      });
      return disposeConversation;
    }
```
REPLACE
```tsx
        submitTranscript: async (text: string) => {
          const send = sendTextRef.current;
          if (send) void send(text);
        },
        // BF-1088 (#2183): speech while the reply is pending is held by the controller and sent when the turn ends.
        onHeldTranscript: (text) => setHeldUtterance(text),
        onStateChange: (state) => {
          console.info(`AD-985: meeting conversation state: ${state}`);
          if (state === 'inactive') setHeldUtterance(null); // BF-1088: the arm's held text ends with it
        },
      });
      return () => {
        setHeldUtterance(null); // BF-1088: also when the controller's 'inactive' was coalesced (BF-918's R21)
        disposeConversation();
      };
    }
```

**E12.** SEARCH
```tsx
      {/* Attachment chips */}
      {pendingUploads > 0 && (
        <div role="status" style={{ padding: '6px 12px', color: '#bbb', fontSize: 11 }}>Uploading attachments...</div>
      )}
```
REPLACE
```tsx
      {/* Attachment chips */}
      {pendingUploads > 0 && (
        <div role="status" style={{ padding: '6px 12px', color: '#bbb', fontSize: 11 }}>Uploading attachments...</div>
      )}
      {/* BF-1088 (#2183): call speech the controller holds until the reply ends, then sends as the next turn. */}
      {heldUtterance !== null && (
        <div data-testid="bf1088-held-utterance" role="status" style={{ padding: '6px 12px', color: '#bbb', fontSize: 11 }}>
          {`Held until the reply ends, then sent: "${heldUtterance}"`}
        </div>
      )}
```
The line sits outside `showTranscript` (`:1418`, which gates only the message list, `:2794`), so it shows even when a call hides the transcript.

### 3.3 The one new string

| Where | Text |
|---|---|
| `bf1088-held-utterance` | `Held until the reply ends, then sent: "<held text>"` (ASCII quotes; the voicewave no-emoji scan, `voicewave.test.tsx:81`, stays green) |

### 3.4 Review round 1 (2026-12-17)

**E13.** SEARCH
```ts
      await owner.opts.submitTranscript(trimmed, history);
      if (!_owns(owner)) return;
    } catch {
      if (!_owns(owner)) return;
      _setState(owner, 'listening');
      return;
    }
```
REPLACE
```ts
      await owner.opts.submitTranscript(trimmed, history);
      if (!_owns(owner)) return;
    } catch {
      if (!_owns(owner)) return;
      // BF-1088: speech held while this submit was in flight has already started the release timer's looks,
      // which send it; returning to listening would stop them and strand it.
      if (_heldTranscript !== null) return;
      _setState(owner, 'listening');
      return;
    }
```
E2, E4 and E8 (§3.1) were amended in place in review round 1, comments only.

### 3.5 Review round 2 (2026-12-17)

E14 to E18 apply after E13, in order; their SEARCH text is the candidate's (`5b6a0fdbf`). E16 to E18 supersede the comment text that E2, E4 and E8 give.

**E14.** SEARCH
```ts
  if (!_owns(owner)) return false;
  owner.opts.onStateChange?.(next);
  if (!_owns(owner)) return false;
```
REPLACE
```ts
  if (!_owns(owner)) return false;
  // BF-1088 (#2183): an observer that throws must not leave the transition half done; in a call it left
  // silence_pending with no release-timer looks, and held speech waited for the arm's end.
  try { owner.opts.onStateChange?.(next); } catch { /* Tier-2 */ }
  if (!_owns(owner)) return false;
```

**E15.** SEARCH
```ts
  if (!_owns(owner)) return;
  owner.opts.onTranscript?.(trimmed);
  if (!_owns(owner)) return;
```
REPLACE
```ts
  if (!_owns(owner)) return;
  // BF-1088 (#2183): a preview observer that throws must not lose the turn. It runs after the release timer is
  // cancelled, so a throw also left silence_pending with no looks for speech held later.
  try { owner.opts.onTranscript?.(trimmed); } catch { /* Tier-2 */ }
  if (!_owns(owner)) return;
```

**E16.** SEARCH
```ts
   *  least min(HELD_TURN_QUIET_MS, release time) after the quiet clock last restarted: a look that found
   *  the turn pending, a hold, or the timer's start. This
   *  hears the held text (the utterances so far, joined by one space) on each hold, and ``null`` when
```
REPLACE
```ts
   *  least min(HELD_TURN_QUIET_MS, release time) after the quiet clock last restarted: a look that found
   *  the turn pending, a hold, or the release timer's start or refresh (an echo drop refreshes it). This
   *  hears the held text (the utterances so far, joined by one space) on each hold, and ``null`` when
```

**E17.** SEARCH
```ts
 *  this long after the quiet clock last restarted (a look that found the turn pending, a hold, or the timer's
 *  start). ``replyActive`` is false for
```
REPLACE
```ts
 *  this long after the quiet clock last restarted (a look that found the turn pending, a hold, or the timer's
 *  start or refresh; an echo drop refreshes it). ``replyActive`` is false for
```

**E18.** SEARCH
```ts
    // BF-1088 (#2183): held speech goes before the release check, at a look that finds the turn over once
    // min(HELD_TURN_QUIET_MS, timeoutMs) has passed since _idleSince (the last pending look, hold or timer start).
    if (!active && _heldTranscript !== null && now - _idleSince >= Math.min(HELD_TURN_QUIET_MS, timeoutMs)) {
```
REPLACE
```ts
    // BF-1088 (#2183): held speech goes before the release check, at a look that finds the turn over once
    // min(HELD_TURN_QUIET_MS, timeoutMs) has passed since _idleSince (the last pending look, hold, or timer
    // start or refresh).
    if (!active && _heldTranscript !== null && now - _idleSince >= Math.min(HELD_TURN_QUIET_MS, timeoutMs)) {
```

### 3.6 Review round 3 (2026-12-17)

E19 and W3 apply after E18; their SEARCH text is the candidate's (`9f8b41693`). Both change one comment line and keep the line count. E19 supersedes the last sentence of E4's comment text. No §6 row's `old` contains either line, so every row's `old` still occurs exactly once and no row is rerun.

**E19.** SEARCH
```ts
 *  aims at about 1.5 s to first audio), and a turn sent in that gap would cut the crew's spoken replies
 *  short. Never longer than the release time, so held speech goes before the mic is released. */
export const HELD_TURN_QUIET_MS = 4_000;
```
REPLACE
```ts
 *  aims at about 1.5 s to first audio), and a turn sent in that gap would cut the crew's spoken replies
 *  short. Capped at the release time: with a release time above 0, held speech goes before the release. */
export const HELD_TURN_QUIET_MS = 4_000;
```

**W3** (File 1). SEARCH
```ts
  // H11 (section 4): with a release time under 4 s, held text goes before the release.
  it('with_a_release_time_under_4_s_held_text_goes_before_the_release', async () => {
    armCall({ replyActive: pending45, silenceTimeoutMs: 1000, onHeldTranscript: onHeld });
```
REPLACE
```ts
  // H11 (section 4): with a release time of 1 s, under 4 s, held text goes before the release.
  it('with_a_release_time_under_4_s_held_text_goes_before_the_release', async () => {
    armCall({ replyActive: pending45, silenceTimeoutMs: 1000, onHeldTranscript: onHeld });
```

## 4. Tests

**Counts (stated once; other sections refer here):**
- **New named cases: 21.** File 1 has 16 (H1 to H16), File 2 has 4 (X1 to X4), and Q1 is added to an existing file. Each is one runtime test.
- **Existing test amended: 1** (T8, File 3). File 3's shared helpers `armCall` and `submitFirstTurn` also change (§4 File 3); no other existing case's steps or assertions change.
- **Red first: 18** (H1 to H6, H9 to H13, H15, H16, T8, X1 to X4). **Green guards: 4** (H7, H8, H14, Q1).
- **Mutation rows: 20** (§6). **Browser cases: 0** (§7).
- **Files changed: 11.** Production 2, Vitest 4 (2 new, 2 amended), documents 5 (this prompt's Build notes, `PROGRESS.md`, `DECISIONS.md`, `docs/development/open-ads-report.md`, `docs/development/ad-ledger-snapshot.json`).

**Comment rule.** A test comment gives the case id and its premise only. It never names a mutation row, and never says "kills" or "guard".

**File 1, new: `ui/src/audio/__tests__/conversationController.heldTurn.bf1088.test.ts`.**
- Copy the harness of `conversationController.replyHold.bf1025.test.ts:14-145`: the mocks, `_resetAll`, `submitTranscript`, `t0`, `armCall`, `captainSpeaks`, `submitFirstTurn`, `runToMs`, `runTo`, `expectArmed`, `expectReleased`, and `beforeEach`/`afterEach` with fake timers.
- Apply File 3's two helper edits to the copy (`replySignalLive`, `armCall`, `submitFirstTurn`), word for word. `armCall`'s `replyActive` then reads false until `submitFirstTurn` has submitted the first turn, as an idle call's does. Every case except H6 starts from an idle call, so its first utterance is submitted. H6 sets `replySignalLive = true` right after `armCall`.
- Import `HELD_TURN_QUIET_MS`.
- H13 and H14 (review round 1) use this helper, declared after `onHeld`:
```ts
/** BF-1088: a submit whose first call stays in flight until the case rejects it; later calls resolve at once. */
function submitRejectingFirst() {
  let rejectFirst: (error: Error) => void = () => undefined;
  let calls = 0;
  const submit = vi.fn(
    (_text: string, _history: Array<{ role: string; content: string }>): Promise<void> => {
      calls += 1;
      if (calls > 1) return Promise.resolve();
      return new Promise<void>((_resolve, reject) => { rejectFirst = reject; });
    },
  );
  return { submit, rejectFirst: (error: Error): void => rejectFirst(error) };
}
```
- Times are seconds after `t0`. The release timer looks at whole seconds after it was entered.
- `pending45` means `() => Date.now() - t0 < 45_000`.

| Case | Name and steps | Red without the change because |
|---|---|---|
| H1 | `speech_while_the_reply_is_pending_is_held_not_submitted`: `replyActive: () => true`, `onHeldTranscript` spy. First turn; at 10 speak `and the shields`. Submits 1; spy last called with `and the shields`; armed; at 100 still 1 | it submits at once (2) |
| H2 | `the_held_text_is_sent_4_s_after_the_turn_was_last_seen_pending`: `HELD_TURN_QUIET_MS` is 4000; `pending45`; speak `two` at 20. At 47: 1; at 48: 2, second call `two`; spy calls `[['two'], [null]]`; armed; at 60 still 2 | submitted at 20 |
| H3 | `held_utterances_join_in_order_as_one_turn`: `pending45`; `two` at 20, `three` at 30. Spy calls `['two']`, `['two three']`; at 48: 2, second call `two three`; at 60 still 2 | each submits at once |
| H4 | `past_the_bound_held_text_goes_and_later_speech_joins_it`: `replyActive: () => true`; `one more` at 100; at 181 speak `late`. At 184: 1; at 185: 2, second call `one more late` | submitted at 100 |
| H5 | `disarm_drops_held_text_and_a_new_arm_starts_clean`: `() => true`; `old` at 10; `disarmConversationMode()`. Spy calls `[['old']]` (no `null`); re-arm `armCall({ replyActive: () => false })`; speak `fresh`. Submits 2, last call `fresh` | `old` submitted at 10, so the counts differ |
| H6 | `speech_with_no_turn_yet_and_a_pending_send_is_held`: `let pending = true`; arm with `replyActive: () => pending`; set `replySignalLive = true` (a send is pending before the first turn); set `t0 = Date.now()`; speak `while typing` right away. State `silence_pending`, mic armed, 0 submits; at 10 set `pending = false`. At 13: 0; at 14: 1, `while typing` | submitted at once |
| H7 | `without_replyActive_speech_submits_at_once`: `armCall()`; first turn; speak `two`; 2 submits at once | (green guard) |
| H8 | `an_echo_is_dropped_not_held`: `pending45`, `canListen: () => !echoing`; at 10 `echoing = true`, speak `echo`; spy never called, 1 submit; `echoing = false`; at 60 still 1 | (green guard) |
| H9 | `a_throwing_onHeldTranscript_does_not_lose_the_turn`: spy throws; `pending45`; `two` at 20; at 48: 2, `two` | submitted at 20 |
| H10 | `held_text_is_not_gated_again_when_sent`: `let pending = true`, `let echoing = false`; `canListen: () => !echoing`; `two` at 20; at 30 set `pending = false`, `echoing = true`. At 33: 1; at 34: 2, `two` | submitted at 20 |
| H11 | `with_a_release_time_under_4_s_held_text_goes_before_the_release`: `silenceTimeoutMs: 1000`, `pending45`; `two` at 20. At 45: 2, `two`, armed | submitted at 20 |
| H12 | `a_hold_marks_the_turn_pending_even_between_looks`: `let pending = false`; first turn; at 10.2 `pending = true`; at 10.4 speak `two`; at 10.6 `pending = false`. At 14: 1; at 15: 2, `two` | submitted at 10.4 |
| H13 | `speech_held_during_a_submit_that_fails_is_still_sent`: `submitRejectingFirst()`; `let pending = true`; arm with `replyActive: () => pending`, its submit and the spy; `t0 = Date.now()`; speak `one`; set `replySignalLive = true`; 1 submit, state `submitted`. At 10 speak `two`: 1 submit, spy calls `[['two']]`, armed. At 20 set `pending = false`, reject the first submit, flush: 1 submit, armed. At 23: 1; at 24: 2, second call `two`, spy calls `[['two'], [null]]`, armed | base: `two` is submitted at 10 (2); candidate `a8e20bb3b`: the state is `listening` after the rejection |
| H14 | `a_failed_submit_with_nothing_held_returns_to_listening`: `submitRejectingFirst()`; arm with `replyActive: () => false`, its submit and the spy; `t0 = Date.now()`; speak `one`: 1 submit, state `submitted`. At 5 reject it, flush: state `listening`, mic armed, spy never called. Speak `again`: 2, second call `again`, state `silence_pending` | (green guard) |
| H15 | `a_throwing_state_observer_cannot_strand_held_speech`: `onStateChange` throws the first time it hears `silence_pending` (when the first turn's submit completes), and the case records that it threw; `pending45`, the spy. First turn: the observer threw. At 20 speak `two`: 1 submit, spy calls `[['two']]`, armed. At 47: 1; at 48: 2, second call `two`, spy calls `[['two'], [null]]`, armed | base: `two` is submitted at 20 (2); candidate `5b6a0fdbf`: the throw left no looks, so at 48 still 1 |
| H16 | `a_throwing_transcript_observer_cannot_strand_later_held_speech`: `let pending = false`; `onTranscript` throws for `two` only; arm with `replyActive: () => pending`, it and the spy. First turn. At 10 speak `two`: 2, second call `two`, armed; set `pending = true`. At 20 speak `three`: still 2, spy calls `[['three']]`. At 30 set `pending = false`. At 33: 2; at 34: 3, third call `three`, spy calls `[['three'], [null]]`, armed | base and candidate `5b6a0fdbf`: the throw rejects `two` before its submit (1 at 10) |

**File 2, new: `ui/src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx`.** The real `ProfileChatTab` and the real controller and arbiter. Doubles only at the edges:
- Copy `ProfileChatTab.audioControl.test.tsx:19-79` except its controller mock (`:47-51`), and add `stopSpeaking: vi.fn()` to the `voice` mock.
- The `transformersStt` mock comes from `ProfileChatTab.bf918.test.tsx:33-42` (it records transcript listeners), and `voiceActivity` from `:44-49`.
- Helpers from `audioControl`: `renderProfileChat`, `response`, `mkAgent`, `mkThread`, `resetStore`, `seed`, `setMeeting`, `deferred` (`:153-336`).
- A network double. The first non-trigger `/api/agent/audio-host/chat` POST and the first `/api/threads/<id>/messages` POST each wait for a deferred. Later ones answer at once.
- `beforeEach`: `_resetConversationControllerForTests()`, `resetMicArbiter()` (`bf918:153-154`), `vi.useFakeTimers({ shouldAdvanceTime: true })`. `afterEach`: the same resets, `vi.useRealTimers()`.
- Speak with `captainSays` (`bf918:132-134`). Move time with `await act(async () => { await vi.advanceTimersByTimeAsync(ms); })`.
- Each case first waits for `getConversationState()` to be `listening`.
- Setup: `seed(thread, { tts: false, callAudio: true, conversation: true })`.

| Case | Name and steps | Red without the change because |
|---|---|---|
| X1 | `one_to_one_call_speech_during_a_pending_reply_is_held_shown_and_sent_next`: thread `['captain', AGENT_ID]`, meeting live. Say `one`, then 1 non-trigger chat POST (pending). Say `two`: still 1, and `bf1088-held-utterance` reads `Held until the reply ends, then sent: "two"`. Resolve with `{ response: 'First answer.' }`; advance 6000 ms. 2 POSTs; the second's `message` is `two` and its `history` contains `First answer.`; the line is gone | no line, and no second POST |
| X2 | `group_call_speech_during_a_pending_reply_is_held_and_sent_next`: thread `['captain', AGENT_ID, PEER_ID]`, meeting live. Say `one`, then 1 group POST (pending). Say `two`: still 1; the line shows `two`. Resolve with one `per_agent_replies` entry; advance 6000 ms. 2 group POSTs, the second's `body` is `two`; the line is gone | no line, and no second POST |
| X3 | `ending_the_call_drops_held_speech`: X1 up to the line. `setMeeting(thread.id, false)`; the line is gone. Resolve; advance 10000 ms; still 1 non-trigger chat POST | no line to see (the premise step fails) |
| X4 | `a_newer_arm_clears_the_held_line`: X1 up to the line. `act(() => { armConversationMode({ agentId: 'other-arm' }); })`; the line is gone. Resolve; advance 10000 ms; still 1 non-trigger chat POST | no line to see |

**File 3, amended: `conversationController.replyHold.bf1025.test.ts`: its shared helpers (`:87-111` at the base) and T8 (`:280-298` at the base).** Grep the lines first.

*The helpers (2026-12-17, M1 hard stop).* Under E6 an utterance is held whenever the signal reads true past the echo gate, the arm's first one included. At the base T1, T3, T5 part 2, T8 and T9 armed with the signal already true before their first turn, which an idle call never shows. So `armCall`'s `replyActive` reads false until `submitFirstTurn` has submitted the first turn. These two edits apply to this file and, word for word, to File 1:

SEARCH
```ts
/** Arm the call path (``submitTranscript``), the way ProfileChatTab's meeting branch does. */
function armCall(options: Partial<ArmOptions> = {}): void {
  armConversationMode({
    agentId: 'thread-host',
    submitTranscript,
    canListen: () => true,
    ...options,
  });
}
```
REPLACE
```ts
/** BF-1088 (#2183): whether ``armCall``'s ``replyActive`` reads the case's predicate yet. In ProfileChatTab,
 *  past the echo gate, the reply signal is the send-pending flag, so a call that is idle when it is armed
 *  reads false until the Captain's first turn has been sent. Each ``armCall`` clears it and
 *  ``submitFirstTurn`` sets it; a case whose premise is a send pending before the first turn sets it itself. */
let replySignalLive = false;

/** Arm the call path (``submitTranscript``), the way ProfileChatTab's meeting branch does. */
function armCall(options: Partial<ArmOptions> = {}): void {
  replySignalLive = false;
  const replyActive = options.replyActive;
  armConversationMode({
    agentId: 'thread-host',
    submitTranscript,
    canListen: () => true,
    ...options,
    ...(replyActive === undefined ? {} : { replyActive: () => replySignalLive && replyActive() }),
  });
}
```

SEARCH
```ts
async function submitFirstTurn(): Promise<void> {
  t0 = Date.now();
  await captainSpeaks('status report');
  expect(submitTranscript).toHaveBeenCalledTimes(1);
```
REPLACE
```ts
async function submitFirstTurn(): Promise<void> {
  t0 = Date.now();
  await captainSpeaks('status report');
  replySignalLive = true; // the first turn has been sent: from here the reply can be pending
  expect(submitTranscript).toHaveBeenCalledTimes(1);
```

- With no `replyActive` given (T4, T7, H7), `armCall` passes none, as before.
- T1 to T7, T9 and T10 keep every step and assertion. The base controller never read the predicate when the first turn was spoken, and the wrapper skips the case's predicate there too. From the first look on (1 s later) the wrapper equals the case's predicate, so T1, T2, T3, T6, T9 and T10's `toHaveBeenCalled` and T9's poll count read the same calls as at the base. T6's predicate still throws from the first look, and `_turnPending` catches it.

*T8:*
- Rename it `a_captain_utterance_during_the_hold_is_held_and_sent_after_the_bound`.
- Comment: `// T8 (section 4), updated by BF-1088 (#2183): an utterance while the reply signal says pending is held, not submitted at once; with the signal stuck true it goes 4 s after the last trusted look (179 s), 3 s after the 180 s bound.`
- Steps: first turn; at 100 speak `and one more thing`, 1 submit, armed. At 182: 1. At 183: 2, second call `and one more thing`. At 250: armed. At 391: armed. At 393: released.
- Why those times: the hold ends at the bound, the last trusted look is at 179 s, and the text goes at 183 s. The new turn's bound runs to 363 s, its last trusted look is at 362 s, and the release comes at 392 s.
- Red without the change: it submits at 100.

**File 4, amended: `ProfileChatTab.audioControl.test.tsx`, Q1.** Added inside `describe('BF-1025 S1 …')` after R-UI5 (`:1224`).

| Case | Name and steps | Green guard because |
|---|---|---|
| Q1 | `the_call_arm_submit_during_a_pending_send_posts_nothing_and_after_it_posts`: premise of §1 item 1. A 1:1 live call like R-UI1 (`:1139-1146`); `network.chatJson` deferred. `submitTranscript('one')` gives `typedChatPosts()` 1. `submitTranscript('two')` and flush: still 1. Resolve; wait for `replyActive()` false. `submitTranscript('three')`: 2 | the send path is unchanged, and it is why the controller must hold |

## 5. Enumeration (for the reviewer)

- **Arm callers in production:**
  - `ProfileChatTab.tsx:2297` (call arm; the only one that passes `submitTranscript`) and `:2516` (1:1 non-call; it passes neither `submitTranscript` nor `replyActive`, R-UI5 `audioControl:1216-1224`). With neither option given, the hold condition is false, so that arm's transcripts take today's path unchanged.
  - The press-to-talk path does not arm the controller.
- **Tests that run the real controller with `replyActive`:** `conversationController.replyHold.bf1025.test.ts` and File 1 (new). Both arm through `armCall`.
  - At the base, T1, T3, T5 part 2, T8 and T9 of the BF-1025 file armed with the signal already true before their first turn. Under E6 that first utterance is held (M1 hard stop: 14 of 22 red at `submitFirstTurn`). File 3's helper edit makes the signal read false until the first turn is submitted, as an idle call's `sendingRef` does.
  - After the first turn, T8 is the one case that speaks again while the signal is true; it is amended.
  - T5 part 2 speaks again only as echo (`canListen` false), which comes before the hold.
  - H6 is the one case whose first utterance meets a true signal (it sets `replySignalLive` itself).
  - In File 2 the voice and `useMeetingVoice` doubles never raise `ttsActiveRef` or `speakingAgentId` (`audioControl:20-21`, `:61-66`), so the signal there is `sendingRef` alone. It is false at each case's first utterance and true at `two`.
  - `audioControl` mocks the controller (`:47-51`).
  - `bf918` arms the real controller without `replyActive` (`:811`).
  - `conversationController.test.ts` arms the real controller with `onStateChange` observers that record, disarm or re-arm (`:690`, `:754-768`, `:772`, `:782-846`, `:854`, `:1018`, `:1040`) and `onTranscript` observers that record (`:201-297`, `:537`, `:962`); none throws (its throws are from `onAgentReply`, `:452`, `:855`). E14 and E15 keep the ownership checks after each observer, so those cases read the same.
- **Files that mock the controller:** they receive a new option and read no new export, so they are unaffected.
- **`?raw` scanners:**
  - There is no scanner of `conversationController.ts`.
  - The `ProfileChatTab.tsx` scanners (`voicewave`, `audioControl`, `threadTranscript`, `a2ui`, `ad1062`, `ad1075`, `voice.balancedEnd`) pin none of `return disposeConversation;`, `meeting conversation state` or `Uploading attachments`.
  - `voicewave:53`'s regex (`submitTranscript … sendTextRef.current`) and `:72-74` (the dependency array) still match.
- **Exact `Uploading attachments...` queries:** `crewSession.test.tsx:276`, `room-attachments.spec.ts:108`. The held line has different text and renders only in a call.
- **The cleanup's `setHeldUtterance(null)`** is the backstop for BF-918's R21 (a coalesced `'inactive'`). No case drives R21 (BF-918 recorded the same), so it has no mutation row.
- **Held text and `_state` (review round 1).** Text is held only after a hold, and every hold leaves the state `silence_pending` with the looks running (`:509`). Held text leaves that state only through a look that sends it (the text is taken first) or through teardown (which drops it), and, before E13, through a rejected earlier submit's return to `listening` (F1). Barge-in leaves only `agent_speaking`, which the call path never enters. A fresh utterance reaches the submit path only when nothing is held. §16, Review round 1, has the enumeration. Review round 2: "every hold leaves the looks running" also assumed that nothing between a state change and the timer's creation throws. A throwing `onStateChange`, or from `silence_pending` a throwing `onTranscript`, broke it; E14 and E15 catch both, and §16, Review round 2, enumerates every other call.

## 6. Mutation table (M3)

**Rules (BF-1064 §6):**
- Count each `old` with `grep -c -F`; it must print 1 in its file. Two rows may share an `old`.
- The baseline passes first.
- Restore the file after every row.
- A kill counts only when the failing test's name is the row's case.
- Record the base tree and each file's sha256. This is the campaign of record.

**Part B1088** = `npx vitest run src/audio/__tests__/conversationController.heldTurn.bf1088.test.ts src/audio/__tests__/conversationController.replyHold.bf1025.test.ts src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx`

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| K1 | ctl | `    && (_heldTranscript !== null \|\| _turnPending(owner, Date.now()))) {` | `    && false) {` | H1 |
| K2 | ctl | K1's `old` | `    && _turnPending(owner, Date.now())) {` | H4 |
| K3 | ctl | `    if (!active && _heldTranscript !== null && now - _idleSince >= Math.min(HELD_TURN_QUIET_MS, timeoutMs)) {` | `    if (_heldTranscript !== null) {` | H2 |
| K4 | ctl | K3's `old` | `    if (!active && _heldTranscript !== null) {` | H2 |
| K5 | ctl | K3's `old` | `    if (!active && _heldTranscript !== null && now - _idleSince >= HELD_TURN_QUIET_MS) {` | H11 |
| K6 | ctl | `` _heldTranscript = _heldTranscript === null ? text : `${_heldTranscript} ${text}`; `` | `_heldTranscript = text;` | H3 |
| K7 | ctl | `  if (_state !== 'silence_pending') _enterSilencePending(owner);` | (empty) | H6 |
| K8 | ctl | `  _idleSince = Date.now(); // the held utterance shows the turn is pending now` | (empty) | H12 |
| K9 | ctl | `  _heldTranscript = null; // BF-1088: a held utterance belongs to the arm that heard it` | (empty) | H5 |
| K10 | ctl | `  if (_state === 'silence_pending' && now - _replyHoldSince >= REPLY_HOLD_MAX_MS) return false;` | (empty) | H4 |
| K11 | ctl | `  if (owner.opts.canListen && !fromHold) {` | `  if (owner.opts.canListen) {` | H10 |
| K12 | ctl | `  _notifyHeld(owner, null);` | `  owner.opts.onHeldTranscript?.(null);` | H9 |
| K13 | ctl | `  _heldTranscript = null; // taken: it is sent once` | (empty) | H2 |
| K16 | ctl | K1's `old` | `    && _state === 'silence_pending' && (_heldTranscript !== null \|\| _turnPending(owner, Date.now()))) {` | H6 |
| K14 | chat | `        onHeldTranscript: (text) => setHeldUtterance(text),` | `        onHeldTranscript: () => undefined,` | X1 |
| K15 | chat | `          if (state === 'inactive') setHeldUtterance(null); // BF-1088: the arm's held text ends with it` | (empty) | X4 |
| K17 | ctl | `      if (_heldTranscript !== null) return;` | (empty) | H13 |
| K18 | ctl | K17's `old` | `      if (true) return;` | H14 |
| K19 | ctl | `  try { owner.opts.onStateChange?.(next); } catch { /* Tier-2 */ }` | `  owner.opts.onStateChange?.(next);` | H15 |
| K20 | ctl | `  try { owner.opts.onTranscript?.(trimmed); } catch { /* Tier-2 */ }` | `  owner.opts.onTranscript?.(trimmed);` | H16 |

(`ctl` = `ui/src/audio/conversationController.ts`; `chat` = `ui/src/components/profile/ProfileChatTab.tsx`. The `\|` in K1, K2 and K16 is a table escape: the file holds a plain `||`.) A mutant may fail more cases than its named one; record the named one.

**Review round 1 (2026-12-17).** K17 and K18 are new. E13 and the comment edits change `conversationController.ts`, so the campaign of record is rerun on the repaired tree for K1 to K13 and K16 to K18. K14 and K15 carry over when the sha256 of `ProfileChatTab.tsx` and of File 2 equal the round-0 record; otherwise rerun them. The H2 rename changes the name recorded for K3, K4 and K13, not the case.

**Review round 2 (2026-12-17).** K19 and K20 are new. E14 to E18 change `conversationController.ts` and W2 adds H15 and H16 to File 1, so the campaign of record is rerun on the repaired tree for every `ctl` row (K1 to K13, K16 to K20); the baseline is 30 passed. K14 and K15 carry over when the sha256 of `ProfileChatTab.tsx` and of File 2 equal the round-1 record; otherwise rerun them. The K19 and K20 mutants turn their case's observer error into an unhandled rejection; a kill still counts only through the named case's failing assertion.

## 7. No browser spec

The cross-seam case (File 2) runs the real component, controller and arbiter, with doubles only at the network, speech-to-text and speech-output edges. A browser run would add nothing that can be checked without a real microphone. Real speech and timing are the Captain's live check (§13).

## 8. Milestones (each Builder delegation at about 150 tool calls or fewer; tests first)

Run from `ui/`.

| M | Files | Commands | Commit body records |
|---|---|---|---|
| M1 | `conversationController.ts`, File 1, File 3 (helpers and T8) | First File 1 and File 3 on the base controller: H1 to H6, H9 to H12 and T8 red for their §4 reasons; H7, H8, T1 to T7, T9 and T10 green. Then E1 to E9; `npx tsc -b`; `npx vitest run src/audio/__tests__` | each case's red or green; the count before and after; the sha256 of the base and tree `conversationController.ts` used |
| M2 | `ProfileChatTab.tsx`, File 2, File 4 (Q1) | Before editing, grep the seven scanners (§5) for the three strings. File 2 red and Q1 green on M1's tree; then E10 to E12; `npx tsc -b`; `npx vitest run src/components/profile/__tests__ src/audio/__tests__ src/__tests__/ProfileChatTab`; then the whole UI suite `npx vitest run --maxWorkers=2` | the same, plus the whole-suite count |
| M3 | none | the §6 campaign | the campaign of record |
| M4 | Build notes, `PROGRESS.md`, `DECISIONS.md`, ledger pair | §12; `gen_ad_ledger.py --check` | the tracking |
| R1 | `conversationController.ts`, File 1 (T1 to T5), File 3 (T6) | First, File 1 on the base controller (+ the bare constant): H13 red at the count after `two`, H14 green. Then on the candidate controller `a8e20bb3b`: H13 red at the `expectArmed()` after the rejection, H14 and the other 12 green. Then E13 and P2 to P4; `npx tsc -b`; `npx vitest run src/audio/__tests__ src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx`; then §6's rerun. Documents: §12 as amended, `check_decisions_entry_bf1088.py`, `gen_ad_ledger.py --check` | each case's red or green on each controller; the sha256 of the base, candidate and repaired controller; the campaign of record |
| R2 | `conversationController.ts`, File 1 (W1, W2) | First, File 1 on the base controller (+ the bare constant): H15 red at the count after `two` (2), H16 red at the count after `two` (1). Then on the candidate controller (`939da19cf`): H15 red at the count at 48 (1), H16 red at the count after `two` (1), the other 14 green. Each red run also reports the observer's error as an unhandled rejection: expected. Then E14 to E18; `npx tsc -b`; `npx vitest run src/audio/__tests__ src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx`, which must report no unhandled error; then §6's rerun. Documents: §12 as amended, `check_decisions_entry_bf1088.py`, `gen_ad_ledger.py --check` | each case's red or green on each controller, and the unhandled rejections the red runs report; the sha256 of the candidate and the repaired controller; the campaign of record |

- **Fake timers.** If `shouldAdvanceTime` fake timers do not work with RTL's `waitFor` in File 2, use real timers with a 20 s per-case timeout and real waits of the same lengths. Record that as a departure.
- **Resuming M1 after the 2026-12-17 hard stop.** The tree holds E1 to E9, File 1 and the amended T8. Apply File 3's two helper edits to both files, and H6's `replySignalLive = true`. Rerun the base step against the base controller: save the tree's `conversationController.ts`, put `efbc202d3`'s in place, run File 1 and File 3, restore the tree's file and confirm its sha256 is unchanged. Then run on the tree: 22 of 22 green. No `git stash`.
- **Leftovers (AD-1359).** Nothing is expected to become unused. List every judgement you made where this prompt is silent.
- **Departures.** A departure that amends a §4 case or a §6 row amends that row in the same edit.

## 9. What does not change

- `sendText` and every path inside it.
- The non-call 1:1 arm. E14 and E15 change only what a throwing `onStateChange` or `onTranscript` does (it is caught, and the transition or the turn completes); no production observer throws, so its behaviour is unchanged (§2, When an observer throws).
- `replyActive`, `canListen`, the release time and its bound.
- `useMeetingVoice`.
- The echo gate and barge-in.
- A rejected submit with nothing held returns the call to `listening`, as before (H14). A held send that is rejected is lost, as any rejected submit is (§2).
- BF-1025's release behaviour: T1 to T7, T9 and T10 keep their steps and assertions. Only the shared helpers change: `armCall`'s `replyActive` reads false until `submitFirstTurn` has submitted the first turn (§4 File 3). At the base no case's assertion depended on the signal at the first utterance.

## 10. Follow-ups and inheritance

**#1959 slice 2 inherits §2's rule.**
1. The "turn over" signal stays `replyActive`. S2 may make it gapless (a group-batch token, the 1:1 in-flight speech key) and then shrink `HELD_TURN_QUIET_MS`, which lives in one place.
2. `canListen`, `_refreshSilenceTimer`, the barge-in detector and its thresholds, `CONVERSATION_SPEECH_END_HANGOVER_MS`, `REPLY_HOLD_MAX_MS` and the release time are unchanged.
3. S2 decides whether an utterance that barges in waits out the quiet window or goes at once.
4. S2's cues may reuse `onHeldTranscript`.
5. Dropping held speech at the end of an arm is S2's "released" cue to say.

**Considered, deferred:**
- A cancel button on the held line.
- Restoring held text whose send is rejected: it would need its own bounded retry policy (§2, When a submit fails; review round 3, R3-1).
- Checking `silenceTimeoutMs` in the controller: only injected options fall outside the timing domain, and the call arm checks its own (§2, The timing domain; review round 3, R3-2).
- A throwing `historyProvider` rejects `_onTranscript` before its submit, loses that utterance and leaves the state `transcribing` with no timer: today's behaviour for every utterance, held or not (injected only; the call arm's `historyProvider` reads the store). It cannot strand held speech: a later hold enters `silence_pending` from `transcribing` and starts the looks. `onTranscript` is now caught (E15).
- The two `'inactive'` notifications (`_notifyInactive`, the pre-emption microtask) still call `onStateChange` without a catch, as at the base. Teardown has already dropped held text and stopped the timer, so a throw there cannot strand speech.
- The non-call conversation arm posting a second utterance concurrently (`conversationController.ts:433-438`). Both turns are delivered, so it is not a drop.

## 11. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1088 (#2183), UI only. In a call, speech that arrives while the agent's turn is pending was dropped by `sendText`'s busy guard. The conversation controller now holds it and joins later utterances to it. `ProfileChatTab` shows `Held until the reply ends, then sent: "<text>"`. The controller sends the text as the Captain's next turn at the first release-timer look that finds the turn over and at least min(4 s, release time) since the quiet clock last restarted (a look that found the turn pending, a hold, or a start or refresh of the release timer). When the arm ends, the held text is dropped. An `onStateChange` or `onTranscript` observer that throws is caught (review round 2). Contract: `prompts/bf-1088-held-call-speech.md`.
>
> **Properties.**
> 1. Production lines change only in `conversationController.ts` and `ProfileChatTab.tsx` (E1 to E19).
> 2. With no `submitTranscript`, or no `replyActive` and nothing held, every transcript takes today's path.
> 3. The echo gate runs before the hold, so an echo is never held. Held speech is not gated again when sent.
> 4. Held speech is sent once, in order, as one turn. It is never sent while the signal says pending within the bound.
> 5. The send check comes before the release check, so with a release time above 0 a look never releases the mic while speech is held (§2, The timing domain).
> 6. Every arm end goes through teardown, which drops held text without calling back. The chat clears the line on `'inactive'` and in cleanup.
> 7. Inside the tick, `_turnPending` equals the replaced expression, so BF-1025's release timing is unchanged.
> 8. A throwing `onHeldTranscript` cannot lose or block the turn.
> 9. `ProfileChatTab` reads no new export from the controller.
> 10. Each §6 `old` occurs exactly once.
> 11. The hold applies in every state, including `listening` before the arm's first turn (a typed send pending; an arm re-created mid-turn). Past the echo gate the signal is true only while a send is pending, and the send path would drop the turn. The hold enters `silence_pending`, so the 180 s bound runs from it.
> 12. In both controller test files, `armCall`'s `replyActive` reads false until `submitFirstTurn` has submitted the first turn (only H6 sets it earlier). T1 to T7, T9 and T10 keep their steps and assertions.
> 13. A submit that rejects while speech is held leaves the state `silence_pending` and the looks running, so the held text is still sent (E13, H13). With nothing held it returns to `listening` as before (H14). A held send that rejects is lost, as any rejected submit is.
> 14. A throwing `onStateChange` or `onTranscript` is caught (E14, E15), so a transition or a turn always completes and every hold leaves the looks running; the ownership checks after each observer are kept (H15, H16). No production observer throws, so the non-call 1:1 arm behaves as before.
>
> **Ask the reviewer to:**
> - check a hold that lands while an earlier submit is in flight (`transcribing` or `submitted`);
> - check the §2 timing statement against E7 and E8;
> - check whether a 4 s window covers the gap between a reply's arrival and its first audio, and between two crew replies (`ProfileChatTab.tsx:1982`, `:2037-2057`; `useMeetingVoice.ts:141-175`);
> - check that the non-call 1:1 arm is untouched;
> - check that the helper edit in `conversationController.replyHold.bf1025.test.ts` changes no case except through the signal before the first turn, and that an idle call's signal does read false there (`ProfileChatTab.tsx:2312`, `:2314`).
>
> **Tags.** Severity, reach, regression and size, as before.
>
> **Consumers.** Both arms of `ProfileChatTab`; the 1:1 and group send paths; the controller test files (§5); `ProfileChatTab.bf918.test.tsx` (real controller, non-call arm); `conversationController.test.ts`, whose `onStateChange` observers disarm or re-arm inside the call.
>
> **Live probes.** None.

## 12. Tracking (M4, in this order)

**Verify-first on the base.** `PROGRESS.md:3` starts `**BF-1029 slice 1 (2026-12-17), #1964`, and `grep -c -F "### BF-1029 slice 1 -- " DECISIONS.md` prints 1. If either fails, put the entries at the top and report it.

1. **This prompt:** append `## Build notes` with the campaign of record and any departures.
2. **`PROGRESS.md`:** a new top entry above BF-1029 slice 1, using the host's local date: `**BF-1088 (<date>), #2183 -- in a call, what the Captain says while a reply is pending is held and sent as his next turn, never dropped.**` Bullets:
   - Cause (§1);
   - Change (§2; rebuild `ui/dist`, no restart);
   - Tests: "§4's counts; the mutation campaign of record";
   - The Captain sees: `Held until the reply ends, then sent: "..."` above the composer, then, at the default release time, his words go 3 to 5 s after the reply ends, provided he says nothing more after it ends; anything more he says then joins the held words and restarts the wait, and they go 4 to 5 s after the held line last changes;
   - #1959 slice 2 inherits the rule;
   - Contract path.
3. **`DECISIONS.md`:** directly under `## Era V — Civilization (Phases 31-36)` (`:11`), above BF-1029 slice 1. ASCII:

   ### BF-1088 -- in a call, the Captain's speech while a reply is pending is held, shown and sent as his next turn after a quiet window (<date>, #2183)
   - **The rule.** In a call, an utterance heard while the agent's turn is pending (a reply on its way or being spoken, trusted for at most 180 s after his last turn), or while earlier speech is held, is held by the conversation controller, joined in order, and shown above the composer. It goes as the Captain's next turn at the first look that finds the turn over and at least min(4 s, release time) since the quiet clock last restarted (a look that found the turn pending, a hold, or a start or refresh of the release timer). The times that follow are for a call's release time (1 to 300 s, as the call checks it) and timers that fire on schedule. At the default release time (any release time of 4 s or more) held speech goes 3 to 5 s after the turn ends, and with a release time r under 4 s at least r - 1 s and less than r + 1 s after it, provided nothing restarts the quiet clock after the turn ends; in a call, within the 180 s bound, only more held speech can, and each utterance held after the turn ends restarts the clock, so the speech then goes at least W and less than W + 1 s after the last of them, W being min(4 s, release time). It goes before the mic can be released, and neither a failed earlier send nor a state or transcript callback that throws can strand it. Ending the call, another tab taking it, switching agent or press-to-talk drops it. While a reply plays, speech stays echo-gated until barge-in (#1959 slice 2), which inherits this rule.
   - **Why.** The send path drops a turn while a reply is pending, and since BF-1025 slice 1 the mic stays open through the 19 to 41 s turn start, so the Captain's words were lost with no sign. The quiet window is needed because the turn signal reads false during speech synthesis, and a new turn sent then cuts the crew's spoken replies short.
   - **Not covered.** A cancel for held speech; a gapless turn signal (slice 2 of #1959); held speech past the 180 s bound while the send path is still busy is dropped as before; a held send that the send path rejects is lost, as any rejected send is (the call arm's send never rejects today).
   - **Rejected.** Folding into the pending turn (needs a server-side cancel of the in-flight turn); dropping with a "not sent" note (he repeats himself); sending when the reply arrives (cuts the crew's speech short); a queue in the chat component keyed on its busy flag; handing dropped speech to the composer.
4. **`docs/development/roadmap.md`:** no row. The Bug Tracker table stops at BF-927, and the issue is the record.
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`.
6. **One documents commit:** stage by path; never `git add -A`.
7. **Verify:** `gen_ad_ledger.py --check` exits 0.

## 13. PR text rules

**Subject:**
- No `AD-` or `BF-`, and none of close, fix or resolve.
- Example: `HXI calls: speech during a pending reply is held and sent next`.

**Body:**
- UI only; rebuild `ui/dist`, no vessel restart.
- Decided by the Architect:
  - hold, show and send as the next turn;
  - the 4 s quiet window and why;
  - an arm end drops held speech;
  - #1959 slice 2 inherits the rule.
- Review rounds and `Size findings: <n>`.
- The broad gate's label `bf-1088`, its kind and its worker count.
- The live check below.
- `Refs #1959` appears with no closing word before it.
- The body ends with exactly `Closes #2183.`

**Commit messages** end with `Refs #2183`.

**Pre-push scan (the orchestrator).** Each must print nothing:
- `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"`
- the same `grep` over the PR title, and over the PR body file with its final `Closes #2183.` line removed.

**The live check (the Captain's actions, not decisions):**
1. Rebuild `ui/dist`.
2. In a call with Ezri in conversation mode, say something. While she is thinking, say a second thing: `Held until the reply ends, then sent: "..."` appears above the composer.
3. With a release time of 4 s or more (the default is 30 s): after her reply has been spoken, and if he says nothing more, about 3 to 5 s later the second thing is sent and she answers it. Anything more said after her reply joins the held words and restarts the wait: they go about 4 to 5 s after the held line last changes.
4. Say something while she is thinking and hang up: the line disappears and nothing more is sent.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 14. Acceptance criteria

1. Each §6 `old` prints 1 with `grep -c -F` in its file.
2. `git diff --name-only origin/main...HEAD` lists exactly the 11 files of §4.
3. All M1 and M2 commands exit 0, and the cases in §4 pass. Report the whole-suite count measured at M2.
4. The campaign of record shows every §6 row killed by its named case.
5. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1088 -- " DECISIONS.md` prints 1.
6. The broad gate is green with a receipt: `scripts/run_test_gate.py --label bf-1088 --receipt logs/gates/bf-1088.receipt.json`.
7. The §13 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Prior Art and Blind Spots

**Prior art:**
- **External:**
  - LiveKit Agents handles speech that arrives during a speculative reply by discarding that reply and generating a new one with the new context ([turns](https://docs.livekit.io/agents/logic/turns/), [turn detection](https://docs.livekit.io/agents/build/turn-detection)). That is the "fold" option. Rejected here: ProbOS has no cancel for an in-flight turn (main lane). Considered, deferred.
  - The external review is limited to one search because this is a bug fix. `docs/research/reference-projects.md` was not reviewed.
- **Internal:**
  - AD-985's fire-and-forget submit (`conversationController.ts:82-94`) is the root of the drop.
  - BF-1025 S1's `replyActive` and its bound are reused unchanged.
  - BF-918's R21 (coalesced `'inactive'`) explains the cleanup clear.
  - AD-1062's greet token (`ProfileChatTab.tsx:1799`) is why sending in a synthesis gap cuts speech short.
  - `docs/research/universal-agent-activation-research.md:305` lists strict turn-taking, which this keeps.

**Blind spots found and settled:**
1. The synthesis gap in `replyActive`: settled by the quiet window (§1 item 3).
2. Order inversion when speech arrives past the bound while text is held: settled by joining (H4).
3. Speech with no turn yet while a typed send is pending, or after the arm is re-created while a reply is pending: it is held, not submitted, because the send path would drop it. The hold enters `silence_pending` (H6; K16 pins the hold outside `silence_pending`).
4. A release time under 4 s: the window is capped at the release time (H11).
5. A turn shorter than one look: the hold itself marks the turn pending (H12).
6. Two tabs: only the tab that plays the call keeps a mic (BF-1027), so only one tab holds.
7. Text the Captain types while speech is held: a typed send that lands inside the window goes first, and the held speech follows its reply. Send order is kept and nothing is lost.
8. The test harness's reply signal before the first turn (found at the M1 hard stop, 2026-12-17). T1, T3, T5 part 2, T8 and T9 of the BF-1025 file armed with the signal already true, which an idle call never shows, so E6 held their first turn. Settled in the harness, not the product (§4 File 3).
9. A submit that rejects while speech is held (review round 1, F1). Before E13 the rejection returned the call to `listening`, the looks stopped, and the held text waited for another event or the arm's end. E13 leaves the looks running (H13). A rejected held send is lost, as any rejected submit is (§2).
10. Latency statements on the wrong clock (review round 1, F2; review round 2, R2-2). The quiet clock restarts at each look that finds the turn pending, at each hold, and at each start or refresh of the release timer (entering `silence_pending` after a submit completes or at a hold, and an echo drop's refresh), so anything that restarts it after the turn ends moves the send later. In the call arm, within the bound, only more held speech can. §2's statement carries that proviso and every technical copy uses it; the Captain-facing copies (§12 item 2, §13) describe the call arm at a release time of 4 s or more, inside the timing domain (§2).
11. An observer that throws (review round 2, R2-1). A throwing `onStateChange` left the state changed and the rest undone: after a submit, `silence_pending` with no looks, so a later hold, which starts the looks only from another state, left its text waiting for the arm's end. A throwing `onTranscript` did the same from `silence_pending`. Both are now caught (E14, E15; H15, H16). §16, Review round 2, enumerates every other call between a state change and the timer, and between taking held text and its submit.

## 16. Verified Against Codebase (2026-12-17, `efbc202d3`, tree `0d80c17a`; the work tree's HEAD tree is the same)

```
conversationController.ts
  :33   (call path, ``replyActive`` given: the 30s counts only quiet after the agent's turn; BF-1025 S1)
  :91-94  submitTranscript?: ( text: string, history: ... ) => Promise<void>;
  :103-110  replyActive doc; replyActive?: () => boolean; /** Defaults; tests override. */
  :131-133  _replyHoldSince / _idleSince / _opts
  :171  const REPLY_POLL_MS = 1000;   :175  export const REPLY_HOLD_MAX_MS = 180_000;
  :226  if (_state === next) return true;
  :276-280  armConversationMode tears down first   :308-321 onPreempted -> _enqueuePreemptedInactiveNotification
  :346  _whisperUnsubArmed = armWhisperStt();
  :390  async function _onTranscript(owner: ControllerOwner, text: string): Promise<void> {
  :400-408  canListen gate -> _refreshSilenceTimer   :420-431 submitTranscript branch -> _enterSilencePending
  :454  only _setState(owner, 'agent_speaking') (fetch path)   :465-469 end of _onTranscript, markAgentReplyComplete doc
  :488-489  const replyActive = owner.opts.replyActive; if (replyActive === undefined) {
  :502-521  tick: _state check, active expression, idle, release, setTimeout(tick, REPLY_POLL_MS)
  :528-531  _refreshSilenceTimer no-ops when _silenceTimer === null
  :649-652  _opts = null; _agentId = null; _lease = null; _state = 'inactive';
  :656-657  _notifyInactive(oldOpts, ...) when shouldNotifyInactive
ProfileChatTab.tsx
  :146-149  conversationSilenceTimeoutMs: 1000..300000 else 30000
  :410-411  const [sending, setSending] / const [listening, setListening]
  :536  const sendingRef = useRef(false);   :1286-1288 sendingRef.current = sending
  :1418  const showTranscript = !(meetingActive && !meetingChatVisible);
  :1781  if ((!text && pendingAttachments.length === 0) || sending || progressSendRef.current) return;
  :1796  setSending(true);   :1799 greetTokenRef.current += 1;
  :1982  setSending(false); (group, before the reveal)   :2027-2030 ownsSpeech   :2040 shouldContinue
  :2105  message: text || '(attachment)',   :2110 fetch(`/api/agent/${requestAgentId}/chat`
  :2256  setSending(false); (finally)   :2262 sendTextRef.current = sendText;
  :2285-2329  meeting arm: canListen :2312, replyActive :2314, submitTranscript :2320-2323, return disposeConversation :2328
  :2507-2524  1:1 arm onStateChange/'inactive' and cleanup (BF-918 pattern)
  :2796-2799  Attachment chips / Uploading attachments... status
useMeetingVoice.ts
  :141-148  shouldContinue (settles when the hook's shouldContinue is false)   :164-168 onSpeakingChange
voiceActivity.ts  (C's premise)
  :528 _flushSpeechForReopen()   :535-546 flush closes an utterance before a reopen   :764-769 stopVoiceActivity has no tap reset
hearingLink.ts:39  stopVoiceActivity();   git log: 092f87de1 (AD-1378 UH1)
Tests
  replyHold.bf1025:87-111 t0, armCall, captainSpeaks, submitFirstTurn (base); :280-298 T8   audioControl:47-51 controller mock, :1098-1111 emitSpeech/typedChatPosts, :1138-1173 R-UI1, :1216-1224 R-UI5
  bf918:33-49 STT/VAD doubles, :132-134 captainSays, :811 direct arm   voicewave:53, :72-74, :81
```

### Absence Verified (2026-12-17)

```
CLAIM: only ProfileChatTab arms the controller in production
RUN:   Grep 'armConversationMode\(' ui (non-test)
FOUND: ProfileChatTab.tsx:2297, :2516 (definition conversationController.ts:266)
HOLDS: yes

CLAIM: only the meeting arm passes submitTranscript
RUN:   Grep 'submitTranscript' ui/src excluding __tests__
FOUND: conversationController.ts:91 (type), :420-422 (use); ProfileChatTab.tsx:2320
HOLDS: yes

CLAIM: only replyHold.bf1025 runs the real controller with replyActive (true at the base; File 1 is the second such file, see Amendment)
RUN:   Grep 'replyActive' ui/src/**/__tests__ (count)
FOUND: replyHold.bf1025 26; audioControl 11 (controller mocked at :47-51)
HOLDS: yes

CLAIM: no scanner pins conversationController.ts or the changed ProfileChatTab lines
RUN:   Grep 'conversationController\.ts\?raw' ui/src; Grep 'disposeConversation|meeting conversation state|Uploading attachments' ui
FOUND: no scanner; only ProfileChatTab.tsx itself, crewSession.test.tsx:276/286, room-attachments.spec.ts:108/112
HOLDS: yes

CLAIM: the new names do not exist yet
RUN:   Grep 'HELD_TURN_QUIET_MS|bf1088|BF-1088|onHeldTranscript|heldUtterance' ui
FOUND: none
HOLDS: yes

CLAIM: the call path never enters agent_speaking
RUN:   Grep "'agent_speaking'\)" conversationController.ts
FOUND: :232/:234 (_setState bookkeeping), :371, :454 (fetch path only), :473
HOLDS: yes

CLAIM: no browser spec drives conversation mode
RUN:   Grep 'hxi_chat_mic_mode|conversationController' ui/e2e
FOUND: meeting-avatars.spec.ts:123, :505 (both 'ptt')
HOLDS: yes
```

### Amendment (2026-12-17, M1 hard stop)

**What failed.** The orchestrator ran the work tree (`run_capped`, 2.3 s) with E1 to E9 applied and the base harness. 14 of 22 cases were red, each at `submitFirstTurn`'s `expect(submitTranscript).toHaveBeenCalledTimes(1)` (got 0):
- File 1: H1 to H5 and H8 to H11.
- File 3: T1, T3, T5 part 2, T9 and the amended T8.
- Green: H6, H7, H12, T2, T4, T6, T7, T10.

Cause: `_turnPending` (E7) reads `replyActive()` in every state, and the harness armed with a signal already true before the first turn (`() => true`, `pending45`, T1's `<= 75_000`). H6 and the base T3 gave the controller the same input with opposite expectations.

**Ruling.** E6 and E7 stand: an utterance is held whenever the signal reads true past the echo gate, the first one of an arm included.
```
ProfileChatTab.tsx:2312  canListen: () => speakingAgentIdRef.current == null && !ttsActiveRef.current,
ProfileChatTab.tsx:2314  replyActive: () => sendingRef.current || ttsActiveRef.current || speakingAgentIdRef.current != null,
ProfileChatTab.tsx:1781  if ((!text && pendingAttachments.length === 0) || sending || progressSendRef.current) return;
conversationController.ts (tree) :509 if (_state !== 'silence_pending') _enterSilencePending(owner);  :564 if (!refresh) _replyHoldSince = enteredAt;
```
The harness was wrong. It is fixed in the two helpers (§4 File 3), and K16 pins the ruling.

**Builder's experiment** (reverted; hashes restored). The same helper change gave 22 of 22 green, with every H time and T8's amended times as written.

**Corrections.** §5's "T8 is the one case that speaks a second time while the signal is true" held only after the first turn. §9's "T1 to T7, T9 and T10 run unchanged" now means their steps and assertions are unchanged under the edited helpers.

**Consumers re-traced.**
```
Grep 'replyActive' ui/src/**/__tests__ (count): replyHold.bf1025 26, heldTurn.bf1088 15, audioControl 11 (controller mocked :47-51)
Grep 'submitTranscript' ui/src/**/__tests__ (count): hangover.bf1025 1, conversationController 2, group 15, voicewave 2 (?raw :53), bf918 1 (:814, arm without replyActive), audioControl 13, replyHold 13, heldTurn 46
grep -c -F K1's old (tree controller): 1     grep -c -F K7's old: 1
```
Arms without `replyActive` take today's path: `_turnPending` returns false (`:495`) and nothing can be held.

### Review round 1 (2026-12-17, candidate `a8e20bb3b`)

```
conversationController.ts (candidate)
  :441-449  submitTranscript try/await; catch: if (!_owns(owner)) return; _setState(owner, 'listening'); return;
  :505-513  _holdTranscript: held set; if (_state !== 'silence_pending') _enterSilencePending(owner); _idleSince = Date.now();
  :516-523  _sendHeld: _heldTranscript = null before void _onTranscript(owner, text, true)
  :566-585  tick: :569 state check; :575 send check before :579 release check
  :716      teardown: _heldTranscript = null
ProfileChatTab.tsx :2321-2324  submitTranscript: async (text) => { const send = sendTextRef.current; if (send) void send(text); }
grep -c -F "await owner.opts.submitTranscript(trimmed, history);" ctl: 1
grep -c -F "if (_heldTranscript !== null) return;" ctl (candidate): 0     grep -c -F "if (true) return;": 0
```

CLAIM: held text leaves silence_pending only by a send, teardown, or (before E13) a rejected submit's return to listening
RUN:   Grep "'agent_speaking'|'listening'|'transcribing'|'submitted'|_state = " conversationController.ts; Grep "_onTranscript\(" (callers :363, :522)
FOUND: :349 (queued arm, after :289 teardown), :379 (arm start), :397 (barge-in, from agent_speaking only), :435/:439 (nothing held, or fromHold after the take), :447 (F1), :462/:469/:486 and :475 (fetch path: nothing held), :717 (teardown)
HOLDS: yes

CLAIM: no test rejected a current owner's submitTranscript before H13 and H14
RUN:   Grep 'mockRejected|reject\(|Promise.reject|rejects' ui/src/audio/__tests__ (conversationController*); Grep reject in the group file
FOUND: conversationController.test.ts:435 (fetch), :578/:607/:668 (stale fetch), :693 (stale submit: returns at !_owns before E13's line); group: none
HOLDS: yes

### Review round 2 (2026-12-17, candidate `5b6a0fdbf`, code `939da19cf`)

```
conversationController.ts (candidate)
  :241-267  _setState: _state = next (:245); :255 owner.opts.onStateChange?.(next), no catch; :257-265 listeners in try/catch
  :435-437  _cancelSilenceTimer(owner); ...; owner.opts.onTranscript?.(trimmed), no catch
  :512-520  _holdTranscript: if (_state !== 'silence_pending') _enterSilencePending(owner)
  :552-594  _enterSilencePending: _setState (:554) before _cancelSilenceTimer (:556) and the timer (:561, :593); _idleSince = enteredAt (:572)
  :578-580  tick: active = _turnPending(...); if (active) _idleSince = now
  :600-603  _refreshSilenceTimer -> _enterSilencePending(owner, true)
ProfileChatTab.tsx (candidate) :2313 canListen; :2315 replyActive; :2321-2324 submit; :2327-2330, :2514-2520 onStateChange; :2375-2377 onTranscript
```

CLAIM: on the call path only `onStateChange` (in `_setState`) and `onTranscript` can throw between a state change and the timer's creation, or between taking held text and its submit, and leave `silence_pending` with no looks
RUN:   Grep `opts\??\.[a-zA-Z]+(\?\.)?\(|_attachBargeInDetector\(|_stopSpeaking\(|_arbiter\w+\(|armWhisperStt\(|_subscribePcm\(|_onWhisperTranscript\(|replyActive\(\)|l\(next\)|listener\('inactive'\)` conversationController.ts
FOUND: :215 (agent_speaking only), :255, :260 (caught), :306/:319/:363/:365/:381 (before any subscription), :394 (caught), :420 (before any change), :437, :441 (leaves `transcribing`), :447 (in try), :484 (fetch path), :505 (caught), :534 (caught), :642/:669 (after teardown), :646/:679/:711 (caught), :727 (after teardown)
HOLDS: yes

CLAIM: the quiet clock (`_idleSince`) restarts only at a hold, a start or refresh of the release timer, and a look that found the turn pending
RUN:   Grep `_idleSince`, `_enterSilencePending` conversationController.ts
FOUND: writes :518 (hold), :572 (entry; callers :458 submit completes, :516 hold, :545 markAgentReplyComplete (agent_speaking only, never on the call path), :602 echo refresh), :580 (pending look)
HOLDS: yes

CLAIM: no test or production observer passes a throwing `onStateChange` or `onTranscript`
RUN:   Grep `onStateChange` ui/src; Grep `throw|toThrow|rejects` conversationController.test.ts; Grep `throw|onStateChange|onTranscript` in the group, hangover, bf918 and bf1088 files
FOUND: conversationController.test.ts throws only from onAgentReply (:452, :855); group and hangover 0; bf918 only the arm at :811; bf1088 only a fixture guard (:264); production at the lines above
HOLDS: yes

CLAIM: no `?raw` scanner reads conversationController.ts
RUN:   Grep `conversationController(\.ts)?\?raw` ui/src
FOUND: 0
HOLDS: yes

### Review round 3 (2026-12-17, candidate `9f8b41693`, code `01b7243bc`)

```
grep -n "silenceTimeoutMs ?? 30000" ui/src/audio/conversationController.ts
  562:  const timeoutMs = owner.opts.silenceTimeoutMs ?? 30000;
grep -n "if (active) _idleSince = now" ui/src/audio/conversationController.ts
  584:    if (active) _idleSince = now;
grep -n "Math.min(HELD_TURN_QUIET_MS, timeoutMs)" ui/src/audio/conversationController.ts
  588:    if (!active && _heldTranscript !== null && now - _idleSince >= Math.min(HELD_TURN_QUIET_MS, timeoutMs)) {
grep -n "now - _idleSince >= timeoutMs" ui/src/audio/conversationController.ts
  592:    if (now - _idleSince >= timeoutMs) {
grep -n "setTimeout(tick, REPLY_POLL_MS)" ui/src/audio/conversationController.ts
  596:    _silenceTimer = setTimeout(tick, REPLY_POLL_MS); // next look
  598:  _silenceTimer = setTimeout(tick, REPLY_POLL_MS); // first look
grep -n "value >= 1000 && value <= 300000" ui/src/components/profile/ProfileChatTab.tsx
  148:  return typeof value === 'number' && Number.isInteger(value) && value >= 1000 && value <= 300000 ? value : 30000;
grep -n "silenceTimeoutMs," ui/src/components/profile/ProfileChatTab.tsx
  2316:        silenceTimeoutMs,   (the call arm; :2366 is the non-call arm, which passes no replyActive)
grep -n "conversation_silence_timeout_ms" src/probos/config.py
  500:    conversation_silence_timeout_ms: int = Field(default=30000, ge=1000, le=300000,
```

CLAIM: outside the dated records, no BF-1088 statement gives a period, rate or cost of a design that was not built
RUN:   rg -n -i "every W|retry|retries" on this prompt, PROGRESS.md, DECISIONS.md, conversationController.ts and the BF-1088 and BF-1025 test files
FOUND (at `9f8b41693`): this prompt :66 and :743 (amended, R3-1) and :1212 (the Review round 1 record); none in the BF-1088 entries of PROGRESS.md or DECISIONS.md; none in ui
HOLDS: yes after the amendment

CLAIM: at r of 0 or less a pending look within the bound releases the mic with speech held
RUN:   read the tick at :582-598
FOUND: active sets _idleSince = now (:584); the send check needs !active (:588); 0 >= r passes (:592); _disarmOwned tears down and drops held text (:729)
HOLDS: yes; recorded in §2 (The timing domain) and §10, not fixed (the call arm passes 1000 to 300000)

### Builder verify-first steps (run on the actual base; report any difference before editing)

1. `git rev-parse HEAD^{tree}` prints `0d80c17a…`, or report the base.
2. Applied in order (E14 to E18 after E13, then E19 and W3), each SEARCH block of §3 occurs once in its file. Applying them to the base must give the files byte for byte.
3. `grep -n "it('a_captain_utterance_during_the_hold_submits_and_restarts_the_hold'" ui/src/audio/__tests__/conversationController.replyHold.bf1025.test.ts` prints `281`.

## Build notes

Written at M4 on 2026-12-17 from the tree at `2716f654c` (M2's commit, branch `fix/bf-1088-held-call-speech-20261217`), the Builders' reports and the orchestrator's own runs. The counts of cases, rows and files are section 4's and section 6's, stated there once; the figures below are measurements, each labelled with its run.

### What was built

| Commit | Milestone | Content |
|---|---|---|
| `faf4b45c0` | this prompt | the Architect's 2026-12-17 draft, written against `origin/main` `efbc202d3` |
| `ae4d33665` | this prompt, revised | the Architect's revision after M1's hard stop (departure 1); no production change |
| `31df0c049` | M1 (Builder `bf1088-m1`) | `conversationController.ts` (E1 to E9), File 1 `ui/src/audio/__tests__/conversationController.heldTurn.bf1088.test.ts`, and in `conversationController.replyHold.bf1025.test.ts` the amended T8 and the two shared helpers `armCall` and `submitFirstTurn` |
| `2716f654c` | M2 (Builder `bf1088-m2`) | `ProfileChatTab.tsx` (E10 to E12), File 2 `ui/src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx`, and Q1 in `ProfileChatTab.audioControl.test.tsx` |

At `2716f654c`, `git log --oneline efbc202d3..HEAD` lists these four. M3 is the orchestrator's mutation campaign and changes no file (section 8); its record is below. M4 is the documents phase: these Build notes, `PROGRESS.md`, `DECISIONS.md` and the ledger pair. `docs/development/roadmap.md` gets no row (section 12 item 4).

The production files (`conversationController.ts` and `ProfileChatTab.tsx`) are the blocks of section 3 byte for byte: the orchestrator applied every SEARCH and REPLACE block to the base and got the Builders' two files exactly. Git blobs at `2716f654c`, first 12 hex digits: `conversationController.ts` `059bc37ab93e`, File 1 `eb0b42f8015f`, `conversationController.replyHold.bf1025.test.ts` `6108a5feb8b5`, `ProfileChatTab.tsx` `ee7506cdd909`, File 2 `43b1cb68bce8`, `ProfileChatTab.audioControl.test.tsx` `bef69b2a67e3`.

Review round 1 repair commits: `939da19cf` (the code and tests: E13, the comment corrections, H13 and H14) and the documents commit above it (the one that carries these notes; a commit cannot name its own hash).

Review round 2 repair commits: `01b7243bc` (the code and tests: E14 to E18, W1 and W2 with the cases H15 and H16) and the documents commit above it (the one that carries these notes; a commit cannot name its own hash).

Review round 3 repair commits: `33404b4b6` (the code: the two comment lines E19 and W3) and the documents commit above it (the one that carries these notes; a commit cannot name its own hash).

### Red first

Each new case was run against the unchanged code before the change: the orchestrator's runs on scratch exports with the new files copied in, which the Builders' runs agreed with. Every red case fails on behaviour, at the assertion named, after its premises held.

**M1: File 1 and the BF-1025 controller file with its helper edit, on a scratch export of the contract commit with the base controller and only the bare constant `HELD_TURN_QUIET_MS` added (File 1 imports it): 11 of the 22 cases red, 11 green.** Each red case fails at the first submit count after its hold, because the base controller submits the speech at once. On the built tree (`31df0c049`): 22 of 22 green.

| Case | On the base controller |
|---|---|
| H1 | red: 2 submits after the hold, expected 1 |
| H2 | red: 2 submits after the hold, expected 1 |
| H3 | red: 3 submits after the two utterances, expected 1 |
| H4 | red: 2 submits after the hold, expected 1 |
| H5 | red: 2 submits after the hold, expected 1 |
| H6 | red: 1 submit after the first utterance, expected 0 |
| H7 | green: a guard (without `replyActive` nothing is held) |
| H8 | green: a guard (an echo is dropped, never held) |
| H9 | red: 2 submits after the hold, expected 1 |
| H10 | red: 2 submits after the hold, expected 1 |
| H11 | red: 2 submits after the hold, expected 1 |
| H12 | red: 2 submits after the hold, expected 1 |
| T8 | red: 2 submits after `and one more thing`, expected 1 |
| T1 to T7, T9 and T10 | green: the existing cases, under the edited helpers (section 9) |

**M2: File 2 and Q1, on a scratch export of M1's commit `31df0c049` with the chat file unchanged: X1 to X4 red (4 failed), Q1 green (`ProfileChatTab.audioControl.test.tsx`: 42 passed).** Each red case fails at `expectHeldLine`'s `getByTestId('bf1088-held-utterance')`, after its premises held: the controller `listening` with one transcript listener, the first POST made, and the second utterance not posted. On the built tree (`2716f654c`): all pass (counts below).

| Case | On M1's tree with the chat file unchanged |
|---|---|
| X1 | red: the held line is not found (in `holdSecondUtterance`, the helper X1 starts with) |
| X2 | red: the held line is not found |
| X3 | red: the held line is not found (in `holdSecondUtterance`; its own steps are never reached) |
| X4 | red: the held line is not found (in `holdSecondUtterance`; its own steps are never reached) |
| Q1 | green: a guard (the send path is unchanged, and it is why the controller must hold) |

### Counts on the built tree

Each is the Builder's run at the milestone named. The baseline is the same command before the new files were added.

| What | Command (from `ui/`) and tree | Result |
|---|---|---|
| types | `npx tsc -b` at `31df0c049` (M1) and at `2716f654c` (M2) | exit 0 both times |
| M1 | `npx vitest run --maxWorkers=2 --cache=false src/audio/__tests__` at `31df0c049` | 52 files and 726 tests passed (baseline 51 files and 714 tests; the difference is File 1's cases, section 4) |
| M2 | `npx vitest run --maxWorkers=2 --cache=false src/components/profile/__tests__ src/audio/__tests__ src/__tests__/ProfileChatTab` at `2716f654c`, before the whole-suite step | 142 files and 1,776 tests passed (baseline 141 files and 1,771 tests; the difference is File 2's cases and Q1, section 4) |
| the seven `?raw` scanners of `ProfileChatTab.tsx` | their seven files by name (section 5), at `2716f654c` | pass; tests per file: `voice.balancedEnd` 10, `a2ui` 14, `ad1062` 12, `ad1075` 7, `audioControl` 42, `threadTranscript` 92, `voicewave` 11; none pins `return disposeConversation;`, `meeting conversation state` or `Uploading attachments` |
| `replyActive` lines per test file, counted again | `grep -c replyActive` per file at `2716f654c` (M4's own count) | `conversationController.replyHold.bf1025.test.ts` 29, File 1 18, `ProfileChatTab.audioControl.test.tsx` 16 |

The `replyActive` figures of section 16's Amendment (26 for the BF-1025 file, 15 for File 1, 11 for `audioControl`) are dated figures taken before the helper edit and before Q1. The helper edit adds three matching lines to each controller file (the BF-1025 file has 26 at `efbc202d3`), and Q1 adds five lines that name `replyActive` to `audioControl` (11 at `efbc202d3`).

### The whole UI suite

The orchestrator's run on the M2 tree (`2716f654c`) in this work tree, `npx vitest run --maxWorkers=2 --cache=false` through the capped runner (a 900 s limit), 631 s: 548 files and 6,501 tests; 547 files passed and 1 failed; 6,499 tests passed, 1 skipped and 1 failed. The one failure is `src/__tests__/IntentSurface.bf812.test.tsx`, "Issue 1378 fixture failure diagnostics > preserves a linked executable selected from the Git common root": `Test timed out in 5000ms` (the test spawns git, in a run that shared the host with other lanes' work). The same file run alone passes, 14 of 14 in 17 s, that test in 243 ms. `src/` and `tests/` (Python) are byte-identical to the base (`git diff --stat efbc202d3 HEAD -- src tests` prints nothing), so the failure cannot come from this change. This is a measurement of this work tree, not the broad gate. It is the dated record of the first candidate; the run after review round 1's repair is in "Review round 1" below.

### Departures

Seven departures from this prompt, numbered; each names what it amends. The Architect's revision `ae4d33665` already amended section 4 and section 6 for the hard stop (departure 1); departure 4 corrects three sentences of sections 4, 5 and 15 at M4.

1. **The M1 hard stop: the harness's reply signal before the first turn.** The M1 Builder applied E1 to E9 as written and returned a finding: E6 holds an arm's first utterance when the reply signal already reads true, and the old harness armed with the signal true before any turn, so 14 of 22 cases were red at the first submit (File 1: H1 to H5 and H8 to H11; the BF-1025 file: T1, T3, T5 part 2, T9 and the amended T8). The orchestrator reproduced it, and the Architect ruled that the hold stands in every state and that the harness was the defect; the 2026-12-17 "Amendment" in section 16 is the record and is not restated here. There is no production change: `armCall`'s reply signal reads false until `submitFirstTurn` has submitted the first turn (the `replySignalLive` flag; H6 sets it itself), in the BF-1025 file and in File 1's copy of the helpers, and row K16 pins the ruling. File 3 is therefore the two helpers and T8, not T8 only. The prompt was already revised, by the commit `ae4d33665`: the header `Revised by` line and sections 2 (the new bullet: the hold applies in every state), 4 (the Counts bullets, File 1's harness bullet, row H6 and File 3's helper text), 5, 6 (row K16 and the table note), 8 (the M1 row and "Resuming M1"), 9, 11 (properties 11 and 12 and the last reviewer ask), 15 (blind spots 3 and 8) and 16 (the test anchors, the `replyActive` row of "Absence Verified" and the Amendment). Amends: sections 2, 4, 5, 6, 8, 9, 11, 15 and 16, in that commit; nothing further at M4.
2. **The base step of "Resuming M1" (section 8).** Section 8 says to save the tree's `conversationController.ts`, put `efbc202d3`'s in place, run File 1 and File 3, and restore the tree's file with its sha256 unchanged. The orchestrator ran the base step on a scratch export (see Red first) instead of by a swap of the tree's controller. Amends: nothing.
3. **The whole-suite run is the orchestrator's, after M2.** Section 8's M2 row and section 14 item 3 put the whole UI suite and its count at M2 and ask the Builder to report it. The lane's rule is that a Builder does not run it (a 900 s run on a shared host), so the orchestrator ran it on the M2 tree after M2's commit; the measurement is under "The whole UI suite" above. Amends: nothing.
4. **Three sentences of sections 4, 5 and 15 are corrected.** Section 4's helper paragraph (File 3), section 5's first bullet under "Tests that run the real controller with `replyActive`" and section 15's blind spot 8 said that every case of the BF-1025 file (or the file's helpers) armed with the signal already true before its first turn. Only T1 (`Date.now() - t0 <= 75_000`), T3, T5 part 2, T8 and T9 did: T2, T5 part 1 and T10 arm with `() => false`, T6's predicate throws, and T4 and T7 pass none. That is the list the hard stop's 14 red cases and the Amendment in section 16 already give, and the three sentences now name those five. Amends: section 4 (File 3, the helper paragraph), section 5 and section 15.
5. **Review round 1.** The Architect revised the contract again after the whole-candidate review of `a8e20bb3b`; the revision is recorded in the header's `Revised by` line and in section 16's "Review round 1" block. Two sentences of sections 0 and 2 that said "once the turn has been over for a quiet window" (found by the documents Builder; the Architect's blocks do not name them) now point to the statement of the quiet clock in section 2: the orchestrator made that pointer edit and no other. Amends: sections 0, 2, 3.1 (E2, E4 and E8), 3.4 (E13), 4, 5, 6, 8, 9, 10, 11, 12, 13, 15 and 16.
6. **Review round 2.** The Architect revised the contract again after the delta review of `939da19cf` (candidate `5b6a0fdbf`); the revision is recorded in the header's `Revised by` line for review round 2 and in section 16's "Review round 2" block. Amends: sections 2, 3.5 (E14 to E18), 4, 5, 6, 8, 9, 10, 11, 12, 15 and 16.
7. **Review round 3.** The Architect's brake decision after the delta review of `01b7243bc` (candidate `9f8b41693`) was continue, with a repair of documents and two comment lines; the revision is recorded in the header's `Revised by` line for review round 3 and in section 16's "Review round 3" block. Amends: sections 2, 3.6 (E19 and W3), 10, 11, 12, 13, 15 and 16.

Nothing else departs from a section 4 case or a section 6 row.

### Readings where this prompt was silent

M1 (File 1, File 3 and the controller):

- File 1 adds premise assertions: a submit count right after each hold, the spy's call lists, `HELD_TURN_QUIET_MS` equal to 4000 and `REPLY_HOLD_MAX_MS` equal to 180000, that the 45 s predicate is false at 47 s, that `canListen` last returned false in H8 and `canListen()` is false in H10, and that the state is `inactive` after the disarm in H5.
- The module-level `onHeld` spy is cleared in `beforeEach`.
- File 1 has a `pending45` helper (section 4 gives its meaning) and omits `expectReleased` and `CONVERSATION_SPEECH_END_HANGOVER_MS` from its copy of the harness, because it uses neither.
- H5's re-arm is `armCall({ replyActive: () => false })` with no callback.
- H6 runs to 10 s before the signal clears.
- T8's old in-body timeline comment was removed because it described the superseded times.
- K6's `old` is read without its leading indent, as Markdown strips one space from both ends of a code span.

M2 (File 2, Q1 and `ProfileChatTab.tsx`):

- File 2 adds premise assertions: `startCall` re-checks `listening` and one transcript listener after a 60-tick flush; `advance` asserts the fake clock moved by at least the requested time; X1 asserts the POST count is still 1 after the resolve and before the advance; `answerFirstChat` asserts the first reply landed in the store; X2 asserts no 1:1 POST; X4 asserts the controller is `listening` after the newer arm; `expectHeldLine` also checks `role="status"`.
- One shared helper, `holdSecondUtterance`, serves X1, X3 and X4 ("X1 up to the line").
- X1's history check is `toContainEqual({ role: 'agent', text: 'First answer.' })`.
- X2's reply is one entry, `{ agent_id, callsign: 'Host', text: 'Group answer.' }`.
- X3 and X4 use a synchronous `act` for `setMeeting` and `armConversationMode`.
- The network double answers later 1:1 turns `Second answer.` and later group turns with no replies, has no PATCH route, and its `system_trigger` branch is unreachable here.
- The copied hoisted mocks drop the controller's three entries and `speakResponse`'s return value, and add `stopSpeaking: vi.fn()` to the `voice` mock.
- `renderProfileChat` returns void.
- Q1 mirrors R-UI1's premise lines and uses a local `submit` helper.
- The describe title and the helper names are the Builder's.
- The held text reaches the send at the fifth look, about 5 s after the hold, so X1's 6000 ms window leaves about 1 s on the fake clock.

### Campaign of record

The orchestrator's campaign of record (section 6's rules), rerun in full after review round 2's repair on that repair's code: **20 of 20 rows killed by the case each row names; 0 restore failures.**

- **Candidate.** `01b7243bce3af0ed14db5b65763d3d694b7b4dea` (tree `6a977470bf5540af97be45d37acc5f8eae4ef348`; `ui` tree `c72542b018b4fc385789f416bebca3132460b7c2`), the round 2 repair's code commit, exported by `git archive` of `ui/` to a scratch directory (1,049 files; `node_modules` a junction into the build work tree's install), run through the capped runner one command at a time. The commit that carries these notes changes no `ui` file. Review round 3 then changed two comment lines (E19 in the controller and W3 in File 1: see "Review round 3"), which no row's `old` contains and which change no code, so this campaign stands for the final code.
- **Command (section 6, Part B1088).** `npx vitest run --maxWorkers=2 --cache=false` on `conversationController.heldTurn.bf1088.test.ts`, `conversationController.replyHold.bf1025.test.ts` and `ProfileChatTab.bf1088.test.tsx`. Baseline (no edit): 30 passed (File 1's 16, the BF-1025 file's 10 and File 2's 4), 8.3 s.
- **Rows.** Each `old` occurs exactly once in its file's blob at the candidate (the spec generator checked that, and that each named case has its name in its test source at the candidate, before it wrote the spec; K2 reuses K1's `old`, K4 and K5 reuse K3's, K16 reuses K1's and K18 reuses K17's). Each row applied its edit to the export, ran the command, and restored the file; the restored bytes hash equal to the candidate's blob (0 restore failures).
- **sha256 of the two mutated production files in the export** (working-tree line endings): `conversationController.ts` `51c6f718f846cc17bb0afffd26b6e856403e0a4054034e64e66a31e4a18670af` (blob `d5c65bfc6c0e`) and `ProfileChatTab.tsx` `88353f2c063688861e7390cf4e8070dd545f6c8eb10b533e3bd97d7856f663ee` (blob `ee7506cdd909`, unchanged since the first campaign). File 2 (`ProfileChatTab.bf1088.test.tsx`) is also unchanged since round 1 (sha256 `859afed5337372fceb73096f36e5bbff91a3a9005de5453de33362e718b2c790`), so K14 and K15 could have carried over; they were rerun with the rest.
- **Earlier campaigns.** The same campaign on `2716f654c` (tree `dfa990a57dcf4840eab7568f9c8ad55e42bf3ba8`): 16 of 16 rows (K1 to K16) killed by the case each names, baseline 26 passed, controller sha256 `d74c99eb7f4981a0852204a4c6e156e357cc8a377b8f371e7b900e5ceb193b64` (blob `059bc37ab93e`). After review round 1's repair, on `939da19cf` (tree `d9d4641695c410f2c71f1d42672cc1b1dcff6526`): 18 of 18 rows (K1 to K18) killed by the case each names, baseline 28 passed, controller sha256 `c8568a10c8b790b61d77e1ab0fd910d22f77f5dec76430c44248dce909c3dd7d` (blob `7f7eff333851`). Each was rerun in full because the next repair changes the controller.
- **How a row is read.** The harness lists at most 12 failing titles per row in its JSON; the table is built from each row's full log, and a row counts as killed only when its named case is among the failing titles. A mutant may fail more cases than its named one (the last column).

| Row | File | Named case | Result of its command | Other cases that also failed |
|---|---|---|---|---|
| K1 | conversationController.ts | H1 | 18 failed, 12 passed | 17 |
| K2 | conversationController.ts | H4 | 1 failed, 29 passed | 0 |
| K3 | conversationController.ts | H2 | 12 failed, 18 passed | 11 |
| K4 | conversationController.ts | H2 | 9 failed, 21 passed | 8 |
| K5 | conversationController.ts | H11 | 1 failed, 29 passed | 0 |
| K6 | conversationController.ts | H3 | 2 failed, 28 passed | 1 |
| K7 | conversationController.ts | H6 | 2 failed, 28 passed | 1 |
| K8 | conversationController.ts | H12 | 2 failed, 28 passed | 1 |
| K9 | conversationController.ts | H5 | 16 failed, 14 passed | 15 |
| K10 | conversationController.ts | H4 | 4 failed, 26 passed | 3 |
| K11 | conversationController.ts | H10 | 1 failed, 29 passed | 0 |
| K12 | conversationController.ts | H9 | 1 failed, 29 passed | 0 |
| K13 | conversationController.ts | H2 | 3 failed, 27 passed | 2 |
| K16 | conversationController.ts | H6 | 2 failed, 28 passed | 1 |
| K14 | ProfileChatTab.tsx | X1 | 4 failed, 26 passed | 3 |
| K15 | ProfileChatTab.tsx | X4 | 1 failed, 29 passed | 0 |
| K17 | conversationController.ts | H13 | 1 failed, 29 passed | 0 |
| K18 | conversationController.ts | H14 | 1 failed, 29 passed | 0 |
| K19 | conversationController.ts | H15 | 1 failed, 29 passed | 0 |
| K20 | conversationController.ts | H16 | 1 failed, 29 passed | 0 |

Rows per mutated file: `conversationController.ts` 18 (K1 to K13 and K16 to K20) and `ProfileChatTab.tsx` 2 (K14 and K15).

### Findings recorded

1. `ProfileChatTab.tsx` imports `stopSpeakingFor` from `voice`; neither File 2's nor `audioControl`'s `voice` mock provides it, and it is reached only on the call-played-elsewhere path, which neither file reaches.
2. X3 would pass without the `'inactive'` clear alone, because the effect's cleanup also clears the line. X4 (a newer arm, no unmount) is the case that needs it, which is why row K15 names X4.
3. The quiet window (`HELD_TURN_QUIET_MS`, 4 s) is a heuristic for the gap between a reply's arrival and its first audio and between two crew replies. A synthesis gap longer than that would let held speech go mid-sequence and cut the remaining spoken replies short (the greet token, `ProfileChatTab.tsx:1799` at `efbc202d3`, line 1800 on the built tree). A gapless signal is slice 2 of #1959's (section 10): recorded, not a finding.
4. An utterance heard in the gap between a reply's arrival and its first audio itself (`replyActive` false, `canListen` true) still goes at once, as before this change: recorded, not a finding.
5. Section 12 item 4 says the Bug Tracker table of `docs/development/roadmap.md` stops at BF-927. It does not: the table (heading at line 1131) holds BF-682 and BF-683 (lines 1143 and 1144), and BF-927 occurs in the roadmap only at line 730, in an AD-753 row. The conclusion stands (no row is added; the issue is the record) and nothing in the roadmap was changed.

### Review round 1

The whole-candidate review of the candidate `refs/review/bf1088-c1` (`a8e20bb3b`) was a GPT-6.1 Sol review. It returned NOT READY on two findings, with `Size findings: 0`. The review's brief and report are not in the repository. The Architect ruled on both findings and revised the contract; departure 5 names what the revision amends.

- **F1 (P2, reached by injected faults only, a regression of this change).** When an earlier `submitTranscript` rejected, the controller's catch path returned the call to `listening` and stranded speech that was held meanwhile: the release timer's looks stopped, and the held text waited for another event or the arm's end.
- **F2 (P3, wording).** Every latency statement ("3 to 5 s after the turn ends", and "at least r - 1 s and less than r + 1 s") assumed that no speech is held after the reply ends, and several comments named the wrong clock.

**The ruling and its reason.** F1 is a regression of this change against the base, so it is fixed here. The fix leaves the state alone: one early return in the catch path when text is held (E13), because every hold has already put the controller in `silence_pending` with the release timer's looks running, and the catch path's return to `listening` was what stopped them. Re-entering `silence_pending` was not chosen: it would restart the quiet clock and the 180 s bound at the moment of the rejection, a clock event that every latency statement would then have to carry, and it would change nothing, because the state is already `silence_pending` whenever text is held. A held send that is rejected stays lost, as any rejected submit is at the base: restoring it would retry every W, and since each retry restarts the quiet clock the mic would never be released. F2 is fixed in the wording only; the algorithm stays. One canonical statement (section 2) carries the proviso that no more speech is held after the turn ends, and the technical copies use it (section 2, `PROGRESS.md` and `DECISIONS.md`); the Captain-facing copies use its short form (section 12 item 2 and `PROGRESS.md`), and section 13's live check carries the same proviso in its own words.

**The repair.** E13 (section 3.4); the comments of E2, E4 and E8 (section 3.1, comments only); the Architect's test edits T1 to T6 (File 1's header comment, its `submitRejectingFirst` helper and the comments of H2 and H4, the new cases H13 and H14, and the comment of T8 in the BF-1025 controller file); the H2 rename to `the_held_text_is_sent_4_s_after_the_turn_was_last_seen_pending`; rows K17 and K18 (section 6); and the contract's amendments C1 to C24, with the same latency statement in `PROGRESS.md` and `DECISIONS.md`. The counts of cases and rows are section 4's and section 6's.

- Red first: H13 and H14, the orchestrator's runs on a scratch export of the candidate with the repaired File 1 and BF-1025 file copied in. On the candidate controller (`a8e20bb3b`): 23 of 24 cases green; H13 red (`expected 'listening' to be 'silence_pending'` at `expectArmed`, called right after the first submit's rejection: the state is `listening`), H14 green. On the base controller (`efbc202d3`) with only the bare constant `HELD_TURN_QUIET_MS` added: 12 red (H1 to H6, H9 to H13 and T8; H13: `expected vi.fn() to be called 1 times, but got 2 times`, because the base submits `two` at once) and 12 green (H7, H8, H14, T1 to T7, T9 and T10). On the repaired tree: 24 of 24 green.
- sha256 of the candidate and the repaired controller: the candidate `a8e20bb3b`: `d74c99eb7f4981a0852204a4c6e156e357cc8a377b8f371e7b900e5ceb193b64` (blob `059bc37ab93e`); repaired, `939da19cf`: `c8568a10c8b790b61d77e1ab0fd910d22f77f5dec76430c44248dce909c3dd7d` (blob `7f7eff333851`), both with working-tree line endings.
- Counts: on the repaired tree (`939da19cf`), the code Builder's runs (`bf1088-r1c`): `npx tsc -b` exit 0; `npx vitest run --maxWorkers=2 --cache=false src/audio/__tests__ src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx` 53 files and 732 tests passed (the same command at the candidate: 53 files and 730 tests; the difference is H13 and H14); the two controller files 24 of 24; File 2 4 of 4.
- Campaign of record: 18 of 18 rows killed by the case each row names, 0 restore failures, on the repaired code (`939da19cf`); it is the second of the earlier campaigns listed under "Campaign of record" above, which review round 2's rerun supersedes.
- The whole UI suite after the repair: the orchestrator's run on the repaired tree (`939da19cf`, `ui` tree `6d7996e304cd3e0a8c27365ee06f4e00fd0532dc`), `npx vitest run --maxWorkers=2 --cache=false` through the capped runner, 579 s: 548 files passed; 6,503 tests: 6,502 passed and 1 skipped (exit 0). The one test that timed out under load in the first run passed.
- The DECISIONS check, run after the documents were edited (`python -B check_decisions_entry_bf1088.py DECISIONS.md prompts/bf-1088-held-call-speech.md 2026-12-17`): `OK: equal to prompt section 12 item 3, directly under Era V, above ### BF-1029 slice 1 --; CRLF only`.
- `gen_ad_ledger.py --check` (`d:/ProbOS/.venv/Scripts/python.exe -B scripts/gen_ad_ledger.py --check`), run after the documents were edited: `AD/BF ledger is current`.

### Review round 2

The delta review of the candidate `refs/review/bf1088-c2` (`5b6a0fdbf`) was a fresh GPT-6.1 Sol review of the delta of the round-1 repair. It confirmed the round-1 repairs and returned NOT READY on two new findings, with `Size findings: 0`. The review's brief and report are not in the repository. The Architect ruled on both findings and revised the contract; departure 6 names what the revision amends.

- **R2-1 (P2, reached only by injected faults, a regression of this change).** A throwing `onStateChange` observer (called in `_setState` after the state is written) left `silence_pending` with no release-timer looks, so a later hold, which starts the looks only from another state, left its text waiting for the arm's end; a throwing `onTranscript` observer did the same from `silence_pending` and lost the utterance. Fixed by E14 and E15.
- **R2-2 (P3, wording).** No statement of the quiet clock named every restart (a start or a refresh of the release timer restarts it too), so the statements were not exact for every option. The algorithm stays; section 2 now carries the canonical clock and a proviso that is exact for the call arm, and the technical copies use it.

**The ruling and its reason.** R2-1 is a regression of this change against the base, and the convergence rule lets a finding be recorded only when it is P2 or lower, reached only by injected faults and not a regression, so it is fixed here. At the base, after a throw in the first turn's `_enterSilencePending`, the next utterance goes straight to submit, and its completion re-enters `silence_pending` and starts a timer, so the base recovers; at the candidate the next utterance is held, `_holdTranscript` sees `_state === 'silence_pending'` and skips the entry, and nothing ever sends it. The Architect enumerated every callback and call of `conversationController.ts` on the call path (section 16, Review round 2). Two can throw between a state change and the release timer's creation, or between taking held text and its submit, and leave `silence_pending` with no looks: `onStateChange` in `_setState` and `onTranscript`. Every other call is already caught, throws before any change of state, timer or held text or at the grant before anything can be held, runs only after teardown or on a path the call never takes, or (`historyProvider`, recorded in section 10) leaves `transcribing`, from which a later hold starts the looks. He chose (a+): catch `onStateChange` (E14) and `onTranscript` (E15) at their call sites, the Tier-2 handling that the neighbouring listener loop and `_notifyHeld` already have, which closes both rows at their source. He did not choose (b), a heal at the hold (`|| _silenceTimer === null`): it cannot save a hold whose own entry throws, after (a+) no input reaches it, so its row would be an equivalent mutant that no case can kill, and a heal at an existing `silence_pending` restarts the 180 s bound, one more clock event to describe. What a throwing observer does, at the base and after: `onStateChange` at the base leaves the state written and skips the listeners, the caller and the timer (at arm the grant callback throws, at `transcribing` the utterance is lost and the state is stuck, at `silence_pending` there is no release timer, and in a call held speech is stranded); after E14 it is caught, the listeners are told, and the transition and its caller complete, with the ownership checks after the observer kept. `onTranscript` at the base loses the utterance, and from `silence_pending` the timer has already been cancelled; after E15 it is caught and the turn is submitted. No production observer throws. R2-2 is fixed in the wording only; the algorithm stays.

**The repair.** E14 to E18 (section 3.5): the two catches (E14 for `onStateChange`, E15 for `onTranscript`) and the comment text of the controller's statement of the quiet clock (E16 to E18, which supersede the comment text that E2, E4 and E8 give); the Architect's test edits W1 and W2 in File 1 (its header comment, and the new cases H15 and H16); rows K19 and K20 (section 6); and the contract's amendments D1 to D16, with the same latency statement in `PROGRESS.md` and `DECISIONS.md`. The counts of cases and rows are section 4's and section 6's.

- Red first: H15 and H16, the orchestrator's runs on scratch exports with the new File 1 copied in. On the round 1 controller (`939da19cf`): 14 of File 1's 16 cases green; H15 red at the count at 48 s (`expected vi.fn() to be called 2 times, but got 1 times`: the throw left no release-timer looks, so the held text was not sent) and H16 red at the count right after `two` (`expected vi.fn() to be called 2 times, but got 1 times`: the throw rejected `two` before its submit); each red run also reports the observer's error as an unhandled rejection, as the Architect's record says (`_onTranscript` is `void`-ed). On the base controller (`efbc202d3`) with only the bare constant `HELD_TURN_QUIET_MS` added: 13 of File 1's 16 cases red (H1 to H6, H9 to H13, H15 and H16) and 3 green (H7, H8 and H14), and with the BF-1025 file (T8 red, its nine other cases green) 14 of the 26 controller cases red and 12 green; H15: `expected vi.fn() to be called 1 times, but got 2 times`, because the base submits `two` at once; H16: `expected vi.fn() to be called 2 times, but got 1 times`, the same throw as above. The code Builder's own run of File 1 and the BF-1025 file before it touched the controller agreed (24 of 26 green, H15 and H16 red). On the repaired tree (`01b7243bc`): the two controller files 26 of 26 green, with no unhandled error.
- sha256 of the round 1 and the repaired controller: round 1, `939da19cf`: `c8568a10c8b790b61d77e1ab0fd910d22f77f5dec76430c44248dce909c3dd7d` (blob `7f7eff333851`); repaired, `01b7243bc`: `51c6f718f846cc17bb0afffd26b6e856403e0a4054034e64e66a31e4a18670af` (blob `d5c65bfc6c0e`), both with working-tree line endings. File 1 at `01b7243bc`: sha256 `e8c52ee94cb4d68bcad74f401e7d053038d9b8957d009c8f2b2fa95a2cadaaca` (blob `42ec6655aee8`).
- Counts: on the repaired tree (`01b7243bc`), the code Builder's runs (`bf1088-r2c`): `npx tsc -b` exit 0; `npx vitest run --maxWorkers=2 --cache=false src/audio/__tests__ src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx` 54 files and 762 tests passed, with no unhandled error (the same command before the edit: 54 files and 760 tests; the difference is H15 and H16); the two controller files 26 of 26; `conversationController.test.ts` 59 of 59 and `ProfileChatTab.bf918.test.tsx` 28 of 28. The orchestrator's `npx tsc -b` in this work tree (17.6 s): exit 0, no output. The orchestrator's three-file command (the campaign's baseline) passed 30 tests: File 1's 16, the BF-1025 file's 10 and File 2's 4.
- Campaign of record: 20 of 20 rows killed by the case each row names, 0 restore failures, baseline 30 passed, on the repaired code (`01b7243bc`): see "Campaign of record" above.
- The whole UI suite after the repair: the orchestrator's run on the repaired tree (`01b7243bc`, `ui` tree `c72542b018b4fc385789f416bebca3132460b7c2`) in this work tree, `npx vitest run --maxWorkers=2 --cache=false` through the capped runner, 498 s: 548 files passed; 6,505 tests: 6,504 passed and 1 skipped (exit 0). Round 1's run had 6,502 passed and 1 skipped; the difference is H15 and H16. A measurement of this work tree, not the broad gate.
- The DECISIONS check, run after the documents were edited (`python -B check_decisions_entry_bf1088.py DECISIONS.md prompts/bf-1088-held-call-speech.md 2026-12-17`): `OK: equal to prompt section 12 item 3, directly under Era V, above ### BF-1029 slice 1 --; CRLF only`.
- `gen_ad_ledger.py --check` (`d:/ProbOS/.venv/Scripts/python.exe -B scripts/gen_ad_ledger.py --check`), run after the documents were edited: `AD/BF ledger is current`.

### Review round 3

The delta review of the candidate `refs/review/bf1088-c3` (`9f8b41693`) was a fresh GPT-6.1 Sol review of the delta of the round-2 repair. It held every runtime property and returned NOT READY on two documentation findings (both P3), with `Size findings: 0`. The review's brief and report are not in the repository. The Convergence rule says to fix both findings, so the round-three brake applied: the orchestrator started no fourth round on its own and asked the Architect for one decision, which was **continue** (a fourth round, a delta review of documents and two comment lines); the decision is recorded on #2183. Departure 7 names what the revision amends.

- **R3-1 (P3, ordinary reach, wording written by the round-1 repair).** The contract said that restoring a rejected held send "would retry every W" (section 2, "When a submit fails", and section 10): the period of a design that was not built, and not exact on the one-second grid of looks.
- **R3-2 (P3, reached only by injected options, wording written by the round-2 repair).** Section 2's "at least W and less than W + 1 s after that restart, whatever the options" excluded a release time of 0, which the controller accepts unchecked (`silenceTimeoutMs`, `conversationController.ts:562`): a hold that starts the timer is sent at the first look, 1 s later, which is W + 1 s and not less. The call arm passes only a whole number of milliseconds from 1000 to 300000 (`ProfileChatTab.tsx:148`).

**The ruling and its reason.** Both are regressions a repair introduced, so neither moves to a follow-up; R3-1 also has ordinary reach; a split would put text known to be wrong into `DECISIONS.md`. The algorithm stays. Section 2 states the timing domain once (the controller takes the release time unchecked; the call arm passes 1000 to 300000 ms), and every other statement of the class that the Architect enumerated either refers to it, is qualified, is exact, is case-specific or is a dated record. The round-1 sentence about retrying "every W" (in "Review round 1" above) stays as that round's record. The enumeration found one further instance that the review did not report, recorded in section 2's timing domain and, as the deferred check of `silenceTimeoutMs`, in section 10, and not fixed: at a release time of 0 or less, a look that finds the turn pending within the 180 s bound releases the mic and drops the held text (injected options only; not a regression against the base).

**The repair.** The contract's amendments A1 to A12 (the header's `Revised by` line, section 2's timing domain and the corrected statements, section 3.6 with E19 and W3, sections 10 to 13, 15 and 16), `PROGRESS.md`'s P1 to P3, and D1 (= A8: the same sentence in section 12 item 3 and in `DECISIONS.md`); and two comment lines: E19 (the doc comment of `HELD_TURN_QUIET_MS` in `conversationController.ts`) and W3 (the comment of H11 in File 1). No code, case or mutation row changes. Two pointer edits are the orchestrator's, not the Architect's blocks: section 11's property 1 now reads `E1 to E19` and section 16's verify-first item 2 names E19 and W3 after E18, because E19 made both ranges stale; nothing else departs from his blocks.

- Checks: on the repaired tree (`33404b4b6`), the code Builder's runs (`bf1088-r3c`): `npx tsc -b` exit 0; `npx vitest run --maxWorkers=2 --cache=false src/audio/__tests__ src/components/profile/__tests__/ProfileChatTab.bf1088.test.tsx src/components/profile/__tests__/ProfileChatTab.bf918.test.tsx` 54 files and 762 tests passed before and after the two edits, with no unhandled error; the two controller files 26 of 26. The orchestrator's runs in this work tree: `npx tsc -b` exit 0 (18.5 s); the three-file command (File 1, the BF-1025 controller file and File 2) 30 tests passed. The orchestrator's spec generator, run against the code commit `33404b4b6`, reports 20 rows, 20 case names and every row's `old` occurring exactly once in its declared production file at that commit (the controller for K1 to K13 and K16 to K20, `ProfileChatTab.tsx` for K14 and K15). The whole UI suite was not rerun: the commit changes two comment lines under `ui/` (`git diff --stat 01b7243bc 33404b4b6 -- ui`: two files, one line each).
- Campaign of record: stands, not rerun (the Architect's decision): 20 of 20 rows killed by the case each row names, 0 restore failures, baseline 30 passed, on `01b7243bc` (see "Campaign of record" above). The only controller byte change since is the comment line E19 (blob `d5c65bfc6c0e` to `a79415052485`), which no row's `old` contains (each `old` occurs exactly once in its declared production file at `33404b4b6`); `ProfileChatTab.tsx` (blob `ee7506cdd909`) and File 2 are unchanged.
- The DECISIONS check, run after the documents were edited (`python -B check_decisions_entry_bf1088.py DECISIONS.md prompts/bf-1088-held-call-speech.md 2026-12-17`): `OK: equal to prompt section 12 item 3, directly under Era V, above ### BF-1029 slice 1 --; CRLF only`
- `gen_ad_ledger.py --check` (`d:/ProbOS/.venv/Scripts/python.exe -B scripts/gen_ad_ledger.py --check`), run after the documents were edited: `AD/BF ledger is current`
