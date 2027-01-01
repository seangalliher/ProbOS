/** BF-1198 (#2034 F469): an error of the live screen share shows at the chat's screen control and in the screen's live place, and the
 * text of a 503 outlives the stop. The hook, the stores, the chat, the indicator and the hearing block are real. The browser's picker,
 * the encoder, the routes and the audio modules below are replaced. `uninstallRoutes` fails a case that asked for an unlisted request. */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { fixtures, installRoutes, uninstallRoutes, type InstalledRoutes } from '../../../__tests__/helpers/ad1378Routes';
import { _testReset, startScreenStream, stopScreenStream } from '../../../hooks/useScreenStream';
import { useCameraStore, type IndicatorCorner } from '../../../store/useCameraStore';
import { resetHearingStoreForTests } from '../../../store/useHearingStore';
import { useScreenStore } from '../../../store/useScreenStore';
import { useSettingsStore } from '../../../store/useSettingsStore';
import { useStore } from '../../../store/useStore';
import { ProfileChatTab } from '../../profile/ProfileChatTab';
import { getInsets } from '../../ui/indicatorInset';
import CameraLiveIndicator from '../CameraLiveIndicator';
import HearingStatus from '../HearingStatus';

vi.mock('../../../audio/voice', () => ({ flushSpeechQueue: () => undefined, onSpeechEvent: () => () => {} }));
vi.mock('../../../audio/speechInput', () => ({ isSpeechRecognitionSupported: () => false }));
vi.mock('../../../audio/hearingLink', () => ({ startHearingLink: () => () => {} }));

const AGENT = 'bf1198-crew';
const FRAME = 'POST /api/perception/camera/frame';
const ACCEPTED = { status: 200 };

type Failure = 'refused' | 'disabled';
const TEXT: Record<Failure, string> = {
  refused: 'getDisplayMedia failed: NotAllowedError: Permission denied',
  disabled: 'screen disabled by server: screen_disabled',
};

interface FakeTrack { readyState: 'live' | 'ended'; stop: () => void }
/** The track of every share that was granted, in order. */
let tracks: FakeTrack[] = [];
const shares = (): string[] => tracks.map((track) => track.readyState);
const grant = (): Promise<MediaStream> => {
  const track: FakeTrack = { readyState: 'live', stop: () => { track.readyState = 'ended'; } };
  tracks.push(track);
  return Promise.resolve({ getTracks: () => [track] } as unknown as MediaStream);
};
const refuse = (): Promise<MediaStream> => (
  Promise.reject(Object.assign(new Error('Permission denied'), { name: 'NotAllowedError' }))
);

let ask: () => Promise<MediaStream> = grant;
let opened = 0;
let routes: InstalledRoutes | undefined;
/** Every value the store's `error` took, so that a case can say that a text was set even where the base clears it at once. */
let said: Array<string | null> = [];
let unsubscribe: () => void = () => {};

const installed = (): InstalledRoutes => {
  if (routes === undefined) throw new Error('no routes installed');
  return routes;
};
const frames = (): number => installed().callsTo(FRAME).length;
const live = (): boolean => useScreenStore.getState().active;
const control = (): HTMLElement => screen.getByRole('button', { name: 'share screen' });

function reset(): void {
  localStorage.clear();
  resetHearingStoreForTests();
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  useScreenStore.setState(useScreenStore.getInitialState(), true);
}

async function pass(ms = 0): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

/** A chat without a thread, and the indicator beside it, as in the three shells. The chat makes four reads when it opens. */
async function showChat(): Promise<void> {
  installed().route('GET /api/voice/health', { body: { primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true } });
  installed().route('GET /api/config', { body: { config: {}, section_count: 0, sections: [] } });
  installed().route(`GET /api/agent/${AGENT}/chat/history`, { body: { memories: [] } });
  installed().route(`GET /api/agent/${AGENT}/profile`, { body: { voiceProfile: null } });
  render(<><ProfileChatTab agentId={AGENT} /><CameraLiveIndicator /></>);
  await pass();
  expectGone();
}

/** The chat's way to a live share: the control's menu, then "Live screen share". */
async function shareLive(): Promise<void> {
  fireEvent.contextMenu(control());
  fireEvent.click(screen.getByTestId('profile-chat-screen-share-live'));
  await pass();
}

/** Starts a live share in the chat and lets it fail. The premises come first: the text was set, and nothing runs. */
async function fail(how: Failure): Promise<void> {
  if (how === 'refused') {
    ask = refuse;
    await shareLive();
    expect(frames(), 'premise: a refused share sends nothing').toBe(0);
  } else {
    installed().route(FRAME, { status: 503, body: { error: 'screen_disabled' } });
    await shareLive();
    expect(live(), 'premise: the share is live').toBe(true);
    await pass(1000);
    expect(frames(), 'premise: one frame was sent').toBe(1);
    expect(shares(), 'premise: the share was released').toEqual(['ended']);
  }
  expect(opened, 'premise: the picker was asked for once').toBe(1);
  expect(said, 'premise: the text was set').toContain(TEXT[how]);
  expect(live(), 'premise: no share is live').toBe(false);
}

/** The one alert is the indicator's; the chat shows the same text, and the control is described by it. */
function expectShown(text: string): void {
  const alert = screen.getByRole('alert');
  expect(alert.textContent).toBe(text);
  expect(alert.title).toBe(text);
  expect(screen.getByTestId('screen-error-bar')).toContainElement(alert);
  expect(screen.getByTestId('profile-chat-screen-error').textContent).toBe(text);
  expect(screen.getByTestId('profile-chat-screen-error').style.flexBasis).toBe('100%');
  expect(control()).toHaveAccessibleDescription(text);
}

function expectGone(): void {
  expect(screen.queryByRole('alert')).toBeNull();
  expect(screen.queryByTestId('screen-error-bar')).toBeNull();
  expect(screen.queryByTestId('profile-chat-screen-error')).toBeNull();
  expect(control()).not.toHaveAttribute('aria-describedby');
}

beforeEach(() => {
  vi.useFakeTimers();
  reset();
  ask = grant;
  opened = 0;
  said = [];
  tracks = [];
  unsubscribe = useScreenStore.subscribe((state) => { said.push(state.error); });
  Object.defineProperty(navigator, 'mediaDevices', {
    configurable: true, value: { getDisplayMedia: () => { opened += 1; return ask(); } },
  });
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined);
  vi.spyOn(HTMLVideoElement.prototype, 'videoWidth', 'get').mockReturnValue(1280);
  vi.spyOn(HTMLVideoElement.prototype, 'videoHeight', 'get').mockReturnValue(720);
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({ drawImage: () => undefined } as never);
  vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((done) => { done(new Blob(['frame'], { type: 'image/jpeg' })); });
  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible');
  routes = installRoutes({ [FRAME]: ACCEPTED });
});

afterEach(() => {
  cleanup();
  _testReset(); // ends the capture loop, and cancels a start that still waits on the picker
  unsubscribe();
  vi.useRealTimers();
  vi.restoreAllMocks();
  Reflect.deleteProperty(navigator, 'mediaDevices');
  reset();
  const last = routes;
  routes = undefined;
  uninstallRoutes(last);
});

describe('BF-1198: an error of a live share that the chat started', () => {
  it.each(['refused', 'disabled'] as const)('R-1 [%s] shows at the control and in the live place, and stays', async (how) => {
    await showChat();
    await fail(how);
    expectShown(TEXT[how]);
    expect(screen.queryByTestId('screen-live-indicator')).toBeNull();
    expect(control()).toHaveAttribute('aria-pressed', 'false');
    expect(localStorage.getItem(`hxi_chat_screen_mode_${AGENT}`)).toBe('once');

    const before = frames();
    await pass(3000);
    expectShown(TEXT[how]);
    expect(frames()).toBe(before);
    expect(opened).toBe(1);
  });

  it.each(['refused', 'disabled'] as const)('R-2 [%s] goes when he shares again, and stays away once the share runs', async (how) => {
    await showChat();
    await fail(how);
    expectShown(TEXT[how]);

    let allow: () => void = () => {};
    const held = new Promise<void>((resolve) => { allow = () => { resolve(); }; });
    ask = () => held.then(grant);
    installed().route(FRAME, ACCEPTED);
    try {
      await shareLive();
      expect(opened, 'premise: the picker was asked for again').toBe(2);
      expect(live(), 'premise: the browser has not answered').toBe(false);
      expectGone();

      allow();
      await pass(1000);
      expect(useScreenStore.getState().framesSent, 'premise: a frame was accepted').toBe(1);
      expect(screen.getByTestId('screen-live-indicator')).toBeInTheDocument();
      expectGone();
    } finally {
      allow(); // a case that failed before the answer leaves no picker open; after the answer this does nothing
      await pass();
    }
  });

  it.each<[string, () => Promise<void>]>([
    ['DISMISS', async () => { fireEvent.click(screen.getByRole('button', { name: 'DISMISS' })); }],
    ['a stop that the page makes', async () => { await act(async () => { await stopScreenStream(); }); }],
  ])('R-3 [%s] clears it in both places', async (_way, clear) => {
    await showChat();
    await fail('disabled');
    expectShown(TEXT.disabled);

    await clear();
    expectGone();
    expect(opened).toBe(1);
  });

  it('N-1 a 503 whose body is null stops the share and says so too', async () => {
    installed().route(FRAME, { status: 503, body: null });
    await showChat();
    await shareLive();
    expect(live(), 'premise: the share is live').toBe(true);
    await pass(1000);
    expect(frames(), 'premise: one frame was sent').toBe(1);

    expect(live()).toBe(false);
    expect(shares()).toEqual(['ended']);
    expectShown('screen disabled by server: unknown');
  });
});

describe('BF-1198: the place of the error bar', () => {
  it('F-1 in a strip it is not fixed and the text wraps; on Mobile DISMISS has a minimum size', async () => {
    ask = refuse;
    render(<CameraLiveIndicator placement="flow" touch />);
    await act(async () => { await startScreenStream({ fps: 1 }); });
    expect(said, 'premise: the text was set').toContain(TEXT.refused);

    const strip = within(screen.getByTestId('camera-strip'));
    expect(strip.getByRole('alert').textContent).toBe(TEXT.refused);
    expect(strip.getByRole('alert').style.whiteSpace).toBe('');
    expect(strip.getByTestId('screen-error-bar').style.position).toBe('');
    const { minWidth, minHeight } = strip.getByRole('button', { name: 'DISMISS' }).style;
    expect([minWidth, minHeight]).toEqual(['24px', '24px']);

    // A live camera keeps its place: the screen's bar comes after it, where SCREEN LIVE stands.
    const order = (): Array<string | null> => (
      Array.from(screen.getByTestId('camera-strip').children, (bar) => bar.getAttribute('data-testid'))
    );
    act(() => { useCameraStore.setState({ active: true }); });
    expect(order()).toEqual(['camera-live-indicator', 'screen-error-bar']);
    act(() => { useScreenStore.setState({ active: true, error: null }); });
    expect(order()).toEqual(['camera-live-indicator', 'screen-live-indicator']);
  });

  it.each<[IndicatorCorner, 'top' | 'bottom', string, string, string]>([
    ['tr', 'top', '44px', '80px', '116px'],
    ['bl', 'bottom', '8px', '44px', '80px'],
  ])('G-1 [%s] it takes the screen\'s step, beside a camera error too, and the hearing block steps clear', async (corner, edge, first, second, third) => {
    installed().route('GET /api/hearing/state', { body: fixtures.hearingState });
    useCameraStore.setState({ indicatorCorner: corner });
    render(<><CameraLiveIndicator /><HearingStatus /></>);
    await pass();
    const hearing = screen.getByTestId('hearing-status');
    expect(hearing.style[edge], 'premise: the block stands at the first step').toBe(first);
    expect(getInsets().camera, 'premise: neither source is shown').toBeUndefined();

    ask = refuse;
    await act(async () => { await startScreenStream({ fps: 1 }); });
    expect(said, 'premise: the text was set').toContain(TEXT.refused);
    const bar = screen.getByTestId('screen-error-bar');
    expect(bar.style.position).toBe('fixed');
    expect(bar.style[edge]).toBe(second);
    expect(screen.getByRole('alert').style.whiteSpace).toBe('nowrap');
    expect(hearing.style[edge]).toBe(third);
    expect(getInsets().camera?.edge).toBe(edge);

    act(() => { useCameraStore.setState({ error: 'getUserMedia failed: NotFoundError: no camera' }); });
    expect(screen.getByTestId('camera-error-bar').style[edge]).toBe(first);
    expect(bar.style[edge]).toBe(second);
    expect(hearing.style[edge]).toBe(third);

    fireEvent.click(within(bar).getByRole('button', { name: 'DISMISS' }));
    expect(screen.queryByTestId('screen-error-bar')).toBeNull();
    expect(screen.getByTestId('camera-error-bar').style[edge]).toBe(first);
    expect(hearing.style[edge]).toBe(second);
  });
});
