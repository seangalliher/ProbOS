/**
 * AD-1378 (#1935) S1-H: the hearing routes and the shapes the HXI checks (the key sets the server tests of
 * S1 H4 check their real answers against).
 */
import { afterEach, describe, expect, it } from 'vitest';

import {
  clone,
  fixtures,
  installRoutes,
  uninstallRoutes,
  type InstalledRoutes,
} from '../../../__tests__/helpers/ad1378Routes';
import {
  fetchHearingState,
  isHearingState,
  isListeningChanged,
  isMuteAnswer,
  isMuteChanged,
  postMute,
} from '../hearingApi';

const STATE = 'GET /api/hearing/state';
let routes: InstalledRoutes | undefined;

afterEach(() => {
  uninstallRoutes(routes);
  routes = undefined;
  window.history.replaceState({}, '', '/');
});

describe('validators', () => {
  it.each([
    ['hearingState', fixtures.hearingState],
    ['hearingStateMutedMissing', fixtures.hearingStateMutedMissing],
    ['hearingStateListening', fixtures.hearingStateListening],
    ['hearingStateLabelDiffers', fixtures.hearingStateLabelDiffers],
  ])('the %s fixture is a hearing state', (_name, body) => {
    expect(isHearingState(body)).toBe(true);
  });

  it('the answers and events the fixtures hold pass their validators', () => {
    expect(isMuteAnswer(fixtures.hearingMute200)).toBe(true);
    expect(isMuteAnswer(fixtures.hearingUnmute200)).toBe(true);
    expect(isMuteChanged(fixtures.eventHearingMuteChanged)).toBe(true);
    expect(isListeningChanged(fixtures.eventHearingListeningOn)).toBe(true);
    expect(isListeningChanged(fixtures.eventHearingListeningOff)).toBe(true);
  });

  it('extra keys are ignored', () => {
    const state = { ...clone(fixtures.hearingState), future: 1 };
    Object.assign(state.agents[0], { future: 1 });
    Object.assign(state.input, { future: 1 });
    expect(isHearingState(state)).toBe(true);
    expect(isMuteAnswer({ ...fixtures.hearingMute200, future: 1 })).toBe(true);
    expect(isMuteChanged({ ...fixtures.eventHearingMuteChanged, future: 1 })).toBe(true);
    expect(isListeningChanged({ ...fixtures.eventHearingListeningOn, future: 1 })).toBe(true);
  });

  it.each(Object.keys(fixtures.hearingState.agents[0]))('an agent entry without %s is not understood', (key) => {
    const state = clone(fixtures.hearingState);
    delete (state.agents[0] as Record<string, unknown>)[key];
    expect(isHearingState(state)).toBe(false);
  });

  it.each(Object.keys(fixtures.hearingMute200))('a mute answer without %s is not understood', (key) => {
    const answer: Record<string, unknown> = { ...fixtures.hearingMute200 };
    delete answer[key];
    expect(isMuteAnswer(answer)).toBe(false);
  });

  it.each(Object.keys(fixtures.eventHearingMuteChanged))('a mute event without %s is not understood', (key) => {
    const event: Record<string, unknown> = { ...fixtures.eventHearingMuteChanged };
    delete event[key];
    expect(isMuteChanged(event)).toBe(false);
  });

  it.each(Object.keys(fixtures.eventHearingListeningOn))('a listening event without %s is not understood', (key) => {
    const event: Record<string, unknown> = { ...fixtures.eventHearingListeningOn };
    delete event[key];
    expect(isListeningChanged(event)).toBe(false);
  });

  it('checks the types of the keys it lists', () => {
    const wrongState = clone(fixtures.hearingState);
    Object.assign(wrongState.agents[0], { hearing: 'maybe' });
    expect(isHearingState(wrongState)).toBe(false);
    expect(isHearingState({ agents: 'none', input: null })).toBe(false);
    expect(isHearingState({ agents: [], input: { label: 3, channel: 1 } })).toBe(false);
    expect(isHearingState({ agents: [], input: { label: 'x', channel: '1' } })).toBe(false);
    expect(isHearingState({ agents: [], input: undefined })).toBe(false);
    expect(isHearingState(null)).toBe(false);
    expect(isMuteAnswer({ ...fixtures.hearingMute200, muted: 'true' })).toBe(false);
    expect(isMuteChanged({ ...fixtures.eventHearingMuteChanged, changed_at: 12 })).toBe(false);
    expect(isListeningChanged({ ...fixtures.eventHearingListeningOn, listening: 1 })).toBe(false);
    expect(isListeningChanged({ ...fixtures.eventHearingListeningOn, channel: 'one' })).toBe(false);
  });

  it('input may hold a clip instead of a device, and input_problem is optional', () => {
    expect(isHearingState({ agents: [], input: { label: 'open A', clip: 'open-a.wav', channel: 1 } })).toBe(true);
    expect(isHearingState({ agents: [], input: null, input_problem: 'profile not found' })).toBe(true);
    expect(isHearingState({ agents: [], input: null, input_problem: 7 })).toBe(false);
  });

  it('F1-V1 an input that names neither a device nor a clip is not understood', () => {
    // F1-V1: the same label and channel are understood with a device; only the source is missing.
    expect(isHearingState({ agents: [], input: { label: 'Line 3+4', device: 'Line 3+4', channel: 1 } })).toBe(true);
    expect(isHearingState({ agents: [], input: { label: 'Line 3+4', channel: 1 } })).toBe(false);
  });

  it('F1-V2 an input that names both a device and a clip is not understood', () => {
    // F1-V2: the clip alone is understood.
    expect(isHearingState({ agents: [], input: { label: 'open A', clip: 'open-a.wav', channel: 1 } })).toBe(true);
    expect(isHearingState({ agents: [], input: { label: 'open A', device: 'Line 3+4', clip: 'open-a.wav', channel: 1 } })).toBe(false);
  });

  it('F1-V3 a source that is not a string is not understood', () => {
    // F1-V3: each input names exactly one source, of the wrong type; the same input with a string device is understood.
    expect(isHearingState({ agents: [], input: { label: 'Line 3+4', device: 'Line 3+4', channel: 1 } })).toBe(true);
    expect(isHearingState({ agents: [], input: { label: 'Line 3+4', device: 7, channel: 1 } })).toBe(false);
    expect(isHearingState({ agents: [], input: { label: 'open A', clip: null, channel: 1 } })).toBe(false);
  });
});

describe('fetchHearingState', () => {
  it('200 with a valid body is ready, and the request is a bearer GET', async () => {
    window.history.replaceState({}, '', '/?token=page-token-h');
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState } });
    await expect(fetchHearingState()).resolves.toEqual({ kind: 'ready', state: fixtures.hearingState });
    expect(routes.calls).toHaveLength(1);
    expect(routes.calls[0].method).toBe('GET');
    expect(routes.calls[0].headers.authorization).toBe('Bearer page-token-h');
  });

  it.each([
    ['404', { status: 404, body: { detail: 'Not Found' } }, { kind: 'unavailable' }],
    ['404 with no body', { status: 404 }, { kind: 'unavailable' }],
    ['503 hearing_unavailable', { status: 503, body: fixtures.hearingUnavailable503 }, { kind: 'unavailable' }],
    ['503 with another code', { status: 503, body: { detail: 'starting' } }, { kind: 'error', status: 503 }],
    ['503 with no body', { status: 503 }, { kind: 'error', status: 503 }],
    ['500', { status: 500, body: {} }, { kind: 'error', status: 500 }],
    ['401', { status: 401, body: { detail: 'unauthorized' } }, { kind: 'error', status: 401 }],
    ['200 with an invalid body', { body: { agents: [{}], input: null } }, { kind: 'error', status: 200 }],
    ['200 with a body that is not JSON', { text: 'oops' }, { kind: 'error', status: 200 }],
  ])('%s', async (_name, route, expected) => {
    routes = installRoutes({ [STATE]: route });
    await expect(fetchHearingState()).resolves.toEqual(expected);
  });

  it('a network failure is an error with no status', async () => {
    routes = installRoutes({ [STATE]: () => { throw new Error('network down'); } });
    await expect(fetchHearingState()).resolves.toEqual({ kind: 'error', status: null });
  });

  it('an aborted signal is a network error', async () => {
    routes = installRoutes({ [STATE]: () => new Promise(() => {}) });
    const controller = new AbortController();
    const reading = fetchHearingState(controller.signal);
    controller.abort();
    await expect(reading).resolves.toEqual({ kind: 'error', status: null });
  });
});

describe('postMute', () => {
  it('posts the mute and unmute routes with no body, and a bearer', async () => {
    window.history.replaceState({}, '', '/?token=page-token-p');
    routes = installRoutes({
      'POST /api/hearing/counselor-0/mute': { body: fixtures.hearingMute200 },
      'POST /api/hearing/counselor-0/unmute': { body: fixtures.hearingUnmute200 },
    });
    await expect(postMute('counselor-0', true)).resolves.toEqual({ kind: 'ok', answer: fixtures.hearingMute200 });
    await expect(postMute('counselor-0', false)).resolves.toEqual({ kind: 'ok', answer: fixtures.hearingUnmute200 });
    expect(routes.calls.map((call) => `${call.method} ${call.path}`)).toEqual([
      'POST /api/hearing/counselor-0/mute',
      'POST /api/hearing/counselor-0/unmute',
    ]);
    expect(routes.calls.every((call) => call.body === undefined)).toBe(true);
    expect(routes.calls[0].headers.authorization).toBe('Bearer page-token-p');
  });

  it.each([
    ['503 mute_not_durable', 503, fixtures.hearingMute503NotDurable, 'mute_not_durable'],
    ['503 mute_store_write_failed', 503, fixtures.hearingUnmute503WriteFailed, 'mute_store_write_failed'],
    ['404 profile_not_found (a string detail)', 404, fixtures.hearingUnmute404Profile, 'profile_not_found'],
    ['503 hearing_unavailable', 503, fixtures.hearingUnavailable503, 'hearing_unavailable'],
    ['500 with no code', 500, { oops: true }, null],
  ])('a refusal: %s', async (_name, status, body, code) => {
    routes = installRoutes({ 'POST /api/hearing/counselor-0/mute': { status, body } });
    await expect(postMute('counselor-0', true)).resolves.toEqual({ kind: 'refused', status, code, body });
  });

  it('a 200 that is not a mute answer is an error with status 200, not an ok', async () => {
    routes = installRoutes({ 'POST /api/hearing/counselor-0/mute': { body: { ok: true } } });
    await expect(postMute('counselor-0', true)).resolves.toEqual({ kind: 'error', status: 200 });
  });

  it('F2-A1 a 200 mute answer about another agent is an error with status 200, not an ok', async () => {
    // F2-A1: the answer is well-formed and names science-1; the request named counselor-0.
    const answer = { ...fixtures.hearingMute200, agent_id: 'science-1' };
    expect(isMuteAnswer(answer)).toBe(true);
    routes = installRoutes({ 'POST /api/hearing/counselor-0/mute': { body: answer } });
    await expect(postMute('counselor-0', true)).resolves.toEqual({ kind: 'error', status: 200 });
  });

  it('a network failure is an error with no status', async () => {
    routes = installRoutes({ 'POST /api/hearing/counselor-0/mute': () => { throw new Error('network down'); } });
    await expect(postMute('counselor-0', true)).resolves.toEqual({ kind: 'error', status: null });
  });

  it('encodes the agent id', async () => {
    routes = installRoutes({ 'POST /api/hearing/crew%2Fone/unmute': { body: { ...fixtures.hearingUnmute200, agent_id: 'crew/one' } } });
    await expect(postMute('crew/one', false)).resolves.toMatchObject({ kind: 'ok' });
  });
});
