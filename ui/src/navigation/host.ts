/* ProbOS HXI — the shell host (AD-1308 slice 2a)
 *
 * PURE and dependency-injected, like deepLinkView.ts: one rule table says which
 * presentation surfaces close when another one opens, and installShellHost
 * applies it to the EXISTING open flags through their EXISTING close actions.
 * It adds no store state and calls no other action.
 *
 * surfacesToClose is the single source of the one-at-a-time rule. The #1373
 * order (open the room, then close the Bridge) holds by construction: the host
 * only reacts to a committed open flag or room identity, so it never reacts to
 * a pending notificationNavigation. The host itself calls no record setter and
 * writes no activeThreadId, chatThreads or drafts; the room action it calls
 * (minimizeAgentProfile) clears a pending record on its own.
 *
 * The store handles are INJECTED (never imported-and-called at module top
 * level), so tests pass fakes or the real stores. App installs it once.
 */
import type { HXIState } from '../store/useStore';
import type { SettingsState } from '../store/useSettingsStore';
import { resolveProfileThreadId } from '../components/profile/profileThreadResolution';

type StoreHook = typeof import('../store/useStore').useStore;
type SettingsHook = typeof import('../store/useSettingsStore').useSettingsStore;

export type HostSurface = 'room' | 'bridge' | 'conversations' | 'crew' | 'wardroom' | 'knowledge' | 'settings';

export const HOST_SURFACES: readonly HostSurface[] =
  ['room', 'bridge', 'conversations', 'crew', 'wardroom', 'knowledge', 'settings'];

/** 380 px Bridge + 420 px room or docked Ward Room (S2-D2). */
export const BRIDGE_SIDE_BY_SIDE_MIN_WIDTH = 800;

/** The focus anchor for a room whose opener is gone (S2-D7). */
export const CONVERSATIONS_LAUNCHER_ID = 'hxi-conversations';

export interface HostView {
  /** `${activeProfileAgent}\n${activeProfileThreadId ?? ''}`, or null when no room is open: another agent or thread is another room. */
  room: string | null;
  roomInMeeting: boolean;
  bridge: boolean;
  /** the Captain pinned the Bridge (S3e-D10) */
  bridgePinned: boolean;
  conversations: boolean;
  crew: boolean;
  wardroom: boolean;
  knowledge: boolean;
  settings: boolean;
  settingsDraft: boolean;
  stage: HXIState['mainViewer'];
  hasBuilds: boolean;
}

/** The surfaces that take turns on the left and centre (S2-D2). The Bridge joins them only below BRIDGE_SIDE_BY_SIDE_MIN_WIDTH. */
const SLOT: readonly HostSurface[] = ['room', 'conversations', 'crew', 'wardroom', 'knowledge', 'settings'];

function isOpen(view: HostView, surface: HostSurface): boolean {
  return surface === 'room' ? view.room !== null : view[surface];
}

/** The signal the call control reads (`meeting_active` on the thread the room addresses), by the same truthiness reading, for the room that is open. */
export function roomMeetingActive(
  state: Pick<HXIState, 'activeProfileAgent' | 'activeProfileThreadId' | 'threadIdByAgent' | 'chatThreads'>,
): boolean {
  if (state.activeProfileAgent === null) return false;
  const threadId = resolveProfileThreadId(
    undefined, state.activeProfileThreadId, state.threadIdByAgent, state.activeProfileAgent,
  );
  return threadId !== undefined && Boolean(state.chatThreads.get(threadId)?.metadata?.meeting_active);
}

export function roomKeyOf(agentId: string | null, threadId: string | null | undefined): string | null {
  return agentId === null ? null : `${agentId}\n${threadId ?? ''}`;
}

export function viewOf(main: HXIState, settings: SettingsState): HostView {
  return {
    room: roomKeyOf(main.activeProfileAgent, main.activeProfileThreadId),
    roomInMeeting: roomMeetingActive(main),
    bridge: main.bridgeOpen,
    bridgePinned: main.bridgePinned,
    conversations: main.chatsOpen,
    crew: main.crewManifestOpen,
    wardroom: main.wardRoomOpen,
    knowledge: main.knowledgeBrowserOpen,
    settings: settings.open,
    settingsDraft: settings.draftCount > 0,
    stage: main.mainViewer,
    hasBuilds: (main.missionControlTasks?.length ?? 0) > 0,
  };
}

/** In HOST_SURFACES order: each flag that went from closed to open, and the room when its identity changed to another room. */
export function openedSurfaces(prev: HostView, next: HostView): HostSurface[] {
  return HOST_SURFACES.filter((surface) => (
    surface === 'room'
      ? next.room !== null && next.room !== prev.room
      : next[surface] && !prev[surface]
  ));
}

/**
 * The rule table, in HOST_SURFACES order. When exactly one slot surface opens,
 * every other open slot surface closes, except Settings with unsaved edits and
 * a room with a call in progress (S2-D2). Independently, a stage change closes
 * the Bridge, except ViewSwitcher's own kanban-to-work fallback (S2-D3). Two
 * opens in one update, or none, close nothing by the slot rule.
 * A pinned Bridge is not closed by a stage change; below BRIDGE_SIDE_BY_SIDE_MIN_WIDTH the slot rule still closes it, and the pin stays.
 */
export function surfacesToClose(prev: HostView, next: HostView, viewportWidth: number): HostSurface[] {
  const close = new Set<HostSurface>();
  const opened = openedSurfaces(prev, next);
  if (opened.length === 1) {
    const slot: readonly HostSurface[] = viewportWidth < BRIDGE_SIDE_BY_SIDE_MIN_WIDTH ? [...SLOT, 'bridge'] : SLOT;
    if (slot.includes(opened[0])) {
      for (const surface of slot) {
        if (surface === opened[0] || !isOpen(next, surface)) continue;
        if (surface === 'settings' && next.settingsDraft) continue;
        if (surface === 'room' && next.roomInMeeting) continue;
        close.add(surface);
      }
    }
  }
  const viewSwitcherFallback = prev.stage === 'kanban' && next.stage === 'work' && !next.hasBuilds;
  if (next.stage !== prev.stage && next.bridge && !next.bridgePinned && !viewSwitcherFallback) close.add('bridge');
  return HOST_SURFACES.filter((surface) => close.has(surface));
}

export interface ShellHostDeps { store: StoreHook; settings: SettingsHook; viewportWidth: () => number }

/** Each close is the store's own action. The room is minimized, not closed (S2-D4), so its conversation and draft stay. */
const CLOSE: Readonly<Record<HostSurface, (deps: ShellHostDeps) => void>> = {
  room: ({ store }) => store.getState().minimizeAgentProfile(),
  bridge: ({ store }) => store.setState({ bridgeOpen: false }),
  conversations: ({ store }) => store.getState().closeChats(),
  crew: ({ store }) => store.getState().closeCrewManifest(),
  wardroom: ({ store }) => store.getState().closeWardRoom(),
  knowledge: ({ store }) => store.getState().closeKnowledgeBrowser(),
  settings: ({ settings }) => settings.getState().closeSettings(),
};

/** Watch both stores and apply the rule table to each change. Returns the cleanup that unsubscribes from both. */
export function installShellHost(deps: ShellHostDeps): () => void {
  let prev = viewOf(deps.store.getState(), deps.settings.getState());
  const onChange = (): void => {
    const next = viewOf(deps.store.getState(), deps.settings.getState());
    const toClose = surfacesToClose(prev, next, deps.viewportWidth());
    // Before acting: every close notifies the stores again, and that nested pass must compare against this view.
    prev = next;
    for (const surface of toClose) CLOSE[surface](deps);
  };
  const unsubscribeStore = deps.store.subscribe(onChange);
  const unsubscribeSettings = deps.settings.subscribe(onChange);
  return () => {
    unsubscribeStore();
    unsubscribeSettings();
  };
}
