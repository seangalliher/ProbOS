/* AD-1308 S3c, 6.1: the versioned key's module (S3-D7, S2-D12, S3c-D2). The real jsdom `localStorage` through the default
 * storage; the writes a read or a write makes are observed on the Storage prototype, and every stub is restored. The keys
 * are written out so that a renamed key fails here. jsdom proves the rules; a real reload is the browser spec's L2 (M5). */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  ROOM_SIZE, readPresentation, validRoomSize, writePresentation, type PresentationSpec, type RoomSize,
} from '../presentationState';

const VERSIONED = 'probos.room.size.v1';
const LEGACY = 'hxi_profile_panel_size';
const DEFAULT_SIZE = { w: 420, h: 580 };

type Entries = Array<[string, string]>;

/** Every entry, enumerated with `length` and `key(i)` (F70), in key order. */
function entries(): Entries {
  const found: Entries = [];
  for (let index = 0; index < localStorage.length; index += 1) {
    const key = localStorage.key(index);
    if (key !== null) found.push([key, localStorage.getItem(key) ?? '']);
  }
  return found.sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0));
}

function denied(): never {
  throw new DOMException('denied', 'SecurityError');
}

let storageBefore: Entries;

beforeEach(() => {
  storageBefore = entries();
  localStorage.clear();
});

afterEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
  for (const [key, value] of storageBefore) localStorage.setItem(key, value);
});

describe('AD-1308 S3c: the versioned key (presentationState)', () => {
  it('a valid versioned value is returned and nothing is written', () => {
    localStorage.setItem(VERSIONED, '{"w":600,"h":700,"extra":true}');
    const before = entries();
    const setItem = vi.spyOn(Storage.prototype, 'setItem');
    const removeItem = vi.spyOn(Storage.prototype, 'removeItem');

    expect(readPresentation(ROOM_SIZE)).toStrictEqual({ w: 600, h: 700 });
    expect(setItem).not.toHaveBeenCalled();
    expect(removeItem).not.toHaveBeenCalled();
    expect(entries()).toEqual(before);
  });

  it('with no versioned value, a valid legacy value is returned and copied to the versioned key; the legacy item is byte-identical', () => {
    const legacyItem = ' { "h": 650, "w": 500, "extra": true } ';
    localStorage.setItem(LEGACY, legacyItem);
    const setItem = vi.spyOn(Storage.prototype, 'setItem');
    const removeItem = vi.spyOn(Storage.prototype, 'removeItem');

    expect(readPresentation(ROOM_SIZE)).toStrictEqual({ w: 500, h: 650 });
    expect(localStorage.getItem(VERSIONED)).toBe('{"w":500,"h":650}');
    expect(localStorage.getItem(LEGACY)).toBe(legacyItem);
    expect(setItem.mock.calls).toEqual([[VERSIONED, '{"w":500,"h":650}']]);
    expect(removeItem).not.toHaveBeenCalled();
  });

  it('an invalid legacy value (unparsable, null, a string number, out of range, non-finite) gives the fallback and writes nothing', () => {
    const invalid: Array<[string, string]> = [
      ['unparsable', 'not json'],
      ['empty', ''],
      ['null', 'null'],
      ['a string number', '{"w":"500","h":"650"}'],
      ['a bare string', '"500x650"'],
      ['an array', '[500,650]'],
      ['a missing field', '{"w":500}'],
      ['below the range', '{"w":100,"h":100}'],
      ['one under the width minimum', '{"w":279,"h":650}'],
      ['above the range', '{"w":500,"h":4321}'],
      ['non-finite', '{"w":1e400,"h":650}'],
      ['negative', '{"w":-500,"h":650}'],
    ];
    const setItem = vi.spyOn(Storage.prototype, 'setItem');
    for (const [label, legacyItem] of invalid) {
      localStorage.clear();
      localStorage.setItem(LEGACY, legacyItem);
      setItem.mockClear();

      expect(readPresentation(ROOM_SIZE), label).toStrictEqual(DEFAULT_SIZE);
      expect(setItem, label).not.toHaveBeenCalled();
      expect(entries(), label).toEqual([[LEGACY, legacyItem]]);
    }
  });

  it('an invalid versioned value counts as absent: a valid legacy value replaces it', () => {
    const invalid = ['not json', 'null', '{"w":"600","h":"700"}', '{"w":100,"h":100}', '{"w":9000,"h":700}'];
    for (const versionedItem of invalid) {
      localStorage.clear();
      localStorage.setItem(VERSIONED, versionedItem);
      localStorage.setItem(LEGACY, '{"w":500,"h":650}');

      expect(readPresentation(ROOM_SIZE), versionedItem).toStrictEqual({ w: 500, h: 650 });
      expect(localStorage.getItem(VERSIONED), versionedItem).toBe('{"w":500,"h":650}');
      expect(localStorage.getItem(LEGACY), versionedItem).toBe('{"w":500,"h":650}');
    }
  });

  it('a valid versioned value wins over a different legacy value, and the legacy item is untouched', () => {
    const legacyItem = ' {"h":650,"w":500} ';
    localStorage.setItem(VERSIONED, '{"w":600,"h":700}');
    localStorage.setItem(LEGACY, legacyItem);
    const setItem = vi.spyOn(Storage.prototype, 'setItem');
    const removeItem = vi.spyOn(Storage.prototype, 'removeItem');

    expect(readPresentation(ROOM_SIZE)).toStrictEqual({ w: 600, h: 700 });
    expect(setItem).not.toHaveBeenCalled();
    expect(removeItem).not.toHaveBeenCalled();
    expect(localStorage.getItem(VERSIONED)).toBe('{"w":600,"h":700}');
    expect(localStorage.getItem(LEGACY)).toBe(legacyItem);
  });

  it('with neither key, the fallback is returned and nothing is written', () => {
    localStorage.setItem('unrelated.key', 'kept');
    const before = entries();
    const setItem = vi.spyOn(Storage.prototype, 'setItem');

    expect(readPresentation(ROOM_SIZE)).toStrictEqual(DEFAULT_SIZE);
    expect(setItem).not.toHaveBeenCalled();
    expect(entries()).toEqual(before);
  });

  it('getItem that throws gives the fallback and never throws; a null or throwing storage does too', () => {
    // A valid size is stored under both keys, so only a read that really failed can give the fallback.
    localStorage.setItem(VERSIONED, '{"w":600,"h":700}');
    localStorage.setItem(LEGACY, '{"w":500,"h":650}');
    const before = entries();
    const throwing = { getItem: denied, setItem: denied, removeItem: denied } as unknown as Storage;
    const attempt: RoomSize = { w: 520, h: 640 };

    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(denied);
    expect(readPresentation(ROOM_SIZE)).toStrictEqual(DEFAULT_SIZE);
    vi.restoreAllMocks();

    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(denied);
    expect(writePresentation(ROOM_SIZE, attempt)).toBe(false);
    vi.restoreAllMocks();

    // The storage argument is honoured: a null or throwing one is not replaced by the real one.
    expect(readPresentation(ROOM_SIZE, null)).toStrictEqual(DEFAULT_SIZE);
    expect(readPresentation(ROOM_SIZE, throwing)).toStrictEqual(DEFAULT_SIZE);
    expect(writePresentation(ROOM_SIZE, attempt, null)).toBe(false);
    expect(writePresentation(ROOM_SIZE, attempt, throwing)).toBe(false);

    // Reading `window.localStorage` can itself throw (a blocked storage).
    vi.spyOn(window, 'localStorage', 'get').mockImplementation(denied);
    expect(readPresentation(ROOM_SIZE)).toStrictEqual(DEFAULT_SIZE);
    expect(writePresentation(ROOM_SIZE, attempt)).toBe(false);
    vi.restoreAllMocks();

    expect(entries()).toEqual(before);
  });

  it('a migration whose setItem throws still returns the legacy value', () => {
    const legacyItem = '{"w":500,"h":650}';
    localStorage.setItem(LEGACY, legacyItem);
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('full', 'QuotaExceededError');
    });

    expect(readPresentation(ROOM_SIZE)).toStrictEqual({ w: 500, h: 650 });
    vi.restoreAllMocks();

    expect(entries()).toEqual([[LEGACY, legacyItem]]);
  });

  it('a valid write stores identical JSON under both keys and returns true', () => {
    localStorage.setItem(VERSIONED, '{"w":300,"h":300}');
    localStorage.setItem(LEGACY, '{"w":310,"h":310}');
    const setItem = vi.spyOn(Storage.prototype, 'setItem');
    const value = { h: 500, w: 700, extra: 'dropped' };

    expect(writePresentation(ROOM_SIZE, value)).toBe(true);

    const versioned = localStorage.getItem(VERSIONED);
    expect(versioned).toBe('{"w":700,"h":500}');
    expect(localStorage.getItem(LEGACY)).toBe(versioned);
    expect(setItem.mock.calls.map(([key]) => key)).toEqual([VERSIONED, LEGACY]);
  });

  it('an invalid write stores nothing under either key and returns false', () => {
    localStorage.setItem(VERSIONED, '{"w":600,"h":700}');
    localStorage.setItem(LEGACY, '{"w":500,"h":650}');
    const before = entries();
    const setItem = vi.spyOn(Storage.prototype, 'setItem');
    const invalid: Array<[string, unknown]> = [
      ['w below the range', { w: 279, h: 300 }],
      ['w above the range', { w: 7681, h: 300 }],
      ['h below the range', { w: 300, h: 199 }],
      ['h above the range', { w: 300, h: 4321 }],
      ['NaN', { w: Number.NaN, h: 300 }],
      ['Infinity', { w: 300, h: Number.POSITIVE_INFINITY }],
      ['a string number', { w: '300', h: 300 }],
      ['a missing field', { w: 300 }],
      ['null', null],
      ['undefined', undefined],
      ['an array', [300, 300]],
    ];
    for (const [label, value] of invalid) expect(writePresentation(ROOM_SIZE, value as RoomSize), label).toBe(false);

    expect(setItem).not.toHaveBeenCalled();
    expect(entries()).toEqual(before);
  });

  it('a spec without a legacy key reads and writes only its own key', () => {
    const flag: PresentationSpec<boolean> = {
      key: 'probos.test.flag.v1',
      validate: (raw) => (typeof raw === 'boolean' ? raw : null),
      fallback: false,
    };
    localStorage.setItem(LEGACY, 'true');
    const getItem = vi.spyOn(Storage.prototype, 'getItem');
    const setItem = vi.spyOn(Storage.prototype, 'setItem');

    expect(readPresentation(flag)).toBe(false);
    expect(getItem.mock.calls).toEqual([[flag.key]]);
    expect(setItem).not.toHaveBeenCalled();

    expect(writePresentation(flag, true)).toBe(true);
    expect(setItem.mock.calls).toEqual([[flag.key, 'true']]);
    expect(readPresentation(flag)).toBe(true);
    expect(entries()).toEqual([[LEGACY, 'true'], [flag.key, 'true']]);
  });

  it('validRoomSize accepts 280 to 7680 by 200 to 4320 inclusive, rejects 279, 7681, 199, 4321, NaN and Infinity, and returns only w and h', () => {
    for (const [w, h] of [[280, 200], [7680, 4320], [280, 4320], [7680, 200], [420.5, 580.25]]) {
      expect(validRoomSize({ w, h }), `${w}x${h}`).toStrictEqual({ w, h });
    }
    const rejected: Array<[string, unknown]> = [
      ['w 279', { w: 279, h: 580 }],
      ['w 7681', { w: 7681, h: 580 }],
      ['h 199', { w: 420, h: 199 }],
      ['h 4321', { w: 420, h: 4321 }],
      ['w NaN', { w: Number.NaN, h: 580 }],
      ['h NaN', { w: 420, h: Number.NaN }],
      ['w Infinity', { w: Number.POSITIVE_INFINITY, h: 580 }],
      ['h Infinity', { w: 420, h: Number.POSITIVE_INFINITY }],
      ['w -Infinity', { w: Number.NEGATIVE_INFINITY, h: 580 }],
      ['w a string', { w: '420', h: 580 }],
      ['h a string', { w: 420, h: '580' }],
      ['w null', { w: null, h: 580 }],
      ['missing h', { w: 420 }],
      ['missing w', { h: 580 }],
      ['empty object', {}],
      ['an array', [420, 580]],
      ['null', null],
      ['undefined', undefined],
      ['a number', 420],
      ['a string', '420x580'],
      ['a boolean', true],
    ];
    for (const [label, raw] of rejected) expect(validRoomSize(raw), label).toBeNull();

    const input = { w: 420, h: 580, x: 10, extra: 'dropped' };
    const size = validRoomSize(input);
    expect(size).toStrictEqual({ w: 420, h: 580 });
    expect(Object.keys(size ?? {})).toEqual(['w', 'h']);
    expect(size).not.toBe(input);
  });
});
