/* AD-1378 (#1935) S1-H: hearing on/muted, the listening indicator and the speech mic, always visible.
 *
 * A sibling of CameraLiveIndicator in the same corner stack (the camera's corner, stacked below each
 * live camera or screen indicator), and for the same reason: it is a privacy indicator, so it sits above
 * the rest of the HXI. In either top corner it starts one step down, clear of the navigation band: the
 * BRIDGE toggle at `top: 12`, `right: 12` and the Crew button at the top left. It shows, for each crew
 * member whose hearing the vessel reports: whether hearing is on or muted (with the Captain's Mute/Unmute
 * button), or that it has not been read yet; a SEPARATE, more prominent indicator while her
 * input is open right now ("on" means she may listen, the indicator means she is listening); and what the
 * speech microphone opened. Every state shown is the server's: a GET, an event, or the answer to a
 * mute route. 503 `hearing_unavailable` (hearing disabled) hides the hearing block entirely. */
import { useLayoutEffect, useRef, type CSSProperties, type ReactNode } from 'react';

import { speechMicName, speechRefusalText } from '../../audio/speechMicGuard';
import { useCameraStore, type IndicatorCorner } from '../../store/useCameraStore';
import { useHearingStore, type HearingAgent } from '../../store/useHearingStore';
import { useScreenStore } from '../../store/useScreenStore';
import { publishIndicatorRect } from '../ui/indicatorInset';
import { HearingMuteButton } from './HearingMuteButton';
import { useHearingLifecycle } from './useHearingLifecycle';

const AMBER = '#f0b060';
const STROKE_DIM = '#666680';
const MONO = "'JetBrains Mono', monospace";
const STACK_STEP = 36;
const TEXT_STATE_UNKNOWN = 'Hearing: state not read yet';

// As CameraLiveIndicator.tsx (not exported there).
const CORNER_STYLES: Record<IndicatorCorner, CSSProperties> = {
  tl: { top: 8, left: 8 },
  tr: { top: 8, right: 8 },
  bl: { bottom: 8, left: 8 },
  br: { bottom: 8, right: 8 },
};

/** The camera indicator sits in the corner and the screen indicator STACK_STEP below it, whether or not the
 *  camera is live (CameraLiveIndicator.tsx:110-120). This block clears both: two steps when a screen is
 *  live, one when only a camera is, none otherwise. In both top corners it always starts at least one
 *  step down, so it never covers the navigation band: the BRIDGE toggle fixed at `top: 12`, `right: 12`
 *  (IntentSurface.tsx) and the Crew button at the top left (y=12 to 40). */
function stackOffset(corner: IndicatorCorner, cameraActive: boolean, screenActive: boolean): number {
  const slots = screenActive ? 2 : cameraActive ? 1 : 0;
  return STACK_STEP * Math.max(slots, corner === 'tl' || corner === 'tr' ? 1 : 0);
}

function placement(corner: IndicatorCorner, offset: number): CSSProperties {
  const base = CORNER_STYLES[corner];
  return 'top' in base
    ? { ...base, top: (base.top as number) + offset }
    : { ...base, bottom: (base.bottom as number) + offset };
}

/** Local `HH:MM`, with the local date (`YYYY-MM-DD HH:MM`) when it is not today; null when `iso` is not a time. */
export function formatLocalTime(iso: string, now: Date = new Date()): string | null {
  const when = new Date(iso);
  if (Number.isNaN(when.getTime())) return null;
  const pad = (n: number): string => String(n).padStart(2, '0');
  const time = `${pad(when.getHours())}:${pad(when.getMinutes())}`;
  const today = when.getFullYear() === now.getFullYear()
    && when.getMonth() === now.getMonth()
    && when.getDate() === now.getDate();
  return today ? time : `${when.getFullYear()}-${pad(when.getMonth() + 1)}-${pad(when.getDate())} ${time}`;
}

const panel: CSSProperties = {
  display: 'flex',
  alignItems: 'center',
  gap: 8,
  padding: '4px 10px',
  background: 'rgba(20,22,30,0.85)',
  border: `1px solid ${STROKE_DIM}`,
  borderRadius: 6,
  fontFamily: MONO,
  fontSize: 10,
  color: AMBER,
};

const alertPanel: CSSProperties = {
  ...panel,
  background: 'rgba(180,120,40,0.15)',
  border: '1px solid #c87830',
  color: '#e0c0a0',
};

function ListeningIndicator({ agent, fallbackLabel }: { agent: HearingAgent; fallbackLabel: string | null }) {
  const name = agent.callsign || agent.agent_id;
  const label = agent.listen_input_label ?? fallbackLabel;
  const input = label ? `input: ${label}` : 'input: not reported';
  return (
    <div
      role="status"
      aria-live="polite"
      aria-atomic="true"
      aria-label={`Listening: ${name}, ${input}`}
      data-testid={`hearing-listening-${agent.agent_id}`}
      style={{
        ...panel,
        gap: 10,
        padding: '8px 14px',
        background: 'rgba(180,40,40,0.15)',
        border: '1px solid #c84030',
        color: '#e0a0a0',
      }}
    >
      <svg width={12} height={12} viewBox="0 0 12 12" aria-hidden="true">
        <circle cx="6" cy="6" r="5" fill="#e04030" stroke={AMBER} strokeWidth={0.5}>
          <animate attributeName="opacity" values="1;0.4;1" dur="1s" repeatCount="indefinite" />
        </circle>
      </svg>
      <span style={{ fontSize: 12, fontWeight: 700, letterSpacing: 1.5 }}>LISTENING</span>{' '}
      <span style={{ fontSize: 11, fontWeight: 700 }}>{name}</span>{' '}
      <span style={{ fontSize: 10 }}>{input}</span>
    </div>
  );
}

function HearingRow({ agent, stale, pendingAction }: { agent: HearingAgent; stale: boolean; pendingAction: 'mute' | 'unmute' | undefined }) {
  const name = agent.callsign || agent.agent_id;
  let state: ReactNode = 'Hearing on';
  if (!agent.muteKnown) {
    state = TEXT_STATE_UNKNOWN;
  } else if (agent.muted) {
    const at = agent.mute_changed_at === null ? null : formatLocalTime(agent.mute_changed_at);
    if (agent.problem === 'profile_missing') state = 'Hearing muted: no profile';
    else if (at === null) state = 'Hearing muted';
    else state = <>Hearing muted since <time dateTime={agent.mute_changed_at ?? undefined}>{at}</time></>;
  }
  return (
    <div
      data-testid={`hearing-state-${agent.agent_id}`}
      data-muted={!agent.muteKnown ? 'unknown' : agent.muted ? 'true' : 'false'}
      style={panel}
    >
      <span style={{ fontWeight: 700 }}>{name}</span>
      <span
        data-testid={`hearing-state-text-${agent.agent_id}`}
        aria-live="polite"
        aria-atomic="true"
        style={{ color: agent.muteKnown && agent.muted ? '#e0c0a0' : AMBER }}
      >
        {state}
        {stale ? ' (not current)' : null}
        {pendingAction !== undefined ? <span> {pendingAction === 'mute' ? 'Muting…' : 'Unmuting…'}</span> : null}
      </span>
      <HearingMuteButton agentId={agent.agent_id} />
    </div>
  );
}

export default function HearingStatus() {
  useHearingLifecycle();
  const corner = useCameraStore((s) => s.indicatorCorner);
  const cameraActive = useCameraStore((s) => s.active);
  const screenActive = useScreenStore((s) => s.active);
  const status = useHearingStore((s) => s.status);
  const stale = useHearingStore((s) => s.stale);
  const notUnderstood = useHearingStore((s) => s.notUnderstood);
  const agents = useHearingStore((s) => s.agents);
  const input = useHearingStore((s) => s.input);
  const notice = useHearingStore((s) => s.notice);
  const pendingAction = useHearingStore((s) => s.pendingAction);
  const speech = useHearingStore((s) => s.speech);
  const regionRef = useRef<HTMLDivElement>(null);

  // AD-1308 S2b-D6: publish the measured rect of a top-corner block (null when nothing renders or it sits at the bottom) so the Bridge and the room clear it.
  useLayoutEffect(() => {
    const measure = () => {
      const el = regionRef.current;
      if (!el || (corner !== 'tl' && corner !== 'tr')) { publishIndicatorRect(null); return; }
      const r = el.getBoundingClientRect();
      publishIndicatorRect({ top: r.top, bottom: r.bottom, left: r.left, right: r.right });
    };
    measure();
    const observer = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(measure) : null;
    if (observer && regionRef.current) observer.observe(regionRef.current);
    window.addEventListener('resize', measure);
    return () => {
      observer?.disconnect();
      window.removeEventListener('resize', measure);
    };
  });
  // Unmount only: a re-render's cleanup must not publish null, or every subscriber would be notified twice.
  useLayoutEffect(() => () => publishIndicatorRect(null), []);

  // Hearing unavailable (or not read yet) hides the hearing block; the speech line stays.
  const showHearing = status === 'ready' || status === 'error';
  const entries = showHearing ? Object.values(agents) : [];
  const problem = !showHearing ? null
    : notUnderstood ? "The vessel's answer was not understood."
    : status === 'error' ? 'Could not read the hearing state from the vessel.'
    : null;
  // Nothing to show is no region at all (an empty landmark helps no one).
  if (entries.length === 0 && problem === null && speech === null) return null;
  const right = corner === 'tr' || corner === 'br';

  return (
    <div
      ref={regionRef}
      role="region"
      aria-label="Hearing"
      data-testid="hearing-status"
      data-corner={corner}
      style={{
        position: 'fixed',
        ...placement(corner, stackOffset(corner, cameraActive, screenActive)),
        zIndex: 999,
        display: 'flex',
        flexDirection: 'column',
        alignItems: right ? 'flex-end' : 'flex-start',
        gap: 6,
        maxWidth: 380,
      }}
    >
      {entries.filter((agent) => agent.listening).map((agent) => (
        <ListeningIndicator key={agent.agent_id} agent={agent} fallbackLabel={input?.label ?? null} />
      ))}
      {entries.map((agent) => (
        <HearingRow key={agent.agent_id} agent={agent} stale={stale} pendingAction={pendingAction[agent.agent_id]} />
      ))}
      {problem !== null && (
        <div data-testid="hearing-problem" aria-live="polite" style={panel}>{problem}</div>
      )}
      {entries.map((agent) => (notice[agent.agent_id] ? (
        <div key={agent.agent_id} role="alert" data-testid={`hearing-notice-${agent.agent_id}`} style={alertPanel}>
          {notice[agent.agent_id]}
        </div>
      ) : null))}
      {speech !== null && (speech.refusal !== null ? (
        <div role="alert" data-testid="speech-mic" style={alertPanel}>{speechRefusalText(speech.refusal)}</div>
      ) : (
        <div data-testid="speech-mic" style={{ ...panel, color: STROKE_DIM }}>
          {speech.armed ? `Speech mic: ${speechMicName(speech.label)}` : 'Speech mic: off'}
        </div>
      ))}
    </div>
  );
}
