/**
 * AD-1010: Role Picker — the Ship's Office surface for the role-template
 * framework (AD-1009 backend).
 *
 * Browse role templates (`GET /api/crew/roles`): each role's post title /
 * department, required skills, the tools those skills resolve to, and the mesh
 * capabilities the role serves. Then apply a role's skill+tool template to a
 * crew agent (`POST /api/crew/{id}/apply-role`) — "use this role as a starting
 * template," after which per-agent grants/restrictions (AD-1007/1008/909a)
 * override it. Applying is additive + reversible and never clobbers a per-agent
 * override (the AD-889 commission guard, agent-precedence).
 *
 * HXI compliance: stroke-only chrome, amber accents, no emoji.
 */

import { useRef, useState } from 'react';

import { Button } from '../ui/Button';
import { Disclosure } from '../ui/Disclosure';
import { Field } from '../ui/Field';
import { ResourceStatus } from '../ui/ResourceStatus';
import { Select } from '../ui/Select';
import { isObject, isOptionalText, isRosterPayload, ROSTER_URL, usePanelRead } from './crewReads';
import { roleWrites, useCrewWrites } from './crewWrites';

interface RoleSkill {
  id: string;
  min_proficiency: number;
}

interface RoleView {
  role_id: string;
  agent_type: string;
  callsign: string;
  title: string;
  department: string;
  skills: RoleSkill[];
  tools: string[];
  capabilities: string[];
}

// The card shows each of these; an object where text belongs would throw while it renders.
function isRole(member: unknown): boolean {
  return isObject(member) && typeof member.role_id === 'string'
    && [member.title, member.agent_type, member.department].every(isOptionalText)
    && Array.isArray(member.skills) && member.skills.every((skill) => isObject(skill) && typeof skill.id === 'string')
    && [member.tools, member.capabilities].every((list) => Array.isArray(list) && list.every((item) => typeof item === 'string'));
}

function isRolesPayload(payload: unknown): payload is { roles: RoleView[] } {
  return isObject(payload) && Array.isArray(payload.roles) && payload.roles.every(isRole);
}

interface ApplyResult {
  /** The write's key, so a result shows only under the crew member it is for. */
  key: string;
  skills: number;
  tools: number;
}

const DEPT_COLORS: Record<string, string> = {
  engineering: '#b0a050',
  science: '#50b0a0',
  medical: '#5090d0',
  security: '#d05050',
  counseling: '#a070d0',
  operations: '#d0a030',
};

function deptColor(dept: string): string {
  return DEPT_COLORS[(dept || '').toLowerCase()] || '#8888a0';
}

const chipStyle = (color: string, clickable = true): React.CSSProperties => ({
  fontSize: 10,
  fontFamily: "'JetBrains Mono', monospace",
  letterSpacing: 0.5,
  color,
  background: 'transparent',
  border: `1px solid ${color}`,
  borderRadius: 3,
  padding: '3px 8px',
  cursor: clickable ? 'pointer' : 'default',
});

const tagStyle = (color: string): React.CSSProperties => ({
  fontSize: 9,
  fontFamily: "'JetBrains Mono', monospace",
  color,
  border: `1px solid ${color}55`,
  borderRadius: 3,
  padding: '1px 6px',
  marginRight: 4,
  marginBottom: 4,
  display: 'inline-block',
});

const fieldStyle: React.CSSProperties = {
  fontFamily: "'JetBrains Mono', monospace",
  fontSize: 11,
  color: '#c8c8d4',
  background: 'rgba(255,255,255,0.04)',
  border: '1px solid rgba(240,176,96,0.2)',
  borderRadius: 4,
  padding: '5px 8px',
};

export default function RolePicker() {
  const rolesRead = usePanelRead('/api/crew/roles', isRolesPayload);
  const rosterRead = usePanelRead(ROSTER_URL, isRosterPayload);
  const roles = rolesRead.state.data?.roles ?? null;
  const roster = rosterRead.state.data?.crew ?? [];
  const panelRef = useRef<HTMLDivElement>(null);
  const [selectedAgentId, setSelectedAgentId] = useState('');
  const [expanded, setExpanded] = useState<string | null>(null);
  const [result, setResult] = useState<ApplyResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  useCrewWrites(roleWrites);

  const keyOf = (roleId: string): string => `${selectedAgentId}/${roleId}`;

  const apply = (roleId: string): void => {
    setError(null);
    setResult(null);
    if (!selectedAgentId) {
      setError('Select a crew member to apply the role to.');
      return;
    }
    const key = keyOf(roleId);
    void roleWrites.send({
      key,
      url: `/api/crew/${encodeURIComponent(selectedAgentId)}/apply-role`,
      method: 'POST',
      json: { role_id: roleId },
      name: 'Apply',
      what: 'role',
      done: 'applied',
      says: (body) => typeof body.applied_role === 'string' && Array.isArray(body.skills_acquired) && Array.isArray(body.tools_granted),
      whenDone: (body) => setResult({
        key, skills: (body.skills_acquired as unknown[]).length, tools: (body.tools_granted as unknown[]).length,
      }),
    });
  };

  return (
    <div ref={panelRef} data-testid="role-picker" style={{ fontFamily: "'JetBrains Mono', monospace", color: '#c8c8d4' }}>
      <div style={{ fontSize: 11, color: '#a8a8b8', marginBottom: 10, letterSpacing: 0.5 }}>
        Apply a role as a starting template (skills + tools). Per-agent grants and
        restrictions override the role.
      </div>

      <Field label="Apply to crew member" style={{ marginBottom: 14, width: 'fit-content', minWidth: 240 }}>
        {(agentControl) => (
          <Select
            {...agentControl}
            data-testid="role-agent-select"
            value={selectedAgentId}
            onChange={(e) => { setSelectedAgentId(e.target.value); setResult(null); setError(null); }}
            style={fieldStyle}
          >
            <option value="">Select crew member…</option>
            {roster.map((r) => (
              <option key={r.agent_id} value={r.agent_id}>
                {r.callsign || r.agent_id}{r.post ? ` — ${r.post}` : ''}
              </option>
            ))}
          </Select>
        )}
      </Field>
      <ResourceStatus label="Crew roster" state={rosterRead.state} onRetry={() => rosterRead.retry(panelRef.current)} />

      {error && (
        <div data-testid="role-error" style={{ fontSize: 11, color: '#d05050', marginBottom: 8 }}>
          {error}
        </div>
      )}

      <ResourceStatus label="Roles" state={rolesRead.state} onRetry={() => rolesRead.retry(panelRef.current)} />
      {roles === null ? null : roles.length === 0 ? (
        <div data-testid="role-empty" style={{ fontSize: 11, color: '#8888a0', padding: '8px 0' }}>
          No roles available.
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {roles.map((role) => {
            const accent = deptColor(role.department);
            const isOpen = expanded === role.role_id;
            const key = keyOf(role.role_id);
            const write = roleWrites.get(key);
            return (
              <div
                key={role.role_id}
                data-testid={`role-${role.role_id}`}
                style={{
                  border: `1px solid ${accent}40`,
                  borderLeft: `3px solid ${accent}`,
                  borderRadius: 5,
                  padding: '8px 12px',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12 }}>
                  <Disclosure
                    data-testid={`role-expand-${role.role_id}`}
                    expanded={isOpen}
                    onToggle={() => setExpanded(isOpen ? null : role.role_id)}
                    style={{ background: 'transparent', border: 'none', cursor: 'pointer', textAlign: 'left', color: '#c8c8d4', padding: 0 }}
                  >
                    <span style={{ fontSize: 12 }}>{role.title || role.agent_type}</span>
                    {role.department && (
                      <span style={{ ...chipStyle(accent, false), marginLeft: 8 }}>
                        {role.department.toUpperCase()}
                      </span>
                    )}
                    <span style={{ fontSize: 9, color: '#8888a0', marginLeft: 8 }}>
                      {role.skills.length} skills · {role.tools.length} tools · {role.capabilities.length} caps
                    </span>
                  </Disclosure>
                  <Button
                    data-testid={`role-apply-${role.role_id}`}
                    onClick={() => apply(role.role_id)}
                    pending={write.busy}
                    style={chipStyle('#f0b060')}
                  >
                    {write.busy ? 'Applying…' : 'Apply'}
                  </Button>
                </div>

                {isOpen && (
                  <div data-testid={`role-detail-${role.role_id}`} style={{ marginTop: 8 }}>
                    {role.skills.length > 0 && (
                      <div style={{ marginBottom: 6 }}>
                        <div style={{ fontSize: 9, color: '#8888a0', marginBottom: 3 }}>SKILLS</div>
                        <div>{role.skills.map((s) => <span key={s.id} style={tagStyle('#50b0a0')}>{s.id}</span>)}</div>
                      </div>
                    )}
                    {role.tools.length > 0 && (
                      <div style={{ marginBottom: 6 }}>
                        <div style={{ fontSize: 9, color: '#8888a0', marginBottom: 3 }}>TOOLS</div>
                        <div>{role.tools.map((t) => <span key={t} style={tagStyle('#f0b060')}>{t}</span>)}</div>
                      </div>
                    )}
                    {role.capabilities.length > 0 && (
                      <div style={{ marginBottom: 2 }}>
                        <div style={{ fontSize: 9, color: '#8888a0', marginBottom: 3 }}>CAPABILITIES (SERVES)</div>
                        <div>{role.capabilities.map((c) => <span key={c} style={tagStyle('#a070d0')}>{c}</span>)}</div>
                      </div>
                    )}
                  </div>
                )}

                {result && result.key === key && (
                  <div data-testid={`role-result-${role.role_id}`} style={{ marginTop: 8, fontSize: 10, color: '#50b0a0' }}>
                    Applied — {result.skills} skills, {result.tools} tools granted.
                  </div>
                )}
                {write.text && (
                  <div
                    role="status"
                    data-testid={`role-note-${role.role_id}`}
                    style={{ marginTop: 8, fontSize: 10, color: '#d05050', overflowWrap: 'anywhere' }}
                  >
                    {write.text}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
