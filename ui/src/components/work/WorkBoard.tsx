/* Crew Scrumban Board — full-page workforce view (AD-497) */

import { useState, useEffect, useCallback, useMemo, DragEvent } from 'react';
import { useStore } from '../../store/useStore';
import { navigate } from '../../navigation/navigate';
import { TOP_BAND_BOTTOM } from '../shell/topBand';
import type { WorkItemView, WorkItemTemplateView, ValueProvenanceView } from '../../store/types';
import {
  WORK_ITEM_BUCKETS, WORK_ITEM_BUCKET_CAPS, bucketKey, isScaffoldWorkItem, useWorkItemInterest,
  useWorkItemScopes, workItemCacheState, type WorkItemBucket, type WorkItemCacheState,
} from '../../store/workItemReconciliation';
import { summarizeWorkItems, workItemOrigin } from '../../store/workItemSummary';
import { workItemChangeNote, workItemCreateNote } from '../../store/workTabForms';
import { ChevronDown, ChevronRight, ChevronUp, Warning, Close } from '../icons/Glyphs';
import { OwnedStepsPanel, OwnedStepsRecoveryPanel } from '../workspace/TodosList';
import {
  OwnedStepsApiError,
  fetchOwnedSteps,
  type ManagedOwnedStepsView,
} from '../workspace/ownedStepsApi';
import { countCompletedWorkItemSteps, isWorkItemStepComplete } from '../../utils/workItemSteps';

// ── Column config ──────────────────────────────────────────────────
type ColKey = 'backlog' | 'ready' | 'in_progress' | 'review' | 'done';

interface ColConfig {
  key: ColKey;
  label: string;
  statuses: string[];
  targetStatus: string;   // status to set on drop
  wipLimit: number | null; // null = no limit
}

const COLUMNS: ColConfig[] = [
  { key: 'backlog',     label: 'BACKLOG',     statuses: ['draft', 'open'], targetStatus: 'open',        wipLimit: null },
  { key: 'ready',       label: 'READY',       statuses: ['scheduled'],     targetStatus: 'scheduled',   wipLimit: null },
  { key: 'in_progress', label: 'IN PROGRESS', statuses: ['in_progress'],   targetStatus: 'in_progress', wipLimit: 10 },
  { key: 'review',      label: 'REVIEW',      statuses: ['review'],        targetStatus: 'review',      wipLimit: 5 },
  { key: 'done',        label: 'DONE',        statuses: ['done'],          targetStatus: 'done',        wipLimit: null },
];

// Issue #1375: every other status, known or not, renders in the Blocked/Failed row.
const COLUMN_STATUSES = new Set(COLUMNS.flatMap(col => col.statuses));

// The order list reads serve: priority, then newest created, then id.
function byBoardOrder(a: WorkItemView, b: WorkItemView): number {
  return a.priority - b.priority || b.created_at - a.created_at || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
}

// Done shows the items updated last, not the ones the done bucket happened to serve first.
function latestDone(items: readonly WorkItemView[]): WorkItemView[] {
  return [...items]
    .sort((a, b) => b.updated_at - a.updated_at || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0))
    .slice(0, WORK_ITEM_BUCKET_CAPS.done);
}

function columnsOf(items: readonly WorkItemView[]): { columns: Record<ColKey, WorkItemView[]>; doneTotal: number } {
  const columns: Record<ColKey, WorkItemView[]> = { backlog: [], ready: [], in_progress: [], review: [], done: [] };
  for (const item of items) {
    const col = COLUMNS.find(candidate => candidate.statuses.includes(item.status));
    if (col) columns[col.key].push(item);
  }
  const doneTotal = columns.done.length;
  for (const col of COLUMNS) {
    columns[col.key] = col.key === 'done' ? latestDone(columns.done) : columns[col.key].sort(byBoardOrder);
  }
  return { columns, doneTotal };
}

const BOARD_STATE_TEXT: Partial<Record<WorkItemCacheState | 'empty', string>> = {
  loading: 'Loading work items\u2026',
  empty: 'No work items.',
  unavailable: 'Work items are unavailable.',
  unauthorized: 'Access to work items was denied.',
  stale: 'Showing last known work items; they may be out of date.',
};

// Top padding so the board header clears the fixed ViewSwitcher tab bar (top:12 + button height).
const TAB_BAR_CLEARANCE = TOP_BAND_BOTTOM;
// Minimum draggable column width.
const MIN_COL_WIDTH = 140;

const PRIORITY_COLORS: Record<number, string> = {
  1: '#d05050', 2: '#e08040', 3: '#d0b050', 4: '#5090d0', 5: '#888',
};

const WORK_TYPE_COLORS: Record<string, string> = {
  card: '#8888a0', task: '#5090d0', work_order: '#9070c0', duty: '#50b0a0', incident: '#d05050',
};

type SwimLane = 'none' | 'department' | 'priority' | 'agent';

function formatTokens(n: number): string {
  if (n >= 1000) return `${(n / 1000).toFixed(n >= 10000 ? 0 : 1)}K`;
  return `${n}`;
}

const shortTitle = (title: string): string => (title.length > 30 ? title.slice(0, 30) + '\u2026' : title);

function relTime(ts: number): string {
  const diff = ts - Date.now() / 1000;
  const abs = Math.abs(diff);
  if (abs < 3600) return `${Math.round(abs / 60)}m`;
  if (abs < 86400) return `${Math.round(abs / 3600)}h`;
  return `${Math.round(abs / 86400)}d`;
}

function isBoundedId(value: unknown): value is string {
  return typeof value === 'string' && value.length > 0 && value.length <= 128;
}

// Issue #1375: a promoted DM turn's conversation, opened in its agent's profile.
function originConversation(item: WorkItemView): { hostId: string; threadId: string } | null {
  const { thread_id: threadId, agent_id: agentId } = item.metadata;
  const hostId = isBoundedId(agentId) ? agentId : item.assigned_to;
  return isBoundedId(threadId) && isBoundedId(hostId) ? { hostId, threadId } : null;
}

// Issue #1375: presentation only; a continuation is never filtered, hidden or given authority by it.
function ContinuationBadge() {
  return (
    <span style={{
      display: 'inline-block', fontSize: 9, padding: '0 4px', borderRadius: 2,
      background: '#b080d020', color: '#b080d0',
    }}>continuation</span>
  );
}

// ── Work Card ──────────────────────────────────────────────────────
const VALUE_BANDS = ['minor', 'moderate', 'significant', 'critical'] as const;
const STAKES_LEVELS = ['low', 'moderate', 'high', 'severe'] as const;

function valueConfirmed(provenance: ValueProvenanceView | null | undefined): boolean {
  return !!provenance && provenance.confirmation_kind !== null;
}

function describeValueProvenance(provenance: ValueProvenanceView | null | undefined): string {
  if (!provenance) return '';
  const parts = [`proposed by ${provenance.source_id}`];
  if (provenance.inherited_template_id) parts.push(`from template ${provenance.inherited_template_id}`);
  parts.push(provenance.confirmation_kind
    ? `confirmed by ${provenance.confirmed_by ?? 'unknown'} (${provenance.confirmation_kind})`
    : 'unconfirmed');
  return parts.join(', ');
}

function WorkCard({ item, assigneeLabel, onDragStart, onOpen }: {
  item: WorkItemView;
  assigneeLabel: string | null;
  onDragStart: (e: DragEvent, id: string) => void;
  onOpen: (item: WorkItemView) => void;
}) {
  const stepsComplete = countCompletedWorkItemSteps(item.steps);
  const overdue = item.due_at && item.due_at < Date.now() / 1000;

  return (
    <div
      draggable
      onDragStart={e => onDragStart(e, item.id)}
      onClick={() => onOpen(item)}
      role="button"
      tabIndex={0}
      onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onOpen(item); } }}
      style={{
        padding: '7px 9px', marginBottom: 4, borderRadius: 5, cursor: 'pointer',
        background: 'rgba(255,255,255,0.04)',
        border: '1px solid rgba(255,255,255,0.07)',
        fontSize: 11, transition: 'opacity 0.15s',
      }}
    >
      {/* Title row */}
      <div style={{ display: 'flex', alignItems: 'flex-start', gap: 4, marginBottom: 3 }}>
        <span style={{
          width: 7, height: 7, borderRadius: '50%', flexShrink: 0, marginTop: 2,
          background: PRIORITY_COLORS[item.priority] || '#888', display: 'inline-block',
        }} />
        <span style={{ fontWeight: 600, color: '#c8d0e0', lineHeight: 1.25, overflow: 'hidden', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical' }}>
          {item.title}
        </span>
      </div>

      {/* Meta row */}
      <div style={{ display: 'flex', gap: 5, alignItems: 'center', flexWrap: 'wrap' }}>
        <span style={{
          fontSize: 9, padding: '0 4px', borderRadius: 2,
          background: `${(WORK_TYPE_COLORS[item.work_type] || '#888')}20`,
          color: WORK_TYPE_COLORS[item.work_type] || '#888',
        }}>{item.work_type}</span>
        {workItemOrigin(item) === 'continuation' && <ContinuationBadge />}
        {item.value_band && (
          <span data-testid="work-card-value-band" style={{ fontSize: 9, color: valueConfirmed(item.value_band_provenance) ? '#c0a060' : '#777' }}>
            value {item.value_band}{valueConfirmed(item.value_band_provenance) ? '' : ' (unconfirmed)'}
          </span>
        )}
        {item.stakes && (
          <span data-testid="work-card-stakes" style={{ fontSize: 9, color: valueConfirmed(item.stakes_provenance) ? '#c0a060' : '#777' }}>
            stakes {item.stakes}{valueConfirmed(item.stakes_provenance) ? '' : ' (unconfirmed)'}
          </span>
        )}
        {assigneeLabel ? (
          <span style={{ fontSize: 9, color: '#8888a0', display: 'flex', alignItems: 'center', gap: 2 }}>
            <span style={{ width: 5, height: 5, borderRadius: '50%', background: '#50b0a0', display: 'inline-block' }} />
            {assigneeLabel}
          </span>
        ) : (
          <span style={{ fontSize: 9, color: '#555' }}>Unassigned</span>
        )}
        {item.estimated_tokens > 0 && (
          <span style={{ fontSize: 9, color: '#666' }}>{formatTokens(item.estimated_tokens)} &#8859;</span>
        )}
        {item.due_at && (
          <span style={{ fontSize: 9, color: overdue ? '#d05050' : '#8888a0' }}>
            {overdue ? 'overdue ' : 'in '}{relTime(item.due_at)}
          </span>
        )}
      </div>

      {/* Tags */}
      {item.tags.length > 0 && (
        <div style={{ display: 'flex', gap: 3, marginTop: 3, flexWrap: 'wrap' }}>
          {item.tags.slice(0, 3).map(t => (
            <span key={t} style={{ fontSize: 8, padding: '0 3px', borderRadius: 2, background: 'rgba(255,255,255,0.06)', color: '#777' }}>{t}</span>
          ))}
          {item.tags.length > 3 && <span style={{ fontSize: 8, color: '#555' }}>+{item.tags.length - 3}</span>}
        </div>
      )}

      {/* Step progress bar */}
      {item.steps.length > 0 && (
        <div style={{ height: 2, borderRadius: 1, background: 'rgba(255,255,255,0.06)', marginTop: 4, overflow: 'hidden' }}>
          <div style={{
            height: '100%', width: `${(stepsComplete / item.steps.length) * 100}%`,
            background: '#50b0a0', borderRadius: 1, transition: 'width 0.3s ease',
          }} />
        </div>
      )}
    </div>
  );
}

// ── Main Board ─────────────────────────────────────────────────────
export default function WorkBoard() {
  const workItems = useStore(s => s.workItems);
  const bookableResources = useStore(s => s.bookableResources);
  const agents = useStore(s => s.agents);
  const workTemplates = useStore(s => s.workTemplates);
  const moveWorkItem = useStore(s => s.moveWorkItem);
  const createWorkItem = useStore(s => s.createWorkItem);
  const confirmValueContext = useStore(s => s.confirmWorkItemValueContext);
  const createFromTemplate = useStore(s => s.createFromTemplate);
  const fetchWorkTemplates = useStore(s => s.fetchWorkTemplates);

  const [dragId, setDragId] = useState<string | null>(null);
  const [dropTarget, setDropTarget] = useState<ColKey | null>(null);
  const [swimLane, setSwimLane] = useState<SwimLane>('none');
  const [showFilters, setShowFilters] = useState(false);
  const [filterDepts, setFilterDepts] = useState<Set<string>>(new Set());
  const [filterAgents, setFilterAgents] = useState<Set<string>>(new Set());
  const [filterPriorities, setFilterPriorities] = useState<Set<number>>(new Set());
  const [filterTypes, setFilterTypes] = useState<Set<string>>(new Set());
  const [showQuickCreate, setShowQuickCreate] = useState(false);
  const [quickTitle, setQuickTitle] = useState('');
  const [quickPriority, setQuickPriority] = useState(3);
  const [wipWarning, setWipWarning] = useState<string | null>(null);
  // BF-1146 (#2034 F308): the moves that the vessel did not confirm, in the order their answers came. A new drop clears them.
  const [moveNotes, setMoveNotes] = useState<string[]>([]);
  const [showBlocked, setShowBlocked] = useState(false);
  const [quickWorkType, setQuickWorkType] = useState('card');
  const [quickValueBand, setQuickValueBand] = useState('');
  const [quickStakes, setQuickStakes] = useState('');
  const [confirmError, setConfirmError] = useState('');
  const [showTemplatePicker, setShowTemplatePicker] = useState(false);
  const [selectedTemplate, setSelectedTemplate] = useState<WorkItemTemplateView | null>(null);
  const [templateVars, setTemplateVars] = useState<Record<string, string>>({});
  // BF-1147 (#2034 F306): for each create form, whether its create is running and why its last one was not confirmed.
  const [quickSending, setQuickSending] = useState(false);
  const [quickNote, setQuickNote] = useState<string | null>(null);
  const [templateSending, setTemplateSending] = useState(false);
  const [templateNote, setTemplateNote] = useState<string | null>(null);
  // Per-column widths (null = flex/auto). Drag a column's right edge to resize.
  const [colWidths, setColWidths] = useState<Record<ColKey, number | null>>({
    backlog: null, ready: null, in_progress: null, review: null, done: null,
  });

  // Issue #1375: the Board's population is the reconciled cache, loaded while the Board is mounted.
  useWorkItemInterest();
  const scopes = useWorkItemScopes();
  const cacheState = workItemCacheState(scopes);
  useEffect(() => {
    // BF-1208 (#2034 F412): also while a list is held. The next snapshot clears that list, and its own read can fail.
    void fetchWorkTemplates();
  }, []);

  // 401/403 drops the content (I5); scaffold rows are UI bindings, not work (I6).
  const allItems = useMemo(
    () => (cacheState === 'unauthorized' ? [] : (workItems ?? []).filter(item => !isScaffoldWorkItem(item))),
    [workItems, cacheState],
  );
  const boardState: WorkItemCacheState | 'empty' = cacheState === 'ready' && allItems.length === 0
    ? 'empty' : cacheState;
  const truncatedColumns = useMemo(() => new Set(COLUMNS
    .filter(col => WORK_ITEM_BUCKETS.some(bucket => (
      col.statuses.includes(bucket) && scopes.get(bucketKey(bucket))?.truncated === true
    )))
    .map(col => col.key)), [scopes]);

  const resources = bookableResources ?? [];

  // BF-332: resolve an assignee's display info, falling back to the agent
  // registry when no bookable resource matches. The bookable-resource registry
  // can be empty (e.g. before crew commissioning completes), but the agent map
  // is populated independently — so the board should still show the callsign
  // rather than "Unassigned".
  const resolveAssignee = useCallback((assignedTo: string | null | undefined): { label: string; department: string } | null => {
    if (!assignedTo) return null;
    const res = resources.find(r => r.resource_id === assignedTo);
    if (res) return { label: res.callsign || res.agent_type, department: res.department };
    const agent = agents.get(assignedTo);
    if (agent) return { label: agent.callsign || agent.agentType, department: '' };
    return null;
  }, [resources, agents]);

  // BF-332: work item shown in the detail modal; #1375: by ID, so it shows the cached record.
  const [detailItemId, setDetailItemId] = useState<string | null>(null);
  const detailItem = useMemo(
    () => (detailItemId === null ? null : allItems.find(item => item.id === detailItemId) ?? null),
    [allItems, detailItemId],
  );
  const detailConversation = detailItem === null ? null : originConversation(detailItem);
  const [detailOwnedView, setDetailOwnedView] = useState<ManagedOwnedStepsView | null>(null);
  const [ownershipError, setOwnershipError] = useState('');
  const [ownershipActions, setOwnershipActions] = useState<string[]>([]);

  const refreshOwnedDetail = useCallback(async (
    item: WorkItemView,
    cursor: string | null = null,
  ): Promise<void> => {
    const ownership = await fetchOwnedSteps(item.id, cursor === null ? {} : { cursor });
    if (ownership.mode === 'unmanaged') {
      throw new OwnedStepsApiError(
        409,
        'owned_steps_classification_changed',
        'This work item is no longer managed. Close and reopen its details.',
      );
    }
    setDetailOwnedView(ownership);
  }, []);

  const openDetail = useCallback(async (item: WorkItemView): Promise<void> => {
    setOwnershipError('');
    setConfirmError('');
    setOwnershipActions([]);
    setDetailOwnedView(null);
    try {
      const ownership = await fetchOwnedSteps(item.id);
      if (ownership.mode !== 'unmanaged') setDetailOwnedView(ownership);
      setDetailItemId(item.id);
    } catch (error) {
      setDetailItemId(item.id);
      setOwnershipError(error instanceof OwnedStepsApiError
        ? error.feedback
        : 'Step ownership could not be determined. Generic actions are blocked.');
      setOwnershipActions(error instanceof OwnedStepsApiError ? error.actions : []);
    }
  }, []);
  const filtered = useMemo(() => {
    return allItems.filter(item => {
      if (filterPriorities.size > 0 && !filterPriorities.has(item.priority)) return false;
      if (filterTypes.size > 0 && !filterTypes.has(item.work_type)) return false;
      if (filterAgents.size > 0 && (!item.assigned_to || !filterAgents.has(item.assigned_to))) return false;
      if (filterDepts.size > 0) {
        const assignee = resolveAssignee(item.assigned_to);
        if (!assignee || !filterDepts.has(assignee.department)) return false;
      }
      return true;
    });
  }, [allItems, filterPriorities, filterTypes, filterAgents, filterDepts, resolveAssignee]);

  const blockedItems = filtered.filter(i => !COLUMN_STATUSES.has(i.status)).sort(byBoardOrder);
  // Issue #1375 M5: the one counter selector, over the items the Board shows.
  const summary = useMemo(() => summarizeWorkItems(filtered, scopes), [filtered, scopes]);
  const lowerBound = (status: WorkItemBucket): string => (summary.truncatedStatuses.has(status) ? '+' : '');

  // Items per column
  const { columns: colItems, doneTotal } = useMemo(() => columnsOf(filtered), [filtered]);

  // Swim lane grouping
  const lanes = useMemo(() => {
    if (swimLane === 'none') return [{ key: '__all', label: '', items: filtered }];
    const groups = new Map<string, WorkItemView[]>();
    for (const item of filtered) {
      let key = '';
      if (swimLane === 'department') {
        const assignee = resolveAssignee(item.assigned_to);
        key = assignee?.department || 'Unassigned';
      } else if (swimLane === 'priority') {
        key = `P${item.priority}`;
      } else if (swimLane === 'agent') {
        const assignee = resolveAssignee(item.assigned_to);
        key = assignee?.label || 'Unassigned';
      }
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key)!.push(item);
    }
    return Array.from(groups.entries())
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([key, items]) => ({ key, label: key, items }));
  }, [filtered, swimLane, resolveAssignee]);

  // Unique departments and agents for filters
  const departments = useMemo(() => [...new Set(resources.map(r => r.department).filter(Boolean))].sort(), [resources]);
  const agentList = useMemo(() => resources.filter(r => r.active && r.display_on_board), [resources]);
  const workTypes = useMemo(() => [...new Set(allItems.map(i => i.work_type))].sort(), [allItems]);

  // Drag handlers
  const handleDragStart = useCallback((e: DragEvent, id: string) => {
    e.dataTransfer.setData('text/plain', id);
    setDragId(id);
  }, []);

  const handleDragOver = useCallback((e: DragEvent, col: ColKey) => {
    e.preventDefault();
    setDropTarget(col);
  }, []);

  const handleDrop = useCallback(async (e: DragEvent, col: ColConfig) => {
    e.preventDefault();
    setDropTarget(null);
    const itemId = e.dataTransfer.getData('text/plain');
    if (!itemId) return;
    setDragId(null);

    // WIP warning (soft limit)
    if (col.wipLimit && colItems[col.key].length >= col.wipLimit) {
      setWipWarning(`${col.label} is at WIP limit (${col.wipLimit})`);
      setTimeout(() => setWipWarning(null), 3000);
    }

    const item = allItems.find(candidate => candidate.id === itemId);
    if (!item) return;
    // BF-1146: the card has this status already, so the drop asks for no change.
    if (item.status === col.targetStatus) return;
    setMoveNotes([]);
    try {
      const ownership = await fetchOwnedSteps(itemId);
      if (ownership.mode !== 'unmanaged') {
        setDetailItemId(item.id);
        setDetailOwnedView(ownership);
        setOwnershipError('Managed work uses owned controls; the generic board transition was not sent.');
        setOwnershipActions([]);
        return;
      }
      const outcome = await moveWorkItem(itemId, col.targetStatus);
      if (outcome.ok) return;
      const note = workItemChangeNote(`the move of "${shortTitle(item.title)}" to ${col.label}`, outcome);
      setMoveNotes(notes => [...notes, note]);
    } catch (error) {
      setDetailItemId(item.id);
      setDetailOwnedView(null);
      setOwnershipError(error instanceof OwnedStepsApiError
        ? error.feedback
        : 'Step ownership could not be determined. The board transition was blocked.');
      setOwnershipActions(error instanceof OwnedStepsApiError ? error.actions : []);
    }
  }, [moveWorkItem, colItems, allItems]);

  // A card that moved to another column during the drag was drawn anew, so its `dragend` may not reach the board; the drop clears.
  const handleDragEnd = useCallback(() => {
    setDragId(null);
    setDropTarget(null);
  }, []);

  // Column resize: drag the divider on a column's right edge.
  const startResize = useCallback((col: ColKey, e: React.PointerEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    const startX = e.clientX;
    const colEl = (e.currentTarget.parentElement as HTMLElement | null);
    const startW = colEl?.getBoundingClientRect().width ?? 200;
    const onMove = (ev: PointerEvent) => {
      const next = Math.max(MIN_COL_WIDTH, startW + (ev.clientX - startX));
      setColWidths(prev => ({ ...prev, [col]: next }));
    };
    const onUp = () => {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
    };
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
  }, []);

  // Quick create
  const handleQuickCreate = useCallback(async () => {
    if (!quickTitle.trim() || quickSending) return;
    setQuickSending(true);
    setQuickNote(null); // a press that sends takes the last line down
    const outcome = await createWorkItem({
      title: quickTitle.trim(), priority: quickPriority, work_type: quickWorkType,
      ...(quickValueBand ? { value_band: quickValueBand } : {}),
      ...(quickStakes ? { stakes: quickStakes } : {}),
    });
    setQuickSending(false);
    if (!outcome.ok) {
      setQuickNote(workItemCreateNote('work item', outcome));
      return;
    }
    setQuickTitle('');
    setQuickPriority(3);
    setQuickWorkType('card');
    setQuickValueBand('');
    setQuickStakes('');
    setShowQuickCreate(false);
  }, [quickTitle, quickPriority, quickWorkType, quickValueBand, quickStakes, quickSending, createWorkItem]);
  const closeQuickCreate = () => { setShowQuickCreate(false); setQuickNote(null); };

  const handleConfirmValue = useCallback(async (itemId: string) => {
    setConfirmError('');
    const result = await confirmValueContext(itemId);
    if (!result.ok) setConfirmError(result.error ?? 'Confirmation failed');
  }, [confirmValueContext]);

  const handleTemplateCreate = useCallback(async () => {
    if (!selectedTemplate || templateSending) return;
    setTemplateSending(true);
    setTemplateNote(null); // the next press takes the last line down
    const outcome = await createFromTemplate(selectedTemplate.template_id, templateVars);
    setTemplateSending(false);
    if (!outcome.ok) {
      setTemplateNote(workItemCreateNote('work item', outcome));
      return;
    }
    setSelectedTemplate(null);
    setTemplateVars({});
    setShowTemplatePicker(false);
  }, [selectedTemplate, templateVars, templateSending, createFromTemplate]);
  const closeTemplatePicker = () => { setShowTemplatePicker(false); setTemplateNote(null); };
  const leaveTemplate = () => {
    if (templateSending) return;
    setSelectedTemplate(null);
    setTemplateNote(null); // its line goes with it
  };

  // Toggle filter set helpers
  const toggleSet = <T,>(setFn: React.Dispatch<React.SetStateAction<Set<T>>>, val: T) => {
    setFn(prev => {
      const next = new Set(prev);
      next.has(val) ? next.delete(val) : next.add(val);
      return next;
    });
  };

  const renderColumn = (col: ColConfig, items: WorkItemView[], doneCount = items.length) => {
    const count = items.length;
    const atLimit = col.wipLimit !== null && count >= col.wipLimit;
    const width = colWidths[col.key];
    const truncated = truncatedColumns.has(col.key);
    // Done is a window of the latest 20 by update; its header says so whenever more exist.
    const countText = col.key === 'done' && (truncated || doneCount > count)
      ? `latest ${count} of ${doneCount}${truncated ? '+' : ''}`
      : `${count}${truncated ? '+' : ''}${col.wipLimit ? `/${col.wipLimit}` : ''}`;
    return (
      <div
        key={col.key}
        onDragOver={e => handleDragOver(e, col.key)}
        onDragLeave={() => setDropTarget(null)}
        onDrop={e => handleDrop(e, col)}
        style={{
          ...(width != null ? { width, flex: '0 0 auto' } : { flex: 1, minWidth: MIN_COL_WIDTH }),
          position: 'relative', display: 'flex', flexDirection: 'column',
          background: dropTarget === col.key ? 'rgba(80,176,160,0.06)' : 'transparent',
          borderRadius: 6, transition: 'background 0.15s',
          borderRight: col.key !== 'done' ? '1px solid rgba(255,255,255,0.04)' : 'none',
        }}
      >
        {/* Column header */}
        <div style={{
          padding: '6px 8px', fontSize: 10, fontWeight: 700, letterSpacing: 0.8,
          color: atLimit ? '#d0b050' : '#8888a0', borderBottom: '1px solid rgba(255,255,255,0.06)',
          display: 'flex', justifyContent: 'space-between',
        }}>
          <span>{col.label}</span>
          <span style={{ fontWeight: 400, color: atLimit ? '#d0b050' : '#666' }}>
            {countText}
          </span>
        </div>
        {/* Cards */}
        <div style={{ padding: '4px 6px', overflowY: 'auto', flex: 1, minHeight: 80 }}>
          {items.map(item => (
            <WorkCard
              key={item.id}
              item={item}
              assigneeLabel={resolveAssignee(item.assigned_to)?.label ?? null}
              onDragStart={handleDragStart}
              onOpen={item => { void openDetail(item); }}
            />
          ))}
        </div>
        {/* Resize handle on the column's right edge (AD-497 layout fix) */}
        {col.key !== 'done' && (
          <div
            role="separator"
            aria-orientation="vertical"
            aria-label={`Resize ${col.label} column`}
            onPointerDown={e => startResize(col.key, e)}
            style={{
              position: 'absolute', top: 0, right: -3, width: 6, height: '100%',
              cursor: 'col-resize', zIndex: 2, touchAction: 'none',
            }}
          />
        )}
      </div>
    );
  };

  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column', fontFamily: "'JetBrains Mono', monospace", paddingTop: TAB_BAR_CLEARANCE, boxSizing: 'border-box' }} onDragEnd={handleDragEnd}>
      {/* Toolbar */}
      <div style={{
        padding: '8px 16px', display: 'flex', alignItems: 'center', gap: 10,
        borderBottom: '1px solid rgba(255,255,255,0.06)', flexShrink: 0,
      }}>
        <span style={{ fontSize: 12, fontWeight: 700, color: '#c8d0e0', letterSpacing: 1 }}>CREW WORK BOARD</span>
        <div style={{ flex: 1 }} />
        <button onClick={() => setShowFilters(!showFilters)} style={toolbarBtn}>
          Filters {showFilters ? <ChevronUp size={8} /> : <ChevronDown size={8} />}
        </button>
        <select value={swimLane} onChange={e => setSwimLane(e.target.value as SwimLane)} style={{ ...toolbarBtn, cursor: 'pointer' }}>
          <option value="none">No Swim Lanes</option>
          <option value="department">By Department</option>
          <option value="priority">By Priority</option>
          <option value="agent">By Agent</option>
        </select>
        <button onClick={() => (showQuickCreate ? closeQuickCreate() : setShowQuickCreate(true))} style={{ ...toolbarBtn, color: '#50b0a0', borderColor: 'rgba(80,176,160,0.3)' }}>
          + Quick Create
        </button>
        <button onClick={() => (showTemplatePicker ? closeTemplatePicker() : setShowTemplatePicker(true))} style={{ ...toolbarBtn, color: '#9070c0', borderColor: 'rgba(144,112,192,0.3)' }}>
          From Template
        </button>
      </div>

      {/* WIP warning */}
      {wipWarning && (
        <div style={{ padding: '4px 16px', fontSize: 10, color: '#d0b050', background: 'rgba(208,176,80,0.08)' }}>
          <Warning size={10} /> {wipWarning}
        </div>
      )}

      {/* BF-1146 (#2034 F308): moves that the vessel did not confirm, between the toolbar and the columns. */}
      {moveNotes.length > 0 && (
        <div style={{ padding: '4px 16px', fontSize: 10, color: '#f08b8b', display: 'flex', gap: 8, alignItems: 'flex-start', flexShrink: 0 }}>
          <div role="alert" data-testid="work-board-move-notes" style={{ flex: 1, minWidth: 0, overflowWrap: 'anywhere' }}>
            {moveNotes.map((note, i) => <div key={i}>{note}</div>)}
          </div>
          <button type="button" aria-label="Dismiss" onClick={() => setMoveNotes([])} style={toolbarBtn}>
            <Close size={10} />
          </button>
        </div>
      )}

      {/* Issue #1375: loading, empty, unavailable, unauthorized and last-known are distinct. */}
      {BOARD_STATE_TEXT[boardState] && (
        <div role="status" data-testid="work-board-state" data-state={boardState}
          style={{
            padding: '4px 16px', fontSize: 10, borderBottom: '1px solid rgba(255,255,255,0.04)',
            color: boardState === 'loading' || boardState === 'empty' ? '#8888a0'
              : boardState === 'stale' ? '#d0b050' : '#d07050',
          }}>
          {BOARD_STATE_TEXT[boardState]}
        </div>
      )}

      {/* Filter bar */}
      {showFilters && (
        <div style={{ padding: '6px 16px', borderBottom: '1px solid rgba(255,255,255,0.04)', display: 'flex', gap: 16, flexWrap: 'wrap', fontSize: 10 }}>
          {/* Department */}
          <div>
            <span style={{ color: '#8888a0', marginRight: 4 }}>Dept:</span>
            {departments.map(d => (
              <button key={d} onClick={() => toggleSet(setFilterDepts, d)}
                style={{ ...filterChip, background: filterDepts.has(d) ? 'rgba(80,144,208,0.2)' : 'rgba(255,255,255,0.04)', color: filterDepts.has(d) ? '#5090d0' : '#777' }}>
                {d}
              </button>
            ))}
          </div>
          {/* Agent */}
          <div>
            <span style={{ color: '#8888a0', marginRight: 4 }}>Agent:</span>
            {agentList.map(a => (
              <button key={a.resource_id} onClick={() => toggleSet(setFilterAgents, a.resource_id)}
                style={{ ...filterChip, background: filterAgents.has(a.resource_id) ? 'rgba(80,176,160,0.2)' : 'rgba(255,255,255,0.04)', color: filterAgents.has(a.resource_id) ? '#50b0a0' : '#777' }}>
                {a.callsign || a.agent_type}
              </button>
            ))}
          </div>
          {/* Priority */}
          <div>
            <span style={{ color: '#8888a0', marginRight: 4 }}>Priority:</span>
            {[1,2,3,4,5].map(p => (
              <button key={p} onClick={() => toggleSet(setFilterPriorities, p)}
                style={{ ...filterChip, background: filterPriorities.has(p) ? `${PRIORITY_COLORS[p]}30` : 'rgba(255,255,255,0.04)', color: filterPriorities.has(p) ? PRIORITY_COLORS[p] : '#777' }}>
                P{p}
              </button>
            ))}
          </div>
          {/* Work Type */}
          <div>
            <span style={{ color: '#8888a0', marginRight: 4 }}>Type:</span>
            {workTypes.map(t => (
              <button key={t} onClick={() => toggleSet(setFilterTypes, t)}
                style={{ ...filterChip, background: filterTypes.has(t) ? 'rgba(255,255,255,0.1)' : 'rgba(255,255,255,0.04)', color: filterTypes.has(t) ? '#ccc' : '#777' }}>
                {t}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Quick create inline */}
      {showQuickCreate && (
        <div style={{ padding: '6px 16px', borderBottom: '1px solid rgba(255,255,255,0.04)', display: 'flex', gap: 6, alignItems: 'center' }}>
          <input value={quickTitle} readOnly={quickSending} onChange={e => setQuickTitle(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && handleQuickCreate()}
            placeholder="Card title..." autoFocus
            style={{ flex: 1, padding: '4px 8px', fontSize: 11, borderRadius: 4, background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(255,255,255,0.1)', color: '#c8d0e0', outline: 'none' }}
          />
          <select value={quickWorkType} disabled={quickSending} onChange={e => setQuickWorkType(e.target.value)}
            style={{ fontSize: 10, padding: '3px 4px', background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(255,255,255,0.1)', color: '#aaa', borderRadius: 3 }}>
            {['card', 'task', 'work_order', 'duty', 'incident'].map(t => <option key={t} value={t}>{t}</option>)}
          </select>
          <select value={quickPriority} disabled={quickSending} onChange={e => setQuickPriority(Number(e.target.value))}
            style={{ fontSize: 10, padding: '3px 4px', background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(255,255,255,0.1)', color: '#aaa', borderRadius: 3 }}>
            {[1,2,3,4,5].map(p => <option key={p} value={p}>P{p}</option>)}
          </select>
          <select aria-label="Value band" value={quickValueBand} disabled={quickSending} onChange={e => setQuickValueBand(e.target.value)}
            style={{ fontSize: 10, padding: '3px 4px', background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(255,255,255,0.1)', color: '#aaa', borderRadius: 3 }}>
            <option value="">Value: unset</option>
            {VALUE_BANDS.map(v => <option key={v} value={v}>{v}</option>)}
          </select>
          <select aria-label="Stakes" value={quickStakes} disabled={quickSending} onChange={e => setQuickStakes(e.target.value)}
            style={{ fontSize: 10, padding: '3px 4px', background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(255,255,255,0.1)', color: '#aaa', borderRadius: 3 }}>
            <option value="">Stakes: unset</option>
            {STAKES_LEVELS.map(v => <option key={v} value={v}>{v}</option>)}
          </select>
          <button onClick={handleQuickCreate}
            aria-disabled={quickSending || undefined} aria-busy={quickSending || undefined}
            style={{ ...toolbarBtn, color: '#50b0a0' }}>{quickSending ? 'Adding…' : 'Add'}</button>
          <button onClick={closeQuickCreate} style={toolbarBtn}>&#10005;</button>
        </div>
      )}
      {/* BF-1147 (#2034 F306): under the form's place, also while the form is closed. */}
      {quickNote && (
        <div role="alert" data-testid="work-board-quick-note" style={createNote}>{quickNote}</div>
      )}

      {/* Template picker */}
      {showTemplatePicker && (
        <div style={{ padding: '6px 16px', borderBottom: '1px solid rgba(255,255,255,0.04)', fontSize: 11 }}>
          {!selectedTemplate ? (
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
              {Object.entries(
                (workTemplates ?? []).reduce<Record<string, WorkItemTemplateView[]>>((acc, t) => {
                  (acc[t.category] = acc[t.category] || []).push(t);
                  return acc;
                }, {})
              ).map(([cat, templates]) => (
                <div key={cat} style={{ marginRight: 8 }}>
                  <div style={{ fontSize: 9, color: '#8888a0', fontWeight: 600, textTransform: 'uppercase', marginBottom: 2 }}>{cat}</div>
                  {templates.map(t => (
                    <button key={t.template_id} onClick={() => { setSelectedTemplate(t); setTemplateVars({}); }}
                      style={{ ...toolbarBtn, display: 'block', marginBottom: 2, color: '#c8d0e0', textAlign: 'left' }}>
                      {t.name}
                    </button>
                  ))}
                </div>
              ))}
              <button onClick={() => setShowTemplatePicker(false)} style={{ ...toolbarBtn, marginLeft: 'auto' }}>&#10005;</button>
            </div>
          ) : (
            <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
              <span style={{ color: '#9070c0', fontWeight: 600 }}>{selectedTemplate.name}</span>
              {(selectedTemplate.value_band || selectedTemplate.stakes) && (
                <span data-testid="template-value-preview" style={{ fontSize: 10, color: '#8888a0' }}>
                  {selectedTemplate.value_band ? `value ${selectedTemplate.value_band}` : ''}
                  {selectedTemplate.value_band && selectedTemplate.stakes ? ', ' : ''}
                  {selectedTemplate.stakes ? `stakes ${selectedTemplate.stakes}` : ''}
                </span>
              )}
              {selectedTemplate.variables.map(v => (
                <input key={v} placeholder={v} value={templateVars[v] || ''} onChange={e => setTemplateVars(prev => ({ ...prev, [v]: e.target.value }))}
                  readOnly={templateSending}
                  onKeyDown={e => e.key === 'Enter' && handleTemplateCreate()}
                  style={{ padding: '3px 6px', fontSize: 11, borderRadius: 3, background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(255,255,255,0.1)', color: '#c8d0e0', outline: 'none', width: 120 }}
                />
              ))}
              <button onClick={handleTemplateCreate}
                aria-disabled={templateSending || undefined} aria-busy={templateSending || undefined}
                style={{ ...toolbarBtn, color: '#9070c0' }}>{templateSending ? 'Creating…' : 'Create'}</button>
              <button onClick={leaveTemplate} style={toolbarBtn}>Back</button>
              <button onClick={closeTemplatePicker} style={toolbarBtn}>&#10005;</button>
            </div>
          )}
        </div>
      )}
      {templateNote && (
        <div role="alert" data-testid="work-board-template-note" style={createNote}>{templateNote}</div>
      )}

      {/* Board body */}
      <div style={{ flex: 1, overflowY: 'auto', overflowX: 'auto' }}>
        {swimLane === 'none' ? (
          <div style={{ display: 'flex', height: '100%', minHeight: 200 }}>
            {COLUMNS.map(col => renderColumn(col, colItems[col.key], doneTotal))}
          </div>
        ) : (
          lanes.map(lane => {
            // Per-lane column breakdown
            const laneColumns = columnsOf(lane.items);
            return (
              <div key={lane.key}>
                <div style={{ padding: '4px 16px', fontSize: 10, fontWeight: 700, color: '#8888a0', background: 'rgba(255,255,255,0.02)', borderBottom: '1px solid rgba(255,255,255,0.04)', letterSpacing: 0.5 }}>
                  {lane.label}
                </div>
                <div style={{ display: 'flex', minHeight: 80 }}>
                  {COLUMNS.map(col => renderColumn(col, laneColumns.columns[col.key], laneColumns.doneTotal))}
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Blocked/Failed row */}
      {blockedItems.length > 0 && (
        <div style={{ borderTop: '1px solid rgba(255,255,255,0.06)', flexShrink: 0 }}>
          <button type="button" onClick={() => setShowBlocked(!showBlocked)} aria-expanded={showBlocked}
            style={blockedToggle}>
            <span>{showBlocked ? <ChevronDown size={8} /> : <ChevronRight size={8} />}</span> Blocked/Failed ({blockedItems.length})
            {' '}<span style={{ fontWeight: 400, color: '#a08070' }}>
              {[
                `${summary.failed}${lowerBound('failed')} failed`,
                `${summary.blocked}${lowerBound('blocked')} blocked`,
                `${summary.cancelled}${lowerBound('cancelled')} cancelled`,
                ...(summary.byStatus.unknown > 0 ? [`${summary.byStatus.unknown} other`] : []),
              ].join(' \u00b7 ')}
            </span>
          </button>
          {showBlocked && (
            <div style={{ padding: '4px 16px 8px', display: 'flex', gap: 6, flexWrap: 'wrap' }}>
              {blockedItems.map(item => {
                const continuation = workItemOrigin(item) === 'continuation';
                return (
                  <button key={item.id} type="button" onClick={() => { void openDetail(item); }}
                    aria-label={`${item.title}, ${item.status}${continuation ? ', conversation continuation' : ''}`}
                    style={{
                      padding: '5px 8px', borderRadius: 4, fontSize: 10,
                      background: 'rgba(208,80,80,0.06)', border: '1px solid rgba(208,80,80,0.15)',
                      maxWidth: 200, cursor: 'pointer', textAlign: 'left', color: 'inherit', fontFamily: 'inherit',
                    }}>
                    <span style={{ display: 'block', fontWeight: 600, color: '#c8d0e0' }}>
                      {shortTitle(item.title)}
                    </span>
                    <span style={{ display: 'block', color: '#d07050', fontSize: 9 }}>{item.status}</span>
                    {continuation && <ContinuationBadge />}
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* BF-332: Work item detail modal */}
      {detailItem && (
        <div
          onClick={() => { setDetailItemId(null); setDetailOwnedView(null); setOwnershipError(''); setOwnershipActions([]); }}
          style={{
            position: 'fixed', inset: 0, zIndex: 1000,
            background: 'rgba(0,0,0,0.55)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
          }}
        >
          <div
            onClick={e => e.stopPropagation()}
            style={{
              width: 'min(560px, 92vw)', maxHeight: '82vh', overflowY: 'auto',
              background: '#14141c', border: '1px solid rgba(255,255,255,0.12)',
              borderRadius: 8, padding: '18px 20px', boxShadow: '0 8px 40px rgba(0,0,0,0.6)',
              fontSize: 12, color: '#c8d0e0',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10, marginBottom: 12 }}>
              <span style={{
                width: 9, height: 9, borderRadius: '50%', flexShrink: 0, marginTop: 5,
                background: PRIORITY_COLORS[detailItem.priority] || '#888', display: 'inline-block',
              }} />
              <div style={{ fontWeight: 700, fontSize: 15, lineHeight: 1.3, flex: 1 }}>{detailItem.title}</div>
              <button
                onClick={() => { setDetailItemId(null); setDetailOwnedView(null); setOwnershipError(''); setOwnershipActions([]); }}
                aria-label="Close"
                style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: '#888', padding: 2, display: 'flex' }}
              >
                <Close size={14} />
              </button>
            </div>

            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 14 }}>
              <span style={{
                fontSize: 10, padding: '1px 6px', borderRadius: 3,
                background: `${(WORK_TYPE_COLORS[detailItem.work_type] || '#888')}20`,
                color: WORK_TYPE_COLORS[detailItem.work_type] || '#888',
              }}>{detailItem.work_type}</span>
              <span style={{ fontSize: 10, padding: '1px 6px', borderRadius: 3, background: 'rgba(255,255,255,0.06)', color: '#9aa' }}>{detailItem.status}</span>
              <span style={{ fontSize: 10, padding: '1px 6px', borderRadius: 3, background: 'rgba(255,255,255,0.06)', color: '#9aa' }}>P{detailItem.priority}</span>
              {(detailItem.metadata as { dispatchable?: unknown })?.dispatchable ? (
                <span style={{ fontSize: 10, padding: '1px 6px', borderRadius: 3, background: 'rgba(80,176,160,0.15)', color: '#50b0a0' }}>dispatched</span>
              ) : null}
            </div>

            <DetailRow label="Assigned to" value={resolveAssignee(detailItem.assigned_to)?.label ?? 'Unassigned'} />
            <DetailRow label="Created by" value={detailItem.created_by || '\u2014'} />
            <DetailRow label="Origin" testId="work-board-origin" value={<>
              {workItemOrigin(detailItem) === 'continuation' ? 'Conversation continuation (DM promotion)' : 'Delegated'}
              {detailConversation && (
                <button type="button" style={originLink}
                  onClick={() => {
                    setDetailItemId(null); setDetailOwnedView(null); setOwnershipError(''); setOwnershipActions([]);
                    navigate({ kind: 'room', hostId: detailConversation.hostId, threadId: detailConversation.threadId });
                  }}>
                  Open conversation
                </button>
              )}
            </>} />
            {detailItem.due_at ? <DetailRow label="Due" value={new Date(detailItem.due_at * 1000).toLocaleString()} /> : null}
            {detailItem.value_band ? (
              <DetailRow label="Value" testId="work-board-value-band"
                value={<>{detailItem.value_band} <span style={{ color: '#777' }}>({describeValueProvenance(detailItem.value_band_provenance)})</span></>} />
            ) : null}
            {detailItem.stakes ? (
              <DetailRow label="Stakes" testId="work-board-stakes"
                value={<>{detailItem.stakes} <span style={{ color: '#777' }}>({describeValueProvenance(detailItem.stakes_provenance)})</span></>} />
            ) : null}
            {(detailItem.value_band || detailItem.stakes)
              && !((detailItem.value_band ? valueConfirmed(detailItem.value_band_provenance) : true)
                && (detailItem.stakes ? valueConfirmed(detailItem.stakes_provenance) : true)) && (
              <div style={{ margin: '4px 0 6px' }}>
                <button type="button" data-testid="work-board-confirm-value"
                  style={{ ...toolbarBtn, color: '#f0b060' }}
                  onClick={() => handleConfirmValue(detailItem.id)}>
                  Confirm value and stakes
                </button>
                {confirmError && (
                  <div role="alert" data-testid="work-board-confirm-error" style={{ marginTop: 4, color: '#f08b8b' }}>
                    {confirmError}
                  </div>
                )}
              </div>
            )}
            {ownershipError && (
              <div role="alert" data-testid="work-board-ownership-error"
                style={{ marginTop: 8, color: '#f08b8b' }}>
                {ownershipError}
              </div>
            )}
            {ownershipError && ownershipActions.some(action => (
              action === 'replace_manual_prefix'
              || action === 'replan_unstarted'
              || action === 'inspect_source'
            )) && (
              <OwnedStepsRecoveryPanel
                taskId={detailItem.id}
                actions={ownershipActions}
                onRefresh={() => openDetail(detailItem)}
              />
            )}

            {detailItem.description ? (
              <div style={{ marginTop: 12 }}>
                <div style={{ fontSize: 10, color: '#777', textTransform: 'uppercase', letterSpacing: 0.5, marginBottom: 4 }}>Description</div>
                <div style={{ whiteSpace: 'pre-wrap', lineHeight: 1.5, color: '#c0c8d8' }}>{detailItem.description}</div>
              </div>
            ) : (
              <div style={{ marginTop: 12, color: '#666', fontStyle: 'italic' }}>No description provided.</div>
            )}

            {detailOwnedView ? (
              <div style={{ marginTop: 14 }} data-testid="work-board-owned-controls">
                <OwnedStepsPanel
                  taskId={detailItem.id}
                  view={detailOwnedView}
                  onRefresh={() => refreshOwnedDetail(detailItem)}
                  onNavigate={cursor => refreshOwnedDetail(detailItem, cursor)}
                />
              </div>
            ) : detailItem.steps.length > 0 && !ownershipError && (
              <div style={{ marginTop: 14 }}>
                <div style={{ fontSize: 10, color: '#777', textTransform: 'uppercase', letterSpacing: 0.5, marginBottom: 4 }}>
                  Steps ({countCompletedWorkItemSteps(detailItem.steps)}/{detailItem.steps.length})
                </div>
                {detailItem.steps.map((s, i) => (
                  <div key={i} style={{ display: 'flex', gap: 6, alignItems: 'center', marginBottom: 2 }}>
                    <span style={{
                      width: 6, height: 6, borderRadius: '50%', display: 'inline-block',
                      background: isWorkItemStepComplete(s) ? '#50b0a0' : '#555',
                    }} />
                    <span style={{ color: isWorkItemStepComplete(s) ? '#8a9' : '#aab' }}>{s.label}</span>
                  </div>
                ))}
              </div>
            )}

            {detailItem.tags.length > 0 && (
              <div style={{ display: 'flex', gap: 4, marginTop: 14, flexWrap: 'wrap' }}>
                {detailItem.tags.map(t => (
                  <span key={t} style={{ fontSize: 9, padding: '1px 5px', borderRadius: 3, background: 'rgba(255,255,255,0.06)', color: '#888' }}>{t}</span>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function DetailRow({ label, value, testId }: { label: string; value: React.ReactNode; testId?: string }) {
  return (
    <div data-testid={testId} style={{ display: 'flex', gap: 8, marginBottom: 4 }}>
      <span style={{ fontSize: 11, color: '#777', width: 90, flexShrink: 0 }}>{label}</span>
      <span style={{ fontSize: 11, color: '#c0c8d8' }}>{value}</span>
    </div>
  );
}

const originLink: React.CSSProperties = {
  marginLeft: 8, padding: 0, background: 'transparent', border: 'none', cursor: 'pointer',
  color: '#b080d0', textDecoration: 'underline', fontSize: 11, fontFamily: "'JetBrains Mono', monospace",
};

const toolbarBtn: React.CSSProperties = {
  padding: '3px 8px', fontSize: 10, borderRadius: 4, cursor: 'pointer',
  background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.1)', color: '#aaa',
  fontFamily: "'JetBrains Mono', monospace",
};

const createNote: React.CSSProperties = {
  padding: '4px 16px', fontSize: 10, color: '#f08b8b', overflowWrap: 'anywhere', flexShrink: 0,
};

const blockedToggle: React.CSSProperties = {
  display: 'block', width: '100%', textAlign: 'left', background: 'transparent', border: 'none',
  padding: '5px 16px', fontSize: 10, fontWeight: 600, color: '#d07050', cursor: 'pointer', userSelect: 'none',
  fontFamily: "'JetBrains Mono', monospace",
};

const filterChip: React.CSSProperties = {
  padding: '1px 6px', fontSize: 9, borderRadius: 3, cursor: 'pointer', marginRight: 3, marginBottom: 2,
  border: '1px solid rgba(255,255,255,0.08)',
  fontFamily: "'JetBrains Mono', monospace",
};
