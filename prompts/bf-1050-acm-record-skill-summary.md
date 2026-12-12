# #2129 BF-1050: the crew record sends `skill_count` and `avg_proficiency` from the real skill profile; a failed skill-profile fetch warns and leaves both out

**Drafted by:** `Architect` (GitHub Copilot; the Claude Code Architect bridge's login had expired, so this is the fallback pass), 2026-12-12 -- read-only consult, to be saved by the orchestrator as `prompts/bf-1050-acm-record-skill-summary.md`
**Revised by:** orchestrator (main lane), 2026-12-12 -- the Status line records main `b57877af` (batch 6, PR #2131, merged: its 22 files are in the base, and the blobs of `src/probos/acm.py` and `tests/test_acm.py` are the ones section 12 expects); section 14 says the pull request carries `Refs #2129` only, with no closing keyword (the orchestrator marks the issue completed after the merge, as for every pull request of this lane); two block labels are renamed (P-T-ACM-1 and P-T-ACM-2 to P-TACM-1 and P-TACM-2, wherever they occur) because the oracle's label pattern accepts one alphabetic segment after the first dash; no block text, claim or count changed in that revision. Revised again after review round 1 (four prose findings, all P3): section 4 and section 13 state the HXI guard's rule as absent-or-finite (null, NaN, Infinity and text are refused, and a refused field fails the whole record) and not as "rejects only"; the paragraph after the test table says that T0 awaits the ACM directly and that the runtime stand-in is read on the skill path only for the real service; section 13's inventory of batch 6 says seven tests, not five; and the new test file's module docstring no longer states a count of the agent stub's attributes (it has four). No code line and no assertion changed.
**Status:** Ready to build from main `b57877af` (batch 6, PR #2131, is merged); none of the files batch 6 changed is among the files this one edits except the four tracker files (section 12).
**Number:** BF-1050, allocated by the orchestrator on #2129 (2026-12-12, from the sources its body lists). This consult re-ran three of the sources and could not run `gh` (section 11, A13). The code comment cites `BF-1050, #2129`.
**Dependencies:** none.
**Estimated tests:** 6 new test functions (7 cases) in one new file; 1 existing test rewritten in place.
**Scope:** one PR, three commits: this prompt; the code and tests (one commit, because the old mock test cannot pass against the new code, D6); the trackers (section 14). One review, one canonical full gate. One production file changes (`src/probos/acm.py`), inside one method; no new method (the class sits at its method limit, D7), no module-scope import, no config field, no UI file.
**Line endings:** `git ls-files --eol` shows `i/lf w/crlf` for `src/probos/acm.py` and `tests/test_acm.py` (the only two existing files with blocks). Blocks are LF; match after normalising. The new file is LF. All new text is ASCII. **This contract file itself** was written with CRLF line endings by the editing tool (the input contracts are LF); the blocks are LF in intent, so normalise `\r\n` to `\n` when extracting them (the in-memory check of section 12 read the file in text mode, which does that).

## 1. Problem

- `AgentCapitalService.get_consolidated_profile` (`acm.py:443-580`) reads `skill_profile.total_skills` and `skill_profile.avg_proficiency` (`:496-497`) from `await runtime.skill_service.get_profile(agent_id)` (`:495`). Production's skill service is `AgentSkillService` (`startup/communication.py:747`, assigned at `runtime.py:3544`) and `get_profile` returns a `SkillProfile` (`skill_framework.py:1562-1581`). The class (`:661-760`) has the fields `agent_id`, `pccs`, `role_skills`, `acquired_skills`, `cognitive_skills`, the properties `all_skills`, `depth`, `breadth`, and four methods; no `total_skills`, no `avg_proficiency` (A1). The first read raises `AttributeError`; `except Exception` (`:498`) logs it at debug level (`:499`). Neither key is ever set, so `GET /api/crew/{id}/record` (`routers/crew.py:235-333`, ACM call `:265`) never carries either. This follows from the production wiring and the code path; the issue's probe ran the same path on a stand-in, and no running vessel was observed (nor is one read here).
- The one test of the block, `tests/test_acm.py:185-204`, builds `MagicMock(spec=SkillProfile)` and assigns both attributes (`:189-191`). `spec` (not `spec_set`) allows the assignment, so the mock has what the class lacks.
- The Service Record prints "Developmental skills" as `String(rec.skill_count ?? 0)` (`ui/src/components/personnel/ServiceRecord.tsx:300`): a false 0 for every crew member. Its "Avg proficiency" bar is drawn only when the field is a number (`:301-304`), and the bar clamps its value to 0..1 (`:144-145`), so a value on the 1..7 scale would draw a full bar for every skilled agent.

**Premise check of #2129** (each statement re-read at the base; line numbers of the issue are older readings):

| Statement | Verdict |
|---|---|
| `get_consolidated_profile` at `acm.py:442-579`; the skill block at `:492-499`, the reads at `:496-497`, the `except` at `:498` | confirmed; the method is `:443-580` |
| `AgentSkillService` is the production service (`startup/communication.py:747`, `runtime.py:3544`) | confirmed, and A3 shows it is the only value besides `None` |
| `SkillProfile` (`skill_framework.py:1562`, class `:662`) has `agent_id`, `pccs`, `role_skills`, `acquired_skills`, `cognitive_skills` and the properties `all_skills`, `depth`, `breadth`, and neither name | confirmed (the class also has four methods) |
| `git grep` finds only the two reads in `src/probos` | confirmed (A1) |
| the first read raises `AttributeError`, swallowed at debug level, so neither field is ever sent | confirmed by reading (a plain dataclass, no `__getattr__`; `:498-499`); not re-executed (no code was run here), and the `MagicMock` side of it checked with a stdlib-only stand-in (D6) |
| `GET /api/crew/{id}/record` at `routers/crew.py:236`, the ACM call at `:265` | confirmed (decorator at `:235`) |
| the one test is `tests/test_acm.py:185-204`, the invented attributes at `:189-191`, `spec` not `spec_set` | confirmed |
| `tests/test_ad1011_skill_coverage.py:39` shows how a real service is built | confirmed (`:27-41`) |
| the UI prints a false 0 (`:300`), draws the bar only for a number (`:301-304`) and clamps to 0..1 (`:144-145`) | confirmed |
| `ProficiencyLevel` is 1 to 7 (`skill_framework.py:596-604`) | confirmed |
| the roster sets `skill_count = len(profile.all_skills)` (`routers/crew.py:124-131`) | confirmed |
| the other blocks use the same debug-level swallow at `acm.py:525-526`, `:551-552`, `:577-578` | corrected: four blocks do, and block 6's is at `:508-509` |
| on the issue's stand-in (`SimpleNamespace(skill_service=...)`) every other block is skipped by its own `hasattr` guard | corrected: block 1 reads this service's own database and runs; block 9 guards with `getattr(runtime, 'duty_schedule_tracker', None)`; blocks 2, 3, 4, 6, 7 and 8 use `hasattr` |
| AD-1312 slice 1b changes the row to "Not reported" | confirmed on the branch (`ServiceRecord.tsx:424`, `reportedCount` `:206-209`) |

## 2. Solution

Read the summary through the real `SkillProfile` API, inside `get_consolidated_profile`:

1. `skill_count` = `len(skill_profile.all_skills)`: the same number the roster sends (`routers/crew.py:124-131`).
2. `avg_proficiency` = the mean `ProficiencyLevel` value of those skills divided by `ProficiencyLevel.SHAPE.value` (7): a float in (0, 1], the value the bar draws.
3. An agent with no skills gets `skill_count: 0` and no `avg_proficiency` key.
4. Only the fetch stays inside the `try`; it warns (log-and-degrade) and leaves both keys out. The derived reads move to an `else`, so a wrong attribute raises.
5. The mock test is rewritten in place on a real `SkillRegistry` and `AgentSkillService`; the route is tested end to end in a new file.

Options, ranked:

| Rank | Option | Verdict |
|---|---|---|
| 1 | **(a)** the ACM computes both values from the real profile's properties | **Chosen.** One production file. The record is the ACM's composition, and the 0..1 scale is the record's contract with its one reader, so the ACM owns it. It follows the roster's idiom and the readiness composite's normalisation (`cognitive/readiness_reporter.py:188-193`). |
| 2 | **(b)** `SkillProfile` gains properties named `total_skills` and `avg_proficiency` (neither exists at the base) | Loses. A foundation-layer dataclass would have to pick a scale: raw 1..7 leaves the ACM to normalise anyway (two owners of one definition); 0..1 puts a bar's scale into the skill framework. `total_skills` would be a second name for `len(all_skills)`. It edits `skill_framework.py` (1897 lines, with a frozen baseline row for `AgentSkillService`, `architecture-baseline.yaml:904-912`), and it raises the question of whether `SkillProfile.to_dict` (`:753-760`, served by `routers/skills.py:131-132` and `routers/ontology.py:192-194`) carries them. |
| 3 | **(c)** the response drops both names | Loses. The ship can compute both, so the Service Record would say "Not reported" for a known value once AD-1312 slice 1b merges; the roster sends `skill_count` already; and the UI interface declares both (`ServiceRecord.tsx:76-77`). |

Inside the delegation envelope: the response gains two keys it was always meant to carry and the only reader treats both as optional (`ServiceRecord.tsx:76-77`); with no skill service, or a failing one, the record is what it was (the failure is now a warning instead of a debug line). No config, no schema, no flag, no route change, no UI change. The one change that is not strictly defaults-preserving is D4's: a profile of the wrong shape now raises instead of vanishing; the real service cannot return one (A2), so only a defect reaches it.

## 3. Decisions

- **D1. `skill_count`** counts the developmental skills the agent holds: `all_skills` is `pccs + role_skills + acquired_skills` (`skill_framework.py:675-677`). A suspended record counts (the record is held; AD-902 keeps it, `:1612-1632`), as the roster counts it. Cognitive skills do not: `cognitive_skills` holds dicts with no proficiency (`:668-673`), `AgentSkillService.get_profile` never fills it (the only writer in `src` is the bridge, `cognitive/skill_bridge.py:120`, A14), and the record already counts them as `cognitive_skill_count` (block 7, `acm.py:511-526`). The row is labelled "Developmental skills".
- **D2. `avg_proficiency`** is the arithmetic mean of `record.proficiency.value` over the same set, divided by `ProficiencyLevel.SHAPE.value`. The scale is the seven integers FOLLOW=1 to SHAPE=7 (`skill_framework.py:596-604`), so the value runs from 1/7 (about 0.143, every skill at FOLLOW) to 1.0 (every skill at SHAPE). Why this and not the raw mean or `(mean - 1) / 6`: the only reader draws 0..1 (`ServiceRecord.tsx:144-145`; its fixtures use 0.65, `ServiceRecord.test.tsx:25`, and the HXI lane's 0.5), and the one other mean level in the repository is normalised by the same divisor (`readiness_reporter.py:156-159`, `:188-193`). Suspended records are in the mean because they are in the count, so the pair describes one set; the readiness mean is over the same records (`cognitive/skill_readiness.py:79-92`).
- **D3. No skills** is `skill_count: 0` and no `avg_proficiency`. The count is a true zero (the service answered). The mean of nothing does not exist: a 0 would draw an empty bar that claims zero proficiency, and `null` or NaN would fail the HXI lane's record guard, which accepts each of these two fields only as a finite number or absent (`isOptionalNumber`, `feat/ad-1312-s1b-20261212` @ `e6125b188`, `ServiceRecord.tsx:153-155`, `:187-188`; a record that fails it shows one status with Retry in place of every record row, header `:19-24`). A profile whose skills "carry no proficiency" cannot reach the ACM: `AgentSkillRecord.proficiency` defaults to FOLLOW (`:637`) and `_row_to_record` builds `ProficiencyLevel(row["proficiency"])` (`:1361-1371`), which raises `ValueError` for a NULL or out-of-range column inside `get_profile`, i.e. inside the guarded fetch: both keys are left out and a warning is logged.
- **D4. The guard.** Only `await runtime.skill_service.get_profile(agent_id)` can fail at run time (the store). It stays in the `try`, at the log-and-degrade tier, at `warning` with what failed and what follows (`engineering-principles.md:13-26`, the Fail Fast table; the log-level table at `:66-80` puts "something failed but the system compensated" at `warning`). The handler stays `except Exception`, not a list of backend types: the ACM sits above `ConnectionFactory`/`DatabaseConnection` (`acm.py:26`) and the Cloud-Ready Storage rule (`engineering-principles.md:13-26`) forbids it naming `sqlite3` or `aiosqlite` errors. What is read from the returned profile is a pure function of an in-memory dataclass; if it raises, the code is wrong, and Fail Fast says to let it. That is the shape `commissioning.py:53-63` already has (BF-906: the fetch in the `try` with `logger.warning`, `before.all_skills` read outside it). The defect hid because a programming error shared a handler with a runtime fault at debug level.
- **D5. Option (a)** (section 2).
- **D6. The mock test is rewritten in place** (`test_profile_includes_skills` keeps its name and its class) and its docstring records why. Under the new code the old mock would fail with `ZeroDivisionError` (a `MagicMock` has length 0 and truth True; checked with a stdlib-only stand-in of the same shape, not with the repository's test), so it and the fix are one commit.
- **D7. No new method on `AgentCapitalService`.** The class has exactly 15 direct methods (`acm.py:146, 160, 164, 173, 182, 194, 212, 221, 241, 309, 346, 414, 424, 443, 582`) and the rule fires above 15 (`scripts/check_architecture_principles.py:187-188`; `tests/test_bf906_acm_commissioning.py:540-580` asserts it on the class). Its body spans 458 lines (`139-596`) against a limit of 500; this change adds 14. The baseline file stores no magnitudes (`architecture-baseline.yaml:5-6`) and has no row for this class (A12), so these numbers are the checker's limits and a direct measure of the class, not a baseline reading. A helper would be a module-level function, but one is not needed.
- **D8. Trackers** in a separate commit; no roadmap row (A11).
- **D9. The same-class check** found one more read of an attribute the real object lacks (block 4), recorded and not repaired here (section 13).

## 4. Consumers

- **Producer of the profile:** `AgentSkillService.get_profile` (`skill_framework.py:1562`), the only builder of a `SkillProfile` in `src` (A2), reached directly and through `commission_agent` (`:1455`); the bridge appends cognitive skills to the same object (`cognitive/skill_bridge.py:106-134`). Production's `runtime.skill_service` is an `AgentSkillService` or `None` (A3).
- **Readers of the two record fields.** On main: `ServiceRecord.tsx:76-77` (types), `:300` (`skill_count`: absent prints "0", a number prints itself), `:301-304` (the bar: absent draws nothing, a number draws a bar clamped to 0..1), tests `ServiceRecord.test.tsx:24-25`, `:140`; `CrewPersonnelConsole.tsx:44` types a roster entry's `skill_count` (the roster, not the record). No other file under `ui/` reads either (A7). On the HXI lane (`feat/ad-1312-s1b-20261212` @ `e6125b188`): the same component with `isCrewRecord` (`:181-196`; the comment at `:139-140` says a malformed member fails the read), `reportedCount` (`:206-209`: absent reads "Not reported", a count reads as itself, 0 reads "0"), the row (`:424`) and the bar (`:425-430`: absent draws nothing); its tests (`ServiceRecord.truth.ad1312s1b.test.tsx:41-42, 202-211`). So both lanes handle absent and present, and the branch accepts each field only as an absent key or a finite number and refuses anything else (`null`, NaN, Infinity, text), which fails the whole record (D3). That branch's diff against its merge-base has 21 files, all under `ui/` plus one prompt (A10): it builds no backend and touches none of the files this change edits; the only files both could touch are the tracker files (section 12).
- **Routes that return the record:** `GET /api/crew/{id}/record` (`routers/crew.py:235-333`) and `GET /api/acm/agents/{id}/profile` (`routers/acm.py:37-42`, no reader under `ui/src`: A7). Both return `get_consolidated_profile`'s dict as is. No model, no schema, no OpenAPI snapshot, no doc that lists the keys, and no test that pins the key set (A5, A8).
- **The roster's count:** `routers/crew.py:124-131` (`len(profile.all_skills)`); its test `tests/test_ad892_crew_record_api.py:205-212` uses a fake profile with `all_skills` only.
- **Callers of `get_consolidated_profile`:** the two routers, and five test files: `test_acm.py` (6 calls), `test_ad885_acm_unified_lens.py`, `test_ad891_duty_lens.py`, `test_bf992_slot_id_readers.py`, and `test_ad892_crew_record_api.py` (a `_FakeAcm`, `:110-120`, so the real method is not on its path). Only `test_acm.py:197-198` gives the ACM a non-`None` skill service (A6).
- **Other `AgentSkillService.get_profile` readers (not changed, none reads the two names, A1):** `agent_onboarding.py:243`, `crew_enrollment.py:131, 309`, `commissioning.py:55, 102`, `cognitive/skill_bridge.py:106`, `cognitive/qual_skill_bridge.py:89`, `cognitive/skill_readiness.py:79`, `startup/finalize.py:6137`, `skill_framework.py:1455, 1796`, `mesh/routing.py:127`, `cognitive/gap_predictor.py:448, 550`, `proactive.py:2547`, `skills/violin/skill.py:90, 216, 333`, `routers/skills.py:75, 131`, `routers/ontology.py:192`, `routers/crew.py:127`. The two that serialise the profile (`routers/skills.py:131-132`, `routers/ontology.py:192-194`) return `SkillProfile.to_dict()`, which this change does not touch. Other classes with a method of the same name (not examined: `crew_profile.py:803`, `cognitive/counselor.py:745`, `cognitive/elastic_commission.py:240`, `cognitive/profile_qualification_store.py:787`, `cognitive/expertise_directory.py:196`, `cognitive/self_telemetry_domains.py:31`, `routers/counselor.py:49`, and the readiness service `cognitive/skill_readiness.py:77`).
- **Tests that build a profile:** real `SkillProfile(...)` in `test_ad428b_skill_advanced.py`, `test_skill_framework.py`, `test_ad566f_qual_skill_bridge.py`, `test_ad631_skill_effectiveness.py`, `test_ad625_comm_discipline.py`, and through the bridge in `test_ad887_skill_library_unification.py`; a bare `MagicMock()` that carries `all_skills`, a real attribute, in `test_ad596c_skill_bridge.py:64-75`; the one `MagicMock(spec=SkillProfile)` with invented attributes is `test_acm.py:189-191`.
- **Tests that call or mock the skill service's `get_profile`** (`skill_service[A-Za-z_.]*\.get_profile|skills\.get_profile|_service\.get_profile|svc\.get_profile|service\.get_profile\b` over `tests`, 38 hits in 10 files): `test_acm.py:198` (the mock: an `AsyncMock` returning the invented-attribute profile; it asserts `skill_count == 5` and `avg_proficiency == 3.2`), `test_gap_qualification.py:102, 122` (an `AsyncMock` returning a bare `MagicMock` with the real names `pccs`, `role_skills`, `acquired_skills`: not the same defect), and calls of `get_profile` on a skill service in `test_ad1378_s2b_skill.py`, `test_ad887_skill_library_unification.py`, `test_ad889_commission_chain.py`, `test_bf906_crew_enrollment_boot.py`, `test_bf906_acm_commissioning.py`, `test_bf917_template_skills_and_recommission.py` and `test_skill_framework.py`; `test_ad628_crew_skill_readiness.py:184-260` calls the readiness service's `get_profile` (`AgentSkillReadinessService`), over a real skill service built at `:66`. None of them reads or assigns `total_skills` or `avg_proficiency` (A1).
- **Every `skill_count` hit** (`skill_count` over `src tests scripts docs ui/src config .github`, 29 hits in 13 files): the record key (`acm.py:496`; `tests/test_acm.py:186, 203, 234`), the roster key (`routers/crew.py:53, 124-131`; `tests/test_ad892_crew_record_api.py:211`), the UI (`ServiceRecord.tsx:76, 300`, `ServiceRecord.test.tsx:24, 140`, `CrewPersonnelConsole.tsx:44`); the other hits are different identifiers that contain the text: `cognitive_skill_count` (`acm.py:524`, `ServiceRecord.tsx:80, 311`, `test_ad885_acm_unified_lens.py`), `designed_skill_count` (`experience/panels.py:182`), `_expected_skill_count_for_department` (`cognitive/readiness_reporter.py:78, 132`), and three test names or ids (`test_ad566i_role_skill_template_expansion.py:51`, `test_ontology_skills.py:106`, `test_semantic_knowledge.py:221`).
- **Source scans that read `acm.py` (can any fail?):** `tests/test_bf906_acm_commissioning.py:540-580` (class span and direct-method count: **can fail**, and only if a method is added or the span passes 500; measured 458 and 15, this change adds 14 lines and no method); `tests/test_layer_boundaries.py:191-233` (walks every import, but treats a top-level module as "core" and skips it: cannot fail); the store census (`tests/fixtures/ad1346_store_census.py:136` lists `acm.py`; its points are SQL write statements, all of `acm.py`'s are at lines 82-408, above the one hunk at 492-499, and none is added: cannot fail). Nothing else reads the file (A9).

## 5. Tests

| # | Name | File | Asserts | Boundary |
|---|---|---|---|---|
| T0 | `test_profile_includes_skills` (rewritten in place) | `tests/test_acm.py` | Three skills (PCC FOLLOW, role APPLY, acquired ADVISE): `skill_count == 3`, `avg_proficiency == approx(3 / 7)` | Real `SkillRegistry`, `AgentSkillService`, `AgentCapitalService`; the runtime is the file's `MagicMock(spec=ProbOSRuntime)`, which has nothing on the skill path |
| T1 | `test_the_record_route_sends_the_count_and_the_mean_level_of_the_real_skill_profile` | `tests/test_bf1050_acm_skill_summary.py` | agent-1 (four skills from the PCC, role and acquired lists, one suspended): `skill_count == 4` (an `int` after JSON), `avg_proficiency == approx(11 / 4 / 7)` (a `float`); agent-2 (one skill at SHAPE): `1`, `approx(1.0)`; both fields finite or absent | Real registry, service, ACM, `AgentRegistry`, crew router over `httpx.ASGITransport`, JSON encoding; faked: the runtime dataclass and the agent stubs |
| T2 | `test_the_record_route_sends_a_zero_count_and_no_mean_for_an_agent_with_no_skills` | same | agent-3: `skill_count == 0`, no `avg_proficiency` key, `lifecycle_state == "probationary"` | Same |
| T3 | `test_the_record_and_the_roster_report_the_same_skill_count_for_every_agent` | same | Record counts `{4, 1, 0}`; roster entries carry the same numbers | The real `/api/crew/roster` and `/api/crew/{id}/record` over one real service |
| T4 | `test_a_failed_skill_profile_fetch_leaves_both_fields_out_and_logs_a_warning` | same | Store down: 200, `lifecycle_state` present, neither key; exactly one `WARNING` from `probos.acm` that names the agent and `skill_count`, with the traceback (`RuntimeError`) | Real ACM and route; faked: a service whose `get_profile` raises (the real service cannot be made to fail through its API) |
| T5 | `test_a_profile_without_the_attributes_the_acm_reads_is_an_error_and_not_a_quiet_omission` | same | A service that returns a profile with no `all_skills`: `AttributeError` mentioning `all_skills` leaves `get_consolidated_profile` | Real ACM; faked: the profile |
| T6 | `test_without_a_skill_service_the_record_carries_neither_field` [`no-attribute`, `none`] | same | `lifecycle_state` present; neither key | Real ACM; the runtime stand-in has no `skill_service`, or `None` |

Red on the base (the Builder's first check, section 9): with only the three test blocks applied, T0 to T5 fail and the two T6 cases pass (they guard the unchanged default).

**Why nothing faked can hide the defect again.** The defect was an attribute read on a profile that is not the real one. In T1 to T3 the profile comes from the real `AgentSkillService.get_profile` over the real `SkillRegistry`, travels through the ACM's code and the crew route, and is read back from the response's JSON; T0 awaits `get_consolidated_profile` directly on the same kind of real service and asserts the dictionary it returns (no route and no JSON). In all four, a read of a name the real class lacks changes the result. The runtime stand-in is read on the skill path only for `skill_service`, which is the real service; the agent stubs and everything else the stand-in carries (in T0, the file's `MagicMock(spec=ProbOSRuntime)`) are not on that path. T4 and T5 fake the service only to inject a fault the real one cannot be made to raise, and neither lets a profile through. The expected numbers are literals (`3 / 7`, `11 / 4 / 7`, `4`, `1`, `0`), not the code's own formula.

**API and UI requirements** (`engineering-principles.md:36-57`, Testing Standards): the route body does not change and no endpoint is added, so the "three tests per new `api.py` endpoint" rule does not apply; the record route still gets a happy path (T1), an empty case (T2), an error case (T4), and a parity case (T3), and the existing 404 and 503 tests (`test_ad892_crew_record_api.py:274-283`) cover its input and availability cases. No `ui/` file changes, so the Vitest rule does not apply; the component's tests already cover a present and a zero count (`ServiceRecord.test.tsx:24-25, 140`).

**Focused check** (`-n 0`, the form of `engineering-principles.md:36-57`):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1050_acm_skill_summary.py tests/test_acm.py -q -n 0 -p no:randomly
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad885_acm_unified_lens.py tests/test_ad891_duty_lens.py tests/test_bf992_slot_id_readers.py tests/test_ad892_crew_record_api.py tests/test_ad902_skill_management.py tests/test_ad1011_skill_coverage.py -q -n 0 -p no:randomly
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf906_acm_commissioning.py tests/test_layer_boundaries.py tests/test_ad1346_admission_store_census.py -q -n 0 -p no:randomly
d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check
```
The second line is the other tests that call `get_consolidated_profile` or the record route (`test_ad885`, `test_ad891`, `test_bf992`, `test_ad892`) and the two that drive real skill services through routers (`test_ad902`, `test_ad1011`); the third is the source scans of section 4. After the tracker commit: `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check` (the form `tests/test_ad1184_ad_ledger.py` runs). The config checks (`check_config_profiles.py`, `check_config_facade.py`, `gen_config_reference.py`) read config models; none changes, so none is affected. **None of the commands in this section was run by this consult** (it may not run tests, gates or generators), so no output of any of them is claimed.

**Diff Reviewer properties:**
1. Only the fetch is inside the `try`; the derived reads are in the `else`.
2. `skill_count` is `len(all_skills)`: the roster's number, suspended skills included.
3. `avg_proficiency` is in (0, 1], absent exactly when there are no skills, never `None` and never NaN.
4. With no skill service, or `None`, the record is unchanged.
5. A failed fetch warns once per call with the agent id and leaves both keys out.
6. `AgentCapitalService` still has 15 direct methods, and its span is under 500 lines.
7. No UI, route, config, event or other-block change.

## 6. Implementation

Commit plan: commit 1 is this prompt (the orchestrator saves it); commit 2 is sections 1 to 3; commit 3 is the trackers (section 14).

### Section 1 (commit 2): `src/probos/acm.py`

**P-ACM-1** (`src/probos/acm.py`)

SEARCH:
```python
        # 5. Skills (AD-428)
        if hasattr(runtime, 'skill_service') and runtime.skill_service:
            try:
                skill_profile = await runtime.skill_service.get_profile(agent_id)
                profile["skill_count"] = skill_profile.total_skills
                profile["avg_proficiency"] = skill_profile.avg_proficiency
            except Exception:
                logger.debug("Skill profile fetch failed", exc_info=True)
```
REPLACE:
```python
        # 5. Skills (AD-428): the developmental skills the agent holds (BF-1050, #2129). Only the fetch
        #    can fail at run time (the skill store), so only the fetch is guarded: what is read from the
        #    profile is not, so a wrong attribute raises and does not vanish into a log line.
        if hasattr(runtime, 'skill_service') and runtime.skill_service:
            try:
                skill_profile = await runtime.skill_service.get_profile(agent_id)
            except Exception:
                logger.warning(
                    "ACM: skill profile fetch failed for %s; skill_count and avg_proficiency "
                    "are left out of its consolidated profile",
                    agent_id, exc_info=True,
                )
            else:
                from probos.skill_framework import ProficiencyLevel

                skills = skill_profile.all_skills  # PCC + role + acquired: the roster's skill_count
                profile["skill_count"] = len(skills)
                if skills:
                    # Mean level as a fraction of the scale's top level (SHAPE, 7): the 0-1 value the
                    # Service Record's bar draws. No skills: nothing to average, so the key is left out.
                    mean_level = sum(s.proficiency.value for s in skills) / len(skills)
                    profile["avg_proficiency"] = mean_level / ProficiencyLevel.SHAPE.value
```

### Section 2 (commit 2): `tests/test_acm.py`

**P-TACM-1** (`tests/test_acm.py`)

SEARCH:
```python
from probos.skill_framework import SkillProfile
```
REPLACE:
```python
from probos.skill_framework import (
    AgentSkillService,
    ProficiencyLevel,
    SkillCategory,
    SkillDefinition,
    SkillRegistry,
)
```

**P-TACM-2** (`tests/test_acm.py`)

SEARCH:
```python
    async def test_profile_includes_skills(self, acm):
        """Consolidated profile contains skill_count and avg_proficiency."""
        await acm.onboard("a1", "scout", "pool", "science")

        mock_skill_profile = MagicMock(spec=SkillProfile)
        mock_skill_profile.total_skills = 5
        mock_skill_profile.avg_proficiency = 3.2

        rt = MagicMock(spec=ProbOSRuntime)
        rt.trust_network = MagicMock()
        rt.trust_network.get_score = MagicMock(return_value=0.7)
        rt.registry = AgentRegistry()
        rt.skill_service = MagicMock()
        rt.skill_service.get_profile = AsyncMock(return_value=mock_skill_profile)
        rt.episodic_memory = None
        rt.profile_store = None

        profile = await acm.get_consolidated_profile("a1", rt)
        assert profile["skill_count"] == 5
        assert profile["avg_proficiency"] == 3.2
```
REPLACE:
```python
    async def test_profile_includes_skills(self, acm, tmp_path):
        """Consolidated profile contains skill_count and avg_proficiency.

        BF-1050 (#2129): the skill profile is the real one, built by a real AgentSkillService. This test used
        to hand the ACM a MagicMock(spec=SkillProfile) with total_skills and avg_proficiency assigned. The real
        SkillProfile has neither, so the test passed while the ACM never sent either field.
        """
        await acm.onboard("a1", "scout", "pool", "science")

        registry = SkillRegistry(db_path=str(tmp_path / "skill_registry.db"))
        await registry.start()
        service = AgentSkillService(db_path=str(tmp_path / "skills.db"), registry=registry)
        await service.start()
        try:
            for skill_id, category, level in (
                ("acm-pcc", SkillCategory.PCC, ProficiencyLevel.FOLLOW),
                ("acm-role", SkillCategory.ROLE, ProficiencyLevel.APPLY),
                ("acm-acquired", SkillCategory.ACQUIRED, ProficiencyLevel.ADVISE),
            ):
                await registry.register_skill(
                    SkillDefinition(skill_id=skill_id, name=skill_id, category=category)
                )
                await service.acquire_skill("a1", skill_id, proficiency=level)

            rt = MagicMock(spec=ProbOSRuntime)
            rt.trust_network = MagicMock()
            rt.trust_network.get_score = MagicMock(return_value=0.7)
            rt.registry = AgentRegistry()
            rt.skill_service = service
            rt.episodic_memory = None
            rt.profile_store = None

            profile = await acm.get_consolidated_profile("a1", rt)
        finally:
            await service.stop()
            await registry.stop()

        # One skill from each list, at levels 1, 3 and 5: the mean level is 3, of a scale that tops out at 7.
        assert profile["skill_count"] == 3
        assert profile["avg_proficiency"] == pytest.approx(3 / 7)
```

### Section 3 (commit 2): `tests/test_bf1050_acm_skill_summary.py`

**P-T-1**: CREATE: `tests/test_bf1050_acm_skill_summary.py`
```python
"""BF-1050 (#2129): the crew record carries the skill count and the mean proficiency of the real skill profile.

``AgentCapitalService.get_consolidated_profile`` read ``total_skills`` and ``avg_proficiency`` off the skill profile.
``SkillProfile`` has neither, the AttributeError was swallowed at debug level, and the one test of the block handed
the ACM a MagicMock that had both, so no crew member's record ever carried either field.

Real here: ``SkillRegistry`` and ``AgentSkillService`` on temporary SQLite files, ``AgentCapitalService``,
``AgentRegistry``, the crew router (``/api/crew/{id}/record`` and ``/api/crew/roster``) driven in process through
``httpx.ASGITransport``, and the JSON encoding of the response. Faked: the runtime (a dataclass with the three
attributes the route and the ACM read), the agents (stubs that carry only the attributes the registry and the route
read, as in ``tests/test_ad892_crew_record_api.py``) and, in the two failure tests only, a skill service that raises
or that returns a profile without ``all_skills``. Nothing faked sits between the real profile and the number in the
response, so a read of an attribute the real profile lacks cannot pass here.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from probos.acm import AgentCapitalService
from probos.routers import crew as crew_router
from probos.routers.deps import get_runtime
from probos.skill_framework import (
    AgentSkillService,
    ProficiencyLevel,
    SkillCategory,
    SkillDefinition,
    SkillRegistry,
)
from probos.substrate.registry import AgentRegistry

# agent-1 holds four skills at levels 1, 3, 5 and 2 (the last one suspended): a mean level of 2.75 of a scale that
# tops out at 7. Written out, so a test that read the divisor from the module could not catch a changed one.
_AGENT_1_MEAN = (1 + 3 + 5 + 2) / 4 / 7


@dataclass
class _Agent:
    id: str
    agent_type: str
    pool: str = "crew"
    callsign: str = ""


@dataclass
class _Runtime:
    acm: Any
    registry: Any
    skill_service: Any


class _SkillStoreDown:
    """A skill service whose store fails: a fault the real service cannot be made to raise through its API."""

    async def get_profile(self, agent_id: str) -> Any:
        raise RuntimeError("the skill store is down")


class _ProfileWithoutSkills:
    """A skill service whose profile has no ``all_skills``: what the ACM would meet if it read a wrong name."""

    async def get_profile(self, agent_id: str) -> Any:
        return SimpleNamespace(agent_id=agent_id)


@dataclass
class _World:
    acm: AgentCapitalService
    service: AgentSkillService
    agents: AgentRegistry

    def runtime(self, skill_service: Any = None) -> _Runtime:
        """The runtime stand-in; it carries the real skill service unless the test hands in another."""
        return _Runtime(acm=self.acm, registry=self.agents, skill_service=skill_service or self.service)


def _client_for(runtime: _Runtime) -> AsyncClient:
    app = FastAPI()
    app.include_router(crew_router.router)
    app.dependency_overrides[get_runtime] = lambda: runtime
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


def _finite_number_or_absent(body: dict[str, Any], key: str) -> bool:
    """The Service Record accepts these two fields only as a finite number or not at all: no null, NaN or text."""
    if key not in body:
        return True
    return type(body[key]) in (int, float) and math.isfinite(body[key])


@pytest_asyncio.fixture
async def world(tmp_path: Any):
    registry = SkillRegistry(db_path=str(tmp_path / "skill_registry.db"))
    await registry.start()
    service = AgentSkillService(db_path=str(tmp_path / "skills.db"), registry=registry)
    await service.start()
    acm = AgentCapitalService(data_dir=str(tmp_path))
    await acm.start()
    try:
        for skill_id, category in (
            ("bf1050-pcc", SkillCategory.PCC),
            ("bf1050-role-a", SkillCategory.ROLE),
            ("bf1050-role-b", SkillCategory.ROLE),
            ("bf1050-acquired", SkillCategory.ACQUIRED),
        ):
            await registry.register_skill(SkillDefinition(skill_id=skill_id, name=skill_id, category=category))
        # agent-1: four skills, one from the PCC list, two from the role list and one acquired; one is suspended.
        await service.acquire_skill("agent-1", "bf1050-pcc", proficiency=ProficiencyLevel.FOLLOW)
        await service.acquire_skill("agent-1", "bf1050-role-a", proficiency=ProficiencyLevel.APPLY)
        await service.acquire_skill("agent-1", "bf1050-acquired", proficiency=ProficiencyLevel.ADVISE)
        await service.acquire_skill("agent-1", "bf1050-role-b", proficiency=ProficiencyLevel.ASSIST)
        await service.suspend_skill("agent-1", "bf1050-role-b", suspended=True)
        # agent-2: one skill, at the top of the scale. agent-3: none.
        await service.acquire_skill("agent-2", "bf1050-pcc", proficiency=ProficiencyLevel.SHAPE)
        agents = AgentRegistry()
        for agent_id, agent_type, department in (
            ("agent-1", "builder", "engineering"),
            ("agent-2", "scout", "science"),
            ("agent-3", "architect", "engineering"),
        ):
            await agents.register(_Agent(agent_id, agent_type))
            await acm.onboard(agent_id, agent_type, "crew", department)
        yield _World(acm=acm, service=service, agents=agents)
    finally:
        await acm.stop()
        await service.stop()
        await registry.stop()


@pytest.mark.asyncio
async def test_the_record_route_sends_the_count_and_the_mean_level_of_the_real_skill_profile(world: _World) -> None:
    async with _client_for(world.runtime()) as client:
        first = await client.get("/api/crew/agent-1/record")
        second = await client.get("/api/crew/agent-2/record")
    assert first.status_code == 200 and second.status_code == 200
    one, two = first.json(), second.json()

    # Four skills held, from all three lists, one of them suspended: every one counts, as in the roster.
    assert one["skill_count"] == 4 and type(one["skill_count"]) is int
    assert type(one["avg_proficiency"]) is float
    assert one["avg_proficiency"] == pytest.approx(_AGENT_1_MEAN)
    # One skill at the top of the scale: the bar is full, and not fuller.
    assert two["skill_count"] == 1
    assert two["avg_proficiency"] == pytest.approx(1.0)
    for body in (one, two):
        assert _finite_number_or_absent(body, "skill_count")
        assert _finite_number_or_absent(body, "avg_proficiency")


@pytest.mark.asyncio
async def test_the_record_route_sends_a_zero_count_and_no_mean_for_an_agent_with_no_skills(world: _World) -> None:
    async with _client_for(world.runtime()) as client:
        response = await client.get("/api/crew/agent-3/record")
    body = response.json()
    assert response.status_code == 200
    # The service answered and holds no skill for this agent: a true zero. The mean of nothing does not exist, so the
    # key is left out (a 0 would draw an empty bar that claims zero proficiency; a null would fail the UI's guard).
    assert body["skill_count"] == 0 and type(body["skill_count"]) is int
    assert "avg_proficiency" not in body
    assert body["lifecycle_state"] == "probationary"


@pytest.mark.asyncio
async def test_the_record_and_the_roster_report_the_same_skill_count_for_every_agent(world: _World) -> None:
    async with _client_for(world.runtime()) as client:
        roster = {e["agent_id"]: e for e in (await client.get("/api/crew/roster")).json()["crew"]}
        records = {a: (await client.get(f"/api/crew/{a}/record")).json() for a in ("agent-1", "agent-2", "agent-3")}
    record_counts = {a: record["skill_count"] for a, record in records.items()}
    assert record_counts == {"agent-1": 4, "agent-2": 1, "agent-3": 0}
    assert {a: roster[a]["skill_count"] for a in records} == record_counts


@pytest.mark.asyncio
async def test_a_failed_skill_profile_fetch_leaves_both_fields_out_and_logs_a_warning(world: _World, caplog) -> None:
    caplog.set_level(logging.WARNING, logger="probos.acm")
    async with _client_for(world.runtime(_SkillStoreDown())) as client:
        response = await client.get("/api/crew/agent-1/record")
    body = response.json()
    # The rest of the record is served, and a failed read is not a count of zero.
    assert response.status_code == 200
    assert body["lifecycle_state"] == "probationary"
    assert "skill_count" not in body and "avg_proficiency" not in body
    warnings = [r for r in caplog.records if r.name == "probos.acm" and r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "agent-1" in warnings[0].getMessage() and "skill_count" in warnings[0].getMessage()
    assert warnings[0].exc_info is not None and warnings[0].exc_info[0] is RuntimeError


@pytest.mark.asyncio
async def test_a_profile_without_the_attributes_the_acm_reads_is_an_error_and_not_a_quiet_omission(
    world: _World,
) -> None:
    runtime = SimpleNamespace(skill_service=_ProfileWithoutSkills())
    with pytest.raises(AttributeError, match="all_skills"):
        await world.acm.get_consolidated_profile("agent-1", runtime)


@pytest.mark.asyncio
@pytest.mark.parametrize("attributes", [{}, {"skill_service": None}], ids=["no-attribute", "none"])
async def test_without_a_skill_service_the_record_carries_neither_field(
    world: _World, attributes: dict[str, Any],
) -> None:
    profile = await world.acm.get_consolidated_profile("agent-1", SimpleNamespace(**attributes))
    assert profile["lifecycle_state"] == "probationary"
    assert "skill_count" not in profile and "avg_proficiency" not in profile
```

## 7. Mutation table (to execute; not run, because this consult was read-only)

Standards for the run (`engineering-principles.md:36-57`): run the unmutated baseline first and abort if it is red; mutate in place with a `.mutbak` sibling and restore in `finally`; every anchor below is one line (a CRLF tree); an anchor that is not found is an INERT mutant, not a killed one; a timeout is INVALID, not SURVIVED; check that a survivor's mutant reaches the behaviour it claims to break. **Campaign of record:** none yet. Whoever executes this table first records the base tree (`295bac14`, or the merge it was built on) and the sha256 of `src/probos/acm.py`, `tests/test_acm.py` and `tests/test_bf1050_acm_skill_summary.py` as built, here; a Builder whose files match does not repeat it and reruns only the mutants of a file that differs.

All mutants are in the block of P-ACM-1 (anchor = that line of the REPLACE text).

| # | Mutant | Killed by |
|---|---|---|
| M1 | `profile["skill_count"] = len(skills)` -> `len(skill_profile.pccs)` | T0, T1, T3 |
| M2 | same line -> `len(skill_profile.pccs) + len(skill_profile.role_skills)` | T0, T1, T3 |
| M3 | `skills = skill_profile.all_skills ...` -> `[s for s in skill_profile.all_skills if not s.suspended]` | T1, T3 (the suspended skill) |
| M4 | the `mean_level = ...` line sums only the non-suspended skills (`if not s.suspended` added to the generator) | T1 |
| M5 | `profile["avg_proficiency"] = ...` -> `= mean_level` (the raw 1..7 mean) | T0, T1 |
| M6 | same line -> `mean_level / 6` | T0, T1 |
| M7 | same line -> `(mean_level - 1) / 6` | T0, T1 |
| M8 | same line, divisor `ProficiencyLevel.SHAPE.value` -> `ProficiencyLevel.LEAD.value` | T0, T1 |
| M9 | `if skills:` -> `if True:` | T2, T3 (`ZeroDivisionError` through the route) |
| M10 | a line `profile["avg_proficiency"] = 0.0` inserted before `if skills:` | T2 |
| M11 | `skills = skill_profile.all_skills ...` -> `skills = getattr(skill_profile, "all_skills", [])` | T5 |
| M12 | `logger.warning(` -> `logger.debug(` | T4 |
| M13 | the first of the method's five `except Exception:` lines -> `except ValueError:` (an ordinal anchor, at 12 spaces of indent: it is the line directly above `logger.warning(`; block 6's is nested deeper, blocks 7 to 9 follow) | T4 |
| M14 | a line `profile["skill_count"] = 0` inserted before `else:` (a false zero on failure) | T4 |
| M15 | `profile["skill_count"] = len(skills)` -> `float(len(skills))` | T1, T2 (`type(...) is int` after JSON) |
| M16 | the whole REPLACE reverted to the base's SEARCH text (the defect) | T0 to T5 |

Survivors by design: the wording of the warning beyond the agent id and the two key names; the comment text; replacing the `else:` with a flag that guards the same lines (equivalent). T3's roster side runs without an ontology (`is_crew_agent` falls back to the legacy crew set, `crew_utils.py:69-75`), so it does not cover the roster's ontology path, which this change does not touch.

## 8. What This Does NOT Change

`routers/crew.py` and `routers/acm.py` (bodies and shapes); `skill_framework.py` (no property, no `to_dict` key, the stale `proficiency_of` in the docstring at `:1619` stays); `commissioning.py` and every other reader of the skill profile; the other eight blocks of `get_consolidated_profile`, their guards and their debug-level swallows (blocks 6 to 9, `acm.py:508-509, 525-526, 551-552, 577-578`), and block 4's dead `agency_level` (section 13); the UI (`ServiceRecord.tsx`) and the HXI lane's slice 1b; config models, events, `config/system.yaml`; the skill store and its schema; the proficiency scale; the live data directory; `tests/fixtures/file_durations.json` (a test file missing from it is estimated from its test count, `tests/fixtures/duration_scheduler.py:95-96`, as the new file of batch 5 and batch 6 were).

## 9. Acceptance Criteria

- Red first: with only the test blocks applied (P-TACM-1, P-TACM-2, P-T-1), T0 to T5 fail and the two T6 cases pass. Then P-ACM-1 is applied and everything is green.
- The focused check is green; M1 to M16 are killed (or a survivor is argued, section 7).
- `AgentCapitalService` keeps 15 direct methods and a span under 500 lines (measured 472 on the blocks applied in memory: `tests/test_bf906_acm_commissioning.py:540-580` passes).
- `scripts/check_architecture_principles.py --check` passes (no new row, no changed row).
- The tracker commit leaves `scripts/gen_ad_ledger.py --check` green.
- With the skill service absent or `None`, or the fetch failing, the record is what it was plus one warning on failure.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
- **License posture:** no new dependency. The new test imports the standard library and packages already declared (`aiosqlite`, `httpx`, `fastapi`, `pytest-asyncio`, `pyproject.toml:27, 29, 50, 103`); `pyproject.toml`, `uv.lock` and `THIRD_PARTY_LICENSES.md` do not change.

## 10. Verified Against Codebase (2026-12-12, base `295bac14`; line numbers are the base's)

```
src/probos/acm.py (blob 4b1bbec8; 596 lines)
  12-28: imports; 26: ConnectionFactory, DatabaseConnection from probos.protocols; 28: logger
  81-123: _SCHEMA; lifecycle columns state_since, onboarded_at, decommissioned_at at 82-87
  139: class AgentCapitalService; direct methods at 146, 160, 164, 173, 182, 194, 212, 221, 241, 309, 346, 414, 424, 443, 582 (15)
  309-345: onboard(agent_id, agent_type, pool, department, ...); 173: stop
  443-580: get_consolidated_profile; blocks 1:449, 2:466, 3:482, 4:486-490, 5:492-499, 6:501-509, 7:511-526, 8:528-552, 9:554-578; 580: return profile
  493-499: the block (495 await, 496-497 the two reads, 498 except Exception, 499 logger.debug)
  508-509, 525-526, 551-552, 577-578: the other four debug-level swallows
src/probos/skill_framework.py (blob 0d324b99)
  596-604: ProficiencyLevel FOLLOW=1 .. SHAPE=7; 633-658: AgentSkillRecord; 637: proficiency default FOLLOW; 642: suspended
  661-760: SkillProfile; 664-673: fields (the AD-887 comment is 668-672); 675-677: all_skills; 680: depth; 687: breadth; 695: get_proficiency; 753-760: to_dict
  1031-1056: _SCHEMA (agent_skills.proficiency INTEGER DEFAULT 1); 1178: register_skill; 1308: AgentSkillService
  1348-1359: AgentSkillService.start, stop; 1361-1371: _row_to_record; 1374: acquire_skill; 1421-1455: commission_agent; 1562-1581: get_profile; 1612-1632: suspend_skill
src/probos/routers/crew.py (blob 6b0869e0)
  84: skill_service; 124-131: roster skill_count = len(profile.all_skills); 235-333: crew_record; 265: acm call
src/probos/routers/acm.py: 37-42: get_acm_profile
src/probos/commissioning.py: 53-63: fetch in try at warning, before.all_skills outside; 80: local import of ProficiencyLevel
src/probos/cognitive/readiness_reporter.py: 156-159: proficiency_mean; 188-193: normalised by ProficiencyLevel.SHAPE.value
src/probos/cognitive/skill_readiness.py: 77-92: distribution over all_skills (suspended included)
src/probos/crew_utils.py: 69-75: is_crew_agent falls back to _WARD_ROOM_CREW (builder, scout and architect are in it, 58-66)
src/probos/startup/communication.py: 747: AgentSkillService(...); 750: start
src/probos/runtime.py: 778: TrustNetwork; 797: ProfileStore; 1169: tool_registry; 1226: skill_service None; 1229: cognitive_skill_catalog; 3544: skill_service = comm.skill_service
src/probos/startup/shutdown.py: 2103: runtime.skill_service = None
src/probos/substrate/agent.py: 41-55: BaseAgent.__init__ sets no rank; src/probos/cognitive/cognitive_agent.py: 3509, 3530-3531, 11975-11976: "self.rank is never set on agents" (BF-263)
src/probos/substrate/registry.py: 29: register; 58: get; 71: all
ui/src/components/personnel/ServiceRecord.tsx (blob e33adeb6): 75-77: types; 144-145: Bar clamp; 162-201: the fetch, once per agentId; 300: skill_count; 301-304: bar; 416: Earned agency
ui/src/components/personnel/ServiceRecord.test.tsx: 23-25: fixtures (agency_level, skill_count 4, avg_proficiency 0.65); 140: skill_count 0
feat/ad-1312-s1b-20261212 @ e6125b188: ServiceRecord.tsx 19-24, 153-155, 181-196, 206-209, 424-430
tests/test_acm.py (blob 0ba83938): 8: import; 184-204: the mock test (189-191 the invented attributes); 161, 177, 214, 317: skill_service None
tests/test_ad902_skill_management.py: 32-64: real registry and service, ASGITransport client; 67-78: fixture
tests/test_ad1011_skill_coverage.py: 27-41: registry and service builders
tests/test_ad892_crew_record_api.py: 110-125: _FakeAcm, _FakeSkillService; 153-164: _Runtime; 205-212, 250-283: roster and record tests
tests/test_bf906_acm_commissioning.py: 540-580: SRP limits of AgentCapitalService
scripts/check_architecture_principles.py: 187-188: SRP_MAX_BODY_LINES 500, SRP_MAX_DIRECT_METHODS 15; 557-571: srp-size
docs/development/architecture-baseline.yaml: 904-912: AgentSkillService row; no row for the ACM (A12)
docs/development/engineering-principles.md: 13-26 Additional Engineering Principles; 36-57 Testing Standards; 66-80 Logging Standards
pyproject.toml: 27 aiosqlite, 29 httpx, 50 fastapi, 103/161 pytest-asyncio; 180-196: asyncio_mode auto, timeout 180, -n 16
scripts/gen_ad_ledger.py: 27-30: --check; tests/test_ad1184_ad_ledger.py runs it
README.md: 139: probos serve at http://127.0.0.1:18900
```

## 11. Absence Verified (2026-12-12)

Every search below was run with ripgrep over the base worktree (`295bac14`, clean), over the paths named.

| # | Claim | Search (scope) | Found | Holds |
|---|---|---|---|---|
| A1 | `total_skills` and `avg_proficiency` are defined nowhere, and only `acm.py` reads them | `total_skills\|avg_proficiency` over `src tests scripts docs ui/src config prompts .github` | `acm.py:496-497` (reads); `tests/test_acm.py:186, 190, 191, 204` (the mock); `ServiceRecord.tsx:77, 301, 304`, `ServiceRecord.test.tsx:25`; `prompts/archive/ad-427-acm-core-framework.md:248-249, 483` (where the reads were written); `prompts/ad-1312-plan-contextual-crew-knowledge-and-administration.md:80, 164`. Nothing in `scripts`, `docs`, `config`, `.github`; no `def` or field of either name | yes |
| A2 | `AgentSkillService.get_profile` is the only builder of a `SkillProfile` in `src` | `SkillProfile\b` over `src scripts ui/src` | constructor only at `skill_framework.py:1564`; other hits are annotations and docstrings | yes |
| A3 | Production's `runtime.skill_service` is an `AgentSkillService` or `None` | `\bskill_service\s*(:[^=]*)?=[^=]` over `src` | `runtime.py:1226` (None), `:3544` (`comm.skill_service`), `startup/shutdown.py:2103` (None), `startup/communication.py:747` (the construction) | yes |
| A4 | No real agent has a `rank` attribute (block 4's finding) | `\.rank\s*=[^=]\|setattr\([^)]*['"]rank['"]` over `src`; `def rank\b\|^ {4}rank\b\|self\._rank\b\|\bself\.rank\b` over `src`; `def __getattr__\|def __getattribute__` over `src`; `\brank\b` in `substrate/agent.py` | the first search: no hit, so nothing assigns a `rank` to any object; the second: `def rank` only in `cognitive/chat_facilitator.py:290` (not an agent), class-level `rank` only as fields of records that are not agents (`agent_work.py:164` `CrewMember`, `cognitive/agentic_dispatch.py:524` `AgenticIdentity`, `protocols.py:167` an audit record, `crew_profile.py:450` `CrewProfile`, `cognitive/orientation.py:40`, `cognitive/swe_harness/result_offload.py:242`), `self.rank` only on those dataclasses and in the BF-263 comments; `__getattr__` only in `federation/signed_transport.py:177` and `tools/browser/loop_host.py:453`; no `rank` in `substrate/agent.py`; and the code's own statement at `cognitive_agent.py:3509, 3530-3531, 11975-11976` | yes |
| A5 | No test pins the key set of the consolidated profile or the record | `profile\.keys\(\)\|set\(profile\|sorted\(profile\|len\(profile\)\|body\.keys\(\)\|set\(body\|len\(body\)\|keys\(\) ==` over the five test files that reach `get_consolidated_profile` or `/record` | none | yes |
| A6 | Only `test_acm.py:197-198` gives the ACM a non-None skill service | `skill_service` over `test_acm.py`, `test_ad885_acm_unified_lens.py`, `test_ad891_duty_lens.py`, `test_bf992_slot_id_readers.py`, `test_ad892_crew_record_api.py` | `test_acm.py:161, 177, 197, 198, 214, 317`; `test_ad891:48` (a docstring); `test_ad892:123, 158` (a fake for the roster only; its ACM is `_FakeAcm`) | yes |
| A7 | Nothing under `ui/` reads the two fields except the Service Record, and nothing fetches the ACM profile route | `avg_proficiency\|skill_count\|total_skills` over `ui` (no `node_modules`); `/api/acm/agents\|acm/agents/` over `src tests scripts docs ui/src`; the same names on `feat/ad-1312-s1b-20261212` (`git grep` over `ui/src ui/e2e`) | `ServiceRecord.tsx`, its tests, `CrewPersonnelConsole.tsx:44` (roster type); the ACM route only in `routers/acm.py`, docs and the suspend tests; the branch adds only `ServiceRecord.tsx` and its tests | yes |
| A8 | No schema, OpenAPI snapshot or doc lists the record's keys | `**/*openapi*` over the tree; `duty_count\|tool_count\|cognitive_skill_count\|episode_count` over `tests scripts docs config .github ui/src ui/e2e`; `crew/.*/record\|consolidated profile` over `docs scripts config .github` | no snapshot; the counts appear in tests as single-key asserts and in the UI; docs describe the record in prose only | yes |
| A9 | Nothing else reads `acm.py`'s text | `acm\.py\|probos/acm\b\|probos\\acm\b\|["']acm["']\s*/\s*["']\|"acm"\)\|'acm'\)\|probos\.acm\b` over `tests scripts .github` and `config-facade-baseline.yaml` | `test_bf906_acm_commissioning.py:563` (AST read), `tests/fixtures/ad1346_store_census.py:136`, `tests/fixtures/file_durations.json:8`, `test_distribution.py:1083`, and imports of the class | yes |
| A10 | The HXI lane builds no backend, and no unmerged branch touches this change's files | `git diff --stat 295bac14...feat/ad-1312-s1b-20261212`; `git log --branches --remotes --not 295bac14 -- src/probos/acm.py tests/test_acm.py src/probos/skill_framework.py src/probos/routers/crew.py src/probos/routers/acm.py` | 21 files, all under `ui/` plus one prompt; the log prints nothing (local refs and remotes as fetched; not re-fetched) | yes |
| A11 | No roadmap row for a repaired bug | `BF-927\|BF-10[0-9][0-9]` in `docs/development/roadmap.md` | one hit: a mention of BF-927 inside the AD-753 row (`:730`); no BF-10xx anywhere | yes |
| A12 | The architecture baseline has no ACM row, so the class is under both limits today | `probos\.acm\|AgentCapitalService\|get_consolidated_profile\|skill_framework` in `architecture-baseline.yaml`; direct-method count and span of the class (`Select-String '^    (async )?def '` on `acm.py`; `596 - 139 + 1`) | only `:905` (`skill_framework::AgentSkillService`); 15 methods, span 458 | yes |
| A13 | BF-1050 is free | `git log --all --format=%s` for `BF-10(4[5-9]\|5[0-9])`; `git ls-files 'prompts/bf-10*'`; `prompts/bf-105*` on every ref; the pinned `open-issues.json` | highest subject BF-1051 (`f4bf1f051`, batch 6 on `fix/bf-1051-dream-engine-events-20261212`), none says BF-1050; highest tracked prompt `bf-1048`; the snapshot stops at #2119, so it says nothing about #2129. **Not run:** `gh` (forbidden here), so issue titles of all states were not re-enumerated; the number is the one #2129 carries | partly (the orchestrator's allocation stands) |
| A14 | The bridge is the only writer of `SkillProfile.cognitive_skills` in `src` | `\.cognitive_skills\b\|cognitive_skills=` over `src` | `cognitive/skill_bridge.py:98` (a docstring), `:120` (the append) | yes |

## 12. Check again at build time

- **In-memory oracle (run during this consult; it read the base files and wrote nothing):** the contract was read in text mode and its three SEARCH/REPLACE blocks applied in order to the base files, LF-normalised. Each SEARCH matched exactly once (P-ACM-1 in `acm.py`; P-TACM-1 and P-TACM-2 in `tests/test_acm.py`), both results parse, the created file parses and defines the six test functions of section 5, no block has a non-ASCII character, no import is unused in the new file or in `tests/test_acm.py` after the edit, and the target of P-T-1 does not exist. `AgentCapitalService` measured `(line 139, span 458, 15 methods)` at the base and `(139, 472, 15)` after. **No test, gate, generator or `gh` was run**; whoever builds this repeats the oracle on the tree it builds on.

- **Base blobs:** `git rev-parse <base>:src/probos/acm.py` should print `4b1bbec8...` and `tests/test_acm.py` `0ba83938...`. If either differs, re-run the uniqueness of the three SEARCH blocks (P-ACM-1, P-TACM-1, P-TACM-2) and the class measurements (15 methods, span 458) before building.
- **Batch 6** (`fix/bf-1051-dream-engine-events-20261212`): `git diff --name-only 295bac14...<branch>` lists 22 files: `cognitive/counselor.py`, `cognitive/dreaming.py`, `config_models/cognition.py`, `events.py`, `startup/dreaming.py`, `startup/finalize.py`, `config/system.yaml`, `config-facade-baseline.yaml`, `config-profiles.yaml`, `config-reference.md`, seven tests, its prompt, and the four tracker files (`DECISIONS.md`, `PROGRESS.md`, `ad-ledger-snapshot.json`, `open-ads-report.md`). Only the four tracker files are also in this change (section 14); the three code and test files this one touches (`src/probos/acm.py`, `tests/test_acm.py`, the new test) are not in the list, and no anchor of mine is near a line it changes. Its tracker commit (`f4bf1f051`) put its entries at the top of both logs and regenerated the ledger pair: build this tracker commit after it merges, put the entries at the top of each log, and regenerate the ledger pair with the generator. Never hand-merge it.
- **The HXI lane** touches no file of mine except, through its tracker commit, `PROGRESS.md`, `DECISIONS.md` and the ledger pair (A10); it reads the two fields in `ui/src/components/personnel/ServiceRecord.tsx` and builds nothing in `src/` or `tests/`. If its tracker commit lands first, the same rule applies: regenerate, never hand-merge.
- **Phantom-API pre-check:** it will flag the test-local names `_Agent`, `_Runtime`, `_SkillStoreDown`, `_ProfileWithoutSkills`, `_World`, `_client_for`, `_finite_number_or_absent`, `_AGENT_1_MEAN`, the fixture `world`, and `SimpleNamespace` (standard library). In production code the two added locals `skills` and `mean_level` are new; no production symbol is added. It may also flag three names that exist only on the HXI branch (`isCrewRecord`, `reportedCount`, `isOptionalNumber`, in `ServiceRecord.tsx` @ `e6125b188`) and its test file `ServiceRecord.truth.ad1312s1b.test.tsx`; the text says where each one lives.
- **Method limit:** if anything has added a method to `AgentCapitalService` since the base, stop: this change has no room for one (D7).

## 13. Prior Art and Blind Spots

- **External prior art:** skipped. This is an attribute read against an in-repo class.
- **Internal sources applied:** `commissioning.py:53-63` (BF-906) is the same shape as D4; `readiness_reporter.py:156-159, 188-193` is the one other mean level and normalises by SHAPE; `routers/crew.py:124-131` is the roster's count; `tests/test_ad902_skill_management.py:32-78` and `tests/test_ad1011_skill_coverage.py:27-41` are the real-service harnesses; the AD-427 prompt (`prompts/archive/ad-427-acm-core-framework.md:248-249`) is where the two names were written, with no definition and a bare `except: pass`.
- **Same-class check of `get_consolidated_profile`** (each block against the real class; a block the issue's stand-in skips by its `hasattr` guard is not proof it is right):

| Block | Reads | Real class | Verdict |
|---|---|---|---|
| 1 `:449-464` | this service: `get_lifecycle_state`; `lifecycle` columns `state_since`, `onboarded_at`, `decommissioned_at` | `acm.py:82-88`, `:182` | right |
| 2 `:466-480` | `runtime.profile_store.get(agent_id)`: `callsign`, `display_name`, `department`, `rank.value`, five personality fields | `ProfileStore` (`runtime.py:797`), `crew_profile.py:636`, `:426-456`, `:67-71` | right |
| 3 `:482-484` | `runtime.trust_network.get_score(agent_id)`, `format_trust` | `consensus/trust.py:1017`, `config.py:311` | right (the guard tests presence, not `None`; not an attribute defect) |
| **4 `:486-490`** | `agent.rank` behind `hasattr(agent, 'rank')` | `BaseAgent.__init__` sets no `rank` (`substrate/agent.py:41-55`); BF-263: "self.rank is never set on agents" (`cognitive_agent.py:3509, 3530-3531, 11975-11976`); A4 | **finding**: the block is skipped for every real agent, so `agency_level` is never sent, and the Service Record's "Earned agency" row prints its dash (`ServiceRecord.tsx:416`). No test asserts `agency_level` from the ACM (`agency_level` over `tests` finds no hit in the five test files that reach `get_consolidated_profile` or the record route). Written in the AD-427 prompt (`:238-242`) |
| 5 | the skill profile | this change | |
| 6 `:501-509` | `runtime.episodic_memory.count_for_agent`, `resolve_sovereign_id_from_registry` | `cognitive/episodic.py:4379` (in `EpisodicMemory`, `:1389`), `:494` | right |
| 7 `:511-526` | `runtime.cognitive_skill_catalog.get_descriptions(department=, agent_rank=)` -> 3-tuples | `cognitive/skill_catalog.py:409-418` | right |
| 8 `:528-552` | `runtime.tool_registry.list_tools()` -> `.tool_id`; `check_permission(agent_id, tool_id, ToolPermission.READ, agent_department=, agent_rank=)` | `tools/registry.py:224, 343-360`; `ToolRegistration.tool_id` is a property (`tools/protocol.py:271-272`) | right |
| 9 `:554-578` | `runtime.duty_schedule_tracker.list_duties_for_agent(agent_type)` -> `duty_id`, `description`, `cron`, `interval_seconds`, `priority`; `agent_type` | `duty_schedule.py:213-223`; `config_models/crew.py:419-426`; set at `startup/finalize.py:4719` | right |

  **Block 4 is not tightly coupled to block 5**: it shares no line and no handler (it has no `try`; the `hasattr` skips it silently). Record it on #2129 as a comment, and file or fold it under the wave's filing policy; it needs its own decision (derive the rank from the live trust score as BF-263 did elsewhere, or read it from `profile_store`), so it is not repaired here.
- **What discards a correct result** (the inverse of section 1's list of ways the fields go missing): the record route adds three keys and removes none (`routers/crew.py:290, 307, 326`) and declares no `response_model`; the app's only middleware is CORS (`api.py:258-264`); JSON keeps an `int` and a finite `float` as they are (T1 asserts the types after the round trip); the main-branch component keeps the record whole when it carries an `agent_id` (`ServiceRecord.tsx:185-187`); the HXI branch's guard accepts each field only as an absent key or a finite number and fails the whole record on anything else (D3). Not checked: a browser, and the Electron host.
- **Other blind spots, recorded and deferred:** the four other debug-level swallows (`acm.py:508-509, 525-526, 551-552, 577-578`) stay as they are; `AgentSkillService.get_profile` returns an empty profile when it has no database (`skill_framework.py:1564-1566`), so a service that was never started reads as zero skills (production starts it at `startup/communication.py:750` and shutdown drops the reference, `startup/shutdown.py:2103`; the roster has the same property); the docstring at `skill_framework.py:1619` names `SkillProfile.proficiency_of`, which does not exist (the method is `get_proficiency`, `:695`), and `SkillProfile.breadth` counts skill ids under a "domains" docstring (`:686-694`).
- **Read beyond the named sections:** `engineering-principles.md:28-35` (Coding Standards, contiguous with the named range) and `:66-80` (Logging Standards, for the warning level).

## 14. Rollout

**Tracking**, with the number BF-1050, in a separate tracker commit (the precedent is `87b6e05c6`: `PROGRESS.md`, `DECISIONS.md` and the generated ledger pair; there is no roadmap row, A11). Put each entry at the top of its log at build time, then run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` and `... --check`; commit whatever the generator writes.

PROGRESS.md entry:
```
**BF-1050 (2026-12-12), #2129 -- the crew record carries the skill count and the mean proficiency it always claimed to: `skill_count` and `avg_proficiency` come from the real skill profile.**
- **Cause.** `get_consolidated_profile` read `skill_profile.total_skills` and `skill_profile.avg_proficiency`; `SkillProfile` has neither. The AttributeError was swallowed at debug level, so `GET /api/crew/{id}/record` never carried either field, and the Service Record printed a false 0 and no proficiency bar. The one test handed the ACM a `MagicMock(spec=SkillProfile)` with both assigned, so it passed. Probe of 2026-12-12 (#2129).
- **Change.** `skill_count` is the number of developmental skills the agent holds (PCC, role and acquired; a suspended one counts; the roster's number). `avg_proficiency` is their mean level over the top level (7), a number in (0, 1] that the bar draws; an agent with no skills gets `skill_count` 0 and no `avg_proficiency`. A failed skill-profile fetch now logs a warning and leaves both fields out, and only the fetch is guarded.
- **The Captain sees.** After the next restart, Personnel's Service Record shows the real count and a bar. A newly commissioned member whose skills are all at FOLLOW reads 1/7 (about 0.14): that is the scale, not a fault.
- Tests `tests/test_bf1050_acm_skill_summary.py` (6 functions, 7 cases) and `tests/test_acm.py::TestConsolidatedProfile::test_profile_includes_skills` (rewritten on a real service). Contract `prompts/bf-1050-acm-record-skill-summary.md`.
```

DECISIONS.md entry:
```
### BF-1050 -- the crew record's skill summary is read from the real skill profile (2026-12-12, #2129)

- **What the two fields mean.** `skill_count` is the number of developmental skills held: `SkillProfile.all_skills`, so PCC, role and acquired, suspended ones included, cognitive skills not (they have `cognitive_skill_count`). It is the roster's number. `avg_proficiency` is the mean `ProficiencyLevel` value of those skills over the top level (7): 1/7 when every skill is at FOLLOW, 1.0 when every skill is at SHAPE. Chosen because the Service Record's bar draws 0 to 1 and the readiness composite normalises the same way. Rejected: the raw 1..7 mean (the bar would be full for every skilled agent); `(mean - 1) / 6`.
- **No skills.** `skill_count` is 0 and `avg_proficiency` is left out: there is nothing to average, and a null would fail the record guard of the Service Record in AD-1312 slice 1b (in build).
- **Where it is computed.** In the ACM, not on `SkillProfile`. Rejected: properties named `total_skills` and `avg_proficiency` on the foundation dataclass (a second name for `len(all_skills)`, and a scale that is the record's, not the framework's); dropping both fields (the ship knows them).
- **The guard.** Only the fetch of the profile is guarded, at `warning`; a wrong attribute on the profile raises. The ACM catches `Exception`, not storage types, because it sits above the connection protocol.
- **Kept.** The other blocks' debug-level swallows. Recorded, not repaired: block 4's `agency_level` is never sent because no real agent has a `rank` (BF-263).
```

**The PR:** title `#2129: the crew record carries the skill count and the mean proficiency of the real skill profile`; body `Refs #2129` (no closing keyword: the orchestrator marks the issue completed after the merge), the "proves" and "does not prove" paragraph below, and the focused and gate receipts.

**After the merge:**
- #2129 has no checklist line to tick (its body has no task list): the orchestrator marks it completed after the merge with a comment that states what the PR proves and does not (below).
- Record block 4 (section 13) on #2129 as a comment, and decide its filing.
- Tell the HXI lane that the record now sends both fields as a finite number or not at all (D3), so its slice 1b needs no change.

**What the PR proves:** with the real skill service, ACM and crew router over HTTP in process, the record carries the count and the 0..1 mean for an agent with skills, a zero count and no mean for an agent with none, the same count as the roster, and, when the store fails, a warning and neither field. **What it does not prove:** that any running vessel shows the fields (nothing is deployed before the Captain's restart; no live data was read); that the Service Record renders them in a browser; what skills any real crew member holds; block 4.

**Live check (Q4), after the Captain's next restart.** The API is at `http://127.0.0.1:18900` for `probos serve` (`README.md:139`; use the vessel's own port if it differs, and whatever credentials the HXI uses if the API asks for any: not verified):
```
$crew = (Invoke-RestMethod http://127.0.0.1:18900/api/crew/roster).crew
$crew | Select-Object -First 3 agent_id, callsign, skill_count
Invoke-RestMethod "http://127.0.0.1:18900/api/crew/<agent_id>/record" | Select-Object agent_id, skill_count, avg_proficiency
```
Expected: the record's `skill_count` equals the roster's for the same `agent_id`, and `avg_proficiency` is a number between 0 and 1 (at least 0.14 for an agent with skills). In the HXI, Personnel -> that crew member -> Skills & Proficiency shows "Developmental skills" with that count and an "Avg proficiency" bar. What can go wrong: (1) the vessel still runs the old code until restarted, so the check before it shows the old state; (2) a failing skill store now shows as a `WARNING` line `ACM: skill profile fetch failed for <agent_id>; ...` with a traceback in the vessel log, once per record fetch (the page fetches once per selected crew member), and both fields absent; (3) a crew member with no skill rows reads a count of 0 and no bar, which is true; (4) a newly commissioned crew member reads a low bar, which is the scale; (5) the "Earned agency" row still prints its dash (block 4). **The contract must not claim:** what any live crew member's numbers are, that the vessel runs this change, that the page renders correctly in a browser, or that the roster and the record agree on the live ship (T3 proves it for the real classes on a temporary directory only).
