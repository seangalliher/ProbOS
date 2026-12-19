/** BF-1023 (#1956): whether a call opened now continues a recent conversation. A pure function over a transcript
 *  and a clock, so `nowMs` is passed in and no timer is controlled. Timestamps are UNIX seconds. */
import { describe, expect, it } from 'vitest';
import { CALL_GREETING_RECENT_MS, hasRecentExchange } from '../callGreetingRecency';
import type { AgentProfileMessage } from '../../../store/types';

const NOW_MS = Date.parse('2026-11-29T14:11:16-07:00');
const NOW_S = NOW_MS / 1000;

let nextId = 0;

function msg(role: AgentProfileMessage['role'], sec: number): AgentProfileMessage {
  nextId += 1;
  return { id: `message-${nextId}`, role, text: 'x', timestamp: sec };
}

/** How long before `NOW_MS` the message was made; negative when it lies ahead of the clock. */
function ageMs(message: AgentProfileMessage): number {
  return NOW_MS - message.timestamp * 1000;
}

describe('BF-1023 -- hasRecentExchange', () => {
  // U1: the issue's thread, reopened about two minutes after the agent's last reply
  it('U1 the issue thread, reopened two minutes after the last reply, is a recent exchange', () => {
    expect(CALL_GREETING_RECENT_MS).toBe(1_800_000);
    const messages = [
      msg('user', Date.parse('2026-11-29T14:08:56-07:00') / 1000),
      msg('agent', Date.parse('2026-11-29T14:09:11-07:00') / 1000),
    ];
    expect(messages.map(ageMs)).toEqual([140_000, 125_000]);

    expect(hasRecentExchange(messages, NOW_MS)).toBe(true);
  });

  // U2: both messages are older than 30 minutes
  it('U2 a thread whose latest exchange is 1801 seconds old is not a recent exchange', () => {
    const messages = [msg('user', NOW_S - 3600), msg('agent', NOW_S - 1801)];
    expect(messages.map(ageMs)).toEqual([3_600_000, 1_801_000]);

    expect(hasRecentExchange(messages, NOW_MS)).toBe(false);
  });

  // U3: the 30-minute limit itself is not inside it; one millisecond less is
  it('U3 an exchange exactly 30 minutes old is not recent, and one 1 ms newer is recent', () => {
    const atLimit = [msg('agent', NOW_S - 1800)];
    expect(ageMs(atLimit[0])).toBe(CALL_GREETING_RECENT_MS);
    expect(hasRecentExchange(atLimit, NOW_MS)).toBe(false);

    const justInside = [msg('agent', (NOW_MS - 1_799_999) / 1000)];
    expect(Math.round(ageMs(justInside[0]))).toBe(1_799_999);
    expect(hasRecentExchange(justInside, NOW_MS)).toBe(true);
  });

  // U4: no transcript, or an empty one, with a clock within 30 minutes of timestamp 0
  it('U4 no transcript and an empty transcript are not recent exchanges', () => {
    expect(Math.abs(60_000 - 0)).toBeLessThan(CALL_GREETING_RECENT_MS);

    expect(hasRecentExchange(undefined, NOW_MS)).toBe(false);
    expect(hasRecentExchange([], NOW_MS)).toBe(false);
    expect(hasRecentExchange([], 60_000)).toBe(false);
  });

  // U5: the newest row is a system row, which is not an exchange
  it('U5 a recent system row does not make an old exchange recent', () => {
    const messages = [msg('user', NOW_S - 7200), msg('system', NOW_S - 60)];
    expect(messages.map((message) => message.role)).toEqual(['user', 'system']);
    expect(messages.map(ageMs)).toEqual([7_200_000, 60_000]);

    expect(hasRecentExchange(messages, NOW_MS)).toBe(false);
  });

  // U6: the only message is an agent's, the previous call's greeting
  it('U6 a lone agent message, the previous greeting, is a recent exchange', () => {
    const messages = [msg('agent', NOW_S - 300)];
    expect(messages.map((message) => [message.role, ageMs(message)])).toEqual([['agent', 300_000]]);

    expect(hasRecentExchange(messages, NOW_MS)).toBe(true);
  });

  // U7: the array's last message is older than its first, and the recent one is the Captain's
  it('U7 the latest time decides when the last message in the array is the older one, and a Captain message counts', () => {
    const messages = [msg('user', NOW_S - 60), msg('agent', NOW_S - 10_800)];
    expect(messages.map((message) => message.role)).toEqual(['user', 'agent']);
    expect(messages[1].timestamp).toBeLessThan(messages[0].timestamp);
    expect(messages.map(ageMs)).toEqual([60_000, 10_800_000]);

    expect(hasRecentExchange(messages, NOW_MS)).toBe(true);
  });

  // U8: a message time ahead of the browser clock
  it('U8 a message time ahead of the clock is recent within 30 minutes and not beyond them', () => {
    const slightlyAhead = [msg('agent', NOW_S + 120)];
    const farAhead = [msg('agent', NOW_S + 1860)];
    expect([slightlyAhead[0], farAhead[0]].map(ageMs)).toEqual([-120_000, -1_860_000]);

    expect(hasRecentExchange(slightlyAhead, NOW_MS)).toBe(true);
    expect(hasRecentExchange(farAhead, NOW_MS)).toBe(false);
  });

  // U9: times that are not finite or not positive are skipped
  it('U9 message times that are not finite or not positive are skipped', () => {
    const oneUsable = [msg('agent', NOW_S - 60), msg('agent', Infinity), msg('agent', Number.NaN)];
    expect(ageMs(oneUsable[0])).toBe(60_000);
    expect(hasRecentExchange(oneUsable, NOW_MS)).toBe(true);

    const noneUsable = [msg('agent', Number.NaN), msg('agent', 0), msg('agent', -5)];
    expect(hasRecentExchange(noneUsable, NOW_MS)).toBe(false);
  });
});
