/** BF-1022 (#1955) -- the composer's microphone status region (section 3.7 of the build prompt).
 *
 * A microphone that will not open, or a chosen one that is not connected, is said in one status region
 * named "Microphone status", in the corner where BF-1011 says a failed speech model. voiceActivity.ts
 * publishes the state to the store of speechMicDevice.ts; this file publishes by hand, as it would. The
 * mocks and the render helper are those of ProfileChatTab.bf301.test.tsx (the transformers status store
 * is the real one, as there).
 *
 * Each case asserts its premise before the assertion that matters: that the tab rendered, that the region
 * is absent before a status arrives and that the status reached the store, so a tab that never reads the
 * store cannot pass a case by showing nothing.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';

const mocks = vi.hoisted(() => ({
  startListeningMock: vi.fn(),
  stopListeningMock: vi.fn(),
  armConversationModeMock: vi.fn(() => () => {}),
  disarmConversationModeMock: vi.fn(),
  markAgentReplyCompleteMock: vi.fn(),
  armTransformersSttMock: vi.fn(),
  disarmTransformersSttMock: vi.fn(),
  transformersOnTranscriptMock: vi.fn((_cb: (text: string) => void) => () => {}),
  transformersOnTranscribingMock: vi.fn((_cb: (active: boolean) => void) => () => {}),
  transformersOnProgressMock: vi.fn((_cb: (event: any) => void) => () => {}),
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
  markAgentReplyComplete: mocks.markAgentReplyCompleteMock,
}));

vi.mock('../audio/transformersStt', () => ({
  armTransformersStt: mocks.armTransformersSttMock,
  disarmTransformersStt: mocks.disarmTransformersSttMock,
  onTransformersTranscript: mocks.transformersOnTranscriptMock,
  onTransformersTranscribing: mocks.transformersOnTranscribingMock,
  onTransformersProgress: mocks.transformersOnProgressMock,
}));

import { ProfileChatTab } from '../components/profile/ProfileChatTab';
import { useStore } from '../store/useStore';
import {
  SPEECH_MIC_DEVICE_KEY,
  getSpeechMicStatus,
  publishSpeechMicStatus,
  type SpeechMicStatus,
} from '../audio/speechMicDevice';
import { _resetPcmSubscribers, stopVoiceActivity } from '../audio/voiceActivity';
import {
  setTransformersSttStatus,
  _resetTransformersSttStatus,
  type TransformersSttStatus,
} from '../audio/transformersSttStatus';

const TINY = 'Xenova/whisper-tiny.en';

const DENIED: SpeechMicStatus = { state: 'failed', kind: 'denied', detail: 'NotAllowedError', stopped: false };
const DENIED_TEXT =
  "Microphone access is blocked for this site. Allow it in the browser's site settings, then choose Reopen microphone (Bridge, Environment).";
const OPEN: SpeechMicStatus = { state: 'open', label: 'Microphone A', missingChoice: null };

// The status stores notify React, so every write goes through act().
function publish(next: SpeechMicStatus): void {
  act(() => { publishSpeechMicStatus(next); });
  expect(getSpeechMicStatus(), `the ${next.state} status reached the store`).toBe(next);
}

function setSttStatus(next: TransformersSttStatus): void {
  act(() => { setTransformersSttStatus(next); });
}

function setupFetchWithHealth(): void {
  global.fetch = vi.fn((url: any) => {
    const target = String(url);
    if (target.endsWith('/api/voice/health')) {
      return Promise.resolve({
        ok: true,
        json: async () => ({ primary_stt: 'transformers', engine: 'transformers', backend_available: true, healthy: true, model: TINY }),
      }) as any;
    }
    if (target.endsWith('/chat/history')) {
      return Promise.resolve({ ok: true, json: async () => ({ memories: [] }) }) as any;
    }
    if (target.endsWith('/profile')) {
      return Promise.resolve({ ok: true, json: async () => ({ voiceProfile: null }) }) as any;
    }
    return Promise.resolve({ ok: true, json: async () => ({}) }) as any;
  }) as any;
}

// Renders the tab and returns its mic button, whose wrapper is the corner the status regions share.
async function renderTab(): Promise<HTMLElement> {
  setupFetchWithHealth();
  render(<ProfileChatTab agentId="a1" />);
  return screen.findByLabelText('Voice input');
}

beforeEach(() => {
  Object.values(mocks).forEach((m) => {
    if (typeof m === 'function' && 'mockReset' in m) (m as any).mockReset();
  });
  mocks.armConversationModeMock.mockReturnValue(() => {});
  mocks.armTransformersSttMock.mockImplementation(() => vi.fn());
  mocks.transformersOnTranscriptMock.mockReturnValue(() => {});
  mocks.transformersOnTranscribingMock.mockReturnValue(() => {});
  mocks.transformersOnProgressMock.mockReturnValue(() => {});
  mocks.onSpeechEventMock.mockReturnValue(() => {});
  _resetTransformersSttStatus();
  localStorage.clear();
  useStore.setState({
    voiceEnabled: true,
    agentConversations: new Map(),
  });
  if (!(Element.prototype as any).scrollIntoView) {
    (Element.prototype as any).scrollIntoView = vi.fn();
  }
});

afterEach(() => {
  cleanup();
  stopVoiceActivity();
  localStorage.removeItem(SPEECH_MIC_DEVICE_KEY);
  _resetPcmSubscribers();
  vi.restoreAllMocks();
  localStorage.clear();
});

describe('BF-1022 the composer says why the microphone is not open', () => {
  // S1 (section 4): a failed open is said with its reason in one named status region. Premise: the region is absent until the status is published.
  it('a_failed_microphone_shows_its_reason_in_one_named_status_region', async () => {
    const micButton = await renderTab();
    expect(screen.queryByTestId('bf1022-mic-status'), 'no region before a status arrives').toBeNull();

    publish(DENIED);

    const region = screen.getByTestId('bf1022-mic-status');
    expect(region.getAttribute('role')).toBe('status');
    expect(region.getAttribute('aria-label')).toBe('Microphone status');
    expect(region.textContent).toBe(DENIED_TEXT);
    expect(screen.getAllByRole('status', { name: 'Microphone status' })).toEqual([region]);
    expect(region.parentElement, 'the region sits in the corner of the mic button').toBe(micButton.parentElement);

    // The mic-mode popover takes the same corner while it is open.
    fireEvent.contextMenu(micButton);
    expect(screen.getByTestId('profile-chat-mic-mode-menu')).toBeTruthy();
    expect(screen.queryByTestId('bf1022-mic-status')).toBeNull();
    fireEvent.contextMenu(micButton);
    expect(screen.queryByTestId('profile-chat-mic-mode-menu')).toBeNull();
    expect(screen.getByTestId('bf1022-mic-status').textContent).toBe(DENIED_TEXT);
  });

  // S2 (section 4): with a speech-model error and a microphone failure, the corner holds only the microphone region. Premise: the model error shows alone first.
  it('the_microphone_reason_takes_the_place_of_the_speech_model_error', async () => {
    const micButton = await renderTab();
    const corner = micButton.parentElement as HTMLElement;
    setSttStatus({ state: 'error', model: TINY, failure: 'load-failed' });
    expect(screen.getByTestId('bf1011-stt-error'), 'the model error shows alone first').toBeTruthy();
    expect(screen.queryByTestId('bf1022-mic-status')).toBeNull();
    expect(corner.querySelectorAll('[role="status"]')).toHaveLength(1);

    publish(DENIED);

    expect(screen.getByTestId('bf1022-mic-status').textContent).toBe(DENIED_TEXT);
    expect(screen.queryByTestId('bf1011-stt-error')).toBeNull();
    expect(screen.getAllByRole('status', { name: 'Microphone status' })).toHaveLength(1);
    expect(corner.querySelectorAll('[role="status"]'), 'one status region in the corner').toHaveLength(1);

    // Once the microphone is open the model error is said again.
    publish(OPEN);
    expect(screen.queryByTestId('bf1022-mic-status')).toBeNull();
    expect(screen.getByTestId('bf1011-stt-error')).toBeTruthy();
    expect(corner.querySelectorAll('[role="status"]')).toHaveLength(1);
  });

  // S3 (section 4): an open microphone, like every state that has nothing to say, shows no status. Premise: a failed open is shown before each of them.
  it('an_open_microphone_shows_no_status', async () => {
    await renderTab();
    const quiet: SpeechMicStatus[] = [OPEN, { state: 'opening' }, { state: 'refused' }, { state: 'off' }];

    for (const status of quiet) {
      publish(DENIED);
      expect(screen.getByTestId('bf1022-mic-status'), `a failed open is shown before ${status.state}`).toBeTruthy();

      publish(status);
      expect(screen.queryByTestId('bf1022-mic-status'), status.state).toBeNull();
      expect(screen.queryAllByRole('status', { name: 'Microphone status' }), status.state).toHaveLength(0);
    }
  });

  // S4 (section 4): a chosen microphone that is not connected is said, with the device in use. Premise: the region is absent before the status arrives.
  it('a_missing_chosen_microphone_is_said', async () => {
    await renderTab();
    expect(screen.queryByTestId('bf1022-mic-status'), 'no region before a status arrives').toBeNull();

    publish({ state: 'open', label: 'Microphone A', missingChoice: 'Podcast USB' });

    const region = screen.getByTestId('bf1022-mic-status');
    expect(region.getAttribute('role')).toBe('status');
    expect(region.getAttribute('aria-label')).toBe('Microphone status');
    expect(region.textContent).toBe('Your chosen microphone (Podcast USB) is not connected. Using the system default: Microphone A.');
  });
});
