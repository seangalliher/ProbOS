/* AD-1308 S3c (S3-D7, S2-D12): versioned presentation state, one key per consumer: `probos.<surface>.<name>.v<N>`.
 * A read never throws and returns a valid value; a write never throws and stores only a valid value.
 * A storage error counts as "absent" on a read and "not written" on a write, and is not logged: losing a layout
 * preference leaves the in-memory value and no user data (S3c-D2). */

export interface PresentationSpec<T> {
  readonly key: string;
  /** Read when `key` holds no valid value (and copied to `key`); written beside `key` while the expand phase lasts. */
  readonly legacyKey?: string;
  /** The normalised value, or null when `raw` is not valid. */
  readonly validate: (raw: unknown) => T | null;
  readonly fallback: T;
}

export interface RoomSize { readonly w: number; readonly h: number }

function within(value: unknown, min: number, max: number): value is number {
  return typeof value === 'number' && Number.isFinite(value) && value >= min && value <= max;
}

/** Finite numbers, 280 <= w <= 7680 and 200 <= h <= 4320 (S3-D7); returns a new { w, h } with no other field. */
export function validRoomSize(raw: unknown): RoomSize | null {
  if (typeof raw !== 'object' || raw === null || Array.isArray(raw)) return null;
  const { w, h } = raw as { w?: unknown; h?: unknown };
  return within(w, 280, 7680) && within(h, 200, 4320) ? { w, h } : null;
}

/** The crew member's quarters. The legacy key is still read and written, so an older build keeps the size. */
export const ROOM_SIZE: PresentationSpec<RoomSize> = {
  key: 'probos.room.size.v1',
  legacyKey: 'hxi_profile_panel_size',
  validate: validRoomSize,
  fallback: { w: 420, h: 580 },
};

/** AD-1308 S3e (S3e-D10): whether the Bridge is pinned. A boolean only. */
export const BRIDGE_PINNED: PresentationSpec<boolean> = {
  key: 'probos.bridge.pinned.v1',
  validate: (raw) => (raw === true || raw === false ? raw : null),
  fallback: false,
};

/** Every spec; `resetPresentation` clears exactly these (AD-1312 S3-D12). */
export const PRESENTATION_KEYS: readonly PresentationSpec<unknown>[] = [ROOM_SIZE, BRIDGE_PINNED];

function resolveStorage(storage: Storage | null | undefined): Storage | null {
  if (storage !== undefined) return storage;
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

function readValid<T>(storage: Storage, key: string, validate: PresentationSpec<T>['validate']): T | null {
  try {
    const text = storage.getItem(key);
    return text === null ? null : validate(JSON.parse(text));
  } catch {
    return null;
  }
}

/** A valid value under `key` wins; else a valid legacy value is returned and copied to `key`; else the fallback.
 * A read never changes the legacy item. */
export function readPresentation<T>(spec: PresentationSpec<T>, storage?: Storage | null): T {
  const store = resolveStorage(storage);
  if (store === null) return spec.fallback;
  const own = readValid(store, spec.key, spec.validate);
  if (own !== null) return own;
  const legacy = spec.legacyKey === undefined ? null : readValid(store, spec.legacyKey, spec.validate);
  if (legacy === null) return spec.fallback;
  try {
    store.setItem(spec.key, JSON.stringify(legacy));
  } catch {
    // The legacy value is still the answer when the copy cannot be stored.
  }
  return legacy;
}

/** Validates first and stores only a valid value: `key`, then `legacyKey`, as identical JSON.
 * True only when every write succeeded. */
export function writePresentation<T>(spec: PresentationSpec<T>, value: T, storage?: Storage | null): boolean {
  const store = resolveStorage(storage);
  if (store === null) return false;
  try {
    const valid = spec.validate(value);
    if (valid === null) return false;
    const json = JSON.stringify(valid);
    store.setItem(spec.key, json);
    if (spec.legacyKey !== undefined) store.setItem(spec.legacyKey, json);
    return true;
  } catch {
    return false;
  }
}

const resetListeners = new Set<() => void>();

/** AD-1312 S3 (S3-D12, F81): told after every reset, so a consumer can drop its in-memory copy. Returns the unsubscribe. */
export function onPresentationReset(listener: () => void): () => void {
  resetListeners.add(listener);
  return () => { resetListeners.delete(listener); };
}

/** Removes each listed spec's key and legacy key that holds a value: never a prefix scan, never another key. Never throws.
 * Returns how many items it removed, then tells every listener (a listener's failure does not stop the next). */
export function resetPresentation(storage?: Storage | null): number {
  const store = resolveStorage(storage);
  let removed = 0;
  if (store !== null) {
    for (const spec of PRESENTATION_KEYS) {
      for (const key of [spec.key, spec.legacyKey]) {
        if (key === undefined) continue;
        try {
          if (store.getItem(key) === null) continue;
          store.removeItem(key);
          removed += 1;
        } catch {
          // A storage error leaves that item; the reset goes on (S3c-D2).
        }
      }
    }
  }
  for (const listener of [...resetListeners]) {
    try {
      listener();
    } catch {
      // One listener's failure does not stop the others.
    }
  }
  return removed;
}
