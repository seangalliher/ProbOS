/* BF-1120 (#2034 F84): what the Work tab's two create forms hold for one agent, and the request both send. The store keeps
 * one entry per agent (`useStore`'s `workTabForms`): the tab unmounts when its room closes, and stays mounted with another
 * agent's id when that agent's room replaces this one. BF-1146: a change of a work item is sent and worded here too. */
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
interface WorkItemFailure {
  ok: false;
  status: number | null;
  detail: string | null;
}

export type WorkItemOutcome = { ok: true } | WorkItemFailure;

/** Logs why a request failed. A console that throws must not leave the form locked. */
function logFailure(url: string, cause: unknown): void {
  try {
    console.error(`Work item request failed (POST ${url}):`, cause);
  } catch { /* the caller still returns its outcome */ }
}

/** POSTs one create or change. A request or a log that throws gives an outcome, not a rejection. */
export async function postWorkItem(url: string, body: unknown): Promise<WorkItemOutcome> {
  try {
    const response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    if (response.ok) return { ok: true };
    const failure: WorkItemFailure = { ok: false, status: response.status, detail: errorCode(await readJson(response)) };
    logFailure(url, failure);
    return failure;
  } catch (e) {
    logFailure(url, e);
    return { ok: false, status: null, detail: null };
  }
}

/** BF-1146 (#2034 F308): the Captain's words for a change that the vessel did not confirm. `change` names it, as in "the retry".
 *  They do not say "refused": the store can fail after it committed the change. */
export function workItemChangeNote(change: string, outcome: WorkItemFailure): string {
  if (outcome.status === null) return `No answer from the vessel for ${change}. It may still have been made.`;
  const detail = outcome.detail ? `: ${outcome.detail}` : '';
  const uncertain = outcome.detail ? '' : ' It may still have been made.';
  return `The vessel did not confirm ${change} (${outcome.status}${detail}).${uncertain}`;
}

/** The Captain's words for a create that failed. They do not say "refused": the store can fail after it committed the item. */
export function workItemCreateNote(what: 'task' | 'work item', outcome: WorkItemFailure): string {
  if (outcome.status === null) return `Creating the ${what} got no answer from the vessel. The ${what} may still have been created. What you typed is kept.`;
  const detail = outcome.detail ? `: ${outcome.detail}` : '';
  const uncertain = outcome.detail ? '' : ` The ${what} may still have been created.`;
  return `The vessel did not confirm that the ${what} was created (${outcome.status}${detail}).${uncertain} What you typed is kept.`;
}
