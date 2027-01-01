/**
 * AD-834: NL task creation + dispatch toggle in the HXI Work Tab.
 * Verifies the create form forwards a natural-language `description` and a
 * `metadata.dispatchable` flag (gated on the "Dispatch to agent now" toggle).
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, fireEvent, cleanup, waitFor } from '@testing-library/react';
import { ProfileWorkTab } from './ProfileWorkTab';
import type { WorkItemTemplateView } from '../../store/types';
import { useStore } from '../../store/useStore';

const createWorkItem = vi.fn<(item: Record<string, unknown>) => Promise<{ ok: true }>>(
  async () => ({ ok: true }),
);

function resetStore() {
  useStore.setState({
    workItems: [],
    workBookings: [],
    bookableResources: [],
    agents: new Map(),
    scheduledTasks: [],
    workTemplates: [],
    workTabForms: new Map(),
    createWorkItem,
  });
}

/** BF-1208: the answer to a read of the templates is the very list that the store holds, so nothing is drawn again. */
const heldTemplates = () => ({ ok: true, json: async () => ({ templates: useStore.getState().workTemplates }) });

beforeEach(() => {
  createWorkItem.mockClear();
  resetStore();
  // The component reads the templates and its agent's work on mount; stub every list page of work as empty.
  global.fetch = vi.fn(async (url: RequestInfo | URL) => (String(url) === '/api/templates'
    ? heldTemplates()
    : { ok: true, json: async () => ({ work_items: [], count: 0 }) })) as unknown as typeof fetch;
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

function template(id: string, name: string, variables: string[]): WorkItemTemplateView {
  return {
    template_id: id, name, description: '', work_type: 'task', title_pattern: name, category: 'ops',
    estimated_tokens: 0, default_priority: 3, tags: [], default_steps: [], variables, ttl_seconds: 0,
  };
}

function openCreateForm() {
  render(<ProfileWorkTab agentId="agent-1" />);
  fireEvent.click(screen.getByText('+ Create Task'));
}

describe('ProfileWorkTab create form (AD-834)', () => {
  it('renders instructions textarea and dispatch toggle', () => {
    openCreateForm();
    expect(
      screen.getByPlaceholderText(/Describe what the agent should do/),
    ).toBeTruthy();
    expect(screen.getByText('Dispatch to agent now')).toBeTruthy();
    expect(screen.getByRole('checkbox')).toBeTruthy();
  });

  it('create payload includes description and dispatchable metadata when toggle is on', () => {
    openCreateForm();
    fireEvent.change(screen.getByPlaceholderText('Task title...'), {
      target: { value: 'Summarize the report' },
    });
    fireEvent.change(
      screen.getByPlaceholderText(/Describe what the agent should do/),
      { target: { value: 'Read q3.pdf and write a one-page summary' } },
    );
    fireEvent.click(screen.getByText('Create'));

    expect(createWorkItem).toHaveBeenCalledTimes(1);
    const payload = createWorkItem.mock.calls[0][0];
    expect(payload.title).toBe('Summarize the report');
    expect(payload.description).toBe('Read q3.pdf and write a one-page summary');
    expect(payload.metadata).toEqual({ dispatchable: true });
  });

  it('omits dispatchable metadata when the toggle is off', () => {
    openCreateForm();
    fireEvent.change(screen.getByPlaceholderText('Task title...'), {
      target: { value: 'Draft task' },
    });
    fireEvent.click(screen.getByRole('checkbox')); // toggle OFF (default on)
    fireEvent.click(screen.getByText('Create'));

    expect(createWorkItem).toHaveBeenCalledTimes(1);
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
    global.fetch = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => {
      if (init?.method === 'POST') return posts(String(url), JSON.parse(String(init.body)));
      return String(url) === '/api/templates' ? heldTemplates() : Response.json({ work_items: [], count: 0 });
    }) as unknown as typeof fetch;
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
