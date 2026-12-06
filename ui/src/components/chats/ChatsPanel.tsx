/**
 * AD-931: the unified CHATS surface — one Teams/Slack-style home listing BOTH
 * 1:1 and group conversations, with a prominent "+ New chat" picker.
 *
 * Repurposes the AD-919 `GroupChatListPanel` (a visibility + Join surface for
 * *group* chats only): it now uses the `isChat` filter (1:1 + group, excluding
 * AD-925 task rooms), renders a single-avatar row for 1:1s (no Join), keeps the
 * AD-919 multi-avatar + agent-created badge + Join treatment for groups, and
 * mounts `NewChatModal` for the create flow. The pure helpers moved to
 * `./chatFilters` so the panel and its test share one source of truth.
 *
 * Decision A (AD-931): repurpose + rename — `LeftRail.tsx` stays the forward
 * marker AD-719b-parent-wire (untouched). Decision B: GET /api/threads already
 * returns 1:1 default threads (`get_or_create_default_for_agent`), so this is
 * frontend-only, no backend change.
 *
 * Per HXI Design Principle #3: inline SVG glyphs only (stroke-based, no emoji);
 * amber `#f0b060`, dim `#666680`. Per HXI Design Principle #9: agent-created
 * chats the Captain has not yet joined float to the top (alert-driven ordering).
 */
import { useEffect, useState, useRef, useCallback, type ReactElement } from 'react';
import { liveReadFence } from '../../store/liveReadFence';
import { useStore, type AD791aChatThreadView } from '../../store/useStore';
import { navigate } from '../../navigation/navigate';
import type { Agent } from '../../store/types';
import { AgentAvatarBadge } from '../AgentAvatarBadge';
import { UserPlus, Close } from '../icons/Glyphs';
import { navFocusTarget } from '../shell/navAnchors';
import { listThreads, addParticipant, getThread, repairRoomSummaries } from '../sidebar/threadApi';
import { useOverlayLifecycle } from '../ui/overlay';
import { NewChatModal } from './NewChatModal';
import { subscribeThreadCreated } from './createdThreads';
import {
  CAPTAIN_PARTICIPANT_ID,
  COLOR_ACTIVE,
  COLOR_INACTIVE,
  chatDisplayName,
  crewParticipantIds,
  isAgentCreated,
  isCollabRoom,
  isTaskRoom,
  isGroupChat,
  captainJoined,
  hostAgentId,
} from './chatFilters';

// `department` is a cast on the base Agent (IntentSurface precedent), not a
// declared field — read it defensively for the avatar color.
function deptOf(agent: Agent | undefined): string {
  return (agent as (Agent & { department?: string }) | undefined)?.department ?? '';
}

// AD-1088: compact relative time for room rows (no date/time was visible).
function fmtAgo(tsSeconds: number | undefined): string {
  if (!tsSeconds) return '';
  const s = Math.max(0, Math.floor(Date.now() / 1000 - tsSeconds));
  if (s < 60) return 'now';
  if (s < 3600) return `${Math.floor(s / 60)}m`;
  if (s < 86400) return `${Math.floor(s / 3600)}h`;
  if (s < 604800) return `${Math.floor(s / 86400)}d`;
  return new Date(tsSeconds * 1000).toLocaleDateString();
}

function fmtSessionVerifiedAt(tsSeconds: number): string {
  if (tsSeconds === 0) return '1970-01-01';
  return fmtAgo(tsSeconds);
}

// Local inline header glyph (LeftRail GlyphAgents precedent — keeps Glyphs.tsx
// and its export-count test untouched). Stroke-based, no fill, no emoji.
function GlyphGroup({ color }: { color: string }) {
  return (
    <svg
      width="16" height="16" viewBox="0 0 16 16" fill="none" stroke={color}
      strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"
    >
      <circle cx="6" cy="6" r="2.2" />
      <path d="M2 13c0-2.2 1.8-3.8 4-3.8s4 1.6 4 3.8" />
      <path d="M11 5.2a2 2 0 0 1 0 3.6" />
      <path d="M11.5 9.4c1.8 0 3 1.4 3 3.2" />
    </svg>
  );
}

export default function ChatsPanel(): ReactElement | null {
  const open = useStore((s) => s.chatsOpen);
  const close = useStore((s) => s.closeChats);
  const agents = useStore((s) => s.agents);
  // AD-938: hydrate the opened thread into chatThreads so GroupChatHeader /
  // MeetingView / the meetingActive selector (all read chatThreads.get(id))
  // resolve, and the thread-keyed transcript can load on open.
  const setChatThread = useStore((s) => s.setChatThread);
  const hydrateRoomSummaries = useStore((s) => s.hydrateRoomSummaries);
  const liveRepairEpoch = useStore((s) => s.liveRepairEpoch);
  const roomSummariesByThread = useStore((s) => s.roomSummariesByThread);
  // AD-971: the live chatThreads store. A participant added from the
  // GroupChatHeader writes the updated thread here (setChatThread) and bumps
  // last_active_at, but ChatsPanel keeps its own listThreads() snapshot. Reading
  // the store lets a row reflect a live add (the "chats form did not update" bug)
  // by preferring whichever version is fresher (see the merge in `chats`).
  const storeChatThreads = useStore((s) => s.chatThreads);
  // AD-940: the panel's drag position + setter (GamePanel / profilePanelPos
  // pattern). Lets the Captain move CHATS out of the way of an open chat window.
  const pos = useStore((s) => s.chatsPanelPos);
  const setPos = useStore((s) => s.setChatsPanelPos);

  const [threads, setThreads] = useState<AD791aChatThreadView[]>([]);
  const [newChatOpen, setNewChatOpen] = useState(false);
  const newChatButtonRef = useRef<HTMLButtonElement>(null);
  // AD-1308 S3a (S3a-D1): the one overlay lifecycle. The root takes focus on open, Escape from inside closes, focus goes back to the opener or the band.
  const rootRef = useRef<HTMLDivElement>(null);
  const lifecycle = useOverlayLifecycle({
    open,
    onClose: close,
    containerRef: rootRef,
    fallbackFocus: () => navFocusTarget('conversations'),
  });
  // AD-1088: room list controls — search + sort (recent | name).
  const [query, setQuery] = useState('');
  const [sort, setSort] = useState<'recent' | 'name'>('recent');
  // AD-1090: status filter chips.
  const [filter, setFilter] = useState<'all' | 'needs' | 'rooms' | 'dms'>('all');
  const [dateFilter, setDateFilter] = useState<'any' | 'today' | 'week' | 'month'>('any');
  const summaries = Object.fromEntries(roomSummariesByThread);
  const summaryRequestRef = useRef(0);
  const summaryInFlightRef = useRef(false);
  const summaryPendingRef = useRef(false);
  // AD-1093: resizable panel (width + height), persisted.
  const [size, setSize] = useState<{ w: number; h: number }>(() => {
    try {
      const s = JSON.parse(localStorage.getItem('probos.chatsPanel.size') || '');
      if (Number.isFinite(s?.w) && Number.isFinite(s?.h) && s.w >= 320 && s.h >= 360) {
        return { w: s.w, h: s.h };
      }
    } catch { /* default */ }
    return { w: 440, h: 600 };
  });
  const [viewport, setViewport] = useState(() => ({ w: window.innerWidth, h: window.innerHeight }));
  useEffect(() => {
    const measure = (): void => setViewport({ w: window.innerWidth, h: window.innerHeight });
    window.addEventListener('resize', measure);
    return () => window.removeEventListener('resize', measure);
  }, []);
  const renderedSize = {
    w: Math.min(size.w, Math.max(1, viewport.w - 16)),
    h: Math.min(size.h, Math.max(1, viewport.h - 16)),
  };
  const renderedPos = {
    x: Math.min(Math.max(8, Number.isFinite(pos.x) ? pos.x : 60), Math.max(8, viewport.w - renderedSize.w - 8)),
    y: Math.min(Math.max(8, Number.isFinite(pos.y) ? pos.y : 60), Math.max(8, viewport.h - renderedSize.h - 8)),
  };
  const resizeRef = useRef<{ x: number; y: number; w: number; h: number } | null>(null);
  const startResize = useCallback((e: React.MouseEvent) => {
    e.preventDefault(); e.stopPropagation();
    resizeRef.current = { x: e.clientX, y: e.clientY, w: renderedSize.w, h: renderedSize.h };
    const move = (ev: MouseEvent) => {
      if (!resizeRef.current) return;
      const maxWidth = Math.max(1, Math.min(900, window.innerWidth - renderedPos.x - 8));
      const maxHeight = Math.max(1, window.innerHeight - renderedPos.y - 8);
      const w = Math.min(maxWidth, Math.max(Math.min(320, maxWidth), resizeRef.current.w + (ev.clientX - resizeRef.current.x)));
      const h = Math.min(maxHeight, Math.max(Math.min(360, maxHeight), resizeRef.current.h + (ev.clientY - resizeRef.current.y)));
      setSize({ w, h });
    };
    const up = () => {
      window.removeEventListener('mousemove', move);
      window.removeEventListener('mouseup', up);
    };
    window.addEventListener('mousemove', move);
    window.addEventListener('mouseup', up);
  }, [renderedSize.w, renderedSize.h, renderedPos.x, renderedPos.y]);
  useEffect(() => {
    try { localStorage.setItem('probos.chatsPanel.size', JSON.stringify(size)); } catch { /* best-effort */ }
  }, [size]);

  const refreshSummaries = useCallback(async () => {
    if (!useStore.getState().chatsOpen) return;
    if (summaryInFlightRef.current) {
      summaryPendingRef.current = true;
      return;
    }
    summaryInFlightRef.current = true;
    const requestId = ++summaryRequestRef.current;
    const authority = useStore.getState();
    /* BF-723 (absorbing #1161): capture the AUTHORITY this refresh runs under,
     * and only that. ``liveGeneration`` identifies the stream whose state the
     * server is serving; if it changes mid-fetch the result describes a world
     * this client no longer trusts, and a snapshot will bump
     * ``liveRepairEpoch`` to refetch.
     *
     * ``liveSequence`` used to be captured here too and compared afterwards.
     * That was a liveness bug, not a safety property — the same one BF-720
     * removed from ProfileChatTab. Within one generation a sequence advance
     * means only that another frame arrived, and one always does at the moment
     * a work item finishes, which is exactly when a room's outputs/steps
     * counters change and this refresh is worth doing. Ordering between two
     * refreshes is already enforced by ``summaryRequestRef`` and
     * ``summaryInFlightRef``, which coalesce rather than race. */
    const generation = authority.liveGeneration;
    try {
      // Issue #1375: a room the stream writes after this stamp keeps its live summary.
      const issuedAt = useStore.getState().beginLiveRead();
      const outcome = await repairRoomSummaries();
      const current = useStore.getState();
      if (
        requestId !== summaryRequestRef.current
        || !current.chatsOpen
        || current.liveGeneration !== generation
      ) return;
      if (outcome.kind === 'success') {
        const refused = Object.keys(outcome.summaries)
          .filter(threadId => !liveReadFence.accepts(`room:${threadId}`, issuedAt));
        hydrateRoomSummaries(outcome.summaries, issuedAt);
        // Issue #1375: a refused room the bounded live map no longer holds is read again rather than left blank.
        const held = useStore.getState().roomSummariesByThread;
        if (refused.some(threadId => !held.has(threadId))) summaryPendingRef.current = true;
      }
    } finally {
      summaryInFlightRef.current = false;
      if (summaryPendingRef.current && useStore.getState().chatsOpen) {
        summaryPendingRef.current = false;
        queueMicrotask(() => { void refreshSummaries(); });
      }
    }
  }, [hydrateRoomSummaries]);

  // Fetch on open. The wrapper already honest-degrades to [] (Tier-2), so no
  // try/catch needed here. The `active` guard avoids a setState after unmount.
  useEffect(() => {
    if (!open) return;
    let active = true;
    void listThreads({ includeArchived: false }).then((list) => {
      if (active) setThreads(list);
    });
    void refreshSummaries();
    return () => {
      active = false;
      summaryRequestRef.current += 1;
      summaryPendingRef.current = false;
    };
  }, [open, refreshSummaries]);

  // A room created from any New chat mount joins the open snapshot; a closed list refetches when it next opens.
  useEffect(() => {
    if (!open) return;
    return subscribeThreadCreated((t) => setThreads((prev) => (prev.some((p) => p.id === t.id) ? prev : [t, ...prev])));
  }, [open]);

  useEffect(() => {
    if (open && liveRepairEpoch > 0) void refreshSummaries();
  }, [liveRepairEpoch, open, refreshSummaries]);

  // AD-940: header drag (GamePanel.startDrag pattern) — capture the offset on
  // mousedown, track window mousemove, and tear the listeners down on mouseup.
  // The New-chat / Close controls stopPropagation so a click never starts a drag.
  const dragRef = useRef<{ startX: number; startY: number; origX: number; origY: number } | null>(null);
  const onHeaderMouseDown = useCallback((e: React.MouseEvent) => {
    dragRef.current = { startX: e.clientX, startY: e.clientY, origX: renderedPos.x, origY: renderedPos.y };
    const onMove = (ev: MouseEvent) => {
      if (!dragRef.current) return;
      setPos({
        x: Math.min(Math.max(8, dragRef.current.origX + (ev.clientX - dragRef.current.startX)), Math.max(8, window.innerWidth - renderedSize.w - 8)),
        y: Math.min(Math.max(8, dragRef.current.origY + (ev.clientY - dragRef.current.startY)), Math.max(8, window.innerHeight - renderedSize.h - 8)),
      });
    };
    const onUp = () => {
      dragRef.current = null;
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
    };
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
  }, [renderedPos.x, renderedPos.y, renderedSize.w, renderedSize.h, setPos]);

  if (!open) return null;

  // 1:1 + group chats (task rooms excluded), with un-joined agent-created chats
  // floated to the top (HXI #9), stable secondary order by recency.
  // AD-971: prefer whichever thread version is fresher (greater last_active_at)
  // between the listThreads() snapshot and the live chatThreads store, so a
  // participant added from the open chat's header reflects in the row instead of
  // staying stale. Strict `>` keeps the canonical fetch winning on ties.
  const chats = threads
    .map((t) => {
      const s = storeChatThreads.get(t.id);
      return s && (s.last_active_at ?? 0) > (t.last_active_at ?? 0) ? s : t;
    })
    .filter((t) => isCollabRoom(t, agents))
    .filter((t) => {
      const q = query.trim().toLowerCase();
      const summary = summaries[t.id];
      const title = summary && 'session' in summary
        ? summary.session.goal
        : chatDisplayName(t, agents);
      return !q || title.toLowerCase().includes(q);
    })
    .filter((t) => {
      const summary = summaries[t.id];
      const blocked = !!(summary && 'session' in summary && summary.session.needs_attention);
      if (filter === 'needs') {
        return blocked || (isAgentCreated(t) && !captainJoined(t));
      }
      if (filter === 'rooms') return isTaskRoom(t) || isGroupChat(t, agents);
      if (filter === 'dms') return !isTaskRoom(t) && !isGroupChat(t, agents);
      return true;
    })
    .filter((t) => {
      if (dateFilter === 'any') return true;
      const ageS = Date.now() / 1000 - (t.last_active_at ?? 0);
      if (dateFilter === 'today') return ageS < 86400;
      if (dateFilter === 'week') return ageS < 604800;
      return ageS < 2592000; // month
    })
    .sort((a, b) => {
      const aSummary = summaries[a.id];
      const bSummary = summaries[b.id];
      const aBlocked = !!(aSummary && 'session' in aSummary && aSummary.session.needs_attention);
      const bBlocked = !!(bSummary && 'session' in bSummary && bSummary.session.needs_attention);
      const aPriority = aBlocked ? 2 : isAgentCreated(a) && !captainJoined(a) ? 1 : 0;
      const bPriority = bBlocked ? 2 : isAgentCreated(b) && !captainJoined(b) ? 1 : 0;
      if (aPriority !== bPriority) return bPriority - aPriority;
      if (sort === 'name') {
        const aTitle = aSummary && 'session' in aSummary ? aSummary.session.goal : chatDisplayName(a, agents);
        const bTitle = bSummary && 'session' in bSummary ? bSummary.session.goal : chatDisplayName(b, agents);
        const nameOrder = aTitle.localeCompare(bTitle);
        if (nameOrder !== 0) return nameOrder;
      }
      return (b.last_active_at ?? 0) - (a.last_active_at ?? 0);
    });

  const roomBadge = (id: string) => {
    const s = summaries[id];
    if (!s || (s.steps_total === 0 && s.outputs === 0)) return null;
    return (
      <span data-testid={`room-badge-${id}`} style={{ fontSize: 9, color: COLOR_INACTIVE, marginRight: 6 }}>
        {s.steps_total > 0 ? `\u2713 ${s.steps_done}/${s.steps_total}` : ''}{s.steps_total > 0 && s.outputs > 0 ? ' \u00b7 ' : ''}{s.outputs > 0 ? `${s.outputs} out` : ''}
      </span>
    );
  };

  const sessionContext = (id: string) => {
    const summary = summaries[id];
    if (!summary || !('session' in summary)) return null;
    const session = summary.session;
    return (
      <div data-testid={`room-session-${id}`} style={{ minWidth: 0, marginBottom: 8, color: '#9a94a8', fontSize: 10, overflowWrap: 'anywhere', whiteSpace: 'normal' }}>
        <div>
          {session.state} · {session.progress.done}/{session.progress.total} done · {session.progress.active} remaining · {session.progress.failed} failed/cancelled
        </div>
        <div style={{ marginTop: 3 }}>
          Facilitator {session.facilitator_id} · Owners {session.owner_ids.join(', ')}
        </div>
        {session.last_result_summary ? <div style={{ marginTop: 3 }}>{session.last_result_summary}</div> : null}
        {session.result_artifact_id ? (
          <div style={{ marginTop: 3 }}>
            Result {session.result_artifact_id}{session.verified_at !== null ? ` · verified ${fmtSessionVerifiedAt(session.verified_at)}` : ''}
          </div>
        ) : null}
      </div>
    );
  };

  async function handleOpen(thread: AD791aChatThreadView): Promise<void> {
    // AD-917/AD-937: open-on-click is per-host (the chat renders in the first
    // crew participant's profile chat tab). AD-937 addresses it via the group
    // override (activeProfileThreadId) instead of binding it into the host's
    // single threadIdByAgent 1:1 slot — so opening a group never makes the
    // host's 1:1 unreachable.
    // AD-971: re-fetch the thread's CURRENT persisted state before hydrating.
    // Participants added from the GroupChatHeader are persisted on the backend
    // but the ChatsPanel list snapshot is stale; opening with that stale object
    // (the old setChatThread(thread)) CLOBBERED the freshly-added participants in
    // the store, so they vanished on reopen. Fetching fresh (authoritative, and
    // robust across a full page reload) fixes the data loss. Tier-2: a !ok/
    // network failure falls back to the passed thread (prior behavior).
    const fresh = (await getThread(thread.id)) ?? thread;
    if (fresh !== thread) {
      setThreads((prev) => prev.map((t) => (t.id === fresh.id ? fresh : t)));
    }
    const host = hostAgentId(fresh, agents);
    if (!host) return; // Tier-2 honest-degrade: agents not hydrated -> no-op
    // AD-938: hydrate the thread first so its header/participants/meeting flag
    // resolve and ProfileChatTab can load the real transcript for this thread.
    setChatThread(fresh);
    navigate({ kind: 'room', hostId: host, threadId: fresh.id });
    close();
  }

  async function handleJoin(thread: AD791aChatThreadView): Promise<void> {
    const updated = await addParticipant(thread.id, CAPTAIN_PARTICIPANT_ID);
    if (updated) {
      setThreads((prev) => prev.map((t) => (t.id === updated.id ? updated : t)));
    }
    void handleOpen(updated ?? thread);
  }

  return (
    <div
      data-testid="chats-panel"
      ref={rootRef}
      tabIndex={-1}
      onKeyDown={lifecycle.onKeyDown}
      onFocus={lifecycle.onFocus}
      style={{
        position: 'fixed',
        left: renderedPos.x,
        top: renderedPos.y,
        width: renderedSize.w,
        height: renderedSize.h,
        boxSizing: 'border-box',
        minWidth: 0,
        minHeight: 0,
        overflow: 'hidden',
        zIndex: 30,
        background: 'rgba(10, 10, 18, 0.95)',
        backdropFilter: 'blur(12px)',
        WebkitBackdropFilter: 'blur(12px)',
        border: '1px solid rgba(240, 176, 96, 0.25)',
        borderRadius: 8,
        // takes focus so the next Tab starts inside; the controls inside keep their own ring (S3a R4)
        outline: 'none',
        display: 'flex',
        flexDirection: 'column',
        fontFamily: "'JetBrains Mono', monospace",
        color: '#c0bab0',
      }}
    >
      {/* Header — AD-940 drag handle */}
      <div
        data-testid="chats-drag-handle"
        onMouseDown={onHeaderMouseDown}
        style={{
          display: 'flex',
          alignItems: 'center',
          flexWrap: 'wrap',
          flexShrink: 0,
          gap: 8,
          padding: '12px 14px',
          borderBottom: '1px solid rgba(240, 176, 96, 0.15)',
          cursor: 'move',
          userSelect: 'none',
        }}
      >
        <GlyphGroup color={COLOR_ACTIVE} />
        <span style={{ minWidth: 0, overflowWrap: 'anywhere', fontSize: 11, fontWeight: 700, letterSpacing: 1.5, color: COLOR_ACTIVE }}>
          CREW COLLABORATION
        </span>
        <span style={{ fontSize: 10, color: COLOR_INACTIVE }}>({chats.length})</span>
        <div style={{ flex: 1 }} />
        <button
          ref={newChatButtonRef}
          data-testid="new-chat-button"
          onClick={() => setNewChatOpen(true)}
          onMouseDown={(e) => e.stopPropagation()}
          aria-label="New chat"
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 4,
            cursor: 'pointer',
            fontFamily: "'JetBrains Mono', monospace",
            fontSize: 10,
            fontWeight: 700,
            letterSpacing: 1,
            color: COLOR_ACTIVE,
            background: 'rgba(240, 176, 96, 0.08)',
            border: '1px solid rgba(240, 176, 96, 0.35)',
            borderRadius: 6,
            padding: '4px 10px',
          }}
        >
          <UserPlus size={12} />
          New chat
        </button>
        <button
          type="button"
          data-testid="chats-close"
          onClick={close}
          onMouseDown={(e) => e.stopPropagation()}
          style={{ cursor: 'pointer', color: COLOR_INACTIVE, display: 'inline-flex', background: 'transparent', border: 0, padding: 4 }}
          aria-label="Close chats"
        >
          <Close size={14} />
        </button>
      </div>

      {/* Body */}
      <div style={{ flex: 1, overflowY: 'auto', padding: 8 }}>
        {/* AD-1088: search + sort controls */}
        <div style={{ display: 'flex', gap: 6, padding: '0 4px 8px', alignItems: 'center' }} onMouseDown={(e) => e.stopPropagation()}>
          <input
            data-testid="rooms-search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search rooms..."
            style={{
              flex: 1, fontSize: 12, color: '#e0dcd4', background: 'rgba(0,0,0,0.3)',
              border: '1px solid rgba(240,176,96,0.2)', borderRadius: 6, padding: '5px 8px',
              outline: 'none', fontFamily: "'JetBrains Mono', monospace",
            }}
          />
          <button
            data-testid="rooms-sort"
            onClick={() => setSort((s) => (s === 'recent' ? 'name' : 'recent'))}
            title="Toggle sort"
            style={{
              fontSize: 10, color: COLOR_ACTIVE, background: 'rgba(240,176,96,0.08)',
              border: '1px solid rgba(240,176,96,0.3)', borderRadius: 6, padding: '5px 8px',
              cursor: 'pointer', whiteSpace: 'nowrap',
            }}
          >
            {sort === 'recent' ? 'Recent' : 'A-Z'}
          </button>
        </div>
        {/* AD-1090: status filter chips */}
        <div style={{ display: 'flex', gap: 6, padding: '0 4px 8px' }} onMouseDown={(e) => e.stopPropagation()}>
          {([['all', 'All'], ['needs', 'Needs you'], ['rooms', 'Rooms'], ['dms', 'DMs']] as const).map(([k, label]) => (
            <button
              key={k}
              data-testid={`rooms-filter-${k}`}
              onClick={() => setFilter(k)}
              style={{
                fontSize: 10, cursor: 'pointer', borderRadius: 12, padding: '3px 10px',
                color: filter === k ? '#0a0a12' : COLOR_ACTIVE,
                background: filter === k ? COLOR_ACTIVE : 'rgba(240,176,96,0.08)',
                border: '1px solid rgba(240,176,96,0.3)', whiteSpace: 'nowrap',
              }}
            >
              {label}
            </button>
          ))}
        </div>
        {/* AD-1094: date-range chips */}
        <div style={{ display: 'flex', gap: 6, padding: '0 4px 8px' }} onMouseDown={(e) => e.stopPropagation()}>
          {([['any', 'Any time'], ['today', 'Today'], ['week', 'This week'], ['month', 'This month']] as const).map(([k, label]) => (
            <button
              key={k}
              data-testid={`rooms-date-${k}`}
              onClick={() => setDateFilter(k)}
              style={{
                fontSize: 10, cursor: 'pointer', borderRadius: 12, padding: '3px 9px',
                color: dateFilter === k ? '#0a0a12' : COLOR_INACTIVE,
                background: dateFilter === k ? COLOR_INACTIVE : 'rgba(120,120,140,0.08)',
                border: '1px solid rgba(120,120,140,0.3)', whiteSpace: 'nowrap',
              }}
            >
              {label}
            </button>
          ))}
        </div>
        {chats.length === 0 ? (
          <div
            data-testid="chats-empty"
            style={{ color: COLOR_INACTIVE, fontSize: 12, padding: 16, textAlign: 'center' }}
          >
            No chats yet.
          </div>
        ) : (
          chats.map((thread) => {
            const group = isGroupChat(thread, agents);
            const crewIds = crewParticipantIds(thread, agents);
            const summary = summaries[thread.id];
            const session = summary && 'session' in summary ? summary.session : null;
            const rowTitle = session?.goal ?? chatDisplayName(thread, agents);

            // ── 1:1 row — a single crew avatar + callsign, no Join, no badge.
            if (!group) {
              const soloId = crewIds[0];
              const solo = agents.get(soloId);
              if (session) {
                return (
                  <div
                    key={thread.id}
                    data-testid={`chat-row-${thread.id}`}
                    data-needs-attention={session.needs_attention ? 'true' : 'false'}
                    onClick={() => void handleOpen(thread)}
                    style={{
                      cursor: 'pointer',
                      padding: '10px 12px',
                      marginBottom: 6,
                      borderRadius: 6,
                      border: '1px solid rgba(240, 176, 96, 0.12)',
                      background: 'rgba(240, 176, 96, 0.04)',
                      minWidth: 0,
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8, minWidth: 0 }}>
                      <AgentAvatarBadge
                        agentId={soloId}
                        callsign={solo?.callsign ?? '?'}
                        department={deptOf(solo)}
                        size={24}
                      />
                      <span style={{ fontSize: 13, fontWeight: 600, color: COLOR_ACTIVE, minWidth: 0, overflowWrap: 'anywhere', whiteSpace: 'normal' }}>
                        {rowTitle}
                      </span>
                      <div style={{ flex: 1 }} />
                      <span data-testid={`room-time-${thread.id}`} style={{ fontSize: 10, color: COLOR_INACTIVE }}>
                        {fmtAgo(thread.last_active_at)}
                      </span>
                    </div>
                    {sessionContext(thread.id)}
                  </div>
                );
              }
              return (
                <div
                  key={thread.id}
                  data-testid={`chat-row-${thread.id}`}
                  onClick={() => void handleOpen(thread)}
                  style={{
                    cursor: 'pointer',
                    padding: '10px 12px',
                    marginBottom: 6,
                    borderRadius: 6,
                    border: '1px solid rgba(240, 176, 96, 0.12)',
                    background: 'rgba(240, 176, 96, 0.04)',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 8,
                  }}
                >
                  <AgentAvatarBadge
                    agentId={soloId}
                    callsign={solo?.callsign ?? '?'}
                    department={deptOf(solo)}
                    size={24}
                  />
                  <span style={{ fontSize: 13, fontWeight: 600, color: COLOR_ACTIVE }}>
                    {chatDisplayName(thread, agents)}
                  </span>
                  <div style={{ flex: 1 }} />
                  {roomBadge(thread.id)}
                  <span data-testid={`room-time-${thread.id}`} style={{ fontSize: 10, color: COLOR_INACTIVE }}>
                    {fmtAgo(thread.last_active_at)}
                  </span>
                </div>
              );
            }

            // ── Group row — AD-919 treatment: avatars, agent-created badge, Join.
            const agentCreated = isAgentCreated(thread);
            const joined = captainJoined(thread);
            const creatorRaw = thread.metadata?.created_by_agent;
            const creatorId = typeof creatorRaw === 'string' ? creatorRaw : '';
            const creatorCallsign = agents.get(creatorId)?.callsign ?? creatorId;
            if (session) {
              return (
                <div
                  key={thread.id}
                  data-testid={`chat-row-${thread.id}`}
                  data-needs-attention={session.needs_attention ? 'true' : 'false'}
                  onClick={() => void handleOpen(thread)}
                  style={{
                    cursor: 'pointer',
                    padding: '10px 12px',
                    marginBottom: 6,
                    borderRadius: 6,
                    border: '1px solid rgba(240, 176, 96, 0.12)',
                    background: 'rgba(240, 176, 96, 0.04)',
                    minWidth: 0,
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8, minWidth: 0 }}>
                    <span style={{ fontSize: 13, fontWeight: 600, color: COLOR_ACTIVE, minWidth: 0, overflowWrap: 'anywhere', whiteSpace: 'normal' }}>
                      {rowTitle}
                    </span>
                    {agentCreated && (
                      <span
                        data-testid="chat-agent-badge"
                        style={{
                          fontSize: 9,
                          fontWeight: 700,
                          letterSpacing: 0.5,
                          color: '#0a0a12',
                          background: COLOR_ACTIVE,
                          borderRadius: 8,
                          padding: '1px 8px',
                          whiteSpace: 'nowrap',
                        }}
                      >
                        Started by {creatorCallsign}
                      </span>
                    )}
                    <div style={{ flex: 1 }} />
                    <span style={{ fontSize: 10, color: COLOR_INACTIVE }}>{fmtAgo(thread.last_active_at)}</span>
                  </div>

                  {sessionContext(thread.id)}

                  <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                    {crewIds.map((id) => (
                      <AgentAvatarBadge
                        key={id}
                        agentId={id}
                        callsign={agents.get(id)?.callsign ?? '?'}
                        department={deptOf(agents.get(id))}
                        size={24}
                      />
                    ))}
                    <div style={{ flex: 1 }} />
                    {!joined ? (
                      <button
                        data-testid={`chat-join-${thread.id}`}
                        onClick={(e) => {
                          e.stopPropagation();
                          void handleJoin(thread);
                        }}
                        style={{
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: 4,
                          cursor: 'pointer',
                          fontFamily: "'JetBrains Mono', monospace",
                          fontSize: 10,
                          fontWeight: 700,
                          letterSpacing: 1,
                          color: COLOR_ACTIVE,
                          background: 'rgba(240,176,96,0.08)',
                          border: '1px solid rgba(240,176,96,0.35)',
                          borderRadius: 6,
                          padding: '4px 10px',
                        }}
                      >
                        <UserPlus size={12} />
                        Join
                      </button>
                    ) : (
                      <span
                        data-testid={`chat-joined-${thread.id}`}
                        style={{ fontSize: 10, fontWeight: 700, letterSpacing: 1, color: COLOR_INACTIVE }}
                      >
                        Joined
                      </span>
                    )}
                  </div>
                </div>
              );
            }
            return (
              <div
                key={thread.id}
                data-testid={`chat-row-${thread.id}`}
                onClick={() => void handleOpen(thread)}
                style={{
                  cursor: 'pointer',
                  padding: '10px 12px',
                  marginBottom: 6,
                  borderRadius: 6,
                  border: '1px solid rgba(240, 176, 96, 0.12)',
                  background: 'rgba(240, 176, 96, 0.04)',
                }}
              >
                {/* Title line + agent-created badge */}
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
                  <span style={{ fontSize: 13, fontWeight: 600, color: COLOR_ACTIVE }}>
                    {chatDisplayName(thread, agents)}
                  </span>
                  {agentCreated && (
                    <span
                      data-testid="chat-agent-badge"
                      style={{
                        fontSize: 9,
                        fontWeight: 700,
                        letterSpacing: 0.5,
                        color: '#0a0a12',
                        background: COLOR_ACTIVE,
                        borderRadius: 8,
                        padding: '1px 8px',
                        whiteSpace: 'nowrap',
                      }}
                    >
                      Started by {creatorCallsign}
                    </span>
                  )}
                  <div style={{ flex: 1 }} />
                  {roomBadge(thread.id)}
                  <span style={{ fontSize: 10, color: COLOR_INACTIVE }}>{fmtAgo(thread.last_active_at)}</span>
                </div>

                {/* AD-1093: room topic/task line */}
                {summaries[thread.id]?.topic && (
                  <div data-testid={`room-topic-${thread.id}`} style={{ fontSize: 11, color: '#9a94a8', marginBottom: 8, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {summaries[thread.id]?.topic}
                  </div>
                )}

                {/* Participant avatars + Join control */}
                <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                  {crewIds.map((id) => (
                    <AgentAvatarBadge
                      key={id}
                      agentId={id}
                      callsign={agents.get(id)?.callsign ?? '?'}
                      department={deptOf(agents.get(id))}
                      size={24}
                    />
                  ))}
                  <div style={{ flex: 1 }} />
                  {!joined ? (
                    <button
                      data-testid={`chat-join-${thread.id}`}
                      onClick={(e) => {
                        e.stopPropagation();
                        void handleJoin(thread);
                      }}
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: 4,
                        cursor: 'pointer',
                        fontFamily: "'JetBrains Mono', monospace",
                        fontSize: 10,
                        fontWeight: 700,
                        letterSpacing: 1,
                        color: COLOR_ACTIVE,
                        background: 'rgba(240, 176, 96, 0.08)',
                        border: '1px solid rgba(240, 176, 96, 0.35)',
                        borderRadius: 6,
                        padding: '4px 10px',
                      }}
                    >
                      <UserPlus size={12} />
                      Join
                    </button>
                  ) : (
                    <span
                      data-testid={`chat-joined-${thread.id}`}
                      style={{ fontSize: 10, fontWeight: 700, letterSpacing: 1, color: COLOR_INACTIVE }}
                    >
                      Joined
                    </span>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>

      {newChatOpen && <NewChatModal onClose={() => {
        setNewChatOpen(false);
        newChatButtonRef.current?.focus();
      }} />}
      {/* AD-1093: resize handle (bottom-right) */}
      <div
        data-testid="chats-resize"
        onMouseDown={startResize}
        title="Drag to resize"
        style={{
          position: 'absolute', right: 0, bottom: 0, width: 16, height: 16,
          cursor: 'nwse-resize', zIndex: 40,
          background: 'linear-gradient(135deg, transparent 50%, rgba(240,176,96,0.4) 50%)',
          borderBottomRightRadius: 8,
        }}
      />
    </div>
  );
}
