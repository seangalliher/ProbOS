/** AD-1434 (#2261): what a crew member is doing in a 1:1 call, as one value.
 *
 *  `ProfileChatTab` derives it here and hands it to `MeetingView`, where the tile's text, its ring and the avatar's
 *  cues all read it. A status is shown only for a stage this client knows. */
import { useCallback, useEffect, useRef, useState } from 'react';

export type CallStatusKind =
  | 'idle' | 'listening' | 'heard' | 'thinking' | 'still_thinking' | 'speaking' | 'failed';

/** AD-1364: the body states the avatar can have a clip for. */
export type BodyState = 'idle' | 'talking' | 'listening' | 'thinking';

const BODY_STATES: Readonly<Record<CallStatusKind, BodyState>> = {
  idle: 'idle',
  listening: 'listening',
  heard: 'thinking',
  thinking: 'thinking',
  still_thinking: 'thinking',
  speaking: 'talking',
  failed: 'idle',
};

export const bodyStateFor = (kind: CallStatusKind): BodyState => BODY_STATES[kind];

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
