/* BF-1151 (#2034 F311): the thread list of the Bridge and of the System view. Each surface reads the vessel's latest threads
 * when it mounts, and again on Retry. */
import { useCallback, useEffect, useState } from 'react';
import type { WardRoomThread } from '../../store/types';
import { readThreads, readingList, settledList, type ListRead } from '../../store/wardRoomLists';
import { idleResource } from '../../utils/resourceState';
import { useThreadLocks } from './useThreadLocks';

export function useThreadActivity(limit: number): ReturnType<typeof useThreadLocks> & {
  list: ListRead<WardRoomThread>;
  threads: WardRoomThread[];
  readAgain: () => Promise<void>;
} {
  const [list, setList] = useState<ListRead<WardRoomThread>>(() => idleResource<WardRoomThread[]>());

  const readAgain = useCallback(async (): Promise<void> => {
    setList((held) => readingList(held, 'activity'));
    const outcome = await readThreads(`/api/wardroom/activity?limit=${limit}&sort=recent`);
    setList((held) => settledList(held, outcome));
  }, [limit]);

  useEffect(() => { void readAgain(); }, [readAgain]);

  // BF-1121 (#2034 F39): the row changes when the vessel's answer says so; any other answer shows under the row.
  const { lockOf, toggleLock } = useThreadLocks((threadId, locked) => {
    setList((held) => ({
      ...held,
      data: held.data?.map((thread) => (thread.id === threadId ? { ...thread, locked } : thread)) ?? null,
    }));
  });

  return { list, threads: list.data ?? [], readAgain, lockOf, toggleLock };
}
