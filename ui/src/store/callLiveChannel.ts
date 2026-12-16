/** BF-1027 (#1961, review round 1): the started/ended notice of a call, between the tabs and windows of one
 *  browser profile at one address.
 *
 *  A tab knows a thread's call is live only from its own copy of the thread (`metadata.meeting_active`), and
 *  only the tab that pressed Start or End updates its copy (the PATCH answer); no server event carries the flag.
 *  So a tab open before the call started never joined the player election (`audio/callSpeaker.ts`) and spoke
 *  the call in its ordinary voice. `setMeetingActive` posts the server's answer here; one listener per document
 *  (`callLiveSync.ts`) merges it into that tab's copy.
 *
 *  A NOTIFIER only: the Web Lock still elects the player, so there is no lease, heartbeat or tie-break here.
 *  The HTML standard never delivers a message to the object that posted it, and this module keeps ONE object per
 *  document for both directions, so a tab never hears its own notice. Without BroadcastChannel nothing is sent.
 *  Deliberately IMPORTLESS, like `callSpeaker`: the global vitest setup resets it. */

export interface CallLiveNotice {
  threadId: string;
  live: boolean;
}

/** The part of BroadcastChannel this module uses (a fake stands in for it in Vitest). */
export interface CallLiveChannelPort {
  postMessage(message: unknown): void;
  addEventListener(type: 'message', listener: (event: MessageEvent) => void): void;
  close(): void;
}

export interface CallLiveChannel {
  /** Tell the other tabs. A no-op without BroadcastChannel. */
  publish(notice: CallLiveNotice): void;
  /** Hear the other tabs' notices; returns the unsubscribe. */
  subscribe(listener: (notice: CallLiveNotice) => void): () => void;
  /** Close the channel and forget every listener (the test reset). */
  close(): void;
}

export const CALL_LIVE_CHANNEL_NAME = 'probos-call-live';
export const CALL_LIVE_KIND = 'probos-call-live/1';

/** A notice from another tab, or null for anything else: a message is input from another document. */
export function parseCallLiveNotice(data: unknown): CallLiveNotice | null {
  if (typeof data !== 'object' || data === null) return null;
  const message = data as Record<string, unknown>;
  if (message.kind !== CALL_LIVE_KIND) return null;
  if (typeof message.threadId !== 'string' || message.threadId === '') return null;
  if (typeof message.live !== 'boolean') return null;
  return { threadId: message.threadId, live: message.live };
}

export function createCallLiveChannel(open: ((name: string) => CallLiveChannelPort) | null): CallLiveChannel {
  let opener = open;
  let port: CallLiveChannelPort | null = null;
  const listeners = new Set<(notice: CallLiveNotice) => void>();
  const ensure = (): CallLiveChannelPort | null => {
    if (port !== null || opener === null) return port;
    try {
      port = opener(CALL_LIVE_CHANNEL_NAME);
    } catch (error) {
      // Log-and-degrade: without the channel every tab behaves as before.
      console.warn('BF-1027: the call-live channel could not open; other tabs will not hear a call start', error);
      opener = null;
      return null;
    }
    port.addEventListener('message', (event) => {
      const notice = parseCallLiveNotice(event.data);
      if (notice === null) return;
      for (const listener of [...listeners]) listener(notice);
    });
    return port;
  };
  return {
    publish(notice: CallLiveNotice): void {
      ensure()?.postMessage({ kind: CALL_LIVE_KIND, threadId: notice.threadId, live: notice.live });
    },
    subscribe(listener: (notice: CallLiveNotice) => void): () => void {
      ensure();
      listeners.add(listener);
      return () => { listeners.delete(listener); };
    },
    close(): void {
      listeners.clear();
      port?.close();
      port = null;
      opener = null;
    },
  };
}

let shared: CallLiveChannel | null = null;

/** ONE channel per document, opened on first use. */
export function callLiveChannel(): CallLiveChannel {
  if (shared === null) {
    const Channel = (globalThis as { BroadcastChannel?: new (name: string) => CallLiveChannelPort }).BroadcastChannel;
    shared = createCallLiveChannel(typeof Channel === 'function' ? (name) => new Channel(name) : null);
  }
  return shared;
}

/** Test seam, called from the global vitest setup: closes this document's channel and forgets it, so the next
 *  `callLiveChannel()` reads BroadcastChannel again. */
export function resetCallLiveChannelForTests(): void {
  const previous = shared;
  shared = null;
  previous?.close();
}
