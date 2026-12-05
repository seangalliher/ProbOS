import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const audio = vi.hoisted(() => ({
  speakResponse: vi.fn(),
  startListening: vi.fn(),
  stopListening: vi.fn(),
}));

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: audio.speakResponse,
  stripMarkdownForSpeech: (text: string) => text,
  onSpeechEvent: vi.fn(() => () => {}),
  prewarmTts: vi.fn(),
}));

vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true,
  startListening: audio.startListening,
  stopListening: audio.stopListening,
}));

vi.mock('../MeetingView', () => ({
  MeetingView: () => <div data-testid="meeting-view-stub" />,
}));

import { ProfileChatTab } from '../ProfileChatTab';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import type {
  Agent,
  CrewSessionDetailProjection,
  CrewSessionState,
  StartWorkResult,
} from '../../../store/types';

const SHA_A = 'a'.repeat(64);
const SHA_B = 'b'.repeat(64);

function agent(id: string): Agent {
  return {
    id,
    agentType: 'crew',
    callsign: id,
    displayName: id,
    pool: 'bridge',
    state: 'active',
    confidence: 1,
    trust: 0.5,
    tier: 'domain',
    isCrew: true,
    position: [0, 0, 0],
  };
}

function thread(id: string, taskId: string | null): AD791aChatThreadView {
  return {
    id,
    title: id,
    participants: ['host', 'peer'],
    task_id: taskId,
    created_at: 1,
    last_active_at: 1,
    metadata: {},
  };
}

function projection(
  parentId: string,
  threadId: string,
  state: CrewSessionState,
  blockerReason: string = 'crew_worker_unavailable',
): CrewSessionDetailProjection {
  const done = state === 'done';
  const blocked = state === 'blocked_needs_captain';
  return {
    task_id: parentId,
    thread_id: threadId,
    goal: `Goal for ${threadId}`,
    origin: 'captain',
    originator_id: 'captain',
    facilitator_id: 'host',
    owner_ids: ['host', 'peer'],
    state,
    revision: 1,
    success_criteria: ['Complete', 'Verified'],
    expected_deliverable: 'A report',
    timestamps: {
      created_at: 1,
      transitioned_at: 3,
      started_at: done || blocked ? 2 : null,
      first_result_at: done ? 2.5 : null,
      verified_at: done ? 3 : null,
      completed_at: done ? 3 : null,
    },
    progress: { total: 1, done: done ? 1 : 0, failed: 0, active: done ? 0 : 1, active_child: done ? null : { id: 'child', title: 'Active child', status: blocked ? 'open' : 'in_progress', owner_id: 'peer' } },
    last_result_summary: done ? 'Verified' : '',
    blocker: blocked ? { reason: blockerReason, since: 3, duration_seconds: 60, action: 'retry_start_work' } : null,
    result: done ? { artifact_id: 'artifact-1', content_hash: SHA_B, result_ref: SHA_A, evidence_refs: [SHA_A] } : null,
    verification: done ? { verifier_agent_id: 'peer', confidence: 0.9, critique: 'Accepted', accepted_count: 1, total_count: 1, convergence_rounds: 1 } : null,
    duplicate_resume_count: 0,
  };
}

function json(body: unknown, status = 200): Response {
  const serialized = JSON.stringify(body);
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
    text: async () => serialized,
    headers: new Headers({ 'content-type': 'text/markdown' }),
    blob: async () => new Blob(['artifact body'], { type: 'text/markdown' }),
  } as Response;
}

type NetworkOptions = {
  details: Record<string, CrewSessionDetailProjection>;
  startResult?: StartWorkResult;
  messagesByThread?: Record<string, Array<{
    id: string;
    thread_id: string;
    author_id: string;
    role: string;
    body: string;
    created_at: number;
    metadata: Record<string, unknown>;
  }>>;
};

function installNetwork(options: NetworkOptions): ReturnType<typeof vi.fn<typeof fetch>> {
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    if (url === '/api/voice/health') {
      return Promise.resolve(json({ primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true }));
    }
    if (url.endsWith('/chat/history')) return Promise.resolve(json({ memories: [] }));
    if (url.endsWith('/profile')) return Promise.resolve(json({ voiceProfile: null }));
    const messageMatch = url.match(/^\/api\/threads\/([^/]+)\/messages\?limit=200$/);
    if (messageMatch) {
      return Promise.resolve(json({
        thread_id: decodeURIComponent(messageMatch[1]),
        messages: options.messagesByThread?.[decodeURIComponent(messageMatch[1])] ?? [],
      }));
    }
    if (/\/api\/threads\/[^/]+\/inputs$/.test(url)) {
      return Promise.resolve(json({ inputs: [] }));
    }
    const artifactMatch = url.match(/^\/api\/artifacts\/thread\/([^?]+)\?limit=1001$/);
    if (artifactMatch) {
      return Promise.resolve(json({
        thread_id: decodeURIComponent(artifactMatch[1]), artifacts: [],
      }));
    }
    if (/\/api\/work-items\/[^/]+\/steps\?limit=1001$/.test(url)) {
      return Promise.resolve(json({ steps: [], gate_completion: false }));
    }
    const detailMatch = url.match(/^\/api\/crew-tasks\/(.+)$/);
    if (detailMatch) {
      const parentId = decodeURIComponent(detailMatch[1]);
      const detail = options.details[parentId];
      return Promise.resolve(detail ? json({ session: detail }) : json({}, 404));
    }
    if (url === '/api/artifacts/artifact-1') {
      return Promise.resolve(json({
        id: 'artifact-1', thread_id: 't1', name: 'report.md', version: 1,
        content_hash: SHA_B, mime: 'text/markdown', size_bytes: 100,
        created_by: 'peer', created_at: 3, supersedes: null,
      }));
    }
    if (url === '/api/artifacts/artifact-1/content') {
      return Promise.resolve(json({}));
    }
    if (method === 'POST' && /\/api\/threads\/[^/]+\/start-work$/.test(url)) {
      return Promise.resolve(options.startResult ? json(options.startResult) : json({}, 500));
    }
    return Promise.resolve(json({}));
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function seed(threadRows: AD791aChatThreadView[]): void {
  useStore.setState({
    activeProfileAgent: null,
    activeProfileThreadId: null,
    activeThreadId: null,
    agents: new Map([['host', agent('host')], ['peer', agent('peer')]]),
    agentConversations: new Map(),
    threadIdByAgent: new Map(),
    chatThreads: new Map(threadRows.map(row => [row.id, row])),
    threadMessages: new Map(),
    crewSessionsByParent: new Map(),
    crewSessionSummariesByThread: new Map(),
    artifactsByThread: new Map(),
    selectedArtifactId: null,
    voiceEnabled: false,
    meetingChatVisible: true,
    callAudioEnabled: true,
    typingAgent: null,
    chatDrafts: {},
    composerDrafts: new Map(),
    notificationNavigation: null,
    liveGeneration: null,
    liveSequence: 0,
    liveRepairEpoch: 0,
    liveThreadRefresh: null,
  });
}

beforeEach(() => {
  localStorage.clear();
  localStorage.setItem('probos.workspaceFiles.collapsed', '0');
  if (!(Element.prototype as unknown as { scrollIntoView?: unknown }).scrollIntoView) {
    (Element.prototype as unknown as { scrollIntoView: () => void }).scrollIntoView = vi.fn();
  }
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
  localStorage.clear();
  seed([]);
});

describe('issue1373 room-owned composers and notification focus', () => {
  it.each(['host', 'peer'])('restores text and attachments after switching to %s and remounting', async (nextHost) => {
    seed([thread('t1', null), thread('t2', null)]);
    const baseFetch = installNetwork({ details: {} });
    vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === '/api/chat/attachments/multipart') {
        return Promise.resolve(json({ attachment_id: SHA_A, url: '/attachment', sha256: SHA_A, mime: 'text/plain', size_bytes: 5 }));
      }
      return baseFetch(input, init);
    }));
    const view = render(<ProfileChatTab agentId="host" threadId="t1" />);
    fireEvent.change(screen.getByPlaceholderText('Message...'), { target: { value: 'First unsent message' } });
    const picker = view.container.querySelector('input[type="file"]');
    expect(picker).not.toBeNull();
    fireEvent.change(picker!, { target: { files: [new File(['draft'], 'draft.txt', { type: 'text/plain' })] } });
    expect(await screen.findByText('draft.txt')).toBeVisible();

    view.rerender(<ProfileChatTab agentId={nextHost} threadId="t2" />);
    expect(screen.getByPlaceholderText('Message...')).toHaveValue('');
    expect(screen.queryByText('draft.txt')).toBeNull();
    fireEvent.change(screen.getByPlaceholderText('Message...'), { target: { value: 'Second unsent message' } });
    view.unmount();
    const returned = render(<ProfileChatTab agentId="host" threadId="t1" />);
    expect(screen.getByPlaceholderText('Message...')).toHaveValue('First unsent message');
    expect(screen.getByText('draft.txt')).toBeVisible();
    fireEvent.click(screen.getByRole('button', { name: 'remove attachment' }));
    expect(screen.queryByText('draft.txt')).toBeNull();
    returned.rerender(<ProfileChatTab agentId={nextHost} threadId="t2" />);
    expect(screen.getByPlaceholderText('Message...')).toHaveValue('Second unsent message');
  });

  it.each([200, 500])('keeps late upload completion (%s) with its unmounted owner', async (status) => {
    seed([thread('t1', null), thread('t2', null)]);
    const baseFetch = installNetwork({ details: {} });
    let finishUpload: ((response: Response) => void) | undefined;
    const network = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === '/api/chat/attachments/multipart') {
        return new Promise<Response>(resolve => { finishUpload = resolve; });
      }
      return baseFetch(input, init);
    });
    vi.stubGlobal('fetch', network);
    const first = render(<ProfileChatTab agentId="host" threadId="t1" />);
    const picker = first.container.querySelector('input[type="file"]');
    expect(picker).not.toBeNull();
    fireEvent.change(picker!, { target: { files: [new File(['late'], 'late.txt', { type: 'text/plain' })] } });
    expect(finishUpload).toBeTypeOf('function');
    expect(screen.getByText('Uploading attachments...')).toBeVisible();
    first.unmount();
    const second = render(<ProfileChatTab agentId="peer" threadId="t2" />);
    await act(async () => {
      finishUpload!(json(status === 200
        ? { attachment_id: SHA_A, url: '/attachment', sha256: SHA_A, mime: 'text/plain', size_bytes: 4 }
        : { error: 'Upload rejected' }, status));
    });
    expect(screen.queryByText('late.txt')).toBeNull();
    expect(screen.queryByText('Upload failed: Upload rejected')).toBeNull();
    expect(screen.queryByText('Uploading attachments...')).toBeNull();
    expect(useStore.getState().composerDrafts.get('thread:t1')?.pendingUploads).toBe(0);
    second.rerender(<ProfileChatTab agentId="host" threadId="t1" />);
    expect(await screen.findByText(status === 200 ? 'late.txt' : 'Upload failed: Upload rejected')).toBeVisible();
    expect(network.mock.calls.filter(([, init]) => init?.method === 'POST')).toHaveLength(1);
  });

  it('keeps the pre-thread agent draft separate and preserves insertion semantics', () => {
    seed([thread('t1', null)]);
    installNetwork({ details: {} });
    const view = render(<ProfileChatTab agentId="host" />);
    fireEvent.change(screen.getByPlaceholderText('Message...'), { target: { value: 'Before thread creation' } });
    view.rerender(<ProfileChatTab agentId="host" threadId="t1" />);
    expect(screen.getByPlaceholderText('Message...')).toHaveValue('');
    act(() => useStore.getState().setChatDraft('host', 'Inserted text'));
    expect(screen.getByPlaceholderText('Message...')).toHaveValue('Inserted text');
    expect(useStore.getState().chatDrafts.host).toBeUndefined();
    view.rerender(<ProfileChatTab agentId="host" />);
    expect(screen.getByPlaceholderText('Message...')).toHaveValue('Before thread creation');
  });

  it('focuses the hydrated matching session and announces updated state without writes', async () => {
    const detail = projection('p1', 't1', 'blocked_needs_captain');
    seed([thread('t1', 'p1')]);
    const network = installNetwork({ details: { p1: detail } });
    const state = useStore.getState();
    state.hydrateCrewSession('p1', detail);
    state.openGroupChatThread('host', 't1');
    state.setNotificationNavigation({
      requestId: Symbol('notification'), generation: null,
      destination: { hostId: 'host', threadId: 't1', parentId: 'p1', updated: true },
    });
    render(<ProfileChatTab agentId="host" threadId="t1" />);
    expect(await screen.findByText('Room context updated since this notification. Showing current session state.')).toBeVisible();
    expect(document.activeElement?.getAttribute('tabindex')).toBe('-1');
    expect(document.activeElement?.textContent).toContain(detail.goal);
    expect(useStore.getState().notificationNavigation).toBeNull();
    expect(network.mock.calls.filter(([, init]) => ['POST', 'PATCH', 'DELETE'].includes(init?.method ?? 'GET'))).toEqual([]);
  });
});

describe('AD-1132 ProfileChatTab CrewSession integration', () => {
  it('repairs an active transcript only after the triggering message is authoritative', async () => {
    const room = thread('t1', null);
    const options: NetworkOptions = { details: {}, messagesByThread: { t1: [] } };
    seed([room]);
    useStore.getState().openGroupChatThread('host', 't1');
    installNetwork(options);
    render(<ProfileChatTab agentId="host" threadId="t1" />);
    await waitFor(() => expect(useStore.getState().threadMessages.get('t1')).toEqual([]));
    act(() => {
      useStore.getState().handleEvent({
        type: 'state_snapshot',
        data: { agents: [], connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0 },
        timestamp: 1,
        stream: { generation: 'a'.repeat(32), sequence: 0 },
      });
    });
    options.messagesByThread!.t1 = [{
      id: 'message-1', thread_id: 't1', author_id: 'peer', role: 'agent',
      body: 'Live result arrived.', created_at: 5, metadata: {},
    }];
    act(() => {
      useStore.getState().handleEvent({
        type: 'chat_thread_message_appended',
        data: { thread_id: 't1', message_id: 'message-1', author_id: 'peer', role: 'agent', created_at: 5 },
        timestamp: 5,
        stream: { generation: 'a'.repeat(32), sequence: 1 },
      });
    });
    expect(await screen.findByText('Live result arrived.')).toBeTruthy();
    expect(useStore.getState().threadMessages.get('t1')).toHaveLength(1);
    act(() => {
      useStore.getState().handleEvent({
        type: 'chat_thread_message_appended',
        data: { thread_id: 't1', message_id: 'message-1', author_id: 'peer', role: 'agent', created_at: 5 },
        timestamp: 5,
        stream: { generation: 'a'.repeat(32), sequence: 1 },
      });
    });
    expect(useStore.getState().threadMessages.get('t1')).toHaveLength(1);
  });

  it('loads a newly owned room while the prior transcript request is pending', async () => {
    const first = thread('t1', null);
    const second = thread('t2', null);
    seed([first, second]);
    useStore.getState().openGroupChatThread('host', 't1');
    let resolveFirst: ((value: Response) => void) | undefined;
    const baseFetch = installNetwork({ details: {}, messagesByThread: {} });
    const fallbackFetch = baseFetch as unknown as (
      input: RequestInfo | URL,
      init?: RequestInit,
    ) => Promise<Response>;
    const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === '/api/threads/t1/messages?limit=200') {
        return new Promise<Response>((resolve) => { resolveFirst = resolve; });
      }
      if (url === '/api/threads/t2/messages?limit=200') {
        return Promise.resolve(json({
          thread_id: 't2',
          messages: [{
            id: 'message-2', thread_id: 't2', author_id: 'peer', role: 'agent',
            body: 'Second room is current.', created_at: 2, metadata: {},
          }],
        }));
      }
      return fallbackFetch(input, init);
    });
    vi.stubGlobal('fetch', fetchMock);
    const view = render(<ProfileChatTab agentId="host" threadId="t1" />);
    await waitFor(() => expect(resolveFirst).toBeTypeOf('function'));

    act(() => useStore.getState().openGroupChatThread('host', 't2'));
    view.rerender(<ProfileChatTab agentId="host" threadId="t2" />);
    expect(await screen.findByText('Second room is current.')).toBeTruthy();

    await act(async () => {
      resolveFirst?.(json({
        thread_id: 't1',
        messages: [{
          id: 'message-1', thread_id: 't1', author_id: 'peer', role: 'agent',
          body: 'First room is stale.', created_at: 1, metadata: {},
        }],
      }));
    });
    expect(screen.queryByText('First room is stale.')).toBeNull();
    expect(useStore.getState().threadMessages.get('t2')).toHaveLength(1);
  });

  it('mounts the panel in the chat column and forwards owned retry with zero passive writes', async () => {
    const room = thread('t1', 'p1');
    const blocked = projection('p1', 't1', 'blocked_needs_captain');
    seed([room]);
    const fetchMock = installNetwork({ details: { p1: blocked } });

    render(<ProfileChatTab agentId="host" threadId="t1" />);

    const panel = await screen.findByTestId('crew-collaboration-panel');
    const rail = await screen.findByTestId('workspace-files-rail');
    const status = screen.getByRole('region', { name: 'Task status' });
    expect(status).toContainElement(panel);
    expect(status).toHaveAttribute('tabindex', '0');
    expect(status).toHaveStyle({ maxHeight: 'min(180px, 25%)', overflowY: 'auto' });
    // The bounded status wrapper preserves ownership in the same chat column.
    const chatColumn = status.parentElement;
    expect(chatColumn?.parentElement).toBe(rail.parentElement);
    expect(chatColumn?.style.flex).toContain('1');
    expect(chatColumn?.style.minWidth).toBe('0px');
    expect(chatColumn?.style.minHeight).toBe('0px');
    expect(chatColumn?.parentElement?.style.flexDirection).toBe('row');
    expect(fetchMock.mock.calls.filter(([, init]) => ['POST', 'PATCH', 'DELETE'].includes(String(init?.method ?? 'GET')))).toEqual([]);

    fireEvent.click(screen.getByRole('button', { name: 'Retry blocked CrewSession work' }));
    const dialog = await screen.findByRole('dialog');
    expect(dialog).toBeTruthy();
    expect(screen.getByTestId('workspace-start-work-goal')).toHaveValue(blocked.goal);
    expect(screen.getByTestId('workspace-start-work-criteria')).toHaveValue(blocked.success_criteria.join('\n'));
    expect(screen.getByTestId('workspace-start-work-deliverable')).toHaveValue(blocked.expected_deliverable);
    expect(screen.getByTestId('workspace-start-work-retry')).toBeChecked();
    await waitFor(() => expect(screen.getByTestId('workspace-start-work-goal')).toHaveFocus());
    expect(fetchMock.mock.calls.filter(([, init]) => ['POST', 'PATCH', 'DELETE'].includes(String(init?.method ?? 'GET')))).toEqual([]);
  });

  it.each([
    'Captain approval required',
    'crew_worker_identity_lost',
    'crew_recovery_plan_runtime_invalid',
    'crew_recovery_integrity',
    'unknown_integrity_error',
  ])('loads the owned profile session for %s without authorizing retry or writing', async (reason) => {
    const room = thread('t1', 'p1');
    const blocked = projection('p1', 't1', 'blocked_needs_captain', reason);
    seed([room]);
    const fetchMock = installNetwork({ details: { p1: blocked } });

    render(<ProfileChatTab agentId="host" threadId="t1" />);

    const panel = await screen.findByTestId('crew-collaboration-panel');
    expect(await screen.findByTestId('workspace-files-rail')).toBeTruthy();
    await waitFor(() => expect(panel).toHaveAttribute('aria-busy', 'false'));
    expect(panel).toHaveAttribute('data-state', 'blocked_needs_captain');
    expect(panel).toHaveTextContent(blocked.goal);
    expect(fetchMock.mock.calls.some(([input, init]) => String(input) === '/api/crew-tasks/p1'
      && (init?.method ?? 'GET') === 'GET')).toBe(true);
    expect(useStore.getState().crewSessionsByParent.get('p1')).toEqual(blocked);
    expect(blocked.blocker!.action).toBe('retry_start_work');
    expect(screen.getByTestId('crew-session-blocker')).toHaveTextContent(
      'Work cannot be retried here. Execution evidence must be reviewed before work can continue.',
    );
    expect(screen.queryByRole('button', { name: 'Retry blocked CrewSession work' })).toBeNull();
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(fetchMock.mock.calls.filter(([, init]) => ['POST', 'PATCH', 'DELETE'].includes(String(init?.method ?? 'GET')))).toEqual([]);
  });

  it.each([
    'crew_worker_unavailable', 'child_execution_interrupted', 'recovery_retry_exhausted',
  ])('shows recovery for synthetic blocked context %s without executing it', async (reason) => {
    const room = thread('t1', 'p1');
    const blocked = projection('p1', 't1', 'blocked_needs_captain', reason);
    seed([room]);
    const fetchMock = installNetwork({ details: { p1: blocked } });
    render(<ProfileChatTab agentId="host" threadId="t1" />);

    const panel = await screen.findByTestId('crew-collaboration-panel');
    await waitFor(() => expect(panel).toHaveAttribute('aria-busy', 'false'));
    expect(panel).toHaveAttribute('data-state', 'blocked_needs_captain');
    expect(screen.getByTestId('crew-session-blocker')).toHaveTextContent('Captain action required');
    const recovery = screen.getByRole('button', { name: 'Retry blocked CrewSession work' });
    expect(recovery).toBeVisible();
    expect(recovery).toBeEnabled();
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(useStore.getState().crewSessionsByParent.get('p1')).toEqual(blocked);
    expect(fetchMock.mock.calls.some(([input]) => String(input) === '/api/crew-tasks/p1')).toBe(true);
    expect(fetchMock.mock.calls.filter(([, init]) =>
      ['POST', 'PATCH', 'PUT', 'DELETE'].includes(init?.method ?? 'GET'),
    )).toEqual([]);
  });

  it('focuses the owned session band after a successful blocked retry removes its trigger', async () => {
    const room = thread('t1', 'p1');
    const blocked = projection('p1', 't1', 'blocked_needs_captain');
    const resumed = {
      ...projection('p1', 't1', 'executing'),
      goal: blocked.goal,
      success_criteria: blocked.success_criteria,
      expected_deliverable: blocked.expected_deliverable,
    };
    const result: StartWorkResult = {
      disposition: 'resumed', parent_id: 'p1', thread_id: 't1', state: 'executing',
      facilitator_id: 'host', owner_ids: ['host', 'peer'], duplicate_resume_count: 0,
      scheduled: true, session: resumed,
    };
    seed([room]);
    installNetwork({ details: { p1: blocked }, startResult: result });
    render(<ProfileChatTab agentId="host" threadId="t1" />);

    const blockedTrigger = await screen.findByRole('button', { name: 'Retry blocked CrewSession work' });
    blockedTrigger.focus();
    fireEvent.click(blockedTrigger);
    await waitFor(() => expect(screen.getByTestId('workspace-start-work-goal')).toHaveFocus());
    fireEvent.click(screen.getByTestId('workspace-start-work-confirm'));

    const sessionBand = await screen.findByTestId('crew-collaboration-panel');
    await waitFor(() => expect(sessionBand).toHaveFocus());
    expect(sessionBand.getAttribute('data-state')).toBe('executing');
    expect(useStore.getState().crewSessionsByParent.get('p1')).toEqual(resumed);
    expect(screen.queryByRole('button', { name: 'Retry blocked CrewSession work' })).toBeNull();
  });

  it.each([null, undefined])('binds a taskless room (%s) and retains the validated task after remount', async (taskId) => {
    const room = { ...thread('t2', null), task_id: taskId };
    const created = projection('p2', 't2', 'discussing');
    const result: StartWorkResult = {
      disposition: 'created', parent_id: 'p2', thread_id: 't2', state: 'discussing',
      facilitator_id: 'host', owner_ids: ['host', 'peer'], duplicate_resume_count: 0,
      scheduled: true, session: created,
    };
    seed([room]);
    const fetchMock = installNetwork({ details: { p2: created }, startResult: result });
    const view = render(<ProfileChatTab agentId="host" threadId="t2" />);
    await screen.findByTestId('workspace-files-rail');
    expect(screen.queryByTestId('crew-collaboration-panel')).toBeNull();

    fireEvent.click(screen.getByTestId('workspace-start-work-open'));
    fireEvent.change(screen.getByTestId('workspace-start-work-goal'), { target: { value: created.goal } });
    fireEvent.change(screen.getByTestId('workspace-start-work-criteria'), { target: { value: created.success_criteria.join('\n') } });
    fireEvent.change(screen.getByTestId('workspace-start-work-deliverable'), { target: { value: created.expected_deliverable } });
    fireEvent.click(screen.getByTestId('workspace-start-work-confirm'));

    expect(await screen.findByText(created.goal)).toBeTruthy();
    expect(useStore.getState().crewSessionsByParent.get('p2')).toEqual(created);
    expect(useStore.getState().chatThreads.get('t2')).toEqual({ ...room, task_id: 'p2' });
    view.unmount();
    render(<ProfileChatTab agentId="host" threadId="t2" />);
    expect(await screen.findByTestId('crew-collaboration-panel')).toContainHTML('data-state="discussing"');
    expect(await screen.findByText(created.goal)).toBeInTheDocument();
    const posts = fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST');
    expect(posts).toHaveLength(1);
    expect(String(posts[0][0])).toBe('/api/threads/t2/start-work');
  });

  it.each(['same', 'conflict', 'metadata', 'missing', 'away-back', 'unmounted'])('guards a pending Start Work completion after %s changes', async (change) => {
    const room = thread('t1', null);
    const created = projection('p1', 't1', 'discussing');
    const other = projection('other-parent', 't1', 'executing');
    const result: StartWorkResult = {
      disposition: 'created', parent_id: 'p1', thread_id: 't1', state: 'discussing',
      facilitator_id: 'host', owner_ids: ['host', 'peer'], duplicate_resume_count: 0,
      scheduled: true, session: created,
    };
    seed([room, thread('t2', null)]);
    let resolveStart!: (response: Response) => void;
    const network = installNetwork({ details: { p1: created, 'other-parent': other } });
    const base = network.getMockImplementation()!;
    network.mockImplementation((request: RequestInfo | URL, options?: RequestInit) => {
      if (String(request) === '/api/threads/t1/start-work' && options?.method === 'POST') {
        return new Promise<Response>(resolve => { resolveStart = resolve; });
      }
      return base(request, options);
    });
    const view = render(<ProfileChatTab agentId="host" threadId="t1" />);
    await screen.findByTestId('workspace-start-work-open');
    fireEvent.click(screen.getByTestId('workspace-start-work-open'));
    fireEvent.change(screen.getByTestId('workspace-start-work-goal'), { target: { value: created.goal } });
    fireEvent.change(screen.getByTestId('workspace-start-work-criteria'), { target: { value: created.success_criteria.join('\n') } });
    fireEvent.change(screen.getByTestId('workspace-start-work-deliverable'), { target: { value: created.expected_deliverable } });
    fireEvent.click(screen.getByTestId('workspace-start-work-confirm'));
    await waitFor(() => expect(resolveStart).toBeTypeOf('function'));
    if (change === 'same' || change === 'conflict') {
      act(() => useStore.getState().setChatThread({ ...room, task_id: change === 'same' ? 'p1' : 'other-parent' }));
    } else if (change === 'metadata') {
      act(() => useStore.getState().setChatThread({ ...room, title: 'Latest title', metadata: { keep: 'latest' } }));
    } else if (change === 'missing') {
      act(() => {
        const rooms = new Map(useStore.getState().chatThreads);
        rooms.delete('t1');
        useStore.setState({ chatThreads: rooms });
      });
    } else if (change === 'away-back') {
      view.rerender(<ProfileChatTab agentId="host" threadId="t2" />);
      view.rerender(<ProfileChatTab agentId="host" threadId="t1" />);
    } else view.unmount();
    const currentRoom = useStore.getState().chatThreads.get('t1');
    await act(async () => resolveStart(json(result)));
    if (change === 'metadata') {
      expect(useStore.getState().chatThreads.get('t1')).toEqual({ ...currentRoom, task_id: 'p1' });
    } else {
      expect(useStore.getState().chatThreads.get('t1')).toBe(currentRoom);
    }
    expect(useStore.getState().chatThreads.get('t2')?.task_id).toBeNull();
    if (change === 'conflict') {
      expect(await screen.findByTestId('crew-collaboration-panel')).toHaveAttribute('data-state', 'executing');
      expect(useStore.getState().chatThreads.get('t1')?.task_id).toBe('other-parent');
    }
    if (change === 'conflict' || change === 'missing') {
      act(() => useStore.getState().setChatThread({ ...room, task_id: null }));
      expect(screen.queryByTestId('crew-collaboration-panel')).not.toBeInTheDocument();
      expect(screen.queryByText(created.goal)).not.toBeInTheDocument();
    }
    expect(network.mock.calls.filter(([, options]) => options?.method === 'POST')).toHaveLength(1);
  });

  it('drops a taskless binding resolved in the same act as a room switch', async () => {
    const roomOne = thread('t1', null);
    const roomTwo = thread('t2', null);
    const stale = projection('stale-parent', 't1', 'discussing');
    const staleResult: StartWorkResult = {
      disposition: 'created', parent_id: 'stale-parent', thread_id: 't1', state: 'discussing',
      facilitator_id: 'host', owner_ids: ['host', 'peer'], duplicate_resume_count: 0,
      scheduled: true, session: stale,
    };
    let resolveStart: ((value: Response) => void) | undefined;
    seed([roomOne, roomTwo]);
    const fetchMock = installNetwork({ details: {} });
    fetchMock.mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (init?.method === 'POST' && url === '/api/threads/t1/start-work') {
        return new Promise<Response>(resolve => { resolveStart = resolve; });
      }
      if (url === '/api/voice/health') {
        return Promise.resolve(json({ primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true }));
      }
      if (url.endsWith('/chat/history')) return Promise.resolve(json({ memories: [] }));
      if (url.endsWith('/profile')) return Promise.resolve(json({ voiceProfile: null }));
      if (/\/api\/threads\/[^/]+\/messages\?limit=200$/.test(url)) return Promise.resolve(json({ messages: [] }));
      if (/\/api\/threads\/[^/]+\/inputs$/.test(url)) return Promise.resolve(json({ inputs: [] }));
      if (/\/api\/artifacts\/thread\//.test(url)) return Promise.resolve(json({ artifacts: [] }));
      return Promise.resolve(json({}));
    });
    const view = render(<ProfileChatTab agentId="host" threadId="t1" />);
    await screen.findByTestId('workspace-files-rail');
    fireEvent.click(screen.getByTestId('workspace-start-work-open'));
    fireEvent.change(screen.getByTestId('workspace-start-work-goal'), { target: { value: stale.goal } });
    fireEvent.change(screen.getByTestId('workspace-start-work-criteria'), { target: { value: stale.success_criteria.join('\n') } });
    fireEvent.change(screen.getByTestId('workspace-start-work-deliverable'), { target: { value: stale.expected_deliverable } });
    fireEvent.click(screen.getByTestId('workspace-start-work-confirm'));
    await waitFor(() => expect(resolveStart).toBeTypeOf('function'));

    await act(async () => {
      resolveStart?.(json(staleResult));
      view.rerender(<ProfileChatTab agentId="host" threadId="t2" />);
    });

    expect(useStore.getState().crewSessionsByParent.has('stale-parent')).toBe(false);
    expect(useStore.getState().chatThreads.get('t1')?.task_id).toBeNull();
    expect(useStore.getState().chatThreads.get('t2')?.task_id).toBeNull();
    expect(screen.queryByText(stale.goal)).toBeNull();
    expect(screen.queryByTestId('crew-collaboration-panel')).toBeNull();
  });

  it('forwards an owned result command to metadata GET and the existing rail viewer', async () => {
    const room = thread('t1', 'p1');
    const done = projection('p1', 't1', 'done');
    seed([room]);
    const fetchMock = installNetwork({ details: { p1: done } });
    render(<ProfileChatTab agentId="host" threadId="t1" />);

    fireEvent.click(await screen.findByRole('button', { name: 'Open CrewSession result artifact' }));

    expect(await screen.findByTestId('workspace-files-preview')).toBeTruthy();
    expect(fetchMock.mock.calls.some(([url]) => String(url) === '/api/artifacts/artifact-1')).toBe(true);
    expect(fetchMock.mock.calls.filter(([, init]) => ['POST', 'PATCH', 'DELETE'].includes(String(init?.method ?? 'GET')))).toEqual([]);
  });
});