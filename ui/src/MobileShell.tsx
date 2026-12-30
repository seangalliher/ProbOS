/* MobileShell — full-screen chat surface for a real handheld PADD (AD-708b).
   Routed from main.tsx ONLY when isPadDevice() (coarse pointer AND 'mobile'
   width). Reuses ProfileChatTab against the Captain's Yeoman (callsign 'Yeo'),
   the same default CompactApp uses, but WITHOUT Electron-tray semantics.
   Progressive disclosure (HXI #5): chat is the minimal viable mobile surface;
   2D mesh (AD-708c) + gestures (AD-708d) are later increments. NO emoji (HXI #3).
   AD-1308 S3b: a threads list, crew links and a Crew picker choose the conversation
   it shows; with none chosen it is Yeo's, as above. */
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactElement } from 'react';
import { useWebSocket } from './hooks/useWebSocket';
import { useStore, type HXIState } from './store/useStore';
import type { Agent } from './store/types';
import { useSettingsStore } from './store/useSettingsStore';
import CameraLiveIndicator from './components/perception/CameraLiveIndicator';
import { ProfileChatTab } from './components/profile/ProfileChatTab';
import { resolveProfileThreadId } from './components/profile/profileThreadResolution';
import MobileMesh from './components/mesh/MobileMesh';
import type { MeshViewport } from './mesh2d/meshProjection';
import { useSwipe } from './hooks/useSwipe';
import { SIDEBAR_CREW_ID, ThreadSidebar, loadSidebarCollapsed } from './components/sidebar/ThreadSidebar';
import { NewChatModal } from './components/chats/NewChatModal';
import { conversationAgentOf, createShellPresenter, installConversationShellReaders } from './navigation/conversationShell';
import { DestinationPresenterContext } from './navigation/presenterContext';

const AMBER = '#f0b060';
const DIM = '#8888a0';
const BG = '#0a0a14';

/** Header height (8px*2 padding + ~17px line + 1px border) subtracted from the
 *  window height to size the mesh body. A constant (not a measured ref) so the
 *  viewport is non-zero under jsdom, which performs no layout. */
const HEADER_H = 34;

/** Escape hatch / kill-switch: force the full desktop HXI via the `#desktop`
 *  hash + reload, NO Electron bridge. BF-1163: an address that has a fragment and differs only there is the same page to a
 *  browser, so `replace` loads nothing here and the reload does. CompactApp removes its fragment, which is a load by itself. */
function switchToFullHxi(): void {
  const url = new URL(window.location.href);
  url.hash = 'desktop';
  window.location.replace(url.toString());
  window.location.reload();
}

function findYeoId(agents: ReadonlyMap<string, Agent>): string | null {
  for (const agent of agents.values()) {
    if (agent.callsign === 'Yeo') return agent.id;
  }
  return null;
}

type ConversationState = Pick<HXIState, 'agents' | 'chatThreads' | 'activeProfileThreadId' | 'threadIdByAgent'>;

/** A selection whose thread is deleted or not hydrated counts as none; the selection is kept and returns with its thread. */
function liveSelection(state: ConversationState, selected: string | null): string | null {
  return selected !== null && state.chatThreads.has(selected) ? selected : null;
}

/** AD-1308 S3b (S3b-D6): the conversation Mobile shows. With no live selection it is Yeo's, as AD-708b and AD-1243 have it;
 *  with one it is that thread, led by its first participant (CompactApp's rule). One function feeds the render and the claim. */
function mobileConversation(
  state: ConversationState,
  selected: string | null,
): { agentId: string | null; threadId: string | undefined } {
  const live = liveSelection(state, selected);
  const yeoId = findYeoId(state.agents);
  if (live === null) {
    return {
      agentId: yeoId,
      threadId: yeoId
        ? resolveProfileThreadId(undefined, state.activeProfileThreadId, state.threadIdByAgent, yeoId)
        : undefined,
    };
  }
  const agentId = conversationAgentOf(live, state.chatThreads, yeoId);
  return { agentId, threadId: agentId ? live : undefined };
}

/** S3b-D7: the header names what is shown: the selected thread's title, else its agent's callsign, else Yeo. */
function mobileConversationLabel(state: ConversationState, selected: string | null): string {
  const live = liveSelection(state, selected);
  if (live === null) return 'Yeo';
  const agentId = conversationAgentOf(live, state.chatThreads, findYeoId(state.agents));
  return state.chatThreads.get(live)?.title || (agentId ? state.agents.get(agentId)?.callsign : undefined) || 'Yeo';
}

export default function MobileShell(): ReactElement {
  useWebSocket();

  const agents = useStore((s) => s.agents);
  const loadSnapshot = useSettingsStore((s) => s.loadSnapshot);

  // AD-1308 S3b (S3b-D6): this shell's own selection; null shows Yeo's conversation, exactly as before. A pick in the
  // threads list and a presented crew link or room set it. The claim effect reads it through selectedRef and runs
  // syncRef when it changes, never as a dependency, so it keeps its one subscription (AD-1243).
  const [selectedThreadId, setSelectedThreadId] = useState<string | null>(null);
  const selectedRef = useRef<string | null>(null);
  const syncRef = useRef<(() => void) | null>(null);

  const yeoId = useMemo(() => findYeoId(agents), [agents]);
  // Primitives only: an object from a selector would make useSyncExternalStore loop.
  const displayedAgentId = useStore((state) => mobileConversation(state, selectedThreadId).agentId);
  const displayedThreadId = useStore((state) => mobileConversation(state, selectedThreadId).threadId);
  const label = useStore((state) => mobileConversationLabel(state, selectedThreadId));

  useEffect(() => { void loadSnapshot(); }, [loadSnapshot]);

  const [waitedTooLong, setWaitedTooLong] = useState(false);
  useEffect(() => {
    if (yeoId) return;
    const t = window.setTimeout(() => setWaitedTooLong(true), 5000);
    return () => window.clearTimeout(t);
  }, [yeoId]);

  // AD-708c-3: chat<->mesh body toggle. Default 'chat' -> the phone lands on the
  // AD-708b chat surface; the 2D mesh is opt-in via the header toggle.
  const [view, setView] = useState<'chat' | 'mesh'>('chat');

  useLayoutEffect(() => {
    if (view !== 'chat') return;
    let boundAgent: string | null = null;
    let boundThread: string | undefined;
    let claimedThread: string | null = null;

    const release = (): void => {
      const claim = claimedThread;
      claimedThread = null;
      const state = useStore.getState();
      // The value-only API cannot distinguish a later same-ID handoff.
      if (claim !== null && state.activeThreadId === claim) state.setActiveThread(null);
    };
    const syncVisibleThread = (): void => {
      const state = useStore.getState();
      const { agentId, threadId } = mobileConversation(state, selectedRef.current);
      if (agentId === boundAgent && threadId === boundThread) {
        // A foreign selection relinquishes this binding until it changes.
        if (claimedThread !== null && state.activeThreadId !== claimedThread) claimedThread = null;
        return;
      }
      // Publish the binding before release/write notifications re-enter.
      boundAgent = agentId;
      boundThread = threadId;
      release();
      if (!agentId || !threadId) return;
      const current = useStore.getState();
      if (current.activeThreadId !== threadId) {
        claimedThread = threadId;
        current.setActiveThread(threadId);
      }
    };

    const unsubscribe = useStore.subscribe(syncVisibleThread);
    syncRef.current = syncVisibleThread;
    syncVisibleThread();
    return () => {
      unsubscribe();
      syncRef.current = null;
      release();
    };
  }, [view]);

  // A selection change runs the claim's own sync. Declared after the claim effect, so on mount the claim runs first.
  useLayoutEffect(() => {
    selectedRef.current = selectedThreadId;
    syncRef.current?.();
  }, [selectedThreadId]);

  // AD-1308 S3b: this shell's presenter. A crew link (at boot or on hashchange) and the Crew picker select a conversation
  // here and never open the desktop quarters; a pick in the threads list, like an unmount, drops a presentation in flight.
  const selectConversation = useCallback((threadId: string) => {
    setSelectedThreadId(threadId);
    setView('chat');
  }, []);
  const presenter = useMemo(
    () => createShellPresenter({ store: useStore, select: selectConversation }),
    [selectConversation],
  );
  useEffect(
    () => installConversationShellReaders({ target: window, location: window.location, store: useStore, presenter }),
    [presenter],
  );
  useEffect(() => () => presenter.cancel(), [presenter]);
  const [crewPickerOpen, setCrewPickerOpen] = useState(false);

  // AD-708d: swipe left -> mesh, swipe right -> chat. The header tap toggle
  // (above) stays the accessible primary; swipe is a touch-only enhancement.
  const swipe = useSwipe({
    onSwipeLeft: () => setView('mesh'),
    onSwipeRight: () => setView('chat'),
  });

  // Measure the body on mount and on window resize. window.innerWidth/Height
  // are non-zero under jsdom (no layout), so the mesh gets a real viewport in
  // tests; a clientWidth-based ref would read 0. Mirrors usePadDevice (AD-708a).
  const [meshViewport, setMeshViewport] = useState<MeshViewport>(() => ({
    width: typeof window !== 'undefined' ? window.innerWidth : 360,
    height: typeof window !== 'undefined' ? Math.max(window.innerHeight - HEADER_H, 0) : 360,
  }));
  useEffect(() => {
    if (typeof window === 'undefined') return;
    const onResize = (): void =>
      setMeshViewport({ width: window.innerWidth, height: Math.max(window.innerHeight - HEADER_H, 0) });
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);

  return (
    <DestinationPresenterContext.Provider value={presenter.present}>
    <div data-testid="mobile-shell" style={{ position: 'fixed', inset: 0, background: BG,
      color: '#e0dcd4', fontFamily: "'JetBrains Mono', monospace",
      display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
      <div style={{ flex: '0 0 auto', display: 'flex', alignItems: 'center',
        justifyContent: 'space-between', padding: '8px 12px',
        borderBottom: '1px solid rgba(240, 176, 96, 0.15)', background: 'rgba(10, 10, 18, 0.92)' }}>
        <span title={label} style={{ fontSize: 13, fontWeight: 600, letterSpacing: 1,
          minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{label}</span>
        <div data-testid="mobile-view-toggle" role="group" aria-label="Chat or mesh view"
          style={{ display: 'flex', border: '1px solid rgba(240, 176, 96, 0.3)',
            borderRadius: 4, overflow: 'hidden', flexShrink: 0 }}>
          <button type="button" data-testid="mobile-toggle-chat" aria-pressed={view === 'chat'}
            onClick={() => setView('chat')}
            style={{ background: view === 'chat' ? 'rgba(240, 176, 96, 0.15)' : 'transparent',
              border: 'none', color: view === 'chat' ? AMBER : DIM, fontFamily: 'inherit',
              fontSize: 10, letterSpacing: 1.2, padding: '4px 12px', cursor: 'pointer' }}>
            CHAT
          </button>
          <button type="button" data-testid="mobile-toggle-mesh" aria-pressed={view === 'mesh'}
            onClick={() => setView('mesh')}
            style={{ background: view === 'mesh' ? 'rgba(240, 176, 96, 0.15)' : 'transparent',
              border: 'none', color: view === 'mesh' ? AMBER : DIM, fontFamily: 'inherit',
              fontSize: 10, letterSpacing: 1.2, padding: '4px 12px', cursor: 'pointer' }}>
            MESH
          </button>
        </div>
        <button type="button" onClick={switchToFullHxi} title="Switch to the full HXI experience"
          style={{ background: 'transparent', border: '1px solid rgba(240, 176, 96, 0.3)',
            color: AMBER, fontFamily: 'inherit', fontSize: 10, letterSpacing: 1.2,
            padding: '4px 10px', borderRadius: 4, cursor: 'pointer', flexShrink: 0 }}>
          FULL HXI
        </button>
      </div>
      {/* BF-1161 (#2034 F436): a live camera or continuous screen share, with REVOKE, above the chat and the mesh. A video call
          here starts the camera, and it stays on when he goes to the mesh or opens another thread. In the mesh, and in a thread
          that is not in a call, no call view shows it. */}
      <CameraLiveIndicator placement="flow" touch />
      <div
        data-testid="mobile-shell-body"
        onPointerDown={swipe.onPointerDown}
        onPointerUp={swipe.onPointerUp}
        style={{ flex: '1 1 auto', minHeight: 0, display: 'flex', flexDirection: 'column' }}
      >
        {view === 'chat' ? (
          <div data-testid="mobile-shell-chat" style={{ flex: '1 1 auto', minHeight: 0,
            display: 'flex', flexDirection: 'row', position: 'relative' }}>
            <ThreadSidebar
              initialCollapsed={loadSidebarCollapsed()}
              onThreadSelected={(threadId) => {
                presenter.cancel();
                selectConversation(threadId);
              }}
              onThreadDeleted={() => presenter.cancel()}
              onCrew={() => setCrewPickerOpen(true)}
              activeThreadId={displayedThreadId ?? null}
            />
            <div data-testid="mobile-conversation" data-agent-id={displayedAgentId ?? ''}
              data-thread-id={displayedThreadId ?? ''}
              style={{ flex: '1 1 auto', minWidth: 0, minHeight: 0, display: 'flex', flexDirection: 'column' }}>
              {displayedAgentId ? (
                <ProfileChatTab agentId={displayedAgentId} threadId={displayedThreadId} />
              ) : (
                <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center',
                  color: DIM, fontSize: 12, padding: 24, textAlign: 'center' }}>
                  {waitedTooLong
                    ? 'Waiting for Yeo to come online… make sure the ProbOS runtime is running.'
                    : 'Connecting to Yeo…'}
                </div>
              )}
            </div>
            {crewPickerOpen && (
              <NewChatModal onClose={() => { setCrewPickerOpen(false); document.getElementById(SIDEBAR_CREW_ID)?.focus(); }} />
            )}
          </div>
        ) : (
          <div data-testid="mobile-shell-mesh" style={{ flex: '1 1 auto', minHeight: 0, overflow: 'hidden' }}>
            <MobileMesh viewport={meshViewport} />
          </div>
        )}
      </div>
    </div>
    </DestinationPresenterContext.Provider>
  );
}
