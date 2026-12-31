/**
 * AD-742c-6 — Camera multiplexer Zustand slice.
 *
 * Sibling of ``useCameraStore`` (NOT a merger — different endpoints,
 * different lifecycles; SRP wins). Owns the per-agent → device_id map
 * (persisted backend-side via ``ProfileStore``) AND the browser-side
 * enumeration of available ``MediaDeviceInfo`` entries.
 *
 * Endpoints (frozen — shipped Wave 176 by AD-742c):
 *   GET  /api/perception/cameras                     → {bindings}
 *   POST /api/perception/cameras/binding {agent_id, device_id}
 */
import { create } from 'zustand';

interface CameraMultiplexerState {
  /** Persisted per-agent → device_id bindings, mirrored from backend. A member without a camera has an empty id. */
  bindings: Record<string, string>;
  /** Browser-enumerated video devices. */
  devices: MediaDeviceInfo[];
  /** True once the bindings were read in this page load. A failed read does not set it (BF-1154). */
  loaded: boolean;
  /** BF-1154: read the bindings (HTTP). False when they could not be read; what was known then stays. Never rejects. */
  readBindings: (signal?: AbortSignal) => Promise<boolean>;
  /** Refresh both bindings (HTTP) and devices (browser enumeration). */
  refresh: () => Promise<void>;
  /** Persist a binding; once the vessel confirms it, mirror it into local state. An empty id takes the camera off (BF-1183: the member stays). */
  bindAgent: (agentId: string, deviceId: string) => Promise<void>;
  /** Convenience: clear a binding (POST empty device_id). */
  clearAgent: (agentId: string) => Promise<void>;
}

/** BF-1154: counts each change of `bindings` by a read or by a saved binding, so a read can tell that its answer is old. */
let _changes = 0;

export const useCameraMultiplexerStore = create<CameraMultiplexerState>((set, get) => ({
  bindings: {},
  devices: [],
  loaded: false,
  readBindings: async (signal) => {
    const before = _changes;
    const next: Record<string, string> = {};
    try {
      const resp = await fetch('/api/perception/cameras', { signal });
      if (!resp.ok) return false;
      const raw = (await resp.json())?.bindings;
      if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return false;
      for (const [aid, dev] of Object.entries(raw)) {
        if (typeof dev === 'string') next[aid] = dev;
      }
    } catch {
      return false; // no answer, or one that is not JSON
    }
    if (before !== _changes) return get().readBindings(signal);
    _changes += 1; // an older read that is on its way does not replace this one
    set({ bindings: next, loaded: true });
    return true;
  },
  refresh: async () => {
    const [, devicesResult] = await Promise.allSettled([
      get().readBindings(),
      (async (): Promise<MediaDeviceInfo[]> => {
        const md = (globalThis as any).navigator?.mediaDevices;
        if (!md || typeof md.enumerateDevices !== 'function') return [];
        const all = await md.enumerateDevices();
        return all.filter((d: MediaDeviceInfo) => d.kind === 'videoinput');
      })(),
    ]);
    const devices = devicesResult.status === 'fulfilled' ? devicesResult.value : [];
    set({ devices });
  },
  bindAgent: async (agentId, deviceId) => {
    try {
      const resp = await fetch('/api/perception/cameras/binding', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ agent_id: agentId, device_id: deviceId }),
      });
      if (!resp.ok) return;
      const json = await resp.json().catch(() => ({}));
      if (json?.ok) {
        _changes += 1; // a read that is on its way may hold the binding from before
        set((state) => ({ bindings: { ...state.bindings, [agentId]: deviceId } }));
      }
    } catch {
      // Tier-2: transient network failure — local state unchanged so
      // the operator's next dropdown change retries the round-trip.
    }
  },
  clearAgent: async (agentId) => {
    await get().bindAgent(agentId, '');
  },
}));
