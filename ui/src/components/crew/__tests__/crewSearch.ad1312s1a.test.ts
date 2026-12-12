/**
 * AD-1312 S1a (S1a-D6): searching the crew list. Every fixture is built so that the field under test is the only
 * way the entry can match, and an exclusion is asserted next to a case where the same item does match.
 */
import { describe, it, expect } from 'vitest';

import { searchCrew } from '../crewSearch';
import type { CrewSearchResult } from '../crewSearch';
import type { CrewManifestEntry, WorkItemView } from '../../../store/types';

function member(fields: Pick<CrewManifestEntry, 'callsign' | 'department' | 'post' | 'rank' | 'agentId'>): CrewManifestEntry {
  return { agentType: fields.callsign.toLowerCase(), trustScore: 0.5, ...fields };
}

function workItem(fields: Pick<WorkItemView, 'id' | 'title' | 'status' | 'assigned_to'>): WorkItemView {
  return {
    description: '', work_type: 'task', priority: 3, parent_id: null, project_id: null, depends_on: [],
    created_by: 'captain', created_at: 1_700_000_000, updated_at: 1_700_000_000, due_at: null,
    estimated_tokens: 0, actual_tokens: 0, trust_requirement: 0, required_capabilities: [], tags: [], metadata: {},
    steps: [], verification: null, schedule: null, ttl_seconds: null, template_id: null,
    ...fields,
  };
}

const CREW: CrewManifestEntry[] = [
  member({ callsign: 'Forge', department: 'engineering', post: 'chief engineer', rank: 'commander', agentId: 'agent-forge' }),
  member({ callsign: 'Ezri', department: 'science', post: 'xenobiologist', rank: 'lieutenant', agentId: 'agent-ezri' }),
  member({ callsign: 'Bones', department: 'medical', post: 'surgeon', rank: 'senior_officer', agentId: 'agent-bones' }),
  member({ callsign: 'Worf', department: 'security', post: 'tactical officer', rank: 'ensign', agentId: 'agent-worf' }),
  member({ callsign: 'Vacant', department: 'bridge', post: 'helm', rank: 'ensign', agentId: '' }),
];

const callsigns = (result: CrewSearchResult): string[] => result.entries.map(entry => entry.callsign);

describe('searchCrew (AD-1312 S1a)', () => {
  it('an empty or blank query returns every entry', () => {
    // A frozen input: sorting, reversing or writing it in place throws, and the answer is checked against literals.
    const frozen = Object.freeze(CREW.map(entry => Object.freeze({ ...entry })));
    const order = ['Forge', 'Ezri', 'Bones', 'Worf', 'Vacant'];
    for (const query of ['', '   ']) {
      const result = searchCrew(frozen, query, null);
      expect(callsigns(result)).toEqual(order);
      expect(result.entries).toEqual(CREW);
      expect(frozen.map(entry => entry.callsign)).toEqual(order);
    }
    // Premise: the function narrows when it is given something to look for, so "every entry" is not its only answer.
    expect(callsigns(searchCrew(CREW, 'forge', null))).toEqual(['Forge']);
  });

  it('it matches the callsign without regard to case', () => {
    expect(callsigns(searchCrew(CREW, 'fOrGe', null))).toEqual(['Forge']);
    expect(callsigns(searchCrew(CREW, 'EZRI', null))).toEqual(['Ezri']);
    expect(callsigns(searchCrew(CREW, '  bones  ', null))).toEqual(['Bones']);
  });

  it('it matches the post', () => {
    expect(callsigns(searchCrew(CREW, 'tactical', null))).toEqual(['Worf']);
    expect(callsigns(searchCrew(CREW, 'XENOBIO', null))).toEqual(['Ezri']);
  });

  it('it matches the department', () => {
    expect(callsigns(searchCrew(CREW, 'medical', null))).toEqual(['Bones']);
    expect(callsigns(searchCrew(CREW, 'SCIENCE', null))).toEqual(['Ezri']);
  });

  it('it matches the rank by wire value and by label ("commander" and "CMDR")', () => {
    expect(callsigns(searchCrew(CREW, 'commander', null))).toEqual(['Forge']);
    expect(callsigns(searchCrew(CREW, 'CMDR', null))).toEqual(['Forge']);
    expect(callsigns(searchCrew(CREW, 'cmdr', null))).toEqual(['Forge']);

    // A rank that names an inherited property of the label table is not a label: it matches by its wire value only.
    for (const rank of ['constructor', 'toString', '__proto__']) {
      const odd = [member({ callsign: 'Odd', department: 'bridge', post: 'helm', rank, agentId: 'agent-odd' })];
      expect(searchCrew(odd, 'zzz', null).entries).toEqual([]);
    }
    const constructorRank = [member({ callsign: 'Odd', department: 'bridge', post: 'helm', rank: 'constructor', agentId: 'agent-odd' })];
    expect(callsigns(searchCrew(constructorRank, 'constructor', null))).toEqual(['Odd']);
  });

  it('it matches the title of an open or in-progress work item assigned to the agent, not a done one and not one assigned to another agent', () => {
    const items = [
      workItem({ id: 'w1', title: 'Recalibrate the warp coil', status: 'open', assigned_to: 'agent-forge' }),
      workItem({ id: 'w2', title: 'Sequence the xenospore culture', status: 'in_progress', assigned_to: 'agent-ezri' }),
      workItem({ id: 'w3', title: 'Retire the antimatter vent', status: 'done', assigned_to: 'agent-bones' }),
      workItem({ id: 'w4', title: 'Chart the nebula', status: 'open', assigned_to: 'agent-worf' }),
      workItem({ id: 'w5', title: 'Unclaimed survey', status: 'open', assigned_to: null }),
    ];

    expect(callsigns(searchCrew(CREW, 'warp coil', items))).toEqual(['Forge']);
    expect(callsigns(searchCrew(CREW, 'XENOSPORE', items))).toEqual(['Ezri']);

    // Not a done one. Premise: the item is in the list, and the same title finds its agent once the item is open.
    expect(items.find(item => item.id === 'w3')?.status).toBe('done');
    const reopened = items.map(item => (item.id === 'w3' ? { ...item, status: 'open' } : item));
    expect(callsigns(searchCrew(CREW, 'antimatter', reopened))).toEqual(['Bones']);
    expect(callsigns(searchCrew(CREW, 'antimatter', items))).toEqual([]);

    // Not one assigned to another agent: the nebula item finds its own agent and nobody else.
    expect(callsigns(searchCrew(CREW, 'nebula', items))).toEqual(['Worf']);

    // An unassigned item finds nobody, the unfilled post included.
    expect(items.find(item => item.id === 'w5')).toMatchObject({ status: 'open', assigned_to: null });
    expect(callsigns(searchCrew(CREW, 'unclaimed', items))).toEqual([]);

    // An item whose assignee is the empty string is not the unfilled member's work either. Premise: the item is open,
    // its assignee is '' and the unfilled member's agentId is ''; the same title assigned to a real agent finds that agent.
    const orphan = workItem({ id: 'w6', title: 'Orphaned relay survey', status: 'open', assigned_to: '' });
    expect(orphan).toMatchObject({ status: 'open', assigned_to: '' });
    expect(CREW.find(entry => entry.callsign === 'Vacant')?.agentId).toBe('');
    expect(callsigns(searchCrew(CREW, 'orphaned', [...items, orphan]))).toEqual([]);
    expect(callsigns(searchCrew(CREW, 'orphaned', [...items, { ...orphan, assigned_to: 'agent-worf' }]))).toEqual(['Worf']);
  });

  it('with workItems null, work never matches and workSearched is false', () => {
    const items = [workItem({ id: 'w1', title: 'Recalibrate the warp coil', status: 'open', assigned_to: 'agent-forge' })];
    // Premise: with the work list loaded, the same query finds the agent through its work.
    const loaded = searchCrew(CREW, 'warp coil', items);
    expect(callsigns(loaded)).toEqual(['Forge']);
    expect(loaded.workSearched).toBe(true);

    const unloaded = searchCrew(CREW, 'warp coil', null);
    expect(unloaded.entries).toEqual([]);
    expect(unloaded.workSearched).toBe(false);

    // An empty list is a loaded list: it matches nothing, and says that work was searched.
    const none = searchCrew(CREW, 'warp coil', []);
    expect(none.entries).toEqual([]);
    expect(none.workSearched).toBe(true);
  });
});
