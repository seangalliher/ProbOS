/**
 * BF-1029 slice 2 (#1964): a view asks for the speech model to load before the mic is pressed.
 *
 * The Captain (#1964, 2026-11-29): "If I'm doing a call with Ezri it should just load, I shouldn't have to
 * load the model every time by clicking the mic icon."
 *
 * A leaf module, so ProfileChatTab asks without importing a new name from ``./transformersStt``: test files
 * replace that module with a factory mock that lists only the names they use. ``./transformersStt`` registers
 * its loader here when it is imported. With no loader registered (that module mocked, or not imported) a
 * request does nothing.
 */

/** Loads the speech model with no capture. Called once per request; it decides what a repeat does. */
export type SpeechModelPreloader = () => void;

let _preloader: SpeechModelPreloader | null = null;

/** Register the loader; the last registration wins. The returned function removes it while it is still the one registered. */
export function registerSpeechModelPreloader(preloader: SpeechModelPreloader): () => void {
  _preloader = preloader;
  return () => {
    if (_preloader === preloader) _preloader = null;
  };
}

/** Ask the registered loader to load the speech model. Never throws (Tier-2): a failure is logged, and the next
 *  mic press tries again. */
export function requestSpeechModelPreload(): void {
  const preloader = _preloader;
  if (preloader === null) return;
  try {
    preloader();
  } catch {
    console.warn('Speech model preload failed; the next mic press tries again.');
  }
}
