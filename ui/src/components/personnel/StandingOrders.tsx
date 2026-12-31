/**
 * AD-901: Standing Orders & Directives management view.
 *
 * The governed edit surface for an agent's standing orders, rendered inside the
 * Service Record (AD-897) Standing Orders section. Two parts:
 *   1. The read-only four-tier composed orders (AD-893) — unchanged context,
 *      passed down from ServiceRecord.
 *   2. A Directives panel bound to AD-900: list the active + pending-approval
 *      directives for the agent, issue a Captain's order, approve a pending
 *      directive (the governed approval gate made visible), and revoke with a
 *      two-step confirm. Pending directives are amber/awaiting; governing
 *      actions are clearly marked.
 *
 * Read/write surface over the existing governed path — no new consensus gate;
 * the authorization + approval model lives in the AD-900 endpoints.
 *
 * BF-1128 (#2034 F171, F174, F299): `tiers` is null while the Service Record shows its read's status instead. The directives
 * read shows its own status. A write is pending on its row while it runs, and the row then says what the vessel did not confirm.
 *
 * HXI compliance: stroke-only chrome, amber accents, no emoji.
 */

import { useState, useEffect, useCallback, useRef } from 'react';

import { Button } from '../ui/Button';
import { Input } from '../ui/Input';
import { ResourceStatus } from '../ui/ResourceStatus';
import { Textarea } from '../ui/Textarea';
import { idleResource, loadingResource, requestResource } from '../../utils/resourceState';
import type { ResourceState } from '../../utils/resourceState';
import { directiveWrites, useCrewWrites } from './crewWrites';
import { useMemberState } from './useMemberState';

interface OrderTier {
  tier: string;
  source_file?: string | null;
  present: boolean;
  text: string;
}

interface Directive {
  id: string;
  directive_type: string;
  content: string;
  status: string;
  priority?: number;
  issued_by?: string;
  target_department?: string | null;
}

interface DirectivesPayload {
  directives: Directive[];
}

interface Props {
  agentId: string;
  tiers: OrderTier[] | null;
}

// The page shows a string or a number; an object would throw while it renders.
function isShown(value: unknown): boolean {
  return typeof value === 'string' || typeof value === 'number';
}

function isDirective(member: unknown): member is Directive {
  if (typeof member !== 'object' || member === null) return false;
  const { id, status, content, priority } = member as Record<string, unknown>;
  return typeof id === 'string' && typeof status === 'string' && isShown(content)
    && (priority === undefined || priority === null || isShown(priority));
}

function isDirectivesPayload(payload: unknown): payload is DirectivesPayload {
  const directives = typeof payload === 'object' && payload !== null ? (payload as { directives?: unknown }).directives : undefined;
  return Array.isArray(directives) && directives.every(isDirective);
}

const TIER_LABELS: Record<string, string> = {
  federation: 'Federation',
  ship: 'Ship',
  department: 'Department',
  agent: 'Agent',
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

export default function StandingOrders({ agentId, tiers }: Props) {
  const [directivesState, setDirectivesState] = useState<ResourceState<DirectivesPayload>>(
    () => loadingResource(idleResource<DirectivesPayload>(agentId), agentId),
  );
  const [attempt, setAttempt] = useState(0);
  const directivesRef = useRef<HTMLDivElement>(null);
  const reading = useRef<AbortController | null>(null);
  const [draft, setDraft] = useMemberState<string>(agentId, '');
  const [priority, setPriority] = useMemberState<number>(agentId, 5);
  const [confirmRevokeKey, setConfirmRevokeKey] = useState<string | null>(null);

  // One read at a time, the newest: a new one ends the one before, and so does a change of crew member.
  const readDirectives = useCallback(async (): Promise<void> => {
    if (!agentId) return;
    reading.current?.abort();
    const controller = new AbortController();
    reading.current = controller;
    const next = await requestResource(
      `/api/crew/${agentId}/directives`, idleResource<DirectivesPayload>(agentId), isDirectivesPayload, () => false,
      controller.signal,
    );
    if (next === null || controller.signal.aborted) return;
    setDirectivesState(next);
  }, [agentId]);

  useEffect(() => {
    setDirectivesState(loadingResource(idleResource<DirectivesPayload>(agentId), agentId));
    void readDirectives();
    return () => reading.current?.abort();
  }, [agentId, attempt, readDirectives]);

  useCrewWrites(directiveWrites, readDirectives);

  // Retry unmounts its own button, so focus moves to the section first.
  const retry = (): void => {
    directivesRef.current?.focus();
    setAttempt((n) => n + 1);
  };

  // A state for another crew member is never shown under this one while its own read is pending.
  const view = directivesState.identity === agentId
    ? directivesState
    : loadingResource(idleResource<DirectivesPayload>(agentId), agentId);
  const directives = view.data?.directives ?? null;
  const issueKey = `issue/${agentId}`;
  const issuing = directiveWrites.get(issueKey);

  const issueOrder = (): void => {
    if (!draft.trim()) return;
    void directiveWrites.send({
      key: issueKey,
      url: `/api/crew/${agentId}/directives`,
      method: 'POST',
      json: { content: draft.trim(), priority },
      name: 'Issue Order',
      what: 'order',
      done: 'issued',
      says: (body) => typeof body.id === 'string',
      // What was typed after the press stays.
      whenDone: () => setDraft((current) => (current === draft ? '' : current)),
    });
  };

  const approve = (id: string): void => {
    void directiveWrites.send({
      key: id,
      url: `/api/crew/directives/${id}/approve`,
      method: 'POST',
      name: 'Approve',
      what: 'directive',
      done: 'approved',
      says: (body) => body.approved === true,
    });
  };

  // A broadcast directive is listed under every crew member: its write is the same one, its confirmation is not.
  const confirmKey = (id: string): string => `${agentId}/${id}`;

  const revoke = async (id: string): Promise<void> => {
    const key = confirmKey(id);
    await directiveWrites.send({
      key: id,
      url: `/api/crew/directives/${id}`,
      method: 'DELETE',
      name: 'Revoke',
      what: 'directive',
      done: 'revoked',
      says: (body) => body.revoked === true,
    });
    setConfirmRevokeKey((current) => (current === key ? null : current));
  };

  return (
    <div data-testid="standing-orders">
      {/* Part 1 — read-only four-tier composed orders (AD-893). */}
      {tiers === null ? null : tiers.length === 0 ? (
        <div style={{ fontSize: 11, color: '#666680' }}>No standing orders.</div>
      ) : (
        tiers.map(t => (
          <div key={t.tier} data-testid={`sr-order-tier-${t.tier}`} style={{ margin: '6px 0' }}>
            <div style={{ fontSize: 10, color: t.present ? '#50b0a0' : '#666680', letterSpacing: 1 }}>
              {(TIER_LABELS[t.tier] || t.tier).toUpperCase()}
              {!t.present && ' \u2014 none'}
            </div>
            {t.present && t.text && (
              <div style={{ fontSize: 10, color: '#a8a8b8', whiteSpace: 'pre-wrap', marginTop: 2 }}>
                {t.text.length > 600 ? `${t.text.slice(0, 600)}\u2026` : t.text}
              </div>
            )}
          </div>
        ))
      )}

      {/* Part 2 — governed Directives panel (AD-900). */}
      <div
        ref={directivesRef}
        tabIndex={attempt > 0 || view.retryable ? -1 : undefined}
        data-testid="so-directives"
        style={{ marginTop: 16 }}
      >
        <div style={{ fontSize: 10, color: '#8888a0', letterSpacing: 1, margin: '4px 0 8px' }}>
          CAPTAIN'S DIRECTIVES
        </div>

        <ResourceStatus label="Directives" state={view} onRetry={retry} />
        {directives === null ? null : directives.length === 0 ? (
          <div style={{ fontSize: 11, color: '#666680' }}>No active directives.</div>
        ) : (
          directives.map(d => {
            const pending = d.status === 'pending_approval';
            const accent = pending ? '#d0a030' : '#50b0a0';
            const write = directiveWrites.get(d.id);
            return (
              <div
                key={d.id}
                data-testid={`so-directive-${d.id}`}
                data-status={d.status}
                style={{
                  border: `1px solid ${pending ? 'rgba(208,160,48,0.45)' : 'rgba(80,176,160,0.25)'}`,
                  background: pending ? 'rgba(208,160,48,0.06)' : 'transparent',
                  borderRadius: 4,
                  padding: '8px 10px',
                  margin: '6px 0',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                  <span style={{ fontSize: 9, letterSpacing: 1, color: accent }}>
                    {pending ? 'AWAITING APPROVAL' : 'ACTIVE'}
                  </span>
                  <span style={{ fontSize: 9, color: '#666680' }}>P{d.priority ?? 5}</span>
                </div>
                <div style={{ fontSize: 11, color: '#c8c8d4', margin: '4px 0', whiteSpace: 'pre-wrap' }}>
                  {d.content}
                </div>
                <div style={{ display: 'flex', gap: 8, marginTop: 6 }}>
                  {pending && (
                    <Button
                      type="button"
                      data-testid={`so-approve-${d.id}`}
                      pending={write.busy}
                      onClick={() => approve(d.id)}
                      style={chipStyle('#50b0a0')}
                    >
                      Approve
                    </Button>
                  )}
                  {confirmRevokeKey === confirmKey(d.id) ? (
                    <Button
                      type="button"
                      data-testid={`so-revoke-confirm-${d.id}`}
                      pending={write.busy}
                      onClick={() => { void revoke(d.id); }}
                      style={chipStyle('#d05050')}
                    >
                      Confirm revoke
                    </Button>
                  ) : (
                    <Button
                      type="button"
                      data-testid={`so-revoke-${d.id}`}
                      pending={write.busy}
                      onClick={() => setConfirmRevokeKey(confirmKey(d.id))}
                      style={chipStyle('#8888a0')}
                    >
                      Revoke
                    </Button>
                  )}
                </div>
                {write.text && (
                  <div
                    role="status"
                    data-testid={`so-note-${d.id}`}
                    style={{ fontSize: 10, color: '#d05050', marginTop: 4, overflowWrap: 'anywhere' }}
                  >
                    {write.text}
                  </div>
                )}
              </div>
            );
          })
        )}

        {/* Issue a new Captain's order. */}
        <div style={{ marginTop: 12 }}>
          <Textarea
            data-testid="so-issue-content"
            aria-label="Issue a Captain's order..."
            value={draft}
            onChange={e => setDraft(e.target.value)}
            placeholder="Issue a Captain's order..."
            rows={2}
            style={{
              width: '100%',
              boxSizing: 'border-box',
              fontFamily: "'JetBrains Mono', monospace",
              fontSize: 11,
              color: '#c8c8d4',
              background: 'rgba(255,255,255,0.04)',
              border: '1px solid rgba(240,176,96,0.2)',
              borderRadius: 4,
              padding: '6px 8px',
              resize: 'vertical',
            }}
          />
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 6 }}>
            <label style={{ fontSize: 10, color: '#8888a0' }}>Priority</label>
            <Input
              type="number"
              data-testid="so-issue-priority"
              aria-label="Priority"
              value={priority}
              min={1}
              max={10}
              onChange={e => setPriority(Number(e.target.value) || 5)}
              style={{
                width: 56,
                fontFamily: "'JetBrains Mono', monospace",
                fontSize: 11,
                color: '#c8c8d4',
                background: 'rgba(255,255,255,0.04)',
                border: '1px solid rgba(240,176,96,0.2)',
                borderRadius: 4,
                padding: '4px 6px',
              }}
            />
            <Button
              type="button"
              data-testid="so-issue-submit"
              pending={issuing.busy}
              onClick={issueOrder}
              disabled={!draft.trim() && !issuing.busy}
              style={{
                ...chipStyle('#f0b060'),
                opacity: draft.trim() ? 1 : 0.4,
                cursor: draft.trim() ? 'pointer' : 'default',
                marginLeft: 'auto',
              }}
            >
              Issue Order
            </Button>
          </div>
          {issuing.text && (
            <div
              role="status"
              data-testid="so-issue-error"
              style={{ fontSize: 10, color: '#d05050', marginTop: 4, overflowWrap: 'anywhere' }}
            >
              {issuing.text}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
