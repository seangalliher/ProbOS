/* ProbOS HXI — clipboard write (AD-1308 slice 2a)
 *
 * One place that writes text to the clipboard and says whether the browser
 * confirmed it, so a caller never reports a copy that did not happen. The
 * Clipboard API exists only in a secure context: on a LAN `http` address it is
 * missing, and the caller shows the text to copy by hand instead.
 */

/** True only when the browser confirmed the write (#1360: no unverified success). */
export async function copyText(text: string): Promise<boolean> {
  if (!window.isSecureContext || typeof navigator.clipboard?.writeText !== 'function') return false;
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (error) {
    // Log and degrade: a refused write (permissions policy, no focus) is the caller's "copy by hand" path, not an error.
    console.warn('Clipboard write was refused:', error);
    return false;
  }
}
