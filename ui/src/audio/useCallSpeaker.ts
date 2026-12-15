import { useEffect, useSyncExternalStore } from 'react';
import { callSpeaker, type CallSpeakerRole } from './callSpeaker';

/** BF-1027 (#1961): this view's part in a live call's player election. Joins while `live`, and leaves on
 *  call end, thread change and unmount. `takeOverOnJoin` holds a thread the Captain has just started a
 *  call on in this view: the join that the call going live triggers takes the call instead of waiting.
 *  It is consumed by the next join, whatever its thread. */
export function useCallSpeaker(
  threadId: string | null,
  live: boolean,
  takeOverOnJoin: { current: string | null },
): CallSpeakerRole {
  const speaker = callSpeaker();
  useEffect(() => {
    if (!threadId || !live) return undefined;
    const takeOver = takeOverOnJoin.current === threadId;
    takeOverOnJoin.current = null;
    return speaker.join(threadId, takeOver);
  }, [speaker, threadId, live, takeOverOnJoin]);
  return useSyncExternalStore(
    speaker.subscribe,
    () => (threadId && live ? speaker.role(threadId) : speaker.role(null)),
  );
}
