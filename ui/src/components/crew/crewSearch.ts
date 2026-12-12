import type { CrewManifestEntry, WorkItemView } from '../../store/types';
import { RANK_LABELS } from './crewTruth';

// The record route's own definition of a crew member's open work (crew.py:282).
export const ACTIVE_WORK_STATUSES: readonly string[] = ['open', 'in_progress'];

export interface CrewSearchResult {
  entries: CrewManifestEntry[];
  workSearched: boolean;
}

/* AD-1312 S1a: callsign, post, department, rank (wire value and label), and the titles of the agent's open work.
 * `workItems === null` means the work list is not loaded: work is not searched, and `workSearched` says so. */
export function searchCrew(
  entries: readonly CrewManifestEntry[],
  query: string,
  workItems: readonly WorkItemView[] | null,
): CrewSearchResult {
  const workSearched = workItems !== null;
  const needle = query.trim().toLowerCase();
  if (needle === '') return { entries: [...entries], workSearched };
  const hasMatchingWork = (agentId: string): boolean => agentId !== '' && (workItems?.some(item => (
    item.assigned_to === agentId && ACTIVE_WORK_STATUSES.includes(item.status) && item.title.toLowerCase().includes(needle)
  )) ?? false);
  return {
    entries: entries.filter(entry => (
      [entry.callsign, entry.post, entry.department, entry.rank, Object.prototype.hasOwnProperty.call(RANK_LABELS, entry.rank) ? RANK_LABELS[entry.rank] : '']
        .some(field => field.toLowerCase().includes(needle))
      || hasMatchingWork(entry.agentId)
    )),
    workSearched,
  };
}
