/** AD-721 D3: 3D avatar popout — VRM viewer with parametric fallback. */

import { Suspense, useState, useRef, useEffect, useLayoutEffect, useCallback, type ReactElement } from 'react';
import { createPortal } from 'react-dom';
import { Canvas } from '@react-three/fiber';
import { OrbitControls } from '@react-three/drei';
import { CrewVRM } from './CrewVRM';
import { CrewAvatarEditor } from './CrewAvatarEditor';
import { ParametricAvatar } from './ParametricAvatar';
import { diffAvatarDsl } from './avatarDslDiff';
import {
  avatarPopoutLateRect, avatarPopoutOpeningRect, isKeepClearRegion, type KeepClearRect,
} from './avatarPopoutPlacement';
import type { AgentSignals } from './avatarSignals';
import type { AvatarDSLDict } from '../../store/types';
import { useFocusReturnOnClose } from '../ui/overlay';

export interface CrewAppearance {
  vrm_url: string;
  expression_overrides: Record<string, number>;
  color_palette_hint: string;
  // AD-721d: agent-authored DSL (optional — not yet rendered).
  dsl?: AvatarDSLDict | null;
}

interface Props {
  agentId: string;
  appearance: CrewAppearance | null;
  departmentColor: string;
  agentSignals: AgentSignals;
  onClose: () => void;
  // AD-721d: when set, surfaces the approval bar with the proposed DSL.
  proposedDsl?: AvatarDSLDict | null;
  onApproveDsl?: (dsl: AvatarDSLDict) => void | Promise<void>;
  onRejectDsl?: () => void;
  // AD-721d-1: revision-cycle wiring.
  previousDsl?: AvatarDSLDict | null;     // for diff highlighting
  iteration?: number;                      // 1-based; defaults to 1 when absent
  maxIterations?: number;                  // defaults to 3
  onRequestRevision?: (note: string) => void | Promise<void>;
  // AD-721d-2c: Counselor-mediated revision wiring.
  onMediateRevision?: (note: string) => Promise<{
    refined_hint?: string;
    proposal_iteration?: number;
    error?: string;
  }>;
  counselorOnline?: boolean;
  // AD-721d-3: preview-render wiring. When ``previewVrmUrl`` is set, the
  // viewer swaps to that VRM (resolved as a normal CrewVRM URL) so the
  // Captain sees the proposed DSL rendered BEFORE approval. ``onRenderPreview``
  // POSTs to ``/api/agent/{id}/appearance/preview`` and returns the URL.
  previewVrmUrl?: string | null;
  onRenderPreview?: () => void | Promise<void>;
  previewInFlight?: boolean;
  previewError?: string | null;
  // BF-888 (#1367): reads the region the popout must open clear of -- the chat composer. Read when the popout
  // mounts and, until it finds a region, again for each new reader the owner hands over (A-1: a composer that
  // mounted after the popout opened); a popout the user drags or resizes is never re-placed.
  keepClear?: () => KeepClearRect | null;
}

const MIN_W = 220;
const MIN_H = 320;
const DEFAULT_W = 320;
const DEFAULT_H = 480;

function readViewport(): { w: number; h: number } {
  return typeof window !== 'undefined' ? { w: window.innerWidth, h: window.innerHeight } : { w: 1024, h: 768 };
}

/** AD-1308 S3a (S3a-D6): a disabled button silently takes no focus, so a toggle that is disabled or gone when its layer closes hands focus to the avatar window. */
function openerOrWindow(toggle: HTMLButtonElement | null, avatarWindow: HTMLElement | null): HTMLElement | null {
  return toggle !== null && !toggle.disabled ? toggle : avatarWindow;
}

export function CrewAvatarPopout(props: Props): ReactElement {
  return <ParticipantAvatarPopout key={props.agentId} {...props} />;
}

function ParticipantAvatarPopout({
  agentId,
  appearance,
  departmentColor,
  agentSignals,
  onClose,
  proposedDsl,
  onApproveDsl,
  onRejectDsl,
  previousDsl,
  iteration,
  maxIterations,
  onRequestRevision,
  onMediateRevision,
  counselorOnline,
  previewVrmUrl,
  onRenderPreview,
  previewInFlight,
  previewError,
  keepClear,
}: Props) {
  const [failedAttempt, setFailedAttempt] = useState<string | null>(null);
  const [retryAttempt, setRetryAttempt] = useState(0);
  // AD-721a: Captain inline avatar editor state. ``editorOpen`` controls the
  // overlay mount; ``editorPreviewUrl`` is set by the editor's preview-fetch
  // callback and takes precedence over the AD-721d-3 propose-preview URL.
  const [editorOpen, setEditorOpen] = useState(false);
  const [editorPreviewUrl, setEditorPreviewUrl] = useState<string | null>(null);
  // AD-1308 S3a (S3a-D6): closing the editor, or the revision note below, puts focus back on the button that opened it; when that
  // button is disabled or gone by then (a proposal arrived while the editor was open, the last revision was sent), on the avatar window.
  const avatarWindowRef = useRef<HTMLDivElement>(null);
  const editorToggleRef = useRef<HTMLButtonElement>(null);
  useFocusReturnOnClose(editorOpen, () => openerOrWindow(editorToggleRef.current, avatarWindowRef.current));
  // AD-721d-3: when a preview URL is set, render it INSTEAD of the canonical VRM.
  // AD-721a precedence: editor preview > propose preview > canonical VRM.
  const activeVrmUrl =
    editorPreviewUrl || previewVrmUrl || appearance?.vrm_url || null;
  const loadIdentity = JSON.stringify([agentId, activeVrmUrl, retryAttempt]);
  const activeLoad = useRef<string | null>(null);
  useLayoutEffect(() => {
    activeLoad.current = loadIdentity;
    setFailedAttempt(null);
    return () => {
      if (activeLoad.current === loadIdentity) activeLoad.current = null;
    };
  }, [loadIdentity]);
  const loadFailed = failedAttempt === loadIdentity;
  const showVRM = !!activeVrmUrl && !loadFailed;
  const tint = appearance?.color_palette_hint || departmentColor;
  // AD-721d-1: revision-flow local UI state.
  const [revisionOpen, setRevisionOpen] = useState(false);
  const [revisionNote, setRevisionNote] = useState('');
  const revisionToggleRef = useRef<HTMLButtonElement>(null);
  const iter = iteration ?? 1;
  const maxIter = maxIterations ?? 3;
  const atCap = iter >= maxIter;
  // The note renders only while a proposal is below the iteration cap, so that is when its layer counts as open, not whenever its flag is set.
  useFocusReturnOnClose(revisionOpen && !!proposedDsl && !atCap, () => openerOrWindow(revisionToggleRef.current, avatarWindowRef.current));
  // AD-721d-2c: Counselor-mediated revision local state.
  const [mediating, setMediating] = useState(false);
  const [mediateRefined, setMediateRefined] = useState<string | null>(null);
  const [mediateError, setMediateError] = useState<string | null>(null);
  const [mediateIteration, setMediateIteration] = useState<number | null>(null);

  // Window position + size state. Opens at the bottom-right (the previous fixed location) unless that would
  // cover the owner's keep-clear region (BF-888, #1367); a drag or resize is never re-placed.
  const [opening] = useState(() => {
    const region = keepClear?.() ?? null;
    return {
      rect: avatarPopoutOpeningRect(readViewport(), { w: DEFAULT_W, h: DEFAULT_H }, region),
      placed: isKeepClearRegion(region),
    };
  });
  const [pos, setPos] = useState({ x: opening.rect.x, y: opening.rect.y });
  const [size, setSize] = useState({ w: opening.rect.w, h: opening.rect.h });
  // A-1: true once a placement has used a region, or once the user has moved or resized the popout.
  const settled = useRef(opening.placed);
  // A-1: opened before the region existed (another tab was showing), the popout completes its opening placement
  // once, when a new reader first finds the region -- unless the user has moved or resized it since.
  useEffect(() => {
    if (settled.current || !keepClear) return;
    const region = keepClear();
    if (!isKeepClearRegion(region)) return;
    settled.current = true;
    const late = avatarPopoutLateRect(opening.rect, readViewport(), { w: DEFAULT_W, h: DEFAULT_H }, region);
    if (!late) return;
    setPos({ x: late.x, y: late.y });
    setSize({ w: late.w, h: late.h });
  }, [keepClear, opening]);

  // Drag/resize gesture state — kept in refs to avoid stale closures.
  const gesture = useRef<
    | { kind: 'drag'; startX: number; startY: number; origX: number; origY: number }
    | { kind: 'resize'; startX: number; startY: number; origW: number; origH: number }
    | null
  >(null);

  const onMouseMove = useCallback((e: MouseEvent) => {
    const g = gesture.current;
    if (!g) return;
    settled.current = true;
    if (g.kind === 'drag') {
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const nx = Math.min(Math.max(0, g.origX + (e.clientX - g.startX)), vw - 40);
      const ny = Math.min(Math.max(0, g.origY + (e.clientY - g.startY)), vh - 40);
      setPos({ x: nx, y: ny });
    } else {
      const nw = Math.max(MIN_W, g.origW + (e.clientX - g.startX));
      const nh = Math.max(MIN_H, g.origH + (e.clientY - g.startY));
      setSize({ w: nw, h: nh });
    }
  }, []);

  const onMouseUp = useCallback(() => {
    gesture.current = null;
    window.removeEventListener('mousemove', onMouseMove);
    window.removeEventListener('mouseup', onMouseUp);
  }, [onMouseMove]);

  useEffect(() => {
    return () => {
      window.removeEventListener('mousemove', onMouseMove);
      window.removeEventListener('mouseup', onMouseUp);
    };
  }, [onMouseMove, onMouseUp]);

  // R3F's ResizeObserver sometimes misses the initial canvas measurement
  // (the popout-in animation puts the wrapper at the wrong size during the
  // first observation). A synthetic window resize after mount forces R3F
  // to re-measure and prevents the "blank until dragged" symptom.
  useEffect(() => {
    const t1 = setTimeout(() => window.dispatchEvent(new Event('resize')), 50);
    const t2 = setTimeout(() => window.dispatchEvent(new Event('resize')), 300);
    return () => { clearTimeout(t1); clearTimeout(t2); };
  }, []);

  const startDrag = (e: React.MouseEvent) => {
    // Don't start a drag when the close button is clicked.
    if ((e.target as HTMLElement).closest('button[data-avatar-close]')) return;
    gesture.current = { kind: 'drag', startX: e.clientX, startY: e.clientY, origX: pos.x, origY: pos.y };
    window.addEventListener('mousemove', onMouseMove);
    window.addEventListener('mouseup', onMouseUp);
    e.preventDefault();
  };

  const startResize = (e: React.MouseEvent) => {
    gesture.current = { kind: 'resize', startX: e.clientX, startY: e.clientY, origW: size.w, origH: size.h };
    window.addEventListener('mousemove', onMouseMove);
    window.addEventListener('mouseup', onMouseUp);
    e.preventDefault();
    e.stopPropagation();
  };

  return createPortal(
    <div
      ref={avatarWindowRef}
      tabIndex={-1}
      role="dialog"
      aria-label={`Avatar — ${agentId}`}
      onKeyDown={(e) => {
        // AD-1308 S2a (S2-D6): the avatar window is portalled, but React still bubbles its keys to the
        // crew room. Close only this window.
        if (e.key === 'Escape' && !e.defaultPrevented) { e.preventDefault(); e.stopPropagation(); onClose(); }
      }}
      style={{
        position: 'fixed',
        left: pos.x,
        top: pos.y,
        width: size.w,
        height: size.h,
        background: 'rgba(10, 10, 18, 0.92)',
        border: '1px solid rgba(240, 176, 96, 0.2)',
        borderRadius: 12,
        boxShadow: '0 8px 32px rgba(0,0,0,0.5)',
        // takes focus only as a closed layer's fallback; the controls inside keep their own ring (S3a R4)
        outline: 'none',
        zIndex: 1000,
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
      }}
    >
      {/* Drag handle / title bar. */}
      <div
        onMouseDown={startDrag}
        style={{
          height: 22,
          flex: '0 0 22px',
          cursor: 'move',
          background: 'rgba(240, 176, 96, 0.06)',
          borderBottom: '1px solid rgba(240, 176, 96, 0.12)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          paddingLeft: 8,
          paddingRight: 4,
          userSelect: 'none',
        }}
      >
        <span style={{ fontSize: 10, color: '#8888a0', fontFamily: "'JetBrains Mono', monospace" }}>
          {agentId}
        </span>
        <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
          {/* AD-721a: Captain Edit button. Disabled while the Counselor
              propose flow has a pending proposedDsl (prevents dual-edit
              collision). */}
          <button
            data-testid="avatar-edit-toggle"
            ref={editorToggleRef}
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              setEditorOpen((v) => !v);
              if (editorOpen) {
                // Closing -- clear any preview URL.
                setEditorPreviewUrl(null);
              }
            }}
            disabled={!!proposedDsl}
            aria-label={editorOpen ? 'Close avatar editor' : 'Edit avatar'}
            style={{
              background: editorOpen ? 'rgba(96, 144, 240, 0.18)' : 'none',
              border: '1px solid transparent',
              borderColor: editorOpen ? 'rgba(96, 144, 240, 0.4)' : 'transparent',
              color: proposedDsl ? '#444460' : (editorOpen ? '#6090f0' : '#8888a0'),
              cursor: proposedDsl ? 'not-allowed' : 'pointer',
              padding: '0 6px',
              fontSize: 10,
              fontFamily: "'JetBrains Mono', monospace",
            }}
          >
            edit
          </button>
          <button
            data-avatar-close
            onClick={onClose}
            aria-label="Close avatar"
            style={{
              background: 'none',
              border: 'none',
              color: '#8888a0',
              cursor: 'pointer',
              padding: 2,
              display: 'flex',
              alignItems: 'center',
            }}
          >
            {/* Inline SVG close glyph (HXI Design Principle #3 — no emoji). */}
            <svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor"
                 strokeWidth="1.5" strokeLinecap="round">
              <line x1="3" y1="3" x2="13" y2="13" />
              <line x1="13" y1="3" x2="3" y2="13" />
            </svg>
          </button>
        </div>
      </div>

      {/* Canvas region. Explicit dimensions because R3F's ResizeObserver
          sometimes misses the initial flex measurement after the popout-in
          animation, leaving the avatar at 0x0 (blank frame) and freezing
          useFrame. Falling back to width/height props keeps the renderer
          synced with our state. */}
      <div style={{
        width: size.w,
        height: Math.max(0, size.h - 22),
        position: 'relative',
      }}>
        <Canvas
          camera={{ position: [0, 1.45, 0.85], fov: 28 }}
          gl={{ antialias: true, toneMappingExposure: 1.0 }}
          flat
          frameloop="always"
        >
          {/* `flat` disables ACES tone mapping which over-brightens MToon.
              Total light kept low so the model doesn't blow out. */}
          <ambientLight intensity={0.4} />
          <directionalLight position={[1, 2, 2]} intensity={0.6} />
          <Suspense fallback={null}>
            {showVRM ? (
              <CrewVRM
                vrmUrl={activeVrmUrl!}
                agentId={agentId}
                expressionOverrides={appearance?.expression_overrides ?? {}}
                signals={agentSignals}
                onLoadError={() => {
                  if (activeLoad.current === loadIdentity) setFailedAttempt(loadIdentity);
                }}
                restingExpression={appearance?.dsl?.expression_resting ?? null}
              />
            ) : (
              <ParametricAvatar tint={tint} signals={agentSignals} agentId={agentId} />
            )}
          </Suspense>
          {/* Drag to rotate, scroll to zoom — pivot on the head. */}
          <OrbitControls target={[0, 1.42, 0]} enablePan={false} minDistance={0.3} maxDistance={3} />
        </Canvas>
        {loadFailed && (
          <div role="status" aria-label="Avatar asset status" style={{
            position: 'absolute', left: 8, right: 8, bottom: 8,
            display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8,
            padding: 6, background: 'rgba(10,10,18,0.92)', color: '#e0dcd4', fontSize: 11,
          }}>
            <span>Avatar unavailable.</span>
            <button type="button" aria-label="Retry avatar" title="Retry avatar" data-hxi-focus=""
              onClick={() => setRetryAttempt(attempt => attempt + 1)}
              style={{ background: 'none', border: 'none', color: '#f0b060', cursor: 'pointer', display: 'flex', padding: 4 }}>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M20 7v5h-5M4 17v-5h5M6.1 7a7 7 0 0 1 11.6-2L20 8M4 16l2.3 3A7 7 0 0 0 17.9 17" />
              </svg>
            </button>
          </div>
        )}
      </div>

      {/* AD-721a: Captain inline avatar editor. Mounted below the canvas
          when the title-bar "edit" button is toggled on. Uses the AD-721d-3
          preview path (does NOT consume AD-721d-1 iteration slots). */}
      {editorOpen && (
        <CrewAvatarEditor
          agentId={agentId}
          currentDsl={appearance?.dsl ?? null}
          onPreviewUrlChange={setEditorPreviewUrl}
          onApproved={() => {
            setEditorOpen(false);
            setEditorPreviewUrl(null);
          }}
          onCancelled={() => {
            setEditorOpen(false);
            setEditorPreviewUrl(null);
          }}
        />
      )}

      {/* AD-721d + AD-721d-1: Captain approval bar with revision-cycle support. */}
      {proposedDsl && (() => {
        const changed = diffAvatarDsl(previousDsl ?? null, proposedDsl);
        const labelStyle: React.CSSProperties = {
          color: '#8888a0', fontSize: 10, marginRight: 4,
        };
        const valueStyle = (path: string): React.CSSProperties => ({
          color: changed.has(path) ? '#f0b060' : '#ccccd8',
          background: changed.has(path) ? 'rgba(240, 176, 96, 0.12)' : 'transparent',
          padding: changed.has(path) ? '0 4px' : 0,
          borderRadius: 2,
        });
        const prevStyle: React.CSSProperties = {
          color: '#666680', fontSize: 9, textDecoration: 'line-through', marginLeft: 4,
        };
        const renderField = (path: string, label: string, curr: unknown, prev: unknown) => (
          <div style={{ display: 'flex', alignItems: 'baseline', gap: 4, lineHeight: 1.4 }}>
            <span style={labelStyle}>{label}</span>
            <span style={valueStyle(path)} data-diff-path={path}>{String(curr)}</span>
            {changed.has(path) && prev !== undefined && prev !== null && (
              <span style={prevStyle} data-diff-prev={path}>{String(prev)}</span>
            )}
          </div>
        );

        return (
          <div
            data-testid="approval-bar"
            data-iteration={iter}
            data-max-iterations={maxIter}
            style={{
              flex: '0 0 auto',
              padding: '6px 8px',
              background: 'rgba(240, 176, 96, 0.06)',
              borderTop: '1px solid rgba(240, 176, 96, 0.15)',
              display: 'flex',
              flexDirection: 'column',
              gap: 6,
              fontSize: 11,
              fontFamily: "'JetBrains Mono', monospace",
              color: '#ccccd8',
            }}
          >
            {/* Structured parametric description (with diff highlights) */}
            <div data-testid="parametric-description" style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <span style={{ color: '#f0b060', fontSize: 10 }}>
                  Proposal {iter} / {maxIter}
                </span>
                {/* Hair-color swatch (small SVG square, no emoji) */}
                <svg width="10" height="10" viewBox="0 0 10 10" aria-label="hair color">
                  <rect
                    x="0" y="0" width="10" height="10" rx="2"
                    fill={`hsl(${proposedDsl.hair?.color_hsl?.[0] ?? 0}, ${proposedDsl.hair?.color_hsl?.[1] ?? 0}%, ${proposedDsl.hair?.color_hsl?.[2] ?? 0}%)`}
                  />
                </svg>
                {/* Outfit-color swatch */}
                <svg width="10" height="10" viewBox="0 0 10 10" aria-label="outfit color">
                  <rect
                    x="0" y="0" width="10" height="10" rx="2"
                    fill={proposedDsl.outfit?.primary_color ?? '#2a4a6a'}
                  />
                </svg>
              </div>
              {renderField('body.type',            'body',     proposedDsl.body?.type,            previousDsl?.body?.type)}
              {renderField('body.height_cm',       'h(cm)',    proposedDsl.body?.height_cm,       previousDsl?.body?.height_cm)}
              {renderField('hair.style',           'hair',     proposedDsl.hair?.style,           previousDsl?.hair?.style)}
              {renderField('face.warmth',          'warmth',   proposedDsl.face?.warmth,          previousDsl?.face?.warmth)}
              {renderField('face.jaw',             'jaw',      proposedDsl.face?.jaw,             previousDsl?.face?.jaw)}
              {renderField('face.eyes',            'eyes',     proposedDsl.face?.eyes,            previousDsl?.face?.eyes)}
              {renderField('outfit.style',         'outfit',   proposedDsl.outfit?.style,         previousDsl?.outfit?.style)}
              {renderField('expression_resting',   'resting',  proposedDsl.expression_resting,    previousDsl?.expression_resting)}
              {proposedDsl.notes && (
                <div style={{ color: '#8888a0', fontSize: 10, marginTop: 2, fontStyle: 'italic' }}>
                  {proposedDsl.notes}
                </div>
              )}
            </div>

            {/* Action row: Approve / Request revision / Reject */}
            <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
              <span style={{ flex: 1 }} />
              {/* AD-721d-3: Render preview — invokes the BlenderRenderer and
                  swaps the viewer to the proposed VRM before approval. */}
              {onRenderPreview && (
                <button
                  data-testid="render-preview-btn"
                  onClick={() => { if (!previewInFlight) void onRenderPreview(); }}
                  aria-label="Render avatar preview"
                  aria-disabled={!!previewInFlight}
                  disabled={!!previewInFlight}
                  title={previewError
                    ? `Preview unavailable: ${previewError}`
                    : (previewInFlight ? 'Rendering preview…' : 'Render preview')}
                  style={{
                    background: 'none',
                    border: `1px solid ${previewInFlight ? 'rgba(136,136,160,0.25)' : 'rgba(240,176,96,0.4)'}`,
                    color: previewInFlight ? '#666680' : '#f0b060',
                    cursor: previewInFlight ? 'wait' : 'pointer',
                    padding: '2px 6px', borderRadius: 3, display: 'flex', alignItems: 'center',
                  }}
                >
                  {/* Eye/preview glyph — stroke-based, no emoji. */}
                  <svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor"
                       strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M1 8s2.5-5 7-5 7 5 7 5-2.5 5-7 5-7-5-7-5z" />
                    <circle cx="8" cy="8" r="2" />
                  </svg>
                </button>
              )}
              {previewError && (
                <span
                  data-testid="preview-error"
                  style={{ color: '#8888a0', fontSize: 10, fontStyle: 'italic' }}
                >
                  preview unavailable
                </span>
              )}
              <button
                data-testid="approve-dsl-btn"
                onClick={() => onApproveDsl?.(proposedDsl)}
                aria-label="Approve avatar design"
                title="Approve"
                style={{
                  background: 'none', border: '1px solid rgba(240, 176, 96, 0.4)',
                  color: '#f0b060', cursor: 'pointer', padding: '2px 6px',
                  borderRadius: 3, display: 'flex', alignItems: 'center',
                }}
              >
                <svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor"
                     strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M3 8l3.5 3.5L13 4.5" />
                </svg>
              </button>
              <button
                data-testid="request-revision-btn"
                ref={revisionToggleRef}
                onClick={() => setRevisionOpen((v) => !v)}
                aria-label="Request avatar design revision"
                aria-disabled={atCap}
                disabled={atCap}
                title={atCap
                  ? `Maximum revisions reached (${maxIter}). Approve or reject.`
                  : 'Request revision'}
                style={{
                  background: 'none',
                  border: `1px solid ${atCap ? 'rgba(136, 136, 160, 0.25)' : 'rgba(240, 176, 96, 0.4)'}`,
                  color: atCap ? '#666680' : '#f0b060',
                  cursor: atCap ? 'not-allowed' : 'pointer',
                  padding: '2px 6px', borderRadius: 3, display: 'flex', alignItems: 'center',
                }}
              >
                {/* Curved arrow / revise glyph — stroke-based, no emoji. */}
                <svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor"
                     strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M2 8a6 6 0 0 1 10.5-4" />
                  <path d="M13 2v3h-3" />
                  <path d="M14 8a6 6 0 0 1-10.5 4" />
                  <path d="M3 14v-3h3" />
                </svg>
              </button>
              <button
                data-testid="reject-dsl-btn"
                onClick={() => { setRevisionOpen(false); onRejectDsl?.(); }}
                aria-label="Reject avatar design"
                title="Reject"
                style={{
                  background: 'none', border: '1px solid rgba(136, 136, 160, 0.4)',
                  color: '#8888a0', cursor: 'pointer', padding: '2px 6px',
                  borderRadius: 3, display: 'flex', alignItems: 'center',
                }}
              >
                <svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor"
                     strokeWidth="1.5" strokeLinecap="round">
                  <line x1="3" y1="3" x2="13" y2="13" />
                  <line x1="13" y1="3" x2="3" y2="13" />
                </svg>
              </button>
            </div>

            {/* Inline revision textarea (expands when Request revision is clicked) */}
            {revisionOpen && !atCap && (
              // AD-1308 S2a (S2-D6): an inner layer of the crew room; Escape hides the note (its text is kept), not the avatar window or the room.
              <div
                data-testid="revision-textarea-wrap"
                onKeyDown={(e) => { if (e.key === 'Escape' && !e.defaultPrevented) { e.preventDefault(); setRevisionOpen(false); } }}
                style={{ display: 'flex', flexDirection: 'column', gap: 4 }}
              >
                <textarea
                  data-testid="revision-note"
                  value={revisionNote}
                  onChange={(e) => setRevisionNote(e.target.value.slice(0, 280))}
                  placeholder="What should the agent change? (≤ 280 chars)"
                  rows={2}
                  style={{
                    width: '100%', resize: 'vertical', fontSize: 11,
                    fontFamily: "'JetBrains Mono', monospace",
                    background: 'rgba(0, 0, 0, 0.3)',
                    color: '#ccccd8',
                    border: '1px solid rgba(240, 176, 96, 0.25)',
                    borderRadius: 3, padding: 4,
                  }}
                />
                <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  <span
                    data-testid="revision-counter"
                    style={{
                      fontSize: 9,
                      color: revisionNote.length >= 280
                        ? '#cc6666'
                        : revisionNote.length >= 250 ? '#f0b060' : '#666680',
                    }}
                  >
                    {revisionNote.length} / 280
                  </span>
                  <span style={{ flex: 1 }} />
                  {onMediateRevision && counselorOnline && (
                    <button
                      data-testid="mediate-revision-btn"
                      onClick={async () => {
                        const note = revisionNote.trim();
                        if (!note || mediating) return;
                        setMediating(true);
                        setMediateError(null);
                        try {
                          const result = await onMediateRevision(note);
                          if (result.error) {
                            setMediateError(result.error);
                          } else {
                            setMediateRefined(result.refined_hint ?? null);
                            setMediateIteration(result.proposal_iteration ?? null);
                            if (result.refined_hint) {
                              setRevisionNote(result.refined_hint.slice(0, 280));
                            }
                          }
                        } catch (e: any) {
                          setMediateError(String(e?.message || e));
                        } finally {
                          setMediating(false);
                        }
                      }}
                      disabled={!revisionNote.trim() || mediating}
                      aria-label="Counselor-mediate revision"
                      title="Refine through Counselor before submitting"
                      style={{
                        background: 'none',
                        border: '1px solid rgba(240, 176, 96, 0.4)',
                        color: revisionNote.trim() && !mediating ? '#f0b060' : '#666680',
                        cursor: revisionNote.trim() && !mediating ? 'pointer' : 'not-allowed',
                        padding: '2px 6px', borderRadius: 3, display: 'flex', alignItems: 'center',
                        marginRight: 4,
                      }}
                    >
                      {/* Mediator / connector glyph — stroke-based. Two circles + bridge. */}
                      <svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor"
                           strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                        <circle cx="4" cy="8" r="2" />
                        <circle cx="12" cy="8" r="2" />
                        <path d="M6 8h4" />
                      </svg>
                    </button>
                  )}
                  <button
                    data-testid="submit-revision-btn"
                    onClick={async () => {
                      const note = revisionNote.trim();
                      if (!note) return;
                      await onRequestRevision?.(note);
                      setRevisionNote('');
                      setRevisionOpen(false);
                    }}
                    disabled={!revisionNote.trim()}
                    aria-label="Submit revision request"
                    title="Submit revision"
                    style={{
                      background: 'none',
                      border: '1px solid rgba(240, 176, 96, 0.4)',
                      color: revisionNote.trim() ? '#f0b060' : '#666680',
                      cursor: revisionNote.trim() ? 'pointer' : 'not-allowed',
                      padding: '2px 6px', borderRadius: 3, display: 'flex', alignItems: 'center',
                    }}
                  >
                    {/* Paper-plane / send glyph — stroke-based. */}
                    <svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor"
                         strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                      <path d="M2 8l12-5-5 12-2-5z" />
                      <path d="M7 10l5-7" />
                    </svg>
                  </button>
                </div>
                {mediateRefined && (
                  <div
                    data-testid="mediate-refined-panel"
                    style={{
                      fontSize: 10, color: '#aaaac0',
                      background: 'rgba(0, 0, 0, 0.2)',
                      padding: 4, borderRadius: 3,
                      border: '1px solid rgba(240, 176, 96, 0.2)',
                    }}
                  >
                    <strong style={{ color: '#f0b060' }}>Counselor refined:</strong>{' '}
                    {mediateRefined}
                    {mediateIteration != null && (
                      <span
                        data-testid="mediate-iteration-chip"
                        style={{ marginLeft: 6, color: '#666680' }}
                      >
                        (iter {mediateIteration})
                      </span>
                    )}
                  </div>
                )}
                {mediateError && (
                  <div
                    data-testid="mediate-error"
                    style={{ fontSize: 10, color: '#cc6666' }}
                  >
                    Mediation error: {mediateError}
                  </div>
                )}
              </div>
            )}
          </div>
        );
      })()}

      {/* Resize handle (bottom-right corner). */}
      <div
        onMouseDown={startResize}
        aria-label="Resize avatar"
        style={{
          position: 'absolute',
          right: 0,
          bottom: 0,
          width: 16,
          height: 16,
          cursor: 'nwse-resize',
          zIndex: 2,
        }}
      >
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="#8888a0"
             strokeWidth="1.25" strokeLinecap="round">
          <line x1="5" y1="14" x2="14" y2="5" />
          <line x1="9" y1="14" x2="14" y2="9" />
        </svg>
      </div>
    </div>,
    document.body,
  );
}
