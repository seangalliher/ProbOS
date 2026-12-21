// BF-1099 (#2034 F255, F256): the indicator shows the loop parked under a holder above it, and a dropped command.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, act, cleanup } from '@testing-library/react';

vi.mock('../audio/speechInput', () => ({
  startListening: vi.fn(),
  stopListening: vi.fn(),
  isSpeechRecognitionSupported: vi.fn(() => true),
}));
vi.mock('../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  onSpeechEvent: vi.fn(() => () => undefined),
}));

import { WakeWordIndicator } from '../components/WakeWordIndicator';
import {
  startWakeWordLoop,
  _simulateWakeFire,
  _resetForTests as _resetWakeWord,
} from '../audio/wakeWord';
import {
  acquire,
  release,
  PRIORITY_CONVERSATION,
  PRIORITY_PRESS_TO_TALK,
  _resetForTests as _resetArbiter,
  type Lease,
} from '../audio/speechRecognitionArbiter';

const indicator = (container: HTMLElement) => container.querySelector('[data-testid="wake-word-indicator"]');
const parkedLabel = (container: HTMLElement) => container.querySelector('[data-testid="wake-word-parked-label"]');

describe('BF-1099 the wake-word indicator while the loop is parked', () => {
  beforeEach(() => {
    _resetWakeWord();
    _resetArbiter();
  });
  afterEach(() => {
    // Runs after a failed assertion too: the loop, its timers and every lease are released here.
    cleanup();
    _resetWakeWord();
    _resetArbiter();
  });

  it('I-P1: parked under a conversation shows a still dim dot and the holder\'s name; the release re-arms it (#2034 F255)', async () => {
    const conversation = acquire({ holder: 'conversation', priority: PRIORITY_CONVERSATION });
    expect(conversation).not.toBeNull();
    const { container } = render(<WakeWordIndicator />);
    await act(async () => {
      await startWakeWordLoop(() => undefined);
    });
    // On the base: the indicator shows the loop armed (outer ring, breathing) while it does not listen.
    expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-parked');
    expect(parkedLabel(container)?.textContent).toBe('Wake word paused: a conversation has the microphone.');
    expect(container.querySelectorAll('circle')).toHaveLength(1);
    await act(async () => {
      release(conversation!);
      await Promise.resolve();
    });
    expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-armed');
    expect(parkedLabel(container)).toBeNull();
    expect(container.querySelectorAll('circle')).toHaveLength(2);
  });

  it('I-D1: a command dropped at the park is said after the holder\'s name (#2034 F256)', async () => {
    const { container } = render(<WakeWordIndicator />);
    await act(async () => {
      await startWakeWordLoop(() => undefined);
      _simulateWakeFire({ trigger: 'computer', cleanedText: 'open the pod bay' });
    });
    // Premise: the loop is capturing a command.
    expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-capturing');
    let lease: Lease | null = null;
    act(() => {
      lease = acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK });
    });
    expect(lease).not.toBeNull();
    expect(indicator(container)!.getAttribute('data-state')).toBe('fallback-parked');
    expect(parkedLabel(container)?.textContent).toBe(
      'Wake word paused: press-to-talk has the microphone. The command after the wake phrase was not sent.',
    );
  });
});
