/* AD-1308 S3a: where the navigation band's items sit in the document, so a place that closes with no opener left can send
 * focus back to the band (S3a-D3). ShipNav.tsx sets the ids; the lookup reads the live document, never a stored element. */

import { CONVERSATIONS_LAUNCHER_ID } from '../../navigation/host';
import type { ShipDestinationId } from '../../navigation/shipDestinations';

/** Navigate: the disclosure that holds the other items below SHIP_NAV_WIDE_MIN. */
export const NAV_MORE_ID = 'hxi-nav-more';

/** `conversations` -> CONVERSATIONS_LAUNCHER_ID ('hxi-conversations'); every other id -> `hxi-nav-${id}`. */
export function navItemId(id: ShipDestinationId): string {
  return id === 'conversations' ? CONVERSATIONS_LAUNCHER_ID : `hxi-nav-${id}`;
}

/** S3a-D3: the item, else Navigate, else Conversations, else null; `null` asks for Conversations. Reads `doc` (default `document`) live. */
export function navFocusTarget(id: ShipDestinationId | null, doc: Document = document): HTMLElement | null {
  const wanted = id ?? 'conversations';
  for (const candidate of [navItemId(wanted), NAV_MORE_ID, CONVERSATIONS_LAUNCHER_ID]) {
    const element = doc.getElementById(candidate);
    if (element !== null) return element;
  }
  return null;
}
