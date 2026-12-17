/** BF-1029 (#1964) — the composer says which speech model it is loading (File 2 of the build prompt, section 4).
 *
 * A speech model that is being asked for, loading, downloading, ready or standing in for the configured one is
 * said in one status region named "Speech model status", in the corner where BF-1011 says a failed model and
 * BF-1022 a microphone that will not open. The mocks and the render helper are those of
 * ProfileChatTab.bf1022.test.tsx. The two status stores are the real ones and this file publishes to them by
 * hand, as ProfileChatTab.bf301.test.tsx does.
 *
 * Each case asserts its premise before the assertion that matters: that the tab rendered, that the status
 * reached the store and the tab, and, where a case advances time, that the fake clock moved and fired the timer
 * the case relies on, so a tab that never reads the stores, or a clock that never fires, cannot pass a case by
 * showing nothing. The first line of each case's comment names the case (§4); the second, its premise.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';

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
import { getSpeechMicStatus, publishSpeechMicStatus, type SpeechMicStatus } from '../audio/speechMicDevice';
import {
  getTransformersSttStatus,
  setTransformersSttStatus,
  _resetTransformersSttStatus,
  type TransformersSttStatus,
} from '../audio/transformersSttStatus';

const TINY = 'Xenova/whisper-tiny.en';
const SMALL = 'Xenova/whisper-small.en';
const MEDIUM = 'Xenova/whisper-medium.en';

const LOADING_TEXT = 'Loading speech model Xenova/whisper-medium.en…';
const DEFAULT_FALLBACK_TEXT =
  'Using Xenova/whisper-tiny.en for now: the vessel did not say which speech model is configured. Checking again until it answers.';
const REMEMBERED_FALLBACK_TEXT =
  'Using Xenova/whisper-small.en, the last speech model the vessel named: the vessel did not answer. Checking again until it answers.';
const IDLE_TITLE = 'Voice input (transformers · model not loaded yet)';

// The status stores notify React, so every write goes through act().
function publish(next: SpeechMicStatus): void {
  act(() => { publishSpeechMicStatus(next); });
  expect(getSpeechMicStatus(), `the ${next.state} status reached the store`).toBe(next);
}

function setSttStatus(next: TransformersSttStatus): void {
  act(() => { setTransformersSttStatus(next); });
  expect(getTransformersSttStatus(), `the ${next.state} status reached the store`).toEqual(next);
}

function getRegion(): HTMLElement {
  return screen.getByRole('status', { name: 'Speech model status' });
}

function queryRegion(): HTMLElement | null {
  return screen.queryByRole('status', { name: 'Speech model status' });
}

// What a screen reader is given: the region's text without the parts marked aria-hidden.
function announcedText(region: Element): string {
  return Array.from(region.childNodes)
    .filter((node) => !(node instanceof Element && node.getAttribute('aria-hidden') === 'true'))
    .map((node) => node.textContent ?? '')
    .join('');
}

// Advances the fake clock inside act() and proves it moved by ``ms``: a clock that never fires would pass a case vacuously.
function advance(ms: number): void {
  const before = Date.now();
  act(() => { vi.advanceTimersByTime(ms); });
  expect(Date.now() - before).toBe(ms);
}

// The timers still pending after the 0 ms ones ran: jsdom's Storage schedules one for the storage event of every write.
function pendingTimers(): number {
  advance(0);
  return vi.getTimerCount();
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
// A case starts from nothing said: both stores are at rest and the corner holds no status region.
async function renderTab(): Promise<HTMLElement> {
  setupFetchWithHealth();
  render(<ProfileChatTab agentId="a1" />);
  const micButton = await screen.findByLabelText('Voice input');
  expect(getTransformersSttStatus()).toEqual({ state: 'idle' });
  expect(getSpeechMicStatus()).toEqual({ state: 'off' });
  expect((micButton.parentElement as HTMLElement).querySelectorAll('[role="status"]')).toHaveLength(0);
  return micButton;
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
  vi.useRealTimers();
  _resetTransformersSttStatus();
  publishSpeechMicStatus({ state: 'off' });
  vi.restoreAllMocks();
  localStorage.clear();
});

describe('BF-1029 the composer says which speech model is loading', () => {
  // P1 (§4): the region says the vessel is being asked which model to load.
  // Premise: the region is absent until the status arrives.
  it('resolving_says_it_is_asking_the_vessel', async () => {
    const micButton = await renderTab();
    const corner = micButton.parentElement as HTMLElement;
    expect(queryRegion(), 'no region before a status arrives').toBeNull();

    setSttStatus({ state: 'resolving' });

    const notice = getRegion();
    expect(notice.getAttribute('data-testid')).toBe('bf1029-stt-notice');
    expect(notice.textContent).toBe('Asking the vessel which speech model to load…');
    expect(notice.parentElement, 'the notice sits in the corner of the mic button').toBe(corner);
    expect(corner.querySelectorAll('[role="status"]')).toHaveLength(1);
  });

  // P2 (§4): a load with no fraction yet names the model.
  // Premise: the bar rendered with no percentage, so the tab saw a load that has no fraction yet.
  it('loading_without_a_fraction_names_the_model', async () => {
    const micButton = await renderTab();
    expect(queryRegion(), 'no region before a status arrives').toBeNull();

    setSttStatus({ state: 'loading', model: MEDIUM, fraction: null });

    expect(screen.getByTestId('bf301-progress').hasAttribute('aria-valuenow'), 'the bar saw a load with no fraction').toBe(false);
    const notice = getRegion();
    expect(notice.textContent).toBe(LOADING_TEXT);
    expect(notice.querySelector('[aria-hidden="true"]'), 'there is no percent or size to hide').toBeNull();
    expect(notice.parentElement).toBe(micButton.parentElement);
  });

  // P3 (§4): a download shows its percent and size, hidden from assistive technology.
  // Premise: the bar, which reads the same status, says 45.
  it('downloading_shows_percent_and_size_and_hides_them_from_assistive_tech', async () => {
    const micButton = await renderTab();
    expect(queryRegion(), 'no region before a status arrives').toBeNull();

    setSttStatus({ state: 'loading', model: MEDIUM, fraction: 0.45, bytes: 780000000 });

    expect(screen.getByTestId('bf301-progress').getAttribute('aria-valuenow'), 'the bar keeps aria-valuenow').toBe('45');
    const notice = getRegion();
    expect(notice.textContent).toBe('Downloading speech model Xenova/whisper-medium.en: 45% of 780 MB');
    const hidden = notice.querySelectorAll('[aria-hidden="true"]');
    expect(hidden, 'the percent and size are the only hidden part').toHaveLength(1);
    expect(hidden[0].textContent).toBe(': 45% of 780 MB');
    expect(announcedText(notice), 'what a screen reader reads').toBe('Downloading speech model Xenova/whisper-medium.en');
    expect(notice.parentElement).toBe(micButton.parentElement);

    // The size is in megabytes of 10^6 bytes, never less than 1.
    setSttStatus({ state: 'loading', model: MEDIUM, fraction: 0.5, bytes: 1100 });
    expect(getRegion().textContent).toBe('Downloading speech model Xenova/whisper-medium.en: 50% of 1 MB');
  });

  // P4 (§4): ready is said for four seconds after a load this view saw.
  // Premises: this view saw the load, and the fake clock moves by what is asked.
  it('ready_is_said_for_four_seconds_after_this_view_saw_the_load', async () => {
    const micButton = await renderTab();
    const corner = micButton.parentElement as HTMLElement;
    vi.useFakeTimers(); // after the render: findByLabelText waits on timers, and a clock that is not advanced would hold it

    setSttStatus({ state: 'loading', model: MEDIUM, fraction: null });
    expect(getRegion().textContent, 'this view saw the load').toBe(LOADING_TEXT);

    setSttStatus({ state: 'ready', model: MEDIUM });
    expect(getRegion().textContent).toBe('Speech model Xenova/whisper-medium.en is ready.');
    expect(corner.querySelectorAll('[role="status"]')).toHaveLength(1);

    advance(3999);
    expect(getRegion().textContent, '3999 ms after ready').toBe('Speech model Xenova/whisper-medium.en is ready.');

    advance(1);
    expect(queryRegion(), '4000 ms after ready').toBeNull();
    expect(corner.querySelectorAll('[role="status"]')).toHaveLength(0);
    expect(getTransformersSttStatus(), 'the model is still ready: only the notice ended').toEqual({ state: 'ready', model: MEDIUM });
  });

  // P5 (§4): ready without a load this view saw says nothing.
  // Premise: the tooltip shows the tab read the ready status.
  it('ready_without_a_seen_load_says_nothing', async () => {
    const micButton = await renderTab();
    const corner = micButton.parentElement as HTMLElement;
    await waitFor(() => expect(micButton.getAttribute('title'), 'the health answer arrived').toBe(IDLE_TITLE));

    setSttStatus({ state: 'ready', model: MEDIUM });

    expect(micButton.getAttribute('title'), 'the tab rendered ready').toBe('Voice input (transformers · Xenova/whisper-medium.en)');
    expect(queryRegion()).toBeNull();
    expect(screen.queryByTestId('bf1029-stt-notice')).toBeNull();
    expect(corner.querySelectorAll('[role="status"]')).toHaveLength(0);
  });

  // P6 (§4): the default fallback is said while loading and while ready, and stays.
  // Premises: this view saw the load, and the 4 s ready timer is armed on the fake clock and then fires.
  it('the_default_fallback_is_said_while_loading_and_while_ready_and_stays', async () => {
    const micButton = await renderTab();
    const corner = micButton.parentElement as HTMLElement;
    vi.useFakeTimers();

    setSttStatus({ state: 'loading', model: TINY, fraction: null, fallback: 'default' });
    expect(screen.getByTestId('bf301-progress'), 'this view saw the load').toBeTruthy();
    expect(getRegion().textContent).toBe(DEFAULT_FALLBACK_TEXT);

    // The sentence stands while the fallback model downloads; the bar carries the percent.
    setSttStatus({ state: 'loading', model: TINY, fraction: 0.5, bytes: 100000000, fallback: 'default' });
    expect(screen.getByTestId('bf301-progress').getAttribute('aria-valuenow')).toBe('50');
    expect(getRegion().textContent).toBe(DEFAULT_FALLBACK_TEXT);
    const pendingWhileLoading = pendingTimers();

    setSttStatus({ state: 'ready', model: TINY, fallback: 'default' });
    expect(getRegion().textContent).toBe(DEFAULT_FALLBACK_TEXT);
    expect(pendingTimers(), 'the 4 s ready timer is armed on the fake clock').toBe(pendingWhileLoading + 1);

    advance(4000);
    expect(pendingTimers(), 'the ready timer has fired').toBe(pendingWhileLoading);
    expect(getRegion().textContent, '4000 ms after ready').toBe(DEFAULT_FALLBACK_TEXT);

    advance(6000);
    expect(getRegion().textContent, '10000 ms after ready').toBe(DEFAULT_FALLBACK_TEXT);
    expect(corner.querySelectorAll('[role="status"]')).toHaveLength(1);
  });

  // P7 (§4): the remembered fallback is said.
  // Premise: the bar shows the tab saw the load.
  it('the_remembered_fallback_is_said', async () => {
    const micButton = await renderTab();
    const corner = micButton.parentElement as HTMLElement;
    expect(queryRegion(), 'no region before a status arrives').toBeNull();

    setSttStatus({ state: 'loading', model: SMALL, fraction: null, fallback: 'remembered' });
    expect(screen.getByTestId('bf301-progress'), 'this view saw the load').toBeTruthy();
    expect(getRegion().textContent).toBe(REMEMBERED_FALLBACK_TEXT);

    setSttStatus({ state: 'ready', model: SMALL, fallback: 'remembered' });
    expect(getRegion().textContent).toBe(REMEMBERED_FALLBACK_TEXT);
    expect(corner.querySelectorAll('[role="status"]')).toHaveLength(1);
  });

  // P8 (§4): the error takes the notice's place, and the open mic menu hides the notice.
  // Premises: the notice shows first, and the menu is open before the notice must be absent.
  it('the_error_region_takes_precedence_and_the_open_menu_hides_the_notice', async () => {
    const micButton = await renderTab();
    const corner = micButton.parentElement as HTMLElement;

    setSttStatus({ state: 'loading', model: MEDIUM, fraction: null });
    expect(getRegion().textContent, 'the notice shows while the model loads').toBe(LOADING_TEXT);
    expect(screen.queryByTestId('bf1011-stt-error')).toBeNull();
    expect(corner.querySelectorAll('[role="status"]')).toHaveLength(1);

    setSttStatus({ state: 'error', model: MEDIUM, failure: 'load-failed' });
    expect(screen.getByTestId('bf1011-stt-error').textContent).toBe('Speech model Xenova/whisper-medium.en failed to load. Press the mic to retry.');
    expect(queryRegion(), 'the notice gives way to the error').toBeNull();
    expect(screen.queryByTestId('bf1029-stt-notice')).toBeNull();
    expect(corner.querySelectorAll('[role="status"]'), 'one status region in the corner').toHaveLength(1);

    setSttStatus({ state: 'loading', model: MEDIUM, fraction: null });
    expect(getRegion().textContent, 'back to loading: the notice is back').toBe(LOADING_TEXT);
    expect(screen.queryByTestId('bf1011-stt-error')).toBeNull();

    // The mic-mode popover takes the same corner while it is open.
    fireEvent.contextMenu(micButton);
    expect(screen.getByTestId('profile-chat-mic-mode-menu'), 'the menu is open').toBeTruthy();
    expect(queryRegion(), 'the open menu hides the notice').toBeNull();
    expect(screen.queryByTestId('bf1029-stt-notice')).toBeNull();
    expect(corner.querySelectorAll('[role="status"]')).toHaveLength(0);

    fireEvent.contextMenu(micButton);
    expect(screen.queryByTestId('profile-chat-mic-mode-menu'), 'the menu is closed').toBeNull();
    expect(getRegion().textContent, 'closed, the notice is back').toBe(LOADING_TEXT);
    expect(corner.querySelectorAll('[role="status"]')).toHaveLength(1);
  });

  // P9 (§4): idle says nothing.
  // Premise: the tooltip shows the tab read the idle status.
  it('idle_says_nothing', async () => {
    const micButton = await renderTab();
    const corner = micButton.parentElement as HTMLElement;
    await waitFor(() => expect(micButton.getAttribute('title'), 'the tab read the idle status').toBe(IDLE_TITLE));
    expect(getTransformersSttStatus()).toEqual({ state: 'idle' });

    expect(queryRegion()).toBeNull();
    expect(screen.queryByTestId('bf1029-stt-notice')).toBeNull();
    expect(screen.queryByTestId('bf301-progress')).toBeNull();
    expect(corner.querySelectorAll('[role="status"]')).toHaveLength(0);
  });

  // P10 (§4): a microphone reason takes the notice's place in the corner.
  // Premise: loading alone shows the notice.
  it('a_microphone_reason_takes_the_place_of_the_notice', async () => {
    const micButton = await renderTab();
    const corner = micButton.parentElement as HTMLElement;

    setSttStatus({ state: 'loading', model: MEDIUM, fraction: null });
    expect(getRegion().textContent, 'loading alone shows the notice').toBe(LOADING_TEXT);
    expect(screen.queryByTestId('bf1022-mic-status')).toBeNull();
    expect(corner.querySelectorAll('[role="status"]')).toHaveLength(1);

    publish({ state: 'failed', kind: 'no_device', detail: '', stopped: false });
    expect(screen.getByTestId('bf1022-mic-status').getAttribute('aria-label')).toBe('Microphone status');
    expect(screen.queryByTestId('bf1029-stt-notice')).toBeNull();
    expect(queryRegion()).toBeNull();
    expect(corner.querySelectorAll('[role="status"]'), 'one status region in the corner').toHaveLength(1);

    publish({ state: 'open', label: 'Microphone A', missingChoice: null });
    expect(screen.queryByTestId('bf1022-mic-status')).toBeNull();
    expect(getRegion().textContent, 'with the microphone open the notice is back').toBe(LOADING_TEXT);
    expect(corner.querySelectorAll('[role="status"]')).toHaveLength(1);
  });

  // P11 (§4): the vessel confirming the model inside the ready window says ready for the rest of the window.
  // Premises: this view saw the load, the remembered-fallback sentence shows first, and the fake clock moves by what is asked.
  it('confirming_the_fallback_inside_the_ready_window_says_ready_for_the_rest_of_it', async () => {
    const micButton = await renderTab();
    const corner = micButton.parentElement as HTMLElement;
    vi.useFakeTimers();

    setSttStatus({ state: 'loading', model: SMALL, fraction: null, fallback: 'remembered' });
    expect(screen.getByTestId('bf301-progress'), 'this view saw the load').toBeTruthy();
    expect(getRegion().textContent).toBe(REMEMBERED_FALLBACK_TEXT);

    setSttStatus({ state: 'ready', model: SMALL, fallback: 'remembered' });
    expect(getRegion().textContent, 'the fallback sentence takes the place of ready').toBe(REMEMBERED_FALLBACK_TEXT);

    advance(1000);
    setSttStatus({ state: 'ready', model: SMALL });
    expect(getRegion().textContent, 'the vessel confirmed the model inside the window').toBe('Speech model Xenova/whisper-small.en is ready.');
    expect(corner.querySelectorAll('[role="status"]')).toHaveLength(1);

    advance(2999);
    expect(getRegion().textContent, '3999 ms after the first ready').toBe('Speech model Xenova/whisper-small.en is ready.');

    advance(1);
    expect(queryRegion(), '4000 ms after the first ready: the confirmation did not renew the window').toBeNull();
    expect(corner.querySelectorAll('[role="status"]')).toHaveLength(0);
    expect(getTransformersSttStatus(), 'the model is still ready: only the notice ended').toEqual({ state: 'ready', model: SMALL });
  });
});
