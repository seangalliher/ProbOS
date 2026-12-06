/* AD-1308 S3b: tells an open Conversations list about a room created from any NewChatModal mount. The modal announces
 * the thread it created, whether it is still open or was cancelled meanwhile; the list listens while it is open.
 * A module-level channel with no stored value and no hook (indicatorInset.ts is the same shape). */
import type { AD791aChatThreadView } from '../../store/useStore';

const listeners = new Set<(thread: AD791aChatThreadView) => void>();

/** Loops over a copy, so a listener may unsubscribe itself or another during an announcement. */
export function announceThreadCreated(thread: AD791aChatThreadView): void {
  for (const l of [...listeners]) l(thread);
}

export function subscribeThreadCreated(listener: (thread: AD791aChatThreadView) => void): () => void {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}
