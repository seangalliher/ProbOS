/* Bridge Panel — unified command console (AD-325) */

import { useState, useEffect, useId, useLayoutEffect, useRef, useSyncExternalStore } from 'react';
import { useStore, type PendingApproval } from '../store/useStore';
import { ChevronDown, ChevronRight, Expand, Close, Pin } from './icons/Glyphs';
import { TaskCard } from './bridge/BridgeCards';
import { NotificationCard } from './bridge/BridgeNotifications';
import { BridgeShutdown } from './bridge/BridgeSystem';
import { markAllReadNote, NotificationWrites, sendWrite } from './bridge/bridgeWrites';
import { BridgeFaults } from './bridge/BridgeFaults';
import { useFaultReports } from '../hooks/useFaultReports';
import { buildBridgeStations, isPopulated, useOperationsWorkItemCount, type StationId, type StationAction } from './bridge/stations';
import { timeAgo } from './wardroom/timeAgo';
import { ApprovalQueueStatus } from './approvals/ApprovalsCenterPanel';
import { ApprovalRefreshGlyph } from './skill/SkillRequestPanel';
import type { ApprovalQueue } from '../store/types';
import { acquireApprovalPolling } from '../store/approvalPolling';
import { HxiApprovalFocus } from './approvals/HxiApprovalFocus';
import { Button } from './ui/Button';
import { Disclosure } from './ui/Disclosure';
import { IconButton } from './ui/IconButton';
import { clearanceAboveAll, clearanceBelowAll, edgeRects, useInsets, type InsetProducer } from './ui/indicatorInset';
import { closedSurfaceProps, useOverlayLifecycle } from './ui/overlay';
import { color, motion, z } from './ui/tokens';
import { BRIDGE_LAUNCHER_ID, BRIDGE_PANEL_ID } from './bridge/BridgeLauncher';
import { usePrefersReducedMotion } from '../hooks/usePrefersReducedMotion';

/* Bridge also holds a shared lease so standalone hosts retain both queues. */

/* ── Collapsible Section ── */
function BridgeSection({
  title, count, defaultOpen, accentColor, onExpand, stationId, alerting, revealKey, children,
}: {
  title: string; count: number | string; defaultOpen: boolean;
  accentColor?: string; onExpand?: () => void;
  stationId?: StationId;
  /** BF-716: this section is waiting on the Captain. Pulses its edge (HXI #4:
   *  motion encodes state, never decoration). Only the approvals feed sets it —
   *  if everything pulses, nothing does. */
  alerting?: boolean;
  /** BF-1116 (#2034 F39): the section opens whenever this changes to a non-empty value (the ids of its notification
   *  cards with a running write or a write text), so a card the vessel's acknowledgement moved here shows its write. */
  revealKey?: string;
  children: React.ReactNode;
}) {
  const [open, setOpen] = useState(defaultOpen);
  useEffect(() => { if (revealKey) setOpen(true); }, [revealKey]);
  const color = accentColor || '#888';
  const bodyId = useId();
  /* AD-1202 1a: reduced motion drops the pulse and keeps the 2px edge at full
   * colour, so an alerting section still looks different without moving. */
  const reducedMotion = usePrefersReducedMotion();

  return (
    <div>
      {alerting && !reducedMotion && (
        <style>{`@keyframes bridgeApprovalAttention{0%,100%{border-left-color:rgba(240,176,96,0.35)}50%{border-left-color:rgba(240,176,96,1)}}`}</style>
      )}
      <div
        data-station={stationId}
        data-alerting={alerting ? 'true' : undefined}
        style={{
          // BF-724: the vertical padding moved onto the two buttons so the full
          // row height stays clickable now that the row itself is inert. The
          // rendered box is unchanged: 8px + content + 8px, inset 12px.
          padding: '0 12px',
          cursor: 'pointer',
          userSelect: 'none',
          display: 'flex',
          alignItems: 'center',
          gap: 6,
          borderBottom: '1px solid rgba(255,255,255,0.06)',
          // AD-943: the command-station layer carries its accent edge; the
          // activity-feed sections (no stationId) do not — a glanceable
          // distinction (HXI #6), reusing the accent token (no new color).
          // BF-716: an alerting feed section is the one exception — a blocked
          // agent earns an edge, and that edge pulses.
          borderLeft: stationId
            ? `2px solid ${color}`
            : alerting ? `2px solid ${color}` : undefined,
          animation: alerting && !reducedMotion
            ? 'bridgeApprovalAttention 2s ease-in-out infinite'
            : undefined,
        }}
      >
        {/* BF-724: the disclosure control. Two SIBLING buttons, not a nested
            pair — a button inside a button is invalid interactive content and
            would reintroduce the very unreachability this fixes. `flex: 1`
            keeps the whole row up to the expand affordance clickable, exactly
            as the div it replaced. Its accessible name is the visible label
            (WCAG 2.5.3), so no aria-label competes with it. */}
        <Disclosure
          expanded={open}
          onToggle={() => setOpen(o => !o)}
          controls={bodyId}
          style={{
            flex: 1,
            minWidth: 0,
            display: 'flex',
            alignItems: 'center',
            gap: 6,
            padding: '8px 0',
            cursor: 'pointer',
          }}
        >
          <span style={{ color: '#666' }}>{open ? <ChevronDown size={8} /> : <ChevronRight size={8} />}</span>
          <span style={{
            fontSize: 10, fontWeight: 700, letterSpacing: 1.5,
            textTransform: 'uppercase' as const, color,
          }}>
            {title} ({count})
          </span>
        </Disclosure>
        {onExpand && (
          <IconButton
            onClick={onExpand}
            /* Glyph-only, so content gives it no accessible name. `title` alone
               would leave it to the UA's last-resort fallback; the label is
               explicit and section-scoped, and the title stays as the tooltip. */
            label={`Expand ${title} to full view`}
            style={{
              marginLeft: 'auto', fontSize: 10, color: '#666',
              cursor: 'pointer', padding: '8px 4px',
              display: 'flex', alignItems: 'center',
            }}
            title="Expand to full view"
          >
            <Expand size={10} />
          </IconButton>
        )}
      </div>
      {open && <div id={bodyId} style={{ padding: '4px 8px 8px' }}>{children}</div>}
    </div>
  );
}

/* ── Station launch row (AD-944) — a discrete "open destination" item migrated
   from the retired top toolbar. Stroke-SVG glyph, uppercase mono, optional amber
   unread pill; NO emoji (HXI #3). data-testid mirrors the old toolbar testIds so
   existing specs keep resolving. ── */
function StationActionRow({ action, accent }: { action: StationAction; accent: string }) {
  /* BF-725: a semantic button, for the same reason as the three controls above.
   * This renders EVERY station launch row -- Ward Room, Chats, Crew, Notebooks,
   * Settings -- so as a `div` with an onClick the whole command surface below
   * the approvals section was unreachable without a mouse. BF-724 made the
   * approvals route operable and left this; it is the same defect, wider.
   *
   * `Button` strips what the UA adds and a div never had. `boxSizing` is
   * explicit although the app sets border-box globally (`index.html:14`): jsdom
   * does not load that stylesheet, so the inline value is what the unit tests
   * can see. `width:100%` plus the 6px side padding stays inside the 100%, as it
   * did for the div it replaces. The accessible name is built from the label
   * rather than left to content, so the count badge is not read as part of the
   * destination. */
  const countLabel =
    typeof action.count === 'number' && action.count > 0 ? ` (${action.count})` : '';
  return (
    <Button
      data-testid={action.id}
      aria-label={`Open ${action.label}${countLabel}`}
      onClick={action.onInvoke}
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 6,
        padding: '5px 6px',
        cursor: 'pointer',
        userSelect: 'none' as const,
        borderRadius: 4,
        width: '100%',
        boxSizing: 'border-box',
      }}
    >
      <span style={{ color: '#666' }}><ChevronRight size={8} /></span>
      <span style={{
        fontSize: 10, fontWeight: 700, letterSpacing: 1.5,
        textTransform: 'uppercase' as const, color: accent,
      }}>
        {action.label}
      </span>
      {typeof action.count === 'number' && action.count > 0 && (
        <span style={{
          marginLeft: 'auto',
          background: '#f0b060', color: '#0a0a12',
          borderRadius: 8, padding: '1px 6px', fontSize: 9, fontWeight: 700,
        }}>{action.count}</span>
      )}
    </Button>
  );
}

/* ── AD-1201: compact pending-approval summary row. Who asked, what kind, how
   long ago — the full request detail and the approve/deny controls live in the
   approvals centre, not in the feed. BF-709 (#1115): `target` is currently the
   whole assembled prompt for `continue` requests; that is its own issue and is
   deliberately NOT truncated here, because a truncated assembled prompt is still
   noise and hiding it would make #1115 harder to see. ── */
function ApprovalRow({ approval, onOpen }: { approval: PendingApproval; onOpen: () => void }) {
  /* BF-716: the ASK is the headline, not the agent id.
   *
   * AD-1201 shipped this row rendering `kind` + `agent_id`, so the Captain saw
   * "CONTINUE counselor_counselor_0_67c601cb" — an opaque identifier — while
   * `target` sat unused one property away. BF-709 had just done the work to
   * make `target` the Captain's raw request instead of the assembled prompt;
   * this row discarded that entirely. The human-readable text is the reason a
   * card is glanceable, so it leads. */
  const ask = (approval.target || '').trim();
  const label = ask || approval.agent_id || 'unknown request';
  return (
    <Button
      data-testid="bridge-approval-row"
      data-queue={approval.queue}
      onClick={onOpen}
      /* BF-724: the row's own content reads as "continue · 7m ago · <the ask>",
         which is a serviceable name but buries the action. This says what
         activating it does, and still carries the ask so two pending rows are
         distinguishable by name alone. */
      aria-label={`Open approval request: ${label}`}
      style={{
        display: 'flex',
        flexDirection: 'column' as const,
        gap: 2,
        // A block-level `div` filled its parent; `width: 100%` restates that
        // for the button. The app sets `box-sizing: border-box` globally
        // (`index.html:14`), so the 6px side padding stays inside the 100%.
        // jsdom does not load that stylesheet, so the inline `boxSizing` below
        // is what the unit tests can see.
        width: '100%',
        boxSizing: 'border-box' as const,
        padding: '5px 6px',
        cursor: 'pointer',
        userSelect: 'none' as const,
        borderRadius: 4,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 6 }}>
        <span
          data-testid="bridge-approval-kind"
          style={{
            fontSize: 9, fontWeight: 700, letterSpacing: 0.5,
            textTransform: 'uppercase' as const, color: '#f0b060', flexShrink: 0,
          }}
        >
          {approval.kind || approval.queue}
        </span>
        <span style={{ marginLeft: 'auto', fontSize: 9, color: '#666680', flexShrink: 0 }}>
          {timeAgo(approval.created_at)}
        </span>
      </div>
      <span
        data-testid="bridge-approval-ask"
        style={{
          fontSize: 11, color: '#c8cee0', lineHeight: 1.35,
          display: '-webkit-box', WebkitLineClamp: 2,
          WebkitBoxOrient: 'vertical' as const, overflow: 'hidden',
        }}
      >
        {ask || approval.agent_id || 'unknown request'}
      </span>
      {approval.awaiting_fulfilment && (
        <span style={{ fontSize: 10, color: '#f0b060' }}>Approved - awaiting fulfilment</span>
      )}
    </Button>
  );
}

// The Bridge clears the privacy indicators, not the band or BRIDGE: its header starts at top 0, so clearing them from the
// scroll area would uncover nothing (AD-1308 S3c-D8).
const BRIDGE_CLEARS: readonly InsetProducer[] = ['hearing', 'camera'];

export function BridgePanel({ open, onClose }: { open: boolean; onClose: () => void }): React.JSX.Element {
  const faultReports = useFaultReports(open);
  const faultsKnown = faultReports.resource.status === 'ready' || faultReports.resource.status === 'empty';
  const faultsEmpty = faultReports.resource.status === 'empty' && faultReports.resource.data?.total === 0;
  const agentTasks = useStore(s => s.agentTasks);
  const notifications = useStore(s => s.notifications);
  const workItemCount = useOperationsWorkItemCount();
  const dmChannels = useStore(s => s.wardRoomDmChannels);
  const refreshDms = useStore(s => s.refreshWardRoomDmChannels);
  const wardRoomUnread = useStore(s => s.wardRoomUnread);
  const pendingApprovals = useStore(s => s.pendingApprovals);
  const refreshApprovals = useStore(s => s.refreshPendingApprovals);
  const approvalResources = useStore(s => s.approvalResources);
  const bridgePinned = useStore(s => s.bridgePinned);
  const setBridgePinned = useStore(s => s.setBridgePinned);
  const wasOpen = useRef(open);
  const panelRef = useRef<HTMLDivElement>(null);
  const headerRef = useRef<HTMLDivElement>(null);
  const footerRef = useRef<HTMLDivElement>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const insets = useInsets();
  const [vw, setVw] = useState(() => ({ w: window.innerWidth, h: window.innerHeight }));
  useEffect(() => {
    const onResize = () => setVw({ w: window.innerWidth, h: window.innerHeight });
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);
  const [headerBottom, setHeaderBottom] = useState(0);
  const [footerHeight, setFooterHeight] = useState(0);
  // AD-1308 S2b-D7, S3c-D8, S3c-D9: the scroll area starts below the top-edge rects, and the column (the scroll area and the
  // SHUTDOWN footer) ends above the bottom-edge rects, of the hearing block and the camera indicators that overlap the panel,
  // when at least MIN_CLEARED_HEIGHT of viewport remains for the scroll area between them (else it overlaps as before 2b); both
  // floors count the footer's height. The header's bottom and the footer's height are read when the panel opens or the insets
  // change, and again whenever either's size changes.
  useLayoutEffect(() => {
    setHeaderBottom(headerRef.current?.getBoundingClientRect().bottom ?? 0);
    setFooterHeight(footerRef.current?.getBoundingClientRect().height ?? 0);
  }, [open, insets]);
  useEffect(() => {
    const header = headerRef.current;
    const footer = footerRef.current;
    if ((!header && !footer) || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(() => {
      setHeaderBottom(header?.getBoundingClientRect().bottom ?? 0);
      setFooterHeight(footer?.getBoundingClientRect().height ?? 0);
    });
    if (footer) observer.observe(footer);
    if (header) observer.observe(header);
    return () => observer.disconnect();
  }, []);
  const headingId = useId();
  const reducedMotion = usePrefersReducedMotion();
  const approvalsKnown = Object.values(approvalResources).every(resource => resource.status === 'ready' || resource.status === 'empty');
  const approvalsEmpty = Object.values(approvalResources).every(resource => resource.status === 'empty');
  const totalUnread = Object.values(wardRoomUnread ?? {}).reduce((sum, n) => sum + n, 0);

  useEffect(() => { refreshDms(); }, [refreshDms]);

  useEffect(() => acquireApprovalPolling(['capability', 'skill']), []);

  useEffect(() => {
    const reentered = open && !wasOpen.current;
    wasOpen.current = open;
    if (!reentered) return;
    const state = useStore.getState();
    const queues = (['capability', 'skill'] as ApprovalQueue[]).filter(queue =>
      !state.approvalControllers[queue] && state.approvalPoll[queue].nextAt === null
      && !['ready', 'empty'].includes(state.approvalResources[queue].status));
    if (queues.length) void refreshApprovals({ queues });
  }, [open, refreshApprovals]);

  const lifecycle = useOverlayLifecycle({
    open,
    onClose,
    containerRef: panelRef,
    initialFocusRef: headingRef,
    fallbackFocus: () => document.getElementById(BRIDGE_LAUNCHER_ID),
  });

  // ATTENTION: requires_action tasks + action_required notifications
  const attentionTasks = (agentTasks ?? []).filter(
    t => t.requires_action && (t.status === 'working' || t.status === 'review')
  );
  const attentionNotifs = (notifications ?? []).filter(
    n => n.notification_type === 'action_required' && !n.acknowledged
  );
  const attentionCount = attentionTasks.length + attentionNotifs.length;

  // ACTIVE: working tasks not in attention
  const attentionTaskIds = new Set(attentionTasks.map(t => t.id));
  const activeTasks = (agentTasks ?? []).filter(
    t => t.status === 'working' && !attentionTaskIds.has(t.id)
  );

  // NOTIFICATIONS: everything not in attention
  const infoNotifs = (notifications ?? []).filter(
    n => !(n.notification_type === 'action_required' && !n.acknowledged)
  );
  const unreadNotifs = infoNotifs.filter(n => !n.acknowledged).length;

  // RECENT
  const recentTasks = (agentTasks ?? [])
    .filter(t => t.status === 'done' || t.status === 'failed')
    .sort((a, b) => (b.completed_at || 0) - (a.completed_at || 0))
    .slice(0, 10);

  // Notification ack all. BF-1116 (#2034 F39): pending while it runs; it clears the earlier text when it starts and sets
  // the text for the vessel's answer when it ends.
  const [ackAll, setAckAll] = useState<{ busy: boolean; text: string | null }>({ busy: false, text: null });
  async function handleAckAll() {
    setAckAll({ busy: true, text: null });
    const text = markAllReadNote(await sendWrite('/api/notifications/ack-all', { method: 'POST' }));
    setAckAll({ busy: false, text });
  }

  // BF-1116 (#2034 F39): the writes of every notification card, by notification id, passed to each card. The vessel's
  // acknowledgement moves a card from Attention to Notifications, which mounts a new card, so the write lives here. An
  // entry goes when its notification leaves the list. Notifications opens when its set of cards with a write changes to
  // a non-empty one.
  const [notificationWrites] = useState(() => new NotificationWrites());
  const writes = useSyncExternalStore(notificationWrites.subscribe, notificationWrites.snapshot);
  useEffect(() => {
    notificationWrites.retain(new Set((notifications ?? []).map(n => n.id)));
  }, [notifications, notificationWrites]);
  const revealNotifs = infoNotifs
    .filter(n => { const write = writes.get(n.id); return write !== undefined && (write.busy || write.text !== null); })
    .map(n => n.id)
    .join(' ');

  const allUnread = (notifications ?? []).filter(n => !n.acknowledged).length;

  const span = { left: vw.w - Math.min(380, vw.w), right: vw.w };
  const topClear = open
    ? clearanceBelowAll(edgeRects(insets, 'top', BRIDGE_CLEARS), { ...span, bottom: vw.h - footerHeight }, headerBottom)
    : 0;
  const bottomClear = open
    ? clearanceAboveAll(edgeRects(insets, 'bottom', BRIDGE_CLEARS), { ...span, top: headerBottom + topClear + footerHeight }, vw.h)
    : 0;

  return (
    <div
      ref={panelRef}
      id={BRIDGE_PANEL_ID}
      data-testid="bridge-panel"
      role="region"
      aria-labelledby={headingId}
      onKeyDown={lifecycle.onKeyDown}
      onFocus={lifecycle.onFocus}
      {...closedSurfaceProps(open)}
      style={{
        position: 'fixed',
        top: 0, right: 0, bottom: 0,
        width: 380,
        maxWidth: '100vw',
        background: 'rgba(10, 10, 18, 0.92)',
        backdropFilter: 'blur(16px)',
        WebkitBackdropFilter: 'blur(16px)',
        borderLeft: '1px solid rgba(240, 176, 96, 0.15)',
        zIndex: z.bridge,
        transform: open ? 'translateX(0)' : 'translateX(100%)',
        transition: reducedMotion ? 'none' : motion.panelSlide,
        display: 'flex',
        flexDirection: 'column',
        fontFamily: "'JetBrains Mono', monospace",
        pointerEvents: open ? 'auto' : 'none',
        paddingBottom: bottomClear,
      }}
    >
      {/* BF-724: one focus-ring rule for every control this panel made
          keyboard-reachable. Mounted here rather than per-section so it is
          declared once for the whole panel. */}
      <HxiApprovalFocus />
      {/* Header */}
      <div ref={headerRef} data-testid="bridge-header" style={{
        display: 'flex',
        flexWrap: ackAll.text ? 'wrap' : undefined,
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: '12px 12px 10px',
        borderBottom: '1px solid rgba(255,255,255,0.08)',
      }}>
        {/* AD-1202 1a: a real heading, and the panel's open-focus target. */}
        <h2
          ref={headingRef}
          id={headingId}
          tabIndex={-1}
          data-hxi-focus=""
          style={{
            margin: 0, fontSize: 11, fontWeight: 700, letterSpacing: 2,
            textTransform: 'uppercase' as const, color: color.amber,
          }}
        >
          Bridge
        </h2>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          {allUnread > 0 && (
            <Button
              onClick={handleAckAll}
              pending={ackAll.busy}
              style={{
                color: '#888',
                fontSize: 9, cursor: 'pointer',
                textDecoration: 'underline',
              }}
            >
              Mark all read
            </Button>
          )}
          <IconButton
            label="Pin Bridge"
            aria-pressed={bridgePinned}
            title="Keep the Bridge open when the main view changes"
            onClick={() => setBridgePinned(!bridgePinned)}
            style={{
              color: bridgePinned ? color.amber : '#888',
              fontSize: 16, cursor: 'pointer', padding: '0 4px',
              lineHeight: 1, textAlign: 'center',
            }}
          >
            <Pin size={12} />
          </IconButton>
          <IconButton
            label="Close Bridge"
            onClick={onClose}
            style={{
              color: '#888',
              fontSize: 16, cursor: 'pointer', padding: '0 4px',
              lineHeight: 1, textAlign: 'center',
            }}
          >
            <Close size={14} />
          </IconButton>
        </div>
        {ackAll.text && (
          <div role="status" data-testid="bridge-ack-all-status" style={{ flexBasis: '100%', marginTop: 6, fontSize: 10, color: '#bbb', overflowWrap: 'anywhere' }}>
            {ackAll.text}
          </div>
        )}
      </div>

      {/* Scrollable content */}
      <div
        data-testid="bridge-scroll"
        style={{
          flex: 1, overflowY: 'auto', overflowX: 'hidden',
          marginTop: topClear,
        }}
      >
        {/* ── APPROVALS — ABOVE the stations, deliberately (BF-716, HXI #9).
            AD-1201 put this at the top of the activity feed, which renders
            AFTER every command station. Measured on the reference vessel: a
            blocked agent sat below PERSONNEL (0), SCIENCE (0), OPERATIONS (0),
            ENGINEERING (0) and COMMAND (0) — outranked by five sections
            containing nothing. HXI #9 is explicit that pending decisions rise
            to the top and the layout reshapes around what matters right now,
            so an agent waiting on the Captain outranks a station at rest.

            It still carries no stationId: it is a feed item that rises and
            recedes, not a command station. `alerting` gives it the one pulsing
            edge in the panel — the exception that makes the rule readable. ── */}
        {(pendingApprovals.length > 0 || !approvalsEmpty) && (
          <BridgeSection
            title="Approvals"
            count={approvalsKnown ? pendingApprovals.length : pendingApprovals.length > 0
              ? `${pendingApprovals.length} last-known; current unknown` : 'unknown'}
            defaultOpen={true}
            accentColor="#f0b060"
            alerting={pendingApprovals.length > 0}
            onExpand={() => useStore.setState({ approvalsCenterOpen: true })}
          >
            <ApprovalQueueStatus />
            <IconButton
              label="Refresh approval queues"
              title="Refresh approval queues"
              onClick={() => { void refreshApprovals(); }}
              style={{ color: '#f0b060', cursor: 'pointer' }}
            >
              <ApprovalRefreshGlyph />
            </IconButton>
            {pendingApprovals.map(a => (
              <ApprovalRow
                key={`${a.queue}:${a.id}`}
                approval={a}
                onOpen={() => useStore.setState({ approvalsCenterOpen: true })}
              />
            ))}
          </BridgeSection>
        )}

        {!faultsEmpty && (
          <BridgeSection
            title="Faults"
            count={faultsKnown ? faultReports.resource.data?.total ?? 'unknown'
              : faultReports.resource.data ? `${faultReports.resource.data.total} last-known; current unknown` : 'unknown'}
            defaultOpen={true}
            accentColor="#80b8e0"
          >
            <BridgeFaults reports={faultReports} fallbackFocus={() => headingRef.current?.focus()} />
          </BridgeSection>
        )}

        {/* ── COMMAND STATIONS — the Ship's-Computer command layer (AD-943).
            Driven by the typed registry; the 3 existing sections migrate here.
            personnel/science/command are modelled placeholders (no body yet),
            hidden by isPopulated until AD-944/945/946 fill them. ── */}
        {buildBridgeStations({
          dmChannelCount: dmChannels.length,
          workItemCount,
          totalUnread,
        })
          .filter(isPopulated)
          .map(st => (
            <BridgeSection
              key={st.id}
              stationId={st.id}
              title={st.title}
              count={st.count ?? 0}
              defaultOpen={st.defaultOpen}
              accentColor={st.accent}
              onExpand={st.onExpand}
            >
              {st.actions.map(a => (
                <StationActionRow key={a.id} action={a} accent={st.accent} />
              ))}
              {st.body?.()}
              {st.config.map(c => (
                <div key={c.id}>{c.render()}</div>
              ))}
            </BridgeSection>
          ))}

        {/* ── ACTIVITY FEED — alert-driven, NOT stations (HXI #9). These rise
            and recede with system state; they carry no stationId. Approvals
            render ABOVE the stations (BF-716); everything below is ordinary
            feed. ── */}
        {/* ATTENTION */}
        {attentionCount > 0 && (
          <BridgeSection title="Attention" count={attentionCount} defaultOpen={true} accentColor="#f0b060">
            {attentionTasks.map(t => <TaskCard key={t.id} task={t} />)}
            {attentionNotifs.map(n => <NotificationCard key={n.id} notification={n} writes={notificationWrites} />)}
          </BridgeSection>
        )}

        {/* ACTIVE */}
        {activeTasks.length > 0 && (
          <BridgeSection title="Active" count={activeTasks.length} defaultOpen={true} accentColor="#50b0a0">
            {activeTasks.map(t => <TaskCard key={t.id} task={t} />)}
          </BridgeSection>
        )}

        {/* NOTIFICATIONS */}
        {infoNotifs.length > 0 && (
          <BridgeSection
            title="Notifications"
            count={infoNotifs.length}
            defaultOpen={unreadNotifs > 0}
            accentColor="#5090d0"
            revealKey={revealNotifs}
          >
            {infoNotifs.map(n => <NotificationCard key={n.id} notification={n} writes={notificationWrites} />)}
          </BridgeSection>
        )}

        {/* RECENT */}
        {recentTasks.length > 0 && (
          <BridgeSection title="Recent" count={recentTasks.length} defaultOpen={false} accentColor="#666">
            {recentTasks.map(t => <TaskCard key={t.id} task={t} />)}
          </BridgeSection>
        )}

        {/* Empty state — the activity feed is empty (stations always render). */}
        {approvalsEmpty && faultsEmpty && pendingApprovals.length === 0 && attentionCount === 0 && activeTasks.length === 0 &&
         infoNotifs.length === 0 && recentTasks.length === 0 && (
          <div style={{
            fontSize: 10, color: '#555', fontStyle: 'italic',
            textAlign: 'center', padding: '32px 0',
          }}>
            No activity
          </div>
        )}
      </div>

      {/* SHUTDOWN — fixed at bottom, outside scroll area */}
      <div ref={footerRef} data-testid="bridge-footer" style={{
        padding: '8px 12px',
        borderTop: '1px solid rgba(255,255,255,0.08)',
        background: 'rgba(10, 10, 18, 0.95)',
      }}>
        <BridgeShutdown />
      </div>
    </div>
  );
}
