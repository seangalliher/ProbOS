/* BF-1149 (#2034 F394): the vessel's work types for cases that need them. The six built-in ones are copied from
 * `BUILTIN_WORK_TYPES` (`src/probos/workforce.py:169-302`): the id, the terminal statuses and the transitions. The other
 * fields are placeholders, `requires_assignment` too, because the Work tab does not read them. */
import type { WorkTypeDefinitionView } from '../../store/types';

/** `terminal` and `moves` are separated by blanks; a move is `from>to`. */
export function workType(type_id: string, terminal: string, moves: string): WorkTypeDefinitionView {
  return {
    type_id, display_name: type_id, description: '', initial_status: 'open', terminal_statuses: terminal.split(' '),
    valid_transitions: moves.split(' ').map((move) => {
      const [from_status, to_status] = move.split('>');
      return { from_status, to_status, requires_assignment: false };
    }),
    supports_children: false, verification_required: false, default_priority: 3,
  };
}

export const BUILTIN_TYPES: readonly WorkTypeDefinitionView[] = [
  workType('card', 'done cancelled', 'draft>open draft>done draft>cancelled open>done open>cancelled'),
  workType('task', 'done failed cancelled', 'open>in_progress open>cancelled open>blocked in_progress>done '
    + 'in_progress>failed in_progress>cancelled in_progress>blocked blocked>in_progress blocked>cancelled'),
  workType('work_order', 'done failed cancelled', 'draft>open draft>cancelled open>scheduled open>cancelled open>blocked '
    + 'scheduled>in_progress scheduled>cancelled scheduled>blocked in_progress>review in_progress>failed '
    + 'in_progress>cancelled in_progress>blocked review>done review>in_progress review>failed blocked>in_progress '
    + 'blocked>cancelled'),
  workType('duty', 'done failed', 'scheduled>in_progress scheduled>blocked in_progress>done in_progress>failed '
    + 'in_progress>blocked blocked>in_progress blocked>cancelled'),
  workType('incident', 'done failed', 'open>in_progress open>blocked in_progress>review in_progress>failed '
    + 'in_progress>blocked review>done review>in_progress review>failed blocked>in_progress blocked>cancelled'),
  workType('crew_session', 'done failed', 'draft>open open>in_progress open>blocked open>failed in_progress>review '
    + 'in_progress>blocked in_progress>failed review>done review>blocked review>failed blocked>open blocked>in_progress '
    + 'blocked>review blocked>failed'),
];

/** A type from the configuration that allows both moves out of `failed`. */
export const FIELD_REPAIR = workType('field_repair', 'done cancelled',
  'open>in_progress in_progress>failed in_progress>blocked blocked>cancelled failed>open failed>cancelled');

/** The vessel's answer to `GET /api/work-types`. */
export const typesAnswer = (types: readonly WorkTypeDefinitionView[]) => (): Response => Response.json({ work_types: types });
