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
 *  default. AD-1312 S4: a press opens a one-change draft under its row; Apply reads the item
 *  again, writes once and reads again, so a row shows only what the ship reports (no optimistic flip).
 *  HXI: stroke-only, amber active / dim inactive, NO emoji.
 */
import { Fragment, useEffect, useState } from 'react';
import { AccessDraftStrip, useAccessDraft } from '../crew/AccessDraftStrip';
import {
  confirmSwitch, confirmTool, draftStatus, EXPLICIT_ONLY, FINISH_FIRST, GONE_TEXT, isSuccess, meshNowText, outcomeText,
  PRE_READ_FAILED, readAnswer, refusalMessage, REREAD_FAILED, rowIdentities, skillNowText, switchFingerprint, toggleTestId,
  toolFingerprint, toolNowText, type AccessDraft, type Confirmation, type RowIdentity, type Via, type WriteAnswer,
} from '../crew/accessDraft';
import { provenanceWord } from '../crew/crewTruth';
import { Disclosure } from '../ui/Disclosure';
import { ResourceStatus } from '../ui/ResourceStatus';
import { crewScopeFetch } from '../../utils/crewScopeFetch';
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
  grant_id?: string; // AD-1312 S4: the id of the grant record a tool row lists, so two records of one tool stay two rows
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

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

const isOptionalString = (value: unknown): boolean => value === undefined || typeof value === 'string';
const isOptionalBoolean = (value: unknown): boolean => value === undefined || typeof value === 'boolean';

const isCapabilityRow = (value: unknown): value is AgentCapability => isRecord(value)
  && typeof value.id === 'string' && typeof value.name === 'string' && typeof value.granted === 'boolean' && typeof value.source === 'string'
  && isOptionalString(value.permission) && isOptionalString(value.origin) && isOptionalString(value.grant_id) && isOptionalString(value.description);

const isMeshRow = (value: unknown): value is MeshIntent => isRecord(value)
  && typeof value.id === 'string' && typeof value.name === 'string' && typeof value.tier === 'string' && typeof value.origin === 'string'
  && typeof value.requires_consensus === 'boolean' && typeof value.reachable === 'boolean'
  && isOptionalBoolean(value.served) && isOptionalBoolean(value.granted)
  && isOptionalString(value.source) && isOptionalString(value.description) && isOptionalString(value.usage_hint);

// A missing list reads as []; a present one must hold only rows the panel can render.
const isRowList = (value: unknown, isRow: (row: unknown) => boolean): boolean => (
  value === undefined || (Array.isArray(value) && value.every(isRow))
);

function isCapabilitiesBody(payload: unknown): payload is Partial<CapabilitiesResponse> {
  return isRecord(payload) && isRowList(payload.tools, isCapabilityRow) && isRowList(payload.skills, isCapabilityRow)
    && isRowList(payload.mesh_intents, isMeshRow);
}

// AD-1312 S1a: a failed read rejects with the status it classified.
// AD-1312 S4 (S4-D15): a body holding a row the panel cannot render is a failed read, not a render error.
async function readCapabilities(agentId: string): Promise<CapabilitiesResponse> {
  const data = await readResource(`/api/agent/${encodeURIComponent(agentId)}/capabilities`, isCapabilitiesBody);
  return {
    tools: data.tools ?? [],
    skills: data.skills ?? [],
    mesh_intents: data.mesh_intents ?? [],
  };
}

async function setCapability(
  agentId: string,
  kind: 'tool' | 'skill' | 'capability',
  id: string,
  enabled: boolean,
): Promise<WriteAnswer> {
  const resp = await crewScopeFetch(`/api/agent/${agentId}/capabilities/set`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      kind,
      id,
      enabled,
      reason: enabled ? 'Captain enabled capability' : 'Captain disabled capability',
    }),
  });
  return readAnswer(resp);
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

type RouteKind = 'tool' | 'skill' | 'capability';
type SwitchDraft = Extract<AccessDraft, { enabled: boolean }> & { readonly kind: RouteKind };

const isSwitchDraft = (draft: AccessDraft): draft is SwitchDraft => (
  draft.kind === 'tool' || draft.kind === 'skill' || draft.kind === 'capability'
);
const routeKind = (draft: SwitchDraft): RouteKind => (draft.kind === 'capability' ? 'capability' : draft.kind);

const rowKeyOf = (kind: 'tool' | 'skill', identity: RowIdentity): string => `${kind}:${identity.key}`;
const meshKeyOf = (mi: MeshIntent): string => `mesh:${mi.id}`;
/** Every row key that renders an opener in one read: tools, skills and the CAN-REQUEST mesh rows (SERVES rows have none). */
const openerKeys = (data: CapabilitiesResponse): Set<string> => new Set([
  ...rowIdentities(data.tools).map(identity => rowKeyOf('tool', identity)),
  ...rowIdentities(data.skills).map(identity => rowKeyOf('skill', identity)),
  ...data.mesh_intents.filter(mi => !mi.served).map(meshKeyOf),
]);

/** The skill or mesh row a draft names in one read, or undefined when that read no longer lists it. */
const switchRowIn = (draft: SwitchDraft, data: CapabilitiesResponse): AgentCapability | MeshIntent | undefined => (
  draft.kind === 'skill'
    ? data.skills.find((row) => row.id === draft.itemId)
    : data.mesh_intents.find((row) => row.id === draft.itemId)
);

/** What identifies the item a draft names in one read: null when the read does not list it. */
function fingerprintIn(draft: SwitchDraft, data: CapabilitiesResponse): string | null {
  return draft.kind === 'tool' ? toolFingerprint(data.tools, draft.itemId) : switchFingerprint(switchRowIn(draft, data));
}

function nowIn(draft: SwitchDraft, data: CapabilitiesResponse): string {
  if (draft.kind === 'tool') return toolNowText(data.tools, draft.itemId);
  const row = switchRowIn(draft, data);
  if (row === undefined) return GONE_TEXT;
  return draft.kind === 'skill' ? skillNowText(row) : meshNowText(row);
}

function confirmIn(draft: SwitchDraft, before: CapabilitiesResponse, after: CapabilitiesResponse): Confirmation {
  return draft.kind === 'tool'
    ? confirmTool(before.tools, after.tools, draft.itemId, draft.enabled)
    : confirmSwitch(draft.kind, switchRowIn(draft, after), draft.enabled);
}

// AD-1312 S1a, S4: the ready read of one crew member's capabilities; the editor and the inspect view build it here.
function readyRead(identity: string, data: CapabilitiesResponse): ResourceState<CapabilitiesResponse> {
  return { ...idleResource<CapabilitiesResponse>(identity), status: 'ready', data, observedAt: Date.now(), lastSuccess: 'ready' };
}

const NO_CAPABILITIES: CapabilitiesResponse = { tools: [], skills: [], mesh_intents: [] };

const ROW_STYLE: React.CSSProperties = { display: 'flex', alignItems: 'center', gap: 10, padding: '3px 0', fontSize: 11 };
const MESH_ROW_STYLE: React.CSSProperties = { display: 'flex', alignItems: 'center', gap: 8, padding: '2px 0', fontSize: 11 };
const OPENER_STYLE: React.CSSProperties = {
  border: '1px solid rgba(255,255,255,0.15)', borderRadius: 4, padding: '1px 8px', cursor: 'pointer', flexShrink: 0,
  color: '#c8c8d4', fontSize: 10,
};
const stateStyle = (on: boolean): React.CSSProperties => ({
  background: on ? 'rgba(240,176,96,0.15)' : 'rgba(255,255,255,0.05)',
  border: `1px solid ${on ? 'rgba(240,176,96,0.5)' : 'rgba(255,255,255,0.15)'}`,
  borderRadius: 4, padding: '1px 8px', flexShrink: 0, color: on ? _AMBER : _DIM, fontSize: 10, minWidth: 52, textAlign: 'center',
});

interface CapabilityPanelProps {
  agentId: string;
  /** AD-1312 S4: how a draft names the crew member. Defaults to the id. */
  callsign?: string;
  /** AD-1312 S4: false (Personnel closed) ends an open draft, as a change of crew member does. Default true. */
  active?: boolean;
  /** Optional injected fetchers (tests). Default to the real API. */
  deps?: {
    fetchCapabilities?: (agentId: string) => Promise<CapabilitiesResponse>;
    setCapability?: (
      agentId: string, kind: 'tool' | 'skill' | 'capability', id: string, enabled: boolean,
    ) => Promise<WriteAnswer>;
  };
  /** AD-1312 S1a: 'inspect' shows what the ship reports and writes nothing; any other value is the editor. */
  mode?: 'edit' | 'inspect';
}

/** AD-983c: the per-agent capability enablement editor (Personnel's Service Record). AD-1312 S4: a press opens a
 *  one-change draft under its row; nothing is sent, and no row changes, until Apply has read the item again, written
 *  once and read the list again. */
function CapabilityEditor({ agentId, callsign = agentId, active = true, deps }: CapabilityPanelProps) {
  const _fetch = deps?.fetchCapabilities ?? readCapabilities;
  const _set = deps?.setCapability ?? setCapability;
  const host = useAccessDraft(agentId, active);
  const [read, setRead] = useState<ResourceState<CapabilitiesResponse>>(
    () => loadingResource(idleResource<CapabilitiesResponse>(agentId), agentId),
  );
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let alive = true;
    setRead((previous) => loadingResource(previous, agentId));
    _fetch(agentId)
      .then((data) => { if (alive) setRead(readyRead(agentId, data)); })
      .catch((error: unknown) => {
        if (alive) setRead(failedResource(idleResource<CapabilitiesResponse>(agentId), readErrorStatus(error)));
      });
    return () => { alive = false; };
  }, [agentId, _fetch, attempt]);

  // Rows are written through the identity they were read for, so a late read for another crew member lands nowhere.
  const showRows = (identity: string, data: CapabilitiesResponse): void => setRead(previous => (previous.identity === identity ? readyRead(identity, data) : previous));

  const apply = async (draft: SwitchDraft): Promise<void> => {
    if (!host.begin(draft)) return;
    let before: CapabilitiesResponse;
    try {
      before = await _fetch(draft.agentId);
    } catch {
      host.settle(draft, PRE_READ_FAILED);
      return;
    }
    showRows(draft.agentId, before);
    if (!host.isCurrent(draft)) return;
    if (fingerprintIn(draft, before) !== draft.from) {
      host.settle(draft, null);
      host.discardRef.current?.focus();
      return;
    }
    let answer: WriteAnswer | null = null;
    try {
      answer = await _set(draft.agentId, routeKind(draft), draft.itemId, draft.enabled);
    } catch {
      answer = null;
    }
    const refusal = answer === null ? null : refusalMessage(answer);
    if (refusal !== null) {
      host.settle(draft, refusal);
      return;
    }
    const via: Via = answer === null ? 'network' : isSuccess(answer) ? 'answer' : answer.status;
    let after: CapabilitiesResponse;
    try {
      after = await _fetch(draft.agentId);
    } catch {
      host.finish(draft, REREAD_FAILED, 'cap-draft', !openerKeys(before).has(draft.rowKey));
      return;
    }
    showRows(draft.agentId, after);
    const text = outcomeText(draft, confirmIn(draft, before, after), via, nowIn(draft, after));
    if (via !== 'answer' && confirmIn(draft, before, after) !== 'applied') host.settle(draft, text);
    else host.finish(draft, text, 'cap-draft', !openerKeys(after).has(draft.rowKey));
  };

  // A result for another crew member is never shown under this one while its own read is pending.
  const current = read.identity === agentId
    ? read
    : loadingResource(idleResource<CapabilitiesResponse>(agentId), agentId);
  const data = current.status === 'ready' ? current.data : null;
  const { tools, skills, mesh_intents: meshIntents } = data ?? NO_CAPABILITIES;
  const toolIds = rowIdentities(tools);
  const skillIds = rowIdentities(skills);
  const draft = host.access !== null && isSwitchDraft(host.access.draft) ? host.access.draft : null;
  const status = draft === null || data === null ? 'open' : draftStatus(draft, agentId, fingerprintIn(draft, data));
  const isOpen = (rowKey: string): boolean => host.access?.draft.rowKey === rowKey;

  const openSwitch = (kind: RouteKind, row: AgentCapability | MeshIntent, rowKey: string): void => {
    const base = { agentId, callsign, itemId: row.id, itemName: row.name, rowKey, enabled: !(row.granted ?? true) };
    // A listed row always has a fingerprint; '' only satisfies the type.
    if (kind === 'tool') {
      host.toggle({ ...base, kind, from: toolFingerprint(tools, row.id) ?? '', fromText: toolNowText(tools, row.id), sourceText: EXPLICIT_ONLY });
    } else if (kind === 'skill') {
      host.toggle({ ...base, kind, from: switchFingerprint(row) ?? '', fromText: skillNowText(row), sourceText: provenanceWord(row.source, 'skill') });
    } else {
      host.toggle({ ...base, kind, from: switchFingerprint(row) ?? '', fromText: meshNowText(row), sourceText: meshNowText(row) });
    }
  };

  const strip = (relocated: boolean): React.JSX.Element | null => (
    host.access === null || draft === null ? null : (
      <AccessDraftStrip
        host={host}
        access={host.access}
        testId="cap-draft"
        status={status}
        nowText={data === null ? '' : nowIn(draft, data)}
        onApply={() => { void apply(draft); }}
        relocated={relocated}
      />
    )
  );

  // The one opener of every row. While a draft is open, the other rows' openers are aria-disabled and do nothing; the open one discards.
  const opener = (testId: string, rowKey: string, verb: string, name: string, onToggle: () => void): React.JSX.Element => {
    const expanded = isOpen(rowKey);
    const blocked = host.access !== null && !expanded;
    return (
      <Disclosure
        data-testid={testId}
        data-access-opener={rowKey}
        expanded={expanded}
        controls={host.stripId}
        aria-label={`${verb} ${name}`}
        aria-disabled={blocked ? true : undefined}
        title={blocked ? FINISH_FIRST : undefined}
        onToggle={onToggle}
        style={OPENER_STYLE}
      >
        {verb}
      </Disclosure>
    );
  };

  // One row per grant record: two records of one tool are two rows, told apart by their occurrence.
  const capabilityRow = (kind: 'tool' | 'skill', c: AgentCapability, identity: RowIdentity): React.JSX.Element => {
    const rowKey = rowKeyOf(kind, identity);
    return (
      <>
        <div data-testid={`cap-row-${kind}-${c.id}`} style={ROW_STYLE}>
          <span data-testid={toggleTestId(`cap-state-${kind}`, c.id, identity.occurrence)} style={stateStyle(c.granted)}>
            {c.granted ? 'On' : 'Off'}
          </span>
          {opener(
            toggleTestId(`cap-toggle-${kind}`, c.id, identity.occurrence),
            rowKey,
            c.granted ? 'Restrict…' : 'Grant…',
            c.name,
            () => openSwitch(kind, c, rowKey),
          )}
          <span style={{ color: '#c8c8d4' }}>{c.name}</span>
          {originLabel(c.origin) && (
            <span
              data-testid={`cap-origin-${kind}-${c.id}`}
              style={{ color: '#7a8aa0', fontSize: 9, letterSpacing: 0.5 }}
            >
              {originLabel(c.origin)}
            </span>
          )}
          <span data-testid={toggleTestId(`cap-source-${kind}`, c.id, identity.occurrence)} style={{ color: _DIM, fontSize: 9, letterSpacing: 0.5 }}>
            {kind === 'tool' ? toolProvenance(c) : provenanceWord(c.source, 'skill')}
          </span>
        </div>
        {isOpen(rowKey) && strip(false)}
      </>
    );
  };
  const toolRow = (c: AgentCapability, identity: RowIdentity): React.JSX.Element => capabilityRow('tool', c, identity);
  const skillRow = (c: AgentCapability, identity: RowIdentity): React.JSX.Element => capabilityRow('skill', c, identity);

  /** AD-1000a: a row for a mesh-intent capability. AD-1008: a CAN-REQUEST row carries an opener whose draft enables or
   *  disables the capability for this agent (an explicit disable blocks origination: agent-precedence over the
   *  role/ship default). SERVES rows have none (their enablement is defined by the agent's role). A consensus badge
   *  flags write intents. */
  const meshRow = (mi: MeshIntent, canToggle: boolean): React.JSX.Element => {
    const granted = mi.granted ?? true;
    const rowKey = meshKeyOf(mi);
    return (
      <>
        <div data-testid={`mesh-row-${mi.id}`} title={mi.description || mi.name} style={MESH_ROW_STYLE}>
          {canToggle && (
            <>
              <span data-testid={`mesh-state-${mi.id}`} style={stateStyle(granted)}>{granted ? 'Enabled' : 'Disabled'}</span>
              {opener(`mesh-toggle-${mi.id}`, rowKey, granted ? 'Disable…' : 'Enable…', mi.name, () => openSwitch('capability', mi, rowKey))}
            </>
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
        {canToggle && isOpen(rowKey) && strip(false)}
      </>
    );
  };

  // AD-1006: partition the mesh capabilities into what THIS agent SERVES (its
  // own specialty intents) vs the ship-wide surface it CAN REQUEST (identical
  // for every agent). A backend without the ``served`` flag leaves every intent
  // in "can request" — byte-identical to the pre-AD-1006 single section.
  const servedIntents = meshIntents.filter((mi) => mi.served);
  const reachableIntents = meshIntents.filter((mi) => !mi.served);
  // A draft whose row no list shows any more renders once after the lists, so its Discard stays in reach.
  const rowKeys = openerKeys(data ?? NO_CAPABILITIES);
  const relocated = host.access !== null && !rowKeys.has(host.access.draft.rowKey);

  const panel = data === null ? null : (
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
        tools.map((c, index) => <Fragment key={toolIds[index].key}>{toolRow(c, toolIds[index])}</Fragment>)
      )}
      <div style={{ fontSize: 10, color: _DIM, letterSpacing: 1, margin: '10px 0 4px' }}>
        SKILLS ({skills.length})
      </div>
      {skills.length === 0 ? (
        <div style={{ fontSize: 11, color: '#555568', padding: '2px 0' }}>No skills.</div>
      ) : (
        skills.map((c, index) => <Fragment key={skillIds[index].key}>{skillRow(c, skillIds[index])}</Fragment>)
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
        servedIntents.map((mi) => <Fragment key={mi.id}>{meshRow(mi, false)}</Fragment>)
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
        reachableIntents.map((mi) => <Fragment key={mi.id}>{meshRow(mi, true)}</Fragment>)
      )}
      {relocated && strip(true)}
    </div>
  );

  return (
    <section ref={host.regionRef} tabIndex={-1} data-hxi-focus="" aria-label="Capabilities editor">
      <ResourceStatus
        label="Capabilities"
        state={current}
        onRetry={() => { host.regionRef.current?.focus(); setAttempt(n => n + 1); }}
      />
      {panel}
      {host.outcome !== null && <div role="status" data-testid="cap-draft-outcome">{host.outcome}</div>}
    </section>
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
      .then((data) => { if (alive) setState(readyRead(agentId, data)); })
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
  const inspectToolIds = rowIdentities(tools);
  const inspectSkillIds = rowIdentities(skills);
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
        tools.map((c, index) => <CapabilityInspectRow key={inspectToolIds[index].key} cap={c} kind="tool" />)
      )}
      <div style={{ fontSize: 10, color: _DIM, letterSpacing: 1, margin: '10px 0 4px' }}>
        SKILLS ({skills.length})
      </div>
      {skills.length === 0 ? (
        <div style={{ fontSize: 11, color: '#555568', padding: '2px 0' }}>No skills returned.</div>
      ) : (
        skills.map((c, index) => <CapabilityInspectRow key={inspectSkillIds[index].key} cap={c} kind="skill" />)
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
export function CapabilityPanel({ agentId, callsign, active, deps, mode }: CapabilityPanelProps): React.JSX.Element {
  return mode === 'inspect'
    ? <CapabilityInspect agentId={agentId} deps={deps} />
    : <CapabilityEditor agentId={agentId} callsign={callsign} active={active} deps={deps} />;
}

export { setCapability, readCapabilities };
