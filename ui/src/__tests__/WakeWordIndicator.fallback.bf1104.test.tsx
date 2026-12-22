// BF-1104 (#2034 F261, F262): the indicator says the wake word runs on the browser's speech recognition in every
// fallback state, and shows a recognition that failed to start as off with that reason.
// Real wakeWord, speechInput and arbiter; a faked browser recognizer; fetch stubbed.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, act, cleanup } from '@testing-library/react';

vi.mock('../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  onSpeechEvent: vi.fn(() => () => undefined),
}));

import { WakeWordIndicator } from '../components/WakeWordIndicator';
import { startWakeWordLoop, _simulateCommit, _resetForTests as _resetWakeWord } from '../audio/wakeWord';
import { stopListening } from '../audio/speechInput';
import {
  acquire,
  release,
  PRIORITY_CONVERSATION,
  _resetForTests as _resetArbiter,
  type Lease,
} from '../audio/speechRecognitionArbiter';

const FALLBACK_LABEL =
  'Wake word on browser speech recognition (offline detector not running); some browsers send all it hears to their vendor';
const START_FAILED_LABEL =
  'Voice unavailable: Speech recognition failed to start; switch wake-word listening off and on to retry';

interface FakeRecognizer {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  onresult: ((event: unknown) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  onspeechend: (() => void) | null;
  start: ReturnType<typeof vi.fn>;
  abort: ReturnType<typeof vi.fn>;
  stop: ReturnType<typeof vi.fn>;
}

const recognizers: FakeRecognizer[] = [];

function fakeRecognizerClass() {
  // A regular function, so `new` works (speechInput.test.ts:24-27).
  return vi.fn(function () {
    const recognizer: FakeRecognizer = {
      continuous: false,
      interimResults: false,
      lang: '',
      onresult: null,
      onerror: null,
      onend: null,
      onspeechend: null,
      start: vi.fn(),
      abort: vi.fn(),
      stop: vi.fn(),
    };
    recognizers.push(recognizer);
    return recognizer;
  });
}

function hear(recognizer: FakeRecognizer, transcript: string): void {
  recognizer.onresult!({ results: { length: 1, 0: { 0: { transcript }, isFinal: true } } });
}

const indicator = (container: HTMLElement) => container.querySelector('[data-testid="wake-word-indicator"]');
const fallbackLabel = (container: HTMLElement) => container.querySelector('[data-testid="wake-word-fallback-label"]');

describe('BF-1104 the wake-word indicator\'s fallback label, and a recognition that fails to start', () => {
  beforeEach(() => {
    _resetWakeWord();
    stopListening();
    _resetArbiter();
    recognizers.length = 0;
    vi.stubGlobal('SpeechRecognition', fakeRecognizerClass());
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false })));
  });
  afterEach(() => {
    // Runs after a failed assertion too: the render, the loop, the live recognition and every lease are released here.
    cleanup();
    _resetWakeWord();
    stopListening();
    _resetArbiter();
    vi.unstubAllGlobals();
  });

  it('I-L1: the label says the browser\'s speech recognition is in use, and stays through a capture and its commit (#2034 F261)', async () => {
    const { container } = render(<WakeWordIndicator />);
    await act(async () => {
      await startWakeWordLoop(() => undefined);
    });
    // Premise: the loop runs on the browser recognizer.
    expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-armed');
    // On the base: "Voice unavailable: ONNX runtime failed to load".
    expect(fallbackLabel(container)?.textContent).toBe(FALLBACK_LABEL);
    act(() => {
      hear(recognizers[0], 'computer status report');
    });
    expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-capturing');
    expect(fallbackLabel(container)?.textContent).toBe(FALLBACK_LABEL);
    act(() => {
      _simulateCommit();
    });
    expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-armed');
    expect(fallbackLabel(container)?.textContent).toBe(FALLBACK_LABEL);
  });

  it('I-L2: the label stays while the loop is parked under a conversation and after the re-arm (#2034 F261)', async () => {
    const { container } = render(<WakeWordIndicator />);
    await act(async () => {
      await startWakeWordLoop(() => undefined);
    });
    let conversation: Lease | null = null;
    act(() => {
      conversation = acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
    });
    try {
      // Premise: the conversation parked the loop.
      expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-parked');
      // On the base: no fallback label while parked.
      expect(fallbackLabel(container)?.textContent).toBe(FALLBACK_LABEL);
    } finally {
      await act(async () => {
        if (conversation) release(conversation);
        await Promise.resolve(); // the re-arm runs on a microtask
      });
    }
    expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-armed');
    expect(fallbackLabel(container)?.textContent).toBe(FALLBACK_LABEL);
  });

  it('I-S1: a recognizer whose constructor throws leaves the indicator off and dim, with the failed-start label (#2034 F262)', async () => {
    const ctor = vi.fn(function () {
      throw new Error('SpeechRecognition could not be constructed');
    });
    vi.stubGlobal('SpeechRecognition', ctor);
    const { container } = render(<WakeWordIndicator />);
    await act(async () => {
      await startWakeWordLoop(() => undefined);
    });
    // Premise: speechInput tried to build the loop's recognizer once, and it threw.
    expect(ctor).toHaveBeenCalledTimes(1);
    // On the base: data-state is fallback-armed (amber, breathing) while nothing listens.
    expect(indicator(container)!.getAttribute('data-state')).toBe('off');
    expect(indicator(container)!.getAttribute('data-fallback-reason')).toBe('recognition_start_failed');
    expect(fallbackLabel(container)?.textContent).toBe(START_FAILED_LABEL);
    expect(container.querySelectorAll('circle')).toHaveLength(1); // no outer ring: nothing listens
  });
});
