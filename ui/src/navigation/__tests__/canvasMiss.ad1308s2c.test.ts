/* ProbOS HXI — the empty-canvas click, tests (AD-1308 slice 2c, 6.1)
 *
 * Cases 1-10 are the decision and cases 11-19 the path guard. What the close does to the store, the shell host
 * and the address synchronizer is the promise, so those are the real ones. Faked: the pointer path, which is fed
 * by hand to the gesture as CognitiveCanvas's listeners feed it; in 6.1-9 the viewport width the host reads; and
 * in 6.1-10 the location and history the synchronizer writes to.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  closeRoomOnCanvasMiss, createCanvasGesture, type CanvasGesture, type CanvasMissOutcome, type PointerSample,
} from '../canvasMiss';
import { installShellHost, roomMeetingActive } from '../host';
import { navigate } from '../navigate';
import { installRoomUrlSync } from '../roomUrl';
import type { Agent, AgentConversation } from '../../store/types';
import { useSettingsStore } from '../../store/useSettingsStore';
import { useStore, type AD791aChatThreadView, type ComposerDraft } from '../../store/useStore';

const ALPHA = 'alpha';
const BETA = 'beta';

function agent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'scout', callsign, displayName: 'Scout', pool: 'ops', state: 'active',
    confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

function thread(id: string, metadata?: Record<string, unknown>): AD791aChatThreadView {
  return { id, title: id, participants: [], created_at: 0, last_active_at: 0, metadata };
}

const draft = (): ComposerDraft => ({ text: 'unsent composer words', attachments: [], pendingUploads: 0, error: null });
const conversation = (): AgentConversation => ({ agentId: ALPHA, messages: [], unreadCount: 0, minimized: false });

/** Alpha's 1:1 room, open over a roster, with unsent text in both draft stores and a conversation that is not minimized. */
function openAlphaRoom(): void {
  useStore.setState({
    agents: new Map([[ALPHA, agent(ALPHA, 'Alpha')], [BETA, agent(BETA, 'Beta')]]),
    chatDrafts: { [ALPHA]: 'unsent words' },
    composerDrafts: new Map([[ALPHA, draft()]]),
    agentConversations: new Map([[ALPHA, conversation()]]),
  });
  expect(navigate({ kind: 'crew', agentId: ALPHA })).toBe('opened');
  expect(useStore.getState().activeProfileAgent).toBe(ALPHA);
}

const roomIsOpen = (): boolean => useStore.getState().activeProfileAgent !== null;

const at = (clientX: number, clientY: number, extra: Partial<PointerSample> = {}): PointerSample =>
  ({ pointerId: 1, clientX, clientY, button: 0, isPrimary: true, ...extra });

/** One stationary primary press and release: the gesture every case that is not about the guard starts from. */
function stillGesture(): CanvasGesture {
  const gesture = createCanvasGesture();
  gesture.down(at(10, 10));
  gesture.up(at(10, 10));
  return gesture;
}

/** The pointer goes through `waypoints` and comes back to where it started: the net distance is 0, the path is not. */
function drag(gesture: CanvasGesture, waypoints: Array<[number, number]>): void {
  gesture.down(at(10, 10));
  for (const [x, y] of waypoints) gesture.move(at(x, y));
  gesture.move(at(10, 10));
  gesture.up(at(10, 10));
}

const click = (): { type: string; button: number } => ({ type: 'click', button: 0 });

function miss(gesture: CanvasGesture, event: { type: string; button: number } = click()): CanvasMissOutcome {
  return closeRoomOnCanvasMiss(event, { store: useStore, gesture });
}

/** Every field of the store that is not a function: what "the same state" compares. */
const plainState = (): Record<string, unknown> =>
  Object.fromEntries(Object.entries(useStore.getState()).filter(([, value]) => typeof value !== 'function'));

const stops: Array<() => void> = [];
let initialState: ReturnType<typeof useStore.getState>;

beforeEach(() => {
  initialState = useStore.getState();
});

afterEach(() => {
  while (stops.length > 0) stops.pop()?.();
  useStore.setState(initialState, true);
});

describe('the decision (AD-1308 S2c)', () => {
  it('6.1-1 closes the open room on a primary click', () => {
    openAlphaRoom();
    expect(miss(stillGesture())).toBe('closed');
    const after = useStore.getState();
    expect(after.activeProfileAgent).toBeNull();
    expect(after.activeProfileThreadId).toBeNull();
    expect(after.notificationNavigation).toBeNull();
    // Not a minimize: the unsent text and the conversation are exactly what they were.
    expect(after.chatDrafts).toEqual({ [ALPHA]: 'unsent words' });
    expect([...after.composerDrafts]).toEqual([[ALPHA, draft()]]);
    expect([...after.agentConversations]).toEqual([[ALPHA, conversation()]]);
  });

  it("6.1-2 leaves the same state as the room's Close", () => {
    // A group room opened from a notification with the Bridge open: every field either close could touch holds a value.
    const setup = (): void => {
      openAlphaRoom();
      useStore.setState({ bridgeOpen: true });
      expect(navigate({ kind: 'room', hostId: ALPHA, threadId: 'g1' })).toBe('opened');
      useStore.setState({
        notificationNavigation: {
          requestId: Symbol('open'), generation: null,
          destination: { hostId: ALPHA, threadId: 'g1', parentId: 'p1', updated: false },
        },
      });
    };
    setup();
    expect(miss(stillGesture())).toBe('closed');
    const viaMiss = plainState();
    useStore.setState(initialState, true);
    setup();
    useStore.getState().closeAgentProfile();
    expect(roomIsOpen()).toBe(false);
    expect(viaMiss).toEqual(plainState());
  });

  it('6.1-3 does nothing when no room is open', () => {
    const onChange = vi.fn();
    stops.push(useStore.subscribe(onChange));
    expect(miss(stillGesture())).toBe('no_room');
    expect(onChange).not.toHaveBeenCalled();
  });

  it('6.1-4 a contextmenu miss never closes', () => {
    openAlphaRoom();
    // Button 2 is the right button; button 0 is a contextmenu from a ctrl-click or the menu key.
    for (const button of [2, 0]) {
      expect(miss(stillGesture(), { type: 'contextmenu', button }), `button ${button}`).toBe('not_primary_click');
    }
    expect(roomIsOpen()).toBe(true);
  });

  it('6.1-5 a dblclick miss never closes', () => {
    openAlphaRoom();
    expect(miss(stillGesture(), { type: 'dblclick', button: 0 })).toBe('not_primary_click');
    expect(roomIsOpen()).toBe(true);
  });

  it('6.1-6 a click with another button never closes', () => {
    openAlphaRoom();
    for (const button of [1, 2]) {
      expect(miss(stillGesture(), { type: 'click', button }), `button ${button}`).toBe('not_primary_click');
    }
    expect(roomIsOpen()).toBe(true);
  });

  it('6.1-7 a live call keeps the room open', () => {
    useStore.setState({
      chatThreads: new Map([['t1', thread('t1', { meeting_active: true })]]),
      threadIdByAgent: new Map([[ALPHA, 't1']]),
    });
    openAlphaRoom();
    expect(roomMeetingActive(useStore.getState())).toBe(true);
    expect(miss(stillGesture())).toBe('meeting');
    expect(roomIsOpen()).toBe(true);
  });

  it('6.1-8 a group room closes and loses its override', () => {
    openAlphaRoom();
    expect(navigate({ kind: 'room', hostId: ALPHA, threadId: 'g1' })).toBe('opened');
    expect(useStore.getState().activeProfileThreadId).toBe('g1');
    expect(miss(stillGesture())).toBe('closed');
    const { activeProfileAgent, activeProfileThreadId } = useStore.getState();
    expect({ activeProfileAgent, activeProfileThreadId }).toEqual({ activeProfileAgent: null, activeProfileThreadId: null });
  });

  it('6.1-9 closes nothing else', () => {
    useStore.setState({ bridgeOpen: true, chatsOpen: false });
    stops.push(installShellHost({ store: useStore, settings: useSettingsStore, viewportWidth: () => 1440 }));
    openAlphaRoom();
    const flags = () => {
      const state = useStore.getState();
      return {
        bridgeOpen: state.bridgeOpen, chatsOpen: state.chatsOpen, crewManifestOpen: state.crewManifestOpen,
        wardRoomOpen: state.wardRoomOpen, knowledgeBrowserOpen: state.knowledgeBrowserOpen,
        settingsOpen: useSettingsStore.getState().open,
      };
    };
    // At 1440 the Bridge stays beside an open room; that is the state the close must leave alone.
    const before = flags();
    expect(before).toEqual({
      bridgeOpen: true, chatsOpen: false, crewManifestOpen: false, wardRoomOpen: false, knowledgeBrowserOpen: false, settingsOpen: false,
    });
    expect(miss(stillGesture())).toBe('closed');
    expect(roomIsOpen()).toBe(false);
    expect(flags()).toEqual(before);
  });

  it('6.1-10 the address loses its crew link', () => {
    const location = { hash: '#desktop&view=crew&agent=alpha', pathname: '/hxi/', search: '' };
    const replaceState = vi.fn((_data: unknown, _unused: string, url?: string): void => {
      const target = url ?? '';
      const hashAt = target.indexOf('#');
      location.hash = hashAt === -1 ? '' : target.slice(hashAt);
    });
    stops.push(installRoomUrlSync({ location, history: { state: null, replaceState }, store: useStore }));
    openAlphaRoom();
    // The address already holds the link, so opening the room writes nothing; the only write is the close's.
    expect(replaceState).not.toHaveBeenCalled();
    expect(miss(stillGesture())).toBe('closed');
    expect(location.hash).toBe('#desktop');
    expect(replaceState).toHaveBeenCalledTimes(1);
  });
});

describe('the path guard (AD-1308 S2c)', () => {
  it('6.1-11 a drag that leaves and returns never closes', () => {
    openAlphaRoom();
    const gesture = createCanvasGesture();
    gesture.down(at(10, 10));
    gesture.move(at(30, 10));
    gesture.move(at(10, 10));
    gesture.up(at(10, 10));
    expect(miss(gesture)).toBe('not_a_click');
    expect(roomIsOpen()).toBe(true);
  });

  it('6.1-12 the slop boundary', () => {
    const paths: Array<[Array<[number, number]>, CanvasMissOutcome]> = [
      [[[12, 10]], 'closed'],
      [[[13, 10]], 'not_a_click'],
      [[[12, 12]], 'not_a_click'],
      // One px at a time out to 3 px and back: no step is longer than 1 px, but the distance from the start is 3.
      [[[11, 10], [12, 10], [13, 10], [12, 10], [11, 10]], 'not_a_click'],
    ];
    for (const [waypoints, outcome] of paths) {
      const label = `path ${JSON.stringify(waypoints)}`;
      openAlphaRoom();
      const gesture = createCanvasGesture();
      drag(gesture, waypoints);
      expect(miss(gesture), label).toBe(outcome);
      expect(roomIsOpen(), label).toBe(outcome !== 'closed');
    }
  });

  it('6.1-13 a second pointer makes it not a click', () => {
    openAlphaRoom();
    const gesture = createCanvasGesture();
    gesture.down(at(10, 10, { pointerId: 1 }));
    gesture.down(at(10, 10, { pointerId: 2 }));
    gesture.up(at(10, 10, { pointerId: 2 }));
    gesture.up(at(10, 10, { pointerId: 1 }));
    expect(miss(gesture)).toBe('not_a_click');
    expect(roomIsOpen()).toBe(true);
  });

  it('6.1-14 a cancelled gesture is not a click', () => {
    openAlphaRoom();
    const gesture = createCanvasGesture();
    gesture.down(at(10, 10));
    gesture.cancel(at(10, 10));
    expect(miss(gesture)).toBe('not_a_click');
    expect(roomIsOpen()).toBe(true);
  });

  it('6.1-15 no gesture, no close', () => {
    openAlphaRoom();
    expect(miss(createCanvasGesture())).toBe('not_a_click');
    expect(roomIsOpen()).toBe(true);
  });

  it('6.1-16 the next pointerdown starts afresh', () => {
    openAlphaRoom();
    const gesture = createCanvasGesture();
    drag(gesture, [[30, 10]]);
    expect(miss(gesture)).toBe('not_a_click');
    gesture.down(at(10, 10));
    gesture.up(at(10, 10));
    expect(miss(gesture)).toBe('closed');
    expect(roomIsOpen()).toBe(false);

    // Once the last pointer is up, any pointer's next press starts afresh: a finger after the mouse is not a second pointer.
    openAlphaRoom();
    gesture.down(at(10, 10, { pointerId: 2 }));
    gesture.up(at(10, 10, { pointerId: 2 }));
    expect(miss(gesture)).toBe('closed');
    expect(roomIsOpen()).toBe(false);
  });

  it('6.1-17 a press whose release was never seen does not poison the next click', () => {
    // The mouse is one pointer id, and a press whose release never arrives (the window lost focus mid-press) leaves it down.
    openAlphaRoom();
    const sameMouse = createCanvasGesture();
    sameMouse.down(at(10, 10));
    sameMouse.move(at(200, 10));
    sameMouse.down(at(50, 50));
    sameMouse.up(at(50, 50));
    expect(miss(sameMouse)).toBe('closed');
    expect(roomIsOpen()).toBe(false);

    // The same unseen release, then ANOTHER pointer: that is a second pointer, not a stale press.
    openAlphaRoom();
    const otherPointer = createCanvasGesture();
    otherPointer.down(at(10, 10));
    otherPointer.down(at(10, 10, { pointerId: 2 }));
    otherPointer.up(at(10, 10, { pointerId: 2 }));
    expect(miss(otherPointer)).toBe('not_a_click');
    expect(roomIsOpen()).toBe(true);
  });

  it('6.1-18 only a primary press of a primary pointer starts a click', () => {
    const samples: Array<[string, PointerSample, CanvasMissOutcome]> = [
      ['button 2', at(10, 10, { button: 2 }), 'not_a_click'],
      ['button 1', at(10, 10, { button: 1 }), 'not_a_click'],
      ['isPrimary false', at(10, 10, { isPrimary: false }), 'not_a_click'],
      // The control: the same setup with button 0 on a primary pointer does close.
      ['button 0, isPrimary true', at(10, 10), 'closed'],
      // What a MouseEvent-typed sample carries: no pointerId, no button, no isPrimary.
      ['defaults only', { clientX: 10, clientY: 10 }, 'closed'],
    ];
    for (const [label, sample, outcome] of samples) {
      openAlphaRoom();
      const gesture = createCanvasGesture();
      gesture.down(sample);
      gesture.up(sample);
      expect(miss(gesture), label).toBe(outcome);
      expect(roomIsOpen(), label).toBe(outcome !== 'closed');
    }
  });

  it('6.1-19 a cancel of a pointer that is not down changes nothing', () => {
    openAlphaRoom();
    const gesture = createCanvasGesture();
    // The document delivers every pointer's cancel: a finger whose scroll on a panel the browser cancelled never went down on the canvas.
    gesture.cancel(at(10, 10, { pointerId: 7 }));
    gesture.down(at(10, 10));
    gesture.cancel(at(10, 10, { pointerId: 7 }));
    gesture.up(at(10, 10));
    expect(miss(gesture)).toBe('closed');
    expect(roomIsOpen()).toBe(false);
  });
});
