/* AD-1378 (#1935) S2-H: how the Lessons tab prints what the vessel's records hold. Nothing here
 * rounds a figure up, describes it or judges it: a number is printed as given, a missing one as a dash. */

const DASH = '—';
const pad = (n: number): string => String(n).padStart(2, '0');

/** The local date, `YYYY-MM-DD`, of an ISO time. A bare `YYYY-MM-DD` is already a date and stays as it is;
 *  a string that is not a time is returned unchanged, so nothing the vessel said is dropped. */
export function localDate(iso: string | null | undefined): string {
  if (iso === null || iso === undefined || iso === '') return '';
  if (/^\d{4}-\d{2}-\d{2}$/.test(iso)) return iso;
  const when = new Date(iso);
  if (Number.isNaN(when.getTime())) return iso;
  return `${when.getFullYear()}-${pad(when.getMonth() + 1)}-${pad(when.getDate())}`;
}

export function todayLocalDate(now: Date = new Date()): string {
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

/** A figure exactly as the vessel gave it (a note count, a millisecond error); null or missing is a dash. */
export function figure(value: number | null | undefined): string {
  return typeof value === 'number' && Number.isFinite(value) ? String(value) : DASH;
}

/** Seconds with one decimal. */
export function formatSeconds(seconds: number | null | undefined): string {
  return typeof seconds === 'number' && Number.isFinite(seconds) ? `${seconds.toFixed(1)} s` : DASH;
}

/** Size in KB (1 KB = 1024 bytes), to the nearest whole KB. */
export function formatSize(bytes: number | null | undefined): string {
  return typeof bytes === 'number' && Number.isFinite(bytes) ? `${Math.round(bytes / 1024)} KB` : DASH;
}
