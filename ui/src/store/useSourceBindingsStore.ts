/**
 * AD-746 Layer 2 — Per-agent source-binding Zustand slice.
 *
 * Sibling of ``useCameraMultiplexerStore`` (NOT a merger — different
 * endpoints, different lifecycle; SRP wins per AD-742c-6 precedent).
 * Owns the per-agent → ``list[str]`` source binding map (persisted
 * backend-side via ``ProfileStore.perception.bound_sources``).
 *
 * Endpoints:
 *   GET  /api/perception/sources                      → {bindings}
 *   POST /api/perception/sources/binding {agent_id, sources}
 */
import { create } from 'zustand';

export const ALL_SOURCES = ['camera', 'screen'] as const;
export type SourceName = (typeof ALL_SOURCES)[number];

/** BF-1201: one change of a member's sources. `note` is set when the vessel did not confirm it. */
interface SourcesChange { note: string | null }

interface SourceBindingsState {
  /** BF-1201 (#2034 F489): each member's newest change in this page load. A new one takes its place at once, and its note with it. */
  lastChange: Record<string, SourcesChange>;
  /** Persisted per-agent → list[source] bindings mirrored from backend.
   *  BF-1222 (#2034 F503): undefined for a member means that the page knows no list for him. It is not the vessel's default. */
  bindings: Record<string, string[]>;
  /** BF-1215 (#2034 F503): each member's lists that were sent and wait for an answer, in the order of the presses. A confirmed one
   *  takes the earlier ones with it. */
  unanswered: Record<string, string[][]>;
  loaded: boolean;
  refresh: () => Promise<void>;
  /** Ask for the opposite of what this source's button shows; POST the updated list. With no list known for the member, send nothing. */
  toggleSource: (agentId: string, source: SourceName) => Promise<void>;
  /** Set the binding to an explicit list of sources. */
  setSources: (agentId: string, sources: string[]) => Promise<void>;
}

/** BF-1201: "did not confirm", because the vessel may hold a change that it answered with an error, or did not answer. The same press
 * asks for the same choice again while that member's bindings have not changed, either through a read or through a confirmed write.
 * The other source in its list can differ: it follows the changes that wait (BF-1215). */
const RETRY = 'If the buttons do not show your choice, press again.';
const unconfirmed = (status: number): string => `The vessel did not confirm the change of sources (${status}). ${RETRY}`;
const UNANSWERED = `The change of sources got no answer from the vessel. ${RETRY}`;

export const useSourceBindingsStore = create<SourceBindingsState>((set, get) => ({
  bindings: {},
  lastChange: {},
  unanswered: {},
  loaded: false,
  refresh: async () => {
    try {
      const resp = await fetch('/api/perception/sources');
      if (!resp.ok) {
        set({ loaded: true });
        return;
      }
      const json = await resp.json();
      const raw = json?.bindings;
      if (!raw || typeof raw !== 'object' || Array.isArray(raw)) {
        set({ bindings: {}, loaded: true });
        return;
      }
      const out: Record<string, string[]> = {};
      for (const [aid, srcs] of Object.entries(raw)) {
        if (Array.isArray(srcs)) {
          out[aid] = srcs.filter((s): s is string => typeof s === 'string');
        }
      }
      set({ bindings: out, loaded: true });
    } catch {
      // Tier-2 — transient failure leaves state untouched.
      set({ loaded: true });
    }
  },
  setSources: async (agentId, sources) => {
    const change: SourcesChange = { note: null };
    const put = (next: SourcesChange): void => set((state) => ({ lastChange: { ...state.lastChange, [agentId]: next } }));
    put(change);
    const wait = (next: (lists: string[][]) => string[][]): void => set((state) => ({
      unanswered: { ...state.unanswered, [agentId]: next(state.unanswered[agentId] ?? []) },
    }));
    wait((lists) => [...lists, sources]);
    let note = UNANSWERED;
    try {
      const resp = await fetch('/api/perception/sources/binding', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ agent_id: agentId, sources }),
      });
      note = unconfirmed(resp.status);
      const json = resp.ok ? await resp.json() : null;
      if (json?.ok && Array.isArray(json.sources)) {
        set((state) => ({
          bindings: { ...state.bindings, [agentId]: json.sources as string[] },
        }));
        // BF-1215: the earlier lists go with this one. If a later one has already taken it along, all that wait are newer, and stay.
        wait((lists) => lists.slice(lists.indexOf(sources) + 1));
        return; // confirmed: this change has no note
      }
    } catch {
      // Tier-2: no answer, or one that is not JSON. `note` says which, and the binding stays.
    }
    wait((lists) => lists.filter((list) => list !== sources));
    if (get().lastChange[agentId] === change) put({ note }); // a newer change speaks for itself
  },
  toggleSource: async (agentId, source) => {
    // BF-1215: the press turns over what the button shows. The other sources stay as the newest change that waits has them, or as
    // the buttons show them when none waits.
    // BF-1222 (#2034 F503): with no list known for the member the panel draws no button for him, and nothing is sent.
    const { bindings, unanswered } = get();
    const shown = bindings[agentId];
    if (!shown) return;
    const newest = unanswered[agentId]?.slice(-1)[0] ?? shown;
    const others = newest.filter((s) => s !== source);
    await get().setSources(agentId, shown.includes(source) ? others : [...others, source]);
  },
}));
