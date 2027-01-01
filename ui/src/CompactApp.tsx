/*
 * CompactApp — chat-only experience for the Yeo desktop tray app.
 *
 * Renders the Captain's Yeoman (callsign "Yeo") `ProfileChatTab` fullscreen,
 * with no canvas, no panels, no top nav. The intent is parity with the
 * Microsoft Copilot / Claude Chat surface: just messages and an input.
 *
 * Selected at runtime by a `compact` key in the hash (`#compact`). The Yeo
 * Electron host loads `${RUNTIME_URL}/#compact` by default; the in-page
 * "Open full HXI" link clears the hash and reloads.
 */
import { useCallback, useEffect, useMemo, useRef, useState, type ReactElement } from 'react';
import { useWebSocket } from './hooks/useWebSocket';
import { useStore } from './store/useStore';
import { ProfileChatTab } from './components/profile/ProfileChatTab';
import { YeoStarterChips } from './components/YeoStarterChips';
import { YeoEmptyGreeting } from './components/YeoEmptyGreeting';
import { SIDEBAR_CREW_ID, ThreadSidebar, loadSidebarCollapsed } from './components/sidebar/ThreadSidebar';
import { ArtifactDrawer } from './components/artifacts/ArtifactDrawer';
import type { ArtifactOpenRequest } from './components/artifacts/ArtifactCard';
import { isWorkspaceRoom } from './components/workspace/isWorkspaceRoom';
import { resolveProfileThreadId } from './components/profile/profileThreadResolution';
import { stopCameraStream } from './hooks/useCameraStream';
import { startVoiceActivity, stopVoiceActivity } from './audio/voiceActivity';
import { speechMicGuard } from './audio/speechMicGuard';
import CameraLiveIndicator from './components/perception/CameraLiveIndicator';
import HearingStatus from './components/perception/HearingStatus';
import { useSettingsStore } from './store/useSettingsStore';
import { NewChatModal } from './components/chats/NewChatModal';
import { chatDisplayName } from './components/chats/chatFilters';
import { conversationAgentOf, createShellPresenter, installConversationShellReaders } from './navigation/conversationShell';
import { DestinationPresenterContext } from './navigation/presenterContext';

const AMBER = '#f0b060';
const DIM = '#8888a0';
const BG = '#0a0a14';

/** Bridge to the Electron preload, if present. */
interface ProbosBridge {
  setViewMode?: (mode: 'compact' | 'full') => Promise<unknown>;
}
function probosBridge(): ProbosBridge | undefined {
  return (typeof window !== 'undefined' ? (window as unknown as { probos?: ProbosBridge }).probos : undefined);
}

function switchToFull(): void {
  const bridge = probosBridge();
  if (bridge?.setViewMode) {
    void bridge.setViewMode('full');
    return;
  }
  // Browser fallback: drop the #compact hash and reload.
  const url = new URL(window.location.href);
  url.hash = '';
  window.location.replace(url.toString());
}

export default function CompactApp(): ReactElement {
  useWebSocket();

  const conversationRef = useRef<HTMLDivElement>(null);
  const agents = useStore((s) => s.agents);
  const markAgentRead = useStore((s) => s.markAgentRead);

  // Find Yeo by callsign once agents stream in. Memoize so we don't re-derive
  // on every keystroke (agents map updates on every WS event).
  const yeo = useMemo(() => {
    for (const agent of agents.values()) {
      if (agent.callsign === 'Yeo') return agent;
    }
    return null;
  }, [agents]);

  const yeoId = yeo?.id ?? null;

  // AD-792 (Wave 195): active-thread driven agent resolution. When the
  // operator picks a thread in the sidebar, the chat panel re-mounts
  // against ``participants[0]`` (single-participant 1:1 threads in v1).
  // Fall back to Yeo when no thread is active (cold-start parity).
  const activeThreadId = useStore((s) => s.activeThreadId);
  const chatThreads = useStore((s) => s.chatThreads);
  const derivedAgentId = useMemo(
    () => conversationAgentOf(activeThreadId, chatThreads, yeoId),
    [activeThreadId, chatThreads, yeoId],
  );

  // BF-1207 (#2034 F89): the title names the conversation below it. Where the lookup above falls back to Yeo (no open
  // thread, one that the store does not hold, or one without participants), the title is Yeo's too.
  const titleThread = activeThreadId ? chatThreads.get(activeThreadId) : undefined;
  const conversationTitle = titleThread && titleThread.participants.length > 0
    ? chatDisplayName(titleThread, agents)
    : yeo?.displayName || yeo?.callsign || 'Yeo';

  const artifactThreadId = useStore(state => derivedAgentId
    ? resolveProfileThreadId(activeThreadId ?? undefined, state.activeProfileThreadId, state.threadIdByAgent, derivedAgentId)
    : undefined);
  const isWorkspaceFilesRoom = isWorkspaceRoom(artifactThreadId ? chatThreads.get(artifactThreadId) : undefined, agents);
  const artifactDrawerAvailable = !!derivedAgentId && !isWorkspaceFilesRoom;
  const [artifactOwner, setArtifactOwner] = useState({ agentId: derivedAgentId, threadId: artifactThreadId, available: artifactDrawerAvailable });
  const [pendingArtifactOpen, setPendingArtifactOpen] = useState<ArtifactOpenRequest | null>(null);
  if (artifactOwner.agentId !== derivedAgentId || artifactOwner.threadId !== artifactThreadId
    || artifactOwner.available !== artifactDrawerAvailable) {
    setArtifactOwner({ agentId: derivedAgentId, threadId: artifactThreadId, available: artifactDrawerAvailable });
    setPendingArtifactOpen(null);
  }
  const handleArtifactOpen = (request: ArtifactOpenRequest): void => {
    if (artifactDrawerAvailable && request.threadId === artifactThreadId) {
      setPendingArtifactOpen({ ...request });
    }
  };
  const handleArtifactOpenConsumed = (request: ArtifactOpenRequest): void => {
    setPendingArtifactOpen(current => current === request ? null : current);
  };

  // AD-795/796: render starter chips + greeting only on the empty-thread
  // state. Subscribe directly to the message count so we re-render when
  // the first turn lands (chips/greeting must disappear immediately).
  const yeoMessageCount = useStore((s) =>
    derivedAgentId ? s.agentConversations.get(derivedAgentId)?.messages.length ?? 0 : 0,
  );
  const isEmptyThread = derivedAgentId !== null && yeoMessageCount === 0;

  useEffect(() => {
    if (derivedAgentId) markAgentRead(derivedAgentId);
  }, [derivedAgentId, markAgentRead]);

  // Mirror App.tsx camera cleanup and VAD arming so audio features stay parity.
  useEffect(() => {
    const onUnload = (): void => { void stopCameraStream(); };
    window.addEventListener('beforeunload', onUnload);
    return () => window.removeEventListener('beforeunload', onUnload);
  }, []);

  /* BF-304: fetch /api/config on mount so vad_engagement_enabled is
   * available without requiring the operator to open Settings. */
  const loadSnapshot = useSettingsStore((s) => s.loadSnapshot);
  useEffect(() => {
    void loadSnapshot();
  }, [loadSnapshot]);

  const vadEnabled = useSettingsStore(
    (s) => Boolean((s.snapshot?.config as { perception?: { vad_engagement_enabled?: boolean } })?.perception?.vad_engagement_enabled),
  );
  useEffect(() => {
    if (!vadEnabled) {
      stopVoiceActivity();
      return;
    }
    void startVoiceActivity({ guard: speechMicGuard });
    return () => { stopVoiceActivity(); };
  }, [vadEnabled]);

  const [waitedTooLong, setWaitedTooLong] = useState(false);
  useEffect(() => {
    if (yeoId) return;
    const t = window.setTimeout(() => setWaitedTooLong(true), 5000);
    return () => window.clearTimeout(t);
  }, [yeoId]);

  // AD-1308 S3b: this shell's own selection and presenter. A crew link (boot or hashchange) and the Crew picker select a
  // conversation here and never open the desktop quarters; a pick in the sidebar wins over a presentation in flight.
  const selectConversation = useCallback((threadId: string) => {
    useStore.getState().setActiveThread(threadId);
    queueMicrotask(() => conversationRef.current?.querySelector<HTMLInputElement>('input[placeholder="Message..."]')?.focus());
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

  return (
    <DestinationPresenterContext.Provider value={presenter.present}>
    <div
      style={{
        position: 'fixed',
        inset: 0,
        background: BG,
        color: '#e0dcd4',
        fontFamily: "'JetBrains Mono', monospace",
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
      }}
    >
      {/* Slim title bar — the open conversation's name + switch-to-full link. The dot says whether Yeo is aboard. */}
      <div
        style={{
          flex: '0 0 auto',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 8,
          padding: '8px 12px',
          borderBottom: '1px solid rgba(240, 176, 96, 0.15)',
          background: 'rgba(10, 10, 18, 0.92)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
          <span
            style={{
              flexShrink: 0, // a long title does not squeeze the dot
              width: 8,
              height: 8,
              borderRadius: '50%',
              background: yeo ? AMBER : DIM,
              boxShadow: yeo ? `0 0 6px ${AMBER}` : undefined,
            }}
          />
          <span
            title={conversationTitle}
            style={{
              fontSize: 13, fontWeight: 600, letterSpacing: 1,
              minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
            }}
          >
            {conversationTitle}
          </span>
        </div>
        <button
          type="button"
          onClick={switchToFull}
          title="Switch to the full HXI experience"
          style={{
            flexShrink: 0, // and the button keeps its size
            background: 'transparent',
            border: '1px solid rgba(240, 176, 96, 0.3)',
            color: AMBER,
            fontFamily: 'inherit',
            fontSize: 10,
            letterSpacing: 1.2,
            padding: '4px 10px',
            borderRadius: 4,
            cursor: 'pointer',
          }}
        >
          FULL HXI
        </button>
      </div>

      {/* BF-1153 (#2034 F359): a live camera or screen, with REVOKE. A video call here starts the camera, and it stays on
          when he opens another thread, where no call view shows it. */}
      <CameraLiveIndicator placement="flow" />

      {/* BF-1133 (#1990): the hearing block, as a strip above the chat. It has no condition here, so it shows before
          Yeo is online, and the hearing lifecycle it runs is there whenever this root arms the speech mic. */}
      <HearingStatus placement="flow" />

      {/* Chat surface — sidebar (left) + chat (right) fill the rest of the window. */}
      <div style={{ flex: '1 1 auto', minHeight: 0, minWidth: 0, display: 'flex', position: 'relative' }}>
        <ThreadSidebar
          initialCollapsed={loadSidebarCollapsed()}
          onThreadSelected={(threadId) => {
            presenter.cancel();
            selectConversation(threadId);
          }}
          onThreadDeleted={() => presenter.cancel()}
          onCrew={() => setCrewPickerOpen(true)}
          activeThreadId={activeThreadId}
        />
        <div ref={conversationRef} data-testid="compact-conversation" data-agent-id={derivedAgentId ?? ''} data-thread-id={activeThreadId ?? ''} style={{ flex: '1 1 auto', minWidth: 0, minHeight: 0, display: 'flex', position: 'relative' }}>
        <div style={{ flex: '1 1 auto', minWidth: 0, display: 'flex', flexDirection: 'column' }}>
        {derivedAgentId ? (
          <>
            {isEmptyThread && (
              <div style={{ flex: '0 1 auto', minHeight: 0, maxHeight: '25%', overflowY: 'auto' }}>
                <YeoEmptyGreeting />
                <YeoStarterChips agentId={derivedAgentId} />
              </div>
            )}
            <div style={{ flex: '1 1 auto', minHeight: 0, display: 'flex', flexDirection: 'column' }}>
              <ProfileChatTab agentId={derivedAgentId} threadId={activeThreadId ?? undefined} onArtifactOpen={handleArtifactOpen} />
            </div>
          </>
        ) : (
          <div
            style={{
              flex: 1,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: DIM,
              fontSize: 12,
              padding: 24,
              textAlign: 'center',
            }}
          >
            {waitedTooLong
              ? 'Waiting for Yeo to come online… make sure the ProbOS runtime is running.'
              : 'Connecting to Yeo…'}
          </div>
        )}
        </div>
        {!isWorkspaceFilesRoom && <ArtifactDrawer
          threadId={artifactThreadId ?? null}
          conversationKey={artifactOwner}
          openRequest={pendingArtifactOpen}
          onOpenConsumed={handleArtifactOpenConsumed}
        />}
        </div>
        {crewPickerOpen && (
          <NewChatModal onClose={() => { setCrewPickerOpen(false); document.getElementById(SIDEBAR_CREW_ID)?.focus(); }} />
        )}
      </div>
    </div>
    </DestinationPresenterContext.Provider>
  );
}
