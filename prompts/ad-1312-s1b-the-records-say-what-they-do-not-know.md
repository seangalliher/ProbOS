# AD-1312 slice 1b: the records say what they do not know

**One line.** Personnel's Service Record says once when it cannot be read, says "Not reported" for a field the ship did not send, and no longer says "Fully qualified" when no qualification test was taken. Skill Coverage shows a failed read as a failure, not as zero skills. Behavioral Metrics tells "engine not running" from "nothing computed yet", names its composite with its measure and thread counts, and says "Not measured" when no thread was analysed. The Ship's Locker shows callsigns instead of agent ids, says that its holder lists are explicit grants only, and shows a failed pack read as a failure, not as "disabled".

**Drafted by:** claude-architect (Claude Code, Opus 5.5), 2026-12-12

| | |
|---|---|
| Issue | #1366 (AD-1312), program #1360. The PR says `Refs #1366.` and closes nothing: S1b is the second of five cuts. |
| Plan | `prompts/ad-1312-plan-contextual-crew-knowledge-and-administration.md` (P-D1 to P-D15; section 4.1 is this slice at contract level; section 8 rows 5 to 8; R2). Section 26 of this file lists every plan claim that no longer holds. |
| Status | **Draft, awaiting build.** Nothing in this file has been built or run. |
| Verified against | `fa3f8430b14a87181c155108e6bde569dafb6529` (`main` after S1a merged as #2126), 2026-12-12, with Read, Grep, Glob, `git`, `gh`, `WebSearch` and `scripts/ad_ceiling.py` (section 25). No test, build or install was run. |
| Numbering | No new AD: the slice is AD-1312's. AD ceiling **AD-1431** (`scripts/ad_ceiling.py`, 2026-12-12, from GitHub issue titles: 1682 issues, not truncated; next AD-1432). No BF. New follow-ups start at **F171** (F170 is the highest on #2034 and on #1366; section 25 rows 23 and 24). |
| Estimated tests | **45 new Vitest cases** in 5 files (section 6). **10 pin changes** in 4 existing files (section 5.5). **1 new isolated Playwright spec**, 4 tests in 2 projects (8 runs), on a new config pair on port **5217**. |
| Scope | `ui/` only. Production files: `components/personnel/ServiceRecord.tsx`, `components/personnel/SkillCoverage.tsx`, `components/BehavioralMetricsPanel.tsx`, `components/bridge/ShipsLockerPanel.tsx`, `store/useStore.ts` (the metrics actions only), `store/types.ts` (two metrics wire types), `components/crew/crewTruth.ts` (additive, one body delegated), `components/profile/ProfileServiceTab.tsx` (one block moved out, DOM unchanged); new `components/crew/ToolAccessList.tsx`. No backend change, dependency, CSS file, HTTP route or storage key. |

---

## 0. The slice (quotable)

> AD-1312 slice 1b: the records say what they do not know.
>
> **A service record that cannot be read says so once.** In Personnel, a crew member's record that the ship cannot read shows one line, "Service record: Unavailable. Retry the request.", with Retry, instead of a page of zeros and "No ..." lines. A field the ship did not report reads "Not reported", not 0. The billet line no longer says "Fully qualified" when no qualification test was ever taken: it says no failed qualification is on record, and that untested requirements are not reported. The three kinds of skill are named for what they are, and the tools the ship resolves for the crew member are listed.
>
> **Skill Coverage, Metrics and the Locker stop guessing.** A Skill Coverage read that fails is a failure, not "no skills". Behavioral Metrics says when its engine is not running, says when nothing has been computed yet, names the composite with how many measures and threads it rests on, and says "Not measured" when no thread was analysed. The Ship's Locker shows callsigns, says its holder lists are explicit grants only, and says when the pack list could not be read instead of calling packs disabled.

---

## 1. Problem (anchors read at `fa3f8430`)

1. **A failed Service Record read prints a page of false facts.** `safeJson` turns any failed read into `null` (`ui/src/components/personnel/ServiceRecord.tsx:170-178`), and the record is set to `null` (`:187`). The page then prints "Developmental skills 0" (`:300`), "No cognitive skills." (`:314`), "No billet assigned." (`:358`), "No standing duties." (`:382`), "No active assignments." (`:395`) and "Episodes 0" (`:417`). The route answers 503 without the ACM and 404 for an unknown agent (`src/probos/routers/crew.py:254-256,258-261`).
2. **A successful read can omit fields, and the page reads them as zero or none.** The ACM omits `skill_count` and `avg_proficiency` when the skill service is absent or throws (`src/probos/acm.py:493-499`), `episode_count` likewise (`:501-509`), `cognitive_skills` (`:511-526`), `tools` (`:528-552`) and `duties` (`:554-578`). `active_assignments` is `[]` on a work-store failure (`crew.py:284-290`) and `billet` is omitted when the registry is absent, the agent has no post, or the read raises (`crew.py:292-318`). The page reads `rec.skill_count ?? 0` (`ServiceRecord.tsx:300`) and `rec.episode_count ?? 0` (`:417`).
3. **"Fully qualified" claims a test was passed.** The page prints "Fully qualified for ..." when `billet.qualified` (`ServiceRecord.tsx:359-362`). `check_qualifications` returns `(True, [])` for a post with no requirements, no qualification store, or no agent id (`src/probos/ontology/billet_registry.py:198-213`), and an untested requirement is allowed through by default (`:173`, `:216-221`; the route passes no `allow_untested`, `crew.py:304-306`). `missing` lists failed tests only (`billet_registry.py:222-225`).
4. **Three skill populations, two unlabelled.** The record's `skill_count` is the AD-428 skill framework (`acm.py:492-497`; its list and edits are `SkillManagement`, heading "DEVELOPMENTAL SKILLS", `ui/src/components/personnel/SkillManagement.tsx:183`). `cognitive_skills` is the catalog filtered by department and rank (`acm.py:514-524`), headed "COGNITIVE SKILLS (n)" (`ServiceRecord.tsx:311`). The `CapabilityPanel` mounted below (`:332`) lists, as "SKILLS", the cognitive skills enabled for this agent: department and rank defaults, explicit grants and restrictions (`src/probos/routers/agents.py:1279-1320`). Nothing tells the second from the third.
5. **The record's resolved tools are never shown.** `tools` is typed (`ServiceRecord.tsx:81-82`) and never rendered; S1a shows the same list in the quarters (`ui/src/components/profile/ProfileServiceTab.tsx:145-205`) (plan P-D14).
6. **A failed tool-certification read reads as none.** `/api/crew/{id}/tools` failing becomes `[]` (`ServiceRecord.tsx:182,195`) and "No tool certifications." (`:341-342`). The route itself returns `[]` without the permission store (`crew.py:382-384`).
7. **Skill Coverage shows a failure as zero skills.** A non-OK answer resolves zeros (`ui/src/components/personnel/SkillCoverage.tsx:44`) and a thrown read becomes zeros (`:60`), then "No skills in the registry." (`:82-85`) under "0 skills · 0 crew · 0 gaps" (`:77-79`). The route answers 200 with the same zeros when its services are absent (`src/probos/routers/skills.py:59-63`) and skips a crew member whose profile read fails, so their skills count as gaps while `crew_count` still counts them (`:73-85,119-123`).
8. **Metrics collapses two empty states and trusts any body.** The route answers `not_available` when the engine is not wired and `no_data` when nothing has been computed (`src/probos/routers/system.py:708-713`). The store reads both bodies without checking `ok` and maps both statuses to `latest: null` (`ui/src/store/useStore.ts:2189-2196`); a non-OK JSON body such as `{detail: ...}` becomes a "snapshot". History members are not validated (`:2197-2200`), and the panel reads `s[m.key]` of each (`ui/src/components/BehavioralMetricsPanel.tsx:330`), so a `null` member throws in render. The panel then says "Behavioral metrics will appear after the first dream cycle (Step 13)." (`:314`) even when the engine is not running, "Computing behavioral metrics…" while it reads a cached snapshot (`:295`; `system.py:707`), and the raw exception text on a failure (`useStore.ts:2211`; panel `:281-288`).
9. **The composite and tiles claim a measurement that was not made.** The panel labels the composite "QUALITY" (`BehavioralMetricsPanel.tsx:236-239`). It is the mean of four rates plus convergence correctness when any convergence was verified (`src/probos/cognitive/behavioral_metrics.py:222-234,567`). With no qualifying thread, the snapshot is the dataclass default: every rate and the composite are 0.0 (`:206-210`, defaults `:44-72`), and the panel shows "0%" and "0.00" tiles; such snapshots also add zero points to the sparklines (`BehavioralMetricsPanel.tsx:330-333`). The footer is roadmap copy: "Facet breakdown ... lands with AD-569f." (`:403`).
10. **The Locker's holder lists show ids and imply incapability.** `heldByLabel` joins agent ids or says "no explicit grants" (`ui/src/components/bridge/ShipsLockerPanel.tsx:107-111`). `held_by` is explicit grants only and holds agent ids; a per-agent grant read that fails is skipped (`src/probos/routers/tools.py:55-60,64-91`).
11. **A failed pack read reads as "disabled", and a failed pack-detail read loads for ever.** `fetchPacks` resolves `enabled: false` on a non-OK answer (`ShipsLockerPanel.tsx:62`) and the panel does the same on a throw (`:156`), then shows the disabled note (`:261-264`) under "INSTALLED PACKS (0)" (`:258`). `/api/packs` answers 200 in both configured branches (`src/probos/routers/packs.py:48-61`). `fetchPackDetail` resolves `null` on a non-OK answer (`:86`) and a throw is swallowed (`:142`), so the row shows "Loading components…" for ever (`:296-297`).

---

## 2. Solution

- **The Service Record reads through the resource model.** Its record and certification reads use `requestResource` with an `AbortController` per crew member and a member-checking validator (F170). While the record is not ready, the identity block (from the Personnel roster's summary) stays and one `ResourceStatus` labelled "Service record" with Retry replaces every record-derived row. On a successful read, an absent field reads "Not reported", the billet line states only what the field supports, the two cognitive populations are named, and **Tool access** lists the resolved tools through a `ToolAccessList` extracted from S1a's Service tab.
- **Skill Coverage** reads through `readResource` and shows failures on `ResourceStatus`; an empty result names its limit and draws no "0 crew" summary.
- **Metrics** gains two store resources (latest and history), keeps `behavioralMetricsLatest`, `behavioralMetricsHistory` and `behavioralMetricsLoading` as projections, and drops `behavioralMetricsError`. The panel tells the two empty statuses apart, names the composite, says "Not measured" for an unanalysed snapshot, and loses its roadmap footer.
- **The Locker** maps holder ids to callsigns from the store's `agents`, states that holder lists are explicit grants, and puts the pack list and pack details on `ResourceStatus`.

Heavier designs rejected:

| Rejected | What it would add | Why S1b does not need it |
|---|---|---|
| A store resource for the Service Record keyed by agent | Caching across selections | One consumer, one read per selection; S1a kept per-agent reads local (S1a-D9, S1a-D11). |
| Per-block "Not reported" for a malformed record member instead of failing the read | A partly rendered record from a bad body | Only an injected body reaches it; S1a decided that a malformed member fails the read (S1a section 28 item 2); one rule for the lane. |
| Tool names in the Service Record from the Locker catalog | Names instead of ids | A second route for one label; R1 asks for names (F164). |
| A trust "measured or not" line in the Service Record | Honest trust | Needs R6; S4 owns trust (F161, F175). |
| Moving the Locker's catalog read and the metrics panel's controls onto the shared lifecycle | One lifecycle | S4 (plan P-D1; F172, F173). |

---

## 3. Decisions (recorded on #1366 as "decided by the Architect")

| # | Decision | Rejected alternative (one line) |
|---|---|---|
| S1b-D1 | **Scope** is the plan's S1b row plus four same-file, same-defect fixes the anchors found: the tool-certification read (problem 6), the metrics `ok` check and member validation (problem 8), tile and sparkline "Not measured" (problem 9), and the pack-detail read (problem 11). The standing-orders read is not changed (F171: its renderer is S4's `StandingOrders.tsx`). | Plan row only: leaves three failed reads shown as "none" in files this slice already edits. |
| S1b-D2 | **Metrics store shape.** New `behavioralMetricsResource: ResourceState<BehavioralMetricsLatestWire>` and `behavioralMetricsHistoryResource: ResourceState<BehavioralMetricsHistoryWire>`, both idle. `behavioralMetricsLatest` is the snapshot when the latest read is `ready`, `null` when it is `empty` (`not_available` or `no_data`), unchanged on failure; `behavioralMetricsHistory` is the validated snapshots on `ready`/`empty`, unchanged on failure; `behavioralMetricsLoading` is true from the start of a refresh until it settles, is superseded or is closed. **`behavioralMetricsError` is removed**: it carried the raw exception text to the screen. One module-level `AbortController` (beside `useStore.ts:201-202`): a refresh aborts the previous one, `closeBehavioralMetrics` aborts and clears loading. Signatures of `openBehavioralMetrics`, `closeBehavioralMetrics` and `refreshBehavioralMetrics` are unchanged (`useStore.ts:886-888`, `stations.tsx:131-132`). | A `behavioralMetricsStatus` string beside today's fields: keeps the unchecked `ok`, the unvalidated members and the raw error text. |
| S1b-D3 | **Strings.** `crewTruth.ts` gains `NOT_REPORTED` ("Not reported"), `reportedNumber` and `callsignOf` (section 4.1); `trustFromWire`'s body becomes `return reportedNumber(value);`. Every other new string is local to its component and named in section 4.6. | All strings in `crewTruth.ts`: metrics and pack copy is not crew data. |
| S1b-D4 | **The Service Record's reads are local** (`requestResource`, one `AbortController` per crew member, `ResourceState` identity = the agent id), as S1a's per-agent reads are. The vision toggle's seed is cleared when the agent changes and set only when the record read settles (from the record when it has `vision_capable`, else from the summary, as today). | A store resource (D2's rejected-designs row). |
| S1b-D5 | **The Locker's callsign source** is the store's `agents` map (`useStore.ts:527`; precedent `components/capability/CapabilityRequestCard.tsx:38`), through `callsignOf`: the agent's callsign when it is a non-empty string, else the id. | The band's `crewManifest`: billeted crew only and `null` until the roster has been opened. |
| S1b-D6 | **The three skill populations.** The "Developmental skills" row keeps its label (it already names the skill framework's population, as `SkillManagement`'s heading does). The cognitive heading becomes "COGNITIVE SKILLS VISIBLE TO THIS RANK AND DEPARTMENT (n)". Above `CapabilityPanel` in the Capabilities section, one note (W13) names its SKILLS list as the cognitive skills enabled for this crew member. `CapabilityPanel` is unchanged. | The plan's label "Runtime skills": claims more than the field (`agents.py:1294-1320` lists catalog entries enabled by rule or grant, nothing about runtime use). |
| S1b-D7 | **Pins** (section 5.5): the "Fully qualified" case keeps its test id `sr-billet-qualified` and gains its text, because its title states the defect; `ShipsLockerPanel.test.tsx:76` and `:151-158`; four ServiceRecord lines; four metrics lines and the reset helper. Each is updated with an inline reason; none is deleted. | Renaming the test ids: churn with no reader. |
| S1b-D8 | **Milestones:** M0 plus four, each one panel (section 13). | One milestone for the three small panels: mixes a store change with two component-local reads in one review. |
| S1b-D9 | **The tool access list is extracted** to `components/crew/ToolAccessList.tsx` and rendered by both the quarters' Service tab and the Service Record. The Service tab's DOM, strings and test ids are unchanged (S1a's 6.9 cases and `ProfileServiceTab.test.tsx` prove it). | A second copy in `ServiceRecord.tsx`: the S1a limit sentence (W10) would live twice. |
| S1b-D10 | **A malformed member fails the read** (record, certifications, coverage, metrics latest and history, packs, pack detail): the validator checks every member the render reads (F170). | Validate arrays only: F170 throws in render. |
| S1b-D11 | **The browser spec opens Metrics and the Locker through the store** (`openBehavioralMetrics()`, `setState({ shipsLockerOpen: true })`) as AD-1202's spec writes store state (`ui/e2e/ad1202-bridge-shell.spec.ts:196-203`); Personnel through S1a's hand-over path. The opening path is not what S1b changes; AD-1202's spec covers the Bridge rows. | Bridge station rows: their reachability at 390 px is unmeasured, and that measurement is not this slice's. |

---

## 4. Contracts

### 4.1 `ui/src/components/crew/crewTruth.ts` (additive; S1b-D3, S1b-D5)

```ts
export const NOT_REPORTED = 'Not reported';
export function reportedNumber(value: unknown): number | null;   // a finite number (0 included), else null
export function callsignOf(agentId: string, agents: ReadonlyMap<string, { callsign?: unknown }>): string;  // non-empty string callsign, else agentId
// trustFromWire(value) now returns reportedNumber(value); behaviour unchanged (S1a 6.4-1 still pins it).
```

### 4.2 `ui/src/components/crew/ToolAccessList.tsx` (new; S1b-D9)

```ts
export function ToolAccessList({ tools }: { tools: string[] | null }): React.JSX.Element;
```

Renders exactly what `ProfileServiceTab.tsx:178-204` renders today for both branches (`tools === null`: "Tool access not reported."; otherwise the heading `TOOL ACCESS (n)`, the note `TOOL_ACCESS_NOTE` of `:140-141`, the empty text and one row per id), with the same test ids (`tool-access`, `tool-access-empty`, `tool-access-<id>`) and styles. `TOOL_ACCESS_NOTE` moves with it. `ToolAccessSection` (`:145`) keeps its read, its state and its `ResourceStatus`, and returns `<ToolAccessList tools={current.data.tools} />` for a ready read.

### 4.3 `ServiceRecord.tsx`

```ts
export function isCrewRecord(payload: unknown): payload is CrewRecord;
export function isCertificationsPayload(payload: unknown): payload is { certifications: ToolCert[] };
```

- **Validator (S1b-D10).** `agent_id` a string. `callsign`, `display_name`, `department`, `rank`, `lifecycle_state`, `trust`, `agency_level`: string, `null` or absent. `skill_count`, `avg_proficiency`, `episode_count`, `cognitive_skill_count`, `tool_count`, `duty_count`: finite number or absent. `personality`: a plain object or absent. `cognitive_skills`: absent or an array of objects whose `name`, `description` and `skill_id` are strings. `tools`: absent or an array of strings. `duties`: absent or an array of objects with `duty_id` and `description` strings and `cron` a string, `null` or absent. `active_assignments`: absent or an array of objects with `id` and `title` strings and `status` a string, `null` or absent. `billet`: absent or a plain object whose `billet_id` is a string or absent, `title` a string, `null` or absent, `qualified` a boolean or absent, `missing_qualifications` absent or an array of strings. `vision_capable`: boolean or absent. Anything else fails the read. `isCertificationsPayload`: `certifications` an array of objects with `grant_id`, `tool_id`, `permission` strings and `is_restriction` a boolean.
- **Reads.** `GET /api/crew/${encodeURIComponent(agentId)}/record` and `/tools` through `requestResource` (isEmpty: `() => false` for the record; `p => p.certifications.length === 0` for certifications), each with its own Retry counter, both aborted when `agentId` changes or the component unmounts. A state whose `identity` is not the current `agentId` is shown as loading (the `ProfileServiceTab.tsx:171-173` rule). The standing-orders read keeps today's behaviour (F171) but moves to its own effect with the same abort.
- **Render.** The root keeps `data-testid="service-record"` in every state (`CrewPersonnelConsole.test.tsx:74`; the S1a preselect test's `:41`). The identity block renders as today. While the record is not `ready`: `<ResourceStatus label="Service record" state={…} onRetry={…} />` directly under the identity block; the developmental row and average proficiency, the cognitive list, Tool access, the billet standing, the Duties & Active Assignments section and the Experience section do not render; `SkillManagement`, `CapabilityPanel`, the certifications and `StandingOrders` still render (each has its own read). On `ready`: section 4.6, W2 to W11.

### 4.4 Store (`useStore.ts`, `types.ts`; S1b-D2)

- `types.ts` after `BehavioralSnapshot` (`:1248-1269`):
  ```ts
  export type BehavioralMetricsLatestWire =
    | ({ status: 'ok' } & BehavioralSnapshot)
    | { status: 'not_available' | 'no_data'; message?: string };
  export interface BehavioralMetricsHistoryWire { status?: string; snapshots: BehavioralSnapshot[] }
  ```
- **Snapshot validator** (local to `useStore.ts`, beside `isCrewManifestPayload`, `:212`): `timestamp`, `frame_diversity_score`, `synthesis_rate`, `cross_dept_trigger_rate`, `anchor_grounded_rate`, `behavioral_quality_score` finite numbers; `convergence_correctness_rate` a finite number or `null`; `threads_analyzed` a finite number ≥ 0; `department_representation` a plain object whose values are finite numbers. Fields the panel does not read are not checked. Latest: `status` is `'ok'` with a valid snapshot, or `'not_available'`/`'no_data'`. History: `snapshots` an array whose every member is a valid snapshot.
- **State:** `behavioralMetricsResource`, `behavioralMetricsHistoryResource` beside `:708-712`, initialised `idleResource()` beside `:1845-1849`; `behavioralMetricsError` removed from the interface (`:712`), the initial state (`:1849`) and both actions.
- **`refreshBehavioralMetrics`** (`:2186-2214` today): abort the previous controller; set both resources to `loadingResource(previous, '<identity>')` and loading true; read `/api/behavioral-metrics` (isEmpty: `p => p.status !== 'ok'`) and `/api/behavioral-metrics/history?limit=20` (isEmpty: `p => p.snapshots.length === 0`) with `requestResource` in parallel on the one signal; if the controller is no longer current, write nothing; otherwise write both resources, the projections per S1b-D2, and loading false.
- **`openBehavioralMetrics`** sets open and awaits the refresh (as `:2181-2184`). **`closeBehavioralMetrics`** aborts, clears the controller, sets open false and loading false.

### 4.5 Components

- **`SkillCoverage.tsx`.** `fetchCoverageApi(signal?: AbortSignal): Promise<CoverageResponse>` reads `/api/skills/coverage` with `readResource` and a validator: `skills` an array of objects with `skill_id`, `name`, `category` strings, `holder_count` a finite number, `gap` a boolean, `holders` an array of objects with `agent_id`, `callsign`, `proficiency_label` strings and `proficiency` a finite number; `crew_count`, `gap_count` finite numbers. The export name and the `deps.fetchCoverage` type are kept. The component holds a `ResourceState<CoverageResponse>`; a rejection becomes `failedResource(…, readErrorStatus(error))`; Retry re-runs the read. Not ready: `ResourceStatus` "Skill coverage". Empty `skills`: W15 and no summary line. Otherwise today's summary, W16, and today's rows.
- **`BehavioralMetricsPanel.tsx`.** Reads both resources. Body order: `ResourceStatus` "Behavioral metrics" (not rendered when the resource is `empty`; `onRetry={refresh}`); for `empty`, `data-testid="behavioral-metrics-empty"` with `data-reason` = the wire status and W17 or W18; `ResourceStatus` "Metric history" only for `disabled`, `unauthorized`, `unavailable` or `failed`; the tiles. Composite: W19 and W20. Tiles: W20 when `threads_analyzed === 0`, else today's display (the nullable convergence tile still reads "—" for `null`). Sparklines: only snapshots with `threads_analyzed > 0`. Footer element removed. The header comment line 11 may stay (code comment, not copy). The `behavioral-metrics-error` and `behavioral-metrics-loading` elements are removed (the status replaces them).
- **`ShipsLockerPanel.tsx`.** `heldByLabel(held, agents)` uses `callsignOf`; first three names then `+N` as today; empty: W22. W23 under the subtitle (`:191-193`). `fetchPacks(): Promise<PacksInventory>` reads `/api/packs` with `readResource` (validator: `enabled` boolean; `packs` an array of objects with `name` a string, `ok` a boolean, `version`, `description`, `error` each a string, `null` or absent, `has_hooks`, `has_mcp` booleans or absent; `counts` with `total`, `valid`, `error` finite numbers). `fetchPackDetail(name): Promise<PackDetail>` reads `/api/packs/${encodeURIComponent(name)}` with `readResource` (validator: `name` a string; `skills`, `agents` arrays of objects with `name` and `rel` strings); its `deps` type becomes `(name: string) => Promise<PackDetail>`. The packs state and the detail state are `ResourceState`s (detail identity = pack name); a detail answer applies only while that pack is the expanded one and the identity matches. The `INSTALLED PACKS` header shows a count only when the packs read is `ready` or `empty`. The catalog read, its "Catalog unavailable." and its loading line are unchanged (F172).
- **`ProfileServiceTab.tsx`.** Only the S1b-D9 extraction.

### 4.6 Wording: every new string, its field and its limit (acceptance, P-D12)

| # | String | Where | Field (anchor) | Limit it must keep |
|---|---|---|---|---|
| W1 | "Service record: Loading." / "Service record: Unavailable. Retry the request." / "… Request failed. Retry the request." / "… Access denied. Request appropriate access." / "… Disabled. Review configuration with the operator."; Retry named "Retry Service record" | Service Record | HTTP status of `/api/crew/{id}/record` through `classifyResourceResponse` (`resourceState.ts:62-85`); 503 (`crew.py:254-256`), 404 (`:258-261`) | says nothing about the crew member; the identity line above is the Personnel roster's |
| W2 | "Not reported" as the value of "Developmental skills" and of "Episodes" | Service Record | `skill_count` absent (`acm.py:493-499`); `episode_count` absent (`:501-509`) | not zero; a reported 0 still reads "0" |
| W3 | "COGNITIVE SKILLS VISIBLE TO THIS RANK AND DEPARTMENT (n)" | Service Record | `cognitive_skills` from `get_descriptions(department, agent_rank)` (`acm.py:514-524`) | visible, not enabled or used |
| W4 | "Not reported." (cognitive absent); "None visible to this rank and department." (`[]`) | Service Record | `cognitive_skills` absent (`acm.py:514,525-526`) or `[]` | absent is not none |
| W5 | "Standing duties not reported." (absent); "No standing duties." (`[]`, unchanged) | Service Record | `duties` absent: no tracker, no agent type, or raised (`acm.py:559-578`) | absent is not none |
| W6 | "No open assignments reported." | Service Record | `active_assignments: []`, also on a work-store failure (`crew.py:284-290`) | not "no assignments" |
| W7 | "No billet reported." | Service Record | `billet` omitted (`crew.py:292-318`) | not "unassigned" |
| W8 | "No failed qualification on record for <title or billet_id>." then "Requirements never tested are not reported here." | Service Record | `billet.qualified === true` (`billet_registry.py:198-225`; `crew.py:304-306`) | true for no requirements, no store, no agent id or untested; never "qualified" |
| W9 | "Failed qualifications on record for <title or billet_id>:" and one line per name | Service Record | `qualified === false`; `missing_qualifications` are failed tests only (`billet_registry.py:222-225`) | failed, not "missing" |
| W10 | "Qualification standing not reported." | Service Record | billet present, `qualified` absent | none |
| W11 | S1a's W10 and W11 through `ToolAccessList`: "TOOL ACCESS (n)", the S1a note, "No tools at read access or higher were resolved.", "Tool access not reported." | Service Record | `record.tools` (`acm.py:528-552`) | no level, no deciding rule (F164: ids) |
| W12 | "Tool certifications: <W1 messages>"; empty: "No tool certifications were returned." | Service Record | `/api/crew/{id}/tools`; `[]` without the permission store (`crew.py:382-384`) | "were returned": an absent store also returns `[]` |
| W13 | "SKILLS below are the cognitive skills enabled for this crew member: department and rank defaults, explicit grants and restrictions." | Service Record, Capabilities section, above `CapabilityPanel` | the capabilities route's skills (`agents.py:1279-1320`) | enabled by rule or grant; nothing about use |
| W14 | "Skill coverage: <W1 messages>", Retry "Retry Skill coverage" | Skill Coverage | HTTP status of `/api/skills/coverage` | says nothing about skills |
| W15 | "No skills returned. Coverage is empty when the skill registry or skill service is not available." | Skill Coverage, empty | `skills: []` (`skills.py:59-63`) | not "no skills in the registry" |
| W16 | "Crew whose skill profile could not be read count as crew but not as holders, so a skill they hold can show as a gap." | Skill Coverage, under the summary | `skills.py:73-85,119-123` | gaps are not proven gaps |
| W17 | "The behavioral metrics engine is not running." | Metrics, `data-reason="not_available"` | `status: 'not_available'` (`system.py:708-710`; wired from the dream result, `runtime.py:3329`) | nothing about crew behaviour |
| W18 | "No behavioral metrics computed yet. They are computed during dream cycles from Ward Room threads." | Metrics, `data-reason="no_data"` | `status: 'no_data'` (`system.py:711-713`); computed in `dreaming.py:1758-1760` | no promise of when |
| W19 | label "COMPOSITE", the percent, then "(<n> measures, <t> threads)"; title "Mean of the measures in this snapshot. Convergence correctness counts only when a convergence was verified." | Metrics header | `behavioral_quality_score`; n = 4, or 5 when `convergence_correctness_rate !== null` (`behavioral_metrics.py:222-234,567`); t = `threads_analyzed` | a mean of rates, not a quality judgement |
| W20 | "Not measured" (composite: "Not measured (0 threads)"; every tile score) | Metrics | `threads_analyzed === 0` (`behavioral_metrics.py:206-210`) | the 0.0 values are defaults, not measurements |
| W21 | "Behavioral metrics: <W1 messages>", "Metric history: <W1 messages>", Retry for each | Metrics | HTTP status of the two routes | replaces the raw exception text |
| W22 | holders as callsigns (id when unknown); "None (explicit grants only)" | Locker | `held_by` ids (`tools.py:64-91,108,126`); store `agents` | explicit grants only |
| W23 | "Held by lists explicit grants only, as the ship could read them; access from rank and department is not listed." | Locker header | `tools.py:55-60,81-82,88-89` | a failed grant read lists nobody |
| W24 | "Capability packs: <W1 messages>", Retry "Retry Capability packs"; header "INSTALLED PACKS" with no count while not read | Locker | `/api/packs` (`packs.py:39-61`) | not "disabled" |
| W25 | "Pack components: <W1 messages>", Retry "Retry Pack components" | Locker, expanded pack | `/api/packs/{name}`: 404 when disabled, missing or invalid (`packs.py:64-89`) | not "Loading" for ever |

Removed copy: "Fully qualified for …", "No billet assigned.", "No active assignments.", "No cognitive skills.", "No tool certifications.", "Loading service record...", "Loading coverage…", "No skills in the registry.", "QUALITY", "Computing behavioral metrics…", "Behavioral metrics will appear after the first dream cycle (Step 13).", "Facet breakdown (department × stimulus × occasion) lands with AD-569f.", "no explicit grants". "Unbilleted" (from the roster's post) and the Experience rows' "—" for absent text stay.

---

## 5. Implementation sections

### Section 1 (M1): the Service Record
`crewTruth.ts` (4.1); `ToolAccessList.tsx` and the `ProfileServiceTab.tsx` extraction (4.2); `ServiceRecord.tsx` (4.3, W1 to W13); pins P1 to P4. Tests 6.1, 6.2.

### Section 2 (M2): Skill Coverage and the Ship's Locker
`SkillCoverage.tsx` and `ShipsLockerPanel.tsx` (4.5, W14 to W16, W22 to W25); pins P5, P6. Tests 6.3, 6.4.

### Section 3 (M3): Behavioral Metrics
`types.ts` and `useStore.ts` (4.4); `BehavioralMetricsPanel.tsx` (4.5, W17 to W21); pins P7 to P10. Tests 6.5.

### Section 4 (M4): the browser spec, the series, mutation and docs
Section 9's config pair and spec; section 13's M4 row; section 14; section 17.

### 5.5 Pin changes (update, never delete; the reason inline as a comment on the case or line)

| # | File | Today | After | Reason |
|---|---|---|---|---|
| P1 | `src/components/personnel/ServiceRecord.test.tsx:118` | `toContain('COGNITIVE SKILLS (1)')` | `toContain('COGNITIVE SKILLS VISIBLE TO THIS RANK AND DEPARTMENT (1)')` | S1b-D6, W3. |
| P2 | `ServiceRecord.test.tsx:148,149,151` | `'No active assignments.'`, `'No tool certifications.'`, `'No cognitive skills.'` | `'No open assignments reported.'`, `'No tool certifications were returned.'`, `'None visible to this rank and department.'` | W6, W12, W4: each `[]` can come from a failed or absent source. `:147` and `:150` stay. |
| P3 | `ServiceRecord.test.tsx:154-161` | `it('3. honest-degrades to the summary header when every fetch fails'` … `:160` `getByText('No standing duties.')` | `it('3. a failed record read keeps the summary header and shows one status, not empty sections'`; `:158-159` stay; `:160` becomes `findByText('Service record: Request failed. Retry the request.')` and `queryByText('No standing duties.')` is null | W1: the stub answers 404, which the route sends only for an unknown agent (`crew.py:258-261`). |
| P4 | `ServiceRecord.test.tsx:163-168` | `it('4. fully-qualified billet renders the positive standing'` asserting only the test id | `it('4. a billet with no failed qualification says so, and that untested requirements are not reported'`, the test id kept, plus both W8 sentences and `queryByText(/Fully qualified/)` null | W8: `qualified` is true without any test (`billet_registry.py:198-213,216-221`). |
| P5 | `src/components/bridge/__tests__/ShipsLockerPanel.test.tsx:76` | `toContain('no explicit grants')` | `toContain('None (explicit grants only)')` | W22. `:73` (`'ezri, yeo'`) stays: the store's `agents` is empty in this file, so ids are the fallback. |
| P6 | `ShipsLockerPanel.test.tsx:151-158` | `it('packs honest-degrade does not break the catalog'` … `:157` `locker-packs-disabled` | `it('a failed packs read says so and does not break the catalog'`; `:156` stays; `:157` becomes the status text "Capability packs: Request failed. Retry the request." and `queryByTestId('locker-packs-disabled')` null | W24: a thrown read is a failure, never `enabled: false`. |
| P7 | `src/__tests__/BehavioralMetricsPanel.test.tsx:10-18` | `resetStore` sets `behavioralMetricsError: null` | drops that key; sets `behavioralMetricsResource: idleResource()` and `behavioralMetricsHistoryResource: idleResource()` | S1b-D2: the field is removed. |
| P8 | `BehavioralMetricsPanel.test.tsx:80-81` | `toHaveBeenCalledWith('/api/behavioral-metrics')` and `('/api/behavioral-metrics/history?limit=20')` | each with `expect.objectContaining({ signal: expect.any(AbortSignal) })` | `requestResource` passes a signal (`resourceState.ts:109`). Same routes. |
| P9 | `BehavioralMetricsPanel.test.tsx:136` | `toContain('after the first dream cycle')` | `toContain('The behavioral metrics engine is not running.')` and `data-reason` is `not_available` | W17. `:150` (no_data, the test id) stays. |
| P10 | `BehavioralMetricsPanel.test.tsx:189-197` | `it('renders error state when fetch rejects'` … `behavioral-metrics-error` contains `'network down'` | `it('a thrown read shows the shared failure status, not the raw error'` … the status named "Behavioral metrics status" reads "Behavioral metrics: Unavailable. Retry the request." and the panel text has no "network down" | W21: a thrown read is `unavailable` (`resourceState.ts:112-113`); exception text is not copy. |
| P11 | none else | | | Any other failure is a finding: stop and return it. Expected unchanged and run: `ServiceRecord.vision.test.tsx` (its stubs carry `ok` and `json`, which `classifyResourceResponse` reads), `SkillCoverage.test.tsx`, the rest of `ShipsLockerPanel.test.tsx` and `BehavioralMetricsPanel.test.tsx`, `CrewPersonnelConsole.test.tsx`, `CrewPersonnelConsole.preselect.ad1312s1a.test.tsx`, `ProfileServiceTab.test.tsx`, `ProfileServiceTab.inspect.ad1312s1a.test.tsx`, `crewTruth.ad1312s1a.test.ts`, `CrewRosterPanel.states.ad1312s1a.test.tsx`, `closedSurfaces.ad1202.test.tsx`, `singleEntry.guard.ad1308.test.ts`. |

**`?raw` source-scan tests** (section 25, row 20: 46 hits in 30 files). None reads an S1b file except `singleEntry.guard.ad1308.test.ts` (all production sources, for the three room initializers, which S1b does not call) and `App.bf710.test.tsx` (`App.tsx`, `BridgePanel.tsx`, `ApprovalsCenterPanel.tsx`; S1b changes none).

---

## 6. Vitest tests (named cases)

### 6.1 `src/components/crew/__tests__/crewTruth.records.ad1312s1b.test.ts` (2; M1)
1. `reportedNumber keeps 0, 4 and 0.5 and gives null for undefined, null, NaN, Infinity and "4"`.
2. `callsignOf gives the callsign of a known id, and the id for an unknown id, an empty callsign, a non-string callsign and the ids "constructor" and "__proto__"`.

### 6.2 `src/components/personnel/__tests__/ServiceRecord.truth.ad1312s1b.test.tsx` (16; M1)
`fetch` stubbed per case with `vi.stubGlobal`, keyed by path; restored in `afterEach`.
1. `a 503 record read shows one "Service record: Unavailable. Retry the request." and no Developmental skills, cognitive heading, billet standing, assignments, Episodes or TOOL ACCESS; the summary's callsign and post still show`.
2. `a thrown record read shows "Service record: Unavailable. Retry the request."; a 404 shows "Service record: Request failed. Retry the request."`.
3. `Retry Service record reads the record again, and a 200 then renders the sections and removes the status`.
4. `a record with a malformed member (cognitive_skills [null]; active_assignments [{ id: "w", title: 7 }]; billet.missing_qualifications [null]; tools [3]) is a failed read each time, never a render error`.
5. `without skill_count and episode_count the two rows read "Not reported" and no "0"; with skill_count 0 the row reads "0"`.
6. `without cognitive_skills the cognitive block reads "Not reported."; with [] it reads "None visible to this rank and department."`.
7. `without duties the block reads "Standing duties not reported."; with [] it reads "No standing duties."`.
8. `active_assignments [] reads "No open assignments reported." and never "No active assignments."`.
9. `a record without billet reads "No billet reported."`.
10. `qualified true reads both W8 sentences and never "Fully qualified"`.
11. `qualified false reads "Failed qualifications on record for Operations Officer:" with each name; a billet without qualified reads "Qualification standing not reported."`.
12. `the populations are named: the W3 heading with its count, and W13 above the Capabilities panel`.
13. `tools ["web_search", "file_reader"] list as file_reader then web_search under "TOOL ACCESS (2)" with the S1a note; a record without tools reads "Tool access not reported."`.
14. `a failed /tools read shows "Tool certifications: Request failed. Retry the request." and no "No tool certifications"; an empty list reads "No tool certifications were returned."`.
15. `a late answer for the previous crew member never lands on the next: with agent A's record pending, rerender with agent B; B's record renders, A's answer then resolves and changes nothing, and A's request signal is aborted`.
16. `the vision toggle is hidden while a crew member's record loads, never showing the previous member's value, and after a failed record read it seeds from the summary`.

### 6.3 `src/components/personnel/__tests__/SkillCoverage.states.ad1312s1b.test.tsx` (6; M2)
1. `a fetcher rejecting with ResourceReadError('unavailable') shows "Skill coverage: Unavailable. Retry the request." and no summary or "No skills"; Retry calls it again and a result renders`.
2. `a fetcher rejecting with a plain Error shows "Skill coverage: Request failed. Retry the request."; while pending it shows "Skill coverage: Loading."`.
3. `fetchCoverageApi with fetch stubbed: 200 resolves the payload, 500 rejects 'failed', 503 rejects 'unavailable', and the call carries a signal`.
4. `fetchCoverageApi rejects 'failed' for skills [null] and for a holder whose agent_id is not a string; the panel shows the failure and does not throw`.
5. `an empty result shows W15 and no summary line`.
6. `a non-empty result shows the summary and W16`.

### 6.4 `src/components/bridge/__tests__/ShipsLockerPanel.truth.ad1312s1b.test.tsx` (9; M2)
Store `agents` seeded with `ezri` (callsign "Ezri"), `kira` ("Kira") and `nameless` (callsign ""); reset in `afterEach`.
1. `tool and skill holders read as callsigns ("Ezri, Kira"), an unknown id and an empty callsign as the id`.
2. `an empty holder list reads "None (explicit grants only)" and never "no explicit grants"`.
3. `the header carries W23`.
4. `five holders read as three callsigns and "+2"`.
5. `a fetchPacks rejecting with ResourceReadError('unavailable') shows "Capability packs: Unavailable. Retry the request.", no disabled note and a header "INSTALLED PACKS" with no count; Retry with enabled false then shows the disabled note and "INSTALLED PACKS (0)"`.
6. `fetchPacks with fetch stubbed: a 500 rejects 'failed', a 200 with enabled false resolves, and the call carries a signal`.
7. `fetchPacks rejects 'failed' for packs [null]; the panel shows the failure and does not throw`.
8. `a pack-detail read that fails shows "Pack components: Request failed. Retry the request." instead of "Loading components…", and Retry Pack components loads them`.
9. `a pack-detail answer for a pack that is no longer expanded never shows under the expanded one`.

### 6.5 `src/__tests__/BehavioralMetricsPanel.truth.ad1312s1b.test.tsx` (12; M3)
Real store; `fetch` stubbed per case; the metrics fields reset in `beforeEach` and `afterEach`.
1. `not_available reads W17 with data-reason "not_available", and the panel text holds no "dream cycle (Step 13)"`.
2. `no_data reads W18 with data-reason "no_data"`.
3. `the composite reads "COMPOSITE", "65%" and "(5 measures, 5 threads)"; with convergence null "(4 measures, 5 threads)"; never "QUALITY"`.
4. `threads_analyzed 0: the composite reads "Not measured (0 threads)", every tile score reads "Not measured", and no "0%" or "0.00" appears`.
5. `history with two measured snapshots and one with threads_analyzed 0 draws a polyline of two points`.
6. `the panel text holds no "AD-" and no "Step 13"`.
7. `a 500 latest read with a JSON body shows "Behavioral metrics: Request failed. Retry the request." and no tiles`.
8. `a thrown read shows "Behavioral metrics: Unavailable. Retry the request." and no exception text; Retry Behavioral metrics reads both routes again`.
9. `a history whose snapshots hold null is a failed history read: "Metric history: Request failed. Retry the request." shows, the tiles render from latest, and nothing throws`.
10. `a refresh that fails after a successful one keeps the tiles and shows "Stale: showing last successful result."`.
11. `a second refresh supersedes the first: the first's late answer never lands, its signal is aborted, and latest is the second's snapshot`.
12. `closing the panel aborts an in-flight read and leaves loading false; reopening reads again`.

**Total: 45** (2 + 16 + 6 + 9 + 12). The plan's estimate was 44 (section 26, row 14).

---

## 7. What jsdom proves and what only a browser proves

| Property | jsdom | Browser (section 9) |
|---|---|---|
| A failed record read is one status, not a page of zeros | 6.2-1, 6.2-2, P3 | D1 |
| Absent fields read "Not reported"; the billet line claims no test | 6.2-5 to 6.2-11 | D1 (after Retry) |
| Metrics tells its two empty states apart | 6.5-1, 6.5-2 | D2 |
| Holders by callsign; a failed pack read is not "disabled" | 6.4-1, 6.4-5 | D3 (the real store's `agents` from the state snapshot) |
| A failed coverage read is not zero skills | 6.3-1 | D4 |
| No render error from a malformed member | 6.2-4, 6.3-4, 6.4-7, 6.5-9 | the `browserErrors` assertion of every test |

---

## 8. Hazards

The four classes S1a's review found, as they apply here:

- **A poll that aborts every answer slower than its period** (S1a M2 round 1). S1b adds no timer. A metrics refresh supersedes the previous one by design (6.5-11); nothing may call `refreshBehavioralMetrics` on a timer. Skill Coverage and the Locker read once per open and on Retry.
- **A non-string field passing a validator and throwing later** (S1a M2 round 1, F170). Every validator checks each member the render reads (S1b-D10; 6.2-4, 6.3-4, 6.4-7, 6.5-9).
- **A late answer for the previous crew member landing on the next** (S1a campaign E21, E26). The Service Record aborts on agent change and shows a state only when its identity matches (6.2-15); the pack detail applies only to the expanded pack (6.4-9); a superseded metrics refresh writes nothing (6.5-11).
- **A hand-over consumed before the data it selects has arrived** (S1a M3). S1b adds no hand-over and does not touch the Personnel preselect. Its analogue is the vision toggle, a write control seeded from the record: it is cleared on agent change and seeded only when the read settles (S1b-D4, 6.2-16).

Also:

- **`service-record` must stay mounted** in every state (`CrewPersonnelConsole.test.tsx:74`; preselect test `:41`).
- **Personnel's tests answer the record read with other bodies.** Under `CrewPersonnelConsole.test.tsx` the record read may now show W1; those tests assert only the pane's mount. Any other change there is a finding.
- **`ServiceRecord.test.tsx`'s stubs have no `status`.** `classifyResourceResponse` reads `status` for 401/403/404/410/503 and `ok` otherwise (`resourceState.ts:68-78`); `{ ok: true }` is classified by its body, `{ ok: false, status: 404 }` as `failed`. No stub change is needed.
- **`ShipsLockerPanel.test.tsx` cases without `fetchPacks`** reach the real reader in jsdom; a relative-URL fetch rejects, which now shows W24 instead of the disabled note. Only P6 asserts the packs area.
- **`behavioralMetricsError` has no reader** outside the panel, its test and the store (section 25, absence 3).
- **The S1a spec's Personnel step now renders tool access in the record pane too.** C1 asserts `TOOL ACCESS (2)` before Personnel opens; M4 reruns the S1a config.
- **Personnel at 390.** The record pane is mostly off-screen (F156). D1 and D4 assert DOM text and press controls by keyboard (focus and Enter), never by pointer.

---

## 9. The browser spec (`ui/e2e/ad1312s1b-records.spec.ts`)

**Config pair.** `ui/playwright.ad1312s1b.config.ts` and `ui/vite.ad1312s1b.config.ts`, cloned from S1a's pair (`ui/playwright.ad1312s1a.config.ts:1-41`, `ui/vite.ad1312s1a.config.ts:1-18`) with: env `PROBOS_AD1312S1B_PORT`, default **5217**, and its error text; `testMatch: 'ad1312s1b-records.spec.ts'`; `outputDir: './test-results/ad1312s1b'`; the vite config name in `webServer.command`. Projects `w390` and `w1440` and every other setting as S1a's pair.

**Setup.** Copy S1a's spec setup: imports, `assetPaths`, `missingDependencyFiles`, `fixtures()` with its 23 first-load keys and the journey keys (`ui/e2e/ad1312s1a-crew.spec.ts:1-226`), `attachJson`, `reportOnly`, `beforeEach` (`:228-256`), `openApp` (`:292-300`), `openNavigate`, `openFromBand` and the roster helpers (`:302-345`). Change the `afterEach` (`:260-274`) in one place: the delivered-key anchor is per test (`let anchor: string`, set by each test), not always `MANIFEST`. Add fixtures:

- `GET /api/behavioral-metrics`: `{ status: 'not_available', message: 'Behavioral metrics engine not wired' }`; `GET /api/behavioral-metrics/history?limit=20`: `{ status: 'not_available', snapshots: [] }`.
- `GET /api/tools/catalog`: tools `file_reader` (held_by `['ezri', 'kira']`) and `db_query` (held_by `[]`), skills `[]`, mesh `[]`, MCP `[]`, counts to match.
- `GET /api/packs`: `fixtureStatus(503, { detail: 'packs unavailable' })`.
- `GET /api/skills/coverage`: `fixtureStatus(503, { detail: 'coverage unavailable' })`.

Add any other fixture only from an entry of `evidence.deniedHttp`, by its exact key.

- **D1. `a service record that cannot be read says so once, and Retry recovers`.** Anchor `RECORD`. `RECORD` answers `fixtureStatus(503, { detail: 'Agent capital service not available' })`. Band Crew, the Ezri row, the room's **Service** tab, **Manage access in Personnel** (S1a C1's path, `:353-396`). In `[data-testid="personnel-record-pane"]`: the text "Service record: Unavailable. Retry the request." occurs once, and "Developmental skills" does not occur. Replace `RECORD` with `{ agent_id: 'ezri', callsign: 'Ezri', department: 'science', rank: 'lieutenant', tools: ['file_reader'], active_assignments: [], billet: { billet_id: 'science-officer', title: 'Science Officer', qualified: true, missing_qualifications: [] } }`; focus **Retry Service record** inside the pane and press Enter. The pane then contains "Not reported", "No failed qualification on record for Science Officer.", "Requirements never tested are not reported here." and "TOOL ACCESS (1)", and not "Fully qualified".
- **D2. `behavioral metrics say when the engine is not running`.** Anchor `GET /api/behavioral-metrics`. `openApp`; `page.evaluate(() => window.__store.getState().openBehavioralMetrics())`. `[data-testid="behavioral-metrics-empty"]` has `data-reason="not_available"` and text W17; the panel contains neither "Step 13" nor "AD-569f".
- **D3. `the Ship's Locker names holders by callsign and says a failed pack read is a failure`.** Anchor `GET /api/tools/catalog`. `openApp`; `page.evaluate(() => window.__store.setState({ shipsLockerOpen: true }))`. `[data-testid="locker-tool-file_reader"]` contains "Ezri, Kira"; `[data-testid="locker-tool-db_query"]` contains "None (explicit grants only)"; "Capability packs: Unavailable. Retry the request." is visible; `[data-testid="locker-packs-disabled"]` has count 0; W23 is visible.
- **D4. `a skill coverage read that fails is not zero skills`.** Anchor `GET /api/skills/coverage`. Personnel as in D1 (record answering `ezriRecord`); focus Personnel's **Skill Library** view button and press Enter. `[data-testid="personnel-skills-pane"]` contains "Skill coverage: Unavailable. Retry the request." and not "No skills in the registry." nor "0 skills".

**After every test:** S1a's assertions (`escapedHttp`, `escapedSockets`, `browserErrors` each `[]`; no key of `deliveries` or `deniedHttp` is a write), with the per-test anchor. Expected: 4 tests in 2 projects, 8 runs. Screenshots are not committed.

---

## 10. Proof that nothing else moved

**On screen:** the Service Record's status, "Not reported" values, billet line, population labels, tool access and certification status; Skill Coverage's status, empty text and limit note; Metrics' empty reasons, composite, "Not measured", statuses and the missing footer; the Locker's holder names, header note and pack statuses. Nothing else.

**Unchanged, and shown by:** every existing test except the pins of 5.5; the quarters' Service tab (S1a's 6.9 cases and `ProfileServiceTab.test.tsx`, unchanged); the S1a config and the M4 series (section 13).

---

## 11. What does not change (do not build)

- `CapabilityPanel.tsx` (both modes), `StandingOrders.tsx`, `SkillManagement.tsx`, `ToolCertifications.tsx`, `ProfileHealthTab.tsx`, `CrewPersonnelConsole.tsx`, `AgentProfilePanel.tsx` (S4 or untouched); `NotebooksPanel.tsx`, `KnowledgeBrowserPanel.tsx`, `knowledge/*` (S2); `settings/*` (S3).
- The Locker's catalog read and its states (F172); the metrics panel's refresh, close and Escape controls (F173); the Service Record's Trust row (F175); the vision toggle's write.
- Every backend file, `desktop/`, every existing Playwright config and spec, `e2e/_helpers.ts`. No storage key, destination kind or host rule.

---

## 12. Data honesty

The Service Record shows what `/api/crew/{id}/record` returned and says when it could not be read; "Not reported" means the field was absent, which the ACM does when a subsystem is absent or fails. The billet line says no failed qualification is on record; it cannot say a test was passed until R2(b). "No open assignments reported" may hide a work-store failure (R2(a)). Skill Coverage cannot tell an empty registry from absent services, nor a real gap from an unread profile (R2(c)); its text says so. The metrics composite is a mean of rates; "Not measured" marks a snapshot with no analysed thread. The Locker's holders are explicit grants the ship could read; access from rank and department is not listed. The browser tests use a fixtured server.

---

## 13. Milestones (each a bounded Builder delegation, at most about 150 tool calls)

Run everything from `ui/` in the build worktree. Never use `D:\ProbOS\ui`, never `--outDir`, and never the default `playwright.config.ts` (#2034 F56). Run `npm ci` and Playwright only when the orchestrator says the host is free; the orchestrator runs each browser config one at a time through its host-check wrapper (`--project <p> <spec>:<line>` is refused: run a single test with `<spec>:<line>` alone; S1a section 28 item 2). Run `npx tsc -b` after every milestone; it does not check `ui/e2e/`.

| M | Builds | Focused gate (new + immediate consumers): `npx vitest run <files>` then `npx tsc -b` | Browser budget |
|---|---|---|---|
| M0 | nothing | Re-run section 25's commands at the build base. Every anchor of sections 1 and 4, every "Today" cell of 5.5 and every absence must hold, or stop and return the drift. `git diff --stat fa3f8430 HEAD -- ui` may list only files outside S1b's footprint. | none |
| M1 | Section 1 | 6.1, 6.2 (18); P1 to P4; `src/components/personnel/ServiceRecord.test.tsx`, `ServiceRecord.vision.test.tsx`, `CrewPersonnelConsole.test.tsx`, `__tests__/CrewPersonnelConsole.preselect.ad1312s1a.test.tsx`; `src/components/crew/__tests__/crewTruth.ad1312s1a.test.ts`; `src/components/profile/__tests__/ProfileServiceTab.test.tsx`, `ProfileServiceTab.inspect.ad1312s1a.test.tsx`; `src/components/__tests__/CrewRosterPanel.states.ad1312s1a.test.tsx` (`trustFromWire`) | none |
| M2 | Section 2 | 6.3, 6.4 (15); P5, P6; `src/components/personnel/SkillCoverage.test.tsx`; `src/components/bridge/__tests__/ShipsLockerPanel.test.tsx`; `CrewPersonnelConsole.test.tsx` (mounts `SkillCoverage`); `closedSurfaces.ad1202.test.tsx` | none |
| M3 | Section 3 | 6.5 (12); P7 to P10; `src/__tests__/BehavioralMetricsPanel.test.tsx`; `src/navigation/__tests__/singleEntry.guard.ad1308.test.ts`; every test that imports `stations.tsx` (M0 lists them with Grep) | none |
| M4 | Section 4 | The S1b spec (8 runs). The S1a config (8 runs). Then, one at a time: `ad1202`, `ad1308s3a`, `issue1369` (only its known F35a failure at `conversation-viewport.spec.ts:387` is expected). Then section 14 (the campaign of record), `npm run build` into the build worktree's `ui/dist` only, and the docs (section 17). | about 1 min for S1b + 1 min for S1a + about 10 min for the three + about 10 min of mutation rows |

**Order:** M0, M1, M2, M3, M4. M1, M2 and M3 touch disjoint production files (M1 also edits `crewTruth.ts`, which M2's Locker imports: build M2 after M1).

---

## 14. Mutation table (run once against the final tree; that run is the campaign of record: record the base tree and each mutated file's sha256, and which rows to rerun if a file differs)

| # | File | Mutation | Must fail |
|---|---|---|---|
| 1 | `ServiceRecord.tsx` | record-derived rows render whatever the record status | 6.2-1, 6.2-2, P3 |
| 2 | `ServiceRecord.tsx` | `rec.skill_count ?? 0` restored | 6.2-5 |
| 3 | `ServiceRecord.tsx` | `qualified` true reads "Fully qualified for …" | 6.2-10, P4 |
| 4 | `ServiceRecord.tsx` | `isCrewRecord` stops checking `cognitive_skills` members | 6.2-4 |
| 5 | `ServiceRecord.tsx` | no abort and no identity check on agent change | 6.2-15 |
| 6 | `ServiceRecord.tsx` | `active_assignments []` reads "No active assignments." | 6.2-8, P2 |
| 7 | `ServiceRecord.tsx` | a failed certifications read becomes `[]` | 6.2-14 |
| 8 | `ServiceRecord.tsx` | the vision seed is not cleared on agent change | 6.2-16 |
| 9 | `crewTruth.ts` | `reportedNumber(undefined)` is 0 | 6.1-1, 6.2-5 |
| 10 | `crewTruth.ts` | `callsignOf` returns an empty callsign | 6.1-2, 6.4-1 |
| 11 | `ToolAccessList.tsx` | the empty text reads "No tools wired" | 6.2-13 or S1a 6.9-2 (whichever covers the empty list), else a missing pin |
| 12 | `SkillCoverage.tsx` | a failed read resolves zeros | 6.3-1, 6.3-2, 6.3-3 |
| 13 | `SkillCoverage.tsx` | holders not validated | 6.3-4 |
| 14 | `SkillCoverage.tsx` | summary shown for an empty result | 6.3-5 |
| 15 | `ShipsLockerPanel.tsx` | `heldByLabel` ignores `agents` | 6.4-1 |
| 16 | `ShipsLockerPanel.tsx` | a failed packs read sets `enabled: false` | 6.4-5, P6 |
| 17 | `ShipsLockerPanel.tsx` | the header shows `(0)` on a failed packs read | 6.4-5 |
| 18 | `ShipsLockerPanel.tsx` | a failed detail read leaves the detail null | 6.4-8 |
| 19 | `ShipsLockerPanel.tsx` | the detail identity check removed | 6.4-9 |
| 20 | `useStore.ts` | the latest read ignores `ok` (any JSON body validates as a snapshot when it has `status: 'ok'`, else empty) | 6.5-7 |
| 21 | `useStore.ts` | `not_available` and `no_data` map to the same reason | 6.5-1, 6.5-2, P9 |
| 22 | `useStore.ts` | history members not validated | 6.5-9 |
| 23 | `useStore.ts` | a failed refresh clears `behavioralMetricsLatest` | 6.5-10 |
| 24 | `useStore.ts` | refresh does not abort the previous one | 6.5-11 |
| 25 | `useStore.ts` | close neither aborts nor clears loading | 6.5-12 |
| 26 | `BehavioralMetricsPanel.tsx` | the "Not measured" guard removed | 6.5-4 |
| 27 | `BehavioralMetricsPanel.tsx` | unmeasured snapshots kept in the sparkline | 6.5-5 |
| 28 | `BehavioralMetricsPanel.tsx` | the measure count is always 5 | 6.5-3 |
| 29 | `BehavioralMetricsPanel.tsx` | `onRetry` not passed to the status | 6.5-8 |
| B1 | `ServiceRecord.tsx` | row 1 | D1, both projects |
| B2 | `useStore.ts` | row 21 | D2, both projects |
| B3 | `ShipsLockerPanel.tsx` | row 15 | D3, both projects |
| B4 | `ShipsLockerPanel.tsx` | row 16 | D3, both projects |
| B5 | `SkillCoverage.tsx` | row 12 | D4, both projects |

**Expected to survive, with the reason:** a change of a status line's colour or padding (presentation; the cases assert text and roles); a change of the locale text inside `<time>` (the cases assert `dateTime`). Any other survivor is shown to be an equivalent, with evidence, or becomes a pin (S1a found seven such pins with campaign probes; the Builder adds probes for each guard that no row names).

---

## 15. Section audit (the Builder fills the evidence column)

| Section | Milestone | Evidence |
|---|---|---|
| 1 the Service Record | M1 | 6.1, 6.2 (18); P1 to P4; rows 1 to 11; D1 |
| 2 Skill Coverage and the Locker | M2 | 6.3, 6.4 (15); P5, P6; rows 12 to 19; D3, D4 |
| 3 Behavioral Metrics | M3 | 6.5 (12); P7 to P10; rows 20 to 29; D2 |
| 4 browser, series, docs | M4 | 8 + 8 runs; the three configs' counts; B1 to B5; the trackers |

---

## 16. Dependencies

- Nothing must merge first: S1a is in the base (`fa3f8430`).
- S2 may run in parallel: it shares no file with S1b (plan section 1); both edit `useStore.ts` in different actions (S1b: the metrics actions only).
- R2 (posted on #1366 with R1 to R6) is not built; S1b states its limits in W6, W8, W15 and W16. If R2 lands first, the wording table is re-read before the build (plan section 10, risk 2).
- The gate, the PR and the merge follow `.github/agents/orchestrator.agent.md` (**Gate, Batch and Push**, **Selected gate**, **Nightly merge freeze**).

---

## 17. Tracking

**`PROGRESS.md`** (newest first, at the top):

```markdown
**AD-1312 slice 1b (2026-MM-DD), #1366 -- the records say what they do not know; UI only.**
- Service Record: a failed read is one status with Retry; absent fields read "Not reported"; the billet line says no failed qualification is on record and that untested requirements are not reported (never "Fully qualified"); the cognitive populations are named; tool access from the record is listed; a failed certification read says so.
- Skill Coverage: a failed read is a failure; an empty result and possible false gaps are stated.
- Behavioral Metrics: "engine not running" and "nothing computed yet" told apart; the composite named with its measures and threads; "Not measured" for an unanalysed snapshot; no roadmap copy; a failed read says so instead of showing the exception text.
- Ship's Locker: holders by callsign; holder lists are explicit grants only; a failed pack or pack-detail read says so.
- Not claimed: screen readers, touch, Safari and Firefox; Personnel's layout at 390 px (F156); R2's per-requirement and per-block states.
```

**`DECISIONS.md`:** a standalone, newest-first entry "AD-1312 slice 1b" with S1b-D1 to S1b-D11, each marked "decided by the Architect".

**#2034:** F171 to F175 (section 22) in a new comment, after a duplicate search. **#1366:** after the merge, the acceptance progress of section 18 item 8. **Ledger:** regenerate, then `--check`. **`roadmap.md`:** nothing.

---

## 18. Acceptance criteria

0. M0 passes.
1. Every milestone's focused list is green and `npx tsc -b` is clean.
2. Only the pins of 5.5 change, each with its inline reason.
3. The S1b config passes 8 runs and the S1a config 8 runs, with the escape arrays and browser errors empty and no write request delivered or denied; `ad1202`, `ad1308s3a` and `issue1369` pass as before (`issue1369` fails only at `:387`, F35a).
4. Every string of 4.6 appears where it says, derived from the field it names, and no new string claims more than its field; every string of 4.6's removed list is gone from the four panels.
5. No validator lets a malformed member reach a render (6.2-4, 6.3-4, 6.4-7, 6.5-9).
6. Every mutant of section 14 fails a named test, or its survival is explained.
7. `npm run build` writes only the build worktree's `ui/dist`. `scripts/gen_ad_ledger.py --check` passes.
8. #1366's acceptance after S1b: line 2 (inherited access, qualification, competence and availability independent, no absent-evidence zero or false ceiling) **met for the record panels as far as the routes report** (qualification per requirement and trust wait for R2, R6 and S4); "unknown/unmeasured is not zero" **met** for the Service Record, Skill Coverage and Metrics; the other lines are later cuts.
9. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

---

## 19. Review brief (paste to the Diff Reviewer)

> **Change.** AD-1312 slice 1b, UI only. Personnel's Service Record reads its record and certifications through the resource model, shows one status when the record cannot be read, and states absent fields, the billet standing and the skill populations without claiming more than the route; the quarters' tool access list is extracted and reused. Skill Coverage, the Ship's Locker's packs and pack details, and Behavioral Metrics (two new store resources; `behavioralMetricsError` removed) show failures on `ResourceStatus`; Metrics tells its two empty statuses apart and says "Not measured"; the Locker shows callsigns. Contract: `prompts/ad-1312-s1b-the-records-say-what-they-do-not-know.md`.
>
> **Properties.**
> 1. Every new string matches its row in 4.6 and claims no more than its field.
> 2. Every validator checks each member the render reads; no malformed body reaches a render.
> 3. A failed read never leaves "none", "0", "disabled" or "Loading" for ever on screen; a stale result is marked stale.
> 4. A result for a previous crew member, pack or refresh never lands on the current one; the vision toggle never shows a previous member's value.
> 5. `behavioralMetricsLatest`, `behavioralMetricsHistory` and `behavioralMetricsLoading` keep their meaning for their one reader; nothing reads `behavioralMetricsError`.
> 6. The quarters' Service tab renders the same DOM as before; `CapabilityPanel`, `StandingOrders`, `SkillManagement` and `CrewPersonnelConsole` are unchanged.
> 7. No storage key, backend file, Playwright config other than the new pair, or `?raw`-scanned line changed.
>
> **Consumers.** `CrewPersonnelConsole` (mounts `ServiceRecord` and `SkillCoverage`), `ProfileServiceTab`, `App.tsx` (mounts the metrics panel and the Locker), the Bridge's Metrics and Locker rows (`stations.tsx:131-132,182-183`), and the S1a spec.
>
> **Live probes.** None.

---

## 20. The Captain's live check (after he rebuilds `ui/dist`; no restart; about five minutes)

1. Hard-refresh (Ctrl+F5).
2. Open **Personnel**, select a crew member. The billet line reads "No failed qualification on record for …" with "Requirements never tested are not reported here." (or lists failed ones); **Tool access** lists tool ids; the cognitive heading says "visible to this rank and department".
3. Open **Skill Library** in Personnel: Skill Coverage shows its summary and the line about unread profiles.
4. Open **Metrics** from the Bridge: either the tiles with "COMPOSITE … (n measures, t threads)", or one sentence saying the engine is not running or nothing is computed yet. No "Step 13", no "AD-569f".
5. Open **Ship's Locker**: holders are callsigns, the header says holder lists are explicit grants only, and the packs section shows the disabled note (packs are off by default) rather than a failure.

---

## 21. PR text rules

The subject carries no `AD-`/`BF-` and none of close, fix or resolve, for example: `HXI: the record panels say what they do not know (slice 1b)`. Body:
- UI only; rebuild `ui/dist`, no restart;
- the decisions the Captain can overrule, each "decided by the Architect": the billet wording (W8), the removed `behavioralMetricsError` (S1b-D2), the population labels (S1b-D6), callsigns from the live agent map (S1b-D5);
- review rounds, `Size findings: <n>`, and the broad gate's label and kind per **Selected gate**;
- it ends with `Refs #1366.`

Before the merge the orchestrator runs `scripts/nightly_status.py --check-merge`.

---

## 22. Follow-ups (filed on #2034 after the merge, with a duplicate search)

| # | Finding | Evidence | Owner |
|---|---|---|---|
| F171 | A failed standing-orders read shows "No standing orders.": the tier list and the directives queue share one component, so the failure cannot be shown without a prop on it. | `ServiceRecord.tsx:181,194`; `StandingOrders.tsx:63,146-147` | S4 |
| F172 | The Locker's catalog read is not on `ResourceStatus` and has no Retry. | `ShipsLockerPanel.tsx:150,209-210` | S4 (the Locker on the overlay lifecycle) |
| F173 | Metrics' refresh and close are `div` elements with click handlers only. | `BehavioralMetricsPanel.tsx:253-275` | S4 |
| F174 | `StandingOrders`' directives read and `SkillManagement`'s reads turn a failure into an empty list. | `StandingOrders.tsx:70-83`; `SkillManagement.tsx:73,87` | S4 |
| F175 | The Service Record's Trust row shows a formatted score that may be the prior. | `ServiceRecord.tsx:415`; `acm.py:483-484` | S4 with R6 |

Not worsened: F35a, F154 to F170 (S1b edits none of their sites except F164's list, which it reuses unchanged).

---

## 23. Prior Art and Blind Spots

Date used for overdue checks: **2026-12-12**.

| Source | Decision | Reason |
|---|---|---|
| S1a's `ResourceStatus`, `readResource` and the store-resource pattern (`useStore.ts:2007-2027`) | **Adopt** | One vocabulary and one read model across the lane. |
| Stripe Apps empty-state guidance: an empty state is for a successful load with no results; a failed fetch gets an explanation and a retry ([docs.stripe.com](https://docs.stripe.com/stripe-apps/patterns/empty-state.md)) | **Adopt** as the rule of W1, W15, W17, W18, W24 | It is the distinction this slice draws. |
| A practitioner report that three similar empty states on one dashboard were three bugs ([dev.to](https://dev.to/137foundry/how-we-refactored-three-empty-states-out-of-a-production-dashboard-4gef)) | **Adopt** as a review property (19, property 3) | Matches Metrics' two collapsed statuses. |
| Using a sentinel such as -1 to tell zero from missing data ([Dynatrace community](https://community.dynatrace.com/t/be-able-to-use-no-data-result-on-dashboard-to-change-the-tile-red/56346.md)) | **Reject** | A sentinel is a number that can be read as a value; "Not reported" and "Not measured" are words. |
| `docs/research/reference-projects.md` | **Considered, deferred** | No listed project covers record-panel availability wording; no row was examined or updated. |

**Blind spots named:** the vision toggle showing a previous member's value during a load (6.2-16); a non-OK JSON body read as a snapshot (problem 8); unmeasured snapshots drawn as zero points (problem 9); a failed per-agent grant read making a holder list look empty (W23); `crew_count` counting crew whose profiles were not read (W16); pack details loading for ever (problem 11).

---

## 24. Risks not closed

| # | Risk | Mitigation |
|---|---|---|
| R1 | The Captain prefers "Fully qualified" or another billet wording. | W8 is one string; P4 and 6.2-10 move with it. |
| R2 | R2 lands with semantics that make a W string stale. | Plan risk 2: re-read before build; each W names its field. |
| R3 | A spec outside the M4 list opens the Service Record, Metrics or the Locker without stubs. | The `deniedHttp` evidence names it; a denied read now shows a status, not a false empty. |
| R4 | Screen readers, touch, Safari and Firefox were not run; Personnel at 390 px is off-screen (F156). | Not claimed. |

---

## 25. Verified Against Codebase (2026-12-12, `fa3f8430b14a87181c155108e6bde569dafb6529`)

Run by the Architect on 2026-12-12 in `D:\ProbOS-worktrees\speech-hxi-s1b` (branch `feat/ad-1312-s1b-20261212`), with Read, Grep, Glob, `git`, `gh`, `WebSearch` and `scripts/ad_ceiling.py`.

| # | Command | Result (anchor: content) |
|---|---|---|
| 1 | `git log --oneline -3` | `fa3f8430b Merge pull request #2126` at HEAD |
| 2 | `git log --oneline f27d46aa..HEAD -- <the four S1b components> ui/src/store/useStore.ts ui/src/store/types.ts ui/src/components/crew/crewTruth.ts` | only S1a's `f5d003e41`, `1bc624562`, `25a9b6130` |
| 3 | `git diff --stat f27d46aa HEAD -- <the four S1b components>` | empty: none changed since the plan's base |
| 4 | `git diff --stat f27d46aa HEAD -- <their five test files> stations.tsx App.tsx` | empty |
| 5 | `git log --oneline f27d46aa..HEAD -- <the eight producers>` | only `db289a28a` (#2106), on `routers/system.py`; `git show db289a28a -- src/probos/routers/system.py \| grep -c -i behavioral` = 0 (the shutdown route; it shifts the metrics routes by 22 lines) |
| 6 | `wc -l` the four components, `crewTruth.ts`, `ResourceStatus.tsx`, `resourceState.ts` | 421, 125, 407, 324, 55, 45, 165 |
| 7 | Read `ServiceRecord.tsx:1-421` | `:81-82` tools typed; `:170-178` safeJson; `:179-183` three reads; `:187` record null; `:190-193` vision seed; `:300` `skill_count ?? 0`; `:311` cognitive heading; `:314`; `:332` `<CapabilityPanel agentId={agentId} />`; `:341-342`; `:357-362` billet; `:382`; `:395`; `:415` Trust; `:417` `episode_count ?? 0` |
| 8 | Read `acm.py:443-580`; `crew.py:235-394`; `billet_registry.py:173,180-225` | anchors of problems 1 to 3 and 6; `allow_untested: bool = True` at `:173` |
| 9 | Read `SkillCoverage.tsx:1-125`; `skills.py:40-123` | `:44` non-OK zeros; `:60` catch zeros; `:77-85`; `:125` export; producer `:59-63,73-85,107-123` |
| 10 | Read `BehavioralMetricsPanel.tsx:1-407`; `useStore.ts:2176-2215`; `types.ts:1244-1269` | panel `:236-239`, `:281-297`, `:314`, `:330-333`, `:403`; store `:2181-2214`, `:2189-2196` the collapse; `BehavioralSnapshot` `:1248-1269`, `threads_analyzed` `:1267` |
| 11 | Grep `behavioralMetrics…` in `ui/src/store`; count in `ui` | `useStore.ts:708-712,888,1845-1849,2182-2211`; 43 occurrences in 4 files (store 22, panel 5, its test 15, `stations.tsx` 1) |
| 12 | Read `system.py:703-731`; Grep `behavioral_metrics.py`; Read `:196-267` | `:708-713` the two statuses; `:707` cached; engine `:206-210`, `:222-234`; `:567` correctness `None` without a verified convergence |
| 13 | Grep `_behavioral_metrics_engine\|compute_metrics(` in `src/probos` | `runtime.py:1431,3329-3332`; `dreaming.py:173,1758-1760` |
| 14 | Read `ShipsLockerPanel.tsx:1-324`; `tools.py:40-129`; `packs.py:30-89`; Grep `def describe_scan` | `:62`, `:86`, `:107-111`, `:142`, `:150`, `:156`, `:191-193`, `:209-210`, `:258-266`, `:296-297`; `tools.py:55-60,64-91,108,126`; `packs.py:48-61,64-89` |
| 15 | Read `ServiceRecord.test.tsx:1-175`, `ServiceRecord.vision.test.tsx:1-107`, `SkillCoverage.test.tsx:1-73`, `ShipsLockerPanel.test.tsx:1-210`, `BehavioralMetricsPanel.test.tsx:1-200`; Grep `threads_analyzed\|makeSnapshot({` in the last | the "Today" cells of 5.5; `threads_analyzed: 5` at `:47` only |
| 16 | Read `resourceState.ts:1-166`, `ResourceStatus.tsx:1-45`, `crewTruth.ts:1-55`, `ProfileServiceTab.tsx:115-214` | `classifyResourceResponse` `:62-85`; `requestResource` `:87-118`; `readResource` `:141-153`; `trustFromWire` `:15-17`; `toolAccessFromRecord` `:50-55`; tool access block `:145-205`, note `:140-141`, identity rule `:171-173`; `_DIM` `:25` |
| 17 | Read `useStore.ts:2004-2033`; Grep `AbortController\|crewManifestResource:` | module controllers `:201-202`; pattern `:2007-2027`; `isCrewManifestPayload` `:212` |
| 18 | Read `types.ts:75-92`; Grep `agents.get(` in `ui/src/components` | `Agent.callsign` `:78`; `agents: Map<string, Agent>` `useStore.ts:527`; `CapabilityRequestCard.tsx:38` |
| 19 | Read `StandingOrders.tsx:60-159`; Grep `SkillManagement.tsx`; Read `agents.py:1278-1320` | `:146-147` "No standing orders."; `:70-83` directives; `SkillManagement.tsx:73,87,183`; skills population |
| 20 | Grep `\?raw['"]` in `ui/src` (content and count) | **46 hits in 30 files**; none reads an S1b file except `singleEntry.guard.ad1308.test.ts:11` (all sources) and `App.bf710.test.tsx:44-46` |
| 21 | Glob `ui/playwright.*.config.ts`; Grep `\b5[12][0-9]{2}\b` in `ui/*.config.ts`; Grep `5217\|5216` in `ui` | 19 configs (20 with `playwright.config.ts`); fixed ports 5187 to 5215, odd; 5217: no file |
| 22 | Read `ui/e2e/ad1312s1a-crew.spec.ts:183-332`; Grep its helpers; Read `_helpers.ts:42-65`; `ad1202-bridge-shell.spec.ts:177-224` | the harness section 9 copies; `EZRI` `ezri`/"Ezri", `KIRA` `kira`/"Kira"; store writes `:196-203` |
| 23 | `gh issue view 2034 --repo seangalliher/ProbOS --json comments \| grep -o -E "\bF1[6-9][0-9]\b" \| tail -n 12`; `… \| grep -c -E "\bF17[1-9]\b"` | highest F170; 0 matches for F171 to F179 |
| 24 | `gh issue view 1366 --repo seangalliher/ProbOS --json comments \| grep -o -E "\bF1[7-9][0-9]\b"` | F170 only; no R2 build reported |
| 25 | `d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py` | `CEILING: AD-1431`, `NEXT: AD-1432` (1682 issues, not truncated) |
| 26 | Grep `<SkillCoverage\|<ServiceRecord\|<ShipsLockerPanel\|<BehavioralMetricsPanel\|fetchCoverageApi\|fetchPacks\|…` in `ui/src` excluding tests; Grep `view === '` in `CrewPersonnelConsole.tsx` | `App.tsx:143,147`; `CrewPersonnelConsole.tsx:362-370` (skills view), `:471`; `fetchCoverageApi` used only in `SkillCoverage.tsx` |
| 27 | Grep `id: '…'` in `stations.tsx` | `:129-132` Personnel and Metrics; `:182-183` Locker |
| 28 | Read `PROGRESS.md:1-25` (the top, not a section read: BF-1049) | S1a's entry shape for section 17 |

### Absence Verified (2026-12-12)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| 1 | No main-lane commit touched the record, coverage, catalog or packs producers since S1a's base | row 5 | only `db289a28a` on `system.py`, 0 lines about metrics | yes |
| 2 | No file S1b edits changed on main since `f27d46aa` except S1a's own commits | rows 2 to 4 | S1a's three commits only | yes |
| 3 | Nothing outside the panel, its test and the store reads `behavioralMetricsError` | row 11 | store, panel, `BehavioralMetricsPanel.test.tsx`; `stations.tsx` calls only `openBehavioralMetrics` | yes |
| 4 | No test asserts the strings S1b removes, other than the pins | Grep `skill-coverage\|ships-locker-loading\|ships-locker-error\|locker-packs\|behavioral-metrics-(empty\|error\|loading)\|sr-billet\|No billet assigned\|No active assignments\|Fully qualified\|No tool certifications\|Catalog unavailable` in `ui` | the pinned lines of 5.5; `ShipsLockerPanel.test.tsx:50,106,129` (catalog and enabled-false paths, unchanged); `ToolCertifications.tsx:379` (production, S4) | yes |
| 5 | No R2 change has been built | row 24; row 5 | nothing | yes |
| 6 | Port 5217 is free | row 21 | none | yes |
| 7 | F171 is free | row 23 | 0 | yes |

---

## 26. Drift: the plan (section 4.1, drift rows 5 to 8) against the code at `fa3f8430`

| # | Plan claim | Now | Evidence |
|---|---|---|---|
| 1 | Metrics collapse at `useStore.ts:2119-2122` | `:2193-2196` (S1a's store additions) | row 10 |
| 2 | `system.py:686-690` | `:708-713` (`db289a28a`) | rows 5, 12 |
| 3 | `store/types.ts:1266` | `:1267` | row 10 |
| 4 | Skill Coverage's failure is `:60` | also `:44` (a non-OK answer resolves zeros) | row 9 |
| 5 | (not in the plan) | The metrics store ignores `ok` and validates no history member; a `null` member throws in render. Added (S1b-D1). | problem 8 |
| 6 | Composite "Not measured" only | Every tile and the sparkline too: all rates are defaults with no thread. Added. | `behavioral_metrics.py:206-210` |
| 7 | Third population "Runtime skills" | Claims more than the field; named "cognitive skills enabled for this crew member", in `ServiceRecord.tsx` (S1b-D6). | `agents.py:1279-1320` |
| 8 | Service Record: only the record read | The certification read also shows a failure as none: added. The standing-orders read: F171. | problem 6 |
| 9 | Locker: packs only | The pack-detail read loads for ever on failure: added. | problem 11 |
| 10 | Pins: the "Fully qualified" case and `ShipsLockerPanel.test.tsx:76` | The "Fully qualified" case asserts only its test id (re-valued, P4); also `ServiceRecord.test.tsx:118,148-151,154-161`, `ShipsLockerPanel.test.tsx:151-158` and four metrics lines (5.5). | row 15 |
| 11 | `held_by` explicit grants only | Also empty when a per-agent grant read fails; W23 says "as the ship could read them". | `tools.py:81-82,88-89` |
| 12 | `/api/packs` "always answers 200" | 200 in both configured branches; an exception in the scan is not caught by the route. The failed-read-only verdict holds. | `packs.py:48-61` |
| 13 | Drift rows 5, 6, 7, 8 | Hold as written, with rows 1 to 4 and 11 above. | rows 8 to 14 |
| 14 | About 44 cases (16, 6, 12, 10) | 45 (crewTruth 2, ServiceRecord 16, Skill Coverage 6, Locker 9, Metrics 12) | section 6 |
| 15 | (not in the plan) | "Computing behavioral metrics…" claims a computation; the route returns a cached snapshot. Replaced by the status. | `system.py:707` |
| 16 | Browser spec "one spec, three cases" | Four cases (Skill Coverage added), 8 runs. | section 9 |

Sections 27 (commits and review record) and 28 (build notes) are added by the orchestrator after the build.
