/**
 * BF-1011 (#1898) — transformers.js STT load status, as an external store.
 *
 * Holds the model the in-browser Whisper worker is loading or has loaded,
 * its aggregated download fraction, or the reason it failed. State only:
 * this module imports nothing from ``./transformersStt`` so the dependency
 * runs one way, and UI consumers can import it without importing the STT
 * module (and without disturbing tests that mock that module).
 *
 * Single-writer rule: ``transformersStt.ts`` is the only production caller of
 * ``setTransformersSttStatus``. Everything else reads through
 * ``getTransformersSttStatus`` / ``onTransformersSttStatus``, which fit
 * React's ``useSyncExternalStore``.
 */

export type TransformersSttFailure = 'load-failed' | 'worker-failed' | 'invalid-model' | 'inference-failed';

/** BF-1029 slice 3 (#1964): why the model could not transcribe, from a fixed set (``./sttErrorClass``); never the error's text. */
export type TransformersSttErrorClass = 'out-of-memory' | 'unsupported-op' | 'native-exception' | 'backend-error' | 'unknown';

/** BF-1029 (#1964): why a model loads without the vessel naming it. ``default``: the vessel could not be
 *  reached and this browser remembers no model, so DEFAULT_MODEL; ``remembered``: the last model the vessel named. */
export type TransformersSttFallback = 'default' | 'remembered';

export type TransformersSttStatus =
  /** No worker this page (initial, terminated, reset). */
  | { readonly state: 'idle' }
  /** Worker created; the configured model is not known yet. */
  | { readonly state: 'resolving' }
  /** ``fraction`` is null until a tracked sized file (one with a known total) has reported. BF-1029: ``bytes``
   *  (the sized files' total) is present exactly when ``fraction`` is not null; ``fallback`` only when set. */
  | {
    readonly state: 'loading'; readonly model: string; readonly fraction: number | null;
    readonly bytes?: number; readonly fallback?: TransformersSttFallback;
  }
  /** Model named by the worker's own ready event. */
  | { readonly state: 'ready'; readonly model: string; readonly fallback?: TransformersSttFallback }
  /** BF-1029 S3: ``errorClass`` only with ``inference-failed``, and only when the worker named a class of the fixed set. */
  | {
    readonly state: 'error'; readonly model: string | null; readonly failure: TransformersSttFailure;
    readonly errorClass?: TransformersSttErrorClass;
  };

export const IDLE: TransformersSttStatus = Object.freeze({ state: 'idle' as const });

interface StatusFields {
  state: string;
  model?: string | null;
  fraction?: number | null;
  failure?: string;
  bytes?: number;
  fallback?: string;
  errorClass?: string;
}

let _status: TransformersSttStatus = IDLE;
const _listeners = new Set<() => void>();

function _sameStatus(a: StatusFields, b: StatusFields): boolean {
  return a.state === b.state && a.model === b.model && a.fraction === b.fraction && a.failure === b.failure &&
    a.bytes === b.bytes && a.fallback === b.fallback && a.errorClass === b.errorClass;
}

/** Stable snapshot: the same object until a field changes. */
export function getTransformersSttStatus(): TransformersSttStatus {
  return _status;
}

/** Subscribe to status changes. Returns unsubscribe. */
export function onTransformersSttStatus(listener: () => void): () => void {
  _listeners.add(listener);
  return () => {
    _listeners.delete(listener);
  };
}

/** Writer for ``transformersStt.ts`` only. Freezes ``next``; notifies only on a real change. */
export function setTransformersSttStatus(next: TransformersSttStatus): void {
  if (_sameStatus(_status, next)) return;
  _status = Object.freeze(next);
  for (const listener of [..._listeners]) {
    try {
      listener();
    } catch {
      // Tier-2.
    }
  }
}

/** Test seam: back to idle. */
export function _resetTransformersSttStatus(): void {
  setTransformersSttStatus(IDLE);
}
