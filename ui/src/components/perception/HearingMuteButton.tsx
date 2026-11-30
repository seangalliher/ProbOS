/* AD-1378 (#1935) S1-H: the Captain's mute control for one crew member's hearing.
 *
 * One real <button>: "Mute" while the server says hearing is on, "Unmute" while it says muted. While the
 * mute state has not been read yet it says "Mute" without `aria-pressed` (muting is the safe direction).
 * It is never disabled (a privacy control the Captain must always be able to press) and it flips
 * nothing itself: the label follows the store, which changes only on the server's answer. While a POST
 * is in flight it says so through aria-busy. It sets no outline, so the browser's focus ring stays.
 * UH2's lesson start reuses it.
 *
 * `fallback` (UH2-r1a) is for a caller that knows the mute state from another source (the lessons status)
 * while the hearing store does not: it stands in for an entry that is missing or whose mute state nothing
 * has reported, so the control still exists and still goes through the store's POST. The store's refusal text
 * for her is shown beside it then, where no hearing row exists to show it. `onSettled` runs after the action
 * and the read that follows it, so the caller can read its own state again. Without them nothing changes. */
import { useHearingStore } from '../../store/useHearingStore';

const AMBER = '#f0b060';

export interface MuteFallback {
  callsign: string;
  muted: boolean;
}

export interface HearingMuteButtonProps {
  agentId: string;
  fallback?: MuteFallback;
  onSettled?: () => void;
}

export function HearingMuteButton({ agentId, fallback, onSettled }: HearingMuteButtonProps) {
  const agent = useHearingStore((s) => s.agents[agentId]);
  const pending = useHearingStore((s) => s.pending[agentId] === true);
  const rowShown = useHearingStore((s) => (s.status === 'ready' || s.status === 'error') && s.agents[agentId] !== undefined);
  const notice = useHearingStore((s) => s.notice[agentId] ?? null);
  const mute = useHearingStore((s) => s.mute);
  const unmute = useHearingStore((s) => s.unmute);
  if (agent === undefined && fallback === undefined) return null;
  const known = agent !== undefined && agent.muteKnown;
  const muted = known ? agent.muted : fallback?.muted === true;
  const pressed = known || fallback !== undefined ? muted : undefined;
  const callsign = agent?.callsign || fallback?.callsign || agentId;
  const button = (
    <button
      type="button"
      data-testid={`hearing-mute-button-${agentId}`}
      aria-label={muted ? `Unmute hearing for ${callsign}` : `Mute hearing for ${callsign}`}
      aria-pressed={pressed}
      aria-busy={pending}
      onClick={() => {
        void (muted ? unmute(agentId) : mute(agentId)).then(() => onSettled?.());
      }}
      style={{
        fontSize: 9,
        padding: '2px 6px',
        background: muted ? 'rgba(240,176,96,0.18)' : 'transparent',
        border: `1px solid ${AMBER}`,
        color: AMBER,
        cursor: 'pointer',
        letterSpacing: 1,
        fontFamily: "'JetBrains Mono', monospace",
      }}
    >
      {muted ? 'Unmute' : 'Mute'}
    </button>
  );
  if (fallback === undefined || rowShown || notice === null) return button;
  return (
    <>
      {button}
      <span role="alert" data-testid={`hearing-mute-notice-${agentId}`} style={{ fontSize: 11, color: AMBER }}>{notice}</span>
    </>
  );
}
