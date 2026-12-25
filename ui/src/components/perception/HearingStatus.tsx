/* AD-1378 (#1935) S1-H: hearing on/muted, the listening indicator and the speech mic, always visible, except that
 * the Captain can hide the normal "Speech mic" line (AD-1435, #2260: Bridge, Environment).
 *
 * A sibling of CameraLiveIndicator in the same corner stack (the camera's corner, stacked below each
 * live camera or screen indicator), and for the same reason: it is a privacy indicator, so it sits above
 * the rest of the HXI. In either top corner it starts one step down, clear of the navigation band: the
 * BRIDGE toggle at `top: 12`, `right: 12` and the Crew button at the top left. In every corner it publishes
 * its measured rect (edge `top` in the top corners, `bottom` in the bottom ones), so the Bridge, the room
 * and the Navigate list start clear of it, or end above it. It shows, for each crew
 * member whose hearing the vessel reports: whether hearing is on or muted (with the Captain's Mute/Unmute
 * button), or that it has not been read yet; a SEPARATE, more prominent indicator while her
 * input is open right now ("on" means she may listen, the indicator means she is listening); and what the
 * speech microphone opened. The mute state in the hearing rows, and the listening indicator, are the vessel's:
 * a GET, an event, or the answer to a mute route. The speech microphone line and its refusal are the browser's own,
 * from the speech-mic guard (`speechMicGuard.ts`), not the vessel's.
 * 503 `hearing_unavailable` (hearing disabled) hides the hearing rows; the speech line can stay.
 *
 * Compact mounts it in the `flow` placement (BF-1133): a strip in the page's column, with the same rows. There it has no
 * corner and publishes no rect, because nothing beside it is covered. */
import { useRef, useSyncExternalStore, type CSSProperties, type ReactNode } from 'react';

import { speechMicName, speechRefusalText } from '../../audio/speechMicGuard';
import { useCameraStore, type IndicatorCorner } from '../../store/useCameraStore';
import { useHearingStore, type HearingAgent } from '../../store/useHearingStore';
import { useScreenStore } from '../../store/useScreenStore';
import { useInsetProducer } from '../ui/indicatorInset';
import { HearingMuteButton } from './HearingMuteButton';
import { getShowSpeechMicLabel, subscribeShowSpeechMicLabel } from './speechMicLabel';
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
 *  camera is live (CameraLiveIndicator.tsx, `screenCornerStyle`). This block clears both: two steps when a screen
 *  is live, one when only a camera is, none otherwise. In both top corners the camera indicators themselves start
 *  one step down, below the navigation band and the BRIDGE toggle (S3c-D11, F32), so the block steps one further. */
function stackOffset(corner: IndicatorCorner, cameraActive: boolean, screenActive: boolean): number {
  const slots = screenActive ? 2 : cameraActive ? 1 : 0;
  return STACK_STEP * (slots + (corner === 'tl' || corner === 'tr' ? 1 : 0));
}

function cornerPlacement(corner: IndicatorCorner, offset: number): CSSProperties {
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

/** BF-1133: the `flow` placement. No scroll box: an indicator that is scrolled away is hidden. */
const FLOW_STYLE: CSSProperties = {
  flex: '0 0 auto',
  display: 'flex',
  flexWrap: 'wrap',
  alignItems: 'flex-start',
  gap: 6,
  padding: '6px 12px',
  borderBottom: '1px solid rgba(240, 176, 96, 0.15)',
};

interface HearingStatusProps {
  /** `corner` (the default): fixed in the camera's corner. `flow`: a strip where it is mounted. */
  placement?: 'corner' | 'flow';
}

export default function HearingStatus({ placement = 'corner' }: HearingStatusProps) {
  const flow = placement === 'flow';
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
  // AD-1435: the switch hides the normal line only; a refusal always shows.
  const showLabel = useSyncExternalStore(subscribeShowSpeechMicLabel, getShowSpeechMicLabel);
  const speechLine = speech !== null && (speech.refusal !== null || showLabel) ? speech : null;
  const regionRef = useRef<HTMLDivElement>(null);

  // AD-1308 S2b-D6, S3c-D4, S3c-D9: publish the measured rect of the block as `hearing` in every corner (nothing when no block
  // renders): edge `top` in a top corner and `bottom` in a bottom one, so the Bridge, the room and the Navigate list clear it.
  // Above the early return below, so every render reaches it. In `flow` it publishes nothing.
  useInsetProducer('hearing', corner === 'tl' || corner === 'tr' ? 'top' : 'bottom', () => [flow ? null : regionRef.current]);

  // Hearing unavailable (or not read yet) hides the hearing block; the speech line stays.
  const showHearing = status === 'ready' || status === 'error';
  const entries = showHearing ? Object.values(agents) : [];
  const problem = !showHearing ? null
    : notUnderstood ? "The vessel's answer was not understood."
    : status === 'error' ? 'Could not read the hearing state from the vessel.'
    : null;
  // Nothing to show is no region at all (an empty landmark helps no one).
  if (entries.length === 0 && problem === null && speechLine === null) return null;
  const right = corner === 'tr' || corner === 'br';

  return (
    <div
      ref={regionRef}
      role="region"
      aria-label="Hearing"
      data-testid="hearing-status"
      data-corner={flow ? undefined : corner}
      style={flow ? FLOW_STYLE : {
        position: 'fixed',
        ...cornerPlacement(corner, stackOffset(corner, cameraActive, screenActive)),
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
      {speechLine !== null && (speechLine.refusal !== null ? (
        <div role="alert" data-testid="speech-mic" style={alertPanel}>{speechRefusalText(speechLine.refusal)}</div>
      ) : (
        <div data-testid="speech-mic" style={{ ...panel, color: STROKE_DIM }}>
          {speechLine.armed ? `Speech mic: ${speechMicName(speechLine.label)}` : 'Speech mic: off'}
        </div>
      ))}
    </div>
  );
}
