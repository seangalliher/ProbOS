/**
 * AD-899: Tool certification management view — the admin console for AD-894.
 *
 * The asset/certification surface: browse the ship-wide tool catalog
 * (`GET /api/tools`), select a crew agent (`GET /api/crew/roster`), view their
 * active certifications (`GET /api/crew/{id}/tools`), grant a certification
 * (`POST /api/crew/{id}/tools`), and revoke one
 * (`DELETE /api/crew/{id}/tools/{grant_id}`). AD-1312 S4: a certify, restrict or revoke press opens a one-change draft
 * under its place; Apply reads the list again, writes once and reads again, so the list shows only what the ship reports.
 *
 * Framed as PQS-style qualification — the asset-management counterpart to the
 * personnel record. A grant is a Captain-authority privilege edit recorded as
 * an auditable ToolAccessGrant; revoke is reversible (soft, retained for
 * audit). No new consensus gate (Minimal Authority); the authority and audit
 * model live in the AD-894 backend.
 *
 * HXI compliance: stroke-only chrome, amber accents, no emoji.
 */

import { useState, useEffect, useCallback, useLayoutEffect, useRef, Fragment } from 'react';
import { AccessDraftStrip, useAccessDraft } from '../crew/AccessDraftStrip';
import {
  certFingerprint, certNowText, confirmCertify, confirmRevoke, draftStatus, EXPLICIT_ONLY, FINISH_FIRST, isSuccess, outcomeText,
  PRE_READ_FAILED, readAnswer, refusalMessage, REREAD_FAILED, revokeFingerprint,
  type AccessDraft, type Confirmation, type Via, type WriteAnswer,
} from '../crew/accessDraft';
import { Button } from '../ui/Button';
import { Disclosure } from '../ui/Disclosure';
import { Field } from '../ui/Field';
import { Input } from '../ui/Input';
import { ResourceStatus } from '../ui/ResourceStatus';
import { Select } from '../ui/Select';
import { crewScopeFetch } from '../../utils/crewScopeFetch';
import { failedResource, idleResource, loadingResource, readErrorStatus, readResource } from '../../utils/resourceState';
import type { ResourceState } from '../../utils/resourceState';
import { isObject, isOptionalText, isRosterPayload, ROSTER_URL, usePanelRead } from './crewReads';
import { isCertificationsPayload } from './ServiceRecord';

interface CatalogTool {
  tool_id: string;
  name: string;
  tool_type: string;
  description: string;
  domain: string;
  department: string;
  enabled: boolean;
}

// The page shows a tool's name, or its id.
function isCatalogPayload(payload: unknown): payload is { tools: CatalogTool[] } {
  return isObject(payload) && Array.isArray(payload.tools) && payload.tools.every(
    (tool) => isObject(tool) && typeof tool.tool_id === 'string' && isOptionalText(tool.name),
  );
}

interface Certification {
  grant_id: string;
  tool_id: string;
  permission: string;
  is_restriction: boolean;
  reason?: string | null;
  issued_by?: string | null;
}

interface GrantForm {
  tool_id: string;
  permission: string;
  reason: string;
  is_restriction: boolean;
}

const PERMISSIONS = ['observe', 'read', 'write', 'full'];

const EMPTY_GRANT: GrantForm = {
  tool_id: '',
  permission: 'read',
  reason: '',
  is_restriction: false,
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

const fieldStyle: React.CSSProperties = {
  width: '100%',
  boxSizing: 'border-box',
  fontFamily: "'JetBrains Mono', monospace",
  fontSize: 11,
  color: '#c8c8d4',
  background: 'rgba(255,255,255,0.04)',
  border: '1px solid rgba(240,176,96,0.2)',
  borderRadius: 4,
  padding: '5px 8px',
};

const labelStyle: React.CSSProperties = {
  fontSize: 9,
  fontFamily: "'JetBrains Mono', monospace",
  letterSpacing: 1,
  color: '#8888a0',
  textTransform: 'uppercase',
  marginBottom: 3,
  display: 'block',
};

type CertifyDraft = Extract<AccessDraft, { kind: 'certify' }>;
type RevokeDraft = Extract<AccessDraft, { kind: 'revoke' }>;

const isCertifyDraft = (draft: AccessDraft): draft is CertifyDraft => draft.kind === 'certify';
const isRevokeDraft = (draft: AccessDraft): draft is RevokeDraft => draft.kind === 'revoke';

// This page also shows a record's reason; an object there would throw while it renders.
function isCertList(payload: unknown): payload is { certifications: Certification[] } {
  return isCertificationsPayload(payload) && payload.certifications.every((cert) => !isObject(cert.reason));
}

/** Rejects with the status of a failed read. */
const readCerts = async (agentId: string): Promise<Certification[]> => (
  (await readResource(`/api/crew/${encodeURIComponent(agentId)}/tools`, isCertList)).certifications
);

interface ToolCertificationsProps {
  /** AD-1312 S4: false (Personnel closed) ends an open draft, as a change of crew member does. Default true. */
  active?: boolean;
}

export default function ToolCertifications({ active = true }: ToolCertificationsProps) {
  const catalogRead = usePanelRead('/api/tools', isCatalogPayload);
  const rosterRead = usePanelRead(ROSTER_URL, isRosterPayload);
  const catalog = catalogRead.state.data?.tools ?? [];
  const roster = rosterRead.state.data?.crew ?? [];
  const [selectedAgentId, setSelectedAgentId] = useState('');
  // The state is tagged with the crew member it was read for: another member's rows are never shown under this one.
  const [certs, setCerts] = useState<ResourceState<Certification[]>>(() => idleResource<Certification[]>());
  const [certAttempt, setCertAttempt] = useState(0);
  const [grant, setGrant] = useState<GrantForm>(EMPTY_GRANT);
  const [grantError, setGrantError] = useState<string | null>(null);
  const host = useAccessDraft(selectedAgentId, active);
  const selectedRef = useRef(selectedAgentId);
  useLayoutEffect(() => { selectedRef.current = selectedAgentId; });
  // Every read and re-read is shown through this: a late answer for a crew member no longer selected lands nowhere.
  const showCerts = useCallback((agentId: string, rows: Certification[]): void => {
    if (selectedRef.current !== agentId) return;
    setCerts({ ...idleResource<Certification[]>(agentId), status: 'ready', data: rows, observedAt: Date.now(), lastSuccess: 'ready' });
  }, []);
  const certsView = certs.identity === selectedAgentId
    ? certs
    : loadingResource(idleResource<Certification[]>(selectedAgentId), selectedAgentId);
  const certifications = certsView.data;

  // BF-1132 (#2034 X8): a selection or a Retry starts with no list, and only a good answer brings one: a failure never brings an empty
  // list. Neither ends the read before it (S4, 6.6-6): its good answer still shows, and a failure changes nothing while a list is held.
  useEffect(() => {
    if (!selectedAgentId) return;
    setCerts(loadingResource(idleResource<Certification[]>(selectedAgentId), selectedAgentId));
    readCerts(selectedAgentId).then(
      (rows) => showCerts(selectedAgentId, rows),
      (error: unknown) => setCerts((held) => (
        held.identity === selectedAgentId && held.status === 'loading' ? failedResource(held, readErrorStatus(error)) : held
      )),
    );
  }, [selectedAgentId, certAttempt, showCerts]);

  // Retry's own button goes when the read starts, so focus moves to the region first.
  const retryCerts = (): void => {
    host.regionRef.current?.focus();
    setCertAttempt((n) => n + 1);
  };

  const selectedCallsign = roster.find((r) => r.agent_id === selectedAgentId)?.callsign || selectedAgentId;

  // null: the read failed, or answered a body the page does not accept; the draft then sends nothing (T3).
  const readCertifications = async (agentId: string): Promise<Certification[] | null> => {
    try {
      return await readCerts(agentId);
    } catch {
      return null;
    }
  };

  const submitGrant = useCallback(() => {
    // A blocked opener does nothing (S4-D4): another draft is open and this one is not.
    if (host.access !== null && host.access.draft.rowKey !== 'certify') return;
    setGrantError(null);
    if (!selectedAgentId) {
      setGrantError('Select a crew member first.');
      return;
    }
    if (!grant.tool_id) {
      setGrantError('Tool is required.');
      return;
    }
    if (!grant.permission) {
      setGrantError('Permission is required.');
      return;
    }
    if (certifications === null) {
      setGrantError(certsView.status === 'loading'
        ? 'Tool qualifications were still loading. Try again.'
        : 'Tool qualifications could not be read, so nothing was drafted.');
      return;
    }
    host.toggle({
      agentId: selectedAgentId, callsign: selectedCallsign, kind: 'certify', itemId: grant.tool_id,
      itemName: catalog.find((t) => t.tool_id === grant.tool_id)?.name || grant.tool_id, rowKey: 'certify',
      permission: grant.permission, isRestriction: grant.is_restriction, reason: grant.reason,
      from: certFingerprint(certifications, grant.tool_id), fromText: certNowText(certifications, grant.tool_id), sourceText: EXPLICIT_ONLY,
    });
  }, [selectedAgentId, selectedCallsign, grant, certifications, certsView.status, catalog, host]);

  const openRevoke = (c: Certification): void => {
    if (certifications === null) return;
    host.toggle({
      agentId: selectedAgentId, callsign: selectedCallsign, kind: 'revoke', itemId: c.grant_id, itemName: c.tool_id,
      rowKey: `revoke:${c.grant_id}`, toolId: c.tool_id, from: revokeFingerprint(certifications, c.grant_id) ?? '',
      fromText: certNowText([c], c.tool_id), sourceText: EXPLICIT_ONLY,
    });
  };

  // The form resets only for a draft that is still current, tested before finish clears it.
  const finishCertify = (draft: CertifyDraft, text: string): void => {
    const reset = host.isCurrent(draft);
    host.finish(draft, text, 'tool-cert-draft');
    if (reset) setGrant(EMPTY_GRANT);
  };

  const applyCertify = async (draft: CertifyDraft): Promise<void> => {
    if (!host.begin(draft)) return;
    const before = await readCertifications(draft.agentId);
    if (before === null) {
      host.settle(draft, PRE_READ_FAILED);
      return;
    }
    showCerts(draft.agentId, before);
    if (!host.isCurrent(draft)) return;
    if (certFingerprint(before, draft.itemId) !== draft.from) {
      host.settle(draft, null);
      host.discardRef.current?.focus();
      return;
    }
    let answer: WriteAnswer | null = null;
    try {
      const resp = await crewScopeFetch(`/api/crew/${encodeURIComponent(draft.agentId)}/tools`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          tool_id: draft.itemId,
          // AD-909a: a restriction is the off-switch — cap at NONE (fully block
          // a READ-for-all mesh tool). A grant uses the selected permission.
          permission: draft.isRestriction ? 'none' : draft.permission,
          reason: draft.reason,
          is_restriction: draft.isRestriction,
        }),
      });
      answer = await readAnswer(resp);
    } catch {
      answer = null;
    }
    const refusal = answer === null ? null : refusalMessage(answer);
    if (refusal !== null) {
      host.settle(draft, refusal);
      return;
    }
    const via: Via = answer === null ? 'network' : isSuccess(answer) ? 'answer' : answer.status;
    const after = await readCertifications(draft.agentId);
    if (after === null) {
      finishCertify(draft, REREAD_FAILED);
      return;
    }
    showCerts(draft.agentId, after);
    const confirmation: Confirmation = confirmCertify(before, after, draft);
    const text = outcomeText(draft, confirmation, via, certNowText(after, draft.itemId));
    if (via !== 'answer' && confirmation !== 'applied') host.settle(draft, text);
    else finishCertify(draft, text);
  };

  const applyRevoke = async (draft: RevokeDraft): Promise<void> => {
    if (!host.begin(draft)) return;
    const before = await readCertifications(draft.agentId);
    if (before === null) {
      host.settle(draft, PRE_READ_FAILED);
      return;
    }
    showCerts(draft.agentId, before);
    if (!host.isCurrent(draft)) return; // revoke: before the gone check and the DELETE
    if (revokeFingerprint(before, draft.itemId) === null) {
      host.settle(draft, null);
      host.discardRef.current?.focus();
      return;
    }
    let answer: WriteAnswer | null = null;
    try {
      const grantUrl = `/api/crew/${encodeURIComponent(draft.agentId)}/tools/${encodeURIComponent(draft.itemId)}`;
      const resp = await crewScopeFetch(grantUrl, { method: 'DELETE' });
      answer = await readAnswer(resp);
    } catch {
      answer = null;
    }
    const refusal = answer === null ? null : refusalMessage(answer);
    if (refusal !== null) {
      host.settle(draft, refusal);
      return;
    }
    const via: Via = answer === null ? 'network' : isSuccess(answer) ? 'answer' : answer.status;
    const after = await readCertifications(draft.agentId);
    if (after === null) {
      host.finish(draft, REREAD_FAILED, 'tool-cert-draft');
      return;
    }
    showCerts(draft.agentId, after);
    const confirmation: Confirmation = confirmRevoke(after, draft.itemId);
    const text = outcomeText(draft, confirmation, via, certNowText(after, draft.toolId));
    if (via !== 'answer' && confirmation !== 'applied') host.settle(draft, text);
    // An applied revoke removes its row's opener in the commit that clears the draft, so the region takes focus first.
    else host.finish(draft, text, 'tool-cert-draft', confirmation === 'applied');
  };

  const certifyDraft = host.access !== null && isCertifyDraft(host.access.draft) ? host.access.draft : null;
  const revokeDraft = host.access !== null && isRevokeDraft(host.access.draft) ? host.access.draft : null;
  const certifyOpen = certifyDraft !== null;
  const certifyBlocked = host.access !== null && !certifyOpen;
  const rowKeys = new Set((certifications ?? []).map((c) => `revoke:${c.grant_id}`));
  // A revoke draft whose row no list shows any more renders once after the list, so its Discard stays in reach.
  const relocated = revokeDraft !== null && !rowKeys.has(revokeDraft.rowKey);

  const strip = (isRelocated: boolean): React.JSX.Element | null => {
    const draft = certifyDraft ?? revokeDraft;
    if (host.access === null || draft === null) return null;
    const current = certifications === null ? null
      : draft.kind === 'certify' ? certFingerprint(certifications, draft.itemId) : revokeFingerprint(certifications, draft.itemId);
    const now = certifications === null ? ''
      : draft.kind === 'certify' ? certNowText(certifications, draft.itemId)
        : certNowText(certifications.filter((c) => c.grant_id === draft.itemId), draft.toolId);
    return (
      <AccessDraftStrip
        host={host}
        access={host.access}
        testId="tool-cert-draft"
        status={draftStatus(draft, selectedAgentId, current)}
        nowText={now}
        onApply={() => { void (draft.kind === 'certify' ? applyCertify(draft) : applyRevoke(draft)); }}
        relocated={isRelocated}
      />
    );
  };

  return (
    <div data-testid="tool-certifications" style={{ fontFamily: "'JetBrains Mono', monospace", color: '#c8c8d4' }}>
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginBottom: 14,
          gap: 12,
        }}
      >
        <div style={{ fontSize: 13, letterSpacing: 1, color: '#f0b060' }}>TOOL QUALIFICATIONS</div>
        <div style={{ minWidth: 200 }}>
          <Select
            data-testid="tool-agent-select"
            aria-label="Crew member"
            value={selectedAgentId}
            onChange={(e) => setSelectedAgentId(e.target.value)}
            style={fieldStyle}
          >
            <option value="">Select crew member…</option>
            {roster.map((r) => (
              <option key={r.agent_id} value={r.agent_id}>
                {(r.callsign || r.agent_id) + (r.post ? ` — ${r.post}` : '')}
              </option>
            ))}
          </Select>
        </div>
      </div>

      <ResourceStatus label="Crew roster" state={rosterRead.state} onRetry={() => rosterRead.retry(host.regionRef.current)} />
      <ResourceStatus label="Tool catalog" state={catalogRead.state} onRetry={() => catalogRead.retry(host.regionRef.current)} />
      <section ref={host.regionRef} tabIndex={-1} data-hxi-focus="" aria-label="Tool qualifications">
      {/* Grant form */}
      <div
        data-testid="tool-grant-form"
        style={{
          border: '1px solid rgba(240,176,96,0.18)',
          borderRadius: 6,
          padding: 12,
          marginBottom: 16,
          background: 'rgba(255,255,255,0.02)',
        }}
      >
        <div style={{ fontSize: 11, color: '#a8a8b8', marginBottom: 10, letterSpacing: 0.5 }}>
          Certify a crew member on a ship tool (PQS qualification).
        </div>
        {/* AD-909a: Grant vs Restrict mode. Grant certifies (grant up);
            Restrict issues the per-agent off-switch (caps at NONE), overriding a
            role/ship default — e.g. turn off web_search for one agent. */}
        <div data-testid="tool-grant-mode" style={{ display: 'flex', gap: 8, marginBottom: 10 }}>
          <Button
            data-testid="tool-mode-grant"
            onClick={() => setGrant({ ...grant, is_restriction: false })}
            style={chipStyle(grant.is_restriction ? '#666680' : '#50b0a0')}
          >
            Grant
          </Button>
          <Button
            data-testid="tool-mode-restrict"
            onClick={() => setGrant({ ...grant, is_restriction: true })}
            style={chipStyle(grant.is_restriction ? '#d05050' : '#666680')}
          >
            Restrict
          </Button>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 10, marginBottom: 10 }}>
          <Field label="Tool">
            {(toolControl) => (
              <Select
                {...toolControl}
                data-testid="tool-grant-tool"
                value={grant.tool_id}
                onChange={(e) => setGrant({ ...grant, tool_id: e.target.value })}
                style={fieldStyle}
              >
                <option value="">Select tool…</option>
                {catalog.map((t) => (
                  <option key={t.tool_id} value={t.tool_id}>
                    {t.name || t.tool_id}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          {grant.is_restriction ? (
            <div>
              <label style={labelStyle}>Effect</label>
              <div
                data-testid="tool-restrict-note"
                style={{ ...fieldStyle, color: '#d05050', display: 'flex', alignItems: 'center' }}
              >
                blocked (none)
              </div>
            </div>
          ) : (
            <Field label="Permission">
              {(permissionControl) => (
                <Select
                  {...permissionControl}
                  data-testid="tool-grant-permission"
                  value={grant.permission}
                  onChange={(e) => setGrant({ ...grant, permission: e.target.value })}
                  style={fieldStyle}
                >
                  {PERMISSIONS.map((p) => (
                    <option key={p} value={p}>
                      {p}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          )}
        </div>
        <Field label="Reason" style={{ marginBottom: 10 }}>
          {(reasonControl) => (
            <Input
              {...reasonControl}
              data-testid="tool-grant-reason"
              value={grant.reason}
              onChange={(e) => setGrant({ ...grant, reason: e.target.value })}
              placeholder="Qualification rationale (optional)"
              style={fieldStyle}
            />
          )}
        </Field>
        {grantError && (
          <div data-testid="tool-grant-error" style={{ fontSize: 11, color: '#d05050', marginBottom: 8 }}>
            {grantError}
          </div>
        )}
        <Disclosure
          data-testid="tool-grant-submit"
          data-access-opener="certify"
          expanded={certifyOpen}
          controls={host.stripId}
          aria-disabled={certifyBlocked ? true : undefined}
          title={certifyBlocked ? FINISH_FIRST : undefined}
          onToggle={submitGrant}
          style={chipStyle(grant.is_restriction ? '#d05050' : '#f0b060')}
        >
          {grant.is_restriction ? 'Restrict' : 'Certify'}
        </Disclosure>
      </div>
      {certifyDraft !== null && strip(false)}

      {/* Certification list */}
      {selectedAgentId !== '' && <ResourceStatus label="Tool certifications" state={certsView} onRetry={retryCerts} />}
      {!selectedAgentId ? (
        <div style={{ fontSize: 11, color: '#8888a0', padding: '8px 0' }}>
          Select a crew member to view their tool qualifications.
        </div>
      ) : certifications === null ? null : certifications.length === 0 ? (
        <div data-testid="tool-cert-empty" style={{ fontSize: 11, color: '#8888a0', padding: '8px 0' }}>
          No tool certifications.
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {certifications.map((c) => {
            const accent = c.is_restriction ? '#d05050' : '#50b0a0';
            const rowKey = `revoke:${c.grant_id}`;
            const rowOpen = host.access?.draft.rowKey === rowKey;
            const blocked = host.access !== null && !rowOpen;
            return (
              <Fragment key={c.grant_id}>
              <div
                data-testid={`tool-cert-${c.grant_id}`}
                style={{
                  border: `1px solid ${accent}40`,
                  borderLeft: `3px solid ${accent}`,
                  borderRadius: 5,
                  padding: '8px 12px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 12,
                }}
              >
                <div style={{ minWidth: 0 }}>
                  <div style={{ fontSize: 12, color: '#c8c8d4' }}>
                    {c.tool_id}
                    <span style={{ ...chipStyle(accent), marginLeft: 8, cursor: 'default' }}>
                      {c.permission.toUpperCase()}
                    </span>
                    {c.is_restriction && (
                      <span style={{ ...chipStyle('#d05050'), marginLeft: 6, cursor: 'default' }}>
                        RESTRICTION
                      </span>
                    )}
                  </div>
                  {c.reason && (
                    <div style={{ fontSize: 10, color: '#8888a0', marginTop: 3 }}>{c.reason}</div>
                  )}
                </div>
                <Disclosure
                  data-testid={`tool-revoke-${c.grant_id}`}
                  data-access-opener={rowKey}
                  expanded={rowOpen}
                  controls={host.stripId}
                  aria-disabled={blocked ? true : undefined}
                  title={blocked ? FINISH_FIRST : undefined}
                  onToggle={() => openRevoke(c)}
                  style={chipStyle('#d05050')}
                >
                  Revoke
                </Disclosure>
              </div>
              {rowOpen && strip(false)}
              </Fragment>
            );
          })}
        </div>
      )}
      {relocated && strip(true)}
      {host.outcome !== null && <div role="status" data-testid="tool-cert-draft-outcome">{host.outcome}</div>}
      </section>
    </div>
  );
}
