/* AD-1378 (#1935) HXI tests: one route helper for the hearing (UH1) and lessons (UH2) seams.
 *
 * `installRoutes(table)` stubs `fetch` with `vi.stubGlobal`. A key is "<METHOD> <path without query>".
 * A value is a RouteSpec, a list of them (answered in order, the last one repeats) or a function of the
 * recorded call (it may return a promise, which is how a test holds an answer back). Every call is
 * recorded, and an aborted signal rejects the call even while its answer is held back. An UNROUTED
 * request is recorded in `unrouted` and THEN throws (the call rejects, as a thrown fetch does): a store
 * that swallows the error as a network failure cannot hide it, because `uninstallRoutes(routes)` fails the test.
 *
 * The fixtures under ../fixtures/ad1378/ copy the shapes the HXI renders from the S1 contract
 * (prompts/ad-1378-s1-hearing-the-violin.md, revision 2a; the HXI prompt's section 4a is the mirror).
 * The server tests of S1 H4 check their real answers against the same key sets (amendment S1-A4):
 *   hearing-state.json                     S1 4d `GET /api/hearing/state`: `agents[]` and `input` {label, device, channel}
 *   hearing-state-muted-missing.json       S1 5a-7: `problem: "profile_missing"`; 4d: `input: null` with `input_problem`
 *   hearing-state-listening.json           S1 4c `HearingState`: `listening`, `listen_id`, `listen_started_at`
 *   hearing-state-label-differs.json       S1 4d: the operator's `input.label` differs from the Windows `input.device`
 *   hearing-mute-200.json / -unmute-200    S1 4d: 200 {agent_id, muted, changed, changed_at, durable}
 *   hearing-mute-503-not-durable.json      S1 5a-6 and R17: 503 {detail: {code: "mute_not_durable", applied_until_restart}}
 *   hearing-unmute-503-write-failed.json   S1 5a-6 and 4d: 503 `mute_store_write_failed` (still muted)
 *   hearing-unmute-404-profile.json        S1 5a-7: 404 `profile_not_found` (unmute only), as {detail: "<code>"}
 *   hearing-unavailable-503.json           S1 4d: 503 `hearing_unavailable` while hearing is disabled
 *   event-hearing-mute-changed.json        S1 section 0 `hearing_mute_changed` payload
 *   event-hearing-listening-on/off.json    S1 section 0 `hearing_listening_changed` payload
 * `frame` and `installSnapshot` copy crewSessionLiveRefresh.test.ts (`GENERATION`, `frame`, `installSnapshot`).
 */
import { vi } from 'vitest';

import { useStore } from '../../store/useStore';
import type { WSEvent } from '../../store/types';

import eventHearingListeningOff from '../fixtures/ad1378/event-hearing-listening-off.json';
import eventHearingListeningOn from '../fixtures/ad1378/event-hearing-listening-on.json';
import eventHearingMuteChanged from '../fixtures/ad1378/event-hearing-mute-changed.json';
import hearingMute200 from '../fixtures/ad1378/hearing-mute-200.json';
import hearingMute503NotDurable from '../fixtures/ad1378/hearing-mute-503-not-durable.json';
import hearingStateLabelDiffers from '../fixtures/ad1378/hearing-state-label-differs.json';
import hearingStateListening from '../fixtures/ad1378/hearing-state-listening.json';
import hearingStateMutedMissing from '../fixtures/ad1378/hearing-state-muted-missing.json';
import hearingState from '../fixtures/ad1378/hearing-state.json';
import hearingUnavailable503 from '../fixtures/ad1378/hearing-unavailable-503.json';
import hearingUnmute200 from '../fixtures/ad1378/hearing-unmute-200.json';
import hearingUnmute404Profile from '../fixtures/ad1378/hearing-unmute-404-profile.json';
import hearingUnmute503WriteFailed from '../fixtures/ad1378/hearing-unmute-503-write-failed.json';

export const GENERATION = 'a'.repeat(32);

/** The fixtures, as parsed JSON. Use `clone` before changing one. */
export const fixtures = {
  hearingState,
  hearingStateMutedMissing,
  hearingStateListening,
  hearingStateLabelDiffers,
  hearingMute200,
  hearingUnmute200,
  hearingMute503NotDurable,
  hearingUnmute503WriteFailed,
  hearingUnmute404Profile,
  hearingUnavailable503,
  eventHearingMuteChanged,
  eventHearingListeningOn,
  eventHearingListeningOff,
} as const;

export function clone<T>(value: T): T {
  return structuredClone(value);
}

export interface RecordedCall {
  method: string;
  url: string;
  path: string;
  headers: Record<string, string>;
  body: unknown;
}

export interface RouteSpec {
  status?: number;
  /** JSON body; omitted means an empty body (a 204). */
  body?: unknown;
  /** A raw, possibly non-JSON, text body. */
  text?: string;
  /** A binary body (audio). */
  blob?: Blob;
}

export type RouteHandler = RouteSpec | RouteSpec[] | ((call: RecordedCall) => RouteSpec | Promise<RouteSpec>);

export interface InstalledRoutes {
  readonly calls: RecordedCall[];
  readonly unrouted: string[];
  callsTo(key: string): RecordedCall[];
  /** Adds or replaces a route mid-test. */
  route(key: string, handler: RouteHandler): void;
}

function parseBody(body: unknown): unknown {
  if (typeof body !== 'string') return body;
  try {
    return JSON.parse(body);
  } catch {
    return body;
  }
}

async function toResponse(spec: RouteSpec): Promise<Response> {
  const status = spec.status ?? 200;
  if (spec.blob !== undefined) {
    // jsdom's Blob has no stream(), which Node 22's Response asks of a Blob body: the bytes go in instead.
    return new Response(await spec.blob.arrayBuffer(), { status, headers: { 'Content-Type': spec.blob.type || 'application/octet-stream' } });
  }
  if (spec.text !== undefined) return new Response(spec.text, { status });
  if (spec.body === undefined) return new Response(null, { status });
  return new Response(JSON.stringify(spec.body), { status, headers: { 'Content-Type': 'application/json' } });
}

export function installRoutes(table: Record<string, RouteHandler>): InstalledRoutes {
  const routes = new Map<string, RouteHandler>(Object.entries(table));
  const served = new Map<string, number>();
  const calls: RecordedCall[] = [];
  const unrouted: string[] = [];

  vi.stubGlobal('fetch', (input: RequestInfo | URL, init: RequestInit = {}): Promise<Response> => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.toString() : input.url;
    const method = (init.method ?? 'GET').toUpperCase();
    const path = url.split('?')[0];
    const key = `${method} ${path}`;
    const headers: Record<string, string> = {};
    new Headers(init.headers).forEach((value, name) => { headers[name] = value; });
    const call: RecordedCall = { method, url, path, headers, body: parseBody(init.body) };
    calls.push(call);
    const handler = routes.get(key);
    if (handler === undefined) {
      unrouted.push(key);
      return Promise.reject(new Error(`ad1378Routes: unrouted request ${key}`));
    }
    const answer = async (): Promise<Response> => {
      if (typeof handler === 'function') return toResponse(await handler(call));
      if (Array.isArray(handler)) {
        const index = Math.min(served.get(key) ?? 0, handler.length - 1);
        served.set(key, index + 1);
        return toResponse(handler[index]);
      }
      return toResponse(handler);
    };
    // A real fetch rejects when its signal aborts, even while the answer is held back.
    const aborted = new Promise<never>((_, reject) => {
      const signal = init.signal;
      if (!signal) return;
      const fail = (): void => reject(new DOMException('The operation was aborted.', 'AbortError'));
      if (signal.aborted) fail();
      else signal.addEventListener('abort', fail, { once: true });
    });
    return Promise.race([answer(), aborted]);
  });

  return {
    calls,
    unrouted,
    callsTo: (key: string) => calls.filter((call) => `${call.method} ${call.path}` === key),
    route: (key: string, handler: RouteHandler) => {
      routes.set(key, handler);
      served.delete(key);
    },
  };
}

/** Restores `fetch`, then fails the test when a request had no route. */
export function uninstallRoutes(installed?: InstalledRoutes): void {
  vi.unstubAllGlobals();
  if (installed !== undefined && installed.unrouted.length > 0) {
    throw new Error(`ad1378Routes: unrouted requests: ${installed.unrouted.join(', ')}`);
  }
}

export function frame(type: string, data: Record<string, unknown>, sequence: number, generation = GENERATION): WSEvent {
  return { type, data, timestamp: 1, stream: { generation, sequence } };
}

export function installSnapshot(sequence = 0, generation = GENERATION): void {
  useStore.getState().handleEvent(frame('state_snapshot', {
    agents: [], connections: [], pools: [], system_mode: 'active',
    tc_n: 0, routing_entropy: 0,
  }, sequence, generation));
}

/** The reads a `state_snapshot` makes (useStore refreshes the active game and the build queue): spread them into a route
 *  table whose test calls `installSnapshot`. */
export const SNAPSHOT_ROUTES: Record<string, RouteHandler> = {
  'GET /api/recreation/active': { body: { game: null } },
  'GET /api/build/queue': { body: { status: 'ok', items: [], active_count: 0 } },
};
