/* BF-1121 (#2034 F39): the Ward Room thread lock of the Bridge and of the System view. Each surface holds its own writes,
 * by thread id. A row changes only when the vessel's answer says that its thread is as asked (`threadLockNote`). */

import { useState, useSyncExternalStore } from 'react';
import { NotificationWrites, threadLockNote } from './bridgeWrites';

/** `lockOf(id)` is a thread's write: `busy` while it runs, then the text to show under its row. `toggleLock` sends one
 *  request per thread at a time, and calls `onLocked` with the state the vessel's answer confirmed. */
export function useThreadLocks(onLocked: (threadId: string, locked: boolean) => void): {
  lockOf: (threadId: string) => { busy: boolean; text: string | null };
  toggleLock: (threadId: string, currently: boolean) => Promise<void>;
} {
  const [locks] = useState(() => new NotificationWrites());
  useSyncExternalStore(locks.subscribe, locks.snapshot);

  const toggleLock = async (threadId: string, currently: boolean): Promise<void> => {
    if (locks.get(threadId).busy) return;
    await locks.run(threadId, `/api/wardroom/threads/${threadId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ locked: !currently }),
    }, (answer) => {
      const note = threadLockNote(answer, !currently);
      if (note === null) onLocked(threadId, !currently);
      return note;
    });
  };

  return { lockOf: (threadId: string) => locks.get(threadId), toggleLock };
}
