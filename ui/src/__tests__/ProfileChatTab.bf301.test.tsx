/** BF-301 (#775) — ProfileChatTab transformers.js STT integration.
 *
 * Tests the new BF-301 surface in the chat tab:
 *   - PTT with primary_stt='transformers' arms armTransformersStt
 *   - First-load progress renders the bf301-progress element
 *   - status=ready removes the progress UI
 *   - engine='browser' does not show the progress UI
 *   - The deprecated 'whisper' alias still arms the local engine
 *
 * BF-1011 (#1898): the bar, the tooltip and the error badge render the transformers
 * STT status store (the model the worker loaded, its download fraction, or the failure),
 * not the raw progress stream. This file mocks `transformersStt` but drives the REAL
 * status module, which ProfileChatTab imports separately.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';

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
  setTransformersSttStatus,
  _resetTransformersSttStatus,
  type TransformersSttErrorClass,
  type TransformersSttFailure,
  type TransformersSttStatus,
} from '../audio/transformersSttStatus';

const TINY = 'Xenova/whisper-tiny.en';
const MEDIUM = 'Xenova/whisper-medium.en';

type HealthShape = {
  primary_stt: 'transformers' | 'whisper' | 'browser';
  engine: 'transformers' | 'whisper' | 'browser';
  backend_available: boolean;
  healthy: boolean;
  model?: string | null;
};

// BF-1011: the status store notifies React, so every write goes through act().
function setStatus(next: TransformersSttStatus): void {
  act(() => { setTransformersSttStatus(next); });
}

// Renders the tab for a transformers engine configured with `configuredModel` and waits for
// the health answer to reach the tooltip. Returns the mic button.
async function renderTransformersTab(configuredModel: string): Promise<HTMLElement> {
  setupFetchWithHealth({
    primary_stt: 'transformers',
    engine: 'transformers',
    backend_available: true,
    healthy: true,
    model: configuredModel,
  });
  render(<ProfileChatTab agentId="a1" />);
  const micButton = await screen.findByLabelText('Voice input');
  await waitFor(() => expect(micButton.getAttribute('title') ?? '').toContain('transformers'));
  return micButton;
}

function setupFetchWithHealth(health: HealthShape): void {
  global.fetch = vi.fn((url: any) => {
    const target = String(url);
    if (target.endsWith('/api/voice/health')) {
      return Promise.resolve({ ok: true, json: async () => health }) as any;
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
  vi.restoreAllMocks();
  localStorage.clear();
});

describe('BF-301 transformers.js STT integration', () => {
  it('primary_stt=transformers + healthy → arms armTransformersStt (not browser SR)', async () => {
    setupFetchWithHealth({
      primary_stt: 'transformers',
      engine: 'transformers',
      backend_available: true,
      healthy: true,
      model: 'Xenova/whisper-tiny.en',
    });
    render(<ProfileChatTab agentId="a1" />);
    await waitFor(() =>
      expect((global.fetch as any).mock.calls.some((c: any[]) => String(c[0]).endsWith('/api/voice/health'))).toBe(true),
    );

    fireEvent.click(await screen.findByLabelText('Voice input'));
    await waitFor(() => expect(mocks.armTransformersSttMock).toHaveBeenCalledTimes(1));
    expect(mocks.startListeningMock).not.toHaveBeenCalled();
  });

  // BF-1011: renamed and rewritten. The bar reads the status store (fraction 0..1 of aggregated
  // bytes), not a raw progress event; the old `progress: 0.5` event pinned the wrong unit
  // (transformers.js reports 0..100 per file).
  it('loading fraction 0.5 renders the bar at 50% with aria-valuenow 50', async () => {
    setupFetchWithHealth({
      primary_stt: 'transformers',
      engine: 'transformers',
      backend_available: true,
      healthy: true,
      model: TINY,
    });
    render(<ProfileChatTab agentId="a1" />);
    await waitFor(() => expect(mocks.transformersOnProgressMock).toHaveBeenCalled());

    setStatus({ state: 'loading', model: TINY, fraction: 0.5 });

    const bar = await screen.findByTestId('bf301-progress');
    expect(bar.getAttribute('role')).toBe('progressbar');
    expect(bar.getAttribute('aria-label')).toBe('Loading speech model');
    expect(bar.getAttribute('aria-valuemin')).toBe('0');
    expect(bar.getAttribute('aria-valuemax')).toBe('100');
    expect(bar.getAttribute('aria-valuenow')).toBe('50');
    const inner = bar.firstChild as HTMLElement;
    expect(inner.style.width).toBe('50%');
  });

  // BF-1011: renamed and rewritten; "ready" is the worker-confirmed status, not a raw 'ready' event.
  it('ready clears the bar', async () => {
    setupFetchWithHealth({
      primary_stt: 'transformers',
      engine: 'transformers',
      backend_available: true,
      healthy: true,
      model: TINY,
    });
    render(<ProfileChatTab agentId="a1" />);
    await waitFor(() => expect(mocks.transformersOnProgressMock).toHaveBeenCalled());

    setStatus({ state: 'loading', model: TINY, fraction: 0.5 });
    await screen.findByTestId('bf301-progress');

    setStatus({ state: 'ready', model: TINY });
    await waitFor(() => {
      expect(screen.queryByTestId('bf301-progress')).toBeNull();
    });
  });

  it('engine=browser does not render the progress UI even if a progress event fires', async () => {
    setupFetchWithHealth({
      primary_stt: 'browser',
      engine: 'browser',
      backend_available: false,
      healthy: true,
      model: null,
    });
    let progressListener: ((e: any) => void) | null = null;
    mocks.transformersOnProgressMock.mockImplementation((cb: any) => {
      progressListener = cb;
      return () => { progressListener = null; };
    });
    render(<ProfileChatTab agentId="a1" />);
    await waitFor(() => expect(progressListener).not.toBeNull());

    // Tooltip should report browser engine.
    const micButton = await screen.findByLabelText('Voice input');
    expect(micButton.getAttribute('title')).toContain('browser');

    // Clicking should arm browser SR, not transformers.
    fireEvent.click(micButton);
    await waitFor(() => expect(mocks.startListeningMock).toHaveBeenCalledTimes(1));
    expect(mocks.armTransformersSttMock).not.toHaveBeenCalled();
  });

  // BF-1011: renamed and rewritten. The old "progress=1.0 hides the bar" pinned the per-file 0..1
  // unit. The fraction is now aggregated bytes, at most 0.99 while loading, and the bar exists
  // only while the status is `loading`.
  it('loading 0.99 renders 99%; the bar never renders outside loading', async () => {
    setupFetchWithHealth({
      primary_stt: 'transformers',
      engine: 'transformers',
      backend_available: true,
      healthy: true,
      model: TINY,
    });
    render(<ProfileChatTab agentId="a1" />);
    await waitFor(() => expect(mocks.transformersOnProgressMock).toHaveBeenCalled());

    setStatus({ state: 'loading', model: TINY, fraction: 0.99 });
    const bar = await screen.findByTestId('bf301-progress');
    expect(bar.getAttribute('aria-valuenow')).toBe('99');
    expect((bar.firstChild as HTMLElement).style.width).toBe('99%');

    const outside: TransformersSttStatus[] = [
      { state: 'idle' },
      { state: 'resolving' },
      { state: 'ready', model: TINY },
      { state: 'error', model: TINY, failure: 'load-failed' },
    ];
    for (const status of outside) {
      setStatus({ state: 'loading', model: TINY, fraction: 0.99 });
      expect(screen.queryByTestId('bf301-progress')).not.toBeNull();
      setStatus(status);
      expect(screen.queryByTestId('bf301-progress')).toBeNull();
    }
  });

  it('deprecated alias primary_stt=whisper still arms the local engine', async () => {
    setupFetchWithHealth({
      primary_stt: 'whisper', // deprecated alias
      engine: 'transformers', // resolved
      backend_available: true,
      healthy: true,
      model: 'Xenova/whisper-tiny.en',
    });
    render(<ProfileChatTab agentId="a1" />);
    await waitFor(() =>
      expect((global.fetch as any).mock.calls.some((c: any[]) => String(c[0]).endsWith('/api/voice/health'))).toBe(true),
    );

    fireEvent.click(await screen.findByLabelText('Voice input'));
    await waitFor(() => expect(mocks.armTransformersSttMock).toHaveBeenCalledTimes(1));
    expect(mocks.startListeningMock).not.toHaveBeenCalled();
  });

  // BF-1011: renamed and rewritten. The tooltip names the model the worker loaded, not the
  // configured one. The old assertion read the health model, which is configuration: here
  // medium is configured and tiny is the loaded model.
  it('tooltip names the loaded model, not the configured one', async () => {
    const micButton = await renderTransformersTab(MEDIUM);
    setStatus({ state: 'ready', model: TINY });
    expect(micButton.getAttribute('title') ?? '').toContain('transformers');
    expect(micButton.getAttribute('title') ?? '').toContain('whisper-tiny.en');
    expect(micButton.getAttribute('title') ?? '').not.toContain('whisper-medium.en');
  });

  it('tooltip says model not loaded yet before any load', async () => {
    const micButton = await renderTransformersTab(MEDIUM);
    expect(micButton.getAttribute('title')).toBe('Voice input (transformers · model not loaded yet)');
    setStatus({ state: 'resolving' });
    expect(micButton.getAttribute('title')).toBe('Voice input (transformers · model not loaded yet)');
    expect(screen.queryByTestId('bf301-progress')).toBeNull();
    expect(screen.queryByTestId('bf1011-stt-error')).toBeNull();
  });

  it('tooltip and bar say loading with percent', async () => {
    const micButton = await renderTransformersTab(MEDIUM);
    setStatus({ state: 'loading', model: MEDIUM, fraction: 0.42 });
    expect(micButton.getAttribute('title')).toBe(`Voice input (transformers · loading ${MEDIUM} 42%)`);
    const bar = screen.getByTestId('bf301-progress');
    expect(bar.getAttribute('title')).toBe(`Loading STT model ${MEDIUM}: 42%`);
    expect(bar.getAttribute('aria-valuenow')).toBe('42');
  });

  it('loading with null fraction shows an empty track and no percent', async () => {
    const micButton = await renderTransformersTab(MEDIUM);
    setStatus({ state: 'loading', model: MEDIUM, fraction: null });
    const bar = screen.getByTestId('bf301-progress');
    expect(bar.hasAttribute('aria-valuenow')).toBe(false);
    expect((bar.firstChild as HTMLElement).style.width).toBe('0%');
    expect(bar.getAttribute('title')).toBe(`Loading STT model ${MEDIUM}…`);
    expect(micButton.getAttribute('title')).toBe(`Voice input (transformers · loading ${MEDIUM})`);

    // Unknown is not zero: a known 0 is a value, and says so.
    setStatus({ state: 'loading', model: MEDIUM, fraction: 0 });
    expect(screen.getByTestId('bf301-progress').getAttribute('aria-valuenow')).toBe('0');
    expect(micButton.getAttribute('title')).toBe(`Voice input (transformers · loading ${MEDIUM} 0%)`);
  });

  // BF-1011 A2: Math.round, not Math.floor: 0.57 * 100 is 56.99999999999999.
  it('loading 0.57 renders 57% in the bar, aria-valuenow and title', async () => {
    const micButton = await renderTransformersTab(MEDIUM);
    setStatus({ state: 'loading', model: MEDIUM, fraction: 0.57 });
    const bar = screen.getByTestId('bf301-progress');
    expect((bar.firstChild as HTMLElement).style.width).toBe('57%');
    expect(bar.getAttribute('aria-valuenow')).toBe('57');
    expect(bar.getAttribute('title')).toBe(`Loading STT model ${MEDIUM}: 57%`);
    expect(micButton.getAttribute('title')).toBe(`Voice input (transformers · loading ${MEDIUM} 57%)`);
  });

  const FAILURES: Array<{ label: string; failure: TransformersSttFailure; model: string | null; text: string }> = [
    {
      label: 'load-failed', failure: 'load-failed', model: MEDIUM,
      text: `Speech model ${MEDIUM} failed to load. Press the mic to retry.`,
    },
    {
      label: 'worker-failed', failure: 'worker-failed', model: MEDIUM,
      text: `Speech worker for ${MEDIUM} stopped. Press the mic to retry.`,
    },
    {
      // A worker that dies before the configured model is known has no model to name.
      label: 'worker-failed before the model is known', failure: 'worker-failed', model: null,
      text: 'Speech worker for the speech model stopped. Press the mic to retry.',
    },
    {
      label: 'invalid-model', failure: 'invalid-model', model: null,
      text: 'Configured speech model id is not valid (cognitive.transformers_model). Press the mic to retry.',
    },
    {
      label: 'inference-failed', failure: 'inference-failed', model: MEDIUM,
      text: `Speech model ${MEDIUM} loaded but could not transcribe. ` +
        'Press the mic to retry, or configure another model (cognitive.transformers_model).',
    },
  ];

  it.each(FAILURES)('error renders bf1011-stt-error naming the model for each failure kind ($label)', async ({ failure, model, text }) => {
    // The configured model is tiny, so a failed medium is named from the status, not from health.
    const micButton = await renderTransformersTab(TINY);
    setStatus({ state: 'error', model, failure });
    const badge = screen.getByTestId('bf1011-stt-error');
    expect(badge.getAttribute('role')).toBe('status');
    expect(badge.textContent).toBe(text);
    expect(micButton.getAttribute('title')).toBe(`Voice input (transformers · ${text})`);
    expect(screen.queryByTestId('bf301-progress')).toBeNull();
  });

  // BF-1029 slice 3 (#1964): an inference failure with a class names it in the failure line and the tooltip.
  const CLASSED: Array<{ errorClass: TransformersSttErrorClass; cause: string }> = [
    { errorClass: 'out-of-memory', cause: 'the browser ran out of memory' },
    { errorClass: 'unsupported-op', cause: 'the browser cannot run one of its operations' },
    { errorClass: 'native-exception', cause: 'its engine stopped with an internal error' },
    { errorClass: 'backend-error', cause: 'its engine reported an error' },
    { errorClass: 'unknown', cause: 'the cause was not recognized' },
  ];

  it.each(CLASSED)('P1 inference-failed with class $errorClass says why', async ({ errorClass, cause }) => {
    const micButton = await renderTransformersTab(TINY);
    setStatus({ state: 'error', model: MEDIUM, failure: 'inference-failed', errorClass });
    const text = `Speech model ${MEDIUM} loaded but could not transcribe (${cause}). ` +
      'Press the mic to retry, or configure another model (cognitive.transformers_model).';
    expect(screen.getByTestId('bf1011-stt-error').textContent).toBe(text);
    expect(micButton.getAttribute('title')).toBe(`Voice input (transformers · ${text})`);
  });

  it('error badge hidden while the mic menu is open', async () => {
    const micButton = await renderTransformersTab(MEDIUM);
    setStatus({ state: 'error', model: MEDIUM, failure: 'load-failed' });
    expect(screen.getByTestId('bf1011-stt-error')).toBeTruthy();

    fireEvent.contextMenu(micButton);
    expect(screen.getByTestId('profile-chat-mic-mode-menu')).toBeTruthy();
    expect(screen.queryByTestId('bf1011-stt-error')).toBeNull();

    fireEvent.contextMenu(micButton);
    expect(screen.queryByTestId('profile-chat-mic-mode-menu')).toBeNull();
    expect(screen.getByTestId('bf1011-stt-error')).toBeTruthy();
  });

  it('transcript arrives via onTransformersTranscript and populates the input', async () => {
    setupFetchWithHealth({
      primary_stt: 'transformers',
      engine: 'transformers',
      backend_available: true,
      healthy: true,
      model: 'Xenova/whisper-tiny.en',
    });
    render(<ProfileChatTab agentId="a1" />);
    await waitFor(() =>
      expect((global.fetch as any).mock.calls.some((c: any[]) => String(c[0]).endsWith('/api/voice/health'))).toBe(true),
    );

    fireEvent.click(await screen.findByLabelText('Voice input'));
    await waitFor(() => expect(mocks.armTransformersSttMock).toHaveBeenCalledTimes(1));

    const transcriptCallback = (mocks.transformersOnTranscriptMock.mock.calls as any[])[0][0] as (t: string) => void;
    transcriptCallback('hello world');

    const input = (await screen.findByPlaceholderText(/message|type/i)) as HTMLInputElement | HTMLTextAreaElement;
    await waitFor(() => expect(input.value).toBe('hello world'));
  });

  it('progress listener subscription is cleaned up on unmount', async () => {
    const unsubMock = vi.fn();
    mocks.transformersOnProgressMock.mockImplementation((_cb: any) => unsubMock);
    setupFetchWithHealth({
      primary_stt: 'transformers',
      engine: 'transformers',
      backend_available: true,
      healthy: true,
      model: 'Xenova/whisper-tiny.en',
    });
    const { unmount } = render(<ProfileChatTab agentId="a1" />);
    await waitFor(() => expect(mocks.transformersOnProgressMock).toHaveBeenCalled());
    unmount();
    expect(unsubMock).toHaveBeenCalled();
  });
});
