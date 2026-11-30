/* AD-1378 (#1935) S1-H: the audio side of the hearing UI, started once by `useHearingLifecycle()`
 * (HearingStatus and the compact root both call it).
 *
 * It starts the TTS playback signal, resumes it when the live stream restarts (the vessel may have
 * changed), and re-checks the speech mic after each hearing read: hearing can be enabled by a
 * restart while the tab stays open, and speech must not stay armed on the hearing input. */
import { useHearingStore, type HearingStoreState } from '../store/useHearingStore';
import { useStore } from '../store/useStore';
import { hearingInputDevice, speechMicVerdict } from './speechMicGuard';
import { startTtsPlaybackSignal } from './ttsPlaybackSignal';
import { stopVoiceActivity } from './voiceActivity';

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
  });
  return () => {
    stopStream();
    stopHearing();
    signal.stop();
  };
}
