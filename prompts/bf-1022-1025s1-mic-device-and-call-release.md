# BF-1022 + BF-1025 slice 1 -- the speech mic follows a device change and names a failed open; a call's open mic stays armed through the agent's turn (#1955, #1959)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15
**Amended:** A1 (2026-12-16, `claude-architect`): M2 hard-stop triage; §2, §3.4, §3.5, §4, §5, §6, §7, §8, §11, §12.2, §14, §16. Review round 1 (2026-12-16, the orchestrator's Builders, no design change): section 2 (rules I1 and I2 stated as the code does them), section 3.5 (the listing equals the code), sections 4, 5, 6, 10, 11 and 16, section 12 item 3, and the Build notes. A2 and A3 (2026-12-16, `claude-architect`): review round 2's P2 and P3 and the probe's findings, rule I3 refined and no fifth rule; section 2 (rule I3), section 3.5 (the listing equals the code), sections 4, 6 and 16, and the Build notes. A4 (2026-12-17, `claude-architect`): the round-three brake's redesign of rule I3 (review round 3's R3-F1 to R3-F3, and a dead stream released at the limit that was never retried); section 2 (rule I3, the hazards H5 and H6, the retry after the limit), section 3.5 (the listing equals the code), sections 4, 6 and 16, and the Build notes. A5 (2026-12-17, `claude-architect`): the pre-review probe finding on the A4 code (the orchestrator's seeds 278247 and 348782: the limit's release of a dead stream made stale a startup whose baseline read was in flight, so the baseline stayed `reading` for good) and its ruling, design holds: a release turns a `reading` baseline into `unknown`, one new line in `_releaseLoop`, and two doc comments made true; section 2 (rule I3's writers, the retry after the limit, hazard H7), section 3.5 (items 5 and 9), sections 4, 6, 11 and 16, and the Build notes.
**Status:** ready to build from `origin/main` after BF-1027 (#1961) merges. **Anchors** were read at `722727ae3` (`origin/main` `20678b2ef` + BF-1027's contract, M1 and M2). Under `ui/src`, BF-1027 changes only `ProfileChatTab.tsx`, `test/setup.ts` and its own new files: `git diff --name-only origin/main HEAD -- ui/src` lists `callSpeaker.ts`, `useCallSpeaker.ts`, `ProfileChatTab.tsx`, `test/setup.ts` and three test files. So `voiceActivity.ts`, `conversationController.ts`, `BridgeEnvironment.tsx`, `speechMicGuard.ts`, `App.tsx` and `CompactApp.tsx` are equal on both bases. `ProfileChatTab.tsx` anchors include BF-1027's E7 and the Builder re-checks them on the real base (§16). **Dependencies:** BF-1027 merged. **Tests:** §4 (its count is stated there only). **Numbers:** BF-1022 and BF-1025 are the issues' own; no new AD or BF.

**License posture.** No new dependency, no copied code.

Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 0. Scope

**In scope (UI only):**
- #1955 (BF-1022): follow a microphone change, a per-browser device choice with "System default", and a failed open shown with its reason.
- #1959 slice 1 (BF-1025 parts 1 and 3): a 1.5 s end-of-speech pause in conversation mode; a call's open mic that counts only the quiet after the agent's turn; the existing release-time setting wired; the agent's own speech treated as echo in a 1:1 call.

**Not in scope. Changing any of these is a hard stop:**
- Everything under `src/` and `tests/*.py` (the main lane owns the backend and `config.py`).
- `ui/src/App.tsx`, `CompactApp.tsx`, `audio/voice.ts`, `speechQueueStore.ts`, `meetingVoice.ts`, `useMeetingVoice.ts`, `speechMicGuard.ts`, `hearingLink.ts`, `transformersStt.ts`, `bargeInDetector.ts`, `wakeWord.ts`, `components/perception/HearingStatus.tsx`, `components/MicPermissionHint.tsx`, `components/ui/*`, `ui/e2e/_helpers.ts`.
- `ui/src/audio/callSpeaker.ts` and `useCallSpeaker.ts` (BF-1027).
- The live vessel's `D:\ProbOS\ui\dist`: never built into.
- The AD-1378 music input.
- #1959 slice 2: barge-in thresholds and calibration, barge-in logging, PTT interrupt on headsets, barge-in in a call, `conversation_barge_in_enabled` wiring, "still listening" and "released" cues, the pause length as a setting.

## 1. Problem

**#1955.**
- `voiceActivity.ts:358-364` opens one `getUserMedia({audio:{echoCancellation, noiseSuppression, autoGainControl}})` with no `deviceId`, at page load (`App.tsx:117-124`, `CompactApp.tsx:137-144`), and keeps it.
- Nothing listens for `devicechange` or a track `ended` (Absence Verified 1). An unplugged, replugged or switched microphone stays dead until a reload.
- A rejected open is silent: the `catch` at `:365-368` destroys the session and returns `false`.
- The speech line of `HearingStatus.tsx:214-220` (AD-1378 S1-H) shows "Speech mic: <label>" only after the guard ran (`speechMicGuard.ts:97-107`). After a failed open it shows nothing, and after an unplug it still names the dead device as armed.
- `MicPermissionHint` covers only the wake-word recognizer (`wakeWord.ts:345`).

**#1959 part 1.**
- `voiceActivity.ts:95` `SILENCE_HANGOVER_MS = 700` (BF-316) ends every utterance after 700 ms of sub-threshold frames (`:195`), so a thinking pause sends the message.
- The value is one constant for every subscriber of the PCM tap.

**#1959 part 3.**
- In a call, the AD-985 meeting path arms the controller with a fire-and-forget `submitTranscript` (`ProfileChatTab.tsx:2166-2169`).
- After the submit returns, `_onTranscript` enters `silence_pending` (`conversationController.ts:409`), and `_enterSilencePending` (`:460-472`) starts a 30 s release timer.
- The agent's turn takes 15-60 s to start, plus its speech, so the mic is usually released before she finishes. Only a dropped echo refreshes the timer (`:379-386`), and on headphones there is none.
- The 1:1 path outside calls already starts the timer at TTS end through `markAgentReplyComplete` (`:450-454`).

**Also found:**
- `cognitive.conversation_silence_timeout_ms` (`config.py:499`, in Settings via `section_registry.py:178`) is never read by the HXI (Absence Verified 2).
- In a 1:1 call, `speakingAgentId` is never set: it is produced only by group replies (`useMeetingVoice.ts:60,89,117,135,166`). So `canListen` (`:2161`) is always true and the agent's own speech is not echo-gated. Keeping the mic armed through her reply would let her speech, on speakers, be sent back as the Captain's words.

## 2. Solution

**Device follow (M2).**
- A new module, `audio/speechMicDevice.ts`, holds:
  - the per-browser choice;
  - the open stream's published state;
  - the failure classification;
  - the device list and wording.
- It is a separate module because test files mock `voiceActivity` with a factory, and a consumer reading a new export from it would fail under all of them.
- `voiceActivity.ts` gains a device-follow block. It is installed by `startVoiceActivity` and removed by `stopVoiceActivity`. A reopen happens when:
  1. the open track ended (event, or `readyState === 'ended'`); or
  2. the stream follows the system default (or a missing choice) and the audio-input list changed. The list is read on `devicechange`, on a window `focus`, or when the page becomes visible again. Chrome fires no `devicechange` on an OS default change (§15).
- When the stream is not open after a retryable failure, a list change retries. A dead stream that the limit released counts as a retryable failure (`lastFailure` becomes `unknown` if it was `null`, A4), so a list change retries it once the window allows.
- Each reopen:
  - is debounced (500 ms);
  - waits for the end of an utterance (at most 8 s) unless the track ended;
  - closes an utterance in flight as captured (`onSpeechEnd` to every subscriber, so the STT transcribes what it has: kept, not discarded);
  - reruns the same startup, so the hearing guard checks the new device.
- At most 3 automatic reopens run per 30 s, and a working stream is never given up for the limit. A list change that the limit declined stays a change from the baseline (a look never writes it, A4), so the first look after the window answers it. If the limit's release finds the baseline still being read, the baseline becomes `unknown` (A5): the startup that started the read is stale from that release on and its answer would be dropped, so the first look after the window retries once.
- A denied or unsupported microphone is never retried automatically. The Captain's choice or "Reopen microphone" resets the limit and tries at once.
- **Follow invariants (A1):**
  - I1. One timer: the follow holds one timer (a debounced look or a deferral poll); a new one replaces the old. One exception keeps the 8 s limit: while a reopen is already due and deferred (`follow.reopenDue`), a `devicechange`, `focus` or `visibilitychange` notification does not replace the deferral poll (a `devicechange` still records its flag, and the reopen answers it), so the limit is counted from the first look. An `ended` track still replaces it: the next look reopens without waiting for the end of speech.
  - I2. A look that read the input list checks again, after the read, whether the startup generation changed during it: a startup began (still pending or already finished) or a release ran (the limit giving up a dead stream). If so it drops the reasons it captured and looks again later.
  - I3 (A4). A reopen answers every reason gathered for the old stream (`trackEnded`, `sawDeviceChange`), not those that arrive while it starts. The baseline is the input list as of the open of the current stream (or of its failed attempt). Only a current startup's read makes it `known` (`follow.baseline`): it becomes `unknown` when the startup begins; `reading` when its `getUserMedia` attempt settles (the exact-id call, or the fallback after it; opened or failed) and its read starts; then `known` if the startup is still the current one (its generation), the read returned a list, and no `devicechange` arrived from just before its first `getUserMedia` call to the answer (`follow.deviceChanges`); otherwise `unknown`. It also becomes `unknown` when a release (`_releaseLoop`, which moves the generation) finds it `reading` (A5): that read belongs to a startup the release made stale, so no startup will answer it; a known or unknown baseline is left as it is. Every write of the generation thus takes the baseline out of `reading` (the startup's at its start, the release's in `_releaseLoop`). A stale startup touches nothing, and a look never writes the baseline. A look compares its own read with a known baseline. While the baseline is `reading`, or when the look could not read the list, only the `devicechange` flag counts. An `unknown` baseline counts as a change. So a stream is certified only by a known baseline equal to the current list: an uncertain baseline costs at most one reopen, under the limit, and never a missed change, except H5. Only `devicechange` is counted; focus, visibility, `ended` and look-again requests leave the baseline alone. A track already ended when its listener is attached counts as its `ended` event.
  - Hazards of I3 (A4). H5 (unchanged from A3): an OS default change with no event between the open's first `getUserMedia` call and its read's answer. The known baseline then already holds the changed list, so a look sees no change; only the Captain's reopen or the next change of the input list recovers it (the window lasts as long as the open and its read: usually tens of milliseconds, longer while a permission prompt is open). H6 (narrowed): at most one redundant reopen when a `devicechange` lands inside a startup's open window (from just before its first `getUserMedia` call to its read's answer), for example an output-device change or the `devicechange` Safari fires after `getUserMedia`. A focus during a first start no longer causes one. H7 (A5, transient): a look that runs while an earlier look is still waiting for its read of the input list declines without the flag the earlier look captured at its start (`sawDeviceChange`, `trackEnded`); the earlier look answers that flag when its read returns, unless the generation moved during that read (rule I2): a startup that began answers the notification with its open, and a release that ran leaves the baseline known or `unknown` (A5) for the look the earlier look schedules. The delay is that read's duration; it is permanent only if that read hangs, which is the recorded hung-read hazard (Build notes). Capturing the flags when a look starts is what keeps a `devicechange` that arrives during the read for a later look (review round 3's R3-F1), so H7 has no code change.
  - I4. Every release of the stream publishes: stop `off`; a reopen `opening`; the limit with a dead stream `failed` (stopped); a reopen whose speech detector does not load `failed unknown`. No `open` outlives its stream. A first start without the detector publishes nothing (unchanged).

**Choice and failure (M3).**
- The choice lives in Bridge, Environment, "Speech microphone": `Field` + `Select`, plus a `Button` "Reopen microphone" that is never disabled and is `pending` while opening.
  - Options: "System default" and the named inputs (Chrome's `default` and `communications` entries left out).
  - A saved device that is not listed shows as "(not connected)".
  - Choosing writes `hxi_speech_mic_device` (JSON `{deviceId,label}`; "System default" removes it) and reopens.
  - The field's description says what is open; its error says why it is not.
- The composer shows a failed open, or a missing chosen device, in one status region named "Microphone status". It takes the place of BF-1011's model-error line in the same corner, so at most one status region renders there.
- The open label stays where it is already shown: the HearingStatus speech line and the Bridge field.

**Release timer and pause (M1).**
- `PcmTapHandler.speechEndHangoverMs`: the tap ends speech after the longest hangover any subscriber asks, at least 700 ms and at most 5 s. The controller's tap handler asks `CONVERSATION_SPEECH_END_HANGOVER_MS = 1500`, both for 1:1 conversation mode and for the call's open mic. Press-to-talk keeps 700 ms. The value ends with the arm, because it ends with the subscription.
- `ArmOptions.replyActive`: when given, the release timer reads it every second. It disarms after `silenceTimeoutMs` of time in which it was false, and trusts it for at most `REPLY_HOLD_MAX_MS = 180_000` after the Captain's last utterance.
  - A dropped echo resets the quiet clock but not that bound.
  - A predicate that throws counts as quiet.
  - Without `replyActive` the timer is byte for byte today's.
- `ProfileChatTab`'s call arm passes:
  - `replyActive: sendingRef || ttsActiveRef || speakingAgentIdRef != null` (each source is self-bounded: `sending` ends in `finally`, `ttsActive` by BF-655's 45 s watchdog, `speakingAgentId` by `useMeetingVoice`);
  - `canListen` extended with `!ttsActiveRef.current`;
  - `silenceTimeoutMs` from the Captain's setting.
- The 1:1 path outside calls gets only the setting.
- **Privacy bound:** in a call the open mic is released at most 180 s + the release time (30 s by default, 300 s at the setting's maximum) after the Captain's last utterance. The exceptions are crew speech dropped as echo (AD-985, unchanged) and the Captain speaking. The open mic is armed only in the tab that plays the call (BF-1027 E7, unchanged).

**Rejected (one line each):**
- Swapping the source node in the old `AudioContext`: it skips the hearing guard on the new device.
- Reopening on every `devicechange`: output-device changes would cut the mic.
- A picker in the per-agent mic menu: the choice is per browser, and a `<select>` inside `role="menu"` is invalid.
- Awaiting the whole reply in `submitTranscript`: `sendText` refuses a second send while one is pending, and TTS still plays after.
- Caller edge refreshes only: no edge covers a 45 s wait.
- A global hangover setter: it outlives the arm that set it.
- A tick counter instead of `Date.now()`: hidden-tab throttling would under-count and keep the mic open longer.

## 3. The change

### 3.1 M1: `ui/src/audio/voiceActivity.ts` (hangover)

SEARCH:
```ts
  onSpeechStart?(now: number): void;
  onSpeechEnd?(now: number): void;
}
```
REPLACE:
```ts
  onSpeechStart?(now: number): void;
  onSpeechEnd?(now: number): void;
  /** BF-1025 S1 (#1959): the sustained silence (ms) this subscriber needs before ``onSpeechEnd``.
   *  The end of speech is one event for every subscriber, so the tap waits for the longest any
   *  subscriber asks, never less than SILENCE_HANGOVER_MS and never more than 5 s. */
  speechEndHangoverMs?: number;
}
```

SEARCH:
```ts
const SILENCE_HANGOVER_MS = 700;
let _silenceStartAt: number | null = null;
```
REPLACE:
```ts
const SILENCE_HANGOVER_MS = 700;
let _silenceStartAt: number | null = null;
// BF-1025 S1 (#1959): conversation mode asks a longer hangover than press-to-talk; bounded.
const SPEECH_END_HANGOVER_MAX_MS = 5000;
function _speechEndHangoverMs(): number {
  let hangover = SILENCE_HANGOVER_MS;
  for (const handler of _pcmSubscribers) {
    const asked = handler.speechEndHangoverMs;
    if (typeof asked === 'number' && Number.isFinite(asked) && asked > hangover) hangover = asked;
  }
  return Math.min(hangover, SPEECH_END_HANGOVER_MAX_MS);
}
```

SEARCH: `      } else if (now - _silenceStartAt >= SILENCE_HANGOVER_MS) {`
REPLACE: `      } else if (now - _silenceStartAt >= _speechEndHangoverMs()) {`

### 3.2 M1: `ui/src/audio/conversationController.ts`

1. **Header state table.** After the line `*     → user speech         ⇒ listening` add:
   ` *   (call path, ``replyActive`` given: the 30s counts only quiet after the agent's turn; BF-1025 S1)`
2. **`ArmOptions`.** SEARCH `  canListen?: () => boolean;` and REPLACE with that line plus:
```ts
  /** BF-1025 S1 (#1959): the call path's "the agent's turn is not over" signal (a reply is pending or
   *  speech is playing). When given, the release timer counts only quiet time: it disarms after
   *  ``silenceTimeoutMs`` with this false, and trusts it for at most REPLY_HOLD_MAX_MS after the
   *  Captain's last utterance. When omitted (the 1:1 path, which starts the timer at TTS end through
   *  ``markAgentReplyComplete``), the timer is unchanged. */
  replyActive?: () => boolean;
```
3. SEARCH `let _silenceTimer: ReturnType<typeof setTimeout> | null = null;` and REPLACE with that line plus:
```ts
let _replyHoldSince = 0; // BF-1025 S1: Date.now() of the Captain's last submitted turn (call path)
let _idleSince = 0; // BF-1025 S1: Date.now() when the call last had a pending reply or speech
```
4. SEARCH `const _FRAME_MS = 30;` and REPLACE with that line plus:
```ts

/** BF-1025 S1 (#1959): conversation mode ends the Captain's turn after this much silence (BF-316's
 *  700 ms stays for press-to-talk). Thinking pauses run 1 to 2 s; 1.5 s is the issue's upper value. */
export const CONVERSATION_SPEECH_END_HANGOVER_MS = 1500;
/** BF-1025 S1: how often a call's release timer reads ``replyActive``. */
const REPLY_POLL_MS = 1000;
/** BF-1025 S1: ``replyActive`` keeps a call's open mic for at most this long after the Captain's last
 *  utterance: a turn start of up to 60 s (#1959; BF-932 measured 19-41 s) plus up to 120 s of spoken
 *  reply. A signal stuck true cannot keep the mic open longer than this plus the release time. */
export const REPLY_HOLD_MAX_MS = 180_000;
```
5. SEARCH `    onSpeechStart: () => _onVadSpeechStart(owner),` and REPLACE with:
```ts
    onSpeechStart: () => _onVadSpeechStart(owner),
    // BF-1025 S1: conversation mode waits 1.5 s of silence before ending the Captain's turn.
    speechEndHangoverMs: CONVERSATION_SPEECH_END_HANGOVER_MS,
```
6. Replace the whole `_enterSilencePending` function (`:456-472`, from its doc comment to its closing brace) with:
```ts
/** Enter ``silence_pending`` and start the release timer. Shared by the 1:1 reply-complete path
 *  (markAgentReplyComplete) and the AD-985 call path (after a submit). On expiry the controller
 *  disarms; the BF-318 ``onReleased`` then lets wake-word resume. ``refresh`` (a dropped echo) keeps
 *  the call path's hold bound. */
function _enterSilencePending(owner: ControllerOwner, refresh = false): void {
  if (!_owns(owner)) return;
  if (!_setState(owner, 'silence_pending')) return;
  if (!_owns(owner)) return;
  _cancelSilenceTimer(owner);
  if (!_owns(owner)) return;
  const timeoutMs = owner.opts.silenceTimeoutMs ?? 30000;
  const replyActive = owner.opts.replyActive;
  if (replyActive === undefined) {
    _silenceTimer = setTimeout(() => {
      if (!_owns(owner)) return;
      _silenceTimer = null;
      if (_state === 'silence_pending') _disarmOwned(owner);
    }, timeoutMs);
    return;
  }
  // BF-1025 S1 (#1959): in a call the release timer counts only quiet after the agent's turn: a
  // pending reply or speech resets the quiet clock, for at most REPLY_HOLD_MAX_MS after the turn.
  const enteredAt = Date.now();
  if (!refresh) _replyHoldSince = enteredAt;
  _idleSince = enteredAt;
  const tick = (): void => {
    if (!_owns(owner)) return;
    _silenceTimer = null;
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
      _disarmOwned(owner);
      return;
    }
    _silenceTimer = setTimeout(tick, REPLY_POLL_MS); // next look
  };
  _silenceTimer = setTimeout(tick, REPLY_POLL_MS); // first look
}
```
7. SEARCH:
```ts
  if (!_owns(owner) || _state !== 'silence_pending' || _silenceTimer === null) return;
  _enterSilencePending(owner);
```
REPLACE:
```ts
  if (!_owns(owner) || _state !== 'silence_pending' || _silenceTimer === null) return;
  _enterSilencePending(owner, true);
```

### 3.3 M1: `ui/src/components/profile/ProfileChatTab.tsx` (call arm)

- **E1.** After `function loadMicMode(...) {...}` (`:135-139`) insert:
```ts
/** BF-1025 S1 (#1959): the Captain's `cognitive.conversation_silence_timeout_ms` (1000..300000, the
 *  config.py bounds); 30000 when the snapshot has not loaded or the value is out of range. Read when the
 *  controller is armed, so a change applies at the next arm. */
function conversationSilenceTimeoutMs(): number {
  const value = useSettingsStore.getState().snapshot?.config?.cognitive?.conversation_silence_timeout_ms;
  return typeof value === 'number' && Number.isInteger(value) && value >= 1000 && value <= 300000 ? value : 30000;
}
```
- **E2.** SEARCH `  const sendTextRef = useRef<((text: string) => void | Promise<void>) | null>(null);` and REPLACE with that line plus:
  `  const sendingRef = useRef(false); // BF-1025 S1: a reply is pending (the call's open mic holds through it)`
- **E3.** SEARCH:
```ts
    speakingAgentIdRef.current = speakingAgentId;
  }, [speakingAgentId]);
```
  REPLACE with the same two lines plus:
```ts
  useEffect(() => {
    sendingRef.current = sending;
  }, [sending]);
```
- **E4.** SEARCH `    const armAgentId = agentId;` and REPLACE with that line plus:
  `    const silenceTimeoutMs = conversationSilenceTimeoutMs(); // BF-1025 S1: the Captain's release time`
- **E5.** SEARCH `        canListen: () => speakingAgentIdRef.current == null,` and REPLACE:
```ts
        // BF-1025 S1 (#1959): in a 1:1 call the reply is spoken by speakResponse, which never sets
        // speakingAgentId, so this agent's own TTS (ttsActiveRef, BF-300) is echo too.
        canListen: () => speakingAgentIdRef.current == null && !ttsActiveRef.current,
        // BF-1025 S1: the release timer counts only quiet after the turn: a pending reply or speech holds it.
        replyActive: () => sendingRef.current || ttsActiveRef.current || speakingAgentIdRef.current != null,
        silenceTimeoutMs,
```
- **E6.** SEARCH:
```ts
    const armOpts: ArmOptions = {
      agentId: armAgentId,
```
  REPLACE with the same two lines plus `      silenceTimeoutMs,`

**Rules for E1-E6:**
- No dependency is added to the arm effect: the deps line stays BF-1027's.
- The E7 guard (`if (callPlaysElsewhere) {`) stays after the `callAudioEnabled` check and before `armConversationMode`.
- `replyActive` exists only in the call branch, which is reached only past that guard.

### 3.4 M2: new `ui/src/audio/speechMicDevice.ts`

```ts
/* BF-1022 (#1955): the speech microphone's device, for the browser this runs in.
 *
 * - The Captain's choice (one per browser, `localStorage`): a device by its id, or none for the system default.
 * - The state of the speech stream voiceActivity.ts opens (it publishes; the composer and the Bridge read).
 * - Why an open failed, from the error's name, and the words the HXI shows for each state.
 *
 * A separate module, not exports of voiceActivity.ts: test files mock that module with a factory, and a
 * component that read a new name from it would fail under every one of them. */
import { speechMicName } from './speechMicGuard';

export const SPEECH_MIC_DEVICE_KEY = 'hxi_speech_mic_device';

export interface SpeechMicChoice {
  deviceId: string;
  label: string;
}

export type SpeechMicFailureKind = 'no_device' | 'denied' | 'in_use' | 'unsupported' | 'unknown';

export type SpeechMicStatus =
  | { state: 'off' }
  | { state: 'opening' }
  | { state: 'open'; label: string; missingChoice: string | null }
  | { state: 'refused' }
  | { state: 'failed'; kind: SpeechMicFailureKind; detail: string; stopped: boolean };

export interface SpeechMicDevice {
  deviceId: string;
  label: string;
}

/** The saved choice, or null for the system default (also for a missing or unreadable value). */
export function loadSpeechMicChoice(): SpeechMicChoice | null {
  try {
    const raw = localStorage.getItem(SPEECH_MIC_DEVICE_KEY);
    if (raw === null) return null;
    const parsed = JSON.parse(raw) as Partial<SpeechMicChoice> | null;
    if (parsed && typeof parsed.deviceId === 'string' && parsed.deviceId !== '' && typeof parsed.label === 'string') {
      return { deviceId: parsed.deviceId, label: parsed.label };
    }
    return null;
  } catch {
    return null; // Tier-2: storage unavailable or a value this version cannot read: the system default
  }
}

/** Saves the choice; null removes it (the system default follows the OS). */
export function saveSpeechMicChoice(choice: SpeechMicChoice | null): void {
  try {
    if (choice === null) localStorage.removeItem(SPEECH_MIC_DEVICE_KEY);
    else localStorage.setItem(SPEECH_MIC_DEVICE_KEY, JSON.stringify(choice));
  } catch {
    // Tier-2: storage unavailable (private mode): the next open uses the system default.
  }
}

/** Why getUserMedia refused, from the error's name (Media Capture names and Chrome's legacy ones). */
export function classifyMicError(error: unknown): { kind: SpeechMicFailureKind; detail: string } {
  const named = error as { name?: unknown } | null;
  const name = typeof named?.name === 'string' ? named.name : '';
  const detail = name || String(error).slice(0, 80);
  switch (name) {
    case 'NotFoundError': case 'OverconstrainedError': case 'DevicesNotFoundError': return { kind: 'no_device', detail };
    case 'NotAllowedError': case 'SecurityError': case 'PermissionDeniedError': return { kind: 'denied', detail };
    case 'NotReadableError': case 'AbortError': case 'TrackStartError': return { kind: 'in_use', detail };
    default: return { kind: 'unknown', detail };
  }
}

let status: SpeechMicStatus = { state: 'off' };
const listeners = new Set<() => void>();

export function getSpeechMicStatus(): SpeechMicStatus {
  return status;
}

/** For `useSyncExternalStore`: the listener runs after each publish. */
export function subscribeSpeechMicStatus(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** voiceActivity.ts only. */
export function publishSpeechMicStatus(next: SpeechMicStatus): void {
  status = next;
  for (const listener of [...listeners]) {
    try {
      listener();
    } catch {
      // Tier-2: a failing reader must not stop the others.
    }
  }
}

let reopenHandler: (() => void) | null = null;

/** voiceActivity.ts sets it while the speech loop is wanted, and clears it on stop. */
export function setSpeechMicReopenHandler(handler: (() => void) | null): void {
  reopenHandler = handler;
}

/** The Captain chose a device or pressed Reopen microphone: reopen now. False when no loop is wanted. */
export function requestSpeechMicReopen(): boolean {
  if (reopenHandler === null) return false;
  reopenHandler();
  return true;
}

const PSEUDO_IDS = new Set(['', 'default', 'communications']);

/** The named audio inputs, without Chrome's "default" and "communications" entries. `named` is false
 *  while the browser hides names (before the microphone is allowed); the list is then empty. */
export async function listSpeechMics(): Promise<{ devices: SpeechMicDevice[]; named: boolean }> {
  const md = (globalThis as any).navigator?.mediaDevices;
  if (!md || typeof md.enumerateDevices !== 'function') return { devices: [], named: false };
  try {
    const all: MediaDeviceInfo[] = await md.enumerateDevices();
    const inputs = all.filter((d) => d.kind === 'audioinput' && !PSEUDO_IDS.has(d.deviceId));
    const withNames = inputs.filter((d) => d.label !== '');
    return {
      devices: withNames.map((d) => ({ deviceId: d.deviceId, label: d.label })),
      named: withNames.length > 0 || inputs.length === 0,
    };
  } catch {
    return { devices: [], named: false }; // Tier-2: only "System default" is offered
  }
}

/** The audio-input list as one string (order kept); null when it cannot be read. */
export async function audioInputFingerprint(): Promise<string | null> {
  const md = (globalThis as any).navigator?.mediaDevices;
  if (!md || typeof md.enumerateDevices !== 'function') return null;
  try {
    const all: MediaDeviceInfo[] = await md.enumerateDevices();
    return all.filter((d) => d.kind === 'audioinput').map((d) => `${d.deviceId}|${d.groupId}|${d.label}`).join('\n');
  } catch {
    return null;
  }
}

const REOPEN_HINT = 'choose Reopen microphone (Bridge, Environment)';

/** The composer's status line and the Bridge field's error; null when there is nothing to say. */
export function speechMicStatusText(s: SpeechMicStatus): string | null {
  if (s.state === 'open') {
    return s.missingChoice === null ? null
      : `Your chosen microphone (${s.missingChoice}) is not connected. Using the system default: ${speechMicName(s.label)}.`;
  }
  if (s.state !== 'failed') return null;
  const paused = s.stopped ? ' Retrying paused: 3 tries in 30 seconds.' : '';
  switch (s.kind) {
    case 'no_device': return `No microphone found. Voice input resumes when one is connected.${paused}`;
    case 'denied': return `Microphone access is blocked for this site. Allow it in the browser's site settings, then ${REOPEN_HINT}.`;
    case 'in_use': return `The microphone could not start; another app may be using it. Close that app, then ${REOPEN_HINT}.${paused}`;
    case 'unsupported': return 'This page cannot open a microphone: it needs HTTPS or localhost.';
    case 'unknown': return `The microphone could not be opened (${s.detail || 'no reason given'}). To try again, ${REOPEN_HINT}.${paused}`;
  }
}

/** The Bridge field's description. */
export function speechMicFieldDescription(s: SpeechMicStatus, named: boolean): string {
  const base = s.state === 'open' ? `Open: ${speechMicName(s.label)}`
    : s.state === 'opening' ? 'Opening the microphone…'
    : s.state === 'refused' ? 'Not armed on the opened device: see the Hearing panel.'
    : s.state === 'failed' ? 'Not open.'
    : 'Speech capture is off.';
  return named ? base : `${base} Device names appear once the microphone is allowed.`;
}
```

**Wording table (every new string):**

| Where | State | Text |
|---|---|---|
| composer `bf1022-mic-status`, Bridge field error | failed `no_device` | `No microphone found. Voice input resumes when one is connected.` |
| same | failed `denied` | `Microphone access is blocked for this site. Allow it in the browser's site settings, then choose Reopen microphone (Bridge, Environment).` |
| same | failed `in_use` | `The microphone could not start; another app may be using it. Close that app, then choose Reopen microphone (Bridge, Environment).` |
| same | failed `unsupported` | `This page cannot open a microphone: it needs HTTPS or localhost.` |
| same | failed `unknown` | `The microphone could not be opened ({detail}). To try again, choose Reopen microphone (Bridge, Environment).` |
| same | failed `unknown`, empty detail | `The microphone could not be opened (no reason given). To try again, choose Reopen microphone (Bridge, Environment).` |
| same | suffix when `stopped` | ` Retrying paused: 3 tries in 30 seconds.` |
| same | open, chosen device missing | `Your chosen microphone ({saved}) is not connected. Using the system default: {label}.` |
| Bridge description | open / opening / refused / failed / off | `Open: {label}` / `Opening the microphone…` / `Not armed on the opened device: see the Hearing panel.` / `Not open.` / `Speech capture is off.` |
| Bridge description suffix | names hidden | ` Device names appear once the microphone is allowed.` |
| Bridge | field label, options, button | `Speech microphone`; `System default`, `{label} (not connected)`; `Reopen microphone` |
| composer | region name | `Microphone status` |
| limiter detail | a device that keeps ending | `it keeps disconnecting` |
| reopen detail | the speech detector did not load at a reopen (I4) | `the speech detector did not load` |

`{label}` goes through `speechMicName` (an empty label reads "an unnamed device").

### 3.5 M2: `ui/src/audio/voiceActivity.ts` (device follow)

**Amendment A5 (2026-12-17): three edits to `voiceActivity.ts` as it stands at `df2211442` (A4). The listing below already shows their result; nothing else in the file changes.**
- **E-A5-1 (the code; item 9).** In `_releaseLoop`, directly after `  _generation += 1;` (`:773`, the only line that holds `_generation += 1`) and before `  _pending = null;` and `  if (!_state) return;`, add this one line (two leading spaces):
  ```ts
    if (_follow && _follow.baseline.state === 'reading') _follow.baseline = { state: 'unknown' }; // A5 (I3): the read in flight belongs to a startup this release made stale, so it will never answer
  ```
  It must stand before `if (!_state) return;`: in the finding and in D42 `_state` is null. Under `stopVoiceActivity` `_endFollow()` has already cleared `_follow`, and under `_reopenNow` `_beginStartup` writes `unknown` right after, so the line changes behaviour only at the limit's release (`_allowAutoReopen`).
- **E-A5-2 (doc comment; item 5).** The doc comment of `type Baseline` (`:336-338`), three lines, becomes the three lines item 5 lists below (it said "Only a startup writes it"). Same line count.
- **E-A5-3 (doc comment; item 5).** In the doc comment of `_recordBaseline`, line `:415` ends `the baseline is ``reading`` until it answers.`; it becomes `the baseline is ``reading`` until it answers or a release makes it ``unknown`` (A5).` Same line count.

So the file gains exactly one line, at `:774`, and every line number after `:773` moves by one. No `old` of section 6 rows D-R1 to D-R38 or V-R1 to V-R3 changes (D-R26's `old`, which holds the comment `a newer startup or a stop owns the baseline now`, is left as it is in A5; the round-four repair later rewrote that comment to name the limit's release, which changed D-R26's `old` and `new` and re-ran D-R26 alone with killer D28).

1. **Header comment** `:20-23`. Replace the createVadSession bullet (the two lines at `:20-21`) and the getUserMedia bullet (`:22-23`) with:
   ```
    * - ``createVadSession()`` returns ``null`` (runtime or model absent) →
    *   no-op at a first start (``startVoiceActivity()`` resolves cleanly without armed state); a reopen
    *   has released the old stream, so it publishes ``failed`` ``unknown`` instead (BF-1022 A1, rule I4).
   ```
   `- ``getUserMedia`` rejects → the loop stays unarmed and the reason is published (BF-1022, ``speechMicDevice.ts``); start resolves false and nothing throws.`
2. **Import.** After `import { usePerceptionModeStore } from '../store/usePerceptionModeStore';` add:
```ts
import {
  audioInputFingerprint,
  classifyMicError,
  loadSpeechMicChoice,
  publishSpeechMicStatus,
  setSpeechMicReopenHandler,
  type SpeechMicFailureKind,
} from './speechMicDevice';
```
3. **`LoopState`.** After `  guardOwner: SpeechMicOwner;` add `  // BF-1022: removes the open track's 'ended' listener.` and `  untrack: (() => void) | null;`
4. **`startVoiceActivity`.** Replace `:274-284` with:
```ts
export function startVoiceActivity(opts: VadOptions = {}): Promise<boolean> {
  if (_state && _state.active) return Promise.resolve(true);
  // AD-1378 S1-H: a second call while a startup is pending joins it (one getUserMedia).
  if (_pending) return _pending;
  // BF-1022 (#1955): follow device changes until the matching stop.
  _ensureFollow(opts);
  return _beginStartup(opts);
}

function _beginStartup(opts: VadOptions, reopen = false): Promise<boolean> {
  const generation = ++_generation;
  if (_follow) _follow.baseline = { state: 'unknown' }; // A4 (I3): the departed stream's list describes no stream now
  const startup: Promise<boolean> = _startup(opts, generation, reopen).finally(() => {
    if (_pending === startup) _pending = null;
  });
  _pending = startup;
  return startup;
}
```
5. **Device-follow block.** After `let _pending: Promise<boolean> | null = null;` insert:
```ts

// BF-1022 (#1955): device follow. The loop reopens on the current device when the open track ends, or
// when the audio-input list changes while it follows the system default (or a missing choice): read on
// devicechange and on a focus or visibility return, because Chrome fires no devicechange when the OS
// default changes. One reopen per burst, never mid-utterance unless the track ended or
// REOPEN_DEFER_MAX_MS (8 s) has passed, at most AUTO_REOPEN_LIMIT automatic reopens per window, and the
// same startup (so the hearing guard runs again).
const DEVICE_CHANGE_DEBOUNCE_MS = 500;
const REOPEN_DEFER_POLL_MS = 250;
const REOPEN_DEFER_MAX_MS = 8000;
const AUTO_REOPEN_LIMIT = 3;
const AUTO_REOPEN_WINDOW_MS = 30_000;

type LastOutcome = SpeechMicFailureKind | 'refused' | null;

/** A4 (I3): the input list as of the open of the current stream (or of its failed attempt). Only a startup makes it known:
 *  ``unknown`` when it begins, ``reading`` once its getUserMedia attempt settles and its read starts, then ``known`` or
 *  ``unknown`` when the read answers; a release turns ``reading`` into ``unknown`` (A5). A look never writes it. */
type Baseline = { state: 'known'; list: string } | { state: 'reading' } | { state: 'unknown' };

interface Follow {
  opts: VadOptions;
  timer: ReturnType<typeof setTimeout> | null;
  trackEnded: boolean;
  sawDeviceChange: boolean;
  deviceChanges: number; // A4 (I3): devicechange events, counted; focus, visibility, ended and look-agains are not
  reopenDue: boolean;
  deferredSince: number | null;
  attempts: number[];
  stopped: boolean;
  baseline: Baseline;
  lastFailure: LastOutcome;
  missingChoiceId: string | null;
  detach: () => void;
}

let _follow: Follow | null = null;

function _ensureFollow(opts: VadOptions): void {
  if (_follow) return;
  const md = (globalThis as any).navigator?.mediaDevices;
  const win = (globalThis as any).window;
  const doc = (globalThis as any).document;
  const onDeviceChange = (): void => _scheduleReopen('devicechange');
  const onFocus = (): void => _scheduleReopen('focus');
  const onVisibility = (): void => {
    if (doc?.visibilityState === 'visible') _scheduleReopen('focus');
  };
  if (md && typeof md.addEventListener === 'function') md.addEventListener('devicechange', onDeviceChange);
  if (win && typeof win.addEventListener === 'function') win.addEventListener('focus', onFocus);
  if (doc && typeof doc.addEventListener === 'function') doc.addEventListener('visibilitychange', onVisibility);
  _follow = {
    opts, timer: null, trackEnded: false, sawDeviceChange: false, deviceChanges: 0, reopenDue: false, deferredSince: null,
    attempts: [], stopped: false, baseline: { state: 'unknown' }, lastFailure: null, missingChoiceId: null,
    detach: () => {
      if (md && typeof md.removeEventListener === 'function') md.removeEventListener('devicechange', onDeviceChange);
      if (win && typeof win.removeEventListener === 'function') win.removeEventListener('focus', onFocus);
      if (doc && typeof doc.removeEventListener === 'function') doc.removeEventListener('visibilitychange', onVisibility);
    },
  };
  setSpeechMicReopenHandler(() => _reopenNow('captain'));
}

function _endFollow(): void {
  const follow = _follow;
  if (!follow) return;
  _follow = null;
  if (follow.timer !== null) clearTimeout(follow.timer);
  follow.detach();
  setSpeechMicReopenHandler(null);
}

function _scheduleReopen(reason: 'devicechange' | 'focus' | 'ended'): void {
  const follow = _follow;
  if (!follow) return;
  if (reason === 'ended') follow.trackEnded = true;
  if (reason === 'devicechange') {
    follow.sawDeviceChange = true;
    follow.deviceChanges += 1; // A4 (I3): a list change the open in progress may not have answered
  }
  // A reopen is already due and its deferral poll keeps the 8 s limit: a new debounce would restart the
  // wait. The flags stay recorded and the reopen answers them. A track that ended still replaces the poll:
  // its look reopens at once, without waiting for the end of speech.
  if (follow.reopenDue && reason !== 'ended') return;
  _setFollowTimer(follow, DEVICE_CHANGE_DEBOUNCE_MS, () => { void _considerReopen(follow); });
}

/** The follow's one timer, a debounced look or a deferral poll: a new one always replaces the old (A1, I1). */
function _setFollowTimer(follow: Follow, ms: number, run: () => void): void {
  if (follow.timer !== null) clearTimeout(follow.timer); // one timer at a time
  follow.timer = setTimeout(() => { follow.timer = null; run(); }, ms);
}

/** A4 (I3): the baseline is the input list as of the open. ``_startup`` starts this read when its getUserMedia attempt
 *  settles (the exact-id call, or the fallback after it; opened or failed); the baseline is ``reading`` until it answers or a release makes it ``unknown`` (A5).
 *  The answer is the known baseline only if the startup is still the current one, the read returned a list and no
 *  devicechange arrived from just before its first getUserMedia call to the answer; otherwise the baseline is unknown.
 *  A stale startup touches nothing. */
async function _recordBaseline(generation: number, deviceChanges: number): Promise<void> {
  const follow = _follow;
  if (!follow || _generation !== generation) return;
  follow.baseline = { state: 'reading' };
  const fingerprint = await audioInputFingerprint();
  if (_follow !== follow || _generation !== generation) return; // a newer startup or a release (a stop, or the limit giving up a dead stream) owns the baseline now
  follow.baseline = follow.deviceChanges === deviceChanges && fingerprint !== null ? { state: 'known', list: fingerprint } : { state: 'unknown' };
}

/** A4 (I3): whether the input list changed since the open. A known baseline is compared with the look's own read; while
 *  the baseline is being read, or when the look could not read the list, only a devicechange counts; an unknown baseline
 *  counts as a change, so a look certifies a stream only by a known baseline equal to the current list. */
function _listChanged(baseline: Baseline, fingerprint: string | null, sawChange: boolean): boolean {
  if (fingerprint === null || baseline.state === 'reading') return sawChange;
  if (baseline.state === 'unknown') return true; // fail-closed: at most one reopen, under the limit
  return fingerprint !== baseline.list;
}

function _trackEnded(): boolean {
  const track = _state?.stream?.getAudioTracks?.()[0];
  return Boolean(_state?.active) && track?.readyState === 'ended';
}

/** Whether to reopen: the track ended; or the stream is not open after a retryable failure and the input
 *  list changed; or the stream follows the default (or a missing choice) and the list changed. */
function _shouldReopen(state: { ended: boolean; open: boolean; listChanged: boolean; lastFailure: LastOutcome; onChoice: boolean }): boolean {
  if (state.ended) return true;
  if (!state.open) return state.listChanged && state.lastFailure !== null && state.lastFailure !== 'denied' && state.lastFailure !== 'unsupported';
  if (state.onChoice) return false; // on the chosen device: only its end reopens it
  return state.listChanged;
}

async function _considerReopen(follow: Follow): Promise<void> {
  if (_follow !== follow) return;
  if (_pending) {
    _scheduleReopen('focus'); // a startup is running: look again after it
    return;
  }
  const ended = follow.trackEnded || _trackEnded();
  const sawChange = follow.sawDeviceChange;
  follow.trackEnded = false;
  follow.sawDeviceChange = false;
  const generation = _generation;
  const fingerprint = await audioInputFingerprint();
  if (_follow !== follow) return;
  if (_pending !== null || _generation !== generation) {
    // A1 (I2): the generation moved during the read: a startup began, pending or already finished (the
    // Captain's reopen, or a start), or a release ran (the limit gave up a dead stream). This look's reasons
    // were gathered for the old stream, so they are dropped: look again later, as before the read.
    _scheduleReopen('focus');
    return;
  }
  const listChanged = _listChanged(follow.baseline, fingerprint, sawChange); // A4 (I3): a look never writes the baseline
  const onChoice = loadSpeechMicChoice() !== null && follow.missingChoiceId === null;
  const open = Boolean(_state?.active);
  if (!follow.reopenDue && !_shouldReopen({ ended, open, listChanged, lastFailure: follow.lastFailure, onChoice })) return;
  follow.reopenDue = true;
  _reopenWhenQuiet(follow, ended);
}

function _reopenWhenQuiet(follow: Follow, ended: boolean): void {
  if (_follow !== follow) return;
  if (!ended && _speechActiveForTap) {
    follow.deferredSince ??= Date.now();
    if (Date.now() - follow.deferredSince < REOPEN_DEFER_MAX_MS) {
      _setFollowTimer(follow, REOPEN_DEFER_POLL_MS, () => _reopenWhenQuiet(follow, false));
      return;
    }
  }
  _reopenNow('auto');
}

/** An automatic reopen is allowed while fewer than AUTO_REOPEN_LIMIT ran in the window. At the limit a
 *  working stream stays; a dead or failed one is released and the pause is said. */
function _allowAutoReopen(follow: Follow): boolean {
  const now = Date.now();
  follow.attempts = follow.attempts.filter((at) => now - at < AUTO_REOPEN_WINDOW_MS);
  if (follow.attempts.length >= AUTO_REOPEN_LIMIT) {
    follow.stopped = true;
    if (_state?.active && !_trackEnded()) return false; // a working stream stays: only a dead one is given up
    _flushSpeechForReopen();
    _releaseLoop();
    follow.lastFailure ??= 'unknown'; // A4: the dead stream it releases is a retryable failure (section 2: a list change retries)
    const kind = follow.lastFailure !== null && follow.lastFailure !== 'refused' ? follow.lastFailure : 'unknown';
    publishSpeechMicStatus({ state: 'failed', kind, detail: 'it keeps disconnecting', stopped: true });
    return false;
  }
  follow.attempts.push(now);
  follow.stopped = false;
  return true;
}

function _reopenNow(kind: 'auto' | 'captain'): void {
  const follow = _follow;
  if (!follow) return;
  if (follow.timer !== null) {
    clearTimeout(follow.timer);
    follow.timer = null;
  }
  follow.reopenDue = false;
  follow.deferredSince = null;
  follow.trackEnded = false; // the reopen answers the reasons gathered for the old stream
  follow.sawDeviceChange = false;
  if (kind === 'captain') {
    follow.attempts = []; // the Captain's action resets the automatic limit
    follow.stopped = false;
  } else if (!_allowAutoReopen(follow)) {
    return;
  }
  _flushSpeechForReopen();
  _releaseLoop();
  publishSpeechMicStatus({ state: 'opening' }); // the old stream is released; the new open is pending
  void _beginStartup(follow.opts, true);
}

/** Before the stream is replaced, an utterance in flight is closed as captured, the way a pause closes it. */
function _flushSpeechForReopen(): void {
  if (!_speechActiveForTap) return;
  _speechActiveForTap = false;
  _silenceStartAt = null;
  const at = Date.now();
  for (const handler of [..._pcmSubscribers]) {
    try {
      handler.onSpeechEnd?.(at); // close the utterance as captured
    } catch {
      // Tier-2.
    }
  }
}

function _openFailed(failure: { kind: SpeechMicFailureKind; detail: string }): void {
  if (_follow) _follow.lastFailure = failure.kind;
  publishSpeechMicStatus({ state: 'failed', kind: failure.kind, detail: failure.detail, stopped: _follow?.stopped ?? false });
}
```
6. **`_startup`, the open.** Replace `:344-368` (from `  session = await createVadSession();` through the `catch` block's `return false;\n  }`) with:
```ts
  session = await createVadSession();
  if (!session) {
    // BF-1022 A1 (I4): a reopen has already released the old stream, so the failure is said. A first start
    // without the detector stays the silent honest degrade it was.
    if (reopen && !cancelled()) _openFailed({ kind: 'unknown', detail: 'the speech detector did not load' });
    return false;
  }
  if (cancelled()) return abandon(false);
  publishSpeechMicStatus({ state: 'opening' });
  // BF-1022: the Captain's per-browser choice, by exact id; a missing one falls back to the default and says so.
  const choice = loadSpeechMicChoice();
  let missingChoice: string | null = null;
  const changesAtOpen = _follow?.deviceChanges ?? 0; // A4 (I3): a devicechange from here on may postdate the open
  try {
    const md = (globalThis as any).navigator?.mediaDevices;
    if (!md || typeof md.getUserMedia !== 'function') {
      session.destroy();
      _openFailed({ kind: 'unsupported', detail: '' });
      return false;
    }
    // AD-760: enable echo cancellation, noise suppression, and AGC on
    // the conversation pipeline's single getUserMedia call. First-line
    // defense against TTS bleed driving false barge-ins.
    const audio = { echoCancellation: true, noiseSuppression: true, autoGainControl: true };
    try {
      stream = await md.getUserMedia({ audio: choice !== null ? { ...audio, deviceId: { exact: choice.deviceId } } : audio });
    } catch (error) {
      const failure = classifyMicError(error);
      if (choice !== null && failure.kind === 'no_device' && !cancelled()) {
        stream = await md.getUserMedia({ audio });
        missingChoice = choice.label;
      } else {
        throw error;
      }
    } finally {
      void _recordBaseline(generation, changesAtOpen); // A4 (I3): the list as of the open, opened or failed
    }
  } catch (error) {
    session.destroy();
    if (!cancelled()) _openFailed(classifyMicError(error));
    return false;
  }
```
   (With no choice the call's argument still equals `src/__tests__/voiceActivity.test.ts:53-59`.)
   The signature becomes `async function _startup(opts: VadOptions, generation: number, reopen: boolean): Promise<boolean> {`.
7. **Guard refusal.** Inside `if (!armed) {` (`:380`), after the track-stop `try`/`catch` and before `session.destroy();`, add:
```ts
      if (_follow) _follow.lastFailure = 'refused';
      publishSpeechMicStatus({ state: 'refused' });
```
8. **Success.** Immediately before `  _state = {` (`:444`) insert:
```ts
  // BF-1022: an ended track (unplugged, or the device was taken) reopens on the current device.
  let untrack: (() => void) | null = null;
  const opened = stream;
  const track = opened?.getAudioTracks?.()[0];
  if (track && typeof track.addEventListener === 'function') {
    const onEnded = (): void => { if (_state?.stream === opened) _scheduleReopen('ended'); };
    track.addEventListener('ended', onEnded);
    untrack = () => track.removeEventListener('ended', onEnded);
    if (track.readyState === 'ended') _scheduleReopen('ended'); // A2 (I3): it ended before its listener existed
  }
```
   Add `    untrack,` to the `_state` literal after `guardOwner: owner,`. Replace the two lines `  _scheduleNextTick();\n  return true;\n}` that end `_startup` with:
```ts
  if (_follow) {
    _follow.lastFailure = null;
    _follow.missingChoiceId = missingChoice !== null && choice !== null ? choice.deviceId : null;
  }
  const label = track?.label;
  publishSpeechMicStatus({ state: 'open', label: typeof label === 'string' ? label : '', missingChoice });
  _scheduleNextTick();
  return true;
}
```
9. **Stop.** SEARCH:
```ts
export function stopVoiceActivity(): void {
  // AD-1378 S1-H: cancels a pending startup as well as stopping a running loop.
  _generation += 1;
  _pending = null;
  if (!_state) return;
  _state.active = false;
```
   REPLACE:
```ts
export function stopVoiceActivity(): void {
  // BF-1022: an explicit stop ends device following and says the microphone is off.
  _endFollow();
  _releaseLoop();
  publishSpeechMicStatus({ state: 'off' });
}

function _releaseLoop(): void {
  // AD-1378 S1-H: cancels a pending startup as well as stopping a running loop.
  _generation += 1;
  if (_follow && _follow.baseline.state === 'reading') _follow.baseline = { state: 'unknown' }; // A5 (I3): the read in flight belongs to a startup this release made stale, so it will never answer
  _pending = null;
  if (!_state) return;
  _state.active = false;
  try {
    _state.untrack?.();
  } catch {
    // Tier-2.
  }
```
   The rest of the old stop body stays as the body of `_releaseLoop`. The line after `_generation += 1;` is A5's (E-A5-1 above).

### 3.6 M3: `ui/src/components/bridge/BridgeEnvironment.tsx`

- Imports: `useSyncExternalStore` joins the react import (`:10`). Add:
```ts
import {
  getSpeechMicStatus, listSpeechMics, loadSpeechMicChoice, requestSpeechMicReopen, saveSpeechMicChoice,
  speechMicFieldDescription, speechMicStatusText, subscribeSpeechMicStatus, type SpeechMicDevice,
} from '../../audio/speechMicDevice';
import { Button } from '../ui/Button';
```
- After `  const noVoices = voices.length === 0;` insert:
```ts
  // BF-1022 (#1955): the speech microphone, chosen per browser.
  const micStatus = useSyncExternalStore(subscribeSpeechMicStatus, getSpeechMicStatus);
  const [micChoice, setMicChoice] = useState(() => loadSpeechMicChoice());
  const [mics, setMics] = useState<{ devices: SpeechMicDevice[]; named: boolean }>({ devices: [], named: true });
  useEffect(() => {
    let live = true;
    const refresh = (): void => {
      void listSpeechMics().then((list) => { if (live) setMics(list); });
    };
    refresh();
    const md = (globalThis as any).navigator?.mediaDevices;
    if (md && typeof md.addEventListener === 'function') md.addEventListener('devicechange', refresh);
    return () => {
      live = false;
      if (md && typeof md.removeEventListener === 'function') md.removeEventListener('devicechange', refresh);
    };
  }, [micStatus.state]); // re-list on each state change: names appear once the microphone is allowed
  const micOptions = useMemo(() => {
    const options = [{ value: '', label: 'System default' }, ...mics.devices.map((d) => ({ value: d.deviceId, label: d.label }))];
    if (micChoice !== null && !mics.devices.some((d) => d.deviceId === micChoice.deviceId)) {
      options.push({ value: micChoice.deviceId, label: mics.named ? `${micChoice.label} (not connected)` : micChoice.label });
    }
    return options;
  }, [mics, micChoice]);
```
- Insert before `        {/* AD-705: wake-word loop toggle. Default OFF — Captain explicitly`:
```tsx
        {/* BF-1022 (#1955): the speech microphone for this browser. "System default" follows the OS. The
            picker never calls getUserMedia; Reopen is never natively disabled (pending while opening). */}
        <Field
          label="Speech microphone"
          description={speechMicFieldDescription(micStatus, mics.named)}
          error={speechMicStatusText(micStatus) ?? undefined}
          style={{ marginBottom: 8 }}
        >
          {(micControl) => (
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <Select {...micControl}
                value={micChoice?.deviceId ?? ''}
                onChange={(e) => {
                  const id = e.target.value;
                  const device = mics.devices.find((d) => d.deviceId === id);
                  const choice = id === '' ? null : { deviceId: id, label: device?.label ?? micChoice?.label ?? '' };
                  saveSpeechMicChoice(choice);
                  setMicChoice(choice);
                  requestSpeechMicReopen(); // the choice applies now
                }}
                style={FIELD_SELECT_STYLE}
              >
                {micOptions.map((option) => (
                  <option key={option.value} value={option.value}>{option.label}</option>
                ))}
              </Select>
              {micStatus.state !== 'off' && (
                <Button
                  pending={micStatus.state === 'opening'}
                  onClick={() => { requestSpeechMicReopen(); }}
                  style={btnStyle(false)}
                >
                  Reopen microphone
                </Button>
              )}
            </div>
          )}
        </Field>
```

### 3.7 M3: `ui/src/components/profile/ProfileChatTab.tsx` (status region)

- **E7.** After `import { subscribePcm } from '../../audio/voiceActivity';` add:
  `import { getSpeechMicStatus, speechMicStatusText, subscribeSpeechMicStatus } from '../../audio/speechMicDevice';`
- **E8.** After `  const sttPct = sttStatus.state === 'loading' ? sttPercent(sttStatus.fraction) : null;` add:
```ts
  // BF-1022 (#1955): the speech microphone's state; a failed open or a missing chosen device is said here.
  const micStatus = useSyncExternalStore(subscribeSpeechMicStatus, getSpeechMicStatus);
  const micStatusText = speechMicStatusText(micStatus);
```
- **E9.** SEARCH `            {sttStatus.state === 'error' && !micMenuOpen && (` and REPLACE:
```tsx
            {/* BF-1022 (#1955): a microphone that will not open (or a missing chosen one) is said in the
                same corner, in place of the model error: one status region. */}
            {micStatusText !== null && !micMenuOpen ? (
              <div
                data-testid="bf1022-mic-status"
                role="status"
                aria-label="Microphone status"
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
                  border: '1px solid rgba(240, 176, 96, 0.4)',
                  color: '#f0b060',
                }}
              >
                {micStatusText}
              </div>
            ) : sttStatus.state === 'error' && !micMenuOpen && (
```
  The existing BF-1011 `<div>` and its closing `)}` stay unchanged.

## 4. Tests

**Rules for every test file:**
- Every file that publishes or saves resets in `afterEach`: `stopVoiceActivity()` (which publishes `off`), `localStorage.removeItem(SPEECH_MIC_DEVICE_KEY)`, `_resetPcmSubscribers()`.
- Fakes: a fake `navigator.mediaDevices` built on `EventTarget`, with `getUserMedia` (resolve or reject with `new DOMException('', name)`) and `enumerateDevices` returning a mutable list. Fake tracks are `EventTarget`s with `stop`, `label`, `readyState` and `getSettings`.
- Silero is stubbed with `vi.spyOn(silero, 'createVadSession')` returning scripted scores, as in `voiceActivity.startup.test.ts`.
- Timers: `vi.useFakeTimers()` (Date included). Use `advanceTimersByTimeAsync` so the enumeration promises settle.

**Count (A1; stated only here; A5):** 79 named cases. 74 are in seven new files (H 5, T 10, X 1, K 5, D 43, S 4, B 6); 5 are added to `ProfileChatTab.audioControl.test.tsx` (R-UI1-5); 2 existing cases change in `voiceActivity.guard.test.ts`.

**M1. `ui/src/audio/__tests__/voiceActivity.hangover.bf1025.test.ts`** (pump `_processFrame(buf, now)` at 30 ms steps):
- **H1** `a_one_second_pause_does_not_end_speech_when_a_subscriber_asks_1500`. Without the change it ends at 700 ms.
- **H2** `speech_ends_once_after_the_longest_asked_hangover`.
- **H3** `without_an_asking_subscriber_the_700_ms_hangover_is_unchanged` (guard).
- **H4** `an_asked_hangover_is_capped_at_5000_ms`.
- **H5** `unsubscribing_the_asking_subscriber_restores_700_ms`.

**M1. `ui/src/audio/__tests__/conversationController.replyHold.bf1025.test.ts`** (mocks copied from `conversationController.group.test.ts:22-57`):
- **T1** `a_reply_that_starts_at_45_s_and_speaks_30_s_leaves_the_mic_armed_after`. `replyActive` is pending until 45 s, then speaking until 75 s. Armed (`silence_pending`, whisper armed) at 45 s and at 104 s; `inactive` by 106 s. Without the change it is `inactive` at 30 s.
- **T2** `with_no_activity_the_mic_releases_30_s_after_the_turn_not_before`: armed at 29 s, inactive by 31 s.
- **T3** `a_reply_signal_stuck_true_is_trusted_for_180_s_then_the_release_time_runs`: armed at 207 s, inactive by 211 s.
- **T4** `without_replyActive_the_30_s_timer_is_unchanged` (guard: inactive at exactly 30 s).
- **T5** `an_echo_drop_resets_the_quiet_clock_but_not_the_180_s_bound`, two parts:
  - `replyActive` false, echo at 20 s: armed at 45 s, inactive by 51 s;
  - `replyActive` true, echo at 100 s and 150 s: inactive by 211 s.
- **T6** `a_replyActive_that_throws_counts_as_quiet`: inactive by 31 s.
- **T7** `the_controller_asks_the_tap_for_the_conversation_hangover`: the subscribed handler's `speechEndHangoverMs === CONVERSATION_SPEECH_END_HANGOVER_MS === 1500`.
- **T8** `a_captain_utterance_during_the_hold_submits_and_restarts_the_hold`.
- **T9** `disarm_during_the_hold_leaves_no_timer`: `vi.getTimerCount() === 0`.
- **T10** `the_release_time_comes_from_silenceTimeoutMs_in_hold_mode`: 45000 gives armed at 44 s, inactive by 46 s.

**M1. `ui/src/audio/__tests__/conversationController.hangover.bf1025.test.ts`** (the seam: real controller and real `voiceActivity`; mock only `transformersStt` and `voice`):
- **X1** `conversation_mode_keeps_one_utterance_across_a_one_second_pause_and_press_to_talk_does_not`:
  - start the loop with a fake mic, arm conversation mode, subscribe a probe;
  - speech, a 1000 ms pause, speech, a 1600 ms pause: exactly one `onSpeechEnd`;
  - `disarmConversationMode()`, then speech and an 800 ms pause: one more end.

**M1. Added to `ProfileChatTab.audioControl.test.tsx`** (its `mkThread`, `seed`, `network.chatJson`, `deferred`, captured `onSpeechEvent` listeners):
- **R-UI1** `the_call_open_mic_holds_while_the_reply_is_pending_and_while_the_agent_speaks`. 1:1 call: `mkThread('dm', ['captain', AGENT_ID], true)`, conversation mode, `network.chatJson` held.
  - `opts.replyActive()` is false at rest;
  - true after `submitTranscript('hi')` while the POST is held;
  - false after it resolves;
  - true after a `start` event for `AGENT_ID`, false after its `end`.
- **R-UI2** `in_a_1_1_call_the_agent_s_own_speech_is_echo`: `opts.canListen()` is false between a `start` and an `end` for `AGENT_ID`.
- **R-UI3** `the_release_time_comes_from_the_settings_snapshot`: snapshot `cognitive.conversation_silence_timeout_ms: 45000` gives `silenceTimeoutMs === 45000` on the call arm and on the 1:1 arm.
- **R-UI4** `an_out_of_range_or_missing_release_time_falls_back_to_30_s`: 999999 and missing both give 30000.
- **R-UI5** `the_1_1_non_call_arm_passes_no_replyActive`.

**M2. `ui/src/audio/__tests__/speechMicDevice.bf1022.test.ts`:**
- **K1** `classify_maps_each_error_name_to_its_kind` (`it.each` over the nine names plus an unnamed error).
- **K2** `choice_round_trips_and_a_bad_value_reads_as_system_default`.
- **K3** `listSpeechMics_drops_default_and_communications_and_reports_hidden_names`.
- **K4** `the_wording_is_exact` (every row of §3.4's table, including the `no reason given` row).
- **K5** `status_publishes_to_subscribers_and_a_throwing_listener_does_not_stop_the_rest`.

**M2. `ui/src/audio/__tests__/voiceActivity.deviceFollow.bf1022.test.ts`:**
- **D1** `a_devicechange_that_changes_the_input_list_reopens_on_the_default_with_the_same_constraints`: second `getUserMedia` argument equals the first; old track stopped; status open with the new label.
- **D2** `a_devicechange_that_leaves_the_input_list_unchanged_does_not_reopen`.
- **D3** `a_burst_of_devicechange_events_reopens_once`.
- **D4** `an_ended_track_reopens_without_a_devicechange`.
- **D5** `an_ended_track_mid_utterance_closes_the_utterance_before_reopening`: the probe's `onSpeechEnd` comes before the second `getUserMedia`.
- **D6** `a_devicechange_mid_utterance_waits_for_the_end_of_speech_then_reopens`, plus the 8 s bound.
- **D7** `a_rejected_getUserMedia_publishes_its_kind_and_start_resolves_false` (`NotAllowedError`, `NotFoundError`, `NotReadableError`, unnamed, no `mediaDevices`): one `it` over the five; each assertion's message names its error.
- **D8** `a_failing_device_is_tried_at_most_three_times_in_30_s`: the first open plus at most 3 automatic reopens (4 `getUserMedia` calls); a change after the window is tried.
- **D8b** `the_captain_reopen_resets_the_limit` (`requestSpeechMicReopen()`).
- **D9** `a_denied_microphone_is_not_retried_on_devicechange`: the Captain's reopen still works.
- **D10** `stop_removes_the_listeners_and_cancels_a_pending_reopen`.
- **D11** `a_saved_device_opens_with_its_exact_deviceId`.
- **D12** `a_missing_saved_device_falls_back_to_the_default_and_says_so`.
- **D13** `on_the_chosen_device_an_input_list_change_does_not_reopen`: its own track's end reopens on the exact id.
- **D14** `the_saved_device_returning_reopens_on_it`.
- **D15** `a_reopen_runs_the_guard_on_the_new_stream`: a refusing guard gives `refused` and an unarmed loop.
- **D16** `a_window_focus_with_a_changed_input_list_reopens` and a visibility return: a hidden page does not look, a visible one does.
- **D17** `the_speech_line_follows_the_reopen`: real `speechMicGuard` with the `ad1378Routes` helper as in `voiceActivity.startup.test.ts`; `useHearingStore.getState().speech.label` is the new label.
- **D18** `at_the_limit_a_working_stream_is_kept`: at the same limit a dead stream is released and `failed` (stopped) is published. A4 extends it: 30 s later (the window has passed) a window `focus` and 500 ms give 5 opens and the status `{state:'open',label:'Microphone 4',missingChoice:null}` (message: "after the window a look retries the stream it gave up, because id-4 was never answered"). Red on `809a9caaf`: the released dead stream left `lastFailure` `null`, so no look retried it (row D-R37), and the look that the limit declined wrote the list with id-4 into the baseline (row D-R36).
- **D19** `a_devicechange_during_the_input_list_read_starts_no_second_reopen` (I1). Speech is in flight. A list change and `devicechange` arrive. The look's list read is held, and a second `devicechange` lands 500 ms after the first. The read resolves, then speech ends. `getUserMedia` runs exactly 2 times and is still 2 after 3 s more. Without I1 it runs 3 times (log `gum1,start,end,gum2,gum3`).
- **D20** `a_captain_reopen_during_the_input_list_read_is_not_replaced` (I2). The track ends and the look's read is held. `requestSpeechMicReopen()` runs with its `getUserMedia` held. The read resolves while that startup is still pending (D24 and D25 pin one already finished), then the open completes. After 2 s, `getUserMedia` has run 2 times and `_peekState()?.stream` is the Captain's stream. Without I2: 3 runs, and the Captain's startup is cancelled.
- **D21** `a_captain_reopen_inside_the_ended_debounce_is_not_followed_by_another` (I3). The track ends, and `requestSpeechMicReopen()` runs within 100 ms; the stream opens. A window focus follows with the list unchanged, then 1 s. `getUserMedia` has run 2 times. Without I3: 3.
- **D22** `a_reopen_says_opening_once_the_old_stream_is_released` (I4). The reopen's `createVadSession` is held. While it is held the status equals `{state:'opening'}` and the old track is stopped; after release the status is `open` with the new label. Without I4 it stays `open` with the old label.
- **D23** `a_reopen_whose_speech_detector_does_not_load_says_so_and_a_first_start_stays_silent` (I4). A first start with a null session resolves false, and the status equals `{state:'off'}`. Then a working start, then a reopen with a null session. The status equals `{state:'failed',kind:'unknown',detail:'the speech detector did not load',stopped:false}`, `speechMicStatusText` gives the exact composer text, and `_peekState()` is null. A4 replaces the Captain's reopen that ended the case with review round 3's R3-F3: with the detector back, the input list becomes empty with a `devicechange` and then holds Microphone A again (`input('id-a','Microphone A')`) with a second `devicechange`; after 500 ms, 2 opens, the status `{state:'open',label:'Microphone A',missingChoice:null}` and `_peekState()?.stream` is `streams[1]`. The reopen whose detector failed made no open attempt, so its baseline is `unknown` and the look retries (row D-R33). Red on `809a9caaf`: that reopen kept the departed stream's list, equal to the restored one, so the look saw no change.
- **D24** `a_captain_reopen_that_completes_during_the_input_list_read_is_not_replaced` (I2, I3). The first stream opens, its track ends, and the look's read of the input list is held. `requestSpeechMicReopen()` runs and the Captain's reopen completes: a second `getUserMedia`, the second stream is the open one, the status is `open`. The read then resolves and 5 s pass. `getUserMedia` has run exactly 2 times (log `gum1,gum2`), the second stream was not stopped and is still the open one, and the status is still `open`. The startup has already finished when the read resolves (D20 pins one still pending). Without the generation check after the read: a third `getUserMedia` call.
- **D25** `a_captain_reopen_that_completes_as_denied_during_the_input_list_read_is_not_retried` (I2, I3 and the denial rule). The same ordering, with the Captain's open rejected as `denied` (`NotAllowedError`). Before the read resolves the status is `failed` `denied` and no loop is armed. After it resolves and 5 s pass, `getUserMedia` has still run 2 times (no automatic retry) and the status is still `failed` `denied`. Without the generation check: a third call.
- **D26** `device_notifications_during_a_deferral_do_not_postpone_the_eight_second_limit` (I1 as refined in section 2, and the 8 s bound). An utterance is in flight. A device change makes a look defer the reopen: its poll is the one extra timer, `getUserMedia` has run once and the utterance is not cut. Then `focus` notifications arrive every 400 ms until 9 s after the first look (more than 20, each counted as reaching a listener), and 2 s more pass. The second open came no later than 8 s plus one poll (8250 ms) after the first look, the utterance was closed as captured exactly once before the old stream was released (log `gum1,start,end,stop1,gum2`), and there was no third open. Without the early return in `_scheduleReopen`: the second open came at 9300 ms.
- **D27** `a_saved_device_returning_while_its_fallback_reopen_is_held_reopens_on_it` (I3). The ordering of review round 2's P2. A guard arms every stream and its next check can be held (`holdableGuard()`). The saved device B is open on its exact id (the list holds A and B), and the guard's next check is made to wait. B goes away, its track ends and a `devicechange` fires. After the debounce the exact-id call has failed and the fallback has opened the default A (3 `getUserMedia` calls, the second on B's exact id and the third on the default), the guard's check is held, the status is `opening` and no loop is armed. B returns with a `devicechange`: the look finds the startup pending and reads nothing, and the opens stay 3. The check is released: the loop is armed on the fallback stream and the status is `open` 'Microphone A' with `missingChoice` 'Headset B'. After 500 ms: 4 opens, the fourth on B's exact id, the status `open` 'Headset B', and the fallback stream stopped.
- **D28** `a_stale_startup_neither_clears_nor_sets_the_baseline` (I3). The first start's read of the input list is held. The Captain's reopen starts a second open that is held after its call (its startup is not over), and a second Captain's reopen supersedes it and completes: 3 opens, and the third stream is the open one. B is plugged in as the default with no `devicechange`. The second open is released: its stream is stopped once and the third stream is still the open one. The first start's held read is released and answers the list that has B. A window `focus` and 500 ms later the look finds the list changed from what the third open answered and reopens: 4 opens and the status `open` 'Headset B'. Two stale writers are pinned: the superseded second open must not touch the baseline (row D-R30: under A4 it would set it `reading`, where it stays, so the look goes by the flag and misses B), and the first start's held read must not set it (row D-R26).
- **D29** `a_devicechange_during_the_baseline_read_leaves_the_baseline_unknown` (I3; renamed by A4, which counts only `devicechange`). The first stream is open. The Captain's reopen completes (2 opens, its stream is the open one) and its open starts a read of the input list, which is held. B is plugged in as the default and a `devicechange` fires, then the read is released: it answers the list that has B. After 500 ms: 3 opens and the status `open` 'Headset B'. A `devicechange` arrived before the answer, so the baseline is `unknown` and the look reopens (rows D-R24 and D-R25).
- **D30** `a_track_that_ends_during_the_startup_reopens` (I3, the track that ended before its listener). The Captain's reopen is under way: its open is held after its call, so its track exists and its startup is not over. The track ends, with no `devicechange`. The open is released: the loop is armed on the dead stream (its track is `ended`, and there are still 2 opens). After 500 ms: 3 opens, the third track live and the status `open` 'Microphone A'. Without the `readyState` check after the listener is attached (row D-R27) the dead stream is not reopened.
- **D31** `a_flip_back_while_the_baseline_read_is_held_is_followed` (I3). The saved device B is open on its exact id (the list holds A and B). B is unplugged: its track ends and a `devicechange` fires, and the Captain reopens at once, before the debounce. The exact-id call fails and the fallback opens the default A: 3 `getUserMedia` calls, the status `open` 'Microphone A' with `missingChoice` 'Headset B', and the read of the input list that the open started is held. B is plugged back with a `devicechange`, then the read is released: it answers the list as of its release, which has B. After 1 s: 4 opens and the status `open` 'Headset B'. On A2's tree the loop stays on the fallback, with B plugged in and the status still saying it is not connected. Under A4 the `devicechange` during the held read moves the count, so the baseline is `unknown` and the look reopens on B (D40 now names row D-R28).
- **D32** `a_flip_back_answered_by_a_read_as_of_its_call_is_followed` (I3). As D31, except that the held read answers the list as it was when the read began (a snapshot taken at the call, while B was away: A only), not as of its release. The same end: 4 opens and the status `open` 'Headset B'. On A2's tree the loop stays on the fallback, as in D31.
- **D33** `an_unplug_during_the_detector_load_is_part_of_the_open_and_its_return_is_followed` (I3). The saved device B is open. Its track ends and the debounce passes: the look reopens, and the reopen waits for the speech detector to load (held). B is unplugged with a `devicechange` while it waits, then the load is released: the exact-id call fails and the fallback opens the default A (3 calls, the status `open` 'Microphone A' with `missingChoice` 'Headset B'). The open answered the unplug: after 500 ms the input list has been read (a premise) and nothing reopens (still 3 calls). B is plugged back with a `devicechange`: after 1 s, 4 opens and the status `open` 'Headset B'. On A2's tree it fails at the step that reopens nothing (3 calls expected, 5 found).
- **D34** `a_list_change_while_the_open_is_held_is_answered` (I3). The first stream is open. The Captain's reopen starts a second open that is held after its call chose the default A. B is plugged in as the default and a `devicechange` fires, then the open is released: it keeps the device its call chose (the status `open` 'Microphone A'). After 500 ms: 3 opens and the status `open` 'Headset B'. The count that guards the baseline is taken before the first call, so this `devicechange` makes the baseline `unknown` (row D-R29 takes the count at the read, and the change is lost).
- **D35** `a_failed_reopens_list_is_the_baseline` (I3). The first stream is open. The input list becomes empty, the track ends, a `devicechange` fires, and the Captain reopens at once: the open fails (2 calls; the status equals `{state:'failed',kind:'no_device',detail:'NotFoundError',stopped:false}`). A4 inserts a step here: with the number of list reads taken first, a window `focus` and 500 ms; the list was read again (a premise) and there are still 2 opens ("the failed open's list is the baseline: a focus with that list retries nothing"). A is plugged back in as the default with a `devicechange`: after 500 ms, 3 opens and the status `open` 'Microphone A'. A failed open reads the list too, so the empty list is the known baseline: the focus finds no change and the plug-in is a change from it. Under fail-closed the inserted step is what pins that read (row D-R32 skips it: the baseline is then `unknown` and the focus retries the failed open, a third call). Green on `809a9caaf` and on A4.
- **D36** `a_silent_default_change_answered_by_a_startup_then_flipped_back_is_followed` (I3). The case gives the fake the pseudo entry that Chrome adds to the list (`deviceId` `default`, labelled with the default's name), so an OS default change shows in the list. The list holds A and a webcam D, the default is A, the guard's next check can be held (`holdableGuard()`), and the first start opens A. The OS default changes to D with no `devicechange`. The Captain's reopen opens the new default D and its guard check is held (2 calls, the status `opening`). The default flips back to A with a `devicechange` and the check is released: the loop is armed on D (the status `open` 'Webcam D'). After 500 ms: 3 opens and the status `open` 'Microphone A'. On A2's tree it fails at that step (3 calls expected, 2 found).
- **(no D37)** A4's cases start at D38: the D file held 37 cases (D8b included) before them, so no case number reads as a count.
- **D38** `an_announced_change_during_a_look_while_the_baseline_is_read_is_followed` (I3; review round 3's R3-F1). The first stream is open. The Captain's reopen runs with the read of the input list that its open starts held (`md.holdNextListRead()` before `requestSpeechMicReopen()`): 2 opens, its stream `streams[1]` is the open one, and the read is held (premises). With the number of list reads taken first, the next read is held too and a window `focus` and 500 ms start a look: one new read, held (premises). B is plugged in (`plugIn('id-b','Headset B')`) with a `devicechange`, then the look's read is released: still 2 opens (a premise). The baseline read is released and 500 ms pass: 3 opens and the status `{state:'open',label:'Headset B',missingChoice:null}`. Red on `809a9caaf`: the look found the baseline unknown, went by the flags it had cleared before its read, wrote the list with B, and the next look saw no change.
- **D39** `a_silent_default_change_after_a_focus_during_the_baseline_read_is_followed` (I3; R3-F2). The fake carries D36's pseudo `default` entry, and the list holds A and a webcam D (`input('id-d','Webcam D')`). The next list read is held and the first start opens A (the read is held, a premise). A window `focus` arrives, then the read is released and settles. The OS default changes to D with no event (`md.defaultId = 'id-d'`; `devicechangeSeen` is 0, a premise). After 500 ms: 2 opens and the status `{state:'open',label:'Webcam D',missingChoice:null}`. Red on `809a9caaf`: the focus counted as a notice, so the read's answer was dropped, the baseline stayed unknown and the look certified the stream by writing the list with D.
- **D40** `a_focus_while_the_baseline_is_read_reopens_nothing_and_keeps_the_baseline` (I3; guards A4's own choices). The same fake, with A and D. The first start opens A; the Captain's reopen runs with the read its open starts held: 2 opens, the read held (premises). A window `focus` and 500 ms: the look read the list (a premise) and there are still 2 opens (`reading` goes by the flag). The baseline read is released, settles, and 500 ms pass: 2 opens. Another `focus` and 500 ms: 2 opens (the focus left the baseline known). The OS default changes to D with no event, then a `focus` and 500 ms: 3 opens and the status `{state:'open',label:'Webcam D',missingChoice:null}`. Green on `809a9caaf` and on A4; it kills rows D-R28, D-R35 and D-R38.
- **D41** `an_unknown_baseline_after_a_failed_read_is_reconciled_by_one_reopen` (I3; R3-F2's rejected-read variant). The same fake. The next list read rejects (`md.enumerateDevices.mockImplementationOnce(async () => { throw new DOMException('', 'AbortError'); })`) and the first start opens A: its baseline is `unknown`. The OS default changes to D with no event, then a window `focus` and 500 ms: 2 opens and the status `{state:'open',label:'Webcam D',missingChoice:null}`. Another `focus` and 500 ms: still 2 opens (the reopen's read made the baseline known). Red on `809a9caaf`: the unknown baseline went by the flags, so the look certified A by writing the list with D.
- **D42** `the_limit_releasing_a_stream_whose_baseline_read_is_held_leaves_the_baseline_unknown` (I3; A5, the probe finding of seeds 278247 and 348782). Every open fails: `md.failure = 'NotReadableError'`, then `startVoiceActivity()` resolves `false` and `settle()`. Two automatic reopens: `listChange(1)` and `listChange(2)`, after each `1 + n` opens (message `automatic reopen ${n}`). The look of the third must read at once and the third reopen's read must be held: `md.enumerateDevices.mockImplementationOnce(async () => md.list())`, then `const read = md.holdNextListRead()`. `listChange(3)`: 4 opens (`automatic reopen 3`), the status equals `{state:'failed',kind:'in_use',detail:'NotReadableError',stopped:false}` (message "the third reopen's open failed", a premise), and `read.held()` is true ("the third reopen's open failed and its read of the input list is held", a premise). `plugIn('id-b','Headset B')`, `deviceChange()`, `advance(DEBOUNCE_MS)`: still 4 opens ("a fourth reopen within 30 s is not tried") and `getSpeechMicStatus()` equals `{state:'failed',kind:'in_use',detail:'it keeps disconnecting',stopped:true}` (the limit has released the loop while the read was held). `read.release()`, `settle()`, `advance(30_000)`; then `md.failure = null` and `focusAndLook()`: 5 opens (message "after the window the look retries the stream the limit gave up: the read its startup could no longer answer left the baseline unknown") and the status equals `{state:'open',label:'Headset B',missingChoice:null}`. **Red on `df2211442`** at the 5-opens assertion (got 4): the release made the third reopen's startup stale, `_recordBaseline` dropped the read's answer, the baseline stayed `reading`, so the look went by the `devicechange` flag, which the limit's look had consumed. Kills row D-R39.
- **D43** `a_dead_stream_released_at_the_limit_keeps_its_opens_list_as_the_baseline` (I3; A5, guards the narrowing to `reading`). `begin()`, then D18's loop of three: `plugIn(`id-${n}`, `Microphone ${n}`)`, `deviceChange()`, `advance(DEBOUNCE_MS)` (`1 + n` opens), `advance(DEBOUNCE_MS)`. The status equals `{state:'open',label:'Microphone 3',missingChoice:null}` (a premise, as in D18). `md.tracks[3].end()` (its `endedSeen` is 1, a premise) and `advance(DEBOUNCE_MS)`: 4 opens, `_peekState()` null and the status `{state:'failed',kind:'unknown',detail:'it keeps disconnecting',stopped:true}`. `advance(30_000)`, then `focusAndLook()`: still 4 opens (message "the list has not changed since the dead stream opened: a focus retries nothing"). `plugIn('id-4','Microphone 4')`, `deviceChange()`, `advance(DEBOUNCE_MS)`: 5 opens and the status `{state:'open',label:'Microphone 4',missingChoice:null}`. The third reopen's read had answered before the track ended, so the baseline was known when the limit released the stream, and A5 leaves a known baseline as it is. Green on `df2211442` and on A5. Kills row D-R40 at the focus step (the unconditional form makes the baseline `unknown`, so the focus retries: 5 opens).

**M3. `ui/src/__tests__/ProfileChatTab.bf1022.test.tsx`** (copies `ProfileChatTab.bf301.test.tsx`'s mocks and render helper):
- **S1** `a_failed_microphone_shows_its_reason_in_one_named_status_region`.
- **S2** `the_microphone_reason_takes_the_place_of_the_speech_model_error`: with both, `bf1022-mic-status` is present, `bf1011-stt-error` is absent, and one `role="status"` is named `Microphone status`.
- **S3** `an_open_microphone_shows_no_status`.
- **S4** `a_missing_chosen_microphone_is_said`.

**M3. `ui/src/components/bridge/__tests__/BridgeEnvironment.mic.bf1022.test.tsx`:**
- **B1** `the_picker_lists_system_default_and_the_named_inputs_and_is_never_disabled`.
- **B2** `choosing_a_device_saves_it_and_reopens_and_system_default_removes_the_key`.
- **B3** `a_saved_device_that_is_not_listed_shows_as_not_connected`.
- **B4** `reopen_stays_focusable_while_opening`: `aria-disabled` and `aria-busy`; focus kept.
- **B5** (seam) `a_denied_open_then_a_device_choice_reopens_and_the_field_says_what_is_open`: real `voiceActivity` with a fake `mediaDevices`.
- **B6** `without_names_the_field_says_names_appear_once_allowed`.

**Pins checked (unchanged):**
- `voicewave.test.tsx:49`: E5 keeps the substring.
- `voicewave.test.tsx:53`, `:61` and `:72-74`: deps unchanged.
- `audioControl.test.tsx:1063`: no `callMicEnabled`.
- `src/__tests__/voiceActivity.test.ts:53-59`: no choice gives the same argument.
- `BridgeEnvironmentFeed.ad1202.test.tsx:187` (four switches; none added), `:254` (combobox name `Voice` is exact), `:531-537` (the new `Button` meets them).
- `convertedAreas.guard` (shared `Select` and `Button`).
- `ProfileChatTab.bf301.test.tsx:306-391` (the BF-1011 region when no mic status).
- `bf1027` M4.

**Pins that change (A1):** `voiceActivity.guard.test.ts` `guard_absent_unchanged`, `options_without_a_guard_are_unchanged_too`. Intent: no guard option, no guard consulted. They asserted `getAudioTracks` not called; BF-1022 now reads the audio track for its `ended` listener and label (§3.5 item 8). They now assert `getSettings` not called (only a guard reads it, `speechMicGuard.ts:100`) and `useHearingStore.getState().speech` null (`:106` writes it whatever the verdict). A default-guard mutant fails both.

## 5. Enumeration (for the reviewer)

**Consumers:**
- `startVoiceActivity`/`stopVoiceActivity`: `App.tsx:117-124`, `CompactApp.tsx:137-144`, `hearingLink.ts:39`.
- `subscribePcm`: `transformersStt.ts:718`, `whisperStt.ts:164`, `bargeInDetector.ts:134`, `conversationController.ts:343`, `ProfileChatTab.tsx:422`.
- `armConversationMode`: only `ProfileChatTab.tsx` (`:2148`, `:2361`).
- `_enterSilencePending`: `:409`, `:453`, `:480`.

**Factory mocks** (a new export of these modules would break them):
- `voiceActivity`: 17 test files at M1 (`13d71fafd`; M1 added `conversationController.replyHold.bf1025.test.ts`), still 17 after M3 (`d4bb9160d`). They are unaffected because consumers read only `speechMicDevice`.
- `conversationController`: 18 test files at M1 (`13d71fafd`), 19 after M3 (`d4bb9160d`; M3's `ui/src/__tests__/ProfileChatTab.bf1022.test.tsx` is the nineteenth). Unaffected because `ArmOptions` is type-only.
- `speechMicGuard`, `BridgeEnvironment`, `speechMicDevice`: no mocks.

**`?raw` scanners of the changed files:**
- `ProfileChatTab.tsx`: `ad1075`, `ad1062` (regex), `audioControl` (regex, `:1063-1064`), `a2ui`, `voicewave` (regex), `threadTranscript`, `voice.balancedEnd` (regex).
- `BridgeEnvironment.tsx`: `convertedAreas.guard` (regex scanner).
- None for `voiceActivity.ts`, `conversationController.ts` or `speechMicDevice.ts`.
- `navigation/__tests__/singleEntry.guard.ad1308.test.ts` (`import.meta.glob` `?raw` over all production source; looks only for `openAgentProfile`, `openGroupChatThread`, `openWardRoom`).
- Before editing, grep each changed line in those tests (BF-1027 amendment A1).

**e2e:** no pin names `bf1011-stt-error`, `speech-mic` or `profile-chat-mic`. The only e2e config fixture has `vad_engagement_enabled: false`, so the config starts no loop. One spec starts it itself (A1): `ui/e2e/meeting-avatars.spec.ts` imports `voiceActivity.ts` in Chromium and calls `startVoiceActivity` (press-to-talk path, no conversation arm); §7 runs it.

## 6. Mutation table (M4, M5)

**Rows (A1; stated only here; A5):** 62: part B1025 16, part B1022 46.

**Rules (BF-1064 §6):**
- Count each `old` with `grep -c -F`; each must print 1 in its file.
- The baseline passes first.
- Restore the file after every row.
- A kill counts only when the failing test's name is the row's case.
- Record the base tree and each file's sha256. This is the campaign of record: a Builder whose files match does not repeat it.

**Part B1025 (M4):** `npx vitest run src/audio/__tests__/voiceActivity.hangover.bf1025.test.ts src/audio/__tests__/conversationController.replyHold.bf1025.test.ts src/audio/__tests__/conversationController.hangover.bf1025.test.ts src/components/profile/__tests__/ProfileChatTab.audioControl.test.tsx`

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| V-R1 | voiceActivity | `if (typeof asked === 'number' && Number.isFinite(asked) && asked > hangover) hangover = asked;` | (empty) | H1 |
| V-R2 | voiceActivity | `} else if (now - _silenceStartAt >= _speechEndHangoverMs()) {` | `} else if (now - _silenceStartAt >= SILENCE_HANGOVER_MS) {` | H1 |
| V-R3 | voiceActivity | `return Math.min(hangover, SPEECH_END_HANGOVER_MAX_MS);` | `return hangover;` | H4 |
| C-R1 | controller | `active = now - _replyHoldSince < REPLY_HOLD_MAX_MS && replyActive() === true;` | `active = replyActive() === true;` | T3 |
| C-R2 | controller | `if (active) _idleSince = now;` | (empty) | T1 |
| C-R3 | controller | `if (!refresh) _replyHoldSince = enteredAt;` | `_replyHoldSince = enteredAt;` | T5 |
| C-R4 | controller | `if (replyActive === undefined) {` | `if (true) {` | T1 |
| C-R5 | controller | `active = false; // Tier-2: a predicate that throws cannot keep the mic open` | `active = true;` | T6 |
| C-R6 | controller | `speechEndHangoverMs: CONVERSATION_SPEECH_END_HANGOVER_MS,` | (empty) | T7 |
| C-R7 | controller | `_silenceTimer = setTimeout(tick, REPLY_POLL_MS); // next look` | (empty) | T2 |
| C-R8 | controller | `_enterSilencePending(owner, true);` | `_enterSilencePending(owner);` | T5 |
| P-R1 | chat | `replyActive: () => sendingRef.current \|\| ttsActiveRef.current \|\| speakingAgentIdRef.current != null,` | (empty) | R-UI1 |
| P-R2 | chat | `sendingRef.current = sending;` | (empty) | R-UI1 |
| P-R3 | chat | `canListen: () => speakingAgentIdRef.current == null && !ttsActiveRef.current,` | `canListen: () => speakingAgentIdRef.current == null,` | R-UI2 |
| P-R4 | chat | `const silenceTimeoutMs = conversationSilenceTimeoutMs(); // BF-1025 S1: the Captain's release time` | `const silenceTimeoutMs = 30000;` | R-UI3 |
| P-R5 | chat | `return typeof value === 'number' && Number.isInteger(value) && value >= 1000 && value <= 300000 ? value : 30000;` | `return typeof value === 'number' ? value : 30000;` | R-UI4 |

**Part B1022 (M5):** `npx vitest run src/audio/__tests__/speechMicDevice.bf1022.test.ts src/audio/__tests__/voiceActivity.deviceFollow.bf1022.test.ts src/__tests__/ProfileChatTab.bf1022.test.tsx src/components/bridge/__tests__/BridgeEnvironment.mic.bf1022.test.tsx`

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| D-R1 | voiceActivity | `if (md && typeof md.addEventListener === 'function') md.addEventListener('devicechange', onDeviceChange);` | (empty) | D1 |
| D-R2 | voiceActivity | `handler.onSpeechEnd?.(at); // close the utterance as captured` | (empty) | D5 |
| D-R3 | voiceActivity | `if (!ended && _speechActiveForTap) {` | `if (false) {` | D6 |
| D-R4 | voiceActivity | `if (follow.attempts.length >= AUTO_REOPEN_LIMIT) {` | `if (false) {` | D8 |
| D-R5 | voiceActivity | `if (!state.open) return state.listChanged && state.lastFailure !== null && state.lastFailure !== 'denied' && state.lastFailure !== 'unsupported';` | `if (!state.open) return state.listChanged && state.lastFailure !== null;` | D9 |
| D-R6 | voiceActivity | `if (choice !== null && failure.kind === 'no_device' && !cancelled()) {` | `if (false) {` | D12 |
| D-R7 | voiceActivity | `if (state.onChoice) return false; // on the chosen device: only its end reopens it` | (empty) | D13 |
| D-R8 | voiceActivity | `_setFollowTimer(follow, DEVICE_CHANGE_DEBOUNCE_MS, () => { void _considerReopen(follow); });` | `void _considerReopen(follow);` | D3 |
| D-R9 | voiceActivity | `publishSpeechMicStatus({ state: 'failed', kind: failure.kind, detail: failure.detail, stopped: _follow?.stopped ?? false });` | (empty) | D7 |
| D-R10 | voiceActivity | `  follow.detach();` | (empty) | D10 |
| D-R11 | voiceActivity | `track.addEventListener('ended', onEnded);` | (empty) | D4 |
| D-R12 | voiceActivity | `follow.attempts = []; // the Captain's action resets the automatic limit` | (empty) | D8b |
| D-R13 | voiceActivity | `if (state.ended) return true;` | (empty) | D4 |
| D-R14 | voiceActivity | `if (_state?.active && !_trackEnded()) return false; // a working stream stays: only a dead one is given up` | (empty) | D18 |
| D-R15 | voiceActivity | `publishSpeechMicStatus({ state: 'refused' });` | (empty) | D15 |
| D-R16 | voiceActivity | `if (doc?.visibilityState === 'visible') _scheduleReopen('focus');` | `if (false) _scheduleReopen('focus');` | D16 |
| D-R17 | voiceActivity | `if (follow.timer !== null) clearTimeout(follow.timer); // one timer at a time` | (empty) | D19 |
| D-R18 | voiceActivity | `if (_pending !== null \|\| _generation !== generation) {` | `if (false) {` | D20 |
| D-R19 | voiceActivity | `follow.trackEnded = false; // the reopen answers the reasons gathered for the old stream` | (empty) | D21 |
| D-R20 | voiceActivity | `publishSpeechMicStatus({ state: 'opening' }); // the old stream is released; the new open is pending` | (empty) | D22 |
| D-R21 | voiceActivity | `if (reopen && !cancelled()) _openFailed({ kind: 'unknown', detail: 'the speech detector did not load' });` | (empty) | D23 |
| D-R22 | voiceActivity | `if (_pending !== null \|\| _generation !== generation) {` | `if (_pending !== null) {` | D24 |
| D-R23 | voiceActivity | `if (follow.reopenDue && reason !== 'ended') return;` | `if (false) return;` | D26 |
| D-R24 | voiceActivity | `follow.deviceChanges += 1; // A4 (I3): a list change the open in progress may not have answered` | (empty) | D29 |
| D-R25 | voiceActivity | `follow.baseline = follow.deviceChanges === deviceChanges && fingerprint !== null ? { state: 'known', list: fingerprint } : { state: 'unknown' };` | `follow.baseline = fingerprint !== null ? { state: 'known', list: fingerprint } : { state: 'unknown' };` | D29 |
| D-R26 | voiceActivity | `if (_follow !== follow \|\| _generation !== generation) return; // a newer startup or a release (a stop, or the limit giving up a dead stream) owns the baseline now` | `if (_follow !== follow) return; // a newer startup or a release (a stop, or the limit giving up a dead stream) owns the baseline now` | D28 |
| D-R27 | voiceActivity | `if (track.readyState === 'ended') _scheduleReopen('ended'); // A2 (I3): it ended before its listener existed` | (empty) | D30 |
| D-R28 | voiceActivity | `follow.baseline = { state: 'reading' };` | (empty) | D40 |
| D-R29 | voiceActivity | `void _recordBaseline(generation, changesAtOpen); // A4 (I3): the list as of the open, opened or failed` | `void _recordBaseline(generation, _follow?.deviceChanges ?? 0); // A4 (I3): the list as of the open, opened or failed` | D34 |
| D-R30 | voiceActivity | `if (!follow \|\| _generation !== generation) return;` | `if (!follow) return;` | D28 |
| D-R31 | voiceActivity | `void _recordBaseline(generation, changesAtOpen); // A4 (I3): the list as of the open, opened or failed` | (empty) | D2 |
| D-R32 | voiceActivity | `void _recordBaseline(generation, changesAtOpen); // A4 (I3): the list as of the open, opened or failed` | `if (stream !== null) void _recordBaseline(generation, changesAtOpen); // A4 (I3): the list as of the open, opened or failed` | D35 |
| D-R33 | voiceActivity | `if (_follow) _follow.baseline = { state: 'unknown' }; // A4 (I3): the departed stream's list describes no stream now` | (empty) | D23 |
| D-R34 | voiceActivity | `if (baseline.state === 'unknown') return true; // fail-closed: at most one reopen, under the limit` | `if (baseline.state === 'unknown') return sawChange; // fail-closed: at most one reopen, under the limit` | D41 |
| D-R35 | voiceActivity | `if (fingerprint === null \|\| baseline.state === 'reading') return sawChange;` | `if (fingerprint === null) return sawChange;` | D40 |
| D-R36 | voiceActivity | `const listChanged = _listChanged(follow.baseline, fingerprint, sawChange); // A4 (I3): a look never writes the baseline` | `const listChanged = _listChanged(follow.baseline, fingerprint, sawChange); if (fingerprint !== null) follow.baseline = { state: 'known', list: fingerprint };` | D18 |
| D-R37 | voiceActivity | `follow.lastFailure ??= 'unknown'; // A4: the dead stream it releases is a retryable failure (section 2: a list change retries)` | (empty) | D18 |
| D-R38 | voiceActivity | `if (reason === 'devicechange') {` | `if (reason !== 'ended') {` | D40 |
| D-R39 | voiceActivity | `if (_follow && _follow.baseline.state === 'reading') _follow.baseline = { state: 'unknown' }; // A5 (I3): the read in flight belongs to a startup this release made stale, so it will never answer` | (empty) | D42 |
| D-R40 | voiceActivity | `if (_follow && _follow.baseline.state === 'reading') _follow.baseline = { state: 'unknown' }; // A5 (I3): the read in flight belongs to a startup this release made stale, so it will never answer` | `if (_follow) _follow.baseline = { state: 'unknown' }; // A5 (I3): the read in flight belongs to a startup this release made stale, so it will never answer` | D43 |
| K-R1 | device | `case 'NotAllowedError': case 'SecurityError': case 'PermissionDeniedError': return { kind: 'denied', detail };` | (empty) | K1 |
| K-R2 | device | `const inputs = all.filter((d) => d.kind === 'audioinput' && !PSEUDO_IDS.has(d.deviceId));` | `const inputs = all.filter((d) => d.kind === 'audioinput');` | K3 |
| U-R1 | chat | `{micStatusText !== null && !micMenuOpen ? (` | `{false ? (` | S1 |
| U-R2 | bridge | `requestSpeechMicReopen(); // the choice applies now` | (empty) | B2 |
| U-R3 | bridge | ``options.push({ value: micChoice.deviceId, label: mics.named ? `${micChoice.label} (not connected)` : micChoice.label });`` | (empty) | B3 |
| U-R4 | bridge | `pending={micStatus.state === 'opening'}` | (empty) | B4 |

- D-R10's `old` has two leading spaces and is a whole line: count it line-anchored with `git grep -c -P "^  follow\.detach\(\);\r?$" -- ui/src/audio/voiceActivity.ts`, which prints 1 on a CRLF working tree and on an LF one (`rg -c --crlf "^  follow\.detach\(\);$" ui/src/audio/voiceActivity.ts` also prints 1). A plain `$` anchor (`grep -c -E "^  follow\.detach\(\);$"`, read here with `git grep -c -E` and `rg -c`, which anchor the same way) prints nothing on a CRLF working tree, because `$` meets the carriage return; on an LF tree it prints 1.
- **Rows D-R16 to D-R23 (A1, review round 1):** each `old` is unique in `voiceActivity.ts`. D-R17, D-R19 and D-R20 are unique by a trailing comment: look-alike lines without it exist (`_endFollow`'s uncommented `clearTimeout` line, `_considerReopen`'s `follow.trackEnded = false;`, `_startup`'s `publishSpeechMicStatus({ state: 'opening' });`). D-R18 and D-R22 share one `old`, `_considerReopen`'s post-read check: no other line holds `_pending !== null` (the check before the read is `if (_pending) {`), and a row's `old` must be unique in its file, not across rows. D-R22's `new` is that check as it was before review round 1, and D-R23's `old` is the early return in `_scheduleReopen`: the code before the repair is behaviourally those two mutants, and D24, D25 and D26 were red on it (D24 and D25: a third `getUserMedia` call; D26: the second open at 9300 ms against the 8250 ms limit).
- **Rows D-R24 to D-R38 (A4, the round-three brake; D-R27 is A2's, unchanged):** each `old` is unique in `voiceActivity.ts` as section 3.5 lists it (before A4 no line of code held `baseline`, `deviceChanges` or `_listChanged`, and the word `baseline` stood only in the doc comment of A3's `_recordFingerprint`; `reason === 'devicechange'` occurs once). One group of rows shares one `old`, as D-R18 and D-R22 do: D-R29, D-R31 and D-R32 share the call in `_startup`'s inner `finally` (`new`: the count taken at the read; no call; a call only after an open that gave a stream). D-R25 no longer shares its `old`: it is the answer's write (its `new` drops the count's condition), and D-R26 is the guard line after the read's `await` (its `new` drops the generation's condition). D-R30 removes the generation check at the start of `_recordBaseline` (a superseded startup then sets the baseline `reading`, where it stays, so a look goes by the flag) and D-R26 the one after the `await` (the held read of an earlier startup then writes the baseline); D28 pins both. `_follow !== follow` in D-R26's line has no row: a stop moves the generation, so that mutant is equivalent. D-R28 (no `reading` state: the baseline stays `unknown` through the read, so a focus during it reopens) is named by D40; D31 and D32 hold under A4 by the count. D-R36 (the look writes the baseline again) and D-R38 (a `focus` counts as a `devicechange`, flag and count) are the choice A4 replaced, as mutants; D-R34 (an `unknown` baseline goes by the flag) is A3's fail-open rule. The campaign of record for A4 reruns every row of file `voiceActivity` (V-R1 to V-R3, D-R1 to D-R38) and every row a D case kills, and records the `voiceActivity.ts` sha256.
- **Rows D-R24 to D-R32 as A2 and A3 wrote them (historical, tree `6f24d1af8`; A4 replaced the code they name):** D-R25 and D-R26 shared the answer-time write of `_recordFingerprint`, and D-R29, D-R31 and D-R32 its call in `_startup`'s inner `finally`; D-R24 was named for D27 under A2 and for D29 under A3. The code Builder ran the D file against each mutated `old` on that tree before its campaign: D-R24 and D-R25 failed D29, D31 and D34; D-R26 and D-R30 failed D28 only; D-R28 failed D31 and D32; D-R29 failed D34 only; D-R32 failed D35 only; D-R31 failed D2, D16, D28, D29, D31, D32 and D33.
- **Rows D-R39 and D-R40 (A5, the pre-review probe finding):** both share one `old`, the whole line A5 adds to `_releaseLoop` (`:774` after A5), as D-R18 and D-R22 share theirs; it is unique in `voiceActivity.ts` (no other line holds `_follow.baseline.state` or `A5 (I3)`), and it holds no other row's `old` (D-R33's starts `if (_follow) _follow.baseline`, D-R28's is `follow.baseline = { state: 'reading' };`). D-R39 removes it, which is the A4 code: D42 kills it (4 opens where 5 are expected). D-R40 drops the `reading` condition, so a release also turns a known baseline into `unknown` (A5's rejected option 1): D43 kills it (a focus after the window retries a dead stream whose list never changed). The campaign of record for A5 reruns every row of file `voiceActivity` (V-R1 to V-R3, D-R1 to D-R40: 43 rows) and every row a D case kills, and records the `voiceActivity.ts` sha256; the rows of the other four files stand on A4's campaign of record (Review round 3) when their sha256 equal the ones recorded there.
- **Expected survivors:** none, D-R24 to D-R40 included (A4's kills are in Review round 3: the code Builder's runs of the D file, then the campaign of record; A5's go in the A5 paragraph of the Build notes). Rerun the uniqueness counts after any repair round.

## 7. Browser verification

**No new spec.**
- Chromium's fake devices fire no `devicechange`, and an unplug cannot be produced.
- A denial spec would need `vad_engagement_enabled` and the Silero model assets served.
- The seam cases X1, B5 and D17 cover the chain in Vitest.
- The live device behaviour is the Captain's check (§13).
- **Regression runs** (M3): `npx playwright test -c playwright.ad1202.config.ts` (the Environment station) and `npx playwright test -c playwright.bf1027.config.ts` (port 5229; the call arm). Before each run, check its port is free with `netstat -ano | findstr :<port>`. A third regression run is the orchestrator's, not an M3 command: `ui/e2e/meeting-avatars.spec.ts` is the only browser spec that runs `startVoiceActivity`; it hard-codes port 5173, which another project's dev server holds, so it runs in the Playwright lab on a port variant, never with the default config (that config reuses any server already on the port). The check compares with the base: the same tests pass and the same tests fail with the same failure text (on `origin/main` `20678b2ef` the two `bounds telemetry and recovers asset errors` cases fail on an unrelated title assertion).

## 8. Milestones (each Builder delegation is bounded at about 150 tool calls)

Run from `ui/`.

| M | Files | Commands | Commit body records |
|---|---|---|---|
| M1 | `voiceActivity.ts` (§3.1), `conversationController.ts`, `ProfileChatTab.tsx` (E1-E6), 3 new test files, `ProfileChatTab.audioControl.test.tsx` | `npx tsc -b`; `npx vitest run src/audio/__tests__/voiceActivity src/__tests__/voiceActivity.test.ts src/audio/__tests__/conversationController src/__tests__/BargeInDetector.test.ts src/components/profile/__tests__ src/__tests__/ProfileChatTab src/audio/__tests__/voice.balancedEnd.test.tsx` | cases, the baseline count before and after |
| M2 | `speechMicDevice.ts` (new), `voiceActivity.ts` (§3.5 with A1), 2 new test files, `voiceActivity.guard.test.ts` (§4, pins that change) | `npx tsc -b`; `npx vitest run src/audio/__tests__/speechMicDevice src/audio/__tests__/voiceActivity src/__tests__/voiceActivity.test.ts src/audio/__tests__/speechMicGuard src/components/perception/__tests__ src/__tests__/CompactApp src/__tests__/App` | the same, plus "A1 applied" and D19–D23 red on the tree before §3.5's A1 edits |
| M3 | `BridgeEnvironment.tsx`, `ProfileChatTab.tsx` (E7-E9), 2 new test files | `npx tsc -b`; `npx vitest run src/__tests__/ProfileChatTab src/components/profile/__tests__ src/__tests__/BridgeEnvironment.test.tsx src/components/bridge/__tests__ src/components/ui/__tests__/convertedAreas.guard.test.ts src/__tests__/voiceE2E.smoke.test.tsx`; §7's two Playwright runs | the same, plus the Chromium version |
| M4 | §6 part B1025; documents (§12) | §6 | the campaign of record, part B1025 |
| M5 | §6 part B1022 | §6 | the campaign of record, part B1022 |

- A1 is applied on M2's uncommitted tree: first run D19-D23 without §3.5's A1 edits (each must fail), then apply them.
- If a browser spec cannot boot in this work tree (BF-1010's note on the `ui/node_modules` junction), run it in the Playwright lab and say so.
- **Leftovers (AD-1359):** remove only what this change made unused; nothing is expected. List each judgement you made where this prompt is silent.

## 9. What does not change

- §0's out-of-scope files.
- Press-to-talk's 700 ms pause.
- The 1:1 non-call timer (it gains only the setting).
- AD-985's echo refresh.
- BF-1027's call election and its E7 guard and deps.
- The HearingStatus speech line (it follows the reopen through the guard).
- No new `localStorage` key other than `hxi_speech_mic_device`.
- No route, config field or event.

## 10. Follow-ups and inheritance

1. **F1 (HXI; the orchestrator files a BF after a duplicate search).** While a reply is pending, `sendText` returns early on `sending` (`ProfileChatTab.tsx:1672`), so a Captain utterance is dropped silently and the controller still enters `silence_pending`. The open mic now stays armed through the wait, which widens that window from at most 30 s to the whole wait.
2. **Slice 2 of #1959 inherits** (the orchestrator posts this list on #1959):
   - Barge-in in a call: the AD-985 path never enters `agent_speaking`, so the AD-760 detector never attaches. E5's echo gate drops the Captain's words while the agent speaks; a headset interrupt replaces that for headsets.
   - `conversation_barge_in_enabled` (`config.py:507`) is unread by the HXI.
   - Thresholds, calibration and server logging (a route: main lane).
   - The "still listening" cue: needs a tap event for a hangover in progress.
   - The "released" cue: use the existing `onStateChange` arm option (the test files that mock the controller are counted in section 5, so no new import).
   - The pause length as a setting: a config field (main lane) or a per-browser value next to the device choice.
   - `REPLY_HOLD_MAX_MS` and `CONVERSATION_SPEECH_END_HANGOVER_MS` stay the owners of those values.
3. **#1955 after this:** the Captain's live device switch (§13). Following an OS default change in Chrome without a list change is not covered; the device choice is the path.

## 11. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1022 (#1955) and BF-1025 slice 1 (#1959), UI only.
> - The speech stream reopens with the same constraints when its track ends, or when the audio-input list changes while it follows the default. It is debounced, waits out an utterance (at most 8 s) unless the track ended (then closes it as captured), allows at most 3 automatic reopens per 30 s, never auto-retries a denial, and reruns the hearing guard.
> - A per-browser device choice lives in Bridge, Environment; a missing device falls back and says so.
> - A failed open is named in the composer's one status region and in the Bridge field.
> - Conversation mode asks a 1.5 s end-of-speech hangover.
> - In a call the release timer counts only quiet after the agent's turn (`replyActive`), trusted for 180 s, with the Captain's release-time setting, and the agent's own speech is echo in a 1:1 call.
>
> Contract: `prompts/bf-1022-1025s1-mic-device-and-call-release.md`.
>
> **Properties.**
> 1. Production lines change only in `voiceActivity.ts`, `conversationController.ts`, `speechMicDevice.ts` (new), `ProfileChatTab.tsx` (E1-E9) and `BridgeEnvironment.tsx`. `voiceActivity.guard.test.ts` changes two pins (§4). Nothing under `src/` (Python), `tests/`, `App.tsx` or `CompactApp.tsx` changes.
> 2. Without `replyActive` the release timer is today's; without a saved choice the `getUserMedia` argument is today's.
> 3. No component or controller reads a new export of `voiceActivity` or `conversationController`.
> 4. `replyActive` exists only past BF-1027's `callPlaysElsewhere` guard; the arm effect's deps are unchanged.
> 5. No automatic reopen spins: a burst gives one reopen, at most 3 per 30 s, none after `denied` or `unsupported`, and a working stream is never released for the limit.
> 6. No utterance is lost silently: a deferred reopen waits for the end of speech (at most 8 s); otherwise the utterance is closed as captured before the stream is released.
> 7. "Reopen microphone" is never natively disabled. At most one status region renders in the composer corner, named `Microphone status`.
> 8. The picker never calls `getUserMedia`.
> 9. The §4 pins still match; each §6 `old` occurs exactly once.
> 10. The follow holds one timer, and no published `open` outlives its stream (§2 I1-I4).
> 11. Every write of `_generation` takes the baseline out of `reading` (`_beginStartup` writes `unknown`; `_releaseLoop` turns `reading` into `unknown`, amendment A5), and a known baseline survives a release. A look never writes the baseline. Cases D42 and D43, rows D-R39 and D-R40; hazard H7 (section 2) is accepted, with no code change.
>
> **Tags.** Severity, reach, regression, size. The Builder's listed judgements are attached.
>
> **Consumers.** `App`/`CompactApp` (start/stop), `hearingLink` (stop), the PCM-tap subscribers, every ProfileChatTab mount, the Bridge Environment station, the ProfileChatTab and Bridge Vitest suites, `ad1202-bridge-shell.spec.ts`, `bf1027-one-call-speaker.spec.ts`.
>
> **Live probes.** None.

## 12. Tracking (M4, in this order)

**Verify-first on the base:**
- `grep -c -F "### BF-1027 -- " DECISIONS.md` prints 1, and `PROGRESS.md:3` starts `**BF-1027 (`.
- If either is absent, do not wait: put the new entries at the top and report it. The orchestrator's merge before the gate puts them in order (newest first, ours above BF-1027's).

1. **This prompt:** append `## Build notes`: the campaigns of record, the M3 browser results, and any departure with evidence.
2. **`PROGRESS.md`:** a new top entry above BF-1027's, with the host's local date:
   `**BF-1022 + BF-1025 slice 1 (<date>), #1955 #1959 -- the HXI's speech mic follows a device change and says why it will not open; conversation mode waits 1.5 s before ending the Captain's turn, and a call's open mic stays armed through the agent's turn.**`
   Bullets:
   - Cause (§1);
   - Change (§2; rebuild `ui/dist`, no restart);
   - Tests (the named-case count from §4; the two campaigns of record);
   - The Captain sees (§13);
   - Not done (F1, slice 2, §10.3);
   - Contract path.
3. **`DECISIONS.md`:** directly under `## Era V — Civilization (Phases 31-36)`, above BF-1027. ASCII:

   `### BF-1022 -- the speech mic follows a device change, keeps a per-browser choice, and says why it will not open (<date>, #1955)`
   - **The rule.** The speech stream reopens with the same constraints when its track ends, or when the audio-input list changes while it follows the system default (checked on devicechange, focus and visibility). It waits for the end of an utterance (at most 8 s) unless the track ended (then the utterance is closed as captured), tries at most three automatic reopens per 30 s, never retries a denied microphone by itself, and runs the hearing guard on every new stream. A per-browser choice (Bridge, Environment, Speech microphone; `hxi_speech_mic_device`) opens a device by exact id; a missing one falls back to the default and says so. A failed open is named in the composer's one status region and in the Bridge field.
   - **Why.** An ended track never resumes by itself, and Chrome fires no devicechange when the OS default changes (mediacapture-main #1058). The explicit choice is the path that does not depend on the browser noticing.
   - **Not covered.** An OS default change in Chrome without a list change; the wake-word and camera paths; the AD-1378 music input.
   - **Rejected.** Swapping the source node in the old AudioContext (skips the guard); reopening on every devicechange (output changes would cut the mic); a picker in the per-agent mic menu.

   `### BF-1025 slice 1 -- conversation mode waits 1.5 s before ending the Captain's turn; a call's open mic counts only the quiet after the agent's turn (<date>, #1959)`
   - **The rule.** The PCM tap ends speech after the longest hangover a subscriber asks (at least 700 ms, at most 5 s). The conversation controller asks 1500 ms; press-to-talk keeps 700 ms. In a call the release timer counts only time with no pending reply and no speech (`replyActive`), trusts that signal for at most 180 s after the Captain's last utterance, and uses the Captain's `cognitive.conversation_silence_timeout_ms`. In a 1:1 call the agent's own speech is echo for the open mic, as in a group meeting.
   - **Why.** A turn takes 15-60 s to start plus its speech, so a 30 s timer started at submit released the mic before the agent finished. Each activity source is self-bounded, and the 180 s bound covers a stuck one.
   - **Not covered.** Slice 2 (section 10.2).
   - **Rejected.** Awaiting the whole reply in the submit (sendText refuses a second send); caller edge refreshes only; a global hangover setter.
4. **`docs/development/roadmap.md`:** no row.
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` without `--online`.
6. **One documents commit:** stage by path; never `git add -A`.
7. **Verify:** `gen_ad_ledger.py --check` exits 0.

## 13. PR text rules

- **Subject:** no `AD-` or `BF-`, and none of close, fix or resolve. Example: `HXI voice: follow microphone changes, name a failed open, keep a call's open mic through the reply`.
- **Both issues stay open.** #1955 waits on the Captain's live device check; #1959 keeps slice 2.
  - No commit message and no part of the PR title or body may put a closing keyword (close, closes, closed, fix, fixes, fixed, resolve, resolves, resolved) next to an issue reference (`#N`, `owner/repo#N` or an issues URL), **even negated**. GitHub reads "does not close #1955" as "close #1955".
  - Commits use `Refs #1955` / `Refs #1959`. The body ends exactly `Refs #1955. Refs #1959.`
- **Pre-push scan (the orchestrator):** both commands must print nothing.
  - `git log --format=%B origin/main..HEAD | grep -n -i -E "(close|closes|closed|fix|fixes|fixed|resolve|resolves|resolved)[: ]+([a-z0-9_.-]+/[a-z0-9_.-]+)?(#|issues/)[0-9]+"`
  - The same `grep` over `gh pr view <n> --json title,body --jq '.title + "\n" + .body'` before the merge.
- **Body:**
  - UI only; rebuild `ui/dist`, no vessel restart.
  - Decided by the Architect: reopen rules and limits; the choice in Bridge, Environment; one status region; a 1.5 s conversation hangover; a quiet-only release timer with a 180 s bound; the release-time setting wired; 1:1-call echo.
  - The M3 Playwright results with the Chromium version.
  - Review rounds and `Size findings: <n>`.
  - The broad gate's label `bf-1022-1025s1`, kind and worker count.
  - F1 to be filed; the slice-2 list posted on #1959.
  - The live check below.
- **The live check (the Captain's actions, not decisions):**
  1. After the merge, rebuild `ui/dist` in `D:\ProbOS` (no restart). Record the browser: Chrome, Edge or the desktop app.
  2. Unplug the BRIO, then plug it back in. While it is out, the composer shows "No microphone found…". After the replug, voice works without a refresh, and Bridge, Environment shows "Open: …BRIO".
  3. Switch the Windows default input, then return to the HXI. Record whether the HearingStatus "Speech mic:" line changes. If it does not, Chrome did not notice: choose the device in the picker.
  4. Choose the BRIO in "Speech microphone", then unplug it: "Your chosen microphone (…BRIO) is not connected. Using the system default: …". Replug it: back on the BRIO.
  5. In a 1:1 call with Ezri in conversation mode:
     - a 1 s mid-sentence pause sends one message;
     - the console line `AD-985: meeting conversation state` stays `silence_pending` through her reply, and reads `inactive` about 30 s after her speech ends.
- **Before the merge:** `scripts/nightly_status.py --check-merge`.

## 14. Acceptance criteria

1. `git diff --name-only origin/main...HEAD` lists exactly 19 files:
   - `voiceActivity.ts`, `conversationController.ts`, `speechMicDevice.ts`, `ProfileChatTab.tsx`, `BridgeEnvironment.tsx`;
   - the 7 new test files, `ProfileChatTab.audioControl.test.tsx` and `ui/src/audio/__tests__/voiceActivity.guard.test.ts`;
   - this prompt, `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`.
2. `grep -c -F "replyActive:" ui/src/components/profile/ProfileChatTab.tsx` prints 1, and the line follows `if (callPlaysElsewhere) {`.
3. `grep -c -F "from './speechMicDevice'" ui/src/audio/voiceActivity.ts` prints 1. Outside `__tests__`, `grep -rn "publishSpeechMicStatus(" ui/src --include=*.ts --include=*.tsx` lists only `ui/src/audio/voiceActivity.ts` lines and the definition `export function publishSpeechMicStatus(` in `ui/src/audio/speechMicDevice.ts`.
4. Each §6 `old` prints 1 with `grep -c -F` (D-R10 line-anchored).
5. All M1-M3 commands exit 0; each baseline count rises by that milestone's cases.
6. Each §6 row is killed by its named case (§6 states the row count).
7. `gen_ad_ledger.py --check` exits 0; `grep -c -F "### BF-1022 -- " DECISIONS.md` and `grep -c -F "### BF-1025 slice 1 -- " DECISIONS.md` each print 1.
8. The broad gate is green with a receipt: `scripts/run_test_gate.py --label bf-1022-1025s1 --receipt logs/gates/bf-1022-1025s1.receipt.json`.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 15. Prior Art and Blind Spots

**External** (date used: 2026-12-15):
- **W3C mediacapture-main #1058, "Clarify what 'system default' means"** ([log](https://lists.w3.org/Archives/Public/public-webrtc-logs/2025Oct/0063.html)). When the OS default changes, Chrome's list does not update and no `devicechange` fires. **Absorbed:** the explicit choice is the dependable path; the focus and visibility re-check is best effort and is measured live (§13 step 3).
- **Mozilla bug reports** ([1438341](https://bugzilla.mozilla.org/show_bug.cgi?id=1438341)). A disconnected mic's track ends permanently and resuming needs the page to call `getUserMedia` again. **Absorbed:** reopen on `ended`.
- **discuss-webrtc** ([thread](https://groups.google.com/g/discuss-webrtc/c/f2NdyxWjbN4)). A specific `deviceId` pins the device. **Absorbed:** `deviceId: {exact}`, with a fallback on `OverconstrainedError` or `NotFoundError`.
- **LiveKit turn tuning** ([docs](https://docs.livekit.io/agents/logic/turns/tuning/)). `min_delay` defaults to 0.5 s and `max_delay` to 3 s. **Adapted:** a fixed per-mode 1.5 s inside that range. Dynamic or semantic endpointing (a turn-detector model) is considered and deferred.
- **NVIDIA's Pipecat voice-agent example** ([docs](https://docs.nvidia.com/nemo/labs-voice-agent/about/core-concepts/speech-pipeline/turn-taking-backchannels)). It sets `vad.stop_secs` to 1.2. This supports the issue's 1.2-1.5 s range.

**Internal:**
- BF-316 (`voiceActivity.ts:86-95`).
- AD-985 echo refresh (`conversationController.ts:474-481`).
- BF-655 watchdog (`ProfileChatTab.tsx:291`).
- BF-300 TTS gate (`:613-631`).
- AD-1378 S1-H speech line and guard (`HearingStatus.tsx:214-220`, `speechMicGuard.ts:97-107`).
- BF-1011's status precedent (`ProfileChatTab.tsx:3210-3232`).
- AD-1202 `Button` `pending` (`Button.tsx:46-58`).
- AD-736 `MicPermissionHint` covers wake-word only.
- `docs/research/`: no note on endpointing or device change.
- `reference-projects.md`: no relevant row is overdue (speech rows reviewed 2026-11-29 to 12-04); no row updates.

**Blind spots:**
1. Chrome and OS default changes (above).
2. Hidden-tab timer throttling: the release timer uses `Date.now()`, so throttling delays a release but never extends the open time it measures.
3. Permission prompts: a denial is never auto-retried, so a device change cannot raise a prompt by itself.
4. Labels are empty before permission: the Bridge says so.
5. A flapping USB or Bluetooth device: the limit keeps a working stream.
6. A Captain utterance during a pending reply is dropped (F1).
7. Barge-in in calls (slice 2).
8. In private mode the choice is not kept: the next open uses the default.

## 16. Verified Against Codebase (2026-12-15, `722727ae3`; `origin/main` `20678b2ef`)

```
git diff --name-only origin/main HEAD -- ui/src
  callSpeaker.bf1027.test.ts, fakeLockManager.ts, callSpeaker.ts, useCallSpeaker.ts, ProfileChatTab.tsx,
  ProfileChatTab.bf1027.test.tsx, test/setup.ts
git diff --name-only 0bef67ab6 HEAD   -> only ui/e2e/bf1027-*.spec.ts, playwright/vite bf1027 configs
grep -n "SILENCE_HANGOVER_MS" ui/src/audio/voiceActivity.ts
  95: const SILENCE_HANGOVER_MS = 700;   195: } else if (now - _silenceStartAt >= SILENCE_HANGOVER_MS) {
voiceActivity.ts:69-77 PcmTapHandler (onFrame, onSpeechStart?, onSpeechEnd?)
voiceActivity.ts:274 export function startVoiceActivity   :289 let _pending   :291 async function _startup
voiceActivity.ts:358-364 stream = await md.getUserMedia({ audio: { echoCancellation: true, ... } })
voiceActivity.ts:365-368 } catch { session.destroy(); return false; }
voiceActivity.ts:380-388 guard refusal   :444-459 _state = {...}   :465-470 export function stopVoiceActivity
App.tsx:117-124 / CompactApp.tsx:137-144 startVoiceActivity({ guard: speechMicGuard }) / stopVoiceActivity
hearingLink.ts:39 stopVoiceActivity();   speechMicGuard.ts:44 export function speechMicName
HearingStatus.tsx:214-220 speech line ("Speech mic: ..." / refusal role="alert")
conversationController.ts:101 canListen?: () => boolean;  :103 silenceTimeoutMs?: number;  :156 const _FRAME_MS = 30;
conversationController.ts:335-343 vadHandler { onFrame, onSpeechStart } ; _subscribePcm(vadHandler)
conversationController.ts:399-411 submitTranscript then _enterSilencePending(owner)
conversationController.ts:450-454 markAgentReplyComplete ; :460-472 _enterSilencePending (silenceTimeoutMs ?? 30000)
conversationController.ts:478-481 _refreshSilenceTimer
ProfileChatTab.tsx:131-139 hxi_chat_mic_mode_<agent>, loadMicMode   :291 PTT_TTS_WATCHDOG_MS = 45000
ProfileChatTab.tsx:373 const [sending, setSending]   :388 const ttsActiveRef   :497-498 speakingAgentIdRef, sendTextRef
ProfileChatTab.tsx:521-522 sttStatus (useSyncExternalStore), sttPct   :1193-1195 speakingAgentIdRef mirror
ProfileChatTab.tsx:1672 if ((!text && ...) || sending || progressSendRef.current) return;
ProfileChatTab.tsx:2126 const armAgentId = agentId;  :2141-2146 BF-1027 E7  :2161 canListen  :2166-2169 submitTranscript
ProfileChatTab.tsx:2203 const armOpts: ArmOptions = {   :2370 deps [agentId, micMode, ..., ttsKey, callPlaysElsewhere, threadId, speechOwner]
ProfileChatTab.tsx:3210-3232 BF-1011 bf1011-stt-error role="status"   :3233-3313 mic-mode menu (role="menu")
useMeetingVoice.ts:60,89,117,135,166 setSpeakingAgentId (the only producer)
config.py:499 conversation_silence_timeout_ms (ge=1000, le=300000)  :507 conversation_barge_in_enabled
section_registry.py:178 / :189   useSettingsStore.ts:26 config: Record<string, any>
BridgeEnvironment.tsx:10 react import  :13-19 imports  :52 noVoices  :166-186 Voice Field  :188 wake-word comment
Button.tsx:46-58 pending (aria-disabled, aria-busy, never disabled)   Field.tsx:41 Field({label, description, error})
tests: voicewave :49 :53 :61 :72-74 ; audioControl :1027-1051 :1063 ; src/__tests__/voiceActivity.test.ts:53-59 ;
  conversationController.group.test.ts:141-179 ; ProfileChatTab.bf301.test.tsx:306-391 ;
  BridgeEnvironmentFeed.ad1202.test.tsx:187 :254 :511-537 ; convertedAreas.guard.test.ts:20 :57
e2e/fixtures/ad1312s3-config-snapshot.json: "vad_engagement_enabled":false, "conversation_silence_timeout_ms":30000
```

### Absence Verified (2026-12-15)

```
CLAIM: nothing in ui/src listens for devicechange
RUN:   Grep "getUserMedia|devicechange|ondevicechange|enumerateDevices|onended|..." ui/src
FOUND: no devicechange/ondevicechange hit anywhere; 'ended' only voice.ts:1011 (TTS audio), useScreenStream.ts:219 (screen)
HOLDS: yes

CLAIM: the HXI never reads conversation_silence_timeout_ms or conversation_barge_in_enabled
RUN:   Grep "conversation_silence_timeout_ms|conversation_barge_in" {src/**/*.py, ui/src/**/*.ts(x)}
FOUND: config.py:499, :507; section_registry.py:178, :189
HOLDS: yes

CLAIM: no UI consumes onConversationState/getConversationState
RUN:   Grep "onConversationState|getConversationState|conversationState" ui/src (tests excluded)
FOUND: conversationController.ts:233, :237 only
HOLDS: yes

CLAIM: speakingAgentId is produced only by group replies
RUN:   Grep "setSpeakingAgentId|speakingAgentId" ui/src (tests excluded)
FOUND: setter only in useMeetingVoice.ts; ProfileChatTab reads it (:1184, :1194)
HOLDS: yes

CLAIM: no ?raw test scans voiceActivity.ts, conversationController.ts, speechMicGuard.ts or HearingStatus.tsx
RUN:   Grep "\?raw" ui/src
FOUND: ProfileChatTab.tsx (7 files), BridgeEnvironment.tsx (convertedAreas.guard), App.tsx (2), others unrelated
HOLDS: yes

CLAIM: factory mocks of voiceActivity / conversationController
RUN:   Grep "vi\.mock\(['\"][./]*(audio/)?voiceActivity['\"]" ; Grep "vi\.mock\([^)]*conversationController"
FOUND: 16 files ; 18 files ; none for speechMicGuard or BridgeEnvironment
HOLDS: yes (the reason for speechMicDevice.ts)

CLAIM: no e2e pin names the changed test ids, and no e2e run starts the loop
RUN:   Grep "bf1011-stt-error|speech-mic|profile-chat-mic|devicechange" ui/e2e ; Grep vad_engagement_enabled ui
FOUND: none ; the only e2e fixture has "vad_engagement_enabled":false
HOLDS: first half yes; second half no (A1: that search looked at the config fixture only; `ui/e2e/meeting-avatars.spec.ts:302-310` calls `startVoiceActivity`, see the A1 verification below)
```

### Builder verify-first steps (run on the actual base; report any difference before editing)

1. `git diff --name-only <base> -- ui/src/audio ui/src/components/bridge/BridgeEnvironment.tsx ui/src/components/profile/ProfileChatTab.tsx` since `722727ae3`: only BF-1027's merge is expected.
2. Each SEARCH anchor of section 3 occurs exactly once (`grep -c -F`). E5's `canListen` line sits inside the block that BF-1027's E7 guard gates (the `meetingActive` branch, past `if (callPlaysElsewhere) {`: base `:2161` against the guard at `:2141-2146`). E4's `const armAgentId` line does not: it sits before the guard (base `:2126`), at the top of the arm effect, before the mode check and the `meetingActive` branch. That is intended: the line E4 adds, `silenceTimeoutMs` (the Captain's release time), is read by both arms, the call arm (E5) and the 1:1 arm (E6), and the guard gates only the call arm.
3. Re-run the two mock counts and the `?raw` list; a new file in either changes the risk assessment and is reported.
4. `ui/src/test/setup.ts` (BF-1027's line) does not stub `navigator.mediaDevices`; if it does, the fakes in §4 replace it per test and restore it.

### A1 verification (2026-12-16, M2 tree, voiceActivity.ts blob a208537b)

- `voiceActivity.guard.test.ts:32,181,195` assert `getAudioTracks` not called. The search `getTracks\s*[:=]\s*vi\.fn|getAudioTracks\s*[:=]\s*vi\.fn|getTracks\)|getAudioTracks\)` over `ui/` finds only these three lines.
- `speechMicGuard.ts:98` calls `getAudioTracks`, `:100` reads `getSettings`, `:106` calls `setSpeech`. `useHearingStore.ts:87` sets `speech: null`.
- `voiceActivity.ts` on the Builder's tree:
  - `:391` and `:441` assign timers;
  - `:417-420` is the `_pending` check before the await;
  - `:423-427` clears the flags, then awaits the list read;
  - `:474-475` is the reset in `_reopenNow`;
  - `:482-484` releases the stream and begins the startup;
  - `:560-563` is the null-session return;
  - `:306-308` is `_beginStartup`;
  - `:507` is the `_startup` signature;
  - `:359` is the visibility line (one hit).
- **Absences (read on that tree):** `_pending !== null` had no hit in `voiceActivity.ts`, and neither did `getSettings`. On the committed tree (`def8b9366`, and the same on `6f24d1af8`) the first has one hit, the post-read check of `_considerReopen` (section 6, rows D-R18 and D-R22), and `getSettings` still has none.
- `silero-vad.ts:54-74` holds the null returns of `createVadSession`.
- `ui/e2e/meeting-avatars.spec.ts:302-310` imports `voiceActivity.ts` and calls `startVoiceActivity`.

### A2 and A3 verification (historical: 2026-12-16, tree `6f24d1af8`, voiceActivity.ts blob `4b64e004`)

Historical: tree `6f24d1af8`; A4 replaced the code those lines name (`follow.notices`, `_recordFingerprint`, `follow.fingerprint`, `noticesAtOpen`).

- Each `old` of rows D-R24 to D-R32 prints 1 with `grep -c -F` (read with `rg -c -F -e "<old>" ui/src/audio/voiceActivity.ts` and with `git grep -c -F -e "<old>" HEAD -- ui/src/audio/voiceActivity.ts`), and so does each of the 26 earlier rows of file `voiceActivity` (V-R1 to V-R3, D-R1 to D-R23).
- The two lines of amendment A2 that A3 removed print 0: `const notices = _follow?.notices ?? 0;` (it stood in `_beginStartup`) and `void _recordFingerprint(generation, notices);` (it stood in that function's `finally`).
- `rg -n "_recordFingerprint" ui/src/audio/voiceActivity.ts` prints two lines: the definition (`:411`) and the one call (`:624`, `_startup`'s inner `finally`). `_beginStartup` holds none. `_beginStartup(` has two callers, `startVoiceActivity` (`:304`) and `_reopenNow` (`:513`), and `_startup(` one, `_beginStartup`.
- `rg -n "\.fingerprint = " ui/src/audio/voiceActivity.ts` prints three lines: the `null` at the start of the read (`:414`), the answer's write (`:416`) and the look's write in `_considerReopen` (`:454`). `rg -n "audioInputFingerprint" ui/src --glob "!**/__tests__/**"` prints four: the import (`voiceActivity.ts:30`), the two reads (`:415` in `_recordFingerprint`, `:444` in `_considerReopen`) and the definition (`speechMicDevice.ts:132`).
- `follow.notices` is written in one place, `_scheduleReopen` (`:390`, before the `reopenDue` early return), and read in two: the capture in `_startup` (`noticesAtOpen`, `:601`) and the answer's check (`:416`). No `await` stands between `:601` and the first `getUserMedia` call (`:614`; the fallback call is `:618`).
- Absences (read on that tree): `rg -c -F "_pending !== null"` prints 1 (`_considerReopen`'s post-read check, rows D-R18 and D-R22) and `rg -c -F getSettings` prints nothing (exit 1), as in the A1 verification.
- `rg -c "^  it\(" ui/src/audio/__tests__/voiceActivity.deviceFollow.bf1022.test.ts` prints 37 (section 4 states the count). `holdableGuard` is defined once (`:314`) and used by D27 and D36 (`:1024`, `:1294`).

### A4 verification (historical: tree `df2211442`, voiceActivity.ts blob `b7d0b3e0`)

Historical: tree `df2211442`; A5 adds one line to `voiceActivity.ts` at line 774, so every line number after 773 moves by one (A5's two doc-comment edits keep their line counts). Read on the committed tree `df2211442` (the A4 code commit; `voiceActivity.ts` blob `b7d0b3e0`). The line numbers are those of `voiceActivity.ts` at that commit.

- Each `old` of file `voiceActivity` prints 1 with `grep -c -F`: the 41 rows V-R1 to V-R3 and D-R1 to D-R38, each `old` taken from the section 6 tables with its `\|` escapes undone and read with `git grep -c -F -e "<old>" -- ui/src/audio/voiceActivity.ts`, with `git grep -c -F -e "<old>" HEAD -- ui/src/audio/voiceActivity.ts` and with `rg -c -F -e "<old>" ui/src/audio/voiceActivity.ts`; the occurrences of each `old` in the file's text are 1 as well. D-R10's `old` line-anchored: `git grep -c -P "^  follow\.detach\(\);\r?$" -- ui/src/audio/voiceActivity.ts` prints 1 (section 6 gives the reason the plain `$` form fails on a CRLF working tree). D-R18 and D-R22 share one line (`:464`), and D-R29, D-R31 and D-R32 another (`:642`).
- The 18 lines of A3 that A4 removed (`git diff -U0 809a9caaf df2211442 -- ui/src/audio/voiceActivity.ts` lists them) print 0, each read with `git grep -c -F -e "<line>" -- ui/src/audio/voiceActivity.ts`. Among them: `follow.notices += 1; // A2 (I3): a startup running now did not answer it`, `async function _recordFingerprint(generation: number, notices: number): Promise<void> {`, `follow.fingerprint = null; // A3 (I3): the old stream's list no longer describes this one`, `if (fingerprint !== null) follow.fingerprint = fingerprint;`, `const noticesAtOpen = _follow?.notices ?? 0; // A3 (I3): a notification from here on may postdate the open` and `void _recordFingerprint(generation, noticesAtOpen); // A3 (I3): the list as of the open, opened or failed`.
- One writer. `rg -n "baseline = " ui/src/audio/voiceActivity.ts` prints three lines: `:309` (`_beginStartup`: `unknown` when a startup begins), `:422` (`_recordBaseline`: `reading`) and `:425` (`_recordBaseline`: the answer, `known` or `unknown`). `rg -n "baseline:" ui/src/audio/voiceActivity.ts` prints three: `:351` (the `Follow` field), `:374` (the initializer in `_ensureFollow`) and `:431` (`_listChanged`'s parameter). A look writes none: `_considerReopen` reads `follow.baseline` once (`:471`, the argument of `_listChanged`). `follow.deviceChanges` is initialized (`:373`), incremented in one place, the `devicechange` branch of `_scheduleReopen` (`:399`), and read in two: the capture in `_startup` (`changesAtOpen`, `:619`) and the answer's check (`:425`). No `await` stands between `:619` and the first `getUserMedia` call (`:632`; the fallback call is `:636`, and `_recordBaseline` is called in the `finally` after them, `:642`).
- Zero hits: `rg -n "notices|_recordFingerprint|noticesAtOpen|follow\.fingerprint" ui/src/audio/voiceActivity.ts` prints nothing (exit 1). The word `fingerprint` still names what `audioInputFingerprint()` returns: the local `const fingerprint` of `_recordBaseline` (`:423`) and of `_considerReopen` (`:462`), and `_listChanged`'s parameter (`:431`). `rg -n "audioInputFingerprint" ui/src --glob "!**/__tests__/**"` prints four lines: the import (`voiceActivity.ts:30`), the two reads (`:423`, `:462`) and the definition (`speechMicDevice.ts:132`).
- `_beginStartup(` has two callers, `startVoiceActivity` (`:304`) and `_reopenNow` (`:531`), besides its definition (`:307`); `_startup(` has one, `_beginStartup` (`:310`), besides its definition (`:554`).
- `rg -c "^  it\(" ui/src/audio/__tests__/voiceActivity.deviceFollow.bf1022.test.ts` prints 41 (section 4 states the count; `git show 809a9caaf:ui/src/audio/__tests__/voiceActivity.deviceFollow.bf1022.test.ts | rg -c "^  it\("` printed 37). `holdableGuard` is defined once (`:331`) and used by D27 and D36 (`:1052`, `:1325`); `focusAndLook` is defined once (`:245`) and used by D35 (`:1306`), D40 (`:1412`, `:1420`, `:1425`) and D41 (`:1441`, `:1445`); the fake's `listsPseudoDefault` is at `:112` and its `list()` at `:142`.
- The listing equals the code. A throwaway script (it wrote no file; both texts read with LF line endings) searched each fenced block of section 3.5 for itself, verbatim, in `ui/src/audio/voiceActivity.ts` and found, with 0 differences: item 1's header comment at `:20-22`, item 2's import at `:29-36`, item 4 (`startVoiceActivity` and `_beginStartup`) at `:298-315`, item 5's follow block, 231 lines after its blank first line, at `:322-552`, item 6 (the open in `_startup`) at `:607-648`, item 7 at `:666-667`, item 8's two blocks at `:726-735` and `:751-759`, and item 9's replacement (`stopVoiceActivity` and the start of `_releaseLoop`) at `:764-781`. Item 9's SEARCH block is the old text, which the replacement removed: the code does not hold it. The inline items are in the code as section 3.5 writes them: item 1's `getUserMedia` bullet (`:23`), item 3's two lines (`:143-144`), item 6's signature (`:554`) and item 8's `    untrack,` (`:749`).
- Absences (read on this tree): `rg -c -F "_pending !== null" ui/src/audio/voiceActivity.ts` prints 1 (`:464`, `_considerReopen`'s post-read check, rows D-R18 and D-R22), `rg -c -F getSettings ui/src/audio/voiceActivity.ts` prints nothing (exit 1), and `rg -c -F "reason === 'devicechange'" ui/src/audio/voiceActivity.ts` prints 1 (`:397`).

### A5 verification (written after the build)

Read on the committed tree `4bcf6802d4ad10d1d449004a06130713355f593b` (the A5 code commit; `voiceActivity.ts` blob `ab3b45f6b1b488054ec02a0fff29dc84a11e19e1`, sha256 `76e4458c272c36f889ecd6632843604ff0395feb508fead353dd191b1a8559c7`; the D test file blob `8148396bfc5c15d401d32cc2d427f1b725c8e364`, sha256 `8a79cf1a22c53921ce3abdec033587003ddb4e2322d38d342099f6401325e07c`). The line numbers are those of `voiceActivity.ts` at that commit, except in the last item, where they are those of the D test file. No output below differs from what the Architect expected.

- The change. `git diff --stat df2211442 4bcf6802d -- ui/src/audio/voiceActivity.ts` prints `1 file changed, 4 insertions(+), 3 deletions(-)`: the line A5 adds (`:774`) and the three doc-comment lines it rewrites (`:336` and `:338`, the comment of `type Baseline`, and `:415`, the comment of `_recordBaseline`). `git show --stat 4bcf6802d` lists two files, `voiceActivity.ts` and the D test file (64 insertions: cases D42 and D43), and nothing else.
- One writer. `rg -n "baseline = " ui/src/audio/voiceActivity.ts` prints four lines: `:309` (`_beginStartup`: `unknown` when a startup begins), `:422` (`_recordBaseline`: `reading`), `:425` (`_recordBaseline`: the answer, `known` or `unknown`) and `:774` (`_releaseLoop`, A5: a `reading` baseline becomes `unknown`). `rg -n "baseline:" ui/src/audio/voiceActivity.ts` prints three: `:351` (the `Follow` field), `:374` (the initializer in `_ensureFollow`) and `:431` (`_listChanged`'s parameter). `rg -n "\.baseline" ui/src/audio/voiceActivity.ts` prints those four writes and one read, `:471` (`_considerReopen`, the argument of `_listChanged`), so a look writes none. `:774` is the only line that holds `_follow.baseline.state` or `A5 (I3)`. `follow.deviceChanges` is incremented in one place (`:399`) and read in two (the answer's check at `:425` and the capture in `_startup` at `:619`).
- Every write of the generation takes the baseline out of `reading`. `rg -n "_generation \+= 1|\+\+_generation" ui/src/audio/voiceActivity.ts` prints two lines, `:308` (`_beginStartup`) and `:773` (`_releaseLoop`), and each is followed on the next line by a baseline write (`:309`, `:774`). `_releaseLoop` has three callers besides its definition (`:771`): `_allowAutoReopen` (`:500`), `_reopenNow` (`:529`) and `stopVoiceActivity` (`:767`). Only the first has no startup after it: `_reopenNow` calls `_beginStartup` at `:531`, which writes `unknown` at `:309`, and `stopVoiceActivity` calls `_endFollow()` first (`:766`), so `_follow` is `null` at `:774`. `_beginStartup(` has two callers, `startVoiceActivity` (`:304`) and `_reopenNow` (`:531`), besides its definition (`:307`), and `_startup(` has one, `_beginStartup` (`:310`), besides its definition (`:554`): A5 adds no way to begin a startup.
- Zero hits and one. `rg -n "Only a startup writes it" ui/src/audio/voiceActivity.ts` prints nothing (exit 1). `rg -c -F "a release turns ``reading`` into ``unknown`` (A5)" ui/src/audio/voiceActivity.ts` prints 1 (`:338`).
- Each `old` of file `voiceActivity` prints 1 with `grep -c -F`: the 43 rows V-R1 to V-R3 and D-R1 to D-R40, each `old` taken from the section 6 tables with its `\|` escapes undone and read with `git grep -c -F -e "<old>" -- ui/src/audio/voiceActivity.ts`, with `git grep -c -F -e "<old>" HEAD -- ui/src/audio/voiceActivity.ts` and with `rg -c -F -e "<old>" ui/src/audio/voiceActivity.ts`; the occurrences of each `old` in the file's text are 1 as well (a throwaway script that wrote no file ran the three commands for the 43 rows). D-R10's `old` line-anchored: `git grep -c -P "^  follow\.detach\(\);\r?$" -- ui/src/audio/voiceActivity.ts` prints 1 (section 6 gives the reason the plain `$` form fails on a CRLF working tree). D-R18 and D-R22 share one line (`:464`), D-R29, D-R31 and D-R32 another (`:642`), and D-R39 and D-R40 a third, the line A5 adds (`:774`); no other row's `old` is inside that line, and it is inside no other row's `old`. The 19 rows of the other four files print 1 as well, each read with `git grep -c -F -e "<old>" -- <its file>` (the occurrences in the text are 1 too): C-R1 to C-R8, P-R1 to P-R5, K-R1, K-R2 and U-R1 to U-R4, 62 rows in all.
- The four other mutated files are those of the A4 campaign of record. `git diff --quiet df2211442 4bcf6802d -- <file>` exits 0 for `conversationController.ts`, `speechMicDevice.ts`, `ProfileChatTab.tsx` and `BridgeEnvironment.tsx`, and the sha256 of each work-tree file equals the one recorded in Review round 3 (`5d45cd9e`, `7ec125ed`, `2968593b` and `846cb0c7`).
- The listing equals the code. A throwaway script (it wrote no file; both texts read with LF line endings) searched each fenced block of section 3.5 for itself, verbatim, in `ui/src/audio/voiceActivity.ts` and found, with 0 differences: E-A5-1's line at `:774`, item 1's header comment at `:20-22`, item 2's import at `:29-36`, item 4 (`startVoiceActivity` and `_beginStartup`) at `:298-315`, item 5's follow block, 231 lines after its blank first line, at `:322-552` (it holds E-A5-2's lines at `:336-338` and E-A5-3's line at `:415`), item 6 (the open in `_startup`) at `:607-648`, item 7 at `:666-667`, item 8's two blocks at `:726-735` and `:751-759`, and item 9's replacement (`stopVoiceActivity` and the start of `_releaseLoop`, with A5's line) at `:764-782`, 19 lines. Item 9's SEARCH block is the old text, which the replacement removed: the code does not hold it. The inline items are in the code as section 3.5 writes them: item 1's `getUserMedia` bullet (`:23`), item 3's two lines (`:143-144`), item 6's signature (`:554`) and item 8's `    untrack,` (`:749`).
- Absences and one hit (read on this tree): `rg -c -F "_pending !== null" ui/src/audio/voiceActivity.ts` prints 1 (`:464`, `_considerReopen`'s post-read check, rows D-R18 and D-R22), `rg -c -F getSettings ui/src/audio/voiceActivity.ts` prints nothing (exit 1), and `rg -c -F "reason === 'devicechange'" ui/src/audio/voiceActivity.ts` prints 1 (`:397`).
- `rg -c "^  it\(" ui/src/audio/__tests__/voiceActivity.deviceFollow.bf1022.test.ts` prints 43 (section 4 states the count; `git show df2211442:ui/src/audio/__tests__/voiceActivity.deviceFollow.bf1022.test.ts | rg -c "^  it\("` printed 41). The same command over the seven new files prints 5, 10, 1, 4, 43, 4 and 6 for the H, T, X, K, D, S and B files; the K file's fifth case, K1, is an `it.each` and counts once, so the seven files hold 74 cases, as section 4 states. `holdableGuard` is defined once (`:331`) and used by D27 and D36 (`:1052`, `:1325`); `focusAndLook` is defined once (`:245`) and used by D35 (`:1306`), D40 (`:1412`, `:1420`, `:1425`), D41 (`:1441`, `:1445`), D42 (`:1476`) and D43 (`:1503`); `holdNextListRead` is defined once (`:156`) and D42 calls it at `:1460`, and `listChange` (`:269`) at `:1455` and `:1461`; the fake's `listsPseudoDefault` is at `:112` and its `list()` at `:142`, which D42 calls at `:1459`.

## Build notes

**Candidate.** Branch `fix/bf-1022-1025s1-mic-device-and-call-release-20261216`. The batch was stacked on BF-1027's reviewed and gated head `3b26f9dee`. The first merge of main put it on `origin/main` `847b510fb` (the merge of #2175, BF-1027, which also carries #2174 and #2176 of the other lane), the second, below, on `d6785f9d7` (the merge of #2178) and the third, below, on `81febddfa` (the merge of #2179). Commits above `3b26f9dee`: the contract `e9b08b881`; M1 `13d71fafd` (#1959: the hangover, the reply hold and the call arm); amendment A1 `b857a041b`; M2 `535625ec1` (#1955: `speechMicDevice.ts` and the device follow, with A1's code); M3 `d4bb9160d` (#1955: the Bridge picker and the composer status region); the M1 test-comment commit `c4df75b08`; the merge of `origin/main` `063e683cc`; the documents commit above it; the repair of review round 1 above that, in two commits (code and tests `def8b9366`, then the documents); the second merge of `origin/main`, `5d5718df7` (main at `d6785f9d7`); the repair of review round 2's code and tests, amendments A2 and A3 together in one commit, `6f24d1af841d5c647a37f6e2b5e3760663196fa4`; the documents commit after it (`809a9caaf`); the third merge of `origin/main`, `9142c88f3` (main at `81febddfa`); the contract amendment A4, `03d855b35` (the Architect's drafting call, before the build); the repair of review round 3's code and tests, amendment A4, `df2211442`; the documents commit after it, `e20d46a9a` (the A4 build's documents); the contract amendment A5, `8457fce45` (the Architect's drafting call, before the build); the code and tests of amendment A5, `4bcf6802d4ad10d1d449004a06130713355f593b`; and the documents commit after it, which carries this file. The campaigns of record below are on the code of `c4df75b08` (tree `709c0c357d1dffbc7bb3d8fa10a76ae429ff0653`); the first merge changed none of the five mutated files, and the second and the third changed no file under `ui/src`. The repair of review round 1 changed `voiceActivity.ts`, one of the five, so all 45 rows were run again on the round-1 repaired tree (`def8b9366`; see Review round 1). Review round 2 changed `voiceActivity.ts` again: the campaign on the A3 tree is in Review round 2. Review round 3's redesign changed `voiceActivity.ts` once more: the campaign on the A4 tree is in Review round 3. The A5 repair changed `voiceActivity.ts` once more: the campaign on the A5 tree is in the A5 paragraph of the Build notes.

**Who built what.** M1: Builder `bf1022-1025-m1` (tests first: 18 of its 21 cases red on the unchanged code, 3 guards green). M2: Builder `bf1022-1025-m2` built `speechMicDevice.ts` and the follow exactly as sections 3.4 and 3.5 wrote them and returned four findings and a set of count mismatches (departure 1). The Architect (read-only consult, 2026-12-16) ruled and wrote amendment A1; fresh Builders applied it, because each Builder phase starts as a new delegation: code and tests (`bf1022-1025-m2-a1c`), the contract's text (`bf1022-1025-m2-a1p`) and one stale header comment the amendment had made false (`bf1022-1025-m2-closeout`). M3: Builder `bf1022-1025-m3`. A comment-only Builder (`bf1022-1025-m1-comments`) rewrote M1's 21 test comments, which named section 6 rows, to carry the case id and premise only (the Architect's lesson 3 of A1). No Builder committed; the orchestrator committed each milestone by path.

**Departures (each decided; none silent).**
1. **Amendment A1 (M2's hard stop).** The M2 Builder's M2 command could not pass as the contract was written: `2 failed | 367 passed (369)`. Its findings and the Architect's rulings: (a) two old pins in `voiceActivity.guard.test.ts` asserted `getAudioTracks` not called as a stand-in for "no guard ran", and the follow now reads the audio track on every open on purpose: the pins were amended to assert the intent (`getSettings` not called, the `speech` slot null), not worked around with `getTracks()`; (b) criterion 3's `grep -c speechMicDevice` prints 2 (the header bullet and the import): the criterion now counts the import; (c) two reopens could fire from one burst when a second `devicechange` landed during a look's list read, and (d) the status stayed `open` after the stream was released: four rules I1 to I4 (section 2) and the code that meets them, cases D19 to D23, rows D-R16 to D-R21; (e) count mismatches: counts are now stated once (section 4 cases, section 6 rows, section 5 mocks, section 14 criterion 1).
2. **Process readings.** The Architect's text said to resume the M2 Builder and that the orchestrator applies the contract's text: the orchestrator's profile starts every Builder phase, an amendment included, as a fresh delegation, so two fresh Builders applied A1 on disjoint files in parallel. The Architect's regression run for `ui/e2e/meeting-avatars.spec.ts` ("default config, port 5173") was replaced: port 5173 is held by another project's dev server, the default Playwright config reuses a server already on that port (and proxies `/api` to the live vessel), and the spec hard-codes 5173 (`:16`, `:317`) and already gives 6 passed and 2 failed on `origin/main` (the `bounds telemetry and recovers asset errors` cases, an unrelated title assertion). It runs in the Playwright lab on a port variant and is compared with the base.
3. **A1 left stale sentences.** The header bullet of `voiceActivity.ts` said a `null` detector is always a silent no-op; it now says a first start is silent and a reopen publishes `failed` `unknown`, and section 3.5 item 1 carries the same text. Section 5's "no spec starts the loop" and section 16's "no e2e run starts the loop" were corrected the same way: `meeting-avatars.spec.ts` starts it. Section 12 item 3 asked for an ASCII DECISIONS text and held one `§`: it now reads "section 10.2".
4. **M3's `ad1202` regression run cannot boot in the work tree.** `ui/node_modules` is a junction into another work tree, so Vite requests `/@fs/D:/ProbOS-worktrees/speech-hxi-3b/ui/node_modules/vite/dist/client/env.mjs`, which the ad1202 specs' isolation does not allow (the bf1027 spec's does): 19 of 40 tests failed in `openApp`'s connected poll, none for a reason in the change. It ran in the lab and all 40 passed (below).
5. **Order of the last steps.** BF-1027 merged while this batch was in build, so `origin/main` was merged into the branch (clean; no tracker conflict, the batch had changed no tracker) before the documents, and the documents of that commit sit on that base (a second merge of `origin/main` came after review round 1: see Candidate).
6. **Review round 1.** NOT READY: two P2 findings repaired in code, a test leak repaired in its test file, the documents corrected. The repair is two commits (code and tests, then the documents), and it changed the counts of sections 4 and 6 (see Review round 1 below).
7. **Review round 2.** NOT READY: a P2 and a P3. The P2, a startup's re-baseline of the input list that swallowed a device notification, was repaired through two Architect amendments, A2 and then A3 after a temporary probe of A2 found three orderings it missed (rule I3 refined, no fifth rule); the P3, a false comment, by A2's corrected wording. The repair is two commits (code and tests, then the documents), and it changed the counts of sections 4 and 6 again (see Review round 2 below).
8. **Redesign (review round 3).** NOT READY with three P2 regressions of A3. At the round-three brake the Architect ruled the design suspect and redesigned rule I3 (amendment A4, the contract's first redesign): only the startup writes the baseline (A5 later adds a release that turns `reading` into `unknown`), a look never does, an `unknown` baseline counts as a change, and only `devicechange` is counted. A dead stream released at the limit, found at the brake, is repaired in the same amendment. It changed sections 2, 3.5, 4, 6 and 16 and their counts (see Review round 3 below).
9. **Pre-review amendment (probe finding).** Before any review of the A4 code, the orchestrator's fresh probe seeds found one real class of defect in it (seeds 278247 and 348782). The Architect ruled the design holds and amended it (A5): a release turns a `reading` baseline into `unknown`, one line in `_releaseLoop`, and two doc comments that said only a startup writes the baseline. Cases D42 and D43, rows D-R39 and D-R40, hazard H7; it changed sections 2, 3.5, 4, 6, 11 and 16 and their counts, and it uses no review round (see Amendment A5 below).

**Campaigns of record** (section 6; the harness and the table tool are the orchestrator's, not in the repository): export of `c4df75b08`, base tree `709c0c357d1dffbc7bb3d8fa10a76ae429ff0653`; sha256 of the five mutated files: `voiceActivity.ts` `d1ac640bc07f1c48cb315416bcfa812f3f3a3914508fa98f39b088ff349c108e`; `conversationController.ts` `5d45cd9ee7407457aea430802cad514f8849f52631a80302f1d51619f22d355b`; `speechMicDevice.ts` `7ec125edab3018856f0adc33f7a6ee686acedaf3a3d5efc2ab99148b29bb1809`; `ProfileChatTab.tsx` `2968593b8431f89efb4f28ff4fe32ced4eaf18540736bf5a17c303272bb4b355`; `BridgeEnvironment.tsx` `846cb0c7c82b9db70972a84f695ba88e5e149fb7850f7b4ea28a692380858048`. **43 of 43 rows killed by their named case, 0 restore failures**; baselines: part B1022 48 passed (14.2 s), part B1025 57 passed (6.2 s); each row's named case is among the failing titles of its full log (checked by script). An earlier campaign on M2's export (39 rows: the four U rows did not exist yet) also killed every row.

| Row | File | Named case | Result of its command | Other cases that also failed |
|---|---|---|---|---|
| V-R1 | voiceActivity.ts | H1 | 5 failed, 52 passed | 4 |
| V-R2 | voiceActivity.ts | H1 | 5 failed, 52 passed | 4 |
| V-R3 | voiceActivity.ts | H4 | 1 failed, 56 passed | 0 |
| C-R1 | conversationController.ts | T3 | 3 failed, 54 passed | 2 |
| C-R2 | conversationController.ts | T1 | 5 failed, 52 passed | 4 |
| C-R3 | conversationController.ts | T5 | 1 failed, 56 passed | 0 |
| C-R4 | conversationController.ts | T1 | 8 failed, 49 passed | 7 |
| C-R5 | conversationController.ts | T6 | 1 failed, 56 passed | 0 |
| C-R6 | conversationController.ts | T7 | 2 failed, 55 passed | 1 |
| C-R7 | conversationController.ts | T2 | 8 failed, 49 passed | 7 |
| C-R8 | conversationController.ts | T5 | 1 failed, 56 passed | 0 |
| P-R1 | ProfileChatTab.tsx | R-UI1 | 1 failed, 56 passed | 0 |
| P-R2 | ProfileChatTab.tsx | R-UI1 | 1 failed, 56 passed | 0 |
| P-R3 | ProfileChatTab.tsx | R-UI2 | 1 failed, 56 passed | 0 |
| P-R4 | ProfileChatTab.tsx | R-UI3 | 1 failed, 56 passed | 0 |
| P-R5 | ProfileChatTab.tsx | R-UI4 | 1 failed, 56 passed | 0 |
| D-R1 | voiceActivity.ts | D1 | 14 failed, 34 passed | 13 |
| D-R2 | voiceActivity.ts | D5 | 2 failed, 46 passed | 1 |
| D-R3 | voiceActivity.ts | D6 | 2 failed, 46 passed | 1 |
| D-R4 | voiceActivity.ts | D8 | 3 failed, 45 passed | 2 |
| D-R5 | voiceActivity.ts | D9 | 1 failed, 47 passed | 0 |
| D-R6 | voiceActivity.ts | D12 | 2 failed, 46 passed | 1 |
| D-R7 | voiceActivity.ts | D13 | 1 failed, 47 passed | 0 |
| D-R8 | voiceActivity.ts | D3 | 5 failed, 43 passed | 4 |
| D-R9 | voiceActivity.ts | D7 | 6 failed, 42 passed | 5 |
| D-R10 | voiceActivity.ts | D10 | 1 failed, 47 passed | 0 |
| D-R11 | voiceActivity.ts | D4 | 8 failed, 40 passed | 7 |
| D-R12 | voiceActivity.ts | D8b | 1 failed, 47 passed | 0 |
| D-R13 | voiceActivity.ts | D4 | 6 failed, 42 passed | 5 |
| D-R14 | voiceActivity.ts | D18 | 1 failed, 47 passed | 0 |
| D-R15 | voiceActivity.ts | D15 | 1 failed, 47 passed | 0 |
| D-R16 | voiceActivity.ts | D16 | 1 failed, 47 passed | 0 |
| D-R17 | voiceActivity.ts | D19 | 2 failed, 46 passed | 1 |
| D-R18 | voiceActivity.ts | D20 | 1 failed, 47 passed | 0 |
| D-R19 | voiceActivity.ts | D21 | 1 failed, 47 passed | 0 |
| D-R20 | voiceActivity.ts | D22 | 1 failed, 47 passed | 0 |
| D-R21 | voiceActivity.ts | D23 | 1 failed, 47 passed | 0 |
| K-R1 | speechMicDevice.ts | K1 | 6 failed, 42 passed | 3 |
| K-R2 | speechMicDevice.ts | K3 | 2 failed, 46 passed | 1 |
| U-R1 | ProfileChatTab.tsx | S1 | 4 failed, 44 passed | 3 |
| U-R2 | BridgeEnvironment.tsx | B2 | 2 failed, 46 passed | 1 |
| U-R3 | BridgeEnvironment.tsx | B3 | 2 failed, 46 passed | 1 |
| U-R4 | BridgeEnvironment.tsx | B4 | 2 failed, 46 passed | 1 |

**Browser results.** Chromium 148.0.7778.96. The `bf1027` spec in the work tree: 4 passed (C1 to C4). The Playwright lab (a real `node_modules`, a proxy-less config, synced from an export and compared by file count and SHA1): `ad1202-bridge-shell` and `ad1202-bridge-stations` on `c4df75b08`: **40 of 40 passed** (four viewports; including "Environment: switches, range and select are named and operable" and "no field in the open Bridge is unnamed or placeholder-only", which count the Environment station's new select and button). `meeting-avatars` (a lab variant that differs only in its two port literals) on the base `3b26f9dee`: 6 passed and 2 failed; on `c4df75b08`: the same 6 passed and the same 2 failed (`bounds telemetry and recovers asset errors` at 1440px and 430px, `bf301-progress` expected `Loading STT model: 25%`, received `Loading STT model Xenova/whisper-tiny.en…`); the lab's own premise check read `speechMicDevice.ts` absent for the base and present for the candidate. The same two failures were already seen on `origin/main` `20678b2ef` (F232). On the merged candidate `215e53e58` and on the repaired tree `def8b9366` the same lab runs gave `ad1202` **40 of 40 passed** and `meeting-avatars` the same 6 passed and the same 2 failed (the same two titles and texts). On the A3 tree (an export of `6f24d1af8`, review round 2's repair) the same lab runs gave `ad1202` **40 of 40 passed** and `meeting-avatars` the same 6 passed and the same 2 failed (the same two titles and texts). On the A4 tree (an export of `df2211442`, review round 3's repair) the same lab runs gave `ad1202` **40 of 40 passed** and `meeting-avatars` the same 6 passed and the same 2 failed (the same two titles and texts), and the `bf1027` spec, run in that export with its own config (port 5229), gave 4 passed (C1 to C4).

**Counts.** On the code commit `c4df75b08` (before the merge of main): `tsc -b` exit 0; M1's command 103 files and 1230 tests (101 and 1202 at M1: the D and S files joined its filters, 24 + 4 tests); M2's command 28 files and 374 tests (369 before A1: 367 passed and 2 failed by the two pins); M3's command 105 files and 1332 tests (baseline 103 and 1322). After the merge of main (`063e683cc`), on the merged `ui/` (the other lane's gate loaded the host: M1's and M3's first attempts hit the 300 s wall limit and ran again with the 900 s allowance): `tsc -b` exit 0; M1's command 103 files and 1230 tests; M2's 28 files and 374; M3's 105 files and 1332; and `src/audio` with `voiceModulation.test.ts` (it holds BF-1083's `voice.perEmotion` tests, and three batch files import `voice.ts`) 52 files and 728 tests. Every count equals the one before the merge. After review round 1's repair (`def8b9366`; the documents commit changes no `ui` file): `tsc -b` exit 0; M1's command 103 files and 1233 tests (1230 and the three new cases); M2's 28 files and 377 (374 and three); M3's 105 files and 1332 (the D file is not in its filters, and the F3 premise is no case); and `src/audio` with `voiceModulation.test.ts` 52 files and 731 tests (728 and three). After review round 2's repair (`6f24d1af8`; the code Builder's run on the work tree before the commit, the same blobs; the documents commit changes no `ui` file): `tsc -b` exit 0; the D file 37 passed; M1's command 103 files and 1243 tests (1233 and the ten new cases D27 to D36); M2's 28 files and 387 (377 and ten); M3's 105 files and 1332 (unchanged, the D file is not in its filters). The orchestrator's own consolidated run on the same `ui/` gave the same numbers (`tsc -b` exit 0; M1 103 files and 1243 tests, M2 28 and 387, M3 105 and 1332) and `src/audio` with `voiceModulation.test.ts` 52 files and 741 tests (731 and the ten new cases). After review round 3's repair (`df2211442`; the code Builder's run on the work tree before the commit, the same blobs; the documents commit changes no `ui` file): `tsc -b` exit 0; the D file 41 passed; M1's command 103 files and 1247 tests (1243 and the four new cases D38 to D41); M2's 28 files and 391 (387 and four); M3's 105 files and 1332 (unchanged, the D file is not in its filters). The orchestrator's own consolidated run on the same `ui/` gave the same numbers (`tsc -b` exit 0; M1 103 files and 1247 tests, M2 28 and 391, M3 105 and 1332) and `src/audio` with `voiceModulation.test.ts` 52 files and 745 tests (741 and the four new cases D38 to D41). After amendment A5's repair (`4bcf6802d`; the code Builder's run on the work tree before the commit, the same blobs; the documents commit changes no `ui` file): `tsc -b` exit 0; the D file 43 passed; M1's command 103 files and 1249 tests (1247 and the two new cases D42 and D43); M2's 28 files and 393 (391 and two); M3's 105 files and 1332 (unchanged, the D file is not in its filters); the orchestrator's own consolidated run on the same `ui/` gave the same numbers (`tsc -b` exit 0; M1 103 files and 1249 tests, M2 28 and 393, M3 105 and 1332) and `src/audio` with `voiceModulation.test.ts` 52 files and 747 tests (745 and the two new cases D42 and D43).

**Findings the Builders recorded and the review kept open** (not repaired here): (a) seven React `act` warnings in two existing files (`BridgeEnvironment.test.tsx` 5, `BridgeEnvironmentFeed.ad1202.test.tsx` 2): the contract's mount effect resolves its list read after a synchronous render; the suite already prints hundreds of such warnings; (b) the Bridge field's first state is an empty list with names allowed, so a saved, connected device reads "(not connected)" until the first read resolves; (c) an automatic reopen publishes `opening` twice (once in `_reopenNow`, once in `_startup`), which is harmless; (d) at the limit with a working stream `_reopenNow` clears the two follow flags before `_allowAutoReopen` refuses, which changes no behaviour; (e) the first Playwright run in the work tree rewrote Vite's dependency cache inside the shared `node_modules` junction target (gitignored, regenerated); (f) recorded by the code Builder of review round 1 (the review did not find it), unrepaired, with injected-only reach (it needs a change elsewhere): the early return that review round 1 added to `_scheduleReopen` (F2) relies on `startVoiceActivity` returning at once while a stream is open (`if (_state && _state.active) return Promise.resolve(true);`); if a startup could begin while `_state.active` without going through `_reopenNow`, a due reopen could be left with no timer armed. A throwaway probe of 8000 seeded operation sequences (focus, devicechange, track end, Captain reopen, start, stop, held list reads, held opens, speech, failures, time advances) against the real code found no ordering that left `reopenDue` true with no timer and no reopen coming: a monitor inside the code, checked at every look exit and poll firing, 0 violations; a black-box oracle that a list change after quiet is answered, 6683 applicable sequences, 0 failures. With that early return of `startVoiceActivity` removed, the same probe found the state (seed 1485: speech in flight, a list change defers the reopen, a read is held, the track ends and replaces the poll, the `ended` look starts and its read is held, `startVoiceActivity()` begins a startup, the read resolves, and the look's internal `_scheduleReopen('focus')` is dropped by the early return). The probe was temporary and is not in the tree; the orchestrator files the dependency as a follow-up. Amendments A2, A3, A4 and A5 add no other way to begin a startup (`_beginStartup` is still called only by `startVoiceActivity` and `_reopenNow`), so the dependency is unchanged. A dead stream released at the limit was never retried (`lastFailure` stayed `null`); the Architect found it at the round-three brake, not a Builder, and A4 repairs it (Review round 3).

**The Builders' readings where the contract was silent.** M2: D8 means the first open plus three automatic reopens, so four `getUserMedia` calls, the fourth change refused and a change after the window tried; D7 is one `it` over the five cases with each assertion's message naming its error; D6, D9, D13, D16 and D18 carry the extra assertions section 4 now lists; the K file's `afterEach` runs the three resets although it starts no loop. A1: the holds are fake extensions (`holdNextListRead` wraps `mockImplementationOnce`, `holdNextOpen` is a gate awaited after the track and stream exist, `holdNextSession` holds `createVadSession`); D19 asserts the joined log (`gum1,start,end,gum2`) before the count; D23 uses an ended track for the null-session reopen and calls `stopVoiceActivity()` between the first start and the working one; K4's `no reason given` row was already in the K file. M3: `Button` was imported into `BridgeEnvironment.tsx` (it was not), the `speechMicDevice` block goes after the `audio/voice` import and `useSyncExternalStore` is appended to the React import; `ProfileChatTab.bf1022.test.tsx` uses real timers (the bf301 render helper uses `findBy*`), `BridgeEnvironment.mic.bf1022.test.tsx` uses fake timers; the fake `mediaDevices` is installed with `Object.defineProperty(window.navigator, ...)`; B2 and B4 install a spy through `setSpeechMicReopenHandler`; the file's `afterEach` clears it with `setSpeechMicReopenHandler(null)` and its `beforeEach` asserts that `requestSpeechMicReopen()` is `false` (no reopen handler is left from an earlier case); M3's first reading was that `stopVoiceActivity()` clears the handler, and that was wrong: `_endFollow` returns at once when no follow was started, so the spy stayed installed into the next case, and review round 1 (F3) corrected it; the 10 named cases carry extra assertions (S1 the mic menu hides the region, S2 the model error returns when the mic recovers, S3 loops over open, opening, refused and off, B1 a `devicechange` adds a device and the listener is removed on unmount, B3 the device returns, B5 holds the open so the pending button is visible, B6 names appear once allowed and a saved label shows without the suffix while names are hidden).

**Review round 1.** The reviewer (`Diff Reviewer`, `gpt-6.1-sol`) read the whole 17,883-byte brief and the frozen candidate `215e53e58e6dca190d35279c6bdcdb1fae16ceec` in 34 minutes and returned NOT READY, `Size findings: 0`. Properties 1, 2, 4, 7, 8, 9, 11, 12 (names, premises, scan), 13, 15 and 16 held. Properties 3, 5, 6, 10, 12 (isolation) and 14 did not: 5 and 10 for F1, 6 for F2, 12 (isolation) for F3, and 3 and 14 for F4 (14 also for F3's false cleanup reading). The four findings, each a regression of the batch:
- **F1 (P2).** A startup that completed during a look's read of the input list did not retire the look: the check after the read tested only `_pending !== null`, so a Captain reopen that started and finished during the read left the look's captured `ended` to release the healthy replacement stream (a third `getUserMedia`) or to retry a completed `denied` automatically. Repaired in code with a startup-generation check: `_considerReopen` captures `_generation` before the read and, after it, looks again after any startup, pending or finished. Cases D24 and D25, row D-R22.
- **F2 (P2).** Further `devicechange`, `focus` and `visibilitychange` notifications replaced the deferral poll with a fresh debounce, so the 8 s limit on waiting for the end of an utterance could be postponed for as long as they kept arriving. Repaired in code: a reopen that is already due keeps its poll, and an `ended` track still replaces it (rule I1, refined in section 2; no fifth rule). Case D26, row D-R23.
- **F3 (P3).** B2 and B4 left their reopen handler installed, because `stopVoiceActivity()` does not clear it when no follow ran. Repaired in the test file's cleanup, with a premise in its `beforeEach` that was red in B3 to B6 on the unrepaired cleanup.
- **F4 (P3).** Five document statements contradicted the tree: the `conversationController` mock count in section 5 (18; 19 found), the same count repeated in section 10, `_pending !== null` "has no hit in the tree today" in section 6, E4's `const armAgentId` "inside" the E7 guard's block in section 16 (it is before the guard), and the follow's header comment without the 8 s forced closure (the code comment, and its copy in section 3.5). Repaired: the code comment with the code; the rest in the documents, where every statement of the rule now says the 8 s limit (changed in sections 3.5, 11 and 12 and in `DECISIONS.md`; section 2 and the `PROGRESS.md` entry already did).

The code Builder `bf1022-1025-r1c` repaired F1, F2, F3 and the code comment of F4 (the orchestrator committed it as `def8b9366`; D24 and D25 were red on the unrepaired code with a third `getUserMedia` call, D26 with the second open at 9300 ms against the 8250 ms limit), and the documents Builder `bf1022-1025-r1d` the rest; neither Builder committed. Sections 4 and 6 hold the counts that stand after the repair: it added cases D24 to D26 and rows D-R22 and D-R23, and D-R18's anchor moved with the code. All 45 rows were run again on the repaired tree, in three runs of the same harness on one export of `def8b9366` (tree `e21190e03de201f9754ffcb69c11cc9d0f0523ad`): **45 of 45 killed by the case their row names, 0 restore failures.** The runs: the 26 rows of `voiceActivity.ts` (V-R1 to V-R3, D-R1 to D-R23), the four rows U-R1 to U-R4 (the Bridge test file changed), and the other 15 rows (C-R1 to C-R8, P-R1 to P-R5, K-R1, K-R2). Baselines: part B1022 51 passed (48 at `c4df75b08`, plus D24 to D26), part B1025 57 passed. D-R22 is killed by D24 (D25 also fails), D-R23 by D26 (no other case fails), and the re-based D-R18 by D20 (D24 and D25 also fail). sha256 of the five mutated files on that export: `voiceActivity.ts` `b1ea7e0bcb827ba24602b0d8ee4bf6a4db2dfa41ede6df0235e8d8180dc13887`; `conversationController.ts` `5d45cd9ee7407457aea430802cad514f8849f52631a80302f1d51619f22d355b`; `speechMicDevice.ts` `7ec125edab3018856f0adc33f7a6ee686acedaf3a3d5efc2ab99148b29bb1809`; `ProfileChatTab.tsx` `2968593b8431f89efb4f28ff4fe32ced4eaf18540736bf5a17c303272bb4b355`; `BridgeEnvironment.tsx` `846cb0c7c82b9db70972a84f695ba88e5e149fb7850f7b4ea28a692380858048` (the last four equal the ones of `c4df75b08`). The campaign on `c4df75b08` above stays as the earlier record.

**Review round 2.** The reviewer (`Diff Reviewer`, `gpt-6.1-sol`) read the whole 17,115-byte brief and the frozen candidate `fe9f236bf8b878b9f9cf12bb16f79a3592ad9858` in 21 minutes and returned NOT READY, `Size findings: 0`. It confirmed the repair of review round 1 (F1 to F4) and accepted item (f) above as a recorded dependency. Properties D, E, G and H held; A held for its scope (one inaccurate sentence of the orchestrator's brief about raw readers does not concern the repository); B, C (its item 5) and F did not. The two findings:
- **P2.** A startup's unconditional re-baseline of the input list swallowed a notification that its stream did not answer. A change that arrived while the startup ran (the detector's load, the open, the guard, the worklet) was read into the baseline after the startup, so the look that followed saw no change and the loop stayed on the device it had opened; in the reviewer's ordering, the default, with the saved device back and plugged in (D27). Ordinary reach, in code that round 1 had not changed.
- **P3.** The comment that the repair of round 1 added in `_considerReopen` said the startup "opened the current device, so this look's reasons are answered". It was false for a pending startup and for a completed denial.

The Architect (a read-only consult, 2026-12-16) ruled amendment A2 for both: a notification counter (`follow.notices`, raised by every notification and look-again request), a post-startup baseline written only if its startup is still the current one and the count did not move, the corrected comment, and a track that is already ended when its listener is attached counting as its `ended` event (hazard H4: the new track ends during the guard or the worklet, before its listener exists, with no `devicechange`, so the stream is dead and nothing looks again). A2 refined rule I3 and added no fifth rule. A code Builder (`bf1022-1025-a2c`) carried it in and ran a temporary seeded probe of the real code: 35,000 sequences of focus, device change, visibility, track end, Captain reopen, start, stop, held list reads, held opens, held guard checks, held detector loads, speech, failures, silent default changes, plugs, unplugs and clock advances. Its oracles: after quiet the loop must end on the device a fresh start would open, and a final list change after quiet must be answered. The probe found three classes of ordering that A2 misses. In each, the baseline was older than the list the new stream had answered and the list then flipped back to the baseline's value, so the look read no change and the loop stayed on the wrong device. **K1:** an announced change before or during the startup whose baseline write A2 drops (a regression of A2 against the code before it, which wrote the post-startup read). **K2:** a silent OS default change that no look recorded, answered by a Captain's startup and then flipped back with an event (older than A2). **K3:** the baseline read answered as of its release with the flipped-back list, which keeping the older baseline and absorbing the answer both get wrong (older than A2). These are the probe's classes, not the K cases of section 4.

The Architect then ruled A3: the baseline is the input list as of the open, read when the startup's `getUserMedia` attempt settles (opened or failed), unknown from the moment that read starts, and written only if the startup is still the current one and no notification or look-again request arrived from just before the first `getUserMedia` call to the answer. A stale startup touches nothing, A2's post-startup read is removed, and there is no fifth rule. Hazards, as the Architect's answers state them: H4 is repaired (above). H5 is narrowed to an OS default change with no event between the first `getUserMedia` call and the read's answer: the baseline then already holds the changed list, so a look sees no change, and only the Captain's reopen or the next change of the input list recovers it. H6 is accepted: a notification during a first start (an output-device change, or the `devicechange` Safari fires after `getUserMedia`) can cost one redundant reopen while the stream follows the default, bounded at one. What stays, as the Architect's answers state it: the notification flags and the counter (look-again requests count too), the corrected comment, the `readyState` check, the flag fallback and the look's own write in `_considerReopen`, the debounce, the 8 s deferral and rules I1 and I2. `getUserMedia` is still called where it was, with no read of the input list before the open; A2's answer rejected that read because Chrome hides device names until a `getUserMedia` call has succeeded (a first start's read before the open would differ from every later read), because the exact-id call and its fallback have no single moment of opening, and because it would add an await before the call.

The code Builders `bf1022-1025-a2c` (A2) and `bf1022-1025-a3c` (A3) and the documents Builder `bf1022-1025-a3d` did the work; none committed. The orchestrator committed A2 and A3 together as one code commit, `6f24d1af841d5c647a37f6e2b5e3760663196fa4` (against `5d5718df7`: `voiceActivity.ts` +18/-7 and the D test file +320/-0, nothing else), and the documents after it. Sections 4 and 6 hold the new cases (D27 to D36) and rows (D-R24 to D-R32) and the counts that stand after the repair. D31, D32, D33 and D36 were red on A2's tree and are green on A3's (the code Builder's runs); D28, D29, D34 and D35 pass on both (D28 and D29 show their kills under the row mutants, D34 and D35 guard A3's own choices).

The probe is not in the repository: it was temporary and is saved outside it. On the code of that commit it ran 40,000 seeds with 0 failures (its generator shifts every seed relative to A2's run, so the three seeds that failed there, 1502, 3897 and 26882, do not reproduce here), and the orchestrator ran the same probe on 70,000 fresh seeds (100,001 to 170,000) on an export of the commit with 0 failures (oracle A 38,896 of 38,896 applicable, B 58,732 of 58,732, C 97,628 of 97,628, 0 extra reopens). Oracle A (after quiet the loop is on the device a fresh start would open): 22,242 of 22,242 applicable sequences passed. Oracle B (a final list change after quiet is answered): 33,450 of 33,450. Oracle C, new in this round (after convergence, 12 focus or visibility events with no list change give zero `getUserMedia` calls): 55,692 of 55,692, with 0 extra reopens. Over the 40,000 seeds it exercised 974 with a silent change before the first call, 1,121 looks while the baseline read was held, and 10,269 rejected list reads (4,681 of them baseline reads). Mutants of A3, 20,000 seeds each: the answer-time write without both checks failed 61 sequences, no counter check 57, no `readyState` check after the listener is attached (A2's S7) 68, D-R25's mutant 57, D-R29's mutant (the count taken at the read) 51; D-R28's mutant (no `null` at the read's start) failed 0 in seeds 1 to 20,000 and 3 in 20,001 to 40,000 (seeds 23021, 31200 and 37687), so the probe finds it rarely and cases D31 and D32 kill it deterministically. A mutant that treats every look as a list change failed oracle C in 10,074 sequences (106,075 extra reopens) while A and B stayed green: C is what sees over-reopening. A2's tree under the same probe gave 0 failures in seeds 1 to 20,000 and 3 in 20,001 to 40,000 (the same three seeds as D-R28's mutant); A3 passes them. A3 skips fewer sequences at the reopen limit than A2 (331 against 358, and 342 against 380), so no extra reopens hide there.

Recorded and not repaired, as the Architect asked: `stopVoiceActivity()` leaves the speech-tap flag `_speechActiveForTap` set, so after a restart a reopen can wait up to 8 s (a probe artifact, seed 3723 of A2's run; the orchestrator files the BF after the merge); and item (f), unchanged. All 54 rows were run again on the A3 tree: **54 of 54 killed by the case their row names, 0 restore failures**, in two runs of the same harness, one per part, each on its own export of `6f24d1af8` (the commit's tree `178a6e0150598eb5c0d8dc978bfd062cba624e6d`; 1,042 files under `ui/`; each mutated file restored by hash after every row). Baselines: part B1022 61 passed (51 at `def8b9366`, plus D27 to D36), part B1025 57 passed. D-R24 and D-R25 are killed by D29 (D31 and D34 also fail), D-R26 and D-R30 by D28 (no other case fails), D-R27 by D30 (none other), D-R28 by D31 (D32 also fails), D-R29 by D34 (none other), D-R31 by D2 (six other cases also fail) and D-R32 by D35 (none other). sha256 of the five mutated files on those exports: `voiceActivity.ts` `ba97baf9f550b0f9235a10ce603bb16728d4a22cf59d40547dbda39bcfdf289f`; `conversationController.ts` `5d45cd9ee7407457aea430802cad514f8849f52631a80302f1d51619f22d355b`; `speechMicDevice.ts` `7ec125edab3018856f0adc33f7a6ee686acedaf3a3d5efc2ab99148b29bb1809`; `ProfileChatTab.tsx` `2968593b8431f89efb4f28ff4fe32ced4eaf18540736bf5a17c303272bb4b355`; `BridgeEnvironment.tsx` `846cb0c7c82b9db70972a84f695ba88e5e149fb7850f7b4ea28a692380858048` (the last four equal the ones of `c4df75b08`).

**Review round 3.** The reviewer (`Diff Reviewer`, `gpt-6.1-sol`) read the whole 22,862-byte brief and the frozen candidate `809a9caaf29bef3271e2e2beab1050eda55c138b` in 37 minutes and returned NOT READY, `Size findings: 0`, with three P2 findings, each a regression of A3 with ordinary reach:
- **R3-F1 (P2).** An announced change was absorbed by a look while the baseline was unknown: a focus look whose own read was held while the startup's baseline read was in flight went by the flags it had cleared before its read, wrote the list, and the `devicechange` that arrived during it was lost (D38).
- **R3-F2 (P2).** An unknown baseline let a later focus certify the wrong device: after a focus during a first start, or a rejected startup read, the baseline stayed unknown, and the next look certified a silent OS default change by writing the list (D39, D41).
- **R3-F3 (P2).** A reopen whose speech detector did not load kept the departed stream's baseline, so a list restored with a `devicechange` read as no change and the failed open was not retried (D23 extended).

At the round-three brake the Architect ruled the design suspect: every finding of rounds 2 and 3 (round 2's P2, the probe's K1 to K3, R3-F1 to R3-F3) was a certification without proof, something certified a list the stream never answered; A2 and A3 each changed when the baseline is written, neither who may write it or what "unknown" means. Rule I3 was redesigned (A4, the contract's first redesign): only the startup writes the baseline (A5 later adds a release that turns `reading` into `unknown`), a look never does, an unknown baseline counts as a change, and only `devicechange` is counted. **The choice replaced, which must not reappear:** the baseline written by the startup's read and by every look, an unknown baseline that counts as no change unless the `devicechange` flag is set, and every notification and look-again request counted toward dropping it (rows D-R36, D-R34 and D-R38 are that choice as mutants). Also fixed: a dead stream released at the limit was never retried (P3, ordinary reach, not a regression of round 3, found at the brake): `lastFailure` was set only by a failed open, a guard refusal and a success, so `_shouldReopen` refused the released stream for ever, although section 2 says a list change retries and the status says the retrying is paused; A4 sets it to `unknown` when it is `null` (D18 extended, row D-R37). Carried unchanged: all of B1025, M1, M3, `speechMicDevice.ts`, the controller, the Bridge, the Profile tab, rules I1, I2 and I4, A1, S6, S7, and from A3 the read's place in `_startup`'s inner `finally`, the count taken before the first `getUserMedia` call and the stale-startup guard. No fifth rule; `DECISIONS.md` is unchanged (its BF-1022 entry states no baseline mechanics). Accepted under A4, recorded and not repaired: H5 and H6 as section 2 states them (A3's answer said a focus look also recovers H5; that was false, as the reviewer noted); a rejected startup read costs one reopen at the next look (injected-only); a hung list read leaves the baseline `reading`, so the follow goes by `devicechange` only until the next startup or a release (A5) (injected-only); a change that the limit declined is retried at the first look after the window (intended, pinned by D18). Earlier items stay: item (f), `_speechActiveForTap` after `stopVoiceActivity()` (filed after the merge), F1-BF `sendText`, the act warnings, the first-paint label, the double `opening` publish, slice 2.

Evidence the brake requires before the rebuilt candidate's review: (1) red first: D38, D39, D41, D23 extended and D18 extended fail on `809a9caaf` and pass on the rebuilt code (D40 and D35 extended pass on both), all 77 cases (the A4 count; 79 under A5) pass, and the A4 campaign of record (section 6) runs; (2) probe v3 on the rebuilt code, zero failures in at least 110,000 sequences: new operations (the detector fails on the next load and then heals; the next list read rejects, the recorder's or a look's; silent OS default changes at any moment, including with no timer pending, a held read or a pending startup); oracle A exempts only H5, no longer skips failed-read or limit sequences (for a limit sequence it advances 31 s, then focuses) and ends every sequence with one focus; a new oracle P, at every look that declines while the stream is open, follows the default and has not ended, requires the stream's device to equal the default in the list that look's read returned, exempting only a null read, H5 or a `devicechange` flag set at decision time, and prints its number of checks; oracle C gives zero opens over 60 s of focus and visibility events after convergence and classifies every reopen by its reason (ended, known list differs, unknown baseline, flag while reading, Captain), each reopen from an unknown baseline with a recorded cause (a `devicechange` in the open window, a failed read, or a startup that made no open attempt); eight ordering counters each reach at least 200 and are printed (a look's read straddles a `devicechange` while the baseline is `reading`; a silent change after the read answered, with no timer pending, then a focus; a rejected startup read, then a silent change; a detector-failed reopen, then a list restored with a `devicechange`; a focus during a pending open; a limit decline with a known, different baseline, then a look after the window; a look during a held startup read; a dead stream at the limit, then a look after the window), and the skip-by-reason line stays; (3) the probe mutants PM1 to PM9 (rows D-R36, D-R34, D-R38, D-R33, D-R35, D-R30, D-R29, D-R32 and D-R37) each fail at least one sequence; (4) probe v3 fails on `809a9caaf`, with its seeds reported. A later finding in this mechanism that slips past oracle P is treated first as a probe defect: the probe is extended and rerun before the code is amended. The rebuilt candidate's first review covers the whole candidate; its brief lists R3-F1 to R3-F3 and the dead-stream item and states the replaced choice. The Builders and the orchestrator add the results here (cases, counts, campaign, probe).

The code Builder `bf1022-1025-a4c`, the probe Builder `bf1022-1025-a4p` and the documents Builder `bf1022-1025-a4d` did the work; none committed. The orchestrator committed the contract amendment, the Architect's drafting call before the build, as `03d855b35` (the `**Amended:**` line, section 2, the section 3.5 listing, sections 4 and 6, section 16's marking of A2 and A3 as historical and its A4 placeholder, and in these notes departure 8, the last sentence of the findings paragraph and the Review round 3 paragraph above) and the code as `df2211442` (against its parent `03d855b35`: `voiceActivity.ts` +36/-18 and the D test file +139/-9, nothing else), and the documents after it. The follow block of section 3.5 is 231 lines and so is the code's (`voiceActivity.ts:322-552`), with 0 differences; section 16 (A4 verification) holds that comparison for every block of the listing, and the other reads of the built tree. Sections 4 and 6 hold the cases (D38 to D41 are new, D18, D23 and D35 are extended, D29 is renamed) and the rows (D-R24 to D-R38; D-R27 is A2's, unchanged) and the counts that stand after the repair.

Red first, as the Architect required: against `809a9caaf` 5 of the 41 cases fail and 36 pass (the code Builder's runs, which the orchestrator repeated on an export of `df2211442` with `voiceActivity.ts` put back to the A3 blob `4b64e004757650406adbd0485f8f4484782f8a46`: 5 failed and 36 passed, the same five cases), with these assertion messages:

| Case | Failing assertion on `809a9caaf` |
|---|---|
| D18 (extended) | `after the window a look retries the stream it gave up, because id-4 was never answered: expected 5 times, got 4` |
| D23 (extended) | `the list change after the failed reopen is followed: expected 2, got 1` |
| D38 | `the change announced during the look is followed: expected 3, got 2` |
| D39 | `the default that changed after the focus is followed: expected 2, got 1` |
| D41 | `the unknown baseline is reconciled by one reopen: expected 2, got 1` |

D40, D35 (extended) and D29 (renamed) pass on both trees, as does every other case, and all 41 cases pass on the A4 code (the same runs). D40 guards A4's own choices (a focus while the baseline is `reading` reopens nothing and leaves it known), D35's inserted step pins the failed open's list under fail-closed, and D29 shows its kill under rows D-R24 and D-R25.

Counts on the A4 tree (the code Builder's run on the work tree before the commit, the same blobs): `tsc -b` exit 0; the D file 41 cases (37 on the A3 tree); M1's command 103 files and 1247 tests (1243 on the A3 tree); M2's 28 files and 391 (387); M3's 105 files and 1332 (unchanged: the D file is not in its filters); the orchestrator's consolidated run is in Counts above. Measured kills of the A4 rows (the code Builder's runs of the D file against each mutated `old` on the A4 tree, before the campaign of record): D-R24 and D-R25 fail D29 (D31, D34 and D38 also fail); D-R26 and D-R30 fail D28 only; D-R27 fails D30 only; D-R28 fails D40 (D38 also); D-R29 fails D34 only; D-R31 fails D2 and fifteen others (D16, D20, D21, D24, D26, D28, D29, D31, D32, D33, D35, D38, D39, D40 and D41); D-R32 fails D35 only; D-R33 fails D23 only; D-R34 fails D41 only; D-R35 fails D40 (D38 also); D-R36 and D-R37 fail D18 only; D-R38 fails D40 (D20 and D38 also). In every row the case that section 6 names is among the failing ones.

What the code Builder adapted in the tests, which the Architect could not run: `FakeMediaDevices` gained a `listsPseudoDefault` flag and a `list()` method (the held read's release answered from `this.devices` without D36's pseudo `default` entry, which made D40 fail at its step 4 for a fake reason; `enumerateDevices` and the held read's release now both answer through `list()`); a helper `focusAndLook()` (a focus, the debounce, and a premise that the list was read) serves D35's inserted step, D40 and D41; the header comments of D18, D23 and D35 were extended; D36 is untouched (its inline override duplicates `list()`'s logic); and the D23 extension replaces the old Captain's-reopen tail. The scenarios are as the Architect wrote them: the documents Builder read D18, D23, D29, D35 and D38 to D41 in the D file against section 4, and each matches. The documents Builder repaired five statements that the built tree showed to be wrong or out of date: section 6's counting command for row D-R10 (a plain `$` anchor finds no line on a CRLF working tree, because `$` meets the carriage return; the note now gives `git grep -c -P "^  follow\.detach\(\);\r?$" -- ui/src/audio/voiceActivity.ts`, which prints 1 there and on an LF tree), section 6's remark that `baseline` did not occur in the file before A4 (A3's doc comment of `_recordFingerprint` held the word; no line of code did), the source named for A4's kills in section 6's `Expected survivors`, the `**Amended:**` line's "the listing is what the code becomes" (now "the listing equals the code") and the sentence of item (f) above that A2 and A3 add no other way to begin a startup (it now names A4 too).

Probe v3 on the built code (temporary, not in the tree; its operations, oracles A, B, C and P and its eight ordering counters are the stop rule above): **on the A3 code `809a9caaf` it fails 2,611 of 20,000 seeds (13.1%)**, in every class of review round 3's findings (a held look absorbing an announced change, a focus certifying the wrong device after an unknown baseline, a detector-failed reopen keeping the departed stream's list, a dead stream released at the limit and never retried), and its five deterministic reproductions R3F1, R3F2, R3F2r, R3F3 and R3F3x are red there (R3F3b, the brief's own wording of F3, is green on A3: that reopen reads the list and writes it, so the replug differs from it). **On the A4 code the probe Builder's seeds 1 to 120,000 (six runs of 20,000) gave 0 failures** (oracle A 13.7k to 13.9k applicable sequences, B 16.6k to 16.7k, C 30.3k to 30.6k with no extra `getUserMedia` call, oracle P 236k to 240k checks and 4.6k to 4.9k failed-stream checks, no unexplained reopen, every unknown-baseline reopen with a recorded cause, the eight counters above 200 per run) after one change to oracle P: the first run (seeds 1 to 20,000) had one failure (seed 5422: a focus look declined while an earlier look, which held the notification flag, was still waiting for its held read; that look reopened when its read was released), and the probe Builder made P skip a decline while any list read is held. The nine mutants PM1 to PM9 (rows D-R36, D-R34, D-R38, D-R33, D-R35, D-R30, D-R29, D-R32 and D-R37) each fail at least one sequence: 249, 1,194, 3,166, 396, 970 and 116 of 20,000, 23 of the first 17,000 (PM7; the run was cut off before its summary), 2,238 of 10,000 (PM8) and 298 of 20,000. **The orchestrator's own fresh seeds (200,001 to 380,000, nine runs of 20,000) found two failures of one real class in the A4 code, seeds 278247 and 348782, both `P-failed` and `A-failed` of kind `P3-limit-release`:** the limit's release of a dead stream (`_allowAutoReopen` calling `_releaseLoop`, which moves `_generation` and starts no new startup) makes stale a startup whose baseline read is still in flight, `_recordBaseline` then drops that read's answer, the baseline stays `reading` for good, the limit has consumed the notification flags, and a focus after the window does not retry the stream the limit gave up. The Architect's read-only consult (2026-12-17) ruled it a defect (design holds; amendment A5: a fourth write of the baseline, in `_releaseLoop`, that turns a `reading` baseline into `unknown`; cases D42 and D43; rows D-R39 and D-R40; hazard H7) and ruled the exemption of oracle P too wide (it would hide exactly this orphan): the probe's v4 narrows it to a look that runs while an earlier look, which captured the notification flag or the track's end, is still waiting for its read. The A4 code is therefore not the candidate: amendment A5 and its build follow, and the whole-candidate review of review round 3's redesign starts on that build.

All 60 rows were run again on the A4 tree: **60 of 60 killed by the case their row names, 0 restore failures**, in two runs of the same harness, one per part, each on its own export of `df2211442` (the commit's tree `c28168a45b2fc9fbad63537f9cc50305b10b8605`; 1,042 files under `ui/`; each mutated file restored by hash after every row). Baselines: part B1022 65 passed (61 at `6f24d1af8`, plus D38 to D41), part B1025 57 passed. D-R24 and D-R25 are killed by D29 (D31, D34 and D38 also fail), D-R26 and D-R30 by D28 (no other case fails), D-R27 by D30 (none other), D-R28 by D40 (D38 also fails), D-R29 by D34 (none other), D-R31 by D2 (fifteen other cases also fail: D16, D20, D21, D24, D26, D28, D29, D31, D32, D33, D35, D38, D39, D40 and D41), D-R32 by D35 (none other), D-R33 by D23 (none other), D-R34 by D41 (none other), D-R35 by D40 (D38 also fails), D-R36 and D-R37 by D18 (none other) and D-R38 by D40 (D20 and D38 also fail): each set equals the code Builder's measured kills above. sha256 of the five mutated files on those exports: `voiceActivity.ts` `e6e28a155012031ea620bd021d49455301839669cdc8e09ffc1396417121c45c`; `conversationController.ts` `5d45cd9ee7407457aea430802cad514f8849f52631a80302f1d51619f22d355b`; `speechMicDevice.ts` `7ec125edab3018856f0adc33f7a6ee686acedaf3a3d5efc2ab99148b29bb1809`; `ProfileChatTab.tsx` `2968593b8431f89efb4f28ff4fe32ced4eaf18540736bf5a17c303272bb4b355`; `BridgeEnvironment.tsx` `846cb0c7c82b9db70972a84f695ba88e5e149fb7850f7b4ea28a692380858048` (the last four equal the ones of `c4df75b08`).

**Amendment A5 (the pre-review probe finding, 2026-12-17).** No review has run on the A4 code; this amendment comes from the orchestrator's own probe runs before that review.
- **The finding.** Probe v3 on the A4 code, the orchestrator's fresh seeds 200,001 to 380,000, failed two seeds of one class, 278247 and 348782, each `P-failed` and `A-failed` of kind `P3-limit-release`. The trace shape: automatic reopens reach the limit; the third reopen's open fails (or opens and its track ends) and the read of the input list that its startup started is still unanswered when a later look has read the list and decided to reopen; that reopen is declined at the limit, and `_allowAutoReopen` releases the dead stream through `_releaseLoop`, which moves `_generation` and starts no new startup; the read's answer then reaches `_recordBaseline`, which drops it as stale, so the baseline stays `reading` for good; the limit's look has consumed the notification flags, so a focus after the window goes by the flag alone and does not retry the stream the limit gave up. What is lost is the focus retry for a silent default change, which is BF-1022's core scenario.
- **Why the A4 code is not the candidate.** It is a real defect with ordinary, timing-dependent reach (not injection-only), and oracle P caught it (at the look that declined, together with oracle A), so the brake's "probe first" clause does not apply. D42 makes it a deterministic red.
- **The ruling: design holds.** The defect is one missing step in rule I3's state machine. `_generation` is written in two places: `_beginStartup` (`:308`), which `:309` follows by setting the baseline `unknown`, and `_releaseLoop` (`:773`), which nothing followed; only `_allowAutoReopen` reaches `:773` without a new startup after it (`:500`). I3's fail-closed rule already says that an answer which can never arrive counts as `unknown`, so it prescribed the fix: a fourth write site of the baseline, in `_releaseLoop`, that can only turn `reading` into `unknown` (section 3.5, E-A5-1). It needs no new state and no new actor, the look still never writes, and it cannot create or keep a known baseline, so a stream is still certified only by a known baseline equal to the current list. The price: if the list did not in fact change, at most one extra retry after the window, under the limit, the same fail-closed cost as any `unknown`. Rejected: the unconditional form (it turns a known baseline into `unknown`, so a focus after the window would retry a dead stream whose list never changed, against section 2's "a list change retries it" and D35's failed-open rule; row D-R40 is that form as a mutant); an owner token on the read (the same behaviour, but it changes the `Baseline` type, `_recordBaseline` and `_listChanged`, and rows D-R26 and D-R30, and leaves a stale `reading` that every reader would have to interpret); recording the case and not fixing it (it loses, at the end state, the retry that section 2 and the extended D18 promise, and the fix is one line on the fail-closed side). Two doc comments that said only a startup writes the baseline, or that it is `reading` until the read answers, are made true with it (E-A5-2, E-A5-3).
- **The reach, corrected.** The first reading of the trace had the startup's read held for more than about 500 ms. It need not be: the startup's `.finally` (`:310-311`) clears `_pending` while the read that `:642` started (`void`) is still running, so a look whose timer was set before the third attempt failed can fire right after it. The real condition is that the startup's read is still unanswered when a later look has read the list and decided: a slow or out-of-order `enumerateDevices`. The opened-then-ended variant (the track ends while the read runs, and its `ended` look comes 500 ms later) does need a slower read. Rare, timing-dependent, not injection-only, cost bounded.
- **Every way `reading` can outlive the startup that would answer it** (the Architect's enumeration on `df2211442`; `reading` is left only at `:425`, the current startup's answer, and `:309`, a new startup): the limit's release while the current startup's read is in flight, when (a) the third attempt failed (the seeds), (b) the third attempt opened and its track ended before the read answered, or (c) a startup begun by `startVoiceActivity()` during a deferral was cancelled by the limit (reachable only through the recorded `_speechActiveForTap` hazard): all three are fixed by A5. A hung list read whose startup stays current: the recorded injection-only hazard, which now also ends at a release. Not orphans: `_reopenNow` (`:529`, then `_beginStartup` writes `:309`); a stop (`_endFollow` first, and a new follow starts `unknown`); a stale startup's `_recordBaseline` (checked synchronously at `:421` before `:422`); a rejected read (`audioInputFingerprint` returns null, so `:425` writes `unknown`); a stop and restart during the read (`:424`'s `_follow !== follow`); the publish at `:530` (its subscribers are `useSyncExternalStore` readers, which do not stop the loop).
- **Oracle P's exemption, narrowed.** The exemption the probe Builder added after seed 5422 (skip a decline while any list read is held) is rejected: it would hide exactly the orphan A5 fixes (a held read whose startup is stale), and oracle A misses that whenever a later startup in the same sequence rescues the baseline. The rule: P skips a decline only when, at that decision, an earlier look that captured `sawDeviceChange` or `trackEnded` at its start is still waiting for its read; that earlier look's own decision is still checked by P, with no skip under this rule. That is hazard H7 (section 2), transient, with no code change.
- **Stop rule and pass mark.** (1) D42 is red on `df2211442` at its 5-opens assertion (got 4), D43 passes there, and all 43 D cases and all 79 cases (section 4) pass on the A5 code. (2) The A5 campaign of record reruns the 43 rows of file `voiceActivity` (section 6: D-R39 killed by D42, D-R40 by D43), 0 restore failures; the other files' rows stand on A4's campaign of record when their sha256 match. (3) The lab runs and the consolidated focused check as for A4. (4) Probe v4 is v3 plus: its shadow sets the baseline `unknown` at the limit's release when it holds `reading`; oracle C accepts the cause `released-while-reading`; oracle P's exemption narrowed as above, with its skip count reported; counter 9, the limit's release found `reading` and a look came after the window, which needs a shaped operation (a pass-through read then a held one, a burst whose third attempt fails, then a `devicechange`); and seeds 278247, 348782 and 5422 pass as fixed cases. Pass mark: 0 failures in at least 110,000 fresh seeds, starting at 380,001 (the first seed after the orchestrator's v3 runs on A4; the Architect's answer said 300,001, the first seed after the runs it then knew of, and those runs reached 380,000 since); counters 1 to 9 each at least seeds/100; premise failures 0 and `readCallers.other` 0; PM1 to PM9 rerun on v4, each failing at least once in 20,000 seeds; PM10 (row D-R39's mutant, which is the A4 code) failing at least 20 sequences in 20,000, otherwise the probe is not fit; PM11 (row D-R40's mutant) failing at least once (expected through oracle C's "unexplained" reopen). A v4 failure whose trace shows `reopenDue` set with no follow timer goes back to the Architect, with no exemption in advance.
- **Recorded, not fixed (a BF after the merge, with the hazard it rides on).** A `reopenDue` wedge of the same shape: only `_reopenNow` clears `reopenDue` (`:518`); an `ended` look that replaced the deferral poll (allowed by rule I1) can reschedule through `_considerReopen`'s `_pending` branch (`:454`) or its post-read branch (`:468`), and with `reopenDue` true `_scheduleReopen` returns early (`:404`) with no timer, so every later `devicechange` and focus is ignored until an `ended` event or the Captain's reopen. The chain needs a startup that `_reopenNow` did not start while `reopenDue` is true, which is `startVoiceActivity()` with no active stream during a deferral; a deferral with no active stream needs `_speechActiveForTap` set, which every reopen and limit release clears, so the only route is the recorded hazard "`stopVoiceActivity()` leaves `_speechActiveForTap` set". It goes into that hazard's BF: its fix (a stop flushes the flag) removes the reach, and hardening `:404` with `&& follow.timer !== null` is an option for that BF. Item (f) above is the same dependency seen from `startVoiceActivity`'s early return.
- **Review.** A5 uses no review round, because none has run on the A4 code: review round 4 stays the single whole-candidate review of the redesign (A4 with A5), and its brief names A5's line, D42, D43 and H7 (section 11, property 11) besides R3-F1 to R3-F3, the dead-stream item and the replaced choice. The Captain is not needed: no control is weakened (the change adds at most one bounded automatic retry while the speech mic is wanted), no recorded decision is reversed, it is not a redesign, and no number is allocated. `DECISIONS.md` is unchanged: its BF-1022 entry states no baseline mechanics. Line numbers in this paragraph are those of `df2211442`; A5's line is `:774` on the built tree. The Builders and the orchestrator add the results here (cases, counts, campaign, probe).

The code Builder `bf1022-1025-a5c`, the probe Builder `bf1022-1025-a5p` and the documents Builder `bf1022-1025-a5d` did the work; none committed. The orchestrator committed the contract amendment, the Architect's drafting call before the build, as `8457fce45f5bfff491c1212890594c3f72d9c0b1` (the `**Amended:**` line, section 2, the Amendment A5 block and items 5 and 9 of section 3.5, sections 4, 6 and 11, section 16's marking of A4 as historical and its A5 placeholder, and in these notes departures 8 and 9, the references to A5 in the Review round 3 paragraph and the A5 paragraph above) and the code as `4bcf6802d4ad10d1d449004a06130713355f593b` (against its parent `8457fce45`: `voiceActivity.ts` +4/-3 and the D test file +64/-0, nothing else), and the documents after it. The three edits of the Amendment A5 block (E-A5-1, E-A5-2 and E-A5-3) are the code's change exactly: one added line and three rewritten doc-comment lines. The follow block of section 3.5 is 231 lines and so is the code's (`voiceActivity.ts:322-552`), with 0 differences; section 16 (A5 verification) holds that comparison for every block of the listing, and the other reads of the built tree. Sections 4 and 6 hold the cases (D42 and D43 are new) and the rows (D-R39 and D-R40) and the counts that stand after the repair.

Red first, as the Architect required: against the A4 code `df2211442`, with the A5 D file, 1 of the 43 cases fails and 42 pass (the code Builder's run, which the orchestrator repeated: 1 failed and 42 passed of 43), with this assertion message:

| Case | Failing assertion on `df2211442` |
|---|---|
| D42 | `after the window the look retries the stream the limit gave up: the read its startup could no longer answer left the baseline unknown: expected "vi.fn()" to be called 5 times, but got 4 times` |

D43 passes on both trees, as does every other case, and all 43 cases pass on the A5 tree (the code Builder's run). D43 guards the narrowing to `reading`: it is green on the A4 code by design, and its mutant, row D-R40, is red (below).

Counts on the A5 tree (the code Builder's run on the work tree before the commit, the same blobs): `tsc -b` exit 0; the D file 43 cases (41 on the A4 tree); M1's command 103 files and 1249 tests (1247 on the A4 tree); M2's 28 files and 393 (391); M3's 105 files and 1332 (unchanged: the D file is not in its filters); the orchestrator's consolidated run is in Counts above. Measured kills of the A5 rows (the code Builder's runs of the D file against each mutated `old` on the A5 tree, before the campaign of record): D-R39 fails D42 only; D-R40 fails D43 only (`a focus retries nothing: expected 4 times, but got 5 times`). Rows D-R24 to D-R38, run again as a sanity check, still fail the case section 6 names: D-R24 and D-R25 fail D29 (D31, D34 and D38 also); D-R26 and D-R30 fail D28 only; D-R27 fails D30 only; D-R28 fails D40 (D38 also); D-R29 fails D34 only; D-R31 fails D2 and seventeen others (D16, D20, D21, D24, D26, D28, D29, D31, D32, D33, D35, D38, D39, D40, D41, D42 and D43); D-R32 fails D35 (D42 also); D-R33 fails D23 only; D-R34 fails D41 (D42 also); D-R35 fails D40 (D38 also); D-R36 fails D18 (D42 also); D-R37 fails D18 (D43 also); D-R38 fails D40 (D20 and D38 also). Against A4's measured kills (Review round 3) the sets are the same except that D42 and D43 join some of them: D-R31 gains both, D-R32, D-R34 and D-R36 gain D42, and D-R37 gains D43 (the code Builder's reading: D42 and D43 depend on the unknown-baseline rule). In every row the case that section 6 names is among the failing ones.

What the code Builder adapted in D42 and D43, which the Architect could not run: nothing in the scenarios or in the outcomes they check; the helpers the Architect named exist in the D file (`listChange`, `deviceChange`, `holdNextListRead`, `focusAndLook`); the messages use single quotes with escaped apostrophes, like the rest of the file; and D42 gained one premise, a check of the status after the third reopen (`failed`, `in_use`, detail `NotReadableError`, `stopped: false`). The documents Builder read D42 and D43 in the D file against section 4: each matches, and section 4's text now lists the premise that D42 gained and the open status that D43 asserts after its loop of three (as D18 does), which the text had left out. The three edits of the Amendment A5 block are in the code as the contract writes them: E-A5-1 (the line at `:774`, before `_pending = null;` and `if (!_state) return;`), E-A5-2 (the comment of `type Baseline`, `:336-338`) and E-A5-3 (the comment of `_recordBaseline`, `:415`).

Probe v4 on the built code: the probe Builder's v4 (temporary, not in the tree; probe v3 with the Architect's five items: the shadow sets `unknown` at the limit's release when it holds `reading`; oracle C accepts the cause `released-while-reading`; v3's exemption of oracle P, a skip of any decline while a list read is held, removed and replaced by the Architect's narrowed rule with its own skip count; counter 9, the limit's release found `reading` and a look came after the window, with a shaped operation that composes the primitives; and the fixed seeds 278247, 348782 and 5422) **fails the A4 code (PM10) on 1,330, 1,365 and 1,376 of 20,000 seeds** (seeds 1 to 20,000, 200,001 to 220,000 and 260,001 to 280,000; the Architect's pass mark is 20), with seeds 278247 and 348782 failing as fixed cases, and **passes the A5 code with 0 failures in 240,000 fresh seeds: the probe Builder's 380,001 to 500,000 (six runs of 20,000) and the orchestrator's own 500,001 to 620,000 (six runs on exports of `4bcf6802d`)**. Per run of 20,000 seeds: oracle A 14.5k to 14.7k applicable sequences with every one passing, B 16.7k to 16.9k, C 31.2k to 31.7k with no extra `getUserMedia` call, oracle P 236k to 243k checks and 3.7k to 4.0k failed-stream checks, no model miss and no unexplained reopen, `premise` empty and no list read by any caller but a startup's recorder or a look, counters 1 to 8 each at least 300 and counter 9 at 1,887 to 2,014 occurrences (the minimum is 200), and the fixed seeds 278247, 348782 and 5422 pass. The nine mutants PM1 to PM9 and PM11 (rows D-R36, D-R34, D-R38, D-R33, D-R35, D-R30, D-R29, D-R32 and D-R37, and D-R40's unconditional form) each fail at least one sequence in 10,000 seeds: 716, 1,227, 1,480, 181, 424, 50, 12, 2,246, 474 and 139; PM11 is killed through oracle C's unexplained reopen, as the Architect expected. The narrowed exemption of oracle P skips 102 to 139 declines per 20,000 seeds (`earlier-look-owns-the-flag`); the probe Builder found that 58 to 73 of them had only stale earlier looks, and a stale look drops the flag it captured when it finds that the generation moved during its read (rule I2: a startup began or a release ran), so for those the earlier look does not answer the flag when its read returns. A startup that superseded it answers the notification with its own open, or leaves the baseline `unknown` when a `devicechange` came after that open began. A release that retired it leaves the baseline known or `unknown` (A5), and the look it schedules judges the list against that. The probe did not split the stale owners by cause; oracle P judged no violation in them either way. No `reopenDue`-with-no-timer trace appeared in any v4 run, so the follow-up BF for that wedge stands as recorded.

All 62 rows were run again on the A5 tree: **62 of 62 killed by the case their row names**, 0 restore failures, in two runs of the same harness, one per part, each on its own export of `4bcf6802d` (the commit's tree `5cfb59a8ce2b15680605a83b7fca9d9a81398b51`; 1,042 files under `ui/`; each mutated file restored by hash after every row). Baselines: part B1022 67 passed (65 at `df2211442`, plus D42 and D43), part B1025 57 passed. D-R39 is killed by D42 (no other case fails) and D-R40 by D43 (none other). The A4 rows keep their named cases, and each failing set equals the code Builder's measured set above (the orchestrator mapped every failing title of the full logs to its D id): D-R24 and D-R25 by D29 (D31, D34 and D38 also fail), D-R26 and D-R30 by D28 (none other), D-R27 by D30 (none other), D-R28 by D40 (D38 also), D-R29 by D34 (none other), D-R31 by D2 (seventeen other cases also fail), D-R32 by D35 (D42 also), D-R33 by D23 (none other), D-R34 by D41 (D42 also), D-R35 by D40 (D38 also), D-R36 by D18 (D42 also), D-R37 by D18 (D43 also) and D-R38 by D40 (D20 and D38 also). sha256 of the five mutated files on those exports: `voiceActivity.ts` `76e4458c272c36f889ecd6632843604ff0395feb508fead353dd191b1a8559c7`; `conversationController.ts` `5d45cd9ee7407457aea430802cad514f8849f52631a80302f1d51619f22d355b`; `speechMicDevice.ts` `7ec125edab3018856f0adc33f7a6ee686acedaf3a3d5efc2ab99148b29bb1809`; `ProfileChatTab.tsx` `2968593b8431f89efb4f28ff4fe32ced4eaf18540736bf5a17c303272bb4b355`; `BridgeEnvironment.tsx` `846cb0c7c82b9db70972a84f695ba88e5e149fb7850f7b4ea28a692380858048` (the last four equal the ones of `c4df75b08` and `df2211442`).

**Review round 4 and its repair (2026-12-17).** Round 4 (the whole rebuilt candidate, `371e9e357`; `gpt-6.1-sol`, 29 minutes, `Size findings: 0`) returned **NOT READY on one P3**, with no functional violation: the comment in `_considerReopen`'s post-read guard (`voiceActivity.ts:465-467`) and its copy in the section 3.5 listing (`:691-693`) said a startup began during the read, but the generation also moves at `_releaseLoop`, which the limit's release (`_allowAutoReopen`) calls with no startup behind it (ordinary reach; no behaviour to change). The reviewer found properties P1 to P6, P8, P9 and W1 to W9 holding, audited all 62 campaign receipts of the A5 campaign paragraph above (62 of 62, no error) and reran the probe (seeds 620,001 to 640,000: 0 failures); P7 and W10 did not fully hold only because of this comment. The round-four brake (the Architect, read-only): `Design: holds`; **continue**; the finding is a regression of review round 1's repair `def8b9366`, which wrote the comment when the limit's release already existed, so landing without the repair was not available; the repair is comments and contract wording, and round 5 is a delta review of it. The repair Builder `bf1022-1025-r4fix` applied the Architect's five statements: the guard's comment (three lines, the same line count), its listing in section 3.5, rule I2, hazard H7 and the stale-owner sentence of the A5 probe paragraph above (the generation moves by a startup or by a release; the probe did not split the stale owners by cause). Its enumeration of the startup-only wording found a sixth statement of the same family, `voiceActivity.ts:424` (`// a newer startup or a stop owns the baseline now`, in `_recordBaseline`), which names two causes and omits the limit's release (after that release no startup and no stop owns the baseline: the release does, by A5's line at `:774`). The Architect's pre-round-five check (read-only; `Design: holds`) ruled it repaired now, with the same new text in the code line, the listing (`:650`), D-R26's `old` and `new` (section 6) and a clause in the A5 note (`:503`), and D-R26 run again alone; the Builder `bf1022-1025-r4fix2` applied it. The same check left two statements as they are: `speechMicGuard.ts:103` (AD-1378's "the slot belongs to the newer one", false after a stop or the limit's release; the file is untouched by this batch, so it goes on the pull request's follow-up list, to be fixed in the next change that touches it) and the history line of the review round 1 paragraph above (`:1651`). The code differs from the A5 code `4bcf6802d` in four comment lines of `voiceActivity.ts` (`:424`, `:465-467`; `git diff -U0` shows `//` text only, 859 lines before and after): blob `0821a1cd8560605f4a3f76193fb1ba9bf340c228`, sha256 `f5ed8218b07781340c88e0412179073ace50a8c1aa4592a0f819cd2f107b8677` (the A5 file's, `76e4458c272c36f889ecd6632843604ff0395feb508fead353dd191b1a8559c7`, differs from it in those lines only). The section 3.5 listing equals the code at `:424` and `:465-467` character for character. No row of section 6 other than D-R26 has an `old` that contains a changed line, so the campaign of record (62 of 62 on the A5 tree) and the probe of record (240,000 fresh seeds on the A5 code) stand for the other 61 rows and for the behaviour. D-R26 run again: alone, with the campaign's harness (`--only D-R26`), on a fresh read-only export of the repair commit `016c42887` (tree `a914a45e687afbe5aa84cc3d71382875ad701099`; 1,042 files under `ui/`). The premise run on that commit found every `old` of all 62 rows once (46 rows of part B1022, 16 of part B1025) and 79 case names. The baseline of part B1022 passed (67 tests); with D-R26's mutant applied **D-R26 is killed by D28 and no other case fails** (`Tests 1 failed | 66 passed (67)`; `a_stale_startup_neither_clears_nor_sets_the_baseline`: `the changed input list is answered: expected "vi.fn()" to be called 4 times, but got 3 times`, at `voiceActivity.deviceFollow.bf1022.test.ts:1126`), and the file was restored by hash (the export's `voiceActivity.ts` is blob `0821a1cd8560605f4a3f76193fb1ba9bf340c228`, sha256 `f5ed8218b07781340c88e0412179073ace50a8c1aa4592a0f819cd2f107b8677`, the repaired file's). That is D-R26's result on the A5 tree (D28, none other). `tsc -b` exit 0, and `src/audio` with `voiceModulation` pass on the repaired tree (52 files, 747 tests; the orchestrator's own runs).
