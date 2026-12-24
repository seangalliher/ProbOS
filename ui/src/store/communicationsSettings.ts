/* BF-1123 (#2034 F39): the two minimum-rank settings of the Communications station: their labels and ranks, the two
 * requests, and the text for a read or a change that failed. `useStore` holds the state, because the station unmounts when
 * its section collapses and a change can still be running then. */
import { sendWrite, unconfirmedNote } from '../components/bridge/bridgeWrites';
import { crewScopeRefusal } from '../utils/crewScopeFetch';

export interface CommunicationsSettings {
  dm_min_rank: string;
  recreation_min_rank: string;
}

export type RankSetting = keyof CommunicationsSettings;

/** One setting's change. `asked` is the rank chosen last while a change runs (`null`: none runs); `note` is why the last
 *  change was not confirmed. */
export interface RankChange {
  asked: string | null;
  note: string | null;
}

export const NO_RANK_CHANGES: Record<RankSetting, RankChange> = {
  dm_min_rank: { asked: null, note: null },
  recreation_min_rank: { asked: null, note: null },
};

export const RANK_SETTING_LABELS: Record<RankSetting, string> = {
  dm_min_rank: 'Minimum rank to DM:',
  recreation_min_rank: 'Minimum rank to play:',
};

export const RANK_OPTIONS: ReadonlyArray<readonly [value: string, label: string]> = [
  ['ensign', 'Ensign (all crew)'],
  ['lieutenant', 'Lieutenant'],
  ['commander', 'Commander'],
  ['senior', 'Senior'],
];

/** What `sendWrite` resolves to. It sends a read as well as a write: one request, and it never rejects. */
export type VesselAnswer = Awaited<ReturnType<typeof sendWrite>>;

const SETTINGS_URL = '/api/system/communications/settings';

/** Both settings from an answer's body, or `null` when it does not carry them. */
function reportedSettings(body: unknown): CommunicationsSettings | null {
  const { dm_min_rank, recreation_min_rank } = (body ?? {}) as Partial<Record<RankSetting, unknown>>;
  if (typeof dm_min_rank !== 'string' || typeof recreation_min_rank !== 'string') return null;
  return { dm_min_rank, recreation_min_rank };
}

/** The text for a read, named `name`, that got no answer or an error answer. The crew-scope words end with a sentence
 *  about a write, which a read leaves out. */
export function failedReadNote(answer: VesselAnswer, name: string): string {
  if (answer.status === null) return `No answer from the vessel to ${name}.`;
  const refusal = crewScopeRefusal(answer.status, answer.body);
  if (refusal) return refusal.replace(' Nothing was sent.', '');
  return `The vessel answered ${name} with an error (${answer.status}).`;
}

/** Reads both settings. A string is the text for a read that failed. */
export async function readCommunicationsSettings(): Promise<CommunicationsSettings | string> {
  const answer = await sendWrite(SETTINGS_URL, {});
  const settings = answer.ok ? reportedSettings(answer.body) : null;
  if (settings) return settings;
  const why = answer.ok
    ? "The vessel's answer to the read of the minimum ranks could not be read."
    : failedReadNote(answer, 'the read of the minimum ranks');
  return `${why} The ranks shown here may not be the vessel's.`;
}

/** Asks the vessel to set `setting` to `rank` (`routers/system.py:474-488`). `null`: its answer carries both settings, this
 *  one as asked. A string is the text to show. An answer can be lost after the change was made, so the HXI's own words
 *  say "refused" only for a crew-scope refusal; a reason the vessel gives is quoted as it came. */
export async function sendRankChange(setting: RankSetting, rank: string): Promise<string | null> {
  const answer = await sendWrite(SETTINGS_URL, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ [setting]: rank }),
  });
  const chosen = RANK_OPTIONS.find(([value]) => value === rank)?.[1] ?? rank;
  const name = `"${RANK_SETTING_LABELS[setting]} ${chosen}"`;
  if (!answer.ok) return unconfirmedNote(answer, name, 'The change may still have been made.');
  return reportedSettings(answer.body)?.[setting] === rank ? null : `The vessel's answer does not confirm ${name}.`;
}
