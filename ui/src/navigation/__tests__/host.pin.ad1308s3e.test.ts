/* AD-1308 slice 3e, 6.2: the Bridge pin in the shell host's rule table (S3e-D10). Cases 1 to 6 feed the pure table hand-built views,
 * case 7 reads viewOf off the real store, and case 8 runs the installer on the real stores (reset in afterEach), as
 * host.ad1308s2.test.ts cases 19 to 22 do. A case that expects the Bridge to stay first shows that its scenario ran (the Bridge was
 * open, the stage changed or one place opened, the width is on the stated side of the threshold) and that the same transition closes
 * the Bridge where neither the pin nor the width keeps it; case 6.2-6 (a pin-only transition has no such twin) instead shows that
 * an ordinary stage change closes the Bridge from the same view. `useStore` reads the pin when it is created, so every case clears the key
 * the pin is saved under. */
import { afterEach, describe, expect, it } from 'vitest';

import {
  BRIDGE_SIDE_BY_SIDE_MIN_WIDTH, installShellHost, openedSurfaces, surfacesToClose, viewOf, type HostView,
} from '../host';
import { useStore, type HXIState } from '../../store/useStore';
import { useSettingsStore } from '../../store/useSettingsStore';

const PIN_KEY = 'probos.bridge.pinned.v1';
const DESKTOP = 1440;
const ROOM = 'a1\n';
const CHANGED_STAGES: ReadonlyArray<HostView['stage']> = ['kanban', 'system', 'work', 'bills'];
const PLACES: ReadonlyArray<Partial<HostView>> = [{ room: ROOM }, { conversations: true }];

/** Everything closed, on the canvas, with no builds and no pin. */
function view(overrides: Partial<HostView> = {}): HostView {
  return {
    room: null,
    roomInMeeting: false,
    bridge: false,
    bridgePinned: false,
    conversations: false,
    crew: false,
    wardroom: false,
    knowledge: false,
    settings: false,
    // AD-1312 S3-D17: HostView has no settingsDraft.
    stage: 'canvas',
    hasBuilds: false,
    ...overrides,
  };
}

/** The premise of a case that expects the Bridge to stay: it was open, and the stage changed or exactly one place opened. */
function scenarioRan(prev: HostView, next: HostView): void {
  expect(prev.bridge, 'the Bridge was open before').toBe(true);
  expect(next.bridge, 'the Bridge is open after').toBe(true);
  expect(next.stage !== prev.stage || openedSurfaces(prev, next).length === 1, 'the stage changed or one place opened').toBe(true);
}

const installed: Array<() => void> = [];

afterEach(() => {
  for (const stop of installed.splice(0)) stop();
  localStorage.removeItem(PIN_KEY);
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
});

describe('AD-1308 S3e: the Bridge pin in the host', () => {
  it('a stage change does not close a pinned Bridge', () => {
    for (const stage of CHANGED_STAGES) {
      const unpinned = view({ bridge: true });
      const pinned = view({ bridge: true, bridgePinned: true });
      scenarioRan(pinned, { ...pinned, stage });
      expect(surfacesToClose(unpinned, { ...unpinned, stage }, DESKTOP), `unpinned, canvas to ${stage}`).toEqual(['bridge']);
      expect(surfacesToClose(pinned, { ...pinned, stage }, DESKTOP), `pinned, canvas to ${stage}`).toEqual([]);
    }
  });

  it('a stage change closes an unpinned Bridge', () => {
    const open = view({ bridge: true });
    expect(open.bridgePinned).toBe(false);
    expect(surfacesToClose(open, { ...open, stage: 'work' }, DESKTOP)).toEqual(['bridge']);
    // Premise: with the Bridge closed the same stage change closes nothing.
    const closed = view();
    expect(surfacesToClose(closed, { ...closed, stage: 'work' }, DESKTOP)).toEqual([]);
  });

  it('below 800 px a place opening closes a pinned Bridge', () => {
    for (const width of [700, 799]) {
      expect(width, 'below the side-by-side threshold').toBeLessThan(BRIDGE_SIDE_BY_SIDE_MIN_WIDTH);
      for (const place of PLACES) {
        for (const bridgePinned of [false, true]) {
          const prev = view({ bridge: true, bridgePinned });
          const next = { ...prev, ...place };
          scenarioRan(prev, next);
          expect(surfacesToClose(prev, next, width), `${Object.keys(place)[0]} opens at ${width}, pinned ${bridgePinned}`).toEqual(['bridge']);
        }
      }
    }
  });

  it('at 800 px and above a place opening closes neither a pinned nor an unpinned Bridge', () => {
    // Premise: one pixel narrower, the same place closes the Bridge.
    const narrow = view({ bridge: true });
    expect(surfacesToClose(narrow, { ...narrow, room: ROOM }, BRIDGE_SIDE_BY_SIDE_MIN_WIDTH - 1)).toEqual(['bridge']);
    for (const width of [800, 1920]) {
      expect(width, 'at or above the side-by-side threshold').toBeGreaterThanOrEqual(BRIDGE_SIDE_BY_SIDE_MIN_WIDTH);
      for (const place of PLACES) {
        for (const bridgePinned of [false, true]) {
          const prev = view({ bridge: true, bridgePinned });
          const next = { ...prev, ...place };
          scenarioRan(prev, next);
          expect(surfacesToClose(prev, next, width), `${Object.keys(place)[0]} opens at ${width}, pinned ${bridgePinned}`).toEqual([]);
        }
      }
    }
  });

  it('the kanban-to-work fallback closes nothing, pinned or not', () => {
    for (const bridgePinned of [false, true]) {
      const prev = view({ bridge: true, bridgePinned, stage: 'kanban' });
      const next = { ...prev, stage: 'work' as const, hasBuilds: false };
      scenarioRan(prev, next);
      expect(surfacesToClose(prev, next, DESKTOP), `pinned ${bridgePinned}`).toEqual([]);
    }
    // Premise: the exemption is that one transition; with builds the same change closes an unpinned Bridge.
    const unpinned = view({ bridge: true, stage: 'kanban' });
    expect(surfacesToClose(unpinned, { ...unpinned, stage: 'work', hasBuilds: true }, DESKTOP)).toEqual(['bridge']);
  });

  it('pinning or unpinning alone closes nothing', () => {
    // Every surface is open, so a pin change that counted as an open or as a stage change would close one of them.
    const unpinned = view({
      room: ROOM, bridge: true, conversations: true, crew: true, wardroom: true, knowledge: true, settings: true,
    });
    const pinned = { ...unpinned, bridgePinned: true };
    expect({ ...pinned, bridgePinned: false }, 'prev and next differ only in bridgePinned').toEqual(unpinned);
    expect(openedSurfaces(unpinned, pinned)).toEqual([]);
    for (const width of [700, DESKTOP]) {
      expect(surfacesToClose(unpinned, pinned, width), `pinning at ${width}`).toEqual([]);
      expect(surfacesToClose(pinned, unpinned, width), `unpinning at ${width}`).toEqual([]);
    }
    // Control: from the same unpinned view an ordinary transition closes the Bridge, so the empty results above are the pin's doing.
    expect(surfacesToClose(unpinned, { ...unpinned, stage: 'work' }, DESKTOP)).toEqual(['bridge']);
  });

  it('viewOf maps bridgePinned from the store', () => {
    const read = (): HostView => viewOf(useStore.getState(), useSettingsStore.getState());
    // bridgeOpen is a field of its own: each value is set where the other is not.
    useStore.setState({ bridgeOpen: true, bridgePinned: false });
    expect(read()).toMatchObject({ bridge: true, bridgePinned: false });
    useStore.setState({ bridgeOpen: false, bridgePinned: true });
    expect(read()).toMatchObject({ bridge: false, bridgePinned: true });
  });

  it('installShellHost on the real stores: with the Bridge pinned, setting mainViewer leaves bridgeOpen true; unpinned, it closes', () => {
    const state = (): HXIState => useStore.getState();
    installed.push(installShellHost({ store: useStore, settings: useSettingsStore, viewportWidth: () => DESKTOP }));
    useStore.setState({ bridgeOpen: true });
    state().setBridgePinned(true);
    // Premise: the host is installed at 1440 and the Bridge is open and pinned on the canvas.
    expect(state()).toMatchObject({ bridgeOpen: true, bridgePinned: true, mainViewer: 'canvas' });

    useStore.setState({ mainViewer: 'work' });
    expect(state()).toMatchObject({ mainViewer: 'work', bridgeOpen: true, bridgePinned: true });

    // Unpinning closes nothing by itself; the next stage change then closes the Bridge, which also shows the host is live.
    state().setBridgePinned(false);
    expect(state()).toMatchObject({ mainViewer: 'work', bridgeOpen: true, bridgePinned: false });
    useStore.setState({ mainViewer: 'canvas' });
    expect(state()).toMatchObject({ mainViewer: 'canvas', bridgeOpen: false, bridgePinned: false });
  });
});
