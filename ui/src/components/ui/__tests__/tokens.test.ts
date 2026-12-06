/**
 * AD-1202 1a: the tokens are the values already in the tree, moved and named.
 * These tests pin that claim: a token that drifts from the literal it replaced
 * would change whatever reads it. They guard the values themselves, the ring's
 * CSS and the old `HxiApprovalFocus` name.
 */
import { describe, it, expect } from 'vitest';

import { color, size, z } from '../tokens';
import { FOCUS_RING_CSS, FocusRingStyle } from '../FocusRingStyle';
import { HxiApprovalFocus } from '../../approvals/HxiApprovalFocus';
import { STATION_META, STATION_ORDER } from '../../bridge/stations';

/** The ring as it stood in approvals/HxiApprovalFocus.tsx before AD-1202 1a (3e286500). */
const PRE_1A_RING =
  '\n[data-hxi-focus]:focus{outline:none}\n'
  + '[data-hxi-focus]:focus-visible{outline:1px solid #f0b060;outline-offset:-1px}\n';

/** Every colour literal the tokens replace. Adding a token means adding its literal here on purpose. */
const COLOURS_ALREADY_IN_THE_TREE = [
  '#f0b060', '#888', '#666', '#666680', '#c8cee0',
  'rgba(10, 10, 18, 0.92)', 'rgba(240, 176, 96, 0.15)', 'rgba(255,255,255,0.06)',
  '#b080d0', '#50b0a0', '#5090d0', '#d0a030', '#70a0d0',
  '#8888a0', // AD-1202 1b (D25): Field's label; BridgeEnvironment.tsx:67, BridgeCommunications.tsx:41
];

describe('AD-1202 1a design tokens', () => {
  it("z-layers keep today's order and values", () => {
    // S3c-D7 (P11): `menu` is new, between `overlay` and `modal`; every other value is unchanged.
    expect(z).toEqual({
      hud: 20, launcher: 25, bridge: 26, room: 27, overlay: 30, menu: 35, modal: 40,
      welcome: 100, ambient: 200, cameraPreview: 998, indicator: 999,
    });
    const ordered = [z.hud, z.launcher, z.bridge, z.room, z.overlay, z.menu, z.modal];
    expect(ordered).toEqual([...ordered].sort((a, b) => a - b));
    expect(new Set(ordered).size).toBe(ordered.length);
  });

  it('station accents keep the colours STATION_META had before 1a, and STATION_META reads them', () => {
    expect(color.station).toEqual({
      communications: '#b080d0', personnel: '#50b0a0', science: '#5090d0',
      operations: '#d0a030', engineering: '#70a0d0', command: '#f0b060',
    });
    for (const id of STATION_ORDER) {
      expect(STATION_META[id].accent).toBe(color.station[id]);
    }
  });

  it('every colour is a value already in the tree', () => {
    const values = Object.values(color).flatMap(v => (typeof v === 'string' ? [v] : Object.values(v)));
    expect(new Set(values)).toEqual(new Set(COLOURS_ALREADY_IN_THE_TREE));
  });

  it('minTarget is 24', () => {
    expect(size.minTarget).toBe(24);
  });

  it('FOCUS_RING_CSS equals the pre-1a ring, byte for byte', () => {
    expect(FOCUS_RING_CSS).toBe(PRE_1A_RING);
  });

  it('the old HxiApprovalFocus name is the same component, so no consumer import changes', () => {
    expect(HxiApprovalFocus).toBe(FocusRingStyle);
  });

  it('FocusRingStyle renders the ring as its one style element', () => {
    const element = FocusRingStyle();

    expect(element.type).toBe('style');
    expect(element.props.children).toBe(PRE_1A_RING);
  });
});
