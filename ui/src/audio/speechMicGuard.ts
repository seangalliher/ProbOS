/* AD-1378 (#1935) S1-H: the speech-mic guard (S1 item 3; S-2, S-4).
 *
 * The speech path's device is the browser's choice. After `getUserMedia` this reads the opened
 * track and refuses to arm speech capture on the hearing input (so the violin never reaches the
 * transcript), on a two-or-more-channel device, or when the hearing input could not be checked.
 * The verdict is pure; the guard below reads the hearing store and records what it found there
 * for the speech line of `HearingStatus`. */
import { useHearingStore } from '../store/useHearingStore';
import type { HearingInput } from '../components/perception/hearingApi';
import type { SpeechMicGuard, SpeechMicOwner } from './voiceActivity';

export type SpeechRefusal =
  | { kind: 'hearing_input'; label: string }
  | { kind: 'multichannel'; label: string; channelCount: number }
  | { kind: 'unchecked'; label: string }
  | { kind: 'not_understood'; label: string };

/** How long the guard waits for the first hearing read before it counts as an error. */
export const GUARD_LOAD_TIMEOUT_MS = 3000;

/** What the guard needs from the hearing store: `unavailable` means hearing is not enabled; `error`, that no read has
 *  given a state; `not_understood`, that no read has given a state and the latest answered 200 with a body the HXI did
 *  not understand (UH-F18). */
export interface HearingForGuard {
  status: 'ready' | 'unavailable' | 'error' | 'not_understood';
  inputDevice: string | null;
}

/** Rules in order. Hearing not enabled: arm. Not checkable: refuse. Enabled (muted or not, S1 `:276`):
 *  refuse the hearing input by exact name, then any device that reports two or more channels (S1-A3). */
export function speechMicVerdict(
  track: { label: string; channelCount: number | null },
  hearing: HearingForGuard,
): SpeechRefusal | null {
  if (hearing.status === 'unavailable') return null;
  if (hearing.status === 'not_understood') return { kind: 'not_understood', label: track.label };
  if (hearing.status === 'error') return { kind: 'unchecked', label: track.label };
  if (hearing.inputDevice !== null && track.label === hearing.inputDevice) {
    return { kind: 'hearing_input', label: track.label };
  }
  if (track.channelCount !== null && track.channelCount >= 2) {
    return { kind: 'multichannel', label: track.label, channelCount: track.channelCount };
  }
  return null;
}

/** The track label as the speech line names it. */
export function speechMicName(label: string): string {
  return label === '' ? 'an unnamed device' : label;
}

/** The Windows device name the guard compares with, or null when the hearing input names none (a clip). */
export function hearingInputDevice(input: HearingInput | null): string | null {
  return input?.device !== undefined && input.device !== '' ? input.device : null;
}

export function speechRefusalText(refusal: SpeechRefusal): string {
  const prefix = `Speech capture not armed: the speech path opened ${speechMicName(refusal.label)}`;
  switch (refusal.kind) {
    case 'hearing_input':
      return `${prefix}, which is the hearing input. Choose your speech microphone in the browser's site settings, then reload.`;
    case 'multichannel':
      return `${prefix}, a ${refusal.channelCount}-channel device. Route your microphone to its own Windows input device, then reload.`;
    case 'unchecked':
      return `${prefix}, and the hearing input was not checked: the hearing state could not be read from the vessel. Reload to retry.`;
    case 'not_understood':
      return `${prefix}, and the hearing input was not checked: the vessel's answer was not understood. Reload to retry.`;
  }
}

/** The hearing answer the verdict needs: the first accepted answer (good or failed), bounded by
 *  GUARD_LOAD_TIMEOUT_MS. It does not wait for the whole load cycle, which may include a second read
 *  the fence asked for; the store's status afterwards is the verdict's input either way. */
async function hearingForGuard(): Promise<HearingForGuard> {
  if (useHearingStore.getState().status === 'unknown') {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let stopWatching: () => void = () => {};
    const settled = new Promise<void>((resolve) => {
      stopWatching = useHearingStore.subscribe((state) => {
        if (state.status !== 'unknown') resolve();
      });
      timer = setTimeout(() => {
        controller.abort();
        resolve();
      }, GUARD_LOAD_TIMEOUT_MS);
      // A load that rejects cannot leave the status 'unknown' waiting for the bound.
      useHearingStore.getState().load(controller.signal).catch(() => resolve());
    });
    await settled;
    clearTimeout(timer);
    stopWatching();
  }
  const { status, input, notUnderstood } = useHearingStore.getState();
  if (status === 'unknown') return { status: 'error', inputDevice: null };
  // UH-F18: the cause the hearing block names for this state (HearingStatus's `problem`).
  if (status === 'error' && notUnderstood) return { status: 'not_understood', inputDevice: null };
  return { status, inputDevice: hearingInputDevice(input) };
}

// The startup whose check published the current `speech` slot; a release clears only its own.
let slotOwner: SpeechMicOwner | undefined;

export const speechMicGuard: SpeechMicGuard = {
  async check(stream: MediaStream, owner?: SpeechMicOwner): Promise<boolean> {
    const track = stream.getAudioTracks?.()[0];
    const label = typeof track?.label === 'string' ? track.label : '';
    const reported = track?.getSettings?.().channelCount;
    const channelCount = typeof reported === 'number' ? reported : null;
    const refusal = speechMicVerdict({ label, channelCount }, await hearingForGuard());
    // A startup that is no longer current publishes nothing: the slot belongs to a newer startup or to nobody.
    if (owner !== undefined && !owner.current()) return false;
    slotOwner = owner;
    useHearingStore.getState().setSpeech({ label, channelCount, armed: refusal === null, refusal });
    return refusal === null;
  },
  released(owner?: SpeechMicOwner): void {
    if (owner !== undefined && owner !== slotOwner) return;
    const speech = useHearingStore.getState().speech;
    if (speech !== null) useHearingStore.getState().setSpeech({ ...speech, armed: false });
  },
};
