/**
 * AD-902: Developmental (T3) skill management view.
 *
 * The governed write surface for an agent's developmental skill records,
 * composed inside the Service Record (AD-897) skills section, mirroring how
 * AD-901's StandingOrders is composed inside the orders section. Four verbs
 * over the AgentSkillService (AD-428) crew-prefixed endpoints:
 *   1. Acquire — give the agent a skill from the registry catalog.
 *   2. Re-level — step proficiency up/down (down-level is two-step confirm).
 *   3. Suspend — soft, reversible boolean toggle (two-step confirm).
 *   4. Reinstate — clear the suspension.
 *
 * Every mutation is reversible (idempotent upsert / two-way level moves / soft
 * suspend), so there is no new consensus gate (Minimal Authority).
 *
 * HXI compliance: stroke-only chrome, amber accents, no emoji, honest-degrade.
 * AD-1312 S4 (S4-D15): both reads go through the resource model, so a read that failed says so (with Retry) instead of reading as "no skills".
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import { Button } from '../ui/Button';
import { ResourceStatus } from '../ui/ResourceStatus';
import { Select } from '../ui/Select';
import { idleResource, loadingResource, requestResource } from '../../utils/resourceState';
import type { ResourceState } from '../../utils/resourceState';
import { skillWrites, useCrewWrites } from './crewWrites';
import { useMemberState } from './useMemberState';

interface SkillRecord {
  skill_id: string;
  name?: string;
  category?: string;
  proficiency: number;
  proficiency_label?: string;
  suspended?: boolean;
}

interface RegistrySkill {
  skill_id: string;
  name?: string;
  category?: string;
}

interface SkillsPayload {
  skills: SkillRecord[];
}

interface RegistryPayload {
  skills?: RegistrySkill[];
}

interface Props {
  agentId: string;
}

// A body is accepted only when every member the page reads has the shape the page reads, so a malformed member
// fails the read (with a status) instead of throwing while the page renders.
function isObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function isTextOrAbsent(value: unknown): boolean {
  return value === undefined || typeof value === 'string';
}

function isSkillRecord(member: unknown): boolean {
  return isObject(member) && typeof member.skill_id === 'string'
    && Number.isFinite(member.proficiency)
    && isTextOrAbsent(member.name) && isTextOrAbsent(member.category) && isTextOrAbsent(member.proficiency_label)
    && (member.suspended === undefined || typeof member.suspended === 'boolean');
}

function isSkillsPayload(payload: unknown): payload is SkillsPayload {
  return isObject(payload) && Array.isArray(payload.skills) && payload.skills.every(isSkillRecord);
}

function isRegistrySkill(member: unknown): boolean {
  return isObject(member) && typeof member.skill_id === 'string' && isTextOrAbsent(member.name) && isTextOrAbsent(member.category);
}

// A missing `skills` is no catalog entries, as before; a present one must be a list of entries.
function isRegistryPayload(payload: unknown): payload is RegistryPayload {
  return isObject(payload) && (payload.skills === undefined || (Array.isArray(payload.skills) && payload.skills.every(isRegistrySkill)));
}

const REGISTRY = 'registry';

function isReadIssue(status: string): boolean {
  return status === 'disabled' || status === 'unauthorized' || status === 'unavailable' || status === 'failed';
}

const PROFICIENCY_LABELS: Record<number, string> = {
  1: 'FOLLOW',
  2: 'ASSIST',
  3: 'APPLY',
  4: 'ENABLE',
  5: 'ADVISE',
  6: 'LEAD',
  7: 'SHAPE',
};

const chipStyle = (color: string): React.CSSProperties => ({
  fontSize: 10,
  fontFamily: "'JetBrains Mono', monospace",
  letterSpacing: 0.5,
  color,
  background: 'transparent',
  border: `1px solid ${color}`,
  borderRadius: 3,
  padding: '3px 8px',
  cursor: 'pointer',
});

export default function SkillManagement({ agentId }: Props) {
  const [skillsState, setSkillsState] = useState<ResourceState<SkillsPayload>>(
    () => loadingResource(idleResource<SkillsPayload>(agentId), agentId),
  );
  const [catalogState, setCatalogState] = useState<ResourceState<RegistryPayload>>(
    () => loadingResource(idleResource<RegistryPayload>(REGISTRY), REGISTRY),
  );
  const [attempt, setAttempt] = useState(0);
  const regionRef = useRef<HTMLElement>(null);
  const live = useRef<{ controller: AbortController; agentId: string } | null>(null);
  const [keptPick, setPick] = useMemberState<string>(agentId, '');
  // BF-1128: a confirmation is keyed as its write is, by crew member and skill, so it never shows armed under another member.
  const [confirmDownKey, setConfirmDownKey] = useState<string | null>(null);
  const [confirmSuspendKey, setConfirmSuspendKey] = useState<string | null>(null);

  const readSkills = useCallback(async (signal: AbortSignal): Promise<void> => {
    const next = await requestResource(
      `/api/crew/${agentId}/skills`, idleResource<SkillsPayload>(agentId), isSkillsPayload,
      (payload) => payload.skills.length === 0, signal,
    );
    // null: aborted, because the crew member changed or the view closed.
    if (next === null || signal.aborted) return;
    setSkillsState(next);
  }, [agentId]);

  const readCatalog = useCallback(async (signal: AbortSignal): Promise<void> => {
    const next = await requestResource(
      '/api/skills/registry', idleResource<RegistryPayload>(REGISTRY), isRegistryPayload, () => false, signal,
    );
    if (next === null || signal.aborted) return;
    setCatalogState(next);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    live.current = { controller, agentId };
    if (agentId) {
      setSkillsState(loadingResource(idleResource<SkillsPayload>(agentId), agentId));
      void readSkills(controller.signal);
    }
    setCatalogState(loadingResource(idleResource<RegistryPayload>(REGISTRY), REGISTRY));
    void readCatalog(controller.signal);
    return () => controller.abort();
  }, [agentId, attempt, readSkills, readCatalog]);

  // After a write the same resource is read again; it shares the signal of the effect above, so a change of crew member ends it.
  const refresh = useCallback(async (): Promise<void> => {
    if (!agentId || live.current === null || live.current.agentId !== agentId) return;
    await readSkills(live.current.controller.signal);
  }, [agentId, readSkills]);

  // Retry reads both again; focus moves to the region first, because the status that held it unmounts.
  const retry = (): void => {
    regionRef.current?.focus();
    setAttempt((n) => n + 1);
  };

  // BF-1128 (#2034 F299): each write is pending on its row while it runs, and the row then says what the vessel did not confirm.
  useCrewWrites(skillWrites, refresh);
  const rowKey = (skillId: string): string => `skill/${agentId}/${skillId}`;
  const acquireKey = `acquire/${agentId}`;
  const acquiring = skillWrites.get(acquireKey);

  const acquire = (): void => {
    if (!pick) return;
    void skillWrites.send({
      key: acquireKey,
      url: `/api/crew/${agentId}/skills`,
      method: 'POST',
      json: { skill_id: pick, proficiency: 1 },
      name: 'Acquire',
      what: 'skill',
      done: 'acquired',
      says: (body) => body.skill_id === pick,
      whenDone: () => setPick((current) => (current === pick ? '' : current)),
    });
  };

  const reLevel = async (skillId: string, level: number, name: string): Promise<void> => {
    if (level < 1 || level > 7) return;
    const key = rowKey(skillId);
    await skillWrites.send({
      key,
      url: `/api/crew/${agentId}/skills/${skillId}`,
      method: 'PATCH',
      json: { proficiency: level },
      name,
      what: 'skill',
      done: `set to ${PROFICIENCY_LABELS[level]}`,
      says: (body) => body.proficiency === level,
    });
    setConfirmDownKey((current) => (current === key ? null : current));
  };

  const suspend = async (skillId: string): Promise<void> => {
    const key = rowKey(skillId);
    await skillWrites.send({
      key,
      url: `/api/crew/${agentId}/skills/${skillId}`,
      method: 'DELETE',
      name: 'Suspend',
      what: 'skill',
      done: 'suspended',
      says: (body) => body.suspended === true,
    });
    setConfirmSuspendKey((current) => (current === key ? null : current));
  };

  const reinstate = (skillId: string): void => {
    void skillWrites.send({
      key: rowKey(skillId),
      url: `/api/crew/${agentId}/skills/${skillId}`,
      method: 'PATCH',
      json: { suspended: false },
      name: 'Reinstate',
      what: 'skill',
      done: 'reinstated',
      says: (body) => body.suspended === false,
    });
  };

  // A state for another crew member is never shown under this one while its own read is pending.
  const skillsView = skillsState.identity === agentId
    ? skillsState
    : loadingResource(idleResource<SkillsPayload>(agentId), agentId);
  const skills = skillsView.data?.skills ?? [];
  const catalog = catalogState.data?.skills ?? [];
  const held = new Set(skills.map(s => s.skill_id));
  // BF-1204 (#2034 F498): without the skill records (a read that runs, or failed) the page cannot tell what is held, so it offers nothing.
  const acquirable = skillsView.data === null ? [] : catalog.filter(c => !held.has(c.skill_id));
  // BF-1199 (#2034 F474): the kept choice is the pick only while the list offers it, so Acquire sends what the select shows.
  // It is kept, and is the pick again when the catalog and the skill records are read, if the list still offers it.
  const pick = acquirable.some(c => c.skill_id === keptPick) ? keptPick : '';

  return (
    <div data-testid="skill-management">
      <section ref={regionRef} tabIndex={-1} aria-label="Skill records">
      <div style={{ fontSize: 10, color: '#8888a0', letterSpacing: 1, margin: '4px 0 8px' }}>
        DEVELOPMENTAL SKILLS
      </div>

      <ResourceStatus label="Skill records" state={skillsView} onRetry={retry} emptyText="No developmental skills." />
      {
        skills.map(s => {
          const level = s.proficiency || 1;
          const label = PROFICIENCY_LABELS[level] || (s.proficiency_label || '').toUpperCase();
          const key = rowKey(s.skill_id);
          const write = skillWrites.get(key);
          return (
            <div
              key={s.skill_id}
              data-testid={`skill-row-${s.skill_id}`}
              data-suspended={s.suspended ? 'true' : 'false'}
              style={{
                border: '1px solid rgba(80,176,160,0.2)',
                background: s.suspended ? 'rgba(102,102,128,0.06)' : 'transparent',
                borderRadius: 4,
                padding: '8px 10px',
                margin: '6px 0',
                opacity: s.suspended ? 0.6 : 1,
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                <span style={{ fontSize: 11, color: '#c8c8d4' }}>
                  {s.name || s.skill_id}
                  {s.category && <span style={{ color: '#666680' }}> &middot; {s.category}</span>}
                  {s.suspended && <span style={{ color: '#8888a0' }}> (suspended)</span>}
                </span>
                <span style={{ fontSize: 9, letterSpacing: 1, color: '#50b0a0' }}>{label}</span>
              </div>
              <div style={{ display: 'flex', gap: 8, marginTop: 6 }}>
                <Button
                  type="button"
                  data-testid={`skill-up-${s.skill_id}`}
                  pending={write.busy}
                  onClick={() => { void reLevel(s.skill_id, level + 1, 'Level up'); }}
                  disabled={level >= 7}
                  style={{ ...chipStyle('#50b0a0'), opacity: level >= 7 ? 0.4 : 1 }}
                >
                  Level up
                </Button>
                {confirmDownKey === key ? (
                  <Button
                    type="button"
                    data-testid={`skill-down-confirm-${s.skill_id}`}
                    pending={write.busy}
                    onClick={() => { void reLevel(s.skill_id, level - 1, 'Level down'); }}
                    style={chipStyle('#d0a030')}
                  >
                    Confirm down-level
                  </Button>
                ) : (
                  <Button
                    type="button"
                    data-testid={`skill-down-${s.skill_id}`}
                    pending={write.busy}
                    onClick={() => setConfirmDownKey(key)}
                    disabled={level <= 1}
                    style={{ ...chipStyle('#8888a0'), opacity: level <= 1 ? 0.4 : 1 }}
                  >
                    Level down
                  </Button>
                )}
                {s.suspended ? (
                  <Button
                    type="button"
                    data-testid={`skill-reinstate-${s.skill_id}`}
                    pending={write.busy}
                    onClick={() => reinstate(s.skill_id)}
                    style={chipStyle('#f0b060')}
                  >
                    Reinstate
                  </Button>
                ) : confirmSuspendKey === key ? (
                  <Button
                    type="button"
                    data-testid={`skill-suspend-confirm-${s.skill_id}`}
                    pending={write.busy}
                    onClick={() => { void suspend(s.skill_id); }}
                    style={chipStyle('#d05050')}
                  >
                    Confirm suspend
                  </Button>
                ) : (
                  <Button
                    type="button"
                    data-testid={`skill-suspend-${s.skill_id}`}
                    pending={write.busy}
                    onClick={() => setConfirmSuspendKey(key)}
                    style={chipStyle('#8888a0')}
                  >
                    Suspend
                  </Button>
                )}
              </div>
              {write.text && (
                <div
                  role="status"
                  data-testid={`skill-note-${s.skill_id}`}
                  style={{ fontSize: 10, color: '#d05050', marginTop: 4, overflowWrap: 'anywhere' }}
                >
                  {write.text}
                </div>
              )}
            </div>
          );
        })
      }

      {/* The catalog read fails on its own: the pick then has no entries, and the status says why. */}
      {isReadIssue(catalogState.status) && (
        <ResourceStatus label="Skill catalog" state={catalogState} onRetry={retry} />
      )}

      {/* Acquire a developmental skill from the registry catalog. */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 12 }}>
        <Select
          data-testid="skill-acquire-pick"
          aria-label="Skill to acquire"
          value={pick}
          onChange={e => setPick(e.target.value)}
          style={{
            flex: 1,
            fontFamily: "'JetBrains Mono', monospace",
            fontSize: 11,
            color: '#c8c8d4',
            background: 'rgba(255,255,255,0.04)',
            border: '1px solid rgba(240,176,96,0.2)',
            borderRadius: 4,
            padding: '4px 6px',
          }}
        >
          <option value="">Select a skill to acquire...</option>
          {acquirable.map(c => (
            <option key={c.skill_id} value={c.skill_id}>
              {c.name || c.skill_id}
            </option>
          ))}
        </Select>
        <Button
          type="button"
          data-testid="skill-acquire-submit"
          pending={acquiring.busy}
          onClick={acquire}
          disabled={!pick && !acquiring.busy}
          style={{
            ...chipStyle('#f0b060'),
            opacity: pick ? 1 : 0.4,
            cursor: pick ? 'pointer' : 'default',
          }}
        >
          Acquire
        </Button>
      </div>
      {acquiring.text && (
        <div
          role="status"
          data-testid="skill-acquire-error"
          style={{ fontSize: 10, color: '#d05050', marginTop: 4, overflowWrap: 'anywhere' }}
        >
          {acquiring.text}
        </div>
      )}
      </section>
    </div>
  );
}
