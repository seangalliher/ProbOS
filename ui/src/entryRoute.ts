export type EntryTarget = 'compact' | 'mobile' | 'desktop';

/** AD-708b, AD-1308 S3b (F15): the shell is named by a hash KEY, read as every hash reader reads it (URLSearchParams
 *  after one `#`), compared case-insensitively, whatever its value. A value never routes, so a crew id holding
 *  `compact` or `desktop` stays a crew id.
 *  Precedence: compact (Electron tray) > desktop (escape hatch) > device gate.
 *  A desktop OR narrow-desktop client (isPad=false, no hash) resolves to
 *  'desktop' — byte-identical to the pre-AD-708b render path. Never throws. */
export function resolveEntryTarget(hash: string, isPad: boolean): EntryTarget {
  const raw = hash ?? '';
  const keys = new Set<string>();
  for (const key of new URLSearchParams(raw.startsWith('#') ? raw.slice(1) : raw).keys()) keys.add(key.toLowerCase());
  if (keys.has('compact')) return 'compact';
  if (keys.has('desktop')) return 'desktop';
  return isPad ? 'mobile' : 'desktop';
}
