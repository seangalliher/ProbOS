/**
 * AD-1312 S1b: the two helpers the records use to say what the ship did not send. Each case holds both sides of
 * the distinction it exists for (0 and absent; a callsign and the id), so neither can collapse into the other.
 */
import { describe, it, expect } from 'vitest';

import { callsignOf, reportedNumber } from '../crewTruth';

describe('crewTruth records (AD-1312 S1b)', () => {
  it('reportedNumber keeps 0, 4 and 0.5 and gives null for undefined, null, NaN, Infinity and "4"', () => {
    for (const reading of [0, 4, 0.5]) {
      expect(reportedNumber(reading)).toBe(reading);
    }
    // Zero is a reading, so it must not be told apart from the absences by being falsy.
    expect(reportedNumber(0)).not.toBeNull();

    for (const absent of [undefined, null, Number.NaN, Number.POSITIVE_INFINITY, '4']) {
      expect(reportedNumber(absent)).toBeNull();
    }
  });

  it('callsignOf gives the callsign of a known id, and the id for an unknown id, an empty callsign, a non-string callsign and the ids "constructor" and "__proto__"', () => {
    const agents = new Map<string, { callsign?: unknown }>([
      ['ezri', { callsign: 'Ezri' }],
      ['blank', { callsign: '' }],
      ['numeric', { callsign: 7 }],
      ['null-name', { callsign: null }],
      ['nameless', {}],
    ]);

    expect(callsignOf('ezri', agents)).toBe('Ezri');

    // Premise: 'ezri' is answered by the map, so the ids below get their own id for want of a callsign.
    for (const id of ['ghost', 'blank', 'numeric', 'null-name', 'nameless']) {
      expect(callsignOf(id, agents)).toBe(id);
    }
    // Ids that name properties every plain object inherits are unknown ids, not readings.
    expect(callsignOf('constructor', agents)).toBe('constructor');
    expect(callsignOf('__proto__', agents)).toBe('__proto__');
    expect(callsignOf('toString', agents)).toBe('toString');
    // A map key is only a key: an agent that really has such an id is found like any other.
    expect(callsignOf('__proto__', new Map([['__proto__', { callsign: 'Proto' }]]))).toBe('Proto');
  });
});
