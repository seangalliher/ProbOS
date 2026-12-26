/** AD-1202, the safe rich content slice (#1142, #2034 F3): an agent's text in a crew room is formatted through the shared
 *  component. The real ProfileChatTab, row, cards and store, and the real stripping of Markdown for speech; the network,
 *  the playback of speech and the microphone are doubles, and react-markdown
 *  is wrapped only to count how often a text is read. */
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({ speak: vi.fn() }));

vi.mock('react-markdown', async (importOriginal) => {
  const actual = await importOriginal<typeof import('react-markdown')>();
  return { ...actual, default: vi.fn(actual.default) };
});

vi.mock('../../../audio/voice', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../../audio/voice')>();
  return {
    ...actual, // `stripMarkdownForSpeech` is the real one: C-5 reads what production hands to speech
    flushSpeechQueue: vi.fn(),
    getServerVoiceCatalogue: vi.fn(async () => null),
    speakResponse: mocks.speak,
    onSpeechEvent: vi.fn(() => () => {}),
    prewarmTts: vi.fn(),
  };
});

vi.mock('../../../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true,
  startListening: vi.fn(),
  stopListening: vi.fn(),
}));

vi.mock('../MeetingView', () => ({ MeetingView: () => null }));

import Markdown from 'react-markdown';
import { ProfileChatTab } from '../ProfileChatTab';
import { useStore } from '../../../store/useStore';
import type { ArtifactView } from '../../../store/useStore';
import type { Agent, AgentProfileMessage } from '../../../store/types';

const AGENT = 'ad1202-agent';
const THREAD = 'ad1202-thread';
const REMOTE = 'https://evil.example/p.png?d=1';
const REPLY = '**Done.**\nNext.';

const NOTES: ArtifactView = {
  id: 'ad1202-notes', thread_id: THREAD, name: 'notes.md', version: 1, content_hash: 'h', mime: 'text/markdown',
  size_bytes: 1, created_by: AGENT, created_at: 1, supersedes: null, _pinned_from_project: false,
};
const CHOICE: ArtifactView = {
  ...NOTES, id: 'ad1202-choice', name: 'a2ui-choice-1.json', mime: 'application/json',
};
const CHOICE_SPEC = JSON.stringify({ kind: 'choice', prompt: 'Which plan?', options: ['Alpha', 'Beta'] });

function resetStore(): void {
  useStore.setState({
    activeProfileAgent: null, activeProfileThreadId: null, activeThreadId: null, agents: new Map(),
    agentConversations: new Map(), threadIdByAgent: new Map(), chatThreads: new Map(), threadMessages: new Map(),
    composerDrafts: new Map(), artifactsByThread: new Map(), selectedArtifactId: null, artifactDrawerCollapsed: false,
    typingAgent: null,
    voiceEnabled: false,
  });
}

function answer(body: Record<string, unknown>): Response {
  return { ok: true, status: 200, json: async () => body, text: async () => JSON.stringify(body) } as unknown as Response;
}

function say(role: AgentProfileMessage['role'], text: string): void {
  useStore.getState().addAgentMessage(AGENT, role, text);
}

async function openChat(threadId?: string): Promise<HTMLElement> {
  render(<ProfileChatTab agentId={AGENT} threadId={threadId} />);
  const log = await screen.findByTestId('chat-transcript');
  await act(async () => { for (let i = 0; i < 20; i += 1) await Promise.resolve(); });
  return log;
}

beforeEach(() => {
  localStorage.clear();
  mocks.speak.mockClear();
  vi.mocked(Markdown).mockClear();
  if (!(Element.prototype as unknown as { scrollIntoView?: unknown }).scrollIntoView) {
    (Element.prototype as unknown as { scrollIntoView: () => void }).scrollIntoView = () => {};
  }
  resetStore();
  useStore.setState({
    agents: new Map([[AGENT, {
      id: AGENT, agentType: 'crew', callsign: 'Vex', displayName: '', pool: 'bridge', state: 'active', confidence: 1,
      trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0] as [number, number, number],
    } as Agent]]),
  });
  vi.stubGlobal('fetch', vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    // The thread's rows are the ones the case wrote, so this read does not answer.
    if (/^\/api\/threads\/[^/]+\/messages/.test(url)) return new Promise<Response>(() => {});
    if (url.endsWith('/chat') && init?.method === 'POST') return Promise.resolve(answer({ response: REPLY }));
    if (url.endsWith('/chat/history')) return Promise.resolve(answer({ memories: [] }));
    if (url.startsWith(`/api/artifacts/thread/${THREAD}`)) {
      return Promise.resolve(answer({ thread_id: THREAD, artifacts: [NOTES, CHOICE] }));
    }
    if (url === `/api/artifacts/${CHOICE.id}/content`) {
      return Promise.resolve({
        ok: true, status: 200, headers: new Headers({ 'content-type': 'application/json' }),
        blob: async () => new Blob([CHOICE_SPEC], { type: 'application/json' }),
      } as unknown as Response);
    }
    return Promise.resolve(answer({}));
  }));
});

afterEach(() => {
  cleanup();
  resetStore();
  localStorage.clear();
  vi.unstubAllGlobals();
});

describe('AD-1202 safe rich content in a crew room', () => {
  it('C-1 an agent reply is formatted, and its remote image is a link', async () => {
    say('agent', `**Ready.** Two checks:\n\n- hull\n- reactor\n\n![chart](${REMOTE})`);
    const log = await openChat();

    expect(within(log).getByText('Ready.').tagName).toBe('STRONG');
    expect(within(log).getAllByRole('listitem')).toHaveLength(2);
    expect(log.querySelectorAll('img[src*="evil.example"]')).toHaveLength(0);
    const link = within(log).getByRole('link', { name: 'chart' });
    expect(link).toHaveAttribute('href', REMOTE);
    expect(link).toHaveAttribute('target', '_blank');
  });

  it('C-2 his own text and a system note stay as they were written', async () => {
    say('user', '**mine**');
    say('system', '**note**');
    const log = await openChat();

    expect(within(log).getByText('**mine**')).toBeInTheDocument();
    expect(within(log).getByText('**note**')).toBeInTheDocument();
    expect(log.querySelector('strong')).toBeNull();
  });

  it('C-3 the stubs between formatted lines are still cards that work, in their place', async () => {
    useStore.setState({
      chatThreads: new Map([[THREAD, {
        id: THREAD, title: 'T', participants: ['captain', AGENT], created_at: 1, last_active_at: 1, metadata: {},
      }]]),
      artifactDrawerCollapsed: true,
    });
    useStore.getState().setThreadMessages(THREAD, [{
      id: 'm1', role: 'agent', authorId: AGENT, callsign: 'Vex', timestamp: 1,
      text: '**Before**\n\n[Artifact: notes.md v1 - 3 lines, text/markdown]\n\n[A2UI: a2ui-choice-1.json v1 - choice]\n3. after',
    }]);
    const log = await openChat(THREAD);

    // Premises: both cards are ready. While they load they hold the same test ids, and cannot be used.
    await waitFor(() => expect(within(log).getByTestId('artifact-card')).toBeEnabled());
    const beta = await within(log).findByRole('button', { name: 'Beta' });
    const card = within(log).getByTestId('artifact-card');
    const choice = within(log).getByTestId('a2ui-choice-card');
    expect(choice).toContainElement(beta);

    const before = within(log).getByText('Before');
    const after = within(log).getByText('after');
    expect(before.tagName).toBe('STRONG');
    expect(after.closest('ol')).toHaveAttribute('start', '3');
    const inOrder = [before, card, choice, after];
    for (let i = 1; i < inOrder.length; i += 1) {
      expect(inOrder[i - 1].compareDocumentPosition(inOrder[i]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    }
    // The blank line between the two cards is left out: nothing stands between them.
    expect(card.parentElement!.nextElementSibling).toContainElement(choice);

    fireEvent.click(card);
    expect(useStore.getState().selectedArtifactId).toBe(NOTES.id);
    expect(useStore.getState().artifactDrawerCollapsed).toBe(false);

    fireEvent.click(beta);
    expect(await within(log).findByText('Done.')).toBeInTheDocument(); // the pick was sent, and its answer is shown
    const sent = vi.mocked(fetch).mock.calls
      .find(([url, init]) => String(url).endsWith('/chat') && init?.method === 'POST');
    expect(JSON.parse(String(sent?.[1]?.body))).toMatchObject({ message: 'Beta', thread_id: THREAD });
    expect(useStore.getState().threadMessages.get(THREAD))
      .toContainEqual(expect.objectContaining({ role: 'user', text: 'Beta' }));
  });

  it('C-4 a keystroke in the composer does not read the replies on screen again', async () => {
    // The rows stay mounted and their texts do not change. A new mount would read them again; no case pins that.
    say('agent', 'one');
    say('agent', 'two');
    say('agent', 'three');
    await openChat();
    const read = vi.mocked(Markdown).mock.calls.length;
    expect(read).toBeGreaterThanOrEqual(3); // premise: the three replies go through the component

    const input = screen.getByPlaceholderText('Message...');
    fireEvent.change(input, { target: { value: 'h' } });
    fireEvent.change(input, { target: { value: 'he' } });

    expect(input).toHaveValue('he'); // premise: the tab was rendered again
    expect(vi.mocked(Markdown).mock.calls).toHaveLength(read);
  });

  it('C-5 a reply that arrives is formatted, its stored text is as received, and speech gets what it got before', async () => {
    useStore.setState({ voiceEnabled: true });
    const log = await openChat();
    const input = screen.getByPlaceholderText('Message...');
    fireEvent.change(input, { target: { value: 'status' } });
    fireEvent.keyDown(input, { key: 'Enter' });

    const done = await within(log).findByText('Done.');
    expect(done.tagName).toBe('STRONG');
    expect(done.closest('p')!.querySelectorAll('br')).toHaveLength(1);
    const rows = useStore.getState().agentConversations.get(AGENT)?.messages ?? [];
    expect(rows[rows.length - 1]).toMatchObject({ role: 'agent', text: REPLY });
    await waitFor(() => expect(mocks.speak).toHaveBeenCalledTimes(1));
    expect(mocks.speak.mock.calls[0][0]).toBe('Done.\nNext.'); // what stripMarkdownForSpeech makes of it, as on the base
  });
});
