/**
 * AD-1378 (#1935) S1-H (S-2): the transcript filter. Whisper writes bracketed tags and music symbols for
 * non-speech windows; the filter drops them and keeps speech, and never alters what it keeps.
 */
import { describe, expect, it } from 'vitest';

import { isMeaningfulTranscript } from '../transcriptFilter';

describe('isMeaningfulTranscript', () => {
  it.each([
    '[Music]',
    '(music)',
    '♪♪',
    '[MUSIC PLAYING]',
    '(violin playing)',
    '[Music] [Music]',
    '♪ (music) ♪',
    '[BLANK_AUDIO]',
    '>>',
    '',
  ])('drops %j', (text) => {
    expect(isMeaningfulTranscript(text)).toBe(false);
  });

  it.each([
    'Ezri, listen.',
    '[Music] Ezri, listen.',
    'A4',
  ])('keeps %j', (text) => {
    expect(isMeaningfulTranscript(text)).toBe(true);
  });

  it.each([
    '[Music] [Music] [Music]',
    '(music) [MUSIC]',
    '[Music]   (applause)',
    '♫ [Music] ♬',
    '🎵 (violin) 🎶',
    '  [BLANK_AUDIO]  ',
    '\n[Music]\n[Music]\n',
  ])('drops repeated tags and music symbols: %j', (text) => {
    expect(isMeaningfulTranscript(text)).toBe(false);
  });

  it.each([
    '(laughs) Ezri, play that again.',
    'Ezri [Music] listen',
    '♪ Ezri ♪',
    '[Music] A4 [Music]',
    '[Music] 440',
    'Thank you.',
  ])('keeps speech beside tags and symbols: %j', (text) => {
    expect(isMeaningfulTranscript(text)).toBe(true);
  });

  it('keeps single-tag and symbol-only rules of BF-309 and BF-315', () => {
    expect(isMeaningfulTranscript('   ')).toBe(false);
    expect(isMeaningfulTranscript('--')).toBe(false);
    expect(isMeaningfulTranscript('(silence)')).toBe(false);
    expect(isMeaningfulTranscript('[INAUDIBLE]')).toBe(false);
  });

  it('handles non-string input as empty', () => {
    expect(isMeaningfulTranscript(undefined as unknown as string)).toBe(false);
    expect(isMeaningfulTranscript(null as unknown as string)).toBe(false);
  });

  it('is stable over repeated calls (no shared regex state)', () => {
    for (let i = 0; i < 4; i += 1) {
      expect(isMeaningfulTranscript('[Music] [Music]')).toBe(false);
      expect(isMeaningfulTranscript('[Music] Ezri')).toBe(true);
    }
  });
});
