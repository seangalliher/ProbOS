/* AD-1378 (#1935) S1-H: the hearing lifecycle, shared by every root that arms the speech mic.
 *
 * Read the hearing state on mount and again whenever the live stream restarts or repairs (events missed
 * in between are reconciled from the vessel's own answer), and start the audio link: the speech-mic
 * re-check and the TTS playback signal. HearingStatus (the full root) and CompactApp both call it, so the
 * safety behaviour does not depend on which root is mounted; only HearingStatus renders anything. */
import { useEffect } from 'react';

import { startHearingLink } from '../../audio/hearingLink';
import { useHearingStore } from '../../store/useHearingStore';
import { useStore } from '../../store/useStore';

export function useHearingLifecycle(): void {
  const connected = useStore((s) => s.connected);
  const liveGeneration = useStore((s) => s.liveGeneration);
  const liveRepairEpoch = useStore((s) => s.liveRepairEpoch);

  useEffect(() => { void useHearingStore.getState().load(); }, [connected, liveGeneration, liveRepairEpoch]);
  useEffect(() => startHearingLink(), []);
}
