/* BF-1109 (#2034 F266): the Captain's words for a Ward Room write the server refused. BF-812's rule: a 4xx is the
 * server refusing the request. A refusal by the route's crew-scope check (BF-1102) says what to do; any other 4xx
 * keeps BF-812's text. */
import { useStore } from '../../store/useStore';
import type { ChatAttachment } from '../../store/types';
import { NO_ANSWER, crewScopeRefusal, errorAnswerLine, readJson } from '../../utils/crewScopeFetch';

/** The notice for a 4xx answer, from its status and its parsed body (`null` when the body was not read). */
export function refusalNotice(status: number, body: unknown): string {
  return crewScopeRefusal(status, body) ?? `The server refused this request (${status}). Nothing was sent.`;
}

/** BF-1143 (#2034 F279): what became of a Ward Room write: `null` when the vessel took it (a 2xx answer), else the line that
 *  says it did not, or may not have. Of the 4xx answers only a 401 or 403 body is read. It never rejects. */
export async function postOutcome(send: () => Promise<Response>): Promise<string | null> {
  let response: Response;
  try {
    response = await send();
  } catch {
    return NO_ANSWER;
  }
  const { ok, status } = response;
  if (ok) return null;
  if (status >= 400 && status < 500) {
    return refusalNotice(status, [401, 403].includes(status) ? await readJson(response) : null);
  }
  return errorAnswerLine(status, await readJson(response));
}

/* BF-1143: the Ward Room's `composerDrafts` keys: a thread's composer, the reply box of one post, a channel's new thread. */
export const threadDraft = (threadId: string): string => `wardroom:${threadId}`;
export const replyDraft = (threadId: string, postId: string): string => `wardroom:${threadId}:${postId}`;
export const newThreadDraft = (channelId: string): string => `wardroom-new:${channelId}`;

interface Unsent {
  title?: string;
  text: string;
  attachments?: ChatAttachment[];
}

/** BF-1143: a new line goes under the one that is already there, which can hold words or an answer that are nowhere else. */
export const lineUnder = (current: string | null, line: string): string => (current ? `${current}\n${line}` : line);

/** BF-1143: gives back what the vessel did not take (BF-1138's rule). It goes into its own composer when that has no words;
 *  otherwise the line repeats it, and what he typed since is left alone. A line that is already there stays above it. */
export function handBack(owner: string, { title = '', text, attachments = [] }: Unsent, line: string): void {
  useStore.getState().updateComposerDraft(owner, (draft) => {
    if (draft.text || draft.title) {
      const words = [title, text].filter(Boolean).join('\n');
      const files = attachments.map((file) => file.filename || file.attachment_id.slice(0, 12)).join(', ');
      const repeated = `${line} You said: "${words}"${files ? ` (with ${files})` : ''}`;
      return { ...draft, error: lineUnder(draft.error, repeated) };
    }
    return {
      ...draft,
      title,
      text,
      attachments: [...attachments, ...draft.attachments],
      error: lineUnder(draft.error, line),
    };
  });
}
