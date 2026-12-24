/* BF-1116 (#2034 F37, F39): a write on the Bridge or the System view shows the vessel's answer. `sendWrite` returns
 * what came back and never rejects; each `...Note` maps that to the text the control shows, or to `null` when the
 * answer needs no text. Each text names only what the answer carried: no answer, a refusal by the vessel's crew-scope
 * check (`crewScopeRefusal`), any other refusal with its HTTP status, a body that could not be read, or one of the
 * route's own outcomes. `NotificationWrites` holds the notification cards' writes by notification id, so a write
 * outlives the card that started it. BF-1121 (#2034 F39): for a route that can fail after its effect, an HTTP error that
 * is not a crew-scope refusal reads "did not confirm" (`unconfirmedNote`), not "refused". */

import { crewScopeFetch, crewScopeRefusal, errorCode, readJson } from '../../utils/crewScopeFetch';

/** One write's answer. `status` is `null` when no answer arrived (`crewScopeFetch` threw or rejected); `body` is the
 *  parsed JSON, or `null`. */
interface WriteAnswer {
  ok: boolean;
  status: number | null;
  body: unknown;
}

/** Sends `init` to `input` once, through `crewScopeFetch`: a same-origin request that carries the page's crew-scope
 *  token as its bearer when the page address has one (BF-1118, #2034). */
export async function sendWrite(input: string, init: RequestInit): Promise<WriteAnswer> {
  let response: Response;
  try {
    response = await crewScopeFetch(input, init);
  } catch {
    return { ok: false, status: null, body: null };
  }
  return { ok: response.ok, status: response.status, body: await readJson(response) };
}

function fields(body: unknown): Record<string, unknown> | null {
  return typeof body === 'object' && body !== null ? (body as Record<string, unknown>) : null;
}

/** Mark read: `POST /api/notifications/{id}/ack` answers `{ acknowledged }`, false exactly when the vessel holds no
 *  notification with that id (`routers/system.py:544-548`, `notifications.py:142-149`). */
export function markReadNote(answer: WriteAnswer): string | null {
  if (answer.status === null) return 'Mark read got no answer from the vessel.';
  if (!answer.ok) return crewScopeRefusal(answer.status, answer.body) ?? `The vessel refused Mark read (${answer.status}).`;
  const acknowledged = fields(answer.body)?.acknowledged;
  if (acknowledged === true) return null;
  if (acknowledged === false) return 'This notification is no longer on the vessel; nothing was marked read.';
  return "The vessel's answer to Mark read could not be read.";
}

/** Accept: `POST /api/notifications/{id}/accept` answers 200 with `dispatched`, and a `reason` when it is false
 *  (`routers/system.py:558-615`). Of these reasons, only `no_action` acknowledges the notification. */
const ACCEPT_REASONS: ReadonlyMap<string, string> = new Map([
  ['not_found', 'This notification is no longer on the vessel; nothing was dispatched.'],
  ['no_action', 'This notification has no action to run; the vessel marked it read.'],
  ['no_bus', "The vessel's intent bus is not running; nothing was dispatched."],
  ['denied', "The vessel's authorization check refused the action; nothing was dispatched."],
  ['dispatch_error', 'The action failed to dispatch; Accept can be tried again.'],
]);

export function acceptNote(answer: WriteAnswer): string | null {
  if (answer.status === null) return 'Accept got no answer from the vessel.';
  if (!answer.ok) return crewScopeRefusal(answer.status, answer.body) ?? `The vessel refused Accept (${answer.status}).`;
  const body = fields(answer.body);
  if (body?.dispatched === true) return body.responders === 0 ? 'The action was sent; no agent responded.' : null;
  if (body?.dispatched === false && typeof body.reason === 'string') {
    return ACCEPT_REASONS.get(body.reason) ?? `The vessel did not dispatch the action (${body.reason}).`;
  }
  return "The vessel's answer to Accept could not be read.";
}

/** Mark all read: `POST /api/notifications/ack-all` answers `{ acknowledged }`, the number it marked
 *  (`routers/system.py:551-555`, `notifications.py:151-160`). */
export function markAllReadNote(answer: WriteAnswer): string | null {
  if (answer.status === null) return 'Mark all read got no answer from the vessel.';
  if (!answer.ok) return crewScopeRefusal(answer.status, answer.body) ?? `The vessel refused Mark all read (${answer.status}).`;
  const marked = fields(answer.body)?.acknowledged;
  if (typeof marked === 'number' && marked > 0) return null;
  if (marked === 0) return 'The vessel had no unread notifications to mark.';
  return "The vessel's answer to Mark all read could not be read.";
}

/** Shutdown: `POST /api/system/shutdown` answers 200 once it has scheduled the stop (`routers/system.py:384-438`). */
export function shutdownNote(answer: WriteAnswer): string {
  if (answer.status === null) return 'The shutdown request got no answer from the vessel.';
  if (!answer.ok) return crewScopeRefusal(answer.status, answer.body) ?? `The vessel refused the shutdown request (${answer.status}).`;
  return 'The vessel accepted the shutdown request.';
}

/** The text for an answer that is missing or not OK, for a route that can fail after its effect. `uncertain` is the
 *  sentence about that effect; it is left out when the answer names a reason. */
export function unconfirmedNote(answer: WriteAnswer, name: string, uncertain: string): string {
  if (answer.status === null) return `${name} got no answer from the vessel. ${uncertain}`;
  const refusal = crewScopeRefusal(answer.status, answer.body);
  if (refusal) return refusal;
  const reason = errorCode(answer.body);
  return reason
    ? `The vessel did not confirm ${name} (${answer.status}: ${reason}).`
    : `The vessel did not confirm ${name} (${answer.status}). ${uncertain}`;
}

/** Lock and Unlock: `PATCH /api/wardroom/threads/{id}` answers the thread (`routers/wardroom.py:317-328`). It commits the
 *  change before it reads the thread back (`ward_room/threads.py:761-785`). `null`: the answer says the thread is as asked. */
export function threadLockNote(answer: WriteAnswer, locked: boolean): string | null {
  const name = locked ? 'Lock' : 'Unlock';
  const state = locked ? 'locked' : 'unlocked';
  if (!answer.ok) return unconfirmedNote(answer, name, `The thread may still have been ${state}.`);
  return fields(answer.body)?.locked === locked ? null : `The vessel's answer does not say that the thread was ${state}.`;
}

/** BF-1130 (#2034 F294, F320): the text for a write whose answer the HXI failed to handle. */
export const ANSWER_NOT_SHOWN = "The HXI could not show the vessel's answer.";

/** One notification's write: `busy` while its request runs, then the text for the vessel's answer (`null`: none). */
interface NotificationWrite {
  busy: boolean;
  text: string | null;
}

const IDLE: NotificationWrite = { busy: false, text: null };

/** The writes of notification cards, by notification id. The Bridge holds one for all its cards: the vessel's
 *  acknowledgement moves a card from Attention to Notifications, which mounts a new card, and the write keeps its
 *  pending state and its text across that move. A card mounted without one holds its own. `useThreadLocks` holds one for
 *  its rows, by thread id (BF-1121). Read with `useSyncExternalStore`. */
export class NotificationWrites {
  private entries: ReadonlyMap<string, NotificationWrite> = new Map();
  private readonly listeners = new Set<() => void>();

  readonly subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => { this.listeners.delete(listener); };
  };

  readonly snapshot = (): ReadonlyMap<string, NotificationWrite> => this.entries;

  /** The write of notification `id`, or an idle one. */
  get(id: string): NotificationWrite {
    return this.entries.get(id) ?? IDLE;
  }

  /** Sends `init` to `input` for notification `id`: busy with no text while it runs, then the text `note` gives. The
   *  answer is dropped when the entry is no longer the one this call put: `retain` dropped it, or a later call replaced
   *  it. When `note` throws, the write ends with `ANSWER_NOT_SHOWN` and the error goes to the caller. */
  async run(id: string, input: string, init: RequestInit, note: (answer: WriteAnswer) => string | null): Promise<void> {
    const started: NotificationWrite = { busy: true, text: null };
    this.put(id, started);
    let text: string | null = ANSWER_NOT_SHOWN;
    try {
      text = note(await sendWrite(input, init));
    } finally {
      if (this.entries.get(id) === started) this.put(id, { busy: false, text });
    }
  }

  /** Drops the write of every notification not in `ids`. */
  retain(ids: ReadonlySet<string>): void {
    const kept = new Map<string, NotificationWrite>();
    this.entries.forEach((write, id) => { if (ids.has(id)) kept.set(id, write); });
    if (kept.size === this.entries.size) return;
    this.entries = kept;
    this.notify();
  }

  private put(id: string, write: NotificationWrite): void {
    this.entries = new Map(this.entries).set(id, write);
    this.notify();
  }

  private notify(): void {
    this.listeners.forEach(listener => listener());
  }
}
