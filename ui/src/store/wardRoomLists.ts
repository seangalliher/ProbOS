/* BF-1151 (#2034 F311, F321, F388): the reads of the Ward Room's lists: the thread lists of the Bridge and of the System view,
 * the DM channels, and a channel's threads. A read fails on an error answer, on a body that is not the list, and when no answer
 * comes within `RESOURCE_TIMEOUT_MS`. The failure is kept beside the rows read before (AD-1312 S1a, S1a-D4); only an
 * `unauthorized` one drops them (`failedResource`, F167). So a list that could not be read does not look like an empty one. */
import {
  failedResource, loadingResource, readErrorStatus, readResource, type ReadFailure, type ResourceState,
} from '../utils/resourceState';
import type { WardRoomChannel, WardRoomThread } from './types';

/** One entry of `GET /api/wardroom/dms`. */
export interface WardRoomDmChannel {
  channel: { id: string; name: string; description: string; created_at: number };
  latest_thread: any;
  thread_count: number;
  target_agent_id: string | null;
}

export type ListRead<Row> = ResourceState<Row[]>;

type Fields = Record<string, unknown>;
const isObject = (value: unknown): value is Fields => typeof value === 'object' && value !== null;
/** An empty id names nothing: the store does not read a channel without one. */
const isId = (value: unknown): value is string => typeof value === 'string' && value !== '';

/** BF-1195 (#2034 F429): React throws on an object that it has to draw as text, and an object that hides `toString` throws in a
 *  sum, a key or a lookup. No error boundary catches that, so a list with such a field counts as not read. */
const holdsNoObject = (row: Fields, ...fields: string[]): boolean => fields.every((field) => !isObject(row[field]));

/** The DM log and the profile cut the words of a channel's latest thread with `slice`, so a body is text or is not there. */
const isPreview = (thread: unknown): boolean => (isObject(thread)
  ? holdsNoObject(thread, 'id', 'created_at', 'last_activity') && typeof (thread.body ?? '') === 'string'
  : true);

/** The fields are those that the Ward Room's list, the Bridge and the System view draw or reckon with. */
function isThreadList(body: unknown): body is { threads: WardRoomThread[] } {
  return isObject(body) && Array.isArray(body.threads)
    && body.threads.every((thread) => isObject(thread) && isId(thread.id) && holdsNoObject(
      thread, 'title', 'author_id', 'author_callsign', 'thread_mode', 'net_score', 'reply_count',
      'channel_name', 'created_at', 'last_activity',
    ));
}

function isDmChannelList(body: unknown): body is WardRoomDmChannel[] {
  return Array.isArray(body) && body.every((entry) => (
    isObject(entry) && isObject(entry.channel) && isId(entry.channel.id) && typeof entry.channel.name === 'string'
    && holdsNoObject(entry.channel, 'description') && holdsNoObject(entry, 'thread_count') && isPreview(entry.latest_thread)
  ));
}

/** Reads a list once. It never rejects: a failure comes back as its kind. */
async function readList<Body, Row>(
  url: string, holdsList: (body: unknown) => body is Body, rowsOf: (body: Body) => Row[],
): Promise<Row[] | ReadFailure> {
  try {
    return rowsOf(await readResource(url, holdsList));
  } catch (error) {
    return readErrorStatus(error);
  }
}

/** The activity feed and a channel's threads answer `{ threads }` (`routers/wardroom.py`). */
export const readThreads = (url: string): Promise<WardRoomThread[] | ReadFailure> =>
  readList(url, isThreadList, (body) => body.threads);

/** The DM channels are a bare list (`routers/wardroom.py`). */
export const readDmChannels = (): Promise<WardRoomDmChannel[] | ReadFailure> =>
  readList('/api/wardroom/dms', isDmChannelList, (channels) => channels);

/** BF-1177 (#2034 F425): the entries of a channel list that can be chosen and sorted. An entry without an id names no channel,
 *  and the list on screen is sorted by name. The others are left out, so one bad entry does not hide the rest. The other fields
 *  are not checked: the list draws none of them, and a `department` that is not text gets the colour of an unknown one. */
export function usableChannels(entries: readonly unknown[]): WardRoomChannel[] {
  const usable = entries.filter((entry): entry is WardRoomChannel => (
    isObject(entry) && isId(entry.id) && typeof entry.name === 'string'
  ));
  if (usable.length < entries.length) {
    console.warn('BF-1177: Ward Room channels without an id or a name were left out:', entries.length - usable.length);
  }
  return usable;
}

const isChannelAnswer = (body: unknown): body is { channels: unknown[] } => isObject(body) && Array.isArray(body.channels);

/** The channels answer `{ channels }` (`routers/wardroom.py`). */
export const readChannels = (): Promise<WardRoomChannel[] | ReadFailure> =>
  readList('/api/wardroom/channels', isChannelAnswer, (body) => usableChannels(body.channels));

/** A channel's id and how many of its threads the Captain has not seen. */
export type UnreadCount = [channelId: string, count: number];

function isUnreadAnswer(body: unknown): body is { unread: Record<string, number> } {
  return isObject(body) && isObject(body.unread)
    && Object.values(body.unread).every((count) => typeof count === 'number');
}

/** The unread counts answer `{ unread }`, a count for each channel id (`routers/wardroom.py`). */
export const readUnreadCounts = (): Promise<UnreadCount[] | ReadFailure> =>
  readList('/api/wardroom/notifications?agent_id=captain', isUnreadAnswer, (body): UnreadCount[] => Object.entries(body.unread));

/** The state of a list that was read. */
export function takenList<Row>(identity: string, rows: Row[], observedAt = Date.now()): ListRead<Row> {
  const status = rows.length === 0 ? 'empty' : 'ready';
  return { identity, status, data: rows, refreshing: false, stale: false, observedAt, lastSuccess: status, retryable: false };
}

/** The state while a read runs. A list whose read has ended before keeps its status, as `fetchPresence` does: an ordinary
 *  refresh shows nothing, and a failure stays on screen until a read ends. */
export function readingList<Row>(held: ListRead<Row>, identity: string): ListRead<Row> {
  if (held.identity !== identity || held.status === 'idle') return loadingResource(held, identity);
  return { ...held, refreshing: held.data !== null };
}

/** The state after a read ended: its rows, or its failure over what was read before. */
export function settledList<Row>(held: ListRead<Row>, outcome: Row[] | ReadFailure): ListRead<Row> {
  return typeof outcome === 'string' ? failedResource(held, outcome) : takenList(held.identity, outcome);
}

/** Numbers the reads of one list in the order they were asked for, because their answers can come in another order. */
export class ReadOrder {
  private asked = 0;
  private answered = 0;
  private taken = 0;

  next(): number {
    this.asked += 1;
    return this.asked;
  }

  /** Whether the end of `read` counts: a list unless a newer list was taken, a failure unless a newer read has ended. */
  counts(read: number, failed: boolean): boolean {
    if (read < (failed ? this.answered : this.taken)) return false;
    this.answered = Math.max(this.answered, read);
    if (!failed) this.taken = read;
    return true;
  }
}
