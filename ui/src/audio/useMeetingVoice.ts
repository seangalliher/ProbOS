/** AD-921: thin React wrapper over the meetingVoice sequencer. Injects the
 *  real ``speakResponse`` / ``onSpeechEvent`` / ``stripMarkdownForSpeech``,
 *  gates on the meeting being active AND call audio being enabled, exposes
 *  ``speakingAgentId`` (the AD-923 indicator seam), and supersedes an
 *  in-flight batch when the Captain sends again (generation token -- no
 *  talk-over across re-sends). */

import { useCallback, useEffect, useRef, useState } from 'react';
import { speakResponse, onSpeechEvent, stripMarkdownForSpeech, prewarmTts, flushSpeechQueue } from './voice';
import {
  speakRepliesSequentially,
  createVoiceProfileResolver,
  type PerAgentReply,
} from './meetingVoice';
import { useStore } from '../store/useStore';

export interface UseMeetingVoiceOptions {
  /** True when the active thread's ``metadata.meeting_active`` is set. */
  meetingActive: boolean;
  /** AD-972: the crew participant agent_ids in the room. When the meeting is
   *  active their voice profiles are prefetched (cache-warmed) so the FIRST
   *  reply's TTS is not gated on a cold ``/api/agent/{id}/profile`` fetch. */
  participantAgentIds?: string[];
  /** #1340: the mounting surface's queue-owner key, forwarded to every
   *  utterance this sequencer enqueues so the surface can drop its own backlog
   *  when it unmounts. The sequencer speaks as the REPLY's agent, which in a
   *  room is routinely a peer rather than the host -- so the speaker id cannot
   *  serve as the owner. Bound here rather than pushed into ``MeetingVoiceDeps``
   *  because ownership is the CALLER's fact; the sequencer has no surface. */
  owner?: string;
  scopeKey?: string | null;
}

/** BF-621: optional per-utterance reveal hooks. When supplied, the caller can
 *  show a "{callsign} is speaking…" label for the duration of each utterance
 *  (``onUtteranceStart``) and reveal the reply text once it finishes speaking
 *  (``onUtteranceEnd``) — "hear, then see." Both are gated on the current
 *  generation so a superseded batch (Captain re-send) never reveals stale
 *  text. */
export interface SpeakRepliesHooks {
  onUtteranceStart?: (reply: PerAgentReply) => void;
  onUtteranceEnd?: (reply: PerAgentReply) => void;
  onBatchSettled?: () => void;
  claimSpeech?: (reply: PerAgentReply) => boolean;
  shouldContinue?: () => boolean;
}

export interface UseMeetingVoiceResult {
  /** Speak the AD-914 ``per_agent_replies`` in facilitator (array) order,
   *  one at a time. Self-gates on ``meetingActive && callAudioEnabled``;
   *  no-ops otherwise. Reference-stable. ``hooks`` (BF-621) optionally drive a
   *  speaking label + after-speech text reveal. */
  speakReplies: (replies: PerAgentReply[], hooks?: SpeakRepliesHooks) => void;
  /** The agent currently speaking (``null`` between utterances / when idle).
   *  AD-923 presence-indicator seam. */
  speakingAgentId: string | null;
  /** BF-1025 S2b-4 (#1959): the Captain spoke over the room. Ends the current batch at once, as a newer batch does:
   *  ``speakingAgentId`` clears, ``onBatchSettled`` runs, and the sequencer speaks no later reply of it and reveals none
   *  through ``onUtteranceEnd``. The utterance now playing is the caller's to stop (``stopSpeaking``). Without a batch
   *  it does nothing. Reference-stable. */
  stopReplies: () => void;
}

export function useMeetingVoice(opts: UseMeetingVoiceOptions): UseMeetingVoiceResult {
  const [speakingAgentId, setSpeakingAgentId] = useState<string | null>(null);

  // Hold gating in a ref so ``speakReplies`` can stay reference-stable and be
  // called imperatively from ProfileChatTab's send callback without churning
  // its dependency array (BF-292 stale-closure discipline: read live state at
  // call time, not from closure).
  const meetingActiveRef = useRef(opts.meetingActive);
  useEffect(() => { meetingActiveRef.current = opts.meetingActive; }, [opts.meetingActive]);

  // One generation per batch: a newer batch supersedes the older one so two
  // Captain sends never talk over each other, and a stale onSpeakingChange
  // from a superseded batch can't clobber the current speakingAgentId.
  const genRef = useRef(0);
  const batchSettledRef = useRef<(() => void) | null>(null);
  const mountedRef = useRef(false);
  useEffect(() => {
    mountedRef.current = true;
    return () => { mountedRef.current = false; };
  }, []);
  const resolverRef = useRef(createVoiceProfileResolver());
  // Read at speak time, like every other gate here, so a reference-stable
  // ``speakReplies`` never closes over a stale owner.
  const ownerRef = useRef(opts.owner);
  useEffect(() => { ownerRef.current = opts.owner; }, [opts.owner]);
  const callAudioEnabled = useStore((state) => state.callAudioEnabled);
  useEffect(() => () => {
    genRef.current += 1;
    const hadActiveBatch = batchSettledRef.current !== null;
    batchSettledRef.current?.();
    setSpeakingAgentId(null);
    if (hadActiveBatch && opts.owner) flushSpeechQueue('meeting-context-ended', opts.owner);
  }, [opts.scopeKey, opts.owner, opts.meetingActive, callAudioEnabled]);

  // AD-972: move the cold voice-profile fetch + TTS backend probe OFF the
  // first-utterance critical path. When the meeting opens we prewarm the TTS
  // status probe and prefetch every room participant's voice profile (seconds
  // before any reply arrives), so ``speakRepliesSequentially``'s per-utterance
  // ``resolveProfile`` is a cache hit and the first agent speaks as soon as the
  // synth returns. Keyed on a joined id string so a new array identity each
  // render does not re-run the prefetch. Tier-2: failures cache as the default
  // voice; nothing blocks.
  const participantKey = (opts.participantAgentIds ?? []).join(',');
  useEffect(() => {
    if (!opts.meetingActive) return;
    prewarmTts();
    for (const id of participantKey ? participantKey.split(',') : []) {
      if (id) void resolverRef.current(id);
    }
  }, [opts.meetingActive, participantKey]);

  const speakReplies = useCallback((replies: PerAgentReply[], hooks?: SpeakRepliesHooks): void => {
    let settled = false;
    const settle = (): void => {
      if (settled) return;
      settled = true;
      if (batchSettledRef.current === settle) {
        batchSettledRef.current = null;
        if (mountedRef.current) setSpeakingAgentId(null);
      }
      hooks?.onBatchSettled?.();
    };
    if (!mountedRef.current || !meetingActiveRef.current) {
      settle();
      return;
    }
    // AD-949: gate on the call-scoped ``callAudioEnabled`` (default ON) instead
    // of the Ship's-Computer ``voiceEnabled`` — group/meeting voice is now
    // audible by default in a live call and muted only via the in-call control.
    if (!useStore.getState().callAudioEnabled || !(hooks?.shouldContinue?.() ?? true)) {
      settle();
      return;
    }
    const myGen = ++genRef.current;
    batchSettledRef.current?.();
    batchSettledRef.current = settle;
    setSpeakingAgentId(null);
    if (!Array.isArray(replies) || replies.length === 0) {
      settle();
      return;
    }
    const owner = ownerRef.current;
    const shouldContinue = (): boolean => {
      const active = !settled && genRef.current === myGen
        && mountedRef.current
        && meetingActiveRef.current && useStore.getState().callAudioEnabled
        && (hooks?.shouldContinue?.() ?? true);
      if (!active) settle();
      return active;
    };
    // AD-972: kick off ALL reply profile fetches up front (promise-cached, so
    // this dedupes with the meeting-open prewarm). By the time the sequential
    // sequencer awaits speaker N, its profile is resolved / in-flight — no cold
    // fetch gap between speakers.
    try {
      for (const reply of replies) void resolverRef.current(reply.agent_id).catch(() => undefined);
      void Promise.resolve(speakRepliesSequentially(replies, {
        // ``'narration'`` is ``speakResponse``'s default, so this wrapper changes
        // nothing but the owner it stamps on each entry.
        speak: (text, profile, agentId) => speakResponse(
          text, profile, agentId, undefined, 'narration', owner,
        ),
        subscribe: onSpeechEvent,
        resolveProfile: resolverRef.current,
        strip: stripMarkdownForSpeech,
        onSpeakingChange: (id) => {
          if (shouldContinue() || (id === null && mountedRef.current && genRef.current === myGen)) {
            setSpeakingAgentId(id);
          }
        },
        // BF-621: gen-guard the reveal hooks so a superseded batch never labels
        // or reveals stale text (mirrors the onSpeakingChange guard).
        onUtteranceStart: (r) => { if (shouldContinue()) hooks?.onUtteranceStart?.(r); },
        onUtteranceEnd: (r) => { if (shouldContinue()) hooks?.onUtteranceEnd?.(r); },
        claimSpeech: hooks?.claimSpeech,
        shouldContinue,
      })).then(settle, settle);
    } catch {
      settle();
    }
  }, []);

  const stopReplies = useCallback((): void => {
    batchSettledRef.current?.(); // BF-1025 S2b-4: as a newer batch does; settle clears speakingAgentId
  }, []);

  return { speakReplies, speakingAgentId, stopReplies };
}
