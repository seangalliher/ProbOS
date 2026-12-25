/**
 * AD-897: Service Record detail view — the Workday-style ESR.
 *
 * The per-agent personnel profile rendered inside the Crew Personnel Console
 * (AD-896), filling the detail pane the shell left as a placeholder. Read-only:
 * the grant/revoke and skill-edit actions live in AD-898/899.
 *
 * Bound to three backend reads, fetched in parallel keyed on the selected
 * agent_id:
 *   - `GET /api/crew/{id}/record`          — ACM consolidated profile + billet
 *                                            + active_assignments
 *   - `GET /api/crew/{id}/standing-orders` — the four standing-order tiers
 *   - `GET /api/crew/{id}/tools`           — certified tool grants
 *
 * Sectioned for progressive disclosure: Identity & Role, Skills & Proficiency,
 * Qualifications (tool certs + billet qualification standing — both homes),
 * Duties & Active Assignments, Standing Orders, Experience.
 *
 * AD-1312 S1b: the record and certification reads go through the resource
 * model. The record, certifications and standing-orders reads each own an AbortController made in their own effect,
 * aborted when the crew member changes or the pane closes (requestResource makes its own as well). A record the ship cannot read
 * shows one status with Retry in place of every record-derived row; on a
 * successful read a field the ship did not send says "Not reported" and never
 * reads as zero or none.
 *
 * AD-1312 S4: the ambient-vision grant is a one-change draft (Apply reads the record again, writes once and reads again, so
 * the row shows only what the ship reports), the crew member's pending capability requests appear through the shared
 * decision card, and trust is a captioned reported number.
 *
 * HXI compliance: stroke-only chrome, amber accents, no emoji.
 */

import { useState, useEffect, useRef } from 'react';
import StandingOrders from './StandingOrders';
import SkillManagement from './SkillManagement';
import { CapabilityPanel } from '../profile/CapabilityPanel';
import { CapabilityRequestCard } from '../capability/CapabilityRequestCard';
import { AccessDraftStrip, useAccessDraft } from '../crew/AccessDraftStrip';
import {
  draftStatus, isSuccess, outcomeText, PRE_READ_FAILED, readAnswer, refusalMessage, REREAD_FAILED, SOURCE_NOT_REPORTED, visionNowText,
  type AccessDraft, type Confirmation, type Via, type WriteAnswer,
} from '../crew/accessDraft';
import { ToolAccessList } from '../crew/ToolAccessList';
import { NOT_REPORTED, reportedNumber, toolAccessFromRecord } from '../crew/crewTruth';
import { TRUST_CAPTION, trustText } from '../crew/TrustReading';
import { Disclosure } from '../ui/Disclosure';
import { ResourceStatus } from '../ui/ResourceStatus';
import { isCapabilityRequestView, useStore } from '../../store/useStore';
import { crewScopeFetch } from '../../utils/crewScopeFetch';
import { idleResource, loadingResource, readResource, requestResource, resourceMessage } from '../../utils/resourceState';
import type { ResourceState } from '../../utils/resourceState';

interface Personality {
  openness?: number;
  conscientiousness?: number;
  extraversion?: number;
  agreeableness?: number;
  neuroticism?: number;
}

interface Duty {
  duty_id: string;
  description: string;
  cron?: string | null;
  interval_seconds?: number | null;
  priority?: number;
}

interface Assignment {
  id: string;
  title: string;
  work_type?: string;
  status?: string | null;
  priority?: number;
}

interface Billet {
  billet_id?: string;
  title?: string | null;
  department?: string | null;
  qualified?: boolean;
  missing_qualifications?: string[];
}

interface CognitiveSkill {
  name: string;
  description: string;
  skill_id: string;
}

interface CrewRecord {
  agent_id: string;
  callsign?: string | null;
  display_name?: string | null;
  department?: string | null;
  rank?: string | null;
  lifecycle_state?: string | null;
  personality?: Personality;
  // The ACM sends a number (acm.py: format_trust); the string the page was first written against is still accepted.
  trust?: string | number | null;
  agency_level?: string | null;
  skill_count?: number;
  avg_proficiency?: number;
  episode_count?: number;
  cognitive_skills?: CognitiveSkill[];
  cognitive_skill_count?: number;
  tools?: string[];
  tool_count?: number;
  duties?: Duty[];
  duty_count?: number;
  active_assignments?: Assignment[];
  billet?: Billet;
  vision_capable?: boolean;  // AD-982a: ambient perception access gate
}

interface OrderTier {
  tier: string;
  source_file?: string | null;
  present: boolean;
  text: string;
}

interface OrdersPayload {
  tiers: OrderTier[];
}

interface ToolCert {
  grant_id: string;
  tool_id: string;
  permission: string;
  is_restriction: boolean;
  reason?: string | null;
  issued_by?: string | null;
  issued_at?: string | null;
  tool?: { tool_id?: string; description?: string } | null;
}

interface CertificationsPayload {
  certifications: ToolCert[];
}

interface RosterSummary {
  agent_id: string;
  agent_type: string;
  callsign?: string;
  post?: string | null;
  department?: string | null;
  rank?: string | null;
  vision_capable?: boolean;  // AD-982a
}

interface Props {
  agentId: string;
  summary?: RosterSummary | null;
  /** AD-1312 S4: false (Personnel closed) ends an open draft, as a change of crew member does. Default true. */
  active?: boolean;
}

// AD-1312 S4 (S4-D6): the wording of the pending-requests section.
export const NO_PENDING_REQUESTS = 'No pending capability requests for this crew member.';
export const REQUESTS_STALE = ' Showing last-known requests; current count unknown.';
export const REQUESTS_NOTE = 'Requests filed by the system or under another name are not listed here.';
export const REQUESTS_HEADER = 'Pending Capability Requests';

type VisionDraft = Extract<AccessDraft, { enabled: boolean }> & { readonly kind: 'vision' };

const isVisionDraft = (draft: AccessDraft): draft is VisionDraft => draft.kind === 'vision';

// AD-1312 S1b (S1b-D10): a body is accepted only when every member the page reads has the shape the page reads, so a
// malformed member fails the read instead of throwing while the page renders.
function isObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function isString(value: unknown): value is string {
  return typeof value === 'string';
}

function isOptionalText(value: unknown): boolean {
  return value === undefined || value === null || typeof value === 'string';
}

function isOptionalNumber(value: unknown): boolean {
  return value === undefined || (typeof value === 'number' && Number.isFinite(value));
}

function isOptionalListOf(value: unknown, isMember: (member: unknown) => boolean): boolean {
  return value === undefined || (Array.isArray(value) && value.every(isMember));
}

function isCognitiveSkill(member: unknown): boolean {
  return isObject(member) && isString(member.name) && isString(member.description) && isString(member.skill_id);
}

function isDuty(member: unknown): boolean {
  return isObject(member) && isString(member.duty_id) && isString(member.description) && isOptionalText(member.cron);
}

function isAssignment(member: unknown): boolean {
  return isObject(member) && isString(member.id) && isString(member.title) && isOptionalText(member.status);
}

function isBillet(value: unknown): boolean {
  return value === undefined || (isObject(value)
    && (value.billet_id === undefined || isString(value.billet_id))
    && isOptionalText(value.title)
    && (value.qualified === undefined || typeof value.qualified === 'boolean')
    && isOptionalListOf(value.missing_qualifications, isString));
}

export function isCrewRecord(payload: unknown): payload is CrewRecord {
  return isObject(payload)
    && isString(payload.agent_id)
    && [payload.callsign, payload.display_name, payload.department, payload.rank, payload.lifecycle_state,
      payload.agency_level].every(isOptionalText)
    && (isOptionalText(payload.trust) || isOptionalNumber(payload.trust))
    && [payload.skill_count, payload.avg_proficiency, payload.episode_count, payload.cognitive_skill_count,
      payload.tool_count, payload.duty_count].every(isOptionalNumber)
    && (payload.personality === undefined || isObject(payload.personality))
    && isOptionalListOf(payload.cognitive_skills, isCognitiveSkill)
    && isOptionalListOf(payload.tools, isString)
    && isOptionalListOf(payload.duties, isDuty)
    && isOptionalListOf(payload.active_assignments, isAssignment)
    && isBillet(payload.billet)
    && (payload.vision_capable === undefined || typeof payload.vision_capable === 'boolean');
}

export function isCertificationsPayload(payload: unknown): payload is CertificationsPayload {
  return isObject(payload) && Array.isArray(payload.certifications) && payload.certifications.every(
    (cert) => isObject(cert) && isString(cert.grant_id) && isString(cert.tool_id)
      && isString(cert.permission) && typeof cert.is_restriction === 'boolean',
  );
}

function isOrderTier(member: unknown): boolean {
  return isObject(member) && isString(member.tier) && typeof member.present === 'boolean' && isString(member.text);
}

function isOrdersPayload(payload: unknown): payload is OrdersPayload {
  return isObject(payload) && Array.isArray(payload.tiers) && payload.tiers.every(isOrderTier);
}

// A count the ship did not send is not 0.
function reportedCount(value: unknown): string {
  const count = reportedNumber(value);
  return count === null ? NOT_REPORTED : String(count);
}

const BIG_FIVE: Array<[keyof Personality, string]> = [
  ['openness', 'Openness'],
  ['conscientiousness', 'Conscientiousness'],
  ['extraversion', 'Extraversion'],
  ['agreeableness', 'Agreeableness'],
  ['neuroticism', 'Neuroticism'],
];

function sectionHeader(label: string): React.CSSProperties {
  return {
    fontSize: 10,
    letterSpacing: 1.5,
    fontWeight: 700,
    color: '#f0b060',
    textTransform: 'uppercase',
    margin: '20px 0 8px',
    paddingBottom: 4,
    borderBottom: '1px solid rgba(240, 176, 96, 0.15)',
  };
}

function Bar({ value }: { value: number }) {
  const pct = Math.max(0, Math.min(1, value)) * 100;
  return (
    <div style={{ flex: 1, height: 4, background: 'rgba(255,255,255,0.08)', borderRadius: 2 }}>
      <div style={{ width: `${pct}%`, height: '100%', background: '#50b0a0', borderRadius: 2 }} />
    </div>
  );
}

/* AD-1312 S4 (S4-D6, P-D8): this crew member's pending capability requests, through the shared decision card. A request
 * filed by the system or under another name is not listed (R3); a decision the card has retired moves focus to the region. */
function PendingCapabilityRequests({ agentId }: { agentId: string }): React.JSX.Element {
  const resource = useStore(state => state.approvalResources.capability);
  const feedback = useStore(state => state.capabilityDecisionFeedback);
  const regionRef = useRef<HTMLElement>(null);
  const rows = (resource.data?.requests.filter(isCapabilityRequestView) ?? []).filter(row => row.agent_id === agentId);
  const byId = new Map(rows.map(row => [row.id, row]));
  const ids = [...byId.keys(), ...[...feedback.entries()].filter(([id, entry]) => !byId.has(id) && entry.outcome.request.agent_id === agentId).map(([id]) => id)];
  const known = resource.status === 'ready' || resource.status === 'empty';
  return (
    <section ref={regionRef} tabIndex={-1} data-hxi-focus="" aria-label="Pending capability requests" data-testid="sr-section-requests">
      <div style={sectionHeader(REQUESTS_HEADER)}>{REQUESTS_HEADER}</div>
      <div role="status" aria-label="Pending capability requests status" style={{ fontSize: 11, color: '#666680', marginBottom: 6 }}>
        {known ? (ids.length === 0 ? NO_PENDING_REQUESTS : null) : resourceMessage(resource.status)}
        {(resource.stale || resource.refreshing) && REQUESTS_STALE}
      </div>
      <div data-testid="sr-requests-note" style={{ fontSize: 10, color: '#666680', marginBottom: 6 }}>{REQUESTS_NOTE}</div>
      {ids.map(id => <CapabilityRequestCard key={id} requestId={id} request={byId.get(id)} onRetired={() => regionRef.current?.focus()} />)}
    </section>
  );
}

export default function ServiceRecord({ agentId, summary, active = true }: Props) {
  const [recordState, setRecordState] = useState<ResourceState<CrewRecord>>(
    () => loadingResource(idleResource<CrewRecord>(agentId), agentId),
  );
  const [certState, setCertState] = useState<ResourceState<CertificationsPayload>>(
    () => loadingResource(idleResource<CertificationsPayload>(agentId), agentId),
  );
  const [recordAttempt, setRecordAttempt] = useState(0);
  const [certAttempt, setCertAttempt] = useState(0);
  const recordStatusRef = useRef<HTMLDivElement>(null);
  const qualificationsRef = useRef<HTMLDivElement>(null);
  const [ordersState, setOrdersState] = useState<ResourceState<OrdersPayload>>(
    () => loadingResource(idleResource<OrdersPayload>(agentId), agentId),
  );
  const [ordersAttempt, setOrdersAttempt] = useState(0);
  const ordersRef = useRef<HTMLDivElement>(null);
  // AD-982a: local vision-capability state. The seed is written only when this
  // crew member's record read settles (an aborted read never writes) and every settle overwrites it: from the
  // record, else the roster summary, else null. Invariant: the vision row renders only when the identity-checked record
  // has settled and the seed belongs to this crew member, so a seed from an earlier read is never shown while a
  // new read (another member's, a return to this one, or a Retry) is pending. null = unknown. AD-1312 S4: a grant or
  // revoke writes this state only from a fresh read of the record (never optimistically), through the identity-checked setter below.
  const [vision, setVision] = useState<{ agentId: string; value: boolean } | null>(null);
  const visionHost = useAccessDraft(agentId, active);

  useEffect(() => {
    if (!agentId) return;
    const controller = new AbortController();
    setRecordState(loadingResource(idleResource<CrewRecord>(agentId), agentId));
    void requestResource(
      `/api/crew/${encodeURIComponent(agentId)}/record`, idleResource<CrewRecord>(agentId), isCrewRecord,
      () => false, controller.signal,
    ).then((next) => {
      // null: aborted, because the crew member changed or the pane closed.
      if (next === null || controller.signal.aborted) return;
      setRecordState(next);
      // AD-982a: seed the vision toggle from the record (authoritative) or the roster summary fallback.
      const answered = next.status === 'ready' ? next.data : null;
      const seeded = answered !== null && 'vision_capable' in answered
        ? Boolean(answered.vision_capable)
        : (typeof summary?.vision_capable === 'boolean' ? summary.vision_capable : null);
      setVision(seeded === null ? null : { agentId, value: seeded });
    });
    return () => controller.abort();
  }, [agentId, recordAttempt]);

  useEffect(() => {
    if (!agentId) return;
    const controller = new AbortController();
    setCertState(loadingResource(idleResource<CertificationsPayload>(agentId), agentId));
    void requestResource(
      `/api/crew/${encodeURIComponent(agentId)}/tools`, idleResource<CertificationsPayload>(agentId),
      isCertificationsPayload, (payload) => payload.certifications.length === 0, controller.signal,
    ).then((next) => {
      if (next === null || controller.signal.aborted) return;
      setCertState(next);
    });
    return () => controller.abort();
  }, [agentId, certAttempt]);

  // BF-1128 (#2034 F171): a failed standing-orders read shows its status, never "No standing orders.". An empty list is ready:
  // StandingOrders has the words for it.
  useEffect(() => {
    if (!agentId) return;
    const controller = new AbortController();
    setOrdersState(loadingResource(idleResource<OrdersPayload>(agentId), agentId));
    void requestResource(
      `/api/crew/${agentId}/standing-orders`, idleResource<OrdersPayload>(agentId),
      isOrdersPayload, () => false, controller.signal,
    ).then((next) => {
      if (next === null || controller.signal.aborted) return;
      setOrdersState(next);
    });
    return () => controller.abort();
  }, [agentId, ordersAttempt]);

  // A state for another crew member is never shown under this one while its own read is pending.
  const record = recordState.identity === agentId
    ? recordState
    : loadingResource(idleResource<CrewRecord>(agentId), agentId);
  const certs = certState.identity === agentId
    ? certState
    : loadingResource(idleResource<CertificationsPayload>(agentId), agentId);
  const orders = ordersState.identity === agentId
    ? ordersState
    : loadingResource(idleResource<OrdersPayload>(agentId), agentId);
  const recordSettled = record.status !== 'idle' && record.status !== 'loading';
  const visionCapable = recordSettled && vision !== null && vision.agentId === agentId ? vision.value : null;
  const read = record.status === 'ready' ? record.data : null;
  const recordReady = read !== null;
  const rec: Partial<CrewRecord> = read ?? {};
  const callsign = rec.callsign || summary?.callsign || summary?.agent_type || agentId;
  const department = rec.department || summary?.department || null;
  const rank = rec.rank || summary?.rank || null;
  const post = rec.billet?.title || summary?.post || null;
  const personality = rec.personality || {};
  const duties = rec.duties;
  const assignments = rec.active_assignments || [];
  const cognitiveSkills = rec.cognitive_skills;
  // BF-1068 (#2159): the heading claims only what the record reports (acm.py block 7), true whichever standing the record filters by.
  const cognitiveHeading = 'COGNITIVE SKILLS ON RECORD FOR THIS CREW MEMBER'
    + (cognitiveSkills === undefined ? '' : ` (${rec.cognitive_skill_count ?? cognitiveSkills.length})`);
  const billet = rec.billet;

  // The seed is written through the identity it was read for, so a result for another crew member lands nowhere.
  const showVision = (identity: string, value: boolean): void => setVision((current) => (
    current !== null && current.agentId === identity ? { agentId: identity, value } : current
  ));
  // null: the read failed, or the record does not say (the draft cannot be checked against what the ship reports).
  const readVision = async (identity: string): Promise<boolean | null> => {
    try {
      const fresh = await readResource(`/api/crew/${encodeURIComponent(identity)}/record`, isCrewRecord);
      return typeof fresh.vision_capable === 'boolean' ? fresh.vision_capable : null;
    } catch {
      return null;
    }
  };
  const openVision = (current: boolean): void => visionHost.toggle({
    agentId, callsign, kind: 'vision', itemId: 'vision', itemName: 'Ambient vision', rowKey: 'vision', enabled: !current,
    agentType: summary?.agent_type ?? '', from: String(current), fromText: visionNowText(current), sourceText: SOURCE_NOT_REPORTED,
  });
  const applyVision = async (draft: VisionDraft): Promise<void> => {
    if (!visionHost.begin(draft)) return;
    const before = await readVision(draft.agentId);
    if (before === null) {
      visionHost.settle(draft, PRE_READ_FAILED);
      return;
    }
    showVision(draft.agentId, before);
    if (!visionHost.isCurrent(draft)) return;
    if (String(before) !== draft.from) {
      visionHost.settle(draft, null);
      visionHost.discardRef.current?.focus();
      return;
    }
    const next = draft.enabled;
    let answer: WriteAnswer | null = null;
    try {
      const resp = await crewScopeFetch(`/api/agent/${agentId}/vision-capability/set`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          enabled: next,
          reason: next ? 'Captain granted ambient vision' : 'Captain revoked ambient vision',
        }),
      });
      answer = await readAnswer(resp);
    } catch {
      answer = null;
    }
    const refusal = answer === null ? null : refusalMessage(answer);
    if (refusal !== null) {
      visionHost.settle(draft, refusal);
      return;
    }
    const via: Via = answer === null ? 'network' : isSuccess(answer) ? 'answer' : answer.status;
    const after = await readVision(draft.agentId);
    if (after === null) {
      visionHost.finish(draft, REREAD_FAILED, 'sr-vision-draft');
      return;
    }
    showVision(draft.agentId, after);
    const confirmValue: Confirmation = after === draft.enabled ? 'applied' : 'unchanged';
    const text = outcomeText(draft, confirmValue, via, visionNowText(after));
    if (via !== 'answer' && confirmValue !== 'applied') visionHost.settle(draft, text);
    else visionHost.finish(draft, text, 'sr-vision-draft');
  };
  const visionDraft = visionHost.access !== null && isVisionDraft(visionHost.access.draft) ? visionHost.access.draft : null;
  const verb = visionCapable ? 'Revoke…' : 'Grant…';

  const labelRow = (label: string, value: React.ReactNode) => (
    <div style={{ display: 'flex', gap: 12, fontSize: 11, padding: '2px 0' }}>
      <span style={{ width: 130, flexShrink: 0, color: '#8888a0' }}>{label}</span>
      <span style={{ color: '#c8c8d4' }}>{value}</span>
    </div>
  );

  return (
    <div data-testid="service-record">
      {/* Identity & Role */}
      <div data-testid="sr-section-identity">
        <div style={{ fontSize: 16, fontWeight: 700, color: '#f0b060', letterSpacing: 0.5 }}>
          {callsign}
        </div>
        <div style={{ fontSize: 11, color: '#8888a0', marginTop: 2 }}>
          {post || 'Unbilleted'}{department ? ` \u00b7 ${department}` : ''}
        </div>
        <div style={{ marginTop: 12 }}>
          {labelRow('Rank', rank || '\u2014')}
          {labelRow('Department', department || '\u2014')}
          {labelRow('Post / Billet', post || 'Unbilleted')}
          {rec.lifecycle_state && labelRow('Lifecycle', rec.lifecycle_state)}
          {/* AD-982a: ambient vision-capability grant/revoke. Permanent (persists across restart). AD-1312 S4: the row's
              opener drafts one change; the state and the opener render only once the state is known. */}
          <section ref={visionHost.regionRef} tabIndex={-1} aria-label="Ambient vision">
            {visionCapable !== null && (
              <div style={{ display: 'flex', gap: 12, fontSize: 11, padding: '6px 0', alignItems: 'center' }}>
                <span style={{ width: 130, flexShrink: 0, color: '#8888a0' }}>Ambient vision</span>
                <span
                  data-testid="sr-vision-state"
                  style={{
                    background: visionCapable ? 'rgba(240,176,96,0.15)' : 'rgba(255,255,255,0.05)',
                    border: `1px solid ${visionCapable ? 'rgba(240,176,96,0.5)' : 'rgba(255,255,255,0.15)'}`,
                    borderRadius: 4, padding: '2px 10px',
                    color: visionCapable ? '#f0b060' : '#8888a0', fontSize: 11,
                  }}
                >{visionCapable ? 'Granted' : 'Off'}</span>
                <Disclosure
                  data-testid="sr-vision-toggle"
                  data-access-opener="vision"
                  expanded={visionDraft !== null}
                  controls={visionHost.stripId}
                  aria-label={`${verb} ambient vision`}
                  onToggle={() => openVision(visionCapable)}
                  style={{
                    border: '1px solid rgba(255,255,255,0.15)', borderRadius: 4, padding: '2px 10px', cursor: 'pointer',
                    color: '#c8c8d4', fontSize: 11,
                  }}
                >
                  {verb}
                </Disclosure>
              </div>
            )}
            {visionHost.access !== null && visionDraft !== null && (
              <AccessDraftStrip
                host={visionHost}
                access={visionHost.access}
                testId="sr-vision-draft"
                status={draftStatus(visionDraft, agentId, visionCapable === null ? null : String(visionCapable))}
                nowText={visionCapable === null ? '' : visionNowText(visionCapable)}
                onApply={() => { void applyVision(visionDraft); }}
              />
            )}
            {visionHost.outcome !== null && <div role="status" data-testid="sr-vision-draft-outcome">{visionHost.outcome}</div>}
          </section>
        </div>
        {Object.keys(personality).length > 0 && (
          <div style={{ marginTop: 12 }} data-testid="sr-personality">
            {BIG_FIVE.map(([key, label]) => {
              const v = personality[key];
              if (typeof v !== 'number') return null;
              return (
                <div key={key} style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '2px 0' }}>
                  <span style={{ width: 130, flexShrink: 0, fontSize: 10, color: '#8888a0' }}>{label}</span>
                  <Bar value={v} />
                </div>
              );
            })}
          </div>
        )}
      </div>

      <div ref={recordStatusRef} tabIndex={-1} data-hxi-focus="" data-testid="sr-record-status">
        <ResourceStatus
          label="Service record"
          state={record}
          onRetry={() => { recordStatusRef.current?.focus(); setRecordAttempt((n) => n + 1); }}
        />
      </div>

      {/* Skills & Proficiency */}
      <div data-testid="sr-section-skills">
        <div style={sectionHeader('Skills & Proficiency')}>Skills &amp; Proficiency</div>
        {recordReady && (
          <>
            {labelRow('Developmental skills', reportedCount(rec.skill_count))}
            {typeof rec.avg_proficiency === 'number' && (
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '4px 0' }}>
                <span style={{ width: 130, flexShrink: 0, fontSize: 11, color: '#8888a0' }}>Avg proficiency</span>
                <Bar value={rec.avg_proficiency} />
              </div>
            )}
            <div
              data-testid="sr-cognitive-skills-header"
              style={{ fontSize: 10, color: '#8888a0', letterSpacing: 1, margin: '10px 0 4px' }}
            >
              {cognitiveHeading}
            </div>
            {cognitiveSkills === undefined ? (
              <div style={{ fontSize: 11, color: '#666680', padding: '4px 0' }}>{NOT_REPORTED}.</div>
            ) : cognitiveSkills.length === 0 ? (
              <div style={{ fontSize: 11, color: '#666680', padding: '4px 0' }}>
                None on record for this crew member.
              </div>
            ) : (
              cognitiveSkills.map(s => (
                <div key={s.skill_id} style={{ fontSize: 11, padding: '3px 0' }}>
                  <span style={{ color: '#c8c8d4' }}>{s.name}</span>
                  <span style={{ color: '#666680' }}> — {s.description}</span>
                </div>
              ))
            )}
          </>
        )}
        <div style={{ marginTop: 12 }}>
          <SkillManagement agentId={agentId} />
        </div>
      </div>

      <PendingCapabilityRequests agentId={agentId} />

      {/* AD-983c: per-agent capability enablement — the Captain enables/disables
          tools + cognitive skills on this agent (bound to the AD-983b API). */}
      <div data-testid="sr-section-capabilities">
        <div style={sectionHeader('Capabilities')}>Capabilities</div>
        {recordReady && <ToolAccessList tools={toolAccessFromRecord(rec)} />}
        <div style={{ fontSize: 10, color: '#8888a0', lineHeight: 1.4, margin: '6px 0 4px' }}>
          SKILLS below lists the cognitive skills enabled for this crew member by department and rank defaults or
          explicit grants (On), and the skills explicitly restricted for this crew member (Off).
        </div>
        <CapabilityPanel agentId={agentId} callsign={callsign} active={active} />
      </div>

      {/* Qualifications — both homes: tool certs (AD-894) + billet quals (AD-595d) */}
      <div ref={qualificationsRef} tabIndex={-1} data-hxi-focus="" data-testid="sr-section-qualifications">
        <div style={sectionHeader('Qualifications')}>Qualifications</div>
        <div style={{ fontSize: 10, color: '#8888a0', letterSpacing: 1, margin: '4px 0' }}>
          CERTIFIED TOOLS
        </div>
        <ResourceStatus
          label="Tool certifications"
          state={certs}
          onRetry={() => { qualificationsRef.current?.focus(); setCertAttempt((n) => n + 1); }}
          emptyText="No tool certifications were returned."
        />
        {certs.status === 'ready' && certs.data !== null && certs.data.certifications.map(c => (
          <div
            key={c.grant_id}
            data-testid={`sr-tool-cert-${c.tool_id}`}
            style={{ fontSize: 11, padding: '2px 0', color: c.is_restriction ? '#d05050' : '#c8c8d4' }}
          >
            {c.tool_id} · {c.permission}{c.is_restriction ? ' (restricted)' : ''}
          </div>
        ))}
        {recordReady && (
          <>
            <div style={{ fontSize: 10, color: '#8888a0', letterSpacing: 1, margin: '10px 0 4px' }}>
              BILLET QUALIFICATION STANDING
            </div>
            {!billet ? (
              <div style={{ fontSize: 11, color: '#666680' }}>No billet reported.</div>
            ) : billet.qualified === true ? (
              <div data-testid="sr-billet-qualified">
                <div style={{ fontSize: 11, color: '#c8c8d4' }}>
                  No failed qualification on record for {billet.title || billet.billet_id}.
                </div>
                <div style={{ fontSize: 11, color: '#666680' }}>
                  Requirements never tested are not reported here.
                </div>
              </div>
            ) : billet.qualified === false ? (
              <div data-testid="sr-billet-missing">
                <div style={{ fontSize: 11, color: '#d0a030' }}>
                  Failed qualifications on record for {billet.title || billet.billet_id}:
                </div>
                {(billet.missing_qualifications || []).map(m => (
                  <div key={m} style={{ fontSize: 11, color: '#c8c8d4', paddingLeft: 8 }}>· {m}</div>
                ))}
              </div>
            ) : (
              <div style={{ fontSize: 11, color: '#666680' }}>Qualification standing not reported.</div>
            )}
          </>
        )}
      </div>

      {/* Duties & Active Assignments */}
      {recordReady && (
        <div data-testid="sr-section-duties">
          <div style={sectionHeader('Duties & Active Assignments')}>Duties &amp; Active Assignments</div>
          <div style={{ fontSize: 10, color: '#8888a0', letterSpacing: 1, margin: '4px 0' }}>
            STANDING DUTIES
          </div>
          {duties === undefined ? (
            <div style={{ fontSize: 11, color: '#666680' }}>Standing duties not reported.</div>
          ) : duties.length === 0 ? (
            <div style={{ fontSize: 11, color: '#666680' }}>No standing duties.</div>
          ) : (
            duties.map(d => (
              <div key={d.duty_id} style={{ fontSize: 11, padding: '2px 0' }}>
                <span style={{ color: '#c8c8d4' }}>{d.description}</span>
                {d.cron && <span style={{ color: '#666680' }}> ({d.cron})</span>}
              </div>
            ))
          )}
          <div style={{ fontSize: 10, color: '#8888a0', letterSpacing: 1, margin: '10px 0 4px' }}>
            ACTIVE ASSIGNMENTS
          </div>
          {assignments.length === 0 ? (
            <div style={{ fontSize: 11, color: '#666680' }}>No open assignments reported.</div>
          ) : (
            assignments.map(a => (
              <div key={a.id} style={{ fontSize: 11, padding: '2px 0' }}>
                <span style={{ color: '#c8c8d4' }}>{a.title}</span>
                {a.status && <span style={{ color: '#666680' }}> — {a.status}</span>}
              </div>
            ))
          )}
        </div>
      )}

      {/* Standing Orders — read-only four tiers (AD-893) + governed Directives panel (AD-900/901) */}
      <div
        ref={ordersRef}
        tabIndex={ordersAttempt > 0 || orders.retryable ? -1 : undefined}
        data-testid="sr-section-orders"
      >
        <div style={sectionHeader('Standing Orders')}>Standing Orders</div>
        <ResourceStatus
          label="Standing orders"
          state={orders}
          onRetry={() => { ordersRef.current?.focus(); setOrdersAttempt((n) => n + 1); }}
        />
        <StandingOrders agentId={agentId} tiers={orders.data?.tiers ?? null} />
      </div>

      {/* Experience */}
      {recordReady && (
        <div data-testid="sr-section-experience">
          <div style={sectionHeader('Experience')}>Experience</div>
          {labelRow('Trust score (reported)', trustText(rec.trust))}
          <div data-testid="sr-trust-caption" style={{ fontSize: 10, color: '#666680', padding: '0 0 2px 142px' }}>{TRUST_CAPTION}</div>
          {labelRow('Earned agency', rec.agency_level || '\u2014')}
          {labelRow('Episodes', reportedCount(rec.episode_count))}
        </div>
      )}
    </div>
  );
}
