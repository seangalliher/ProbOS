/* BF-1022 (#1955): the speech microphone's device, for the browser this runs in.
 *
 * - The Captain's choice (one per browser, `localStorage`): a device by its id, or none for the system default.
 * - The state of the speech stream voiceActivity.ts opens (it publishes; the composer and the Bridge read).
 * - Why an open failed, from the error's name, and the words the HXI shows for each state.
 *
 * A separate module, not exports of voiceActivity.ts: test files mock that module with a factory, and a
 * component that read a new name from it would fail under every one of them. */
import { speechMicName } from './speechMicGuard';

export const SPEECH_MIC_DEVICE_KEY = 'hxi_speech_mic_device';

export interface SpeechMicChoice {
  deviceId: string;
  label: string;
}

export type SpeechMicFailureKind = 'no_device' | 'denied' | 'in_use' | 'unsupported' | 'unknown';

export type SpeechMicStatus =
  | { state: 'off' }
  | { state: 'opening' }
  | { state: 'open'; label: string; missingChoice: string | null }
  | { state: 'refused' }
  | { state: 'failed'; kind: SpeechMicFailureKind; detail: string; stopped: boolean };

export interface SpeechMicDevice {
  deviceId: string;
  label: string;
}

/** The saved choice, or null for the system default (also for a missing or unreadable value). */
export function loadSpeechMicChoice(): SpeechMicChoice | null {
  try {
    const raw = localStorage.getItem(SPEECH_MIC_DEVICE_KEY);
    if (raw === null) return null;
    const parsed = JSON.parse(raw) as Partial<SpeechMicChoice> | null;
    if (parsed && typeof parsed.deviceId === 'string' && parsed.deviceId !== '' && typeof parsed.label === 'string') {
      return { deviceId: parsed.deviceId, label: parsed.label };
    }
    return null;
  } catch {
    return null; // Tier-2: storage unavailable or a value this version cannot read: the system default
  }
}

/** Saves the choice; null removes it (the system default follows the OS). */
export function saveSpeechMicChoice(choice: SpeechMicChoice | null): void {
  try {
    if (choice === null) localStorage.removeItem(SPEECH_MIC_DEVICE_KEY);
    else localStorage.setItem(SPEECH_MIC_DEVICE_KEY, JSON.stringify(choice));
  } catch {
    // Tier-2: storage unavailable (private mode): the next open uses the system default.
  }
}

/** Why getUserMedia refused, from the error's name (Media Capture names and Chrome's legacy ones). */
export function classifyMicError(error: unknown): { kind: SpeechMicFailureKind; detail: string } {
  const named = error as { name?: unknown } | null;
  const name = typeof named?.name === 'string' ? named.name : '';
  const detail = name || String(error).slice(0, 80);
  switch (name) {
    case 'NotFoundError': case 'OverconstrainedError': case 'DevicesNotFoundError': return { kind: 'no_device', detail };
    case 'NotAllowedError': case 'SecurityError': case 'PermissionDeniedError': return { kind: 'denied', detail };
    case 'NotReadableError': case 'AbortError': case 'TrackStartError': return { kind: 'in_use', detail };
    default: return { kind: 'unknown', detail };
  }
}

let status: SpeechMicStatus = { state: 'off' };
const listeners = new Set<() => void>();

export function getSpeechMicStatus(): SpeechMicStatus {
  return status;
}

/** For `useSyncExternalStore`: the listener runs after each publish. */
export function subscribeSpeechMicStatus(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** voiceActivity.ts only. */
export function publishSpeechMicStatus(next: SpeechMicStatus): void {
  status = next;
  for (const listener of [...listeners]) {
    try {
      listener();
    } catch {
      // Tier-2: a failing reader must not stop the others.
    }
  }
}

let reopenHandler: (() => void) | null = null;

/** voiceActivity.ts sets it while the speech loop is wanted, and clears it on stop. */
export function setSpeechMicReopenHandler(handler: (() => void) | null): void {
  reopenHandler = handler;
}

/** The Captain chose a device or pressed Reopen microphone: reopen now. False when no loop is wanted. */
export function requestSpeechMicReopen(): boolean {
  if (reopenHandler === null) return false;
  reopenHandler();
  return true;
}

const PSEUDO_IDS = new Set(['', 'default', 'communications']);

/** The named audio inputs, without Chrome's "default" and "communications" entries. `named` is false
 *  while the browser hides names (before the microphone is allowed); the list is then empty. */
export async function listSpeechMics(): Promise<{ devices: SpeechMicDevice[]; named: boolean }> {
  const md = (globalThis as any).navigator?.mediaDevices;
  if (!md || typeof md.enumerateDevices !== 'function') return { devices: [], named: false };
  try {
    const all: MediaDeviceInfo[] = await md.enumerateDevices();
    const inputs = all.filter((d) => d.kind === 'audioinput' && !PSEUDO_IDS.has(d.deviceId));
    const withNames = inputs.filter((d) => d.label !== '');
    return {
      devices: withNames.map((d) => ({ deviceId: d.deviceId, label: d.label })),
      named: withNames.length > 0 || inputs.length === 0,
    };
  } catch {
    return { devices: [], named: false }; // Tier-2: only "System default" is offered
  }
}

/** The audio-input list as one string (order kept); null when it cannot be read. */
export async function audioInputFingerprint(): Promise<string | null> {
  const md = (globalThis as any).navigator?.mediaDevices;
  if (!md || typeof md.enumerateDevices !== 'function') return null;
  try {
    const all: MediaDeviceInfo[] = await md.enumerateDevices();
    return all.filter((d) => d.kind === 'audioinput').map((d) => `${d.deviceId}|${d.groupId}|${d.label}`).join('\n');
  } catch {
    return null;
  }
}

const REOPEN_HINT = 'choose Reopen microphone (Bridge, Environment)';

/** The composer's status line and the Bridge field's error; null when there is nothing to say. */
export function speechMicStatusText(s: SpeechMicStatus): string | null {
  if (s.state === 'open') {
    return s.missingChoice === null ? null
      : `Your chosen microphone (${s.missingChoice}) is not connected. Using the system default: ${speechMicName(s.label)}.`;
  }
  if (s.state !== 'failed') return null;
  const paused = s.stopped ? ' Retrying paused: 3 tries in 30 seconds.' : '';
  switch (s.kind) {
    case 'no_device': return `No microphone found. Voice input resumes when one is connected.${paused}`;
    case 'denied': return `Microphone access is blocked for this site. Allow it in the browser's site settings, then ${REOPEN_HINT}.`;
    case 'in_use': return `The microphone could not start; another app may be using it. Close that app, then ${REOPEN_HINT}.${paused}`;
    case 'unsupported': return 'This page cannot open a microphone: it needs HTTPS or localhost.';
    case 'unknown': return `The microphone could not be opened (${s.detail || 'no reason given'}). To try again, ${REOPEN_HINT}.${paused}`;
  }
}

/** The Bridge field's description. */
export function speechMicFieldDescription(s: SpeechMicStatus, named: boolean): string {
  const base = s.state === 'open' ? `Open: ${speechMicName(s.label)}`
    : s.state === 'opening' ? 'Opening the microphone…'
    : s.state === 'refused' ? 'Not armed on the opened device: see the Hearing panel.'
    : s.state === 'failed' ? 'Not open.'
    : 'Speech capture is off.';
  return named ? base : `${base} Device names appear once the microphone is allowed.`;
}
