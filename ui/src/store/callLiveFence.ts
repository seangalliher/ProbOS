/** BF-1027 (#1961, review round 2): the freshness fence for a call's live flag in this tab.
 *
 *  A thread read (a GET, the list, a PATCH answer) that left before this tab learned that a call started or ended
 *  can come back after it with the server's older `meeting_active`; written into the store, it erased the notice
 *  and nothing corrected it (no event carries the flag). Each read takes a mark before it leaves; when it returns,
 *  a record made after that mark replaces the flag in the answer, and only the flag. A read that left after the
 *  record is newer than it and is kept as the server sent it.
 *
 *  Recorded: every notice this tab hears (`callLiveSync.applyCallLiveNotice`, held thread or not) and every answer
 *  to this tab's own Start or End (`threadApi.setMeetingActive`). One entry per thread that had a call in this
 *  document's life; nothing prunes them. Prior art: `liveReadFence.ts` (#1375), whose per-key stamps decide whether
 *  a whole read applies; here the rest of the read is fresh, so one field is replaced with the recorded value.
 *  Deliberately IMPORTLESS, like `callLiveChannel`: the global vitest setup resets it. */

interface CallLiveRecord {
  at: number;
  live: boolean;
}

let clock = 0;
const records = new Map<string, CallLiveRecord>();

/** Record that this tab learned, now, whether `threadId`'s call is live. */
export function recordCallLive(threadId: string, live: boolean): void {
  clock += 1;
  records.set(threadId, { at: clock, live });
}

/** Take before a thread read leaves; give it to `fenceCallLive` when the read returns. */
export function callLiveMark(): number {
  return clock;
}

/** The thread as read, with `metadata.meeting_active` replaced when this tab learned the call's state after `mark`.
 *  Every other field is the read's. The same object when nothing changes. */
export function fenceCallLive<T extends { id: string; metadata?: Record<string, unknown> }>(thread: T, mark: number): T {
  const record = records.get(thread.id);
  if (record === undefined || record.at <= mark) return thread;
  const metadata = thread.metadata ?? {};
  if (Boolean(metadata.meeting_active) === record.live) return thread;
  return { ...thread, metadata: { ...metadata, meeting_active: record.live } };
}

/** Test seam, called from the global vitest setup. */
export function resetCallLiveFenceForTests(): void {
  clock = 0;
  records.clear();
}
