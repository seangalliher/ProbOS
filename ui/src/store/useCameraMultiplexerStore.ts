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

/** BF-1192: one change of a member's camera. `note` is set when the vessel did not confirm it. */
interface CameraChange { note: string | null }

interface CameraMultiplexerState {
  /** Persisted per-agent → device_id bindings, mirrored from backend. A member without a camera has an empty id. */
  bindings: Record<string, string>;
  /** BF-1192 (#2034 F478): each member's newest change in this page load. A new one takes its place at once, and its note with it. */
  lastChange: Record<string, CameraChange>;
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

/** BF-1192: "did not confirm", because the vessel may hold a change that it answered with an error, or did not answer. */
const unconfirmed = (status: number): string => (
  `The vessel did not confirm the camera change (${status}). Check it with REFRESH DEVICES.`
);
const UNANSWERED = 'The camera change got no answer from the vessel. Check it with REFRESH DEVICES.';

export const useCameraMultiplexerStore = create<CameraMultiplexerState>((set, get) => ({
  bindings: {},
  lastChange: {},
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
    const change: CameraChange = { note: null };
    const put = (next: CameraChange): void => set((state) => ({ lastChange: { ...state.lastChange, [agentId]: next } }));
    put(change);
    let note = UNANSWERED;
    try {
      const resp = await fetch('/api/perception/cameras/binding', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ agent_id: agentId, device_id: deviceId }),
      });
      note = unconfirmed(resp.status);
      const json = resp.ok ? await resp.json() : null;
      if (json?.ok) {
        _changes += 1; // a read that is on its way may hold the binding from before
        set((state) => ({ bindings: { ...state.bindings, [agentId]: deviceId } }));
        return;
      }
    } catch {
      // Tier-2: no answer, or one that is not JSON. `note` says which, and the binding stays.
    }
    if (get().lastChange[agentId] === change) put({ note }); // a newer change speaks for itself
  },
  clearAgent: async (agentId) => {
    await get().bindAgent(agentId, '');
  },
}));
