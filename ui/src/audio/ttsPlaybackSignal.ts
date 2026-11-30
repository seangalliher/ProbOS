/* AD-1378 (#1935) S1 item 4 = S2 section 11 item 5: tell the vessel when a spoken reply starts and
 * ends, so the audio floor can keep its own sounds (a lesson's music host) from running over her
 * voice. One contract for the signal (S2 section 8): POST /api/audio/tts-playback, four keys and no more. */
import { jsonPost } from '../utils/crewScopeFetch';
import { onSpeechEvent, type SpeechEvent } from './voice';

export const TTS_PLAYBACK_URL = '/api/audio/tts-playback';
const MAX_EXPECTED_S = 600;

export interface TtsPlaybackSignal {
  stop(): void;
  /** Posting resumes after a 404 or 503 stopped it (the stream restarted, so the vessel may have changed). */
  resume(): void;
}

function expectedSeconds(ms: number | undefined): number | null {
  return typeof ms === 'number' && Number.isFinite(ms) && ms > 0 ? Math.min(MAX_EXPECTED_S, ms / 1000) : null;
}

export function startTtsPlaybackSignal(): TtsPlaybackSignal {
  let halted = false;
  let epoch = 0;

  const post = (agentId: string | undefined, utteranceId: number, state: 'start' | 'end', expectedS: number | null): void => {
    if (halted) return;
    const issuedUnder = epoch;
    void jsonPost(TTS_PLAYBACK_URL, {
      agent_id: agentId ?? null,
      utterance_id: String(utteranceId),
      state,
      expected_s: expectedS,
    }).then((response) => {
      // A vessel without the floor answers 404 or 503: stop sending a post per sentence. An answer
      // to a post sent before resume() is old news about a vessel that may have changed.
      if ((response.status === 404 || response.status === 503) && issuedUnder === epoch) halted = true;
    }).catch(() => {
      // S2 D11: a failed post is dropped silently; the vessel falls back to its lease.
    });
  };

  const unsubscribe = onSpeechEvent((event: SpeechEvent) => {
    if (typeof event.utterance_id !== 'number') return;
    if (event.type === 'start') {
      // Under AD-1071 pipelining every sentence fires its own 'start': each one renews the lease.
      post(event.agent_id, event.utterance_id, 'start', expectedSeconds(event.expected_ms));
    } else if ((event.type === 'end' && event.final !== false) || event.type === 'dropped') {
      post(event.agent_id, event.utterance_id, 'end', null);
    }
  });

  return {
    stop: unsubscribe,
    resume: () => {
      epoch += 1;
      halted = false;
    },
  };
}
