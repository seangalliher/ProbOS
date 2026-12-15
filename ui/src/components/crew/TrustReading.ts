import { NOT_REPORTED, reportedNumber } from './crewTruth';

/* AD-1312 S4 (S4-D7): trust is a number the ship reports, never a verdict. The ship sends a number whether or not trust was measured. */
export const TRUST_CAPTION = 'The ship sends a number whether or not trust was measured.';

export function trustText(value: unknown): string {
  const score = reportedNumber(value);
  if (score !== null) return `${Math.round(score * 100)}%`;
  return typeof value === 'string' && value !== '' ? value : NOT_REPORTED;
}
