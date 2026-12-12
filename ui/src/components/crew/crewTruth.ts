import type { CrewPresenceMap, PresenceState } from '../../store/types';

/* AD-1312 S1a: what the ship's crew data does and does not claim, as pure functions. */

export const RANK_LABELS: Record<string, string> = {
  ensign: 'ENS',
  lieutenant: 'LT',
  commander: 'CMDR',
  senior_officer: 'SR',
};

export type PresenceDisplay = PresenceState | 'unknown';

// A value that is not a finite number is no value: it never becomes a default such as 0.5.
export function trustFromWire(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

// null: an unfilled post has no agent to read; 'unknown': no reading for this agent, which is not "offline".
export function presenceOf(presence: CrewPresenceMap, agentId: string): PresenceDisplay | null {
  if (!agentId) return null;
  const state = Object.prototype.hasOwnProperty.call(presence, agentId) ? presence[agentId] : undefined;
  return state ?? 'unknown';
}

export type ProvenanceAxis = 'tool' | 'skill' | 'mesh';

const PROVENANCE_WORDS: Record<ProvenanceAxis, ReadonlyMap<string, string>> = {
  tool: new Map([
    ['grant', 'Granted explicitly'],
    ['restriction', 'Restricted'],
  ]),
  skill: new Map([
    ['grant', 'Granted explicitly'],
    ['dept_default', 'From department and rank'],
    ['restriction', 'Restricted'],
  ]),
  mesh: new Map([
    ['grant', 'Granted explicitly'],
    ['role_default', 'Default (no explicit decision)'],
    ['restriction', 'Disabled for this crew member'],
  ]),
};

export function provenanceWord(source: string | undefined, axis: ProvenanceAxis): string {
  return PROVENANCE_WORDS[axis].get(source ?? '') ?? 'Source not reported';
}

// null: the record did not report tool access, which is not the same as no tools.
export function toolAccessFromRecord(record: unknown): string[] | null {
  if (record === null || typeof record !== 'object') return null;
  const tools = (record as { tools?: unknown }).tools;
  if (!Array.isArray(tools)) return null;
  return tools.filter((tool): tool is string => typeof tool === 'string').sort();
}
