/** AD-1000c + AD-1002: Profile Service Configuration tab — the per-agent hub.
 *
 *  The "button on the profile card" from the Agent Customizations epic (#944):
 *  a dedicated, crew-only tab that gives each agent's configuration a first-class
 *  home. Hosts the full set of axes (VS Code Agent Customizations parity):
 *    - Tool access and capabilities (AD-1312 S1a: CapabilityPanel in inspect mode;
 *      Personnel holds the switches)
 *    - Instructions (AD-1002: the composing Standing-Order tiers + identity)
 *    - Model (AD-1002: the agent's resolved LLM tier)
 *
 *  Instructions + Model are READ-ONLY (the standing-order tiers + tier selection
 *  are configured elsewhere; this surfaces what shapes the agent). HXI: stroke/
 *  text only, no emoji.
 */
import { useEffect, useState, useCallback } from 'react';
import { useStore } from '../../store/useStore';
import { toolAccessFromRecord } from '../crew/crewTruth';
import { Button } from '../ui/Button';
import { ResourceStatus } from '../ui/ResourceStatus';
import { failedResource, idleResource, loadingResource, readErrorStatus, readResource } from '../../utils/resourceState';
import type { ResourceState } from '../../utils/resourceState';
import { CapabilityPanel } from './CapabilityPanel';

const _AMBER = '#f0b060';
const _DIM = '#666680';

export interface InstructionTier {
  tier: string;
  source_file: string | null;
  present: boolean;
  char_count: number;
}
export interface AgentInstructions {
  agent_type: string;
  department: string | null;
  instructions: { present: boolean; char_count: number; preview: string };
  standing_order_tiers: InstructionTier[];
  model: { resolved_tier: string; available_tiers: string[]; note: string };
}

export async function fetchInstructions(agentId: string): Promise<AgentInstructions> {
  const resp = await fetch(`/api/agent/${agentId}/instructions`);
  if (!resp.ok) throw new Error(`instructions fetch failed: ${resp.status}`);
  return resp.json();
}

function tierLabel(tier: string): string {
  switch (tier) {
    case 'federation': return 'Federation';
    case 'ship': return 'Ship';
    case 'department': return 'Department';
    case 'agent': return 'Personal';
    default: return tier;
  }
}

interface InstructionsProps {
  agentId: string;
  fetcher?: (agentId: string) => Promise<AgentInstructions>;
}

/** AD-1002: read-only Instructions + Model sections. */
export function InstructionsSection({ agentId, fetcher }: InstructionsProps) {
  const _fetch = fetcher ?? fetchInstructions;
  const [info, setInfo] = useState<AgentInstructions | null>(null);
  const [error, setError] = useState(false);

  const load = useCallback(async () => {
    setError(false);
    try { setInfo(await _fetch(agentId)); } catch { setError(true); }
  }, [agentId, _fetch]);

  useEffect(() => { void load(); }, [load]);

  if (error) {
    return <div data-testid="instructions-error" style={{ color: _DIM, fontSize: 11, padding: '4px 0' }}>Instructions unavailable.</div>;
  }
  if (info === null) {
    return <div data-testid="instructions-loading" style={{ color: _DIM, fontSize: 11, padding: '4px 0' }}>Loading…</div>;
  }

  return (
    <div data-testid="instructions-section">
      <div style={{ fontSize: 10, color: '#8888a0', letterSpacing: 1, margin: '14px 0 4px' }}>
        INSTRUCTIONS
      </div>
      <div style={{ color: _DIM, fontSize: 10, marginBottom: 6 }}>
        The standing-order tiers that compose this agent's behavior. Read-only.
      </div>
      {info.standing_order_tiers.map((t) => (
        <div
          key={t.tier}
          data-testid={`instr-tier-${t.tier}`}
          style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '2px 0', fontSize: 11 }}
        >
          <span style={{ color: t.present ? '#c8d0e0' : _DIM, minWidth: 96 }}>{tierLabel(t.tier)}</span>
          <span style={{ color: t.present ? _AMBER : '#555568', fontSize: 9 }}>
            {t.present ? `${t.char_count} chars` : 'none'}
          </span>
          {t.source_file && <span style={{ color: '#555568', fontSize: 9, fontFamily: 'monospace' }}>{t.source_file}</span>}
        </div>
      ))}

      <div style={{ fontSize: 10, color: '#8888a0', letterSpacing: 1, margin: '14px 0 4px' }}>
        MODEL
      </div>
      <div data-testid="model-resolved" style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 11 }}>
        <span style={{ color: '#c8d0e0', minWidth: 96 }}>Tier</span>
        <span style={{ color: _AMBER, fontSize: 11 }}>{info.model.resolved_tier}</span>
      </div>
      <div style={{ color: _DIM, fontSize: 10, marginTop: 4 }}>
        Available: {info.model.available_tiers.join(' · ') || 'none'}
      </div>
      <div style={{ color: '#555568', fontSize: 9, lineHeight: 1.5, marginTop: 4 }}>{info.model.note}</div>
    </div>
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

/** AD-1312 S1a: the tools the service record resolves at read access or more (`null`: the record did not say). */
export async function readToolAccess(agentId: string): Promise<string[] | null> {
  const record = await readResource(`/api/crew/${encodeURIComponent(agentId)}/record`, isRecord);
  return toolAccessFromRecord(record);
}

interface ToolAccessData {
  tools: string[] | null;
}

interface ToolAccessProps {
  agentId: string;
  fetcher?: (agentId: string) => Promise<string[] | null>;
}

const SERVICE_NOTE = "What this crew member can use and request, as the ship's records report it. "
  + 'Nothing here changes access; use Personnel for that.';
const TOOL_ACCESS_NOTE = 'Tools at read access or higher, as the service record resolves them from rank, '
  + 'department and explicit grants. The permission level and the deciding rule are not reported here.';

/** AD-1312 S1a: the tools the agent can use, resolved by the ship, read-only. A failed read says why and does not
 *  hide the sections below it. */
function ToolAccessSection({ agentId, fetcher }: ToolAccessProps) {
  const _fetch = fetcher ?? readToolAccess;
  const [state, setState] = useState<ResourceState<ToolAccessData>>(
    () => loadingResource(idleResource<ToolAccessData>(agentId), agentId),
  );
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let alive = true;
    setState((previous) => loadingResource(previous, agentId));
    _fetch(agentId)
      .then((tools) => {
        if (alive) {
          setState({
            ...idleResource<ToolAccessData>(agentId),
            status: 'ready', data: { tools }, observedAt: Date.now(), lastSuccess: 'ready',
          });
        }
      })
      .catch((error: unknown) => {
        if (alive) setState(failedResource(idleResource<ToolAccessData>(agentId), readErrorStatus(error)));
      });
    return () => { alive = false; };
  }, [agentId, _fetch, attempt]);

  // A result for another crew member is never shown under this one while its own read is pending.
  const current = state.identity === agentId
    ? state
    : loadingResource(idleResource<ToolAccessData>(agentId), agentId);
  if (current.status !== 'ready' || current.data === null) {
    return <ResourceStatus label="Tool access" state={current} onRetry={() => setAttempt((n) => n + 1)} />;
  }

  const { tools } = current.data;
  if (tools === null) {
    return (
      <div data-testid="tool-access" style={{ fontSize: 11, color: '#555568', padding: '2px 0' }}>
        Tool access not reported.
      </div>
    );
  }
  return (
    <div data-testid="tool-access">
      <div style={{ fontSize: 10, color: _DIM, letterSpacing: 1, margin: '6px 0 4px' }}>
        TOOL ACCESS ({tools.length})
      </div>
      <div style={{ color: '#555568', fontSize: 9, lineHeight: 1.4, marginBottom: 4 }}>{TOOL_ACCESS_NOTE}</div>
      {tools.length === 0 ? (
        <div data-testid="tool-access-empty" style={{ fontSize: 11, color: '#555568', padding: '2px 0' }}>
          No tools at read access or higher were resolved.
        </div>
      ) : (
        tools.map((id) => (
          <div key={id} data-testid={`tool-access-${id}`} style={{ fontSize: 11, color: '#c8c8d4', padding: '2px 0' }}>
            {id}
          </div>
        ))
      )}
    </div>
  );
}

interface Props {
  agentId: string;
  /** Optional injected fetchers, forwarded to children (tests). */
  deps?: React.ComponentProps<typeof CapabilityPanel>['deps'] & {
    fetchInstructions?: (agentId: string) => Promise<AgentInstructions>;
    fetchToolAccess?: (agentId: string) => Promise<string[] | null>;
  };
}

export function ProfileServiceTab({ agentId, deps }: Props) {
  return (
    <div
      data-testid="profile-service-tab"
      style={{ padding: '10px 12px', overflowY: 'auto', height: '100%', fontSize: 12 }}
    >
      <div style={{ fontSize: 10, color: '#8888a0', letterSpacing: 1, marginBottom: 6 }}>
        SERVICE CONFIGURATION
      </div>
      <div style={{ color: '#666680', fontSize: 10, lineHeight: 1.6, marginBottom: 10 }}>{SERVICE_NOTE}</div>
      <Button
        data-testid="manage-access-in-personnel"
        onClick={() => useStore.getState().openPersonnelConsole(agentId)}
        style={{
          padding: '4px 10px', marginBottom: 10, fontSize: 10, letterSpacing: 0.5, color: _AMBER,
          background: 'rgba(240,176,96,0.08)', border: '1px solid rgba(240,176,96,0.4)', borderRadius: 4,
          cursor: 'pointer',
        }}
      >
        Manage access in Personnel
      </Button>
      <ToolAccessSection agentId={agentId} fetcher={deps?.fetchToolAccess} />
      <CapabilityPanel agentId={agentId} deps={deps} mode="inspect" />
      <InstructionsSection agentId={agentId} fetcher={deps?.fetchInstructions} />
    </div>
  );
}
