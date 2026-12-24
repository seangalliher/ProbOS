/* AD-741 — Settings panel store (separate slice to keep useStore.ts unchanged). */

import { create, type StoreApi } from 'zustand';

import { classifyResourceResponse, failedResource, idleResource, loadingResource, type ResourceState } from '../utils/resourceState';

export interface FieldDescriptorDTO {
  field_id: string;
  label: string;
  kind: 'text' | 'readonly' | 'enum' | 'bool' | 'int' | 'float' | 'secret_present_only';
  enum_values: string[];
  description: string;
  hot_reload: boolean;
}

export interface SectionDescriptorDTO {
  section_id: string;
  label: string;
  glyph: string;
  domain: string;
  description: string;
  fields: FieldDescriptorDTO[];
}

export interface ConfigSnapshot {
  config: Record<string, any>;
  secret_present: Record<string, boolean>;
  sections: SectionDescriptorDTO[];
  domain_counts: Record<string, number>;
  domain_order: string[];
  section_count: number;
  config_path: string;
  uptime_seconds: number;
  csrf_token: string;
}

export interface ApplyError {
  loc: (string | number)[];
  msg: string;
  type: string;
}

export interface SettingsState {
  open: boolean;
  loading: boolean;
  loaded: boolean;
  snapshot: ConfigSnapshot | null;
  draft: Record<string, any>;
  draftCount: number;
  selectedSectionId: string;
  search: string;
  yamlOpen: boolean;
  yamlText: string;
  yamlLoading: boolean;
  applyStatus: 'idle' | 'success' | 'restart_required' | 'rejected';
  applyErrors: ApplyError[];
  applyMessage: string;
  openedAt: number;
  /** BF-999: Date.now() when snapshot.csrf_token was fetched; 0 when none was or a POST spent it. */
  csrfFetchedAt: number;
  /** BF-1000: true after a 200 that did not answer restart_required false; a page reload clears it. */
  restartPending: boolean;
  /** AD-1312 S3 (S3-D16): the initial read's resource; snapshot stays the live copy that the save path's reads replace. */
  configRead: ResourceState<ConfigSnapshot>;
  /** AD-1312 S3 (S3-D10): the section an openSettings call asked for, until it is applied. */
  pendingSectionId: string | null;
  /** BF-1126: true while an APPLY runs. One save at a time (BF-999): a press meanwhile sends nothing. */
  applying: boolean;

  loadSnapshot: () => Promise<void>;
  openSettings: (sectionId?: string) => Promise<void>;
  retryConfigRead: () => Promise<void>;
  closeSettings: () => void;
  setDraftField: (fieldId: string, value: any) => void;
  discardDraft: () => void;
  applyDraft: () => Promise<void>;
  selectSection: (id: string) => void;
  setSearch: (q: string) => void;
  openYaml: () => Promise<void>;
  closeYaml: () => void;
}

function _setNestedPath(target: Record<string, any>, path: string, value: any): void {
  const parts = path.split('.');
  let cursor: Record<string, any> = target;
  for (let i = 0; i < parts.length - 1; i++) {
    const key = parts[i];
    if (typeof cursor[key] !== 'object' || cursor[key] === null) {
      cursor[key] = {};
    }
    cursor = cursor[key];
  }
  cursor[parts[parts.length - 1]] = value;
}

// BF-999 (#1852): GET /api/config issues a single-use CSRF token that lives 300 s, and every
// POST /api/config spends it before reading the body (src/probos/routers/config.py). A save
// fetches a fresh token first when the last one was spent or is older than this margin.
const CSRF_REFRESH_AFTER_MS = 240000;

const UNSAVED_NOTE = 'What you edited after pressing APPLY is not saved yet. Press APPLY again to save it.';

/** BF-1126 (#2034 F197): what a successful save leaves. A field stays in the draft when its value is not the one that was sent. */
function afterSave(
  draft: SettingsState['draft'], sent: SettingsState['draft'], message: string,
): Pick<SettingsState, 'draft' | 'draftCount' | 'applyErrors' | 'applyMessage'> {
  const left = Object.fromEntries(Object.entries(draft).filter(([id, value]) => !Object.is(value, sent[id])));
  const draftCount = Object.keys(left).length;
  return {
    draft: left,
    draftCount,
    applyErrors: [],
    applyMessage: draftCount === 0 ? message : `${message} ${UNSAVED_NOTE}`,
  };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every(item => typeof item === 'string');
}

function optionalString(value: unknown): boolean {
  return value === undefined || typeof value === 'string';
}

function isFieldDescriptor(field: unknown): boolean {
  if (!isRecord(field)) return false;
  if (typeof field.field_id !== 'string') return false;
  if (typeof field.label !== 'string') return false;
  if (typeof field.kind !== 'string') return false;
  if (field.kind === 'enum' && !isStringArray(field.enum_values)) return false;
  return optionalString(field.description);
}

function isSectionDescriptor(section: unknown): boolean {
  if (!isRecord(section)) return false;
  if (typeof section.section_id !== 'string') return false;
  if (typeof section.label !== 'string') return false;
  if (typeof section.domain !== 'string') return false;
  if (!optionalString(section.description)) return false;
  return Array.isArray(section.fields) && section.fields.every(isFieldDescriptor);
}

/** AD-1312 S3 (S3-D11): a snapshot that fails these checks is a failed read, never a crash. Any string kind is accepted (F196);
 * secret_present, domain_counts and csrf_token are not checked: they are read through ?. or ??. */
export function isConfigSnapshot(payload: unknown): payload is ConfigSnapshot {
  if (!isRecord(payload) || !isRecord(payload.config)) return false;
  if (typeof payload.section_count !== 'number') return false;
  if (!optionalString(payload.config_path)) return false;
  if (payload.domain_order !== undefined && !isStringArray(payload.domain_order)) return false;
  return Array.isArray(payload.sections) && payload.sections.every(isSectionDescriptor);
}

function applyErrorsOf(body: unknown): ApplyError[] {
  const errors = isRecord(body) ? body.errors : undefined;
  if (!Array.isArray(errors)) return [];
  return errors.filter((error): error is ApplyError => isRecord(error) && Array.isArray(error.loc) && typeof error.msg === 'string');
}

async function _fetchSnapshot(): Promise<ConfigSnapshot | string> {
  try {
    const resp = await fetch('/api/config');
    if (!resp.ok) return `config GET failed: ${resp.status}`;
    const body: unknown = await resp.json();
    return isConfigSnapshot(body) ? body : 'config GET failed: malformed snapshot';
  } catch (err) {
    return `config GET error: ${String(err)}`;
  }
}

const CONFIG_IDENTITY = 'config';

type SetSettings = StoreApi<SettingsState>['setState'];
type GetSettings = StoreApi<SettingsState>['getState'];

// AD-1312 S3 (S3-D10, S3-D11): one config read at a time. A call while one runs joins it, so the boot load and a deep link to
// Settings send one GET; a read that is no longer the latest (a reset store started another) never lands.
let configReadInFlight: Promise<void> | null = null;
let configReadSeq = 0;

function readConfig(set: SetSettings, get: GetSettings): Promise<void> {
  if (get().loading && configReadInFlight !== null) return configReadInFlight;
  const seq = ++configReadSeq;
  set({ loading: true, configRead: loadingResource(get().configRead, CONFIG_IDENTITY) });
  const run = (async () => {
    let next: ResourceState<ConfigSnapshot>;
    let message = '';
    try {
      const resp = await fetch('/api/config');
      next = await classifyResourceResponse(resp, get().configRead, isConfigSnapshot, () => false);
      if (next.status !== 'ready') message = resp.ok ? 'config GET failed: malformed snapshot' : `config GET failed: ${resp.status}`;
    } catch (err) {
      next = failedResource(get().configRead, 'unavailable');
      message = `config GET error: ${String(err)}`;
    }
    if (seq !== configReadSeq) return;
    if (next.status === 'ready' && next.data !== null) {
      const snapshot = next.data;
      const pending = get().pendingSectionId;
      const requested = pending !== null && snapshot.sections.some(s => s.section_id === pending) ? pending : null;
      set({
        configRead: next,
        snapshot,
        loading: false,
        loaded: true,
        csrfFetchedAt: Date.now(),
        selectedSectionId: requested ?? (snapshot.sections[0]?.section_id ?? 'system'),
        ...(requested !== null ? { search: '' } : {}),
        pendingSectionId: null, // AD-1312 S3-D10: answered, whether or not the section was known
        applyStatus: 'idle',
        applyErrors: [],
        applyMessage: '',
      });
    } else {
      set({ configRead: next, loading: false, applyMessage: message });
    }
  })();
  configReadInFlight = run;
  void run.finally(() => {
    if (configReadInFlight === run) configReadInFlight = null;
  });
  return run;
}

function selectPending(set: SetSettings, get: GetSettings): void {
  const pending = get().pendingSectionId;
  if (pending === null) return;
  const known = get().snapshot?.sections.some(s => s.section_id === pending) ?? false;
  set(known ? { selectedSectionId: pending, search: '', pendingSectionId: null } : { pendingSectionId: null });
}

export const useSettingsStore = create<SettingsState>((set, get) => ({
  open: false,
  loading: false,
  loaded: false,
  snapshot: null,
  draft: {},
  draftCount: 0,
  selectedSectionId: 'system',
  search: '',
  yamlOpen: false,
  yamlText: '',
  yamlLoading: false,
  applyStatus: 'idle',
  applyErrors: [],
  applyMessage: '',
  openedAt: 0,
  csrfFetchedAt: 0,
  restartPending: false,
  configRead: idleResource<ConfigSnapshot>(CONFIG_IDENTITY),
  pendingSectionId: null,
  applying: false,

  /**
   * BF-304: fetch /api/config without opening the Settings dialog.
   *
   * Called from App.tsx / CompactApp.tsx on mount so subsystems that
   * read ``s.snapshot?.config?...`` (notably the Silero VAD loop in
   * App.tsx, which gates on ``perception.vad_engagement_enabled``)
   * activate immediately rather than waiting for the operator to
   * open Settings. Idempotent — skips the fetch when ``loaded`` is
   * already true.
   */
  loadSnapshot: async () => {
    if (get().loaded) return;
    await readConfig(set, get);
  },

  openSettings: async (sectionId) => {
    // AD-1312 S3 (S3-D9, S3-D10): opening never resets the draft; a requested section is selected once the snapshot is here.
    set({ open: true, openedAt: Date.now(), ...(sectionId !== undefined ? { pendingSectionId: sectionId } : {}) });
    if (get().loaded) {
      selectPending(set, get);
      return;
    }
    await readConfig(set, get);
  },

  retryConfigRead: () => get().loadSnapshot(),

  // AD-1312 S3 (S3-D15): the YAML view is a layer of the open panel, so it closes with Settings; the draft stays.
  closeSettings: () => set({ open: false, yamlOpen: false }),

  setDraftField: (fieldId, value) => {
    const next = { ...get().draft, [fieldId]: value };
    set({ draft: next, draftCount: Object.keys(next).length });
  },

  discardDraft: () =>
    set({ draft: {}, draftCount: 0, applyStatus: 'idle', applyErrors: [], applyMessage: '' }),

  applyDraft: async () => {
    if (get().applying || !get().snapshot) return;
    set({ applying: true });
    try {
      // Reshape the flat dot-keyed draft into a nested patch dict. BF-1126: an edit made from here on is not in it.
      const sent = get().draft;
      const patch: Record<string, any> = {};
      for (const [path, value] of Object.entries(sent)) {
        _setNestedPath(patch, path, value);
      }
      // BF-999: the router answers 403 before it reads the body, so a refused save had no
      // effect; fetch a new token and send the same patch once more. Any other answer ends it.
      for (let attempt = 0; attempt < 2; attempt++) {
        const fetchedAt = get().csrfFetchedAt;
        if (!fetchedAt || Date.now() - fetchedAt >= CSRF_REFRESH_AFTER_MS) {
          const fresh = await _fetchSnapshot();
          if (typeof fresh === 'string') {
            // The token was spent or aged: keep it marked for replacement so the next press reads first.
            set({
              csrfFetchedAt: 0,
              applyStatus: 'rejected',
              applyMessage: `Could not get a save token (${fresh}); nothing was saved. Press APPLY to try again.`,
            });
            return;
          }
          set({ snapshot: fresh, csrfFetchedAt: Date.now() });
        }
        const token = get().snapshot?.csrf_token ?? '';
        // Every POST the router answers spends the token, whatever the status.
        set({ csrfFetchedAt: 0 });
        const resp = await fetch('/api/config', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-Probos-CSRF': token,
          },
          body: JSON.stringify({ patch }),
        });
        const body = await resp.json().catch(() => ({} as any));
        if (resp.status === 403 && attempt === 0) continue;
        if (resp.status === 200 && body?.restart_required === false) {
          // The router wrote the change into the running config, so show the live values.
          const fresh = await _fetchSnapshot();
          // Keep the banner when an earlier 200 on this page took the restart branch.
          const pending = get().restartPending;
          const status: SettingsState['applyStatus'] = pending ? 'restart_required' : 'success';
          const applied = pending
            ? 'Saved and applied. An earlier save asked for a restart.'
            : 'Saved and applied. This change needs no restart.';
          if (typeof fresh === 'string') {
            set({
              applyStatus: status,
              ...afterSave(get().draft, sent, `${applied} Could not reload the values (${fresh}).`),
            });
          } else {
            set({
              snapshot: fresh,
              csrfFetchedAt: Date.now(),
              applyStatus: status,
              ...afterSave(get().draft, sent, applied),
            });
          }
        } else if (resp.status === 200) {
          set({
            restartPending: true,
            applyStatus: 'restart_required',
            ...afterSave(get().draft, sent, 'Restart required to take effect.'),
          });
        } else if (resp.status === 422) {
          set({
            applyStatus: 'rejected',
            applyErrors: applyErrorsOf(body),
            applyMessage: 'Validation failed — see field errors below.',
          });
        } else if (resp.status === 400 && body.error === 'secret_field_readonly') {
          set({
            applyStatus: 'rejected',
            applyMessage: 'Secret fields are read-only here — edit system.yaml directly.',
          });
        } else if (resp.status === 403) {
          set({
            applyStatus: 'rejected',
            applyMessage: 'Save token refused twice; nothing was saved. Press APPLY to try again.',
          });
        } else {
          set({
            applyStatus: 'rejected',
            applyMessage: `APPLY failed (${resp.status}): ${body.error ?? 'unknown'}`,
          });
        }
        return;
      }
    } catch (err) {
      set({ applyStatus: 'rejected', applyMessage: `APPLY error: ${String(err)}` });
    } finally {
      set({ applying: false });
    }
  },

  selectSection: (id) => set({ selectedSectionId: id }),
  setSearch: (q) => set({ search: q }),

  openYaml: async () => {
    set({ yamlOpen: true, yamlLoading: true });
    try {
      const resp = await fetch('/api/config/yaml');
      const text = resp.ok ? await resp.text() : `# Failed to load YAML (${resp.status})`;
      set({ yamlText: text, yamlLoading: false });
    } catch (err) {
      set({ yamlText: `# Error: ${String(err)}`, yamlLoading: false });
    }
  },

  closeYaml: () => set({ yamlOpen: false }),
}));
