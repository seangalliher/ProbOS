import { TOP_BAND_BOTTOM } from '../shell/topBand';
import { BRIDGE_SIDE_BY_SIDE_MIN_WIDTH } from '../../navigation/host';

export type SettingsLayout = 'stacked' | 'single' | 'wide';
export interface SettingsRect { top: number; left: number; right: number; bottom: number }

/** The Bridge's width (BridgePanel.tsx:402, not exported there). */
export const SETTINGS_BRIDGE_WIDTH = 380;
/** AD-1312 S3 (S3-D5): below this the section list sits above the fields; measured at 768 px, the 28 text rows overflow beside it. */
export const SETTINGS_STACK_BELOW = 768;
/** At and above this a field's label sits beside its control; two columns need about 915 px. */
export const SETTINGS_WIDE_MIN = 1024;

/** AD-1312 S3 (S3-D6): below the band; beside the Bridge when it is open beside the slot (800 px and up). */
export function settingsRect(viewportWidth: number, bridgeOpen: boolean): SettingsRect {
  const right = bridgeOpen && viewportWidth >= BRIDGE_SIDE_BY_SIDE_MIN_WIDTH ? SETTINGS_BRIDGE_WIDTH : 0;
  return { top: TOP_BAND_BOTTOM, left: 0, right, bottom: 0 };
}

export function settingsLayout(panelWidth: number): SettingsLayout {
  if (panelWidth < SETTINGS_STACK_BELOW) return 'stacked';
  return panelWidth < SETTINGS_WIDE_MIN ? 'single' : 'wide';
}

export function stackedSidebarMaxHeight(viewportHeight: number): number {
  return Math.max(160, Math.round(0.4 * (viewportHeight - TOP_BAND_BOTTOM)));
}
