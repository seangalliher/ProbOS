/* BF-1153 (#2034 F404): what the source-bindings table says about a member who has a camera. Each text holds only what the
 * page was told: the vessel's roster (ambient vision), the browser's list of cameras, and the live camera's own settings.
 * Whom a frame reached is not among them. */
import { readResource } from '../../../utils/resourceState';
import { isRosterPayload, ROSTER_URL } from '../../personnel/crewReads';

/** Ambient vision by member. `undefined`: no answer yet. `null`: the roster could not be read. */
export type AmbientVision = Record<string, boolean> | null | undefined;

export interface LiveCamera { deviceId: string; label: string }

/** Reads the roster. A failed or ended read gives `null`; it never rejects. */
export async function readAmbientVision(signal: AbortSignal): Promise<Record<string, boolean> | null> {
  try {
    const { crew } = await readResource(ROSTER_URL, isRosterPayload, signal);
    const seen: Record<string, boolean> = {};
    for (const member of crew) {
      const { agent_id, vision_capable } = member as { agent_id: string; vision_capable?: unknown };
      if (typeof vision_capable === 'boolean') seen[agent_id] = vision_capable;
    }
    return seen;
  } catch {
    return null;
  }
}

/** The camera that is live, when the browser names its device. */
export function liveCamera(stream: MediaStream | null): LiveCamera | null {
  const track = stream?.getVideoTracks()[0];
  const deviceId = track?.getSettings().deviceId;
  return track && deviceId ? { deviceId, label: track.label } : null;
}

/** The option for a bound camera that is not in the browser's list, or `null`. Before the browser may use a camera it lists
 *  its cameras without ids, and then nothing is known about this one. */
export function missingCameraOption(deviceId: string, devices: readonly MediaDeviceInfo[]): string | null {
  if (devices.some((d) => d.deviceId === deviceId)) return null;
  const name = `camera ${deviceId.slice(0, 8)}`;
  return devices.some((d) => d.deviceId !== '') ? `${name} (not in this browser's list)` : name;
}

/** The lines under a member who has a camera. */
export function bindingNotes(agentId: string, deviceId: string, vision: AmbientVision, live: LiveCamera | null): string[] {
  const notes: string[] = [];
  if (vision !== undefined) {
    const on: boolean | undefined = vision?.[agentId];
    if (on === undefined) notes.push('Whether ambient vision is on could not be read.');
    else if (!on) notes.push('Ambient vision is off: frames are not delivered to this member as they come.');
  }
  // No start of the camera names a device, so the upload carries every bound member's id (useCameraStream.ts).
  if (live !== null && live.deviceId !== deviceId) {
    notes.push(`Another camera is live${live.label === '' ? '' : ` (${live.label})`}. The binding applies to its frames too.`);
  }
  return notes;
}
