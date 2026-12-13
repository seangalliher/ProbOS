/* ProbOS HXI — shell host tests (AD-1308 slice 2a, 6.1)
 *
 * The rule table is pure, so cases 1-18 feed it hand-built views. Cases 19-22
 * run the installer on the REAL stores (reset in afterEach): the host's promise
 * is about what the real close actions do to the real flags.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';

import { installShellHost, roomMeetingActive, surfacesToClose, type HostView } from '../host';
import { useStore, type AD791aChatThreadView, type HXIState } from '../../store/useStore';
import { useSettingsStore } from '../../store/useSettingsStore';
import type { AgentConversation } from '../../store/types';

const DESKTOP = 1440;
const ROOM = 'a1\n';

/** Everything closed, on the canvas, with no builds. */
function view(overrides: Partial<HostView> = {}): HostView {
  return {
    room: null,
    roomInMeeting: false,
    bridge: false,
    bridgePinned: false, // AD-1308 S3e P8: HostView.bridgePinned is required (S3e-D10); these cases run unpinned.
    conversations: false,
    crew: false,
    wardroom: false,
    knowledge: false,
    settings: false,
    stage: 'canvas',
    hasBuilds: false,
    ...overrides,
  };
}

function thread(id: string, metadata?: Record<string, unknown>): AD791aChatThreadView {
  return { id, title: id, participants: [], created_at: 0, last_active_at: 0, metadata };
}

function conversation(agentId: string): AgentConversation {
  return { agentId, messages: [], unreadCount: 0, minimized: false };
}

type RoomFields = Pick<HXIState, 'activeProfileAgent' | 'activeProfileThreadId' | 'threadIdByAgent' | 'chatThreads'>;

/** a1's 1:1 slot holds an active meeting; `quiet` holds none; `tg` is an active group thread. */
function roomFields(overrides: Partial<RoomFields> = {}): RoomFields {
  return {
    activeProfileAgent: 'a1',
    activeProfileThreadId: null,
    threadIdByAgent: new Map([['a1', 't1']]),
    chatThreads: new Map([
      ['t1', thread('t1', { meeting_active: true })],
      ['quiet', thread('quiet', { meeting_active: false })],
      ['tg', thread('tg', { meeting_active: true })],
    ]),
    ...overrides,
  };
}

const installed: Array<() => void> = [];

function install(viewportWidth: () => number = () => DESKTOP): () => void {
  const stop = installShellHost({ store: useStore, settings: useSettingsStore, viewportWidth });
  installed.push(stop);
  return stop;
}

function resetStores(): void {
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
}

afterEach(() => {
  for (const stop of installed.splice(0)) stop();
  vi.restoreAllMocks();
  resetStores();
});

describe('surfacesToClose: the slot', () => {
  it('6.1-1 opening Conversations closes an open room, roster, Ward Room, Knowledge and Settings', () => {
    const prev = view({ room: ROOM, crew: true, wardroom: true, knowledge: true, settings: true });
    expect(surfacesToClose(prev, { ...prev, conversations: true }, DESKTOP))
      .toEqual(['room', 'crew', 'wardroom', 'knowledge', 'settings']);
  });

  it('6.1-2 opening the room closes Conversations and the roster', () => {
    const prev = view({ conversations: true, crew: true });
    expect(surfacesToClose(prev, { ...prev, room: ROOM }, DESKTOP)).toEqual(['conversations', 'crew']);
  });

  it('6.1-3 switching the room from one agent to another counts as an open and closes the roster', () => {
    const prev = view({ room: 'a1\n', crew: true });
    expect(surfacesToClose(prev, { ...prev, room: 'a2\n' }, DESKTOP)).toEqual(['crew']);
  });

  it('6.1-4 opening a group thread in the same host (thread changes) counts as an open', () => {
    const prev = view({ room: 'a1\n', conversations: true });
    expect(surfacesToClose(prev, { ...prev, room: 'a1\nt1' }, DESKTOP)).toEqual(['conversations']);
  });

  it('6.1-5 closing the room (identity to null) closes nothing', () => {
    const prev = view({ room: ROOM, conversations: true, crew: true });
    expect(surfacesToClose(prev, { ...prev, room: null }, DESKTOP)).toEqual([]);
  });

  it('6.1-6 two surfaces opening in one update close nothing', () => {
    const prev = view({ crew: true, wardroom: true });
    // Premise: one of them alone does close the others.
    expect(surfacesToClose(prev, { ...prev, conversations: true }, DESKTOP)).toEqual(['crew', 'wardroom']);
    expect(surfacesToClose(prev, { ...prev, conversations: true, knowledge: true }, DESKTOP)).toEqual([]);
    // A room opening together with a flag is two opens as well.
    expect(surfacesToClose(prev, { ...prev, room: ROOM, settings: true }, DESKTOP)).toEqual([]);
  });

  it("6.1-7 Settings closes like any other slot surface; the host's view no longer carries a draft (AD-1312 S3-D9, S3-D17: the draft stays in the settings store)", () => {
    const prev = view({ settings: true, crew: true });
    // The slot rule closes Settings with the roster, whether Conversations or the room opens.
    expect(surfacesToClose(prev, { ...prev, conversations: true }, DESKTOP)).toEqual(['crew', 'settings']);
    expect(surfacesToClose(prev, { ...prev, room: ROOM }, DESKTOP)).toEqual(['crew', 'settings']);
  });

  it('6.1-8 Settings without a draft is closed', () => {
    const prev = view({ settings: true });
    expect(surfacesToClose(prev, { ...prev, conversations: true }, DESKTOP)).toEqual(['settings']);
  });

  it('6.1-9 a room with a live call is never closed', () => {
    const calling = view({ room: ROOM, roomInMeeting: true, crew: true });
    expect(surfacesToClose(calling, { ...calling, conversations: true }, DESKTOP)).toEqual(['crew']);
    // Premise: the same views without the call do close the room.
    const quiet = { ...calling, roomInMeeting: false };
    expect(surfacesToClose(quiet, { ...quiet, conversations: true }, DESKTOP)).toEqual(['room', 'crew']);
  });
});

describe('surfacesToClose: the Bridge and the width', () => {
  it('6.1-10 at 1440 the room opening leaves the Bridge open', () => {
    const prev = view({ bridge: true });
    expect(surfacesToClose(prev, { ...prev, room: ROOM }, 1440)).toEqual([]);
  });

  it('6.1-11 at 799 the room opening closes the Bridge', () => {
    const prev = view({ bridge: true });
    expect(surfacesToClose(prev, { ...prev, room: ROOM }, 799)).toEqual(['bridge']);
  });

  it('6.1-12 at 800 exactly the Bridge stays (the threshold is inclusive for side by side)', () => {
    const prev = view({ bridge: true });
    expect(surfacesToClose(prev, { ...prev, room: ROOM }, 800)).toEqual([]);
  });

  it('6.1-13 at 799 opening the Bridge minimizes the room', () => {
    const prev = view({ room: ROOM });
    expect(surfacesToClose(prev, { ...prev, bridge: true }, 799)).toEqual(['room']);
  });

  it('6.1-14 at 1440 opening the Bridge closes nothing', () => {
    const prev = view({ room: ROOM, crew: true });
    for (const width of [1440, 800]) {
      expect(surfacesToClose(prev, { ...prev, bridge: true }, width), `at ${width}`).toEqual([]);
    }
  });
});

describe('surfacesToClose: the stage rule', () => {
  it('6.1-15 canvas to work with the Bridge open closes the Bridge, at 1440', () => {
    const prev = view({ bridge: true, stage: 'canvas' });
    expect(surfacesToClose(prev, { ...prev, stage: 'work' }, 1440)).toEqual(['bridge']);
    // Premise: with the Bridge closed the same stage change closes nothing.
    const closed = view({ stage: 'canvas' });
    expect(surfacesToClose(closed, { ...closed, stage: 'work' }, 1440)).toEqual([]);
  });

  it('6.1-16 kanban to work with no builds (the ViewSwitcher fallback) leaves the Bridge', () => {
    const prev = view({ bridge: true, stage: 'kanban' });
    expect(surfacesToClose(prev, { ...prev, stage: 'work', hasBuilds: false }, DESKTOP)).toEqual([]);
  });

  it('6.1-17 kanban to work with builds closes the Bridge', () => {
    const prev = view({ bridge: true, stage: 'kanban' });
    expect(surfacesToClose(prev, { ...prev, stage: 'work', hasBuilds: true }, DESKTOP)).toEqual(['bridge']);
    // The exemption is that one transition: leaving kanban for another stage closes the Bridge.
    expect(surfacesToClose(prev, { ...prev, stage: 'system' }, DESKTOP)).toEqual(['bridge']);
  });

  it('6.1-18 a stage change never closes the room or another slot surface', () => {
    const everything = view({
      room: ROOM, conversations: true, crew: true, wardroom: true, knowledge: true, settings: true,
    });
    const withBridge = { ...everything, bridge: true };
    // Only the Bridge goes, even at a width where it is part of the slot.
    expect(surfacesToClose(withBridge, { ...withBridge, stage: 'work' }, 799)).toEqual(['bridge']);
    expect(surfacesToClose(everything, { ...everything, stage: 'work' }, DESKTOP)).toEqual([]);
  });
});

describe('roomMeetingActive and installShellHost', () => {
  it('6.1-19 roomMeetingActive reads meeting_active on the resolved thread (override first, then the 1:1 slot)', () => {
    // The 1:1 slot.
    expect(roomMeetingActive(roomFields())).toBe(true);
    // The group override wins over an active 1:1 slot, and an active override wins over a quiet slot.
    expect(roomMeetingActive(roomFields({ activeProfileThreadId: 'quiet' }))).toBe(false);
    expect(roomMeetingActive(roomFields({
      activeProfileThreadId: 'tg', threadIdByAgent: new Map([['a1', 'quiet']]),
    }))).toBe(true);
    // No room, another agent's empty slot, a thread that is not loaded, and a thread with no meeting.
    expect(roomMeetingActive(roomFields({ activeProfileAgent: null }))).toBe(false);
    expect(roomMeetingActive(roomFields({ activeProfileAgent: 'a2' }))).toBe(false);
    expect(roomMeetingActive(roomFields({ threadIdByAgent: new Map([['a1', 'ghost']]) }))).toBe(false);
    expect(roomMeetingActive(roomFields({ threadIdByAgent: new Map([['a1', 'quiet']]) }))).toBe(false);
    expect(roomMeetingActive(roomFields({ chatThreads: new Map([['t1', thread('t1')]]) }))).toBe(false);
    // The call control reads the flag by truthiness (`!!`), and so does the host.
    for (const value of [1, 'false', {}]) {
      expect(roomMeetingActive(roomFields({ chatThreads: new Map([['t1', thread('t1', { meeting_active: value })]]) })), JSON.stringify(value)).toBe(true);
    }
    for (const value of [0, '', null]) {
      expect(roomMeetingActive(roomFields({ chatThreads: new Map([['t1', thread('t1', { meeting_active: value })]]) })), JSON.stringify(value)).toBe(false);
    }
  });

  it('6.1-20 installShellHost on real stores: openChats() with a room open minimizes it (activeProfileAgent null, conversation minimized true)', () => {
    useStore.setState({ activeProfileAgent: 'a1', agentConversations: new Map([['a1', conversation('a1')]]) });
    install();
    expect(useStore.getState().agentConversations.get('a1')?.minimized).toBe(false);

    useStore.getState().openChats();

    const state = useStore.getState();
    expect(state.chatsOpen).toBe(true);
    expect(state.activeProfileAgent).toBeNull();
    expect(state.activeProfileThreadId).toBeNull();
    expect(state.agentConversations.get('a1')?.minimized).toBe(true);

    // The room's identity is the agent and the thread: opening a group thread in the same host is another room, and the roster makes way for it.
    useStore.setState({ chatsOpen: false, activeProfileAgent: 'a1', activeProfileThreadId: null, crewManifestOpen: true });
    expect(useStore.getState()).toMatchObject({ activeProfileAgent: 'a1', crewManifestOpen: true });

    useStore.getState().openGroupChatThread('a1', 't1');

    expect(useStore.getState()).toMatchObject({ activeProfileAgent: 'a1', activeProfileThreadId: 't1', crewManifestOpen: false });
  });

  it('6.1-21 installShellHost calls no record setter and writes no thread or draft itself', () => {
    // activeThreadId, chatDrafts and chatThreads hold values a write would visibly change. a1 has a conversation, a2 has a call in progress.
    useStore.setState({
      activeThreadId: 't-active',
      chatDrafts: { a1: 'unsent words' },
      chatThreads: new Map([['t2', thread('t2', { meeting_active: true })]]),
      threadIdByAgent: new Map([['a2', 't2']]),
      agentConversations: new Map([['a1', conversation('a1')]]),
      activeProfileAgent: 'a1',
      crewManifestOpen: true,
      wardRoomOpen: true,
      knowledgeBrowserOpen: true,
      bridgeOpen: true,
    });
    useSettingsStore.setState({ open: true, draftCount: 0 });
    const main = (): HXIState => useStore.getState();
    const settings = () => useSettingsStore.getState();
    const recordSetter = vi.spyOn(useStore.getState(), 'setNotificationNavigation');

    // A pending card open is not an open of any surface: writing the record closes nothing, below 800 px or at 1440.
    // The room actions the host calls clear the record themselves, so the host's own writes are told apart below by what changes it.
    const pending = { requestId: Symbol('card'), generation: null, destination: null };
    let probeWidth = 700;
    const stopProbe = install(() => probeWidth);
    for (const probe of [700, 1440]) {
      probeWidth = probe;
      useStore.setState({ notificationNavigation: pending });
      expect(main().notificationNavigation, `at ${probe}`).toBe(pending);
      expect(main(), `at ${probe}`).toMatchObject({
        bridgeOpen: true, crewManifestOpen: true, wardRoomOpen: true, knowledgeBrowserOpen: true, activeProfileAgent: 'a1',
      });
      expect(settings().open, `at ${probe}`).toBe(true);
      useStore.setState({ notificationNavigation: null });
    }
    stopProbe();
    useStore.setState({ notificationNavigation: pending });

    // Successive states compared key by key: every close is its own `set`, which a spy on setState would not see.
    // The spies subscribe before the host does, so each notification reaches them before the host acts on it.
    // The record may change only in the update that minimizes the room: the room's own clearing.
    const changed = new Set<string>();
    const recordUpdates: boolean[] = [];
    const watch = (prefix: string) => (state: object, previous: object): void => {
      const before = previous as Record<string, unknown>;
      for (const [key, value] of Object.entries(state)) {
        if (!Object.is(value, before[key])) changed.add(prefix + key);
      }
      if (prefix === '' && !Object.is((state as HXIState).notificationNavigation, before.notificationNavigation)) {
        recordUpdates.push(!Object.is((state as HXIState).activeProfileAgent, before.activeProfileAgent));
      }
    };
    installed.push(useStore.subscribe(watch('')), useSettingsStore.subscribe(watch('settings.')));
    let width = 700;
    install(() => width);

    // 1. Conversations opens with every other surface open; below 800 px the Bridge is one of them.
    // The host's one direct write is the Bridge's flag; every other close is the store's own action, and each runs once.
    const directWrites = vi.spyOn(useStore, 'setState');
    const closeActions = [
      vi.spyOn(useStore.getState(), 'minimizeAgentProfile'),
      vi.spyOn(useStore.getState(), 'closeCrewManifest'),
      vi.spyOn(useStore.getState(), 'closeWardRoom'),
      vi.spyOn(useStore.getState(), 'closeKnowledgeBrowser'),
      vi.spyOn(useSettingsStore.getState(), 'closeSettings'),
    ];
    main().openChats();
    expect(directWrites.mock.calls).toEqual([[{ bridgeOpen: false }]]);
    for (const action of closeActions) expect(action).toHaveBeenCalledTimes(1);
    directWrites.mockRestore();
    expect(main()).toMatchObject({
      chatsOpen: true, activeProfileAgent: null, crewManifestOpen: false, wardRoomOpen: false,
      knowledgeBrowserOpen: false, bridgeOpen: false,
    });
    expect(main().agentConversations.get('a1')?.minimized).toBe(true);
    expect(settings().open).toBe(false);

    // 2. The roster opens and Conversations closes.
    useStore.setState({ crewManifestOpen: true });
    expect(main().chatsOpen).toBe(false);

    // 3. Settings with an unsaved edit closes like any other surface when the next one opens, and keeps its draft in the store (AD-1312 S3-D9).
    useSettingsStore.setState({ open: true, draftCount: 2 });
    expect(main().crewManifestOpen).toBe(false);
    expect(settings().open).toBe(true);
    useStore.setState({ wardRoomOpen: true });
    expect(settings().open).toBe(false);
    expect(settings().draftCount).toBe(2);

    // 4. A room with a call in progress survives Conversations opening; the Ward Room made way for the room. Settings stays closed (AD-1312 S3-D9).
    useStore.setState({ activeProfileAgent: 'a2' });
    expect(main().wardRoomOpen).toBe(false);
    useStore.setState({ chatsOpen: true });
    expect(main().activeProfileAgent).toBe('a2');
    expect(settings().open).toBe(false);

    // 5. At 1440 the Bridge stays beside the room, and a stage change closes it: except kanban to work with no builds.
    width = 1440;
    useStore.setState({ mainViewer: 'kanban' });
    useStore.setState({ bridgeOpen: true });
    expect(main().bridgeOpen).toBe(true);
    useStore.setState({ mainViewer: 'work' });
    expect(main().bridgeOpen).toBe(true);
    useStore.setState({ mainViewer: 'kanban' });
    expect(main().bridgeOpen).toBe(false);
    useStore.setState({ missionControlTasks: [{ id: 'b1' }] as unknown as HXIState['missionControlTasks'], bridgeOpen: true });
    useStore.setState({ mainViewer: 'work' });
    expect(main().bridgeOpen).toBe(false);
    expect(main()).toMatchObject({ activeProfileAgent: 'a2', chatsOpen: true });

    // The probe's own premise: the journey moved every flag it claims to have moved, so an empty set cannot pass.
    for (const key of ['activeProfileAgent', 'agentConversations', 'bridgeOpen', 'chatsOpen', 'crewManifestOpen',
      'wardRoomOpen', 'knowledgeBrowserOpen', 'mainViewer', 'notificationNavigation', 'settings.open']) {
      expect(changed.has(key), `${key} changed`).toBe(true);
    }
    for (const key of ['activeThreadId', 'chatThreads', 'chatDrafts', 'composerDrafts']) {
      expect(changed.has(key), `${key} untouched`).toBe(false);
    }
    // The record went in one update only, the one that minimized the room (the room action's own clearing), and the host called no setter.
    expect(recordUpdates).toEqual([true]);
    expect(main().notificationNavigation).toBeNull();
    expect(recordSetter).not.toHaveBeenCalled();
  });

  it('6.1-22 the cleanup unsubscribes from both stores', () => {
    // Conversations is open when the cleanup runs, so a store still wired to the host has an open surface to close.
    const conversationsSurvive = (cleanUpFirst: boolean, probe: () => void): boolean => {
      const stop = install();
      useStore.setState({ chatsOpen: true });
      if (cleanUpFirst) stop();
      probe();
      const survived = useStore.getState().chatsOpen;
      stop();
      resetStores();
      return survived;
    };
    const openWardRoom = (): void => useStore.setState({ wardRoomOpen: true });
    const openSettings = (): void => useSettingsStore.setState({ open: true });

    // Premise: while installed, each store's open closes Conversations.
    expect(conversationsSurvive(false, openWardRoom)).toBe(false);
    expect(conversationsSurvive(false, openSettings)).toBe(false);
    // After the cleanup neither store drives the host.
    expect(conversationsSurvive(true, openWardRoom)).toBe(true);
    expect(conversationsSurvive(true, openSettings)).toBe(true);
  });
});
