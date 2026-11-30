/**
 * BF-309 + BF-315: whisper emits special tokens like ``[BLANK_AUDIO]``,
 * ``[INAUDIBLE]``, ``[MUSIC]``, ``(silence)`` for non-speech VAD windows,
 * and occasionally hallucinates symbol-only output like ``">>"`` or
 * ``"--"`` on near-silent audio. Filter at the worker boundary so no
 * consumer sees these markers. The strict rule: a meaningful transcript
 * MUST contain at least one letter or digit. Anything that doesn't is
 * non-speech and gets dropped.
 *
 * AD-1378 S1-H (S-2): moved out of the worker so it can be tested directly.
 */

// A bracketed [TAG] or parenthetical (tag); global, to strip every one of them.
const TAGS = /[\[\(][^\]\)]*[\]\)]/g;
const LETTER_OR_DIGIT = /[\p{L}\p{N}]/u;

export function isMeaningfulTranscript(text: string): boolean {
  const trimmed = (text || '').trim();
  if (trimmed.length === 0) return false;
  // Whisper special-token markers: bracketed [TAG] or parenthetical (tag).
  if (/^[\[\(][^\]\)]*[\]\)]$/.test(trimmed)) return false;
  // BF-315: must contain at least one letter (any script) or digit. This
  // is strictly stronger than the prior pure-punctuation check, which
  // missed Unicode math/symbol categories (">>" is \p{Sm}, not \p{P}).
  if (!LETTER_OR_DIGIT.test(trimmed)) return false;
  // AD-1378 S1-H (S-2): tags repeat (`[Music] [Music]`), which the single-tag rule above does not
  // match. Strip every tag; if no letter or digit remains, it is not speech. The text is never
  // altered. Music symbols (♪ ♫ ♬ 🎵 🎶) are symbols, not letters, so the rule above drops them.
  if (!LETTER_OR_DIGIT.test(trimmed.replace(TAGS, ' '))) return false;
  return true;
}
