/* AD-1308 slice 3e, 6.3: the Bridge's pin key (S3e-D10) in presentationState. The real jsdom `localStorage` through the default
 * storage, with the key written out so that a renamed key fails here and cleared after every case. A case that reads false shows
 * first that its probe could read something else: a stored true, or a spec whose fallback is flipped. jsdom proves the rules; the
 * saved pin across a real reload is the browser spec's P1. */
import { afterEach, describe, expect, it } from 'vitest';

import {
  BRIDGE_PINNED, PRESENTATION_KEYS, ROOM_SIZE, readPresentation, type PresentationSpec,
} from '../presentationState';

const KEY = 'probos.bridge.pinned.v1';
const FALLBACK_TRUE: PresentationSpec<boolean> = { ...BRIDGE_PINNED, fallback: true };

afterEach(() => {
  localStorage.removeItem(KEY);
});

describe('AD-1308 S3e: the pin key (presentationState)', () => {
  it('BRIDGE_PINNED reads false when nothing is stored', () => {
    expect(BRIDGE_PINNED.key).toBe(KEY);
    expect(localStorage.getItem(KEY)).toBeNull();
    // Premise: with the fallback flipped the same read returns true, so the read reached the storage and found it empty.
    expect(readPresentation(FALLBACK_TRUE)).toBe(true);
    expect(readPresentation(BRIDGE_PINNED)).toBe(false);
  });

  it('it reads a stored true and a stored false', () => {
    localStorage.setItem(KEY, 'true');
    expect(readPresentation(BRIDGE_PINNED)).toBe(true);

    localStorage.setItem(KEY, 'false');
    expect(readPresentation(BRIDGE_PINNED)).toBe(false);
    // A stored false is a value, not an absence: it wins over a fallback of true.
    expect(readPresentation(FALLBACK_TRUE)).toBe(false);
  });

  it('it reads false for "true", 1, null and {}', () => {
    // Premise: a stored true is read as true, so each false below is the validator's answer.
    localStorage.setItem(KEY, 'true');
    expect(readPresentation(BRIDGE_PINNED)).toBe(true);

    for (const stored of ['"true"', '1', 'null', '{}']) {
      localStorage.setItem(KEY, stored);
      expect(localStorage.getItem(KEY), `${stored} is stored`).toBe(stored);
      expect(readPresentation(BRIDGE_PINNED), stored).toBe(false);
    }
  });

  it('PRESENTATION_KEYS lists ROOM_SIZE and BRIDGE_PINNED', () => {
    expect(PRESENTATION_KEYS).toHaveLength(2);
    expect(PRESENTATION_KEYS[0]).toBe(ROOM_SIZE);
    expect(PRESENTATION_KEYS[1]).toBe(BRIDGE_PINNED);
    expect(PRESENTATION_KEYS.map((spec) => spec.key)).toEqual(['probos.room.size.v1', KEY]);
  });
});
