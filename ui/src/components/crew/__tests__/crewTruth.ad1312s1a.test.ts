/**
 * AD-1312 S1a: the pure helpers that say what the ship's crew data does and does not claim. Where a function
 * distinguishes two absences (null and 'unknown', null and []), the case holds both sides so neither can collapse.
 */
import { describe, it, expect } from 'vitest';

import { presenceOf, provenanceWord, toolAccessFromRecord, trustFromWire } from '../crewTruth';
import type { ProvenanceAxis } from '../crewTruth';
import type { CrewPresenceMap, PresenceState } from '../../../store/types';

describe('crewTruth (AD-1312 S1a)', () => {
  it('trustFromWire keeps a finite number and gives null for undefined, null, NaN and "0.5"', () => {
    expect(trustFromWire(0.5)).toBe(0.5);
    // Zero and one are values, not absences.
    expect(trustFromWire(0)).toBe(0);
    expect(trustFromWire(1)).toBe(1);

    for (const absent of [undefined, null, Number.NaN, '0.5', Number.POSITIVE_INFINITY, {}]) {
      expect(trustFromWire(absent)).toBeNull();
    }
  });

  it("presenceOf gives null for an empty agent id, 'unknown' for a missing one, and the state for a present one", () => {
    const states: PresenceState[] = ['online', 'working', 'in_meeting', 'offline'];
    const presence: CrewPresenceMap = Object.fromEntries(states.map(state => [`agent-${state}`, state]));

    expect(presenceOf(presence, '')).toBeNull();
    expect(presenceOf({}, '')).toBeNull();
    expect(presenceOf(presence, 'agent-ghost')).toBe('unknown');
    // An inherited property is not a reading.
    expect(presenceOf(presence, 'toString')).toBe('unknown');
    for (const state of states) {
      expect(presenceOf(presence, `agent-${state}`)).toBe(state);
    }
  });

  it('provenanceWord gives W14\'s words for each axis and "Source not reported" for undefined and "other"', () => {
    const words: Array<[ProvenanceAxis, string, string]> = [
      ['tool', 'grant', 'Granted explicitly'],
      ['tool', 'restriction', 'Restricted'],
      ['skill', 'grant', 'Granted explicitly'],
      ['skill', 'dept_default', 'From department and rank'],
      ['skill', 'restriction', 'Restricted'],
      ['mesh', 'grant', 'Granted explicitly'],
      ['mesh', 'role_default', 'Default (no explicit decision)'],
      ['mesh', 'restriction', 'Disabled for this crew member'],
    ];
    for (const [axis, source, word] of words) {
      expect(provenanceWord(source, axis), `${axis} ${source}`).toBe(word);
    }

    for (const axis of ['tool', 'skill', 'mesh'] as const) {
      expect(provenanceWord(undefined, axis), `${axis} undefined`).toBe('Source not reported');
      expect(provenanceWord('other', axis), `${axis} other`).toBe('Source not reported');
    }
    // A source that belongs to another axis is not this axis's word.
    expect(provenanceWord('dept_default', 'tool')).toBe('Source not reported');
    expect(provenanceWord('dept_default', 'mesh')).toBe('Source not reported');
    expect(provenanceWord('role_default', 'skill')).toBe('Source not reported');
    // An inherited property is not a source.
    expect(provenanceWord('constructor', 'skill')).toBe('Source not reported');
  });

  it('toolAccessFromRecord gives the sorted strings of tools, drops non-strings, and gives null for a missing key or a non-array', () => {
    expect(toolAccessFromRecord({ tools: ['shell_command', 'file_reader', 7, null, 'browser'], tool_count: 3 }))
      .toEqual(['browser', 'file_reader', 'shell_command']);
    // An empty list is a reported answer ("no tools"); a missing key is no answer. The two must stay apart.
    expect(toolAccessFromRecord({ tools: [] })).toEqual([]);

    expect(toolAccessFromRecord({})).toBeNull();
    expect(toolAccessFromRecord({ tool_count: 0 })).toBeNull();
    expect(toolAccessFromRecord({ tools: 'file_reader' })).toBeNull();
    expect(toolAccessFromRecord({ tools: null })).toBeNull();
    expect(toolAccessFromRecord({ tools: { file_reader: true } })).toBeNull();
    expect(toolAccessFromRecord(null)).toBeNull();
    expect(toolAccessFromRecord(undefined)).toBeNull();
    expect(toolAccessFromRecord('tools')).toBeNull();
  });
});
