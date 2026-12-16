import { useStore } from './useStore';
import { callLiveChannel, type CallLiveChannel, type CallLiveNotice } from './callLiveChannel';
import { recordCallLive } from './callLiveFence';
import { callSpeaker } from '../audio/callSpeaker';

/** BF-1027 (#1961, review round 1): merge another tab's started/ended notice into this tab's copy of the
 *  thread, so the view's `meetingActive`, and with it the player election, follows the call. ONLY the flag
 *  changes; the rest of the thread is this tab's own (a whole-thread write is what clobbered fresh participants,
 *  AD-971 in `ChatsPanel.tsx`). A thread this tab does not hold is left alone: it reads the server's value when
 *  it loads it. A notice that matches the copy changes nothing, so nothing re-renders. */
export function applyCallLiveNotice(notice: CallLiveNotice): void {
  // BF-1027 (review round 2): recorded first, held thread or not, so a thread read already in flight cannot put
  // the older flag back when it lands (`callLiveFence.ts`).
  recordCallLive(notice.threadId, notice.live);
  const state = useStore.getState();
  const current = state.chatThreads.get(notice.threadId);
  if (current === undefined) return;
  const metadata = current.metadata ?? {};
  if (Boolean(metadata.meeting_active) === notice.live) return;
  state.setChatThread({ ...current, metadata: { ...metadata, meeting_active: notice.live } });
}

/** Listen for the notices in this document (`main.tsx`, once). Without Web Locks there is no election to feed,
 *  so nothing listens and every tab behaves as before. Returns the unsubscribe (tests). */
export function startCallLiveSync(channel: CallLiveChannel = callLiveChannel()): () => void {
  if (callSpeaker().role(null) === 'unsupported') return () => undefined;
  return channel.subscribe(applyCallLiveNotice);
}
