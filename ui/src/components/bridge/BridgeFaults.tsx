import { useLayoutEffect, useRef, useState } from 'react';
import { ChevronDown, ChevronRight } from '../icons/Glyphs';
import { ApprovalRefreshGlyph } from '../skill/SkillRequestPanel';
import { resourceMessage } from '../../utils/resourceState';
import {
  FAULT_REASON_MAX, type FaultDetail, type FaultOrder, type FaultReports, type FaultResolutionOutcome,
  type FaultResolutionStatus, type FaultSummary,
} from '../../hooks/useFaultReports';
import { Button } from '../ui/Button';
import { Disclosure } from '../ui/Disclosure';
import { Field } from '../ui/Field';
import { IconButton } from '../ui/IconButton';
import { Textarea } from '../ui/Textarea';

const BUTTON: React.CSSProperties = {
  border: '1px solid rgba(255,255,255,0.15)',
  borderRadius: 3, padding: '6px 8px', color: '#c8cee0',
  cursor: 'pointer', overflowWrap: 'anywhere',
};
const EVIDENCE: React.CSSProperties = {
  whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', margin: '4px 0 10px',
  font: 'inherit', lineHeight: 1.5,
};

function IssueLink({ fault }: { fault: FaultSummary }): React.ReactNode {
  if (!fault.issue_lookup_available) return <span>Issue link lookup unavailable.</span>;
  if (!fault.issue) return <span>No confirmed issue link.</span>;
  return <a data-hxi-focus="" href={fault.issue.url} target="_blank" rel="noopener noreferrer"
    style={{ color: '#80b8e0', overflowWrap: 'anywhere' }}>
    Issue {fault.issue.repository}#{fault.issue.number}
  </a>;
}

function Detail({ fault }: { fault: FaultDetail }): React.ReactNode {
  return <>
    <dl style={{ margin: '8px 0', overflowWrap: 'anywhere' }}>
      <dt>Tool</dt><dd style={EVIDENCE}>{fault.tool_id || 'Not recorded'}</dd>
      <dt>Status</dt><dd style={EVIDENCE}>{fault.status}</dd>
      <dt>Recorded occurrences</dt><dd style={EVIDENCE}>{fault.occurrences}</dd>
      <dt>Recorded agent</dt><dd style={EVIDENCE}>{fault.recorded_agent_id || 'Not recorded'}</dd>
      <dt>Thread</dt><dd style={EVIDENCE}>{fault.thread_id || 'Not recorded'}</dd>
      <dt>Work item</dt><dd style={EVIDENCE}>{fault.work_item_id || 'Not recorded'}</dd>
      {fault.observed_as && <><dt>Observed as</dt><dd style={EVIDENCE}>{fault.observed_as}</dd></>}
      <dt>Fault ID</dt><dd style={EVIDENCE}>{fault.id}</dd>
      <dt>Signature</dt><dd style={EVIDENCE}>{fault.signature}</dd>
    </dl>
    <strong>Error evidence</strong><pre style={EVIDENCE}>{fault.error_text || 'Not recorded'}</pre>
    <strong>Attempted operation</strong><pre style={EVIDENCE}>{fault.attempted || 'Not recorded'}</pre>
    <strong>Stored trace sample</strong><pre style={EVIDENCE}>{fault.trace_summary}</pre>
    <p style={EVIDENCE}>
      The recorded agent and stored trace sample may describe different occurrences,
      not every occurrence. Stored evidence may already be bounded.
    </p>
    {fault.clipped_fields.length > 0 && <p style={EVIDENCE}>
      Additional display clipping: {fault.clipped_fields.join(', ')}.
    </p>}
  </>;
}

const REASON_DESCRIPTION = 'Required, up to 500 characters. Dismiss it if it was not a fault; mark it repaired if the cause is fixed. '
  + 'Either way it leaves this list, its record and evidence are kept, and a new occurrence opens a new fault.';
const TOKEN_REQUIRED = 'Closing a fault is a Captain order: set a crew-scope token first (the same token that stops an agent), then open the HXI with it.';
const REASON_FIELD: React.CSSProperties = {
  width: '100%', background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.1)',
  borderRadius: 4, padding: '4px 8px', color: '#c8cee0', font: 'inherit', resize: 'vertical',
};

/** BF-1010: the route's refusal in the Captain's words (codes: `routers/faults.py:142`, `:153`, `:357`; `routers/auth.py:53`, `:68`, `:72`). */
function refusalText(status: number | null, code: string | null): string {
  if (status === null) return 'Could not reach the vessel. Refresh the list to see whether the order took effect.';
  if (status === 403 && code === 'fault_resolution_requires_crew_scope_token') return TOKEN_REQUIRED;
  if (status === 403 && code === 'crew_scope_token_unavailable') return 'The crew-scope token cannot be read on the vessel, so no fault can be closed.';
  if (status === 401) return "The token in this page's address was refused.";
  if (status === 422) return 'The vessel refused the reason.';
  if (status === 503 && code === 'fault_resolution_not_written') return 'The order was not written, so the fault is still open. Try again.';
  if (status === 503) return 'The fault store is unavailable. Refresh the list before trying again.';
  return `The vessel refused: ${code ?? status}.`;
}

/** BF-1010 round 1: the row's result line, from the order the hook kept (a closing outcome's words go to the list's notice). */
function resultText(outcome: FaultResolutionOutcome | null | undefined): string {
  if (outcome?.kind === 'unconfirmed') return "The vessel's answer was not understood. Updating the list.";
  if (outcome?.kind === 'refused') return refusalText(outcome.status, outcome.code);
  return '';
}

// BF-1010 (#1896): the Captain's order on one open fault. The typed reason is the deliberate step: nothing is deleted.
// In flight both buttons are `pending` (focusable, never natively disabled, AD-1202 1b) and the reason is read-only.
// The order lives in the hook (`given`), so controls that remount in flight come back pending with the reason sent.
function FaultActions({ fault, given, resolve, onClosed }: {
  fault: FaultSummary; given: FaultOrder | undefined; resolve: FaultReports['resolve'];
  onClosed: (id: string, notice: string) => void;
}): React.ReactNode {
  const [reason, setReason] = useState(() => given?.reason ?? '');
  const [error, setError] = useState('');
  const sending = given?.outcome === null;
  const field = useRef<HTMLTextAreaElement>(null);
  const order = async (status: FaultResolutionStatus): Promise<void> => {
    const text = reason.trim();
    if (!text) {
      setError('Enter a reason.');
      field.current?.focus();
      return;
    }
    const outcome = await resolve(fault.id, status, text);
    if (outcome.kind === 'resolved') {
      onClosed(fault.id, `${outcome.status === 'dismissed' ? 'Fault dismissed' : 'Fault marked repaired'}: ${fault.summary}. Updating the list.`);
    } else if (outcome.kind === 'not_open') {
      onClosed(fault.id, `That fault was already closed: ${fault.summary}. Updating the list.`);
    }
  };
  return <div role="group" aria-label="Close this fault"
    style={{ display: 'flex', flexDirection: 'column', gap: 6, margin: '8px 0 10px' }}>
    <Field label="Reason for closing this fault" description={REASON_DESCRIPTION} error={error || undefined}>
      {control => <Textarea {...control} ref={field} rows={2} maxLength={FAULT_REASON_MAX} aria-required={true}
        readOnly={sending} value={reason} onChange={event => { setReason(event.target.value); setError(''); }}
        style={REASON_FIELD} />}
    </Field>
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
      <Button pending={sending} onClick={() => { void order('dismissed'); }} style={BUTTON}>Dismiss: not a fault</Button>
      <Button pending={sending} onClick={() => { void order('repaired'); }} style={BUTTON}>Mark repaired</Button>
    </div>
    <p role="status" aria-label="Fault order result" style={{ margin: 0, overflowWrap: 'anywhere' }}>{resultText(given?.outcome)}</p>
  </div>;
}

export function BridgeFaults({ reports, fallbackFocus }: { reports: FaultReports; fallbackFocus: () => void }): React.ReactNode {
  const { resource, detail, selectedId } = reports;
  const known = resource.status === 'ready' || resource.status === 'empty';
  const page = resource.data;
  const detailKnown = detail.status === 'ready';
  const root = useRef<HTMLDivElement>(null);
  const refreshButton = useRef<HTMLButtonElement>(null);
  const total = useRef(0);
  useLayoutEffect(() => { total.current = page?.total ?? 0; });
  // BF-1010: the closed fault leaves the list at the re-read the order started. If focus is still in that fault's row,
  // or was lost, it goes to the next fault, else the previous, else Refresh while faults remain on other pages, else the
  // Bridge heading: with none left the Faults section unmounts (`BridgePanel.tsx:532`). If the Captain moved on while
  // the order was in flight, his focus stays where he put it. Round 2: the hook calls this step only while this list is
  // mounted (an order outlives a collapsed Faults section, whose body unmounts, `BridgePanel.tsx:127`) and holds the notice.
  const closed = (id: string): void => {
    const rows = [...(root.current?.querySelectorAll<HTMLElement>('article[data-fault-id]') ?? [])];
    const index = rows.findIndex(row => row.dataset.faultId === id);
    const active = document.activeElement;
    const movedOn = active !== document.body && !rows[index]?.contains(active);
    if (!movedOn) {
      const neighbour = index === -1 ? rows[0] : (rows[index + 1] ?? rows[index - 1]);
      const target = neighbour?.querySelector<HTMLButtonElement>('button[aria-expanded]')
        ?? (total.current > 1 ? refreshButton.current : null);
      if (target) target.focus(); else fallbackFocus();
    }
  };
  useLayoutEffect(() => reports.receiveClosed(closed));
  return <div data-testid="bridge-faults" ref={root} style={{ fontSize: 11, color: '#c8cee0', minWidth: 0 }}>
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '6px 0' }}>
      <div role="status" aria-label="Fault reports status" style={{ flex: 1, overflowWrap: 'anywhere' }}>
        {known ? `${page?.total ?? 0} current fault records.` : `${resourceMessage(resource.status)} Current count unknown.`}
        {!known && page && ` Last-known record total: ${page.total}. Stale.`}
        {resource.refreshing && ' Refreshing.'}
        {reports.paused && ' Automatic refresh paused.'}
      </div>
      <IconButton label="Refresh fault reports" title="Refresh fault reports"
        onClick={reports.refresh} ref={refreshButton} style={BUTTON}>
        <ApprovalRefreshGlyph />
      </IconButton>
    </div>
    <p role="status" aria-label="Fault order status" style={{ margin: 0, overflowWrap: 'anywhere' }}>{reports.closedNotice}</p>
    {page?.faults.map(row => {
      const expanded = row.id === selectedId;
      const evidence = expanded && detail.data?.fault.id === row.id ? detail.data.fault : null;
      // Expanded linkage follows its own refreshed receipt, not a stale list row.
      const linked = evidence ?? row;
      return <article key={row.id} data-fault-id={row.id}
        style={{ borderTop: '1px solid rgba(255,255,255,0.08)', padding: '8px 0', minWidth: 0 }}>
        <Disclosure expanded={expanded} onToggle={() => reports.select(row.id)}
          controls={`fault-detail-${row.id}`}
          style={{ ...BUTTON, display: 'flex', gap: 6, alignItems: 'baseline', width: '100%' }}>
          <span aria-hidden="true">{expanded ? <ChevronDown size={10} /> : <ChevronRight size={10} />}</span>
          <span>{row.summary}</span>
        </Disclosure>
        <div style={{ padding: '6px 8px', overflowWrap: 'anywhere' }}>
          {expanded && evidence && !detailKnown && <span>Last-known link: </span>}
          <IssueLink fault={linked} />
        </div>
        {expanded && <div id={`fault-detail-${row.id}`} role="region" aria-label="Fault evidence"
          style={{ padding: '0 8px', minWidth: 0 }}>
          {!detailKnown && <p role="status" aria-label="Fault detail status">
            {resourceMessage(detail.status)} {evidence ? 'Last-known evidence. Stale.' : 'Evidence not loaded.'}
            {reports.detailPaused && ' Automatic refresh paused.'}
          </p>}
          {detail.refreshing && <p role="status">Refreshing stored evidence.</p>}
          {evidence && <Detail fault={evidence} />}
          {evidence && <FaultActions fault={row} given={reports.orders.get(row.id)} resolve={reports.resolve} onClosed={reports.announceClosed} />}
        </div>}
      </article>;
    })}
    {page && page.total > 0 && <nav aria-label="Fault pages"
      style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8, padding: '8px 0' }}>
      <Button onClick={reports.previousPage}
        disabled={!known || page.offset === 0} style={BUTTON}>Previous faults</Button>
      <span>{page.faults.length > 0
        ? `${page.offset + 1}–${page.offset + page.faults.length} of ${page.total}`
        : `Page no longer populated; locating ${page.total} current records.`}</span>
      <Button onClick={reports.nextPage}
        disabled={!known || page.offset + page.limit >= page.total} style={BUTTON}>Next faults</Button>
    </nav>}
  </div>;
}
