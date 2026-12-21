// AD-720e (Wave 159): audio attachment renders as <audio controls>; non-image,
// non-audio falls back to file icon; image still renders as <img>.

import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, fireEvent, cleanup, act, waitFor } from '@testing-library/react';
import { IntentSurface } from '../components/IntentSurface';
import { useStore } from '../store/useStore';
import { useSettingsStore } from '../store/useSettingsStore';
import * as voiceActivity from '../audio/voiceActivity';
import * as wakeWord from '../audio/wakeWord';
import { soundEngine } from '../audio/soundEngine';
import {
  armConversationMode,
  disarmConversationMode,
  getConversationState,
  _resetConversationControllerForTests,
  type OpenMicCapture,
} from '../audio/conversationController';
import {
  _resetForTests as _resetArbiter,
  acquire,
  currentHolder,
  release,
  PRIORITY_CONVERSATION,
  PRIORITY_PRESS_TO_TALK,
  PRIORITY_WAKE_WORD,
  type Lease,
} from '../audio/speechRecognitionArbiter';

function uploadResponse(mime: string, sha: string) {
  return {
    ok: true,
    json: async () => ({
      attachment_id: sha,
      url: '/api/chat/attachments/' + sha,
      mime,
      sha256: sha,
      size_bytes: 8,
    }),
  };
}

describe('issue1367 ownership IntentSurface real STT', () => {
  type PostedJob = {
    type: 'transcribe'; samples: Float32Array; sampleRate: number;
    captureId?: string; jobId?: string;
  };

  async function setupCapture({ model = 'Xenova/whisper-tiny.en', prime = true }: { model?: string; prime?: boolean } = {}) {
    const stt = await vi.importActual<typeof import('../audio/transformersStt')>('../audio/transformersStt');
    stt._resetTransformersStt();
    vi.useFakeTimers();
    // BF-1011: init waits for the configured model; answer it here and, by default, prime it so existing init assertions stay synchronous.
    stt._setTransformersHealthSource(() => Promise.resolve({ engine: 'transformers', model }));
    if (prime) await stt._primeTransformersModel();
    const previousSettings = useSettingsStore.getState();
    const previousStore = useStore.getState();
    const taps = new Set<voiceActivity.PcmTapHandler>();
    const jobs: PostedJob[] = [];
    const sequences = new Map<PostedJob, number>();
    const events = new Map<string, Set<EventListener>>();
    const worker = {
      postMessage: vi.fn((message: { type: string }) => {
        if (message.type === 'transcribe') jobs.push(message as PostedJob);
      }),
      addEventListener: (type: string, listener: EventListener) => {
        if (!events.has(type)) events.set(type, new Set());
        events.get(type)!.add(listener);
      },
      removeEventListener: (type: string, listener: EventListener) => { events.get(type)?.delete(listener); },
      terminate: vi.fn(),
    };
    vi.spyOn(voiceActivity, 'subscribePcm').mockImplementation((handler) => {
      taps.add(handler);
      return () => { taps.delete(handler); };
    });
    vi.spyOn(wakeWord, 'startWakeWordLoop').mockResolvedValue(undefined);
    vi.spyOn(wakeWord, 'stopWakeWordLoop').mockImplementation(() => {});
    vi.spyOn(soundEngine, 'playIntentRouting').mockImplementation(() => {});
    const fetchSpy = vi.spyOn(global, 'fetch').mockResolvedValue({
      ok: true, json: async () => ({ response: 'Acknowledged.' }),
    } as Response);
    const submissions = () => fetchSpy.mock.calls.filter(([url, options]) =>
      String(url) === '/api/chat' && options?.method === 'POST');
    stt._setTransformersWorkerOverride(() => worker as unknown as Worker);
    const armSpy = vi.spyOn(stt, 'armTransformersStt');
    const subscribeSpy = vi.spyOn(stt, 'onTransformersTranscript');
    useSettingsStore.setState({ snapshot: {
      config: { cognitive: { offline_stt_enabled: true } }, secret_present: {},
      sections: [], domain_counts: {}, domain_order: [], section_count: 0,
      config_path: '', uptime_seconds: 0, csrf_token: '',
    } });
    useStore.setState({ wakeWordEnabled: true, voiceEnabled: false, processing: false, bridgeOpen: false });
    const start = (): void => { for (const tap of [...taps]) tap.onSpeechStart?.(0); };
    const frame = (samples: number[]): void => {
      for (const tap of [...taps]) tap.onFrame(new Float32Array(samples), 16000);
    };
    const end = (): void => { for (const tap of [...taps]) tap.onSpeechEnd?.(30); };
    const utterance = (samples: number[]): PostedJob[] => {
      const before = jobs.length;
      start(); frame(samples); end();
      return jobs.slice(before);
    };
    const reply = (job: PostedJob, payload: Record<string, unknown>): void => {
      const sequence = (sequences.get(job) ?? 0) + 1;
      sequences.set(job, sequence);
      const event = new MessageEvent('message', {
        data: { ...payload, captureId: job.captureId, jobId: job.jobId, sequence },
      });
      for (const listener of [...(events.get('message') ?? [])]) listener(event);
    };
    const finish = (job: PostedJob, text: string): void => {
      reply(job, { type: 'transcribing', active: true });
      reply(job, { type: 'transcript', text, isPartial: false });
      reply(job, { type: 'transcribing', active: false });
      reply(job, { type: 'complete', outcome: 'success' });
    };
    const dispose = (): void => {
      cleanup();
      stt._resetTransformersStt();
      taps.clear();
      useSettingsStore.setState(previousSettings, true);
      useStore.setState(previousStore, true);
      vi.clearAllTimers();
      vi.useRealTimers();
    };
    return { stt, taps, jobs, worker, armSpy, subscribeSpy, submissions, start, frame, end, utterance, reply, finish, dispose };
  }

  it.each(['success', 'empty', 'error'] as const)('U1 arm-before-subscribe routes a job of the main chat scope: %s', async (outcome) => {
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      // U1 (BF-1090): the main chat arms and subscribes in one capture scope of its own, not the legacy domain.
      const scope = capture.armSpy.mock.calls[0]?.[0];
      expect(typeof scope).toBe('symbol');
      expect(capture.subscribeSpy.mock.calls[0]?.[1]).toBe(scope);
      expect(capture.armSpy.mock.invocationCallOrder[0]).toBeLessThan(capture.subscribeSpy.mock.invocationCallOrder[0]);
      expect(capture.stt._isArmed()).toBe(true);
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.125, 0.25, 0.5]); });
      expect(posted).toHaveLength(1);
      const job = posted[0];
      expect(Array.from(job.samples)).toEqual([0.125, 0.25, 0.5]);
      expect(job.sampleRate).toBe(16000);
      expect(job.captureId).toEqual(expect.any(String));
      expect(job.jobId).toEqual(expect.any(String));
      act(() => {
        if (outcome === 'error') capture.reply(job, { type: 'complete', outcome: 'error' });
        else capture.finish(job, outcome === 'empty' ? '   ' : 'legacy surface report');
      });
      if (outcome === 'success') {
        expect(screen.getByPlaceholderText('Ask ProbOS...')).toHaveValue('legacy surface report');
      }
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      if (outcome === 'success') {
        expect(capture.submissions()).toHaveLength(1);
        expect(JSON.parse(String(capture.submissions()[0][1]?.body)).message).toBe('legacy surface report');
        expect(useStore.getState().chatHistory.filter((message) => message.role === 'user').map((message) => message.text))
          .toEqual(['legacy surface report']);
        expect(screen.getByText('legacy surface report')).toBeTruthy();
      } else {
        expect(capture.submissions()).toEqual([]);
        expect(useStore.getState().chatHistory).toEqual([]);
      }
      act(() => { capture.finish(job, 'late settled surface text'); });
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(capture.submissions()).toHaveLength(outcome === 'success' ? 1 : 0);
    } finally { capture.dispose(); }
  });

  it.each(['disable', 'unmount'] as const)('U2 %s preserves scoped PCM and fences late replies of the cancelled main chat capture from the restarted UI', async (shutdown) => {
    const capture = await setupCapture();
    const releases: Array<() => void> = [];
    try {
      let surface = render(<IntentSurface />);
      let oldJobs: PostedJob[] = [];
      act(() => { oldJobs = capture.utterance([0.125]); });
      expect(oldJobs).toHaveLength(1);
      expect(Array.from(oldJobs[0].samples)).toEqual([0.125]);
      const scope = Symbol('surface sibling');
      const scopedTranscript = vi.fn();
      releases.push((capture.stt.onTransformersTranscript as (listener: (text: string) => void, scope?: symbol) => () => void)(scopedTranscript, scope));
      releases.push((capture.stt.armTransformersStt as (scope?: symbol) => () => void)(scope));
      act(() => { capture.start(); capture.frame([0.5, 0.25]); });
      if (shutdown === 'disable') act(() => { useStore.setState({ wakeWordEnabled: false }); });
      else surface.unmount();
      const before = capture.jobs.length;
      act(() => { capture.frame([0.75]); capture.end(); });
      const survivors = capture.jobs.slice(before);
      expect(survivors).toHaveLength(1);
      const survivor = survivors[0];
      expect(Array.from(survivor.samples)).toEqual([0.5, 0.25, 0.75]);
      expect(survivor.captureId).toEqual(expect.any(String));
      expect(survivor.captureId).not.toBe(oldJobs[0].captureId);
      expect(capture.worker.terminate).not.toHaveBeenCalled();
      expect(capture.worker.postMessage.mock.calls.filter(([message]) => message.type === 'init')).toHaveLength(1);
      if (shutdown === 'disable') act(() => { useStore.setState({ wakeWordEnabled: true }); });
      else surface = render(<IntentSurface />);
      act(() => {
        capture.finish(oldJobs[0], 'cancelled surface text');
        capture.finish(survivor, 'private scoped surface text');
      });
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(scopedTranscript.mock.calls).toEqual([['private scoped surface text']]);
      expect(capture.submissions()).toEqual([]);
      expect(useStore.getState().chatHistory).toEqual([]);
      expect(screen.queryByDisplayValue(/cancelled surface|private scoped/)).toBeNull();
      let fresh: PostedJob[] = [];
      act(() => { fresh = capture.utterance([0.875]); });
      expect(fresh).toHaveLength(2);
      const mainChat = fresh.find((job) => job.captureId !== survivor.captureId)!;
      const sibling = fresh.find((job) => job.captureId === survivor.captureId)!;
      expect(mainChat).toBeDefined();
      expect(sibling).toBeDefined();
      expect(Array.from(mainChat.samples)).toEqual([0.875]);
      act(() => { capture.finish(mainChat, 'fresh surface report'); capture.finish(sibling, 'fresh scoped report'); });
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(capture.submissions()).toHaveLength(1);
      expect(JSON.parse(String(capture.submissions()[0][1]?.body)).message).toBe('fresh surface report');
      expect(scopedTranscript.mock.calls).toEqual([['private scoped surface text'], ['fresh scoped report']]);
      expect(useStore.getState().chatHistory.filter((message) => message.role === 'user').map((message) => message.text))
        .toEqual(['fresh surface report']);
      surface.unmount();
    } finally {
      for (const release of releases.reverse()) release();
      capture.dispose();
    }
  });

  it('BF-1011 wake-word arm first init carries the configured model', async () => {
    const capture = await setupCapture({ model: 'Xenova/whisper-medium.en', prime: false });
    try {
      render(<IntentSurface />);
      expect(capture.stt._isArmed()).toBe(true);
      expect(capture.worker.postMessage).not.toHaveBeenCalled();
      await act(async () => { await capture.stt._primeTransformersModel(); });
      expect(capture.worker.postMessage.mock.calls[0][0]).toEqual({ type: 'init', model: 'Xenova/whisper-medium.en' });
    } finally { capture.dispose(); }
  });

  /** BF-1090: arms the conversation controller as a profile's open mic does, with a call-path submit. */
  function armOpenMic() {
    const submitTranscript = vi.fn(async (_text: string, _history: Array<{ role: string; content: string }>) => undefined);
    const handles: OpenMicCapture[] = [];
    // BF-1095: the arm changes the arbiter's holder, which a mounted main chat renders.
    act(() => { armConversationMode({ agentId: 'ezri', submitTranscript, onCapture: (handle) => { handles.push(handle); } }); });
    expect(handles).toHaveLength(1);
    return { submitTranscript, openMic: handles[0] };
  }

  it.each(['wake-word mode first', 'open mic first'] as const)('S1 turning wake-word mode off leaves the open mic hearing (%s)', async (order) => {
    // S1: with a profile's open mic armed and the main chat's wake-word capture yielded to it (BF-1095), turning
    // wake-word mode off leaves the open mic's capture hearing, and its utterance is submitted.
    const capture = await setupCapture();
    try {
      const surfaceFirst = order === 'wake-word mode first';
      if (surfaceFirst) render(<IntentSurface />);
      const { submitTranscript, openMic } = armOpenMic();
      if (!surfaceFirst) render(<IntentSurface />);
      expect(getConversationState()).toBe('listening');
      expect(openMic.live()).toBe(true);
      expect(capture.stt._isArmed()).toBe(true);
      act(() => { useStore.setState({ wakeWordEnabled: false }); });
      expect(openMic.live()).toBe(true);
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.5, 0.25]); });
      expect(posted).toHaveLength(1);
      act(() => { capture.finish(posted[0], 'open mic still hears'); });
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(submitTranscript).toHaveBeenCalledTimes(1);
      expect(submitTranscript).toHaveBeenCalledWith('open mic still hears', []);
      expect(capture.submissions()).toEqual([]);
    } finally {
      act(() => { _resetConversationControllerForTests(); }); // BF-1095: the release changes the holder the main chat renders
      _resetArbiter();
      capture.dispose();
    }
  });

  it.each(['wake-word mode first', 'open mic first'] as const)('S2 the open mic ending leaves the main chat hearing (%s)', async (order) => {
    // S2: with a profile's open mic armed and the main chat's wake-word capture yielded to it (BF-1095), the main
    // chat's capture hears again after the open mic's release, and its utterance is submitted to the main chat.
    const capture = await setupCapture();
    try {
      const surfaceFirst = order === 'wake-word mode first';
      if (surfaceFirst) render(<IntentSurface />);
      const { submitTranscript, openMic } = armOpenMic();
      if (!surfaceFirst) render(<IntentSurface />);
      expect(getConversationState()).toBe('listening');
      expect(openMic.live()).toBe(true);
      act(() => { disarmConversationMode(); });
      expect(getConversationState()).toBe('inactive');
      expect(openMic.live()).toBe(false);
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.5, 0.25]); });
      expect(posted).toHaveLength(1);
      act(() => { capture.finish(posted[0], 'main chat still hears'); });
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(capture.submissions()).toHaveLength(1);
      expect(JSON.parse(String(capture.submissions()[0][1]?.body)).message).toBe('main chat still hears');
      expect(submitTranscript).not.toHaveBeenCalled();
    } finally {
      _resetConversationControllerForTests();
      _resetArbiter();
      capture.dispose();
    }
  });

  it('S3 with the open mic armed, one utterance reaches the open mic only, and the main chat says that it yields', async () => {
    // S3 (BF-1095 changed this case; before it, both captures heard the utterance, #2034 F249): while a profile's open
    // mic holds the microphone, the main chat's capture is not armed and shows the pause notice.
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      expect(screen.queryByTestId('stt-main-chat-yielded')).toBeNull();
      const { submitTranscript, openMic } = armOpenMic();
      expect(getConversationState()).toBe('listening');
      expect(openMic.live()).toBe(true);
      expect(screen.getByTestId('stt-main-chat-yielded').textContent)
        .toBe('Hands-free listening paused: a conversation has the microphone.');
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.5, 0.25]); });
      expect(posted).toHaveLength(1);
      expect(screen.queryByTestId('stt-transcript-preview')).toBeNull();
      act(() => { capture.finish(posted[0], 'meant for the profile'); });
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(submitTranscript).toHaveBeenCalledTimes(1);
      expect(submitTranscript).toHaveBeenCalledWith('meant for the profile', []);
      expect(capture.submissions()).toEqual([]);
      expect(screen.queryByDisplayValue('meant for the profile')).toBeNull();
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });

  it.each(['wake-word mode first', 'open mic first'] as const)('Y1 the pause notice clears when the open mic ends, and the main chat hears again (%s)', async (order) => {
    // Y1: the notice shows while the open mic holds the microphone; after its release the main chat's capture is armed
    // again and its utterance is submitted to the main chat.
    const capture = await setupCapture();
    try {
      const surfaceFirst = order === 'wake-word mode first';
      if (surfaceFirst) render(<IntentSurface />);
      armOpenMic();
      if (!surfaceFirst) render(<IntentSurface />);
      expect(getConversationState()).toBe('listening');
      expect(screen.queryByTestId('stt-main-chat-yielded')).not.toBeNull();
      act(() => { disarmConversationMode(); });
      expect(getConversationState()).toBe('inactive');
      expect(screen.queryByTestId('stt-main-chat-yielded')).toBeNull();
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.5]); });
      expect(posted).toHaveLength(1);
      act(() => { capture.finish(posted[0], 'main chat again'); });
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(capture.submissions()).toHaveLength(1);
      expect(JSON.parse(String(capture.submissions()[0][1]?.body)).message).toBe('main chat again');
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });

  it('Y2 a main chat utterance still being transcribed when the open mic takes the microphone is not submitted, and the preview clears', async () => {
    // Y2: the main chat's job is pending (its preview shows) when a profile's open mic is armed.
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.25]); });
      expect(posted).toHaveLength(1);
      expect(screen.queryByTestId('stt-transcript-preview')).not.toBeNull();
      armOpenMic();
      expect(screen.queryByTestId('stt-transcript-preview')).toBeNull();
      expect(screen.queryByTestId('stt-main-chat-yielded')).not.toBeNull();
      act(() => { capture.finish(posted[0], 'spoken before the pause'); });
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(capture.submissions()).toEqual([]);
      expect(screen.queryByDisplayValue('spoken before the pause')).toBeNull();
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });

  it.each<[string, number, string]>([
    ['press_to_talk', PRIORITY_PRESS_TO_TALK, 'press-to-talk'],
    ['other_capture', PRIORITY_CONVERSATION, 'other_capture'],
  ])('Y3 a holder above the wake word (%s) pauses the main chat and is named in the notice', async (holder, priority, named) => {
    // Y3: a holder above PRIORITY_WAKE_WORD, granted at once, pauses the main chat's capture until it releases.
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      const leases: Lease[] = [];
      act(() => {
        const granted = acquire({ holder, priority });
        if (granted !== null) leases.push(granted);
      });
      expect(leases).toHaveLength(1);
      expect(screen.getByTestId('stt-main-chat-yielded').textContent)
        .toBe(`Hands-free listening paused: ${named} has the microphone.`);
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.5]); });
      expect(posted).toEqual([]);
      act(() => { release(leases[0]); });
      expect(screen.queryByTestId('stt-main-chat-yielded')).toBeNull();
      act(() => { posted = capture.utterance([0.75]); });
      expect(posted).toHaveLength(1);
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });

  it('Y4 the wake-word loop holding the arbiter does not pause the main chat', async () => {
    // Y4: the holder is the wake-word loop's own, at PRIORITY_WAKE_WORD.
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      act(() => { acquire({ holder: 'wake_word', priority: PRIORITY_WAKE_WORD }); });
      expect(currentHolder()?.holder).toBe('wake_word');
      expect(screen.queryByTestId('stt-main-chat-yielded')).toBeNull();
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.5]); });
      expect(posted).toHaveLength(1);
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });

  it('Y5 with wake-word mode off, a conversation holding the microphone shows no notice', async () => {
    // Y5: wake-word mode is off before the main chat mounts; a profile's open mic then holds the microphone.
    const capture = await setupCapture();
    try {
      act(() => { useStore.setState({ wakeWordEnabled: false }); });
      render(<IntentSurface />);
      armOpenMic();
      expect(currentHolder()?.holder).toBe('conversation');
      expect(screen.queryByTestId('stt-main-chat-yielded')).toBeNull();
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });

  it('Y6 mounted while the open mic holds the microphone, the main chat never arms its capture', async () => {
    // Y6: the open mic holds the microphone before the main chat mounts; the controller arms only the legacy domain.
    const capture = await setupCapture();
    try {
      armOpenMic();
      expect(currentHolder()?.holder).toBe('conversation');
      const scopedArms = () => capture.armSpy.mock.calls.filter(([scope]) => typeof scope === 'symbol');
      expect(scopedArms()).toEqual([]);
      render(<IntentSurface />);
      expect(screen.queryByTestId('stt-main-chat-yielded')).not.toBeNull();
      expect(scopedArms()).toEqual([]);
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });

  it('Y7 a transcript delivered after a holder takes the microphone, before the main chat re-renders, is neither shown nor submitted', async () => {
    // Y7: the grant and the main chat's transcript arrive in one act, so React has not yet run the capture's cleanup
    // when the transcript is delivered (the worker's message is delivered synchronously).
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.25]); });
      expect(posted).toHaveLength(1);
      act(() => {
        acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK });
        capture.finish(posted[0], 'heard as the pause began');
      });
      expect(screen.queryByTestId('stt-main-chat-yielded')).not.toBeNull();
      expect(screen.queryByDisplayValue('heard as the pause began')).toBeNull();
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(capture.submissions()).toEqual([]);
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });

  it('Y8 a transcript delivered before a holder takes the microphone is not submitted when the holder takes it within the 50 ms', async () => {
    // Y8: the transcript is in the main chat's input and its 50 ms submit is pending when press-to-talk takes the
    // microphone; the text stays in the input, unsent.
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.25]); });
      expect(posted).toHaveLength(1);
      act(() => { capture.finish(posted[0], 'said before the pause'); });
      expect(screen.queryByDisplayValue('said before the pause')).not.toBeNull();
      act(() => { acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK }); });
      expect(screen.queryByTestId('stt-main-chat-yielded')).not.toBeNull();
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(capture.submissions()).toEqual([]);
      expect(screen.queryByDisplayValue('said before the pause')).not.toBeNull();
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });

  it('Y9 a holder granted and released within the 50 ms still stops the pending submit, and leaves no notice', async () => {
    // Y9: the transcript is in the main chat's input with its 50 ms submit pending; press-to-talk is granted and
    // released in one act, so no holder is left when the 50 ms end. The text stays in the input, unsent.
    const capture = await setupCapture();
    try {
      render(<IntentSurface />);
      let posted: PostedJob[] = [];
      act(() => { posted = capture.utterance([0.25]); });
      expect(posted).toHaveLength(1);
      act(() => { capture.finish(posted[0], 'said before a short lease'); });
      expect(screen.queryByDisplayValue('said before a short lease')).not.toBeNull();
      const leases: Lease[] = [];
      act(() => {
        const granted = acquire({ holder: 'press_to_talk', priority: PRIORITY_PRESS_TO_TALK });
        if (granted !== null) { leases.push(granted); release(granted); }
      });
      expect(leases).toHaveLength(1);
      expect(currentHolder()).toBeNull();
      expect(screen.queryByTestId('stt-main-chat-yielded')).toBeNull();
      await act(async () => { await vi.advanceTimersByTimeAsync(100); });
      expect(capture.submissions()).toEqual([]);
      expect(screen.queryByDisplayValue('said before a short lease')).not.toBeNull();
    } finally {
      act(() => { _resetConversationControllerForTests(); });
      _resetArbiter();
      capture.dispose();
    }
  });
});

beforeEach(() => {
  useStore.setState({
    chatHistory: [],
    activeDag: [],
    pendingRequests: 0,
    agents: new Map(),
  });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

function openShell() {
  render(<IntentSurface />);
  const pillText = screen.queryByText(/Ask ProbOS/);
  if (pillText) {
    const clickable = pillText.closest('div');
    if (clickable) fireEvent.click(clickable);
  }
}

function makeDropEvent(file: File) {
  return {
    preventDefault: vi.fn(),
    dataTransfer: {
      files: [file],
      types: ['Files'],
    },
  };
}

async function dropFile(blob: Blob, name: string, mime: string) {
  const form = document.querySelector('form');
  if (!form) throw new Error('composer form not mounted');
  const file = new File([blob], name, { type: mime });
  await act(async () => {
    fireEvent.drop(form, makeDropEvent(file));
  });
}

describe('IntentSurface AD-720e — audio attachment render', () => {
  it('audio/mpeg attachment renders as <audio controls>', async () => {
    global.fetch = vi.fn().mockResolvedValue(uploadResponse('audio/mpeg', 'aa'.repeat(32))) as unknown as typeof fetch;
    openShell();
    const blob = new Blob([new Uint8Array([0x49, 0x44, 0x33, 0x03])], { type: 'audio/mpeg' });
    await dropFile(blob, 'clip.mp3', 'audio/mpeg');
    await waitFor(() => {
      expect(screen.queryByTestId('attachment-preview')).toBeTruthy();
    });
    const audio = document.querySelector('audio[controls]');
    expect(audio).toBeTruthy();
    expect((audio as HTMLAudioElement).src).toContain('/api/chat/attachments/' + 'aa'.repeat(32));
  });

  it('image/png attachment still renders as <img> (regression)', async () => {
    global.fetch = vi.fn().mockResolvedValue(uploadResponse('image/png', 'bb'.repeat(32))) as unknown as typeof fetch;
    openShell();
    const blob = new Blob([new Uint8Array([0x89, 0x50])], { type: 'image/png' });
    await dropFile(blob, 'pic.png', 'image/png');
    await waitFor(() => {
      expect(screen.queryByTestId('attachment-preview')).toBeTruthy();
    });
    expect(document.querySelector('img')).toBeTruthy();
    expect(document.querySelector('audio')).toBeNull();
  });

  it('application/pdf attachment renders the file-icon fallback', async () => {
    global.fetch = vi.fn().mockResolvedValue(uploadResponse('application/pdf', 'cc'.repeat(32))) as unknown as typeof fetch;
    openShell();
    const blob = new Blob([new Uint8Array([0x25, 0x50, 0x44, 0x46])], { type: 'application/pdf' });
    await dropFile(blob, 'doc.pdf', 'application/pdf');
    await waitFor(() => {
      expect(screen.queryByTestId('attachment-preview')).toBeTruthy();
    });
    expect(document.querySelector('img')).toBeNull();
    expect(document.querySelector('audio')).toBeNull();
    // File-icon branch renders an inline svg next to the filename.
    const preview = screen.getByTestId('attachment-preview');
    expect(preview.querySelector('svg')).toBeTruthy();
  });
});
