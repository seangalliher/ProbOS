/* BF-1128 (#2034 F299): the writes of Personnel's Standing Orders and Skill records panels, and since BF-1132 (F329) the Role
 * picker's Apply and the Skill Library's Retire. They are held here, outside the
 * panels, by the row they are for: a write keeps its pending state and its words while the panel shows another crew member or
 * is unmounted, and they show only at that row. `run` sends through `sendWrite`, so a write carries the page's crew-scope
 * token when the page has one. */

import { useEffect, useSyncExternalStore } from 'react';
import { NotificationWrites, unconfirmedNote } from '../bridge/bridgeWrites';

/** One write. `key` is its row and `name` its control; `what` and `done` are the words for what it asks ("directive",
 *  "approved"). */
interface CrewWrite {
  key: string;
  url: string;
  method: 'POST' | 'PATCH' | 'DELETE';
  json?: unknown;
  name: string;
  what: string;
  done: string;
  /** Does the body of an OK answer say that it was done? */
  says: (body: Record<string, unknown>) => boolean;
  /** Called with that body when it does. */
  whenDone?: (body: Record<string, unknown>) => void;
}

export class CrewWrites extends NotificationWrites {
  private readonly readers = new Set<() => Promise<void>>();

  /** Calls `read` after each OK answer, until the returned function is called. */
  readonly addReader = (read: () => Promise<void>): (() => void) => {
    this.readers.add(read);
    return () => { this.readers.delete(read); };
  };

  /** Sends `write` and resolves when its answer is noted. A handler can fail after it stored the change
   *  (`src/probos/routers/crew.py`), so an answer that is not OK reads "did not confirm". */
  async send(write: CrewWrite): Promise<void> {
    const init: RequestInit = { method: write.method };
    if (write.json !== undefined) {
      init.headers = { 'Content-Type': 'application/json' };
      init.body = JSON.stringify(write.json);
    }
    await this.run(write.key, write.url, init, (answer) => {
      if (!answer.ok) return unconfirmedNote(answer, write.name, `The ${write.what} may still have been ${write.done}.`);
      this.readers.forEach((read) => { void read(); });
      const { body } = answer;
      if (typeof body === 'object' && body !== null && write.says(body as Record<string, unknown>)) {
        write.whenDone?.(body as Record<string, unknown>);
        return null;
      }
      return `The vessel's answer does not say that the ${write.what} was ${write.done}.`;
    });
  }
}

/** Standing Orders: by directive id, and `issue/<crew member>` for a new order. */
export const directiveWrites = new CrewWrites();
/** Skill records: by crew member and skill, and `acquire/<crew member>` for a new skill. */
export const skillWrites = new CrewWrites();
/** The Role picker's Apply: by crew member and role. */
export const roleWrites = new CrewWrites();
/** The Skill Library's Retire: by skill id. */
export const definitionWrites = new CrewWrites();

/** Renders the component again when one of `writes` changes. While it is mounted, each OK answer calls `read`, when given. */
export function useCrewWrites(writes: CrewWrites, read?: () => Promise<void>): void {
  useSyncExternalStore(writes.subscribe, writes.snapshot);
  useEffect(() => (read ? writes.addReader(read) : undefined), [writes, read]);
}
