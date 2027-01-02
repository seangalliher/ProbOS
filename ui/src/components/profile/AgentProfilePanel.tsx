import { useState, useRef, useCallback, useEffect, useLayoutEffect, useId, type SetStateAction, type RefObject } from 'react';
import { useStore } from '../../store/useStore';
import { useLessonsStore } from '../../store/useLessonsStore';
import { ProfileChatTab } from './ProfileChatTab';
import { ArtifactDrawer } from '../artifacts/ArtifactDrawer';
import type { ArtifactOpenRequest } from '../artifacts/ArtifactCard';
import { resolveProfileThreadId } from './profileThreadResolution';
import { ProfileWorkTab } from './ProfileWorkTab';
import { ProfileInfoTab } from './ProfileInfoTab';
import { ProfileServiceTab } from './ProfileServiceTab';
import { ProfileHealthTab } from './ProfileHealthTab';
import { ProfileMemoryTab } from './ProfileMemoryTab';
import { SelfImageTab } from './SelfImageTab';
import { ProfileLessonsTab } from './ProfileLessonsTab';
import { CrewAvatarPopout } from './CrewAvatarPopout';
import { deriveAgentSignals } from './avatarSignals';
import { isGroupChat, chatDisplayName, hostAgentId } from '../chats/chatFilters';
import { isWorkspaceRoom } from '../workspace/isWorkspaceRoom';
import { profileSampleTime, useProfileResource, validProfile } from '../../hooks/useProfileResource';
import { crewScopeFetch, crewScopeRefusal, readJson } from '../../utils/crewScopeFetch';
import { RESOURCE_TIMEOUT_MS } from '../../utils/resourceState';
import type { AvatarDSLDict } from '../../store/types';
import { useOverlayLifecycle } from '../ui/overlay';
import { roomMeetingActive, roomKeyOf, CONVERSATIONS_LAUNCHER_ID } from '../../navigation/host';
import { buildRoomLink, roomAddressOf } from '../../navigation/roomUrl';
import { copyText } from '../ui/clipboard';
import { IconButton } from '../ui/IconButton';
import { Button } from '../ui/Button';
import { edgeRects, useInsets, type InsetProducer } from '../ui/indicatorInset';
import { placeRoom } from './roomPlacement';
import { z } from '../ui/tokens';
import { ROOM_SIZE, onPresentationReset, readPresentation, writePresentation, type RoomSize } from '../../layout/presentationState';

type ProfileTab = 'chat' | 'work' | 'profile' | 'health' | 'memory' | 'self_image' | 'service' | 'lessons';

const TAB_LABELS: { key: ProfileTab; label: string }[] = [
  { key: 'chat', label: 'Chat' },
  { key: 'work', label: 'Work' },
  { key: 'memory', label: 'Memory' },
  { key: 'profile', label: 'Profile' },
  { key: 'service', label: 'Service' },
  { key: 'health', label: 'Health' },
  { key: 'self_image', label: 'Self-image' },
  { key: 'lessons', label: 'Lessons' },
];

const DEPT_COLORS: Record<string, string> = {
  engineering: '#b0a050',
  science: '#50b0a0',
  medical: '#5090d0',
  security: '#d05050',
  bridge: '#d0a030',
};

// What the quarters start below: the band, BRIDGE and the top-edge privacy indicators (AD-1308 S3c-D5, S3c-D6).
const ROOM_ABOVE: readonly InsetProducer[] = ['band', 'launcher', 'hearing', 'camera'];
// What the quarters end above: the bottom-edge privacy indicators (F68, S3c-D9).
const ROOM_BELOW: readonly InsetProducer[] = ['hearing', 'camera'];

function readViewport(): { w: number; h: number } {
  return {
    w: Number.isFinite(window.innerWidth) ? Math.max(0, window.innerWidth) : 0,
    h: Number.isFinite(window.innerHeight) ? Math.max(0, window.innerHeight) : 0,
  };
}

function useParticipantState<Value>(
  owner: object,
  activeOwner: RefObject<object | null>,
  initial: Value,
  resetOnChange = true,
): [Value, (update: SetStateAction<Value>) => void] {
  const [entry, setEntry] = useState({ owner, value: initial });
  const value = entry.owner === owner || !resetOnChange ? entry.value : initial;
  const update = useCallback((next: SetStateAction<Value>): void => {
    if (activeOwner.current !== owner) return;
    setEntry(previous => {
      if (activeOwner.current !== owner) return previous;
      const current = previous.owner === owner || !resetOnChange ? previous.value : initial;
      return { owner, value: typeof next === 'function'
        ? (next as (previous: Value) => Value)(current) : next };
    });
  }, [owner, activeOwner, initial, resetOnChange]);
  return [value, update];
}

export function AgentProfilePanel() {
  const activeProfileAgent = useStore((s) => s.activeProfileAgent);
  const agents = useStore((s) => s.agents);
  const pos = useStore((s) => s.profilePanelPos);
  const poolToGroup = useStore((s) => s.poolToGroup);
  // AD-965: the active chat thread (if any) + the thread map, so the panel can
  // tell when it is hosting a GROUP and present a neutral room identity.
  const activeProfileThreadId = useStore((s) => s.activeProfileThreadId);
  const chatThreads = useStore((s) => s.chatThreads);

  // AD-954a: the group/call surface is keyed by the THREAD, not by
  // activeProfileAgent. Detect the active group thread (>=2 crew) from
  // activeProfileThreadId, and derive the ANCHOR agent — the host id
  // ProfileChatTab needs for its 1:1-fallback plumbing + hostCallsign — FROM
  // that thread's participants (hostAgentId = first crew). So the room renders
  // from thread.id and survives an absent/stale activeProfileAgent; a 1:1 keeps
  // activeProfileAgent as its key, byte-identical.
  const activeGroupThread = (() => {
    const tid = activeProfileThreadId;
    if (!tid) return null;
    const t = chatThreads.get(tid);
    return t && isGroupChat(t, agents) ? t : null;
  })();
  const isGroupSurface = activeGroupThread !== null;
  // BF-642: a workspace room already renders WorkspaceFilesRail (Inputs +
  // Outputs) inside ProfileChatTab. Mounting the standalone ArtifactDrawer
  // beside it (AD-1074a) double-shows artifacts. Suppress the drawer when the
  // active thread is a workspace room so a single Cowork-style Files panel owns
  // the surface; 1:1 chats (no rail) keep the drawer.
  const activeWorkspaceThread = activeProfileThreadId ? chatThreads.get(activeProfileThreadId) : undefined;
  const isWorkspaceFilesRoom = isWorkspaceRoom(activeWorkspaceThread, agents);
  const agentId = activeGroupThread
    ? (hostAgentId(activeGroupThread, agents) ?? activeProfileAgent)
    : activeProfileAgent;

  const [activeTab, setActiveTab] = useState<ProfileTab>('chat');
  const notificationNavigation = useStore(state => state.notificationNavigation);
  const liveGeneration = useStore(state => state.liveGeneration);
  const liveRepairEpoch = useStore(state => state.liveRepairEpoch);
  const connected = useStore(state => state.connected);
  useEffect(() => {
    const destination = notificationNavigation?.destination;
    if (destination && notificationNavigation.generation === liveGeneration
      && destination.threadId === activeProfileThreadId && destination.hostId === agentId) {
      setActiveTab('chat');
    }
  }, [notificationNavigation, liveGeneration, activeProfileThreadId, agentId]);
  const [profileOwner, setProfileOwner] = useState({ agentId });
  if (profileOwner.agentId !== agentId) setProfileOwner({ agentId });
  const activeProfileOwner = useRef<object | null>(null);
  useLayoutEffect(() => {
    activeProfileOwner.current = profileOwner;
    return () => { activeProfileOwner.current = null; };
  }, [profileOwner]);
  const [isDragging, setIsDragging] = useState(false);
  // Resizable panel state — persisted in localStorage so the captain's
  // preferred chat-window size survives reloads.
  const [size, setSize] = useState<RoomSize>(() => readPresentation(ROOM_SIZE));
  useEffect(() => { writePresentation(ROOM_SIZE, size); }, [size]);
  // AD-1312 S3 (S3-D12): a presentation reset returns the room to its default size; when that changes `size`, the effect above stores it.
  useEffect(() => onPresentationReset(() => setSize(ROOM_SIZE.fallback)), []);
  const [viewport, setViewport] = useState(readViewport);
  useEffect(() => {
    const onResize = () => setViewport(readViewport());
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);
  const insets = useInsets();
  const { left, top, width, height } = placeRoom({
    size, pos, viewport, above: edgeRects(insets, 'top', ROOM_ABOVE), below: edgeRects(insets, 'bottom', ROOM_BELOW),
  });
  const [isResizing, setIsResizing] = useState(false);
  const resizeStart = useRef({ x: 0, y: 0, w: 420, h: 580, left: 0, top: 0 });
  // AD-721: avatar popout state.
  const [avatarOpen, setAvatarOpen] = useParticipantState(profileOwner, activeProfileOwner, false, false);
  const [avatarsEnabled, setAvatarsEnabled] = useState(false);
  // AD-721d: proposed (not-yet-persisted) DSL surfaced in the popout for Captain review.
  const [proposedDsl, setProposedDsl] = useParticipantState<AvatarDSLDict | null>(profileOwner, activeProfileOwner, null);
  const [designInFlight, setDesignInFlight] = useParticipantState(profileOwner, activeProfileOwner, false);
  const [designError, setDesignError] = useParticipantState<string | null>(profileOwner, activeProfileOwner, null);
  // AD-721d-1: revision-cycle state.
  const [previousDsl, setPreviousDsl] = useParticipantState<AvatarDSLDict | null>(profileOwner, activeProfileOwner, null);
  const [proposalIteration, setProposalIteration] = useParticipantState(profileOwner, activeProfileOwner, 1);
  const [proposalMaxIterations, setProposalMaxIterations] = useParticipantState(profileOwner, activeProfileOwner, 3);
  // AD-721d-3: preview-render state.
  const [previewVrmUrl, setPreviewVrmUrl] = useParticipantState<string | null>(profileOwner, activeProfileOwner, null);
  const [previewInFlight, setPreviewInFlight] = useParticipantState(profileOwner, activeProfileOwner, false);
  const [previewError, setPreviewError] = useParticipantState<string | null>(profileOwner, activeProfileOwner, null);
  // AD-721h: VRM upload state.
  const vrmFileInputRef = useRef<HTMLInputElement | null>(null);
  const [vrmUploadInFlight, setVrmUploadInFlight] = useParticipantState(profileOwner, activeProfileOwner, false);
  const [vrmUploadError, setVrmUploadError] = useParticipantState<string | null>(profileOwner, activeProfileOwner, null);
  useEffect(() => {
    fetch('/api/config/avatars-enabled')
      .then(r => r.ok ? r.json() : null)
      .then(data => { if (data && typeof data.enabled === 'boolean') setAvatarsEnabled(data.enabled); })
      .catch(() => {});
  }, []);
  const dragOffset = useRef({ x: 0, y: 0 });
  // BF-888 (#1367): the chat composer's row, read when the avatar popout opens so that it opens clear of it.
  // A-1: held in state through a callback ref, so a composer that mounts after the popout opened (Chat selected
  // later) hands the popout a new reader.
  const [composerEl, setComposerEl] = useState<HTMLDivElement | null>(null);
  const readComposerRect = useCallback((): DOMRect | null => composerEl?.getBoundingClientRect() ?? null, [composerEl]);

  const agent = agentId ? agents.get(agentId) : null;
  const profileResource = useProfileResource({
    identity: agentId ?? '',
    url: `/api/agent/${encodeURIComponent(agentId ?? '')}/profile`,
    eligible: Boolean(agent && agentId && (!isGroupSurface || avatarOpen)),
    independentReads: true,
    pollWhen: payload => avatarOpen && avatarsEnabled || !isGroupSurface && (
      activeTab === 'profile' || activeTab === 'health'
      || payload?.isCrew === false && ['chat', 'memory', 'self_image', 'service'].includes(activeTab)
    ),
    validate: (payload): payload is import('../../store/types').AgentProfileData => validProfile(payload, agentId ?? ''),
    isEmpty: () => false,
    sampleTime: profileSampleTime,
  });
  const profileData = profileResource.state.data;
  const [visionOwner, setVisionOwner] = useState({ profileOwner, liveGeneration, liveRepairEpoch, connected });
  if (visionOwner.profileOwner !== profileOwner || visionOwner.liveGeneration !== liveGeneration
    || visionOwner.liveRepairEpoch !== liveRepairEpoch || visionOwner.connected !== connected) {
    setVisionOwner({ profileOwner, liveGeneration, liveRepairEpoch, connected });
  }
  const activeVisionOwner = useRef<object | null>(null);
  const visionPending = useRef(false);
  const visionController = useRef<AbortController | null>(null);
  const [visionAction, setVisionAction] = useState<{
    owner: typeof visionOwner; phase: 'idle' | 'writing' | 'reconciling' | 'unknown'; error: string | null;
  }>({ owner: visionOwner, phase: 'idle', error: null });
  const visionPhase = visionAction.owner === visionOwner ? visionAction.phase
    : visionAction.owner.profileOwner.agentId === agentId && visionAction.phase !== 'idle' ? 'unknown' : 'idle';
  const visionError = visionAction.owner === visionOwner ? visionAction.error : null;
  const visionKnown = typeof profileData?.visionCapable === 'boolean'
    && !['unavailable', 'failed', 'unauthorized', 'disabled'].includes(profileResource.state.status)
    && visionPhase === 'idle';
  const visionBusy = visionPhase === 'writing' || visionPhase === 'reconciling';
  useLayoutEffect(() => {
    activeVisionOwner.current = visionOwner;
    visionPending.current = false;
    return () => {
      activeVisionOwner.current = null;
      visionController.current?.abort();
      visionController.current = null;
    };
  }, [visionOwner]);
  const reconcileVision = async (error: string | null): Promise<void> => {
    if (activeVisionOwner.current !== visionOwner) return;
    visionPending.current = true;
    setVisionAction({ owner: visionOwner, phase: 'reconciling', error });
    const refreshed = await profileResource.refresh();
    if (activeVisionOwner.current !== visionOwner) return;
    const known = typeof refreshed?.visionCapable === 'boolean';
    setVisionAction({ owner: visionOwner, phase: known ? 'idle' : 'unknown',
      error: known ? error : 'Ambient vision state could not be verified. Refresh the state before changing access.' });
    visionPending.current = false;
  };
  const toggleVision = async (): Promise<void> => {
    if (!visionKnown || visionPending.current || activeVisionOwner.current !== visionOwner) return;
    visionPending.current = true;
    setVisionAction({ owner: visionOwner, phase: 'writing', error: null });
    const next = !profileData!.visionCapable;
    const controller = new AbortController();
    visionController.current = controller;
    const timeout = setTimeout(() => controller.abort(), RESOURCE_TIMEOUT_MS);
    let error: string | null = null;
    try {
      const response = await crewScopeFetch(`/api/agent/${agentId}/vision-capability/set`, {
        method: 'POST', signal: controller.signal,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled: next,
          reason: next ? 'Captain granted ambient vision' : 'Captain revoked ambient vision' }),
      });
      if (!response.ok) {
        error = crewScopeRefusal(response.status, await readJson(response))
          ?? 'Ambient vision update failed. The current state has been requested.';
      }
    } catch {
      error = 'Ambient vision update outcome is uncertain. The current state has been requested.';
    } finally {
      clearTimeout(timeout);
      if (visionController.current === controller) visionController.current = null;
    }
    if (activeVisionOwner.current === visionOwner) await reconcileVision(error);
  };
  const refreshProfile = useCallback((): void => {
    if (activeProfileOwner.current === profileOwner) profileResource.refresh();
  }, [profileOwner, profileResource.refresh]);
  useEffect(() => {
    const onVoiceUpdated = (event: Event): void => {
      if ((event as CustomEvent<{ agentId: string }>).detail?.agentId === agentId) refreshProfile();
    };
    window.addEventListener('voice-profile-updated', onVoiceUpdated);
    return () => window.removeEventListener('voice-profile-updated', onVoiceUpdated);
  }, [agentId, refreshProfile]);

  // Mark messages read when opening — AD-954a: only a 1:1. A group surface is a
  // room, not the host's DM, so opening it must not mark the derived anchor
  // agent's 1:1 conversation read.
  useEffect(() => {
    if (agentId && !isGroupSurface) {
      useStore.getState().markAgentRead(agentId);
    }
  }, [agentId, isGroupSurface]);

  // Drag handlers
  const onMouseDown = useCallback((e: React.MouseEvent) => {
    setIsDragging(true);
    dragOffset.current = { x: e.clientX - left, y: e.clientY - top };
  }, [left, top]);

  useEffect(() => {
    if (!isDragging) return;
    const onMove = (e: MouseEvent) => {
      const newX = Math.max(0, Math.min(viewport.w - width, e.clientX - dragOffset.current.x));
      const newY = Math.max(0, Math.min(viewport.h - height, e.clientY - dragOffset.current.y));
      useStore.getState().setProfilePanelPos({ x: newX, y: newY });
    };
    const onUp = () => setIsDragging(false);
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
    return () => {
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
    };
  }, [isDragging, viewport.w, viewport.h, width, height]);

  // Resize handlers — bottom-right corner drags to resize.
  const onResizeMouseDown = useCallback((e: React.MouseEvent) => {
    setIsResizing(true);
    resizeStart.current = { x: e.clientX, y: e.clientY, w: width, h: height, left, top };
    useStore.getState().setProfilePanelPos({ x: left, y: top });
    e.preventDefault();
    e.stopPropagation();
  }, [width, height, left, top]);

  useEffect(() => {
    if (!isResizing) return;
    const onMove = (e: MouseEvent) => {
      const dw = e.clientX - resizeStart.current.x;
      const dh = e.clientY - resizeStart.current.y;
      const availableWidth = Math.max(0, viewport.w - resizeStart.current.left);
      const availableHeight = Math.max(0, viewport.h - resizeStart.current.top);
      const nw = Math.min(availableWidth, Math.max(320, resizeStart.current.w + dw));
      const nh = Math.min(availableHeight, Math.max(360, resizeStart.current.h + dh));
      setSize({ w: nw, h: nh });
    };
    const onUp = () => setIsResizing(false);
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
    return () => {
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
    };
  }, [isResizing, viewport.w, viewport.h]);

  const artifactThreadId = useStore(state => agentId
    ? resolveProfileThreadId(undefined, state.activeProfileThreadId, state.threadIdByAgent, agentId)
    : undefined);
  const artifactDrawerAvailable = !!agentId && !!agent && !isWorkspaceFilesRoom
    && (profileData?.isCrew ?? true) && (isGroupSurface || activeTab === 'chat');
  const [artifactOwner, setArtifactOwner] = useState({ agentId, threadId: artifactThreadId, available: artifactDrawerAvailable });
  const [pendingArtifactOpen, setPendingArtifactOpen] = useState<ArtifactOpenRequest | null>(null);
  if (artifactOwner.agentId !== agentId || artifactOwner.threadId !== artifactThreadId
    || artifactOwner.available !== artifactDrawerAvailable) {
    setArtifactOwner({ agentId, threadId: artifactThreadId, available: artifactDrawerAvailable });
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

  // AD-1378 S2-H (#1935): the Lessons tab shows only for a crew member the lesson service lists. The status
  // is read for the panel's agent on open and whenever the stream restarts or repairs (BF-017: crew until the
  // profile says otherwise).
  const lessonsEnabled = useLessonsStore(state => state.enabled);
  const lessonsAgents = useLessonsStore(state => state.agents);
  const lessonsCrew = profileData?.isCrew ?? true;
  useEffect(() => {
    if (agentId && lessonsCrew) void useLessonsStore.getState().load();
  }, [agentId, lessonsCrew, connected, liveGeneration, liveRepairEpoch]);

  // AD-1308 S1: the crew room's open/close focus lifecycle (AD-1202 1a overlay hook).
  const roomRef = useRef<HTMLDivElement | null>(null);
  const roomHeadingRef = useRef<HTMLHeadingElement | null>(null);
  const roomHeadingId = useId();
  const composerInputRef = useRef<HTMLInputElement | null>(null);
  const roomFocusTargetRef = useRef<HTMLElement | null>(null);
  useLayoutEffect(() => {
    const composer = composerInputRef.current;
    roomFocusTargetRef.current = composer && composer.isConnected && !composer.disabled
      ? composer : roomHeadingRef.current;
  });
  const roomInMeeting = useStore(roomMeetingActive);
  const roomLifecycle = useOverlayLifecycle({
    open: Boolean(agentId && agent),
    onClose: () => useStore.getState().closeAgentProfile(),
    containerRef: roomRef,
    initialFocusRef: roomFocusTargetRef,
    // AD-1308 S2a (S2-D6): Escape closes the room unless an inner layer took it or a meeting is live on its thread.
    closeOnEscape: !roomInMeeting,
    fallbackFocus: () => document.getElementById(CONVERSATIONS_LAUNCHER_ID),
  });

  // AD-1308 S2a (S2-D9): the Copy link control's outcome. It belongs to the room (host and thread) it was made in; a
  // write that settles after the room changed or closed is dropped (linkGenRef), and the cleanup ends the status.
  const roomKey = roomKeyOf(activeProfileAgent, activeProfileThreadId);
  const [linkState, setLinkState] = useState<
    { roomKey: string; kind: 'copied' } | { roomKey: string; kind: 'manual'; url: string } | null
  >(null);
  const linkTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const linkGenRef = useRef(0);
  const linkFieldRef = useRef<HTMLInputElement | null>(null);
  useEffect(() => () => {
    linkGenRef.current += 1;
    if (linkTimerRef.current !== null) clearTimeout(linkTimerRef.current);
    linkTimerRef.current = null;
    setLinkState(null);
  }, [roomKey]);
  // Every open room has a link: a 1:1 without an override by its agent, any other room by its thread (S3d-D6).
  const address = roomAddressOf({ activeProfileAgent, activeProfileThreadId });
  const roomLink = address === null ? null : buildRoomLink(window.location, address);
  const linkShown = linkState?.roomKey === roomKey;
  const manualLinkShown = linkShown && linkState?.kind === 'manual';
  useEffect(() => {
    if (!manualLinkShown) return;
    linkFieldRef.current?.focus();
    linkFieldRef.current?.select();
  }, [manualLinkShown]);

  if (!agentId || !agent) return null;

  const callsign = profileData?.callsign || agent.callsign || '';
  const displayName = callsign || agent.agentType;
  const department = profileData?.department || poolToGroup?.[agent.pool] || '';
  const deptColor = DEPT_COLORS[department?.toLowerCase()] || '#666';
  const isCrew = profileData?.isCrew ?? true;  // BF-017: default true until profile loads

  const copyRoomLink = async (): Promise<void> => {
    if (!roomLink || roomKey === null) return;
    const gen = ++linkGenRef.current;
    const copied = await copyText(roomLink);
    if (linkGenRef.current !== gen) return;
    if (linkTimerRef.current !== null) clearTimeout(linkTimerRef.current);
    linkTimerRef.current = null;
    if (copied) {
      setLinkState({ roomKey, kind: 'copied' });
      linkTimerRef.current = setTimeout(() => {
        linkTimerRef.current = null;
        setLinkState(null);
      }, 1500);
    } else {
      setLinkState({ roomKey, kind: 'manual', url: roomLink });
    }
  };

  // AD-965: neutral, nameable group surface. When the active chat thread is a
  // GROUP (>=2 crew), the panel is a ROOM, not the host agent's profile — so
  // its identity is the group title (Teams-style, via chatDisplayName) and a
  // neutral dot, and the agent-scoped tabs (work/profile/health/memory/
  // self_image) are meaningless and collapse to Chat-only. The group lives in
  // the chat tab; GroupChatHeader (inside ProfileChatTab) still owns the
  // participant strip + rename + meeting controls. A 1:1 is byte-identical.
  const groupTitle = activeGroupThread ? chatDisplayName(activeGroupThread, agents) : '';

  // BF-017: Filter tabs — non-crew agents don't get Chat tab.
  // AD-965: a group surface is Chat-only (the other tabs are agent-scoped).
  const lessonsVisible = isCrew && !isGroupSurface && !!agentId
    && lessonsEnabled && lessonsAgents.some(lessonAgent => lessonAgent.agent_id === agentId);
  const visibleTabs = (isGroupSurface
    ? TAB_LABELS.filter(t => t.key === 'chat')
    : isCrew
      ? TAB_LABELS
      : TAB_LABELS.filter(t => t.key !== 'chat' && t.key !== 'memory' && t.key !== 'self_image' && t.key !== 'service'))
    .filter(t => t.key !== 'lessons' || lessonsVisible);

  // If current tab is hidden for non-crew, switch to profile
  const effectiveTab = visibleTabs.some(t => t.key === activeTab) ? activeTab : (isGroupSurface ? 'chat' : 'profile');

  return (
    <div
      ref={roomRef}
      role="region"
      aria-labelledby={roomHeadingId}
      onKeyDown={roomLifecycle.onKeyDown}
      onFocus={roomLifecycle.onFocus}
      style={{
        position: 'fixed',
        left,
        top,
        width,
        height,
        boxSizing: 'border-box',
        background: 'rgba(10, 10, 18, 0.92)',
        backdropFilter: 'blur(16px)',
        WebkitBackdropFilter: 'blur(16px)',
        border: '1px solid rgba(240, 176, 96, 0.2)',
        borderRadius: 12,
        zIndex: z.room,
        display: 'flex',
        flexDirection: 'column',
        fontFamily: "'JetBrains Mono', monospace",
        color: '#e0dcd4',
        overflow: 'hidden',
        boxShadow: '0 8px 32px rgba(0,0,0,0.5)',
      }}
    >
      {/* Title bar — draggable */}
      <div
        onMouseDown={onMouseDown}
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          flexShrink: 0,
          gap: 8,
          minWidth: 0,
          padding: '10px 14px',
          borderBottom: '1px solid rgba(255,255,255,0.06)',
          cursor: isDragging ? 'grabbing' : 'grab',
          userSelect: 'none',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', flex: '1 1 120px', minWidth: 0, maxHeight: '3em', overflowY: 'auto', overflowWrap: 'anywhere', gap: 8 }}>
          <div style={{
            width: 8, height: 8, borderRadius: '50%',
            background: isGroupSurface ? '#8888a0' : deptColor,
          }} />
          {isGroupSurface ? (
            // AD-965: the room's own identity — the group title, not the host
            // agent. The participant cluster + rename live in GroupChatHeader
            // (inside the chat tab below).
            <h2
              ref={roomHeadingRef} id={roomHeadingId} tabIndex={-1} data-hxi-focus=""
              data-testid="group-surface-title" style={{ margin: 0, fontWeight: 600, fontSize: 14 }}
            >
              {groupTitle}
            </h2>
          ) : (
            <>
              <h2
                ref={roomHeadingRef} id={roomHeadingId} tabIndex={-1} data-hxi-focus=""
                style={{ margin: 0, fontWeight: 600, fontSize: 14 }}
              >
                {displayName}
              </h2>
              {callsign && agent.displayName && (
                <span style={{ color: '#8888a0', fontSize: 12 }}>
                  ({agent.displayName})
                </span>
              )}
            </>
          )}
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', flexShrink: 0, marginLeft: 'auto', gap: 6 }}>
          {roomLink && (
            <IconButton
              label="Copy link to this room"
              title="Copy link"
              onClick={() => { void copyRoomLink(); }}
              style={{ color: '#8888a0', cursor: 'pointer', padding: '0 4px' }}
            >
              <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <rect x="1.5" y="5.5" width="7" height="5" rx="2.5" />
                <rect x="7.5" y="5.5" width="7" height="5" rx="2.5" />
              </svg>
            </IconButton>
          )}
          {/* AD-721d: Design avatar (crew only, gated on avatars.enabled). */}
          {isCrew && avatarsEnabled && agentId && (
            <button
              data-testid="design-avatar-btn"
              onClick={async () => {
                if (designInFlight || !agentId) return;
                setDesignInFlight(true);
                setDesignError(null);
                try {
                  const r = await fetch(`/api/agent/${agentId}/appearance/propose`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ captain_note: '' }),
                  });
                  if (!r.ok) {
                    setDesignError(`Proposal rejected (HTTP ${r.status})`);
                    return;
                  }
                  const data = await r.json();
                  if (data && data.dsl) {
                    setProposedDsl(data.dsl as AvatarDSLDict);
                    setPreviousDsl(null);
                    setProposalIteration(Number(data.proposal_iteration ?? 1));
                    setProposalMaxIterations(Number(data.max_iterations ?? 3));
                    setAvatarOpen(true);
                  }
                } catch (e: any) {
                  setDesignError(String(e?.message || e));
                } finally {
                  setDesignInFlight(false);
                }
              }}
              aria-label="Design avatar"
              title={designError || (designInFlight ? 'Designing...' : 'Design avatar')}
              disabled={designInFlight}
              style={{
                background: 'none', border: 'none',
                color: designInFlight ? '#666680' : '#8888a0',
                cursor: designInFlight ? 'wait' : 'pointer',
                padding: '0 4px',
                filter: designInFlight ? 'none' : 'drop-shadow(0 0 0 transparent)',
              }}
              onMouseEnter={(e) => {
                if (!designInFlight) {
                  e.currentTarget.style.color = '#f0b060';
                  e.currentTarget.style.filter = 'drop-shadow(0 0 4px rgba(240,176,96,0.6))';
                }
              }}
              onMouseLeave={(e) => {
                if (!designInFlight) {
                  e.currentTarget.style.color = '#8888a0';
                  e.currentTarget.style.filter = 'drop-shadow(0 0 0 transparent)';
                }
              }}
            >
              {/* HXI Design Principle #3: stroke-based SVG, no emoji. */}
              <svg width="14" height="14" viewBox="0 0 16 16" fill="none"
                   stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"
                   strokeLinejoin="round">
                <path d="M3 13l2-1 6.5-6.5a1.4 1.4 0 0 0-2-2L3 10v3z" />
                <path d="M10 4l2 2" />
              </svg>
            </button>
          )}
          {/* AD-721h: Upload VRM (crew only, gated on avatars.enabled). */}
          {isCrew && avatarsEnabled && agentId && (
            <>
              <input
                ref={vrmFileInputRef}
                type="file"
                accept=".vrm,application/octet-stream,model/gltf-binary"
                data-testid="upload-vrm-input"
                style={{ display: 'none' }}
                onChange={async (e) => {
                  const f = e.target.files?.[0];
                  e.target.value = '';
                  if (!f || vrmUploadInFlight) return;
                  setVrmUploadInFlight(true);
                  setVrmUploadError(null);
                  try {
                    const fd = new FormData();
                    fd.append('file', f);
                    const r = await fetch(
                      `/api/agent/${agentId}/appearance/vrm`,
                      { method: 'POST', body: fd },
                    );
                    if (!r.ok) {
                      let reason = `HTTP ${r.status}`;
                      try {
                        const body = await r.json();
                        if (body?.detail?.reason) reason = body.detail.reason;
                      } catch { /* swallow */ }
                      setVrmUploadError(reason);
                      return;
                    }
                    // Refresh profile so the new vrm_url is picked up.
                    refreshProfile();
                  } catch (err: any) {
                    setVrmUploadError(String(err?.message || err));
                  } finally {
                    setVrmUploadInFlight(false);
                  }
                }}
              />
              <button
                data-testid="upload-vrm-btn"
                onClick={() => { if (!vrmUploadInFlight) vrmFileInputRef.current?.click(); }}
                aria-label="Upload VRM"
                aria-disabled={vrmUploadInFlight}
                disabled={vrmUploadInFlight}
                title={vrmUploadError
                  ? `Upload failed: ${vrmUploadError}`
                  : (vrmUploadInFlight ? 'Uploading…' : 'Upload VRM')}
                style={{
                  background: 'none', border: 'none',
                  color: vrmUploadInFlight ? '#666680' : '#8888a0',
                  cursor: vrmUploadInFlight ? 'wait' : 'pointer',
                  padding: '0 4px',
                }}
                onMouseEnter={(e) => {
                  if (!vrmUploadInFlight) e.currentTarget.style.color = '#f0b060';
                }}
                onMouseLeave={(e) => {
                  if (!vrmUploadInFlight) e.currentTarget.style.color = '#8888a0';
                }}
              >
                {/* Upload glyph — stroke-based, no emoji. */}
                <svg width="14" height="14" viewBox="0 0 16 16" fill="none"
                     stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"
                     strokeLinejoin="round">
                  <path d="M8 11V3" />
                  <path d="M4 7l4-4 4 4" />
                  <path d="M2 13h12" />
                </svg>
              </button>
            </>
          )}
          {/* AD-721: Show avatar (crew only, gated on avatars.enabled). */}
          {isCrew && avatarsEnabled && (
            <button
              onClick={() => setAvatarOpen(v => !v)}
              aria-label={avatarOpen ? 'Hide avatar' : 'Show avatar'}
              title={avatarOpen ? 'Hide avatar' : 'Show avatar'}
              style={{
                background: 'none', border: 'none',
                color: avatarOpen ? '#f0b060' : '#8888a0',
                cursor: 'pointer', padding: '0 4px',
              }}
            >
              <svg width="14" height="14" viewBox="0 0 16 16" fill="none"
                   stroke="currentColor" strokeWidth="1.5" strokeLinecap="round">
                <circle cx="8" cy="6" r="3" />
                <path d="M3 14c0-2.5 2.2-4.5 5-4.5s5 2 5 4.5" />
              </svg>
            </button>
          )}
          {/* AD-982a: ambient vision toggle (crew only). Grants/revokes the
              agent's permanent access to the perception camera/screen stream;
              persists across restart (data-dir override). Eye glyph = on,
              eye-off = off. */}
          {isCrew && (
            <>
            <button
              onClick={() => { void toggleVision(); }}
              disabled={!visionKnown || visionBusy}
              aria-label={!visionKnown ? 'Ambient vision state unknown' : profileData?.visionCapable ? 'Disable ambient vision' : 'Enable ambient vision'}
              title={visionBusy ? 'Verifying ambient vision state' : !visionKnown ? 'Ambient vision state unknown. Refresh status.' : profileData?.visionCapable
                ? 'Ambient vision ON — click to revoke camera/screen access'
                : 'Ambient vision OFF — click to grant camera/screen access'}
              data-testid="vision-toggle"
              style={{
                background: 'none', border: 'none',
                color: visionKnown && profileData?.visionCapable ? '#f0b060' : '#8888a0',
                cursor: visionKnown ? 'pointer' : 'default', padding: '0 4px',
              }}
            >
              {!visionKnown ? (
                <svg width="14" height="14" viewBox="0 0 16 16" fill="none"
                     stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                  <circle cx="8" cy="8" r="5.5" />
                  <path d="M6.5 6.2a1.5 1.5 0 0 1 3 0c0 1.3-1.5 1.3-1.5 2.6M8 11h.01" />
                </svg>
              ) : profileData?.visionCapable ? (
                <svg width="14" height="14" viewBox="0 0 16 16" fill="none"
                     stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M1 8s2.5-5 7-5 7 5 7 5-2.5 5-7 5-7-5-7-5z" />
                  <circle cx="8" cy="8" r="2" />
                </svg>
              ) : (
                <svg width="14" height="14" viewBox="0 0 16 16" fill="none"
                     stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M1 8s2.5-5 7-5c1 0 1.9.25 2.7.64M14.5 9.5c.3-.5.5-1 .5-1.5 0 0-2.5-5-7-5" opacity="0.6" />
                  <path d="M6.5 6.6a2 2 0 002.9 2.8" />
                  <path d="M2 2l12 12" />
                </svg>
              )}
            </button>
            {(!visionKnown || visionError) && (
              <button aria-label="Refresh ambient vision state" title="Refresh ambient vision state"
                disabled={visionBusy} onClick={() => { if (!visionPending.current) void reconcileVision(null); }}
                style={{ background: 'none', border: 'none', color: '#8888a0', cursor: visionBusy ? 'default' : 'pointer', padding: '0 4px' }}>
                <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M13 6a5 5 0 1 0 0 4M13 2v4H9" />
                </svg>
              </button>
            )}
            </>
          )}
          <IconButton
            label="Minimize profile"
            onClick={() => useStore.getState().minimizeAgentProfile()}
            style={{
              color: '#8888a0', textAlign: 'center',
              fontSize: 16, cursor: 'pointer', padding: '0 4px',
              lineHeight: 1,
            }}
            title="Minimize"
          >
            &#x2013;
          </IconButton>
          <IconButton
            label="Close profile"
            onClick={() => useStore.getState().closeAgentProfile()}
            style={{
              color: '#8888a0', textAlign: 'center',
              fontSize: 16, cursor: 'pointer', padding: '0 4px',
              lineHeight: 1,
            }}
            title="Close"
          >
            &#x2715;
          </IconButton>
        </div>
      </div>

      {linkShown && linkState && (
        <div style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: 8, padding: '6px 14px', fontSize: 11, color: '#a0a0b8' }}>
          {linkState.kind === 'copied' ? (
            <span role="status">Link copied</span>
          ) : (
            <>
              <input
                ref={linkFieldRef} readOnly aria-label="Room link" value={linkState.url}
                style={{ flex: '1 1 160px', minWidth: 0, font: 'inherit', color: '#a0a0b8', background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.12)', borderRadius: 4, padding: '2px 6px' }}
              />
              <span>Press Ctrl+C to copy</span>
              <IconButton
                label="Dismiss room link"
                onClick={() => setLinkState(null)}
                style={{ color: '#8888a0', cursor: 'pointer', padding: '0 4px', fontSize: 12, lineHeight: 1 }}
              >
                &#x2715;
              </IconButton>
            </>
          )}
        </div>
      )}

      {/* Tab bar */}
      {visionError && <div role="alert" style={{ padding: '6px 14px', fontSize: 11, color: '#f0b060', overflowWrap: 'anywhere' }}>{visionError}</div>}
      <div style={{
        display: 'flex',
        flexWrap: 'wrap',
        flexShrink: 0,
        borderBottom: '1px solid rgba(255,255,255,0.06)',
      }}>
        {visibleTabs.map(({ key, label }) => (
          <Button
            key={key}
            onClick={() => {
              useStore.getState().setNotificationNavigation(null);
              setActiveTab(key);
              if ((key === 'profile' || key === 'health')
                && (effectiveTab === 'profile' || effectiveTab === 'health' || avatarOpen && avatarsEnabled)) refreshProfile();
            }}
            style={{
              flex: '1 0 52px',
              minWidth: 0,
              overflowWrap: 'anywhere',
              background: 'none',
              border: 'none',
              borderBottom: effectiveTab === key ? '2px solid #f0b060' : '2px solid transparent',
              color: effectiveTab === key ? '#f0b060' : '#8888a0',
              fontSize: 12,
              fontFamily: "'JetBrains Mono', monospace",
              padding: '8px 0',
              textAlign: 'center',
              cursor: 'pointer',
              transition: 'color 0.15s, border-color 0.15s',
            }}
          >
            {label}
          </Button>
        ))}
      </div>

      {(effectiveTab === 'profile' || effectiveTab === 'health') && (
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '6px 14px', fontSize: 10, color: '#a0a0b8' }}>
          <span role="status" style={{ flex: 1, minWidth: 0, overflowWrap: 'anywhere' }}>{profileResource.message}</span>
          <button onClick={refreshProfile} title="Refresh profile" aria-label="Refresh profile"
            style={{ background: 'none', border: 'none', color: '#f0b060', cursor: 'pointer', width: 24, height: 24, flexShrink: 0 }}>
            <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
              <path d="M13 6a5 5 0 1 0 0 4M13 2v4H9" />
            </svg>
          </button>
        </div>
      )}

      {/* Tab content */}
      <div style={{ flex: 1, minHeight: 0, overflow: 'hidden' }}>
        {effectiveTab === 'chat' && isCrew && (
          <div style={{ display: 'flex', height: '100%', minHeight: 0 }}>
            {/* AD-1074a: chat + the Output/Workspace drawer side by side (the
                Cowork experience) - mirrors CompactApp's
                [ProfileChatTab | ArtifactDrawer] row. The drawer is
                self-contained (thread artifacts, collapsible rail). */}
            <div style={{ flex: '1 1 auto', minWidth: 0, minHeight: 0, display: 'flex', flexDirection: 'column' }}>
              <ProfileChatTab agentId={agentId} onArtifactOpen={handleArtifactOpen} composerRef={setComposerEl} composerInputRef={composerInputRef} />
            </div>
            {!isWorkspaceFilesRoom && <ArtifactDrawer
              threadId={artifactThreadId ?? null}
              conversationKey={artifactOwner}
              openRequest={pendingArtifactOpen}
              onOpenConsumed={handleArtifactOpenConsumed}
            />}
          </div>
        )}
        {effectiveTab === 'work' && <ProfileWorkTab agentId={agentId} />}
        {effectiveTab === 'profile' && profileData && <ProfileInfoTab key={agentId} profileData={profileData} agent={agent} />}
        {effectiveTab === 'service' && isCrew && <ProfileServiceTab agentId={agentId} />}
        {effectiveTab === 'health' && <ProfileHealthTab profileData={profileData} agent={agent} onRefresh={refreshProfile} />}
        {effectiveTab === 'memory' && <ProfileMemoryTab key={agentId} agentId={agentId} subjectId={profileData?.sovereignId || profileData?.memoryCountMetadata?.subjectId || undefined} />}
        {/* BF-1220 (#2034): the tab and its divergence history do not check whose answer they hold. The key gives each
            crew member a new tab, so the earlier one's values, history and error line go with him. */}
        {effectiveTab === 'self_image' && isCrew && (
          <SelfImageTab key={agentId} agentId={agentId} isActive={effectiveTab === 'self_image'} />
        )}
        {effectiveTab === 'lessons' && lessonsVisible && (
          <ProfileLessonsTab key={agentId} agentId={agentId} threadId={artifactThreadId ?? null} callsign={callsign} />
        )}
      </div>
      {/* AD-721: 3D avatar popout. */}
      {avatarOpen && isCrew && avatarsEnabled && (
        <CrewAvatarPopout
          agentId={agentId}
          appearance={profileData?.appearance ?? null}
          departmentColor={deptColor}
          agentSignals={deriveAgentSignals(agentId, useStore.getState() as any)}
          keepClear={readComposerRect}
          onClose={() => {
            setAvatarOpen(false);
            setProposedDsl(null);
            setPreviousDsl(null);
            setPreviewVrmUrl(null);
            setPreviewError(null);
          }}
          proposedDsl={proposedDsl}
          previousDsl={previousDsl}
          iteration={proposalIteration}
          maxIterations={proposalMaxIterations}
          onRequestRevision={async (note) => {
            if (!agentId) return;
            try {
              const r = await fetch(`/api/agent/${agentId}/appearance/propose`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                  captain_note: note,
                  previous_dsl: proposedDsl,
                }),
              });
              if (!r.ok) {
                setDesignError(`Revision rejected (HTTP ${r.status})`);
                return;
              }
              const data = await r.json();
              if (data && data.dsl) {
                setPreviousDsl(proposedDsl);
                setProposedDsl(data.dsl as AvatarDSLDict);
                setProposalIteration(Number(data.proposal_iteration ?? proposalIteration + 1));
                setProposalMaxIterations(Number(data.max_iterations ?? proposalMaxIterations));
              }
            } catch (e: any) {
              setDesignError(String(e?.message || e));
            }
          }}
          onApproveDsl={async (dsl) => {
            const r = await fetch(`/api/agent/${agentId}/appearance`, {
              method: 'PUT',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ dsl }),
            });
            if (r.ok) {
              setProposedDsl(null);
              setPreviousDsl(null);
              setProposalIteration(1);
              setPreviewVrmUrl(null);
              setPreviewError(null);
              // Refresh profile so any cached vrm_url is picked up.
              refreshProfile();
            }
          }}
          onRejectDsl={() => {
            // AD-721d-1: best-effort server-side history clear; UI does not block on this.
            if (agentId) {
              fetch(`/api/agent/${agentId}/appearance/proposal-history`, { method: 'DELETE' })
                .catch(() => { /* swallow — Tier-1 (UX cleanup, no user impact) */ });
            }
            setProposedDsl(null);
            setPreviousDsl(null);
            setProposalIteration(1);
            setPreviewVrmUrl(null);
            setPreviewError(null);
          }}
          previewVrmUrl={previewVrmUrl}
          previewInFlight={previewInFlight}
          previewError={previewError}
          onRenderPreview={async () => {
            if (!agentId || !proposedDsl || previewInFlight) return;
            setPreviewInFlight(true);
            setPreviewError(null);
            try {
              const r = await fetch(`/api/agent/${agentId}/appearance/preview`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ dsl: proposedDsl }),
              });
              if (!r.ok) {
                let detail = `HTTP ${r.status}`;
                try {
                  const body = await r.json();
                  if (body?.detail?.reason) detail = body.detail.reason;
                } catch { /* swallow — best-effort */ }
                setPreviewError(detail);
                return;
              }
              const data = await r.json();
              if (data && data.attachment_id) {
                setPreviewVrmUrl(`/api/chat/attachments/${data.attachment_id}`);
              }
            } catch (e: any) {
              setPreviewError(String(e?.message || e));
            } finally {
              setPreviewInFlight(false);
            }
          }}
        />
      )}
      {/* Resize handle (bottom-right corner). */}
      <div
        onMouseDown={onResizeMouseDown}
        aria-label="Resize panel"
        title="Drag to resize"
        style={{
          position: 'absolute',
          right: 0,
          bottom: 0,
          width: 18,
          height: 18,
          cursor: 'nwse-resize',
          zIndex: 50,
        }}
      >
        <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="#8888a0"
             strokeWidth="1.25" strokeLinecap="round">
          <line x1="5" y1="14" x2="14" y2="5" />
          <line x1="9" y1="14" x2="14" y2="9" />
        </svg>
      </div>
    </div>
  );
}
