import { useRef } from 'react';

import { Button } from '../ui/Button';
import { useInsetProducer } from '../ui/indicatorInset';
import { font, motion, z } from '../ui/tokens';

export const BRIDGE_PANEL_ID = 'bridge-panel';
export const BRIDGE_LAUNCHER_ID = 'bridge-launcher';

/* ── Bridge launcher (AD-325; AD-1202 1a) ──
 *
 * The BRIDGE toggle, moved out of IntentSurface onto the shared Button. It
 * reports and controls the panel (`aria-expanded`, `aria-controls`) and stays
 * in the accessibility tree while the Bridge is open: it is the control that
 * toggles it, so hiding it would hide the panel's state. What leaves is only
 * its Tab stop (`tabIndex=-1`): the open panel covers it (opacity 0), so a
 * keyboard user would otherwise land on a control they cannot see. */
export function BridgeLauncher({ open, badgeCount, onToggle }: {
  open: boolean;
  badgeCount: number;
  onToggle: () => void;
}): React.JSX.Element {
  const ref = useRef<HTMLButtonElement>(null);
  // The toggle's rect, for the quarters to start below it (AD-1308 S3c-D6).
  useInsetProducer('launcher', 'top', () => [ref.current]);
  return (
    <Button
      ref={ref}
      id={BRIDGE_LAUNCHER_ID}
      aria-expanded={open}
      aria-controls={BRIDGE_PANEL_ID}
      tabIndex={open ? -1 : undefined}
      onClick={onToggle}
      style={{
        position: 'fixed',
        top: 12,
        right: 12,
        zIndex: z.launcher,
        padding: '3px 8px',
        borderRadius: 4,
        border: '1px solid rgba(255, 255, 255, 0.15)',
        background: open ? 'rgba(240, 176, 96, 0.2)' : 'transparent',
        color: badgeCount > 0 ? '#f0b060' : (open ? '#f0b060' : '#888'),
        fontSize: 9,
        fontWeight: 600,
        cursor: 'pointer',
        letterSpacing: 1,
        pointerEvents: 'auto',
        fontFamily: font.mono,
        opacity: open ? 0 : 1,
        transition: motion.fade,
      }}
    >
      {'BRIDGE' + (badgeCount > 0 ? ` (${badgeCount})` : '')}
    </Button>
  );
}
