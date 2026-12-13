/**
 * BF-1054 (#2138): holds deep links that arrive before the app is ready (D3 of
 * `prompts/bf-1054-tray-host-routes.md`). macOS can deliver `open-url` before
 * `app.whenReady()`, when no window can be built. Links delivered before
 * `open()` wait in arrival order; `open()` hands them over once, in that
 * order; after it, each link is handed over at once. Pure: no Electron
 * dependency.
 */

export interface DeepLinkInbox {
  deliver(raw: string): void;
  open(): void;
}

export function createDeepLinkInbox(handle: (raw: string) => void): DeepLinkInbox {
  let pending: string[] | null = [];
  return {
    deliver(raw: string): void {
      if (pending === null) {
        handle(raw);
        return;
      }
      pending.push(raw);
    },
    open(): void {
      if (pending === null) return;
      const queued = pending;
      pending = null;
      for (const raw of queued) handle(raw);
    },
  };
}
