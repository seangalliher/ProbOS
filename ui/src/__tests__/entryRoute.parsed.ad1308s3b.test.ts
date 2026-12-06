/* ProbOS HXI — the parsed entry reader, tests (AD-1308 slice 3b, 6.1)
 *
 * resolveEntryTarget is pure, so these cases feed REAL hash strings. Case 8 drives a REAL isPadDevice() through
 * the matchMedia/innerWidth stub idiom of entryRoute.test.ts, and puts both globals back in afterEach.
 */
import { afterEach, describe, expect, it, vi } from 'vitest';

import { resolveEntryTarget } from '../entryRoute';
import { isPadDevice } from '../hooks/usePadDevice';

const originalInnerWidth = window.innerWidth;

/** Stub matchMedia so only the (pointer: coarse) query reports `coarse`. */
function stubMatchMedia(coarse: boolean): void {
  vi.stubGlobal('matchMedia', (q: string) => ({
    matches: String(q).includes('coarse') ? coarse : false,
    media: q,
    onchange: null,
    addEventListener() {},
    removeEventListener() {},
    addListener() {},
    removeListener() {},
    dispatchEvent() { return false; },
  }));
}

function setWidth(value: number): void {
  Object.defineProperty(window, 'innerWidth', { value, writable: true, configurable: true });
}

afterEach(() => {
  vi.unstubAllGlobals();
  Object.defineProperty(window, 'innerWidth', { value: originalInnerWidth, writable: true, configurable: true });
});

describe('AD-1308 S3b resolveEntryTarget reads the hash keys', () => {
  it('6.1-1 a compact key routes compact in any case and position', () => {
    for (const hash of ['#compact', '#COMPACT', '#Compact&view=crew&agent=a1', '#view=crew&compact', '#%63ompact']) {
      // The device class never decides when the key is there.
      expect(resolveEntryTarget(hash, true), `${hash} on a PADD`).toBe('compact');
      expect(resolveEntryTarget(hash, false), `${hash} off one`).toBe('compact');
    }
  });

  it('6.1-2 a desktop key routes desktop whatever its value', () => {
    for (const hash of ['#desktop=1', '#view=crew&DESKTOP', '#desktop=', '#desktop=compact']) {
      expect(resolveEntryTarget(hash, true), `${hash} on a PADD`).toBe('desktop');
      expect(resolveEntryTarget(hash, false), `${hash} off one`).toBe('desktop');
    }
  });

  it('6.1-3 a value never routes', () => {
    for (const hash of [
      '#view=crew&agent=compact', '#view=crew&agent=desktop-scout', '#view=desktop', '#view=crew&agent=a1&note=compact',
    ]) {
      expect(resolveEntryTarget(hash, true), `${hash} on a PADD`).toBe('mobile');
      expect(resolveEntryTarget(hash, false), `${hash} off one`).toBe('desktop');
    }
  });

  it('6.1-4 the encoded ids slice 2a refused route by device', () => {
    // The premise: these are the encodings of the ids that 2a refused to link, whose lower-cased text holds a shell word.
    const encoded = ['%C2%ACompact', '%C3%8Desktop', '%2Compact', '%3Desktop'];
    expect(['\u00ACompact', '\u00CDesktop', ',ompact', '=esktop'].map(encodeURIComponent)).toEqual(encoded);
    for (const id of encoded) {
      const hash = `#view=crew&agent=${id}`;
      expect(resolveEntryTarget(hash, true), `${hash} on a PADD`).toBe('mobile');
      expect(resolveEntryTarget(hash, false), `${hash} off one`).toBe('desktop');
    }
  });

  it('6.1-5 a key that only contains the word does not route', () => {
    for (const hash of ['#compactness', '#x-desktop=1', '#compact-mode', '#desktops']) {
      expect(resolveEntryTarget(hash, true), `${hash} on a PADD`).toBe('mobile');
      expect(resolveEntryTarget(hash, false), `${hash} off one`).toBe('desktop');
    }
  });

  it('6.1-6 compact wins over desktop', () => {
    for (const hash of ['#desktop&compact', '#compact&desktop', '#DESKTOP&Compact']) {
      expect(resolveEntryTarget(hash, true), `${hash} on a PADD`).toBe('compact');
      expect(resolveEntryTarget(hash, false), `${hash} off one`).toBe('compact');
    }
  });

  it('6.1-7 malformed and edge hashes never throw', () => {
    expect(resolveEntryTarget('#%zz&compact', true)).toBe('compact');
    expect(resolveEntryTarget('#?compact', false)).toBe('compact');
    for (const hash of ['#&&', '#', '', '#%', '#%zz', '#=', '#\uD800']) {
      expect(() => resolveEntryTarget(hash, true), hash).not.toThrow();
      expect(resolveEntryTarget(hash, true), `${JSON.stringify(hash)} on a PADD`).toBe('mobile');
      expect(resolveEntryTarget(hash, false), `${JSON.stringify(hash)} off one`).toBe('desktop');
    }
    // An absent hash is tolerated as it always was.
    expect(resolveEntryTarget(undefined as unknown as string, true)).toBe('mobile');
  });

  it('6.1-8 the PADD boundary: a coarse pointer at 768 is mobile and at 769 is desktop', () => {
    stubMatchMedia(true);
    for (const hash of ['', '#view=crew&agent=alpha']) {
      setWidth(768);
      expect(resolveEntryTarget(hash, isPadDevice()), `${hash} at 768`).toBe('mobile');
      setWidth(769);
      expect(resolveEntryTarget(hash, isPadDevice()), `${hash} at 769`).toBe('desktop');
    }
    // The pointer gate holds at the boundary: a fine pointer at 768 is a narrow desktop window.
    stubMatchMedia(false);
    setWidth(768);
    expect(resolveEntryTarget('', isPadDevice())).toBe('desktop');
  });
});
