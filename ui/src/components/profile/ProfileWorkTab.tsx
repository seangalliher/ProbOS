/* Profile Work Tab — agent's work items, bookings, duty schedule (AD-497) */

import { useState, useEffect, useCallback, useRef } from 'react';
import { useStore } from '../../store/useStore';
import type { WorkItemView, BookingView, BookableResourceView } from '../../store/types';
import {
  ASSIGNEE_DONE_LIMIT, assigneeScopeKey, isScaffoldWorkItem, useWorkItemInterest, useWorkItemScopes,
  workItemCacheState,
} from '../../store/workItemReconciliation';
import {
  EMPTY_TASK_FORM, EMPTY_TEMPLATE_FORM, EMPTY_WORK_TAB_FORMS, withoutUntouchedForms, workItemChangeNote, workItemCreateNote,
  type WorkItemOutcome, type WorkTabForms,
} from '../../store/workTabForms';
import { ChevronDown, ChevronRight } from '../icons/Glyphs';
import { WorkspaceFolder } from './WorkspaceFolder';
import { OwnedStepsPanel } from '../workspace/TodosList';
import {
  OwnedStepsApiError,
  fetchOwnedSteps,
  type ManagedOwnedStepsView,
} from '../workspace/ownedStepsApi';
import { countCompletedWorkItemSteps } from '../../utils/workItemSteps';
import { useFocusReturnOnClose } from '../ui/overlay';

const PRIORITY_COLORS: Record<number, string> = {
  1: '#d05050', 2: '#e08040', 3: '#d0b050', 4: '#5090d0', 5: '#888',
};
const STATUS_COLORS: Record<string, string> = {
  open: '#8888a0', scheduled: '#50a0d0', in_progress: '#50b0a0',
  review: '#f0b060', done: '#80c878', failed: '#d05050',
  cancelled: '#666', blocked: '#d07050', draft: '#666680',
};

function formatElapsed(ts: number): string {
  const sec = Math.max(0, Math.floor(Date.now() / 1000 - ts));
  if (sec < 60) return `${sec}s ago`;
  const min = Math.floor(sec / 60);
  if (min < 60) return `${min}m ago`;
  return `${Math.floor(min / 60)}h ${min % 60}m ago`;
}

function formatTokens(n: number): string {
  if (n >= 1000) return `${(n / 1000).toFixed(1)}K`;
  return `${n}`;
}

interface Props { agentId: string }

export function ProfileWorkTab({ agentId }: Props) {
  const workItems = useStore(s => s.workItems);
  const workBookings = useStore(s => s.workBookings);
  const bookableResources = useStore(s => s.bookableResources);
  const agents = useStore(s => s.agents);
  const scheduledTasks = useStore(s => s.scheduledTasks);
  const moveWorkItem = useStore(s => s.moveWorkItem);
  const assignWorkItem = useStore(s => s.assignWorkItem);
  const createWorkItem = useStore(s => s.createWorkItem);
  const workTemplates = useStore(s => s.workTemplates);
  const createFromTemplate = useStore(s => s.createFromTemplate);
  const fetchWorkTemplates = useStore(s => s.fetchWorkTemplates);

  // BF-1120: both create forms are this agent's entry in the store. A patch goes to the agent the tab showed when the
  // handler was made, so a late answer reaches the form it was sent from.
  const {
    taskOpen, title, priority, instructions, dispatchNow, taskSending, taskNote,
    templateOpen, template, templateVars, templateSending, templateNote,
  } = useStore(s => s.workTabForms.get(agentId)) ?? EMPTY_WORK_TAB_FORMS;
  const updateWorkTabForms = useStore(s => s.updateWorkTabForms);
  const patchForms = useCallback((patch: Partial<WorkTabForms>) => {
    updateWorkTabForms(agentId, forms => ({ ...forms, ...patch }));
  }, [agentId, updateWorkTabForms]);
  const closeTaskForm = () => patchForms({ taskOpen: false, taskNote: null });
  const leaveTemplate = () => {
    if (!templateSending) patchForms({ template: null, templateVars: {}, templateNote: null });
  };
  // A form with nothing typed closes when the tab goes or shows another agent, except a template whose create is running.
  useEffect(() => () => updateWorkTabForms(agentId, withoutUntouchedForms), [agentId, updateWorkTabForms]);
  const [sectionsOpen, setSectionsOpen] = useState<Record<string, boolean>>({
    active: true, blocked: true, completed: false, duty: true,
  });
  const [reassignItem, setReassignItem] = useState<string | null>(null);
  const [managedItem, setManagedItem] = useState<WorkItemView | null>(null);
  const [managedView, setManagedView] = useState<ManagedOwnedStepsView | null>(null);
  const [ownershipError, setOwnershipError] = useState('');
  // BF-1146 (#2034 F308): for each item, the line about its last change that the vessel did not confirm.
  const [changeNotes, setChangeNotes] = useState<Record<string, string | null>>({});

  // AD-1308 S3a (S3a-D6): a closed layer hands focus back to the button that opened it. "+ Create Task" is replaced while its
  // form is open, so each ref is read when the layer closes, not when it opens.
  const createRef = useRef<HTMLButtonElement>(null);
  const templateRef = useRef<HTMLButtonElement>(null);
  const titleRef = useRef<HTMLInputElement>(null);
  useFocusReturnOnClose(taskOpen, () => createRef.current);
  // The opener is unmounted while the create form is open: fall back to the form's title field.
  useFocusReturnOnClose(templateOpen, () => templateRef.current ?? titleRef.current);

  // Find UUID for this agent (bookable resources use UUID as resource_id)
  const agentResource = (bookableResources ?? []).find(r =>
    r.agent_type === agents.get(agentId)?.agentType
  );
  const agentUuid = agentResource?.resource_id ?? agentId;

  // Issue #1375: the agent's work comes from the reconciled cache, with its own two scoped reads.
  useWorkItemInterest(agentUuid);
  const scopes = useWorkItemScopes();

  const myItems = (workItems ?? []).filter(w => w.assigned_to === agentUuid && !isScaffoldWorkItem(w));
  const activeItems = myItems.filter(w => ['open', 'scheduled', 'in_progress', 'review'].includes(w.status));
  const blockedItems = myItems.filter(w => ['failed', 'blocked'].includes(w.status));
  const doneItems = myItems.filter(w => w.status === 'done').sort((a, b) => b.updated_at - a.updated_at);
  const completedItems = doneItems.slice(0, ASSIGNEE_DONE_LIMIT);
  const completedCount = scopes.get(assigneeScopeKey(agentUuid, true))?.truncated === true
    || doneItems.length > ASSIGNEE_DONE_LIMIT
    ? `${ASSIGNEE_DONE_LIMIT}+` : completedItems.length;
  const myBookings = (workBookings ?? []).filter(b => b.resource_id === agentUuid);
  const lastKnown = workItemCacheState(
    scopes, [assigneeScopeKey(agentUuid, false), assigneeScopeKey(agentUuid, true)],
  ) === 'stale' ? ' (last known)' : '';

  const toggle = (section: string) => setSectionsOpen(s => ({ ...s, [section]: !s[section] }));

  const handleCreate = useCallback(async () => {
    if (!title.trim() || taskSending) return;
    patchForms({ taskSending: true, taskNote: null });
    const outcome = await createWorkItem({
      title: title.trim(),
      priority,
      work_type: 'task',
      assigned_to: agentUuid,
      description: instructions.trim() || undefined,
      // AD-834: dispatch flag activates WorkItemRouter -> assigned agent.
      metadata: dispatchNow ? { dispatchable: true } : undefined,
    });
    patchForms(outcome.ok ? EMPTY_TASK_FORM : { taskSending: false, taskNote: workItemCreateNote('task', outcome) });
  }, [title, priority, instructions, dispatchNow, taskSending, agentUuid, createWorkItem, patchForms]);

  const handleTemplateCreate = useCallback(async () => {
    if (!template || templateSending) return;
    patchForms({ templateSending: true, templateNote: null });
    const outcome = await createFromTemplate(template.template_id, templateVars, { assigned_to: agentUuid });
    patchForms(outcome.ok ? EMPTY_TEMPLATE_FORM : { templateSending: false, templateNote: workItemCreateNote('work item', outcome) });
  }, [template, templateVars, templateSending, agentUuid, createFromTemplate, patchForms]);

  useEffect(() => {
    if (!workTemplates) fetchWorkTemplates();
  }, []);

  const getBooking = (itemId: string): BookingView | undefined =>
    myBookings.find(b => b.work_item_id === itemId && b.status === 'active');

  // Duty schedule from scheduledTasks
  const dutyItems = (scheduledTasks ?? []).filter(t => {
    // Filter by agent if the task has an associated channel or agent
    return true; // Show all duties for now — agent filtering can be refined
  });

  const availableAgents = (bookableResources ?? []).filter(r => r.active && r.display_on_board);

  const refreshManaged = useCallback(async (
    item: WorkItemView,
    cursor: string | null = null,
  ): Promise<void> => {
    const ownership = await fetchOwnedSteps(item.id, cursor === null ? {} : { cursor });
    if (ownership.mode === 'unmanaged') {
      throw new OwnedStepsApiError(
        409,
        'owned_steps_classification_changed',
        'This work item is no longer managed. Close its managed controls.',
      );
    }
    setManagedView(ownership);
  }, []);

  const routeMutation = useCallback(async (
    item: WorkItemView,
    unmanagedMutation: () => Promise<void>,
  ): Promise<void> => {
    setOwnershipError('');
    setChangeNotes(notes => ({ ...notes, [item.id]: null }));
    try {
      const ownership = await fetchOwnedSteps(item.id);
      if (ownership.mode === 'unmanaged') {
        await unmanagedMutation();
        return;
      }
      setManagedItem(item);
      setManagedView(ownership);
      setReassignItem(null);
    } catch (error) {
      setManagedItem(null);
      setManagedView(null);
      setOwnershipError(error instanceof OwnedStepsApiError
        ? error.feedback
        : 'Step ownership could not be determined. Generic work actions are blocked.');
    }
  }, []);

  // BF-1146: the two lists that draw cards, as they are now. An answer comes later than its press, and the item can have
  // moved to the other list meanwhile.
  const drawnLists = useRef({ active: activeItems, blocked: blockedItems });
  drawnLists.current = { active: activeItems, blocked: blockedItems };

  // BF-1146: sends one change of a work item. When the vessel does not confirm it, the item's card says so.
  const sendChange = (
    item: WorkItemView, change: string, send: () => Promise<WorkItemOutcome>, onConfirmed?: () => void,
  ): void => {
    void routeMutation(item, async () => {
      const outcome = await send();
      if (outcome.ok) onConfirmed?.();
      else {
        setChangeNotes(notes => ({ ...notes, [item.id]: workItemChangeNote(change, outcome) }));
        // The line is in the card, so the list that holds the card is opened if he collapsed it.
        const { active, blocked } = drawnLists.current;
        const isItem = (w: WorkItemView): boolean => w.id === item.id;
        setSectionsOpen(open => ({
          ...open,
          active: open.active || active.some(isItem),
          blocked: open.blocked || blocked.some(isItem),
        }));
      }
    });
  };

  const cardStyle = {
    marginBottom: 6, padding: '7px 9px',
    background: 'rgba(255,255,255,0.03)',
    border: '1px solid rgba(255,255,255,0.06)',
    borderRadius: 6, fontSize: 11,
  };

  const sectionHeader = (label: string, count: number | string, key: string) => (
    <div
      onClick={() => toggle(key)}
      style={{
        cursor: 'pointer', padding: '5px 0', fontSize: 11, fontWeight: 600,
        color: '#8888a0', display: 'flex', alignItems: 'center', gap: 4,
        userSelect: 'none', marginTop: key === 'active' ? 0 : 8,
      }}
    >
      <span>{sectionsOpen[key] ? <ChevronDown size={8} /> : <ChevronRight size={8} />}</span>
      {label} ({count})
    </div>
  );

  const renderCard = (item: WorkItemView, showActions = false) => {
    const booking = getBooking(item.id);
    const stepsComplete = countCompletedWorkItemSteps(item.steps);
    return (
      <div key={item.id} style={cardStyle}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 3 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
            <span style={{ width: 6, height: 6, borderRadius: '50%', background: PRIORITY_COLORS[item.priority] || '#888', display: 'inline-block', flexShrink: 0 }} />
            <span style={{ fontWeight: 600, color: '#c8d0e0' }}>
              {item.title.length > 35 ? item.title.slice(0, 35) + '\u2026' : item.title}
            </span>
          </div>
          <span style={{
            fontSize: 9, padding: '1px 5px', borderRadius: 3,
            background: 'rgba(255,255,255,0.05)',
            color: STATUS_COLORS[item.status] || '#8888a0',
          }}>{item.status.replace('_', ' ')}</span>
        </div>
        <div style={{ color: '#666680', fontSize: 10, display: 'flex', gap: 8 }}>
          {booking && <span>{formatTokens(booking.total_tokens_consumed)} tokens</span>}
          {item.work_type !== 'task' && (
            <span style={{ padding: '0 4px', background: 'rgba(80,144,208,0.15)', borderRadius: 2, color: '#5090d0' }}>
              {item.work_type}
            </span>
          )}
        </div>
        {item.steps.length > 0 && (
          <div style={{ height: 3, borderRadius: 2, background: 'rgba(255,255,255,0.06)', marginTop: 4, overflow: 'hidden' }}>
            <div style={{
              height: '100%', width: `${(stepsComplete / item.steps.length) * 100}%`,
              background: STATUS_COLORS[item.status] || '#5090d0', borderRadius: 2, transition: 'width 0.3s ease',
            }} />
          </div>
        )}
        {showActions && (
          <div style={{ marginTop: 5, display: 'flex', gap: 4 }}>
            <button onClick={() => {
              void routeMutation(item, async () => {
                setReassignItem(reassignItem === item.id ? null : item.id);
              });
            }} style={actionBtnStyle}>Reassign</button>
            <button onClick={() => {
              sendChange(item, 'the cancellation', () => moveWorkItem(item.id, 'cancelled'));
            }} style={actionBtnStyle}>Cancel</button>
            {item.status === 'failed' && <button onClick={() => {
              sendChange(item, 'the retry', () => moveWorkItem(item.id, 'open'));
            }} style={actionBtnStyle}>Retry</button>}
          </div>
        )}
        {reassignItem === item.id && (
          <div style={{ marginTop: 4, display: 'flex', flexWrap: 'wrap', gap: 3 }}>
            {availableAgents.filter(a => a.resource_id !== agentUuid).map(a => (
              <button key={a.resource_id} onClick={() => {
                sendChange(
                  item, `the reassignment to ${a.callsign || a.agent_type}`,
                  () => assignWorkItem(item.id, a.resource_id),
                  () => setReassignItem(null),
                );
              }}
                style={{ ...actionBtnStyle, fontSize: 9 }}>
                {a.callsign || a.agent_type}
              </button>
            ))}
          </div>
        )}
        {/* BF-1146: under the buttons and, when it is open, the picker. */}
        {changeNotes[item.id] && (
          <div role="alert" data-testid={`work-change-note-${item.id}`} style={{ ...createNoteStyle, margin: '4px 0 0' }}>
            {changeNotes[item.id]}
          </div>
        )}
        {managedItem?.id === item.id && managedView && (
          <div data-testid={`profile-owned-controls-${item.id}`} style={{ marginTop: 6 }}>
            <OwnedStepsPanel
              taskId={item.id}
              view={managedView}
              onRefresh={() => refreshManaged(item)}
              onNavigate={cursor => refreshManaged(item, cursor)}
            />
          </div>
        )}
      </div>
    );
  };

  const createNoteStyle: React.CSSProperties = { color: '#f08b8b', fontSize: 10, marginBottom: 6, overflowWrap: 'anywhere' };

  const actionBtnStyle: React.CSSProperties = {
    padding: '2px 6px', fontSize: 9, borderRadius: 3, cursor: 'pointer',
    background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.1)',
    color: '#aaa',
  };

  return (
    <div style={{ padding: '8px 12px', overflowY: 'auto', height: '100%' }}>
      {ownershipError && (
        <div role="alert" data-testid="profile-work-ownership-error"
          style={{ color: '#f08b8b', marginBottom: 6 }}>
          {ownershipError}
        </div>
      )}
      {/* Create button */}
      <div style={{ marginBottom: 6, display: 'flex', gap: 4 }}>
        {!taskOpen ? (
          <>
            <button ref={createRef} onClick={() => patchForms({ taskOpen: true })} style={{
              padding: '3px 8px', fontSize: 10, borderRadius: 4, cursor: 'pointer',
              background: 'rgba(80,176,160,0.15)', border: '1px solid rgba(80,176,160,0.3)', color: '#50b0a0',
            }}>+ Create Task</button>
            <button ref={templateRef} onClick={() => patchForms({ templateOpen: !templateOpen })} style={{
              padding: '3px 8px', fontSize: 10, borderRadius: 4, cursor: 'pointer',
              background: 'rgba(144,112,192,0.15)', border: '1px solid rgba(144,112,192,0.3)', color: '#9070c0',
            }}>From Template</button>
          </>
        ) : (
          // AD-1308 S2a (S2-D6): an inner layer of the crew room; Escape closes the form, not the room.
          <div
            onKeyDown={(e) => { if (e.key === 'Escape' && !e.defaultPrevented) { e.preventDefault(); closeTaskForm(); } }}
            style={{ ...cardStyle, background: 'rgba(80,176,160,0.05)', border: '1px solid rgba(80,176,160,0.2)' }}>
            <input
              ref={titleRef}
              value={title} readOnly={taskSending} onChange={e => patchForms({ title: e.target.value })}
              placeholder="Task title..."
              autoFocus
              style={{
                width: '100%', padding: '3px 6px', fontSize: 11, borderRadius: 3,
                background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(255,255,255,0.1)',
                color: '#c8d0e0', outline: 'none', marginBottom: 4, boxSizing: 'border-box',
              }}
            />
            <textarea
              value={instructions} readOnly={taskSending} onChange={e => patchForms({ instructions: e.target.value })}
              placeholder="Describe what the agent should do (natural language)..."
              rows={3}
              style={{
                width: '100%', padding: '4px 6px', fontSize: 11, borderRadius: 3,
                background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(255,255,255,0.1)',
                color: '#c8d0e0', outline: 'none', marginBottom: 4, boxSizing: 'border-box',
                resize: 'vertical', fontFamily: 'inherit', lineHeight: 1.4,
              }}
            />
            <div style={{ display: 'flex', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
              <select value={priority} disabled={taskSending} onChange={e => patchForms({ priority: Number(e.target.value) })}
                style={{ fontSize: 10, padding: '2px 4px', background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(255,255,255,0.1)', color: '#aaa', borderRadius: 3 }}>
                {[1,2,3,4,5].map(p => <option key={p} value={p}>P{p}</option>)}
              </select>
              <label style={{ display: 'flex', alignItems: 'center', gap: 3, fontSize: 10, color: '#8888a0', cursor: 'pointer' }}>
                <input type="checkbox" checked={dispatchNow} disabled={taskSending} onChange={e => patchForms({ dispatchNow: e.target.checked })}
                  style={{ cursor: 'pointer' }} />
                Dispatch to agent now
              </label>
              <button onClick={handleCreate}
                aria-disabled={taskSending || undefined} aria-busy={taskSending || undefined}
                style={{ ...actionBtnStyle, color: '#50b0a0', borderColor: 'rgba(80,176,160,0.3)' }}>{taskSending ? 'Creating…' : 'Create'}</button>
              <button onClick={closeTaskForm} style={actionBtnStyle}>Cancel</button>
            </div>
          </div>
        )}
      </div>
      {taskNote && (
        <div role="alert" data-testid="work-task-note" style={createNoteStyle}>{taskNote}</div>
      )}

      {/* Template picker */}
      {templateOpen && (
        // AD-1308 S2a (S2-D6): an inner layer of the crew room; Escape goes back or closes the picker, not the room.
        <div
          onKeyDown={(e) => {
            if (e.key === 'Escape' && !e.defaultPrevented) {
              e.preventDefault();
              if (template) leaveTemplate(); else patchForms({ templateOpen: false });
            }
          }}
          style={{ ...cardStyle, background: 'rgba(144,112,192,0.05)', border: '1px solid rgba(144,112,192,0.2)', marginBottom: 6 }}>
          {!template ? (
            <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap', fontSize: 10 }}>
              {(workTemplates ?? []).map(t => (
                <button key={t.template_id} onClick={() => patchForms({ template: t, templateVars: {} })}
                  style={{ ...actionBtnStyle, color: '#c8d0e0' }}>
                  {t.name}
                </button>
              ))}
              <button onClick={() => patchForms({ templateOpen: false })} style={actionBtnStyle}>Cancel</button>
            </div>
          ) : (
            <div>
              <div style={{ fontSize: 10, color: '#9070c0', fontWeight: 600, marginBottom: 4 }}>{template.name}</div>
              {template.variables.map(v => (
                <input key={v} placeholder={v} value={templateVars[v] || ''} onChange={e => patchForms({ templateVars: { ...templateVars, [v]: e.target.value } })}
                  readOnly={templateSending}
                  onKeyDown={e => e.key === 'Enter' && handleTemplateCreate()}
                  style={{ display: 'block', width: '100%', padding: '3px 6px', fontSize: 11, borderRadius: 3, background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(255,255,255,0.1)', color: '#c8d0e0', outline: 'none', marginBottom: 3, boxSizing: 'border-box' }}
                />
              ))}
              <div style={{ display: 'flex', gap: 4 }}>
                <button onClick={handleTemplateCreate}
                  aria-disabled={templateSending || undefined} aria-busy={templateSending || undefined}
                  style={{ ...actionBtnStyle, color: '#9070c0', borderColor: 'rgba(144,112,192,0.3)' }}>{templateSending ? 'Creating…' : 'Create'}</button>
                <button onClick={leaveTemplate} style={actionBtnStyle}>Back</button>
              </div>
            </div>
          )}
        </div>
      )}
      {templateNote && (
        <div role="alert" data-testid="work-template-note" style={createNoteStyle}>{templateNote}</div>
      )}

      {/* Active Work */}
      {sectionHeader('Active Work', `${activeItems.length}${lastKnown}`, 'active')}
      {sectionsOpen.active && (activeItems.length > 0
        ? activeItems.map(item => renderCard(item))
        : <div style={{ color: '#444', fontSize: 10, padding: '4px 0' }}>No active work</div>
      )}

      {/* Blocked / Failed */}
      {blockedItems.length > 0 && (
        <>
          {sectionHeader('Blocked / Failed', `${blockedItems.length}${lastKnown}`, 'blocked')}
          {sectionsOpen.blocked && blockedItems.map(item => renderCard(item, true))}
        </>
      )}

      {/* Completed */}
      {sectionHeader('Completed', `${completedCount}${lastKnown}`, 'completed')}
      {sectionsOpen.completed && (completedItems.length > 0
        ? completedItems.map(item => (
            <div key={item.id} style={cardStyle}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                  <span style={{ color: '#80c878', fontSize: 10 }}>&#10003;</span>
                  <span style={{ color: '#8888a0' }}>{item.title.length > 35 ? item.title.slice(0, 35) + '\u2026' : item.title}</span>
                </div>
                <span style={{ color: '#555', fontSize: 9 }}>{formatElapsed(item.updated_at)}</span>
              </div>
            </div>
          ))
        : <div style={{ color: '#444', fontSize: 10, padding: '4px 0' }}>No completed items</div>
      )}

      {/* Duty Schedule */}
      {dutyItems.length > 0 && (
        <>
          {sectionHeader('Duty Schedule', dutyItems.length, 'duty')}
          {sectionsOpen.duty && dutyItems.map((t, i) => (
            <div key={i} style={{ ...cardStyle, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <span style={{ color: '#666', fontSize: 10, fontFamily: 'monospace' }}>
                  {t.next_run_at ? new Date(t.next_run_at * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '--:--'}
                </span>
                <span style={{ color: '#aaa' }}>{t.name}</span>
              </div>
              <span style={{ fontSize: 10 }}>
                {t.status === 'completed' ? <span style={{ color: '#80c878' }}>&#10003;</span>
                  : t.status === 'running' ? <span style={{ color: '#f0b060' }}>&#9203;</span>
                  : <span style={{ color: '#555' }}>&middot;</span>}
              </span>
            </div>
          ))}
        </>
      )}

      {/* AD-999: code-execution working folder (read-only) */}
      <WorkspaceFolder agentId={agentId} />
    </div>
  );
}
