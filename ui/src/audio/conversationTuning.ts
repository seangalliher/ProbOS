/**
 * BF-1025 S2b-1 (#1959): conversation mode's pause before sending, a per-browser setting.
 *
 * The pause is how long the Captain may stop speaking before conversation mode ends his turn. The right value
 * depends on the speaker, the microphone and the room, so it lives in this browser's localStorage, not in the
 * ship's configuration. The view passes ``getConversationPauseMs`` to the conversation controller's arms
 * (``ArmOptions.speechEndHangoverMs``) and reads it to show the mic-mode menu's pick. Press-to-talk mode does not
 * arm the conversation controller, so its local capture does not use the setting: its end of speech stays at
 * BF-316's 700 ms (the browser recognition fallback keeps a gap of its own).
 *
 * No imports: the ProfileChatTab tests that replace the conversation controller with a factory mock still get
 * this module as it is (prompts/bf-1025-s2b1-conversation-pause.md, section 2).
 */

/** The pause when nothing valid is stored. Thinking pauses run 1 to 2 s; 1.5 s is #1959's upper value (BF-1025 S1). */
export const CONVERSATION_PAUSE_DEFAULT_MS = 1500;

/** The pauses the Captain can pick, in ms. Each lies inside the tap's bounds (700 ms floor, 5 s cap). */
export const CONVERSATION_PAUSE_CHOICES_MS: readonly number[] = [1000, 1500, 2000, 2500, 3000];

/** This browser's stored pick. */
export const CONVERSATION_PAUSE_STORAGE_KEY = 'hxi_conversation_pause_ms';

/** Set once the storage has refused a read, so the failure is reported once per page and not at each silent frame. */
let _readFailureReported = false;

/** The stored pick when it is one of the choices written exactly as ``String(ms)``; otherwise the default. Read from
 *  storage on every call: through an arm's getter the tap calls it at each silent frame of a pause after the first,
 *  so a pick applies at the next such frame. */
export function getConversationPauseMs(): number {
  let stored: string | null;
  try {
    stored = localStorage.getItem(CONVERSATION_PAUSE_STORAGE_KEY);
  } catch (err) {
    // Log-and-degrade, once per page: storage that cannot be read, or none, keeps the default pause.
    if (!_readFailureReported) {
      _readFailureReported = true;
      console.warn('[voice] BF-1025: the stored pause before sending could not be read; conversation mode uses the default pause.', err);
    }
    return CONVERSATION_PAUSE_DEFAULT_MS;
  }
  const picked = CONVERSATION_PAUSE_CHOICES_MS.find((ms) => String(ms) === stored);
  return picked ?? CONVERSATION_PAUSE_DEFAULT_MS;
}

/** Stores ``ms`` as this browser's pick. False, with nothing stored, when ``ms`` is not one of the choices or the
 *  storage refuses the write. */
export function setConversationPauseMs(ms: number): boolean {
  if (!CONVERSATION_PAUSE_CHOICES_MS.includes(ms)) return false;
  try {
    localStorage.setItem(CONVERSATION_PAUSE_STORAGE_KEY, String(ms));
    return true;
  } catch (err) {
    // Log-and-degrade at each refused write (a click, not a frame): the pick is not kept, the stored pause stays in
    // force, and the mic-mode menu says so.
    console.warn('[voice] BF-1025: this browser refused to store the pause before sending; the stored pause stays in force.', err);
    return false;
  }
}

/** Test hook: forget that a refused read was reported. */
export function _resetConversationTuningForTests(): void {
  _readFailureReported = false;
}
