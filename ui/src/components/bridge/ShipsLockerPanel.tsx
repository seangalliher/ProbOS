/** AD-1001b: Ship's Locker — the global capabilities catalog overlay.
 *
 *  The ship-wide counterpart to the per-agent Service Configuration tab
 *  (AD-1000c): "what can the ship do, and who holds what." Read-only. Bound to
 *  the AD-1001a GET /api/tools/catalog. Opened from the Bridge → Engineering
 *  station ("Ship's Locker"); closed via the header X or Escape.
 *
 *  HXI: stroke/text only, no emoji; amber active / dim inactive. Aligns with the
 *  WardRoom/Settings overlay pattern (fixed full-screen, store-flag gated).
 *
 *  AD-1312 S1b: holders show as callsigns and the header says the lists are explicit grants only; the pack list and
 *  a pack's components read through the resource model, so a read that fails is a failure with Retry, never
 *  "disabled" and never "Loading" for ever. A pack answer applies only to the read that is still current (latest wins).
 *
 *  AD-1312 S4: the panel uses the shared overlay lifecycle (Escape on the panel, focus back to its opener), starts below the
 *  navigation band, and reads its catalog through the resource model, so a read that fails or is malformed says so with Retry.
 */
import { useEffect, useState, useCallback, useRef } from 'react';
import { useStore } from '../../store/useStore';
import { callsignOf } from '../crew/crewTruth';
import { ResourceStatus } from '../ui/ResourceStatus';
import { Disclosure } from '../ui/Disclosure';
import { IconButton } from '../ui/IconButton';
import { useOverlayLifecycle } from '../ui/overlay';
import { navFocusTarget } from '../shell/navAnchors';
import { TOP_BAND_BOTTOM } from '../shell/topBand';
import { failedResource, idleResource, loadingResource, readErrorStatus, readResource } from '../../utils/resourceState';
import type { ResourceState } from '../../utils/resourceState';

const _AMBER = '#f0b060';
const _DIM = '#666680';

export interface CatalogTool { id: string; name: string; description?: string; origin: string; tool_type?: string; department?: string | null; held_by: string[]; }
export interface CatalogSkill { id: string; name: string; description?: string; department?: string; min_rank?: string; held_by: string[]; }
export interface CatalogMeshIntent { id: string; name: string; description?: string; requires_consensus: boolean; tier: string; origin: string; reachable: boolean; }
export interface CatalogMcp { url: string; origin: string; }
export interface Catalog {
  tools: CatalogTool[];
  skills: CatalogSkill[];
  mesh_intents: CatalogMeshIntent[];
  mcp_servers: CatalogMcp[];
  counts: { tools: number; skills: number; mesh_intents: number; mcp_servers: number };
}

export async function fetchCatalog(): Promise<Catalog> {
  const d = await readResource('/api/tools/catalog', isCatalogBody);
  return {
    tools: d.tools ?? [],
    skills: d.skills ?? [],
    mesh_intents: d.mesh_intents ?? [],
    mcp_servers: d.mcp_servers ?? [],
    counts: d.counts ?? { tools: 0, skills: 0, mesh_intents: 0, mcp_servers: 0 },
  };
}

// AD-1003d: the read-only installed-pack inventory (Capability Packs, cross-tool
// agent-plugin format). Bound to GET /api/packs (AD-1003c); default-disabled, so
// an empty/absent list is the normal case.
export interface PackInfo {
  name: string;
  version?: string;
  description?: string;
  ok: boolean;
  error?: string | null;
  has_hooks?: boolean;
  has_mcp?: boolean;
}
export interface PacksInventory {
  enabled: boolean;
  packs: PackInfo[];
  counts: { total: number; valid: number; error: number };
}

// A body is accepted only when every member the panel reads has the shape it reads, so a malformed member fails the
// read instead of throwing while the rows render (S1b-D10).
function isObject(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === 'object' && !Array.isArray(value);
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

function isOptionalText(value: unknown): boolean {
  return value === undefined || value === null || typeof value === 'string';
}

function isOptionalFlag(value: unknown): boolean {
  return value === undefined || typeof value === 'boolean';
}

function isTextList(value: unknown): boolean {
  return Array.isArray(value) && value.every((item) => typeof item === 'string');
}

// AD-1312 S4 (S4-D15): the catalog read is accepted only when every member the rows read has the shape it reads, so a
// malformed member (a holder id that is not text) is a failed read with Retry, never an error thrown while the rows render.
function isCatalogTool(tool: unknown): boolean {
  return isObject(tool) && typeof tool.id === 'string' && typeof tool.name === 'string' && typeof tool.origin === 'string'
    && isTextList(tool.held_by);
}

function isCatalogSkill(skill: unknown): boolean {
  return isObject(skill) && typeof skill.id === 'string' && typeof skill.name === 'string'
    && (skill.department === undefined || typeof skill.department === 'string')
    && isTextList(skill.held_by);
}

function isCatalogMeshIntent(intent: unknown): boolean {
  return isObject(intent) && typeof intent.id === 'string' && typeof intent.name === 'string' && typeof intent.tier === 'string'
    && typeof intent.requires_consensus === 'boolean';
}

function isCatalogMcp(server: unknown): boolean {
  return isObject(server) && typeof server.url === 'string';
}

function isCatalogCounts(counts: unknown): boolean {
  return isObject(counts) && [counts.tools, counts.skills, counts.mesh_intents, counts.mcp_servers].every(isFiniteNumber);
}

// An absent array is normalized to [] by fetchCatalog; a present one must hold records the rows can read.
function absentOrEvery(value: unknown, isMember: (member: unknown) => boolean): boolean {
  return value === undefined || (Array.isArray(value) && value.every(isMember));
}

function isCatalogBody(payload: unknown): payload is Partial<Catalog> {
  return isObject(payload)
    && absentOrEvery(payload.tools, isCatalogTool)
    && absentOrEvery(payload.skills, isCatalogSkill)
    && absentOrEvery(payload.mesh_intents, isCatalogMeshIntent)
    && absentOrEvery(payload.mcp_servers, isCatalogMcp)
    && (payload.counts === undefined || isCatalogCounts(payload.counts));
}

function isPackInfo(member: unknown): boolean {
  return isObject(member) && typeof member.name === 'string' && typeof member.ok === 'boolean'
    && [member.version, member.description, member.error].every(isOptionalText)
    && isOptionalFlag(member.has_hooks) && isOptionalFlag(member.has_mcp);
}

function isPacksInventory(payload: unknown): payload is PacksInventory {
  return isObject(payload) && typeof payload.enabled === 'boolean'
    && Array.isArray(payload.packs) && payload.packs.every(isPackInfo)
    && isObject(payload.counts) && [payload.counts.total, payload.counts.valid, payload.counts.error].every(isFiniteNumber);
}

export async function fetchPacks(): Promise<PacksInventory> {
  return readResource('/api/packs', isPacksInventory);
}

// AD-1003f: a pack's declared component inventory (skills/agents), fetched on
// expand from GET /api/packs/{name} (AD-1003e). Read-only — the API only lists
// the component files; nothing is loaded or executed.
export interface PackComponentInfo { name: string; rel: string; }
export interface PackDetail {
  name: string;
  skills: PackComponentInfo[];
  agents: PackComponentInfo[];
  has_hooks?: boolean;
  has_mcp?: boolean;
  counts?: { skills: number; agents: number };
}

function isPackComponent(member: unknown): boolean {
  return isObject(member) && typeof member.name === 'string' && typeof member.rel === 'string';
}

function isPackDetail(payload: unknown): payload is PackDetail {
  return isObject(payload) && typeof payload.name === 'string'
    && Array.isArray(payload.skills) && payload.skills.every(isPackComponent)
    && Array.isArray(payload.agents) && payload.agents.every(isPackComponent);
}

export async function fetchPackDetail(name: string): Promise<PackDetail> {
  return readResource(`/api/packs/${encodeURIComponent(name)}`, isPackDetail);
}

function originLabel(origin?: string): string {
  switch (origin) {
    case 'built_in': return 'built-in';
    case 'mcp': return 'MCP';
    case 'extension': return 'extension';
    default: return origin ?? '';
  }
}

// Holders are the agent ids the ship listed: each shows as its callsign, or as the id when the ship has none.
function heldByLabel(held: string[], agents: ReadonlyMap<string, { callsign?: unknown }>): string {
  if (!held || held.length === 0) return 'None (explicit grants only)';
  const names = held.map((id) => callsignOf(id, agents));
  if (names.length <= 3) return names.join(', ');
  return `${names.slice(0, 3).join(', ')} +${names.length - 3}`;
}

interface Props {
  deps?: { fetchCatalog?: () => Promise<Catalog>; fetchPacks?: () => Promise<PacksInventory>; fetchPackDetail?: (name: string) => Promise<PackDetail> };
}

// The pack list is one subject; a pack's components are about the pack they were read for (the state's identity).
const PACKS = 'packs';
const NO_PACK = '';
const CATALOG = 'catalog';

function readState<Data>(identity: string, data: Data, empty: boolean): ResourceState<Data> {
  const status = empty ? 'empty' : 'ready';
  return { identity, status, data, refreshing: false, stale: false, observedAt: Date.now(), lastSuccess: status, retryable: false };
}

export function ShipsLockerPanel({ deps }: Props) {
  const open = useStore((s) => s.shipsLockerOpen);
  const agents = useStore((s) => s.agents);
  const _fetch = deps?.fetchCatalog ?? fetchCatalog;
  const _fetchPacks = deps?.fetchPacks ?? fetchPacks;
  const _fetchPackDetail = deps?.fetchPackDetail ?? fetchPackDetail;
  const [catalogRead, setCatalogRead] = useState<ResourceState<Catalog>>(() => loadingResource(idleResource<Catalog>(CATALOG), CATALOG));
  const [catalogAttempt, setCatalogAttempt] = useState(0);
  const [packs, setPacks] = useState<ResourceState<PacksInventory>>(() => idleResource<PacksInventory>(PACKS));
  const [expandedPack, setExpandedPack] = useState<string | null>(null);
  const [packDetail, setPackDetail] = useState<ResourceState<PackDetail>>(() => idleResource<PackDetail>(NO_PACK));
  // The latest pack-list read and the latest components read: an answer applies only while its read is still the
  // latest, so a later read, a collapse or a close makes whatever is in flight change nothing.
  const packsRead = useRef(0);
  const detailRead = useRef(0);
  const rootRef = useRef<HTMLDivElement>(null);
  const catalogRef = useRef<HTMLElement>(null);

  const close = useCallback(() => useStore.setState({ shipsLockerOpen: false }), []);
  const lifecycle = useOverlayLifecycle({
    open,
    onClose: close,
    containerRef: rootRef,
    fallbackFocus: () => navFocusTarget(null),
  });

  const loadPacks = useCallback(() => {
    const read = ++packsRead.current;
    setPacks(loadingResource(idleResource<PacksInventory>(PACKS), PACKS));
    _fetchPacks().then(
      (listed) => {
        if (packsRead.current === read) setPacks(readState(PACKS, listed, listed.packs.length === 0));
      },
      (failure: unknown) => {
        if (packsRead.current === read) setPacks(failedResource(idleResource<PacksInventory>(PACKS), readErrorStatus(failure)));
      },
    );
  }, [_fetchPacks]);

  // AD-1003f: a pack's declared components, read when its row is expanded and again on Retry.
  const loadDetail = useCallback((name: string) => {
    const read = ++detailRead.current;
    setPackDetail(loadingResource(idleResource<PackDetail>(name), name));
    _fetchPackDetail(name).then(
      (loaded) => {
        if (detailRead.current !== read) return;
        // A body that names another pack is not this pack's components.
        if (loaded.name !== name) setPackDetail(failedResource(idleResource<PackDetail>(name), 'failed'));
        else setPackDetail(readState(name, loaded, loaded.skills.length === 0 && loaded.agents.length === 0));
      },
      (failure: unknown) => {
        if (detailRead.current === read) setPackDetail(failedResource(idleResource<PackDetail>(name), readErrorStatus(failure)));
      },
    );
  }, [_fetchPackDetail]);

  // AD-1003f: expand a valid pack to load + show its declared components.
  const togglePack = useCallback((name: string) => {
    if (expandedPack === name) {
      detailRead.current++;
      setExpandedPack(null);
      setPackDetail(idleResource<PackDetail>(NO_PACK));
      return;
    }
    setExpandedPack(name);
    loadDetail(name);
  }, [expandedPack, loadDetail]);

  useEffect(() => {
    if (!open) return;
    let alive = true;
    setCatalogRead(loadingResource(idleResource<Catalog>(CATALOG), CATALOG));
    _fetch().then(
      (loaded) => { if (alive) setCatalogRead(readState(CATALOG, loaded, false)); },
      (failure: unknown) => { if (alive) setCatalogRead(failedResource(idleResource<Catalog>(CATALOG), readErrorStatus(failure))); },
    );
    return () => { alive = false; };
  }, [open, _fetch, catalogAttempt]);

  // AD-1003d: packs are an independent read — a packs failure never blocks the catalog (the locker's primary content).
  useEffect(() => {
    if (!open) return;
    loadPacks();
    return () => {
      // Closing, or reading with another reader, ends every pack read and drops what it showed.
      packsRead.current++;
      detailRead.current++;
      setPacks(idleResource<PacksInventory>(PACKS));
      setExpandedPack(null);
      setPackDetail(idleResource<PackDetail>(NO_PACK));
    };
  }, [open, loadPacks]);

  if (!open) return null;

  const catalog = catalogRead.status === 'ready' ? catalogRead.data : null;
  const inventory = packs.status === 'ready' || packs.status === 'empty' ? packs.data : null;
  const packsPending = packs.status === 'idle' || packs.status === 'loading';
  // The components state counts only for the pack it was read for.
  const detail = expandedPack !== null && packDetail.identity === expandedPack ? packDetail : null;
  const components = detail !== null && (detail.status === 'ready' || detail.status === 'empty') ? detail.data : null;

  // A section whose count is not known shows no count.
  const sectionHeader = (label: string, n?: number) => (
    <div style={{ fontSize: 11, color: _AMBER, letterSpacing: 1, margin: '14px 0 6px', fontWeight: 600 }}>
      {n === undefined ? label : `${label} (${n})`}
    </div>
  );

  return (
    <div
      data-testid="ships-locker-panel"
      ref={rootRef}
      tabIndex={-1}
      onKeyDown={lifecycle.onKeyDown}
      onFocus={lifecycle.onFocus}
      style={{
        position: 'fixed', top: TOP_BAND_BOTTOM, left: 0, right: 0, bottom: 0, zIndex: 30, background: 'rgba(6,6,12,0.94)',
        backdropFilter: 'blur(12px)', WebkitBackdropFilter: 'blur(12px)',
        display: 'flex', flexDirection: 'column', fontFamily: "'JetBrains Mono', monospace",
        color: '#c8c8d8', padding: '0',
      }}
    >
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        padding: '12px 18px', borderBottom: '1px solid rgba(255,255,255,0.08)',
      }}>
        <div>
          <div style={{ fontSize: 14, color: _AMBER, letterSpacing: 1 }}>SHIP'S LOCKER</div>
          <div style={{ fontSize: 10, color: _DIM, marginTop: 2 }}>
            Ship-wide capabilities catalog — what the ship can do, and who holds what.
          </div>
          <div data-testid="locker-held-by-note" style={{ fontSize: 10, color: _DIM, marginTop: 2 }}>
            Held by lists explicit grants only, as the ship could read them; access from rank and department is not listed.
          </div>
        </div>
        <IconButton
          label="Close Ship's Locker"
          data-testid="ships-locker-close"
          onClick={close}
          style={{
            background: 'none', border: '1px solid rgba(255,255,255,0.15)', borderRadius: 4,
            color: _DIM, fontSize: 14, width: 28, height: 28, cursor: 'pointer', lineHeight: 1, textAlign: 'center',
          }}
        >
          {'\u00D7'}
        </IconButton>
      </div>

      <section
        ref={catalogRef}
        tabIndex={-1}
        data-hxi-focus=""
        aria-label="Locker catalog"
        style={{ flex: 1, overflowY: 'auto', padding: '8px 18px 24px', fontSize: 12 }}
      >
        <ResourceStatus
          label="Locker catalog"
          state={catalogRead}
          onRetry={() => { catalogRef.current?.focus(); setCatalogAttempt(n => n + 1); }}
        />
        {catalog !== null && (
          <>
            {sectionHeader('TOOLS', catalog.counts.tools)}
            {catalog.tools.map((t) => (
              <div key={t.id} data-testid={`locker-tool-${t.id}`} style={{ display: 'flex', gap: 10, padding: '2px 0' }}>
                <span style={{ color: '#c8d0e0', minWidth: 160 }}>{t.name}</span>
                <span style={{ color: '#7a8aa0', fontSize: 9, minWidth: 64 }}>{originLabel(t.origin)}</span>
                <span style={{ color: _DIM, fontSize: 10 }}>{heldByLabel(t.held_by, agents)}</span>
              </div>
            ))}

            {sectionHeader('SKILLS', catalog.counts.skills)}
            {catalog.skills.map((s) => (
              <div key={s.id} data-testid={`locker-skill-${s.id}`} style={{ display: 'flex', gap: 10, padding: '2px 0' }}>
                <span style={{ color: '#c8d0e0', minWidth: 160 }}>{s.name}</span>
                <span style={{ color: '#7a8aa0', fontSize: 9, minWidth: 64 }}>{s.department}</span>
                <span style={{ color: _DIM, fontSize: 10 }}>{heldByLabel(s.held_by, agents)}</span>
              </div>
            ))}

            {sectionHeader('CAPABILITIES (mesh)', catalog.counts.mesh_intents)}
            {catalog.mesh_intents.map((mi) => (
              <div key={mi.id} data-testid={`locker-mesh-${mi.id}`} style={{ display: 'flex', gap: 10, padding: '2px 0' }}>
                <span style={{ color: '#c8d0e0', minWidth: 160 }}>{mi.name}</span>
                {mi.requires_consensus && (
                  <span style={{ color: _AMBER, fontSize: 9, border: '1px solid rgba(240,176,96,0.4)', borderRadius: 3, padding: '0 4px' }}>
                    consensus
                  </span>
                )}
                <span style={{ color: _DIM, fontSize: 10 }}>ship-served · {mi.tier}</span>
              </div>
            ))}

            {sectionHeader('MCP SERVERS', catalog.counts.mcp_servers)}
            {catalog.mcp_servers.length === 0 ? (
              <div style={{ color: '#555568', fontSize: 11 }}>No MCP servers configured.</div>
            ) : (
              catalog.mcp_servers.map((m) => (
                <div key={m.url} data-testid={`locker-mcp-${m.url}`} style={{ color: '#c8d0e0', padding: '2px 0', fontFamily: 'monospace', fontSize: 11 }}>
                  {m.url}
                </div>
              ))
            )}

            {/* AD-1003d: installed Capability Packs (cross-tool agent-plugin
                format). Default-disabled, so the common case is the disabled
                note; a bad pack shows as an error row (honest-degrade). */}
            {sectionHeader('INSTALLED PACKS', inventory === null ? undefined : inventory.counts.total)}
            {packsPending ? (
              <div data-testid="locker-packs-loading" style={{ color: '#555568', fontSize: 11 }}>Loading packs…</div>
            ) : inventory === null ? (
              <ResourceStatus label="Capability packs" state={packs} onRetry={() => { catalogRef.current?.focus(); loadPacks(); }} />
            ) : !inventory.enabled ? (
              <div data-testid="locker-packs-disabled" style={{ color: '#555568', fontSize: 11 }}>
                Capability Packs are disabled. Enable <code style={{ color: '#7a8aa0' }}>packs.enabled</code> to load packs.
              </div>
            ) : inventory.packs.length === 0 ? (
              <div data-testid="locker-packs-empty" style={{ color: '#555568', fontSize: 11 }}>No packs installed.</div>
            ) : (
              inventory.packs.map((p) => (
                <div key={p.name} data-testid={`locker-pack-${p.name}`}>
                  <div style={{ display: 'flex', gap: 10, padding: '2px 0', alignItems: 'center' }}>
                    {p.ok ? (
                      <Disclosure
                        data-testid={`locker-pack-expand-${p.name}`}
                        expanded={expandedPack === p.name}
                        onToggle={() => togglePack(p.name)}
                        style={{ cursor: 'pointer', color: '#c8d0e0', flexBasis: 160, flexShrink: 0, overflowWrap: 'anywhere' }}
                      >
                        {expandedPack === p.name ? '\u2212 ' : '+ '}{p.name}
                      </Disclosure>
                    ) : (
                      <span style={{ color: '#d05050', minWidth: 160 }}>{p.name}</span>
                    )}
                    {p.ok ? (
                      <>
                        {p.version && <span style={{ color: '#7a8aa0', fontSize: 9, minWidth: 48 }}>v{p.version}</span>}
                        {p.has_hooks && <span style={{ color: _AMBER, fontSize: 9 }}>hooks</span>}
                        {p.has_mcp && <span style={{ color: _AMBER, fontSize: 9 }}>mcp</span>}
                        <span style={{ color: _DIM, fontSize: 10 }}>{p.description}</span>
                      </>
                    ) : (
                      <span style={{ color: '#d05050', fontSize: 10 }}>invalid manifest</span>
                    )}
                  </div>
                  {/* AD-1003f: expanded component preview (read-only — listed, not loaded). */}
                  {expandedPack === p.name && (
                    <div data-testid={`locker-pack-detail-${p.name}`} style={{ paddingLeft: 16, paddingBottom: 4 }}>
                      {detail === null || detail.status === 'idle' || detail.status === 'loading' ? (
                        <div style={{ color: '#555568', fontSize: 10 }}>Loading components…</div>
                      ) : components === null ? (
                        <ResourceStatus label="Pack components" state={detail} onRetry={() => { catalogRef.current?.focus(); loadDetail(p.name); }} />
                      ) : (components.skills.length === 0 && components.agents.length === 0) ? (
                        <div style={{ color: '#555568', fontSize: 10 }}>No declared components.</div>
                      ) : (
                        <>
                          {components.skills.length > 0 && (
                            <div style={{ fontSize: 10, color: _DIM, padding: '1px 0' }}>
                              <span style={{ color: '#7a8aa0' }}>skills:</span> {components.skills.map((s) => s.name).join(', ')}
                            </div>
                          )}
                          {components.agents.length > 0 && (
                            <div style={{ fontSize: 10, color: _DIM, padding: '1px 0' }}>
                              <span style={{ color: '#7a8aa0' }}>agents:</span> {components.agents.map((a) => a.name).join(', ')}
                            </div>
                          )}
                        </>
                      )}
                    </div>
                  )}
                </div>
              ))
            )}
          </>
        )}
      </section>
    </div>
  );
}
