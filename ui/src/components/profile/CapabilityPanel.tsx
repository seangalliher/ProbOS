/** AD-983c: CapabilityPanel — the Captain surface for per-agent tool/skill
 *  enablement (the AD-983 Copilot-parity epic, generalizing the AD-982 vision
 *  toggle from one flag to the full tool/skill set).
 *
 *  Bound to the AD-983b API:
 *    GET  /api/agent/{id}/capabilities      -> { tools: [...], skills: [...] }
 *    POST /api/agent/{id}/capabilities/set   { kind, id, enabled, reason }
 *
 *  Each capability has granted + source (grant / restriction / role_default /
 *  dept_default), so a Captain grant is visually distinct from a role/department
 *  default. Toggling is optimistic with revert-on-failure (the AD-982 pattern).
 *  HXI: stroke-only, amber active / dim inactive, NO emoji.
 */
import { useEffect, useState, useCallback } from 'react';
import { provenanceWord } from '../crew/crewTruth';
import { ResourceStatus } from '../ui/ResourceStatus';
import { failedResource, idleResource, loadingResource, readErrorStatus, readResource } from '../../utils/resourceState';
import type { ResourceState } from '../../utils/resourceState';

export interface AgentCapability {
  id: string;
  name: string;
  description?: string;
  granted: boolean;
  source: string;  // 'grant' | 'restriction' | 'role_default' | 'dept_default'
  origin?: string; // AD-1000a: 'built_in' | 'mcp' | 'extension' (tool provenance)
  permission?: string; // AD-1312 S1a: the permission a tool grant or restriction names (tool rows only)
}

/** AD-1000a: a mesh-intent capability (the third axis). Pool-served + ship-wide,
 *  so read-only here — shown for visibility, not per-agent toggled.
 *  AD-1006: ``served`` flags whether THIS agent declares (fulfils) the intent —
 *  its own specialty — vs the ship-wide reachable surface every agent can call.
 *  AD-1008: ``granted``/``source`` carry the per-agent enablement state so a
 *  CAN-REQUEST capability can be disabled per agent (an explicit restriction
 *  blocks origination; agent-precedence over the role/ship default). */
export interface MeshIntent {
  id: string;
  name: string;
  description?: string;
  usage_hint?: string;
  requires_consensus: boolean;
  tier: string;
  origin: string;
  reachable: boolean;
  served?: boolean;
  granted?: boolean;
  source?: string;
}

interface CapabilitiesResponse {
  tools: AgentCapability[];
  skills: AgentCapability[];
  mesh_intents: MeshIntent[];
}

const _AMBER = '#f0b060';
const _DIM = '#666680';

async function fetchCapabilities(agentId: string): Promise<CapabilitiesResponse> {
  const resp = await fetch(`/api/agent/${agentId}/capabilities`);
  if (!resp.ok) throw new Error(`capabilities fetch failed: ${resp.status}`);
  const data = await resp.json();
  return {
    tools: Array.isArray(data?.tools) ? data.tools : [],
    skills: Array.isArray(data?.skills) ? data.skills : [],
    mesh_intents: Array.isArray(data?.mesh_intents) ? data.mesh_intents : [],
  };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

// AD-1312 S1a: the same route as fetchCapabilities, but a failed read rejects with the status it classified.
async function readCapabilities(agentId: string): Promise<CapabilitiesResponse> {
  const data = await readResource(`/api/agent/${encodeURIComponent(agentId)}/capabilities`, isRecord);
  return {
    tools: Array.isArray(data.tools) ? data.tools : [],
    skills: Array.isArray(data.skills) ? data.skills : [],
    mesh_intents: Array.isArray(data.mesh_intents) ? data.mesh_intents : [],
  };
}

async function setCapability(
  agentId: string,
  kind: 'tool' | 'skill' | 'capability',
  id: string,
  enabled: boolean,
): Promise<boolean> {
  const resp = await fetch(`/api/agent/${agentId}/capabilities/set`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      kind,
      id,
      enabled,
      reason: enabled ? 'Captain enabled capability' : 'Captain disabled capability',
    }),
  });
  return resp.ok;
}

function sourceLabel(source: string): string {
  switch (source) {
    case 'grant': return 'granted';
    case 'restriction': return 'restricted';
    case 'role_default': return 'role default';
    case 'dept_default': return 'dept default';
    default: return source;
  }
}

/** AD-1000a: human label for the tool source taxonomy (built_in / mcp / extension). */
function originLabel(origin?: string): string {
  switch (origin) {
    case 'built_in': return 'built-in';
    case 'mcp': return 'MCP';
    case 'extension': return 'extension';
    default: return '';
  }
}

interface RowProps {
  cap: AgentCapability;
  kind: 'tool' | 'skill';
  onToggle: (kind: 'tool' | 'skill', cap: AgentCapability) => void;
}

function CapabilityRow({ cap, kind, onToggle }: RowProps) {
  return (
    <div
      data-testid={`cap-row-${kind}-${cap.id}`}
      style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '3px 0', fontSize: 11 }}
    >
      <button
        data-testid={`cap-toggle-${kind}-${cap.id}`}
        aria-pressed={cap.granted}
        onClick={() => onToggle(kind, cap)}
        title={cap.granted
          ? `Enabled (${sourceLabel(cap.source)}) — click to disable`
          : `Disabled (${sourceLabel(cap.source)}) — click to enable`}
        style={{
          background: cap.granted ? 'rgba(240,176,96,0.15)' : 'rgba(255,255,255,0.05)',
          border: `1px solid ${cap.granted ? 'rgba(240,176,96,0.5)' : 'rgba(255,255,255,0.15)'}`,
          borderRadius: 4, padding: '1px 8px', cursor: 'pointer', flexShrink: 0,
          color: cap.granted ? _AMBER : _DIM, fontSize: 10, minWidth: 52,
        }}
      >
        {cap.granted ? 'On' : 'Off'}
      </button>
      <span style={{ color: '#c8c8d4' }}>{cap.name}</span>
      {originLabel(cap.origin) && (
        <span
          data-testid={`cap-origin-${kind}-${cap.id}`}
          style={{ color: '#7a8aa0', fontSize: 9, letterSpacing: 0.5 }}
        >
          {originLabel(cap.origin)}
        </span>
      )}
      <span style={{ color: _DIM, fontSize: 9, letterSpacing: 0.5 }}>{sourceLabel(cap.source)}</span>
    </div>
  );
}

/** AD-1000a: a row for a mesh-intent capability. AD-1008: when ``onToggle`` is
 *  provided (the CAN-REQUEST surface) the row carries an On/Off button that
 *  enables/disables the capability for this agent (an explicit disable blocks
 *  origination — agent-precedence over the role/ship default). SERVES rows omit
 *  the toggle (their enablement is defined by the agent's role). A consensus
 *  badge flags write intents. */
function MeshIntentRow({ mi, onToggle }: { mi: MeshIntent; onToggle?: (mi: MeshIntent) => void }) {
  const granted = mi.granted ?? true;
  return (
    <div
      data-testid={`mesh-row-${mi.id}`}
      title={mi.description || mi.name}
      style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '2px 0', fontSize: 11 }}
    >
      {onToggle && (
        <button
          data-testid={`mesh-toggle-${mi.id}`}
          aria-pressed={granted}
          onClick={() => onToggle(mi)}
          title={granted
            ? 'Enabled — click to disable for this agent'
            : 'Disabled — click to enable for this agent'}
          style={{
            background: granted ? 'rgba(240,176,96,0.15)' : 'rgba(255,255,255,0.05)',
            border: `1px solid ${granted ? 'rgba(240,176,96,0.5)' : 'rgba(255,255,255,0.15)'}`,
            borderRadius: 4, padding: '1px 8px', cursor: 'pointer', flexShrink: 0,
            color: granted ? _AMBER : _DIM, fontSize: 10, minWidth: 52,
          }}
        >
          {granted ? 'On' : 'Off'}
        </button>
      )}
      <span style={{
        color: !granted ? _DIM : (mi.reachable ? '#c8c8d4' : _DIM),
        textDecoration: granted ? 'none' : 'line-through',
      }}>{mi.name}</span>
      {mi.requires_consensus && (
        <span
          data-testid={`mesh-consensus-${mi.id}`}
          title="Requires multi-agent consensus to run"
          style={{
            color: _AMBER, fontSize: 9, letterSpacing: 0.5,
            border: `1px solid rgba(240,176,96,0.4)`, borderRadius: 3, padding: '0 4px',
          }}
        >
          consensus
        </span>
      )}
      <span style={{ color: '#7a8aa0', fontSize: 9, letterSpacing: 0.5 }}>{originLabel(mi.origin)}</span>
    </div>
  );
}

interface CapabilityPanelProps {
  agentId: string;
  /** Optional injected fetchers (tests). Default to the real API. */
  deps?: {
    fetchCapabilities?: (agentId: string) => Promise<CapabilitiesResponse>;
    setCapability?: (
      agentId: string, kind: 'tool' | 'skill' | 'capability', id: string, enabled: boolean,
    ) => Promise<boolean>;
  };
  /** AD-1312 S1a: 'inspect' shows what the ship reports and writes nothing; any other value is the editor. */
  mode?: 'edit' | 'inspect';
}

/** AD-983c: the per-agent capability enablement editor (Personnel's Service Record). */
function CapabilityEditor({ agentId, deps }: CapabilityPanelProps) {
  const _fetch = deps?.fetchCapabilities ?? fetchCapabilities;
  const _set = deps?.setCapability ?? setCapability;
  const [tools, setTools] = useState<AgentCapability[]>([]);
  const [skills, setSkills] = useState<AgentCapability[]>([]);
  const [meshIntents, setMeshIntents] = useState<MeshIntent[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState(false);

  useEffect(() => {
    let alive = true;
    setLoaded(false);
    setError(false);
    _fetch(agentId)
      .then((data) => {
        if (!alive) return;
        setTools(data.tools);
        setSkills(data.skills);
        setMeshIntents(data.mesh_intents);
        setLoaded(true);
      })
      .catch(() => { if (alive) { setError(true); setLoaded(true); } });
    return () => { alive = false; };
  }, [agentId, _fetch]);

  const onToggle = useCallback((kind: 'tool' | 'skill', cap: AgentCapability) => {
    const next = !cap.granted;
    const setList = kind === 'tool' ? setTools : setSkills;
    // optimistic
    setList((prev) => prev.map((c) => (c.id === cap.id ? { ...c, granted: next } : c)));
    void _set(agentId, kind, cap.id, next).then((ok) => {
      if (!ok) {
        // revert on failure
        setList((prev) => prev.map((c) => (c.id === cap.id ? { ...c, granted: cap.granted } : c)));
      }
    }).catch(() => {
      setList((prev) => prev.map((c) => (c.id === cap.id ? { ...c, granted: cap.granted } : c)));
    });
  }, [agentId, _set]);

  // AD-1008: toggle a CAN-REQUEST mesh capability per agent. enabled=false issues
  // an IntentGrant restriction (blocks origination on both the conversational
  // [MESH] and agentic-loop paths); enabled=true grants it (agent-precedence over
  // the role/ship default). Optimistic with revert-on-failure (the AD-982 pattern).
  const onToggleCapability = useCallback((mi: MeshIntent) => {
    const prevGranted = mi.granted ?? true;
    const next = !prevGranted;
    setMeshIntents((prev) => prev.map((m) => (
      m.id === mi.id ? { ...m, granted: next, source: next ? 'role_default' : 'restriction' } : m
    )));
    const revert = () => setMeshIntents((prev) => prev.map((m) => (
      m.id === mi.id ? { ...m, granted: prevGranted, source: mi.source } : m
    )));
    void _set(agentId, 'capability', mi.id, next).then((ok) => { if (!ok) revert(); }).catch(revert);
  }, [agentId, _set]);

  if (!loaded) {
    return <div data-testid="cap-panel-loading" style={{ fontSize: 11, color: _DIM, padding: '4px 0' }}>Loading capabilities…</div>;
  }
  if (error) {
    return <div data-testid="cap-panel-error" style={{ fontSize: 11, color: _DIM, padding: '4px 0' }}>Capabilities unavailable.</div>;
  }

  // AD-1006: partition the mesh capabilities into what THIS agent SERVES (its
  // own specialty intents) vs the ship-wide surface it CAN REQUEST (identical
  // for every agent). A backend without the ``served`` flag leaves every intent
  // in "can request" — byte-identical to the pre-AD-1006 single section.
  const servedIntents = meshIntents.filter((mi) => mi.served);
  const reachableIntents = meshIntents.filter((mi) => !mi.served);

  return (
    <div data-testid="capability-panel">
      <div style={{ fontSize: 10, color: _DIM, letterSpacing: 1, margin: '6px 0 4px' }}>
        TOOLS ({tools.length})
      </div>
      {tools.length === 0 ? (
        <div data-testid="cap-tools-empty" style={{ fontSize: 11, color: '#555568', padding: '2px 0', lineHeight: 1.5 }}>
          No tools wired into this agent&apos;s context. Tools are callable
          functions (file I/O, web fetch, run code) &mdash; granted from the
          agent&apos;s role or enabled individually.
        </div>
      ) : (
        tools.map((c) => <CapabilityRow key={c.id} cap={c} kind="tool" onToggle={onToggle} />)
      )}
      <div style={{ fontSize: 10, color: _DIM, letterSpacing: 1, margin: '10px 0 4px' }}>
        SKILLS ({skills.length})
      </div>
      {skills.length === 0 ? (
        <div style={{ fontSize: 11, color: '#555568', padding: '2px 0' }}>No skills.</div>
      ) : (
        skills.map((c) => <CapabilityRow key={c.id} cap={c} kind="skill" onToggle={onToggle} />)
      )}

      {/* AD-1006: capabilities this agent SERVES — its specialty intents.
          Read-only: enablement of a served intent is governed by the agent's
          role (the AD-1009 role layer), not a per-agent origination gate. */}
      <div style={{ fontSize: 10, color: _DIM, letterSpacing: 1, margin: '12px 0 1px' }}>
        CAPABILITIES — SERVES ({servedIntents.length})
      </div>
      <div style={{ color: '#555568', fontSize: 9, lineHeight: 1.4, marginBottom: 4 }}>
        Mesh intents only this agent fulfils — defined by its role.
      </div>
      {servedIntents.length === 0 ? (
        <div data-testid="cap-serves-empty" style={{ fontSize: 11, color: '#555568', padding: '2px 0' }}>
          No specialty intents — this agent works through its skills and reasoning.
        </div>
      ) : (
        servedIntents.map((mi) => <MeshIntentRow key={mi.id} mi={mi} />)
      )}

      {/* AD-1006/1008: ship-wide surface any agent can request (served by other
          crew/pools). AD-1008: toggleable per agent — disabling blocks this
          agent from originating the request. */}
      <div style={{ fontSize: 10, color: _DIM, letterSpacing: 1, margin: '12px 0 1px' }}>
        CAPABILITIES — CAN REQUEST ({reachableIntents.length})
      </div>
      <div style={{ color: '#555568', fontSize: 9, lineHeight: 1.4, marginBottom: 4 }}>
        Ship-wide mesh surface any agent can request; served by other crew or pools.
        Disable to block this agent from requesting one.
      </div>
      {reachableIntents.length === 0 ? (
        <div style={{ fontSize: 11, color: '#555568', padding: '2px 0' }}>No mesh capabilities.</div>
      ) : (
        reachableIntents.map((mi) => <MeshIntentRow key={mi.id} mi={mi} onToggle={onToggleCapability} />)
      )}
    </div>
  );
}

/** AD-1312 S1a: a tool row's provenance in words, with the permission its grant or restriction names. */
function toolProvenance(cap: AgentCapability): string {
  const word = provenanceWord(cap.source, 'tool');
  return typeof cap.permission === 'string' && cap.permission !== '' ? `${word} · ${cap.permission}` : word;
}

/** AD-1312 S1a: a tool or skill row with no control: its name, its origin and where it comes from. */
function CapabilityInspectRow({ cap, kind }: { cap: AgentCapability; kind: 'tool' | 'skill' }) {
  return (
    <div
      data-testid={`cap-row-${kind}-${cap.id}`}
      style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '3px 0', fontSize: 11 }}
    >
      <span style={{ color: '#c8c8d4' }}>{cap.name}</span>
      {originLabel(cap.origin) && (
        <span
          data-testid={`cap-origin-${kind}-${cap.id}`}
          style={{ color: '#7a8aa0', fontSize: 9, letterSpacing: 0.5 }}
        >
          {originLabel(cap.origin)}
        </span>
      )}
      <span data-testid={`cap-source-${kind}-${cap.id}`} style={{ color: _DIM, fontSize: 9, letterSpacing: 0.5 }}>
        {kind === 'tool' ? toolProvenance(cap) : provenanceWord(cap.source, 'skill')}
      </span>
    </div>
  );
}

/** AD-1312 S1a: a mesh-intent row with no control. An explicit restriction reads as disabled for this crew member. */
function MeshIntentInspectRow({ mi }: { mi: MeshIntent }) {
  const granted = mi.granted ?? true;
  return (
    <div
      data-testid={`mesh-row-${mi.id}`}
      title={mi.description || mi.name}
      style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '2px 0', fontSize: 11 }}
    >
      <span style={{
        color: !granted ? _DIM : (mi.reachable ? '#c8c8d4' : _DIM),
        textDecoration: granted ? 'none' : 'line-through',
      }}>{mi.name}</span>
      {mi.requires_consensus && (
        <span
          data-testid={`mesh-consensus-${mi.id}`}
          title="Requires multi-agent consensus to run"
          style={{
            color: _AMBER, fontSize: 9, letterSpacing: 0.5,
            border: `1px solid rgba(240,176,96,0.4)`, borderRadius: 3, padding: '0 4px',
          }}
        >
          consensus
        </span>
      )}
      {originLabel(mi.origin) && (
        <span style={{ color: '#7a8aa0', fontSize: 9, letterSpacing: 0.5 }}>{originLabel(mi.origin)}</span>
      )}
      <span data-testid={`mesh-source-${mi.id}`} style={{ color: _DIM, fontSize: 9, letterSpacing: 0.5 }}>
        {mi.granted === false ? 'Disabled for this crew member' : provenanceWord(mi.source, 'mesh')}
      </span>
    </div>
  );
}

/** AD-1312 S1a: what the ship reports for this crew member, read-only. A failed read says why, through
 *  ResourceStatus, and offers Retry when a retry could help. */
function CapabilityInspect({ agentId, deps }: Pick<CapabilityPanelProps, 'agentId' | 'deps'>) {
  const _fetch = deps?.fetchCapabilities ?? readCapabilities;
  const [state, setState] = useState<ResourceState<CapabilitiesResponse>>(
    () => loadingResource(idleResource<CapabilitiesResponse>(agentId), agentId),
  );
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let alive = true;
    setState((previous) => loadingResource(previous, agentId));
    _fetch(agentId)
      .then((data) => {
        if (alive) {
          setState({
            ...idleResource<CapabilitiesResponse>(agentId),
            status: 'ready', data, observedAt: Date.now(), lastSuccess: 'ready',
          });
        }
      })
      .catch((error: unknown) => {
        if (alive) setState(failedResource(idleResource<CapabilitiesResponse>(agentId), readErrorStatus(error)));
      });
    return () => { alive = false; };
  }, [agentId, _fetch, attempt]);

  // A result for another crew member is never shown under this one while its own read is pending.
  const current = state.identity === agentId
    ? state
    : loadingResource(idleResource<CapabilitiesResponse>(agentId), agentId);
  if (current.status !== 'ready' || current.data === null) {
    return <ResourceStatus label="Capabilities" state={current} onRetry={() => setAttempt((n) => n + 1)} />;
  }

  const { tools, skills, mesh_intents: meshIntents } = current.data;
  const servedIntents = meshIntents.filter((mi) => mi.served);
  const reachableIntents = meshIntents.filter((mi) => !mi.served);

  return (
    <div data-testid="capability-panel" data-mode="inspect">
      <div style={{ fontSize: 10, color: _DIM, letterSpacing: 1, margin: '6px 0 4px' }}>
        EXPLICIT TOOL GRANTS AND RESTRICTIONS ({tools.length})
      </div>
      {tools.length === 0 ? (
        <div data-testid="cap-tools-empty" style={{ fontSize: 11, color: '#555568', padding: '2px 0', lineHeight: 1.5 }}>
          No explicit tool grants or restrictions were returned.
        </div>
      ) : (
        tools.map((c) => <CapabilityInspectRow key={c.id} cap={c} kind="tool" />)
      )}
      <div style={{ fontSize: 10, color: _DIM, letterSpacing: 1, margin: '10px 0 4px' }}>
        SKILLS ({skills.length})
      </div>
      {skills.length === 0 ? (
        <div style={{ fontSize: 11, color: '#555568', padding: '2px 0' }}>No skills returned.</div>
      ) : (
        skills.map((c) => <CapabilityInspectRow key={c.id} cap={c} kind="skill" />)
      )}

      <div style={{ fontSize: 10, color: _DIM, letterSpacing: 1, margin: '12px 0 4px' }}>
        CAPABILITIES — SERVES ({servedIntents.length})
      </div>
      {servedIntents.length === 0 ? (
        <div data-testid="cap-serves-empty" style={{ fontSize: 11, color: '#555568', padding: '2px 0' }}>
          Serves no mesh intents of its own.
        </div>
      ) : (
        servedIntents.map((mi) => <MeshIntentInspectRow key={mi.id} mi={mi} />)
      )}

      <div style={{ fontSize: 10, color: _DIM, letterSpacing: 1, margin: '12px 0 1px' }}>
        CAPABILITIES — CAN REQUEST ({reachableIntents.length})
      </div>
      <div style={{ color: '#555568', fontSize: 9, lineHeight: 1.4, marginBottom: 4 }}>
        Ship-wide mesh intents this crew member may request; served by other crew or pools.
      </div>
      {reachableIntents.length === 0 ? (
        <div style={{ fontSize: 11, color: '#555568', padding: '2px 0' }}>No mesh intents returned.</div>
      ) : (
        reachableIntents.map((mi) => <MeshIntentInspectRow key={mi.id} mi={mi} />)
      )}
    </div>
  );
}

/** The reusable per-agent capability panel (AD-983c). By default the editor, rendered on the personnel
 *  ServiceRecord; with mode "inspect" (AD-1312 S1a) the read-only view the profile's Service tab shows. */
export function CapabilityPanel({ agentId, deps, mode }: CapabilityPanelProps): React.JSX.Element {
  return mode === 'inspect'
    ? <CapabilityInspect agentId={agentId} deps={deps} />
    : <CapabilityEditor agentId={agentId} deps={deps} />;
}

export { fetchCapabilities, setCapability, readCapabilities };
