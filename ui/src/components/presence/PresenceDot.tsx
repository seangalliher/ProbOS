// AD-930: Teams-style crew presence dot. Pure presentational.
// Color encodes presence; motion (amber pulse) encodes "working"
// (HXI #4 — motion communicates state). Inline SVG-style circle via a
// styled <span>, NO emoji (HXI #3).
// AD-1312 S1a: 'unknown' (no reading for this agent) is a hollow ring, never "offline", and the wire's `working`
// is read as "Recently active": the route only knows an operation finished within the presence window.
import type { PresenceDisplay } from '../crew/crewTruth';

const PRESENCE_COLOR: Record<PresenceDisplay, string> = {
  online: '#60c070',     // alive + idle — calm green
  working: '#f0b060',    // active — amber (HXI active color), pulses
  in_meeting: '#5090d0', // in a meeting room — blue
  offline: '#666680',    // not alive — dim
  unknown: '#666680',    // no reading — the same dim, drawn as a ring
};

const PRESENCE_LABEL: Record<PresenceDisplay, string> = {
  online: 'Online',
  working: 'Recently active',
  in_meeting: 'In a meeting',
  offline: 'Offline',
  unknown: 'Availability unknown',
};

const PRESENCE_TITLE: Partial<Record<PresenceDisplay, string>> = {
  working: 'An operation completed within the presence window; not a live work signal',
};

export function PresenceDot({ state, size = 8, title }: {
  state: PresenceDisplay;
  size?: number;
  title?: string;
}) {
  const color = PRESENCE_COLOR[state] ?? PRESENCE_COLOR.offline;
  const label = title ?? PRESENCE_LABEL[state] ?? 'Offline';
  const hint = title ?? PRESENCE_TITLE[state] ?? label;
  const pulsing = state === 'working';
  const hollow = state === 'unknown';
  return (
    <>
      <style>{`@keyframes presenceDotPulse{0%,100%{opacity:1}50%{opacity:.45}}`}</style>
      <span
        data-testid="presence-dot"
        data-presence={state}
        data-pulse={pulsing ? 'true' : undefined}
        role="img"
        aria-label={label}
        title={hint}
        style={{
          display: 'inline-block',
          width: size,
          height: size,
          borderRadius: '50%',
          background: hollow ? 'transparent' : color,
          border: hollow ? `1.5px solid ${color}` : undefined,
          boxSizing: hollow ? 'border-box' : undefined,
          flexShrink: 0,
          boxShadow: pulsing ? `0 0 4px ${color}` : 'none',
          animation: pulsing ? 'presenceDotPulse 1.8s ease-in-out infinite' : 'none',
        }}
      />
    </>
  );
}
