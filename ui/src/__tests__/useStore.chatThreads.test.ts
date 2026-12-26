/**
 * AD-791a vitest #12 — useStore.chatThreads hydration.
 *
 * Asserts the new state slices added by AD-791a:
 *   - ``chatThreads: Map<thread_id, AD791aChatThreadView>`` is hydrated
 *     from a /api/threads payload via ``hydrateChatThreads``.
 *   - ``setChatThread`` upserts a single thread without wiping the rest
 *     of the map.
 *   - ``setActiveThread`` mutates ``activeThreadId``.
 *   - Existing ``agentConversations`` slice continues to behave
 *     identically (no regression — the additions are purely additive).
 */
import { describe, it, expect, beforeEach } from 'vitest';
import { useStore, type AD791aChatThreadView } from '../store/useStore';

function makeThread(id: string, title = id): AD791aChatThreadView {
  return {
    id,
    title,
    participants: ['agent-' + id],
    created_at: 1000,
    last_active_at: 1000,
    pinned: false,
    archived: false,
    metadata: { is_default: true },
  };
}

beforeEach(() => {
  useStore.setState({
    threadIdByAgent: new Map(),
    chatThreads: new Map(),
    activeThreadId: null,
    agentConversations: new Map(),
  });
});

describe('AD-791a useStore.chatThreads slice', () => {
  it('hydrateChatThreads populates the chatThreads map keyed by id', () => {
    const payload = [makeThread('t1', 'Ezri'), makeThread('t2', 'Worf')];
    useStore.getState().hydrateChatThreads(payload);

    const map = useStore.getState().chatThreads;
    expect(map.size).toBe(2);
    expect(map.get('t1')?.title).toBe('Ezri');
    expect(map.get('t2')?.title).toBe('Worf');
  });

  it('setChatThread upserts without clearing existing entries', () => {
    useStore.getState().hydrateChatThreads([makeThread('t1', 'Ezri')]);
    useStore.getState().setChatThread(makeThread('t2', 'Worf'));

    const map = useStore.getState().chatThreads;
    expect(map.size).toBe(2);
    expect(map.get('t1')?.title).toBe('Ezri');
    expect(map.get('t2')?.title).toBe('Worf');

    // Update an existing entry — title swap propagates without wiping
    // siblings.
    useStore.getState().setChatThread({ ...makeThread('t1', 'Ezri Dax') });
    expect(useStore.getState().chatThreads.get('t1')?.title).toBe('Ezri Dax');
    expect(useStore.getState().chatThreads.size).toBe(2);
  });

  it('setActiveThread updates activeThreadId; null clears selection', () => {
    expect(useStore.getState().activeThreadId).toBeNull();
    useStore.getState().setActiveThread('t1');
    expect(useStore.getState().activeThreadId).toBe('t1');
    useStore.getState().setActiveThread(null);
    expect(useStore.getState().activeThreadId).toBeNull();
  });

  it('setThreadForAgent populates threadIdByAgent and survives hydration calls', () => {
    useStore.getState().setThreadForAgent('agent-ezri', 'thread-1');
    useStore.getState().setThreadForAgent('agent-worf', 'thread-2');
    expect(useStore.getState().threadIdByAgent.get('agent-ezri')).toBe('thread-1');
    expect(useStore.getState().threadIdByAgent.get('agent-worf')).toBe('thread-2');

    // ``hydrateChatThreads`` must not clear the agent→thread mapping.
    useStore.getState().hydrateChatThreads([makeThread('t-foo')]);
    expect(useStore.getState().threadIdByAgent.get('agent-ezri')).toBe('thread-1');
  });

  it('S-1 the first thread of a chat takes the draft written before it, and a running upload keeps its count', () => {
    const file = { attachment_id: 'a', url: '/a', mime: 'text/plain', sha256: 'a', size_bytes: 1, filename: 'a.txt' };
    useStore.setState({
      composerDrafts: new Map([['agent:agent-ezri', { text: 'draft', attachments: [file], pendingUploads: 1, error: 'line' }]]),
    });
    useStore.getState().setThreadForAgent('agent-ezri', 'thread-1');
    const drafts = useStore.getState().composerDrafts;
    expect(drafts.get('thread:thread-1')).toEqual({ text: 'draft', attachments: [file], pendingUploads: 0, error: 'line' });
    expect(drafts.get('agent:agent-ezri')).toEqual({ text: '', attachments: [], pendingUploads: 1, error: null });

    // A blank draft that is already there does not keep the text out.
    const blank = { text: '', attachments: [], pendingUploads: 0, error: null };
    useStore.setState({
      composerDrafts: new Map([['agent:agent-worf', { ...blank, text: 'cold' }], ['thread:thread-2', blank]]),
    });
    useStore.getState().setThreadForAgent('agent-worf', 'thread-2');
    expect(useStore.getState().composerDrafts.get('thread:thread-2')).toEqual({ ...blank, text: 'cold' });
    expect(useStore.getState().composerDrafts.get('agent:agent-worf')).toEqual(blank);
  });

  it('S-2 it overwrites no draft that is there, and a later change of thread moves nothing', () => {
    const file = { attachment_id: 'b', url: '/b', mime: 'text/plain', sha256: 'b', size_bytes: 1, filename: 'b.txt' };
    const draft = (text: string, attachments: Array<typeof file> = []) => ({ text, attachments, pendingUploads: 0, error: null });
    useStore.setState({
      composerDrafts: new Map([
        ['agent:agent-ezri', draft('cold')], ['thread:thread-1', draft('there')],
        ['agent:agent-worf', draft('cold')], ['thread:thread-3', draft('', [file])], // a draft of attachments only
      ]),
    });
    useStore.getState().setThreadForAgent('agent-ezri', 'thread-1');
    useStore.getState().setThreadForAgent('agent-ezri', 'thread-2');
    useStore.getState().setThreadForAgent('agent-worf', 'thread-3');
    const drafts = useStore.getState().composerDrafts;
    expect(drafts.get('thread:thread-1')?.text).toBe('there');
    expect(drafts.get('agent:agent-ezri')?.text).toBe('cold');
    expect(drafts.has('thread:thread-2')).toBe(false);
    expect(drafts.get('thread:thread-3')).toEqual(draft('', [file]));
    expect(drafts.get('agent:agent-worf')?.text).toBe('cold');
  });

  it('S-3 a line that is alone in the draft written before the first thread follows the chat into it', () => {
    useStore.setState({
      composerDrafts: new Map([['agent:agent-ezri', { text: '', attachments: [], pendingUploads: 0, error: 'No answer from the vessel. Your message may not have arrived.' }]]),
    });
    useStore.getState().setThreadForAgent('agent-ezri', 'thread-1');
    const drafts = useStore.getState().composerDrafts;
    expect(drafts.get('thread:thread-1')).toEqual({ text: '', attachments: [], pendingUploads: 0, error: 'No answer from the vessel. Your message may not have arrived.' });
    expect(drafts.get('agent:agent-ezri')).toEqual({ text: '', attachments: [], pendingUploads: 0, error: null });
  });

  it('S-4 an empty thread id changes neither the thread of the chat nor its draft', () => {
    useStore.setState({
      composerDrafts: new Map([['agent:agent-ezri', { text: 'draft', attachments: [], pendingUploads: 0, error: null }]]),
    });
    useStore.getState().setThreadForAgent('agent-ezri', '');
    expect(useStore.getState().threadIdByAgent.has('agent-ezri')).toBe(false);
    expect(useStore.getState().composerDrafts.get('agent:agent-ezri')?.text).toBe('draft');
    expect(useStore.getState().composerDrafts.has('thread:')).toBe(false);
    useStore.getState().setThreadForAgent('agent-ezri', 'thread-1');
    expect(useStore.getState().composerDrafts.get('thread:thread-1')?.text).toBe('draft');

    const before = useStore.getState();
    let notified = 0;
    const unsubscribe = useStore.subscribe(() => { notified += 1; });
    useStore.getState().setThreadForAgent('agent-ezri', '');
    unsubscribe();
    expect(useStore.getState().threadIdByAgent.get('agent-ezri')).toBe('thread-1');
    expect(useStore.getState() === before).toBe(true);
    expect(notified).toBe(0);
  });

  it('S-5 a draft of attachments only follows the chat into its first thread, and each draft keeps its own upload count', () => {
    const file = { attachment_id: 'c', url: '/c', mime: 'text/plain', sha256: 'c', size_bytes: 1, filename: 'c.txt' };
    const draft = (attachments: Array<typeof file>, pendingUploads: number) => ({ text: '', attachments, pendingUploads, error: null });
    useStore.setState({
      composerDrafts: new Map([['agent:agent-ezri', draft([file], 1)], ['thread:thread-1', draft([], 2)]]),
    });
    useStore.getState().setThreadForAgent('agent-ezri', 'thread-1');
    const drafts = useStore.getState().composerDrafts;
    expect(drafts.get('thread:thread-1')).toEqual(draft([file], 2));
    expect(drafts.get('agent:agent-ezri')).toEqual(draft([], 1));
  });

  it('S-6 an empty draft written before the first thread does not take down a line that is alone in the thread\'s draft', () => {
    const draft = (error: string | null) => ({ text: '', attachments: [], pendingUploads: 0, error });
    const there = draft('No answer from the vessel. Your message may not have arrived.');
    useStore.setState({
      composerDrafts: new Map([['agent:agent-ezri', draft(null)], ['thread:thread-1', there]]),
    });
    useStore.getState().setThreadForAgent('agent-ezri', 'thread-1');
    expect(useStore.getState().threadIdByAgent.get('agent-ezri')).toBe('thread-1');
    expect(useStore.getState().composerDrafts.get('thread:thread-1')).toBe(there);
    expect(there.error).toBe('No answer from the vessel. Your message may not have arrived.');
  });

  it('does NOT regress agentConversations — adding a thread leaves it untouched', () => {
    // Pre-populate the existing slice via the legacy addAgentMessage path.
    useStore.getState().addAgentMessage('agent-ezri', 'user', 'hi');
    expect(useStore.getState().agentConversations.get('agent-ezri')?.messages.length).toBe(1);

    useStore.getState().hydrateChatThreads([makeThread('t1')]);
    useStore.getState().setActiveThread('t1');

    // agentConversations still has the seeded message — additive slices
    // are isolated from the legacy data model.
    expect(useStore.getState().agentConversations.get('agent-ezri')?.messages.length).toBe(1);
  });
});
