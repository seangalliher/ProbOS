# AD-1312 slice 1b: the records say what they do not know

**One line.** Personnel's Service Record says once when it cannot be read, says "Not reported" for a field the ship did not send, and no longer says "Fully qualified" when no qualification test was taken. Skill Coverage shows a failed read as a failure, not as zero skills. Behavioral Metrics tells "engine not running" from "nothing computed yet", names its composite with its measure and thread counts, and says "Not measured" when no thread was analysed. The Ship's Locker shows callsigns instead of agent ids, says that its holder lists are explicit grants only, and shows a failed pack read as a failure, not as "disabled".

**Drafted by:** claude-architect (Claude Code, Opus 5.5), 2026-12-12

| | |
|---|---|
| Issue | #1366 (AD-1312), program #1360. The PR says `Refs #1366.` and closes nothing: S1b is the second of five cuts. |
| Plan | `prompts/ad-1312-plan-contextual-crew-knowledge-and-administration.md` (P-D1 to P-D15; section 4.1 is this slice at contract level; section 8 rows 5 to 8; R2). Section 26 of this file lists every plan claim that no longer holds. |
| Status | **Built (2026-12-12).** M0 to M4a are done and reviewed and the campaign pins are in; section 27 records the commits and the review rounds, and section 28 records where the build departed from this contract, the campaign of record, the run series, the follow-ups F171 to F178 and what overruling each of the four decisions costs. |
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

---

## 27. Commits and review record (2026-12-12, the orchestrator)

Branch `feat/ad-1312-s1b-20261212`, code base `fa3f8430b14a87181c155108e6bde569dafb6529` (`main` after S1a merged as #2126); nothing was pushed when this section was written. Every review below is by `gpt-6.1-sol`, dispatched as the first model of each delegation (ten Diff Reviewer delegations on 2026-12-12, one per round below, in this order); a round is one completed pass of a frozen candidate, kept as a local ref `refs/review/ad1312s1b-<milestone>-r<n>`. For each milestone the committed tree equals the tree of its last reviewed round (`git rev-parse <commit>^{tree}` against the ref: M1 `6c109388`, M2 `63a98956`, M3 `63184ab8`, M4a `c5dcefa2`, the campaign pins `557c0989`). The Architect (read-only, `claude-architect`) answered twice: session `dd33ac5a` after M1's round 1 and session `f278f2bc` after M3's round 1.

| Commit | What | Diff |
|---|---|---|
| `7c484fc01` | this contract (the Architect) | 1 path, +608/-0 |
| `ff193214d` | M1: the Service Record (`ToolAccessList`, `crewTruth.ts` additions, member-checking validators, pins P1 to P4); 18 cases | 7 paths, +905/-184 |
| `14f644444` | M2: Skill Coverage and the Ship's Locker (callsigns, resource states, validators, pins P5 and P6); 15 cases | 5 paths, +888/-79 |
| `a318df165` | M3: Behavioral Metrics and its store (two resources, validators, pins P7 to P10 and P12); 12 cases | 5 paths, +588/-83 |
| `e6125b188` | M4a: the browser spec `ui/e2e/ad1312s1b-records.spec.ts` (521 lines) and the config pair `ui/playwright.ad1312s1b.config.ts` and `ui/vite.ad1312s1b.config.ts` | 3 paths, +580/-0 |
| `7595dc759` | the campaign pins: ten cases in four test files (tests only) | 4 paths, +379/-0 |

Against `fa3f8430b` the branch is 22 files, +3948/-346 (21 under `ui/`, +3340/-346; the contract is the other file, +608). The documents commit (the trackers, this section and the next, and the regenerated ledger) follows and is not in the table.

**Review rounds, by milestone** (durations are those of the delegations: the events log of the session, matched to the rounds by start time and by the commit bodies)

| M | Round | Candidate | Verdict | Findings, and what became of each |
|---|---|---|---|---|
| M1 | 1 (whole candidate, 19.9 minutes) | `refs/review/ad1312s1b-m1-r1` (`3936d799b`) | NOT READY | Five. (1) W13 said the SKILLS list is "enabled" although restricted skills are listed and read Off: repaired with the Architect's string (item 2). (2) The vision toggle showed an earlier seed while a read was pending, after a return to a member and after Retry: repaired by the render rule of item 2 (the Architect rejected a clear at read start as unobservable). (3) A pre-existing backend defect: the ACM reads `skill_profile.total_skills` and `.avg_proficiency`, which the real `SkillProfile` does not have (verified by execution), so `skill_count` and `avg_proficiency` are never sent: filed as BF-1050 (#2129) for the main lane, not repaired here. (4) Two inaccurate comments: repaired. (5) No case sent a malformed certification member in a 200: repaired in case 6.2-14. |
| M1 | 2 (delta of three paths, +90/-14, 10.4 minutes) | `...-m1-r2` (`eae3685fa`) | NOT READY only for the export | All five resolved, no new finding in the code. The verdict was only that the review export lacked `tests/fixtures/intent_parity_vectors.json`, which `tsc` needs through `voiceModulation.test.ts`; the orchestrator's `tsc -b` on the same bytes in the complete work tree exits 0. Size findings for M1: 0. |
| M2 | 1 (whole candidate, 14.2 minutes) | `...-m2-r1` (`4a421003c`) | NOT READY | Three, all repaired. A regression: a pack-detail body that names another pack was shown under the requested pack's heading, because the pre-M2 guard (`d.name === name`) had been dropped while the producer reads the manifest twice (`src/probos/routers/packs.py:82-85` with `src/probos/packs/scanner.py:95` and `:238`); the repair publishes a failed detail state for a mismatched name. The new local imports in `SkillCoverage.tsx` had no blank line after the React import. No case sent a malformed pack-detail member in a 200 (the 404 case returns before the validator runs): cases 8 and 7 gained the scenarios, each shown to fail without its line. |
| M2 | 2 (delta of three paths, +40/-6, 6.5 minutes) | `...-m2-r2` (`be58abb56`) | READY | All three resolved, no new finding. Size findings 0. |
| M3 | 1 (whole candidate, 16.1 minutes) | `...-m3-r1` (`4bcead248`) | NOT READY | Four. (1) After a 401, 403, 404 or 410 the metrics panel keeps the last tiles with no stale marker (injected-only): recorded as F176 on the Architect's decision. (2) The Builder's latest validator also accepted a snapshot whose `status` was absent, so that eight existing stubs stayed untouched (injected-only; a conflict with the contract): repaired on the Architect's decision (`status: 'ok'` required; the eight stubs gain it, P12). (3) Case 6.5-10 could not detect lost history because its fixture history was empty (ordinary reach): repaired by the orchestrator (item 3). (4) One Size finding, the one-use helper `behavioralSnapshotOf`: inlined and deleted. |
| M3 | 2 (delta of three paths, +36/-21, 7.5 minutes) | `...-m3-r2` (`306646950`) | READY | All four resolved, judged by reading that restoring the leniency fails case 6.5-7 and that clearing the history, in the store or only in the chart, fails case 6.5-10; no new finding. Size findings for M3: 1 (deleted in round 1). |
| M4a | 1 (whole candidate, 9.9 minutes) | `...-m4a-r1` (`55599c399`) | NOT READY | Four, all repaired in one round. The header called the app a built bundle although the config serves Vite's development modules (P2, ordinary). The comment naming the wording rows attributed five constants incompletely (P3). F2 (P2, injected-only): D1's whole-pane "Not reported" was satisfied by the cognitive block's own "Not reported.", so zero defaults for both counts would have passed. F3 (P2, injected-only): D4 never proved the skills pane was drawn. F2 and F3 are gaps in the spec's own premise rule, in the one file under repair, so the orchestrator repaired them in the same round and did not record them. One finding was recorded, outside the candidate: F177 (item 8). |
| M4a | 2 (delta of one file, +8/-5, 6.0 minutes) | `...-m4a-r2` (`3376ed71b`) | READY | All four resolved, no new finding. Size findings 0. |
| pins | 1 (whole candidate, 15.0 minutes) | `...-pins-r1` (`817c9cbcd`) | NOT READY | Two P3 findings in the metrics file's case 15, repaired: its valid-history control ran after the malformed-member loop (the premise must come before the outcome), and a comment claimed JSON text cannot carry an Infinity (it can: `1e309` decodes to one; what is true is that `JSON.stringify` turns it into `null`). The reviewer also corrected the review brief's claim that pass-2 probe F2 was still alive (case 19 kills it). It verified by reading that all ten cases discriminate their probes, that the identity stand-ins forward every prop and are isolated per file, and that shuffled runs of the ten component files pass with empty stderr. |
| pins | 2 (delta of one file, +7/-6, 6.3 minutes) | `...-pins-r2` (`88b1bf820`) | READY | Both resolved, no new finding. Size findings 0. |

**Size findings:** 1 in all before the documents (M3 round 1, `behavioralSnapshotOf`, deleted); 0 in M1, M2, M4a and the campaign pins. The documents' own review rounds are recorded in the documents commit, not here.

---

## 28. Build notes (2026-12-12, the orchestrator): where the build departed from this contract

The sections above are as drafted. These are the places the build departed from them or corrected them, with the evidence; where they disagree, these win.

1. **M0 and the section 25 counts.** No count correction of section 25 is recorded: the M1 commit body names none and section 26 lists only the drift the Architect found at the base. Nothing in the build changes a decision of section 3 on this account.
2. **Text of this contract corrected by the build (corrected here, not rewritten above).**
   - *From the Architect's answer after M1 round 1 (session `dd33ac5a`).* **W13** (S1b-D6, 4.6, case 6.2-12) is: "SKILLS below lists the cognitive skills enabled for this crew member by department and rank defaults or explicit grants (On), and the skills explicitly restricted for this crew member (Off)." Reason: the route sends `granted: False, source: "restriction"` for each explicit restriction (`src/probos/routers/agents.py:1308-1320`), the Service Record mounts `CapabilityPanel` with no mode, so it is the editor (`ServiceRecord.tsx` at the mount, `CapabilityPanel.tsx:514-517`), and the editor prints `cap.granted ? 'On' : 'Off'` (`:150`); the new sentence promises no order. **4.3, the validator:** `trust` is a string, a finite number, `null` or absent (`src/probos/acm.py:484` sends the float `format_trust` returns, `round(value, precision)`, `src/probos/config.py:311-313`; `tests/test_acm.py:182`); the contract's text came from the TypeScript type, not the producer, so every real record would have failed. **S1b-D4, section 8 (the vision hazard), case 6.2-16 and row 8:** `sr-vision-toggle` renders only when the identity-checked record has settled (a status other than `idle` or `loading`) and the seed is this crew member's; each settle overwrites the seed; there is no clear at read start (it cannot be seen on screen, and would make row 8 an equivalent mutant); case 6.2-16's title gains "on a return to a member while another's read is pending, and on Retry", with two assertions (a return to Kirk while Spock's read pends reads "Off" after Kirk's second read, not the old "Granted", and a late Spock answer changes nothing; after a failed read the toggle seeds from the summary, and Retry shows no toggle until the second read settles). **Case 6.2-14 and a new row of 14:** a 200 whose certification member is malformed (`is_restriction: 'no'`) is a failed read ("Tool certifications: Request failed. Retry the request."), mutation row "`isCertificationsPayload` checks the array only" must fail 6.2-14; the case count stays 16. **Section 9, D1:** the replacement record carries `trust: 0.7523`. **W2 and section 20, step 2:** "Developmental skills" reads "Not reported" for every crew member until BF-1050 (#2129): the ACM reads `skill_profile.total_skills` and `.avg_proficiency` (`acm.py:496-497`), which `SkillProfile` does not have (`src/probos/skill_framework.py:662-693`); "Not reported" is exactly true (the field is absent) and the UI wording is not changed; before this slice the row showed a false 0; step 2 gains "Developmental skills reads 'Not reported' and there is no Avg proficiency bar. This is expected until BF-1050; it is the backend, not the UI. Episodes shows a number." **Section 21 (the PR text)** carries one line under "UI only" saying so, and **section 22** has a row for BF-1050 marked as already filed. **Section 25** gains the evidence lines `agents.py:1308-1320`, `CapabilityPanel.tsx:150,514-517`, `config.py:311-313`, `acm.py:496-497` and `skill_framework.py:662-693`.
   - *From the Architect's answer after M3 round 1 (session `f278f2bc`).* **4.4:** after "Latest: `status` is `'ok'` with a valid snapshot, or `'not_available'`/`'no_data'`" add "A snapshot without `status` is a failed read (the route always sends `'ok'`, `src/probos/routers/system.py:714`)"; the `isEmpty` text is "`p => p.status !== 'ok'`, or a named guard testing `'not_available' | 'no_data'`", the same once the validator admits only the three statuses (the build kept the named guard `isBehavioralMetricsEmpty`). **5.5:** a new pin **P12** (`BehavioralMetricsPanel.test.tsx`, the eight latest stubs `jsonResp(makeSnapshot(...))` become `jsonResp({ status: 'ok', ...makeSnapshot(...) })`, no assertion changes; the route always sends `'ok'` with a snapshot and the stubs were inaccurate doubles), and P11's "the rest of `BehavioralMetricsPanel.test.tsx`" reads "(stubs per P12)". **6.5, case 7's title:** "a 500 latest read with a JSON body, and a 200 complete snapshot with no status, each show "Behavioral metrics: Request failed. Retry the request." and no tiles". **14, row 20:** "the latest validator admits a valid snapshot whose `status` is not `'ok'` (the `status === 'ok'` test dropped, or widened to admit `undefined`)", must fail 6.5-7. **15:** the audit's pin list gains P12. **17:** "F171 to F175" reads "F171 to F176" (and F177, F178 were added later: item 8). **22:** a row F176 (item 8) and "Not worsened: F35a, F154 to F170. F167's cause also reaches the metrics panel, recorded as F176 (a new site, unreachable today)". **9 and 20:** no change.
   - *By the build itself.* **Row 19** (the detail identity check removed) is three mutants, 19a the success token guard of `loadDetail`, 19b its failure token guard and 19c the name comparison, because the contract's literal row (the render-time `packDetail.identity === expandedPack`) is an equivalent mutant: the token guards make it redundant, and the comparison is recorded below as part A's E17 with its reason. **Row 8** (as reworded above) is recorded as 8b, the settled-record guard of the toggle removed (killed by 6.2-16), with 8c (both guards removed, killed by 6.2-16), 8d (a late toggle write for the previous crew member settling on the next one's seed, killed by 6.2-18) and row 8 itself, the seed identity check alone, which survives as an equivalent (reason in item 6): the contract's row 8 as written ("the seed is not cleared on agent change") describes a line the Architect removed. **Row 21** is 21a (every empty answer reads as `not_available`) and 21b (every empty answer reads as `no_data`), edits of `BehavioralMetricsPanel.tsx`, where the reason is derived, not `useStore.ts`. **Row 23** is 23a (a failed refresh clears `behavioralMetricsLatest`) and 23b (it clears `behavioralMetricsHistory`). **Row 29** is killed by 6.5-7 and 6.5-8. **B2's direction:** the browser mutant is `not_available` read as `no_data`, the direction D2 can kill (D2 has no `no_data` fixture); the Vitest rows 21a and 21b kill both directions. **The 45 cases** of the header, section 6 and section 15 are 55 as built (item 5), in 6 files, not 5 (the pins added `ServiceRecord.identity.ad1312s1b.test.tsx`). **The "10 pin changes in 4 existing files"** of the header are P1 to P10 and P12 in three existing test files (P1 to P4 in `ServiceRecord.test.tsx`, P5 and P6 in `ShipsLockerPanel.test.tsx`, P7 to P10 and P12 in `BehavioralMetricsPanel.test.tsx`): `git diff --name-status fa3f8430b HEAD` lists exactly those three pre-existing test files as modified, and `SkillCoverage.test.tsx` is unchanged. Section 5.5's "none deleted" holds.
3. **M1, M2 and M3 as built.**
   - **M1** (`ff193214d`; 7 paths, +905/-184; 18 cases: 2 in `crewTruth.records.ad1312s1b.test.ts`, 16 in `ServiceRecord.truth.ad1312s1b.test.tsx`; pins P1 to P4 each with an inline reason). As drafted, with: `crewTruth.ts` additions (`NOT_REPORTED`, `reportedNumber`, `callsignOf`; `trustFromWire` delegates, S1a's case still pins it); `ToolAccessList.tsx` extracted from `ProfileServiceTab.tsx` (the Service tab's DOM, strings and test ids unchanged: its tests and the six consumer files pass); `ServiceRecord.tsx` reads the record and the certifications through `requestResource`, each with its own `AbortController` aborted when the crew member changes or the pane closes; one "Service record: ..." status (with Retry when the status is retryable) replaces every record-derived row while the record is not ready, and `service-record` stays mounted. The corrections of item 2 (W13, trust, the vision rule, 6.2-14) came from round 1. The standing-orders read keeps today's behaviour (F171). Checked by the orchestrator on the reviewed bytes: `tsc -b` exit 0; the two new files, `ServiceRecord.test.tsx` and `ServiceRecord.vision.test.tsx`, 29 passed; the six consumer files, 45 passed.
   - **M2** (`14f644444`; 5 paths, +888/-79; 15 cases: 6 in `SkillCoverage.states.ad1312s1b.test.tsx`, 9 in `ShipsLockerPanel.truth.ad1312s1b.test.tsx`; pins P5 and P6). As drafted, with the round 1 repair of the mismatched pack name (a failed detail state; cases 8 and 7 gained their scenarios). `fetchCoverageApi(signal?)`, `fetchPacks()` and `fetchPackDetail(name)` read through `readResource` and reject with `ResourceReadError`; the catalog read and its states are unchanged (F172). Checked on the reviewed bytes: `tsc -b` exit 0; the two new files, `SkillCoverage.test.tsx` and `ShipsLockerPanel.test.tsx`, 36 passed; the six consumer files, 35 passed.
   - **M3** (`a318df165`; 5 paths, +588/-83; 12 cases in `BehavioralMetricsPanel.truth.ad1312s1b.test.tsx`; pins P7 to P10 and P12). As drafted (two wire types in `types.ts`; two `ResourceState`s in the store; `behavioralMetricsError` removed, nothing outside the panel, its test and the store read it; one module-level controller; the panel's statuses, `COMPOSITE`, "Not measured" and the missing footer), with: the validator requires `status: 'ok'` (Architect, item 2); case 6.5-10 (**the orchestrator's repair, ordinary reach**) seeds three measured snapshots, asserts the store and every chart before the failing refresh and then the same array reference, its length and the three points of every chart after it; `behavioralSnapshotOf` inlined and deleted (Size finding). Checked on the reviewed bytes: `tsc -b` exit 0; the two panel files, 24 passed (12 + 12); the seven consumer files that import the stations or police the store's initializers, 103 passed; the whole `src/store` directory, 505 passed (20 files).
4. **M4a as built (section 9).** `ui/e2e/ad1312s1b-records.spec.ts` (521 lines; the tests start at lines 429, 469, 485 and 503: D1 the unreadable record and Retry, D2 the engine not running, D3 the Locker's callsigns and the failed pack read, D4 the failed coverage read) on the config pair on port **5217** (no proxy; projects `w390` at 390x844 and `w1440` at 1440x900): four tests in two projects, 8 runs. As drafted, with: D1's Retry is focused and pressed by keyboard once every read so far is shown to have been refused, so the poll requires exactly those refusals plus the recovered record; the recovered record carries `trust: 0.7523` (item 2); each of "Developmental skills" and "Episodes" is asserted inside its own row as "Not reported" (round 1 finding F2); D4 asserts the skills pane visible (F3). Fixtures added beyond the contract's list, each the empty page its reader accepts and each one the journey requests, **from `evidence.deniedHttp`**: the five Service Record reads under Personnel (`GET /api/crew/ezri/standing-orders`, `/tools`, `/skills`, `/directives` and `GET /api/skills/registry`) and `GET /api/skills/definitions` (the Skill Library, D4). **Left denied**, none touched by the four journeys: `/api/system/extensions`, `/api/perception/budget`, `/api/config`, and in D1 and D4 also `/api/voice/health` and `/api/lessons/status`. After every test the escape arrays and browser errors are empty, no write was delivered or denied, and the read that anchors the test was delivered. **Geometry is only reported (F156):** Personnel's record pane box is left 381, top 157, right 999, bottom 739 in both projects (about 9 px of it inside the 390 px viewport), the skills pane's left 121, right 999; Personnel's controls are pressed by keyboard at both widths. The header of the spec says the config serves Vite's development modules (round 1 repair). `tsc -b` does not check `ui/e2e/` (its `tsconfig` includes `src`), so the spec and its configs are checked by running them.
5. **Counts and pins.** **55 new Vitest cases in 6 files** (the contract's 45 plus 10 from the campaign pins):

| File | Cases | Contract | Added by the pins |
|---|---|---|---|
| `ui/src/components/crew/__tests__/crewTruth.records.ad1312s1b.test.ts` | 2 | 2 | 0 |
| `ui/src/components/personnel/__tests__/ServiceRecord.truth.ad1312s1b.test.tsx` | 19 | 16 | 3 (17 to 19) |
| `ui/src/components/personnel/__tests__/ServiceRecord.identity.ad1312s1b.test.tsx` | 2 | 0 | 2 (a new file) |
| `ui/src/components/personnel/__tests__/SkillCoverage.states.ad1312s1b.test.tsx` | 6 | 6 | 0 |
| `ui/src/components/bridge/__tests__/ShipsLockerPanel.truth.ad1312s1b.test.tsx` | 10 | 9 | 1 (10) |
| `ui/src/__tests__/BehavioralMetricsPanel.truth.ad1312s1b.test.tsx` | 16 | 12 | 4 (13 to 16) |
| **total** | **55** | **45** | **10** |

   Pins P1 to P10 and P12 (item 2); P11 is a rule, not a change. 4 browser tests in 2 projects (8 runs); one config pair. **The campaign pins (`7595dc759`), the case and the probes each kills** (probe ids are per part: part A's E1 to E20 and part B's E1 to E14 are different probes, and part A's pass-2 probes F1 to F12 are not the follow-ups F171 to F178): metrics case 13, an empty latest answer (`no_data`, then `not_available`) after a ready snapshot clears the tiles and shows its own reason (part B's E11); case 14, an empty history answer clears the stored history and the trend lines fall back to the baseline (part B's E10); case 15, a history member with a null or string timestamp, a negative thread count, a string or null department value or an Infinity rate is a failed history read, after a valid control (part B's E1, E3, E4 and E2); case 16, a refused history read shows its own "Metric history" status for 503, 403 and a disabled envelope while the tiles render from latest (part B's E13 and E14); Service Record case 17, A's late certification and standing-orders answers never land on the next crew member and A's two request signals are aborted (part A's E4 and E5); case 18, a failed vision write for the previous member that settles after the next member's record is shown leaves the next member's toggle as it is (row 8d); case 19, a record whose callsign, department, rank, lifecycle state, agency level, trust, billet title or duty cron is an object, or whose first assignment's status is an object, is a failed read and never a render error (pass-2 probes F1, F5 and F2); the two identity cases, the first committed render under a new crew member shows nothing of the previous member's record or certifications (a test that waits for effects never sees that frame, so the file wraps `ToolAccessList` and `ResourceStatus` in stand-ins that record the props of every render and render the real component; part A's E1 and E2); Locker case 10, a packs answer for a read the panel closed never lands on the read after it reopens, resolved or rejected (part A's E19 and E19b). The harness reports a row KILLED whenever its command fails, so every kill was confirmed by the name of the failing test, which is the new case. On the committed code: `tsc -b` exit 0 and the focused runs of item 7.
6. **The mutation campaign of record (section 14 and the rows the build added).** Each row is one or more exact-string edits of one file; each distinct command's baseline ran first, and the restored file was compared with the original after every row: **no restore failure in any part**. A row is KILLED when its command fails; the failing test names are in the "killed by" column. **First runs (before the pins), on the committed M1 to M3 code:** part A 44 rows, KILLED 34, SURVIVED 10; part B 26 rows, KILLED 17, SURVIVED 9. They killed every row of section 14's table as drafted except row 8 and left 18 variant or probe rows alive besides it: 14 named real gaps in the tests, for which the ten cases of item 5 were written (the second probe pass then found one more crash class, an object where the render prints text, covered by case 19), and 4 are equivalent or defence in depth (part A's E13, E17 and E20 and part B's E6). **The campaign of record** is the final run of each part on the final test files, with a second pass of part A (pass 2: all rows again with 12 further probes, F1 to F12): part A 45 rows, KILLED 41, SURVIVED 4; pass 2 57 rows, KILLED 47, SURVIVED 9, inconclusive (killed by a limit) 1; part B 26 rows, KILLED 25, SURVIVED 1; browser rows 9, KILLED 9. **The row added after M1 round 1** (item 2: "`isCertificationsPayload` checks the array only" must fail 6.2-14) was in none of the specifications above. The orchestrator ran it once on its own afterwards through the same harness, in the part A lab (spec `mut-spec-1312s1b-a-cert.json`, 15:14Z; the `record` baseline passed 32 of 32): KILLED, 1 failed and 31 passed, the failing test case 6.2-14, restored hash-equal; it is not in the totals of this paragraph. The M1 repair Builder's own check of that case, a different edit (the `is_restriction` member check replaced by `true`), is reported in the M1 round-2 brief and was not rerun. Baselines of the part A final run: cover 11 passed (11), crew 31 passed (31), locker 26 passed (26), record 32 passed (32), tool 32 passed (32); of the part A pass 2: the same; of part B's final run: both 28 passed (28); the browser baselines are D1, D2, D3 and D4. **Survivors and why they are left alive** (each read by the orchestrator in the code; the pins review confirmed or qualified it): **row 8** (the vision seed's identity check alone, `ServiceRecord.tsx:319-320`) is equivalent while the record state and the seed are set in one batched callback (`:266-274`); its neighbours 8b and 8c are killed by 6.2-16. **Part A's E13** (`SkillCoverage.load` not aborting the previous read, `SkillCoverage.tsx:103-119`) is equivalent: the effect cleanup aborts it and Retry shows only for a finished read. **Part A's E17** (the render-time `packDetail.identity === expandedPack`, `ShipsLockerPanel.tsx:254`) is the contract's literal row 19: `togglePack` sets the expanded pack and starts its read in one batch (`:208-217`) and the answer-token guards remain. **Part A's E20** (collapse not invalidating the detail read, `ShipsLockerPanel.tsx:208-216`) is equivalent: a late answer fills a state that `detail` hides for a collapsed pack, and re-expanding starts a new read. **Part B's E6** (the metrics store's controller-identity guard, `useStore.ts:2253`) is not strictly equivalent: an abort cannot retract results already fulfilled, so a refresh started in the one microtask between a settled `Promise.all` and its continuation would show the older results briefly; clicks cannot do that, and a pin would need microtask-order injection; it is kept as defence in depth and recorded in F178. **Pass-2 survivors F3, F4, F7, F9 and F10 (strictness only):** the validators DO check these members (F3 `personality`, `ServiceRecord.tsx:189,328,401-405`; F4 `billet.qualified`, `:177,498,507`; F7 a holder's `proficiency`, `SkillCoverage.tsx:67`, where the render shows `proficiency_label`; F9 `has_hooks` and `has_mcp`, `ShipsLockerPanel.tsx:89,379-380`; F10 `isPackDetail`'s `name`, where the panel compares the name at `:198`); what is missing is a case that pins each check, and each missing case is render-safe (the pins review read each render site); they are recorded in F178. Pass 2's row 8c was inconclusive once (a wall limit while another lane's gate ran) and is KILLED in the final run. **The tables below are the harness's result files, pasted** (an edit cell is cut where the harness cut it; "killed by" lists the failing tests, a quoted name cut at the harness's width; the browser rows BP-R3a and BP-R3b name part A's probes in full, where the harness's notes say only "Vitest probe E7" and "E6").

   **Part A, final run**

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| 1 | personnel/ServiceRecord.tsx | recordReady is always true: the record-derived sections (Developmental skills, cognitive,  | KILLED | 6.2-1, 6.2-2, 6.2-4, 6.2-19, identity-1, "3. a failed record read keeps the summary head..." |
| 2 | personnel/ServiceRecord.tsx | an absent skill_count and episode_count read 0 (both reportedCount calls replaced by a ??  | KILLED | 6.2-5 |
| 3 | personnel/ServiceRecord.tsx | qualified true reads Fully qualified for <title> | KILLED | 6.2-10, "4. a billet with no failed qualification says ..." |
| 4 | personnel/ServiceRecord.tsx | isCrewRecord accepts any cognitive_skills members | KILLED | 6.2-4 |
| 5 | personnel/ServiceRecord.tsx | no unmount/change abort of the record read, no aborted guard on its settle, and no identit | KILLED | 6.2-15, 6.2-16, identity-1 |
| 6 | personnel/ServiceRecord.tsx | active_assignments [] reads No active assignments. | KILLED | 6.2-8, "2. empty facets degrade gracefully (no duties ..." |
| 7 | personnel/ServiceRecord.tsx | a failed certifications read becomes an empty ready-looking list | KILLED | 6.2-14 |
| 8 | personnel/ServiceRecord.tsx | the vision seed of another crew member is shown (the seed identity check is removed) | SURVIVED | - |
| 8b | personnel/ServiceRecord.tsx | the settled-record guard of the toggle removed (the seed identity check stays) | KILLED | 6.2-16 |
| 8c | personnel/ServiceRecord.tsx | both guards removed: the seed is shown whatever the record state or the crew member (no cl | KILLED | 6.2-16 |
| 8d | personnel/ServiceRecord.tsx | the toggle write settles on the seed whatever crew member it now belongs to (the settle id | KILLED | 6.2-18 |
| 9 | crew/crewTruth.ts | reportedNumber(undefined) is 0 | KILLED | 6.1-1, 6.2-5 |
| 10 | crew/crewTruth.ts | callsignOf returns an empty callsign as it is (no id fallback) | KILLED | 6.1-2, 6.4-1 |
| 11 | crew/ToolAccessList.tsx | the empty tool list text reads No tools wired (ToolAccessList.tsx) | KILLED | 6.2-13, "a record without tools reads "Tool access not ..." |
| 12 | personnel/SkillCoverage.tsx | fetchCoverageApi resolves an empty coverage instead of rejecting (a failed read becomes ze | KILLED | 6.3-3, 6.3-4 |
| 13 | personnel/SkillCoverage.tsx | holders are not validated (isCoverageRow stops checking holders members) | KILLED | 6.3-4 |
| 14 | personnel/SkillCoverage.tsx | the summary is shown for an empty result | KILLED | 6.3-5 |
| 15 | bridge/ShipsLockerPanel.tsx | heldByLabel ignores agents (ids shown) | KILLED | 6.4-1, 6.4-4 |
| 16 | bridge/ShipsLockerPanel.tsx | a failed packs read lands as a disabled inventory (the disabled note) | KILLED | 6.4-5, 6.4-7, "a failed packs read says so and does not break..." |
| 17 | bridge/ShipsLockerPanel.tsx | the INSTALLED PACKS header shows (0) when the packs read failed | KILLED | 6.4-5, 6.4-7 |
| 18 | bridge/ShipsLockerPanel.tsx | a failed detail read leaves the detail null (idle, other identity): Loading components for | KILLED | 6.4-8 |
| 19a | bridge/ShipsLockerPanel.tsx | the success token guard of loadDetail removed | KILLED | 6.4-9 |
| 19b | bridge/ShipsLockerPanel.tsx | the failure token guard of loadDetail removed | KILLED | 6.4-9 |
| 19c | bridge/ShipsLockerPanel.tsx | the name comparison removed (a body naming another pack is accepted) | KILLED | 6.4-8 |
| E1 | personnel/ServiceRecord.tsx | the identity check of the record state alone (a record state of another agent is shown) | KILLED | identity-1 |
| E2 | personnel/ServiceRecord.tsx | the identity check of the certifications state alone | KILLED | identity-2 |
| E3 | personnel/ServiceRecord.tsx | the unmount/change abort of the record read alone | KILLED | 6.2-15, 6.2-16 |
| E4 | personnel/ServiceRecord.tsx | the unmount/change abort of the certifications read alone | KILLED | 6.2-17 |
| E5 | personnel/ServiceRecord.tsx | the unmount/change abort of the standing-orders read | KILLED | 6.2-17 |
| E6 | personnel/ServiceRecord.tsx | an absent episode_count alone reads 0 (skill_count stays Not reported) | KILLED | 6.2-5 |
| E7 | personnel/ServiceRecord.tsx | an absent skill_count alone reads 0 (episode_count stays Not reported) | KILLED | 6.2-5 |
| E8 | crew/crewTruth.ts | callsignOf returns a non-string callsign (typeof guard replaced by an undefined check) | KILLED | 6.1-2 |
| E9 | crew/crewTruth.ts | the sorted order of the tool list (sort removed in toolAccessFromRecord) | KILLED | 6.2-13 |
| E10 | crew/crewTruth.ts | reportedNumber accepts NaN and Infinity (isFinite removed) | KILLED | 6.1-1 |
| E11 | crew/ToolAccessList.tsx | the null tool access text of ToolAccessList is changed | KILLED | 6.2-13, "a record without tools reads "Tool access not ..." |
| E12 | personnel/SkillCoverage.tsx | SkillCoverage no longer aborts its read on unmount | KILLED | 6.3-2 |
| E13 | personnel/SkillCoverage.tsx | SkillCoverage load no longer aborts the read before it | SURVIVED | - |
| E14 | personnel/SkillCoverage.tsx | the possible-false-gap note (GAP_LIMIT) is shown for an empty result | KILLED | 6.3-5 |
| E15 | personnel/SkillCoverage.tsx | the component turns a rejected fetcher into zero coverage (component-level variant of row  | KILLED | 6.3-1, 6.3-2, 6.3-4 |
| E16 | bridge/ShipsLockerPanel.tsx | the +N overflow of the holders counts all holders instead of those beyond three | KILLED | 6.4-4 |
| E17 | bridge/ShipsLockerPanel.tsx | the render-time identity comparison packDetail.identity === expandedPack removed | SURVIVED | - |
| E18 | bridge/ShipsLockerPanel.tsx | the Retry of the pack-detail status does nothing | KILLED | 6.4-8 |
| E19 | bridge/ShipsLockerPanel.tsx | the success token guard of loadPacks removed | KILLED | 6.4-10 |
| E19b | bridge/ShipsLockerPanel.tsx | the failure token guard of loadPacks removed | KILLED | 6.4-10 |
| E20 | bridge/ShipsLockerPanel.tsx | collapsing a pack no longer invalidates the detail read in flight | SURVIVED | - |

   **Part A, pass 2 rows (F1 to F12; the earlier rows ran again: 44 of the 45 gave the same result, and row 8c was inconclusive once)**

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| F1 | personnel/ServiceRecord.tsx | isOptionalText accepts any value (the text fields of isCrewRecord: callsign, display_name, | KILLED | 6.2-19 |
| F2 | personnel/ServiceRecord.tsx | isOptionalNumber accepts any value (the numeric fields of isCrewRecord) | KILLED | 6.2-19 |
| F3 | personnel/ServiceRecord.tsx | the personality member is not validated | SURVIVED | - |
| F4 | personnel/ServiceRecord.tsx | the billet.qualified boolean check removed | SURVIVED | - |
| F5 | personnel/ServiceRecord.tsx | the assignment status text check removed | KILLED | 6.2-19 |
| F6 | personnel/ServiceRecord.tsx | the tool list members are not validated | KILLED | 6.2-4 |
| F7 | personnel/SkillCoverage.tsx | the holder proficiency number check removed | SURVIVED | - |
| F8 | personnel/SkillCoverage.tsx | the crew_count and gap_count number checks removed from isCoverageResponse | KILLED | 6.3-4 |
| F9 | bridge/ShipsLockerPanel.tsx | the has_hooks and has_mcp flag checks of isPackInfo removed | SURVIVED | - |
| F10 | bridge/ShipsLockerPanel.tsx | isPackDetail no longer checks that name is a string (expected equivalent: loadDetail compa | SURVIVED | - |
| F11 | bridge/ShipsLockerPanel.tsx | the Retry of the packs status does nothing | KILLED | 6.4-5 |
| F12 | crew/ToolAccessList.tsx | the TOOL ACCESS count reads one more than the tools listed | KILLED | 6.2-1, 6.2-2, 6.2-4, 6.2-13, "Tool access lists the record's tools with the ...", "a record without tools reads "Tool access not ..." |

   **Part B, final run**

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| 20 | store/useStore.ts | the latest validator admits a snapshot whose status is not 'ok' | KILLED | 6.5-7 |
| 21a | BehavioralMetricsPanel.tsx | every empty answer reads as not_available (the reason and its text) | KILLED | 6.5-2, 6.5-6, 6.5-13 |
| 21b | BehavioralMetricsPanel.tsx | every empty answer reads as no_data | KILLED | 6.5-1, 6.5-6, 6.5-13, "renders empty state when latest endpoint repor..." |
| 22 | store/useStore.ts | the history validator accepts every body whose snapshots is an array | KILLED | 6.5-9, 6.5-15 |
| 23a | store/useStore.ts | a failed refresh clears behavioralMetricsLatest | KILLED | 6.5-10 |
| 23b | store/useStore.ts | a failed refresh clears behavioralMetricsHistory (to []) | KILLED | 6.5-10 |
| 24 | store/useStore.ts | a refresh does not abort the previous one (the supersede guard stays) | KILLED | 6.5-11 |
| 25 | store/useStore.ts | closeBehavioralMetrics neither aborts the read nor clears behavioralMetricsLoading (the co | KILLED | 6.5-12 |
| 26 | BehavioralMetricsPanel.tsx | the Not measured guard removed (unmeasured is always false) | KILLED | 6.5-4 |
| 27 | BehavioralMetricsPanel.tsx | unmeasured snapshots kept in the trend lines (measuredHistory is the whole history) | KILLED | 6.5-5 |
| 28 | BehavioralMetricsPanel.tsx | the measure count is always 5 | KILLED | 6.5-3 |
| 29 | BehavioralMetricsPanel.tsx | onRetry is not passed to the Behavioral metrics status (must is the specific 6.5-8 title;  | KILLED | 6.5-7, 6.5-8 |
| E1 | store/useStore.ts | the validator no longer requires a finite timestamp (protects: a snapshot without timestam | KILLED | 6.5-15 |
| E2 | store/useStore.ts | the rate fields are checked as typeof number only (an Infinity from 1e999 passes); protect | KILLED | 6.5-15 |
| E3 | store/useStore.ts | threads_analyzed >= 0 is not checked (a negative count validates) | KILLED | 6.5-15 |
| E4 | store/useStore.ts | the department map values are not checked as numbers | KILLED | 6.5-15 |
| E5 | store/useStore.ts | threads_analyzed is only compared with >= 0 (a string "5" validates) | KILLED | 6.5-9 |
| E6 | store/useStore.ts | a superseded refresh still writes (the controller-identity guard is removed; the abort sta | SURVIVED | - |
| E7 | store/useStore.ts | close does not abort the read (loading is still cleared and the controller nulled) | KILLED | 6.5-12 |
| E8 | store/useStore.ts | close does not clear behavioralMetricsLoading (the abort stays) | KILLED | 6.5-12 |
| E9 | store/useStore.ts | the settled refresh does not set behavioralMetricsLoading false | KILLED | 6.5-8, 6.5-10, 6.5-11, 6.5-12 |
| E10 | store/useStore.ts | an empty history answer does not replace behavioralMetricsHistory (only ready does) | KILLED | 6.5-14 |
| E11 | store/useStore.ts | an empty latest answer does not clear behavioralMetricsLatest (only ready writes it) | KILLED | 6.5-13 |
| E12 | store/useStore.ts | the history read is given its own signal, so close and supersede do not abort it | KILLED | 6.5-11, 6.5-12 |
| E13 | BehavioralMetricsPanel.tsx | readFailed does not count 'unavailable' (a thrown history read shows no Metric history sta | KILLED | 6.5-16 |
| E14 | BehavioralMetricsPanel.tsx | readFailed counts neither 'disabled' nor 'unauthorized' (one probe for the two) | KILLED | 6.5-16 |

   **Browser rows** (a lab at the committed M4a spec; each row killed in both projects)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| B1 | personnel/ServiceRecord.tsx | record-derived rows render whatever the record status (Vitest row 1) | KILLED | D1[w390], D1[w1440] |
| B2 | BehavioralMetricsPanel.tsx | every empty answer reads as no_data: not_available shows W18 and data-reason no_data (Vite | KILLED | D2[w390], D2[w1440] |
| B3 | bridge/ShipsLockerPanel.tsx | heldByLabel ignores agents: ids instead of callsigns (Vitest row 15) | KILLED | D3[w390], D3[w1440] |
| B4 | bridge/ShipsLockerPanel.tsx | a failed packs read sets enabled: false (Vitest row 16) | KILLED | D3[w390], D3[w1440] |
| B5 | personnel/SkillCoverage.tsx | a failed coverage read resolves zeros (Vitest row 12) | KILLED | D4[w390], D4[w1440] |
| BP-R3a | personnel/ServiceRecord.tsx | an absent skill_count reads 0 (part A's E7) | KILLED | D1[w390], D1[w1440] |
| BP-R3b | personnel/ServiceRecord.tsx | an absent episode_count reads 0 (part A's E6) | KILLED | D1[w390], D1[w1440] |
| BP-R3c | personnel/ServiceRecord.tsx | qualified true reads "Fully qualified for ..." (Vitest row 3) | KILLED | D1[w390], D1[w1440] |
| BP-R4 | personnel/CrewPersonnelConsole.tsx | the Skill Library pane is mounted but display: none | KILLED | D4[w390], D4[w1440] |

   **The certification row N1** (run once on its own after the campaign, in the part A lab; item 2 names the row)

| id | file | edit | verdict | killed by |
|---|---|---|---|---|
| N1 | personnel/ServiceRecord.tsx | isCertificationsPayload checks the array only (the row the Architect added to section 14 a | KILLED | 6.2-14 |

   **The files the rows edit, and the rows to rerun if one differs** (blob and SHA-256 are prefixes of 12 and 16 hex digits, the SHA-256 of the blob bytes; paths are under `ui/src/`; at HEAD each blob is the same as at the campaign base):

| File | Blob | SHA-256 | Same blob at the campaign base | Vitest rows | Browser rows |
|---|---|---|---|---|---|
| `BehavioralMetricsPanel.tsx` | `f5f51707642b` | `bca0fdb35dfff044` | yes | 26, 27, 28, 29, 21a, 21b, B-E13, B-E14 | B2 |
| `bridge/ShipsLockerPanel.tsx` | `f2644761db66` | `f06ca054ddd81d5b` | yes | 15, 16, 17, 18, 19a, 19b, 19c, A-F9, A-E16, A-E17, A-E18, A-E19, A-E20, A-F10, A-F11, A-E19b | B3, B4 |
| `crew/ToolAccessList.tsx` | `7467a4a8f695` | `18c8257fbaa90452` | yes | 11, A-E11, A-F12 | - |
| `crew/crewTruth.ts` | `ff85ea7db941` | `8a84fda0f1011b54` | yes | 9, 10, A-E8, A-E9, A-E10 | - |
| `personnel/CrewPersonnelConsole.tsx` | `a320848a7d40` | `129be358469b05ad` | yes | - | BP-R4 |
| `personnel/ServiceRecord.tsx` | `1375adcd7493` | `fa11eb9c690e7990` | yes | 1, 2, 3, 4, 5, 6, 7, 8, 8b, 8c, 8d, N1, A-E1, A-E2, A-E3, A-E4, A-E5, A-E6, A-E7, A-F1, A-F2, A-F3, A-F4, A-F5, A-F6 | B1, BP-R3a, BP-R3b, BP-R3c |
| `personnel/SkillCoverage.tsx` | `f3faf01a4a87` | `3d16e78435f568dc` | yes | 12, 13, 14, A-F7, A-F8, A-E12, A-E13, A-E14, A-E15 | B5 |
| `store/useStore.ts` | `d0c36b91cb6d` | `7e7469af760541cb` | yes | 20, 22, 24, 25, 23a, 23b, B-E1, B-E2, B-E3, B-E4, B-E5, B-E6, B-E7, B-E8, B-E9, B-E10, B-E11, B-E12 | - |

   In the last table "A-" and "B-" name the part of the probe row (part A's E13, part B's E13). `personnel/CrewPersonnelConsole.tsx` is edited only by the browser row BP-R4; the slice does not change it.
7. **The run series and the runs.** **Focused Vitest runs by the orchestrator** (the capped-run logs; each on the frozen review candidate it names): at M3 round 2, `tsc -b`, the two panel files 24 passed (2 files), the seven consumer files 103 passed (7 files) and the whole `src/store` directory 505 passed (20 files); at the campaign pins' round 1, `tsc -b`, the four Service Record test files 32 passed (4 files), the four Locker and Metrics test files 54 passed (4 files) and the eight consumer files 49 passed (8 files); the other milestones' focused runs are in item 3. **The browser lab** is `speech-hxi-lab1312s1bm4a`, a real-`node_modules` copy of the M3 round-1 candidate (`refs/review/ad1312s1b-m3-r1`, `4bcead248`); at 13:05Z the three files that M3's repair changed were copied into it, so it held M3's final code, and the three M4a files were in it. After the M4a commit `e6125b188` (tree `c5dcefa2`), the orchestrator's `compare_lab_tree.py` (every `ui/` file, `tests/fixtures` and the three prompts, compared by blob, CRLF read as LF) found the lab equal to that tree (1,043 entries, 0 problems), after the browser campaign had restored every file it edited. The campaign pins add only Vitest files (`ui/src/**/__tests__`), no production file and no `e2e/` file, so for the Playwright runs the lab is the final tree. **Runs, in time order** (UTC): the S1b config 8 passed (16.6 s) and the S1a config 8 passed (16.7 s) at 13:06Z, at M3's final code and the spec before its repair; the other three configs at 13:20 to 13:30Z in the same lab, once each, one at a time: `ad1202` 40 passed (1.3 minutes), `ad1308s3a` 32 passed (57.6 s) and `issue1369` 70 passed and 1 failed in 7.8 minutes, the one failure being the known F35a (`[desktop] e2e\conversation-viewport.spec.ts:72`, assertion at `:387:45`: the denied-read list gains `GET /api/hearing/state` and `GET /api/lessons/status`, the two startup reads of AD-1378, the base's own two-key diff); the repaired spec (M4a round 2) 8 passed in 17.5 s at 13:37Z (the Builder reports three more whole-config runs of 17.9, 18.4 and 18.3 s and three temporary mutants, each restored). The series configs do not read the S1b spec, so the spec's repair does not touch them. **Which configs:** the contract's M4 row names the S1b config, the S1a config and three more (`ad1202`, `ad1308s3a`, `issue1369`): those five are the series. `git ls-tree HEAD ui/` lists 21 `playwright*.config.ts` files (20 on the base `fa3f8430b`, the 21st being this slice's), so the other 16, among them the default `playwright.config.ts` that section 13 forbids, were not run for this slice. **The build:** at 14:18Z `npm run build` (`tsc -b`, then `vite build`) in the work tree exited 0 in 57 s with node v24.14.0 and npm 11.9.0, into the ignored `ui/dist`: three warnings (an `eval` in `onnxruntime-web`, `artifactApi.ts` imported both statically and dynamically, chunks over 500 kB), none naming a file this slice changes; it ran before the campaign pins' last repair (round 2, a test-only file), so a final build is recorded by the orchestrator in the pull request. Nothing here says the S1b config passed at a tree other than the lab's; no run was made on a host, a screen reader, a touch device, Safari or Firefox.
8. **Follow-ups (to be filed on #2034 after the merge, with a duplicate search first; F171 to F175 as section 22 gives them, the anchors there being those of the code base before M1: use `git grep` at HEAD to find the sites now).**
   - **F171** (owner S4; found by the Architect's draft, section 22; no severity assigned there): a failed standing-orders read shows "No standing orders.": the tier list and the directives queue share one component, so the failure cannot be shown without a prop on it (`ServiceRecord.tsx:181,194`; `StandingOrders.tsx:63,146-147` at the base).
   - **F172** (owner S4; section 22; no severity assigned): the Locker's catalog read is not on `ResourceStatus` and has no Retry (`ShipsLockerPanel.tsx:150,209-210` at the base).
   - **F173** (owner S4; section 22; no severity assigned): Metrics' refresh and close are `div` elements with click handlers only (`BehavioralMetricsPanel.tsx:253-275` at the base).
   - **F174** (owner S4; section 22; no severity assigned): `StandingOrders`' directives read and `SkillManagement`'s reads turn a failure into an empty list (`StandingOrders.tsx:70-83`; `SkillManagement.tsx:73,87` at the base).
   - **F175** (owner S4 with R6; section 22; no severity assigned): the Service Record's Trust row shows a formatted score that may be the prior (`ServiceRecord.tsx:415`; `acm.py:483-484` at the base).
   - **F176** (injected-only: unreachable today, neither route sends those statuses; owner S4; from the Architect's answer after M3 round 1): after a 401, 403, 404 or 410 the metrics panel keeps the last tiles and history with the failure status but no "Stale" marker, and a following refresh shows only "Loading." beside them (`resourceState.ts:43,68-69` discards the resource's retained data while the store keeps the projections, `useStore.ts` around `:2259-2262`; same cause as F167 of slice 1a).
   - **F177** (P3, injected-only, practically unreachable; owner S4 with F175; found by the M4a round-1 reviewer): `ServiceRecord.tsx:568` (`labelRow('Trust', rec.trust || '\u2014')`) renders a numeric trust of exactly 0 as a dash; M1 widened the validator to the number the ACM sends (`acm.py:484`), so a valid 0 is falsy.
   - **F178** (the campaign's coverage follow-ups, one checklist; each item P3 and injected-only, none a crash; found by the pass-2 probes and part B's E6; to be filed on #2034 after the merge): the validators check these members, but no case pins the check: `isCrewRecord`'s check that `personality` is an object (pass-2 probe F3: assert `personality: []` is a failed read); its check that `billet.qualified` is a boolean (F4: assert `qualified: {}` is a failed read); `fetchCoverageApi`'s check that a holder's `proficiency` is a number (F7: assert an object `proficiency` rejects `failed`); `fetchPacks`' checks that `has_hooks` and `has_mcp` are booleans (F9: assert a string flag rejects `failed`); `fetchPackDetail`'s check that `name` is a string (F10: assert a non-string name rejects `failed`); and the metrics store's controller-identity guard (part B's E6: assert that an older completion cannot clear a newer refresh's loading state or replace its projections; needs microtask-order injection).
   - **BF-1050 (#2129)**, already filed during M1's review (not a follow-up to file): the ACM never sends `skill_count` or `avg_proficiency` (item 2). **BF-1049 (#2127)**, filed after slice 1a: `CodebaseIndex.read_doc_sections` does not index the bold-line entries of `PROGRESS.md`; this slice's entry is a bold line like slice 1a's.
   - **F154 to F170** are slice 1a's: F154 to F163 are in the plan's section 7, F164 in section 22 of `prompts/ad-1312-s1-find-a-collaborator-and-tell-unknown-from-none.md` and F165 to F170 in its section 28, item 10; this slice worsens none of them (F167's cause is recorded again at a new site as F176).
9. **What overruling each of the four decisions costs** (the sites are those `git grep` finds at `7595dc759`; the base `fa3f8430b` is named for a thing that no longer exists at HEAD).
   - **The billet wording (W8, the likeliest):** the two sentences are at `ServiceRecord.tsx:501,504`; they are asserted by case 6.2-10 (`ServiceRecord.truth.ad1312s1b.test.tsx:271-272,279`), by pin P4 (`ServiceRecord.test.tsx:180-181`) and by the browser spec's D1 (`ad1312s1b-records.spec.ts:463-464`), so a new wording changes one component and those three have to follow it; the browser mutant BP-R3c fails D1 in both projects.
   - **The removed `behavioralMetricsError` (S1b-D2):** at the base the field is typed and initialised (`useStore.ts:712,1849`), written at three sites (`:2182,2187,2211`) and read once (`BehavioralMetricsPanel.tsx:177`), and `BehavioralMetricsPanel.test.tsx:16` resets it; at HEAD only the comment of pin P7 (`BehavioralMetricsPanel.test.tsx:17`) names it. Restoring it means those sites and P7's reset; if the panel printed it again, case 6.5-8 (no exception text) would have to follow.
   - **The population labels (S1b-D6, W3 and W13):** the heading, the "None visible to this rank and department." line and the W13 note are at `ServiceRecord.tsx:332,441,464-465`; they are asserted by pins P1 and P2 (`ServiceRecord.test.tsx:120,157`) and, in `ServiceRecord.truth.ad1312s1b.test.tsx`, by the `W13` constant (`:16`), the `RECORD_ONLY` list (`:22`) and cases 6.2-6 and 6.2-12 (`:222-233,302-320`); no file under `ui/e2e` names them.
   - **The callsigns from the live agent map (S1b-D5):** the sites are `callsignOf` (`crewTruth.ts:22`) and `heldByLabel` (`ShipsLockerPanel.tsx:139-141,310,319`); the cases that assert them are the `callsignOf` case (`crewTruth.records.ad1312s1b.test.ts:22-42`), Locker cases 6.4-1 and 6.4-4 (`ShipsLockerPanel.truth.ad1312s1b.test.tsx:129,167`) and the browser spec's D3 (`ad1312s1b-records.spec.ts:485`); `ShipsLockerPanel.test.tsx:73-78` keeps asserting the ids as the fallback.
