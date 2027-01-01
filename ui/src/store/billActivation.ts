/* BF-1211 (#2034 F504): what SET CONDITION gives back: the id of the vessel's new instance, or the text that the bill's card
 * shows. Only the id is checked, so only the id is given. */
import { unconfirmedNote } from '../components/bridge/bridgeWrites';
import type { BillInstanceView } from './types';

export type BillActivation = { instance: Pick<BillInstanceView, 'id'>; note: null } | { instance: null; note: string };

/** For a request that could not be built. */
export const BILL_NOT_SENT: BillActivation = {
  instance: null, note: 'The HXI could not send SET CONDITION. Nothing was activated.',
};

const UNCERTAIN = 'The bill may still have been activated.';

/** The route sends these with its reason in `error`, before it activates and stores the instance (`src/probos/routers/bills.py:165-178`).
 *  Its 500 is not one of them: the vessel stores the instance before it sends its events (`src/probos/sop/runtime.py:173-195`). */
const REFUSALS = [400, 404, 503];

export function billActivation(answer: Parameters<typeof unconfirmedNote>[0]): BillActivation {
  const body = (answer.body ?? {}) as Record<string, unknown>;
  if (answer.ok) {
    if (typeof body.id === 'string') return { instance: { id: body.id }, note: null };
    return { instance: null, note: `The vessel's answer to SET CONDITION could not be read. ${UNCERTAIN}` };
  }
  if (REFUSALS.includes(answer.status ?? 0) && typeof body.error === 'string' && body.error) {
    return { instance: null, note: `The vessel did not activate this bill: ${body.error}` };
  }
  return { instance: null, note: unconfirmedNote(answer, 'SET CONDITION', UNCERTAIN) };
}
