/* AD-1312 S4 (S4-D11): Personnel's box from its stored rectangle, mode and window, applied at render and never stored. */
import type { WardRoomDisplayMode, WardRoomWindowRect } from '../../store/useStore';
import { PERSONNEL_DEFAULT_RECT } from '../../store/useStore';
import { TOP_BAND_BOTTOM } from '../shell/topBand';

export const PERSONNEL_FULL_BELOW = 768;          // S3-D5's threshold
export const PERSONNEL_PANES_STACK_BELOW = 640;   // S4-D11: the record pane is the box minus 262 px (261 docked), its section 48 px less (measured)
export const PERSONNEL_ROSTER_SHARE = 0.4;        // S4-D11 (S3-D5's share)
export const PERSONNEL_ROSTER_MIN = 160;          // S4-D11 (S3-D5's floor)
export const PERSONNEL_STACKED_PADDING = 16;      // S4-D11 (S3-D5's stacked padding)
const DOCKED_WIDTH = 520;
const MAX_INSET = 16;

export interface PersonnelPlacement { left: number; top: number; width: number; height: number; full: boolean; stacked: boolean }

const finite = (value: number, fallback: number): number => (Number.isFinite(value) ? value : fallback);
const clamp = (value: number, low: number, high: number): number => Math.min(Math.max(value, low), Math.max(low, high));

export function personnelRect(stored: WardRoomWindowRect, mode: WardRoomDisplayMode, innerWidth: number, innerHeight: number): PersonnelPlacement {
  const usable = Math.max(0, innerHeight - TOP_BAND_BOTTOM);
  const placed = (left: number, top: number, width: number, height: number, full: boolean): PersonnelPlacement => (
    { left, top, width, height, full, stacked: width < PERSONNEL_PANES_STACK_BELOW }
  );
  if (innerWidth < PERSONNEL_FULL_BELOW) return placed(0, TOP_BAND_BOTTOM, innerWidth, usable, true);
  if (mode === 'docked') return placed(innerWidth - Math.min(DOCKED_WIDTH, innerWidth), TOP_BAND_BOTTOM, Math.min(DOCKED_WIDTH, innerWidth), usable, false);
  if (mode === 'maximized') return placed(MAX_INSET, TOP_BAND_BOTTOM, innerWidth - 2 * MAX_INSET, Math.max(0, usable - MAX_INSET), false);
  const width = Math.min(finite(stored.w, PERSONNEL_DEFAULT_RECT.w), innerWidth);
  const height = Math.min(finite(stored.h, PERSONNEL_DEFAULT_RECT.h), usable);
  const left = clamp(finite(stored.x, PERSONNEL_DEFAULT_RECT.x), 0, innerWidth - width);
  const top = clamp(finite(stored.y, PERSONNEL_DEFAULT_RECT.y), TOP_BAND_BOTTOM, innerHeight - height);
  return placed(left, top, width, height, false);
}

export const rosterCap = (height: number): number => Math.max(PERSONNEL_ROSTER_MIN, Math.round(PERSONNEL_ROSTER_SHARE * height));
