// BF-1023 (#1956): whether a call opened now continues a recent conversation, in which case ProfileChatTab
// sends no AD-1062 call-open greeting. Kept out of ProfileChatTab (the profileTranscript.ts precedent) so it is
// tested without mounting the component.
import type { AgentProfileMessage } from '../../store/types';

/** A call opened less than this long from the thread's latest Captain or agent message opens without a greeting. */
export const CALL_GREETING_RECENT_MS = 30 * 60 * 1000;

/** True when the latest Captain or agent message in ``messages`` lies less than ``CALL_GREETING_RECENT_MS``
 *  from ``nowMs``, before or after it (a browser clock behind the server's). Timestamps are UNIX seconds
 *  (``profileTranscript.ts``). System rows, and timestamps that are not finite or not positive, are skipped.
 *  With no such message, or no transcript, it is false and the call greets. */
export function hasRecentExchange(
  messages: readonly AgentProfileMessage[] | undefined,
  nowMs: number,
): boolean {
  if (!messages) return false;
  let latestSec = 0;
  for (const message of messages) {
    if (message.role !== 'user' && message.role !== 'agent') continue;
    if (Number.isFinite(message.timestamp) && message.timestamp > latestSec) latestSec = message.timestamp;
  }
  return latestSec > 0 && Math.abs(nowMs - latestSec * 1000) < CALL_GREETING_RECENT_MS;
}
