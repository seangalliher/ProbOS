/* AD-1378 (#1935) S1-H: the Captain's mute control for one crew member's hearing.
 *
 * One real <button>: "Mute" while the server says hearing is on, "Unmute" while it says muted. While the
 * mute state has not been read yet it says "Mute" without `aria-pressed` (muting is the safe direction).
 * It is never disabled (a privacy control the Captain must always be able to press) and it flips
 * nothing itself: the label follows the store, which changes only on the server's answer. While a POST
 * is in flight it says so through aria-busy. It sets no outline, so the browser's focus ring stays.
 * UH2's lesson start reuses it. */
import { useHearingStore } from '../../store/useHearingStore';

const AMBER = '#f0b060';

export function HearingMuteButton({ agentId }: { agentId: string }) {
  const agent = useHearingStore((s) => s.agents[agentId]);
  const pending = useHearingStore((s) => s.pending[agentId] === true);
  const mute = useHearingStore((s) => s.mute);
  const unmute = useHearingStore((s) => s.unmute);
  if (agent === undefined) return null;
  const muted = agent.muteKnown && agent.muted;
  const callsign = agent.callsign || agentId;
  return (
    <button
      type="button"
      data-testid={`hearing-mute-button-${agentId}`}
      aria-label={muted ? `Unmute hearing for ${callsign}` : `Mute hearing for ${callsign}`}
      aria-pressed={agent.muteKnown ? muted : undefined}
      aria-busy={pending}
      onClick={() => { void (muted ? unmute(agentId) : mute(agentId)); }}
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
}
