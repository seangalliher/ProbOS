# AD-1434: A 1:1 call shows what the crew member is doing, from one status that drives the tile and the avatar

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24 (revision 1, after round 1 of the contract review; round 2, a delta review, read it READY with no finding)

- **Status:** ready to build
- **Dependencies:** none. Base: `refs/review/w9-base` `940915860`. Shares no file with BF-1130, BF-1132 or AD-1435.
- **Anchored on:** #2261 (stays open for the Captain's live check)
- **Estimated tests:** 37 new cases in four new files; no existing test edited
- **Save as:** `prompts/ad-1434-one-call-status-for-the-tile-and-the-avatar.md`

## 0. Scope

| Key | File | Blocks |
|---|---|---|
| CS | `ui/src/components/profile/callStatus.ts` (new) | whole file |
| CC | `ui/src/components/profile/callStatusCues.ts` (new) | whole file |
| MV | `ui/src/components/profile/MeetingView.tsx` | MV-E1 to MV-E12 |
| VR | `ui/src/components/profile/CrewVRM.tsx` | VR-E1 to VR-E6 |
| PC | `ui/src/components/profile/ProfileChatTab.tsx` | PC-E1 to PC-E16 |

UI only. Nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/dist` or `ui/e2e/`.

## 1. Problem

In a 1:1 call the reply can take many seconds (the issue measured 8.3 to 38.7 s). Meanwhile the call tile shows nothing:

- `ProfileChatTab.tsx:3883`: the Send button reads `...`, and `:3256` disables the text input.
- `ProfileChatTab.tsx:3035`: the "is thinking" line is set only by the group path, and it lives in the transcript, which the Captain can hide.
- `MeetingView.tsx:140-145`: a tile shows one state, AD-923's speaking ring. In a 1:1 call it never lights, because `speakingAgentId` is set by `useMeetingVoice` and a 1:1 reply is spoken by `speakResponse`.
- `CrewVRM.tsx:570-576`: the avatar's head makes the same small sway whatever happens in the call.

## 2. Solution

### Rules

1. **One value.** `useCallStatus` returns one `CallStatus`. `ProfileChatTab` passes it to `MeetingView`, where the text, the ring, `data-call-status` and the avatar's `callStatus` are read from it.
2. **Order** (`deriveCallStatus`; first match wins):

| # | When | Status |
|---|---|---|
| 1 | not in a 1:1 call | idle |
| 2 | this agent's voice plays | speaking |
| 3 | the shown thread's turn is pending and its reply was already heard | idle |
| 4 | that turn is pending, 10 s or more | still_thinking |
| 5 | that turn is pending, was spoken, under 2 s | heard (shows the words) |
| 6 | that turn is pending | thinking |
| 7 | that turn failed | failed |
| 8 | a send is still in flight, or the reply came under 2 s ago | idle |
| 9 | the call's open mic hears (rule 7) | listening |
| 10 | otherwise | idle |

3. **A turn** begins inside `sendText`'s request `try`, just before the post to the agent's chat route, while the thread's call is live. It settles in that `try`'s `finally`, which also clears `sending`. The call-open greeting is not a turn: the Captain said nothing.
4. **Spoken or typed.** The open mic's `submitTranscript` and both press-to-talk sends pass `spoken = true`. A typed message has no "heard" step.
5. **Failed** is a throw, a refusal, a reply with nothing in it after trimming, or a reply that opens as one of the vessel's failure lines (`isNoReplyLine`). It stays until the next turn, this agent's next speech, or the end of the call or of its view (rule 8). If this agent's speech started while the turn was pending, the turn is dropped at settlement instead: the reply may already have been heard.
6. **The voice.** When this agent's speech starts, a settled turn is dropped, so an interrupted reply goes to Listening at once if the open mic hears.
7. **Speaking is this agent's voice only, and Listening is the call's open mic only.** `ttsActive` also turns true for speech with no `agent_id`. `ttsOwn` records whether the event named this agent. Listening needs all of: the call's open mic armed, its microphone `open`, and a speech model that is resolving, loading or ready. `idle` and `error` are the states in which the controller marks its capture lost (`conversationController.ts:550-555`). While any speech plays the status is not Listening, because the open mic does not transcribe then. A press-to-talk never shows Listening: `listening` turns true at the press, and the browser's recognition reports no start.
8. **Leaving the call, or showing another thread,** drops the turn and its timers. On return, a request still in flight shows idle (rule 2, row 8), not an old "Thinking".
9. **Timers** are `setTimeout`, keyed on the turn's id and phase: 2 s (spoken turns) and 10 s while pending, 2 s after a reply. They are cleared when that key changes and on unmount. No wall clock is read.
10. **The tile line** renders only for the member that has a status (1:1 calls). It reserves two lines (30 px), so the text changing does not move the layout; a group tile keeps its height.
11. **Announcement.** The line is `role="status"`. A visually hidden span holds `<callsign>: <announcement>`; the visible text is `aria-hidden`. The Captain's words are not announced (the announcement is "Heard you"), and Speaking announces nothing.
12. **Rings.** Thinking: a dashed amber outline with a 3.2 s pulse. Speaking: AD-923's solid ring, unchanged. Failed, heard, listening, idle: no ring.
13. **Reduced motion.** The text and the static outline stay. The pulse is not set and the avatar gets no `callStatus`, so its cue eases out. The idle sway that runs today is unchanged.
14. **Avatar cues** (`headCueTarget`) are added to the procedural head, eased with a rate of 12 per second, and only while no clip plays. The eyes move through `vrm.lookAt`, written only while the cue or the last written angle is away from rest. So a status whose pose is rest (`listening`, `heard`, `speaking`, `failed`, `idle`), which includes both kinds a group tile can have, writes nothing to the eyes once they are back. For a VRM 0 model the pitch and roll signs flip, because its normalized bones face the other way.
15. **No expression and no mouth morph is written by the cue code.** On a rig whose eyes are expressions, each written look makes three-vrm's own applier set the look expressions, so while a cue moves the eyes it replaces the `lookUp` that `applyExpressionsFromSignals` sets for a high load. At rest that `lookUp` is untouched.

| Status | Head | Eyes |
|---|---|---|
| listening | slight tilt; a small nod every 7 s | at the Captain |
| heard | one clear nod, 0.8 s | at the Captain |
| thinking | slight turn, raised a little | up and to the side |
| still_thinking | as thinking for 3.5 s, then back for 1.5 s, repeating | the same |
| speaking, failed, idle | neutral | at the Captain |

The eye angles are large (45 and 35 degrees) because three-vrm maps the input through the model's range map, `outputScale * saturate(src / inputMaxValue)` (`three-vrm-core.module.js:2887`): the model caps the real movement.

### For #1874

`CallStatusKind` is exported. The later mapping to `bodyState`: speaking → talking; listening → listening; heard, thinking, still_thinking → thinking; idle, failed → idle. Do not wire `bodyState` here.

### Rejected

- **Status in the zustand store:** one consumer tree today; it would outlive the view.
- **Deriving in `MeetingView`:** the inputs are the chat tab's state.
- **`bodyState` now:** no clips are installed.
- **`typingAgent` for 1:1:** its line is in the transcript, which can be hidden.
- **Importing the controller's global state:** some tests mock that module with a factory that lacks the export.
- **Thinking on the likely first responder in a group:** a guess.
- **Expressions for the cues:** they would compete with AD-721d and `applyExpressionsFromSignals`.
- **Withholding `callStatus` from group avatars:** their two kinds, `idle` and `speaking`, are rest poses that write no look (rule 14), and #1874 needs `speaking` there. The same write at rest would also have been wrong in a 1:1 call.
- **Listening during a press-to-talk:** it needs a start signal from `speechInput.ts`, and #2261 defines Listening as the open mic.

## 3. The change

### CS

**CS (new file `ui/src/components/profile/callStatus.ts`):** (M2)

```ts
/** AD-1434 (#2261): what a crew member is doing in a 1:1 call, as one value.
 *
 *  `ProfileChatTab` derives it here and hands it to `MeetingView`, where the tile's text, its ring and the avatar's
 *  cues all read it. A status is shown only for a stage this client knows. */
import { useCallback, useEffect, useRef, useState } from 'react';

export type CallStatusKind =
  | 'idle' | 'listening' | 'heard' | 'thinking' | 'still_thinking' | 'speaking' | 'failed';

export interface CallStatus {
  readonly kind: CallStatusKind;
  /** The words on the tile; empty when there is nothing to say. */
  readonly text: string;
  /** What a screen reader is told; empty for nothing. */
  readonly announcement: string;
}

/** The member a status belongs to. */
export interface MemberCallStatus {
  readonly agentId: string;
  readonly status: CallStatus;
}

/** How long the recognized words stay on the tile. */
export const HEARD_MS = 2_000;
/** A reply pending for this long is "Still thinking". */
export const STILL_THINKING_MS = 10_000;
/** After a reply arrives its voice takes a moment to start; nothing is claimed for this long. */
export const REPLY_VOICE_MS = 2_000;

export const CALL_IDLE: CallStatus = { kind: 'idle', text: '', announcement: '' };
export const CALL_SPEAKING: CallStatus = { kind: 'speaking', text: '', announcement: '' };
const LISTENING: CallStatus = { kind: 'listening', text: 'Listening', announcement: 'Listening' };
const THINKING: CallStatus = { kind: 'thinking', text: 'Thinking\u2026', announcement: 'Thinking' };
const STILL_THINKING: CallStatus = { kind: 'still_thinking', text: 'Still thinking\u2026', announcement: 'Still thinking' };
const FAILED: CallStatus = { kind: 'failed', text: 'No reply came', announcement: 'No reply came' };

/** The Captain's turn the status follows. */
export interface CallTurn {
  readonly id: number;
  readonly threadId: string;
  /** The recognized words of a spoken turn; null for a typed one. */
  readonly words: string | null;
  readonly phase: 'pending' | 'replied' | 'failed';
  /** This agent's voice started while the turn was pending: the reply can be heard before its request answers. */
  readonly spoken: boolean;
}

export interface CallStatusInputs {
  readonly inCall: boolean;
  readonly threadId: string | null;
  readonly speaking: boolean;
  readonly micHears: boolean;
  readonly sending: boolean;
  readonly turn: CallTurn | null;
  /** The last timer mark this turn has passed in its phase. */
  readonly elapsedMs: number;
}

/** The first rule that matches wins. */
export function deriveCallStatus(inputs: CallStatusInputs): CallStatus {
  const { elapsedMs } = inputs;
  if (!inputs.inCall) return CALL_IDLE;
  if (inputs.speaking) return CALL_SPEAKING;
  const turn = inputs.turn !== null && inputs.turn.threadId === inputs.threadId ? inputs.turn : null;
  if (turn !== null && turn.phase === 'pending') {
    if (turn.spoken) return CALL_IDLE;
    if (elapsedMs >= STILL_THINKING_MS) return STILL_THINKING;
    if (turn.words !== null && elapsedMs < HEARD_MS) {
      return { kind: 'heard', text: `\u201c${turn.words}\u201d`, announcement: 'Heard you' };
    }
    return THINKING;
  }
  if (turn !== null && turn.phase === 'failed') return FAILED;
  if (inputs.sending) return CALL_IDLE;
  if (turn !== null && elapsedMs < REPLY_VOICE_MS) return CALL_IDLE;
  return inputs.micHears ? LISTENING : CALL_IDLE;
}

/** How a line that stands in for a reply opens: this app's '(no response)' and the vessel's failure lines
 *  (`src/probos/routers/agents.py`). Any other text in parentheses is a reply. */
const NO_REPLY_LINE = /^\((no response\)|no reply |error: |holding that |I'm still holding your message )/;

export function isNoReplyLine(reply: unknown): boolean {
  const text = String(reply).trim();
  return text === '' || NO_REPLY_LINE.test(text);
}

/** One tile's status: the call's own for its member, else what the group voice says. */
export function memberCallStatus(
  agentId: string, call: MemberCallStatus | null, speakingAgentId: string | null,
): CallStatus {
  if (call !== null && call.agentId === agentId) return call.status;
  return agentId === speakingAgentId ? CALL_SPEAKING : CALL_IDLE;
}

export function useCallStatus(
  { inCall, threadId, speaking, micHears, sending }: Omit<CallStatusInputs, 'turn' | 'elapsedMs'>,
): {
  status: CallStatus;
  beginTurn: (threadId: string, words: string | null) => number;
  settleTurn: (id: number, replied: boolean) => void;
} {
  const [turn, setTurn] = useState<CallTurn | null>(null);
  const [mark, setMark] = useState({ key: '', ms: 0 });
  const lastId = useRef(0);

  const phase = turn === null ? null : turn.phase;
  const hasWords = turn !== null && turn.words !== null;
  const key = turn === null ? '' : `${turn.id}/${turn.phase}`;
  useEffect(() => {
    if (phase === null || phase === 'failed') return;
    const marks = phase === 'replied' ? [REPLY_VOICE_MS] : hasWords ? [HEARD_MS, STILL_THINKING_MS] : [STILL_THINKING_MS];
    const timers = marks.map((ms) => setTimeout(() => setMark({ key, ms }), ms));
    return () => { for (const timer of timers) clearTimeout(timer); };
  }, [key, phase, hasWords]);

  // A turn belongs to the call it began in: it goes, with its timers, when that call ends or another thread is shown.
  // A 1:1 thread has one crew member, so the thread names the member too.
  const call = inCall ? threadId : null;
  useEffect(() => () => setTurn(null), [call]);

  useEffect(() => {
    if (!speaking) return;
    setTurn((current) => (current !== null && current.phase === 'pending' ? { ...current, spoken: true } : null));
  }, [speaking]);

  const beginTurn = useCallback((turnThreadId: string, words: string | null): number => {
    lastId.current += 1;
    const id = lastId.current;
    setTurn({ id, threadId: turnThreadId, words, phase: 'pending', spoken: false });
    return id;
  }, []);

  const settleTurn = useCallback((id: number, replied: boolean): void => {
    setTurn((current) => {
      if (current === null || current.id !== id) return current;
      if (current.spoken) return null;
      return { ...current, phase: replied ? 'replied' : 'failed' };
    });
  }, []);

  const elapsedMs = mark.key === key ? mark.ms : 0;
  return {
    status: deriveCallStatus({ inCall, threadId, speaking, micHears, sending, turn, elapsedMs }),
    beginTurn,
    settleTurn,
  };
}
```

### CC

**CC (new file `ui/src/components/profile/callStatusCues.ts`):** (M2)

```ts
/** AD-1434 (#2261): the small head and eye movements that go with a call status. Plain numbers: `CrewVRM` adds them
 *  to its procedural head. No expression and no mouth shape is involved. */
import type { CallStatusKind } from './callStatus';

/** Head angles in radians for a VRM 1 model (pitch above 0 is down, yaw above 0 is the member's left);
 *  eye angles in degrees as `vrm.lookAt` takes them (pitch below 0 is up). */
export interface HeadCue {
  pitch: number;
  yaw: number;
  roll: number;
  eyeYaw: number;
  eyePitch: number;
}

export const restCue = (): HeadCue => ({ pitch: 0, yaw: 0, roll: 0, eyeYaw: 0, eyePitch: 0 });

const NOD_S = 0.8;
const CLEAR_NOD = 0.2;
const SMALL_NOD = 0.07;
const LISTEN_PERIOD_S = 7;
const LISTEN_NOD_AT_S = 5;
const THINK_PERIOD_S = 5;
const THINK_ASIDE_S = 3.5;
const EASE_PER_S = 12;

/** One nod of `size` that starts at age 0. */
function nod(ageS: number, size: number): number {
  return ageS >= 0 && ageS < NOD_S ? size * Math.sin((Math.PI * ageS) / NOD_S) ** 2 : 0;
}

/** Writes into `out` the pose for a status that has lasted `ageS` seconds. */
export function headCueTarget(kind: CallStatusKind | undefined, ageS: number, out: HeadCue): HeadCue {
  out.pitch = 0;
  out.yaw = 0;
  out.roll = 0;
  out.eyeYaw = 0;
  out.eyePitch = 0;
  if (kind === 'listening') {
    out.roll = 0.07;
    out.pitch = nod((ageS % LISTEN_PERIOD_S) - LISTEN_NOD_AT_S, SMALL_NOD);
  } else if (kind === 'heard') {
    out.pitch = nod(ageS, CLEAR_NOD);
  } else if (kind === 'thinking' || (kind === 'still_thinking' && ageS % THINK_PERIOD_S < THINK_ASIDE_S)) {
    out.pitch = -0.06;
    out.yaw = 0.1;
    out.roll = 0.04;
    out.eyeYaw = 45;
    out.eyePitch = -35;
  }
  return out;
}

/** Moves `cue` toward `target`; the same path at any frame rate. */
export function easeCue(cue: HeadCue, target: HeadCue, deltaS: number): void {
  const k = 1 - Math.exp(-EASE_PER_S * deltaS);
  cue.pitch += (target.pitch - cue.pitch) * k;
  cue.yaw += (target.yaw - cue.yaw) * k;
  cue.roll += (target.roll - cue.roll) * k;
  cue.eyeYaw += (target.eyeYaw - cue.eyeYaw) * k;
  cue.eyePitch += (target.eyePitch - cue.eyePitch) * k;
}
```

### MV

**MV-E1** (M2)

SEARCH
```tsx
import { usePrefersReducedMotion } from '../../hooks/usePrefersReducedMotion';
```
REPLACE
```tsx
import { usePrefersReducedMotion } from '../../hooks/usePrefersReducedMotion';
import { CALL_IDLE, memberCallStatus, type CallStatus, type MemberCallStatus } from './callStatus';
```

**MV-E2** (M2)

SEARCH
```tsx
/** One gallery cell: a live VRM when the agent has one, else a badge. */
```
REPLACE
```tsx
// AD-1434: read by a screen reader, not drawn.
const VISUALLY_HIDDEN: CSSProperties = {
  position: 'absolute', width: 1, height: 1, margin: -1, padding: 0,
  overflow: 'hidden', clip: 'rect(0 0 0 0)', whiteSpace: 'nowrap', border: 0,
};
/** AD-1434: the two reserved lines of the call status, with the gap above them. */
const _STATUS_LINE_H = 26;
const _STATUS_LINE_ROOM = _STATUS_LINE_H + 4;

/** One gallery cell: a live VRM when the agent has one, else a badge. */
```

**MV-E3** (M2)

SEARCH
```tsx
  agentId,
  speaking = false,
  someoneSpeaking = false,
  scale = 1,
  reducedMotion = false,
}: {
  agentId: string;
  speaking?: boolean;
  someoneSpeaking?: boolean;
```
REPLACE
```tsx
  agentId,
  status = CALL_IDLE,
  statusLine = false,
  someoneSpeaking = false,
  scale = 1,
  reducedMotion = false,
}: {
  agentId: string;
  /** AD-1434: the one value the text, the ring and the avatar's cues read. */
  status?: CallStatus;
  /** AD-1434: whether the tile shows the status in words (a 1:1 call). */
  statusLine?: boolean;
  someoneSpeaking?: boolean;
```

**MV-E4** (M2)

SEARCH
```tsx
  const callsign = agent?.callsign ?? agentId;
```
REPLACE
```tsx
  const callsign = agent?.callsign ?? agentId;
  const speaking = status.kind === 'speaking';
  const thinking = status.kind === 'thinking' || status.kind === 'still_thinking';
```

**MV-E5** (M2)

SEARCH
```tsx
          ...(reducedMotion ? {} : { animation: 'meetingSpeakingPulse 1.6s ease-in-out infinite' }),
        }
      : {}),
```
REPLACE
```tsx
          ...(reducedMotion ? {} : { animation: 'meetingSpeakingPulse 1.6s ease-in-out infinite' }),
        }
      : thinking
        ? { // AD-1434: dashed and slow, unlike the speaking ring; static under reduced motion
            outline: '2px dashed rgba(240,176,96,0.75)',
            outlineOffset: 2,
            ...(reducedMotion ? {} : { animation: 'meetingThinkingPulse 3.2s ease-in-out infinite' }),
          }
        : {}),
```

**MV-E6** (M2)

SEARCH
```tsx
      data-speaking={speaking ? 'true' : 'false'}
```
REPLACE
```tsx
      data-speaking={speaking ? 'true' : 'false'}
      data-call-status={status.kind}
```

**MV-E7** (M2)

SEARCH
```tsx
        width: Math.round(120 * scale), height: Math.round(160 * scale),
      }}
    >
      <div data-dim={dim ? 'true' : 'false'} style={innerStyle}>
```
REPLACE
```tsx
        width: Math.round(120 * scale),
        height: Math.round(160 * scale) + (statusLine ? _STATUS_LINE_ROOM : 0),
      }}
    >
      <div data-dim={dim ? 'true' : 'false'} style={innerStyle}>
```

**MV-E8** (M2)

SEARCH
```tsx
              restingExpression={appearance?.dsl?.expression_resting ?? null}
```
REPLACE
```tsx
              restingExpression={appearance?.dsl?.expression_resting ?? null}
              callStatus={reducedMotion ? undefined : status.kind}
```

**MV-E9** (M2)

SEARCH
```tsx
        {callsign}
      </span>
    </div>
```
REPLACE
```tsx
        {callsign}
      </span>
      {statusLine && (
        <div
          role="status"
          data-testid={`call-status-${agentId}`}
          style={{ position: 'relative', width: innerW, height: _STATUS_LINE_H, flexShrink: 0 }}
        >
          <span style={VISUALLY_HIDDEN}>{status.announcement ? `${callsign}: ${status.announcement}` : ''}</span>
          <span
            aria-hidden="true"
            data-testid={`call-status-text-${agentId}`}
            title={status.text || undefined}
            style={{
              display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden',
              overflowWrap: 'anywhere', textAlign: 'center', color: '#f0b060', fontSize: 10, lineHeight: '13px',
            }}
          >
            {status.text}
          </span>
        </div>
      )}
    </div>
```

**MV-E10** (M2)

SEARCH
```tsx
  speakingAgentId = null,
}: {
  threadId: string;
  speakingAgentId?: string | null;
}) {
```
REPLACE
```tsx
  speakingAgentId = null,
  callStatus = null,
}: {
  threadId: string;
  /** AD-923: the crew member a group batch is speaking for. */
  speakingAgentId?: string | null;
  /** AD-1434: the status of a 1:1 call's member; null in a group call. */
  callStatus?: MemberCallStatus | null;
}) {
```

**MV-E11** (M2)

SEARCH
```tsx
              speaking={id === speakingAgentId}
```
REPLACE
```tsx
              status={memberCallStatus(id, callStatus, speakingAgentId)}
              statusLine={callStatus !== null && callStatus.agentId === id}
```

**MV-E12** (M2)

SEARCH
```tsx
          50% { box-shadow: 0 0 0 2px #f0b060, 0 0 16px rgba(240,176,96,0.8); }
        }
```
REPLACE
```tsx
          50% { box-shadow: 0 0 0 2px #f0b060, 0 0 16px rgba(240,176,96,0.8); }
        }
        @keyframes meetingThinkingPulse {
          0%, 100% { outline-color: rgba(240,176,96,0.3); }
          50% { outline-color: rgba(240,176,96,0.9); }
        }
```

### VR

**VR-E1** (M2)

SEARCH
```tsx
import type { AgentSignals } from './avatarSignals';
```
REPLACE
```tsx
import type { AgentSignals } from './avatarSignals';
import type { CallStatusKind } from './callStatus';
import { easeCue, headCueTarget, restCue, type HeadCue } from './callStatusCues';
```

**VR-E2** (M2)

SEARCH
```tsx
  bodyState?: 'idle' | 'talking' | 'listening' | 'thinking';
```
REPLACE
```tsx
  bodyState?: 'idle' | 'talking' | 'listening' | 'thinking';
  // AD-1434: the call status the head and eye cues follow. Absent (no call, a
  // popout, reduced motion): no cue. Separate from bodyState, which picks clips.
  callStatus?: CallStatusKind;
```

**VR-E3** (M2)

SEARCH
```tsx
function ParticipantVRM({ vrmUrl, agentId, expressionOverrides, signals, onLoadError, restingExpression, bodyState, onHeadY }: Props) {
```
REPLACE
```tsx
function ParticipantVRM({ vrmUrl, agentId, expressionOverrides, signals, onLoadError, restingExpression, bodyState, callStatus, onHeadY }: Props) {
```

**VR-E4** (M2)

SEARCH
```tsx
  const startedAtMsRef = useRef<number>(0);
```
REPLACE
```tsx
  const startedAtMsRef = useRef<number>(0);
  // AD-1434: the eased cue, the pose it moves to (both made at the first frame), and the status that pose is for with
  // the time it began.
  const cueRef = useRef<HeadCue | null>(null);
  const cueTargetRef = useRef<HeadCue | null>(null);
  const cueKindRef = useRef<CallStatusKind | undefined>(undefined);
  const cueSinceRef = useRef(0);
```

**VR-E5** (M2)

SEARCH
```tsx
    const head = h?.getNormalizedBoneNode(VRMHumanBoneName.Head);
```
REPLACE
```tsx
    const head = h?.getNormalizedBoneNode(VRMHumanBoneName.Head);
    // AD-1434: the call status's head and eye cue. No expression or morph is written here.
    if (cueKindRef.current !== callStatus) {
      cueKindRef.current = callStatus;
      cueSinceRef.current = t;
    }
    const cue = (cueRef.current ??= restCue());
    const cueTarget = (cueTargetRef.current ??= restCue());
    easeCue(cue, headCueTarget(callStatus, t - cueSinceRef.current, cueTarget), delta);
    // A VRM 0 model's normalized bones face the other way, which reverses pitch and roll but not yaw.
    const facing = (vrm.meta as { metaVersion?: string } | undefined)?.metaVersion === '0' ? -1 : 1;
    // The eyes are written only while the cue or the last written angle is away from rest: each write makes three-vrm
    // apply the look again, which on a rig whose eyes are expressions replaces the lookUp the signals set above.
    const cueAway = Math.abs(cue.eyeYaw) + Math.abs(cue.eyePitch) > 0.01;
    const eyesAway = vrm.lookAt ? Math.abs(vrm.lookAt.yaw) + Math.abs(vrm.lookAt.pitch) > 0.01 : false;
    if (vrm.lookAt && (cueAway || eyesAway)) {
      vrm.lookAt.yaw = cue.eyeYaw;
      vrm.lookAt.pitch = cue.eyePitch;
    }
```

**VR-E6** (M2)

SEARCH
```tsx
      head.rotation.y = sway;
      head.rotation.x = bob + speakBob;
```
REPLACE
```tsx
      head.rotation.y = sway + cue.yaw;
      head.rotation.x = bob + speakBob + facing * cue.pitch;
      head.rotation.z = facing * cue.roll;
```

### PC

**PC-E1** (M2)

SEARCH
```tsx
import { MeetingView } from './MeetingView';
```
REPLACE
```tsx
import { MeetingView } from './MeetingView';
import { isNoReplyLine, useCallStatus } from './callStatus';
```

**PC-E2** (M2)

SEARCH
```tsx
  const [ttsActive, setTtsActive] = useState(false);
```
REPLACE
```tsx
  const [ttsActive, setTtsActive] = useState(false);
  const [ttsOwn, setTtsOwn] = useState(false); // AD-1434: the speech named this agent (ttsActive also counts unnamed speech)
  const [callMicOn, setCallMicOn] = useState(false); // AD-1434: the call's open mic is armed
```

**PC-E3** (M2)

SEARCH
```tsx
        ttsActiveRef.current = true;
        setTtsActive(true);
```
REPLACE
```tsx
        ttsActiveRef.current = true;
        setTtsActive(true);
        setTtsOwn(event.agent_id === agentId); // AD-1434
```

**PC-E4** (M2)

SEARCH
```tsx
    agentSpeakingRef.current = callSpeech;
    openMicRef.current?.agentSpeaking(callSpeech);
  }, [callSpeech]);
```
REPLACE
```tsx
    agentSpeakingRef.current = callSpeech;
    openMicRef.current?.agentSpeaking(callSpeech);
  }, [callSpeech]);
  // AD-1434 (#2261): the one status of a 1:1 call's crew member; MeetingView draws it and hands it to the avatar.
  // Listening is the open mic only: armed, its microphone open, and a speech model to hear it ('idle' and 'error' are
  // the states in which the controller's capture is lost). A press-to-talk is not claimed: nothing says when it hears.
  const oneToOneCall = meetingActive && meetingParticipantIds.length < 2;
  const captureLive = micStatus.state === 'open' && sttStatus.state !== 'idle' && sttStatus.state !== 'error';
  const { status: callStatus, beginTurn, settleTurn } = useCallStatus({
    inCall: oneToOneCall,
    threadId: activeThreadId ?? null,
    speaking: ttsActive && ttsOwn,
    micHears: callMicOn && captureLive && !ttsActive,
    sending,
  });
```

**PC-E5** (M2)

SEARCH
```tsx
  const sendTextRef = useRef<((text: string) => void | Promise<void>) | null>(null);
```
REPLACE
```tsx
  const sendTextRef = useRef<((text: string, spoken?: boolean) => void | Promise<void>) | null>(null);
```

**PC-E6** (M2)

SEARCH
```tsx
  const sendText = useCallback(async (textArg: string) => {
```
REPLACE
```tsx
  // AD-1434: ``spoken`` marks recognized speech, whose words a call shows as heard.
  const sendText = useCallback(async (textArg: string, spoken = false) => {
```

**PC-E7** (M2)

SEARCH
```tsx
    try {
      // AD-791a: round-trip the chat-thread ID so subsequent turns route
```
REPLACE
```tsx
    // AD-1434: a turn of a live 1:1 call. It begins inside the `try`, so the `finally` below ends it on every path.
    let callTurn: number | null = null;
    let callReplied = false;
    try {
      if (groupThreadId && isCallLiveNow(groupThreadId)) callTurn = beginTurn(groupThreadId, spoken && text ? text : null);
      // AD-791a: round-trip the chat-thread ID so subsequent turns route
```

**PC-E8** (M2)

SEARCH
```tsx
        const _sysReply = data.response || '(personality command)';
```
REPLACE
```tsx
        callReplied = true; // AD-1434: the vessel answered the command
        const _sysReply = data.response || '(personality command)';
```

**PC-E9** (M2)

SEARCH
```tsx
      const reply = data.response || '(no response)';
```
REPLACE
```tsx
      const reply = data.response || '(no response)';
      callReplied = !isNoReplyLine(reply); // AD-1434
```

**PC-E10** (M2)

SEARCH
```tsx
      setSending(false);
    }
  }, [agentId, threadId, sending, seedMemories, voiceProfile, pendingAttachments, speakMeetingReplies, activeThreadId, isOutputAudioEnabledNow, isCallLiveNow, claimStartedCall, speechOwner, setInput, setPendingAttachments, setAttachError, composerOwner]);
```
REPLACE
```tsx
      setSending(false);
      if (callTurn !== null) settleTurn(callTurn, callReplied); // AD-1434
    }
  }, [agentId, threadId, sending, seedMemories, voiceProfile, pendingAttachments, speakMeetingReplies, activeThreadId, isOutputAudioEnabledNow, isCallLiveNow, claimStartedCall, speechOwner, setInput, setPendingAttachments, setAttachError, composerOwner, beginTurn, settleTurn]);
```

**PC-E11** (M2)

SEARCH
```tsx
          if (send) void send(text);
```
REPLACE
```tsx
          if (send) void send(text, true); // AD-1434: spoken
```

**PC-E12** (M2)

SEARCH
```tsx
          if (state !== 'inactive') setOpenMicReleased(false); // BF-1025 S2a: the call's open mic listens again
```
REPLACE
```tsx
          if (state !== 'inactive') setOpenMicReleased(false); // BF-1025 S2a: the call's open mic listens again
          setCallMicOn(state !== 'inactive'); // AD-1434
```

**PC-E13** (M2)

SEARCH
```tsx
        notePause(false); // BF-1025 S2b-1: the cue ends with the arm, also when its 'inactive' was coalesced (call)
```
REPLACE
```tsx
        notePause(false); // BF-1025 S2b-1: the cue ends with the arm, also when its 'inactive' was coalesced (call)
        setCallMicOn(false); // AD-1434: and so does the live-mic flag
```

**PC-E14** (M2)

SEARCH
```tsx
                      cancelBrowserListening();
                      scheduleCapture(() => { void sendText(text); }, 100);
```
REPLACE
```tsx
                      cancelBrowserListening();
                      scheduleCapture(() => { void sendText(text, true); }, 100); // AD-1434: spoken (browser press)
```

**PC-E15** (M2)

SEARCH
```tsx
                        setInput(text);
                        scheduleCapture(() => { void sendText(text); }, 100);
```
REPLACE
```tsx
                        setInput(text);
                        scheduleCapture(() => { void sendText(text, true); }, 100); // AD-1434: spoken (local press)
```

**PC-E16** (M2)

SEARCH
```tsx
      {activeThreadId && meetingActive && <MeetingView threadId={activeThreadId} speakingAgentId={speakingAgentId} />}
```
REPLACE
```tsx
      {/* AD-1434: callStatus carries a 1:1 call's one status to its tile and avatar. */}
      {activeThreadId && meetingActive && (
        <MeetingView
          threadId={activeThreadId}
          speakingAgentId={speakingAgentId}
          callStatus={oneToOneCall ? { agentId, status: callStatus } : null}
        />
      )}
```

## 4. Tests

| Key | File |
|---|---|
| T1 | `ui/src/components/profile/__tests__/callStatus.ad1434.test.ts` (new) |
| T2 | `ui/src/components/profile/__tests__/MeetingView.callStatus.ad1434.test.tsx` (new) |
| T3 | `ui/src/components/profile/__tests__/CrewVRM.callStatus.ad1434.test.tsx` (new) |
| T4 | `ui/src/components/profile/__tests__/ProfileChatTab.callStatus.ad1434.test.tsx` (new) |

- stage `tests` = T1, T2, T3, T4
- stage `final` = `tests` plus CS, CC, all MV, VR and PC blocks

**What each observes on the base**

| Cases | On the base |
|---|---|
| T1, all 11; T3, all 6 | the file does not load: `callStatus` / `callStatusCues` does not exist |
| T2 M1 to M4 | no `call-status-<id>` element: red |
| T2 M5 | the slot has no `data-call-status`: red |
| T4, all 15 | the slot has no `data-call-status`: red |

Totals: T1 11, T2 5, T3 6, T4 15 (P3 has five instances): 37.

**URLs the stubs answer in T4, with caller and route**

| URL | Caller | Route |
|---|---|---|
| `GET /api/voice/health` | the tab's voice-health read, `:652` | voice router |
| `GET /api/config` | `LiveToolProgress.tsx:23`, through `useSettingsStore.ts:192`; answered with no settings | settings API |
| `GET /api/threads/dm` | the tab's roster check, `:976`; answered 404, which the tab reads as unverified | threads router |
| `GET /api/agent/<host>/chat/history` | the tab's history load, `:1679` | agents router |
| `GET /api/agent/<host or peer>/profile` | the tab `:1959`, and `MeetingView.tsx:106` | agents router |
| `GET /api/threads/dm/messages?limit=200` | the transcript load, `threadApi.ts:814` | threads router |
| `POST /api/agent/<host>/chat` | `sendText` `:2315`; the call greeting (`system_trigger`) `:1464` | agents router |
| `POST /api/threads/dm/messages` | `sendText`'s group path `:2125` | threads router |

The fixture matches method and URL exactly. Any other request is recorded, and every T4 case ends by asserting that none was. If a run prints one, report its method, URL and caller to the Architect; do not widen the fixture.

**What jsdom proves about the avatar:** the pose numbers, the bone and `lookAt` values written, that the mouth weights are the same with and without a cue, that the resting expression keeps its weight, and that eyes at rest leave the signals' `lookUp` alone. That last one uses a double that applies a written look once, as three-vrm 3.5.2 does on a rig whose eyes are expressions; the Chromium check's sample has bone eyes and cannot show it. **Only the browser shows** that a nod looks like a nod on a real rig and at the call's framing.

**T1 (new file `ui/src/components/profile/__tests__/callStatus.ad1434.test.ts`):** (M1)

```ts
/** AD-1434 (#2261): the call status, its order of rules and its timers. */
import { act, cleanup, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  deriveCallStatus, isNoReplyLine, useCallStatus,
  type CallStatusInputs, type CallStatusKind, type CallTurn,
} from '../callStatus';

type HookProps = Parameters<typeof useCallStatus>[0];
const LIVE: HookProps = { inCall: true, threadId: 'dm', speaking: false, micHears: true, sending: false };
const BUSY: HookProps = { ...LIVE, sending: true };

function mount(initialProps: HookProps = LIVE) {
  const view = renderHook((props: HookProps) => useCallStatus(props), { initialProps });
  return {
    ...view,
    kind: (): CallStatusKind => view.result.current.status.kind,
    /** Begins a turn as sendText does: the send is in flight from the same moment. */
    begin(words: string | null, threadId = 'dm'): number {
      let id = 0;
      act(() => { id = view.result.current.beginTurn(threadId, words); });
      view.rerender(BUSY);
      return id;
    },
    settle(id: number, replied: boolean): void {
      act(() => { view.result.current.settleTurn(id, replied); });
      view.rerender(LIVE);
    },
  };
}

function pass(ms: number): void {
  act(() => { vi.advanceTimersByTime(ms); });
}

beforeEach(() => { vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] }); });
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe('AD-1434 deriveCallStatus', () => {
  it('S1 the first rule that matches wins', () => {
    const turn: CallTurn = { id: 1, threadId: 'dm', words: 'hello', phase: 'pending', spoken: false };
    const base: CallStatusInputs = { ...BUSY, turn, elapsedMs: 0 };
    const rows: Array<[string, Partial<CallStatusInputs>, CallStatusKind]> = [
      ['not in a call', { inCall: false, speaking: true }, 'idle'],
      ['the voice beats a pending turn', { speaking: true }, 'speaking'],
      ['heard', {}, 'heard'],
      ['after 2 s', { elapsedMs: 2000 }, 'thinking'],
      ['after 10 s', { elapsedMs: 10000 }, 'still_thinking'],
      ['typed', { turn: { ...turn, words: null } }, 'thinking'],
      ['pending, its reply already heard', { turn: { ...turn, spoken: true } }, 'idle'],
      ['failed', { turn: { ...turn, phase: 'failed' }, sending: false }, 'failed'],
      ['another thread is sending', { threadId: 'other' }, 'idle'],
      ['reply just came', { turn: { ...turn, phase: 'replied' }, sending: false }, 'idle'],
      ['reply came 2 s ago', { turn: { ...turn, phase: 'replied' }, sending: false, elapsedMs: 2000 }, 'listening'],
      ['nothing pending', { turn: null, sending: false }, 'listening'],
      ['no microphone', { turn: null, sending: false, micHears: false }, 'idle'],
    ];
    for (const [name, over, kind] of rows) expect(deriveCallStatus({ ...base, ...over }).kind, name).toBe(kind);
    const heard = deriveCallStatus(base);
    expect(heard.text).toBe('\u201chello\u201d');
    expect(heard.announcement).toBe('Heard you');
  });

  it('S2 only the lines that stand in for a reply count as no reply', () => {
    for (const line of [
      '(no response)', '(no reply \u2014 agent did not respond to intent)', '(error: timed out)',
      '(holding that \u2014 my language model is cooling down. I\'ll answer it here once the model recovers.)',
      '(I\'m still holding your message from 2 minutes ago and I answer that one first)', '  (no response)  ',
      '', ' \n ',
    ]) expect(isNoReplyLine(line), line).toBe(true);
    for (const line of ['(smiles) Hello.', '(No, thank you.)', 'An error: none.', 'Hello.']) {
      expect(isNoReplyLine(line), line).toBe(false);
    }
  });
});

describe('AD-1434 useCallStatus', () => {
  it('S3 a spoken turn is heard, then thinking at 2 s, then still thinking at 10 s', () => {
    const view = mount();
    expect(view.kind()).toBe('listening');
    view.begin('hello');
    expect(view.kind()).toBe('heard');
    pass(1999);
    expect(view.kind()).toBe('heard');
    pass(1);
    expect(view.kind()).toBe('thinking');
    pass(7999);
    expect(view.kind()).toBe('thinking');
    pass(1);
    expect(view.kind()).toBe('still_thinking');
  });

  it('S4 a typed turn goes straight to thinking', () => {
    const view = mount();
    view.begin(null);
    expect(view.kind()).toBe('thinking');
    pass(10000);
    expect(view.kind()).toBe('still_thinking');
  });

  it('S5 a reply ends the pending timers, and listening returns after its own 2 s', () => {
    const view = mount();
    const id = view.begin('hello');
    pass(1000);
    view.settle(id, true);
    expect(view.kind()).toBe('idle');
    pass(1999);
    expect(view.kind()).toBe('idle');
    pass(1);
    expect(view.kind()).toBe('listening');
    pass(20000);
    expect(view.kind()).toBe('listening');
    expect(vi.getTimerCount()).toBe(0);
  });

  it('S6 a failed turn stays until the next one, and a late end of the old turn changes nothing', () => {
    const view = mount();
    const first = view.begin('one');
    view.settle(first, false);
    expect(view.kind()).toBe('failed');
    expect(vi.getTimerCount()).toBe(0);
    pass(60000);
    expect(view.kind()).toBe('failed');
    view.begin('two');
    expect(view.kind()).toBe('heard');
    act(() => { view.result.current.settleTurn(first, false); });
    expect(view.kind()).toBe('heard');
  });

  it('S7 leaving the call drops the turn and its timers, and returning does not bring it back', () => {
    const view = mount();
    view.begin('hello');
    expect(vi.getTimerCount()).toBe(2);
    view.rerender({ ...BUSY, inCall: false });
    expect(view.kind()).toBe('idle');
    expect(vi.getTimerCount()).toBe(0);
    view.rerender(BUSY);
    expect(view.kind()).toBe('idle');
    view.rerender(LIVE);
    expect(view.kind()).toBe('listening');
  });

  it('S8 a reply cut off is listening at once, not after the 2 s', () => {
    const view = mount();
    const id = view.begin('hello');
    view.settle(id, true);
    view.rerender({ ...LIVE, speaking: true });
    expect(view.kind()).toBe('speaking');
    view.rerender(LIVE);
    expect(view.kind()).toBe('listening');
  });

  it('S9 a reply heard before its request ends is never called a failure', () => {
    const view = mount();
    const id = view.begin('hello');
    view.rerender({ ...BUSY, speaking: true });
    expect(view.kind()).toBe('speaking');
    view.rerender(BUSY);
    expect(view.kind()).toBe('idle');
    view.settle(id, false);
    expect(view.kind()).toBe('listening');
  });

  it('S10 an unmount clears the timers', () => {
    const view = mount();
    view.begin('hello');
    expect(vi.getTimerCount()).toBe(2);
    view.unmount();
    expect(vi.getTimerCount()).toBe(0);
  });

  it('S11 showing another live call and coming back drops the turn and its timers', () => {
    const view = mount();
    view.begin('hello');
    expect(vi.getTimerCount()).toBe(2);
    view.rerender({ ...BUSY, threadId: 'other' });
    expect(view.kind()).toBe('idle');
    expect(vi.getTimerCount()).toBe(0);
    view.rerender(BUSY);
    expect(view.kind()).toBe('idle');
    view.rerender(LIVE);
    expect(view.kind()).toBe('listening');
  });
});
```

**T2 (new file `ui/src/components/profile/__tests__/MeetingView.callStatus.ad1434.test.tsx`):** (M1)

```tsx
/** AD-1434 (#2261): a tile draws the call status it is given: text, ring, announcement and the avatar's prop. */
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import type { Agent } from '../../../store/types';

vi.mock('@react-three/fiber', () => ({
  Canvas: ({ children }: any) => <div data-testid="canvas">{children}</div>,
  useFrame: () => {},
  useThree: (sel: any) => sel({
    camera: { position: { set: () => {} }, lookAt: () => {}, updateProjectionMatrix: () => {} },
  }),
}));
vi.mock('../../../avatars/useFleetAvatarTelemetry', () => ({ useFleetAvatarTelemetry: () => {} }));
vi.mock('../CrewVRM', () => ({
  CrewVRM: (props: any) => <div data-testid={`crew-vrm-${props.agentId}`} data-status={props.callStatus ?? 'none'} />,
}));

import { MeetingView } from '../MeetingView';

const HOST = 'a1';
const PEER = 'a2';
const LISTENING = { kind: 'listening', text: 'Listening', announcement: 'Listening' } as const;
const HEARD = { kind: 'heard', text: '\u201csecret words\u201d', announcement: 'Heard you' } as const;
const THINKING = { kind: 'thinking', text: 'Thinking\u2026', announcement: 'Thinking' } as const;
const STILL = { kind: 'still_thinking', text: 'Still thinking\u2026', announcement: 'Still thinking' } as const;
const SPEAKING = { kind: 'speaking', text: '', announcement: '' } as const;
const FAILED = { kind: 'failed', text: 'No reply came', announcement: 'No reply came' } as const;

function agent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active', confidence: 1, trust: 0.5,
    tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
  } as unknown as Agent;
}

/** `vrm`: whether GET /api/agent/<id>/profile (MeetingView's AvatarSlot) names an avatar file. */
function seed(participants: string[], vrm: boolean): void {
  const thread: AD791aChatThreadView = {
    id: 't1', title: 'Call', participants, created_at: 0, last_active_at: 0, metadata: { meeting_active: true },
  };
  useStore.setState({
    agents: new Map([[HOST, agent(HOST, 'Host')], [PEER, agent(PEER, 'Peer')]]),
    chatThreads: new Map([['t1', thread]]),
  });
  vi.stubGlobal('fetch', vi.fn(async () => ({
    ok: true, status: 200, json: async () => (vrm ? { appearance: { vrm_url: 'Host.vrm' } } : {}),
  })));
}

const slot = (id = HOST): HTMLElement => screen.getByTestId(`avatar-slot-${id}`);
const box = (id = HOST): HTMLElement => slot(id).querySelector('[data-dim]') as HTMLElement;
const line = (): HTMLElement => screen.getByTestId(`call-status-${HOST}`);
const words = (): string | null => screen.getByTestId(`call-status-text-${HOST}`).textContent;
const announced = (): string | null => line().firstElementChild!.textContent;

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  useStore.setState({ agents: new Map(), chatThreads: new Map() });
});

describe('AD-1434 MeetingView call status', () => {
  it('M1 the text, the ring and the avatar follow one status', async () => {
    seed(['captain', HOST], true);
    const view = render(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status: LISTENING }} />);
    const avatar = await screen.findByTestId(`crew-vrm-${HOST}`);
    expect(vi.mocked(fetch).mock.calls.map(([url]) => String(url))).toEqual([`/api/agent/${HOST}/profile`]);
    for (const [status, ring] of [
      [LISTENING, ''], [HEARD, ''], [THINKING, 'meetingThinkingPulse'], [STILL, 'meetingThinkingPulse'],
      [SPEAKING, 'meetingSpeakingPulse'], [FAILED, ''],
    ] as const) {
      view.rerender(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status }} />);
      expect(words(), status.kind).toBe(status.text);
      expect(slot().getAttribute('data-call-status'), status.kind).toBe(status.kind);
      expect(avatar.getAttribute('data-status'), status.kind).toBe(status.kind);
      expect(slot().getAttribute('data-speaking'), status.kind).toBe(String(status.kind === 'speaking'));
      if (ring === '') expect(box().style.animation, status.kind).toBe('');
      else expect(box().style.animation, status.kind).toContain(ring);
      expect(box().style.outline.includes('dashed'), status.kind).toBe(ring === 'meetingThinkingPulse');
    }
  });

  it('M2 a member with no 3D avatar gets the same text and ring', async () => {
    seed(['captain', HOST], false);
    render(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status: THINKING }} />);
    expect(screen.queryByTestId(`crew-vrm-${HOST}`)).toBeNull();
    expect(words()).toBe('Thinking\u2026');
    expect(box().style.outline).toContain('dashed');
    expect(box().style.animation).toContain('meetingThinkingPulse');
  });

  it('M3 reduced motion keeps the text and the outline, and stops the pulse and the avatar cue', async () => {
    seed(['captain', HOST], true);
    vi.stubGlobal('matchMedia', () => ({
      matches: true, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {},
    }));
    render(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status: THINKING }} />);
    const avatar = await screen.findByTestId(`crew-vrm-${HOST}`);
    expect(words()).toBe('Thinking\u2026');
    expect(box().style.outline).toContain('dashed');
    expect(box().style.animation).toBe('');
    expect(avatar.getAttribute('data-status')).toBe('none');
  });

  it('M4 a status is announced once, politely, and without the Captain\'s words', () => {
    seed(['captain', HOST], false);
    const view = render(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status: HEARD }} />);
    expect(line().getAttribute('role')).toBe('status');
    expect(announced()).toBe('Host: Heard you');
    expect(screen.getByTestId(`call-status-text-${HOST}`).getAttribute('aria-hidden')).toBe('true');
    const changes = new MutationObserver(() => {});
    changes.observe(line(), { childList: true, characterData: true, subtree: true });
    view.rerender(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status: { ...HEARD } }} />);
    expect(changes.takeRecords()).toHaveLength(0);
    view.rerender(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status: THINKING }} />);
    expect(changes.takeRecords().length).toBeGreaterThan(0);
    expect(announced()).toBe('Host: Thinking');
    view.rerender(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status: SPEAKING }} />);
    expect(announced()).toBe('');
    changes.disconnect();
  });

  it('M5 a group tile shows only who speaks, with no status line and no extra height', () => {
    seed(['captain', HOST, PEER], false);
    const view = render(<MeetingView threadId="t1" speakingAgentId={PEER} />);
    expect(slot(HOST).getAttribute('data-call-status')).toBe('idle');
    expect(slot(PEER).getAttribute('data-call-status')).toBe('speaking');
    expect(screen.queryByTestId(`call-status-${HOST}`)).toBeNull();
    expect(screen.queryByTestId(`call-status-${PEER}`)).toBeNull();
    expect(slot(HOST).style.height).toBe('160px');
    view.rerender(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status: LISTENING }} />);
    expect(slot(HOST).style.height).toBe('190px');
    expect(slot(PEER).style.height).toBe('160px');
  });
});
```

**T3 (new file `ui/src/components/profile/__tests__/CrewVRM.callStatus.ad1434.test.tsx`):** (M1)

```tsx
/** AD-1434 (#2261): the avatar's head and eye cues. The loader and the render loop are replaced, as in
 *  CrewVRM.mouthClock.bf931.test.tsx: a case hands the component a small model and steps its frames on a fake clock. */
import { act, cleanup, render } from '@testing-library/react';
import * as THREE from 'three';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const doubles = vi.hoisted(() => ({
  frames: [] as Array<(state: unknown, delta: number) => void>,
  loads: [] as Array<(gltf: unknown) => void>,
  speech: new Set<(event: any) => void>(),
}));

vi.mock('@react-three/fiber', () => ({
  useFrame: (callback: (state: unknown, delta: number) => void) => { doubles.frames.push(callback); },
}));
vi.mock('three/examples/jsm/loaders/GLTFLoader.js', () => ({
  GLTFLoader: class {
    register(): this { return this; }
    load(_url: string, success: (gltf: unknown) => void): void { doubles.loads.push(success); }
  },
}));
vi.mock('../../../audio/voice', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../../audio/voice')>()),
  onSpeechEvent: (listener: (event: any) => void) => {
    doubles.speech.add(listener);
    return () => { doubles.speech.delete(listener); };
  },
  getActiveAudioTimeMs: () => null,
}));

import type { CallStatusKind } from '../callStatus';
import { easeCue, headCueTarget, restCue } from '../callStatusCues';
import { CrewVRM } from '../CrewVRM';

const AGENT = 'cue-agent';
const MORPHS = ['Fcl_MTH_A', 'Fcl_MTH_I', 'Fcl_MTH_U', 'Fcl_MTH_E', 'Fcl_MTH_O', 'Fcl_ALL_Sorrow'];
const SIGNALS = { trust_delta: 0, load: 0, working_state: 'idle', tier3_alert: false } as const;
const FRAME_MS = 50;

let clock = 0;

/** The look on a rig whose eyes are expressions, as three-vrm 3.5.2 applies it (three-vrm-core.module.js:2553-2569,
 *  :2689-2697, :2839-2846): a written angle is applied once, at the next update. Vertical only, without a range map. */
class LookAt {
  writes = 0;
  private y = 0;
  private p = 0;
  private dirty = false;
  get yaw(): number { return this.y; }
  set yaw(value: number) { this.writes += 1; this.dirty = true; this.y = value; }
  get pitch(): number { return this.p; }
  set pitch(value: number) { this.writes += 1; this.dirty = true; this.p = value; }
  update(weights: Map<string, number>): void {
    if (!this.dirty) return;
    this.dirty = false;
    weights.set('lookUp', Math.max(0, -this.p) / 90);
    weights.set('lookDown', Math.max(0, this.p) / 90);
  }
}

/** `load`: the signal that makes CrewVRM raise the lookUp expression when it is above 0.5. */
async function mountAvatar(metaVersion: '0' | '1', status?: CallStatusKind, load = 0) {
  doubles.frames.length = 0;
  doubles.loads.length = 0;
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.2, 0.2), new THREE.MeshBasicMaterial());
  mesh.morphTargetDictionary = Object.fromEntries(MORPHS.map((name, index) => [name, index]));
  mesh.morphTargetInfluences = MORPHS.map(() => 0);
  const head = new THREE.Object3D();
  const lookAt = new LookAt();
  const scene = new THREE.Group();
  scene.add(mesh);
  const weights = new Map<string, number>();
  const vrm = {
    scene, lookAt, meta: { metaVersion },
    expressionManager: { expressions: [], setValue: (name: string, weight: number) => { weights.set(name, weight); } },
    update: () => { lookAt.update(weights); },
    humanoid: { getNormalizedBoneNode: (name: string) => (name === 'head' ? head : null) },
  };
  const element = (callStatus?: CallStatusKind) => (
    <CrewVRM
      agentId={AGENT} vrmUrl="/avatars/test.vrm" expressionOverrides={{}} signals={{ ...SIGNALS, load } as any}
      onLoadError={vi.fn()} restingExpression="focused" callStatus={callStatus}
    />
  );
  const view = render(element(status));
  expect(doubles.loads, 'premise: the model was asked for').toHaveLength(1);
  await act(async () => { doubles.loads[0]!({ scene, userData: { vrm } }); });
  return { ...view, head, lookAt, mesh, weights, setStatus: (next?: CallStatusKind) => view.rerender(element(next)) };
}

/** Steps `count` frames of `frameMs`; `each` runs after every one. */
function step(count: number, each: () => void = () => {}, frameMs = FRAME_MS): void {
  for (let i = 0; i < count; i += 1) {
    clock += frameMs;
    doubles.frames[doubles.frames.length - 1]!({}, frameMs / 1000);
    each();
  }
}

/** The head's pitch and yaw without the idle movement CrewVRM adds. */
const cuePitch = (head: THREE.Object3D): number => head.rotation.x - Math.sin((clock / 1000) * 1.4) * 0.015;
const cueYaw = (head: THREE.Object3D): number => head.rotation.y - Math.sin((clock / 1000) * 0.6) * 0.03;

beforeEach(() => {
  clock = 1000;
  vi.stubGlobal('performance', { now: () => clock, measure: vi.fn(), getEntriesByName: () => [], clearMeasures: vi.fn() });
  vi.stubGlobal('fetch', vi.fn(async () => Response.json({ clips: [] })));
  vi.spyOn(console, 'log').mockImplementation(() => {});
  vi.spyOn(console, 'warn').mockImplementation(() => {});
});

afterEach(() => {
  cleanup();
  doubles.speech.clear();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('AD-1434 the call-status cues', () => {
  it('V1 each status has its pose', () => {
    const at = (kind: CallStatusKind | undefined, age: number) => headCueTarget(kind, age, restCue());
    for (const kind of [undefined, 'idle', 'speaking', 'failed'] as const) {
      for (const age of [0, 0.4, 5.4]) expect(at(kind, age), `${kind} at ${age}`).toEqual(restCue());
    }
    expect(at('heard', 0.4).pitch).toBeCloseTo(0.2, 5);
    expect(at('heard', 1)).toEqual(restCue());
    expect(at('listening', 1)).toEqual({ ...restCue(), roll: 0.07 });
    expect(at('listening', 5.4).pitch).toBeCloseTo(0.07, 5);
    const aside = at('thinking', 1);
    expect(aside.eyeYaw).toBeGreaterThan(0);
    expect(aside.eyePitch, 'up').toBeLessThan(0);
    expect(aside.yaw).toBeGreaterThan(0);
    expect(at('thinking', 4)).toEqual(aside);
    expect(at('still_thinking', 1)).toEqual(aside);
    expect(at('still_thinking', 4), 'looks back at the Captain').toEqual(restCue());
    expect(at('still_thinking', 6)).toEqual(aside);
    const eased = restCue();
    easeCue(eased, aside, 0.05);
    expect(eased.eyeYaw).toBeGreaterThan(0);
    expect(eased.eyeYaw).toBeLessThan(aside.eyeYaw);
  });

  it('V2 heard nods down once, on a VRM 1 and on a VRM 0 model', async () => {
    for (const [metaVersion, down] of [['1', 1], ['0', -1]] as const) {
      const avatar = await mountAvatar(metaVersion, 'heard');
      const samples: number[] = [];
      step(20, () => { samples.push(down * cuePitch(avatar.head)); });
      expect(Math.max(...samples), `VRM ${metaVersion}`).toBeGreaterThan(0.08);
      expect(Math.min(...samples), `VRM ${metaVersion}`).toBeGreaterThan(-0.001);
      step(20);
      expect(Math.abs(cuePitch(avatar.head)), `VRM ${metaVersion} rests`).toBeLessThan(0.001);
      avatar.unmount();
    }
  });

  it('V3 thinking turns the head and the eyes aside, and the cue leaves with the status', async () => {
    for (const [metaVersion, facing] of [['1', 1], ['0', -1]] as const) {
      const avatar = await mountAvatar(metaVersion, 'thinking');
      step(20);
      expect(cueYaw(avatar.head), metaVersion).toBeCloseTo(0.1, 3);
      expect(avatar.head.rotation.z, metaVersion).toBeCloseTo(facing * 0.04, 3);
      expect(avatar.lookAt.yaw, metaVersion).toBeCloseTo(45, 1);
      expect(avatar.lookAt.pitch, metaVersion).toBeCloseTo(-35, 1);
      avatar.setStatus(undefined);
      step(30);
      expect(cueYaw(avatar.head), metaVersion).toBeCloseTo(0, 3);
      expect(avatar.lookAt.yaw, metaVersion).toBeCloseTo(0, 1);
      const writes = avatar.lookAt.writes;
      step(5);
      expect(avatar.lookAt.writes, `${metaVersion}: at rest nothing is written`).toBe(writes);
      avatar.unmount();
    }
  });

  it('V4 without a status the eyes are never written and the head only sways', async () => {
    const avatar = await mountAvatar('1');
    step(20, () => {
      expect(cuePitch(avatar.head)).toBeCloseTo(0, 6);
      expect(cueYaw(avatar.head)).toBeCloseTo(0, 6);
    });
    expect(avatar.lookAt.writes).toBe(0);
  });

  it('V5 the mouth moves the same with and without a cue, and the resting expression keeps its weight', async () => {
    const run = async (status?: CallStatusKind): Promise<number[][]> => {
      clock = 1000;
      const avatar = await mountAvatar('1', status);
      expect(doubles.speech.size, 'premise: the avatar listens for speech').toBeGreaterThan(0);
      act(() => {
        for (const listener of [...doubles.speech]) {
          listener({ type: 'start', agent_id: AGENT, utterance: { text: 'Okay, ready when you are.', rate: 1 } });
        }
      });
      const samples: number[][] = [];
      step(20, () => { samples.push([...avatar.mesh.morphTargetInfluences!]); });
      avatar.unmount();
      return samples;
    };
    const plain = await run();
    const cued = await run('thinking');
    expect(cued).toEqual(plain);
    expect(plain.some((weights) => weights.slice(0, 5).some((weight) => weight > 0)), 'premise: it spoke').toBe(true);
    expect(cued.every((weights) => weights[5] === 1)).toBe(true);
  });

  it('V6 eyes at rest leave the look to the signals, and one long frame still brings them back', async () => {
    for (const kind of [undefined, 'idle', 'speaking', 'listening'] as const) {
      const resting = await mountAvatar('1', kind, 1);
      step(5);
      expect(resting.weights.get('lookUp'), `${kind}: the load signal's look`).toBe(0.3);
      expect(resting.lookAt.writes, `${kind}: nothing is written`).toBe(0);
      resting.unmount();
    }
    const avatar = await mountAvatar('1', 'thinking', 1);
    step(20);
    expect(avatar.weights.get('lookUp'), 'the cue has the eyes while it moves them').toBeGreaterThan(0.3);
    avatar.setStatus('idle');
    step(1, undefined, 5000); // a page in the background draws no frame, so the next one is long
    expect(avatar.lookAt.yaw).toBeCloseTo(0, 5);
    expect(avatar.lookAt.pitch).toBeCloseTo(0, 5);
    step(2);
    expect(avatar.weights.get('lookUp'), 'and the signal has them back').toBe(0.3);
  });
});
```

**T4 (new file `ui/src/components/profile/__tests__/ProfileChatTab.callStatus.ad1434.test.tsx`):** (M1)

```tsx
/** AD-1434 (#2261): the call status across the seam. Real ProfileChatTab, conversation controller and MeetingView;
 *  doubles at the edges only: the network, the speech-to-text and voice-activity taps, speech output, and the avatar,
 *  which shows the status it is given. The harness is ProfileChatTab.bf1088.test.tsx's. */
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const hardware = vi.hoisted(() => ({
  transcripts: new Set<(text: string) => void>(),
  speech: new Set<(event: any) => void>(),
}));

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: vi.fn(),
  stopSpeaking: vi.fn(),
  stripMarkdownForSpeech: (text: string) => text,
  onSpeechEvent: (listener: (event: any) => void) => {
    hardware.speech.add(listener);
    return () => { hardware.speech.delete(listener); };
  },
  prewarmTts: vi.fn(),
}));
vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true, startListening: vi.fn(), stopListening: vi.fn(),
}));
vi.mock('../../../audio/transformersStt', () => ({
  armTransformersStt: () => () => {},
  disarmTransformersStt: () => {},
  onTransformersTranscript: (fn: (text: string) => void) => {
    hardware.transcripts.add(fn);
    return () => { hardware.transcripts.delete(fn); };
  },
  onTransformersTranscribing: () => () => {},
  onTransformersProgress: () => () => {},
}));
vi.mock('../../../audio/voiceActivity', () => ({ subscribePcm: () => () => {} }));
vi.mock('../../../audio/useMeetingVoice', () => ({
  useMeetingVoice: () => ({ speakReplies: vi.fn(), speakingAgentId: null }),
}));
vi.mock('../../../hooks/useCameraStream', () => ({
  startCameraStream: vi.fn(async () => undefined),
  stopCameraStream: vi.fn(async () => undefined),
  getCameraStream: () => null,
}));
vi.mock('@react-three/fiber', () => ({
  Canvas: ({ children }: any) => <div>{children}</div>,
  useFrame: () => {},
  useThree: (sel: any) => sel({
    camera: { position: { set: () => {} }, lookAt: () => {}, updateProjectionMatrix: () => {} },
  }),
}));
vi.mock('../../../avatars/useFleetAvatarTelemetry', () => ({ useFleetAvatarTelemetry: () => {} }));
vi.mock('../CrewVRM', () => ({
  CrewVRM: (props: any) => <div data-testid={`crew-vrm-${props.agentId}`} data-status={props.callStatus ?? 'none'} />,
}));
vi.mock('../../workspace/WorkspaceFilesRail', () => ({ WorkspaceFilesRail: () => <aside /> }));

import { ProfileChatTab } from '../ProfileChatTab';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import type { Agent } from '../../../store/types';
import { getConversationState, _resetConversationControllerForTests } from '../../../audio/conversationController';
import { startListening } from '../../../audio/speechInput';
import { publishSpeechMicStatus } from '../../../audio/speechMicDevice';
import {
  setTransformersSttStatus, _resetTransformersSttStatus, type TransformersSttStatus,
} from '../../../audio/transformersSttStatus';
import { _resetForTests as resetMicArbiter } from '../../../audio/speechRecognitionArbiter';

const HOST = 'audio-host';
const PEER = 'audio-peer';
const CHAT = `/api/agent/${HOST}/chat`;

interface Held {
  resolve: (value: Response) => void;
  reject: (reason: Error) => void;
}
/** One entry per Captain turn posted, in order; a case answers each. */
let held: Held[] = [];
/** Requests section 4 of the contract does not name, as `METHOD url`. */
let unmatched: string[] = [];
/** The status the real speech-to-text module publishes once its worker has loaded. */
const STT_READY: TransformersSttStatus = { state: 'ready', model: 'test/model' };

function response(body: unknown, status = 200): Response {
  return { ok: status < 400, status, json: () => Promise.resolve(body) } as Response;
}

function hold(): Promise<Response> {
  return new Promise<Response>((resolve, reject) => { held.push({ resolve, reject }); });
}

function installNetwork(): void {
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const request = `${init?.method ?? 'GET'} ${String(input)}`;
    if (request === 'GET /api/voice/health') {
      return Promise.resolve(response({ primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true }));
    }
    if (request === 'GET /api/config') return Promise.resolve(response({}));
    if (request === 'GET /api/threads/dm') return Promise.resolve(response({ detail: 'not found' }, 404));
    if (request === `GET /api/agent/${HOST}/chat/history`) return Promise.resolve(response({ memories: [] }));
    if (request === `GET /api/agent/${HOST}/profile` || request === `GET /api/agent/${PEER}/profile`) {
      return Promise.resolve(response({
        voiceProfile: { voice_name: 'test', pitch: 1, rate: 1, volume: 1 }, appearance: { vrm_url: 'Host.vrm' },
      }));
    }
    if (request === 'GET /api/threads/dm/messages?limit=200') {
      return Promise.resolve(response({ thread_id: 'dm', messages: [] }));
    }
    if (request === 'POST /api/threads/dm/messages') return hold();
    if (request === `POST ${CHAT}`) {
      const body = JSON.parse(String(init?.body ?? '{}')) as { system_trigger?: boolean };
      return body.system_trigger ? Promise.resolve(response({ response: 'Greeting.' })) : hold();
    }
    unmatched.push(request);
    return Promise.resolve(response({}));
  }));
}

function posts(url: string): Array<Record<string, unknown>> {
  return vi.mocked(global.fetch).mock.calls
    .filter(([input, init]) => String(input) === url && init?.method === 'POST')
    .map(([, init]) => JSON.parse(String(init?.body ?? '{}')) as Record<string, unknown>)
    .filter((body) => body.system_trigger !== true);
}

const said = (): unknown[] => posts(CHAT).map((body) => body.message);

function agent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active', confidence: 1, trust: 0.5,
    tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
  } as unknown as Agent;
}

function setMeeting(active: boolean): void {
  const current = useStore.getState().chatThreads.get('dm')!;
  useStore.getState().setChatThread({ ...current, metadata: { ...(current.metadata ?? {}), meeting_active: active } });
}

async function flush(): Promise<void> {
  for (let i = 0; i < 60; i += 1) await Promise.resolve();
}
async function settleUp(run: () => void): Promise<void> {
  await act(async () => { run(); await flush(); });
}
async function advance(ms: number): Promise<void> {
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
}
async function captainSays(text: string): Promise<void> {
  await settleUp(() => { for (const listener of [...hardware.transcripts]) listener(text); });
}
async function answer(index: number, value: Response): Promise<void> {
  await settleUp(() => { held[index]!.resolve(value); });
}
async function speech(type: 'start' | 'end', agentId?: string): Promise<void> {
  await settleUp(() => {
    for (const listener of [...hardware.speech]) listener({ type, agent_id: agentId, utterance: { text: 'x', rate: 1 } });
  });
}

const slot = (): HTMLElement => screen.getByTestId(`avatar-slot-${HOST}`);

/** The tile and the avatar show the same status, and the tile these words. */
function expectStatus(kind: string, words: string): void {
  expect(slot().getAttribute('data-call-status')).toBe(kind);
  expect(screen.getByTestId(`crew-vrm-${HOST}`).getAttribute('data-status')).toBe(kind);
  expect(screen.getByTestId(`call-status-text-${HOST}`).textContent).toBe(words);
}

/** A live call with its open mic listening, or in press-to-talk. Every request a case leaves unanswered is answered at
 *  the end, and then none may have been one the fixture does not know. */
async function inCall(
  participants: string[], body: () => Promise<void>, micMode: 'conversation' | 'ptt' = 'conversation',
): Promise<void> {
  const thread: AD791aChatThreadView = {
    id: 'dm', title: 'dm', participants, created_at: 1, last_active_at: 1,
    metadata: { ...(participants.length === 2 ? { is_default: true } : {}), meeting_active: true },
  };
  localStorage.setItem(`hxi_chat_tts_${HOST}`, '0');
  localStorage.setItem(`hxi_chat_mic_mode_${HOST}`, micMode);
  useStore.setState({
    activeProfileAgent: HOST, activeProfileThreadId: null,
    agents: new Map([[HOST, agent(HOST, 'Host')], [PEER, agent(PEER, 'Peer')]]),
    agentConversations: new Map(), threadIdByAgent: new Map([[HOST, 'dm']]),
    chatThreads: new Map([['dm', thread]]), threadMessages: new Map([['dm', []]]),
    callAudioEnabled: true, meetingChatVisible: true, typingAgent: null, voiceEnabled: false,
  });
  try {
    await act(async () => { render(<ProfileChatTab agentId={HOST} threadId="dm" />); await flush(); });
    if (micMode === 'conversation') await waitFor(() => expect(getConversationState()).toBe('listening'));
    await waitFor(() => expect(screen.getByTestId(`crew-vrm-${HOST}`)).toBeTruthy());
    await body();
  } finally {
    await settleUp(() => { for (const request of held) request.resolve(response({ response: 'Late.' })); });
  }
  expect(unmatched, 'every request is one the contract names').toEqual([]);
}
const ONE_TO_ONE = ['captain', HOST];

beforeEach(() => {
  held = [];
  unmatched = [];
  hardware.transcripts.clear();
  hardware.speech.clear();
  resetMicArbiter();
  _resetConversationControllerForTests();
  localStorage.clear();
  installNetwork();
  publishSpeechMicStatus({ state: 'open', label: 'Mic', missingChoice: null });
  setTransformersSttStatus(STT_READY);
  if (!(Element.prototype as unknown as { scrollIntoView?: unknown }).scrollIntoView) {
    Object.defineProperty(Element.prototype, 'scrollIntoView', { configurable: true, value: vi.fn() });
  }
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  cleanup();
  _resetConversationControllerForTests();
  resetMicArbiter();
  _resetTransformersSttStatus();
  publishSpeechMicStatus({ state: 'off' });
  vi.useRealTimers();
  vi.unstubAllGlobals();
  localStorage.clear();
  useStore.setState({
    activeProfileAgent: null, agents: new Map(), agentConversations: new Map(), threadIdByAgent: new Map(),
    chatThreads: new Map(), threadMessages: new Map(), typingAgent: null,
  });
});

describe('AD-1434 the call status in a 1:1 call', () => {
  it('P1 a spoken turn is heard, thinking, still thinking, spoken, then listening', async () => {
    await inCall(ONE_TO_ONE, async () => {
      expectStatus('listening', 'Listening');
      await captainSays('one');
      expect(said()).toEqual(['one']);
      expectStatus('heard', '\u201cone\u201d');
      await advance(2100);
      expectStatus('thinking', 'Thinking\u2026');
      await advance(8000);
      expectStatus('still_thinking', 'Still thinking\u2026');
      await answer(0, response({ response: 'First answer.' }));
      expectStatus('idle', '');
      await speech('start', HOST);
      expectStatus('speaking', '');
      expect(slot().getAttribute('data-speaking')).toBe('true');
      await speech('end', HOST);
      expectStatus('listening', 'Listening');
    });
  });

  it('P2 a reply in parentheses that is a reply is not a failure', async () => {
    await inCall(ONE_TO_ONE, async () => {
      await captainSays('one');
      expect(said()).toEqual(['one']);
      await answer(0, response({ response: '(smiles) Hello.' }));
      expectStatus('idle', '');
      await advance(2100);
      expectStatus('listening', 'Listening');
    });
  });

  it.each([
    ['network', null],
    ['refusal', response({ detail: 'crew_scope_token_unavailable' }, 403)],
    ['empty', response({ response: '' })],
    ['blank', response({ response: ' \n ' })],
    ['placeholder', response({ response: '(no reply \u2014 agent did not respond to intent)' })],
  ] as Array<[string, Response | null]>)('P3-%s a failed turn says so until the next one', async (_id, value) => {
    await inCall(ONE_TO_ONE, async () => {
      await captainSays('one');
      expect(said()).toEqual(['one']);
      if (value === null) await settleUp(() => { held[0]!.reject(new TypeError('network')); });
      else await answer(0, value);
      expectStatus('failed', 'No reply came');
      await captainSays('two');
      expect(said()).toEqual(['one', 'two']);
      expectStatus('heard', '\u201ctwo\u201d');
    });
  });

  it('P4 held speech keeps its line while she thinks, and is heard when it is sent', async () => {
    await inCall(ONE_TO_ONE, async () => {
      await captainSays('one');
      await advance(2100);
      await captainSays('two');
      expect(said()).toEqual(['one']);
      expect(screen.getByTestId('bf1088-held-utterance').textContent).toContain('"two"');
      expectStatus('thinking', 'Thinking\u2026');
      await answer(0, response({ response: 'First answer.' }));
      for (let i = 0; i < 40 && said().length < 2; i += 1) await advance(250);
      expect(said()).toEqual(['one', 'two']);
      expectStatus('heard', '\u201ctwo\u201d');
      expect(screen.queryByTestId('bf1088-held-utterance')).toBeNull();
    });
  });

  it('P5 leaving the call drops the status, and coming back does not claim the old turn', async () => {
    await inCall(ONE_TO_ONE, async () => {
      await captainSays('one');
      expect(said()).toEqual(['one']);
      expectStatus('heard', '\u201cone\u201d');
      await settleUp(() => { setMeeting(false); });
      expect(screen.queryByTestId(`avatar-slot-${HOST}`)).toBeNull();
      await settleUp(() => { setMeeting(true); });
      await waitFor(() => expect(screen.getByTestId(`crew-vrm-${HOST}`)).toBeTruthy());
      expectStatus('idle', '');
      await answer(0, response({ response: 'First answer.' }));
      await waitFor(() => expect(getConversationState()).toBe('listening'));
      expectStatus('listening', 'Listening');
    });
  });

  it('P6 a typed message goes straight to thinking', async () => {
    await inCall(ONE_TO_ONE, async () => {
      const input = screen.getByPlaceholderText('Message...');
      await settleUp(() => { fireEvent.change(input, { target: { value: 'typed' } }); });
      await settleUp(() => { fireEvent.keyDown(input, { key: 'Enter' }); });
      expect(said()).toEqual(['typed']);
      expectStatus('thinking', 'Thinking\u2026');
    });
  });

  it('P7 speech that names nobody is neither her voice nor listening', async () => {
    await inCall(ONE_TO_ONE, async () => {
      expectStatus('listening', 'Listening');
      await speech('start');
      expectStatus('idle', '');
      await speech('end');
      expectStatus('listening', 'Listening');
    });
  });

  it('P8 it does not say listening while the microphone is not open', async () => {
    await inCall(ONE_TO_ONE, async () => {
      expectStatus('listening', 'Listening');
      await settleUp(() => { publishSpeechMicStatus({ state: 'off' }); });
      expectStatus('idle', '');
    });
  });

  it('P9 a group call keeps its thinking line and claims nothing on a tile', async () => {
    await inCall(['captain', HOST, PEER], async () => {
      await captainSays('one');
      expect(posts('/api/threads/dm/messages').map((body) => body.body)).toEqual(['one']);
      expect(slot().getAttribute('data-call-status')).toBe('idle');
      expect(screen.queryByTestId(`call-status-${HOST}`)).toBeNull();
      expect(screen.getByTestId('typing-indicator').getAttribute('aria-label')).toBe('The crew is thinking');
      expect(screen.getByTestId(`crew-vrm-${HOST}`).getAttribute('data-status'), 'a rest pose (V6)').toBe('idle');
    });
  });

  it('P10 it does not say listening while the open mic has lost its capture', async () => {
    await inCall(ONE_TO_ONE, async () => {
      expectStatus('listening', 'Listening');
      for (const lost of [
        { state: 'idle' }, { state: 'error', model: 'test/model', failure: 'worker-failed' },
      ] as const) {
        await settleUp(() => { setTransformersSttStatus(lost); });
        expect(getConversationState(), 'premise: the open mic is still armed').toBe('listening');
        expectStatus('idle', '');
        await settleUp(() => { setTransformersSttStatus(STT_READY); });
        expectStatus('listening', 'Listening');
      }
    });
  });

  it('P11 a press-to-talk does not say listening, and its recognized words are heard', async () => {
    await inCall(ONE_TO_ONE, async () => {
      expectStatus('idle', '');
      await settleUp(() => { fireEvent.click(screen.getByLabelText('Voice input')); });
      expect(screen.getByLabelText('Stop listening'), 'premise: the press is pending').toBeTruthy();
      expectStatus('idle', '');
      await settleUp(() => { vi.mocked(startListening).mock.lastCall![0]('one'); });
      await advance(150);
      expect(said()).toEqual(['one']);
      expectStatus('heard', '\u201cone\u201d');
    }, 'ptt');
  });
});
```

If P9's `aria-label` differs on the base run (the generic beat's callsign is set in `sendText`'s group path), take the string that run prints and report it; change nothing else.

## 5. Enumeration

| What | Search | Result |
|---|---|---|
| Mounts of `MeetingView` | `rg -n "<MeetingView" ui/src/components/profile/ProfileChatTab.tsx` | one, `:2959` |
| Tests that render the real `MeetingView` or `CrewVRM` | `rg -l "from '.*(/CrewVRM\|/MeetingView)'" ui/src -g "*.test.tsx"` | `lipSyncTrack.crewVRM`, `MeetingView.captain`, `.reducedMotion`, `.speaking`, `MeetingView`, `CrewVRM.expressionResting`, `CrewVRM.mouthClock.bf931`, `CrewVRM.realAudioFallback` |
| Callers of `sendText` | `rg -n "sendText\b" ui/src/components/profile/ProfileChatTab.tsx` | `:2787` (typed), `:3027` (a choice card), `:3408` and `:3462` (press-to-talk), `sendTextRef` at `:2531` (open mic) |
| Writer of `ttsActive` true | `rg -n "setTtsActive\(true\)"` in the same file | one, `:796` |
| Ends of a 1:1 turn | read `sendText` `:2288-2458` | throw, refusal return, system note, reply; all leave through the `finally` at `:2455`. The turn begins as the first statement of that `try` (`:2298`), after the two store publications of `:2288-2296`, so a throw there leaves no turn |
| What ends or replaces a turn | `useCallStatus` | settlement, this agent's speech, the next turn, a change of the call or its thread, unmount |
| Mounts of `ProfileChatTab` | Grep `<ProfileChatTab` in `ui/src`, tests left out | `AgentProfilePanel.tsx:875`, `CompactApp.tsx:253`, `MobileShell.tsx:261`; none has a `key`, so the hook's thread is what tells two calls apart |

A choice card's answer counts as typed.

## 6. Mutation table

Each `old` is one line and occurs once in its file at stage `final`. "Killed by" lists cases that must fail; others may fail too.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | CS | `  if (!inputs.inCall) return CALL_IDLE;` | `  if (false) return CALL_IDLE;` | S1 |
| 2 | CS | `  if (inputs.speaking) return CALL_SPEAKING;` | `  if (false) return CALL_SPEAKING;` | S1, P1 |
| 3 | CS | `    if (turn.spoken) return CALL_IDLE;` | (none) | S1, S9 |
| 4 | CS | `    if (elapsedMs >= STILL_THINKING_MS) return STILL_THINKING;` | (none) | S1, S3, P1 |
| 5 | CS | `    if (turn.words !== null && elapsedMs < HEARD_MS) {` | `    if (turn.words !== null) {` | S1, S3, P1 |
| 6 | CS | `  if (turn !== null && turn.phase === 'failed') return FAILED;` | (none) | S1, S6, P3 ×5 |
| 7 | CS | `  if (inputs.sending) return CALL_IDLE;` | (none) | S1, S7, P5 |
| 8 | CS | `  if (turn !== null && elapsedMs < REPLY_VOICE_MS) return CALL_IDLE;` | (none) | S1, S5, P1, P2 |
| 9 | CS | `  return inputs.micHears ? LISTENING : CALL_IDLE;` | `  return LISTENING;` | S1, P7, P8, P10, P11 |
| 10 | CS | `    return () => { for (const timer of timers) clearTimeout(timer); };` | (none) | S5, S7, S10 |
| 11 | CS | `  useEffect(() => () => setTurn(null), [call]);` | (none) | S7, S11, P5 |
| 12 | CS | `      if (current === null \|\| current.id !== id) return current;` | `      if (current === null) return current;` | S6 |
| 13 | CS | `      if (current.spoken) return null;` | (none) | S9 |
| 14 | CS | `  return text === '' \|\| NO_REPLY_LINE.test(text);` | `  return text === '' \|\| text.startsWith('(');` | S2, P2 |
| 15 | CC | `    out.pitch = nod(ageS, CLEAR_NOD);` | `    out.pitch = -nod(ageS, CLEAR_NOD);` | V1, V2 |
| 16 | CC | `    out.eyePitch = -35;` | `    out.eyePitch = 35;` | V1, V3 |
| 17 | CC | `  const k = 1 - Math.exp(-EASE_PER_S * deltaS);` | `  const k = 1;` | V1 |
| 18 | MV | `  if (false) return null;` | not used | – |
| 19 | MV | `            ...(reducedMotion ? {} : { animation: 'meetingThinkingPulse 3.2s ease-in-out infinite' }),` | `            animation: 'meetingThinkingPulse 3.2s ease-in-out infinite',` | M3 |
| 20 | MV | `            outline: '2px dashed rgba(240,176,96,0.75)',` | (none) | M1, M2, M3 |
| 21 | MV | `              callStatus={reducedMotion ? undefined : status.kind}` | `              callStatus={status.kind}` | M3 |
| 22 | MV | `              statusLine={callStatus !== null && callStatus.agentId === id}` | `              statusLine` | M5, P9 |
| 23 | MV | `              status={memberCallStatus(id, callStatus, speakingAgentId)}` | `              status={memberCallStatus(id, null, speakingAgentId)}` | M1, P1 |
| 24 | MV | `            aria-hidden="true"` | (none) | M4 |
| 25 | VR | `    if (vrm.lookAt && (cueAway \|\| eyesAway)) {` | `    if (vrm.lookAt) {` | V3, V4, V6 |
| 26 | VR | `      head.rotation.x = bob + speakBob + facing * cue.pitch;` | `      head.rotation.x = bob + speakBob + cue.pitch;` | V2 |
| 27 | VR | `      head.rotation.z = facing * cue.roll;` | `      head.rotation.z = cue.roll;` | V3 |
| 28 | PC | `        setTtsOwn(event.agent_id === agentId); // AD-1434` | `        setTtsOwn(true); // AD-1434` | P7 |
| 29 | PC | `    micHears: callMicOn && captureLive && !ttsActive,` | `    micHears: callMicOn && captureLive,` | P7 |
| 30 | PC | `  const sendText = useCallback(async (textArg: string, spoken = false) => {` | `  const sendText = useCallback(async (textArg: string, spoken = true) => {` | P6 |
| 31 | PC | `          if (send) void send(text, true); // AD-1434: spoken` | `          if (send) void send(text); // AD-1434: spoken` | P1 |
| 32 | PC | `      callReplied = !isNoReplyLine(reply); // AD-1434` | `      callReplied = true; // AD-1434` | P3-empty, P3-blank, P3-placeholder |
| 33 | PC | `      if (callTurn !== null) settleTurn(callTurn, callReplied); // AD-1434` | (none) | P1, P3 ×5 |
| 34 | PC | `          setCallMicOn(state !== 'inactive'); // AD-1434` | (none) | P1 |
| 35 | VR | `    const eyesAway = vrm.lookAt ? Math.abs(vrm.lookAt.yaw) + Math.abs(vrm.lookAt.pitch) > 0.01 : false;` | `    const eyesAway = false;` | V6 |
| 36 | CS | `  const call = inCall ? threadId : null;` | `  const call = inCall ? 'call' : null;` | S11 |
| 37 | CS | `  return text === '' \|\| NO_REPLY_LINE.test(text);` | `  return NO_REPLY_LINE.test(text);` | S2, P3-blank |
| 38 | PC | `  const captureLive = micStatus.state === 'open' && sttStatus.state !== 'idle' && sttStatus.state !== 'error';` | `  const captureLive = micStatus.state === 'open' && sttStatus.state !== 'error';` | P10 |
| 39 | PC | `    micHears: callMicOn && captureLive && !ttsActive,` | `    micHears: captureLive && !ttsActive,` | P11 |
| 40 | PC | `                      scheduleCapture(() => { void sendText(text, true); }, 100); // AD-1434: spoken (browser press)` | `                      scheduleCapture(() => { void sendText(text); }, 100); // AD-1434: spoken (browser press)` | P11 |

Rows 14 and 37, and rows 29 and 39, change the same line in two ways.

Skip row 18; it is a placeholder so later row numbers stay stable.

**No row for:** the local press-to-talk's `spoken` argument (PC-E15) and `callReplied = true` for a system note (PC-E8), because no case drives them; the turn's place inside the `try` (PC-E7), which only a store publication that throws would show; `setCallMicOn(false)` in the cleanup (PC-E13), which matters only when the controller's `inactive` was coalesced; the look of the pulse and the pose sizes, which the browser check judges.

If a row survives, report it to the Architect. Do not weaken a test to kill it.

## 7. Milestones

Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Two Builder delegations of this one AD.** A block's tag, M1 or M2, says tests or production; the letter below says which Builder applies it. Slice a comes first because MV-E8 passes a prop that `CrewVRM` has only from VR-E2 on, so slice b does not typecheck without it.

| Slice | Tests (M1) | Production (M2) |
|---|---|---|
| a | T1, T3 | CS, CC, VR-E1 to VR-E6 |
| b, on slice a's commit | T2, T4 | MV-E1 to MV-E12, PC-E1 to PC-E16 |

| Run | Files | Largest |
|---|---|---|
| A1 | T1, T3 | T3 |
| A2 | T2, T4 | T4 |
| B | the eight files of section 5's second row | `CrewVRM.mouthClock.bf931` |
| C | `ProfileChatTab.` + `bf1088`, `audioControl`, `bf1027`, `bf918`, `callGreeting.bf1023`, `crewScope.f9`, `voicewave` | `bf918` |
| D | `ProfileChatTab.` + `bf664`, `bf718`, `ad984b`, `groupReplyIdentity`, `issue1340.groupUnmount`, `preload.bf1029s2`, `pressStop.bf1025s2a`, `pressLease.bf1107`; `AgentProfilePanel.escape.ad1308s2` | `pressStop.bf1025s2a` |

T3 and T4 import `three` (T4 through `MeetingView`'s other imports); measure each Run A's memory first, and run its two files one at a time if it nears the cap.

| Step | Do | Oracle |
|---|---|---|
| M1a | slice a: Run B on the base; then write T1 and T3; Run A1 | B passes, with each file's `not wrapped in act` count recorded; T1 and T3 do not load, because `callStatus` and `callStatusCues` do not exist (17 cases not run) |
| M2a | slice a: CS, CC, VR; Runs A1 and B; `tsc -b` | A1's 17 cases pass (T1 11, T3 6); B as before; no type error. Nothing passes `callStatus` yet, so the app behaves as the base does |
| M1b | slice b: Runs C and D on slice a's commit; then write T2 and T4; Run A2 | C and D pass, counts recorded; all 20 cases red (T2 5, T4 15), as in section 4 |
| M2b | slice b: MV, PC; Runs A1, A2, B, C, D; `tsc -b` | all pass: 37 new cases, no existing test edited |
| Campaign | the orchestrator, on slice b's tree, section 6 | every row but 18 killed |
| M3 | tracking, section 11 | ledger check exits 0 |

**Warning lines.** Arming a call now sets one more state value (`callMicOn`), so a file in C or D that arms outside `act` may gain lines; report the change per file. In A1 and A2 no line is expected; report any.

## 8. What does not change

- `bodyState`, clips, the call camera, `CrewAvatarPopout.tsx` and `AgentProfilePanel.tsx`.
- `TypingIndicator`, `typingAgent` and the group send path.
- The held-speech and "Still listening..." lines, the open-mic arm, barge-in and echo rules.
- Lip sync, `applyExpressionsFromSignals` and AD-721d's resting expression. Rule 15 names the one overlap: a look being written on a rig whose eyes are expressions.
- Any request: none is added, removed or changed.

## 9. Follow-ups (not here)

- The avatar popout does not follow the call status (#1874).
- A group call with the chat hidden shows no thinking cue.
- `MeetingView` calls `usePrefersReducedMotion` after its early return (existing).
- A press-to-talk call never shows "Listening"; the mic button shows the press, as today. Showing it truthfully needs a start signal from `speechInput.ts`.
- An open mic whose capture restart throws keeps its arm with no capture (`conversationController.ts:582-591`) while the speech model's status can stay `ready`, so Listening would be wrong until that arm ends. Reached only by an injected throw; the fix is for the controller to publish `live()`.
- A store publication that throws at the start of `sendText` leaves `sending` true (existing, injected-only). No turn has begun, so the tile claims nothing.

## 10. Review brief

Verify these properties, and class each finding as ordinary reach or injected-only.

1. The text, ring, `data-call-status` and avatar prop of a tile come from one `CallStatus`.
2. No path shows Thinking without a request in flight. Listening needs the call's open mic armed, its microphone `open` and a speech model that is neither `idle` nor `error` (section 9 names the one injected-only gap).
3. The turn begins inside the request `try`, so each way out of `sendText` after that settles it.
4. The turn and its timers are cleared on leaving the call and on showing another thread; the timers also on a phase change and on unmount.
5. The cue code writes no expression and no morph; it writes `vrm.lookAt` only while the cue or the last written angle is away from rest (rule 15 says what three-vrm does with a write).
6. A group call's tiles keep their size, ring and dimming. Their avatars get `idle` or `speaking`, whose pose is rest, and nothing writes their eyes.

## 11. Tracking

- **Build notes:** append to this prompt.
- **PROGRESS.md:** a top entry: `**AD-1434 (<date>), #2261 -- a 1:1 call shows what the crew member is doing, from one status that drives the tile's text and the avatar's head and eyes.**` The heading must not hold the word `open` in its first 120 characters.
- **DECISIONS.md**, under `## Era V`, ASCII: `### AD-1434 -- one call status per crew member drives the tile and the avatar; group tiles claim only who speaks (<date>, #2261)`. Three points: where it is derived; why group tiles claim nothing else; the mapping left for #1874. Check: `grep -c -F "### AD-1434 -- " DECISIONS.md` prints 1.
- **docs/research/reference-projects.md:91**, LiveKit Agents: Last reviewed 2026-12-24, `checked`, "AD-1434 (#2261) Prior Art: agent states".
- `gen_ad_ledger.py` without `--online`, then `--check` exits 0.
- A comment on #2261 with what was built and the live check; #1874 gets the mapping of section 2.

## 12. PR text and checks

- UI only: the Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.
- One PR and one gate with AD-1435, by the Captain's direction of 2026-12-24 ("please take #2261 ... in your next batch, together with #2260"), recorded on #2260 and #2261. The two changes share no file and neither depends on the other; the direction is the reason for the pairing, not a coupling.
- Title: `HXI: a call shows what the crew member is doing, on the tile and in the avatar, and the speech mic label can be hidden`. The body ends with `Refs #2261` and `Refs #2260`, with no closing line.
- Before the push, `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing. Before the merge, `scripts/nightly_status.py --check-merge`.

**Orchestrator, in Chromium** (lab tree, port 5173 checked free, every request answered inside the browser):

1. `ui/e2e/meeting-avatars.spec.ts` and `ui/e2e/audio-output-control.spec.ts`, on base and candidate.
2. A 1:1 call with `VRM1_Constraint_Twist_Sample.vrm` (`pixiv/three-vrm`, `packages/three-vrm/examples/models/`), downloaded to its own scratch directory, served by a route for the avatar URL, never committed. Never read the live vessel's data directory. At tile scale 1 and enlarged, take frames of each status: Heard nods down; Thinking glances up and to the side; Still thinking looks back; the lips move during speech; Listening tilts. **If a movement cannot be seen at scale 1, or looks wrong, report it with the frames:** the sizes are the constants of `callStatusCues.ts`, and the Architect changes them.
3. Reduced motion emulated: text and dashed outline, no pulse, no nod.
4. Tile heights at 390 and 1280 px wide: the 1:1 tile is 30 px taller than the base at every scale; a group tile is unchanged; the composer stays on screen.

**The Captain** (closes the last box of #2261): in a 1:1 call, speak and see at once that the words were heard and a reply is coming; talk over a reply; try a group call; try with animation effects off.

## 13. Acceptance criteria

- [ ] The 37 new cases pass; Runs B, C and D pass with no existing test edited.
- [ ] Every campaign row but 18 is killed.
- [ ] `tsc -b` and the whole UI suite pass; the broad gate is green with a receipt.
- [ ] The Chromium checks of section 12 are recorded with frames.
- [ ] No file outside section 0, section 4 and the trackers changed.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** AD-923 (ring), AD-721d (resting expression), AD-721e (`bodyState`), AD-962 (thinking line), BF-1088, BF-1025 and BF-1022 are kept and built on. A search of `docs/research/` and `Vibes/` for gaze, nodding and backchannels printed nothing.

**External** (summaries read, not the full papers)

| Source | Decision |
|---|---|
| Andrist, Mutlu, Gleicher 2013, [Conversational Gaze Aversion for Virtual Agents](https://peopleandrobots.wisc.edu/publications/conversational-gaze-aversion-for-virtual-agents-inproceedings/): agents that looked away came across as thinking | Adopted: the glance aside |
| [IEEE Spectrum on robot gaze](https://spectrum.ieee.org/what-robot-behavior-makes-people-feel-uncomfortable): upward looks often read as thinking | Adopted: the glance is up |
| [LiveKit agent states](https://docs.livekit.io/frontends/build/agent-state/): idle, listening, thinking, speaking, failed | Same shape; ours adds "heard" and "still thinking" at the Captain's request |

**Blind spots considered**

- The reply's voice can start before its request answers (the server publishes first): rule 5.
- A gap between the reply and its voice would flash "Listening": rule 2, row 8. A voice that takes longer than 2 s to start does show Listening when the open mic hears, which is true.
- Writing an unchanged look is not free: it makes three-vrm apply the look again over the signals' `lookUp` (rules 14 and 15).
- Eye movement is limited by the model's range map, so small inputs would be invisible.
- A failure line the vessel adds later with a new opening would count as a reply. That errs toward saying nothing.
- Considered, deferred: a different cue per crew member's character (#1874).

## 15. Verified Against Codebase (2026-12-24, base `940915860`)

Line numbers read in a working copy whose edited files are identical to the base (`git diff --stat HEAD refs/review/w9-base -- ui`).

```
ProfileChatTab.tsx:503    const [ttsActive, setTtsActive] = useState(false);
ProfileChatTab.tsx:793    if (event.agent_id && event.agent_id !== agentId) return;
ProfileChatTab.tsx:1419   const callSpeech: boolean | 'group' = meetingParticipantIds.length < 2 ? ttsActive : ...
ProfileChatTab.tsx:1983   const sendText = useCallback(async (textArg: string) => {
ProfileChatTab.tsx:2399   const reply = data.response || '(no response)';
ProfileChatTab.tsx:2522   canListen: () => speakingAgentIdRef.current == null && !ttsActiveRef.current,
ProfileChatTab.tsx:2532   if (send) void send(text);
ProfileChatTab.tsx:2959   {activeThreadId && meetingActive && <MeetingView ... />}
MeetingView.tsx:159       <Canvas camera={{ position: [0, 1.45, 0.85], fov: 28 }} ...>
CrewVRM.tsx:80            bodyState?: 'idle' | 'talking' | 'listening' | 'thinking';
CrewVRM.tsx:574-575       head.rotation.y = sway; head.rotation.x = bob + speakBob;
CrewVRM.tsx:658           vrm.update(delta);
routers/agents.py:2649, 2728, 2780, 2818, 3791, 3797   the vessel's failure lines
three-vrm-core.module.js:2887   return this.outputScale * saturate(src / this.inputMaxValue);
three-vrm-core.module.js:2553-2569   set yaw / set pitch: this._needsUpdate = true;
three-vrm-core.module.js:2693-2695   if (this._needsUpdate) { ... this.applier.applyYawPitch(this._yaw, this._pitch);
three-vrm-core.module.js:2843-2844   } else { this.expressions.setValue("lookUp", 0);
CrewVRM.tsx:165-166       if (signals.load > 0.5) { em.setValue('lookUp', 0.3);
conversationController.ts:553   if (state === 'error' || state === 'idle') { _sttCaptureLost = true;
ProfileChatTab.tsx:2298   try {   (after the publications at :2288 and :2290)
ProfileChatTab.tsx:3496   setListening(true);   (before startBrowserCapture)
```

The VRM 0 sign rule (section 2, rule 14) follows from its normalized bones facing the opposite way before `rotateVRM0` turns the scene. It is derived, not read in the library; V2 and V3 pin the rule, and only a VRM 0 file in a browser confirms it.

### Absence Verified

```
CLAIM: no existing test mocks profileTranscript, speechMicDevice or transformersSttStatus
RUN:   grep -rln -E "vi.mock\(.*(profileTranscript|speechMicDevice|transformersSttStatus)'" ui/src
FOUND: nothing
CLAIM: the browser recognition reports no start
RUN:   grep -n -E "onstart|onaudiostart" ui/src/audio/speechInput.ts
FOUND: nothing
CLAIM: jsonPost sets no client time limit
RUN:   grep -n -E "timeout|Abort|signal" ui/src/utils/crewScopeFetch.ts
FOUND: nothing
```
