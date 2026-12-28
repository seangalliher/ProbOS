/* BF-1149 (#2034 F394): which moves the Work tab offers for a blocked or a failed work item. It follows the vessel's own
 * rule, `WorkTypeRegistry.validate_transition` (`src/probos/workforce.py`): a terminal status allows nothing, a type that
 * the vessel does not know allows everything, and any other move needs a transition. The vessel still decides each request. */
import type { WorkItemView, WorkTypeDefinitionView } from './types';

export interface WorkItemMoves {
  cancel: boolean;
  retry: boolean;
  /** What the card says when the list of types leaves no move. */
  note: string | null;
}

const FAILED_IS_FINAL = 'A failed item is final. To try again, create a new task.';
const NO_ACTION = 'Its work type allows no action here.';

/** `types` is `null` until the vessel's list was read. A blocked item then keeps Cancel, and a failed one offers nothing. */
export function workItemMoves(
  types: readonly WorkTypeDefinitionView[] | null, item: Pick<WorkItemView, 'work_type' | 'status'>,
): WorkItemMoves {
  const failed = item.status === 'failed';
  if (types === null) return { cancel: !failed, retry: false, note: null };
  const type = types.find(candidate => candidate.type_id === item.work_type);
  if (!type) return { cancel: true, retry: failed, note: null };
  const next: string[] = type.terminal_statuses.includes(item.status) ? [] : type.valid_transitions
    .filter(move => move.from_status === item.status)
    .map(move => move.to_status);
  const cancel = next.includes('cancelled');
  const retry = failed && next.includes('open');
  if (cancel || retry) return { cancel, retry, note: null };
  return { cancel, retry, note: failed && next.length === 0 ? FAILED_IS_FINAL : NO_ACTION };
}
