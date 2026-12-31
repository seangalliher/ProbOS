/* BF-1181 (#2034 F332): Personnel's Standing Orders and Skill records stay mounted when another crew member is selected, so what
 * the Captain enters there is kept by the crew member it is for. */
import { useState, type SetStateAction } from 'react';

/** `useState` with one value for each crew member, kept while the component is mounted. The setter belongs to the crew member of
 *  the render that made it: an answer that arrives after another one was selected changes the value it is for. */
export function useMemberState<T extends string | number>(
  agentId: string, initial: T,
): [T, (next: SetStateAction<T>) => void] {
  const [byMember, setByMember] = useState<ReadonlyMap<string, T>>(() => new Map());
  const set = (next: SetStateAction<T>): void => setByMember((all) => {
    const current = all.get(agentId) ?? initial;
    return new Map(all).set(agentId, typeof next === 'function' ? (next as (previous: T) => T)(current) : next);
  });
  return [byMember.get(agentId) ?? initial, set];
}
