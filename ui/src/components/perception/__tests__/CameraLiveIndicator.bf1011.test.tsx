/**
 * BF-1011 (#1898) — CameraLiveIndicator's offline-STT badge.
 *
 * "Model loaded" is the in-browser Whisper worker's own confirmation, published through the
 * transformers STT status store. It is not /api/voice/health, which reports configuration:
 * a healthy backend is not a loaded model. The real status store and the real component are
 * used; the fetch stub reports a healthy backend so a health-derived badge would say "ready".
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, cleanup, act } from '@testing-library/react';

import CameraLiveIndicator from '../CameraLiveIndicator';
import { useCameraStore } from '../../../store/useCameraStore';
import { useSettingsStore } from '../../../store/useSettingsStore';
import {
  setTransformersSttStatus,
  _resetTransformersSttStatus,
  type TransformersSttStatus,
} from '../../../audio/transformersSttStatus';

const MODEL = 'Xenova/whisper-medium.en';

function makeSnapshot() {
  return {
    config: {
      perception: { enabled: true, vad_engagement_enabled: false },
      cognitive: { offline_stt_enabled: true, llm_base_url_vision: '', llm_model_vision: '' },
    },
    secret_present: {},
    sections: [],
    domain_counts: {},
    domain_order: [],
    section_count: 0,
    config_path: '/tmp/system.yaml',
    uptime_seconds: 1,
    csrf_token: 'tk',
  };
}

function setStatus(next: TransformersSttStatus): void {
  act(() => { setTransformersSttStatus(next); });
}

function expectNotLoaded(): void {
  const badge = screen.getByTestId('perception-stt-badge');
  expect(badge.getAttribute('data-model-loaded')).toBe('false');
  expect(badge.getAttribute('aria-label')).toBe('offline STT armed; model not loaded');
}

describe('CameraLiveIndicator STT badge (BF-1011)', () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    _resetTransformersSttStatus();
    useCameraStore.setState({ active: true, sessionId: 'cam-1', error: null, framesSent: 0, fps: 1 });
    useSettingsStore.setState({ snapshot: makeSnapshot() as any } as any);
    fetchMock = vi.fn(async () => ({
      ok: true,
      json: async () => ({ healthy: true, backend_available: true }),
    }));
    global.fetch = fetchMock as any;
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    _resetTransformersSttStatus();
  });

  it.each<[string, TransformersSttStatus]>([
    ['idle', { state: 'idle' }],
    ['resolving', { state: 'resolving' }],
    ['loading', { state: 'loading', model: MODEL, fraction: 0.5 }],
    ['error', { state: 'error', model: MODEL, failure: 'load-failed' }],
  ])('says armed; model not loaded while the status is %s, though health reports healthy', async (_name, status) => {
    render(<CameraLiveIndicator />);
    // Let any health-derived badge settle before asserting that it did not.
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    setStatus(status);
    expectNotLoaded();
  });

  it('says ready only once the worker confirms the model, and drops the claim on failure', async () => {
    render(<CameraLiveIndicator />);
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    expectNotLoaded();

    setStatus({ state: 'ready', model: MODEL });
    const badge = screen.getByTestId('perception-stt-badge');
    expect(badge.getAttribute('data-model-loaded')).toBe('true');
    expect(badge.getAttribute('aria-label')).toBe('offline STT ready');

    setStatus({ state: 'error', model: MODEL, failure: 'inference-failed' });
    expectNotLoaded();
  });

  it('never reads /api/voice/health', async () => {
    render(<CameraLiveIndicator />);
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    setStatus({ state: 'ready', model: MODEL });
    const urls = fetchMock.mock.calls.map((call) => String(call[0]));
    expect(urls.filter((url) => url.includes('/api/voice/health'))).toEqual([]);
  });
});
