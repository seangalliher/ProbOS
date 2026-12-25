/** AD-1434 (#2261): the small head and eye movements that go with a call status. Plain numbers: `CrewVRM` adds them
 *  to its procedural head. No expression and no mouth shape is involved. */
import type { CallStatusKind } from './callStatus';

/** Head angles in radians for a VRM 1 model (pitch above 0 is down, yaw above 0 is the member's left);
 *  eye angles in degrees as `vrm.lookAt` takes them (pitch below 0 is up). */
export interface HeadCue {
  pitch: number;
  yaw: number;
  roll: number;
  eyeYaw: number;
  eyePitch: number;
}

export const restCue = (): HeadCue => ({ pitch: 0, yaw: 0, roll: 0, eyeYaw: 0, eyePitch: 0 });

const NOD_S = 0.8;
const CLEAR_NOD = 0.2;
const SMALL_NOD = 0.07;
const LISTEN_PERIOD_S = 7;
const LISTEN_NOD_AT_S = 5;
const THINK_PERIOD_S = 5;
const THINK_ASIDE_S = 3.5;
const EASE_PER_S = 12;

/** One nod of `size` that starts at age 0. */
function nod(ageS: number, size: number): number {
  return ageS >= 0 && ageS < NOD_S ? size * Math.sin((Math.PI * ageS) / NOD_S) ** 2 : 0;
}

/** Writes into `out` the pose for a status that has lasted `ageS` seconds. */
export function headCueTarget(kind: CallStatusKind | undefined, ageS: number, out: HeadCue): HeadCue {
  out.pitch = 0;
  out.yaw = 0;
  out.roll = 0;
  out.eyeYaw = 0;
  out.eyePitch = 0;
  if (kind === 'listening') {
    out.roll = 0.07;
    out.pitch = nod((ageS % LISTEN_PERIOD_S) - LISTEN_NOD_AT_S, SMALL_NOD);
  } else if (kind === 'heard') {
    out.pitch = nod(ageS, CLEAR_NOD);
  } else if (kind === 'thinking' || (kind === 'still_thinking' && ageS % THINK_PERIOD_S < THINK_ASIDE_S)) {
    out.pitch = -0.06;
    out.yaw = 0.1;
    out.roll = 0.04;
    out.eyeYaw = 45;
    out.eyePitch = -35;
  }
  return out;
}

/** Moves `cue` toward `target`; the same path at any frame rate. */
export function easeCue(cue: HeadCue, target: HeadCue, deltaS: number): void {
  const k = 1 - Math.exp(-EASE_PER_S * deltaS);
  cue.pitch += (target.pitch - cue.pitch) * k;
  cue.yaw += (target.yaw - cue.yaw) * k;
  cue.roll += (target.roll - cue.roll) * k;
  cue.eyeYaw += (target.eyeYaw - cue.eyeYaw) * k;
  cue.eyePitch += (target.eyePitch - cue.eyePitch) * k;
}
