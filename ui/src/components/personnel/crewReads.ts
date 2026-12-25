/* BF-1132 (#2034 F330): one read of a Personnel view (a catalog, a roster, a list) through the resource model. It shows Loading
 * (except for `refresh`), then what the vessel sent, or the failure with Retry. A failed read has no data, so it never looks like
 * an empty list. */

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { idleResource, loadingResource, requestResource } from '../../utils/resourceState';
import type { ResourceState } from '../../utils/resourceState';

interface PanelRead<Data> {
  state: ResourceState<Data>;
  /** The read after a write, of the address shown now. What is shown stays until the answer: Loading would remove the list, and the
   *  focus in it, after every OK answer. A failure then replaces the list. */
  refresh: () => Promise<void>;
  /** Moves focus to `panel`, because Retry's own button goes, and reads again from Loading. */
  retry: (panel: HTMLElement | null) => void;
}

function pending<Data>(url: string): ResourceState<Data> {
  return loadingResource(idleResource<Data>(url), url);
}

/** Reads `url` when it is first shown and when it changes. One read at a time, the newest: a new one ends the one before.
 *  `validate` must be the same function on every render. */
export function usePanelRead<Data>(url: string, validate: (payload: unknown) => payload is Data): PanelRead<Data> {
  const [held, setHeld] = useState<ResourceState<Data>>(() => pending<Data>(url));
  const shownUrl = useRef(url);
  const reading = useRef<AbortController | null>(null);
  useLayoutEffect(() => { shownUrl.current = url; }, [url]);

  const refresh = useCallback(async (): Promise<void> => {
    reading.current?.abort();
    const controller = new AbortController();
    reading.current = controller;
    const identity = shownUrl.current;
    const next = await requestResource(identity, idleResource<Data>(identity), validate, () => false, controller.signal);
    if (next === null || controller.signal.aborted) return;
    setHeld(next);
  }, [validate]);

  const start = useCallback((): void => {
    setHeld(pending<Data>(shownUrl.current));
    void refresh();
  }, [refresh]);

  useEffect(() => {
    start();
    return () => { reading.current?.abort(); };
  }, [url, start]);

  const retry = useCallback((panel: HTMLElement | null): void => {
    if (panel !== null) {
      // Set here and not in the markup, so a panel whose Retry was never pressed takes no focus.
      panel.tabIndex = -1;
      panel.focus();
    }
    start();
  }, [start]);

  return {
    // A list read for another address is never shown under this one.
    state: held.identity === url ? held : pending<Data>(url),
    refresh,
    retry,
  };
}

export function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

export function isOptionalText(value: unknown): boolean {
  return value === undefined || value === null || typeof value === 'string';
}

export const ROSTER_URL = '/api/crew/roster';

interface RosterEntry {
  agent_id: string;
  callsign?: string | null;
  post?: string | null;
}

// The pickers show each of these.
function isRosterEntry(member: unknown): boolean {
  return isObject(member) && typeof member.agent_id === 'string' && isOptionalText(member.callsign) && isOptionalText(member.post);
}

export function isRosterPayload(payload: unknown): payload is { crew: RosterEntry[] } {
  return isObject(payload) && Array.isArray(payload.crew) && payload.crew.every(isRosterEntry);
}
