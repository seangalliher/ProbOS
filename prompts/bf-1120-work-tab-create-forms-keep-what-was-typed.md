# BF-1120 -- The Work tab's create forms keep what was typed, per agent, when the tab goes or a create fails, and say why it failed (#2034 F84 in part, and its siblings)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-23
**Status:** Ready to build on `origin/main` `d120cd426`. If a blob differs from §15 at the build base, re-anchor mechanically, and ask the Architect if a design point moves.
**Dependencies:** none. It changes `useStore.ts`, so it runs before or after wave 3, never in parallel. It shares no file with BF-1116, BF-1118 or BF-1119.
**Estimated tests:** §4. 18 new test instances (16 red, 2 green) in 2 existing test files. No existing case changes; two test setups gain a line each, and one mock gains a return value.
**Save as:** `prompts/bf-1120-work-tab-create-forms-keep-what-was-typed.md`

## 0. Scope

**In scope (UI only):** the Work tab's two create forms, Create Task and From Template.

Files:
- production:
  - `ui/src/store/workTabForms.ts` (new)
  - `ui/src/store/useStore.ts`
  - `ui/src/components/profile/ProfileWorkTab.tsx`
- tests:
  - `ui/src/components/profile/ProfileWorkTab.create.test.tsx`
  - `ui/src/components/profile/__tests__/AgentProfilePanel.escapeTabs.ad1308s2.test.tsx`

**Not in scope.** Changing any of these is a hard stop:
- every file under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/`, and any built `ui/dist`;
- `AgentProfilePanel.tsx`, `WorkBoard.tsx` (§9 row 1), `utils/crewScopeFetch.ts` (imported only);
- in `useStore.ts`, anything but the seven blocks of §3.2: `chatDrafts`, `composerDrafts` and `closeAgentProfile` stay as they are;
- the Work tab's Reassign, Cancel and Retry (§9 row 3);
- every test file not named above, and shipped contracts under `prompts/`.

## 1. Problem (anchors in `d120cd426`)

1. **The forms' state lives in the tab** (`ProfileWorkTab.tsx:58-65`). The tab unmounts, and the typed text is lost, when:
   - the room closes (`closeAgentProfile`) or is minimized (`minimizeAgentProfile`);
   - another tab is chosen;
   - a group room replaces this one (its tabs collapse to Chat).
2. **Another agent's room inherits the text.** `AgentProfilePanel.tsx:885` renders `<ProfileWorkTab agentId={agentId} />` with no `key`, and the panel keeps its selected tab (`:121`). When agent B's 1:1 replaces agent A's while the Work tab is selected, the task typed for A stays on screen in B's room, and Create assigns it to B (`:114`).
3. **A failed create loses the text.** `handleCreate` (`:108-124`) and `handleTemplateCreate` (`:126-132`) clear and close their form after the store action. That action logs a failure to the console and returns normally (`useStore.ts:3022-3033`, `:3055-3066`).
4. **The routes** answer 200 `{work_item}`, or an error. Their own errors carry a string `detail`, such as 503 `Workforce engine not enabled` (`src/probos/routers/workforce.py:195-196`, `:222-223`) or 404 for an unknown template (`:209`). The `ValueError` that `create_work_item` re-raises (`:231`) becomes an unhandled 500 with a plain-text body.
5. **An error answer does not say whether the item exists.** The store commits the row, then refreshes its snapshot (`src/probos/workforce.py:7722`, `:7785`). That refresh reads stored rows and can raise. Such a late error can carry a `detail` too: a stored value provenance that does not decode raises `value_context_provenance_invalid`, which both routes answer as 422.

## 2. Solution (where another section restates a rule, this section governs)

1. **Both forms are one entry per agent id in the store** (`workTabForms`). The Work tab shows its own agent's entry, so the text outlives the tab and the room, and another agent's tab does not show it. A page reload loses it, as it loses the composer's drafts.
2. **`createWorkItem` and `createFromTemplate` return an outcome:** `{ ok: true }` for a 2xx, else `{ ok: false, status, detail }`. `status` is `null` when no `Response` was obtained: the fetch rejected, or the request could not be prepared. `detail` is the error answer's text or code when its body carries one, else `null`. A console that throws while the failure is logged does not change the outcome.
3. **The answer of a create goes to the entry of the agent it was sent for,** whether or not the tab is still mounted:
   - success: that form is emptied and closed;
   - failure: that form keeps what was typed and gains a note.
4. **The note's text** (`role="alert"`, `data-testid="work-task-note"` and `"work-template-note"`), where `<what>` is `task` or `work item`:

   | Outcome | Text |
   |---|---|
   | no answer | `Creating the <what> got no answer from the vessel. The <what> may still have been created. What you typed is kept.` |
   | an error with a reason | `The vessel did not confirm that the <what> was created (<status>: <detail>). What you typed is kept.` |
   | an error with no reason | `The vessel did not confirm that the <what> was created (<status>). The <what> may still have been created. What you typed is kept.` |

   The note shows below its form, also while the form is closed.
5. **A note goes** when its form's next create starts, when the Create Task form is closed by Cancel or Escape, or when the template is left by Back or Escape.
6. **While a create runs,** its form is locked: the fields cannot be edited, Create reads `Creating…` with `aria-busy`, and a press sends nothing. Cancel and Escape still hide the Create Task form. Back and Escape do not leave the template.
7. **When the tab goes,** each form with nothing typed closes, as it did when its state lived in the tab. "Typed" means: for a task, a title, instructions, a priority other than P3, or Dispatch switched off; for a template, any variable filled in. A template form whose create is running is kept too.

**Rejected:**
- "Refused" in the note: an error answer does not say whether the item exists (§1 item 5).
- A question before leaving a form with text: each trigger of §1 item 1 would need it, and a click on empty canvas would open a dialog.
- `key={agentId}` on the tab: it ends the carry-over and still loses the text.
- `composerDrafts` for the forms: its shape is text, attachments and uploads.
- Emptying the entry when the room closes: that is the loss being repaired.
- Keeping an empty form open for the next visit: it would change the tab at idle.
- The shared `Button` for Create: its 24 px minimum would make Create taller than the plain Cancel beside it at idle.

*Decided by the Architect within the delegated envelope:* a store slice, UI wording and pending states. No control is weakened.

## 3. The change

### 3.1 `ui/src/store/workTabForms.ts`

**WF (new file `ui/src/store/workTabForms.ts`):**
```ts
/* BF-1120 (#2034 F84): what the Work tab's two create forms hold for one agent, and the request both send. The store keeps
 * one entry per agent (`useStore`'s `workTabForms`): the tab unmounts when its room closes, and stays mounted with another
 * agent's id when that agent's room replaces this one. */
import { errorCode, readJson } from '../utils/crewScopeFetch';
import type { WorkItemTemplateView } from './types';

export interface WorkTabForms {
  taskOpen: boolean;
  title: string;
  priority: number;
  instructions: string;
  dispatchNow: boolean;
  /** A create of this form is running. */
  taskSending: boolean;
  /** Why this form's last create failed. */
  taskNote: string | null;
  templateOpen: boolean;
  template: WorkItemTemplateView | null;
  templateVars: Record<string, string>;
  templateSending: boolean;
  templateNote: string | null;
}

export const EMPTY_TASK_FORM: Pick<WorkTabForms,
  'taskOpen' | 'title' | 'priority' | 'instructions' | 'dispatchNow' | 'taskSending' | 'taskNote'> = {
  taskOpen: false, title: '', priority: 3, instructions: '', dispatchNow: true, taskSending: false, taskNote: null,
};

export const EMPTY_TEMPLATE_FORM: Pick<WorkTabForms,
  'templateOpen' | 'template' | 'templateVars' | 'templateSending' | 'templateNote'> = {
  templateOpen: false, template: null, templateVars: {}, templateSending: false, templateNote: null,
};

export const EMPTY_WORK_TAB_FORMS: WorkTabForms = { ...EMPTY_TASK_FORM, ...EMPTY_TEMPLATE_FORM };

/** What an agent's entry keeps when its Work tab goes: a form with nothing typed closes, except a template whose create is
 *  running. `null` when neither form stays. */
export function withoutUntouchedForms(forms: WorkTabForms): WorkTabForms | null {
  const keepsTask = forms.title !== '' || forms.instructions !== ''
    || forms.priority !== EMPTY_TASK_FORM.priority || !forms.dispatchNow;
  const keepsTemplate = forms.templateSending || Object.values(forms.templateVars).some((value) => value !== '');
  if (!keepsTask && !keepsTemplate) return null;
  return {
    ...forms,
    ...(keepsTask ? {} : EMPTY_TASK_FORM),
    ...(keepsTemplate ? {} : EMPTY_TEMPLATE_FORM),
  };
}

/** `status` is `null` when no `Response` was obtained; `detail` is the error answer's text or code, when its body carries one. */
interface WorkItemCreateFailure {
  ok: false;
  status: number | null;
  detail: string | null;
}

export type WorkItemCreateOutcome = { ok: true } | WorkItemCreateFailure;

/** Logs why a create failed. A console that throws must not leave the form locked. */
function logCreateFailure(url: string, cause: unknown): void {
  try {
    console.error(`Failed to create a work item (POST ${url}):`, cause);
  } catch { /* the caller still returns its outcome */ }
}

/** POSTs one create request. A request or a log that throws gives an outcome, not a rejection. */
export async function sendWorkItemCreate(url: string, body: unknown): Promise<WorkItemCreateOutcome> {
  try {
    const response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    if (response.ok) return { ok: true };
    const failure: WorkItemCreateFailure = { ok: false, status: response.status, detail: errorCode(await readJson(response)) };
    logCreateFailure(url, failure);
    return failure;
  } catch (e) {
    logCreateFailure(url, e);
    return { ok: false, status: null, detail: null };
  }
}

/** The Captain's words for a create that failed. They do not say "refused": the store can fail after it committed the item. */
export function workItemCreateNote(what: 'task' | 'work item', outcome: WorkItemCreateFailure): string {
  if (outcome.status === null) return `Creating the ${what} got no answer from the vessel. The ${what} may still have been created. What you typed is kept.`;
  const detail = outcome.detail ? `: ${outcome.detail}` : '';
  const uncertain = outcome.detail ? '' : ` The ${what} may still have been created.`;
  return `The vessel did not confirm that the ${what} was created (${outcome.status}${detail}).${uncertain} What you typed is kept.`;
}
```

### 3.2 `ui/src/store/useStore.ts`

**US-E1**
SEARCH:
```ts
import { applyLessonEvent } from './useLessonsStore';
```
REPLACE:
```ts
import { applyLessonEvent } from './useLessonsStore';
import { EMPTY_WORK_TAB_FORMS, sendWorkItemCreate, type WorkItemCreateOutcome, type WorkTabForms } from './workTabForms';
```

**US-E2**
SEARCH:
```ts
  updateComposerDraft: (owner: string, update: (draft: ComposerDraft) => ComposerDraft) => void;
```
REPLACE:
```ts
  updateComposerDraft: (owner: string, update: (draft: ComposerDraft) => ComposerDraft) => void;
  // BF-1120: the Work tab's create forms, by agent id. An update that returns null drops the agent's entry.
  workTabForms: ReadonlyMap<string, WorkTabForms>;
  updateWorkTabForms: (agentId: string, update: (forms: WorkTabForms) => WorkTabForms | null) => void;
```

**US-E3**
SEARCH:
```ts
  createWorkItem: (item: { title: string; priority?: number; work_type?: string; assigned_to?: string; description?: string; metadata?: Record<string, unknown>; value_band?: string; stakes?: string }) => Promise<void>;
```
REPLACE:
```ts
  createWorkItem: (item: { title: string; priority?: number; work_type?: string; assigned_to?: string; description?: string; metadata?: Record<string, unknown>; value_band?: string; stakes?: string }) => Promise<WorkItemCreateOutcome>;
```

**US-E4**
SEARCH:
```ts
  createFromTemplate: (templateId: string, variables?: Record<string, string>, overrides?: Record<string, any>) => Promise<void>;
```
REPLACE:
```ts
  createFromTemplate: (templateId: string, variables?: Record<string, string>, overrides?: Record<string, any>) => Promise<WorkItemCreateOutcome>;
```

**US-E5**
SEARCH:
```ts
      drafts.set(owner, update(current));
      return { composerDrafts: drafts };
    });
  },
```
REPLACE:
```ts
      drafts.set(owner, update(current));
      return { composerDrafts: drafts };
    });
  },
  workTabForms: new Map(),
  updateWorkTabForms: (agentId, update) => set((state) => {
    const next = new Map(state.workTabForms);
    const kept = update(next.get(agentId) ?? EMPTY_WORK_TAB_FORMS);
    if (kept) next.set(agentId, kept); else next.delete(agentId);
    return { workTabForms: next };
  }),
```

**US-E6**
SEARCH:
```ts
  createWorkItem: async (item: { title: string; priority?: number; work_type?: string; assigned_to?: string; description?: string; metadata?: Record<string, unknown>; value_band?: string; stakes?: string }) => {
    try {
      const resp = await fetch('/api/work-items', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(item),
      });
      if (!resp.ok) throw new Error(await resp.text());
    } catch (e) {
      console.error('Failed to create work item:', e);
    }
  },
```
REPLACE:
```ts
  createWorkItem: (item) => sendWorkItemCreate('/api/work-items', item),
```

**US-E7**
SEARCH:
```ts
  createFromTemplate: async (templateId: string, variables?: Record<string, string>, overrides?: Record<string, any>) => {
    try {
      const resp = await fetch(`/api/work-items/from-template/${templateId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ variables: variables || {}, overrides: overrides || {} }),
      });
      if (!resp.ok) throw new Error(await resp.text());
    } catch (e) {
      console.error('Failed to create from template:', e);
    }
  },
```
REPLACE:
```ts
  createFromTemplate: (templateId, variables, overrides) => sendWorkItemCreate(
    `/api/work-items/from-template/${templateId}`, { variables: variables || {}, overrides: overrides || {} },
  ),
```

### 3.3 `ui/src/components/profile/ProfileWorkTab.tsx`

**PW-E1**
SEARCH:
```tsx
import type { WorkItemView, BookingView, BookableResourceView, WorkItemTemplateView } from '../../store/types';
```
REPLACE:
```tsx
import type { WorkItemView, BookingView, BookableResourceView } from '../../store/types';
```

**PW-E2**
SEARCH:
```tsx
} from '../../store/workItemReconciliation';
```
REPLACE:
```tsx
} from '../../store/workItemReconciliation';
import {
  EMPTY_TASK_FORM, EMPTY_TEMPLATE_FORM, EMPTY_WORK_TAB_FORMS, withoutUntouchedForms, workItemCreateNote, type WorkTabForms,
} from '../../store/workTabForms';
```

**PW-E3**
SEARCH:
```tsx
  const [showCreate, setShowCreate] = useState(false);
  const [createTitle, setCreateTitle] = useState('');
  const [createPriority, setCreatePriority] = useState(3);
  const [createInstructions, setCreateInstructions] = useState('');
  const [dispatchNow, setDispatchNow] = useState(true);
  const [showTemplatePicker, setShowTemplatePicker] = useState(false);
  const [selectedTemplate, setSelectedTemplate] = useState<WorkItemTemplateView | null>(null);
  const [templateVars, setTemplateVars] = useState<Record<string, string>>({});
```
REPLACE:
```tsx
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
```

**PW-E4**
SEARCH:
```tsx
  useFocusReturnOnClose(showCreate, () => createRef.current);
```
REPLACE:
```tsx
  useFocusReturnOnClose(taskOpen, () => createRef.current);
```

**PW-E5**
SEARCH:
```tsx
  useFocusReturnOnClose(showTemplatePicker, () => templateRef.current ?? titleRef.current);
```
REPLACE:
```tsx
  useFocusReturnOnClose(templateOpen, () => templateRef.current ?? titleRef.current);
```

**PW-E6**
SEARCH:
```tsx
  const handleCreate = useCallback(async () => {
    if (!createTitle.trim()) return;
    await createWorkItem({
      title: createTitle.trim(),
      priority: createPriority,
      work_type: 'task',
      assigned_to: agentUuid,
      description: createInstructions.trim() || undefined,
      // AD-834: dispatch flag activates WorkItemRouter -> assigned agent.
      metadata: dispatchNow ? { dispatchable: true } : undefined,
    });
    setCreateTitle('');
    setCreatePriority(3);
    setCreateInstructions('');
    setDispatchNow(true);
    setShowCreate(false);
  }, [createTitle, createPriority, createInstructions, dispatchNow, agentUuid, createWorkItem]);

  const handleTemplateCreate = useCallback(async () => {
    if (!selectedTemplate) return;
    await createFromTemplate(selectedTemplate.template_id, templateVars, { assigned_to: agentUuid });
    setSelectedTemplate(null);
    setTemplateVars({});
    setShowTemplatePicker(false);
  }, [selectedTemplate, templateVars, agentUuid, createFromTemplate]);
```
REPLACE:
```tsx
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
```

**PW-E7**
SEARCH:
```tsx
  const actionBtnStyle: React.CSSProperties = {
```
REPLACE:
```tsx
  const createNoteStyle: React.CSSProperties = { color: '#f08b8b', fontSize: 10, marginBottom: 6, overflowWrap: 'anywhere' };

  const actionBtnStyle: React.CSSProperties = {
```

**PW-E8**
SEARCH:
```tsx
        {!showCreate ? (
          <>
            <button ref={createRef} onClick={() => setShowCreate(true)} style={{
```
REPLACE:
```tsx
        {!taskOpen ? (
          <>
            <button ref={createRef} onClick={() => patchForms({ taskOpen: true })} style={{
```

**PW-E9**
SEARCH:
```tsx
            <button ref={templateRef} onClick={() => setShowTemplatePicker(!showTemplatePicker)} style={{
```
REPLACE:
```tsx
            <button ref={templateRef} onClick={() => patchForms({ templateOpen: !templateOpen })} style={{
```

**PW-E10**
SEARCH:
```tsx
            onKeyDown={(e) => { if (e.key === 'Escape' && !e.defaultPrevented) { e.preventDefault(); setShowCreate(false); } }}
```
REPLACE:
```tsx
            onKeyDown={(e) => { if (e.key === 'Escape' && !e.defaultPrevented) { e.preventDefault(); closeTaskForm(); } }}
```

**PW-E11**
SEARCH:
```tsx
              value={createTitle} onChange={e => setCreateTitle(e.target.value)}
```
REPLACE:
```tsx
              value={title} readOnly={taskSending} onChange={e => patchForms({ title: e.target.value })}
```

**PW-E12**
SEARCH:
```tsx
              value={createInstructions} onChange={e => setCreateInstructions(e.target.value)}
```
REPLACE:
```tsx
              value={instructions} readOnly={taskSending} onChange={e => patchForms({ instructions: e.target.value })}
```

**PW-E13**
SEARCH:
```tsx
              <select value={createPriority} onChange={e => setCreatePriority(Number(e.target.value))}
```
REPLACE:
```tsx
              <select value={priority} disabled={taskSending} onChange={e => patchForms({ priority: Number(e.target.value) })}
```

**PW-E14**
SEARCH:
```tsx
                <input type="checkbox" checked={dispatchNow} onChange={e => setDispatchNow(e.target.checked)}
```
REPLACE:
```tsx
                <input type="checkbox" checked={dispatchNow} disabled={taskSending} onChange={e => patchForms({ dispatchNow: e.target.checked })}
```

**PW-E15**
SEARCH:
```tsx
              <button onClick={handleCreate} style={{ ...actionBtnStyle, color: '#50b0a0', borderColor: 'rgba(80,176,160,0.3)' }}>Create</button>
              <button onClick={() => setShowCreate(false)} style={actionBtnStyle}>Cancel</button>
            </div>
          </div>
        )}
      </div>
```
REPLACE:
```tsx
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
```

**PW-E16**
SEARCH:
```tsx
      {showTemplatePicker && (
```
REPLACE:
```tsx
      {templateOpen && (
```

**PW-E17**
SEARCH:
```tsx
              if (selectedTemplate) setSelectedTemplate(null); else setShowTemplatePicker(false);
```
REPLACE:
```tsx
              if (template) leaveTemplate(); else patchForms({ templateOpen: false });
```

**PW-E18**
SEARCH:
```tsx
          {!selectedTemplate ? (
```
REPLACE:
```tsx
          {!template ? (
```

**PW-E19**
SEARCH:
```tsx
                <button key={t.template_id} onClick={() => { setSelectedTemplate(t); setTemplateVars({}); }}
```
REPLACE:
```tsx
                <button key={t.template_id} onClick={() => patchForms({ template: t, templateVars: {} })}
```

**PW-E20**
SEARCH:
```tsx
              <button onClick={() => setShowTemplatePicker(false)} style={actionBtnStyle}>Cancel</button>
```
REPLACE:
```tsx
              <button onClick={() => patchForms({ templateOpen: false })} style={actionBtnStyle}>Cancel</button>
```

**PW-E21**
SEARCH:
```tsx
              <div style={{ fontSize: 10, color: '#9070c0', fontWeight: 600, marginBottom: 4 }}>{selectedTemplate.name}</div>
              {selectedTemplate.variables.map(v => (
                <input key={v} placeholder={v} value={templateVars[v] || ''} onChange={e => setTemplateVars(prev => ({ ...prev, [v]: e.target.value }))}
```
REPLACE:
```tsx
              <div style={{ fontSize: 10, color: '#9070c0', fontWeight: 600, marginBottom: 4 }}>{template.name}</div>
              {template.variables.map(v => (
                <input key={v} placeholder={v} value={templateVars[v] || ''} onChange={e => patchForms({ templateVars: { ...templateVars, [v]: e.target.value } })}
                  readOnly={templateSending}
```

**PW-E22**
SEARCH:
```tsx
                <button onClick={handleTemplateCreate} style={{ ...actionBtnStyle, color: '#9070c0', borderColor: 'rgba(144,112,192,0.3)' }}>Create</button>
                <button onClick={() => setSelectedTemplate(null)} style={actionBtnStyle}>Back</button>
              </div>
            </div>
          )}
        </div>
      )}
```
REPLACE:
```tsx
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
```

## 4. Tests

**Test files (keys).** A block whose id begins with one of these keys is a test block:

| Test file |
|---|
| T1 `ui/src/components/profile/ProfileWorkTab.create.test.tsx` |
| T2 `ui/src/components/profile/__tests__/AgentProfilePanel.escapeTabs.ad1308s2.test.tsx` |

**Stages.** Stage `tests` is the blocks annotated `(M1)`, and stage `final` is every block.
- stage `tests` = T1-E1, T1-E2, T1-E3, T1-E4, T2-E1, T2-E2;
- stage `final` = every block (adding WF, US-E1 to US-E7, PW-E1 to PW-E22).

**Harness notes.**
- T1's new cases use the store's own `createWorkItem` and `createFromTemplate` with a stubbed `fetch`. W-C1, W-C2, W-P1, W-L1, W-T1 and W-T2 submit a create from the form and read the form after the answer. W-C3 calls the store action and reads its outcome. W-L2 and W-L3 submit nothing: they are lifecycle cases. T2's use the real `AgentProfilePanel`.
- "Leaving" in T1 is `cleanup()`, which unmounts the tab. "Coming back" is a new `render`.
- An error with a reason has the shape of the routes' own errors (§1 item 4). The error with no reason is a plain-text 500, the shape of an unhandled server error.
- W-P1, W-L1, W-T1 and W-T2 hold a request. The press that starts it is inside the `try`, and the `finally` releases it.
- T1-E2 and T2-E1 empty the slice before each case, so text typed in one case does not reach the next. On the base the key is unused.

| Case | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|
| W-C1 (3 rows) | red | premise: one POST with the typed values. `findByTestId('work-task-note')` rejects |
| W-C2 | **green** | none: a success empties and closes the form on the base too |
| W-C3 | red | premise: one POST. The base action's promise rejects, so `resolves` fails |
| W-P1 | red | premise: one POST. `expect(create).toHaveAttribute('aria-busy', 'true')` fails |
| W-L1 | red | premise: one POST. After coming back, `findByTestId('work-task-note')` rejects |
| W-L2 (4 rows) | red | premise: the field holds the change. After coming back, the row's query for its field finds no element (the form is closed) |
| W-L3 | **green** | none: an untouched form closes with the tab on the base too |
| W-T1 | red | premise: one POST with the variable. `expect(topic()).toHaveAttribute('readonly')` fails |
| W-T2 | red | premise: one POST. `expect(create).toHaveAttribute('aria-busy', 'true')` fails |
| W-R1 (3 rows) | red | premise: the title holds the typed text, and the form left with its tab. After coming back, `getByPlaceholderText('Task title...')` finds no element |
| W-R2 | red | premise: the title holds the typed text, and Bravo's room is shown. `expect(titleInput()).toBeNull()` fails: Bravo's room shows the task typed for Alpha |

Totals: 18 new instances (T1 14, T2 4), 16 red, 2 green. W-C2 and W-L3 are green on purpose: they hold what must not change, and §6 R1, R10 and R17 need them.

**Green guards (existing, unchanged):** T1's three AD-834 cases; T2's 6.4-11, 6.4-12 and 6.4-14; `innerLayers.focusReturn.ad1308s3a.test.tsx` (focus on closing each form); `ProfileWorkTab.test.ts` and `WorkBoard.test.ts`, which pin both requests.

### 4.1 `ui/src/components/profile/ProfileWorkTab.create.test.tsx`

**T1-E1 (M1)**
SEARCH:
```tsx
import { render, screen, fireEvent, cleanup } from '@testing-library/react';
import { ProfileWorkTab } from './ProfileWorkTab';
import { useStore } from '../../store/useStore';

const createWorkItem = vi.fn<(item: Record<string, unknown>) => Promise<void>>(
  async () => {},
);
```
REPLACE:
```tsx
import { render, screen, fireEvent, cleanup, waitFor } from '@testing-library/react';
import { ProfileWorkTab } from './ProfileWorkTab';
import type { WorkItemTemplateView } from '../../store/types';
import { useStore } from '../../store/useStore';

const createWorkItem = vi.fn<(item: Record<string, unknown>) => Promise<{ ok: true }>>(
  async () => ({ ok: true }),
);
```

**T1-E2 (M1)**
SEARCH:
```tsx
    workTemplates: [],
    createWorkItem,
```
REPLACE:
```tsx
    workTemplates: [],
    workTabForms: new Map(),
    createWorkItem,
```

**T1-E3 (M1)**
SEARCH:
```tsx
function openCreateForm() {
```
REPLACE:
```tsx
function template(id: string, name: string, variables: string[]): WorkItemTemplateView {
  return {
    template_id: id, name, description: '', work_type: 'task', title_pattern: name, category: 'ops',
    estimated_tokens: 0, default_priority: 3, tags: [], default_steps: [], variables, ttl_seconds: 0,
  };
}

function openCreateForm() {
```

**T1-E4 (M1)**
SEARCH:
```tsx
    const payload = createWorkItem.mock.calls[0][0];
    expect(payload.metadata).toBeUndefined();
  });
});
```
REPLACE:
```tsx
    const payload = createWorkItem.mock.calls[0][0];
    expect(payload.metadata).toBeUndefined();
  });
});

describe('ProfileWorkTab create forms keep what was typed (BF-1120, #2034 F84)', () => {
  const TITLE = 'Summarize the report';
  const INSTRUCTIONS = 'Read q3.pdf';
  const posts = vi.fn<(url: string, body: unknown) => Promise<Response>>();

  const title = () => screen.getByPlaceholderText('Task title...');
  const instructions = () => screen.getByPlaceholderText(/Describe what the agent should do/);
  const topic = () => screen.getByPlaceholderText('topic');
  const mountTab = () => render(<ProfileWorkTab agentId="agent-1" />);

  beforeEach(() => {
    posts.mockReset();
    vi.spyOn(console, 'error').mockImplementation(() => {});
    // The store's own create actions: these cases answer the request itself.
    useStore.setState({
      createWorkItem: useStore.getInitialState().createWorkItem,
      workTemplates: [template('tpl-weekly', 'Weekly report', ['topic']), template('tpl-health', 'Crew health check', [])],
    });
    global.fetch = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => (init?.method === 'POST'
      ? posts(String(url), JSON.parse(String(init.body)))
      : Response.json({ work_items: [], count: 0 }))) as unknown as typeof fetch;
  });

  function typeTask(): void {
    openCreateForm();
    fireEvent.change(title(), { target: { value: TITLE } });
    fireEvent.change(instructions(), { target: { value: INSTRUCTIONS } });
    fireEvent.change(screen.getByDisplayValue('P3'), { target: { value: '1' } });
    fireEvent.click(screen.getByRole('checkbox'));
  }

  function expectTypedTask(): void {
    expect(title()).toHaveValue(TITLE);
    expect(instructions()).toHaveValue(INSTRUCTIONS);
    expect(screen.getByDisplayValue('P1')).toBeInTheDocument();
    expect(screen.getByRole('checkbox')).not.toBeChecked();
  }

  /** The next POST stays unanswered until the returned function is called. */
  function holdNextPost(): (answer: Response) => void {
    let release!: (answer: Response) => void;
    posts.mockReturnValueOnce(new Promise<Response>((resolve) => { release = resolve; }));
    return release;
  }

  it.each([
    ['an error with a reason', () => Response.json({ detail: 'Workforce engine not enabled' }, { status: 503 }),
      'The vessel did not confirm that the task was created (503: Workforce engine not enabled). What you typed is kept.'],
    ['an error with no reason', () => new Response('Internal Server Error', { status: 500 }),
      'The vessel did not confirm that the task was created (500). The task may still have been created. What you typed is kept.'],
    ['no answer', () => { throw new TypeError('Failed to fetch'); },
      'Creating the task got no answer from the vessel. The task may still have been created. What you typed is kept.'],
  ] as Array<[string, () => Response, string]>)('W-C1 a failed create says why and keeps the typed task: %s', async (_name, answer, text) => {
    posts.mockImplementation(async () => answer());
    typeTask();
    fireEvent.click(screen.getByText('Create'));
    expect(posts.mock.calls).toEqual([['/api/work-items', {
      title: TITLE, priority: 1, work_type: 'task', assigned_to: 'agent-1', description: INSTRUCTIONS,
    }]]);

    expect((await screen.findByTestId('work-task-note')).textContent).toBe(text);
    expectTypedTask();

    // Cancel puts the note away and keeps the text.
    fireEvent.click(screen.getByText('Cancel'));
    expect(screen.queryByTestId('work-task-note')).toBeNull();
    fireEvent.click(screen.getByText('+ Create Task'));
    expectTypedTask();
  });

  it('W-C2 a create that succeeds empties and closes the form', async () => {
    posts.mockImplementation(async () => Response.json({ work_item: {} }));
    typeTask();
    fireEvent.click(screen.getByText('Create'));
    expect(posts).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(screen.queryByPlaceholderText('Task title...')).toBeNull());

    fireEvent.click(screen.getByText('+ Create Task'));
    expect(title()).toHaveValue('');
    expect(instructions()).toHaveValue('');
    expect(screen.getByDisplayValue('P3')).toBeInTheDocument();
    expect(screen.getByRole('checkbox')).toBeChecked();
  });

  it('W-C3 a console that throws does not change the outcome of a failed create', async () => {
    const log = vi.spyOn(console, 'error').mockImplementation(() => { throw new Error('console'); });
    posts.mockImplementation(async () => Response.json({ detail: 'Workforce engine not enabled' }, { status: 503 }));
    const outcome = useStore.getState().createWorkItem({ title: TITLE });
    expect(posts).toHaveBeenCalledTimes(1);
    await expect(outcome).resolves.toEqual({ ok: false, status: 503, detail: 'Workforce engine not enabled' });
    expect(log).toHaveBeenCalled();
  });

  it('W-P1 while a create runs, the form is locked and a second press sends nothing', async () => {
    const release = holdNextPost();
    typeTask();
    const create = screen.getByText('Create');
    try {
      fireEvent.click(create);
      expect(posts).toHaveBeenCalledTimes(1);
      expect(create).toHaveAttribute('aria-busy', 'true');
      expect(title()).toHaveAttribute('readonly');
      expect(instructions()).toHaveAttribute('readonly');
      expect(screen.getByDisplayValue('P1')).toBeDisabled();
      expect(screen.getByRole('checkbox')).toBeDisabled();

      fireEvent.click(create);
      expect(posts).toHaveBeenCalledTimes(1);
    } finally {
      release(Response.json({ work_item: {} }));
    }
    await waitFor(() => expect(screen.queryByPlaceholderText('Task title...')).toBeNull());
  });

  it('W-L1 a create that fails after the tab has gone is shown on the next visit, with the typed task', async () => {
    const release = holdNextPost();
    typeTask();
    try {
      fireEvent.click(screen.getByText('Create'));
      expect(posts).toHaveBeenCalledTimes(1);
      cleanup();
    } finally {
      release(Response.json({ detail: 'Workforce engine not enabled' }, { status: 503 }));
    }
    mountTab();
    expect((await screen.findByTestId('work-task-note')).textContent)
      .toBe('The vessel did not confirm that the task was created (503: Workforce engine not enabled). What you typed is kept.');
    expectTypedTask();
  });

  it.each([
    ['the title', () => { fireEvent.change(title(), { target: { value: TITLE } }); },
      () => { expect(title()).toHaveValue(TITLE); }],
    ['the instructions', () => { fireEvent.change(instructions(), { target: { value: INSTRUCTIONS } }); },
      () => { expect(instructions()).toHaveValue(INSTRUCTIONS); }],
    ['the priority', () => { fireEvent.change(screen.getByDisplayValue('P3'), { target: { value: '1' } }); },
      () => { expect(screen.getByDisplayValue('P1')).toBeInTheDocument(); }],
    ['the dispatch flag', () => { fireEvent.click(screen.getByRole('checkbox')); },
      () => { expect(screen.getByRole('checkbox')).not.toBeChecked(); }],
  ] as Array<[string, () => void, () => void]>)('W-L2 a form with one change is still there on the next visit: %s', (_name, change, check) => {
    openCreateForm();
    change();
    check();
    cleanup();
    mountTab();
    check();
  });

  it('W-L3 a form with nothing typed closes when the tab goes', () => {
    openCreateForm();
    expect(title()).toBeInTheDocument();
    cleanup();
    mountTab();
    expect(screen.getByText('+ Create Task')).toBeInTheDocument();
    expect(screen.queryByPlaceholderText('Task title...')).toBeNull();
  });

  it('W-T1 a failed create from a template says why and keeps the typed variable, also after the tab has gone', async () => {
    const release = holdNextPost();
    mountTab();
    fireEvent.click(screen.getByText('From Template'));
    fireEvent.click(screen.getByText('Weekly report'));
    fireEvent.change(topic(), { target: { value: 'Q3' } });
    try {
      fireEvent.click(screen.getByText('Create'));
      expect(posts.mock.calls).toEqual([['/api/work-items/from-template/tpl-weekly', {
        variables: { topic: 'Q3' }, overrides: { assigned_to: 'agent-1' },
      }]]);
      expect(topic()).toHaveAttribute('readonly');
    } finally {
      release(Response.json({ detail: "Template 'tpl-weekly' not found" }, { status: 404 }));
    }
    const text = "The vessel did not confirm that the work item was created (404: Template 'tpl-weekly' not found). What you typed is kept.";
    expect((await screen.findByTestId('work-template-note')).textContent).toBe(text);
    expect(topic()).toHaveValue('Q3');

    cleanup();
    mountTab();
    expect(topic()).toHaveValue('Q3');
    expect(screen.getByTestId('work-template-note').textContent).toBe(text);

    fireEvent.click(screen.getByText('Back'));
    expect(screen.queryByTestId('work-template-note')).toBeNull();
    expect(screen.queryByPlaceholderText('topic')).toBeNull();
  });

  it('W-T2 a running create from a template with no variables is still running on the next visit, and sends once', async () => {
    const release = holdNextPost();
    mountTab();
    fireEvent.click(screen.getByText('From Template'));
    fireEvent.click(screen.getByText('Crew health check'));
    const create = screen.getByText('Create');
    try {
      fireEvent.click(create);
      expect(posts).toHaveBeenCalledTimes(1);
      expect(create).toHaveAttribute('aria-busy', 'true');

      cleanup();
      mountTab();
      fireEvent.click(screen.getByText('Creating…'));
      expect(posts).toHaveBeenCalledTimes(1);
      fireEvent.click(screen.getByText('Back'));
      expect(screen.getByText('Creating…')).toBeInTheDocument();
    } finally {
      release(Response.json({ work_item: {} }));
    }
    await waitFor(() => expect(screen.queryByText('Back')).toBeNull());
    expect(screen.queryByText('Crew health check')).toBeNull();
  });
});
```

### 4.2 `ui/src/components/profile/__tests__/AgentProfilePanel.escapeTabs.ad1308s2.test.tsx`

**T2-E1 (M1)**
SEARCH:
```tsx
    composerDrafts: new Map(),
```
REPLACE:
```tsx
    composerDrafts: new Map(),
    workTabForms: new Map(),
```

**T2-E2 (M1)**
SEARCH:
```tsx
    expect(screen.queryByLabelText('Captain revision note')).toBeNull();
    expect(roomIsOpen()).toBe(true);
  });
});
```
REPLACE:
```tsx
    expect(screen.queryByLabelText('Captain revision note')).toBeNull();
    expect(roomIsOpen()).toBe(true);
  });
});

describe('the crew room keeps a typed task for its own agent (BF-1120, #2034 F84)', () => {
  const titleInput = () => screen.queryByPlaceholderText('Task title...');

  async function typeTaskForAlpha(user: ReturnType<typeof userEvent.setup>): Promise<void> {
    render(<AgentProfilePanel />);
    openRoom();
    await user.click(screen.getByRole('button', { name: 'Work' }));
    await user.click(screen.getByRole('button', { name: '+ Create Task' }));
    await user.type(screen.getByPlaceholderText('Task title...'), 'Draft the report');
    expect(screen.getByPlaceholderText('Task title...')).toHaveValue('Draft the report');
  }

  it.each([
    ['Close', 'Close profile'],
    ['Minimize', 'Minimize profile'],
    ['another tab', 'Profile'],
  ])('W-R1 a typed task is still there after leaving the tab: %s', async (_name, control) => {
    const user = userEvent.setup();
    await typeTaskForAlpha(user);
    await user.click(screen.getByRole('button', { name: control }));
    expect(titleInput()).toBeNull();

    openRoom();
    await user.click(screen.getByRole('button', { name: 'Work' }));
    expect(screen.getByPlaceholderText('Task title...')).toHaveValue('Draft the report');
  });

  it("W-R2 another agent's room does not show the task typed for this one, which is there on return", async () => {
    const user = userEvent.setup();
    useStore.setState({ agents: new Map([[ALPHA, agent(ALPHA, 'Alpha')], ['bravo', agent('bravo', 'Bravo')]]) });
    await typeTaskForAlpha(user);

    act(() => { navigate({ kind: 'crew', agentId: 'bravo' }); });
    expect(screen.getByRole('region', { name: 'Bravo' })).toBeInTheDocument();
    expect(titleInput()).toBeNull();
    // Bravo's room is on its Work tab, so the form could have been here.
    expect(screen.getByRole('button', { name: '+ Create Task' })).toBeInTheDocument();

    openRoom();
    expect(room()).toBeInTheDocument();
    expect(screen.getByPlaceholderText('Task title...')).toHaveValue('Draft the report');
  });
});
```

## 5. Enumeration (for the reviewer)

- **Callers of `createWorkItem` and `createFromTemplate`** (Absence A1): `ProfileWorkTab.tsx:110`, `:128` and `WorkBoard.tsx:478`, `:499`. The Work Board ignores the outcome, so its behaviour is the base's (§9 row 1).
- **Mounts of `ProfileWorkTab`:** `AgentProfilePanel.tsx:885` only.
- **Tests that mount it for real:** T1, T2, `AgentProfilePanel.avatarPlacement.test.tsx` (it chooses Work, then Chat, so the new cleanup runs), `innerLayers.focusReturn.ad1308s3a.test.tsx`, `ad1192OwnedWorkSurfaces.test.tsx`, `WorkStateReconciliation.issue1375.test.tsx`. No test that replaces the whole store mounts it (Absence A3).
- **Text readers:** no direct `?raw` import of `ProfileWorkTab.tsx` or `useStore.ts`. The one glob that reads them as text, and the new module with them, is `singleEntry.guard.ad1308.test.ts:9-12`, which is in Run A (Absence A2).

## 6. Mutation table (orchestrator campaign, guarded runner, one worker)

**Rules:** each `old` is one line and occurs once in its file at stage `final`. In this table, `\|` stands for `|`. The baseline passes first, and the file is restored after every row. Each row runs only its killer's test file. Record the base tree and each mutated file's sha256: this is the campaign of record.

**Files:** `wf` = `workTabForms.ts`; `us` = `useStore.ts`; `pw` = `ProfileWorkTab.tsx`. The W-R case is in T2, the others in T1.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| R1 | wf | `    if (response.ok) return { ok: true };` | (an empty line) | W-C2 |
| R2 | wf | `` if (outcome.status === null) return `Creating the ${what} got no answer from the vessel. The ${what} may still have been created. What you typed is kept.`; `` (2 leading spaces) | (an empty line) | W-C1 (no answer) |
| R3 | wf | `` const detail = outcome.detail ? `: ${outcome.detail}` : ''; `` (2 leading spaces) | `  const detail = '';` | W-C1 (an error with a reason) |
| R4 | wf | `  const keepsTask = forms.title !== '' \|\| forms.instructions !== ''` | `  const keepsTask = forms.instructions !== ''` | W-L2 (the title) |
| R5 | wf | `  const keepsTask = forms.title !== '' \|\| forms.instructions !== ''` | `  const keepsTask = forms.title !== ''` | W-L2 (the instructions) |
| R6 | wf | `    \|\| forms.priority !== EMPTY_TASK_FORM.priority \|\| !forms.dispatchNow;` | `    \|\| !forms.dispatchNow;` | W-L2 (the priority) |
| R7 | wf | `    \|\| forms.priority !== EMPTY_TASK_FORM.priority \|\| !forms.dispatchNow;` | `    \|\| forms.priority !== EMPTY_TASK_FORM.priority;` | W-L2 (the dispatch flag) |
| R8 | wf | `  const keepsTemplate = forms.templateSending \|\| Object.values(forms.templateVars).some((value) => value !== '');` | `  const keepsTemplate = Object.values(forms.templateVars).some((value) => value !== '');` | W-T2 |
| R9 | wf | `  const keepsTemplate = forms.templateSending \|\| Object.values(forms.templateVars).some((value) => value !== '');` | `  const keepsTemplate = forms.templateSending;` | W-T1 |
| R10 | us | `    if (kept) next.set(agentId, kept); else next.delete(agentId);` | `    if (kept) next.set(agentId, kept);` | W-L3 |
| R11 | pw | `  } = useStore(s => s.workTabForms.get(agentId)) ?? EMPTY_WORK_TAB_FORMS;` | `  } = useStore(s => s.workTabForms.values().next().value) ?? EMPTY_WORK_TAB_FORMS;` | W-R2 |
| R12 | pw | `    if (!title.trim() \|\| taskSending) return;` | `    if (!title.trim()) return;` | W-P1 |
| R13 | pw | `                aria-disabled={taskSending \|\| undefined} aria-busy={taskSending \|\| undefined}` | (an empty line) | W-P1 |
| R14 | pw | `              value={title} readOnly={taskSending} onChange={e => patchForms({ title: e.target.value })}` | `              value={title} onChange={e => patchForms({ title: e.target.value })}` | W-P1 |
| R15 | pw | `              value={instructions} readOnly={taskSending} onChange={e => patchForms({ instructions: e.target.value })}` | `              value={instructions} onChange={e => patchForms({ instructions: e.target.value })}` | W-P1 |
| R16 | pw | `    patchForms(outcome.ok ? EMPTY_TASK_FORM : { taskSending: false, taskNote: workItemCreateNote('task', outcome) });` | `    patchForms(EMPTY_TASK_FORM);` | W-C1, W-L1 |
| R17 | pw | `    patchForms(outcome.ok ? EMPTY_TASK_FORM : { taskSending: false, taskNote: workItemCreateNote('task', outcome) });` | `    patchForms(outcome.ok ? { taskSending: false } : { taskSending: false, taskNote: workItemCreateNote('task', outcome) });` | W-C2, W-P1 |
| R18 | pw | `      {taskNote && (` | `      {false && (` | W-C1 |
| R19 | pw | `  const closeTaskForm = () => patchForms({ taskOpen: false, taskNote: null });` | `  const closeTaskForm = () => patchForms({ taskOpen: false });` | W-C1 (after Cancel) |
| R20 | pw | `  useEffect(() => () => updateWorkTabForms(agentId, withoutUntouchedForms), [agentId, updateWorkTabForms]);` | (an empty line) | W-L3 |
| R21 | pw | `              <select value={priority} disabled={taskSending} onChange={e => patchForms({ priority: Number(e.target.value) })}` | `              <select value={priority} onChange={e => patchForms({ priority: Number(e.target.value) })}` | W-P1 |
| R22 | pw | `                <input type="checkbox" checked={dispatchNow} disabled={taskSending} onChange={e => patchForms({ dispatchNow: e.target.checked })}` | `                <input type="checkbox" checked={dispatchNow} onChange={e => patchForms({ dispatchNow: e.target.checked })}` | W-P1 |
| R23 | pw | `    if (!template \|\| templateSending) return;` | `    if (!template) return;` | W-T2 |
| R24 | pw | `    if (!templateSending) patchForms({ template: null, templateVars: {}, templateNote: null });` | `    patchForms({ template: null, templateVars: {}, templateNote: null });` | W-T2 |
| R25 | pw | `                  readOnly={templateSending}` | (an empty line) | W-T1 |
| R26 | pw | `                  aria-disabled={templateSending \|\| undefined} aria-busy={templateSending \|\| undefined}` | (an empty line) | W-T2 |
| R27 | pw | `    patchForms(outcome.ok ? EMPTY_TEMPLATE_FORM : { templateSending: false, templateNote: workItemCreateNote('work item', outcome) });` | `    patchForms({ templateSending: false });` | W-T1, W-T2 |
| R28 | pw | `      {templateNote && (` | `      {false && (` | W-T1 |
| R29 | wf | `  } catch { /* the caller still returns its outcome */ }` | `  } finally { /* the caller still returns its outcome */ }` | W-C3 |
| R30 | wf | `` const uncertain = outcome.detail ? '' : ` The ${what} may still have been created.`; `` (2 leading spaces) | `  const uncertain = '';` | W-C1 (an error with no reason) |

**No rows** for: imports, comments and styles; the console line (a diagnostic); the clearing of an earlier note when a create starts (`taskNote: null` and `templateNote: null` in the first patch of each handler), which no case reads after a second press; the focus hooks' arguments (`innerLayers.focusReturn.ad1308s3a.test.tsx` holds them).

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB; never `ConsultedEvidence.test.tsx`, `IntentSurface.bf812.test.tsx` or `BridgeFaults.test.tsx`)

**Run M1 (2 files):**
- `src/components/profile/ProfileWorkTab.create.test.tsx`
- `src/components/profile/__tests__/AgentProfilePanel.escapeTabs.ad1308s2.test.tsx`

**Run A (11 files):**
- the two Run M1 files
- `src/components/profile/__tests__/innerLayers.focusReturn.ad1308s3a.test.tsx`
- `src/__tests__/AgentProfilePanel.avatarPlacement.test.tsx`
- `src/__tests__/ad1192OwnedWorkSurfaces.test.tsx`
- `src/__tests__/WorkStateReconciliation.issue1375.test.tsx`
- `src/__tests__/ProfileWorkTab.test.ts`
- `src/__tests__/WorkBoard.test.ts`
- `src/__tests__/WorkBoard.ad1321.test.tsx`
- `src/__tests__/useStore.test.ts`
- `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`

The peak memory of Run A is not measured. If it hits the cap, split it in two and report it.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's stage lists, then §3's | Apply stage `tests`, then stage `final`. Each SEARCH matches exactly once, ignoring leading whitespace. Each §6 `old` occurs once at stage `final`. Type-check the emitted files in a scratch tree. | the base tree; each stage's sha256 |
| M1 | Builder | T1-E1 to T1-E4, T2-E1, T2-E2 | Run M1 on the base. §4's table must hold: 16 red at the named assertions, 2 green, and every existing case green. Any departure is a hard stop. | each case's result and first failing assertion |
| M2 | Builder | WF, US-E1 to US-E7, PW-E1 to PW-E22 | Run A: all green. | the run's counts; the five files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6 | the campaign of record |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11 | the whole-suite count; the tracking |

- Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
- No `git stash`; stage by path. No `tsc` while a gate runs.
- If a mutated file, T1 or T2 changes after the campaign, rerun the rows it affects.

## 8. What does not change

- Both requests' URL, method, headers and body, and the servers' routes.
- `chatDrafts`, `composerDrafts` and their readers.
- The Work Board: it awaits the same actions and ignores their outcome.
- Cancel and Escape hide the Create Task form and keep its text, as on the base. To discard a draft, the Captain empties the fields.
- Pressing Create with no title still does nothing.
- **At idle:** a tab whose forms were not touched renders the base's markup, and an open form with nothing typed closes when the tab goes. The store gains one empty map. §12 measures the markup.
- **What is new when something was typed:** the form is shown again, with its text, on the next visit to that agent's Work tab, if it was shown when the tab went. After a Cancel it stays hidden, with its text. Where focus goes on that visit is not promised, and no case asserts it: the title field keeps the base's `autoFocus`, and a room that opens focuses its composer or its heading (`AgentProfilePanel.tsx:377-387`).
- A failure that arrives while the tab is gone is shown on the next visit to that agent's Work tab, not elsewhere.
- A create the vessel never answers keeps its form locked until the browser gives up.

## 9. Follow-ups

**Settled here:** the Work tab's two forms of #2034 F84, and their failed creates.

**F84 stays unticked.** Other in-room forms still hold typed text in component state. Amend its row with: the voice revision note (`ProfileInfoTab.tsx:100`), the avatar revision note (`CrewAvatarPopout.tsx:131`), Start Work's goal and criteria (`WorkspaceFilesRail.tsx:207-208`), the step-repair text (`TodosList.tsx:137`, `:405`) and the room title (`GroupChatHeader.tsx:38`). How each behaves on every trigger was not traced.

**New rows to file on #2034** (after a duplicate search):
1. The Work Board's quick create and template create empty and close their form after a failure, with no word (`WorkBoard.tsx:476-489`, `:497-503`). After this change the outcome is there to read.
2. **For the main lane, after an HXI step:** `POST /api/work-items` and `POST /api/work-items/from-template/{template_id}` (`workforce.py:216`, `:188`) declare no `Depends(require_crew_scope)`. A dispatchable work item starts an agent's work. Same class and order as F277.
3. The Work tab's Reassign, Cancel and Retry only log a failure (`moveWorkItem` and `assignWorkItem`, `useStore.ts:2976`, `:2989`).
4. Create with instructions but no title does nothing and says nothing (`ProfileWorkTab.tsx:109`).
5. **For the main lane:** a create whose row is committed answers an error when the snapshot refresh after it raises (`src/probos/workforce.py:7785`). A retry can then make a second item.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1120 (#2034 F84 in part), UI only. Contract: `prompts/bf-1120-work-tab-create-forms-keep-what-was-typed.md`, section 2.
>
> **Verify these properties:**
> 1. The tab reads and writes only its own `agentId`'s entry, and an answer is applied to the agent whose form sent the request, also after the tab unmounted or changed agent.
> 2. `sendWorkItemCreate` returns an outcome also when `console.error` throws. `status` is `null` when no `Response` was obtained (the fetch rejected, or the request could not be prepared). Both requests are the base's.
> 3. A success empties and closes only its own form. A failure keeps every typed value of its form and sets its note. "What you typed is kept" is true whenever a note shows.
> 4. While a create runs, its fields cannot change and no second request starts, from a press or from Enter in a template variable.
> 5. When the tab goes, a form with nothing typed closes, except a template form whose create is running. A form with any of §2 item 7's values stays.
> 6. The Work Board's behaviour is unchanged.
> 7. In `useStore.ts` only the seven blocks of §3.2 change.
> 8. Each new case asserts its premise first, and every held request is released in a `finally`.
> 9. No file outside §0's list changes, apart from §11's tracking files.
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`)

**Before step 3:** `grep -c -F "### BF-1120 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` (M1's results, the run counts, the campaign of record, §12's idle check, any departures).
2. **`PROGRESS.md`:** a new top entry with the host's local date. Heading: `**BF-1120 (<date>), #2034 F84 in part -- the Work tab's create forms keep what was typed, per agent, and say why a create failed.**` Bullets: cause (§1, the carry-over to another agent included), change (§2; the Captain rebuilds `ui/dist`, no restart), tests, reach (validated in jsdom; live reach not measured), the contract path. The word `open` must not be in the heading's first 120 characters.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1120 -- the Work tab's create forms belong to their agent (`<date>`, #2034 F84)
   - **The rule.** What is typed in the Work tab's create forms is kept in the page's store by agent id. It outlives the tab and the room, not a page reload. It goes when its create succeeds, when the Captain empties it, or, for a template, when he leaves the template by Back or Escape. A failed create keeps the text and shows the HTTP status, with the reason when the answer carries one, or that no answer came. With no reason or no answer, the note adds that the item may still have been created. When the tab goes, a form with nothing typed closes, except a template whose create is running.
   - **Why.** The text lived in the tab, so leaving the tab lost it, another agent's room inherited it and would have assigned the task to that agent, and a failed create cleared it with no word.
   - **Rejected.** A question before leaving; a `key` on the tab (it still loses the text); emptying the entry when the room closes.
4. **`docs/development/roadmap.md`** and **`docs/research/reference-projects.md`:** no row.
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`; then `--check` exits 0.
6. **One documents commit,** staged by path, before the merge.
7. **#2034, after the merge:** amend F84 (§9), file §9's rows after a duplicate search, and comment with the pull request and the merge commit.

## 12. PR text rules and the live check

**Title (alone):** `HXI: the Work tab's create forms keep what was typed, per crew member, when the Captain leaves the tab or a create fails, and say why it failed`
**Title (one pull request with BF-1119):** the shared title in that contract's section 12.

**Body, scan and nightly check:** as in BF-1119's section 12. UI only; the Captain rebuilds `ui/dist` himself; no vessel restart. The last line is `Refs #2034`. No closing line, and none of close, fix or resolve in the title.

**The live check (the Captain, optional).**
- **Prerequisites:** `ui/dist` rebuilt; the page reloaded with Ctrl+Shift+R; the vessel running; two crew members, A and B.
- **Actions:**
  1. Open A's room, choose Work, press + Create Task and type a title. Do not press Create.
  2. Open B's room from the crew list, without closing A's. **Expected:** B's Work tab does not show the title.
  3. Close the room, open A's room again and choose Work. **Expected:** the form is there with the title.
  4. Empty the title and press Cancel.
- **Optional, during a planned restart:** type a title in A's Work tab, stop the vessel with the page open, and press Create. **Expected:** "Creating the task got no answer from the vessel. The task may still have been created. What you typed is kept." What the HXI shows after it loses its socket was not read here. If the room is gone, nothing is attributed.
- **Not visible on demand:** an error answer, and "Creating…".

**Without the Captain:** a scratch Playwright spec (not in `ui/e2e`) on a dev `ui` server. Put two crew agents in the store through `import('/src/store/useStore.ts')`, and set `activeProfileAgent` to open and replace the room.
1. Type a title for A, switch to B, and assert the title is not shown. Switch back and assert it is.
2. Stub `POST /api/work-items` to answer 503 `{"detail":"Workforce engine not enabled"}`. Press Create, and assert the note and the title.

**Idle check (the orchestrator, Chromium, outside any gate window):** on the base and on the candidate, the Work tab's `outerHTML` is equal with both forms closed, with an untouched Create Task form open, and with the template list open. A departure goes to the Architect before the merge.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge.
2. The campaign of record shows every §6 row killed by its named case.
3. `git diff --name-only origin/main...HEAD` lists §0's files, this prompt and §11's tracking files (and BF-1119's, if they share the branch).
4. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1120 -- " DECISIONS.md` prints 1.
5. The broad gate is green with a receipt, and the §12 scan prints nothing.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- [React, Preserving and Resetting State](https://react.dev/learn/preserving-and-resetting-state.md): React keeps a component's state while it is rendered at the same position in the tree, and discards it when it is removed. Both halves are §1's defects: the tab removed (the text is lost), and the tab kept with another agent (the text is carried over). **Absorbed:** the text moves out of the component, to a store entry per agent.
- Internal: `composerDrafts` (`useStore.ts:819-821`), the same pattern for the composer. `confirmWorkItemValueContext`, a store action that returns its outcome. BF-1116: the texts of a refusal and of no answer. AD-1308 S2a: Escape hides the form and keeps its text.
- `docs/research/reference-projects.md`: not examined (UI plumbing; date used 2026-12-23).
- Blind spots settled: the carry-over to another agent; an answer that arrives after the tab is gone; editing a form while its create runs (locked, because a success empties the form); a template with no variables whose create is running when the tab goes.

## 15. Verified Against Codebase (2026-12-23 at `d120cd426`; `ui/` and `src/` read at `refs/review/bf1118-c1`, whose diff against `d120cd426` for those paths is empty)

```
git ls-tree refs/review/bf1118-c1 <files>
  a1806616b20bb29bd32906332dfc925dfa5e9145 ui/src/components/profile/ProfileWorkTab.tsx
  c37ff93e5a21bbba07aa4a656e11cdbc63e061d2 ui/src/store/useStore.ts
  b4db911aac8d451c012354c9674d7d00c5861943 ui/src/components/profile/ProfileWorkTab.create.test.tsx
  3ef2104d595e043d174c3065b34f7b7a39c46f7c ui/src/components/profile/__tests__/AgentProfilePanel.escapeTabs.ad1308s2.test.tsx
  a059017751a407bac67787aca39ff0a4bdfce5c5 ui/src/utils/crewScopeFetch.ts
git diff --stat d120cd426 refs/review/bf1118-c1 -- ui src     (nothing printed)
git log refs/review/bf1118-c1 -5 -- ProfileWorkTab.tsx        newest a9704b764 2026-12-05
git log refs/review/bf1118-c1 -5 -- useStore.ts               newest 4ddcf39fe 2026-12-14
ProfileWorkTab.tsx, crewScopeFetch.ts, overlay.ts, both test files: whole files
useStore.ts 575-594, 812-825, 1940-1964, 2030-2074, 2318-2347, 2925-3099
AgentProfilePanel.tsx 95-345, 372-481 (`if (!agentId || !agent) return null;`), 765-789, 805-894
src/probos/routers/workforce.py 1-240
src/probos/workforce.py 600-639, 7665-7789, 10905-10964, 12060-12189
src/probos/api.py 218-292 (its two exception handlers do not take a ValueError)
WorkBoard.tsx 468-507; innerLayers.focusReturn.ad1308s3a.test.tsx 100-264, 530-561
grep -n -E "<select|<input|fetch\(|>Create<" WorkspaceFolder.tsx     :38 (a fetch) only, so T1's select and checkbox queries are unique
grep -c -F "composerDrafts: new Map()," <T2>                          1
grep -c -F "drafts.set(owner, update(current));" useStore.ts          1
```

### Absence Verified (2026-12-23)

```
A1 CLAIM: the two create actions have four production call sites, two in the Work tab and two in the Work Board
   RUN:   Grep "createWorkItem|createFromTemplate|ProfileWorkTab|work-items/from-template"
          in ui/src, ui/e2e, tests, desktop, scripts, src (ts, tsx, py, js, mjs)
   FOUND: calls in ProfileWorkTab.tsx:110, :128 and WorkBoard.tsx:478, :499; the definitions and types in useStore.ts;
          the mount AgentProfilePanel.tsx:885; the rest are tests and the server's route
   HOLDS: yes
A2 CLAIM: no test imports ProfileWorkTab.tsx or useStore.ts by a direct ?raw; one import.meta.glob reads both as text
   RUN:   Grep "import\.meta\.glob|(NewChatModal|ProfileWorkTab|useStore|threadApi|AddParticipantPopover)(\.tsx?)?\?raw" in ui
          (not node_modules, dist)
   FOUND: ProfileChatTab.threadTranscript.test.tsx:31, :32; singleEntry.guard.ad1308.test.ts:9; callLive.bf1027.test.ts:14
   HOLDS: yes
A3 CLAIM: no test that replaces the whole store mounts the Work tab
   RUN:   Grep "vi\.mock\('.*useStore'" in ui/src
   FOUND: ProfileInfoTab (langFilter, wakePhrase, kokoroCatalogue, volumeSlider), ViewSwitcher.bf604,
          WardRoomThreadList.multiAgent, WorkBoard (ad1321, bf332, bf604), ProfileHealth.ad1312s4
   RUN:   A1's Grep: none of those files names ProfileWorkTab
   HOLDS: yes
A4 CLAIM: no test pins the two replaced console messages
   RUN:   Grep "Failed to create (work item|from template)" in ui/src      FOUND: useStore.ts:3031, :3064 only
   HOLDS: yes
A5 CLAIM: the new names do not exist yet
   RUN:   Grep "workTabForms|updateWorkTabForms|new-chat-status|work-task-note|work-template-note|CreateThreadFailure" in ui/src
   FOUND: no matches
   HOLDS: yes
A6 CLAIM: the two create routes have no crew-scope check
   RUN:   Grep "require_crew_scope" in src/probos/routers/workforce.py
   FOUND: :12 (the import), :442, :558, :601, :629, :695, :743 (the owned-steps routes)
   HOLDS: yes
A7 CLAIM: BF-1120 is free
   RUN:   the commands of BF-1119's Absence A4, and gh search issues "BF-1120"
   FOUND: nothing at or above BF-1119; no title contains BF-1120
   HOLDS: yes (run again before the commit)
```

## Build notes

Written at M3 on 2026-12-23 (the host's local date; the clock times below are UTC) from the tree at `8e5244444` (the branch `fix/bf-1119-bf-1120-hxi-create-forms-20261223`: BF-1120's code is `882af7728`, on top of BF-1119's code `ba0a152bc`, and the last merge brought `origin/main` `7d7d546a6`, the merge of pull request #2242 with BF-1116 and BF-1118), the Builder's report and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (18 new test instances in 2 existing test files, T1 14 and T2 4: 16 red on the base and 2 green by design, W-C2 and W-L3; two test setups gain a line each and one mock gains a return value; 30 mutation rows); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-23 (wave 5 of the HXI queue; Opus 5.6), written against `d120cd426`. The build took two review rounds of the contract: round 1 returned `NOT READY` with eleven findings (one P2, four P3, six P4; `Size findings: 1`), and round 2 `READY` with `Size findings: 0` and nothing to repair.

### What was built

- `1bf9de3ed` BF-1120: the build prompt for the Work tab's create forms (what was typed is kept, per agent, and a failed create says why) (c0)
- `56c35ccdb` BF-1120: the build prompt after review round 1 (an error answer does not say the item was not created, the logging cannot lock the form, and the texts say what the code does) (c1, the candidate of round 2)
- `882af7728` BF-1120: the Work tab's create forms keep what was typed, per agent, when the tab goes or a create fails, and say why it failed (M1 and M2 together)
- `8e5244444` Merge `origin/main` (`7d7d546a6`) into the branch (clean; no file changed on both sides)

The change's own files, `git diff --numstat ba0a152bc 882af7728 -- ui` (BF-1119's code is the commit below it):

```
223	3	ui/src/components/profile/ProfileWorkTab.create.test.tsx
68	48	ui/src/components/profile/ProfileWorkTab.tsx
45	0	ui/src/components/profile/__tests__/AgentProfilePanel.escapeTabs.ad1308s2.test.tsx
17	26	ui/src/store/useStore.ts
90	0	ui/src/store/workTabForms.ts
```

Both create forms are now one entry per agent id in the store (`workTabForms` and `updateWorkTabForms`, seven blocks in `useStore.ts`; the types, the empty values and the request are in the new `workTabForms.ts`). The Work tab reads and writes only its own agent's entry, so what was typed outlives the tab and the room, and another agent's tab does not show it; a page reload still loses it, as it loses the composer's drafts. `createWorkItem` and `createFromTemplate` return an outcome, `{ ok: true }` for a 2xx or `{ ok: false, status, detail }` (`status` is null when no `Response` was obtained: the fetch rejected, or the request could not be prepared; `detail` is the error answer's text or code when its body carries one), and the request is `sendWorkItemCreate`, which logs the failure to the console inside a `try` so that a console that throws does not change the outcome. An answer goes to the entry of the agent whose form sent the request, whether or not the tab is still mounted: a success empties and closes that form; a failure keeps what was typed and shows one note below the form (`work-task-note` or `work-template-note`, `role="alert"`). The notes never say "refused", because an error answer does not say whether the item exists (the store commits the row and then refreshes its snapshot, which can fail): `Creating the <what> got no answer from the vessel. The <what> may still have been created. What you typed is kept.` or `The vessel did not confirm that the <what> was created (<status>: <detail>). What you typed is kept.`, and with no reason `The vessel did not confirm that the <what> was created (<status>). The <what> may still have been created. What you typed is kept.`, where `<what>` is `task` or `work item`. While a create runs its form is locked (the fields are read-only, Create reads `Creating` and the ellipsis character (U+2026) with `aria-busy`, and a press, or Enter in a template variable, sends nothing); Cancel and Escape still hide the Create Task form, and Back and Escape do not leave the template. A note goes when its form's next create starts, when the Create Task form is closed by Cancel or Escape, or when the template is left by Back or Escape. When the tab goes, a form with nothing typed closes, as it did when its state lived in the tab; a form with a typed value (a title, instructions, a priority other than P3, Dispatch switched off, or a filled template variable), and a template form whose create is running, stay. The Work Board's two callers of the actions ignore the outcome, as before; no route, setting or stored value changes, and the failure is still logged to the console.

| File | At the base (`d120cd426`, the working-tree CRLF form) | At `882af7728` (the oracle's stage final) |
|---|---|---|
| `workTabForms.ts` (WF, new) | none | `C9F4CB1BE122EA3BB8302E69039DDB19DCB70C6C8BB860FFC58B7C1035957E58` (4,238 bytes) |
| `useStore.ts` | `862E5C2A4AD5DFC612DE4E8E806D1E71BE005C10364076C2765F89EE76089790` (191,558 bytes) | `B8DAB1D1048DF3EEA4CBAF8F5A00BD66F73B4E8C0CA65BDB342347FDD4EE0EF6` (191,466 bytes) |
| `ProfileWorkTab.tsx` | `6C4EA32FE6E98EB9B663FAE14E28647A3A3B8A1CFCFCAAB446DC626561D39EC9` (22,020 bytes) | `25D96FF501D8422451AC82C99AFA138D1F1C4ABBE84180A9B49483FD46FFF290` (23,743 bytes) |
| `ProfileWorkTab.create.test.tsx` (T1) | `DA42E7F20E2C62CBE73A017E7E15C9DF6700148B032E1452F2B25C25416756DD` (3,024 bytes) | `274724038F4BF77F2EC6FA7C6CD98CF767DEBE512F188A6C2352427B8E7175CE` (13,435 bytes) |
| `AgentProfilePanel.escapeTabs.ad1308s2.test.tsx` (T2) | `D5721C606663C0779112D881B289236B176F209B645E7B5BDA9BE8EF3DC4948F` (13,155 bytes) | `ADB5018AFAED4C79008F4E2C7CE1BC2BBC72B71099F4ADB86330E964BBC982B9` (15,237 bytes) |

The five files equal the files the orchestrator's script emitted from the contract's blocks (`check_blocks_bf1116.py` over `d120cd426`: 29 production blocks (US-E1 to US-E7 and PW-E1 to PW-E22), 6 test-file edit blocks (T1-E1 to T1-E4, T2-E1 and T2-E2) and 1 new file, each SEARCH once, working-tree line endings, CRLF); the orchestrator compared the sha256 of every file after the Builder applied the blocks (all five equal), again when it copied them into the branch's tree, at the staged diff and at the commit. The type-check oracle (`tsc_guarded.ps1`, milestone `bf1120-oracle-r1`, the emitted files over `d120cd426`) exited 0 in 22.0 s (peak 1,433 MB) at 15:09Z.

### Red first (M1) and the focused set (M2)

The guarded runs (`vitest_guarded.ps1` or the base-measurement wrapper over it, one worker, a 1,024 MB cap, `--reporter=verbose`; each row is the run's summary read by the orchestrator from the saved logs in `%TEMP%\hxi-capped`):

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run M1 on the base (the orchestrator, `base-bf1120-m1`, 16.8 s, peak 486 MB; T1 and T2 over `d120cd426`) | scratch tree | 2 | 16 failed, 8 passed (24); 17 `not wrapped in act` lines |
| Run M1 (the Builder, `m1-bf1120-red`, 19.2 s, peak 495 MB; T1 and T2 over the base's production files) | scratch tree at the contracts' commit | 2 | 16 failed, 8 passed (24); the same 16 case ids and first-failure messages as the orchestrator's run; 17 `not wrapped in act` lines |
| Run A on the base (`base-bf1120-A`, 37.9 s, peak 520 MB) | scratch tree | 11 | 159 passed; 20 `not wrapped in act` lines |
| Run A (the Builder, `m2-bf1120-runA`, 44.5 s, peak 485 MB) | `882af7728`'s files | 11 | 177 passed (the base's 159 and the 18); 14 `not wrapped in act` lines |

The 16 red cases are the new instances except W-C2 and W-L3, which are green on the base on purpose (a success empties and closes the form on the base too; an untouched form closes with the tab on the base too: they hold what must not change, and rows R1, R10, R17 and R20 need them); the 8 green are those two and the 6 existing cases of the two files. Each red case passes its premise first and fails at the assertion the contract's section 4 table names: W-C1 x3 (no answer, an error with a reason, an error with no reason) at `findByTestId('work-task-note')` (no element); W-C3 at `resolves` (the base action's promise rejects with the console's error); W-P1 and W-T2 at `aria-busy` (received `null`); W-L1 at `work-task-note` after the tab came back; W-L2 x4 (the title, the instructions, the priority, the dispatch flag) at the field's query after the tab came back, because the form had closed; W-T1 at `toHaveAttribute('readonly')`; W-R1 x3 (Close, Minimize, another tab) at `getByPlaceholderText('Task title...')` after the room came back; W-R2 at `expect(titleInput()).toBeNull()`, because the other agent's room showed the task typed for the first. After the five files are in place all 18 are green.

One difference the build produced, in the other direction: Run A prints 14 `not wrapped in act` lines against the base's 20. The two AD-834 create cases in `ProfileWorkTab.create.test.tsx` fall from 16 lines to 8, because the five post-create setters became one store update; the 4 lines of `ChatsPanel` are unchanged; W-R2 adds 2 lines `An update to WorkspaceFolder`, the warning the base's AD-834 cases already print. No wait or `act` was added to an existing case, and no line in Run A's stdout or stderr names `workTabForms`, `work-task-note`, `Unhandled`, `Cannot update a component`, `Maximum update depth`, `getSnapshot` or `Failed to create`.

### Campaign of record

The orchestrator's runner `run_rows_spec.py` (not in the repository; a row counts as killed only when EVERY case its cell names fails, the run is complete, its stderr log is found and no framework timeout occurred; the baseline needs exit 0), one guarded run of the killer's test file per row, the file restored and hashed after each run, on a scratch tree holding the candidate's five files (15:44:21 to 15:51:11Z on 2026-12-23; record `bf1120-campaign.json`). 31 runs: the BASE (T1 and T2) passed 24 of 24, and each of the 30 rows of section 6 was killed by every case its cell names; 0 restore failures, and every run ended as expected. A row whose killer is a case id names every instance of it (W-C1 and W-L2 have several).

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE | none (baseline: T1 and T2, the two test files) | none | 24 passed (24) | none |
| R1 | `workTabForms.ts` | W-C2 | 3 failed, 14 passed (17) | **W-C2**, W-P1, W-T2 |
| R2 | `workTabForms.ts` | W-C1 (no answer) | 1 failed, 16 passed (17) | **W-C1** |
| R3 | `workTabForms.ts` | W-C1 (an error with a reason) | 3 failed, 14 passed (17) | **W-C1**, W-L1, W-T1 |
| R4 | `workTabForms.ts` | W-L2 (the title) | 1 failed, 16 passed (17) | **W-L2** |
| R5 | `workTabForms.ts` | W-L2 (the instructions) | 1 failed, 16 passed (17) | **W-L2** |
| R6 | `workTabForms.ts` | W-L2 (the priority) | 1 failed, 16 passed (17) | **W-L2** |
| R7 | `workTabForms.ts` | W-L2 (the dispatch flag) | 1 failed, 16 passed (17) | **W-L2** |
| R8 | `workTabForms.ts` | W-T2 | 1 failed, 16 passed (17) | **W-T2** |
| R9 | `workTabForms.ts` | W-T1 | 1 failed, 16 passed (17) | **W-T1** |
| R10 | `useStore.ts` | W-L3 | 1 failed, 16 passed (17) | **W-L3** |
| R11 | `ProfileWorkTab.tsx` | W-R2 | 1 failed, 6 passed (7) | **W-R2** |
| R12 | `ProfileWorkTab.tsx` | W-P1 | 1 failed, 16 passed (17) | **W-P1** |
| R13 | `ProfileWorkTab.tsx` | W-P1 | 1 failed, 16 passed (17) | **W-P1** |
| R14 | `ProfileWorkTab.tsx` | W-P1 | 1 failed, 16 passed (17) | **W-P1** |
| R15 | `ProfileWorkTab.tsx` | W-P1 | 1 failed, 16 passed (17) | **W-P1** |
| R16 | `ProfileWorkTab.tsx` | W-C1, W-L1 | 4 failed, 13 passed (17) | **W-C1**, **W-L1** |
| R17 | `ProfileWorkTab.tsx` | W-C2, W-P1 | 2 failed, 15 passed (17) | **W-C2**, **W-P1** |
| R18 | `ProfileWorkTab.tsx` | W-C1 | 4 failed, 13 passed (17) | **W-C1**, W-L1 |
| R19 | `ProfileWorkTab.tsx` | W-C1 (after Cancel) | 3 failed, 14 passed (17) | **W-C1** |
| R20 | `ProfileWorkTab.tsx` | W-L3 | 1 failed, 16 passed (17) | **W-L3** |
| R21 | `ProfileWorkTab.tsx` | W-P1 | 1 failed, 16 passed (17) | **W-P1** |
| R22 | `ProfileWorkTab.tsx` | W-P1 | 1 failed, 16 passed (17) | **W-P1** |
| R23 | `ProfileWorkTab.tsx` | W-T2 | 1 failed, 16 passed (17) | **W-T2** |
| R24 | `ProfileWorkTab.tsx` | W-T2 | 1 failed, 16 passed (17) | **W-T2** |
| R25 | `ProfileWorkTab.tsx` | W-T1 | 1 failed, 16 passed (17) | **W-T1** |
| R26 | `ProfileWorkTab.tsx` | W-T2 | 1 failed, 16 passed (17) | **W-T2** |
| R27 | `ProfileWorkTab.tsx` | W-T1, W-T2 | 2 failed, 15 passed (17) | **W-T1**, **W-T2** |
| R28 | `ProfileWorkTab.tsx` | W-T1 | 1 failed, 16 passed (17) | **W-T1** |
| R29 | `workTabForms.ts` | W-C3 | 1 failed, 16 passed (17) | **W-C3** |
| R30 | `workTabForms.ts` | W-C1 (an error with no reason) | 1 failed, 16 passed (17) | **W-C1** |

### Type check, the whole UI suite and the browser

- `npx tsc -b` and the whole UI suite on `8e5244444` (it holds BF-1119 and BF-1120): `npx tsc -b` through `tsc_guarded.ps1` (milestone `w5-merged-8e5244444`, 15:57Z): **exit 0** in 23.0 s (peak 1,427 MB). The whole UI suite through `run_suite_bf1089.ps1` (one worker, two shards, no gate running): **574 files, 6,947 tests passed and 1 skipped** (the previous pull request's 6,923, BF-1119's 6 new cases and BF-1120's 18). Shard 1 (`w5-8e5244444-s1`, 15:58:02 to 16:09:31Z): 287 files and 3,612 tests in 687 s, peak tree 1,383 MB, runner exit 0; shard 2 (`w5-8e5244444-s2`, 16:09:33 to 16:20:06Z): 287 files and 3,335 tests, 1 skipped, in 632 s, peak 1,495 MB, runner exit 0. The live archive (`archive.db`, 61,440 bytes) was unchanged across each shard (`LIVE UNCHANGED: True`). CI's `ui-tests` job runs the suite again on the pull request.
- **A real browser** (Chromium through Playwright against Vite dev servers, every request answered inside the browser, the base (a scratch tree at `d120cd426`) against the candidate (the branch's files at `8e5244444`); 2026-12-23, the four result files were saved at 16:19Z; records `live-bf1120-base.result.json` and `live-bf1120-candidate.result.json`), with two crew agents (Bones and Scott) in the store. **K, the contract's section 12 steps 1 and 3:** a title typed in Bones' Work tab, then Scott's room: the base shows the title in Scott's room (and Scott's tab has no Create button, because the form is open); the candidate shows no title there and the Create button. Back in Bones' room the title is there on both; after another tab and back, and after Close profile and a new room, the base has lost the form and the candidate holds the title. **E, step 2:** Create answered 503 `{"detail":"Workforce engine not enabled"}`: the base closes the form and shows no note (the title is gone); the candidate shows `The vessel did not confirm that the task was created (503: Workforce engine not enabled). What you typed is kept.`, with the form open and the title kept, and the request body is the base's. **H:** a create held for 2 s and Create pressed twice: the base sends two requests (Create not busy); the candidate sends one, Create has `aria-busy="true"` and reads `Creating` and the ellipsis character, the title is read-only, and the form is gone after the answer. **T:** a template create answered 503: the candidate shows `The vessel did not confirm that the work item was created (503: Workforce engine not enabled). What you typed is kept.`, keeps the variable, and holds both after the tab is left and chosen again; the base shows no note and the form is gone. **Idle check** (the contract's section 12): the Work tab's root `outerHTML` (length and SHA-1) is equal on the base and the candidate with both forms closed (2,040 characters, `51b0c158849cf227e2e11e2846538a4790007a85`), with an untouched Create Task form open (3,498, `8d7c80a3921a8e9232c70a9cfd7ec2a01e5a0a6f`) and with the template list open (2,726, `337dbe6be71388679fc611593cce4ec632c04198`), at 1280 px and at 390 px; the candidate's seven verdict lines are all true, and no page error was raised. A routed stub cannot show a real vessel's answer; what the HXI shows after it loses its socket was not read here.

### Review

Each round a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builder), by reading, and a candidate review of the built diff.

- **Round 1** (the whole contract): `NOT READY`, eleven findings, `Size findings: 1`. R1 (P2): an HTTP error does not establish that creation was refused, and the note said "refused". R2 (P3): the real room host did not provide the promised title focus on return. R3 (P3): the list of tests that mount the real Work tab left out an existing integration test. R4 (P3): the four host-test instances did not assert that Alpha held the typed draft before leaving it. R5 (P3, injected-only): `sendWorkItemCreate` could reject when the diagnostic log throws, which would leave the form locked. R6 to R10 (P4): a case that did not cross the create-response boundary, `status === null` described as exactly a rejected fetch, a DECISIONS paragraph that did not stand alone, three restatements that left out the pending-template exception, and a reader-absence claim that left out a reader the contract names. R11 (P4, size): the exported name `WorkItemCreateFailure` had no external consumer. The Architect repaired it (design held; the repairs are in the notes' wording, one guarded log call, a test premise and prose), `56c35ccdb`.
- **Round 2** (the delta): `READY`, `Size findings: 0`, nothing to repair, no finding to schedule; it traced R29 and R30 of the mutation table by hand against the repaired text.
- **The built candidate** (the staged diff, about 12 minutes): `READY`, `Size findings: 0`, no finding. It read the five path-limited diffs against sections 3 and 4 and found the seven blocks of `useStore.ts` to be the only changes there, the staged paths to be exactly the five (443 insertions, 77 deletions), no comment of the Builder's own and no added name left unused (`WorkItemCreateFailure` stays private to its module), the Work Board's two callers unchanged in behaviour, the three idle states' markup unchanged by reading, and the post-commit uncertainty of the warning supported by `workforce.py` (the transaction commits before the snapshot refresh). It noted that the import `BookableResourceView` in `ProfileWorkTab.tsx` was already unused at the base; it stays.

### Departures

None from the contract. The five files equal the oracle's stage final, and the Builder (a fresh `claude-sonnet-5.5` agent, in one delegation of about 14 minutes, with the host window open and no refused run) applied every block once and returned no finding against the contract or the tree.

### Findings recorded

- **F84 stays open.** Other in-room forms still hold typed text in component state: the voice revision note (`ProfileInfoTab.tsx:100`), the avatar revision note (`CrewAvatarPopout.tsx:131`), Start Work's goal and criteria (`WorkspaceFilesRail.tsx:207-208`), the step-repair text (`TodosList.tsx:137` and `:405`) and the room title (`GroupChatHeader.tsx:38`); how each behaves on every trigger was not traced. The row is amended with them after the merge.
- **The contract's section 9 rows, to file on #2034 after a duplicate search:** 1. the Work Board's quick create and template create empty and close their form after a failure, with no word (`WorkBoard.tsx:476-489` and `:497-503`); the outcome is there to read now. 2. For the main lane, after an HXI step: `POST /api/work-items` and `POST /api/work-items/from-template/{template_id}` (`workforce.py:216` and `:188`) declare no `Depends(require_crew_scope)`; a dispatchable work item starts an agent's work; the same class and order as F277. 3. The Work tab's Reassign, Cancel and Retry only log a failure (`moveWorkItem` and `assignWorkItem`, `useStore.ts:2976` and `:2989`). 4. Create with instructions but no title does nothing and says nothing (`ProfileWorkTab.tsx:109`). 5. For the main lane: a create whose row is committed answers an error when the snapshot refresh after it raises (`src/probos/workforce.py:7785`), so a retry can make a second item.
- **Stated limits** (the contract's section 8): what the form holds is lost by a page reload; a template form whose create is running stays when the tab goes; editing a form while its create runs is locked, because a success empties the form; a note shows below its form also while the form is closed; Cancel and Escape hide the Create Task form and keep its text, which stays hidden after a Cancel; a failure that arrives while the tab is gone is shown on the next visit to that agent's Work tab and not elsewhere; where focus goes on a return visit is not promised and no case asserts it (the title field keeps the base's `autoFocus`, and a room that opens focuses its composer or its heading, `AgentProfilePanel.tsx:377-387`); and a create the vessel never answers keeps its form locked until the browser gives up.
