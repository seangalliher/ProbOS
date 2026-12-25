/* AD-1378 (#1935) S1-H: the hearing lifecycle, shared by every root that arms the speech mic.
 *
 * Read the hearing state on mount and again whenever the live stream restarts or repairs (events missed
 * in between are reconciled from the vessel's own answer), and start the audio link: the speech-mic
 * re-check and the TTS playback signal. HearingStatus calls it, also while it has nothing to show, and each root
 * that arms the speech mic mounts one HearingStatus: the full root in a corner, CompactApp in its column (BF-1133).
 * A root that called it as well would read twice and post the playback signal twice. */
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
