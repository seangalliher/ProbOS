/**
 * AD-1312 S1a (S1a-D3): `readResource` lets a fetcher that returns data or throws still say why it failed.
 * The rejection carries the status `requestResource` classified, so a caller can tell "unavailable" from
 * "disabled" from "unauthorized". Every read goes through an injected transport; nothing touches the network.
 */
import { describe, it, expect, vi } from 'vitest';

import { readErrorStatus, readResource, ResourceReadError } from '../resourceState';

interface Roster { crew: string[] }

const isRoster = (payload: unknown): payload is Roster => (
  payload !== null && typeof payload === 'object' && Array.isArray((payload as { crew?: unknown }).crew)
);
const isNullableRoster = (payload: unknown): payload is Roster | null => payload === null || isRoster(payload);
const reply = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });
const transport = (answer: () => Response) => vi.fn<typeof fetch>(async () => answer());
// A read that resolves reads as `null`, so a missing rejection fails the instance check below.
const rejection = (read: Promise<unknown>): Promise<unknown> => read.then(() => null, (error: unknown) => error);

describe('readResource (AD-1312 S1a)', () => {
  it('readResource resolves the validated payload of a 200', async () => {
    const fetchImpl = transport(() => reply({ crew: ['Forge', 'Ezri'] }));

    await expect(readResource('/api/crew/roster', isRoster, undefined, fetchImpl)).resolves.toEqual({ crew: ['Forge', 'Ezri'] });

    expect(fetchImpl).toHaveBeenCalledTimes(1);
    expect(fetchImpl.mock.calls[0][0]).toBe('/api/crew/roster');
    expect(fetchImpl.mock.calls[0][1]?.signal).toBeInstanceOf(AbortSignal);

    // A validated `null` is a ready payload too. Premise: this validator accepts null, and the transport was asked once.
    expect(isNullableRoster(null)).toBe(true);
    const nullBody = vi.fn<typeof fetch>(async () => new Response('null', { status: 200 }));
    await expect(readResource('/api/crew/roster', isNullableRoster, undefined, nullBody)).resolves.toBeNull();
    expect(nullBody).toHaveBeenCalledTimes(1);
  });

  it("it rejects with ResourceReadError('unavailable') for a 503 without JSON, and with the envelope's state ('disabled') when the body carries one", async () => {
    const withoutJson = transport(() => new Response('upstream is down', { status: 503 }));
    const withEnvelope = transport(() => reply({
      availability: { state: 'disabled', code: 'crew_disabled', message: 'Crew reads are switched off', retryable: false },
    }, 503));

    const unavailable = await rejection(readResource('/api/crew/roster', isRoster, undefined, withoutJson));
    const disabled = await rejection(readResource('/api/crew/roster', isRoster, undefined, withEnvelope));

    // Premise: both reads were made and both ended in the module's own error, not in a transport or type error.
    expect(withoutJson).toHaveBeenCalledTimes(1);
    expect(withEnvelope).toHaveBeenCalledTimes(1);
    expect(unavailable).toBeInstanceOf(ResourceReadError);
    expect(disabled).toBeInstanceOf(ResourceReadError);
    expect(unavailable).toMatchObject({ name: 'ResourceReadError', status: 'unavailable' });
    expect(disabled).toMatchObject({ name: 'ResourceReadError', status: 'disabled' });
  });

  it("it rejects with 'unauthorized' for a 403 and 'failed' for a payload the validator refuses; readErrorStatus(new Error('x')) is 'failed'", async () => {
    const forbidden = transport(() => reply({ detail: 'forbidden' }, 403));
    const refused = { crew: 'not a list' };
    // Premise: the 200 below is refused by the validator alone, not by its status.
    expect(isRoster(refused)).toBe(false);
    const refusedRead = transport(() => reply(refused));

    const denied = await rejection(readResource('/api/crew/roster', isRoster, undefined, forbidden));
    const invalid = await rejection(readResource('/api/crew/roster', isRoster, undefined, refusedRead));

    expect(forbidden).toHaveBeenCalledTimes(1);
    expect(refusedRead).toHaveBeenCalledTimes(1);
    expect(denied).toBeInstanceOf(ResourceReadError);
    expect(invalid).toBeInstanceOf(ResourceReadError);
    expect(denied).toMatchObject({ status: 'unauthorized' });
    expect(invalid).toMatchObject({ status: 'failed' });

    expect(readErrorStatus(new Error('x'))).toBe('failed');
    expect(readErrorStatus('x')).toBe('failed');
    expect(readErrorStatus(undefined)).toBe('failed');
    // Not a constant: an error that carries a status reports it.
    expect(readErrorStatus(new ResourceReadError('disabled'))).toBe('disabled');

    // An aborted read fails with 'failed' and never reaches the transport. Premise: that transport serves a live read.
    const wouldSucceed = transport(() => reply({ crew: ['Forge'] }));
    await expect(readResource('/api/crew/roster', isRoster, new AbortController().signal, wouldSucceed)).resolves.toEqual({ crew: ['Forge'] });
    expect(wouldSucceed).toHaveBeenCalledTimes(1);
    const aborted = new AbortController();
    aborted.abort();
    const abortedRead = await rejection(readResource('/api/crew/roster', isRoster, aborted.signal, wouldSucceed));
    expect(abortedRead).toBeInstanceOf(ResourceReadError);
    expect(abortedRead).toMatchObject({ status: 'failed' });
    expect(wouldSucceed).toHaveBeenCalledTimes(1);

    // An abort that lands after the transport answered: the signal reads as aborted only once the transport was
    // called and never fires an event, so the read itself completes and the delivery boundary is what rejects.
    const lateAbort = (): { signal: AbortSignal; fetchImpl: ReturnType<typeof transport>; abortedOnRead: () => boolean } => {
      let aborted = false;
      const signal = { get aborted() { return aborted; }, addEventListener: () => undefined, removeEventListener: () => undefined };
      const fetchImpl = vi.fn<typeof fetch>(async () => {
        aborted = true;
        return new Response('null', { status: 200 });
      });
      return { signal: signal as unknown as AbortSignal, fetchImpl, abortedOnRead: () => aborted };
    };
    // Premise: with a signal that never reads as aborted, the same transport body resolves the payload once.
    const live = vi.fn<typeof fetch>(async () => new Response('null', { status: 200 }));
    await expect(readResource('/api/crew/roster', isNullableRoster, new AbortController().signal, live)).resolves.toBeNull();
    expect(live).toHaveBeenCalledTimes(1);
    const late = lateAbort();
    const lateRead = await rejection(readResource('/api/crew/roster', isNullableRoster, late.signal, late.fetchImpl));
    expect(late.fetchImpl).toHaveBeenCalledTimes(1);
    expect(late.abortedOnRead()).toBe(true);
    expect(lateRead).toBeInstanceOf(ResourceReadError);
    expect(lateRead).toMatchObject({ status: 'failed' });
  });
});
