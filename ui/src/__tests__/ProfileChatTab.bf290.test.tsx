/** BF-290 — ProfileChatTab voice input regression tests.
 *
 * Two production-blocking bugs:
 *  1. PTT stuck after whisper fallback (listening state not cleared on
 *     give-up + whisper subscription leak on next press).
 *  2. Conversation mode missing onAgentReply/onStateChange handlers, so
 *     agent replies silently dropped and controller stuck in
 *     agent_speaking forever. Since BF-1135 the arm hands each turn to the
 *     composer's send path (submitTranscript), so there is no reply handler
 *     to miss; the two cases that drove onAgentReply are retired. Their
 *     subjects are covered by ProfileChatTab.openMicSend.bf1135 (O-1, O-9)
 *     and ProfileChatTab.audioControl (the ordinary spoken turn).
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';

const mocks = vi.hoisted(() => ({
  startListeningMock: vi.fn(),
  stopListeningMock: vi.fn(),
  armConversationModeMock: vi.fn(() => () => {}),
  disarmConversationModeMock: vi.fn(),
  armWhisperSttMock: vi.fn(),
  disarmWhisperSttMock: vi.fn(),
  whisperOnTranscriptMock: vi.fn(() => () => {}),
  speakResponseMock: vi.fn(),
  onSpeechEventMock: vi.fn(() => () => {}),
}));

vi.mock('../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  speakResponse: mocks.speakResponseMock,
  stripMarkdownForSpeech: (s: string) => s,
  onSpeechEvent: mocks.onSpeechEventMock,
}));

vi.mock('../audio/speechInput', () => ({
  isSpeechRecognitionSupported: () => true,
  startListening: mocks.startListeningMock,
  stopListening: mocks.stopListeningMock,
}));

vi.mock('../audio/conversationController', () => ({
  armConversationMode: mocks.armConversationModeMock,
  disarmConversationMode: mocks.disarmConversationModeMock,
}));

vi.mock('../audio/transformersStt', () => ({
  armTransformersStt: mocks.armWhisperSttMock,
  disarmTransformersStt: mocks.disarmWhisperSttMock,
  onTransformersTranscript: mocks.whisperOnTranscriptMock,
  onTransformersTranscribing: vi.fn(() => () => {}),
  onTransformersProgress: vi.fn(() => () => {}),
}));

import { ProfileChatTab } from '../components/profile/ProfileChatTab';
import { useStore } from '../store/useStore';

function setDefaultFetch(): void {
  global.fetch = vi.fn((url: any) => {
    const target = String(url);
    if (target.endsWith('/chat/history')) {
      return Promise.resolve({ ok: true, json: async () => ({ memories: [] }) }) as any;
    }
    if (target.endsWith('/profile')) {
      return Promise.resolve({ ok: true, json: async () => ({ voiceProfile: null }) }) as any;
    }
    return Promise.resolve({ ok: true, json: async () => ({}) }) as any;
  }) as any;
}

beforeEach(() => {
  Object.values(mocks).forEach((m) => {
    if (typeof m === 'function' && 'mockReset' in m) (m as any).mockReset();
  });
  mocks.armConversationModeMock.mockReturnValue(() => {});
  mocks.armWhisperSttMock.mockImplementation(() => vi.fn());
  mocks.startListeningMock.mockImplementation(() => ({ cancel: vi.fn() }));
  mocks.whisperOnTranscriptMock.mockReturnValue(vi.fn());
  mocks.onSpeechEventMock.mockReturnValue(() => {});
  localStorage.clear();
  useStore.setState({
    voiceEnabled: true,
    agentConversations: new Map(),
  });
  setDefaultFetch();
  if (!(Element.prototype as any).scrollIntoView) {
    (Element.prototype as any).scrollIntoView = vi.fn();
  }
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  localStorage.clear();
});

describe('BF-290 PTT toggle + whisper fallback cleanup', () => {
  it('two presses: start then stop cancels only the owned browser capture', async () => {
    render(<ProfileChatTab agentId="a1" />);
    const mic = await screen.findByLabelText('Voice input');

    // 1st press — starts browser SR.
    fireEvent.click(mic);
    expect(mocks.startListeningMock).toHaveBeenCalledTimes(1);

    // Issue #1367: cancel this invocation without stopping another owner's backend.
    const armed = await screen.findByLabelText('Stop listening');
    fireEvent.click(armed);
    expect(mocks.startListeningMock.mock.results[0].value.cancel).toHaveBeenCalledTimes(1);
    expect(mocks.stopListeningMock).not.toHaveBeenCalled();
    expect(mocks.disarmWhisperSttMock).not.toHaveBeenCalled();
    await screen.findByLabelText('Voice input');
  });

  it('PTT recovers after whisper fallback give-up (BF-290 setListening(false))', async () => {
    render(<ProfileChatTab agentId="a1" />);

    // Press 1 — empty (drive onError to increment emptyTranscriptCountRef).
    fireEvent.click(await screen.findByLabelText('Voice input'));
    const onError1 = mocks.startListeningMock.mock.calls[0][1] as () => void;
    onError1();
    // Press 2 — empty.
    fireEvent.click(await screen.findByLabelText('Voice input'));
    const onError2 = mocks.startListeningMock.mock.calls[1][1] as () => void;
    onError2();

    // Press 3 — must hit whisper fallback branch and NOT call startListening.
    const beforeStartCount = mocks.startListeningMock.mock.calls.length;
    fireEvent.click(await screen.findByLabelText('Voice input'));
    await waitFor(() => expect(mocks.armWhisperSttMock).toHaveBeenCalledTimes(1));
    expect(mocks.startListeningMock.mock.calls.length).toBe(beforeStartCount);
    expect(mocks.whisperOnTranscriptMock).toHaveBeenCalledTimes(1);
    const unsubscribe = mocks.whisperOnTranscriptMock.mock.results[0].value;

    // BF-290: after arming whisper, listening visual state must be reset
    // so the operator can press again to abort. If setListening(false)
    // is missing, the button stays in 'Stop listening' aria state.
    await screen.findByLabelText('Voice input');

    // Press 4 replaces only this capture's transcript subscription.
    fireEvent.click(await screen.findByLabelText('Voice input'));
    // Mic press starts a fresh session (listening was false, so the
    // non-listening branch runs). After arming whisper above, the empty
    // counter was reset; this press goes to the startListening path.
    // BF-290 disarm happens on the OTHER branch (stop). Drive it: press
    // again to trigger stop.
    const armed4 = await screen.findByLabelText('Stop listening');
    fireEvent.click(armed4);
    const currentHandle = mocks.startListeningMock.mock.results[mocks.startListeningMock.mock.results.length - 1].value;
    expect(currentHandle.cancel).toHaveBeenCalledTimes(1);
    expect(unsubscribe).toHaveBeenCalledTimes(1);
    expect(mocks.stopListeningMock).not.toHaveBeenCalled();
    expect(mocks.disarmWhisperSttMock).not.toHaveBeenCalled();

    // Press 5 — fresh start works.
    const beforeStart5 = mocks.startListeningMock.mock.calls.length;
    fireEvent.click(await screen.findByLabelText('Voice input'));
    expect(mocks.startListeningMock.mock.calls.length).toBe(beforeStart5 + 1);
  });
});

describe('BF-290 conversation mode handler wiring', () => {
  it('armConversationMode receives submitTranscript AND onStateChange handlers, and no onAgentReply', async () => {
    localStorage.setItem('hxi_chat_mic_mode_a1', 'conversation');
    useStore.setState({ voiceEnabled: true });
    render(<ProfileChatTab agentId="a1" />);

    await waitFor(() => expect(mocks.armConversationModeMock).toHaveBeenCalled());
    const opts = (mocks.armConversationModeMock.mock.calls as any[][])[0][0] as any;
    expect(opts).toEqual(
      expect.objectContaining({
        submitTranscript: expect.any(Function),
        onStateChange: expect.any(Function),
      }),
    );
    // BF-1135: the reply belongs to the send path, so no turn waits for a completion signal.
    expect(opts.onAgentReply).toBeUndefined();
  });
});
