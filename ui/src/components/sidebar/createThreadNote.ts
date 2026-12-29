/* BF-1119, BF-1156 (#2034): the Captain's words for a creation that gave no thread. Only a refusal says the vessel turned
 * it down; after the other two the thread may exist. The New Chat modal creates a group, the sidebar's New chat a chat
 * with Yeo. */
import type { CreateThreadFailure } from './threadApi';

export function createThreadNote({ failure, status }: CreateThreadFailure, what: 'group' | 'chat'): string {
  if (failure === 'refused') return `The vessel refused to create the ${what} (${status}).`;
  if (failure === 'no_answer') return `Creating the ${what} got no answer from the vessel. The ${what} may still have been created.`;
  return `The vessel's answer about the new ${what} could not be read. The ${what} may have been created.`;
}
