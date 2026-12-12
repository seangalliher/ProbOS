# AD-1312 slice 1a: find a collaborator, and tell unknown from none

**One line.** The band's **Crew** roster gets a labelled search, says when it cannot read the crew list, shows "Availability unknown" instead of "Offline", and draws no trust bar. In a crew member's quarters, the **Service** tab becomes inspection only: it shows the tools the ship resolves for them, their explicit grants and restrictions, and where each skill and mesh request comes from, with no switches. **Manage access in Personnel** opens Personnel at that crew member.

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-07

| | |
|---|---|
| Issue | #1366 (AD-1312), program #1360. The PR says `Refs #1366.` and closes nothing: S1a is the first of five cuts. |
| Plan | `prompts/ad-1312-plan-contextual-crew-knowledge-and-administration.md` (P-D1 to P-D15, the drift of section 8, the backend requests R1 to R6). **This file keeps the name the request gave S1; its content is S1a** (P-D1: step 1 is cut into S1a, the crew journey, and S1b, the record panels). |
| Status | **Built (2026-12-07 to 2026-12-12).** M0 to M4a are done and reviewed; section 27 records the commits and the review rounds, and section 28 records where the build departed from this contract, the campaign of record, the run series and the follow-ups F165 to F170. |
| Verified against | `f27d46aa734bc4d7880cebdbde261593ff2ccdb8` (the merge of #2093), 2026-12-07, with Read, Grep, Glob, `git` and `gh` (section 25). No test, build or install was run. |
| Numbering | No new AD: the slice is AD-1312's. AD ceiling **AD-1431** (`scripts/ad_ceiling.py`, 2026-12-07, from GitHub issue titles: 1678 issues, not truncated; next AD-1432). No BF. New follow-ups start at **F164** (the plan files F154 to F163; #2034 holds F1 to F153). |
| Estimated tests | **51 new Vitest cases** in 10 files (section 6). **4 pin changes** (section 5.5). **1 new isolated Playwright spec**, 4 tests in 2 projects (8 runs), on a new config pair on port **5215**. |
| Scope | `ui/` only. Production files: `utils/resourceState.ts` (additive), `store/useStore.ts`, `store/types.ts`, `components/CrewRosterPanel.tsx`, `components/presence/PresenceDot.tsx`, `components/profile/CapabilityPanel.tsx`, `components/profile/ProfileServiceTab.tsx`, `components/personnel/CrewPersonnelConsole.tsx`; new `components/ui/ResourceStatus.tsx`, `components/crew/crewTruth.ts`, `components/crew/crewSearch.ts`. No backend change, dependency, CSS file, HTTP route or storage key. |

---

## 0. The slice (quotable)

> AD-1312 slice 1a: find a collaborator, and tell unknown from none.
>
> **Find a crew member.** The **Crew** list has a search field. Type part of a name, a post, a department, a rank or the title of someone's open work, and the list narrows to them.
>
> **Honest when it does not know.** If the crew list cannot be read, the list says so and offers Retry, instead of "Loading..." for ever. A crew member with no presence reading shows "Availability unknown", not "Offline". "Working" now reads "Recently active", because the ship only knows that an operation finished in the last minute or so. The trust bars are gone from the list: the ship cannot yet say whether a trust score was measured or is a starting value.
>
> **Look without changing anything.** In a crew member's quarters, the **Service** tab shows the tools the ship resolves for them, their explicit grants and restrictions, and where each skill and request comes from. It has no switches. **Manage access in Personnel** opens Personnel with that crew member selected, where the switches still are.

---

## 1. Problem (anchors read at `f27d46aa`)

1. **The roster waits for ever on a failed read.** `openCrewManifest` sets nothing when the read is not OK or throws (`ui/src/store/useStore.ts:1939-1957`); `crewManifest` stays `null`, and the roster shows "Loading..." (`ui/src/components/CrewRosterPanel.tsx:201-205`). The route answers 503 when the ontology is absent (`src/probos/routers/ontology.py:62-63`).
2. **Absent presence reads "Offline", and "Working" claims more than the route.** The roster reads `presence[entry.agentId] ?? 'offline'` (`CrewRosterPanel.tsx:220`), and a failed presence read is swallowed (`useStore.ts:1961-1969`). The route returns a state for every crew agent in the registry (`src/probos/routers/crew.py:211-230`), so absence means a failed read, a boot without a registry (`:183-185`) or a manifest entry with no registered crew agent, such as an unfilled post (`src/probos/ontology/service.py:538`). `working` is "an honest recent-activity proxy ... NOT a true in-flight flag" (`crew.py:174-177`), and `PresenceDot` labels it "Working" (`ui/src/components/presence/PresenceDot.tsx:14-19`).
3. **The trust bar cannot be honest.** The roster draws `trustScore` as a bar (`CrewRosterPanel.tsx:323-338`). The manifest always sends a number: the network's score, the prior for an agent with no record (`src/probos/consensus/trust.py:1017-1022`), or a 0.5 the server writes when there is no network, no agent id, or the read raises (`service.py:547-558`). The UI adds a second default, `e.trust_score ?? 0.5` (`useStore.ts:1951`), which the real route never triggers (plan, section 8, row 1).
4. **No way to find a person by what they do.** The roster filters by department chip only (`CrewRosterPanel.tsx:102-104,179-197`).
5. **The quarters' Service tab is a permission switchboard.** It mounts `CapabilityPanel` (`ui/src/components/profile/ProfileServiceTab.tsx:140`), whose rows are On/Off buttons that write at once, with no confirmation and no scope shown (`ui/src/components/profile/CapabilityPanel.tsx:117-131,161-178,238-267`). Its "TOOLS" list is explicit grants only (`src/probos/routers/agents.py:1264-1277`), so an agent whose tools come from rank defaults reads "No tools wired into this agent's context" (`CapabilityPanel.tsx:288-292`), a false ceiling. Meanwhile `GET /api/crew/{id}/record` already returns `tools`, the tools the agent holds at read access or more, resolved through the real permission chain (`src/probos/acm.py:528-552`), and no HXI surface renders it (absence 3).
6. **Personnel's roster shows a failed read as an empty crew.** A failed `/api/crew/roster` read becomes `[]` and "No crew aboard." (`ui/src/components/personnel/CrewPersonnelConsole.tsx:91-101,371-374`). Personnel cannot be opened at a given crew member: `openPersonnelConsole` takes no argument (`useStore.ts:854,2613`) and the selection is local state (`CrewPersonnelConsole.tsx:75`).

---

## 2. Solution

- **One status view (P-D4).** `ResourceStatus`, extracted from Records' local `ResourceBoundary` (`ui/src/components/KnowledgeBrowserPanel.tsx:23-53`) with its strings unchanged. S1a mounts it in five places: the roster's crew list, the roster's availability, the Service tab's tool access, the Service tab's capabilities, and Personnel's roster. Records keeps its own until S2.
- **A thrown read that says why.** `utils/resourceState.ts` gains `ResourceReadError` and `readResource`, so a fetcher can reject with the status `classifyResourceResponse` already computes (`resourceState.ts:62-85`). Additive.
- **Two pure helpers.** `crew/crewTruth.ts` (trust from the wire, presence display, provenance words, tool access from a record, the rank labels) and `crew/crewSearch.ts` (name, post, department, rank and open work).
- **The roster.** The manifest and presence reads go through `requestResource` into two store resources; the existing `crewManifest` and `presence` fields stay as projections, so every consumer and test that seeds them keeps working. A labelled search field sits after the department chips. No trust bar (P-D11). Unfilled posts say so.
- **Inspection.** `CapabilityPanel` gains `mode`, default `'edit'`: Personnel is byte-identical. The Service tab passes `'inspect'`: plain rows, provenance in words, no button, no write. Above it, **Tool access** lists the record's resolved `tools` (P-D14), and **Manage access in Personnel** opens Personnel at that crew member.
- **Personnel.** Its roster read gets a status; `openPersonnelConsole(agentId?)` sets a one-shot preselect the console consumes once its roster is read.

Heavier designs rejected:

| Rejected | What it would add | Why S1a does not need it |
|---|---|---|
| Switch the band roster to `/api/crew/roster` (which includes unbilleted crew) | One roster source for the band and Personnel | It changes the band destination's data source, and with it the manifest-shaped fixtures of eight AD-1308 specs. F154 records the gap; the empty text points to Personnel. |
| A trust bar captioned "reported, not necessarily measured" | Keeps the visual | The caption would be the only honest part. Until R6 the bar cannot tell evidence from a prior (plan P-D11). |
| A store-wide `ResourceState` for the capabilities and record reads | Caching across opens | Both are per-agent, per-open reads with injected fetchers in tests; component state is enough, and the injection contract (`deps.fetchCapabilities`) stays. |
| Persist the roster's search text | Search survives a reload | A new storage key (P-D15). |
| Tool names for the resolved list from the Ship's Locker catalog | Names instead of ids | A third read for one label; R1 asks for names with the effective permission (F164). |

---

## 3. Decisions (S1a-specific; recorded on #1366 as "decided by the Architect")

| # | Decision | Reason |
|---|---|---|
| S1a-D1 | The scope is the plan's S1a row; S1b, S2, S3 and S4 are out (section 11). | P-D1. |
| S1a-D2 | **`ResourceStatus` renders nothing for `idle` and `ready`.** For `empty` it renders `emptyText`, else `resourceMessage('empty')`. For `loading`, `disabled`, `unauthorized`, `unavailable` and `failed` it renders `${label}: ${resourceMessage(status)}` followed by the refreshing, stale and time parts exactly as `KnowledgeBrowserPanel.tsx:31-36` writes them, and a Retry `IconButton` labelled `Retry ${label}` only when `retryable` and `onRetry` are both set. `role="status"`, `aria-label={`${label} status`}`. | One wording for the HXI; S2 migrates Records onto it without changing a string. `unauthorized` is never retryable (`resourceState.ts:46`), so access is never offered as a retry. |
| S1a-D3 | **`ResourceReadError` and `readResource` are additive exports of `resourceState.ts`.** `readResource(url, validate, signal?, fetchImpl?)` runs `requestResource` from an idle state; it resolves the data for `ready`, rejects with `ResourceReadError(status)` for `disabled`, `unauthorized`, `unavailable` or `failed`, and rejects with `ResourceReadError('failed')` when aborted. `readErrorStatus(error)` returns the error's status, or `'failed'` for any other value. No existing export changes. | A fetcher injected as `(agentId) => Promise<Data>` (the existing `deps` pattern) can still report why it failed. |
| S1a-D4 | **Store additions:** `crewManifestResource`, `presenceResource` (both `ResourceState`, initially idle), `personnelConsoleAgentId: string \| null`, `clearPersonnelPreselect()`, and `openPersonnelConsole(agentId?: string)`. `crewManifest` and `presence` stay, as projections written only on `ready` or `empty`. A failed read keeps the previous projection, and the resource marks it stale (`failedResource`, `resourceState.ts:39-48`). `closeCrewManifest` aborts an in-flight manifest read. | Every reader of `crewManifest` (`CrewRosterPanel.tsx:52`) and `presence` (`CrewRosterPanel.tsx:55`, `workstation/CodeWorkstation.tsx:129`) and every test that seeds them is unchanged. |
| S1a-D5 | **Trust and rank:** `CrewManifestEntry.trustScore` becomes `number \| null`, mapped by `trustFromWire` (a finite number, else `null`). The roster draws no trust bar. `rank` maps to `''` when not a string, and an empty rank draws no badge. The roster's header comment drops "trust" (`CrewRosterPanel.tsx:4`). | P-D11; plan section 8, row 1. Nothing else reads `trustScore` (absence 4). |
| S1a-D6 | **Search** is component state, placed **after** the department chips, so the Tab order Close, ALL, the chips stays as two pinned tests have it (`CrewRosterPanel.keyboard.ad1308s2b.test.tsx:82-86`, `CrewRosterPanel.lifecycle.ad1308s3a.test.tsx:93`). It matches, case-insensitively, on callsign, post, department, the rank's wire value and its label, and the titles of work items whose `assigned_to` is the agent and whose status is `open` or `in_progress` (the record route's own definition, `crew.py:282`). With `workItems === null` (`useStore.ts:501,1655`) work is not searched, and the description says so. The query and the department chip combine. | The issue's acceptance 1: find a collaborator "by name/role/work". No new read. |
| S1a-D7 | **Availability display:** `PresenceDot` accepts `PresenceState \| 'unknown'`. `unknown` is a hollow dim ring labelled "Availability unknown", not pulsing. `working` is labelled "Recently active", with title "An operation completed within the presence window; not a live work signal". The wire type `PresenceState` (`store/types.ts:1116`) is unchanged. A manifest entry with an empty `agentId` draws no dot and reads "Not filled". | P-D13. `data-presence` keeps the wire value, so nothing keyed on it changes. |
| S1a-D8 | **`CapabilityPanel` mode.** The component becomes a switch: `mode === 'inspect'` renders a new `CapabilityInspect`; anything else renders today's body, renamed `CapabilityEditor`, with no change to its JSX, strings, fetcher or test ids. `fetchCapabilities` and `setCapability` exports are unchanged. `CapabilityInspect` loads through `deps?.fetchCapabilities ?? readCapabilities` (a new export that reads the same route with `readResource`), shows failures through `ResourceStatus` labelled "Capabilities", and renders rows with no button and no handler. | P-D2. Personnel's Service Record (`ServiceRecord.tsx:332`) and every `CapabilityPanel.test.tsx` case stay as they are. The injected fetcher keeps `ProfileServiceTab.test.tsx:57-61` valid. |
| S1a-D9 | **Tool access** is a section of `ProfileServiceTab.tsx`, loaded through `deps?.fetchToolAccess ?? readToolAccess`. `readToolAccess(agentId)` reads `GET /api/crew/{encoded id}/record` with `readResource` and returns `toolAccessFromRecord(record)`: the `tools` array's strings, or `null` when the key is absent. The list shows tool ids, sorted. | P-D14. The ids are what the route returns (`acm.py:538-549`); names wait for R1 (F164). |
| S1a-D10 | **Manage access in Personnel** is a `Button` that calls `useStore.getState().openPersonnelConsole(agentId)`. Personnel consumes the preselect when its roster read is `ready` or `empty`: a listed agent is selected and the Roster view shown; an unlisted one shows a one-line note; either way `clearPersonnelPreselect()` runs. With no argument, `openPersonnelConsole()` opens as today and clears any stale preselect. | The hand-over keeps the edit surface where it is (P-D2), and the call goes through the existing opener (`bridge/stations.tsx:130` passes no argument; absence 5). |
| S1a-D11 | **Personnel's roster read** uses `requestResource` with a local `ResourceState` and `AbortController`. A failure shows `ResourceStatus` labelled "Personnel roster" with Retry. A successful empty read still says "No crew aboard." | Problem 6. The route answers `[]` itself only without a registry (`crew.py:57-59`). |
| S1a-D12 | **Not in S1a:** no guard-test extension, no storage key, no change to `AgentProfilePanel.tsx`, `ServiceRecord.tsx`, `ProfileHealthTab.tsx` or `CoEditPanel.tsx`, and no backend file. | Section 11. |

---

## 4. Contracts

### 4.1 `ui/src/utils/resourceState.ts` (additive; S1a-D3)

```ts
export type ReadFailure = 'disabled' | 'unauthorized' | 'unavailable' | 'failed';

export class ResourceReadError extends Error {
  readonly status: ReadFailure;
  constructor(status: ReadFailure) { super(`resource ${status}`); this.name = 'ResourceReadError'; this.status = status; }
}

export function readErrorStatus(error: unknown): ReadFailure;   // ResourceReadError -> its status; anything else -> 'failed'

export async function readResource<Data>(
  url: string, validate: (payload: unknown) => payload is Data,
  signal?: AbortSignal, fetchImpl: typeof fetch = fetch,
): Promise<Data>;                                                // ready -> data; empty is impossible (isEmpty is () => false)
```

### 4.2 `ui/src/components/ui/ResourceStatus.tsx` (new; S1a-D2)

```ts
export interface ResourceStatusProps {
  label: string;                                  // "Crew list", "Availability", "Tool access", "Capabilities", "Personnel roster"
  state: Pick<ResourceState<unknown>, 'status' | 'refreshing' | 'stale' | 'observedAt' | 'lastSuccess' | 'retryable'>;
  onRetry?: () => void;
  emptyText?: string;
}
export function ResourceStatus(props: ResourceStatusProps): React.JSX.Element | null;
```

The retry glyph is the SVG of `KnowledgeBrowserPanel.tsx:41-43`, inside `IconButton` (`ui/src/components/ui/IconButton.tsx:8`).

### 4.3 `ui/src/components/crew/crewTruth.ts` and `crewSearch.ts` (new)

```ts
// crewTruth.ts
export const RANK_LABELS: Record<string, string>;   // moved unchanged from CrewRosterPanel.tsx:26-31
export type PresenceDisplay = PresenceState | 'unknown';
export function trustFromWire(value: unknown): number | null;
export function presenceOf(presence: CrewPresenceMap, agentId: string): PresenceDisplay | null;  // '' -> null; missing -> 'unknown'
export type ProvenanceAxis = 'tool' | 'skill' | 'mesh';
export function provenanceWord(source: string | undefined, axis: ProvenanceAxis): string;       // section 4.6, W14
export function toolAccessFromRecord(record: unknown): string[] | null;                          // strings of record.tools, sorted; absent or not an array -> null

// crewSearch.ts
export const ACTIVE_WORK_STATUSES: readonly string[];   // ['open', 'in_progress'] (crew.py:282)
export interface CrewSearchResult { entries: CrewManifestEntry[]; workSearched: boolean }
export function searchCrew(
  entries: readonly CrewManifestEntry[], query: string, workItems: readonly WorkItemView[] | null,
): CrewSearchResult;
```

### 4.4 Store (`useStore.ts`, `types.ts`; S1a-D4, S1a-D5)

- `types.ts:1111`: `trustScore: number | null;`.
- New state: `crewManifestResource: ResourceState<CrewManifestPayload>`, `presenceResource: ResourceState<CrewPresencePayload>`, `personnelConsoleAgentId: string | null`, initialised as `idleResource()` and `null` beside `crewManifest` and `presence` (`useStore.ts:1761-1764`) and `personnelConsoleOpen` (`:1756`).
- `CrewManifestPayload` is an object whose `manifest` is an array; `CrewPresencePayload` an object whose `presence` is an object. Entries map as today (`useStore.ts:1945-1953`) except `trustScore: trustFromWire(e.trust_score)` and `rank: typeof e.rank === 'string' ? e.rank : ''`. A presence value that is not one of the four wire states is dropped, so its agent reads as unknown.
- `openCrewManifest` and `fetchPresence` keep their signatures (`useStore.ts:801,804`). Both read through `requestResource` with a module-level `AbortController` each (the pattern of `knowledgeRequests`, `useStore.ts:2213,2229-2230`).
- `openPersonnelConsole: (agentId?: string) => void` sets `personnelConsoleOpen: true` and `personnelConsoleAgentId: agentId ?? null`; `clearPersonnelPreselect: () => void` sets it to `null`.

### 4.5 Components

- **`CrewRosterPanel.tsx`.** Reads `crewManifestResource` and `presenceResource`. Under the chips: `<Field label="Find crew" description={…}>` with an `<input type="search">` taking the control props, then `ResourceStatus` for "Availability" (`onRetry={fetchPresence}`), then the list. The list renders rows from `crewManifest` whenever it is not `null`. `ResourceStatus` "Crew list" (`onRetry={openCrewManifest}`, `emptyText` W3) shows for every non-ready status; when `crewManifest` is `null` and the resource is idle, nothing renders. A query that leaves no rows shows W8 in a `role="status"` line. Rows: no trust bar; a rank badge only when `rank` is not empty, with `data-testid="crew-row-rank"`; the presence dot from `presenceOf`; "Not filled" after the post when `agentId` is empty. A row stays a `Button` holding phrasing content only (`CrewRosterPanel.keyboard.ad1308s2b.test.tsx:107-109`).
- **`PresenceDot.tsx`** (S1a-D7).
- **`CapabilityPanel.tsx`** (S1a-D8). `CapabilityInspect`'s root keeps `data-testid="capability-panel"` and adds `data-mode="inspect"`. Sections, in order: explicit tools, skills, serves, can request. Each row is a `div` holding the name, the origin label (as today), and the provenance word.
- **`ProfileServiceTab.tsx`.** Props unchanged; `deps` gains `fetchToolAccess?: (agentId: string) => Promise<string[] | null>`. Order: the heading "SERVICE CONFIGURATION" (kept, P-D10), the paragraph W9, the **Manage access in Personnel** button, Tool access (W10 to W12), `<CapabilityPanel agentId={agentId} deps={deps} mode="inspect" />`, `InstructionsSection` (unchanged).
- **`CrewPersonnelConsole.tsx`** (S1a-D10, S1a-D11). Only the roster read, the roster pane's status, and the preselect effect change. Header, view tabs, layout and the record pane are untouched.

### 4.6 Wording: every new string, its field and its limit (acceptance, P-D12)

A string that claims more than its field fails review. "Field" is the route field the string is derived from.

| # | String | Where | Field (anchor) | Limit it must keep |
|---|---|---|---|---|
| W1 | "Crew list: Loading." | roster | resource status (`resourceState.ts:123`) | none |
| W2 | "Crew list: Unavailable. Retry the request." / "Request failed. Retry the request." / "Access denied. Request appropriate access." / "Disabled. Review configuration with the operator." | roster | HTTP status through `classifyResourceResponse` (`resourceState.ts:62-85`); manifest 503 (`ontology.py:62-63`) | says nothing about the crew |
| W3 | "No crew listed. Crew without a billet are listed in Personnel." | roster, `empty` | `manifest: []` (`ontology.py:77-82`) | the manifest skips agent types with no assignment (`service.py:525-528`) |
| W4 | "Online", "Recently active" (title: "An operation completed within the presence window; not a live work signal"), "In a meeting", "Offline", "Availability unknown" | `PresenceDot` | `presence[agent_id]` (`crew.py:211-230`): not alive → offline (`:215-217`); meeting → in_meeting (`:218-220`); `last_active` within the window → working (`:221-227`); absent → unknown | "Recently active" is not current work (`crew.py:174-177`); "unknown" is not offline |
| W5 | "Availability: Request failed. Retry the request. Stale: showing last successful result. <time>" (and the other statuses) | roster | `presenceResource` | the dots show the last successful read |
| W6 | "Not filled" | roster row | `agent_id: ""` (`service.py:538`) | an assignment with no agent; nothing about a person |
| W7 | Label "Find crew"; description "By name, post, department, rank or current work." or, with `workItems === null`, "By name, post, department or rank. Current work is not loaded, so it is not searched." | roster | manifest fields; `workItems` (`useStore.ts:501`), statuses `open` and `in_progress` (`crew.py:282`) | work means open or in-progress items this HXI has loaded |
| W8 | "No crew match “<query>”." | roster | the search result | none |
| W9 | "What this crew member can use and request, as the ship's records report it. Nothing here changes access; use Personnel for that." | Service tab | none (a description) | no claim of completeness |
| W10 | "TOOL ACCESS (n)"; "Tools at read access or higher, as the service record resolves them from rank, department and explicit grants. The permission level and the deciding rule are not reported here." | Service tab | `record.tools` (`acm.py:528-550`); `check_permission(..., READ)` is "at least READ" (`tools/registry.py:343-360`) | no level, no layer, not what a given turn offers |
| W11 | "Tool access not reported." | Service tab | `tools` absent: no tool registry, or the resolution raised (`acm.py:532,551-552`) | not "no tools" |
| W12 | "Tool access: <W2 messages>" | Service tab | `/api/crew/{id}/record`: 503 without the ACM (`crew.py:254-256`), 404 for an unknown agent (`:258-261`) | says nothing about the tools |
| W13 | "EXPLICIT TOOL GRANTS AND RESTRICTIONS (n)"; empty: "No explicit tool grants or restrictions were returned." | inspect | `capabilities.tools` (`agents.py:1259-1277`) | explicit grants only; an absent permission store also returns `[]` (`:1261-1263`), hence "were returned" |
| W14 | Tool rows: "Granted explicitly · <permission>", "Restricted · <permission>". Skill rows: "Granted explicitly", "From department and rank", "Restricted". Mesh rows: "Granted explicitly", "Default (no explicit decision)", and "Disabled for this crew member" when `granted === false`. A missing or unknown source: "Source not reported". | inspect | `source` and `permission` (`agents.py:1272-1274`); skills `grant` or `dept_default` from `effective_entries_for_agent(department, min_rank)` (`:1294-1304`) and restrictions (`:1310-1320`); mesh `grant`, `restriction`, or `role_default` for `no_opinion` (`:1339-1344`) | "Default" claims no role rule; it means no explicit decision (`agents.py:1336-1338`) |
| W15 | "SKILLS (n)" (kept); empty "No skills returned." | inspect | `capabilities.skills`; `[]` without a catalog (`agents.py:1281-1283`) | not "no skills" |
| W16 | "CAPABILITIES — SERVES (n)" (kept); empty "Serves no mesh intents of its own." | inspect | `served` (`agents.py:1329-1332,1341`) | no claim about how the agent works |
| W17 | "CAPABILITIES — CAN REQUEST (n)" (kept); sub-line "Ship-wide mesh intents this crew member may request; served by other crew or pools."; empty "No mesh intents returned." | inspect | `mesh_intents` with `served` false (`agents.py:1349-1385`) | no "Disable to block" instruction (there is no control) |
| W18 | "Capabilities: <W2 messages>" | inspect | `/api/agent/{id}/capabilities`: 404 for an unknown agent (`agents.py:1255-1257`) | none |
| W19 | "Manage access in Personnel" | Service tab | none | it opens; it does not grant |
| W20 | "Personnel roster: <W2 messages>"; preselect miss: "The crew member you came from is not in the Personnel roster." | Personnel | `/api/crew/roster` (`crew.py:37-59`) | none |
| W21 | "No crew aboard." (unchanged) | Personnel, `empty` | `crew: []` (`crew.py:57-59`) | unchanged |

---

## 5. Implementation sections

### Section 1 (M1): the shared pieces
`resourceState.ts` additions (4.1); `ResourceStatus.tsx` (4.2); `crewTruth.ts` with `RANK_LABELS` moved, `CrewRosterPanel.tsx` importing it; `crewSearch.ts` (4.3); `PresenceDot.tsx` (S1a-D7). Tests 6.1 to 6.5.

### Section 2 (M2): the roster
`types.ts:1111`; the store's manifest and presence resources (4.4); `CrewRosterPanel.tsx` (4.5); pin P1. Tests 6.6, 6.7.

### Section 3 (M3): inspection and the hand-over
`CapabilityPanel.tsx` (S1a-D8), `ProfileServiceTab.tsx` (S1a-D9, W9 to W19), the store's Personnel opener (4.4), `CrewPersonnelConsole.tsx` (S1a-D10, S1a-D11); pins P2 to P4. Tests 6.8 to 6.10.

### Section 4 (M4): the browser spec, the series, mutation and docs
Section 9's config pair and spec; section 13's M4 row; section 14; section 17.

### 5.5 Pin changes (update, never delete; record the reason inline as a comment on the case or line)

| # | File | Today | After | Reason |
|---|---|---|---|---|
| P1 | `src/components/__tests__/CrewRosterPanel.presence.test.tsx:62-74` | `it('renders offline for an agent absent from the presence map'` … `data-presence === 'offline'` | `it('renders availability unknown for an agent absent from the presence map'` … `data-presence === 'unknown'` and the dot's accessible name is "Availability unknown" | S1a-D7, P-D13: absence is a failed read, a registry-less boot or an unregistered entry (`crew.py:183-185,211-230`), never evidence of offline. |
| P2 | `src/components/personnel/CrewPersonnelConsole.test.tsx:58` | `toHaveBeenCalledWith('/api/crew/roster')` | `toHaveBeenCalledWith('/api/crew/roster', expect.objectContaining({ signal: expect.any(AbortSignal) }))` | S1a-D11: `requestResource` passes a signal (`resourceState.ts:109`). Same route. |
| P3 | `src/components/personnel/CrewPersonnelConsole.test.tsx:114-120` | `it('8. degrades to an empty roster when the fetch fails'` … `findByText('No crew aboard.')` | `it('8. a failed roster read shows a failure, not an empty crew'` … `findByText('Personnel roster: Request failed. Retry the request.')`, and `queryByText('No crew aboard.')` is null | S1a-D11: the mock answers 500, which the route never sends for an empty crew (`crew.py:57-59`). |
| P4 | `src/components/profile/__tests__/ProfileServiceTab.test.tsx:38-43` and `:51` | `deps()` has `fetchCapabilities` and `fetchInstructions`; `toContain('TOOLS (1)')` | `deps()` adds `fetchToolAccess: vi.fn(async () => ['file_reader'])`; `:51` becomes `toContain('EXPLICIT TOOL GRANTS AND RESTRICTIONS (1)')` | S1a-D8, S1a-D9: the tab is in inspect mode, whose tools heading names what the list is (W13); the new fetcher keeps the file hermetic. `:48` ("SERVICE CONFIGURATION"), `:52`, `:54` and `:57-61` stay true. |
| P5 | none else | | | Any other failure is a finding: stop and return it. Expected unchanged and run in M2 or M3: `CrewRoster.bridge.test.tsx`, `CrewRosterPanel.keyboard.ad1308s2b.test.tsx`, `CrewRosterPanel.lifecycle.ad1308s3a.test.tsx`, `PresenceDot.test.tsx` (its `?raw` read checks emoji only, `:13,63`), `CapabilityPanel.test.tsx` (edit mode), `ServiceRecord.test.tsx`, `IntentSurface.commandPalette.test.tsx`, `IntentSurface.crewPalette.ad1308.test.tsx`, `closedSurfaces.ad1202.test.tsx`, `dockedPanels.ad1308s2b.test.tsx`, `singleEntry.guard.ad1308.test.ts`, `hostLifecycle.ad1308s3a.test.tsx`, `hostPaths.ad1308s2.test.tsx`, `navigationPaths.ad1308.test.tsx`, `CodeWorkstation.test.tsx`, `CoEditPanel.test.tsx`, and the `KnowledgeBrowserPanel` tests (the extracted strings must still match Records). |

**`?raw` source-scan tests** (the grep of section 25, row 20): `PresenceDot.test.tsx:13` reads `PresenceDot.tsx` for emoji only, and S1a adds no emoji. `singleEntry.guard.ad1308.test.ts:9-12` reads every production source for the three room initializers; S1a calls none. `AgentProfilePanel.ad1074a.test.tsx:5` reads `AgentProfilePanel.tsx`, which S1a does not change. `convertedAreas.guard.test.ts:14-22` reads Bridge files only. No `?raw` test reads a line S1a changes.

---

## 6. Vitest tests (named cases)

### 6.1 `src/utils/__tests__/resourceState.read.ad1312s1a.test.ts` (3; M1)
1. `readResource resolves the validated payload of a 200`.
2. `it rejects with ResourceReadError('unavailable') for a 503 without JSON, and with the envelope's state ('disabled') when the body carries one`.
3. `it rejects with 'unauthorized' for a 403 and 'failed' for a payload the validator refuses; readErrorStatus(new Error('x')) is 'failed'`.

### 6.2 `src/components/ui/__tests__/ResourceStatus.ad1312s1a.test.tsx` (5; M1)
1. `idle and ready render nothing`.
2. `loading renders "<label>: Loading." in a status named "<label> status"`.
3. `unavailable with onRetry renders "Retry <label>", which calls onRetry; unauthorized renders no Retry even with onRetry`.
4. `empty renders emptyText when given, else "No results."`.
5. `a stale failure renders the Records strings: "Stale: showing last successful result." and a <time> whose dateTime is the ISO form of observedAt`.

### 6.3 `src/components/crew/__tests__/crewSearch.ad1312s1a.test.ts` (7; M1)
1. `an empty or blank query returns every entry`.
2. `it matches the callsign without regard to case`.
3. `it matches the post`.
4. `it matches the department`.
5. `it matches the rank by wire value and by label ("commander" and "CMDR")`.
6. `it matches the title of an open or in-progress work item assigned to the agent, not a done one and not one assigned to another agent`.
7. `with workItems null, work never matches and workSearched is false`.

### 6.4 `src/components/crew/__tests__/crewTruth.ad1312s1a.test.ts` (4; M1)
1. `trustFromWire keeps a finite number and gives null for undefined, null, NaN and "0.5"`.
2. `presenceOf gives null for an empty agent id, 'unknown' for a missing one, and the state for a present one`.
3. `provenanceWord gives W14's words for each axis and "Source not reported" for undefined and "other"`.
4. `toolAccessFromRecord gives the sorted strings of tools, drops non-strings, and gives null for a missing key or a non-array`.

### 6.5 `src/components/presence/__tests__/PresenceDot.unknown.ad1312s1a.test.tsx` (2; M1)
1. `unknown renders data-presence "unknown", is named "Availability unknown" and does not pulse`.
2. `working is named "Recently active", carries the W4 title and still pulses`.

### 6.6 `src/components/__tests__/CrewRosterPanel.states.ad1312s1a.test.tsx` (7; M2)
Real store; `fetch` stubbed per case with `vi.stubGlobal`; both stores' fields reset in `afterEach`.
1. `a 503 manifest read shows "Crew list: Unavailable. Retry the request." and never "Loading..."; Retry reads again and a 200 then lists the crew`.
2. `a thrown manifest read shows the same unavailable status`.
3. `an empty manifest shows W3`.
4. `an entry without trust_score maps to trustScore null, and no row holds an element whose width style is a percentage`.
5. `an entry with agent_id "" reads "Not filled" and has no presence dot; an entry with rank "" has no crew-row-rank badge`.
6. `with presence {} a listed agent's dot is unknown; with presence offline it is offline`.
7. `a presence read that fails after a successful one keeps the dots and shows the Availability status with "Stale"`.

### 6.7 `src/components/__tests__/CrewRosterPanel.search.ad1312s1a.test.tsx` (5; M2)
1. `the search field is named "Find crew", is described by W7, and Tab reaches it after Close, ALL and the chips`.
2. `typing a post narrows the rows, and a department chip and the query combine`.
3. `a query with no match shows W8 in a status`.
4. `with work items seeded, a work title finds its assignee and the description names current work`.
5. `with workItems null the description says current work is not searched`.

### 6.8 `src/components/profile/__tests__/CapabilityPanel.inspect.ad1312s1a.test.tsx` (8; M3)
1. `inspect mode renders no element with aria-pressed and no cap-toggle- or mesh-toggle- test id`.
2. `clicking every element and pressing Enter and Space on every focusable one calls setCapability zero times and fetch with no POST`.
3. `rows carry W14's words: a tool grant with its permission, a restriction, a department skill, a default mesh request`.
4. `the explicit tools heading is W13; an empty list reads W13's empty text and never "No tools wired"`.
5. `a mesh request with granted false reads "Disabled for this crew member"`.
6. `no served intent reads "Serves no mesh intents of its own." and never "works through its skills"`.
7. `a fetcher rejecting with ResourceReadError('unavailable') shows W18 with a Retry that fetches again; 'unauthorized' shows no Retry`.
8. `without a mode prop the panel renders today's toggles (edit is the default)`.

### 6.9 `src/components/profile/__tests__/ProfileServiceTab.inspect.ad1312s1a.test.tsx` (5; M3)
1. `the tab mounts the panel in inspect mode (data-mode "inspect", no aria-pressed), and its paragraph is W9`.
2. `Tool access lists the record's tools with the W10 limit sentence`.
3. `a record without tools reads "Tool access not reported."`.
4. `fetchToolAccess rejecting with ResourceReadError('unavailable') shows W12, and the explicit list still renders`.
5. `Manage access in Personnel calls openPersonnelConsole("ezri") once`.

### 6.10 `src/components/personnel/__tests__/CrewPersonnelConsole.preselect.ad1312s1a.test.tsx` (5; M3)
1. `openPersonnelConsole("agent-worf") opens the console, and once the roster arrives Worf's record pane shows and the preselect is cleared`.
2. `a preselect missing from the roster selects nothing, shows W20's note and is cleared`.
3. `openPersonnelConsole() with no argument selects nothing and leaves the preselect null`.
4. `a 503 roster read shows "Personnel roster: Unavailable. Retry the request.", and Retry reads again`.
5. `a preselect set while the console is open with its roster selects that agent without a second roster read`.

---

## 7. What jsdom proves and what only a browser proves

| Property | jsdom | Browser (section 9) |
|---|---|---|
| A failed read is not empty and not "Loading..." for ever | 6.6-1, 6.6-2, 6.9-4, 6.10-4 | C2, C4 |
| Inspection writes nothing | 6.8-1, 6.8-2 | C1: no request with method POST is delivered or denied during the whole journey |
| Find a person by post or department | 6.3, 6.7 | C1, through the real band |
| Availability unknown, Recently active, Not filled | 6.5, 6.6-5, 6.6-6 | C3 |
| The hand-over lands on the person | 6.10-1 | C1: the real button, the real Personnel console |
| Layout of Personnel at 390 | not shown | C1 reports it only (F156) |

---

## 8. Hazards

- **Tab order pins.** The search field must come after the chips (S1a-D6).
- **A row is a `Button`.** It may not hold a `div` or another control (`CrewRosterPanel.keyboard.ad1308s2b.test.tsx:107-109`). "Not filled" is a `span`.
- **`fetchPresence` has two callers.** The roster polls every 10 s (`CrewRosterPanel.tsx:58-63`) and the code workstation reads it (`CodeWorkstation.tsx:129-131`). Its signature and its "unchanged on failure" projection keep both.
- **Seeded tests.** Tests seed `crewManifest` and `crewManifestOpen` with no resource. With the resource idle, the roster lists the seeded rows and shows no status (4.5).
- **The record route on the profile path.** `ProfileServiceTab` now reads `/api/crew/{id}/record` while a room is open. Every spec that opens the Service tab must stub it; only C1 and C4 do.
- **Personnel at 390.** The console's floating default rectangle is off-screen at 390 (F156). C1 asserts the record pane's DOM text at 390 and reports its geometry; it does not assert visibility there.
- **The `PresenceDot` relabel reaches `AgentAvatarBadge` and `CoEditPanel`.** No test pins the old labels (absence 6).

---

## 9. The browser spec (`ui/e2e/ad1312s1a-crew.spec.ts`)

**Config pair.** `ui/playwright.ad1312s1a.config.ts` and `ui/vite.ad1312s1a.config.ts`, cloned from 3e's pair (`ui/playwright.ad1308s3e.config.ts:1-44`, `ui/vite.ad1308s3e.config.ts:1-18`), with these changes: env `PROBOS_AD1312S1A_PORT`, default **5215**, and its error text; `testMatch: 'ad1312s1a-crew.spec.ts'`; `outputDir: './test-results/ad1312s1a'`; the vite config name in `webServer.command`; and **two projects**, `w390` at 390x844 and `w1440` at 1440x900, both `isMobile: false, hasTouch: false`. Everything else is kept: `workers: 1`, `retries: 0`, `reuseExistingServer: false`, `serviceWorkers: 'block'`, `permissions: []`, `strictPort: true`, `proxy: {}`.

**Setup.** Copy 3a's spec setup: `assetPaths()`, `attachJson`, `reportOnly`, the `beforeEach` and `afterEach` (`ui/e2e/ad1308s3a-lifecycle.spec.ts:196-232`), `openApp` (`:285-293`) and `openFromBand` with its helpers (`:429-440`). Crew: `EZRI` and `KIRA` from `e2e/_helpers.ts:59,62`. Fixtures: 3a's first-load entries (`:153-170,184-185`) with `alpha` replaced by `ezri`, and:

- `GET /api/ontology/crew-manifest`: Ezri (science, post "Science Officer", rank `lieutenant`, `trust_score` 0.5, `agent_id` `ezri`), Kira (security, "Security Chief", `commander`, `kira`), and an unfilled post (callsign "Vacant", engineering, "Engineer", `ensign`, `agent_id` `""`).
- `GET /api/crew/presence`: `{ presence: { ezri: 'working' } }`.
- `GET /api/agent/ezri/profile` (3a's `telemetry.profile` shape, `:154`, with Ezri's id), `GET /api/agent/ezri/chat/history`.
- `GET /api/agent/ezri/capabilities`: one tool grant (`file_reader`, permission `read`, source `grant`), one skill (`dept_default`), one mesh intent (`role_default`, not served).
- `GET /api/agent/ezri/instructions`: the shape of `ProfileServiceTab.test.tsx:23-36`.
- `GET /api/crew/ezri/record`: `{ agent_id: 'ezri', callsign: 'Ezri', department: 'science', rank: 'lieutenant', tools: ['file_reader', 'web_search'], active_assignments: [] }`.
- `GET /api/crew/roster`: `{ crew: [Ezri, Kira], count: 2 }` in the roster shape of `CrewPersonnelConsole.test.tsx:12-36`.

Add a fixture only from an entry of `evidence.deniedHttp`, by its exact key (M0 measures the Service Record's own reads under Personnel).

**After every test:** 3a's assertions (`escapedHttp`, `escapedSockets` and `browserErrors` are each `[]`), plus **no key of `deliveries` or `deniedHttp` starts with `POST `, `PUT ` or `DELETE `**.

- **C1. `the crossing: band Crew, search, a person, their Service tab with no switches, and Manage access opens Personnel at them`.** `openApp`; `openFromBand(page, 'crew')`. Fill **Find crew** with `science`: the Ezri row is visible, the Kira row is not. Click the Ezri row: the room region named `Ezri` is visible. Click the room's **Service** tab. Inside `[data-testid="capability-panel"]`, `[aria-pressed]` has count 0, and `data-mode` is `inspect`. **TOOL ACCESS (2)** lists `file_reader` and `web_search`. Click **Manage access in Personnel**: `[data-testid="personnel-console"]` has no `inert` attribute, and `[data-testid="personnel-record-pane"]` contains `Ezri` (text, both widths). Report the record pane's bounding box and the viewport size with `reportOnly` (F156).
- **C2. `a crew list that cannot be read says so, and Retry recovers`.** The manifest fixture answers `fixtureStatus(503, { error: 'Ontology not initialized' })` on its first call and the C1 manifest afterwards. Open Crew from the band: "Crew list: Unavailable. Retry the request." is visible within 10 s and "Loading..." is not on the page. Click **Retry Crew list**: the Ezri row appears and the status is gone.
- **C3. `availability unknown, recently active and an unfilled post`.** Presence fixture `{ presence: { ezri: 'working' } }`. Open Crew: Ezri's dot is named "Recently active"; Kira's dot is named "Availability unknown"; the Vacant row is disabled, reads "Not filled", and holds no `[data-testid="presence-dot"]`.
- **C4. `tool access that cannot be read says so, and the explicit list still shows`.** The record fixture answers `fixtureStatus(503, { detail: 'Agent capital service not available' })`. Open Ezri's Service tab from the roster: "Tool access: Unavailable. Retry the request." is visible, and **EXPLICIT TOOL GRANTS AND RESTRICTIONS (1)** lists `file_reader`.

Expected: 4 tests in 2 projects, 8 runs. Screenshots are not committed.

---

## 10. Proof that nothing else moved

**On screen:** the roster's search field, statuses, availability labels and missing trust bars; the Service tab's read-only content and its button; Personnel's roster status and preselect. Nothing else.

**Unchanged, and shown by:** every existing test except the pins of 5.5; the M4 series of section 13; `CapabilityPanel`'s edit mode (`CapabilityPanel.test.tsx`, unchanged).

---

## 11. What does not change (do not build)

- `AgentProfilePanel.tsx`, `ServiceRecord.tsx`, `SkillCoverage.tsx`, `BehavioralMetricsPanel.tsx`, `ShipsLockerPanel.tsx` (S1b); `NotebooksPanel.tsx`, `KnowledgeBrowserPanel.tsx`, `knowledge/*` (S2); `settings/*` (S3); `ProfileHealthTab.tsx`, `CoEditPanel.tsx`, `StandingOrders.tsx`, `SkillManagement.tsx`, `ToolCertifications.tsx` (S4).
- `CapabilityPanel`'s edit mode, its exports and its POST.
- Every backend file, `desktop/`, every existing Playwright config and spec, `e2e/_helpers.ts`.
- No storage key, no destination kind, no host rule.

---

## 12. Data honesty

The roster shows what the crew manifest and the presence route return, and says when it could not read them. "Recently active" means an operation finished within the presence window; it is not a live work signal. The Service tab's tool access is the service record's resolution at read access or more; it does not show the permission level, the deciding rule, or what a given turn offers. The explicit list is what the capabilities route returned, which is empty when the permission store is absent. No trust is shown in the roster because the ship cannot yet say whether a score was measured (R6). The browser tests use a fixtured server.

---

## 13. Milestones (each a bounded Builder delegation)

Run everything from `ui/` in the build worktree. Never use `D:\ProbOS\ui`, never `--outDir`, and never the default `playwright.config.ts` (#2034 F56). Run `npm ci` and Playwright only when the orchestrator says the host is free; the orchestrator runs each browser config one at a time through its host-check wrapper. Run `npx tsc -b` after every milestone.

| M | Builds | Focused gate (new + immediate consumers) | Browser budget |
|---|---|---|---|
| M0 | nothing | Re-run section 25's commands at the build base. Every anchor of sections 1 and 4, every "Today" cell of 5.5 and every absence must hold, or stop and return the drift. `git diff --stat f27d46aa HEAD -- ui` may list only files outside S1a's footprint. | none |
| M1 | Section 1 | 6.1 to 6.5 (21); `PresenceDot.test.tsx`; the `KnowledgeBrowserPanel` tests; `CrewRosterPanel.keyboard.ad1308s2b.test.tsx` (the `RANK_LABELS` move) | none |
| M2 | Section 2 | 6.6, 6.7 (12); P1; `CrewRoster.bridge.test.tsx`, `CrewRosterPanel.keyboard.ad1308s2b.test.tsx`, `CrewRosterPanel.lifecycle.ad1308s3a.test.tsx`, `CrewRosterPanel.presence.test.tsx`, `hostLifecycle.ad1308s3a.test.tsx`, `hostPaths.ad1308s2.test.tsx`, `navigationPaths.ad1308.test.tsx`, `CodeWorkstation.test.tsx`, `CoEditPanel.test.tsx` | none |
| M3 | Section 3 | 6.8 to 6.10 (18); P2 to P4; `CapabilityPanel.test.tsx`, `ProfileServiceTab.test.tsx`, `CrewPersonnelConsole.test.tsx`, `ServiceRecord.test.tsx`, `IntentSurface.commandPalette.test.tsx`, `IntentSurface.crewPalette.ad1308.test.tsx`, `closedSurfaces.ad1202.test.tsx`, `dockedPanels.ad1308s2b.test.tsx`, `singleEntry.guard.ad1308.test.ts`, every `AgentProfilePanel*` test | none |
| M4 | Section 4 | The S1a spec (8 runs). Then, one at a time, every config whose spec stubs the crew manifest or presence: `ad1308`, `ad1308s2`, `ad1308s2b`, `ad1308s2c`, `ad1308s3a`, `ad1308s3c`, and `issue1369` (`conversation-viewport.spec.ts:178-182`; only its known F35a failure at `:387` is expected). Then section 14 (the campaign of record), `npm run build` into the build worktree's `ui/dist` only, and the docs (section 17). | about 1 min for S1a + about 15 min for the series (issue1369 alone about 7.6 min) + about 10 min of mutation rows |

**Order:** M0, M1, M2, M3, M4. M2 and M3 both depend on M1 and touch different components; M3's store change (the opener) is disjoint from M2's (the resources).

---

## 14. Mutation table (run once against the final tree; that run is the campaign of record: record the base tree and each mutated file's sha256, and which rows to rerun if a file differs)

| # | File | Mutation | Must fail |
|---|---|---|---|
| 1 | `CapabilityPanel.tsx` | `mode` defaults to `'inspect'` | `CapabilityPanel.test.tsx` "reflects granted state On/Off", "optimistically toggles", "CAN REQUEST mesh rows are toggleable"; 6.8-8 |
| 2 | `CapabilityPanel.tsx` | `CapabilityInspect` renders `CapabilityRow` (with its button) for tools | 6.8-1, 6.8-2 |
| 3 | `ProfileServiceTab.tsx` | passes `mode="edit"` | 6.9-1; P4's `:51` |
| 4 | `useStore.ts` | the manifest mapping uses `e.trust_score ?? 0.5` | 6.6-4 (store half) |
| 5 | `useStore.ts` | `openCrewManifest` writes no resource on a non-OK result | 6.6-1, 6.6-2 |
| 6 | `CrewRosterPanel.tsx` | `presence[entry.agentId] ?? 'offline'` restored | 6.6-6, P1 |
| 7 | `crewSearch.ts` | the post is not matched | 6.3-3, 6.7-2 |
| 8 | `crewSearch.ts` | work is matched when `workItems` is `null` (treated as `[]` and `workSearched: true`) | 6.3-7, 6.7-5 |
| 9 | `crewSearch.ts` | `ACTIVE_WORK_STATUSES` includes `done` | 6.3-6 |
| 10 | `ResourceStatus.tsx` | Retry shown whenever `onRetry` is set | 6.2-3, 6.8-7 |
| 11 | `resourceState.ts` | `readResource` rejects 503 as `'failed'` | 6.1-2, 6.8-7, 6.9-4 |
| 12 | `crewTruth.ts` | `toolAccessFromRecord` returns `[]` for a missing key | 6.4-4, 6.9-3 |
| 13 | `CrewPersonnelConsole.tsx` | the preselect effect does nothing | 6.10-1, 6.10-5 |
| 14 | `CrewPersonnelConsole.tsx` | a failed roster read sets an empty roster (today's catch) | 6.10-4, P3 |
| 15 | `PresenceDot.tsx` | `unknown` is labelled "Offline" | 6.5-1, 6.6-6 |
| 16 | `crewTruth.ts` | `dept_default` reads "Granted explicitly" | 6.4-3, 6.8-3 |
| B1 | `ProfileServiceTab.tsx` | row 3 | C1, both projects |
| B2 | `CrewPersonnelConsole.tsx` | row 13 | C1, both projects |
| B3 | `useStore.ts` | row 5 | C2, both projects |
| B4 | `CrewRosterPanel.tsx` | row 6 | C3, both projects |

**Expected to survive, with the reason:** a change of the unknown dot's colour or ring width (presentation; the tests assert the name and `data-presence`, which carry the meaning); a change of the locale text inside `<time>` (6.2-5 asserts `dateTime`, the machine value). Any other survivor is either shown to be an equivalent, with evidence, or becomes a pin.

---

## 15. Section audit (the Builder fills the evidence column)

| Section | Milestone | Evidence |
|---|---|---|
| 1 shared pieces | M1 | 6.1 to 6.5 (21); rows 7 to 12, 15, 16 |
| 2 roster | M2 | 6.6, 6.7 (12); P1; rows 4 to 6; C2, C3 |
| 3 inspection and hand-over | M3 | 6.8 to 6.10 (18); P2 to P4; rows 1 to 3, 13, 14; C1, C4 |
| 4 browser, series, docs | M4 | 8 runs; the series' counts; B1 to B4; the trackers |

---

## 16. Dependencies

- Nothing must merge first. AD-1308 slice 3e is in the base (`f27d46aa`).
- The gate, the PR and the merge follow `.github/agents/orchestrator.agent.md` (**Gate, Batch and Push**, **Selected gate**, **Nightly merge freeze**).
- The orchestrator posts section 9 of the plan (R1 to R6) on #1366 when the build starts; nothing waits for an answer.

---

## 17. Tracking

**`PROGRESS.md`:**

```markdown
**AD-1312 slice 1a (2026-MM-DD), #1366 -- find a collaborator, and tell unknown from none; UI only.**
- Crew roster: labelled search by name, post, department, rank and open work; a failed crew-list or availability read says so with Retry; absent presence reads "Availability unknown"; "Working" reads "Recently active"; no trust bar (the ship cannot yet say whether a score was measured, R6); unfilled posts say so.
- Quarters' Service tab is inspection only (P-D2): resolved tool access from the service record, explicit grants and restrictions, provenance in words; "Manage access in Personnel" opens Personnel at that crew member. Personnel's edit surface is unchanged.
- Personnel's roster shows a failed read as a failure, not an empty crew.
- Shared ResourceStatus view (5 consumers). Backend requests R1 to R6 posted on #1366.
- Not claimed: screen readers, touch, Safari and Firefox; Personnel's layout at 390 (F156).
```

**`DECISIONS.md`:** a standalone, newest-first entry "AD-1312 plan and slice 1a" with P-D1 to P-D15 and S1a-D1 to S1a-D12, each marked "decided by the Architect", and the Captain's answer to P-D2 if one arrived.

**#2034:** F154 to F163 (plan section 7) and F164 (section 22) in a new comment, after a duplicate search. **#1366:** the R1 to R6 comment (plan section 9) and, after the merge, the acceptance progress of section 18's item 8. **#1142:** F158. **Ledger:** regenerate, then `--check`. **`roadmap.md`:** nothing.

---

## 18. Acceptance criteria

0. M0 passes.
1. Every milestone's focused list is green and `npx tsc -b` is clean.
2. Only the pins of 5.5 change, each with its inline reason.
3. The S1a config passes 8 runs with the escape arrays and browser errors empty and no write request delivered or denied. Every config of the M4 series passes as before (`issue1369` fails only at `:387`, F35a).
4. Every string of 4.6 appears where it says, derived from the field it names, and no new string claims more than its field.
5. Inspection writes nothing: 6.8-2 and C1.
6. Every mutant of section 14 fails a named test, or its survival is explained.
7. `npm run build` writes only the build worktree's `ui/dist`. `scripts/gen_ad_ledger.py --check` passes.
8. #1366's acceptance after S1a: line 1 (find a collaborator by name, role or work without IDs) **met for billeted crew** (F154); line 2 (inherited access, qualification, competence and availability independent, no absent-evidence zero or false ceiling) **partly** (availability and tool access; qualification and trust wait for S1b, S4, R2, R6); line 6 (viewing never grants) **met for the quarters**; the other lines are later cuts.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

---

## 19. Review brief (paste to the Diff Reviewer)

> **Change.** AD-1312 slice 1a, UI only. A shared status view; two pure helpers; the band's crew roster reads its manifest and presence through the resource model, gains a labelled search, shows unknown availability, and draws no trust bar; `PresenceDot` gains an unknown state and relabels `working`; `CapabilityPanel` gains an inspect mode used by the quarters' Service tab, which also shows the service record's resolved tools and opens Personnel at that crew member; Personnel's roster read gets a status and consumes a one-shot preselect. Contract: `prompts/ad-1312-s1-find-a-collaborator-and-tell-unknown-from-none.md`.
>
> **Properties.**
> 1. Inspect mode has no control that writes: no button, no handler, no POST. Edit mode is byte-identical to the base.
> 2. Every new string matches its row in 4.6 and claims no more than its field.
> 3. `crewManifest` and `presence` are written only on a successful read; a failed read keeps the previous value and marks the resource stale. Every existing reader and seeder still works.
> 4. `ResourceStatus` never offers Retry for `unauthorized`, and its strings equal Records' `ResourceBoundary` strings.
> 5. The Personnel preselect is consumed exactly once, after the roster read, and `openPersonnelConsole()` with no argument behaves as before.
> 6. No storage key, backend file, Playwright config other than the new pair, or `?raw`-scanned line changed.
>
> **Consumers.** `CrewRosterPanel`, `CodeWorkstation` (presence), `AgentAvatarBadge` and `CoEditPanel` (`PresenceDot`), Personnel's `ServiceRecord` (edit mode), `ProfileServiceTab`, the Bridge's Personnel station (`stations.tsx:130`), and every spec that stubs the crew manifest.
>
> **Live probes.** None.

---

## 20. The Captain's live check (after he rebuilds `ui/dist`; no restart; about five minutes)

1. Hard-refresh (Ctrl+F5).
2. Open **Crew** from the band. Type part of a post or department in **Find crew**: the list narrows. A crew member with no presence reading shows a hollow dot named "Availability unknown" on hover; no trust bars.
3. Open a crew member, then their **Service** tab: there are no On/Off switches. **Tool access** lists tool ids; the explicit list says where each item comes from.
4. Click **Manage access in Personnel**: Personnel opens with that crew member's record. The switches are there, as before.

---

## 21. PR text rules

The subject carries no `AD-`/`BF-` and none of close, fix or resolve, for example: `HXI: crew search, honest availability and a read-only Service tab (slice 1a)`. Body:
- UI only; rebuild `ui/dist`, no restart;
- the profile's Service tab is inspection only (P-D2, decided by the Architect), with what overruling costs;
- the roster's trust bar removed (P-D11) and why;
- review rounds, `Size findings: <n>`, and the broad gate's label and kind per **Selected gate**;
- it ends with `Refs #1366.`

Before the merge the orchestrator runs `scripts/nightly_status.py --check-merge`.

---

## 22. Follow-ups

S1a adds one row to the plan's F154 to F163, to be filed on #2034 after the merge with a duplicate search:

| # | Finding | Evidence | Owner |
|---|---|---|---|
| F164 | The Service tab's tool access shows tool ids, because the record route returns ids only. | `acm.py:538-549`; S1a-D9 | R1 (names with the effective permission), then S4 |

Not worsened: F35a; F122 to F153 (S1a edits none of their sites).

---

## 23. Prior Art and Blind Spots

Date used for overdue checks: **2026-12-07**.

| Source | Decision | Reason |
|---|---|---|
| `ui/src/utils/resourceState.ts` and Records' `ResourceBoundary` (#1368) | **Adopt** | The vocabulary and the wording exist; S1a shares them. |
| The `deps` injection pattern of `CapabilityPanel` and `ProfileServiceTab` | **Adopt** | Keeps the tests hermetic and the existing pins valid (S1a-D8). |
| Directory and people-picker search conventions (match several fields, say when a field is not searched) | **Adapt** | W7 says what is searched. No external code is taken. |
| `docs/research/reference-projects.md` | **Considered, deferred** | No listed project covers crew inspection or presence semantics; no row was examined or updated. |

**Blind spots named:** the band roster omits unbilleted crew (F154); `working` is a proxy (W4); an empty explicit list may mean an absent store (W13); seeded tests with an idle resource (section 8); the Tab order pins (S1a-D6); Personnel off-screen at 390 (F156); the relabel reaching `CoEditPanel` and `AgentAvatarBadge` (section 8).

---

## 24. Risks not closed

| # | Risk | Mitigation |
|---|---|---|
| R1 | The Captain wants the switches back in the quarters (P-D2). | One prop value; 6.8 and 6.9 go with it; the edit mode is untouched and tested. |
| R2 | A spec outside the M4 series opens the Service tab without a record stub. | The `escapedHttp` and `deniedHttp` evidence names it; the record read is denied, and the tab shows W12 rather than failing. |
| R3 | Screen readers, touch, Safari and Firefox were not run. | Not claimed. |

---

## 25. Verified Against Codebase (2026-12-07, `f27d46aa734bc4d7880cebdbde261593ff2ccdb8`)

Run by the Architect on 2026-12-07 in `D:\ProbOS-worktrees\speech-hxi-arch`, with Read, Grep, Glob, `git`, `gh` and `scripts/ad_ceiling.py`.

| # | Command | Result (anchor: content) |
|---|---|---|
| 1 | `git rev-parse HEAD` | `f27d46aa734bc4d7880cebdbde261593ff2ccdb8` |
| 2 | Read `ui/src/store/useStore.ts:1935-2014` | `:1939` `openCrewManifest: async () => {`; `:1942` the manifest fetch; `:1943-1955` sets only on `res.ok`; `:1951` `trustScore: e.trust_score ?? 0.5,`; `:1956` `catch { /* non-critical */ }`; `:1958` `closeCrewManifest`; `:1961-1969` `fetchPresence` |
| 3 | Grep `crewManifestOpen\|personnelConsoleOpen\|presence: CrewPresenceMap\|openPersonnelConsole\|fetchPresence:` in `useStore.ts` | `:623` `personnelConsoleOpen: boolean;`; `:627-628`; `:631` `presence: CrewPresenceMap;`; `:801-802,804`; `:854` `openPersonnelConsole: () => void;`; `:1756-1757`; `:1761-1764`; `:2613` `openPersonnelConsole: () => set({ personnelConsoleOpen: true }),` |
| 4 | Grep `workItems:\|workItemReadStates` in `useStore.ts`; Read `store/types.ts:690-709` | `:501` `workItems: WorkItemView[] \| null;`; `:1655` `workItems: null,`; `types.ts:701` `assigned_to: string \| null;` |
| 5 | Read `store/types.ts:1105-1117` | `:1111` `trustScore: number;`; `:1116` `PresenceState = 'offline' \| 'online' \| 'working' \| 'in_meeting'` |
| 6 | Read `components/CrewRosterPanel.tsx:1-342` | `:4` header names trust; `:26-31` `RANK_LABELS`; `:52,55-63`; `:102-104`; `:167-176` Close; `:179-197` chips; `:201-205` "Loading..."; `:220` `presence[entry.agentId] ?? 'offline'`; `:259-341` `CrewRow`; `:323-338` trust bar |
| 7 | Read `components/presence/PresenceDot.tsx:1-53` | `:14-19` labels; `:21-27` props and fallbacks |
| 8 | Read `components/profile/CapabilityPanel.tsx:1-343` | `:55-64` `fetchCapabilities`; `:66-83` `setCapability`; `:85-93` `sourceLabel`; `:111-145` `CapabilityRow`; `:153-198` `MeshIntentRow`; `:213-267`; `:269-274`; `:288-292` "No tools wired"; `:316-318` "works through its skills"; `:329-331` "Disable to block" |
| 9 | Read `components/profile/ProfileServiceTab.tsx:1-145` | `:112-118` props; `:129-139` paragraph; `:140` `<CapabilityPanel agentId={agentId} deps={deps} />` |
| 10 | Grep `<CapabilityPanel` in `ui/src` | `ServiceRecord.tsx:332`, `ProfileServiceTab.tsx:140` |
| 11 | Read `components/personnel/CrewPersonnelConsole.tsx:60-444` | `:75` `selectedId` state; `:84-108` roster read; `:91-101` catch to `[]`; `:199-214` floating style; `:225`; `:228`; `:248-279` header spans; `:284-321` view tabs; `:367-374` "Loading roster..." and "No crew aboard."; `:389-393` row `div role="button"`; `:428-429` `ServiceRecord` |
| 12 | Read `utils/resourceState.ts:1-131` | `:1` `ResourceStatus`; `:39-48` `failedResource`; `:62-85` `classifyResourceResponse`; `:87-118` `requestResource`; `:120-131` `resourceMessage` |
| 13 | Read `components/KnowledgeBrowserPanel.tsx:14-59` | `:23-53` `ResourceBoundary`; `:31-36` its strings; `:41-43` the retry SVG |
| 14 | Read `components/ui/Field.tsx:1-56`; Grep `export function IconButton` | `Field` render prop at `:41-55`; `IconButton.tsx:8` |
| 15 | Read `src/probos/routers/ontology.py:55-82`; `src/probos/ontology/service.py:472-563` | `ontology.py:62-63` 503; `service.py:525-528` skips unassigned types; `:538` `"agent_id": assignment.agent_id or ""`; `:547-558` trust and rank defaults |
| 16 | Read `src/probos/consensus/trust.py:1010-1025` | `:1017-1022` prior for no record |
| 17 | Read `src/probos/routers/crew.py:37-76,166-232,235-333` | `:57-59` `{"crew": [], "count": 0}`; `:174-177` proxy; `:183-185`; `:211-230`; `:254-256` 503; `:258-261` 404; `:282` open and in_progress; `:284-290` |
| 18 | Read `src/probos/acm.py:443-577`; Read `src/probos/tools/registry.py:276-360` | `acm.py:528-552` `tools` and `tool_count`; `registry.py:353` "at least `required`" |
| 19 | Read `src/probos/routers/agents.py:1242-1386` | `:1250-1253` docstring; `:1259-1277` explicit grants; `:1281-1320` skills; `:1329-1346` mesh |
| 20 | Grep `\?raw['"]` in `ui/src` | 47 hits; the ones reading S1a files: `PresenceDot.test.tsx:13`; `singleEntry.guard.ad1308.test.ts:9-12` (all sources); none for `CrewRosterPanel`, `CapabilityPanel`, `ProfileServiceTab`, `CrewPersonnelConsole`, `useStore`, `types` or `resourceState` |
| 21 | Read `CrewRosterPanel.presence.test.tsx:1-87`, `CrewPersonnelConsole.test.tsx:1-121`, `ProfileServiceTab.test.tsx:1-69`, `CrewRosterPanel.keyboard.ad1308s2b.test.tsx:60-156`; Grep `it\(` in `CrewRosterPanel.lifecycle.ad1308s3a.test.tsx` and `CapabilityPanel.test.tsx` | the "Today" cells of 5.5; Tab order pins at `keyboard:82-86` and `lifecycle:93` |
| 22 | Read `ui/e2e/_helpers.ts:42-65,120-161`; `ui/e2e/ad1308s3a-lifecycle.spec.ts:150-293,405-472`; `ui/e2e/ad1308s2b-band.spec.ts:452-491` | the harness and the setup section 9 copies |
| 23 | Read `ui/playwright.ad1308s3e.config.ts:1-44`, `ui/vite.ad1308s3e.config.ts:1-18`; Grep `\b5[0-9]{3}\b` in `ui/{playwright,vite}.*.config.ts`; Grep `5215` in `ui` | ports 5187 to 5213 in use; 5215: no file |
| 24 | `gh issue view 2034 --json comments` (newest comment), `--json title,state` | newest comment files F145 to F153; the issue is open |
| 25 | `d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py` | `CEILING: AD-1431`, `NEXT: AD-1432` |

### Absence Verified (2026-12-07)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | No production code reads the trust domain, wellness domain, maturity or profile qualification over HTTP | router-wide Grep `maturity\|profile_qualification\|qualification_store\|authority_domain\|wellness_domain\|collect_authority_state\|collect_wellness_state` in `src/probos/routers` (orchestrator and Architect) | 0 files | yes |
| 2 | No test pins the roster's "Loading..." | Grep `Loading\.\.\.\|Loading roster\|No crew aboard\|Select a crew member` in `ui/**/*.{test.tsx,test.ts,spec.ts}` | `CrewPersonnelConsole.test.tsx:119` ("No crew aboard.", P3), `RolePicker.test.tsx:75` (unrelated) | yes |
| 3 | No HXI surface renders the record's `tools` | Grep `rec\.tools\|tool_count\|\.tools\b` in `ServiceRecord.tsx` (the only consumer of `/api/crew/{id}/record`, read at `:180`) | `:81-82`, type declarations only | yes |
| 4 | Nothing but the roster reads `trustScore` | Grep `\.trustScore\b` in `ui/src` excluding tests | `CrewRosterPanel.tsx:333,336` | yes |
| 5 | No caller passes an argument to `openPersonnelConsole` | Grep `openPersonnelConsole` in `ui/src` | `stations.tsx:130` (no argument); the store; two tests that replace it with a spy | yes |
| 6 | No test pins the presence labels | Grep `'Working'\|"Working"\|'In a meeting'\|'Offline'\|'Online'` in `ui/**/*.{test.tsx,test.ts,spec.ts}` | none | yes |
| 7 | Port 5215 is free | Grep `5215` in `ui/*.{ts,json,mjs,cjs}` | none | yes |
| 8 | Only the roster and the code workstation read the store's presence | Grep `s\.presence\b\|\.fetchPresence\b\|state\.presence\b\|getState\(\)\.presence` in `ui/src` excluding tests | `CrewRosterPanel.tsx:55-56`, `CodeWorkstation.tsx:129,131` | yes |

---

## 26. Drift against the verification report and the request

| # | Report or request | What changed | Evidence |
|---|---|---|---|
| 1 | The report's S1 (about 48 cases) | Cut into S1a (this file, 51 cases) and S1b (the record panels): one milestone would otherwise mix the roster with metrics and the Locker. | plan P-D1 |
| 2 | Report A1.3: "absent trust is fabricated" | The UI default is unreachable from the real route; the limit is the server's (prior and default). The roster draws no trust bar; R6 asks for a measured flag. | `service.py:547-558`; `trust.py:1017-1022`; `agents.py:254-264` |
| 3 | Report A1.4: "absent presence reads offline" | Absence only on a failed read, a registry-less boot or an unregistered entry; "Working" also relabelled, because the route calls it a proxy. | `crew.py:174-177,183-185,211-230` |
| 4 | Report A1.9 and R1: "no per-agent read route exposes effective permission" | The service record already returns the resolved tools at read or more. S1a shows them; R1 narrows to the level, the deciding layer and names. | `acm.py:528-552` |
| 5 | Report's first slice did not touch Personnel's roster | A failed roster read showed "No crew aboard."; S1a fixes it because the hand-over passes through it. | `CrewPersonnelConsole.tsx:91-101,371-374` |
| 6 | Request: crossing test asserts Personnel opens at the person at 390 x 844 | At 390 the console's default rectangle is off-screen; C1 asserts the record pane's content at both widths and reports geometry only. | `CrewPersonnelConsole.tsx:199-214`; F156 |
| 7 | Request: "CapabilityPanel.test.tsx re-valued" | No case changes: the default stays `'edit'`, so every case still describes Personnel's panel. The new inspect cases are in 6.8. | S1a-D8 |

---

## 27. Commits and review record (2026-12-12, the orchestrator)

Branch `feat/ad-1312-s1-20261207`, code base `f27d46aa734bc4d7880cebdbde261593ff2ccdb8`; nothing was pushed when this section was written. Every review below is by `gpt-6.1-sol`; a round is one completed pass of a frozen candidate, kept as a local ref `refs/review/ad1312s1a-<milestone>-r<n>`. For each milestone the committed tree equals the tree of its last reviewed round (`git rev-parse <commit>^{tree}` against the ref: M1 `1a8ac751`, M2 `38840097`, M3 `46d3304e`, M4a `4e3a3338`).

| Commit | What | Diff |
|---|---|---|
| `f597e256` | the plan and this contract (the Architect) | 2 paths, +833/-0 |
| `f5d003e4` | M1: the shared pieces (`ResourceStatus`, `readResource` with `ResourceReadError` and `readErrorStatus`, `crewTruth.ts`, `crewSearch.ts`, the unknown presence dot); 21 cases | 11 paths, +657/-14 |
| `1bc62456` | M2: the roster (the store's manifest and presence resources, search, honest statuses, no trust bar, pin P1); 14 cases | 6 paths, +774/-75 |
| `25a9b6130db3` | M3: the Service tab as inspection, Personnel's honest roster read and the hand-over (pins P2 to P4); 27 cases | 9 paths, +1272/-56 (at most 32 deletions in one file) |
| `62aed9b11479` | M4a: the browser spec `ui/e2e/ad1312s1a-crew.spec.ts` (462 lines) and the config pair `ui/playwright.ad1312s1a.config.ts` and `ui/vite.ad1312s1a.config.ts` | 3 paths, +521/-0 |
| `c00e4b7e8a3c` | the merge of `origin/main` (`1b72c856`, 220 commits): no file is changed on both sides, and the `ui/` subtree hash (`55b351d9`) is the same before and after the merge, so every UI check of M1 to M4a still describes the merged tree | merge |

Up to `62aed9b11` the slice is 29 paths, +4056/-144 against the code base (27 under `ui/`, +3223/-144; the plan and this contract, +833). The documents commit (this file, `PROGRESS.md`, `DECISIONS.md` and the regenerated ledger) follows the merge and is not in the table.

**Review rounds, by milestone**

| M | Round | Candidate | Verdict | Findings, and what became of each |
|---|---|---|---|---|
| M1 | 1 (whole candidate) | `refs/review/ad1312s1a-m1-r1` (`eec4a8022`) | NOT READY | Six, all repaired: a rank that is an inherited property name (`constructor`, `toString`, `__proto__`) made `searchCrew` throw; `readResource` rejected a validated null; two assertions did not discriminate; an unneeded `(workItems ?? [])` (a Size finding, deleted); an empty-`agentId` guard no assertion depended on. |
| M1 | 2 (delta) | `...-m1-r2` (`d400e2c10`) | one new finding | All six resolved; one new P2, reachable only by an injected signal: an abort landing after `requestResource` completed still delivered data. Repaired with a `signal.aborted` check in `readResource`, and a test with a signal that reads as aborted only once the transport was called, shown to fail without that line. |
| M1 | 3 (delta) | `...-m1-r3` (`72a3bb911`) | READY | Two P3 notes, recorded and not repaired: F165, F166 (item 10 of section 28). Size findings for M1: 2 in all (the `(workItems ?? [])`, deleted; the one-use factory, F166). |
| M2 | 1 (whole candidate, 78 minutes) | `...-m2-r1` (`0dba386bf`) | NOT READY | Five. F1 (P2, ordinary reach under slow answers, a regression): the roster's 10 s presence poll aborted any answer slower than 10 s for ever; reproduced with fake timers (a 5 s answer lands, a 12 s answer stayed loading after 60 s); repaired (poll guard, case 6.6-8). F2 (P2, injected-only, a regression): a numeric `post` passed the manifest validator and made `searchCrew` throw; reproduced; repaired (per-field check, case 6.6-9). F3 stale evidence lost after a 401, 403, 404 or 410: F167. F4 an inherited-property rank or department name breaks the label and grouping lookups (pre-existing): F168. F5 the UNAS chip hides its own rows for an empty department (pre-existing): F169. F3 to F5 recorded, none repaired. The Architect (a fresh read-only session, because the resume of the first one was refused at 448,287 tokens of context against a 250,000 limit; #1366 comment 7479953902) decided: the design holds; Q1 the poll skips a tick while a read is in flight, the store unchanged; Q2 the five manifest text fields must each be a string, null or absent; Q3 F167 to F169 recorded; Q4 the departures are recorded here, not rewritten above. |
| M2 | 2 (delta of three paths, 6 minutes) | `...-m2-r2` (`7b1afde27`) | READY | None. Size findings 0. |
| M3 | 1 (whole candidate, 14 minutes) | `...-m3-r1` (`ef4ed9c7c`) | NOT READY | Three. F1 (P2, ordinary reach, new code): only a listed hand-over switched Personnel to its Roster view, but the W20 note and the roster's status line with Retry render only there, so a hand-over made while another tab was shown was consumed with its note hidden, or stayed pending with its failure and Retry hidden; repaired by `setView('roster')` as soon as a hand-over is pending (before the readiness guards; the found branch's call deleted). F2 (P2, injected-only, not a regression): the capabilities and Personnel-roster validators accept arrays without validating their members (`tools: [null]`, `crew: [null]` throw in render): F170, recorded. F3 (P3, an M3 regression): the instructions-failure case of `ProfileServiceTab.test.tsx` built its own deps without `fetchToolAccess` and reached the real `readToolAccess` and `fetch`; repaired with `{ ...deps(), fetchInstructions: <rejecting fn> }`. Size findings 0. Repair 1 also added the eight cases the campaign and finding 1 asked for (6.10-6 to 6.10-10, 6.8-9, 6.8-10, 6.9-6). |
| M3 | 2 (delta of five paths, +203/-6, 8 minutes) | `...-m3-r2` (`d3a83b7cf`) | READY | None. Size findings 0. Campaign part C then found one more missing pin (E30); case 6.10-11 was added. |
| M3 | 3 (delta of one case, +28 lines, test only, 4 minutes; the same reviewer session) | `...-m3-r3` (`42a856416`) | READY | None; the case discriminates. Size findings 0. |
| M4a | 1 (whole candidate) | `...-m4a-r1` (`07fde16db`) | NOT READY | One P3: the spec's header overstated test C4's coverage (C4 asserts the failure message and the surviving explicit list, never a Retry control; only C2 presses Retry). Repaired by rewording the header (`ui/e2e/ad1312s1a-crew.spec.ts:14-17`, +4/-3). |
| M4a | 2 (delta, one file; the same reviewer session) | `...-m4a-r2` (`81b0f7dea`) | READY | None. Size findings 0. |

**Size findings:** 2 in all, both in M1 (the unneeded `(workItems ?? [])`, deleted in round 1; the one-use `lateAbort` factory, filed as F166 after round 3); 0 in M2, M3 and M4a.

---

## 28. Build notes (2026-12-12, the orchestrator): where the build departed from this contract

The sections above are as drafted. These are the places the build departed from them or corrected them, with the evidence; where they disagree, these win.

1. **M0 and the section 25 counts.** Three counts of section 25 are corrected, each checked with git at the code base `f27d46aa`: the `?raw` readers of row 20 are **46 hits in 30 files**, not 47 (`git grep -c` of `?raw` in `ui/src`); `WorkItemView` (row 4 read `types.ts:690-709`) is at **`types.ts:691-721`** (the interface opens at 691 and closes at 721); `PresenceDot.tsx` (row 7 read `:1-53`) was **52 lines**. None changes a decision.
2. **Text of this contract corrected by M2 and M3 (corrected here, not rewritten above).** From M2: 4.4's manifest validator requires every entry to be a plain object whose five text fields (callsign, post, department, agent type, agent id) are each a string, null or absent, else the read is `failed` with the previous rows kept and marked stale (case 6.6-9); 4.5's roster bullet and section 8's `fetchPresence` line: the roster's poll skips a tick while a presence read is in flight, and the store keeps its per-read controller (case 6.6-8); 6.6 is 9 cases, not 7; line 14's 51 cases become 53 after M2 and 62 as built (item 7); section 14 gains two rows (the poll guard removed must fail 6.6-8; the per-field check dropped must fail 6.6-9); section 22 gains F165 to F170 (item 10). From M3: 6.8 is 10 cases (not 8: 6.8-9 and 6.8-10 added), 6.9 is 6 (6.9-6 added) and 6.10 is 11 (6.10-6 to 6.10-11 added), so section 13's M3 row "(18)" is 27; S1a-D10 says the preselect is consumed once the roster read is `ready` or `empty`, and as built it is consumed only against a roster read of this opening (item 5). **P-D2's cost of reversal, corrected (campaign row 3 and browser row B1 apply the one-line edit):** the plan says overruling P-D2 costs one line, `ProfileServiceTab` passing `mode="edit"`, and that the section 6.8 and 6.9 tests are deleted with it, and that nothing else in S1a depends on the choice. As built, the one-line edit fails 6.9-1, 6.9-4, the existing heading pin of P4 in `ProfileServiceTab.test.tsx` and the browser test C1, and it leaves the tab's own sentence (W9, "Nothing here changes access; use Personnel for that.") false, so that sentence depends on the choice too; 6.8-1 and 6.8-2 (which mount `CapabilityPanel` in inspect mode directly) and 6.9-5 (the hand-over button) do not fail under it. Two tooling notes from M4a: `npx tsc -b` does not type-check `ui/e2e/` (`tsconfig.json` includes only `src`), so the spec and its config are checked by running them; and the Playwright wrapper refuses `--project <p> <spec>:<line>` (`--project` is variadic in Playwright 1.60), so a single test is run in both projects with `<spec>:<line>` alone.
3. **M1 as built (section 1).** As drafted, with two additions from review: `searchCrew` looks the rank label up as an own property only, so a rank that is an inherited property name no longer throws; `readResource` resolves a validated `null` as data and, when the signal has aborted by the time `requestResource` returns, rejects with `ResourceReadError('failed')` (the abort check is the round 2 repair; its test uses a signal that reads as aborted only after the transport was called, and fails without the line). `RANK_LABELS` moved from `CrewRosterPanel.tsx` to `crewTruth.ts` (that file is +1/-7). F165 and F166 are the two P3 notes of round 3.
4. **M2 as built (section 2).** The store's `crewManifestResource` and `presenceResource` start idle; `crewManifest` and `presence` are written only on `ready` or `empty`; a failed read keeps the previous projection and marks it stale; `closeCrewManifest` aborts a read in flight. Two departures, both decided by the Architect after round 1: **the poll guard** (the roster's 10 s presence poll skips a tick while the presence read is loading or refreshing; the store is unchanged, so an explicit open, Retry or the code workstation can still replace a slow read; case 6.6-8; without it a 12 s answer stayed loading after 60 s); **the per-field check** (a manifest entry whose callsign, post, department, agent type or agent id is not a string, null or absent makes the read `failed`; case 6.6-9). 14 cases: 9 in `CrewRosterPanel.states.ad1312s1a.test.tsx` and 5 in `CrewRosterPanel.search.ad1312s1a.test.tsx`; pin P1 is in `CrewRosterPanel.presence.test.tsx` (+9/-2).
5. **M3 as built (section 3).** Four readings, each decided and kept: (a) **`rosterCurrent`**: a preselect is checked only against a roster read of this opening. This is stricter than S1a-D10's words and was kept; without it a re-open's first commit holds the previous opening's roster and shows a false "not on the roster" note. (b) **A 200 body without a `crew` array is a failed read**, not an empty crew (the mutation campaign asked for the case: E18). (c) **On a re-open the stale list stays visible** with "Loading. Refreshing last successful result.", where today's console replaced it with "Loading roster...". (d) **The switch to Roster happens as soon as a hand-over is pending** (round 1 finding 1), before the readiness guards, so the W20 note and the failure with Retry are on screen whatever tab was shown. Also as built: `CapabilityPanel` takes `mode` (default `'edit'`, so Personnel's panel is unchanged), `ProfileServiceTab` passes `mode="inspect"` and shows tool access and **Manage access in Personnel**, and the store gains `personnelConsoleAgentId`, `clearPersonnelPreselect` and an optional argument on `openPersonnelConsole`. 27 cases in three new files (`CapabilityPanel.inspect.ad1312s1a.test.tsx` 10, `ProfileServiceTab.inspect.ad1312s1a.test.tsx` 6, `CrewPersonnelConsole.preselect.ad1312s1a.test.tsx` 11) and pins P2 to P4 in `CrewPersonnelConsole.test.tsx` and `ProfileServiceTab.test.tsx`. M3 was built in a scratch worktree while M2 was under review and transplanted onto M2's commit byte for byte; the committed tree equals the reviewed r3 tree.
6. **M4a as built (section 9).** `ui/e2e/ad1312s1a-crew.spec.ts` (462 lines; the tests start at lines 353, 398, 421 and 444: C1 the crossing, C2 a crew list that cannot be read and Retry, C3 availability unknown, "Recently active" and an unfilled post, C4 tool access that cannot be read) on the config pair on port 5215, projects `w390` and `w1440`: four tests in two projects, 8 runs. Five denied-read fixtures were added from `evidence.deniedHttp` (standing orders, tools, skills, registry and directives); six app-chrome reads are left denied. The geometry is only reported (F156): at `w390` the record pane's box is left 381, top 157, right 999, bottom 739, so about 9 px of its width is inside the viewport; at `w1440` it is fully inside. The config passed 8 of 8 in each of nine full runs: four in the M4a Builder's lab (17.4 s, 17.7 s, 17.9 s and 17.6 s), two in the lab at M3 r2's code (18.1 s and 18.7 s) and three in the work tree (18.7 s, 17.3 s and 17.6 s; the last after the spec's header fix).
7. **Counts and pins.** 62 new Vitest cases (M1 21, M2 14, M3 27; the contract's 51 became 53 after M2 and 62 as built) in 10 new files; pins P1 to P4 in existing files; 4 browser tests in 2 projects (8 runs); one config pair. 48 Vitest mutation rows and 6 browser rows (item 8). On the committed code: `npx tsc -b` exit 0; `npm run build` exit 0 (51.9 s wall) into the build worktree's `ui/dist` only, with no new warning (the eval and chunk-size warnings are not new); the ledger check passes on the merged tree.
8. **The mutation campaign of record (section 14 and the rows the build added).** Each row is one or more exact-string edits of one file, each distinct command's baseline ran first, and the restored file was compared with the original after every row: **no restore failure in any part**. **Part A** (the M2 commit `1bc62456`; 17 rows: 4, 5, 6, 7, 8, 9, 15, E1 to E10): all killed on the cases named for them except **E8**. E1 is `readResource` without the post-await abort guard, E2 the poll guard removed, E3 the per-field type check dropped, E4 `closeCrewManifest` not aborting, E5 a poll over a held reading setting `loadingResource`, E6 `presenceProjection` keeping any string, E7 a failed presence read clearing the projection, E9 the inherited-property guard in `crewSearch` removed, E10 an empty presence map counted as an empty read. **E8 (a superseded manifest read still lands) survived and is an equivalent mutant:** `requestResource` rejects its `interrupted` promise synchronously in the abort listener (`resourceState.ts:95-113`), so any supersede or close makes the race settle with null first; a non-null result after a supersede needs a third-party microtask between the race's settlement and the caller's resume; the store's controller test is defence in depth. Part A's `useStore.ts` rows (4, 5, E3 to E8, E10) were rechecked on the M3 r1 candidate with the same results; `useStore.ts` has the same blob (`c9ca8a96f784`) at r1, r2, r3 and in the final tree. **Part B** (the M3 r1 candidate `ef4ed9c7`; the contract's rows 1, 2, 3, 10 to 14 and 16 and 18 probe rows E11 to E28, plus row 2b): the contract rows were killed (row 2 by 6.8-1 and 6.8-3, not by 6.8-2, because the row as first worded wired a no-op handler; row 2b wires the real writer); probes killed: E13, E14, E15, E19, E20, E22, E24, E25, E28; probes that survived: E12, E17 and E27 (equivalent, below) and **E11, E16, E18, E21, E23, E26, which were missing pins**. **Part C** (the M3 r2 candidate `d3a83b7c`, the part B rows rerun; 31 rows: the contract's rows 1, 2, 2b, 3, 10 to 14 and 16, E11 to E28, E29a, E29b, E30; about 5 minutes): every contract row killed on the named cases; each of E11, E16, E18, E21, E23 and E26 killed by exactly its new case (6.10-6, 6.10-7, 6.10-8, 6.8-9, 6.8-10 and 6.9-6 in that order: the six pins hold); E29a and E29b (the early `setView('roster')` deleted) killed by both finding-1 cases; E13, E14, E15, E19, E20, E22, E24, E25 and E28 killed; survivors **E12, E17, E27 and E30**. **E30** (the early switch moved above the `preselectId === null` guard, so every roster state change would re-select Roster and yank a user who chose another tab while the roster loaded) was a missing pin; case 6.10-11 was added at r3 and the 14 rows (13, 14, E11 to E19, E29a, E29b, E30) were rerun: E30 killed by exactly 6.10-11, E12 and E17 still equivalent, the rest killed. The seven missing pins found by the campaign are E11 (a re-open checks a preselect against the new roster), E16 (closing the console aborts the roster read), E18 (a 200 without a crew array is a failed read), E21 and E26 (a late answer for the previous crew member never lands on the next, in the capabilities reader and in the tool-access reader), E23 (a mesh row with no `granted` field) and E30. **The three other equivalent mutants:** **E12** (the roster status guard removed) and **E17** (the superseded-read guard removed) are redundant while `rosterCurrent` holds, because a superseded roster read is dropped already (`requestResource` returns null for it); **E27** is a one-render flash that React Testing Library's `act` flushes before any assertion can see it. **Browser rows** (a real-modules lab of `42a856416`, the M3 r3 candidate, against the spec of the M4a r1 candidate, which differs from the committed spec only in the comment lines 14-17, so its tests ran at lines 352, 397, 420 and 443; every command's baseline passed first; definitions in the session-state file `mut-spec-1312-browser.json`): B1 (the Service tab mounts the panel with `mode="edit"`), B2 (the Personnel preselect effect does nothing), B3 (`openCrewManifest` writes no resource on a non-OK result), B4 (an agent absent from the presence map reads "offline" again) and the probes BP-C4 (a failed tool-access read renders nothing) and BP-C3b (the unknown dot reads "Offline"): **6 rows, all killed in both projects (`w390`, `w1440`), 0 restore failures.** B1 and B2 are killed by C1, B3 by C2, B4 and BP-C3b by C3 and BP-C4 by C4. **The files the rows edit, and the rows to rerun if one differs** (blob and SHA-256 are prefixes of 12 and 16 hex digits, the SHA-256 of `git cat-file blob`; paths are under `ui/src/`; the blobs are the same at `25a9b6130` and at the merge `c00e4b7e8`):

| File | Blob | SHA-256 | Vitest rows | Browser rows |
|---|---|---|---|---|
| `store/useStore.ts` | `c9ca8a96f784` | `b7e4287f25ce7160` | 4, 5, E3, E4, E5, E6, E7, E8, E10, E19 | B3 |
| `utils/resourceState.ts` | `9e0da392e888` | `18d26563aca6c0c5` | 11, E1 | none |
| `components/crew/crewTruth.ts` | `b75b32ce68b4` | `99727033222e1776` | 12, 16 | none |
| `components/crew/crewSearch.ts` | `0dad3fcb81d7` | `634fc0f41185ec5e` | 7, 8, 9, E9 | none |
| `components/ui/ResourceStatus.tsx` | `3c3f1acb59f9` | `ac344df40f28fc33` | 10 | none |
| `components/presence/PresenceDot.tsx` | `1805e42804de` | `9fffe6039893a90c` | 15 | BP-C3b |
| `components/CrewRosterPanel.tsx` | `ca1bf15d6f2d` | `3c15e2fb4fc4864d` | 6, E2 | B4 |
| `components/profile/CapabilityPanel.tsx` | `09cb0bdd441d` | `a9b0f4889da1343d` | 1, 2, 2b, E21, E22, E23, E24, E28 | none |
| `components/profile/ProfileServiceTab.tsx` | `f8e22c09e597` | `237453deba35ade4` | 3, E20, E25, E26, E27 | B1, BP-C4 |
| `components/personnel/CrewPersonnelConsole.tsx` | `a320848a7d40` | `129be358469b05ad` | 13, 14, E11 to E18, E29a, E29b, E30 | B2 |

   The Vitest rows total 48 (the contract's sixteen, one of them split in two as 2 and 2b, and thirty-one the build added: E1 to E10 and E11 to E30 with E29 split in two).
9. **The run series (13 configurations, once each, unmutated, one at a time, in a lab at the M3 r1 candidate).** The tree has 20 Playwright configs; the series is the 7 that the M4 row of section 13 names (`ad1308`, `ad1308s2`, `ad1308s2b`, `ad1308s2c`, `ad1308s3a`, `ad1308s3c`, `issue1369`) and 6 more (`ad738f`, `ad1202`, `ad1207`, `ad1308s3b`, `ad1308s3d`, `ad1308s3e`); the S1a config is run on its own. Results: `ad738f` 2 passed; `ad1308s3e` 20; `ad1308s3d` 24; `ad1308s3c` 26 passed and 2 skipped; `ad1308s3b` 19 passed and 11 skipped; `ad1308s3a` 32; `ad1308s2c` 14 passed and 6 skipped; `ad1308s2b` 24; `ad1308s2` 24; `ad1308` 20; `ad1202` 40; `issue1369` 70 passed and 1 failed; `ad1207` 4 passed. Every count equals the expected one; **the one failure is the known F35a** (`issue1369`, `conversation-viewport.spec.ts:387`, the two-key denied-read pin drift), unrelated to S1a. The lab matched the base commit before and after the series (0 mismatches) and no process was left referencing it. Within `ui/`, the final tree differs from that lab's candidate in one production file, `ui/src/components/personnel/CrewPersonnelConsole.tsx` (+4/-3: the round-1 repair's effect, which switches Personnel to Roster only while a hand-over is pending), plus tests and the S1a spec and config pair; the `origin/main` merge changes no file under `ui/`. The S1a config passed 8 of 8 at the final `ui/` code (three runs in the work tree), and none of the 13 series configurations was rerun at it.
10. **Follow-ups the build added (to be filed after the merge on #2034, with a duplicate search first).** **F165** (P3, a test comment, test-only; found by M1 round 3): the late-abort test's comment says the abort lands after the transport answered, where the fixture flips it as the transport answers. **F166** (P3, size, test-only; M1 round 3): the one-use `lateAbort` factory in that test could be inlined. **F167** (injected-only, not a regression; M2 round 1): after a 401, 403, 404 or 410 the rows stay but the "stale" evidence is lost, because the shared classifier discards the held data; neither route sends those statuses, and clearing the rows would reverse S1a-D4; fix direction: the projection follows the resource's retained data, decided with S2's Records migration. **F168** (injected-only, pre-existing; M2 round 1): a rank or department name that is an inherited property breaks the roster's label and grouping lookups; the producer's ranks come from a fixed set; fix direction: own-property lookups and a `Map`. **F169** (P3, injected-only, pre-existing; M2 round 1): the UNAS chip hides its own rows when a department is empty; no crew post has an empty department; fix direction: compare the filter against the normalised name. **F170** (P2, injected-only, not a regression; M3 round 1): the capabilities and Personnel-roster validators accept arrays without validating their members, so `tools: [null]` or `crew: [null]` throws in render. F154 to F163 are in plan section 7 and F164 is in section 22 of this contract; F158 is filed on #1142, F159 on #1366 and the rest on #2034. None of F154 to F170 blocks the merge.
