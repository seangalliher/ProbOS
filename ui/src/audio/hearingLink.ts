/* AD-1378 (#1935) S1-H: the audio side of the hearing UI, started once by `useHearingLifecycle()`
 * (HearingStatus calls it, in the full root and in CompactApp).
 *
 * It starts the TTS playback signal, resumes it when the live stream restarts (the vessel may have
 * changed), and re-checks the speech mic after each hearing read: hearing can be enabled by a
 * restart while the tab stays open, and speech must not stay armed on the hearing input. S2-H adds the
 * speech hold: while any hearing capture is listening, new utterances wait in the queue (voice.ts) and an
 * utterance that has not yet made its first sound waits too. The link follows the set of live listens (an
 * agent and its listen id), not a yes/no: a listen that begins after the hold ended itself, or while an
 * older one is open, takes the hold or restarts its bound. */
import { useHearingStore, type HearingStoreState } from '../store/useHearingStore';
import { useStore } from '../store/useStore';
import { renewSpeechPlaybackHold, setSpeechPlaybackHold } from './speechHold';
import { hearingInputDevice, speechMicVerdict } from './speechMicGuard';
import { startTtsPlaybackSignal } from './ttsPlaybackSignal';
import { stopVoiceActivity } from './voiceActivity';

/** The live listens right now, one key per agent whose capture is listening (S2 amendment S2-A9: lesson or
 *  not). A `listening` entry with no `listen_id` is keyed by its agent alone. */
function liveListens(state: HearingStoreState): Set<string> {
  const keys = new Set<string>();
  for (const [agentId, agent] of Object.entries(state.agents)) {
    if (agent.listening) keys.add(`${agentId}\u0000${agent.listen_id ?? ''}`);
  }
  return keys;
}

/** Stops an armed speech loop that a hearing answer now refuses, and records why. It runs when the
 *  hearing `status` or `input` changes and the new status is `ready`. A failed read never makes the
 *  status `ready`, so it re-checks nothing: an armed path stays armed on no news. */
export function recheckSpeechMic(state: HearingStoreState): void {
  const speech = state.speech;
  if (speech === null || !speech.armed || state.status !== 'ready') return;
  const refusal = speechMicVerdict(
    { label: speech.label, channelCount: speech.channelCount },
    { status: 'ready', inputDevice: hearingInputDevice(state.input) },
  );
  if (refusal === null) return;
  stopVoiceActivity();
  useHearingStore.getState().setSpeech({ ...speech, armed: false, refusal });
}

export function startHearingLink(): () => void {
  const signal = startTtsPlaybackSignal();
  const stopStream = useStore.subscribe((state, previous) => {
    if (state.liveRepairEpoch !== previous.liveRepairEpoch || state.liveGeneration !== previous.liveGeneration) {
      signal.resume();
    }
  });
  const stopHearing = useHearingStore.subscribe((state, previous) => {
    if (state.status !== previous.status || state.input !== previous.input) recheckSpeechMic(state);
    // Edge-triggered on identities, so a hold that ended itself stays ended until a new listen starts.
    const live = liveListens(state);
    const before = liveListens(previous);
    if ([...live].some((key) => !before.has(key))) renewSpeechPlaybackHold();
    else if (live.size === 0 && before.size > 0) setSpeechPlaybackHold(false);
  });
  if (liveListens(useHearingStore.getState()).size > 0) renewSpeechPlaybackHold();
  else setSpeechPlaybackHold(false);
  return () => {
    stopStream();
    stopHearing();
    setSpeechPlaybackHold(false);
    signal.stop();
  };
}
