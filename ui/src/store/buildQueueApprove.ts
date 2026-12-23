/* BF-937 (#1678): the Approve control of a build in review asks the vessel to merge it. Since BF-897 the vessel never
 * merges a build locally (a build is delivered through GitHub, AD-1336), so what the Captain needs from the click is the
 * vessel's answer, in the vessel's words: not merged, and where the candidate branch is kept.
 * BF-1122 (#2034 F39): Reject shows the vessel's answer too, an error answer to either is no longer called "no answer",
 * and both requests carry the page's crew-scope token (`sendWrite`). */

import { sendWrite, unconfirmedNote } from '../components/bridge/bridgeWrites';

export const QUEUE_APPROVE_URL = '/api/build/queue/approve';
const QUEUE_REJECT_URL = '/api/build/queue/reject';

/** Shown when the vessel gave no readable answer: the click is not lost, and nothing is claimed about the build. */
export const QUEUE_APPROVE_NO_ANSWER = 'Approve request failed: no answer from the vessel. Nothing was merged.';

/** The answer body's `message`, or `null` when it has none. */
function vesselMessage(body: unknown): string | null {
  if (typeof body === 'object' && body !== null) {
    const message = (body as { message?: unknown }).message;
    if (typeof message === 'string' && message.trim() !== '') return message;
  }
  return null;
}

/** The line to show for the vessel's answer body: its `message`, or the fixed no-answer line when it sent none. */
export function queueApproveMessage(body: unknown): string {
  return vesselMessage(body) ?? QUEUE_APPROVE_NO_ANSWER;
}

const postBuildId = (url: string, buildId: string) => sendWrite(url, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ build_id: buildId }),
});

/** Ask the vessel to approve the build in review `buildId`; resolves to the line to show the Captain, and never rejects. */
export async function approveQueuedBuild(buildId: string): Promise<string> {
  const answer = await postBuildId(QUEUE_APPROVE_URL, buildId);
  if (!answer.ok) return unconfirmedNote(answer, 'Approve', 'Nothing was merged.');
  return queueApproveMessage(answer.body);
}

/** Ask the vessel to reject the build in review `buildId`; resolves to the line to show the Captain, and never rejects.
 *  The route answers 200 with a `message` whether or not it rejected the build (`routers/build.py:258-270`). It emits the
 *  queue's snapshot after the rejection, so an error can follow a build that was rejected. */
export async function rejectQueuedBuild(buildId: string): Promise<string> {
  const answer = await postBuildId(QUEUE_REJECT_URL, buildId);
  if (!answer.ok) return unconfirmedNote(answer, 'Reject', 'The build may still have been rejected.');
  return vesselMessage(answer.body) ?? "The vessel's answer to Reject could not be read.";
}
