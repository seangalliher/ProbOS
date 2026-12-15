# BF-1076: the workforce resources and the notebook reads take an agent's department from the ontology; the Yeoman's department attribute is retired (#2143 J7)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15

**Number:** BF-1076 (allocated on #2143, comment 7724092772: wave 4 slice B). `prompts/bf-1076*` and `tests/test_bf1076*` match nothing on this base and `git log --all --grep=BF-1076` is empty (section 11). AD ceiling for the record: AD-1431 (`scripts/ad_ceiling.py`, GitHub issue titles); no AD is allocated here.

**Base:** `c8139984a25d` (main `312bbe1bb890` plus wave 2, BF-1069 to BF-1071, plus wave 3, BF-1072 to BF-1074). Siblings on the same base: BF-1075 (J3) edits `cognitive/standing_orders.py`, `config/standing_orders/*.md` and their tests: no file in common. BF-1077 (B1's work_item_assigned half) edits `workforce.py`, `routers/workforce.py` and may edit `runtime.py`: **shared file `src/probos/runtime.py`**; this slice's hunks there are `:76-78` (an import) and `:4452-4492` (`_register_workforce_resources`, `_build_resource_characteristics`); probe 6. `proactive.py` was edited by BF-1073 at the CHALLENGE lines only (`:35` import and the parsers); no SEARCH below touches them.

**Status:** ready to build. **Dependencies:** none beyond the base. **Estimated tests:** one new file, `tests/test_bf1076_readers_take_the_ontology_department.py`, 6 functions / 12 cases (6 red at base); edited: `tests/test_yeoman_agent.py` (1 assertion), `tests/test_self_monitoring.py` (1 test), the `_self_monitoring` helpers of `tests/test_bf949_notebook_reader_identity.py` and `tests/test_bf950_oracle_result_age.py`.

**Files changed:** `src/probos/cognitive/yeoman.py`, `src/probos/runtime.py`, `src/probos/startup/communication.py`, `src/probos/proactive.py`, the new test file, the four edited test files.

**Shared contracts changed (named):**
1. **An access-control input:** the `reader_department` that the proactive self-monitoring context passes to `RecordsStore.read_entry` (twice) and `RecordsStore.search` (once). Every consumer and the visibility delta: section 3.
2. **A workforce view value:** `BookableResource.department` and the department entry of `characteristics` of the resources registered at boot (in memory only, `workforce.py:11830-11832`; never persisted). Consumers: section 4, rows 4-5. No shape changes.
3. **A private signature:** `ProbOSRuntime._register_workforce_resources(work_item_store=None, ontology=None)` and `_build_resource_characteristics(agent, dept="")`, both with defaults; every caller in section 4.
4. **Startup order:** `init_communication` registers the resources after it builds the ontology, not before.

No event payload, persisted schema, config field or HTTP shape changes.

## 0. Access review (high-risk; read first)

**No agent type gains access its role does not warrant, and no authorization, privacy or audit control is weakened.** The three reads are confined to the reader's own notebook directory (`notebooks/{callsign}/`, `proactive.py:2900-2903`, `:3012`, `:3035`; the queued slug is `[\w-]+`, `proactive.py:354`, so it cannot leave the directory) and keep `reader_id=callsign`. Inside that directory the department only decides `department`-classified notes written by **another** author, and the change applies the records rule as written: `config/ontology/records.yaml:39-42` ("Visible to department members", `access_scope: same_department`), `record_is_readable` (`records_store.py:177-179`, `:221-224`) and `read_entry` (`:1551`). One case widens inside that rule (another author's `department` note for the reader's own department) and one narrows (another author's `department` note with no department, which `read_entry` admitted to a reader of no department by its empty-equals-empty comparison, and which `record_is_readable` already refuses, `:195-202`). No shipped writer puts another author's note in an agent's notebook directory (section 11, A5), so on the vessel both counts are expected to be zero (probe 7). Every note the reader authored was readable before and stays readable. The Captain reader, the scope (`ship`) and the reader id are unchanged.

The workforce change alters no decision: in production every pull, claim, assignment and eligibility check reads the department of the pull authority (`runtime.py:4498-4577`, identity from the ontology), which replaces the registered department and characteristics (`workforce.py:10948-10958`); the store is built once, always with that authority (`communication.py:435-447`, `runtime.py:3414`). The registered values are display and filter only.

### Per agent type (the default crew: the 16 assignments of `config/ontology/organization.yaml:378-442`)

| Agent type (callsign) | Ontology department | Workforce resource `department` and department skill: before -> after | Records `reader_department`: before -> after |
|---|---|---|---|
| architect (Number One), counselor (Troi) | bridge | "" (no skill) -> `bridge` | "" -> `bridge` |
| yeoman (Yeo) | bridge | `Bridge` -> `bridge` | `Bridge` -> `bridge` |
| engineering_officer (LaForge), builder (Forge) | engineering | "" -> `engineering` | "" -> `engineering` |
| scout (Wesley), data_analyst (Rahda), systems_analyst (Dax), research_specialist (Brahms) | science | "" -> `science` | "" -> `science` |
| diagnostician (Bones), surgeon (Pulaski), pharmacist (Ogawa), pathologist (Selar) | medical | "" -> `medical` | "" -> `medical` |
| security_officer (Worf) | security | "" -> `security` | "" -> `security` |
| operations_officer (O'Brien), training_officer (Tucker) | operations | "" -> `operations` | "" -> `operations` |
| every non-crew registry entry (infrastructure and utility agents; no assignment) | none | "" -> "" | (does not reach the notebook block) |

Derived from: the ontology table (read `organization.yaml:1-21`, `:378-442`, posts `:22-377`); before = the class attribute (`yeoman.py:135`; no other agent class has one, section 11 A1) read by `runtime.py:4474`, `:4490` and `proactive.py:2952`, `:3005`, `:3037`; after = `read_skill_standing` (`skill_catalog.py:255-296`). T1 asserts this table against the real ontology.

**What each reader does differently with the new value (the same for every crew row; the Yeoman's row changes only case):**
- **Workforce resources.** The snapshot the HXI WorkBoard reads (`workforce.py:11997-12003`; `ui/src/components/work/WorkBoard.tsx:307`, `:363`, `:385`, `:401`) and `GET /api/workforce/resources?department=` (`routers/workforce.py:967-979`, `workforce.py:11842-11856`) show and filter by the ontology id. Before, the WorkBoard grouped every crew member but the Yeoman under "Unassigned" and offered one department, `Bridge`. Pull, claim, assignment, `_pull_visible`, `_requirements_allow` and `_check_eligibility`: unchanged (they read the pull authority's resource).
- **Index previews** (`proactive.py:2949-2953`): the listing is `author=callsign` (`:2900-2903`), so every previewed note is the reader's own and passes on authorship; no change.
- **Read-back pull** (`:3005-3024`): before, it ran only for the Yeoman (`if dept and entries`); now it runs for every crew member with notes, searching its own directory for its department word with `record_is_readable`. New: the top hit becomes `notebook_content`, which the proactive prompt renders (`cognitive_agent.py:9887-9889`, `:11835`). Admitted: the reader's own notes up to `ship`, and another author's `department` note of the reader's department.
- **Queued `[READ_NOTEBOOK slug]` read** (`:3028-3050`): before, with "", it admitted another author's `department` note with no department and refused one of the reader's department; now the reverse.

## 1. Problem

J7 (#2143, section J): `src/probos/cognitive/yeoman.py:135` keeps `department = "Bridge"  # ontology is the source of truth; this is documentation`. The ontology's id is `bridge` (`organization.yaml:76-78`, `:387-390`). The item names the readers at `runtime.py:4474`, `:4490` (hold) and `proactive.py:2975`, `:3028`, `:3060` (now `:2952`, `:3005`, `:3037`, 23 lines up), and the pin `tests/test_yeoman_agent.py:121` (holds).

Re-run enumeration (section 11, A2): **ten** reads of a department attribute of an agent object in `src`, not five:

| Site | Reads | Source today | This slice |
|---|---|---|---|
| `runtime.py:4474`, `:4490` | registered resource department, department skill | attribute (Yeoman `Bridge`, others "") | the ontology |
| `proactive.py:2952`, `:3005`, `:3037` | notebook `reader_department` and search query | attribute | the ontology |
| `cognitive/cognitive_agent.py:6302-6306`, `:6477-6481` | sub-task `_department` (prompt text; `sub_tasks/evaluate.py:426` looks up `dept_profiles`, empty in `config/system.yaml:1343-1344`) | attribute, else the static map | unchanged; the Yeoman's value becomes the static map's `bridge` (`standing_orders.py:74`); F2 |
| `startup/finalize.py:1329` | boot camp roster department | attribute, else the static map | unchanged; Yeoman `Bridge` -> `bridge`; F2 |
| `cognitive/communication_benchmarks.py:281` | probe scenario and rubric text | attribute, else `_department` attribute (no agent has either) | unchanged; the Yeoman's text loses `Bridge`, as every other crew member's already does; F1 |
| `cognitive/qualification_tests.py:683` | fabrication template key | same | unchanged; no effect: `"bridge"` is not a template key (`:561-599`), so the Yeoman got `_default` before and after; F1 |
| `cognitive/crew_finalizer.py:1689`, `:2722`; `cognitive/crew_verifier.py:1559` | convergence `department` | attribute | unchanged; fallback-only: the executor reads the identity from the runtime's ontology unless registry, ontology and trust network are all absent (`agentic_dispatch.py:576-599`), and the correction runtime deletes it (`crew_verifier.py:1028`); F3 |

**A premise the plan did not state:** the registration runs inside `init_communication` at `startup/communication.py:450`, before that function builds the ontology (`:837-848`) and before the runtime assigns `self.ontology` (`runtime.py:3570`; `None` from `:1264` until then). A reader that took `self.ontology` at registration would register **no** department for anyone, the Yeoman included. So the registration moves after the ontology and is handed it.

## 2. Solution

1. `_register_workforce_resources` gains `ontology: Any | None = None`; per agent it reads `read_skill_standing(ontology=ontology, trust_network=None, ...)[0] or ""` once and hands it to `BookableResource(department=...)` and to `_build_resource_characteristics(agent, dept)`. No fallback to `self.ontology` (the only production caller passes it; a hidden second source is what this item removes).
2. `init_communication` calls the registration after the ontology block, with `ontology=ontology`; the old call goes.
3. `_build_self_monitoring_context` reads `reader_dept` the same way once at the top of the notebook block (`ontology=getattr(rt, "ontology", None)`, as `proactive.py:1567` and `:1826` read it) and uses it at the three sites.
4. `YeomanAgent.department` is removed; its test asserts the class has no such attribute.

Rejected (one line each): a fallback to the static map `get_department` (a second source; it differs from the ontology for `architect` until BF-1075); `read_runtime_skill_standing` (it also reads the trust score, which these readers discard, and an `AsyncMock` score in a stand-in runtime would leave an un-awaited coroutine); reading the ontology inside `_build_resource_characteristics` (its second caller, the pull authority, filters that entry out and adds the identity's own, `runtime.py:4573-4576`); registering twice, before and after the ontology (the first pass publishes empty departments); refreshing resources on every snapshot (a per-read cost for a value that changes only with the ontology file).

## 3. Decisions

- **D1. No department -> "".** When the ontology is absent, raises, or answers anything but a non-empty `str`, both readers use "" (today's value for every crew member but the Yeoman). For the records rule "" is the restrictive value on the search path (`record_is_readable` needs a non-empty department, `:222`).
- **D2. Read once.** Registration: once per agent at boot (as before). Self-monitoring: once per context, before the listing; the three reads share it.
- **D3. The Yeoman's pin** becomes `assert not hasattr(YeomanAgent, "department")`; the ontology's `yeoman -> bridge` is asserted in T1's premise and in T3 (read at the moment startup registers).
- **D4. The semantic pull goes live for all crew.** It is the behaviour its comment documents (`proactive.py:2997-3003`) and was inert for 15 of 16 crew because of this defect. Cost: one keyword search over the agent's own notebook directory per proactive context, in a worker thread (`records_store.py:1789-1799`), and up to 300 characters of read-back in the prompt.
- **D5. The other five attribute readers stay** (section 1 table): each is recorded as a follow-up with its reach; none feeds an access decision in production.

## 4. Consumers (by enumeration; section 11 shows the commands)

| # | Changed symbol or value | Consumer | Why it is affected / what happens |
|---|---|---|---|
| 1 | `YeomanAgent.department` (removed) | `tests/test_yeoman_agent.py:121` | pins `"Bridge"`; edited (P-TYE-1) |
| 2 | same | the ten readers of section 1 | five changed here; five unchanged (section 1) |
| 3 | `_register_workforce_resources` signature | `runtime.py:3405` (handed to startup); `startup/communication.py:450` (moved); `tests/test_bf331_workforce_resource_registration.py:79`, `:94`, `:105` (store positional or none: compatible; its `_FakeAgent.department` is now unread, assertions are on ids and calendars only); `tests/test_ad1187_agent_work_pull.py:1410` (the real method through `init_communication`; now called with the real ontology, its scout registers `science` instead of `untrusted-agent-department`; no assertion reads a registered resource of that harness: its `get_resource` calls at `:502`, `:614`, `:640` use the `runtime` stand-in, which registers `_resource()` directly) | compatible |
| 4 | `_build_resource_characteristics(agent, dept="")` | `runtime.py:4475` (passes `dept`); `runtime.py:4547` (the pull authority: default "", keeps only the agent type and trust, adds the identity's department); `tests/test_ad1187_agent_work_pull.py:620-628` expects `[scout, trust, science]` from the authority: unchanged; `:616`, `:629`, `:640` check `characteristics[-1]` is trust: the department entry stays before trust | compatible |
| 5 | registered department and characteristics (values) | `WorkItemStore.snapshot` (`workforce.py:12000`) -> HXI `useStore.ts:3500` -> `WorkBoard.tsx:307`, `:363`, `:385`, `:401`, `ProfileWorkTab.tsx:48`; `list_resources` (`workforce.py:11853`) <- `routers/workforce.py:976`; `_resolve_pull_resource` (`workforce.py:10948-10981`) replaces both whenever the authority is wired | display and filter only in production |
| 6 | registration order in `init_communication` | `tests/test_ad1187_agent_work_pull.py` `_communication_runtime` (`:1376-1423`, used at `:1430`, `:1474`, `:1489`, `:1549`, `:2224`, `:2903`); `tests/test_bf1017_alert_persistence.py:541-559` (workforce disabled: the registration is not called, before or after); `tests/fixtures/ad1346_store_family_census.py:191` keys `init_communication._ward_room_emit` (no new nested function); `tests/test_ad616_router_hot_path.py:51` reads the file for `Semaphore`/`_bounded_route` (untouched) | compatible |
| 7 | `reader_department` of the three reads (access-control input) | `RecordsStore.read_entry` (`records_store.py:1514-1555`), `RecordsStore.search` -> `record_is_readable` (`:153-225`) | section 0 |
| 8 | same, test drivers of `_build_self_monitoring_context` | `tests/test_self_monitoring.py:419-441` (asserts the search's `reader_department`; edited P-TSM-1); `tests/test_bf949_notebook_reader_identity.py:76-91` helper (edited P-T949-1; its callers `:122`, `:145`, `:162`, `:225`, and `tests/test_bf952_records_keyword_search.py:231` by import); `tests/test_bf950_oracle_result_age.py:89-106` helper (edited P-T950-1; callers `:342`, `:364`, `:387`, `:418`, `:457`, `:484`, `:515`, `:538`, and `tests/test_bf1015_s2_cut_notices.py:377`, `:407`, `:445`, `:470` by import); `tests/test_ad550_notebook_dedup.py:443-557` (`MagicMock` runtime: `get_agent_department` answers a mock, read as no department, so the pull no longer runs; its assertions are on the index only); `tests/test_graduated_zones.py`, `tests/test_counselor_therapeutic.py`, `tests/test_bf925_silent_guards.py`, `tests/test_ad630_leadership_feedback.py` (no search or department assertion; `test_ad635f_clinical_proactive_context.py:54` replaces the method); `tests/test_bf1020_s1_cut_notices.py:305-314` (records store `None`) | edited or unchanged as stated |
| 9 | `notebook_content` (now produced for all crew) | `cognitive_agent.py:9887-9889`, `:11835` (renderers) | more prompt content (D4) |
| 10 | `read_skill_standing` (new callers) | `tests/test_bf1062_s4_department_and_rank_for_the_skill_loaders.py:174-197`, `:444-447` (direct calls; no caller census exists) | unchanged |
| 11 | text and line references | comments naming `proactive.py:` / `runtime.py:` lines (`test_ad1229_message_receipts.py:234`, `test_bf1020_s2_whole_post_lookup.py:607`, `test_bf976_withdrawal_ledger.py:161`, `test_combo_c_ad573c_note.py:14`, `test_cognitive_skill_596b.py:168`, `test_bf1062_s3...py:84`, `test_bf103...py:193`, `test_bf830...py:4`, `test_bf924...py:430`, `test_ad825...py:23`, `test_bf1013_s2...py:223`, `test_ad572e...py:143`) | comment-only; they drift by 1 to 3 lines; not edited |

No `?raw`, `getsource` or AST scan in `tests/` reads any changed line (section 11, A10). `tests/test_bf949_notebook_reader_identity.py:38-43` registers the `RecordsStore.search` callers by file and enclosing function: `proactive.py` / `_build_self_monitoring_context` stays.

## 5. Tests

New file, `tests/test_bf1076_readers_take_the_ontology_department.py` (6 functions, 12 cases). Real services: the shipped ontology copied under `tmp_path` (the pattern of `tests/test_ad1347_s3_execution.py:154-158`), a real `RecordsStore` on `tmp_path` (`tests/test_bf949_notebook_reader_identity.py:48-51`), the real `_build_self_monitoring_context` with BF-949's runtime shape, the real `_register_workforce_resources` over a real `WorkItemStore`, and the real `init_communication` with `test_ad1187`'s config. No stand-in agent has a `department` attribute.

| Test | Premise (checked by reading) | Base (red-first) | Head |
|---|---|---|---|
| T1 `test_each_crew_member_is_registered_with_the_ontology_department` | the ontology answers the 16-row table and nothing for `infrastructure_probe`; `register_resource`, `get_resource`, `list_resources` and `snapshot` need no `start()` (`workforce.py:2806-2819`, `:11830-11856`, `:11997-12003`) | red: `TypeError: ... got an unexpected keyword argument 'ontology'` | every crew resource carries its department and `[type, department, trust]`; the outsider "" and `[type, trust]`; snapshot table; `list_resources(department="bridge")` = architect, counselor, yeoman; `"Bridge"` finds none |
| T2 `test_without_an_ontology_answer_no_resource_has_a_department` [no-ontology, ontology-raises] | `read_skill_standing` degrades a raise to `None` (`skill_catalog.py:279-286`); the stand-in runtime has no `ontology` attribute, so a fallback to `self.ontology` raises | no-ontology green; ontology-raises red (`TypeError` as T1) | both: "" and `[type, trust]` for all 17 |
| T3 `test_startup_registers_the_resources_with_the_ontology_it_built` | `init_communication` with workforce on and ward room, persistent tasks, assignments, journal, edges, skill requests off runs as in `test_ad1187_agent_work_pull.py:1380-1413`; it builds the ontology from the repo's `config/ontology` with `data_dir` under `tmp_path` (`communication.py:838-844`) | red: `calls == [(store, None, None)]` | `[(comm.work_item_store, comm.ontology, "bridge")]`: one call, after the ontology exists, handed it |
| T4 `test_every_notebook_read_names_the_ontology_department` | trust 0.75 opens the notebook tier (BF-949's harness); a recording wrapper passes every call through to the real store | red: calls `[read_entry "", read_entry ""]` (no search) | `[read_entry engineering, search engineering engineering, read_entry engineering]`; read-back topic `warp-coil` |
| T5 `test_a_queued_read_admits_what_the_department_rule_admits` [own-note, colleague-department-note, department-note-without-a-department, other-department-note, colleague-private-note] | `write_entry` writes any author into any path (`records_store.py:751-866`, no author check); a department note with `department=""` carries no department key (`:862-863`); `read_entry` with "" is the base's call | colleague-department-note red (`False is True`); department-note-without-a-department red (`True is False`); three green | the queued read shows exactly what the department rule admits for LaForge (`engineering`); a refused note's marker appears nowhere in the context |
| T6 `test_without_an_ontology_department_the_reads_name_none` [no-ontology, ontology-raises] | as T2 | green (base passes "" too) | `[read_entry "", read_entry ""]`, no search, the queued read still shows the own note |

**Red-first:** new file 6 red / 6 green. Edited existing tests, run on the base `src` with their edits: `test_yeoman_agent.py::TestRegistration::test_class_shape_matches_spec` red (`hasattr` is true); `test_self_monitoring.py::...::test_notebook_semantic_pull` red (search called with `'science'`, the stand-in's attribute); `test_bf949...`: 5 red of the 6 cases that call the helper (`KeyError: 'notebook_content'`: the helper's agent no longer has the attribute, so the base runs no pull; `own-note-lacks-the-word` green); `test_bf950...`: 10 red of the 21 cases that call the helper (the eight no-pending cases that read `notebook_content`: `...date_and_revision[semantic-pull]`, `...one_hand_edited_entry` x3, `...index_topic_that_is_not_text` x4, `...two_files...`, `...failed_index...`); unedited importers: `test_bf1015_s2...::test_the_self_monitoring_pull_names_the_read_that_shows_more` x3 and `test_bf952...::test_the_notebook_pull_finds_a_note_whose_department_is_only_in_its_frontmatter` red. Total 21 red in existing files at base; all green at head.

**What this proves:** the per-type table through the real registration and ontology; that startup hands the registration the ontology it built (real `init_communication`); that all three notebook reads pass the ontology's department (recorded on a real store); the old and new visibility for a crew member other than the Yeoman through the real loop and store, including the one widening and the one narrowing; the "" fallback with no second source.
**What it does not prove:** the HXI rendering (WorkBoard is not run); a full runtime boot (only `init_communication`); the vessel's count of notes whose visibility changes (probe 7); prompt quality with the read-back present for all crew.

## 6. Implementation

Each SEARCH occurs exactly once in its base file. All edited files are `i/lf w/crlf`: keep LF. The new test file is LF.

### Section 1: `src/probos/cognitive/yeoman.py`

**P-YEO-1** (`:133-136`, the class attribute)

SEARCH:
```python
    agent_type = "yeoman"
    tier = "domain"
    department = "Bridge"  # ontology is the source of truth; this is documentation
    callsign = "Yeo"
```

REPLACE:
```python
    agent_type = "yeoman"
    tier = "domain"
    callsign = "Yeo"
```

### Section 2: `src/probos/runtime.py`

**P-RT-1** (`:76-78`, module import; outside the class)

SEARCH:
```python
from probos.cognitive.counselor import CounselorAgent
from probos.cognitive.self_similarity_history import SelfSimilarityHistory
from probos.cognitive.yeoman import YeomanAgent
```

REPLACE:
```python
from probos.cognitive.counselor import CounselorAgent
from probos.cognitive.self_similarity_history import SelfSimilarityHistory
from probos.cognitive.skill_catalog import read_skill_standing  # BF-1076 (#2143 J7)
from probos.cognitive.yeoman import YeomanAgent
```

**P-RT-2** (`:4452-4454`, the signature)

SEARCH:
```python
    async def _register_workforce_resources(
        self, work_item_store: Any | None = None
    ) -> None:
```

REPLACE:
```python
    async def _register_workforce_resources(
        self, work_item_store: Any | None = None, ontology: Any | None = None,
    ) -> None:
```

**P-RT-3** (`:4467-4475`, the loop)

SEARCH:
```python
        for agent in self.registry.all():
            resource = BookableResource(
                resource_id=getattr(agent, 'agent_uuid', '') or agent.id,
                resource_type="crew" if hasattr(agent, 'personality') else "infrastructure",
                agent_type=agent.agent_type,
                callsign=getattr(agent, 'callsign', agent.agent_type),
                capacity=self.config.workforce.default_capacity,
                department=getattr(agent, 'department', ''),
                characteristics=self._build_resource_characteristics(agent),
```

REPLACE:
```python
        for agent in self.registry.all():
            dept = read_skill_standing(  # BF-1076 (#2143 J7): the passed ontology's department; "" if it names none
                ontology=ontology, trust_network=None, agent_type=agent.agent_type, agent_id=agent.id)[0] or ""
            resource = BookableResource(
                resource_id=getattr(agent, 'agent_uuid', '') or agent.id,
                resource_type="crew" if hasattr(agent, 'personality') else "infrastructure",
                agent_type=agent.agent_type,
                callsign=getattr(agent, 'callsign', agent.agent_type),
                capacity=self.config.workforce.default_capacity,
                department=dept,
                characteristics=self._build_resource_characteristics(agent, dept),
```

**P-RT-4** (`:4486-4491`, the characteristics)

SEARCH:
```python
    def _build_resource_characteristics(self, agent: Any) -> list[dict[str, Any]]:
        """Build characteristics list from agent capabilities and trust."""
        characteristics: list[dict[str, Any]] = []
        characteristics.append({"skill": agent.agent_type, "proficiency": 1.0})
        dept = getattr(agent, 'department', '')
        if dept:
```

REPLACE:
```python
    def _build_resource_characteristics(self, agent: Any, dept: str = "") -> list[dict[str, Any]]:
        """Build characteristics list from agent capabilities, ``dept`` (BF-1076: the caller's ontology read) and trust."""
        characteristics: list[dict[str, Any]] = [{"skill": agent.agent_type, "proficiency": 1.0}]
        if dept:
```

### Section 3: `src/probos/startup/communication.py`

**P-COM-1** (`:449-451`, the early call goes)

SEARCH:
```python
        await work_item_store.start()
        await register_workforce_resources_fn(work_item_store)
        logger.info("workforce-scheduling-engine started")
```

REPLACE:
```python
        await work_item_store.start()
        logger.info("workforce-scheduling-engine started")
```

**P-COM-2** (`:846-848`, the call after the ontology; function level, four spaces)

SEARCH:
```python
        for agent in registry.all():
            ontology.wire_agent(agent.agent_type, agent.id)
        logger.info("ontology initialized")
```

REPLACE:
```python
        for agent in registry.all():
            ontology.wire_agent(agent.agent_type, agent.id)
        logger.info("ontology initialized")
    if work_item_store is not None:  # BF-1076 (#2143 J7): registered once the ontology exists, which names each department
        await register_workforce_resources_fn(work_item_store, ontology=ontology)
```

`work_item_store` is bound at `:431` (`None` unless `config.workforce.enabled`), so the guard is the old `if config.workforce.enabled:` condition.

### Section 4: `src/probos/proactive.py`

**P-PRO-1** (`:50-51`, module import; outside the class)

SEARCH:
```python
from probos.cognitive.provenance import iso_utc, record_write_time
from probos.knowledge.records_store import CONTENT_CHARS_KEY  # BF-1015 S2 (#1904)
```

REPLACE:
```python
from probos.cognitive.provenance import iso_utc, record_write_time
from probos.cognitive.skill_catalog import read_skill_standing  # BF-1076 (#2143 J7)
from probos.knowledge.records_store import CONTENT_CHARS_KEY  # BF-1015 S2 (#1904)
```

**P-PRO-2** (`:2894-2897`, read once)

SEARCH:
```python
        if tier["notebooks"]:
            # BF-950 Amendment 1: bound before the listing, so the read-back below
            # still runs when the index or repetition enrichment raises.
            entries: list[dict] = []
```

REPLACE:
```python
        if tier["notebooks"]:
            # BF-950 Amendment 1: bound before the listing, so the read-back below
            # still runs when the index or repetition enrichment raises.
            entries: list[dict] = []
            reader_dept = read_skill_standing(  # BF-1076 (#2143 J7): the ontology's department, read once; "" if none
                ontology=getattr(rt, "ontology", None), trust_network=None, agent_type=agent.agent_type, agent_id=agent.id)[0] or ""
```

**P-PRO-3** (`:2949-2953`, the index preview)

SEARCH:
```python
                                entry_data = await rt._records_store.read_entry(
                                    e["path"],
                                    reader_id=callsign,
                                    reader_department=getattr(agent, 'department', ''),
                                )
```

REPLACE:
```python
                                entry_data = await rt._records_store.read_entry(
                                    e["path"],
                                    reader_id=callsign,
                                    reader_department=reader_dept,
                                )
```

**P-PRO-4** (`:3005-3011`, the read-back pull)

SEARCH:
```python
                dept = getattr(agent, 'department', '')
                if dept and entries:
                    search_results = await rt._records_store.search(
                        dept,
                        scope="ship",
                        reader_id=callsign,
                        reader_department=dept,
```

REPLACE:
```python
                if reader_dept and entries:
                    search_results = await rt._records_store.search(
                        reader_dept,
                        scope="ship",
                        reader_id=callsign,
                        reader_department=reader_dept,
```

**P-PRO-5** (`:3034-3038`, the queued read)

SEARCH:
```python
                            f"notebooks/{callsign}/{topic_slug}.md",
                            reader_id=callsign,
                            reader_department=getattr(agent, 'department', ''),
```

REPLACE:
```python
                            f"notebooks/{callsign}/{topic_slug}.md",
                            reader_id=callsign,
                            reader_department=reader_dept,
```

### Section 5: `tests/test_yeoman_agent.py`

**P-TYE-1** (`:120-122`)

SEARCH:
```python
        assert YeomanAgent.tier == "domain"
        assert YeomanAgent.department == "Bridge"
        assert YeomanAgent.handler_latency_class == HandlerLatencyClass.COGNITIVE
```

REPLACE:
```python
        assert YeomanAgent.tier == "domain"
        assert not hasattr(YeomanAgent, "department")  # BF-1076: the ontology names it (bridge)
        assert YeomanAgent.handler_latency_class == HandlerLatencyClass.COGNITIVE
```

### Section 6: `tests/test_self_monitoring.py`

**P-TSM-1** (`:430-432`, `test_notebook_semantic_pull`; its assertion at `:438-441` stays: `"medical"` now comes from the ontology)

SEARCH:
```python
        rt = _make_runtime(ward_room=ward_room, records_store=records, trust_score=0.75)
        loop = _make_loop()
        agent = _make_agent(rank=Rank.COMMANDER, department="medical")
```

REPLACE:
```python
        rt = _make_runtime(ward_room=ward_room, records_store=records, trust_score=0.75)
        # BF-1076: the department is the ontology's; the stand-in's attribute (no agent class has one) is not read.
        rt.ontology = SimpleNamespace(get_agent_department=lambda agent_type: "medical")
        loop = _make_loop()
        agent = _make_agent(rank=Rank.COMMANDER, department="science")
```

### Section 7: `tests/test_bf949_notebook_reader_identity.py`

**P-T949-1** (`:78-89`, the `_self_monitoring` helper; `_FakeOntology` is imported at `:29`)

SEARCH:
```python
    agent = SimpleNamespace(
        id=f"id-{callsign}", agent_type="engineering_agent", callsign=callsign,
        rank=Rank.COMMANDER, department="engineering", sovereign_id=f"id-{callsign}",
    )
    trust = MagicMock()
    trust.get_score = MagicMock(return_value=0.75)
    ward_room = MagicMock()
    ward_room.get_posts_by_author = AsyncMock(return_value=[])
    runtime = SimpleNamespace(
        ward_room=ward_room, episodic_memory=None, _records_store=store, trust_network=trust,
        _lifecycle_state="warm_boot", _start_time_wall=time.time() - 7200,
    )
```

REPLACE:
```python
    agent = SimpleNamespace(
        id=f"id-{callsign}", agent_type="engineering_agent", callsign=callsign,
        rank=Rank.COMMANDER, sovereign_id=f"id-{callsign}",
    )
    trust = MagicMock()
    trust.get_score = MagicMock(return_value=0.75)
    ward_room = MagicMock()
    ward_room.get_posts_by_author = AsyncMock(return_value=[])
    runtime = SimpleNamespace(
        ward_room=ward_room, episodic_memory=None, _records_store=store, trust_network=trust,
        _lifecycle_state="warm_boot", _start_time_wall=time.time() - 7200,
        ontology=_FakeOntology({"engineering_agent": "engineering"}),  # BF-1076: the reader's department
    )
```

### Section 8: `tests/test_bf950_oracle_result_age.py`

**P-T950-1** (`:91-102`, the `_self_monitoring` helper; `SimpleNamespace` is imported at `:18`)

SEARCH:
```python
    agent = SimpleNamespace(
        id=f"id-{callsign}", agent_type="engineering_agent", callsign=callsign,
        rank=Rank.COMMANDER, department="engineering", sovereign_id=f"id-{callsign}",
    )
    trust = MagicMock()
    trust.get_score = MagicMock(return_value=0.75)
    ward_room = MagicMock()
    ward_room.get_posts_by_author = AsyncMock(return_value=[])
    runtime = SimpleNamespace(
        ward_room=ward_room, episodic_memory=None, _records_store=store, trust_network=trust,
        _lifecycle_state="warm_boot", _start_time_wall=time.time() - 7200,
    )
```

REPLACE:
```python
    agent = SimpleNamespace(
        id=f"id-{callsign}", agent_type="engineering_agent", callsign=callsign,
        rank=Rank.COMMANDER, sovereign_id=f"id-{callsign}",
    )
    trust = MagicMock()
    trust.get_score = MagicMock(return_value=0.75)
    ward_room = MagicMock()
    ward_room.get_posts_by_author = AsyncMock(return_value=[])
    runtime = SimpleNamespace(
        ward_room=ward_room, episodic_memory=None, _records_store=store, trust_network=trust,
        _lifecycle_state="warm_boot", _start_time_wall=time.time() - 7200,
        ontology=SimpleNamespace(get_agent_department=lambda agent_type: "engineering"),  # BF-1076: the reader's department
    )
```

### Section 9: `tests/test_bf1076_readers_take_the_ontology_department.py` (new file, full)

```python
"""BF-1076 (#2143 J7): the workforce resources and the notebook reads take an agent's department from the ontology.

The Yeoman was the only agent class with a ``department`` attribute (``"Bridge"``), and both readers took the
attribute, so every other crew member registered with no department and read its own notebook as a reader of no
department. Real services throughout: the shipped ontology (``config/ontology`` copied under ``tmp_path``, so its
first boot writes there), a real ``RecordsStore`` on ``tmp_path``, the real
``ProactiveCognitiveLoop._build_self_monitoring_context``, the real ``ProbOSRuntime._register_workforce_resources``
over a real ``WorkItemStore``, and the real ``init_communication``. No agent stand-in carries a ``department``
attribute, because no agent class has one after this change.
"""

from __future__ import annotations

import dataclasses
import shutil
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from probos.config import RecordsConfig, SystemConfig
from probos.crew_profile import Rank
from probos.knowledge.records_store import RecordsStore
from probos.ontology import VesselOntologyService
from probos.proactive import ProactiveCognitiveLoop
from probos.runtime import ProbOSRuntime
from probos.startup.communication import init_communication
from probos.substrate.registry import AgentRegistry
from probos.workforce import WorkItemStore

_REPO = Path(__file__).absolute().parents[1]

#: The default crew: the 16 assignments of config/ontology/organization.yaml and the department of each post.
_CREW: dict[str, str] = {
    "architect": "bridge", "counselor": "bridge", "yeoman": "bridge",
    "engineering_officer": "engineering", "builder": "engineering",
    "scout": "science", "data_analyst": "science", "systems_analyst": "science", "research_specialist": "science",
    "diagnostician": "medical", "surgeon": "medical", "pharmacist": "medical", "pathologist": "medical",
    "security_officer": "security",
    "operations_officer": "operations", "training_officer": "operations",
}
_OUTSIDER = "infrastructure_probe"  # a registry entry with no ontology assignment


async def _ontology(tmp_path: Path) -> VesselOntologyService:
    """The shipped ontology, copied so that its first boot writes its instance id under ``tmp_path``."""
    shutil.copytree(_REPO / "config" / "ontology", tmp_path / "ontology")
    (tmp_path / "ontology-data").mkdir()
    service = VesselOntologyService(tmp_path / "ontology", data_dir=tmp_path / "ontology-data")
    await service.initialize()
    return service


class _RaisingOntology:
    def get_agent_department(self, agent_type: str) -> str:
        raise RuntimeError("ontology unavailable")


# -- The workforce resources ----------------------------------------------------------------------------------


class _Agent:
    """A registry entry as ``_register_workforce_resources`` reads it. No ``department`` attribute."""

    def __init__(self, agent_type: str, *, crew: bool = True) -> None:
        self.id = f"{agent_type}-1"
        self.agent_uuid = self.id
        self.agent_type = agent_type
        self.callsign = agent_type.title()
        if crew:
            self.personality = object()


class _Registry:
    def __init__(self, agents: list[_Agent]) -> None:
        self._agents = agents

    def all(self) -> list[_Agent]:
        return list(self._agents)


class _Trust:
    def get_score(self, agent_id: str) -> float:
        return 0.5


def _runtime(agents: list[_Agent]) -> ProbOSRuntime:
    """Only the inputs of the registration, as tests/test_bf331_workforce_resource_registration.py builds them."""
    runtime = object.__new__(ProbOSRuntime)
    runtime.work_item_store = None
    runtime.registry = _Registry(agents)
    runtime.config = SimpleNamespace(workforce=SimpleNamespace(default_capacity=1))
    runtime.trust_network = _Trust()
    return runtime


def _crew_and_outsider() -> list[_Agent]:
    return [_Agent(agent_type) for agent_type in _CREW] + [_Agent(_OUTSIDER, crew=False)]


async def test_each_crew_member_is_registered_with_the_ontology_department(tmp_path: Path) -> None:
    """The per-type table of the contract: each resource and its department skill carry the ontology's id."""
    ontology = await _ontology(tmp_path)
    assert {agent_type: ontology.get_agent_department(agent_type) for agent_type in _CREW} == _CREW  # premise
    assert ontology.get_agent_department(_OUTSIDER) is None  # premise
    store = WorkItemStore(db_path=":memory:", tick_interval=1000)

    await _runtime(_crew_and_outsider())._register_workforce_resources(store, ontology=ontology)

    for agent_type, department in _CREW.items():
        resource = store.get_resource(f"{agent_type}-1")
        assert resource.department == department, agent_type
        assert resource.characteristics == [
            {"skill": agent_type, "proficiency": 1.0},
            {"skill": department, "proficiency": 1.0},
            {"skill": "trust", "proficiency": 0.5},
        ], agent_type
    outsider = store.get_resource(f"{_OUTSIDER}-1")
    assert outsider.department == ""
    assert outsider.characteristics == [
        {"skill": _OUTSIDER, "proficiency": 1.0}, {"skill": "trust", "proficiency": 0.5},
    ]
    # The workforce view: the snapshot the HXI reads, and the department filter of GET /api/workforce/resources.
    shown = {row["agent_type"]: row["department"] for row in store.snapshot()["resources"]}
    assert shown == {**_CREW, _OUTSIDER: ""}
    bridge = sorted(resource.agent_type for resource in store.list_resources(department="bridge"))
    assert bridge == ["architect", "counselor", "yeoman"]
    assert store.list_resources(department="Bridge") == []


@pytest.mark.parametrize("ontology", [None, _RaisingOntology()], ids=["no-ontology", "ontology-raises"])
async def test_without_an_ontology_answer_no_resource_has_a_department(ontology: Any) -> None:
    """D1: "" for every agent; the stand-in runtime has no ``ontology`` attribute, so no second source is read."""
    store = WorkItemStore(db_path=":memory:", tick_interval=1000)
    runtime = _runtime(_crew_and_outsider())
    if ontology is None:
        await runtime._register_workforce_resources(store)
    else:
        await runtime._register_workforce_resources(store, ontology=ontology)
    for agent in _crew_and_outsider():
        resource = store.get_resource(agent.id)
        assert resource.department == "", agent.agent_type
        assert [entry["skill"] for entry in resource.characteristics] == [agent.agent_type, "trust"], agent.agent_type


async def test_startup_registers_the_resources_with_the_ontology_it_built(tmp_path: Path) -> None:
    """The real init_communication: one registration, after the ontology exists, handed that ontology."""
    config = SystemConfig()
    config.workforce.enabled = True
    config.workforce.tick_interval_seconds = 1000
    for section in (
        "persistent_tasks", "ward_room", "assignments", "cognitive_journal", "knowledge_edges", "skill_requests",
    ):
        getattr(config, section).enabled = False
    calls: list[tuple[Any, Any, str | None]] = []

    async def register(store: Any, ontology: Any = None) -> None:
        answer = ontology.get_agent_department("yeoman") if ontology is not None else None
        calls.append((store, ontology, answer))

    async def unused(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("unrelated startup activity must stay disabled")

    comm = await init_communication(
        config=config, data_dir=tmp_path, checkpoint_dir=tmp_path / "checkpoints",
        registry=AgentRegistry(), identity_registry=None, episodic_memory=None, hebbian_router=None,
        emit_event_fn=lambda *args, **kwargs: None, process_natural_language_fn=unused,
        register_workforce_resources_fn=register, journal_prune_loop_fn=unused,
        event_log_reader=None, event_log_audit_sink=None,
    )
    try:
        assert comm.work_item_store is not None and comm.ontology is not None  # premise: both were built
        assert calls == [(comm.work_item_store, comm.ontology, "bridge")]
    finally:
        for item in reversed(dataclasses.fields(comm)):
            stop = getattr(getattr(comm, item.name), "stop", None)
            if callable(stop):
                await stop()


# -- The notebook reads (the access-control input) -------------------------------------------------------------


class _Recording:
    """The real store; each read and search records the reader department it was given."""

    def __init__(self, store: RecordsStore) -> None:
        self._store = store
        self.calls: list[tuple[str, str, str]] = []

    async def list_entries(self, *args: Any, **kwargs: Any) -> list[dict]:
        return await self._store.list_entries(*args, **kwargs)

    async def read_entry(self, path: str, reader_id: str, reader_department: str = "") -> Any:
        self.calls.append(("read_entry", path, reader_department))
        return await self._store.read_entry(path, reader_id, reader_department)

    async def search(self, query: str, scope: str = "ship", **kwargs: Any) -> list[dict]:
        self.calls.append(("search", query, kwargs.get("reader_department", "")))
        return await self._store.search(query, scope, **kwargs)


async def _store(tmp_path: Path) -> RecordsStore:
    store = RecordsStore(RecordsConfig(repo_path=str(tmp_path / "ship-records"), auto_commit=False))
    await store.initialize()
    return store


async def _self_monitoring(records: Any, ontology: Any, *, pending: str | None = None) -> dict[str, Any]:
    """LaForge's self-monitoring context at trust 0.75 (the notebook tier), in BF-949's runtime shape."""
    agent = SimpleNamespace(
        id="id-LaForge", agent_type="engineering_officer", callsign="LaForge", rank=Rank.COMMANDER,
        sovereign_id="id-LaForge",
    )
    trust = MagicMock()
    trust.get_score = MagicMock(return_value=0.75)
    ward_room = MagicMock()
    ward_room.get_posts_by_author = AsyncMock(return_value=[])
    runtime = SimpleNamespace(
        ward_room=ward_room, episodic_memory=None, _records_store=records, trust_network=trust, ontology=ontology,
        _lifecycle_state="warm_boot", _start_time_wall=time.time() - 7200,
    )
    loop = ProactiveCognitiveLoop(interval=120.0, cooldown=300.0)
    if pending is not None:
        loop._pending_notebook_reads[agent.id] = pending
    return await loop._build_self_monitoring_context(agent, "LaForge", runtime)


_OWN = "notebooks/LaForge/warp-coil.md"


async def test_every_notebook_read_names_the_ontology_department(tmp_path: Path) -> None:
    """The index preview, the read-back pull and the queued read all pass LaForge's department, engineering."""
    ontology = await _ontology(tmp_path)
    store = await _store(tmp_path)
    await store.write_notebook("LaForge", "warp-coil", "engineering notes on the warp coil", department="engineering")
    records = _Recording(store)

    result = await _self_monitoring(records, ontology, pending="warp-coil")

    assert records.calls == [
        ("read_entry", _OWN, "engineering"),  # the index preview
        ("search", "engineering", "engineering"),  # the read-back pull, which ran only for the Yeoman before
        ("read_entry", _OWN, "engineering"),  # the queued [READ_NOTEBOOK] read
    ]
    assert result["notebook_content"]["topic"] == "warp-coil"


#: name: (author, classification, department); every note sits in LaForge's own notebook directory.
_NOTES: dict[str, tuple[str, str, str]] = {
    "own-log": ("LaForge", "private", "engineering"),
    "handover": ("Barclay", "department", "engineering"),
    "loose-note": ("Barclay", "department", ""),
    "sickbay-note": ("Bones", "department", "medical"),
    "barclay-private": ("Barclay", "private", "engineering"),
}


@pytest.mark.parametrize(("topic", "before", "after"), [
    pytest.param("own-log", True, True, id="own-note"),
    pytest.param("handover", False, True, id="colleague-department-note"),
    pytest.param("loose-note", True, False, id="department-note-without-a-department"),
    pytest.param("sickbay-note", False, False, id="other-department-note"),
    pytest.param("barclay-private", False, False, id="colleague-private-note"),
])
async def test_a_queued_read_admits_what_the_department_rule_admits(
    tmp_path: Path, topic: str, before: bool, after: bool,
) -> None:
    """What LaForge's queued read returned with the department "" (before) and returns with the ontology's (after)."""
    ontology = await _ontology(tmp_path)
    store = await _store(tmp_path)
    for name, (author, classification, department) in _NOTES.items():
        await store.write_entry(
            author=author, path=f"notebooks/LaForge/{name}.md", content=f"engineering {name.upper()}-MARK",
            message=f"test note {name}", classification=classification, department=department, topic=name,
        )
    path = f"notebooks/LaForge/{topic}.md"
    marker = f"{topic.upper()}-MARK"
    # Before: the base passed LaForge's department as "" (no attribute), so this is what its read returned.
    assert (await store.read_entry(path, reader_id="LaForge", reader_department="") is not None) is before

    result = await _self_monitoring(store, ontology, pending=topic)

    shown = result.get("notebook_content") or {}
    assert (shown.get("topic") == topic and marker in shown.get("snippet", "")) is after
    if not after:
        assert marker not in repr(result)  # neither the queued read nor the pull showed it


@pytest.mark.parametrize("ontology", [None, _RaisingOntology()], ids=["no-ontology", "ontology-raises"])
async def test_without_an_ontology_department_the_reads_name_none(tmp_path: Path, ontology: Any) -> None:
    """D1: "" as every reader but the Yeoman had; no pull, and the own note is still read."""
    store = await _store(tmp_path)
    await store.write_notebook("LaForge", "warp-coil", "engineering notes on the warp coil", department="engineering")
    records = _Recording(store)

    result = await _self_monitoring(records, ontology, pending="warp-coil")

    assert records.calls == [("read_entry", _OWN, ""), ("read_entry", _OWN, "")]
    assert result["notebook_content"]["topic"] == "warp-coil"
```

## 7. Mutation table (to execute; not run)

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1 | P-RT-3: `dept = getattr(agent, "department", "")` | T1 (every crew department "") |
| M2 | P-RT-3: `ontology=None` in the call (parameter ignored) | T1 |
| M3 | P-RT-3: `self._build_resource_characteristics(agent)` (dept not passed) | T1 (characteristics lack the department) |
| M4 | P-RT-4: the department entry appended after trust | T1 (list order) |
| M5 | P-RT-3: `[1]` for `[0]` (the rank half; `None` with no trust network) | T1 |
| M6 | P-RT-3: `or "unassigned"` for `or ""` | T1 (outsider), T2 x2 |
| M7 | P-RT-3: `ontology=ontology or self.ontology` | T2[no-ontology] (`AttributeError`: the stand-in runtime has no `ontology`) |
| M8 | P-COM-1 and P-COM-2 reverted (the call stays before the ontology) | T3 (`(store, None, None)`) |
| M9 | P-COM-2: `ontology=None` | T3 |
| M10 | P-COM-1 not applied (two calls) | T3 (two entries) |
| M11 | P-PRO-3: back to `getattr(agent, 'department', '')` | T4 (first call `""`) |
| M12 | P-PRO-4: back to the attribute | T4 (no search), `test_self_monitoring.py::test_notebook_semantic_pull`, the BF-949 and BF-950 pull tests |
| M13 | P-PRO-5: back to the attribute | T4 (third call `""`), T5[department-note-without-a-department] (T5[colleague-department-note] passes under this mutant: the read-back pull admits that note into `notebook_content` by itself; Revision 1) |
| M14 | P-PRO-2: `... or get_department(agent.agent_type)` (static map fallback) | T6 x2 (`engineering` for `engineering_officer`) |
| M15 | P-PRO-2: `getattr(agent, "department", "") or read_skill_standing(...)[0] or ""` | `test_self_monitoring.py::test_notebook_semantic_pull` (search with `science`) |
| M16 | P-YEO-1 not applied | `test_yeoman_agent.py::TestRegistration::test_class_shape_matches_spec` |

**Equivalent (not counted):** `trust_network=self.trust_network` / `rt.trust_network` in either call (the rank half is discarded); reading the department per record instead of once (same value). **Totals:** 16 to kill; killers are predictions from the code read. One campaign of record on the overlay of section 6 against base `c8139984a25d`, recording the sha256 of `yeoman.py`, `runtime.py`, `startup/communication.py`, `proactive.py`, the new test file and the four edited tests; rerun only the mutants whose file differs. Test set: the new file, `tests/test_yeoman_agent.py`, `tests/test_self_monitoring.py`, `tests/test_bf949_notebook_reader_identity.py`, `tests/test_bf950_oracle_result_age.py`.

## 8. What This Does NOT Change

- The records rule itself (`record_is_readable`, `read_entry`, the semantic index filter), the scope, the reader id, the Captain's access, the directory confinement (BF-949).
- The work pull authority (`resolve_workforce_pull_resource`, `_resolve_pull_resource`), eligibility, requirements, publication visibility, claims and assignment.
- The five other attribute readers (section 1; F1-F3); the proactive context's other department reads, which already take the ontology then the static map (`proactive.py:1565-1572`, `:1824-1831`, `:2348`, `:3100`, `:3166`; J2/J3 territory).
- The static department map (`standing_orders._AGENT_DEPARTMENTS`; BF-1075).
- Notebook writes (they already stamp the ontology's department, `proactive.py:3342-3346`, `:4490-4499`).
- No event type, config field, store schema, HTTP shape or HXI file changes.

## 9. Acceptance Criteria

1. Section 6 applies to base `c8139984a25d`: every SEARCH once. After the build `git status` shows only the nine files of section 6 (plus this prompt and the trackers in their own commits). Stage by explicit path.
2. Red-first: the new file on the base `src`: 12 cases, 6 red (T1, T2[ontology-raises], T3, T4, T5[colleague-department-note], T5[department-note-without-a-department]) at the failures of section 5, 6 green. The edited existing tests on the base `src`: 21 red as listed in section 5.
3. The focused command passes at `-n 0`.
4. The campaign kills M1-M16.
5. `uvx ruff check` over the nine files is clean.
6. `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` report nothing new. Spans (line numbers, `end_lineno - lineno + 1`; direct methods by `^    (async )?def `, not an AST run): `ProbOSRuntime` `runtime.py:468-7298` = 6831 lines / 117 methods (122 four-space defs in the file less 5 before `:468`) -> 6831 / 117 at the head (P-RT-2 +0, P-RT-3 +2, P-RT-4 -2; the import is module level); baselined at `docs/development/architecture-baseline.yaml:879-882` with `lines`, `methods`. `ProactiveCognitiveLoop` `proactive.py:749-5344` = 4596 / 66 -> 4597 / 66 (P-PRO-2 +2, P-PRO-4 -1); baselined at `:870-873`. `YeomanAgent` `yeoman.py:130-524` = 395 / 11 -> 394 / 11 (no trigger either way). No class gains a trigger; no layer import is added (`probos.runtime` and `probos.proactive` are core modules outside the layer map, `architecture-baseline.yaml:12-17`).
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Focused command:**

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1076_readers_take_the_ontology_department.py tests/test_yeoman_agent.py tests/test_self_monitoring.py tests/test_bf949_notebook_reader_identity.py tests/test_bf950_oracle_result_age.py tests/test_bf1015_s2_cut_notices.py tests/test_bf952_records_keyword_search.py tests/test_bf331_workforce_resource_registration.py tests/test_ad1187_agent_work_pull.py tests/test_bf1017_alert_persistence.py tests/test_ad550_notebook_dedup.py tests/test_graduated_zones.py tests/test_counselor_therapeutic.py tests/test_bf925_silent_guards.py tests/test_ad630_leadership_feedback.py tests/test_ad635f_clinical_proactive_context.py tests/test_bf1020_s1_cut_notices.py tests/test_bf1062_s4_department_and_rank_for_the_skill_loaders.py tests/test_proactive.py -q -n 0
```

Expected: 12 cases in the new file, all green; every other file at its base count, all green.

## 10. Verified Against Codebase (2026-12-15, `c8139984a25d`)

Grep tool (shown as `grep -n`), Read tool and Bash:

```
git rev-parse HEAD                                   c8139984a25dccb39f8fa8419489f0f555e19a85
git ls-files --eol (the eight edited files)          i/lf w/crlf
wc -l proactive.py runtime.py yeoman.py communication.py test_yeoman_agent.py   5344 7298 582 1016 438
gh issue view 2143 --json body (section J, J7: line 91 of the body)   gh issue view 2143 --comments (wave 3 plan, J7 decision, consumers)
Read yeoman.py:130-137, 500-542                       133 agent_type   135 department = "Bridge"   136 callsign   class ends 524
grep -cE "^    (async )?def " yeoman.py                11 (all in YeomanAgent; 542, 565 are module level)
Read runtime.py:4450-4577                             4452 _register_workforce_resources   4474 department=getattr   4486 _build_resource_characteristics
                                                      4490 dept = getattr   4498 resolve_workforce_pull_resource   4541-4546 identity   4569-4577 replace(...)
Read runtime.py:3398-3416                             3405 register_workforce_resources_fn=   3414 pull_resource_resolver=self.resolve_workforce_pull_resource
grep -n "self\.ontology\b" runtime.py                 1264 self.ontology = None   3570 self.ontology = comm.ontology
grep -n "^    (async )?def " runtime.py (head)        269 271 291 304 317 before class 468; 122 in total
Read communication.py:363-388, 425-455, 540-562, 834-849   374 register_workforce_resources_fn   431 work_item_store = None   446 resolver   450 the call
                                                      546 "VesselOntologyService isn't created yet"   838-848 ontology built and wired
grep -n "work_item_store" communication.py            262-273 (helper), 431-450, 919, 990
Read results.py (grep)                                181 work_item_store   190 ontology
Read skill_catalog.py:230-330                         255-296 read_skill_standing (department half: non-empty str else None; raise -> None)
                                                      299-330 read_runtime_skill_standing   top imports 9-22 (probos.utils only)
Read proactive.py:2745-2760, 2878-3052, 3330-3346, 3455-3500, 3605-3640, 4480-4560   2894 if tier["notebooks"]   2900-2903 list_entries(author=callsign)
                                                      2949-2953 site 1   2997-3013 site 2   3028-3050 site 3   3342-3346 write stamps ontology dept
                                                      3635 _pending_notebook_reads[agent.id]   354 _READ_NOTEBOOK_TAG_RE [\w-]+
grep -n "getattr(rt, 'ontology'" proactive.py         1567, 1826 (the same read)
grep -n "^    (async )?def |^class " proactive.py      749 ProactiveCognitiveLoop ... 5273; 66 methods from 770 to 5273; no top-level def after 749
Read records_store.py:70-226, 310-318, 750-866, 1014-1070, 1514-1556, 1721-1800   73-78 levels   177-179 rule   195-202 departure   221-224 department
                                                      315 query lowercased   862-863 department only if truthy   1053-1056 notebook author=callsign
                                                      1547-1552 read_entry department rule
Read config/ontology/records.yaml:33-42 (grep)        39-42 department: "Visible to department members", access_scope: same_department
Read config/ontology/organization.yaml:378-442        16 assignments; posts' departments at 26, 37, 55, 78, 107, 122, 134, 151, 169, 192, 214, 235, 257, 276, 291, 305, 322, 340, 356
grep -n "def get_agent_department" ontology/          departments.py:65-73 (None without assignment)   service.py:159-160
Read workforce.py:1211-1240, 10945-11037, 11495-11537, 11830-11916, 11997-12003   1222 department field   10948-10958 authority replaces
                                                      11009-11023 _pull_visible   11025-11037 requirements   11842-11856 list_resources   11891-11915 eligibility
grep -n "self\._resources\b" workforce.py             2806, 11832, 11836, 11840, 11849, 12000
grep -n "WorkItemStore(" src/probos                   communication.py:435 only
Read routers/workforce.py:960-993                     967-979 GET /resources?department=
grep ui/src for bookableResources|department           useStore.ts:3500; WorkBoard.tsx:241, 307, 363, 385, 401
Read cognitive_agent.py:6296-6309, 6472-6483, 7606-7623, 9883-9892   6302, 6477 attribute then static map; 9887 notebook_content rendered
Read finalize.py:1315-1337; communication_benchmarks.py:270-289, 325-381; qualification_tests.py:561-599, 672-696
Read crew_finalizer.py:1660-1695, 2710-2729; crew_verifier.py:1017-1042, 1540-1569, 2150-2174; agentic_dispatch.py:575-604
grep -n '"yeoman"' standing_orders.py                 74 "yeoman": "bridge"
Read sub_tasks/evaluate.py:413-442; config/system.yaml:1343-1344 (dept_profiles: profiles: {})
Read tests/test_yeoman_agent.py:1-150                 121 the pin
Read tests/test_self_monitoring.py:170-230, 395-470   177-191 _make_agent(department=)   194-215 _make_runtime (no ontology)   419-441 semantic pull test
Read tests/test_bf949_notebook_reader_identity.py:1-241   29 _FakeOntology import   76-91 helper   109-163, 219-228 pull tests
Read tests/test_bf950_oracle_result_age.py:1-40, 70-142, 330-544   89-106 helper   138-142 _mock_records (list_entries [])
Read tests/test_bf1015_s2_cut_notices.py:20-80, 418-473; tests/test_bf952_records_keyword_search.py:215-232
Read tests/test_bf331_workforce_resource_registration.py (all)
Read tests/test_ad1187_agent_work_pull.py:120-230, 590-645, 1366-1569
Read tests/test_bf1017_alert_persistence.py:525-571
Read tests/test_ad550_notebook_dedup.py:440-557; tests/test_ad635f_clinical_proactive_context.py:20-56; tests/test_ad1347_s3_execution.py:145-163
Read tests/test_bf679_oracle_records_reader_identity.py (grep) 137-142 _FakeOntology
grep -n "asyncio_mode|addopts" pyproject.toml          181 auto; 196 -n 16 --dist=loadfile
grep -n "probos.proactive::ProactiveCognitiveLoop|probos.runtime::ProbOSRuntime" architecture-baseline.yaml   870-873, 879-882
Read scripts/check_architecture_principles.py:1-60, 154-193   gating: srp-size, layer-import, db-connect, unowned-task; 500 / 15
grep -n "proactive|runtime" tests/test_layer_boundaries.py   41, 146, 195: core modules may import any layer
scripts/ad_ceiling.py                                 CEILING AD-1431 (issue titles), NEXT AD-1432 (not used)
```

## 11. Absence Verified (2026-12-15)

```
CLAIM (A1): no agent class but YeomanAgent has a department class attribute, property or instance assignment
RUN:   Grep "^    department\s*(:[^=]*)?=" src/probos;  Grep "def department\b|department = property" src/probos;
       Grep "self\.department\s*=" src/probos;  Grep "setattr\([^,]+,\s*[\"']department" src/probos
FOUND: yeoman.py:135 is the only agent class; the rest are fields of non-agent dataclasses and models (agent_work_tags.py:135,
       crew_profile.py:441, workforce.py:1222, notifications.py:28, types.py:544, episodic.py:350, orientation.py:38, ...) and locals;
       no property; self.department= only experience/commands/session.py:54,202 (the shell session); no setattr
WHY IT COULD FAIL: the first pattern matches any class-body assignment at four spaces, typed or not; an agent class nested
       deeper would be missed (none is: agent classes are module level)
HOLDS: yes

CLAIM (A2): the ten reads in section 1 are every read of an agent object's department attribute in src
RUN:   Grep "getattr\([^,]+,\s*[\"']department[\"']|\.department\b" src;  Grep "hasattr\([^,]+,\s*[\"']department" src
FOUND: 220 hits; on agent objects only runtime.py:4474,4490; proactive.py:2952,3005,3037; cognitive_agent.py:6302,6477;
       finalize.py:1329; communication_benchmarks.py:281; qualification_tests.py:683; crew_finalizer.py:1689,2722 and
       crew_verifier.py:1559 (producer = a live agent, crew_finalizer.py:1662, crew_verifier.py:1542). Every other hit reads a
       record, profile, anchor, channel, identity, spec, entry or resource. No hasattr.
WHY IT COULD FAIL: a read through vars()/__dict__ or a variable attribute name would not match; none was seen in the files read
HOLDS: yes

CLAIM (A3): nothing reads the store's resources between communication.py:450 and :848
RUN:   Grep "work_item_store" communication.py;  Grep "self\._resources\b" workforce.py;  Grep "WorkItemStore\(" src/probos
FOUND: 262-273 (a helper's definition), 431-450, 919, 990; register/unregister/get/list/snapshot only; communication.py:435 only
HOLDS: yes (the store's own start() runs before the registration both before and after)

CLAIM (A4): no production WorkItemStore runs without the pull authority
RUN:   as A3, plus Read runtime.py:3398-3416
FOUND: the one construction passes pull_resource_resolver (communication.py:446), which the runtime always passes (runtime.py:3414)
HOLDS: yes

CLAIM (A5): no shipped writer puts another author's note into notebooks/{callsign}/
RUN:   Grep "f\"notebooks/|\"notebooks/\"|'notebooks/" src/probos;  Grep "write_notebook" src/probos
FOUND: records_store.py:1053-1056 (write_notebook: author=callsign); avatars/records_writer.py:162-176 (notebooks/{agent_id},
       author=agent_id, classification ship); the rest are reads. write_notebook callers: proactive.py:3483,4551,
       routers/records.py:205, publish_finding_tool.py:693
WHY IT COULD FAIL: a write_entry call with a computed path would not match; Grep "write_entry\(" was not run over every caller
       (probe 7 measures the vessel instead)
HOLDS: yes, for literal paths

CLAIM (A6): only tests/test_yeoman_agent.py:121 pins the Yeoman's department, and nothing pins the changed lines
RUN:   Grep "department\s*=\s*\"Bridge\"|YeomanAgent\.department|getattr\(agent, ['\"]department" docs config tests ui/src;
       Grep "register_workforce_resources_fn\(|reader_department=getattr|getattr\(agent, .department|ontology initialized|department = \"Bridge\"" tests
FOUND: tests/test_yeoman_agent.py:121; nothing
HOLDS: yes

CLAIM (A7): no census of read_skill_standing callers exists
RUN:   Grep "read_skill_standing|read_runtime_skill_standing" tests
FOUND: tests/test_bf1062_s4_department_and_rank_for_the_skill_loaders.py:174,180,192,195,444,447 (direct calls)
HOLDS: yes

CLAIM (A8): every caller of the two runtime methods and of init_communication is in section 4
RUN:   Grep "_build_resource_characteristics|_register_workforce_resources" (repo);  Grep "init_communication\(" tests;
       Grep "register_workforce_resources" tests
FOUND: src runtime.py:3405,4452,4475,4486,4547; tests test_bf331 (79, 94, 105), test_ad1187:1410; test_bf1017:554 (unused);
       history in PROGRESS.md, DECISIONS.md, prompts/archive; init_communication: test_bf1017, test_ad1187
HOLDS: yes

CLAIM (A9): no other test drives _build_self_monitoring_context with a department that matters
RUN:   Grep "_build_self_monitoring_context" tests (count);  Grep "search\.assert|department|notebook_content" in those files;
       Grep "import .*_self_monitoring" tests;  Grep "get_agent_department" in the proactive test files
FOUND: 10 files; search assertions only test_self_monitoring.py:438; helper importers test_bf1015_s2:46, test_bf952:34;
       no proactive test configures get_agent_department
HOLDS: yes

CLAIM (A10): no source-text scan reads a changed line
RUN:   Grep "startup/communication\.py|getsource\(init_communication" tests;  the raw scanners of proactive.py named by BF-1069
       (test_bf156, bf163, bf164, bf257, ad590, ad591, ad631) grepped for "department|notebook"
FOUND: test_ad616:51 (Semaphore, _bounded_route); ad1346 census:191 (_ward_room_emit); the scanners' hits are dataclass args and SQL
HOLDS: yes

CLAIM (A11): BF-1076 is unused
RUN:   Glob prompts/bf-1076*, tests/test_bf1076*;  git log --all --oneline -i --grep=BF-1076
FOUND: nothing; nothing
HOLDS: yes
```

**Not verified:** no test was run (by instruction); every red-first count and killer is a prediction from the code read. `check_architecture_principles.py` and `check_store_registry.py` were not run (the bridge refuses them); spans come from line numbers and grep. T3's `init_communication` configuration is taken from `test_ad1187`'s harness, not run (probe 4). The vessel's notebook corpus was not read (probe 7). BF-1077's draft was not read (probe 6).

## 12. Check again at build time (probes for the orchestrator)

1. `d:/ProbOS/.venv/Scripts/python.exe -c "import sys, probos; print(sys.version, probos.__file__)"` from the build worktree: the worktree's own `src`. Otherwise the run measures another tree.
2. Red-first, new file on the base `src`: 6 failed, 6 passed, each at section 5's failure. A green T4 or a red T6 means the base already reads something other than the attribute: stop and report.
3. Red-first, the four edited test files on the base `src` (plus `test_bf1015_s2...` and `test_bf952...`): 21 failed as listed in section 5. A failure elsewhere means a harness reads the department another way: report it, do not adjust the test.
4. T3 alone on the head (`-k startup_registers`): passes. A failure inside `init_communication` (not at the `calls` assertion) means this configuration needs a value `test_ad1187`'s harness sets on its runtime; report it.
5. `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` on the head: clean. A new trigger contradicts section 9.
6. `git diff` of BF-1077's head against this slice's head for `src/probos/runtime.py`: no BF-1077 hunk inside `:75-79` or `:4450-4497`. An overlap means one slice is rebased on the other before review.
7. Read-only, on the vessel's Ship's Records under `%LOCALAPPDATA%\ProbOS\data`: for each `notebooks/<X>/*.md`, count files whose frontmatter `author` is not `X` and whose `classification` is `department`, split into (a) `department` equal to the ontology department of `X`'s agent and (b) `department` missing or empty. Expected 0 and 0 (section 11, A5). Any other count lists exactly the notes whose visibility to `X` changes: (a) become readable, (b) stop.
8. After merge and the Captain's restart: `GET /api/workforce/resources` shows each crew member's department, and the WorkBoard groups crew by department.

## 13. Prior Art and Blind Spots

**Prior art.** None sought outside the repository: a single department source for two readers is ProbOS plumbing with no outside analogue; `docs/research/reference-projects.md` not consulted for the same reason (a BF, not design work). Internal precedent applied: BF-1062 slice 4 and BF-1069 (the standing read and its degrade rule), AD-1187 (the pull authority already ignores an agent's own department: `tests/test_ad1187_agent_work_pull.py:132`, `untrusted-agent-department`), BF-949 (own-directory confinement), BF-679 (the reader identity rule), BF-331 (an explicit argument because startup runs before the runtime attribute is set: the same shape as this slice's ontology argument), AD-496 (the resources).

**Blind spots:**
- The registered department is read once at boot, as the callsign is; a later ontology change shows only after a restart (decisions read the live identity).
- Agents commissioned after boot are not registered as resources at all (pre-existing; unchanged).
- Every crew member's proactive context now carries a read-back (D4): more prompt text and one search per context.
- The Yeoman's sub-task `_department` and boot camp entry change case (`Bridge` -> `bridge`, via the static map); its communication probe text loses the department (F1, F2).
- The HXI shows lowercase ids; display casing is the HXI's choice.

## 14. Rollout

**Commits** (explicit paths; never `git add -A`):
1. `#2143: the build prompt of wave 4 slice B: the readers take the ontology's department (Refs #2143)` (this file).
2. `#2143: the workforce resources and the notebook reads take an agent's department from the ontology, and the Yeoman's department attribute is retired (Refs #2143)` (the nine files of section 6).
3. `#2143: the tracker entries of wave 4 slice B (Refs #2143)`.

PROGRESS.md entry:
```
**BF-1076 (2026-12-15), #2143 J7 -- the workforce resources and the notebook reads take an agent's department from the ontology; the Yeoman's department attribute is retired.**
- **Cause.** `YeomanAgent` kept a class attribute `department = "Bridge"`, and no other agent class has one. The workforce registration (`ProbOSRuntime._register_workforce_resources`, `_build_resource_characteristics`) and the three notebook reads of the proactive self-monitoring context took that attribute, so every crew member but the Yeoman registered with no department and read its own notebook as a reader of no department, and the Yeoman's value was not the ontology's id (`bridge`). The registration also ran before the startup phase built the ontology.
- **Change.** Both readers take the department through `skill_catalog.read_skill_standing` (its department half, no trust read), and use "" where the ontology names none. Startup registers the resources after it builds the ontology and passes it in. The notebook reads take the department once per context. The Yeoman's attribute is removed. Contract `prompts/bf-1076-readers-take-the-ontology-department.md`.
- **The Captain sees.** The workforce view and its department filter show a department for every crew member (the ontology's ids, so the Yeoman's reads `bridge`). Every crew member's proactive context now carries the read-back of its own top note for its department, which only the Yeoman received before. Inside a crew member's own notebook directory, a note another author marked `department` for the reader's department becomes readable, and one with no department stops being readable; no shipped writer produces either kind.
- **Unchanged.** Work pull, claim, assignment and their eligibility already took the department from the ontology through the identity read of the work pull.
- **Recorded, not done.** The qualification probes, the sub-task context, the boot camp roster and the crew-session convergence still read a department attribute first (section 15 of the contract).
- Tests `tests/test_bf1076_readers_take_the_ontology_department.py` (6 functions, 12 cases, new); edited `tests/test_yeoman_agent.py`, `tests/test_self_monitoring.py` and the self-monitoring helpers of `tests/test_bf949_notebook_reader_identity.py` and `tests/test_bf950_oracle_result_age.py`.
```

DECISIONS.md entry:
```
### BF-1076 -- an agent's department comes from the ontology at the workforce resources and the notebook reads; no agent class keeps a department attribute (2026-12-15, #2143 J7)
- **The rule.** The workforce registration and the three notebook reads of the proactive self-monitoring context take an agent's department from `ontology.get_agent_department(agent_type)` through `skill_catalog.read_skill_standing`, department half only, and use "" where it names none, raises, or answers anything but a non-empty string. The registration reads the ontology that startup passes in, with no second source, and startup registers the resources after it builds the ontology. The notebook reads take the department once per context. `YeomanAgent.department` is removed, and no agent class carries a department attribute.
- **Why.** The ontology is the department authority (`config/ontology/organization.yaml`); the attribute existed on one class only, in another case, so every other crew member read an empty department. The records rule admits a `department` note to readers of the same department (`config/ontology/records.yaml`, access scope same department), so passing the ontology's id applies that rule as written, and the reads stay inside each reader's own notebook directory.
- **Rejected.** A fallback to the static department map (a second source, which differs from the ontology for one type until its own change lands); reading the ontology inside `_build_resource_characteristics` (the work pull drops that entry and adds the identity's own); registering twice, before and after the ontology (the first pass would publish empty departments); keeping the attribute in the ontology's case (documentation that a reader can take for the source).
```

Public text check: the two entries and the three subjects are ASCII, hold none of the barred words in any form, and no subject carries an `AD-` or `BF-` token.

**The PR:** for example `#2143 wave 4 slice B: the readers take the ontology's department` (no `BF-` token). Body: `Refs #2143`, the four shared contracts and their consumers (sections 0 and 4), the per-type table (section 0), what it proves (section 5), the focused result, the red-first counts, the campaign record, the gate receipt. High-risk review: an access-control input changes, so the whole candidate gets the GPT reviewer (`.claude/agents/` note in `CLAUDE.md`, reviewer model independence).

## 15. Follow-ups (recorded, not filed)

- **F1 (P4).** `communication_benchmarks.py:281` and `qualification_tests.py:683` read a department attribute, then a `_department` attribute; no agent has either, so every crew member gets a probe text with no department and the `_default` fabrication; after this slice the Yeoman too (its fabrication was `_default` already). Direction: the standing read; it changes the probe instrument for all crew, so decide with the qualification baselines.
- **F2 (P4).** `cognitive_agent.py:6302-6306`, `:6477-6481` and `startup/finalize.py:1329` read the attribute, then the static map; the attribute half is now dead for every agent class. Direction: one read when J3 (BF-1075) lands.
- **F3 (P4).** `crew_finalizer.py:1689`, `:2722` and `crew_verifier.py:1559` pass `getattr(producer, "department"/"rank")` to the convergence executor: used only when the runtime has no registry, ontology or trust network (`agentic_dispatch.py:576-599`), and deleted by the correction runtime (`crew_verifier.py:1028`). Direction: drop the dead inputs.
- **F4 (P4).** Resources are registered once at boot; an agent commissioned later has none, and an ontology change shows after a restart. Direction: register on commission, if the workforce view should follow.

## Revision 1 (2026-12-15, build time, by the orchestrator: the measured results; no design change)

- The oracle applies section 6 to the head of wave 3 (`fea7e84a8397`; the code of the stacked head is the same, checked file by file against the emit) as 17 edits in 9 files (one of them the new test file); every SEARCH occurs once.
- Red-first (the new file on the base `src`): 6 failed, 6 passed of 12. Red: `test_each_crew_member_is_registered_with_the_ontology_department` (T1), `test_without_an_ontology_answer_no_resource_has_a_department[ontology-raises]` (T2), `test_startup_registers_the_resources_with_the_ontology_it_built` (T3), `test_every_notebook_read_names_the_ontology_department` (T4), and two cases of T5 (`[colleague-department-note]`, `[department-note-without-a-department]`); the six that pass are the guards (T2 `[no-ontology]`, T5 `[own-note]`, `[other-department-note]`, `[colleague-private-note]`, and both cases of T6). The four edited existing test files with their edits laid on the base `src`: 17 failed, 133 passed (1 in `test_yeoman_agent.py`, 1 in `test_self_monitoring.py`, 5 in `test_bf949_notebook_reader_identity.py`, 10 in `test_bf950_oracle_result_age.py`); all 12 cases pass at the head.
- The campaign: control 162 cases over the five killer files; all 16 mutants are killed. **One named killer did not fail:** M13 (the queued read back to the attribute) is killed by T4 and by T5 `[department-note-without-a-department]`, but T5 `[colleague-department-note]`, which the table named, passes under it: the read-back pull, which keeps the ontology's department under this mutant, admits the colleague's department note into `notebook_content` by itself, so that case cannot tell the queued read from the pull. The table above is corrected; the case still checks the end result (what the context shows), and the queued read's department is pinned by T4 (the third call) and by the other T5 case.
- The focused command (19 files) passes: 1045 passed.
- The test files that name a changed symbol of the three wave 4 slices (107 files, on the cumulative tree of the slices) pass: 5,834 passed, 15 skipped, 7 subtests passed in 528 s at 8 workers.
- Line counts: `src` +19 -16 in four files; tests +311 -4 in five files.
