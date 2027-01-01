/**
 * AD-733c-2 — Perception mode Zustand slice.
 *
 * Mirrors the backend ``PerceptionModeController`` over the
 * ``/api/perception/mode`` endpoint. The badge in
 * ``CameraLiveIndicator`` and the Mode section in
 * ``PerceptionLivePanel`` subscribe to this store.
 *
 * Per HXI Design Principle #3: NO emoji. All visual differentiation is
 * stroke-color (amber active / dim inactive). Text is monospace.
 */
import { create } from 'zustand';

export type PerceptionMode = 'dormant' | 'ambient' | 'engaged';

export interface PerceptionTransition {
  at: number;
  from_mode: PerceptionMode;
  to_mode: PerceptionMode;
  trigger: string;
}

export interface PerceptionPreset {
  min_interval_seconds: number;
  novelty_threshold: number;
  baseline_max_age_seconds: number;
}

/** BF-1201: one change of the mode by its buttons. `note` is set when the vessel did not confirm it. */
interface ModeChange { note: string | null }

interface PerceptionModeState {
  /** BF-1201 (#2034 F489): the newest change in this page load. A new one takes its place at once, and its note with it. */
  lastChange: ModeChange | null;
  mode: PerceptionMode | null;
  since: number | null;
  lastDmActivity: number | null;
  presets: Record<PerceptionMode, PerceptionPreset> | null;
  transitions: PerceptionTransition[];
  available: boolean;
  // AD-733c-5-4: per-agent perception modes from the backend
  // ``PerceptionEngagementRegistry`` (shipped AD-733c-5 Wave 176). Empty
  // map = legacy single-controller deployment OR registry unwired; UI
  // falls back to the single-mode badge in that case.
  perAgent: Record<string, PerceptionMode>;
  // AD-733c-7-5: monotonic millisecond timestamp of the most recent
  // browser-side VAD speech event. The CameraLiveIndicator SPEECH badge
  // subscribes to this field — flashes amber for 1.5s after each event,
  // dim otherwise. ``null`` = no speech detected in this session.
  lastSpeechAt: number | null;
  refresh: () => Promise<void>;
  setMode: (mode: PerceptionMode) => Promise<void>;
  // AD-733c-7-5: setter invoked by ``voiceActivity.ts`` on every confirmed
  // speech event. Decoupled from the network round-trip so the badge
  // reflects what the browser actually heard.
  noteSpeechEvent: () => void;
}

/** BF-1201: no advice to press again. A request that reaches the MODE handler after the crew-scope check gets 503 when startup left no
 * controller (perception off). */
const unconfirmed = (status: number): string => `The vessel did not confirm the change of mode (${status}).`;
const UNANSWERED = 'The change of mode got no answer from the vessel.';

export const usePerceptionModeStore = create<PerceptionModeState>((set, get) => ({
  lastChange: null,
  mode: null,
  since: null,
  lastDmActivity: null,
  presets: null,
  transitions: [],
  available: false,
  perAgent: {},
  lastSpeechAt: null,
  refresh: async () => {
    try {
      const resp = await fetch('/api/perception/mode');
      if (resp.status === 503) {
        set({ available: false });
        return;
      }
      if (!resp.ok) return;
      const json = await resp.json();
      // AD-733c-5-4: parse per_agent map; defensively reject non-object
      // payloads so a backend regression cannot poison the UI.
      const rawPerAgent = json.per_agent;
      const perAgent: Record<string, PerceptionMode> = {};
      if (rawPerAgent && typeof rawPerAgent === 'object' && !Array.isArray(rawPerAgent)) {
        for (const [aid, mode] of Object.entries(rawPerAgent)) {
          if (mode === 'engaged' || mode === 'ambient' || mode === 'dormant') {
            perAgent[aid] = mode;
          }
        }
      }
      set({
        mode: json.mode as PerceptionMode,
        since: typeof json.since === 'number' ? json.since : null,
        lastDmActivity:
          typeof json.last_dm_activity === 'number' ? json.last_dm_activity : null,
        presets: json.presets ?? null,
        transitions: Array.isArray(json.transitions) ? json.transitions : [],
        available: true,
        perAgent,
      });
    } catch {
      // Tier-2: silent honest-degrade; the UI just shows the last known
      // state (or null if never fetched).
    }
  },
  setMode: async (mode: PerceptionMode) => {
    const change: ModeChange = { note: null };
    set({ lastChange: change });
    let note = UNANSWERED;
    try {
      const resp = await fetch('/api/perception/mode', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mode }),
      });
      note = unconfirmed(resp.status);
      const json = resp.ok ? await resp.json() : null;
      if (json?.mode) {
        set({ mode: json.mode as PerceptionMode });
        return; // confirmed: this change has no note
      }
    } catch {
      // Tier-2: no answer, or one that is not JSON. `note` says which, and the mode stays.
    }
    if (get().lastChange === change) set({ lastChange: { note } }); // a newer change speaks for itself
  },
  noteSpeechEvent: () => {
    set({ lastSpeechAt: Date.now() });
  },
}));
