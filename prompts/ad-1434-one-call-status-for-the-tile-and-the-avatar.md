# AD-1434: A 1:1 call shows what the crew member is doing, from one status that drives the tile and the avatar

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24 (revision 1, after round 1 of the contract review; round 2, a delta review, read it READY with no finding)
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24 (revision 2, call `w22-w9-ad1434-rev2`, after the first review of the built candidate: rules 5, 7 and 14, VR-E5, a comment in PC-E4, cases V5, V7 and P12, rows 41 and 42). **Wording repair (the orchestrator, 2026-12-25, as the delta review's one P4 prescribed, no code or block changed):** sections 5, 9 and 10 say that a throw after the reply was read keeps the reply's classification, not that it settles as replied

- **Status:** ready to build
- **Dependencies:** none. Base: `refs/review/w9-base` `940915860`. Shares no file with BF-1130, BF-1132 or AD-1435.
- **Anchored on:** #2261 (stays open for the Captain's live check)
- **Estimated tests:** 39 new cases in four new files; no existing test edited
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
5. **Failed** is a throw before the reply is read, a refusal, a reply with nothing in it after trimming, or a reply that opens as one of the vessel's failure lines (`isNoReplyLine`). It stays until the next turn, this agent's next speech, or the end of the call or of its view (rule 8). If this agent's speech started while the turn was pending, the turn is dropped at settlement instead: the reply may already have been heard.
6. **The voice.** When this agent's speech starts, a settled turn is dropped, so an interrupted reply goes to Listening at once if the open mic hears.
7. **Speaking is this agent's voice only, and Listening is the call's open mic only.** `ttsActive` also turns true for speech with no `agent_id`. `ttsOwn` records whether the event named this agent. Listening needs all of: the call's open mic armed, its microphone `open`, a speech model that is resolving, loading or ready, and its echo gate open. `idle` and `error` are the states in which the controller marks its capture lost (`conversationController.ts:550-555`). While this agent's or unnamed speech plays, the gate (`canListen`) drops what the open mic hears, so the status is not Listening. Speech that names another member, such as a reply that comes after the Captain moved on, does not close that gate: words said then are taken as this call's turn, so the status stays Listening, which #2261 defines as "the open mic is live and no reply is pending". The gate and the status both follow BF-300's `ttsActive`, so they change together (section 9 has the gate's own follow-up). A press-to-talk never shows Listening: `listening` turns true at the press, and the browser's recognition reports no start.
8. **Leaving the call, or showing another thread,** drops the turn and its timers. On return, a request still in flight shows idle (rule 2, row 8), not an old "Thinking".
9. **Timers** are `setTimeout`, keyed on the turn's id and phase: 2 s (spoken turns) and 10 s while pending, 2 s after a reply. They are cleared when that key changes and on unmount. No wall clock is read.
10. **The tile line** renders only for the member that has a status (1:1 calls). It reserves two lines (30 px), so the text changing does not move the layout; a group tile keeps its height.
11. **Announcement.** The line is `role="status"`. A visually hidden span holds `<callsign>: <announcement>`; the visible text is `aria-hidden`. The Captain's words are not announced (the announcement is "Heard you"), and Speaking announces nothing.
12. **Rings.** Thinking: a dashed amber outline with a 3.2 s pulse. Speaking: AD-923's solid ring, unchanged. Failed, heard, listening, idle: no ring.
13. **Reduced motion.** The text and the static outline stay. The pulse is not set and the avatar gets no `callStatus`, so its cue eases out. The idle sway that runs today is unchanged.
14. **Avatar cues** (`headCueTarget`) are added to the procedural head, eased with a rate of 12 per second. The eyes move through `vrm.lookAt`, written only while the cue or the last written angle is away from rest. So a status whose pose is rest (`listening`, `heard`, `speaking`, `failed`, `idle`), which includes both kinds a group tile can have, writes nothing to the eyes once they are back. **A clip releases the cue:** while one plays the avatar counts as having no status, the head is the clip's, and the eyes ease back to the Captain, after which nothing is written. A clip moves no eye (the bone map in `retarget.ts:26-49` has none), so without this the eyes would stay aside for as long as clips play. The cue starts again when the clip ends. For a VRM 0 model the pitch and roll signs flip, because its normalized bones face the other way.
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
- **Hiding Listening while another member's speech plays:** it needs a second speech subscription with its own watchdog and sentence-gap timers, and it would hide that the open mic is taking words (rule 7).
- **Freezing the cue while a clip plays:** the eyes would keep their last angle for the whole clip (rule 14).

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
    // AD-1434: the call status's head and eye cue. No expression or morph is written here. A clip owns the head and
    // moves no eye, so while one plays there is no cue: the eyes ease back to the Captain, then nothing is written.
    const cueKind = clipActive ? undefined : callStatus;
    if (cueKindRef.current !== cueKind) {
      cueKindRef.current = cueKind;
      cueSinceRef.current = t;
    }
    const cue = (cueRef.current ??= restCue());
    const cueTarget = (cueTargetRef.current ??= restCue());
    easeCue(cue, headCueTarget(cueKind, t - cueSinceRef.current, cueTarget), delta);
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
  // the states in which the controller's capture is lost). ``ttsActive`` also closes its echo gate (``canListen``);
  // speech that names another member does not, and words said then are taken, so Listening stays. A press-to-talk is
  // not claimed: nothing says when it hears.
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
| T1, all 11; T3, all 7 | the file does not load: `callStatus` / `callStatusCues` does not exist |
| T2 M1 to M4 | no `call-status-<id>` element: red |
| T2 M5 | the slot has no `data-call-status`: red |
| T4, all 16 | the slot has no `data-call-status`: red |

Totals: T1 11, T2 5, T3 7, T4 16 (P3 has five instances): 39.

**With only `CrewVRM`'s cue code reverted and the new modules kept,** V2, V3, V6 and V7 are red, and V1, V4 and V5 stay green. V1 tests the pose functions alone. V4 and V5 are compatibility cases, not proof that a cue exists: V4 kills row 25 (a look written on every frame); V5 kills no row, and fails only if cue code moves a mouth shape or the resting expression.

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
  const element = (callStatus?: CallStatusKind, bodyState?: 'talking') => (
    <CrewVRM
      agentId={AGENT} vrmUrl="/avatars/test.vrm" expressionOverrides={{}} signals={{ ...SIGNALS, load } as any}
      onLoadError={vi.fn()} restingExpression="focused" callStatus={callStatus} bodyState={bodyState}
    />
  );
  const view = render(element(status));
  expect(doubles.loads, 'premise: the model was asked for').toHaveLength(1);
  await act(async () => { doubles.loads[0]!({ scene, userData: { vrm } }); });
  return {
    ...view, head, lookAt, mesh, weights,
    setStatus: (next?: CallStatusKind, body?: 'talking') => view.rerender(element(next, body)),
  };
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
    expect(plain.some((weights) => weights.slice(0, 5).some((weight) => weight > 0)), 'premise: it spoke').toBe(true);
    const cued = await run('thinking');
    expect(cued).toEqual(plain);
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

  it('V7 a clip that starts releases the cue, and the cue comes back when it ends', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Response.json({ clips: [{ name: 'talking', url: '/clip.glb' }] })));
    const avatar = await mountAvatar('1', 'thinking');
    await vi.waitFor(() => {
      expect(doubles.loads, 'premise: the clip was asked for').toHaveLength(2);
    }, { timeout: 4000 });
    await act(async () => { doubles.loads[1]!({ animations: [new THREE.AnimationClip('talking', 1, [])] }); });
    step(20);
    expect(avatar.lookAt.yaw).toBeCloseTo(45, 1);
    avatar.setStatus('thinking', 'talking');
    const held = avatar.head.rotation.y;
    step(30, () => { expect(avatar.head.rotation.y, 'premise: the clip has the head').toBe(held); });
    expect(avatar.lookAt.yaw).toBeCloseTo(0, 1);
    expect(avatar.lookAt.pitch).toBeCloseTo(0, 1);
    const writes = avatar.lookAt.writes;
    step(5);
    expect(avatar.lookAt.writes, 'nothing is written while the clip plays on').toBe(writes);
    avatar.setStatus('thinking');
    step(20);
    expect(avatar.lookAt.yaw).toBeCloseTo(45, 1);
    expect(cueYaw(avatar.head)).toBeCloseTo(0.1, 3);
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

  it('P12 listening means the open mic takes words, also while speech names another member', async () => {
    await inCall(ONE_TO_ONE, async () => {
      await speech('start');
      expectStatus('idle', '');
      await captainSays('dropped');
      expect(said(), 'unnamed speech closes the echo gate').toEqual([]);
      await speech('end');
      await speech('start', PEER);
      expectStatus('listening', 'Listening');
      await captainSays('one');
      expect(said(), 'the peer\'s speech leaves it open').toEqual(['one']);
      expectStatus('heard', '\u201cone\u201d');
    });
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
| Ends of a 1:1 turn | read `sendText` `:2288-2458` | throw, refusal return, system note, reply; all leave through the `finally` at `:2455`. A throw after the reply was read keeps the reply's classification: replied for a system note or a reply with words, failed for an empty reply or a failure line (section 9). The turn begins as the first statement of that `try` (`:2298`), after the two store publications of `:2288-2296`, so a throw there leaves no turn |
| What stops the open mic from taking words in a 1:1 call | read `conversationController.ts:627-634` and `canListen` `:2522` | `ttsActive` (this agent's or unnamed speech); `speakingAgentId` is set in group calls only |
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
| 41 | PC | `      if (event.agent_id && event.agent_id !== agentId) return;` | (none) | P12 |
| 42 | VR | `    const cueKind = clipActive ? undefined : callStatus;` | `    const cueKind = callStatus;` | V7 |

Rows 14 and 37, and rows 29 and 39, change the same line in two ways. Row 41 removes BF-300's existing filter, not a line of this change: it shows that P12 tells the two kinds of speech apart.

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
| M1a | slice a: Run B on the base; then write T1 and T3; Run A1 | B passes, with each file's `not wrapped in act` count recorded; T1 and T3 do not load, because `callStatus` and `callStatusCues` do not exist (18 cases not run) |
| M2a | slice a: CS, CC, VR; Runs A1 and B; `tsc -b` | A1's 18 cases pass (T1 11, T3 7); B as before; no type error. Nothing passes `callStatus` yet, so the app behaves as the base does |
| M1b | slice b: Runs C and D on slice a's commit; then write T2 and T4; Run A2 | C and D pass, counts recorded; all 21 cases red (T2 5, T4 16), as in section 4 |
| M2b | slice b: MV, PC; Runs A1, A2, B, C, D; `tsc -b` | all pass: 39 new cases, no existing test edited |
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
- A throw after the reply was read (a store publication or the speech call; injected-only) keeps the reply's classification: a reply with words settles as replied while the transcript also gets "(communication error)", and an empty reply or a failure line stays failed. Kept: for the first the reply did come, so "No reply came" would be false. No case drives it.
- **To file as its own bug (existing, ordinary reach):** the open mic's echo gate does not count speech that names another member, nor speech that was already playing when the chat tab mounted. Another member's late reply can therefore be taken as the Captain's words. Whether echo cancellation removes that voice first was not measured. The fix belongs to the gate; the status follows it when the fix widens `ttsActive`.

## 10. Review brief

Verify these properties, and class each finding as ordinary reach or injected-only.

1. The text, ring, `data-call-status` and avatar prop of a tile come from one `CallStatus`.
2. No path shows Thinking without a request in flight. Listening needs the call's open mic armed, its microphone `open`, a speech model that is neither `idle` nor `error`, and the echo gate open (section 9 names the one injected-only gap). Speech that names another member leaves that gate open, so Listening stays (rule 7, P12); the gate's own blind spot is a section 9 follow-up.
3. The turn begins inside the request `try`, so each way out of `sendText` after that settles it. A throw before the reply is read settles it as failed, and one after that keeps the reply's classification (section 9).
4. The turn and its timers are cleared on leaving the call and on showing another thread; the timers also on a phase change and on unmount.
5. The cue code writes no expression and no morph; it writes `vrm.lookAt` only while the cue or the last written angle is away from rest (rule 15 says what three-vrm does with a write). While a clip plays the only such writes are the eyes' return to rest (rule 14, V7).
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

- [ ] The 39 new cases pass; Runs B, C and D pass with no existing test edited.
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
conversationController.ts:629-633   const canListen = owner.opts.canListen(); ... if (!canListen) { _refreshSilenceTimer(owner); return;
canvas/animation/retarget.ts:26-49   MIXAMO_TO_VRM: 22 bones, hips to toes; no eye bone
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

## Build notes

Drafted on 2026-12-24 (the host's local date; the clock times below are UTC, and a stamp after 00:00Z belongs to 2026-12-25 UTC, which is named where it matters) from the branch `feat/ad-1434-1435-call-status-and-the-speech-mic-label-switch-20261224` (the code is `c4ddab86c`, M2b, over the tests `2eba18bbe` (M1b), the production of slice a `8d0ea126d` (M2a) and its tests `48a8139e7` (M1a); these sit over AD-1435's commits `410acf826` and `3a197af15`, over this change's contract `98a7d5fdd` (c0b, revision 1), over AD-1435's contract `4cf9966f1`; all over `267615180`, main after pull request #2263 (BF-1130) merged), the Builders' file work and the orchestrator's own runs. The branch carries two changes by the Captain's direction of 2026-12-24, quoted on #2261 (comment `8046895312`) as "please take #2261" and "in your next batch, together with #2260": one pull request and one gate. AD-1435 is the paired change; it shares no file with this one and is not described here. Counts are section 4's and section 6's of the contract: 39 new test cases in 4 new files (T1 11, T2 5, T3 7, T4 16; P3 has five instances), no existing test edited; 41 active mutation rows (numbered to 42; row 18 is a declared placeholder); 40 blocks in all (34 production edit blocks: MV 12, VR 6 and PC 16; and 6 new files: CS, CC and T1 to T4). The figures below are measurements, each labelled with its command and tree.

**The contract described here is revision 2; the commit `98a7d5fdd` holds revision 1.** The contract is the Architect's design and draft of 2026-12-24 (wave 9 of the HXI queue: the consult `w22-w9`, one call for both changes, 20:35:54Z to 20:55:02Z by the first and last samples of its csv file), written against `refs/review/w9-base` (`940915860`), revised once before the build (revision 1, the consult `w22-w9-ad1434-rev1`) and once after the first review of the built candidate (revision 2, the consult `w22-w9-ad1434-rev2`, on 2026-12-25 UTC), with a wording repair by the orchestrator after the delta review. The build took four reviews: two of the contract (round 1 `NOT READY` with eight findings, round 2 the delta `READY`) and two of the built candidate (round 1 `NOT READY` with four findings, round 2 the delta `NOT READY` with one P4 that was a wording repair of the contract); each report ends `Size findings: 0` (Review). The documents commit replaces the committed contract's text with revision 2 and appends these notes.

### What was built

- `98a7d5fdd` AD-1434: the build prompt (a 1:1 call shows what the crew member is doing, from one status that drives the tile and the avatar) (c0b; revision 1; 2,090 lines; 22:03:12Z)
- `48a8139e7` AD-1434: tests of the call status and of the avatar's cues (red on the base; M1a; T1 and T3, 2 files, 435 insertions and 0 deletions; 00:55:23Z on 2026-12-25 UTC)
- `8d0ea126d` AD-1434: the call status and the avatar's cues (M2a; CS, CC and `CrewVRM.tsx`, 3 files, 245 insertions and 3 deletions; 00:55:24Z on 2026-12-25 UTC)
- `2eba18bbe` AD-1434: tests of the tile's status line and of the call turn (red on slice a; M1b; T2 and T4, 2 files, 534 insertions and 0 deletions; 00:55:25Z on 2026-12-25 UTC)
- `c4ddab86c` AD-1434: a 1:1 call's tile shows what the crew member is doing, from one status (M2b; `MeetingView.tsx` and `ProfileChatTab.tsx`, 2 files, 101 insertions and 12 deletions; 00:55:26Z on 2026-12-25 UTC)

The four code commits were made within four seconds of each other, after the focused Vitest runs, the campaign and the scratch-tree type checks below, and before the Chromium runs, the type check of the merged tree and the two whole-suite shards (the local stamps are 17:55:23 to 17:55:26 at -07:00). The commit messages are `msg-c0-ad1434.txt`, `commit-ad1434-m1a.msg.txt`, `commit-ad1434-m2a.msg.txt`, `commit-ad1434-m1b.msg.txt` and `commit-ad1434-m2b.msg.txt`. `git diff --shortstat 267615180 c4ddab86c -- ui/src/components/profile` prints 9 files changed, 1,315 insertions and 15 deletions, the change that the second review of the built candidate read (9 files, 1,315 and 15; the first read an earlier form of it, 1,270 and 15). `git diff --name-only 267615180 c4ddab86c` lists those 9 files, this contract, AD-1435's contract and the 7 files of the paired change, and nothing else.

The contract's header names `940915860` as its base, and the branch sits on main `267615180`. `940915860` is not an ancestor of `267615180` (`git merge-base --is-ancestor` exits 1), but `git rev-parse 940915860:ui 267615180:ui` prints the same tree id twice (`f883a084ef4c54231e1e9c91a552f5b9519e160b`), so the base blobs of the three edited files are the same at both; the c0b message records the orchestrator's check of revision 1 in a clean tree at `267615180` (its 40 blocks each apply once and its 39 active rows' `old` texts each occur once). The committed contract (blob `41e1817c1202253aca18810e8bb5243b28c198e9`, 96,374 bytes, 2,090 lines by `Get-Content`) equals the saved revision 1 (`prompt-ad1434.r1.md`) by `git hash-object --path=`. The saved revision 2 is `prompt-ad1434.md` (102,643 bytes, 2,147 lines, stamped 00:28:17Z on 2026-12-25 UTC); the brief of the second candidate review records that the orchestrator measured, before that review, that the nine files hash equal to the oracle of revision 2, that its 34 blocks each apply once and that its 41 rows' `old` texts each occur once (`check_blocks_w9.py`); that run was not repeated for these notes, but the nine hashes were (below).

What each production file does (the contract's sections 2 and 3):

- `callStatus.ts` (CS, new, 149 lines) holds one value, `CallStatus` (a kind, the words on the tile and what a screen reader is told), and the seven kinds `idle`, `listening`, `heard`, `thinking`, `still_thinking`, `speaking` and `failed`; `CallStatusKind` is exported for #1874 and nothing here maps it to `bodyState`. `deriveCallStatus` is a pure function of the call, the thread, the voice, the open mic, a send in flight, the turn and the time passed in its phase, and the first rule that matches wins: not in a 1:1 call is idle; this agent's voice is speaking; for the shown thread's pending turn, a reply already heard is idle, 10 s or more is still thinking, a spoken turn under 2 s shows the Captain's recognized words as heard, and otherwise thinking; a failed turn is failed; a send still in flight, or a reply under 2 s old, is idle; the call's open mic hearing is listening; and otherwise idle. The words are "Listening", "No reply came", "Thinking" and "Still thinking" (the last two end with an ellipsis character), and the heard words in curly quotes; the announcements are "Listening", "Thinking", "Still thinking", "No reply came" and, for heard, "Heard you" (the Captain's words are not announced). `useCallStatus` keeps the turn: `beginTurn` and `settleTurn`, `setTimeout` timers keyed on the turn's id and phase (2 s and 10 s while pending, 2 s after a reply; no wall clock is read), a cleanup keyed on the call that drops the turn and its timers when the call ends or another thread is shown, and an effect that, when this agent's voice starts, marks a pending turn as spoken and drops a settled one. `isNoReplyLine` is true for text that is empty after trimming or that opens as one of the vessel's failure lines (the regular expression's alternatives open with "(no response)", "(no reply ", "(error: ", "(holding that " and "(I'm still holding your message "); any other text in parentheses is a reply. `memberCallStatus` gives a tile its status: the call's own for its member, else speaking for the member a group batch speaks for, else idle.
- `callStatusCues.ts` (CC, new, 61 lines) holds the pose of each status: `headCueTarget` (head pitch, yaw and roll in radians, eye yaw and pitch in degrees) and `easeCue`, which moves the cue toward the pose at a rate of 12 per second, the same path at any frame rate. Listening is a slight tilt with a small nod every 7 s; heard is one clear nod of 0.8 s; thinking is a slight turn, raised a little, with the eyes at 45 degrees aside and 35 degrees up (large, because three-vrm maps the input through the model's range map, so the model caps the real movement); still thinking is the same pose for 3.5 s of every 5 s; speaking, failed and idle are neutral. No expression and no mouth shape is involved.
- `CrewVRM.tsx` (VR, 35 insertions and 3 deletions) takes an optional `callStatus` prop, separate from `bodyState`, which picks clips. The cue buffers are made with `??=` in the frame callback, so rendering allocates no cue buffers. The cue is added to the procedural head (the pitch and roll signs flip for a VRM 0 model, whose normalized bones face the other way). The eyes are written through `vrm.lookAt` only while the cue or the last written angle is away from rest, because each write makes three-vrm apply the look again, which on a rig whose eyes are expressions replaces the `lookUp` the signals set for a high load; so a rest pose (listening, heard, speaking, failed, idle, which includes both kinds a group tile can have) writes nothing to the eyes once they are back. **While a clip plays the cue is released** (`const cueKind = clipActive ? undefined : callStatus;`): the head is the clip's, and the eyes ease back to the Captain and then nothing is written, because a clip moves no eye (the bone map in `retarget.ts` has none); the cue starts again when the clip ends.
- `MeetingView.tsx` (MV, 59 insertions and 5 deletions): a tile now takes one `CallStatus` (it took `speaking` before). `data-call-status` carries the kind; the avatar gets `callStatus` (withheld under reduced motion). Thinking and still thinking draw a dashed amber outline with a 3.2 s pulse (`meetingThinkingPulse`; the outline stays and the pulse is not set under reduced motion); speaking keeps AD-923's solid ring. The member that has a status in a 1:1 call gets a line, `role="status"`, that reserves two lines (26 px and a 4 px gap, so the tile is 30 px taller than before and the text changing moves nothing): a visually hidden span holds `<callsign>: <announcement>` and the visible text is `aria-hidden`. A group tile gets no line and no extra height; it claims only who speaks (`memberCallStatus` gives it speaking or idle), because the group path has its own thinking line in the transcript and a guess at the likely first responder would be false.
- `ProfileChatTab.tsx` (PC, 42 insertions and 7 deletions): two new state values, `ttsOwn` (the speech event named this agent; `ttsActive` also turns true for speech with no `agent_id`) and `callMicOn` (the call's open mic is armed, set from the controller's state and cleared in its cleanup). The status is derived here, from state this component already holds: `oneToOneCall`, `speaking: ttsActive && ttsOwn`, and `micHears: callMicOn && captureLive && !ttsActive`, where `captureLive` needs the microphone `open` and a speech model that is neither `idle` nor `error` (the states in which the controller marks its capture lost). `sendText` takes a `spoken` flag (default false); the open mic's `submitTranscript` and both press-to-talk sends pass `true`. A turn begins as the first statement of the request `try`, just before the post to the agent's chat route, when the thread's call is live (`isCallLiveNow`), and settles in that `try`'s `finally`, which also clears `sending`: failed for a throw before the reply is read, a refusal, a reply empty after trimming or a failure line (`isNoReplyLine`); replied for a system answer or a reply with words. The call-open greeting is not a turn. `MeetingView` gets `callStatus={oneToOneCall ? { agentId, status: callStatus } : null}`. A comment records that `ttsActive` also closes the open mic's echo gate and that speech naming another member does not (see "Findings recorded").

Unchanged, as the contract's section 8 lists: `bodyState`, clips, the call camera, `CrewAvatarPopout.tsx` and `AgentProfilePanel.tsx` as files; `TypingIndicator`, `typingAgent` and the group send path; the held-speech and "Still listening..." lines, the open-mic arm, barge-in and the echo rules; lip sync, `applyExpressionsFromSignals` and AD-721d's resting expression; and every request (none is added, removed or changed). Production mounts, by a search of `*.tsx` under `ui/src` outside `__tests__` when these notes were drafted: `<MeetingView` once (`ProfileChatTab.tsx:2989`), `<ProfileChatTab` three times (`AgentProfilePanel.tsx:875`, `CompactApp.tsx:253`, `MobileShell.tsx:261`) and `<CrewVRM` twice (`MeetingView.tsx:187`, which passes `callStatus`, and `CrewAvatarPopout.tsx:360`, which does not). No route, config key, store field or server file changes.

What each case proves (the contract's section 4). T1, `callStatus.ad1434.test.ts` (new, 185 lines, 11 cases), tests the pure function and the hook: **S1** the order of the ten rules; **S2** only the lines that stand in for a reply count as no reply; **S3** a spoken turn is heard, then thinking at 2 s, then still thinking at 10 s; **S4** a typed turn goes straight to thinking; **S5** a reply ends the pending timers and listening returns after its own 2 s; **S6** a failed turn stays until the next one and a late end of the old turn changes nothing; **S7** leaving the call drops the turn and its timers and returning does not bring it back; **S8** a reply cut off is listening at once; **S9** a reply heard before its request ends is not called a failure; **S10** an unmount clears the timers; **S11** showing another live call and coming back drops the turn and its timers. T2, `MeetingView.callStatus.ad1434.test.tsx` (new, 137 lines, 5 cases), renders the real `MeetingView`: **M1** the text, the ring and the avatar follow one status; **M2** a member with no 3D avatar gets the same text and ring; **M3** reduced motion keeps the text and the outline and stops the pulse and the avatar cue; **M4** a status is announced once, politely, and without the Captain's words; **M5** a group tile shows only who speaks, with no status line and no extra height. T3, `CrewVRM.callStatus.ad1434.test.tsx` (new, 250 lines, 7 cases), renders the real `CrewVRM` with doubles for the VRM and reads the numbers written: **V1** each status has its pose (the pose functions alone); **V2** heard nods down once, on a VRM 1 and on a VRM 0 model; **V3** thinking turns the head and the eyes aside and the cue leaves with the status; **V4** with no status the eyes are not written and the head only sways; **V5** the mouth weights are the same with and without a cue and the resting expression keeps its weight; **V6** eyes at rest leave the look to the signals, and one long frame still brings them back; **V7** a clip that starts releases the cue and the cue comes back when it ends, with a real `AnimationClip` through the loader double. T4, `ProfileChatTab.callStatus.ad1434.test.tsx` (new, 397 lines, 16 cases), renders the real `ProfileChatTab`, conversation controller and `MeetingView` with fakes for the voice, speech-input, speech-to-text and voice-activity modules, `useMeetingVoice`, the camera, `@react-three/fiber`, the telemetry hook, `CrewVRM` and the workspace rail; its fixture matches method and URL exactly (the eight requests of the contract's section 4 table), records any other request as `METHOD url`, and each case asserts that none was: **P1** a spoken turn is heard, thinking, still thinking, spoken, then listening; **P2** a reply in parentheses that is a reply is not a failure; **P3** (five instances: empty, blank, placeholder, network and refusal) a failed turn says so until the next one; **P4** held speech keeps its line while the member thinks and is heard when it is sent; **P5** leaving the call drops the status and coming back does not claim the old turn; **P6** a typed message goes straight to thinking; **P7** speech that names nobody is neither her voice nor listening; **P8** no listening while the microphone is not open; **P9** a group call keeps its thinking line and claims nothing on a tile; **P10** no listening while the open mic has lost its capture; **P11** a press-to-talk does not say listening and its recognized words are heard; **P12** listening means the open mic takes words, also while speech names another member (unnamed speech: the words are dropped and the tile is idle; a peer's speech: the words are posted and the tile says listening).

What jsdom proves about the avatar (section 4): the pose numbers, the bone and `lookAt` values written, that the mouth weights are the same with and without a cue, that the resting expression keeps its weight, and that eyes at rest leave the signals' `lookUp` alone (with a double that applies a written look once, as three-vrm 3.5.2 does on a rig whose eyes are expressions). Only the browser shows that a nod looks like a nod on a real rig and at the call's framing. V4 and V5 are compatibility cases, not proof that a cue exists: with only `CrewVRM`'s cue code reverted and the new modules kept, V2, V3, V6 and V7 are red and V1, V4 and V5 stay green; V4 kills row 25 and V5 kills no row.

The nine files, by `Get-FileHash` (sha256) in the branch work tree at `c4ddab86c` (clean, `git status --porcelain` prints nothing) against the oracle of revision 2, `oracle-w9b3\hashes.json`, `stages.final`: 9 of 9 equal (the four test files hash the same at stage `tests` and at stage `final`). The base column is the oracle's `base` map, which I also hashed in the clean tree `speech-hxi-f143` at `267615180` (3 of 3 equal), with the committed blob's bytes at `267615180`; the working tree is CRLF and the blobs LF (`git ls-files --eol`: `i/lf w/crlf` for each).

| File | At the base | At `c4ddab86c` (sha256 of the working-tree file; its bytes; the committed blob's id and bytes) |
|---|---|---|
| `callStatus.ts` (CS, new) | none | `CC1508FEE82B49AC3A22D7B8301C5D8DDB853ED3E9970839F5A8C2918BD28CDE` (6,557 bytes; blob `5974057fd`, 6,408) |
| `callStatusCues.ts` (CC, new) | none | `A97286088BCB7018871A64A017438D31B22AB1488E5B9CC18378C0255D8275FA` (2,229 bytes; blob `7dfdca572`, 2,168) |
| `CrewVRM.tsx` (VR) | `1DEEC9D053B49CA0EBF1A2E59154DCA62C303B61757A48B1DEAC7E92C6F5A4EC` (31,508 bytes; blob 30,826) | `ECF3F8E7F8D71EE80133726831953E49969CF05CCA7BFAFA09565579948F50BC` (33,637 bytes; blob `9fc2eece6`, 32,923) |
| `MeetingView.tsx` (MV) | `DC96CACE604F5A7C725859DF0B8E4313BA76F93C7EAB9BF9D9ABEACA6639D9A7` (20,222 bytes; blob 19,775) | `170249C479C37664272A8765793EB532DCD66952C89B7D2959DF3F863AF14435` (22,855 bytes; blob `49bec70f0`, 22,354) |
| `ProfileChatTab.tsx` (PC) | `39AF911E7F99ED464FC4ADE4AA9A85D98E3172E48B3A28A67D2C81E046B40E72` (202,162 bytes; blob 198,243) | `E386B6AE9CE688385F92883E2989E3227E3015EB68A6ABCEB9F8B8F420452392` (204,579 bytes; blob `3cfa6f6d9`, 200,625) |
| `callStatus.ad1434.test.ts` (T1, new) | none | `BE252545A3084EA9B422FAC07075863D9BEEF1C5255D68B5E1B515DA7ED92C1D` (7,402 bytes; blob `c2bc95437`, 7,217) |
| `MeetingView.callStatus.ad1434.test.tsx` (T2, new) | none | `1F01F66F2F3F1C9AD56DFE9CDACA156EF455E05DDAEDA9D2145254933F208A77` (7,499 bytes; blob `d7ab79b0d`, 7,362) |
| `CrewVRM.callStatus.ad1434.test.tsx` (T3, new) | none | `B76987013942187B5BB558F75E19D115602261E1B83664289414795CA06052C0` (11,686 bytes; blob `9b7c8e17b`, 11,436) |
| `ProfileChatTab.callStatus.ad1434.test.tsx` (T4, new) | none | `C0C5AC689ADFC1C23DE1714FEE57B9C8A5D13A4A061485BA9191190CD6CDFE4A` (18,031 bytes; blob `3f94befac`, 17,634) |

Four of the nine files differ between the oracle of revision 1, which the Builders wrote (`oracle-w9b2\hashes.json`), and revision 2: `CrewVRM.tsx` (33,445 bytes before, 33,637 after), `ProfileChatTab.tsx` (a comment; 204,416 and 204,579), T3 (10,408 and 11,686) and T4 (17,417 and 18,031); the other five hash the same in the two oracles. `repair-ad1434-r2.diff` is the difference (122 lines).

### Red first (M1) and the focused set (M2)

The Vitest runs were made by the orchestrator, one at a time. **Revision 1's runs** (the Builders' files, `oracle-w9b2`; their red-first and green results are superseded by revision 2's, which are the ones of record for the committed files, and the base runs stand for both) went through `tools\vitest_guarded.ps1` (one worker, a 1,024 MB tree cap, at most 12 files and 290 s): the base runs through `tools\measure_base_runs.ps1` (`run-w9-base.ps1`, console `w9-base.run.log`, summary `w9-prep\base-ad1434-summary.md`), the red-first runs the same way (`run-w9-red.ps1`, `w9-red.run.log`, `w9-prep\red-ad1434a-summary.md` and `red-ad1434b-summary.md`) and the green runs through `run-w9-green.ps1` (`w9-green.run.log`, `w9-prep\green-ad1434-summary.md`); the start charge of the 10 runs is 39.6% to 42.5% in `vitest-guarded.csv` (bound 85%). **Revision 2's runs** (the final files, `oracle-w9b3`; the red-first and green runs only, because the base is main and its runs were not repeated) went through `tools\vitest_beside.ps1`, beside the other lane's broad gate `wm2106s2a`, with a watcher on that lane's `gate-guard-wm2106s2a.log` and the gated tree `G:\tmp\gatewt-s2a` (the same caps: one worker, a 1,024 MB tree cap, 290 s; the START note is comment `8051077101` on #2173, posted 00:38:52Z on 2026-12-25 UTC; `run-w9-red2.ps1` and `run-w9-repair-chain.ps1 -Beside`; consoles `w9-red2.run.log` and `w9-repair.run.log`; summaries `w9-prep\red-ad1434a-r2-summary.md`, `red-ad1434b-r2-summary.md` and `green-ad1434-r2-summary.md`); the start line of each wrapper's output reads "gate running True", and the start charge of the 7 runs is 59.2% to 62.1% in `vitest-guarded.csv`. The time in each row is the run's UTC end time by `vitest-guarded.csv`. Each run's own log is under `C:\Users\seang\AppData\Local\Temp\hxi-capped`.

The runs of the contract's section 7: Run A1 is T1 and T3 (2 files), Run A2 is T2 and T4 (2 files), Run B the eight existing compatibility files of the contract's section 5 for `MeetingView` and `CrewVRM` (8 files), Run C seven `ProfileChatTab` files (`bf1088`, `audioControl`, `bf1027`, `bf918`, `callGreeting.bf1023`, `crewScope.f9`, `voicewave`) and Run D eight more `ProfileChatTab` files and `AgentProfilePanel.escape.ad1308s2` (9 files). The base runs were taken once, for both revisions.

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run B on the base (`runB-base-ad1434`, 14.3 s, peak 395 MB) (ended 23:10:05Z, 2026-12-24) | clean work tree `speech-hxi-f143` at `267615180` | 8 | 54 passed; 3 lines with `not wrapped in act` |
| Run C on the base (`runC-base-ad1434`, 28.5 s, peak 559 MB) (ended 23:10:38Z) | `speech-hxi-f143`, clean | 7 | 135 passed; 22 such lines |
| Run D on the base (`runD-base-ad1434`, 37.1 s, peak 558 MB) (ended 23:11:20Z) | `speech-hxi-f143`, clean | 9 | 156 passed; 3 such lines |
| Revision 1, red first, slice a (`red-A1-ad1434`, 4.7 s, peak 314 MB; T1 and T3 of revision 1 over the base) (ended 23:15:08Z) | `speech-hxi-f143` at `267615180`, the 2 test files laid over it (hash equal to `oracle-w9b2`); restored (0 changes left) | 2 | exit 1; 2 test files failed, no tests ran |
| Revision 1, red first, slice b (`red-A2-ad1434`, 8.3 s, peak 412 MB; slice a's production files and all four test files over the base) (ended 23:15:21Z) | `speech-hxi-f143`, 7 files laid over the base; restored | 2 | 20 failed (20; exit 1); 0 `not wrapped in act` lines |
| Revision 1, green (`green-A1-ad1434` 5.6 s, 367 MB, ended 23:19:26Z; `green-A2-ad1434` 8.2 s, 423 MB, ended 23:19:39Z; `green-B-ad1434` 14.7 s, 400 MB, ended 23:20:02Z; `green-C-ad1434` 26.0 s, 518 MB, ended 23:20:35Z; `green-D-ad1434` 37.8 s, 576 MB, ended 23:21:17Z) | scratch tree `speech-hxi-f144` at HEAD `267615180` with the 9 files of revision 1 in place (`git status --porcelain`: 9 changed or new files) | 2, 2, 8, 7, 9 | 17 passed (T1's 11 and T3's 6), 20 passed (T2's 5 and T4's 15), 54, 135 and 156 passed; act lines 0, 0, 3, 22 and 3 |
| **Revision 2**, red first, slice a (`red2-A1-ad1434`, 12.2 s, peak 332 MB; T1 and T3) (ended 00:39:25Z, 2026-12-25 UTC) | `speech-hxi-f143` at `267615180`, the 2 test files laid over it (hash equal to `oracle-w9b3`); restored | 2 | exit 1; 2 test files failed, no tests ran; 0 act lines |
| **Revision 2**, red first, slice b (`red2-A2-ad1434`, 8.7 s, peak 422 MB; slice a's production files and the four test files) (ended 00:39:41Z) | `speech-hxi-f143`, 7 files laid over the base; restored | 2 | 21 failed (21; exit 1); 0 act lines |
| **Revision 2**, green A1 (`g2-A1-ad1434`, 5.3 s, 399 MB) (ended 00:39:55Z) | scratch tree `speech-hxi-f144` at HEAD `267615180` with the 9 files of revision 2 in place | 2 | 18 passed (T1's 11 and T3's 7); 0 act lines |
| **Revision 2**, green A2 (`g2-A2-ad1434`, 8.3 s, 426 MB) (ended 00:40:09Z) | `speech-hxi-f144`, as above | 2 | 21 passed (T2's 5 and T4's 16); 0 act lines |
| **Revision 2**, green B (`g2-B-ad1434`, 14.8 s, 402 MB) (ended 00:40:33Z) | `speech-hxi-f144` | 8 | 54 passed; 3 act lines |
| **Revision 2**, green C (`g2-C-ad1434`, 26.3 s, 568 MB) (ended 00:41:08Z) | `speech-hxi-f144` | 7 | 135 passed; 22 act lines |
| **Revision 2**, green D (`g2-D-ad1434`, 38.0 s, 582 MB) (ended 00:41:52Z) | `speech-hxi-f144` | 9 | 156 passed; 3 act lines |

The red runs fail as the contract's section 4 says. Slice a: T1 and T3 do not load, the stderr naming `Failed to resolve import "../callStatus"` (T1) and `Failed to resolve import "../callStatusCues"` (T3), and the run reports 2 failed test files and "no tests", so their cases did not run (revision 2: 18, T1's 11 and T3's 7; revision 1: 17, T1's 11 and T3's 6). Slice b, revision 2: all 21 cases of T2 and T4 fail; the first failure of each is `expected null to be 'failed'` (5 cases), `expected null to be 'idle'` (5), `expected null to be 'listening'` (4), `Unable to find an element by: [data-testid="call-status-text-a1"]` (3), `expected null to be 'thinking'` (2), `expected null to be 'heard'` (1) and `Unable to find an element by: [data-testid="call-status-a1"]` (1), which is the missing status line or the status that stays null. Revision 1's red run failed 20 cases, the same without P12.

With the change, Runs B, C and D keep the base's counts in both revisions (54, 135 and 156 passed) and the same numbers of `not wrapped in act` lines (3, 22 and 3), and the new files print none (A1 and A2: 0 lines), as the contract's section 7 expected. By sha256 the stderr log of Run B is byte-identical in the base run, in revision 1's green run and in revision 2's (`AAF6ADDFA7FF40DC21079FDC64396D872FE7CC2544235BF599DBE69401518624`, 5,683 bytes), and so is Run C's (`42ADE7764EB35537A1C0BFAF85699758D1FED538EF381B1A0954E6FBE4ED1051`, 9,149 bytes); Run D's stderr of revision 2 has the same size as the base's (4,250 bytes) and differs in 3 stack lines, which name the tree (`speech-hxi-f144` for `speech-hxi-f143`) and, in the last, the line of `ProfileChatTab.tsx` (3863 for 3828); Run D of revision 1 was not compared line by line. No existing test file was edited. Peaks were 314 to 582 MB against the 1,024 MB cap.

### Campaign of record

The orchestrator's runner `tools\run_rows_w9.py` (a row counts as killed only when each case its cell names fails, one failing instance of an id being enough; the run must be complete, its stderr log found and no timeout; the baseline needs exit 0), one guarded run per row (`run-w9-campaign-1434.ps1 -Beside`, through `vitest_beside.ps1` as above, with the other lane's guard log `gate-guard-wm2106s2a.log` and gated tree `G:\tmp\gatewt-s2a`: one worker, a 1,024 MB tree cap and 290 s), a row running the test file or files its spec names (T1 alone for 6 rows, T1 and T4 for 10, T3 alone for 8, T2 alone for 4, T2 and T4 for 2 and T4 alone for 11; the baseline runs all four), the file restored and hashed after each run, on the scratch tree `speech-hxi-f144` with the 9 files of revision 2 in place, **beside** that gate (the console's first line reads `beside: True`; the start charge of the 42 runs is 42.7% to 67% in `vitest-guarded.csv`, bound 85%, and the highest charge 67.1%) (00:42:22Z to 00:51:23Z on 2026-12-25 UTC, the console's start and end lines; record `campaign-ad1434.json`, console `w9-campaign-1434.run.log`, spec `rows-ad1434.json`, oracle `oracle-w9b3\hashes.json`). 42 runs, one at a time: the BASE (T1 to T4, 4 files) passed 39 of 39, and each of the 41 rows of section 6 was killed by every case its cell names (`named_not_failed` is empty in all 41 mutant records (the BASE record has no such field), and `expect_ok` is true in all); 0 restore failures (`restored_hash_equal` is true in all 42), and no run was stopped or refused (`killed_by_limit` is `no` and `refusal_waits` 0 in all 42; each record is complete with its stderr log found, and none reports an unhandled error or a timeout; the console's last line reads `42 runs; restore failures: 0; runs not as expected: []`). Each row run took 2.9 s to 27.2 s (the slowest is row 33), the baseline 19.5 s, the 42 records' wall time adds up to 541.8 s, and the highest peak was 439 MB (row 30); the rows' peaks run from 337 MB (row 15) to 439 MB and the baseline's is 429 MB.

The 41 rows are the contract's section 6 (CS 16: rows 1 to 14, 36 and 37; CC 3: rows 15 to 17; MV 6: rows 19 to 24; VR 5: rows 25 to 27, 35 and 42; PC 11: rows 28 to 34 and 38 to 41), each a one-line scratch edit of the file the row names; their `old` text occurs once in the emitted file. Rows 41 and 42 are new in revision 2: row 41 removes BF-300's existing host filter (`if (event.agent_id && event.agent_id !== agentId) return;`, not a line of this change) and is killed by P12 alone, which shows that P12 tells the two kinds of speech apart; row 42 (`const cueKind = callStatus;`, the cue not released during a clip) is killed by V7 alone. 127 failed instances in all; 17 rows fail one case. **14 rows fail more cases than their cell names**, by the record's `failed_names` against the spec: row 2 also fails S8 and S9; row 4 S4; row 5 P4; row 7 S11; row 9 P12; row 10 S11 and S6; row 16 V6; row 23 (the supplied 1:1 call status ignored) fails 19 cases, 17 beyond M1 and P1: M2 to M4 and P2, the five P3 instances, P4 to P8 and P10 to P12; row 25 (the eyes written on every frame) V7 as well; rows 28 and 29 P12 as well; row 31 P12, the five P3 instances, P4 and P5; row 33 P2 as well (the five P3 instances are named); and row 34 P2, P5, P7, P8, P10 and P12. The causes were not examined. The contract's section 6 names what has no row: the local press-to-talk's `spoken` argument (PC-E15) and `callReplied = true` for a system note (PC-E8), because no case drives them; the turn's place inside the `try` (PC-E7), which only a store publication that throws would show; `setCallMicOn(false)` in the cleanup (PC-E13), which matters only when the controller's `inactive` was coalesced; and the look of the pulse and the pose sizes, which the browser check judges. The table is `campaign-table-ad1434.md`, made from the record by `tools\campaign_table_w9.py` (42 records; problems: 0): one row per run, with the cases that failed (the named killer in bold).

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE | none (baseline: T1 to T4 (the new test files)) | none | 39 passed (39) | none |
| 1 | `ui/src/components/profile/callStatus.ts` | S1 | 1 failed, 10 passed (11) | **S1** |
| 2 | `ui/src/components/profile/callStatus.ts` | S1, P1 | 4 failed, 23 passed (27) | **P1**, **S1**, S8, S9 |
| 3 | `ui/src/components/profile/callStatus.ts` | S1, S9 | 2 failed, 9 passed (11) | **S1**, **S9** |
| 4 | `ui/src/components/profile/callStatus.ts` | S1, S3, P1 | 4 failed, 23 passed (27) | **P1**, **S1**, **S3**, S4 |
| 5 | `ui/src/components/profile/callStatus.ts` | S1, S3, P1 | 4 failed, 23 passed (27) | **P1**, P4, **S1**, **S3** |
| 6 | `ui/src/components/profile/callStatus.ts` | S1, S6, P3 x5 | 7 failed, 20 passed (27) | **P3-blank**, **P3-empty**, **P3-network**, **P3-placeholder**, **P3-refusal**, **S1**, **S6** |
| 7 | `ui/src/components/profile/callStatus.ts` | S1, S7, P5 | 4 failed, 23 passed (27) | **P5**, **S1**, S11, **S7** |
| 8 | `ui/src/components/profile/callStatus.ts` | S1, S5, P1, P2 | 4 failed, 23 passed (27) | **P1**, **P2**, **S1**, **S5** |
| 9 | `ui/src/components/profile/callStatus.ts` | S1, P7, P8, P10, P11 | 6 failed, 21 passed (27) | **P10**, **P11**, P12, **P7**, **P8**, **S1** |
| 10 | `ui/src/components/profile/callStatus.ts` | S5, S7, S10 | 5 failed, 6 passed (11) | **S10**, S11, **S5**, S6, **S7** |
| 11 | `ui/src/components/profile/callStatus.ts` | S7, S11, P5 | 3 failed, 24 passed (27) | **P5**, **S11**, **S7** |
| 12 | `ui/src/components/profile/callStatus.ts` | S6 | 1 failed, 10 passed (11) | **S6** |
| 13 | `ui/src/components/profile/callStatus.ts` | S9 | 1 failed, 10 passed (11) | **S9** |
| 14 | `ui/src/components/profile/callStatus.ts` | S2, P2 | 2 failed, 25 passed (27) | **P2**, **S2** |
| 15 | `ui/src/components/profile/callStatusCues.ts` | V1, V2 | 2 failed, 5 passed (7) | **V1**, **V2** |
| 16 | `ui/src/components/profile/callStatusCues.ts` | V1, V3 | 3 failed, 4 passed (7) | **V1**, **V3**, V6 |
| 17 | `ui/src/components/profile/callStatusCues.ts` | V1 | 1 failed, 6 passed (7) | **V1** |
| 19 | `ui/src/components/profile/MeetingView.tsx` | M3 | 1 failed, 4 passed (5) | **M3** |
| 20 | `ui/src/components/profile/MeetingView.tsx` | M1, M2, M3 | 3 failed, 2 passed (5) | **M1**, **M2**, **M3** |
| 21 | `ui/src/components/profile/MeetingView.tsx` | M3 | 1 failed, 4 passed (5) | **M3** |
| 22 | `ui/src/components/profile/MeetingView.tsx` | M5, P9 | 2 failed, 19 passed (21) | **M5**, **P9** |
| 23 | `ui/src/components/profile/MeetingView.tsx` | M1, P1 | 19 failed, 2 passed (21) | **M1**, M2, M3, M4, **P1**, P10, P11, P12, P2, P3-blank, P3-empty, P3-network, P3-placeholder, P3-refusal, P4, P5, P6, P7, P8 |
| 24 | `ui/src/components/profile/MeetingView.tsx` | M4 | 1 failed, 4 passed (5) | **M4** |
| 25 | `ui/src/components/profile/CrewVRM.tsx` | V3, V4, V6 | 4 failed, 3 passed (7) | **V3**, **V4**, **V6**, V7 |
| 26 | `ui/src/components/profile/CrewVRM.tsx` | V2 | 1 failed, 6 passed (7) | **V2** |
| 27 | `ui/src/components/profile/CrewVRM.tsx` | V3 | 1 failed, 6 passed (7) | **V3** |
| 28 | `ui/src/components/profile/ProfileChatTab.tsx` | P7 | 2 failed, 14 passed (16) | P12, **P7** |
| 29 | `ui/src/components/profile/ProfileChatTab.tsx` | P7 | 2 failed, 14 passed (16) | P12, **P7** |
| 30 | `ui/src/components/profile/ProfileChatTab.tsx` | P6 | 1 failed, 15 passed (16) | **P6** |
| 31 | `ui/src/components/profile/ProfileChatTab.tsx` | P1 | 9 failed, 7 passed (16) | **P1**, P12, P3-blank, P3-empty, P3-network, P3-placeholder, P3-refusal, P4, P5 |
| 32 | `ui/src/components/profile/ProfileChatTab.tsx` | P3-empty, P3-blank, P3-placeholder | 3 failed, 13 passed (16) | **P3-blank**, **P3-empty**, **P3-placeholder** |
| 33 | `ui/src/components/profile/ProfileChatTab.tsx` | P1, P3 x5 | 7 failed, 9 passed (16) | **P1**, P2, **P3-blank**, **P3-empty**, **P3-network**, **P3-placeholder**, **P3-refusal** |
| 34 | `ui/src/components/profile/ProfileChatTab.tsx` | P1 | 7 failed, 9 passed (16) | **P1**, P10, P12, P2, P5, P7, P8 |
| 35 | `ui/src/components/profile/CrewVRM.tsx` | V6 | 1 failed, 6 passed (7) | **V6** |
| 36 | `ui/src/components/profile/callStatus.ts` | S11 | 1 failed, 10 passed (11) | **S11** |
| 37 | `ui/src/components/profile/callStatus.ts` | S2, P3-blank | 2 failed, 25 passed (27) | **P3-blank**, **S2** |
| 38 | `ui/src/components/profile/ProfileChatTab.tsx` | P10 | 1 failed, 15 passed (16) | **P10** |
| 39 | `ui/src/components/profile/ProfileChatTab.tsx` | P11 | 1 failed, 15 passed (16) | **P11** |
| 40 | `ui/src/components/profile/ProfileChatTab.tsx` | P11 | 1 failed, 15 passed (16) | **P11** |
| 41 | `ui/src/components/profile/ProfileChatTab.tsx` | P12 | 1 failed, 15 passed (16) | **P12** |
| 42 | `ui/src/components/profile/CrewVRM.tsx` | V7 | 1 failed, 6 passed (7) | **V7** |

**The first campaign** (revision 1, the Builders' files; superseded) ran 40 runs on `speech-hxi-f144` through `vitest_guarded.ps1`, not beside a gate (`beside: False`; 23:28:05Z to 23:35:45Z on 2026-12-24; record `campaign-ad1434.r1.json`, console `w9-campaign-1434.r1.run.log`, table `campaign-table-ad1434.r1.md`; start charge 39.4% to 47.1%): the baseline passed 37 of 37, each of the 39 rows was killed by every case its cell names, 0 restore failures, 118 failed instances, highest peak 449 MB. The revision 2 campaign above is the one of record for the committed files.

### Type check, the whole UI suite and the browser

- `npx tsc -b`, revision 2: exit 0 in 22.3 s through `tools\tsc_guarded.ps1` (milestone `w9-1434r2`, label `tsc-w9-1434r2`; a 2,048 MB tree cap and 300 s; peak 1,443 MB; the log `w9-tsc-1434r2.log` reads "charge 60.1% (bound 88%), gate running True"; the row of `tsc-guarded.csv` is stamped 2026-12-25 00:42:21 UTC with the highest charge 61.2%, and the run started at 00:41:57Z by the root process's start; `tsc-w9-1434r2-20261224-174157.out.txt` and its `.err.txt` under `C:\Users\seang\AppData\Local\Temp\hxi-capped` are both empty). It ran in the scratch tree `speech-hxi-f144` (`run-w9-repair-chain.ps1`, `-Dir` its `ui`), whose 9 files equal the committed ones, and it ran while the other lane's gate was running. The M2a and M2b commit messages record the same result.
- `npx tsc -b`, revision 1: exit 0 in 23.3 s through the same wrapper (milestone `w9-1434`, label `tsc-w9-1434`; peak 1,499 MB; start charge 44.2% and highest 45.7%; the row is stamped 2026-12-24 23:40:27 UTC and its output files, stamped 16:40:03 local, are empty). No console of that run was saved and the row names no tree, so the tree is the orchestrator's statement (the scratch tree with revision 1's files); it is superseded by the run above.
- **The whole UI suite, two shards, on the branch tree before the second merge of main:** both shards passed, one worker each, through the orchestrator's runner (`run_suite_bf1089.ps1`, which also compares the live archive file before and after) under `suite_beside.ps1`, beside the other lane's broad gate `ad1390-s01` (one guarded Vitest process, the runner's own 2,560 MB tree cap and 900 s wall, and the wrapper's watcher on that gate's guard log with a 1,700 MB limit; the START note is comment `8053969516` on #2173 and the END note `8054514940`; the guard log never warned), on the branch tree `speech-hxi-f142` at HEAD `3ae6e34fa`, which holds both changes of the pair (the `ui/` tree `c3fe2a3f162368b37a1af69323bff7471def988a`, which the first merge of `origin/main`, at `3c85daf08`, left as it was, the merged changes touching nothing under `ui/`; the second merge, described next, does change it): shard 1 of 2 293 files and 3,677 tests passed in 773.6 s by the runner's report (Vitest's own duration 764.29 s; peak 1,368 MB by the runner and 1,537 MB by the wrapper's samples of the whole process tree; 02:54:28Z to 03:07:25Z on 2026-12-25) and shard 2 of 2 293 files, 3,449 tests passed and 1 skipped in 680.3 s (Vitest 672.54 s; peak 1,485 MB and 1,659 MB; 03:07:26Z to 03:18:50Z); together all 586 test files under `ui/src` (a count by name of the `.test.ts`, `.test.tsx`, `.spec.ts` and `.spec.tsx` files made with `git ls-files` after the runs) and 7,126 tests passed with 1 skipped (the base's 580 files and 7,077 tests passed with 1 skipped, in the Build notes of BF-1130, plus the six new files and 49 new cases of the two changes: this change's 4 files and 39 cases and AD-1435's 2 files and 10); the live archive file was unchanged each time. A first attempt at this chain, with no gate running (`run-w9-measure.ps1`, 02:36Z), was stopped by the orchestrator at 02:39:40Z when the other lane's pre-start note named its quiet period: its `tsc -b` of the merged branch tree (exit 0 in 30.6 s, peak 1,374 MB; the row `w9-cand` of `tsc-guarded.csv`) stands as the type check of the merged tree, and the shard it had started, after about 2.5 minutes, was discarded.
- **The second merge of main (BF-1132).** After the runs above, main moved by one pull request: #2266 (BF-1132, the Personnel and Profile writes send the page's crew-scope token), merge commit `138cdf167528edd7f8481cec32d524f80935a508`. It was merged into the branch as `2864fffa418daf60c3cf6403d4869f494006eb84`, before the documents commits (`git merge-tree` reported it clean; no conflict, because this branch had added no tracker entry yet). Against `3c85daf08`, the first merge's main, it changes 23 files: 18 under `ui/` (the Personnel panels, `AgentProfilePanel.tsx`, `CapabilityPanel.tsx`, `ProfileHealthTab.tsx`, `accessDraft.ts` and their tests: 10 production files and 8 test files), BF-1132's build prompt, PROGRESS.md, DECISIONS.md and the ledger pair. None of those 23 paths is one of the 18 that the branch changed against the same base before the documents commits (16 under `ui/` and the two contracts). The merge does change the `ui/` tree, from `c3fe2a3f162368b37a1af69323bff7471def988a` to `6e24214a31e813b8b47325ec5fc97a904169c1ab`, so **the type check, the two whole-suite shards and the Chromium runs described here are of the tree before this merge**, and the documents commits leave the merged `ui/` tree as it is. The merged tree's own evidence is in the pull request text (a type check of the merged tree and a Vitest run of every test that imports a file either side changed, made after the merge) and in CI's `ui-tests` job, which runs `npm run test` (the whole suite) and `npm run build` on the pull request's merge ref.
- **A real browser.** The orchestrator's Chromium runs of the contract's section 12, "Orchestrator, in Chromium", with the real VRM model (`VRM1_Constraint_Twist_Sample.vrm`, served by a route for the avatar URL and never committed), on the base and on the candidate: `ui/e2e/meeting-avatars.spec.ts` and `ui/e2e/audio-output-control.spec.ts`; a 1:1 call with frames of each status at tile scale 1 and enlarged (Heard nods down, Thinking glances up and to the side, Still thinking looks back, the lips move during speech, Listening tilts); reduced motion emulated (the text and the dashed outline, no pulse, no nod); and the tile heights at 390 and 1280 px wide (the 1:1 tile 30 px taller than the base at every scale, a group tile unchanged, the composer on screen): Of this change's own runs, one Playwright process ran at a time through `playwright_beside.ps1`, except for 33 seconds (01:55:24Z to 01:55:57Z) in which a discarded attempt of the orchestrator's own overlapped the probe's run in hand (the END note `8053309551` on #2173 records it, and that a pytest of the other lane ran beside this lane's runs between 01:43Z and 02:04Z); the wrapper stops a run above 3,800 MB, after 12 minutes or at a new warning of the guard log it watches, and never did. The watched guard log was that of the other lane's finished gate `wm2106s2a` for the runs before this lane's gate `hxi-bf1132` started (the existing specs on the candidate, the AD-1435 probe and the probe's first four runs below), and this lane's own `hxi-bf1132` guard log from 01:44Z on (the probe's last three runs and every base run). The lab tree is `speech-hxi-lab1312s3`, made equal to the tree under test by `sync_lab_s4.ps1` (it proves every file by SHA-1): the candidate at HEAD `c4ddab86c` (980 and 51 files for `ui/src` and `ui/e2e`; the `ui/` tree `c3fe2a3f162368b37a1af69323bff7471def988a`, the tree before the second merge of `origin/main`) and the base, main `267615180` (971 and 51 files; the `ui/` tree `f883a084ef4c54231e1e9c91a552f5b9519e160b`). Every request was answered inside the browser (stubs and routes; the hygiene record of every test after the probe's first run lists no denied and no escaped request, socket or browser error). **1, the two existing specs.** `meeting-avatars.spec.ts` admits only the origin `localhost:5173` (its own route refuses every other), so it ran on port 5173 under a lab config of the orchestrator's with an empty proxy, together with `audio-output-control.spec.ts`; a first attempt on port 5235 failed in that harness (8 failed, 1 passed, 29 s) and is discarded. On the candidate 7 passed and 2 failed (run `w9-avatars-cand`, started 01:00:40Z, 109 s, peak 1,760 MB); on the base the same 7 passed and the same 2 failed (run `w9-avatars-base`, started 02:16:27Z, 123 s, peak 1,742 MB): `bounds telemetry and recovers asset errors` at 1440px and at 430px, each expecting the title `Loading STT model: 25%` and receiving the title `Loading STT model Xenova/whisper-tiny.en` followed by one ellipsis character, which is the record F232 on #2034 (filed 2026-12-16); so no case differs from the base. **2, the probe.** `ad1434-probe.spec.ts` (1,628 lines; sha256 beginning `5AAF571F2AA0`; a lab file of the orchestrator's, not part of the change), with its Playwright and Vite configs, in two projects (`w390`, 390x844, and `w1280`, 1280x800), on port 5233, with the real VRM `VRM1_Constraint_Twist_Sample.vrm` (10,776,032 bytes; the VRM 1.0 sample of `pixiv/three-vrm`, kept in a scratch directory outside the repository and served by a route for the avatar URL, never committed; the page logged "AD-721 VRM loaded" and requested it once in each setup, status and reduced-motion test; the `heights` tests used badges, with no VRM URL, on both trees), Chromium 148.0.7778.96 with WebGL 2.0 through ANGLE on Direct3D11. Its tests: a setup check (the avatar renders and the speech seams reach listening, heard and speaking), `heights`, `statuses at tile scale 1`, `statuses at tile scale 2` and `reduced motion`. The harness has no audio (the isolation denies `getUserMedia`, `AudioContext` and `Worker`), so the statuses are reached through fakes at the same edges as T4: a route serves a speech-to-text stub whose transcript goes to the controller's own listener, the microphone and speech-model statuses are published into the real stores, and a recorder stands in for `speakResponse` with its event emitter exposed; the transcript is hidden for the status tests, because with it shown the call view is a small scroll region (below). A frame with no cue is judged by its RMS distance to the nearest of about 40 idle frames at least 0.6 s away (the idle frames span 13.5 to 14.1 s, so that they cover the 10.5 s head sway); a cue must be at least twice the idle spread (the p90 of the same distance over the idle frames) and at least 3. Runs (label prefix `w9-ad1434-cand-`; the time is the first sample of the run's CSV file, then the seconds the wrapper reports and the peak of the process tree): `p0` 01:12:57Z, 20 s, peak 2,421 MB, failed on the probe's own fixture (`POST /api/audio/tts-playback` was denied; repaired in the probe); `p0-r2` 01:17:23Z, 18 s, passed; `heights` 01:18:02Z, 34 s, 2 passed; `s12-w390` 01:19:03Z, 83 s, 2 failed on the probe's own baseline (one that covered 0.37 s of the 10.5 s sway; repaired in the probe, as were the nod bursts and the mouth-band metric); `s1-w390` 01:44:14Z, 72 s, peak 2,307 MB; `s2red-w390` 01:54:17Z, 103 s, peak 2,343 MB; `s2red-w1280` 02:07:52Z, 100 s, peak 2,542 MB. No product file was touched and no threshold was relaxed. **The cues** (RMS against the nearest idle frame; the bound is twice the idle spread): at scale 1, 390 px (idle p90 5.47, bound 10.93): Listening 13.79, the Listening nod up to 16.71, Thinking 13.89, Still thinking 14.67 and back at 2.43, Failed 2.53, and the Heard nod peaking at 19.08 about 0.4 s after the words and back at 2.75; at scale 2, 390 px and 1280 px (idle p90 6.18 and 6.25, bounds 12.35 and 12.50): Listening 15.52 and 15.54, the Listening nod up to 18.84 and 18.84 about 5.5 s in, Thinking 16.13 and 16.51, Still thinking 16.36 and 16.37 and back at 2.70 and 2.25, Failed 2.25 and 1.60, and the Heard nod peaking at 20.05 (0.40 s after the words) and 19.96 (0.50 s); the 1:1 tile is 350 px in every status, and the text, `data-call-status`, ring, announcement and `aria-hidden` reads are as the contract says. **Reduced motion** (scale 1): the Thinking frames measure 3.93 and 4.27 (390 px) and 3.27 and 4.46 (1280 px) against bounds of 10.78 and 10.68, and the same test with motion allowed measures 13.24 and 13.22, then 13.18 and 13.25, so the check tells the two apart: the Thinking text and the dashed outline stay with no animation, the motion-allowed control animates `meetingThinkingPulse` at 3.2 s, and Speaking keeps its solid ring with no animation. **Heights** (both projects, on the base by the same test, run `w9-ad1434-base-heights`, ended 02:20:38Z, 37 s, 2 passed): the 1:1 tile is 160, 320 and 480 px at scales 1, 2 and 3 on the base and 190, 350 and 510 px on the candidate (30 px more, the status line being 26 px), a group tile is 160, 320 and 480 px on both and has no status line, and the composer stays where it was (y 609 at 390x844 and 643 at 1280x800 on both trees). **The lips**, which are the existing lip sync (the cue code writes no mouth shape): not conclusive by the probe's pixel threshold (peak mouth-band RMS 11.5 at scale 1 and 14.5 at scale 2 at 390 px and 13.6 at 1280 px, against needs of 18.2, 18.4 and 18.8; the frame-to-frame steps pass at scale 2 and fail at scale 1, 12.9 against 14.8), with the harness having no audio; the two lip checks are the only soft assertions that failed in the last three runs (`s1-w390`, `s2red-w390` and `s2red-w1280`), and the threshold was not changed. **What I saw:** I opened the frames `thinking-scale2`, `context-thinking-scale2`, `heard-b00-scale2`, `heard-b04-scale2`, `failed-scale2`, `still_thinking-back-scale2` and `speaking-a`, `-d` and `-h` at 390 px in `chromium-w9\ad1434`: the dashed amber outline while Thinking (and still while Still thinking, with the eyes back at the viewer), the head turned and the eyes up and aside, the head lowered at the Heard nod's peak against its first frame, no ring and a neutral face for Failed, and the solid orange ring while Speaking with the mouth open in two frames and nearly closed in one. **A finding for #1874 and the live check:** in the probe's stubbed page and default call-window layout, with the transcript shown, the call view (`MeetingView`, `flex: 1; min-height: 0; overflow-y: auto`) is 59 px tall at 390x844 and 93 px at 1280x800 on the base and on the candidate alike (client heights 58 and 92), so in that layout the 1:1 tile, its avatar and its status line are mostly below the fold until the call window is made taller or the transcript is hidden (the probe hides it); at 390 px and scale 3 the tile shrinks to 336 px wide. **Not run:** `statuses at tile scale 1` at 1280 px, the setup check at 1280 px (its setup is recorded by the other 1280 px runs: the avatar in view 5 of 5, the VRM served once, a clean hygiene record), the status runs at scale 3, with the transcript shown or in a group call (a group tile appears only in `heights`), a press-to-talk, and real audio-driven lips.
- **Reach.** Ordinary: a 1:1 call in the main HXI window, the compact app and the mobile shell (the three mounts of `ProfileChatTab`) shows the crew member's status on the tile and in the avatar's head and eyes; a group call keeps its tiles' size, ring and dimming and shows only who speaks, and its avatars get `idle` or `speaking`, whose pose is rest, so nothing writes their eyes. The popout avatar does not follow the status (#1874). Validated in jsdom (the cases fake the speech, microphone and voice-activity modules and, in T4, the avatar; T3 reads the numbers written to doubles of the VRM), with the Chromium result in the paragraph above; live reach was not measured, and the Captain's live check (the contract's section 12: in a 1:1 call, speak and see at once that the words were heard and a reply is coming; talk over a reply; try a group call; try with animation effects off) is his to run after he rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R; no vessel restart).

### Review

Each review is a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builders, `claude-sonnet-5.5`, and from the Architect, `claude-opus-5-6`), read-only, by reading and searches: two of the contract and two of the built candidate. Each report's header, or the brief of this change, holds its agent id and its seconds.

- **The design and draft** (the Architect, one read-only consult for both changes, call `w22-w9`; models `claude-haiku-5-5` and `claude-opus-5-6`, effort high, exit 4 because 9 read commands were denied, and the answer stands; request of 15,776 bytes, answer `architect-wave22-w9.out.txt` of 128,148 bytes): a pure `deriveCallStatus` and a hook `useCallStatus` give a 1:1 call's crew member one status; the tile's text and ring and the avatar's head and eyes all read it; the mapping to `bodyState` is recorded for #1874 and not wired (the rejected alternatives are in the DECISIONS entry). `scripts/ad_ceiling.py` printed ceiling AD-1433 in the consult (its section 3: next AD-1434), the orchestrator's own run of it at 20:56Z printed the same, and AD-1434 and AD-1435 were claimed on #2173 (comment `8046146693`, 20:56:53Z, which records that run); the plan is comment `8046895312` on #2261 (21:30:12Z). The saved draft is `prompt-ad1434.r0.md` (83,946 bytes, 1,956 lines by `Get-Content`; stamped 20:56:01Z); its header estimated 32 new cases.
- **Contract round 1** (the whole contract, revision 0; brief `review-ad1434-contract-brief.md`, report `review-ad1434-contract-report.md` saved at 21:33:11Z; agent `078446d5-24a1-478b-b581-d4f83811dd23`, 1,501 s): `NOT READY`, eight findings, `Size findings: 0`; four of its 11 properties held and seven did not hold in full. 1 (P2, ordinary; MV-E8, VR-E5): group avatars would lose the signal-driven `lookUp`, because writing a zero look every frame makes three-vrm clear it. 2 (P2, ordinary; PC-E4): a browser capture attempt was reported as a live microphone. 3 (P2, ordinary; CS): changing between live calls kept the old turn and its timers. 4 (P2, ordinary; `isNoReplyLine`): a whitespace-only answer was treated as a reply. 5 (P2, ordinary; section 12): the required batch did not meet the repository's batching rule. 6 (P3, ordinary; VR-E4): the cue buffers were allocated on every render. 7 (P2, injected-only; PC-E7): a store publication that throws before the request left a pending status with no request. 8 (P3, injected-only; T4): unmatched requests got successful fixture answers.
- **The Architect's revision 1** (`w22-w9-ad1434-rev1`, 21:34:10Z to 21:42:02Z by its console file `consult-w22-w9-ad1434-rev1.console.txt`, `claude-opus-5-6`, effort high, exit 0, no denial, peak 264 MB; request `architect-wave22-w9-ad1434-rev1.req.md` of 11,082 bytes, answer `architect-wave22-w9-ad1434-rev1.out.txt` of 46,194 bytes; 62 exact-text patches applied mechanically, each OLD text once; the saved result `prompt-ad1434.r1.md`, stamped 22:02:21Z): seven findings adopted and one answered. 1 adopted with a different fix, in VR-E5 (the eyes are written only while the cue or the last written angle is away from rest, which fixes both tiles and keeps `speaking` for #1874; case V6, rows 25 and 35). 2 adopted: Listening is the open mic only (armed, its microphone `open`, a speech model neither `idle` nor `error`) and a press-to-talk never shows it (cases P10 and P11, rows 38 to 40). 3, 4, 6 and 8 adopted (a cleanup keyed on the call and thread, S11, rows 11 and 36; trimmed-empty text is no reply, P3-blank, row 37; the buffers made with `??=`; a fixture that matches method and URL exactly and asserts that nothing was unmatched, which found two requests the old table missed, `GET /api/config` and `GET /api/threads/dm`). 5 answered: the pairing stays, by the Captain's direction. 7 fixed in the code (the turn begins as the first statement of the request `try`; a throwing publication still leaves `sending` stuck, which is existing and recorded in section 9). The build split into two slices (a: CS, CC, VR with T1 and T3; b: MV and PC with T2 and T4), so that each slice typechecks. The counts went to 37 cases, 34 edit blocks and 39 active rows.
- **Contract round 2, the delta** (revision 1 against revision 0; brief `review-ad1434-contract-r1-brief.md`, report `review-ad1434-contract-r1-report.md` saved at 21:59:48Z; agent `8a571009-25fe-4d78-af2e-9022b4761f8b`, 888 s): `READY`, `Size findings: 0`. Its six properties held by reading: the earlier findings and their boundary contracts (the eye consumer, the microphone consumer and the settlement trace with its recorded exceptions); the new and changed cases; the mutation table; the Builder split, milestones and reach; the claims and the revision's consistency; and the scope. The c0b commit (22:03:12Z) holds this revision.
- **The Builders** (fresh `claude-sonnet-5.5` agents, one phase each, on revision 1: M1a `9998884d-447e-4f22-b574-5da37337ef96`, M2a `e5448f1a-671e-48bd-8d9d-4fd950f34d93`, M1b `8fbbd45b-4d58-457c-9e8b-97ce8a711025`, M2b `c69f0be0-9f9c-4390-8dc9-59ee7014977a`; their briefs `builder-ad1434-m1a-brief.md` (9,858 bytes), `-m2a-` (16,526), `-m1b-` (10,451) and `-m2b-` (17,457)) worked in the scratch tree `speech-hxi-f144` and produced revision 1's nine files, the `oracle-w9b2` set (see Departures).
- **Candidate round 1** (the staged change in `speech-hxi-f144` on HEAD `267615180`, 9 files, 1,270 insertions and 15 deletions, index tree `1f5158acd8b816646928c5618108e2a62faf71d6`; brief `review-ad1434-candidate-brief.md`, report `review-ad1434-candidate-report.md` saved at 00:02:50Z on 2026-12-25 UTC; agent `0479043a-7ad5-41bf-ae5b-f4005ca2c7b5`, 835 s by the agent list): `NOT READY`, four findings, `Size findings: 0`; of its 12 properties six held and six did not hold in full. 1 (P2, ordinary): Listening was shown while another named member's speech plays, because `ProfileChatTab.tsx:796` discards speech naming another agent, so `ttsActive` stays false. 2 (P3, injected-only reach established): cue easing and eye writes continued while a clip played (a search for `bodyState\s*=` in `ui/src` found no match, so ordinary reach was not established). 3 (P3, injected-only): an exception after the reply was classified settled the turn as a success. 4 (P4, ordinary test reach): V5 checked its premise after the comparison.
- **The Architect's revision 2** (`w22-w9-ad1434-rev2`; csv samples 00:05:44Z to 00:09:29Z on 2026-12-25 UTC and the answer's log stamped 00:09:30Z, `claude-opus-5-6`, effort high, exit 0, no denial, peak 248 MB; request `architect-wave22-w9-ad1434-rev2.req.md` of 8,187 bytes, answer `architect-wave22-w9-ad1434-rev2.out.txt` of 23,574 bytes; 30 exact-text patches; the saved result `prompt-ad1434.md`) decided four points. **1, overruled:** the tile's claim is true and only the rule's reason was false. The open mic takes words while another member's speech plays: for an armed controller holding a non-empty transcript it owns, the controller drops the words only when `canListen()` is false (`conversationController.ts:616-620` returns earlier only for lost ownership, empty text and an inactive controller, none of which P12 has), `canListen` reads `ttsActiveRef`, and speech naming another member never sets it, so the words are posted as this call's turn, and #2261 defines Listening as "the open mic is live and no reply is pending". Rule 7 was corrected and no state was added; hiding Listening would conceal a live microphone and would need a second speech subscription with its own timers. The real defect is older: the echo gate does not know about the other member's voice, so the open mic can take that voice as the Captain's words (ordinary reach; to be filed as its own bug). New case P12 pins the equivalence and row 41 is its mutant. **2, adopted, but the cue is released, not frozen:** freezing would leave the eyes at 45 and 35 degrees for as long as clips play; the change is `const cueKind = clipActive ? undefined : callStatus;` in VR-E5, with case V7 and row 42. **3, recorded, not fixed:** the proposed one-line fix would make the tile false, because the reply was already read; only rule 5's "a throw" was too wide, now "a throw before the reply is read". **4, adopted:** V5's premise comes first, and section 4 says what V4 and V5 kill and do not kill. The totals: production edit blocks 34, new files 6, test-file edit blocks 0, active rows 41 (numbered to 42), cases 39. The Architect's list of what it did not verify names that V7 and P12 had not been run, that echo cancellation was not checked, and that a search for an existing issue on the echo gate's blind spot returned nothing and should be repeated before filing.
- **Candidate round 2, the delta** (revision 2's four changed files, `repair-ad1434-r2.diff`; the staged change in `speech-hxi-f144`, 9 files, 1,315 insertions and 15 deletions, index tree `2bdf5b932646d5087df81fdca93f491da3aa176e`; brief `review-ad1434-candidate-r1-brief.md`, report `review-ad1434-candidate-r1-report.md` saved at 00:25:40Z; agent `62a7c1a3-dea0-4f90-b609-33e0085fa28e`, 606 s by the agent list): `NOT READY` with one P4 and `Size findings: 0`. Of the four decisions, 1 (Listening during another member's speech) is verified: the reviewer no longer calls the tile's claim false, and it notes that P12 pins the inherited gate distinction and must change when the gate is repaired; 2 (the clip release) is verified by source trace (not executed); 3 is not verified as universally worded; 4 (V5's order) is verified. The P4: the contract said that a throw after the reply was read settles as replied, but a failure-line reply keeps `callReplied` false (`ProfileChatTab.tsx:2424`) and a later throw keeps that classification, so the turn stays failed; the repair was to describe the retained reply classification in sections 5, 9 and 10, with no production change. The reviewer also said to keep the Architect's recorded follow-ups (below). **The orchestrator made that wording repair as prescribed, with no third round:** the contract's `Revised by` line says so (stamp of the saved revision 2: 00:28:17Z).

### Departures

None from the contract's blocks: the 9 files equal the oracle's stage final (revision 2). Four Builders (fresh `claude-sonnet-5.5` agents, one phase each, the ids and briefs under Review) worked on revision 1 in the scratch tree `speech-hxi-f144`; their own reports were not saved as files, so what these notes say of their work comes from the saved records and from commands run when the notes were drafted. **Revision 2's repair had no Builder:** the four changed files (`CrewVRM.tsx`, `ProfileChatTab.tsx`, T3 and T4) were copied from the checker's emitted tree `oracle-w9b3\final` into `speech-hxi-f144` by `tools\copy_verified.ps1` after their sha256 equalled the oracle's, and the committed files were copied from `speech-hxi-f144` into the branch tree by the same tool; the tool's `copy` and `ok` lines are in the orchestrator's console only, so this states the rule, not a record.

Departures of the process. First, every focused Vitest, campaign and type-check run before the commits was made by the orchestrator, none by the Builders, in the scratch trees `speech-hxi-f143` (the base) and `speech-hxi-f144`, and the records I read name no such run in the branch tree; the type check of the merged tree and the two whole-suite shards were the orchestrator's, in the branch tree `speech-hxi-f142`, after the commits; the Chromium runs were made after the commits, in the lab tree `speech-hxi-lab1312s3` (made equal to the candidate or to the base): the existing specs' runs and the base's height control by the orchestrator, and the seven candidate runs of the probe by a Builder (`claude-sonnet-5.5`) in a host window the orchestrator opened. Second, the host was shared: revision 1's runs (2026-12-24, 23:09Z to 23:40Z) went through `vitest_guarded.ps1` and `tsc_guarded.ps1`, not through the beside-a-gate wrapper (the campaign's console reads `beside: False`; the START note of that window, whose draft file is stamped 23:08:26Z, says the other lane's gate `vision1` had ended at 22:33Z and that its `pytest` and two Architect consults were running; no later record of a gate in the window was read), while revision 2's red-first and green runs, its type check and its campaign (2026-12-25 UTC, 00:39Z to 00:52Z) ran beside the other lane's gate `wm2106s2a`, which makes their memory and time figures not comparable with revision 1's (the start charges run 42.7% to 67% against 39.4% to 47.1%). Third, the pairing with AD-1435 in one pull request and one gate is the Captain's direction, not a coupling, as the contract's section 12 says; the finding of contract round 1 that the pairing did not meet the batching rule was answered by that direction. Fourth, the committed contract is revision 1 and the code commits are revision 2's emitted files: the commit messages of M1a to M2b say so, and the documents commit brings the contract to revision 2. Fifth, the wording repair of revision 2 was not read by a reviewer: the delta review prescribed it and the contract's `Revised by` line records that no third round was run. Sixth, the candidate reviews read the staged change in `speech-hxi-f144`, not the four commits; the nine files of the commits equal the oracle's (above). Seventh, the brief of the documents' draft gives the end of revision 2's consult as 00:09:31Z by the wrapper's lines, but no console file of that consult was saved; the csv's last sample is 00:09:29Z and the answer's log is stamped 00:09:30Z.

### Findings recorded

- **Nothing from the candidate reviews is left unanswered:** finding 1 of round 1 was answered by correcting rule 7 (the older defect is recorded below), finding 2 was adopted as a release, finding 4 was adopted, finding 3 is recorded, and round 2's one P4 was repaired as a wording change.
- **To file after the merge (the orchestrator files it on #2034; not a new issue here):** the open mic's echo gate (`canListen`) does not count speech that names another member, nor speech that was already playing when the chat tab mounted, so another member's late reply can be taken as the Captain's words (existing, ordinary reach, not a regression of this change; the contract's section 9). Whether echo cancellation removes that voice first was not measured. The fix belongs to the gate; the status follows it when the fix widens `ttsActive`, and P12 and row 41 must change with it.
- **Recorded, not built (the contract's section 9; injected-only unless said):** a throw after the reply was read (a store publication or the speech call) keeps the reply's classification, so a reply with words settles as replied while the transcript also gets "(communication error)", and an empty reply or a failure line stays failed; the reply did come, so "No reply came" would be false for the first, and no case drives it. A store publication that throws at the start of `sendText` leaves `sending` true (existing); no turn has begun, so the tile claims nothing. An open mic whose capture restart throws keeps its arm with no capture (`conversationController.ts:582-591`) while the speech model's status can stay `ready`, so Listening would be wrong until that arm ends; the fix is for the controller to publish `live()`.
- **Follow-ups that are not defects of this change (section 9):** the avatar popout does not follow the call status (#1874; the contract's section 2 records the mapping to `bodyState`: speaking to talking, listening to listening, heard, thinking and still thinking to thinking, idle and failed to idle; it is not wired here); a group call with the chat hidden shows no thinking cue; `MeetingView` calls `usePrefersReducedMotion` after its early return (existing); a press-to-talk call never shows Listening, because `speechInput.ts` reports no start, and showing it truthfully needs a start signal from there.
- **Open for the Captain:** #2261 stays open for his live check, so the pull request says `Refs #2261` (and `Refs #2260`) and carries no closing line.
- **The number and the tracking.** AD-1434 was allocated by the Architect in the consult `w22-w9` after its own run of `scripts/ad_ceiling.py` (ceiling AD-1433; the consult's last sample is 20:55:02Z), then claimed on #2173 (comment `8046146693`, 20:56:53Z, which records the orchestrator's run of the same script at 20:56Z with the same ceiling) and recorded on #2261 (plan comment `8046895312`, 21:30:12Z). It is a capability, so no BF number is involved. The documents commit also edits the LiveKit Agents row of `docs/research/reference-projects.md` (line 91): Last reviewed 2026-12-24, `checked`, "AD-1434 (#2261) Prior Art: agent states" (the contract's section 11).
- **Stated limits** (the contract's sections 2, 8, 9 and 14): Listening is the open mic only; a group call gets no thinking cue; the eye angles are large because the model's range map caps the real movement, so whether the cues read at tile scale 1 is the browser check's to judge (the contract says to report a movement that cannot be seen, or looks wrong, with the frames, and the Architect changes the constants of `callStatusCues.ts`); a failure line the vessel adds later with a new opening would count as a reply, which errs toward saying nothing; and external prior art was read from summaries, not the full papers (the contract's section 14).
