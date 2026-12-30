/* Skill-request decision card — alert-driven HXI surface (AD-908)
 *
 * The Captain's approve/deny surface for pending crew skill-acquisition
 * requests (the AD-906 requested -> approved|denied -> in_training -> completed
 * loop). Standalone reads use bounded polling; hosted detail comes from the
 * Bridge-owned shared queue. Approve/Deny POST to
 * /api/skill-requests/{id}/decide and are never automatically retried.
 *
 * Structurally mirrors CapabilityRequestPanel (AD-857). HXI Design Principle #3:
 * inline SVG glyphs only (no emoji), stroke-based, amber active / dim inactive.
 * Principle #9: source-colored context bar. Deps-injectable: an optional
 * fetchImpl prop (defaults to the global fetch) keeps the panel testable
 * without global stubbing.
 */

import { useState, useEffect, useLayoutEffect, useCallback, useRef } from 'react';
import { useStore, isApprovalPayload, isSkillRequestView, type DecidedApproval } from '../../store/useStore';
import type { ApprovalPayload, SkillRequestView } from '../../store/types';
import { idleResource, loadingResource, requestResource, resourceMessage, nextResourcePoll } from '../../utils/resourceState';
import type { ResourceState, ResourcePoll } from '../../utils/resourceState';

export type { SkillRequestView } from '../../store/types';

type FetchImpl = typeof fetch;

// ── Source -> context color (Principle #9, LCARS departments) ──────
// Who filed the request maps to a department context hue.
const SOURCE_COLORS: Record<string, string> = {
  self: '#4fd0c0',       // science — the agent's own growth
  counselor: '#60c070',  // medical — Counselor-filed
  chief: '#e08040',      // engineering — Department-Chief-filed
};
const DEFAULT_SOURCE_COLOR = '#666680';

// ── Status -> badge color ──────────────────────────────────────────
const STATUS_COLORS: Record<string, string> = {
  requested: '#f0b060',
  approved: '#4fd0c0',
  denied: '#d05050',
  in_training: '#8090e0',
  completed: '#60c070',
};

const ACTIVE_AMBER = '#f0b060';
const DIM = '#666680';
const DENY_RED = '#d05050';

export function ApprovalRefreshGlyph(): React.JSX.Element {
  return <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M20 7v5h-5M4 17v-5h5M6.1 7a7 7 0 0 1 11.6-2L20 8M4 16l2.3 3A7 7 0 0 0 17.9 17" />
  </svg>;
}

function sourceColor(source: string): string {
  const key = (source || '').toLowerCase();
  return SOURCE_COLORS[key] || DEFAULT_SOURCE_COLOR;
}

function statusColor(status: string): string {
  const key = (status || '').toLowerCase();
  return STATUS_COLORS[key] || DIM;
}

// ── Inline SVG glyphs (stroke-based, no emoji) ─────────────────────
function CheckGlyph({ color }: { color: string }) {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none"
      stroke={color} strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round"
      aria-hidden="true">
      <path d="M5 13l4 4L19 7" />
    </svg>
  );
}

function CrossGlyph({ color }: { color: string }) {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none"
      stroke={color} strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round"
      aria-hidden="true">
      <path d="M6 6l12 12M18 6L6 18" />
    </svg>
  );
}

// ── Single request card ────────────────────────────────────────────
function RequestCard({ req, onDecide, refreshButton }: {
  req: SkillRequestView;
  onDecide: (id: string, approve: boolean, reason: string) => Promise<void>;
  refreshButton: React.RefObject<HTMLButtonElement | null>;
}) {
  const [reason, setReason] = useState('');
  const [busy, setBusy] = useState(false);
  const submitting = useRef(false);
  const [error, setError] = useState<string | null>(null);
  const accent = sourceColor(req.source);
  const root = useRef<HTMLDivElement | null>(null);

  // BF-1171 (#2034 F452): in the Chromium that was measured (148.0.7778.96, on the capability card), a control that becomes
  // natively disabled gives its focus to the page, where the Approvals dialog hears neither Escape nor Tab. So while a decision
  // runs the reason is read-only, the buttons are only marked, and `submitting` refuses the press. A card that leaves while
  // its panel stays, with the focus inside it, hands the focus to the queue's refresh button.
  useLayoutEffect(() => () => {
    if (root.current?.contains(document.activeElement)) refreshButton.current?.focus();
  }, [refreshButton]);

  const decide = useCallback(async (approve: boolean) => {
    if (submitting.current) return;
    if (!approve && !reason.trim()) {
      setError('A reason is required to deny.');
      return;
    }
    submitting.current = true;
    setBusy(true);
    setError(null);
    try {
      await onDecide(req.id, approve, reason.trim());
    } catch (e) {
      submitting.current = false;
      setError(e instanceof Error ? e.message : 'Decision failed.');
      setBusy(false);
    }
  }, [onDecide, req.id, reason]);

  return (
    <div
      ref={root}
      data-testid="skill-request-card"
      style={{
        marginBottom: 8, borderRadius: 6, overflow: 'hidden',
        background: 'rgba(255,255,255,0.04)',
        border: '1px solid rgba(255,255,255,0.08)',
        borderLeft: `3px solid ${accent}`,
      }}
    >
      <div style={{ padding: '9px 11px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 4 }}>
          <span style={{
            fontSize: 9, textTransform: 'uppercase', letterSpacing: 0.5,
            color: accent, fontWeight: 700,
          }}>
            {req.source}
          </span>
          <span style={{ fontSize: 12, fontWeight: 600, color: '#c8d0e0' }}>
            {req.skill_label || req.skill_id}
          </span>
          <span
            data-testid="skill-request-status"
            style={{
              marginLeft: 'auto', fontSize: 9, textTransform: 'uppercase',
              letterSpacing: 0.5, color: statusColor(req.status), fontWeight: 700,
            }}
          >
            {req.status}
          </span>
        </div>
        <div style={{ fontSize: 11, color: '#9098b0', lineHeight: 1.35, marginBottom: 4 }}>
          {req.justification || <em style={{ color: DIM }}>no justification provided</em>}
        </div>
        <div style={{ fontSize: 10, color: DIM, marginBottom: 6 }}>
          {req.linked_simulation_id
            ? <span data-testid="linked-simulation">simulation {req.linked_simulation_id.slice(0, 12)}</span>
            : <span>agent {req.agent_id.slice(0, 12)}</span>}
        </div>

        <input
          type="text"
          value={reason}
          onChange={e => setReason(e.target.value)}
          placeholder="Reason (required to deny)"
          aria-label="decision reason"
          readOnly={busy}
          style={{
            width: '100%', boxSizing: 'border-box', marginBottom: 7,
            padding: '5px 7px', fontSize: 11, borderRadius: 4,
            background: 'rgba(0,0,0,0.25)', color: '#c8d0e0',
            border: '1px solid rgba(255,255,255,0.1)',
          }}
        />

        {error && (
          <div role="alert" style={{ fontSize: 10, color: DENY_RED, marginBottom: 6 }}>
            {error}
          </div>
        )}

        <div style={{ display: 'flex', gap: 6 }}>
          <button
            type="button"
            aria-disabled={busy || undefined} aria-busy={busy || undefined} onClick={() => decide(true)}
            style={{
              display: 'flex', alignItems: 'center', gap: 4,
              padding: '5px 10px', fontSize: 11, borderRadius: 4, cursor: 'pointer',
              background: 'rgba(240,176,96,0.12)', color: ACTIVE_AMBER,
              border: `1px solid ${ACTIVE_AMBER}55`,
            }}
          >
            <CheckGlyph color={ACTIVE_AMBER} /> Approve
          </button>
          <button
            type="button"
            aria-disabled={busy || undefined} aria-busy={busy || undefined} onClick={() => decide(false)}
            style={{
              display: 'flex', alignItems: 'center', gap: 4,
              padding: '5px 10px', fontSize: 11, borderRadius: 4, cursor: 'pointer',
              background: 'rgba(208,80,80,0.1)', color: DENY_RED,
              border: `1px solid ${DENY_RED}55`,
            }}
          >
            <CrossGlyph color={DENY_RED} /> Deny
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Panel ──────────────────────────────────────────────────────────
/* AD-1201: `onDecided` lets the host (the approvals centre) re-read the shared
 * pending-approvals slice the moment a decision lands, so the Bridge section and
 * the BRIDGE badge do not show a stale count until the next poll. Optional —
 * omitted, this panel behaves exactly as before.
 *
 * BF-723: it now says WHAT was decided, for the reason set out in
 * CapabilityRequestPanel. The queue is this panel's own identity. */
export default function SkillRequestPanel(
  {
    fetchImpl,
    onDecided,
    hosted = false,
  }: { fetchImpl?: FetchImpl; onDecided?: (decided: DecidedApproval) => void; hosted?: boolean } = {},
) {
  /* BF-710: this was a bare `fetchImpl ?? ((...args) => fetch(...args))`, so on
   * the production path (no prop) it produced a new function every render,
   * making `load` and the mount effect unstable. Every test injects fetchImpl
   * and so only ever exercised the stable branch. Keyed on the prop, the
   * default path is now as stable as the injected one and the interval below
   * is armed once instead of being torn down and rebuilt on every render. */
  const doFetch: FetchImpl = useCallback(
    (...args: Parameters<FetchImpl>) => (fetchImpl ? fetchImpl(...args) : fetch(...args)),
    [fetchImpl],
  );
  const shared = useStore(state => state.approvalResources.skill);
  const [local, setLocal] = useState<ResourceState<ApprovalPayload>>(() => idleResource('skill'));
  const localRef = useRef(local);
  const poll = useRef<ResourcePoll>({ failures: 0, failedAt: null, nextAt: null });
  const controller = useRef<AbortController | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const generation = useRef(0);
  const decidedIds = useRef(new Set<string>());
  const mounted = useRef(false);
  const refreshButton = useRef<HTMLButtonElement | null>(null);

  const load = useCallback(async (automatic = false): Promise<void> => {
    if (automatic && controller.current) return;
    clearTimeout(timer.current);
    controller.current?.abort();
    const request = new AbortController();
    controller.current = request;
    const ticket = ++generation.current;
    if (hosted) {
      try {
        await useStore.getState().refreshPendingApprovals({ queues: ['skill'], signal: request.signal });
      } finally {
        if (controller.current === request) controller.current = null;
      }
      return;
    }
    if (!automatic) poll.current = { failures: 0, failedAt: null, nextAt: null };
    const startedAt = Date.now();
    const previous = localRef.current;
    setLocal(loadingResource(previous, 'skill'));
    const outcome = await requestResource('/api/skill-requests?status=pending', previous,
      (value): value is ApprovalPayload => isApprovalPayload('skill', value),
      value => value.requests.length === 0, request.signal, doFetch);
    if (!outcome || request.signal.aborted || ticket !== generation.current || !mounted.current) return;
    if (outcome.status === 'ready' || outcome.status === 'empty') {
      const reported = new Set(outcome.data!.requests.map(row => row.id));
      for (const id of decidedIds.current) if (!reported.has(id)) decidedIds.current.delete(id);
    }
    const result = { ...outcome, data: outcome.data === null ? null : {
      requests: outcome.data.requests.filter(row => !decidedIds.current.has(row.id)),
    } };
    localRef.current = result;
    setLocal(result);
    controller.current = null;
    poll.current = nextResourcePoll(poll.current, outcome.status, startedAt);
    if (poll.current.nextAt !== null) {
      timer.current = setTimeout(() => { void load(true); }, Math.max(0, poll.current.nextAt - Date.now()));
    }
  }, [doFetch, hosted]);

  useEffect(() => {
    mounted.current = true;
    if (!hosted) void load();
    return () => {
      mounted.current = false;
      generation.current += 1;
      clearTimeout(timer.current);
      controller.current?.abort();
      controller.current = null;
    };
  }, [load, hosted]);

  const onDecide = useCallback(async (id: string, approve: boolean, reason: string) => {
    const resp = await doFetch(`/api/skill-requests/${id}/decide`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ approve, reason }),
    });
    if (!resp.ok) {
      throw new Error(`decision failed (${resp.status})`);
    }
    decidedIds.current.add(id);
    const previous = localRef.current;
    localRef.current = { ...previous, data: previous.data === null ? null : {
      requests: previous.data.requests.filter(row => row.id !== id),
    } };
    if (mounted.current) setLocal(localRef.current);
    onDecided?.({ queue: 'skill', id });
  }, [doFetch, onDecided]);

  const resource = hosted ? shared : local;
  const requests = resource.data?.requests.filter(isSkillRequestView) ?? [];

  return (
    <div data-testid="skill-request-panel" style={{ padding: '8px 0' }}>
      <div style={{
        fontSize: 10, textTransform: 'uppercase', letterSpacing: 1,
        color: ACTIVE_AMBER, fontWeight: 700, marginBottom: 6, padding: '0 2px',
      }}>
        Skill Requests
        <button ref={refreshButton} type="button" aria-label="Refresh skill requests" title="Refresh skill requests"
          onClick={() => { void load(); }} data-hxi-focus=""
          style={{ background: 'none', border: 'none', color: ACTIVE_AMBER, cursor: 'pointer', marginLeft: 8 }}>
          <ApprovalRefreshGlyph />
        </button>
      </div>
      <div role="status" aria-label="Skill requests status" style={{ fontSize: 11, color: DIM, marginBottom: 6 }}>
        {resource.status === 'empty' ? 'No skill requests pending.' : resourceMessage(resource.status)}
        {(resource.stale || resource.refreshing) && ' Showing last-known skill requests; current count unknown.'}
        {resource.observedAt !== null && (resource.stale || resource.refreshing)
          && ` Last successful observation: ${new Date(resource.observedAt).toLocaleTimeString()}.`}
      </div>
      {requests.map(req => (
        <RequestCard key={req.id} req={req} onDecide={onDecide} refreshButton={refreshButton} />
      ))}
    </div>
  );
}
