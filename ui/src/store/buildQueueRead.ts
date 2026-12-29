/* BF-1155 (#2034 F315): the read of the vessel's build queue. The queue's events tell a page only what happens after it
 * connected, so the store asks for the whole list after each state snapshot and each resync. An event that comes while a
 * read is on its way wins over that read's answer: a later change has an event of its own, which follows if the vessel emits
 * it and the stream delivers it. (The moves to `dispatched` and `building` are not reported, and the stream drops a queue
 * event over its limits without a resync.) */
import { readResource } from '../utils/resourceState';
import type { BuildQueueItem } from './types';

const QUEUE_URL = '/api/build/queue';

/** What the queue's events said while one read was on its way. */
interface QueueRead {
  replaced: boolean;
  items: Map<string, BuildQueueItem>;
}

/** The newest read, until it ends. */
let newest: QueueRead | null = null;

const isObject = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null;

/** Checks the id, which matches a build to its events, and what a surface slices, draws or counts: the title, the error, the
 *  status and the files. It does not look at `ad_number` or inside the files, where only an answer that the vessel does not
 *  send could be wrong. */
function isItem(value: unknown): value is BuildQueueItem {
  return isObject(value) && typeof value.id === 'string' && typeof value.title === 'string'
    && typeof value.status === 'string' && typeof value.error === 'string' && Array.isArray(value.file_footprint);
}

function isQueue(body: unknown): body is { items: BuildQueueItem[] } {
  return isObject(body) && Array.isArray(body.items) && body.items.every(isItem);
}

/** An event held the whole list. */
export function noteQueueList(): void {
  if (newest !== null) newest.replaced = true;
}

/** An event held one build. */
export function noteQueueItem(item: BuildQueueItem): void {
  newest?.items.set(item.id, item);
}

/** Reads the queue once. Null when the page keeps what it shows: a newer read was asked for, a whole list came by event
 *  meanwhile, or the queue could not be read. It never rejects. */
export async function readBuildQueue(): Promise<BuildQueueItem[] | null> {
  const read: QueueRead = { replaced: false, items: new Map() };
  newest = read;
  const listed = await readResource(QUEUE_URL, isQueue).then((body) => body.items, () => null);
  if (newest !== read) return null;
  newest = null;
  if (listed === null) console.warn('The build queue could not be read; the page keeps what it shows.');
  if (listed === null || read.replaced) return null;
  const ids = new Set(listed.map((item) => item.id));
  const added = [...read.items.values()].filter((item) => !ids.has(item.id));
  return [...listed.map((item) => read.items.get(item.id) ?? item), ...added];
}
