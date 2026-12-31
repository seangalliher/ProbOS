/** BF-1178 (#2034 F440): a camera error shows at the call's camera button and in the indicator, and the text of a 503 outlives the
 * stop. The hook, the stores, the call view, the indicator and the hearing block are real. The camera, the encoder, the routes and the
 * avatars are replaced. `uninstallRoutes` fails a case that asked for an unlisted request. BF-1191 (the last describe): a camera that
 * ends by itself. */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { fixtures, installRoutes, uninstallRoutes, type InstalledRoutes } from '../../../__tests__/helpers/ad1378Routes';
import { _testReset, startCameraStream, stopCameraStream } from '../../../hooks/useCameraStream';
import { useCameraMultiplexerStore } from '../../../store/useCameraMultiplexerStore';
import { useCameraStore } from '../../../store/useCameraStore';
import { resetHearingStoreForTests } from '../../../store/useHearingStore';
import { useScreenStore } from '../../../store/useScreenStore';
import { useStore } from '../../../store/useStore';
import { MeetingView } from '../../profile/MeetingView';
import { getInsets } from '../../ui/indicatorInset';
import CameraLiveIndicator from '../CameraLiveIndicator';
import HearingStatus from '../HearingStatus';

vi.mock('@react-three/fiber', () => ({ Canvas: () => null, useThree: () => null }));
vi.mock('../../profile/CrewVRM', () => ({ CrewVRM: () => null }));
vi.mock('../../../avatars/useFleetAvatarTelemetry', () => ({ useFleetAvatarTelemetry: () => {} }));
vi.mock('../../../audio/hearingLink', () => ({ startHearingLink: () => () => {} }));

const CAMERAS = 'GET /api/perception/cameras';
const FRAME = 'POST /api/perception/camera/frame';
const HEARING = 'GET /api/hearing/state';

type Failure = 'refused' | 'disabled';
const TEXT: Record<Failure, string> = {
  refused: 'getUserMedia failed: NotAllowedError: Permission denied',
  disabled: 'camera disabled by server: camera_disabled',
};
const UNREAD = 'The camera bindings could not be read. No frame is sent until they are.';

interface FakeTrack { readyState: 'live' | 'ended'; stop: () => void; onended?: () => void }
/** The track of every camera that was granted, in order. As in a browser, each grant is a new stream with a track of its own. */
let tracks: FakeTrack[] = [];
const cameras = (): string[] => tracks.map((track) => track.readyState);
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
const asked = (): string[] => installed().calls.map((call) => `${call.method} ${call.path}`);
const button = (): HTMLElement => screen.getByTestId('captain-camera-toggle');

function reset(): void {
  localStorage.clear();
  resetHearingStoreForTests();
  useStore.setState(useStore.getInitialState(), true);
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  useCameraMultiplexerStore.setState(useCameraMultiplexerStore.getInitialState(), true);
  useScreenStore.setState(useScreenStore.getInitialState(), true);
}

async function pass(ms = 0): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

function showCall(): void {
  useStore.setState({
    chatThreads: new Map([['t1', { id: 't1', title: 'Yeo', participants: ['captain'], created_at: 0, last_active_at: 0 }]]),
  });
  render(<><MeetingView threadId="t1" /><CameraLiveIndicator /></>);
  expectGone();
}

/** A real press on the call's camera button, which has the focus. */
async function press(): Promise<void> {
  button().focus();
  fireEvent.click(button());
  await pass();
}

/** Turns the camera on in the call and lets it fail. The premises come first: the text was set, and nothing runs. */
async function fail(how: Failure): Promise<void> {
  if (how === 'refused') {
    ask = refuse;
    await press();
    expect(asked(), 'premise: a refused camera sends nothing').toEqual([]);
  } else {
    installed().route(FRAME, { status: 503, body: { error: 'camera_disabled' } });
    await press();
    expect(useCameraStore.getState().active, 'premise: the camera is live').toBe(true);
    await pass(1000);
    expect(asked(), 'premise: one frame was sent').toEqual([CAMERAS, FRAME]);
    expect(cameras(), 'premise: the camera was released').toEqual(['ended']);
  }
  expect(opened, 'premise: the camera was asked for once').toBe(1);
  expect(said, 'premise: the text was set').toContain(TEXT[how]);
  expect(useCameraStore.getState().active, 'premise: no camera is live').toBe(false);
}

/** The one alert is the indicator's; the button shows the same text and is described by it. */
function expectShown(text: string): void {
  const alert = screen.getByRole('alert');
  expect(alert.textContent).toBe(text);
  expect(alert.title).toBe(text);
  expect(screen.getByTestId('captain-camera-error').textContent).toBe(text);
  expect(button()).toHaveAccessibleDescription(text);
  expect(screen.getByTestId('captain-slot').style.height).toBe('auto');
}

function expectGone(): void {
  expect(screen.queryByRole('alert')).toBeNull();
  expect(screen.queryByTestId('camera-error-bar')).toBeNull();
  expect(screen.queryByTestId('captain-camera-error')).toBeNull();
  expect(button()).not.toHaveAttribute('aria-describedby');
  expect(screen.getByTestId('captain-slot').style.height).toBe('160px');
}

beforeEach(() => {
  vi.useFakeTimers();
  reset();
  ask = grant;
  opened = 0;
  said = [];
  tracks = [];
  unsubscribe = useCameraStore.subscribe((state) => { said.push(state.error); });
  Object.defineProperty(navigator, 'mediaDevices', {
    configurable: true, value: { getUserMedia: () => { opened += 1; return ask(); } },
  });
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined);
  vi.spyOn(HTMLVideoElement.prototype, 'videoWidth', 'get').mockReturnValue(640);
  vi.spyOn(HTMLVideoElement.prototype, 'videoHeight', 'get').mockReturnValue(480);
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({ drawImage: () => undefined } as never);
  vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((done) => { done(new Blob(['frame'], { type: 'image/jpeg' })); });
  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible');
  routes = installRoutes({
    [CAMERAS]: { body: { bindings: {} } },
    [FRAME]: { body: { ok: true } },
    [HEARING]: { body: fixtures.hearingState },
  });
});

afterEach(() => {
  cleanup();
  _testReset(); // ends the capture loop, and cancels a start that still waits on the camera
  unsubscribe();
  vi.useRealTimers();
  vi.restoreAllMocks();
  Reflect.deleteProperty(navigator, 'mediaDevices');
  reset();
  const last = routes;
  routes = undefined;
  uninstallRoutes(last);
});

describe('BF-1178: a camera error in a call', () => {
  it.each(['refused', 'disabled'] as const)('C-1 [%s] shows at the button and in the indicator, and stays', async (how) => {
    showCall();
    await fail(how);
    expectShown(TEXT[how]);
    expect(screen.getByTestId('camera-error-bar')).toContainElement(screen.getByRole('alert'));
    expect(screen.queryByTestId('camera-live-indicator')).toBeNull();
    expect(button()).toHaveAttribute('aria-pressed', 'false');
    expect(button()).toHaveTextContent('Camera off');
    expect(button()).toHaveFocus();

    const before = asked();
    await pass(3000);
    expectShown(TEXT[how]);
    expect(asked()).toEqual(before);
    expect(opened).toBe(1);
  });

  it.each(['refused', 'disabled'] as const)('C-2 [%s] goes when he asks again, and stays away once the camera runs', async (how) => {
    showCall();
    await fail(how);
    expectShown(TEXT[how]);

    let allow: () => void = () => {};
    const held = new Promise<void>((resolve) => { allow = () => { resolve(); }; });
    ask = () => held.then(grant);
    installed().route(FRAME, { body: { ok: true } });
    try {
      await press();
      expect(opened, 'premise: the camera was asked for again').toBe(2);
      expect(useCameraStore.getState().active, 'premise: the browser has not answered').toBe(false);
      expectGone();

      allow();
      await pass(1000);
      expect(cameras(), 'premise: the second camera is a new one, and it is live').toEqual(how === 'refused' ? ['live'] : ['ended', 'live']);
      expect(useCameraStore.getState().framesSent, 'premise: a frame was accepted').toBe(1);
      expect(screen.getByTestId('camera-live-indicator')).toBeInTheDocument();
      expectGone();
    } finally {
      allow(); // a case that failed before the answer leaves no request open; after the answer this does nothing
      await pass();
    }
  });

  it.each<{ way: string; clear: () => Promise<void> }>([
    { way: 'DISMISS', clear: async () => { fireEvent.click(screen.getByRole('button', { name: 'DISMISS' })); } },
    { way: 'the stop that End makes', clear: async () => { await act(async () => { await stopCameraStream(); }); } },
  ])('C-3 [$way] clears it in both places', async ({ clear }) => {
    showCall();
    await fail('disabled');
    expectShown(TEXT.disabled);

    await clear();
    expectGone();
    expect(opened).toBe(1);
  });

  it('C-4 bindings that cannot be read show in the live bar, without DISMISS, until they are read', async () => {
    installed().route(CAMERAS, { status: 500, body: {} });
    showCall();
    await press();
    await pass(1000);
    expect(asked(), 'premise: the bindings were asked for and no frame was sent').toEqual([CAMERAS]);
    expect(useCameraStore.getState().active, 'premise: the camera is live').toBe(true);
    expectShown(UNREAD);
    expect(screen.getByTestId('camera-live-indicator')).toContainElement(screen.getByRole('alert'));
    expect(screen.queryByTestId('camera-error-bar')).toBeNull();
    expect(screen.queryByRole('button', { name: 'DISMISS' })).toBeNull();
    expect(button()).toHaveAttribute('aria-pressed', 'true');

    installed().route(CAMERAS, { body: { bindings: {} } });
    await pass(1000);
    expect(asked(), 'premise: the next tick read them and sent a frame').toEqual([CAMERAS, CAMERAS, FRAME]);
    expectGone();
    expect(screen.getByTestId('camera-live-indicator')).toBeInTheDocument();
  });
});

describe('BF-1178: the place of the error bar', () => {
  it('S-1 in a strip it is not fixed and the text wraps; DISMISS has a minimum size on Mobile only', async () => {
    const minimum = (): string[] => {
      const { minWidth, minHeight } = screen.getByRole('button', { name: 'DISMISS' }).style;
      return [minWidth, minHeight];
    };
    ask = refuse;
    const mobile = render(<CameraLiveIndicator placement="flow" touch />);
    await act(async () => { await startCameraStream(); });
    expect(said, 'premise: the text was set').toContain(TEXT.refused);
    const alert = within(screen.getByTestId('camera-strip')).getByRole('alert');
    expect(alert.textContent).toBe(TEXT.refused);
    expect(alert.style.whiteSpace).toBe('');
    expect(screen.getByTestId('camera-error-bar').style.position).toBe('');
    expect(minimum()).toEqual(['24px', '24px']);

    mobile.unmount();
    render(<CameraLiveIndicator placement="flow" />);
    expect(minimum()).toEqual(['', '']);
  });

  it.each([
    { corner: 'tr', edge: 'top', bar: '44px', rest: '44px', one: '80px', two: '116px' },
    { corner: 'bl', edge: 'bottom', bar: '8px', rest: '8px', one: '44px', two: '80px' },
  ] as const)('K-1 [$corner] it is one line in the corner, and the hearing block steps clear of it', async ({ corner, edge, bar, rest, one, two }) => {
    useCameraStore.setState({ indicatorCorner: corner });
    render(<><CameraLiveIndicator /><HearingStatus /></>);
    await pass();
    const hearing = screen.getByTestId('hearing-status');
    expect(hearing.style[edge], 'premise: the block stands at the first step').toBe(rest);
    expect(getInsets().camera, 'premise: nothing of the camera is shown').toBeUndefined();

    ask = refuse;
    await act(async () => { await startCameraStream(); });
    expect(said, 'premise: the text was set').toContain(TEXT.refused);
    const shown = screen.getByTestId('camera-error-bar');
    expect(shown.style.position).toBe('fixed');
    expect(shown.style[edge]).toBe(bar);
    expect(screen.getByRole('alert').style.whiteSpace).toBe('nowrap');
    expect(hearing.style[edge]).toBe(one);
    expect(getInsets().camera?.edge).toBe(edge);

    act(() => { useScreenStore.setState({ active: true }); });
    expect(screen.getByTestId('screen-live-indicator').style[edge]).toBe(one);
    expect(hearing.style[edge]).toBe(two);
  });
});

describe('BF-1191: a camera that ends by itself', () => {
  const ENDED = 'The camera stopped by itself. Check that it is plugged in and allowed.';
  const live = (): boolean => useCameraStore.getState().active;
  /** What the browser does when the camera is unplugged: the track has ended, and then its handler runs. */
  const end = async (track: FakeTrack): Promise<void> => {
    await act(async () => {
      track.readyState = 'ended';
      track.onended?.();
    });
  };

  it('E-1 the camera stops, the button and the indicator say so, and no frame follows', async () => {
    showCall();
    await press();
    await pass(1000);
    expect(asked(), 'premise: one frame was sent').toEqual([CAMERAS, FRAME]);
    expect(useCameraStore.getState().framesSent, 'premise: it was accepted').toBe(1);

    await end(tracks[0]);
    expect(useCameraStore.getState()).toMatchObject({ active: false, sessionId: null, framesSent: 0, error: ENDED });
    expectShown(ENDED);
    expect(screen.queryByTestId('camera-live-indicator')).toBeNull();
    expect(button()).toHaveTextContent('Camera off');

    await pass(3000);
    expect(asked()).toEqual([CAMERAS, FRAME]);
    expectShown(ENDED);
  });

  it('E-2 the next press opens a new camera, and the text goes', async () => {
    showCall();
    await press();
    expect(live(), 'premise: the camera is live').toBe(true);
    await end(tracks[0]);
    expectShown(ENDED);

    await press();
    expect(opened).toBe(2);
    expect(cameras()).toEqual(['ended', 'live']);
    expect(live()).toBe(true);
    expectGone();
  });

  it('E-3 an end that is reported after a stop or a newer start changes nothing', async () => {
    showCall();
    await press();
    await press();
    expect([live(), cameras()], 'premise: he turned the camera off').toEqual([false, ['ended']]);
    await end(tracks[0]);
    expectGone();

    await press();
    expect([live(), cameras()], 'premise: a newer camera is live').toEqual([true, ['ended', 'live']]);
    await end(tracks[0]);
    expect([live(), cameras()]).toEqual([true, ['ended', 'live']]);
    expectGone();

    await end(tracks[1]);
    expectShown(ENDED);
    expect(live()).toBe(false);
  });

  it('E-4 a camera that ends while its video starts does not become live', async () => {
    let started: () => void = () => {};
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockImplementationOnce(() => new Promise<void>((resolve) => { started = resolve; }));
    showCall();
    try {
      await press();
      expect([opened, live()], 'premise: the camera was granted, and its video has not started').toEqual([1, false]);
      await end(tracks[0]);
      expectShown(ENDED);

      started();
      await pass(1000);
      expect(live()).toBe(false);
      expect(asked()).toEqual([]);
      expectShown(ENDED);
    } finally {
      started(); // a case that failed before the video started leaves no start open; after that this does nothing
      await pass();
    }
  });
});
