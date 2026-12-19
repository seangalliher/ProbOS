/**
 * BF-1025 S2b-1 (#1959): conversation mode's pause before sending, a per-browser setting.
 *
 * The pause is how long the Captain may stop speaking before conversation mode ends his turn. The right value
 * depends on the speaker, the microphone and the room, so it lives in this browser's localStorage, not in the
 * ship's configuration. The view passes ``getConversationPauseMs`` to the conversation controller's arms
 * (``ArmOptions.speechEndHangoverMs``); press-to-talk never reads it.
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

/** The stored pick when it is one of the choices written exactly as ``String(ms)``; otherwise the default. Read on
 *  every call: the controller reads it on each frame of a pause, so a pick applies at the next frame. */
export function getConversationPauseMs(): number {
  let stored: string | null;
  try {
    stored = localStorage.getItem(CONVERSATION_PAUSE_STORAGE_KEY);
  } catch {
    return CONVERSATION_PAUSE_DEFAULT_MS; // Tier-2: storage that cannot be read, or none, keeps the default pause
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
  } catch {
    return false; // Tier-2: the pick is not kept, and the stored pause stays in force
  }
}
