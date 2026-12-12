# AD-1312: the plan (the cut, the slice-wide decisions, the drift, the follow-ups and the backend requests)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-07

| | |
|---|---|
| Issue | #1366 (AD-1312), program #1360 (AD-1307). The issue's three bounded steps: "(1) Crew inspection and effective capability/provenance presentation. (2) Knowledge list/search/reader parity and explicit availability states. (3) Contextual settings and administration using the shared form family; preserve backend contracts and old routes during migration." |
| Read at | `f27d46aa734bc4d7880cebdbde261593ff2ccdb8` (the merge of #2093, AD-1308 slice 3e), 2026-12-07. Read, Grep, Glob, `git` and `gh` only; no test, build or install. The verification report that precedes this plan is the Architect's consult of 2026-12-07; section 8 records every verdict of that report this plan changes. |
| This file | The decisions and contracts for all five cuts. The build prompt for **S1a** is `prompts/ad-1312-s1-find-a-collaborator-and-tell-unknown-from-none.md` (the file keeps S1's name; its content is S1a, P-D1). S1b, S2, S3 and S4 each get their own build prompt, drafted when the cut before it has merged, with anchors re-read then. |
| Numbering | No new AD (ceiling **AD-1431**, next AD-1432, `scripts/ad_ceiling.py` 2026-12-07, from GitHub issue titles: 1678 issues, not truncated). No BF. Follow-ups start at **F154** (#2034 holds F1 to F153; its newest comment files F145 to F153). |
| Boundary | `ui/` only. Every backend change is a request to the main lane on #1366 (section 9). Nothing targets `D:\ProbOS\ui\dist`. No enterprise, pricing or commercial content. |

---

## 1. The cut and the order (P-D1)

The issue's step 1 is about 95 Vitest cases across the crew journey and four unrelated record panels. One cut of that size would hold a milestone that mixes the roster with the metrics dashboard and the Ship's Locker, which reviews badly (different consumers, different routes). Step 1 is therefore cut in two at the seam between **the journey** (find a person, read what they can do, hand over to Personnel) and **the record panels** (the Service Record, Skill Coverage, Behavioral Metrics, the Ship's Locker). Step 3 is cut in two at the seam between forms and authority.

| Cut | Name | Scope | Est. Vitest | Milestones | Depends on |
|---|---|---|---|---|---|
| **S1a** | Find a collaborator, tell unknown from none | The shared `ResourceStatus` view; pure crew search and truth helpers; the band's Crew roster (failure states, a labelled search field, availability unknown, no trust bar, unfilled posts); the profile's Service tab becomes inspection only, with the resolved tool access the service record already returns; "Manage access in Personnel" opens Personnel at that crew member; Personnel's roster shows a failed read as a failure | about 51 | 4 + M0 | nothing |
| **S1b** | The records say what they do not know | The Service Record (one status for a failed read; "not reported" for absent fields; the billet line; the three skill populations labelled; the resolved tool list it already receives); Skill Coverage (a failed read is not zero skills); Behavioral Metrics ("not available" and "not yet computed" told apart; the composite named with its thread count; "not measured" for an empty analysis; no internal copy); the Ship's Locker (callsigns, no implied incapability, a failed pack read is not "disabled") | about 44 | 4 + M0 | S1a (`ResourceStatus`, `crewTruth.ts`) |
| **S2** | One knowledge place | Notebooks becomes a scope of the Knowledge destination over one search/filter/selection state; Records gains text search; the Notebooks reader is the Records reader; every knowledge read on `ResourceStatus` (Records' local `ResourceBoundary` migrates); the filter fields labelled and the chips keyboard-operable; the Bridge "Notebooks" action and the store's notebook actions kept as adapters | about 55 | 4 | S1a |
| **S3** | Settings on the shared form family | `Input`, `Select`, `Range` primitives (AD-1202 F36); Settings sized for 390/768/1440 (F11); Settings stops covering the band (F30); Close with a draft asks before discarding (F23); `openSettings(sectionId?)` so a refusal can link to a section; the presentation reset control (F81); Personnel's and Knowledge's remaining native fields named | about 55 | 4 | S2 (FilterRail), AD-1202 slice 1 (merged) |
| **S4** | Administration in context | Personnel's switches (capability, ambient vision, skills, tool certifications) behind one-change drafts that show the crew member, the item, current to next value, the source layer and the affected scope, with Apply and Discard (P-D7); the crew member's pending capability requests in their record through the shared card (P-D8); trust separated from the profile's Health tab; the Health tab's proactive-cooldown write moved behind the same draft; policy links where R5 exists; Personnel, Metrics and the Locker on the one overlay lifecycle | about 58 | 4 | S3 (the form family), S1b |

**Order:** S1a, S1b, S2, S3, S4. S2 may run in parallel with S1b (they share no file once S1a has merged: S1b edits `personnel/ServiceRecord.tsx`, `personnel/SkillCoverage.tsx`, `BehavioralMetricsPanel.tsx`, `bridge/ShipsLockerPanel.tsx`; S2 edits `NotebooksPanel.tsx`, `KnowledgeBrowserPanel.tsx`, `knowledge/*`, the store's notebook and knowledge actions). S3 follows S2; S4 follows S3 and S1b.

**AD-1312 before AD-1309 holds.** AD-1309 (#1362) works in the conversation, composer and thread paths (`ProfileChatTab.tsx`, `threadApi.ts`, the chat store actions). S1a edits the roster, the Service tab, `CapabilityPanel.tsx`, the Personnel console and the store's manifest, presence and Personnel actions. The only shared file is `useStore.ts`, in different actions. Nothing in the code blocks either order.

---

## 2. Slice-wide decisions (recorded on #1366 as "decided by the Architect")

| # | Decision | Reason |
|---|---|---|
| P-D1 | The cut and order of section 1. Step 1 is cut into S1a and S1b; step 3 into S3 and S4. | Builder-sized cuts of about 50 cases and four milestones; each has a mounted consumer; no milestone mixes unrelated panels. |
| P-D2 | **The profile's Service tab becomes inspection only.** `CapabilityPanel` gains `mode?: 'inspect' \| 'edit'`, default `'edit'`, so Personnel's Service Record is byte-identical. The profile passes `'inspect'`: no toggle, no write, and a **Manage access in Personnel** button that opens Personnel at that crew member. The same writes stay in Personnel until S4 puts them behind drafts. | The issue: "separate inspection from granting/restricting" and "viewing never grants, approves or publishes". Today the tab is a one-click, optimistic, unscoped write (`CapabilityPanel.tsx:117-131,238-267`, mounted at `ProfileServiceTab.tsx:140`). Removing one of two write surfaces for the same route weakens no control: every write remains reachable, through Personnel. |
| P-D3 | **UI only.** Backend changes are requests R1 to R6 on #1366 (section 9). Each slice ships without them and states the limit in its wording. | The lane's boundary. |
| P-D4 | **One status view, `ui/src/components/ui/ResourceStatus.tsx`,** extracted from Records' local `ResourceBoundary` (`KnowledgeBrowserPanel.tsx:23-53`) with the same strings. S1a mounts it in five places (the roster's crew list and availability, the Service tab's tool access and capabilities, Personnel's roster); Records migrates in S2. | #1142's "no unused library": it lands with consumers. One wording for loading, empty, disabled, unauthorized, unavailable, failed and stale across the HXI. |
| P-D5 | **Notebooks becomes a scope of the Knowledge destination (S2).** `/api/records/browse` already takes `directory` and `author` (`src/probos/routers/records.py:263-287`); the Bridge's "Notebooks" action opens Knowledge with `directory=notebooks`; `openNotebooks` and the other notebook actions stay as adapters for one release. | UX-17: one search and one reader for one body of documents. No backend change. |
| P-D6 | **The form family (F36: `Input`, `Select`, `Range`) is built inside S3**, not as a prerequisite slice. #1142's F36 row closes with S3 (`Refs #1142`). | AD-1202 1b deferred F36 "with AD-1312's Settings migration" (`prompts/ad-1202-s1b-the-bridge-stations.md:54,723`). S1a and S2 need only `Field`/`useField`, which exist. |
| P-D7 | **Authority edits in S4 are one-change drafts**, each showing the crew member, the item, current to next value, the source layer and the affected scope, with Apply and Discard; cancel leaves state untouched; no multi-change batch. | The capability route is per item (`POST /api/agent/{id}/capabilities/set`, `src/probos/routers/agents.py:1801`). A batch would invent partial-failure semantics the server does not have. A one-change draft is the issue's "explicit draft/apply/discard" at the granularity the API supports. |
| P-D8 | **Contextual pending decisions (S4)** filter the existing `approvalResources.capability` by `agent_id` (`ui/src/store/types.ts:20-22`) and render the shared `CapabilityRequestCard` under the existing polling lease. No new store, inbox or semantics. | #1166, #1170, #1175 are preserved as built: one card, one decide route (`src/probos/routers/capability_requests.py:121`). Personnel's directive approvals (`src/probos/routers/crew.py:757`) are a separate AD-900/901 path and are not merged. |
| P-D9 | **Wellness and clinical data stay out of crew inspection.** | AD-1260's wellness domain has no HTTP route (section 8, row 3); clinical stays in Personnel's Clinical view (`CrewPersonnelConsole.tsx:296,348-355`). |
| P-D10 | **The profile tab keeps its key and label "Service", and S1a keeps the heading "SERVICE CONFIGURATION".** | Thirteen test files mock `ProfileServiceTab`; a rename is cosmetic. |
| P-D11 | **The roster draws no trust bar (S1a).** Rank stays as text. Trust stays where it is in the profile's Health tab until S4 separates it from health. Showing "not measured" needs R6. | The route always sends a number: a prior when the trust network holds no record, and a 0.5 written by the server when there is no network or the read fails (section 8, row 1). A bar can neither tell those apart nor be made honest by the UI. The issue's lead list (identity, expertise, availability, current work, contributions) does not name trust, and its decision text says "trust/confidence is not service health". Rank is what the ship uses (earned agency) and is shown as a fact of the ship, not as evidence. |
| P-D12 | **Wording is an acceptance criterion.** Every new user-visible string names the route field it is derived from and the limit it must state. A string that claims more than its field fails review. Each build prompt carries the table. | The issue: "Unknown/unmeasured is not zero"; "no fabricated progress". |
| P-D13 | **Availability:** a crew member missing from the presence map reads **Availability unknown**, not Offline; `working` reads **Recently active** (in `PresenceDot`, so every consumer). The wire states are unchanged. | The route's own docstring: `working` is "an honest recent-activity proxy ... NOT a true in-flight flag" (`src/probos/routers/crew.py:174-177`). Absence happens only on a failed read, a boot without a registry, or a manifest entry with no registered agent (section 8, row 2). |
| P-D14 | **Resolved tool access comes from the service record (S1a, S1b).** `GET /api/crew/{id}/record` already returns `tools`: the tools the agent holds at read access or more, resolved through the real permission chain (`src/probos/acm.py:528-552`). No HXI surface renders it (`ServiceRecord.tsx:81-82` types it and never reads it). S1a shows it in the profile's Service tab; S1b in the Service Record. | It removes the false "no tools" ceiling without a backend change, and narrows R1 to the permission level and the deciding layer. |
| P-D15 | **No new storage key in any AD-1312 cut before S3.** The roster's search text, the inspect mode and the Personnel preselect live in component or store memory. | No persisted-schema change; nothing to migrate. |

**Captain conditions.** None is met. No control is weakened (P-D2 removes one of two write surfaces for the same route and leaves the other), no authority is widened, no public API or persisted schema changes (P-D15), no production data is touched, nothing is spent, and nothing crosses the OSS boundary. Every backend change is a request to the main lane.

**The decision the Captain is most likely to overrule, as he would read it (P-D2):** "In a crew member's quarters, the Service tab no longer has On/Off switches for their tools, skills and mesh requests. It shows what they hold and where each item comes from, and a **Manage access in Personnel** button takes me to the same switches in Personnel." Overruling it costs one line: `ProfileServiceTab` passes `mode="edit"` instead of `mode="inspect"`, and the S1a tests of section 6.8 and 6.9 of the build prompt are deleted with it (the edit mode is unchanged and still tested). Nothing else in S1a depends on the choice.

The second and third most likely: **P-D11** (the roster loses its trust bar; the alternative is a bar captioned "score the system reports, measured or not", which still cannot tell a prior from evidence until R6), and **P-D5** (the Bridge's "Notebooks" button opens Knowledge scoped to notebooks rather than a separate panel).

---

## 3. What the Captain will see (three sentences per cut)

- **S1a.** The band's **Crew** list has a search field that finds a crew member by name, post, department, rank or the title of their open work, and when the crew list cannot be read it says so with a Retry instead of "Loading..." forever. A crew member the ship has no presence reading for shows "Availability unknown" instead of "Offline", "Working" reads "Recently active", and the trust bars are gone. In a crew member's quarters the **Service** tab shows the tools they can use as the ship resolves them, their explicit grants and restrictions and where each skill comes from, with no switches, and **Manage access in Personnel** opens Personnel with that person selected.
- **S1b.** A Personnel service record that cannot be read says so once, and a field the ship did not report reads "Not reported" instead of 0. The billet line no longer says "Fully qualified" when no qualification test was ever taken, and Behavioral Metrics shows "Not measured" with no threads analysed, names the composite with its thread count, and says when the metrics engine is not running. The Ship's Locker shows callsigns instead of agent ids and says a grant list is explicit grants only.
- **S2.** **Knowledge** holds both Ship's Records and the crew's notebooks, with one search box, one set of filters and one reader, and a selected document stays selected when he switches between list, reader, graph and timeline. A knowledge source that is off, denied or failing says which, instead of "No notebooks yet." The Science station's **Notebooks** still works and lands in the same place.
- **S3.** Settings fits a phone and a tablet, leaves the navigation band visible, and asks before Close throws away unsaved changes. A message that names a setting can open Settings at that section. Every field has a name a screen reader announces.
- **S4.** Changing a crew member's access in Personnel goes through a short draft that shows who, what, from and to, where the current value comes from and what else it affects, with Apply and Discard. A crew member's pending capability requests appear in their record with the same card as the Bridge and the chat. Trust is no longer shown under Health.

---

## 4. The later cuts at contract level

### 4.1 S1b: the records say what they do not know

**Files:** `personnel/ServiceRecord.tsx`, `personnel/SkillCoverage.tsx`, `BehavioralMetricsPanel.tsx`, `bridge/ShipsLockerPanel.tsx`, `store/useStore.ts` (the metrics refresh only). No `CapabilityPanel` change (its edit mode stays byte-identical; S4 owns it).

| Surface | Today (anchor at `f27d46aa`) | S1b | Field and limit (P-D12) |
|---|---|---|---|
| Service Record, failed read | `safeJson` maps any failure to null (`ServiceRecord.tsx:170-196`); the page then prints "Developmental skills 0", "No cognitive skills.", "No billet assigned.", "No active assignments.", "Episodes 0" (`:300,314,358,395,417`) | One `ResourceStatus` labelled "Service record", with Retry; no section renders a value | HTTP status of `/api/crew/{id}/record` (503 when the ACM is absent, `crew.py:254-256`; 404 for an unknown agent, `:258-261`) |
| Service Record, absent field | `rec.skill_count ?? 0`, `rec.episode_count ?? 0` | "Not reported" | The ACM omits `skill_count`/`avg_proficiency` when the skill service is absent or throws (`acm.py:493-499`), `episode_count` likewise (`:502-509`), `cognitive_skills` likewise (`:514-526`): reachable on a successful read |
| Billet line | "Fully qualified for …" when `qualified` (`ServiceRecord.tsx:359-361`) | "No failed qualification on record for …", with "Requirements never tested are not reported here." | `billet.qualified` is true for no requirements, no store, no agent id or an untested requirement (`billet_registry.py:199-213,218-221`); R2 asks for per-requirement state |
| Billet absent | "No billet assigned." | "No billet reported." | The block is omitted when the billet registry is absent, the agent has no post, or the read throws (`crew.py:293-318`) |
| Assignments | "No active assignments." | "No open assignments reported." | `active_assignments` is `[]` on a work-store failure too (`crew.py:284-290`) |
| Skill populations | three lists, unlabelled as populations (`ServiceRecord.tsx:297-325`, `CapabilityPanel` SKILLS) | "Developmental skills (skill framework)", "Cognitive skills visible to this rank and department", "Runtime skills" | `skill_count` from AD-428 (`acm.py:495-497`); `cognitive_skills` from `get_descriptions(department, rank)` (`acm.py:514-524`) |
| Tools | `tools` typed, never rendered (`ServiceRecord.tsx:81-82`) | "Tool access" list with the S1a wording | `acm.py:528-552` (P-D14) |
| Skill Coverage, failed read | `.catch → zeros` → "No skills in the registry." (`SkillCoverage.tsx:60,84`) | `ResourceStatus` "Skill coverage" | Failed read only; the producer's own empty-on-missing-service (`skills.py:62-63`) and the per-agent profile failure that turns a held skill into a gap (`skills.py:73-85`) are R2 |
| Metrics, empty copy | `not_available` and `no_data` both become `latest: null` (`useStore.ts:2119-2122`), then "Behavioral metrics will appear after the first dream cycle (Step 13)." (`BehavioralMetricsPanel.tsx:314`) | `not_available` → "The behavioral metrics engine is not running."; `no_data` → "No behavioral metrics computed yet." | `system.py:686-690` returns the two statuses distinctly |
| Metrics, composite | "QUALITY" and a percent (`BehavioralMetricsPanel.tsx:236-239`) | "COMPOSITE (n measures, t threads)"; "Not measured" when `threads_analyzed === 0` | Mean of the available rates (`behavioral_metrics.py:223-234`); `threads_analyzed` (`:71`; `store/types.ts:1266`); a composite of 0.0 with no threads is a real producer output |
| Metrics, footer | "Facet breakdown … lands with AD-569f." (`BehavioralMetricsPanel.tsx:403`) | removed | internal roadmap copy |
| Locker, held by | `heldByLabel` → agent ids or "no explicit grants" (`ShipsLockerPanel.tsx:107-111`) | callsigns from the store's agents, id as fallback; "None (explicit grants only)"; a header note "Held by lists explicit grants only; access from rank and department is not listed." | `held_by` is explicit grants only and holds agent ids (`tools.py:55-60,73-89`) |
| Locker, packs | a failed read becomes `enabled:false` (`ShipsLockerPanel.tsx:62,156`) | `ResourceStatus` "Capability packs" | the route always answers 200 (`packs.py:39-61`): failed read only |

**Tests:** about 44 (ServiceRecord 16, SkillCoverage 6, Metrics 12, Locker 10). Pins: `ServiceRecord.test.tsx` (the "Fully qualified" case), `ShipsLockerPanel.test.tsx:76` ("no explicit grants"); both re-valued with inline reasons. **Browser:** one spec on the S1a harness (Personnel with the record 503; the metrics panel with `not_available`; the Locker with ids mapped).

### 4.2 S2: one knowledge place

- **State:** one `knowledge` slice: `{ scope: 'records' | 'notebooks', query, filters, selectedPath, view }`. The notebook actions (`useStore.ts:1971-2105`) become adapters that set `scope: 'notebooks'` and open Knowledge. Text search calls `/api/records/search?q=&scope=ship&directory=` (`records.py:220-245`); the browse filters it cannot apply are applied client-side and the result says so.
- **States:** every read on `requestResource`/`ResourceStatus`; Records' `ResourceBoundary` replaced by the shared view with its strings unchanged.
- **Fields:** FilterRail's five inputs through `Field` (`FilterRail.tsx:55-121`); its chips become `Button` with `aria-pressed`; the Notebooks search box gets its name (`NotebooksPanel.tsx:101-107`).
- **Compatibility:** `notebooksOpen` and the Bridge action (`bridge/stations.tsx:141-142`) kept; no storage key; `knowledgeBrowserOpen` stays the band's `isCurrent` (`shipDestinations.ts:42`).
- **Also:** the Spatial Explorer joins the knowledge place's lifecycle only if it needs no new destination kind; otherwise a follow-up.

### 4.3 S3: Settings on the shared form family

F36 primitives with mounted consumers (Settings' `FieldRow`, the Personnel and Knowledge fields left over); F11 sizing; F30 (Settings no longer `inset: 0` over the band); F23 (Close with a draft asks); `openSettings(sectionId?: string)` (`useSettingsStore.ts:63`); F81 (the presentation reset: only `probos.*.v*` and listed legacy layout keys, never `hxi_chat_history`, per `prompts/ad-1308-s3-plan-shells-layout-and-rooms.md:42`). R4 is used if merged; otherwise the Tools section keeps the server's copy, and the domain allowlist is not shown.

### 4.4 S4: administration in context

P-D7 and P-D8. Personnel's capability, vision, skill and tool-certification switches move behind drafts; `CapabilityPanel`'s edit mode becomes the draft host. Personnel's header controls, rows and view tabs become shared controls (F157, F158, F162). Trust leaves the Health tab (F161); the proactive-cooldown write goes behind a draft (F163). R3 and R5 are used if merged.

---

## 5. Readiness

| Cut | Ready to draft when | Blocking unknowns |
|---|---|---|
| S1a | now | none (section 8 settles every premise it uses) |
| S1b | S1a merged | none; R2 improves wording if merged first |
| S2 | S1a merged | none |
| S3 | S2 merged | F11 needs a fresh 390/768 measurement before drafting (the AD-1202 1a numbers are from 2026-12-02) |
| S4 | S3 and S1b merged | none; R3 and R5 optional |

---

## 6. Persisted presentation state

No AD-1312 cut before S3 adds, reads or migrates a storage key (P-D15). S1a reads none. S3's presentation reset is the first AD-1312 change to touch storage, under the S2-D12 rule already recorded.

---

## 7. Follow-ups (F154 onward)

Filed on **#2034** (the HXI lane's follow-up issue) after S1a merges, after a duplicate search, unless the Owner column names another issue.

| # | Finding | Evidence | Owner | Filed on |
|---|---|---|---|---|
| F154 | The band's Crew roster lists billeted crew only: the manifest skips an agent type with no ontology assignment, so unbilleted crew appear only in Personnel. S1a's empty text points to Personnel; it does not change the source. | `src/probos/ontology/service.py:525-528`; `src/probos/routers/crew.py:45-48` | S4 or a main-lane request (a manifest with unbilleted crew) | #2034 |
| F155 | `CoEditPanel` reads absent presence as offline. | `ui/src/components/workstation/CoEditPanel.tsx:184` | AD-1310 (workstations) | #2034 |
| F156 | The Personnel console's floating default rectangle is 880 x 660 at (120, 80); at 390 and 768 px most of it, the record pane included, is off-screen. S1a's browser test records it report-only. | `ui/src/components/personnel/CrewPersonnelConsole.tsx:199-214`; default rect in `CrewPersonnelConsole.test.tsx:10` | S4 | #2034 |
| F157 | Personnel's header controls are `span role="button"` with click handlers only. | `CrewPersonnelConsole.tsx:248-279` | S4 | #2034 |
| F158 | Personnel's view switcher is a row of buttons without tab semantics. | `CrewPersonnelConsole.tsx:284-321` | AD-1202 (a Tabs primitive) | #1142 |
| F159 | Two ranks: the manifest's rank is derived from trust, the service record's from the profile store; they can disagree. | `service.py:552`; `acm.py:473` | main lane (with R6) | #1366 |
| F160 | The roster's work search reads only the work items this HXI has loaded. | `useStore.ts:501,1655`; S1a-D6 | observation | #2034 |
| F161 | The profile's Health tab leads with Trust. | `ProfileHealthTab.tsx:27-37`; tab label `AgentProfilePanel.tsx:41` | S4 | #2034 |
| F162 | Personnel's roster rows are `div role="button"` with click handlers only. | `CrewPersonnelConsole.tsx:389-393` | S4 | #2034 |
| F163 | The Health tab writes the proactive cooldown directly. | `ProfileHealthTab.tsx:139` | S4 | #2034 |

S1a's build prompt adds **F164** (the Service tab's tool access shows ids; R1 asks for names).

**Inherited rows owned by AD-1312, disposition:** F11 (Settings sizing) S3; F23 (Close discards a draft) S3; F30 (Settings covers the band) S3; F81 (presentation reset control) S3; AD-1308 S3a's "the other panels" not on the shared lifecycle (`prompts/ad-1308-s3a-every-place-closes-the-same-way.md:306`): Notebooks and the Spatial Explorer S2, Personnel, Metrics and the Locker S4. AD-1202 F36 S3 (P-D6).

---

## 8. Drift: the verification report against the producers

The report of 2026-12-07 read most "absent" cases at the UI layer. The orchestrator's check found that A1.3 rests on a UI default the real route never triggers; the Architect then read the producer of every verdict that rests on a UI default. Each row names the producer anchor that changed the verdict.

| # | Report verdict | Producer evidence | Verdict now |
|---|---|---|---|
| 1 | A1.3 "absent trust is fabricated" (`useStore.ts:1951`, `trust_score ?? 0.5`) | `get_crew_manifest` writes `trust_score` and `rank` on every entry: the network's score, or 0.5 and `ensign` when there is no network, no agent id, or the read raises (`src/probos/ontology/service.py:547-558`). `TrustNetwork.get_score` returns the prior for an agent with no record (`src/probos/consensus/trust.py:1017-1022`). The profile route starts from `TRUST_DEFAULT` (`src/probos/routers/agents.py:254-264`). Rank is `Rank.from_trust` of the same score (`service.py:552`). | **Rewritten.** The UI default is unreachable from the real route. The real limit is server-side: a measured score, the prior and the no-network default all arrive as numbers, and the roster cannot tell them apart. P-D11 and R6. S1a removes the `?? 0.5` anyway (a stub that omits the field must not draw 0.5). |
| 2 | A1.4 "absent presence reads offline" | `crew_presence` returns a state for every crew agent in the registry (`crew.py:211-230`); it returns `{}` only when the registry is absent (`:183-185`). A manifest entry whose agent id is empty (an unfilled post, `service.py:538`) or not a registered crew agent is absent from the map. `working` is a recent-activity proxy (`crew.py:174-177,221-227`). | **Downgraded** to "absent on a failed read (`useStore.ts:1961-1969` swallows it), a boot without a registry, or an entry with no registered crew agent". The fix stays in S1a with wording tied to those cases (P-D13). New: "Working" claims more than the route; S1a relabels it. |
| 3 | A2 "AD-1261/AD-1260/AD-1287/AD-1270 have no route" | Router-wide enumeration (orchestrator and Architect): 0 files in `src/probos/routers` mention `maturity`, `profile_qualification`, `qualification_store`, `authority_domain`, `wellness_domain`, `collect_authority_state` or `collect_wellness_state`. | **Holds.** |
| 4 | A1.9 "no per-agent read route exposes effective tool permission" | `GET /api/crew/{id}/record` returns `tools`: every registered tool the agent holds at read access or more, resolved through `check_permission` with the agent's profile rank and department (`src/probos/acm.py:528-552`; `tools/registry.py:343-360`). | **Corrected.** A resolved list exists; it carries no permission level and no deciding layer. The capabilities route still lists explicit grants only (`agents.py:1264`) and still turns an absent store into empty lists (`:1253,1261-1263`). P-D14; R1 narrowed. |
| 5 | A1.10 "the Service Record renders unknowns as 0/empty" | The ACM omits `skill_count`, `avg_proficiency`, `episode_count`, `cognitive_skills`, `tools` and `duties` when their subsystem is absent or throws (`acm.py:493-526,532-552,559-577`); `active_assignments` is `[]` on a work-store failure (`crew.py:284-290`); `billet` is omitted on several paths (`crew.py:293-318`). | **Strengthened.** Reachable on a successful read, not only on a failed one. S1b. |
| 6 | A1.14 "Skill Coverage shows a failure as zeros" | The route itself answers 200 with `{skills: [], crew_count: 0, gap_count: 0}` when the skill registry, the skill service or the registry is absent (`skills.py:59-63`), and a per-agent profile failure is skipped, so that agent's skills count as gaps (`skills.py:73-85`). | **Split.** The UI part (a thrown or non-OK read becomes zeros, `SkillCoverage.tsx:60`) is a failed-read case, fixed in S1b. The producer part is R2. |
| 7 | A1.15 "Ship's Locker 'no explicit grants'" | `held_by` is documented and built as explicit grants only, holding agent ids (`tools.py:55-60,73-89`). `/api/packs` answers 200 in every configured case (`packs.py:39-61`). | **Downgraded.** The label is exact for its field; the defect is the implication of incapability and the raw ids. The packs "disabled" is a failed-read case only (`ShipsLockerPanel.tsx:62,156`). S1b. |
| 8 | A1.16 "Quality 0% without validity" | The composite is the mean of the available rates, 0.0 when nothing was analysed (`behavioral_metrics.py:223-234`). The route distinguishes an engine that is not wired (`not_available`) from no snapshot yet (`no_data`) (`system.py:686-690`); the store collapses both to `null` (`useStore.ts:2119-2122`), so the panel says metrics "will appear after the first dream cycle" even when the engine is not running. | **Strengthened.** Real producer outputs. S1b. |
| 9 | A3.2 "Notebooks shows a failure as empty" | `/api/records/documents` and `/api/records/search` answer 503 when the records store is absent (`records.py:87-88,236-237`) and 400 on a bad parameter. | **Holds, on a failed or 503 read.** S2. |
| 10 | A3.5 "FilterRail fields unnamed" | Not a UI default; an accessibility finding. | **Unchanged.** S2. |
| 11 | A1.2 "roster 'Loading...' forever" | The manifest route answers 503 only when the ontology is absent (`ontology.py:62-63`). | **Holds, on a 503 or a thrown fetch.** S1a. |
| 12 | (new) Personnel's roster | A failed `/api/crew/roster` read becomes `[]` and "No crew aboard." (`CrewPersonnelConsole.tsx:91-101,371-374`); the route answers `[]` itself only without a registry (`crew.py:57-59`). | **New, failed-read case.** S1a (the file is already touched for the preselect). |
| 13 | (new) The band roster omits unbilleted crew | `service.py:525-528`; `crew.py:45-48` | **New.** F154. |

---

## 9. Backend requests to the main lane (post as one comment on #1366)

> **AD-1312 asks the main lane for six read-side changes.** The HXI lane builds none of them. Each slice ships without them and states the limit in its wording. Anchors are at `f27d46aa`.
>
> **R1. `GET /api/agent/{id}/capabilities`: effective tool permission and per-axis availability.**
> - Requested: for each registered tool, its name, the effective permission (`ToolRegistry.resolve_permission`, `tools/registry.py:276-341`) and the layer that decided it (scope, restriction, rank default, Captain grant or restriction); and an `availability` per axis (tools, skills, mesh intents) in the `readiness.py` envelope, so an absent store is not an empty list.
> - Gap: the route lists explicit grants only (`routers/agents.py:1264-1277`) and returns empty lists when a store is absent (`:1253,1261-1263,1281-1283`). Its docstring says tools carry a `role_default` source (`:1250-1251`); the code never emits one. `routers/tools.py:55-58` says the per-agent hub shows "an agent's full effective set"; it does not.
> - Without it: S1a shows the resolved read-or-more list from the service record (`acm.py:528-552`) beside the explicit list, and says the level and the deciding rule are not reported.
> - Benefits: S1a (wording), S4 (a draft can show the deciding layer).
>
> **R2. `GET /api/crew/{id}/record` and `GET /api/skills/coverage`: say what was not read.**
> - Requested: (a) on the record, a list of the blocks that were not read (skills, episodes, cognitive skills, tools, duties, billet, assignments) instead of omitting them or returning `[]`; (b) per billet requirement, a state of `passed`, `failed`, `untested` or `unknown`; (c) on coverage, an `availability` when the skill registry or service is absent, and the number of crew whose profile read failed.
> - Gap: omitted keys (`acm.py:493-526,532-552`); `active_assignments: []` on failure (`routers/crew.py:284-290`); `billet` omitted on several paths (`:293-318`); `check_qualifications` returns `(True, [])` for no requirement, no store, no agent id or an untested requirement (`ontology/billet_registry.py:199-213,218-221`); coverage answers 200 with zeros without its services (`routers/skills.py:59-63`) and skips failed profiles, so held skills count as gaps (`:73-85`).
> - Without it: S1b says "Not reported", "No billet reported", "No open assignments reported" and "No failed qualification on record; requirements never tested are not reported".
> - Benefits: S1b.
>
> **R3. A read route for AD-1287's evidence-bound qualification (#1334).**
> - Requested: per crew member, the qualification records with their evidence, time and scope.
> - Gap: no router reads the profile qualification store (0 files in `routers/` mention `profile_qualification` or `qualification_store`).
> - Without it: no AD-1312 surface shows qualification beyond the billet line.
> - Benefits: S4 (optional).
>
> **R4. Settings: the Tools section's copy and the browser domain allowlist.**
> - Requested: replace "Adding new MCP servers via the UI is forward marker AD-741-2." (`settings/section_registry.py:450-454`); expose `browser_tool.domain_allowlist` (`config.py:1280`, `list[str] | None`) as a Settings field, which needs a list field kind (the Tools section's fields are at `section_registry.py:455-464`).
> - Without it: S3 leaves the copy as the server sends it and shows no domain field.
> - Benefits: S3.
>
> **R5. A policy reference on browser refusals.**
> - Requested: a machine-readable reference (for example `policy: "browser_tool.domain_allowlist"` or `"browser_tool.domain_denylist"`) beside the reason string.
> - Gap: the refusal returns only `"in denylist"` or `"not in allowlist"` (`tools/browser/tool.py:1532-1545`).
> - Without it: no refusal links to Settings.
> - Benefits: S4.
>
> **R6. Trust and rank: measured or not.**
> - Requested: on each crew-manifest entry and on the agent profile, whether the trust score is measured, for example `trust_score: null` when the trust network holds no record or is absent, or a `trust_measured: boolean`; the same for the rank derived from it.
> - Gap: the manifest writes 0.5 and `ensign` when there is no trust network, no agent id or the read raises (`ontology/service.py:547-558`); `TrustNetwork.get_score` returns the prior for an agent with no record (`consensus/trust.py:1017-1022`); the profile route starts from `TRUST_DEFAULT` (`routers/agents.py:254-264`) and derives rank from it (`:261`); the record route uses `get_score` too (`acm.py:483-484`).
> - Without it: the roster draws no trust bar (S1a); the profile's Health tab keeps its number until S4.
> - Benefits: S4 (trust shown as measured or not, apart from health).

---

## 10. Risks the plan cannot close

| # | Risk | Mitigation |
|---|---|---|
| 1 | The Captain wants the profile's switches back (P-D2). | One prop value; section 2. |
| 2 | A string in a later slice claims more than its field once a backend request lands with different semantics. | P-D12: each build prompt re-reads the route and carries its own wording table. |
| 3 | S2's client-side filtering of search results is mistaken for server filtering. | S2's wording states it; a follow-up asks for server-side filters if the Captain wants them. |
| 4 | Screen readers, touch, Safari and Firefox are not run. | Not claimed in any cut. |

---

## 11. Prior Art and Blind Spots

Date used for overdue checks: **2026-12-07**.

| Source | Decision | Reason |
|---|---|---|
| `docs/development/hxi-live-ux-review-2026-09-07.md` UX-16 to UX-19, UX-22 | **Adopt** as the defect list, re-verified (section 8) | The review is ten weeks old; section 8 is its re-reading against the producers. |
| `ui/src/utils/resourceState.ts` and `src/probos/routers/readiness.py` (#1368) | **Adopt** | One status vocabulary already exists on both sides; P-D4 gives it a shared view. |
| `prompts/ad-1308-s3-plan-shells-layout-and-rooms.md` | **Adopt** the plan shape | The lane's model for a multi-cut plan. |
| Effective-permission views that show the deciding rule beside the result, as access-review tools do | **Adapt** as R1's "deciding layer" | ProbOS already computes the layers (`tools/registry.py:287-341`); the HXI needs them read-only. No external code is taken. |
| `docs/research/reference-projects.md` | **Considered, deferred** | No listed project covers crew inspection, knowledge scoping or per-item permission drafts; no row was examined or updated. |

**Blind spots named:** the band roster omitting unbilleted crew (F154); two rank sources (F159); presence's `working` as a proxy (P-D13); the record route's resolved tools never rendered (P-D14); the producer-side zeros of Skill Coverage (row 6); metrics' two empty statuses collapsed (row 8); the Personnel console off-screen at 390 px (F156).
