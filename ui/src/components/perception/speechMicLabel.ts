/** AD-1435 (#2260): whether HearingStatus shows the normal "Speech mic" line. Kept per browser, as the microphone
 *  choice is. The line is a privacy indicator, so only an explicit "off" hides it. This is about the label alone:
 *  speech detection does not read it. */
export const SHOW_SPEECH_MIC_LABEL_KEY = 'hxi_show_speech_mic_status';

function load(): boolean {
  try {
    return localStorage.getItem(SHOW_SPEECH_MIC_LABEL_KEY) !== '0';
  } catch (err) {
    console.warn('[hearing] AD-1435: hxi_show_speech_mic_status could not be read; the default applies (the line is shown).', err);
    return true; // Tier-2: an unreadable choice shows the line
  }
}

let shown = load();
const listeners = new Set<() => void>();

export function getShowSpeechMicLabel(): boolean {
  return shown;
}

export function setShowSpeechMicLabel(show: boolean): void {
  shown = show;
  try {
    if (show) localStorage.removeItem(SHOW_SPEECH_MIC_LABEL_KEY);
    else localStorage.setItem(SHOW_SPEECH_MIC_LABEL_KEY, '0');
  } catch (err) {
    // Tier-2: the choice holds until this page is reloaded
    console.warn('[hearing] AD-1435: hxi_show_speech_mic_status could not be saved; the choice holds until this page is reloaded.', err);
  }
  for (const listener of [...listeners]) {
    try {
      listener();
    } catch (err) {
      // BF-1193 (#2034 F349), Tier-2: the choice is made already, and the other listeners must still hear of it
      console.warn('[hearing] AD-1435: a listener of the speech mic label choice failed; it may have missed this change, and the other listeners are still told.', err);
    }
  }
}

/** For `useSyncExternalStore`. */
export function subscribeShowSpeechMicLabel(listener: () => void): () => void {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}
